# Phân loại lỗi theo endpoint, bên gọi và nguyên nhân có thể hành động

## 1. Tại sao “API đang có 5% lỗi” chưa đủ để vận hành?

Một nền tảng bán hàng tích hợp với dịch vụ giao vận. Dashboard tổng hợp báo:

> Trong 15 phút vừa qua, 5% HTTP request tới Shipping API trả mã 4xx hoặc 5xx.

Thông tin đó chưa trả lời được các câu hỏi quan trọng:

- **Endpoint nào lỗi?** `POST /v1/shipments` đang thất bại khi tạo vận đơn, hay `GET /v1/shipments/{id}` chỉ trả `404` cho mã không tồn tại?
- **Bên gọi nào chịu ảnh hưởng?** Tất cả đối tác, chỉ một ứng dụng ERP, hay nhóm người dùng vừa nhận SDK mới?
- **Lỗi thuộc loại nào?** Request thiếu trường, token hết hạn, caller vượt quota, gateway timeout hay database không thể commit?
- **Hành động nào hợp lý?** Sửa SDK của đối tác, hỗ trợ cấp lại credential, tăng capacity có kiểm soát, rollback deployment hay đối soát các thao tác có kết quả chưa rõ?
- **Có tác động nghiệp vụ không?** Đã mất đơn, tạo trùng vận đơn, lộ dữ liệu hay chỉ có một đợt scan URI không tồn tại?

Một tỷ lệ lỗi gộp có thể che cả **một sự cố nghiêm trọng ảnh hưởng một operation ít traffic** lẫn **nhiều 4xx dự kiến** không phản ánh chất lượng hạ tầng.

Bài **“Phân loại lỗi theo endpoint, bên gọi và nguyên nhân có thể hành động”** thuộc chương **Khả năng quan sát và vận hành API** của mô-đun `INTEGRATION_API_FUNDAMENTALS`. Trong phạm vi thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, cần quan sát được không chỉ request-response và HTTP, mà cả ý nghĩa lỗi, quyền truy cập, khả năng retry, độ tin cậy và tác động khi tích hợp.

**Mục tiêu:** tạo một hệ thống phân loại có thể dẫn đội vận hành từ **tín hiệu → nhóm ảnh hưởng → giả thuyết nguyên nhân → bước kiểm chứng → hành động an toàn**, đồng thời tránh đưa thông tin riêng tư vào dữ liệu giám sát.

> **Nguyên tắc cốt lõi:** HTTP status giúp phân nhóm phản hồi, nhưng **không tự là root cause**. Cùng một `503` có thể đến từ circuit breaker, hàng đợi quá tải, upstream không khả dụng hoặc cấu hình sai. Root cause phải được suy ra từ bằng chứng; dashboard không nên gắn nhãn “database down” chỉ vì nhìn thấy `503`.

## 2. Ba trục phân loại chính và các chiều bổ sung

### 2.1. Trục 1: endpoint/operation nào chịu ảnh hưởng?

Đơn vị tốt để theo dõi API không phải URI thô, mà thường là **HTTP method + route template** đã chuẩn hóa:

```text
GET  /v1/shipments/{shipmentId}
POST /v1/shipments
GET  /v1/shipments
PATCH /v1/shipments/{shipmentId}
POST /v1/shipments/{shipmentId}/cancel
GET  /v1/operations/{operationId}
POST /v1/webhooks/carrier-events
```

Không tạo một chuỗi metric riêng cho từng đường dẫn:

```text
GET /v1/shipments/SHP-9027
GET /v1/shipments/SHP-9028
GET /v1/shipments/SHP-9029
```

Vì số shipment ID tăng không giới hạn, label chứa URI thô có thể làm **cardinality bùng nổ**, tốn chi phí, giảm hiệu năng hệ thống giám sát và gây lộ định danh dữ liệu. Sử dụng template `/v1/shipments/{shipmentId}` giúp so sánh cùng một **loại operation**.

Chính xác hơn:

| Chiều | Giá trị phù hợp | Điều cần tránh |
| --- | --- | --- |
| `service` | `shipping-api` | Tên host có ID phiên bản quá chi tiết không cần thiết |
| `http.request.method` | `GET`, `POST`, `PATCH` | Tự suy operation chỉ từ verb |
| `http.route` | `/v1/shipments/{shipmentId}` | Raw URI chứa ID, query, token |
| `api.operation` (custom) | `createShipment` | Tên động theo ID người dùng |
| `api.version` | `v1`, `v2` | Build hash lẻ làm trục dashboard chính nếu không cần |
| `deployment.environment` | `production`, `staging` | Gộp môi trường test vào lỗi production |

Các tên thuộc nhóm `http.*` là ví dụ theo cách đặt tên telemetry phổ biến; khi triển khai thực cần đồng bộ với **phiên bản OpenTelemetry semantic conventions và SDK đang dùng**, không giả mọi hệ thống có sẵn một bộ attribute như nhau. `api.operation` và `api.version` trong bảng là thuộc tính **do hệ thống minh họa định nghĩa**.

### 2.2. Trục 2: bên gọi (caller) nào chịu ảnh hưởng?

Một HTTP request có thể đến từ:

- Ứng dụng web hoặc mobile của người dùng.
- Partner ERP gửi request bằng service account.
- Một service nội bộ có định danh workload.
- Worker/cron job được ủy quyền.
- Request không xác thực hoặc tác nhân scan endpoint.

**Caller** không chỉ là chuỗi `User-Agent` hoặc `X-Client-Id` tự khai. Nếu muốn dùng để quyết định quyền hoặc điều tra, danh tính phải đến từ **ngữ cảnh đã được xác minh** (ví dụ OAuth client ID sau khi kiểm tra token, service identity tại gateway hoặc mTLS workload identity).

| Thuộc tính | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| `caller_type` | `partner`, `internal_service`, `user_app`, `anonymous` | So sánh nhóm ảnh hưởng |
| `verified_client_group` | Nhóm client đã được xác thực/đăng ký | Điều tra SDK/partner cohort |
| `auth_failure_class` | `missing`, `expired`, `invalid_signature`... | Lỗi trước xác thực |
| `sdk_family` / `sdk_major` | SDK được quan sát có nguồn tin cậy phù hợp | Phân biệt lỗi sau nâng cấp |
| `region` | Vùng phục vụ hoặc vùng của deployment | Tìm lỗi theo vùng |
| `tenant_tier` | Nhóm gói/loại khách hàng nếu được phép | Ước tính ảnh hưởng |

**Không mặc định đưa mã tenant, email, phone, token, API key hoặc subject ID vào nhãn metrics.** Những giá trị này thường có số lượng lớn, chứa thông tin nhạy cảm hoặc có thể tái nhận diện. Với điều tra từng bên gọi, có thể dùng **log/traces có kiểm soát truy cập, băm/định danh giả được quản lý hoặc tra cứu qua hệ thống danh tính** thay vì metrics label độ chi tiết cao.

Khi request **chưa qua xác thực**, không nên gán nó cho một đối tác chỉ vì header `X-Partner-Id: partner-A`. Cần nhãn `unverified`/`anonymous` cho đến khi có bằng chứng đáng tin.

### 2.3. Trục 3: nguyên nhân nào có thể hành động?

Không nên gộp “nguyên nhân” và HTTP status thành một trường duy nhất. Có thể chia phân loại theo nhiều tầng:

| Tầng | Ví dụ | Hành động gợi ý |
| --- | --- | --- |
| **Request contract** | Thiếu field bắt buộc, sai kiểu, sai định dạng | Sửa payload, SDK, tài liệu |
| **Authentication** | Token hết hạn, chữ ký sai | Gia hạn/cấu hình credential, kiểm tra clock |
| **Authorization** | Thiếu scope, cross-tenant access | Rà soát quyền; **không** nới policy mặc định |
| **Business rule/state** | Shipment không thể hủy vì đã giao | Điều chỉnh workflow/đưa thông báo rõ |
| **Quota/capacity policy** | Caller vượt giới hạn `429` | Backoff, quota review, kiểm tra lưu lượng |
| **Rate/backpressure ở service** | Worker queue đầy, pool cạn | Giảm tải, scale có điều kiện, capacity |
| **Downstream dependency** | Carrier API timeout hoặc trả lỗi | Circuit breaker, fallback hợp lệ, liên hệ upstream |
| **Data/storage** | Transaction deadlock, database unavailable | Kiểm tra DB/pool/lock, retry an toàn |
| **Deployment/configuration** | Sai secret, schema migration, route mapping | Rollback/fix config và kiểm thử lại |
| **Network/protocol** | TLS handshake lỗi, DNS, gateway 502/504 | Kiểm tra đường mạng và cấu hình |
| **Unknown/unclassified** | Chưa có đủ dữ liệu | Thu thập trace/log, không đoán root cause |

“Có thể hành động” nghĩa là phân loại đủ chi tiết để chỉ ra **owner hoặc bước tiếp theo**. Không có nghĩa một nhãn đã chứng minh nguyên nhân gốc.

### 2.4. Những chiều cần kết hợp nhưng không gây bùng cardinality

Một yêu cầu điều tra có thể là:

```text
service        = shipping-api
operation      = POST /v1/shipments
caller_group   = partner_erp
status_code    = 503
error_family   = dependency_unavailable
dependency     = carrier_gateway
region         = ap-southeast
release_ring   = canary
```

Đây là **nhãn mô phỏng**, không phải một định danh thật của đối tác. Cần thiết kế số lượng giá trị có giới hạn cho metrics. Nếu mỗi tổ hợp có 1.000 caller ID, 50.000 resource ID, 100 route, 20 mã lỗi, việc nhân các chiều sẽ làm số series tăng phi tuyến.

**Nguyên tắc phân tầng:** metrics cho nhìn **tổng quan số lượng và xu hướng**, logs/traces cho **chi tiết từng request** trong phạm vi bảo mật, dữ liệu business riêng cho **đối soát hậu quả**.

## 3. Không nhầm HTTP status với lỗi nghiệp vụ hoặc lỗi hệ thống

### 3.1. HTTP 2xx không luôn chứng minh thao tác nghiệp vụ đã hoàn tất

Ví dụ `POST /v1/exports` trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/operations/OP-731

{"operationId":"OP-731","status":"PENDING"}
```

`202` chứng minh server **đã tiếp nhận yêu cầu theo cam kết**; export có thể thất bại sau đó. Nếu dashboard chỉ đếm HTTP 5xx, một loạt operation `FAILED` có thể **không hiện là lỗi**.

Một API cũng có thể trả `200` với dữ liệu suy giảm (*degraded*) được công bố:

```json
{
  "shipmentId": "SHP-9027",
  "status": "IN_TRANSIT",
  "eta": {
    "availability": "STALE",
    "value": "2026-11-29T09:00:00Z",
    "asOf": "2026-11-27T07:00:00Z"
  }
}
```

HTTP thành công nhưng **chất lượng dữ liệu không đạt mức “fresh”**. Nếu consumer dựa vào ETA để ra quyết định nhạy cảm, phải theo dõi thêm **degraded result rate** và `asOf`, không chỉ status.

### 3.2. HTTP 4xx không đồng nghĩa hệ thống đang hỏng

Một số 4xx là hành vi mong đợi:

| Status | Ví dụ | Có phải lỗi hạ tầng? |
| --- | --- | --- |
| `400 Bad Request` | JSON sai cú pháp | Thường là client/request |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ credential | Có thể do token client; cũng có thể do auth config rollout sai |
| `403 Forbidden` | Caller thiếu quyền trên shipment | Có thể là từ chối đúng policy; spike có thể báo regression |
| `404 Not Found` | Shipment ID không có | Có thể bình thường, quét URL hoặc route biến mất |
| `409 Conflict` | Hủy kiện đã giao | Có thể là xung đột nghiệp vụ có chủ đích |
| `412 Precondition Failed` | `If-Match` cũ | Bảo vệ concurrency đúng, nhưng spike có thể chỉ ra client conflict |
| `422 Unprocessable Content` | Dữ liệu không hợp lệ theo contract | Có thể do SDK phát hành lỗi |
| `429 Too Many Requests` | Caller vượt quota | Hành vi đúng policy hoặc lỗi quota/capacity không mong đợi |

Ví dụ `GET /v1/shipments/NOT-FOUND` trả `404` có thể là kết quả chuẩn, không nên tự cộng nó vào **server availability SLI** như `503`. Tuy nhiên **4xx tăng đột biến sau một deploy** vẫn có thể do provider gây ra (đổi validation/default, route sai, token scopes mới).

**Phân loại phải theo hợp đồng và nguyên nhân quan sát được, không đổ lỗi cho client chỉ vì mã bắt đầu bằng 4.**

### 3.3. HTTP 5xx không chỉ rõ thành phần nào thất bại

| Status | Gợi ý theo HTTP | Cần kiểm chứng thêm |
| --- | --- | --- |
| `500 Internal Server Error` | Lỗi server không được phân loại cụ thể | Code path, exceptions, transaction state |
| `502 Bad Gateway` | Gateway/proxy nhận upstream response không hợp lệ | Gateway logs, kết nối upstream, TLS/protocol |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng | Overload, maintenance, dependency, circuit breaker |
| `504 Gateway Timeout` | Gateway không nhận upstream response kịp | Timeout budget, trace, upstream side effects |

Một `504` ở gateway **không chứng minh** upstream chưa xử lý `POST`. Upstream có thể đã commit và mất response. Tương tự, một `500` do lỗi serialize sau transaction **có thể xảy ra sau khi dữ liệu được ghi**. Vì vậy đội vận hành không nên khuyên “retry ngay không cần key” khi chưa biết idempotency/reconciliation của operation.

### 3.4. Lỗi truyền tải có thể không có HTTP status

Một request có thể:

- Thất bại DNS trước khi kết nối.
- Bị từ chối bắt tay TLS.
- Bị reset connection giữa chừng.
- Timeout ở client trước khi server trả response.
- Bị gateway đóng do kích thước body hoặc policy kết nối.

Trong một số trường hợp **không có HTTP response** để phân loại là 4xx hay 5xx. Cần theo dõi **client-side errors, gateway connection errors và server traces** riêng. Đừng “tự phát minh `HTTP 0`” thành một chuẩn HTTP status; nếu một SDK dùng số 0 để biểu diễn lỗi network, đó là **quy ước SDK**, phải được map sang loại `transport_error` rõ.

### 3.5. Một “lỗi” có thể là tín hiệu từ nhiều lớp

```mermaid
flowchart LR
    C["Consumer / SDK"] -->|"HTTP hoặc transport"| E["Edge / gateway"]
    E --> A["Shipping API"]
    A --> D[("Database")]
    A --> P["Carrier provider"]
    A --> Q[("Queue / job store")]
    E -. "status 502/504" .-> M["Observability"]
    A -. "HTTP 4xx/5xx" .-> M
    D -. "DB errors" .-> M
    P -. "timeouts" .-> M
    Q -. "queue failures" .-> M
    C -. "client timeout" .-> M
```

Một sự cố upstream có thể sinh ra nhiều error events ở gateway, API, worker và client cho **cùng một ý định nghiệp vụ**. Chỉ cộng thẳng mọi event có thể **đếm quá số khách hàng/thao tác bị ảnh hưởng**. Cần tách phép đo theo **HTTP attempt**, **logical operation**, và **business outcome**.

## 4. Thiết kế taxonomy lỗi nhiều tầng, có owner và hướng xử lý

### 4.1. Cấu trúc đề xuất

Thay vì dùng một trường `error="timeout"`, có thể dùng các chiều:

```text
error.family        = dependency | validation | authn | authz | quota |
                      business_conflict | capacity | storage | deployment |
                      transport | unknown
error.code          = CARRIER_TIMEOUT | INVALID_FIELD |
                      TOKEN_EXPIRED | TENANT_FORBIDDEN | ...
failure.layer       = client | edge | api | worker | dependency
dependency.name     = carrier-provider | order-db | job-queue | none
outcome.certainty   = known_rejected | known_succeeded |
                      accepted_pending | unknown
retry.class         = never | conditional | retry_after | safe_idempotent |
                      manual_reconcile
owner.group         = client_integration | api_team | identity_team |
                      carrier_integration | database_team | sre | unknown
```

Đây là **taxonomy minh họa do hệ thống tự định nghĩa**, không phải một bộ trường chuẩn sẵn có trong HTTP hoặc OpenTelemetry. Không nên đưa tất cả chuỗi trên thành label của mọi metric; chỉ chọn những chiều ổn định, hữu ích và kiểm soát cardinality.

### 4.2. Tách loại lỗi, giả thuyết nguyên nhân và root cause đã xác minh

Giả sử `POST /v1/shipments` trả `503`, log từ service cho biết:

```text
failure.layer      = api
error.family       = dependency
error.code         = CARRIER_API_UNAVAILABLE
dependency.name    = carrier-provider
suspected_cause    = upstream_timeout
root_cause_status  = not_verified
```

Từ đây có thể xác nhận **carrier provider không trả response trong deadline của request này**. Nhưng chưa đủ chứng minh provider “down”; có thể do DNS, gateway, network partition hoặc timeout quá ngắn. Cần mở trace, kiểm tra các request tương quan, health metrics và trạng thái trên nhiều vùng.

Một **phát hiện đã xác minh** có thể được ghi sau điều tra:

```text
incident finding:
  evidence: "TLS handshake failures after certificate rotation"
  confirmed_cause: "trust store not updated for carrier endpoint"
  owner: "carrier-integration"
  action: "restore trusted chain through approved change process"
```

Không ghi nhãn `confirmed_cause` trong metric response trước khi có quá trình xác minh. Giai đoạn realtime nên dùng **failure class có bằng chứng trực tiếp**, sau đó liên kết incident/root-cause record khi điều tra hoàn tất.

### 4.3. Bảng phân loại có hành động

| Error family | Bằng chứng gần nhất | Hành động ưu tiên | Owner khởi đầu |
| --- | --- | --- | --- |
| `validation` | `INVALID_FIELD`, đường dẫn trường | So sánh spec/SDK và request mẫu đã ẩn PII | API/consumer integration |
| `authn` | Token expired, invalid issuer/audience | Kiểm tra clock, issuer, config, rotation | Identity + consumer |
| `authz` | Object/field access denied | Xác nhận policy và assignment, **không** tự mở quyền | Security/domain |
| `business_conflict` | Không thể chuyển state | Kiểm tra workflow, xác định có retry hợp lệ không | Domain |
| `quota` | `429` với policy quota | Backoff/traffic shaping, rà soát entitlement | API operations |
| `capacity` | Thread/queue/connection saturation | Backpressure, scale có điều kiện, giới hạn concurrency | SRE/service owner |
| `dependency` | Upstream timeout/5xx | Trace phụ thuộc, giảm fan-out, liên hệ đối tác | Integration owner |
| `storage` | Connection exhausted/deadlock/write failure | Kiểm tra DB, locks, pool; đối soát commit | Data/SRE |
| `deployment` | Spike ngay sau config/rollout | So sánh canary với stable, rollback có điều kiện | Release owner |
| `transport` | TLS/DNS/reset, chưa có HTTP status | Kiểm tra edge/network và client path | Network/SRE |
| `unknown` | Không đủ telemetry | Thu thập chứng cứ, cải thiện instrumentation | API owner |

Owner trong bảng là **nơi bắt đầu triage**, không phải kết luận đội đó gây lỗi. Một `401` đồng loạt có thể do provider deploy cấu hình sai; một `429` có thể do quota policy mới hoặc traffic thật.

### 4.4. Lỗi phân loại phải có tính nhất quán

Một yêu cầu “thiếu `warehouseId`” không nên lúc trả `400 / INVALID_FIELD`, lúc lại trả `500 / NULL_POINTER` chỉ vì đi qua hai server version khác nhau. Nếu error contract yêu cầu mã ứng dụng ổn định, mọi lớp phải có mapping/validation thống nhất. Khi thay mã lỗi, cần review **khả năng tương thích** với SDK và consumer.

Mã ứng dụng không nhất thiết phải phản ánh chi tiết triển khai. Ví dụ `DEPENDENCY_UNAVAILABLE` có thể là thông tin phù hợp cho caller, còn `database_pool_exhausted` chỉ nên xuất hiện trong telemetry nội bộ có kiểm soát.

## 5. Quan hệ giữa HTTP error contract và nhãn quan sát

### 5.1. Public error code và internal diagnosis không phải một trường

Ví dụ response lỗi:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 10
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Temporary dependency failure",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req-7731"
}
```

Ở đây `code` và `requestId` là các **extension minh họa**, không phải trường bắt buộc của tất cả Problem Details. API giữ error code đủ ổn định để client phân loại, trong khi log nội bộ có thể dùng `failure.layer`, `dependency.name` và loại timeout cụ thể.

Không trả:

```json
{
  "status": 503,
  "databasePassword": "secret",
  "internalEndpoint": "jdbc://internal-db:5432",
  "stackTrace": "..."
}
```

Đoạn trên là **ví dụ phản diện**: không bao giờ xuất credential, cấu trúc mạng nội bộ hoặc stack trace ra ngoài chỉ để giúp phân tích lỗi.

### 5.2. Bảng ánh xạ status–code–action

| HTTP | Public code ví dụ | Internal family | Consumer nên làm gì? | Vận hành cần xem |
| --- | --- | --- | --- | --- |
| `400` | `INVALID_REQUEST` | validation | Sửa request | Phân bố field errors theo SDK cohort |
| `401` | `AUTHENTICATION_REQUIRED` | authn | Cấp/refresh credential theo cơ chế đúng | Identity provider, clock, token validation |
| `403` | `ACCESS_DENIED` | authz | Không retry mù; kiểm tra quyền | Object-level policy và rollout |
| `404` | `SHIPMENT_NOT_FOUND` | not_found | Xử lý resource thiếu theo contract | ID sai, mapping route/tenant |
| `409` | `STATE_CONFLICT` | business_conflict | Đọc state, điều chỉnh workflow | State transition và ordering |
| `412` | `VERSION_MISMATCH` | concurrency | GET phiên bản mới, tránh overwrite | Write conflict rate |
| `422` | `VALIDATION_FAILED` | validation | Sửa field theo `violations` | Schema drift / SDK regression |
| `429` | `RATE_LIMITED` | quota | Backoff theo policy, `Retry-After` nếu có | Quota, client traffic pattern |
| `503` | `DEPENDENCY_UNAVAILABLE` | dependency | Retry có giới hạn nếu an toàn; không kết luận chưa commit | Downstream, circuit breaker |
| `504` | `UPSTREAM_TIMEOUT` | transport/dependency | Xem kết quả chưa rõ với write | Gateway, trace, upstream commit |

Các status và code trong bảng là **ví dụ thiết kế hợp đồng**. Một API khác có thể sử dụng một bộ mã và retry policy khác; bài học yêu cầu **giữ nhất quán với hợp đồng đã công bố**, không tự thay tất cả error response theo bảng.

### 5.3. Không hiển thị khác biệt nguyên nhân nhạy cảm ra ngoài

Với một resource thuộc tenant khác, API có thể trả `404` thay vì `403` theo chính sách che giấu sự tồn tại. Telemetry nội bộ có thể biết `authz/object_scope_denied`, nhưng error response **không được vô tình tiết lộ** rằng order/shipments của tenant khác đang tồn tại.

Cùng nguyên tắc áp dụng cho authentication: tránh phân biệt quá chi tiết credential sai/hết hạn/bị thu hồi cho những endpoint mà thông tin đó có thể bị lạm dụng. Nội bộ vẫn cần nhãn phục vụ vận hành với quyền truy cập phù hợp.

## 6. Xây dựng bản đồ trách nhiệm từ request tới kết quả nghiệp vụ

### 6.1. Một HTTP operation có thể kéo dài qua nhiều ranh giới

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner ERP
    participant G as API Gateway
    participant S as Shipping API
    participant D as Shipment DB
    participant Q as Durable Queue
    participant W as Carrier Worker
    participant P as Carrier Provider
    C->>G: POST /v1/shipments + Idempotency-Key
    G->>S: Forward (trace context)
    S->>D: Validate, authorize, commit operation/outbox
    D-->>S: COMMIT
    S-->>G: 202 Accepted + operationId
    G-->>C: 202 Accepted
    Q->>W: Deliver job (at least once)
    W->>P: Create shipment
    P-->>W: Timeout / unknown outcome
    W->>D: Record uncertain state; reconcile
    Note over C,P: HTTP 202 có thể thành công trong khi downstream operation chưa hoàn tất
```

Nếu chỉ theo dõi gateway `2xx`, hệ thống có thể bỏ qua **worker thất bại sau ACK**. Nếu chỉ đếm tất cả provider timeouts, có thể coi cả những lần được retry và sau đó thành công là **thất bại nghiệp vụ vĩnh viễn**.

### 6.2. Tách ba mức đo

| Mức | Đơn vị | Câu hỏi |
| --- | --- | --- |
| **HTTP attempt** | Một request/response hoặc transport attempt | Client gọi endpoint bao nhiêu lần? Bao nhiêu lần trả 5xx? |
| **Logical operation** | Một ý định duy nhất, có operation ID/idempotency scope | Có bao nhiêu lệnh tạo shipment được tiếp nhận và kết thúc? |
| **Business outcome** | Kết quả nghiệp vụ có thẩm quyền | Bao nhiêu vận đơn thật sự tạo thành công, trùng, thất bại hoặc chờ đối soát? |

Một ý định có thể sinh 3 HTTP attempts, 1 durable operation và 1 shipment. Khi điều tra cần biết **mẫu số tương ứng** thay vì gộp cả ba vào một error rate.

### 6.3. Causal correlation không đồng nghĩa mọi ID đều là metric label

Các định danh có vai trò khác nhau:

- **Trace ID:** liên hệ spans trong cùng đường request hoặc luồng có propagated context.
- **Span ID:** định danh một đoạn công việc trong trace.
- **Request ID:** truy tìm một HTTP attempt tại gateway/app.
- **Operation ID:** định danh công việc bất đồng bộ xuyên queue/worker.
- **Idempotency key:** nhóm các retry của một ý định theo phạm vi cam kết.
- **Business resource ID:** shipment/order đang bị tác động.

Những định danh chi tiết có thể xuất hiện trong **log/traces được bảo vệ** khi thực sự cần, nhưng không nên là **label thường trực của metric thời gian**. Không đưa raw idempotency key/token vào log; có thể dùng ID nội bộ liên kết qua hệ thống có phân quyền.

### 6.4. Khi còn chưa rõ kết quả, đừng tự ghi “FAILED”

Ví dụ client gửi `POST`, gateway trả `504`. Nếu Shipping API đã commit trước lúc gateway timeout, business operation có thể vẫn chạy. Trạng thái phù hợp để điều tra là **UNKNOWN_OUTCOME** (trong hệ thống trạng thái giả định), sau đó tra cứu bằng operation ID/idempotency key và đối soát với carrier.

Một dashboard chỉ có `SUCCESS`/`FAILURE` sẽ ép những trường hợp chưa rõ vào một nhóm sai. Có thể dùng taxonomy:

```text
KNOWN_SUCCEEDED
KNOWN_REJECTED
ACCEPTED_PENDING
UNKNOWN_OUTCOME
CONFIRMED_FAILED
NEEDS_RECONCILIATION
```

Các tên này là **trạng thái giám sát nội bộ minh họa**, không phải HTTP status. Nên gắn thời gian và owner cho `UNKNOWN_OUTCOME` để sự kiện không bị bỏ quên.

## 7. Structured logging: đủ chứng cứ để điều tra, không làm lộ dữ liệu

### 7.1. Vì sao log câu chữ khó phân loại?

Một kiểu log kém hữu ích:

```text
Something went wrong.
Shipping failed.
Retry error.
```

Các dòng này thiếu operation, bên gọi, giai đoạn thất bại, request/trace correlation và kết quả retry. Khi traffic lớn, không thể phân biệt một lỗi xác thực của partner với carrier timeout hay lỗi database.

Một log có cấu trúc:

```json
{
  "timestamp": "2026-11-27T09:05:12.387Z",
  "severity": "WARN",
  "service": "shipping-api",
  "environment": "production",
  "httpMethod": "POST",
  "httpRoute": "/v1/shipments",
  "httpStatusCode": 503,
  "requestId": "req-7731",
  "traceId": "3ab4c8e1a0d94e6aab9a448a5e33e991",
  "callerType": "partner",
  "callerGroup": "erp_integrations",
  "errorFamily": "dependency",
  "errorCode": "CARRIER_API_UNAVAILABLE",
  "failureLayer": "dependency",
  "dependencyName": "carrier-provider",
  "outcomeCertainty": "UNKNOWN_OUTCOME",
  "elapsedMs": 4502,
  "retryClass": "manual_reconcile"
}
```

Đây là **schema do ví dụ định nghĩa**, không phải một tập field bắt buộc của mọi logging framework. Giá trị request/trace ID chỉ có tác dụng đối chiếu khi **thật sự được tạo và truyền đúng qua các service**. Ghi `outcomeCertainty=UNKNOWN_OUTCOME` không phải lời khẳng định tất cả lỗi 503 đều đã ghi dữ liệu.

### 7.2. Mỗi log nên gắn với một sự kiện rõ ràng

Hữu ích khi phân biệt các event:

| Log event | Tạo khi nào | Dữ liệu nên có |
| --- | --- | --- |
| `http.request.completed` | Kết thúc một request đã có response | Route, status, duration, trace ID |
| `auth.verification.failed` | Credential không xác minh được | Failure class an toàn, route, không ghi token |
| `validation.failed` | Request sai contract | Field **path/code** an toàn, không dump toàn body |
| `dependency.call.failed` | Gọi upstream lỗi | Dependency alias, timeout/transport class, attempt |
| `operation.accepted` | Ghi operation bền vững | Operation ID nội bộ, state, correlation |
| `operation.outcome.uncertain` | Có khả năng đã commit nhưng chưa xác minh được | Recovery queue, owner, last known step |
| `operation.completed` | Worker kết thúc nghiệp vụ | Terminal outcome và latency |
| `cache.freshness.degraded` | API dùng fallback stale theo policy | Cache layer, độ tuổi đã giới hạn/nhóm tuổi |
| `security.cross_tenant.denied` | Truy cập resource sai phạm vi | Mã policy, thông tin tối thiểu cần điều tra |

Không nhất thiết **mỗi request** phải phát đủ mọi event; log quá dày gây tốn chi phí và nhiễu. Có thể lưu event kết quả quan trọng và dùng trace sampling/metrics cho mức chi tiết phù hợp.

### 7.3. Tránh log lặp và báo động trùng

Một exception `carrier-timeout` có thể được ghi ở HTTP client, adapter, domain service, middleware và gateway. Nếu mỗi lớp đều tạo một “error” log độc lập với thông điệp mơ hồ, số log tăng gấp nhiều lần và khiến đội điều tra khó thấy lỗi ban đầu.

Có thể:

- Gắn **cùng trace context** và một exception cause chain phù hợp.
- Đặt quy tắc **lớp sở hữu** log sự cố (ví dụ boundary adapter log failure details; HTTP middleware log result).
- Ở lớp khác, thêm span event/metadata khi có thông tin mới thay vì dump cùng stack trace.
- Tách **số request thất bại** (metrics) khỏi **số dòng log ERROR**.

**Không dùng số lượng log ERROR làm trực tiếp mẫu số “failed requests”** vì một attempt có thể tạo 0, 1 hoặc nhiều log.

### 7.4. Mức severity không phải error classification

Một `401` do người dùng quên token có thể không cần log `ERROR` cho mỗi request; một spike bất thường của `401` sau rotation lại có thể báo sự cố lớn. Ngược lại, một sự kiện bảo mật `cross_tenant_denied` có thể cần lưu audit log có kiểm soát ngay cả khi API hoạt động đúng.

**Severity phụ thuộc ngữ cảnh vận hành**, còn `error.family` nói về bản chất đã quan sát. Tránh quy tắc “bất cứ 4xx = WARN, bất cứ 5xx = ERROR” mà không xét traffic, mức nguy hiểm và event duplication.

### 7.5. Chống rò rỉ dữ liệu trong observability pipeline

**Không ghi nguyên văn**:

- `Authorization`, bearer token, cookie/session ID, API key, mật khẩu, signing secret, private key.
- Raw request/response body chứa số điện thoại, địa chỉ, tài khoản ngân hàng hoặc dữ liệu nhạy cảm.
- URL đầy đủ có query parameter token hoặc signed download URL.
- Webhook signature nguyên văn nếu không có mục đích forensic được cấp phép.
- Header do caller tự khai chứa dữ liệu cá nhân mà chưa có nhu cầu rõ.

Các biện pháp:

1. **Allowlist** các field được ghi; redact từ middleware sớm trước exporter.
2. Hash/tokenize định danh ở nơi được phép, với salt/rotation/quyền truy cập được quản lý.
3. Retention và quyền truy cập khác nhau cho metrics, operational logs, audit logs và forensic evidence.
4. Thiết kế test đảm bảo lỗi serializer không vô tình dump request body.
5. Kiểm tra pipelines của vendor observability khi data đi ra ngoài ranh giới tin cậy.

Một **correlation ID** có vẻ vô hại nhưng nếu có thể dùng để truy vấn toàn bộ lịch sử cá nhân qua UI quan sát, cần kiểm soát quyền truy vấn và liên kết dữ liệu.

## 8. Metrics: đo tỷ lệ lỗi đúng mẫu số và đúng phân khúc

### 8.1. Các metric nền tảng

Một thiết kế metric minh họa:

```text
api_http_requests_total{
  service="shipping-api",
  method="POST",
  route="/v1/shipments",
  status_class="5xx",
  caller_group="partner_erp",
  error_family="dependency"
}

api_http_request_duration_seconds_bucket{...}
api_dependency_requests_total{dependency="carrier-provider", outcome="timeout"}
api_operation_outcomes_total{operation="createShipment", outcome="confirmed_failed"}
api_unknown_outcomes{operation="createShipment"}
api_degraded_responses_total{operation="getShipment", reason="stale_eta"}
```

Các tên là **ví dụ Prometheus-style** để diễn đạt phương pháp, không phải metric có sẵn trên mọi nền tảng. Với OpenTelemetry metrics, cần dùng tên, unit và attributes phù hợp **phiên bản SDK/conventions đã chọn**. Đối với `api_unknown_outcomes`, cần định nghĩa rõ là gauge **số operation hiện còn chưa đối soát**, không phải counter số lần phát sinh.

### 8.2. Error rate phải có mẫu số và phạm vi rõ

Nếu đếm HTTP attempts:

\[
\text{5xx rate} =
\frac{\text{số HTTP attempts trả 5xx}}{\text{tổng HTTP attempts đủ điều kiện}}
\]

Với một operation:

\[
\text{5xx rate}_{\mathrm{POST\ /v1/shipments}} =
\frac{\text{POST /v1/shipments trả 5xx}}{\text{tất cả POST /v1/shipments trong khoảng đo}}
\]

Đừng tự cộng `4xx + 5xx` rồi gọi đó là “availability error rate”. Mẫu số có thể cần **loại synthetic health checks, các request ngoài phạm vi SLO và traffic không hợp lệ** theo chính sách đã công bố. Quy tắc loại trừ phải ổn định và kiểm toán được, tránh tự “làm đẹp” số liệu khi xảy ra lỗi.

### 8.3. Một ví dụ Simpson’s paradox trong tổng hợp lỗi

Giả sử trong 10 phút:

| Operation | Số request | Số 5xx | Tỷ lệ |
| --- | ---: | ---: | ---: |
| `GET /v1/shipments/{id}` | 9.900 | 10 | ~0,10% |
| `POST /v1/shipments` | 100 | 50 | 50% |
| **Tổng** | **10.000** | **60** | **0,60%** |

Tỷ lệ gộp **0,60%** nghe có vẻ nhỏ, nhưng **một nửa lệnh tạo shipment thất bại**. Nếu chỉ cảnh báo tổng theo toàn service, người vận hành có thể bỏ qua sự cố nghiệp vụ nghiêm trọng.

Vì vậy cần dashboard theo **route/method**, tách read/write và xem nhóm caller bị ảnh hưởng; đồng thời cân nhắc **số lượng request tối thiểu** trước khi kết luận từ mẫu quá nhỏ.

### 8.4. Nhìn theo caller cohort để phát hiện ảnh hưởng tập trung

Cùng một endpoint:

| Caller cohort | Requests | 4xx validation | 5xx | Gợi ý |
| --- | ---: | ---: | ---: | --- |
| `partner_erp_old_sdk` | 2.000 | 800 | 4 | Có thể SDK cũ gửi field sai sau contract change |
| `partner_erp_new_sdk` | 2.000 | 8 | 4 | Dấu hiệu validation chỉ ảnh hưởng SDK cũ |
| `internal_worker` | 3.000 | 0 | 7 | Ít chịu ảnh hưởng validation |

Nhận định đầu tiên là **giả thuyết**, không phải root cause: cần đối chiếu **thời điểm deploy, loại field lỗi, phiên bản contract và request fixture**, không suy rằng “SDK cũ sai” chỉ qua một bảng.

### 8.5. Status code, error code và dependency class nên là các chiều tách biệt

Một `503` có thể bao gồm `CARRIER_API_UNAVAILABLE`, `JOB_QUEUE_SATURATED` và `SERVICE_MAINTENANCE`. Để biết hành động, nhóm theo **error code/family được chuẩn hóa** và owner.

Ngược lại, một lỗi xác thực token có thể trả `401` tại edge hoặc API; nếu chỉ nhóm theo layer, có thể lầm tưởng hai loại lỗi khác nhau. **Sử dụng một tập taxonomy chung có mapping giữa layers** giúp nhìn xuyên gateway và backend.

### 8.6. Giới hạn cardinality và quy trình thêm nhãn

Trước khi thêm metric label, hỏi:

1. Tập giá trị có **hữu hạn và kiểm soát được** không?
2. Có cần chiều đó để tính tỷ lệ/alert, hay chỉ để điều tra từng request?
3. Có chứa PII, token, ID hoặc URL không?
4. Có thể chuẩn hóa bằng route template/nhóm caller/error family không?
5. Có gây nhân số series khi kết hợp với vùng, release ring, HTTP status, SDK version?
6. Ai sở hữu quy tắc đổi label và đảm bảo dashboard không gãy sau deploy?

Không phải càng nhiều label càng tốt. **Label ít nhưng đáng tin** cho các câu hỏi thường xuyên; log/traces cho các câu hỏi chuyên sâu.

## 9. Distributed tracing: liên hệ lỗi ở gateway, API và dependency

### 9.1. Trace cho biết request đã đi qua đâu

Một trace điển hình:

```text
TRACE 3ab4c8...: POST /v1/shipments
├─ gateway inbound                         15 ms
└─ shipping-api request                  4,510 ms
   ├─ auth validation                      11 ms
   ├─ shipment DB read                     40 ms
   ├─ carrier-adapter HTTP call         4,400 ms [timeout]
   └─ map dependency error                 10 ms
```

Đây là **biểu diễn minh họa**, không phải dữ liệu đo thật. Nhìn vào spans giúp xác định request dành thời gian ở đâu và layer nào ghi nhận timeout. Nhưng trace bị **sampling** hoặc context propagation bị đứt có thể thiếu spans; thiếu span không có nghĩa bước đó không xảy ra.

### 9.2. Correlation qua HTTP

Hệ thống có thể dùng chuẩn propagation như `traceparent` khi các bên hỗ trợ, hoặc một request ID được tạo ở ingress:

```http
POST /v1/shipments HTTP/1.1
Host: api.example.test
traceparent: 00-3ab4c8e1a0d94e6aab9a448a5e33e991-12ab34cd56ef7890-01
X-Request-Id: req-7731
Content-Type: application/json
```

Đây là chuỗi định dạng mô phỏng cho bài học. **Không mặc định một header trace ID do Internet caller gửi là đáng tin** cho authorization hoặc hệ thống correlation nội bộ. Ingress cần kiểm tra format, giới hạn độ dài, quy tắc trace sampling và tạo request ID đáng tin theo policy để tránh kẻ tấn công gây bùng log hoặc gắn nhãn giả.

### 9.3. Trace async cần nối theo ý nghĩa, không biến tất cả thành một request dài

Với `POST /v1/exports`:

1. HTTP server span kết thúc khi `202` đã được trả.
2. Operation được lưu bền vững với operation ID.
3. Worker sau vài phút nhận job và tạo spans mới.
4. Có thể dùng **trace links** hoặc propagation context theo mô hình instrumentation để liên hệ hai công việc.

Không bắt buộc span của request HTTP mở liên tục tới khi worker kết thúc. Một span HTTP kéo dài nhiều giờ sẽ phản ánh sai latency của endpoint và tốn dữ liệu giám sát.

### 9.4. Sampling cần bảo toàn các tình huống quan trọng

Head sampling có thể bỏ mất trace của request lỗi hiếm; tail sampling có thể tăng khả năng giữ traces có error hoặc latency cao nhưng tốn tài nguyên và yêu cầu hạ tầng hỗ trợ.

Điều quan trọng:

- **Metrics tính tỷ lệ trên traffic đầy đủ** hoặc một hệ thống thống kê có trọng số đúng; đừng dùng số trace được sample làm mẫu số request mà không hiệu chỉnh.
- Giữ khả năng truy tìm lỗi quan trọng, data integrity incident hoặc unknown outcome qua log/operation audit.
- Không bật lưu toàn bộ body/headers nhạy cảm chỉ để có nhiều trace chi tiết hơn.
- Có sampling budgets, retention và policy truy cập theo loại dữ liệu.

### 9.5. Một trace chưa đủ chứng minh lỗi lan rộng

Trace của một request carrier timeout giúp hình thành giả thuyết. Để khẳng định **sự cố hệ thống**, cần đối chiếu:

- Tỷ lệ timeout tăng ở nhiều requests cùng dependency?
- Chỉ một region, deployment version hay caller cohort?
- Edge/network errors có tương quan không?
- Dependency health/capacity có thay đổi?
- Có một sự kiện triển khai/cấu hình/credential rotation ngay trước spike?

**Metrics chỉ phạm vi, traces cho đường đi, logs cho chi tiết**, và business records cho kết quả thực.

## 10. Chọn tín hiệu và SLI/SLO đúng từng operation

### 10.1. Không nên dùng một error budget cho mọi operation

`GET` dùng để hiển thị trạng thái shipment có tính chất khác `POST` tạo vận đơn hoặc webhook xác nhận đã giao. Một thiết kế có thể có:

| Luồng | SLI có ý nghĩa | Điều không nên bỏ qua |
| --- | --- | --- |
| `GET /v1/shipments/{id}` | Request hợp lệ được phục vụ thành công trong latency mục tiêu | Quyền, stale response nếu yêu cầu fresh |
| `POST /v1/shipments` | Logical create operation được nhận/xử lý đúng và không tạo trùng | Unknown outcomes, hậu điều kiện DB |
| `GET /v1/operations/{id}` | Caller tra được trạng thái đúng | State regression, dữ liệu người khác |
| Webhook inbound | Delivery hợp lệ được xác minh và nhận bền vững | Duplicate processing, backlog, DLQ |
| Carrier worker | Operation đạt terminal result trong deadline nghiệp vụ | Retry, reconciliation, side effects |

Không có một con số SLO chung cho mọi hệ thống. Những mức như **99,9% availability** chỉ có ý nghĩa nếu mẫu số, cửa sổ, định nghĩa lỗi và đường đo được công bố.

### 10.2. Phân biệt status-based availability và business-success SLI

Một HTTP availability SLI minh họa:

\[
\text{Availability SLI}
=
1-\frac{\text{eligible 5xx attempts}}{\text{eligible attempts}}
\]

Với tác vụ bất đồng bộ:

\[
\text{Operation success ratio}
=
\frac{\text{số logical operations thành công cuối cùng}}
{\text{số operations đã có kết quả cuối trong cohort}}
\]

**Cần định nghĩa cohort/time window/censoring**: các operation mới tiếp nhận nhưng chưa hết deadline không được tự coi là thành công hoặc thất bại. Có thể thêm SLI **tỷ lệ hoàn thành trong X phút từ lúc accepted** để không che backlog bởi chỉ tính các job đã hoàn tất.

### 10.3. Không tính mọi 4xx thành lỗi dịch vụ, nhưng phải quan sát các spike

Một SLO có thể coi `400` do request sai là **không hợp lệ** và loại khỏi denominator. Nhưng nếu sau deploy `400` tăng 50 lần ở các request trước đây hợp lệ, đó vẫn là **regression provider cần xử lý**.

Nên có **hai bảng riêng**:

1. SLI service availability theo chính sách hợp lệ đã định nghĩa.
2. Contract rejection trends: `400/401/403/409/412/422/429` theo operation và caller cohort.

Hành động đầu tiên có thể khác nhau: rollback validation deployment hoặc hỗ trợ partner sửa SDK; cần bằng chứng để lựa chọn.

### 10.4. Error budget và alert theo burn rate

Nếu có SLO availability trong một khoảng thời gian, **error budget** là lượng lỗi được chấp nhận theo mục tiêu. Cảnh báo burn rate theo cửa sổ ngắn/dài có thể hữu ích để phát hiện cả sự cố nhanh và suy giảm kéo dài.

Tuy nhiên:

- Định nghĩa `eligible requests` phải thống nhất giữa SLO và alert.
- Một operation ít traffic có thể không có đủ mẫu; cần kết hợp **số lỗi tuyệt đối/độ nghiêm trọng** hoặc kiểm tra synthetic có phạm vi.
- Cảnh báo an ninh hay mất dữ liệu có thể cần **hard threshold** thay vì chờ burn rate.
- Không áp dụng máy móc ngưỡng từ tài liệu nơi khác khi chưa có baseline và yêu cầu nghiệp vụ.

### 10.5. Latency và số lượng lỗi cần cùng được xem

Một endpoint có 99,99% `2xx` nhưng p99 latency vượt deadline của đối tác có thể không còn hữu ích; client timeout trước khi nhận response, thậm chí server báo thành công sau đó.

Theo dõi **request rate, errors, latency (p50/p95/p99) và saturation** theo operation và tầng hạ tầng. Với thao tác có side effect, thêm **logical operation state và duplicate/unknown outcomes**. Không xem một số tổng quát của toàn service là thay thế cho các tín hiệu đó.

## 11. Thiết kế dashboard điều tra lỗi theo ba trục

### 11.1. Tầng 1: toàn cảnh và thay đổi theo thời gian

Một dashboard vận hành có thể mở đầu bằng:

| Bảng | Trục chính | Câu hỏi |
| --- | --- | --- |
| Total request rate | Service, environment, region | Traffic tăng/giảm bất thường? |
| HTTP 5xx ratio và số lượng | Method + route template | Operation nào đang thực sự lỗi? |
| 4xx breakdown | Route + status/error family | Có contract/auth/quota regression không? |
| Latency p50/p95/p99 | Route + method | Client có thể timeout dù server 2xx không? |
| Saturation | Worker pool, queue, DB connections | Có nghẽn tài nguyên? |
| Dependency failures | Dependency alias + timeout/error class | Có upstream cụ thể không khả dụng? |
| Business operation outcomes | Operation type + terminal/pending/unknown | Lệnh được nhận có thực sự hoàn tất? |
| Degraded/stale results | Operation + degradation class | API đang trả dữ liệu cũ theo policy bao nhiêu? |

**Không nên mở dashboard bằng tổng số stack trace.** Cần thấy tác động lên request hợp lệ và nghiệp vụ trước, rồi dùng logs/traces để truy nguyên.

### 11.2. Tầng 2: drill down theo operation

Khi `POST /v1/shipments` tăng 503, các biểu đồ phụ nên cho biết:

- Tỷ lệ `201`/`202`/`400`/`401`/`403`/`409`/`429`/`5xx` trước và sau spike.
- Error family/code có thay đổi không?
- Tỷ lệ lỗi ở production vs staging, stable vs canary.
- Độ trễ p95/p99 và request duration gần timeout budget.
- Số request tạo shipment so với **số logical operations** (vì retry có thể tăng request rate).
- Số thao tác `UNKNOWN_OUTCOME` đang chờ đối soát.
- Lỗi ở DB, queue, carrier adapter và độ sâu backlog.

Từ đó biết có phải **lỗi riêng endpoint ghi** trong khi GET vẫn hoạt động, hay toàn hệ thống và các dependency đều suy giảm.

### 11.3. Tầng 3: phân tích caller cohort

Ví dụ:

```text
POST /v1/shipments
  - partner_erp_old_sdk: validation 422 tăng từ 1% -> 35%
  - partner_erp_new_sdk: validation 422 ổn định 1%
  - internal_worker: 422 ổn định 0%
```

Tín hiệu gợi ý **hành vi không tương thích giữa client cũ và candidate API**. Để quyết định rollback hay hỗ trợ đối tác, cần:

1. So thời điểm spike với lần phát hành API/SDK.
2. Kiểm tra `violations.code`, đường dẫn field và thay đổi schema.
3. Chạy lại **request fixture của client cũ** trên baseline/candidate.
4. Nếu request từng hợp lệ theo contract bị từ chối, xem là regression provider; không mặc định đổ lỗi đối tác.
5. Nếu client thực sự gửi payload ngoài contract, hỗ trợ sửa/hướng dẫn, đồng thời không tự nới validation làm sai bảo mật/nghiệp vụ.

Chỉ mở chi tiết **partner cụ thể** ở công cụ điều tra có quyền, không biến mọi partner ID thành metric label.

### 11.4. Tầng 4: một request/operation cụ thể

Khi điều tra một trường hợp, tìm theo **request ID/trace ID/operation ID** qua dữ liệu có quyền truy cập. Một màn hình chi tiết có thể hiển thị:

```text
Request: req-7731
Operation: createShipment
Auth result: VERIFIED, caller cohort=partner_erp
Route: POST /v1/shipments
Gateway: timeout after 5s
Shipping API: DB transaction committed
Outbox: operation OP-731 recorded
Carrier worker: awaiting reconciliation
Consumer observation: 504
Business outcome: UNKNOWN_OUTCOME
Next action: query OP-731 / reconciliation, do not blind retry
```

Đừng gắn chuỗi “DB transaction committed” chỉ vì một log “executing INSERT”. Bằng chứng commit cần đến từ transaction/outbox/state đáng tin hoặc truy vấn đối soát.

### 11.5. Không trộn bảng tổng quan với bí mật vận hành

Dashboard cho product manager có thể chỉ cần tỷ lệ lỗi theo operation và nhóm caller, không cần log body, ID tài khoản hoặc vị trí hạ tầng nội bộ. Người điều tra production được phân quyền cao hơn có thể xem trace/log đã redacted. **Phân quyền dữ liệu quan sát phải phản ánh độ nhạy của thông tin trong từng tầng**.

## 12. Quy trình triage: từ triệu chứng tới bước kiểm chứng

### 12.1. Cây quyết định khởi đầu

```mermaid
flowchart TD
    A["Nhận alert / báo lỗi từ consumer"] --> B{"Có HTTP response?"}
    B -->|"Không"| C["Xem DNS/TLS/client timeout/network/edge"]
    B -->|"Có"| D{"Nhóm HTTP?"}
    D -->|"4xx"| E["Kiểm contract/auth/quota/state theo operation và caller"]
    D -->|"5xx"| F["Kiểm gateway/app/dependency, saturation và deploy"]
    D -->|"2xx"| G["Kiểm business terminal outcome, degraded/stale và latency"]
    C --> H["Gắn request/trace/operation correlation"]
    E --> H
    F --> H
    G --> H
    H --> I["So phạm vi: route, caller, region, version, thời gian"]
    I --> J["Lập giả thuyết nguyên nhân dựa trên bằng chứng"]
    J --> K{"Có nguy cơ dữ liệu/quyền/tác dụng phụ?"}
    K -->|"Có"| L["Ngăn tác dụng phụ tiếp diễn, preserve evidence, reconcile"]
    K -->|"Không"| M["Thực hiện biện pháp giảm tải/fix có kiểm soát"]
    L --> N["Xác minh phục hồi và ghi findings"]
    M --> N
```

Cây chỉ là **điểm bắt đầu**; một sự cố có thể có nhiều nguyên nhân đồng thời, ví dụ validation mới làm tăng retries khiến queue nghẽn và từ đó xuất hiện 503.

### 12.2. Bước 1 — Kiểm chứng có sự cố không, ai bị ảnh hưởng

Tập hợp:

- Thời điểm bắt đầu/đỉnh/giảm của tín hiệu.
- Tỷ lệ và số lượng lỗi theo route/method, status, error family.
- Mẫu số traffic cùng khoảng; lưu ý request volume thấp.
- Caller cohort, SDK/version và region/release ring bị ảnh hưởng.
- Thời điểm deploy, thay đổi config/secret/feature flag hoặc upstream incident liên quan.

Đặt câu hỏi đối chứng: **endpoint khác có cùng dependency** có lỗi không? **Stable và canary** có cùng tỷ lệ không? Nếu chỉ canary lỗi ngay sau rollout, đây là bằng chứng mạnh cho một regression, dù vẫn cần xác minh chính xác thay đổi gây lỗi.

### 12.3. Bước 2 — Kiểm tra bằng chứng gần nguyên nhân

Ví dụ `POST /v1/shipments` trả 503:

1. Gateway có nhận response 503 từ app hay tự tạo 503 khi upstream unavailable?
2. Shipping API đã vượt request deadline, cạn pool, circuit breaker mở hay carrier adapter lỗi?
3. Carrier adapter log thể hiện timeout kết nối, TLS, HTTP 5xx, HTTP 429 hay đọc body quá lâu?
4. Dependency metrics có tương quan với spike không?
5. Có thay đổi retry policy làm tăng tải carrier không?
6. Có request đã commit nhưng response bị mất và cần đối soát không?

**Không thay đổi retry/timeout/scale trước khi biết cơ chế nào đang gây tải**, trừ biện pháp containment khẩn nhằm bảo vệ dữ liệu và tính sẵn sàng theo runbook.

### 12.4. Bước 3 — Chọn hành động theo hậu quả

| Bằng chứng | Biện pháp có thể cân nhắc | Điều không nên làm |
| --- | --- | --- |
| SDK cũ gửi field không còn được chấp nhận do provider đổi contract | Dừng rollout breaking change hoặc phục hồi tương thích; liên hệ consumer | Đổ lỗi cho SDK khi request hợp lệ theo contract cũ |
| Token expired hàng loạt sau rotate | Kiểm issuer/audience/JWKS cache/clock và kế hoạch rotation | Bỏ verification hoặc mở quyền để hết 401 |
| Một caller bị 429 đúng quota | Hướng dẫn backoff, kiểm tra traffic/retry, điều chỉnh quota qua policy | Scale vô hạn hoặc vô hiệu quota tùy tiện |
| 503 do queue đầy | Backpressure, giới hạn nhận mới, scale/khôi phục consumer an toàn | Trả 202 cho job chưa ghi bền vững |
| Carrier timeout tăng | Kiểm tra dependency, circuit breaker/retry budget, liên hệ provider | Retry POST không idempotency đến khi thành công |
| DB commit nhưng gateway timeout | Tra cứu operation/idempotency và đối soát | Khẳng định chưa commit chỉ vì nhận 504 |
| Cross-tenant response từ cache | Ngăn phục vụ nội dung sai, revoke/purge theo runbook, xử lý incident bảo mật | “Chờ TTL hết” khi đang lộ dữ liệu |
| 404 tăng do scan URI lạ | Giới hạn request/abuse protection và tiếp tục theo dõi | Alert toàn đội như database outage không có bằng chứng |

### 12.5. Bước 4 — Kiểm chứng sau hành động

Sau rollback/fix/capacity change:

- Tỷ lệ lỗi theo **route và caller cohort** có giảm thực sự không?
- Tình trạng `UNKNOWN_OUTCOME`, backlog, DLQ và operation FAILED có được giải quyết không?
- Có còn user/partner chịu ảnh hưởng dù tổng 5xx đã về bình thường?
- Có side effect trùng, record sai hoặc dữ liệu lộ cần đối soát/khắc phục không?
- Telemetry có ghi nhận đúng nguyên nhân đã được xác minh không?
- Runbook và contract tests cần được cập nhật điểm nào?

**“5xx giảm” không đồng nghĩa incident đã đóng** nếu còn những operation không biết kết quả hoặc dữ liệu sai.

## 13. Tình huống A: 422 tăng đột ngột chỉ ở một nhóm bên gọi

### 13.1. Dữ liệu quan sát

Trong 30 phút sau bản API mới:

| Segment | Baseline `422` | Candidate `422` | Đặc điểm |
| --- | ---: | ---: | --- |
| `POST /v1/shipments` + old ERP SDK | 1% | 38% | Thiếu `warehouseId` |
| `POST /v1/shipments` + new ERP SDK | 1% | 1,2% | Có `warehouseId` |
| `GET /v1/shipments/{id}` | 0,2% | 0,2% | Không đổi |

Request của SDK cũ theo hợp đồng đang được hỗ trợ:

```json
{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17"
}
```

Provider mới yêu cầu `warehouseId`:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "violations": [
    {"path":"/warehouseId","code":"REQUIRED_FIELD"}
  ]
}
```

### 13.2. Phân loại

```text
operation         = POST /v1/shipments
caller_group      = partner_erp_old_sdk
http_status       = 422
error_family      = validation
error_code        = REQUIRED_FIELD
suspected_cause   = request_contract_regression
confirmed_cause   = (chưa kết luận)
```

Nếu trước phát hành `warehouseId` là optional theo public contract, còn sau bị bắt buộc ở cùng version, đây có thể là **breaking change của provider**. Kiểm chứng bằng spec revision, old-client fixture và thời điểm thay đổi. Không chỉ ra lệnh “tất cả đối tác nâng SDK ngay” khi hợp đồng đang hỗ trợ chưa cho phép đổi.

### 13.3. Hành động

1. Dừng mở rộng canary của validation mới.
2. Chạy old-client contract test trên candidate.
3. Xác định có thể duy trì hành vi cũ một cách **đúng nghiệp vụ** không; nếu không thể suy `warehouseId` an toàn, cần version/migration thay vì default bừa.
4. Thông báo consumer bị ảnh hưởng theo kênh đã đăng ký.
5. Theo dõi `422` theo route, caller cohort và violation code sau khi fix.

**Bài học:** một đợt `4xx` cao có thể là **sự cố do provider thay contract**, không phải “client gửi request sai” theo nghĩa trách nhiệm.

## 14. Tình huống B: 429 của một đối tác hay 503 của cả dịch vụ?

### 14.1. Hai biểu hiện tưởng giống nhau

**Trường hợp 1:** Một đối tác gửi 5.000 request/phút trong khi quota là 1.000/phút. API trả `429` cho các request vượt quota:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

**Trường hợp 2:** Nhiều caller đều nhận `503` do queue tạo shipment không còn nhận được việc:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 15
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_UNAVAILABLE"
}
```

Các thời lượng và code là **ví dụ**, không phải lịch retry mặc định cho hệ thống thực.

### 14.2. Ma trận chẩn đoán

| Dấu hiệu | Nghiêng về policy `429` | Nghiêng về capacity `503` |
| --- | --- | --- |
| Caller ảnh hưởng | Một/vài caller vượt quota | Nhiều caller, kể cả dưới quota |
| Metrics | Rate-limit decision tăng theo caller cohort | Queue depth/pool saturation tăng |
| Status | `429` theo policy | `503` do service không sẵn sàng |
| Hành động | Backoff, quota review, kiểm soát client retry | Backpressure, xử lý backlog, capacity/recovery |
| Không nên | Retry ngay theo vòng lặp ngắn | ACK `202` khi job chưa commit |

**Không chỉ dựa vào mã:** Có gateway dùng status khác theo contract, hoặc `503` có thể xảy ra vì maintenance thay vì overload. Phải đối chiếu reason code và saturation/dependency evidence.

### 14.3. Đừng tự biến một caller thành nguồn DoS vì retry

Một SDK nhận `429` rồi retry không backoff có thể làm quota violation tăng. Nếu service lại retry `503` tới carrier không có giới hạn, tải có thể lan truyền. Theo dõi:

- Số attempts trên một logical operation.
- Phần trăm request có retry và delay thực tế so với guidance.
- Queue depth, connection pool và dependency request rate.
- Số operation hoàn thành cuối cùng và số còn uncertain.

Từ góc nhìn vận hành, **tỷ lệ retry cao** là một triệu chứng cần phân tích; không chỉ tăng quota hoặc scale mà không xét feedback loop.

## 15. Tình huống C: GET 404 tăng do quét URI hay do route mới bị lỗi?

### 15.1. Hai khả năng khác nhau

Ví dụ số `404` tăng từ 100 lên 20.000/giờ:

- **Khả năng A:** request tới URI không thuộc hợp đồng như `/admin`, `/.git`, `/wp-admin`; nhiều nguồn chưa xác thực đang scan dịch vụ.
- **Khả năng B:** mobile app cũ gọi `GET /v1/shipments/{id}` nhưng gateway mới chỉ route `/v2`; request **hợp lệ theo contract cũ** bị trả 404.

Chỉ xem tổng 404 không phân biệt hai trường hợp.

### 15.2. Phân loại theo route có match hay không

Ở gateway/router, có thể ghi:

```text
route_match = matched | unmatched
http_route  = "/v1/shipments/{shipmentId}" | "_unmatched"
caller_type = verified_partner | anonymous
status     = 404
```

Khi route không match, **đừng thay `http_route` bằng đường dẫn thô** để khỏi tạo metric series theo mọi URL scan. Tại log được bảo vệ có thể lưu đường dẫn đã được lọc/truncate khi cần forensic và đảm bảo không chứa token/PII.

### 15.3. Quyết định dựa trên bằng chứng

| Bằng chứng | Nghi vấn | Hành động |
| --- | --- | --- |
| `_unmatched` 404 tăng, caller anonymous, path lạ | Scanner/probing | Abuse protection, theo dõi |
| `/v1/shipments/{id}` 404 tăng ở client cũ sau deploy | Route/contract regression | So baseline routing, rollback/fix compatibility |
| Route đúng, caller hợp lệ, ID bị thiếu | Resource not found bình thường hoặc dữ liệu lệch | Xác minh lifecycle/data mapping |
| Route đúng, nhiều tenant B gọi ID A | Có thể là truy cập sai scope | Theo dõi security, không tiết lộ existence |

**Đừng đưa 404 scanner vào availability SLI của các operation hợp lệ**, nhưng vẫn cần theo dõi abuse nếu nó tiêu thụ năng lực hoặc có dấu hiệu tấn công.

## 16. Tình huống D: 504 sau commit — lỗi HTTP, kết quả nghiệp vụ chưa rõ

### 16.1. Dòng thời gian

```mermaid
sequenceDiagram
    autonumber
    participant C as Partner ERP
    participant G as Gateway
    participant A as Shipping API
    participant D as Shipment DB
    C->>G: POST shipment, idempotency key K
    G->>A: Forward request
    A->>D: Commit shipment SHP-9027
    D-->>A: COMMIT success
    Note over G,A: Gateway deadline hết trước khi response tới
    G-->>C: 504 Gateway Timeout
    A-->>G: 201 Created (quá muộn)
    C->>G: Retry cùng ý định/key K
    G->>A: Forward retry
    A->>D: Lookup idempotent result
    D-->>A: Existing shipment SHP-9027
    A-->>C: Kết quả replay theo contract
```

Đường `A-->>C` cuối chỉ rút gọn việc phản hồi có thể đi qua gateway. Hành vi `504`/`201` cụ thể phụ thuộc deadline và network; phần quan trọng là **client nhận lỗi nhưng server đã commit**.

### 16.2. Ba số liệu không trùng nhau

```text
HTTP attempts:                    2
HTTP 5xx observed by client:      1
Logical create operations:        1
Shipments successfully created:   1
Duplicate shipments:              0
```

Nếu chỉ nhìn HTTP 5xx, nhóm có thể kết luận “tạo shipment thất bại”. Nếu chỉ nhìn DB thành công, nhóm có thể bỏ qua trải nghiệm client thấy timeout. Cần quan sát **cả request reliability và operation correctness**.

### 16.3. Tại sao phải có trạng thái chưa rõ?

Trường hợp không truy được idempotency result vì DB lỗi, caller có thể không biết shipment đã tạo hay chưa. Khi đó:

- Không khuyên client tạo một request mới bằng key khác ngay.
- Ghi nhận **UNKNOWN_OUTCOME** hoặc trạng thái tương đương.
- Truy vấn operation/shipments theo business reference khi hệ thống phục hồi.
- Đối soát với carrier/outbox trước khi xác nhận thất bại cuối cùng.
- Giới hạn và theo dõi số operation còn chưa được kết luận.

Một hệ thống quan sát trưởng thành phải cho biết **đội nào đang sở hữu danh sách unknown outcomes**, không chỉ số lượng 504.

## 17. Alerting: tín hiệu nào cần đánh thức đội trực, tín hiệu nào chỉ cần dashboard?

### 17.1. Cảnh báo dựa trên ảnh hưởng, không phải mỗi dòng lỗi

Một alert hữu ích phải có:

- **Điều kiện đo:** chỉ số, mẫu số, operation/region/caller cohort và cửa sổ.
- **Mức độ nghiêm trọng:** hậu quả tới khách hàng, dữ liệu, quyền hoặc hợp đồng.
- **Owner:** ai chịu trách nhiệm đánh giá đầu tiên.
- **Runbook:** bước đầu để xác định phạm vi và kiểm chứng giả thuyết.
- **Tiêu chí phục hồi:** điều kiện để hạ cảnh báo và xử lý hậu quả còn tồn.

Không nên cấu hình “mỗi HTTP 500 gửi một thông báo trực đêm” nếu API có traffic lớn. Ngược lại, một **cross-tenant data leak** hoặc **duplicate payment** có thể cần phản ứng khẩn **ngay từ một trường hợp đã xác minh**.

### 17.2. Bảng alert theo operation và hậu quả

| Tín hiệu | Loại cảnh báo | Điều kiện cần cân nhắc | Hành động khởi đầu |
| --- | --- | --- | --- |
| 5xx ratio `POST /v1/shipments` tăng | Availability / operations | Tỷ lệ và số lượng request đủ lớn hoặc burn rate vượt SLO | Triage theo route, dependency, deploy |
| 422 tăng ở old SDK cohort | Contract regression | Spike so baseline sau release | So schema/SDK fixture và rollout |
| 401 tăng đồng loạt nhiều caller | Identity/config | Tương quan key rotation/issuer change | Kiểm config, issuer, JWKS, clock |
| 429 tăng ở một caller | Traffic management | Vi phạm quota kéo dài, retries bùng | Kiểm backoff, entitlement, thông báo |
| 503 + queue saturation | Capacity | Queue depth/age vượt ngân sách | Backpressure, worker recovery |
| Unknown outcomes vượt ngưỡng hoặc quá tuổi | Data integrity | Operation chờ đối soát quá deadline | Truy vấn nguồn và reconcile |
| Webhook signature invalid tăng | Security/integration | Spike theo sender/key rotation | Kiểm secret/canonicalization và abuse |
| Webhook processing lag tăng | Workflow reliability | Terminal outcome chậm hơn SLO | Worker/queue/dependency triage |
| Cache stale vượt mức cho phép | Data freshness | `asOf`/version vượt business freshness bound | Invalidation/revalidation |
| Cross-tenant response được xác minh | Security incident | Một vi phạm đúng bằng chứng | Containment, incident response |
| Duplicate money/order side effect | Data integrity | Một vi phạm không được cho phép | Ngăn xử lý trùng và đối soát |

Ngưỡng định lượng (tỷ lệ lỗi, số phút, queue depth) cần dựa trên **traffic, SLO và business impact của hệ thống thật**. Không có một ngưỡng “5% trong 5 phút” an toàn cho tất cả operation.

### 17.3. Cảnh báo theo tỷ lệ phải tính đến mẫu nhỏ

Giả sử một endpoint chỉ có 2 request trong 10 phút và 1 request lỗi. Error rate là **50%**, nhưng mức độ bất thường thống kê khác với 5.000 lỗi/10.000 request. Nên:

- Kết hợp **request count tối thiểu**, error budget hoặc số lỗi tuyệt đối.
- Dùng synthetic probe có phạm vi cho operation cực ít traffic khi phù hợp.
- Không loại một lỗi bảo mật nghiêm trọng chỉ vì mẫu nhỏ.
- Khi traffic bằng 0, không suy error rate bằng 0 để kết luận endpoint khỏe; có thể cần alert **absence of expected traffic** riêng.

### 17.4. Một ví dụ truy vấn kiểu PromQL (minh họa)

Giả sử đã triển khai metric counter `api_http_requests_total` với label `service`, `method`, `route`, `status_class`:

```promql
sum(
  rate(api_http_requests_total{
    service="shipping-api",
    method="POST",
    route="/v1/shipments",
    status_class="5xx"
  }[5m])
)
/
sum(
  rate(api_http_requests_total{
    service="shipping-api",
    method="POST",
    route="/v1/shipments"
  }[5m])
)
```

Đây là **ví dụ về tỷ lệ HTTP 5xx attempts trong cửa sổ 5 phút**, không phải truy vấn SLO đầy đủ. Cần:

- Xác minh tên metric/labels đúng với collector thực.
- Xử lý denominator bằng 0/no data theo chính sách alert.
- Loại những traffic không thuộc SLI bằng bộ lọc đồng nhất ở tử/mẫu.
- Nếu metric được thu thập bằng sampling, **không mặc định rate đại diện đầy đủ**.
- Không cộng hai tầng gateway và API như hai request độc lập của consumer.

Ví dụ nhóm theo endpoint:

```promql
sum by (method, route) (
  rate(api_http_requests_total{
    service="shipping-api",
    status_class="5xx"
  }[5m])
)
```

Truy vấn thứ hai cho biết **số 5xx/giây theo operation**, không phải tỷ lệ vì chưa chia mẫu số. Sự khác biệt này cần ghi rõ trên dashboard để người xem không diễn giải sai.

### 17.5. Alert trên logical operation khác alert HTTP

Nếu hệ thống có `api_operation_outcomes_total`, có thể theo dõi:

- Bao nhiêu operation được accepted nhưng không đạt terminal state trước deadline?
- Bao nhiêu operation thất bại cuối cùng theo domain?
- Bao nhiêu operation đang ở `UNKNOWN_OUTCOME` và tuổi lớn nhất?
- Có duplicate side effect đã được xác minh?

Một API có HTTP availability tốt nhưng **tỷ lệ worker failure cao** phải được cảnh báo bằng **workflow SLI**. Không chờ một HTTP `5xx` xuất hiện khi mọi request POST đều trả `202`.

## 18. Ma trận kiểm thử thiết bị đo và logic phân loại lỗi

### 18.1. Vì sao observability cũng cần contract tests?

Nếu API thực thi đúng nhưng instrumentation sai, đội vận hành có thể:

- Không phát hiện 503 ở một endpoint.
- Gắn lỗi của tenant A thành tenant B.
- Coi 202 accepted là business success.
- Đếm retry ba lần như ba đơn hàng thất bại.
- Log bearer token hoặc PII.
- Tạo hàng triệu metric series từ path ID.
- Gửi alert nhầm đội vì mapper dùng status thay root-cause evidence.

Do đó, ma trận kiểm thử observability cần kiểm tra **đường xuất telemetry và logic phân tích**, không chỉ HTTP response.

### 18.2. Ma trận case theo từng trục

| ID | Tình huống | Assertion phải kiểm chứng | Mức |
| --- | --- | --- | --- |
| `OBS-01` | GET đúng route với ID khác nhau | Cùng `http.route` template, không có raw ID trong metric | P0 |
| `OBS-02` | POST và GET cùng path | Tách theo HTTP method/operation | P1 |
| `OBS-03` | URI ngoài router trả 404 | `route_match=unmatched`, không sinh label path vô hạn | P0 |
| `OBS-04` | Environment staging và production có traffic | Metrics không gộp production với staging | P1 |
| `OBS-05` | 201/202/204 ở các operation khác | Không coi mọi 2xx là business complete | P0 |
| `OBS-06` | Request không có token | Caller ghi là anonymous/unverified | P0 |
| `OBS-07` | Header tự khai `X-Partner-Id` nhưng token của caller khác | Không tin caller identity chưa verify | P0 |
| `OBS-08` | Partner được xác thực thuộc cohort cũ | Nhãn nhóm đáng tin, không chứa tenant ID riêng | P1 |
| `OBS-09` | Lưu metric với mã shipment/order | Test từ chối raw resource ID làm label | P0 |
| `OBS-10` | Request/response chứa email, địa chỉ, token | Logs/traces không lưu raw secret/PII ngoài policy | P0 |
| `OBS-11` | 401 do token hết hạn | Error family authn, không gắn DB outage | P1 |
| `OBS-12` | 403 đúng policy cross-tenant | Family authz, response không lộ existence ngoài policy | P0 |
| `OBS-13` | 404 do route không match | Phân biệt với resource not found của route hợp lệ | P1 |
| `OBS-14` | 404 do resource không tồn tại | Không xem là transport failure | P1 |
| `OBS-15` | 409 do business state | Family business_conflict, action không phải retry vô hạn | P1 |
| `OBS-16` | 412 do ETag cũ | Family concurrency, state không bị ghi đè | P1 |
| `OBS-17` | 422 do request contract | Có `error.code`/violation type phù hợp, không dump body | P1 |
| `OBS-18` | 429 do quota một caller | Phân biệt quota với 503 capacity | P1 |
| `OBS-19` | 503 từ worker queue full | Ghi failure layer/capacity đúng evidence | P0 |
| `OBS-20` | 503 do carrier dependency timeout | Ghi dependency family, chưa khẳng định carrier down | P1 |
| `OBS-21` | 504 ở gateway, app đã commit POST | HTTP attempt fail, logical outcome unknown/succeeded theo chứng cứ | P0 |
| `OBS-22` | DNS/TLS/connection reset | Không có HTTP status giả được coi là chuẩn | P1 |
| `OBS-23` | Một request sinh ba exception logs | Request counter chỉ tăng một lần ở điểm sở hữu | P1 |
| `OBS-24` | Hai retry của cùng idempotency key | HTTP attempts=2, logical operation=1 theo policy | P0 |
| `OBS-25` | 202 accepted, worker sau đó FAILED | HTTP 2xx và operation failure đều được ghi | P0 |
| `OBS-26` | 202 accepted, worker chưa hoàn thành | Operation pending/age được đo, không bị coi terminal success | P0 |
| `OBS-27` | GET trả ETA stale hợp lệ | Degraded metric/cờ freshness phản ánh đúng | P1 |
| `OBS-28` | GET cần fresh nhưng dependency lỗi | Không phát metric business success giả | P0 |
| `OBS-29` | Error family không được biết | Phân loại `unknown` và giữ bằng chứng điều tra | P1 |
| `OBS-30` | Một trace mất span do sampling | Metrics request vẫn phản ánh traffic không bị lấy mẫu sai | P1 |
| `OBS-31` | Trace context header giả/không hợp lệ | Ingress áp policy tin cậy, không tạo nhãn vô hạn | P0 |
| `OBS-32` | Async operation qua queue | Có operation ID/correlation hoặc trace links phù hợp | P1 |
| `OBS-33` | Một cohort có 2 requests và 1 lỗi | Dashboard hiện cả tỷ lệ 50% và sample count | P1 |
| `OBS-34` | Traffic 0 ở operation thường có traffic | No-data/absence được xử lý riêng, không nói “0% lỗi = khỏe” | P1 |
| `OBS-35` | 5xx tập trung ở POST hiếm | Dashboard route breakdown phát hiện, không bị GET che | P0 |
| `OBS-36` | 422 tăng sau canary của một SDK cohort | Alert/triage nhìn được trước/sau candidate | P1 |
| `OBS-37` | 401 tăng đồng loạt sau JWKS rotation | Có bằng chứng identity/config và hướng điều tra | P0 |
| `OBS-38` | Webhook retry trùng | Không đếm một logical event thành nhiều thành công nghiệp vụ | P0 |
| `OBS-39` | Dữ liệu lộ chéo tenant do cache | Có signal, containment và security incident path | P0 |
| `OBS-40` | Worker tạo duplicate payment | Business integrity alert độc lập HTTP status | P0 |
| `OBS-41` | API rollout rồi rollback | Release ring/version metrics hỗ trợ đối chiếu | P1 |
| `OBS-42` | Đường lỗi trả Problem Details | Public code ổn định, internal cause không leak | P1 |
| `OBS-43` | Nhiều request sai signature webhook | Security metrics bảo toàn và không log secret | P0 |
| `OBS-44` | Operation UNKNOWN_OUTCOME quá deadline | Alert gắn owner và reconciliation workflow | P0 |
| `OBS-45` | Thay đổi error-code mapping | Contract/consumer tests phát hiện nếu không tương thích | P1 |
| `OBS-46` | Metrics backend tạm không sẵn sàng | Telemetry failure không làm lỗi chính request hoặc lộ dữ liệu ngoài policy | P1 |
| `OBS-47` | Cardinality tăng sau thêm label mới | Giới hạn/budget metric series và alert được kiểm | P1 |
| `OBS-48` | Log retention hết hạn | Audit/forensic policy và xóa dữ liệu được tuân thủ | P1 |
| `OBS-49` | Canary lỗi nhỏ nhưng có security violation | Hard gate ngừng rollout, không chờ 5xx threshold | P0 |
| `OBS-50` | Dữ liệu vẫn lệch sau khi 5xx giảm | Incident không đóng trước đối soát nghiệp vụ | P0 |

### 18.3. Cách test mẫu số và semantics retry

Một test tích hợp chủ động gửi:

```text
10 GET /v1/shipments/{id} thành công
 2 POST /v1/shipments:
   - Attempt 1: gateway trả 504 sau server commit
   - Attempt 2: retry cùng key, response replay thành công
 1 request unmatched route trả 404
```

Kỳ vọng:

- GET attempts = 10 trong nhóm `GET /v1/shipments/{id}`.
- POST attempts = 2 trong nhóm `POST /v1/shipments`; 5xx observed HTTP attempts = 1 nếu request đầu được ghi đúng tại điểm đo gateway.
- Logical shipment creations = 1; duplicate creations = 0.
- Unmatched 404 không tăng request count của GET shipment detail đã match.
- Không có metric label chứa ID shipment, full path hoặc idempotency key.
- Nếu operation vẫn chưa được đối soát tại thời điểm quan sát, phải có trạng thái/metric **unknown outcome** và chỉ thay đổi sang terminal sau bằng chứng.

**Đừng yêu cầu cùng một request tăng ở cả gateway và API rồi cộng hai counter như hai cuộc gọi của user.** Cần xác định **điểm đo chính** cho SLI và dùng các tầng khác làm diagnostic signals.

### 18.4. Kiểm tra log redaction bằng fixture an toàn

Sử dụng token/secret **giả do test tạo**, gửi request chứa chuỗi marker:

```text
Authorization: Bearer TEST_TOKEN_DO_NOT_LOG_7731
X-Api-Key: TEST_API_KEY_DO_NOT_LOG_7731
name: "PERSONAL_DATA_TEST_MARKER_7731"
```

Sau test, quét log/traces/export payload để xác nhận marker nhạy cảm **không xuất hiện ngoài trường hợp được phép và đã redacted**. Không dùng credential production hoặc PII thật làm test data. Nếu phát hiện rò rỉ telemetry, cần coi đó là lỗi bảo mật của observability pipeline, không chỉ lỗi format log.

## 19. Gherkin: kiểm thử phân loại lỗi theo operation, caller và hậu quả

```gherkin
Feature: Phân loại và hành động được trên lỗi của Shipping API

  Scenario: Không tạo metric series theo mỗi shipment ID
    Given GET /v1/shipments/SHP-9027 thành công
    And GET /v1/shipments/SHP-9028 thành công
    When telemetry được xuất từ server
    Then cả hai request thuộc route template /v1/shipments/{shipmentId}
    And không có metric label chứa raw shipment ID

  Scenario: Caller chưa xác minh không thể tự chọn tên đối tác
    Given một HTTP request không có token hợp lệ
    And request tự gửi header X-Partner-Id bằng partner-A
    When gateway phân loại caller
    Then caller được xếp vào nhóm chưa xác thực theo policy
    And không được coi là verified partner-A chỉ vì header

  Scenario: 422 tăng sau khi contract đổi
    Given old ERP SDK gửi body hợp lệ theo contract cũ
    And candidate provider bắt buộc thêm warehouseId
    When request đi qua POST /v1/shipments
    Then response thể hiện validation error
    And metrics nhóm theo operation và old SDK cohort
    And triage liên kết với thay đổi contract đang đánh giá

  Scenario: Gateway timeout sau khi POST đã commit
    Given backend commit shipment cho idempotency key K
    And gateway trả 504 vì quá deadline
    When vận hành tra cứu request và operation
    Then HTTP attempt được ghi là thất bại theo quan sát client
    And business result không bị khẳng định thất bại nếu đã commit
    And retry được xử lý bằng idempotency/reconciliation

  Scenario: Export được nhận nhưng worker thất bại sau đó
    Given POST /v1/exports đã ghi durable job và trả 202
    And worker sau đó kết thúc với FAILED
    When dashboard tính kết quả
    Then HTTP accept success và business operation failure được phân biệt
    And failed operation được ghi nhận dù không có HTTP 5xx mới

  Scenario: Caller tenant B không được nhận dữ liệu tenant A từ cache
    Given tenant A đã GET và cache có representation riêng
    And tenant B không có quyền đọc cùng resource
    When tenant B GET qua edge cache
    Then không có dữ liệu A trong response
    And security telemetry đủ để điều tra trong policy bảo mật

  Scenario: Không dùng tổng error rate để che lỗi một endpoint
    Given GET shipment có nhiều request thành công
    And POST shipment ít request nhưng một nửa trả 5xx
    When dashboard hiển thị lỗi của Shipping API
    Then có biểu đồ lỗi theo từng method và route template
    And người vận hành nhìn thấy số mẫu của POST
```

Các kịch bản là **hợp đồng kiểm thử ở cấp hành vi**. Chúng chỉ được coi PASS khi runner đã có steps thực thi, assertions trên exporter/log/DB và dữ liệu thử độc lập.

## 20. Mẫu runbook phân tích một nhóm lỗi

### 20.1. Runbook cần trả lời điều gì?

Một alert như “`POST /v1/shipments` 5xx tăng” nên trỏ tới một tài liệu có:

1. **Tên/ý nghĩa của tín hiệu:** đang đo HTTP attempts hay logical operations?
2. **Phạm vi và mức độ:** route, caller cohort, region, SLO và tác động nghiệp vụ.
3. **Nguồn bằng chứng:** dashboard, logs, traces, DB/queue trạng thái được phép truy vấn.
4. **Giả thuyết thường gặp:** queue full, carrier timeout, deployment config, DB connection.
5. **Lệnh/đường kiểm chứng an toàn:** cách lọc bằng tags chuẩn hóa, không phải câu lệnh thay đổi dữ liệu tùy tiện.
6. **Biện pháp giảm thiểu đã được duyệt:** rollback, giới hạn tiếp nhận, đóng feature flag, điều phối dependency.
7. **Điều không được làm:** retry POST không idempotent, trả 202 khi job chưa lưu, tắt auth để hết 403.
8. **Điểm chuyển cấp:** khi nghi mất/lộ dữ liệu, duplicate side effect, unknown outcome lớn.
9. **Điều kiện đóng:** lỗi giảm, backlog/unknown outcomes được xử lý, kết quả nghiệp vụ được đối soát.

### 20.2. Ví dụ template runbook

```yaml
runbookId: SHIPPING-CREATE-5XX
title: "POST /v1/shipments - elevated 5xx"
signal:
  metric: "api_http_requests_total"
  service: "shipping-api"
  method: "POST"
  route: "/v1/shipments"
  statusClass: "5xx"
  scope: "eligible production HTTP attempts at trusted gateway"
owner:
  primary: "shipping-api-oncall"
  escalation: "sre-and-carrier-integration"
triage:
  - "Verify request volume, 5xx ratio and start time"
  - "Break down by caller cohort, region and release ring"
  - "Compare 429/503/504 and internal error code"
  - "Inspect traces and dependency timeout metrics"
  - "Check operation UNKNOWN_OUTCOME and queue backlog"
containment:
  - "Use approved rollback/feature-flag process if regression confirmed"
  - "Apply bounded backpressure if queue saturation is confirmed"
  - "Preserve idempotency/reconciliation for write attempts"
doNot:
  - "Do not disable authorization"
  - "Do not blindly replay non-idempotent writes"
  - "Do not ACK an operation not durably accepted"
resolvedWhen:
  - "HTTP error rate and latency recover to agreed baseline"
  - "Pending/unknown outcomes are reconciled or owned"
  - "No unaddressed business data integrity incident remains"
```

Đây là **template minh họa**, không phải runbook đã cấu hình thực trong hệ thống nào. Khi dùng thật, phải thêm link dashboard, công cụ tracing, owner thực, mức severity, quy trình phê duyệt thao tác thay đổi production và các ngưỡng SLO đã thống nhất.

### 20.3. Mỗi error family có thể có runbook riêng

| Family | Runbook đầu tiên nên mở | Điều phải tránh |
| --- | --- | --- |
| Validation | Contract/SDK compatibility | Bỏ validation quan trọng để làm giảm 422 |
| Authentication | Token/JWKS/key rotation | Vô hiệu signature checks |
| Authorization | Resource access policy | Nới quyền không có phê duyệt |
| Quota | Traffic/backoff/entitlement | Xóa quota khi chưa phân tích lạm dụng |
| Capacity | Queue/DB pools/backpressure | Đẩy thêm tải vào downstream đang nghẽn |
| Dependency | Upstream status/network/timeout budget | Retry không giới hạn, bỏ idempotency |
| Business conflict | Domain state machine/reconciliation | Chuyển state cưỡng bức vì muốn giảm 409 |
| Unknown outcome | Idempotency/state lookup/manual reconciliation | Đánh dấu FAILED mà chưa biết commit hay chưa |
| Security/privacy | Containment/audit/notification process | Chờ dashboard tự hết báo |

## 21. Bài tập thực hành: điều tra ba đợt lỗi cùng lúc

### 21.1. Bối cảnh

Shipping API có ba nhóm client:

- **ERP cũ:** dùng SDK v1, tạo shipment bằng `POST /v1/shipments`.
- **ERP mới:** dùng SDK v2, cũng tạo shipment qua cùng operation.
- **Worker nội bộ:** đọc thông tin shipment và xử lý đối soát.

Trong khoảng 10:00–10:15, nhóm vận hành ghi nhận:

| Nhóm | Requests | 4xx | 5xx | Diễn giải sơ bộ |
| --- | ---: | ---: | ---: | --- |
| ERP cũ → POST shipments | 1.000 | 430 | 20 | Tỷ lệ 4xx tăng rất mạnh |
| ERP mới → POST shipments | 2.000 | 25 | 40 | 5xx có tăng nhẹ |
| Worker → GET shipments detail | 20.000 | 90 | 20 | Tổng volume lớn, lỗi tương đối thấp |
| Anonymous → các URI không có route | 50.000 | 49.900 | 5 | Có dấu hiệu scan |

Ngoài ra:

1. Lúc 09:58 có rollout một build mới, thêm validation bắt buộc `warehouseId`.
2. Carrier provider báo latency tăng từ 10:06, nhiều request bị timeout.
3. Queue tạo shipment có backlog từ 10:09.
4. Hệ thống có 13 logical operations `UNKNOWN_OUTCOME`.
5. Dashboard tổng theo tất cả requests trông như “API chỉ có một tỷ lệ 5xx nhỏ”.

### 21.2. Yêu cầu người học

1. Phân loại từng nhóm theo **operation + caller cohort + status/error family**.
2. Vì sao gộp 50.000 request từ scanner vào mẫu số có thể che rủi ro của POST?
3. Nhóm nào có thể chịu **breaking change do provider**, cần chứng cứ nào để kết luận?
4. Dữ liệu nào giúp phân biệt 503 do queue với 504 do gateway/carrier timeout?
5. 13 `UNKNOWN_OUTCOME` cần quy trình xử lý nào trước khi đội báo incident đã kết thúc?
6. Tại sao không khuyên ERP retry POST bằng **idempotency key mới** chỉ vì nhận timeout?
7. Nếu `GET` thành công nhưng trả ETA hai giờ trước, cần thêm chỉ số gì ngoài HTTP 2xx?
8. Làm sao biểu diễn request không xác thực mà không tin header tên partner do client gửi?
9. Đề xuất ba alert cần on-call phản ứng và hai tín hiệu chỉ cần dashboard/điều tra theo lịch.
10. Thiết kế một log event và một trace annotation để chẩn đoán carrier timeout mà không lộ token, PII và internal secrets.
11. Nếu business outcome của tất cả 13 operation sau này đều thành công, có nên xóa lịch sử 504 khỏi metrics không?
12. Nếu rollback code giúp 422 giảm, nhưng queue vẫn tồn đọng và operation chưa rõ, đã đóng sự cố được chưa?
13. Làm thế nào để phân biệt một request attempt bị retry nhiều lần với nhiều ý định tạo shipment khác nhau?
14. Khi báo cáo sự cố cho đối tác, nên công bố mã lỗi/ảnh hưởng/mốc thời gian nào và tránh tiết lộ thông tin nội bộ nào?
15. Đề xuất hai contract/fault injection tests để sự cố tương tự không tái diễn.

### 21.3. Gợi ý trả lời

**Câu 1–3:** Nhóm theo method/route template và **caller cohort đã xác minh**. Traffic scanner không thuộc một operation hợp lệ được đánh giá SLO theo contract. Tỷ lệ 422 của ERP cũ gợi ý breaking validation, nhưng cần kiểm tra baseline spec, request fixture và thời điểm rollout trước khi quy trách nhiệm.

**Câu 4–6:** Cần trace edge/app/dependency, status/exception class cụ thể, queue depth và state commit. Unknown outcomes phải được đối soát theo operation/idempotency key; retry mới tùy tiện có thể tạo shipment thứ hai nếu lần đầu đã commit.

**Câu 7–10:** Theo dõi degraded/stale business observations, `asOf` và freshness. Caller chưa xác minh được gắn anonymous/unverified. Alert theo hậu quả: POST 5xx cao, unknown outcomes quá deadline, security/data issue. Mọi log/traces phải redact credential và định danh nhạy cảm.

**Câu 11–15:** HTTP 504 là **một kết quả quan sát thật** và vẫn phải được ghi cho request reliability, dù operation sau đó thành công. Không đóng incident khi backlog/unknown outcomes chưa có owner và trạng thái rõ. Contract tests nên gồm old-SDK request compatibility, timeout sau commit và retry cùng idempotency key; fault tests có thể gồm queue saturation và carrier latency.

## 22. Những nhầm lẫn phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “API lỗi 5%” tự đủ để hành động | Phải biết operation, caller, failure family, mẫu số và hậu quả |
| “HTTP 4xx là lỗi của client, không phải server.” | Provider đổi contract có thể làm request hợp lệ cũ bị từ chối |
| “HTTP 5xx chứng minh database đang lỗi.” | Cần kiểm tra edge/app/dependency, không đoán root cause |
| “Một request lỗi là một operation thất bại.” | Retry và async có thể khiến HTTP và business outcomes khác nhau |
| “202 nghĩa là công việc đã xong.” | 202 chỉ accepted theo contract, terminal state nằm ở workflow |
| “200 nghĩa dữ liệu luôn fresh.” | Response có thể chứa dữ liệu stale được công bố |
| “504 nghĩa backend chưa commit.” | Timeout có thể xảy ra sau commit; cần idempotency/đối soát |
| “Cứ retry POST sau 503 là an toàn.” | Cần biết idempotency, state và retry budget |
| “Error log count là failed request count.” | Một request có thể tạo nhiều logs hoặc không có log |
| “Có trace ID là biết đầy đủ mọi span.” | Sampling, context loss và instrumentation gaps vẫn có |
| “HTTP 404 tăng là website đang hỏng.” | Có thể là scanner, resource missing hoặc route regression |
| “Route label nên chứa URI đầy đủ để dễ tìm.” | Tạo high cardinality và nguy cơ PII/token leakage |
| “Caller ID từ request header là đáng tin.” | Cần verified identity; header tự khai có thể giả |
| “Cứ thêm mọi tenant ID vào metrics để phân tích.” | Cardinality và privacy; drilldown bằng log có quyền |
| “Severity ERROR chứng minh có incident.” | Cần đánh giá volume, impact, behavior và các tín hiệu khác |
| “Alert 50% lỗi luôn khẩn hơn 1%.” | Mẫu số và mức nghiêm trọng nghiệp vụ quyết định |
| “Đã hết 5xx là hết sự cố.” | Có thể còn backlog, unknown outcomes, dữ liệu sai hoặc lộ |
| “Chỉ metrics là đủ tìm root cause.” | Cần traces, logs, dependency evidence và đối soát |
| “Log request body đầy đủ sẽ giúp điều tra mọi lỗi.” | Có thể lộ token, PII và tăng chi phí lớn |
| “Gắn nhãn carrier down khi thấy một timeout.” | Chỉ có thể nêu failure trực tiếp; root cause cần xác minh |
| “Thêm chỉ số mới không gây rủi ro.” | Metrics label, exporter failure và retention cũng cần kiểm thử |
| “Có nhiều 422 thì nên nới validation cho xong.” | Có thể làm sai hợp đồng/bảo mật; cần phân biệt regression |

## 23. Checklist vận hành: phân loại lỗi có thể hành động

### 23.1. Thiết kế taxonomy và dữ liệu

1. **Mỗi HTTP operation có định danh ổn định**: method + route template, không dùng raw URI.
2. **Caller identity đáng tin**: phân nhóm từ credential đã xác minh, không tin header tự khai.
3. **Phân tách các lớp lỗi**: validation, authn, authz, business, quota, capacity, dependency, storage, deployment, transport, unknown.
4. **Public error contract và internal error taxonomy** có mapping rõ; không lộ chi tiết nhạy cảm.
5. **Trạng thái outcome đủ diễn đạt uncertain/pending**, không ép mọi attempt thành success/failure.
6. **Đơn vị đo rõ**: HTTP attempts, logical operations và business outcomes được tách.
7. **Nhãn metrics có budget/cardinality policy**, không đưa resource ID, token hoặc PII vào.
8. **Retention/access control** cho logs, traces, metrics, audit và forensic evidence được thiết kế.

### 23.2. Instrumentation và kiểm chứng

9. Gateway và backend có **điểm đo/owner** rõ, không đếm trùng attempts.
10. HTTP status/error code được phân loại nhất quán trên các service versions.
11. Có **request ID/trace context** được kiểm soát tại ingress và propagation hợp lệ.
12. Có telemetry cho **queue, worker, dependency, unknown outcomes và degraded responses** nếu luồng sử dụng.
13. Async tracing dùng links/correlation, không kéo dài HTTP span không đúng nghĩa.
14. Sampling không làm méo mẫu số SLI; có khả năng điều tra request quan trọng.
15. Test không log credential, raw body nhạy cảm, token, signing secret và PII ngoài policy.
16. Có test route normalization và hạn chế cardinality trước khi rollout nhãn mới.
17. Có kiểm thử lỗi hiếm: timeout sau commit, queue chưa durable, cache stale, webhook replay.
18. Có metrics/traces đủ để phân biệt proxy status với app/dependency outcome.

### 23.3. Dashboard, cảnh báo và runbook

19. Dashboard drilldown được **route → caller cohort → error family → trace/operation**.
20. Tỷ lệ lỗi luôn kèm **request count, time window và eligible denominator**.
21. 4xx được phân nhóm theo contract/auth/quota/state; không gộp chung với service availability.
22. Có alert cho **data integrity/security** độc lập ngưỡng 5xx.
23. Có SLI cho async terminal completion, backlog và unknown outcome age khi cần.
24. Alert có owner, runbook, ngưỡng và hành động/điểm chuyển cấp rõ.
25. Runbook yêu cầu xác minh nguyên nhân, không khẳng định root cause qua HTTP status.
26. Có cơ chế rollback/feature flag/capacity control **được phê duyệt** để giảm ảnh hưởng.
27. Có quy trình đối soát sau sự cố để xử lý lệnh ghi kết quả chưa rõ.
28. Chỉ đóng incident khi request health **và** hậu quả nghiệp vụ còn tồn đã được xử lý hoặc có owner cam kết.

## 24. Tổng kết

**Phân loại lỗi theo endpoint, bên gọi và nguyên nhân có thể hành động** biến các con số HTTP rời rạc thành thông tin vận hành hữu ích. Một hệ thống API tốt cần biết **operation nào** chịu ảnh hưởng, **nhóm caller đã xác minh nào** bị tác động và **failure layer/error family nào** đang có bằng chứng; từ đó dẫn tới owner, test, runbook hoặc biện pháp phục hồi phù hợp.

Không nên suy root cause chỉ từ HTTP status, đếm log như failed request, xem `202` là business success hay kết luận một `504` chứng minh thao tác ghi chưa thực hiện. Những luồng có retry, webhook và tác vụ dài cần phân biệt **HTTP attempts, logical operations, terminal outcomes và những kết quả chưa rõ phải đối soát**. Cache, dữ liệu stale, authorization và phiên bản consumer cũng có thể làm API gây sai quyết định dù server vẫn trả 2xx.

Cuối cùng, **metrics cho biết phạm vi và xu hướng, traces giúp lần theo đường xử lý, logs cung cấp chứng cứ theo request, dữ liệu nghiệp vụ xác nhận hậu quả**. Kết hợp taxonomy nhất quán, bảo vệ thông tin riêng tư, ma trận kiểm thử, dashboard theo operation/caller và cảnh báo có runbook sẽ giúp đội tích hợp **phát hiện đúng vấn đề, ưu tiên đúng hậu quả và khôi phục đúng hợp đồng API mà các bên đang dựa vào**.

