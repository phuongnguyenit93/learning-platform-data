# Theo dõi lịch sử gửi và chẩn đoán phản hồi HTTP

> **Mô-đun:** `COLLABORATION_BITBUCKET` — cộng tác phát triển trên Bitbucket thông qua workspace, Git repository, phân quyền, branch, pull request và code review; kết hợp merge checks, Bitbucket Pipelines, webhook, runner và bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Webhook  
> **Phạm vi:** **Bitbucket Cloud** repository webhooks. Đường dẫn menu, trạng thái giao diện và giới hạn vận hành được đối chiếu với tài liệu Atlassian Cloud. Không sử dụng REST API webhook *invocations* của Bitbucket Data Center thay cho giao diện lịch sử của Cloud. Các repository, URL và kết quả dưới đây đều là dữ liệu lab minh họa.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích chu trình Bitbucket Cloud gửi webhook và quan hệ giữa **event**, **delivery/request** và **attempt**.
2. Bật **Enable history** cho webhook, tìm **View requests**, làm mới bằng **Load new requests** và đọc **View details**.
3. Phân biệt HTTP **2xx**, **3xx**, **4xx**, **5xx**, **TIMEOUT** và **NETWORK ERROR** theo góc nhìn bên gửi và bên nhận.
4. Hiểu giới hạn phản hồi **10 giây**, chính sách tự gửi lại khi phản hồi **500–599**, và rủi ro trùng xử lý.
5. Tương quan lịch sử Bitbucket với log của endpoint bằng `X-Request-UUID`, `X-Hook-UUID`, `X-Event-Key` và `X-Attempt-Number`.
6. Chẩn đoán sự kiện không xuất hiện, phản hồi xác thực thất bại, reverse proxy, firewall, TLS, payload vượt kích thước và xử lý bất đồng bộ.
7. Xây dựng quy trình giám sát, điều tra sự cố, retry/idempotency và ghi nhận bằng chứng có kiểm soát, không lộ secret.
8. Thực hành với repository và receiver **thử nghiệm** mà không tác động pipeline hoặc dữ liệu production.

## 1. Webhook là gì, và lịch sử gửi giúp trả lời câu hỏi nào?

Webhook là cơ chế **đẩy thông báo theo sự kiện** từ Bitbucket Cloud đến một HTTP endpoint mà repository admin đã cấu hình. Khi có sự kiện khớp với danh sách triggers (ví dụ push, tạo PR, merge PR), Bitbucket gửi một **HTTP POST** chứa payload JSON.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant BB as Bitbucket Cloud
    participant RC as Webhook receiver
    participant Q as Queue / worker
    Dev->>BB: Push commit / merge PR
    BB->>RC: HTTP POST + headers + JSON body
    RC->>RC: Kiểm tra chữ ký & định dạng
    RC->>Q: Ghi việc vào queue bền vững
    RC-->>BB: HTTP 202 Accepted
    Q->>Q: Chạy công việc tốn thời gian
    BB->>BB: Ghi request history / response
```

Bản ghi lịch sử giúp phân biệt các câu hỏi thường bị trộn:

- **Sự kiện có thực sự xảy ra trong repository không?** Ví dụ PR #42 đã được merge?
- **Webhook có đăng ký event đó và đang Active không?**
- **Bitbucket đã cố gửi request chưa?** Có mục trong Request logs không?
- **Mạng đã kết nối đến receiver chưa?** Có HTTP code hay NETWORK ERROR?
- **Receiver có trả lời kịp không?** HTTP 2xx hay TIMEOUT?
- **Nội dung receiver trả về là gì?** Xem response body/headers nếu có.
- **Ứng dụng phía sau đã thực hiện công việc thành công chưa?** Cần kiểm tra **queue, worker và log ứng dụng**, không chỉ HTTP 200.

**Nguyên tắc quan trọng:** HTTP 200/202 chứng minh receiver đã phản hồi ở mức giao thức theo thiết kế, **không tự chứng minh** CI đã chạy, Jira đã cập nhật, thông báo đã gửi hoặc deployment đã thành công.

## 2. Phân biệt event, request và attempt

Ba khái niệm này cần được đọc riêng để tránh đếm sai và để điều tra lỗi.

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Event** | Thay đổi xảy ra trong Bitbucket và khớp trigger | `pullrequest:fulfilled` sau merge |
| **Webhook** | Cấu hình subscription gồm URL, triggers, secret và trạng thái | `Notify CI Service` |
| **Delivery/request** | Thông báo mà Bitbucket cố chuyển tới URL cho event | POST payload về PR #42 |
| **Attempt** | Một lượt gửi của cùng yêu cầu, gồm lần đầu và các lần thử lại | Attempt 1 trả 503, attempt 2 trả 200 |
| **Response** | HTTP status, headers và body mà server đích trả | `202 Accepted` |
| **Downstream job** | Việc receiver thực hiện sau nhận event | Đưa job kiểm thử vào queue |

```text
Event: PR #42 merged
    |
    +-- Webhook A: Notify CI
    |      Request UUID: request-abc
    |        Attempt 1: HTTP 503
    |        Attempt 2: HTTP 202
    |
    +-- Webhook B: Notify Chat
           Request UUID: request-xyz
             Attempt 1: HTTP 200
```

**Ví dụ này là luồng giả định**, không phải UUID thật. Một event có thể kích hoạt nhiều webhook subscriptions; một subscription có thể có nhiều attempts cho cùng event. Vì vậy:

- **Hai dòng HTTP trong log không nhất thiết là hai event Git khác nhau.**
- Cùng một event có thể được gửi lại; receiver cần **idempotency**.
- Không dùng `X-Attempt-Number` một mình làm event ID vì nhiều event khác nhau đều có attempt 1.

## 3. Điều kiện tiên quyết và quyền truy cập

### 3.1. Cần những gì?

- Repository Bitbucket Cloud có quyền quản trị phù hợp, ví dụ `acme-engineering/checkout-api-training`.
- Một webhook đã cấu hình, ví dụ `Notify CI (lab)` trỏ tới `https://receiver.example.org/bitbucket/events`.
- Quyền cấu hình/quan sát Webhooks (trong UI, **repository admin** thường là vai trò tạo và quản trị webhook).
- Endpoint HTTPS **thực sự tiếp nhận được yêu cầu từ Bitbucket Cloud**, do nhóm được phép vận hành.
- Khả năng xem access logs/reverse proxy logs/application logs của receiver để đối chiếu.
- Event thử nghiệm được phép tạo như push commit lên nhánh **lab** hoặc mở PR lab.
- Nếu dùng webhook secret, receiver đã biết secret một cách an toàn; không lưu secret trong repository hoặc gửi lên tài liệu.

### 3.2. Phân quyền không được suy diễn

Quyền **Read** repository giúp đọc mã nhưng không mặc nhiên cho phép thay Webhooks. Quyền push branch không bảo đảm xem request history hoặc secret. Nếu giao diện Webhooks không xuất hiện, kiểm tra vai trò với repository admin thay vì yêu cầu cấp **workspace Admin** rộng hơn mức cần thiết.

### 3.3. Các khái niệm không nên dùng sai

| Thuật ngữ | Cần hiểu |
| --- | --- |
| `URL` | Endpoint nhận POST từ Bitbucket, **không** phải URL trang web bất kỳ |
| `Secret` | Khóa dùng kiểm tra HMAC; **không** phải credential gửi ngược lại Bitbucket |
| `Active` | Subscription đang được bật; không khẳng định endpoint khỏe |
| `Triggers` | Danh sách event keys đã đăng ký; không mặc định mọi sự kiện |
| `Request history` | Lịch sử gửi ở Bitbucket, không thay thế log receiver |
| `Test endpoint` | Receiver thử nghiệm do nhóm kiểm soát; không nên dùng URL công khai dễ lộ payload |

## 4. Mở và bật lịch sử gửi webhook

Theo tài liệu chính thức **Troubleshoot webhooks** của Atlassian, đường dẫn chủ yếu là:

1. Đăng nhập Bitbucket Cloud và chọn repository đúng.
2. Bên cạnh tên repository, mở **More actions (…) → Settings** hoặc **Repository settings** theo giao diện.
3. Dưới **Workflow**, chọn **Webhooks**.
4. Xác định webhook cần điều tra dựa vào **Title**, URL đích và triggers.
5. Trong phần thao tác của webhook đó, chọn **View requests**.
6. Nếu thấy **Enable history**, chọn để bắt đầu ghi request logs.
7. Tạo event thử nghiệm **sau khi** bật lịch sử, ví dụ push commit lên branch lab.
8. Trở lại trang log và chọn **Load new requests** nếu các mục mới chưa xuất hiện.
9. Chọn **View details** ở một mục log để đọc request/response và các lượt gửi.

**Điểm dễ bỏ sót:** lịch sử **mặc định có thể đang tắt**. Theo Atlassian, **sau khi chọn Enable history, Bitbucket mới bắt đầu ghi các request mới**. Không kỳ vọng thao tác bật history sẽ truy hồi các request đã gửi từ nhiều tuần trước.

### Nên ghi nhận gì khi mới mở trang?

| Trường trong Request logs | Ý nghĩa |
| --- | --- |
| **Events** | Loại event kích hoạt webhook |
| **Request time** | Thời điểm event/request được ghi nhận |
| **Status** | HTTP status hoặc trạng thái lỗi của lần gửi |
| **View details** | Mở request payload, headers, response và attempts |
| **Load new requests** | Làm mới danh sách để xem request vừa phát sinh |

Tên nhãn có thể đổi theo giao diện, nhưng logic chẩn đoán là như nhau. Đừng nhầm **View requests** với trang **Manage webhook** chỉ để sửa URL/triggers.

Nguồn: <https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/>.

## 5. Đọc Request details theo trình tự

Một log có `Status=500` hoặc `TIMEOUT` chỉ mới là dấu hiệu ban đầu. **View details** giúp xác định phía phát request, server nhận, payload và nguyên nhân.

### 5.1. Bước kiểm tra nên theo thứ tự

1. **Webhook nào?** Xem URL, subscription và `X-Hook-UUID`.
2. **Event nào?** Xem `X-Event-Key`, thời điểm, repository và đối tượng thay đổi trong JSON.
3. **Request nào?** Ghi `X-Request-UUID` để correlate với receiver.
4. **Attempt thứ mấy?** Ghi `X-Attempt-Number`, số lần gửi trong trang details.
5. **Phía gửi có nhận HTTP response không?** Xem Status HTTP/TIMEOUT/NETWORK ERROR.
6. **Receiver trả header/body gì?** Nếu server có phản hồi, xem Response headers và Response body.
7. **Receiver log gì tương ứng?** Tìm request ID, event key và thời gian.
8. **Công việc downstream ra sao?** Kiểm tra queue, worker, pipeline và nơi đến cuối cùng.
9. **Có trùng xử lý không?** So payload, event object ID, request UUID và các attempts.

### 5.2. Những tab thường thấy

Theo Atlassian, Request details có thể hiển thị:

- **Request Headers:** các header Bitbucket gửi.
- **Request Body:** JSON payload của event.
- **Response Headers:** các header từ receiver.
- **Response Body:** nội dung receiver trả.
- **Request attempts:** các lần Bitbucket thử gửi; có thể xem chi tiết từng attempt.

Nếu server **không trả được response** do lỗi mạng/timeout, **Response Headers** hoặc **Response Body** có thể không hiện. Đây không phải bằng chứng rằng Bitbucket không gửi; cần đối chiếu request attempt và access/network logs.

### 5.3. Các trường có ích trong payload

| Trường JSON minh họa | Công dụng |
| --- | --- |
| `repository.full_name` | Xác nhận repository nào phát sự kiện |
| `actor` | Tài khoản liên quan đến event |
| `push.changes` | Chi tiết ref/commit trong `repo:push` |
| `pullrequest.id` | PR ID liên quan trong sự kiện pull request |
| `pullrequest.state` | Trạng thái PR nếu event cung cấp |
| `pullrequest.links.html.href` | Mở PR đúng repository |
| `date` hoặc metadata khác | Chỉ dùng nếu thực sự có trong payload loại event cụ thể |

Không giả định **mọi event có cùng cấu trúc JSON**. `repo:push` và `pullrequest:fulfilled` có schema khác; tham khảo [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/) trước khi viết receiver.

## 6. Các HTTP headers cần dùng để tương quan log

Theo tài liệu Bitbucket Cloud **Event payloads**, tất cả yêu cầu sự kiện có các header quan trọng:

| Header | Giá trị/ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `X-Event-Key` | Loại event, ví dụ `repo:push` | Chọn handler phù hợp |
| `X-Hook-UUID` | UUID của webhook subscription | Xác định cấu hình đã gửi |
| `X-Request-UUID` | UUID request | Correlate các log ở hai phía |
| `X-Attempt-Number` | Số lần Bitbucket đã thử gửi payload | Phân biệt lần đầu và resend |
| `X-Hub-Signature` | `sha256=<hex>` khi có webhook secret | Kiểm tra HMAC trên raw body |
| `Content-Type` | Thường là kiểu JSON | Xác minh parser/request handling |

**`X-Hub-Signature` chỉ có ý nghĩa khi webhook cấu hình secret phù hợp.** Trong thực tế có thể có header bổ sung; không viết receiver dựa trên việc chỉ tồn tại đúng năm header.

### Ví dụ request đã lược bỏ dữ liệu thật

```http
POST /bitbucket/events HTTP/1.1
Host: receiver.example.org
Content-Type: application/json
X-Event-Key: pullrequest:fulfilled
X-Hook-UUID: {lab-hook-uuid}
X-Request-UUID: lab-request-uuid
X-Attempt-Number: 1
X-Hub-Signature: sha256=<hmac-hex-redacted>

{"repository":{"full_name":"acme-engineering/checkout-api-training"},
 "pullrequest":{"id":42,"state":"MERGED"}}
```

Payload trên chỉ minh họa các trường chính, **không phải bản JSON đầy đủ** của event thật và không có HMAC hợp lệ. Khi test chữ ký, cần dùng payload raw thực được Bitbucket gửi; không lấy lại JSON đã được format lại như ví dụ này.

### Vì sao không chỉ dùng timestamp?

Nhiều webhook có thể đến trong một giây; reverse proxy, queue và log aggregation có thể trễ hoặc khác múi giờ. Để truy vết, ưu tiên **request UUID + hook UUID + event key + thời gian**. Nếu receiver lưu request ID của mình, ghi mapping với `X-Request-UUID` trong access/app log để tìm cùng một giao dịch.

## 7. Diễn giải HTTP status theo góc nhìn người nhận

**Status trong Request logs** là kết quả giao tiếp HTTP mà Bitbucket quan sát. Nó không diễn giải thay toàn bộ nghiệp vụ ứng dụng.

| Mã/trạng thái | Nghĩa ở mức HTTP | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- | --- |
| `200 OK` | Receiver chấp nhận/xử lý thành công theo contract | Endpoint xử lý đồng bộ hoặc xác nhận nhận | Kiểm tra downstream nếu có |
| `201 Created` | Resource đã được tạo | Endpoint thiết kế trả 201 | Kiểm tra ứng dụng có thật sự tạo đúng resource |
| `202 Accepted` | Receiver đã tiếp nhận để xử lý sau | Đưa job vào queue | Kiểm tra queue, worker, dead-letter và retry |
| `204 No Content` | Đã xử lý, không có response body | Receiver chỉ xác nhận | Hợp lệ nếu contract của receiver cho phép |
| `301/302/307/308` | Redirect | Sai đường dẫn, HTTP→HTTPS, login gateway | Cấu hình URL **đích trực tiếp**, không phụ thuộc redirect |
| `400 Bad Request` | Receiver từ chối format/schema | JSON parser, validate sai | So request body và contract event |
| `401 Unauthorized` | Không đủ thông tin xác thực | HMAC sai, auth middleware, secret mismatch | Kiểm tra cơ chế auth và raw-body signature |
| `403 Forbidden` | Receiver từ chối quyền | Firewall/WAF/IP allowlist, ACL, auth policy | Kiểm tra response headers, WAF/ACL, secret |
| `404 Not Found` | URL path không có handler | Sai URL hoặc route/deployment | Kiểm tra đường dẫn, HTTP method, route prefix |
| `405 Method Not Allowed` | Endpoint không cho POST | Nhầm handler chỉ hỗ trợ GET | Cho phép POST đúng route |
| `413 Payload Too Large` | Receiver/proxy không chấp nhận body lớn | Giới hạn body ở proxy/framework | So payload size, nâng đúng ngưỡng đã duyệt |
| `415 Unsupported Media Type` | Receiver không nhận Content-Type | Parser cấu hình sai | Kiểm tra content-type JSON và middleware |
| `429 Too Many Requests` | Receiver rate-limit | Quá tải/quota | Tự thiết kế backpressure; không kỳ vọng Bitbucket retry như 5xx |
| `500 Internal Server Error` | Exception trong receiver | Bug parser/handler/DB | Tìm trace lỗi ở app log |
| `502 Bad Gateway` | Proxy không có phản hồi hợp lệ từ upstream | Backend chết/reset hoặc proxy cấu hình sai | Kiểm tra proxy + upstream |
| `503 Service Unavailable` | Dịch vụ tạm không phục vụ | Quá tải, maintenance hoặc proxy/network | Kiểm tra health, firewall, upstream |
| `504 Gateway Timeout` | Proxy đợi upstream quá lâu | Worker/DB quá chậm | Tách nhận request và xử lý nền |
| **TIMEOUT** | Bitbucket không nhận response đúng hạn | Chậm quá 10 giây, kết nối bị treo | Đo thời gian, tối ưu ack/queue |
| **NETWORK ERROR** | Không thiết lập được kết nối phù hợp | DNS, TLS, firewall, cổng hoặc mạng | Kiểm tra endpoint công khai và network logs |

**Các mã 2xx thường được coi là receiver đã chấp nhận HTTP request**; Bitbucket không xác minh tác vụ kinh doanh đã hoàn tất. Ngược lại, `500` không chứng minh chưa có side effect: có thể job đã được ghi queue nhưng response lỗi — vì vậy cần **idempotency**.

**Đừng giả định mọi mã không phải 2xx đều được Bitbucket tự thử lại.** Chính sách retry được Atlassian mô tả rõ cho **HTTP 500–599**; các lỗi khác cần kiểm tra và thiết kế khắc phục thích hợp.

## 8. Chính sách timeout và tự gửi lại của Bitbucket Cloud

Đây là phần quan trọng khi đọc một event có nhiều attempts.

### 8.1. Giới hạn phản hồi 10 giây

Theo Atlassian, nếu Bitbucket **không nhận response sau 10 giây**, request sẽ được coi là **timeout**. Trong **Request details**, response status cho client timeout có thể hiển thị **`-1`**.

Ví dụ:

```text
11:00:00 Bitbucket gửi POST
11:00:00 Receiver xác thực HMAC
11:00:01 Receiver gọi dịch vụ phân tích mất 14 giây
11:00:10 Bitbucket không nhận response -> TIMEOUT
11:00:15 Receiver ghi DB xong, trả 200 quá muộn
```

Receiver có thể đã xử lý thành công **sau khi bên gửi timeout**. Vì thế, “TIMEOUT” không đủ để kết luận “event bị mất”, và việc thử lại thủ công có thể khiến xử lý trùng.

### 8.2. Retry cho HTTP 5xx

Theo hướng dẫn Troubleshoot webhooks, nếu **HTTP response status thuộc 500–599**, Bitbucket **tự gửi lại tối đa hai lần** sau lần đầu (tổng cộng **tối đa ba attempts** cho trường hợp này).

```mermaid
flowchart TD
    A["POST attempt #1"] --> S{"HTTP response?"}
    S -- "2xx" --> OK["Không cần retry 5xx"]
    S -- "500-599" --> B["POST attempt #2"]
    B --> T{"HTTP response?"}
    T -- "2xx" --> OK
    T -- "500-599" --> C["POST attempt #3"]
    C --> U{"HTTP response?"}
    U -- "2xx" --> OK
    U -- "500-599" --> FAIL["Hết số retry tự động được mô tả"]
    S -- "4xx/3xx/TIMEOUT/NETWORK ERROR" --> OTHER["Điều tra theo loại lỗi; không tự suy ra cùng chính sách 5xx"]
```

**Không suy đoán lịch retry chính xác theo từng giây** từ ví dụ. Kiểm tra **Request attempts** và timestamp trong lịch sử. Nếu thấy **hai** attempts, không phải chắc chắn Bitbucket gửi hai event nghiệp vụ khác nhau.

### 8.3. X-Attempt-Number dùng ra sao?

Header `X-Attempt-Number` cho biết thứ tự attempt. Ví dụ log server:

```text
2026-12-15T08:00:00Z request_uuid=abc event=repo:push hook=hook-1 attempt=1 status=503
2026-12-15T08:00:05Z request_uuid=abc event=repo:push hook=hook-1 attempt=2 status=202
```

**Chỉ là log minh họa**. Trong thực tế cần quan sát giá trị request UUID của Bitbucket, vì format và cách gắn request ID ở receiver có thể khác. Dù mọi attempt có cùng hay khác một số trường log, vẫn nên dùng **hook + request + payload object ID/event** để xây khóa idempotency, không chỉ tin vào số thứ tự attempt.

### 8.4. Khi nào trả 200, khi nào 202?

- **`200 OK`:** phù hợp nếu endpoint xử lý nhanh và đã hoàn thành hợp đồng xử lý của nó.
- **`202 Accepted`:** phù hợp khi endpoint đã **xác thực và ghi công việc vào queue bền vững** để worker xử lý sau.
- **`4xx`:** phù hợp khi request thực sự không hợp lệ hoặc không được xác thực; không trả 200 giả để che lỗi.
- **`5xx`:** phù hợp với sự cố tạm thời làm endpoint không thể tiếp nhận an toàn; hiểu rằng Bitbucket có thể gửi lại.

**Không trả 202 trước khi queue bền vững đã nhận việc.** Nếu receiver chỉ lưu vào bộ nhớ tiến trình rồi crash, Bitbucket vẫn có thể thấy “Accepted” trong khi tác vụ bị mất.

## 9. Thiết kế receiver phản hồi nhanh nhưng không mất sự kiện

Mô hình tốt tách **delivery acknowledgment** khỏi **business processing**:

```mermaid
flowchart TD
    IN["Nhận POST webhook"] --> MAX["Kiểm tra body size và Content-Type"]
    MAX --> HMAC["Xác minh X-Hub-Signature trên raw body"]
    HMAC --> VALID{"Hợp lệ?"}
    VALID -- "Không" --> REJ["HTTP 400/401"]
    VALID -- "Có" --> ID["Đọc X-Request-UUID / event / object key"]
    ID --> DEDUP["Kiểm tra idempotency key"]
    DEDUP --> QUEUE{"Ghi queue bền vững thành công?"}
    QUEUE -- "Không" --> ERR["HTTP 5xx để bên gửi có thể thử lại"]
    QUEUE -- "Có" --> ACK["HTTP 202 trước 10 giây"]
    ACK --> WORK["Worker xử lý, retry nội bộ, ghi audit"]
```

Một receiver production cần quyết định rõ **đơn vị idempotency**: ví dụ webhook subscription UUID + request UUID (nếu có tính ổn định phù hợp) kết hợp event key và đối tượng nghiệp vụ. Nếu nhận cùng event ở hai subscriptions khác nhau mà chỉ muốn chạy downstream một lần, khóa có thể dựa trên **đối tượng + hành động + version/commit**; phải cân nhắc rằng hai event update hợp lệ có thể có cùng PR ID nhưng khác nội dung.

### 9.1. Pseudocode xử lý (không phải server hoàn chỉnh)

```javascript
async function handleBitbucketWebhook(request) {
  const rawBody = request.rawBody;     // Buffer nguyên bản, chưa JSON parse/reformat
  const signature = request.headers["x-hub-signature"];
  const event = request.headers["x-event-key"];
  const requestUuid = request.headers["x-request-uuid"];
  const hookUuid = request.headers["x-hook-uuid"];

  if (!verifyHmac(rawBody, signature, webhookSecret)) {
    return { status: 401, body: "invalid signature" };
  }

  const payload = JSON.parse(rawBody.toString("utf8"));
  const deliveryKey = makeStableKey(hookUuid, requestUuid, event, payload);

  // Atomic insert/uniqueness + durable queue: không chỉ là Set trong RAM.
  const accepted = await durableQueue.enqueueOnce(deliveryKey, {
    event,
    requestUuid,
    payload: redactSensitivePayload(payload)
  });

  if (!accepted && !durableQueue.isAlreadyRecorded(deliveryKey)) {
    return { status: 503, body: "queue unavailable" };
  }

  return { status: 202, body: "accepted" };
}
```

Các hàm `verifyHmac`, `makeStableKey`, `durableQueue` và `redactSensitivePayload` là **khái niệm/pseudocode**; chưa phải mã chạy thật. Việc gọi `enqueueOnce` và kiểm tra trùng phải được thiết kế **atomic**, có lưu trữ bền, nếu không hai requests đồng thời có thể tạo job trùng.

### 9.2. Tách log access, log app và log worker

| Nơi log | Nên có |
| --- | --- |
| Reverse proxy/access | Time, route, HTTP code, latency, X-Request-UUID |
| Receiver | Event key, hook ID, xác thực thành công/thất bại, idempotency result |
| Durable queue | Queue job ID, enqueue time, retry count |
| Worker/CI | Job ID, business object, start/end, kết quả |
| Notification/deployment | Outcome thật, nơi nhận, commit/PR đã xử lý |

Nếu Bitbucket Request log ghi **202**, receiver access log ghi **202**, nhưng queue worker thất bại, đây là **lỗi xử lý nội bộ sau khi nhận**, không phải lỗi giao webhook của Bitbucket.

## 10. Chẩn đoán khi không có bản ghi trong lịch sử

“Không thấy request” có thể có nhiều nguyên nhân; **không** luôn đồng nghĩa Bitbucket bị outage.

### 10.1. Checklist từ ngoài vào trong

1. **Đúng repository?** Kiểm tra tên workspace/repo trong UI.
2. **Webhook có tồn tại và Active?** Webhooks → tìm đúng Title/URL.
3. **Đã đăng ký đúng trigger?** Mặc định webhook mới thường chỉ theo **Repository push**, không tự theo tất cả PR events.
4. **Event có thật sự xảy ra *sau* lúc bật history?** Kiểm tra PR/commit/timestamp.
5. **History đã được Enable trước event chưa?** Nếu chưa, bật rồi kích hoạt một event lab mới.
6. **Đã chọn Load new requests chưa?** Không phụ thuộc hoàn toàn vào danh sách đang mở.
7. **Payload có quá lớn không?** Bitbucket Cloud có giới hạn **256 KB**.
8. **Webhook có phải ở đúng cấp subscription và người dùng có quyền xem?** Repo vs workspace/project khác.
9. **Nếu vẫn không có**, kiểm tra thông báo hệ thống/trạng thái dịch vụ và hỏi admin/Atlassian Support với dữ liệu đã che nhạy cảm.

### 10.2. Giới hạn payload 256 KB

Atlassian công bố payload webhook tối đa **256 KB**. Trong một số trường hợp payload quá lớn, webhook có thể **không được kích hoạt và không có lỗi rõ ràng** trong log — đặc biệt khi commit message hoặc sự kiện push có payload lớn. <https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/>

Vì vậy nếu:

- webhook Active,
- đúng trigger,
- history bật,
- push đã xảy ra,
- không thấy log mới,

hãy xem đặc điểm event và **kích thước payload**. Không tùy tiện chỉnh history để “khôi phục” request không được sinh ra. Nếu lỗi liên quan commit message quá dài, điều chỉnh workflow tạo commit theo quy định nhóm; tránh tự rewrite Git history đã chia sẻ khi chưa được phê duyệt.

### 10.3. Trigger khác event thực tế

| Hành động | Event key tham khảo | Có xảy ra nếu chỉ subscribe repo:push? |
| --- | --- | --- |
| Push commit | `repo:push` | Có |
| Tạo PR | `pullrequest:created` | Không |
| Update PR | `pullrequest:updated` | Không |
| Approve PR | `pullrequest:approved` | Không |
| Merge PR | `pullrequest:fulfilled` | Không |
| Decline PR | `pullrequest:rejected` | Không |

Trên UI, tên event thường hiển thị thân thiện như “Merged” hoặc “Declined”, nhưng `X-Event-Key` dùng tên máy như `pullrequest:fulfilled` và `pullrequest:rejected`. Đừng đoán key theo nhãn hiển thị; đối chiếu trang [Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/).

## 11. Chẩn đoán theo mã HTTP và tầng hệ thống

### 11.1. HTTP 400/415: payload/parser sai

**Triệu chứng:** Request logs có HTTP code; receiver log nói JSON parse failed hoặc unsupported media type.

Kiểm tra:

- Đường dẫn và method có phải POST đúng handler?
- Receiver có đọc raw bytes trước khi parse HMAC không?
- Middleware có tự thay đổi mã hóa body hoặc Content-Type không?
- Handler có nhầm schema `repo:push` với `pullrequest:created`?
- JSON body có được đọc toàn bộ trong giới hạn kích thước được duyệt?

**Không** sửa bằng cách bỏ kiểm tra signature và nhận mọi payload; thay vào đó ghi lỗi parser đã redacted để sửa đúng nguyên nhân.

### 11.2. HTTP 401/403: authentication hoặc access policy

Khả năng:

- Webhook secret trong Bitbucket và receiver đã khác nhau.
- Reverse proxy/API gateway yêu cầu OAuth/Bearer token mà Bitbucket chưa được cấu hình gửi theo phương án hợp lệ.
- WAF/firewall chặn Bitbucket Cloud IPs.
- Route nhận webhook yêu cầu session/cookie như trang web dành cho người dùng.
- Receiver tính HMAC trên JSON đã parse/reformat, không phải raw body.

**Chẩn đoán:** xem Response Headers/Body, reverse proxy/access log và mã lỗi từ auth middleware. Nếu request chưa vào app, kiểm tra gateway/WAF trước. Không cấp quyền rộng hoặc tắt auth/TLS để “test” trên production.

### 11.3. HTTP 404/405: sai route hoặc method

- Webhook URL có path sai hoặc thiếu prefix `/api`/`/webhook`.
- Reverse proxy rewrite path nhầm.
- Endpoint chỉ hỗ trợ GET trong khi Bitbucket gửi POST.
- Deploy mới xóa route cũ nhưng webhook URL chưa cập nhật.

Dùng một request thử **không chứa dữ liệu thật** tới môi trường lab, xác minh endpoint POST được thiết kế đúng. Không dựa vào redirect login vì webhook client không phải trình duyệt người dùng.

### 11.4. HTTP 500/502/503/504: ứng dụng và tầng proxy

- **500:** exception/bug, DB chưa sẵn sàng, schema mismatch.
- **502:** proxy không nhận response hợp lệ từ upstream.
- **503:** dịch vụ unavailable, maintenance, connection/network policy.
- **504:** proxy/upstream không phản hồi trong thời gian chờ.

Với các mã 5xx, Bitbucket có thể thử lại tối đa hai lần. Hãy điều tra cả **attempts** và **idempotency** trước khi replay thủ công, vì attempt đầu tiên có thể đã tạo một số side effect.

### 11.5. TIMEOUT: thiếu phản hồi trong 10 giây

- Đo response time tại load balancer và endpoint.
- Đọc trace theo request UUID để xem nghẽn ở auth, DB, external API hay queue.
- Đưa công việc dài sang queue bền vững và trả 202 sau khi đã ghi việc.
- Không tăng timeout nội bộ lên vài phút rồi hy vọng Bitbucket cũng đợi.
- Kiểm tra receiver đã xử lý xong muộn hay chưa trước khi retry, tránh tác động lặp.

### 11.6. NETWORK ERROR và TLS/DNS

- Tên miền không phân giải công khai từ mạng Bitbucket.
- Endpoint chỉ có private IP hoặc bị chặn inbound từ internet.
- Firewall/security group/ACL không cho kết nối.
- Port HTTPS chưa mở; proxy không forward đúng.
- Chứng chỉ hết hạn, không hợp lệ hoặc chain chưa đầy đủ.
- URL chứa ký tự không hợp lệ hoặc chưa URL encode đúng.

Dùng chứng chỉ TLS hợp lệ từ CA tin cậy. Atlassian có tùy chọn **Skip certificate verification**, nhưng **không khuyến nghị tắt kiểm tra chứng chỉ** vì rủi ro giả mạo server và tấn công man-in-the-middle. <https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/>

### 11.7. Địa chỉ IP nguồn và allowlist

Một số tổ chức yêu cầu allowlist Bitbucket Cloud outbound IPs. **Không dùng IP sao chép từ tài liệu cũ** nếu không xác minh thời điểm và phạm vi; kiểm tra tài liệu chính thức **What are the Bitbucket Cloud IP addresses I should use to configure my corporate firewall?** và lịch cập nhật của Atlassian. Khi lỗi proxy liên quan `X-Squid-Error: ERR_CONNECT_FAIL 110`, điều tra ACL/port và route tới server; đừng tắt toàn bộ firewall.

## 12. Xác minh chữ ký webhook và chẩn đoán sai HMAC

Webhook nên có **Secret** ngẫu nhiên đủ mạnh. Bitbucket Cloud gửi chữ ký `X-Hub-Signature` dạng `sha256=<hex>` theo tài liệu hiện hành; thuật toán được chỉ ra trong giá trị header và có thể thay đổi trong tương lai.

### 12.1. Quy trình xác minh đúng

1. Nhận **raw bytes của request body** trước khi parse/beautify JSON.
2. Đọc `X-Hub-Signature`, xác minh prefix thuật toán được ứng dụng hỗ trợ (hiện là `sha256`).
3. Dùng secret của chính webhook subscription để tính HMAC trên **raw bytes**.
4. So sánh chữ ký nhận được và dự kiến bằng hàm **constant-time**.
5. Từ chối request nếu signature thiếu/không đúng theo chính sách.
6. Sau khi xác thực mới parse JSON và xử lý nghiệp vụ.
7. Ghi log kết quả xác minh, **không** ghi secret hay raw HMAC có thể bị khai thác không cần thiết.

### 12.2. Ví dụ hàm xác minh trong Node.js

```javascript
const { createHmac, timingSafeEqual } = require("node:crypto");

// rawBody là Buffer nguyên bản nhận từ HTTP request.
// secret là giá trị lấy từ secret manager, KHÔNG ghi cứng vào source.
function verifyBitbucketSignature(rawBody, signatureHeader, secret) {
  if (!Buffer.isBuffer(rawBody) || typeof signatureHeader !== "string") {
    return false;
  }
  const match = /^sha256=([0-9a-f]{64})$/i.exec(signatureHeader);
  if (!match || !secret) return false;

  const expected = createHmac("sha256", secret).update(rawBody).digest();
  const supplied = Buffer.from(match[1], "hex");
  return supplied.length === expected.length &&
         timingSafeEqual(supplied, expected);
}
```

Đây là **hàm riêng minh họa** để kiểm tra HMAC, không phải HTTP server hoàn chỉnh. Khi tích hợp vào Express hoặc framework khác, phải cấu hình middleware cho phép lấy **rawBody đúng bytes**; nếu middleware đã parse JSON và rồi `JSON.stringify` lại thì body thay đổi và HMAC sai.

### 12.3. Lý do signature mismatch thường gặp

| Nguyên nhân | Dấu hiệu | Xử lý |
| --- | --- | --- |
| Secret không đồng bộ | HMAC luôn sai sau khi rotate | Cập nhật cả Bitbucket và receiver theo quy trình |
| Body bị parse và serialize lại | Chữ ký sai dù JSON nhìn tương đương | Dùng raw bytes trước parse |
| Dùng sai encoding | Payload Unicode làm HMAC khác | Giữ bytes UTF-8 gốc |
| Đọc nhầm header | Header bị đổi case/đọc sai tên | Header lookup không phân biệt hoa/thường |
| Reverse proxy sửa body | Ký và kiểm tra trên bytes khác nhau | Kiểm tra middleware/proxy và không biến đổi body |
| So sánh chuỗi bình thường | Rủi ro side channel | Dùng `timingSafeEqual`/constant-time |

Không paste webhook secret thật vào tài liệu, issue Jira, PR comment hoặc công cụ kiểm tra payload công khai.

## 13. Quy trình điều tra một sự cố webhook từ đầu đến cuối

Giả sử nhóm dùng webhook `Notify Release Service` khi merge PR.

### 13.1. Tình huống giả định

```text
Repository: acme-engineering/checkout-api-training
Webhook title: Notify Release Service
Endpoint: https://receiver.example.org/bitbucket/events
Trigger: Pull request merged (pullrequest:fulfilled)

PR #42 đã MERGED lúc 09:00 UTC.
Hệ thống release chưa tạo job tương ứng.
```

**Không kết luận ngay “Bitbucket không gửi”.** Điều tra theo thứ tự:

1. Mở PR #42 xác nhận MERGED thực sự, repository/nhánh chính xác.
2. Vào Repository settings → Webhooks, kiểm tra đúng subscription, Active, trigger.
3. View requests; xác định history có được bật **trước** 09:00 UTC không.
4. Load new requests; lọc/tìm event quanh thời gian đó.
5. Mở View details, ghi event key, request UUID, hook UUID và status.
6. Nếu status `503`, xem số attempts và kết quả từng lượt.
7. Tìm access logs của receiver bằng request UUID và thời gian tương ứng.
8. Nếu receiver đã trả `202`, tìm queue job, worker job và lý do không tạo release.
9. Nếu hoàn toàn không có log: kiểm tra event subscription, kích thước payload, quyền/network và hỏi admin.
10. Khắc phục lỗi tại đúng tầng, thử lại trong lab, ghi lại bằng chứng để đóng incident.

### 13.2. Ví dụ chuỗi attempts

```text
09:00:00  Event pullrequest:fulfilled
09:00:01  Attempt 1 -> HTTP 503
09:00:04  Attempt 2 -> HTTP 503
09:00:09  Attempt 3 -> HTTP 202
09:00:10  Receiver queue có 1 job (deduplicated)
09:00:30  Worker hoàn thành job và cập nhật hệ thống release
```

Thời gian chỉ minh họa, **không phải lịch retry chính xác của Bitbucket**. Hành vi mong muốn là 3 attempts nhưng **chỉ một tác vụ nghiệp vụ**, vì receiver đã chống trùng.

### 13.3. Cách ghi biên bản điều tra

| Trường | Ví dụ minh họa |
| --- | --- |
| Thời điểm (UTC) | 2026-12-15 09:00 |
| Repo / webhook title | `checkout-api-training` / `Notify Release Service` |
| Event key | `pullrequest:fulfilled` |
| Hook UUID | Redacted hoặc reference đã được phê duyệt |
| Request UUID | ID dùng correlate |
| Request status | 503, 503, 202 |
| Attempts | 3 |
| Receiver response time | Theo reverse proxy log |
| Business job ID | `release-job-xxx` |
| Nguyên nhân | Receiver DB pool cạn, lần thứ ba queue chấp nhận |
| Khắc phục | Sửa pool/health, theo dõi queue lag |
| Chứng cứ | URL dashboard nội bộ có quyền + time range |
| Owner / hậu kiểm | Người chịu trách nhiệm và hành động phòng ngừa |

Đây là **mẫu biên bản**, không phải báo cáo production có thật. Không sao chép raw payload chứa user data/token vào báo cáo rộng quyền.

## 14. Vận hành ổn định: theo dõi, cảnh báo và idempotency

### 14.1. Chỉ số nên theo dõi

| Chỉ số | Mục tiêu |
| --- | --- |
| Tỉ lệ response HTTP 2xx | Khả năng tiếp nhận request |
| Số HTTP 5xx | Lỗi tạm thời có thể kích hoạt retry |
| TIMEOUT / NETWORK ERROR | Rủi ro mạng và latency |
| P50/P95/P99 response time | Đảm bảo ack dưới giới hạn 10 giây |
| Số duplicate deliveries bị bỏ qua | Kiểm chứng idempotency |
| Queue backlog/age | Phát hiện xử lý nền chậm dù webhook ack nhanh |
| Dead-letter queue | Xử lý các event không thể hoàn thành |
| Chênh lệch số event đã nhận và job hoàn thành | Tìm thất thoát downstream |

Đừng đặt SLO chỉ dựa trên 2xx khi worker phía sau có thể lỗi. Nên có cảnh báo **receiver down**, **queue lag**, **dead-letter tăng** và **webhook không có traffic khi đáng lẽ phải có** (cần ngưỡng theo đặc thù repository).

### 14.2. Retry nội bộ khác retry của Bitbucket

- **Bitbucket retry** là việc gửi lại **delivery** theo chính sách HTTP (như 5xx).
- **Receiver retry** là việc xử lý lại **job** do queue/worker quản lý.
- **Business retry** có thể là thử lại notification/deployment tới hệ thống thứ ba.

Ba tầng này có thể nhân số lần xử lý nếu không có dedup/idempotency. Cần kiểm soát tối đa số lần retry, exponential backoff khi phù hợp và dedup theo key nghiệp vụ.

### 14.3. Quan hệ với Bitbucket Pipelines

Webhook gửi tới hệ thống CI ngoài có thể giúp trigger build. **Bitbucket Pipelines tích hợp** còn có triggers riêng như repository push/PR events; không mặc định rằng mọi pipeline đều được khởi tạo bởi một repository webhook tùy chỉnh. Khi CI không chạy, kiểm tra **webhook logs nếu CI dùng webhook**, hoặc **Pipelines build logs và bitbucket-pipelines.yml** nếu dùng trigger Pipelines tích hợp.

### 14.4. Bảo vệ secrets và logs

- Dùng HTTPS hợp lệ, không tắt certificate verification ở production.
- Xác minh `X-Hub-Signature` bằng secret riêng cho webhook.
- Lưu secret trong secret manager hoặc secure variables.
- Không ghi raw Authorization headers, cookies, credentials, email khách hàng hoặc toàn bộ payload nhạy cảm vào log thông thường.
- Log đủ **request UUID, event key, hook UUID, attempt, latency, status** để đối chiếu mà không cần payload đầy đủ.
- Hạn chế thời gian lưu và quyền truy cập log; có chính sách redact/retention.
- Không dùng endpoint nhận webhook làm open proxy hoặc cho phép thực thi tùy ý theo nội dung JSON chưa xác thực.
- Không replay event nhạy cảm qua công cụ bên thứ ba nếu chưa được phép.

## 15. Bảng chẩn đoán nhanh các tình huống thường gặp

| Tình huống | Đầu mối quan sát | Điều tra tiếp |
| --- | --- | --- |
| Push đã xảy ra, không có log | History, Active, trigger, payload size | Enable history trước test, đúng `repo:push`, giới hạn 256 KB |
| PR merge nhưng không có webhook | Triggers chỉ có Repository push | Chọn Pull request merged, test bằng PR lab |
| Status `200` nhưng notification không tới nơi | Receiver/queue logs | Kiểm tra worker job và downstream, không đổ lỗi Bitbucket ngay |
| Status `202` nhưng job mất | Durable queue/transaction | Có ack trước commit queue không? |
| Status `401` | Auth middleware, HMAC | Đồng bộ secret, raw body, policy |
| Status `403` | WAF/firewall/API gateway | Quyền, allowlist, ACL, chữ ký |
| Status `404` | Route/path | URL đích, reverse proxy rewrite |
| Status `405` | Handler method | Hỗ trợ POST |
| Status `413` | Proxy body limit | Payload quá lớn hoặc giới hạn receiver |
| Status `429` | Receiver throttling | Backpressure; không kỳ vọng 5xx retry |
| Status `500` | App logs | Exception, DB và rollback transaction |
| Status `502` | Proxy/upstream | Kiểm tra upstream health và port |
| Status `503` | Server/load balancer/network | Capacity, maintenance, allowlist |
| Status `504` | Reverse proxy chờ lâu | Tách business processing ra queue |
| Status `TIMEOUT` | Request details -1, latency | Ack trước 10s, kiểm tra đã xử lý muộn chưa |
| Status `NETWORK ERROR` | DNS/TLS/firewall | Kiểm tra endpoint public và chứng chỉ |
| Hai attempts cho một event | `X-Attempt-Number` | Idempotency/dedup job |
| Không thấy response body | Không có response hợp lệ | Xem app/proxy/network logs |
| Signature lỗi khi JSON đẹp hơn | Raw-body bị thay đổi | So HMAC trên bytes nguyên bản |
| Lúc có log lúc mất | Traffic/size/network hoặc receiver quá tải | Correlate theo thời gian, 256 KB, IP allowlist |
| Vừa bật history mà không thấy request cũ | History không hồi tố | Tạo event mới trong lab |
| Nghi webhook “đã gửi” nhưng không có receipt | Thiếu correlation log | Lưu request UUID, hook UUID, event key |

## 16. Bài thực hành và tiêu chí đánh giá

**Chỉ thao tác trên repository/receiver thử nghiệm mà bạn được cấp quyền.** Không tự đổi webhook URL/secret trên production hoặc tạo event release thật để test.

### 16.1. Chuẩn bị

1. Tạo hoặc dùng repository lab `acme-engineering/checkout-api-training`.
2. Dựng một receiver lab có HTTPS hợp lệ và quyền kiểm soát response status. Không sử dụng service công khai không được phê duyệt để hứng payload private.
3. Tạo webhook `Webhook Diagnostics Lab`, URL `https://receiver.example.org/bitbucket/events` (thay bằng URL lab thật).
4. Chọn trigger **Repository push** và **Pull request merged** nếu lab cho phép.
5. Cấu hình secret mạnh, lưu ở Bitbucket và receiver bằng kênh bảo mật; kiểm tra chữ ký.
6. Chọn **View requests → Enable history** trước khi tạo sự kiện.

### 16.2. Tạo tình huống thử

| Kịch bản | Receiver lab trả | Mong đợi trong Request logs |
| --- | --- | --- |
| A. Bình thường | `200` hoặc `202` trong dưới 10 s | HTTP 2xx, có request details |
| B. Route sai | `404` | HTTP 404, kiểm tra URL/path |
| C. Auth sai | `401` | HTTP 401, kiểm tra HMAC/middleware |
| D. Lỗi tạm thời | `503` một lần, sau đó `200` | Có thể có nhiều attempts theo retry 5xx |
| E. Luôn lỗi | `503` liên tục | Tối đa 3 attempts được mô tả |
| F. Xử lý chậm | Response sau 12 s | TIMEOUT (chi tiết có thể -1) |
| G. Chặn kết nối | Chặn port/DNS chỉ trên môi trường lab | NETWORK ERROR hoặc trạng thái mạng khác theo thực tế |
| H. PR merge | Webhook subscribe `pullrequest:fulfilled` | Event key và request ghi tương ứng |
| I. Không đăng ký trigger | Chỉ có push, tạo PR | Không mong đợi event PR trong webhook đó |

**Không cần cố tạo mọi lỗi bằng cách chỉnh production firewall.** Nếu lab không thể mô phỏng một trạng thái, phân tích log mẫu và ghi rõ chưa kiểm thử trực tiếp.

### 16.3. Bước thực hiện

1. Push một commit không nhạy cảm lên branch lab; chọn **Load new requests**.
2. Mở **View details**; ghi status, event key, request UUID, hook UUID, attempt.
3. So receiver access log theo request UUID và thời gian.
4. Tạo thử tình huống `503` theo cơ chế lab, xem attempts và `X-Attempt-Number`.
5. Xác minh queue/worker chỉ tạo **một job nghiệp vụ** dù nhận nhiều attempts.
6. Dùng lab tạo response chậm hơn 10 giây và xác nhận TIMEOUT; kiểm tra xem receiver có xử lý muộn hay không.
7. Sửa receiver để xác thực HMAC, enqueue bền vững và trả `202` trước 10 giây.
8. Tạo PR lab và merge khi được phép; kiểm tra event `pullrequest:fulfilled`.
9. Ghi nguyên nhân và cách sửa từng tình huống, không chép secret/payload thật.
10. Chuyển kết luận thành checklist vận hành và ngưỡng cảnh báo phù hợp.

### 16.4. Biểu mẫu báo cáo thực hành

```text
Repository / Webhook:
Event key:
Event time (UTC):
Hook UUID (redacted/reference):
Request UUID:
Attempt number(s):
Status(es):
Receiver HTTP route:
Response time:
Receiver log correlation:
Queue/job ID:
Root cause:
Fix / verification:
Security notes (no secrets):
```

### 16.5. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Đúng cấu hình | Active, đúng URL và triggers |
| Bật history đúng lúc | Enable trước event thử nghiệm |
| Xem đủ details | Request/response headers/body, attempts |
| Phân biệt status | HTTP code, TIMEOUT, NETWORK ERROR |
| Hiểu retry | Biết 5xx có tối đa 2 resend |
| Correlation | Dùng request UUID và attempt nối với receiver logs |
| Xử lý timeout | Ack nhanh sau durable enqueue |
| Idempotency | Retry không tạo side effect trùng |
| Bảo mật | HMAC raw body, TLS hợp lệ, không lộ secret |
| Điều tra toàn chuỗi | Phân biệt gửi webhook và xử lý downstream |

### 16.6. Câu hỏi tự kiểm tra

1. Phải vào đâu để mở Request logs của webhook Bitbucket Cloud?
2. Vì sao bật Enable history hôm nay không giúp đọc request từ tuần trước?
3. Khi nào dùng Load new requests?
4. X-Event-Key và X-Hook-UUID khác nhau ở điểm nào?
5. X-Request-UUID giúp tra cứu tầng nào trong hệ thống?
6. X-Attempt-Number có phải khóa định danh duy nhất cho event không?
7. Với HTTP 503, Bitbucket Cloud thử gửi lại tối đa bao nhiêu lần?
8. Phản hồi chậm quá 10 giây được báo thế nào? Vì sao receiver có thể vẫn xử lý xong?
9. Sự khác biệt giữa TIMEOUT, NETWORK ERROR và 504 là gì?
10. HTTP 202 chứng minh downstream job đã hoàn thành chưa?
11. Vì sao cần ghi công việc vào queue bền vững trước khi trả 202?
12. HTTP 401 và 403 nên được điều tra ở các tầng nào?
13. Vì sao retry 5xx có thể gây tạo trùng job?
14. HMAC phải tính trên body trước hay sau JSON.stringify?
15. Vì sao không nên tắt TLS certificate verification để sửa lỗi webhook?
16. Khi nào payload hơn 256 KB có thể khiến không xuất hiện request log?
17. Sự kiện `pullrequest:fulfilled` có được gửi nếu chỉ chọn trigger `repo:push` không?
18. Khi Request logs báo HTTP 200 nhưng hệ thống chat không gửi thông báo, bước tiếp theo là gì?
19. Có thể dùng REST API invocation của Bitbucket Data Center để đọc Cloud request history không?
20. Những dữ liệu nào không được ghi vào log/biên bản troubleshooting?

## 17. Tài liệu tham khảo chính thức

- [Atlassian — Troubleshoot webhooks](https://support.atlassian.com/bitbucket-cloud/kb/troubleshoot-webhooks/): Enable history, View requests, Load new requests, View details, HTTP code/TIMEOUT/NETWORK ERROR, retry 5xx, 10-second timeout và giới hạn 256 KB.
- [Atlassian — Manage webhooks](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/): tạo webhook, Active, Secret, triggers, chứng chỉ HTTPS, IP allowlist và kiểm tra `X-Hub-Signature`.
- [Atlassian — Event payloads](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/): header `X-Event-Key`, `X-Hook-UUID`, `X-Request-UUID`, `X-Attempt-Number` và các event keys/schemas.
- [Atlassian — Verify webhook signature with example Python code](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-python-sample-code-to-verify-webhook-signature/): xem request details và kiểm tra chữ ký trên raw body.
- [Atlassian — Webhook fails without an error message](https://support.atlassian.com/bitbucket-cloud/kb/webhook-fails-without-an-error-message/): payload quá 256 KB và các trường hợp lỗi khó quan sát.
- [Atlassian — ERR_CONNECT_FAIL 110 in Webhooks connection](https://support.atlassian.com/bitbucket-cloud/kb/err_connect_fail-110-in-webhooks-connection/): firewall, IP allowlist, proxy ACL và TCP connection.
- [Atlassian — How to fix 503 Error code from Webhooks response](https://support.atlassian.com/bitbucket-cloud/kb/how-to-fix-503-error-code-from-webhooks-response/): kiểm tra network, port, allowlist và proxy kết nối.
- [Atlassian Developer — Bitbucket Cloud REST API: Webhooks](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-webhooks/): subscription/events API của **Cloud**. Đọc API reference cụ thể; không suy rằng có endpoint request-history giống Data Center.
- [Atlassian Developer — Bitbucket Cloud REST API: Repositories](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-repositories/): endpoints quản lý repository webhook và scopes.
- [Atlassian — API token permissions](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/): quyền đọc/ghi webhook của API token khi tổ chức dùng automation quản trị.
- [Node.js — crypto.timingSafeEqual](https://nodejs.org/api/crypto.html#cryptotimingsafeequala-b): so sánh HMAC theo thời gian gần hằng, chống timing attack.

> **Ghi nhớ:** Trong Bitbucket Cloud, bật **Enable history** trước khi tạo sự kiện thử, mở **View requests → View details** và đối chiếu từng attempt bằng các header nhận diện. **HTTP 5xx** được thử lại tối đa hai lần, **timeout sau 10 giây** và payload **trên 256 KB** có thể gây lỗi khó thấy. Thiết kế receiver xác minh HMAC, ghi queue bền vững, phản hồi nhanh và **xử lý idempotent**; HTTP 2xx không thay thế bằng chứng công việc downstream thành công.
