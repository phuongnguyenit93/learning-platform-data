# Thiết lập mặc định chặn rồi mở đúng luồng cần thiết

> **Chương: NetworkPolicy.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc vận hành an toàn. Chủ đề là thiết kế mô hình **default-deny rồi chỉ allow những luồng có lý do nghiệp vụ**, kiểm thử từng bước để không vô tình cắt DNS, database, giám sát hoặc lưu lượng thiết yếu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích tại sao một namespace **không tự bị cô lập mạng** và cách `NetworkPolicy` làm Pod trở thành đối tượng bị cô lập theo **Ingress**, **Egress** hoặc cả hai.
2. Viết đúng hai policy mặc định chặn chiều vào/ra, hiểu ngữ nghĩa `podSelector: {}`, `policyTypes`, và danh sách `ingress/egress` rỗng.
3. Lập **ma trận luồng cần thiết** trước khi chặn, có nguồn, đích, namespace, cổng, giao thức, lý do và phương pháp xác minh.
4. Cấu hình allow tối thiểu cho **DNS (UDP/TCP 53)** và **client → web (TCP/80 trên Pod)**; hiểu rằng Service port có thể khác Pod port.
5. Phân biệt phép **AND** giữa `namespaceSelector` và `podSelector` trong cùng một peer với phép **OR** giữa các peer; tránh mở rộng quyền vô tình.
6. Nêu giới hạn của NetworkPolicy chuẩn: yêu cầu CNI hỗ trợ enforcement, ngữ nghĩa cộng dồn policy, không có rule deny ưu tiên, không mặc định kiểm soát L7/FQDN, các ngoại lệ node/hostNetwork/NAT.
7. Thực hành một lab triển khai default-deny có kiểm soát, chỉ mở các đường đã kiểm kê, so sánh client hợp lệ và client không được phép, rồi khôi phục tài nguyên.
8. Chẩn đoán khi DNS được nhưng HTTP không được, áp policy mà không thấy tác dụng, hoặc kết nối cũ vẫn hoạt động sau khi thay policy.

## 1. Tư duy zero trust ở mức đường mạng Pod

Theo mô hình Kubernetes thông thường, các Pod có thể giao tiếp qua mạng nếu dataplane cho phép. **Namespace chỉ tổ chức tên và phân quyền API; nó không mặc định tạo firewall giữa các Pod.** NetworkPolicy được dùng để mô tả các kết nối L3/L4 được phép dựa trên nhãn Pod, nhãn namespace, CIDR, giao thức và cổng.

Mục tiêu của mô hình **default-deny rồi allow chính xác** không phải làm mọi Pod không thể giao tiếp, mà là chuyển từ câu hỏi “có cần cấm gì không?” sang:

> **Pod nào cần liên lạc với Pod/dịch vụ nào, trên cổng và giao thức nào, vì yêu cầu vận hành hay nghiệp vụ gì?**

Ví dụ một ứng dụng gồm frontend, API và database:

| Luồng | Nguồn | Đích | Giao thức/port đích | Có cần thiết? |
|---|---|---|---|---|
| Client frontend → API | Pod `app=frontend` | Pod `app=api` | TCP/8080 | Có; ứng dụng gọi API. |
| API → database | Pod `app=api` | Pod `app=db` | TCP/5432 | Có; truy vấn dữ liệu. |
| Frontend → database | Pod `app=frontend` | Pod `app=db` | TCP/5432 | Không theo thiết kế thông thường. |
| Ứng dụng → DNS | Pod cần phân giải tên | Resolver được cluster cấu hình | UDP/TCP 53 hoặc đường DNS đã công bố | Có khi dùng DNS. |
| Bất kỳ Pod → bất kỳ Pod | Mọi nguồn | Mọi đích | Mọi cổng | Không; quá rộng để duy trì. |
| Giám sát → ứng dụng | Pod collector được cấp quyền | Pod có endpoint metrics | TCP/port metrics cụ thể | Có nếu tổ chức sử dụng. |

**Không áp một ma trận ví dụ lên production nguyên xi.** Hãy thu danh sách kết nối thật, xác nhận với chủ sở hữu workload và đối chiếu luồng nền như DNS, admission/sidecar, identity provider, external API, metrics và control-plane traffic.

### 1.1 Sơ đồ luồng và hai chiều phải được phép

```mermaid
flowchart LR
    C["Frontend Pod<br/>app=frontend"] -->|"TCP/8080"| A["API Pod<br/>app=api"]
    A -->|"TCP/5432"| D["DB Pod<br/>app=db"]
    C -->|"UDP/TCP 53"| N["DNS resolver"]
    A -->|"UDP/TCP 53"| N
    C -. "Không có allow" .-> D
```

Với một kết nối từ Pod A đến Pod B, khi các policy áp dụng:

- **Egress của Pod A** phải cho phép tới đích và port đó nếu A bị cô lập Egress.
- **Ingress của Pod B** phải cho phép nguồn và port đó nếu B bị cô lập Ingress.
- Nếu một chiều **không bị cô lập**, chiều đó theo NetworkPolicy chuẩn không cần allow rule bổ sung.
- Traffic phản hồi của **kết nối đã được phép** thường được xử lý theo cơ chế stateful/connection tracking; không cần viết cặp rule đảo chiều chỉ để trả lời một kết nối TCP thông thường. Những chi tiết đặc biệt vẫn phụ thuộc plugin.

Một policy chỉ cho phép ingress vào API **không thể vượt qua** việc frontend bị default-deny egress mà chưa có allow tương ứng. Ngược lại, chỉ mở egress frontend không bảo đảm API sẽ nhận traffic nếu API đang bị default-deny ingress.

## 2. NetworkPolicy thực thi như thế nào?

### 2.1 API lưu chính sách; plugin mạng phải enforce

NetworkPolicy thuộc `networking.k8s.io/v1`. API server nhận đối tượng và CNI/network dataplane có khả năng NetworkPolicy sẽ dùng nó để thiết lập luật thực tế.

| Lớp | Trách nhiệm | Chưa bảo đảm |
|---|---|---|
| Kubernetes API | Validate cơ bản, lưu `NetworkPolicy`, thực thi RBAC/admission. | Gói tin đã bị chặn hoặc được phép đúng. |
| CNI/NetworkPolicy engine | Chọn endpoint theo selector và lập trình packet filtering. | Ứng dụng nghe port, DNS chạy hoặc backend Ready. |
| Service/dataplane | Chuyển Service IP/port đến Pod backend phù hợp. | Tự bỏ qua policy khi Service có endpoint. |
| DNS cluster | Phân giải Service name hoặc tên ngoài. | Luồng TCP/UDP đến Service/backend được cho phép. |
| Ứng dụng | Listen và trả dữ liệu theo giao thức. | Network policy thay cho authentication/TLS. |

**Quan trọng:** có CNI tạo Pod IP **không đồng nghĩa** CNI hỗ trợ Kubernetes NetworkPolicy. Một số plugin chuyên về kết nối Pod nhưng không enforce NetworkPolicy tiêu chuẩn nếu thiếu thành phần chính sách phù hợp. Vì vậy:

- `kubectl apply -f policy.yaml` thành công **không phải bằng chứng đã chặn**.
- `kubectl get networkpolicy` chỉ chứng minh object có trong API.
- Cần xác nhận plugin/cấu hình/version **thực thi** và có test lưu lượng thực từ Pod đúng nhãn, namespace, node.
- Không cài CNI thứ hai hoặc sửa daemon mạng production chỉ vì lab chưa enforce; đó là quyết định của đội nền tảng.

### 2.2 Policy là namespaced, Pod selector áp lên đích được chọn

Ví dụ:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: isolate-web-ingress
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress: []
```

Policy ở namespace `np-lab` **chọn những Pod có `app=web` trong np-lab**, làm chúng bị cô lập ingress và không khai báo nguồn nào được phép đi vào theo chính policy này.

Nhưng nếu **một NetworkPolicy khác** cũng chọn các Pod web và có rule allow, kết nối thỏa rule đó **vẫn được cho phép**. Đây không phải cơ chế “deny luôn thắng allow”.

### 2.3 Union allow, không có thứ tự rule deny ưu tiên

Giả sử cùng Pod `app=web` bị chọn bởi ba policy:

- Policy A: mặc định deny ingress (không có allow rule).
- Policy B: allow ingress từ `role=frontend` trên TCP/80.
- Policy C: allow ingress từ `role=monitor` trên TCP/9090.

Kết quả là **hợp các rule được phép** từ B và C. Policy A chỉ đặt trạng thái cô lập, **không phủ định** quyền của B hoặc C.

**Vì vậy:**

1. Không thể dùng policy “deny all” để thu hồi một allow rộng do policy khác vẫn đang cấp.
2. Khi một client bất ngờ truy cập được, phải liệt kê **mọi policy đang chọn Pod đó**, không chỉ policy vừa apply.
3. NetworkPolicy tiêu chuẩn không có trường `action: Deny` với precedence/priority dùng như một firewall truyền thống. CNI-specific policies có thể có deny/priority riêng, nhưng đó **không phải** tài nguyên NetworkPolicy chuẩn.

## 3. Hai manifest default-deny tối thiểu

### 3.1 Mặc định chặn mọi ingress vào Pod trong namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
  ingress: []
```

- `podSelector: {}` chọn **tất cả Pod trong namespace np-lab**, không chọn toàn cluster.
- `policyTypes: [Ingress]` cô lập **chiều vào** Pod được chọn.
- `ingress: []` không mở bất kỳ nguồn nào theo policy này.
- Egress của các Pod vẫn **chưa bị cô lập chỉ vì policy trên**.

Có thể lược bỏ `ingress` hoàn toàn trong manifest deny ingress, nhưng ghi `[]` giúp người học thấy không có rule allow.

### 3.2 Mặc định chặn mọi egress từ Pod trong namespace

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Egress
  egress: []
```

- `policyTypes: [Egress]` cô lập **chiều ra**.
- `egress: []` không mở đường đi tới Pod, DNS, IP ngoài hay Service theo policy này.
- Ingress vẫn cần xét riêng; không có nghĩa đã default-deny cả hai chiều.

Có thể kết hợp hai hướng trong **một** policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: np-lab
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
  ingress: []
  egress: []
```

Trong lab phần sau dùng **hai policy riêng** để người học quan sát tác động từng chiều. **Không apply đồng thời bản kết hợp và hai bản riêng chỉ vì tưởng cần đủ ba**: chúng trùng phạm vi cô lập, làm manifest khó quản trị, dù ngữ nghĩa allow-union vẫn giữ nguyên.

### 3.3 Tác động ngay khi chặn không có allow

Một policy default-deny áp vào namespace có thể làm đứt:

- Service gọi API/database; ứng dụng có thể mất kết nối mới.
- DNS nếu egress tới resolver bị cô lập và không có allow.
- Gọi OAuth/OIDC, API cloud, payment gateway, storage gateway hoặc webhook từ Pod.
- Scraping từ Prometheus/collector hoặc kết nối của sidecar/service mesh.
- Tiến trình bootstrap/init cần network để hoàn tất khởi động.
- Đường metrics/health ngoại tuyến hoặc một số traffic bị áp policy theo cách CNI cụ thể.

**Cảnh báo riêng:** trong Kubernetes, một số traffic từ node/kubelet đến Pod, `hostNetwork`, loopback và quá trình xử lý NAT có đặc điểm/ngoại lệ riêng. Không hứa rằng NetworkPolicy tiêu chuẩn sẽ chặn được *mọi* kết nối từ host/node hoặc mọi đường tới control plane. Cần đọc tài liệu CNI của cluster và kiểm chứng thực tế.

## 4. Trước khi chặn: lập ma trận luồng tối thiểu

Một thiết kế có thể kiểm thử cần **danh sách dependency** chứ không chỉ vài YAML. Mỗi dòng phải có nguồn, đích, protocol, cổng, thời điểm và lý do.

| Trường cần ghi | Ví dụ tốt | Vì sao quan trọng |
|---|---|---|
| Namespace nguồn | `frontend-prod` | Tránh cùng nhãn `app=frontend` ở namespace ngoài ý muốn. |
| Pod label nguồn | `app=frontend, role=caller` | Có thể đổi IP mà không phải sửa allowlist. |
| Namespace đích | `api-prod` | Xác định phạm vi backend. |
| Pod label đích | `app=api` | Policy dựa trên identity nhãn, không cứng hóa Pod IP. |
| Cổng đích/protocol | `TCP/8080` | Cổng ứng dụng backend; không sao chép nhầm cổng public Service. |
| Chiều cần mở | Egress nguồn và Ingress đích | Kết nối mới phải thỏa cả hai chiều cô lập. |
| Phụ thuộc DNS | Resolver node-local hoặc CoreDNS | Không thể hard-code DNS IP của cluster khác. |
| Tín hiệu xác minh | HTTP status, TCP connect, app metric | `kubectl apply` không chứng minh packet path. |
| Owner/rollback | Nhóm ứng dụng + bản policy cũ | Có người chịu trách nhiệm khi mất traffic. |

### 4.1 Cách tìm dependency đang tồn tại

Phối hợp với đội platform và ứng dụng để quan sát:

1. Lưu lượng thực tế từ flow logs/metrics của CNI nếu có.
2. OpenTelemetry/tracing ứng dụng và cấu hình connection pool.
3. Service/Ingress/Gateway/EndpointSlice, app configs, DNS name đã dùng.
4. Dependency ngoại tuyến: OIDC, KMS, artifact server, message broker, telemetry.
5. Traffic startup/cronjob hiếm khi chạy; chỉ quan sát một giờ không bảo đảm đủ.
6. Lưu lượng ingress vào Pod từ namespace giám sát, autoscaler hoặc controller.
7. Các tác động theo node/zone/dual-stack và NetworkPolicy của plugin hiện tại.

**Không in token, Authorization header hay dữ liệu nhạy cảm** từ flow log/packet capture vào tài liệu hoặc ticket. Luồng có thể được mô tả bằng namespace/labels/IP/port/timestamp và quyết định allow/deny.

### 4.2 Tại sao dry-run chưa đủ?

`kubectl apply --dry-run=server` giúp kiểm tra schema/RBAC/admission nhưng **không mô phỏng gói tin bị chặn**. Kubernetes NetworkPolicy chuẩn không có “audit-only mode” dùng chung cho mọi plugin. Một số CNI cung cấp policy trace hoặc mô phỏng theo plugin; nếu có, dùng **đúng công cụ/version** đã được đội platform phê duyệt.

Chiến lược an toàn thường là: **kiểm kê → chuẩn bị allow → kiểm tra trên lab/canary → áp cô lập từng phần → kiểm thử kết nối mới → giám sát → mở rộng phạm vi**. Trên production, áp default-deny ngay cả namespace trước rồi mới tìm hiểu dependency là cách dễ gây outage.

## 5. Mở đúng đường đến web: Ingress cho một nhóm client

Giả sử trong namespace `np-lab`:

- Pod web có nhãn `app: web`, ứng dụng thật nghe TCP/80.
- Client được phép có nhãn `role: allowed`.
- Client không được phép có nhãn `role: denied`.
- Client truy cập qua Service `web:8080`, Service map đến Pod TCP/80.

Allow chỉ từ Pod `role=allowed` cùng namespace vào web TCP/80:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-to-web
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: allowed
      ports:
        - protocol: TCP
          port: 80
```

**Đọc đúng manifest:**

- `spec.podSelector` bên ngoài chọn **Pod đích là web**.
- `ingress[].from[].podSelector` chọn **Pod nguồn được phép**.
- Không có `namespaceSelector`, nguồn nằm **trong cùng namespace np-lab**.
- `ports[].port: 80` là **cổng đích tại Pod web**, không phải `Service.spec.ports[].port: 8080`.
- Policy này không cần nhắc lại mọi default-deny; nó tạo **ngoại lệ allow** cho các Pod web đang bị cô lập ingress.
- Nó không mở egress của client nếu client đã bị cô lập egress; cần allow riêng ở bước tiếp theo.

**Tại sao không dùng `from: []`?** Một rule thiếu peers hoặc một cấu trúc `from` rỗng có thể mang ngữ nghĩa rất khác tùy vị trí và schema. Trong NetworkPolicy, **bỏ hoàn toàn `from` trong một ingress rule** có nghĩa không giới hạn nguồn cho rule đó, nên có thể mở rộng toàn bộ nguồn vào port 80. Tránh dùng rule rỗng khi ý định là “chặn tất cả”; hãy dùng `ingress: []` ở cấp policy và các `from` selector tường minh cho ngoại lệ.

## 6. Mở egress đúng đường: từ client tới Pod web

Sau default-deny egress của namespace, Pod `role=allowed` cũng không thể gửi kết nối mới nếu chưa có rule. Cho phép nó gọi Pod web TCP/80:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-egress-to-web
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      role: allowed
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: web
      ports:
        - protocol: TCP
          port: 80
```

**Phối hợp hai chiều:**

```mermaid
flowchart LR
    A["client-allowed<br/>role=allowed"] -->|"Egress TCP/80 được mở"| P["Egress policy"]
    P -->|"Kết nối tới web"| I["Ingress policy<br/>chỉ nhận role=allowed"]
    I --> W["Pod web<br/>app=web, TCP/80"]
    B["client-denied<br/>role=denied"] -. "Không có allow egress/ingress" .-> W
```

Ở môi trường dùng Service `web:8080`, dataplane chuyển tới endpoint PodIP:80. **NetworkPolicy đích cần được kiểm thử theo cách CNI xử lý Service NAT**: nhiều CNI áp selector trên Pod đích, nhưng thứ tự translation/policy không giống nhau trong mọi triển khai. Vì vậy test cả `PodIP:80` trực tiếp và `web:8080`; không suy rằng allow `TCP/8080` là đúng chỉ vì client gọi Service port 8080.

### 6.1 Lưu lượng phản hồi có cần Egress riêng từ web không?

Với kết nối TCP do client được phép khởi tạo, phản hồi từ web về client thường được dataplane nhìn như **response traffic của kết nối đã cho phép**. Kubernetes NetworkPolicy được thiết kế theo hướng cho phép phản hồi của kết nối được phép; thông thường **không cần** thêm allow egress web → client chỉ để gửi HTTP response. Tuy vậy:

- Web **chủ động mở kết nối mới** tới database, API ngoài hoặc metrics collector thì đó là luồng egress mới, cần allow riêng.
- CNI/hostNetwork/service mesh hoặc conntrack đặc thù có thể cần xem xét trong thực tế.
- Không lạm dụng một policy egress “allow tất cả” trên web chỉ vì app trả response thất bại; chẩn đoán trước.

## 7. DNS: đường hay bị quên khi bật default-deny Egress

Khi Pod gọi `http://web.np-lab.svc.cluster.local:8080/`, nó cần **phân giải DNS** trước khi mở kết nối TCP. Một default-deny egress áp trên Pod client có thể chặn yêu cầu DNS.

DNS có thể dùng:

- **CoreDNS Pod** phía sau Service thường tên `kube-dns` trong `kube-system`;
- **NodeLocal DNSCache**: địa chỉ resolver tại node, có thể là địa chỉ link-local hoặc đường host đặc biệt;
- DNS server tùy chỉnh, DNS proxy hoặc cấu hình riêng của managed cluster.

Đừng hard-code `10.96.0.10` hay `169.254.20.10`: đó có thể là IP dùng ở một cluster nhưng không phải mọi cluster.

### 7.1 Quan sát resolver thực của client

```bash
# Dùng Pod lab; xem nameserver/search domains mà Pod thật đang dùng.
kubectl exec -n np-lab client-allowed -- cat /etc/resolv.conf

# Nếu được phép xem DNS system resources:
kubectl get svc -n kube-system
kubectl get pods -n kube-system --show-labels
kubectl get namespace kube-system --show-labels
```

Nếu DNS Pod có nhãn khác, hoặc cluster dùng NodeLocal DNSCache, phần YAML bên dưới **phải điều chỉnh**. Không suy đoán `kube-dns` service name nghĩa là backend Pod phải có nhãn nhất định.

### 7.2 Mẫu allow DNS tới CoreDNS Pod (có điều kiện)

Ví dụ **chỉ phù hợp** khi bạn đã xác minh:

- DNS thực sự được phục vụ bởi Pod trong namespace `kube-system`;
- namespace có nhãn `kubernetes.io/metadata.name: kube-system`;
- DNS Pod có nhãn `k8s-app: kube-dns`;
- CNI hỗ trợ đường policy chọn DNS Pod qua Service theo cấu hình đang chạy.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-allowed-client-dns
  namespace: np-lab
spec:
  podSelector:
    matchLabels:
      role: allowed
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

**Vì sao UDP và TCP?** Truy vấn DNS thường dùng UDP/53, nhưng TCP/53 có thể cần cho phản hồi lớn, retry/truncation hoặc cơ chế resolver. Mở UDP/53 riêng không phải lúc nào cũng đủ.

**Vì sao cả namespace và Pod selector trong cùng một peer?** Ta chỉ mở tới DNS Pod có nhãn đúng **bên trong kube-system**, không mở mọi Pod trong kube-system hoặc mọi Pod cùng nhãn ở namespace khác.

**Khi dùng NodeLocal DNSCache:** resolver có thể là địa chỉ trên node không khớp Pod selector trên. NetworkPolicy tiêu chuẩn có giới hạn về traffic tới node/host và xử lý NAT; cần tham khảo CNI/node DNS deployment, không đơn giản đổi namespace selector hoặc mở toàn bộ CIDR Internet. Một số nền tảng cần rule `ipBlock` theo địa chỉ resolver cụ thể; phải xác minh thứ tự NAT/policy và khả năng enforcement trước khi coi rule đó hiệu lực.

### 7.3 DNS phân giải được không đồng nghĩa HTTP được phép

Khi mở DNS nhưng chưa mở HTTP, client có thể chạy:

```bash
kubectl exec -n np-lab client-allowed -- nslookup web

# Nhưng kết nối HTTP vẫn có thể timeout do egress/ingress web chưa được allow:
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
```

Hãy so ba tầng riêng biệt:

1. `nslookup web`: DNS có trả Service IP?
2. `wget http://<web-pod-ip>:80/`: đường tới Pod backend có được phép?
3. `wget http://web:8080/`: Service mapping + chính sách + backend hoạt động?

Nếu DNS đã trả địa chỉ đúng mà HTTP timeout, **không khắc phục bằng restart CoreDNS trước**.

## 8. Namespace selector và quy tắc AND/OR dễ mắc lỗi

### 8.1 Cho một nhóm client ở namespace khác gọi API

Giả sử:

- Policy nằm trong namespace của Pod đích `api-prod`;
- Nguồn nằm ở namespace có nhãn `team: checkout`;
- Chỉ Pod có nhãn `role: api-caller` mới được gọi.

Rule đúng yêu cầu **đồng thời cả hai điều kiện**:

```yaml
# Trích đoạn NetworkPolicy ở namespace api-prod:
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: checkout
        podSelector:
          matchLabels:
            role: api-caller
    ports:
      - protocol: TCP
        port: 8080
```

**AND trong cùng peer:** các Pod `role=api-caller` **ở những namespace có `team=checkout`**.

Khác hẳn cách viết:

```yaml
# Hai phần tử trong from => OR, phạm vi quyền rộng hơn!
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: checkout
      - podSelector:
          matchLabels:
            role: api-caller
    ports:
      - protocol: TCP
        port: 8080
```

Ở đây **OR giữa các phần tử**:

- **Mọi Pod** từ namespace có `team=checkout`; **hoặc**
- Pod `role=api-caller` trong namespace chứa policy (ở đây `api-prod`).

**Sai indent có thể tạo lỗ hổng quyền.** Trước khi apply, đọc YAML theo **từng dấu gạch ngang** ở `from/to`, xác nhận selector nào chung một phần tử.

### 8.2 Label namespace là dữ liệu phân quyền

Nếu `namespaceSelector` dựa vào `team=checkout`, **ai có quyền đổi nhãn namespace có thể tác động phạm vi traffic được phép**. Quản lý quyền update namespace labels bằng RBAC/admission và review; không coi labels là chứng chỉ danh tính không thể giả.

Tương tự, nếu nhóm bất kỳ có quyền tạo Pod với `role: api-caller` trong namespace được phép, họ có thể nhận quyền network tương ứng. NetworkPolicy không thay xác thực ứng dụng, JWT, mTLS hoặc RBAC.

### 8.3 Sự khác nhau giữa `namespaceSelector: {}` và `podSelector: {}`

- `spec.podSelector: {}` ở **cấp policy** chọn **toàn bộ Pod trong namespace policy**.
- `from: [{podSelector: {}}]` chọn mọi Pod **trong namespace policy** làm nguồn.
- `from: [{namespaceSelector: {}}]` có thể chọn Pod từ **mọi namespace**, không phải chỉ namespace hiện tại.
- `from: [{namespaceSelector: {}, podSelector: {matchLabels: {role: api-caller}}}]` chọn Pod mang label đó ở **mọi namespace**.

Không dùng selector rỗng như giá trị mặc định “an toàn”; ý nghĩa phụ thuộc vị trí và loại selector.

## 9. Mở egress khác: database, giám sát và đích bên ngoài

Mô hình **default-deny** không dừng ở HTTP + DNS. Một ứng dụng production còn cần dependency khác, nhưng không phải dependency nào cũng nên mở.

### 9.1 Ví dụ API → database trong cùng namespace

Giả sử Pod API `app=api` cần mở kết nối tới Pod database `app=db`, TCP/5432:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-api-to-db-egress
  namespace: app-prod
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
    - Egress
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: db
      ports:
        - protocol: TCP
          port: 5432
```

Nếu Pod database cũng bị cô lập ingress, cần một rule **cho phép ingress từ `app=api` tới TCP/5432** ở namespace của database. Ví dụ trên là **mẫu thiết kế**, không phải một phần lab `np-lab`; đừng apply lên `app-prod` thật.

### 9.2 Đích ngoài cluster và IPBlock

Một API có thể cần gọi dịch vụ bên ngoài. NetworkPolicy chuẩn dùng `ipBlock` cho CIDR:

```yaml
# Trích đoạn Egress policy; địa chỉ ví dụ RFC 5737, không route ra Internet thật.
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
    ports:
      - protocol: TCP
        port: 443
```

**Không** dùng dải tài liệu `203.0.113.0/24` để vận hành thật. Ở production, CIDR phải do chủ sở hữu hệ thống xác nhận, được review và có phương án cập nhật khi IP thay đổi.

Các giới hạn:

- NetworkPolicy chuẩn **không hỗ trợ allow theo FQDN/URL path** bằng cách chỉ viết tên miền vào `ipBlock`.
- IP của dịch vụ ngoài có thể thay đổi, dùng nhiều CDN hoặc IPv6; mở một IP tĩnh không nhất thiết đủ.
- NAT/egress gateway/proxy có thể thay đổi địa chỉ đích được dataplane policy nhìn thấy.
- Một số CNI có FQDN policy riêng; phải ghi rõ đây là **extension của plugin**, không phải schema Kubernetes NetworkPolicy tiêu chuẩn.
- Chỉ mở TCP/443 đến một dải lớn không đồng nghĩa đã kiểm soát hostname, TLS identity hay dữ liệu được gửi đi.

### 9.3 Ingress từ hệ thống giám sát

Prometheus/collector muốn scrape metrics của Pod app ở TCP/9090 cần policy ingress tới port đó với nguồn **cụ thể**. Nếu collector ở namespace khác, dùng `namespaceSelector` + `podSelector` trong **cùng một peer**, và kiểm soát nhãn namespace/Pod. Một số agent node-level, hostNetwork và đường kubelet probe có ngữ nghĩa riêng; không sao chép “allow monitoring” rộng toàn cluster cho mọi port.

### 9.4 Dual-stack và giao thức

Nếu cluster dùng IPv4/IPv6, cần kiểm tra `ipBlock`/CIDR tương ứng và cách CNI enforce đối với cả hai họ IP. Rule TCP không tự mở UDP hoặc SCTP. Port range `endPort` có điều kiện hỗ trợ theo Kubernetes/CNI; không dùng khi không xác minh schema/plugin. NetworkPolicy chuẩn không thay mọi biện pháp L7 như TLS/auth/rate limiting.

## 10. Lab: default-deny từng bước, rồi allow đúng luồng

> **Phạm vi an toàn:** thực hành chỉ trong namespace lab **`np-lab`** mới/được cấp riêng, không chứa workload của nhóm khác. Bài có lệnh ghi `apply`, `create`, `delete` gây tác động mạng. Nếu CNI không enforce NetworkPolicy, kết quả áp YAML **không đủ** để kết luận luồng đã bị chặn; nên dừng phần network-policy test và tham vấn platform.

### 10.1 Điều kiện tiên quyết

- Có cluster lab với CNI/network policy engine **thực sự hỗ trợ** Kubernetes NetworkPolicy.
- Có quyền tạo Deployment/Service/Pod/NetworkPolicy trong `np-lab`.
- Có thể chạy image demo `nginx:1.27` và `busybox:1.36` hoặc image lab thay thế được duyệt.
- Có thông tin về DNS của cluster (CoreDNS Pod hay NodeLocal DNSCache) để **không áp rule DNS sai**.
- Không có policy khác vô tình cho phép `role=denied` hoặc chặn `role=allowed` trong lab, hoặc đã kiểm kê đầy đủ các policy đó.

**Không đổi CNI, firewall node, CoreDNS, cấu hình namespace production hoặc policy của các nhóm khác** để bài lab chạy được.

### 10.2 Bước 1 — Kiểm tra context và namespace

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get namespace np-lab
kubectl get networkpolicy -A
```

Nếu namespace chưa có và bạn có quyền tạo **trên cluster lab**:

```bash
# LỆNH GHI: chỉ thực hiện trên cluster lab.
kubectl create namespace np-lab
```

Nếu không có quyền `list -A`, thay bằng `kubectl get networkpolicy -n np-lab` và tham khảo cấu hình platform. Tài nguyên policy là namespaced; không thể dùng namespace `np-lab` để mặc định chặn `kube-system`.

### 10.3 Bước 2 — Triển khai web, Service và hai client

Lưu tệp `np-lab-workloads.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: np-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:1.27
          ports:
            - name: http
              containerPort: 80
              protocol: TCP
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              memory: 256Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: np-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: np-lab
  labels:
    role: allowed
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: v1
kind: Pod
metadata:
  name: client-denied
  namespace: np-lab
  labels:
    role: denied
spec:
  restartPolicy: Never
  containers:
    - name: tools
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
```

Đây là workload **minh họa**, không phải cấu hình bảo mật production: Nginx/BusyBox image và quyền chạy có thể cần chỉnh để đáp ứng Pod Security restricted, image policy hoặc registry mirror. Thay bằng image đã duyệt và cập nhật cổng/listener nếu cần, **không nới policy bảo mật production** cho tiện thực hành.

Kiểm tra trước khi ghi:

```bash
kubectl apply --dry-run=server -f np-lab-workloads.yaml
kubectl diff -f np-lab-workloads.yaml

# LỆNH GHI trong lab:
kubectl apply -f np-lab-workloads.yaml

kubectl rollout status deployment/web -n np-lab --timeout=180s
kubectl get pod -n np-lab -o wide --show-labels
kubectl get svc web -n np-lab -o wide
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web
```

Đợi **hai web Pod Ready** và hai client Pod Running. `kubectl diff` có thể trả exit code 1 vì có thay đổi dự kiến; `--dry-run=server` không chứng minh network packet path sẽ hoạt động.

### 10.4 Bước 3 — Baseline không bị cô lập

```bash
kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-denied -- nslookup web

kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Kỳ vọng** trong namespace lab không có policy khác: cả hai client có thể phân giải Service và nhận HTTP từ web. Lưu ý DNS search suffix và server DNS tùy cluster; `web` là tên rút gọn chỉ chính xác khi Pod client ở `np-lab` và resolver được cấu hình phù hợp.

Nếu baseline không hoạt động, **chưa áp default-deny**. Kiểm tra Pod web Ready, Service port 8080 → targetPort 80, EndpointSlice, client DNS, policy tồn tại hoặc CNI route trước.

### 10.5 Bước 4 — Áp default-deny Ingress trước

Lưu bản policy `default-deny-ingress.yaml` từ phần 3.1. Sau khi xác minh đúng namespace:

```bash
kubectl apply --dry-run=server -f default-deny-ingress.yaml

# LỆNH GHI trong lab:
kubectl apply -f default-deny-ingress.yaml
kubectl get networkpolicy -n np-lab
```

Thử lại kết nối HTTP **mới** từ hai client:

```bash
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Kỳ vọng:** cả hai bị chặn đến web nếu CNI enforce policy và không có allow ingress khác; **DNS vẫn thường hoạt động** vì ta mới cô lập ingress của Pod trong `np-lab`, chưa cô lập egress của client, và DNS backend nằm ngoài `np-lab`.

Nếu request vẫn hoạt động, kiểm tra có policy allow khác, nhãn Pod, policy enforcement, cache/connection reuse; không tự kết luận policy syntax sai.

### 10.6 Bước 5 — Mở đúng Ingress cho client được phép

Lưu tệp `allow-allowed-client-to-web.yaml` theo phần 5 rồi:

```bash
kubectl apply --dry-run=server -f allow-allowed-client-to-web.yaml

# LỆNH GHI trong lab:
kubectl apply -f allow-allowed-client-to-web.yaml

kubectl get networkpolicy -n np-lab
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

**Kỳ vọng:**

| Client | Trạng thái egress | Trạng thái ingress Pod web | HTTP |
|---|---|---|---|
| `client-allowed` | Chưa cô lập egress. | Web cho phép nguồn `role=allowed` vào TCP/80. | **Thành công** nếu app/dataplane khỏe. |
| `client-denied` | Chưa cô lập egress. | Web không có allow ingress cho nguồn này. | **Bị chặn** theo policy. |

Lưu ý Service client dùng port `8080`, nhưng ingress rule ở Pod web dùng TCP/`80`.

### 10.7 Bước 6 — Áp default-deny Egress

Lưu `default-deny-egress.yaml` theo phần 3.2. Áp trên namespace lab:

```bash
kubectl apply --dry-run=server -f default-deny-egress.yaml

# LỆNH GHI trong lab:
kubectl apply -f default-deny-egress.yaml

kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/
```

**Kỳ vọng phổ biến:** client-allowed không thể gửi kết nối mới đến web và có thể **không phân giải được DNS** vì egress đã bị cô lập. Tuy nhiên, đường DNS node-local/host có thể là ngoại lệ tùy CNI; vì vậy **không đánh giá enforcement chỉ từ kết quả nslookup**.

Sau bước này, web Pod cũng bị cô lập egress, nhưng đối với Nginx phục vụ tệp tĩnh trong bài lab, HTTP response của một kết nối được phép thường vẫn được trả theo conntrack. Ứng dụng production có dependency outgoing riêng sẽ cần allow khác.

### 10.8 Bước 7 — Mở tối thiểu egress tới web và DNS

Lưu hai policy:

- `allow-allowed-client-egress-to-web.yaml` từ phần 6.
- `allow-allowed-client-dns.yaml` từ phần 7.2 **chỉ nếu** DNS Pod/labels và cách thực thi CNI đúng điều kiện. Nếu cluster dùng NodeLocal hoặc resolver khác, phải **thiết kế rule DNS phù hợp thực tế** trước khi tiếp tục.

Kiểm tra rồi apply:

```bash
kubectl apply --dry-run=server -f allow-allowed-client-egress-to-web.yaml
kubectl apply --dry-run=server -f allow-allowed-client-dns.yaml

# LỆNH GHI trong lab:
kubectl apply -f allow-allowed-client-egress-to-web.yaml
kubectl apply -f allow-allowed-client-dns.yaml

kubectl get networkpolicy -n np-lab
```

**Nếu cluster dùng NodeLocal DNSCache, không chạy máy móc `allow-allowed-client-dns.yaml` như trên.** Hãy tạo phiên bản được platform duyệt trước, dry-run và mới apply. Phần thực hành không yêu cầu phải sửa DNS hạ tầng.

Kiểm tra hai client:

```bash
# Client được phép: DNS và HTTP.
kubectl exec -n np-lab client-allowed -- nslookup web
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://web:8080/

# Client không được phép: không có allow egress/ingress.
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://web:8080/
```

Kỳ vọng `client-allowed` truy cập được, `client-denied` không được. Nếu client được phép không phân giải được, kiểm tra resolver/NetworkPolicy DNS; nếu DNS được mà HTTP không được, so egress TCP/80, ingress web TCP/80 và Service→EndpointSlice.

### 10.9 Bước 8 — Kiểm tra đường PodIP trực tiếp

Lấy Pod IP thật từ cluster:

```bash
kubectl get pod -n np-lab -l app=web -o wide
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web -o yaml
```

Thay `<web-pod-ip>` bằng IP thật:

```bash
kubectl exec -n np-lab client-allowed -- wget -T 5 -qO- http://<web-pod-ip>:80/
kubectl exec -n np-lab client-denied -- wget -T 5 -qO- http://<web-pod-ip>:80/
```

Khi CNI enforce đúng:

- Gọi **PodIP:80** từ client-allowed thường thành công.
- Gọi **PodIP:80** từ client-denied thường bị chặn.
- Gọi **Service web:8080** từ client-allowed cũng thành công nếu Service dataplane/EndpointSlice ổn.

Nếu direct PodIP được nhưng Service không được, cần phân biệt **NAT/Service dataplane**, khác biệt CNI policy order, endpoint sync và network path, không tự sửa ingress rule thành TCP/8080 mà không kiểm tra.

### 10.10 Bước 9 — Đọc danh sách policy cuối cùng và dọn lab

Các policy cuối cùng trong namespace `np-lab`:

| Policy | Pod được chọn | Tác dụng |
|---|---|---|
| `default-deny-ingress` | Tất cả Pod np-lab. | Cô lập ingress. |
| `default-deny-egress` | Tất cả Pod np-lab. | Cô lập egress. |
| `allow-allowed-client-to-web` | `app=web`. | Chỉ mở ingress TCP/80 từ `role=allowed`. |
| `allow-allowed-client-egress-to-web` | `role=allowed`. | Chỉ mở egress TCP/80 tới `app=web`. |
| `allow-allowed-client-dns` | `role=allowed`. | Chỉ mở DNS UDP/TCP53 tới resolver phù hợp nếu đã cấu hình. |

**Kiểm tra cuối:** không có rule chung `from: [{}]`, `egress: [{}]` hoặc `ipBlock: 0.0.0.0/0` bị thêm ngoài dự kiến; mọi allow có owner và lý do.

Chỉ dọn khi bạn **sở hữu tài nguyên lab**:

```bash
# LỆNH GHI: gỡ chính xác những policy tạo trong lab.
kubectl delete networkpolicy \
  allow-allowed-client-dns \
  allow-allowed-client-egress-to-web \
  allow-allowed-client-to-web \
  default-deny-egress \
  default-deny-ingress \
  -n np-lab --ignore-not-found

# Xóa đúng workload lab đã tạo.
kubectl delete pod client-allowed client-denied \
  -n np-lab --ignore-not-found
kubectl delete deployment web -n np-lab --ignore-not-found
kubectl delete service web -n np-lab --ignore-not-found
```

**Dọn policy là thao tác thay đổi bảo mật.** Sau khi xóa default-deny, những Pod còn lại trong namespace có thể **được mở traffic nhiều hơn**. Không áp lệnh dọn cleanup chung trên production; ở production phải dùng rollout/rollback GitOps được kiểm soát.

## 11. Troubleshooting: tại sao default-deny hoặc allow không có tác dụng?

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
|---|---|---|
| Apply thành công, traffic vẫn thông | CNI không enforce, có policy allow khác, selector không chọn đúng Pod hoặc đường hostNetwork ngoại lệ. | Plugin/version, toàn bộ policies, labels, test kết nối mới. |
| Tất cả Pod mất kết nối sau default-deny | Áp trên namespace có workload thật, thiếu allow cho DNS/dependency. | Kiểm tra context, policy selectors, flow logs; rollback theo runbook. |
| DNS timeout sau egress deny | Thiếu allow tới resolver thực tế, UDP/TCP 53 hoặc NodeLocal setup khác dự đoán. | `/etc/resolv.conf`, DNS Service/Pod labels, CNI policy trace. |
| DNS phân giải được nhưng HTTP timeout | Egress client/ingress backend chưa mở đúng port hoặc endpoint không Ready. | Direct PodIP, Service/EndpointSlice, policies hai chiều. |
| Client bị deny vẫn truy cập được | Policy khác đang cho phép, nhãn khớp bất ngờ hoặc Pod không bị cô lập đúng chiều. | `kubectl get networkpolicies -o yaml` và `kubectl get pods --show-labels`. |
| Policy namespaceSelector mở rộng hơn dự kiến | Hai selector ở hai `from` entries (OR) thay vì cùng entry (AND). | Kiểm tra indentation và các dấu `-` trong YAML. |
| Traffic bị chặn sau khi đổi nhãn Pod/namespace | Selector mới không còn khớp, hoặc nhóm đổi nhãn namespace. | Labels trước/sau, owner và quyền sửa metadata. |
| Service port 8080, allow ingress TCP/8080 nhưng không được | Backend Pod thực nghe TCP/80, Service map targetPort 80. | Service port/targetPort, container listener, policy port. |
| Direct PodIP được nhưng ClusterIP không được | Service dataplane/NAT/endpoint hoặc thứ tự policy enforcement. | Test từ cùng client, EndpointSlice, CNI-specific metrics. |
| Chỉ cross-node traffic bị lỗi | CNI routing/overlay/underlay, MTU, node firewall hoặc identity policy. | PodIP/node mapping, flow drops theo node. |
| Lệnh `kubectl port-forward` hoạt động | Nó đi đường API/kubelet riêng, có thể bỏ qua đường Service dataplane. | Test thực sự từ Pod client qua ClusterIP/PodIP. |
| Một kết nối cũ vẫn sống sau deny | Xử lý existing connections/conntrack khác nhau theo plugin. | Mở **kết nối mới**, quan sát conntrack/flow theo quy trình. |
| Không thấy log deny trong `kubectl get networkpolicy` | Đối tượng NetworkPolicy không chứa flow logs. | Dùng công cụ/metrics CNI thực tế nếu được cài. |
| Pod `Running` nhưng Service 503 | Pod chưa Ready, app listener/probe sai hoặc Service selector/endpoint rỗng. | `describe pod`, logs, EndpointSlice conditions. |
| Allowed client chỉ gọi được bằng IP nhưng không bằng tên | DNS rule sai, resolver khác, cache/search domain. | `nslookup`, `/etc/resolv.conf`, cluster domain. |
| Egress ra cloud API lỗi | IP thay đổi, NAT/egress gateway hoặc policy CIDR không đúng, TLS/DNS. | Dependency IP range được duyệt, egress path và TLS logs đã lọc. |

### 11.1 Runbook chỉ đọc khi sự cố xuất hiện

```bash
kubectl config current-context
kubectl get pods -n np-lab -o wide --show-labels
kubectl get networkpolicies -n np-lab
kubectl get networkpolicies -n np-lab -o yaml
kubectl get svc web -n np-lab -o yaml
kubectl get endpointslices -n np-lab \
  -l kubernetes.io/service-name=web -o yaml
kubectl get events -n np-lab \
  --sort-by=.metadata.creationTimestamp
```

Sau đó hỏi lần lượt:

1. **Đúng context/namespace** không? Policy có nằm đúng namespace của Pod được chọn?
2. **Pod nào bị policy chọn?** `podSelector` có khớp các label hiện tại?
3. **Chiều nào bị cô lập?** `policyTypes` là Ingress, Egress hay cả hai?
4. **Có policy allow khác?** Áp union tất cả allow của mọi policy chọn cùng Pod.
5. **Đường DNS** đang hỏi resolver nào, trên port/protocol nào?
6. **Nguồn–đích thực là gì?** Client gọi Service ClusterIP hay PodIP? Port là 8080 hay 80?
7. **Endpoint có Ready?** Nếu chưa, chính sách allow không khiến ứng dụng tự sẵn sàng.
8. **CNI có enforce?** Nếu có, flow verdict/drop tương ứng với test mới không?
9. **Traffic nội node/hostNetwork/NodeLocal** có ngoại lệ nào?
10. **Rollback** có làm mở rộng traffic ngoài dự kiến cho Pod khác không?

### 11.2 Lệnh kiểm tra quyền và trạng thái (không thay firewall)

```bash
kubectl auth can-i create networkpolicies.networking.k8s.io -n np-lab
kubectl auth can-i patch networkpolicies.networking.k8s.io -n np-lab
kubectl get networkpolicy -n np-lab
kubectl describe networkpolicy default-deny-egress -n np-lab
```

Các lệnh này chỉ phản ánh RBAC/API metadata. Không có quyền sửa NetworkPolicy là một **rào chắn quản trị**, không phải lỗi cần vượt bằng `cluster-admin`. Nếu dùng flow tracing, tuân theo quyền/retention/policy của đội platform.

### 11.3 Không dùng `ping` như bằng chứng duy nhất

NetworkPolicy chuẩn định nghĩa hành vi rõ cho TCP/UDP/SCTP (khi hỗ trợ). ICMP và một số giao thức ngoài tập đó có ngữ nghĩa tùy plugin. Vì thế `ping` thất bại không chứng minh TCP/80 bị chặn và `ping` thành công không chứng minh policy cho HTTP đang sai. Test **đúng giao thức, cổng và địa chỉ đích**.

## 12. Triển khai default-deny an toàn trên production

### 12.1 Quy trình từng giai đoạn

1. **Kiểm kê workload và owner:** namespace, nhãn, replica, Service, EndpointSlice, ingress/gateway và dependency ngoài.
2. **Lập ma trận luồng:** egress+ingress, DNS, database, OIDC, metrics, log collector, webhooks, jobs ngắn hạn, traffic khởi động.
3. **Kiểm tra CNI enforcement:** phiên bản plugin, policy support, NAT/Service ordering, hostNetwork/NodeLocal, dual-stack và công cụ flow telemetry.
4. **Chuẩn hóa labels:** bảo đảm danh tính nhãn không bị sửa tùy tiện, tránh selector rộng hoặc OR ngoài ý muốn.
5. **Soạn allow cụ thể trước:** tách policy theo nhóm chức năng có owner, mô tả mục đích, cổng/protocol và điều kiện test.
6. **Thử staging/canary:** apply default-deny trên một nhóm nhỏ phù hợp, đo đường allow và deny, log/métric, readiness và latency.
7. **Áp tăng dần:** không bật namespace-wide deny trên môi trường sản xuất chưa kiểm kê; lập kế hoạch maintenance/canary và rollback.
8. **Quan sát sau áp:** rate TCP timeout, HTTP 5xx, DNS errors, CNI deny, startup failure, HPA/metrics và cron jobs.
9. **Rà soát định kỳ:** gỡ allow không còn dùng, mở mới theo change review, kiểm tra drift với GitOps.
10. **Diễn tập rollback:** phục hồi đúng manifest đã kiểm chứng; biết rằng xóa deny làm mở traffic và có thể là rủi ro bảo mật.

### 12.2 Kiểm soát nguồn chân lý khi dùng GitOps

Nếu NetworkPolicy được Helm/Argo CD/Flux quản lý, sửa tạm bằng `kubectl edit` có thể bị controller khôi phục hoặc tạo drift. Hành động khẩn cấp phải theo runbook có quyền hạn, thời hạn, evidence và bước đưa thay đổi trở lại Git. Tránh đồng thời một nhóm apply policy thủ công còn nhóm khác revert ở Git mà không phối hợp.

Cần phân biệt **trạng thái mong muốn trên Git**, **đối tượng NetworkPolicy trên API** và **policy đã lập trình trong CNI dataplane**; ba lớp có thể không đồng bộ ngay lập tức.

### 12.3 Không dùng default-deny làm thay tất cả các lớp bảo mật

- **NetworkPolicy** giới hạn kết nối L3/L4, không xác thực người dùng hoặc phân quyền nghiệp vụ.
- **RBAC** giới hạn thao tác trên Kubernetes API, không thay mạng Pod-to-Pod.
- **TLS/mTLS** bảo vệ nội dung/danh tính kết nối, không thay allowed sources.
- **Pod Security/admission** hạn chế quyền container/hostNetwork, không tự mở DNS.
- **Firewall/cloud security groups** tác động node, subnet và external traffic.
- **Service mesh/WAF/API gateway** có thể làm auth/L7 policy nhưng cần cấu hình riêng.

**Tầng đúng cho rủi ro đúng.** Không đặt default-deny egress rồi tin rằng bí mật trong env hoặc file đã được bảo vệ khỏi process bị chiếm; vẫn cần Secret management, least privilege, egress proxy và giám sát theo threat model.

## 13. Tình huống thực tế

### Tình huống A — Bật deny rồi ứng dụng không khởi động

API cần gọi OIDC provider để lấy khóa xác thực khi startup; sau default-deny egress, init/ứng dụng không còn gọi được endpoint. Hướng xử lý là **bổ sung luồng DNS và outbound tới OIDC theo giải pháp có thể quản trị** (CIDR/proxy/FQDN policy plugin nếu được hỗ trợ), kiểm tra các luồng startup rồi mới rollout production. Không tắt bảo mật mạng vô thời hạn.

### Tình huống B — Web nhận request nhưng không kết nối DB

Ingress web đã mở nhưng egress web chưa được phép tới database; hoặc DB bị deny ingress. Cần cả hai allow cho kết nối mới, đúng **port Pod database** và nhãn/namespace đích. Service DNS giải được không chứng minh TCP/5432 được mở.

### Tình huống C — Policy chỉ định đúng app nhưng vô tình cho toàn namespace khác

Rule `from` chứa `namespaceSelector` và `podSelector` ở **hai entry** thay vì một entry. Do OR, tất cả Pod trong namespace được chọn bởi namespaceSelector đều có thể vào. Sửa YAML để ghép **AND trong cùng peer**, kiểm tra mọi allow policy còn hiệu lực.

### Tình huống D — Đã apply policy nhưng client bị chặn vẫn truy cập được

Khả năng gồm CNI thiếu enforcement, một allow policy khác đang chọn đích, source label sai, traffic qua hostNetwork, hoặc connection cũ vẫn tồn tại. Đọc toàn bộ policy/labels và test kết nối **mới** trước khi kết luận.

### Tình huống E — DNS chỉ hỏng trên một node

Một node dùng NodeLocal DNSCache/route khác, trong khi policy chỉ mở tới CoreDNS Pod selector. Đọc `/etc/resolv.conf` từ **Pod trên node lỗi**, DNS path thực và CNI flow; không hard-code một ClusterIP DNS rồi copy sang mọi node.

### Tình huống F — Chuyển sang policy rộng để chữa outage

Một người đề nghị `egress: [{}]` để ứng dụng “chạy lại nhanh”. Điều này có thể **mở mọi đích/cổng** trong chiều egress cho Pod được chọn. Chỉ dùng phương án break-glass theo policy đã duyệt, có phạm vi/thời hạn/audit/rollback; ưu tiên xác định dependency bị chặn và mở đúng luồng thay vì biến default-deny thành vô nghĩa.

## 14. Câu hỏi tự kiểm tra

1. Namespace Kubernetes có tự động cấm traffic sang namespace khác không?
2. Điều kiện nào khiến một Pod bị cô lập ở chiều ingress?
3. `podSelector: {}` ở cấp `NetworkPolicy.spec` chọn những Pod nào?
4. `ingress: []` kết hợp `policyTypes: [Ingress]` có ý nghĩa gì?
5. Vì sao một policy default-deny không phủ định một policy allow khác?
6. Hai NetworkPolicy cho phép hai nhóm client khác nhau tác động thế nào?
7. Một kết nối client → web cần những chiều nào được allow khi cả hai Pod đều bị cô lập?
8. Vì sao Service port 8080 có thể đi với allow policy TCP/80?
9. Vì sao DNS được nhưng HTTP vẫn có thể timeout?
10. Vì sao cần mở cả UDP và TCP 53 cho DNS trong một số trường hợp?
11. NodeLocal DNSCache làm thay đổi cách thiết kế allow DNS như thế nào?
12. `namespaceSelector` và `podSelector` trong cùng một peer là AND hay OR?
13. Hai phần tử riêng trong `from` được kết hợp như thế nào?
14. Vì sao nhãn namespace là một phần của mô hình cấp quyền?
15. `ipBlock: 203.0.113.0/24` có phải allow theo domain name không?
16. NetworkPolicy tiêu chuẩn có thể lọc URL path hay JWT không?
17. Vì sao một CNI có Pod routing nhưng NetworkPolicy vẫn có thể không hoạt động?
18. `kubectl apply --dry-run=server` có kiểm tra được gói tin bị chặn không?
19. Vì sao cần test cả PodIP:80 và Service:8080?
20. Vì sao test `kubectl port-forward` không thay thế được kết nối từ Pod client?
21. Vì sao một kết nối TCP cũ có thể tiếp tục sau thay đổi policy trên một số dataplane?
22. Khi Pod vẫn Running nhưng HTTP 503, cần quan sát tài nguyên nào ngoài NetworkPolicy?
23. Làm thế nào kiểm soát egress tới API ngoài có IP thay đổi liên tục?
24. Vì sao default-deny egress có thể ảnh hưởng OIDC hoặc exporter?
25. Những gì cần có trong kế hoạch rollback NetworkPolicy production?

**Đáp án tóm tắt:** (1) Không. (2) Có policy loại Ingress chọn Pod. (3) Tất cả Pod cùng namespace với policy. (4) Cô lập ingress không có allow rule riêng. (5) Các allow được hợp lại, không có deny ưu tiên. (6) Cả hai nhóm được phép nếu thỏa từng rule. (7) Egress nguồn và ingress đích khi hai chiều bị cô lập. (8) Service chuyển tới Pod targetPort 80. (9) DNS chỉ resolve; policy/TCP/backend có thể lỗi. (10) DNS dùng UDP, có thể fallback hoặc dùng TCP. (11) Resolver có thể trên node/host, rule Pod selector không luôn phù hợp. (12) AND. (13) OR. (14) Người sửa nhãn có thể ảnh hưởng traffic. (15) Không; là dải IP minh họa. (16) Không theo API chuẩn. (17) Thiếu policy engine/enforcement. (18) Không. (19) Tách đường Pod network và Service dataplane. (20) Đi đường API/kubelet khác. (21) Existing connections/conntrack tùy plugin. (22) Service/EndpointSlice, Pod readiness, app log, dataplane. (23) Egress proxy/gateway hoặc extension FQDN đã được kiểm chứng, không CIDR rộng tùy tiện. (24) Chặn kết nối ra dependency/telemetry. (25) Owner, phạm vi, nguồn Git, lệnh phục hồi được duyệt, tín hiệu kiểm chứng và rủi ro mở rộng traffic.

## Tài liệu tham khảo chính thức

- [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — ngữ nghĩa ingress/egress, cô lập, selectors và hạn chế chuẩn.
- [Kubernetes: Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — ví dụ khai báo NetworkPolicy, selector/port và cách kiểm thử.
- [Kubernetes: Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Service port, targetPort và backend.
- [Kubernetes: DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — tên DNS và resolver trong cluster.
- [Kubernetes: Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) — quy trình tách lỗi DNS, Service, Endpoint và Pod.
- [Kubernetes: EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/) — tập backend và điều kiện sẵn sàng.
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — phân quyền thao tác API, độc lập với NetworkPolicy.
- [Kubernetes: Cluster Networking](https://kubernetes.io/docs/concepts/cluster-administration/networking/) — mạng Pod, Service và yêu cầu plugin.

## Kết luận

**Default-deny là điểm khởi đầu cho chính sách, không phải kết quả cuối cùng.** Hãy cô lập **Ingress/Egress** trên đúng Pod/namespace, lập ma trận dependency rồi **mở các luồng cần thiết với selector, port và protocol cụ thể**; với đường Pod A → Pod B cần xét **cả egress nguồn và ingress đích**. Phải mở DNS theo **resolver thực**, không nhầm Service port với port backend, kiểm soát AND/OR selector và nhớ rằng **mọi allow policy được hợp lại**, không có deny ưu tiên trong NetworkPolicy chuẩn. Cuối cùng, API nhận YAML **không chứng minh CNI đã enforce**: chỉ kiểm thử luồng hợp lệ và không hợp lệ từ đúng Pod, kiểm tra EndpointSlice/DNS/dataplane và có rollback theo nguồn GitOps mới đảm bảo thay đổi mạng an toàn, đúng trạng thái mong muốn.
