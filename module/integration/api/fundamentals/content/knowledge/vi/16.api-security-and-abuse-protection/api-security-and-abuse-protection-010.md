# Phản hồi khi vượt giới hạn và thông tin cần công bố cho phía gọi

## 1. API từ chối vì quá tải phải giúp consumer biết cách ứng xử

Giả sử ứng dụng đối tác đồng bộ đơn hàng qua API. Trong một phút, ứng dụng gửi hàng trăm request `GET /v1/orders` thay vì phân trang và cập nhật theo cursor. API có giới hạn lưu lượng để bảo vệ các khách hàng khác, vì vậy một số request phải bị từ chối.

Một response chỉ có `HTTP 429` và body `{"error":"too many requests"}` đủ thông báo có lỗi, nhưng chưa giúp consumer trả lời:

- **Tại sao** bị giới hạn: vượt tốc độ request, quota ngày, số công việc đang chạy hay giới hạn khác?
- **Khi nào** có thể cân nhắc gửi tiếp? Có gợi ý `Retry-After` hay không?
- **Phạm vi** giới hạn là gì: user, client application, API key, tenant, địa chỉ IP hay một operation?
- **Có an toàn retry không**, nhất là với `POST` tạo đơn/thanh toán mà response có thể bị mất?
- **Làm sao giảm tải**: dùng pagination, batching, cache, thay lịch đồng bộ hoặc cơ chế bất đồng bộ?

Trong chương **Bảo vệ API trước đầu vào và lưu lượng không tin cậy** của module `INTEGRATION_API_FUNDAMENTALS`, bài học này tập trung vào **hợp đồng phản hồi khi vượt giới hạn**: lựa chọn đúng HTTP status, headers, body, mã lỗi, mức thông tin công bố, cách client phục hồi và những ranh giới bảo mật/độ tin cậy. Mục tiêu không chỉ là “chặn thật nhiều request” mà là **giữ dịch vụ ổn định và cho consumer hợp lệ một con đường tự điều chỉnh**.

### 1.1. Hai response cùng biểu thị quá nhiều lưu lượng nhưng khác nguyên nhân

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/rate-limit-exceeded",
  "title": "Đã vượt giới hạn tốc độ gọi API",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Hãy giảm tần suất request và thử lại theo hướng dẫn."
}
```

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 60
Cache-Control: no-store

{
  "type": "https://api.shop.example/problems/service-overloaded",
  "title": "Dịch vụ đang tạm thời không sẵn sàng",
  "status": 503,
  "code": "SERVICE_OVERLOADED"
}
```

Đây là **hai tình huống minh họa**. `429` thường phù hợp khi **caller gửi quá nhiều request theo chính sách**; `503` thường phù hợp khi **dịch vụ tạm thời không đáp ứng được** vì quá tải hoặc bảo trì. `Retry-After` là hướng dẫn thời gian, không phải lời hứa sau đúng số giây request chắc chắn thành công.

## 2. Phân biệt giới hạn tốc độ, hạn mức, đồng thời và kích thước

“Vượt giới hạn” không phải một lỗi duy nhất. Đặt đúng tên giúp chọn status và thông tin phục hồi.

| Loại giới hạn | Đơn vị minh họa | Mục đích | Hướng phản hồi thường gặp |
| --- | --- | --- | --- |
| **Rate limit** | 100 requests trong 60 giây | Chống tăng đột biến và bảo đảm công bằng. | `429`, có thể kèm `Retry-After` và quota hints. |
| **Quota / usage allowance** | 50.000 calls/ngày hoặc ngân sách cost/tháng | Kiểm soát tài nguyên, gói dịch vụ, công suất hoặc chi phí. | `429` hoặc lỗi quota ứng dụng được công bố, tùy hợp đồng. |
| **Concurrency limit** | Tối đa 5 công việc đang chạy | Không cho một client chiếm hết worker/connection. | `429` nếu theo caller; `503` nếu do tải chung, tùy nguồn. |
| **Payload size limit** | Tối đa 2 MiB request body | Bảo vệ parser, bộ nhớ và băng thông. | `413 Content Too Large`. |
| **Header size limit** | Tổng header vượt mức gateway cho phép | Bảo vệ bộ nhớ/header parser. | `431 Request Header Fields Too Large` khi phù hợp. |
| **Query cost limit** | Tối đa một độ sâu/điểm chi phí truy vấn | Bảo vệ DB/GraphQL resolver, chống expansion đắt. | Lỗi validation/cost theo hợp đồng, không tự động là `429`. |
| **Capacity/overload** | Service/DB hết công suất tạm thời | Giữ availability và giảm tải lan truyền. | `503`, có thể kèm `Retry-After`. |
| **Abuse/security block** | Dò tài khoản, credential stuffing, nghi vấn truy cập bất thường | Hạn chế lạm dụng và bảo vệ dữ liệu. | `429`/`403` hoặc chính sách khác; tránh tiết lộ detection logic. |

Giới hạn có thể **đồng thời áp dụng**: một client chưa vượt 100 requests/phút nhưng đã dùng hết quota ngày; một tenant còn quota nhưng một job nặng khiến concurrency limit bị chạm. Hợp đồng nên nêu rõ những loại giới hạn quan trọng và **cách client phục hồi**, không cần công bố chi tiết thuật toán phòng vệ.

### 2.1. Đơn vị đo phải được xác định

“100 lần mỗi phút” chưa nói rõ:

- Một request luôn tính 1 unit, hay `POST /reports` tính 10 units?
- Request bị từ chối có tính quota không?
- Đếm theo timestamp nhận tại gateway hay lúc hoàn tất xử lý?
- Cửa sổ là 60 giây trượt, phút lịch cố định hay token bucket?
- Quota chia sẻ giữa API versions, methods, app và tenant hay không?

Client chỉ có thể dự đoán lượng dùng nếu **scope, unit, khoảng thời gian, cách tính và độ chính xác của chỉ số** được mô tả ở mức cần thiết. Provider không bắt buộc tiết lộ toàn bộ cấu hình hạ tầng, nhưng không nên hứa “còn 10 request” nếu thực tế một request có thể tiêu thụ 20 units mà không có quy tắc công bố.

## 3. Chọn HTTP status phù hợp khi từ chối

| Status | Khi nào hợp lý | Không nên dùng để thay thế |
| --- | --- | --- |
| **`429 Too Many Requests`** | Caller vượt giới hạn lưu lượng/quota được áp trong một khoảng hoặc scope. | Mọi lỗi hạ tầng, mọi input sai hoặc bị cấm quyền. |
| **`503 Service Unavailable`** | Server tạm thời không xử lý được do quá tải/bảo trì. | Một client dùng hết hạn mức cá nhân trong khi service vẫn khỏe. |
| **`413 Content Too Large`** | Kích thước request content vượt mức server sẵn sàng xử lý. | Giới hạn tổng số request hoặc kích thước response ước tính. |
| **`431 Request Header Fields Too Large`** | Header fields quá lớn, server từ chối request. | Quota ngày hoặc sai business rule. |
| **`400 Bad Request`** | Cú pháp/parameter không hợp lệ hoặc request không thể xử lý theo hợp đồng. | Một request hợp lệ nhưng caller đang bị rate-limited. |
| **`401 Unauthorized`** | Không có credential hợp lệ khi endpoint yêu cầu xác thực. | Đã xác thực nhưng gửi quá nhiều request. |
| **`403 Forbidden`** | Request bị từ chối do quyền/chính sách access. | Mọi `429`, trừ khi policy lạm dụng có lý do dùng `403` rõ ràng. |
| **`409 Conflict`** | Xung đột với trạng thái tài nguyên hoặc operation. | Tất cả concurrency limit hoặc tình trạng quá tải chung. |
| **`422 Unprocessable Content`** | Nội dung hiểu được nhưng vi phạm ràng buộc ngữ nghĩa. | Thay `429` vì server “không muốn xử lý thêm”. |
| **`504 Gateway Timeout`** | Gateway/proxy không nhận được phản hồi upstream kịp thời. | Cùng nghĩa với rate limit của caller. |

`429` được định nghĩa trong [RFC 6585, mục 4](https://www.rfc-editor.org/rfc/rfc6585#section-4). RFC **không quy định thuật toán đếm request**, cách nhận diện user hay một schema body bắt buộc. Một response `429` **có thể** mô tả nguyên nhân và **có thể** có `Retry-After`; không buộc mọi server phải gửi header này. RFC 6585 cũng quy định response `429` **không được lưu trong cache**.

### 3.1. Khi bảo trì hoặc quá tải toàn dịch vụ

Nếu API gần như không thể đáp ứng mọi caller do mất database hoặc worker pool, `503 Service Unavailable` có thể phù hợp hơn `429`, nhất là khi nguyên nhân không phải caller nào vi phạm hạn mức. Provider có thể chỉ rõ đây là tình huống tạm thời và gợi ý thời gian thử lại. **Không dùng `503` để giấu quota hết hạn vĩnh viễn** khiến client tự động retry vô hạn.

### 3.2. Khi lỗi xuất hiện ở nhiều tầng

Gateway có thể trả `429` vì giới hạn IP, application có thể trả `429` vì quota tenant, và upstream service có thể trả `503` do quá tải. Hệ thống cần thống nhất quy tắc **status, body, headers và correlation** để client không bị phụ thuộc vào việc request bị chặn ở tầng nào.

## 4. Một error contract `429` có ích cho cả người và máy

Đối với HTTP API, có thể dùng **Problem Details** theo RFC 9457:

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:04:30 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f21

{
  "type": "https://api.shop.example/problems/rate-limit-exceeded",
  "title": "Đã vượt giới hạn lưu lượng",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Giảm tần suất gọi API trước khi thử lại."
}
```

Trong ví dụ:

- **`429`** là kết quả HTTP, không phải một chuỗi riêng trong body.
- **`Retry-After: 30`** hướng dẫn chờ **30 giây kể từ khi nhận response** trước request theo hướng dẫn của server.
- **`type`** định danh loại vấn đề có thể được client sử dụng ổn định nếu API cam kết.
- **`title`/`detail`** phục vụ người đọc, có thể thay đổi ngôn ngữ.
- **`code`** và **`X-Request-ID`** là extensions/conventions của API, không phải thành phần bắt buộc của Problem Details hay `429`.
- **`Cache-Control: no-store`** là lớp bảo vệ bổ sung cho response theo policy; quy tắc RFC 6585 đã cấm cache lưu `429`.

### 4.1. Những thông tin nên cân nhắc công bố

| Thông tin | Cách truyền | Lợi ích | Cần lưu ý |
| --- | --- | --- | --- |
| Nguyên nhân công khai | Problem `type`/`code` | Client nhận biết rate limit thay vì lỗi validation. | Không công bố dấu hiệu detection/abuse bí mật. |
| Khi có thể thử lại | `Retry-After` | Giúp giảm retry storm. | Chỉ là gợi ý, có thể bị thay đổi theo tải. |
| Chính sách hạn mức áp dụng | Tài liệu hoặc header theo hợp đồng | Client lên lịch, phân phối workload. | Không bắt buộc cho mọi endpoint; có thể có nhiều policy cùng lúc. |
| Quota còn lại | Hints nếu được hỗ trợ | Client chủ động điều chỉnh tốc độ. | Chỉ là snapshot, không đặt như quyền dự trữ chắc chắn. |
| Phạm vi giới hạn | Tài liệu (`per app`, `per tenant`...) | Tránh retry bằng cách đổi endpoint vô ích. | Không lộ cấu trúc khóa/partition nhạy cảm. |
| Kênh hỗ trợ / nâng quota | Tài liệu quản trị | Giải quyết quota dài hạn. | Không biến “mua gói” thành hướng dẫn cho block do abuse. |
| ID chẩn đoán | Request ID/trace ID đã lọc | Hỗ trợ điều tra với provider. | Tránh đưa raw tokens, user IDs nhạy cảm vào mã trace. |

### 4.2. Đừng trả mọi chi tiết chỉ vì có thể

Một `429` không nên tùy tiện tiết lộ `"wafRuleId":"secret-rule-17"`, ngưỡng chống credential stuffing, fingerprint bảo mật, danh tính của user khác hay chính xác đường dẫn hệ thống storage. Thông tin đủ để **consumer hợp lệ giảm tải** khác với thông tin giúp attacker tối ưu hành vi né biện pháp bảo vệ.

## 5. `Retry-After`: cú pháp, cách hiểu và giới hạn

Theo RFC 9110, `Retry-After` có **hai dạng**:

```http
Retry-After: 30
```

hoặc:

```http
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

- Dạng số là **số nguyên thập phân không âm**, đơn vị **giây**; không phải milliseconds hoặc chuỗi `"30s"`.
- Dạng date là **HTTP-date**, không phải chuỗi ISO 8601 tự đặt.
- Với `503`, header hướng dẫn thời gian dự kiến dịch vụ có thể sẵn sàng; với `429`, hướng dẫn client chờ trước khi tiếp tục theo policy tương ứng.
- Header là **tín hiệu hỗ trợ lập lịch**, không phải reservation, không bảo đảm token/quota sẽ còn khi client thử lại.

### 5.1. Ví dụ có cả Date và Retry-After

```http
HTTP/1.1 429 Too Many Requests
Date: Fri, 27 Nov 2026 10:04:30 GMT
Retry-After: Fri, 27 Nov 2026 10:05:00 GMT
```

Với response minh họa này, mốc retry theo giờ server cách `Date` 30 giây. Client cần xét **clock skew, trễ mạng và thời gian đã trôi qua**. Nếu header là ngày đã qua, có thể xét request tiếp theo, nhưng vẫn phải tuân theo budget, backoff, giới hạn đồng thời và các policy khác.

### 5.2. Khi không có `Retry-After`

`429` vẫn là response hợp lệ. Client nên áp dụng **exponential backoff có jitter**, giới hạn retries và thời hạn tổng của operation theo hợp đồng; nếu có tài liệu về quota reset thì có thể dùng để lập lịch. Không suy “không có header = retry ngay”, vì nhiều client retry đồng thời có thể làm quá tải nghiêm trọng hơn.

### 5.3. Khi giá trị sai hoặc vô lý

Các giá trị như `Retry-After: -5`, `Retry-After: 1500ms` hoặc một ngày không parse được **không tuân theo cú pháp đã định**. Client nên bỏ qua header không hợp lệ và dùng fallback an toàn. Nếu ngày nằm rất xa trong tương lai, ứng dụng nên có **giới hạn thời gian chờ của operation** và phương án thông báo/hẹn đồng bộ sau, thay vì giữ một request hoạt động vô hạn.

Không dùng số âm hoặc vô cùng làm delay cho timer; không cho phép lỗi parse khiến retry loop chạy với interval 0.

## 6. Quota hints và RateLimit headers: công bố điều gì?

Nhiều API dùng header riêng như:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
X-RateLimit-Reset: 1795773900
```

**Đây là ví dụ về quy ước vendor-specific**, không phải một bộ header HTTP bắt buộc. `Reset` ở đây được **giả định theo contract minh họa là Unix epoch seconds**; API khác có thể dùng đơn vị hoặc semantics khác. Consumer **không được đoán** rằng header nào có tên gần giống luôn dùng cùng format.

### 6.1. Diễn biến tiêu chuẩn hóa tính đến tháng 11/2026

IETF HTTPAPI đang phát triển Internet-Draft **“RateLimit header fields for HTTP”** với các field `RateLimit-Policy` và `RateLimit`. Bản dự thảo ngày **20/11/2026** (draft-ietf-httpapi-ratelimit-headers-12) sử dụng **Structured Fields** và mô hình quota units/partition/time window. Đây là **Internet-Draft, chưa phải RFC được ban hành tại thời điểm bài viết**, nên cú pháp và tính tương thích có thể thay đổi; provider cần kiểm tra phiên bản thực tế trước khi triển khai.

Ví dụ theo dự thảo nói trên:

```http
RateLimit-Policy: "burst";q=100;w=60
RateLimit: "burst";a=0;w=30
```

Trong ngữ cảnh dự thảo: `q=100` biểu thị quota 100 units, `w=60` ở policy biểu thị cửa sổ 60 giây; `RateLimit` cung cấp thông tin về mức dịch vụ còn khả dụng của policy theo parameters mà tài liệu dự thảo định nghĩa. **Không thay việc đọc draft bằng suy đoán “a=0 là server chắc chắn mở lại sau đúng 30 giây”**: nhiều policy, tải hệ thống và các điều kiện truy cập khác có thể cùng áp dụng.

Nếu muốn dùng kiểu header này, phải công bố version semantics và kiểm tra behavior của proxy/client. Nếu chưa có sự đồng thuận giữa các bên, **`429` + `Retry-After` + body lỗi rõ ràng** vẫn là nền tảng tương thích rộng, không cần bắt mọi client parse draft.

### 6.2. Các câu hỏi cần trả lời khi công bố quota

1. `limit` tính theo request, cost units, bytes hay job?
2. Mốc reset là **thời điểm tuyệt đối**, độ trễ tương đối hay chỉ thời gian ước tính?
3. Các con số áp dụng cho policy nào: minute, hour, day, burst hay toàn account?
4. Token/tenant/operation nào chia sẻ cùng quota?
5. Có nhiều quota cùng lúc không, và header đang hiển thị quota **ràng buộc nhất** hay toàn bộ?
6. Số lượng còn lại là snapshot lúc trả response hay quyền đặt trước?
7. Client có được dùng các con số để lập lịch hay chúng chỉ để quan sát?
8. Header có mặt ở `2xx` và `429`, ở gateway và app, hay chỉ trên một số endpoints?

**Chỉ công bố một con số chính xác nếu có thể định nghĩa nó.** Quota availability là trạng thái động; nhiều request concurrent có thể làm `remaining` thay đổi ngay sau khi server gửi header.

## 7. Thuật toán limiter nội bộ và thông tin công khai là hai chuyện khác nhau

Hệ thống có thể dùng:

| Thuật toán/cơ chế | Cách hiểu khái quát | Điểm cần cân nhắc |
| --- | --- | --- |
| **Fixed window counter** | Đếm requests trong cửa sổ cố định. | Dễ triển khai; có thể burst ở biên giữa hai cửa sổ. |
| **Sliding window** | Đánh giá hoạt động trong khoảng trượt. | Mượt hơn theo thời gian; có chi phí lưu trữ/tính toán. |
| **Token bucket** | Tích lũy quota units theo tốc độ refill, cho phép burst hữu hạn. | Cần rõ capacity/refill và tiêu thụ cost. |
| **Leaky bucket / queue shaping** | Làm đều dòng công việc theo tốc độ xử lý. | Có thể tạo hàng đợi dài, cần timeout và rejection. |
| **Concurrency semaphore** | Chặn khi quá nhiều công việc cùng lúc. | Không tương đương requests/phút; cần release slot khi kết thúc. |
| **Adaptive overload protection** | Điều chỉnh giới hạn theo CPU/latency/queue health. | Con số còn lại biến động; không nên cam kết reset chính xác. |

**Không có yêu cầu HTTP nào buộc provider công bố thuật toán này.** Tài liệu public nên ưu tiên điều consumer cần biết: hạn mức tối đa, scope, unit, cách giảm tải, giới hạn đồng thời quan trọng và xử lý khi nhận `429/503`. Chi tiết ngưỡng an ninh hoặc cách né bot defenses có thể không nên công bố.

### 7.1. Ví dụ về burst

Một chính sách “60 requests/phút” có thể được hiểu sai thành “mỗi giây luôn được gọi đúng một request”. Với token bucket, caller có thể gửi một burst hợp lệ trong giới hạn bucket rồi phải chờ refill. Với fixed window, hành vi ở biên cửa sổ khác. Vì vậy, nếu consumer cần tốc độ ổn định, provider nên **đưa hướng dẫn pacing an toàn** thay vì chỉ thông báo một tổng số.

### 7.2. Không biến quota thành một lời hứa về throughput

Ngay cả khi caller chưa vượt giới hạn của mình, server vẫn có thể trả `503` khi hạ tầng quá tải hoặc có sự cố. “Có quota” không có nghĩa “chắc chắn đủ CPU, DB connection và khả năng trả response”. Ngược lại, một service đang khỏe vẫn có thể trả `429` để bảo đảm fairness.

## 8. Phạm vi giới hạn: IP, credential, user, client, tenant và operation

Một API tích hợp có thể đặt nhiều lớp:

```mermaid
flowchart TD
    A["Request từ Internet"] --> B["WAF / IP-based abuse controls"]
    B --> C["Gateway: per client / API key"]
    C --> D["Resource server: per tenant / user / operation"]
    D --> E["Queue / worker: concurrency / cost budgets"]
    E --> F["Database / downstream capacity"]
    B -->|Vượt ngưỡng| L1["429 hoặc block theo policy"]
    C -->|Vượt ngưỡng| L2["429"]
    D -->|Vượt ngưỡng| L3["429"]
    E -->|Không còn capacity| L4["429 / 503 theo nguồn"]
```

| Scope | Lợi ích | Hạn chế |
| --- | --- | --- |
| **IP** | Giảm abuse chưa xác thực, bảo vệ lớp đầu. | Nhiều user chung NAT; IP có thể thay đổi, không đại diện identity. |
| **API key / OAuth client** | Đo lượng dùng theo tích hợp. | Một client app có thể phục vụ nhiều user/tenant. |
| **User** | Fairness cho người dùng cuối. | Cần identity tin cậy; không áp dụng trước xác thực. |
| **Tenant/partner** | Ngăn một khách hàng chiếm tài nguyên của người khác. | Tenant lớn có thể có nhiều apps và workflows cần phối hợp. |
| **Operation/endpoint** | Query nặng có ngân sách riêng, bảo vệ worker. | Phải công bố nhóm operation và cost cần thiết. |
| **Global capacity** | Ngăn mất dịch vụ toàn hệ thống. | Có thể cần load shedding và `503` cho nhiều caller. |

### 8.1. Chỉ dùng thông tin nhận diện đáng tin

Không tính giới hạn tenant theo `tenantId` do client tự khai trong body. Không tin `X-Forwarded-For` từ Internet nếu request chưa đi qua một chuỗi proxy được cấu hình tin cậy; nếu không, caller có thể giả nguồn IP. Với OAuth token, cần verify issuer/audience/expiry và các claims trước khi coi `client_id` hoặc `tenant` là identity có thẩm quyền.

### 8.2. Fairness có thể mâu thuẫn với một giới hạn toàn cục

Nếu toàn bộ tenants dùng một bucket chung, một đối tác gửi quá nhiều request có thể làm đối tác khác bị chặn. Hệ thống có thể kết hợp **global capacity ceiling** với quota công bằng theo tenant và priority cho operation quan trọng. Nhưng không nên lộ chính sách ưu tiên nội bộ cho một caller không có quyền quan sát.

## 9. Xác thực, phân quyền và rate limiting không thay thế nhau

Một token hợp lệ không miễn trừ quota; một token chưa hợp lệ không có nghĩa server nên hoàn toàn bỏ kiểm soát lưu lượng.

| Vấn đề | Cơ chế chính |
| --- | --- |
| Credential sai/hết hạn | Authentication, `401` và challenge phù hợp. |
| Caller thiếu quyền | Authorization, `403`/`404` theo policy. |
| Caller hợp lệ vượt quota | Rate limiting/quota enforcement, `429`. |
| Caller gửi payload quá lớn | Size validation, `413`. |
| Caller cố dò account IDs hoặc secrets | Abuse controls, rate limiting, policy errors an toàn, monitoring. |
| Backend thiếu worker/capacity | Overload protection, `503` và queue/circuit breaker. |

### 9.1. Rate-limit một request trước hay sau authentication?

Có thể có **lớp trước xác thực** (theo IP/kết nối) để bảo vệ endpoint công khai và lớp **sau xác thực** (theo client/user/tenant) để thực thi quota thực. Nếu một request có cả token lỗi và vượt hạn mức, response sẽ phụ thuộc thứ tự kiểm tra và chính sách bảo mật; đừng để sự khác biệt bộc lộ thông tin về tài khoản, token hoặc policy nhạy cảm.

### 9.2. Login, reset-password và endpoints công khai

Các endpoint xác thực và khôi phục thường là mục tiêu dò tài khoản. Nên giới hạn lưu lượng, áp các kiểm soát chống abuse và giữ thông điệp công khai nhất quán khi threat model yêu cầu. Không trả `"remainingLoginAttempts": 1` kèm chính xác thuật toán khóa tài khoản cho người chưa xác thực nếu điều đó giúp tối ưu tấn công.

Rate limit chỉ là **một lớp** phòng vệ, không thay MFA, password hashing, xác thực nguồn, phân quyền hay phát hiện rủi ro theo ngữ cảnh.

## 10. Khi nào nên từ chối, xếp hàng hoặc giảm tải có kiểm soát?

Không phải request nào vượt năng lực xử lý tức thời cũng cần cùng response.

### 10.1. Từ chối ngay

Thích hợp khi request vượt quota theo caller hoặc chi phí quá cao, provider không cam kết giữ request chờ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json
```

Client cần giữ operation ở trạng thái “chưa được hệ thống chấp nhận” **theo hợp đồng nếu biết chắc rejection xảy ra trước side effect**. Không tự suy ra điều này chỉ từ mọi lỗi mạng hay lỗi gateway.

### 10.2. Tiếp nhận công việc bất đồng bộ

Nếu API có thiết kế job queue và **đã thực sự chấp nhận xử lý**:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/J-918
Content-Type: application/json

{"jobId":"J-918","status":"queued"}
```

`202` không phải lỗi rate limit; nó báo server đã tiếp nhận request để xử lý nhưng công việc có thể chưa hoàn tất hoặc thất bại sau đó. Nếu queue đã đầy hoặc request chưa được chấp nhận theo hợp đồng, **không trả `202` giả** chỉ để client ngừng retry.

### 10.3. Giảm chất lượng có kiểm soát

Đối với một số read APIs, provider có thể trả representation rút gọn/cached/partial **nếu hợp đồng cho phép và minh bạch về độ mới/tính đầy đủ**. Không âm thầm cắt collection mà vẫn giả rằng response là toàn bộ dữ liệu. Với nghiệp vụ tài chính, việc bỏ một vài kết quả có thể nguy hiểm hơn trả lỗi.

## 11. Thao tác có side effect: tránh nhân đôi sau `429`, `503` và timeout

Một request `GET` thường safe theo HTTP semantics, nhưng `POST /orders`, `POST /payments` hoặc `POST /refunds` có thể tạo side effects. Khi nhận **response rõ ràng** từ API như `429` với cam kết “request chưa thực hiện”, client có thể lập lịch lại operation. Tuy nhiên, nếu response do gateway hoặc proxy phát, không nên mặc định đã biết trạng thái commit ở downstream.

### 11.1. Phân biệt bốn trường hợp

| Tình huống | Điều client biết | Hướng xử lý |
| --- | --- | --- |
| `429` trực tiếp, contract bảo đảm reject trước khi chấp nhận | Request không được tiếp nhận theo cam kết đó. | Retry có giới hạn sau delay nếu operation còn cần. |
| `503` từ gateway hoặc upstream | Service unavailable; **chưa chắc** downstream chưa xử lý. | Kiểm tra idempotency/status operation trước khi retry POST. |
| Network timeout, mất kết nối sau khi gửi body | Không có HTTP response đáng tin. | Có thể server đã commit; đối soát trước khi tạo operation mới. |
| `202` với job ID | Server đã chấp nhận công việc theo contract. | Poll/webhook theo hướng dẫn, **không tạo job thứ hai** vì chưa xong. |

### 11.2. Idempotency key không thay rate limit

Một `Idempotency-Key` cho phép server nhận diện request lặp của cùng business operation khi được triển khai đúng, nhưng **không miễn quota**, không chứng minh token hợp lệ và không cho phép tạo vô số operations mới. Provider nên mô tả:

- Scope/TTL của key và cách xử lý key + payload khác.
- Request bị `429` có tiêu thụ quota/idempotency record không.
- Replay của operation đã chấp nhận có trả kết quả cũ hay tính thêm quota.
- Concurrent duplicates đang xử lý được nhận diện và trả status nào.

Client chỉ nên **dùng lại cùng key và cùng payload cho cùng operation** khi retry; đổi key ở mỗi lần thử có thể tạo nhiều đơn/thanh toán nếu response cũ bị mất.

### 11.3. Retry storm do nhiều consumer cùng thức dậy

Nếu 10.000 clients cùng thấy `Retry-After: 30` và đều gọi lại đúng giây thứ 30, server có thể bị **thundering herd**. Provider nên cân nhắc quota shaping và hints hợp lý; client có thể phối hợp **không retry trước `Retry-After`**, rồi thêm jitter khi lập lịch, trong giới hạn deadline nghiệp vụ.

## 12. Hành vi nên công bố trong tài liệu API

Một contract rate limit có thể ghi một bảng minh bạch:

| Nội dung | Ví dụ mô tả **minh họa** |
| --- | --- |
| Policy | 120 read requests/phút cho mỗi OAuth client, cộng quota riêng theo tenant. |
| Unit | Một GET summary tính 1 unit; export job dùng ngân sách riêng. |
| Scope | Chia sẻ giữa các endpoints trong nhóm `orders:read` theo client ID tin cậy. |
| Burst | Có thể cho burst ngắn; không bảo đảm dùng hết 120 calls trong một giây. |
| Quota hết | `429`; có thể có `Retry-After`, Problem `type/code` ổn định. |
| Dịch vụ quá tải | `503` dù caller còn quota. |
| Hints | `Retry-After`; quota headers nếu được hỗ trợ theo contract phiên bản. |
| Khi nào reset | Không cam kết tuyệt đối nếu adaptive limiter; mô tả độ chính xác cần thiết. |
| Request bị chặn có tính quota? | Quy định riêng cho từng policy. |
| Thao tác bất đồng bộ | `202` khi đã nhận job, `429/503` nếu chưa nhận được. |
| Retry | Backoff+jitter, deadline, same idempotency key cho cùng POST nếu áp dụng. |
| Nâng hạn mức | Quy trình phê duyệt/plan thay vì tự đổi token hoặc IP để vượt policy. |

Các con số trong bảng **không phải định mức chung cho API**. Mọi quota phải dựa trên tải, threat model, khả năng backend, kế hoạch khách hàng và bảo đảm công bằng.

### 12.1. Công bố ít nhưng đúng hơn công bố nhiều mà sai

Một hệ thống có nhiều cửa sổ (10 requests/giây, 100/phút, 10.000/ngày) có thể chỉ công bố policy quan trọng và hướng dẫn lập lịch. Nhưng nếu đã phát một `remaining=100` khiến client nghĩ chắc chắn còn 100 calls tức thì, trong khi cửa sổ giây đã hết, thì thông tin đó gây hiểu nhầm. Nên gắn số liệu với **policy/quota unit và window** rõ.

## 13. Client retry: nền tảng là deadline, ngân sách và backoff

Client tốt cần tính toán:

1. HTTP status và loại lỗi, không chỉ bắt exception.
2. `Retry-After` hợp lệ nếu có.
3. Exponential backoff có **jitter** nếu không có hint hoặc khi hint chưa đủ.
4. Giới hạn số lần retry và **overall deadline** của nghiệp vụ.
5. Tính an toàn của method/operation, idempotency key và tình trạng commit.
6. Khả năng phối hợp nhiều workers cùng chia quota tenant.
7. Hành vi khi không thể tự retry: thông báo người dùng, lịch đồng bộ hoặc dead-letter có kiểm soát.

### 13.1. Ví dụ thuật toán ở mức khái niệm

```text
Nếu response 429:
  nếu Retry-After hợp lệ:
    không retry trước delay được công bố
  nếu không:
    dùng exponential backoff + jitter
  nếu đã hết retry budget hoặc deadline:
    dừng, báo deferred/failed theo contract

Nếu response 503 hoặc 504:
  đánh giá method, side effect và operation status
  nếu retry an toàn, dùng backoff có giới hạn
  nếu không chắc một POST đã commit:
    tra cứu operation bằng idempotency key / business reference

Nếu lỗi 400, 401, 403, 404 hoặc 422:
  không tự retry nguyên request chỉ vì đó là HTTP error
  xử lý theo mã lỗi và hướng dẫn tương ứng
```

**Không nên sleep trong HTTP request handler của client nếu hệ thống có scheduler/queue phù hợp.** Với công việc đồng bộ dài, lưu trạng thái “deferred until” rồi tiếp tục về sau giúp tiết kiệm connection, memory và quota.

## 14. JavaScript: parse `Retry-After` và retry GET có giới hạn

Đoạn dưới chỉ minh họa với một **GET idempotent**, có điều kiện lỗi và deadline rõ ràng. Không copy nguyên cho POST thanh toán.

```javascript
function parseRetryAfter(headerValue, nowMs = Date.now()) {
  if (!headerValue) return null;
  const value = headerValue.trim();

  // HTTP delay-seconds: số nguyên thập phân không âm.
  if (/^[0-9]+$/.test(value)) {
    const seconds = Number(value);
    if (!Number.isSafeInteger(seconds)) return null;
    return seconds * 1000;
  }

  // RFC 9110 cho phép HTTP-date. Date.parse phụ thuộc runtime;
  // production cần parser HTTP-date tương thích và test giá trị biên.
  const serverDateMs = Date.parse(value);
  if (!Number.isFinite(serverDateMs)) return null;
  return Math.max(0, serverDateMs - nowMs);
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchSummaryWithRetry(url, token, options = {}) {
  const maxAttempts = options.maxAttempts ?? 4;
  const deadlineMs = Date.now() + (options.totalBudgetMs ?? 15_000);
  const maxDelayMs = 5_000;

  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    let response;
    try {
      response = await fetch(url, {
        method: "GET",
        headers: { Authorization: "Bearer " + token },
        signal: options.signal
      });
    } catch (err) {
      if (options.signal?.aborted) throw err;
      // Network error: retry GET chỉ khi còn ngân sách.
    }

    if (response?.ok) return response.json();

    if (response && ![429, 503, 504].includes(response.status)) {
      throw new Error("HTTP " + response.status);
    }

    if (attempt === maxAttempts - 1) break;
    const remaining = deadlineMs - Date.now();
    if (remaining <= 0) break;

    // Full jitter: giảm request cùng bật dậy sau lỗi.
    const exponentialCap = Math.min(1000 * 2 ** attempt, maxDelayMs);
    const jitterDelay = Math.floor(Math.random() * exponentialCap);
    const hintMs = response
      ? parseRetryAfter(response.headers.get("Retry-After"))
      : null;
    const delay = Math.max(hintMs ?? 0, jitterDelay);
    if (delay >= remaining) break;
    await sleep(delay);
  }
  throw new Error("GET không hoàn tất trong retry budget");
}
```

### 14.1. Những phần production phải làm thêm

- `fetch` không mặc định có timeout; dùng `AbortSignal`/deadline cho **từng attempt** và overall operation; mã ví dụ có thể treo nếu một fetch chờ mãi và caller không cung cấp signal.
- `Date.parse` không phải parser HTTP-date nghiêm ngặt trên mọi môi trường; cần validate giá trị/format, xét `Date` header nếu có và giới hạn clock skew.
- `setTimeout` có giới hạn độ lớn delay theo runtime; clamp delay, không giữ timer quá dài cho job nền.
- Code ví dụ không xử lý `429` lặp ở nhiều worker bằng **shared rate limiter**; một app có nhiều instances nên phối hợp quota theo scope.
- Với request đã nhận response lỗi có body lớn, cần quản lý/tiêu thụ/đóng response body theo runtime để tránh rò connection resources.
- `Retry-After` có thể yêu cầu chờ lâu hơn deadline; khi đó **dừng/chuyển lịch** thay vì retry trước thời gian server khuyến nghị.
- Không log token, toàn bộ body lỗi có PII hoặc header credential vào diagnostics.

### 14.2. Khi nào không nên auto-retry?

Nếu user bấm “Hủy đơn”, “Hoàn tiền” hoặc “Gửi yêu cầu có side effect”, chỉ GET/retry safe như trên không đủ. Cần **operation ID**, idempotency key, cách hỏi trạng thái và policy riêng. Không dùng một HTTP interceptor tự động retry tất cả các `429/503` bất kể method.

## 15. Server: trả lỗi atomically, không đếm sai hoặc lộ thông tin

Một limiter có thể cần tính quota trong một storage chia sẻ (Redis/counter service hoặc cơ chế tương đương). Ví dụ pseudo-code:

```typescript
type RateDecision = {
  allowed: boolean;
  retryAfterSeconds?: number;
  publicPolicyCode?: string;
};

async function rateLimitMiddleware(req: Request, auth: AuthContext) {
  // auth đã xác thực; tenant và clientId đến từ nguồn tin cậy.
  const scope = {
    tenantId: auth.tenantId,
    clientId: auth.clientId,
    operation: "orders-read"
  };

  // Atomic check + reserve units; tránh read-then-write race.
  const decision: RateDecision = await limiter.consume({
    scope,
    units: 1,
    policy: "orders-read"
  });

  if (!decision.allowed) {
    const retryAfter = clampRetryAfter(decision.retryAfterSeconds);
    return response(429, {
      headers: {
        "Content-Type": "application/problem+json",
        "Cache-Control": "no-store",
        ...(retryAfter !== null
          ? { "Retry-After": String(retryAfter) }
          : {})
      },
      body: {
        type: "https://api.shop.example/problems/rate-limit-exceeded",
        title: "Đã vượt giới hạn lưu lượng",
        status: 429,
        code: "RATE_LIMIT_EXCEEDED"
      }
    });
  }
  return next(req);
}
```

**Đây là pseudo-code**, không phải implementation có thể chạy nguyên trạng. Cần giải quyết atomicity, request concurrency, durability, clocks và distributed storage; `clampRetryAfter` phải áp quy tắc công bố và không làm giảm thời gian chờ dưới mức an toàn do limiter quyết định.

### 15.1. Atomic check + consume

Anti-pattern:

```text
1. GET counter=99
2. Nếu < 100 thì xử lý
3. INCR counter
```

Hai request đồng thời có thể cùng thấy 99 rồi đều đi qua, vượt quota. Với quota cần bảo đảm giới hạn mạnh, hãy dùng **operation atomically** hoặc công cụ limiter có semantics rõ trong storage. Nếu thiết kế chấp nhận approximation để tối ưu latency, cần công bố/đo mức sai số và phòng nguy cơ vượt tải.

### 15.2. Không giữ quota slot mãi khi process lỗi

Với concurrency limits, cần release slot khi job hoàn tất, timeout hoặc thất bại; dùng lease/TTL/fencing khi cần để tránh worker crash giữ slot vĩnh viễn. Rate counter theo cửa sổ khác với semaphore concurrent jobs; không dùng một bộ đếm cho mọi loại.

### 15.3. Chỉ gửi delay khi có cơ sở

Nếu limiter biết còn khoảng 20 giây tới thời gian policy cho phép, `Retry-After: 20` có thể hữu ích. Nếu hệ thống quá tải không có dự báo đáng tin, **không cần bịa số chính xác**; có thể bỏ header và dựa vào client backoff, hoặc công bố thời gian ước tính có chính sách phù hợp.

## 16. Gateway, CDN, proxy và nhiều nơi phát `429`

Một API có các layers:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / CDN
    participant A as Application
    participant D as Database
    C->>G: GET /orders + token
    alt Vượt edge limit
      G-->>C: 429 + Retry-After + problem theo contract
    else Được phép qua gateway
      G->>A: Forward request
      alt Vượt tenant quota
        A-->>G: 429 + app error code
        G-->>C: 429 theo hợp đồng thống nhất
      else Service overload
        A->>D: Query
        D--xA: Unavailable/overloaded
        A-->>G: 503 theo policy
        G-->>C: 503 + Retry-After nếu có
      end
    end
```

Mỗi tầng có thể có **điểm đo và scope khác nhau**. Gateway không nên ghi đè `Retry-After` từ origin thành một giá trị ngắn hơn do không hiểu policy; cũng không nên cộng dồn nhiều `Retry-After` thành header khó parse. Cần **quy tắc precedence** khi nhiều tầng cùng gửi quota hints và error body.

### 16.1. Header hiện diện không đồng nghĩa nguồn đáng tin

Request `X-Forwarded-For`, `X-API-Key`, claims từ token hoặc `X-Tenant-ID` cần được xử lý theo trust boundary tương ứng. Nếu gateway tự chèn `X-Tenant-ID` sau xác thực, backend phải đảm bảo client không tự giả header này từ Internet. Không để attacker tạo nhiều quota identities chỉ bằng cách gửi một field body tùy ý.

### 16.2. Retry-After có thể do intermediary phát

Một `429` có thể xuất phát từ CDN trước khi application thấy request. Client không được kết luận “backend đã nhìn thấy request nhưng chưa xử lý” chỉ từ status. Với POST, nếu đường đi có retry nội bộ ở gateway, trạng thái commit còn phức tạp hơn; cần **idempotency ở boundary thực hiện side effect** và hợp đồng khi upstream timeout.

## 17. Error body: Problem Details và những trường cần ổn định

Problem Details `application/problem+json` theo RFC 9457 thường có:

| Member | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `type` | URI định danh loại lỗi. | Ổn định để consumer phân nhánh nếu được cam kết. |
| `title` | Tóm tắt dễ đọc. | Không nên dùng làm machine identifier. |
| `status` | HTTP status tham chiếu trong body. | Nên khớp status thực của response. |
| `detail` | Chi tiết của lần lỗi cụ thể. | Không để lộ WAF rule, secret, user khác. |
| `instance` | URI reference nhận diện lần xuất hiện vấn đề. | Không tự là endpoint GET công khai; cân nhắc privacy. |
| `code` | Ví dụ error code riêng của ứng dụng. | **Extension**, không bắt buộc trong RFC. |

Một catalog gợi ý:

| Mã ứng dụng | HTTP | Ý nghĩa | Có nên tự retry? |
| --- | --- | --- | --- |
| `RATE_LIMIT_EXCEEDED` | `429` | Caller vượt rate policy tạm thời. | Có thể sau delay trong budget. |
| `QUOTA_EXHAUSTED` | `429` hoặc mã khác theo contract | Hết quota dài hạn/gói. | Không retry nhanh; chờ reset hoặc xử lý quota. |
| `CONCURRENT_OPERATION_LIMIT` | `429` | Quá nhiều jobs cùng scope. | Sau khi job trước hoàn tất/theo hint. |
| `SERVICE_OVERLOADED` | `503` | Dịch vụ tạm quá tải. | Có thể retry an toàn theo deadline/idempotency. |
| `REQUEST_BODY_TOO_LARGE` | `413` | Request content vượt giới hạn. | Giảm kích thước; không retry y nguyên. |
| `QUERY_COST_EXCEEDED` | `400`/`422` theo thiết kế | Query hợp lệ về cú pháp nhưng vượt cost policy. | Giảm depth/fields/expansion. |

**`retryable` dạng boolean trong JSON nếu có cũng không đủ**: một operation có thể retry an toàn với GET nhưng không an toàn với POST nếu không có idempotency. Client cần kết hợp status, error code, method, operation state và deadline.

## 18. Response khi vượt kích thước hoặc chi phí khác với rate limit

### 18.1. `413 Content Too Large`

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/body-too-large",
  "title": "Nội dung request vượt kích thước hỗ trợ",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE"
}
```

Giải pháp là giảm kích thước payload, upload theo cơ chế được hỗ trợ hoặc điều chỉnh hợp đồng. Nếu điều kiện kích thước **chỉ tạm thời**, RFC 9110 cho phép server dùng `Retry-After` để chỉ thời gian có thể gửi lại. Không mặc định rằng một request 10 MiB sẽ trở nên hợp lệ sau 30 giây nếu mức tối đa luôn là 2 MiB.

### 18.2. `431 Request Header Fields Too Large`

Token quá dài, cookies quá nhiều hoặc headers vượt giới hạn gateway có thể dẫn đến `431`. Client nên giảm headers/cookie bừa bộn theo cơ chế an toàn hoặc dùng access token/profile đúng kích thước; **không cắt bớt chữ ký token** vì như vậy credential sẽ không hợp lệ.

### 18.3. Query cost hoặc số trang quá lớn

```text
GET /v1/orders?limit=100000&expand=customer.orders.items.product
```

Nếu request vi phạm `limit` tối đa hoặc expansion depth allowlist, một **validation error `400`/`422`** có thể phù hợp hơn `429`. `429` dành cho lưu lượng/quota, không phải tên chung cho mọi request tốn kém. Không tự trả một trang bị cắt âm thầm mà vẫn giả là tập đầy đủ.

## 19. Bảo mật và quyền riêng tư của thông tin giới hạn

Quota hints có thể tiết lộ nhiều hơn dự kiến:

- Số lượng request của user/tenant khác nếu counter dùng chung.
- Hoạt động theo thời gian, ví dụ một tài khoản có vừa sử dụng API hay không.
- Các ngưỡng chống dò tài khoản, đăng nhập, CAPTCHA hoặc transaction fraud.
- Thời gian reset và cách chia partition mà attacker có thể lợi dụng để điều chỉnh tải.
- Thông tin định danh nếu key/partition identifier xuất hiện nguyên văn trong header.

**Chỉ trả số liệu mà caller có quyền biết và cần để điều tiết lưu lượng.** Có thể công bố quota của **chính client**, dùng tên policy công khai và không tiết lộ nguyên nhân từ rules bảo mật bí mật.

### 19.1. 429 cũng có thể tạo kênh dò tài khoản

Nếu request đến email tồn tại trả `429` sau ba lần thử còn email không tồn tại trả `200` mãi, response có thể làm lộ sự tồn tại tài khoản. Ở endpoints nhạy cảm, threat model cần xem xét **scope limiter, status, body, timing và hành vi cross-account**.

### 19.2. Không hiển thị nguyên văn backend internals

Tránh body như:

```json
{
  "internalRedisKey": "tenant:client:ip:... ",
  "wafRuleName": "special-bot-detection",
  "databaseShard": "orders-primary-4",
  "rawAccessToken": "<redacted>"
}
```

Đó là **anti-pattern minh họa**. Ngay cả placeholder `<redacted>` nhắc lại tên field credential trong response cũng có thể không cần. Thông tin vận hành chi tiết nên nằm trong hệ thống chẩn đoán được phân quyền, không đưa vào error contract public.

## 20. OpenAPI 3.1: mô tả `429`, `503`, `Retry-After` và Problem Details

Ví dụ dưới đây **không quy định quota toàn cục cho mọi API**. Nó chỉ mô tả các responses và sự kỳ vọng trên một endpoint cụ thể:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: Liệt kê đơn hàng
      description: >
        Giới hạn tốc độ có thể áp theo OAuth client và tenant.
        429 có thể kèm Retry-After dạng delay-seconds hoặc HTTP-date.
        Client dùng backoff có jitter và không vượt retry budget.
        503 thể hiện dịch vụ tạm không sẵn sàng, dù còn quota.
      responses:
        "200":
          description: Trang đơn hàng được trả thành công
          content:
            application/json:
              schema:
                type: object
                properties:
                  items:
                    type: array
                    items:
                      type: object
        "429":
          description: Caller vượt giới hạn lưu lượng được công bố
          headers:
            Retry-After:
              description: >
                Số giây không âm hoặc HTTP-date trước khi thử lại.
                Header có thể vắng mặt.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Dịch vụ tạm thời không sẵn sàng
          headers:
            Retry-After:
              description: Gợi ý thời gian thử lại nếu có.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
          description: Extension riêng của API.
```

OpenAPI **không tự triển khai limiter**, không xác định tất cả policy scope/algorithm và không chứng minh `Retry-After` thật sự được gateway gửi. Các quy tắc này phải được **thực thi, giám sát và kiểm thử trên đường HTTP thực**. Nếu công bố rate-limit header từ một Internet-Draft, nêu rõ phiên bản/cú pháp và quy tắc fallback cho client không hỗ trợ.

## 21. Trải nghiệm người dùng: hoãn thao tác thay vì chỉ báo lỗi

Không phải consumer nào cũng là background worker. App di động, trang quản trị và đối tác CLI cần trình bày trạng thái phù hợp.

| Use case | Hành vi UI/consumer nên cân nhắc |
| --- | --- |
| Auto refresh danh sách | Giãn lịch refresh; giữ dữ liệu cũ với chỉ báo độ mới nếu policy cho phép. |
| Người dùng bấm tìm kiếm liên tục | Debounce/cancel requests còn dư, thông báo thử lại hợp lý. |
| Tải báo cáo lớn | Đề nghị job bất đồng bộ hoặc lịch xuất, không retry ngay. |
| Đồng bộ batch đối tác | Đưa vào queue với retry-after/backoff, idempotency và deadline. |
| Thanh toán/hoàn tiền | Hiển thị “đang xác minh trạng thái”, đối soát operation trước khi gửi lại. |
| Quota ngày đã hết | Thông báo hạn mức và quy trình xử lý/nâng quota, không chạy retry loop 1 giây. |

### 21.1. Không đếm ngược như một cam kết chắc chắn

Nếu server gửi `Retry-After: 30`, UI có thể nói “Có thể thử lại sau khoảng 30 giây” thay vì “Sau 30 giây chắc chắn thành công”. Limits có thể được điều chỉnh vì tải mới hoặc policy khác vẫn đang ràng buộc. Các thông báo tránh khiến người dùng bấm lặp mỗi giây.

### 21.2. Không mất dữ liệu người dùng

Nếu người dùng đã nhập một form dài rồi nhận `429`, client nên giữ nội dung chưa gửi thành công (theo chính sách bảo vệ dữ liệu và thời hạn lưu phù hợp) và cung cấp cách gửi lại an toàn. Đừng tự coi request là thành công hoặc âm thầm loại bỏ nội dung do deadline hết.

## 22. Quan sát, giám sát và cải tiến chính sách

Từ phía provider, cần đo đúng **loại từ chối**:

| Metric | Câu hỏi |
| --- | --- |
| `429` theo endpoint/policy | Policy nào giới hạn nhiều nhất, ảnh hưởng consumer nào? |
| `503` theo service/zone | Có tình trạng overload lan truyền không? |
| Latency p50/p95/p99 | Có giảm được tải và giữ SLO cho requests được chấp nhận không? |
| Accepted/rejected units | Quota tính đúng đơn vị và phạm vi không? |
| Burst/throttled queue depth | Queue có tăng không giới hạn hoặc giữ job quá lâu không? |
| Retry amplification | Một request nghiệp vụ tạo bao nhiêu HTTP attempts qua các tầng? |
| Idempotency duplicate rate | Có nhân đôi side effect không, có xử lý key + payload mismatch không? |
| Retry-After compliance | Consumer có tuân theo delay hay cùng retry đồng loạt? |
| Limiter storage health | Counter/lease có lỗi, skew hoặc race không? |
| Abuse indicators | Có truy vấn dò account, nhiều IDs hoặc token bất thường không? |

**Cẩn trọng cardinality và privacy:** không đưa raw access token, email, số điện thoại, user ID hoặc payload làm metric labels không giới hạn. Log cần request correlation IDs, policy code và các thông tin chẩn đoán được phép. Một hệ thống có thể cần audit chi tiết riêng, nhưng quyền đọc/retention phải được kiểm soát.

### 22.1. Không chỉ tối ưu tỷ lệ `429` về 0

`429` không nhất thiết là lỗi hệ thống: nó có thể cho thấy limiter **đang bảo vệ fairness**. Mục tiêu tốt hơn là **SLO của requests được chấp nhận, tỷ lệ abuse bị chặn, số clients hợp lệ chịu ảnh hưởng, retry amplification, chi phí backend và khả năng phục hồi**.

Nếu tăng quota chỉ để giảm số `429` nhưng khiến `503` và database timeout tăng, thiết kế tổng thể có thể tệ hơn.

## 23. Kiểm thử phản hồi vượt giới hạn và retry

| Test | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Giới hạn cơ bản | Gửi vượt quota của một client | `429` đúng error code, không thực thi thao tác bị từ chối theo contract. |
| Dư quota | Request trong giới hạn | Không từ chối nhầm, output đúng quyền. |
| Burst | Burst ngắn theo cấu hình | Hành vi đúng policy, không race làm vượt quá mức được hứa. |
| Concurrent requests | Nhiều requests đua tới cùng quota | Check-consume atomically hoặc sai số nằm trong giới hạn công bố. |
| Multi-tenant | Tenant A vượt quota | Tenant B không bị chặn nếu có partition riêng theo thiết kế. |
| Per-IP behind NAT | Nhiều user dùng chung IP | Đánh giá false positives và fairness. |
| Credential spoof | Client giả `X-Forwarded-For`/`tenantId` | Không tạo quota identity trái quyền. |
| Retry-After seconds | `Retry-After: 30` | Client đợi không sớm hơn thời gian hướng dẫn. |
| Retry-After HTTP-date | Date hợp lệ và clock skew | Parse an toàn, không delay âm hay retry vô hạn. |
| Header lỗi | `Retry-After: foo` | Fallback backoff+jitter, không crash. |
| Header vắng | `429` không có `Retry-After` | Client vẫn giảm tải, không retry ngay vô hạn. |
| Thundering herd | 1.000 clients đồng thời nhận `429` | Jitter/shared limiter tránh spike đồng thời. |
| 503 overload | DB/worker pool quá tải | Phản hồi có thể dùng `503`, limiter không che mất lỗi cơ bản. |
| 413/431 | Payload/header vượt mức | Chọn status đúng, không coi là quota request. |
| Gateway response | Edge trả `429` không phải application | Body/header tuân contract hoặc client có fallback an toàn. |
| POST timeout | Commit thành công nhưng response mất | Client retry theo idempotency, không tạo thêm order/payment. |
| `202` async | Job đã được chấp nhận | Không gửi lại như request chưa được nhận. |
| Introspection/cache | Token invalid hoặc scope khác | Không cho mượn quota identity hoặc dữ liệu của client khác. |
| RateLimit draft | Header theo draft đã chọn | Client parse đúng phiên bản và fallback khi không hiện diện. |
| Security/privacy | Response `429` ở login/recovery | Không lộ account existence hay private limiter keys. |
| Regression | Triển khai limiter mới | Không thay status/schema/semantics đột ngột với client cũ. |

### 23.1. Cần kiểm thử end-to-end, không chỉ unit test counter

Một unit test limiter trả `allowed=false` không chứng minh gateway sẽ trả đúng `429`, hay body Error Details có cùng schema. Cần thử **qua đúng đường HTTP thực** và trong concurrency, đặc biệt nếu application nằm sau CDN, API gateway, service mesh hoặc nhiều regions.

### 23.2. Kiểm thử quá tải không nên gây hỏng môi trường chung

Thực hiện load test có kiểm soát trong môi trường được phép, giới hạn tổng request, deadline, account test và cơ chế dừng. Đừng dùng production tenants thật hoặc payload nhạy cảm để “kiểm thử limiter” mà không có kế hoạch an toàn.

## 24. Case study: đồng bộ đơn hàng tạo retry storm

### 24.1. Bối cảnh

Một đối tác đồng bộ `GET /orders?updatedAfter=...` mỗi 2 giây trên 20 workers. API đặt giới hạn 120 requests/phút cho toàn client application. Mỗi worker lại có một retry handler độc lập: nhận `429` thì thử lại ngay tối đa 5 lần.

Trong phút đầu:

1. 20 workers tạo khoảng 600 requests/phút chỉ tính các requests gốc.
2. API bắt đầu trả `429`.
3. Mỗi worker retry tức thì, tạo thêm nhiều request cùng lúc.
4. Gateway, logs và backend phải xử lý traffic từ các request đã bị từ chối.
5. Một phần `503` xuất hiện khi tài nguyên chung quá tải.
6. Hệ thống giám sát chỉ hiển thị “HTTP error tăng”, không tách `429` theo policy và `503` theo capacity.

### 24.2. Vấn đề về hợp đồng

- Provider chỉ trả `429` mà không có thông tin cách giảm tốc/`Retry-After`.
- Tài liệu quota không nêu scope **theo toàn client**, nên mỗi worker nghĩ mình có quota riêng.
- Client retry nguyên request không delay, không jitter, không shared rate limiter.
- Công cụ giám sát không phân biệt quota exceeded với overload.
- Consumer dùng polling dày thay vì cursor, batching hoặc webhook nếu API hỗ trợ.

### 24.3. Thiết kế lại

**Provider:**

- Công bố hạn mức **theo client application**, unit, window/độ chính xác và endpoint group.
- Trả `429` với Problem Details code ổn định; thêm `Retry-After` khi có ước lượng hợp lý.
- Duy trì overload protection ở hạ tầng và `503` khi nguyên nhân là capacity chung.
- Đảm bảo quota check atomically, nhiều instances dùng chung scope phù hợp.
- Ghi metrics về `429` theo policy và nguyên nhân, không lộ token/tenant PII vào labels.

**Consumer:**

- Dùng **một shared rate limiter/scheduler** cho tất cả 20 workers.
- Lập lịch dựa vào cursor/checkpoint, giảm polling thừa, hỗ trợ phân trang.
- Khi `429`, tôn trọng `Retry-After`, thêm jitter nếu phù hợp và dừng ở retry budget.
- Với `503`, cân nhắc circuit breaker, backoff và health-based retry.
- Chỉ retry POST có side effect khi đã thiết kế idempotency và đối soát.
- Không đổi nhiều API keys hoặc IP nhằm vượt quota đã cam kết; thay vào đó yêu cầu thay đổi hợp đồng năng lực.

### 24.4. Kết quả mong muốn

Traffic được điều tiết theo nhu cầu thật; một vài `429` hợp lệ không biến thành “bão retry”. Provider bảo vệ hệ thống mà vẫn cung cấp tín hiệu đủ để consumer tự giảm tải. Dashboard tách được **hạn mức caller** khỏi **overload của dịch vụ**.

## 25. Bài tập vận dụng

**Bài 1 — Chọn status.** API giới hạn 100 requests/phút cho client A; client A gửi request thứ 101 trong cửa sổ. Service vẫn khỏe. Nên ưu tiên `429` hay `503`? Vì sao?

**Bài 2 — Quá tải chung.** Database hết connection khiến mọi caller bị từ chối tạm thời. Dùng `429` cho từng client có hợp lý hơn `503` không?

**Bài 3 — Header thời gian.** `Retry-After: 15` là giây hay mili-giây? `Retry-After: 15s` có hợp lệ không?

**Bài 4 — HTTP-date.** Response có `Date: Fri, 27 Nov 2026 10:04:30 GMT` và `Retry-After: Fri, 27 Nov 2026 10:05:00 GMT`. Client nên hiểu gì? Có được bảo đảm request sau mốc đó sẽ thành công không?

**Bài 5 — Header vắng.** Client nhận `429` nhưng không có `Retry-After`. Có nên retry tức thì liên tục không? Đề xuất hành vi.

**Bài 6 — Quota theo scope.** Một OAuth client có 10 workers cùng chia hạn mức 120 calls/phút. Mỗi worker có tự được 120 calls/phút không? Cách điều tiết?

**Bài 7 — Request lớn.** Client upload 8 MiB lên endpoint giới hạn 2 MiB. Nên dùng `429` hay `413`? Có ích gì khi gửi `Retry-After: 30` nếu limit cố định?

**Bài 8 — Quota ngày.** API trả `429 QUOTA_EXHAUSTED` khi quota ngày hết. Client lặp retry mỗi giây. Sai ở đâu? Tài liệu cần nói thêm gì?

**Bài 9 — Retry POST.** Client gọi `POST /payments`, bị gateway `504` sau khi upstream đã ghi nhận thanh toán. Có nên tự tạo idempotency key mới và POST lại không?

**Bài 10 — `202`.** API nhận job xử lý, trả `202` cùng `jobId`. Worker chưa xong sau 10 giây. Client nên POST lại hay theo dõi job?

**Bài 11 — Header quota.** Một API trả `X-RateLimit-Reset: 1795773900` mà không nói đơn vị. Client có thể mặc định đây là số milliseconds tính từ epoch không?

**Bài 12 — Draft.** Tại ngày 27/11/2026, các field `RateLimit`/`RateLimit-Policy` của IETF đang ở trạng thái gì? Có nên bắt mọi consumer hiểu chúng như chuẩn đã cố định không?

**Bài 13 — Security.** Endpoint khôi phục tài khoản trả quota remaining khác nhau cho email có/không tồn tại. Rủi ro gì? Cần xem xét scope/header/error body thế nào?

**Bài 14 — Concurrency.** Limit 5 jobs đang chạy khác quota 100 requests/phút ra sao? Nếu một worker crash mà không release slot, hệ thống bị gì?

**Bài 15 — Thông tin công bố.** Provider muốn xuất tên Redis key, ID rule WAF và số request của tenant khác trong `429` để giúp client debug. Có nên không? Thay bằng gì?

**Bài 16 — Cache.** Response `429` có thể được shared cache lưu để trả cho những callers khác không? Vì sao `Cache-Control: no-store` vẫn có ích?

<details>
<summary>Gợi ý đáp án</summary>

1. `429` phù hợp vì client vượt policy được phân bổ; `503` mô tả dịch vụ tạm thời không sẵn sàng do quá tải/bảo trì, không phải lỗi riêng caller.
2. `503` thường phản ánh nguyên nhân đúng hơn; `429` không nên che giấu overload chung thành quota riêng từng client.
3. `15` là **15 giây**; `15s` không đúng cú pháp `delay-seconds` của RFC 9110.
4. Mốc gợi ý cách `Date` 30 giây; chỉ là hướng dẫn, còn quota và capacity có thể thay đổi. Cần tính clock skew/delay và không retry quá deadline.
5. Dùng exponential backoff+jitter, giới hạn retries/deadline; nếu quota dài hạn, chuyển lịch hoặc báo trạng thái thay vì lặp vô hạn.
6. Không nếu scope theo **toàn client application**. Workers phải chia sẻ token bucket/quota scheduler hoặc dùng cơ chế phối hợp chung.
7. `413 Content Too Large`; retry sau 30 giây không giúp payload 8 MiB trở thành hợp lệ khi giới hạn 2 MiB là cố định. Nên giảm/chia payload nếu API hỗ trợ.
8. Quota ngày không phục hồi sau vài giây. Client cần biết reset policy, cách tăng quota và lịch phục hồi; dừng retry nhanh.
9. Không. Response timeout/`504` không chứng minh chưa commit; dùng cùng idempotency key/operation ID để tra cứu, đối soát và chỉ retry theo hợp đồng chống trùng.
10. Theo dõi `/jobs/{id}` hoặc webhook theo contract, không tạo job mới chỉ vì xử lý bất đồng bộ chưa hoàn tất.
11. Không. `X-RateLimit-*` là convention phụ thuộc provider; phải công bố đơn vị, semantics và policy scope.
12. Là **Internet-Draft** đang phát triển, chưa phải RFC cố định vào ngày nêu trong bài. Có thể thử nghiệm theo phiên bản/contract nhưng phải có fallback và theo dõi thay đổi.
13. Có thể suy ra tài khoản có tồn tại qua quota/timing. Cần threat model, generic public response, scopes không làm lộ existence và rate limits/monitoring.
14. Concurrency đếm số công việc **đang hoạt động**; rate limit đếm request/quota trong một khoảng. Slot bị kẹt có thể làm từ chối mãi; cần lease/timeout/recovery.
15. Không công bố dữ liệu nội bộ hoặc quota của bên khác. Trả public problem type/code, delay hint và request correlation ID đã lọc; chi tiết lưu ở kênh hỗ trợ bảo mật.
16. RFC 6585 không cho phép cache lưu `429`; `no-store` thể hiện thêm policy/giúp phòng cấu hình cache sai ở các tầng, đặc biệt khi body có thông tin riêng theo caller.

</details>

## 26. Checklist thiết kế và tích hợp phản hồi vượt giới hạn

1. **Phân loại nguyên nhân:** rate, quota, concurrency, size, query cost, abuse hay overload chung?
2. **Status đúng:** `429`, `503`, `413`, `431` hoặc lỗi validation theo đúng semantics, không gom tất cả vào một mã.
3. **Quy tắc scope:** IP/client/user/tenant/operation/global; khóa nhận diện có đến từ nguồn tin cậy không?
4. **Đơn vị:** requests, cost units, bytes hay jobs; request bị từ chối/replay có tính quota không?
5. **Thời gian:** window/burst/reset có mô tả đủ để client pacing; không hứa reset chính xác khi adaptive?
6. **Response:** có `Retry-After` khi hữu ích, theo đúng seconds hoặc HTTP-date; không công bố số giả?
7. **RateLimit hints:** nếu dùng vendor-specific hoặc Internet-Draft, có mô tả phiên bản, semantics, optional presence và fallback?
8. **Error contract:** `type`/`code` ổn định, `detail` an toàn, không rò internal thresholds/secret/counters của người khác?
9. **Retry policy:** có budget, deadline, jitter, coordination giữa workers và lưu công việc deferred?
10. **Side effects:** POST/PUT/PATCH/DELETE có chống trùng, idempotency, trạng thái operation và xử lý timeout?
11. **Async:** `202` chỉ khi đã chấp nhận công việc; job ID và status endpoint có ý nghĩa rõ?
12. **Gateway:** CDN, WAF, API gateway và app có thống nhất status/headers/correlation; không bỏ qua origin `Retry-After`?
13. **Authorization:** limiter không thay xác thực/phân quyền, và không tự tin identity/tenant/header do client giả?
14. **Privacy:** `429`, quota hints, timing và logs không giúp suy account existence hay hành vi tenant khác?
15. **Storage/concurrency:** atomic consume, distributed counters, lease recovery và timeout có kiểm thử race?
16. **Capacity:** có bảo vệ global overload, circuit breaker, load shedding và cách trả `503` phù hợp?
17. **Testing:** có kiểm thử dưới concurrent load được phép, gateway errors, retry storm, malformed headers và đổi policy?
18. **Observability:** đo `429` theo policy, `503` theo capacity, retry amplification, SLO và ảnh hưởng tới callers hợp lệ?
19. **Compatibility:** thay quota/status/header behavior có đánh giá clients cũ và rollout thông báo không?
20. **UX:** caller có hướng phục hồi hoặc trì hoãn hợp lý, không mất dữ liệu và không retry vô hạn?

## 27. Tài liệu tham khảo và kết luận

- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `429 Too Many Requests` và `431 Request Header Fields Too Large`; quy tắc cache của `429`.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Retry-After`, `503 Service Unavailable`, `413 Content Too Large`, `504 Gateway Timeout` và ngữ nghĩa methods.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache directives và cách tái sử dụng response HTTP.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): cấu trúc lỗi `application/problem+json` và extensions.
- [RFC 9651 — Structured Field Values for HTTP](https://www.rfc-editor.org/rfc/rfc9651): cú pháp Structured Fields mà các đề xuất header mới có thể sử dụng; **không phải RFC định nghĩa quota headers**.
- [IETF Internet-Draft draft-ietf-httpapi-ratelimit-headers-12 (20/11/2026)](https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-ratelimit-headers-12): đề xuất `RateLimit` và `RateLimit-Policy`, vẫn là Internet-Draft tại thời điểm bài viết.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): tài liệu hóa response statuses, headers và schema lỗi.
- [OWASP API Security Top 10 (2023) — API4 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): bảo vệ API khỏi việc tiêu thụ tài nguyên không kiểm soát.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): các hướng bảo vệ REST API, input, authentication và operational controls.

**Điểm ghi nhớ:** **`429`** thông báo caller vượt giới hạn; **`503`** thông báo dịch vụ tạm thời không sẵn sàng; **`Retry-After`** là tín hiệu giúp điều tiết việc thử lại, **không phải cam kết** chắc chắn thành công. Một hợp đồng API tốt cần công bố đủ **scope, units, policy, mã lỗi, hướng phục hồi và điều kiện retry**, đồng thời không tiết lộ thông tin bảo mật nhạy cảm. Client phải dùng **backoff có jitter, retry budget và idempotency** để không biến việc bảo vệ API thành một cuộc khủng hoảng tải mới.
