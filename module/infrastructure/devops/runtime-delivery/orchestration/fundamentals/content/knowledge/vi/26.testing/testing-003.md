# Kiểm thử cấu hình mạng, khám phá dịch vụ và quyền truy cập

## 1. Mục tiêu của kiểm thử

Một workload Kubernetes có thể ở trạng thái Running nhưng vẫn không sử dụng được dịch vụ. Pod có thể không phân giải được tên DNS, Service không có endpoint, NetworkPolicy chặn traffic, port/targetPort không khớp hoặc ServiceAccount thiếu quyền gọi Kubernetes API.

Vì vậy, kiểm thử mạng và quyền truy cập cần xác minh toàn bộ đường đi từ client tới dependency, đồng thời phân biệt lỗi kết nối với lỗi xác thực và phân quyền.

Trong module điều phối container, các thành phần liên quan gồm:

- **Pod networking:** mỗi Pod có địa chỉ IP và giao tiếp qua CNI.
- **Service discovery:** DNS và Service giúp client tìm workload đích mà không cần biết Pod IP cố định.
- **Service routing:** Service chọn Pod bằng label selector và chuyển traffic tới endpoint phù hợp.
- **NetworkPolicy:** kiểm soát traffic ingress/egress giữa Pod và các đích mạng, nếu CNI hỗ trợ.
- **Kubernetes API access:** ServiceAccount, token và RBAC quyết định workload được phép thực hiện hành động nào trên API server.
- **Ingress/Gateway và external dependency:** đưa traffic từ bên ngoài vào cluster hoặc từ workload đi ra ngoài.

Một quy trình kiểm thử tốt phải chứng minh được cả hai chiều:

1. Luồng hợp lệ được phép hoạt động.
2. Luồng không được phép bị chặn đúng như policy dự kiến.

Chỉ kiểm tra một request thành công là chưa đủ. Nếu mọi Pod đều có thể gọi mọi service hoặc mọi ServiceAccount đều có quyền rộng, hệ thống có thể hoạt động nhưng không đạt yêu cầu cô lập và bảo mật.

## 2. Mô hình đường đi cần kiểm thử

Một request nội bộ thường đi qua DNS, Service, EndpointSlice, network policy và Pod đích:

```mermaid
flowchart LR
    C[Client Pod] --> D[Cluster DNS]
    D -->|Service name to ClusterIP| S[Service]
    S --> E[EndpointSlice]
    E --> N[Destination Pod]
    N --> A[Application]
    C -.->|NetworkPolicy egress| X[Source policy]
    X -.-> S
    N -.->|NetworkPolicy ingress| Y[Destination policy]
```

Nếu ứng dụng gọi Kubernetes API, đường đi khác:

```mermaid
flowchart LR
    P[Application Pod] --> T[ServiceAccount token]
    T --> API[Kubernetes API server]
    API --> AU[Authentication]
    AU --> AZ[RBAC authorization]
    AZ -->|Allowed| R[API response]
    AZ -->|Denied| F[Forbidden]
```

Cần tách các câu hỏi khi kiểm thử:

| Câu hỏi | Lớp cần kiểm tra |
|---|---|
| Client có phân giải được tên service không? | DNS/CoreDNS |
| Service có địa chỉ ClusterIP và selector đúng không? | Service configuration |
| Service có endpoint Ready không? | EndpointSlice/Pod readiness |
| TCP connection có tới được Pod không? | Routing, CNI, firewall, NetworkPolicy |
| Ứng dụng có trả lời đúng giao thức không? | Application/HTTP/gRPC |
| Client có được phép truy cập API Kubernetes không? | Authentication và RBAC |
| Workload có được phép gọi dependency qua mạng không? | Egress policy, routing và external firewall |

Một lỗi ở lớp trên có thể che khuất lỗi ở lớp dưới. Ví dụ, HTTP 403 cho biết request đã tới một thành phần trả lời nhưng bị từ chối theo chính sách ứng dụng hoặc API; đó không phải cùng loại lỗi với timeout TCP.

## 3. Chuẩn bị môi trường kiểm thử

Trước khi chạy test, ghi nhận:

- Namespace nguồn và namespace đích.
- Tên Pod, Deployment, Service và ServiceAccount.
- Pod labels và namespace labels.
- Cluster domain, DNS service và CNI đang sử dụng.
- Service port, targetPort, protocol và endpoint.
- NetworkPolicy áp dụng cho Pod nguồn và Pod đích.
- RBAC Role/RoleBinding gắn với ServiceAccount.
- Registry được phép dùng cho image kiểm thử.
- Nguồn traffic: trong cluster, ngoài cluster hay từ node.

Không dùng image debug tùy ý trong production. Chọn image nhỏ, đã được phê duyệt và có công cụ cần thiết như curl, nslookup, dig hoặc nc. Pod kiểm thử nên chạy non-root, không privileged và chỉ tồn tại trong thời gian cần thiết.

Một Pod debug tạm thời có thể được tạo bằng manifest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: network-check
  namespace: team-frontend
  labels:
    app: network-check
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: tools
      image: registry.example.com/approved/curl:8.10
      command: ["sh", "-c", "sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 25m
          memory: 32Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Image, version và registry trong ví dụ là giá trị minh họa; thay bằng image đã được tổ chức phê duyệt. Nếu image không có shell hoặc lệnh sleep, dùng entrypoint phù hợp với image đã chọn.

Sau khi áp dụng, kiểm tra Pod đã Ready và có IP:

```bash
kubectl apply -f network-check.yaml
kubectl get pod network-check -n team-frontend -o wide
kubectl describe pod network-check -n team-frontend
```

Khi hoàn tất, xóa Pod kiểm thử:

```bash
kubectl delete pod network-check -n team-frontend
```

## 4. Kiểm thử DNS và service discovery

Kubernetes thường tích hợp DNS để client truy cập Service bằng tên ổn định. Với Service thông thường, tên DNS có dạng:

```text
<service>.<namespace>.svc.<cluster-domain>
```

Ví dụ với Service orders-api trong namespace team-orders, cluster domain mặc định thường là cluster.local:

```text
orders-api.team-orders.svc.cluster.local
```

Cluster domain có thể được cấu hình khác. Không hard-code cluster.local nếu cluster sử dụng domain riêng.

### 4.1. Kiểm tra tên ngắn và tên đầy đủ

Từ Pod nguồn, chạy:

```bash
nslookup orders-api.team-orders.svc.cluster.local
nslookup orders-api.team-orders
nslookup orders-api
```

Tên ngắn orders-api thường được tìm trong namespace của Pod nguồn thông qua DNS search path. Nếu Service nằm ở namespace khác, dùng ít nhất orders-api.team-orders để tránh nhầm tên.

Kiểm tra resolver configuration:

```bash
cat /etc/resolv.conf
```

Thông thường file này chứa nameserver của DNS service hoặc NodeLocal DNSCache, cùng các search domain và options. Nội dung chính xác phụ thuộc cluster.

### 4.2. Kiểm tra DNS service của cluster

```bash
kubectl get service -n kube-system
kubectl get pods -n kube-system -o wide
kubectl get endpointslices -n kube-system
```

Tìm Service DNS thường có tên kube-dns; triển khai CoreDNS thường cung cấp endpoint qua Service này. Một số cluster dùng NodeLocal DNSCache hoặc cấu hình DNS khác, vì vậy hãy kiểm tra labels, Pod và cấu hình thực tế.

Nếu DNS query timeout hoặc SERVFAIL:

1. Kiểm tra Pod nguồn có kết nối tới DNS IP/port không.
2. Kiểm tra DNS Pod và Service endpoint có Ready không.
3. Kiểm tra NetworkPolicy egress có cho phép UDP và TCP port 53 không.
4. Kiểm tra log CoreDNS và upstream resolver.
5. Kiểm tra /etc/resolv.conf, search domain và cluster domain.
6. Phân biệt lỗi DNS nội bộ với lỗi phân giải tên external domain.

DNS thường dùng UDP 53 nhưng cũng có thể dùng TCP 53, ví dụ khi response lớn hoặc cần fallback. Nếu policy chỉ cho UDP, một số truy vấn có thể hoạt động còn một số truy vấn khác thất bại.

### 4.3. Kiểm thử headless Service

Headless Service có clusterIP: None. DNS trả về địa chỉ của các Pod endpoint thay vì một ClusterIP đại diện. Loại Service này thường dùng với StatefulSet hoặc ứng dụng cần khám phá từng thành viên.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: ledger
  namespace: team-data
spec:
  clusterIP: None
  selector:
    app: ledger
  ports:
    - name: peer
      port: 7000
      targetPort: peer
      protocol: TCP
```

Kiểm tra:

```bash
nslookup ledger.team-data.svc.cluster.local
kubectl get endpointslices -n team-data \
  -l kubernetes.io/service-name=ledger
```

Kết quả DNS có thể chứa nhiều Pod IP. Kiểm tra các endpoint có đúng Pod và trạng thái readiness hay không. Với publishNotReadyAddresses: true, Service có thể công bố endpoint chưa Ready theo mục đích của workload; hiểu rõ cấu hình này trước khi kết luận DNS trả endpoint không hợp lệ.

## 5. Kiểm thử Service selector, port và EndpointSlice

Service cung cấp địa chỉ ổn định cho nhóm Pod. Service thông thường chọn Pod dựa trên selector; EndpointSlice phản ánh các endpoint được Service quản lý.

### 5.1. Đối chiếu selector và labels

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: team-orders
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
```

Pod được chọn cần có label tương ứng:

```yaml
metadata:
  labels:
    app: orders-api
```

Nếu selector không khớp label Pod, Service có thể không có endpoint. Kiểm tra:

```bash
kubectl get service orders-api -n team-orders -o yaml
kubectl get pods -n team-orders -l app=orders-api --show-labels
kubectl get endpointslices -n team-orders \
  -l kubernetes.io/service-name=orders-api -o wide
```

Không nên chỉnh selector tùy tiện trên production; selector sai có thể route traffic sang Pod không đúng ứng dụng.

### 5.2. Phân biệt port và targetPort

- `port`: cổng Service client sử dụng.
- `targetPort`: cổng container endpoint nhận traffic; có thể là số hoặc tên port.
- `containerPort`: metadata khai báo cổng container trong Pod spec; không tự mở firewall hoặc làm ứng dụng lắng nghe trên cổng đó.

Ví dụ Service nhận traffic ở cổng 80 và chuyển tới cổng 8080 của container:

```yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
    protocol: TCP
```

Nếu dùng targetPort: http, container cần khai báo port có tên http:

```yaml
ports:
  - name: http
    containerPort: 8080
    protocol: TCP
```

Một lỗi thường gặp là ứng dụng lắng nghe 8080 nhưng Service trỏ tới 8081, hoặc ứng dụng chỉ bind vào 127.0.0.1 thay vì địa chỉ có thể nhận traffic từ Pod network.

### 5.3. Kiểm tra endpoint readiness

```bash
kubectl get endpointslices -n team-orders \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl get pods -n team-orders -o wide
kubectl describe pod <pod-name> -n team-orders
```

Đối chiếu addresses, ports, conditions.ready, serving và terminating nếu các trường đó được cung cấp. Endpoint không Ready có thể không được Service dùng theo cấu hình mặc định.

Readiness probe sai có thể làm Pod bị loại khỏi traffic dù process vẫn chạy. Ngược lại, probe quá dễ có thể đưa Pod vào endpoint trước khi ứng dụng thực sự sẵn sàng.

## 6. Kiểm thử kết nối tới Service

Sau khi DNS và endpoint đúng, kiểm tra kết nối từ Pod nguồn tới Service:

```bash
# Kiểm tra DNS trước
nslookup orders-api.team-orders.svc.cluster.local

# Kiểm tra HTTP qua Service DNS và Service port
curl -v --connect-timeout 3 \
  http://orders-api.team-orders.svc.cluster.local/health

# Kiểm tra TCP nếu chưa có HTTP endpoint
nc -vz -w 3 orders-api.team-orders.svc.cluster.local 80
```

Đồng thời kiểm tra trực tiếp Pod IP/targetPort để tách lỗi Service routing khỏi lỗi Pod networking:

```bash
kubectl get pods -n team-orders -l app=orders-api -o wide
curl -v http://<pod-ip>:8080/health
```

Diễn giải kết quả:

| Kết quả | Lớp có thể đang lỗi |
|---|---|
| DNS không resolve | CoreDNS, resolver, DNS egress policy |
| DNS resolve nhưng Service connection timeout | Routing, CNI, NetworkPolicy, firewall hoặc Service dataplane |
| Service timeout nhưng Pod IP truy cập được | Selector, EndpointSlice, Service port/targetPort hoặc Service dataplane |
| Service và Pod IP đều timeout | Pod app không listen, Pod network hoặc policy |
| TCP connect thành công nhưng HTTP 500 | Ứng dụng hoặc dependency bên trong ứng dụng |
| HTTP 401/403 | Đã tới HTTP endpoint; kiểm tra authentication/authorization của ứng dụng |
| HTTP 404 | Routing tới ứng dụng thành công nhưng path/route không đúng |
| Connection refused | Đích có thể reachable nhưng không có process listen trên port đó |

kubectl port-forward hữu ích để debug ứng dụng nhưng không thay thế kiểm thử Service networking. Port-forward tạo một đường tunnel qua API server tới Pod/Service và không chứng minh client Pod có thể đi qua CNI, Service routing hoặc NetworkPolicy như traffic bình thường.

## 7. Kiểm thử NetworkPolicy ingress và egress

NetworkPolicy giới hạn traffic tới/từ Pod được chọn. Policy được áp dụng bởi network plugin/CNI; nếu CNI không hỗ trợ NetworkPolicy, object có thể được lưu nhưng không thực thi như mong đợi.

Một số nguyên tắc:

- Pod không bị policy chọn thường không bị NetworkPolicy hạn chế.
- Khi Pod bị chọn bởi policy ingress, ingress traffic bị giới hạn theo các rule allow.
- Khi Pod bị chọn bởi policy egress, egress traffic bị giới hạn theo các rule allow.
- Nhiều NetworkPolicy có tính additive: traffic được phép nếu ít nhất một policy chọn Pod cho phép luồng đó.
- Ingress và egress được xét riêng; cho phép một chiều không tự cho phép chiều còn lại.
- NetworkPolicy chuẩn tập trung ở L3/L4; không thay thế policy HTTP path hoặc identity ở tầng ứng dụng.

### 7.1. Tạo default-deny

Ví dụ chặn ingress và egress cho toàn bộ Pod trong namespace:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
```

Sau khi áp dụng, Pod trong namespace có thể không gọi được DNS, API, database hoặc external service cho tới khi có allow policy tương ứng. Không bật default-deny trong production nếu chưa chuẩn bị các luồng cần thiết và kế hoạch rollback.

### 7.2. Cho phép DNS egress

Ví dụ minh họa cho phép Pod trong namespace team-orders gửi DNS tới Pod CoreDNS trong kube-system:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-cluster-dns
  namespace: team-orders
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

Label Pod DNS có thể khác theo bản phân phối cluster. Kiểm tra label thực tế của CoreDNS/NodeLocal DNSCache trước khi dùng selector. Nếu DNS được xử lý qua node-local cache hoặc resolver khác, cần cho phép đúng địa chỉ và port theo kiến trúc đó.

### 7.3. Chỉ cho frontend gọi API

Ví dụ cho phép Pod có label app: frontend trong namespace team-frontend truy cập cổng 8080 của Pod orders-api:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-orders
  namespace: team-orders
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: team-frontend
          podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

Trong cùng một phần tử from, namespaceSelector và podSelector được kết hợp theo logic AND: Pod phải thuộc namespace được chọn và có label được chọn. Nếu tách chúng thành hai phần tử riêng trong danh sách, logic sẽ là OR và phạm vi có thể rộng hơn dự kiến.

### 7.4. Ma trận kiểm thử NetworkPolicy

| Nguồn | Đích | Kết quả mong đợi |
|---|---|---|
| Frontend được chọn | orders-api:8080 | Cho phép |
| Pod lạ trong namespace khác | orders-api:8080 | Bị chặn |
| orders-api | DNS UDP/TCP 53 | Cho phép nếu có DNS egress rule |
| orders-api | Database port đã khai báo | Chỉ cho phép nếu có rule tương ứng |
| orders-api | External destination không được phép | Bị chặn khi egress isolation có hiệu lực |

Để xác minh policy thực sự được enforce, cần test cả positive và negative path từ Pod nguồn phù hợp. Không chỉ đọc YAML policy rồi kết luận traffic đã bị chặn.

## 8. Kiểm thử quyền truy cập Kubernetes API bằng RBAC

Kết nối tới API server và quyền gọi API là hai vấn đề riêng. Workload có thể resolve và mở TCP tới API server nhưng vẫn nhận 403 Forbidden vì RBAC không cho phép hành động.

Kubernetes sử dụng ServiceAccount làm danh tính cho workload. Role/RoleBinding cấp quyền trong namespace; ClusterRole/ClusterRoleBinding có thể cấp quyền ở phạm vi cluster hoặc tái sử dụng ClusterRole trong namespace.

### 8.1. Ví dụ ServiceAccount và Role tối thiểu

Một worker chỉ cần đọc ConfigMap trong namespace của nó:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-reader
  namespace: team-orders
automountServiceAccountToken: true
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: team-orders
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader
  namespace: team-orders
subjects:
  - kind: ServiceAccount
    name: config-reader
    namespace: team-orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
```

Pod tham chiếu ServiceAccount:

```yaml
spec:
  serviceAccountName: config-reader
```

Chỉ bật token mount nếu ứng dụng thật sự cần gọi Kubernetes API. Nếu không cần, đặt automountServiceAccountToken: false ở ServiceAccount hoặc Pod.

### 8.2. Kiểm tra quyền bằng kubectl auth can-i

```bash
# Kiểm tra quyền đọc ConfigMap
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-orders

# Kiểm tra quyền đọc Secret (kỳ vọng no nếu không được cấp)
kubectl auth can-i list secrets \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-orders

# Kiểm tra quyền trong namespace khác
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:team-orders:config-reader \
  -n team-analytics
```

Kết quả mong đợi với Role trên:

- Đọc ConfigMap trong team-orders: yes.
- List Secret trong team-orders: no.
- Đọc ConfigMap trong team-analytics: no, trừ khi có binding khác cấp quyền.

Lệnh --as dùng impersonation. Người chạy cần quyền impersonate ServiceAccount; nếu không có quyền, lỗi của lệnh phản ánh giới hạn của người kiểm thử, không chứng minh ServiceAccount có hay không có quyền.

kubectl auth can-i kiểm tra authorization của danh tính được chỉ định. Nó không chứng minh Pod đã mount token, có thể resolve API endpoint hoặc thiết lập TLS connection thành công.

### 8.3. Kiểm thử từ chính workload

Để kiểm thử end-to-end:

1. Xác nhận Pod dùng đúng serviceAccountName.
2. Xác nhận token được mount nếu ứng dụng cần token.
3. Xác nhận Pod resolve và kết nối được tới Kubernetes API endpoint.
4. Thực hiện API request chỉ đọc, trong phạm vi quyền được cấp.
5. Kiểm tra hành động được phép thành công.
6. Kiểm tra hành động không được phép trả về 403 Forbidden.
7. Không in token hoặc nội dung Secret ra log.

Không dùng token của ServiceAccount có quyền rộng chỉ để đơn giản hóa test. Test phải dùng đúng danh tính production dự kiến.

## 9. Phân biệt RBAC, NetworkPolicy và authorization của ứng dụng

Ba cơ chế thường bị nhầm:

| Cơ chế | Kiểm soát điều gì? | Ví dụ |
|---|---|---|
| NetworkPolicy | Pod nào được kết nối tới Pod/IP/port nào | Chỉ frontend được mở TCP tới orders-api:8080 |
| Kubernetes RBAC | Danh tính nào được thực hiện API verb trên resource nào | ServiceAccount được get ConfigMap nhưng không list Secret |
| Application authorization | Người dùng/client được làm hành động nghiệp vụ nào | User chỉ xem order thuộc tenant của mình |

Một NetworkPolicy cho phép kết nối tới API server không cấp quyền đọc Pod hoặc Secret. Một RoleBinding cấp quyền get ConfigMap cũng không tự mở đường mạng nếu egress policy chặn API server.

HTTP 401 thường liên quan authentication; HTTP 403 thường liên quan authorization. Tuy nhiên, cần đọc response và log của thành phần trả lời vì ứng dụng riêng cũng có thể dùng mã tương tự.

## 10. Kiểm thử Ingress, Gateway và external access

Với traffic từ ngoài cluster, cần kiểm tra nhiều lớp:

1. DNS public/internal trỏ đúng địa chỉ LoadBalancer hoặc Gateway.
2. LoadBalancer có địa chỉ và health check thành công.
3. Ingress/Gateway controller có Pod Ready và cấu hình route đúng.
4. Hostname, path, TLS certificate và SNI phù hợp.
5. Service backend có EndpointSlice Ready.
6. NetworkPolicy cho phép luồng từ ingress controller tới backend.
7. Ứng dụng trả status và nội dung đúng.

Ví dụ kiểm tra DNS và HTTPS từ client bên ngoài:

```bash
nslookup api.example.com
curl -v --connect-timeout 5 https://api.example.com/health
```

Nếu DNS đúng nhưng TCP timeout, kiểm tra LoadBalancer, firewall, security group và listener. Nếu TLS handshake lỗi, kiểm tra certificate, chain, expiry và hostname. Nếu trả 404, kiểm tra host/path route; nếu 502/503, kiểm tra controller và backend endpoint.

Với egress ra Internet hoặc dịch vụ ngoài, kiểm tra DNS, NAT/egress gateway, firewall, proxy, TLS và NetworkPolicy. Nếu external provider yêu cầu source IP allowlist, xác minh địa chỉ egress thực tế thay vì giả định nó trùng Pod IP.

## 11. Thiết kế ma trận test

Ma trận nên bao gồm nguồn, đích, giao thức, danh tính và kết quả mong đợi.

| Test | Nguồn | Đích/hành động | Kết quả mong đợi |
|---|---|---|---|
| DNS nội bộ | Pod frontend | Resolve orders-api.team-orders | Trả lời DNS hợp lệ |
| Service TCP | Pod frontend | TCP tới orders-api:80 | Kết nối thành công |
| HTTP health | Pod frontend | GET /health | Status theo hợp đồng |
| Endpoint selection | Cluster API | Đối chiếu Service selector và EndpointSlice | Chỉ endpoint đúng |
| Network allow | Pod frontend | Gọi orders-api:8080 | Cho phép |
| Network deny | Pod analytics | Gọi orders-api:8080 | Timeout/drop theo policy |
| DNS egress | Pod bị default-deny | Query DNS | Cho phép qua rule DNS |
| RBAC allow | config-reader SA | get ConfigMap trong namespace | yes/200 |
| RBAC deny | config-reader SA | list Secret | no/403 |
| Cross-namespace | config-reader SA | get ConfigMap namespace khác | no nếu không có binding |
| Ingress TLS | External client | HTTPS tới hostname | TLS hợp lệ, route đúng |
| External egress | Pod ứng dụng | Gọi provider được cho phép | Kết nối thành công |

Với mỗi test case, lưu:

- Mã test và mục tiêu.
- Namespace, Pod label và danh tính nguồn.
- Đích, port, protocol và hostname.
- Preconditions.
- Lệnh hoặc request thực hiện.
- Expected result và actual result.
- Timestamp, correlation ID và log/metric liên quan.
- Kết luận pass/fail và ticket xử lý nếu có.

Negative test rất quan trọng: phải chứng minh một Pod không được phép thực sự bị chặn, không chỉ chứng minh Pod hợp lệ kết nối được.

## 12. Tự động hóa smoke test trong pipeline

Có thể chạy smoke test sau khi triển khai namespace/network policy hoặc trước khi promotion sang production. Một Job có thể chạy các bước DNS và HTTP cơ bản:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: network-smoke
  namespace: team-frontend
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: smoke
          image: registry.example.com/approved/curl:8.10
          command:
            - sh
            - -c
            - |
              nslookup orders-api.team-orders.svc.cluster.local
              curl --fail --show-error --connect-timeout 3 \
                http://orders-api.team-orders.svc.cluster.local/health
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

Job này chỉ kiểm tra DNS và HTTP positive path. Negative test cần một nguồn có label/namespace khác và kiểm tra kết nối bị chặn theo NetworkPolicy. RBAC test cần dùng ServiceAccount riêng với quyền tối thiểu và xác minh cả hành động được phép lẫn bị từ chối.

Trong CI/CD:

1. Validate manifest và schema trước khi apply.
2. Deploy workload và policy vào namespace test.
3. Chờ Pod/Service/EndpointSlice đạt trạng thái mong muốn.
4. Chạy DNS, TCP và HTTP smoke test.
5. Chạy NetworkPolicy positive/negative tests.
6. Chạy RBAC authorization tests.
7. Lưu test output và event.
8. Chỉ promotion khi test bắt buộc đạt.

Không để Job test có quyền cluster-admin. Xóa Job và Pod test sau khi thu thập kết quả theo retention policy.

## 13. Quy trình khoanh vùng lỗi theo thứ tự

Khi client không gọi được Service, kiểm tra từ dưới lên:

1. **Pod nguồn:** Pod có Running/Ready, có IP và route không?
2. **DNS:** hostname có resolve đúng không? Nếu không, kiểm tra resolver, CoreDNS và DNS egress.
3. **Service:** selector, port và targetPort có khớp không?
4. **EndpointSlice:** có endpoint Ready và port đúng không?
5. **Pod đích:** ứng dụng có listen trên địa chỉ/port mong muốn không?
6. **NetworkPolicy:** cả egress phía nguồn và ingress phía đích có cho phép không?
7. **CNI/routing:** Pod CIDR, node route, overlay, firewall và MTU có ổn không?
8. **Application:** HTTP status, TLS, authentication và dependency có đúng không?

Khi gọi Kubernetes API bị lỗi:

1. Xác nhận API endpoint DNS/TCP/TLS.
2. Xác nhận Pod dùng đúng ServiceAccount.
3. Kiểm tra token mount và token audience/expiry theo cơ chế cluster.
4. Kiểm tra RBAC với kubectl auth can-i.
5. Phân biệt 401 authentication failure và 403 authorization failure.
6. Kiểm tra audit log nếu cần xác định policy/binding nào quyết định request.

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| no such host | DNS record/service name sai hoặc DNS lỗi | nslookup, CoreDNS, namespace và cluster domain |
| DNS timeout | Egress tới DNS bị chặn hoặc DNS Pod lỗi | NetworkPolicy UDP/TCP 53, DNS endpoints |
| Service không có endpoint | Selector không khớp hoặc Pod chưa Ready | Service selector, Pod labels, EndpointSlice |
| Connection refused | Không có process listen hoặc targetPort sai | App bind address, container port, targetPort |
| Connection timeout | NetworkPolicy, route, CNI hoặc firewall | Positive/negative test, CNI logs, policy |
| HTTP 404 | Route/path/host không khớp | Ingress/Gateway và app routes |
| HTTP 401 | Thiếu hoặc sai credential | Authentication config, token/certificate |
| HTTP 403 | Danh tính đã nhận diện nhưng không có quyền | RBAC hoặc app authorization |
| Pod gọi API server nhưng bị 403 | Role/RoleBinding thiếu verb/resource/scope | kubectl auth can-i, audit |
| Chỉ một node lỗi mạng | CNI agent, route, MTU hoặc firewall node-specific | So sánh Pod trên node khỏe và node lỗi |
| DNS nội bộ được nhưng external DNS lỗi | Upstream resolver, egress hoặc proxy | CoreDNS forwarder, NAT, firewall |

## 14. Những lỗi trong thiết kế test cần tránh

- Chỉ test từ laptop bằng kubectl port-forward rồi kết luận Pod-to-Service networking tốt.
- Chỉ kiểm tra DNS mà không kiểm tra Service endpoint và kết nối TCP.
- Chỉ kiểm tra positive path, bỏ qua negative test.
- Dùng containerPort như bằng chứng ứng dụng đang listen.
- Giả định mọi cluster đều dùng cluster.local hoặc label CoreDNS giống nhau.
- Cho rằng NetworkPolicy có tác dụng nếu CNI không hỗ trợ enforcement.
- Dùng NetworkPolicy như cơ chế authorization HTTP hoặc Kubernetes API.
- Dùng kubectl auth can-i để kết luận Pod có token và network access.
- Test RBAC bằng danh tính admin thay vì ServiceAccount thực tế.
- Dùng Pod debug privileged hoặc image không rõ nguồn.
- In token, Secret hoặc toàn bộ environment vào log.
- Thay đổi nhiều policy cùng lúc khiến không xác định được nguyên nhân.
- Chạy negative test trên production theo cách có thể ảnh hưởng traffic thật.

## 15. Tình huống thực hành: frontend không gọi được orders-api

Namespace team-frontend có Pod web-ui; namespace team-orders có Deployment orders-api và Service cùng tên. Web UI báo timeout khi gọi API.

Thực hiện:

1. Từ Pod frontend, resolve orders-api.team-orders.svc.cluster.local.
2. Nếu DNS thành công, kiểm tra Service ClusterIP và port 80.
3. Kiểm tra Service selector có khớp label app=orders-api.
4. Kiểm tra EndpointSlice có endpoint Ready trên port 8080.
5. Gọi trực tiếp Pod IP:8080 để phân biệt Service routing với Pod connectivity.
6. Kiểm tra NetworkPolicy egress trong team-frontend.
7. Kiểm tra NetworkPolicy ingress trong team-orders.
8. Xác minh rule cho phép namespace team-frontend và Pod label app=frontend tới TCP 8080.
9. Chạy lại request HTTP và kiểm tra status/latency.

Giả sử DNS và EndpointSlice đều đúng, Pod IP cũng truy cập được từ một Pod kiểm thử trong team-orders, nhưng frontend timeout. Khi đó tập trung kiểm tra NetworkPolicy hai phía, selector namespace/pod và CNI enforcement. Không cần thay đổi Service selector nếu endpoint đã đúng.

Sau khi thêm allow rule, chạy lại cả hai test: frontend được phép gọi API và Pod analytics không được phép gọi API. Như vậy vừa xác nhận luồng hợp lệ, vừa kiểm tra ranh giới cô lập.

## 16. Tình huống thực hành: workload không đọc được ConfigMap qua API

Worker trong namespace team-orders gọi Kubernetes API để đọc ConfigMap và nhận 403 Forbidden.

Thực hiện:

1. Xác nhận DNS/API endpoint và TLS kết nối được.
2. Kiểm tra Pod spec có serviceAccountName: config-reader.
3. Xác nhận token được mount nếu workload cần dùng token.
4. Kiểm tra Role có get trên resource configmaps.
5. Kiểm tra RoleBinding có subject đúng ServiceAccount và namespace.
6. Dùng kubectl auth can-i get configmaps --as=system:serviceaccount:team-orders:config-reader -n team-orders.
7. Kiểm tra audit log nếu quyền vẫn không như dự kiến.
8. Kiểm tra lại hành động không được phép, ví dụ list Secret, phải bị từ chối.

Nếu can-i trả no, sửa Role/RoleBinding đúng phạm vi. Nếu can-i trả yes nhưng request từ Pod vẫn 403, kiểm tra Pod có đang dùng token cũ, ServiceAccount khác, audience/credential không đúng hoặc request đi tới cluster/API endpoint khác. Không cấp ClusterRoleBinding rộng để xử lý lỗi chưa rõ nguyên nhân.

## 17. Checklist hoàn tất kiểm thử

Trước khi kết luận mạng và quyền truy cập đạt yêu cầu, xác nhận:

- DNS nội bộ resolve đúng tên Service và namespace.
- DNS external hoạt động theo chính sách egress.
- Service selector khớp Pod labels.
- EndpointSlice có endpoint Ready và port đúng.
- Service port/targetPort khớp với ứng dụng.
- TCP và giao thức ứng dụng hoạt động từ đúng nguồn.
- NetworkPolicy positive path được phép.
- NetworkPolicy negative path bị chặn.
- DNS egress vẫn hoạt động khi bật default-deny.
- ServiceAccount đúng và token chỉ được mount khi cần.
- RBAC allow test thành công.
- RBAC deny test bị từ chối.
- Ingress/Gateway TLS và route hoạt động nếu có.
- External egress đi qua đúng gateway/NAT và source IP dự kiến.
- Test logs không chứa token, Secret hoặc dữ liệu nhạy cảm.
- Pod/Job debug đã được dọn dẹp.
- Kết quả test có timestamp, namespace, nguồn, đích và expected/actual result.

## 18. Tự kiểm tra

1. Vì sao Pod Running không bảo đảm Service có thể được gọi?
2. DNS name đầy đủ của Service có dạng nào?
3. Headless Service khác ClusterIP Service ở kết quả DNS như thế nào?
4. port, targetPort và containerPort khác nhau ra sao?
5. EndpointSlice dùng để kiểm tra thông tin nào?
6. Vì sao DNS query cần có thể dùng cả UDP và TCP port 53?
7. NetworkPolicy ingress và egress được áp dụng ở phía nào?
8. Nhiều NetworkPolicy chọn cùng Pod kết hợp rule như thế nào?
9. Vì sao cần test cả positive và negative network path?
10. RBAC khác NetworkPolicy ở điểm nào?
11. kubectl auth can-i có chứng minh Pod đã mount token và kết nối được API server không?
12. HTTP 401, 403, 404 và timeout gợi ý những lớp lỗi nào?
13. Vì sao kubectl port-forward không thay thế test Pod-to-Service?
14. Nếu Service DNS đúng nhưng không có endpoint, cần kiểm tra gì?
15. Khi bật default-deny egress, cần chuẩn bị rule nào để DNS tiếp tục hoạt động?

**Gợi ý trả lời:**

1. Pod có thể chạy nhưng DNS, Service selector, EndpointSlice, port, NetworkPolicy hoặc ứng dụng vẫn cấu hình sai.
2. service.namespace.svc.cluster-domain, ví dụ orders-api.team-orders.svc.cluster.local.
3. ClusterIP Service thường phân giải tới ClusterIP ổn định; headless Service phân giải tới IP các endpoint.
4. port là cổng Service; targetPort là cổng đích trên Pod; containerPort là metadata trong Pod spec và không tự mở cổng.
5. EndpointSlice thể hiện địa chỉ, port và condition của endpoint được liên kết với Service.
6. DNS thường dùng UDP nhưng response lớn hoặc fallback có thể cần TCP 53; policy chỉ cho UDP có thể gây lỗi một phần.
7. Ingress kiểm soát traffic vào Pod được chọn; egress kiểm soát traffic đi ra từ Pod được chọn.
8. Các policy có tính additive; traffic được phép nếu một policy chọn Pod cho phép luồng đó.
9. Positive test xác nhận luồng hợp lệ; negative test xác nhận ranh giới cô lập thực sự được thực thi.
10. NetworkPolicy kiểm soát kết nối mạng; RBAC kiểm soát hành động của danh tính trên Kubernetes API.
11. Không. can-i kiểm tra authorization; token mount, DNS/TCP/TLS và authentication cần test riêng.
12. 401 thường là authentication, 403 authorization, 404 route/path, timeout thường liên quan DNS/network/routing/policy hoặc endpoint không phản hồi.
13. Port-forward đi qua API server tới Pod và không chứng minh traffic bình thường qua CNI, Service dataplane và NetworkPolicy.
14. Kiểm tra Service selector, Pod labels, readiness probe, EndpointSlice conditions và target port.
15. Cho phép UDP và TCP port 53 tới đúng DNS resolver/CoreDNS/NodeLocal DNSCache theo kiến trúc cluster.
