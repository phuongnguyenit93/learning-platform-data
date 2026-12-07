# Phát hiện phản hồi WAF, rate limit và lỗi hạ tầng làm sai lệch kết quả

## Mục tiêu bài học

Một lần quét **DAST (Dynamic Application Security Testing)** bằng **ZAP** có thể kết thúc với rất ít cảnh báo nhưng vẫn không đánh giá được phần lớn ứng dụng: các yêu cầu bị **WAF (Web Application Firewall)** chặn, API trả **429 Too Many Requests**, phiên đăng nhập hết hạn, reverse proxy trả **502/503/504**, hoặc server trả trang lỗi chung thay cho chức năng nghiệp vụ. Nếu scanner xem những phản hồi đó như kết quả hợp lệ, nhóm có thể gặp **âm tính giả (false negative)**, **cảnh báo sai (false positive)** hoặc các metric không phản ánh phạm vi thực sự được kiểm tra.

Bài thuộc chương **Cấu hình DAST** của module **DEVSECOPS_SAST_DAST**. Trong module này, **SAST** phân tích mã nguồn hoặc cấu hình với những công cụ như **Semgrep** và **CodeQL**; **DAST** kiểm tra bản ứng dụng đang chạy, ví dụ bằng **ZAP**. Người học cần đọc và xác minh kết quả, xử lý cảnh báo sai và tích hợp các phép kiểm vào **CI/CD**. Trọng tâm bài này là **phát hiện và phân loại tín hiệu WAF, rate limit và lỗi hạ tầng trước khi diễn giải kết quả DAST**, không phải tìm cách lách các kiểm soát phòng vệ.

Sau bài học, bạn có thể:

1. Phân biệt phản hồi của **ứng dụng**, **WAF/CDN/API gateway**, **rate limiter** và **hạ tầng** dựa trên nhiều nguồn bằng chứng.
2. Thiết lập **baseline hợp lệ** để biết scanner đã thực sự đến được chức năng cần kiểm tra.
3. Diễn giải cẩn trọng mã HTTP, nội dung, header, độ trễ, request ID và log mà không suy luận nguyên nhân chỉ từ một dấu hiệu.
4. Cấu hình phạm vi, nhịp gửi, xác thực, điều kiện dừng và bằng chứng cho ZAP trong môi trường được ủy quyền.
5. Báo cáo độ bao phủ hợp lệ, các ca bị chặn/giới hạn/lỗi, tác động đến TP/FP/FN và quality gate CI/CD.

> **Nguyên tắc thực hành:** Chỉ kiểm thử trên tài sản, tài khoản và thời gian được chủ hệ thống cho phép. Không tự tắt WAF, thay IP, xoay tài khoản, phân tán lưu lượng hay biến đổi request để né rate limit. Nếu biện pháp phòng vệ ngăn scanner, hãy phối hợp với chủ hệ thống để có **kịch bản kiểm thử được phê duyệt**; không coi phản hồi bị chặn là bằng chứng ứng dụng an toàn.

## 1. Vì sao kết quả DAST dễ bị nhiễu?

Trong SAST, công cụ xem mã nguồn hoặc biểu diễn chương trình. Trong DAST, scanner gửi yêu cầu tới **bản ứng dụng đang chạy**, nhưng request có thể đi qua nhiều tầng trước khi tới code nghiệp vụ.

~~~mermaid
flowchart LR
    A["ZAP / browser test"] --> B["DNS, TLS, CDN, load balancer"]
    B --> C["WAF / bot protection"]
    C --> D["API gateway / rate limiter"]
    D --> E["Authentication / session"]
    E --> F["Application routes"]
    F --> G["Services / database"]
    G --> F
    F --> A
    C -. "Block/challenge" .-> A
    D -. "429/503" .-> A
    B -. "502/504/TLS error" .-> A
~~~

Tùy kiến trúc, các lớp này có thể đổi thứ tự, chồng lắp hoặc nằm trong cùng một sản phẩm. Hệ thống cũng có thể có **nhiều tầng rate limit**: CDN, API gateway, middleware và ứng dụng.

### 1.1. Ba loại sai lệch quan trọng

| Sai lệch | Điều xảy ra | Hệ quả |
| --- | --- | --- |
| **False negative do không tới ứng dụng** | Probe bị WAF chặn trước khi tới handler | Scanner không quan sát được hành vi mã có nguy cơ |
| **False positive từ phản hồi trung gian** | Trang chặn hoặc trang lỗi được phân tích như nội dung ứng dụng | Cảnh báo có thể được gán nhầm cho endpoint |
| **Sai số coverage/hiệu năng** | 429, timeout, login redirect hoặc 5xx làm bỏ qua thao tác | Job báo “đã chạy” dù nhiều testcase chưa được đánh giá |

Ví dụ, một lần quét 100 URL nhưng 70 request nhận cùng trang `403 Access Denied` của gateway **không tương đương** 100 endpoint đã được đánh giá. Phải phân biệt request đã được **gửi**, đã **tới ứng dụng** và đã **được đánh giá hợp lệ**.

### 1.2. Năm câu hỏi chẩn đoán

1. Scanner đang chạy đúng **host, scheme, path, method, session, role và build** chứ?
2. Ứng dụng có đang khỏe, và response bình thường của nó **trông như thế nào**?
3. Request bị trả lời bởi ứng dụng hay bởi **tầng trước**?
4. Có bằng chứng xác nhận **WAF block, quota, hạ tầng, session** hoặc lỗi nghiệp vụ không?
5. Phần nào của kết quả vẫn đáng tin, phần nào phải **chạy lại có phép** hoặc ghi **coverage gap**?

Mục tiêu **không phải** chỉnh request đến khi vượt qua bộ lọc. Mọi thay đổi phạm vi, policy hoặc môi trường thử đều cần owner xem xét.

## 2. Phân biệt WAF, rate limit và lỗi hạ tầng

### 2.1. WAF và bot protection

**WAF** đánh giá request theo policy, chữ ký, hành vi hoặc ngữ cảnh ở lớp trung gian. Tùy sản phẩm, kết quả có thể là cho phép, ghi nhận, chặn, yêu cầu xác minh bổ sung hoặc trả một trang thay thế. Dấu hiệu có thể gồm:

- `403`, đôi khi `406`, `429`, `503` hoặc mã khác tùy triển khai.
- HTML/JSON “Request blocked”, “Access denied”, trang thử thách hoặc tham chiếu sự kiện.
- Header request ID hoặc dấu vết edge/gateway, **không luôn có** và không thống nhất giữa vendor.
- Cùng một trang chặn xuất hiện ở nhiều route trước đó trả nội dung khác nhau.
- WAF event log có `action`, policy/rule ID, hostname, thời điểm và correlation ID.

**Không một mã HTTP nào tự chứng minh WAF chặn.** `403` cũng là mã thường dùng cho authorization; `503` có thể là bảo trì; `429` có thể do API quota. Logo hoặc header có thể bị proxy thay đổi, nên vẫn cần đối chiếu log và ngữ cảnh.

### 2.2. Rate limit, quota và điều tiết tải

**Rate limiting** hạn chế lượng thao tác trong một khoảng thời gian hoặc theo mức tài nguyên. Giới hạn có thể áp dụng theo **user, session, tenant, API key, IP, route, nhóm operation** hoặc toàn service. Có hệ thống giới hạn login/search/export nghiêm ngặt hơn các API đọc bình thường.

`429 Too Many Requests` là dấu hiệu phổ biến, nhưng **không phải bộ giới hạn nào cũng trả 429**. Hệ thống có thể dùng `503`, JSON lỗi riêng, tăng thời gian chờ hoặc từ chối kết nối tùy policy.

### 2.3. Hạ tầng, mạng và upstream

| Triệu chứng | Nhóm nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| DNS không phân giải | Tên host, DNS, VPN, cấu hình runner | Host được cấp và resolver |
| TLS/certificate error | Chain CA, hostname, SNI, proxy, mTLS | Certificate và truststore; không tắt TLS verification |
| `502 Bad Gateway` | Gateway không nhận phản hồi hợp lệ từ upstream | Health, deployment, proxy/upstream logs |
| `503 Service Unavailable` | Bảo trì, quá tải, rate limit hoặc WAF tùy hệ thống | Health, owner logs, `Retry-After` nếu có |
| `504 Gateway Timeout` | Gateway chờ upstream quá lâu | Trace, latency, dependency, timeout |
| `408 Request Timeout` | Server hết thời gian nhận request | Server/proxy logs; phân biệt client timeout |
| Connection reset/client timeout | Mạng, capacity, server chậm hoặc policy | Phân bố theo thời gian và log tầng phù hợp |
| HTTP 200 nhưng HTML login | Session hết hạn, redirect hoặc fallback | Response shape, URL cuối, cookie/session |
| `403` với JSON nghiệp vụ | Authz, CSRF hoặc chính ứng dụng | Role, token, app trace và WAF event |

Một số reverse proxy ghi mã phi chuẩn như `499` trong log khi client ngắt kết nối; **không xem đó là status HTTP chuẩn** mà scanner nhất thiết nhận được.

## 3. Đọc status, header và nội dung cùng nhau

### 3.1. Bảng dấu hiệu đầu tiên

| Dấu hiệu | Giả thuyết | Bằng chứng cần thêm |
| --- | --- | --- |
| `200` và JSON đúng hợp đồng | Handler có thể đã xử lý request | Schema, fixture và trace tương ứng |
| `200` nhưng HTML lỗi giống nhau trên nhiều URL | SPA fallback, login, cache hoặc trang chặn | Content type, redirect, request ID |
| `302`/`303` về `/login` | Session hết hạn hoặc auth setup khác | Logged-in check, cookie/session |
| `401` | Chưa xác thực/credential sai | Cấu hình tài khoản thử và auth |
| `403` | WAF, authz, CSRF hay policy khác | WAF event, app trace, role/token |
| `404` | Route không tồn tại, path rewrite hoặc version khác | Backend route mapping/deploy |
| `429` | Quota hoặc rate limiter | Scope quota, headers và owner log |
| `500` | Lỗi ứng dụng hoặc tầng trung gian | Error ID và server-side logs |
| `502`/`504` | Lỗi gateway–upstream | Health và distributed tracing |
| `503` | Service unavailable, load shedding hoặc bảo vệ | Health, WAF action, maintenance, retry |

HTTP status là **tín hiệu**, không phải verdict bảo mật. Response `200 OK` vẫn có thể là JSON lỗi chung; `403` tại endpoint quản trị với user không đủ quyền có thể là hành vi **đúng**.

### 3.2. Hiểu đúng `Retry-After`

`Retry-After` có thể là **số giây** hoặc **ngày HTTP**. Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 120

{"error":"rate_limited","message":"Request quota reached"}
~~~

`120` ở đây minh họa thời gian chờ tối thiểu 120 giây. Nó **không** có nghĩa được tiếp tục quét hàng loạt ngay sau khoảng đó; quy định tải và phạm vi được duyệt vẫn ưu tiên.

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Wed, 09 Dec 2026 03:00:00 GMT
Content-Type: text/html

<html><body>Service temporarily unavailable</body></html>
~~~

`503` kèm `Retry-After` **không đủ để kết luận rate limit**, vì có thể là bảo trì. Ngày giờ chỉ là ví dụ giả định, không mô tả lịch thật.

### 3.3. Header quota và correlation ID

Một số gateway có `RateLimit-Limit`, `RateLimit-Remaining`, `RateLimit-Reset` hoặc `X-RateLimit-*`. Một số hệ thống có `X-Request-ID`, `traceparent` hoặc event/block reference. **Không có bộ header chung được bảo đảm trên mọi vendor**, và những giá trị này có thể bị đổi hoặc thiếu.

Nên lưu timestamp, request ID đã lọc, method/path pattern, role, response type, response shape, latency và source component đã được owner xác nhận. Không lấy header `Server` hay một logo HTML làm bằng chứng duy nhất về lớp trả response.

## 4. Baseline hợp lệ: scanner phải tới được nghiệp vụ

**Baseline** là một request hoặc luồng đối chứng **được biết là hợp lệ** với đúng session, role và dữ liệu thử. Không có baseline, một phản hồi lỗi có thể chỉ là cấu hình scanner sai.

### 4.1. Các mẫu đối chứng ít rủi ro

| Mẫu | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| **CTRL-PUBLIC** | Trang công khai trong scope | Nội dung công khai đúng hợp đồng |
| **CTRL-AUTH** | API đọc dữ liệu fixture với tài khoản test | JSON đúng schema, role và dữ liệu đã biết |
| **CTRL-ROLE** | Đọc dữ liệu trong phạm vi quyền được cấp | Kết quả/denial theo policy đã xác định |
| **CTRL-VALIDATION** | Input vô hại nhưng sai schema ở endpoint được phép | Lỗi validation của ứng dụng đã biết |
| **CTRL-HEALTH** | Endpoint health được phép | Tín hiệu sức khỏe, **không thay thế baseline nghiệp vụ** |

Không dùng đổi mật khẩu, xóa, thanh toán, export dữ liệu lớn hoặc gửi thông báo thật làm baseline tự động. Một `/health` trả 200 không bảo đảm DB nghiệp vụ, session hoặc endpoint khác đã hoạt động.

### 4.2. Ví dụ API với fixture giả

~~~http
GET /api/orders?limit=1 HTTP/1.1
Host: staging.example.test
Accept: application/json
Cookie: SESSION=<REDACTED_TEST_COOKIE>
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: example-run-004

{"items":[{"id":"fixture-order-1","status":"DRAFT"}],"total":1}
~~~

Đây là **mẫu lý thuyết**. Trong một lần chạy thật, cần xem response **đúng dữ liệu test và schema**, không chỉ 200. Nếu nhận `<html>Sign in</html>` với status 200, đó có thể là **auth/session setup failure**.

### 4.3. Giữ cố định điều kiện khi so sánh

So sánh cùng **build/commit, host, region, method, endpoint, role/session còn hiệu lực, dữ liệu fixture, tải hệ thống và thời gian**. Với yêu cầu có token CSRF, nonce, flow ID, ETag hoặc version biến đổi, phải lấy giá trị từ **luồng chính thức** theo hợp đồng.

Một request bị từ chối vì nonce đã dùng hoặc `If-Match` cũ có thể hoàn toàn không liên quan đến WAF. Không tự tạo token giả để làm scanner vượt bước xác thực.

## 5. Xác minh can thiệp WAF bằng nhiều nguồn

### 5.1. Các tín hiệu mạnh hơn một status code

1. Response có **trang chặn/challenge** hoặc JSON khác schema app.
2. Có **edge event ID** hoặc correlation ID.
3. Nhiều route nhận **response signature giống nhau** thay vì nội dung riêng.
4. WAF/CDN log ghi `block`, `challenge` hoặc hành động khác tại đúng thời điểm.
5. App không nhận request theo tracing đủ tin cậy, sau khi đã xác minh log không bị sampling/mất dữ liệu.
6. Owner xác nhận một thay đổi policy hoặc configuration liên quan.

**Không có tín hiệu nào đứng một mình là chứng minh tuyệt đối.** Thiếu app log cũng có thể do hệ thống observability bị lỗi; error page “Access denied” có thể do authz.

### 5.2. Response chặn giả lập

~~~http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: test-edge-abc42

<html><body>
  <h1>Request not processed</h1>
  <p>Contact support with reference test-edge-abc42.</p>
</body></html>
~~~

Phản hồi **gợi ý** tầng trung gian từ chối nhưng không đủ để khẳng định. Owner có thể tra mã `test-edge-abc42` trong log đã được kiểm soát quyền và thông báo component/action thực sự.

### 5.3. Bảng đối chiếu với owner

| Câu hỏi | Nguồn bằng chứng | Kết quả cần ghi |
| --- | --- | --- |
| Request đến CDN/WAF? | Edge access/event log | Thời điểm, ID, action |
| WAF có chặn/challenge? | WAF policy event | Action và rule/policy ID phù hợp |
| Request tới gateway/app? | Gateway trace, app access logs | Xác định tầng phản hồi |
| Có deploy hoặc policy change? | Deployment/change timeline | Có thay đổi đúng cửa sổ scan? |
| Tài khoản còn quyền? | Log auth đã redacted | Tránh nhầm authz với WAF |
| Hệ thống có quá tải? | Error rate, queue, resource metrics | Xem khả năng outage/throttling |

Không cần người kiểm thử có quyền đọc tất cả secret/rule nội bộ; owner có thể cung cấp **kết luận đã rút gọn** liên kết với request ID.

### 5.4. Khi WAF chặn thử nghiệm đã được duyệt

Cách xử lý an toàn là **tạm dừng phần bị ảnh hưởng, liên hệ owner** và chọn kịch bản có phê duyệt, chẳng hạn staging với dữ liệu tổng hợp, cửa sổ thử đúng giới hạn, hoặc hai đợt đánh giá riêng: kiểm tra hiệu quả bảo vệ edge và kiểm tra logic ứng dụng trong môi trường do owner chuẩn bị.

**Không** tự tìm cách tránh phát hiện của WAF, đổi nguồn truy cập liên tục hoặc vô hiệu hóa policy production. Nếu chưa có phương án được phép, ghi `BLOCKED_BY_WAF / NOT_EVALUATED` và công bố khoảng trống kiểm thử.

## 6. Rate limit và tổng lưu lượng hiệu dụng

### 6.1. RPS không chỉ do một tham số thread

~~~text
Effective request pressure may include:
  ZAP spider/crawler requests
  + authorized active scan requests
  + browser AJAX and polling
  + login/session refreshes
  + configured retries
  + other parallel jobs
~~~

Đây là mô hình khái niệm: các nguồn có thể chồng lắp hoặc biến thiên theo thời gian; cần đo **lưu lượng thực tế tại gateway**. Một job “2 threads” vẫn có thể gây nhiều yêu cầu nếu browser fetch động, runner khác và retry cùng hoạt động.

### 6.2. Dấu hiệu rate limit ảnh hưởng scanner

| Quan sát | Điều cần xác minh |
| --- | --- |
| Nhiều 429 tăng dần theo thời gian | Quota theo account, IP, route hay toàn service? |
| Có `Retry-After` hoặc headers quota | Tầng phát và ý nghĩa được owner công bố |
| Baseline hợp lệ lúc đầu, thất bại về sau | Rate limit, session expiry hay policy khác? |
| Kết quả khác nhau khi chạy song song | Các job có dùng chung quota không? |
| 503/timeout cùng latency tăng | Overload, load shedding, upstream chậm |
| Login bị lặp tới mức bị chặn | Lỗi auth flow hoặc rate limit cho xác thực |

Không chủ động tăng tải để tìm ngưỡng rate limit trong một bài kiểm thử lỗ hổng thông thường. Kiểm thử khả năng chịu tải/DoS cần mục tiêu và phê duyệt riêng.

### 6.3. Runbook khi gặp 429 hoặc quota warning

1. **Pause/stop** luồng theo quy tắc đã duyệt; không retry hàng loạt.
2. Ghi thời điểm, path pattern, role, số request, request ID và headers đã redacted.
3. Đối chiếu `Retry-After`, quota của owner và log gateway; header vắng không đồng nghĩa được retry ngay.
4. Xác định phạm vi limit: user, tenant, IP, API key hay endpoint.
5. Điều chỉnh nhịp/tổng concurrency **theo kế hoạch được chủ hệ thống chấp thuận**, hoặc hẹn lại thời gian.
6. Trước khi chạy lại, xác minh baseline, session và dữ liệu test.
7. Các ca chưa đánh giá phải mang nhãn `RATE_LIMITED_NOT_EVALUATED`, không phải âm tính.

Giảm tốc là cách **tôn trọng giới hạn**, không phải né biện pháp kiểm soát. Không phân tán scan sang nhiều IP hay tài khoản để nhân quota.

### 6.4. Retry và tham số động

Một request có thể chứa nonce single-use, CSRF token, `If-Match` version hoặc idempotency key. Gửi lại nguyên request cũ có thể thất bại vì state, hoặc vô tình gây thêm side effect:

- Request **đọc** có thể retry có giới hạn theo API contract khi được phép.
- Request **ghi** phải có cơ chế idempotency và rollback phù hợp, không tự động lặp mua hàng/xóa dữ liệu/gửi thông báo.
- Token/nonce phải đến từ luồng chính thức; không tự “tạo token mới” bằng một chuỗi ngẫu nhiên.
- Tôn trọng `Retry-After` và ROE, không xây vòng lặp retry vô hạn.

Nếu tool chưa hỗ trợ một workflow nhiều bước, ghi `DYNAMIC_STATE_NOT_SUPPORTED` hoặc dùng integration test được owner phê duyệt; không cố ép scanner tiếp tục.

## 7. Lỗi hạ tầng có thể che lấp hoặc giả dạng finding

### 7.1. Lỗi 5xx không tự chứng minh lỗ hổng

| Tình huống | Nhận định ban đầu | Hành động |
| --- | --- | --- |
| 500 kèm lộ secret/stack trace được xác minh | Có thể có finding thực | Triage nội dung/tác động, khử secret |
| 502/504 đồng loạt trên các endpoint | Nghi vấn proxy/upstream outage | Dừng, kiểm tra health và trace |
| 503 trong maintenance có thông báo | Môi trường chưa sẵn sàng | Không lấy kết quả scan làm kết luận an ninh |
| 500 gắn với một luồng có trạng thái sai | Bug app hoặc testcase không hợp lệ | So baseline/fixture và log theo phép thử được duyệt |
| Client timeout ở tài nguyên lớn | Timeout config, mạng hoặc backend chậm | Đo latency, capacity, giới hạn thời gian |

Availability có thể là thuộc tính bảo mật, nhưng kiểm thử tải/DoS cần quy trình riêng; không “thử lại mạnh hơn” một lỗi 503.

### 7.2. Proxy, redirect, SPA và cache

Những bẫy thường gặp: proxy trả HTML chung cho API 404; SPA fallback trả `index.html` với `200`; session hết hạn khiến API chuyển về login; gateway rewrite sai base path; CDN cache lỗi cũ; bot challenge chỉ xuất hiện ở một số request; service trả `200` với JSON `error`. Cần xem **content type, schema, URL cuối, trace và build/version**, không chỉ HTTP status.

### 7.3. Không tắt kiểm tra TLS để scan chạy được

Nếu ZAP gặp TLS error, kiểm tra hostname, SAN/CA chain, SNI, DNS, VPN, proxy chain, mTLS và đồng hồ runner. Giải quyết bằng môi trường/truststore/client certificate được phép. **Không vô hiệu hóa hostname hoặc certificate verification** như cách khắc phục chung; cũng không đưa private key vào log CI.

## 8. Quy trình chẩn đoán DAST theo từng bước

~~~mermaid
flowchart TD
    A["DAST có ít findings hoặc phản hồi lạ"] --> B["Xác minh scope, build, auth/session và baseline"]
    B --> C{"Baseline nghiệp vụ hợp lệ?"}
    C -->|Không| D["Sửa setup hoặc dừng; chưa kết luận bảo mật"]
    C -->|Có| E["Thu status/shape/timing + correlation IDs"]
    E --> F{"Phản hồi đúng hợp đồng ứng dụng?"}
    F -->|Có| G["Đánh giá finding trên response hợp lệ"]
    F -->|Không| H["Đối chiếu WAF/CDN/gateway/app logs"]
    H --> I{"Nguồn sai lệch đã xác minh?"}
    I -->|WAF| J["BLOCKED_BY_WAF; phối hợp owner"]
    I -->|Rate limit| K["RATE_LIMITED; dừng/giảm nhịp theo ROE"]
    I -->|Hạ tầng| L["INFRA_FAILED; ổn định hệ thống"]
    I -->|Auth/session| M["AUTH_SETUP_FAILED; làm mới flow hợp lệ"]
    I -->|Chưa rõ| N["NEEDS_INVESTIGATION"]
    J --> O["Lập danh sách testcase chưa đánh giá"]
    K --> O
    L --> O
    M --> O
    N --> O
    G --> P["Triage TP/FP trên ca đã đánh giá"]
    O --> Q["Chạy lại có phép hoặc ghi coverage gap"]
~~~

### Bước 1 — Kiểm tra điều kiện vận hành

Xác nhận:

- **ROE (Rules of Engagement):** hostname/path/origin, thời gian, vai trò, lưu lượng tối đa, loại phép thử được phép, URL loại trừ và liên hệ khi có sự cố.
- **Nguồn mã/deploy:** đúng build, commit, environment và cấu hình gateway.
- **Xác thực:** account fixture, cookie/session, CSRF token, nonce và quyền.
- **Nguồn lưu lượng:** những scanner, browser và runner khác có cùng dùng quota không?
- **Dữ liệu thử:** thao tác chỉ đọc hoặc fixture có phương án rollback.
- **Health:** ứng dụng có sẵn sàng trước và trong scan, có deploy/bảo trì không?

Nếu không biết liệu môi trường đang deploy hoặc có sự cố, cần phối hợp với owner thay vì gửi tiếp hàng loạt request để “xem còn lỗi không”.

### Bước 2 — Xác minh baseline trước phép kiểm sâu

Mẫu hồ sơ quan sát:

~~~text
baseline_id: CTRL-AUTH-01
source_build: staging-commit-abc1234
role: reader-test
request: GET /api/orders?limit=1
expected: HTTP 200 + application/json + fixture item
observed: HTTP 200 + application/json + fixture item
timestamp: <from authorized run>
request_id: <redacted reference>
verdict: BASELINE_VALID
~~~

Đây là **hồ sơ giả định**, không phải số đo thực. Nếu baseline không đạt, **dừng đánh giá lỗ hổng** ở các route phụ thuộc cùng session/môi trường. Xử lý setup và health trước.

### Bước 3 — Ưu tiên dữ liệu đã thu, không tạo thêm tải

Từ **scan hiện có**, thu:

- Tổng request/testcase, path pattern, method, status, content type và schema/body shape.
- Timestamp, latency, timeout và network errors.
- Những route có block page/challenge, 429 hoặc response lỗi chung.
- Redirect chain, trạng thái logged-in và thời hạn token/phiên.
- Correlation ID để owner đối chiếu với WAF/gateway/app logs.
- Scan mode, thread/concurrency, request budget, timeout và giai đoạn lỗi.

Không phát lại số lượng lớn request chỉ để có thêm mẫu lỗi. Nếu thiếu bằng chứng, chọn **một đối chứng vô hại** đã được phê duyệt và theo dõi hệ thống.

### Bước 4 — Xác định nơi request bị dừng

Theo thứ tự:

1. Có lỗi **DNS/TLS/network** trước HTTP không?
2. Request có tới **WAF/CDN/gateway** không? Hành động nào được log?
3. Gateway có chuyển tới **upstream/app** không?
4. Nếu app nhận, middleware **auth, authorization, CSRF** nào xử lý?
5. Có lỗi **database/service dependency**, timeout hoặc capacity không?
6. Scanner có dùng đúng **session, role, version, CSRF/nonce** và điều kiện input không?

Không nhất thiết một người phải trực tiếp đọc log của tất cả tầng. Owner có thể cung cấp xác nhận đã lọc theo correlation ID.

### Bước 5 — Gắn trạng thái riêng cho từng testcase

| Trạng thái | Định nghĩa | Được dùng cho kết luận finding ứng dụng? |
| --- | --- | --- |
| **EVALUATED_APP_RESPONSE** | Request hợp lệ và response từ chức năng kỳ vọng đủ để đánh giá | Có, trong phạm vi case và rule |
| **BLOCKED_BY_WAF** | WAF/bot layer can thiệp làm không tới chức năng | Không; ghi coverage gap |
| **RATE_LIMITED** | Quota ngăn testcase hoàn tất | Không; dừng theo policy |
| **INFRA_FAILED** | DNS/TLS/proxy/upstream/health không đáp ứng | Không; sửa môi trường |
| **AUTH_OR_SESSION_FAILED** | Session, role, CSRF/nonce, login flow không hợp lệ | Không; sửa setup hoặc có testcase authz riêng |
| **NOT_EXECUTED** | Hành động chưa được phê duyệt/ngoài scope | Không; không suy an toàn |
| **UNDETERMINED** | Chưa đủ bằng chứng xác định tầng/lỗi | Không đưa vào kết luận âm |

Một response `403` vẫn có thể là **EVALUATED_APP_RESPONSE** nếu testcase **đang kiểm tra chính việc từ chối truy cập trái quyền** và đã xác minh middleware ứng dụng xử lý đúng. Nhưng `403` của WAF trong testcase SQL injection **không** chứng minh handler an toàn.

### Bước 6 — Sửa nguyên nhân, không né phòng vệ

- **WAF:** xác minh policy/event, thống nhất môi trường và cửa sổ thử hợp lệ.
- **Rate limit:** ngừng gửi vượt quota, rà soát tổng RPS và lên lịch nhịp thấp hơn được owner chấp thuận.
- **Hạ tầng:** khắc phục DNS/TLS/upstream/health trước khi scan tiếp.
- **Auth/session:** sửa authentication flow, token refresh và quyền test.
- **Finding ứng dụng thật:** triage source/sink, behavior và tạo regression test.
- **Chưa rõ:** giữ needs-investigation; không gắn TP/FP/“an toàn” bằng suy đoán.

### Bước 7 — Chạy lại phần bị ảnh hưởng khi có phép

1. Chọn **route/testcase bị ảnh hưởng**, không mặc nhiên quét lại tất cả.
2. Giữ cùng build/commit, role, fixture và policy để có so sánh hợp lệ.
3. Tôn trọng stop conditions; quan sát error rate, latency và quota.
4. Xác minh response **đúng ứng dụng**, không phải trang chặn chung.
5. Tránh trộn findings từ **hai build hoặc hai cấu hình WAF khác nhau** như một lượt đánh giá duy nhất.

### Bước 8 — Hoàn nguyên và lưu báo cáo

Dọn dữ liệu fixture, job test, phiên và tài khoản theo ROE; bảo vệ log và report bằng redaction/retention. Ghi đầy đủ số testcase không thể kiểm chứng, nguyên nhân, owner, phương án chạy lại và rủi ro chưa được đánh giá.

## 9. Cấu hình ZAP để thu kết quả đáng tin

ZAP có proxy, traditional spider, browser/AJAX crawling, passive scanner, active scanner, context và automation framework. **Tên tùy chọn, cách cấu hình và hành vi phụ thuộc phiên bản ZAP/add-on**. Bài học trình bày nguyên tắc và pseudocode, không giả định có một cờ CLI duy nhất dùng được cho mọi môi trường.

### 9.1. Phạm vi và thứ tự kiểm tra

1. Thiết lập **Context** cho đúng hostname, path và những origin được phép.
2. Loại trừ chức năng gây tác dụng phụ, tài nguyên đối tác hoặc nơi không có quyền.
3. Thiết lập auth/session handling và dấu hiệu logged-in/logged-out, kiểm tra CSRF/nonce động nếu có.
4. Dùng browser flows hoặc khám phá nhẹ **theo ROE** để biết route đã được quan sát.
5. Chạy **passive scanning** trên những message đã thu, không nhầm crawler là hoàn toàn thụ động.
6. Chỉ chạy **active scan** khi có phê duyệt rõ; điều chỉnh threads, request rate, độ sâu, thời gian và phạm vi theo chức năng bản cài hỗ trợ.
7. Thu diagnostics đã redacted, theo dõi 403/429/5xx, health và stop conditions.
8. Xuất report **kèm coverage, log tham chiếu và trạng thái thực thi**, không chỉ danh sách finding.

**Passive scan** phân tích request/response đã có; **crawler** vẫn gửi request; **active scan** chủ động kiểm tra hành vi. Hai hoạt động sau có thể gây tác động nếu ứng dụng có endpoint thay đổi trạng thái.

### 9.2. Những cấu hình cần thống nhất với chủ hệ thống

| Nhóm | Cần xác nhận | Vì sao |
| --- | --- | --- |
| Target/context | Scheme/host/path và origin | Ngăn quét nhầm production/đối tác |
| Authentication | Session/cookie, token, logout detection | Tránh quét trang login thay ứng dụng |
| Rate/concurrency | Tổng request budget, jobs song song | Tránh 429, quá tải hoặc block WAF |
| Timeouts | Client và upstream latency bình thường | Tránh lỗi giả hoặc job treo quá lâu |
| Spider/crawl | Depth, pagination, vùng loại trừ | Giảm request lặp và side effects |
| Active scan | Quyền thử, loại testcase, độ tác động | Bảo vệ dữ liệu và dịch vụ |
| Retry | Chỉ loại request hợp lệ và có idempotency | Tránh gửi lặp thao tác ghi |
| Reports | Redaction, phân quyền, retention | Không lộ credential/PII |
| Stop conditions | Quota, WAF block, health hoặc owner stop | Dừng sớm khi không còn kiểm thử hợp lệ |

**Giảm số request không biến một thao tác nguy hiểm thành vô hại.** Một request xóa dữ liệu hoặc gửi email thật vẫn có thể gây hậu quả, dù chỉ được gửi một lần.

### 9.3. Pseudocode guardrail trong CI

~~~text
approved_scope = load_rules_of_engagement()
baseline = check_authorized_read_only_controls()

if not baseline.valid:
    stop("BASELINE_INVALID")

run = start_zap_jobs_with_approved_scope_and_limits()

for item in observe_redacted_metadata(run):
    finding_source = classify_with_baseline_and_owner_evidence(item)

    if finding_source == "RATE_LIMITED":
        pause_or_stop_per_approved_policy()
        record_gap(item, "RATE_LIMITED")

    if finding_source == "BLOCKED_BY_WAF":
        stop_affected_test_and_notify_owner()
        record_gap(item, "BLOCKED_BY_WAF")

    if finding_source == "INFRA_FAILED":
        stop_if_health_degraded()
        record_gap(item, "INFRA_FAILED")

    if finding_source == "AUTH_OR_SESSION_FAILED":
        stop_flow_and_reinitialize_using_approved_auth_method()
        record_gap(item, "AUTH_OR_SESSION_FAILED")

publish_findings_with_valid_coverage_and_execution_status()
~~~

Đây là **pseudocode**, không phải cú pháp ZAP Automation Framework thực thi ngay. Khi triển khai phải xác nhận cơ chế pause/stop thật sự hoạt động trên phiên bản ZAP đang dùng; logic phân loại không được dựa vào status code đơn lẻ.

### 9.4. Tăng timeout không thay sửa nguyên nhân

Tăng timeout có thể phù hợp nếu API có latency được công bố cao, nhưng nó:

- Không sửa được WAF block hoặc session hết hạn.
- Không xóa rate limit; chỉ làm scanner chờ lâu hơn.
- Có thể kéo dài job khi upstream đang ngừng hoạt động.
- Dễ che số request nhiều quá mức hoặc retry sai.

Trước khi chỉnh timeout, đo baseline latency và tham khảo time budget của proxy/ứng dụng. Luôn có **giới hạn tổng thời gian và tài nguyên**.

## 10. False positive, false negative và tình trạng chưa đánh giá

### 10.1. WAF có thể che một lỗ hổng thật

Giả sử SAST tìm đường từ request input tới một hàm xây SQL động. ZAP kiểm tra endpoint nhưng mọi request trong kịch bản bị WAF chặn trước handler, trả `403`.

Kết luận phù hợp:

- **Finding SAST vẫn cần triage** bằng code review, source/sink và parameterization.
- DAST **chưa quan sát được** phản ứng của handler SQL.
- `403` của WAF **không chứng minh** code không có lỗi.
- Ghi `BLOCKED_BY_WAF`, không gọi đây là true negative của ứng dụng.
- Nếu cần, xác minh bằng unit/integration test với fixture hoặc staging do owner chuẩn bị; không tự né WAF production.

### 10.2. Trang lỗi có thể tạo cảnh báo giả

Scanner nhìn thấy một chuỗi đáng ngờ trong HTML trả về và gắn finding vào `/api/orders`. Tuy nhiên WAF trả **cùng trang lỗi** cho nhiều endpoint và log chứng minh app không nhận request. Khi đó:

- Finding có thể là **FP đối với logic endpoint `/api/orders`**.
- Trang chặn **có thể tự có vấn đề** nếu thực sự lộ secret, stack trace hoặc dữ liệu không phù hợp; vẫn phải review.
- Testcase ứng dụng không có response hợp lệ, nên ghi **NOT_EVALUATED**.

Đừng dùng kết luận này để tắt mọi rule về lỗi hoặc che các finding có bằng chứng khác.

### 10.3. Ma trận chẩn đoán

| Quan sát | Phân loại có thể | Bằng chứng |
| --- | --- | --- |
| 403 trước handler, log WAF block | WAF block, testcase không được đánh giá | Event ID, app trace |
| 403 do user thiếu quyền | Authorization rejection, có thể là kết quả đúng của test authz | Role, auth config và baseline |
| 429 do quota API | Rate-limited | Gateway log/quota contract |
| 503 do deploy/upstream | Infra failure | Health/change log |
| 200 HTML login thay JSON | Auth/session setup failure | Redirect, logged-in signal |
| 500 ở một luồng có bằng chứng exception bảo mật | Finding hoặc bug cần triage | Error/trace đã redacted |
| Không finding khi phần lớn bị WAF chặn | Coverage incomplete | So planned với valid app responses |
| Cảnh báo trên block page thay handler | Có thể FP cho endpoint | Tầng trả response và ngữ nghĩa nội dung |

### 10.4. Trạng thái quét không phải nhãn false positive

**False positive** là một cảnh báo scanner không đúng với ground truth và hợp đồng phát hiện. **WAF_BLOCKED**, **RATE_LIMITED**, **INFRA_FAILED** và **SCAN_FAILED** là trạng thái **thực thi/bao phủ**, không phải FP.

~~~text
wrong:
  blocked_test -> true_negative
  rate_limited_test -> false_positive
  scanner_finished -> no_vulnerabilities

correct:
  blocked_test -> NOT_EVALUATED / COVERAGE_GAP
  rate_limited_test -> NOT_EVALUATED / COVERAGE_GAP
  scanner_finished -> report findings AND scan quality separately
~~~

`NOT_EVALUATED` chỉ có nghĩa chưa đủ bằng chứng đánh giá. Nó không mang giá trị tốt/xấu về an ninh của endpoint. **Risk acceptance** cũng không phải FP: đó là quyết định có thẩm quyền chấp nhận rủi ro đã nhận diện.

## 11. Đo đúng coverage và độ tin cậy

### 11.1. Cùng đơn vị đếm testcase

Giả sử chương trình kiểm thử đã duyệt **100 testcase** cho các route/role cụ thể. Kết quả **minh họa**:

| Trạng thái | Số testcase | Ý nghĩa |
| --- | ---: | --- |
| Đánh giá được app với đúng baseline và điều kiện | 62 | Có dữ liệu để triage findings |
| WAF can thiệp trước handler | 18 | Chưa đánh giá app |
| Bị rate limit | 10 | Cần điều kiện/lịch thử khác |
| Lỗi hạ tầng hoặc timeout | 6 | Test chưa hoàn tất |
| Auth/session không hợp lệ | 4 | Cần sửa setup |
| **Tổng** | **100** | Cùng đơn vị **testcase** |

\[
\text{Valid evaluation coverage} = \frac{62}{100}\times100\% = 62\%.
\]

Các con số **không phải benchmark thực tế**. `62%` chỉ là tỷ lệ testcase hợp lệ trong **tập 100 ca đã lập kế hoạch**, không chứng minh 62% **toàn bộ bề mặt tấn công** được kiểm thử. Nếu không có finding ở 62 ca, báo **“0 findings trong 62 testcase đã đánh giá; 38 testcase chưa đủ điều kiện kết luận”**.

### 11.2. Metrics nên tách riêng

| Metric | Cách đo | Giới hạn |
| --- | --- | --- |
| **Baseline pass rate** | Baseline hợp lệ / baseline dự kiến | Đo readiness của môi trường và auth |
| **Valid evaluation coverage** | Testcase được đánh giá / testcase planned | Không phản ánh toàn bộ bề mặt |
| **WAF-blocked rate** | Testcase có block xác nhận / testcase đã thử | Cần log/owner evidence |
| **Rate-limited rate** | Testcase mất vì quota / testcase đã thử | Không nhất thiết bằng số HTTP 429 |
| **Infrastructure failure rate** | Testcase chưa hoàn tất do hạ tầng / testcase đã thử | Cần gắn cửa sổ thời gian |
| **Auth/session failure rate** | Testcase không đạt precondition / testcase đã thử | Thường là lỗi setup |
| **HTTP error rate** | Responses lỗi / tổng HTTP responses | Mẫu số theo **request**, không phải testcase |
| **Time-to-triage** | Thời gian có bằng chứng để kết luận finding | Không nói toàn app an toàn |

Một testcase có thể gồm nhiều request. Nếu 1 trong 8 request nhận `429` và làm hỏng flow, cần tính **một testcase chưa hoàn tất** và **một response 429** theo hai phép đo khác nhau; không tự đếm 8 vulnerabilities.

### 11.3. Diễn giải số findings theo thời gian

Nếu ban đầu scanner quan sát được API hợp lệ nhưng về sau 429 tăng, số findings mới có thể giảm mạnh vì **không tới được ứng dụng**, không phải do phần mềm đột ngột an toàn hơn.

Hãy so theo từng khoảng thời gian: tỷ lệ 403/429/5xx, latency, logged-in status, tổng lưu lượng, WAF policy/deploy timeline và baseline. Không tăng tải để “thử ngưỡng” trong chương trình DAST thông thường.

## 12. CI/CD quality gate cần kiểm tra môi trường

ZAP kết thúc thành công về mặt tiến trình không đồng nghĩa đã kiểm tra đủ scope. Một pipeline nên tách:

1. **Environment readiness:** build đúng, health và baseline hợp lệ.
2. **Scan execution:** scope, auth, time budget và phương pháp được duyệt.
3. **Valid coverage:** testcase đã đánh giá, lỗi/gap và các route bắt buộc.
4. **Security findings:** TP/FP, severity, trạng thái xử lý và chính sách phát hành.

~~~mermaid
flowchart TD
    A["CI deploy staging đúng build"] --> B["Health + authorized baseline"]
    B --> C{"Baseline pass?"}
    C -->|Không| D["TEST_ENV_FAILED; không coi là no findings"]
    C -->|Có| E["ZAP DAST trong scope và rate budget"]
    E --> F["Thu status, WAF/rate/infra signals và coverage"]
    F --> G{"Có gap quan trọng?"}
    G -->|Có| H["DAST_INCOMPLETE; stop/triage và lập kế hoạch"]
    G -->|Không| I["Triage findings trên app responses"]
    I --> J["Áp dụng finding policy + lưu evidence"]
    D --> K["Owner sửa môi trường"]
    H --> K
~~~

### 12.1. Policy minh họa, không phải cú pháp ZAP

~~~yaml
# Mẫu quality gate khái niệm. Không nạp trực tiếp vào ZAP.
dast_quality_gate:
  target_environment: "authorized-staging"
  require_valid_baseline: true
  allowed_operations: "reviewed test cases only"
  fail_on_out_of_scope_request: true
  stop_on_confirmed_waf_block: true
  stop_on_rate_limit_per_roe: true
  minimum_valid_case_coverage_percent: 90
  require_owner_review_for_coverage_gaps: true
  separate_findings_from_execution_errors: true
  store_redacted_request_metadata: true
~~~

Ngưỡng `90%` chỉ **giả định để minh họa**. Một testcase liên quan thanh toán hoặc phân quyền chưa đánh giá có thể quan trọng hơn hàng trăm testcase đọc. Gate thực tế cần tính **critical paths** và quyền phê duyệt ngoại lệ.

### 12.2. Trạng thái đề xuất của pipeline

| Trạng thái | Ý nghĩa | Việc tiếp theo |
| --- | --- | --- |
| **DAST_COMPLETED** | Các testcase bắt buộc đã đánh giá đủ | Triage findings |
| **DAST_COMPLETED_WITH_GAPS** | Một số gap được ghi và chính sách cho phép xử lý | Owner, hạn chạy lại, chấp thuận |
| **DAST_BLOCKED_BY_WAF** | WAF ngăn testcase quan trọng | Phối hợp owner, không suy an toàn |
| **DAST_RATE_LIMITED** | Quota ngăn hoàn thành | Tạm dừng, lên lịch hợp lệ |
| **DAST_INFRA_FAILED** | Network/proxy/upstream chưa sẵn sàng | Khôi phục môi trường và baseline |
| **DAST_AUTH_FAILED** | Session/login/token sai | Sửa setup |
| **DAST_NOT_EXECUTED** | Không có quyền hoặc ngoài scope | Ghi lý do, không suy findings = 0 |

**Chất lượng scan** và **rủi ro/finding** phải là hai chiều trạng thái. Một DAST_COMPLETED vẫn có thể có finding nghiêm trọng; DAST_BLOCKED_BY_WAF vẫn có thể có một số finding hợp lệ ở những route khác nhưng chưa đủ đánh giá toàn app.

### 12.3. Những nguyên nhân làm pipeline “xanh giả”

- Script chỉ đọc exit code 0 và số findings.
- 403 do WAF được tính là endpoint đã kiểm tra authorization.
- Scan bị redirect login nhưng vẫn tổng hợp 0 findings.
- 429 và retry tự động làm giảm coverage, tăng tải.
- Crawler lặp vòng login/challenge.
- Report trộn kết quả từ build và policy WAF khác nhau.
- Job bỏ qua errors vượt ngưỡng rồi vẫn báo PASSED mà không công bố gap.

Để diễn giải kết quả bảo mật, **quality gate về thực thi/coverage là điều kiện tiên quyết**, không phải metadata trang trí.

## 13. SAST và DAST hỗ trợ nhau khi WAF cản kiểm thử

SAST phân tích source code/configuration và thường **không bị ảnh hưởng trực tiếp bởi response WAF**, nhưng không chứng minh ứng dụng deploy chạy đúng hay WAF thực sự bảo vệ tất cả route.

| Câu hỏi | SAST: Semgrep/CodeQL/review | DAST: ZAP/browser/integration |
| --- | --- | --- |
| Input có tới SQL/command/template sink? | Theo source–sink nếu model có phạm vi phù hợp | Quan sát behavior khi request tới handler |
| Có secret hard-coded, weak crypto? | Có thể tìm trong mã được quét | Không nhất thiết biểu hiện qua HTTP |
| Cookie/session/HTTP headers đúng ở runtime? | Review cấu hình | Quan sát thực tế |
| WAF đã chặn một request? | Không chứng minh chỉ từ source app | Response + edge/WAF event |
| Rate limit có được thực thi? | Xem code/config nếu thuộc repo | Quota/response và logs trong scope |
| WAF chặn probe nhưng code có lỗi? | Vẫn có thể có finding cần sửa | Kết quả bị hạn chế; cần phương án hợp lệ |
| Scan có bao phủ đủ? | Kiểm tra parse/extract/query scope | Kiểm tra route/flow/response thực |

WAF có thể giảm một phần rủi ro nhưng **không thay việc sửa lỗ hổng mã đã xác minh**. Ngược lại, sửa code không cho phép bỏ qua kiểm tra auth/session, rate limit hoặc edge policy khi vận hành.

### 13.1. Phân công phản hồi

- **AppSec:** triage findings, ghi TP/FP/FN và giới hạn DAST; cập nhật SAST rule khi có bằng chứng.
- **WAF/gateway owner:** xác nhận request event, policy change và điều kiện kiểm thử được phép.
- **Backend owner:** xác minh route, auth, side effects, health và integration test.
- **CI owner:** sửa quality gate, redaction, retry/stop rules và lưu bằng chứng.

Không giản lược thành “WAF chặn thì xóa finding” hoặc “DAST lỗi thì tắt WAF”.

## 14. Hồ sơ điều tra và báo cáo có thể truy vết

### 14.1. Mẫu case redacted

~~~yaml
# Hồ sơ giả định để học. Không phải cấu hình ZAP.
diagnostic_case:
  id: "DAST-CONFIG-008"
  app: "orders-api"
  environment: "authorized-staging"
  source_commit: "abc1234"
  scanner: "ZAP"
  scanner_version: "<actual version>"
  user_role: "read-only-test"
  route_pattern: "GET /api/orders"
  observed_response:
    status: 429
    content_type: "application/json"
    request_id_ref: "REDACTED-REQUEST-ID"
    retry_after: "provided by server; raw value omitted"
  baseline:
    status: "VALID_AT_START"
    expected_contract: "HTTP 200 + fixture JSON"
  evidence:
    - "REDACTED-GATEWAY-LOG-REF"
    - "REDACTED-SCAN-RUN-REF"
  suspected_layer: "gateway rate limiter"
  verified_by: "API owner + gateway owner"
  verdict: "RATE_LIMITED_NOT_EVALUATED"
  next_step: "owner-approved low-rate rerun on staging"
  owner: "AppSec + API operations"
~~~

Mọi giá trị đều **giả định**. Trong trường hợp thật, `verified_by` chỉ được điền sau khi owner xác nhận; nếu chưa đủ căn cứ, ghi **SUSPECTED/UNDETERMINED**. Đừng đưa cookie, token, payload hoặc PII vào YAML/báo cáo công khai.

### 14.2. Scan summary minh họa

~~~text
DAST run: run-2026-12-example
Target: authorized staging, commit abc1234
Planned test cases: 100
Evaluated app cases: 62
Blocked by WAF: 18 (confirmed by owner)
Rate-limited: 10 (gateway quota confirmed)
Infrastructure failures: 6
Auth/session invalid: 4
Security findings: <report separately on evaluated cases>
Scan quality verdict: DAST_INCOMPLETE
Owner action: stabilize and authorize rerun of affected cases
Unresolved risk: untested endpoints remain unknown
~~~

Không lấy số 403 scanner nhìn thấy làm số WAF block khi chưa phân biệt authorization. Và không ghi “0 vulnerabilities” khi còn 38 testcase chưa đánh giá.

## 15. Bài tập thực hành

### Tình huống A — 403 có phải WAF?

ZAP nhận `403` tại `GET /api/admin/reports` với tài khoản role thường. Log app cho thấy middleware authorization từ chối đúng policy; WAF không có event block tương ứng.

**Yêu cầu:** phân loại response và kết quả test.

**Gợi ý:** đây là **authorization rejection**. Nếu testcase kiểm tra quyền user thường không xem được báo cáo, có thể đánh giá hành vi từ chối. Nếu testcase cần quét nội dung báo cáo dưới role admin, session/role hiện tại **không hợp lệ cho mục tiêu đó**, phải ghi gap thay vì WAF block.

### Tình huống B — 429 khi chạy bốn runner

Mỗi job dùng hai threads nhưng bốn runner dùng chung API key test; sau vài phút xuất hiện `429` và `Retry-After`.

**Yêu cầu:** vì sao giảm thread một runner chưa đủ?

**Gợi ý:** quota có thể tính **tổng lưu lượng** theo API key, kể cả browser requests và retry. Phối hợp owner để dừng/giảm concurrency tổng hoặc lên lịch theo ngân sách đã duyệt; không xoay key/IP để vượt quota.

### Tình huống C — 502 trên mọi endpoint

Staging vừa deploy. Baseline public và API cùng nhận 502; gateway log cho biết upstream unhealthy.

**Yêu cầu:** có nên tiếp tục active scan và kết luận finding=0?

**Gợi ý:** không. Báo **DAST_INFRA_FAILED**, dừng scan, sửa upstream và kiểm tra lại baseline. 502 không cho phép kết luận mã ứng dụng an toàn.

### Tình huống D — Trang WAF bị nhầm thành response endpoint

Scanner phát hiện chuỗi phản chiếu trong HTML trả ở `/api/search`. Nhưng cùng template xuất hiện ở 20 API khác, WAF log ghi `block`, app không nhận request.

**Yêu cầu:** có thể kết luận search endpoint có lỗi không?

**Gợi ý:** chưa. Response được phân tích là **trang chặn**, không phải handler search. Xem trang chặn tự có vấn đề gì không; với search endpoint ghi **NOT_EVALUATED_WAF**, không suppress finding SAST có bằng chứng riêng.

### Tình huống E — 200 nhưng là trang login

Sau 15 phút quét, tất cả API paths vẫn nhận HTTP 200 nhưng body là HTML “Please sign in” thay vì JSON; cookie test hết hạn.

**Yêu cầu:** trạng thái nào phù hợp và coverage tính thế nào?

**Gợi ý:** **AUTH_OR_SESSION_FAILED**. Không tính HTML login là testcase API được đánh giá; sửa logged-in detection/session handling, baseline rồi chạy lại phần bị ảnh hưởng trong phạm vi.

### Tình huống F — SAST finding và WAF block

CodeQL phát hiện luồng input tới một API SQL nguy hiểm. ZAP không tái hiện vì mọi request liên quan bị WAF chặn.

**Yêu cầu:** có thể suppress finding SAST vì “DAST pass” không?

**Gợi ý:** không. DAST **chưa đánh giá được** code path. Cần review code, unit/integration tests hoặc môi trường test do owner chuẩn bị; nếu lỗi mã thật thì sửa nguyên nhân gốc.

### Tình huống G — Sai đơn vị coverage

Report ghi “1.000 requests, 700 HTTP 200 nên coverage 70%”. Nhưng nhiều request gọi cùng endpoint, có cache/login redirects; planned scope gồm 80 testcase.

**Yêu cầu:** tỷ lệ 70% có hợp lệ không?

**Gợi ý:** không. Đếm **testcase được đánh giá hợp lệ** trên 80 case theo role, path, điều kiện và expected behavior; báo request-level errors riêng. Một response 200 không tự tương đương một testcase đạt.

### Tình huống H — Staging và production khác chính sách WAF

DAST trên staging được cấp quyền để kiểm tra logic backend, còn production áp dụng WAF policy chặt hơn. Một thành viên nói “staging chạy được nên đã chứng minh WAF production bảo vệ đầy đủ”.

**Yêu cầu:** nhận định sai ở đâu?

**Gợi ý:** staging với policy khác **không kiểm chứng** production WAF. Báo rõ khác biệt cấu hình, tách kiểm thử ứng dụng và đánh giá edge policy; mọi thử nghiệm production cần ROE riêng, không tự active scan ngoài scope.

## 16. Checklist trước khi chốt kết quả DAST

### Phạm vi, môi trường và baseline

- [ ] Có ROE cho target/origin, thời gian, phương pháp, tải và tài khoản.
- [ ] Build/commit, WAF/gateway policy và môi trường thử đã được ghi nhận.
- [ ] Baseline public và sau đăng nhập đạt với đúng schema, role, fixture.
- [ ] Scanner không nhầm HTML login, SPA fallback, cache với response API.
- [ ] DNS/TLS, upstream/health và timeout được xem xét an toàn.

### Phát hiện WAF, quota và lỗi

- [ ] Mã HTTP được đọc cùng response shape, redirect, timing, correlation ID.
- [ ] WAF block có log/event/owner evidence, không chỉ một mã 403.
- [ ] Rate limit có bằng chứng quota và scope; tuân thủ Retry-After/ROE.
- [ ] Đã tính tổng lưu lượng nhiều runner, browser, login và retry.
- [ ] 502/503/504, timeout, auth và CSRF/nonce failures được phân biệt.
- [ ] Có điều kiện dừng; không retry vô hạn, né policy hoặc gửi ngoài scope.

### Kết quả, độ bao phủ và phối hợp

- [ ] Mỗi testcase có trạng thái EVALUATED, WAF_BLOCKED, RATE_LIMITED, INFRA_FAILED, AUTH_FAILED hoặc NOT_EXECUTED phù hợp.
- [ ] Có planned scope, observed valid scope, missing cases và owner của gap.
- [ ] Phân biệt finding TP/FP/FN với lỗi scanner và coverage gap.
- [ ] Không xem 0 findings là “app an toàn” nếu nhiều case chưa đánh giá.
- [ ] Chạy lại những phần cần thiết với cùng build/policy, chỉ khi được phê duyệt.
- [ ] Có đối chiếu SAST Semgrep/CodeQL khi DAST không tới code path.
- [ ] Report và log đã redacted, phân quyền và retention đúng policy.
- [ ] Test fixtures, tài khoản và mọi side effects đã được hoàn nguyên.

## Ghi nhớ

**DAST chỉ đáng tin khi scanner quan sát được hành vi ứng dụng trong điều kiện kiểm thử hợp lệ.** Phản hồi WAF, rate limit và lỗi hạ tầng có thể gây false negative, false positive hoặc làm độ bao phủ trông tốt hơn thực tế. Hãy bắt đầu từ **baseline đúng build và role/session**, đọc **status + response shape + thời gian + correlation ID + log phù hợp**, rồi phân loại rõ **đã đánh giá**, **bị WAF chặn**, **bị giới hạn tốc độ**, **lỗi hạ tầng**, **lỗi phiên** và **chưa thực hiện**. Với ZAP, quản lý phạm vi, nhịp gửi, điều kiện dừng và chứng cứ theo ROE; khi có gap, phối hợp owner hoặc bổ sung SAST/integration test thay vì né phòng vệ. Trong CI/CD, **finding và chất lượng/độ bao phủ scan phải được báo cáo riêng**, để quyết định bảo mật dựa trên bằng chứng chứ không chỉ dựa vào màu xanh của pipeline.
