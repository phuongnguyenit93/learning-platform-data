# Retry với backoff, jitter và phân biệt lỗi có thể thử lại

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **lỗi tạm thời**, **lỗi không nên tự thử lại** và **kết quả không xác định** sau khi gửi yêu cầu mạng.
- Đánh giá khả năng retry dựa trên **loại thao tác, HTTP status, lỗi vận chuyển, hợp đồng API, idempotency** và ngữ cảnh xác thực.
- Giải thích và tính toán **exponential backoff**, **full jitter**, **equal jitter**, giới hạn delay, **Retry-After**, số lần thử và tổng thời gian cho phép.
- Viết retry loop có **cancellation, timeout, budget, logging có kiểm soát**, không vô tình nhân đôi side effect hoặc gây quá tải máy chủ.
- Tổ chức **Kotlin coroutines/Android** và **Swift concurrency/URLSession** cho thao tác mạng ngắn, đồng thời hiểu khi nào cần **WorkManager**, **BackgroundTasks**, outbox và phục hồi sau process death.
- Kiểm thử retry có thể tái hiện bằng **fake clock, fake delay, random xác định, fake HTTP responses**, kể cả mạng ngắt, server trả 429, phản hồi đến muộn và server đã commit nhưng client không biết.
- Thiết kế retry lành mạnh cho một ứng dụng di động dùng SDK gốc, hỗ trợ quyền truy cập, lưu ngoại tuyến và đồng bộ nền.

## 1. Đặt vấn đề: retry không chỉ là “gặp lỗi thì gửi lại”

Trong lĩnh vực **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS gọi API khi người dùng mở danh sách, tải ảnh, lưu bản nháp, gửi phiếu kiểm tra hoặc đồng bộ dữ liệu ngoại tuyến. Kết nối di động có thể chuyển giữa Wi-Fi/4G, bị ngắt ở hầm gửi xe, gặp portal đăng nhập hoặc rơi vào tình trạng backend quá tải.

Khi lỗi xảy ra, một phương án đơn giản như:

~~~text
while requestFailed:
    sendRequestAgain()
~~~

có thể gây ba hậu quả:

1. **Quá tải thêm:** hàng nghìn điện thoại gửi lại đồng loạt ngay khi dịch vụ vừa chậm.
2. **Tạo dữ liệu trùng:** server đã ghi phiếu nhưng response mất; client tưởng lỗi và gửi một yêu cầu tạo mới.
3. **Pin và dữ liệu di động bị tiêu hao:** app thử mãi khi không có kết nối, người dùng đã thoát màn hình hoặc request không còn giá trị.

**Retry là một chính sách có điều kiện**, không phải một vòng lặp vô hạn. Trước khi thử lại, phải trả lời:

- **Đang thử lại thao tác nào?** Đọc dữ liệu, cập nhật có version hay tạo giao dịch?
- **Lỗi thuộc loại nào?** HTTP 429, HTTP 400, timeout, TLS, mất mạng, token hết hạn?
- **Gửi lại có an toàn không?** Backend có idempotency key hoặc conditional update không?
- **Thử lại khi nào?** Theo backoff/jitter, Retry-After hay chờ kết nối quay lại?
- **Thử tối đa bao nhiêu lần và trong bao lâu?** Ai đang sở hữu tác vụ?
- **Lúc dừng thì dữ liệu ở trạng thái gì?** Failed, PendingSync hay UnknownOutcome?

### 1.1. Ba nhóm kết quả quan trọng

| Nhóm | Diễn giải | Hành động điển hình |
| --- | --- | --- |
| **Retryable** | Có khả năng tình trạng tự phục hồi và replay an toàn theo hợp đồng | Chờ có kiểm soát rồi thử lại |
| **Non-retryable / Terminal** | Gửi lại không thay đổi đầu vào/điều kiện khó có thể thành công | Báo lỗi, yêu cầu sửa dữ liệu hoặc xử lý nghiệp vụ |
| **Unknown outcome** | Client không biết server đã commit hay chưa | Đối soát bằng operation ID; chỉ retry khi có bảo vệ idempotency |

Một lỗi vận chuyển như **timeout** không có nghĩa server chưa nhận request. Với yêu cầu **GET**, retry thường ít rủi ro hơn; với một lệnh **POST thanh toán hoặc tạo phiếu**, kết quả không xác định phải được xử lý đặc biệt.

## 2. Quy trình ra quyết định trước khi retry

~~~mermaid
flowchart TD
    FAIL["Request thất bại / không có kết quả chắc chắn"] --> CANCEL{"Tác vụ còn cần? Đã bị cancel?"}
    CANCEL -->|Không| STOP["Dừng và giữ trạng thái phù hợp"]
    CANCEL -->|Có| SAFE{"Replay có an toàn theo hợp đồng?"}
    SAFE -->|Không/Chưa biết| RECON["Không tự gửi lại; đối soát UnknownOutcome"]
    SAFE -->|Có| CLASS{"Lỗi có khả năng phục hồi?"}
    CLASS -->|Không| TERMINAL["Báo lỗi terminal/validation/auth"]
    CLASS -->|Có| BUDGET{"Còn attempts và deadline?"}
    BUDGET -->|Không| PENDING["Dừng online retry, báo trạng thái hoặc giữ outbox"]
    BUDGET -->|Có| WAIT{"Có Retry-After hợp lệ?"}
    WAIT -->|Có| SERVER["Tôn trọng thời điểm server yêu cầu"]
    WAIT -->|Không| CLIENT["Backoff + jitter"]
    SERVER --> DELAY["Chờ có thể hủy; không quay vòng khi offline"]
    CLIENT --> DELAY
    DELAY --> RETRY["Gửi request có cùng operation identity"]
    RETRY --> FAIL
~~~

Sơ đồ mang tính khái niệm. Khi request thành công, luồng rời khỏi vòng retry và trả dữ liệu cho caller. Với **401**, có thể có nhánh **refresh credentials** riêng; đó không đồng nghĩa retry mạng thông thường. Với yêu cầu không an toàn, phải đối soát trước thay vì tự suy rằng không có commit.

### 2.1. Tách trách nhiệm thành năm tầng

| Tầng | Quyết định |
| --- | --- |
| **UI / ViewModel** | Yêu cầu còn phù hợp màn hình không, hiển thị trạng thái gì, cho phép Cancel thế nào |
| **API client** | Gửi request đúng phương thức, timeout, phân loại HTTP/transport, parse Retry-After |
| **Retry policy** | Những lỗi nào thử lại, attempts, delay, jitter, deadline, cancellation |
| **Repository / Outbox** | Giữ thao tác bền vững, revision, request ID, trạng thái chưa xác định |
| **Backend** | Validation, rate limiting, idempotency, transaction, trả status/header có nghĩa |

Không nên đặt toàn bộ retry trong mỗi nút bấm Compose/SwiftUI. Khi giao diện được dựng lại, một logic gửi request nằm trong render có thể tự tạo thêm thao tác mà người dùng không yêu cầu.

## 3. HTTP status: tín hiệu hữu ích, không phải quy tắc tuyệt đối

Một mã HTTP cho biết một phần kết quả ở tầng giao thức. **Chính sách retry còn phụ thuộc method, response body, hợp đồng API và tác động nghiệp vụ**. Các phân loại dưới đây là điểm bắt đầu để thiết kế, không phải lệnh retry mặc định mọi API.

### 3.1. Những mã thường không retry nguyên trạng

| HTTP status | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| **400 Bad Request** | Yêu cầu không hợp lệ | Sửa payload hoặc client; không lặp nguyên yêu cầu |
| **401 Unauthorized** | Chưa có xác thực hợp lệ | Có thể refresh token **một lần** nếu hợp đồng cho phép, rồi thử lại có kiểm soát |
| **403 Forbidden** | Không có quyền truy cập | Không retry nguyên trạng; kiểm tra quyền/role |
| **404 Not Found** | Không tìm thấy tài nguyên | Thường không retry; có ngoại lệ khi API quy định eventual consistency |
| **405 Method Not Allowed** | Không hỗ trợ phương thức | Sửa request/client |
| **409 Conflict** | Xung đột trạng thái nghiệp vụ | Đọc lại/merge/resolve conflict; không retry mù |
| **412 Precondition Failed** | Điều kiện version/ETag không đúng | Làm mới version và xử lý xung đột |
| **413 Content Too Large** | Payload vượt giới hạn | Giảm/chia payload theo hợp đồng; retry nguyên trạng thường vô ích |
| **415 Unsupported Media Type** | Content-Type không được hỗ trợ | Sửa định dạng request |
| **422 Unprocessable Content** | Payload có lỗi theo quy tắc server | Sửa dữ liệu; không gửi lặp |
| **501 Not Implemented** | Server không hỗ trợ chức năng đã yêu cầu | Không coi là lỗi quá tải tạm thời mặc định |
| **505 HTTP Version Not Supported** | Không hỗ trợ phiên bản giao thức | Cần sửa thương lượng giao thức/client |

**401 không đồng nghĩa cứ refresh token liên tục.** Nếu refresh thất bại, refresh token bị thu hồi hoặc user cần đăng nhập, phải dừng và xử lý phiên đăng nhập. Nhiều request cùng nhận 401 cần tránh tự khởi chạy nhiều refresh song song gây bão token.

**404 và 409 có thể là tạm thời trong những API đặc biệt**, chẳng hạn đọc tài nguyên ngay sau khi một hệ thống phân tán nhận ghi, nhưng ngoại lệ đó phải được backend mô tả và có giới hạn. Không đưa chúng vào retry mặc định cho mọi request.

### 3.2. Những mã có thể đáng thử lại

| HTTP status | Vì sao có thể tạm thời | Điều kiện/thận trọng |
| --- | --- | --- |
| **408 Request Timeout** | Server không nhận trọn request đúng hạn | Replay phải an toàn; với write cần xem kết quả có thể không rõ |
| **425 Too Early** | Server muốn tránh xử lý request có nguy cơ replay ở pha giao thức | Chỉ retry theo cơ chế an toàn/hợp đồng; không dùng để bỏ qua vấn đề replay |
| **429 Too Many Requests** | Bị rate-limit | Ưu tiên Retry-After và quota; không lập tức gửi lại |
| **500 Internal Server Error** | Có thể là lỗi ngắn hạn | Không chắc tạm thời; server có thể đã ghi dữ liệu trước khi lỗi |
| **502 Bad Gateway** | Gateway nhận phản hồi không hợp lệ từ upstream | Backoff/jitter và replay an toàn |
| **503 Service Unavailable** | Dịch vụ tạm không sẵn sàng/bảo trì | Tôn trọng Retry-After nếu có |
| **504 Gateway Timeout** | Gateway đợi upstream quá lâu | Với write, upstream có thể đã commit dù gateway timeout |

Không phải **mọi 5xx đều retry**. Ví dụ lỗi cấu hình kéo dài sẽ không tự phục hồi khi client gửi 10 lần liên tiếp. Thường chỉ retry một **allowlist được kiểm chứng**, có attempts, delay và deadline.

Một số backend trả lỗi domain bằng **200** và nội dung **errorCode**: client phải tuân thủ hợp đồng cụ thể, nhưng nếu có thể, API nên dùng status/body nhất quán để dễ quan sát.

### 3.3. Bảng phân loại theo loại request

| Request | 503 hoặc timeout | 409/412 | 400/422 |
| --- | --- | --- | --- |
| **GET /inspections** | Thường có thể retry với budget | Theo hợp đồng đọc | Không retry nguyên trạng |
| **PUT /drafts/{id}** với version | Có thể retry **nếu server bảo đảm idempotency/conditional semantics** | Đọc lại, giải quyết conflict | Sửa payload |
| **POST /inspections** không có idempotency key | **Không tự replay** khi kết quả có thể chưa rõ | Xử lý nghiệp vụ | Sửa dữ liệu |
| **POST /inspections** với key được backend bảo đảm | Có thể replay cùng key, payload và scope theo contract | Đối soát key/version nếu conflict | Sửa payload hoặc dừng |
| **DELETE /drafts/{id}** | Method có semantics idempotent, nhưng phải xem policy backend và side effects | Xử lý version/điều kiện | Sửa request |

HTTP **idempotent method** nói về hiệu ứng dự kiến khi lặp cùng một yêu cầu theo semantics, **không bảo đảm response của lần thứ hai giống lần đầu**. DELETE có thể trả 204 lần đầu và 404 lần sau; một endpoint có audit/event phụ có thể có hành vi cần thiết kế riêng.

## 4. Lỗi mạng, timeout và TLS: không có HTTP status cũng phải phân loại

Khi không có HTTP response, ứng dụng có thể nhận ngoại lệ từ transport stack. Cần giữ **nguyên nhân có ý nghĩa**, không bắt mọi Exception rồi tự coi retryable.

| Tình huống | Khả năng tạm thời | Hướng xử lý |
| --- | --- | --- |
| Không có kết nối Internet | Có thể hồi phục khi mạng trở lại | Chờ tín hiệu kết nối/OS scheduler; tránh polling gấp |
| Mạng bị ngắt giữa request | Có thể | Retry có điều kiện; kết quả write có thể không xác định |
| **Connect timeout** | Có thể do mạng/server quá tải | Retry nếu replay an toàn; theo dõi timeout policy |
| **Read timeout** | Có thể server đã nhận và xử lý | Với write, xem UnknownOutcome/idempotency |
| DNS tạm không phân giải được | Tùy nguyên nhân | Không retry vô hạn; kiểm tra lỗi DNS thật và network |
| Tên host không tồn tại/cấu hình sai | Thường không tự sửa bằng retry | Sửa endpoint/cấu hình |
| TLS certificate không hợp lệ/không tin cậy | Thường **không retry** | Báo lỗi kết nối bảo mật; không hạ mức bảo mật |
| TLS handshake thất bại tạm thời | Có thể nhưng cần phân biệt loại lỗi | Không gộp với certificate validation error |
| Người dùng hủy Task/coroutine | Không phải lỗi cần retry | Truyền cancellation, dừng thử lại |
| Thiết bị hết bộ nhớ/đầy ổ đĩa | Retry mạng không giúp | Xử lý tài nguyên, không lặp request vô ích |

**Không vô hiệu hóa kiểm tra TLS/certificate pinning chỉ để yêu cầu retry thành công.** Lỗi xác thực máy chủ cần được xử lý như vấn đề bảo mật/cấu hình, không phải lý do tự chuyển sang HTTP.

### 4.1. Timeout ở những giai đoạn khác nhau

~~~text
DNS -> TCP/TLS connect -> Upload request body -> Server xử lý
    -> Response headers -> Download response body -> Parse -> Local commit
~~~

Một **timeout khi chờ response** có ý nghĩa khác với **không kết nối được trước khi gửi dữ liệu**. Tuy vậy, client thường **không thể chứng minh chắc chắn server chưa nhận write** chỉ dựa vào loại exception. Vì vậy, không viết logic “timeout = chưa commit” cho mọi request.

### 4.2. Tình trạng có mạng không bảo đảm endpoint truy cập được

Android ConnectivityManager và iOS Network framework/**NWPathMonitor** có thể cung cấp tín hiệu về đường mạng. Nhưng:

- Đường mạng có thể hợp lệ nhưng captive portal/DNS/server vẫn lỗi.
- Tín hiệu online có thể thay đổi trước khi request thực sự bắt đầu.
- Quá trình chuyển Wi-Fi ↔ dữ liệu di động có thể làm socket cũ thất bại.
- Không nên gọi các API kiểm tra kết nối rồi coi đó là bằng chứng request sẽ thành công.

Mạng sẵn sàng là **gợi ý để lên lịch retry**, không thay thế kết quả request thực tế. Khi offline lâu, giữ yêu cầu bền vững trong outbox thay vì chạy một coroutine delay kéo dài vô thời hạn.

## 5. Retry phải bắt đầu từ replay safety và idempotency

### 5.1. Safe, idempotent và non-idempotent là ba thuộc tính liên quan nhưng khác nhau

- **Safe method** như GET/HEAD theo semantics HTTP không được yêu cầu thay đổi trạng thái nghiệp vụ theo ý định của client.
- **Idempotent method** như GET, PUT, DELETE theo HTTP semantics có tác dụng dự kiến không tăng thêm khi lặp cùng request, dù response hoặc side effects phụ có thể khác.
- **POST/PATCH** có thể hoặc không có idempotency theo **hợp đồng endpoint**; không suy ra an toàn từ tên method.

Ngay cả với một PUT theo chuẩn, server cụ thể có thể chạy logic phụ có hiệu ứng ngoài ý muốn. Client phải biết **hợp đồng nghiệp vụ** trước khi bật retry tự động cho thao tác nhạy cảm.

### 5.2. Idempotency key cho yêu cầu tạo dữ liệu

Ví dụ tạo phiếu:

~~~http
POST /v1/inspections HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 8ba1a58a-77f8-4c35-a67e-6c37b89dd15e

{"draftId":"EQ-204","revision":7,"notes":"Đã kiểm tra"}
~~~

**Idempotency-Key** trong ví dụ chỉ có ý nghĩa khi **backend thực sự hỗ trợ và công bố hợp đồng**: phạm vi key theo user/tenant/endpoint, thời gian lưu key, so khớp payload và kết quả khi cùng key được gửi lại. Header không tự biến mọi POST thành an toàn.

Một retry hợp lệ của **cùng thao tác** cần dùng:

- **Cùng operation ID/idempotency key**.
- **Cùng payload có nghĩa** hoặc cùng payload digest theo contract.
- **Cùng phạm vi định danh** (tài khoản/tenant và endpoint) theo API.
- **Không thay key mỗi lần retry**, vì như vậy backend có thể coi mỗi lần là một lệnh mới.

Nếu người dùng chỉnh sửa phiếu thành **revision 8**, đây có thể là một **thao tác nghiệp vụ mới** với ID mới; không reuse key của revision 7 để gửi payload khác nếu backend cấm.

### 5.3. Timeout sau khi server commit

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Mobile client
    participant API as Backend
    participant DB as Server database
    U->>APP: Hoàn tất phiếu EQ-204
    APP->>API: POST key=X, revision=7
    API->>DB: Commit phiếu
    DB-->>API: Thành công
    Note over API,APP: Response bị mất trên mạng
    APP-->>U: Chưa rõ đã gửi thành công
    APP->>API: Đối soát key X hoặc retry cùng X
    API->>DB: Tra kết quả đã ghi cho X
    DB-->>API: Phiếu đã được tạo
    API-->>APP: Cùng kết quả nghiệp vụ
    APP-->>U: Đã đồng bộ (sau xác nhận)
~~~

Nếu backend **không hỗ trợ** key/đối soát, client không nên tự động replay thao tác có tác động không thể đảo ngược. Cần thiết kế API lại hoặc hiển thị tình trạng **chưa rõ kết quả** và hướng xử lý thủ công phù hợp.

### 5.4. Conditional update và version

Với thao tác sửa dữ liệu:

~~~http
PUT /v1/drafts/EQ-204 HTTP/1.1
If-Match: "revision-7"
Content-Type: application/json

{"notes":"Ghi chú mới"}
~~~

Khi server báo **412 Precondition Failed**, cùng request với ETag cũ thường **không được retry nguyên trạng**; phải lấy version mới, xem nội dung đã thay đổi và giải quyết xung đột. Một lần retry chỉ hợp lệ nếu caller có version hợp lệ và nội dung mới theo chính sách.

Không coi **409 Conflict** là lỗi có thể giải quyết bằng cách đợi 1 giây trong mọi trường hợp.

## 6. Exponential backoff: giảm áp lực khi dịch vụ đang lỗi

### 6.1. Fixed delay, immediate retry và exponential backoff

Giả sử request đầu tiên thất bại:

| Chiến lược | Các khoảng chờ có thể gặp | Rủi ro/lợi ích |
| --- | --- | --- |
| **Immediate retry** | 0, 0, 0, 0 giây | Nhanh khi lỗi rất ngắn, nhưng dễ dồn tải, tiêu pin |
| **Fixed delay** | 1, 1, 1, 1 giây | Đơn giản, nhưng nhiều client có thể đồng bộ nhịp |
| **Linear delay** | 1, 2, 3, 4 giây | Tăng thời gian nghỉ đều |
| **Exponential backoff** | 0,5; 1; 2; 4 giây | Giảm tần suất thử dần, thích hợp nhiều lỗi thoáng qua |
| **Capped exponential backoff** | 0,5; 1; 2; 4; 8; 8 giây | Không kéo dài delay vô hạn |

Với **base delay** \(B\), **maximum delay** \(C\), số lần thất bại liên tiếp \(k \geq 1\), delay danh nghĩa trước **lần gửi tiếp theo** là:

\[
D_k=\min\left(C,\ B\cdot 2^{k-1}\right).
\]

Ví dụ \(B=500\text{ ms}\), \(C=8\,000\text{ ms}\):

| Thất bại thứ \(k\) | \(D_k\) |
| --- | ---: |
| 1 | 500 ms |
| 2 | 1.000 ms |
| 3 | 2.000 ms |
| 4 | 4.000 ms |
| 5 | 8.000 ms |
| 6 | 8.000 ms (đã chạm cap) |

**Đếm đúng attempts:** nếu **maxAttempts = 5** tính cả **lần gửi đầu tiên**, chỉ có tối đa **4 lần chờ** giữa các lần gửi. Bảng sáu mốc ở trên minh họa chuỗi backoff, không có nghĩa mọi chính sách phải thử sáu lần.

### 6.2. Vì sao exponential backoff chưa đủ?

Nếu 50.000 điện thoại cùng nhận 503 tại 10:00:00 và đều chờ:

~~~text
10:00:00   hàng loạt request thất bại
10:00:00.5 tất cả thử lại
10:00:01.5 tất cả thử lại
10:00:03.5 tất cả thử lại
~~~

Thậm chí backoff tăng dần vẫn tạo **những đợt request cùng nhịp**. Jitter làm thời gian chờ của các client khác nhau, giúp phân tán tải.

## 7. Jitter: thêm ngẫu nhiên có kiểm soát

### 7.1. Full jitter

Với delay danh nghĩa \(D_k\), chọn:

\[
J_k \sim \mathrm{Uniform}(0,D_k).
\]

Nghĩa là mỗi lần thử lại chờ ngẫu nhiên từ 0 đến \(D_k\). Với lựa chọn đều liên tục lý tưởng:

\[
\mathbb{E}[J_k] = \frac{D_k}{2}.
\]

Trong code millisecond, có thể lấy một số nguyên ngẫu nhiên trong khoảng **[0, D_k]**. Do có thể lấy 0, chính sách thực tế phải có **giới hạn tổng attempts/deadline** và cân nhắc một khoảng chờ tối thiểu khi môi trường yêu cầu; không để vòng retry chạy vô hạn.

### 7.2. Equal jitter

Một biến thể giữ ít nhất nửa khoảng chờ:

\[
J_k=\frac{D_k}{2}+\mathrm{Uniform}\!\left(0,\frac{D_k}{2}\right).
\]

Khoảng chờ nằm xấp xỉ **[D_k/2, D_k]**, kỳ vọng khoảng **3D_k/4** trong mô hình đều liên tục. Equal jitter hữu ích khi muốn hạn chế những lần retry gần như ngay lập tức, đổi lại thời gian trung bình dài hơn full jitter.

### 7.3. Decorrelated jitter

Một biến thể khác dùng delay thực tế trước đó \(J_{k-1}\):

\[
J_k=\min\left(C,\ \mathrm{Uniform}(B,3J_{k-1})\right).
\]

Thường khởi đầu \(J_0=B\). Đây là **một họ chiến lược có yếu tố ngẫu nhiên theo delay trước**, không phải chuẩn bắt buộc. Với hệ thống dễ bị quá tải, cần so sánh hành vi tổng thể, giới hạn max attempts và bảo đảm không tạo các đợt retry bất thường.

### 7.4. Bảng minh họa full jitter

Với \(B=500\text{ ms}\), \(C=8\,000\text{ ms}\):

| Thất bại thứ \(k\) | Delay danh nghĩa | Full jitter có thể nằm trong | Một giá trị ngẫu nhiên minh họa |
| --- | ---: | --- | ---: |
| 1 | 500 ms | 0–500 ms | 200 ms |
| 2 | 1.000 ms | 0–1.000 ms | 650 ms |
| 3 | 2.000 ms | 0–2.000 ms | 1.350 ms |
| 4 | 4.000 ms | 0–4.000 ms | 3.100 ms |
| 5 | 8.000 ms | 0–8.000 ms | 6.000 ms |

Nếu chính sách cho phép đủ sáu lần gửi, năm lần chờ minh họa cộng thành **11.300 ms**. Đây là **giá trị ví dụ để tính toán**, không phải kết quả đo thực hay các giá trị mà một random generator phải sinh.

**Chọn kiểu jitter theo đặc thù dịch vụ** thay vì thần thánh hóa một công thức. Với API có rate-limit rõ, **Retry-After** có thể quan trọng hơn lịch backoff cục bộ.

### 7.5. Tránh overflow và random khó kiểm thử

Code production cần:

- Chặn overflow khi nhân \(B \cdot 2^k\), tốt hơn là **tăng delay tuần tự rồi cap**.
- Không sinh giá trị vượt cap hoặc vượt kiểu số nguyên khi đổi ms sang ns.
- **Inject random generator** hoặc hàm sinh jitter trong unit test để kết quả có thể tái hiện.
- Không lưu seed của một generator ngẫu nhiên dùng bảo mật vào logger chỉ để debug. Retry jitter thông thường **không đòi cryptographic randomness**, nhưng operation ID/idempotency key cần khả năng duy nhất và hợp đồng riêng.
- Dùng **monotonic clock** khi đo elapsed duration; đồng hồ wall clock có thể bị người dùng/NTP chỉnh.

## 8. Retry-After và rate limiting

### 8.1. Server có thể biết rõ hơn client về thời gian chờ

HTTP **Retry-After** thường xuất hiện cùng 429 hoặc 503; header có thể là:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
~~~

Ở đây **120 là số giây**, không phải mili giây.

Một biểu diễn khác là HTTP-date:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Dec 2026 04:00:00 GMT
~~~

Client phải parse theo cú pháp header của giao thức, không dùng DateFormatter tùy theo locale người dùng. Khi nhận một HTTP-date, đổi thành **khoảng chờ tương đối không âm** dựa trên thời gian nhận phản hồi và xử lý sai lệch đồng hồ khi cần.

**Không có header không đồng nghĩa được retry ngay.** Khi thiếu Retry-After, dùng chính sách backoff/jitter cục bộ; khi header sai, không crash mà quay về policy mặc định hoặc dừng nếu quá rủi ro.

### 8.2. Kết hợp Retry-After và local backoff

Một cách thiết kế bảo thủ:

\[
W_k=\max\left(J_k,\ R_k\right),
\]

trong đó \(R_k\) là thời gian chờ hợp lệ theo server, nếu có; nếu không, \(R_k=0\). Như vậy client không gửi sớm hơn yêu cầu Retry-After.

Ví dụ:

~~~text
Full jitter: 1.300 ms
Retry-After: 12 giây
=> Chờ ít nhất 12 giây, không phải 1.300 ms
~~~

**Không được áp cap 8 giây của exponential backoff để rút Retry-After 120 giây xuống 8 giây** rồi gửi sớm hơn chỉ dẫn server. Nếu thời gian server yêu cầu **vượt tổng budget/deadline của thao tác foreground**, hãy **dừng hoặc chuyển sang lịch bền vững**, không âm thầm vi phạm Retry-After.

### 8.3. Giới hạn và dữ liệu header không đáng tin tuyệt đối

Retry-After có thể thiếu, sai cú pháp, quá lớn hoặc có ngày trong quá khứ. Client nên:

1. Parse **delta-seconds** không âm hoặc **HTTP-date** được hỗ trợ.
2. Kiểm tra overflow, dữ liệu vô lý và độ lệch đồng hồ.
3. Không dùng header làm lý do giữ một màn hình/coroutine foreground sống vài giờ.
4. Đối chiếu với **max elapsed time** và **deadline của nghiệp vụ**.
5. Khi phải dừng, giữ outbox/operation identity phù hợp và báo trạng thái rõ.

Nếu server cung cấp các header quota hoặc rate-limit khác, cần đọc **hợp đồng chính thức của API đó**; không giả định tên/trường/phạm vi reset đều giống nhau giữa các dịch vụ.

### 8.4. 429 khác 401

**429** thường cần giảm tốc độ hoặc chờ quota, còn **401** yêu cầu giải quyết xác thực. Tự refresh token 10 lần sau 429 vừa sai nguyên nhân vừa có thể làm tình trạng xấu hơn. Một chính sách riêng cho token refresh cần:

- Chỉ thực hiện khi API/auth protocol cho phép.
- Giới hạn số lần refresh.
- Điều phối nhiều request 401 bằng **single-flight** hoặc một owner rõ.
- Không log token, và dừng ở trạng thái NeedsAuth nếu refresh không thành công.

**Refresh token thành công không bảo đảm request write có thể replay**: vẫn cần idempotency hoặc outcome check.

## 9. Retry budget: giới hạn attempts, elapsed time và per-attempt timeout

Một policy thực tế có nhiều hơn một tham số:

~~~text
maxAttempts:        4 (gồm lần gọi đầu)
baseDelay:          500 ms
maxBackoffDelay:    8.000 ms
maxElapsed:         30 giây
connectTimeout:     theo client và ngữ cảnh
readTimeout:        theo client và ngữ cảnh
retryableFailures:  allowlist có kiểm tra
replaySafety:       bắt buộc xác định trước
cancelBehavior:     trả cancellation, không coi là lỗi transient
~~~

### 9.1. Attempts không bằng retries

- **maxAttempts=4**: tối đa bốn lần gửi, tức tối đa **ba lần gửi lại**.
- Nếu request đầu tiên thành công: **không retry**.
- Nếu lần thứ tư thất bại: **dừng**, không chờ thêm chỉ để rồi không gửi.

Một sai lầm off-by-one tạo ra **một lần gửi thừa** mỗi khi retry budget cạn.

### 9.2. Tổng deadline khác timeout của từng request

Giả sử mỗi lần gọi có timeout 20 giây, retry tối đa bốn lần và thêm backoff. Nếu không có **max elapsed/deadline**, một thao tác tưởng là nhanh có thể giữ người dùng hơn một phút.

Cần cả:

- **Per-attempt timeout:** một request không chờ vô hạn.
- **Overall deadline/budget:** tổng vòng thử không vượt thời gian phù hợp.
- **Cancellation:** khi caller không còn cần kết quả, dừng nhanh.
- **Durability:** nếu thao tác cần thử nhiều giờ hoặc sau khi app đóng, dùng outbox/scheduler chứ không kéo dài một UI task.

Một retry loop đơn giản chỉ kiểm tra deadline **sau khi attempt kết thúc** vẫn có thể vượt tổng thời gian nếu **một attempt đơn lẻ** kéo dài quá deadline. Để đặt deadline chặt, truyền **remaining time** vào timeout của request hoặc dùng cơ chế timeout phù hợp, đồng thời xét hệ quả **unknown outcome** cho write.

### 9.3. Retry storm và khuếch đại nhiều tầng

Ví dụ API client thử tối đa 3 lần, repository thử toàn bộ client tối đa 4 lần và worker lặp toàn bộ repository tối đa 5 lần:

\[
3\times4\times5=60
\]

Trong trường hợp xấu, **một ý định nghiệp vụ** có thể gây tới **60 lần gọi thấp nhất**, chưa tính người dùng bấm thêm hoặc các thiết bị khác.

Giải pháp:

- Xác định **tầng sở hữu retry** cho từng loại request.
- Nếu có retry ở nhiều tầng, phải có **budget tổng** và ý nghĩa rõ cho mỗi tầng.
- Với outbox, worker là nơi điều phối những lần thử **bền vững**, còn HTTP client nên tránh retry độc lập không giới hạn.
- Backend có rate limits và thông tin Retry-After; client cần tự giới hạn tốc độ và concurrency.
- Theo dõi **retry amplification ratio**, không chỉ request success rate.

### 9.4. Circuit breaker và bulkhead là công cụ khác

- **Retry**: thử lại có kiểm soát một lỗi có thể phục hồi.
- **Circuit breaker**: tạm ngừng gọi dịch vụ đang liên tục lỗi để không tạo thêm tải, có trạng thái phục hồi theo policy.
- **Bulkhead/concurrency limit**: giới hạn số tác vụ cùng dùng một resource.
- **Rate limiter**: giới hạn tốc độ gửi.

Chúng bổ sung nhau. Một circuit breaker mở không tự làm dữ liệu trong outbox mất đi; retry policy phải trả trạng thái phù hợp để scheduler thử sau.

## 10. Android/Kotlin: retry loop có cancellation và full jitter

### 10.1. Thiết kế typed result

Không nên viết **catch(Exception) { retry }**. Một API adapter nên chuyển lỗi HTTP/transport thành nhóm có nghĩa, còn **CancellationException** phải được truyền qua.

~~~kotlin
sealed interface NetworkFailure {
    data class Http(
        val status: Int,
        val retryAfterMs: Long? = null
    ) : NetworkFailure

    data class Transport(
        val kind: TransportKind
    ) : NetworkFailure
}

enum class TransportKind {
    CONNECTION_LOST,
    CONNECT_TIMEOUT,
    READ_TIMEOUT,
    OFFLINE,
    TLS_CERT_INVALID,
    OTHER
}

sealed interface Attempt<out T> {
    data class Success<T>(val value: T) : Attempt<T>
    data class Failed(val reason: NetworkFailure) : Attempt<Nothing>
}
~~~

Ví dụ giả định Kotlin hỗ trợ **sealed interface**; với project cũ có thể dùng **sealed class**. Những loại lỗi này là dữ liệu ở tầng networking, không mang ý nghĩa chắc chắn “server đã/ chưa commit”.

### 10.2. Phân loại retryable có chủ đích

~~~kotlin
fun canRetryFailure(failure: NetworkFailure): Boolean =
    when (failure) {
        is NetworkFailure.Http ->
            failure.status in setOf(
                408, 425, 429, 500, 502, 503, 504
            )

        is NetworkFailure.Transport ->
            failure.kind in setOf(
                TransportKind.CONNECTION_LOST,
                TransportKind.CONNECT_TIMEOUT,
                TransportKind.READ_TIMEOUT
            )
    }
~~~

Đây là **allowlist minh họa**. Một app có thể bỏ 425 hoặc 500, hay cần xử lý 404 transient theo hợp đồng cụ thể. Khi **OFFLINE**, ví dụ này **không chạy vòng retry ngắn**, vì nên đợi tín hiệu có mạng hoặc đưa yêu cầu bền vững vào scheduler. Với **TLS_CERT_INVALID**, tuyệt đối không retry như một lỗi ngẫu nhiên nhằm bỏ qua bảo mật.

### 10.3. Code retry được chặn budget

~~~kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlin.random.Random

data class RetryPolicy(
    val maxAttempts: Int = 4,
    val baseDelayMs: Long = 500L,
    val maxDelayMs: Long = 8_000L,
    val maxElapsedMs: Long = 30_000L
) {
    init {
        require(maxAttempts > 0)
        require(baseDelayMs > 0)
        require(maxDelayMs >= baseDelayMs)
        require(maxDelayMs <= 86_400_000L)
        require(maxElapsedMs > 0)
    }
}

suspend fun <T> retryCall(
    policy: RetryPolicy,
    replayGuaranteed: Boolean,
    nowMs: () -> Long,
    perform: suspend () -> Attempt<T>,
    pause: suspend (Long) -> Unit = { delay(it) },
    random: Random = Random.Default
): Attempt<T> {
    val startMs = nowMs()
    var attemptNumber = 1
    var nominalDelayMs = policy.baseDelayMs

    while (true) {
        currentCoroutineContext().ensureActive()
        val result = perform()
        if (result is Attempt.Success) return result

        val failure = (result as Attempt.Failed).reason
        if (!replayGuaranteed ||
            !canRetryFailure(failure) ||
            attemptNumber >= policy.maxAttempts
        ) {
            return result
        }

        val localJitterMs = random.nextLong(
            from = 0L,
            until = nominalDelayMs + 1L
        )

        val serverDelayMs = (
            failure as? NetworkFailure.Http
        )?.retryAfterMs?.coerceAtLeast(0L) ?: 0L

        val waitMs = maxOf(localJitterMs, serverDelayMs)
        val elapsedMs = (nowMs() - startMs).coerceAtLeast(0L)
        val remainingMs = policy.maxElapsedMs - elapsedMs

        if (remainingMs <= 0L || waitMs >= remainingMs) {
            return result
        }

        pause(waitMs)  // Suspend; delay mặc định có thể bị cancel.
        attemptNumber += 1
        nominalDelayMs = minOf(
            policy.maxDelayMs,
            nominalDelayMs * 2L
        )
    }
}
~~~

### 10.4. Đọc đúng hợp đồng của ví dụ

1. **replayGuaranteed=true** chỉ khi operation **thật sự được phép replay** theo semantics/hợp đồng backend; không đặt true cho POST chỉ vì muốn retry.
2. **perform** có trách nhiệm biến lỗi HTTP/transport được dự kiến thành **Attempt.Failed**, nhưng **không bắt nuốt CancellationException**. Nó cũng cần timeout riêng; retryCall chỉ đo elapsed sau mỗi attempt.
3. **nowMs** phải là **monotonic elapsed-time source**. Trên Android có thể truyền **{ SystemClock.elapsedRealtime() }** sau khi import **android.os.SystemClock**. Không truyền **System.currentTimeMillis()** làm đồng hồ tính elapsed nếu người dùng/NTP có thể đổi giờ.
4. **pause** được inject để test. Mặc định **delay** không chặn thread và hỗ trợ cancellation.
5. **random** được inject nên test có thể dùng **Random(seed)** hoặc cơ chế jitter cố định.
6. Code cho phép **waitMs=0** theo full jitter; lần thử vẫn bị giới hạn attempts. Một sản phẩm cần giảm tải cao có thể thêm min-delay policy có căn cứ.
7. **maxDelayMs** được giới hạn để tránh overflow khi nhân 2. **Retry-After** không bị ép xuống maxDelayMs; nếu server yêu cầu chờ lâu hơn remaining budget, vòng lặp **dừng** thay vì vi phạm.
8. Return **Attempt.Failed** khi dừng **không đủ để biết server đã commit write chưa**. Caller/repository phải giữ trạng thái **UnknownOutcome/NeedsReconcile** nếu có khả năng đã commit.

Đây là một **retry primitive** để dạy thuật toán, không phải HTTP SDK hoàn chỉnh: production cần classify lỗi chính xác, gắn operation ID, per-attempt timeout, deadline chặt nếu cần, phân quyền/auth, logs, telemetry và integration test.

### 10.5. Không gọi API trong một StateFlow.update

Sai:

~~~kotlin
state.update { previous ->
    api.submitInspection(previous.draftId) // Side effect sai vị trí.
    previous.copy(syncStatus = "Sending")
}
~~~

Lambda update có thể được đánh giá lại khi có tranh chấp cập nhật; việc gọi API trong đó có nguy cơ tạo side effect lặp. Thay vào đó, event handler gọi **use case/outbox** theo một operation ID, rồi state owner quan sát repository:

~~~text
SubmitClicked
  -> use case kiểm tra quyền/validation
  -> transaction tạo outbox record với operation ID
  -> scheduler lên lịch nếu phù hợp
  -> worker gửi/đối soát
  -> repository phát Pending/Syncing/Synced/Failed
  -> Compose chỉ render state
~~~

## 11. Swift/iOS: URLSession, Task.sleep và chính sách retry cho GET

**Swift concurrency** cho phép diễn đạt các request bất đồng bộ bằng **async/await**; **URLSession** thực hiện network I/O, còn **Task.sleep** cho phép chờ mà không chặn main thread. Tuy nhiên, **@MainActor không phải chỗ đặt vòng retry chạy lâu** và **Task.sleep không duy trì công việc qua process death**.

### 11.1. Phân biệt HTTP error với URLError

Trong Swift:

~~~swift
import Foundation

struct APIHTTPError: Error {
    let statusCode: Int
}

struct RetryDeadlineExceeded: Error {}

func retryableStatus(_ status: Int) -> Bool {
    [408, 429, 500, 502, 503, 504].contains(status)
}

func retryableTransport(_ error: URLError) -> Bool {
    switch error.code {
    case .timedOut, .networkConnectionLost, .cannotConnectToHost:
        return true
    default:
        return false
    }
}
~~~

Đây là **allowlist minh họa cho GET**; không tự coi **.notConnectedToInternet** là lý do retry ngắn liên tục. Khi offline, thường tốt hơn là dừng tác vụ foreground, giữ cache/outbox rồi chờ tín hiệu hoặc lịch nền.

Nếu URLSession trả HTTP response 503, **đó không phải nhất thiết một URLError**; app cần kiểm tra **HTTPURLResponse.statusCode**. Ngược lại, lỗi TLS certificate có thể xuất hiện trước khi có HTTP response.

### 11.2. Parse Retry-After cơ bản trong Swift

~~~swift
import Foundation

func retryAfterMilliseconds(
    _ header: String?,
    now: Date = Date()
) -> UInt64? {
    guard let header else { return nil }
    let value = header.trimmingCharacters(in: .whitespacesAndNewlines)

    if let seconds = UInt64(value) {
        return seconds > UInt64.max / 1_000
            ? UInt64.max
            : seconds * 1_000
    }

    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: "en_US_POSIX")
    formatter.timeZone = TimeZone(secondsFromGMT: 0)!
    formatter.dateFormat = "EEE, dd MMM yyyy HH:mm:ss 'GMT'"
    formatter.isLenient = false

    guard let date = formatter.date(from: value) else {
        return nil
    }

    let remainingSeconds = max(0, date.timeIntervalSince(now))
    if remainingSeconds > Double(UInt64.max / 1_000) {
        return UInt64.max
    }
    return UInt64(remainingSeconds * 1_000)
}
~~~

Hàm trên nhận **delta-seconds** hoặc dạng **IMF-fixdate** thường gặp của HTTP-date. Một HTTP parser production có thể phải hỗ trợ những dạng HTTP-date cũ còn được giao thức chấp nhận; không dùng ví dụ này như một parser HTTP-date đầy đủ. **Không dùng DateFormatter có locale mặc định của người dùng để parse header HTTP.**

Đối với HTTP-date, nguồn clock wall-time có thể lệch so với server; implementation production cần cân nhắc header **Date**, thời điểm nhận response và chính sách clock skew. Sau khi chuyển thành một khoảng chờ tương đối, nên dùng monotonic clock để theo dõi thời gian retry đã trôi qua.

### 11.3. Ví dụ retry GET có giới hạn

~~~swift
import Foundation

func fetchGetWithRetry(
    url: URL,
    session: URLSession = .shared,
    maxAttempts: Int = 4,
    uptimeSeconds: () -> TimeInterval = {
        ProcessInfo.processInfo.systemUptime
    },
    jitter: (UInt64) -> UInt64 = {
        UInt64.random(in: 0...$0)
    },
    sleepMilliseconds: (UInt64) async throws -> Void = {
        try await Task.sleep(nanoseconds: $0 * 1_000_000)
    }
) async throws -> Data {
    precondition(maxAttempts > 0)
    let startTime = uptimeSeconds()
    let overallBudgetSeconds: TimeInterval = 30
    var nominalDelayMs: UInt64 = 500

    for attempt in 1...maxAttempts {
        try Task.checkCancellation()

        let remainingSeconds =
            overallBudgetSeconds - (uptimeSeconds() - startTime)
        guard remainingSeconds > 0 else {
            throw RetryDeadlineExceeded()
        }

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.timeoutInterval = min(10, remainingSeconds)
        var serverDelayMs: UInt64 = 0

        do {
            let (data, response) = try await session.data(for: request)
            guard let http = response as? HTTPURLResponse else {
                throw URLError(.badServerResponse)
            }

            if (200..<300).contains(http.statusCode) {
                return data
            }

            guard retryableStatus(http.statusCode),
                  attempt < maxAttempts else {
                throw APIHTTPError(statusCode: http.statusCode)
            }

            serverDelayMs =
                retryAfterMilliseconds(
                    http.value(forHTTPHeaderField: "Retry-After")
                ) ?? 0
        } catch let error as URLError {
            guard retryableTransport(error),
                  attempt < maxAttempts else {
                throw error
            }
        }

        let localDelayMs = min(
            jitter(nominalDelayMs),
            nominalDelayMs
        )
        let waitMs = max(localDelayMs, serverDelayMs)
        let budgetRemainingMs =
            (overallBudgetSeconds -
                (uptimeSeconds() - startTime)) * 1_000

        guard budgetRemainingMs > 0,
              Double(waitMs) < budgetRemainingMs else {
            throw RetryDeadlineExceeded()
        }

        try await sleepMilliseconds(waitMs)
        nominalDelayMs = min(8_000, nominalDelayMs * 2)
    }

    throw RetryDeadlineExceeded()
}
~~~

Ví dụ dùng **GET** để giữ replay safety dễ hiểu. Lý do:

- Chỉ retry status trong allowlist và một vài transport failures; lỗi terminal được ném ngay.
- URLSession trả lỗi **.cancelled** thì không thuộc allowlist, nên được truyền ra thay vì loop retry.
- **Task.sleep** có thể bị cancel; nếu inject một fake sleep, test phải giữ đúng ngữ nghĩa cancellation.
- **uptimeSeconds** dùng monotonic elapsed time, được inject để test.
- **Retry-After** không bị cắt xuống cap 8 giây của backoff; nếu chờ lâu quá budget thì dừng.
- **request.timeoutInterval** được giới hạn theo remaining budget ở đầu attempt.
- **maxAttempts** tính cả lần đầu; vòng lặp không delay sau attempt cuối.

**Giới hạn của snippet:** Không xử lý hết các dạng HTTP-date và clock skew, không parse body/error code, chưa có metrics, rate limiter, caching hay deadline tuyệt đối được truyền từ caller. Một attempt có thể vượt budget do độ trễ xử lý/hệ thống; ví dụ không tự cưỡng chế deadline cho mọi đoạn code ngoài URLSession. Trong production cần kết hợp cấu hình URLSession, error mapping, deadline policy và contract API.

### 11.4. Không dùng lại hàm GET cho POST chỉ bằng đổi method

Nếu sửa **request.httpMethod = "POST"** trong đoạn trên nhưng không bổ sung **operation ID/idempotency**, một timeout sau khi backend commit có thể khiến dữ liệu bị tạo trùng. Một write retry cần được thiết kế thành use case riêng với outbox và hợp đồng server.

## 12. Auth, cache và lỗi domain: những trường hợp không nên gộp vào backoff

### 12.1. Token hết hạn không giống dịch vụ quá tải

Một API có thể trả 401 vì access token hết hạn. Nếu hệ thống có refresh token:

~~~mermaid
flowchart TD
    REQ["Gửi request có token hợp lệ hiện tại"] --> RES{"HTTP status"}
    RES -->|2xx| OK["Success"]
    RES -->|401| REF{"Đã thử refresh cho phiên này?"}
    REF -->|Có| AUTH["NeedsAuth / dừng"]
    REF -->|Chưa| ONE["Single-flight refresh token"]
    ONE --> GOOD{"Refresh thành công?"}
    GOOD -->|Không| AUTH
    GOOD -->|Có| SAFE{"Original request có thể replay?"}
    SAFE -->|Có| ONCE["Replay có kiểm soát, giới hạn"]
    SAFE -->|Không| CHECK["Đối soát/không tự replay write"]
    RES -->|429/5xx retryable| POLICY["Retry policy với budget"]
    RES -->|4xx terminal| ERROR["Thông báo/sửa dữ liệu"]
~~~

Đừng dùng **backoff nhiều lần cho 401** nếu nguyên nhân là token bị thu hồi. Đừng cho nhiều request 401 tự refresh song song với cùng refresh token nếu backend chỉ hỗ trợ rotate token một lần; dùng auth owner/single-flight theo hợp đồng.

### 12.2. Cache có thể đáp ứng UX tốt hơn retry

Với request **GET danh sách phiếu**, khi mạng yếu có thể:

- Hiển thị dữ liệu đã lưu local với nhãn **“Đang dùng dữ liệu đã lưu”** hoặc thời điểm cập nhật.
- Thử refresh nhẹ trong budget.
- Nếu lỗi tạm thời, giữ dữ liệu local và thông báo phù hợp.
- Khi kết nối phục hồi, cập nhật từ repository và giải quyết version.

Không cần giữ màn hình spinner vô hạn cho đến khi retry thành công. **Cache không làm dữ liệu tự trở thành mới nhất**; UI nên phân biệt dữ liệu cũ với lỗi tải/đồng bộ.

### 12.3. Lỗi parse JSON và lỗi schema

Nếu API trả 200 nhưng response thiếu trường bắt buộc, retry liên tục cùng endpoint có thể không giải quyết nếu hai phía sai hợp đồng. Phân loại thành **schema/decoding failure** và ghi nhận để sửa phiên bản client/backend; chỉ retry nếu có bằng chứng nội dung lỗi là thoáng qua do hệ thống trung gian.

Tránh hiển thị thẳng stack trace hoặc body lỗi có dữ liệu nhạy cảm. Với thiết bị có locale khác, error message gửi từ server cũng nên được chuyển thành **mã lỗi ổn định** và chuỗi người dùng phù hợp trong app khi có thể.

### 12.4. Lỗi quyền truy cập

API trả **403** do thiếu role không trở thành 200 chỉ vì chờ 2 giây. Người dùng có thể cần thay đổi tài khoản/quyền. Với SDK camera hoặc vị trí, permission của hệ điều hành cũng là vấn đề riêng: retry gọi API mà chưa được cấp quyền có thể chỉ tạo thêm lỗi hoặc trải nghiệm khó chịu.

## 13. Android: foreground retry, WorkManager và outbox

### 13.1. Hai loại công việc cần hai vòng đời

| Loại yêu cầu | Chủ sở hữu phù hợp | Ví dụ |
| --- | --- | --- |
| **Foreground/read-only ngắn** | ViewModel/repository coroutine với retry budget ngắn | Tải danh sách phiếu |
| **Lưu bản nháp cục bộ** | Repository/database có transaction | Ghi notes/ảnh; không phải network retry |
| **Đồng bộ sau khi app đóng** | Outbox bền vững + WorkManager khi phù hợp | Gửi phiếu/ảnh lúc có mạng |
| **Công việc bắt buộc có tương tác ngay** | Luồng UI hoặc API phù hợp chính sách OS | Đăng nhập, xác nhận nghiệp vụ |

**ViewModelScope** thường bị cancel khi ViewModel bị clear. Nếu công việc không được phép mất vì điều hướng hay process death, nó phải có **nguồn dữ liệu và lịch chạy bền vững**, không chỉ một coroutine đang sleep.

### 13.2. WorkManager không bảo đảm đúng giây

WorkManager hỗ trợ công việc có thể trì hoãn, điều kiện mạng và retry theo cơ chế hệ thống. Có thể trả **Result.retry()** khi công việc thất bại theo cách có thể hồi phục. Tuy nhiên:

- Hệ điều hành quyết định thời điểm được thực thi trong giới hạn/chính sách, không hứa chạy đúng sau 500 ms.
- Worker có thể được chạy lại hoặc bị dừng; phải thiết kế **idempotent**.
- Trả Result.retry() cho **400/422/403 terminal** sẽ khiến app thử vô ích.
- Không tự sleep nhiều phút bên trong Worker chỉ để chờ Retry-After, nếu có thể lưu nextAttemptAt và điều phối công việc theo chính sách phù hợp.
- Nếu backend yêu cầu đợi lâu, **backoff của scheduler và Retry-After của server là hai nguồn khác nhau**; cần tránh gửi sớm hơn server và tránh nhiều tầng retry độc lập.

### 13.3. Một sơ đồ Worker xử lý outbox

~~~mermaid
flowchart TD
    START["WorkManager gọi SyncWorker"] --> READ["Đọc outbox row có operation ID"]
    READ --> READY{"Đến hạn nextAttemptAt và có điều kiện?"}
    READY -->|Chưa| LATER["Kết thúc/lên lịch lại theo chính sách"]
    READY -->|Rồi| SEND["Gửi cùng key + payload/revision"]
    SEND --> RESPONSE{"Kết quả"}
    RESPONSE -->|Server ack| DONE["Transaction cập nhật Synced"]
    RESPONSE -->|429/503 tạm thời| WAIT["Lưu attempts/nextAttemptAt"]
    RESPONSE -->|Lỗi terminal| HOLD["NeedsReview/Failed, không retry mù"]
    RESPONSE -->|Timeout không rõ| UNKNOWN["Pending/NeedsReconcile + cùng key"]
    WAIT --> SCHEDULE["Scheduler retry theo policy"]
    UNKNOWN --> SCHEDULE
    DONE --> END["Kết thúc"]
    HOLD --> END
    SCHEDULE --> END
    LATER --> END
~~~

Khi một Worker có nhiều outbox rows, cần phân biệt **lỗi của một record** với **lỗi toàn Worker**. Nếu một row bị 422, nó không được buộc mọi row hợp lệ còn lại retry. Nếu bị 429 theo tài khoản, có thể cần backoff ở **scope tài khoản/API**, không chỉ riêng một bản ghi.

### 13.4. Kotlin worker code dạng khung

~~~kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import androidx.work.ListenableWorker.Result

interface SyncCoordinator {
    suspend fun runDueBatch(): BatchOutcome
}

enum class BatchOutcome {
    ALL_HANDLED,
    TEMPORARILY_BLOCKED,
    NEEDS_AUTH,
    FATAL_CONFIGURATION
}

class InspectionSyncWorker(
    context: Context,
    params: WorkerParameters,
    private val coordinator: SyncCoordinator
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        return when (coordinator.runDueBatch()) {
            BatchOutcome.ALL_HANDLED -> Result.success()
            BatchOutcome.TEMPORARILY_BLOCKED -> Result.retry()
            BatchOutcome.NEEDS_AUTH -> Result.success()
            BatchOutcome.FATAL_CONFIGURATION -> Result.failure()
        }
    }
}
~~~

Đoạn này là **khung minh họa**, không chạy trực tiếp nếu chưa có **WorkerFactory/DI** tạo Worker với coordinator, schema outbox, unique-work policy và constraints. **NEEDS_AUTH → Result.success()** ở ví dụ nghĩa là **giữ các row trong DB ở trạng thái NeedsAuth và chờ người dùng khôi phục xác thực**; **không có nghĩa đồng bộ thành công**. Nếu dùng lịch lại dựa trên phiên đăng nhập, cần cơ chế cụ thể khi token/permission trở lại.

**TEMPORARILY_BLOCKED → Result.retry()** chỉ hữu ích khi retry policy của WorkManager không gửi sớm hơn server yêu cầu và không xung đột với nextAttemptAt. Đối với Retry-After dài hoặc outbox nhiều row, thiết kế scheduler có thể cần điều phối khác; code này không tự giải quyết việc đó.

### 13.5. LocalSaved và Synced là hai sự kiện riêng

Một phiếu:

~~~text
UI:        Không còn thay đổi chưa lưu
Local:     Saved(revision=7)
Remote:    PendingSync(operationID=X, revision=7)
~~~

có thể được đóng màn hình mà không mất dữ liệu nếu outbox bền vững. WorkManager retry theo chính sách nền tảng; UI chỉ hiển thị:

~~~text
Synced(operationID=X, revision=7)
~~~

khi backend xác nhận hoặc đối soát hợp lệ. **Không đánh dấu Synced sau khi enqueue một WorkRequest**.

## 14. iOS: URLSession, BackgroundTasks và lịch retry

iOS có những cơ chế nền với điều kiện thực thi khác Android:

- **URLSession** phù hợp cho request mạng; một số kiểu transfer có thể dùng **background URLSession** khi phù hợp với API và yêu cầu tải lên/xuống.
- **BackgroundTasks** cho một số công việc có thể được hệ thống lên lịch khi có cơ hội.
- **BGTaskScheduler** không bảo đảm đúng thời điểm sớm nhất mà ứng dụng yêu cầu.
- Không tự coi một **Task { ... }** trong SwiftUI là một scheduler bền vững; app có thể bị suspend/terminate.

### 14.1. Chọn công cụ theo hành vi

| Trường hợp | Cách tiếp cận cần xem xét |
| --- | --- |
| Người dùng kéo refresh danh sách | URLSession async với retry ngắn/cancellation |
| Lưu bản nháp đang nhập | Repository local, báo kết quả commit |
| Đồng bộ outbox khi có thời gian nền | BackgroundTasks hoặc cơ chế nền phù hợp + DB bền vững |
| Tải tệp lớn cần chịu app background | Background URLSession theo điều kiện hỗ trợ |
| Người dùng đã đăng xuất | Giữ/giải quyết NeedsAuth, không spin retry 401 |

Một background task có **expiration handler**, có thể bị hệ điều hành dừng; cần checkpoint/outbox và tránh giả định task chạy đến cuối. Việc đăng ký identifier, capability, entitlement và chế độ background phải phù hợp target iOS và chính sách nền tảng.

### 14.2. Không biến Retry-After thành sleep nhiều giờ

Nếu server trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3600
~~~

Một request foreground có budget 30 giây nên **dừng**, thông báo cần chờ hoặc lưu **nextAttemptAt** cho outbox, không để một Task.sleep(3600 giây) giữ màn hình sống. Hệ thống nền có thể thực thi muộn hơn thời điểm mong muốn; policy phải chịu được việc đó.

Nếu người dùng buộc app kết thúc hoặc hệ thống hạn chế background execution, lịch chạy có thể thay đổi. Không đưa lời hứa “sẽ gửi đúng 10:00:00” nếu cơ chế OS không bảo đảm.

### 14.3. Actors và retry state

Một **Swift actor** có thể bảo vệ cache hoặc state in-process của network coordinator; **@MainActor** phù hợp để cập nhật presentation state. Nhưng:

- Actor không sống qua process death.
- Network retry có await, nên **actor reentrancy** có thể khiến trạng thái request thay đổi trước khi callback về.
- Idempotency key, attempts và nextAttemptAt của outbox phải lưu **bền vững** nếu cần phục hồi.
- Backend giữ vai trò bảo đảm tính đúng đắn giữa nhiều thiết bị.

Khi có nhiều scene trên iPad, không nên để một màn hình tạo một vòng retry không giới hạn cho cùng bản ghi; repository/coordinator cần quản lý operation identity chung theo phạm vi phù hợp.

## 15. Tình huống xuyên suốt: ứng dụng kiểm tra thiết bị ngoại tuyến

Giả sử kỹ thuật viên mở phiếu **EQ-204** trên thiết bị Android/iOS. Phiếu có:

- Ghi chú và ảnh đã được **commit vào kho cục bộ**.
- **localRevision = 7**.
- Một yêu cầu gửi **operation ID X** trong outbox.
- Backend nhận **POST /v1/inspections** và có hợp đồng idempotency theo operation ID.
- App cần hiển thị rõ **Saved local**, **PendingSync**, **Syncing**, **Synced**, **NeedsAuth**, **Conflict** hoặc **NeedsReview**.

### 15.1. Trạng thái nghiệp vụ cần tách

~~~text
Editing state:
  Dirty | Saving | LocalSaved | SaveFailed

Outbox state:
  Pending | InFlight | WaitingUntil(nextAttemptAt)
  | NeedsAuth | NeedsReview | Completed

Backend state:
  Unknown | Accepted(ackRevision) | Rejected(reason)
~~~

Những trạng thái này có thể kết hợp theo hợp đồng. Ví dụ **LocalSaved + WaitingUntil + BackendUnknown** là hợp lệ sau một timeout. Không biến tất cả thành Boolean **isLoading/isError/isSynced** khiến UI khó diễn giải.

### 15.2. Một giao thức outbox tối thiểu

Một bản ghi outbox có thể chứa:

| Thuộc tính | Vì sao cần |
| --- | --- |
| **operationID** | Idempotency key ổn định qua retry |
| **draftID** | Xác định phiếu cần gửi |
| **payloadRevision** | Version nội dung mà request đại diện |
| **payload snapshot/reference** | Tránh retry nhầm dữ liệu đã đổi sau khi enqueue |
| **payloadDigest** | Phát hiện một key bị dùng lại với payload khác |
| **attemptCount** | Thống kê và dừng theo policy |
| **nextAttemptAt** | Tôn trọng backoff và Retry-After khi retry bền vững |
| **lastFailureClass** | Phân biệt retryable, terminal, auth, unknown |
| **status** | Pending, InFlight, NeedsReview, Completed... |
| **createdAt / lastAttemptAt** | Hỗ trợ deadline/TTL và quan sát vận hành |

**Không nên lưu access token trong outbox payload.** Token có thể hết hạn hoặc bị thu hồi. Worker lấy credential hợp lệ theo phiên hiện tại và chính sách bảo mật; nếu không thể xác thực, chuyển trạng thái NeedsAuth và chờ xử lý.

Lưu **payload snapshot hoặc tham chiếu revision bất biến** đặc biệt quan trọng. Nếu outbox chứa revision 7 nhưng worker đọc nhầm nội dung hiện đang ở revision 8 rồi gửi cùng key X, backend có thể từ chối do khác payload hoặc, tệ hơn, hệ thống mất khả năng đối soát.

### 15.3. Timeline với timeout sau commit

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant UI as Compose/SwiftUI
    participant DB as DB + Outbox
    participant W as Sync Coordinator
    participant API as Backend
    U->>UI: Lưu nháp EQ-204
    UI->>DB: Commit revision 7
    DB-->>UI: LocalSaved(7)
    U->>UI: Hoàn tất
    UI->>DB: Ghi operation X + payload revision 7
    DB-->>UI: PendingSync(X)
    W->>DB: Claim operation X theo transaction/lease
    DB-->>W: Snapshot + key X
    W->>API: POST operation X
    API->>API: Validate + commit X
    Note over API,W: Response bị mất
    API--xW: Timeout, outcome không rõ
    W->>DB: Lưu UnknownOutcome/nextAttemptAt
    UI-->>U: Đã lưu trên thiết bị, chờ xác minh đồng bộ
    Note over W,DB: Worker có thể dừng, app có thể bị kill
    W->>DB: Đọc lại X khi tới hạn
    W->>API: Tra kết quả X hoặc retry cùng X
    API-->>W: Ack hợp lệ cho X, revision 7
    W->>DB: Commit Synced(7), Completed(X)
    UI-->>U: Đã đồng bộ revision 7
~~~

Điểm quan trọng là **Timeout → UnknownOutcome**, không phải **Timeout → Chưa có phiếu**. Nếu backend chưa có idempotency/lookup operation, cần thay đổi API contract hoặc quy trình đối soát, không để client tự tạo key mới.

### 15.4. Hai worker cùng lấy một outbox row

Một trường hợp thường bị bỏ qua:

~~~text
Worker A đọc Pending(X)
Worker B cũng đọc Pending(X)
Worker A gửi X
Worker B cũng gửi X
~~~

Ngay cả khi backend bảo vệ idempotency, việc gửi đồng thời vẫn lãng phí mạng và có thể tạo kết quả khác nhau nếu API chưa thật sự hỗ trợ. Ở tầng local, có thể dùng:

- Transaction **claim row** theo trạng thái/version, chỉ một runner sở hữu tại một thời điểm.
- **Lease** có thời hạn và cơ chế phục hồi sau crash.
- Unique work/điều phối trong scheduler theo phạm vi phù hợp.
- Server-side idempotency như lớp bảo vệ cuối.

**Lock trong ViewModel hoặc Mutex/actor trong một process không tự bảo vệ nhiều process**. Nếu hai tiến trình cùng dùng database, phải dùng transaction/locking đúng phạm vi.

### 15.5. Khi nào retry lỗi 422 sau thời gian dài offline?

Giả sử phiếu chờ gửi hai ngày, khi có mạng backend trả **422** vì quy tắc nghiệp vụ thay đổi. Retry cùng payload trong một phút hay một ngày thường vô ích. Hướng xử lý:

1. Lưu **NeedsReview** kèm error code an toàn.
2. Giữ bản nháp và dữ liệu đã commit.
3. Hiển thị trường cần sửa hoặc yêu cầu đồng bộ chính sách mới.
4. Sau khi người dùng sửa, tạo **operation mới** nếu API yêu cầu, không dùng lại key X với payload đã khác.

Không xóa outbox row và dữ liệu liên quan chỉ vì server trả lỗi terminal; policy xử lý lỗi và chính sách retention phải có chủ sở hữu.

## 16. Upload ảnh và yêu cầu lớn: retry cần biết tiến độ

Upload ảnh qua mạng di động có chi phí khác GET một JSON nhỏ. Nếu request 50 MB bị ngắt ở 99%, tự gửi lại toàn bộ có thể tốn dữ liệu và pin rất lớn.

### 16.1. Phân biệt kiểu upload

| Kiểu upload | Điều cần biết trước khi retry |
| --- | --- |
| **Single request** | Server có thể đã nhận và commit toàn bộ dù client mất response; cần key/idempotency |
| **Multipart upload** | Hợp đồng cho biết part ID, thứ tự, checksum và commit cuối |
| **Resumable upload** | Server cung cấp upload session/offset/range hoặc token để tiếp tục |
| **Pre-signed upload URL** | URL có thể hết hạn; refresh URL theo hợp đồng, không reuse vô hạn |
| **Background transfer** | Hệ điều hành quản lý công việc một phần; vẫn phải xử lý xác nhận backend |

Không tự thiết kế giao thức resume chỉ bằng cách gửi **Range** hay **Content-Range** nếu endpoint chưa hỗ trợ. Các header/range có semantics cụ thể và backend phải đồng ý.

### 16.2. Checksum, file identity và retry

Khi resume:

- Gắn thao tác với **file ID/payload digest** đã xác định.
- Đảm bảo tệp local chưa bị thay đổi từ lúc bắt đầu.
- Xác nhận **server đã lưu offset/part nào** trước khi gửi tiếp.
- Nếu file bị xóa hoặc quyền truy cập không còn, chuyển NeedsReview thay vì loop retry.
- Chỉ đánh dấu ảnh **Synced** sau khi server xác nhận commit tệp/attachment theo giao thức.

Một HTTP 200 từ một endpoint cấp upload URL không chứng minh ảnh đã được upload. Một kết quả **transfer complete** cũng có thể cần bước **finalize/attach** ở backend.

### 16.3. Mạng di động, pin và dung lượng

Với nội dung lớn, policy có thể yêu cầu Wi-Fi/unmetered network, sạc pin hoặc ưu tiên thấp theo sản phẩm và quyền người dùng. Tuy nhiên:

- Không giả định mọi người dùng có Wi-Fi.
- Không kéo dài request nền bằng polling liên tục.
- Không làm ảnh hưởng dữ liệu đã lưu khi tạm dừng transfer.
- Trình bày trạng thái **chờ điều kiện phù hợp** khác với **lỗi không thể phục hồi**.

## 17. Observability: đo retry hữu ích, tránh logging bí mật

Không thể tối ưu retry nếu chỉ biết tổng số request thất bại. Cần nhìn thấy **nguyên nhân, policy và kết quả cuối** mà không tiết lộ thông tin cá nhân.

### 17.1. Những chỉ số nên theo dõi

| Chỉ số | Mục đích |
| --- | --- |
| **First-attempt success rate** | Hiểu độ ổn định của API trước khi retry che lỗi |
| **Success after retry** | Biết retry thực sự giúp được bao nhiêu |
| **Attempts per logical operation** | Phát hiện retry amplification và nhiều tầng retry |
| **Retry by failure class** | Phân biệt 429, 503, timeout, network lost |
| **Backoff delay distribution** | Kiểm tra jitter và Retry-After có được áp dụng |
| **Time-to-completion** | Đo trải nghiệm từ ý định đến kết quả cuối |
| **UnknownOutcome/NeedsReconcile count** | Phát hiện yêu cầu có kết quả không rõ |
| **Idempotency duplicates prevented** | Kiểm tra server đã chặn replay trùng |
| **Outbox age/backlog** | Biết bao nhiêu việc bị kẹt và trong bao lâu |
| **Cancellation count** | Phân biệt người dùng đổi ý với server lỗi |

Một đồ thị “HTTP success 99% sau retry” có thể che việc 50% request đầu tiên thất bại, gây lag và tải gấp nhiều lần. Theo dõi **first attempt** và **logical operation** riêng.

### 17.2. Structured logging theo một operation

Ví dụ log an toàn về mặt cấu trúc:

~~~json
{
  "event": "network_retry_scheduled",
  "requestType": "inspection_submit",
  "correlationId": "trace-abc",
  "attemptNumber": 2,
  "maxAttempts": 4,
  "failureClass": "HTTP_503",
  "delaySource": "retry_after",
  "waitMs": 12000,
  "remainingBudgetMs": 17000
}
~~~

Trong ứng dụng thật:

- Dùng **correlation ID** không chứa raw số điện thoại, token, địa chỉ hoặc nội dung phiếu.
- Không log **Authorization header, refresh token, idempotency key thô** nếu key được coi là thông tin nhạy cảm trong hệ thống.
- Không log toàn bộ request/response body chứa dữ liệu khách hàng.
- Có sampling/retention policy, tránh log quá dày khi hàng nghìn client đang retry.
- Không phân tích lỗi bằng cách yêu cầu người dùng gửi ảnh màn hình chứa dữ liệu riêng tư nếu đã có telemetry thích hợp.

### 17.3. Alert theo tình trạng retry storm

Những tín hiệu hữu ích:

- Tỷ lệ 429/503 tăng đột ngột.
- Attempts per operation tăng liên tục.
- Outbox quá hạn nhiều hơn bình thường.
- Thời gian hoàn thành bình quân hoặc đuôi phân phối tăng.
- Nhiều request không tôn trọng Retry-After.
- Token refresh failures tạo vòng lặp 401.

Khi sự cố server diện rộng xảy ra, cách đúng có thể là **giảm tốc/giãn lịch trên client**, không phải tăng maxAttempts toàn bộ thiết bị.

## 18. Kiểm thử retry bằng clock, random và network fake

### 18.1. Tránh test dựa vào ngủ thật

Một test kiểu:

~~~text
Gửi request
sleep(2 seconds)
hy vọng đã retry
assert()
~~~

dễ chậm, flakey và không chứng minh backoff chính xác. Thay vào đó, inject:

- **Clock monotonic giả**: kiểm soát elapsed time.
- **Sleep/delay giả**: ghi lại khoảng chờ và chuyển thời gian test tiến lên.
- **Random/jitter giả**: đưa ra những giá trị cố định theo từng attempt.
- **HTTP fake**: trả status/headers/transport exception theo đúng kịch bản.
- **Repository/outbox giả**: kiểm tra ID, version và trạng thái được ghi.

Khi test Swift URLSession, có thể dùng **URLProtocol** trong những cấu hình hỗ trợ hoặc inject transport abstraction; đối với Kotlin/Android, dùng fake API adapter hoặc mock server. Những lựa chọn này không buộc phải truy cập Internet thật.

### 18.2. Test toán học của backoff

~~~text
Policy:
  base = 500 ms
  cap = 8.000 ms
  maxAttempts = 4

Fake:
  Request 1 -> 503
  Request 2 -> 503
  Request 3 -> 503
  Request 4 -> 200

Expected:
  attemptCount = 4
  có đúng 3 khoảng chờ
  nominal upper bounds = [500, 1000, 2000] ms
  từng jitter nằm trong khoảng [0, corresponding upper bound]
  không có attempt thứ 5
~~~

Với maxAttempts=4, không được kiểm tra một khoảng chờ thứ tư sau lần thất bại cuối; đó là lỗi off-by-one.

### 18.3. Test Retry-After

~~~text
Response: HTTP 429, Retry-After: 12
Jitter đã sinh: 1.300 ms
Budget còn lại: 20.000 ms

Expected:
  wait ít nhất 12.000 ms
  sau wait mới thử tiếp
~~~

Biến thể:

~~~text
Response: HTTP 503, Retry-After: 120
Budget còn lại: 30.000 ms

Expected:
  foreground retry dừng/chuyển sang lịch bền vững
  KHÔNG clamp 120 giây xuống 8 giây rồi gửi sớm
~~~

### 18.4. Test lỗi terminal

~~~text
Response: HTTP 422
Policy: maxAttempts = 5

Expected:
  chỉ gửi 1 lần
  không delay
  trả lỗi validation có thể hành động
~~~

Tương tự với lỗi TLS certificate validation, phải **không** tự retry bằng cách tắt kiểm tra bảo mật.

### 18.5. Test kết quả không xác định

~~~text
Operation X: POST tạo phiếu
Server fake: đã commit X
Network fake: làm mất response, client nhận timeout

Expected:
  client không tạo operation Y chỉ để retry
  outbox giữ X
  retry/lookup theo hợp đồng bằng X
  server không tạo phiếu thứ hai
  UI không hiện "Synced" trước khi có ack/đối soát
~~~

Nếu backend không hỗ trợ idempotency/lookup, test nên xác minh client **dừng automatic replay** và chuyển NeedsReview/UnknownOutcome, không chọn hành vi nguy hiểm.

### 18.6. Test cancellation

~~~text
Request GET đầu tiên -> 503
Retry đã lên lịch delay 2.000 ms
User rời màn hình, coroutine/Task bị cancel

Expected:
  delay bị cancel
  không phát attempt mới
  cancellation không được biến thành "network retryable"
~~~

Với một thao tác ghi đã vào outbox, UI cancel không được tự xóa operation. Test hai loại lifetime riêng để tránh nhầm lẫn.

## 19. Ma trận kiểm thử Android/iOS và backend

| ID | Trường hợp | Điều kiện PASS |
| --- | --- | --- |
| RET-01 | GET thành công ngay | Một attempt, không delay |
| RET-02 | GET 503 ba lần, sau đó 200 | Đúng attempts và các khoảng backoff |
| RET-03 | maxAttempts=4 nhưng tất cả 503 | Đúng bốn request, ba lần chờ; dừng |
| RET-04 | Base/cap 500/8.000 ms | Không có nominal delay vượt 8.000 ms |
| RET-05 | Full jitter với fake random | Mỗi delay thuộc [0, nominal cap] |
| RET-06 | Equal jitter | Mỗi delay thuộc khoảng [cap/2, cap] tương ứng |
| RET-07 | Retry-After delta-seconds | Hiểu giây, không nhầm mili giây |
| RET-08 | Retry-After HTTP-date hợp lệ | Chuyển thành thời gian chờ hợp lệ, không dùng locale người dùng |
| RET-09 | Retry-After lỗi/sai cú pháp | Không crash, theo fallback policy |
| RET-10 | Retry-After lớn hơn deadline | Dừng/chuyển lịch bền vững, không gửi sớm |
| RET-11 | Budget cạn ngay trước attempt mới | Không phát request khi deadline đã hết |
| RET-12 | Một attempt treo quá lâu | Per-attempt timeout/deadline thực thi theo hợp đồng |
| RET-13 | User cancel trong khi delay | Không tạo attempt tiếp theo |
| RET-14 | Lỗi TLS certificate | Không retry, không bỏ qua xác thực |
| RET-15 | Thiết bị offline | Không loop nhanh; giữ cache/outbox phù hợp |
| RET-16 | Chuyển Wi-Fi sang mạng di động | Request đọc có thể thử lại an toàn theo policy |
| RET-17 | HTTP 400/422 | Không tự retry, trả lỗi input |
| RET-18 | HTTP 401 với token có thể refresh | Single-flight refresh giới hạn và xử lý thất bại |
| RET-19 | HTTP 403 | Không retry nguyên trạng |
| RET-20 | HTTP 409/412 do version cũ | Conflict/refresh, không retry mù |
| RET-21 | HTTP 429 với quota của một account | Không tạo retry storm từ nhiều outbox rows |
| RET-22 | HTTP 500 kéo dài | Dừng theo budget, không lặp vô hạn |
| RET-23 | Timeout POST không có key | Không automatic replay khi outcome chưa rõ |
| RET-24 | Timeout POST có backend idempotency | Retry/lookup với cùng key và payload |
| RET-25 | Server commit rồi mất response | Không tạo phiếu trùng |
| RET-26 | User bấm Submit hai lần | Chỉ một logical operation theo policy |
| RET-27 | Hai Worker claim một row | Claim/lease/transaction ngăn gửi không cần thiết |
| RET-28 | App bị kill sau khi ghi outbox | Operation vẫn còn khi khởi động lại |
| RET-29 | App bị kill trong lúc sleep retry | Không trông chờ timer RAM phục hồi; outbox vẫn đúng |
| RET-30 | WorkManager được chạy lại | Không đánh dấu Completed khi server chưa ack |
| RET-31 | iOS BGTask bị hết thời gian | Checkpoint, không mất operation |
| RET-32 | Background transfer kết thúc nhưng finalize lỗi | Không báo ảnh đã Synced trước finalize |
| RET-33 | HTTP 422 sau 2 ngày offline | NeedsReview; không lặp một payload sai |
| RET-34 | Key cũ nhưng payload revision mới | Không reuse key sai; backend phát hiện xung đột nếu có |
| RET-35 | Refresh token thất bại | NeedsAuth; không tạo vòng lặp 401 |
| RET-36 | Hai tầng cùng có retry | Có budget tổng, attempts thực không bị nhân ngoài ý muốn |
| RET-37 | Retry khi font/locale/layout đổi | UI re-render không phát thêm logical request |
| RET-38 | Retry không có Internet nhưng cache tồn tại | Dữ liệu cached được trình bày rõ độ mới |
| RET-39 | Ảnh upload được resume | Không gửi lại toàn bộ nếu backend có protocol resume đúng |
| RET-40 | Log một request lỗi | Có reason/attempt/delay; không lộ token/PII |

### 19.1. Phân lớp kiểm thử

- **Unit test**: công thức backoff, jitter, phân loại lỗi, maxAttempts, deadline, parse Retry-After.
- **API client integration test**: fake/mock server trả đúng status/header, response bị mất, exception theo loại.
- **Repository test**: outbox version, claim row, nextAttemptAt, idempotency key và transaction.
- **UI test**: trạng thái Loading/Pending/Failed/NeedsAuth/NeedsReview, cancel, không spinner vô hạn.
- **Device test**: chuyển mạng, background/foreground, process restart, pin tiết kiệm, upload lớn và timeout thực.
- **Backend contract test**: cùng key/payload được xử lý đúng, key với payload khác được xử lý theo hợp đồng, TTL key và conflict được xác minh.

**Không cần chạy mọi tổ hợp trên mọi thiết bị trong mỗi lần build**, nhưng phải có một ma trận rủi ro rõ và những test deterministic cho logic quan trọng. Ví dụ full jitter có tính ngẫu nhiên thì test không dựa vào một dãy delay cố định trên runtime production; hãy inject random xác định.

## 20. Những sai lầm phổ biến

**“Bất kỳ request nào lỗi đều có thể thử lại.”** Sai. Validation, permission, auth, conflict và replay safety phải được xét trước.

**“Mã 500 nghĩa là server không ghi dữ liệu.”** Sai. Server có thể commit rồi lỗi trong bước tạo response.

**“Timeout là bằng chứng server chưa nhận request.”** Sai. Read timeout có thể xảy ra sau khi server đã commit.

**“HTTP 429 thì gửi lại ngay vì server vẫn online.”** Sai. 429 thường yêu cầu giảm tốc hoặc chờ quota.

**“Retry-After là mili giây.”** Sai. Dạng số của HTTP Retry-After biểu diễn **giây**.

**“Có Retry-After=120 giây nhưng cap backoff 8 giây, vậy chỉ cần chờ 8 giây.”** Sai. Nếu không thể chờ 120 giây, hãy dừng hoặc lên lịch bền vững.

**“Exponential backoff tự phá đồng bộ nhiều client.”** Không chắc. Không có jitter, nhiều client vẫn gửi lại cùng nhịp.

**“Jitter là delay tăng ngẫu nhiên không cần cap.”** Sai. Vẫn cần attempts/budget và quy tắc phân phối rõ.

**“Full jitter luôn chờ ít nhất base delay.”** Sai. Theo công thức tiêu chuẩn của ví dụ, nó có thể gần 0; muốn min-delay phải thiết kế riêng.

**“maxAttempts=4 nghĩa là được gửi lại bốn lần ngoài lần đầu.”** Sai. Đó là tổng bốn lần gửi.

**“Một timeout mỗi request đã giới hạn tổng thời gian retry.”** Sai. Cần overall deadline/budget.

**“Có Internet theo ConnectivityManager/NWPathMonitor nghĩa là API chắc chắn truy cập được.”** Sai. DNS, captive portal, backend và TLS vẫn có thể lỗi.

**“POST có header Idempotency-Key bất kỳ sẽ an toàn.”** Sai. Backend phải hỗ trợ và bảo đảm semantics key/payload.

**“Mỗi lần retry tạo UUID mới để dễ log.”** Nếu UUID đó là idempotency key, hành vi này có thể tạo thao tác nghiệp vụ mới.

**“PUT luôn an toàn bất kể backend làm gì.”** Sai. Phải xác định side effects và contract thật.

**“409/412 chỉ cần đợi lâu hơn.”** Sai khi nguyên nhân là conflict/version đã cũ.

**“401 nên retry 10 lần bằng token cũ.”** Sai. Cần xử lý auth/refresh theo hợp đồng.

**“403 có thể xử lý bằng refresh token tự động mãi.”** Sai nếu người dùng không có quyền.

**“Bắt mọi Exception sẽ đơn giản hơn.”** Sai. Cancellation, TLS, decoding, validation và I/O cần xử lý khác nhau.

**“Retry trong StateFlow.update/SwiftUI body là tiện.”** Sai. Render hoặc atomic update lambda không phải nơi tạo side effect có thể chạy lặp.

**“Một vòng delay trong ViewModel/SwiftUI Task có thể làm đồng bộ đáng tin qua process death.”** Sai. Cần outbox và lịch nền theo OS.

**“WorkManager/BackgroundTasks chạy vào đúng thời điểm yêu cầu.”** Không được bảo đảm.

**“Đã enqueue Worker thì phiếu đã đồng bộ.”** Sai. Chỉ server ack hợp lệ mới chứng minh Synced.

**“Bất kỳ 4xx đều vĩnh viễn.”** Cũng sai. 408/425/429 và một số trường hợp domain đặc biệt có thể cần retry có điều kiện.

**“Một tầng retry chưa đủ thì thêm retry ở mọi tầng.”** Sai. Attempts có thể nhân lên, gây quá tải.

**“Có lỗi mạng chỉ cần hiện spinner lâu hơn.”** Sai. Cache/local state, giới hạn thời gian và phương án người dùng hành động có thể tốt hơn.

**“Không log toàn bộ payload thì không thể debug.”** Sai. Correlation ID, status, attempt, delay, latency và error class thường đủ để điều tra mà không lộ dữ liệu cá nhân.

## 21. Quy trình triển khai retry an toàn

1. **Phân loại operation**: read-only, idempotent write theo contract hay non-replayable write.
2. **Xác định trạng thái khi kết quả không rõ**: có backend lookup/operation ID, deadline và xử lý thủ công không?
3. **Thiết kế idempotency ở server** cho những POST có khả năng retry, bao gồm scope, TTL, payload match và response replay.
4. **Xác định error taxonomy**: status, transport, auth, validation, conflict, TLS, cancellation.
5. **Chọn retryable allowlist** cho từng endpoint, không dùng một chính sách 5xx chung không kiểm tra.
6. **Chọn exponential backoff + jitter**, cap hợp lý và tôn trọng Retry-After.
7. **Áp maxAttempts + overall budget + per-attempt timeout**; tránh các tầng retry độc lập không có budget tổng.
8. **Xác định cancellation/lifetime**: read UI có thể hủy, durable outbox không được mất do đóng màn hình.
9. **Tách local save với remote sync**, không báo Synced theo trạng thái mạng hoặc scheduler.
10. **Tổ chức WorkManager/BackgroundTasks/URLSession** theo vòng đời và chính sách hệ điều hành.
11. **Kiểm thử fake time/random/HTTP**, gồm terminal errors, race, timeout sau commit, process restart.
12. **Đo vận hành và tối ưu policy** theo first-attempt success, retry amplification, backlog và latency thực.

### Checklist trước khi merge

- [ ] Retry chỉ được bật khi replay có hợp đồng an toàn.
- [ ] Có trạng thái UnknownOutcome/NeedsReconcile cho write không rõ kết quả.
- [ ] POST quan trọng dùng idempotency key ổn định nếu backend hỗ trợ.
- [ ] Không đổi payload dưới cùng key trái contract.
- [ ] Có allowlist HTTP/transport và phân loại 401/403/409/412/422 đúng ngữ nghĩa.
- [ ] TLS certificate validation không bị bỏ qua.
- [ ] Retry-After được parse là giây hoặc HTTP-date, không phụ thuộc locale UI.
- [ ] Không gửi sớm hơn Retry-After hợp lệ.
- [ ] Backoff tăng và cap không overflow.
- [ ] Jitter được kiểm thử bằng random xác định.
- [ ] maxAttempts tính cả lần gửi đầu và không delay sau attempt cuối.
- [ ] Per-attempt timeout và overall deadline phù hợp UX.
- [ ] Cancellation không bị catch rồi coi retryable.
- [ ] Nhiều tầng retry có budget tổng và chỉ một logical operation ID.
- [ ] Outbox tồn tại qua process death và Worker rerun.
- [ ] Scheduler không được coi là server ack.
- [ ] 429 dài được lên lịch lại thay vì giữ foreground sleep nhiều giờ.
- [ ] LocalSaved/Synced và NeedsAuth/NeedsReview có trạng thái UI riêng.
- [ ] Retry upload lớn không bỏ qua resume protocol/tiến độ.
- [ ] Có telemetry đủ điều tra mà không log token/PII.
- [ ] Test trên Android và iOS theo hành vi mạng và nền tảng thật.

## 22. Bài tập thực hành

### Bài tập 1 — Phân loại lỗi

Một ứng dụng gọi GET danh sách phiếu và gặp lần lượt:

~~~text
A: HTTP 503
B: HTTP 422
C: URLError timedOut
D: Certificate validation failed
E: HTTP 429, Retry-After: 30
F: User cancelled the request
~~~

Hãy phân loại mỗi tình huống thành **có thể retry có điều kiện**, **terminal** hoặc **dừng do cancellation**. Với E, thời gian chờ tối thiểu là bao nhiêu và có nên giữ UI loading suốt 30 giây không?

### Bài tập 2 — Tính exponential backoff

Cho:

~~~text
baseDelay = 400 ms
maxDelay = 3.000 ms
maxAttempts = 6
~~~

Tính delay danh nghĩa sau lần thất bại thứ 1 đến thứ 5. Có bao nhiêu khoảng chờ tối đa? Giải thích vì sao sau attempt thứ 6 không còn cần chờ.

### Bài tập 3 — So sánh full jitter và equal jitter

Tại một mốc \(D_k=2.000\text{ ms}\):

1. Full jitter có thể nằm trong khoảng nào?
2. Equal jitter có thể nằm trong khoảng nào?
3. Kỳ vọng lý tưởng của mỗi chiến lược là bao nhiêu?
4. Nếu server đang quá tải, vì sao có jitter thường tốt hơn tất cả client đợi đúng 2.000 ms?

### Bài tập 4 — Retry-After thắng local cap

Một request GET nhận:

~~~text
HTTP 429
Retry-After: 120
fullJitter = 1.200 ms
maxBackoffDelay = 8.000 ms
remainingForegroundBudget = 25.000 ms
~~~

Client có được thử lại sau 8 giây không? Hãy mô tả cách dừng/chuyển lịch và thông điệp UI phù hợp.

### Bài tập 5 — Off-by-one và budget

Policy có **maxAttempts=4**, delay sinh ra là **100, 300, 700, 1.500 ms** theo thứ tự; server luôn trả 503. Hỏi thực tế có bao nhiêu lần gửi và **những delay nào được dùng**? Nếu deadline cạn trước khoảng chờ thứ hai thì còn bao nhiêu request?

### Bài tập 6 — POST có kết quả không rõ

Một kỹ thuật viên bấm Hoàn tất và client POST tạo phiếu. Server đã ghi dữ liệu nhưng response mất, client chỉ thấy read timeout. Backend có hỗ trợ idempotency key X theo hợp đồng.

Hãy thiết kế cách lưu outbox, retry/đối soát, server xử lý key X và lúc UI được phép báo Synced. Điều gì xảy ra nếu client tạo key Y ở mỗi lần retry?

### Bài tập 7 — HTTP 409/412

Hai điện thoại cùng sửa phiếu EQ-204 dựa trên revision 7. Điện thoại A đã ghi revision 8. B nhận **412 Precondition Failed** khi gửi revision 7.

Hãy giải thích vì sao tăng backoff không sửa được lỗi này. Nêu ba phương án xử lý xung đột có thể cân nhắc.

### Bài tập 8 — 401 và 429 xảy ra cùng đợt

Một trăm request cùng nhận 401 vì access token vừa hết hạn. Sau refresh thành công, API trả 429 vì quota. Thiết kế auth owner và retry policy để không tạo một trăm refresh đồng thời hoặc lập tức thử lại cả trăm request.

### Bài tập 9 — Hai tầng retry

HTTP client thử tối đa 3 lần. Repository thử lại toàn bộ client 4 lần. Worker thử lại toàn bộ repository 5 lần.

1. Số lần HTTP gọi tối đa trong kịch bản thất bại liên tiếp là bao nhiêu?
2. Tác động với pin, quota và backend?
3. Đề xuất giới hạn attempts/budget ở những tầng nào để tránh khuếch đại.

### Bài tập 10 — Offline và app bị kill

Android app đã lưu LocalSaved(revision=7), PendingSync(X). Worker chuẩn bị gửi thì người dùng chuyển vào hầm mất mạng, sau đó process bị hệ điều hành kill.

Hãy mô tả:

- Dữ liệu nào phải có trong repository/outbox?
- WorkManager nên làm gì khi điều kiện mạng chưa phù hợp?
- Khi app mở lại ở một mạng khác, operation ID phải ra sao?
- Vì sao không được hiển thị Synced chỉ vì mạng đã trở lại?

### Bài tập 11 — iOS foreground và background

Một SwiftUI View dùng Task.sleep(3.600 giây) sau HTTP 429. Người dùng đóng màn hình và app bị suspend.

Hãy tìm các giả định sai, chọn cách lưu trạng thái nextAttemptAt và cơ chế nền tảng phù hợp khi phải đồng bộ sau này. Nêu giới hạn thời gian thực thi mà app không được hứa.

### Bài tập 12 — Upload ảnh nhiều phần

Ứng dụng upload ảnh 50 MB; mạng đứt sau khi server nhận 95% dữ liệu. Backend hỗ trợ resumable upload với session ID và offset.

Đề xuất quy trình xác minh session/offset, retry có jitter, checksum và finalize. Vì sao retry toàn file từ đầu là một lựa chọn có thể tốn kém? Trong tình huống nào không được tái sử dụng pre-signed URL cũ?

### Bài tập 13 — Kiểm thử deterministic

Hãy thiết kế một fake API và fake scheduler cho policy:

~~~text
maxAttempts = 4
baseDelay = 500 ms
cap = 4.000 ms
HTTP responses = [503, 429 Retry-After 5, 200]
fakeJitter = [200 ms, 400 ms]
~~~

Xác định số request, hai khoảng chờ dự kiến, tổng thời gian chờ và những assertion cần có về cancellation/HTTP parsing.

### Bài tập 14 — Phân loại lỗi sai trong production

Telemetry cho thấy sau một bản phát hành:

- Tỷ lệ 422 tăng mạnh.
- HTTP retry attempts per operation tăng từ 1,2 lên 7.
- Outbox có nhiều record Pending hơn.
- UI vẫn ghi “Đang đồng bộ…” liên tục.

Hãy đề xuất cách phân tích nguyên nhân, sửa policy và giao diện để không gửi lại payload validation sai. Nêu những trường telemetry không nên ghi vì quyền riêng tư.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** A/C có thể retry GET trong budget; B và D thường terminal, D phải giữ bảo vệ TLS; E cần chờ ít nhất **30 giây** hoặc dừng/chuyển lịch nếu budget không đủ; F là cancellation, không retry. Cache có thể giúp UX thay vì spinner lâu.

**Bài 2:** Năm delay danh nghĩa là **400, 800, 1.600, 3.000, 3.000 ms**. maxAttempts=6 gồm lần đầu nên tối đa **5 khoảng chờ**, không đợi thêm sau attempt cuối.

**Bài 3:** Full jitter **[0, 2.000] ms**, kỳ vọng **1.000 ms**; equal jitter **[1.000, 2.000] ms**, kỳ vọng **1.500 ms**. Jitter giúp các client không quay lại cùng một nhịp.

**Bài 4:** Không retry sau 8 giây vì Retry-After là **120 giây**. Foreground budget chỉ 25 giây nên dừng và báo đang chờ quota/đồng bộ; nếu công việc cần bền vững, lưu nextAttemptAt và để scheduler thử về sau theo OS.

**Bài 5:** Có tối đa **4 lần gửi** và **3 lần chờ**, chỉ dùng **100, 300, 700 ms** khi mọi lần đều lỗi. Nếu deadline cạn trước khi thực hiện wait thứ hai, sẽ chỉ có hai request (lần đầu và lần sau wait thứ nhất), không có attempt thứ ba.

**Bài 6:** Giữ operation X và cùng payload/revision trong outbox, retry/lookup theo contract, server trả lại kết quả đã commit cho X; chỉ Synced khi nhận ack/đối soát. Key mới Y có thể tạo một phiếu trùng.

**Bài 7:** 412 là version conflict, không phải lỗi tạm thời do mạng. Cần đọc revision 8, thông báo conflict, merge theo field có quy tắc hoặc yêu cầu người dùng quyết định; không ghi đè tùy tiện.

**Bài 8:** Auth owner làm single-flight refresh, giới hạn một refresh cho phiên; sau khi có token mới, rate limiter/coordinator tôn trọng Retry-After/backoff có jitter, không để mỗi caller tạo vòng retry riêng và làm quá tải.

**Bài 9:** Tối đa **3 × 4 × 5 = 60** HTTP attempts cho một logical operation. Cần chọn tầng sở hữu retry, truyền deadline/budget chung, chặn retry terminal và đo amplification.

**Bài 10:** Local DB và outbox giữ draft ID, revision, payload/key X, attempt/nextAttemptAt. Scheduler không spin khi offline; process restart đọc lại dữ liệu bền vững. Kết nối trở lại không phải server ack.

**Bài 11:** Task.sleep trong View không sống đáng tin qua suspend/process death và không hứa đúng giờ. Lưu nextAttemptAt/outbox, dùng BackgroundTasks/background URLSession theo loại công việc, chấp nhận hệ thống có thể chạy muộn hoặc không có cơ hội ngay.

**Bài 12:** Kiểm tra session còn hợp lệ, hỏi offset server, chỉ gửi phần chưa có, xác thực checksum rồi finalize; dùng operation ID thích hợp. Upload lại 50 MB tốn pin/băng thông; pre-signed URL hết hạn hoặc không còn quyền phải lấy URL mới qua hợp đồng.

**Bài 13:** Có **3 requests**; sau 503 chờ **200 ms**, sau 429 Retry-After=5 giây phải chờ **5.000 ms** thay vì jitter 400 ms; tổng **5.200 ms** nếu không tính thời gian attempt. Sau 200 không delay. Kiểm tra seconds-to-ms, cancellation giữa các wait và không gọi request thừa.

**Bài 14:** 422 thường là validation, phải dừng retry và hiển thị NeedsReview/cách sửa. Kiểm tra payload schema/version, chỉ số attempt và các tầng retry, sửa allowlist và budget; log status, operation correlation ID, elapsed/delay, không log raw token, ảnh, số điện thoại, địa chỉ hay toàn bộ payload.

</details>

## Tổng kết

**Retry an toàn là quyết định có điều kiện dựa trên nguyên nhân lỗi, tính an toàn khi gửi lại và giới hạn tài nguyên.** HTTP 408/429/503 hoặc một số timeout có thể đáng thử lại, nhưng HTTP 400/422, quyền truy cập, xung đột version và lỗi TLS cần xử lý khác. **Exponential backoff** giảm tần suất thử, **jitter** phân tán yêu cầu để tránh retry storm, còn **Retry-After** giúp tôn trọng giới hạn từ server. Mỗi thao tác phải có **maxAttempts, deadline, timeout và cancellation** phù hợp; thao tác ghi có kết quả không rõ cần **idempotency/đối soát**, không được tạo một key mới sau mỗi timeout. Trên Android và iOS, retry foreground bằng coroutine hoặc Swift Task chỉ phù hợp công việc có vòng đời ngắn; dữ liệu cần gửi sau khi app đóng phải được giữ trong **local repository/outbox** và điều phối qua WorkManager hoặc cơ chế nền thích hợp. Khi kết hợp chính sách lỗi, backoff, version, state nghiệp vụ và kiểm thử có thể tái hiện, ứng dụng có thể phục hồi sau mạng yếu **mà không đánh đổi dữ liệu, pin, quota hay tính đúng đắn của backend**.
