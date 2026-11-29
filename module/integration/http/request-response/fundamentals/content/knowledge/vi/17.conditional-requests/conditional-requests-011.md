# Thứ tự đánh giá khi có nhiều điều kiện trong cùng yêu cầu

Một HTTP request có thể đồng thời mang `If-Match`, `If-Unmodified-Since`, `If-None-Match`, `If-Modified-Since` và `If-Range`. Origin server có được kiểm tra tất cả các field rồi chọn một kết quả bất kỳ không? **Không.** HTTP định nghĩa **thứ tự đánh giá precondition** để những client, cache và server độc lập có thể hiểu nhất quán một request.

Ví dụ, một request `GET` gửi cả `If-None-Match` và `If-Modified-Since`. Nếu ETag cho biết biểu diễn đã thay đổi nhưng mốc thời gian chưa phản ánh thay đổi đó, **kết quả của ETag được dùng**; server phải bỏ qua `If-Modified-Since`. Với một request `PUT` gửi `If-Match` lẫn `If-Unmodified-Since`, **`If-Match` được đánh giá trước và điều kiện ngày bị bỏ qua**.

Có một điểm còn dễ nhầm hơn: **`If-Match` và `If-None-Match` không loại trừ nhau hoàn toàn**. Nếu request chứa cả hai và `If-Match` **thỏa**, server vẫn xét `If-None-Match` ở bước tiếp theo. Nếu `If-Match` **thất bại**, quá trình thường dừng với `412 Precondition Failed`; không được dùng kết quả của `If-None-Match` để “cứu” yêu cầu.

Bài học thuộc chương **Yêu cầu có điều kiện** của nội dung HTTP request–response fundamentals. Ta sẽ đi từ URI, method, HTTP fields, status, body đến cache, byte range và các phiên bản HTTP/1.1–HTTP/3, rồi thực hành đọc trace và xử lý request trong ứng dụng Java.

## 1. Mục tiêu và các khái niệm cần phân biệt

Sau bài này, bạn có thể:

1. Giải thích **khi nào** server được bắt đầu đánh giá precondition, kể cả các request sẽ bị từ chối vì lý do khác.
2. Thuộc **thứ tự RFC 9110 §13.2.2** nhưng hiểu rõ điều kiện bị bỏ qua, điều kiện được xét tiếp và điều kiện khiến xử lý dừng.
3. Phân tích request có đồng thời **hai hoặc nhiều** field, dự đoán đúng `200`, `204`, `206`, `304`, `412` hay status khác trong bối cảnh cụ thể.
4. Phân biệt **strong** và **weak ETag comparison**, cũng như validator bằng thời gian và điều kiện byte range.
5. Hiểu vì sao kiểm tra precondition khi ghi phải gắn với **cập nhật dữ liệu nguyên tử/nhất quán**.
6. Thử nghiệm bằng `curl` và Java HttpClient, đồng thời tránh các lỗi thường gặp ở cache, proxy và content negotiation.

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Target resource** | Tài nguyên được request target/URI xác định |
| **Selected representation** | Biểu diễn được chọn cho request, có thể phụ thuộc `Accept`, `Accept-Language`, `Accept-Encoding` |
| **Validator** | ETag hoặc thời điểm sửa đổi giúp kiểm chứng biểu diễn |
| **Precondition** | Điều kiện trong request mà server đánh giá trước khi thực hiện thao tác |
| **Strong comparison** | So ETag yêu cầu **cả hai tag mạnh** và opaque value giống hệt |
| **Weak comparison** | So ETag cho phép một/hai tag có tiền tố `W/` khi opaque value giống hệt |
| **Stored response** | Response mà cache đã lưu cùng representation data và metadata |

**Đừng nhầm precondition với kiểm tra quyền.** Dù ETag khớp, client vẫn phải được xác thực/ủy quyền; JSON vẫn phải hợp lệ; backend vẫn phải đáp ứng các ràng buộc nghiệp vụ.

## 2. Tổng quan năm field điều kiện quan trọng

| Request field | Dùng để hỏi điều gì? | Kiểu so sánh | Tình huống phổ biến |
| --- | --- | --- | --- |
| `If-Match` | Biểu diễn hiện tại **còn khớp** validator tôi biết không? | **Strong ETag** hoặc `*` kiểm tra tồn tại | `PUT`/`PATCH` tránh lost update |
| `If-Unmodified-Since` | Biểu diễn hiện tại **chưa bị sửa sau** mốc này chứ? | HTTP-date | Cập nhật khi chỉ có mốc thời gian |
| `If-None-Match` | Biểu diễn hiện tại **không khớp** các tag đã biết chứ? | **Weak ETag** hoặc `*` | Conditional `GET`; tạo-if-absent |
| `If-Modified-Since` | Biểu diễn **đã sửa sau** mốc này chưa? | HTTP-date | Conditional `GET`/`HEAD` nhận `304` nếu không đổi |
| `If-Range` | Có thể áp dụng `Range` trên **đúng phiên bản** không? | Strong validator phù hợp | Tải tiếp byte range |

Một vài response fields có tên gần giống nhưng **không phải precondition**:

- `ETag` do origin gửi là **response validator**; client đưa nó vào `If-Match` hoặc `If-None-Match` ở request khác.
- `Last-Modified` là metadata về thời điểm sửa biểu diễn; `Date` là thời điểm phát sinh message, **không phải** field điều kiện.
- `Range` chỉ định phạm vi dữ liệu muốn nhận. Bản thân `Range` không phải yêu cầu “chỉ cập nhật khi phiên bản còn mới”.

## 3. Bước số không: đánh giá request thông thường trước precondition

Theo RFC 9110, recipient phải tiến hành **các kiểm tra thông thường** trước khi đánh giá precondition, và chỉ đánh giá precondition **ngay trước khi thực hiện hành động liên quan đến method**. Nếu request không điều kiện vốn sẽ trả một status **khác `2xx` hoặc `412`**, origin **phải bỏ qua các precondition** theo quy tắc RFC 9110.

Đây là điểm quan trọng khi debug:

```http
PUT /private/guides/7 HTTP/1.1
Host: api.example.test
If-Match: "old-v1"
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Giả sử client **không có quyền sửa tài nguyên**. Nếu xử lý request bình thường dẫn tới `403 Forbidden`, việc gửi ETag cũ không bắt buộc server trả `412`; server **không được dùng precondition để vượt qua kiểm tra quyền**.

| Kết quả nếu bỏ precondition | Cách hiểu |
| --- | --- |
| Request hợp lệ, được phép và có thể thành công `2xx` | Tiến hành đánh giá các precondition theo thứ tự |
| Request vốn bị từ chối với `401`/`403` | Không thay lỗi xác thực/ủy quyền bằng kết quả ETag tùy tiện |
| Target không tìm thấy và response thông thường là `404` | Không tự ép thành `412` chỉ vì có `If-Match: *` |
| Request có vấn đề media type/syntax, response thông thường là `400`/`415` | Xử lý lỗi thông thường theo HTTP semantics |
| Chính sách origin yêu cầu precondition nhưng request không đáp ứng | Có thể dùng `428 Precondition Required` theo RFC 6585; **không phải một nhánh so validator trong thuật toán RFC 9110** |

**Điều kiện tiên quyết không phải phương pháp dò tài nguyên không được phép truy cập.** Một server đúng chuẩn cũng cần tránh tiết lộ state hoặc validator qua khác biệt status trước khi kiểm tra quyền.

## 4. Thứ tự chính thức: bảng đọc nhanh RFC 9110 §13.2.2

Sau khi vượt qua các kiểm tra cần thiết, đọc theo đúng thứ tự sau:

| Bước | Khi nào xét? | Nếu điều kiện **thỏa** | Nếu điều kiện **không thỏa** |
| --- | --- | --- | --- |
| **1. `If-Match`** | Recipient là **origin server** và field hiện diện | Chuyển đến bước 3 | Thường **`412 Precondition Failed`**; có ngoại lệ khi tác động yêu cầu đã được áp dụng |
| **2. `If-Unmodified-Since`** | Origin server, **không có `If-Match`**, và field hiện diện/áp dụng được | Chuyển bước 3 | Thường **`412`**, với ngoại lệ cùng loại |
| **3. `If-None-Match`** | Field hiện diện và áp dụng được | Chuyển bước 5 | Nếu `GET`/`HEAD`: **`304 Not Modified`**; method khác: **`412`** |
| **4. `If-Modified-Since`** | Method `GET`/`HEAD`, **không có `If-None-Match`**, field hiện diện/áp dụng được | Chuyển bước 5 | **`304 Not Modified`** |
| **5. `If-Range` với `Range`** | `GET` có `Range` và `If-Range` áp dụng được | Xử lý `Range` | **Bỏ qua `Range`**, xử lý `GET` thông thường |
| **6. Kết thúc** | Các điều kiện liên quan đã thỏa hoặc bị bỏ qua đúng quy tắc | Tiếp tục xử lý method, content/range và trả status thích hợp | — |

Hai bước 1 và 2 được RFC diễn đạt theo trường hợp **recipient là origin server**. Cache/intermediary cần phân biệt vai trò của mình, thực hiện caching và forwarding theo chuẩn thay vì tùy tiện đóng vai origin để thực hiện cập nhật.

### 4.1. “Chuyển đến bước 3” không có nghĩa bỏ qua If-None-Match

Nếu `If-Match` **có mặt** thì bước 2 (`If-Unmodified-Since`) không được áp dụng. **Nhưng bước 3 (`If-None-Match`) vẫn có thể được đánh giá** nếu field đó hiện diện.

Tương tự, khi `If-None-Match` hiện diện thì bước 4 (`If-Modified-Since`) bị bỏ qua. Điều đó **không** có nghĩa bước 1 hoặc bước 2 không thể được xét trước.

### 4.2. Lưu đồ đánh giá

```mermaid
flowchart TD
    A["Nhận request và kiểm tra xử lý thông thường"] --> B{"Nếu không có precondition, status có thuộc 2xx hoặc 412?"}
    B -->|"Không"| C["Bỏ qua precondition, dùng kết quả thông thường"]
    B -->|"Có"| D{"Origin có If-Match?"}
    D -->|"Có"| E{"Strong comparison thỏa?"}
    E -->|"Không"| F["412 (hoặc ngoại lệ đã áp dụng)"]
    E -->|"Có"| G{"Có If-None-Match?"}
    D -->|"Không"| H{"Origin có If-Unmodified-Since áp dụng được?"}
    H -->|"Có"| I{"Chưa sửa sau mốc?"}
    I -->|"Không"| F
    I -->|"Có"| G
    H -->|"Không"| G
    G -->|"Có"| J{"If-None-Match thỏa?"}
    J -->|"Không"| K{"Method GET hoặc HEAD?"}
    K -->|"Có"| L["304 Not Modified"]
    K -->|"Không"| F
    J -->|"Có"| M{"GET/HEAD có If-Modified-Since và không có If-None-Match?"}
    G -->|"Không"| M
    M -->|"Có"| N{"Đã sửa sau mốc?"}
    N -->|"Không"| L
    N -->|"Có"| O{"GET có Range + If-Range?"}
    M -->|"Không"| O
    O -->|"Có"| P{"If-Range phù hợp?"}
    P -->|"Có"| Q["Xử lý Range: có thể 206 hoặc 416"]
    P -->|"Không"| R["Bỏ qua Range; xử lý GET đầy đủ"]
    O -->|"Không"| S["Xử lý method thông thường"]
```

Sơ đồ giản lược các điều kiện field không hợp lệ, trường hợp cache và các nhánh HTTP khác. **Luật gốc là bảng/thứ tự RFC 9110**, không phải cách sắp xếp node trong sơ đồ.

## 5. Bước 1: If-Match được xét trước — strong comparison

`If-Match` cho phép client yêu cầu origin chỉ thực hiện thao tác khi **selected representation hiện tại khớp mạnh** một validator đã biết.

Ví dụ một lần đọc:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-v3"
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Body `{"id":7,"title":"HTTP"}` gồm **23 byte ASCII**. Client lưu ETag **nguyên dạng**, kể cả dấu nháy kép.

### 5.1. Request có If-Match cùng If-Unmodified-Since

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 10:30:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Giả sử current ETag là `"guide-7-v4"`. Dù mốc ngày trông có vẻ cho phép ghi, `If-Match` **không khớp mạnh**. Origin thường trả:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**Không được** bỏ qua If-Match rồi so ngày, vì **If-Unmodified-Since bị bỏ qua khi If-Match hiện diện**. Điều kiện mạnh có mức ưu tiên cao hơn.

### 5.2. Nếu If-Match thỏa thì sao?

Nếu current ETag là `"guide-7-v3"`, bước 1 thỏa; origin tiếp tục đến **bước 3**, không xét `If-Unmodified-Since`. Nếu request không có `If-None-Match`, sau đó có thể xử lý `PUT` thông thường.

Một response thành công thường gặp:

```http
HTTP/1.1 204 No Content

```

`204` **không có response content**; HTTP/1.1 không gửi `Content-Length` trong response `204`. Nếu API trả `200` cùng body thay thế, phải đọc và kiểm tra framing/content theo response thực tế.

### 5.3. Strong và weak ETag

| Current ETag | Tag trong `If-Match` | Strong comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Khớp** |
| `"v3"` | `"v4"` | Không khớp |
| `W/"v3"` | `"v3"` | Không khớp |
| `"v3"` | `W/"v3"` | Không khớp |
| `W/"v3"` | `W/"v3"` | Không khớp |
| `"V3"` | `"v3"` | Không khớp |

Strong comparison yêu cầu **cả hai tag đều mạnh** và opaque value giống hệt, có phân biệt hoa/thường. **Không tự bỏ `W/`** để nâng cấp một weak validator.

Với `If-Match: "v2", "v3"`, **một** tag khớp mạnh là đủ. Với `If-Match: *`, điều kiện kiểm tra **có biểu diễn hiện tại**, không bảo vệ đúng một phiên bản cụ thể.

## 6. Bước 2: If-Unmodified-Since chỉ được dùng khi không có If-Match

Client đôi khi không có ETag nhưng nhận `Last-Modified` từ origin:

```http
HTTP/1.1 200 OK
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Client gửi request cập nhật:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Giả sử current Last-Modified là `10:04:00 GMT`: biểu diễn đã thay đổi **sau** mốc client biết, nên precondition **không thỏa**; response thường là **`412`**.

| Current Last-Modified | If-Unmodified-Since | Điều kiện |
| --- | --- | --- |
| `09:59:00 GMT` | `10:00:00 GMT` | **Thỏa** |
| `10:00:00 GMT` | `10:00:00 GMT` | **Thỏa** (bằng mốc) |
| `10:00:01 GMT` | `10:00:00 GMT` | **Không thỏa** |
| `10:04:00 GMT` | `10:00:00 GMT` | **Không thỏa** |

Nhớ quy tắc đơn giản: **chưa sửa sau mốc** nghĩa là thời điểm cuối **sớm hơn hoặc bằng mốc request**. Bảng giả định field hợp lệ và tình trạng tài nguyên cho phép đánh giá precondition.

### 6.1. Giới hạn của validator thời gian

HTTP-date dùng độ phân giải **một giây**. Hai thay đổi vào `10:00:00.100` và `10:00:00.800` có thể cùng được phát dưới:

```http
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
```

Nếu chỉ so mốc giây bị làm tròn, origin có thể **không phát hiện phiên bản đã đổi**. Đồng hồ các node lệch nhau hoặc metadata không đồng bộ làm rủi ro tăng lên. Khi cần chống lost update có độ chính xác cao, **strong ETag + If-Match** thường thích hợp hơn.

### 6.2. Trường hợp field thời gian không hợp lệ

```http
If-Unmodified-Since: yesterday
```

`yesterday` không phải HTTP-date hợp lệ; origin **bỏ qua field** theo quy tắc. Không coi nó là timestamp yêu cầu từ chối và không tự động biến thành `412`. Nếu API bắt buộc precondition, chính sách cần được thiết kế độc lập với việc field HTTP không hợp lệ.

**Quan trọng:** `If-Match` có mặt thì `If-Unmodified-Since` bị bỏ qua, **kể cả khi `If-Match` thỏa**. Không áp dụng đồng thời cả hai như hai phép so độc lập.

## 7. Bước 3: If-None-Match và kết quả 304 hay 412 tùy method

`If-None-Match` yêu cầu selected representation **không khớp** danh sách entity tags theo **weak comparison**.

```http
If-None-Match: "guide-7-v3"
```

Weak comparison chỉ cần phần opaque tag giống nhau, dù có tiền tố `W/`:

| Current ETag | Tag trong If-None-Match | Weak comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Khớp** |
| `W/"v3"` | `"v3"` | **Khớp** |
| `"v3"` | `W/"v3"` | **Khớp** |
| `W/"v3"` | `W/"v3"` | **Khớp** |
| `"v4"` | `"v3"` | Không khớp |
| `"V3"` | `"v3"` | Không khớp |

Nếu **ít nhất một** entity tag trong danh sách khớp, điều kiện “none match” **không thỏa**.

### 7.1. Cùng validator, khác method thì khác status

**GET** với ETag đã lưu:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"

```

Nếu current ETag vẫn `"guide-7-v3"` và request phù hợp, origin thường trả:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-7-v3"

```

**`304` không mang response content**; cache/client dùng lại representation phù hợp đã lưu.

Nhưng một **PUT** với điều kiện “none match” không thỏa:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

thường nhận **`412 Precondition Failed`**, không phải `304`. `304` thuộc conditional `GET`/`HEAD`.

### 7.2. Ký hiệu sao không phải ETag literal

- `If-None-Match: *` **thỏa** khi **không có biểu diễn hiện tại**. Hữu ích với `PUT` tạo tài nguyên mà không ghi đè bản đã có.
- `If-Match: *` **thỏa** khi **có biểu diễn hiện tại**. Nó không ràng buộc một phiên bản nhất định.

Đừng nhầm `*` với chuỗi literal `"*"` trong một ETag. Khi target không tồn tại, response bình thường có thể là `404` hoặc một status khác; bước kiểm tra request thông thường vẫn có ưu tiên như phần 3.

## 8. Bước 4: If-Modified-Since bị bỏ qua khi có If-None-Match

Ví dụ server đã từng trả:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 10:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
ETag: "guide-7-v3"
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Client sau đó gửi:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

**Quy tắc:** Khi `If-None-Match` hiện diện, bên nhận **phải bỏ qua `If-Modified-Since`**. Điều kiện ngày không được dùng để đổi kết quả từ ETag.

### 8.1. Hai kịch bản có thể gây nhầm

| Current ETag | Current Last-Modified | Client gửi | Kết quả trên `GET` |
| --- | --- | --- | --- |
| `"guide-7-v3"` | `10:00:00 GMT` | INM v3 + IMS 09:00 | **`304`** do `If-None-Match` khớp; IMS bị bỏ qua |
| `"guide-7-v4"` | `10:00:00 GMT` | INM v3 + IMS 10:00 | **Không được trả `304` chỉ vì IMS**; ETag không khớp nên `GET` xử lý thông thường, có thể `200` |

Trong bảng, INM = `If-None-Match` và IMS = `If-Modified-Since`.

Kịch bản thứ hai có thể xảy ra khi nội dung đổi nhiều lần trong cùng một giây, khiến mốc `Last-Modified` trùng. Đó là lý do ưu tiên ETag có ý nghĩa thực tế, không phải thứ tự tùy ý.

### 8.2. Nếu chỉ có If-Modified-Since

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

Với current Last-Modified **sớm hơn hoặc bằng** mốc và các điều kiện thích hợp, kết quả thường là **`304`**. Nếu current Last-Modified **sau** mốc, request được xử lý như `GET` thông thường, có thể trả **`200` và content mới**.

`If-Modified-Since` chỉ được dùng cho `GET`/`HEAD` khi phù hợp, không dùng làm điều kiện của `PUT`. Giá trị không phải HTTP-date hợp lệ phải bị bỏ qua theo quy tắc.

## 9. Trường hợp khó: có cả If-Match và If-None-Match

Nhiều hướng dẫn nói “If-Match ưu tiên hơn If-None-Match” khiến người học hiểu nhầm thành **có If-Match thì không bao giờ xét If-None-Match**. **Điều đó sai.**

Thực tế:

1. Origin xét `If-Match` trước.
2. **Nếu thất bại**, kết quả thường là **`412`**, không xét tiếp các điều kiện còn lại.
3. **Nếu thỏa**, origin chuyển đến bước 3 và **xét `If-None-Match` nếu field có mặt**.

### 9.1. GET có hai điều kiện cùng nói đến một ETag

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-None-Match: "guide-7-v3"

```

Giả sử current strong ETag = `"guide-7-v3"`:

- `If-Match` **khớp mạnh** → đi tiếp.
- `If-None-Match` dùng weak comparison và **khớp** → điều kiện “không khớp” **không thỏa**.
- Vì method là `GET`, response thường là **`304 Not Modified`**, không có content.

Nếu current strong ETag = `"guide-7-v4"`:

- `If-Match: "guide-7-v3"` **thất bại** ngay ở bước 1.
- Response thường là **`412 Precondition Failed`**; **không** được chuyển đến `If-None-Match` chỉ vì nó có thể thỏa.

### 9.2. PUT có cùng hai điều kiện

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-None-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Với current strong ETag = `"guide-7-v3"`:

1. `If-Match` thỏa.
2. `If-None-Match` không thỏa vì tag khớp.
3. Method là `PUT`, nên thường trả **`412`** và không thực hiện cập nhật.

Hai điều kiện này **không mâu thuẫn ở mức cú pháp**, nhưng với cùng tag cụ thể, chúng có thể khiến request không bao giờ đạt được mục tiêu nghiệp vụ. **Không chủ động gửi cả hai chỉ để “tăng an toàn”.** Chọn field đúng với ý định: `If-Match` để sửa đúng phiên bản, `If-None-Match: *` để chỉ tạo khi chưa có.

### 9.3. Bảng chân trị cho cùng một strong tag

Giả sử cả hai field đều chứa `"v3"`:

| Current ETag | `If-Match` bước 1 | `If-None-Match` bước 3 | `GET` thường trả | `PUT` thường trả |
| --- | --- | --- | --- | --- |
| `"v3"` | **Thỏa** | **Không thỏa** | **`304`** | **`412`** |
| `"v4"` | **Không thỏa** | **Không xét** | **`412`** | **`412`** |

Bảng giả định target và request vốn đủ điều kiện xử lý, không có lỗi xác thực hay trạng thái khác chi phối.

## 10. Bước 5: If-Range được xét sau các điều kiện khác

`Range` và `If-Range` giải quyết một bài toán khác: **chỉ lấy một phần representation nếu vẫn là phiên bản client đã biết**.

Giả sử tài nguyên `/files/demo.txt` có **10 byte ASCII**:

```text
HelloWorld
```

Client muốn lấy 5 byte đầu:

```http
GET /files/demo.txt HTTP/1.1
Host: files.example.test
Range: bytes=0-4
If-Range: "file-v3"

```

Giả sử `"file-v3"` là **strong ETag** hợp lệ và current selected representation vẫn tương ứng:

```http
HTTP/1.1 206 Partial Content
Content-Type: text/plain
ETag: "file-v3"
Content-Range: bytes 0-4/10
Content-Length: 5

Hello
```

`Hello` dài **5 byte**, trong một representation đầy đủ dài **10 byte**. Nếu `If-Range` **không khớp**, origin **bỏ qua `Range`** và xử lý `GET` đầy đủ, thường trả:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
ETag: "file-v4"
Content-Length: 10

HelloWorld
```

**Không trả `412` chỉ vì `If-Range` không khớp.** Range bị bỏ qua để tránh client ghép byte của hai phiên bản khác nhau. Nếu range hợp lệ nhưng không thỏa mãn phạm vi dữ liệu, có thể gặp `416 Range Not Satisfiable` theo quy tắc `Range`.

### 10.1. Nếu còn If-Match hoặc If-None-Match?

```http
GET /files/demo.txt HTTP/1.1
Host: files.example.test
If-Match: "old-file"
Range: bytes=0-4
If-Range: "file-v3"

```

Nếu current ETag khác `"old-file"`, `If-Match` thất bại **trước** khi xét `If-Range`. Kết quả thường là **`412`**; không trả `206` chỉ vì `If-Range` có thể khớp.

Nếu các precondition trước đó dẫn tới **`304`**, quá trình cũng dừng; không lấy byte range rồi gửi `206` thay cho `304`.

**Lưu ý:** Client **không được dùng weak ETag (`W/"..."`) trong `If-Range`**. Nếu sử dụng HTTP-date, client chỉ được dùng khi có cơ sở coi validator ngày ấy là **strong** theo RFC. Khi chưa có cơ sở, dùng strong ETag thích hợp hoặc tải lại toàn bộ.

## 11. Conditional HEAD, body rỗng và status code

`HEAD` giống `GET` về ngữ nghĩa yêu cầu metadata nhưng response **không có content**. Nó có thể được đánh giá với `If-None-Match` hoặc `If-Modified-Since`; một precondition không thỏa có thể dẫn tới `304`.

Những response sau **không tương đương**:

| Status / tình huống | Có response content không? | Ý nghĩa |
| --- | --- | --- |
| **`304 Not Modified`** | **Không** | Conditional `GET`/`HEAD` không cần chuyển lại representation; cache có thể dùng bản phù hợp |
| **`204 No Content`** | **Không** | Thao tác thành công nhưng không gửi content |
| **`200 OK` với `Content-Length: 0`** | Body **0 byte** | Một response `200` thông thường có độ dài content bằng 0 |
| **`412 Precondition Failed`** | Có thể có hoặc không | Precondition thất bại; response có thể giải thích lỗi |
| **`428 Precondition Required`** | Có thể có hoặc không | API yêu cầu conditional request theo chính sách |
| **`206 Partial Content`** | Thường có một phần representation | Trả nội dung theo `Range` khi thích hợp |

Một `304` có thể mang một số fields liên quan metadata, nhưng **không có response body**. Nếu `Content-Length` xuất hiện ở `304` trong trường hợp RFC cho phép, nó mô tả độ dài của content trong response `200 GET` tương ứng, **không phải số byte body được chuyển trong `304`**.

**Đừng lấy “không thấy JSON” làm dấu hiệu đủ để kết luận status là `304` hay `412`.** Hãy đọc status line hoặc `:status` cùng các fields và framing thực tế.

## 12. 412, 428, 409 và các lỗi trước precondition

| Status | Khi nào thường thấy? | Điều không được suy ra |
| --- | --- | --- |
| **`412 Precondition Failed`** | Một điều kiện được đánh giá nhưng không thỏa | Không tự chứng minh client thiếu quyền hay body sai |
| **`428 Precondition Required`** | Origin yêu cầu precondition theo chính sách nhưng request chưa đáp ứng | Không tự chứng minh validator đã stale |
| **`409 Conflict`** | Xung đột nghiệp vụ/trạng thái tài nguyên | Không đồng nghĩa `If-Match` đã thất bại |
| **`401/403`** | Xác thực/ủy quyền không đạt | Không được đổi thành `412` chỉ vì ETag sai |
| **`404 Not Found`** | Tài nguyên không tìm thấy/không muốn tiết lộ | Không phải mọi request `If-Match: *` đều bắt buộc ra `412` |
| **`400/415`** | Request syntax/media type có vấn đề | Không tự sửa lỗi bằng cách đổi validator |
| **Lỗi mạng/timeout** | Không nhận được response HTTP hoàn chỉnh | Không kết luận thao tác chắc chắn chưa xảy ra |

**`428` không phải một bước trong phép so thứ tự ở phần 4.** Nó phản ánh **chính sách origin** bắt client gửi request có điều kiện. RFC 6585 cũng quy định **response `428` MUST NOT được lưu vào cache**, bất kể có hay không có chỉ dẫn cache khác.

### 12.1. Ví dụ 428 khi thiếu precondition

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Nếu API bắt buộc strong `If-Match`, nó có thể trả:

```http
HTTP/1.1 428 Precondition Required
Cache-Control: no-store
Content-Length: 0

```

Lời giải là **lấy validator** và gửi request phù hợp theo API contract, không đổi URL theo cơ chế redirect.

### 12.2. Ví dụ 409 dù ETag đã khớp

Client gửi `PUT` với `If-Match` hợp lệ, nhưng API không cho phép chuyển tài liệu từ `published` về `draft`. Nếu đó là xung đột trạng thái nghiệp vụ, server có thể trả **`409 Conflict`** theo hợp đồng API, mặc dù precondition ETag đã thỏa.

**Không gộp tất cả lỗi khi ghi thành `412`.** HTTP precondition chỉ là một lớp điều kiện; nghiệp vụ và bảo mật là các lớp khác.

## 13. Cache, proxy và việc chọn selected representation

### 13.1. Cùng URI chưa chắc là cùng representation

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

Server có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
ETag: "manual-json-vi-v3"
Content-Length: 16

{"title":"HTTP"}
```

Một request `Accept-Language: en` hoặc `Accept: text/html` có thể chọn representation khác với ETag khác. Origin đánh giá precondition trên **selected representation thích hợp**, không tùy tiện lấy ETag từ một biến thể khác.

`Vary` là metadata cho cache biết các request fields liên quan đến **việc lựa chọn stored response**. Nó không thay thế phép so ETag nhưng rất quan trọng khi cache có nhiều bản cùng URI.

### 13.2. Cache có thể đứng giữa client và origin

Client gửi `GET` kèm `If-None-Match` tới cache. Cache có thể dùng một stored response fresh, hoặc chuyển conditional request tới origin để revalidate theo RFC 9111. Khi origin trả `304`, cache có thể cập nhật stored response và phục vụ content đã lưu hợp lệ.

Nhưng cache/intermediary **không được tùy tiện đóng vai origin** để đánh giá `If-Match`/`If-Unmodified-Since` của request ghi như thể nó có trạng thái nguồn. Hãy phân biệt **HTTP semantics của origin**, **caching** và **forwarding**.

### 13.3. ETag strong/weak và content coding

Một representation gzip và một representation identity có thể có **byte representation data khác nhau**. Server phải quản lý strong validator phù hợp; không được coi hai chuỗi byte khác nhau là strong-equal chỉ vì chúng giải nén thành cùng JSON.

Với cache, `Vary: Accept-Encoding` giúp lựa chọn đúng bản đã lưu. Với client cập nhật, cần nhận và dùng validator đúng **phạm vi selected representation và tài nguyên** mà API yêu cầu.

**Không sử dụng ETag như token xác thực, số phiên bản tự tăng ở client hay ID duy nhất toàn Internet.**

## 14. Khi cập nhật, phép kiểm tra và thao tác ghi phải nguyên tử

Thứ tự precondition đúng vẫn **không ngăn mất cập nhật (lost update)** nếu server thực hiện:

```text
A đọc current ETag v3, If-Match v3 -> thỏa.
B đọc current ETag v3, If-Match v3 -> thỏa.
A ghi dữ liệu và đổi phiên bản sang v4.
B ghi dữ liệu và đổi phiên bản sang v5.
Kết quả: thay đổi của A bị ghi đè.
```

Lỗi ở đây là **race condition giữa lần kiểm tra và lần ghi**. HTTP định nghĩa điều kiện nhưng không tự cung cấp transaction database.

### 14.1. Mẫu CAS/optimistic locking trong SQL

```sql
-- :... là tham số do ứng dụng truyền vào qua prepared statements.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

Nếu update ảnh hưởng **một hàng**, phiên bản đã khớp tại thời điểm ghi. Nếu **0 hàng**, backend cần xác định phiên bản không còn đúng hay tài nguyên không tồn tại. Khi `If-Match` được đánh giá không thỏa, response thường là **`412`**.

**Không ánh xạ cẩu thả** mọi giá trị ETag sang cùng một version nội bộ. Strong ETag phải phản ánh đúng representation data; các biến thể và content coding có thể cần cách quản lý validator phù hợp.

### 14.2. Cẩn trọng với nhiều điều kiện

Về mặt ngữ nghĩa, origin phải xem **toàn bộ precondition có hiệu lực sau khi áp dụng thứ tự** trước khi thực hiện ghi. Ví dụ `If-Match` đã thỏa nhưng `If-None-Match` không thỏa trên `PUT` thì **không được ghi**.

Nếu server phân tách xử lý điều kiện thành nhiều bước độc lập, bảo đảm không có thao tác cạnh tranh chen vào giữa khi đánh giá và áp dụng trạng thái. Transaction, CAS, locking hoặc cơ chế nguyên tử tương đương phải bảo vệ đúng phạm vi nghiệp vụ.

### 14.3. Pseudocode đọc được, không thay thế RFC

```text
handle(request):
    normalResult = validateMethodTargetAuthMediaTypeBusinessBasics(request)
    if normalResult would not be 2xx or 412:
        return normalResult  // preconditions không thay thế lỗi thông thường

    state = loadSelectedRepresentationStateConsistently()

    if origin and If-Match present:
        if not strongMatch(state.etag, request.IfMatch):
            return 412  // trừ ngoại lệ đã áp dụng theo RFC
        // If-Unmodified-Since bị bỏ qua
    else if origin and If-Unmodified-Since applicable:
        if state.modifiedAfter(request.IfUnmodifiedSince):
            return 412

    if If-None-Match applicable:
        if weakMatchOrWildcardMakesConditionFalse(state, request):
            return request.method in [GET, HEAD] ? 304 : 412
        // If-Modified-Since bị bỏ qua
    else if request.method in [GET, HEAD] and If-Modified-Since applicable:
        if not state.modifiedAfter(request.IfModifiedSince):
            return 304

    if request.method == GET and Range and If-Range applicable:
        if ifRangeMatchesStrongly(state, request.IfRange):
            return processRangeAccordingToHTTP()
        else:
            return processGETIgnoringRange()

    return performMethodAtomicallyWhenWriting()
```

Đây là **pseudocode minh họa**: chưa mô tả đầy đủ cú pháp, các trường hợp validator thiếu, các ngoại lệ thành công lặp lại, khía cạnh cache hay cách parse byte ranges. Phải lấy **RFC 9110 §13.2.2** làm chuẩn cho thứ tự đánh giá thực tế.

## 15. Retry, timeout và ngoại lệ khi thao tác đã được áp dụng

Giả sử client gửi `PUT` với `If-Match: "v3"`. Server ghi thành công và đổi ETag thành v4, nhưng **response bị mất do kết nối ngắt**. Client retry cùng request với tag v3 và có thể nhận `412`.

**`412` sau retry không chứng minh lần ghi đầu thất bại.** Nó có thể đã ghi thành công, hoặc có client khác đã cập nhật. Client cần tải lại trạng thái, đối soát tác động hoặc dùng cơ chế idempotency phù hợp.

RFC 9110 cho phép một ngoại lệ **hẹp** với `If-Match`/`If-Unmodified-Since`: origin có thể đáp **2xx** khi xác minh được thay đổi trạng thái mà request yêu cầu **đã được áp dụng** và trạng thái cuối tương ứng. Việc gửi validator trong trường hợp đó còn bị ràng buộc theo chuẩn. Không tự dùng ngoại lệ này để bỏ qua mọi precondition cũ.

**Không tự xóa `If-Match` rồi gửi lại `PUT`.** Cách đó có thể biến một xung đột được phát hiện thành lost update.

## 16. HTTP/1.1, HTTP/2 và HTTP/3: cùng thứ tự, khác cách truyền

Các field điều kiện và thứ tự đánh giá thuộc **HTTP Semantics (RFC 9110)**. Phiên bản giao thức chỉ thay cách biểu diễn và truyền message. Việc server dùng HTTP/2 multiplexing hay HTTP/3 trên QUIC **không** thay đổi ưu tiên giữa `If-Match`, `If-Unmodified-Since`, `If-None-Match`, `If-Modified-Since` và `If-Range`.

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method và target | Request line và `Host` | Pseudo-header `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| Request fields điều kiện | Field lines, ví dụ `If-Match: "v3"` | HEADERS block (HPACK), tên field thường ở dạng chữ thường | HEADERS block (QPACK), tên field chữ thường |
| Request body JSON | Theo HTTP/1.1 message framing | DATA frames trên stream | DATA frames trên QUIC request stream |
| Response status | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Response 304 | Không có response content | Không có response content | Không có response content |
| Thứ tự precondition | Theo RFC 9110 | **Không đổi** | **Không đổi** |

Minh họa dạng ký hiệu trên đường truyền HTTP/1.1:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From A"}
```

Mỗi `\r\n` biểu diễn **hai byte CR và LF**, không phải ký tự in literal. Dòng trống kết thúc header section; sau đó là body **25 byte ASCII**. `If-Match` không quyết định độ dài body, mà `Content-Length`/quy tắc framing quyết định việc đọc thông điệp trong ví dụ này.

Với HTTP/2 hoặc HTTP/3, một biểu diễn **logic** (không phải byte wire format) sẽ là:

```text
REQUEST HEADERS:
  :method: PUT
  :scheme: https
  :authority: api.example.test
  :path: /guides/7
  if-match: "guide-7-v3"
  content-type: application/json
  content-length: 25
REQUEST DATA:
  {"id":7,"title":"From A"}

RESPONSE HEADERS:
  :status: 412
  content-length: 0
```

Nếu nhận stream reset, timeout hoặc body thiếu byte, trước hết phải phân biệt **lỗi truyền tải/framing** với **HTTP response status 412/304**. Đừng suy `412` từ việc kết nối bị cắt; phải có status thực sự trong response.

## 17. Thực hành với curl: quan sát điều kiện nào thắng

Các lệnh minh họa dành cho **origin thử nghiệm** tại `http://localhost:8080`. Kết quả chỉ có ý nghĩa khi server hỗ trợ validator, conditional requests và status tương ứng. Không chạy `PUT` trên tài nguyên thật chưa được phép sửa.

### 16.1. Nhận ETag từ GET

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Ghi nhận ETag và Last-Modified **do server thật sự trả**, không bịa phiên bản. Trong ví dụ tiếp theo, giả sử ETag hiện tại là `"guide-7-v3"`.

### 16.2. GET gửi cả If-None-Match và If-Modified-Since

```bash
curl --http1.1 -i \
  -H 'If-None-Match: "guide-7-v3"' \
  -H 'If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT' \
  http://localhost:8080/guides/7
```

Nếu ETag khớp và request đủ điều kiện, server có thể trả **`304`** do `If-None-Match`; **`If-Modified-Since` bị bỏ qua**.

Thay ETag bằng một tag khác nhưng vẫn giữ ngày cũ: nếu tag không khớp, server xử lý `GET` thông thường. Không được cố dùng mốc ngày để ép `304`.

### 16.3. GET cố tình gửi If-Match và If-None-Match cùng tag

```bash
curl --http1.1 -i \
  -H 'If-Match: "guide-7-v3"' \
  -H 'If-None-Match: "guide-7-v3"' \
  http://localhost:8080/guides/7
```

Nếu current ETag đúng v3: `If-Match` thỏa, `If-None-Match` thất bại → thường nhận **`304`**. Nếu current ETag đã là v4: `If-Match` thất bại trước → thường nhận **`412`**.

### 16.4. PUT với If-Match và If-Unmodified-Since

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 10:30:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Nếu ETag stale, kết quả thông thường là **`412`**, kể cả khi mốc ngày chưa vượt quá; ngày bị **bỏ qua** khi đã có `If-Match`.

**Shell:** Ví dụ dùng cú pháp Bash. Trong Windows PowerShell, gọi `curl.exe` và điều chỉnh dấu nháy JSON. Không chia sẻ trace chứa `Authorization`, cookie, token hay dữ liệu nhạy cảm.

## 18. Java 11+: minh họa client gửi nhiều điều kiện

Đoạn code sau đọc response đầu để lấy ETag và Last-Modified, rồi thực hiện một **conditional GET** có cả `If-None-Match` và `If-Modified-Since`. Nếu nhận `304`, nó **không đọc body như một JSON mới** mà dùng bản đã giữ.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class MultiplePreconditionsExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest initialRequest = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> initial = client.send(
                initialRequest,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        if (initial.statusCode() != 200) {
            System.out.println("GET failed: HTTP " + initial.statusCode());
            return;
        }

        String storedBody = initial.body();
        String etag = initial.headers().firstValue("ETag").orElse(null);
        String lastModified = initial.headers()
                .firstValue("Last-Modified").orElse(null);

        if (etag == null) {
            System.out.println("No ETag; cannot demonstrate ETag precedence.");
            return;
        }

        HttpRequest.Builder builder = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .header("If-None-Match", etag);
        if (lastModified != null) {
            // Trong request có ETag, server phải bỏ qua điều kiện ngày này.
            builder.header("If-Modified-Since", lastModified);
        }
        HttpRequest revalidate = builder.GET().build();

        HttpResponse<String> result = client.send(
                revalidate,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );

        switch (result.statusCode()) {
            case 304:
                System.out.println("304: use stored representation:");
                System.out.println(storedBody);
                break;
            case 200:
                System.out.println("200: new representation:");
                System.out.println(result.body());
                break;
            case 412:
                System.out.println("412: check other active preconditions.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn:** Đây là hai request minh họa, **không phải HTTP cache đầy đủ**. Một cache thật phải áp dụng `Vary`, `Cache-Control`, `Age`, các field của response `304` và quy tắc chọn stored response theo RFC 9111. Chương trình cũng không triển khai một origin có transaction cho các request ghi.

### 18.1. Ví dụ PUT ở phía Java (không tự retry khi 412)

```java
String json = "{\"id\":7,\"title\":\"From A\"}";
HttpRequest put = HttpRequest.newBuilder(uri)
        .header("If-Match", etag)  // Cần strong ETag do origin cấp
        .header("Content-Type", "application/json")
        .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> writeResult = client.send(
        put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

if (writeResult.statusCode() == 412) {
    System.out.println("Reload, compare versions, resolve conflict.");
} else if (writeResult.statusCode() == 428) {
    System.out.println("Follow origin precondition policy.");
}
```

Đây là **đoạn nối thêm vào ngữ cảnh Java có sẵn biến `client`, `uri`, `etag`**; không phải class độc lập. Trước khi dùng trong ứng dụng, phải xác nhận `etag` **không phải weak ETag**, API chấp nhận cập nhật và backend thực thi so sánh–ghi nhất quán.

## 19. Bảng chẩn đoán khi nhiều precondition cho kết quả bất ngờ

| Hiện tượng | Nguyên nhân cần nghĩ đến | Cách kiểm tra |
| --- | --- | --- |
| `If-Match` sai nhưng `If-None-Match` đúng, vẫn nhận `412` | If-Match thất bại **trước** | So strong ETag hiện tại |
| `If-Match` đúng và `If-None-Match` cùng tag, GET nhận `304` | Server tiếp tục xét If-None-Match ở bước 3 | Không coi “ưu tiên” là “bỏ qua toàn bộ điều kiện sau” |
| `PUT` có hai field cùng tag nhận `412` | If-Match thỏa, If-None-Match không thỏa | Không gửi hai field mâu thuẫn mục đích |
| `If-Unmodified-Since` cho phép nhưng If-Match stale dẫn tới 412 | Field ngày bị bỏ qua khi có If-Match | Kiểm tra thứ tự precondition |
| `If-Modified-Since` cho rằng chưa đổi, GET vẫn nhận 200 | Có If-None-Match khác tag | ETag ưu tiên, ngày bị bỏ qua |
| `GET + Range + If-Range` trả 200 đủ body | If-Range không khớp hoặc Range bị bỏ qua | Xem strong validator và Range |
| `GET + Range` trả 412 | Có precondition khác thất bại trước If-Range | Tìm If-Match/If-Unmodified-Since/If-None-Match |
| `PUT` có If-Match sai trả 403 thay vì 412 | Request bị từ chối quyền trước | Xem authentication/authorization |
| `PUT` thiếu field trả 428 | Chính sách origin yêu cầu precondition | Lấy validator, gửi conditional request đúng |
| `GET` nhận 304 nhưng UI không có dữ liệu | Cache đã mất stored body | Lấy lại full representation; 304 không có body |
| Hai request If-Match cùng thắng rồi ghi đè | Kiểm tra và ghi ở server không atomic | Dùng transaction/CAS/versioning |
| HTTP/2 stream reset bị hiểu là 412 | Nhầm lỗi transport với HTTP status | Kiểm tra có `:status: 412` thực sự không |
| ETag gzip khác identity | Selected representation khác byte | Kiểm tra `Vary` và `Content-Encoding` |
| Retry sau timeout nhận 412 | Lần trước có thể đã ghi thành công | Đọc lại/đối soát trước khi retry |

**Trình tự đọc trace:** Xác định method/URI → kiểm tra kết quả request thông thường → chọn representation → áp dụng `If-Match` → `If-Unmodified-Since` nếu được phép → `If-None-Match` → `If-Modified-Since` nếu được phép → `If-Range/Range` nếu thích hợp → status, body, cache/transport.

## 20. Bài tập tự kiểm tra có đáp án

**Câu 1.** Server có nên đánh giá `If-Match` trước khi kiểm tra quyền truy cập không?

**Đáp án:** Không theo cách vượt qua kiểm tra thông thường. RFC 9110 yêu cầu xét request thông thường trước; nếu request không điều kiện sẽ cho lỗi như `403`, không được tự ép thành `412` chỉ vì validator stale.

**Câu 2.** Có cả `If-Match` và `If-Unmodified-Since`. Field nào được dùng?

**Đáp án:** **`If-Match`** được xét; `If-Unmodified-Since` **bị bỏ qua**, dù If-Match thỏa hay không thỏa.

**Câu 3.** Có cả `If-None-Match` và `If-Modified-Since`. Origin có thể dùng mốc ngày để thay đổi kết quả ETag không?

**Đáp án:** **Không.** `If-Modified-Since` bị bỏ qua khi `If-None-Match` hiện diện.

**Câu 4.** `GET` gửi `If-Match: "v3"` và `If-None-Match: "v3"`; current strong ETag là `"v3"`. Kết quả thường?

**Đáp án:** **`304 Not Modified`**: If-Match thỏa, origin vẫn xét If-None-Match; điều kiện “none match” không thỏa trên GET.

**Câu 5.** Giống câu 4 nhưng current strong ETag là `"v4"`. Kết quả thường?

**Đáp án:** **`412 Precondition Failed`** ngay ở `If-Match`. Origin không tiếp tục tới `If-None-Match`.

**Câu 6.** `PUT` gửi `If-Match: "v3"` và `If-None-Match: "v3"`; current là `"v3"`. Có được ghi?

**Đáp án:** **Không** trong tình huống bình thường: If-Match thỏa, If-None-Match không thỏa và `PUT` nhận **`412`**.

**Câu 7.** `If-Match` dùng strong hay weak comparison?

**Đáp án:** **Strong comparison**. Nếu một trong hai tag yếu (có `W/`), phép so không khớp mạnh.

**Câu 8.** `If-None-Match` dùng strong hay weak comparison?

**Đáp án:** **Weak comparison**. Opaque value giống nhau có thể khớp dù một hoặc hai ETag có tiền tố `W/`.

**Câu 9.** `If-Unmodified-Since: ... 10:00 GMT` và current Last-Modified là 10:01 GMT. Điều kiện thỏa không?

**Đáp án:** **Không.** Biểu diễn sửa sau mốc; khi field áp dụng, request ghi thường nhận **`412`**.

**Câu 10.** `If-Modified-Since: ... 10:00 GMT` và current Last-Modified bằng 10:00 GMT trên `GET`. Kết quả thường?

**Đáp án:** **`304`** nếu không có điều kiện ưu tiên cao hơn chi phối và request đủ điều kiện; biểu diễn không sửa **sau** mốc.

**Câu 11.** Vì sao không dùng mốc thời gian như một bộ đếm phiên bản tuyệt đối?

**Đáp án:** HTTP-date có độ phân giải **một giây**; nhiều lần sửa trong cùng giây, clock skew hoặc metadata không nhất quán có thể làm validator thời gian không phân biệt được trạng thái.

**Câu 12.** `If-Range` không khớp với strong ETag hiện tại. Server có phải trả 412?

**Đáp án:** **Không.** Server bỏ qua `Range` và xử lý `GET` đầy đủ, thường trả **`200`** cùng representation.

**Câu 13.** Có `If-Match` thất bại và `Range + If-Range` hợp lệ. Nên trả `206` hay `412`?

**Đáp án:** Thường **`412`** do `If-Match` thất bại **trước** bước Range.

**Câu 14.** `If-None-Match: *` trong `PUT` nghĩa là gì?

**Đáp án:** Chỉ xử lý khi **không có biểu diễn hiện tại** của tài nguyên đích; nếu đã tồn tại, điều kiện thường thất bại với `412`.

**Câu 15.** `If-Match: *` có ngăn client ghi đè một phiên bản mới không?

**Đáp án:** Không đủ. Dấu sao chỉ kiểm tra **có biểu diễn hiện tại**, không ràng buộc một version cụ thể.

**Câu 16.** API trả `428` khi không có precondition. 428 có nằm trong phép so ETag của bước 1–5 không?

**Đáp án:** **Không.** `428` là status theo **chính sách origin** yêu cầu request có điều kiện; khác `412` khi một precondition đã được đánh giá không thỏa.

**Câu 17.** `304` không có JSON body có nghĩa tài nguyên rỗng?

**Đáp án:** Không. `304` không có response content, cho phép cache/client dùng representation đã lưu phù hợp.

**Câu 18.** Vì sao hai request `PUT + If-Match` đúng vẫn có thể gây lost update?

**Đáp án:** Nếu origin kiểm tra validator rồi ghi ở **hai bước không nhất quán**, cả hai request có thể kiểm tra trước khi một bên ghi. Cần transaction/CAS/optimistic locking bảo vệ đúng thao tác.

**Câu 19.** Sau timeout của `PUT`, retry với cùng ETag nhận `412`. Có chắc lần đầu thất bại?

**Đáp án:** **Không.** Lần đầu có thể đã ghi thành công nhưng response bị mất; cần đọc lại/đối soát trạng thái.

**Câu 20.** Chuyển từ HTTP/1.1 sang HTTP/3 có thay thứ tự đánh giá precondition không?

**Đáp án:** **Không.** Thứ tự thuộc **HTTP semantics (RFC 9110)**, còn HTTP/2/3 thay framing, header encoding và transport.

## 21. Tóm tắt theo một luồng duy nhất

Hãy nhớ **một chuỗi thứ tự**:

1. **Request thông thường trước:** method, target, quyền, khả năng xử lý; các lỗi thông thường có thể khiến precondition bị bỏ qua.
2. **`If-Match` trước:** strong comparison; không thỏa thường `412`.
3. **`If-Unmodified-Since` chỉ khi không có If-Match:** chưa sửa sau mốc thì mới được xử lý tiếp.
4. **`If-None-Match`:** weak comparison; không thỏa thường `304` với `GET`/`HEAD` hoặc `412` với method khác.
5. **`If-Modified-Since` chỉ khi không có If-None-Match và với GET/HEAD:** nếu chưa sửa sau mốc, thường `304`.
6. **`If-Range` cùng Range trên GET:** nếu validator phù hợp thì xét Range, không phù hợp thì bỏ Range và trả toàn bộ theo ngữ nghĩa thông thường.
7. **Sau đó mới thực hiện thao tác** nếu các điều kiện hiệu lực đã thỏa; khi ghi, kiểm tra trạng thái và cập nhật phải **nhất quán/nguyên tử**.

**Hai cặp “bị bỏ qua” phải nhớ:** `If-Match` làm `If-Unmodified-Since` bị bỏ qua; `If-None-Match` làm `If-Modified-Since` bị bỏ qua. **Đừng suy ra** `If-Match` làm `If-None-Match` bị bỏ qua: nếu If-Match thỏa thì If-None-Match **vẫn có thể được xét**.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): **§13.2.2 Precedence of Preconditions**, §13.1.1 `If-Match`, §13.1.2 `If-None-Match`, §13.1.3 `If-Modified-Since`, §13.1.4 `If-Unmodified-Since`, §13.1.5 `If-Range`; §15.4.5 `304` và §15.5.13 `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored response, `Vary`, cache freshness, validation và invalidation.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và quy tắc không được cache lưu response `428`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, field line, CRLF, `Content-Length` và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames và streams, không thay HTTP semantics.
