# Metric token active: đo trạng thái opaque access token chính xác và an toàn

## Mục tiêu học tập

Bài **“Metric token active”** thuộc chương **“Observability”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** hướng dẫn cách đo, giải thích và vận hành các chỉ số liên quan đến **opaque access token** trong hệ thống OAuth 2.0. Với opaque token, **Resource Server (RS)** thường kiểm tra token bằng **RFC 7662 Token Introspection** tại **Authorization Server (AS)**; nhiều hệ thống còn dùng cache, audience/scope validation, tenant policy và circuit breaker. Một metric tên “token active” rất dễ gây hiểu nhầm nếu không nói rõ nó được đo **ở tầng nào, trên đối tượng nào và theo mẫu số nào**.

Sau khi học, bạn có thể:

- Giải thích đúng ý nghĩa Boolean `active` của RFC 7662; phân biệt **kết quả introspection** với **số token duy nhất còn hiệu lực**, **request authentication** và **business authorization**.
- Thiết kế bộ counters/histograms/gauges cho AS, RS, introspection HTTP client và cache, kèm **đơn vị, ranh giới và cardinality** rõ ràng.
- Đo số lượng và tỷ lệ `active:true`, `active:false`, lỗi kết nối AS, caller authentication failure, malformed response, cache hit/miss, expired entry và wrong audience/scope.
- Tính các tỷ lệ đúng **denominator** trong Prometheus/PromQL; tránh lấy cache hit + introspection response làm một tổng mơ hồ.
- Quan sát khi AS mất khả dụng, token bị revoke nhưng cache chưa biết, token active nhưng RS từ chối và sự thay đổi thành phần Client/Resource Server.
- Instrument Spring Security **`OpaqueTokenIntrospector`**, Micrometer và OpenTelemetry mà không ghi raw token, secrets, subject, email hoặc scope tùy ý vào metric labels.
- Xây dashboard, alerts, error budget, runbook và acceptance tests có thể áp dụng trên hệ thống nhiều RS/tenants.

> **Giả định:** Hệ thống minh họa có `orders-api` và `payments-api` là Resource Servers, `auth-prod` là AS, bearer token là opaque handle; AS hỗ trợ RFC 7662 introspection. Các metric names, label values, thresholds và mã ví dụ trong bài là **quy ước đề xuất**, không phải metric chuẩn được RFC 7662 hay Spring Security tự tạo. Tên `issuer`, `client_id`, `tenant_id`, `sub` và `aud` được dùng theo **hợp đồng AS–RS**; một số trường tùy chọn trong RFC. Không đọc hoặc lưu token thật để phục vụ ví dụ.

## 1. “Token active” có thể là bốn điều hoàn toàn khác nhau

Giả sử AS trả một response:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-test-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

Kết quả này là một bằng chứng **AS coi token đang active trong ngữ cảnh introspection caller tại thời điểm kiểm tra**, không phải lời hứa rằng token sẽ tiếp tục active mãi đến thời điểm `exp` hoặc mọi API đều phải chấp nhận nó.

### 1.1. Bốn khái niệm cần tách

| Khái niệm được hỏi | Đơn vị | Nguồn bằng chứng | Điều KHÔNG chứng minh |
|---|---|---|---|
| **Introspection active result** | Số **lần** AS trả Boolean `active:true`. | AS response/RS verified HTTP adapter. | Không đếm token duy nhất, không biết request được authorize. |
| **Authenticated requests** | Số HTTP requests RS tạo principal hợp lệ. | Security filter/authentication manager sau validation. | Không chứng minh scope/object policy cấp quyền. |
| **Authorized business requests** | Số requests vượt route/domain policy. | Route authorization + domain service. | Không chứng minh tất cả tokens phát hành vẫn còn active. |
| **Currently active token inventory** | Số **token records duy nhất** AS đang xem là active tại một thời điểm. | AS token store/materialized view theo lifecycle policy. | Không thể suy trực tiếp bằng đếm introspection responses. |

Một token có thể được introspect 50 lần và chỉ được đếm **1** trong token inventory. Ngược lại, token đang active nhưng không ai sử dụng có thể **không xuất hiện** trong metrics introspection của RS.

### 1.2. Counter, histogram và gauge khác nhau

- **Counter:** chỉ tăng; phù hợp số lượt `active:true`, `active:false`, AS HTTP failures, authentication deny. Prometheus thường dùng hậu tố `_total`.
- **Histogram:** phân phối thời gian/kích thước; phù hợp introspection HTTP duration, cache entry age, revoke propagation latency. Metric histogram thường có `_bucket`, `_sum`, `_count`.
- **Gauge:** giá trị tức thời có thể tăng/giảm; phù hợp number of in-flight introspection calls, cache entries, breaker state hoặc token inventory từ **AS state store** khi được xây dựng có kiểm soát.
- **Không** dùng counter `active:true` rồi gắn nhãn gauge “active token count”; cả unit lẫn ý nghĩa đều sai.

### 1.3. Ví dụ một token được dùng nhiều lần

~~~text
T0:  Token O được AS phát, hiện active.
T1:  RS introspects Token O -> active:true (1 response).
T2:  RS cache hit Token O (0 AS response).
T3:  RS cache hit Token O (0 AS response).
T4:  Cache hết TTL, RS introspects lại -> active:true (1 response).
T5:  AS revoke Token O.
T6:  Cache chưa invalidated, RS hit metadata cũ (0 AS response).
T7:  Cache expired, RS introspects -> active:false (1 response).
~~~

Trong ví dụ này:

- AS đã trả **2** lần `active:true`, **1** lần `active:false`.
- RS đã xử lý **nhiều request**; kết quả authentication/authorization tại mỗi request còn tùy route policy và cache state.
- Token inventory của AS có thể là **1 rồi 0**, nhưng không được tính bằng 2 hay 3 introspection responses.
- Cache hit tại T6 có thể tạo **revocation lag**, dù mọi metric AS outcome đã được ghi đúng.

## 2. Định nghĩa chuẩn RFC 7662 trước khi đo metric

### 2.1. Introspection request

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_CALLER_CREDENTIAL_GIA_LAP>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<OPAQUE_ACCESS_TOKEN_GIA_LAP>&token_type_hint=access_token
~~~

Đây là **RS→AS** call. Client gửi Bearer tới Resource Server trên một hop khác. RS caller credentials phải được bảo vệ; không log HTTP Authorization header hay form token.

### 2.2. Kết quả active

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"active": true, "scope": "orders:read", "aud": ["orders-api"]}
~~~

`active` là **Boolean bắt buộc** trong RFC 7662 response. Các metadata khác, như `aud`, `scope`, `sub`, `exp`, có thể có tùy AS profile. Nếu profile RS yêu cầu audience/expiry mà AS không cung cấp, RS phải từ chối hoặc có binding đã được thỏa thuận — không tự bịa dữ liệu.

### 2.3. Kết quả inactive

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Đây là một **introspection outcome hợp lệ**. AS có thể trả `active:false` vì token không tồn tại, expired, revoked, hoặc caller không được phép tra cứu token theo policy. Không tự nhãn `revoked` cho tất cả `active:false`; không thể suy chính xác lý do từ response này.

### 2.4. Không phải kết quả inactive

| AS/HTTP kết quả | Phân loại chính xác | Không được đo là |
|---|---|---|
| HTTP 200, `active:true` Boolean | `active`. | Token inventory / authorized action. |
| HTTP 200, `active:false` Boolean | `inactive`. | AS outage hoặc chắc chắn revoked. |
| HTTP 200, `active:"true"` String | `malformed_response`. | `active`. |
| HTTP 200, thiếu `active` | `malformed_response`. | `inactive`. |
| HTTP 401/403 từ AS | `caller_auth_error` / `caller_forbidden`. | User token invalid. |
| HTTP 429 | `as_rate_limited`. | Inactive token. |
| HTTP 5xx | `as_server_error`. | Inactive token. |
| Connect/read timeout, DNS/TLS | `transport_error` / `timeout`. | Inactive token. |
| Token active nhưng aud sai | `active` ở AS; `wrong_audience` ở RS. | Authorized request. |
| Token active nhưng thiếu scope | `active` ở AS; `insufficient_scope` ở RS. | Inactive token. |

**Ranh giới metric:** Không trộn lỗi AS caller authentication với status 401 từ RS trả Client. Cùng mã HTTP 401 nhưng nguyên nhân và hành động khắc phục khác hoàn toàn.

### 2.5. Một token có thể được AS xác nhận active nhưng RS vẫn không cho phép

RS tiếp tục kiểm tra **issuer/AS trust**, **audience**, **scope**, **token type/exp**, **tenant binding**, **DPoP/mTLS sender proof nếu yêu cầu**, và **object/subject authorization**. Không dùng một metric `token_active=true` duy nhất để đại diện quyết định cuối.

## 3. Bản đồ observability theo các tầng

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"Bearer request"| G["Gateway / ingress"]
    G --> F["Resource Server authentication filter"]
    F --> K{"Introspection cache"}
    K -->|"Hit"| V["Metadata / policy validation"]
    K -->|"Miss"| H["RFC 7662 HTTP client"]
    H --> AS["Authorization Server"]
    AS --> H
    H --> V
    V --> P{"Route + domain permission"}
    P -->|"allow"| D[("Protected data")]
    P -->|"deny"| C
    F -.-> M["Metrics, logs and traces (redacted)"]
    K -.-> M
    H -.-> M
    AS -.-> M
    P -.-> M
~~~

### 3.1. Các mốc cần instrument

| Mốc | Tín hiệu | Người đo | Dễ nhầm ở đâu |
|---|---|---|---|
| HTTP ingress | Request thiếu Bearer, Bearer malformed, có Bearer. | Gateway/RS. | Missing token không nên introspect AS. |
| Cache lookup | Hit, miss, expired, bypass. | RS cache decorator. | Cache hit không phải AS trả active mới. |
| HTTP introspection | Attempts, duration, status/error class. | RS outbound HTTP client. | AS 401 caller khác Client 401. |
| Introspection parsing | Exact Boolean active/inactive, malformed. | Trusted RFC 7662 adapter/AS. | Không ép String thành Boolean. |
| Token acceptance | Principal accepted/rejected reason class. | RS auth boundary. | Success ở đây chưa đồng nghĩa business allow. |
| Route authorization | Allowed/insufficient scope/wrong audience. | RS security/domain. | Active token có thể bị 403. |
| Token state transition | Issued, expired, revoked, disabled. | AS token store/issuer. | Token inventory phải tính AS-side, không từ RS calls. |
| Revocation propagation | Commit→last RS deny. | AS+RS correlation trong security test/monitor. | Cache/replica lag bị che nếu chỉ nhìn AS state. |

### 3.2. Các bộ đếm không được cộng bừa

Một cached request có thể sinh:

~~~text
RS HTTP request total:        +1
RS cache hit total:           +1
RS authenticated total:       +1 (nếu token + RS policy hợp lệ)
AS introspection active:       +0 (không có AS call)
RS domain authorized total:   +1 hoặc +0
~~~

Một request khác có token active đúng AS nhưng sai audience:

~~~text
RS HTTP request total:        +1
RS cache miss total:          +1
RS AS introspection active:   +1
RS authenticated outcome:     rejected_wrong_audience
RS domain authorized total:   +0
~~~

**Không** thiết kế metric `oauth_token_active_total` chung mà vừa tăng ở AS introspection, vừa tăng mỗi cache hit, vừa tăng khi controller trả HTTP 200. Nếu cần nhiều góc nhìn, đặt tên tách bạch và mô tả đơn vị.

## 4. Đặt tên metric với ngữ nghĩa rõ ràng

### 4.1. Bộ metric gợi ý ở Resource Server

| Metric | Loại | Đơn vị/nhãn đáng quan tâm | Cách hiểu |
|---|---|---|---|
| `oauth2_rs_introspection_results_total` | Counter | `result=active\|inactive` | Số **response RFC 7662 hợp lệ được RS nhận** theo result. |
| `oauth2_rs_introspection_errors_total` | Counter | `error_class=caller_auth\|rate_limited\|server_error\|timeout\|transport\|malformed` | Số technical failures, tách khỏi inactive. |
| `oauth2_rs_introspection_attempts_total` | Counter | `as_cluster`, `attempt=initial\|retry` | Số HTTP attempts thực đến AS. |
| `oauth2_rs_introspection_duration_seconds` | Histogram | `as_cluster`, `result_class` | Độ trễ từng AS call/operation, có quy ước nhất quán. |
| `oauth2_rs_cache_lookups_total` | Counter | `outcome=hit_positive\|hit_negative\|miss\|expired\|bypass` | Số cache lookups của RS. |
| `oauth2_rs_cache_entry_age_seconds` | Histogram | `cache_tier`, `outcome` | Tuổi metadata lúc dùng. |
| `oauth2_rs_authentication_total` | Counter | `outcome=accepted\|rejected`, `reason_class` | Quyết định authentication/token policy. |
| `oauth2_rs_authorization_total` | Counter | `outcome=allowed\|denied`, `policy_class` | Quyết định route/domain authorization. |
| `oauth2_rs_introspection_inflight` | Gauge | `as_cluster` | Số operations đang chờ AS. |
| `oauth2_rs_cache_entries` | Gauge | `cache_tier` | Entries hiện tại, không phải active tokens của AS. |
| `oauth2_rs_revocation_detection_seconds` | Histogram | `resource_server`, `region` | Độ trễ phát hiện revoke theo phép đo được thiết kế. |

Tên label trong bảng dùng ký hiệu `\|` như phép liệt kê lựa chọn, không phải giá trị thực; chỉ tạo label value **một trong tập enum hữu hạn**.

### 4.2. Metric ở Authorization Server

AS có thể instrument:

- Counter số requests introspection được **xử lý hợp lệ**, theo `active`/`inactive`.
- Counter caller authentication failures và rate limiting, theo client category hoặc caller group **đã được cho phép**.
- Histogram latency token store lookup và AS introspection handler.
- Gauge token inventory active **nếu AS có cơ chế tính đáng tin/hiệu quả**, thường theo state materialization/event-sourced count, không scan token store mỗi lần Prometheus scrape.
- Counters token issuance, revocation và expiration transitions, phân biệt token type/grant theo enum.
- Replication lag/revocation event backlog nếu AS state phân tán.

**Không phải mọi AS đều công bố các metrics này**, và gauge inventory không nên được RS tự dựng bằng cách đếm token fingerprints đã thấy.

### 4.3. Những tên metric dễ gây nhầm

Nên tránh một tên `token_active` không ghi rõ đơn vị, phạm vi, mode. Tách:

~~~text
oauth2_rs_introspection_results_total{result="active"}
oauth2_rs_authentication_total{outcome="accepted"}
oauth2_as_active_tokens                 // nếu AS có gauge inventory đúng
oauth2_rs_cache_lookups_total{outcome="hit_positive"}
~~~

Không dùng giá trị trong Prometheus counter `active` để nói “hiện có X token đang sống”.

## 5. Tỷ lệ active: chọn đúng mẫu số

### 5.1. Active share trong các kết quả introspection hợp lệ

Gọi:

- A = số RFC 7662 responses Boolean `active:true`.
- I = số RFC 7662 responses Boolean `active:false`.

Tỷ lệ:

~~~text
active_response_share = A / (A + I)            // nếu A+I > 0
inactive_response_share = I / (A + I)
~~~

**Không** cho AS caller 401, HTTP 5xx, timeout hoặc malformed JSON vào denominator này. Nếu đưa technical error vào làm inactive, tỷ lệ active sụt khi AS down mà không có bằng chứng tokens mất hiệu lực.

### 5.2. Validated response rate khác active share

Nếu muốn biết AS có trả **response phân loại được** hay không:

~~~text
classified_result_rate =
    (A + I) / (A + I + caller_errors + transport_errors + malformed)
~~~

Phải xác định **đếm theo request hay attempt**, và liệu retries tạo thêm counts hay không. Chỉ số này về **độ tin cậy của đường xác minh**, không về tỷ lệ tokens hợp lệ.

### 5.3. Authenticated request success rate

~~~text
rs_authentication_accept_rate =
    count_RS_accepted_authentication_requests
    / count_all_RS_authentication_attempts
~~~

Mẫu số có thể bao gồm requests thiếu Bearer/malformed (nếu được định nghĩa như thế), hoặc chỉ token-present requests. Cần **ghi rõ**. Nếu API có public routes, không cộng public health 200 vào authenticated Bearer success.

### 5.4. Không dùng active share để suy tốc độ phát token

Ví dụ:

~~~text
10000 API requests
    9000 cache hits positive
     500 fresh introspections active:true
     100 fresh introspections active:false
     400 technical errors
~~~

Giả sử chỉ số fresh classified results: A=500, I=100 → **active share ≈ 83,3%**. Nhưng điều đó không chứng minh 83,3% **API requests** đã auth thành công, cũng không chứng minh 500 token duy nhất active. Nếu cache hit được đo khác ngữ cảnh, tỷ lệ requests được cấp quyền càng không suy ra được.

### 5.5. Cảnh báo sai mẫu số khi thay đổi TTL

Giảm cache TTL làm **nhiều token active được introspect lặp lại**, nên A tăng; tăng TTL làm AS response count giảm. Trong khi đó số actual active tokens tại AS có thể không đổi. So sánh “active token growth” trước/sau đổi TTL chỉ bằng counter AS/RS sẽ đưa ra kết luận sai.

## 6. PromQL: biến metric active thành số đo có thể diễn giải

Giả sử ứng dụng **tự instrument** counters có dạng:

~~~text
oauth2_rs_introspection_results_total{
  resource_server="orders-api", as_cluster="auth-prod",
  result="active"
}
oauth2_rs_introspection_results_total{
  resource_server="orders-api", as_cluster="auth-prod",
  result="inactive"
}
~~~

Đây là **tên metrics được đề xuất**, không phải metrics mặc định của RFC 7662 hoặc Spring Security. Khi triển khai, xác minh tên thực trong endpoint Prometheus và quy tắc Micrometer registry.

### 6.1. Tốc độ AS responses active trên giây

~~~promql
sum by (resource_server, as_cluster) (
  rate(oauth2_rs_introspection_results_total{result="active"}[5m])
)
~~~

Ý nghĩa: **số lần** AS trả `active:true` mà RS ghi nhận trên một giây trong cửa sổ 5 phút. **Không** đo số token duy nhất, và cache hits không được tăng metric này.

### 6.2. Active share trên classified responses

~~~promql
sum by (resource_server, as_cluster) (
  rate(oauth2_rs_introspection_results_total{result="active"}[5m])
)
/
clamp_min(
  sum by (resource_server, as_cluster) (
    rate(oauth2_rs_introspection_results_total{result=~"active|inactive"}[5m])
  ), 0.000001
)
~~~

Chỉ lấy `active` và `inactive` từ **RFC 7662 responses hợp lệ**; không cho AS HTTP 401 caller, 429/5xx, timeout hay malformed vào denominator. `clamp_min` tránh chia 0 nhưng không biến số ít samples thành bằng chứng tỷ lệ ổn định. Dashboard nên hiển thị **Insufficient samples/No data** khi traffic thấp.

### 6.3. Inactive response rate

~~~promql
sum by (resource_server, as_cluster) (
  rate(oauth2_rs_introspection_results_total{result="inactive"}[5m])
)
~~~

Tăng `inactive` có thể do token expired/revoked, Client refresh bug, traffic guessing, caller không được quyền xem token, hoặc negative-cache TTL đổi. **Không** mặc định đây là dấu hiệu AS outage.

### 6.4. AS technical errors theo nguyên nhân

~~~promql
sum by (resource_server, as_cluster, error_class) (
  rate(oauth2_rs_introspection_errors_total[5m])
)
~~~

`error_class` là enum hữu hạn, ví dụ `caller_auth`, `rate_limited`, `server_error`, `timeout`, `transport`, `malformed`. Không đưa exception message hoặc raw URL/user ID vào label.

### 6.5. Error share cần denominator cùng đơn vị

Nếu cả results và errors đều đếm **một logical introspection operation với final outcome**:

~~~promql
sum by (resource_server, as_cluster) (
  rate(oauth2_rs_introspection_errors_total[5m])
)
/
clamp_min(
  sum by (resource_server, as_cluster) (
    rate(oauth2_rs_introspection_results_total[5m])
    + rate(oauth2_rs_introspection_errors_total[5m])
  ), 0.000001
)
~~~

Nếu một metric đếm **HTTP retries/attempts**, metric kia đếm **operations**, tỷ lệ sai. Khi đó nên tạo counter thống nhất như `oauth2_rs_introspection_operations_total{outcome=...}`, và một counter khác cho retries.

### 6.6. Cache hit ratio và bypass

~~~promql
sum by (resource_server) (
  rate(oauth2_rs_cache_lookups_total{outcome=~"hit_positive|hit_negative"}[5m])
)
/
clamp_min(
  sum by (resource_server) (
    rate(oauth2_rs_cache_lookups_total{outcome=~"hit_positive|hit_negative|miss|expired"}[5m])
  ), 0.000001
)
~~~

Nếu privileged routes cố ý **bypass cache**, phải quyết định có tính `bypass` vào mẫu số và thể hiện riêng. Negative hit không phải authenticated success; nó là cached denial.

### 6.7. P95 introspection duration

~~~promql
histogram_quantile(
  0.95,
  sum by (le, as_cluster) (
    rate(oauth2_rs_introspection_duration_seconds_bucket[5m])
  )
)
~~~

Đây là thời gian AS HTTP call/operation theo histogram contract, **không** là API end-to-end latency. Với native histograms hoặc exporter khác, PromQL có thể khác. Aggregate buckets trước khi tính quantile, không lấy trung bình p95 từng pod.

### 6.8. Authenticated requests và authorized requests

~~~promql
sum by (resource_server) (
  rate(oauth2_rs_authentication_total{outcome="accepted"}[5m])
)
~~~

~~~promql
sum by (resource_server) (
  rate(oauth2_rs_authorization_total{outcome="denied"}[5m])
)
~~~

Một RS có thể có số authenticated tăng đồng thời number of denied actions tăng vì scope/object policy thay đổi. Không gọi `authenticated=accepted` là “business authorized”.

### 6.9. Lọc theo số mẫu tối thiểu

Ví dụ chỉ hiển thị phân tích active ratio nếu có ít nhất 100 classified responses trong 10 phút:

~~~promql
sum by (resource_server, as_cluster) (
  increase(oauth2_rs_introspection_results_total{result=~"active|inactive"}[10m])
) >= 100
~~~

Threshold **100 chỉ để minh họa**, cần chỉnh theo traffic/SLO và thời điểm trong ngày. Đừng coi `No data` tự động là `active share=0%` hoặc AS failure.

### 6.10. Lỗi query thường gặp

- Dùng raw counter sau restart mà không có `rate`/`increase`.
- Range quá ngắn so với scrape interval → noise/no data.
- Tử/mẫu group labels khác nhau → vector matching drop series.
- Đếm retry attempt trong result nhưng operation trong error → mẫu số không đồng nhất.
- Gộp nhiều AS caller policies vào một average → che outage localized.
- Thay cache TTL/retry budget làm mẫu số thay đổi mà không annotate deployment.
- Metric label theo token, subject, dynamic scope → high cardinality và rò dữ liệu.

## 7. Label cardinality và quyền riêng tư

### 7.1. Labels có thể dùng nếu hữu hạn

| Nhãn | Ví dụ | Điều kiện |
|---|---|---|
| `resource_server` | `orders-api`, `payments-api` | Catalog ổn định. |
| `as_cluster` | `auth-prod` | Alias từ config đáng tin, không raw URI. |
| `result` | `active`, `inactive` | Enum cố định. |
| `error_class` | `timeout`, `caller_auth` | Enum cố định. |
| `cache_outcome` | `hit_positive`, `expired` | Enum cố định. |
| `auth_stage` | `bearer_parse`, `introspection`, `policy` | Taxonomy hữu hạn. |
| `deployment_region` | `ap-southeast-1` | Region hợp lệ trong deployment. |
| `client_class` | `browser`, `workload`, `mobile` | Nguồn đáng tin, ít giá trị. |
| `route_template` | `/api/orders/{id}` | Không dùng URL chứa ID động. |

### 7.2. Những gì không nên làm metric labels

- Raw access/refresh tokens, authorization codes, session cookies.
- Hash/HMAC token fingerprint cho từng token, dù có vẻ đã được ẩn danh.
- Subject ID, username, email, nguyên văn IP hoặc user agent.
- RS Basic caller secret, full Authorization header, private key.
- Full AS introspection JSON, exception message, arbitrary URL.
- Scope string chứa tổ hợp vô hạn hoặc raw user scopes chưa chuẩn hóa.
- Tenant ID nhiều nghìn giá trị khi chưa security review và series-budget approval.

Metrics được index, có retention dài và có thể có nhiều người đọc. Pseudonymization bằng token hash vẫn cho phép liên kết hoạt động người dùng, không tự an toàn.

### 7.3. Cardinality tăng theo phép nhân

~~~text
50 resource servers
10 AS clusters
6 outcome classes
20 deployment regions
10,000 tenant identifiers

Worst-case combinations:
50 * 10 * 6 * 20 * 10000 = 600,000,000
~~~

Không phải mọi tổ hợp đều xuất hiện, nhưng thiết kế này có thể làm quá tải TSDB và lộ tenant identifiers. **Không thêm tenant ID làm label chỉ vì tiện debug.**

### 7.4. Cách giám sát theo tenant an toàn hơn

1. Group/tiers có danh sách giá trị hữu hạn, được duyệt.
2. Restricted audit events cho tenant-specific investigations với ACL/retention chặt.
3. Correlation ID trong logs/traces được kiểm soát, không dùng raw token.
4. Aggregation offline cho báo cáo với ngưỡng ẩn các nhóm quá nhỏ.
5. Dashboard tenant riêng chỉ khi series budget, quyền đọc và data isolation được phê duyệt.

### 7.5. Nhãn từ Client không tự đáng tin

Client có thể gửi `X-Tenant`, `X-Issuer`, `X-Client-Type` tùy ý. Không dùng các headers chưa xác minh để gán issuer/tenant label giống như authorization fact; cần trusted server config hoặc AS metadata đã xác thực, đồng thời khống chế cardinality.

## 8. Cache làm metric active bị selection bias

### 8.1. Cache hit không làm AS active result tăng

~~~text
1000 protected API requests with Token O
995 positive cache hits
5 AS RFC 7662 active:true responses

RS API requests count       = 1000
RS cache hit_positive count = 995
RS introspection active     = 5
~~~

Không suy có 5 active tokens; nhiều khả năng chỉ có **một token được dùng lặp** trong fixture này. Mỗi request vẫn cần route/tenant/object policy.

### 8.2. Active share trên AS có thể thiên lệch

Token active được sử dụng nhiều có thể **ít bị introspect** vì cache. Invalid tokens mới lặp lại có thể tạo nhiều inactive results, tùy negative TTL. Vì vậy active share của fresh responses không phải tỷ lệ ngẫu nhiên đại diện toàn bộ RS traffic.

### 8.3. Tách positive và negative cache hits

~~~text
oauth2_rs_cache_lookups_total{outcome="hit_positive"}
oauth2_rs_cache_lookups_total{outcome="hit_negative"}
~~~

Không gộp negative hits thành “token active” hoặc business success. Negative cache hit là cached decision rằng AS trước đó trả active:false trong ngữ cảnh caller tương ứng.

### 8.4. Phân biệt miss, expired, bypass và backend error

- `miss`: không có entry.
- `expired`: có entry nhưng đã hết TTL/exp; không dùng.
- `bypass`: route policy yêu cầu fresh introspection.
- `hit_positive`: metadata active đã được xác minh và còn hạn.
- `hit_negative`: inactive outcome đã được AS xác nhận và còn TTL.
- `backend_error`: Redis/cache infrastructure unavailable, **không** phải token status.

Nên có một outcome cuối cùng cho mỗi lookup; đừng tăng đồng thời `miss` và `expired` cho cùng lookup nếu metric hứa một final state.

### 8.5. Revocation làm metric phản ứng chậm

AS revoke tại T0, RS positive cache còn TTL tới T0+30s. Counter `result=inactive` chỉ tăng khi RS **introspect lại**, không cho biết token đã được mọi RS từ chối ngay khi AS commit. Cần một phép đo revocation propagation độc lập và test với clocks/AS event/audit đáng tin.

### 8.6. Đừng ước lượng token inventory bằng counters

Công thức sai:

~~~text
active_introspection_responses - inactive_introspection_responses
~~~

Một token có thể được introspect nhiều lần; inactive responses có thể là tokens chưa từng được thấy trước đó. Nếu cần số token đang active, AS phải có state model/count materialization hoặc estimate có assumptions; không suy từ request-based counters.

### 8.7. Thay TTL cần annotation trên dashboard

Sau khi TTL tăng từ 5s lên 30s:

- Active responses/second từ AS thường giảm.
- Cache hit_positive tăng.
- API auth latency có thể giảm.
- Revocation detection lag có thể tăng.
- Active token inventory tại AS không nhất thiết đổi.

Dashboard nên hiển thị config TTL/policy version/rollout markers.

## 9. Chẩn đoán khi metric active thay đổi

### 9.1. Active results tăng nhưng HTTP traffic không tăng

Những khả năng phổ biến:

- Cache TTL giảm, entry evictions tăng hoặc RS pods restart.
- HMAC key/cache namespace/policy version thay đổi khiến cache lạnh.
- Redis L2 unavailable và RS phải hỏi AS trực tiếp.
- Cache decorator chưa thực sự được Spring Security filter chain sử dụng.
- HTTP retries bị ghi thành nhiều “logical operation results”.
- Client xin token mới quá thường xuyên, giảm token reuse.

Đối chiếu AS attempts, cache misses, deployments và Client token acquisition metrics trước khi kết luận AS phát nhiều token hơn.

### 9.2. Inactive results tăng trong khi AS errors không tăng

Có thể do expired/revoked tokens được gửi lại, Client refresh race, token guessing, AS caller policy che token bằng active:false hoặc negative TTL giảm. **Không** suy một spike là tấn công; cần thêm Client version, route, AS caller config và rate-limit context.

### 9.3. Authentication accepted giảm nhưng active share không đổi

Có thể do wrong audience, insufficient scope, tenant membership bị thu hồi, DPoP/mTLS proof validation lỗi, gateway strip Authorization, hoặc AS technical errors nằm ngoài classified responses. Phân tích **RS authentication reason** và **domain authorization**, không chỉ xem AS active share.

### 9.4. Một region lỗi nhưng global metrics bình thường

Global aggregation có thể che issuer/AS caller secret drift ở một region. Dùng các labels hữu hạn như `resource_server`, `as_cluster`, `deployment_region`; với tenant quá đông, dùng restricted audit logs theo tenant thay vì high-cardinality public labels.

### 9.5. Active share cao không bảo đảm hệ thống an toàn

Một API có thể ghi AS active:true cho hầu hết tokens nhưng dùng `permitAll` hoặc bỏ tenant/object checks. Metric không chứng minh enforcement; cần regression tests wrong audience/scope/object, cache expiry và AS outage.

## 10. Instrument tại đúng boundary và đếm đúng một lần

### 10.1. Hành trình một request

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as RS Bearer Filter
    participant K as RS Cache
    participant H as RFC 7662 HTTP Adapter
    participant AS as Authorization Server
    participant P as Route and Domain Policy

    C->>F: Bearer opaque Token O
    F->>K: Lookup trusted cache key
    K-->>F: MISS (cache_lookup=miss)
    F->>H: Introspect O
    H->>AS: HTTP POST introspection
    AS-->>H: 200 active=true
    H->>H: Validate Boolean; result=active
    H-->>F: Trusted token metadata
    F->>P: Principal and authorities
    P-->>C: Allow or deny per business policy
~~~

AS results counter được ghi tại **trusted RFC 7662 response parsing** sau HTTP validation, trước audience/scope/domain authorization.

### 10.2. Counter theo HTTP attempt khác counter theo operation

- `introspection_attempts_total`: tăng mỗi HTTP attempt gửi đi, bao gồm retries.
- `introspection_results_total`: tăng sau **final successfully classified operation** theo convention của bài.
- `introspection_errors_total`: tăng khi final operation lỗi technical/caller/schema.
- `introspection_duration_seconds`: đo operation hoặc attempt, **phải ghi rõ**.
- `authentication_total`: tăng sau RS auth decision, không ở AS parsing.
- `authorization_total`: tăng sau route/domain policy decision.

Nếu initial attempt timeout rồi retry thành công, attempts tăng **2**, final active result tăng **1**. Nếu tổ chức chọn đếm mọi HTTP 200 response, metric name/description và denominator phải khác.

### 10.3. AS active:false hợp lệ

~~~json
{"active": false}
~~~

Ghi `result=inactive`, không ghi `dependency_error`, không suy chắc chắn `revoked`. RS thường trả 401 invalid_token khi credential không hợp lệ theo policy.

### 10.4. AS HTTP 401 caller

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Ghi `error_class=caller_auth`, **không** ghi `result=inactive`. Đó là lỗi credential giữa RS và AS, không chứng minh Client access token đã revoked.

### 10.5. Cache hit active

~~~text
cache_lookup hit_positive      +1
AS HTTP attempts              +0
AS introspection active result +0
RS authentication accepted    +1 (nếu auth policy hợp lệ)
RS business authorization     +1 hoặc +0
~~~

Không đo cache hit như “AS xác nhận token active mới”. Nó chỉ dùng evidence cũ chưa quá TTL/exp và theo trusted namespace.

### 10.6. Missing Bearer header

~~~text
RS HTTP request                  +1
missing_bearer                   +1
cache token lookup               +0
AS HTTP introspection attempts   +0
AS active/inactive results       +0
RS authentication accepted       +0
~~~

Protected Bearer-only API thông thường trả 401 với `WWW-Authenticate: Bearer`. Không dùng last cached principal và không gọi AS với token rỗng.

### 10.7. Active nhưng sai audience

~~~text
AS result active                 +1
RS authentication wrong_audience +1
RS authentication accepted       +0
RS business allowed              +0
~~~

AS và RS quan sát hai sự thật khác nhau cùng lúc: **token active tại AS** nhưng **không hợp lệ cho resource hiện tại**.

### 10.8. Quy tắc “exactly one outcome”

Một logical operation phải có một outcome cuối: `active`, `inactive` hoặc `technical_error`. Đừng tăng `result=active` tại HTTP parser rồi lại tăng cùng metric khi cache lưu và controller trả 200. Các stages có counters **tên khác** và được thiết kế để nối nhân quả qua tracing thay vì cộng thủ công.

## 11. Spring Security + Micrometer: quan sát mà không làm sai ngữ nghĩa

### 11.1. Ranh giới của OpaqueTokenIntrospector

Trong Spring Security Servlet Resource Server, `BearerTokenAuthenticationFilter` nhận Bearer token; `OpaqueTokenAuthenticationProvider` sử dụng `OpaqueTokenIntrospector`. Interface có phương thức:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

Hợp đồng này trả principal khi delegate **chấp nhận**, hoặc ném exception. Nó **không** công bố trực tiếp JSON AS response, HTTP status hay Boolean `active`. Vì thế một decorator chỉ đo được **delegate accepted/rejected/errored**, chưa tự là exact metric `RFC 7662 active:true/false`.

### 11.2. Decorator đo delegate outcome

Ví dụ Micrometer/Spring Security Servlet:

~~~java
package example.orders.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class ObservedOpaqueTokenIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final MeterRegistry registry;

    public ObservedOpaqueTokenIntrospector(
            OpaqueTokenIntrospector delegate,
            MeterRegistry registry) {
        this.delegate = Objects.requireNonNull(delegate);
        this.registry = Objects.requireNonNull(registry);
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        Timer.Sample sample = Timer.start(registry);
        String outcome = "unexpected_error";

        try {
            OAuth2AuthenticatedPrincipal principal =
                    delegate.introspect(token);
            outcome = "accepted_by_delegate";
            return principal;
        } catch (BadOpaqueTokenException ex) {
            // Not every rejection proves the AS returned active=false.
            outcome = "rejected_by_delegate";
            throw ex;
        } catch (OAuth2IntrospectionException ex) {
            // HTTP caller/transport/schema details need lower-layer metrics.
            outcome = "introspection_exception";
            throw ex;
        } finally {
            Counter.builder("oauth2.rs.introspector.invocations")
                    .description("Delegate outcomes, not AS active state")
                    .tag("outcome", outcome)
                    .register(registry)
                    .increment();

            sample.stop(Timer.builder("oauth2.rs.introspector.duration")
                    .description("Total opaque introspector duration")
                    .tag("outcome", outcome)
                    .register(registry));
        }
    }
}
~~~

**Chú ý:** Đây là ví dụ hướng dẫn với Spring Security versions có các exception types nêu trên. Kiểm tra imports/exception hierarchy khi biên dịch thực tế. Mã không gắn token, subject, Client ID hay exception message vào tags; `outcome` có danh sách giá trị hữu hạn.

**Giới hạn:** Counter `accepted_by_delegate` chỉ có nghĩa delegate trả principal; có thể AS active:true, hoặc cache hit trả metadata, tùy thứ tự wrappers. `rejected_by_delegate` không được đặt tên chính thức là `active_false` vì delegate có thể từ chối do audience/token type/policy.

### 11.3. Thứ tự wrapper làm thay đổi số đo

Sơ đồ A:

~~~text
Bearer Filter
  -> CachingIntrospector
       -> ObservedIntrospector
            -> AS HTTP Introspector
~~~

Cache hit **không** gọi observed delegate, nên counter phản ánh những **cache misses/delegate operations**.

Sơ đồ B:

~~~text
Bearer Filter
  -> ObservedIntrospector
       -> CachingIntrospector
            -> AS HTTP Introspector
~~~

Cache hit cũng tăng `accepted_by_delegate`. Counter phản ánh **interface invocations**. Không có sơ đồ nào tự “sai”; **tên/description và dashboard denominator** phải phù hợp vị trí instrumentation.

### 11.4. Muốn exact active metric phải instrument ở RFC 7662 adapter

Tầng cần nhìn **trusted HTTP response** và parse JSON chặt:

~~~java
// Pseudocode; not a built-in Spring Security callback.
// JsonNode is a Jackson type, helper methods are app-specific.
void recordTrustedAsResponse(
        int httpStatus, JsonNode response, MeterRegistry metrics) {

    if (httpStatus != 200) {
        recordBoundedHttpError(metrics, httpStatus);
        return;
    }

    JsonNode activeNode = response.get("active");
    if (activeNode == null || !activeNode.isBoolean()) {
        recordError(metrics, "malformed_response");
        return;
    }

    String result = activeNode.booleanValue() ? "active" : "inactive";
    metrics.counter(
        "oauth2.rs.introspection.results",
        "resource_server", "orders-api",
        "result", result
    ).increment();
}
~~~

**Không gọi helper này cho response từ host không tin cậy**. HTTP status 200/Boolean phải được xác minh **sau TLS/trusted issuer/URI/caller policy**. Phải quyết định metric đếm từng HTTP response hay final logical operation khi có retry.

### 11.5. Một anti-pattern: exception nào cũng thành inactive

~~~java
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    registry.counter("oauth2.rs.introspection.results",
            "result", "inactive").increment(); // WRONG
    throw ex;
}
~~~

AS HTTP 401 caller, timeout, 429/5xx hoặc schema error sẽ bị gộp thành token inactive. Dashboard sẽ che mất outage và Client có thể refresh token vô ích. **Đo ở tầng có đủ evidence**, không từ base exception mơ hồ.

### 11.6. Kết nối bean với filter chain

Nếu ứng dụng tự đăng ký `OpaqueTokenIntrospector` bean, phải kiểm tra đúng bean được Resource Server sử dụng. Nếu code tạo hai delegates khác nhau, metric có thể quan sát một bean không hề được filter gọi.

Test bằng HTTP `Authorization: Bearer test-token` qua Spring Security filter chain thật, assert delegate/AS stub call counts và metric increment. Helper `MockMvc opaqueToken()` có thể inject Authentication giả, **bỏ qua introspector và metrics**.

### 11.7. Micrometer naming khi xuất Prometheus

Trong Java, tên dạng `oauth2.rs.introspector.invocations` có thể được exporter chuẩn hóa thành underscore và hậu tố theo meter type (counter/histogram). Không giả định mọi Micrometer/Prometheus phiên bản xuất chính xác tên đã viết trong ví dụ PromQL. Xác minh scrape endpoint thực, test labels, suffix, exemplars và histogram buckets.

## 12. OpenTelemetry tracing: phân biệt context với credential

### 12.1. Một trace hữu ích không cần raw token

Span graph minh họa:

~~~mermaid
flowchart LR
    A["HTTP GET /api/orders/{id}"] --> B["Bearer token extraction"]
    B --> C["Cache lookup"]
    C --> D["AS HTTP introspection (on miss)"]
    D --> E["Token policy evaluation"]
    E --> F["Object authorization"]
    F --> G["Business handler"]
~~~

Không phải mọi tracing SDK đều tự tạo từng span như trên. Một số HTTP libraries auto-instrument client/server spans; custom cache/auth spans phải được tạo có kiểm soát.

### 12.2. Span attributes an toàn hơn

Một span/event có thể dùng:

~~~json
{
  "auth.scheme": "bearer",
  "auth.outcome_class": "accepted",
  "oauth.introspection.result_class": "active",
  "oauth.introspection.cache_outcome": "miss",
  "oauth.introspection.as_cluster": "auth-prod",
  "oauth.introspection.duration_ms": 43
}
~~~

Tên attributes trên là **custom conventions minh họa**, không khẳng định OpenTelemetry semantic conventions chuẩn có chúng. Không gắn `token`, `sub`, `email`, full `scope`, `Authorization`, token-hash fingerprint hoặc full introspection body.

### 12.3. Trace IDs không phải user/session IDs

`traceparent`/trace ID phục vụ correlation của một giao dịch, **không phải authentication proof**. Không nhận giá trị Client-controlled `traceparent` làm quyền user/tenant. Không đặt Bearer token trong W3C baggage; baggage có thể được tự động truyền qua nhiều services/externals.

### 12.4. Instrumentation chưa chắc tự thu headers — vẫn phải audit

Không khẳng định mọi OpenTelemetry SDK luôn ghi `Authorization`. Khả năng capture headers, bodies, exception attributes phụ thuộc **SDK/config/instrumentation/exporter**. Cần kiểm cấu hình HTTP header capture, request/response body capture, exception recording và collector processors. Bảo vệ tốt nhất là **không thêm token ở source**; collector redaction bổ sung, không thay source minimization.

### 12.5. Sampling làm logs/traces không đầy đủ

Nếu traces sample 1%, có thể chỉ thấy một phần nhỏ requests. **Metrics counters vẫn có thể ghi toàn bộ observations** tại source, còn trace exemplars là mẫu điều tra. Không lấy số spans observed làm denominator cho active response rate nếu sampling không được điều chỉnh.

### 12.6. Một event AS result không nên nói quá kết quả

Một span của AS HTTP call có `result_class=active` không chứng minh:

- Route có đủ scope.
- Token đúng audience cho RS hiện tại.
- User thuộc đúng tenant/object.
- DPoP/mTLS proof hợp lệ.
- Controller đã trả 200.
- AS token không bị revoke ngay sau response.

Nên có event/metric **RS authentication** và **authorization** riêng để nhìn toàn bộ quyết định.

## 13. An toàn của metric pipeline và lưu giữ dữ liệu

### 13.1. Các lớp cần kiểm soát

~~~text
RS/AS instrumentation
    -> SDK buffer / metric exporter
    -> collector / agent
    -> queue / relay / gateway
    -> TSDB / APM
    -> dashboard, alert webhooks, exports
    -> snapshots/backups and retention
~~~

Metric label sai có thể xuất hiện ở **nhiều bản sao**. Xóa giá trị trên dashboard không đồng nghĩa đã xóa ở collector, backups hoặc alert history.

### 13.2. Kiểm soát dữ liệu

- **Allowlist-first labels**: chỉ enums/configured identifiers, không arbitrary token/subject values.
- **Tránh raw headers/body**: OAuth introspection form có token, Authorization có credentials.
- **Aggregation**: định nghĩa mức độ chi tiết phù hợp SLO, không phơi tenant của từng request.
- **RBAC/SSO/MFA** cho TSDB/APM/exports, giới hạn dashboard theo nhóm.
- **Retention** theo sensitivity; secrets lộ phải được xử lý như security incident.
- **Encrypted transport/storage** nơi yêu cầu và audit quyền truy cập telemetry.
- **Export controls**: alert email/ChatOps không đưa token, subject hoặc PII vào template.
- **Scrape authentication/network policy**: endpoint metrics không nên công bố public Internet.
- **Sensitive labels from custom code** cần review trước rollout, nhất là `client_id`/`tenant_id`.

### 13.3. Metric/cardinality exhaustion là rủi ro an toàn

Nếu label động theo opaque token, attacker gửi hàng nghìn random tokens sẽ tạo hàng nghìn new series. Hậu quả gồm TSDB memory/CPU tăng, scrape fail, alerts missing và mất observability đúng lúc attack. Test high-cardinality invalid token flood, đặt series budget và label guard.

### 13.4. Không dùng metrics để truy tìm token cụ thể

Để điều tra một token bị lộ, cần event/audit có quyền, token fingerprint được quản trị riêng nếu thiết kế cho phép, và AS revoke records; **không** mở kho metrics công khai chứa token hashes. Token fingerprints cũng có thể đóng vai định danh ổn định, nên cần threat model/privacy controls.

## 14. Dashboard cho Metric token active

Một dashboard tốt phải giải thích **khối lượng mẫu, nguồn dữ liệu và ranh giới** của số đo, không chỉ tô xanh dòng “99% token active”.

### 14.1. Những panels nên đặt cạnh nhau

| Panel | Metric/nguồn | Câu hỏi |
|---|---|---|
| Classified AS results/sec | Active/inactive counters. | AS xác minh bao nhiêu lượt token? |
| Active share | A/(A+I), min sample count. | Trong các AS results hợp lệ, bao nhiêu trả active? |
| AS dependency errors/sec | Caller auth, HTTP 429/5xx, timeouts, malformed. | RS có còn xác minh được token không? |
| AS attempt rate/retries | Outbound HTTP initial/retry attempts. | Retry có nhân tải không? |
| Introspection p95/p99 | Duration histogram. | AS dependency latency có tăng không? |
| Cache hit/miss/expired | Cache lookup counters. | AS load tăng do cache hay traffic? |
| Cache entry age | Histogram theo age buckets. | Metadata được dùng có gần TTL không? |
| RS auth decisions | Accepted, missing, invalid, wrong audience. | RS nhận/từ chối credential vì sao? |
| Route/domain denials | Scope, tenant, object, sender proof. | Token active vẫn bị chặn ở đâu? |
| Revocation propagation | Commit→last relevant RS reject. | Revoke có đáp ứng security SLO? |
| Circuit breaker/queue | State, bulkhead rejects, in-flight. | AS outage có gây quá tải lan rộng? |
| Telemetry health | Scrape health, dropped samples, cardinality. | Dữ liệu dashboard có tin cậy không? |

### 14.2. Phân nhóm dashboard theo ba stages

1. **Demand:** Protected API requests, Bearer-present requests, AS HTTP attempts.
2. **Verification:** Cache lookups, exact AS active/inactive results, technical errors và latency.
3. **Decision:** RS authentication accepted/rejected và route/domain allow/deny.

Khi metric AS active thay đổi, hai nhóm còn lại giúp phân biệt thay đổi **traffic thực tế** với thay đổi **cache/retry policy**.

### 14.3. Thêm deployment annotations

- AS maintenance/failover, RS caller secret rotation.
- Cache TTL/size/negative TTL/HMAC key version changes.
- Spring Security filter/introspector/gateway deployments.
- Issuer/audience/scope/tenant policy changes.
- Client SDK/token acquisition release.
- Retry/circuit breaker/bulkhead changes.

Một đường active responses giảm đúng lúc TTL tăng **không chứng minh** số tokens active giảm.

### 14.4. Bối cảnh samples

~~~text
Active response share: 75%
Classified AS responses in last 5 minutes: 4
  active=3, inactive=1
Confidence: insufficient samples for paging alert
~~~

Tỷ lệ 75% dựa trên 4 observations khác xa 75% dựa trên 40.000 observations. Đừng page theo phần trăm khi sample count quá nhỏ.

### 14.5. Không chỉ xem global dashboard

Nên có bộ lọc theo resource_server và configured AS cluster/region. Với hàng nghìn tenants, dùng restricted audit search, tier aggregation hoặc tenant-specific dashboards có quyền/series budget đã duyệt thay vì đưa raw tenant IDs vào mọi metrics.

## 15. Alerts: không đánh đồng inactive với outage

### 15.1. Nguyên tắc cảnh báo

- Cảnh báo **technical verification failures** riêng với token `active:false` hợp lệ.
- Dùng min sample volume, `for` duration/multi-window để giảm noise.
- Threshold phải dựa trên SLO/baseline; con số dưới đây chỉ minh họa.
- Có runbook, owner, severity và affected RS/AS cluster.
- Không chèn tokens, caller secrets, subject, email hoặc raw AS responses vào alert body.
- Quan sát health của exporter/collector để tránh kết luận “zero errors” vì mất telemetry.

### 15.2. Alert A — technical failure ratio tăng

Giả sử results và errors cùng đếm **logical operations**:

~~~promql
(
  sum by (resource_server, as_cluster) (
    rate(oauth2_rs_introspection_errors_total[10m])
  )
  /
  clamp_min(
    sum by (resource_server, as_cluster) (
      rate(oauth2_rs_introspection_results_total[10m])
      + rate(oauth2_rs_introspection_errors_total[10m])
    ), 0.000001
  )
) > 0.05
~~~

Cần thêm điều kiện min samples và `for`/multi-window. 5%/10 phút **không phải** production default. Nếu error class là caller authentication failure, có thể cần alert ngay vì phần lớn request có token nhưng cache miss sẽ không xác minh được.

### 15.3. Alert B — RS caller credential lỗi

~~~promql
sum by (resource_server, as_cluster) (
  increase(oauth2_rs_introspection_errors_total{
    error_class="caller_auth"
  }[5m])
) > 0
~~~

Triển khai cần tách production/staging, tránh alert bởi canary có chủ đích, và liên kết runbook secret rotation/registration. **Không** diễn giải AS HTTP 401 caller thành token user invalid.

### 15.4. Alert C — inactive response surge

Không áp quy tắc `inactive share > 30% => AS down`. Inactive tăng có thể do expired tokens, Client refresh bug, probing hoặc negative TTL giảm. Nên dùng anomaly/baseline + min volume, correlation với Client release/AS health, và tên alert **“inactive-result surge”** chứ không “token revocation attack” nếu chưa đủ bằng chứng.

### 15.5. Alert D — AS calls tăng khác thường

Theo dõi `as_attempts / bearer_present_requests` cùng cache hit/miss/expired và retry volume. Ratio có thể biến động hợp lý vì token cardinality, privileged routes bypass cache hoặc traffic mix. Có deployment annotation trước khi xác định mất cache là sự cố.

### 15.6. Alert E — revocation freshness violation

Cần security escalation khi synthetic revocation canary cho thấy:

- Token revoked vẫn được relevant RS accept quá approved SLO.
- Revoke event backlog/missing events vượt giới hạn.
- L1/L2 TTL promotion kéo dài entry quá exp/TTL.
- AS replica stale sau failover tiếp tục trả active.
- Tenant offboarded nhưng cached active vẫn cấp quyền.

Không gắn token ID/fingerprint vào public histogram label. Lưu evidence theo correlation ID và ACL trong security audit channel.

### 15.7. Alert F — exporter hoặc collector mất tín hiệu

Kiểm tra `up`/scrape status, exporter queue lag/drop metrics, delayed ingestion và TSDB cardinality. Nếu pipeline dừng, chart có thể “không có lỗi” nhưng thực tế không có dữ liệu mới. Monitoring pipeline phải có health alerts độc lập.

### 15.8. Alert G — fail-closed invariant bị phá

Các canary với test tokens không có quyền production data:

~~~text
no_bearer -> deny protected endpoint
inactive_token -> deny
wrong_audience -> deny
missing_scope -> deny sensitive action
AS_unverifiable + no fresh cache -> fail closed
~~~

Bất kỳ response nào trả protected data/side effects trái policy là **security regression**, không phụ thuộc AS active share đang là 99% hay thấp hơn.

## 16. SLI/SLO: “metric active” hỗ trợ mục tiêu nào?

### 16.1. Reliability SLO khác security invariant

| Mục tiêu | Số đo thích hợp | Lưu ý |
|---|---|---|
| **Introspection availability** | Tỷ lệ operations trả classified active/inactive trong deadline. | Inactive là một **successful verification**, dù RS deny. |
| **Introspection latency** | HTTP/operation p95/p99. | Có gồm retry, queue, pool wait không? |
| **Cache performance** | Hit ratio, miss rate, bounded entry age. | Hit không được vượt exp/tenant/policy freshness. |
| **Revocation freshness** | Revoke commit→last relevant RS reject. | Đo cross-pod/region worst case. |
| **Authorization correctness** | Không accept wrong issuer/aud/scope/tenant/exp/sender/object. | **Security invariant**, không thay bằng tỷ lệ active. |
| **Telemetry health** | Scrape success, queue lag, series budget. | No data không đồng nghĩa zero errors. |

### 16.2. Introspection verification availability

Nếu final logical operation chỉ có active, inactive hoặc technical error:

~~~text
SLI_valid_verification =
  (active_operations + inactive_operations)
  /
  (active_operations + inactive_operations + technical_error_operations)
~~~

Chỉ đếm **AS-dependent operations**, không cộng cache hits. Token inactive là kết quả AS đã xác minh thành công, còn Resource Server phải từ chối quyền theo Bearer policy.

### 16.3. API availability cần định nghĩa riêng

“User hợp lệ được xử lý trong SLO” cần biết request có valid token/audience/scope/object permissions tại thời điểm xử lý. Không thể suy từ active share, đặc biệt khi cache và Client behavior thay đổi.

Không ghép:

- Missing Bearer vào AS dependency failures.
- Active:false vào AS unavailable.
- Business 403/404 vào failed token introspection.
- AS attempts vào denominator logical operations.
- Cache positive hit thành fresh AS result.

### 16.4. Revocation detection SLO

~~~text
T0: AS commits access token revocation.
T1: AS replicas, revoke event bus updated.
T2: Relevant RS cached entries invalidated or expired.
T3: Last relevant RS rejects the test token.

revoke_detection_latency = T3 - T0
~~~

Một SLO minh họa có thể là 20 giây, nhưng giá trị thực tùy data classification, TTL, token lifetime, sender constraints và AS consistency. Không tuyên bố revoke tức thời khi còn positive cache có thể dùng.

### 16.5. Synthetic tests phải bảo vệ quyền người dùng

Đo latency bằng **test tokens không có quyền truy cập dữ liệu production nhạy cảm**, endpoint/canary dành riêng đã phê duyệt, rồi ghép AS revoke event và RS reject observation bằng protected correlation ID. Không dùng token thật của user hay làm logout production users ngoài quy trình đã duyệt.

## 17. Nếu cần biết số token thực sự active: AS-side inventory gauge

### 17.1. Nguồn dữ liệu đúng

AS có thể có token store với fields minh họa:

~~~text
token_id | type | issuer | status | expires_at | revoked_at
~~~

Token inventory cần áp dụng **logic token active theo AS policy**: còn token record, chưa expired/revoked/disabled, grant/session/Client state có hiệu lực và các điều kiện liên quan. Đó không phải một công thức SQL áp dụng chung cho mọi AS.

### 17.2. Một SQL minh họa chưa phải RFC 7662 policy

~~~sql
SELECT COUNT(*)
FROM access_tokens
WHERE revoked_at IS NULL
  AND expires_at > CURRENT_TIMESTAMP;
~~~

Query chỉ đúng trong một data model đơn giản và còn thiếu grant/client/session/tenant rules có thể ảnh hưởng `active`. Quét token store lớn theo mỗi scrape có thể gây DB tải lớn, lock và rò metadata. **Không** thiết kế Prometheus scrape chạy full scan bảng token production.

### 17.3. Các cách dựng gauge an toàn

- Materialized aggregate counts theo issuer/token type, cập nhật từ issuance/revocation/expiration transitions.
- Incremental counters có reconciliation jobs định kỳ.
- Snapshot/analytics với thời điểm cập nhật và freshness lag rõ.
- Aggregation có ACL, privacy review, không expose identifiers chi tiết.

Chỉ lấy issuance minus revocations là **thiếu expired tokens**, vì token hết hạn theo đồng hồ mà chưa chắc có DB deletion event. Cần scheduled expiry reconciliation hoặc state model riêng.

### 17.4. Multi-issuer và eventual consistency

Token inventory ở hai replicas **không** tự được cộng lại vì chúng có thể chứa bản sao cùng token. Nếu AS phân vùng theo issuer/realm, định nghĩa dedup/count owner và lag; dashboard hiển thị snapshot timestamp. Gauge eventually consistent có thể khác số active ở AS realtime, phải ghi rõ semantics.

### 17.5. So sánh inventory gauge và AS result counter

| AS inventory gauge | Introspection result counter active |
|---|---|
| Token records duy nhất theo AS lifecycle policy. | Các events response; một token có thể xuất hiện nhiều lần. |
| Đổi khi issue/revoke/expire dù không có traffic. | Đổi khi có introspection operation. |
| Có thể tăng hoặc giảm. | Chỉ tăng, thường phân tích bằng rate/increase. |
| Phụ thuộc token state replication/reconciliation. | Phụ thuộc API traffic, cache TTL, caller policy. |
| Trả lời “hiện có bao nhiêu token active?” khi gauge chính xác. | Trả lời “AS đã xác nhận active bao nhiêu lượt?”. |

**Không dùng hai số này thay nhau** trong báo cáo quản trị hoặc security dashboard.

## 18. Case study A: active responses giảm sau khi tăng cache TTL

### 18.1. Bối cảnh

Team orders-api dùng opaque token introspection và positive cache:

~~~text
Trước deploy:
Protected requests: 12,000 / phút
Positive TTL: 5 giây
AS results: active=2400/phút, inactive=120/phút

Sau deploy:
Protected requests: 12,100 / phút
Positive TTL: 60 giây
AS results: active=330/phút, inactive=110/phút
~~~

Dashboard báo “active tokens giảm 86%”. Đây là **cách gọi sai**: bộ đếm là **lượt AS responses**, không phải inventory tokens.

### 18.2. Diễn giải đúng

- API requests gần như không đổi.
- Cache positive hits tăng khi TTL tăng.
- Số requests cần AS revalidation giảm.
- Token inventory của AS **chưa được đo**, không có chứng cứ số token sống giảm.
- Active response share trước: 2400/(2400+120) ≈ 95,2%; sau: 330/(330+110) = 75%.
- Tỷ lệ active trên fresh introspection có **selection bias** do positive cache giữ token active lâu hơn.

### 18.3. Rủi ro thực sự cần kiểm

- Revocation detection lag có thể dài hơn.
- Cache entry active có thể được reuse gần exp.
- AS outage được phát hiện ít hơn vì cache hit cao.
- Tenant/member policy invalidation có thể thiếu.
- Cần load test AS khi cache lạnh/RS rolling deploy.

### 18.4. Panel kết hợp hữu ích

~~~text
protected API requests
cache hit_positive/miss/expired
AS attempts and result=active/inactive
AS errors and duration
revocation SLO and cache-entry age
RS authentication and domain authorization outcomes
~~~

Gắn deployment annotation TTL change. Đừng phát cảnh báo “active token population giảm” chỉ dựa trên response counter.

### 18.5. Acceptance tests

1. AS stub trả active:true cho Token O.
2. Gửi nhiều requests cùng token dưới hai TTL configs.
3. Assert AS calls giảm khi TTL dài, HTTP requests không giảm tương ứng.
4. Assert cache hit metrics tăng chính xác.
5. Revoke token và đo last accepted RS request.
6. Assert TTL không vượt exp hoặc approved revoke SLO.
7. Đảm bảo không có token fingerprint/subject trong Prometheus labels.

**Bài học:** Đo metric active tại AS/RS đúng stage; không so responses giữa deployments có cache TTL khác nhau mà không điều chỉnh cách diễn giải.

## 19. Case study B: RS caller secret sai, inactive metric tăng giả

### 19.1. Bối cảnh

Sau rotation, một số orders-api pods vẫn dùng introspection caller secret cũ; AS trả:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"invalid_client"}
~~~

Một HTTP wrapper sai:

~~~text
catch any HTTPException:
    metrics.inactive += 1
    return invalid_token
~~~

### 19.2. Hệ quả

- `inactive` tăng dù AS **không trả Boolean active:false**.
- Client nhận `invalid_token` và có thể refresh/login lặp lại.
- AS token endpoint chịu tải dư.
- Negative cache có thể lưu false denial lâu sau khi secret sửa.
- Technical metric không báo lỗi caller vì mọi exception bị gộp inactive.

### 19.3. Phân loại đúng

~~~text
HTTP 200 active:true   -> result=active
HTTP 200 active:false  -> result=inactive
HTTP 401/403 caller    -> error_class=caller_auth
HTTP 429               -> error_class=rate_limited
HTTP 5xx               -> error_class=server_error
timeout/TLS/DNS        -> error_class=transport
HTTP 200 malformed     -> error_class=malformed
~~~

RS vẫn **fail closed** nếu không có fresh trusted cache evidence, nhưng không bịa token state. API có thể trả 503 dependency unavailable theo custom error contract; không tự suy Spring sẽ trả chính xác 503.

### 19.4. Test nghiệm thu

- Stub HTTP 401 caller: chỉ error_class=caller_auth tăng; inactive result không tăng.
- Không tạo authenticated principal hoặc negative cache từ lỗi kỹ thuật.
- Sau secret rotation sửa, request có thể introspect lại.
- Client retry budget ngăn refresh storm.
- Metrics/logs không chứa Basic Authorization hoặc secret version value nếu nhạy cảm.
- Dashboard có annotation rotation và affected RS/AS cluster.

**Bài học:** “Fail closed” là không cấp quyền khi thiếu evidence, **không** có nghĩa mọi lỗi AS đều là invalid token.

## 20. Case study C: AS đã revoke nhưng một Resource Server vẫn ghi cache active

### 20.1. Timeline

Token O có positive cache TTL 30 giây; RS A/B cùng phục vụ API:

~~~text
T0:      Both RS introspect O -> active:true.
T0+5s:   AS commits revoke O.
T0+10s:  RS A returns hit_positive, continues under old evidence.
T0+12s:  RS B receives invalidation, rejects O.
T0+30s:  RS A cache expires, AS returns active:false, A denies O.
~~~

Đây là synthetic fixture; không gắn token ID/fingerprint vào public metrics.

### 20.2. Các chỉ số không đồng bộ với nhau

- AS result=active có thể không tăng tại T0+10s vì RS A cache hit.
- AS result=inactive chỉ tăng khi RS introspect lại.
- RS A cache hit_positive tăng dù AS đã revoke.
- RS B đã deny nhờ invalidation.
- AS token inventory gauge có thể giảm ngay khi revoke commit.
- Revocation SLO phải đo **last relevant RS reject**, không chỉ RS B.

### 20.3. Ba kết luận sai

1. “AS inactive counter chưa tăng nên revoke chưa có hiệu lực” — sai: RS chưa gọi AS.
2. “AS inventory gauge giảm nên mọi RS đã deny” — sai: cache có thể còn fresh theo TTL.
3. “RS authenticated tăng nghĩa token hiện còn active tại AS” — sai: cached evidence có thể cũ.

### 20.4. Metrics đúng cho điều tra

~~~text
AS revocation commit events
AS replica token-state replication lag
RS positive-cache entry age and expiration bounds
Cache invalidation event backlog/consumer health
RS authentication and policy denials
Synthetic revoke commit -> last RS reject latency
~~~

### 20.5. Test response race sau invalidation

~~~text
T0:    Request A begins introspection, AS response held.
T0+1s: Revoke event reaches RS and increments cache generation.
T0+2s: Old AS response active:true arrives.
Expected:
    Never repopulate stale positive cache from old generation.
    Deny/revalidate according to approved revocation policy.
~~~

Counter invalidation tăng không chứng minh cache entry không bị tái tạo. Cần test CAS/generation fencing và multi-pod propagation.

**Bài học:** Để hiểu `active` phải biết **thời điểm xác minh, tuổi cache và revocation lag**, không chỉ nhìn Boolean.

## 21. Kiểm thử instrumentation: từ unit tới end-to-end

### 21.1. Các lớp test chứng minh những thứ khác nhau

| Tầng test | Chứng minh | Không tự chứng minh |
|---|---|---|
| Metric unit | Counter/timer/tags đúng enum, không token leak. | RFC 7662 HTTP và Spring filter chain. |
| AS stub + RFC adapter | Exact HTTP 200 active/false, caller 401, 5xx, timeout/schema. | Route/object authorization. |
| Cache integration | Hit/miss, TTL/exp, no double-counting, namespace. | Event propagation toàn region. |
| Spring Security filter | Bearer header, introspector bean thực được dùng, auth decision. | Gateway/collector/TSDB pipeline. |
| Domain authorization | Scope/audience/tenant/object policy trên cache hit. | AS HTTP parsing nếu dùng mock principal. |
| Staging end-to-end | Gateway→RS→AS→collector→Prometheus/dashboard. | Không thay threat model và audit. |
| Chaos/revoke | AS timeout, cache stale, event lag, missing telemetry. | Không thay deterministic boundary tests. |

### 21.2. AS stub phải có outcomes độc lập

~~~text
Token A -> HTTP 200 {"active":true}
Token X -> HTTP 200 {"active":false}
Token Y -> HTTP 200 {"active":"true"}
Token Z -> HTTP 401 {"error":"invalid_client"}
Token Q -> HTTP 503
Token R -> read timeout
~~~

Assertions:

- A: **1 active result**, **0 technical errors**.
- X: **1 inactive result**, **0 technical errors**.
- Y: **1 malformed error**, **0 active/inactive results**.
- Z: **1 caller_auth error**, **0 inactive results**.
- Q: **1 server_error**, **0 inactive results**.
- R: **1 timeout error**, **0 inactive results**.
- All emitted labels belong to fixed enum/caller config catalog; no token values.

### 21.3. JUnit với SimpleMeterRegistry: đo delegate outcome

Test cho decorator ở mục 11:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

class ObservedIntrospectorTest {

    @Test
    void recordsAcceptedDelegateOnce() {
        var meters = new SimpleMeterRegistry();
        var delegate = mock(OpaqueTokenIntrospector.class);
        var principal = mock(OAuth2AuthenticatedPrincipal.class);

        when(delegate.introspect("fake-token-a"))
                .thenReturn(principal);

        var observed =
                new ObservedOpaqueTokenIntrospector(delegate, meters);

        observed.introspect("fake-token-a");

        double count = meters
                .get("oauth2.rs.introspector.invocations")
                .tag("outcome", "accepted_by_delegate")
                .counter()
                .count();

        assertEquals(1.0, count);
        meters.close();
    }
}
~~~

Test này **chỉ chứng minh decorator interface acceptance**, không chứng minh HTTP AS response Boolean `active:true` hoặc cache hit/miss. Dùng HTTP stub và cache integration tests riêng.

### 21.4. Test rejected và exception outcome

Nếu delegate ném `BadOpaqueTokenException`, assert `outcome=rejected_by_delegate` tăng đúng một lần; nếu ném `OAuth2IntrospectionException` technical, assert `outcome=introspection_exception` tăng. **Không gán** chính xác `result=inactive` cho mọi delegate exception, vì AS HTTP outcome không được interface công bố.

### 21.5. Cache hit không làm tăng AS result counter

Fixture:

~~~text
T0: token O, cache miss, AS active:true.
T0+1s: token O, cache hit_positive.
T0+2s: token O, cache hit_positive.
T0+TTL: cache expired, AS active:false.
~~~

Expected:

- RS cache lookups tổng 4 theo định nghĩa.
- AS final classified results tổng **2**: active=1, inactive=1.
- RS authentication decisions được đánh giá cho từng request.
- No cached principal reuse khi request thiếu Bearer.
- Nếu scope/object policy đổi giữa các hits, action mới phải deny dù metadata active.

### 21.6. Test toán học từ synthetic counters

Nếu A=80, I=20 và technical errors=10:

~~~text
active_response_share = 80 / (80+20) = 80%
valid_verification_rate = (80+20)/(80+20+10) ≈ 90.91%
~~~

Đừng cho 10 errors vào mẫu số của active share. Với một container restart và counter reset, test PromQL `rate/increase` thay vì số raw counters.

### 21.7. Test khi không có samples

Chạy hệ không có token-present requests trong 5 phút. Dashboard không được phát cảnh báo “active share 0%” chỉ vì denominator bằng 0; báo **no observations/insufficient samples** và giám sát metrics exporter health riêng. Khi exporter down nhưng HTTP requests vẫn tăng ở gateway, alert telemetry pipeline, không đánh đồng AS active tokens đều inactive.

### 21.8. Test privacy và cardinality

Gửi 10.000 **fake** opaque token strings khác nhau vào AS stub:

- Không tạo 10.000 metric series theo token/hash/sub/user.
- Labels chỉ từ enum/config allowlist.
- Redis/key fingerprints không xuất trong metrics/logs.
- Collector không có raw Authorization hay introspection form body.
- Trace attributes không có full AS response JSON hoặc exception message chứa token.
- Metric label cardinality trong series budget.
- HTTP client debug logging không bật raw token capture trên production profile.

### 21.9. Test Spring Security filter integration

Gửi request thực:

~~~java
mvc.perform(get("/api/orders/123")
        .header("Authorization", "Bearer fake-token-active"))
   .andExpect(status().isOk());
~~~

Chỉ assert HTTP 200 nếu AS stub trả metadata hợp lệ **và** scope/audience/object fixtures cho phép. Sau đó gửi token wrong audience/insufficient scope để assert denial và outcome counters đúng.

Helper `MockMvc opaqueToken()` có thể inject Authentication giả, bỏ qua Bearer resolver/introspection/cache; dùng nó cho route authorization tests, **không** kết luận metrics AS/cache đã hoạt động.

### 21.10. Test cache TTL và revocation

Fake clock, AS state và revoke event:

1. Token active, cache miss → 1 active result.
2. Tăng clock nhưng chưa hết TTL, cache hit → 0 result tăng.
3. AS revoke, RS cache vẫn còn → đo revocation lag theo policy.
4. Event invalidate hoặc TTL hết → revalidation active:false.
5. Assert inactive counter tăng, RS deny.
6. AS timeout sau expiry → technical error, fail closed.
7. Inject revoke event giữa in-flight active response → không repopulate stale cache.

### 21.11. Test distributed cache và retry denominator

Nếu initial AS attempt timeout rồi retry thành công:

~~~text
HTTP attempts_total += 2
Final operation result active += 1
Technical operation error += 0
Retry attempts_total += 1
~~~

Nếu `duration_seconds` đo final operation, nó bao gồm retry/budget; nếu đo attempts, ghi tên khác. Test L1/L2 TTL promotion không reset entry freshness, và AS replica failover có revoke consistency.

### 21.12. Test bảo mật “active vẫn không có quyền”

Kịch bản:

~~~text
AS: active=true
Token: aud=payments-api, scope=orders:read
Request: GET orders-api /api/orders/123
Expected:
  AS result active += 1
  RS wrong_audience += 1
  Business allowed += 0
  No protected DB read
~~~

Test tương tự cho token expired, tenant mismatch, missing scope, sender proof invalid và object denial. Một dashboard cần **trông đúng** khi auth bị từ chối, không lấy active AS result làm HTTP success.

## 22. Ma trận kiểm thử metric token active

**Cách đọc:** Ký hiệu `result=active`/`inactive` chỉ được dùng cho **RFC 7662 responses hợp lệ**; “accepted” thuộc RS authentication; “allowed” thuộc route/domain authorization. Giá trị HTTP/metric names là contract của ví dụ và cần kiểm thử trên framework thực tế.

### 22.1. Kết quả introspection và nguồn dữ liệu

| ID | Tình huống | Kết quả đo đúng |
|---|---|---|
| **M01** | AS HTTP 200, Boolean active:true. | AS result active +1 đúng một operation. |
| **M02** | AS HTTP 200, Boolean active:false. | AS result inactive +1, không technical error. |
| **M03** | AS HTTP 200, `active:"true"` String. | Malformed +1, không active. |
| **M04** | AS HTTP 200 thiếu field active. | Malformed +1, không inactive. |
| **M05** | AS HTTP 200 active:null. | Malformed +1, không false. |
| **M06** | AS trả HTML/login page HTTP 200. | Schema error, không classified active. |
| **M07** | AS HTTP 401 do RS caller secret sai. | Caller_auth error +1, inactive +0. |
| **M08** | AS HTTP 403 do caller không được quyền. | Caller_forbidden +1, không inactive. |
| **M09** | AS HTTP 429. | Rate_limited +1, bounded retry policy. |
| **M10** | AS HTTP 500. | Server_error +1. |
| **M11** | AS HTTP 503. | Server_error +1, không bịa active:false. |
| **M12** | Connect/read timeout. | Timeout/transport +1, no token state. |
| **M13** | DNS/TLS hostname failure. | Transport +1, không disable TLS. |
| **M14** | AS HTTP 200 active:false vì token không tồn tại. | Inactive +1, không tự gắn reason=revoked. |
| **M15** | Caller A không được thấy token, AS trả active:false. | Inactive trong context caller A, không kết luận global inactive. |
| **M16** | Token đã gửi nhưng introspection metadata sai aud. | AS active +1, RS wrong_audience +1. |
| **M17** | Token đúng aud nhưng thiếu scope. | AS active +1, RS insufficient_scope/403. |
| **M18** | Token đúng aud/scope nhưng tenant sai. | AS active +1, RS tenant_mismatch deny. |
| **M19** | Token active nhưng object owner khác. | AS active +1, domain deny. |
| **M20** | Missing Bearer trên protected endpoint. | RS missing credential +1, AS result +0. |
| **M21** | Bearer undefined literal. | Token-present validation path, không ghi missing header. |
| **M22** | Public health request không Bearer. | Không tính vào Bearer introspection share. |
| **M23** | AS trả active:true nhưng `exp` đã qua theo contract. | AS result active +1, RS reject_expired +1. |
| **M24** | AS active:true, DPoP proof thiếu. | AS active +1, RS sender_binding_denied +1. |

### 22.2. Cache và revocation

| ID | Tình huống | Kết quả đo đúng |
|---|---|---|
| **M25** | Cold cache, token active. | Miss +1, AS active +1. |
| **M26** | Token active cache hit. | Hit_positive +1, AS result +0. |
| **M27** | Token inactive cache hit. | Hit_negative +1, AS result +0. |
| **M28** | Cache TTL vừa hết. | Expired +1, AS revalidation attempt. |
| **M29** | Cache miss do token mới. | Miss +1, không gọi là AS error. |
| **M30** | Policy bypass cache privileged route. | Bypass +1, fresh AS attempt. |
| **M31** | Cache Redis unavailable. | Cache backend error; không AS inactive. |
| **M32** | Cache hit rồi AS down. | Hit_positive, no new AS result, vẫn policy checks. |
| **M33** | Cache expired và AS down. | Expired + technical error, fail closed. |
| **M34** | Token exp qua nhưng cache entry chưa dọn. | RS deny expired, không positive accepted. |
| **M35** | Cache fixed TTL bị reset khi hit. | Test phát hiện entry age/revoke SLO bất thường. |
| **M36** | L2→L1 promotion reset TTL. | Cache age/expiresAt contract test FAIL. |
| **M37** | AS revoke, RS chưa re-introspect. | Không tự tăng inactive; đo lag/cache age. |
| **M38** | AS revoke, RS invalidation event tới. | Cache invalidation counter/event; request sau deny. |
| **M39** | AS revoked, old active response tới muộn. | Không repopulate stale entry; generation fence. |
| **M40** | AS replica lag sau revoke. | Đo AS state lag và revoke→last reject. |
| **M41** | Two RS pods khác nhau về invalidate. | Latency worst-case, không chỉ pod đầu. |
| **M42** | Token O cache hot, TTL tăng 5→60s. | AS result rate giảm có thể do cache, annotate config. |
| **M43** | Negative TTL giảm. | AS inactive response rate có thể tăng; không suy attack. |
| **M44** | Single-flight 100 requests cùng token. | Cache miss wave, AS operation count bounded. |
| **M45** | Single-flight cross-issuer bị gộp. | Security test FAIL, cache label/context isolation. |
| **M46** | 10k random invalid tokens. | Negative cache bounded, metrics cardinality bounded. |

### 22.3. RS authentication và business authorization

| ID | Tình huống | Kết quả đo đúng |
|---|---|---|
| **M47** | Token active đúng aud/scope, order allowed. | Auth accepted +1, domain allowed +1. |
| **M48** | Token active, order thuộc user khác. | Auth accepted có thể +1; domain denied +1. |
| **M49** | Token active, scope thiếu. | RS scope denied +1, không AS inactive. |
| **M50** | Token active, audience sai. | RS wrong_audience +1, không AS inactive. |
| **M51** | Token active, issuer không trusted. | RS untrusted_issuer deny +1. |
| **M52** | Token active, tenant mismatch. | RS tenant deny +1, không domain allowed. |
| **M53** | Token active, Client Credentials service thiếu role. | Domain deny, không tự chuyển role user. |
| **M54** | Token active, revoked membership. | Membership/domain denial theo freshness SLO. |
| **M55** | Missing Bearer với HTTP 401. | Missing auth +1, no AS result. |
| **M56** | Malformed Bearer header. | Bearer parse failure +1, không AS inactive. |
| **M57** | Gateway strip Authorization. | RS sees missing Bearer, AS calls zero; gateway forwarding investigation. |
| **M58** | Gateway pre-auth trusted assertion hợp lệ. | Đo policy theo gateway contract, không tự coi AS introspection mới. |
| **M59** | Bad DPoP proof trên cached token. | Sender proof denied, AS result không tăng. |
| **M60** | Wrong mTLS bound certificate. | Sender proof denied, không business allowed. |
| **M61** | Same user, tenant A admin / tenant B viewer. | Tenant-specific authorization, no cache role bleed. |
| **M62** | AS outage nhưng code dùng permitAll. | Security canary FAIL dù active ratio bình thường. |

### 22.4. PromQL, counter và dashboard

| ID | Tình huống | Kết quả đo đúng |
|---|---|---|
| **M63** | A=80, I=20, errors=10. | Active share 80%; valid verification ≈90,91%. |
| **M64** | A+I=0 trong 5 phút. | No data/insufficient samples, không phán active=0%. |
| **M65** | Counter reset sau deploy. | Rate/increase xử lý reset đúng. |
| **M66** | AS attempts có 2 retries, final active 1 lần. | Attempts=3, final active outcome=1. |
| **M67** | Err metric đếm operations, result đếm attempts. | Test dashboard phát hiện denominator mismatch. |
| **M68** | Grouping trong tử/mẫu khác labels. | Query test ngăn dropped vector series. |
| **M69** | P95 từng pod bị lấy trung bình. | Histogram aggregate buckets trước quantile. |
| **M70** | Scrape metrics down, requests vẫn tăng ở gateway. | Telemetry-health alert, không kết luận zero auth errors. |
| **M71** | Active ratio 75% với 4 samples. | Không page nếu min-volume chưa đạt. |
| **M72** | TTL deploy đổi và active responses giảm. | Gắn annotation, so cache hit/miss/RS requests. |
| **M73** | AS caller errors spike nhưng active share ổn định. | Technical error alert phải phát hiện độc lập. |
| **M74** | Inactive share tăng sau Client release. | Phân tích SDK/refresh; không mặc định revoke incident. |
| **M75** | RS auth accepted tăng nhưng business denied tăng. | Hiển thị hai decision layers riêng. |
| **M76** | AS active inventory gauge giảm khi revoke không có request. | Gauge và counters có thể đổi khác nhau. |

### 22.5. Privacy, tracing và vận hành

| ID | Tình huống | Kết quả đo đúng |
|---|---|---|
| **M77** | Metrics label chứa raw Bearer. | Security test FAIL, redaction/credential response. |
| **M78** | Label dùng SHA/HMAC token fingerprint mỗi token. | Privacy/cardinality review FAIL theo metric policy. |
| **M79** | Label chứa full subject/email. | Không chấp nhận trong general metrics. |
| **M80** | Label dùng dynamic scope string nhiều giá trị. | Chặn hoặc mapping sang enum hữu hạn. |
| **M81** | Label dùng raw tenant ID hàng nghìn tenants. | Series-budget/privacy review, dùng aggregation. |
| **M82** | HTTP instrumentation ghi introspection request body. | Không để raw token trong spans/logs. |
| **M83** | Trace baggage chứa access token. | Security test FAIL; không propagate credential. |
| **M84** | AS response JSON đầy đủ nằm trong exception. | Redact tại nguồn/collector, incident nếu đã lộ. |
| **M85** | Collector UI masking nhưng raw queue còn token. | Security test phát hiện upstream leakage. |
| **M86** | Correlation ID được lấy từ Client token prefix. | Reject correlation design, sinh safe ID. |
| **M87** | 10k fake tokens tạo 10k new series. | Cardinality test FAIL, low-cardinality labels required. |
| **M88** | Dashboard link chứa raw token trong URL params. | Không đưa credential vào URL, history hoặc alerts. |
| **M89** | Unauthorized user đọc tenant-specific audit dashboard. | RBAC/tenant isolation audit FAIL. |
| **M90** | Metrics exporter bị chặn scrape. | Telemetry health alert; business auth vẫn fail closed. |
| **M91** | New issuer URI do Client nhập thành label động. | Use trusted AS configured alias, không raw URI. |
| **M92** | Long retention giữ credential trong backups. | Redaction/retention/breach response, không coi UI hide là xóa. |
| **M93** | AS gauge inventory đếm DB replica records lặp. | Test dedup/ownership/freshness. |
| **M94** | AS gauge chỉ issuance minus revoke, không trừ expiry. | Test expiration reconciliation. |
| **M95** | Spring decorator metric bean không được filter chain dùng. | Bearer HTTP integration test phát hiện thiếu increment. |
| **M96** | MockMvc opaqueToken() pass dù AS metric sai. | Không coi mock principal là introspection/metric integration test. |

### 22.6. Điều kiện nghiệm thu bộ metric

Bộ test được xem là đạt khi:

1. AS `active:true/false` chỉ được ghi từ **trusted RFC 7662 Boolean response**, theo một convention operation/attempt nhất quán.
2. AS errors, RS authentication và domain authorization được đo **riêng**, không bịa token state.
3. Cache hit/miss/expiry/revoke lag được giám sát mà không cộng cache hit thành fresh active.
4. PromQL mẫu số đúng, xử lý counter reset, low traffic và no data.
5. Labels/tags thuộc allowlist, không có credentials/PII/token fingerprints.
6. Security canaries không phát hiện fail-open, cross-resource/cross-tenant acceptance.
7. Scrape/export/collector pipeline được kiểm health để tránh false sense of safety.

## 23. Runbook: khi metric token active bất thường

### 23.1. Bắt đầu từ đúng câu hỏi

Trước khi xử lý một alert, xác nhận người báo cáo đang nói đến:

- AS introspection **result=active** counter?
- RS **accepted authentication** counter?
- RS **business authorized** counter?
- **AS token inventory** gauge?
- RS **cache hit_positive** counter?
- Một tỷ lệ active responses trên **những AS calls đã diễn ra**, hay tỷ lệ trên **toàn bộ protected requests**?

Nếu không rõ loại, chưa thể diễn giải ý nghĩa của sự biến động.

### 23.2. Bảng chẩn đoán nhanh

| Triệu chứng | Khả năng | Điều tra |
|---|---|---|
| AS result active giảm sau deploy cache. | TTL tăng, Redis hit tăng hoặc AS calls giảm. | So HTTP requests, cache hits, config TTL annotations. |
| AS result inactive tăng nhanh. | Expired tokens retry, Client bug, token probing hoặc AS caller policy. | So SDK version, inactive sample volume, error classes. |
| AS caller_auth errors tăng. | RS secret/certificate rotate sai, config drift. | Caller registration, secret manager, region. |
| AS timeout tăng nhưng active share ổn định. | Classified responses chỉ bao gồm các success. | Error share và dependency SLO riêng. |
| RS authentication accepted giảm, AS active ổn định. | Wrong audience, scope, tenant, sender proof, header forwarding. | RS reason classes, SecurityFilterChain, gateway. |
| Business denied tăng sau policy deploy. | Scope/object permissions đổi. | Route/domain policy, audit decision reason. |
| AS token inventory gauge giảm nhưng active results ổn định. | Bulk revocation/expiration hoặc snapshot lag. | Token state events/reconciliation, gauge freshness. |
| Revoked token vẫn được RS accept. | Positive cache TTL, invalidate event lag, AS replica stale. | Revoke commit→last reject và cache entry age. |
| AS calls tăng nhưng API traffic không tăng. | Cache miss/eviction/key drift, retry amplification. | Attempts per request, cache hit/miss, deployment. |
| Một region hết metrics. | Exporter/collector/scrape network lỗi. | Telemetry pipeline health, TSDB ingestion delay. |
| Label cardinality tăng mạnh. | Dynamic token/sub/tenant/error labels. | Scrape sample labels, code instrumentation diff. |
| AS errors đột ngột về 0, AS vẫn 503 theo gateway. | Loss of metrics ingestion/label rename. | `up`, exporter queue, dashboard query, release. |

### 23.3. Quy trình điều tra 16 bước

1. **Khoanh vùng:** resource_server, AS cluster, region, env, time window, route category và deployment revision.
2. **Xác nhận tên metric/unit:** Counter, histogram hay gauge; response events, requests hay token inventory?
3. **Xác nhận scrape health:** Endpoint/exporter/collector/TSDB có dữ liệu mới không? Có series rename/drop không?
4. **Kiểm tra mẫu số:** A, I, technical errors, operation-vs-attempt counting, min sample volume.
5. **Đối chiếu HTTP demand:** Protected requests, token-present/no-Bearer requests và Client class.
6. **Đối chiếu cache:** Hit/miss/expired/bypass, L1/L2 status, TTL/exp, recent invalidation.
7. **Đối chiếu AS HTTP:** Caller 401/403, rate limiting, 5xx, DNS/TLS, timeout, retry amplification.
8. **Kiểm tra RS authentication outcomes:** Wrong issuer/audience, missing scope, tenant mismatch, sender proof.
9. **Kiểm tra business authorization:** Object ownership, current membership, tenant RLS và policy version.
10. **Kiểm tra AS lifecycle:** Issue/revoke/expire events, issuer/realm policy, token store replication.
11. **Đo revocation lag:** AS commit→last relevant RS reject, không chỉ first reject.
12. **Kiểm tra thay đổi:** Spring Security bean, cache TTL, HMAC key, gateway headers, Client SDK, AS secret rotation.
13. **Canary synthetic requests:** Valid, inactive, wrong audience, missing scope, AS timeout và cache expired.
14. **Kiểm tra telemetry privacy:** Không ghi raw tokens, caller secrets, subject/email hoặc full AS bodies.
15. **Khắc phục có kiểm soát:** Rotate caller secret, sửa cache/wiring, rollback policy, rate-limit hoặc restore collector theo root cause.
16. **Hậu kiểm:** Update alerts, SLO, dashboard annotations, regression tests và owner.

### 23.4. Khi AS caller 401 tăng đột ngột

- Tách HTTP 401 của **RS→AS** khỏi HTTP 401 Client→RS.
- Kiểm caller registration và secret/cert version giữa pods/regions.
- Đừng yêu cầu mọi Client logout chỉ vì RS caller lỗi.
- Không cache AS caller 401 thành token inactive.
- Khi sửa credential, canary token hợp lệ qua AS stub/real authorized AS.
- Theo dõi hồi phục của technical error ratio và auth success, không chỉ active share.
- Nếu caller secret bị lộ, thực hiện incident rotation/revocation theo chính sách.

### 23.5. Khi inactive spike nghi do probing

- Xác nhận RS rate limiter, threat intelligence và patterns theo **low-cardinality aggregation**.
- So token-present request volume, Client SDK version và expired token retries.
- Không suy token guessing từ một phần trăm inactive cao với 3 samples.
- Không tăng per-IP/per-token Prometheus labels để “dò” attacker; dùng security audit stream có quyền riêng.
- Chặn abusive traffic theo rate limiting/policy, không biến valid `active:false` thành AS breaker error.
- Giữ HTTP 401 invalid_token semantics khi token thực sự bị AS xác nhận inactive.

### 23.6. Khi revoke SLO bị vi phạm

1. Lấy AS revoke commit timestamp từ authoritative audit.
2. Xác định các RS/gateway có quyền nhận token theo audience.
3. Xác định positive cache TTL, exp, cache tiers và invalidate event offsets.
4. Kiểm AS replica consistency/failover.
5. Kiểm in-flight AS response có tái tạo stale cache sau revoke không.
6. Test synthetic token và đo **last accept / first consistently denied** theo protocol đo đã xác định.
7. Nếu rủi ro cao, cân nhắc giảm TTL hoặc cache bypass privileged routes qua change control, dự trù AS capacity.
8. Không tuyên bố đã fix chỉ vì AS `active:false` counter bắt đầu tăng.

### 23.7. Khi phát hiện raw token trong metrics/traces

Opaque Bearer token là credential có thể replay nếu token còn active tại đúng audience. Các bước:

- Dừng nguồn capture nhạy cảm; bảo đảm không log thêm token trong quá trình debug.
- Xác định dữ liệu đã lan qua SDK buffers, collectors, TSDB, alert webhooks, exports, backups.
- Xác định AS, tokens, audiences, expiry/revocation state qua kênh evidence được kiểm soát.
- Revoke impacted access tokens và rotate caller credentials nếu chúng bị lộ, theo incident policy.
- Kiểm các copies và retention/ACL; UI masking **không** có nghĩa raw data đã được xóa.
- Ghi correlation/audit IDs an toàn, không paste token vào ticket/chat.
- Bổ sung allowlist labels và regression tests cho telemetry pipeline.
- Đánh giá notification/compliance theo chính sách áp dụng và bằng chứng đã xác minh.

## 24. Checklist triển khai Metric token active

### 24.1. Định nghĩa và nguồn sự thật

- [ ] Có mô tả rõ metric tên, chủ sở hữu, stage, đơn vị và nguồn event.
- [ ] `active`/`inactive` được đọc đúng Boolean RFC 7662 trong response trusted AS.
- [ ] Không coi HTTP 200 chung là active.
- [ ] Không ép `"active":"true"` thành Boolean true.
- [ ] `active:false` hợp lệ khác AS HTTP caller 401/403, 429/5xx, timeout.
- [ ] Không gọi cache hit_positive là AS response active mới.
- [ ] Không coi authenticated principal là authorized business action.
- [ ] Không suy token inventory từ số lần introspection.
- [ ] AS active token inventory gauge (nếu có) có state model, dedup và freshness.
- [ ] Có quy ước operation-vs-attempt và retry counting nhất quán.

### 24.2. Instrumentation và Spring Security

- [ ] RS Bearer filter, cache, AS HTTP adapter và route/domain authorization có metrics riêng.
- [ ] `OpaqueTokenIntrospector` decorator được wiring đúng bean/filter chain.
- [ ] Wrapper order (observed bên ngoài/bên trong cache) được mô tả rõ.
- [ ] AS exact result được instrument ở HTTP parser hoặc AS handler đủ evidence.
- [ ] Errors được phân loại bằng enum hữu hạn, không catch-all thành inactive.
- [ ] Duration timers đo đúng operation hoặc HTTP attempt.
- [ ] Không tăng cùng logical outcome hai lần tại HTTP parser/cache/controller.
- [ ] Missing Bearer không gọi AS và không tăng active/inactive results.
- [ ] Token active wrong audience/scope/tenant vẫn bị RS từ chối.
- [ ] Sender DPoP/mTLS proof check không bị bỏ trên cache hit.
- [ ] Spring Security Servlet và WebFlux metrics được phân biệt nếu dùng cả hai.

### 24.3. Metrics và Prometheus

- [ ] Counter names/tags/suffix đã được kiểm trong scrape endpoint thực tế.
- [ ] PromQL dùng `rate`/`increase` cho counters; xử lý resets.
- [ ] Active share denominator chỉ gồm A+I valid classified responses.
- [ ] Technical error SLI/alert dùng cùng đơn vị logical operations.
- [ ] Cache hit/negative hit/miss/expired/bypass có definitions rõ.
- [ ] P95/p99 histogram aggregate buckets đúng, không lấy trung bình percentiles.
- [ ] Low traffic/no-data có trạng thái riêng và volume floor.
- [ ] Có scrape/exporter/collector health alerts.
- [ ] Labels hữu hạn, token/subject/tenant cardinality được kiểm.
- [ ] Alert thresholds, `for` duration, SLO và owner được ghi tài liệu.
- [ ] Dashboard có deploy, cache TTL, AS secret rotation, issuer/RS policy annotations.

### 24.4. Security và privacy

- [ ] Không có raw access/refresh tokens, authorization codes, Basic caller secrets trong metric labels.
- [ ] Không dùng token hash/HMAC fingerprint làm per-token metric label.
- [ ] Không ghi full introspection request/response body, Authorization header vào spans.
- [ ] Không đặt token/PII vào W3C baggage/trace state.
- [ ] Không dùng client-controlled URI/exception text làm metric labels.
- [ ] Cấu hình HTTP header/body capture ở SDK/collector theo allowlist.
- [ ] Telemetry có RBAC, encryption, retention, export controls và audit nếu cần.
- [ ] Security audit per tenant tách khỏi general metrics, có quyền đọc hạn chế.
- [ ] Alert webhooks/chat messages không chứa credentials hoặc personal data.
- [ ] Metric endpoint không public theo mặc định nếu môi trường yêu cầu auth/network policy.
- [ ] Cardinality exhaustion và no-token flood được test.

### 24.5. Cache, revoke và resilience

- [ ] Positive cache TTL hữu hạn, không vượt token exp/freshness SLO.
- [ ] Cache hit không gia hạn fixed expiry ngoài policy.
- [ ] Cache key phân biệt issuer, RS caller, resource/tenant/policy context.
- [ ] Negative cache chỉ lưu active:false hợp lệ theo AS/caller namespace.
- [ ] AS caller 401/timeout/5xx không bị negative-cache như inactive.
- [ ] Revocation measurement commit→last RS reject được thiết kế.
- [ ] Event invalidation race không tái tạo stale positive cache.
- [ ] AS replica failover consistency và multi-region lag có tests.
- [ ] Cache hit trong AS outage vẫn phải kiểm audience/scope/object, exp và current policy.
- [ ] Cache miss/expired + AS unavailable phải fail closed.
- [ ] Breaker không mở chỉ do active:false hợp lệ.
- [ ] Retry/bulkhead/circuit budgets được đo và bounded.

### 24.6. Nghiệm thu và vận hành

- [ ] AS stub trả active:true, active:false, malformed, caller 401, 429/503 và timeout trong tests.
- [ ] Assert exact counts theo outcome, không double count.
- [ ] Assert cache hit không tăng AS result counter.
- [ ] Assert active:true + wrong audience vẫn không tạo business allow.
- [ ] Assert fake tokens không xuất hiện trong scrape/logs/traces.
- [ ] Assert high-cardinality random token flood không tạo series per token.
- [ ] MockMvc gửi Bearer qua filter thực; không chỉ dùng helper `opaqueToken()`.
- [ ] Dashboard distinguishes active share, technical error rate và business deny.
- [ ] Runbook xử lý inactive surge, AS caller secret failure, cache stale và credential leak.
- [ ] Quy trình change control/rollout/rollback có metrics expectations cụ thể.

## 25. Những hiểu nhầm thường gặp về Metric token active

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “AS trả active:true nghĩa mọi API phải chấp nhận token.” | RS phải kiểm issuer, audience, scope, tenant, exp, sender proof và object rights. |
| “Active:true đồng nghĩa request HTTP 200.” | Authentication, authorization và business status là các layers riêng. |
| “Active:true nghĩa token sống tới exp.” | AS có thể revoke/disable grant trước exp. |
| “AS HTTP 200 nghĩa token active.” | HTTP 200 có thể chứa Boolean active:false. |
| “Không thấy AS inactive nghĩa không có revoke.” | RS cache có thể không hỏi AS sau revoke. |
| “Số active responses là số token duy nhất còn active.” | Một token có thể được introspect nhiều lần; token khác chưa từng được hỏi. |
| “Active minus inactive là token inventory.” | Counters đếm responses, không phải state transitions trên token set. |
| “AS token inventory và RS active counter là cùng dữ liệu.” | Inventory là snapshot state; counter là events khi introspect. |
| “Cache hit positive là AS active:true mới.” | Cache hit tái sử dụng evidence cũ trong TTL. |
| “Cache hit không cần check scope/audience.” | RS vẫn enforce policy trong request context hiện tại. |
| “Scope đủ nghĩa token active.” | Scope là quyền hành động; active là token state. |
| “Tenant đúng đủ để authorize mọi object.” | Object ACL/membership phải kiểm riêng. |
| “Một subject có một role chung cho mọi tenants.” | Role/entitlement có thể khác theo tenant. |
| “HTTP 401 từ AS là user token inactive.” | Có thể RS caller credential sai, đó là technical/caller error. |
| “HTTP 503 AS và active:false đều là invalid_token.” | Technical failure không cung cấp bằng chứng inactive. |
| “AS error count=0 nghĩa AS khỏe.” | Metrics pipeline có thể down hoặc cache không gọi AS. |
| “Không có samples nghĩa active share bằng 0%.” | Là no observations, cần state no data/low confidence. |
| “Inactive share cao chứng minh token bị hack.” | Có thể expired tokens, refresh bug, token probing hoặc caller policy. |
| “Active share cao chứng minh security posture tốt.” | API có thể fail-open hoặc thiếu object authorization. |
| “Cache TTL cao làm tăng active token inventory.” | Nó giảm AS calls/tăng cache hit, không tự đổi issuance. |
| “Thay cache TTL không ảnh hưởng active ratio.” | Caching gây selection bias trong fresh AS responses. |
| “Chia AS errors cho mọi HTTP requests là availability.” | AS operations khác API requests; denominator phải cùng unit. |
| “Counter result tăng ngay khi gửi HTTP attempt.” | Result chỉ ghi khi có outcome; attempts phải đo riêng. |
| “Retry HTTP ba lần thành công nên có ba active operations.” | Phân biệt HTTP attempts với final logical operation. |
| “Raw Prometheus counter so trước/sau restart là chính xác.” | Dùng rate/increase xử lý counter reset. |
| “P95 tổng bằng trung bình P95 từng pod.” | Aggregate histogram buckets trước quantile. |
| “Client headers có thể trực tiếp dùng làm metric labels.” | Không đáng tin, cardinality/privacy risks. |
| “Hash token làm label là an toàn.” | Token fingerprints có thể liên kết user và sinh series per token. |
| “Scope string bất kỳ phù hợp làm label.” | Dùng enums đã duyệt, tránh tổ hợp high-cardinality. |
| “Tenant ID label luôn vô hại.” | Có thể nhạy cảm và cardinality rất lớn. |
| “Trace ID chứng minh user được authenticated.” | Traceparent chỉ là correlation, không phải auth proof. |
| “OpenTelemetry luôn tự log Authorization.” | Capture phụ thuộc SDK/config; cần audit và minimization. |
| “UI ẩn token nghĩa token không còn ở đâu.” | Raw copies có thể ở collector queues, snapshots, backups. |
| “OpaqueTokenIntrospector luôn biết exact active Boolean.” | Interface trả principal/exception, exact AS result cần HTTP adapter. |
| “Decorator nằm ngoài hay trong cache cho cùng metric.” | Wrapper order quyết định cache hits có tăng invocation count. |
| “MockMvc opaqueToken() chứng minh AS metrics.” | Helper có thể inject principal, bỏ qua HTTP introspection/cache. |
| “Breaker nên mở khi active:false nhiều.” | Valid inactive là verification success, không phải AS technical failure. |
| “RS cache hit khi AS down luôn an toàn.” | Chỉ trong approved TTL/exp/policy, stale cache có rủi ro. |
| “Revoke tại AS thì mọi RS deny ngay.” | Cache/revoke event/replica lag tạo detection window. |
| “Revoke event counter tăng nghĩa stale cache hết.” | In-flight response có thể repopulate; cần race tests. |
| “AS token inventory COUNT(*) mỗi giây luôn rẻ.” | Token store lớn cần materialized counts/reconciliation. |
| “Issued minus revoked luôn bằng active inventory.” | Còn expired tokens và disabled grants/clients. |
| “Alert 5% technical error phù hợp mọi hệ thống.” | Threshold theo SLO, baseline và sample size, không copy ví dụ. |
| “Có dashboard thì không cần security canary.” | Metrics quan sát, không thay fail-closed tests. |
| “AS outage thì nên permitAll.” | Fail-open làm lộ tài nguyên; khi thiếu trusted evidence phải deny. |

## 26. Câu hỏi tự kiểm tra và bài thực hành

### 26.1. Câu hỏi về RFC 7662 và các loại metric

1. Opaque access token thường được RS xác minh bằng giao thức nào?
2. Trường `active` trong RFC 7662 bắt buộc có kiểu dữ liệu JSON nào?
3. HTTP 200 của introspection có chắc nghĩa token active không?
4. Vì sao `active:true` không thay route/domain authorization?
5. Phân biệt AS result active, RS authenticated, RS business authorized và AS active-token inventory.
6. Một token được introspect 50 lần làm counter active và inventory khác nhau ra sao?
7. Một token chưa từng gọi API có thể nằm trong AS inventory gauge không?
8. Vì sao RS HTTP 401 không đồng nghĩa AS trả active:false?
9. AS HTTP 401 do caller secret sai phải được đo outcome nào?
10. Khi AS timeout, vì sao không ghi inactive?
11. AS có thể trả active:false cho caller không có quyền tra token không?
12. Token active nhưng sai audience được thể hiện ở AS và RS metrics như thế nào?
13. Token active nhưng thiếu scope khác token expired ra sao?
14. Token đúng scope nhưng object thuộc tenant khác được đo ở stage nào?
15. Vì sao request thiếu Bearer không làm AS result counter tăng?

### 26.2. Câu hỏi về cache và revocation

16. Positive cache hit có tương đương fresh active:true response không?
17. Vì sao cache hit ratio tăng có thể làm active response rate giảm?
18. Cache TTL tăng tạo selection bias cho active share như thế nào?
19. Negative cache hit có phải authenticated success không?
20. Phân biệt miss, expired, bypass, hit_positive, hit_negative và backend_error.
21. Cache entry age histogram hữu ích ra sao?
22. AS revoke tại T0, RS cache còn 30s: vì sao inactive response chưa xuất hiện ngay?
23. Revocation freshness đo từ AS commit tới mốc nào?
24. Vì sao first RS reject không đủ để báo revoke SLO đa vùng?
25. Old AS response đến sau revoke event có thể gây race gì?
26. Khi AS down mà cache còn fresh, những điều kiện policy nào vẫn cần kiểm tra?
27. AS down + cache expired: metric nào tăng và auth decision ra sao?
28. Cache key nên có những trust context dimensions nào?
29. Một cache key chỉ theo subject có thể gây lỗi gì trong multi-tenant?
30. Tại sao active counter không dùng để suy AS issuance rate?

### 26.3. Câu hỏi về Prometheus, Spring và tracing

31. Viết công thức active response share và denominator đúng.
32. Với A=90, I=10, technical errors=20, active share là bao nhiêu?
33. Với cùng dữ liệu, valid verification availability là bao nhiêu?
34. Tại sao không dùng tất cả HTTP requests làm mẫu số AS availability?
35. Prometheus dùng hàm nào cho counter resets và tốc độ?
36. P95 histogram nhiều pods khác trung bình pod p95 thế nào?
37. Min sample volume quan trọng ra sao khi alert active share?
38. Nếu 5 phút không có introspection events, dashboard nên hiển thị gì?
39. Kể năm metric labels hữu hạn phù hợp.
40. Vì sao token fingerprint, email hoặc hàng nghìn tenant IDs không nên là general metrics labels?
41. HMAC fingerprint làm label có nguy cơ privacy/cardinality nào?
42. Vì sao không đưa raw Bearer vào OpenTelemetry baggage?
43. Trace ID có phải authentication proof không?
44. OpaqueTokenIntrospector decorator có biết exact AS Boolean active không?
45. Thứ tự observed wrapper ở trong/ngoài cache làm khác metrics thế nào?
46. Vì sao `opaqueToken()` test helper không chứng minh HTTP introspection/cache metrics?
47. Nếu Client retries 3 HTTP attempts rồi final active một lần, metrics nào tăng bao nhiêu?
48. Vì sao active share đẹp có thể che AS caller authentication outage?
49. Cần giám sát gì để biết telemetry collector đã mất dữ liệu?
50. Khi cache TTL đổi, dashboard cần annotation gì và những đường metrics nào nên đối chiếu?

### 26.4. Bài thực hành tổng hợp

**Bài A — Counter hay gauge?**

~~~text
AS active-token inventory gauge at 10:00 = 400
RS AS results in 5 minutes: active=1000, inactive=100
RS cache hit_positive in 5 minutes = 8000
~~~

Giải thích vì sao không được báo “hệ thống có 1.000 active tokens”, rồi tính active response share. Đáp án kiểm chứng: 1000/(1000+100) ≈ 90,91%, chỉ đo trên những classified introspection results.

**Bài B — Caller secret rotation**

~~~text
Before deploy: active=800, inactive=50, caller_auth_error=0
After deploy:  active=50, inactive=5, caller_auth_error=600
~~~

Thiết kế dashboard/alert, xác định root cause nhiều khả năng, cách tránh Client refresh storm và test chứng minh caller errors **không** tăng inactive counter.

**Bài C — Cached token bị revoke**

~~~text
T0 AS active=true; RS positive cache TTL=30s
T0+5s AS revoke commits
T0+7s RS A positive cache hit
T0+10s RS B receives revoke event and denies
T0+30s RS A expires cache and denies
~~~

Chỉ ra những metrics có thể tăng ở từng thời điểm, revocation lag cần báo cáo và một test in-flight race để chống stale repopulation.

**Bài D — Metrics privacy-first**

Cho hệ thống gồm 20 Resource Servers, 3 AS clusters, 8 regions và 50.000 tenants. Thiết kế low-cardinality metrics theo ba tầng API/AS/RS. Nêu cách tra tenant-specific incidents bằng audit logs có quyền thay vì thêm 50.000 tenant label values vào Prometheus.

**Bài E — Acceptance suite**

AS stub trả Boolean true/false, caller HTTP 401, AS 503, malformed HTTP 200 và timeout. Với mỗi outcome, chỉ ra counter nào tăng, counter nào **không** được tăng, HTTP behavior RS khi cache miss, và tests không làm lộ token.

**Ghi nhớ:** **“Metric token active” không phải một con số duy nhất.** Trong OAuth 2.0 với opaque access token, chỉ ghi `active:true/false` khi có **kết quả RFC 7662 hợp lệ từ AS đáng tin**. Cache hit, RS authenticated request, business authorized request và AS-side active token inventory là những số đo **khác nhau**. Phải phân biệt inactive với caller HTTP 401/timeout/5xx, chọn denominator đồng đơn vị, chú ý selection bias do caching, TTL/exp/revocation lag và bảo vệ telemetry. Metrics hữu ích khi đi kèm **security enforcement, synthetic tests và fail-closed policy**; nó không thay xác minh token.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security Reference — Authorization HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Boot Reference — Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html)
- [Prometheus — Metric Types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus — Querying Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
