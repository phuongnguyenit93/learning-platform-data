# Kiểm tra chính sách cho phép, định tuyến và khám phá endpoint

Một ứng dụng `checkout` trong Kubernetes gọi `http://payments.payments.svc.cluster.local:8080/charge`. DNS phân giải đúng ClusterIP, `kubectl get pod` báo `Running`/`Ready`, và ứng dụng có thể mở TCP tới một số service khác. Tuy nhiên, request này trả **HTTP 403** ở một môi trường, **503 no healthy upstream** ở môi trường khác; đôi khi thử trực tiếp Pod IP lại thành công. Mở thêm Kubernetes NetworkPolicy hoặc khởi động lại toàn bộ proxy theo phỏng đoán có thể làm che triệu chứng mà không xử lý nguyên nhân: **service mesh** còn có chính sách ủy quyền theo workload identity, định tuyến theo hostname/header/subset và bảng endpoint động được control plane cấp tới data plane.

Bài thuộc chương **Service mesh** của module `NETWORK_TROUBLESHOOTING`. Phạm vi là **chẩn đoán** bằng chứng từ DNS, IP/Service, TCP, TLS/mTLS, định tuyến L7 và HTTP; không thay đổi cấu hình production trước khi xác định điểm lỗi. Các ví dụ cụ thể chủ yếu dùng **Istio và Envoy** vì chúng cung cấp những lệnh quan sát rõ ràng; **Linkerd, Consul và các mesh khác không nhất thiết có cùng tài nguyên, mã lỗi hoặc cách quan sát**. Với Istio ambient, sidecar và gateway, điểm thực thi chính sách cũng khác nhau — luôn ghi rõ **mesh mode, version, namespace, cluster và proxy thực**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **control plane** phân phối cấu hình với **data plane** xử lý packet/request, nêu đúng khác biệt sidecar, gateway và ambient.
- Phân loại ba nhóm nguyên nhân: **ủy quyền** (AuthorizationPolicy/RBAC, JWT/mTLS identity), **định tuyến** (VirtualService, Gateway/HTTPRoute, DestinationRule, subsets) và **khám phá endpoint** (Kubernetes Service/EndpointSlice, EDS/xDS, ServiceEntry).
- Giải thích vì sao **HTTP 403**, **404/no route**, **503/no healthy upstream**, **502/503 upstream connection failure**, **504 timeout**, **TLS handshake error** và **TCP timeout** chưa thể gộp chung thành “mạng lỗi”.
- Đọc **policies hiệu lực**, source/destination workload labels, SPIFFE principal, route match/weights, clusters/endpoints ở **đúng proxy**.
- Dùng các lệnh `kubectl`, `istioctl proxy-status`, `istioctl proxy-config`, `istioctl analyze` và log/metrics read-only để phân biệt **API object đã lưu** với **config proxy thực đã nhận**.
- Xác định cách **NetworkPolicy/Kubernetes DNS/Service/NAT**, mTLS, ingress/egress gateway và external dependency có thể tương tác với mesh mà không đồng nhất chúng.
- Thiết kế phép thử theo **cùng nguồn, URL, method, headers, authority/SNI, destination và thời gian**, có phép thử dương tính/âm tính và bằng chứng theo request ID.
- Viết nhận định nguyên nhân và đề xuất sửa **least privilege, scope hẹp, có phê duyệt, rollback**, tránh vô hiệu hóa bảo mật để “thử”.

## 2. Một request đi qua những lớp nào?

~~~mermaid
flowchart LR
  APP["Ứng dụng nguồn<br/>checkout"] --> OUT["Proxy/mesh outbound<br/>source workload"]
  OUT --> ROUTE["Route / cluster selection<br/>service hoặc subset"]
  ROUTE --> EP["Khám phá backend endpoints<br/>EDS, EndpointSlice"]
  EP --> IN["Proxy/mesh inbound<br/>destination workload"]
  IN --> PAY["Ứng dụng đích<br/>payments"]
  CP["Control plane<br/>policy, xDS, identity"] -. "phân phối config" .-> OUT
  CP -. "phân phối config" .-> IN
  K8S["Kubernetes API<br/>Service/EndpointSlice/Pods"] -. "dữ liệu khám phá" .-> CP
~~~

Sơ đồ trên là **mô hình logic**. Với **sidecar mesh**, nguồn và đích có thể có Envoy riêng trong cùng Pod. Với **Istio ambient**, traffic lớp 4 có thể qua **ztunnel** và xử lý L7 chỉ diễn ra tại **waypoint proxy khi workload/traffic được cấu hình dùng waypoint**; không được tìm `istio-proxy` sidecar trong mọi Pod rồi kết luận “mesh không chạy”. Một request qua **ingress gateway** hoặc **egress gateway** còn đi qua một hoặc nhiều proxy khác, với routes/policies riêng.

### 2.1. Ba câu hỏi độc lập, cần kiểm theo đúng thứ tự

| Nhóm kiểm tra | Câu hỏi | Dữ liệu quan sát điển hình |
| --- | --- | --- |
| **Cho phép / xác thực** | Workload identity có được chấp nhận? JWT/mTLS đúng không? | AuthorizationPolicy, PeerAuthentication, RequestAuthentication, proxy RBAC logs, SPIFFE principal |
| **Định tuyến** | Host/path/header/SNI match route nào, chọn subset/cluster nào? | VirtualService/HTTPRoute, DestinationRule, proxy RDS/CDS, route name/cluster |
| **Khám phá endpoint** | Cluster đích có backend IP:port healthy nào không? | Service/EndpointSlice, proxy EDS, health/outlier stats, cluster membership |

Ba nhóm có thể **cùng đúng hoặc cùng sai**. Một proxy có route khớp nhưng không có backend sẽ trả lỗi upstream; một backend healthy có thể vẫn bị authz deny; một 403 có thể do **ứng dụng** chứ không phải mesh.

## 3. Vì sao Service mesh không thay thế Kubernetes NetworkPolicy?

Kubernetes NetworkPolicy chuẩn thường thực thi **allow ở lớp mạng** theo Pod/namespace selectors, ingress/egress, port/protocol, tùy CNI. Mesh thường xử lý **workload identity, mTLS, L7 routing, retry, timeout, authorization và telemetry**. Cùng flow có thể phải đi qua **cả hai**.

| Tầng | Ví dụ | Kết quả cần diễn giải đúng |
| --- | --- | --- |
| **DNS** | `payments.payments.svc.cluster.local` | Name resolve thành VIP/endpoint; không chứng minh TCP tốt |
| **Kubernetes NetworkPolicy** | Checkout Egress + Payments Ingress | Packet có thể bị drop trước/ngoài proxy; không phải HTTP 403 do NP |
| **Kubernetes Service / dataplane** | ClusterIP `10.96.20.40` → Pod IP `10.244.2.30` | Service translation/EndpointSlices có thể lỗi |
| **Mesh proxy / identity** | mTLS SPIFFE ID, JWT, RBAC | Proxy có thể trả 403 hoặc từ chối TLS |
| **Mesh route** | VirtualService route sang `subset: v2` | Host/header/weights có thể chọn đích khác |
| **Mesh discovery** | EDS của cluster v2 rỗng | Proxy có thể trả 503, dù một Pod khác Ready |
| **Ứng dụng** | Payments trả 401/403/500 | HTTP status có thể không do proxy |

**Bẫy đặc biệt:** Một Pod test không được sidecar-injected hoặc không ở mesh/waypoint path có thể bỏ qua L7 policies. Khi nó gọi Pod IP trực tiếp mà thành công, điều đó **không tự chứng minh** policy/route của flow qua proxy đang tốt. Ngược lại, **cố tình bypass proxy** có thể phá kiểm soát bảo mật; chỉ thực hiện phép thử cách ly trong lab hoặc theo chính sách đã được phê duyệt.

## 4. Control plane và data plane: API object ≠ proxy config

Trong Istio, Kubernetes API có thể lưu `VirtualService`, `DestinationRule`, `AuthorizationPolicy`, `ServiceEntry`, `PeerAuthentication`, nhưng các proxy nhận **cấu hình đã biên dịch/phân phối qua xDS**. Cấu hình có thể:

- Được chấp nhận trong API nhưng **không áp dụng** vì selector, namespace, workload labels, `targetRefs` hoặc gateway/waypoint scope không khớp.
- Có lỗi phân tích hoặc policy conflicts, làm proxy không nhận route/cluster mong đợi.
- Đang **chưa đồng bộ** sau rollout/control-plane problem; bản config trong proxy khác manifest Git.
- Được biên dịch thành nhiều listeners/routes/clusters theo protocol, authority, port và namespace; đọc object nguồn không đủ để biết chính xác proxy nào đang xử lý flow.
- Chỉ áp cho **một số proxy**, ví dụ một ingress gateway hoặc waypoint, không áp toàn bộ meshed workloads.

### 4.1. Bốn nhóm xDS thường dùng khi debug Envoy

| Tên | Chức năng | Triệu chứng nếu cấu hình sai/thiếu |
| --- | --- | --- |
| **LDS — Listener Discovery Service** | Listener/filter chains cổng/transport | Không có listener phù hợp, protocol mismatch |
| **RDS — Route Discovery Service** | Route dựa trên host/path/header và route action | Không match route, chọn cluster khác |
| **CDS — Cluster Discovery Service** | Định nghĩa upstream cluster, load balancing/TLS | Route tới cluster không tồn tại, TLS policy/scope sai |
| **EDS — Endpoint Discovery Service** | Tập upstream endpoints và trạng thái | Cluster thiếu endpoints/healthy backend, 503 |

Một Envoy cũng có static/bootstrap config, SDS credentials/secrets và các cơ chế tùy mesh. **Không lấy trạng thái “xDS SYNCED” làm chứng minh request được phép hay backend khỏe**: nó nói về tình trạng đồng bộ mà công cụ/phiên bản báo cáo, không thay phép thử flow thật.

### 4.2. Sơ đồ bằng chứng từ spec đến request

~~~mermaid
flowchart TB
  SPEC["Kubernetes API<br/>VirtualService / Policy / Service"] --> PILOT["Mesh control plane<br/>xDS compile/distribution"]
  PILOT --> DATA["Proxy nhận LDS/RDS/CDS/EDS<br/>theo workload"]
  DATA --> REQ["Request thực<br/>identity, authority, path, endpoint"]
  REQ --> OBS["Access log/metrics/traces<br/>status, flags, request ID"]
  SPEC -. "không đảm bảo tương đương ngay" .-> DATA
~~~

Một điều tra đáng tin phải liên kết **object đã lưu**, **proxy effective config**, **response thực**, và nếu cần **CNI/TCP captures**.

## 5. Các chế độ triển khai cần nhận biết trước tiên

| Kiểu mesh | Traffic xử lý ở đâu? | Công cụ quan sát cần ưu tiên |
| --- | --- | --- |
| **Istio sidecar** | Envoy `istio-proxy` bên cạnh app trong Pod, outbound/inbound interception tùy thiết kế | `kubectl get pod -o yaml`, `istioctl proxy-config` cho Pod/proxy |
| **Istio ingress/egress gateway** | Envoy ở workload gateway; route/policy theo gateway context | Đúng gateway workload và proxy config, Gateway/VirtualService/HTTPRoute |
| **Istio ambient** | ztunnel cho L4/mTLS, waypoint cho L7 nếu cấu hình/đường đi phù hợp | Pod/namespace enrollment, ztunnel/waypoint scope, logs/telemetry của đúng hop |
| **Linkerd proxy sidecar** | Proxy Linkerd cạnh app Pod, control-plane/service discovery riêng | CLI/metrics/identity/routing của Linkerd, không dùng Istio CRDs như tương đương |
| **Không tham gia mesh** | Đường app/kube network bình thường hoặc proxy riêng | CNI/Service/IP route/app logs; không gán mọi lỗi cho mesh |

**Không suy “không có sidecar = không chịu mesh”** nếu cluster dùng ambient. Ngược lại, **không suy “có proxy container = mọi request đều đi qua proxy”**: có thể có bypass/excluded ports, network mode, proxy env, localhost hop, hostNetwork hoặc workload chưa được enrollment đúng.

### 5.1. Read-only inventory đúng cluster

~~~bash
# Chạy trên cluster được ủy quyền; các lệnh đều đọc cấu hình.
kubectl config current-context
kubectl get namespaces --show-labels
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Đọc containers, annotations, serviceAccount và labels của Pod cụ thể.
kubectl get pod checkout-api-123 -n checkout -o yaml
kubectl get pod payments-api-456 -n payments -o yaml

# Chỉ xem thành phần mesh trong namespace chính xác sau khi nhận diện.
kubectl get pods -n istio-system -o wide
~~~

Các tên Pod là **giả định**, phải thay bằng tên từ `kubectl get pods`. `istio-system` là namespace thường gặp nhưng **không bắt buộc**; ambient ztunnel/waypoint cũng có thể nằm ở vị trí khác. Đừng tự suy mesh mode chỉ từ một label như `istio-injection=enabled` mà không xác minh Pod thực được inject/enrolled thế nào.

## 6. Lập hồ sơ flow trước khi phân tích mesh

Một request cần tối thiểu các thuộc tính:

~~~text
Cluster/context: production-eu (ví dụ)
Thời gian: 2026-12-08T10:00:00Z, offset nguồn log đã biết
Source: namespace=checkout, Pod=checkout-api-123, serviceAccount=checkout-sa
Destination: payments.payments.svc.cluster.local
Protocol: HTTP/1.1 over TCP, port 8080
HTTP: POST /charge, authority=payments.payments.svc.cluster.local:8080
Request ID: req-7b3c (giả định)
Source Pod IP: 10.244.1.20
Destination Service VIP: 10.96.20.40
Candidate backend Pod IP: 10.244.2.30:8080
Mesh mode: Istio sidecar ở hai Pod (đã xác nhận)
Source TLS policy/identity: mTLS mesh theo cấu hình hiện hành
Expected: HTTP 200/201 nghiệp vụ, p95 latency trong SLO
Observed: 403 hoặc 503 theo request và mốc thời gian
~~~

Ghi **method, authority/Host, path, headers liên quan và SNI** vì mesh routes/policies có thể dựa vào chúng. Tránh ghi **Authorization bearer token, cookie, PII, mTLS private key hoặc full request body** vào ticket chung. Dùng request ID thay dữ liệu cá nhân khi ghép log.

### 6.1. Phân biệt các đường test

- `curl` từ **laptop** tới gateway không phải cùng identity với `checkout` Pod.
- `kubectl exec` vào **chính Pod nguồn** có thể đi qua sidecar, nhưng các biến proxy/port exclusions và user/process context cần kiểm.
- Curl từ **sidecar container** không giống request từ app container nếu bootstrap/localhost/destination/context khác.
- HTTP call từ ingress gateway tới payments là **chặng gateway → backend**, khác chặng end user → ingress gateway.
- Request direct Pod IP có thể không match route HTTP authority hoặc cách resolve Service như request theo FQDN.

## 7. Kiểm tra chính sách cho phép: thứ tự đánh giá

Với **Istio AuthorizationPolicy** (không phải Kubernetes NetworkPolicy), một workload có thể có các chính sách theo namespace/workload/gateway/waypoint scope tùy mesh mode và version. Các action tiêu biểu gồm **CUSTOM, DENY, ALLOW, AUDIT**. Khi các action cùng áp dụng, thứ tự kiểm tra của Istio theo mô hình thường dùng là:

1. **CUSTOM**: ủy quyền ngoài thông qua extension provider nếu cấu hình; từ chối tại đây thì request không tiếp tục.
2. **DENY**: nếu có rule DENY khớp, request bị từ chối.
3. **ALLOW**: nếu **có ALLOW policies áp dụng**, request phải khớp ít nhất một allow rule; nếu không có ALLOW policy áp dụng, bước này thường mặc định cho phép.
4. **AUDIT**: ghi nhận/audit theo cấu hình, không tự biến thành deny.

**Đây là ngữ nghĩa đặc thù Istio, không được sao chép như quy tắc của Linkerd hay Kubernetes NetworkPolicy.** Đừng suy thứ tự dựa vào YAML filename/thời gian tạo. Một ALLOW policy **không thể override một DENY khớp**, khác với tính additive allow của Kubernetes NetworkPolicy chuẩn.

### 7.1. Mô hình quyết định

~~~mermaid
flowchart TD
  REQ["Request tới proxy/workload"] --> CUST{"CUSTOM policy áp dụng<br/>và provider cho phép?"}
  CUST -->|"Không / explicit deny"| BLOCK["Từ chối bởi mesh authz"]
  CUST -->|"Có / không áp dụng"| DENY{"Có DENY rule match?"}
  DENY -->|"Có"| BLOCK
  DENY -->|"Không"| ALLOW{"Có ALLOW policies áp dụng?"}
  ALLOW -->|"Không"| PASS["Qua lớp AuthorizationPolicy"]
  ALLOW -->|"Có"| MATCH{"Có ít nhất một ALLOW rule match?"}
  MATCH -->|"Có"| PASS
  MATCH -->|"Không"| BLOCK
  PASS --> AUDIT["AUDIT/log và tiếp tục routing/upstream"]
~~~

Lược đồ không bao gồm mọi chi tiết authorization provider, targetRefs, gateway route authorization hoặc các chính sách mạng ngoài mesh; nó chỉ giúp xác định vì sao một policy ALLOW nhìn có vẻ đúng nhưng request vẫn bị chặn.

## 8. Đọc một Istio AuthorizationPolicy có điều kiện

~~~yaml
# Minh họa API Istio; không tự triển khai trên production.
apiVersion: security.istio.io/v1
kind: AuthorizationPolicy
metadata:
  name: payments-allow-checkout
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules:
    - from:
        - source:
            principals:
              - cluster.local/ns/checkout/sa/checkout-sa
      to:
        - operation:
            methods: ["POST"]
            paths: ["/charge"]
            ports: ["8080"]
~~~

**Ý nghĩa trong ngữ cảnh giả định:** chọn workloads `app=payments` ở namespace `payments` và cho POST đến `/charge` trên port 8080 từ workload có **mTLS principal** `cluster.local/ns/checkout/sa/checkout-sa`. Principal chỉ hiện hợp lệ nếu **mTLS mesh identity** được truyền/đánh giá theo cơ chế phù hợp; trust domain có thể **khác `cluster.local`** trong cluster thật. Một client có network access nhưng **không có đúng principal** sẽ không match rule này khi ALLOW isolation đang áp dụng.

**Không diễn giải quá rộng:**

- Rule `methods` và `paths` là **HTTP attributes**; với traffic thuần TCP/TLS passthrough nơi proxy không parse HTTP, chúng có thể không hiện diện. Policy chỉ có điều kiện HTTP có thể không hoạt động như bạn kỳ vọng trên một TCP port.
- `ports` dùng **destination port proxy thấy**; trong Service mesh, port trước/sau Service translation hoặc sidecar listener có thể khác theo dataplane.
- HTTP path matching có behavior tùy phiên bản/normalization; test chính xác `/charge`, prefix, slash/case và encoded path.
- Policy chỉ chọn backend có `app=payments`. Nếu rollout đổi label thành `app.kubernetes.io/name=payments`, policy có thể không chọn workload mới.
- `source.principals` khác `requestPrincipals`: một cái là workload identity từ mTLS, cái kia thường là identity từ JWT đã xác minh.

### 8.1. Nên đọc toàn bộ policies áp dụng

~~~bash
# Tên resource phụ thuộc CRD/version; lệnh đọc tại cluster có Istio.
kubectl get authorizationpolicies.security.istio.io -A
kubectl get authorizationpolicy -n payments -o yaml
kubectl get authorizationpolicy -n istio-system -o yaml

# Nếu có RequestAuthentication/PeerAuthentication:
kubectl get requestauthentication -A
kubectl get peerauthentication -A
~~~

Không có tài nguyên ở namespace ứng dụng **chưa chứng minh không có policy áp dụng**: namespace root/global, targetRef tới Service/Gateway/waypoint, mesh extensions hoặc cấu hình control plane có thể tác động. Với Istio ambient, phạm vi áp authorization ở **ztunnel (L4)** hay **waypoint (L7)** và khả năng dùng selector/targetRefs phụ thuộc phiên bản; **phải xác minh enforcement point và effective policy**.

### 8.2. Một rule với conditions rỗng có thể rất rộng

~~~yaml
# Ví dụ nguy hiểm nếu dùng ngoài lab:
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules:
    - {}
~~~

Trong một ALLOW policy, một rule rỗng có thể cho phép **mọi request match workload scope** theo ngữ nghĩa authorization. Ngược lại:

~~~yaml
# Ví dụ minh họa default deny cho workload scope, không triển khai tự động:
spec:
  selector:
    matchLabels:
      app: payments
  action: ALLOW
  rules: []
~~~

Một ALLOW policy có **không rule** có thể biến thành **deny-all đối với workload được chọn** trong phạm vi Istio áp dụng, vì tồn tại ALLOW policy nhưng không request nào match allow. Tuy nhiên, version/mode/target selection có thể ảnh hưởng, nên phải đọc policy effective và proxy verdict, **không dựa vào tên policy “allow-all”/“deny-all”**.

## 9. mTLS và JWT: hai nguồn danh tính khác nhau

### 9.1. PeerAuthentication kiểm soát kết nối TLS giữa workloads

Trong Istio, `PeerAuthentication` định nghĩa chế độ **mTLS inbound** trong phạm vi áp dụng, ví dụ `STRICT`, `PERMISSIVE` và `DISABLE` theo tính năng/version/mode. Một policy kiểu:

~~~yaml
# Ví dụ Istio sidecar mode, cần kiểm version/mesh mode trước khi dùng.
apiVersion: security.istio.io/v1
kind: PeerAuthentication
metadata:
  name: payments-strict
  namespace: payments
spec:
  selector:
    matchLabels:
      app: payments
  mtls:
    mode: STRICT
~~~

`STRICT` thường yêu cầu kết nối inbound theo mTLS phù hợp. Nếu client nguồn **không tham gia mesh hoặc không phát mTLS**, kết nối có thể thất bại ngay ở **TLS/transport handshake**, không nhất thiết trả HTTP 403. `PERMISSIVE` thường cho cả plaintext và mTLS trong sidecar mode khi tính năng hỗ trợ; **không nên nới xuống PERMISSIVE** chỉ để test mà chưa xác minh posture bảo mật.

Với **ambient**, chính sách mTLS và cách cấu hình/giới hạn của PeerAuthentication có khác biệt; không sao chép một ví dụ sidecar và mặc định nó hỗ trợ mọi mode như nhau. Đọc **security posture của mesh mode đang dùng**.

### 9.2. DestinationRule và TLS mode phía client

`DestinationRule` có thể chỉ định `trafficPolicy.tls.mode` hoặc chính sách theo subset/port, chẳng hạn `ISTIO_MUTUAL` trong sidecar mesh. Nếu phía server yêu cầu mTLS nhưng client proxy gửi plaintext hoặc trust domain/SNI/certificate sai, request có thể lỗi **upstream TLS connection**. Ngược lại, nếu mTLS auto-detection đã làm đúng, một DestinationRule tùy tiện ép TLS mode không tương thích có thể gây lỗi.

**Không dùng “TLS handshake failed” để kết luận AuthorizationPolicy DENY.** Cần phân biệt **không thiết lập được secure channel** với **đã vào HTTP proxy rồi bị RBAC/authorization từ chối**.

### 9.3. RequestAuthentication/JWT và AuthorizationPolicy

`RequestAuthentication` có thể cấu hình xác minh JWT (issuer, JWKS, audiences tùy setup). **Chỉ có RequestAuthentication không đồng nghĩa tất cả request đều bắt buộc có JWT**: trong các cấu hình thường gặp, nó xác minh token nếu token có mặt; để **yêu cầu** JWT, thường kết hợp AuthorizationPolicy match `requestPrincipals` hoặc claims chính xác.

| Danh tính | Nguồn | Bẫy |
| --- | --- | --- |
| `source.principal` / `principals` | Workload principal từ mTLS | Không phải username end-user hay email |
| `requestPrincipal` / `requestPrincipals` | JWT issuer/subject sau xác minh | Thiếu JWT, issuer/JWKS/clock sai, gateway xử lý token khác |
| `source.namespace` | Namespace của source workload theo mesh identity | Có thể khác namespace người dùng tương tác |
| `source.ip` / remote IP | Địa chỉ client ở điểm proxy quan sát | Có thể thay do SNAT/ingress/egress gateway |
| `operation.host/path/method/port` | HTTP request metadata/L4 port | Không luôn có ở TCP passthrough hoặc HTTP route bị rewrite |

Một request qua ingress gateway có thể được policy backend nhìn như **gateway service account principal**, chứ không phải principal của end user; nếu hệ thống dựa JWT, phải kiểm token propagation và trust boundaries, không giả vờ proxy header là nguồn identity bất khả giả mạo.

## 10. Định tuyến HTTP trong mesh: hostname, path, headers, subset

Một request đã qua network reachability và authorization **vẫn có thể được định tuyến sai**. Với Istio, `VirtualService` có thể match **hosts, gateways, URL URI/path, method, headers, query parameters, scheme** theo cấu hình và chọn destinations theo weight/subset. `DestinationRule` thường định nghĩa **subsets** bằng workload labels và traffic policy như TLS/load balancing/outlier detection.

~~~mermaid
flowchart LR
  HTTP["Request<br/>Host=payments.payments.svc.cluster.local<br/>path=/charge, header x-canary=true"] --> MATCH{"Route match?"}
  MATCH -->|"Canary rule"| V2["Cluster payments subset=v2"]
  MATCH -->|"Default rule"| V1["Cluster payments subset=v1"]
  MATCH -->|"Không có route"| NR["No route / lỗi theo proxy protocol"]
  V2 --> EP2["Endpoints Pod label version=v2"]
  V1 --> EP1["Endpoints Pod label version=v1"]
~~~

**Nguồn thường bị bỏ sót:** Một route `match.headers` yêu cầu header cụ thể; lệnh `curl` không gửi header đó sẽ tới v1, còn ứng dụng thật tới v2. Nếu v2 không có healthy endpoints, chỉ nhóm request có canary header gặp 503. Thử nghiệm phải giữ nguyên **Host/authority, method, URI, headers, SNI và source identity**.

### 10.1. VirtualService định tuyến có điều kiện

~~~yaml
# Ví dụ Istio VirtualService, chỉ minh họa cấu trúc.
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: payments-routing
  namespace: payments
spec:
  hosts:
    - payments.payments.svc.cluster.local
  http:
    - match:
        - headers:
            x-canary:
              exact: "true"
      route:
        - destination:
            host: payments.payments.svc.cluster.local
            subset: v2
            port:
              number: 8080
    - route:
        - destination:
            host: payments.payments.svc.cluster.local
            subset: v1
            port:
              number: 8080
~~~

**Điểm đọc:**

- **Host** phải match request authority hoặc host configuration có hiệu lực trong proxy context; với ingress gateway, `hosts` và `gateways`/listener binding có thể khác internal mesh.
- **Order** của HTTP route rules thường quan trọng: rule `x-canary=true` được kiểm trước rule mặc định không match. Đặt một catch-all trước conditional route có thể làm conditional route không được chọn.
- `subset: v2` phải được định nghĩa trong **DestinationRule đúng host** và có Pods match labels của subset đó; `subset` không tự tạo Pod.
- Destination `port.number` là service destination port theo cấu hình Istio; cần đối chiếu Kubernetes Service `port`/`targetPort` và proxy cluster thật, không suy từ backend containerPort.
- Route action có thể còn `retries`, `timeout`, `fault`, `mirror`, `rewrite`, `redirect` và headers; chúng có thể làm tăng latency hoặc trả status khác flow đơn giản.

### 10.2. DestinationRule định nghĩa subsets

~~~yaml
# Ví dụ Istio DestinationRule, không áp dụng vào production.
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: payments-destinations
  namespace: payments
spec:
  host: payments.payments.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
~~~

Nếu workload Pod labels là `app=payments, release=canary` thay vì `version=v2`, subset v2 có thể **không có endpoint** dù Service endpoints chứa nhiều Pods đang Ready. Khi đó **route match đúng** nhưng **upstream cluster của subset rỗng**. Cần kiểm cả labels của endpoint Pod, không chỉ selector của Deployment hoặc số replicas.

### 10.3. Weighted routing cần kiểm actual traffic, không một request

Ví dụ quy tắc route `v1 weight=90`, `v2 weight=10` chỉ biểu thị **phân phối theo cấu hình**. Do kết nối pooling, load balancing, sampling, retries, session affinity, endpoint count và quy mô mẫu, **10 request không nhất thiết có đúng một request tới v2**. Muốn kết luận canary route có hiệu lực, thu đủ mẫu, request ID, upstream cluster/endpoint và cửa sổ quan sát; đừng dùng một 503 lẻ để khẳng định weight sai.

## 11. Istio DestinationRule: ngoài subset còn có kết nối upstream

`DestinationRule.spec.trafficPolicy` có thể định nghĩa:

| Nhóm cấu hình | Chức năng | Triệu chứng khi sai |
| --- | --- | --- |
| **loadBalancer** | Lựa chọn endpoint trong cluster | Traffic lệch backend, một endpoint lỗi bị chọn nhiều |
| **connectionPool** | Giới hạn TCP/HTTP connection/requests | Pending/rejected/overflow hoặc tăng latency dưới tải |
| **outlierDetection** | Eject endpoint theo lỗi | Cluster còn Pod Ready nhưng proxy xem endpoint unhealthy/ejected |
| **tls** | TLS/mTLS từ proxy tới upstream | Handshake fail, certificate/SNI mismatch, UF/503 |
| **portLevelSettings** | Policy khác theo destination port | Một port tốt, port khác lỗi |
| **subsets** | Lọc backend Pods theo labels | Subset rỗng dù Service có endpoints |

**Không tự kết luận “cluster có endpoints nhưng Envoy báo no healthy upstream là bug”**: endpoint có thể đã bị outlier ejection, health status/priority khác, cluster circuit breaker có thể hạn chế request, hoặc xDS chưa đồng bộ. Đọc **endpoint health/cluster stats thực**.

### 11.1. Tách ba trường hợp hay bị nhầm

~~~text
Trường hợp A:
  RDS không chọn được route cho Host/path
  → Không có route/route mismatch (NR hoặc status tùy context)

Trường hợp B:
  Route chọn cluster payments|v2
  CDS có cluster, nhưng EDS không có endpoint / không healthy
  → No healthy upstream (thường 503/UH)

Trường hợp C:
  Route chọn cluster, có healthy endpoint, nhưng TCP/mTLS tới endpoint fail
  → Upstream connect failure (thường 503/UF hoặc chi tiết tương ứng)
~~~

Các mã/response flags là **quy ước thường gặp của Envoy**, phụ thuộc proxy version, protocol, cấu hình error mapping, gateway và application; **phải xác minh `response_code_details`, `response_flags` và access logs cụ thể**.

## 12. Gateway API, ingress/egress gateway và phạm vi route

Nhiều mesh hiện đại có thể dùng **Kubernetes Gateway API** thay hoặc cùng Istio VirtualService. Ví dụ:

- `Gateway` định nghĩa listener/hostname/port và cách nhận kết nối.
- `HTTPRoute` gắn với Gateway qua `parentRefs`, match hostname/path/header và chọn `backendRefs`.
- `ReferenceGrant` có thể cần khi route tham chiếu backend khác namespace theo quy tắc Gateway API.
- **Status conditions** (ví dụ `Accepted`, `ResolvedRefs`, `Programmed` ở resource phù hợp) giúp phân biệt manifest đã tạo và route đã được controller chấp nhận/lập trình.

**Không trộn nghĩa:** Istio `networking.istio.io/Gateway` và Kubernetes Gateway API `gateway.networking.k8s.io/Gateway` là **hai loại tài nguyên khác nhau**, dù cùng tên “Gateway”. Đọc đúng `apiVersion/kind`.

### 12.1. Lệnh read-only xem Gateway API

~~~bash
# Chỉ chạy nếu cluster có cài Gateway API CRDs và người dùng có quyền.
kubectl get gatewayclasses.gateway.networking.k8s.io
kubectl get gateways.gateway.networking.k8s.io -A
kubectl get httproutes.gateway.networking.k8s.io -A
kubectl get referencegrants.gateway.networking.k8s.io -A

# Xem exact route và status, không chỉ kubectl get cột AGE.
kubectl get httproute payments -n payments -o yaml
~~~

Nếu API không có các resource này, **không có nghĩa Kubernetes network broken**; cluster có thể dùng VirtualService, Ingress hoặc controller khác. Cần đọc owners/observed controller configuration trước khi quy cho Gateway API.

### 12.2. Gateway route khác internal mesh route

Một external client → ingress gateway có thể được xác thực ở gateway, rồi proxy gateway → backend dùng **gateway workload identity**. Internal Pod checkout → payments có thể dùng một proxy/route/policy path khác hoàn toàn. Nếu browser gọi public hostname thành công nhưng internal service FQDN lỗi, cần **tách hai flows** và so gateway vs sidecar route, không dùng external 200 chứng minh internal mesh đúng.

### 12.3. Egress gateway và ServiceEntry

Với outbound từ workload tới external API:

- Mesh có thể route qua **egress gateway** bắt buộc, hoặc direct tùy config.
- `ServiceEntry` giúp Istio biết external service, host, ports, resolution/endpoints theo cách mesh hỗ trợ.
- Lỗi có thể do **REGISTRY_ONLY/outbound traffic policy**, không có ServiceEntry/route, DNS của gateway, external firewall, egress TLS origination hoặc SNI mismatch.
- Một TCP success từ node tới public IP **không chứng minh** outbound request đi qua mesh egress gateway và được policy cho phép.

Trong nhiều tổ chức egress gateway là **ranh giới bảo mật**; không thử “bỏ qua gateway” để xác nhận bằng cách cho Pod direct public Internet nếu chưa được cấp phép.

## 13. Service discovery: từ Kubernetes Service đến Envoy EDS

Một request tới `payments.payments.svc.cluster.local` không có nghĩa proxy tự khám phá Pod bằng DNS y như ứng dụng chưa mesh. Với Istio sidecar, control plane có thể lấy **Services, Pods, EndpointSlices** để tạo thông tin upstream clusters/endpoints theo xDS; proxy kết nối đến endpoint được phân phối theo cấu hình.

~~~mermaid
flowchart TB
  SVC["Kubernetes Service<br/>VIP, port, selector"] --> EPS["EndpointSlice controller<br/>Pod IPs/ports + conditions"]
  POD["Pods labels/Ready/node<br/>v1, v2"] --> EPS
  EPS --> CP["Mesh control plane<br/>service registry + xDS"]
  CP --> CDS["Proxy CDS<br/>cluster payments subset=v2"]
  CP --> EDS["Proxy EDS<br/>endpoints v2 healthy/unhealthy"]
  CDS --> MATCH["Proxy upstream lookup"]
  EDS --> MATCH
  MATCH --> DEST["Destination Pod"]
~~~

### 13.1. Ba tầng cần so riêng

| Tầng | Trạng thái cần xem | Vì sao khác nhau? |
| --- | --- | --- |
| **Kubernetes Service** | `spec.selector`, port/targetPort, IP families | Service có thể tồn tại nhưng không có backend |
| **EndpointSlices** | Endpoint addresses, port, conditions ready/serving/terminating | Endpoint được controller chọn; rollout/termination có thể làm danh sách biến động |
| **Mesh proxy EDS** | Cluster cụ thể, endpoints, locality/priority/health/ejection | Control plane lọc theo subset/visibility và Envoy health; có thể khác danh sách gốc |

**Trạng thái Ready của Pod không bảo đảm EDS subset có endpoint.** Ví dụ 4 Pods `app=payments` đều Ready nhưng tất cả có `version=v1`; route chọn `subset=v2`, bảng EDS v2 có thể rỗng.

### 13.2. Những thay đổi gây endpoint biến động

- **Rolling update:** Pod cũ terminating, Pod mới chưa Ready, Service selector hoặc subset version thay.
- **Readiness failure:** EndpointSlice có ready=false hoặc endpoint bị loại khỏi service endpoints; Node/CNI vẫn có thể reach Pod IP nhưng proxy không chọn.
- **Workload labels thay**: DestinationRule subset không còn khớp Pods mới.
- **Multicluster mesh:** endpoint đến từ cluster khác, bị cắt vì network, locality, trust domain hoặc xDS sync.
- **Outlier detection:** Envoy loại tạm backend sau lỗi dù Kubernetes Pod Ready.
- **ServiceEntry endpoints tĩnh hoặc DNS resolution:** endpoint có thể không đến từ EndpointSlice Kubernetes.
- **Headless Service:** DNS/endpoint behavior khác ClusterIP; app và proxy có thể khám phá endpoints khác nhau.
- **Access restrictions/Sidecar resource scoping:** proxy không thấy service/cluster mong muốn dù API tồn tại, tùy Istio config.

### 13.3. Endpoint không có và endpoint không healthy khác nhau

~~~text
Kubernetes endpoints tồn tại:
  pay-v1 10.244.2.30:8080 Ready
  pay-v1 10.244.2.31:8080 Ready

Proxy route:
  payments subset=v2
DestinationRule:
  v2 => label version=v2

Envoy cluster:
  outbound|8080|v2|payments.payments.svc.cluster.local
EDS:
  (no endpoints for v2)

Result:
  Có Kubernetes backend, nhưng KHÔNG có endpoint phù hợp route subset=v2.
~~~

Đặt giả thuyết “kube-dns lỗi” trong ví dụ này là sai lớp nếu DNS đã resolve Service và proxy đang match route. Cần kiểm **route, DestinationRule subset và Pod labels/EDS**.

## 14. Đọc Kubernetes Services, Pod labels và EndpointSlices

~~~bash
# Lệnh read-only; thay namespace/service thực của sự cố.
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml
kubectl get pods -n payments --show-labels -o wide
kubectl get deploy -n payments -o wide

# Một namespace nguồn có thể có sidecar ở phiên bản/config khác:
kubectl get pods -n checkout -o wide --show-labels
~~~

Khi đọc, ghi:

1. `Service.spec.selector` match bao nhiêu Pod và hiện có Pod IP nào?
2. `spec.ports[].port` và `targetPort` chính xác? Có tên port như `http`/`grpc`/`tcp` ảnh hưởng nhận diện protocol của mesh?
3. EndpointSlice `ports` và `conditions` của từng endpoint?
4. Pods endpoint có labels `version=v1/v2` theo DestinationRule không?
5. Các endpoints nằm node/zone/cluster nào? Một node bị CNI/tunnel loss có thể làm lỗi theo một nhóm requests.
6. Proxy thực **có endpoints cùng IP:port** không hay EDS đã lọc/eject?

**Chỉ dùng `kubectl get endpoints` cũ không đủ trong mọi cluster**; EndpointSlice là nguồn cần kiểm trong Kubernetes hiện đại. Một Service có thể có selector khác hoặc custom-managed endpoints; đừng tự giả định tất cả EndpointSlices do Pod selector tạo.

## 15. Istio proxy-status và proxy-config: đọc dataplane thực

Ở **Istio sidecar/gateway** khi có `istioctl` phù hợp version, các lệnh quan sát thường dùng:

~~~bash
# Tình trạng xDS/connection của các proxies được công cụ nhìn thấy.
istioctl proxy-status

# Xem listeners/routes/clusters/endpoints của đúng proxy instance.
# Ví dụ Pod checkout-api-123 trong namespace checkout:
istioctl proxy-config listeners checkout-api-123.checkout
istioctl proxy-config routes checkout-api-123.checkout
istioctl proxy-config clusters checkout-api-123.checkout
istioctl proxy-config endpoints checkout-api-123.checkout
~~~

**Cú pháp hỗ trợ/định dạng output khác theo `istioctl` version và môi trường.** Tham chiếu dạng `pod.namespace` là ví dụ trong Istio CLI; xác nhận bằng `istioctl proxy-config --help` trên bộ công cụ tương ứng trước khi dùng flags/filters. Các lệnh `proxy-config` đọc config proxy qua API/agent theo quyền hiện có; chúng có thể truy cập admin/config data nhạy cảm, nên giới hạn output và RBAC.

### 15.1. Đọc theo request chứ không phải dump mọi cluster

Quy trình:

1. Xác định **proxy thật đang xử lý request**: source sidecar, ingress/egress gateway, destination sidecar hoặc waypoint.
2. Xác định **listener port/protocol/authority** nơi request đi vào.
3. Xem **route** match `Host`, path, headers, method và gateway context.
4. Ghi **upstream cluster name** mà route chọn — bao gồm service host, port và subset.
5. Xem **cluster** có tồn tại, TLS/connection pool/outlier settings nào?
6. Xem **endpoints** của đúng cluster (IP:port, health, locality, priority), so Kubernetes EndpointSlice.
7. Đối chiếu **proxy-status/xDS sync** và thời điểm rollout; log request ID/response flags chứng minh cluster thật đã được chọn.

### 15.2. Envoy cluster naming không phải API hợp đồng bất biến

Trong nhiều bản Istio sidecar, cluster có tên dạng `outbound|8080|v2|payments.payments.svc.cluster.local`. **Không mã hóa cứng** parser dựa trên tên này trong quy trình chẩn đoán; Envoy/Istio version, outbound protocol, gateway, ambient waypoint và xDS model có thể thay format. Điều quan trọng là **route tham chiếu cluster nào và cluster đó có endpoint nào**, không chỉ pattern string.

### 15.3. `proxy-status` SYNCED chưa chắc request sẽ chạy

| Quan sát | Ý nghĩa đúng | Chưa thể suy |
| --- | --- | --- |
| `proxy-status` báo SYNCED | Proxy đang đồng bộ với config mà tool biết tại thời điểm đọc | App được policy allow, route match, backend healthy |
| Proxy thiếu RDS route kỳ vọng | Có khả năng route scope/host/gateway/xDS issue | Service DNS hỏng |
| Route đúng, EDS empty | Cluster/subset/discovery vấn đề đáng nghi | Toàn bộ Pod cluster không Ready |
| EDS có endpoints Healthy | Proxy biết backend phù hợp | Backend app chắc chắn xử lý được HTTP |
| Proxy disconnected/stale | Cần kiểm control plane reachability và rollout/config | Mọi request hiện tại đều fail (cấu hình cũ có thể còn hoạt động) |

### 15.4. istioctl analyze: công cụ bổ trợ, không tự sửa config

~~~bash
# Nếu có istioctl đúng phiên bản và được cấp quyền đọc:
istioctl analyze -n payments

# Các thông báo phân tích cần được đối chiếu với actual traffic.
~~~

Các cảnh báo analyzer có thể phát hiện references/subsets/routing/policy cấu hình không hợp lý, nhưng **không chứng minh request cụ thể bị drop** nếu không có access log/flow evidence. Không dùng `istioctl install`, `kubectl apply` hoặc auto-fix ở bước chẩn đoán.

## 16. Những bước khi một proxy không có route/endpoint như kỳ vọng

| Kiểu không khớp | Dữ liệu cần đối chiếu | Hướng ưu tiên |
| --- | --- | --- |
| API VirtualService tồn tại nhưng source proxy không có route | `hosts`, `gateways`, namespace/visibility, Sidecar scope, xDS status | Route scoping/attachment/control plane |
| HTTPRoute `Accepted=False` | `parentRefs`, Gateway listener, hostname, ReferenceGrant | Gateway API validation/binding |
| Route match nhưng chọn subset `v2` rỗng | DestinationRule labels vs Pod labels; proxy EDS | Subset label/rollout mismatch |
| EndpointSlice có healthy backend nhưng EDS không có | Proxy xDS/config state, subset, export visibility, locality, CNI | Discovery propagation/filter |
| EDS có endpoint nhưng Envoy không dùng | Outlier ejection, health/priority, circuit breaker, locality/load balancer | Cluster health and traffic policy |
| Proxy kết nối tới endpoint nhưng handshake fail | PeerAuthentication, DestinationRule TLS, cert/SNI/trust | mTLS/TLS mismatch |
| Route đến gateway khác | Gateway/HTTPRoute/VirtualService match, authority/SNI, redirect/rewrite | Routing config |
| Chỉ một phiên bản/zone lỗi | Weighted route, endpoint/node/zone status, revision | Rollout/backend reachability |

**Một route khớp không chứng minh request được ủy quyền**, và **một authorization allow không chứng minh route có endpoint**. Với HTTP 503, phải biết proxy nào tạo 503 và upstream selected cluster/endpoint nào, nếu có.

## 17. Mã lỗi, Envoy flags và nơi sinh response

Một request HTTP có thể nhận cùng status code từ **source sidecar, destination sidecar, ingress gateway, egress gateway, waypoint, reverse proxy hoặc chính ứng dụng**. Không thể nói “503 do mesh” chỉ từ HTTP status.

### 17.1. Bảng triệu chứng gợi ý

| Quan sát | Giả thuyết ưu tiên | Bằng chứng cần thêm |
| --- | --- | --- |
| **403** kèm proxy RBAC/authorization denied | AuthorizationPolicy CUSTOM/DENY/ALLOW mismatch | Proxy access log, effective policies, source principal, method/path/port |
| **403** với app-specific JSON body | Authorization ứng dụng hoặc API gateway | App/gateway log, request ID, `response_code_details` |
| **404** hoặc **no route** từ Envoy | Host/path/headers/gateway/route mismatch | Proxy RDS, authority/SNI, response flags/details |
| **503 no healthy upstream** | EDS rỗng, unhealthy/ejected backend/subset | Selected cluster, endpoints, outlier stats, EndpointSlice |
| **503 upstream connect error** | TCP route/network hoặc mTLS/TLS tới backend | Upstream IP/port, connect failure details, handshake logs |
| **503 circuit breaker/overflow** | Connection pool/circuit breaker limit | `upstream_rq_pending_overflow`/cluster stats tùy proxy |
| **504 gateway timeout** | Upstream không trả trong timeout hoặc route timeout | Request duration, timeout policy, upstream latency, retries |
| **503/504 sau retry nhiều lần** | Retry policy che/magnify lỗi của backend, gây tải | Attempt count, retry reason, per-try timeout, trace |
| **TCP timeout**, không có HTTP status | Kubernetes NP/CNI/route/mesh interception/connect | Packet/flow verdict, endpoint IP, DNS/Service path |
| **TLS handshake failure** | PeerAuthentication, DestinationRule TLS, cert/SNI/trust | TLS error và principal/certificate metadata |
| **HTTP 200 nhưng sai backend** | Route rewrite/subset/weight/cache | Route cluster name, response upstream host, request ID |

### 17.2. Một số Envoy response flags thường gặp

| Flag điển hình | Cách hiểu thường gặp | Cần tránh |
| --- | --- | --- |
| `NR` | No route configured/matched | Không dùng một mình để suy DNS lỗi |
| `UH` | No healthy upstream | Không đồng nhất với tất cả Kubernetes Pods đều NotReady |
| `UF` | Upstream connection failure | Có thể là network, TLS, listener, reset; cần detail |
| `UT` | Upstream request timeout | Không tự khẳng định lỗi route policy |
| `UO` | Upstream overflow/circuit breaking | Xem connection pool, traffic pressure, stats |
| `UC` | Upstream connection termination/reset | Cần xem upstream app/proxy/network logs |

Các flags và `response_code_details`/text thay đổi theo Envoy version và cấu hình; có thể không được bật trong log format mặc định. **Một flag không thay thế actual cluster/endpoint và request-level evidence.** Với authorization, một số proxy logs có thông tin `rbac_access_denied_matched_policy[...]` hoặc tương tự — đây là **ví dụ cấu trúc**, không phải chuỗi cố định trên mọi phiên bản.

### 17.3. Câu hỏi quan trọng: 403/503 được tạo ở đâu?

~~~text
User request → ingress gateway → frontend Pod → checkout source proxy
             → payments destination proxy → payments app

HTTP 403 có thể do:
  A. Ingress gateway policy trước khi tới frontend
  B. Checkout proxy authorization hoặc egress control
  C. Payments inbound proxy RBAC
  D. Payments application trả 403

HTTP 503 có thể do:
  A. Ingress gateway không có healthy frontend
  B. Checkout outbound route subset payments rỗng
  C. Checkout proxy không TCP/mTLS được tới payments
  D. Payments inbound/app hoặc gateway trả upstream 503
~~~

Để chọn đúng lớp, ghép **request ID/tracing span**, **proxy access log từ hop có phát status**, **upstream cluster/host**, và nếu cần app logs. Một proxy có thể tự thêm `x-envoy-upstream-service-time` hoặc response headers khác, nhưng **không mặc định một header là bằng chứng quyết định nguồn status**, vì upstream/gateway có thể chuyển tiếp/ghi đè.

## 18. Thu proxy access log và metrics mà không làm hỏng sản xuất

Tùy Istio/Envoy, access logs có thể được bật, tắt hoặc gửi tới telemetry collector. **Không mặc định phải kích hoạt debug logging**; bật verbose logs trên gateway tải cao có thể làm tăng CPU/I/O, lộ headers hoặc dữ liệu riêng.

### 18.1. Lệnh quan sát có giới hạn

~~~bash
# Nếu Pod có istio-proxy sidecar và được phép đọc logs:
kubectl logs -n checkout checkout-api-123 -c istio-proxy \
  --since=10m --timestamps --tail=200

kubectl logs -n payments payments-api-456 -c istio-proxy \
  --since=10m --timestamps --tail=200

# Nếu lỗi ở gateway, xác định đúng workload rồi xem logs của nó;
# không đoán gateway Pod name.
kubectl get pods -n istio-system -o wide
~~~

Nếu mesh chạy ambient, workload Pod có thể **không có container `istio-proxy`**; dùng logs/metrics của ztunnel/waypoint **đúng node và scope** theo quy trình. Với service mesh khác, thay bằng công cụ tương ứng.

### 18.2. Các field nên có trong một access log/trace

| Trường | Vì sao quan trọng |
| --- | --- |
| UTC timestamp + request ID | Ghép các hops; tránh lẫn retries và requests khác |
| Source workload/namespace/serviceAccount | Xác định identity mà policy có thể nhìn |
| Downstream remote/local address | Biết source peer trực tiếp và listener |
| Authority/Host/SNI, method, path, protocol | Xác định route/policy match |
| Response code/flags/details | Phân biệt proxy RBAC, route miss, upstream failure |
| Route/cluster/upstream host | Xác định destination thực sau route/subset/LB |
| Duration/upstream service time/attempts | Tách timeout, retry, slow backend |
| mTLS principal/JWT request principal nếu log an toàn | Đối chiếu policy mà không in raw token |
| Bytes in/out, TLS version nếu cần | Biết request tới nơi, TLS negotiated |

**Không ghi bearer JWT, mTLS key, cookies, full Authorization header hoặc body PII.** Quan sát role/identity đã xác thực và hashed/correlation IDs nếu phù hợp.

### 18.3. Metrics cần xem theo chuỗi

Khi mesh xuất telemetry như request totals/durations, error rates, tcp connection stats:

- Tính **rate 403/503/504** theo source workload, destination service, response flags và thời gian.
- So **số request đến source proxy** với số request đến destination proxy/app để định vị nơi mất.
- Theo dõi **upstream cluster healthy endpoints** và outlier ejections khi có.
- Xem **TLS/mTLS errors**, authz deny counts, xDS reject/sync state, workload lifecycle.
- Ghi **mẫu số**: 20 lỗi / 50 requests = 40% request error rate, **không** có nghĩa 40% packets bị mạng drop.

Chú ý cardinality/labels có thể khác theo telemetry config; không giả định mọi metric tên giống nhau giữa Istio versions.

## 19. Đối chiếu DNS, TCP, TLS và HTTP bằng phép thử từ đúng Pod

Để tránh nhầm mesh với các lớp khác, tiến hành từ **nguồn ứng dụng thật** hoặc test harness được cấp quyền trong cùng identity/network context. Thử ít request, timeout ngắn, không gửi dữ liệu cá nhân.

### 19.1. Lệnh chỉ đọc cấu hình và thử network có kiểm soát

~~~bash
# Resolver của Pod nguồn; cú pháp còn phụ thuộc shell/cat có sẵn.
kubectl exec -n checkout checkout-api-123 -c app -- cat /etc/resolv.conf

# DNS lookup nếu image có getent:
kubectl exec -n checkout checkout-api-123 -c app -- \
  getent hosts payments.payments.svc.cluster.local

# TCP probe nếu image có nc; chưa chứng minh mTLS/HTTP.
kubectl exec -n checkout checkout-api-123 -c app -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8080

# HTTP probe chỉ tới endpoint được phép.
# -H x-canary minh họa: cần giữ đúng header của flow đang lỗi.
kubectl exec -n checkout checkout-api-123 -c app -- \
  curl -sS -v --connect-timeout 3 --max-time 10 \
  -H 'x-canary: true' \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s total=%{time_total}s http=%{http_code}\n' \
  http://payments.payments.svc.cluster.local:8080/charge
~~~

**Các tên container/Pod là placeholder.** Nếu endpoint thật chỉ nhận POST, một GET `curl` có thể trả 405 hoặc match route khác; muốn so nghiệp vụ phải giữ **method/auth/content-type/body size** trong phạm vi không lộ secrets. `curl -v` có thể in headers chứa dữ liệu nhạy cảm; dùng log có redaction trong production. Nếu image distroless không có `sh`/`curl`/`nc`, không tự cài tools hay tạo privileged debug containers.

### 19.2. Vì sao `nc` có thể khác HTTP?

`nc` tạo TCP connection từ Pod tới Service nhưng không nhất thiết phát **HTTP Host/path/JWT/mTLS** giống ứng dụng. Inbound proxy có thể thiết lập TCP connection nhưng sau đó từ chối HTTP vì AuthorizationPolicy. Hoặc TCP plaintext bị PeerAuthentication STRICT từ chối. Vì vậy:

- **DNS PASS** chỉ xác nhận resolver trả IP theo ngữ cảnh.
- **TCP PASS** chứng minh connect ở một chặng; không xác minh mTLS workload identity.
- **TLS/mTLS PASS** xác minh secure channel theo ngữ cảnh nhưng không bảo đảm route HTTP/authorization.
- **HTTP PASS** chỉ xác minh một method/path/host/auth cụ thể; không bảo đảm mọi routes hay endpoints.

### 19.3. HTTPS và SNI khi thử Pod IP

Thử trực tiếp Pod IP có thể làm:

- Bỏ qua Kubernetes Service/policy route của hostname.
- Đổi **Host/authority** hoặc **TLS SNI**, khiến VirtualService/Gateway API chọn route khác.
- Đi thẳng endpoint ngoài đường TLS origination/gateway mà flow thực dùng.
- Đổi source identity vì dùng debug Pod/namespace khác.

Nếu phải đối chiếu IP để tách DNS, dùng test giữ **URL hostname/SNI**, ví dụ `curl --resolve name:443:IP https://name` trong **lab được phép**; điều này vẫn không bắt buộc giữ nguyên mesh route nếu app proxy/interception theo destination IP/port. Ghi rõ điểm khác giữa phép thử.

## 20. Một ma trận test cho cả policy, route và endpoint

Giả sử:

~~~text
Source A: checkout/api, serviceAccount=checkout-sa, sidecar/mesh enrolled
Source B: reporting/job, serviceAccount=report-sa, meshed
Destination: payments/pay, serviceAccount=payments-sa
Route default: v1
Route x-canary=true: v2
AuthorizationPolicy: chỉ checkout-sa được POST /charge
v1: 2 endpoints Ready; v2: 0 endpoints do label mismatch
DNS: payments Service ClusterIP resolve đúng
~~~

| Test | Source principal | Method/path/header | Route kỳ vọng | Authz | Endpoint | Kỳ vọng ở tầng mesh |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | checkout-sa | POST /charge, không canary | v1 | Allow | v1 healthy | Proxy forward; app có thể trả business status |
| T2 | checkout-sa | POST /charge, x-canary=true | v2 | Allow | v2 rỗng | Thường 503 no healthy upstream |
| T3 | report-sa | POST /charge | v1 | Deny nếu ALLOW policy là toàn bộ phạm vi áp dụng | Có | Thường 403 authz |
| T4 | checkout-sa | GET /charge | v1 | Method không match | Có | Thường 403 authz |
| T5 | checkout-sa | POST /charge, Host khác | Chưa xác định/no route | Có thể policy match | Chưa chắc | Route mismatch hoặc lỗi host; phải xem actual proxy |
| T6 | checkout-sa | POST /charge với mTLS sai | Chưa vào HTTP route | Không có identity hợp lệ | Có | TLS/transport failure có thể xảy ra trước HTTP |
| T7 | checkout-sa | POST /charge, v2 sau rollout đúng | v2 | Allow | Healthy v2 | Proxy forward, app response cần kiểm |
| T8 | debug Pod không ở mesh | POST /charge | Có thể path khác | Không thể suy principal | Có | Không dùng để kết luận về T1 |

**Không thực thi T3/T4/T6 như “negative tests” ngoài nơi được cấp quyền**, đặc biệt nếu chúng yêu cầu phát token sai/mTLS sai hoặc vượt tuyến chính thức. Có thể dùng logs/recorded test cases từ môi trường staging/lab. Với response từ app, phân biệt **HTTP 200/201 đúng nghiệp vụ** với proxy forward thành công nhưng app trả 4xx/5xx.

### 20.1. Cùng source và cùng URL, một header làm route đổi

Ví dụ kết quả mô phỏng:

~~~text
Request 1:
  source=checkout-sa, POST /charge, Host=payments..., x-canary absent
  proxy route=default, cluster=payments|v1
  selected upstream=10.244.2.30:8080
  mesh authz=allow; HTTP 200

Request 2:
  source=checkout-sa, POST /charge, Host=payments..., x-canary=true
  proxy route=canary, cluster=payments|v2
  EDS v2 has 0 endpoints; HTTP 503 (no healthy upstream)

Request 3:
  source=report-sa, POST /charge, same Host, no canary
  inbound proxy authz deny; HTTP 403
~~~

Đây là **ba nguyên nhân khác nhau**, không nên giải quyết cả ba bằng “allow TCP/8080 từ mọi namespace” hoặc giảm mTLS xuống plaintext.

## 21. Không nhầm NetworkPolicy, mesh policy và application auth

| Triệu chứng | Kubernetes NP | Mesh AuthorizationPolicy/mTLS | App/API layer |
| --- | --- | --- | --- |
| SYN timeout trước khi tới workload | Có thể egress/ingress NP drop | Có thể interception/connect policy khác | Có thể server không listen |
| TCP reset sớm | CNI/node reject/network | TLS/proxy close/reset | Listener reset |
| TLS verify fail | Không trực tiếp | mTLS/sidecar/egress TLS policy | Server certificate/trust |
| Proxy RBAC access denied 403 | **Không** tạo HTTP 403 trực tiếp | Rất phù hợp | Có thể app cũng trả 403 |
| 401 with JSON error | Không trực tiếp | JWT policy/gateway có thể | Application authentication |
| 503 no healthy upstream | Không nhất thiết | Route/subset/EDS/outlier thường gặp | Reverse proxy/app có thể trả 503 |
| 504 upstream timeout | Có thể làm proxy không connect | Proxy timeout/retry/route | Backend slow/unavailable |
| HTTP 200 nhưng endpoint version sai | Không | Route weight/headers/subset | Cache/app logic |

**Không sửa Kubernetes NetworkPolicy để chữa lỗi Authz denied** nếu packet đã tới mesh và proxy log chỉ rõ principal/rule bị từ chối. Ngược lại, **mở mesh ALLOW** không sửa một packet bị CNI drop trước proxy.

## 22. Bảy tình huống chẩn đoán theo bằng chứng

### Tình huống A — 403 do workload identity của ingress gateway

**Triệu chứng:** Người dùng đăng nhập thành công ở web frontend nhưng request `POST /charge` từ frontend qua ingress controller/gateway tới payments nhận 403. Gọi tương tự giữa hai Pods checkout nội bộ lại thành công.

**Bằng chứng:** Payments AuthorizationPolicy chỉ allow `principals: cluster.local/ns/checkout/sa/checkout-sa`; request đi qua một proxy gateway có mTLS principal `cluster.local/ns/ingress-system/sa/ingress-gw-sa`. Destination proxy log ghi `RBAC access denied` cho gateway principal và đúng method/port.

**Kết luận tạm:** Chính sách authz không nhận diện đúng **source mesh identity của chặng gateway→backend**. Trình duyệt/end-user không trực tiếp là principal của Pod nguồn. **Hướng xử lý:** xác minh topology, gateway identity và trust boundary; nếu thiết kế yêu cầu cho gateway truy cập, bổ sung allow **gateway service account + phương thức/đường dẫn/cổng cụ thể** sau review. Không thay `principals: ["*"]` hoặc tắt AuthorizationPolicy chung.

### Tình huống B — 503 khi canary subset không có endpoint

**Triệu chứng:** Request không có `x-canary` trả 200, request có `x-canary=true` trả 503 sau rollout.

**Bằng chứng:** Proxy RDS match rule canary và chọn `subset=v2`; DestinationRule `v2` match `version=v2` nhưng Pods mới dùng `release=canary`, EndpointSlice vẫn có backend Ready `version=v1`; EDS v2 rỗng, Envoy trả 503/no healthy upstream.

**Kết luận:** **Route chọn subset không có endpoint**, không phải DNS Service hỏng hay NetworkPolicy chặn TCP. **Hướng xử lý:** đồng bộ label/subset/route thông qua GitOps có phê duyệt; không mở all ingress hay tắt sidecar.

### Tình huống C — 404/no route vì Host/path không match gateway

**Triệu chứng:** Gọi `https://pay.example.test/api/charge` qua ingress gateway OK; gọi `https://pay.example.test/charge` bị 404. Một test khác curl bằng IP gateway mà không giữ Host cũng lỗi.

**Bằng chứng:** HTTPRoute/VirtualService match hostname `pay.example.test` và prefix `/api`, có rewrite sang `/charge`; ngoài prefix không có route tương ứng. Proxy RDS/access log ghi route miss hoặc chuyển tới default backend; status có thể 404/503 tùy config.

**Kết luận:** **Route matching/hostname/path** chứ không phải upstream endpoint chưa Ready. **Hướng xử lý:** kiểm yêu cầu API và Gateway binding, Host/authority/SNI, rewrite, thứ tự route; nếu phải thêm route thì chỉ thêm pattern hợp lệ. **Không** đổi Service selector để chữa 404 khi không có backend lookup.

### Tình huống D — PeerAuthentication STRICT và client không có mTLS

**Triệu chứng:** Workload trong mesh gọi payments thành công; một Pod mới không tham gia mesh gọi cùng Pod/service thì connection reset/timeout trước khi có HTTP status.

**Bằng chứng:** Destination sidecar/workload yêu cầu mTLS STRICT; new Pod không được inject/enrolled theo thiết kế hoặc source proxy sử dụng TLS mode không phù hợp. TLS/proxy logs cho thấy handshake/protocol error, không có inbound HTTP access log của payments cho request đó.

**Kết luận tạm:** **mTLS enrollment hoặc TLS mode mismatch**, không phải app HTTP 403. **Hướng xử lý:** kiểm chính sách onboarding vào mesh, service account/trust domain, DestinationRule TLS/auto mTLS, CNI interception; không nới STRICT sang plaintext để “chứng minh”.

### Tình huống E — API đã cập nhật endpoint, proxy còn config cũ

**Triệu chứng:** K8s Service/EndpointSlice đã trỏ về Pods mới, nhưng chỉ một node/zone vẫn 503; các nodes khác hoạt động.

**Bằng chứng:** Source proxy trên node lỗi có EDS cũ/empty, `proxy-status` không SYNCED hoặc control-plane logs cho biết push/reject/disconnect; proxy node khỏe có EDS mới. Không thấy lỗi ở policy source principal.

**Kết luận tạm:** **xDS discovery propagation/config push** khác nhau giữa proxies. **Hướng xử lý:** kiểm connectivity tới control plane, revision/version, config rejection, overload và rollout. Không xóa Pods hàng loạt trước khi xác minh phạm vi, lý do stale và kế hoạch rollback.

### Tình huống F — Egress mesh tới external API thiếu ServiceEntry/route

**Triệu chứng:** Node có thể truy cập `https://api.partner.example` trực tiếp nhưng ứng dụng meshed Pod báo 502/503 hoặc lỗi route khi gọi external API.

**Bằng chứng:** Mesh outbound mode/policy yêu cầu registry/egress gateway; source proxy không có cluster/route tương ứng hoặc egress gateway không resolve/establish TLS được. Node direct curl **không cùng mesh identity/egress route**.

**Kết luận tạm:** **ServiceEntry, egress route hoặc gateway upstream** chưa phù hợp, chưa thể quy cho ISP/network. **Hướng xử lý:** kiểm registered hosts/ports, traffic policy, egress gateway, DNS/SNI và enterprise egress ACL; không mở direct Internet từ tất cả Pods.

### Tình huống G — HTTP 504 vì timeout và retry che upstream chậm

**Triệu chứng:** Payments response p99 tăng sau rollout; `checkout` nhận HTTP 504 dù TCP/mTLS đã established. Proxy retry khiến số upstream attempts tăng và backend CPU cao.

**Bằng chứng:** Route timeout/per-try timeout, proxy access logs hiển thị retry attempts, upstream selected hosts, request duration; app/backend trace chỉ ra DB chậm. EDS healthy, AuthorizationPolicy allow, DNS/route ổn.

**Kết luận:** **Upstream latency/capacity hoặc timeout/retry policy** có thể là nguyên nhân; không phải NetworkPolicy. **Hướng xử lý:** đo backend p95/p99, queue saturation, connection pools, retry budgets và idempotency; tránh tăng timeout/retries vô hạn vì có thể khuếch đại tải.

## 23. Lab mô phỏng: ba lớp quyết định khác nhau

Lab dựa trên **dữ liệu cấu hình và log giả định**, không cần chạy cluster hay sửa production. Giả sử Istio sidecar mode, không có CNI/network restrictions khác, trust domain `cluster.local`:

~~~text
Namespaces:
  checkout
  payments
  reporting

Source checkout Pod:
  labels app=checkout, version=v1
  serviceAccount checkout-sa
  mTLS principal cluster.local/ns/checkout/sa/checkout-sa
  host payments.payments.svc.cluster.local

Source reporting Pod:
  labels app=reporting
  serviceAccount report-sa
  mTLS principal cluster.local/ns/reporting/sa/report-sa

Destination payments Pods:
  pay-v1-a labels app=payments, version=v1, Ready, IP 10.244.2.30
  pay-v1-b labels app=payments, version=v1, Ready, IP 10.244.2.31
  pay-canary labels app=payments, release=canary, Ready, IP 10.244.2.32

Kubernetes Service payments:
  selector app=payments
  port 8080 → targetPort 8080
  EndpointSlice: 10.244.2.30, .31, .32 all ready

AuthorizationPolicy at payments:
  action ALLOW
  source principal checkout-sa only
  POST /charge, port 8080
  no other ALLOW policy, no DENY/CUSTOM

VirtualService:
  header x-canary=true → subset=v2
  default → subset=v1

DestinationRule:
  v1 labels version=v1
  v2 labels version=v2

Proxy EDS:
  v1: 10.244.2.30:8080 and 10.244.2.31:8080 healthy
  v2: empty (pay-canary uses label release=canary, not version=v2)
~~~

### 23.1. Bài tập với đáp án

**Câu 1.** Vì sao Service có 3 endpoints Ready nhưng v2 EDS lại rỗng?

*Đáp án:* DestinationRule subset v2 lọc **label `version=v2`**, không endpoint Pod nào có label đó. Service selector `app=payments` rộng hơn và có cả canary Pod.

**Câu 2.** Checkout POST `/charge` không canary có đi được ở lớp mesh không?

*Đáp án:* Theo giả định, có: principal và method/path/port match ALLOW, route default chọn v1, v1 có healthy endpoints. HTTP app có trả 200 hay không vẫn cần kiểm.

**Câu 3.** Checkout POST `/charge` với `x-canary=true` dự kiến nhận gì?

*Đáp án:* Policy cho phép nhưng route chọn v2 không có endpoint. Envoy thường trả **503 no healthy upstream**; xác minh selected cluster và flags thực.

**Câu 4.** Reporting POST `/charge` không canary dự kiến thế nào?

*Đáp án:* Reporting principal không match ALLOW ở destination, nên bị **authorization deny** (thường 403). Việc route v1 healthy không giúp vượt policy.

**Câu 5.** Checkout GET `/charge` không canary dự kiến thế nào?

*Đáp án:* Không match `methods: ["POST"]` trong policy, nên bị deny nếu không có allow khác.

**Câu 6.** Có nên cho `source.principals: ["*"]` để chữa 403 reporting?

*Đáp án:* Không. Đó là mở quyền quá rộng. Nếu reporting có yêu cầu nghiệp vụ hợp lệ, cần policy cụ thể theo identity/method/path, security review và negative tests.

**Câu 7.** Nếu chỉ sửa `VirtualService` để mọi request đi v1, có chữa được 403 của reporting không?

*Đáp án:* Không. Route change có thể tránh endpoint v2 rỗng, nhưng policy vẫn không allow report-sa.

**Câu 8.** Nếu thêm `version=v2` vào canary Pod template sau rollout, request canary chắc chắn HTTP 200?

*Đáp án:* Chưa chắc. Nó giúp subset match, nhưng cần Ready/EDS sync, TCP/mTLS, app response và endpoint health; thay template cần change/rollout.

**Câu 9.** `kubectl get endpointslices` thấy canary Ready thì kết luận v2 healthy chưa?

*Đáp án:* Chưa. Phải xem EDS của **proxy cluster v2**, outlier/health status, DestinationRule selectors và route context.

**Câu 10.** Nếu client không có sidecar nhưng destination STRICT mTLS, triệu chứng chắc chắn HTTP 403?

*Đáp án:* Không. Có thể **TLS handshake/transport failure trước HTTP** vì client không gửi mTLS theo thiết kế.

**Câu 11.** RequestAuthentication xác minh JWT nhưng thiếu token, có luôn bị từ chối không?

*Đáp án:* Không mặc định. Nhiều cấu hình chỉ xác minh khi token hiện diện; cần AuthorizationPolicy hoặc cơ chế tương ứng để **bắt buộc** request principal/JWT.

**Câu 12.** Nếu `proxy-status` báo SYNCED, có thể loại trừ mọi lỗi mesh không?

*Đáp án:* Không. Proxy có thể đồng bộ cấu hình **đã sai** (subset v2 rỗng/policy deny); phải xem route/EDS/identity và request thực.

**Câu 13.** Nếu HTTP response 403 có body JSON của ứng dụng, có thể gọi là mesh RBAC denied ngay không?

*Đáp án:* Không. Xác định nơi tạo status qua app/proxy logs, response_code_details và request ID.

**Câu 14.** Nếu request qua ingress gateway, principal nào có thể hiện ở payments proxy?

*Đáp án:* Principal của **gateway workload** trong chặng gateway→payments, không nhất thiết là end user hoặc checkout-sa; kiểm topology/mTLS identity.

**Câu 15.** Một Pod Ready trong Kubernetes có đồng nghĩa Envoy coi endpoint healthy?

*Đáp án:* Không. Outlier detection/health/ejection, subset filtering và EDS sync có thể khiến Envoy không chọn endpoint đó.

**Câu 16.** Vì sao test với Host khác hoặc curl direct Pod IP có thể khác request theo Service?

*Đáp án:* Mesh route match **authority/Host, path, SNI**, và đường qua Service/sidecar có thể khác direct Pod IP; phải giữ request context hoặc ghi giới hạn phép thử.

**Câu 17.** Nếu request HTTP 504 nhưng AuthorizationPolicy và EDS đều đúng, điều tra đâu?

*Đáp án:* Route timeout, per-try timeout, retry budget, upstream latency, TCP/TLS transient resets, connection pool và app trace.

**Câu 18.** Có nên đổi `PeerAuthentication STRICT` thành `PERMISSIVE` để test production?

*Đáp án:* Không. Đây là thay đổi security posture; ưu tiên logs/TLS evidence và lab có phê duyệt, sau đó sửa enrollment/TLS settings đúng.

**Câu 19.** Một ingress gateway báo 503 không có healthy upstream `frontend`, có thể kết luận payments backend lỗi không?

*Đáp án:* Không. Cần phân biệt gateway→frontend và frontend→payments; request có thể chưa tới checkout/payments flow.

**Câu 20.** Lý do phải có negative test sau sửa policy?

*Đáp án:* Một ALLOW/route quá rộng có thể làm request cần thiết thành công nhưng mở quyền cho service accounts, methods, paths hoặc external destinations không được phép.

## 24. Sơ đồ quyết định thực địa

~~~mermaid
flowchart TD
  A["App fail khi gọi service qua mesh"] --> B["Chốt cluster/mode, source identity, URL, UTC, request ID"]
  B --> C["DNS/Service/EndpointSlice và TCP connectivity"]
  C --> D{"Có HTTP response từ proxy/app?"}
  D -->|"Không"| E["CNI/NetworkPolicy, route, mesh interception, TLS mTLS"]
  D -->|"Có"| F{"Lỗi chính là gì?"}
  F -->|"403"| G["Xác định nơi sinh status: proxy RBAC hay app"]
  F -->|"404/no route"| H["Proxy listener/Host/SNI/path/gateway RDS"]
  F -->|"503 no healthy"| I["Selected cluster, subset labels, EDS, outlier"]
  F -->|"503 connect/TLS"| J["Upstream IP:port, PeerAuth/DestinationRule, TCP"]
  F -->|"504 timeout"| K["Route timeout/retries, upstream latency"]
  F -->|"HTTP 200 sai phiên bản"| L["Headers, route match, weights, cache"]
  G --> M["Ghép xDS effective config + logs đúng proxy"]
  H --> M
  I --> M
  J --> M
  K --> M
  L --> M
  E --> M
  M --> N["Đề xuất thay đổi hẹp có security review và rollback"]
  N --> O["Nghiệm thu đúng request + negative tests + monitoring"]
~~~

**Không bỏ qua phần “đúng proxy”:** gateway, outbound sidecar, inbound sidecar, waypoint và ztunnel có thể thấy các request/chặng khác nhau. Nếu chỉ đọc một Pod proxy không thuộc flow, bạn có thể kết luận sai dù output hợp lệ.

## 25. Quy trình chẩn đoán 14 bước

1. **Ghi triệu chứng**: HTTP 403/404/503/504, TCP reset/timeout, TLS verification, gRPC status, retry rate; thời gian UTC, ảnh hưởng Pods/versions/regions.
2. **Chốt flow và identity**: namespace, Pod, node, service account, workload principal, destination FQDN/authority, source → destination IP:port, protocol/method/path/header/SNI.
3. **Xác minh mesh mode**: sidecar, ambient ztunnel/waypoint, gateway hay workload ngoài mesh; CNI có redirect/interception không; chọn proxy đúng chặng.
4. **Đọc Kubernetes path**: DNS A/AAAA, Service ClusterIP, `port/targetPort`, EndpointSlice readiness, Pod labels, node/zone; loại trừ service không có endpoint.
5. **Đọc NetworkPolicy/CNI**: source egress và destination ingress, host/cloud firewall, route, NAT/conntrack; không mặc định mesh chịu trách nhiệm mọi TCP timeout.
6. **Thu mesh policy objects**: AuthorizationPolicy, PeerAuthentication, RequestAuthentication, mesh root/global policies và targetRefs theo mode/version; không chỉ đọc một policy có tên đáng nghi.
7. **Tính policy effective**: source mTLS principal, JWT/request principal, method/path/host/port; xét CUSTOM/DENY/ALLOW/AUDIT theo Istio; xác định policy nào áp vào proxy/workload.
8. **Đọc routes**: VirtualService/Gateway/HTTPRoute, hosts/gateways/parentRefs, match conditions, thứ tự, rewrite/redirect, destination/subset/weight, retry/timeout.
9. **Đọc DestinationRule và discovery**: subsets theo Pod labels, trafficPolicy TLS/outlier/connectionPool, ServiceEntry external hosts, proxy clusters/endpoints.
10. **Xem dataplane thực**: `istioctl proxy-status`, `proxy-config listeners/routes/clusters/endpoints` trên **proxy chính xác**; so xDS với API và thời điểm rollout.
11. **Ghép request log/trace**: request ID, identity, upstream cluster/host, response flags/details, retry count, timestamps, access logs từ source/destination/gateway/waypoint.
12. **Đo request nhỏ có kiểm soát**: đúng source identity, Host/SNI/method/path/header; tách DNS, TCP, TLS/mTLS, HTTP; không dùng một `ping` hay Pod IP curl thay flow thật.
13. **Kết luận có mức chắc chắn**: chỉ rõ “đầu tiên flow bị từ chối tại proxy nào” hoặc “cluster nào có 0 healthy endpoints”, đồng thời ghi các giả thuyết còn chưa loại trừ.
14. **Chỉ thay đổi đã phê duyệt**: sửa policy/route/subset/discovery hoặc backend đúng lớp; snapshot/GitOps version, rollback, positive/negative tests và giám sát tái phát.

### 25.1. Ba lỗi khi triển khai runbook

- **Chỉ xem config source:** `kubectl get virtualservice` hiển thị rule đúng nhưng proxy thuộc revision/namespace khác không nhận rule. Cần proxy RDS/CDS/EDS.
- **Chỉ xem data plane:** Envoy 503 cho biết cluster rỗng nhưng không giải thích **vì sao** — có thể DestinationRule subset labels sai, EndpointSlice readiness, Sidecar scope hoặc control plane stale.
- **Chỉ xem ứng dụng:** HTTP 403 hoặc 504 chưa nói nơi sinh status; cần request ID xuyên proxy/app hops và response flags/details.

## 26. Kiểm thử dương tính và âm tính sau thay đổi

| Loại thử | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| **Positive authz** | Checkout service account được POST `/charge` | Workload identity đúng, proxy allow, upstream request, app success |
| **Negative authz** | Reporting service account chưa được cấp quyền vẫn không POST được | Proxy denies ở đúng policy, không mở principals wildcard |
| **Negative method/path** | GET `/charge` hoặc POST đường ngoài phạm vi vẫn bị deny | Method/path logs và final status |
| **Positive route default** | Không có canary header → v1 healthy | RDS route, selected cluster v1, upstream endpoint |
| **Positive canary** | Có canary header → v2 healthy theo design | RDS, v2 EDS, response business outcome |
| **Negative route** | Host/path không được công bố không vô tình route vào backend | Gateway/route reject theo chính sách |
| **mTLS posture** | Client mesh identity hợp lệ được cấp TLS; client ngoài phạm vi vẫn không bypass được | PeerAuth config, TLS/mTLS logs, không nới STRICT |
| **Endpoint failover** | Khi một backend bị lỗi, proxy xử lý theo load-balancing/outlier settings | Route/cluster metrics, app error rate, không tự giả định 0 downtime |
| **DNS/NetworkPolicy** | Service resolution và L4 path hoạt động theo chính sách | DNS, endpoints, CNI flow verdict, TLS/HTTP |
| **Security regression** | Egress Internet chỉ qua gateway được phép; không bypass policy | Egress gateway logs, allow/deny policy validation |

**Negative tests có thể chủ động tạo request bị từ chối**, nhưng chỉ được thực hiện trong lab hoặc khu vực được ủy quyền; không phát lưu lượng giả danh, thử secret/token hay bypass proxy trên production trái chính sách.

### 26.1. Trước khi sửa route weight hoặc retry

- Thu baseline request rate, status codes, p95/p99, endpoint health và CPU/memory cho **source, proxy, destination**.
- Kiểm **idempotency của operation**. Retry POST thanh toán không có idempotency key có thể tạo duplicate side effects.
- Đánh giá giới hạn connection pool/circuit breaker/timeout; tăng retries có thể làm backend quá tải.
- Cân nhắc traffic shifting canary theo phê duyệt, rollback nhanh khi lỗi tăng; không đẩy 100% v2 trong khi EDS v2 rỗng.
- Nghiệm thu bằng **request IDs** và metrics đủ mẫu; không chỉ một HTTP 200.

### 26.2. Trước khi sửa AuthorizationPolicy

- Viết chính xác **nguồn** theo `serviceAccount/principal`, **đích** theo workload/target scope và **operation** theo method/path/port.
- Xác định nếu request thực đi qua gateway thì **principal được proxy thấy** là gateway hay checkout.
- Xem có DENY/CUSTOM policy khác đang áp không; bổ sung ALLOW không tự override DENY.
- Kiểm JWT issuer/audience và `requestPrincipal` nếu policy dựa JWT, không tin headers không xác thực.
- Không thêm `rules: - {}` hoặc wildcard principal/port ngoài phạm vi.
- Ghi chủ sở hữu policy, GitOps commit, audit security review, cách rollback và negative tests.

## 27. Khác biệt khi không dùng Istio/Envoy

Bài dùng Istio để minh họa nhưng tư duy **policy → route → endpoint → proxy verdict** có thể được điều chỉnh cho mesh khác. Không được “dịch” các tài nguyên Istio thành tên tương đương mà chưa xác minh product/version:

| Khía cạnh | Istio/Envoy (thường gặp) | Mesh khác như Linkerd / ambient đặc thù |
| --- | --- | --- |
| L7 policy | AuthorizationPolicy/RequestAuthentication, gateway/waypoint | ServerAuthorization/AuthorizationPolicy/mesh policy theo bản cài (tên và nghĩa khác) |
| Routing | VirtualService/DestinationRule/Gateway API | Routing policies, ServiceProfiles, Gateway API, proxy-specific route model |
| Identity | SPIFFE-derived workload principal/mTLS, JWT | Service account identity/mTLS với trust mechanism khác |
| Endpoint discovery | Kubernetes registry → xDS/EDS cho Envoy | Control-plane destination service/proxy discovery tương ứng |
| Data plane | Envoy sidecar/gateway, ambient ztunnel/waypoint | Linkerd proxy hoặc dataplane khác |
| Diagnostics | `istioctl proxy-status/proxy-config` | CLI/metrics/log của mesh thực, không gọi Istio khi CRD/proxy không tồn tại |

**Nguyên tắc vẫn giữ nguyên:** API object ở control plane không đồng nghĩa proxy đã áp; cần so **effective proxy config/endpoint** và flow thực. Các lệnh `istioctl` không phải công cụ chung cho mọi service mesh.

### 27.1. Khi mesh chạy ambient

Với Istio ambient, không có mặc định mỗi app Pod một Envoy sidecar. **ztunnel** phục vụ lớp 4/mTLS, **waypoint Envoy** đảm nhiệm L7 khi traffic/scope của service được cấu hình đi qua waypoint. Do đó:

1. Xác nhận Pod/namespace **được enroll ambient**, node của Pod và ztunnel thực.
2. Xác định traffic **có waypoint không**, và waypoint nào được gán cho Service/namespace/workload theo bản cài.
3. Xác định AuthorizationPolicy áp ở **ztunnel/L4** hay **waypoint/L7**; method/path rules không có hiệu lực nếu request không đi qua L7 enforcement point phù hợp.
4. Đọc logs/config/metrics tại đúng hop (ztunnel hoặc waypoint), không tìm `istio-proxy` sidecar trong Pod không có.
5. Nếu một policy `selector` hay `targetRefs` có hiệu lực khác theo version/revision, kiểm documentation của **Istio build thực** và resource status, không tự giả định YAML được thực thi.

Một thay đổi waypoint enrollment hoặc namespace label có thể đổi cả đường định tuyến và phạm vi L7 authorization; đây là **thay đổi hệ thống**, không nên thực hiện để thử khi chưa có change review.

## 28. Mẫu biên bản điều tra service mesh

~~~text
Incident ID, owner, UTC window, clock offset, request/trace IDs:
Cluster context, Kubernetes version, mesh product/version/revision:
Mesh mode: sidecar / ambient ztunnel-waypoint / ingress / egress / other:
Source namespace, Pod, node, labels, serviceAccount, mTLS principal:
Destination namespace, Pod/Service FQDN, VIP, service port/targetPort:
HTTP method/path, Host/authority, headers dùng cho route (redacted), SNI:
DNS A/AAAA và actual remote/upstream IP:port, source proxy peer:
Kubernetes EndpointSlice IP/port/Ready, Pod version labels:
CNI NetworkPolicy ingress/egress, firewall/VPN/proxy path:
AuthorizationPolicy applicable (CUSTOM, DENY, ALLOW, AUDIT):
PeerAuthentication/RequestAuthentication/DestinationRule TLS mode:
JWT request principal/issuer validation result (không ghi token):
Ingress/egress gateway/HTTPRoute/VirtualService resource scope/status:
Route match order, destination host/subset/weight, rewrite/timeout/retry:
DestinationRule subset labels, connectionPool, outlierDetection:
Proxy listener/route/cluster selected, xDS sync/revision:
Proxy EDS endpoints/health/priority/ejection status:
Access log response code, flags, details, request ID, upstream host:
Actual TCP/TLS/HTTP or gRPC result, retries and duration:
Endpoint/capture/flow verdict boundary, CNI/node route nếu có:
Giả thuyết nào ủng hộ và bằng chứng phủ định, giới hạn còn lại:
Đề xuất chỉnh policy/route/subset/endpoint/identity tối thiểu:
Phê duyệt, blast radius, security impact, GitOps commit, rollback:
Positive/negative tests, latency/error rate, follow-up monitoring:
Kết luận có mức chắc chắn và nhóm chịu trách nhiệm:
~~~

### 28.1. Ví dụ kết luận gọn nhưng đủ chứng cứ

> **Triệu chứng:** Sau rollout canary, chỉ các request `POST /charge` từ `checkout` kèm `x-canary=true` nhận HTTP 503; request không có header vẫn HTTP 200. DNS `payments.payments.svc.cluster.local` tốt, Kubernetes Service có ba endpoints Ready.
>
> **Bằng chứng:** AuthorizationPolicy cho source principal `checkout-sa` POST `/charge`, không có DENY khớp. Proxy RDS chọn cluster payments `subset=v2` cho header canary; DestinationRule yêu cầu label `version=v2`, nhưng canary Pod có `release=canary`. Proxy EDS cho v2 không có endpoint; access log ghi selected cluster v2, status 503 và no healthy upstream. Các request không canary chọn v1 và có endpoints healthy.
>
> **Kết luận:** **Mismatch DestinationRule subset label và rollout Pod labels làm EDS v2 rỗng** là nguyên nhân được bằng chứng ủng hộ mạnh nhất. Không có bằng chứng cần mở Kubernetes NetworkPolicy hay nới mTLS/AuthorizationPolicy.
>
> **Khắc phục đề xuất:** Đồng bộ label của canary Pod template và DestinationRule subset qua GitOps/change approval, xác nhận rollout/Ready/EDS sync rồi thử POST canary với đúng Host/header và request ID; kiểm negative authorization còn hiệu lực, traffic v1 tiếp tục khỏe và theo dõi 503/latency sau thay đổi.

## 29. Checklist cuối: không kết luận từ một lớp duy nhất

| Câu hỏi kiểm tra | Bằng chứng/ghi chú |
| --- | --- |
| Đã xác nhận đúng cluster, namespace, Pod, revision và mesh mode? | |
| Workload thực có proxy/ztunnel/waypoint path nào, source identity là gì? | |
| DNS và Kubernetes Service/EndpointSlice có endpoints/ports chính xác? | |
| CNI/Kubernetes NetworkPolicy + host/cloud firewall có chặn trước mesh không? | |
| Có đủ mọi AuthorizationPolicy ở scope áp dụng, gồm CUSTOM/DENY/ALLOW? | |
| Source principal/JWT identity/operation method/path/port match thật không? | |
| PeerAuthentication và upstream TLS mode compatible, trust/SNI hợp lệ? | |
| Request Host/authority/path/header match route nào, gateway nào? | |
| Route chọn destination host/subset/weight đúng theo mong đợi? | |
| DestinationRule subset selector có Pod labels match không? | |
| Proxy RDS/CDS/EDS của **đúng proxy** đã đồng bộ và có endpoints healthy? | |
| Có outlier ejection, circuit breaker hoặc retry/timeout policy tác động? | |
| Proxy nào tạo status, response flags/details, cluster/upstream host nào? | |
| Đã tách DNS/TCP/mTLS/HTTP và ứng dụng bằng request ID chưa? | |
| Có đúng traffic path khi dùng Pod IP vs Service VIP, gateway vs internal? | |
| Test có giữ method/Host/SNI/header và source serviceAccount? | |
| Có bảo đảm secrets không bị log lộ và chỉ đọc những gì được cấp quyền? | |
| Change scope, approval, rollback và positive/negative security tests đầy đủ? | |

## 30. Ghi nhớ

**Một request qua service mesh chỉ thành công khi nhiều điều kiện đồng thời đúng**: đường DNS/IP/Service/CNI phải đến được proxy và backend; mTLS/JWT/workload identity phải phù hợp; **chính sách cho phép** đúng với source và operation; **route** phải match Host/path/headers để chọn cluster/subset mong muốn; **cluster được chọn** phải có endpoint healthy; TCP/TLS và ứng dụng đích phải hoạt động. **Một chính sách ALLOW đúng không đồng nghĩa route đúng; một route đúng không đồng nghĩa EDS có backend; một backend Ready không đồng nghĩa proxy coi nó healthy.**

Trình tự nhớ nhanh: **chốt request ID, source principal và đúng proxy → kiểm DNS/Service/EndpointSlice/CNI → đọc policy hiệu lực CUSTOM/DENY/ALLOW, mTLS/JWT → đối chiếu HTTP Host/method/path/header với route → xem DestinationRule, selected cluster và EDS health → xác minh access log response flags và upstream connection/TLS → phân biệt lỗi app với proxy → chỉ đề xuất thay đổi scope hẹp có phê duyệt/rollback → nghiệm thu cả traffic được phép và không được phép**. Chẩn đoán đúng là tìm **ranh giới đầu tiên request lệch khỏi đường dự kiến**, không phải làm mọi request thông bằng cách tắt policy, route hoặc mTLS.




