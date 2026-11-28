# Phân biệt 409 và 412 khi có xung đột trạng thái hoặc điều kiện

Giả sử ứng dụng bán hàng và hệ thống kho cùng thao tác một bản giữ hàng. Ứng dụng bán hàng vừa đọc trạng thái `reserved`, nhưng ngay sau đó một tác vụ khác đã hủy bản giữ hàng ấy. Khi ứng dụng gửi yêu cầu xác nhận, API nên trả **`409 Conflict`** hay **`412 Precondition Failed`**? Hai mã đều thuộc nhóm lỗi `4xx` và đều có thể xuất hiện trong tình huống tranh chấp trạng thái, nhưng chúng trả lời **hai câu hỏi khác nhau**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là một **hợp đồng giao tiếp giữa các hệ thống**: ngoài request–response và dữ liệu nghiệp vụ, provider và consumer cần thống nhất cách thể hiện lỗi, metadata, kiểm soát cập nhật đồng thời và cách khôi phục sau thất bại. Bài này thuộc chương **Mã trạng thái HTTP và metadata của phản hồi**. Mục tiêu là giúp bạn quyết định chính xác khi nào dùng `409`, khi nào dùng `412`, và ứng dụng nên làm gì với từng phản hồi.

> **Nguyên tắc nhanh:** `409` thường nói **“Thao tác xung đột với trạng thái hiện tại của tài nguyên”**. `412` nói **“Điều kiện HTTP mà client gửi kèm request không còn đúng”**. Cả hai đều có thể liên quan đến concurrency, nhưng **không được dùng thay thế chỉ vì dữ liệu đã thay đổi**.

## 1. Bức tranh tổng quan

| Góc nhìn | `409 Conflict` | `412 Precondition Failed` |
| --- | --- | --- |
| Ý nghĩa HTTP | Không thể hoàn thành request do xung đột với **trạng thái hiện tại của tài nguyên đích** | Một hay nhiều **điều kiện trong các trường request có điều kiện** đã được đánh giá là sai |
| Dấu hiệu thường gặp | Chuyển trạng thái trái quy tắc, trùng khóa nghiệp vụ, xung đột ràng buộc tài nguyên | `If-Match` không khớp ETag hiện tại; `If-Unmodified-Since` không đạt; `If-None-Match: *` khi tài nguyên đã tồn tại và dùng cho thao tác ghi |
| Có cần client gửi header điều kiện? | **Không** | Trong trường hợp thông thường, **có một HTTP precondition được kiểm tra và không đạt** |
| Ví dụ | Bản giữ hàng đã `cancelled` nên không thể `confirm` | Client yêu cầu cập nhật **chỉ nếu** ETag vẫn là `"v7"`, nhưng hiện tại là `"v8"` |
| Consumer nên làm gì? | Đọc mã lỗi nghiệp vụ, hiểu trạng thái và điều chỉnh hành động | Tải representation/validator mới, so sánh thay đổi, quyết định có gửi lại với điều kiện mới hay không |
| Có nên retry y nguyên ngay? | Thông thường **không** | Thông thường **không**; điều kiện cũ sẽ vẫn thất bại nếu không có thay đổi liên quan |
| Lỗi do server hỏng? | Không mặc định | Không; đây là kết quả kiểm tra điều kiện, không phải `5xx` |

Trong ví dụ của bài, cùng một đối tượng có thể tạo ra **cả hai mã ở các thời điểm khác nhau**:

1. Client giữ ETag cũ, gửi `If-Match: "res-v7"` sau khi tài nguyên đổi sang `"res-v8"` → **`412`**.
2. Client đọc lại `"res-v8"`, biết tài nguyên đã hủy nhưng vẫn yêu cầu chuyển từ `cancelled` sang `confirmed` — chuyển trạng thái bị cấm → **`409`**, dù `If-Match: "res-v8"` đã khớp.

## 2. `409 Conflict`: request không phù hợp trạng thái tài nguyên hiện tại

`409 Conflict` phản ánh việc server không thể hoàn tất request do **xung đột với trạng thái hiện tại của tài nguyên đích**. Provider nên trả đủ thông tin để consumer có thể nhận diện nguồn xung đột và cân nhắc cách giải quyết, nhưng không tiết lộ dữ liệu vượt quyền.

### 2.1. Ví dụ: chuyển trạng thái không hợp lệ

Giả sử một bản giữ hàng được mô hình hóa theo trạng thái:

```mermaid
stateDiagram-v2
    [*] --> Reserved: Tạo và giữ hàng thành công
    Reserved --> Confirmed: Xác nhận
    Reserved --> Cancelled: Hủy giữ hàng
    Confirmed --> [*]
    Cancelled --> [*]
```

Trong hợp đồng minh họa, **chỉ trạng thái `reserved`** mới được chuyển sang `confirmed` hoặc `cancelled`. Khi đã `cancelled`, yêu cầu xác nhận không hợp lệ.

Request:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

Nếu dữ liệu hiện tại là `cancelled`, server có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "Không thể xác nhận bản giữ hàng",
  "status": 409,
  "detail": "Bản giữ hàng đã bị hủy.",
  "code": "RESERVATION_ALREADY_CANCELLED",
  "currentStatus": "cancelled",
  "allowedTransitions": []
}
```

Đây là lựa chọn thiết kế dựa trên mô hình nghiệp vụ, không phải một schema lỗi bắt buộc của HTTP. `code`, `currentStatus` và `allowedTransitions` là **trường mở rộng của JSON Problem Details** trong ví dụ. Chúng giúp consumer xử lý nguyên nhân một cách máy móc thay vì phải phân tích thông báo tiếng Việt.

**Điểm mấu chốt:** API không cần thấy `If-Match` để biết hành động đang xung đột với trạng thái nghiệp vụ. Việc có trả `409` còn phụ thuộc cách mô hình hóa tài nguyên và hợp đồng, nhưng không nên trả `412` chỉ vì “trạng thái không đúng mong muốn của client”.

### 2.2. Những trường hợp có thể chọn 409

| Tình huống | Vì sao có thể là `409`? | Điều cần xem xét |
| --- | --- | --- |
| Tạo một đơn với `externalOrderId` đã được gắn cho đơn khác | Trùng ràng buộc định danh nghiệp vụ | Nếu hợp đồng coi request lặp là cùng giao dịch, có thể trả kết quả cũ thay vì `409` |
| Xác nhận bản giữ hàng đã `cancelled` | Chuyển trạng thái bị cấm | Trả mã lỗi nghiệp vụ và trạng thái được phép xem |
| Chuyển tài liệu đang `legalHold` sang đã xóa | Xung đột với ràng buộc hiện hành của tài nguyên | Phân biệt `409` với `403` nếu thực chất là thiếu quyền |
| Thêm thành viên khi ràng buộc nhóm không cho phép | Xung đột ràng buộc miền nghiệp vụ hiện tại | Có thể còn phù hợp `422` tùy hợp đồng và bản chất dữ liệu |
| Sử dụng lại `Idempotency-Key` với payload khác | Provider có thể định nghĩa đây là xung đột khóa | Phải công bố quy ước; header ấy không tự bắt buộc status cụ thể cho mọi API |

**Không có ánh xạ duy nhất cho mọi lỗi nghiệp vụ.** `409` không thay thế `400 Bad Request` (cú pháp request sai), `422 Unprocessable Content` (nội dung hợp cú pháp nhưng không xử lý được theo ngữ nghĩa) hoặc `403 Forbidden` (không được phép). Phải xét **bản chất thất bại** và chuẩn hóa hành vi theo hợp đồng.

### 2.3. Không phải mọi lỗi “đã có dữ liệu” đều là 409

Ví dụ một `PUT` với `If-None-Match: *` tuyên bố: “Chỉ tạo nếu chưa có tài nguyên tại URI này.” Nếu tài nguyên đã tồn tại, đây là **HTTP precondition sai** và có thể trả **`412`**, dù xét theo ngôn ngữ đời thường đó cũng là “xung đột đã tồn tại”. Ngược lại, một lệnh `POST` tạo đơn có mã nghiệp vụ trùng nhưng không dùng conditional request header thường được xử lý như **`409` hoặc hành vi nghiệp vụ khác** theo hợp đồng.

## 3. `412 Precondition Failed`: điều kiện HTTP không được đáp ứng

`412` được sử dụng khi server đánh giá **một hoặc nhiều precondition trong request header** và thấy điều kiện không đúng, làm request không được xử lý như đã yêu cầu. Đây là một cơ chế quan trọng của **conditional requests** trong HTTP.

Các điều kiện thông dụng gồm:

| Header yêu cầu | Ý định tiêu biểu | Khi điều kiện không đạt |
| --- | --- | --- |
| `If-Match: "res-v7"` | Chỉ sửa/xóa tài nguyên nếu validator hiện tại khớp giá trị đã đọc | Với thao tác áp dụng, thường **`412`** |
| `If-Match: *` | Chỉ thao tác khi có representation hiện tại của tài nguyên | Có thể `412` nếu không có representation hiện tại phù hợp |
| `If-Unmodified-Since: <HTTP-date>` | Chỉ thao tác nếu tài nguyên chưa được sửa từ mốc thời gian quy định | Thường **`412`** nếu điều kiện sai; thời gian có giới hạn độ chính xác |
| `If-None-Match: *` với thao tác ghi | Chỉ tạo nếu chưa có representation hiện tại | **`412`** khi tài nguyên đã tồn tại |
| `If-None-Match: "etag"` với `GET`/`HEAD` | Đọc có điều kiện để tiết kiệm băng thông | Khi khớp, thường **`304 Not Modified`**, **không phải `412`** |

Ở các trường hợp thực tế, server tuân thủ thứ tự và quy tắc đánh giá điều kiện của HTTP; không được mặc định mọi header điều kiện đều dùng cùng kiểu so khớp hoặc cùng status. `If-Match` dùng **so khớp ETag mạnh**, còn `If-None-Match` dùng **so khớp yếu** theo ngữ nghĩa HTTP.

### 3.1. ETag là validator của representation

Provider có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "res_8472-v7"

{
  "id": "res_8472",
  "status": "reserved",
  "warehouseId": "WH-HCM"
}
```

`ETag` là **entity tag** để xác thực một representation. Đây **không phải** mã HTTP status, số phiên bản TCP, cũng không mặc nhiên là trường `version` trong database. Server quyết định cách tạo và cập nhật validator sao cho phản ánh đúng thay đổi có ý nghĩa đối với representation được bảo vệ.

Nếu client muốn bảo đảm thao tác cập nhật dựa trên representation vừa đọc, nó gửi **`If-Match`** với ETag nhận được:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
If-Match: "res_8472-v7"
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

**Khi ETag vẫn khớp** và yêu cầu hợp lệ, server có thể xử lý và trả representation mới:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "res_8472-v8"

{
  "id": "res_8472",
  "status": "confirmed",
  "warehouseId": "WH-HCM"
}
```

**Khi ETag đã đổi**, precondition không đạt:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/etag-mismatch",
  "title": "Phiên bản dữ liệu không còn khớp",
  "status": 412,
  "detail": "Tài nguyên đã thay đổi từ lần đọc trước.",
  "code": "ETAG_MISMATCH"
}
```

Thông điệp nói: “Server **không thể thực hiện request theo điều kiện mà client đặt ra**.” Nó **chưa kết luận** hành động có hợp lệ về mặt nghiệp vụ với trạng thái mới hay không. Consumer cần **đọc lại**, xem trạng thái hiện tại và quyết định có đưa ra một yêu cầu mới hay không.

Một số trường hợp đặc biệt của chuẩn HTTP cho phép trả thành công khi server xác minh thay đổi mà client yêu cầu **đã được áp dụng trước đó**; không nên dạy “If-Match sai luôn luôn trả 412” mà bỏ qua ngoại lệ quy phạm. Tuy nhiên, trong mô hình optimistic concurrency thông dụng, **precondition không khớp → `412`, không thực hiện cập nhật lần này** là hợp đồng đơn giản, dễ kiểm thử.

### 3.2. Strong ETag khác weak ETag

```text
ETag: "res_8472-v7"       Strong entity tag (trong ví dụ)
ETag: W/"res_8472-v7"     Weak entity tag
```

`If-Match` dùng **strong comparison**: weak ETag không đáp ứng so khớp mạnh. Để sử dụng `If-Match` chống lost update, provider nên phát hành **strong ETag phù hợp với representation**, thay vì lấy ngẫu nhiên weak validator dành cho kiểm tra cache.

Nếu một tài nguyên có nhiều representation theo ngôn ngữ, media type hoặc mã hóa nội dung, cách sinh ETag phải xét representation được chọn và cách client thực hiện conditional request. **Không đồng nhất ETag với cột `updatedAt`** nếu điều đó khiến những thay đổi quan trọng không được phản ánh hoặc tạo validator không phù hợp.

### 3.3. `If-None-Match: *` để tránh ghi đè khi tạo mới

Giả sử client tự chọn URI của cấu hình:

```http
PUT /v1/warehouse-settings/WH-HCM HTTP/1.1
Host: api.warehouse.example
If-None-Match: *
Content-Type: application/json

{"displayName":"Kho phía Nam"}
```

Ý định là **chỉ tạo nếu tài nguyên ở URI này chưa tồn tại**. Nếu chưa có, server có thể trả `201 Created`. Nếu đã tồn tại, điều kiện `If-None-Match: *` thất bại và server có thể trả **`412 Precondition Failed`**. Cơ chế này tránh trường hợp client vô tình ghi đè tài nguyên đã tạo bởi người khác.

Đây là một ví dụ rất rõ để phân biệt:

- `409` cho **xung đột trạng thái hoặc quy tắc miền nghiệp vụ** theo hợp đồng.
- `412` cho **điều kiện HTTP cụ thể do client yêu cầu** không đạt.

### 3.4. `304 Not Modified` và `428 Precondition Required` nằm ở đâu?

**`304 Not Modified`** liên quan tới request đọc có điều kiện. Ví dụ:

```http
GET /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-None-Match: "res_8472-v7"
```

Nếu representation được chọn vẫn khớp validator, `GET` có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "res_8472-v7"
```

`304` **không có response body** và cho phép sử dụng lại representation đã lưu phù hợp theo quy tắc cache; nó không báo lỗi xung đột cập nhật. Nếu dùng `If-None-Match` với một thao tác ghi và điều kiện không đạt, kết quả thường là `412`.

**`428 Precondition Required`** là một trường hợp khác: server **yêu cầu request phải có điều kiện** để tránh lost update, nhưng client không gửi precondition phù hợp. Ví dụ `PATCH` thiếu `If-Match` trên endpoint yêu cầu optimistic concurrency có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.warehouse.example/problems/precondition-required",
  "title": "Yêu cầu điều kiện cập nhật",
  "status": 428,
  "detail": "Đọc ETag hiện tại rồi gửi If-Match."
}
```

**Phân biệt:** `428` = **thiếu điều kiện bắt buộc**; `412` = **đã có điều kiện nhưng điều kiện không đạt**; `409` = **xung đột trạng thái tài nguyên hoặc quy tắc**. `428` thuộc cơ chế mở rộng của HTTP cho conditional requests và không phải API nào cũng buộc client dùng.

## 4. Hai hệ thống cùng thao tác: vì sao có lúc 412 rồi 409?

Giả sử trạng thái ban đầu của bản giữ hàng `res_8472` là `reserved` và ETag `"res_8472-v7"`.

```mermaid
sequenceDiagram
    autonumber
    participant A as Client A
    participant B as Client B
    participant S as API kho
    A->>S: GET res_8472
    S-->>A: 200 reserved, ETag "v7"
    B->>S: PATCH status=cancelled, If-Match "v7"
    S-->>B: 200 cancelled, ETag "v8"
    A->>S: PATCH status=confirmed, If-Match "v7"
    S-->>A: 412 Precondition Failed
    Note over A,S: Client A cần đọc lại tài nguyên
    A->>S: GET res_8472
    S-->>A: 200 cancelled, ETag "v8"
    A->>S: PATCH status=confirmed, If-Match "v8"
    S-->>A: 409 Conflict - invalid transition
```

Đây là **hai loại thất bại kế tiếp**:

1. Request thứ nhất của A có **điều kiện cũ** `If-Match: "v7"`. Server thấy ETag mới `"v8"` nên không thực hiện cập nhật, trả **`412`**.
2. A lấy ETag `"v8"` rồi yêu cầu chuyển từ `cancelled` sang `confirmed`. **Precondition mới đạt**, nhưng quy tắc nghiệp vụ không cho phép chuyển trạng thái, nên trả **`409`**.

**Không nên tự sửa `If-Match` từ `"v7"` sang `"v8"` rồi retry mà không xem nội dung mới.** ETag là hàng rào tránh ghi đè thay đổi của người khác, không phải một khóa phải tăng lên cho đủ để server chấp nhận. Client cần quyết định: hủy thao tác, hiển thị xung đột cho người dùng, hay bắt đầu một quy trình nghiệp vụ hợp lệ khác.

### 4.1. Không có `If-Match` thì sao?

Nếu API cho phép thao tác không có điều kiện, khi A gửi yêu cầu xác nhận sau khi B đã hủy, server vẫn phải kiểm tra **quy tắc chuyển trạng thái**. Kết quả hợp lý có thể là **`409`**, vì tài nguyên hiện tại `cancelled` và hành động không hợp lệ.

Nếu API **bắt buộc** dùng optimistic concurrency, request không có `If-Match` có thể nhận **`428`** trước khi thực hiện thao tác. **`412` không nên dùng để chỉ thiếu header** khi ý nghĩa cần truyền là *precondition required*.

### 4.2. Khi nhiều vấn đề cùng tồn tại

Một request có thể đồng thời mang ETag cũ, body vi phạm schema và token hết quyền. Server không được đơn giản áp quy tắc “luôn ưu tiên 412 rồi mới đến mọi lỗi khác”. Theo HTTP, các precondition có **quy tắc thời điểm, thứ tự đánh giá** và thông thường được xem xét khi request không điều kiện sẽ dẫn tới thành công hoặc lỗi precondition. Xác thực và phân quyền vẫn là điều kiện bắt buộc; implementation phải không tiết lộ dữ liệu cho caller không được phép.

Trong luồng cập nhật được ủy quyền, hợp lệ về cú pháp, một cách thiết kế phổ biến là:

```text
1. Xác thực, phân quyền, xác định tài nguyên và kiểm tra request cần thiết.
2. Nếu endpoint yêu cầu conditional update mà thiếu điều kiện: 428.
3. Đánh giá HTTP precondition theo quy tắc chuẩn.
   Nếu không đạt: 412 (trong các trường hợp ghi được quy định).
4. Nếu điều kiện đạt: kiểm tra chuyển trạng thái / ràng buộc nghiệp vụ.
   Nếu xung đột: 409 (nếu phù hợp hợp đồng).
5. Nếu hợp lệ: thực hiện thay đổi nguyên tử và trả 2xx thích hợp.
```

Đây là **sơ đồ tư duy cho endpoint cập nhật điển hình**, không thay thế toàn bộ các quy định về precedence của conditional requests trong RFC 9110. Cụ thể, không được giả định mọi lỗi kiểm tra đều luôn xảy ra theo thứ tự trên trong tất cả method, trạng thái hoặc hệ thống.

```mermaid
flowchart TD
    S["Request cập nhật tài nguyên"]
    A{"Request có quyền và hợp lệ<br/>để xem xét xử lý?"}
    X["Trả lỗi xác thực / quyền / dữ liệu<br/>phù hợp"]
    R{"Endpoint yêu cầu precondition<br/>nhưng client không cung cấp?"}
    H["428 Precondition Required"]
    P{"HTTP precondition áp dụng<br/>có đạt không?"}
    F["412 Precondition Failed"]
    B{"Chuyển trạng thái và ràng buộc<br/>nghiệp vụ có hợp lệ?"}
    C["409 Conflict"]
    O["Thực hiện thao tác nguyên tử<br/>200 / 201 / 204..."]
    S --> A
    A -->|"Không"| X
    A -->|"Có"| R
    R -->|"Có"| H
    R -->|"Không"| P
    P -->|"Không"| F
    P -->|"Có hoặc không áp dụng"| B
    B -->|"Không"| C
    B -->|"Có"| O
```

## 5. ETag và HTTP metadata hỗ trợ tránh ghi đè ra sao?

### 5.1. Optimistic concurrency khác với khóa tài nguyên

Với **optimistic concurrency**, client đọc tài nguyên cùng validator, sửa dựa trên snapshot đã đọc rồi gửi điều kiện rằng tài nguyên **vẫn là phiên bản ấy**. Server cần đánh giá điều kiện **gắn với thao tác ghi**, tránh khoảng trống thời gian giữa “kiểm tra ETag” và “ghi dữ liệu”.

Nếu implementation chỉ làm:

```text
SELECT version                --> thấy v7
... thời gian trôi qua ...
UPDATE resource               --> ghi không kiểm tra version
```

thì một request khác có thể ghi giữa hai bước. Đây là lỗi **time-of-check to time-of-use** (*TOCTOU*), có thể gây lost update dù endpoint công bố `If-Match`.

Ví dụ một ý tưởng kiểm soát cạnh tranh:

```sql
UPDATE reservations
SET status = 'confirmed',
    version = version + 1
WHERE id = 'res_8472'
  AND version = 7
  AND status = 'reserved';
```

Đoạn SQL là **mô hình khái niệm**, không phải một implementation hoàn chỉnh: server phải xác thực tenant/quyền, ánh xạ validator đúng với representation, kiểm soát transaction và side effect, đọc lại trạng thái để xác định nguyên nhân thất bại, và không coi mọi trường hợp `0 rows` là `412`. Chẳng hạn `0 rows` có thể do không có tài nguyên, version đổi hoặc trạng thái đã bị hủy; API phải phân loại đúng sau khi kiểm tra đáng tin cậy.

Nếu hành động gồm nhiều bản ghi hoặc phát event, cần thiết kế transaction/outbox hoặc cơ chế tương đương để đảm bảo cập nhật và side effect không lệch nhau.

### 5.2. `If-Unmodified-Since` có giống `If-Match`?

`If-Unmodified-Since` dùng mốc thời gian thay vì ETag:

```http
PATCH /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
If-Unmodified-Since: Fri, 27 Nov 2026 09:00:00 GMT
Content-Type: application/merge-patch+json

{"status":"confirmed"}
```

Đây là lựa chọn có điều kiện khi server cung cấp và xử lý đúng `Last-Modified`. Tuy vậy, thời gian HTTP có độ phân giải giới hạn và có thể không phản ánh các cập nhật rất gần nhau; **ETag mạnh thường phù hợp hơn khi cần tránh lost update**. Nếu request gửi cả `If-Match` và `If-Unmodified-Since`, HTTP có quy tắc ưu tiên; không tự xây logic “cứ điều kiện nào cũng AND lại” trái với đặc tả.

### 5.3. Phân biệt ETag với mã phiên bản nghiệp vụ

| Giá trị | Ví dụ | Mục đích |
| --- | --- | --- |
| `ETag` | `"res_8472-v8"` | HTTP validator cho representation được chọn |
| `If-Match` | `"res_8472-v8"` | Precondition yêu cầu validator hiện tại khớp trước khi cập nhật |
| `lifecycleVersion` trong JSON | `8` | Mã phiên bản nghiệp vụ do ứng dụng định nghĩa |
| `Idempotency-Key` | `checkout-1042` | Nhận diện request có tác dụng phụ để giảm xử lý lặp theo hợp đồng |
| `X-Request-Id` | `req-09ab` | Liên kết log/trace; không phải validator |

Những giá trị này **không thay thế lẫn nhau**. Nếu client chỉ gửi `{"expectedVersion":7}` trong JSON body, đó là **điều kiện ở cấp ứng dụng**; server có thể định nghĩa `409` cho version conflict theo hợp đồng, nhưng **không tự nhiên trở thành `412`** như khi kiểm tra một HTTP conditional request header.

Nếu muốn dùng semantics chuẩn và được proxy, SDK, client HTTP hiểu rõ, hãy xem xét `ETag`/`If-Match` thay vì tự sáng tạo một header `X-Expected-Version` mà không có nhu cầu đặc biệt. Tuy nhiên, ETag cũng phải được sinh và kiểm tra chính xác, không chỉ là một chuỗi trang trí trong response.

## 6. Cấu trúc response lỗi giúp consumer xử lý được

Status `409` và `412` chỉ phân loại lỗi ở mức HTTP. Một ứng dụng tích hợp thường cần **mã lỗi máy đọc được**, mô tả vừa đủ và cách lấy trạng thái mới.

### 6.1. Problem Details và metadata

API có thể dùng `application/problem+json` theo **RFC 9457**:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-09ab

{
  "type": "https://api.warehouse.example/problems/etag-mismatch",
  "title": "Precondition không đạt",
  "status": 412,
  "detail": "Validator của bản giữ hàng đã đổi.",
  "instance": "/v1/requests/req-09ab",
  "code": "ETAG_MISMATCH"
}
```

Các trường `type`, `title`, `status`, `detail`, `instance` thuộc mô hình Problem Details; `code` là **trường mở rộng ví dụ** do provider định nghĩa. `X-Request-Id` cũng là quy ước tracing của hệ thống ví dụ, không phải điều kiện để phân biệt `409` và `412`. Client nên căn cứ vào **HTTP status**, `type`/`code` ổn định và dữ liệu theo hợp đồng, không parse chuỗi thông báo được bản địa hóa.

Với `409`, có thể công bố:

```json
{
  "type": "https://api.warehouse.example/problems/invalid-transition",
  "title": "Xung đột trạng thái",
  "status": 409,
  "code": "RESERVATION_ALREADY_CANCELLED",
  "currentStatus": "cancelled",
  "allowedTransitions": []
}
```

Nội dung hiện tại có thể chứa thông tin nhạy cảm, vì vậy chỉ trả những trường mà caller có quyền biết. `currentStatus` có thể phù hợp cho consumer nội bộ đã được phân quyền nhưng không nên được mặc định công khai trên mọi tenant.

### 6.2. Có nên gửi ETag mới trong response 412?

Server **có thể** cung cấp metadata hữu ích theo chính sách, nhưng client **không được giả định `412` luôn kèm ETag mới**. Một chiến lược rõ ràng là:

1. Nhận `412`.
2. `GET` lại URI được phép truy cập để lấy **representation và ETag hiện tại**.
3. So sánh trạng thái mới với thay đổi muốn thực hiện; xử lý xung đột nếu có.
4. Khi nghiệp vụ vẫn cho phép, gửi **request mới** với `If-Match` của snapshot mới.

Không lấy ETag trong body lỗi như một lý do để **bỏ qua bước xem lại dữ liệu**. ETag khớp chỉ đáp ứng một điều kiện HTTP; nó không chứng minh tác động nghiệp vụ vẫn hợp lệ.

### 6.3. Không tạo vòng retry vô hạn

Đối với `409` hoặc `412`, retry y nguyên thường làm lặp lỗi. Nên phân loại:

| Tình huống | Hành động consumer |
| --- | --- |
| `412` do ETag cũ | Đọc lại, so sánh và quyết định cập nhật mới hoặc hủy |
| `409` do tài nguyên đã hủy | Không xác nhận nữa; điều chỉnh luồng nghiệp vụ hoặc nhờ người dùng quyết định |
| `409` do trùng mã nghiệp vụ | Tra cứu bản ghi đã tồn tại, tránh tạo bản mới ngoài ý định |
| `428` do thiếu precondition | Đọc ETag hiện tại và gửi lại request có điều kiện |
| `304` khi đọc có điều kiện | Tái sử dụng representation phù hợp nếu client có bản đã lưu hợp lệ |
| Timeout khi ghi | Không kết luận thất bại; xét idempotency/tra cứu kết quả trước khi retry |

## 7. Ảnh hưởng tới bảo mật, độ tin cậy và hiệu năng

### 7.1. Không tiết lộ tài nguyên ngoài quyền

Nếu client không có quyền xem `res_8472`, server không nên tiết lộ current status hoặc ETag chỉ để giải thích `409`/`412`. Cần xác thực và kiểm tra quyền **đúng tenant và tài nguyên**. Trong một số thiết kế, `404 Not Found` được sử dụng để tránh tiết lộ sự tồn tại của đối tượng mà caller không được phép biết.

`If-Match` **không phải cơ chế xác thực**: biết một ETag đúng không trao quyền sửa tài nguyên. Token, quyền hành động, giới hạn tenant và kiểm tra trạng thái vẫn bắt buộc.

### 7.2. Không đánh đổi tính đúng đắn lấy độ trễ thấp

Khi nhiều client cập nhật cùng một đối tượng, optimistic concurrency có thể khiến tỷ lệ `412` tăng lên. Đó có thể là **dấu hiệu cạnh tranh hợp lệ**, không tự chứng minh API đang lỗi. Tùy mục tiêu kinh doanh, có thể giảm tranh chấp bằng cách:

- Tách những tài nguyên có thể cập nhật độc lập.
- Sử dụng thao tác theo business command có điều kiện rõ.
- Tránh gửi lại request cũ sau thời gian dài.
- Thiết kế cơ chế gộp thay đổi, hàng đợi hoặc khóa có kiểm soát khi quá nhiều actor cùng ghi.
- Đo latency, `409`/`412` theo endpoint và nguyên nhân thay vì cộng hết vào “lỗi 5xx”.

Nếu hệ thống ưu tiên “trả thành công” bằng cách bỏ qua `If-Match`, dữ liệu có thể bị **lost update** hoặc chuyển trạng thái trái quy tắc. Một API đáng tin cậy cần giữ **tính chính xác của hợp đồng**, không chỉ tỷ lệ `2xx` cao.

### 7.3. Tương thích khi thay đổi hợp đồng

Nếu một phiên bản trước cho phép `PATCH` không có precondition, còn phiên bản mới bắt buộc `If-Match`, các consumer cũ có thể bắt đầu nhận `428`. Đó là **thay đổi hành vi đáng kể** cần thông báo, hướng dẫn lấy ETag và kiểm thử client.

Tương tự, thay mọi `409` thành `412` chỉ vì muốn “chuẩn hóa concurrency” có thể làm hỏng consumer đang xử lý lỗi nghiệp vụ dựa trên mã status. Hãy phân biệt:

- **Thay đổi ngữ nghĩa:** thao tác nào được phép, khi nào được retry, cần precondition nào.
- **Thay đổi cách biểu diễn lỗi:** status, `Content-Type`, schema Problem Details, `type`/`code`.
- **Thay đổi metadata:** phát ETag mạnh, hỗ trợ `If-Match`, khả năng cache và các header bổ sung.

Các thay đổi trên đều có thể ảnh hưởng hợp đồng giữa provider và consumer; nên có test tích hợp và lộ trình tương thích.

## 8. Ma trận kiểm thử hợp đồng

Ví dụ API yêu cầu `If-Match` cho cập nhật `PATCH /v1/reservations/{id}` và chỉ cho phép xác nhận từ `reserved`.

| ID | Điều kiện trước test | Request | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| COND-01 | `reserved`, ETag `"v7"` | `PATCH` xác nhận + `If-Match: "v7"` | `200`/`204` theo hợp đồng, trạng thái thành `confirmed` đúng một lần |
| COND-02 | Tài nguyên đã đổi thành ETag `"v8"` | `PATCH` xác nhận + `If-Match: "v7"` | **`412`**, không áp dụng cập nhật mới |
| COND-03 | `cancelled`, ETag `"v8"` | `PATCH` xác nhận + `If-Match: "v8"` | **`409`**, mã `RESERVATION_ALREADY_CANCELLED` |
| COND-04 | Endpoint bắt buộc precondition | `PATCH` không có `If-Match` | **`428`** theo hợp đồng |
| COND-05 | `reserved`, ETag `"v7"` | `GET` + `If-None-Match: "v7"` | **`304`**, không gửi representation body |
| COND-06 | URI cấu hình đã tồn tại | `PUT` + `If-None-Match: *` | **`412`**, không ghi đè |
| COND-07 | ID `externalOrderId` trùng bản ghi khác | `POST` tạo đơn, không gửi HTTP precondition | Có thể **`409`** theo quy tắc uniqueness đã công bố |
| COND-08 | Strong ETag `"v7"` hiện tại | `PATCH` + `If-Match: W/"v7"` | Strong comparison không khớp; **`412`** trong luồng kiểm tra thông thường |
| COND-09 | Client chỉ có quyền ở tenant A | Request cập nhật URI tenant B, dù ETag trùng | Bị từ chối theo chính sách quyền; không được cập nhật/lộ trạng thái tenant B |
| COND-10 | Hai request cạnh tranh cùng snapshot `"v7"` | Cùng lúc `PATCH` hai thay đổi khác nhau, `If-Match: "v7"` | Không có lost update; tối đa một thay đổi giành version cũ trong mô hình kiểm tra nguyên tử |
| COND-11 | Một client gửi body sai schema và ETag cũ | `PATCH` payload sai + `If-Match` cũ | Phản hồi theo quy tắc đánh giá request/condition đã công bố và chuẩn HTTP; không làm biến đổi tài nguyên |
| COND-12 | Server commit, client không nhận được response | Gửi lại theo chính sách idempotency/precondition | Không tạo tác dụng phụ ngoài ý định; có cách xác định kết quả cuối |

Trong kiểm thử, phải xác nhận **trạng thái trước–sau, ETag mới, số side effect và log/trace** — không chỉ so HTTP status. Đối với COND-10, cần test cạnh tranh thực sự, không chỉ gọi tuần tự, vì lỗi atomicity có thể chỉ xuất hiện khi hai request cùng vượt qua bước kiểm tra.

### 8.1. Mẫu tiêu chí chấp nhận theo Given–When–Then

```text
AC-409:
Given  bản giữ hàng res_8472 đang cancelled và ETag hiện tại là "v8"
When   client đủ quyền gửi PATCH status=confirmed, If-Match: "v8"
Then   nhận 409 với code RESERVATION_ALREADY_CANCELLED
And    trạng thái vẫn cancelled; không phát event xác nhận

AC-412:
Given  bản giữ hàng res_8472 hiện tại có ETag "v8"
When   client đủ quyền gửi PATCH status=confirmed, If-Match: "v7"
Then   nhận 412 với code ETAG_MISMATCH
And    request này không thay đổi tài nguyên, không phát event xác nhận
```

Các mã lỗi, ID và trạng thái trên là **quy ước của API ví dụ**. Để nghiệm thu thực tế, ghi rõ phiên bản hợp đồng, môi trường, cách chuẩn bị dữ liệu, ai xác nhận và bằng chứng kiểm thử.

## 9. Tự thực hành: chọn status và hành động tiếp theo

Hãy đọc từng tình huống, quyết định **`409`, `412` hay một mã khác** và giải thích.

**Tình huống A — ETag thay đổi.** Client đọc `ETag: "doc-v2"`, sau đó gửi `PUT` với `If-Match: "doc-v2"`; server đã có `"doc-v3"`.  
**Đáp án:** Thông thường **`412`** vì `If-Match` sai. Client cần đọc lại tài liệu, so sánh và chỉ cập nhật sau khi giải quyết thay đổi.

**Tình huống B — Kho hết hàng nhưng không có precondition.** Client gửi `POST` tạo giữ hàng, kho hiện không đủ tồn, hợp đồng chọn biểu diễn xung đột tồn kho.  
**Đáp án:** **`409`** theo hợp đồng ví dụ; trả mã nghiệp vụ như `INSUFFICIENT_STOCK`. Không gọi `412` chỉ vì số tồn không đáp ứng kỳ vọng.

**Tình huống C — Bản giữ hàng đã hủy, ETag vẫn đúng.** Client yêu cầu xác nhận với `If-Match` phù hợp.  
**Đáp án:** **`409`** nếu chuyển `cancelled → confirmed` bị cấm. Conditional request đạt không có nghĩa hành động nghiệp vụ hợp lệ.

**Tình huống D — API bắt buộc cập nhật có điều kiện nhưng client không gửi header.**  
**Đáp án:** **`428 Precondition Required`** theo hợp đồng; hướng dẫn lấy ETag trước khi cập nhật. Không dùng `412` để báo “thiếu điều kiện”.

**Tình huống E — Đọc có điều kiện và representation chưa thay đổi.** Client gửi `GET` với `If-None-Match` đang khớp.  
**Đáp án:** **`304 Not Modified`**; không phải `412`.

**Tình huống F — Client tạo tài nguyên tại URI được chỉ định với `If-None-Match: *` nhưng URI đã có representation.**  
**Đáp án:** **`412`** vì điều kiện “chưa tồn tại” không còn đúng. Nó khác với một `POST` xung đột mã nghiệp vụ được xử lý bằng `409`.

**Tình huống G — Header không gửi, JSON chứa `expectedVersion` cũ.** API định nghĩa so phiên bản ở cấp ứng dụng.  
**Đáp án:** Không tự gọi là `412`. Có thể dùng **`409`** hoặc mã khác theo hợp đồng, vì đây không phải một HTTP conditional request header chuẩn. Nên cân nhắc chuyển sang `If-Match` để tận dụng ngữ nghĩa chuẩn.

**Tình huống H — Client nhận `412` rồi lập tức thay `If-Match` bằng giá trị mới và gửi lại cùng body mà không đọc dữ liệu.**  
**Đáp án:** **Không an toàn**. Client cần hiểu bản mới để tránh ghi đè thay đổi và kiểm tra lại quy tắc nghiệp vụ. Bỏ qua bước này có thể chuyển một lỗi `412` thành `409` hoặc một cập nhật hợp lệ về HTTP nhưng sai về nghiệp vụ.

## 10. Checklist thiết kế và tích hợp

Trước khi công bố hợp đồng API xử lý concurrency, hãy kiểm tra:

1. **Xác định nguồn xung đột:** do HTTP precondition không đạt hay do quy tắc trạng thái của tài nguyên?
2. **Chọn status nhất quán:** `412` cho conditional request thất bại, `409` cho xung đột trạng thái phù hợp, `428` cho điều kiện bắt buộc bị thiếu, `304` cho đọc có điều kiện không thay đổi.
3. **Mô tả metadata:** API có trả strong ETag và hỗ trợ `If-Match`/`If-None-Match` đúng quy tắc HTTP không?
4. **Thiết kế schema lỗi:** `application/problem+json`, `type`/`code`, mô tả và cách xử lý có ổn định, không lộ dữ liệu không?
5. **Bảo vệ dữ liệu đồng thời:** kiểm tra validator và cập nhật có nguyên tử hay chỉ “đọc trước, ghi sau”?
6. **Phân quyền và tenant:** caller có được nhìn thấy trạng thái hiện tại, ETag hoặc sự tồn tại của tài nguyên không?
7. **Hành vi consumer:** có luồng đọc lại/giải quyết xung đột sau `412` và luồng xử lý trạng thái nghiệp vụ sau `409` không?
8. **Retry và timeout:** có phân biệt lỗi điều kiện với lỗi mạng? Có cơ chế idempotency/đối soát cho thao tác có side effect không?
9. **Hiệu năng:** có đo tỷ lệ `409`/`412` theo nguyên nhân để nhận diện hotspot và cạnh tranh đồng thời không?
10. **Tương thích:** thay đổi yêu cầu `If-Match`, mã status, body lỗi hoặc ETag có kế hoạch nâng cấp consumer và kiểm thử hợp đồng không?

## Ghi nhớ

**`409 Conflict`** mô tả **xung đột với trạng thái hiện tại của tài nguyên**, thường xuất hiện khi hành động nghiệp vụ không thể thực hiện theo quy tắc đã thỏa thuận. **`412 Precondition Failed`** mô tả **một điều kiện HTTP do client gửi không đạt**, điển hình là `If-Match` không khớp ETag mới.

Một cập nhật đồng thời có thể gặp **`412` trước**, rồi gặp **`409` sau khi client đọc lại** nếu trạng thái hiện tại không cho phép thao tác nữa. Để xử lý đúng, provider cần ETag/precondition được triển khai nguyên tử và mã lỗi nghiệp vụ rõ ràng; consumer phải đọc lại, so sánh và quyết định thay vì retry mù. Đó là cách dùng **HTTP status cùng metadata phản hồi** để xây hợp đồng API tin cậy, bảo mật, có thể đo lường và tương thích khi nhiều hệ thống cùng làm việc trên một tài nguyên.
