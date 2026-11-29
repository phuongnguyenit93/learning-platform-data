# Các lỗi thường gặp: thay đổi dữ liệu bằng GET và đồng nhất POST với tạo mới

Hai lỗi rất hay gặp trong thiết kế HTTP API là **dùng GET để thực hiện một hành động làm thay đổi trạng thái nghiệp vụ** và **cho rằng POST luôn có nghĩa là tạo mới một tài nguyên**. Cả hai đều bắt nguồn từ việc đồng nhất cú pháp HTTP với tên hàm trong ứng dụng hoặc một ánh xạ CRUD quá đơn giản.

Ví dụ, khi client gửi `GET /orders/42/cancel`, theo chuẩn HTTP, GET mang ngữ nghĩa **đọc tài nguyên**; nếu server thật sự hủy đơn thì đó là cách triển khai **vi phạm tính an toàn (*safe*)** của GET. Ngược lại, `POST /orders` có thể tạo đơn mới và trả `201 Created`, nhưng `POST /reports/recalculate` có thể yêu cầu tính toán, `POST /payments/42/captures` có thể nộp một lệnh xử lý, và `POST /search` có thể chỉ trả kết quả truy vấn. Tạo mới là **một mẫu sử dụng POST**, không phải định nghĩa đầy đủ của nó.

Bài nằm trong chương **Phương thức HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Chúng ta sẽ đi qua toàn bộ hành trình HTTP request-response: URL và method mô tả ý định; request headers, content và điều kiện chỉ rõ dữ liệu; server thực hiện nghiệp vụ theo hợp đồng; status, headers và response body báo kết quả; cache, redirect, content negotiation, giao thức HTTP/1.1–HTTP/3 và lỗi kết nối ảnh hưởng cách client nhìn nhận thao tác. Mục đích là biết **đọc ngữ nghĩa giao thức đúng, thiết kế endpoint phù hợp và phát hiện chỗ ứng dụng đang làm sai**, chứ không chỉ nhớ một bảng CRUD.

Sau bài học, bạn có thể:

- Chứng minh vì sao **GET không được dùng để hủy, xóa, xác nhận thanh toán hoặc gửi lệnh ghi**, kể cả khi path/query có từ `action` hay `delete`.
- Phân biệt **thay đổi trạng thái được client yêu cầu** với **tác dụng phụ vận hành** như access log, metrics hoặc cache warming.
- Giải thích vì sao **link scanner, crawler, preview, prefetch, retry và cache** khiến GET có hành động ghi trở thành lỗi nghiêm trọng.
- Diễn giải đúng POST là **yêu cầu tài nguyên đích xử lý request content theo ngữ nghĩa riêng**, không mặc định tạo tài nguyên.
- Phân biệt `200`, `201`, `202`, `204` và `303` khi ứng dụng xử lý POST; dùng `Location` và `Content-Location` đúng vai trò.
- Thiết kế thao tác đọc, nộp lệnh, tạo resource, thay thế trạng thái và cập nhật một phần bằng GET, POST, PUT, PATCH, DELETE theo hợp đồng.
- Phân tích retry/duplicate, `Idempotency-Key` theo API, CSRF, CORS, cache, redirect, timeout và ví dụ cURL/Java.

## 1. Bắt đầu từ ý định của client, không bắt đầu từ động từ trong URL

Trong HTTP, method trả lời câu hỏi: **client đang yêu cầu loại tương tác gì với tài nguyên đích?** URI chỉ ra resource; header và content làm rõ điều kiện, dạng biểu diễn hoặc dữ liệu xử lý. Phương thức không phải tên hàm Java, câu lệnh SQL hoặc tuyên bố về một endpoint duy nhất.

| Yêu cầu của client | Method thường hợp lý | Vì sao? |
|---|---|---|
| “Cho tôi xem đơn hàng 42” | **GET** | Đọc representation, không đề nghị sửa đơn |
| “Cho tôi biết kích thước PDF” | **HEAD** | Lấy response metadata của GET mà không nhận content |
| “Hãy tạo một đơn hàng từ dữ liệu tôi nộp” | **POST** | Resource `/orders` xử lý thông tin và có thể tạo resource mới |
| “Hãy yêu cầu hủy đơn hàng 42” | **POST** đến resource hành động, hoặc **PATCH** phù hợp | Đây là hành động ghi cần hợp đồng riêng |
| “Đặt toàn bộ representation hồ sơ tại URI này thành S” | **PUT** | Tạo/thay thế trạng thái target |
| “Áp dụng tập thay đổi một số thuộc tính” | **PATCH** | Xử lý patch document đã thỏa thuận |
| “Gỡ quan hệ của tài liệu tại URI này với chức năng hiện tại” | **DELETE** | Yêu cầu loại bỏ quan hệ tại target |
| “Endpoint này công bố hỗ trợ method nào?” | **OPTIONS** | Hỏi lựa chọn giao tiếp |

Một server có thể triển khai nhiều endpoint tương đương về nghiệp vụ nhưng khác hợp đồng tài nguyên. Chẳng hạn, việc hủy đơn có thể được mô hình hóa là **tạo yêu cầu hủy** (`POST /orders/42/cancellations`) hoặc **chuyển trạng thái hiện tại bằng patch** (`PATCH /orders/42`). Không có quy tắc bắt buộc mọi hệ thống phải chọn cùng một path. Nhưng **GET không được trở thành lệnh hủy chỉ vì đường dẫn được đặt tên `/cancel`**.

## 2. Sai lầm số một: thay đổi dữ liệu nghiệp vụ bằng GET

Theo [RFC 9110, mục 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1), **GET là một phương thức safe**: ngữ nghĩa của nó về cơ bản là read-only. Client không yêu cầu và không kỳ vọng origin server thay đổi trạng thái như kết quả của việc áp dụng một request GET.

Phản ví dụ:

```http
GET /orders/42?operation=cancel HTTP/1.1
Host: shop.example.com

```

Nếu server diễn giải `operation=cancel` thành “chuyển đơn hàng 42 sang `CANCELLED`”, handler đã dùng GET để thực hiện thao tác thay đổi trạng thái nghiệp vụ mà client HTTP **không được mặc định là đang chủ ý yêu cầu**.

Một phản ví dụ khác:

```http
GET /accounts/u42/delete HTTP/1.1
Host: api.example.com

```

Nếu chỉ đọc tài liệu về cách xóa tài khoản thì GET có thể hợp lệ; nếu thực sự xóa tài khoản thì **vi phạm safe method semantics**. Đánh giá dựa trên **tác động được yêu cầu/áp dụng**, không dựa vào tên path.

### 2.1. Vì sao chỉ đổi status code không giải quyết được?

Giả sử controller thực thi lệnh hủy rồi trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"CANCELLED"}
```

hoặc:

```http
HTTP/1.1 204 No Content

```

Dù `200` hay `204`, **hành động ghi vẫn đã được thực hiện sau GET**. Status chỉ thông báo kết quả request đã xử lý; nó không thay đổi bản chất method trên đường truyền.

### 2.2. Đưa hành động vào query string vẫn là GET

Các đường dẫn sau đều là GET nếu method thực tế là GET:

```text
GET /users/42?delete=true
GET /orders/42?do=cancel
GET /payments/42?action=capture
GET /emails/send?template=receipt
GET /jobs/42?restart=1
```

RFC 9110 nêu rõ trường hợp URI chứa tham số có ý nghĩa **hành động**: **chủ sở hữu tài nguyên phải bảo đảm hành động unsafe đó bị vô hiệu hóa hoặc từ chối khi tài nguyên được truy cập bằng phương thức safe**. “Hãy đừng click vào link” hoặc “frontend không gọi GET này” không đủ; **server phải bảo vệ invariant**.

### 2.3. Những hậu quả thực tế của một GET ghi dữ liệu

Nếu GET thực hiện giao dịch, có thể xảy ra:

- Link scanner trong email/chat truy cập link và vô tình thực hiện hủy, xác nhận hoặc unsubscribe.
- Bot tìm kiếm hoặc công cụ kiểm tra liên kết truy cập URL mà không có ý định nghiệp vụ.
- Trình duyệt tạo preview/prefetch, tải link hoặc người dùng refresh/reload.
- Cache hoặc proxy phục vụ response cũ khiến hành động đáng lẽ xảy ra lại không chạy, hoặc revalidation tạo một request mới ngoài dự đoán.
- HTTP client tự retry GET sau lỗi mạng, tạo nhiều side effect.
- Website khác khiến trình duyệt nạn nhân điều hướng/gửi một request đọc tới endpoint nhạy cảm; nếu backend xem GET như lệnh ghi, đây là điểm rủi ro CSRF.

**Thiết kế GET sai có thể đồng thời gây thực hiện ngoài ý muốn và thực hiện thiếu**: có lúc crawler kích hoạt giao dịch, có lúc response được cache làm server không nhận GET. Vì vậy nó không chỉ là vấn đề “đặt tên đẹp cho REST”.

## 3. Phân biệt tác dụng phụ vận hành với thay đổi trạng thái do client yêu cầu

Một hiểu lầm theo chiều ngược lại là cho rằng GET không được ghi bất kỳ thứ gì, kể cả access log. HTTP **không đòi** server hoàn toàn không thay đổi trạng thái vật lý khi phục vụ phương thức safe.

| Server thực hiện khi nhận GET | Thường có vi phạm tính safe không? | Phân tích |
|---|---|---|
| Ghi access log và request ID | **Không** | Hoạt động quan sát nội bộ |
| Ghi metrics về thời gian phản hồi | **Không** | Client không yêu cầu cập nhật nghiệp vụ |
| Làm nóng cache, lưu bản biểu diễn tạm | **Không** | Hỗ trợ phục vụ lần đọc |
| Tính toán representation từ nhiều bảng | **Không** | Tạo dữ liệu trả về, không cập nhật tài nguyên nghiệp vụ |
| Cập nhật thống kê lưu lượng | **Không**, nếu chỉ là đo đạc ngoài ý định nghiệp vụ | Không phải yêu cầu thay đổi trạng thái sản phẩm |
| Đánh dấu tin nhắn là đã đọc theo yêu cầu người dùng | **Có vấn đề** | Đây có thể là trạng thái nghiệp vụ mà UI muốn thay đổi |
| Trừ số lượng tồn kho | **Sai** | GET đã thực hiện giao dịch ghi |
| Gửi email xác nhận thanh toán | **Sai** | Lệnh nghiệp vụ do request đọc kích hoạt |
| Hủy đăng ký bằng cách truy cập link | **Sai** | Link crawler có thể gửi GET |
| Khởi chạy job đắt tiền mỗi khi xem trang | **Có vấn đề** nếu job là hành động được yêu cầu/nhận dạng nghiệp vụ | Cần tách thao tác nộp lệnh khỏi đọc trạng thái |

Lưu ý tinh tế: Một GET có thể tốn CPU, ghi log hoặc tính phí hạ tầng theo cách server vận hành; **safe không có nghĩa “không tốn tài nguyên”**, cũng không bảo đảm không xuất hiện tác dụng phụ ngoài ý định. Nhưng nếu một thay đổi **là chức năng mà endpoint được thiết kế để client kích hoạt**, đó không còn là một truy vấn đọc phù hợp với GET.

### 3.1. Ranh giới khó: “đọc tin nhắn” và “đánh dấu đã đọc”

Một ứng dụng thường muốn khi người dùng xem tin nhắn thì trường `readAt` được cập nhật. Nếu **`GET /messages/123` mặc nhiên thay đổi `readAt`**, nó đã gắn một chuyển trạng thái người dùng có thể quan tâm vào phương thức đọc.

Một thiết kế tách bạch hơn:

```text
GET  /messages/123
    → đọc nội dung và trạng thái hiện tại

POST /messages/123/read-receipts
    → nộp ý định đánh dấu đã đọc

GET  /messages/123
    → thấy trạng thái mới
```

Hoặc API có thể dùng PATCH tài nguyên trạng thái người dùng với schema và precondition phù hợp. **Không phải mọi dữ liệu được ghi trong GET đều là lỗi**, nhưng **thao tác ghi được client chủ đích yêu cầu phải được mô hình hóa rõ bằng method phù hợp**.

## 4. Tại sao crawler, preview và browser prefetch khiến lỗi GET nguy hiểm?

HTTP định nghĩa GET safe chính để user agent có thể thực hiện những yêu cầu đọc **mà không phải xin người dùng xác nhận mỗi lần**.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant M as Ứng dụng email/chat
    participant B as Link scanner
    participant S as Origin server
    U->>M: Nhận thông báo có link /orders/42/cancel
    M->>B: Kiểm tra link / tạo preview
    B->>S: GET /orders/42/cancel
    Note over S: Handler sai: hủy đơn khi nhận GET
    S-->>B: 200 OK
    Note over U: Đơn có thể đã bị hủy trước khi người dùng click
```

Không phải mọi scanner đều theo mọi liên kết và không phải mọi browser tự prefetch mọi trang. Tuy nhiên, **ngay khả năng hợp lý rằng GET có thể được phát tự động đã đủ để server phải giữ ngữ nghĩa safe**.

### 4.1. Link “xóa tài khoản” trong email nên hoạt động thế nào?

Sai:

```text
Email có link:
https://app.example.com/users/me/delete?token=...
→ GET truy cập URL = xóa ngay
```

Mẫu an toàn hơn:

1. Link GET mở **trang xem thông tin và xác nhận yêu cầu**, không gây thay đổi nghiệp vụ.
2. Người dùng thực hiện hành động rõ ràng, ví dụ nhấn nút **Xác nhận xóa**.
3. Browser gửi **POST** đến một endpoint thao tác, hoặc DELETE qua JavaScript theo hợp đồng.
4. Server kiểm tra xác thực, quyền, token chống CSRF (khi cần), trạng thái tài nguyên và xác nhận/điều kiện bổ sung.
5. Response phân biệt xử lý hoàn tất với yêu cầu bất đồng bộ, rồi hiển thị kết quả bằng GET nếu thích hợp.

**Một token bí mật trong URL GET không làm GET được phép xóa.** Link scanner vẫn có thể theo link và gửi token đó. Token cũng có thể bị ghi trong browser history, logs hoặc nơi chia sẻ URL; cần chính sách bảo mật phù hợp.

### 4.2. Unsubscribe và những luồng một lần

Liên kết hủy nhận email, xác nhận đăng ký, đăng nhập bằng link hoặc đồng ý giao dịch có thể có yêu cầu sản phẩm riêng. Nguyên tắc chung vẫn là: **một request GET được user agent thực hiện chỉ để đọc link không nên tự hoàn tất thay đổi trạng thái quan trọng**. Nếu sản phẩm cần một hành động “một click”, hãy dùng một hợp đồng POST có chủ ý và tuân thủ giao thức/hệ sinh thái tương ứng, thay vì biến GET thuần thành lệnh gây hậu quả.

## 5. Cache càng làm rõ vì sao GET không phải lệnh nghiệp vụ

GET và HEAD có ngữ nghĩa caching chuẩn. Một cache có thể trả response đã lưu mà **không gửi GET mới tới origin**. Nếu ứng dụng dùng GET để đánh dấu “đã nhận hóa đơn”, người gọi không thể dự đoán handler có chạy hay không.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache/CDN
    participant S as Origin
    C->>K: GET /invoices/42?markPaid=true
    K->>S: GET /invoices/42?markPaid=true
    Note over S: Sai: cập nhật trạng thái PAID khi nhận GET
    S-->>K: 200 + Cache-Control: max-age=60
    K-->>C: 200 + representation
    C->>K: GET lại cùng URI
    K-->>C: 200 từ cache
    Note over S: Origin có thể không thấy GET thứ hai
```

Dù client nhận `200` cả hai lần, **hành động ghi có thể chỉ chạy một lần, nhiều lần hoặc không chạy ở origin trong lần xem cụ thể**, tùy cache và đường đi. Không thiết kế nghiệp vụ dựa trên việc GET chắc chắn sẽ gọi backend.

### 5.1. Cache hit khác transaction thành công

`Cache-Control: max-age=60` là chỉ dẫn về freshness, không phải cam kết business action sẽ xảy ra mỗi khi client xem URL. `ETag` và `304 Not Modified` phục vụ việc revalidate representation; chúng không nên kích hoạt thanh toán, phát email hoặc chuyển trạng thái resource.

Nếu muốn thay đổi trạng thái, chọn method unsafe đúng ngữ nghĩa, xử lý transaction và response, rồi **đọc representation mới bằng GET** theo chính sách cache phù hợp.

### 5.2. GET vẫn có thể bị cache dù URL có query string

Không được cho rằng `?do=cancel` sẽ ngăn mọi cache chỉ vì có dấu `?`. URI có query vẫn có thể được cache khi đáp ứng các điều kiện HTTP caching. Query parameter **không định nghĩa lại safe semantics** và cũng không tự tạo bảo vệ chống tái sử dụng response.

## 6. Sửa lỗi GET ghi dữ liệu: tách trang xác nhận khỏi lệnh thực hiện

Giả sử tính năng “hủy đơn” từng được tạo bằng:

```http
GET /orders/42/cancel HTTP/1.1
Host: api.example.com

```

Cách sửa không chỉ đổi `@GetMapping` thành `@PostMapping` ở một hàm. Cần định nghĩa lại cả **resource, method, dữ liệu, status, quyền và trải nghiệm người dùng**.

Một hợp đồng minh họa:

| Bước | Request | Ý nghĩa |
|---|---|---|
| Xem đơn | `GET /orders/42` | Đọc đơn và trạng thái hiện tại |
| Xem trang xác nhận | `GET /orders/42/cancel-confirmation` | Đọc thông tin tác động và điều kiện hủy |
| Yêu cầu hủy | `POST /orders/42/cancellations` | Nộp một yêu cầu hủy theo nghiệp vụ |
| Xem kết quả | `GET /orders/42` hoặc `GET /cancellation-jobs/abc` | Đọc trạng thái sau thao tác |

### 6.1. Request POST thực hiện thao tác ghi

```http
POST /orders/42/cancellations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 31

{"reason":"requested-by-owner"}
```

Server xử lý theo hợp đồng:

- Kiểm tra caller có quyền hủy **đúng đơn và tenant** không.
- Kiểm tra trạng thái đơn có còn được hủy không.
- Áp dụng transaction hoặc tạo cancellation request/job.
- Trả response tương ứng: `200`, `201`, `202`, `204`, `303` hoặc lỗi tùy tiến trình thực tế.
- Cung cấp phương thức tra cứu kết quả/đối soát để client không gửi lại lệnh thiếu kiểm soát.

**POST ở đây không nhất thiết tạo đơn hàng mới**: nó nộp một **lệnh hủy** hoặc tạo một resource yêu cầu hủy, theo thiết kế. Đây vừa là cách sửa lỗi GET, vừa là ví dụ trực tiếp của việc POST không đồng nhất với create.

### 6.2. POST/Redirect/GET sau hành động hoàn tất

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: GET /orders/42/cancel-confirmation
    S-->>B: 200 OK + trang xác nhận
    Note over B: Người dùng chủ động nhấn Xác nhận
    B->>S: POST /orders/42/cancellations
    Note over S: Kiểm tra quyền và xử lý nghiệp vụ
    S-->>B: 303 See Other, Location: /orders/42
    B->>S: GET /orders/42
    S-->>B: 200 OK + trạng thái đơn mới
```

Mẫu **POST/Redirect/GET (PRG)** giúp browser khi refresh trang kết quả sẽ **gửi GET đọc**, thay vì tự nộp lại POST. Nhưng PRG **không bảo đảm** chống double-click, retry POST do timeout hoặc hai request song song. Việc chống trùng cần cơ chế riêng ở API hoặc dữ liệu.

### 6.3. Khi phải duy trì link GET cũ

Trong quá trình migration, endpoint cũ như `GET /orders/42/cancel` phải **ngừng thực hiện hủy khi được gọi bằng GET**. Nó có thể:

- Trả trang hướng dẫn/xác nhận mà không làm thay đổi trạng thái.
- Redirect bằng `303` hoặc một redirect phù hợp tới **trang đọc xác nhận**, nếu an toàn.
- Trả lỗi rõ ràng và yêu cầu client cập nhật theo hợp đồng mới.

**Không chỉ thêm endpoint POST mới nhưng vẫn giữ GET cũ âm thầm hủy đơn**. Khi đó scanner và bookmark cũ vẫn kích hoạt nguy cơ ban đầu.

## 7. POST chuẩn hóa điều gì?

Theo [RFC 9110, mục 9.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3), **POST yêu cầu tài nguyên đích xử lý representation được gửi kèm theo ngữ nghĩa riêng của resource**. Những ví dụ chuẩn bao gồm cung cấp một khối dữ liệu để xử lý, nộp thông tin form, gửi thông điệp, append dữ liệu vào resource hoặc tạo resource mới.

Vì thế, POST là **phương thức xử lý nội dung theo tài nguyên đích**, không phải lệnh SQL INSERT dùng chung.

### 7.1. Nhiều trường hợp POST không chỉ là tạo mới

| Request minh họa | Ý định ứng dụng | Status thường có thể phù hợp | Có nhất thiết tạo tài nguyên mới không? |
|---|---|---|---|
| `POST /orders` | Nộp đơn hàng mới | `201 Created` | Có thể có |
| `POST /orders/42/cancellations` | Yêu cầu xử lý hủy đơn | `200`, `202`, `204` hoặc `201` | Không bắt buộc tạo đơn mới |
| `POST /payments/42/captures` | Yêu cầu capture thanh toán | `200`/`202`/`409` tùy kết quả | Không phải tạo “payment” mới theo mặc định |
| `POST /calculate` | Xử lý phép tính từ body | `200 OK` | Có thể không |
| `POST /search` | Xử lý bộ lọc truy vấn phức tạp | `200 OK` | Có thể không |
| `POST /reports/exports` | Khởi tạo export job | `202 Accepted` hoặc `201 Created` | Có thể tạo job, chưa có file |
| `POST /messages` | Tiếp nhận thông điệp vào một collection | `201`, `202`, `200` | Có thể tạo message |
| `POST /forms/contact` | Tiếp nhận form liên hệ | `200`, `202`, `303` | Có thể chỉ nhận lệnh |
| `POST /carts/42/items` | Yêu cầu thêm item vào cart | `200`/`201` | Phụ thuộc mô hình resource và hợp đồng |

**HTTP không định nghĩa tự động thao tác DB cho từng URL.** Một POST có thể ghi một hoặc nhiều bảng, gửi message, gọi service khác, hoặc chỉ tính toán dữ liệu rồi trả kết quả. Tài nguyên đích và tài liệu API quyết định.

### 7.2. POST không yêu cầu body phải là JSON

Một POST có thể mang:

- `application/json` cho API nhận JSON.
- `application/x-www-form-urlencoded` cho HTML form truyền thống.
- `multipart/form-data` cho upload các phần dữ liệu/tệp.
- `text/plain`, `application/octet-stream` hoặc media type chuyên biệt.
- Body rỗng nếu ý nghĩa endpoint **không cần request content** theo hợp đồng.

Ví dụ `POST /jobs/42/retry` có thể được ứng dụng định nghĩa như một lệnh không có body, với điều kiện đủ quyền và được phép. Không có quy tắc HTTP chung rằng **POST phải có JSON object và response phải là `201`**.

### 7.3. Không đánh đồng “endpoint có chữ create” và POST

`POST /orders/create` có thể là một URI do ứng dụng định nghĩa, nhưng phần `/create` không trao thêm ngữ nghĩa chuẩn. Một resource collection `/orders` với POST là thiết kế phổ biến hơn vì diễn đạt “nộp representation để collection xử lý”. Tuy nhiên **HTTP không bắt buộc mọi path phải dùng danh từ số nhiều**, nên chỉ đánh giá tính đúng dựa trên nội dung hợp đồng và method.

## 8. POST xử lý yêu cầu tính toán: ví dụ không tạo tài nguyên

Giả sử một endpoint tính toán đơn giản:

```http
POST /calculations/sum HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 32

{"a":12,"b":7,"operation":"sum"}
```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"result":19}
```

Server có thể chỉ tính `12 + 7` trong bộ nhớ rồi trả kết quả. **Không có resource mới nào bắt buộc được tạo**. POST có thể chỉ đọc/tính toán ở **một API cụ thể**, dù method POST **không được HTTP mặc định xếp là safe/idempotent**.

### 8.1. Tại sao không mặc định dùng GET cho mọi phép tính?

Nếu phép tính thực sự read-only, GET cũng là một lựa chọn tốt khi đầu vào có thể mô tả tự nhiên bằng URI:

```http
GET /calculations/sum?a=12&b=7 HTTP/1.1
Host: api.example.com

```

Nhưng POST có thể được chọn theo hợp đồng để xử lý payload phức tạp, quá dài hoặc có media type chuyên biệt. **Việc chọn POST không chứng minh có thao tác INSERT**, và lựa chọn GET chỉ phù hợp nếu handler giữ đúng tính safe.

**Lưu ý bảo mật:** POST body không tự được mã hóa; HTTPS/TLS vẫn cần thiết để bảo vệ dữ liệu trên đường truyền. Dữ liệu nhạy cảm cũng cần policy logging, authorization và caching phù hợp.

## 9. POST bất đồng bộ: 202 không có nghĩa đã tạo xong hoặc hoàn tất

Một ví dụ khác không nên gọi ngay là “create”: client nộp yêu cầu xuất báo cáo.

```http
POST /reports/exports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reportId":"sales-2026-11","format":"csv"}
```

Server chỉ nhận job vào hàng đợi:

```http
HTTP/1.1 202 Accepted
Location: /jobs/export-71
Content-Type: application/json

{"jobId":"export-71","state":"QUEUED"}
```

**`202 Accepted` không bảo đảm công việc đã hoàn tất**, thậm chí job sau đó có thể thất bại. `Location` ở đây là một lựa chọn hợp đồng hữu ích để client tra cứu trạng thái job; **HTTP không bắt buộc mọi `202` đều có Location**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Worker
    C->>A: POST /reports/exports
    A-->>C: 202 Accepted + Location /jobs/export-71
    A->>W: Đưa tác vụ vào hàng đợi
    C->>A: GET /jobs/export-71
    A-->>C: 200 + state RUNNING
    W-->>A: Lưu kết quả hoặc lỗi
    C->>A: GET /jobs/export-71
    A-->>C: 200 + state SUCCEEDED/FAILED
```

Nếu API tạo một **job resource** và muốn diễn đạt tạo mới, `201 Created` cũng có thể được dùng trong một thiết kế khác, nhưng vẫn cần phân biệt **job được tạo** với **báo cáo đã xuất xong**. Status phải mô tả kết quả HTTP thực sự, không suy từ tên method POST.

## 10. POST và các mã 200, 201, 202, 204, 303

Một cách ghi nhớ quá đơn giản là “POST → 201”. Trên thực tế status phản ánh **điều đã xảy ra khi server xử lý request**, không phải một bảng mã gắn cứng với method.

| Status | POST có thể dùng khi | Không được suy ra |
|---|---|---|
| **`200 OK`** | Đã xử lý thành công và response có representation kết quả | Server chắc chắn tạo resource mới |
| **`201 Created`** | Đã tạo một hoặc nhiều tài nguyên mới | Chỉ POST mới được trả 201; tài nguyên mới luôn tại URI collection |
| **`202 Accepted`** | Request được chấp nhận xử lý nhưng chưa hoàn tất | Tác vụ cuối cùng chắc chắn thành công |
| **`204 No Content`** | Request đã được xử lý thành công, không cần content | Không có thay đổi trạng thái |
| **`303 See Other`** | Hướng client đọc kết quả ở URI khác bằng GET | POST trở thành cacheable hoặc idempotent |
| `400 Bad Request` | Cú pháp request lỗi | Mọi lỗi nghiệp vụ đều chỉ có thể là 400 |
| `401 Unauthorized` | Thiếu/sai credentials | Caller được phép thao tác nếu chỉ thêm body |
| `403 Forbidden` | Server từ chối quyền thực hiện | Resource không tồn tại |
| `409 Conflict` | Request xung đột với trạng thái resource | Có thể retry y hệt mà không xem trạng thái |
| `415 Unsupported Media Type` | Media type content không được server hỗ trợ | Cứ JSON là được, không cần schema |
| `422 Unprocessable Content` | Request content hiểu được nhưng chỉ dẫn không xử lý được | Server chưa đọc body |
| `429 Too Many Requests` | Vượt giới hạn tần suất | POST retry sau chờ chắc chắn không trùng nghiệp vụ |
| `500/502/503/504` | Lỗi server/gateway/upstream | Origin chưa commit thao tác |

### 10.1. Response POST tạo resource

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 47

{"customerId":"u42","sku":"KB-01","quantity":1}
```

Khi tạo thành công:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123","status":"PENDING"}
```

`Location` xác định URI resource mới theo response này. Nếu client muốn đọc đơn, có thể gửi `GET /orders/123` theo quyền truy cập và cache policy. **Đây là một trường hợp POST tạo mới, không phải định nghĩa duy nhất của POST.**

### 10.2. Response POST xử lý xong nhưng không tạo resource mới

```http
HTTP/1.1 204 No Content

```

Ví dụ một lệnh nghiệp vụ được xử lý thành công và không có thông tin kết quả cần trả. `204` không có response content, nên client **không cố parse JSON body**. Nếu cần mô tả kết quả, `200` cùng body có thể thích hợp hơn.

### 10.3. Response POST chuyển hướng tới trang kết quả

```http
HTTP/1.1 303 See Other
Location: /orders/123

```

`303` hướng client truy xuất URI kết quả bằng GET, thường dùng trong trình duyệt sau form submission. Nó không chứng minh GET được phép tự thực thi lại hành động tạo đơn. GET sau redirect **chỉ đọc trạng thái**.

## 11. Location và Content-Location không phải một header

Khi POST tạo resource:

```http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":"123"}
```

**`Location`** thường chỉ resource được tạo (trong `201`) hoặc URI redirect (trong `3xx`). **`Content-Location`**, nếu được gửi, mô tả URI của representation trong response và có vai trò riêng trong quy tắc caching.

Một ví dụ ngoại lệ của POST cache:

```http
POST /reports/summary HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"recalculate":true}
```

Nếu server thật sự trả representation hiện tại của **chính target URI**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /reports/summary
Cache-Control: public, max-age=60

{"period":"2026-11","total":42}
```

Theo RFC 9110, response POST có **freshness information rõ ràng** và **`Content-Location` bằng URI đích** có thể được dùng như representation cho **GET/HEAD về sau** nếu các điều kiện caching khác thỏa. **Nó không tự dùng để trả lời một POST thứ hai** và không tạo idempotency cho thao tác xử lý.

Trường hợp response phụ thuộc tùy ý vào body POST mà không thể xem là representation ổn định của target URI, không nên dùng `Content-Location`/cache policy như trên. **HTTP không cho phép đánh tráo một representation theo body với một representation có thể lấy bằng GET cùng URI một cách tùy tiện.**

## 12. Safe, idempotent và cacheable: vì sao hai lỗi này thường đi cùng nhau?

Một API dùng GET để thay đổi trạng thái thường làm hỏng kỳ vọng **safe/idempotent/cacheable**. Một API coi POST như “create” thường bỏ sót khả năng POST có quy trình xử lý khác, và đôi khi cố tự retry mọi POST như PUT.

| Method | Safe? | Idempotent theo method? | Khả năng cache của response |
|---|---|---|---|
| **GET** | **Có** | **Có** | Có thể theo quy tắc HTTP cache |
| **HEAD** | **Có** | **Có** | Có thể, không có response content |
| **POST** | Không | **Không mặc định** | Có điều kiện đặc biệt với freshness và `Content-Location` |
| **PUT** | Không | **Có** | Không cacheable |
| **PATCH** | Không | **Không mặc định** | Có ngoại lệ theo RFC 5789 |
| **DELETE** | Không | **Có** | Không cacheable |
| **OPTIONS** | Có | Có | Không cacheable theo HTTP Semantics |
| **TRACE** | Có | Có | Không cacheable |
| **CONNECT** | Không | Không mặc định | Không cacheable |

### 12.1. Safe không có nghĩa “không ghi log”

GET safe theo **tác động mà client yêu cầu**. Server có thể ghi log hoặc cache warming như tác dụng phụ. Nhưng dùng GET để tạo đơn, chuyển tiền hoặc hủy đơn là lỗi thiết kế.

### 12.2. Idempotent không có nghĩa response luôn giống nhau

PUT cùng representation có thể lần đầu trả `201`, lần sau `204`. DELETE lần đầu `204`, lần sau `404`. Hai method ấy vẫn idempotent theo hiệu ứng được yêu cầu. **Không biến POST thành idempotent chỉ vì cùng body JSON**; tùy resource, mỗi POST có thể tạo một giao dịch khác nhau.

### 12.3. Cacheable không đồng nghĩa safe

OPTIONS và TRACE là safe nhưng response không cacheable theo HTTP Semantics. POST không safe nhưng có ngoại lệ caching vừa nêu. Cache và browser preflight cache cũng là hai cơ chế khác nhau: `Access-Control-Max-Age` không làm response OPTIONS thông thường cacheable.

## 13. Chọn POST, PUT, PATCH hay DELETE thay cho GET có tác dụng ghi

Không có quy tắc “mọi thứ không phải GET đều phải POST”. Hãy chọn theo ý định thay đổi resource.

| Ý định | Thiết kế có thể phù hợp | Điều cần kiểm tra |
|---|---|---|
| Nộp dữ liệu để tạo resource dưới collection | `POST /orders` | `201`, `Location`, duplicate request |
| Tạo/thay thế trạng thái tại URI client chọn | `PUT /profiles/u42` | Representation đầy đủ, `If-Match` hoặc create-only |
| Áp dụng tập thay đổi có định dạng | `PATCH /profiles/u42` | Media type, atomicity, concurrency |
| Gỡ quan hệ resource ở URI | `DELETE /documents/42` | Xóa vật lý/soft delete/cascade theo hợp đồng |
| Yêu cầu hủy một đơn nhưng vẫn lưu lịch sử | `POST /orders/42/cancellations` | Hợp đồng cancellation và quyền |
| Gửi lệnh capture thanh toán | `POST /payments/42/captures` | Đối soát giao dịch, idempotency key |
| Ghi nhận thay đổi trạng thái theo patch document | `PATCH /orders/42` | Trường hợp nghiệp vụ cho phép sửa trạng thái trực tiếp |
| Tạo job tái tạo báo cáo | `POST /reports/exports` | `202`, polling và trạng thái job |

**Hủy đơn không tự đồng nghĩa DELETE đơn.** Nếu đơn phải tồn tại để đối soát, truy vấn lịch sử hoặc báo cáo, một resource yêu cầu hủy hoặc patch trạng thái có thể hợp lý hơn. HTTP DELETE yêu cầu gỡ quan hệ resource đích với chức năng hiện tại, **không định nghĩa business cancellation**.

### 13.1. Tại sao PUT khác POST?

`PUT /profiles/u42` đặt trạng thái tài nguyên ở URI đích theo representation được gửi. Trong khi đó `POST /profiles` yêu cầu collection hoặc resource đích xử lý request content; server có thể quyết định tạo một URI mới.

```http
PUT /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"displayName":"Linh","timezone":"Asia/Ho_Chi_Minh"}
```

PUT có thể tạo hoặc thay thế trạng thái ở `/profiles/u42` nếu được phép, không chỉ “update”. PUT **idempotent** theo ngữ nghĩa method. Nếu dùng PUT để “cộng thêm 1” mỗi lượt, việc lặp request tạo tác động cộng dồn là không phù hợp với ngữ nghĩa ấy.

### 13.2. PATCH không phải JSON nào cũng merge được

`PATCH /profiles/u42` dùng một patch document theo media type được thỏa thuận, ví dụ JSON Patch:

```http
PATCH /profiles/u42 HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json

[{"op":"replace","path":"/displayName","value":"Linh"}]
```

JSON Merge Patch dùng `application/merge-patch+json` và quy tắc riêng (giá trị `null` có thể có nghĩa xóa thuộc tính). **Đừng đặt `Content-Type: application/json-patch+json` rồi gửi object kiểu Merge Patch**. RFC 5789 yêu cầu PATCH áp dụng nguyên tử: hoặc toàn bộ tập thay đổi thành công, hoặc không để lại trạng thái cập nhật một phần.

## 14. POST không idempotent mặc định: duplicate và timeout

Một lỗi khác xuất hiện từ tư duy “POST chỉ tạo mới”: developer thường nghĩ client gửi POST một lần thì server tạo đúng một resource, nếu timeout thì “chắc chưa tạo”. Trong hệ thống phân tán, **request có thể đã commit nhưng response bị mất**.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    C->>G: POST /orders (payload X)
    G->>S: Chuyển request POST
    Note over S: Commit đơn hàng 123 thành công
    S--xG: Response bị mất
    G-->>C: 504 Gateway Timeout
    Note over C: Không biết origin đã tạo hay chưa
    C->>G: POST /orders lần nữa, payload X
    G->>S: Chuyển POST lại
    Note over S: Có thể tạo đơn hàng 124
```

`504` có thể do gateway trả khi upstream xử lý quá thời hạn; nó **không chứng minh origin chưa commit**. Một timeout trước khi client nhận response cũng không phải một HTTP status do origin trả.

### 14.1. Idempotency key là hợp đồng tầng API

Một số API cho phép client gửi key duy nhất cho **một ý định nghiệp vụ**:

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: checkout-42-abc
Content-Length: 47

{"customerId":"u42","sku":"KB-01","quantity":1}
```

Khi triển khai phù hợp, server:

1. Xác định phạm vi key theo caller/tenant hoặc operation thích hợp.
2. Kiểm tra key đã được dùng chưa và fingerprint payload có khớp không.
3. Ghi nhận trạng thái xử lý/kết quả và thao tác nghiệp vụ theo một cơ chế nhất quán.
4. Nếu request lặp cùng ý định, trả kết quả đã lưu hoặc trạng thái xử lý theo **hợp đồng API**.
5. Nếu key giống nhưng payload khác, từ chối thay vì trộn hai thao tác.
6. Định nghĩa TTL, xử lý request song song và quy tắc trả lỗi.

**Đây không phải cơ chế tự động của mọi server HTTP.** Một header `Idempotency-Key` không có tác dụng nếu API không công bố và triển khai hỗ trợ. Idempotency key cũng không thay thế transaction, kiểm tra quyền hay chính sách chống CSRF.

### 14.2. POST/Redirect/GET không tự chống double submit

Sau POST thành công, server có thể trả `303 See Other` để browser chuyển sang GET đọc trang kết quả. Điều này hạn chế việc refresh trang xác nhận nộp lại POST. Nhưng **hai click nhanh, request đồng thời hoặc retry do mất response trước `303` vẫn có thể tạo lệnh trùng**. Với nghiệp vụ quan trọng, cần idempotency/unique constraints/đối soát riêng.

### 14.3. POST tìm kiếm có phải luôn cần idempotency key?

Không. Một `POST /search` chỉ đọc có thể có rủi ro duplicate thấp; hợp đồng có thể cho phép retry trong một số tình huống. Nhưng method POST **không được HTTP mặc định bảo đảm idempotent**, nên client cần biết endpoint cụ thể có được phép retry hay không. Không suy từ mọi POST rằng “cần tạo record mới” hoặc “có thể retry theo rule GET”.

## 15. Content-Type, Accept và request body không quyết định method

`Content-Type` mô tả media type của **request content được gửi**. `Accept` thể hiện loại representation mà client muốn nhận trong **response**. Chúng không phải tên chức năng nghiệp vụ.

| Trường | Ví dụ | Tác dụng |
|---|---|---|
| Request `Content-Type` | `application/json` | Body gửi lên là JSON |
| Request `Accept` | `application/json` | Client muốn nhận response JSON nếu có |
| Response `Content-Type` | `application/problem+json` | Response body là problem details JSON nếu API dùng |
| Request `Accept-Language` | `vi, en;q=0.8` | Ưu tiên ngôn ngữ response |
| Response `Vary` | `Accept-Language` | Header ảnh hưởng chọn representation |
| Request `If-Match` | `"profile-v7"` | Chỉ áp dụng thao tác nếu ETag mạnh hiện tại khớp |

Một POST có thể dùng `multipart/form-data` để upload, `application/x-www-form-urlencoded` để gửi form hoặc media type riêng cho dữ liệu được nộp. **Không có quy tắc POST phải là JSON và phải trả resource mới**.

### 15.1. GET body không phải cách hợp pháp hóa lệnh ghi

GET request content **không có ngữ nghĩa chung do HTTP định nghĩa**. Vì vậy không dùng:

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"action":"cancel"}
```

để “giữ method GET cho tiện cache” nhưng yêu cầu hủy trong body. Một số client, proxy và server có thể bỏ qua/từ chối GET body; request còn có rủi ro framing/request smuggling khi các thành phần hiểu khác nhau. **Method GET vẫn safe về ý định chuẩn**, không trở thành POST chỉ vì body chứa JSON.

### 15.2. POST có thể không mang body

```http
POST /jobs/42/retry HTTP/1.1
Host: api.example.com
Content-Length: 0

```

Nếu hợp đồng ứng dụng định nghĩa việc nộp một lệnh retry cho job 42 mà không cần payload, POST có thể hợp lệ với body rỗng. **Đừng bắt mọi POST phải có JSON chỉ dựa trên method**; hãy kiểm tra schema/resource contract.

### 15.3. Media type không khớp có thể trả 415

Nếu API yêu cầu JSON Patch nhưng nhận `Content-Type: application/xml`, có thể trả `415 Unsupported Media Type`. Nếu media type hợp lệ nhưng patch không thể áp dụng theo ngữ nghĩa, `422 Unprocessable Content` hoặc status khác theo hợp đồng có thể phù hợp. **Status phải gắn với nguyên nhân**, không được gom mọi lỗi thành “POST sai vì không tạo mới”.

## 16. Redirect: 303, 307 và 308 thay đổi cách client tiếp tục

Sau thao tác ghi, việc client xử lý redirect cần đúng status:

| Status | Ngữ nghĩa quan trọng | Tác động lên method khi theo redirect |
|---|---|---|
| `301 Moved Permanently` | URI chuyển lâu dài | Có ngoại lệ lịch sử về POST chuyển GET ở một số client |
| `302 Found` | Redirect tạm | Có hành vi tương thích POST → GET trong một số client |
| **`303 See Other`** | Hướng client đọc kết quả từ URI khác | Thường dùng GET cho URI kết quả |
| **`307 Temporary Redirect`** | Redirect tạm giữ nguyên method | **Không đổi POST/PUT/PATCH/DELETE thành GET** |
| **`308 Permanent Redirect`** | Redirect lâu dài giữ nguyên method | **Không đổi method** |

Nếu client POST nộp form và server muốn hiển thị kết quả, `303` thường phù hợp. **Nếu client tự theo `307` sau POST, body POST có thể được gửi lại đến URI mới**; cần xác minh đích, credentials và hợp đồng, tránh phát request ghi tới host không đáng tin.

GET sau redirect cũng phải giữ safe: một URI kết quả `GET /orders/123` **không được lặp thao tác tạo/hủy đơn**.

## 17. Cache invalidation sau POST và vì sao GET không nên phụ thuộc side effect

Theo RFC 9111, khi cache quan sát **non-error response** cho một unsafe method như POST/PUT/PATCH/DELETE, nó phải vô hiệu hóa các response lưu liên quan target URI theo quy tắc. Nhưng cache **không thể biết** một thao tác ghi đi đường khác mà nó không nhìn thấy.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /orders/42
    K->>O: GET /orders/42
    O-->>K: 200 + ETag "v7" + body cũ
    K-->>C: 200 + body cũ
    C->>O: POST /orders/42/cancellations (bỏ qua cache)
    O-->>C: 204 No Content
    C->>K: GET /orders/42
    K-->>C: Có thể còn body v7 nếu cache chưa invalidated
```

**POST là lệnh ghi phù hợp trong ví dụ, nhưng hệ thống vẫn cần thiết kế đồng bộ cache**. Nếu POST không qua CDN, CDN có thể cần purge riêng. Nếu nhiều URI phản ánh cùng đơn hàng (ví dụ trang danh sách và tổng hợp), invalidation mặc định chỉ theo target URI không đủ để làm mới mọi biểu diễn.

### 17.1. GET trả 304 không có nghĩa chưa có thao tác ghi nào trên thế giới

GET có `If-None-Match` và nhận `304 Not Modified` nghĩa là representation phù hợp với validator theo điều kiện request; response không có body. Điều này **không chứng minh** mọi subsystem không thay đổi trạng thái. Cần hiểu validator gắn với representation nào, đường cache nào được dùng và tác động nghiệp vụ nào thực sự xảy ra.

### 17.2. Cacheability và safety không phải cùng một điều

- GET/HEAD có semantics caching, nhưng `Cache-Control: no-store` có thể cấm lưu response cụ thể.
- POST không safe nhưng có trường hợp caching giới hạn như phần trước.
- PUT/DELETE idempotent nhưng response không cacheable.
- OPTIONS safe nhưng response không cacheable theo HTTP Semantics; CORS preflight cache của browser là cơ chế riêng.

## 18. Bảo mật: CSRF, CORS và xác thực khi đổi GET thành thao tác ghi

Một trong những hậu quả nguy hiểm nhất của GET có side effect là **CSRF**. Trình duyệt có thể được điều hướng tới URL hoặc phát các yêu cầu đọc theo nhiều cơ chế mà không cần trang độc hại đọc được response. Nếu server thực hiện chuyển tiền/xóa tài khoản khi nhận GET cùng cookie người dùng, rủi ro nghiêm trọng.

Nguyên tắc phòng vệ:

1. **Không thực hiện hành động nghiệp vụ unsafe bằng GET/HEAD/OPTIONS/TRACE**. Đây là ranh giới phương thức quan trọng.
2. **Dùng method unsafe đúng ngữ nghĩa** cho tạo/sửa/xóa/nộp lệnh, rồi kiểm tra authentication/authorization.
3. **Chống CSRF** đối với ứng dụng dựa vào cookie và các nguồn credentials tự động gửi: token CSRF, kiểm tra Origin/Referer phù hợp, SameSite cookies và cơ chế khác theo threat model.
4. **Không coi CORS là chống CSRF**. CORS chủ yếu kiểm soát khả năng script cross-origin truy cập response và một số điều kiện gửi request; nó không tự chặn mọi kiểu navigation hay HTML form submission.
5. **Xác thực quyền trên resource thực**, không chỉ kiểm tra người dùng đăng nhập: user A không được hủy/xóa resource của user B.
6. **Không log token hoặc dữ liệu nhạy cảm** trong URL/query; URL có thể xuất hiện ở history, analytics và intermediary logs.
7. **Giới hạn redirect và origin** trước khi chuyển credentials hoặc body nhạy cảm sang URI khác.
8. **Đối soát giao dịch** khi response bị mất; không retry POST tác động tài chính chỉ vì browser báo lỗi.
9. **Không dùng GET có một token bí mật để “bỏ qua CSRF”** nếu GET đó vẫn thực hiện một thay đổi nghiệp vụ; scanner/link preview vẫn có thể kích hoạt.

### 18.1. CORS preflight không phải bằng chứng API đã chấp nhận POST

Trình duyệt gửi cross-origin `POST` với `Content-Type: application/json` hoặc header `Authorization` có thể phát **OPTIONS preflight** trước request thật. Preflight `204` và các header `Access-Control-Allow-*` chỉ xác nhận một phần chính sách cross-origin, **không chứng minh POST thật đã chạy hay đủ quyền**.

Nếu preflight thất bại, request thật thường chưa được gửi. Nếu request thật đã gửi nhưng response CORS không hợp lệ, JavaScript có thể báo lỗi dù server đã xử lý POST; với giao dịch quan trọng cần **đối soát trước khi retry**.

## 19. Framework Java/Spring: code phản ví dụ và cách sửa

### 19.1. Antipattern: GET hủy đơn

```java
// PHẢN VÍ DỤ: không áp dụng trong API thật.
@RestController
class BadOrderController {
    private final OrderService orders;

    BadOrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{id}/cancel")
    public String cancel(@PathVariable String id) {
        orders.cancel(id); // Thao tác ghi nằm dưới GET.
        return "cancelled";
    }
}
```

Framework có thể nhận và xử lý request, nhưng **handler sai hợp đồng GET**. Việc chuyển return type sang `ResponseEntity<Void>` hay đổi status sang `204` không sửa lỗi nếu `orders.cancel(id)` vẫn được gọi khi nhận GET.

### 19.2. Thiết kế lại: GET chỉ đọc, POST gửi lệnh

```java
// Ví dụ Spring MVC minh họa routing; bỏ qua import và bảo mật chi tiết.
@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> get(@PathVariable String id) {
        OrderView view = orders.findVisibleOrder(id);
        return ResponseEntity.ok(view);
    }

    @PostMapping("/{id}/cancellations")
    public ResponseEntity<Void> requestCancellation(
            @PathVariable String id,
            @RequestBody CancellationRequest input) {

        // Service phải kiểm tra caller/tenant, trạng thái và chống gửi trùng.
        CancellationResult result = orders.requestCancellation(id, input);
        return ResponseEntity
                .accepted()
                .location(URI.create("/jobs/" + result.jobId()))
                .build();
    }
}
```

**Giả định trong ví dụ:** `orders.requestCancellation(...)` chỉ **tiếp nhận yêu cầu** và trả một job ID; vì thế `202 Accepted` cùng `Location` là hợp lý. Nếu service **hủy xong đồng bộ**, phải thay status/representation theo kết quả thật thay vì luôn trả `202`. Mã minh họa lược bớt imports, kiểu dữ liệu và bảo mật để tập trung vào ranh giới method.

### 19.3. Tách route không đủ: phải sửa cả hành vi server

Trong quá trình chuyển đổi, cần kiểm tra:

- `GET /orders/{id}/cancel` cũ không còn gọi `orders.cancel(...)` nữa.
- Link/button trên UI không gửi GET để thay đổi trạng thái.
- POST mới có authentication, authorization, CSRF khi phù hợp và validation.
- Job/operation tránh trùng nếu có retry.
- Không phát email nhiều lần vì hai request cùng ý định.
- Cache/CDN được invalidated hoặc có TTL/purge phù hợp.
- API docs, client SDK và các integration cũ được cập nhật.

### 19.4. Method override không biến POST trên wire thành GET

HTML form truyền thống chủ yếu hỗ trợ GET/POST. Một framework có thể có convention `_method=DELETE` hoặc header method override để định tuyến nội bộ. Nếu request wire-level là POST, intermediary vẫn quan sát **POST**, trừ khi nó có logic override phù hợp. Vì vậy cần thiết kế caching, logging và security phù hợp, không suy từ annotation của framework rằng mọi lớp mạng thấy cùng method.

## 20. Thiết kế test phát hiện GET có side effect

Không chỉ kiểm tra status `200`; cần kiểm tra **trạng thái nghiệp vụ trước và sau request**.

Một chiến lược contract/integration test:

| Trường hợp | Request | Kỳ vọng |
|---|---|---|
| Đọc đơn | `GET /orders/42` | Representation đúng, trạng thái đơn không đổi |
| Truy cập link cũ | `GET /orders/42/cancel` | Không gọi nghiệp vụ hủy; trả trang xác nhận hoặc lỗi an toàn |
| HEAD metadata | `HEAD /orders/42` | Không thay trạng thái; không có response content |
| Hỏi capability | `OPTIONS /orders/42` | Không hủy/sửa; trả metadata nếu hỗ trợ |
| Gửi yêu cầu hủy | `POST /orders/42/cancellations` | Đúng permission, transaction, status |
| POST hai lần cùng operation key | Hai POST cùng key/payload | Cách xử lý trùng đúng hợp đồng |
| POST hai lần không key | Hai POST giống nhau | Không mặc định cho rằng server đã dedupe; policy phải rõ |
| POST timeout sau commit | Mô phỏng lỗi response | Client đối soát trước khi retry |
| Một user khác hủy đơn | POST với caller không đủ quyền | `403`/`404` theo chính sách, đơn không thay |
| Request sai media type | POST JSON endpoint nhận XML | Lỗi như `415` theo hợp đồng |
| GET qua cache | GET lặp khi cache fresh | Không có hành động nghiệp vụ phụ thuộc số lượt gọi origin |

### 20.1. Kiểm thử hành động ghi không còn nằm sau GET

Mã giả cho test (phụ thuộc framework thực tế):

```text
given order 42 has status PENDING

when GET /orders/42/cancel
then no call to cancelOrder(...)
and order 42 still has status PENDING
and response is informational or rejects the unsafe action

when POST /orders/42/cancellations with authorized caller
then validate request and start/perform the cancellation according to contract
and return the correct status (202 if queued, 204 if completed with no body)
```

**Test GET không thay đổi DB không đủ nếu GET phát event ra broker hoặc gọi payment API**. Phải kiểm tra cả các side effect có ý nghĩa nghiệp vụ như message, email, thanh toán hoặc job scheduling. Ngược lại, **đừng fail test chỉ vì access log hoặc metric tăng**, bởi đó có thể là tác dụng phụ vận hành hợp lệ.

## 21. Thực hành cURL: quan sát method/status thật

Các domain `api.example.com`/`app.example.com` chỉ minh họa cú pháp; không khẳng định endpoint tồn tại. **Không gửi POST/DELETE/PATCH lên hệ thống thật khi chưa có quyền và môi trường thử nghiệm**.

### 21.1. GET chỉ đọc trạng thái đơn hàng

```bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.com/orders/42'
```

Kiểm tra status, `Content-Type`, `ETag`, `Cache-Control` và body. **Đừng dùng một GET phá hủy chỉ để kiểm tra server đang có bug hay không**.

### 21.2. POST một yêu cầu hủy theo hợp đồng

```bash
curl -i -X POST \
  'https://api.example.com/orders/42/cancellations' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"reason":"requested-by-owner"}'
```

Nếu nhận `202`, theo dõi job theo hợp đồng. Nếu nhận `409`, kiểm tra trạng thái đơn; nếu nhận `415`, kiểm tra request media type. **POST không bắt buộc trả `201`**.

### 21.3. POST tính toán không tạo resource

```bash
curl -i -X POST \
  'https://api.example.com/calculations/sum' \
  -H 'Content-Type: application/json' \
  --data-binary '{"a":12,"b":7,"operation":"sum"}'
```

Một `200 OK` với `{"result":19}` có thể hoàn toàn đúng. Chỉ từ POST không suy ra server phải tạo resource.

### 21.4. OPTIONS và HEAD để khám phá/đọc metadata

```bash
curl -i -X OPTIONS 'https://api.example.com/orders/42'
curl -I 'https://api.example.com/orders/42'
```

OPTIONS có thể trả `Allow`, nhưng **không cấp quyền thao tác**. `curl -I` gửi HEAD, không phải GET có body. `curl -i` hiển thị headers cùng body nếu có, nhưng **không đổi method**.

### 21.5. Quan sát redirect, timeout và preflight

```bash
curl -v -i --max-time 10 \
  'https://api.example.com/orders/42'

# Mô phỏng CORS preflight trong lab
curl -i -X OPTIONS \
  'https://api.example.com/orders/42/cancellations' \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

cURL **không áp dụng CORS như browser**, nên response của lệnh mô phỏng preflight chỉ giúp quan sát headers; muốn kiểm tra browser, xem Network panel và các request thực. `--max-time` hết hạn không chứng minh server đã/không đã xử lý POST.

Trên Windows PowerShell 5.1, dùng `curl.exe` nếu cần gọi cURL thật thay cho alias `curl`. Dấu `\` nối dòng trong ví dụ là cú pháp shell Unix; trên PowerShell có thể viết lệnh một dòng.

## 22. Java HttpClient (Java 11+): GET đọc, POST xử lý theo hợp đồng

Java `java.net.http.HttpClient` giúp nhìn rõ method trên wire: `.GET()` đọc representation, `.POST(...)` nộp request content cho target xử lý. Ví dụ dưới đây dùng URI giả định và minh họa cách **không retry mù một POST**.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class GetVsPostExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI readUri = URI.create("https://api.example.com/orders/42");

        HttpRequest read = HttpRequest.newBuilder()
                .uri(readUri)
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> order = client.send(
                read,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("GET status: " + order.statusCode());
        System.out.println("GET body: " + order.body());

        // Chỉ gửi POST sau khi người dùng chủ động yêu cầu hủy.
        String json = "{\"reason\":\"requested-by-owner\"}";
        HttpRequest cancel = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/orders/42/cancellations"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        try {
            HttpResponse<String> response = client.send(
                    cancel,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            if (status == 202) {
                System.out.println("Đã nhận lệnh, cần theo dõi job.");
                response.headers().firstValue("Location")
                        .ifPresent(uri -> System.out.println("Job: " + uri));
            } else if (status == 200 || status == 204) {
                System.out.println("Đã xử lý theo hợp đồng API.");
            } else if (status == 201) {
                System.out.println("Server thông báo đã tạo một resource.");
            } else if (status == 409) {
                System.out.println("Xung đột trạng thái, cần đối soát.");
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (IOException ex) {
            System.out.println(
                    "Không rõ POST đã commit chưa; đối soát trước khi retry.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            System.out.println("Tác vụ bị ngắt; xác minh trạng thái trước.");
        }
    }
}
```

Các ý chính:

- **GET** trả trạng thái đơn; server không được hủy đơn chỉ vì client đọc.
- **POST** gửi ý định xử lý hủy; kết quả không buộc phải `201 Created`.
- **`Redirect.NEVER`** tránh tự chuyển đến URI khác khi phân tích status.
- **`202`** có nghĩa tiếp nhận, chưa khẳng định job hoàn tất.
- **`204`** không có content; tránh parse body JSON khi response không có.
- **`IOException`** sau POST có thể xuất hiện cả khi server đã commit, nên không tự retry vô điều kiện.
- Đây là ví dụ giao thức, không trình bày đầy đủ credentials, authorization, CSRF, validation hay xử lý duplicate ở production.

### 22.1. Một Java method tên create không biến GET thành POST

Trong client Java, `createOrder()` là tên hàm nội bộ; nếu bên trong xây `HttpRequest.GET()` thì request trên đường truyền vẫn là GET. Tương tự, một server controller có tên `getOrder()` nhưng được gắn `@PostMapping` sẽ nhận POST. **Đánh giá method thật được gửi/nhận, không suy từ tên hàm hoặc class.**

## 23. Bảng triệu chứng và cách xử lý

| Triệu chứng | Hiểu nhầm/nguồn lỗi | Cách xử lý |
|---|---|---|
| Bot preview link làm hủy đơn | GET có side effect nghiệp vụ | GET chỉ hiển thị xác nhận; POST/PATCH thao tác thật |
| GET `?delete=true` xóa tài nguyên | Query được dùng để vượt safety | Chặn hành động unsafe dưới GET tại server |
| GET lặp lúc có lúc không chạy handler | Cache hoặc prefetch/connection thay đường đi | Không đặt nghiệp vụ ghi sau GET |
| HEAD kiểm tra tài nguyên nhưng đánh dấu đã đọc | HEAD bị dùng như lệnh ghi | Giữ HEAD chỉ đọc metadata |
| POST tính toán trả `200` bị client coi là lỗi | Nghĩ POST luôn trả `201` | Đọc contract và status theo tác vụ |
| POST tạo job trả `202`, UI báo hoàn tất | Nhầm accepted với completed | Poll job/status hoặc nhận callback theo hợp đồng |
| POST body rỗng bị từ chối chỉ vì thiếu JSON | Framework áp dụng schema sai | Kiểm tra resource thực cần content hay không |
| POST retry sau timeout tạo hai đơn | POST không idempotent mặc định | Idempotency key/đối soát/unique constraints |
| `204` bị parse JSON và gây exception | `204 No Content` không có body | Phân nhánh theo status trước khi parse |
| POST trả `409` rồi client cứ retry y hệt | Conflict nghiệp vụ chưa được giải quyết | Đọc error details và trạng thái mới |
| GET có cookie gây thay đổi thanh toán | Thiết kế unsafe GET, nguy cơ CSRF | Chuyển thao tác sang unsafe method và bảo vệ quyền/CSRF |
| CORS preflight `204`, POST thật `401` | Nhầm preflight thành authorization | Xác thực và phân quyền actual request |
| Dùng `PUT /counter/increment` cộng 1 | PUT bị dùng như lệnh tích lũy | POST lệnh hoặc PUT đặt trạng thái |
| Dùng PATCH body sai media type | Nhầm JSON Patch và Merge Patch | Chọn `Content-Type`/schema đúng |
| DELETE `204` nhưng backup còn dữ liệu | Hiểu DELETE là xóa vật lý mọi nơi | Xem retention/soft delete contract |
| POST `201` có Location rồi cache như GET tuỳ ý | Nhầm Location với Content-Location | Áp đúng quy tắc caching |
| `502/504` sau POST bị hiểu là chưa commit | Không phân biệt gateway với origin | Đối soát operation trước retry |
| Thao tác ghi ở origin nhưng GET vẫn trả cũ | Cache chưa invalidated | Kiểm tra TTL/CDN/purge và đường ghi |
| Redirect `307` rồi POST đến URI ngoài dự định | Auto-follow giữ method/body | Kiểm tra Location, origin và credentials |
| Test chỉ assert GET trả 200 | Không kiểm tra side effects | Assert trạng thái nghiệp vụ không đổi |

### 23.1. Quy trình chẩn đoán theo lớp

1. **Method thực trên wire:** GET hay POST? Có framework override hoặc proxy rewrite không?
2. **URI và query:** endpoint có `?do=delete`, `/cancel` hay resource hành động không?
3. **Ý định nghiệp vụ:** client muốn đọc, nộp lệnh, tạo resource hay đặt trạng thái?
4. **Tác động server:** có SQL update, event, email, job, payment hoặc resource state change không?
5. **Status:** `200`, `201`, `202`, `204`, `303`, `409`, `412`, `415`, `422` có phù hợp kết quả không?
6. **Headers và body:** `Content-Type`, `Accept`, `Location`, `Content-Location`, `ETag` có được hiểu đúng không?
7. **Cache/redirect:** request có được origin nhận hay được cache phục vụ? Redirect có đổi URI/method?
8. **Quyền và security:** caller đã xác thực, được phép thao tác, có chống CSRF và CORS đúng chưa?
9. **Lỗi kết nối:** đã nhận response HTTP hay chỉ timeout/DNS/TLS? POST có thể đã commit chưa?
10. **Retry/đối soát:** cơ chế chống trùng có được server triển khai và có trạng thái operation tra cứu không?
11. **Kiểm thử hồi quy:** endpoint GET cũ không còn gây ghi, UI dùng method mới, proxy/CDN cập nhật đúng.
12. **Contract documentation:** những điều HTTP không tự định nghĩa đã được mô tả rõ chưa?

## 24. Bài tập tự kiểm tra

**Câu 1.** `GET /orders/42/cancel` trả `200 OK` và đã hủy đơn. Có thể kết luận GET này tuân thủ chuẩn vì response thành công không?

*Đáp án:* Không. GET được chuẩn định nghĩa safe; hủy đơn là thay đổi trạng thái nghiệp vụ. Status `200` không sửa được lỗi thiết kế.

**Câu 2.** `GET /orders/42` ghi access log và metrics. Có bắt buộc chuyển sang POST không?

*Đáp án:* Không. Ghi log/metrics vận hành không tự vi phạm safe. Nếu GET chỉ yêu cầu đọc resource, giữ GET là phù hợp.

**Câu 3.** Vì đường dẫn có query `?delete=true`, server có được thực hiện delete bằng GET không?

*Đáp án:* Không. Query không đổi ngữ nghĩa GET. Server phải vô hiệu hóa hoặc từ chối thao tác unsafe khi truy cập bằng method safe.

**Câu 4.** Tại sao link scanner trong email có thể khiến một GET hủy tài khoản trở thành lỗi nghiêm trọng?

*Đáp án:* Link scanner/preview có thể gửi GET để kiểm tra link khi người dùng chưa có ý định xóa. GET phải safe để tránh những tác động ngoài ý muốn.

**Câu 5.** `POST /search` chỉ đọc và trả kết quả. Có nhất thiết phải tạo resource mới và trả `201` không?

*Đáp án:* Không. POST yêu cầu resource đích xử lý content theo hợp đồng. Có thể trả `200 OK` và kết quả tìm kiếm mà không tạo resource mới.

**Câu 6.** `POST /reports/exports` trả `202 Accepted`. Có thể báo tệp export đã sẵn sàng không?

*Đáp án:* Không. `202` chỉ nói yêu cầu được nhận để xử lý; cần theo dõi job theo hợp đồng.

**Câu 7.** `POST /orders` tạo đơn và trả `201` + `Location: /orders/123`. Có nghĩa mọi POST khác cũng phải trả Location?

*Đáp án:* Không. `201` dùng khi resource được tạo; các POST xử lý tác vụ khác có thể trả status khác và không có Location.

**Câu 8.** Sau `303 See Other` từ POST, browser GET `/orders/123`. GET có được tạo thêm một đơn khác không?

*Đáp án:* Không. GET chỉ nên đọc resource kết quả. Đây là nguyên tắc của POST/Redirect/GET.

**Câu 9.** `POST /orders` bị timeout sau khi origin commit. Client gửi lại y hệt có chắc an toàn không?

*Đáp án:* Không. POST không idempotent mặc định; request thứ hai có thể tạo đơn trùng. Cần idempotency key được server hỗ trợ hoặc đối soát.

**Câu 10.** Thêm header `Idempotency-Key` vào POST của một server không biết xử lý key có chống trùng được không?

*Đáp án:* Không. Key chỉ hữu ích khi server có cơ chế lưu/đối chiếu key theo hợp đồng.

**Câu 11.** `POST /calculations/sum` trả `200` và `{"result":19}`. Điều này có sai vì POST không tạo resource không?

*Đáp án:* Không. Xử lý tính toán và trả kết quả có thể phù hợp ngữ nghĩa POST.

**Câu 12.** `HEAD /messages/42` không trả body nhưng tự đánh dấu tin nhắn đã đọc. Có an toàn không?

*Đáp án:* Không phù hợp nếu đây là thay đổi trạng thái nghiệp vụ mà client chủ ý kích hoạt. HEAD là safe và chỉ yêu cầu metadata tương ứng GET.

**Câu 13.** Một request `POST /jobs/42/retry` không có body. Có vi phạm POST không?

*Đáp án:* Không tự động. POST có thể không cần request content nếu resource contract quy định lệnh và không cần payload.

**Câu 14.** POST tính toán chỉ đọc có làm method POST được chuẩn định nghĩa safe không?

*Đáp án:* Không. Một endpoint có thể chỉ đọc nhưng POST không thuộc nhóm safe mặc định của HTTP.

**Câu 15.** POST với `Content-Type: application/json` có đồng nghĩa server phải INSERT một row không?

*Đáp án:* Không. Content-Type mô tả kiểu body, còn resource đích quyết định cách xử lý.

**Câu 16.** Một API dùng DELETE để hủy đơn nhưng vẫn cần giữ resource đơn hàng cho lịch sử. Có bắt buộc dùng DELETE không?

*Đáp án:* Không. Nếu đơn vẫn là resource hiện tại và chỉ chuyển trạng thái, POST yêu cầu hủy hoặc PATCH phù hợp có thể rõ nghĩa hơn. DELETE không đồng nghĩa “hủy” theo mọi domain.

**Câu 17.** PUT lặp lại cùng request có thể tạo resource lần đầu và cập nhật lần sau không?

*Đáp án:* Có. PUT có thể tạo hoặc thay thế tại URI đích; idempotency nói về tác động được yêu cầu, không đòi status luôn giống nhau.

**Câu 18.** Một GET phản hồi từ CDN mà không tới origin. Nếu ứng dụng đặt tác dụng nghiệp vụ ở handler GET, điều gì xảy ra?

*Đáp án:* Handler có thể không chạy trong lượt GET cache hit. Đây là thêm một lý do không dùng GET như lệnh ghi.

**Câu 19.** Browser gọi POST cross-origin bị lỗi CORS sau khi server đã commit. Có nên retry POST ngay không?

*Đáp án:* Không. CORS có thể ngăn script đọc response dù request đã được gửi. Cần đối soát kết quả nghiệp vụ trước khi retry.

**Câu 20.** Một server nhận POST với body JSON nhưng trả `204 No Content`. Client có nên parse JSON body không?

*Đáp án:* Không. `204` không có response content; request body và response body là hai chiều độc lập.

## 25. Ghi nhớ để áp dụng

**Lỗi 1: Thay đổi dữ liệu nghiệp vụ bằng GET.** GET/HEAD được HTTP định nghĩa là safe. Access log, metrics và cache warming không tự làm GET sai; nhưng hủy đơn, gửi thanh toán, xóa tài khoản hoặc gửi lệnh ghi qua GET là sai ngữ nghĩa. Trình duyệt, scanner, crawler, prefetch, retry và cache có thể làm các tác dụng ấy xảy ra ngoài ý muốn hoặc không xảy ra khi ứng dụng mong đợi. **Hãy để GET đọc; dùng method unsafe phù hợp cho hành động ghi và bảo vệ bằng authentication, authorization, CSRF/concurrency theo tình huống.**

**Lỗi 2: Đồng nhất POST với tạo mới.** POST yêu cầu tài nguyên đích xử lý content theo ngữ nghĩa ứng dụng. Một POST có thể tạo resource (`201`), trả kết quả xử lý (`200`), chấp nhận công việc bất đồng bộ (`202`), hoàn tất không body (`204`) hoặc chuyển client sang GET xem kết quả (`303`). **Không đặt điều kiện “POST phải có JSON và phải trả 201” cho mọi endpoint.**

Khi tích hợp, hãy đọc **URI + method + headers + body + status**, phân biệt `Location` với `Content-Location`, kiểm tra cache invalidation và redirect, và đối soát trước khi retry POST/PATCH có thể tạo tác dụng phụ. Phương thức HTTP quy định **ý định giao tiếp**; tài nguyên và API contract quyết định **nghiệp vụ cụ thể**; server phải thực thi cả hai nhất quán để client, proxy và browser không hiểu nhầm hành động.

### Tài liệu chuẩn để tra cứu thêm

- [RFC 9110 — HTTP Semantics, mục 9.2.1 Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): ngữ nghĩa safe, tác dụng phụ và trách nhiệm ngăn URI action khi dùng safe method.
- [RFC 9110 — mục 9.2.2 Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): hiệu ứng của request lặp lại và giới hạn tự retry.
- [RFC 9110 — mục 9.3.1 GET](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.1) và [mục 9.3.3 POST](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.3): mục đích của hai phương thức.
- [RFC 9110 — mục 9.3.4 PUT](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.4) và [mục 9.3.5 DELETE](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.5): thay thế trạng thái và gỡ quan hệ resource.
- [RFC 9110 — mục 15 Status Codes](https://www.rfc-editor.org/rfc/rfc9110.html#section-15): `200`, `201`, `202`, `204`, `303` và mã lỗi.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache của GET/HEAD và invalidation sau unsafe method.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902.html) và [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html): thay đổi từng phần theo patch document.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): cùng ngữ nghĩa method qua các phiên bản giao thức.
- [Fetch Standard — CORS](https://fetch.spec.whatwg.org/): preflight, CORS policy và các giới hạn của request trong trình duyệt.
