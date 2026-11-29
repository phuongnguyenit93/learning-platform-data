# 412 Precondition Failed và 428 Precondition Required

Giả sử hai người cùng sửa một tài liệu qua HTTP API. Nếu một client ghi dựa trên phiên bản cũ mà server vẫn chấp nhận, thay đổi mới của người khác có thể bị **ghi đè âm thầm (lost update)**. HTTP cung cấp các **yêu cầu có điều kiện (conditional requests)**, cho phép client gửi thông tin về biểu diễn đã đọc, còn server kiểm tra điều kiện trước khi thực hiện thao tác.

Hai status code thường xuất hiện trong quy trình này là:

- **`428 Precondition Required`:** origin server yêu cầu request phải **có precondition thích hợp** theo chính sách, ví dụ yêu cầu `PUT` phải dùng `If-Match`. Client chưa đáp ứng yêu cầu đó.
- **`412 Precondition Failed`:** một hay nhiều precondition được gửi trong request và **được đánh giá là không thỏa**. Ví dụ client gửi `If-Match: "guide-v8"` nhưng selected representation hiện tại có ETag `"guide-v9"`.

Hai mã này **không hoán đổi cho nhau**. `428` hướng client về **cách gửi yêu cầu an toàn hơn**; `412` cho biết **yêu cầu có điều kiện hiện tại không đủ điều kiện thực hiện**. Cả hai không phải lỗi kết nối, cũng không phải tên gọi chung cho mọi xung đột nghiệp vụ.

Bài học thuộc chương **Yêu cầu có điều kiện**, trong phạm vi giao tiếp HTTP request–response: URL, method, status code, field, body, cache, redirect, content negotiation, framing và kết nối. Ví dụ minh họa bằng HTTP/1.1; ngữ nghĩa điều kiện vẫn dùng trên HTTP/2 và HTTP/3.

## 1. So sánh nhanh: 412 và 428 khác nhau ở đâu?

| Tiêu chí | `412 Precondition Failed` | `428 Precondition Required` |
| --- | --- | --- |
| Chuẩn định nghĩa | **RFC 9110**, HTTP Semantics | **RFC 6585**, Additional HTTP Status Codes |
| Vấn đề chính | Một precondition được đánh giá **không thỏa** | Origin server **đòi hỏi request có điều kiện** theo chính sách |
| Ví dụ | `If-Match: "v8"` nhưng current ETag là `"v9"` | `PUT` không có `If-Match` trong API bắt buộc kiểm soát phiên bản |
| Phía client cần làm | Tải/kiểm tra trạng thái hiện tại, giải quyết xung đột, lấy validator phù hợp | Đọc yêu cầu của API, lấy validator, gửi lại một **request có precondition đúng** |
| Có thể gặp với method nào? | Bất kỳ method có precondition áp dụng và không thỏa; phổ biến khi ghi | Khi chính sách origin yêu cầu conditional request; phổ biến ở `PUT`/`PATCH` |
| Có tự cho biết ai đã sửa tài nguyên? | **Không** | **Không** |
| Cache được lưu response? | Không có lệnh cấm tuyệt đối riêng như `428`; vẫn phải theo quy tắc caching chung | **MUST NOT be stored by a cache** theo RFC 6585 |
| Có phải HTTP transport error? | **Không** | **Không** |

**Quy tắc nhớ:** *428 = chưa đáp ứng yêu cầu về điều kiện; 412 = điều kiện đã xét và thất bại.* Trường hợp API bắt buộc **loại** precondition cụ thể, như strong `If-Match`, server cần có hợp đồng rõ ràng; không giả định bất kỳ header có tên `If-*` nào cũng đáp ứng chính sách.

## 2. Precondition là gì, và server kiểm tra trên đối tượng nào?

Một precondition là **điều kiện được đặt lên việc xử lý request** theo HTTP semantics. Ví dụ:

```http
If-Match: "guide-7-v3"
```

nghĩa là client muốn method chỉ được thực hiện khi **selected representation** hiện tại của tài nguyên đích khớp một entity tag theo **strong comparison**.

Ở đây cần phân biệt:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Target resource** | Tài nguyên được xác định qua URI đích |
| **Selected representation** | Biểu diễn server chọn cho request, có thể phụ thuộc content negotiation |
| **Representation data** | Các byte biểu diễn; JSON/HTML, có thể chịu content coding |
| **Validator** | Thông tin giúp kiểm chứng biểu diễn, như `ETag` hoặc `Last-Modified` |
| **Precondition** | Điều kiện gửi trong request, như `If-Match` hay `If-Unmodified-Since` |
| **Lost update** | Ghi dựa trên trạng thái cũ và vô tình xóa thay đổi mới của request khác |

Không phải bất cứ `If-*` nào cũng dùng cho cùng mục đích. Các điều kiện cần được đánh giá **đúng ngữ nghĩa, đúng selected representation và đúng thứ tự quy định**. Precondition **không cấp quyền truy cập** và không thay thế kiểm tra nghiệp vụ.

### 2.1. Những field điều kiện liên quan

| Request field | Phép kiểm tra | Dùng điển hình | Nếu điều kiện không thỏa |
| --- | --- | --- | --- |
| `If-Match` | **Strong comparison** với entity tag hiện tại, hoặc kiểm tra tồn tại qua `*` | Kiểm soát phiên bản khi `PUT`/`PATCH`/`DELETE` | Thường **`412`** |
| `If-Unmodified-Since` | Biểu diễn không bị sửa đổi **sau** HTTP-date | Conditional write dựa trên thời gian | Thường **`412`** |
| `If-None-Match` | **Weak comparison** hoặc không tồn tại qua `*` | Revalidation cache; tạo-if-absent | **`304`** với `GET`/`HEAD`; **`412`** với method khác |
| `If-Modified-Since` | Biểu diễn đã sửa đổi **sau** HTTP-date hay chưa | Conditional `GET`/`HEAD` | **`304`** khi không sửa sau mốc |
| `If-Range` | Biểu diễn còn đủ điều kiện để nhận một byte range không? | Tải tiếp một phần dữ liệu | **Bỏ qua Range**, thường trả biểu diễn đầy đủ; không tự trả `412` |

`If-Modified-Since` chỉ có hiệu lực trong ngữ cảnh `GET`/`HEAD` phù hợp; không dùng nó làm một điều kiện `PUT` để ngăn mất cập nhật. `If-Range` có quy tắc riêng và **không dẫn tới `412` chỉ vì validator không khớp**.

## 3. Tình huống chính: API yêu cầu precondition để tránh lost update

Giả sử tài nguyên tại `https://api.example.test/guides/7` có biểu diễn:

```json
{"id":7,"title":"HTTP"}
```

Hai client A và B cùng mở màn hình sửa. Nếu B gửi `PUT` sau khi A đã ghi, request của B có thể ghi đè A. Origin quyết định đặt chính sách:

> Mọi request thay đổi tài liệu phải mang **`If-Match` với strong ETag** của biểu diễn đã đọc.

Đây là **chính sách của API giả định**, không phải quy tắc bắt buộc với tất cả HTTP servers.

```mermaid
flowchart TD
    A["Client muốn cập nhật tài liệu"] --> B{"Có precondition thích hợp theo chính sách?"}
    B -->|"Không"| C["428 Precondition Required"]
    B -->|"Có"| D{"Selected representation còn khớp điều kiện?"}
    D -->|"Không"| E["412 Precondition Failed"]
    D -->|"Có"| F["Kiểm tra quyền, dữ liệu và nghiệp vụ"]
    F --> G{"Được phép ghi?"}
    G -->|"Không"| H["Status lỗi thích hợp, ví dụ 403/409/415"]
    G -->|"Có"| I["Ghi nhất quán/nguyên tử; trả 2xx"]
```

Sơ đồ mô tả luồng nghiệp vụ **một API**. Khi thực thi giao thức, origin phải xét **request sẽ có kết quả gì nếu bỏ precondition** và **thứ tự đánh giá các điều kiện** theo RFC 9110. Không bắt buộc mọi lỗi quyền đều được xét sau precondition như vị trí đồ họa có thể gợi ý; quyền truy cập có thể được kiểm tra sớm.

## 4. 428 Precondition Required: server từ chối request thiếu cơ chế kiểm tra

### 4.1. Ví dụ PUT không gửi If-Match

Client B gửi request với JSON mới nhưng **không mang validator**:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Body dài **25 byte ASCII**, đúng `Content-Length: 25`. Nhưng origin áp dụng chính sách bắt buộc `If-Match`. Nó có thể từ chối:

```http
HTTP/1.1 428 Precondition Required
Content-Type: application/json
Cache-Control: no-store
Content-Length: 65

{"error":"precondition_required","hint":"GET then send If-Match"}
```

Body giải thích ở đây dài **65 byte ASCII**, minh họa một response có nội dung hợp lệ. Tên thuộc tính `error`/`hint` là **API contract minh họa**, không phải định dạng JSON bắt buộc của RFC 6585.

**Ý nghĩa của response:**

1. Request chưa đáp ứng **chính sách yêu cầu điều kiện** của origin.
2. Client nên lấy validator của tài nguyên, ví dụ bằng `GET`, trước khi tạo request ghi mới.
3. `428` **không chứng minh có xung đột phiên bản**. Có thể client chưa gửi bất kỳ validator nào.
4. Origin **không phải** cấp quyền ghi chỉ vì client thêm `If-Match` vào lần sau.

RFC 6585 nói response `428` **SHOULD explain how to resubmit the request successfully**. Vì vậy một body hoặc hướng dẫn API rõ ràng thường có ích. `Cache-Control: no-store` ở ví dụ là metadata bổ sung; **ngay cả khi không có header này, cache vẫn MUST NOT lưu response có status `428`** theo RFC 6585.

### 4.2. 428 không yêu cầu riêng field If-Match trong mọi hệ thống

Tùy origin, “conditional request” có thể được thực hiện bằng một loại precondition phù hợp với nghiệp vụ. Tuy nhiên:

- Một API chống lost update **thường yêu cầu `If-Match` với strong validator** vì `If-Unmodified-Since` có độ phân giải giây.
- Một API chỉ cho phép tạo khi chưa tồn tại có thể yêu cầu **`If-None-Match: *`**.
- Một API dùng cơ chế dựa trên ngày có thể có chính sách chấp nhận **`If-Unmodified-Since`**, nếu giới hạn được chấp nhận.

Client **phải tuân theo hợp đồng API**. Gửi bừa một header có điều kiện không có nghĩa request đã đáp ứng chính sách. Khi điều kiện có mặt nhưng không hợp lệ hoặc không phù hợp, cách xử lý còn phụ thuộc ngữ nghĩa field và thiết kế API; không có quy tắc “cứ có If-* là không thể trả 428”.

### 4.3. 428 và cache: yêu cầu bắt buộc không được lưu

Theo **RFC 6585 §3**, *responses with 428 status code MUST NOT be stored by a cache*. Không dùng một response `428` từng nhận để chặn các request tương lai mà **không gửi đến origin** chỉ vì trùng URL.

Lưu ý sự khác biệt:

- **`428`**: có một lệnh cấm lưu response cụ thể.
- **`412`**: tuân theo quy tắc HTTP caching nói chung; không có cùng câu lệnh cấm lưu riêng của `428`. Tuy nhiên `412` cũng không tự nhiên được cache tái sử dụng như một bản `200` hợp lệ.

Đừng nhầm response `428` với một HTTP redirect: origin không yêu cầu client tự động chuyển sang URI khác bằng `Location`; điều cần thay đổi thường là **cách gửi precondition**.

## 5. GET lấy ETag, rồi gửi một request có điều kiện phù hợp

Sau khi nhận hướng dẫn từ `428`, client B tải representation và validator hiện tại.

**Request:**

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

**Response:**

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
ETag: "guide-7-v3"
Cache-Control: no-cache
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Ở ví dụ:

| Trường | Ý nghĩa |
| --- | --- |
| `ETag: "guide-7-v3"` | Strong ETag theo cú pháp, do origin cung cấp |
| `Content-Length: 23` | JSON body đúng **23 byte ASCII** |
| `Cache-Control: no-cache` | Không cấm lưu tuyệt đối; khi sử dụng lại, cache phải revalidate theo quy tắc |
| `GET` và URI | Xác định **tài nguyên và biểu diễn được chọn** mà client vừa đọc |

Client không được tự suy ETag tiếp theo từ ký tự `v3`, cũng không được bỏ dấu nháy kép hoặc biến weak tag `W/"v3"` thành strong tag `"v3"`.

### 5.1. Client gửi PUT kèm If-Match

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Khi selected representation vẫn có strong ETag `"guide-7-v3"`, điều kiện khớp; nếu quyền và dữ liệu hợp lệ, server có thể ghi và trả:

```http
HTTP/1.1 204 No Content

```

`204 No Content` **không có response content**; trong HTTP/1.1, `204` **không được** chứa `Content-Length`. Server có thể chọn một status thành công khác theo API contract, ví dụ `200` với representation kết quả.

### 5.2. Sau khi ghi, selected representation có validator mới

Một `GET` mới có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-v4"
Content-Length: 25

{"id":7,"title":"From A"}
```

Origin chịu trách nhiệm thay đổi strong validator khi representation data thay đổi đúng tiêu chí của HTTP. Client **không tự cập nhật chuỗi ETag** từ v3 thành v4; phải đọc giá trị thật của origin.

## 6. 412 Precondition Failed: điều kiện đã gửi nhưng không còn đúng

Giả sử A và B cùng tải ETag `"guide-7-v3"`. A ghi trước, làm biểu diễn chuyển thành `"guide-7-v4"`. B vẫn dựa trên bản cũ và gửi:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Origin đánh giá:

```text
Current selected representation ETag: "guide-7-v4"
If-Match từ client B:              "guide-7-v3"
Strong comparison:                 KHÔNG KHỚP
Kết quả precondition:              THẤT BẠI
```

Kết quả thông thường:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/json
Content-Length: 62

{"error":"stale_version","hint":"Reload and resolve conflict"}
```

Body mẫu ở response này dài **62 byte ASCII**; API cũng có thể trả body rỗng hoặc định dạng giải thích khác. **Status code mới là tín hiệu giao thức**, không phải tên trường `stale_version`.

**`412` nghĩa là** một hay nhiều điều kiện request được đánh giá **không thỏa**. Server thông thường **không thực hiện thao tác ghi** vi phạm điều kiện, với một ngoại lệ hẹp của RFC 9110 khi có thể xác minh kết quả được yêu cầu đã được áp dụng trước đó.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + ETag v3
    B->>S: GET /guides/7
    S-->>B: 200 + ETag v3
    A->>S: PUT + If-Match v3 + From A
    Note over S: Kiểm tra v3 và ghi nhất quán
    S-->>A: 204 No Content
    Note over S: Current ETag đổi thành v4
    B->>S: PUT + If-Match v3 + From B
    S-->>B: 412 Precondition Failed
    Note over B: Đọc lại, giải quyết xung đột
```

### 6.1. Quy trình xử lý 412 ở client

1. **Giữ phần chỉnh sửa mà người dùng đang có**; không xóa nội dung họ đã nhập.
2. **Không bỏ `If-Match` để gửi lại request ngay**. Làm vậy có thể gây lost update.
3. Gửi `GET` phù hợp để lấy representation hiện tại và validator mới, với các điều kiện cache thích hợp.
4. So sánh bản người dùng đã đọc, chỉnh sửa dự định và bản hiện tại.
5. Giải quyết xung đột theo nghiệp vụ: người dùng lựa chọn, merge có kiểm soát hoặc hủy cập nhật.
6. Nếu quyết định ghi, tạo **request mới** với precondition của biểu diễn hiện tại; vẫn có thể gặp xung đột lần nữa.

Không coi `412` đồng nghĩa “người dùng thiếu quyền” hoặc “server trả một body JSON rỗng”. Nó là trạng thái **HTTP precondition**, cần được xử lý khác với lỗi xác thực và lỗi body.

## 7. Strong ETag và weak ETag: tại sao If-Match dùng phép so sánh mạnh?

Một ETag có cú pháp strong:

```http
ETag: "guide-7-v3"
```

và một ETag có cú pháp weak:

```http
ETag: W/"guide-7-v3"
```

Đây là **hai giá trị minh họa tách biệt**, không phải hai ETag của cùng response. `If-Match` dùng **strong comparison**:

| Current ETag | Tag trong `If-Match` | Strong comparison |
| --- | --- | --- |
| `"v3"` | `"v3"` | **Khớp** |
| `"v3"` | `"v4"` | Không khớp |
| `W/"v3"` | `"v3"` | Không khớp |
| `"v3"` | `W/"v3"` | Không khớp |
| `W/"v3"` | `W/"v3"` | Không khớp |
| `"V3"` | `"v3"` | Không khớp |

**Cả hai tag phải strong và phần opaque giống hệt nhau**, có phân biệt hoa/thường. Weak ETag phù hợp với một số nhu cầu cache revalidation nhưng **không khớp mạnh**. Không tự sửa `W/"v3"` thành `"v3"`.

### 7.1. If-Match với nhiều tag hoặc dấu sao

```http
If-Match: "guide-7-v2", "guide-7-v3"
```

Điều kiện thỏa nếu **ít nhất một** tag trong danh sách khớp mạnh với selected representation hiện tại.

```http
If-Match: *
```

Dấu sao là **điều kiện tồn tại**: yêu cầu có **biểu diễn hiện tại** của tài nguyên đích. Nó **không** chứng minh selected representation vẫn là bản mà client vừa đọc, nên **không thay thế strong tag cụ thể** khi muốn chống lost update.

### 7.2. Selected representation và content negotiation

Một URI có thể trả JSON hoặc HTML, tiếng Việt hoặc tiếng Anh, identity hoặc gzip tùy `Accept`, `Accept-Language`, `Accept-Encoding`. Representation data của hai bản có thể khác byte.

**Strong ETag phải được quản lý cho đúng selected representation.** Một tag mạnh của bản gzip không mặc nhiên chứng minh byte bản identity là giống hệt. Với cache, `Vary` giúp chọn đúng stored response trước khi sử dụng lại.

API có nhiều biến thể nhưng chỉ một trạng thái nghiệp vụ cần bảo vệ phải thiết kế **phạm vi validator và quy trình cập nhật nhất quán**. Không coi một chuỗi ETag là khóa duy nhất toàn Internet hoặc token xác thực.

## 8. 412 còn có thể phát sinh từ điều kiện nào?

`If-Match` là tình huống phổ biến khi cập nhật, nhưng **`412` không dành riêng cho nó**.

### 8.1. If-Unmodified-Since: biểu diễn đã đổi sau mốc

Giả sử client từng nhận:

```http
Last-Modified: Tue, 10 Nov 2026 10:00:00 GMT
```

Rồi gửi request ghi:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Nếu Last-Modified hiện tại là `10:04:00 GMT`, biểu diễn đã sửa **sau** mốc `10:00:00`; điều kiện thất bại và server thường trả `412`.

**Hạn chế:** HTTP-date có độ phân giải **một giây**. Hai lần sửa trong cùng một giây có thể không phân biệt được, nhất là khi metadata không nhất quán hoặc đồng hồ các node lệch nhau. Với cập nhật có tần suất cao, strong `If-Match` thường thích hợp hơn.

### 8.2. If-None-Match: * để tạo khi chưa tồn tại

Một client muốn tạo cấu hình ở URI cố định nhưng **không ghi đè** bản đã có:

```http
PUT /configs/team-a HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 16

{"name":"Alice"}
```

Body minh họa gồm **16 byte ASCII**. Kết quả:

| Trạng thái tài nguyên | `If-None-Match: *` | Kết quả thường gặp |
| --- | --- | --- |
| Chưa có biểu diễn hiện tại | **Thỏa** | Có thể tạo và trả `201 Created` |
| Đã có biểu diễn hiện tại | **Không thỏa** | **`412 Precondition Failed`**, tránh ghi đè |

Đây là **conditional create**, có mục đích khác với `If-Match` kiểm tra **đúng phiên bản đã đọc**.

### 8.3. If-None-Match trên GET khác với PUT

`If-None-Match` dùng **weak comparison**. Khi điều kiện **không thỏa** vì selected representation có ETag khớp:

- Với `GET`/`HEAD`: origin thường trả **`304 Not Modified`**, giúp cache dùng lại representation đã lưu.
- Với các method khác: origin thường trả **`412 Precondition Failed`** để không thực hiện thao tác vi phạm điều kiện.

Vì vậy **không được** viết logic “mọi If-None-Match không khớp điều kiện đều trả 412”. Method và ngữ nghĩa conditional request quyết định status.

## 9. Thứ tự đánh giá precondition và những trường hợp không áp dụng

Theo RFC 9110 §13.2, origin không được đánh giá điều kiện tùy ý theo thứ tự thuận tiện. Bảng sau nêu các quy tắc quan trọng:

| Thứ tự khái quát | Field | Điều cần nhớ |
| --- | --- | --- |
| 1 | `If-Match` | Đánh giá bằng **strong comparison**, thất bại thường `412` |
| 2 | `If-Unmodified-Since` | **Bỏ qua** nếu có `If-Match` |
| 3 | `If-None-Match` | Dùng weak comparison; thất bại → `304` với `GET`/`HEAD`, `412` với method khác |
| 4 | `If-Modified-Since` | Dùng cho `GET`/`HEAD` khi phù hợp; **bỏ qua** nếu có `If-None-Match` |
| 5 | `If-Range` với `Range` | Quy tắc riêng của byte range, không tự chuyển sang `412` |

### 9.1. Có cả If-Match và If-Unmodified-Since

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Khi `If-Match` hiện diện, origin **bỏ qua `If-Unmodified-Since`**. Một ETag stale không được “cứu” bằng một mốc ngày trông còn đúng.

### 9.2. Có cả If-None-Match và If-Modified-Since

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-None-Match: "guide-7-v3"
If-Modified-Since: Tue, 10 Nov 2026 10:00:00 GMT

```

Origin phải **bỏ qua `If-Modified-Since`** khi `If-None-Match` có mặt. Nếu selected representation hiện tại đã đổi sang v4 thì không thể dựa vào mốc thời gian cũ để ép trả `304`.

### 9.3. Precondition không vượt qua lỗi xác thực hoặc trạng thái khác

RFC 9110 yêu cầu xem request sẽ được xử lý thế nào **nếu bỏ tất cả preconditions**. Nếu kết quả thông thường không phải status **2xx** hoặc **`412`**, origin phải bỏ qua preconditions theo quy tắc đó. Chẳng hạn request không có quyền truy cập vẫn có thể nhận `401`/`403`; không tự biến mọi request có ETag sai thành `412`.

Precondition cũng **không xác nhận tài nguyên có tồn tại hay tiết lộ ETag cho người không có quyền**.

## 10. Server phải kiểm tra điều kiện và ghi một cách nguyên tử

**Gửi `If-Match` đúng cú pháp không tự ngăn lost update nếu backend có race condition.** Ví dụ mô hình sai:

```text
T0: A đọc current ETag = "v3".
T1: B đọc current ETag = "v3".
T2: A kiểm tra If-Match "v3" -> khớp.
T3: B kiểm tra If-Match "v3" -> khớp.
T4: A ghi From A, tăng version thành v4.
T5: B ghi From B, tăng version thành v5.
Hệ quả: thay đổi của A bị ghi đè dù cả hai đều gửi If-Match.
```

### 10.1. Optimistic locking / compare-and-swap

Một lựa chọn là gắn version nội bộ với trạng thái và thực hiện **kiểm tra + cập nhật trong cùng một thao tác**:

```sql
-- :... là tham số được bind an toàn tại tầng truy cập dữ liệu.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

Nếu update ảnh hưởng **một hàng**, điều kiện version khớp tại thời điểm ghi. Nếu ảnh hưởng **0 hàng**, server phải xác định nguyên nhân: tài nguyên không còn, version đã đổi, hoặc vấn đề trạng thái khác. Khi precondition `If-Match` được đánh giá thất bại, status thông thường là **`412`**.

**Không đồng nhất tùy tiện SQL version với strong ETag.** Server phải đảm bảo tag phù hợp với selected representation theo HTTP semantics; nếu đổi byte JSON hay content coding mà vẫn giữ một strong ETag không hợp lệ thì tầng HTTP đã mô tả sai validator.

### 10.2. Race condition khi tạo-if-absent

Nếu hai client cùng gửi `PUT` với `If-None-Match: *`, server không thể chỉ:

```text
SELECT xem chưa tồn tại
... xử lý khác ...
INSERT
```

và giả định sẽ không có tranh chấp. Hai client có thể cùng thấy “chưa tồn tại” trước khi insert. Hãy dùng transaction/unique constraint hoặc cơ chế tạo nguyên tử thích hợp. Khi một client đã tạo xong, request còn lại không được âm thầm ghi đè theo điều kiện `If-None-Match: *`.

### 10.3. Chia ranh giới trách nhiệm rõ ràng

- **HTTP client:** giữ validator thật, gửi precondition phù hợp, xử lý `412`/`428` và xung đột.
- **HTTP origin:** kiểm tra quyền, chọn đúng representation, đánh giá điều kiện và trả status chính xác.
- **Tầng dữ liệu:** bảo vệ trạng thái đồng thời bằng transaction, CAS, version hoặc lock.
- **Cache/CDN:** tuân thủ cache directives và invalidation; không tự tạo một sự thật phiên bản mới.

HTTP không biến một `PUT` thành transaction của database chỉ bằng cách thêm header.

## 11. Phân biệt 412/428 với 409, 304, 404, 401/403 và lỗi truyền tải

| Status / hiện tượng | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| **`412 Precondition Failed`** | Precondition được đánh giá nhưng không thỏa | Đọc lại, xem xét xung đột, dùng validator mới sau khi quyết định |
| **`428 Precondition Required`** | API yêu cầu request có điều kiện | Lấy validator, gửi request với precondition phù hợp |
| **`409 Conflict`** | Xung đột với trạng thái hiện tại, thường theo nghiệp vụ | Xem quy tắc chuyển trạng thái/dữ liệu; không mặc định ETag sai |
| **`304 Not Modified`** | Revalidation `GET`/`HEAD`, không có content | Dùng đúng bản đã cache; không phải thất bại của cập nhật |
| **`204 No Content`** | Request thành công, không trả response content | Không parse body thành `null` |
| **`404 Not Found`** | Không có/không muốn tiết lộ tài nguyên đích | Kiểm tra URI và quyền; không ép thành `412` |
| **`401 Unauthorized` / `403 Forbidden`** | Xác thực/ủy quyền không đạt theo quy tắc liên quan | Không coi ETag là chứng thực |
| **`400/415/422` nếu áp dụng** | Cú pháp, media type hoặc nội dung không xử lý được | Sửa request body, content type hoặc dữ liệu |
| **Connection reset/timeout/stream error** | Không có response HTTP hoàn chỉnh hoặc có lỗi truyền tải | Kiểm tra mạng/framing, đối soát có ghi thành công không |

### 11.1. 409 không phải bản sao của 412

Ví dụ một API chỉ cho phép chuyển tài liệu từ `draft` sang `published` một lần. Dù current ETag còn khớp, yêu cầu đổi trạng thái không hợp lệ theo nghiệp vụ có thể nhận **`409 Conflict`** hoặc status thích hợp theo API contract. Trong khi đó, `412` nói rằng **một HTTP precondition thất bại**, không phải bất cứ loại xung đột nào.

### 11.2. 428 không phải redirect hay status có thể bỏ qua

Đừng tự động follow `Location` sang một URL khác với suy luận “428 nghĩa là phải xác thực ở nơi khác”. Status này yêu cầu client **đáp ứng chính sách conditional request của origin**. Một response `428` **không được cache lưu lại** theo RFC 6585.

## 12. Retry sau timeout: 412 có thể đến sau một lần ghi thành công

Một tình huống khó:

1. Client gửi `PUT` có `If-Match: "v3"`.
2. Origin cập nhật thành công và đổi ETag thành `"v4"`.
3. Kết nối bị ngắt **trước khi client nhận response**.
4. Client retry **cùng PUT** với `If-Match: "v3"`.
5. Lần retry thấy current ETag v4, nên precondition không khớp và **có thể nhận `412`**.

**Không được kết luận “lần đầu không hề ghi” chỉ từ `412` sau timeout.**

RFC 9110 cho phép một **ngoại lệ hẹp** khi origin có thể xác minh thay đổi trạng thái được request yêu cầu **đã được áp dụng** và trạng thái cuối tương ứng: origin có thể trả **2xx** thay vì `412`, với hạn chế riêng về việc gửi validator field. Không tùy tiện giả định rằng mọi yêu cầu lặp lại đều phải trả thành công.

### 12.1. Chính sách retry cho client

| Tình huống | Không nên làm | Nên làm |
| --- | --- | --- |
| `428` thiếu precondition | Lặp lại request y hệt vô thời hạn | Lấy validator và gửi request mới theo chính sách |
| `412` validator stale | Xóa `If-Match` rồi ghi lại ngay | Đọc lại bản hiện tại, giải quyết thay đổi đồng thời |
| Timeout không nhận response | Khẳng định request chắc chắn chưa ghi | Đối soát trạng thái thực, dùng idempotency key khi phù hợp |
| `409` nghiệp vụ | Tự thay ETag để ép thành công | Sửa yêu cầu theo ràng buộc nghiệp vụ |

`PUT` có ngữ nghĩa idempotent, nhưng **không cung cấp exactly-once delivery**; `PATCH` không mặc định idempotent. Với các nghiệp vụ thanh toán, kho hoặc tác động ngoài hệ thống, có thể cần transaction và cơ chế idempotency ở cấp ứng dụng.

## 13. Cache, Vary và status 428/412

### 13.1. 428 bắt buộc không được lưu trong cache

Theo RFC 6585 §3, một response `428` **MUST NOT be stored by a cache**. Đây là ràng buộc đặc biệt quan trọng với reverse proxy, browser cache và CDN.

`412` không có cùng lệnh cấm riêng; tuy nhiên việc một response có thể lưu, tái sử dụng hay không vẫn tuân thủ các quy tắc cache thông thường. **Không** xem `412` như một bản biểu diễn tài nguyên mới có thể thay thế body `200` đã lưu.

### 13.2. Vary và selected representation ảnh hưởng validator

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "guide-7-json-identity-v3"
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Cùng URI có thể có bản gzip và bản identity với **representation data khác byte**. Strong ETag phải phù hợp với biểu diễn được chọn; cache dùng `Vary` để xác định stored response phù hợp. Không lấy tag của một biến thể bất kỳ rồi nghĩ rằng mọi biến thể đều có thể dùng chung tag mạnh.

Với API cập nhật có nhiều representation, origin phải xác định **phạm vi kiểm soát phiên bản nhất quán**. Không coi một ETag là mã nhận dạng tài nguyên duy nhất trên toàn Internet hoặc khóa thay thế xác thực.

### 13.3. Sau khi cập nhật phải xét invalidation

Khi method không an toàn như `PUT`, `PATCH` hay `DELETE` được xử lý thành công, cache phải xét **invalidation theo RFC 9111**. Client nhận `204` từ origin không tự đảm bảo mọi cache trên mọi chặng đã lập tức có content mới nếu chính sách invalidation không được thực hiện đúng.

Conditional write, cache validation và cache invalidation là **ba nhiệm vụ liên quan nhưng khác nhau**:

- **Conditional write:** quyết định có cho phép ghi dựa trên trạng thái hiện tại không.
- **Cache validation:** quyết định có dùng lại stored representation hay cần tải mới.
- **Cache invalidation:** ngăn tái sử dụng response đã lưu không còn hợp lệ sau thay đổi trạng thái.

## 14. HTTP/1.1, HTTP/2 và HTTP/3: status không đổi nghĩa

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request line, `Host` | Pseudo-header `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| `If-Match` | Field line kết thúc CRLF | Field `if-match` trong HEADERS (HPACK) | Field `if-match` trong HEADERS (QPACK) |
| JSON request body | Message body theo HTTP/1.1 framing | DATA frames trên stream | DATA frames trên QUIC request stream |
| `412` | Status line `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| `428` | Status line `HTTP/1.1 428 Precondition Required` | `:status: 428` | `:status: 428` |
| Ngữ nghĩa precondition | RFC 9110 / 6585 | **Không đổi** | **Không đổi** |

HTTP/1.1 request có thể được biểu diễn bằng CRLF:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-v3"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From B"}
```

Mỗi `\r\n` tượng trưng **hai byte CR và LF**. Dòng trống kết thúc header section; sau đó có 25 byte body theo `Content-Length`. `If-Match` không tham gia xác định framing, và `412`/`428` **không phải** dấu hiệu body bị truyền thiếu.

HTTP/2 và HTTP/3 không gửi request line văn bản HTTP/1.1 hay `Transfer-Encoding: chunked` kiểu HTTP/1.1. Tuy nhiên việc dùng TCP hay QUIC, nhiều stream đồng thời, hoặc nén header **không tự giải quyết lost update**; origin vẫn cần đánh giá điều kiện và ghi nhất quán.

## 15. Thực hành curl: chủ ý tạo 428 rồi 412

Các lệnh này dùng **server kiểm thử do bạn kiểm soát** tại `http://localhost:8080/guides/7`, được giả định có chính sách yêu cầu strong `If-Match` khi cập nhật. Không chạy lệnh ghi trên dữ liệu sản xuất khi chưa biết quyền và tác động.

### Bước 1. PUT không có điều kiện → kỳ vọng 428 theo chính sách ví dụ

```bash
curl --http1.1 -i -v -X PUT \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

Nếu server thực sự **bắt buộc** precondition như giả định, nó có thể trả `428`. Nếu server không có chính sách đó, nó có thể xử lý yêu cầu theo cách khác; **không kết luận công cụ curl bị lỗi**.

### Bước 2. GET để lấy ETag

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Ghi lại **ETag strong thực tế** do origin trả. Không dùng weak tag `W/"..."` làm `If-Match` với kỳ vọng sẽ khớp strong.

### Bước 3. PUT với ETag vừa đọc

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Thay `"guide-7-v3"` bằng giá trị origin thật sự cấp. Nếu tag vẫn khớp và request được phép, status thường là `2xx`.

### Bước 4. Lặp với ETag đã cũ → kỳ vọng 412

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-v3"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

Nếu ETag hiện tại đã đổi, server thường trả **`412`** và không ghi. Sau đó dùng `GET` để xác minh dữ liệu cuối.

**Lưu ý:** Mục tiêu là quan sát **một API thử nghiệm có chính sách rõ ràng**. Trên PowerShell, dùng `curl.exe` và điều chỉnh quoting thích hợp. Không đưa `Authorization`, cookie, token hay dữ liệu riêng tư vào trace công khai.

## 16. Java HttpClient: xử lý 428, 412 và cập nhật thành công

Ví dụ Java 11+ sau đọc tài nguyên để lấy ETag, sau đó gửi `PUT` có `If-Match`. Nó phân biệt các status, **không tự động bỏ điều kiện** sau một thất bại:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class ConditionalWriteStatusExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest read = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> initial = client.send(
                read, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (initial.statusCode() != 200) {
            System.out.println("GET failed: HTTP " + initial.statusCode());
            return;
        }

        String etag = initial.headers().firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag; consult API contract.");
            return;
        }

        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest write = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Giữ nguyên giá trị server cấp
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                write, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update succeeded.");
                break;
            case 412:
                System.out.println("Stale version: reload and resolve conflict.");
                break;
            case 428:
                System.out.println("Origin requires a suitable precondition.");
                // Xem hướng dẫn origin; không retry request cũ vô hạn.
                break;
            case 409:
                System.out.println("Business conflict; inspect API response.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn:** Đây là mã **client minh họa**, không tự tạo server, không bảo đảm origin thực thi compare-and-swap, không triển khai cache HTTP và không có giao diện merge xung đột. `428` có thể không xuất hiện nếu client đã gửi đúng precondition mà origin chấp nhận; handler vẫn cần thiết cho trường hợp chính sách khác hoặc request chưa đáp ứng.

## 17. Checklist chẩn đoán khi nhận 412/428

| Dấu hiệu | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| `PUT` không có If-Match → `428` | API yêu cầu conditional write | Đọc chính sách/response hướng dẫn, lấy validator |
| `PUT` có If-Match cũ → `412` | ETag hiện tại khác | `GET` lại, giải quyết xung đột |
| `If-Match: W/"v3"` không khớp | Weak tag không khớp theo strong comparison | Dùng strong ETag do origin cấp |
| Gửi `If-None-Match: *` khi URI đã có → `412` | Create-if-absent không thỏa | Kiểm tra tài nguyên, không ghi đè |
| `GET` có If-None-Match → `304` | Cache revalidation | Không nhầm với conditional write |
| `If-Unmodified-Since` không chặn hai lần ghi cùng giây | HTTP-date chỉ chính xác đến giây | Ưu tiên strong ETag/version thích hợp |
| `If-Match` đúng nhưng server vẫn ghi đè | Kiểm tra và ghi không nguyên tử | Transaction/CAS/optimistic locking |
| `428` bị CDN cache và trả lại nhiều lần | Vi phạm RFC 6585 | Cache **MUST NOT** lưu 428 |
| Bị `401`/`403` dù ETag đúng | Không có quyền truy cập | Kiểm tra authentication/authorization |
| Nhận `409` dù ETag khớp | Xung đột nghiệp vụ | Kiểm tra trạng thái/ràng buộc API |
| Retry sau timeout nhận `412` | Lần trước có thể đã ghi thành công | Đọc lại/đối soát, không suy chắc thất bại |
| Body thiếu byte, stream reset | Lỗi framing/transport | Kiểm tra `Content-Length`, kết nối, HTTP version |
| ETag gzip khác identity | Strong tag thuộc selected representation | Xem `Vary`, `Content-Encoding` |
| `428` nhưng API không nói cần gì | Thiếu hướng dẫn resubmit | Dựa vào API contract, đề xuất server trả hướng dẫn rõ |

**Quy trình kiểm tra:** (1) xác định method và URI; (2) xem API có bắt buộc precondition không; (3) đọc `If-Match`/`If-None-Match`/ngày; (4) xác định selected representation hiện tại; (5) áp dụng phép so và thứ tự chuẩn; (6) phân biệt `412`/`428`/`409`/`304`; (7) xem backend có ghi nhất quán không; (8) quyết định retry hoặc giải quyết xung đột.

## 18. Bài tập tự kiểm tra có đáp án

**Câu 1.** Client gửi `PUT` không có bất kỳ precondition nào tới API bắt buộc `If-Match`. Status nào phù hợp với chính sách?

**Đáp án:** **`428 Precondition Required`**. Origin yêu cầu một conditional request; nó nên giải thích cách gửi lại đúng.

**Câu 2.** Client gửi `If-Match: "v3"`, nhưng current strong ETag là `"v4"`. Status thường gặp?

**Đáp án:** **`412 Precondition Failed`**: strong comparison không khớp, thao tác vi phạm điều kiện không được thực hiện.

**Câu 3.** `412` và `428` khác nhau trong một câu?

**Đáp án:** `428` là **chưa đáp ứng yêu cầu có precondition theo chính sách**; `412` là **precondition đã được đánh giá và không thỏa**.

**Câu 4.** Một `428` có `Cache-Control: public, max-age=60`. Cache có được lưu không?

**Đáp án:** **Không.** RFC 6585 quy định response `428` **MUST NOT be stored by a cache**, bất kể không có hay có chỉ dẫn cache cố gắng làm khác đi.

**Câu 5.** Client có `ETag: W/"v3"`. Có thể bỏ `W/` rồi gửi `If-Match: "v3"`?

**Đáp án:** **Không.** Client không có quyền biến weak validator thành strong validator; chỉ dùng strong ETag origin thực sự cấp.

**Câu 6.** Vì sao `If-Match: *` không đủ để chống lost update dựa trên phiên bản đã đọc?

**Đáp án:** Nó chỉ kiểm tra **sự tồn tại của biểu diễn hiện tại**, không ràng buộc đúng phiên bản cụ thể.

**Câu 7.** `If-None-Match: *` có ích khi nào?

**Đáp án:** Khi muốn **chỉ tạo tài nguyên nếu chưa có biểu diễn hiện tại**, tránh ghi đè bản người khác vừa tạo.

**Câu 8.** Nếu `GET` với `If-None-Match` có tag khớp, response thường là `412`?

**Đáp án:** **Không.** Với `GET`/`HEAD`, điều kiện không thỏa thường dẫn tới **`304 Not Modified`**, không gửi representation content.

**Câu 9.** Nếu `PUT` với `If-None-Match: *` nhưng tài nguyên đã tồn tại, điều kiện thất bại thường trả gì?

**Đáp án:** **`412 Precondition Failed`**, không thực hiện ghi đè theo yêu cầu đó.

**Câu 10.** `If-Unmodified-Since` có giải quyết hoàn toàn các lần ghi xảy ra cùng một giây không?

**Đáp án:** **Không.** HTTP-date có độ phân giải giây, nên hai bản khác nhau có thể dùng cùng timestamp; strong `If-Match` được quản lý đúng thường phù hợp hơn.

**Câu 11.** Request có cả `If-Match` và `If-Unmodified-Since`. Origin ưu tiên điều kiện nào?

**Đáp án:** **`If-Match`**; `If-Unmodified-Since` bị bỏ qua khi `If-Match` có mặt.

**Câu 12.** Hai request cùng gửi `If-Match: "v3"` nhưng server kiểm tra rồi ghi ở hai bước tách rời. Còn nguy cơ gì?

**Đáp án:** **Race condition/lost update** vì cả hai có thể vượt qua kiểm tra trước khi một request ghi. Cần transaction, CAS hoặc optimistic locking nhất quán.

**Câu 13.** Server trả `409` dù current ETag vẫn khớp. Có nhất thiết server áp dụng sai precondition?

**Đáp án:** Không. Có thể request vi phạm **ràng buộc nghiệp vụ**, độc lập với việc ETag khớp.

**Câu 14.** Client nhận `412` nên lập tức gửi lại `PUT` không `If-Match`?

**Đáp án:** **Không.** Phải tải lại trạng thái hiện tại và giải quyết xung đột; bỏ điều kiện có thể gây lost update.

**Câu 15.** Sau timeout, client retry request với ETag cũ và nhận `412`. Có chắc lần trước không ghi?

**Đáp án:** Không. Lần trước có thể đã thành công và response bị mất; cần **đối soát** trước khi quyết định retry.

**Câu 16.** Chuyển `PUT` từ HTTP/1.1 sang HTTP/3 có khiến strong comparison khác đi?

**Đáp án:** **Không.** HTTP/3 thay framing/transport, ngữ nghĩa precondition vẫn được quy định tại RFC 9110.

**Câu 17.** `428` có phải một HTTP redirect yêu cầu client chuyển URL?

**Đáp án:** **Không.** Nó báo origin đòi request có điều kiện thích hợp; client cần thay đổi **precondition/request**, không tự động đổi URL.

**Câu 18.** Response `204` sau một `PUT` thành công có chứa JSON body không?

**Đáp án:** **Không.** `204 No Content` không có response content; không parse thành `null` hay `{}`.

## Ghi nhớ

- **`412 Precondition Failed`**: có precondition được đánh giá và **không thỏa**; phổ biến khi `If-Match` mang phiên bản stale.
- **`428 Precondition Required`**: origin **yêu cầu request có điều kiện theo chính sách**; một response `428` **MUST NOT được cache lưu** theo RFC 6585.
- Luồng an toàn để cập nhật: **`GET → strong ETag → PUT/PATCH + If-Match → 2xx nếu phù hợp, 412 nếu stale`**. Nếu request không có precondition mà API bắt buộc, có thể nhận `428`.
- **`If-Match` dùng strong comparison**. Weak tag `W/"..."` không khớp theo phép này; `If-Match: *` chỉ kiểm tra sự hiện diện, không bảo vệ phiên bản cụ thể.
- **`If-None-Match: *`** dùng để tạo khi chưa tồn tại; `If-None-Match` trên `GET` có thể dẫn đến `304` chứ không phải `412`.
- **`If-Unmodified-Since`** có thể bảo vệ ghi theo thời gian nhưng bị giới hạn độ phân giải một giây; `If-Match` được ưu tiên nếu cùng hiện diện.
- **Origin phải gắn kiểm tra precondition với cập nhật dữ liệu một cách nguyên tử/nhất quán**. Header không tự thay transaction.
- **`409` là xung đột trạng thái/nghiệp vụ, `304` là revalidation, `401/403` là xác thực/ủy quyền**; không coi tất cả là `412` hay `428`.
- Khi timeout và retry, **`412` không chứng minh lần ghi đầu thất bại**. Hãy đối soát trạng thái trước khi ghi tiếp.
- HTTP/1.1, HTTP/2 và HTTP/3 **dùng cùng HTTP semantics** cho `412`/`428`, dù framing, header encoding và transport khác nhau.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8 về validator, §13.1 về conditional requests, §13.2 về thứ tự đánh giá, §15.5.13 về **`412 Precondition Failed`**, §9.3.4 về `PUT`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): **§3 `428 Precondition Required`**, nghĩa của status, khuyến nghị giải thích cách gửi lại và lệnh cấm cache lưu response.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache freshness, `Vary`, validation và invalidation sau unsafe methods.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, field lines, CRLF, `Content-Length` và message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, stream và biểu diễn HTTP fields.
