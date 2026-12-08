# Khoanh vùng Ingress hoặc Gateway theo tuyến, backend và TLS

## Mục tiêu bài học

Trong chương **Kubernetes** của mô-đun **NETWORK_TROUBLESHOOTING**, bài học này rèn cách **khoanh vùng lỗi từ lối vào cụm tới ứng dụng**: tên miền/DNS, load balancer ngoài cụm, Ingress controller hoặc Gateway dataplane, các quy tắc host/path, Service, EndpointSlice, Pod, tuyến phản hồi và TLS ở từng chặng. Mục tiêu không phải nhìn thấy HTTP 502/503 hoặc lỗi chứng chỉ rồi chỉnh annotations và restart controller theo phỏng đoán.

Dịch vụ **NETWORK_TROUBLESHOOTING** hướng tới xác định triệu chứng và phạm vi ảnh hưởng, dùng các công cụ DNS, IP, routing, TCP, TLS, HTTP/gRPC, packet capture và logs để tìm điểm lỗi. Kubernetes làm phức tạp quy trình vì **đối tượng cấu hình (desired state)** không đồng nghĩa **dataplane đang xử lý request**, còn “Gateway” có thể là Gateway API resource, một gateway proxy do nền tảng khác cung cấp hoặc thiết bị ngoài cluster. Bài tập trung vào **Ingress chuẩn Kubernetes và Kubernetes Gateway API**, đồng thời chỉ rõ cần kiểm tra thực thi controller/implementation.

Kết thúc bài, người học có thể:

- Vẽ đường **client → DNS → external LB → Ingress/Gateway listener → HTTPRoute/Ingress rule → Service → EndpointSlice → Pod**, kể cả chiều về và reverse-proxy upstream leg.
- Phân biệt **Ingress object**, **IngressClass**, **Ingress controller**, **GatewayClass**, **Gateway**, **listener**, **HTTPRoute**, **TLSRoute/GRPCRoute** và **Gateway API controller**.
- Đối chiếu host/SNI, listener hostname/port, `parentRefs`, `allowedRoutes`, namespace, path match precedence, filter/rewrite và URL mà backend thật nhận.
- Đọc `kubectl get/describe -o yaml`, `status.conditions`, `observedGeneration`, `status.loadBalancer`, `Gateway.status.addresses` mà không nhầm “resource tồn tại” với “route programmed”.
- Kiểm tra Service `port`/`targetPort`, selectors, EndpointSlice `ready/serving/terminating`, Pod readiness, listener bên trong container và NetworkPolicy.
- Phân biệt TLS terminate ở external LB, Ingress/Gateway, service mesh hoặc Pod; xác minh SNI, certificate SAN, trust chain, expiration, ALPN, mTLS, TLS upstream và passthrough.
- Dùng `curl --resolve`, `openssl s_client`, access/error logs, request ID và telemetry có thời gian để khoanh vùng 404, 421, 502, 503, 504, redirect loop, handshake failure và lỗi gRPC.
- Thiết kế phép thử ít xâm lấn, hạn chế dữ liệu nhạy cảm, không tự đổi DNS, TLS secrets, policies, ingress classes hoặc tạo Pod debug khi chưa được phép.
- Viết bản báo cáo phân biệt **Observed / Inferred / Unknown**, phản chứng và bước xác minh sau thay đổi được duyệt.

> **Quy tắc:** Kubernetes đã chấp nhận YAML không có nghĩa dataplane đã áp tuyến; Service có ClusterIP không có nghĩa có endpoint khỏe; TLS handshake thành công không có nghĩa HTTP/gRPC tới đúng backend.

## 1. Bài toán mở đầu: DNS đúng, Gateway có địa chỉ nhưng API vẫn 503

Giả sử khách hàng gửi:

```text
GET https://api.example.test/v1/items
Host: api.example.test
Client -> 198.51.100.80:443
Result: HTTP 503 Service Unavailable
```

Cụm Kubernetes có một Gateway `public-gw` và một HTTPRoute `catalog-route` trỏ tới Service `catalog-api`. Người vận hành thấy YAML tạo thành công và địa chỉ LB tồn tại, nên kết luận “chắc là Pod quá tải” hoặc tăng replicas.

Có ít nhất mười khả năng cần tách:

1. DNS đang trỏ đến **LB cũ** hoặc nhiều địa chỉ với cấu hình không đồng nhất.
2. External LB TCP/443 không forward tới **Gateway listener** mong muốn.
3. Client SNI/HTTP Host không match hostname của listener/route.
4. `HTTPRoute.parentRefs` sai Gateway/sectionName/namespace hoặc không được `allowedRoutes` chấp nhận.
5. Controller chưa reconcile `generation` hiện tại hoặc không lập trình dataplane, dù object có trong API.
6. Match path sai do `Exact`/`PathPrefix`, rewrite, case, query path hoặc controller behavior.
7. `backendRefs` dùng sai Service name/namespace/port, hoặc tham chiếu cross-namespace chưa được cấp `ReferenceGrant`.
8. Service selector không chọn Pod, hoặc EndpointSlice có **zero ready endpoints**.
9. Backend có endpoint nhưng app chỉ listen loopback, sai `targetPort`, Pod/sidecar mTLS hay NetworkPolicy chặn.
10. Gateway chọn TLS termination upstream HTTPS sai SNI/trust chain hoặc upstream idle/connection timeout.
11. Một route khác có precedence cao hơn, hoặc một chính sách listener/route/filter chủ đích trả 503.
12. HTTP 503 do ứng dụng backend trả, không phải Gateway tự sinh.

**Chưa được phép** sửa replica count hoặc thêm route cho tới khi biết **ai trả 503, tuyến nào đã match, upstream nào được chọn và có phản hồi từ Pod không**.

### 1.1. Phân biệt tên thành phần và bằng chứng

| Câu nghe quen | Nó chứng minh được gì? | Chưa chứng minh được gì? |
|---|---|---|
| “Ingress có ADDRESS” | Status có địa chỉ được báo | DNS, listener, routes và backend đã khỏe |
| “Gateway Accepted=True” | Controller chấp nhận object theo điều kiện đó | Programmed data plane, backend reachable, TLS OK |
| “HTTPRoute tồn tại” | Kubernetes lưu resource | Parent accepted, refs resolved, route có traffic |
| “Service có ClusterIP” | API đã cấp virtual Service IP | EndpointSlice có endpoint ready |
| “Pod Running” | Pod đang chạy ở mức phase | Readiness, port listening, app health |
| “Có certificate secret” | Secret object tồn tại | SNI, SAN, key/cert, trust/termination đúng |
| “curl được 503” | Có HTTP response từ một hop | Chính hop nào tạo 503 và vì sao |

## 2. Bản đồ datapath và bốn ranh giới chẩn đoán

### 2.1. Luồng truy cập tổng quát

```mermaid
flowchart LR
  C["Client<br/>DNS / SNI / Host"] --> DNS["DNS A/AAAA<br/>endpoint selection"]
  DNS --> LB["External LB / Firewall<br/>VIP:443"]
  LB --> GW["Ingress Controller hoặc<br/>Gateway listener"]
  GW --> R["Ingress rule / HTTPRoute<br/>hostname + path + filters"]
  R --> S["Kubernetes Service<br/>port -> targetPort"]
  S --> E["EndpointSlice<br/>ready addresses"]
  E --> P["Pod / sidecar / app<br/>listen + TLS/HTTP"]
  P -. "Reply / logs / request ID" .-> GW
```

Đây là mô hình **logical routing**. Kubernetes Service có thể được triển khai bằng iptables, IPVS, eBPF, proxy trực tiếp tới endpoint hoặc cơ chế khác; không mặc định mỗi packet thật đi qua một hop “ClusterIP” vật lý. Gateway có thể chạy trong Pod, trên node, bên ngoài cụm hoặc được triển khai thông qua một dịch vụ quản lý. External LB có thể terminate TLS, TCP passthrough hoặc re-encrypt. Không mặc định cấu trúc của mọi controller giống nhau.

### 2.2. Bốn ranh giới giúp thu hẹp nhanh

1. **Trước controller:** DNS, client route, IPv4/IPv6, external LB, firewall, TCP/TLS listener.
2. **Tại controller/Gateway:** hostname, SNI, route acceptance, path matching, rewrite/redirect, TLS certificate, policy.
3. **Từ controller tới backend:** backendRefs/Ingress service ref, Service port/targetPort, EndpointSlice, CNI/NetworkPolicy, mTLS/upstream TLS.
4. **Bên trong ứng dụng:** Pod listener, readiness, request handling, HTTP/gRPC status, dependency/downstream timeout.

Một request có thể thất bại ở hai ranh giới đồng thời. Hãy ghi **observed tại hop nào** thay vì dùng một HTTP code làm nguyên nhân.

### 2.3. Flow trước và sau proxy là hai TCP/TLS connections

```text
Client ── TCP/TLS leg A ──> Gateway
Gateway ── TCP hoặc TLS leg B ──> Pod/backend
```

Leg A và B có **IP/port, TCP sequence/ACK, RTT, TLS identities và timeout khác nhau**. Client TLS handshake OK chỉ chứng minh leg A tới endpoint đã trả TLS, không bảo đảm leg B có TCP listener hoặc certificate upstream hợp lệ. Một HTTP 502/504 có thể phát sinh khi Gateway không nói chuyện được với backend.

## 3. Inventory không thay đổi trạng thái: cluster nào, namespace nào, controller nào?

### 3.1. Đừng bắt đầu bằng sửa manifest

Các lệnh trong chương dùng `kubectl` dưới quyền RBAC đã được cho phép; `get`/`describe`/`logs` là thao tác đọc nhưng vẫn có thể tiết lộ topology, metadata hoặc payload lỗi. Không chạy `apply`, `patch`, `edit`, `rollout restart`, `delete`, `scale` hay tạo Pod debug để “kiểm tra nhanh” khi chưa có approval.

```bash
# Xác định cluster context đang được dùng.
kubectl config current-context

# Các Ingress trong những namespaces được cấp quyền quan sát.
kubectl get ingress -A -o wide

# Class và controller name, nếu Ingress API/permissions có sẵn.
kubectl get ingressclass -o wide

# Gateway API CRDs/các resource nếu cluster có triển khai.
kubectl api-resources | grep -E 'gatewayclasses|gateways|httproutes|grpcroutes|tlsroutes'
kubectl get gatewayclass
kubectl get gateway -A -o wide
kubectl get httproute -A
```

Nếu `kubectl get gateway` trả “the server doesn't have a resource type ...”, **không kết luận cluster không có lối vào HTTP**: có thể dùng Ingress, vendor CRDs hoặc Gateway API CRDs chưa được cài. Nếu `Forbidden`, đó là **RBAC visibility limit**, không chứng minh tài nguyên không tồn tại. Không tự cài Gateway API CRDs để chạy theo bài.

### 3.2. Xác định đúng đối tượng của request

Ghi:

```text
Cluster/context : production-east (ví dụ)
Namespace       : edge / shop
Public hostname : api.example.test
Client IP       : IPv4 hoặc IPv6 thực
VIP/LB address  : 198.51.100.80
Entrypoint      : Ingress hoặc Gateway class/controller
Route object    : tên, namespace và generation
Service/backend : tên, namespace, port, targetPort
Trace key       : request ID, timestamp, correlation IDs
```

Một hostname có thể tồn tại trong **nhiều Ingress/HTTPRoutes** hoặc nhiều clusters. Cần xem resource nào thuộc **class/listener** đang nhận traffic và DNS trỏ cluster nào.

### 3.3. Địa chỉ status không phải bằng chứng data plane

Ingress `status.loadBalancer.ingress[]` và Gateway `status.addresses[]` có thể là IP/hostname do implementation công bố. Một số Gateway dataplanes không tự tạo Service `LoadBalancer`; địa chỉ có thể được cấp bởi external controller. So **DNS A/AAAA, LB listener và VIP thật** với status, chứ không lấy status làm bằng chứng endpoint đang phục vụ.

### 3.4. Mốc thế hệ cấu hình

Đọc `metadata.generation`, `status.conditions[].observedGeneration` (khi có) và timestamps của controller. Nếu condition `Accepted=True` thuộc **generation cũ**, nó không chứng minh spec mới đã reconcile thành công. `kubectl apply` trả success chỉ nói API đã lưu manifest; đừng thay bằng chứng status mới.

## 4. Ingress: object, IngressClass và controller phải khớp

### 4.1. Ingress là cấu hình, không phải reverse proxy được tạo tự động

Kubernetes **Ingress** mô tả HTTP/HTTPS route theo host/path và TLS trong API. **Ingress controller** mới là thành phần quan sát Ingress và lập trình proxy/load balancer thực. Không có controller quản lý đúng class, Ingress object có thể tồn tại nhưng không có datapath phục vụ.

Một manifest minh họa, **chỉ để đọc**, không áp vào cluster:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: catalog-ing
  namespace: shop
spec:
  ingressClassName: public-nginx
  tls:
    - hosts:
        - api.example.test
      secretName: api-tls
  rules:
    - host: api.example.test
      http:
        paths:
          - path: /v1
            pathType: Prefix
            backend:
              service:
                name: catalog-api
                port:
                  number: 8080
```

Tác dụng mong muốn: request host `api.example.test` và path bắt đầu theo quy tắc `Prefix` với `/v1` được route tới Service `shop/catalog-api` port **8080**. Port 8080 là **Service port**, không được tự hiểu là Pod containerPort. TLS secret `api-tls` nằm trong **cùng namespace `shop`** với Ingress theo cách dùng chuẩn của Ingress.

### 4.2. Lệnh đọc

```bash
kubectl -n shop get ingress catalog-ing -o yaml
kubectl -n shop describe ingress catalog-ing
kubectl get ingressclass public-nginx -o yaml

# Kiểm tra controller deployment/pods chỉ khi đã biết namespace/owner.
kubectl -n edge get deployments,pods -o wide
```

`kubectl describe` có thể có Events hữu ích, nhưng Events có retention/hạn tuổi, có thể đã biến mất và không chứng minh một request có đi qua controller. Không tìm thấy Pods ở `edge` không đủ kết luận controller không chạy; controller có thể ở namespace khác hoặc là managed gateway.

### 4.3. IngressClass không phải bằng tên tùy hứng

`Ingress.spec.ingressClassName` tham chiếu một **IngressClass** có `spec.controller` cho implementation. Có cơ chế default class cho Ingress không chỉ định class, nhưng không nên dựa vào default nếu cluster có nhiều controllers; class selection phụ thuộc object/controller behavior. Một Ingress của controller A có thể không được controller B phục vụ dù DNS trỏ tới LB của B.

### 4.4. Ingress rule path semantics

`networking.k8s.io/v1` quy định:

- `Exact`: match chính xác path (với chi tiết xử lý phân biệt hoa/thường theo chuẩn/implementation liên quan).
- `Prefix`: match **theo path elements** được phân tách bởi dấu `/`, không đơn giản là startsWith mọi chuỗi. Ví dụ `/foo` match `/foo` và `/foo/bar`, **không match `/foobar`**.
- `ImplementationSpecific`: ý nghĩa do IngressClass/controller quyết định, có thể khác nhau.

Khi nhiều paths match theo chuẩn, rule với path match dài hơn được ưu tiên; nếu độ dài bằng nhau, `Exact` được ưu tiên so với `Prefix`. Tuy nhiên các controller có annotations, regex/rewrite features, conflict handling và extension-specific precedence; phải đọc bản implementation thực.

### 4.5. Ingress default backend và 404

Ingress có thể định nghĩa `defaultBackend` cho traffic không match rule, hoặc controller có default backend riêng. Một HTTP 404 có thể đến từ controller default backend, backend ứng dụng hoặc lớp proxy trước controller. Phải đối chiếu **access log, upstream name, request ID và response headers** (không coi headers là bằng chứng tuyệt đối vì có thể bị rewrite).

## 5. Gateway API: GatewayClass, Gateway, listener và HTTPRoute

### 5.1. Phân biệt vai trò các resource

| Resource | Chức năng | Câu hỏi |
|---|---|---|
| **GatewayClass** | Xác định implementation/controller xử lý Gateway | Controller name có thật và được chấp nhận? |
| **Gateway** | Yêu cầu một dataplane gateway và các listeners | Listener hostname/port/protocol/TLS đang hợp lệ? |
| **HTTPRoute** | HTTP host/path/header/method matches và backend refs | Route đã attach vào Gateway/listener và trỏ đúng Service? |
| **GRPCRoute** | Route theo semantics gRPC nếu implementation hỗ trợ | Route method/service match đúng, protocol/gateway support? |
| **TLSRoute/TCPRoute** | Route transport hoặc TLS passthrough theo hỗ trợ API/implementation | Dataplane có triển khai loại route và listener phù hợp? |
| **ReferenceGrant** | Cấp quyền cross-namespace reference từ namespace nguồn sang backend/Secret ở namespace đích theo phạm vi | Ref được phép và target tồn tại? |

Không giả định mọi resource kind đều có trên mọi cluster: **Gateway API version/channel, CRDs và controller conformance** khác nhau. Một resource tồn tại trong API không đồng nghĩa controller hỗ trợ toàn bộ filters/policies của resource đó.

### 5.2. Manifest logic minh họa: Gateway listener HTTPS và HTTPRoute

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: public-gw
  namespace: edge
spec:
  gatewayClassName: shared-gw
  listeners:
    - name: https
      hostname: api.example.test
      port: 443
      protocol: HTTPS
      tls:
        mode: Terminate
        certificateRefs:
          - kind: Secret
            name: api-tls
      allowedRoutes:
        namespaces:
          from: Selector
          selector:
            matchLabels:
              gateway-access: public
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
  namespace: shop
spec:
  parentRefs:
    - name: public-gw
      namespace: edge
      sectionName: https
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v1
      backendRefs:
        - name: catalog-api
          port: 8080
```

Đây là **đoạn mô hình**, không phải lệnh triển khai. Để route từ namespace `shop` attach vào listener `edge/public-gw` với `allowedRoutes.namespaces.from: Selector`, **namespace `shop` phải có label `gateway-access=public`** theo cấu hình được duyệt. Label đó là quyền attach, không phải chứng minh route đã accepted hoặc backend reachable.

### 5.3. ParentRefs và sectionName

`HTTPRoute.spec.parentRefs` nói route muốn attach vào **Gateway nào** và tùy chọn **listener nào** qua `sectionName`. Tên `public-gw` trong namespace `edge` khác Gateway trùng tên ở namespace `shop`. Nếu `sectionName: https` nhưng Gateway listener thật tên `web-secure`, route có thể bị reject/not accepted. Không suy chỉ từ sự tồn tại của hai resources.

### 5.4. Listener và route phải có hostname intersection

Gateway listener có `hostname` (hoặc không giới hạn tùy API semantics), Route có `hostnames`. Traffic HTTP được route khi có **giao nhau giữa listener hostname, route hostnames và Host/:authority của request**, trong bối cảnh TLS SNI/cert listener khi HTTPS. Có thể có hostname wildcard với quy tắc cụ thể; không áp matching kiểu shell glob tùy tiện.

Ví dụ:

```text
Listener hostname: api.example.test
HTTPRoute hostnames: ["admin.example.test"]
Client Host: api.example.test
```

Route này không có hostname intersection phù hợp để attach/match như mong. Cần kiểm controller status/conditions và route attach được chấp nhận hay không.

### 5.5. Cross-namespace reference: hai cơ chế khác nhau

**Route namespace `shop` → parent Gateway `edge/public-gw`:** phải được **Gateway listener.allowedRoutes** cho phép; việc attach route tới Gateway khác namespace không nhất thiết cần ReferenceGrant.

**HTTPRoute `shop` → Service `payments` ở namespace `payments`:** backendRef cross-namespace thường cần **ReferenceGrant trong namespace `payments`** cho loại tham chiếu đó, ngoài việc Service/port tồn tại. Cũng vậy, TLS certificateRef cross-namespace (nếu implementation hỗ trợ) có quy tắc ReferenceGrant theo API. Không tự coi `allowedRoutes` là quyền truy cập backend cross-namespace.

### 5.6. Đọc Gateway và HTTPRoute status

```bash
kubectl get gatewayclass shared-gw -o yaml
kubectl -n edge get gateway public-gw -o yaml
kubectl -n shop get httproute catalog-route -o yaml

kubectl -n edge describe gateway public-gw
kubectl -n shop describe httproute catalog-route

# Nhãn trên namespace ảnh hưởng allowedRoutes selector:
kubectl get namespace shop --show-labels
```

Đọc `status.parents[]` của HTTPRoute theo **parentRef/controllerName**, không lấy condition của Gateway A áp cho Gateway B. Tìm `Accepted`, `ResolvedRefs`, lý do, thông báo và `observedGeneration`. Ở Gateway/GatewayClass, tìm `Accepted`/`Programmed`/listener status khi được implementation cung cấp. Condition availability và semantics phụ thuộc resource/API version; không suy một condition không có là false nếu controller không hỗ trợ hoặc chưa cập nhật.

## 6. Desired state khác thực tế đã được lập trình

### 6.1. Các trạng thái không thay thế nhau

```text
kubectl apply thành công
         |
         v
API server lưu YAML đúng schema
         |
         v
Ingress/Gateway controller quan sát generation mới
         |
         v
Controller chấp nhận route/refs/listener theo conditions
         |
         v
Dataplane proxy/LB được cập nhật và available
         |
         v
Client request thật match đúng listener + route
         |
         v
Backend Service/Pod được gọi thành công
```

Đây là các bước logic, không phải mọi implementation đều có cùng event sequence. Một resource `Accepted=True` chưa đủ chứng minh `Programmed=True`, và cả hai chưa đảm bảo backend response thành công.

### 6.2. Conditions cần đối chiếu

| Dữ kiện | Câu hỏi | Bẫy |
|---|---|---|
| `metadata.generation` | Spec đang ở phiên bản nào? | Lấy condition cũ cho spec mới |
| `status.conditions[].observedGeneration` | Controller đã quan sát generation nào? | “True” nhưng là trạng thái cũ |
| GatewayClass `Accepted` | Implementation chấp nhận class không? | Không bảo đảm Gateway listener healthy |
| Gateway `Accepted/Programmed` | Gateway hợp lệ và dataplane được lập trình theo implementation? | Chưa đảm bảo Service/Pod healthy |
| Gateway `listeners[].conditions` | Listener cụ thể có conflicts/invalid refs? | Gateway tổng thể OK nhưng listener HTTPS lỗi |
| HTTPRoute `status.parents[].conditions` | Parent listener accept route và refs resolved? | Route attach khác parent hoặc sai controller |
| Ingress `status.loadBalancer` | Có địa chỉ do controller ghi? | Không bảo đảm DNS/LB health hay route match |

Các tên conditions bên trên là **khung chẩn đoán phổ biến của Gateway API**, phải đọc schema/status thực của version/implementation. Không tạo JSONPath script phụ thuộc cứng trường status không có; đọc YAML/describe trước.

### 6.3. Triệu chứng từ trạng thái

- `Accepted=False` với lý do không được attach: kiểm `parentRefs`, `allowedRoutes`, listener `sectionName`, namespace/hostname.
- `ResolvedRefs=False`: kiểm backend Service/port, ReferenceGrant, Secret ref, kind và namespace.
- `Programmed=False`/`Unknown`: kiểm Gateway controller/dataplane reconciler, LB resources, logs và observedGeneration.
- `Accepted=True` và `ResolvedRefs=True` nhưng 503: kiểm actual dataplane, EndpointSlices/readiness, backend TLS/NetworkPolicy hoặc HTTP 503 do app.
- `status.addresses` có nhưng DNS chưa cập nhật: kiểm DNS TTL, ingress VIP/LB propagation và client resolver cache, không đổ lỗi route.

**Một condition “True” là bằng chứng có phạm vi**, không phải chứng nhận toàn bộ dịch vụ.

## 7. Host, path, method, headers và precedence

### 7.1. Chọn đúng request để kiểm

Lưu actual request:

```text
scheme          = https
destination IP  = 198.51.100.80
TCP destination = 443
TLS SNI         = api.example.test
HTTP Host       = api.example.test
HTTP/2 :authority = api.example.test (nếu HTTP/2)
method          = GET
path            = /v1/items
query           = ?region=apac
headers         = các headers ảnh hưởng match (chỉ các trường không nhạy cảm)
```

Trong HTTPRoute, route rules có thể match **path, headers, method, query parameters** theo schema/implementation. Đọc đủ điều kiện: đúng Host nhưng path hoặc method không match vẫn có thể nhận 404/405 từ lớp khác.

### 7.2. PathPrefix không phải string prefix tùy tiện

Đối với path-prefix semantics theo API, `/shop` match `/shop` và `/shop/cart`, **không tự match `/shopping`** chỉ vì chuỗi bắt đầu bằng “/shop”. Với Ingress `Prefix` và HTTPRoute `PathPrefix`, nên dùng test **đúng boundary của path segments**. Với wildcard, regex hay annotations của vendor, phải đọc docs/behavior của controller có thật.

### 7.3. Exact/Prefix và độ ưu tiên

Ingress v1 có logic lựa chọn path lâu hơn và `Exact` ưu tiên khi độ dài bằng nhau theo chuẩn. Gateway API có rules xác định precedence của host/path/method/header/query và khi có nhiều matching routes; **không đơn giản là “object tạo trước thắng” hoặc “route có tên alphabet nhỏ thắng”**. Khi gặp chồng lấn, đọc thứ tự ưu tiên được tài liệu Gateway API/implementation áp dụng, creation timestamp nếu phù hợp và controller logs; một vendor có thể có policy riêng cho conflict reporting.

### 7.4. Rewrite và redirect có thể đổi URL backend nhìn thấy

Các chức năng thường gặp:

- Ingress annotations để rewrite target hoặc redirect, **controller-specific**.
- HTTPRoute filters như `URLRewrite`, `RequestRedirect` hoặc `RequestHeaderModifier` **theo Gateway API/controller support**.
- Upstream application/proxy redirect theo `Host`/scheme hoặc `X-Forwarded-Proto`.

Một client GET `/v1/items` có thể bị rewrite thành backend path `/items`. Nếu backend mong `/v1/items`, bạn có thể nhận **404 từ app** dù route match thành công. Không thêm duplicate route trước khi kiểm **upstream URI** trong access logs.

### 7.5. Redirect loop và scheme

```text
Client https://api.example.test/
    |
External LB terminates TLS -> HTTP tới Gateway
    |
Gateway/app tưởng scheme=http, trả 301 https://...
    |
Client HTTPS lại, loop lặp
```

Không mặc định mọi 301/308 loop do Ingress annotation; có thể do forwarded scheme trust, external LB TLS offload, app canonical URL hoặc HTTPRoute redirect filter. Đọc Location header, X-Forwarded-* trust chain và TLS termination points. Không thêm/sửa `X-Forwarded-Proto` bừa vì có thể tạo spoofing/security issue.

## 8. Service và EndpointSlice: route đúng vẫn có thể không có backend khỏe

### 8.1. Hai cổng khác nhau

Service chọn Pod endpoints, thường có:

- `Service.spec.ports[].port`: port mà route/Ingress tham chiếu.
- `Service.spec.ports[].targetPort`: cổng ở Pod (số hoặc tên).
- `Service.spec.selector`: label selector để tìm Pods (với Service có selector).
- EndpointSlice: địa chỉ IP và port cụ thể của backend endpoints và conditions.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: shop
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 8080
      targetPort: web
      protocol: TCP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.test/catalog-api:stable
          ports:
            - name: web
              containerPort: 9000
              protocol: TCP
```

Đây là **manifest mô phỏng, không triển khai**. HTTPRoute/Ingress trỏ tới **Service port 8080**, Service chuyển tới Pod port **9000** được đặt tên `web`. Nếu route backendRef port `9000` nhưng Service chỉ khai `8080`, tham chiếu có thể không hợp lệ hoặc không tìm được port mong muốn.

### 8.2. Đọc đúng bộ ba Service–EndpointSlice–Pod

```bash
kubectl -n shop get service catalog-api -o yaml
kubectl -n shop describe service catalog-api

# EndpointSlice được đánh dấu tên Service trong cùng namespace.
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=catalog-api -o yaml

kubectl -n shop get pods -l app=catalog-api -o wide
kubectl -n shop describe pod catalog-api-example
```

Tên Pod `catalog-api-example` chỉ minh họa, phải thay bằng Pod có thật. Xem EndpointSlice thực, không lấy chỉ `kubectl get endpoints` để suy đầy đủ readiness/topology trên cụm lớn; legacy Endpoints có giới hạn/khác semantics và EndpointSlice mới là nguồn hữu ích hơn khi chẩn đoán.

### 8.3. Selector, readiness và EndpointSlice conditions

Nếu Service selector là `app=catalog-api`, còn Pod có `app=catalog-v2`, Service sẽ không chọn Pod dù Pods Running. Pod **Ready=False** do readinessProbe fail cũng có thể không được dataplane chọn như ready backend. EndpointSlice có các conditions như `ready`, `serving` và `terminating` (theo API/feature/implementation), hữu ích để phân biệt Pod đang shutdown với endpoint sẵn sàng phục vụ.

**Không suy mọi EndpointSlice có ready=false đều bị mọi controller loại bỏ như nhau**: một số proxy/implementation có behavior đặc biệt khi không còn ready endpoints, hoặc dùng serving/terminating cho draining. Phải kiểm implementation và backend pick logs.

### 8.4. Readiness không đồng nghĩa app luôn khỏe

ReadinessProbe chỉ đo điều được cấu hình; một Pod Ready có thể vẫn trả HTTP 500, chậm database, đầy connection pool hoặc sai route path. Ngược lại probe lỗi do network/port/scheme mismatch có thể khiến Pod bị đánh unready dù app xử lý một endpoint khác bình thường.

Đọc:

```bash
kubectl -n shop get deployment catalog-api -o yaml
kubectl -n shop get pods -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[*].ready,PHASE:.status.phase,PODIP:.status.podIP
kubectl -n shop describe deployment catalog-api
```

Nếu custom-columns field list không được shell/kubectl version hỗ trợ như mong muốn, dùng `-o wide`/`-o yaml`. Không tăng replicas trước khi biết readiness và actual endpoint selection.

### 8.5. Service không có selector

Một số Service có thể được quản lý EndpointSlice thủ công hoặc trỏ ra external backend qua các cơ chế phù hợp; không mặc định `spec.selector` luôn tồn tại. Nếu Service thiếu selector, cần đọc EndpointSlice owner/labels và controller quản lý, thay vì nói “Service hỏng vì không có selector”.

## 9. Backend connectivity: Service đã có endpoints nhưng Gateway vẫn 502/504

### 9.1. Kiểm ứng dụng có listen đúng đích

EndpointSlice có Pod IP `10.42.1.20` port `9000`, nhưng container process có thể:

- Chỉ listen `127.0.0.1:9000` thay vì Pod IP.
- Listen TCP/9001 do config drift.
- Đóng connection sau idle vì pool/timeout.
- Bị mTLS sidecar/NetworkPolicy chặn một chiều.
- Bị thiếu route về source của Gateway/sidecar.
- Nhận request rồi trả lỗi HTTP/2/gRPC, không phải TCP connect failure.

Đọc Pod logs/listener telemetry qua phương thức được phép; **EndpointSlice tồn tại không chứng minh TCP handshake được thiết lập**.

### 9.2. CNI, NetworkPolicy và host firewall

```bash
kubectl -n shop get networkpolicy -o yaml
kubectl -n edge get networkpolicy -o yaml

# Tìm node/IP nơi Pod chạy nếu đã có quyền.
kubectl -n shop get pods -l app=catalog-api -o wide
```

NetworkPolicy **ingress** của backend có thể không cho traffic từ namespace Gateway, Pod selector/namespace selector sai hoặc policy trên Gateway egress chặn. Không mặc định Kubernetes NetworkPolicy chặn traffic nếu cluster **không có CNI thực thi policy**; cũng không khẳng định một object policy tồn tại là đã match packet. Một số CNI dùng eBPF, datapath không hiển thị trong iptables thường.

### 9.3. DNS/backend đích không phải luôn Service ClusterIP

Gateway controller có thể load-balance trực tiếp tới Pod endpoints thay vì thực hiện TCP connect tới ClusterIP. Trong logs có thể thấy upstream Pod IP:port, không phải Service VIP. Khi quan sát packet, phải xác định **controller implementation chọn endpoint thế nào**, có SNAT/sidecar/tunnel hay không.

### 9.4. 502 khác 503 khác 504 nhưng không có mã tuyệt đối

- **502 Bad Gateway:** thường gợi ý proxy/upstream connection, reset, TLS handshake, invalid response.
- **503 Service Unavailable:** thường gợi ý route/backend không available, no healthy endpoints, chính sách hoặc app chủ động trả 503.
- **504 Gateway Timeout:** thường gợi ý proxy chờ upstream quá thời gian.

**Không dùng những mã này làm định vị chắc chắn.** Vendor/controller, custom error pages và application có thể trả cùng mã với lý do khác. Đọc controller access/error logs với `upstream_addr`/`upstream_status`/response flags hoặc các trường tương đương **nếu implementation hỗ trợ**.

## 10. TLS có thể kết thúc ở nhiều chặng khác nhau

### 10.1. Bốn mô hình phải phân biệt

```text
A. Client -- TLS --> Ingress/Gateway -- HTTP --> Pod
B. Client -- TLS --> Ingress/Gateway -- TLS --> Pod
C. Client -- TLS passthrough --> Pod (Gateway chỉ dựa SNI/transport)
D. Client -- TLS --> External LB -- HTTP/TLS --> Gateway -- HTTP/TLS --> Pod
```

Ở (A), Gateway cung cấp certificate public và backend HTTP không cần public cert. Ở (B), Gateway **thêm một TLS client connection** đến backend, nên có trust, SNI và protocol riêng. Ở (C), Gateway không terminate client TLS, có thể route theo SNI ở mức TLS nếu implementation hỗ trợ; không thể dùng HTTP path matching trên nội dung đang mã hóa mà chưa terminate. Ở (D), client thấy certificate của **external LB** trước, không nhất thiết Secret trong cluster.

### 10.2. Bảng dữ kiện tối thiểu cho mỗi TLS leg

| Trường | Frontend TLS | Upstream TLS nếu có |
|---|---|---|
| Destination | LB/Gateway VIP:443 | Backend Service/Pod IP:port |
| TLS client | Browser/curl/client SDK | Proxy/controller/sidecar |
| TLS server | LB hoặc Gateway | Backend/sidecar |
| SNI | Client gửi hostname public | Gateway chọn backend SNI riêng |
| Certificate | Secret/LB cert đang trình bày | Backend cert và SAN/trust chain |
| ALPN | HTTP/1.1, h2, v.v. | HTTP/1.1, h2, gRPC tùy config |
| mTLS | Client certificate nếu yêu cầu | Gateway/sidecar identity và peer trust |
| Logs | TLS errors ở edge | Upstream handshake/transport errors |

Không suy frontend `https://` đồng nghĩa upstream cũng HTTPS, hoặc upstream mTLS được cấp chỉ vì client có cert public hợp lệ.

### 10.3. SNI khác HTTP Host/:authority

- **TLS SNI** gửi trong ClientHello (thường trước HTTP).
- **HTTP/1.1 Host** gửi trong request sau khi TLS đã hoàn thành.
- **HTTP/2 `:authority`** là authority metadata ở HTTP/2.

Chúng thường cùng hostname, nhưng có thể khác khi client dùng IP, proxy, redirect, rewrite hoặc test sai cách. Gateway listener certificate selection có thể dựa trên SNI, còn HTTPRoute selection dựa HTTP hostname. Một lệnh `curl -H 'Host: api.example.test' https://198.51.100.80` không bảo đảm SNI là `api.example.test`; hãy dùng `--resolve` để giữ URL hostname đúng.

### 10.4. Gateway TLS secret và CertificateRefs

Với Gateway HTTPS listener `tls.mode=Terminate`, `certificateRefs` thường trỏ tới Kubernetes Secret TLS trong **namespace Gateway**, trừ khi loại ref cross-namespace được API/implementation hỗ trợ và có ReferenceGrant phù hợp. Secret phải có dữ liệu cert/key hợp lệ với điều kiện controller, và certificate chain phải match hostname khách truy cập.

Với Ingress `spec.tls[].secretName`, Secret nằm trong **namespace Ingress**. Không tự copy Secret sang namespace khác hoặc in private key vào log để “xem cert”.

### 10.5. TLSRoute passthrough và HTTPRoute không hoán đổi

TLS passthrough cần dataplane/listener hỗ trợ phân tuyến theo TLS SNI/transport; Gateway API có loại route/feature tương ứng **tùy controller và CRD version**. HTTPRoute dựa vào HTTP request path/headers thường cần TLS đã terminate ở một điểm trước nó. Không thêm HTTP path rule với kỳ vọng proxy đọc được payload HTTPS chưa giải mã.

## 11. Kiểm TLS frontend an toàn bằng curl và OpenSSL

### 11.1. Giữ đúng SNI/Host nhưng chọn VIP thử nghiệm

```bash
# IP tài liệu: thay bằng VIP thực được owner cho phép kiểm.
# --resolve chỉ ghi đè DNS trong phép thử này, giữ URL hostname
# cho Host/SNI và kiểm chứng certificate theo hostname.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/items
```

Không nên dùng `-k/--insecure` làm kết luận “TLS đã ổn”; nó bỏ qua kiểm tra certificate trust/name. Nếu có CA nội bộ được cấp phép, dùng `--cacert` với bundle phù hợp thay vì tắt validation. `--resolve` **không chứng minh DNS của người dùng đã đúng** vì chính nó cố ý bypass resolution cho một hostname:port; phải có thử nghiệm DNS thực riêng.

### 11.2. Xem certificate/SNI/ALPN ở VIP

```bash
# Dùng servername hostname công khai để mô phỏng client TLS.
openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -showcerts \
  -verify_return_error \
  </dev/null

# Với OpenSSL có hỗ trợ, kiểm hostname trong bước verify:
openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  </dev/null
```

`-showcerts` hiển thị các certificates được peer gửi, không hiển thị private key. `-verify_return_error` báo lỗi trust chain theo trust store/flags; **hostname verification cần được yêu cầu/kiểm tra riêng** theo OpenSSL version. Nếu client dùng custom trust roots, kết quả của OpenSSL mặc định khác client thật; ghi version/trust store.

### 11.3. TLS lỗi thuộc lớp nào?

| Triệu chứng | Khả năng | Phép kiểm |
|---|---|---|
| TCP connect fail trước ClientHello | VIP/LB/firewall/route/listener | SYN/SYN-ACK, LB health |
| TLS handshake alert từ frontend | SNI, protocol/cipher, mTLS, cert/config | OpenSSL handshake, edge logs |
| Cert SAN không match | Certificate của điểm terminate không match hostname | SNI, SAN, listener TLS cert |
| Untrusted issuer/expired cert | Trust chain, thời hạn, intermediate cert | openssl verify/client trust roots |
| TLS frontend OK nhưng 502 | Upstream TCP/TLS, backend/reset | Controller upstream logs, pod endpoint |
| ALPN h2 không được thương lượng | HTTP/2/gRPC compatibility | `openssl -alpn h2,http/1.1` khi hỗ trợ, proxy config |
| mTLS client cert required | Client identity/security policy | Gateway logs, approved cert config |
| TLS passthrough route không match | SNI/cert/backend listener/route kind | Gateway listener/TLSRoute, packet evidence |

Một successful TLS handshake **không chứng minh backend HTTP route đúng**. Một HTTPS 403 nghĩa một thành phần đã trả HTTP response, không phải SYN bị silent drop trên chính connection đó.

### 11.4. Chú ý security và mTLS

Không in Kubernetes Secret data (`kubectl get secret -o yaml`) vào ticket/chat vì Base64 không bảo vệ key; không dùng `openssl pkey` trên production key để “test” nếu không có approval. Dùng **metadata certificate đã được phép** (SAN, issuer, serial, validity) từ public TLS handshake. Kiểm mTLS upstream bằng logs/config owners, không xuất client private key.

## 12. Gateway/API Route so với Ingress: cùng triệu chứng, câu hỏi khác

| Điều cần đọc | Ingress | Gateway API |
|---|---|---|
| Controller selection | `Ingress.spec.ingressClassName`/`IngressClass` | `GatewayClass.spec.controllerName` và Gateway `gatewayClassName` |
| Entrypoint port/hostname | Controller/LB config, `Ingress.spec.rules/tls` | `Gateway.spec.listeners[]` |
| Route attachment | Ingress được controller xử lý theo class | `HTTPRoute.parentRefs` + listener `allowedRoutes` |
| Host matching | `spec.rules[].host` | Listener/HTTPRoute hostnames intersection |
| Path matching | `paths[].path/pathType` | `HTTPRoute.rules[].matches[].path` |
| Backend target | Service cùng namespace với Ingress | `backendRefs`, có thể cross-namespace kèm ReferenceGrant |
| TLS frontend | Ingress `spec.tls`, Secret cùng namespace | HTTPS listener `tls.certificateRefs` |
| Route status | `Ingress.status.loadBalancer`, events/controller logs | `HTTPRoute.status.parents.conditions` |
| Listener/dataplane status | Controller-specific | `Gateway.status.listeners/conditions` |
| Rewrites/filters | Annotations/controller-specific | Gateway API filters nếu implementation hỗ trợ |

Chọn đúng **mô hình resource đang được quản lý**. Một cụm có thể chạy cả Ingress lẫn Gateway API hoặc vendor Gateway CRD. Sự xuất hiện của hai tài nguyên cùng hostname không chứng minh cả hai cùng nhận request.

## 13. Access log, error log, traces: biết ai sinh HTTP status

### 13.1. Một dòng “503” còn thiếu nhiều câu hỏi

Một log hữu ích nên có, trong giới hạn thông tin được phép:

```text
timestamp=2026-12-08T09:10:07+07:00
request_id=demo-req-42
frontend_host=api.example.test
frontend_path=/v1/items
frontend_scheme=https
route=shop/catalog-route
selected_backend=shop/catalog-api:8080
upstream_address=10.42.1.20:9000
downstream_status=503
upstream_status=503
duration_ms=88
error_reason=backend application unavailable (minh họa)
```

Đây là format mô phỏng; NGINX/Envoy/HAProxy/managed LB/controller logs **không có schema chung**. Nếu upstream_status=503 và backend logs có cùng request ID/status, có căn cứ backend trả 503. Nếu downstream 503 nhưng upstream_status trống/connection chưa mở và proxy báo no healthy upstream, có căn cứ controller tự sinh 503. Không gán chắc nguồn chỉ bằng một HTTP code.

### 13.2. Access logs có thể vắng vì request chưa tới controller

Nếu client TCP connect timeout và Gateway access logs không có request, khả năng:

- TCP SYN chưa tới proxy/LB.
- TLS handshake fail trước HTTP request, nên **HTTP access log không ghi**.
- Host/listener khác nhận traffic.
- Request bị chặn tại edge/WAF/layer-4.
- Sampling/logging disabled hoặc clock mismatch.

Vắng một dòng access log **không đồng nghĩa request không đến node**; cần LB/WFP/host capture hoặc TLS handshake metrics, cùng yêu cầu bảo vệ dữ liệu.

### 13.3. Logs Kubernetes chỉ khi đã tìm đúng dataplane Pod

```bash
# Danh sách workload ở namespace controller đã được xác minh.
kubectl -n edge get pods -o wide

# Đọc log theo Pod/container có thật.
kubectl -n edge logs gateway-proxy-example -c proxy \
  --since=15m --timestamps --tail=200

# Đọc logs ứng dụng nếu đúng Pod/namespace.
kubectl -n shop logs catalog-api-example -c api \
  --since=15m --timestamps --tail=200
```

Các tên Pod/controller chỉ là placeholder minh họa. Managed Gateway có thể không có Pod trong namespace `edge` để `kubectl logs`; hỏi provider logs. Log có thể chứa Authorization headers, cookies, query token hoặc PII; không xuất nguyên raw logs ngoài quy trình.

### 13.4. Correlation ID qua các hop

Đặt/ghi một request ID đã được hệ thống hỗ trợ (ví dụ `X-Request-ID`), đồng bộ thời gian, source IP sau NAT và route/service labels. Một ID có thể bị Gateway **tạo lại** hoặc proxy **không forward**; phải kiểm cách các hop propagate. Không tự tin rằng cùng timestamp và URL là cùng request khi có retries/load balancing.

### 13.5. gRPC và HTTP/2

gRPC thường dùng HTTP/2, có `:authority`, `:path` chứa service/method, `grpc-status` trong trailers, deadline và metadata. HTTP 200 trên transport **không chứng minh gRPC thành công**; một call có thể trả HTTP 200 nhưng `grpc-status=14 (UNAVAILABLE)` hoặc `4 (DEADLINE_EXCEEDED)`. Ngược lại proxy có thể trả HTTP 503/502 trước khi gRPC trailers tồn tại. Cần xem ingress/Gateway HTTP/2 capability, ALPN, h2/h2c upstream, gRPC-specific route/timeout và application logs.

## 14. Bảng đối chiếu mã lỗi với điểm kiểm tra tiếp theo

### 14.1. HTTP status là điểm khởi đầu, không phải root cause

| Client quan sát | Các nguyên nhân thường gặp | Bằng chứng ưu tiên |
|---|---|---|
| DNS `NXDOMAIN` hoặc no address | Sai DNS record/split DNS/TTL/zone | Resolver query/reply, authoritative records |
| TCP connect timeout | VIP/LB/firewall/route/target listener không tới | SYN/SYN-ACK tại client, LB và ingress |
| TCP `Connection refused`/RST | Không listen hoặc middlebox reset | Source của RST, listener state, LB/controller logs |
| TLS handshake alert | SNI, protocol/cipher, mTLS requirement, listener config | TLS events, `s_client`, Gateway listener conditions |
| Certificate SAN/chain error | Cert sai hostname, issuer, thời hạn, chain | SNI, SAN, presented cert, trust roots |
| HTTP **404** | Route không match, default backend, upstream app trả 404 | Matched route, upstream route/path, access logs |
| HTTP **421** | Misdirected request; authority/SNI hoặc connection reuse sai bối cảnh | HTTP/2 :authority, SNI, listener/host policies |
| HTTP **301/302/307/308** loop | TLS offload, scheme forwarding, redirect/rewrite | Location chain, X-Forwarded-Proto trust, TLS termination |
| HTTP **403** | WAF/auth/API policy/NetworkPolicy-generated response tùy layer | Response source, auth/WAF logs, request ID |
| HTTP **502** | Proxy upstream TCP/TLS reset, invalid response hoặc app-proxy issue | Controller error log, backend handshake, Pod logs |
| HTTP **503** | No ready endpoints, route/backend invalid, app unavailable, policy | EndpointSlice, route refs, proxy status/upstream logs |
| HTTP **504** | Gateway timeout tới upstream hoặc response chậm | Upstream connect/response time, app timings, retries |
| gRPC `UNAVAILABLE` | h2/ALPN/upstream transport/reset, service error | grpc-status, proxy flags, TLS/h2, backend logs |
| gRPC `DEADLINE_EXCEEDED` | Deadline từ client hoặc server/proxy timer | Deadline metadata, per-hop latencies, app logs |

**Lưu ý:** không có ánh xạ “một status code → một nguyên nhân”. Tên controller/proxy, custom error handlers và app có thể thay đổi status được trả. Chỉ “Confirmed” khi có correlation ID, source log và packet/path evidence phù hợp.

### 14.2. 404 do controller hay do backend?

Mẫu điều tra:

1. Gửi request đúng Host/path tới cùng VIP và ghi request ID.
2. Kiểm request có xuất hiện trong controller **access log** không.
3. Tìm trường matched route/upstream cluster nếu controller cung cấp.
4. Nếu không có upstream chosen, kiểm listener/host/path/method matches, IngressClass/Gateway parentRefs và default backend.
5. Nếu có upstream và Pod log ghi 404 cùng ID, kiểm backend routing hoặc rewrite.
6. Nếu 404 từ external LB/WAF trước cluster, kiểm DNS và LB routing trước Kubernetes.

Không kết luận “Gateway route không match” chỉ vì app trả 404. Ngược lại controller default backend có thể trả 404 dù Pod ứng dụng khỏe.

### 14.3. Phân biệt 503 no endpoints với 503 app

Giả thuyết **không có backend ready** dự đoán:

- Service đúng nhưng EndpointSlice không có ready endpoint phù hợp, hoặc controller báo no healthy upstream.
- Không có upstream request mới tới Pod ứng dụng đối với thử nghiệm đó.
- Gateway/Ingress logs ghi không chọn được backend/cluster trống tùy implementation.

Giả thuyết **app chủ động trả 503** dự đoán:

- Controller chọn upstream Pod IP:port thành công.
- Pod log cùng request ID trả HTTP 503.
- TCP/upstream TLS trước đó hoàn tất.

Nếu không có controller access logs hoặc telemetry không rõ, ghi **chưa xác định** thay vì nâng cấp suy luận thành kết luận.

### 14.4. 502 vs 504 ở upstream TLS

Một Gateway dùng HTTPS upstream nhưng backend chỉ nói HTTP có thể bị reset/handshake failure, đôi khi được proxy biểu diễn thành 502. Nếu backend chấp nhận TCP nhưng TLS handshake treo hoặc ứng dụng phản hồi chậm, có thể thành 504. Cần đọc **upstream transport protocol, TLS server name, CA trust, timeout stage và packet timeline**; không thay route hostname hoặc lặp retry trước khi phân biệt.

## 15. Phép thử đối chứng: DNS, SNI, Host, route và backend

### 15.1. Test matrix giữ nguyên từng biến

| Phép thử | Biến thay đổi | Điều xác minh | Điều chưa xác minh |
|---|---|---|---|
| `curl https://api.example.test/...` | Dùng DNS thực | Client resolver→LB→HTTP/TLS qua đường thực | Bị ảnh hưởng DNS cache, địa chỉ IPv4/IPv6 |
| `curl --resolve host:443:VIP https://host/...` | Override chỉ resolution | Cùng Host/SNI nhưng ép một VIP | DNS public thực đúng |
| `openssl s_client -connect VIP:443 -servername host` | Kiểm TLS frontend | Certificate/handshake của IP+SNI | HTTP path/route/backend OK |
| Đổi `/v1/items` sang `/v1/health` cùng Host/VIP | Chỉ path | Route/path hoặc app behavior khác | Các paths phải cùng backend |
| Cùng Host, đổi VIP được phê duyệt | Chỉ edge target | LB/controller đồng nhất không | External DNS caching/path |
| Test Service/Pod từ môi trường debug có quyền | Bỏ qua edge route | Một phần backend connectivity | Edge routing, client TLS, CNI path giống nhau |
| Test qua HTTP/2 và HTTP/1.1 | Protocol negotiated | H2/ALPN/HTTP behavior | gRPC business result khi chưa xem grpc-status |

**Đừng đổi Host, VIP, path và TLS validation cùng lúc**, vì khi lỗi biến mất sẽ không biết nguyên nhân. Ghi nguồn test (network/region/Pod), timestamp, request ID, IP family và certificate validation đã bật.

### 15.2. DNS thật so với VIP cụ thể

```bash
# Chỉ query hostname public; kết quả phụ thuộc resolver được dùng.
dig +short A api.example.test
dig +short AAAA api.example.test

# HTTP/TLS test qua DNS bình thường.
curl -v --max-time 10 https://api.example.test/v1/items

# Test một VIP cụ thể nhưng giữ nguyên TLS SNI và HTTP Host.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/items
```

Một hệ thống có nhiều A/AAAA records hoặc geo-DNS cần thử **đúng IP mà client lỗi thực dùng**; không tự thay production DNS. `--resolve` bỏ qua DNS của riêng phép thử này, nên thành công với VIP không bác bỏ lỗi DNS public.

### 15.3. SNI khác Host khi thử bằng IP

```text
KHÔNG TƯƠNG ĐƯƠNG:
  curl https://198.51.100.80/ -H 'Host: api.example.test'
và
  curl --resolve api.example.test:443:198.51.100.80 \
       https://api.example.test/
```

Cách đầu có URL host là IP, TLS SNI/hostname verification có thể khác; cách hai giữ hostname URL cho TLS SNI và HTTP Host, đồng thời ép đích TCP. Không tắt certificate verification để che kết quả.

### 15.4. Test backend trực tiếp là **phép thử khác tuyến**

Nếu có môi trường debug được owner cấp quyền, có thể thử từ mạng của Gateway hoặc Pod được phép để kiểm Service/Pod. Nhưng lưu ý:

- `kubectl port-forward` tạo một tunnel **không tương đương** traffic Service/LB thông thường, có thể đi qua API server/kubelet path, bỏ qua ingress/Gateway và một số chính sách mạng; không dùng nó làm bằng chứng NetworkPolicy ingress thành công.
- `kubectl exec` chạy process trong workload, có thể bị policy hạn chế, image distroless thiếu công cụ, việc gọi lệnh có thể tác động tài nguyên; chỉ trong phạm vi được cấp phép.
- Tạo Pod debug là **thay đổi cluster** và có thể cần RBAC/admission approval.
- Probe backend bằng HTTP với wrong Host/authority hoặc thiếu mTLS sẽ khác request thực từ Gateway.

Không tự “mở port” hoặc gắn debug sidecar/ephemeral container vào production chỉ để thử một 503.

### 15.5. Test paths ngắn vs dài và rewrite

Khi nghi mismatch:

```text
Host: api.example.test

GET /v1            -> 200?
GET /v1/           -> 200?
GET /v1/items      -> 200?
GET /v10/items     -> 404?
GET /v1/items/     -> 404?
GET /V1/items      -> 404?
```

Mỗi test phải có log đồng bộ từ controller và backend. Không mặc định `/v1` match `/v10`; sự khác biệt case/trailing slash có thể quan trọng ở app/route. Nếu backend nhận URI sau rewrite khác client path, ghi **cả client URI và upstream URI**.

## 16. NetworkPolicy, sidecar, mTLS và packet path sau Gateway

### 16.1. Route valid nhưng traffic không đến Pod

Một HTTPRoute `Accepted=True`/`ResolvedRefs=True` và Service có EndpointSlice ready, nhưng proxy error log báo connect timeout tới `10.42.1.20:9000`. Điều này chuyển nghi vấn sang **upstream path**:

- Gateway/Ingress Pod egress policy hoặc CNI filter.
- Backend Pod ingress NetworkPolicy.
- DNS tên Service vs trực tiếp endpoint.
- Pod listener/sidecar chỉ chấp nhận nguồn/port cụ thể.
- Pod trên node khác có overlay/MTU/routing lỗi.
- Stateful firewall, kube-proxy/eBPF Service handling hoặc conntrack.

### 16.2. NetworkPolicy selectors cần đọc cả hai hướng

```bash
kubectl -n shop get networkpolicy -o yaml
kubectl -n edge get networkpolicy -o yaml

kubectl -n shop get pods -l app=catalog-api --show-labels -o wide
kubectl -n edge get pods --show-labels -o wide
```

NetworkPolicy mặc định trong Kubernetes API là **additive allow-list model cho các Pods bị isolate theo chiều**, theo CNI implementation. Một policy có selector sai có thể không chọn backend; một namespaceSelector sai có thể không cho ingress từ Gateway. Khi Pod bị isolate, phải xét **tổng các policies** áp vào Pod, không chỉ một YAML deny/allow. NetworkPolicy không được CNI hỗ trợ thực thi thì desired object không đủ bằng chứng packet bị chặn.

### 16.3. Sidecar/mTLS còn một đường riêng

Service mesh có thể redirect inbound/outbound traffic của Pod qua sidecar, áp service identity/mTLS/AuthorizationPolicy và đặt timeout/retry của riêng nó. Gateway không có identity đúng hoặc upstream TLS mode không phù hợp có thể nhận reset/403/503, trong khi endpoint Pod vẫn Ready.

Để khoanh vùng: so controller error log, proxy sidecar access log, mTLS peer identity/SNI, policy attachments, Pod app log và TCP handshake. Đừng tự tắt mesh sidecar hoặc `STRICT` mTLS trong production để “loại trừ lỗi”.

### 16.4. Node-specific và topology-aware failures

Một request chỉ lỗi khi backend được chọn ở node B:

- EndpointSlice có endpoints phân bố nhiều nodes/zones.
- Gateway load balancing chọn endpoint theo locality/health.
- CNI overlay giữa node A và node B gặp packet loss/MTU.
- Node B có host firewall/conntrack/scheduling/resource issue.
- App ở node B không listen hoặc readiness sai.

**Phép thử phân biệt:** ghi upstream endpoint IP/node theo request ID, so success/fail giữa endpoints. Không cordon/drain/delete node hoặc scale Pods để “test” nếu chưa được owner duyệt.

## 17. Các loại TLS mismatch cần phân biệt theo từng chân kết nối

### 17.1. Frontend certificate mismatch

Client gọi `api.example.test` nhưng Gateway trả certificate SAN chỉ có `shop.example.test`. Có thể do:

- Listener hostname/certificateRef sai.
- Client SNI khác host vì test bằng IP.
- External LB đã terminate TLS và dùng cert khác Kubernetes Secret.
- Controller fallback/default cert khi không tìm thấy SNI match.
- Certificate rotation/Secret replication chưa cập nhật dataplane.

Xác minh `openssl s_client -servername` trên đúng VIP, SAN/issuer/expiry/chain và controller listener logs/status. Không in secret private key.

### 17.2. Certificate chain chưa đầy đủ hoặc CA nội bộ

Một client tin cậy CA riêng có thể thành công trong khi curl ở máy điều tra thất bại, hoặc ngược lại. Ghi **trust store** và client TLS version. Nếu certificate chain thiếu intermediate, có client tự tải intermediate và client khác không, gây triệu chứng không đồng nhất. Không thêm `-k` như fix; thay cert chain ở đúng owner sau khi xác minh.

### 17.3. mTLS frontend và upstream là hai vấn đề khác nhau

Ví dụ:

```text
Client không có cert
      -> Gateway frontend yêu cầu mTLS
      -> TLS alert trước HTTP

Client TLS thành công
      -> Gateway -> Pod HTTPS/mTLS
      -> Gateway không có cert/identity backend được tin
      -> HTTP 502/503 tới client (tùy proxy)
```

Với case đầu, request có thể không vào HTTP access log; với case hai, edge handshake/client SNI đã OK, nhưng upstream errors mới là manh mối. Đọc layer/leg thực trước khi xoay secret.

### 17.4. HTTP/2, h2c và gRPC

Client gRPC thường cần HTTP/2, ở frontend TLS thường qua ALPN `h2`. Upstream Gateway→backend có thể là **h2c** (HTTP/2 plaintext) hoặc HTTP/2 over TLS, tùy proxy config/implementation. Một Gateway terminate TLS rồi nói HTTP/1.1 upstream với gRPC server chỉ hỗ trợ HTTP/2 có thể tạo 502/UNAVAILABLE hoặc lỗi giao thức. Xác định:

- Listener protocol, ALPN frontend.
- Route/Service AppProtocol, controller annotations/policies nếu có.
- Upstream protocol/gRPC support và HTTP/2 stream resets.
- `grpc-status`, `grpc-message`, deadlines, trailers; không dùng HTTP status đơn lẻ.

Không gán một cài đặt annotation hay AppProtocol là **chuẩn bắt buộc trên mọi controller**: kiểm implementation docs/version.

### 17.5. TLS passthrough và route không nhìn thấy path

Nếu TLS không terminate ở edge, proxy không thấy URL `/v1/items` plaintext. Routing dựa vào SNI/TLS info hoặc transport, không thể debug bằng cách hỏi vì sao HTTPRoute path không match trên hop chỉ passthrough. Khi cần HTTP path-based routing, xác định **điểm thật terminate TLS** và owner policy thiết kế.

## 18. Quy trình chẩn đoán hiện trường theo 14 bước

### Bước 1 — Ghi một request tái hiện có định danh

Ghi timestamp/timezone, method/path, SNI/Host, IP family, client source, VIP, status/timeout, request ID, retry count. Không dùng một kết quả `curl -I`/HEAD nếu ứng dụng lỗi ở POST/GET có semantics khác.

### Bước 2 — Xác định DNS và external LB

Truy vấn A/AAAA thực, TTL/caching và VIP/hostname ngoài cluster. So status Ingress/Gateway và LB listener/health bằng nguồn được phép. Nếu client chưa hoàn thành TCP, không bắt đầu từ backend app logs.

### Bước 3 — Tách TCP, TLS và HTTP

- TCP SYN có đi/nhận SYN-ACK không?
- TLS SNI/cert/ALPN có thành công không?
- HTTP Host/:authority/path/method có được Gateway nhìn thấy không?
- Có upstream leg và backend response không?

Giữ nguyên từng tầng khi kết luận.

### Bước 4 — Xác định chính xác class/controller

IngressClass/Ingress controller hay GatewayClass/Gateway controller? Cluster có nhiều controllers không? DNS có trỏ đúng dataplane mà class đó quản lý không?

### Bước 5 — Đọc resource status và generation

`kubectl get/describe` trong namespaces đúng, `metadata.generation`, controller conditions/`observedGeneration`, Gateway listener `Accepted/Programmed`, HTTPRoute `status.parents[]`.

### Bước 6 — Kiểm host/listener/route binding

Gateway `parentRefs.namespace/name/sectionName` và `allowedRoutes`; listener/route hostname intersection. Với Ingress xem `ingressClassName`, `rules.host`, `pathType`.

### Bước 7 — Kiểm path, headers và rewrites

PathExact/PathPrefix, method/header/query match, filters, annotations hoặc redirect. Kiểm URI mà upstream nhận, không chỉ URI client gửi.

### Bước 8 — Kiểm backend refs và quyền namespace

Ingress Service name/port trong cùng namespace; HTTPRoute backendRefs name/port/namespace và `ReferenceGrant` nếu cross-namespace. `ResolvedRefs` condition phải ứng với generation đúng.

### Bước 9 — Kiểm Service/EndpointSlice/Pod

Selector, port→targetPort, named port, EndpointSlice ready/serving/terminating, Pod readiness, restart count, node và actual listener.

### Bước 10 — Kiểm upstream connectivity và security

Gateway egress/Pod ingress NetworkPolicy, CNI/eBPF, mesh identity/mTLS, upstream DNS/TLS SNI/trust, route/node-specific failures.

### Bước 11 — Ghép controller logs và app logs

Một request ID, timestamp và upstream address/status, response flags/timeout stage; phân biệt HTTP 503 do controller hay app. Nếu managed dataplane, lấy provider flow logs trong phạm vi được cấp.

### Bước 12 — Phép thử đối chứng ít biến

Sử dụng `curl --resolve` để ép VIP mà giữ SNI/Host, so paths hoặc VIPs có kiểm soát; TLS `s_client` đúng servername; backend test từ môi trường được phép mà ghi rõ đã **bypass edge path**.

### Bước 13 — Viết giả thuyết có thể bác bỏ

Ví dụ: “HTTPRoute không attach do namespace thiếu `gateway-access=public`”. Dự đoán `Accepted=False`/reason tương ứng ở route parent, không có route match tại Gateway; khi namespace label/allowedRoutes đúng ở môi trường kiểm thử, status đổi. Nếu route `Accepted=True` và proxy chọn upstream, phải bác bỏ giả thuyết attachment.

### Bước 14 — Chuyển đề xuất sửa đúng owner và xác minh sau thay đổi

Có thể cần sửa DNS/LB, Gateway listener, HTTPRoute, ReferenceGrant, Service port, Pod readiness, NetworkPolicy hoặc TLS secret. Chỉ owner được phép thay đúng lớp với approval/rollback, kiểm end-to-end và negative tests (host/path ngoài phạm vi vẫn không được phép). Không restart cả controller chỉ vì một HTTP 503.

## 19. Tám tình huống chẩn đoán có bằng chứng và phản chứng

### Tình huống A — IngressClass đúng tên nhưng DNS trỏ controller khác

**Triệu chứng:** Kubernetes có Ingress `shop/catalog-ing` với `ingressClassName: public-nginx`; `kubectl describe` không báo lỗi rõ. Client `https://api.example.test` nhận 404, nhưng Pod app trực tiếp có thể xử lý `/v1/items`.

**Bằng chứng ban đầu:** DNS A trả `198.51.100.80`, còn Ingress controller đang quản lý `public-nginx` được cấp một LB VIP khác. LB `198.51.100.80` thuộc ingress controller của một class khác. Một 404 ở VIP này không chứng minh Ingress `catalog-ing` đã match.

**Kiểm tra:**

```bash
kubectl -n shop get ingress catalog-ing -o yaml
kubectl get ingressclass public-nginx -o yaml
kubectl get ingress -A -o wide

# Test VIP của class được phê duyệt mà giữ Host/SNI:
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.81 \
  https://api.example.test/v1/items
```

VIP `198.51.100.81` chỉ là số minh họa; phải xác nhận VIP của owner và đường test được phép.

**Giả thuyết:** DNS public trỏ controller/LB không quản lý Ingress này.

**Phản chứng:** Nếu capture/LB logs cho thấy request thật vào controller `public-nginx` và matched route `catalog-ing`, giả thuyết “sai controller” bị bác bỏ; xem backend/path.

**Hướng xử lý:** DNS/LB/IngressClass owner xác nhận mapping và cập nhật theo change process, không tự đổi class cho mọi Ingress.

### Tình huống B — HTTPRoute không attach vì allowedRoutes selector

**Triệu chứng:** Gateway `edge/public-gw` có listener HTTPS, HTTPRoute `shop/catalog-route` tham chiếu đúng `parentRefs.namespace=edge/name=public-gw/sectionName=https`, nhưng client nhận 404 do không có route phù hợp.

**Bằng chứng:** Gateway listener chỉ cho routes từ namespaces có label `gateway-access=public`; namespace `shop` không có label đó. HTTPRoute `status.parents[]` báo `Accepted=False` với reason phù hợp.

**Kiểm tra:**

```bash
kubectl -n edge get gateway public-gw -o yaml
kubectl -n shop get httproute catalog-route -o yaml
kubectl get namespace shop --show-labels
```

**Giả thuyết:** Route bị từ chối attach vì namespace không đáp ứng allowedRoutes.

**Phản chứng:** Nếu HTTPRoute Accepted=True, observedGeneration mới nhất và proxy access log cho thấy route này được chọn, vấn đề attachment không giải thích 404; kiểm path/rewrite/backend.

**Hướng xử lý:** Gateway/namespace owner xem liệu namespace có được phép publish ra public edge hay không. Không tự thêm label `gateway-access=public` để mở quyền publish khi chưa có review an ninh.

### Tình huống C — Cross-namespace backendRef thiếu ReferenceGrant

**Triệu chứng:** HTTPRoute ở `shop` muốn forward tới Service `payments-api` ở namespace `payments`, controller báo backend reference không được giải quyết hợp lệ và request trả 503.

**Bằng chứng:** `backendRefs.namespace=payments`, Service có tồn tại nhưng namespace `payments` chưa có ReferenceGrant cho phép HTTPRoute từ `shop` tham chiếu Service phù hợp. `status.parents[].conditions` chứa `ResolvedRefs=False` hoặc thông báo controller đặc thù.

**Kiểm tra:**

```bash
kubectl -n shop get httproute catalog-route -o yaml
kubectl -n payments get service payments-api -o yaml
kubectl -n payments get referencegrant -o yaml
```

**Giả thuyết:** Cross-namespace Service reference chưa được owner namespace đích cấp quyền.

**Phản chứng:** Nếu ReferenceGrant đúng scope và ResolvedRefs=True cho generation hiện tại nhưng proxy báo upstream connect timeout, phải chuyển sang EndpointSlice/NetworkPolicy/backend path.

**Hướng xử lý:** Owner namespace `payments` cân nhắc cấp **ReferenceGrant tối thiểu** theo nhu cầu; không cấp rộng mọi namespace/kind chỉ để hết 503.

### Tình huống D — Route đúng nhưng Service targetPort sai, Pod vẫn Running

**Triệu chứng:** Client nhận 502/503. HTTPRoute `Accepted=True, ResolvedRefs=True` trỏ `catalog-api:8080`. Service selector tìm được Pods; Pods Running và Ready, nhưng Gateway logs báo `connect() refused` tới `10.42.1.20:8080`.

**Bằng chứng:** Pod ứng dụng thật listen port `9000`; Service `port:8080` và `targetPort:8080`, trong khi manifest container port là `9000`. **Không phải lúc nào `containerPort` quyết định socket thực**: phải xác minh listener qua app logs/runtime, nhưng sự khác biệt là đầu mối mạnh.

**Kiểm tra:**

```bash
kubectl -n shop get service catalog-api -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=catalog-api -o yaml
kubectl -n shop get pods -l app=catalog-api -o wide
kubectl -n shop describe deployment catalog-api
```

**Giả thuyết:** Gateway được chọn tới đúng EndpointSlice nhưng trên port mà app không listen.

**Phản chứng:** Nếu backend Pod thực listen 8080 và trả lời TCP/HTTP tại đó từ đúng Gateway path, cần xem NetworkPolicy/TLS/proxy logs; `targetPort` mismatch có thể không phải lỗi.

**Hướng xử lý:** App/Service owner đồng bộ `Service.targetPort` với listener thực, chỉ qua change process và xác minh controller endpoints sau rollout.

### Tình huống E — EndpointSlice rỗng vì readiness probe sai path

**Triệu chứng:** Sau deploy, `kubectl get pods` cho thấy 3 Pods Running, client liên tục 503. Service `catalog-api` có selector đúng nhưng EndpointSlice không có **ready endpoints**.

**Bằng chứng:** Pod descriptions cho `Readiness probe failed: HTTP probe failed with statuscode: 404`. App API thật expose `/ready`, probe được cấu hình `/healthz` không tồn tại. Controller báo no healthy upstream/no endpoints.

**Kiểm tra:**

```bash
kubectl -n shop get pods -l app=catalog-api -o wide
kubectl -n shop describe deployment catalog-api
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=catalog-api -o yaml
```

**Giả thuyết:** ReadinessProbe sai khiến endpoints bị loại khỏi tập ready.

**Phản chứng:** Nếu một endpoint ready được controller chọn và Pod log cùng request ID tự trả 503, không thể quy toàn bộ 503 cho “no endpoints”.

**Hướng xử lý:** Sửa probe target theo hợp đồng health của ứng dụng qua owner; không bỏ readinessProbe hoặc đánh Pod ready cưỡng bức chỉ để Gateway có endpoints.

### Tình huống F — SNI/certificate sai vì test bằng IP hoặc LB terminate TLS trước cluster

**Triệu chứng:** `curl https://198.51.100.80 -H 'Host: api.example.test'` báo certificate hostname mismatch; `kubectl get secret api-tls` cho thấy secret được tạo đúng namespace Gateway.

**Bằng chứng:** TLS ở VIP thực được external LB terminate, hoặc curl gửi SNI/hostname của IP chứ không phải hostname public. Certificate mà client thấy có SAN `edge.example.test`, khác Secret định kiểm.

**Kiểm tra:**

```bash
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/items

openssl s_client -connect 198.51.100.80:443 \
  -servername api.example.test -showcerts </dev/null
```

**Giả thuyết:** Điểm terminate/SNI của phép thử khác điều nhóm vận hành nghĩ, hoặc LB đang trình bày certificate sai.

**Phản chứng:** Nếu với correct SNI cert/trust/hostname đều OK mà client vẫn có HTTP 502, lỗi không còn ở frontend certificate; điều tra upstream TLS/backend.

**Hướng xử lý:** Xác định chủ sở hữu TLS termination thực (LB hay Gateway) và certificate binding; không sao chép TLS private key sang nơi khác tùy ý.

### Tình huống G — Gateway HTTPS frontend OK, upstream gRPC mất HTTP/2/mTLS

**Triệu chứng:** Browser HTTPS GET /health hoạt động; gRPC client nhận `UNAVAILABLE` hoặc DeadlineExceeded. Frontend TLS chứng nhận SNI đúng, nhưng Gateway proxy logs báo upstream protocol error hoặc handshake failure tới Pod.

**Bằng chứng:** Backend chỉ hỗ trợ HTTP/2/h2c hoặc bắt buộc mTLS từ sidecar, còn Gateway upstream config dùng HTTP/1.1/plaintext hoặc SNI/identity không hợp lệ. HTTP GET /health có thể chạy qua endpoint/protocol khác và không chứng minh gRPC leg.

**Kiểm tra:** Đọc HTTPRoute/GRPCRoute conformance và controller support, ALPN, proxy upstream error flags, Service `appProtocol` nếu có, mesh authorization/mTLS và grpc-status trailers. Dùng gRPC-specific client probe **có credentials và CA được cấp quyền**, không bật plaintext/insecure mode tùy tiện.

**Giả thuyết:** Giao thức hoặc TLS identity của upstream leg không tương thích gRPC backend.

**Phản chứng:** Nếu upstream HTTP/2/mTLS hoàn tất, Pod logs nhận gRPC method và trả grpc-status nghiệp vụ rõ ràng, đây không còn là handshake/protocol mismatch.

**Hướng xử lý:** Gateway/mesh/application owner cấu hình protocol và trust identities đúng, có kiểm thử positive/negative và rollback.

### Tình huống H — Chỉ một AZ/node trả 504 do overlay/return path

**Triệu chứng:** Cùng URL đôi khi 200, đôi khi 504; status của HTTPRoute, Gateway và Service ổn. Access log cho thấy 504 chỉ xuất hiện khi chọn Pod IP ở node `worker-b` thuộc zone khác.

**Bằng chứng:** EndpointSlice có cả Pods ở node A/B; TCP connect/upstream response latency đến node B bất thường. CNI/overlay, MTU/PMTUD, NetworkPolicy hoặc host firewall có thể làm packet/ACK chiều về mất.

**Kiểm tra:** Correlate request ID→upstream IP→node, so Pod readiness và logs, route/packet capture ở proxy node và node B nếu được cấp quyền. Xem ICMP PTB/large packets nếu chỉ response lớn thất bại. Đừng quy lỗi Pod A hay sửa route host chỉ vì số 504.

**Giả thuyết:** Connectivity giữa Gateway và endpoints ở node B không ổn định.

**Phản chứng:** Nếu Pod B luôn nhận request và trả HTTP/gRPC response đúng hạn, nhưng proxy vẫn trả 504, cần xem response path/proxy timeout/connection pool; không còn là thiếu request tới Pod.

**Hướng xử lý:** Platform/CNI/network owner xác định link/hop chính xác; không drain cả node hoặc flush conntrack khi chưa được phép.

## 20. Ma trận kiểm chứng theo tuyến, backend và TLS

Để tránh “kiểm đủ mọi lệnh” nhưng thiếu thông tin, mỗi nhóm cần một **phép thử phân biệt** với đầu ra mong đợi:

| Giả thuyết | Nếu đúng, mong đợi | Nếu sai, dấu hiệu phản chứng |
|---|---|---|
| DNS sai VIP | Client DNS resolve sang LB khác; ép VIP đúng bằng `--resolve` đổi kết quả | DNS/route vào đúng dataplane và controller log nhận request |
| IngressClass không có controller | Status/events/controller logs không reconcile hoặc route chỉ ở API | Controller đúng class có log request/matched route |
| HTTPRoute không attach | Parent `Accepted=False`/reason, listener/namespace mismatch | `Accepted=True` generation mới và access log route được chọn |
| Cross-namespace ref invalid | `ResolvedRefs=False`/ReferenceGrant thiếu hoặc sai scope | Ref được resolve và upstream selected |
| Path không match | Controller default 404, matched route/upstream absent | Backend log nhận request cùng ID và URI |
| Rewrite sai URI | Gateway logs upstream path khác app expect, app trả 404 | App nhận URI đúng và tự báo lỗi khác |
| Service không có endpoint ready | EndpointSlice ready rỗng, proxy no healthy upstream | Endpoint được chọn và app log có request |
| targetPort sai | Upstream connect refused/timeout ở port không listen | TCP connect/upstream HTTP thành công trên cùng port |
| Backend NetworkPolicy/CNI deny | Gateway→Pod SYN mất/drop trong policy observability | TCP reaches backend, app responds |
| TLS frontend cert sai | Correct SNI gặp SAN/trust/expiry failure trước HTTP | TLS verified OK, lỗi sau HTTP start |
| TLS upstream/mTLS sai | Client→Gateway TLS OK; Gateway→backend TLS error | Backend TLS/mTLS OK, Pod nhận HTTP/gRPC |
| gRPC protocol mismatch | ALPN/upstream HTTP/2 error, missing grpc trailers | HTTP/2/gRPC trailers có business error |
| Node-specific path | Failure gắn upstream Pod/node/zone, drops/timing | Cùng Pod/node trả đều nhưng lỗi gắn request type |
| App tự trả 503 | Upstream status=503 và Pod log cùng ID | Gateway tự tạo 503 vì no backend |
| HTTP 504 vì backend chậm | Pod nhận request và xử lý lâu hơn proxy timeout | Request chưa từng đến backend hoặc bị chặn trước Pod |

Bảng chỉ là định hướng. Không dùng một câu “có thể” thay logs/timestamps thực, và không suy các error codes được tất cả controllers trả giống nhau.

## 21. Biên bản incident mẫu và phạm vi bằng chứng

Các IP, tên object và log fields dưới đây chỉ để đào tạo:

```text
INCIDENT ID          : K8S-EDGE-DEMO-011
Module/service       : NETWORK_TROUBLESHOOTING / catalog API
Time window          : 2026-12-08 09:10–09:35 ICT (+07:00)
Cluster/context      : production-east (minh họa)
Client request       : GET https://api.example.test/v1/items
Client IPv4          : 10.10.1.15
DNS result           : api.example.test -> 198.51.100.80
VIP/LB listener      : 198.51.100.80:443, TCP listener được xác minh
TLS frontend         : SNI api.example.test, cert SAN hợp lệ, h2 hoặc http/1.1
Kubernetes entry     : Gateway API / class shared-gw
Gateway              : edge/public-gw, listener https:443
Gateway generation   : Đối chiếu observedGeneration mới nhất
HTTPRoute            : shop/catalog-route, parent edge/public-gw#https
Route conditions     : Accepted=True, ResolvedRefs=True (cùng generation)
Actual route match   : Host api.example.test, PathPrefix /v1
Backend reference    : shop/catalog-api Service port 8080
Backend targetPort   : web -> 9000 (theo Service/EndpointSlice)
EndpointSlice        : 2 ready endpoints, ghi IP:port/nodes
Upstream selected    : 10.42.1.20:9000
Network policies     : Đã đọc cả Gateway egress/backend ingress
mTLS/upstream TLS    : Có/không, SNI/CA/ALPN thực cần xác nhận
Client outcome       : HTTP 504
Controller log       : request_id demo-req-42, upstream timeout
Backend log          : Chưa có request_id trong khoảng đo
PCAP validity        : Chưa bắt 2 phía; không kết luận packet bị drop
Observed             : Route accepted, backend selected, upstream timeout
Inferred             : Lỗi ở Gateway->backend path hoặc timeout stage
Unknown              : Packet đến backend chưa, NetworkPolicy/CNI có drop?
Next discriminator   : Proxy + Pod-side connection logs/short PCAP đúng flow
Not performed        : Không scale/restart controller hoặc chỉnh policies
Change owner         : Gateway owner + backend/platform network team
Post-fix verification: TCP/TLS/HTTP/gRPC success, 5xx rate, negative tests
Privacy              : Chỉ dùng metadata request ID, hạn chế secrets/PII
```

### 21.1. Ba mức phát biểu

- **Observed:** “HTTPRoute báo Accepted=True, ResolvedRefs=True theo observedGeneration hiện tại; proxy chọn upstream `10.42.1.20:9000` và ghi connect timeout.”
- **Inferred:** “Routing layer được chấp nhận; có khả năng lỗi Gateway→backend connectivity hoặc upstream timeout, chưa đủ căn cứ chọn NetworkPolicy/CNI/Pod.”
- **Confirmed:** “Có deny event đúng flow tại CNI cùng timestamps, proxy-side SYN không tới Pod-side capture hợp lệ và thay đổi policy được phê duyệt khôi phục request.” Chỉ tuyên bố confirmed khi bằng chứng độc lập đủ mạnh.

### 21.2. Thông tin bắt buộc để bàn giao owner

```text
[ ] Hostname, path/method, SNI/Host/:authority, source, VIP, IP family
[ ] DNS records/TTL/cache, external LB listener/health
[ ] IngressClass hoặc GatewayClass và controller owner/version
[ ] Ingress rule hoặc Gateway listener + HTTPRoute parentRefs/allowedRoutes
[ ] Controller conditions + observedGeneration/parentRef/controllerName
[ ] Backend name/namespace/port, cross-ns ReferenceGrant nếu có
[ ] Service selector, port/targetPort, EndpointSlice addresses/conditions
[ ] Pod readiness, real listener, sidecar/mTLS/NetworkPolicy/CNI
[ ] Frontend và upstream TLS: cert/SNI/SAN/trust/ALPN/mTLS
[ ] Downstream status, upstream status, route/upstream IDs, timings
[ ] Client/proxy/Pod logs và capture có timestamp/flow/scope rõ
[ ] Observed / Inferred / Unknown, phản chứng và next experiment
[ ] Change owner, approval/rollback và E2E positive/negative tests
[ ] Bảo vệ Secrets, auth headers, raw logs và dữ liệu cá nhân
```

### 21.3. Giới hạn lưu log và packet capture

- `kubectl get secret -o yaml` thường trả Base64-encoded values: **Base64 không phải mã hóa bảo mật**. Không dán TLS private key hoặc service-account token vào ticket.
- Access logs có thể chứa cookie, bearer Authorization, URL query tokens, client IP hoặc nội dung nghiệp vụ; lọc/ẩn theo policy.
- PCAP đầy đủ có thể chứa plaintext nếu TLS terminate ở proxy trước điểm bắt; sử dụng capture headers/khung thời gian tối thiểu.
- `kubectl get -A` trong nhiều namespaces có thể vượt phạm vi RBAC hoặc chia sẻ topology rộng; khi đã biết namespace mục tiêu, dùng `-n namespace`.
- Không tạo traffic load lớn bằng công cụ stress để kiểm một 503. Phép thử nên có tốc độ và số lượng request được cấp phép.

## 22. Những ngộ nhận cần loại bỏ

- **“Ingress tồn tại nghĩa controller đang chạy.”** Cần class/controller và dataplane status.
- **“Ingress có ADDRESS nghĩa DNS chắc trỏ đúng.”** Cần giải DNS của client và LB thật.
- **“GatewayClass Accepted=True nghĩa mọi HTTPRoute hoạt động.”** Phải đọc Gateway/listener/route refs riêng.
- **“kubectl apply success nghĩa route Programmed.”** API saved ≠ dataplane reconciled.
- **“Accepted=True của generation cũ đủ dùng.”** Phải so `observedGeneration`.
- **“Một HTTPRoute attach Gateway ở namespace khác luôn cần ReferenceGrant.”** Attachment dùng `allowedRoutes`; backend cross-ns ref là chuyện khác.
- **“allowedRoutes cho namespace là có quyền truy cập Service ở mọi namespace.”** Backend cross-ns thường cần ReferenceGrant trong namespace đích.
- **“Gateway listener HTTPS có cert đúng nghĩa backend TLS OK.”** Upstream TLS là chân riêng.
- **“TLS Secret tồn tại là client thấy đúng cert.”** External LB có thể terminate trước Gateway; phải xem SNI/cert presented.
- **“curl HTTPS tới IP thêm Host header tương đương dùng hostname.”** TLS SNI/verification khác; dùng `--resolve`.
- **“curl -k thành công tức cert đã sửa xong.”** `-k` bỏ validation, không phải kết quả đáng tin để chấp nhận TLS.
- **“Gateway TLS passthrough vẫn match HTTP path.”** Proxy chưa terminate TLS không đọc được path plaintext.
- **“/v1 Prefix match /v10.”** PathPrefix dùng path element boundaries.
- **“Không có matched route chắc backend trả 404.”** Có thể default backend/controller 404.
- **“404 luôn do route sai.”** Ứng dụng có thể trả 404 sau rewrite.
- **“503 luôn do no endpoints.”** App/policy/Gateway có thể chủ động trả 503.
- **“504 nghĩa Pod CPU quá tải.”** Có thể upstream connect/return path/TLS timeout.
- **“Pod Running nghĩa Service endpoint Ready.”** Readiness riêng, EndpointSlice cần đọc.
- **“Service có ClusterIP là có backend.”** Selector/EndpointSlice có thể rỗng.
- **“Service port bằng containerPort.”** `port`/`targetPort`/named ports cần đối chiếu.
- **“Service luôn có selector.”** Một số Service có endpoints được quản lý riêng.
- **“EndpointSlice có địa chỉ nghĩa backend chắc accept TCP.”** Listener/NetworkPolicy/sidecar có thể lỗi.
- **“Cứ thấy HTTPRoute Accepted=True là traffic sẽ vào backend.”** Còn refs, dataplane, Service, readiness và network.
- **“Không có NetworkPolicy tức mọi traffic qua được.”** Còn CNI/mesh/host/cloud policies và app listener.
- **“Kubernetes NetworkPolicy object chắc được CNI thực thi.”** Phụ thuộc CNI support.
- **“Backend source IP là client gốc.”** NAT/proxy có thể thay IP, HTTP XFF không thay TCP tuple.
- **“Một HTTP/2 200 nghĩa gRPC success.”** Cần `grpc-status` trailers.
- **“REST healthcheck xanh nghĩa gRPC methods hoạt động.”** Giao thức, route, mTLS, backend có thể khác.
- **“Access log trống nghĩa packet chưa tới LB.”** TLS fail trước HTTP/sampling có thể không ghi access log.
- **“Client TCP established nghĩa upstream Pod có TLS tốt.”** Hai legs độc lập.
- **“Test Service bằng port-forward chứng minh Ingress/NetworkPolicy tốt.”** Port-forward bypass nhiều hop và có path khác.
- **“Không có Gateway Pod ở namespace edge nghĩa dataplane hỏng.”** Managed Gateway có thể chạy ngoài namespace/cụm.
- **“Restart controller là cách khoanh vùng nhanh.”** Thay trạng thái nhiều routes, che lỗi và gây downtime.
- **“Thay default backend để test một path vô hại.”** Có thể ảnh hưởng mọi unmatched requests.
- **“Cứ cấp ReferenceGrant rộng là sẽ hết 503.”** Có rủi ro cross-namespace access và không giải quyết sai port.
- **“Thay TLS secret bằng key dump trong ticket.”** Nguy cơ lộ private key và credential.
- **“Chỉ cần kiểm chiều request.”** Return path, CNI stateful policy và upstream retries còn quan trọng.
- **“Kubernetes có một loại Gateway chuẩn dùng chung mọi controller.”** Gateway API conformance, CRD kinds và extensions khác theo implementation.

## 23. Bài tập tự đánh giá có đáp án

### Bài tập 1 — Gateway API có resource nhưng không có route

Bạn có `Gateway edge/public-gw`, `HTTPRoute shop/catalog-route` với `parentRefs.namespace=edge`. Gateway `allowedRoutes.namespaces.from=Same`. HTTPRoute có được attach mặc định không?

**Đáp án:** Không, `Same` chỉ cho route cùng namespace với Gateway theo cấu hình listener. Route ở `shop` không tự attach vào Gateway ở `edge`. Cần owner xem xét `allowedRoutes` hợp lệ cho cross-namespace attachment; **không cần ReferenceGrant chỉ để route attach tới parent Gateway khác namespace**.

### Bài tập 2 — Cross-namespace backendRef

HTTPRoute `shop/catalog-route` tham chiếu Service `payments/payments-api:8080`. Service có thật, nhưng `ResolvedRefs=False` và không có ReferenceGrant. Bước ưu tiên?

**Đáp án:** Đọc `backendRefs.namespace/name/port` và `ReferenceGrant` trong **namespace đích `payments`**. Cross-namespace Service reference thường phải được namespace đích cho phép. Không thêm quyền rộng từ `*` namespaces chỉ để thử.

### Bài tập 3 — Accepted=True của generation cũ

`metadata.generation=8`; `status.parents[].conditions[Accepted].status=True` nhưng `observedGeneration=7`. Có được kết luận spec generation 8 được controller chấp nhận không?

**Đáp án:** Không. Condition là dữ liệu cũ theo generation 7; cần quan sát controller reconcile/status cập nhật và nguyên nhân chậm. Không restart controller hoặc coi stale True là accepted hiện hành.

### Bài tập 4 — Service port khác Pod port

HTTPRoute backendRef `port:8080`, Service `port:8080, targetPort:web`, Pod named port `web:9000`. Gateway phải kết nối Pod vào port nào nếu implementation chọn trực tiếp endpoint?

**Đáp án:** Thường tới **Pod IP:9000** qua EndpointSlice, trong khi route tham chiếu **Service port 8080**. Cần xác minh container thực listen 9000 và EndpointSlice port tương ứng; `containerPort` metadata không tự mở socket.

### Bài tập 5 — Không có ready endpoints

Service có ClusterIP và Pod Running; EndpointSlice hiện không có ready endpoint. Có được gọi backend healthy không?

**Đáp án:** Không. Kiểm selectors, Pod readinessProbe/errors, EndpointSlice `ready/serving/terminating` và controller backend selection. Pod Running không đồng nghĩa Ready hay sẵn sàng nhận traffic.

### Bài tập 6 — Hostname intersection

Gateway listener hostname `api.example.test`, HTTPRoute hostnames `admin.example.test`, client Host `api.example.test`. Điều gì cần xác minh?

**Đáp án:** Listener và route hostnames không giao nhau theo giả định; route không thể phục vụ host đó theo mong đợi. Kiểm status `Accepted`/reason, controller logs và hostnames thực; không xem backend app trước khi xác nhận route được attach/match.

### Bài tập 7 — PathPrefix

Ingress path `/shop`, `pathType=Prefix`. Request `/shopping` có mặc nhiên match không?

**Đáp án:** Không. Prefix match theo **path element boundaries**, nên `/shop` và `/shop/cart` match, nhưng `/shopping` không. Đọc controller extension/regex nếu được cấu hình, đừng mặc định startsWith string.

### Bài tập 8 — 404 từ ứng dụng sau rewrite

Client gọi `/v1/items`; Gateway chọn đúng route, rewrite thành `/items`; Pod logs trả 404 cho `/items`. Lỗi nằm ở đâu?

**Đáp án:** Route có thể match thành công nhưng rewrite hoặc backend path contract không phù hợp. Đối chiếu URI client và upstream; không kết luận controller default 404 vì Pod đã nhận và trả 404.

### Bài tập 9 — DNS bình thường vs curl --resolve

`curl --resolve api.example.test:443:198.51.100.80 https://api.example.test/` thành công, nhưng curl không có `--resolve` thất bại. Bạn biết chắc điều gì?

**Đáp án:** VIP được ép có thể phục vụ URL với đúng Host/SNI, còn DNS/địa chỉ/path khi dùng DNS thật có thể khác. `--resolve` bỏ qua DNS cho phép thử nên **chưa chứng minh DNS public đúng**; kiểm A/AAAA và resolved IP thực.

### Bài tập 10 — Test TLS bằng IP kèm Host header

`curl https://198.51.100.80/ -H 'Host: api.example.test'` báo hostname mismatch. Có thể kết luận Secret `api-tls` sai ngay không?

**Đáp án:** Chưa. URL hostname là IP nên SNI/hostname verification có thể không giống client dùng hostname. Thử `--resolve api.example.test:443:198.51.100.80`, xem certificate thực và điểm TLS terminate (LB hay Gateway).

### Bài tập 11 — Frontend TLS tốt, upstream 502

Client TLS chứng thực được `api.example.test`, HTTP 502; proxy logs có `upstream TLS handshake failed`. Có nên thay certificate frontend đầu tiên không?

**Đáp án:** Không. Frontend TLS đã hoàn tất; tập trung **upstream TLS leg**: backend SNI, CA trust, SAN, mTLS client identity, target port và listener. Giữ frontend cert trừ khi có bằng chứng độc lập.

### Bài tập 12 — TLS passthrough và HTTP path

Gateway chỉ TLS passthrough theo SNI, ứng dụng muốn match HTTP path `/v1` ở Gateway. Vì sao điều đó không phù hợp?

**Đáp án:** Với passthrough Gateway không giải mã HTTP payload, nên không thể dựa vào URL path ở hop này. Cần route theo SNI/transport được controller hỗ trợ hoặc terminate TLS tại một điểm cho phép HTTP routing theo thiết kế.

### Bài tập 13 — 503 từ ai?

Client thấy 503, Gateway log có selected_upstream `10.42.1.20:9000` và upstream_status=503, Pod log cùng request ID cũng trả 503. Có được quy “Gateway no endpoints” không?

**Đáp án:** Không. Có bằng chứng backend đã nhận và chủ động trả 503. Kiểm application/dependencies, không tăng route hoặc ReferenceGrant theo suy đoán.

### Bài tập 14 — 503 mà không có backend

Client 503; Gateway logs ghi “no healthy upstream”, EndpointSlice của Service không có ready endpoints. Giả thuyết nào mạnh?

**Đáp án:** Không có backend đủ điều kiện trong tập endpoints mà controller dùng. Kiểm Service selectors, readiness, EndpointSlice status và implementation. Chưa thể quy lỗi cụ thể vào probe nếu chưa đọc Pod events/readinessProbe.

### Bài tập 15 — HTTP 200 nhưng gRPC UNAVAILABLE

HTTP/2 connection nhận HTTP 200, gRPC trailers có `grpc-status=14`. Đó có phải gRPC thành công không?

**Đáp án:** Không. `grpc-status` quyết định gRPC call status; 14 là UNAVAILABLE. Kiểm gRPC route, backend/sidecar logs, upstream h2/h2c/TLS, deadline và reset; HTTP 200 transport không đủ.

### Bài tập 16 — NetworkPolicy không có trong namespace Gateway

Backend Pod có ingress NetworkPolicy giới hạn namespaceSelector, Gateway Pods nằm namespace `edge` chưa được phép. Route Accepted=True, EndpointSlice ready. Kết luận?

**Đáp án:** Route hợp lệ và endpoints sẵn không đảm bảo network traffic; backend ingress policy có thể drop. Đối chiếu CNI enforcement, selectors, flow log/capture đúng Gateway→Pod. Không tự xóa policy hoặc đổi labels.

### Bài tập 17 — Chỉ một node gây 504

Cùng HTTPRoute nhưng 504 chỉ khi Gateway chọn endpoint trên node B, endpoint ở node A trả 200. Bước đo có giá trị nhất?

**Đáp án:** Correlate request ID→upstream Pod IP/node, kiểm Pod B logs/readiness, route/CNI/NetworkPolicy/MTU giữa Gateway và node B, có thể capture hai phía khi được phép. Không restart cả cluster.

### Bài tập 18 — Access log trống

Một client TCP connect timeout tới VIP và không thấy dòng controller HTTP access log. Có thể nói request không tới cluster không?

**Đáp án:** Không chắc. Request có thể chưa qua TLS, bị chặn ở LB/firewall, chọn listener khác hoặc logging/sampling tắt. Đọc TCP SYN/SYN-ACK, LB logs, TLS listener events và điểm capture.

### Bài tập 19 — Kiểm bằng port-forward

`kubectl port-forward service/catalog-api 8080:8080` rồi curl thành công. Có chứng minh Gateway path/NetworkPolicy hoạt động đúng không?

**Đáp án:** Không. Port-forward tạo **đường khác** và bỏ qua nhiều hop/conditions của Gateway, LoadBalancer, normal Service routing và policy path. Dùng như tín hiệu app/backend có thể phục vụ trong điều kiện thử, không là chứng minh end-to-end.

### Bài tập 20 — Thay đổi “nhanh” nhất?

HTTPRoute `ResolvedRefs=False` vì backend Service namespace không được tham chiếu. Người vận hành định thêm ReferenceGrant cho mọi namespace và mở NetworkPolicy All-to-All. Có nên không?

**Đáp án:** Không. Cần xác minh backend namespace/port/ref và quyền truy cập được chủ đích; nếu cần ReferenceGrant, cấp từ namespace cụ thể tới resource/kind/name cần thiết theo owner. Không mở quyền/traffic rộng hơn yêu cầu. Sau thay đổi được duyệt, kiểm conditions, logs và cả negative tests ngoài phạm vi.

## 24. Checklist ngắn theo ranh giới nguyên nhân

Khi ở hiện trường chỉ có vài phút đọc chứng cứ, tập trung vào **một tuyến và một request**:

| Vị trí | Câu hỏi bắt buộc | Một nguồn dữ liệu |
|---|---|---|
| **Client/DNS** | Client dùng VIP IPv4/IPv6 nào? | DNS query + `curl -v` |
| **LB/edge TCP** | SYN/TLS có tới đúng listener? | LB flow logs, short capture |
| **TLS frontend** | SNI, SAN, CA trust, ALPN/mTLS đúng? | `openssl s_client`, edge TLS logs |
| **Class/controller** | Resource thuộc đúng IngressClass/GatewayClass? | `kubectl get ingressclass/gatewayclass` |
| **Route attach** | Parent, allowedRoutes, hostname/path match? | `get httproute -o yaml`, Ingress rules |
| **Reconciling** | Conditions có cùng observedGeneration? | Status/describe/controller logs |
| **BackendRef** | Service name/namespace/port và ReferenceGrant đúng? | Route + Service + ReferenceGrant |
| **Endpoint selection** | Có EndpointSlice ready, port Pod đúng? | `get endpointslice -o yaml` |
| **Upstream** | TCP/TLS/mTLS/NetworkPolicy thành công? | Proxy upstream logs, CNI observability |
| **Application** | Pod nhận request và trả status gì? | App logs/request ID, gRPC trailers |
| **Return path** | Response có quay lại client? | Packet capture/log 2 phía |
| **Chứng cứ** | Có biết gì, chưa biết gì, phép thử nào bác bỏ? | Incident report |

**Nếu không có quyền đọc resource hoặc capture:** ghi cụ thể RBAC/logging hạn chế và chuyển chủ sở hữu đúng lớp; không tự nâng privilege hoặc thay manifest để tạo “kết quả”.

## 25. Tổng kết quy trình

Một lần chẩn đoán có chất lượng đi từ **request thật tới đúng nguồn phát sinh response**:

```text
DNS/địa chỉ thực
       |
       v
External LB + TCP + TLS SNI/cert
       |
       v
IngressClass/Ingress Controller
   hoặc GatewayClass/Gateway listener
       |
       v
Ingress host/path hoặc HTTPRoute parent/host/path/match/filter
       |
       v
Accepted / ResolvedRefs / Programmed + observedGeneration
       |
       v
Service port -> targetPort -> EndpointSlice ready
       |
       v
Pod listener / mesh TLS / NetworkPolicy / CNI / route
       |
       v
Ứng dụng: HTTP status / gRPC trailers / business outcome
       |
       v
Bằng chứng hai chiều + phản chứng + owner + rollback
```

**Ghi nhớ:**

- Một **404** có thể là route chưa match, rewrite hoặc backend tự trả.
- Một **503** có thể là route/backend reference không hợp lệ, không có ready endpoints hoặc app tự trả.
- Một **502/504** có thể là upstream TCP/TLS, timeout, mTLS, policy hoặc app chậm.
- **TLS frontend** và **TLS upstream** là hai connections độc lập; giữ đúng SNI/Host khi thử.
- **Gateway API status** phải gắn đúng parent/controller và generation; resource tồn tại không chứng minh dataplane đã nhận cấu hình.
- **Service/EndpointSlice** phải được đối chiếu cùng Pod readiness, port, listener và network policy.
- Việc chẩn đoán tốt không cần thử sửa nhiều YAML liên tiếp. Nó cần **một giả thuyết rõ, một phép đo phân biệt, một kết luận đúng độ chắc chắn và một chủ sở hữu chịu trách nhiệm thay đổi**.

**Kết luận:** Để **khoanh vùng Ingress hoặc Gateway theo tuyến, backend và TLS**, hãy luôn kiểm thứ tự **DNS/VIP → TCP/TLS frontend → controller/listener → route acceptance và match → Service/EndpointSlice → Pod và upstream TLS/NetworkPolicy → HTTP/gRPC kết quả**; dùng logs, trạng thái theo generation và kiểm chứng hai chiều để loại trừ giả thuyết. Chỉ đề xuất thay đổi sau khi xác định đúng lớp lỗi, phạm vi, approval và rollback; **không thay cấu hình theo phỏng đoán**.







