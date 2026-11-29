# Giới hạn đối với mã hóa, xác thực ứng dụng và hành vi phụ thuộc plugin

Một đội triển khai API xử lý dữ liệu khách hàng trên Kubernetes và tạo `NetworkPolicy` chỉ cho các Pod frontend truy cập backend TCP/8080. Các phép thử cho thấy Pod thuộc nhóm khác bị timeout; nhóm vận hành kết luận: “Backend đã được bảo mật, traffic chắc chắn được mã hóa và chỉ người dùng hợp lệ mới gọi được”. Kết luận ấy **sai ở hai điểm quan trọng**: NetworkPolicy không tự bật TLS/mTLS và không kiểm tra danh tính hoặc quyền của người dùng trong HTTP request. Nó còn có thể sai ở điểm thứ ba nếu **CNI/network plugin không thực thi NetworkPolicy**: API server vẫn có thể nhận YAML, nhưng packet có thể không bị chặn.

Trong Kubernetes, **NetworkPolicy là API mô tả chính sách luồng mạng, chủ yếu ở lớp IP/transport (L3/L4)**. Nó chọn các Pod và quy định những kết nối ingress/egress được **cho phép** theo tập peer, giao thức và port. Cơ chế này quan trọng để giảm lateral movement và hạn chế tiếp xúc không cần thiết giữa workload; nhưng không thay thế encryption, authentication, authorization, application validation, certificate management hay quản trị quyền Kubernetes.

Bài học thuộc chương **NetworkPolicy** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, gắn với mục tiêu nắm điều phối Kubernetes từ Pod/Deployment/Service đến networking, scheduling, RBAC và autoscaling, đồng thời triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và nguyên tắc vận hành an toàn**.

**Sau bài học, bạn sẽ:**

- Trình bày đúng phạm vi bảo vệ và các giới hạn của Kubernetes NetworkPolicy tiêu chuẩn.
- Phân biệt **network reachability**, **encryption**, **server/client identity**, **application authentication** và **authorization**.
- Hiểu vì sao “có NetworkPolicy object” không đồng nghĩa CNI đã **enforce** các rule.
- Phân tích sự khác nhau giữa selector theo Pod/Namespace/IP, union của các allow policies và tính hai chiều ingress/egress.
- Biết những chỗ hành vi phụ thuộc CNI: Service IP/NAT, `ipBlock`, node/hostNetwork, DNS, IPv4/IPv6, named ports, `endPort` và xử lý packet đặc thù.
- Nhận biết khác biệt giữa NetworkPolicy chuẩn với chính sách **FQDN, L7 HTTP, eBPF, service mesh** hoặc chính sách cloud firewall.
- Áp dụng mô hình defense-in-depth cho Pod, Service, Ingress/Gateway, TLS/mTLS, Secret, RBAC và ứng dụng.
- Thực hành an toàn với backend web và hai clients trong namespace riêng: quan sát allow/deny, kiểm tra chính sách cộng dồn, DNS/egress và xác minh plugin thực thi.
- Điều tra sự cố “đã apply policy nhưng vẫn thông” hoặc “áp default-deny rồi app mất DNS”.

> **Nguyên tắc nền tảng:** NetworkPolicy trả lời câu hỏi “**luồng mạng nào được phép tới/từ Pod?**”, không trả lời “**dữ liệu có được mã hóa không?**”, “**đây có phải đúng user/service identity được tin cậy không?**” hay “**request này có quyền đọc bản ghi X không?**”.

## 1. Sơ đồ lớp bảo vệ: NetworkPolicy nằm ở đâu?

~~~mermaid
flowchart LR
    CLIENT["Client / Pod nguồn"] -->|"Network flow TCP/UDP..."| NP["NetworkPolicy được CNI enforce"]
    NP -->|"Cho phép hoặc không cho phép kết nối"| TLS["TLS/mTLS hoặc mã hóa ở lớp khác"]
    TLS --> AUTHN["Authentication: ai đang gọi?"]
    AUTHN --> AUTHZ["Authorization: được làm gì?"]
    AUTHZ --> APP["Application: xử lý request/dữ liệu"]
~~~

Sơ đồ minh họa **các trách nhiệm**, không phải một dây chuyền bắt buộc có thứ tự y hệt cho mọi dataplane. TLS có thể terminate ở Gateway, service mesh proxy hay ứng dụng; chính sách L3/L4 có thể được thực thi ở interface Pod, node, eBPF hook hoặc vị trí khác. Điều không đổi là **NetworkPolicy không tự bổ sung các lớp còn thiếu**.

| Câu hỏi bảo mật | Cơ chế chính | NetworkPolicy chuẩn có tự đảm nhiệm không? |
| --- | --- | --- |
| Pod ở namespace A có thể mở TCP tới Pod ở namespace B, port 8080? | NetworkPolicy ingress/egress nếu plugin enforce | **Có**, trong phạm vi các selector/giao thức được hỗ trợ |
| Gói tin có được mã hóa chống nghe lén trên đường truyền? | TLS, mTLS, IPsec/WireGuard hoặc cơ chế encryption được thiết kế | **Không** |
| Backend có thật sự là server mong muốn hay bị giả mạo? | Kiểm tra chứng chỉ TLS/mTLS, service identity | **Không** |
| Client đang gọi là người dùng nào? | OIDC/OAuth2, JWT verification, session authentication | **Không** |
| User đó có được đọc hóa đơn số 123? | Application authorization, RBAC/ABAC ở app, policy engine | **Không** |
| Một ServiceAccount có quyền đọc Kubernetes Secret không? | Kubernetes RBAC/admission | **Không** |
| Chặn HTTP `POST /admin` nhưng cho `GET /health`? | L7 proxy/Gateway/service mesh/app policy | **Không** trong NetworkPolicy tiêu chuẩn |
| Chỉ cho kết nối tới `api.vendor.example` theo DNS name? | FQDN-aware extension/proxy/egress gateway | **Không** trong NetworkPolicy tiêu chuẩn |
| Cho phép hoặc chặn pod-to-pod ở L3/L4 dựa trên labels? | CNI có NetworkPolicy enforcement | **Có**, nếu plugin thực thi chính xác |

Một connection được policy cho phép vẫn có thể bị ứng dụng trả HTTP 401/403; ngược lại, một request có JWT hợp lệ vẫn có thể timeout vì NetworkPolicy chặn. Đó là **hai kết quả độc lập**.

## 2. NetworkPolicy API và điều kiện để nó có tác dụng

Kubernetes định nghĩa resource namespaced:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-frontend
  namespace: app-prod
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
              role: frontend
      ports:
        - protocol: TCP
          port: 8080
~~~

Ý nghĩa trong namespace `app-prod`:

1. `spec.podSelector` chọn **các Pod đích có `app=web`** trong namespace của NetworkPolicy.
2. Vì policy chọn hướng `Ingress`, các Pod đích trở thành **ingress-isolated** theo NetworkPolicy: traffic ingress chỉ được cho phép nếu khớp **ít nhất một rule ingress của một NetworkPolicy áp dụng**.
3. Rule cho Pod có `role=frontend` trong **cùng namespace** gọi TCP/8080 tới các Pod `app=web`.
4. Policy này **không tự hạn chế egress** của Pod `app=web`. Egress là một hướng độc lập.
5. Policy này **không tự cài đặt một firewall**; cluster cần CNI/network plugin hỗ trợ enforcement.

### 2.1. Có API object chưa chắc packet bị chặn

Kubernetes API server lưu resource NetworkPolicy và validate schema. Nó **không tự chạy một network enforcement engine**. Một CNI không hỗ trợ hoặc chưa bật policy enforcement có thể cho Pod giao tiếp bình thường dù `kubectl get networkpolicy` hiển thị chính sách.

Để gọi việc triển khai là thành công cần kiểm chứng **cả hai**:

- **Desired state:** NetworkPolicy tồn tại, selectors/rules đúng, pod labels và namespaces đúng.
- **Observed data plane:** traffic được cho phép vẫn đi qua, traffic cần cấm thật sự bị chặn, ở đúng đường ingress/egress, IPv4/IPv6 và Service/Pod IP.

Một test trên cluster giả lập/Minikube/managed cloud không chứng minh mọi CNI trên mọi cluster có cùng hành vi. Trước khi chọn policy làm boundary bảo mật, xem compatibility matrix, phiên bản plugin và các điều kiện implementation.

### 2.2. Scope của NetworkPolicy là Pod, không phải Service object

Resource NetworkPolicy được tạo trong một namespace và **chọn Pods trong namespace ấy**. Peer selection có thể nói tới Pods ở namespaces khác bằng `namespaceSelector`. API tiêu chuẩn **không có field**:

~~~yaml
# KHÔNG PHẢI NetworkPolicy schema hợp lệ:
egress:
  - to:
      - serviceName: payments
      - fqdn: api.vendor.example
~~~

Đây là ví dụ **cố ý sai**, chỉ để nhận diện các trường không tồn tại. Nếu muốn egress theo Service name hoặc DNS domain, cần giải pháp plugin/proxy/Gateway chuyên biệt, không tự thêm các field tưởng tượng vào `networking.k8s.io/v1`.

## 3. Mô hình isolation và luật cộng dồn (additive allow)

NetworkPolicy tiêu chuẩn không phải danh sách firewall có thứ tự “rule 1 deny, rule 2 allow”. Nó sử dụng **isolation theo hướng** và **tập hợp các quyền allow cộng dồn**.

### 3.1. Khi không có policy chọn Pod

Nếu không có NetworkPolicy nào chọn một Pod cho hướng ingress hoặc egress tương ứng, theo semantics NetworkPolicy API, Pod đó **không bị cô lập bởi NetworkPolicy ở hướng ấy**. Điều này không đồng nghĩa traffic chắc chắn thông: cloud firewall, NetworkPolicy khác từ plugin, service mesh, node routing và app listener vẫn có thể chặn.

### 3.2. Default deny ingress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

`podSelector: {}` chọn **mọi Pod trong namespace sandbox-demo**. Vì policy tạo ingress isolation nhưng không có allow ingress rules, traffic ingress bị chặn theo NetworkPolicy, ngoại trừ các ngoại lệ cấp node/implementation phải xét riêng.

### 3.3. Default deny egress

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-egress
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Egress
~~~

Khi áp dụng và plugin enforce, mọi Pod namespace này trở thành egress-isolated. **DNS, gọi Service khác, registry/API access từ trong Pod và mọi outbound dependency có thể bị ảnh hưởng**. Chỉ dùng sau khi có inventory luồng cho phép, observability và rollback.

### 3.4. Default deny cả hai chiều

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-both
  namespace: sandbox-demo
spec:
  podSelector: {}
  policyTypes:
    - Ingress
    - Egress
~~~

Những policy này cô lập Pod theo hướng đã chọn, **không cấm người quản trị truy cập API server hay trực tiếp thu hồi quyền Kubernetes RBAC**. Với node/hostNetwork traffic có quy tắc và ngoại lệ phụ thuộc implementation; không được coi là network sandbox tuyệt đối.

### 3.5. Hai policy cùng chọn một Pod: quyền allow được hợp nhất

Giả sử policy A cho frontend gọi web:8080; policy B cho monitoring gọi web:9090. Với cùng Pod web, hai tập rules **hợp nhất theo union**:

~~~text
Policy A: allow frontend → web:8080
Policy B: allow monitoring → web:9090
---------------------------------
Kết quả: cả hai luồng được cho phép nếu đáp ứng các điều kiện khác.
~~~

Không có khái niệm “policy mới hơn ghi đè policy cũ” hoặc “default-deny ưu tiên cao hơn allow”. Default-deny tạo isolation; những allow rules trong các policy khác có thể mở lại luồng.

### 3.6. Kết nối Pod A → Pod B cần hai phía đồng ý

~~~mermaid
flowchart LR
    A["Pod A"] --> EA{"Egress của A được phép?"}
    EA -->|"Có"| IB{"Ingress của B được phép?"}
    IB -->|"Có"| B["Pod B nhận traffic nếu app/network OK"]
    EA -->|"Không"| DROP["Drop/deny"]
    IB -->|"Không"| DROP
~~~

Nếu A **không egress-isolated**, không cần một allow policy egress riêng; nếu B **không ingress-isolated**, cũng vậy. Nhưng khi cả hai bị cô lập theo hướng tương ứng, cả **egress của A** và **ingress của B** phải được allow. Ngoài NetworkPolicy còn có route, TLS, application listener, proxy và policy hạ tầng.

## 4. Selector semantics: Pod, Namespace, IP và các phép AND/OR

Selector sai là nguyên nhân phổ biến khiến policy quá rộng hoặc quá hẹp. Đặc biệt phải phân biệt **cùng một phần tử peer** với **hai phần tử peer riêng**.

### 4.1. podSelector không có namespaceSelector

~~~yaml
ingress:
  - from:
      - podSelector:
          matchLabels:
            role: frontend
~~~

`podSelector` trong peer không kèm namespaceSelector chọn các Pod `role=frontend` **trong namespace của policy**.

### 4.2. namespaceSelector không có podSelector

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
~~~

Chọn **mọi Pod thuộc namespaces** có label `team=payments`, không chỉ Pod có một tên app nhất định. Namespace labels không nên được gắn tùy tiện bởi tenants nếu chúng có tác động quyền mạng.

### 4.3. AND: cùng một peer entry

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
        podSelector:
          matchLabels:
            role: api
~~~

Đây là **AND**: Pod phải thuộc namespace có label `team=payments` **và** Pod mang label `role=api`.

### 4.4. OR: hai peer entries tách biệt

~~~yaml
ingress:
  - from:
      - namespaceSelector:
          matchLabels:
            team: payments
      - podSelector:
          matchLabels:
            role: api
~~~

Đây là **OR**: cho toàn bộ Pod trong namespaces `team=payments` **hoặc** Pod `role=api` của namespace policy. Chỉ khác indentation/dấu gạch đầu dòng nhưng trust boundary đã khác rất lớn.

### 4.5. ipBlock và `except`

~~~yaml
egress:
  - to:
      - ipBlock:
          cidr: 203.0.113.0/24
          except:
            - 203.0.113.128/25
    ports:
      - protocol: TCP
        port: 443
~~~

Ví dụ dùng dải IP tài liệu, không phải Internet destination thật. Nó cho egress TCP/443 tới IP thuộc `203.0.113.0/24`, ngoại trừ nửa dải `203.0.113.128/25`, nếu dataplane implement đúng. `except` chỉ loại các CIDR con thuộc `cidr`; nó không biểu diễn “deny trước allow” theo thứ tự rules.

**Không nên dùng ipBlock để chọn Pod IP trong cluster** khi có thể dùng `podSelector`/`namespaceSelector`. Pod IP thay đổi, dải IP có thể overlap, Service translation làm địa chỉ nhìn thấy khác nhau và cách policy engine xử lý IPBlock đối với Pod traffic có thể phụ thuộc plugin. Với một số plugin, IPBlock chủ yếu hữu ích cho traffic đến/từ dải IP **ngoài cluster** theo mô hình được hỗ trợ.

### 4.6. Named ports và port range

NetworkPolicy `ports[].port` có thể là số hoặc named port trong điều kiện hỗ trợ. Tên thường được resolve tương ứng với container port của **Pod đích** cho traffic liên quan; phải kiểm chứng behavior với plugin/phiên bản, nhất là egress named ports và hỗn hợp endpoints.

~~~yaml
ports:
  - protocol: TCP
    port: http
~~~

Một số phiên bản hỗ trợ `endPort` để khai báo khoảng port số (ví dụ 8000–8010); điều kiện và enforcement plugin có thể khác nhau:

~~~yaml
ports:
  - protocol: TCP
    port: 8000
    endPort: 8010
~~~

Không tự suy rằng mọi CNI cũ đều xử lý named ports, `endPort` hoặc SCTP giống nhau chỉ vì API server nhận manifest.

## 5. NetworkPolicy không mã hóa dữ liệu

### 5.1. “Kết nối được phép” không có nghĩa “kết nối an toàn”

Giả sử:

~~~text
Pod frontend → TCP/8080 → Pod backend
NetworkPolicy: chỉ frontend được mở kết nối TCP/8080.
Ứng dụng backend: HTTP plaintext, không có TLS.
~~~

Policy có thể ngăn Pod khác bắt đầu kết nối tới backend, nhưng các bytes HTTP giữa hai Pod **vẫn là plaintext** theo giao thức ứng dụng. Một thành phần có khả năng quan sát packet ở tuyến đường phù hợp, quyền kernel/node đủ cao hoặc hạ tầng bị kiểm soát có thể đọc nội dung tùy threat model và lớp mã hóa khác.

**CNI policy enforcement không tự thêm handshake TLS, certificate, key exchange hoặc encryption at rest.**

### 5.2. TLS ở Ingress/Gateway chưa chắc là TLS đến backend

~~~mermaid
flowchart LR
    U["User browser"] -->|"HTTPS/TLS"| G["Ingress/Gateway terminate TLS"]
    G -->|"Có thể HTTP plaintext"| S["Service → Pod backend"]
    NP["NetworkPolicy"] -.->|"L3/L4 allow/deny"| S
~~~

`HTTPS listener` chứng minh (nếu cấu hình đúng) một chặng client→Gateway có TLS. Nó **không mặc định bảo đảm** chặng Gateway→backend được mã hóa. Có thể triển khai backend TLS/mTLS theo Gateway API/backend TLS policy, mesh hoặc app protocol phù hợp, nhưng đây là **cấu hình riêng cần kiểm chứng**.

Nếu Gateway/Ingress route đến backend Service TCP/8080 mà backend dùng HTTP, `NetworkPolicy` chọn cổng 8080 vẫn không biến HTTP thành HTTPS.

### 5.3. TLS ở ứng dụng và mTLS

| Cơ chế | Đem lại điều gì? | Không tự đem lại |
| --- | --- | --- |
| **TLS server authentication** | Mã hóa in transit và client xác minh server certificate nếu cấu hình đúng | Xác thực caller là user/service nào |
| **mTLS** | Hai phía xác thực lẫn nhau bằng chứng chỉ và mã hóa | Quyền truy cập từng record/HTTP operation ở tầng nghiệp vụ |
| **Service mesh mTLS** | Identity/bảo vệ traffic qua proxy hoặc dataplane mesh được cấu hình | Tự bảo vệ mọi đường bypass/hostNetwork nếu không enforce nhất quán |
| **CNI IPsec/WireGuard encryption** | Có thể mã hóa traffic ở lớp mạng giữa các node/Pod theo phạm vi giải pháp | App-level TLS identity, JWT auth, end-to-end user authorization |
| **NetworkPolicy** | Chặn/cho network flows theo Pod/Namespace/IP/port | TLS, mTLS, identity certificates, encryption at rest |

CNI có **tính năng encryption** (ví dụ IPsec/WireGuard của một số networking solutions) không có nghĩa Kubernetes `NetworkPolicy` chuẩn tự bật tính năng ấy. Mỗi khả năng có cấu hình, key management, đường truyền được bảo vệ và giới hạn riêng. Mã hóa ở lớp node-to-node có thể không bảo vệ một số luồng intra-node hoặc điểm terminate cụ thể; xác nhận qua tài liệu plugin và kiểm thử đúng threat model.

### 5.4. TLS certificate và Secret vẫn phải được quản lý

Ứng dụng hoặc proxy cần chứng chỉ đúng SAN/hostname, trust roots, rotation, private-key protection và cơ chế revocation/expiry phù hợp. K8s Secret chứa key material phải được bảo vệ bằng RBAC, encryption at rest và secret management. NetworkPolicy không ngăn người có quyền đọc Kubernetes API trực tiếp lấy Secret; nó cũng không bảo vệ credential đã bị ghi vào log hoặc image.

## 6. NetworkPolicy không xác thực hoặc phân quyền ứng dụng

### 6.1. “Pod đúng label” khác “user có quyền”

Giả sử backend `invoice-api` được policy chỉ cho Pod `role=frontend` gọi TCP/8080. Điều đó không cho biết request:

~~~http
GET /invoices/123 HTTP/1.1
Host: invoice-api
Authorization: Bearer <TOKEN>
~~~

có hợp lệ hay không. App vẫn phải verify token, issuer/audience, expiry, signature, scopes/claims và quyền đọc hóa đơn thuộc tenant nào. Chặn Pod không đúng label không thể thay các kiểm tra ấy.

**Không đưa credential thật vào lab hoặc bài kiểm thử.** `<TOKEN>` là placeholder giải thích cấu trúc request, không phải ví dụ token hợp lệ.

### 6.2. Identity của network peer không phải identity của người dùng

Ngay cả nếu dataplane biết source Pod IP/namespace label, chúng có thể thuộc:

- Reverse proxy phục vụ **hàng nghìn users**.
- Batch job được cấp quyền truy cập backend ở L4 nhưng chỉ được chạy một số operations.
- Một Pod bị xâm nhập đang phát request trái phép từ network identity đã được allow.
- Một Pod có ServiceAccount hợp lệ nhưng không có quyền đọc dữ liệu tenant khác.

Do đó phân quyền application phải kiểm tra **end-user identity** và **object-level permission**, không chỉ tin rằng source network nằm trong allowlist.

### 6.3. Kubernetes RBAC khác NetworkPolicy

| Tài nguyên/quyền | Cơ chế |
| --- | --- |
| ServiceAccount có thể `get secrets` trong namespace? | Kubernetes **RBAC** |
| Pod có thể gọi TCP/443 tới API server? | NetworkPolicy, CNI, node/firewall rules theo phạm vi |
| Token ServiceAccount có được API server chấp nhận không? | Kubernetes authentication |
| ServiceAccount được `create deployment` không? | Kubernetes RBAC authorization |
| Pod frontend được kết nối Pod invoice:8080 không? | NetworkPolicy ingress/egress |
| User có được refund payment không? | App authorization/policy engine |

Một ServiceAccount không có RBAC `list pods` vẫn có thể gọi một HTTP app qua Service nếu network cho phép; ngược lại, một ServiceAccount có quyền `get secrets` có thể gọi Kubernetes API qua con đường khác không chịu restriction của một Pod cụ thể. **Không coi network segmentation là thay thế cho least-privilege RBAC.**

### 6.4. Pod labels là input của policy, phải quản trị ownership

Nếu một tenant có quyền tạo/sửa Pod với label `role=trusted` trong namespace mà chính sách allow dựa vào label đó, tenant có thể tự tạo Pod thuộc peer set được allow. Phạm vi thao túng còn tùy RBAC/admission và ownership của labels/Namespaces.

Đặc biệt nếu NetworkPolicy dùng `namespaceSelector.matchLabels: trust=internal`, người có quyền đổi label của Namespace có thể mở rộng đối tượng được phép. Cần admission policy, quản lý namespace ownership và RBAC phù hợp; **labels không tự là một danh tính mật mã khó giả mạo**.

## 7. Plugin-dependent behavior: vì sao cùng YAML có thể cho kết quả khác nhau?

CNI là một hệ sinh thái plugin/dataplane, không phải một engine duy nhất. Một networking solution có thể dùng iptables, nftables, eBPF, OVS, cloud-native routing hoặc phối hợp nhiều lớp. **Kubernetes NetworkPolicy mô tả intent chung**, còn việc thực thi nằm ở implementation hỗ trợ.

### 7.1. Những khác biệt cần xác minh

| Khu vực | Vấn đề | Không nên mặc định |
| --- | --- | --- |
| **Enforcement** | Plugin có hỗ trợ NetworkPolicy ingress/egress không, đã bật chưa? | API nhận YAML là đã enforce |
| **Service VIP/NAT** | DNAT/SNAT xảy ra trước hay sau điểm policy engine xét packet? | `ipBlock` match IP của Service như dự đoán ở mọi plugin |
| **Node traffic** | Traffic từ node host tới Pod, Pod tới local node/hostNetwork được xử lý thế nào? | Default-deny cô lập Pod khỏi mọi process trên node |
| **hostNetwork** | Pod dùng network namespace của host, không có Pod networking thông thường | Mọi policy chọn Pod đều chặn hostNetwork Pod y hệt Pod thường |
| **Named ports/endPort** | Plugin có implement đầy đủ không? | Tất cả plugin hỗ trợ tên/range như nhau |
| **IPv4/IPv6** | Rule `ipBlock` cho family nào, dataplane dual-stack có đầy đủ không? | IPv4 CIDR cấm cả IPv6 |
| **SCTP/UDP/TCP** | Protocol support, conntrack/stateful return traffic | Test TCP chứng minh UDP/SCTP hoạt động |
| **Default-deny + DNS** | DNS đi tới Pod DNS, NodeLocalDNSCache, proxy hay node IP? | Rule chọn CoreDNS Pods luôn đủ cho mọi node |
| **Policy propagation** | Khi Pod/label/policy đổi, dataplane update nhanh đến đâu? | Gói tin đầu tiên sau apply đã phản ánh ngay policy |
| **Policy của vendor** | Custom CRD L7/FQDN/deny precedence khác API chuẩn | Vendor CRD có semantics y hệt Kubernetes NetworkPolicy |

### 7.2. Kiểm tra CNI thực tế, không đoán từ tên cluster

Các giải pháp thường gặp gồm Calico, Cilium, Antrea, các plugin cloud/managed và sự kết hợp nhiều thành phần. Không khẳng định mọi lần cài đặt đều support cùng features chỉ vì tên sản phẩm. Trong cluster dùng chung, kiểm tra tài liệu platform, namespace/DaemonSet thực tế hoặc hỏi người sở hữu CNI:

~~~bash
kubectl get nodes -o wide
kubectl get networkpolicies -A
kubectl get daemonsets -A
~~~

Lệnh `get daemonsets -A` có thể bị RBAC từ chối. Không cần quyền truy cập host hoặc thay CNI config để kiểm tra lesson lab. Không xóa/restart node agent/network plugin trong `kube-system` chỉ để “reset rule”.

### 7.3. Tránh suy từ một lần wget

Nếu sau khi apply policy, một kết nối vẫn thành công, có thể:

- Plugin không enforce hoặc policy chưa hội tụ.
- Client đang reuse TCP connection/conntrack entry có sẵn.
- Có NetworkPolicy khác cộng dồn quyền allow.
- Selector không khớp Pod/Namespace dự kiến.
- Client đi qua node/proxy/hostNetwork hay đường traffic không như thiết kế.
- Packet match xảy ra sau NAT/Service translation theo cách khác kỳ vọng.

Muốn kiểm chứng, thử **kết nối mới**, kiểm tra tất cả policies, Pod/Namespace labels, direct PodIP và Service VIP, logging/counters của đúng dataplane. Một phép thử đơn lẻ không đủ chứng minh tính nhất quán của enforcement.

## 8. NAT, Service ClusterIP và `ipBlock`: tầng địa chỉ có thể thay đổi

Giả sử client Pod gọi:

~~~text
http://orders:8080/
       ↓ DNS
Service ClusterIP 10.96.18.70:8080
       ↓ Service dataplane chọn backend
PodIP 10.244.2.15:80
~~~

NetworkPolicy egress tại source Pod hoặc ingress tại destination Pod có thể được thực thi tại hook/điểm khác nhau, trong khi Service VIP có thể đã bị dịch đích sang PodIP. **Kubernetes NetworkPolicy không cam kết một thứ tự chung áp dụng NAT trước/sau policy cho mọi plugin, hạ tầng và Service implementation.**

### 8.1. Tránh đưa Service CIDR vào ipBlock rồi giả định chính sách đúng

Ví dụ muốn chỉ cho egress tới Service `orders`, **không nên mặc định**:

~~~yaml
# Ví dụ KHÔNG AN TOÀN khi dùng làm rule cho Service theo tên:
egress:
  - to:
      - ipBlock:
          cidr: 10.96.18.70/32
~~~

Nếu dataplane đánh giá packet sau khi DNAT tới PodIP, rule theo ClusterIP có thể không match. Với implementation khác, behavior có thể khác. Nếu ứng dụng backend là Pods được chọn bằng labels, ưu tiên `podSelector`/`namespaceSelector` trong NetworkPolicy tiêu chuẩn.

Nếu cần phân quyền theo **logical Service** thay vì tập Pods, tìm hiểu capability riêng của CNI/mesh/Gateway; đừng giả lập security model bằng một ClusterIP dễ đổi mà không kiểm chứng.

### 8.2. ipBlock cho pod IP cũng nguy hiểm

Pod IP có thể thay đổi khi reschedule, IP pool theo CNI khác nhau, workload đa cluster/dual-stack và source NAT có thể thay địa chỉ. Nếu CIDR bao phủ toàn Pod range, rule có thể mở quyền tới nhiều tenants ngoài ý muốn. Dùng IPBlock cho external destinations theo threat model và tài liệu plugin, không dùng nó làm cách đơn giản để cấp “đúng một Pod”.

### 8.3. NodePort, LoadBalancer và source IP

Traffic ngoài cluster có thể tới `NodeIP:nodePort`, qua cloud load balancer, reverse proxy, Gateway hoặc `externalTrafficPolicy: Cluster/Local`. Những cơ chế SNAT/DNAT có thể thay source IP mà ingress policy engine thấy. Điều này ảnh hưởng `ipBlock` cho IP nguồn:

- `externalTrafficPolicy: Local` thường hỗ trợ giữ source IP trong các trường hợp phù hợp, nhưng không loại bỏ NAT/proxy nằm trước node.
- `Cluster` có thể làm source IP bị thay trong một số dataplane.
- Thứ tự thực thi NetworkPolicy và các bước translate không được chuẩn hóa thống nhất cho mọi giải pháp.

**Không dùng một ipBlock allowlist dựa vào IP người dùng làm kiểm soát danh tính độc lập.** Hãy xác minh packet path và sử dụng auth/TLS/ingress restrictions phù hợp.

## 9. Node traffic, hostNetwork và traffic ngoài phạm vi policy

### 9.1. Mô hình node khác mạng Pod bình thường

Pod thông thường có network namespace/PodIP do CNI quản lý; Pod `hostNetwork: true` dùng network namespace node. Hành vi NetworkPolicy đối với Pod hostNetwork và process chạy trực tiếp trên node **không đồng nhất giữa plugins**. Một số CNI có host policy/node policy riêng để bảo vệ node, khác `networking.k8s.io/v1`.

Kubernetes mô tả những giới hạn quan trọng về traffic giữa Pod và **node chứa Pod** (host-originated/local-node traffic); không nên kỳ vọng NetworkPolicy tiêu chuẩn có thể cắt mọi traffic tới/từ kubelet/host chỉ nhờ default-deny. Các trường hợp ngoài mô hình Pod-vs-Pod có thể được plugin xử lý khác nhau, vì thế phải kiểm chứng theo implementation.

### 9.2. NetworkPolicy không thay firewall hoặc bảo vệ host

Nếu mục tiêu là:

- Chặn truy cập SSH/API host từ VPC.
- Giới hạn metadata service của cloud, node-local proxy hoặc host-local ports.
- Cấm host process gọi Pod sensitive.
- Chặn traffic trên physical interface trước khi CNI xử lý.

thì thường phải phối hợp **host firewall, cloud security groups, node-network policies/vendor CRD, workload identity và platform configuration**. Chỉ dùng Namespace default-deny rồi tuyên bố host được bảo vệ là sai.

### 9.3. Loopback trong cùng Pod

Các containers trong một Pod **chia sẻ network namespace** và thường có thể kết nối qua `localhost:<port>`. NetworkPolicy không phải hàng rào cách ly các containers **nội bộ cùng Pod** hay phân biệt hai processes cùng Pod bằng labels. Nếu một sidecar bị chiếm quyền, nó có thể tiếp cận các local listeners/volumes tùy cấu hình, dù policy bên ngoài chỉ chọn Pod.

Đừng đặt workload không tin cậy trong cùng Pod với process giữ secrets rồi dựa vào NetworkPolicy để cách ly chúng. Dùng Pod separation, permissions và process/container security boundaries.

## 10. DNS, FQDN và egress default-deny

### 10.1. Kubernetes NetworkPolicy chuẩn không chọn hostname đích

Không có selector chuẩn:

~~~yaml
# KHÔNG hợp lệ trong Kubernetes NetworkPolicy v1:
to:
  - dnsName: api.partner.example
~~~

Policy peer chuẩn dùng `podSelector`, `namespaceSelector` hoặc `ipBlock`. Một số networking solutions cung cấp **FQDN policies** riêng, thường qua CRDs, DNS proxy và cơ chế lưu IP mapping theo DNS responses. Chúng có giới hạn về TTL, CDN nhiều IP, DNS bypass, certificate verification và caching.

**Allow theo FQDN không đồng nghĩa verify certificate hostname hoặc xác thực server.** Nếu app không kiểm tra TLS certificate, DNS spoofing/compromised endpoint có thể vẫn gây rủi ro. Cần TLS server identity và application-layer verification.

### 10.2. Default-deny egress dễ làm DNS bị chặn

Một Pod có `dnsPolicy: ClusterFirst` thường hỏi cluster DNS Service (ví dụ CoreDNS) qua UDP/53, đôi khi TCP/53. Nếu egress bị cô lập mà bạn chỉ cho TCP/443 tới API backend, tên DNS có thể không resolve được. Khi đó log ứng dụng báo “cannot resolve host” hoặc timeout, dễ bị nhầm thành CoreDNS hỏng.

Trước khi cho phép DNS, cần xác định:

- DNS Service `kube-dns`/tên tương ứng ở namespace nào?
- CoreDNS Pods có labels nào? Có NodeLocal DNSCache không?
- DNS server IP trong `/etc/resolv.conf` của Pod là gì?
- Network plugin áp policy trước/sau Service translation như thế nào?
- Có cần UDP **và** TCP port 53 không?
- DNS query đến upstream hoặc DoH/DoT có đi qua proxy khác không?

### 10.3. Ví dụ cho egress DNS theo selectors — phải đối chiếu labels thật

~~~yaml
# Chỉ là đoạn minh họa rule, KHÔNG áp dụng không kiểm tra cluster.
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
~~~

`kubernetes.io/metadata.name` là label phổ biến trên Namespace ở các phiên bản hiện đại; CoreDNS Pods **không bắt buộc** mang `k8s-app=kube-dns` ở mọi bản phân phối. Những cluster dùng **NodeLocal DNSCache** có thể nhận query qua địa chỉ node-local/hostNetwork, không nhất thiết match selector CoreDNS Pods như ví dụ. Khi đó phải dùng hướng dẫn policy của chính plugin/cluster, không tự broad-allow toàn node subnet.

Kiểm tra:

~~~bash
kubectl -n <APP_NAMESPACE> exec <POD> -- cat /etc/resolv.conf
kubectl get namespace kube-system --show-labels
kubectl -n kube-system get service kube-dns -o yaml
kubectl -n kube-system get pods --show-labels
~~~

Nếu RBAC không cho phép xem `kube-system`, nhờ platform cung cấp thông số DNS để viết policy chính xác. **Không tự nâng RBAC** để thực hành.

### 10.4. DNS allow không thay egress identity

Nếu bạn cho một Pod gửi DNS queries tới resolver, Pod có thể hỏi nhiều tên miền; NetworkPolicy tiêu chuẩn **không phân tích/chặn query QNAME**. Với threat model exfiltration, DNS channel có thể là đường phát tán dữ liệu nếu không có DNS-specific controls. Hạn chế egress cần kết hợp resolver policy, domain filtering có kiểm soát, logging/alerting, network proxies, app auth và các controls khác.

## 11. L7 HTTP policies, service mesh và CNI extensions

Một số sản phẩm có tính năng cao hơn NetworkPolicy cơ bản:

| Khả năng | API/cơ chế thường gặp | Có nằm trong `networking.k8s.io/v1` NetworkPolicy? |
| --- | --- | --- |
| HTTP method/path/headers | L7 proxy, service mesh AuthorizationPolicy, vendor network CRDs | Không |
| HTTP JWT verification | Gateway/Ingress auth filters, mesh/ext auth, application | Không |
| TLS client/server certificate validation | TLS/mTLS endpoint, mesh identity | Không |
| DNS/FQDN egress allow | Vendor-specific FQDN policy, egress proxy | Không |
| Explicit deny/priority/tiered policy | Một số CRDs của network plugin | Không |
| Host/node firewall policy | Host endpoint/host policy/cloud firewall | Không |
| Pod L3/L4 connectivity allow/deny | Kubernetes NetworkPolicy + supported dataplane | Có |

Ví dụ một vendor có thể cung cấp CRD `CiliumNetworkPolicy` hoặc `GlobalNetworkPolicy` với L7, FQDN hoặc deny semantics **riêng**. Tên resource, vị trí field, thứ tự precedence và việc tương tác với Kubernetes NetworkPolicy **khác nhau theo vendor và version**. Không copy một manifest vendor rồi đổi `kind: NetworkPolicy` với kỳ vọng semantics giữ nguyên.

### 11.1. L7 policy cũng không mặc định an toàn nếu thiếu identity

Cho `GET /health` và chặn `POST /admin` là kiểm soát HTTP path/method, nhưng nếu proxy không xác minh JWT/mTLS identity thì vẫn không biết ai đang gửi GET hoặc POST. L7 filters và auth là các lớp riêng; nếu proxy terminate TLS, phải bảo vệ đường tiếp theo hoặc đảm bảo backend policy phù hợp.

### 11.2. Policy thứ tự bất đồng nhất giữa các công cụ

Kubernetes NetworkPolicy chuẩn là **additive allow**. Một CNI cung cấp **deny rules/tiered policies** qua CRD có thể làm network behavior không tương đồng với phép union các NetworkPolicy chuẩn. Khi điều tra “đã allow mà vẫn bị chặn”, phải kiểm tra **mọi lớp policy đang hoạt động**, không chỉ `kubectl get netpol`.

### 11.3. Mã hóa CNI vẫn cần threat modeling

WireGuard/IPsec ở mạng node có thể mã hóa một đoạn tuyến, nhưng:

- Traffic có thể được giải mã tại node trước khi đến ứng dụng.
- Một số luồng nội node, hostNetwork hoặc external egress có thể không cùng phạm vi mã hóa.
- Network packet đã được mã hóa không tự mang application user identity.
- Các client/proxy có thể kết thúc TLS tại nhiều hop trước khi vào Pod.

Vì vậy cần ghi rõ **chặng nào mã hóa, bên nào sở hữu khóa và bên nào được coi tin cậy**. Chứng nhận “traffic encrypted” chỉ có giá trị khi nêu phạm vi.

## 12. Mô hình threat và defense-in-depth thực tế

Hãy xem một API thanh toán nội bộ:

~~~mermaid
flowchart LR
    USER["Người dùng"] -->|"HTTPS"| EDGE["Gateway / WAF / auth"]
    EDGE --> FRONT["Frontend Pod"]
    FRONT -->|"Allowed flow theo NP"| API["Payments API Pod"]
    API -->|"mTLS hoặc TLS"| DB["Database"]
    ID["Identity/OIDC/JWT"] -.-> FRONT
    AUTH["App authorization + audit"] -.-> API
    POL["NetworkPolicy + CNI enforcement"] -.-> FRONT
    POL -.-> API
    RBAC["RBAC + Secret management"] -.-> API
~~~

| Threat | Kiểm soát chính | Vai trò bổ trợ của NetworkPolicy |
| --- | --- | --- |
| Pod thuộc nhóm khác scan toàn cluster | Pod/namespace segmentation, least privilege | Giảm các đường L3/L4 không cần thiết |
| Traffic bị nghe lén trên network path | TLS/mTLS hoặc encryption phù hợp | Không mã hóa, chỉ hạn chế ai kết nối |
| JWT giả/expired | Authn verify issuer/audience/signature/expiry | Không kiểm token |
| User truy cập dữ liệu tenant khác | App-level authz, object ownership checks | Không thấy request body/resource ID |
| Pod bị compromise dùng API hợp lệ làm dữ liệu rò rỉ | Egress controls, app authz, detection, secrets hygiene | Có thể thu hẹp đích kết nối; không ngăn lạm dụng flow được allow |
| Worker Pod đọc Secret qua API | RBAC, workload identity, admission, encryption at rest | Không thay quyền API |
| App gọi rogue endpoint với DNS spoof | TLS cert verification, DNS security, egress proxy | Không chứng minh identity của endpoint |
| CNI agent bị xâm nhập hoặc node root bị kiểm soát | Node hardening, RBAC, secure boot/OS, monitoring | Policy enforcement cùng trust domain có thể bị vượt |
| Lộ port quản trị qua NodePort/Gateway | Gateway/firewall/WAF/auth, Service exposure review | Có thể hỗ trợ giới hạn ingress Pod, nhưng không là bảo vệ duy nhất |

### 12.1. Zero Trust không chỉ là “default deny”

Default-deny là một guardrail hữu ích nhưng **Zero Trust** đòi identity mạnh, least privilege ở từng lớp, continuous authorization, segmentation, encryption khi cần, giám sát và xử lý sự cố. Một Namespace gắn label “trusted” không tự làm Pod bên trong đáng tin về mặt mật mã.

### 12.2. Phân quyền quản lý policy

Một policy có thể bị vô hiệu về mặt ý nghĩa nếu chính người chạy workload được quyền xóa nó hoặc tự gắn labels để lọt vào allowlist. Thiết kế ownership:

- Platform/security team sở hữu baseline policies, Node/CNI config, namespace trust labels.
- App team khai báo những luồng egress/ingress cần thiết nhưng quyền sửa/xóa baseline phải được kiểm soát.
- RBAC/admission/GitOps review bảo vệ quyền tạo/xóa NetworkPolicy và metadata ảnh hưởng selector.
- Audit log và change tracking ghi lại việc đổi labels, policy, plugin version và deployment annotations.

Không cần mọi cluster triển khai cùng mô hình sở hữu, nhưng phải có **một chủ thể chịu trách nhiệm** cho policy và một cơ chế rollback rõ ràng.

## 13. Bài lab an toàn: ingress isolation với Nginx và hai clients

Lab chỉ tạo namespace **`np-boundaries-lab`**, Deployment Nginx, Service ClusterIP và hai BusyBox Pods. Không dùng `hostNetwork`, `privileged`, không chỉnh CNI/DaemonSets/host firewall và không mở NodePort. Nội dung Nginx là trang mặc định, không có thông tin nhạy cảm. Mục tiêu là **quan sát enforcement** và hiểu rằng một network-allowed client vẫn truy cập HTTP không cần authentication vì app demo **không triển khai auth**.

### 13.1. Điều kiện trước khi chạy

- Cluster thử nghiệm và context đã xác nhận; quyền tạo Namespace/Pod/Deployment/Service/NetworkPolicy trong phạm vi lab.
- Plugin được biết hoặc cần kiểm chứng hỗ trợ NetworkPolicy; nếu không hỗ trợ, policy vẫn có thể tạo nhưng kết quả không bị chặn.
- Node có thể kéo image Nginx/BusyBox hoặc mirror được phê duyệt.
- Không có baseline policies/admission của tổ chức chặn lab ngoài dự kiến; nếu có, **không lách policy** mà điều chỉnh theo quy trình được phép.

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl create namespace np-boundaries-lab
~~~

Nếu namespace tên đó đã tồn tại và có workload của người khác, không xóa/sửa. Chọn namespace lab theo quy trình, và sửa lại tên trong tất cả manifests.

### 13.2. Manifest web và hai client Pods

Lưu `np-boundaries-lab.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: np-boundaries-lab
  labels:
    app: web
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
      automountServiceAccountToken: false
      containers:
        - name: nginx
          image: docker.io/library/nginx:stable-alpine
          imagePullPolicy: IfNotPresent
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
              cpu: 25m
              memory: 32Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: np-boundaries-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: client-allowed
  namespace: np-boundaries-lab
  labels:
    role: allowed
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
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
  name: client-untrusted
  namespace: np-boundaries-lab
  labels:
    role: untrusted
spec:
  automountServiceAccountToken: false
  containers:
    - name: client
      image: docker.io/library/busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
~~~

~~~bash
kubectl apply -f np-boundaries-lab.yaml
kubectl -n np-boundaries-lab rollout status deployment/web --timeout=180s
kubectl -n np-boundaries-lab wait --for=condition=Ready pod/client-allowed --timeout=180s
kubectl -n np-boundaries-lab wait --for=condition=Ready pod/client-untrusted --timeout=180s
kubectl -n np-boundaries-lab get deployments,services,pods -o wide --show-labels
~~~

Kỳ vọng: Deployment có hai Pods Ready, Service `web:8080` và hai clients Running/Ready. Nếu rollout failed do image pull, Pod Security Admission, quota hay scheduling, **giải quyết nguyên nhân ấy trước khi thử NetworkPolicy**.

### 13.3. Baseline trước khi áp policy

~~~bash
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- http://web:8080/

kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/
~~~

Trong cluster lab chưa có policy ingress hạn chế, cả hai thường nhận được HTML mặc định của Nginx. Đây là **HTTP không yêu cầu credential** vì app demo không implement authentication. Điều đó **không** có nghĩa hai client được xác thực hay dữ liệu được mã hóa.

Nếu baseline đã thất bại, kiểm tra `kubectl describe pod`, `EndpointSlice`, Service targetPort, DNS và baseline policies từ plugin. Không tiếp tục khẳng định enforcement khi đường kết nối cơ bản chưa chạy.

### 13.4. Áp ingress policy cho đúng client

Lưu `web-allow-only.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-only-client
  namespace: np-boundaries-lab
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
~~~

~~~bash
kubectl apply -f web-allow-only.yaml
kubectl -n np-boundaries-lab get networkpolicy
kubectl -n np-boundaries-lab describe networkpolicy web-allow-only-client
kubectl -n np-boundaries-lab get pods --show-labels -o wide
~~~

Điểm quan trọng: NetworkPolicy rule port **80** là cổng backend Pod/Nginx trong lab; Service dùng `port:8080`, `targetPort:http` (resolve thành 80). Nơi policy match so với Service DNAT vẫn phụ thuộc dataplane, nhưng **chọn đúng Pod và backend port** giúp ví dụ phản ánh mô hình ingress NetworkPolicy thông thường.

### 13.5. So sánh allowed và untrusted

~~~bash
# Client có role=allowed: kỳ vọng thành công.
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- http://web:8080/

# Client role=untrusted: thường timeout/thất bại nếu CNI enforce.
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/
~~~

Nếu plugin thực thi policy đúng và không có policy khác mở đường, `client-allowed` vẫn kết nối, `client-untrusted` bị chặn. Không cần HTTP 403: firewall ở L3/L4 thường **drop/timeout** chứ không trả HTTP authorization response. Khi policy fail, mã lỗi `wget` có thể khác nhau.

**Không đồng nhất** “allowed thành công” với “authenticated”: `client-allowed` gửi HTTP không credential và Nginx trả trang mặc định, vì app không có auth. NetworkPolicy chỉ chọn nguồn network được phép theo labels.

### 13.6. Direct PodIP để tách Service DNS/NAT

Nếu Service test cho kết quả bất ngờ, dùng Bash/Unix lấy một Pod web:

~~~bash
WEB_POD=$(kubectl -n np-boundaries-lab get pods \
  -l app=web -o jsonpath='{.items[0].metadata.name}')

WEB_IP=$(kubectl -n np-boundaries-lab get pod "$WEB_POD" \
  -o jsonpath='{.status.podIP}')

echo "Selected web Pod: $WEB_POD"
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"
~~~

Ví dụ giả định IPv4 PodIP; nếu IPv6 phải dùng URL literal trong dấu ngoặc vuông. Khi direct PodIP và Service cho kết quả khác nhau, cần xem Service DNAT, endpoint selection, policy enforcement điểm nào, DNS và plugin docs, không kết luận một lớp duy nhất từ test bất thường.

### 13.7. Ghi lại bằng chứng theo bảng

| Phép thử | Trước ingress policy | Sau ingress policy nếu CNI enforce |
| --- | --- | --- |
| `client-allowed → web:8080` | Thường OK | OK |
| `client-untrusted → web:8080` | Thường OK | Bị chặn |
| `client-allowed → direct WebPodIP:80` | Thường OK | OK |
| `client-untrusted → direct WebPodIP:80` | Thường OK | Bị chặn |
| `client-allowed → web:8080` có token? | Không có | Vẫn không cần, vì Nginx demo không có auth |
| Kết nối dùng HTTPS? | Không | Không — NetworkPolicy không tự bật TLS |

Nếu denied client **vẫn truy cập được**, cần kiểm tra CNI plugin có enforce không, policy có chọn đúng web Pod không, namespace labels, các allow policies khác, dataplane convergence, hostNetwork và Service NAT. **Đừng thay Node/DaemonSet hoặc thêm host firewall tùy tiện** trên cluster dùng chung.

## 14. Lab cộng dồn policy: tại sao default deny không “thắng” một allow khác?

Trong namespace lab, tạo thêm **một ingress allow rộng có chủ đích** để chứng minh NetworkPolicy rules hợp nhất; sau đó xóa ngay. Không triển khai ví dụ này vào production.

Lưu `web-allow-all-lab.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web-allow-all-lab
  namespace: np-boundaries-lab
spec:
  podSelector:
    matchLabels:
      app: web
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector: {}
      ports:
        - protocol: TCP
          port: 80
~~~

~~~bash
kubectl apply -f web-allow-all-lab.yaml
kubectl -n np-boundaries-lab exec client-untrusted -- \
  wget -T 5 -qO- http://web:8080/

kubectl -n np-boundaries-lab get networkpolicies

# Xóa policy nới rộng sau phép thử.
kubectl -n np-boundaries-lab delete networkpolicy web-allow-all-lab
~~~

Trong cùng namespace, `podSelector: {}` ở `from` chọn mọi Pods; policy mới cho phép cả `client-untrusted` tới web:80 dù policy cũ chỉ allow `role=allowed`. Vì NetworkPolicy là **additive**, policy rộng đã mở thêm traffic.

Sau khi xóa policy rộng, đợi dataplane hội tụ và thử lại `client-untrusted` để xác nhận nó bị chặn. Đừng giả định phép thử ngay lập tức trên connection cũ là kết quả cuối; tạo kết nối mới và xem controller/plugin observability.

## 15. Lab tùy chọn: egress allow và DNS bị ảnh hưởng

Mục tiêu: quan sát rằng một Pod egress-isolated có thể được allow gọi **Pod backend trực tiếp** nhưng không resolve `web` nếu DNS không được allow. Bước này chỉ cho **`client-allowed`** trong namespace lab, không dùng default-deny egress toàn namespace.

### 15.1. Tạo egress policy chỉ cho web backend TCP/80

Lưu `client-web-only-egress.yaml`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: client-web-only-egress
  namespace: np-boundaries-lab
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
~~~

~~~bash
kubectl apply -f client-web-only-egress.yaml

# Kết nối trực tiếp, sử dụng WEB_IP đã lấy ở mục 13.6.
kubectl -n np-boundaries-lab exec client-allowed -- \
  wget -T 5 -qO- "http://$WEB_IP:80/"

# DNS có thể không còn được cho phép tùy dataplane/đường DNS.
kubectl -n np-boundaries-lab exec client-allowed -- \
  nslookup web
~~~

Với plugin enforce egress như dự kiến, direct PodIP web:80 được policy cho phép (và ingress cũng cho phép) nhưng DNS tới CoreDNS thường không nằm trong allowlist. Tuy vậy, **không hứa DNS chắc chắn fail trên mọi CNI**, vì NodeLocal DNSCache/host-network exceptions, service translation và chính sách nền của plugin có thể làm behavior khác. Ghi nhận cấu hình DNS và result thực tế.

### 15.2. Không copy “allow DNS” trước khi biết DNS target

Muốn vừa egress deny vừa dùng Service DNS trong một ứng dụng thật, cần bổ sung rule DNS **đúng địa chỉ đích và plugin semantics**; mẫu rule namespaceSelector/podSelector ở mục 10 chỉ dùng khi đã xác nhận CoreDNS Pod labels. Nếu NodeLocal DNSCache ở địa chỉ node-local, có thể cần thiết kế khác. Không broad-allow `0.0.0.0/0` chỉ để chữa tên DNS.

### 15.3. Khôi phục egress trước khi dọn

~~~bash
kubectl -n np-boundaries-lab delete networkpolicy client-web-only-egress
kubectl -n np-boundaries-lab exec client-allowed -- nslookup web
~~~

Khi egress isolation được xóa và không có policy khác chặn, DNS thường hoạt động trở lại sau khi dataplane hội tụ. Nếu chưa, kiểm tra CoreDNS, Pod resolver, plugin logs và policies khác.

### 15.4. Dọn namespace lab

~~~bash
kubectl delete namespace np-boundaries-lab
~~~

**Chỉ chạy khi namespace này được tạo riêng cho bài học và không chứa dữ liệu cần giữ**. Xóa namespace tác động tất cả resources namespaced bên trong; không sử dụng lệnh dọn trên namespace dùng chung/production.

## 16. Cách kiểm chứng encryption và authentication — ngoài NetworkPolicy

Lab đã minh họa **phân quyền luồng**. Để kiểm tra security yêu cầu cao hơn, phải dùng kiểm thử riêng:

| Yêu cầu | Cách xác minh thích hợp | Vì sao NetworkPolicy không đủ? |
| --- | --- | --- |
| TLS client→Gateway | TLS handshake, certificate hostname/SAN, cipher/protocol, trusted CA | NP không tham gia certificate verification |
| TLS/mTLS Gateway→backend | Gateway/backend TLS policy, proxy/app config, cert identity và logs | NP chỉ kiểm soát network flow |
| mTLS giữa services | Mesh/dataplane mTLS status, peer certificate, fail-closed policy | NP không cấp hoặc xác minh workload identity |
| User auth | Request không token → 401; invalid token → 401; valid token → success theo quyền | NP không đọc JWT/cookie |
| Authorization | Token user A truy cập resource user B → 403/404 theo app policy | NP không biết object ownership |
| Secret security | RBAC review, encryption-at-rest config, rotation, audit logs | NP không cấm API server đọc Secret |
| DNS/FQDN egress | DNS/proxy/FQDN policy thực tế và TLS server identity | NP chuẩn không chứa DNS-name selectors |
| Packet confidentiality | Test theo chặng, pcap trong lab được phép hoặc telemetry encryption của platform | Chỉ thấy TCP allow/drop không cho biết payload được mã hóa |

Nếu muốn packet capture để xác nhận plaintext/TLS trên cluster lab, hãy dùng cơ chế debug được platform phê duyệt, giới hạn dữ liệu demo và quyền truy cập. **Không cần và không nên triển khai privileged sniffer trên production hoặc thu payload có thông tin thật** chỉ để chứng minh NetworkPolicy không mã hóa.

### 16.1. HTTP 401, 403, timeout và TLS error có ý nghĩa khác nhau

~~~text
TCP connect timeout/drop → có thể network policy, firewall, route, app.
TLS handshake/cert error → TLS config, trust, SNI/certificate mismatch.
HTTP 401               → app/proxy chưa chấp nhận identity.
HTTP 403               → app/proxy từ chối authorization.
HTTP 404               → path/service route hoặc app resource không tồn tại.
HTTP 5xx               → backend/proxy/app/dependency failure.
~~~

Không suy chỉ từ một mã lỗi rằng đúng lớp bảo mật đã hoạt động. Ví dụ reverse proxy có thể trả HTTP 403 trước app, trong khi policy TCP chưa hề chặn; một firewall có thể gửi TCP RST thay vì timeout tùy implementation.

## 17. Troubleshooting: policy áp rồi nhưng “vẫn thông” hoặc “mất mạng”

### 17.1. Chuỗi kiểm tra bắt đầu từ desired state

~~~bash
kubectl config current-context
kubectl -n <NAMESPACE> get networkpolicies -o yaml
kubectl -n <NAMESPACE> get pods -o wide --show-labels
kubectl get namespaces --show-labels
kubectl -n <NAMESPACE> describe pod <POD_NAME>
kubectl -n <NAMESPACE> get services
kubectl -n <NAMESPACE> get endpointslices
~~~

Đọc các trường cụ thể:

- `NetworkPolicy.metadata.namespace`: policy chọn Pod ở namespace nào?
- `spec.podSelector`: Pod nhận policy có đúng labels không?
- `policyTypes`: policy cô lập Ingress, Egress hay cả hai?
- `ingress[].from` và `egress[].to`: AND/OR của peers có đúng ý định?
- `ports[].protocol/port/endPort`: TCP/UDP/SCTP, backend named port có tồn tại?
- `Namespace.metadata.labels`: namespaceSelector có match không?
- Các policies **khác** cũng chọn Pod đó: có allow rộng hơn không?
- Pod `hostNetwork`, DNS mode, NodeLocalDNSCache, Service dataplane và CNI plugin hỗ trợ?

### 17.2. Bảng triệu chứng và hướng khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Bước xác minh |
| --- | --- | --- |
| `kubectl apply` thành công nhưng không chặn gì | CNI không enforce, policy sai selector, policy khác allow | Capability plugin, labels, tất cả policies, direct PodIP |
| Chặn ở PodIP nhưng qua Service vẫn hoạt động | NAT/Service policy enforcement behavior hoặc path khác | Service VIP/EndpointSlice, CNI dataplane logs, kube-proxy/eBPF |
| `default-deny-egress` làm DNS fail | Chưa allow DNS hoặc NodeLocalDNSCache path khác | `resolv.conf`, UDP/TCP 53, DNS pods/node local, policy |
| Chỉ traffic từ node vẫn thông | Node/hostNetwork ngoại lệ hoặc host policy khác | Source node, dataplane docs, host firewall |
| Egress to external IP bị chặn bất ngờ | ipBlock không match sau NAT, CIDR sai, cloud firewall | Source/destination IP thực, plugin behavior, egress gateway |
| Chỉ một số IPv6 flows vẫn thông | Policy chỉ có IPv4 CIDR, dual-stack enforcement khác | PodIPs, Service IP families, IPv6 rules/plugin |
| Named port rule không hoạt động | Pod không có port name tương ứng, plugin chưa support | PodSpec ports, plugin version, CNI logs |
| Port range endPort sai | Feature/dataplane support hoặc value không hợp lệ | API validation, plugin support, tests |
| Policy A cho phép, policy B default-deny nhưng vẫn thông | Additive union của allow rules | Tổng hợp rules tất cả policies |
| Client đi qua proxy nên bị policy cho phép nhầm | Source network identity khác client thật | Packet path, SNAT, proxy IP, Gateway ingress |
| Traffic HTTP vẫn plaintext dù policy hoạt động | Chưa có TLS/mTLS | App listener/Gateway backend protocol, TLS test |
| JWT giả vẫn truy cập được API qua Pod được phép | App authn/authz thiếu hoặc sai | Auth middleware/proxy policy, app tests |
| App đã TLS nhưng vẫn không gọi được | NetworkPolicy/firewall/route chặn trước TLS | TCP connectivity rồi đến TLS handshake |
| Pod dùng ServiceAccount có quyền vượt nhu cầu | Kubernetes RBAC rộng | Role/RoleBinding/ClusterRole review; NP không sửa |
| Sau áp policy lưu lượng chập chờn | Policy propagation, conntrack/keep-alive, endpoint churn | Fresh connections, CNI counters, Pod restart/events |
| NP không cản intra-Pod localhost | Các container cùng namespace mạng | Tách Pod/process trust boundary, không dùng NP cách ly localhost |

### 17.3. Đọc đúng thứ tự giữa DNS, Service, Pod và app

~~~text
1. Source Pod đã được schedule và Ready?
  ↓
2. Target Pod/Service có backend Ready và đúng port?
  ↓
3. DNS trả địa chỉ đúng? (nếu dùng Service name)
  ↓
4. Direct PodIP:targetPort có thông không?
  ↓
5. NetworkPolicy ingress/egress có chọn Pods này không?
  ↓
6. CNI policy engine có enforce và có rule khác allow/deny?
  ↓
7. Service NAT, hostNetwork, node traffic, ipBlock có ảnh hưởng?
  ↓
8. TLS handshake/cert identity đúng?
  ↓
9. App authentication/authorization, HTTP behavior đúng?
~~~

Tại mỗi bước ghi **source namespace/Pod/IP**, **destination namespace/Pod/IP/Service**, **protocol/port**, thời điểm test và trạng thái policy/Pod; một câu “network không chạy” không đủ để tái hiện lỗi.

### 17.4. Kiểm tra dataplane có chủ sở hữu

Với môi trường có quyền phù hợp, người quản trị có thể xem policy hit/drop counters, flow logs, CNI agent logs hoặc network observability. Tên DaemonSet/CRD/metric phụ thuộc implementation. Đừng copy lệnh `iptables -F`, restart CNI DaemonSet hoặc sửa host routes để “chẩn đoán nhanh”: thao tác có thể phá network của nhiều tenant.

### 17.5. Không dựa vào chỉ một hướng traffic

Nếu Pod A gọi B thất bại:

1. Xem **A egress** có bị cô lập và cần allow tới B không.
2. Xem **B ingress** có bị cô lập và cần allow từ A không.
3. Xác nhận protocol/port, Pod labels và namespace labels.
4. Xác nhận response path theo conntrack/implementation, và policy khác không phủ định theo vendor semantics.

Kubernetes NetworkPolicy chuẩn thường hỗ trợ return traffic của kết nối được phép thông qua stateful dataplane; không cần tự viết một reverse rule cho mọi response packet bình thường. Nhưng traffic thứ hai như callback/new TCP connections từ B→A **là kết nối mới**, có thể cần allow theo hướng riêng.

## 18. Runbook triển khai policy an toàn trên cluster nhiều nhóm

### Bước 1 — Xác định threat model và phạm vi

Liệt kê những rủi ro cần giải quyết: Pod lateral movement, database exposure, external egress, DNS exfiltration, privileged host workloads, multi-tenant identity, dữ liệu plaintext, user authorization. Gắn từng rủi ro với **cơ chế tương ứng**, không mặc định NetworkPolicy giải quyết hết.

### Bước 2 — Inventory traffic trước khi chặn

Thu thập Service→Service dependencies, control-plane/kubelet interactions, observability, DNS, NTP nếu cần, service mesh, secrets store, databases, external APIs, callback/health checks và traffic từ Gateway/Ingress. Dùng flow logs/app traces trong phạm vi được cho phép; không thu payload thật không cần thiết.

### Bước 3 — Xác minh CNI hỗ trợ và kiểm thử enforcement

Kiểm tra version plugin, enforcement modes, supported peers/protocols, dual-stack, NodeLocalDNSCache, Service NAT, hostNetwork/host policies. Chạy **canary test** trong namespace lab với allowed và denied clients như mục 13, xác minh cả direct PodIP lẫn Service VIP.

### Bước 4 — Thiết kế least-privilege rules

Chọn Pod bằng labels có owner rõ ràng, ưu tiên kết hợp `namespaceSelector` + `podSelector` đúng AND. Tránh allow toàn namespace, quá rộng `ipBlock: 0.0.0.0/0`, hoặc port wildcard nếu chưa có yêu cầu. Ghi chủ sở hữu từng rule và nguồn dữ liệu xác minh dependency.

### Bước 5 — Thử egress/DNS riêng

Trước default-deny egress, xác định cluster DNS IP/Pods/NodeLocalDNSCache và các dependency outbound. Test UDP/TCP53, API endpoint, sidecars, metrics và external services. Không hardcode dải Service CIDR hoặc IP Cloud NAT nếu chưa hiểu CNI NAT behavior.

### Bước 6 — Kết hợp encryption và identity

Thiết lập TLS/mTLS theo đường đi, workload identity, secret rotation, RBAC least privilege, Gateway/Ingress auth, application authentication và fine-grained authorization. Kiểm thử âm tính: thiếu token, token hết hạn, sai audience, user sai tenant, cert không tin cậy, app state change trái phép.

### Bước 7 — Rollout có quan sát và rollback

Dùng GitOps/manifest review, rollout theo namespace/team, theo dõi policy drop counters, error rate, latency, DNS failures, connection resets và CNI agent health. Có rollback **theo nguồn quản lý**; đừng vá trực tiếp rồi để controller ghi đè ngoài ý định.

### Bước 8 — Định kỳ rà soát exceptions

Review policies đã mở quá rộng để chữa sự cố, namespace labels trust, unused ports, egress destinations, expired grants và plugin upgrades. Khi ứng dụng thêm dependency mới, cập nhật policy và SLO validation cùng Deployment, không coi policy là cấu hình “làm một lần rồi quên”.

## 19. Các tình huống thực tế để luyện tư duy

### Case A — NetworkPolicy chặn client lạ, nhưng API vẫn lộ thông tin

Backend `orders-api` chỉ allow ingress từ `role=frontend`. Frontend bị chiếm quyền hoặc auth logic sai, gửi `GET /orders/other-user`. NetworkPolicy cho TCP thông vì source Pod đúng label, còn app trả dữ liệu do thiếu object-level authorization.

**Bài học:** segmentation giảm exposure, nhưng **API authorization** phải kiểm tra quyền của từng user/tenant và audit hành vi. Không dùng source Pod label làm bằng chứng end-user identity.

### Case B — Chính sách egress theo Service ClusterIP thất bại sau nâng CNI

Team đặt `ipBlock` theo `ClusterIP:8080` để cho egress. Khi nâng dataplane, việc match IP sau DNAT thay đổi; request bị chặn mặc dù DNS vẫn đúng.

**Bài học:** semantics NAT order/Service path không nên được giả định cho ipBlock. Dùng Pod/namespace selectors khi mục tiêu là Pods; với external egress/FQDN dùng giải pháp có contract rõ ràng và test canary trước upgrade.

### Case C — Default deny làm toàn bộ ứng dụng “mất mạng”

Team áp `default-deny-egress` rồi chỉ mở TCP/443 tới API. Ứng dụng gọi `payments.api.svc` nhưng DNS UDP/TCP53 bị chặn. Logs báo “host not found”, team muốn restart CoreDNS.

**Bài học:** trước khi sửa DNS, kiểm tra Pod resolver/egress policy. Thêm allow DNS đúng CoreDNS/NodeLocalDNSCache implementation, không broad-allow toàn Internet.

### Case D — Đã có HTTPs ở Gateway nhưng database query vẫn plaintext

Client→Gateway dùng TLS; Gateway→backend Service dùng HTTP, backend→database TCP plaintext. NetworkPolicy chỉ cho backend Pod gọi DB port, nhưng không mã hóa chặng này.

**Bài học:** viết ra trust zones và kiểm chứng encryption trên **từng chặng**, không suy từ HTTPS ở edge ra end-to-end confidentiality. Dùng TLS/mTLS theo nghiệp vụ và kiểm chứng identity/trust roots.

### Case E — Plugin không enforce policy trong cluster thử nghiệm

Kỹ sư apply default-deny ingress, `kubectl get networkpolicy` hiển thị đầy đủ nhưng denied client vẫn gọi Nginx. Sau khi đối chiếu plugin docs mới thấy network plugin đang dùng không triển khai NetworkPolicy enforcement trong cấu hình ấy.

**Bài học:** tính đúng của YAML là **điều kiện cần**, không đủ. Cần dataplane phù hợp và integration tests kiểm chứng chính sách thực.

### Case F — Namespace selector mở quá rộng do indent sai

Ý định chỉ cho Pods `role=api` trong namespaces `team=payments` gọi database. YAML lại viết hai peers ở hai items khác nhau, nên tất cả Pods team payments **hoặc** tất cả Pods role api trong namespace policy đều được allow.

**Bài học:** `namespaceSelector` và `podSelector` trong **cùng một peer** là AND; tách peers ra là OR. Policy review phải kiểm tra cả cấu trúc YAML, không chỉ nhãn dễ đọc.

## 20. Câu hỏi tự kiểm tra

**1. `kubectl apply -f policy.yaml` thành công có chứng minh traffic bị chặn không?**  
Không. API server chỉ lưu/validate resource; cần plugin hỗ trợ và kiểm thử dataplane thực tế.

**2. NetworkPolicy có tự bật TLS khi allow TCP/443 không?**  
Không. Port 443 chỉ là số; app/proxy phải thật sự dùng TLS và verify chứng chỉ.

**3. Chỉ cho Pod frontend gọi backend có thay JWT authentication không?**  
Không. Network policy kiểm peer network, không xác định người dùng hoặc verify token.

**4. Default-deny ingress có cần một explicit deny rule không?**  
Không. Chọn Pod và bật `policyTypes: [Ingress]` mà không có ingress allow rules sẽ tạo ingress isolation.

**5. Nếu policy A allow frontend và policy B allow monitoring tới cùng backend, policy nào “thắng”?**  
Hai policy **cộng dồn** quyền; cả hai flows được phép nếu các điều kiện khác thỏa.

**6. Pod A→B thất bại khi cả A egress-isolated và B ingress-isolated. Cần kiểm tra gì?**  
Egress A cho đích/port và ingress B cho nguồn/port đều phải allow, cộng thêm routing/app conditions.

**7. `namespaceSelector` và `podSelector` trong cùng một peer dùng AND hay OR?**  
AND. Nếu tách thành hai peer list items, là OR.

**8. `ipBlock` theo Service ClusterIP có an toàn trên mọi CNI không?**  
Không. NAT/Service translation và policy hook order có thể khác nhau; nên dùng selectors với Pod endpoints khi phù hợp.

**9. Cùng Pod có hai containers, NetworkPolicy có chặn chúng gọi nhau qua localhost không?**  
Không dùng NetworkPolicy tiêu chuẩn để cách ly các processes/containers chung network namespace.

**10. Default-deny egress có thể làm DNS hỏng không?**  
Có. Cần cho traffic tới resolver phù hợp, thường UDP/TCP53, và xét NodeLocalDNSCache cùng plugin behavior.

**11. Có thể dùng NetworkPolicy chuẩn để allow `api.vendor.example` theo hostname không?**  
Không. Đó là FQDN extension/proxy-specific capability, không thuộc `networking.k8s.io/v1`.

**12. `ClientIP`, NAT hoặc proxy có thể làm ipBlock ingress khó dùng không?**  
Có. Địa chỉ mà plugin policy engine quan sát có thể khác địa chỉ gốc tùy packet path.

**13. Gateway HTTPS có nghĩa backend Service luôn HTTPS không?**  
Không. TLS termination ở Gateway có thể đi tiếp HTTP plaintext; cần kiểm chứng backend protocol/encryption.

**14. NetworkPolicy có thay Kubernetes RBAC `get secrets` không?**  
Không. RBAC quyết định quyền gọi API, NetworkPolicy quyết định network flow theo Pod hướng áp dụng.

**15. Một Pod có label `role=trusted` có phải danh tính mật mã của workload không?**  
Không. Label có thể được owner của Pod/Namespace quản lý/sửa theo quyền; cần admission, identity và RBAC phù hợp.

**16. HTTP 403 chứng minh NetworkPolicy đã chặn packet không?**  
Không. HTTP 403 thường do app/proxy authorization; policy L3/L4 thường drop/reject trước HTTP.

**17. CNI có WireGuard encryption thì NetworkPolicy mặc định tự mã hóa mọi traffic không?**  
Không. Encryption là capability/config riêng, scope các chặng được bảo vệ tùy plugin và topology.

**18. Vì sao không nên áp default-deny egress lên `kube-system` để kiểm thử?**  
Có thể chặn DNS/control-plane/system dependencies, làm hỏng toàn cluster. Hãy dùng namespace lab và plan rollback.

**19. Vì sao request qua Service hoạt động khác direct PodIP dù cùng backend?**  
Có thể do DNS, Service DNAT, policy hook order, endpoint readiness, proxy/NAT hoặc dataplane; cần test cả hai.

**20. Muốn chặn HTTP POST /admin, kiểm tra JWT issuer và xác thực mTLS client thì dùng gì?**  
Ứng dụng, API Gateway/Ingress/L7 proxy hoặc service mesh có hỗ trợ, không phải Kubernetes NetworkPolicy chuẩn.

## 21. Checklist và tài liệu tham khảo

| Cần xác minh | Trường/công cụ |
| --- | --- |
| Policy có đúng namespace? | `metadata.namespace` |
| Chọn đúng Pod? | `spec.podSelector`, Pod labels |
| Ingress/Egress isolation? | `spec.policyTypes` |
| Đúng peers/AND/OR? | `ingress[].from`, `egress[].to`, pod/namespace selectors |
| Đúng port/protocol? | `ports[].port/protocol/endPort`, Pod container port names |
| Đúng CIDR/except? | `ipBlock.cidr/except` và IP family |
| CNI có enforce? | Platform documentation, CNI capability và connectivity test |
| Có policy khác cộng dồn? | `kubectl get networkpolicies -A` theo quyền được phép |
| Truy cập Pod direct? | `PodIP:targetPort` |
| Truy cập qua Service? | `ServiceIP:port`, EndpointSlice và DNS |
| DNS có bị chặn? | `/etc/resolv.conf`, DNS Pods/NodeLocalDNSCache, UDP/TCP53 |
| hostNetwork/node ngoại lệ? | PodSpec, node/host policy plugin-specific |
| Encrypted in transit? | TLS/mTLS/IPsec/WireGuard configuration và kiểm chứng đúng chặng |
| Đúng server identity? | Certificate chain, hostname/SAN, trust roots |
| Đúng client identity? | mTLS identity, OAuth/OIDC/JWT validation |
| Đúng application authorization? | Object-level permission tests, audit logs |
| Kubernetes API access đúng? | RBAC Role/RoleBinding/ClusterRole review |
| Egress FQDN/L7 policies? | Vendor CRD/egress proxy/mesh, không phải NetworkPolicy chuẩn |
| Có cảnh báo policy drops? | CNI flow logs/counters, application SLO |
| Rollback sẵn sàng? | Manifest nguồn GitOps, owner, phạm vi Namespace |

Tài liệu Kubernetes và các nguồn chuẩn để kiểm chứng theo phiên bản cluster:

- [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — chuẩn NetworkPolicy, isolation, peers, default-deny, hành vi chưa được đặc tả.
- [Declare Network Policy](https://kubernetes.io/docs/tasks/administer-cluster/declare-network-policy/) — cách tạo policy và kiểm tra ứng dụng.
- [Services, Load Balancing, and Networking](https://kubernetes.io/docs/concepts/services-networking/) — Pod/Service IP, DNS và đường lưu lượng.
- [Service](https://kubernetes.io/docs/concepts/services-networking/service/) — ClusterIP, NodePort, LoadBalancer, targetPort.
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/) — CoreDNS/resolver và discovery.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — quyền truy cập Kubernetes API, khác NetworkPolicy.
- [Security](https://kubernetes.io/docs/concepts/security/) — defense-in-depth, Pod và node security.
- [Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — credential handling và dữ liệu nhạy cảm.
- [Gateway API](https://gateway-api.sigs.k8s.io/) — Gateway/HTTPRoute/TLS và boundary với backend security.
- [Container Network Interface Specification](https://github.com/containernetworking/cni/blob/main/SPEC.md) — interface plugin CNI; bản thân CNI spec không đồng nghĩa NetworkPolicy enforcement.

**Kết luận:** Kubernetes NetworkPolicy là công cụ **giới hạn kết nối L3/L4 giữa workload** hữu ích nhưng có ranh giới rõ: nó **không mã hóa nội dung**, **không xác thực server/client ở tầng ứng dụng**, **không kiểm JWT hay quyền từng resource**, **không thay RBAC/Secret security** và **không hứa cùng hành vi khi CNI/dataplane khác nhau**. Muốn bảo vệ Kubernetes thực sự, hãy kết hợp plugin có enforcement đã kiểm chứng, policies có phạm vi hẹp và owner rõ ràng, TLS/mTLS/workload identity, application authorization, kiểm soát API, DNS/egress guardrails và giám sát liên tục. Chỉ khi đánh giá riêng từng lớp và kiểm thử cả luồng được cho phép lẫn luồng phải bị chặn, cấu hình mới phản ánh đúng **trạng thái mong muốn và vận hành an toàn**.
