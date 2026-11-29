# Tính lũy đẳng của phương thức và tính lũy đẳng của nghiệp vụ

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Định nghĩa chính xác **idempotency (tính lũy đẳng)** trong ngữ nghĩa HTTP và phân biệt nó với **safe method**, retry, response giống nhau và cam kết *exactly once*.
2. Giải thích vì sao `GET`, `HEAD`, `PUT` và `DELETE` có thuộc tính theo chuẩn khác với `POST` và `PATCH`; đánh giá các trường hợp một API **triển khai sai ngữ nghĩa method**.
3. Phân biệt **lũy đẳng của HTTP method** với **lũy đẳng của thao tác nghiệp vụ** như tạo đơn hàng, ghi nhận thanh toán, phát hành vé hoặc gửi thông báo.
4. Phân tích khi nào lặp lại cùng request làm đổi dữ liệu, khi nào chỉ làm đổi HTTP status, và khi nào response thất lạc khiến kết quả nghiệp vụ **chưa chắc chắn**.
5. Mô tả cách thiết kế `Idempotency-Key`, server-side deduplication, ràng buộc payload, lưu kết quả, xử lý request đồng thời, TTL và tác dụng phụ ngoài database.
6. Sử dụng `If-Match`, `ETag` và điều kiện tạo mới để tránh ghi đè cạnh tranh mà không nhầm lẫn với tính lũy đẳng.
7. Tự xây dựng bảng kiểm thử và chính sách retry có thể giải thích được dựa trên ngữ nghĩa HTTP và hợp đồng API.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, việc phản hồi có thể bị mất khiến client phải cân nhắc thử lại. **Chọn đúng cơ chế lũy đẳng giúp lỗi truyền tải không biến thành lỗi nghiệp vụ.**

> **Điểm phân biệt quan trọng nhất:** HTTP có thể quy định một *method* là lũy đẳng, nhưng một API **vẫn phải triển khai đúng ngữ nghĩa đó**. Ngược lại, một thao tác dùng `POST` không được HTTP mặc định bảo đảm lũy đẳng nhưng **vẫn có thể được ứng dụng thiết kế lũy đẳng** nhờ định danh thao tác và cơ chế chống lặp phía server.

---

## 1. Bài toán mở đầu: response mất nhưng server đã tạo đơn hàng

Xét một client gọi API:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Giả sử server tạo đơn hàng `orderId=101` và commit thành công. Đúng lúc gửi response `201 Created` về client, kết nối đứt:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant D as Database
    C->>S: POST /orders: sku BOOK-42
    S->>D: INSERT order 101
    D-->>S: COMMIT OK
    S--xC: 201 Created bị mất trên mạng
    Note over C: Client chỉ thấy read timeout
    C->>S: Retry POST /orders cùng JSON
    S->>D: INSERT order 102
    D-->>S: COMMIT OK
    S-->>C: 201 Created: order 102
```

Client chỉ muốn **một** đơn hàng nhưng server có thể tạo **hai**. Cùng method, URI và JSON **không tự làm request POST lũy đẳng**.

Bài toán này có hai lớp cần phân biệt:

- **Lớp HTTP:** Phương thức `POST` không có bảo đảm lũy đẳng mặc định; client không thể dựa vào tên method để tự động retry an toàn.
- **Lớp nghiệp vụ:** Ứng dụng có thể quy định “một lệnh đặt hàng logic chỉ được tạo một đơn” và triển khai cơ chế nhận diện lệnh lặp để đáp ứng điều đó.

Chỉ hiểu một trong hai lớp là chưa đủ. Chúng ta sẽ phân tích cả hai, rồi nối với lỗi mạng và chính sách thử lại.

## 2. Định nghĩa chính xác: một thao tác lặp lại có tác dụng gì?

Trong ngữ nghĩa HTTP, một request method là **idempotent** khi tác dụng **dự định** lên server của nhiều request **giống hệt** tương đương với một request duy nhất.

Hình dung một thao tác đặt giá trị:

```text
Đặt trạng thái A = "active"

Lần 1: A = "active"
Lần 2: A = "active"
Lần 3: A = "active"

Tác dụng dự định cuối cùng: A vẫn = "active".
```

Đối chiếu thao tác tăng giá trị:

```text
Tăng counter thêm 1

Lần 1: counter = 1
Lần 2: counter = 2
Lần 3: counter = 3

Tác dụng dự định cuối cùng thay đổi sau mỗi lần.
```

Đây là khác biệt giữa **đặt trạng thái đích** và **thực hiện thay đổi tương đối**.

### Lũy đẳng không nói mọi thứ giống hệt

Có bốn khẳng định thường bị nhầm lẫn:

| Khẳng định | Có bắt buộc từ tính lũy đẳng không? | Vì sao? |
| --- | --- | --- |
| Trạng thái đích dự định tương đương sau nhiều request giống hệt | **Có**, theo ý nghĩa của idempotency | Đó là thuộc tính cốt lõi |
| Response status ở mọi lần giống nhau | **Không** | `PUT` có thể trả `201` rồi `200`; `DELETE` có thể trả `204` rồi `404` |
| Response body ở mọi lần giống hệt | **Không** | Có thể có thời gian, metadata hoặc representation thay đổi |
| Server không tạo log, metrics hay hiệu ứng phụ kỹ thuật nào thêm | **Không** | Các hiệu ứng phụ không nằm trong tác dụng **được client yêu cầu** có thể xảy ra |
| Hệ thống bảo đảm đúng một lần thực thi vật lý trên mọi service | **Không** | *Exactly once* là bài toán rộng hơn HTTP idempotency |

Hãy luôn nói rõ **tác dụng dự định nào** đang được xét. Nếu endpoint `PUT` được dùng để gửi thêm email mỗi lần gọi mà đó là một phần kết quả người dùng yêu cầu, thao tác có thể **không còn giữ ngữ nghĩa lũy đẳng trong thiết kế thực tế**, dù URL vẫn dùng method `PUT`.

### Lũy đẳng trong toán học chỉ là phép so sánh hỗ trợ

Phép gán có thể được mô hình hóa:

```text
set(x, value) rồi set(x, value) -> cùng trạng thái đích
```

Phép cộng tương đối:

```text
increment(x, 1) rồi increment(x, 1) -> x tăng hai lần
```

Tuy nhiên, HTTP là giao thức tác động lên **tài nguyên và hành vi ứng dụng**, không chỉ là phép toán trên một số. Phải xét ràng buộc nghiệp vụ, email, hệ thống thanh toán, audit, thứ tự sự kiện và xử lý đồng thời.

## 3. Safe method khác idempotent method

**Safe** nghĩa là ngữ nghĩa method chỉ yêu cầu truy xuất thông tin, không yêu cầu thay đổi trạng thái như tác dụng chính. **Idempotent** nghĩa là lặp request giống hệt có tác dụng dự định tương đương.

| HTTP method | Safe theo HTTP | Idempotent theo HTTP | Chú ý khi triển khai |
| --- | --- | --- | --- |
| `GET` | Có | Có | Không được gán cho GET chức năng tạo thanh toán hoặc xóa dữ liệu theo ý định client |
| `HEAD` | Có | Có | Tương tự GET nhưng không gửi response content |
| `OPTIONS` | Có | Có | Dùng truy vấn lựa chọn giao tiếp; không phải API ghi dữ liệu |
| `TRACE` | Có về ngữ nghĩa | Có | Thường được vô hiệu hóa vì nguy cơ bảo mật; không có nghĩa nên bật |
| `PUT` | Không | Có | Đặt/thay thế trạng thái của target resource theo ngữ nghĩa method |
| `DELETE` | Không | Có | Loại bỏ liên kết/trạng thái của target resource; status khi lặp có thể khác |
| `POST` | Không | **Không mặc định** | Hành vi phụ thuộc logic được tài nguyên xử lý |
| `PATCH` | Không | **Không mặc định** | Có patch lũy đẳng, có patch không lũy đẳng |

### Quan hệ hai thuộc tính

Trong các method HTTP chuẩn nói trên, các method safe đều có tính lũy đẳng. Nhưng điều ngược lại không đúng: `PUT` và `DELETE` **không safe** vì chúng yêu cầu thay đổi trạng thái, song vẫn **idempotent** theo ngữ nghĩa.

Ví dụ:

```http
GET /accounts/42 HTTP/1.1
Host: api.example.test
```

`GET` được hiểu là lấy biểu diễn tài khoản. Nếu ứng dụng dùng URL như:

```http
GET /accounts/42/debit?amount=100 HTTP/1.1
Host: api.example.test
```

để **trừ tiền thật**, nó đang thiết kế sai ngữ nghĩa safe của `GET`. Browser, proxy, bot hoặc cache có thể tự động truy cập, prefetch, kiểm tra link hoặc thử lại; những hành vi hợp lệ với GET trở nên nguy hiểm nếu GET có tác dụng ghi.

**Không dùng GET chỉ vì dễ gọi trên trình duyệt nếu nó thực hiện thao tác thay đổi nghiệp vụ.**

## 4. `PUT`: lũy đẳng vì biểu thị trạng thái mong muốn

Ví dụ client muốn đặt tên hiển thị của profile:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Lan","locale":"vi"}
```

Nếu endpoint được triển khai đúng ngữ nghĩa `PUT`, lặp lại chính yêu cầu này sẽ đặt profile về cùng representation hoặc trạng thái tương đương.

| Attempt | Kết quả giả định | Trạng thái đích |
| --- | --- | --- |
| 1 | `200 OK` | `displayName="Lan"`, `locale="vi"` |
| 2 | `204 No Content` | Vẫn `displayName="Lan"`, `locale="vi"` |
| 3 | `204 No Content` | Vẫn `displayName="Lan"`, `locale="vi"` |

**Status không cần giống nhau**. Nhưng điều kiện để retry có ý nghĩa là lần thử mới vẫn thể hiện **cùng trạng thái đích**, không tự thay đổi dữ liệu hoặc bộ tham số giữa các attempt.

### Khi nào `PUT` có thể tạo tài nguyên?

`PUT /profiles/42` có thể tạo tài nguyên nếu URI đích chưa có và server cho phép tạo ở URI đó. Lần đầu có thể trả:

```http
HTTP/1.1 201 Created
Location: /profiles/42
```

Lần hai có thể trả `200` hoặc `204` vì tài nguyên đã tồn tại. Tính lũy đẳng vẫn có thể giữ vì trạng thái đích cuối cùng là một profile theo URI đó.

### Một giới hạn khi đặt trạng thái đích

Giả sử phía server có hệ thống phát sự kiện sau khi cập nhật profile. Nếu mỗi request `PUT` giống nhau đều phát **email “cập nhật hoàn tất”** và gửi cho người dùng, cần xem đó có phải tác dụng nghiệp vụ được yêu cầu hay không. Nếu có, lặp request có thể gây trải nghiệm sai.

Hướng xử lý:

- Chỉ phát sự kiện khi có **thay đổi trạng thái thực sự** nếu phù hợp với hợp đồng.
- Gắn sự kiện với phiên bản/trạng thái đã commit, dùng cơ chế chống lặp.
- Không lấy tên method để mặc định tất cả downstream side effects đều chỉ xảy ra một lần.

## 5. `DELETE`: lũy đẳng không phải “lần nào cũng thành công như nhau”

Request:

```http
DELETE /documents/42 HTTP/1.1
Host: api.example.test
```

Kịch bản phổ biến:

```text
Attempt 1: DELETE /documents/42 -> 204 No Content
Attempt 2: DELETE /documents/42 -> 404 Not Found
```

Hai status khác nhau nhưng **điều kiện cuối cùng** “document không còn được cung cấp ở URI đó” vẫn tương đương. HTTP idempotency nói về tác dụng dự định, không bắt server mô phỏng response `204` ở mọi lần.

### Lưu ý về nghiệp vụ xóa

Một hệ thống có thể thực hiện:

- **Soft delete:** đánh dấu `deleted=true`.
- **Hard delete:** xóa dữ liệu.
- **Delete queue:** đánh dấu yêu cầu xóa, xử lý bất đồng bộ.
- **Delete cascade:** xóa dữ liệu liên quan theo quy tắc nghiệp vụ.

Các cách này vẫn cần bảo đảm rằng nhiều yêu cầu xóa giống nhau **không tạo thêm tác dụng dự định không mong muốn**. Ví dụ nếu mỗi `DELETE` lặp lại đều gửi một yêu cầu hoàn tiền mới thì thiết kế nghiệp vụ phải có cơ chế chống lặp tác dụng hoàn tiền.

### `404` sau retry không chứng minh lần đầu thất bại

Nếu attempt đầu xóa thành công nhưng response bị mất, retry có thể nhận `404`. Client nên kiểm tra hợp đồng và trạng thái tài nguyên để quyết định mục tiêu đã đạt chưa, thay vì cho rằng `404` tự động nghĩa mọi lần xóa thất bại.

## 6. `POST`: hành vi tùy theo logic ứng dụng

HTTP mô tả `POST` như việc gửi dữ liệu để tài nguyên đích **xử lý** theo ngữ nghĩa riêng của nó. Vì vậy, **POST không được HTTP mặc định bảo đảm lũy đẳng**.

### POST tạo đối tượng mới

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Hai request giống hệt có thể tạo `orderId=101` rồi `orderId=102`. Không nên tự retry sau read timeout.

### POST tính toán thuần đọc theo hợp đồng

Một ứng dụng có thể dùng:

```http
POST /reports/calculate HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"formula":"subtotal + tax","subtotal":100,"tax":10}
```

và quy định endpoint **chỉ tính toán**, không thay đổi dữ liệu bền vững. Thao tác nghiệp vụ có thể lũy đẳng hoặc không có tác dụng ghi, **dù method vẫn là POST**. Nhưng client chỉ nên retry khi hợp đồng xác nhận cách xử lý đó.

### POST tạo một công việc logic với idempotency key

Một API có thể cung cấp cơ chế deduplication theo key cho `POST /exports` để cùng một yêu cầu xuất báo cáo không tạo nhiều job. Đây là **lũy đẳng ở tầng nghiệp vụ**, khác với việc `POST` trở thành method idempotent theo chuẩn HTTP.

### POST chưa được bảo vệ không thể suy an toàn từ body giống nhau

```text
Hai lần:
POST /payments
{"account":"A","amount":1000}

=> có thể là hai lần chuyển tiền riêng biệt
```

Điểm quan trọng: **cùng byte body không xác định cùng ý định nghiệp vụ**. Người dùng có thể thực sự muốn thực hiện **hai khoản thanh toán giống hệt**. Chỉ ứng dụng và client mới biết lần thứ hai là **retry cùng thao tác** hay **một thao tác mới**. Vì vậy, khóa nhận diện thao tác thường cần được tạo **theo từng ý định**, không đơn giản hash body rồi dedup mọi request giống nhau.

## 7. `PATCH`: nội dung patch có thể lũy đẳng hoặc không

`PATCH` áp dụng một tập chỉ dẫn thay đổi một phần lên tài nguyên. **HTTP không mặc định bảo đảm PATCH lũy đẳng**, nhưng có thể thiết kế patch document theo cách lũy đẳng.

### PATCH đặt giá trị tuyệt đối

Ví dụ API tự định nghĩa thao tác:

```http
PATCH /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"set":{"locale":"vi"}}
```

Nếu hợp đồng quy định `set.locale="vi"` luôn đặt trường về một giá trị tuyệt đối, thực hiện lặp nhiều lần thường có cùng trạng thái dự định. Đây là **đặc điểm của hợp đồng thao tác**, không phải ý nghĩa mặc định của mọi request PATCH.

### PATCH tăng giá trị tương đối

```http
PATCH /counters/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"incrementBy":1}
```

Hai lần gửi làm counter tăng hai lần. Không lũy đẳng.

### JSON Patch và JSON Merge Patch

Một số định dạng patch có quy tắc riêng:

| Dạng | Ví dụ khái niệm | Tính lũy đẳng |
| --- | --- | --- |
| JSON Patch `replace` tại đường dẫn cố định | Thay `/name` bằng `"Lan"` | Có thể lũy đẳng nếu điều kiện/đường dẫn không gây tác dụng phụ khác |
| JSON Patch `add` vào cuối mảng | Thêm một phần tử mới | Thường không lũy đẳng vì có thể thêm nhiều phần tử |
| JSON Patch `remove` | Xóa một đường dẫn | Thử lại có thể thất bại vì đường dẫn không tồn tại; tác dụng cuối có thể đã đạt |
| JSON Merge Patch đặt trường | Cập nhật giá trị của trường | Thường có tính lũy đẳng về trạng thái dữ liệu khi áp dụng cùng patch |
| Patch nghiệp vụ “charge again” | Thực hiện thêm một thanh toán | Không lũy đẳng nếu không chống lặp |

**Đừng chọn retry PATCH chỉ từ media type hoặc tên method.** Phải xét tập chỉ dẫn, phiên bản tài nguyên, tác dụng phụ và ngữ nghĩa do endpoint công bố.

## 8. Lũy đẳng của method không đồng nghĩa lũy đẳng của nghiệp vụ

Đây là phân biệt trọng tâm của bài.

### Tầng 1: HTTP method semantics

HTTP quy định `PUT` và `DELETE` là idempotent, `POST` và `PATCH` không có bảo đảm mặc định. Ý nghĩa này giúp user agent, proxy và client hiểu **mức độ an toàn lý thuyết khi lặp request cùng ngữ nghĩa**.

### Tầng 2: Endpoint/application semantics

Một API cụ thể quyết định:

- `POST /orders` có tạo mỗi lần một đơn hay xử lý một thao tác được định danh?
- `PATCH /counter` đặt giá trị tuyệt đối hay cộng dồn?
- `DELETE /booking` chỉ xóa record hay còn kích hoạt quy trình hoàn tiền?
- `PUT /profile` có thật sự thay trạng thái đích hay tạo một sự kiện tích lũy?

Tầng này xác định thao tác **thực sự có lũy đẳng về nghiệp vụ hay không**.

### Tầng 3: Distributed side effects

Một endpoint có thể ghi một bản ghi duy nhất trong database nhưng còn gọi:

- Dịch vụ thanh toán bên ngoài.
- Hệ thống phát email/SMS.
- Queue/job worker.
- Hệ thống phát hành vé.
- Dịch vụ cập nhật tồn kho.

Một thao tác “lũy đẳng trong một bảng database” chưa bảo đảm **không nhân đôi hiệu ứng ở hệ thống phụ**.

| Câu hỏi | Ví dụ | Phải giải quyết ở tầng nào? |
| --- | --- | --- |
| Method có được HTTP định nghĩa lũy đẳng không? | `PUT` / `DELETE` | Ngữ nghĩa HTTP |
| Endpoint có cho lặp cùng ý định mà không nhân kết quả không? | `POST` có key | Hợp đồng ứng dụng |
| Hai request đồng thời có tạo hai record không? | Race condition khi dedup | Database/transaction |
| Worker có gửi hai email sau retry queue không? | At-least-once delivery | Hệ thống bất đồng bộ |
| Gateway timeout có nói payment đã commit không? | `504` sau POST | Quan sát/đối soát nhiều tầng |

**Không được đánh đồng:** “HTTP method idempotent” với “mọi thao tác nghiệp vụ trong hệ thống hoàn toàn không lặp side effect”.

## 9. Lũy đẳng, retryable, at-most-once và exactly-once là bốn ý khác nhau

| Khái niệm | Trả lời câu hỏi | Không tự bảo đảm |
| --- | --- | --- |
| **Idempotent** | Lặp thao tác giống nhau có thay đổi tác dụng dự định không? | Không tự loại trừ việc code chạy nhiều lần |
| **Retryable** | Có thể gửi lại trong tình huống lỗi này một cách an toàn/hữu ích không? | Không chỉ dựa vào method; cần lỗi, deadline, replayability |
| **At-most-once effect** | Trong một phạm vi/khung thời gian, tác dụng logic được áp dụng không quá một lần? | Không bảo đảm thao tác sẽ thành công dù được yêu cầu |
| **Exactly-once** | Có đúng một lần thực hiện/tác dụng theo mô hình hệ thống đã định không? | Không tự suy ra từ HTTP, key hay một database transaction riêng lẻ |

### Ví dụ với idempotency key

Một API có thể hứa: **trong vòng 24 giờ**, các request cùng tài khoản, cùng endpoint, cùng key và payload hợp lệ sẽ dẫn đến **không quá một đơn hàng được tạo**. Đây là cam kết **giới hạn theo phạm vi và thời gian**.

Nó **không** mặc nhiên cam kết:

- Request chắc chắn thành công.
- Email/SMS được gửi chính xác một lần trong mọi sự cố.
- Key không bao giờ hết hạn.
- Retry sau một tuần vẫn nhận diện được thao tác cũ.
- Mọi service trong hệ thống giao dịch phân tán cùng commit atomically.

Cần mô tả đúng **phạm vi bảo đảm**. Nếu dùng thuật ngữ *exactly once*, phải định nghĩa chính xác đối tượng nào được tính và ranh giới transaction nào được bảo vệ.

## 10. Idempotency-Key: định danh một thao tác logic

Một cơ chế phổ biến cho `POST` là client tạo **mã duy nhất cho từng ý định** và gửi cùng mã trên các attempt của ý định đó.

Ví dụ:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{"sku":"BOOK-42","quantity":1}
```

Nếu response bị mất, client gửi lại **cùng key và cùng payload**:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

{"sku":"BOOK-42","quantity":1}
```

**Điều kiện bắt buộc:** API **thực sự công bố và triển khai** cơ chế này cho endpoint. Chỉ tự thêm `Idempotency-Key` vào request không làm server tự deduplicate.

### Một key cho một ý định

| Tình huống | Có dùng lại key không? | Lý do |
| --- | --- | --- |
| Retry sau timeout của cùng đơn hàng | **Có** | Cùng thao tác logic |
| Client gọi lại do mất response của cùng thanh toán | **Có** | Cần chống tạo thanh toán mới |
| Người dùng muốn đặt **một đơn mới** giống hệt đơn trước | **Không** | Là ý định mới, phải có key mới |
| User sửa số lượng từ 1 thành 2 | **Không dùng key cũ như thể là retry** | Payload/ý định đã thay đổi |
| Hai tab gửi hai đơn khác nhau | **Không dùng chung key** | Phải phân biệt các thao tác độc lập |

Đừng dùng **hash của body một mình** làm idempotency key cho mọi request: hai ý định hợp lệ có body giống nhau vẫn phải được thực hiện hai lần khi người dùng muốn vậy.

### Phạm vi và thời hạn của key

API cần công bố:

- Key có được phân biệt theo **tenant/user/account**, method và URI hay không?
- Key được chấp nhận trong bao lâu? Ví dụ TTL 24 giờ chỉ là **một chính sách có thể chọn**.
- Server xử lý thế nào khi key hết hạn và client retry muộn?
- Cùng key nhưng payload khác bị từ chối bằng status/schema lỗi nào?
- Một request đang xử lý sẽ trả gì khi request cùng key đến song song?
- Response từ attempt thành công được lưu và trả lại ra sao khi retry?

Không có một cách trả status duy nhất bắt buộc cho mọi API: tùy hợp đồng, duplicate đã hoàn tất có thể nhận cùng status/body đã lưu hoặc một representation của tài nguyên hiện có; duplicate đang xử lý có thể nhận lỗi xung đột hay trạng thái chờ. **Client phải biết quy tắc cụ thể**, không tự suy ra từ header.

## 11. Server-side deduplication cần xử lý đồng thời và transaction

Một triển khai sai nhưng rất phổ biến:

```text
if key chưa tồn tại:
    tạo đơn
    lưu key
else:
    trả kết quả cũ
```

Nếu hai request cùng key đến **đồng thời**, cả hai có thể kiểm tra “chưa tồn tại” rồi cùng tạo đơn. Việc kiểm tra tồn tại rồi mới insert không nguyên tử có thể làm cơ chế chống lặp **thất bại đúng lúc retry chồng nhau**.

### Thiết kế trạng thái thao tác

Ví dụ bảng ý niệm:

| Cột | Ý nghĩa |
| --- | --- |
| `scope` | Tenant/account/endpoint hoặc phạm vi được hợp đồng định nghĩa |
| `idempotency_key` | Định danh thao tác do client cung cấp |
| `payload_fingerprint` | Dấu vân tay nội dung/ý định để phát hiện key được tái sử dụng sai |
| `status` | `IN_PROGRESS`, `COMPLETED`, `FAILED` theo policy |
| `business_resource_id` | Mã đơn/thanh toán được tạo |
| `response_status`, `response_body` | Thông tin kết quả có thể trả lại theo hợp đồng |
| `created_at`, `expires_at` | Quản lý vòng đời key |

Hợp đồng có thể dùng khóa duy nhất như `(scope, idempotency_key)` ở database, kết hợp transaction để **claim quyền xử lý**.

### Luồng xử lý lý tưởng

```mermaid
flowchart TD
    A[Nhận POST với idempotency key] --> B[Chuẩn hóa scope và fingerprint]
    B --> C{Claim key một cách nguyên tử}
    C -- Key mới --> D[Ghi nhận IN_PROGRESS]
    D --> E[Thực hiện tác dụng nghiệp vụ]
    E --> F[Commit kết quả và trạng thái]
    F --> G[Trả response]
    C -- Key đã có --> H{Fingerprint khớp?}
    H -- Không --> I[Từ chối dùng lại key cho payload khác]
    H -- Có --> J{Trạng thái}
    J -- COMPLETED --> K[Trả kết quả đã ghi nhận theo hợp đồng]
    J -- IN_PROGRESS --> L[Trả chờ/xung đột hoặc phối hợp đợi]
    J -- FAILED --> M[Áp dụng quy tắc retry/failure của API]
```

Đây là **mô hình thiết kế**. Cách triển khai thật phải giải quyết transaction isolation, crash recovery, deadlock, timeout, TTL và dữ liệu đang xử lý bị bỏ dở.

### Vì sao cần atomically claim key?

Hai client/connections có thể nhận cùng một key:

```text
Request A: kiểm tra key K -> chưa có
Request B: kiểm tra key K -> chưa có
Request A: tạo order 101
Request B: tạo order 102
```

Một **unique constraint** kết hợp transaction/locking hoặc một primitive claim nguyên tử ngăn hai request giành quyền xử lý cùng key. Cần bảo đảm việc **ghi dấu xử lý và tạo tác dụng nghiệp vụ** được phối hợp nhất quán; chỉ lưu key vào cache trong memory của một instance là chưa đủ khi có nhiều instance.

### Key đã tồn tại nhưng thao tác chưa hoàn thành

Nếu request thứ hai đến khi request đầu đang xử lý, trả ngay cùng một `201` giả như đã hoàn tất là sai. Một API có thể:

- Trả trạng thái đang xử lý để client polling.
- Trả lỗi xung đột có mã ứng dụng riêng.
- Đợi kết quả đầu trong thời hạn ngắn rồi trả tương ứng.

Chọn cách nào phải nằm trong hợp đồng và tôn trọng deadline; không khóa tài nguyên vô hạn.

## 12. Idempotency ở hệ thống phân tán: một bản ghi chưa đủ

Giả sử dịch vụ order gồm:

```text
1. Ghi order vào database.
2. Trừ tồn kho.
3. Gửi yêu cầu thanh toán.
4. Gửi email xác nhận.
```

Nếu server deduplicate `POST /orders` và chỉ tạo một order, nhưng hệ thống có queue **phát lại message** hoặc worker retry do timeout, có thể xảy ra:

- Email xác nhận được gửi hai lần.
- Thanh toán bên thứ ba nhận hai yêu cầu riêng.
- Tồn kho bị trừ hai lần nếu không bảo vệ.
- Webhook được phát hai lần.

**Idempotency tại một HTTP endpoint không tự mở rộng thành idempotency của toàn bộ workflow.**

### Những kỹ thuật bổ sung thường gặp

| Kỹ thuật | Vấn đề giải quyết | Giới hạn |
| --- | --- | --- |
| **Unique constraint** | Chặn hai bản ghi cùng định danh nghiệp vụ | Phải chọn đúng khóa và phạm vi |
| **Idempotency record** | Nhận biết retry cùng ý định | Cần TTL, trạng thái, xử lý đồng thời |
| **Transactional outbox** | Ghi trạng thái nghiệp vụ và sự kiện cần phát trong một transaction database | Consumer vẫn cần chịu được message bị gửi lặp |
| **Inbox/consumer deduplication** | Chặn xử lý lại cùng event/message ID | Cần persistence và scope hợp lệ |
| **Downstream idempotency key** | Cho nhà cung cấp thanh toán nhận diện cùng thao tác | Phụ thuộc hợp đồng bên thứ ba |
| **Reconciliation** | Xác nhận kết quả khi không có response đáng tin cậy | Có thể cần thời gian và nguồn trạng thái chuẩn |
| **State machine** | Kiểm soát chuyển trạng thái hợp lệ | Chỉ tốt khi transition và concurrency được thiết kế rõ |

Các hàng đợi thường có mô hình giao hàng *at least once*. Nếu consumer crash sau khi xử lý side effect nhưng trước khi ack, message có thể được phát lại. Vì vậy, consumer cũng phải coi message duplicate là một trường hợp bình thường cần xử lý.

### Ví dụ state machine thanh toán

```text
NEW -> PROCESSING -> SUCCEEDED
                  \-> FAILED
```

Với cùng transaction ID, request lặp lại khi state đã `SUCCEEDED` không nên kích hoạt thu tiền lần nữa. Khi state `PROCESSING`, nó không nên tạo một giao dịch song song. Với state `FAILED`, API cần quy định có được retry cùng key hay cần thao tác mới; đừng mặc định lỗi thất bại lúc nào cũng an toàn retry.

### Không biến bài toán thành một lời hứa *exactly once* không kiểm chứng

Trong hệ thống phân tán, mất response, crash, retry từ message broker và side effect bên ngoài có thể tạo vùng kết quả chưa chắc chắn. Một thiết kế tốt thường nhắm đến:

- **Một tác dụng nghiệp vụ có thể xác minh** cho một định danh thao tác.
- **Phát hiện và bỏ qua duplicate** ở từng ranh giới quan trọng.
- **Khả năng đối soát** khi các hệ thống bất đồng.
- **Cam kết rõ về phạm vi và thời hạn**.

Đó là mục tiêu thực tế hơn việc chỉ tuyên bố “HTTP API exactly once”.

## 13. Tính lũy đẳng và điều kiện cập nhật: `ETag`, `If-Match`

Idempotency và **optimistic concurrency control** giải quyết **hai vấn đề khác nhau**:

- **Idempotency:** Lặp cùng thao tác có làm tác dụng tăng thêm không?
- **Concurrency control:** Một thao tác có ghi đè thay đổi của người khác dựa trên trạng thái đã cũ không?

Ví dụ client đọc profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan"}
```

Client cập nhật có điều kiện:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"Linh"}
```

Nếu version đã đổi, server trả:

```http
HTTP/1.1 412 Precondition Failed
ETag: "profile-v8"
```

`If-Match` yêu cầu điều kiện validator phù hợp trước khi áp dụng thay đổi, giúp tránh ghi đè một cập nhật khác. Đây **không phải một idempotency key**.

### Kịch bản response thành công bị mất

Giả sử lần `PUT` đầu **thành công**, làm ETag đổi thành `"profile-v8"` nhưng client không nhận được response. Retry y nguyên với `If-Match: "profile-v7"` có thể nhận `412`.

Điều này **không phủ nhận tính lũy đẳng của PUT**. Nó cho biết điều kiện ban đầu không còn khớp. Client nên:

1. Lấy lại biểu diễn và ETag hiện tại.
2. Xem trạng thái mong muốn đã đạt được chưa.
3. Nếu chưa, giải quyết khả năng có cập nhật cạnh tranh.
4. Chỉ gửi một yêu cầu mới theo chính sách ứng dụng.

Không kết luận `412` nghĩa lần đầu chưa ghi dữ liệu.

### Tạo tài nguyên “chỉ nếu chưa có”

Một API có thể dùng:

```http
PUT /documents/client-id-123 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"Báo cáo"}
```

`If-None-Match: *` có thể đóng vai trò điều kiện “chỉ tạo khi URI chưa có current representation”. Nếu lần đầu tạo thành công mà response mất, retry có thể bị `412` vì tài nguyên giờ đã tồn tại. Client cần xác minh tài nguyên đúng ý định; **không đồng nhất 412 với thất bại của lần tạo đầu**.

**Phân biệt:** URI do client chọn + conditional create có thể hỗ trợ không tạo duplicate theo URI, còn idempotency key có thể nhận diện một thao tác `POST` mà server tự chọn URI. Hai mẫu có thể được dùng riêng hoặc kết hợp.

## 14. Khi retry: bằng chứng phương thức hay bằng chứng nghiệp vụ?

Một HTTP client chỉ tự động retry có trách nhiệm khi có đủ điều kiện.

### Trường hợp 1: request method vốn idempotent

Với `GET`, `PUT`, `DELETE`, HTTP định nghĩa ngữ nghĩa lũy đẳng. Nếu ứng dụng tuân theo ngữ nghĩa đó, client có thể xét retry khi lỗi tạm thời, body replayable và còn deadline. Tuy nhiên, việc có thể retry **không có nghĩa bắt buộc retry mọi `5xx`**.

### Trường hợp 2: method không mặc định idempotent nhưng API cung cấp bảo đảm

Ví dụ `POST /payments` có key do client gửi và server-side deduplication. Client có thể retry cùng key/payload khi mất response **nếu hợp đồng thật sự hỗ trợ** và key còn hiệu lực.

### Trường hợp 3: client biết chắc attempt trước chưa được áp dụng

Một request không idempotent có thể được gửi lại khi client có **bằng chứng đáng tin** rằng attempt trước chưa được áp dụng, chẳng hạn lỗi xảy ra trước khi HTTP request được gửi qua kết nối hoặc một tín hiệu protocol chỉ rõ stream không được xử lý. Tuy vậy, một exception chung như `read timeout` hay `connection reset` **không tự là bằng chứng đủ**.

### Trường hợp 4: kết quả không chắc chắn, không có chống lặp

Ví dụ:

```text
POST /orders -> response mất sau khi gửi request
Không có idempotency key
Không có endpoint tra cứu theo business reference
```

Client không được mặc định “failed”. Nên báo trạng thái **chưa xác định**, thực hiện đối soát hoặc yêu cầu người dùng xác minh thay vì thử lại một cách có thể tạo duplicate.

## 15. Read timeout, gateway timeout và sự không chắc chắn của kết quả

Một tình huống dễ gây nhầm:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"transactionRef":"TX-1001","amount":1000}
```

Gateway trả:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Gateway Timeout","status":504}
```

`504` nói gateway không nhận response từ upstream đúng hạn; **không khẳng định upstream chưa thực hiện thanh toán**. Tương tự, `502` có thể phản ánh phản hồi upstream không hợp lệ, trong khi tác dụng nghiệp vụ đã xảy ra.

### Ba trạng thái cần phân biệt

| Quan sát của client | Có thể kết luận gì? | Hành động gợi ý |
| --- | --- | --- |
| Nhận `201 Created` đúng schema | Server báo đã tạo tài nguyên | Lưu định danh, tiếp tục theo hợp đồng |
| Nhận một lỗi xác nhận request bị từ chối **trước xử lý** theo hợp đồng | Có bằng chứng không có tác dụng tạo mới | Có thể sửa request hoặc thử lại phù hợp |
| Read timeout hoặc `504` khi đã gửi POST | **Chưa chắc** server đã hay chưa commit | Tra cứu bằng reference/idempotency hoặc đối soát |

**Không đồng nhất response lỗi với rollback giao dịch.** Một API có thể đã commit bước chính rồi trả lỗi vì bước bổ sung thất bại. Client và server cần hợp đồng kết quả/tác dụng phụ, cơ chế truy vấn trạng thái và quan sát transaction thực tế.

## 16. Một chính sách retry an toàn dựa trên cả hai lớp

| Request / tình huống | HTTP method có idempotent mặc định? | Nghiệp vụ có thể chống lặp? | Quyết định gợi ý |
| --- | --- | --- | --- |
| `GET /lessons/42` trả `503` | Có | Chủ yếu đọc | Retry giới hạn, backoff |
| `PUT /profiles/42` trả `502` | Có | Phải tuân ngữ nghĩa đặt trạng thái | Có thể retry cùng request |
| `PUT` có `If-Match` cũ, trả `412` | Có | Điều kiện cạnh tranh không khớp | Không retry nguyên request; đối soát |
| `DELETE /documents/42` response mất | Có | Xóa một tài nguyên đích | Có thể retry; status sau có thể khác |
| `POST /orders` không có dedup, read timeout | Không | Không | **Không retry mù** |
| `POST /orders` với key/server hỗ trợ, read timeout | Không | Có trong phạm vi key | Retry cùng key/payload theo hợp đồng |
| `POST /payments` có key nhưng đã hết TTL | Không | Không còn bảo đảm key cũ | Đối soát trước |
| `PATCH /counter` tăng `+1`, response mất | Không | Không | Không retry mù |
| `PATCH` đặt `locale="vi"`, contract bảo đảm lũy đẳng | Không | Có thể có | Retry khi còn budget và request replayable |
| `POST /uploads` stream đọc một lần | Không | Có thể có key | Cần bảo đảm body replayable hoặc protocol resume |
| `GET` lỗi TLS certificate không hợp lệ | Có | Không liên quan | Sửa TLS, không retry vô hạn |
| `GET` trả `429`, có `Retry-After` | Có | Chủ yếu đọc | Chờ theo giới hạn và deadline |

Bảng không phải quy tắc bắt buộc; **API có thể áp đặt điều kiện bổ sung**, ví dụ không retry trong một số khung thời gian hoặc phải tra cứu thao tác bằng ID trước.

### Checklist trước khi bật retry tự động

1. **Ngữ nghĩa method/endpoint:** Có bằng chứng thao tác an toàn khi lặp không?
2. **Lỗi có thể hồi phục:** Timeout, `503`, `429`, gateway tạm thời hay lỗi cấu hình vĩnh viễn?
3. **Tình trạng attempt trước:** Chắc chắn chưa xử lý hay kết quả không xác định?
4. **Body replayable:** Stream, file, chữ ký, token và JSON có được tái tạo đúng?
5. **Idempotency scope:** Key có được server hỗ trợ, còn TTL, gắn đúng payload/account/endpoint?
6. **Deadline/budget:** Có đủ thời gian, giới hạn attempt và hạn chế tải?
7. **Backpressure:** Có `Retry-After`; đã áp dụng backoff + jitter chưa?
8. **Tác dụng bên ngoài:** Thanh toán, email, inventory và queue có bảo vệ lặp không?
9. **Quan sát:** Trace/transaction reference có cho biết cuối cùng thao tác được áp dụng mấy lần không?

Nếu câu trả lời cho điểm an toàn quan trọng là “không biết”, lựa chọn đúng thường là **xác minh hoặc đối soát**, không phải tăng số lần retry.

## 17. Ví dụ Java: giữ một idempotency key cho cùng thao tác

Ví dụ sau dùng Java `HttpClient` để **xây dựng** một request tạo đơn mang key ổn định. API ở `localhost` chỉ là server thử nghiệm giả định **đã triển khai** idempotency; ví dụ không khẳng định header được mọi server hỗ trợ.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class IdempotentOrderClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Sinh một lần cho MỘT ý định tạo đơn.
        // Nếu lưu thao tác qua restart, cần lưu key bền vững theo hợp đồng.
        String operationKey = UUID.randomUUID().toString();
        String json = "{\"sku\":\"BOOK-42\",\"quantity\":1}";

        // Gói request có body có thể tạo lại, key giữ nguyên.
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:8080/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", operationKey)
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();

        // Gửi lần đầu. Ví dụ KHÔNG tự động retry POST khi lỗi:
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Operation key: " + operationKey);
        System.out.println("Response: " + response.body());

        // Khi response bị mất, chỉ gửi lại CÙNG request/key
        // nếu API bảo đảm idempotency, key chưa hết TTL,
        // vẫn còn deadline và payload có thể tái tạo.
        // Không tạo UUID mới cho retry của cùng thao tác.
    }
}
```

### Vì sao ví dụ không bao gồm vòng lặp retry POST tự động?

Vì **người học chưa thể biết** server thử nghiệm có deduplication hoạt động thật hay không. Viết một vòng lặp gửi lại `POST` ngay khi thấy `IOException` có thể tạo thói quen nguy hiểm.

Trong hệ thống đã có hợp đồng rõ, vòng lặp retry nên:

- Giữ **operation key** xuyên mọi attempt của cùng ý định.
- Giữ cùng payload hoặc fingerprint được server chấp nhận.
- Nhận biết lỗi transport/kết quả không chắc chắn và trạng thái từ API.
- Tôn trọng số lần thử, `Retry-After`, deadline và cancellation.
- Khi key hết TTL hoặc lỗi không rõ, chuyển sang **tra cứu/đối soát**.
- Không tự động đổi sang một key mới chỉ vì attempt trước đã hết timeout.

### Sinh key mới khi nào?

Khi người dùng chủ động đặt **một đơn hàng khác** — dù trùng SKU/số lượng — đó là ý định mới, cần operation key mới. Dùng lại key cũ sẽ khiến API coi yêu cầu là duplicate của đơn trước.

## 18. Kiểm thử tính lũy đẳng: không chỉ so hai HTTP response

Nếu chỉ so `statusCode` và body, ta có thể đánh giá sai một endpoint. Cần quan sát **tác dụng nghiệp vụ cuối cùng**.

### Ma trận kiểm thử cốt lõi

| Test | Request / cách lặp | Điều cần xác minh |
| --- | --- | --- |
| T1 | Gửi `PUT` cùng payload ba lần | Trạng thái tài nguyên cuối tương đương một lần |
| T2 | Gửi `DELETE` cùng URI hai lần | Tài nguyên không còn; status có thể `204` rồi `404` |
| T3 | Gửi `POST /orders` không key hai lần | Nếu hợp đồng tạo mới mỗi lần, có thể tạo hai đơn; không gắn nhãn idempotent |
| T4 | Gửi `POST` cùng key/payload hai lần | Chỉ một tác dụng nghiệp vụ trong phạm vi dedup |
| T5 | Gửi hai request cùng key **đồng thời** | Không tạo hai đơn do race condition |
| T6 | Cùng key nhưng payload khác | Server từ chối hoặc xử lý theo lỗi quy định, không ghi nhầm |
| T7 | Cùng body nhưng **key khác** | Hai ý định mới có thể tạo hai đơn riêng |
| T8 | Response bị mất **sau commit** | Retry với key còn hiệu lực không tạo duplicate |
| T9 | Request lặp trong lúc attempt đầu `IN_PROGRESS` | API xử lý nhất quán theo hợp đồng, không tạo song song |
| T10 | Retry sau khi key hết TTL | Không suy vẫn dedup; đối soát theo hợp đồng |
| T11 | `PUT` có `If-Match`, response mất rồi retry | Có thể `412`; xác minh trạng thái cuối |
| T12 | `PATCH` kiểu set giá trị tuyệt đối | Trạng thái cuối ổn định nếu contract idempotent |
| T13 | `PATCH` increment `+1` lặp hai lần | Phát hiện tăng hai lần; không gắn nhãn idempotent |
| T14 | Queue phát lại event sau worker crash | Consumer không gây side effect nghiệp vụ hai lần |
| T15 | Thanh toán bên thứ ba timeout | Có reference/đối soát hoặc downstream key |
| T16 | Hai instance server nhận cùng key | Dùng storage/claim nguyên tử chia sẻ, không dedup chỉ trong memory |
| T17 | Một request thay đổi body giữa các retry | Phát hiện request không tương đương, không giữ key cũ tùy tiện |
| T18 | Retry khi body là stream một lần | Không gửi body thiếu; cần nguồn tái đọc/resume |
| T19 | `429`/`503` có `Retry-After` | Không retry dồn dập; giữ key ổn định nếu thao tác ghi |
| T20 | Lỗi sau commit và client dừng vì deadline | Hệ thống vẫn cung cấp cách truy vấn kết quả cuối |

### Thử lỗi tại ranh giới commit

Một kịch bản quan trọng trong môi trường test:

1. Client gửi `POST /orders` với key `K`.
2. Server commit đơn hàng và bản ghi idempotency.
3. Test harness **cố ý làm mất response**.
4. Client gửi lại `K` cùng payload.
5. Đo **số record order**, **số sự kiện inventory/payment**, **số email**.
6. Xác nhận kết quả theo **cam kết của hợp đồng**, không chỉ theo status lần hai.

Nếu server tạo đúng một đơn nhưng gửi hai yêu cầu thanh toán, hệ thống **chưa đạt yêu cầu lũy đẳng của workflow thanh toán**, dù endpoint DB có một record.

**Chỉ thực hiện fault injection trên môi trường kiểm thử**, không tạo lỗi mất response hoặc lặp giao dịch thật ngoài ý muốn.

## 19. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Lũy đẳng nghĩa status luôn giống nhau.” | Lũy đẳng nói về **tác dụng dự định**, không phải response giống nhau |
| “GET nào cũng không bao giờ đổi dữ liệu.” | GET là safe theo chuẩn; ứng dụng sai thiết kế vẫn có thể gây side effect nguy hiểm |
| “PUT là lũy đẳng nên không cần quan tâm tác dụng phụ.” | Endpoint và downstream phải tôn trọng tác dụng dự định |
| “DELETE trả `404` khi retry tức là request đầu thất bại.” | Có thể request đầu đã xóa thành công |
| “POST có cùng body thì chỉ tạo một bản ghi.” | Có thể tạo hai bản ghi; body giống nhau không đồng nghĩa cùng ý định |
| “POST không lũy đẳng nên không thể thiết kế retry an toàn.” | Có thể thiết kế nghiệp vụ lũy đẳng với key/server dedup |
| “PATCH luôn không lũy đẳng.” | PATCH không có bảo đảm mặc định; từng patch/contract có thể lũy đẳng |
| “Idempotency-Key là một phép màu của HTTP.” | Chỉ hữu ích khi API hỗ trợ và triển khai đúng |
| “Key mới cho mỗi retry sẽ an toàn hơn.” | Nó có thể làm mất khả năng nhận diện cùng thao tác |
| “Cùng key cho mọi đơn có body giống nhau tiết kiệm công.” | Hai đơn có thể là hai ý định khác nhau; cần key riêng |
| “Lưu key sau khi tạo đơn là đủ.” | Hai request đồng thời có thể vượt qua check rồi cùng tạo đơn |
| “Dedup một bảng DB nghĩa toàn workflow exactly once.” | Queue, email, payment, worker và bên thứ ba vẫn có thể lặp |
| “`If-Match` là idempotency key.” | Nó bảo vệ điều kiện cập nhật, không nhận diện một ý định theo cách key |
| “`412` trên retry chứng minh lần đầu chưa cập nhật.” | Lần đầu có thể đã thành công và làm đổi ETag |
| “Read timeout nghĩa là server chưa commit.” | Server có thể commit trước khi response thất lạc |
| “Method lũy đẳng là đủ để retry mọi lỗi.” | Cần lỗi tạm thời, body replayable, deadline, backoff và hợp đồng đúng |

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Nêu định nghĩa idempotency trong HTTP. Vì sao nó không đòi hỏi mọi response status bằng nhau?

**Câu 2.** `GET` khác `PUT` ở thuộc tính safe như thế nào, dù cả hai đều idempotent?

**Câu 3.** `DELETE /documents/42` lần đầu trả `204`, retry trả `404`. Có mâu thuẫn với tính lũy đẳng không?

**Câu 4.** Hai `POST /orders` có JSON giống nhau. Có thể khẳng định server phải tạo một đơn không? Vì sao?

**Câu 5.** Vì sao `PATCH` đặt `status="PAID"` có thể khác `PATCH` “tăng điểm thưởng thêm 10” về lũy đẳng?

**Câu 6.** Phân biệt **idempotency của method HTTP** và **idempotency của thao tác nghiệp vụ** qua ví dụ `POST /payments`.

**Câu 7.** Một API nhận `Idempotency-Key` nhưng chỉ lưu key trong bộ nhớ từng instance. Khi load balancer gửi retry sang instance khác, rủi ro là gì?

**Câu 8.** Nếu hai request cùng key đến cùng lúc, vì sao cách “SELECT chưa có, rồi INSERT” không đủ?

**Câu 9.** Client dùng cùng key nhưng thay `quantity` từ 1 sang 2. Server nên xét điều gì?

**Câu 10.** `PUT` có `If-Match: "v7"` cập nhật thành công nhưng response mất. Retry trả `412`. Cách đọc đúng là gì?

**Câu 11.** Tại sao client không nên tạo idempotency key bằng hash body để dùng chung cho mọi request có nội dung giống nhau?

**Câu 12.** Một đơn chỉ được tạo một lần trong DB nhưng email gửi hai lần. Cam kết lũy đẳng nghiệp vụ nào vẫn có thể chưa đạt?

**Câu 13.** Một request `POST /payments` nhận `504`. Điều gì khiến retry có thể an toàn hơn, và điều gì phải làm nếu không có cơ chế đó?

**Câu 14.** Hãy nêu ba tình huống thay đổi HTTP response nhưng không nhất thiết làm mất idempotency của thao tác.

**Câu 15.** Vì sao idempotency key có thời hạn lưu làm cho việc retry sau TTL trở thành một vấn đề cần đối soát?

### Gợi ý trả lời

1. Nhiều request giống hệt có tác dụng dự định tương đương một request. Status/body có thể khác vì trạng thái tài nguyên đã thay đổi.
2. GET chỉ truy xuất theo ngữ nghĩa safe; PUT yêu cầu đặt/thay thế trạng thái nên không safe, dù idempotent.
3. Không. Trạng thái cuối “document không còn” có thể giống nhau.
4. Không. POST tạo mới có thể tạo hai đơn; phải có hợp đồng chống lặp nếu muốn một thao tác.
5. Set giá trị tuyệt đối không cộng dồn, còn tăng tương đối có thể nhân tác dụng sau mỗi lần lặp.
6. HTTP không mặc định bảo đảm POST lũy đẳng; API thanh toán có thể dùng key/server dedup để một ý định không thu tiền hai lần.
7. Retry sang instance khác không biết key cũ, có nguy cơ tạo duplicate.
8. Hai request có thể cùng nhìn thấy key chưa tồn tại; cần unique constraint và claim/transaction nguyên tử.
9. Phát hiện cùng key nhưng payload khác; áp dụng chính sách từ chối/cảnh báo, không coi đó là retry hợp lệ.
10. Lần đầu **có thể đã cập nhật thành công** làm ETag đổi; đọc lại representation và validator để đối soát.
11. Hai ý định đặt hàng riêng có thể dùng body giống nhau; hash body sẽ gộp nhầm chúng.
12. Cam kết “mỗi đơn chỉ phát một thông báo” chưa đạt; cần dedup ở bước gửi email hoặc quy trình phù hợp.
13. Có server-side idempotency key còn hiệu lực và cùng payload, hoặc bằng chứng attempt trước chưa xử lý. Nếu không, tra cứu transaction reference/đối soát.
14. Ví dụ: PUT trả `201` rồi `204`; DELETE trả `204` rồi `404`; response body có metadata/timestamp khác.
15. Sau khi server xóa bản ghi key, request cũ có thể được coi là thao tác mới; cần hợp đồng TTL và cơ chế tra cứu kết quả.

## Ghi nhớ

- **Idempotency của HTTP method** mô tả tác dụng dự định khi lặp request giống hệt; nó **không** có nghĩa response giống nhau hoặc chỉ thực thi vật lý một lần.
- **`GET`, `HEAD`, `OPTIONS`, `TRACE` là safe và idempotent; `PUT`, `DELETE` idempotent nhưng không safe; `POST`, `PATCH` không có bảo đảm lũy đẳng mặc định.**
- **Idempotency của nghiệp vụ** phụ thuộc vào thao tác thực tế và cách triển khai, có thể tồn tại trên `POST` hoặc `PATCH` khi API có cơ chế rõ ràng.
- **Idempotency-Key** nhận diện **một ý định**, không phải một body. Cần server-side deduplication nguyên tử, fingerprint payload, xử lý đồng thời, TTL, trạng thái và response hợp đồng.
- **`If-Match`/`ETag` bảo vệ cập nhật cạnh tranh**, không thay thế idempotency key; `412` sau retry không chứng minh attempt đầu thất bại.
- **Mất response có thể xảy ra sau commit.** Với thanh toán/đơn hàng, không retry mù khi kết quả chưa chắc chắn; dùng key được hỗ trợ hoặc đối soát.
- **Bảo vệ toàn workflow** cần xét database, queue, worker, email và hệ thống phụ. Một record duy nhất không tự tạo bảo đảm *exactly once* mọi nơi.

Khi đánh giá một lần gửi lại HTTP request, câu hỏi quan trọng nhất không phải “*request body có giống lần trước không?*”, mà là **“hai request này có cùng ý định nghiệp vụ và việc thực hiện lại có làm tăng tác dụng dự định hay không?”**. Trả lời được câu hỏi đó là nền tảng thiết kế retry đúng ngữ nghĩa và hệ thống phân tán an toàn.
