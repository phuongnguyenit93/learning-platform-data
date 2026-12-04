# Quota, rate limit và khả dụng provider

Ứng dụng OAuth 2.0/OpenID Connect phụ thuộc nhiều endpoint của Authorization Server (AS), OpenID Provider (OP) và Resource Server: discovery, JWKS, authorization, token, refresh, introspection, revocation, UserInfo và API nghiệp vụ. Các provider thường giới hạn số request theo client, tenant, user, IP, endpoint hoặc cửa sổ thời gian. Khi vượt giới hạn, client có thể nhận `429 Too Many Requests`; khi provider quá tải hoặc gặp sự cố, có thể nhận `5xx`, timeout hoặc mất kết nối.

Vận hành an toàn cần phân biệt quota, rate limit và concurrency limit; tái sử dụng token và metadata khi phù hợp; tôn trọng `Retry-After`; giới hạn retry; điều phối refresh token; dùng circuit breaker và bulkhead; theo dõi capacity và availability. Đặc biệt, token endpoint có thao tác một lần hoặc rotation như authorization code và refresh token nên không được retry mù quáng sau timeout không rõ kết quả. Khi provider lỗi, hệ thống phải giữ nguyên yêu cầu xác minh và phân quyền; không tự bỏ kiểm tra chữ ký, audience, scope hoặc chuyển sang issuer không được phê duyệt.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho web, mobile và dịch vụ. Nội dung là hướng dẫn vận hành và kiến trúc bảo mật tổng quát; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## 1. Phân biệt quota, rate limit và concurrency limit

Ba khái niệm thường được gọi chung là “giới hạn API”, nhưng chúng kiểm soát các khía cạnh khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Rate limit | Giới hạn tốc độ request trong một cửa sổ thời gian hoặc theo thuật toán token bucket/leaky bucket. | Tối đa 10 request/giây cho token endpoint của một client. |
| Quota | Ngân sách tổng trong một chu kỳ hoặc một loại tài nguyên. | 100.000 lần introspection/tháng hoặc 1 triệu API units/ngày. |
| Concurrency limit | Giới hạn số request/tác vụ đang chạy đồng thời. | Tối đa 20 tác vụ refresh hoặc 50 request introspection đồng thời. |
| Burst limit | Giới hạn lượng request tăng đột biến được phép trong thời gian ngắn. | Cho phép burst 30 request rồi trở về 5 request/giây. |
| Payload/cost limit | Giới hạn kích thước hoặc chi phí xử lý của một request. | Giới hạn kích thước PAR request, số mục trong batch hoặc số kết quả truy vấn. |

Một provider có thể áp dụng đồng thời nhiều loại giới hạn. Ví dụ client có quota 50.000 token request/ngày, rate limit 5 request/giây và concurrency limit 3. Tăng concurrency không làm tăng quota; tăng quota cũng không loại bỏ rate limit.

## 2. Provider có thể giới hạn ở những điểm nào?

Không giả định một mức giới hạn chung cho toàn bộ hệ thống. Các provider có thể áp dụng giới hạn riêng cho:

- Authorization endpoint và đăng nhập tương tác.
- Token endpoint: authorization code exchange, refresh token, client credentials và các grant được hỗ trợ.
- PAR endpoint nếu client dùng Pushed Authorization Requests.
- Introspection endpoint khi Resource Server kiểm tra opaque token.
- Revocation endpoint khi client logout hoặc thu hồi grant.
- JWKS và discovery endpoint.
- UserInfo endpoint.
- API nghiệp vụ và các operation có chi phí cao.
- Đăng ký client, thay đổi credential hoặc quản trị tenant.
- MFA, OTP, email/SMS delivery, risk engine hoặc directory được provider gọi nội bộ.

Giới hạn có thể được tính theo `client_id`, subject, tenant, địa chỉ IP, certificate, endpoint, grant type hoặc tổ hợp các chiều này. Một ứng dụng nhiều tenant cần hiểu quota có được chia sẻ ở cấp client hay độc lập từng tenant. Không suy ra quota của provider từ một lần thử nghiệm nhỏ; cần tài liệu chính thức, dashboard hoặc hợp đồng dịch vụ.

## 3. Phân biệt giới hạn của Authorization Server và giới hạn của API

Một hệ thống OAuth/OIDC có thể chịu hai lớp quota độc lập:

| Lớp | Thành phần quản lý | Ví dụ giới hạn | Hành động khi vượt |
|---|---|---|---|
| Identity/token provider | AS/OP | Số lần login, token issuance, refresh, introspection, PAR, MFA | Chờ theo `Retry-After`, giảm request, điều phối refresh hoặc báo người dùng thử lại. |
| Resource/API provider | API nghiệp vụ hoặc API gateway | Request đọc/ghi, export, batch, chi phí theo resource | Throttling theo user/tenant/client, queue, pagination hoặc giới hạn tính năng. |
| Hạ tầng ứng dụng | BFF, gateway, service | Connection pool, worker pool, CPU, DB connection | Backpressure, bulkhead, circuit breaker, scale hoặc shed load. |

Một request nghiệp vụ có thể tiêu thụ quota ở nhiều lớp: BFF nhận request, refresh token, gọi introspection, rồi gọi API. Vì vậy cần đo request end-to-end và số lần gọi provider thực tế, không chỉ đếm request từ browser.

## 4. Đọc và xử lý HTTP 429

HTTP `429 Too Many Requests` được định nghĩa trong RFC 6585. Server có thể gửi `Retry-After` để chỉ thời điểm client nên thử lại. `Retry-After` có thể biểu diễn số giây chờ hoặc một HTTP-date theo HTTP semantics.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/json

{
  "error": "rate_limited",
  "error_description": "Request limit exceeded"
}
```

Client nên:

1. Đọc `Retry-After` nếu có và hợp lệ.
2. Tôn trọng thời gian chờ; không gửi lại sớm hơn chỉ vì UI muốn phản hồi nhanh.
3. Nếu không có `Retry-After`, dùng exponential backoff có jitter và retry budget.
4. Giới hạn số lần thử và tổng thời gian retry.
5. Không retry các lỗi nghiệp vụ/credential không thể khắc phục bằng chờ.
6. Giảm tải hoặc xếp hàng thay vì để mọi client đồng loạt gửi lại.

Một số provider có thể gửi các RateLimit fields theo RFC 9331 hoặc header riêng. Hãy đọc tài liệu của provider; không giả định mọi API dùng cùng tên header hoặc cùng semantics. Header rate limit là thông tin vận hành, không phải cơ chế cấp quyền.

## 5. Exponential backoff, jitter và retry budget

Nếu nhiều client cùng retry sau một khoảng cố định, chúng có thể tạo “thundering herd”: tất cả quay lại đúng một thời điểm và làm provider quá tải thêm. Exponential backoff tăng dần thời gian chờ; jitter phân tán thời điểm retry.

Một công thức full jitter thường dùng:

\[
  d_n = U\left(0,\min(d_{max},d_{base}\cdot 2^n)\right)
\]

Trong đó `U(0, x)` là giá trị ngẫu nhiên đều từ 0 đến `x`, `n` là số lần retry, `d_base` là thời gian cơ sở và `d_max` là trần chờ. Nếu có `Retry-After`, client phải tôn trọng giá trị đó theo contract và có thể cộng jitter nhỏ sau thời điểm được phép để tránh đồng loạt.

Ví dụ pseudocode:

```text
retry(operation, deadline, maxAttempts):
    for attempt in 0 .. maxAttempts - 1:
        response = operation()
        if response.success:
            return response

        if not isRetryable(response):
            return response

        if response.status == 429 and response.retryAfter is valid:
            delay = parseRetryAfter(response.retryAfter)
        else:
            cap = min(MAX_DELAY, BASE_DELAY * 2^attempt)
            delay = random(0, cap)

        if now + delay > deadline:
            return temporaryFailure

        wait(delay)

    return retryExhausted
```

Đây là logic minh họa; không được retry mọi request theo cùng một quy tắc. Trước khi retry, phải xét tính idempotent, trạng thái xử lý ở server, token rotation và deadline của giao dịch.

### Retry budget

Retry budget giới hạn tổng lượng request phát sinh do retry trong một khoảng thời gian. Khi budget cạn, client dừng retry và trả lỗi tạm thời thay vì khuếch đại sự cố. Có thể giới hạn theo service, tenant, endpoint hoặc dependency. Retry phải có deadline end-to-end; một request không nên retry vô hạn chỉ vì mỗi lần chờ đều ngắn.

## 6. Không retry mù quáng ở token endpoint

Token endpoint không giống một API đọc dữ liệu thông thường. Authorization code là one-time credential; refresh token rotation có thể tiêu thụ token cũ và cấp token mới. Nếu client gửi POST rồi timeout, client có thể không biết server đã xử lý hay chưa.

| Request | Rủi ro retry | Cách xử lý |
|---|---|---|
| Discovery/JWKS GET | Thường idempotent; có thể retry có giới hạn | Backoff, cache và giới hạn refresh storm. |
| Introspection POST | Có thể gọi lại cùng token, nhưng tiêu thụ quota và phụ thuộc provider | Cache theo policy, single-flight, retry khi lỗi tạm thời có giới hạn. |
| Revocation POST | Theo RFC 7009, endpoint được thiết kế để việc revoke lặp lại không gây vấn đề theo semantics; vẫn cần xử lý quota và xác nhận provider | Retry có giới hạn khi phù hợp; không log token. |
| Authorization code exchange | Code dùng một lần; server có thể đã tiêu thụ code trước khi response bị mất | Không replay mù quáng; theo provider recovery contract hoặc khởi tạo authorization transaction mới. |
| Refresh token rotation | Server có thể đã vô hiệu hóa token cũ và cấp token mới nhưng response bị mất | Trạng thái outcome unknown; không gửi lại token cũ liên tục. Dùng recovery/idempotency chỉ khi provider hỗ trợ. |
| Client credentials | Có thể phát hành token mới mỗi lần gọi; retry tạo tải và token dư thừa | Cache access token theo client/audience/scope và refresh trước expiry. |

`429` phản hồi rõ ràng thường cho biết request bị rate limit, nhưng client vẫn phải tuân thủ contract của provider. Với timeout, connection reset hoặc `5xx` sau khi POST đã được gửi, không thể mặc định server chưa xử lý. Nếu provider có idempotency key hoặc cơ chế recovery được tài liệu hóa, dùng đúng cách; không tự thêm header giả định provider hỗ trợ.

## 7. Điều phối refresh token để tránh bão request

Nếu mỗi API request đều kéo theo một refresh token request, tải lên Authorization Server có thể tăng rất nhanh. Nhiều tab, nhiều instance BFF hoặc nhiều worker cùng refresh một token còn có thể gây race condition.

Các biện pháp:

- Tái sử dụng access token hiện tại cho đến gần thời điểm hết hạn, theo policy.
- Dùng single-flight: một refresh operation cho mỗi token/session trong một thời điểm; request khác chờ kết quả.
- Với nhiều instance, dùng distributed lock/lease hoặc compare-and-swap/version để chỉ một instance cập nhật token pair.
- Lưu access token và refresh token mới nguyên tử khi provider rotate refresh token.
- Thêm jitter vào thời điểm refresh sớm để tránh mọi session refresh cùng lúc.
- Đặt giới hạn concurrency và queue cho refresh jobs.
- Không refresh nền vô hạn để giữ session sống mãi; tuân thủ absolute/inactivity lifetime.
- Khi nhận `invalid_grant`, dừng retry và xử lý reauthentication/recovery theo policy.

Ví dụ: nếu 10.000 session có access token cùng hết hạn lúc 09:00, refresh đồng loạt có thể vượt quota. Khi phát hành/lưu token, có thể đặt refresh threshold sớm hơn expiry một khoảng có jitter, đồng thời vẫn kiểm tra token còn đủ thời hạn cho request tiếp theo.

## 8. Cache access token đúng ngữ cảnh

Cache token giúp giảm số lần gọi token endpoint, nhưng cache key sai có thể gây rò quyền giữa người dùng, tenant hoặc API.

Một cache key logic có thể bao gồm:

```text
(issuer, client_id, subject_or_workload, tenant,
 audience/resource, normalized_scope, authorization_context)
```

Quy tắc:

- Không dùng một access token chung cho mọi user nếu token được cấp trong delegated context.
- Không chia sẻ token giữa tenant hoặc audience khác nhau.
- Không mở rộng scope khi cache hit; token chỉ có quyền đã được cấp.
- Theo dõi `expires_in`/`exp` và clock skew; refresh trước expiry với margin hợp lý.
- Không lưu token trong cache công khai, browser shared storage hoặc log.
- Giới hạn TTL cache không vượt thời hạn token và policy session.
- Xóa/invalidate khi logout, revoke, user disable, grant thay đổi hoặc tenant membership bị thu hồi theo policy.
- Bảo vệ cache server-side bằng access control, encryption at rest khi phù hợp và phân vùng dữ liệu.

Không cache access token lâu hơn `exp`. Nếu token opaque, dùng metadata do token endpoint trả về hoặc provider contract; không giải mã chuỗi opaque để đoán expiry.

## 9. Cache discovery và JWKS để giảm tải provider

Discovery metadata và JWKS thường thay đổi ít hơn token. Tải chúng ở mỗi request API vừa lãng phí quota vừa làm API phụ thuộc trực tiếp vào availability của provider.

Thiết kế nên:

- Cache metadata theo issuer đã allowlist.
- Cache JWKS theo issuer và `jwks_uri` tin cậy.
- Tôn trọng cache headers trong giới hạn policy nội bộ.
- Có TTL và refresh schedule; không refresh mỗi request.
- Khi gặp `kid` chưa biết, chỉ thực hiện một lần refresh đồng thời (single-flight), có rate limit.
- Nếu sau refresh không có key tin cậy, từ chối token; không bỏ qua chữ ký.
- Không tải `jku`/`x5u` tùy ý từ JWT header.
- Có overlap key cũ/mới theo rotation schedule và lifetime token.

Khi provider tạm unavailable, API có thể tiếp tục xác minh JWT bằng key đã cache nếu key/metadata vẫn nằm trong thời hạn trust policy và token vượt qua đầy đủ validation. Nếu token dùng key mới chưa biết, phải từ chối. Không dùng “stale key” vô hạn hoặc chấp nhận token không xác minh.

## 10. Introspection quota và cache freshness

Opaque access token thường cần introspection để xác định `active`, scope, audience, subject và thời hạn. Gọi introspection cho mọi API request có thể làm AS trở thành bottleneck.

Có thể cache kết quả introspection trong thời gian ngắn, nhưng TTL tạo trade-off:

- TTL ngắn: phản ánh revocation nhanh hơn, đổi lại nhiều request introspection hơn.
- TTL dài: giảm tải và latency, nhưng token đã revoke có thể tiếp tục được coi là active cho đến khi cache hết hạn.

Chọn TTL theo mức nhạy cảm và SLA revocation. Với thao tác tài chính/quản trị, có thể cần TTL ngắn hoặc kiểm tra trạng thái mới hơn. Với dữ liệu ít nhạy cảm, TTL có thể dài hơn nếu risk owner chấp thuận. Không cache `active=true` vượt quá expiry token hoặc policy. Khi introspection unavailable và không có kết quả cache còn hợp lệ theo policy, fail-closed cho request nhạy cảm.

## 11. Rate limit phía client và phía Resource Server

Client cần bảo vệ provider khỏi burst do chính ứng dụng tạo ra; Resource Server cũng cần bảo vệ API của mình khỏi một client/user/tenant gửi quá nhiều request.

Các thuật toán phổ biến:

| Thuật toán | Đặc điểm | Phù hợp |
|---|---|---|
| Fixed window | Đếm request theo cửa sổ cố định; đơn giản nhưng có thể burst ở ranh giới cửa sổ. | Giới hạn quota đơn giản. |
| Sliding window | Ước lượng/đếm trong cửa sổ trượt; công bằng hơn fixed window. | API có yêu cầu rate limit mượt hơn. |
| Token bucket | Token được nạp theo tốc độ; cho phép burst trong dung lượng bucket. | API cần cân bằng tốc độ trung bình và burst. |
| Leaky bucket | Xử lý request theo tốc độ đều, làm phẳng burst. | Queue/worker và downstream có capacity ổn định. |
| Concurrency semaphore | Giới hạn số tác vụ đồng thời. | Introspection, refresh, export hoặc operation tốn tài nguyên. |

Giới hạn nên được phân tầng theo client, user, tenant và endpoint. Chỉ giới hạn theo IP có thể gây ảnh hưởng người dùng chung NAT; chỉ giới hạn theo client ID có thể cho phép một tenant tiêu thụ hết quota của các tenant khác.

Không để client tự gửi header `X-RateLimit-Remaining` hoặc `X-Tenant-ID` rồi dùng làm nguồn sự thật. Gateway/API phải xác định principal và tenant từ credential đã xác minh và dữ liệu quản trị tin cậy.

## 12. Circuit breaker, bulkhead và backpressure

### Circuit breaker

Circuit breaker theo dõi lỗi/latency của dependency. Khi tỷ lệ lỗi vượt ngưỡng, breaker mở và tạm ngừng gửi request mới trong một khoảng thời gian; sau đó thử một số request ở trạng thái half-open.

Áp dụng cho:

- Token endpoint và introspection endpoint.
- Discovery/JWKS fetch.
- UserInfo hoặc risk engine.
- API downstream của provider.

Circuit breaker ngăn ứng dụng liên tục gọi một dependency đang lỗi. Nó không được biến lỗi thành “cho phép”. Nếu không xác minh được token hoặc policy cho thao tác nhạy cảm, từ chối hoặc trả lỗi tạm thời theo semantics; không fail-open.

### Bulkhead

Bulkhead tách connection pool, worker pool hoặc semaphore cho các dependency/operation khác nhau. Ví dụ introspection không được dùng hết toàn bộ worker khiến login callback, logout hoặc API nội bộ bị treo. Tách pool cho token endpoint, introspection và API nghiệp vụ giúp một dependency lỗi không làm sập toàn bộ ứng dụng.

### Backpressure và queue

Khi request đến nhanh hơn capacity, hệ thống cần giảm tốc hoặc từ chối có kiểm soát:

- Queue công việc có giới hạn, không dùng queue vô hạn.
- Trả `429` hoặc `503` phù hợp khi không thể nhận thêm việc.
- Dùng admission control trước khi gọi provider.
- Giới hạn batch size và page size.
- Shed load cho tác vụ không thiết yếu trước khi ảnh hưởng login/token validation.
- Đặt deadline end-to-end để request không giữ tài nguyên vô hạn.

## 13. Xử lý provider outage mà không hạ thấp bảo mật

Provider outage có thể ảnh hưởng login mới, refresh, introspection, key discovery hoặc revocation. Cần phân biệt loại token và trạng thái dữ liệu đã có.

| Tình huống | Hành vi vận hành | Ranh giới bảo mật |
|---|---|---|
| Token endpoint unavailable khi login mới | Báo lỗi tạm thời, giữ transaction trong thời hạn hợp lý hoặc yêu cầu bắt đầu lại. | Không bỏ qua code exchange/PKCE hoặc dùng token cũ của user khác. |
| Refresh endpoint unavailable | Giữ trạng thái phiên có kiểm soát đến khi access token hết hạn; retry theo budget. | Không kéo dài `exp`, không tự tạo access token. |
| JWT access token, JWKS endpoint tạm lỗi | Có thể dùng key đã cache còn trusted và xác minh đầy đủ. | Unknown key hoặc key ngoài trust policy phải bị từ chối. |
| Opaque token, introspection unavailable | Dùng kết quả cache chỉ khi còn hợp lệ theo TTL/risk policy; nếu không thì từ chối. | Không mặc định `active=true`. |
| Revocation endpoint unavailable | Ghi nhận revoke pending, retry có giới hạn; vô hiệu hóa local session ngay nếu policy yêu cầu. | Không tuyên bố provider đã revoke khi chưa xác nhận. |
| UserInfo unavailable | Dùng claims đã xác minh trong ID token nếu đủ và còn phù hợp; nếu cần dữ liệu mới, trả lỗi/giảm chức năng. | Không coi access token là ID token hoặc lấy danh tính từ dữ liệu client tự gửi. |
| Discovery/JWKS metadata thay đổi bất thường | Dừng cập nhật tự động và cảnh báo; áp dụng trust change process. | Không tin issuer/endpoint/key mới chỉ vì URL trả dữ liệu. |

Với JWT self-contained, Resource Server có thể xác minh chữ ký offline bằng JWKS đã cache. Tuy nhiên, việc tiếp tục chấp nhận token khi provider outage có nghĩa revocation mới có thể chưa được phản ánh. Quyết định này phải gắn với TTL key/metadata, access-token lifetime, risk level và SLA; không dùng cache vô thời hạn.

## 14. Failover và multi-region

Failover sang region hoặc endpoint dự phòng cần giữ nguyên trust context:

- Cùng issuer hoặc issuer được cấu hình rõ trong trust registry.
- Signing keys và JWKS nhất quán theo rotation plan.
- Client registration, redirect URI, audience và grant policy tương thích.
- Token endpoint không làm thay đổi semantics của refresh rotation hoặc code consumption.
- Session/token store có consistency phù hợp với refresh token family và revocation state.
- DNS, TLS certificate, health check và routing được kiểm soát.

Không tự chuyển sang một Authorization Server khác chỉ vì endpoint chính timeout. Issuer mới có thể phát hành `sub` khác, key khác, consent/grant khác và token audience khác. Nếu dùng nhiều issuer, đó phải là kiến trúc federation/migration được thiết kế, không phải retry fallback.

## 15. Capacity planning và quota budgeting

Ước lượng tải provider dựa trên hành vi người dùng và kiến trúc, không chỉ dựa vào số lượng user đăng ký.

Ví dụ một phép ước lượng:

```text
token_requests_per_hour =
    active_sessions
  * average_refreshes_per_session_per_hour
  + new_login_token_exchanges
  + service_token_renewals

introspection_requests_per_hour =
    protected_api_requests
  * fraction_requiring_uncached_introspection

jwks_fetches_per_hour =
    scheduled_refreshes
  + bounded_unknown_kid_refreshes
```

Các biến cần đo thực tế:

- Số active sessions và phân bố thời gian hoạt động.
- Access-token lifetime và refresh threshold.
- Tỷ lệ login mới, refresh, logout và reauthentication.
- Tỷ lệ opaque/JWT access token.
- Introspection cache hit ratio.
- Số issuer/tenant/client và số key rotation.
- Burst khi bắt đầu ngày làm việc, sau deploy hoặc sau outage.
- Retry amplification và số tab/worker cùng refresh.

Nên có headroom cho peak load, retry và sự kiện key rotation; tránh thiết kế ở mức sử dụng 100% quota trung bình. Dùng quota budget riêng cho login, refresh, introspection, PAR và API nghiệp vụ nếu provider tách giới hạn.

## 16. Availability, SLI/SLO và error budget

Availability không chỉ là “endpoint trả HTTP 200”. Cần đo hành trình mà người dùng và API cần hoàn thành.

Ví dụ SLI:

| SLI | Cách đo | Phân nhóm hữu ích |
|---|---|---|
| Authorization completion rate | Tỷ lệ login transaction hoàn tất trên tổng transaction hợp lệ đã bắt đầu | Issuer, client, browser, error class. |
| Token endpoint success rate | Tỷ lệ token/refresh request thành công, loại trừ lỗi credential do client cấu hình | Grant type, issuer, tenant, status. |
| Token endpoint latency | p50/p95/p99 latency | Endpoint, region, grant type. |
| Introspection availability | Tỷ lệ introspection trả response hợp lệ trong deadline | Resource Server, issuer, cache status. |
| JWKS freshness | Tuổi metadata/JWKS cache và thời gian cập nhật key mới | Issuer, `kid` unknown, refresh outcome. |
| Refresh success rate | Tỷ lệ refresh hợp lệ thành công, theo dõi `invalid_grant` riêng | Client, token family state, region. |
| API throttling | Tỷ lệ request bị 429 và mức tiêu thụ quota | Tenant, subject, client, endpoint. |
| End-to-end login availability | Tỷ lệ user có thể hoàn tất đăng nhập và tạo session | Browser/platform, provider, region. |

SLO cần được thống nhất với owner/provider contract. Error budget giúp quyết định khi nào giảm deploy hoặc giảm tính năng để ưu tiên độ ổn định. Không dùng một SLO duy nhất cho mọi endpoint nếu token, introspection và UserInfo có mức quan trọng khác nhau.

## 17. Monitoring và cảnh báo

Theo dõi tối thiểu:

- Số lượng `429`, `5xx`, timeout và connection errors theo endpoint/provider.
- Tỷ lệ và latency của authorization code exchange, refresh, introspection và revocation.
- `Retry-After` distribution, retry count, retry budget exhaustion và circuit breaker state.
- Token cache hit ratio, refresh single-flight waiters và distributed lock contention.
- `invalid_grant`, `invalid_client`, `invalid_scope`, `invalid_token` theo nhóm nguyên nhân.
- JWKS cache age, unknown `kid`, refresh failures và key rotation events.
- Queue depth, worker utilization, connection pool saturation và downstream latency.
- Quota consumption, projected exhaustion và tenant/client nào chiếm phần lớn ngân sách.
- Session creation failures, login completion rate và logout/revocation pending.

Alert nên phân biệt provider outage với lỗi cấu hình client. Ví dụ `invalid_client` tăng đột biến có thể là credential rotation sai, không phải rate limit. `invalid_grant` tăng sau deploy có thể là refresh token race hoặc redirect/configuration issue.

Không log access token, refresh token, ID token, authorization code, client secret, private key, DPoP proof hoặc cookie session. Dùng request ID, issuer alias, client ID, tenant ID đã được phân loại và reason code không nhạy cảm.

## 18. Runbook xử lý 429 và provider degradation

Khi thấy tỷ lệ 429 tăng:

1. Xác định endpoint bị giới hạn và chiều quota (client, tenant, IP, grant hoặc region) từ dashboard/provider response.
2. Kiểm tra `Retry-After` và header quota theo tài liệu provider.
3. Kiểm tra có refresh storm, deploy mới, retry loop hoặc nhiều tab cùng refresh không.
4. Bật/siết single-flight, backoff, jitter, retry budget và concurrency limit.
5. Tạm dừng tác vụ nền không thiết yếu hoặc giảm batch size.
6. Kiểm tra token cache và introspection cache có đang bị bypass hoặc TTL quá ngắn không.
7. Nếu quota sắp cạn, giảm feature tiêu thụ quota thấp ưu tiên; không bỏ xác minh token.
8. Thông báo trạng thái và ETA theo dữ liệu provider; không cam kết thời gian khôi phục chưa được xác nhận.
9. Sau khi provider phục hồi, mở circuit theo half-open và tăng tải dần.
10. Phân tích nguyên nhân gốc, điều chỉnh capacity budget và kiểm thử kịch bản lặp lại.

Khi token endpoint hoặc introspection outage:

- Xác định loại token và khả năng xác minh offline bằng key cache.
- Dừng retry không giới hạn.
- Không tạo session mới nếu chưa hoàn tất authentication/token validation.
- Không gia hạn access token bằng cách sửa `exp` hoặc tin token không xác minh.
- Với opaque token, chỉ dùng introspection cache trong TTL/risk policy; nếu hết hạn cache thì fail-closed cho request nhạy cảm.
- Giữ trạng thái logout/revocation pending rõ ràng; không báo revoke thành công khi provider chưa xác nhận.

## 19. Ma trận kiểm thử vận hành

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Provider trả 429 với `Retry-After` | Client chờ đúng thời gian và không tạo retry storm. |
| Provider trả 429 không có `Retry-After` | Exponential backoff + jitter và retry budget được áp dụng. |
| Nhiều instance đồng thời refresh một token | Single-flight/lock/CAS bảo đảm không có refresh race không kiểm soát. |
| Refresh POST timeout sau khi gửi | Client đánh dấu outcome unknown; không replay token cũ vô hạn. |
| Authorization code exchange timeout | Không tạo session nếu token response chưa được xác minh; xử lý transaction theo provider contract. |
| JWKS endpoint tạm lỗi, key đã cache còn trusted | JWT được xác minh offline theo policy; không bỏ validation. |
| JWT có `kid` mới khi JWKS outage | Từ chối token; không dùng key không tin cậy. |
| Introspection endpoint outage và cache hết TTL | Request nhạy cảm bị từ chối/temporary failure; không mặc định active. |
| Revocation endpoint outage | Local session bị vô hiệu hóa theo policy; trạng thái provider revoke được ghi pending. |
| Circuit breaker mở | Request bị chặn có kiểm soát; không fail-open. |
| Queue refresh đạt capacity | Backpressure/temporary error; không queue vô hạn. |
| Một tenant tiêu thụ quota lớn | Fairness/quota isolation bảo vệ tenant khác. |
| Token cache key thiếu tenant/audience | Test phải phát hiện nguy cơ chia sẻ token sai context. |
| Provider failover sang region dự phòng | Issuer, keys, audience, client registration và token semantics vẫn đúng. |
| Provider mới có issuer khác | Không tự chuyển đổi; yêu cầu trust onboarding/federation rõ ràng. |
| Clock skew tăng | Cảnh báo; token validation không mở rộng tolerance tùy tiện. |
| Log/trace trong lúc lỗi | Không có raw token, code, secret hoặc cookie. |

## 20. Checklist vận hành

- [ ] Có bảng quota/rate/concurrency limit cho từng endpoint/provider/client/tenant.
- [ ] Phân biệt giới hạn provider với giới hạn API và giới hạn hạ tầng nội bộ.
- [ ] Xử lý 429 và `Retry-After`; dùng backoff, jitter, retry budget và deadline.
- [ ] Không retry mù quáng authorization code exchange hoặc refresh rotation sau timeout.
- [ ] Có single-flight và distributed coordination cho refresh theo session/token family.
- [ ] Cache access token theo issuer/client/subject/tenant/audience/scope context.
- [ ] Cache discovery/JWKS theo issuer; xử lý unknown `kid` có giới hạn.
- [ ] Introspection cache TTL phù hợp SLA revocation và risk level.
- [ ] Circuit breaker, bulkhead, backpressure và bounded queue được cấu hình.
- [ ] Provider outage không làm bỏ chữ ký, issuer, audience, scope hoặc object authorization.
- [ ] Có failover được phê duyệt; không tự đổi issuer khi provider lỗi.
- [ ] Có capacity budget/headroom cho peak, retry, refresh và key rotation.
- [ ] Có SLI/SLO, dashboard, alert và runbook 429/outage.
- [ ] Có cơ chế ghi nhận revoke pending và không tuyên bố thành công sớm.
- [ ] Log/metric không chứa token, code, secret, proof hoặc cookie.
- [ ] Diễn tập outage, quota exhaustion, key rotation và refresh race định kỳ.

## 21. Ghi nhớ

Quota giới hạn tổng ngân sách; rate limit giới hạn tốc độ; concurrency limit giới hạn số tác vụ đang chạy. Provider có thể áp dụng các giới hạn riêng cho authorization, token, refresh, PAR, introspection, revocation, JWKS, UserInfo và API. Khi nhận 429, tôn trọng `Retry-After`; nếu không có, dùng exponential backoff, jitter, retry budget và deadline. Không retry mù quáng authorization code hoặc refresh token rotation sau timeout không rõ kết quả. Tái sử dụng access token, cache metadata/JWKS và điều phối refresh để giảm tải nhưng phải phân vùng theo issuer, client, subject, tenant, audience và scope. Circuit breaker, bulkhead và backpressure bảo vệ availability; chúng không được làm hệ thống fail-open. Với JWT, key cache còn trusted có thể hỗ trợ xác minh offline theo policy; opaque token cần introspection hoặc cache còn hiệu lực. Không bỏ xác minh, không tự đổi issuer khi provider lỗi, và không tuyên bố revocation thành công khi chưa có xác nhận. Đo quota, latency, error rate, cache freshness và retry amplification để vận hành có thể dự đoán.

## Tài liệu chuẩn tham khảo

- RFC 6585 — *Additional HTTP Status Codes*, mục 4: `429 Too Many Requests`.
- RFC 9110 — *HTTP Semantics*, trường `Retry-After` và semantics retry liên quan.
- RFC 9331 — *The RateLimit Fields for HTTP*.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*, token endpoint và refresh token.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 8414 — *OAuth 2.0 Authorization Server Metadata*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Core 1.0 — Discovery, ID Token và UserInfo.
