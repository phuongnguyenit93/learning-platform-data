# Kiểm chứng chính sách bằng cả luồng được phép và luồng cần bị chặn

## 1. Vấn đề: một request timeout chưa chứng minh NetworkPolicy đúng

Một Deployment chạy API nội bộ trên Kubernetes. Đội vận hành tạo `NetworkPolicy` nhằm chỉ cho frontend truy cập API ở cổng TCP 80. Người kiểm thử gọi từ một client khác và thấy `wget` timeout; họ báo rằng chính sách đã chặn thành công.

Nhưng nếu API không có Pod Ready, DNS lỗi, backend không lắng nghe cổng, image client bị lỗi hoặc CNI chưa sẵn sàng, request cũng timeout **khi chưa hề có chính sách**. Ngược lại, nếu chỉ thử từ frontend và nhận HTTP 200, chưa chứng minh client không được phép bị chặn.

Một phép kiểm chứng có giá trị phải đồng thời xác nhận:

- **Luồng được phép (positive test)** vẫn chạy đúng sau khi áp policy.
- **Luồng không được phép (negative test)** bị chặn ở phạm vi mạng dự kiến.
- **Phép thử đối chứng (control)** chứng minh client, server, cổng và đường mạng khác vẫn hoạt động.
- **Baseline trước thay đổi** đã cho thấy luồng cần bị chặn từng kết nối được; nhờ đó loại bỏ lỗi có sẵn.
- **Nguồn enforcement thực tế** là CNI/network plugin có khả năng thực thi NetworkPolicy, không chỉ là sự tồn tại của YAML trong API server.

Bài thuộc chương **NetworkPolicy** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, liên hệ với Pod, Deployment, Service, cluster networking, scheduling, RBAC và vận hành workload theo trạng thái mong muốn, có giám sát và khắc phục sự cố an toàn.

### Mục tiêu

Sau bài học, bạn có thể:

1. Giải thích NetworkPolicy chọn Pod như thế nào và vì sao CNI phải hỗ trợ enforcement.
2. Phân biệt isolation **ingress** và **egress**, vai trò của mỗi đầu kết nối và cơ chế hợp của các allow rule.
3. Đọc đúng `podSelector`, `namespaceSelector`, `ipBlock`, `ports` và phép AND/OR giữa các NetworkPolicyPeer.
4. Thiết kế **ma trận kiểm thử**: nguồn, đích, protocol/port, kết quả mong đợi, baseline, positive/negative control.
5. Triển khai lab bốn Pod: hai nginx backend và hai BusyBox client, có labels và địa chỉ riêng.
6. Kiểm chứng policy ingress giới hạn nguồn vào một backend và policy egress giới hạn đích của một client.
7. Tránh false positive do DNS, Service ClusterIP/NAT, application HTTP error, `kubectl exec` lỗi hoặc Pod chưa Ready.
8. Xây runbook và tiêu chí CI/CD cho policy, không gây gián đoạn namespace production.

> **Giới hạn an toàn:** Lab chỉ dùng namespace `policy-verification-lab` mới được dành riêng. Không thay CNI, không sửa policies trong `kube-system` hoặc namespace production, không tạo Pod `privileged`/`hostNetwork`, không gây traffic flood và không thử mạng ngoài phạm vi lab. Các policy `default-deny` ở phần lý thuyết **không được áp dụng** lên namespace dùng chung.

## 2. NetworkPolicy là API khai báo, không phải firewall tự chạy

`NetworkPolicy` là tài nguyên namespaced của Kubernetes mô tả kết nối L3/L4 được phép tới hoặc từ các Pod được chọn. Kubernetes API server chấp nhận và lưu cấu hình; việc biến các allow rules thành datapath do **network plugin/CNI hỗ trợ NetworkPolicy** đảm nhiệm.

```mermaid
flowchart LR
  USER["Người triển khai"] --> API["Kubernetes API: NetworkPolicy"]
  API --> AGENT["CNI / policy controller"]
  AGENT -. "lập trình datapath" .-> FILTER["L3/L4 enforcement trên node"]
  SRC["Source Pod"] --> FILTER
  FILTER --> DEST["Destination Pod"]
  OBS["CNI flow metrics/logs"] -. "quan sát" .-> FILTER
```

### 2.1. Điều kiện để chính sách có tác dụng

- API của Kubernetes có `kind: NetworkPolicy` và object đúng namespace.
- Pod nguồn/đích có labels và nằm trong phạm vi policy dự kiến.
- CNI đang cài hỗ trợ **Kubernetes NetworkPolicy enforcement** trên đường datapath được kiểm tra.
- Không có một policy khác đã cấp thêm quyền làm luồng cần chặn vẫn được phép.
- Traffic được tạo từ các Pod bình thường, không nhầm với đường `kubectl port-forward`, hostNetwork hoặc node-to-Pod đặc biệt.

`kubectl apply` thành công **không xác thực** những điều trên. NetworkPolicy chuẩn thường **không có status condition** chứng nhận rules đã được CNI cài; cần kiểm chứng lưu lượng thực và quan sát plugin khi có thể.

### 2.2. NetworkPolicy bảo vệ điều gì?

| Khả năng | NetworkPolicy chuẩn | Không nên suy ra |
| --- | --- | --- |
| Chọn workload | Pod labels trong namespace policy | Chọn trực tiếp Deployment object hoặc Kubernetes user |
| Chọn peer | Pod labels, namespace labels, IP CIDR | Domain FQDN hay ServiceAccount identity theo chuẩn |
| Chọn chiều | Ingress vào Pod, egress từ Pod | Thứ tự luật kiểu firewall “deny thắng allow” |
| Chọn giao thức | TCP, UDP, SCTP và port theo API/CNI | HTTP path, JWT claim, gRPC method |
| Phạm vi | Traffic thuộc datapath Pod được hỗ trợ | Mọi traffic của node, VM, container runtime, hostNetwork |
| Bảo vệ ứng dụng | Giảm khả năng kết nối trái phép giữa workloads | Thay thế TLS/mTLS, authentication hoặc RBAC |

**NetworkPolicy ingress** là chiều gói tin **vào Pod**, không đồng nghĩa tài nguyên `Ingress` dùng để định tuyến HTTP hostname/path. Service/Gateway/Ingress và NetworkPolicy giải quyết các bài toán khác nhau.

### 2.3. Không có policy nào chọn Pod thì sao?

Theo NetworkPolicy chuẩn, Pod thường **non-isolated** ở chiều ingress/egress nếu chưa có policy nào chọn nó cho chiều ấy. Cluster vẫn có thể chặn vì firewall, cloud security group, policy mở rộng của CNI hoặc lỗi mạng; do vậy “không thấy NetworkPolicy” không đồng nghĩa kết nối chắc chắn thành công.

## 3. Hai chiều độc lập: ingress của đích và egress của nguồn

Một kết nối từ `client-a` tới `api-b:80` cần xét **cả hai đầu**:

```mermaid
flowchart LR
  C["Client A"] --> E{"Egress A được phép?"}
  E -->|Không| D1["Blocked"]
  E -->|Có hoặc A không egress-isolated| I{"Ingress B được phép?"}
  I -->|Không| D2["Blocked"]
  I -->|Có hoặc B không ingress-isolated| S["Server B: TCP 80"]
```

### 3.1. Khi nào Pod bị isolated?

Một Pod bị **ingress isolated** khi có ít nhất một NetworkPolicy chọn nó và `policyTypes` chứa `Ingress`. Từ lúc đó, chỉ những ingress rules cho phép từ các policy chọn Pod ấy mới xác định luồng được phép.

Tương tự, Pod bị **egress isolated** khi có policy chọn nó và áp dụng `Egress`.

Ví dụ client A chưa egress-isolated, server B ingress-isolated và chỉ cho phép A: kết nối được. Nếu sau đó thêm egress policy lên A mà không cho phép B, kết nối thất bại dù server vẫn cho A ingress.

### 3.2. Các NetworkPolicy có tính cộng gộp, không có thứ tự deny

Giả sử:

- Policy X cho frontend `role=frontend` đến API TCP 80.
- Policy Y cho monitoring `role=monitor` đến cùng API TCP 9090.

Tập được phép là **hợp** của các rule phù hợp. Một policy `default-deny` khác cùng chọn API **không vô hiệu hóa** những allow rule của X/Y. Không có `deny` rule ưu tiên cao trong Kubernetes NetworkPolicy chuẩn.

Khi negative test thất bại vì kết nối **vẫn thành công**, phải đọc tất cả policy cùng chọn source/destination theo chiều cần xét; không chỉ policy vừa apply.

### 3.3. Reply traffic và kết nối đã tồn tại

Với TCP connection mới đã được phép, phản hồi thông thường được xử lý theo connection tracking/stateful semantics của datapath; không nhất thiết tạo thêm policy ngược chiều chỉ để cho phép TCP response.

Nhưng thay policy khi đang có kết nối keep-alive có thể không đóng ngay mọi kết nối cũ như nhau giữa các CNI. Khi kiểm chứng thay đổi, tạo **kết nối mới**, chờ thời gian propagation hợp lý và đọc tài liệu plugin về connection state.

## 4. Hiểu chính xác selector, peer và protocol

### 4.1. `spec.podSelector` chọn các Pod **bị áp policy**

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress-deny
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress: []
```

Policy này chọn **Pod có `app=api` ở namespace `apps`**. Vì ingress isolation được kích hoạt và không có allow rule, ingress vào những Pod đó bị từ chối theo NetworkPolicy enforcement.

`spec.podSelector: {}` nghĩa là **tất cả Pod trong namespace của NetworkPolicy**, không có nghĩa mọi Pod toàn cluster. Đảm bảo labels nằm trong `Pod.metadata.labels`, thường là `Deployment.spec.template.metadata.labels` trên controller.

### 4.2. Peer `podSelector` một mình chọn Pod cùng namespace

```yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

Đoạn trích trong `spec` này chỉ cho Pod nguồn mang `role=frontend` **trong cùng namespace với NetworkPolicy** đến cổng 80 của Pod đích do `spec.podSelector` chọn.

### 4.3. `namespaceSelector` và `podSelector` **trong một peer** là AND

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: store
        podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

Chỉ source Pod `role=frontend` **bên trong namespace có `team=store`** được phép.

### 4.4. Hai phần tử peer riêng biệt là OR

```yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: store
      - podSelector:
          matchLabels:
            role: frontend
    ports:
      - protocol: TCP
        port: 80
```

Trường hợp này cho:

- Mọi Pod thuộc namespace mang `team=store`, **hoặc**
- Mọi Pod mang `role=frontend` trong namespace của policy.

Phạm vi rộng hơn ví dụ mục 4.3. Lỗi thụt dòng YAML có thể biến một điều kiện AND thành OR và tạo lỗ hổng quyền truy cập.

### 4.5. Selectors rỗng không giống “không có allow rule”

| Cấu trúc | Ý nghĩa |
| --- | --- |
| `spec.podSelector: {}` | Chọn mọi Pod trong namespace có NetworkPolicy |
| `namespaceSelector: {}` trong peer | Chọn tất cả namespace |
| `from: - {}` trong một ingress rule | Peer không bị giới hạn bởi Pod/namespace/IP selector |
| `ingress: []` với `policyTypes: [Ingress]` | Không cung cấp ingress allow rule nào |
| `egress: []` với `policyTypes: [Egress]` | Không cung cấp egress allow rule nào |

**`ingress: []` là deny theo chiều isolated, còn `ingress: - {}` thường cho phép toàn bộ nguồn trong phạm vi rule.** Không review hai biểu thức như thể chúng tương đương.

### 4.6. `ipBlock` và giới hạn của NAT

```yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
```

`203.0.113.0/24` là CIDR **minh họa**, không phải địa chỉ service lab. `ipBlock` dùng IP/CIDR, không nhận DNS hostname. Đối với Pod nội bộ có IP thay đổi, nên ưu tiên Pod/namespace selectors.

Thứ tự SNAT/DNAT liên quan Service VIP, LoadBalancer và `ipBlock` có thể phụ thuộc CNI; không suy rằng kết quả khi gọi Service ClusterIP luôn giống truy cập Pod IP trực tiếp.

### 4.7. Cổng và protocol không phải HTTP policy

```yaml
ports:
  - protocol: TCP
    port: 80
  - protocol: TCP
    port: 443
```

NetworkPolicy chuẩn chỉ biết protocol/port theo khả năng thực thi, không phân biệt `GET /health` với `POST /admin` khi cả hai ở TCP 80. Với yêu cầu L7, sử dụng authentication/authorization ở app, Gateway/service mesh hoặc policy mở rộng được tổ chức phê duyệt; không tự cho rằng NetworkPolicy làm được HTTP path matching.

## 5. Default deny và nguy cơ dùng sai

### 5.1. Default deny ingress (minh họa, không apply)

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: illustrative-namespace
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

Tất cả Pod trong namespace bị ingress-isolated. Những policy allow khác vẫn có thể cho phép một số luồng nhờ ngữ nghĩa hợp.

### 5.2. Default deny egress

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: illustrative-namespace
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

**Nguy hiểm khi áp thiếu kế hoạch:** DNS, database, metrics, identity provider, webhook, external API hoặc đường đi tới Kubernetes API có thể bị chặn. Muốn áp production cần biết rõ tất cả luồng hợp lệ, chuẩn bị allow policies và rollback.

### 5.3. Cô lập cả hai chiều

```yaml
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Đây chỉ là **đoạn `spec`** mô tả. Không áp vào namespace production hoặc namespace hệ thống trong bài lab.

### 5.4. Khai báo `policyTypes` tường minh

Kubernetes có quy tắc default cho `policyTypes` khi bị bỏ qua (thường gồm `Ingress`, và thêm `Egress` nếu có egress rules). Vì dễ hiểu nhầm, hãy **ghi rõ `policyTypes`** trong manifest và review riêng `ingress`/`egress`.

## 6. Tư duy kiểm chứng: dương, âm, baseline và đối chứng

### 6.1. Năm thông tin bắt buộc của một test

Mỗi test cần xác định:

1. Nguồn: Pod name, namespace, label, Pod IP và có `hostNetwork` hay không.
2. Đích: Pod IP/Service, namespace, label, port và protocol.
3. Chiều policy: ingress của đích, egress của nguồn hay cả hai.
4. Mong đợi: **ALLOW** hoặc **DENY**, với thời điểm trước/sau policy.
5. Đối chứng: cùng nguồn đến đích khác và/hoặc nguồn khác đến cùng đích.

Với HTTP, dùng body trả về **khác nhau giữa hai backend** để biết request thực sự tới đích dự kiến, thay vì chỉ nhìn exit code 0.

### 6.2. Mô hình lab

```mermaid
flowchart LR
  CA["client-allowed\naccess=allowed"] -->|"ALLOW TCP 80"| P["web-primary\napp=web-primary"]
  CB["client-blocked\naccess=blocked"] -. "DENY TCP 80" .-> P
  CB -->|"ALLOW đối chứng"| O["web-other\napp=web-other"]
  CA -. "DENY sau egress policy" .-> O
```

Ma trận kết quả:

| Luồng TCP 80 qua Pod IP | Baseline chưa có policy | Sau ingress policy | Sau ingress + egress |
| --- | --- | --- | --- |
| allowed → primary | PASS | PASS | PASS |
| blocked → primary | PASS | **DENY** | **DENY** |
| allowed → other | PASS | PASS | **DENY** |
| blocked → other | PASS | PASS | PASS |

Nếu một luồng đã thất bại ở baseline, **không** dùng nó làm chứng cứ chính sách mới đã chặn. Nếu tất cả luồng đều thất bại sau apply, đó thường là dấu hiệu môi trường/test bị ảnh hưởng rộng, không phải policy đã chính xác.

### 6.3. Negative test cần loại trừ lỗi không liên quan

Một `wget` không thành công có thể do:

- Pod client chưa chạy hoặc `kubectl exec` không thực thi được.
- Server Pod chưa Ready hoặc không lắng nghe TCP 80.
- Sử dụng sai Pod IP/port, Service không có endpoint.
- DNS lỗi hoặc egress DNS bị policy chặn.
- NetworkPolicy khác, firewall hoặc node problem.
- CNI không enforcement theo dự kiến.
- HTTP application trả 403/404 khác với network-layer drop.

Cần positive controls và baseline để phân biệt. Nếu client thực sự nhận HTTP 403 **từ backend**, kết nối đã đến một HTTP server; đó không tự chứng minh NetworkPolicy chặn ở L3/L4.

### 6.4. Không dùng ping và port-forward làm bằng chứng thay thế

ICMP không thuộc bộ giao thức TCP/UDP/SCTP được NetworkPolicy chuẩn diễn đạt đầy đủ; một `ping` có thể thành công/thất bại theo quy tắc riêng của CNI/firewall.

`kubectl port-forward` sử dụng đường quản trị API server/kubelet, không nhất thiết đi qua cùng datapath như **client Pod → server Pod**. Hãy chạy HTTP/TCP test từ một Pod bình thường bằng `kubectl exec`.

## 7. Lab: hai backend, hai client trong namespace riêng

### 7.1. Tiền điều kiện và an toàn

- Cluster **dev/lab** đã được cấp quyền, không phải production.
- Có ít nhất một Linux node Ready và có thể kéo `nginx:stable-alpine`, `busybox:1.36`.
- Có quyền tạo namespace, Pod, ConfigMap, Service và NetworkPolicy trong phạm vi lab.
- CNI thực thi NetworkPolicy theo xác nhận của đội nền tảng. Chỉ biết Kubernetes hỗ trợ API thì **chưa đủ**.
- Các lệnh giả định Bash và context `kind-lab-k8s`; thay bằng context thật đã xác nhận.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Tạo namespace chỉ khi chưa tồn tại và dùng riêng cho lab:

```bash
kubectl --context=kind-lab-k8s create namespace policy-verification-lab
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  auth can-i create pods
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  auth can-i create networkpolicies.networking.k8s.io
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies
```

Nếu namespace đã tồn tại, xác minh ownership, policies và workload trước khi sử dụng. Không chạy các lệnh tiếp theo trên namespace dùng chung.

### 7.2. Tạo backend HTML để phân biệt đúng đích

Lưu `np-lab-workloads.yaml` gồm **hai ConfigMap, hai server Pod, hai client Pod và hai Service**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: primary-html
  namespace: policy-verification-lab
data:
  index.html: |
    PRIMARY BACKEND OK
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: other-html
  namespace: policy-verification-lab
data:
  index.html: |
    OTHER BACKEND OK
---
apiVersion: v1
kind: Pod
metadata:
  name: web-primary
  namespace: policy-verification-lab
  labels:
    app: web-primary
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
          readOnly: true
  volumes:
    - name: html
      configMap:
        name: primary-html
---
apiVersion: v1
kind: Pod
metadata:
  name: web-other
  namespace: policy-verification-lab
  labels:
    app: web-other
spec:
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 5
        timeoutSeconds: 2
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "128Mi"
      volumeMounts:
        - name: html
          mountPath: /usr/share/nginx/html
          readOnly: true
  volumes:
    - name: html
      configMap:
        name: other-html
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: policy-verification-lab
  labels:
    access: allowed
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Pod
metadata:
  name: client-blocked
  namespace: policy-verification-lab
  labels:
    access: blocked
spec:
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 36000"]
      resources:
        requests:
          cpu: "10m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: web-primary
  namespace: policy-verification-lab
spec:
  type: ClusterIP
  selector:
    app: web-primary
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: web-other
  namespace: policy-verification-lab
spec:
  type: ClusterIP
  selector:
    app: web-other
  ports:
    - name: http
      port: 80
      targetPort: http
```

Hai backend chỉ phục vụ HTML thử nghiệm trên TCP 80; không chứa credential hay endpoint public. `client-allowed`/`client-blocked` chạy BusyBox để có `wget`, `nslookup` và `sh`.

Các Pod là **Pod trần**, không có Deployment/ReplicaSet tự khôi phục khi bị xóa. Chọn mô hình này cho lab để tên/IP dễ kiểm soát; trong production đặt labels bảo mật ở **Pod template** của controller.

### 7.3. Áp manifest và chờ Ready

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-lab-workloads.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-lab-workloads.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  wait --for=condition=Ready pod --all --timeout=180s
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get services
```

`--dry-run=server` kiểm tra API/admission nhưng không khởi chạy container. Nếu không Ready, dừng và xem Pod Events; không dùng một Pod chưa khởi động để test deny.

### 7.4. Lấy Pod IP hiện tại

Ví dụ Bash:

```bash
PRIMARY_IP=$(kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pod web-primary -o jsonpath='{.status.podIP}')
OTHER_IP=$(kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pod web-other -o jsonpath='{.status.podIP}')

printf 'PRIMARY_IP=%s\nOTHER_IP=%s\n' "$PRIMARY_IP" "$OTHER_IP"
test -n "$PRIMARY_IP" && test -n "$OTHER_IP"
```

Các lệnh tiếp theo dùng `$PRIMARY_IP` và `$OTHER_IP` từ **cùng phiên Bash**. Nếu chuyển terminal, phải khai báo lại; không sao chép địa chỉ ví dụ từ bài học.

### 7.5. Kiểm tra EndpointSlice và chính sách hiện có

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get endpointslices -l kubernetes.io/service-name=web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get endpointslices -l kubernetes.io/service-name=web-other
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies
```

Nếu namespace đã có policy không thuộc lab hoặc policy hệ thống mở rộng gây khác biệt, không tiếp tục áp chồng manifest khi chưa được đội nền tảng cho phép.

## 8. Giai đoạn 0: baseline phải có cả bốn kết nối thành công

### 8.1. Test Pod IP trực tiếp để tách DNS và Service

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"

kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Kỳ vọng:

- Cả hai lệnh tới primary in `PRIMARY BACKEND OK`, exit code `0`.
- Cả hai lệnh tới other in `OTHER BACKEND OK`, exit code `0`.

Nếu bất kỳ baseline nào lỗi, **dừng**. Kiểm tra Pod readiness, client image, `kubectl exec`, Pod IP, port và policy đang hiện hữu. Khi baseline chưa đạt, negative test sau đó không có giá trị phân biệt.

### 8.2. Test Service/DNS làm đối chứng riêng

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- nslookup web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- http://web-primary:80/
```

Lệnh qua Service phụ thuộc DNS và load balancing. Mục tiêu chính sách peer trong bài lab vẫn là **trực tiếp Pod IP**, tránh bị ảnh hưởng bởi việc Service VIP được NAT trước/sau policy enforcement theo CNI.

### 8.3. Ghi lại baseline

```text
Context / namespace:
CNI và chế độ enforcement (đã xác nhận):
client-allowed IP, labels, node:
client-blocked IP, labels, node:
web-primary IP, Ready:
web-other IP, Ready:
4 kết quả Pod-IP HTTP:
NetworkPolicies ban đầu:
Thời điểm quan sát:
```

Không cần ghi nội dung Secret, token hoặc dữ liệu nghiệp vụ vào evidence; bài lab chỉ phát HTML công khai.

## 9. Giai đoạn 1: kiểm chứng ingress chỉ cho client-allowed

### 9.1. Policy ingress chọn đúng backend

Lưu `np-ingress-allow-approved.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: primary-ingress-allow-approved
  namespace: policy-verification-lab
spec:
  podSelector:
    matchLabels:
      app: web-primary
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              access: allowed
      ports:
        - protocol: TCP
          port: 80
```

Nghĩa là:

- `web-primary` bắt đầu ingress-isolated.
- `client-allowed` được ingress đến `web-primary:80` vì cùng namespace, label `access=allowed`.
- `client-blocked` không thuộc allow rule nên không được ingress tới primary.
- `web-other` không được policy này chọn, nên traffic vào nó không bị policy mới hạn chế.
- Egress của hai client vẫn không bị cô lập bởi policy này.

### 9.2. Dry-run và áp dụng

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-ingress-allow-approved.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-ingress-allow-approved.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicy primary-ingress-allow-approved -o yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
```

Đợi policy propagation theo tài liệu CNI và dùng **kết nối TCP mới** ở mỗi lần kiểm tra. `apply` thành công chỉ xác nhận object.

### 9.3. Positive test: allowed → primary vẫn thành công

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"
```

Kỳ vọng `PRIMARY BACKEND OK`. Nếu không thành công, policy chưa được xác minh, dù negative test kế tiếp có thất bại.

### 9.4. Negative test: blocked → primary phải bị chặn

```bash
if kubectl --context=kind-lab-k8s -n policy-verification-lab \
     exec pod/client-blocked -c client -- \
     wget -T 5 -qO- "http://$PRIMARY_IP:80/"; then
  echo "UNEXPECTED: blocked client reached primary"
else
  echo "Denial candidate: verify transport failure and controls"
fi
```

Nếu CNI đang thực thi policy và không có allow rule khác, kết nối này không được phép. **Nhánh `else` không tự đồng nghĩa PASS**: `kubectl exec` có thể lỗi nếu Pod không tồn tại hoặc container chết.

Xác minh client thực sự chạy:

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- true
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods client-blocked web-primary -o wide
```

So với baseline: chính cặp nguồn–đích này đã hoạt động **trước** policy; hiện tại server vẫn phục vụ `client-allowed`.

### 9.5. Positive control: blocked → other vẫn thành công

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Kỳ vọng `OTHER BACKEND OK`. Nếu client-blocked cũng không tới other, cần điều tra sự cố client/network rộng hơn. Không tuyên bố policy đã đúng chỉ nhờ một request thất bại.

### 9.6. Kết luận giai đoạn ingress

Chỉ đánh dấu kiểm chứng ingress **đạt trong lab** khi:

- Baseline cả bốn luồng thành công.
- allowed → primary thành công sau policy.
- blocked → primary thất bại ở tầng kết nối, không phải chỉ nhận HTTP 403 từ app.
- blocked → other vẫn thành công.
- Pod/labels/IP đúng, CNI enforcement được xác nhận, không có policy allow khác mở luồng.

## 10. Giai đoạn 2: thêm egress isolation và kiểm chứng hai chiều

### 10.1. Chính sách egress cho client-allowed

Mục tiêu: `client-allowed` chỉ được kết nối TCP 80 tới `web-primary` theo selector trong namespace lab. `client-blocked` vẫn không bị egress policy mới chọn.

Lưu `np-egress-allow-primary.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-client-egress-only-primary
  namespace: policy-verification-lab
spec:
  podSelector:
    matchLabels:
      access: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: web-primary
      ports:
        - protocol: TCP
          port: 80
```

Với policy này, client-allowed bị egress-isolated; chỉ đích `app=web-primary` TCP 80 được phép. **DNS không nằm trong allow rules**, nên phép thử bằng tên Service có thể thất bại dù Pod IP được phép.

### 10.2. Áp dụng an toàn

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f np-egress-allow-primary.yaml
kubectl --context=kind-lab-k8s apply \
  -f np-egress-allow-primary.yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies -o wide
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicy approved-client-egress-only-primary -o yaml
```

### 10.3. Positive test: allowed → primary vẫn thành công

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-allowed -c client -- \
  wget -T 5 -qO- "http://$PRIMARY_IP:80/"
```

Kỳ vọng `PRIMARY BACKEND OK`. Ở đây **egress của nguồn** và **ingress của đích** đều có allow rule phù hợp.

### 10.4. Negative test: allowed → other bị chặn

```bash
if kubectl --context=kind-lab-k8s -n policy-verification-lab \
     exec pod/client-allowed -c client -- \
     wget -T 5 -qO- "http://$OTHER_IP:80/"; then
  echo "UNEXPECTED: approved client reached other backend"
else
  echo "Denial candidate: verify egress rule and controls"
fi
```

Cặp allowed → other **đã thành công** ở baseline và sau giai đoạn 1. Nếu chỉ sau egress policy nó mới thất bại, trong khi positive controls vẫn thành công, có bằng chứng mạnh hơn cho tác động của policy.

### 10.5. Positive control: blocked → other vẫn thành công

```bash
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  exec pod/client-blocked -c client -- \
  wget -T 5 -qO- "http://$OTHER_IP:80/"
```

Kỳ vọng `OTHER BACKEND OK`. `client-blocked` không bị egress policy mới chọn; `web-other` không bị ingress policy cũ chọn.

Lặp negative blocked → primary nếu cần, để xác nhận policy ingress không bị ảnh hưởng.

### 10.6. Ma trận hoàn chỉnh

| Luồng | Sau ingress + egress | Quy tắc |
| --- | --- | --- |
| allowed → primary | **PASS** | Egress nguồn và ingress đích đều cho phép |
| blocked → primary | **DENY** | Ingress primary không cho nguồn `access=blocked` |
| allowed → other | **DENY** | Egress allowed client không cho `web-other` |
| blocked → other | **PASS** | Nguồn non-isolated egress, đích non-isolated ingress |

Khi đã đạt kết quả, **chỉ** kết luận cho những cặp Pod, port, namespace và thời điểm đã thử. Không suy rộng rằng mọi luồng toàn cluster đều được kiểm soát.

## 11. DNS, Service VIP và NAT có thể làm test sai

### 11.1. Cô lập egress dễ chặn DNS

Trước khi gọi `http://web-primary:80`, client thường phải phân giải DNS. Egress policy giai đoạn 2 chỉ cho TCP 80 tới Pod primary, nên DNS UDP/TCP 53 có thể bị chặn.

Trong cluster thật, DNS có thể chạy qua:

- CoreDNS/kube-dns Service, DNS Pods trong namespace hệ thống.
- NodeLocal DNSCache với địa chỉ và datapath riêng.
- Cấu hình DNS/sidecar đặc thù của tổ chức.

**Không hardcode một IP DNS hoặc một nhãn Pod nếu chưa kiểm tra cluster.** Ví dụ *đoạn egress minh họa, chỉ phù hợp nếu DNS thật dùng Pod trong `kube-system` có nhãn `k8s-app=kube-dns`*:

```yaml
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

Đây **không phải policy hoàn chỉnh**. NodeLocal DNSCache hoặc cấu trúc DNS khác có thể yêu cầu đường đi/cho phép khác. Đội nền tảng phải xác nhận DNS endpoint và policy phù hợp.

### 11.2. Service VIP khác Pod IP

Khi gọi Service:

```text
Client Pod
  -> DNS (nếu dùng tên)
  -> Service ClusterIP
  -> kube-proxy/eBPF/Service datapath
  -> Endpoint Pod IP
  -> policy datapath và ứng dụng
```

Thứ tự dịch địa chỉ Service VIP, SNAT/DNAT và enforcement có thể khác giữa CNI. Vì thế khi test **peer selector**, trước tiên dùng **Pod IP trực tiếp**, sau đó thử Service/DNS như một kiểm tra riêng. Nếu Pod IP hoạt động mà ClusterIP lỗi, điều tra Service, EndpointSlice và datapath; không vội sửa peer selector.

### 11.3. `ipBlock` với traffic nội bộ cần thận trọng

Pod IP có thể thay đổi khi Pod bị thay. Chọn Pod bằng CIDR dễ sai về vòng đời, quyền và NAT. `ipBlock` thường phù hợp hơn khi kiểm soát external CIDR ổn định và đã hiểu datapath.

Khi cần egress theo tên domain bên ngoài, Kubernetes NetworkPolicy chuẩn **không cung cấp FQDN selector**. Cần firewall/egress gateway hoặc policy mở rộng cụ thể, có chủ sở hữu và kiểm thử riêng.

### 11.4. Không dùng traffic từ node/hostNetwork để kết luận

Pod thường, Pod `hostNetwork` và traffic từ node có thể chịu các quy tắc/datapath khác nhau; NetworkPolicy chuẩn có các ngoại lệ/hạn chế thực thi liên quan node. Thử từ ssh trên node hoặc từ một privileged Pod **không chứng minh** enforcement giữa hai Pod thường.

### 11.5. Kết nối cũ sau policy change

Các CNI có thể xử lý connection tracking khác nhau khi rule thay đổi. Dùng request và kết nối TCP **mới**, chờ propagation có giới hạn, ghi thời điểm test. Không giả định policy mới lập tức cắt mọi TCP connection đang tồn tại.

## 12. Lỗi “policy chặn thành công” giả và cách tránh

### 12.1. Các false positive điển hình

| Triệu chứng | Ngộ nhận | Bằng chứng bổ sung cần có |
| --- | --- | --- |
| `wget` timeout từ blocked client | NetworkPolicy đã drop | Baseline cùng luồng thành công, allowed client còn tới server, blocked client tới other |
| `kubectl exec` báo lỗi | Lưu lượng bị chặn | `kubectl get pod`, `exec -- true`, container status |
| HTTP 403/404 | NetworkPolicy đã chặn | HTTP response đến từ app/proxy; test transport direct Pod IP |
| Service hostname không phân giải | Egress tới backend đã bị chặn | Thử Pod IP, kiểm tra DNS egress/`resolv.conf` |
| Client không kết nối bất kỳ đích nào | Chính sách chặn đích mục tiêu | Kiểm tra client/network/namespace-wide policies |
| `ping` thất bại | TCP/80 chắc chắn bị chặn | Test đúng TCP/80; ICMP behavior khác |
| `kubectl port-forward` thành công | NetworkPolicy cho phép traffic Pod-to-Pod | Chạy từ một client Pod trên datapath bình thường |
| Policy object tồn tại | CNI đã thực thi | Kiểm tra CNI support và traffic thực |
| Log server không có request | Packet chắc chắn bị drop | Kiểm tra client attempt, endpoint, proxy, flow observability |
| Client nhận HTTP 200 | Mọi policy đều đúng | Cần negative tests và xác minh body/đích thực |

### 12.2. Đừng nuốt lỗi bằng `|| true`

Anti-pattern:

```bash
# KHÔNG dùng làm phép chứng minh deny:
kubectl exec pod/client-blocked -- wget http://POD_IP:80/ || true
```

Lệnh cuối luôn có thể trả exit code `0` dù `kubectl exec` không thể chạy. Trong CI, hãy tách:

1. Tiền điều kiện Pod/Service Ready.
2. Baseline positive trước policy.
3. Test âm có command return code riêng và hạn thời gian.
4. Positive control được chạy sau negative test.
5. Báo **PASS**, **FAIL** hoặc **INCONCLUSIVE** với evidence.
6. Cleanup ngay cả khi test fail, sau khi ghi evidence và xác minh đúng namespace.

### 12.3. Negative test không yêu cầu một thông báo lỗi cố định

Một CNI có thể drop silently khiến TCP timeout; plugin khác có thể reject/reset. Tool `wget` có thể in thông báo khác tùy version. Không viết test “chỉ PASS nếu stderr bằng đúng một chuỗi”; dựa trên kết nối không được thiết lập, các đối chứng và CNI verdict logs khi sẵn có.

## 13. Runbook xử lý kết quả sai ma trận

### 13.1. Mười bước điều tra

1. **Đúng context, namespace, Pod UID/IP?** Đừng dùng IP trước khi Pod recreation.
2. **Pod có Ready?** `kubectl get pods -o wide`, `describe pod`, image pull, scheduling.
3. **Ứng dụng có lắng nghe đúng port?** Positive request tới Pod IP đã biết từ nguồn cho phép.
4. **`spec.podSelector` chọn đúng đích/nguồn?** Đối chiếu Pod labels thực tế.
5. **`policyTypes` đúng chiều?** Ingress server, egress client, hoặc cả hai.
6. **`from/to` có đúng namespace/Pod selector?** Kiểm tra AND/OR và các selector rỗng.
7. **Có policy khác đang allow không?** NetworkPolicy chuẩn là union rules.
8. **CNI thực thi NetworkPolicy không?** Xem tài liệu phiên bản, trạng thái agent và flow logs nếu được cấp phép.
9. **DNS/Service/NAT có làm sai phép thử?** So Pod IP với ClusterIP và DNS name.
10. **Sửa từ nguồn manifest/GitOps**, chạy lại toàn bộ baseline/positive/negative/controls và giám sát lỗi ứng dụng.

### 13.2. Lệnh đọc phù hợp

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods -o wide --show-labels
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get networkpolicies -o yaml
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  describe networkpolicy primary-ingress-allow-approved
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  describe pod web-primary
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get services,endpointslices
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get events --sort-by=.metadata.creationTimestamp
```

`kubectl describe networkpolicy` giúp đọc rule, **không** là bằng chứng datapath drop. Kubernetes Events cũng không nhất thiết ghi từng flow bị chặn; các plugin có thể có flow logs/policy verdict riêng cần quyền phù hợp.

### 13.3. Bảng lỗi thường gặp

| Kết quả không đúng | Khả năng đáng xét | Hướng xác minh |
| --- | --- | --- |
| Blocked → primary vẫn PASS | Label/selector sai, policy khác allow, CNI không enforcement | Đọc tất cả policies, labels, plugin support |
| Allowed → primary bị chặn | Thiếu ingress/egress allow, server lỗi | Kiểm tra hai chiều, baseline và Pod Ready |
| Allowed → other vẫn PASS sau egress policy | Egress selector sai, policy khác mở đích, stale connections | Đọc policy khác, tạo connection mới |
| Blocked → other FAIL | Client bị hỏng hoặc có thêm policy mặc dù đích là đối chứng | Đọc all policies, client status và CNI |
| Pod IP OK, Service name FAIL | DNS hoặc Service VIP route/egress | `nslookup`, Service EndpointSlice, Pod IP |
| Một node khác hành vi | CNI policy propagation/agent, node datapath | Pod placement, logs/metrics plugin |
| Deny có HTTP response 403 | Auth ở app/Gateway, chưa chắc network deny | Inspect HTTP body/headers, direct Pod IP |
| `NetworkPolicy` tồn tại nhưng không có status | Đây thường là hành vi bình thường của API chuẩn | Traffic probes và CNI observability |
| DNS mất sau default deny egress | Thiếu allow UDP/TCP 53 theo DNS topology | Đọc DNS setup thực, bổ sung scoped rule |
| Policy đổi nhưng existing TCP vẫn hoạt động | Conntrack và hành vi áp lên kết nối đã lập | Tạo kết nối mới và kiểm tra CNI semantics |

### 13.4. Một báo cáo kết quả có thể tái hiện

```text
Context/namespace:
CNI / policy enforcement capability:
Thời điểm apply và test:
Source Pod UID/IP/labels/node:
Destination Pod UID/IP/labels/node:
Protocol/port:
Policy names và policyTypes:
Baseline result:
Expected ALLOW/DENY:
Actual exit status / HTTP body:
Positive control:
Negative control:
Relevant other policies:
Verdict: VERIFIED / FAILED / INCONCLUSIVE
```

Chọn `INCONCLUSIVE` nếu baseline không đạt, Pod chưa khỏe hoặc chưa thể xác nhận CNI enforcement. Không biến mọi lỗi shell thành “deny test PASS”.

## 14. Áp dụng trong production và CI/CD

### 14.1. Trước tiên lập bản đồ luồng hợp lệ

| Nguồn | Đích | Port | Vai trò |
| --- | --- | --- | --- |
| frontend | API | TCP 8080 | Request nghiệp vụ |
| ingress/Gateway controller | web backend | TCP 80/443 | HTTP routing |
| monitoring collector | metrics endpoint | TCP 9090 | Scrape metrics |
| app | cluster DNS | UDP/TCP 53 | Service discovery |
| app | database | TCP 5432 | Data access |
| app | identity/external service | Theo API thật | Auth/token/secret retrieval |

Chỉ là ví dụ; áp production phải đo lưu lượng thực và thống nhất với application/platform owners. Nếu áp deny egress mà quên DNS, metrics hoặc external identity, hệ thống có thể lỗi dù Pod vẫn Running.

### 14.2. Rollout theo pha

1. Inventory luồng ứng dụng qua logs/metrics/kiến trúc.
2. Xác định nguồn và đích bằng namespace/Pod labels ổn định.
3. Kiểm tra policy hiện có và CNI feature support.
4. Viết allow rules tối thiểu và chuẩn bị positive/negative tests trước khi isolate.
5. Chạy trên staging/canary hoặc namespace riêng; xác minh baseline.
6. Áp policy dần và chạy lại toàn bộ ma trận; kiểm tra DNS/Service/health.
7. Giám sát HTTP errors, timeouts, denied flows, readiness và SLO.
8. Rollback qua GitOps/source of truth nếu làm mất traffic hợp lệ.
9. Đánh giá lại ranh giới bảo mật khi labels/namespaces hoặc topology thay đổi.

Không áp một policy `default-deny` duy nhất lên toàn cluster để “kiểm tra nhanh”. Kubernetes Namespace object tự thân **không** phải một firewall.

### 14.3. Nguyên tắc CI kiểm thử đáng tin

Một pipeline nên kiểm tra:

```mermaid
flowchart TD
  A["Tạo namespace lab riêng"] --> B["Tạo bốn Pod và chờ Ready"]
  B --> C{"Bốn baseline TCP 80 đều PASS?"}
  C -->|Không| X["INCONCLUSIVE hoặc FAIL, không chứng nhận"]
  C -->|Có| D["Áp ingress policy và đợi propagation"]
  D --> E{"Allowed primary PASS, blocked primary DENY, blocked other PASS?"}
  E -->|Không| X
  E -->|Có| F["Áp egress policy và đợi propagation"]
  F --> G{"Allowed primary PASS, allowed other DENY, blocked other PASS?"}
  G -->|Không| X
  G -->|Có| H["Ghi evidence và cleanup đúng scope"]
```

Dùng timeout/retry hữu hạn, kết nối mới cho mỗi thử nghiệm và **phân biệt lỗi exec với lỗi TCP**. Không bao giờ để test âm PASS chỉ vì `kubectl exec` gặp NotFound.

### 14.4. Quyền gán nhãn là một phần của bảo mật

Nếu NetworkPolicy tin nhãn `role=trusted`, một người có quyền tạo Pod với nhãn đó có thể tự tìm cách thuộc nhóm được allow. Cần xem:

- Ai có quyền `create/patch pods` hoặc sửa Pod template?
- Ai có quyền gắn nhãn namespace mà `namespaceSelector` tin cậy?
- Có admission/policy bảo vệ labels nhạy cảm không?
- Các selector có đủ hẹp để không mở quyền cho Pod không liên quan?
- Ứng dụng đã có TLS/mTLS, authentication và authorization độc lập chưa?

NetworkPolicy không cấp định danh người dùng và không thay thế kiểm soát truy cập nghiệp vụ.

### 14.5. CNI extensions cần được phân biệt

Một số sản phẩm CNI có CRD cho FQDN policy, L7 HTTP, global deny, service identity, rule priority hoặc flow observation. Chúng có API/semantics riêng và có thể ảnh hưởng luồng ngoài những NetworkPolicy chuẩn.

Không mặc định tính năng extension có trên mọi cluster; khi áp dụng, nêu rõ controller/version, owner, điều kiện kiểm thử và đường rollback. Bài này dùng **Kubernetes NetworkPolicy chuẩn** làm nền.

## 15. Các kịch bản mở rộng cần kiểm tra đúng nguồn

### 15.1. Cross-namespace: kết hợp namespace và Pod labels

Một backend namespace `backend` chỉ cho frontend namespace `frontend`, Pod mang `app=web`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-api
  namespace: backend
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: frontend
          podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 8080
```

Manifest **minh họa**, không dùng cho lab chính. Kubernetes hiện đại thường có nhãn namespace `kubernetes.io/metadata.name`; kiểm tra nhãn của cluster trước khi dùng. Đừng nghĩ `podSelector` đơn lẻ sẽ chọn Pod ở namespace khác.

**Test đúng:** frontend Pod tới API Pod qua TCP 8080 phải PASS; Pod ở namespace không được phép tới cùng API Pod/port phải DENY; cả hai cần đối chứng.

### 15.2. Traffic từ ingress controller

Ingress/Gateway controller có thể chạy ở namespace riêng hoặc cloud network. Backend áp NetworkPolicy ingress có thể chặn traffic từ controller, dù Ingress/Gateway route đã Accepted/Programmed.

Cần xác định **nguồn traffic thực** (Pod controller, node hoặc LB), port backend, NetworkPolicy selector và CNI semantics. Không đơn giản mở `namespaceSelector: {}` cho mọi nguồn chỉ để chữa một lỗi HTTP 503/504.

### 15.3. Jobs, Deployments và Pod thay thế

Pod IP có thể đổi khi Deployment/ReplicaSet hoặc Job tạo Pod mới. NetworkPolicy chọn **labels của Pod hiện tại** chứ không khóa vào Pod IP cũ.

Với workload có controller, giữ labels trong `spec.template.metadata.labels`, đọc Pod UID/IP trước từng lần test. Với Job/CronJob ngắn hạn, dùng test Pod có tuổi thọ đủ dài, ghi thời gian/UID, không kết luận từ Pod đã bị TTL dọn.

## 16. Dọn dẹp lab an toàn

Trước khi xóa, kiểm tra context và resources:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n policy-verification-lab \
  get pods,services,configmaps,networkpolicies
kubectl --context=kind-lab-k8s get namespace policy-verification-lab
```

**Chỉ khi** `policy-verification-lab` được tạo riêng cho bài, không có resource/dữ liệu người khác, và bạn có quyền xóa:

```bash
kubectl --context=kind-lab-k8s delete namespace policy-verification-lab
```

Xóa namespace sẽ yêu cầu xóa **mọi tài nguyên namespaced** ở đó. Với namespace dùng chung, không xóa namespace; chỉ xóa những Pod, Service, ConfigMap và NetworkPolicy lab đã xác minh owner.

Không gỡ CNI, xóa policy hệ thống, tắt enforcement hoặc sửa node firewall trong cleanup. Các file YAML trên máy người học không bị xóa bởi lệnh này.

## 17. Bài tập kiểm tra và tình huống

### Bài 1 — Chỉ negative test có đủ không?

Một Pod gọi tới API `10.244.0.42:80` bị timeout sau apply, nhưng trước đó chưa thử thành công. Hãy liệt kê các nguyên nhân thay thế và thiết kế baseline + hai phép đối chứng trước khi ghi “policy chặn đúng”.

### Bài 2 — Tính hợp của policies

Policy A cho `access=allowed` vào API TCP 80; policy B cho `access=blocked` vào cùng API TCP 80. Có thể thêm policy default-deny để phủ nhận B không? Luồng `access=blocked` được phép theo API chuẩn hay không?

### Bài 3 — Phân biệt AND/OR

So sánh peer có **cùng phần tử** `namespaceSelector: team=store` và `podSelector: role=frontend` với hai peer riêng. Hãy liệt kê chính xác tập Pod được phép ở mỗi cách.

### Bài 4 — `ingress: []` và `ingress: - {}`

Trong một policy chọn tất cả Pod và `policyTypes: [Ingress]`, hai cấu trúc trên có thể tạo kết quả trái ngược ra sao? Hãy chỉ ra nguy cơ indentation/YAML code review.

### Bài 5 — Hai chiều cùng isolated

Client A bị egress-isolated nhưng không được allow tới Server B. Server B ingress-isolated và có allow từ A. Kết nối có thành công không? Vì sao chỉ nhìn server policy là thiếu?

### Bài 6 — DNS sau deny egress

`wget http://POD_IP:80` thành công, nhưng `wget http://service-name:80` thất bại. Những nguyên nhân DNS/NAT/EndpointSlice nào cần kiểm tra và tại sao không nên hardcode rule DNS của cluster khác?

### Bài 7 — HTTP 403 không chứng minh NetworkPolicy

Client không được phép nhận HTTP 403 do backend sinh ra. Điều đó nói gì về kết nối TCP? Cần thay test như thế nào để phân biệt application authorization với packet drop?

### Bài 8 — CNI không thực thi

Policy object đúng và Pod labels đúng nhưng blocked client vẫn đến primary. Nêu năm nguyên nhân khả dĩ, bao gồm CNI mode, policy khác và kết nối đã thiết lập.

### Bài 9 — Một positive control thiếu

Sau ingress policy, blocked client không đến primary; allowed client cũng không đến primary; blocked client vẫn đến other. Có thể đánh dấu PASS không? Cần sửa gì để luồng hợp lệ phục hồi?

### Bài 10 — Nhãn bảo mật bị lạm dụng

Rule chỉ cho `role=trusted`, nhưng mọi developer có thể tự tạo Pod mang nhãn `role=trusted`. Đề xuất RBAC/admission/label governance và các tầng bảo vệ ứng dụng độc lập.

### Bài 11 — CI automation

Thiết kế giả mã gồm: tạo namespace riêng, baseline bốn luồng, apply ingress/egress, test đủ ma trận, xác nhận Pod health, report PASS/FAIL/INCONCLUSIVE, timeout có giới hạn và cleanup dù test thất bại. Vì sao `|| true` tạo false positive?

### Bài 12 — Rollout production

Một namespace có API, database, DNS, metrics, ingress controller và external identity service. Hãy lập bảng luồng cần thiết, chọn chính sách allow, đặt negative tests và mô tả canary, SLO, rollback để tránh gây outage khi áp default deny.

## 18. Ghi nhớ trọng tâm và tài liệu tham khảo

- **Luôn có positive và negative tests**, baseline trước policy và đối chứng từ client/đích khác.
- **NetworkPolicy là khai báo**, cần CNI thực thi; việc API server chấp nhận YAML không chứng minh packet đã bị lọc.
- **Ingress và egress cô lập độc lập**, một kết nối cần được cho phép ở mọi chiều đang isolated.
- **Các allow rules cộng gộp**. Một policy deny-all không phủ nhận allow rules khác trong Kubernetes NetworkPolicy chuẩn.
- **AND/OR quan trọng:** `namespaceSelector` và `podSelector` trong một peer là AND; hai peer riêng là OR.
- **`ingress: []` khác `ingress: - {}`**; định dạng YAML sai có thể mở quyền ngoài dự kiến.
- **Dùng Pod IP để kiểm chứng peer matching**, sau đó thử Service/DNS riêng; CNI/NAT có thể ảnh hưởng kết quả ClusterIP.
- **Không dùng ping, port-forward, HTTP 403 hoặc exit code lỗi của kubectl làm bằng chứng duy nhất**.
- **Khi isolate egress, phải thiết kế DNS và các dependency khác**, không hardcode một DNS topology chưa xác minh.
- **Labels, quyền tạo Pod và admission cũng là ranh giới bảo mật**, NetworkPolicy không thay TLS/auth và RBAC.
- **Áp dụng an toàn:** giới hạn namespace lab, staged rollout, telemetry, rollback từ nguồn sự thật và cleanup có kiểm soát.

### Tài liệu tham khảo

- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
- [Kubernetes — Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
- [Kubernetes — Debugging DNS Resolution](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
