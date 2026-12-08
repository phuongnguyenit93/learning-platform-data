# Dùng log và số liệu proxy để xác nhận điểm yêu cầu bị từ chối hoặc chuyển sai

Một dịch vụ `checkout` gọi `http://inventory.shop.svc.cluster.local:8080/api/items` rồi nhận **HTTP 403**. Nhóm mạng thấy kết nối TCP tới địa chỉ Service vẫn thiết lập và vội kết luận “ứng dụng inventory không cấp quyền”. Nhưng `403` có thể được tạo **ngay tại sidecar nguồn**, **gateway**, **waypoint**, **sidecar đích**, một external authorization service hoặc **ứng dụng inventory**. Còn với HTTP 200, request vẫn có thể đã **đi sai phiên bản backend**, sai subset, sai zone hoặc sai upstream route. Muốn trả lời “ai từ chối hoặc ai chuyển sai?”, không thể chỉ dựa vào status code và một dòng `kubectl get svc`.

Bài thuộc chương **Service mesh**, mô-đun **NETWORK_TROUBLESHOOTING**, với mục tiêu rèn kỹ thuật khoanh vùng theo bằng chứng: xác nhận triệu chứng và phạm vi, dựng các chặng thực tế, thu **access log, response flags/details, route/cluster/upstream metadata, metrics và traces** ở đúng proxy, rồi đối chiếu với log ứng dụng và cấu hình hiệu lực. Từ đó mới phân biệt lỗi **DNS/IP/routing/TCP/TLS/HTTP**, policy, mTLS hay định tuyến. Cách tiếp cận là **đo → so sánh → kiểm giả thuyết**, không tắt bảo mật hoặc đổi mesh policy theo phỏng đoán.

> **Phạm vi:** ví dụ chuyên sâu dùng **Istio/Envoy** vì Envoy phổ biến trong mesh; nguyên tắc áp dụng được cho các mesh khác nhưng lệnh, metric, response flag và control plane khác theo **sản phẩm, version, sidecar/ambient mode và cấu hình quan sát**. Một số mesh như Linkerd dùng proxy và telemetry riêng, không mặc định có Envoy admin API. Hostname, namespace, IP và request ID trong bài là minh họa. Chỉ đọc workload/proxy thuộc phạm vi được phép; access logs có thể chứa đường dẫn, principal, IP và header nhạy cảm. **Không tự bật full-body logging, tắt mTLS/authz, restart proxy hoặc sửa VirtualService** trên production.

## 1. Kết quả học tập

Sau bài, bạn có thể:

1. Vẽ đường đi request thực: **client → source proxy → mesh gateway/waypoint → destination proxy → backend application** và chiều phản hồi.
2. Phân biệt **proxy tự sinh phản hồi (local reply)** với **backend/upstream trả phản hồi**, gồm HTTP 403, 404, 429, 502, 503, 504 và gRPC status.
3. Đọc các trường Envoy access log như `%RESPONSE_CODE%`, `%RESPONSE_FLAGS%`, `%RESPONSE_CODE_DETAILS%`, `%UPSTREAM_CLUSTER%`, `%UPSTREAM_HOST%`, `%ROUTE_NAME%`, `%REQUESTED_SERVER_NAME%` và timing.
4. Xác định nguồn policy deny: Istio AuthorizationPolicy, external authorization, JWT/authentication, mTLS identity, L7 HTTP filter, gateway route hoặc ứng dụng.
5. Xác định **định tuyến sai** bằng cách so route match, VirtualService, DestinationRule/subset, xDS effective config, cluster/endpoints và backend identity, kể cả khi response = 200.
6. Dùng metrics `istio_requests_total`, latency/byte metrics nếu hiện diện, Envoy upstream counters, route/cluster counters, trace spans và log ứng dụng theo **cùng cửa sổ, cùng flow**.
7. Nhận diện khác biệt **sidecar** với **ambient ztunnel/waypoint**, TCP/TLS passthrough, gateway và trường hợp traffic bypass mesh.
8. Sử dụng `kubectl`, `istioctl proxy-status/proxy-config`, proxy logs và phép thử nhỏ có timeout để khoanh nguyên nhân mà không tự thay hạ tầng.
9. Đánh giá tính đầy đủ của instrumentation: thiếu access log, sampling, clock skew, retries/hedging, connection reuse, HTTP/2 multiplexing, NAT và redaction.
10. Lập biên bản kết luận có **mức chắc chắn**, điểm cuối request được quan sát, chủ sở hữu xử lý và phép xác minh sau thay đổi được phê duyệt.

## 2. Điều đầu tiên: HTTP status không cho biết “ai tạo ra”

Giả sử client nhận `HTTP/1.1 403 Forbidden`. Chỉ nhìn status, chưa biết phản hồi đến từ:

| Điểm có thể tạo phản hồi | Ví dụ | Dấu hiệu cần đối chiếu |
| --- | --- | --- |
| Client-side library hoặc local proxy | Yêu cầu bị ngăn trước khi vào mesh | Client error/localhost listener, source proxy log |
| **Source sidecar** | RBAC filter reject egress | Source proxy local reply/response details |
| **Ingress/egress gateway** | Host/path không match, external auth deny | Gateway access log, route name, `response_code_details` |
| **Ambient waypoint** | L7 AuthorizationPolicy reject | Waypoint log/flow, policy match và identity |
| **Destination sidecar** | L7 authz deny trước app | Destination proxy local reply, app không có request |
| **Backend app** | Inventory handler thực sự trả 403 | App request ID, destination proxy upstream response |
| **Upstream middlebox** | WAF/reverse proxy ngoài mesh trả 403 | Upstream identity/address, external gateway logs |

Không phải mọi hệ thống đều có tất cả chặng. **Nếu mesh không có sidecar nguồn hoặc L7 waypoint, đừng giả định chặng ấy tồn tại.** Việc client nhận `403` chứng minh đã có một HTTP responder trả mã đó; nó **không chứng minh ứng dụng đích đã xử lý request**.

## 3. Từ ý định của control plane tới đường đi data plane

`VirtualService`, `DestinationRule`, `AuthorizationPolicy`, `PeerAuthentication`, mesh gateway resources và Kubernetes Service/EndpointSlice mô tả **ý định cấu hình**. Proxy thực sự xử lý request dựa trên **cấu hình đã được phân phối và chấp nhận**: routes, virtual hosts, clusters, listeners, endpoints, TLS contexts, filters và policies. Một manifest đúng trong API **không tự chứng minh proxy ở node liên quan đã nhận xDS update**.

```mermaid
flowchart LR
    C["Client application"] --> SP["Source proxy<br/>sidecar / local redirect"]
    SP --> GW["Gateway / waypoint<br/>nếu đi qua"]
    GW --> DP["Destination proxy<br/>nếu có"]
    DP --> A["Backend application"]
    CP["Mesh control plane<br/>desired config + xDS"] -. "listeners/routes/clusters/endpoints" .-> SP
    CP -. "config & policy" .-> GW
    CP -. "config & policy" .-> DP
```

**Đường đi thực có thể khác sơ đồ:** source proxy có thể kết nối thẳng backend sidecar; egress gateway chỉ xuất hiện cho traffic được định tuyến qua nó; ambient có **ztunnel L4**, waypoint L7 (nếu áp dụng) chứ không có Envoy sidecar mỗi Pod. HostNetwork, bypass annotation, direct Pod IP, plaintext path và traffic ngoài mesh cần được xác minh riêng.

### 3.1. Bốn lớp bằng chứng

1. **Declared:** manifests/Kubernetes resources mô tả route/policy mong muốn.
2. **Distributed:** control plane và proxy sync/status cho thấy config đã được gửi/nhận.
3. **Programmed:** effective listener, route, cluster, endpoint, filter chain và policy ở proxy liên quan.
4. **Observed flow:** access log/counter/trace/packet/app log chứng minh request cụ thể đi qua chặng nào và kết thúc ở đâu.

Đừng nâng mức bằng chứng từ (1) thành (4) chỉ vì `kubectl apply` trước đó thành công.

## 4. Dựng sơ đồ các chặng cho từng nguồn request

| Tình huống | Đường đi có thể có | Điều dễ nhầm |
| --- | --- | --- |
| Pod sidecar → Pod sidecar | App nguồn → source Envoy → destination Envoy → app đích | Bỏ qua source proxy làm mất bằng chứng outbound deny |
| Client Internet → ingress | External LB → ingress gateway → destination proxy → app | LB có thể trả lỗi trước ingress |
| Pod → external service | Source sidecar → egress gateway (nếu policy) → external endpoint | Egress gateway không bắt buộc cho mọi egress |
| Sidecar → ambient | Envoy nguồn → ztunnel/waypoint tùy policy → backend | Mỗi chặng có telemetry khác nhau |
| Ambient cùng mesh | Source ztunnel → destination ztunnel, có thể qua waypoint | Không mặc định có L7 logs ở mọi ztunnel |
| HTTP/gRPC qua gateway | Gateway Envoy → upstream cluster → Pod/app | 503 có thể từ gateway, proxy đích hoặc app |
| TLS passthrough | SNI-based L4 routing qua gateway | Proxy không đọc được HTTP path/status khi không terminate TLS |

**Tách inbound/outbound:** access log của **source proxy outbound** và **destination proxy inbound** có thể cùng mô tả một RPC từ hai góc nhìn. Chúng không nhất thiết có cùng request ID nếu header không được truyền/được thay và không phải mọi mesh ghi cả hai. Với retry, **một request phía client có thể tạo nhiều upstream attempts** và nhiều dòng log.

## 5. Khóa tọa độ incident trước khi tra log

Một yêu cầu chẩn đoán thiếu thông tin “từ đâu tới đâu” dễ dẫn tới việc đọc nhầm proxy:

```text
Incident ID + UTC begin/end and timezone:
Cluster/context, namespace/source Pod/source node:
Destination service DNS, VIP/backend IP, port, protocol:
Client method/path/Host or :authority/SNI, request ID:
Traffic entry: Pod, external LB, ingress gateway, egress gateway:
Mesh product/version; sidecar or ambient enrollment:
Source/destination proxies actually present and ready:
Expected VirtualService route / DestinationRule subset/backend:
Observed HTTP status, gRPC status, TCP/TLS errno, elapsed:
Retry policy, upstream attempt count, connection reuse:
Source identity/principal, destination identity (redacted):
Log availability/sampling, clocks and trace context:
RBAC/host access and approved read-only probe budget:
```

Ví dụ phạm vi chính xác:

> “Từ 09:14:00–09:15:00 UTC, Pod `checkout-7f...` namespace `shop` trên node A gọi `GET /api/items` với `:authority=inventory.shop.svc.cluster.local`, TCP/8080, qua source sidecar và destination sidecar; client thấy HTTP 403 cho request ID `req-4a2`. Cần xác định proxy hay ứng dụng nào tạo 403.”

Khác với:

> “Service mesh chặn request” — chưa có nguồn, đường đi, giao thức, điểm tạo mã hay thời điểm.

## 6. Log chỉ có giá trị khi biết ghi tại chặng nào

Các kiểu log thường gặp:

| Nguồn | Loại dữ liệu | Có thể khẳng định | Chưa thể khẳng định |
| --- | --- | --- | --- |
| App client | URL, deadline, result, request ID | Client nhìn thấy gì | Proxy nào chặn |
| Source Envoy outbound access log | route/cluster/upstream selection, downstream result | Source proxy xử lý flow thế nào | Backend app đã chạy handler |
| Ingress/egress gateway access log | virtual host, route, upstream cluster, response | Gateway quyết định gì | Chặng sau có hoàn tất |
| Waypoint L7 log | request/route/authz tại waypoint | L7 behavior ở waypoint được quan sát | Traffic bypass waypoint cũng như vậy |
| Destination Envoy inbound log | local deny/upstream app response | Request có tới proxy đích không | App có commit nghiệp vụ |
| ztunnel/sidecar L4 metrics | L4 connection, identity, byte/error details tùy implementation | Transport/proxy L4 observation | HTTP status/path nếu không L7 |
| App backend log | Handler, status, request/trace ID | App đã nhận và phản hồi gì | Client đã nhận đủ response |
| External LB/WAF | External request handling | Lỗi ở trước mesh ingress | Inside mesh path nếu chưa tới |

**Không có dòng log** có ít nhất năm cách giải thích: request chưa tới chặng, access logging chưa bật, filter/sampling loại log, đang tra sai Pod/container/time, hoặc log pipeline mất dữ liệu. Vì vậy **absence of log ≠ proof packet dropped**.

## 7. Các field quan trọng trong Envoy access log

Envoy có thể ghi access log dạng text hoặc structured JSON. Một format đủ để khoanh một HTTP request (khi proxy đã cấu hình các field này) có thể chứa:

| Trường Envoy format | Ý nghĩa khi phân tích |
| --- | --- |
| `%START_TIME%` | Thời điểm yêu cầu tại proxy (thêm timezone) |
| `%REQ(X-REQUEST-ID)%` | ID correlation header nếu có/được truyền |
| `%REQ(:METHOD)%` | HTTP method |
| `%REQ(:AUTHORITY)%` | HTTP Host/authority dùng virtual-host matching |
| `%REQ(X-ENVOY-ORIGINAL-PATH?:PATH)%` | Path/original path khi rewrite (tùy support) |
| `%PROTOCOL%` | HTTP/1.1, HTTP/2... theo downstream |
| `%RESPONSE_CODE%` | Mã HTTP gửi tới downstream |
| `%GRPC_STATUS%` | gRPC status nếu command/telemetry có hỗ trợ |
| `%RESPONSE_FLAGS%` | Viết tắt phản ánh loại lỗi/condition được Envoy ghi |
| `%RESPONSE_CODE_DETAILS%` | Mô tả chi tiết nguồn tạo code; implementation/filter-specific |
| `%CONNECTION_TERMINATION_DETAILS%` | Chi tiết kết thúc downstream connection nếu có |
| `%ROUTE_NAME%` | Route đã match (có thể rỗng nếu không match) |
| `%UPSTREAM_CLUSTER%` | Cluster Envoy đã chọn |
| `%UPSTREAM_HOST%` | Endpoint upstream thực được chọn, nếu có |
| `%UPSTREAM_TRANSPORT_FAILURE_REASON%` | Lý do một số lỗi transport/TLS upstream |
| `%DOWNSTREAM_REMOTE_ADDRESS%` | Remote peer nhìn từ proxy |
| `%DOWNSTREAM_DIRECT_REMOTE_ADDRESS%` | Direct peer, hữu ích khi trusted proxy chain |
| `%REQUESTED_SERVER_NAME%` | SNI downstream nếu có |
| `%DURATION%` | Tổng thời gian downstream request (ms theo field) |
| `%RESP(X-ENVOY-UPSTREAM-SERVICE-TIME)%` | Header upstream service time nếu có, **không mặc định hiện diện/chính xác** |

Một số field, access log formatters hoặc filters có thể không có trong bản Envoy cụ thể. **Đừng giả định log mặc định của mọi Istio có đủ tất cả trường**. Nếu trường có giá trị `-`/null, ghi “không được quan sát”, không tự điền backend IP hoặc route từ mong muốn.

### 7.1. Một format JSON mẫu *để giải thích*, không tự áp dụng

```json
{
  "time": "2026-12-08T09:14:02.351Z",
  "request_id": "req-4a2",
  "method": "GET",
  "authority": "inventory.shop.svc.cluster.local",
  "path": "/api/items",
  "downstream_peer": "10.244.1.20:47112",
  "status": 403,
  "flags": "RBAC",
  "code_details": "rbac_access_denied_matched_policy[...redacted...]",
  "route": "inventory-route",
  "upstream_cluster": null,
  "upstream_host": null,
  "duration_ms": 2
}
```

**Đây là log giả định**, không phải Envoy tự động phát JSON này. `status=403` kết hợp `flags=RBAC`, `code_details` gợi ý **một local proxy authorization denial** tại proxy ghi log, *đặc biệt nếu không có upstream connection/host*. Nhưng để gọi đúng rule/policy và chặng, vẫn phải xác nhận **proxy instance, listener/filter chain, policy ownership và destination app log**; external auth filters hoặc custom local replies có thể dùng chi tiết khác.

## 8. Phân biệt local reply và upstream response bằng nhiều dấu hiệu

**Local reply:** proxy tạo HTTP/gRPC response trực tiếp (ví dụ no route, RBAC deny, timeout trước upstream, circuit breaking). **Upstream response:** một server/next proxy trả response và proxy chuyển tiếp tới client. Sự khác nhau quan trọng vì hai loại có thể cùng mang HTTP `503`.

| Dấu hiệu | Nghi local reply | Nghi upstream response |
| --- | --- | --- |
| `%RESPONSE_CODE_DETAILS%` | `route_not_found`, `rbac_access_denied...` hoặc lỗi upstream connect | `via_upstream` (khi hiện diện) |
| `%UPSTREAM_HOST%` | Trống khi chưa chọn/không mở upstream | Có endpoint được chọn |
| `%RESPONSE_FLAGS%` | `NR`, `RBAC`, `UH`, `UF`, `UT`... tùy lỗi | `-` khi upstream trả response bình thường, nhưng không tuyệt đối |
| Destination proxy/app log | Thường không thấy request nếu bị chặn trước | Có log tương ứng nếu telemetry đủ |
| Upstream connection/attempt metrics | Không có attempt hoặc attempt fail (tùy local reply) | Có ít nhất một attempt |
| Request span/trace | Kết thúc tại proxy/filter trước upstream | Có downstream/upstream/backend spans |

**Không sử dụng một trường làm phán quyết tuyệt đối.** `UPSTREAM_HOST` có thể đã được chọn nhưng connection fail và proxy tạo local `503`; log tại destination app có thể vắng vì access logging chưa bật; `flags=-` chưa chứng minh tất cả hops tốt. Kết hợp tối thiểu **source proxy log + destination proxy/backend log + route/cluster state + time/request ID**.

## 9. Response flags: định hướng, không phải bảng chẩn đoán tự động

Envoy phổ biến có một số response flags; tên/điều kiện chính xác nên được kiểm theo phiên bản Envoy đang dùng. Các ví dụ thường thấy:

| Flag | Ý nghĩa khái quát | Bước xác minh |
| --- | --- | --- |
| `NR` | **No Route Found** / không match route | Listener, virtual host, `:authority`, path, SNI, route effective |
| `RBAC` | Bị HTTP/TCP RBAC filter từ chối | Authz rules, principal/identity, metadata, proxy policy |
| `UH` | **No Healthy Upstream** | Endpoint discovery, EDS/health, subset, outlier detection |
| `UF` | **Upstream Connection Failure** | TCP connect, upstream TLS/mTLS, route/NetworkPolicy, backend listener |
| `UT` | **Upstream Request Timeout** | Route timeout, retries, backend latency, upstream progress |
| `UO` | **Upstream Overflow** | Circuit breakers/limits, pending requests/connections |
| `UC` | **Upstream Connection Termination** | Upstream FIN/RST/close, server/proxy logs |
| `URX` | Retry limit exceeded | Retry policy, attempt logs, status and upstream resets |
| `DC` | Downstream connection termination (trong các ngữ cảnh có hỗ trợ) | Client abort/reset/network, capture/timeout/trace |
| `-` | Không có response flag bất thường được ghi | **Không** đảm bảo route/backend hay nghiệp vụ đúng |

Danh sách **không đầy đủ**, flags có thể xuất hiện kết hợp, một số lỗi có `response_code_details` cụ thể hơn và không phải mọi flag tương ứng một HTTP status cố định. Ví dụ `UF` có thể xuất hiện với `503`, nhưng có backend socket/TLS failure, không chứng minh “server app trả 503”. **Tên flag không thay thế log/counter/packet tại chặng lỗi.**

### 9.1. Phân biệt `NR` và `UH`

- `NR`: có thể **không có route** phù hợp Host/path/SNI/port ở listener. Kiểm virtual host domains, match precedence và proxy config.
- `UH`: route/cluster có thể đã được chọn nhưng **không có healthy endpoint có thể dùng**. Kiểm EDS, subset labels, readiness, outlier ejection, endpoint locality.

Một API Service/EndpointSlice có Pods Ready nhưng Envoy vẫn báo `UH` nếu **proxy cluster/subset EDS khác** hoặc proxy chưa nhận update. Mặt khác, `NR` có thể xảy ra dù backend đều khỏe: route matcher không match request, không phải mất IP connectivity.

## 10. Response-code-details giúp phân biệt nguyên nhân, không đủ để định danh policy

`%RESPONSE_CODE_DETAILS%` thường cụ thể hơn `%RESPONSE_CODE%`: ví dụ dạng `route_not_found`, `direct_response`, `via_upstream`, `upstream_reset_before_response_started{...}`, `upstream_response_timeout`, `rbac_access_denied_matched_policy[...]`. **Tên thực tế phụ thuộc Envoy version, HTTP filters, extension và route configuration**; không coi danh sách minh họa là chuẩn duy nhất.

### 10.1. Ví dụ cùng 503, bốn nguồn

```text
Case A: status=503 flags=UH details=no_healthy_upstream
        cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
        upstream_host=-

Case B: status=503 flags=UF details=upstream_reset_before_response_started{...}
        cluster=outbound|8080||inventory.shop.svc.cluster.local
        upstream_host=10.244.8.17:8080

Case C: status=503 flags=UO details=...pending_overflow...
        upstream_host=-

Case D: status=503 flags=- details=via_upstream
        upstream_host=10.244.8.17:8080
        backend app log: "GET /api/items returned 503"
```

Các log là **giản lược giả định**, không bảo đảm một bản Envoy viết đúng chuỗi details. Điểm chính: A nghi **không có eligible endpoint**, B nghi **kết nối upstream bị lỗi**, C nghi **giới hạn/circuit breaking**, D có bằng chứng **upstream thực trả 503**. Một status code không xác định điều này.

### 10.2. Khi còn thiếu field

Nếu log chỉ có `"GET /api/items 503"`, hãy nói: “Không đủ dữ liệu xác định 503 do proxy hay upstream tạo.” Đối chiếu **proxy cluster/endpoint stats, upstream access logs, request ID/traces** hoặc đề nghị owner thêm **các trường log metadata không nhạy cảm** có thời hạn, thay vì bật full request/response body capture.


## 11. Metrics bổ sung cho access log: volume, status, origin và upstream

Log trả lời “**request nào đã đi đâu?**”; metrics trả lời “**trong khoảng thời gian nào, có bao nhiêu lỗi, ở proxy nào, tăng ở chặng nào?**”. Không nên đọc một counter tích lũy từ khi proxy khởi động rồi quy toàn bộ cho incident 30 giây.

### 11.1. Các nhóm metrics thường hữu ích

| Nhóm | Ví dụ/ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| Service-mesh request counter | `istio_requests_total` theo reporter/source/destination/response_code... nếu được xuất | Labels và mode thay đổi theo telemetry config/version |
| Request duration | Histogram/sum/count ví dụ `istio_request_duration_milliseconds` (khi có) | Milliseconds vs seconds, histogram buckets, sampling |
| Request/response bytes | `istio_request_bytes`, `istio_response_bytes` nếu được cấu hình | Bytes qua proxy khác payload app/overhead |
| Envoy downstream HTTP | `downstream_rq_4xx/5xx` theo HTTP connection manager | Thấy 4xx/5xx tại proxy, không phân biệt ai tạo nếu chỉ có counter |
| Envoy upstream request | `upstream_rq_total`, `upstream_rq_5xx` hoặc namespaced `cluster.*` counters | Aggregate theo cluster, gồm retry attempts, không phải unique client requests |
| Envoy upstream connection | `upstream_cx_connect_fail`, `upstream_cx_destroy...` | Chỉ phản ánh connection lifecycle, không luôn chỉ rõ policy |
| Cluster/pool circuit breaker | `upstream_rq_pending_overflow`, `upstream_cx_overflow` nếu có | Không tự là backend service outage |
| Endpoint/outlier | Health/ejection/EDS counts theo cluster | “No healthy” có thể do subset/locality, không vì Pod chết |
| Proxy connections | Active connections, downstream/upstream open | Gauge hiện tại, không tính là số request |
| Proxy/authz filters | Deny/error/allow counters, ext_authz/rbac nếu xuất | Không phải mọi filter xuất metrics hay cùng naming |

**Quan trọng:** tên ở trên là **ví dụ thường gặp**, không phải danh mục đảm bảo trên mọi Istio/Envoy. Tên có thể được chuẩn hóa, biến thành Prometheus labels hoặc tắt qua metrics filters; dùng `/stats`/Prometheus/telemetry pipeline **mà hệ thống thực sự đang xuất**, gắn source/reporter và version.

### 11.2. Ví dụ PromQL kiểm 403 theo reporter

```promql
sum by (reporter, source_workload, destination_service, response_code) (
  rate(istio_requests_total{
    destination_service="inventory.shop.svc.cluster.local",
    response_code="403"
  }[5m])
)
```

Đây là **truy vấn minh họa**: các labels có thể không hiện diện, bị đổi tên hoặc có một giá trị service FQDN khác. Prometheus `rate` trả **tốc độ sự kiện/giây** trong window, không phải số event tuyệt đối. Nếu query ra rỗng, cần xác nhận telemetry/exporter target và labels trước khi ghi “không có 403”.

### 11.3. Hai “reporter” không phải hai yêu cầu độc lập

Trong Istio telemetry, thường có dimension `reporter="source"` và `reporter="destination"` khi nguồn/destination proxies ghi metrics. Một request đi qua hai proxies có thể tạo **hai series phản ánh cùng RPC**. Đếm gộp hai reporter không phân biệt sẽ **double-count** theo mục tiêu một số dashboard.

- Source reporter phản ánh điều proxy nguồn quan sát; nếu source local reject, **destination reporter có thể không tăng**.
- Destination reporter phản ánh proxy đích nếu có/trên path và telemetry hoạt động; app reject vẫn có thể hiện trong destination reporter.
- Egress/ingress gateway cũng có thể xuất metrics; metric này có thể được gắn nhãn source/destination khác kỳ vọng trong multi-hop.

**Đọc labels thực** trước khi suy “một request có hai báo cáo là retry”; đó có thể chỉ là hai điểm telemetry.

## 12. Response code, flags, duration: một biểu đồ 5xx không đủ

Một 503 trong 2 ms và 503 sau 30 giây có câu chuyện rất khác:

| Quan sát | Giả thuyết ưu tiên | Cần kiểm |
| --- | --- | --- |
| `NR`/404 trong 1 ms | Không match route tại proxy | Host/path/listener/route |
| `RBAC`/403 trong 1 ms | Authz deny tại L7 filter | Source principal, rule/policy, proxy identity |
| `UH`/503 tức thời | Cluster không có eligible healthy endpoint | EDS/subset/locality/outlier |
| `UF`/503 sau TCP connect fail | Upstream unreachable/TLS handshake fail | Endpoint, listener, mTLS, NetworkPolicy |
| `UT`/504 hoặc 503 sau timeout budget | Upstream request chưa hoàn tất | Route timeout, backend latency, retries |
| HTTP `503` `via_upstream` sau 10 ms | Backend/gateway upstream tự trả 503 | Upstream request ID/status/source |
| HTTP `200` nhưng sai phiên bản | Route/subset/weighted split/sticky | Upstream cluster/host và backend identity |

Một duration 10 ms không tự chứng minh “local response”; upstream nhanh cũng có thể trả 403 trong 10 ms. Một duration 30 giây không tự chứng minh mất packet; backend treo, retry policy, circuit-breaker queue, proxy timeout và DB latency có thể góp phần.

### 12.1. Phân biệt tổng thời gian downstream và thời gian upstream

Envoy access log có thể ghi `%DURATION%`, `%RESPONSE_DURATION%`, `%RESPONSE_TX_DURATION%` và upstream timings tùy log format/version. Các mốc này có **định nghĩa đo khác nhau**; không cộng bừa các số thành “network latency” hoặc trừ một field không rõ semantics. Nếu response có `x-envoy-upstream-service-time`, đây là header có thể do proxy upstream cấp, **không phải đồng hồ chuẩn của mọi ứng dụng**. Đối chiếu spans/timestamps:

```text
Client starts    t0
Source proxy     downstream receive → upstream connect/attempt
Destination proxy inbound receive → app service
App backend      handler/DB/queue
Response         app → destination proxy → source proxy → client
```

Nếu clocks giữa nodes lệch, **không so một timestamp tuyệt đối t2−t1** để tính one-way network delay khi chưa đồng bộ. Dùng durations tự đo cùng process và request/trace relationships; ghi clock offsets.

## 13. Route matching: khi yêu cầu bị từ chối bởi “không có route”

Envoy HTTP routing thường phân tầng: **listener/filter chain → HTTP connection manager → virtual host domains → route match → route action/cluster**. Các match có thể phụ thuộc `:authority`/Host, prefix/path, exact headers, method, query parameters và đôi khi SNI/filter chain hoặc port. Một request có cùng IP:port vẫn có thể vào **route khác** nếu Host/path/header khác.

### 13.1. Tình huống route không match

```text
Expected:
  GET /api/items
  :authority=inventory.shop.svc.cluster.local
  route=inventory-v2

Actual request:
  GET /item
  :authority=inventory.default.svc.cluster.local

Source proxy access log:
  status=404 flags=NR details=route_not_found
  route=- upstream_cluster=- upstream_host=-
```

Đây là ví dụ. Chỉ khi **đúng proxy/log** và config effective không có match, mới kết luận request dừng tại route matcher. Kiểm client HTTP Host/`:authority`, path rewrite, SNI khi TLS, listener/port, VirtualService hosts/gateways và effective route order. **Không sửa Kubernetes Service selector để chữa route không match**.

### 13.2. SNI, HTTP Host và IP đích là ba thông tin khác nhau

- **Destination IP:port** chọn transport endpoint và có thể match listener/filter chain.
- **TLS SNI** được client gửi trong ClientHello khi có, dùng lựa chọn TLS/filter chain và một số TLS routing.
- **HTTP Host/`:authority`** là giá trị bên trong HTTP sau khi TLS được terminate/được app proxy hiểu, dùng virtual-host/route matching.

Proxy TLS passthrough không đọc được HTTP path/Host bên trong TLS, nên **không xác định L7 route bằng HTTP Host từ packet capture mã hóa**. Một curl với `--resolve` hoặc IP literal có thể thay SNI/Host nếu dùng sai: phải giữ expected hostname để test có ý nghĩa.

## 14. VirtualService: desired route khác với Envoy effective route

Trong Istio, `VirtualService` có thể mô tả HTTP/TLS/TCP routing, route match, rewrite, timeout, retries, mirror, weighted destinations. Nhưng YAML được chấp nhận trong cluster chỉ là **đầu vào** cho Istio control plane; các proxies khác nhau có thể thấy route config khác do gateway binding, namespace/exportTo/Sidecar scoping, revision, workload selectors hoặc sync lag.

### 14.1. Ví dụ route split, chỉ để đọc

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: inventory
  namespace: shop
spec:
  hosts:
    - inventory.shop.svc.cluster.local
  http:
    - name: inventory-items
      match:
        - uri:
            prefix: /api/items
      route:
        - destination:
            host: inventory.shop.svc.cluster.local
            subset: v1
          weight: 90
        - destination:
            host: inventory.shop.svc.cluster.local
            subset: v2
          weight: 10
```

Nếu `GET /api/items` nhận 200 từ `v1` thì chưa tự là “đi sai” khi v1 có weight 90. Nhưng nếu yêu cầu có header dành riêng v2 và một rule match ưu tiên v2 được khai báo trước mà proxy thực vẫn chọn v1, cần kiểm route order/effective config và header thực. Weighted split là **xác suất/selection policy**, không cam kết 9/10 request trong mẫu 10 request; connection pooling và sticky policy có thể khiến quan sát bị lệch.

### 14.2. Cấu hình đang chạy mới quyết định request

```bash
# Các lệnh chỉ đọc, với istioctl version tương thích và workload có Envoy.
kubectl -n shop get virtualservice inventory -o yaml
istioctl proxy-status
istioctl proxy-config routes deploy/checkout -n shop -o json
istioctl proxy-config clusters deploy/checkout -n shop
istioctl proxy-config endpoints deploy/checkout -n shop
```

`istioctl` subcommands/options và chấp nhận đối số `deploy/...` có thể khác theo release; khi cần lấy đúng Pod name từ `kubectl get pods`. Với ambient **ztunnel L4**, không mặc định có HTTP routes trong proxy-config như Envoy sidecar; nếu waypoint có L7 configuration, hãy chọn **đúng waypoint proxy**. Nếu `istioctl proxy-status` báo không synced, đọc log/revision/connected state và resource names liên quan thay vì restart đại trà.

## 15. Route chọn đúng host nhưng sai subset/cluster

`VirtualService` có thể route tới `subset: v2`, `DestinationRule` định nghĩa subset dựa trên labels (ví dụ `version: v2`). Chúng cần nhất quán với labels ở Pods/EndpointSlices và **cluster discovery** tại proxy.

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: inventory
  namespace: shop
spec:
  host: inventory.shop.svc.cluster.local
  subsets:
    - name: v1
      labels:
        version: v1
    - name: v2
      labels:
        version: v2
```

Nếu source access log ghi:

```text
route=inventory-items
cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
upstream_host=10.244.8.17:8080
backend log from Pod inventory-v1: request_id=req-9b1, version=v1
```

Đây là **bất thường cần xác minh**, nhưng không vội gọi proxy lỗi: Pod label có thể sai (v1 image nhưng label v2), log app version string không khớp deployment, endpoint map stale, request qua gateway/proxy khác, hoặc hai log không thực cùng request. Kiểm **Pod identity/IP/labels, DestinationRule subset labels, EDS endpoints của cluster v2, xDS sync, request ID và thời gian**.

### 15.1. `UH` với subset chưa có endpoint

Một cluster `outbound|8080|canary|...` có thể tồn tại nhưng không có endpoint nào mang label subset `canary`. Proxy có route matching tới cluster này rồi báo `UH`/503. Trong khi gọi **Service không subset** hoặc direct PodIP vẫn tốt. Đây thường là vấn đề **subset endpoint eligibility/programming**, không phải DNS hoặc mạng vật lý.

## 16. Tìm điểm chuyển sai qua route name, cluster và upstream host

Để xác nhận “route sai” cần một **bộ ba được quan sát cùng request**:

1. **Expected destination:** route/subset/backend theo hợp đồng nghiệp vụ (canary header, version, locality, method/path).
2. **Proxy decision:** `ROUTE_NAME`, `UPSTREAM_CLUSTER`, request match headers và retry attempts tại chặng thực.
3. **Actual endpoint:** `UPSTREAM_HOST` cùng backend Pod identity/version, app request ID hoặc trace.

| Kết quả | Diễn giải |
| --- | --- |
| Route đúng, cluster đúng, backend đúng | Chuyển tiếp phù hợp theo evidence đã thu; nếu lỗi kiểm backend |
| Route không match (NR) | Local route failure, chưa có upstream target |
| Route match v2, cluster v1 | Nghi effective route/config khác mong muốn; kiểm filter/rewrite và log |
| Cluster v2, endpoint gắn label v1 | Nghi subset labels/EDS stale/wrong label hoặc app identity nhầm |
| Route đến egress gateway thay vì external trực tiếp | Có thể đúng theo egress policy; kiểm gateway log tiếp |
| Backend trả 200 từ version v1 khi mong v2 | **Misroute có thể có**, nhưng cần biết weighted/affinity và rule match |

**Một HTTP 200 không xác nhận traffic đã tới backend mong muốn.** Đó là lý do phải có endpoint identity/cluster/route fields trong điều tra misrouting.

## 17. Istio DestinationRule không chỉ định subset

`DestinationRule` còn có thể ảnh hưởng **connection pool, outlier detection, load-balancing policy, TLS settings và locality**. Một request bị chuyển tới endpoint “lạ” có thể do:

- Load balancer lựa chọn trong nhiều endpoints hợp lệ.
- **Outlier detection** tạm ejection một nhóm backend.
- Locality-aware weighting/failover policy.
- Session affinity/consistent hash hoặc HTTP/2 connection reuse.
- Subset labels và version deployment không đồng bộ.
- Retry policy chọn endpoint khác cho một attempt.
- Failover sang locality khác vì endpoints local không healthy.

Kiểm `DestinationRule`, upstream cluster health/ejection metrics, EDS status, upstream host per attempt và client connection reuse. **Không dùng một sample một request để phủ định thuật toán weighted random**; khi cần định lượng, dùng logs có sample lớn đã được thu tự nhiên thay vì chủ động flood production.

## 18. Rewrites, redirects, mirrors và retried requests

Một VirtualService rule có thể **rewrite path/authority**, **redirect**, **mirror traffic** hoặc **retry**. Vì vậy số lần backend nhận request không nhất thiết bằng số request của client:

```text
Client: GET /api/items, request_id=req-123
Source Envoy: route=inventory-v2, rewrite /api/items → /v2/items
Attempt 1: backend v2 pod A, upstream reset before response
Attempt 2: backend v2 pod B, HTTP 200
Client receives: one HTTP 200
```

Source proxy có thể có **một downstream access log**, nhưng upstream counters/attempt traces có **hai attempts**. Backend A có thể có log request 1 rồi reset; backend B có log request 2. Nếu không ghi retry/attempt count và backend host, rất dễ kết luận “hai request khác nhau” hoặc “proxy route sai”.

Với **traffic mirroring**, một bản sao có thể đi tới shadow backend; việc shadow service nhận request không có nghĩa client nhận response từ đó. Shadow/mirror logs cần được gắn nhãn không phải đường response chính.

### 18.1. Những field nên thêm trong điều tra retry

Tùy version/telemetry, log **upstream attempt count**, response flags/details, upstream host, retry reason, route timeout budget và request ID. Ví dụ Envoy formatters có thể hỗ trợ `%UPSTREAM_REQUEST_ATTEMPT_COUNT%`; không mặc định formatter nào cũng được cấu hình. Nếu proxy chỉ ghi host cuối, cần trace/cluster metrics/endpoint logs để nhìn các attempts trước.

## 19. mTLS và workload identity: lỗi trước khi tới ứng dụng

Trong mesh mTLS, proxy có thể xác thực workload identity của peer (ví dụ SPIFFE URI tùy triển khai). Lỗi **upstream TLS handshake**, chứng chỉ sai, SAN không khớp, trust domain/trust bundle khác hoặc PeerAuthentication mode mismatch có thể khiến request fail **trước khi app nhận HTTP**.

**Không đồng nhất:**

- **L4/TLS negotiation fail:** proxy có thể ghi `UF`/transport failure hoặc log TLS/filter chain error; không nhất thiết có HTTP status.
- **HTTP RBAC deny:** proxy giải mã HTTP đã nhận/đánh giá request và tạo 403 (hoặc mã khác).
- **App authorization deny:** backend thực xử lý và trả 403.

### 19.1. Các nguồn cần đọc (không dump secrets)

```bash
kubectl -n shop get peerauthentication -o wide
kubectl -n shop get authorizationpolicy -o wide
kubectl -n shop get destinationrule -o wide
kubectl -n shop get serviceentry -o wide

# Với Envoy sidecar, xem endpoint/cluster/route có chọn đúng peer:
istioctl proxy-config clusters deploy/checkout -n shop
istioctl proxy-status
```

Không in `istioctl proxy-config secret` hoặc full config dumps ra ticket vì có thể chứa **certificate metadata/identity và tài liệu nhạy cảm**. Khi cần xác minh certificate, làm qua owner với read-only **redacted certificate identity/expiry/trust info**, không thu private keys. Không chuyển `PeerAuthentication` sang PERMISSIVE hay tắt mTLS chỉ để làm 403/503 biến mất.

## 20. AuthorizationPolicy, ext_authz và response 403

Một mesh có thể có nhiều lớp authorization:

| Lớp | Khi deny có thể thấy gì | Cần xác nhận |
| --- | --- | --- |
| Istio AuthorizationPolicy ở destination proxy | Local RBAC 403 trước app | Proxy instance, effective RBAC config, source principal |
| AuthorizationPolicy ở waypoint L7 | Waypoint reject, destination app vắng log | Waypoint selection/enrollment và policy target |
| RequestAuthentication/JWT validation | HTTP authentication failure tùy filter/config | JWT issuer/audience/time/key, request header presence |
| CUSTOM/external authorization service | External auth check deny/error/timeout | ext_authz filter/check logs, policy, failure mode |
| Gateway/WAF policy | Gateway local 403/404 hoặc redirect | Gateway virtual host/filter rules |
| Backend app authorization | Backend log + upstream response 403 | App role/claims/tenant/handler |

### 20.1. Xác nhận 403 “dừng tại đâu?”

1. Chọn đúng source proxy log theo Pod/node/time/request ID.
2. Nếu source `RBAC` và **không upstream**, nghi **source local deny**.
3. Nếu source có upstream cluster/host và source log `via_upstream`, theo log **destination proxy hoặc waypoint**.
4. Nếu destination proxy ghi `RBAC` local deny và app không có request, nghi **destination policy**.
5. Nếu destination proxy ghi upstream response `403` cùng backend app log request ID, đó là **app-generated 403** (với giới hạn telemetry).
6. Nếu external authorization tham gia, phân biệt proxy-local deny do kết quả external check và 403 từ backend business logic.

**“Không có app log” chỉ hỗ trợ kết luận khi app log có độ phủ đáng tin và request ID được truyền.** Một app không log 403 hoặc log pipeline rớt dữ liệu có thể làm giả kết luận.

### 20.2. Policy scope không chỉ là namespace nguồn

Trong Istio, authorization policies có thể gắn vào workloads, namespaces, gateway hoặc waypoint/target refs tùy API/mode/version; policy evaluation có thể dùng source principal, namespace, service account, IPs, HTTP method/path, JWT claims và ports. Policy không nhất thiết nằm trong **namespace Pod nguồn**. Khi thiếu policy ở namespace `shop`, phải kiểm policies ở namespace destination, root namespace/mesh-wide scope và gateway/waypoint theo quyền.

**Không thêm ALLOW-all hoặc sửa workload labels** để “thử” trên production; có thể phá segmentation giữa tenants. Chỉ chủ sở hữu policy được phê duyệt mới thay đổi với phạm vi và rollback cụ thể.


## 21. Ingress gateway: mã lỗi có thể xuất hiện trước backend

Ingress gateway thường là chặng đầu của mesh nhìn thấy HTTP từ external client (sau DNS/external LB). Ở đây proxy có thể **reject host/path**, **chặn auth**, **chọn sai route/subset**, gặp **no healthy upstream** hoặc chuyển tiếp một response 4xx/5xx từ backend.

### 21.1. Dựng ingress request chain

```mermaid
flowchart LR
    U["User client"] --> L["External LB / WAF"]
    L --> I["Ingress gateway Envoy"]
    I --> D["Destination sidecar / waypoint"]
    D --> A["Application backend"]
```

Nếu **external LB tạo 403/503**, ingress gateway có thể không hề nhận request: đừng dùng gateway `access log=0` làm bằng chứng backend timeout. Nếu ingress thấy request và `NR`, kiểm Gateway/VirtualService/HTTPRoute binding, hostname/SNI/listener và effective route. Nếu ingress có `upstream_cluster=...` nhưng `UF`, kiểm upstream TCP/TLS/network và destination proxy. Nếu ingress ghi `via_upstream`, tiếp tục vào chặng kế thay vì quy lỗi ở ingress.

### 21.2. Thu bằng chứng ở gateway

```bash
# Lấy đúng namespace/selector thực của ingress gateway; đây là ví dụ.
kubectl -n istio-system get pods -o wide
kubectl -n istio-system logs <ingress-gateway-pod> \
  -c istio-proxy --since=15m --tail=200

# Nếu là Istio Gateway/VirtualService, chỉ đọc:
kubectl -n shop get gateway -o wide
kubectl -n shop get virtualservice -o wide
```

Không mặc định mọi ingress controller là Istio Gateway hoặc container tên `istio-proxy`; Kubernetes **Gateway API**, NGINX/Envoy Gateway, managed LB và ambient deployment có resources/proxies khác nhau. Trước khi đọc log, xác nhận **external request thực vào pod/port nào** và gateway API implementation nào đang sở hữu.

### 21.3. Khi route sai nhưng status vẫn 200

Nếu ingress `ROUTE_NAME=payments-v1`, `UPSTREAM_CLUSTER=outbound|8080|v1|...` và backend ghi `version=v1` cho request header vốn phải vào canary v2, đây là dấu hiệu **mismatch route match**. Kiểm header thực đi qua external LB (LB có thể strip/override), route precedence/effective config, VirtualService gateways/hosts, subset labels và response từ backend đúng request ID.

## 22. Egress gateway, ServiceEntry và request ra ngoài mesh

Traffic outbound tới SaaS, database external hoặc API Internet có thể đi:

- App → source sidecar → **external host trực tiếp**.
- App → source sidecar → **egress gateway** → external host.
- App → ztunnel/waypoint → egress path tùy mesh ambient/config.
- App → application-level HTTP proxy riêng, có thể **bypass mesh**.

**Không mặc định mọi outbound đều đi egress gateway.** Nếu egress gateway log không có request, có thể path chưa gắn route qua gateway, traffic bypass, log disabled hoặc request bị source proxy chặn từ trước.

### 22.1. `REGISTRY_ONLY`, missing ServiceEntry và blackhole/passthrough

Trong Istio, outbound traffic policy/ServiceEntry có thể kiểm soát destinations được mesh nhận diện. Trong những cấu hình nhất định, một request tới host không đăng ký có thể bị đưa vào blackhole/no-route behavior; trong cấu hình cho phép, có thể passthrough tới external IP. **Không sử dụng “NR = thiếu ServiceEntry” như kết luận duy nhất**: NR cũng có thể do wrong Host/route/filter chain.

```bash
kubectl -n shop get serviceentry -o wide
kubectl -n shop get virtualservice -o wide
kubectl -n shop get destinationrule -o wide

# Proxy cấu hình outbound thực từ Pod nguồn (nếu có Envoy sidecar):
istioctl proxy-config clusters <source-pod> -n shop
istioctl proxy-config routes <source-pod> -n shop
```

Chỉ đọc cấu hình; không thêm ServiceEntry wildcard hoặc chuyển outbound policy sang allow-any chỉ để “test Internet”. Việc mở egress có thể trái data exfiltration controls.

### 22.2. Một 502/503 từ upstream ngoài

Source proxy có thể chọn egress gateway làm upstream; gateway sau đó chọn external endpoint. Nếu source proxy ghi `via_upstream 503` và `upstream_host=egress-gateway:port`, **source proxy không nhất thiết biết downstream external DNS/connection problem**. Phải đọc egress gateway log theo request ID hoặc trace, rồi tiếp tục đến external API log/capture nếu có quyền.

## 23. Ambient mesh: ztunnel L4 khác waypoint L7

Trong Istio ambient, traffic của workloads có thể được đưa qua **ztunnel** (thường xử lý bảo vệ/chuyển tiếp L4, HBONE mTLS) và **waypoint proxy** khi cần L7 routing/policy/telemetry. Không có sidecar Envoy trong mỗi Pod là **thiết kế**, không phải injection failure nếu Pod đã enroll ambient.

```mermaid
flowchart LR
    A["Source workload Pod"] --> SZ["Source ztunnel<br/>L4 / identity"]
    SZ --> W{"Waypoint L7<br/>nếu traffic được steering"}
    W -->|Qua waypoint| DZ["Destination ztunnel"]
    W -->|Không có waypoint| DZ
    DZ --> B["Destination workload"]
```

Sơ đồ chỉ mô tả ý tưởng steering; **chặng và thứ tự thực tế phụ thuộc ingress/egress, namespace enrollment, service vs workload path, waypoint attachment, waypoint mode và Istio version**. Không ép tất cả ambient traffic đi qua waypoint.

### 23.1. Đặc điểm instrumentation

| Chặng | Điều có thể quan sát | Điều không được suy |
| --- | --- | --- |
| Source ztunnel | L4 connection/identity, HBONE peer/tunnel errors, bytes theo implementation | HTTP route/path/403 nếu chưa có L7 |
| Waypoint | L7 request/route/authz/upstream cluster/status nếu traffic đi qua | Mọi traffic namespace đều được waypoint xử lý |
| Destination ztunnel | L4 identity/connection/return path | Backend business HTTP status |
| Backend app | Request handler/status, trace ID | Source ztunnel đã có tuyến đúng |

Một `AuthorizationPolicy` L4 có thể thực thi ở ztunnel; policy L7 có thể thực thi ở waypoint theo cách áp dụng được. Một connection L4 bị deny có thể **không tạo HTTP 403** mà dẫn tới TCP reset/timeout. Đừng săn Envoy `RESPONSE_CODE_DETAILS` trong ztunnel khi đó không phải nguồn xuất Envoy HTTP access log.

### 23.2. Xác nhận workload có enrolled và waypoint áp dụng

```bash
# Chỉ đọc nhãn/annotation/namespace/POD; tên label phụ thuộc release.
kubectl get namespace shop --show-labels
kubectl -n shop get pods -o wide --show-labels
kubectl -n shop get services -o wide --show-labels

# Nếu istioctl có ambient subcommands theo version:
istioctl waypoint list -n shop

# Xem ztunnel/waypoint Pod qua selectors thực tế của triển khai:
kubectl -n istio-system get pods -o wide
```

Các label như `istio.io/dataplane-mode=ambient` và `istio.io/use-waypoint` là manh mối trong một số Istio revisions; **không suy enrollment chỉ từ một nhãn** khi CNI/waypoint config/revision khác. Đọc control-plane/ztunnel workload config, waypoint association và actual flow nếu có quyền. Nếu không có L7 waypoint path, thiếu L7 access log có thể là điều **đúng thiết kế**.

## 24. HBONE và mTLS trong ambient: có thể là L4 thất bại

HBONE là cơ chế đường hầm của Istio ambient (ví dụ HTTP CONNECT cùng mTLS tùy chặng) để vận chuyển traffic giữa ztunnels/waypoints. Traffic có thể mã hóa dù ứng dụng nói HTTP cleartext bên trong. Bắt pcap trên host interface chỉ thấy tunnel/outer connection, **không tự đọc được HTTP path hoặc status**.

Nếu client nhận connection reset thay vì HTTP 403, cần kiểm:

1. Workload enrollment và ztunnel steering/identity.
2. Source/destination ztunnel hoặc waypoint attachment và health.
3. HBONE tunnel establishment, mTLS certificates/trust/peer identity theo log hẹp.
4. L4 policy deny/transport reset/route.
5. Nếu có waypoint L7, điểm đó có log route/RBAC local reply không.
6. Backend app TCP listener và logs; có thể app chưa từng thấy SYN.

Không tắt ambient enrollment, policy hoặc mTLS trên production để tạo “đường đi dễ debug”. Việc bỏ mesh có thể thay security boundary và làm mất dữ liệu cần đối chiếu.

## 25. Linkerd và mesh không dùng Envoy: áp nguyên tắc, không áp command

Linkerd dùng proxy và telemetry riêng (thường linkerd2-proxy) với HTTP/gRPC/TCP classification, outbound destinations, route/service profile hoặc policy resources tùy phiên bản. **Không mặc định có** `istioctl proxy-config`, `%RESPONSE_FLAGS%`, `KUBE-SERVICES` hoặc Envoy admin port.

Quy trình vẫn giữ nguyên:

- Client request ID/authority/path/status/timeout.
- Source Linkerd proxy metrics/logs và outbound destination/backend selection.
- Policy allow/deny/reason ở proxy hoặc controller cung cấp.
- Destination Linkerd proxy inbound classification/connection result.
- Backend app logs/traces.
- Service/endpoints/config revision và transport path.

Một số lệnh read-only trong môi trường Linkerd (chỉ khi plugin/CLI đúng version đã có):

```bash
linkerd check --proxy
linkerd -n shop stat deploy
linkerd -n shop routes deploy/inventory
```

CLI flags, `routes` availability và metrics fields **thay theo release và feature enablement**, nên không xem lỗi “unknown command” là bằng chứng route mesh hỏng. Với Consul service mesh hoặc Envoy Gateway, dùng resources/admin telemetry tương ứng. Câu hỏi “**log nào là proxy source và proxy dest?**” vẫn quan trọng hơn việc dùng một tên công cụ cụ thể.

## 26. TCP, TLS passthrough và HTTP/2: giới hạn của HTTP access log

Một connection có thể không được Envoy **giải mã đến L7**:

- Gateway configured TLS passthrough dựa trên SNI.
- TCP proxy filter (không có HTTP connection manager).
- MySQL/Postgres protocol raw TCP.
- HBONE hoặc mTLS encrypted tunnel tại điểm capture ngoài.
- QUIC/HTTP/3 paths không qua một HTTP proxy L7 đã instrument tương ứng.

Ở các đường này, proxy có thể chỉ biết **downstream/upstream connection, bytes, resets, source/destination addresses và SNI** (nếu thấy) — không có `:path`, HTTP response code, request ID từ L7.

### 26.1. Tình huống “không thấy 403”

Client HTTPS nhận 403 từ app sau TLS termination ở backend, nhưng intermediate TCP proxy chỉ ghi bytes/connection close. **Không có `403` trong L4 proxy log không có nghĩa request bypass proxy**; proxy không có khả năng nhìn HTTP status. Cần backend/gateway L7 logs hoặc client status, và nếu cần khoanh TCP/TLS thì dùng connection counters/capture metadata.

### 26.2. gRPC có hai lớp status

Trong gRPC qua HTTP/2, downstream có thể nhận `:status=200` nhưng RPC thất bại vì `grpc-status=7` (PERMISSION_DENIED), `14` (UNAVAILABLE) hoặc `4` (DEADLINE_EXCEEDED). Phải kiểm **trailers, gRPC status, deadline/cancellation, retries và proxy/app logs**. Không tổng hợp HTTP 200 thành “mọi gRPC đều thành công”, và không đồng nhất HTTP `403` với gRPC `PERMISSION_DENIED` trong mọi deployment/translation.

## 27. Trace IDs: request ID phải được truyền, không được đoán

Để nối logs nhiều chặng, cần một khóa tương quan. Có thể dùng:

- `x-request-id` (nếu mesh/proxy tạo/giữ và logs có trường tương ứng).
- W3C `traceparent`/`tracestate` với trace/span IDs từ tracing instrumentation.
- B3 headers trong deployments còn dùng.
- App-generated correlation ID theo chuẩn tổ chức.
- Client timestamp/source tuple/Host/path/connection ID khi request ID không có.

**Không phải mọi proxy tự truyền request ID end-to-end.** Gateway có thể tạo ID mới, auth proxies có thể strip headers, external systems có thể không tin ID client, và một request retry nhiều upstream attempts có thể chia sẻ cùng ID. Cần biết **chính sách propagation/trust** của từng hop.

### 27.1. Một request qua ba logs

```text
Client:
  09:14:02.350Z req-4a2 GET /api/items → HTTP 403

Source Envoy outbound:
  09:14:02.351Z req-4a2 route=inventory-default
  upstream=10.244.8.17:8080 code=403 flags=- details=via_upstream

Destination Envoy inbound:
  09:14:02.353Z req-4a2 code=403 flags=RBAC
  details=rbac_access_denied... upstream_host=-

Inventory app:
  no request ID req-4a2 found; other IDs around same time exist
```

Kết luận **được hỗ trợ**: request đã tới destination proxy, bị từ chối ở đó trước app. Nhưng chỉ nên gọi “chắc chắn app không thấy request” khi app logging là đầy đủ/đã đối chứng. Dòng source `via_upstream` mô tả response **từ upstream proxy**, không đồng nghĩa upstream *ứng dụng* tạo 403.

## 28. Tìm log theo đúng proxy mà không làm quá tải hệ thống

### 28.1. Xác định container sidecar và log trong cửa sổ hẹp

```bash
# Pod tên minh họa; chỉ đọc trong namespace được cấp quyền.
kubectl -n shop get pods -o wide
kubectl -n shop get pod checkout-0 -o jsonpath='{.spec.containers[*].name}'
kubectl -n shop logs checkout-0 -c istio-proxy \
  --since=10m --tail=200

kubectl -n shop logs inventory-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c inventory \
  --since=10m --tail=200
```

Nếu Pod không có `istio-proxy`, kiểm **mesh injection/enrollment/ambient** và actual container names trước; không gọi “proxy chết”. `kubectl logs` có thể chỉ trả logs của container hiện tại; `--previous` chỉ dùng khi thực sự cần log từ lần restart trước và có quyền. Nếu access logging chưa bật, container log có thể chỉ có startup/errors, không có từng HTTP request.

### 28.2. Chọn thời gian đủ rộng khi clocks lệch

`--since=10m` lấy theo hiện tại và server/client clocks; nếu incident xảy ra nhiều giờ trước, log retention có thể không đủ. Ghi **UTC absolute window** và nếu công cụ hỗ trợ thì lọc `--since-time` (RFC3339) với offset; không lấy “15m gần nhất” khi incident ở lúc 02:00 UTC hôm qua rồi nói request chưa qua proxy.

Nếu Pod vừa restart, trước khi dùng log trống để kết luận, kiểm restart count, thời điểm rollout và log sink/centralized telemetry.

## 29. Envoy effective state: listeners, routes, clusters, endpoints

Mỗi proxy có thể nhận xDS resources khác theo workload, sidecar scope, namespace, revision và gateway association. Đọc tài nguyên **của proxy đã ghi access log**, không chỉ manifests.

| Envoy state | Câu hỏi |
| --- | --- |
| Listener/filter chain | Request tới cổng/protocol nào, TLS/TCP/HTTP filter nào? |
| Virtual host/route | `:authority`/path/headers match route nào, có rewrite/redirect không? |
| Cluster | Chọn upstream service/subset/port/tls policy nào? |
| Endpoints/EDS | Endpoint IP:port nào healthy/eligible, có outlier ejection không? |
| Transport socket/TLS | Có mTLS và expected SAN/trust settings phù hợp không? |
| Circuit breaker | Pending requests/connections limits có bị vượt không? |
| Control plane sync | Proxy có nhận version mới, có NACK/STALE config không? |

### 29.1. Lệnh đọc với `istioctl` (khi môi trường đúng)

```bash
istioctl proxy-status
istioctl proxy-config listeners <source-pod> -n shop
istioctl proxy-config routes <source-pod> -n shop
istioctl proxy-config clusters <source-pod> -n shop
istioctl proxy-config endpoints <source-pod> -n shop
```

Lệnh trên đọc Envoy config qua cơ chế Istio trong những phiên bản hỗ trợ; syntax `proxy-config route` vs `routes` có thể khác theo bản; cần kiểm `istioctl --help`/`istioctl proxy-config --help` trên **công cụ đã được cài và được phép**. Không dùng bản CLI rất lệch control plane rồi coi command parsing error là Envoy unhealthy.

### 29.2. Cẩn thận với config dumps và secrets

Envoy admin `config_dump`, clusters/routes dump có thể chứa upstream hostnames/IPs, tenant metadata, TLS identity/cert references và nhiều thông tin nhạy cảm. Không mở Envoy admin port ra public, không `curl /config_dump` rồi gửi nguyên file vào ticket. Nếu thực sự cần, chủ sở hữu nên trích **đúng listener/route/cluster fields được redact** trên proxy và trong thời điểm yêu cầu.

## 30. Envoy admin stats và Prometheus: đọc đúng endpoint, không lộ admin

Trong một số Istio sidecar setups, Envoy admin interface có thể lắng nghe localhost port như `15000`, còn metrics endpoint của proxy agent/Prometheus có thể dùng port như `15090`. **Các số cổng có thể thay theo product/version/mesh**, không coi đây là cấu hình cố định.

Nguồn metrics an toàn ưu tiên:

- Prometheus/telemetry backend đã được tổ chức cấp quyền.
- Workload-scoped dashboards có labels `reporter/source/destination/response_code`.
- Các Envoy cluster/HTTP counters đã được exporter cho phép.
- Proxy config/state thông qua `istioctl` read-only, thay vì phơi admin interface.

Nếu cần xem `/stats` tại local admin, phải được owner phê duyệt, giữ access **localhost-only/port-forward có thời hạn**, không bind `0.0.0.0` hoặc expose Service/Ingress tới admin. `kubectl port-forward` tạo local listener/tunnel và là thao tác vận hành thực, không mặc nhiên “không có tác động”; phải tuân chính sách bảo mật và đóng sau khi xem.

### 30.1. Các counter delta có ý nghĩa hạn chế

Ví dụ `upstream_cx_connect_fail` tăng 9 trong 2 phút ở cluster inventory-v2: có bằng chứng **upstream connection failures** theo counter đó, nhưng không chứng minh 9 HTTP requests riêng biệt thất bại (một request có retries, một connection có nhiều requests). Nếu `downstream_rq_5xx` tăng 9 tại source proxy, có thể có local replies hoặc upstream responses; cần logs details.

Một proxy restart/reconfiguration có thể reset counters. **Đừng trừ before/after giữa hai proxy instances** hoặc giữa trước/sau reset rồi gọi số âm là network recovery. Ghi Pod UID/proxy uptime, cluster name và counter epoch.


## 31. Ma trận xác nhận điểm từ chối theo trạng thái và chặng

Khi client thấy 4xx/5xx, câu hỏi tốt hơn “Proxy trả lỗi gì?” là **“chặng nào cuối cùng nhìn thấy request, chặng nào sinh response, chặng sau có thực sự được gọi không?”**

| Client outcome | Source proxy | Chặng giữa | Destination proxy | App | Kết luận tạm |
| --- | --- | --- | --- | --- | --- |
| 403 | Local RBAC 403, không upstream | Không có request | Không có request | Không có request | Source proxy deny |
| 403 | `via_upstream` 403 | Không có/forward | Local RBAC 403 | Không có request | Destination/waypoint deny |
| 403 | `via_upstream` 403 | Forward | `via_upstream` 403 | App log 403 cùng ID | App-generated deny |
| 404 | Gateway `NR`, route null | Gateway tạo local reply | Không có request | Không có request | Ingress route mismatch |
| 503 | `UH`, cluster có 0 healthy | Không cần downstream | Không có request | Không có request | Cluster/endpoint eligibility |
| 503 | `UF`, upstream host được chọn | Connect/TLS attempt fail | Có thể không nhận | Không có request | Transport/upstream setup |
| 504 | `UT` sau timeout | Upstream attempt(s) có thể đã gửi | Có thể có request | App chậm/hoặc no log | Timeout budget, cần trace |

**Đây là mẫu suy luận, không phải quy luật tự động:** access logs, flags, upstream host và telemetry có thể thiếu/khác; retries có thể khiến upstream app nhìn thấy request dù proxy cuối cùng tạo local timeout; destination proxy có thể trả 503 trước app. Luôn ghi **giới hạn quan sát**.

### 31.1. Kết luận theo ba mức

- **Quan sát:** “Source Envoy log `req-4a2` có `403 RBAC` trong 2 ms, `UPSTREAM_HOST=-`.”
- **Giả thuyết được hỗ trợ:** “Request bị từ chối tại source proxy trước khi gọi destination.”
- **Xác minh mạnh hơn:** “Destination proxy và app có logging đủ độ phủ nhưng không thấy ID này, source proxy RBAC filter log trỏ policy phù hợp và trace local reply được ghi nhận.”

Không đổi “giả thuyết được hỗ trợ” thành “root cause chắc chắn” khi chưa biết sampling/log coverage hoặc effective policy.

## 32. Ma trận xác nhận request chuyển sai khi vẫn trả HTTP 200

**Misrouting** nghĩa actual route/backend không phù hợp yêu cầu mong muốn, không nhất thiết response lỗi. Để chứng minh, phải có một **hợp đồng định tuyến kỳ vọng** (ví dụ header canary đến v2) và một **backend thực** có bằng chứng.

| Kỳ vọng | Quan sát | Giải thích cạnh tranh |
| --- | --- | --- |
| Header `x-canary: true` → v2 | Source route=default, cluster=v1 | Header bị mất/đổi, route precedence, xDS stale |
| v2 cluster → Pods label version=v2 | `UPSTREAM_HOST` là Pod version=v1 | Label/config EDS sai, log app version stale, retry/mirror |
| Egress external direct | Cluster=egress-gateway | Có thể đúng policy routing, chưa chắc misroute |
| Traffic Local zone | Endpoint zone khác | Failover/outlier ejection/eligible local empty |
| Một request v1/v2 weighted 90:10 | 3 requests đều vào v1 | Hoàn toàn có thể đúng xác suất |
| Client GET path `/api/items` | Backend nhìn path `/v2/items` | Có thể đúng do route rewrite |

Nếu không có expected mapping/route contract, gọi “chuyển sai” chỉ vì upstream host không như dự đoán có thể sai. Nếu đã xác nhận contract, so **actual request match inputs → effective route → selected cluster → selected endpoint → backend identity**, không dừng ở route YAML.

### 32.1. Headless Service và traffic tới PodIP

Với Kubernetes **headless Service** (``clusterIP: None``), DNS thường trả các địa chỉ endpoint/PodIP thay vì một ClusterIP VIP. Client có thể chọn PodIP trực tiếp, nên **không tìm thấy Service VIP trong kube-proxy** là điều phù hợp. Tuy nhiên **đi thẳng PodIP không nhất thiết bypass service mesh**: sidecar hoặc ambient dataplane vẫn có thể intercept, áp mTLS/policy và định tuyến theo Service/endpoint metadata tùy cấu hình. Khi điều tra request chuyển sai, ghi DNS answers, actual destination PodIP, source proxy cluster, effective route, endpoint identity và đường L4/L7 thực. Không kết luận không có proxy chỉ từ việc không có VIP.

## 33. Quy trình 12 bước từ triệu chứng tới ranh giới lỗi

```mermaid
flowchart TD
    A["Client thấy deny hoặc sai backend"] --> B["Ghi source/Host/path/protocol/ID/time"]
    B --> C{"Có proxy nào trên path thực?"}
    C -->|Sidecar / gateway| D["Chọn proxy source/outbound"]
    C -->|Ambient| E["Chọn ztunnel/waypoint thực"]
    C -->|Bypass| F["Theo client, CNI, gateway hoặc app"]
    D --> G["Access log: flags/details/route/cluster/host"]
    E --> G
    G --> H{"Local reply ở đây?"}
    H -->|Có| I["Filter/route/policy/transport của chính proxy"]
    H -->|Không hoặc chưa rõ| J["Lần theo upstream next proxy/backend"]
    J --> K{"Backend nào đã thực nhận?"}
    K -->|Không biết| L["xDS effective / EDS / trace / capture"]
    K -->|Biết| M["So expected route, app request ID/status"]
    I --> N["Đối chiếu metrics + policy + alternate causes"]
    L --> N
    M --> N
    N --> O["Kết luận có giới hạn + owner + rollback/validation"]
```

1. **Định nghĩa chính xác triệu chứng:** reject HTTP, gRPC status, TLS fail, timeout hay sai backend.
2. **Đóng khung client/source:** namespace, Pod/node, network mode, method/path/authority/SNI, timestamp UTC.
3. **Xác định đường mesh thực:** sidecar hay ambient, ingress/egress gateway hay direct, các bypass.
4. **Ghi request ID/trace context:** có được truyền xuyên hop không, có retries/redirects không.
5. **Đọc source proxy access log/metrics:** response code, flags, details, route, cluster, host và duration.
6. **Phân biệt local reply và upstream:** flags/details, upstream attempt, local filter, 403/503 provenance.
7. **Nếu có next hop, lần theo đúng proxy đó:** gateway, waypoint hoặc destination sidecar theo upstream metadata.
8. **Kiểm effective config:** xDS listener/route/cluster/EDS, filter chain/policies và sync status.
9. **Đọc backend logs:** xác nhận request vào app, status/handler/actual version và deadline.
10. **Đối chiếu metrics:** rates/histograms theo reporter, cluster, response code, flags và attempt count.
11. **Kiểm chứng cạnh tranh:** DNS/TCP/TLS, NAT/routing, auth identity, NetworkPolicy, retries, sampling/clock/capture coverage.
12. **Báo cáo giới hạn và kế hoạch:** last-seen hop, deny/misroute decision, owner, validation sau change có approval.

**Đừng chạy lần lượt 1000 probes để “lấy log đủ đẹp”.** Một request read-only với timeout, request ID và cửa sổ log đủ chính xác thường là phép thử đầu tiên tốt hơn.

## 34. Khi cần packet capture: kiểm ranh giới mạng, không thay log route

Access log có thể cho biết proxy đã chọn cluster/endpoints, nhưng **không chứng minh packet đi qua mạng vật lý hoặc backend đã nhận**. Khi `UF`/`UT`, dùng packet capture giới hạn hoặc telemetry TCP/socket ở hai phía:

```bash
# Ví dụ CHỈ trên host/netns có quyền, endpoint đã biết, 15s hoặc tối đa 60 packets.
sudo timeout -s INT 15s tcpdump -i eth0 -nn -s 160 -c 60 \
  'tcp and host 10.244.8.17 and port 8080'
```

Địa chỉ và interface là ví dụ; nếu có sidecar loopback redirection, capture tại Pod/host network interface có thể nhìn **chặng đã DNAT/redirect**, không nhất thiết original VIP. Nếu traffic mTLS/HBONE thì packet capture ngoài chỉ thấy TLS encrypted bytes, không có HTTP path/status. Xác nhận **source Pod/namespace, hook, interface, capture drop counters, timestamps, offload, NAT/proxy termination và direct return path** trước khi nói packet không đến.

**Bằng chứng 2 phía:** source proxy `UF` + TCP SYN đi tại source node + không có SYN tại destination ingress (capture đủ) khoanh về network/path; source proxy `UF` + destination SYN/ACK nhưng TLS alert gợi ý mTLS/trust mismatch. Một packet “không thấy” trong pcap không đủ nếu capture filter hoặc clock sai.

## 35. Tình huống A — Source sidecar từ chối bằng RBAC 403

**Triệu chứng:** Pod `checkout` gọi inventory, client HTTP 403 ngay lập tức. Source sidecar outbound access log có:

```text
request_id=req-A12
downstream=checkout:50012
status=403 flags=RBAC
details=rbac_access_denied_matched_policy[...]
route=inventory-outbound
upstream_cluster=-
upstream_host=-
duration_ms=1
```

**Suy luận:** bằng chứng nghi **local authorization deny ở source sidecar** trước upstream; không cần đổi Kubernetes Service hay PodIP route. Tuy nhiên phải xác minh policy thực sự áp vào source proxy (custom filters/EnvoyFilter cũng có thể chặn).

**Kiểm tiếp:** effective RBAC config, source identity, required claims/method/path/host, AuthorizationPolicy/extension scope, log coverage ở destination. Bật allow-all chỉ để thử là sai vì có thể phá isolation.

## 36. Tình huống B — Destination sidecar chặn 403, source chỉ thấy upstream 403

**Triệu chứng:** Source Envoy access log `req-B03` ghi `code=403 flags=- details=via_upstream upstream_host=10.244.8.17:8080`. Destination sidecar inbound ghi `403 RBAC details=rbac_access_denied...`, `UPSTREAM_HOST=-`; backend application không log ID đó.

**Suy luận:** phản hồi HTTP được **destination proxy** tạo, source proxy chỉ **chuyển tiếp 403 từ upstream proxy**, không phải từ application. Source log `via_upstream` không có nghĩa upstream app tạo 403.

**Kiểm tiếp:** destination AuthorizationPolicy/identity/mTLS, effective filter chain, whether request ID propagated and app log coverage. Nếu destination access log có đủ ID và matched policy, đây là căn cứ tốt để giao owner authz, không quy cho network packet loss.

## 37. Tình huống C — Backend app thực trả 403

**Triệu chứng:** Source log `req-C77` có `403 flags=- details=via_upstream`, destination sidecar inbound tương ứng có upstream host là app local endpoint và `details=via_upstream`, backend application access log ghi `req-C77 GET /api/items → 403: user lacks scope inventory.read`.

**Suy luận:** app thực nhận và từ chối request nghiệp vụ; mesh đã vận chuyển request tới app, nhưng không bảo đảm user authorization. Đây **không phải Istio RBAC deny** chỉ vì HTTP status là 403.

**Kiểm tiếp:** token claims/application role, identity propagation, authorization service used by app. Nếu gateway thay đổi identity headers, cần chứng minh trusted forwarding chain; không ghi raw bearer token hoặc PII vào incident report.

## 38. Tình huống D — Ingress 404 `NR` do sai `:authority`

**Triệu chứng:** Client external gọi `GET /api/items` nhưng dùng `Host: api.internal.example` trong khi ingress effective virtual host chỉ nhận `inventory.example.com`. Ingress access log `req-D04`: `404 NR details=route_not_found route=- upstream_host=-`. Destination sidecar và app không thấy request.

**Suy luận:** request có thể **đã tới ingress TCP/HTTP**, nhưng **không match route** tại gateway. Lỗi không nằm ở backend app availability.

**Kiểm tiếp:** actual SNI/Host/`:authority`, Gateway/VirtualService binding, listener/filter chains, domain matching/rewrite và config sync. Không đổi DestinationRule subset khi request chưa có route.

## 39. Tình huống E — `UH` 503 vì subset canary rỗng

**Triệu chứng:** Service và Deployment inventory ổn; direct PodIP trả HTTP 200. VirtualService route canary đến subset `v2`; DestinationRule `v2` match label `version: v2` nhưng Pods được deploy có `version: canary`. Source Envoy log `req-E51`: `503 UH details=no_healthy_upstream cluster=outbound|8080|v2|inventory...`.

**Suy luận:** cluster tồn tại nhưng **không có endpoint hợp lệ** theo subset, không phải toàn Service không có Pod. Source proxy tạo local 503 trước app.

**Kiểm tiếp:** effective cluster/EDS, Pod labels/EndpointSlice readiness, DestinationRule subset, policy/locality/outlier detection, xDS sync. Owner xác nhận label/route contract rồi đề xuất change với rollback; không gán endpoint bằng tay không kiểm soát.

## 40. Tình huống F — `UF` 503 do mTLS upstream handshake

**Triệu chứng:** Source proxy có upstream endpoint `10.244.8.17:8080` và tạo `503 UF`. Upstream transport failure reason/capture cho thấy TLS handshake alert, destination proxy log có identity/trust error; TCP SYN/SYN-ACK đã hoàn tất.

**Suy luận:** packet đạt transport peer, **lỗi TLS/mTLS** có cơ sở hơn “DNS hỏng” hay “backend app trả 503”. Một network policy drop cũng có thể gây `UF` nếu không có bằng chứng TLS alert; ở đây alert làm giả thuyết trust mạnh hơn.

**Kiểm tiếp:** TLS origination mode, PeerAuthentication/DestinationRule compatibility, trust domain/CA/SAN/certificate lifecycle, workload identity; không in private key và không đổi mTLS PERMISSIVE ngoài change control.

## 41. Tình huống G — `UO` 503 vì circuit breaker/queue overflow

**Triệu chứng:** Trong peak traffic, Source Envoy log nhiều `503 UO`, `upstream_cluster=inventory-v2`; Envoy cluster metrics `upstream_rq_pending_overflow` tăng, active connections/pending queue ở giới hạn. Backend app CPU cao nhưng có request vẫn 200.

**Suy luận:** proxy từ chối một số requests do **resource/circuit breaker policy** trước khi có upstream attempt đầy đủ, không đồng nghĩa backend chủ động trả 503. Hiện tượng có thể do load, limits quá thấp hoặc retries làm bão hòa.

**Kiểm tiếp:** connection pool limits, concurrency, upstream pending/active counters, backend capacity, retry rate, client load pattern. Không tăng limits hay tắt circuit breaker ngẫu nhiên vì có thể chuyển overload sang backend.

## 42. Tình huống H — `UT` 504 sau retry: backend có nhận request

**Triệu chứng:** Client thấy 504 sau deadline. Source Envoy `req-H90` ghi `UT`/upstream timeout và attempt count 3; backend log ghi cùng request ID trên hai Pods, mỗi handler xử lý chậm 3–5 giây, proxy route timeout 2 giây mỗi attempt hoặc budget tổng tùy cấu hình.

**Suy luận:** proxy **có gửi request tới upstream**, có thể nhiều lần; 504 có thể là **proxy local timeout sau upstream attempts**, không tự là backend app trả 504. Việc retry một non-idempotent method có thể tạo side effects nếu cấu hình sai.

**Kiểm tiếp:** exact effective route timeout/retry policy, per-attempt timing, backend DB/CPU, client deadline propagation, cancellation behavior, request idempotency. Không tăng retry vô hạn vì có thể khuếch đại quá tải.


## 43. Tình huống I — HTTP 200 nhưng route chọn nhầm backend v1

**Triệu chứng:** Contract canary yêu cầu requests có `x-canary: true` phải đến inventory-v2. Client vẫn nhận `200` nhưng response body có field `build=v1` và lỗi chức năng cũ. Source proxy access log cho `req-I04`:

```text
authority=inventory.shop.svc.cluster.local
path=/api/items
route=inventory-default
cluster=outbound|8080|v1|inventory.shop.svc.cluster.local
upstream_host=10.244.5.11:8080
status=200 flags=- details=via_upstream
```

**Suy luận:** proxy đã **chọn cluster v1**, nhưng “misroute” chỉ xác định khi biết client thực sự gửi header canary và effective route config phải match v2. Có thể gateway/load balancer đã strip header, route order đặt default trước canary, header match có khác kiểu chữ/giá trị, hoặc rollout chưa đồng bộ.

**Kiểm tiếp:** actual request headers tại source proxy (chỉ metadata đã redact), route match order và effective xDS, VirtualService host/path/gateway, app request ID/Pod identity. Nếu split 90:10 được thiết kế, một request đi v1 **không tự sai**; cần chứng minh header-based exclusive rule.

## 44. Tình huống J — Egress proxy báo `via_upstream 502` nhưng lỗi thực ở external gateway

**Triệu chứng:** `checkout` gọi external payment API. Source sidecar log `502 flags=- details=via_upstream upstream_cluster=egress-gateway`. Egress gateway log `req-J52` ghi `UF`, `upstream_host=203.0.113.10:443`, `upstream_transport_failure_reason=...TLS...`. External API không thấy HTTP request.

**Suy luận:** source sidecar chỉ **chuyển tiếp lỗi từ egress gateway**; gateway mới là chặng ghi nhận upstream connection/TLS failure. Không gọi “checkout tạo 502” hoặc “payment backend trả 502” khi HTTP request chưa tới app ngoài.

**Kiểm tiếp:** egress gateway effective TLS origination settings, external hostname/SNI/cert/CA trust, DNS/route, firewall, gateway identity, actual TLS alert. IP `203.0.113.10` là ví dụ; không tự thêm allow-all egress/`ServiceEntry` wildcard để thử.

## 45. Tình huống K — Ambient ztunnel chặn ở L4, không có 403

**Triệu chứng:** Hai Pods ambient-enabled; client TCP connect timeout/reset tới backend. Không có Envoy HTTP access log nào từ Pod nguồn (vì không injected sidecar) và waypoint cũng không thấy request. Ztunnel telemetry/agent log tại chặng liên quan cho thấy L4 deny/identity không được chấp nhận.

**Suy luận:** không thể đòi `403 RBAC` trong L7 khi **request bị chặn trước HTTP** ở L4. Nếu không có waypoint L7 trên path, việc thiếu HTTP route log là bình thường. Tên lỗi trong ztunnel telemetry phụ thuộc Istio version, không áp các Envoy `RESPONSE_FLAGS` như cùng một schema.

**Kiểm tiếp:** namespace workload enrollment, ztunnel route/HBONE peer identities, L4 policy scope, waypoint association/targetRefs, direct app socket/ztunnel connection metrics và logs. Không inject sidecar vào tất cả Pods chỉ để có access log.

## 46. Tình huống L — TLS passthrough: gateway không biết HTTP 403

**Triệu chứng:** Client thấy `HTTP 403` khi gọi `api.example.com` HTTPS. Gateway chỉ chuyển TCP/TLS theo SNI, không terminate TLS; logs có `downstream_cx_total`, upstream destination IP, byte counts và kết thúc connection, **không có HTTP response code**. Backend TLS terminator/app ghi request ID và 403.

**Suy luận:** gateway có thể **đã forward đúng TCP stream** nhưng không thể quan sát HTTP payload bên trong TLS. Thiếu code 403 ở gateway log **không chứng minh bypass hoặc mất telemetry** khi traffic là passthrough.

**Kiểm tiếp:** SNI→cluster routing, TCP connection/certificate on backend, capture encrypted handshake/bytes, backend HTTP log, client result. Nếu yêu cầu chẩn đoán L7 chính sách ở gateway thì phải xác định liệu gateway **có terminate TLS** trong thiết kế hay không, không tự sửa để giải mã.

## 47. Tình huống M — Một request ID có nhiều upstream attempts

**Triệu chứng:** Client thấy một `GET /api/items` trả 200, source proxy ghi `req-M77` và `upstream_request_attempt_count=3` (nếu được xuất). Backend A/B logs có cùng ID ba lần, một attempt 503, một reset và một 200; source upstream cluster 5xx counters tăng trong khi downstream client 5xx không tăng.

**Suy luận:** một downstream request đã được **retry**, không nhất thiết có ba client requests. Metrics `upstream_rq_5xx` đo attempts theo upstream cluster có thể tăng dù cuối cùng client nhận 200.

**Kiểm tiếp:** effective retry policy, per-attempt hosts/reasons, idempotency, timeout budget, request ID propagation, LB selection and backend logs. Tránh kết luận “proxy gửi nhầm backend” chỉ vì attempts trải qua nhiều endpoints nếu retry policy cho phép.

## 48. Tình huống N — Proxy rewrite path khiến backend 404, không phải `NR`

**Triệu chứng:** Client gọi `GET /api/items` và source route match `inventory-v2`. Envoy rewrite `/api/items` thành `/v2/items`; backend app v2 chỉ có handler `/items` nên trả 404. Source Envoy log `status=404 flags=- details=via_upstream route=inventory-v2 upstream_host=10.244.8.17`; app log ghi `GET /v2/items → 404`.

**Suy luận:** route **đã match**, upstream **đã được gọi**, 404 là **ứng dụng trả vì path sau rewrite** — khác hẳn `NR/route_not_found` local 404. Không kiểm route rewrite và backend paths sẽ dẫn tới việc sửa sai Kubernetes Service hoặc firewall.

**Kiểm tiếp:** VirtualService rewrite, actual `:path` trước và sau tại proxy/app, proxy effective config, handler paths, HTTP redirect/route precedence. Chỉ owner sửa path contract với kiểm thử backward compatibility.

## 49. Tình huống O — Control plane config mới nhưng proxy chưa sync

**Triệu chứng:** VirtualService đã thay route canary từ v1 sang v2, `kubectl get virtualservice` cho state mới. Pod checkout ở node A vẫn ghi route/cluster v1, còn node B ghi v2. `istioctl proxy-status` hoặc agent logs cho thấy checkout proxy node A còn **STALE/NACK** tài nguyên route/cluster.

**Suy luận:** “Manifest đúng” chưa đủ; request trên node A có thể dùng **effective xDS config cũ** do sync lỗi, version skew hoặc invalid config. Đây không phải nhất thiết traffic bị thiết bị mạng chuyển sai.

**Kiểm tiếp:** resource version/nonce/ACK-NACK của proxy, config revision labels, proxy image/control-plane versions, xDS connectivity/reconciliation errors, effective route/cluster trên cả nodes, request IDs và timestamps. Không restart cả mesh hoặc delete proxies ngay; phải nắm nguyên nhân NACK, owner và rollback.

## 50. Tình huống P — Pod bypass mesh, đi thẳng backend nhưng bị quy cho sidecar

**Triệu chứng:** Ở một Pod không injected sidecar (hoặc được exclude outbound port/IP), ứng dụng gọi direct PodIP và nhận 403 từ app. Nhóm chẩn đoán tìm `istio-proxy` access log không thấy rồi nói mesh đã drop request. Client TCP/HTTP capture và backend app log trùng request ID.

**Suy luận:** flow **không đi qua proxy đang được tìm**. Vì không có sidecar/waypoint trên path, **không thể yêu cầu proxy log** cho request đó; 403 từ app theo bằng chứng.

**Kiểm tiếp:** Pod annotations, namespace injection/ambient enrollment, excluded inbound/outbound ports, actual destination IP, kube-proxy/CNI, iptables redirect, proxy/container presence và backend logs. Không thêm sidecar chỉ để log request khi chưa xác định security/traffic impact.

### 50.1. Bảng tóm tắt các tình huống A–P

| Ca | Triệu chứng nổi bật | Ranh giới có bằng chứng mạnh |
| --- | --- | --- |
| A | 403 RBAC local ở source | Source sidecar |
| B | Source thấy upstream 403, destination RBAC local | Destination proxy |
| C | Backend app ghi 403 cùng request ID | App authorization |
| D | Ingress `NR`/404 | Gateway route matcher |
| E | `UH`/503 cho subset rỗng | Cluster endpoint eligibility |
| F | `UF`/503 và upstream TLS alert | mTLS/transport giữa proxies |
| G | `UO`/503 và pending overflow | Proxy circuit-breaker limits |
| H | `UT`/504, retry attempts đã tới app | Timeout/retry budget |
| I | HTTP 200, source chọn v1 sai contract | Effective route/header match |
| J | Egress gateway `UF`, source `via_upstream 502` | Egress gateway→external TLS |
| K | Ambient L4 deny, không HTTP 403 | ztunnel/identity policy |
| L | TLS passthrough, gateway không có HTTP status | Backend L7, gateway chỉ L4/TLS |
| M | Một ID có ba upstream attempts | Retry amplification, not 3 clients |
| N | App 404 sau path rewrite | Upstream application/route rewrite |
| O | xDS proxy stale sau config change | Control-plane/sidecar sync |
| P | Bypass proxy, app vẫn trả 403 | Direct path/app, không mesh sidecar |


## 51. Lab tổng hợp: từ hai proxy logs đến điểm từ chối chính xác

### 51.1. Topology, quyền và mục tiêu

Trong **lab có quyền truy cập**, giả định ba workloads thuộc namespace `shop`:

```text
checkout-0 (source app + Envoy sidecar)
    |
    | HTTP GET /api/items, :authority=inventory.shop.svc.cluster.local
    v
source Envoy outbound
    |
    +----> inventory-0 (destination Envoy inbound + app)
    |
    +----> inventory-1 (destination Envoy inbound + app)

VirtualService: traffic inventory → subset v1/v2
DestinationRule: subsets v1 and v2
AuthorizationPolicy: restrict inventory access by identity/path
```

Bạn được cấp RBAC **read-only** để xem Service/Pods/VirtualService/DestinationRule/AuthorizationPolicy và `kubectl logs` của đúng ba Pods; được phép tạo **một GET /api/items chỉ đọc** với timeout trong lab. Không được sửa manifests, thay policy, restart proxy hoặc bật full payload logging. Nếu Envoy access logging chưa được cấu hình, sử dụng **dataset giả định** dưới đây thay vì tự bật log production.

**Mục tiêu:** với mỗi request, xác định (a) source proxy có local deny không, (b) có chặng destination proxy không, (c) backend app có nhận không, (d) route/cluster/host thực có đúng contract hay không, (e) metrics nào hỗ trợ hay phản bác kết luận.

### 51.2. Bước 1 — Đặt run ID và snapshot phạm vi

```text
run_id=MESH-TRACE-001
window=2026-12-08T09:14:00Z..2026-12-08T09:16:00Z
source_pod=checkout-0, source_namespace=shop, source_node=worker-a
destination_service=inventory.shop.svc.cluster.local:8080/TCP
expected_request=GET /api/items, HTTP Host inventory.shop.svc.cluster.local
expected_identity=spiffe://cluster.local/ns/shop/sa/checkout
retry_budget=as effective route config, record observed attempts
log_policy=access log metadata only; no credentials or raw bodies
max_probe=one approved read-only GET; 3s connect, 12s total timeout
```

Đây là **giá trị giả định**; thời gian, namespace, identity, đường đi và endpoint phải thay từ môi trường có quyền. Không tự ghi `Authorization`/JWT/PII/headers nhạy cảm vào ticket. Với timestamps nhiều nodes, lưu đồng hồ UTC và clock offsets khi có.

### 51.3. Bước 2 — Read-only config and endpoints

```bash
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get svc inventory -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=inventory -o wide

# Các custom resources phải tồn tại và người dùng có quyền đọc.
kubectl -n shop get virtualservice -o wide
kubectl -n shop get destinationrule -o wide
kubectl -n shop get authorizationpolicy -o wide

# Chỉ khi checkout-0 có Envoy sidecar và CLI tương thích:
istioctl proxy-status
istioctl proxy-config routes checkout-0 -n shop
istioctl proxy-config clusters checkout-0 -n shop
istioctl proxy-config endpoints checkout-0 -n shop
```

Tự ghi lại **expected route/subset**, Pod labels, endpoint addresses/ready state, xDS sync của source/dest và timeout/retry configuration. Nếu chạy ambient thay sidecar, không áp bừa `istioctl proxy-config routes checkout-0`; xác định ztunnel/waypoint thực và dùng telemetry phù hợp.

### 51.4. Bước 3 — Một probe nhỏ và kết quả ứng dụng

```bash
# Chỉ khi endpoint thực sự read-only và source Pod có curl.
kubectl -n shop exec checkout-0 -c checkout -- curl -sS \
  -o /dev/null --connect-timeout 3 --max-time 12 \
  -H 'x-request-id: lab-req-001' \
  -w 'code=%{http_code} peer=%{remote_ip} total=%{time_total}s\n' \
  'http://inventory.shop.svc.cluster.local:8080/api/items'
```

**Request ID trong header chỉ nên tự đặt trong lab có phép**, tránh gây giả mạo trace IDs hoặc va chạm correlation của production. Một số proxies rewrite/sanitize IDs, nên phải xác minh giá trị đã đi qua từng hop thay vì mặc định. Với `kubectl exec`, container `checkout` có thể tên khác hoặc không có curl; không cài tool/khởi chạy debug Pod privileged để ép test.

### 51.5. Bước 4 — Thu ba nguồn log trong cùng cửa sổ

```bash
kubectl -n shop logs checkout-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c istio-proxy \
  --since=10m --tail=200
kubectl -n shop logs inventory-0 -c inventory \
  --since=10m --tail=200
```

Nếu có nhiều backend Pods, theo upstream host được chọn để đọc **đúng inventory Pod**, không chỉ Pod `inventory-0`. Nếu có gateway/waypoint, thêm đúng proxy đó vào chuỗi. Đọc logs sau khi probe kết thúc và chọn absolute incident window khi cần; `--since=10m` là ví dụ, không đủ cho incident cũ.

### 51.6. Dataset A — Bị từ chối ở destination proxy

```text
Client:
  09:14:02.340Z lab-req-001 GET /api/items → HTTP 403

Source Envoy outbound:
  09:14:02.342Z lab-req-001 status=403 flags=-
  details=via_upstream route=inventory-default
  cluster=outbound|8080||inventory.shop.svc.cluster.local
  upstream_host=10.244.8.17:8080

Destination Envoy inbound (inventory-0):
  09:14:02.344Z lab-req-001 status=403 flags=RBAC
  details=rbac_access_denied_matched_policy[...]
  upstream_host=- duration_ms=1

Inventory application:
  09:14:02..09:14:03Z no entry lab-req-001
  known healthy requests in same window are logged
```

**Lời giải:** source `via_upstream` chỉ nghĩa HTTP 403 được trả từ **next hop**, không đồng nghĩa backend app. Destination inbound `RBAC` tạo local deny trước app và không có upstream host, nên hướng mạnh là **authorization tại destination Envoy**. Xác minh đúng identity/method/path/AuthorizationPolicy và effective RBAC; app log vắng là bằng chứng hỗ trợ khi độ phủ logging đã được kiểm.

### 51.7. Dataset B — 200 nhưng request vào sai subset

Giả sử contract: có header `x-canary: true` thì route phải chọn v2.

```text
Client:
  09:15:00.100Z lab-req-002
  GET /api/items, x-canary:true → HTTP 200

Source Envoy outbound:
  lab-req-002 status=200 details=via_upstream flags=-
  route=inventory-default
  cluster=outbound|8080|v1|inventory.shop.svc.cluster.local
  upstream_host=10.244.5.11:8080

Inventory-v1 backend app:
  lab-req-002 200 build=v1

VirtualService desired config:
  Rule 1: x-canary exact 'true' → v2
  Rule 2: default → v1
```

**Lời giải:** bằng chứng **request được route tới v1**. Để gọi “sai”, cần xác nhận **header thật sự tới source proxy** và effective VirtualService rule order vẫn ưu tiên canary. Nếu header bị loại ở upstream gateway hoặc proxy config đã cũ, việc v1 được chọn là kết quả của **inputs/config hiệu lực khác mong muốn**, không nhất thiết LB algorithm sai. Kiểm headers đã redact, `proxy-config routes`, proxy sync, route rewrite/match, Pod labels và EDS.

### 51.8. Dataset C — 503 có host được chọn nhưng chưa chắc app đã phản hồi

```text
Source Envoy:
  lab-req-003 status=503 flags=UF
  details=upstream_reset_before_response_started{...}
  cluster=outbound|8080|v2|inventory.shop.svc.cluster.local
  upstream_host=10.244.9.21:8080

Destination:
  no HTTP access log lab-req-003

Transport telemetry:
  TCP SYN/SYN-ACK completed, then upstream TLS alert
```

**Lời giải:** Envoy đã chọn upstream host nhưng **không nhận được valid upstream HTTP response**; local 503 do connection setup/transport failure là khả năng mạnh. TLS alert gợi ý mTLS/certificate/trust mismatch. App absence không đủ tự chứng minh; xem proxy TLS listener logs và packet/transport metadata, không gọi backend app trả 503.

### 51.9. Mẫu bảng người học phải điền

| Request | Proxy tạo final code | Backend app có nhận? | Route/cluster đúng? | Mức chắc chắn |
| --- | --- | --- | --- | --- |
| `lab-req-001` | Destination proxy local RBAC 403 | Chưa thấy; thiếu log là supporting evidence | Route tới destination đúng | Mạnh nếu authz/log coverage đã xác minh |
| `lab-req-002` | Backend app 200 | Có, v1 app log | Chọn v1; có thể sai contract | Cần actual header và effective route |
| `lab-req-003` | Source proxy local 503 do UF | Chưa chứng minh app nhận | Cluster/host đã chọn, transport fail | Mạnh hơn nếu TLS alert correlated |

Người học cần ghi **các giả thuyết cạnh tranh còn mở**, không cố ép mọi dữ liệu vào một root cause duy nhất.

### 51.10. Đối chứng metrics và kết luận

Trong cùng cửa sổ:

- `istio_requests_total{response_code="403"}` theo `reporter=source` và `destination` có thể cùng tăng cho `req-001`; **không cộng thành hai requests**.
- Destination RBAC deny counter tăng (nếu có) hỗ trợ local denial, nhưng cần chắc metrics đúng proxy/container và không bị reset.
- Source downstream 200 có thể tăng cho `req-002`, nhưng actual route/cluster phải đến từ access log/trace.
- `upstream_cx_connect_fail`/TLS failures của v2 cluster có thể tăng cho `req-003`; đừng cộng connection errors vào số HTTP requests.

Viết kết luận: “**Điểm cuối có bằng chứng** là ...; **chặng có khả năng tạo lỗi** là ...; **điều chưa chắc** là ...; **phép quan sát tiếp** là ...; **owner** là ...”. Giữ request ID, timestamps, source/destination Pod UIDs, response flags/details và redact metadata nhạy cảm.

### 51.11. An toàn, thu hẹp phạm vi và đo lại

Sau khi owner sửa policy/route/mTLS trong maintenance window và có rollback plan, dùng **run ID mới**, cùng source/Host/path/headers, cùng timeout, mTLS mode và route contract; thu lại client status, source/dest proxy logs, actual backend app identity và error rates. Không tạm tắt global AuthorizationPolicy hoặc mở Envoy admin service công khai chỉ để nhanh có log.


## 52. Bài tập tự kiểm tra có đáp án

### Bài 1 — 403 có đủ chứng minh backend từ chối?

Client thấy HTTP 403, không có request ID. **Đáp án:** không. Có thể client-side proxy, source/destination sidecar, ingress/waypoint, external auth hoặc app. Cần correlation ID/timestamp, response flags/details, upstream host và logs tiếp theo.

### Bài 2 — `RBAC` tại source proxy

Source log `status=403 flags=RBAC upstream_host=-`. **Đáp án:** nghi proxy-local authz deny trước upstream. Kiểm policy/filter effective, identity, rule, destination log coverage; không sửa route backend để chữa 403.

### Bài 3 — Source `via_upstream` 403, destination `RBAC` 403

**Đáp án:** destination proxy có khả năng tạo local 403; source chỉ forward upstream proxy response. Không đồng nghĩa app inventory trả 403.

### Bài 4 — Destination proxy `via_upstream` 403 và app log cùng ID

**Đáp án:** backend app thực đã nhận và trả 403 theo bằng chứng; kiểm app authorization/claims. Không đổ cho Istio AuthorizationPolicy chỉ vì status 403.

### Bài 5 — Ingress `NR`/404 và upstream_host trống

**Đáp án:** nghi no matching route/virtual host tại ingress, chưa chọn upstream. Đọc actual `:authority`/path/SNI/listener và gateway effective route. Không gọi backend “Not Found” khi request chưa tới nó.

### Bài 6 — `UH`/503 có route nhưng không healthy endpoint

**Đáp án:** route đã chọn cluster nhưng không có eligible healthy upstream. Kiểm EDS, subset labels, endpoint readiness, outlier ejection và xDS sync; direct PodIP có thể thành công.

### Bài 7 — `UF`/503 có `upstream_host=10.244.8.17`

**Đáp án:** proxy đã chọn host nhưng connection setup/upstream connection failed; chưa chứng minh app trả 503. Kiểm SYN/ACK, TLS/mTLS/transport error, listener/NetworkPolicy.

### Bài 8 — `UO`/503 vào giờ cao điểm

**Đáp án:** nghi upstream overflow/circuit breaker limits. Kiểm pending/active connections, overload/backpressure, retry amplification và app capacity; không tắt circuit breaker ngẫu nhiên.

### Bài 9 — `UT`/504 và upstream app có request ID

**Đáp án:** timeout có thể do proxy deadline khi app chưa trả kịp; app đã thấy request. Kiểm route timeouts/retries, DB spans, cancellation/idempotency, không tự gọi packet đã bị firewall chặn.

### Bài 10 — `503 flags=- details=via_upstream`

**Đáp án:** có bằng chứng proxy chuyển response upstream, nhưng upstream có thể là **gateway hoặc destination sidecar** tạo local 503. Tiếp tục lần theo next hop; chưa quy đến ứng dụng nếu không có app log.

### Bài 11 — Một request có hai reporter metrics

`istio_requests_total` có một sample source và một sample destination cho cùng 403. **Đáp án:** đây có thể là cùng RPC được hai proxies báo cáo, không đếm thành hai requests. Lọc reporter theo mục tiêu đo.

### Bài 12 — Metrics query rỗng nghĩa không có lỗi?

**Đáp án:** không. Có thể thiếu exporter, labels khác, bị sampling/filter, incorrect time window hoặc proxy không L7. Kiểm target/telemetry configuration và access logs.

### Bài 13 — `duration_ms=1` chứng minh local reply?

**Đáp án:** không. Một upstream gần cũng có thể trả nhanh. Dùng flags/details, upstream attempt, route/cluster, next-hop logs để xác nhận.

### Bài 14 — Trạng thái HTTP 200 nhưng backend sai version

Client expected v2, source log cluster v1, app v1 cùng ID trả 200. **Đáp án:** chứng minh actual v1 selection; cần kiểm expected route contract, actual match headers và effective config trước khi kết luận bug.

### Bài 15 — Weight 90:10, ba requests đều vào v1

**Đáp án:** chưa chứng minh sai phân phối; mẫu nhỏ và affinity/keep-alive có thể làm lệch. Dùng telemetry tự nhiên có mẫu đủ lớn, ghi routing policy/connection behavior.

### Bài 16 — `:authority` khác hostname TLS SNI

**Đáp án:** hai thông tin dùng ở các lớp khác nhau; Listener/filter chain/TLS route có thể match SNI, HTTP virtual host match `:authority` sau TLS termination. Kiểm actual fields và proxy protocol mode.

### Bài 17 — Proxy route v2 nhưng cluster v1

**Đáp án:** bất thường theo contract, cần xem actual effective route action, per-attempt upstream cluster, EnvoyFilter/rewrite, config sync và log format. Không suy một field là root cause nếu từ nhiều attempts/hops.

### Bài 18 — DestinationRule subset v2 không có Pods labels `version=v2`

**Đáp án:** cluster subset có thể không có endpoint eligible và trả `UH`. Xác minh DestinationRule/Pod labels/EDS/outlier; không sửa Service DNS.

### Bài 19 — App viết `build=v1`, proxy cluster v2

**Đáp án:** có thể Pod label v2 nhưng image/build v1, app log version stale hoặc flow/log khác. Ghép upstream IP tới Pod UID/image/digest, labels và request ID.

### Bài 20 — ConfigMap/VirtualService đúng, proxy vẫn route cũ

**Đáp án:** desired config chưa chắc effective xDS state đã sync. Kiểm `istioctl proxy-status`/proxy-config, agent NACK/STALE, revision và node-specific state, không restart mesh đại trà.

### Bài 21 — Một client request, ba backend logs cùng ID

**Đáp án:** có thể retries/mirrors hoặc client tự gửi nhiều lần. Kiểm source downstream request count, upstream attempt counts, retry/mirror policy, timestamps và idempotency.

### Bài 22 — Mirror nhận request nhưng client trả response từ v1

**Đáp án:** mirror thường không quyết định downstream response chính. Backend shadow nhận request không chứng minh route tới client bị đổi.

### Bài 23 — TCP thành công, `UF` kèm upstream TLS alert

**Đáp án:** nghi mTLS/certificate/peer identity/transport socket mismatch; đã vượt qua một phần TCP routing. Không gán chung “network timeout” và không disable validation để chữa.

### Bài 24 — `AuthenticationPolicy` không tồn tại ở namespace nguồn

**Đáp án:** không loại policy ở destination/gateway/mesh root namespace hoặc external auth, và tên CRD thực của Istio có thể là `AuthorizationPolicy`/`RequestAuthentication`/`PeerAuthentication`. Kiểm đúng resource scope và version.

### Bài 25 — Ztunnel L4 deny, không thấy HTTP 403

**Đáp án:** connection bị chặn trước HTTP có thể reset/timeout; ztunnel L4 không nhất thiết có HTTP access logs. Kiểm L4 identity/policy/HBONE và waypoint nếu thực sự trên path.

### Bài 26 — Pod ambient không có sidecar

**Đáp án:** có thể đúng thiết kế ambient. Kiểm enrollment, ztunnel/waypoint association, traffic path và telemetry; không gọi injection lỗi chỉ vì thiếu container `istio-proxy`.

### Bài 27 — Gateway TLS passthrough không ghi HTTP status

**Đáp án:** khi không terminate TLS/HTTP, gateway không đọc được status bên trong. Kiểm backend L7 log, SNI-based TCP route và encrypted transport; không tự decrypt live payload.

### Bài 28 — Linkerd proxy không có Envoy `%RESPONSE_FLAGS%`

**Đáp án:** không giả định Linkerd dùng Envoy formatter. Dùng Linkerd proxy metrics/policy reasons, inbound/outbound logs và app traces theo version.

### Bài 29 — Source log không có request ID, app có

**Đáp án:** request ID có thể được tạo tại gateway hoặc app, không truyền/được sanitize; thử ghép time, source/dest tuple, trace/span hoặc app correlation theo quyền, không bịa ID.

### Bài 30 — Client kết thúc connection trước backend response

**Đáp án:** downstream close/reset có thể do client deadline/cancel, proxy timeout hoặc network path; xem downstream termination details, app latency/trace và packet FIN/RST. Không tự suy “backend chưa nhận”.

### Bài 31 — `grpc-status=7` và HTTP/2 `:status=200`

**Đáp án:** gRPC request có status PERMISSION_DENIED dù HTTP 200; kiểm trailers, identity/authz ở mesh và app, không báo mọi request 200 thành công.

### Bài 32 — Proxy logs không có request sau khi bật sampling 1%

**Đáp án:** absence có thể do sampling; dùng metrics/trace sampling configuration và bounded test theo quyền. Không tăng full payload logging đột ngột trên production.

### Bài 33 — `UPSTREAM_HOST` trống nhưng response 403

**Đáp án:** có thể là local deny trước upstream, nhưng cũng có thiếu formatter/metadata; kiểm `RESPONSE_CODE_DETAILS`/`RBAC`/ext_authz và next-hop evidence trước kết luận.

### Bài 34 — Egress gateway không có log, source `NR`

**Đáp án:** source proxy có thể từ chối trước khi gọi egress; cũng có thể log gateway không bật. Kiểm source route/ServiceEntry, gateway association, logging coverage, không vội sửa external DNS.

### Bài 35 — `bpftool/tcpdump` không thấy HTTP path trên đường HBONE

**Đáp án:** L4 tunnel/mTLS mã hóa payload và điểm capture không có L7; dùng waypoint/app logs/trace khi được phép, hoặc L4 connection metadata để khoanh.

### Bài 36 — Một upstream cluster counter tăng nhưng proxy Pod vừa restart

**Đáp án:** counters có thể reset/instance đổi. Ghi proxy UID/uptime/cluster identity trước khi tính delta; không coi số âm là “events biến mất”.

### Bài 37 — Query PromQL `rate(...[5m])` cho 403 = 0,2

**Đáp án:** khoảng **0,2 request events/giây theo series đã chọn**, không phải “0,2 request”. Nhân 300 giây chỉ là ước lượng trong giả định rate ổn định; cần chú ý series/reporters và resets.

### Bài 38 — `tcpdump` thấy SYN nhưng access log HTTP không có

**Đáp án:** TCP packet có thể chưa tới HTTP filter, TLS fail, traffic dùng TCP passthrough, sai proxy, log disabled hoặc capture hook khác. Cần transport/TLS/filter chain evidence, không suy app đã xử lý.

### Bài 39 — Cần đề xuất sửa AuthorizationPolicy

**Đáp án:** chỉ sau khi khoanh đúng policy/proxy/identity, owner phê duyệt phạm vi hẹp, security review, rollback, test positive/negative traffic và hậu kiểm. Không sửa ALLOW-all chỉ để thử.

### Bài 40 — Sau sửa một GET trả 200, đủ chứng minh hết lỗi?

**Đáp án:** chưa. Kiểm đúng route/subset/backend, cả loại request bị lỗi, source/node/namespace, mTLS/identity, metrics/error rates, retries và negative authorization tests; đo lại có giới hạn theo cửa sổ tương đương.


## 53. Câu hỏi thường gặp khi chẩn đoán bằng proxy telemetry

### 53.1. Chỉ thấy HTTP 403, nên xem AuthorizationPolicy đầu tiên?

Trước hết xem **nguồn tạo response**. 403 có thể từ app/backend, gateway, source/destination RBAC hoặc external auth. Đọc source proxy `RESPONSE_FLAGS`/`CODE_DETAILS`, lần theo upstream proxy và app logs theo request ID. Chỉ sau khi có evidence local RBAC deny ở một chặng mới ưu tiên AuthorizationPolicy/identity tại chặng đó.

### 53.2. Vì sao `kubectl get virtualservice` đúng nhưng request vào cluster khác?

VirtualService là desired config; proxy có thể chưa sync xDS, request match host/header/path khác, route order ưu tiên khác, có rewrite, retry/failover, proxy ở namespace/mesh revision khác hoặc caller bypass. Kiểm **effective route tại đúng proxy** và actual match inputs cho request, không lấy manifest làm bằng chứng duy nhất.

### 53.3. `NR` có giống `UH` không?

Không. `NR` thường cho biết **không có route matching**; `UH` thường nói **route/cluster tồn tại nhưng không có healthy eligible upstream**. Hai trạng thái có thể cùng dẫn tới 4xx/5xx local reply nhưng cần xử lý ở tầng khác.

### 53.4. Source `via_upstream` nghĩa backend application trả mã đó?

Không. “Upstream” của source proxy có thể là ingress/egress gateway, waypoint hoặc **destination sidecar**, tất cả đều có thể tạo local replies trước app. Đọc log **next hop thực theo upstream_cluster/upstream_host**.

### 53.5. Upstream host có IP nghĩa app đã nhận request?

Không. Envoy có thể **chọn upstream endpoint** rồi TCP connect fail, TLS handshake fail hoặc peer reset trước HTTP. Kiểm upstream transport result, destination proxy/access log và app request ID.

### 53.6. HTTP `200` có nghĩa đã route đúng?

Không. App v1 có thể trả 200 khi contract yêu cầu v2; gateway có thể forward tới nhầm service nhưng trả 200. Cần **route_name + upstream_cluster + upstream_host + backend identity/version + expected contract**.

### 53.7. Vì sao source và destination metrics có số 403 bằng nhau?

Một request có thể được **cả hai proxies** báo cáo nếu 403 đến từ destination app/proxy. Không cộng `reporter=source` và `reporter=destination` để lấy request count mà không quy ước. Nếu source local deny, destination reporter thường không thấy request nhưng telemetry thiếu/sampling vẫn là khả năng.

### 53.8. Một `UF` lúc mTLS có đồng nghĩa CA bị sai?

Không tuyệt đối. `UF` chung hơn TLS; có thể TCP connect fail, backend reset, policy/network lỗi. Nếu có TLS alert/upstream transport failure reason và identity/cert logs phù hợp, mới nâng mức tin cậy giả thuyết mTLS/trust. Không in private keys hoặc tắt verification.

### 53.9. Nếu access logging tắt, có phải phải bật ngay trên mọi sidecar?

Không. Full logging có thể tăng CPU/IO, cardinality và lộ headers/paths. Ưu tiên **telemetry hiện có, targeted logging, request ID/trace sampling, proxy stats và test nhỏ**. Nếu bật thêm trường, cần owner/security approval, TTL, retention, redaction và rollback.

### 53.10. Có thể dùng packet capture để biết ai tạo HTTP 403 không?

Chỉ nếu HTTP payload **đọc được** ở điểm capture và protocol cho phép. Trong mTLS/HBONE/TLS passthrough, pcap thường chỉ thấy encrypted bytes/SEQ/ACK; không đọc được status/route/policy. Nên dùng L7 proxy/app logs/trace, pcap để xác nhận TCP/TLS packet path và resets.

### 53.11. Vì sao waypoint không có access log nhưng Pod ambient vẫn kết nối tốt?

Traffic có thể **không đi qua waypoint** nếu không gắn/steering theo cấu hình; hoặc waypoint logging chưa bật, hoặc chỉ L4 path. Xác minh namespace/workload enrollment, waypoint association, actual route, ztunnel metrics và app logs. Không áp sidecar/Envoy expectations cho mọi ambient workload.

### 53.12. HTTP `404` ở ingress và app 404 khác nhau thế nào?

Ingress local `404 NR/route_not_found` thường chưa chọn upstream. App `404` có backend log tương ứng, proxy `via_upstream` và upstream host. Cùng mã nhưng **nguyên nhân hoàn toàn khác**; đừng thay Kubernetes Service endpoint nếu gateway chưa match Host/path.

### 53.13. Nếu request ID bị đổi ở gateway, có thể kết luận gì?

Chưa thể ghép bằng một giá trị ID duy nhất. Thu trace/span IDs được truyền, gateway mapping log nếu có, time/5-tuple/authority/path, app correlation; kiểm mTLS/HTTP2 connection reuse và retries. Nếu thiếu khóa ghép đáng tin, ghi **uncorrelated**, không đoán hai dòng là cùng request.

### 53.14. Có nên dùng `istioctl proxy-config secret` để debug cert?

Những thông tin TLS secrets/certificates có thể nhạy cảm. Chỉ owner được phép xem **redacted identity/expiry/trust metadata**, không dump private material. Trong phạm vi read-only thông thường, ưu tiên transport failure reason/agent logs và issuer/subject/expiry summary được phép.

### 53.15. Làm sao phát hiện traffic bypass mesh?

So injection/ambient enrollment, sidecar redirect/exclusions, workload network mode, actual peer/IP, presence of proxy hop, CNI capture và backend logs. **Thiếu log proxy** không tự chứng minh bypass nếu logging disabled; phải xác nhận path thực.

### 53.16. Một upstream counter tăng cùng lúc 503 có chứng minh nguyên nhân?

Chưa đủ. Counter aggregate có thể phục vụ nhiều flows, nhiều retries, reset giữa hai snapshots hoặc thuộc cluster khác. Cần cùng proxy instance/epoch, request time, upstream host/attempt and application outcome. **Tương quan không tự là nhân quả**.

## 54. Mẫu biên bản điều tra và bàn giao

Mục đích biên bản là để kỹ sư khác đọc lại có thể xác minh **đã quan sát proxy nào, mã do ai tạo, request thực đi backend nào** và vì sao chưa thử thay đổi.

```text
INCIDENT / UTC WINDOW:
Source cluster/context, namespace, Pod, node, workload identity:
Client request ID/traceparent and propagation confidence:
Method, :authority/Host, path, SNI, IP:port, TLS/mTLS mode:
Observed client outcome: HTTP code / grpc-status / TCP/TLS errno:
Expected contract: route name, subset/version, endpoint target:
Path type: sidecar, ambient ztunnel/waypoint, ingress/egress, bypass:
First observed proxy, inbound/outbound listener/filter chain:
Each hop's proxy identity/namespace, UTC log times, clock offset:
Each hop's status, response_flags and response_code_details:
Each hop's route_name, upstream_cluster, upstream_host:
Upstream request attempts, retries, mirrored traffic, timeout:
Backend Pod IP/UID/version, app request ID/status/handler:
Effective VirtualService/DestinationRule/AuthorizationPolicy:
Service/EndpointSlice and actual endpoint eligibility if relevant:
xDS proxy-status/revision/config sync, route/cluster/EDS IDs:
L4 mTLS/HBONE identity, transport error, TLS alert if relevant:
Prometheus source/destination reporters, filter labels, window:
Envoy cluster/request/connection counters and instance uptime:
Trace spans/sampling, request IDs mapping across hops:
Packet capture points/filter/snaplen/drops, TCP SYN/ACK/reset:
First hop creating local reply OR last hop forwarding request:
Last point where request/response was observed and next uncertainty:
Evidence limitations: missing logs, sampling, wrong clocks, bypass:
Hypotheses supported and plausible alternatives:
Security/redaction/retention and who can access artifacts:
Responsible owner: mesh/authz/gateway/CNI/app/external:
Approved change, scope and rollback plan if any:
Post-change validation including negative security tests:
CLAIM CONFIDENCE: observed / supported / verified per-hop:
```

### 54.1. Một kết luận có bằng chứng và giới hạn

> “Trong cửa sổ 09:14:02–09:14:03 UTC, client `checkout-0` gửi `GET /api/items` tới `inventory.shop.svc.cluster.local:8080` với ID `req-4a2` và nhận HTTP 403. Source Envoy outbound log có `status=403`, `flags=-`, `details=via_upstream` và chọn upstream `10.244.8.17:8080`. Destination Envoy inbound tại đúng Pod này có cùng ID, `status=403`, `flags=RBAC`, `code_details=rbac_access_denied...`, `upstream_host=-`. App logs tại Pod trong cùng cửa sổ không thấy ID nhưng các healthy request IDs khác được ghi nhận. Bằng chứng hỗ trợ mạnh rằng **destination proxy tạo local 403 trước khi vào app**; cần owner xác minh effective AuthorizationPolicy/identity ở destination. Chưa đủ dữ liệu kết luận mọi workload hoặc toàn mesh bị ảnh hưởng. Không cần thay route/NAT trước khi policy được làm rõ.”

Kết luận này **không gọi 403 là lỗi ứng dụng** chỉ vì source proxy nhìn `via_upstream`, và nêu rõ mức chắc chắn của app-log absence.

### 54.2. Ví dụ báo cáo misroute có HTTP 200

> “Request `req-9b1` mang header canary được client ghi nhận, source proxy chọn `route=inventory-default`, `cluster=v1`, `upstream_host=10.244.5.11:8080` và backend `inventory-v1` trả 200. Desired VirtualService có rule canary→v2. Đây là **mismatch giữa expected và observed route**, nhưng chưa chứng minh lỗi xDS: cần kiểm header đã tới Envoy, thứ tự route effective, gateway strip và proxy config revision trước khi thay policy. Việc nhận 200 không xác nhận đúng phiên bản.”

### 54.3. Một kết luận không đạt

> “Client thấy 503 nên Istio hỏng. Hãy xóa tất cả AuthorizationPolicy, tắt mTLS và restart sidecars để thử.”

Sai vì `503` có thể là `UH`, `UF`, `UO`, `UT` hoặc upstream trả 503; chưa xác định chặng nào tạo response. Đồng thời việc tắt security/restart nhiều workloads làm mất state, có thể gây outage và tăng rủi ro.

### 54.4. Chuyển giao đúng owner thay vì gửi “mesh chập chờn”

| Khoanh bằng chứng | Owner phù hợp | Bằng chứng bàn giao tối thiểu |
| --- | --- | --- |
| No route/VirtualService mismatch | Mesh routing/platform | Actual Host/path, effective route, xDS revision |
| RBAC deny ở source/destination/waypoint | Security/mesh policy | Proxy/identity, matched filter/policy, request ID |
| EDS/subset `UH` | Service discovery/platform/app deployment | Cluster name, healthy endpoints, Pod labels/ready |
| mTLS `UF` | Mesh identity/security | Transport failure reason, peer identity/cert summary |
| Circuit breaker `UO` | Platform capacity/app owner | Cluster limits, pending overflow/traffic rate |
| Timeout `UT` | Mesh+backend app | Attempts, route timeout, backend trace/DB latency |
| Wrong gateway/external cluster | Egress/ingress mesh owner | Gateway route/cluster and actual external endpoint |
| Packet lost after selected upstream | CNI/host network | Two-point capture, route, TCP SEQ/ACK, timestamps |
| Application-generated 403/404/503 | Application team | Backend request ID, handler, auth/data dependency |

Không có quyền sửa cũng vẫn có thể hoàn thành một điều tra chất lượng: báo cáo **mốc packet/log cuối đã thấy**, quyền dữ liệu còn thiếu và đề xuất phép đo cụ thể cho owner.

## 55. Checklist hoàn thành và kết luận

Một cuộc điều tra **log và số liệu proxy để tìm điểm yêu cầu bị từ chối hoặc chuyển sai** đủ chất lượng khi:

1. **Xác định triệu chứng và giao thức:** HTTP/gRPC status, TCP/TLS failure, timeout, request route mismatch hay wrong backend trong đúng UTC window.
2. **Xác định source và path thực:** client Pod/namespace/node, sidecar hay ambient, gateways/waypoints, bypass/TLS passthrough, external LB nếu có.
3. **Khóa request identity:** request/trace ID, Host/`:authority`, SNI, method/path, proxy/transport connection context và retry policy.
4. **Không suy status origin từ code:** phân biệt `RBAC`/`NR`/`UH`/`UF`/`UO`/`UT` và `via_upstream` trên proxy ghi log.
5. **Đọc đúng source proxy outbound log** và ghi status, flags, code details, route, cluster, upstream host, duration, ID/time.
6. **Lần theo next hop** đến gateway/waypoint/destination sidecar và app, không dừng ở nguồn `via_upstream` nếu upstream là một proxy khác.
7. **Chứng minh local reply** bằng filter/policy evidence và thiếu upstream attempt có cơ sở, không lấy app log vắng khi logging không đầy đủ.
8. **Chứng minh route/backend thực** qua actual match inputs, effective route, cluster, EDS endpoint IP/Pod identity và app version/log cùng ID.
9. **Kiểm desired vs programmed state**: VirtualService/DestinationRule/ServiceEntry/AuthorizationPolicy, xDS sync/revision, listener/filter chain/route/cluster/endpoints.
10. **Đọc metrics đúng nghĩa:** reporter source/destination, labels/version, rates vs cumulative counters, retries vs unique downstream requests, proxy counter epoch.
11. **Tôn trọng giới hạn L4/L7:** ambient ztunnel và TCP passthrough không nhất thiết có HTTP logs; HBONE/mTLS traffic có thể mã hóa trong packet capture.
12. **Kiểm nguồn authn/authz:** source principal, mTLS identity, JWT, external authorization, gateway policy và app roles; không gộp mọi 403 là mesh RBAC.
13. **Kiểm các giả thuyết cạnh tranh:** DNS/IP/route/CNI/NetworkPolicy, TCP resets, TLS certificate, endpoint health, circuit breaker, backend queue/DB, timeouts và connection reuse.
14. **Chỉ phép thử nhỏ có quyền:** một GET read-only có timeout, log/metrics hiện có, capture metadata có budget; không dump secrets, bật verbose body logs hay phơi admin endpoints.
15. **Không tự sửa theo phỏng đoán:** không gỡ AuthorizationPolicy, tắt mTLS, nới allow-all egress, restart proxies, flush conntrack hay mở circuit limits thiếu owner/rollback.
16. **Báo cáo có thể tái hiện:** last-seen request hop, proxy tạo local reply hoặc upstream trả code, actual route/backend, evidence IDs, missing telemetry và mức chắc chắn.
17. **Xác minh hậu thay đổi được duyệt:** kiểm **cả positive/negative authorization tests**, đúng route/subset, backend identity, HTTP/gRPC outcome, error rates/retries và không ảnh hưởng traffic khác.

**Điểm cốt lõi:** một **HTTP 403/503/504** chưa nói ai từ chối; một **HTTP 200** chưa nói đã đến đúng backend; một **access log vắng** chưa nói packet bị mất. Trong service mesh, chỉ khi nối được **source proxy → gateway/waypoint (nếu có) → destination proxy → application** bằng **request identity, response flags/details, route/cluster/upstream host, metrics và logs cùng thời gian**, ta mới khoanh được điểm từ chối hoặc điểm chuyển sai. Đó là tư duy **NETWORK_TROUBLESHOOTING**: dùng bằng chứng theo từng lớp DNS → IP/routing → TCP/TLS → HTTP/gRPC, kiểm từng giả thuyết và chỉ thay cấu hình khi đã xác minh nguyên nhân.
