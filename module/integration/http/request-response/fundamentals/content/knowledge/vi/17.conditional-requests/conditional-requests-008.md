# If-Unmodified-Since và điều kiện theo thời điểm thay đổi

Hai người cùng sửa một tài liệu trên ứng dụng Java. Người A lưu thay đổi lúc 09:04; người B vẫn đang chỉnh bản đã tải từ 09:00. Nếu B gửi `PUT` không mang thông tin về phiên bản đã đọc, server có thể vô tình **ghi đè thay đổi của A**. Đây là vấn đề *lost update* khi nhiều client cùng cập nhật một tài nguyên.

HTTP hỗ trợ một điều kiện dựa trên thời điểm: **`If-Unmodified-Since`**. Client gửi mốc thời gian đã biết và yêu cầu origin server **chỉ thực hiện method nếu biểu diễn được chọn chưa bị sửa đổi sau mốc ấy**. Nếu biểu diễn đã thay đổi sau mốc, server thông thường trả **`412 Precondition Failed`** và không thực hiện thao tác ghi vi phạm điều kiện.

Khác với `If-Modified-Since` thường dùng trong conditional `GET` để nhận `304 Not Modified` và tiết kiệm việc tải lại content, `If-Unmodified-Since` thường được dùng khi **cần tránh cập nhật dựa trên dữ liệu cũ**. Tuy nhiên, HTTP-date có độ phân giải một giây: hai lần sửa sát nhau có thể không được phân biệt. Vì vậy cần hiểu cả **lợi ích, giới hạn và cách thiết kế server thực thi điều kiện**.

**Mục tiêu bài học:**

1. Đọc `Last-Modified`, `If-Unmodified-Since`, method, URI, header, body và status trong cùng một cặp HTTP request–response.
2. Áp dụng đúng quy tắc so thời gian **trước hoặc bằng** so với **sau** mốc do client cung cấp.
3. Phân biệt `412` với `304`, `409`, `428`, `204` và lỗi truyền tải.
4. Hiểu thứ tự ưu tiên của `If-Match` và lý do strong ETag thường thích hợp hơn để tránh lost update.
5. Thiết kế thao tác kiểm tra điều kiện và ghi dữ liệu một cách **nhất quán/nguyên tử**.
6. Thực hành với HTTP trace, `curl`, Java HttpClient và các bài tập có đáp án.

## 1. Bối cảnh: một tài nguyên có thể thay đổi sau khi client đọc

Giả sử API có tài nguyên tại URI `https://api.example.test/guides/7`. Client A và client B cùng đọc bản hiện tại:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:01:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Body JSON dài **23 byte ASCII**. Response cung cấp hai mốc khác nhau:

| HTTP field | Mốc trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Date` | 09:01:00 GMT | Thời điểm phát sinh response theo ngữ nghĩa field `Date` |
| `Last-Modified` | 09:00:00 GMT | Thời điểm origin tin rằng **selected representation** sửa đổi lần cuối |
| `Content-Type` | `application/json` | Loại representation data mà client vừa nhận |
| `Content-Length` | `23` | Body thực sự được truyền dài 23 byte trong HTTP/1.1 response này |

Client có thể giữ mốc `Last-Modified` cùng dữ liệu đã đọc. Đó là một **validator dựa trên thời gian**, hữu ích cho conditional request tiếp theo.

### 1.1. Nếu không có điều kiện thì sao?

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /guides/7
    S-->>A: 200 + title=HTTP
    B->>S: GET /guides/7
    S-->>B: 200 + title=HTTP
    A->>S: PUT title=From A
    S-->>A: 204 No Content
    B->>S: PUT title=From B, không có điều kiện
    S-->>B: 204 No Content
    Note over S: Thay đổi của A có thể bị ghi đè
```

Đây **không phải** lỗi cú pháp HTTP hay lỗi TCP/QUIC. Cả hai request có thể hợp lệ và đều nhận response thành công. Sai ở chỗ server không biết B đang làm việc trên **một biểu diễn cũ**.

## 2. `If-Unmodified-Since` là gì?

`If-Unmodified-Since` là **request field** trong HTTP. Nó quy định một **precondition** đối với method:

> Chỉ thực hiện request method nếu selected representation của tài nguyên đích **chưa được sửa đổi sau** thời điểm nêu trong trường.

Ví dụ:

```http
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
```

Đây là **điều kiện**, không phải một yêu cầu đặt lịch chạy lúc 09:00 và không phải API cho phép lấy tài nguyên “tại thời điểm 09:00”. Client đang yêu cầu kiểm tra **trạng thái hiện tại** của selected representation so với mốc ấy.

| HTTP field | Chiều sử dụng | Vai trò |
| --- | --- | --- |
| `Last-Modified` | Response | Cho biết thời điểm sửa đổi cuối mà origin gắn cho selected representation |
| `If-Unmodified-Since` | Request | Yêu cầu chỉ thực hiện method nếu không có sửa đổi **sau** thời điểm đã biết |
| `If-Modified-Since` | Request | Thường kiểm chứng `GET`/`HEAD` xem có sửa đổi **sau** mốc để tránh tải lại |
| `ETag` | Response | Validator dựa trên entity tag do server cung cấp |
| `If-Match` | Request | Yêu cầu **strong comparison** với ETag hiện tại; thường dùng để chống lost update |

**Quy tắc nhớ nhanh:** `If-Unmodified-Since` quan tâm **“chưa sửa sau mốc”**; `If-Modified-Since` quan tâm **“có sửa sau mốc hay chưa”** khi đọc lại. Đảo hai trường sẽ đảo ý định ứng dụng.

### 2.1. Phạm vi kiểm tra là selected representation

Một URI có thể có nhiều biểu diễn do content negotiation: JSON/HTML, tiếng Việt/tiếng Anh, hoặc nội dung được mã hóa gzip/identity. HTTP điều kiện đánh giá trên **selected representation** theo ngữ nghĩa và phương thức tương ứng; không phải một “timestamp toàn cục” tự áp dụng cho mọi URI hoặc mọi biến thể.

Khi API hỗ trợ cập nhật cùng tài nguyên qua nhiều dạng biểu diễn, server cần thiết kế **cách xác định trạng thái và validator nhất quán**. Không dùng timestamp của một bản dịch hoặc một response khác để suy ra trạng thái hiện tại của mọi biểu diễn.

## 3. Định dạng HTTP-date: thời điểm phải được gửi đúng cú pháp

Giá trị của `If-Unmodified-Since` là một **HTTP-date**. Bên gửi phải tạo ngày theo định dạng IMF-fixdate:

```text
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
                     └───────────────────────────┘
                         HTTP-date
```

| Thành phần | Ví dụ | Cách đọc |
| --- | --- | --- |
| Thứ trong tuần | `Tue` | Thứ Ba |
| Ngày tháng năm | `10 Nov 2026` | Ngày 10 tháng 11 năm 2026 |
| Giờ phút giây | `09:00:00` | Thời điểm với **độ phân giải giây** |
| Múi giờ | `GMT` | Không tự thay bằng `UTC+7` hoặc tên múi giờ địa phương |

Không gửi `2026-11-10T09:00:00+07:00`, `now`, `yesterday` hay Unix timestamp như thể đó là IMF-fixdate. RFC 9110 có quy tắc tương thích cho những dạng HTTP-date lịch sử khi parse, nhưng **bên gửi mới** phải tạo đúng dạng chuẩn.

**Hướng dẫn client:** Hãy **lưu và gửi lại nguyên giá trị `Last-Modified`** từ origin khi có thể. Không lấy giờ hiện tại của máy client rồi tự cho rằng đó là thời điểm tài nguyên được sửa. Đồng hồ client và server có thể lệch nhau.

### 3.1. Độ phân giải một giây tạo ra giới hạn

Giả sử backend ghi:

```text
09:00:00.150 GMT  Bản v1 được lưu
09:00:00.820 GMT  Bản v2 được lưu
```

Nếu origin chuyển cả hai sự kiện thành `09:00:00 GMT` trong `Last-Modified`, hai bản dữ liệu khác nhau có thể mang **cùng một mốc HTTP-date**. Client B giữ mốc ấy rồi gửi `If-Unmodified-Since` có thể khiến server **không phát hiện được** một thay đổi xảy ra trong cùng giây nếu server chỉ dựa vào metadata thời gian bị làm tròn.

Đó là lý do **thời điểm sửa đổi không phải bộ đếm phiên bản tuyệt đối**. Một **strong ETag** được server quản lý đúng thường bảo vệ cập nhật đồng thời có yêu cầu chính xác cao tốt hơn.

## 4. Quy tắc so sánh thời gian: trước, bằng hay sau?

Đối với một selected representation có thông tin thời điểm sửa đổi phù hợp, có thể hiểu điều kiện như sau:

| Last-Modified hiện tại | `If-Unmodified-Since` | Biểu diễn đã sửa **sau** mốc? | Kết quả đánh giá |
| --- | --- | --- | --- |
| 08:59:00 GMT | 09:00:00 GMT | **Chưa** | Điều kiện **thỏa** |
| 09:00:00 GMT | 09:00:00 GMT | **Chưa** (bằng mốc) | Điều kiện **thỏa** |
| 09:00:01 GMT | 09:00:00 GMT | **Có** | Điều kiện **không thỏa** |
| 09:04:00 GMT | 09:00:00 GMT | **Có** | Điều kiện **không thỏa** |

Nói ngắn gọn:

```text
Last-Modified <= If-Unmodified-Since  → điều kiện thỏa
Last-Modified >  If-Unmodified-Since  → điều kiện không thỏa
```

Đây là **mô hình giải thích** khi điều kiện thời gian được đánh giá hợp lệ, không phải mã so sánh mà mọi server có thể áp dụng bất chấp các quy tắc khác. HTTP còn quy định **khi nào bỏ qua field**, **thứ tự precondition** và **trường hợp request vốn không có kết quả thích hợp nếu không có precondition**.

### 4.1. “Chưa sửa sau” bao gồm trường hợp bằng mốc

Nếu server ghi thời điểm sửa là 09:00:00 và client gửi mốc 09:00:00, điều kiện **thỏa** trong phép so sánh thời gian thông thường. **Không** dùng phép so nghiêm ngặt `Last-Modified < If-Unmodified-Since` khiến trường hợp **bằng nhau** bị từ chối sai.

Ngược lại, nếu Last-Modified là 09:00:01, tài nguyên **đã sửa sau mốc 09:00:00**, nên điều kiện không thỏa.

### 4.2. Nếu không có validator thời gian đáng tin?

Không tự khẳng định precondition đã thỏa chỉ vì client gửi một chuỗi ngày. Nếu origin không có dữ liệu thời gian đủ để đánh giá hoặc field không hợp lệ, server phải xử lý theo các quy tắc liên quan của HTTP thay vì **bịa một lần sửa đổi**.

Ở phía API client, nếu response không cung cấp `Last-Modified` thì **không tự tạo** mốc `If-Unmodified-Since` bằng đồng hồ local và tưởng rằng nó bảo vệ lost update. Hãy dùng **`If-Match` với ETag phù hợp** nếu API hỗ trợ, hoặc cơ chế kiểm soát phiên bản khác.

## 5. Luồng thành công: GET → PUT với If-Unmodified-Since

Client A đã đọc tài liệu ở mốc 09:00:00. Sau khi chỉnh sửa, A gửi:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

**Đọc request:**

- **`PUT`:** yêu cầu thay thế/tạo trạng thái tài nguyên đích theo ngữ nghĩa method và hợp đồng API.
- **`/guides/7`, `Host`:** xác định tài nguyên đích.
- **`If-Unmodified-Since`:** điều kiện so thời điểm sửa đổi của selected representation hiện tại.
- **`Content-Type`:** body được gửi dưới dạng JSON.
- **`Content-Length: 25`:** body `{"id":7,"title":"From A"}` chứa đúng **25 byte ASCII**.
- **Dòng trống trước JSON:** kết thúc header section của HTTP/1.1; 25 byte tiếp theo là body.

Giả sử origin xác định Last-Modified hiện tại vẫn là `09:00:00 GMT`, điều kiện **thỏa**. Nếu request còn hợp lệ về quyền truy cập, nội dung và ràng buộc nghiệp vụ, server có thể lưu thay đổi, sau đó trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204 No Content` biểu thị request thành công và **không có response content**. Trong HTTP/1.1, server **không gửi `Content-Length` trong response `204`**; dòng trống kết thúc header section cũng kết thúc message.

Server cũng có thể dùng một status thành công thích hợp khác, như `200` với kết quả, theo hợp đồng API. Không kết luận rằng chỉ `204` mới chứng minh điều kiện đã thỏa.

### 5.1. Đọc lại trạng thái sau cập nhật

Một `GET` tiếp theo có thể cho:

```http
HTTP/1.1 200 OK
Date: Tue, 10 Nov 2026 09:05:00 GMT
Last-Modified: Tue, 10 Nov 2026 09:04:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Ở đây mốc `Last-Modified` đã đổi thành 09:04:00 để phản ánh lần cập nhật. Đây là **một ví dụ giả định**; client không được tự suy rằng mọi lần `PUT` đều tạo mốc mới cách mốc cũ đúng một khoảng thời gian nhất định.

## 6. Luồng thất bại: client B giữ thời điểm cũ và nhận 412

Client B cũng đã tải bản lúc `09:00:00 GMT`. Sau khi A ghi thành công lúc 09:04, B mới gửi request thay thế dữ liệu bằng bản mình đang chỉnh:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Tại thời điểm server đánh giá request:

```text
Last-Modified hiện tại:  Tue, 10 Nov 2026 09:04:00 GMT
If-Unmodified-Since:    Tue, 10 Nov 2026 09:00:00 GMT
So sánh:                09:04:00 > 09:00:00
Kết quả precondition:   KHÔNG THỎA
```

Server thông thường đáp:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

**`412 Precondition Failed`** cho biết điều kiện HTTP đã được đánh giá và **không thỏa**; thao tác ghi vi phạm điều kiện không được thực hiện, ngoại trừ trường hợp đặc biệt mà chuẩn cho phép đối với thay đổi đã được áp dụng.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + Last-Modified 09:00
    B->>S: GET /guides/7
    S-->>B: 200 + Last-Modified 09:00
    A->>S: PUT + If-Unmodified-Since 09:00 + From A
    Note over S: Mốc hiện tại 09:00, điều kiện thỏa
    S-->>A: 204, lưu thay đổi lúc 09:04
    B->>S: PUT + If-Unmodified-Since 09:00 + From B
    Note over S: Mốc hiện tại 09:04, điều kiện thất bại
    S-->>B: 412 Precondition Failed
    Note over B: Đọc lại tài nguyên, giải quyết xung đột
```

### 6.1. Client cần làm gì sau 412?

1. **Không bỏ `If-Unmodified-Since` rồi gửi lại ngay request cũ.** Việc đó có thể ghi đè nội dung A vừa lưu.
2. **GET lại tài nguyên** với chính sách cache phù hợp để lấy biểu diễn hiện tại và validator mới.
3. **So sánh nội dung hiện tại với phần B đã chỉnh.** Tùy nghiệp vụ, hiển thị xung đột hoặc hợp nhất dữ liệu.
4. **Chỉ gửi một request ghi mới sau khi quyết định cách xử lý**, mang precondition tương ứng với bản hiện tại.
5. Nếu server cung cấp strong ETag phù hợp, cân nhắc dùng **`If-Match`** cho lần ghi tiếp theo.

Response `412` có thể có body giải thích lỗi theo API contract; ví dụ ở trên chọn body 0 byte. **`412` không phải `304`**, không có nghĩa client có thể tự phục vụ dữ liệu cũ từ cache như sau một lần revalidation thành công.

## 7. Vì sao điều kiện bằng thời gian không giải quyết mọi lost update?

Trường hợp ở phần trước cách nhau **bốn phút** nên timestamp theo giây phân biệt rõ. Nhưng điều đó không bảo đảm khi hai thay đổi diễn ra nhanh:

```text
09:00:00.100  Bản gốc được lưu.
09:00:00.200  A và B cùng GET, nhận Last-Modified 09:00:00 GMT.
09:00:00.450  A PUT thành công, cập nhật trạng thái.
09:00:00.800  B PUT với If-Unmodified-Since 09:00:00 GMT.
```

Nếu origin chỉ có Last-Modified **độ phân giải một giây** và cập nhật của A vẫn được biểu diễn là `09:00:00 GMT`, điều kiện của B có thể **trông như vẫn thỏa**. Kết quả là dữ liệu của A vẫn có nguy cơ bị ghi đè dù B đã gửi precondition.

Các nguyên nhân thường gặp:

| Nguồn hạn chế | Hệ quả |
| --- | --- |
| HTTP-date có độ phân giải giây | Hai thay đổi trong một giây có thể có cùng validator |
| Đồng hồ ở nhiều node lệch nhau | Timestamp của lần ghi mới không nhất thiết tăng đơn điệu |
| Metadata không cập nhật cùng dữ liệu | Giá trị Last-Modified có thể lỗi thời |
| Timestamp bị làm tròn, sao chép hoặc giữ từ bản cũ | Phiên bản khác nhau nhưng cùng mốc |
| Kiểm tra điều kiện và ghi tách rời | Race condition vẫn gây lost update |

**Khuyến nghị kỹ thuật:** Với dữ liệu cần cập nhật đồng thời chính xác, ưu tiên **strong ETag + `If-Match`** được server quản lý đúng, kết hợp thao tác ghi nguyên tử hoặc cơ chế phiên bản/transaction phù hợp. `If-Unmodified-Since` vẫn hữu ích khi ứng dụng chỉ có validator thời gian hoặc dữ liệu thay đổi ít, nhưng phải đánh giá giới hạn.

## 8. So sánh với If-Match, If-Modified-Since và If-None-Match

| Request field | Dữ liệu dùng để kiểm tra | Ý nghĩa | Tình huống điển hình | Khi precondition thất bại |
| --- | --- | --- | --- | --- |
| **`If-Unmodified-Since`** | HTTP-date | Chỉ xử lý nếu chưa sửa **sau** mốc | Conditional write dựa trên thời gian | Thường **`412`** |
| **`If-Match`** | ETag, **strong comparison** | Chỉ xử lý nếu biểu diễn hiện tại **khớp mạnh** validator | Tránh lost update chính xác hơn | Thường **`412`** |
| **`If-Modified-Since`** | HTTP-date | Với `GET`/`HEAD`, hỏi biểu diễn có sửa **sau** mốc không | Revalidation cache | **`304`** nếu chưa sửa sau mốc |
| **`If-None-Match`** | ETag, **weak comparison** | Chỉ xử lý nếu selected representation **không khớp** tag đã biết | Conditional GET; tạo khi chưa tồn tại | **`304`** với `GET`/`HEAD` hoặc **`412`** với method khác |

### 8.1. Cùng một mốc nhưng hai ý định ngược nhau

Giả sử Last-Modified của selected representation hiện tại là 09:04:00 và client biết mốc 09:00:00:

- `GET` với `If-Modified-Since: ...09:00:00 GMT`: biểu diễn **đã đổi sau mốc**, nên request đọc được xử lý thông thường; có thể trả **`200` với content mới**.
- `PUT` với `If-Unmodified-Since: ...09:00:00 GMT`: điều kiện **chưa sửa sau mốc** không thỏa, nên thường trả **`412`** và không ghi.

Không đảo tên hai field trong code và không dùng `If-Modified-Since` để bảo vệ `PUT`. Theo RFC 9110, `If-Modified-Since` chỉ được đánh giá cho `GET`/`HEAD`.

### 8.2. Strong ETag giải quyết giới hạn thời gian như thế nào?

Nếu origin tạo ETag `"guide-7-v3"` cho bản trước và `"guide-7-v4"` ngay khi dữ liệu biểu diễn thay đổi, một yêu cầu:

```http
If-Match: "guide-7-v3"
```

không còn khớp strong với `"guide-7-v4"`, **ngay cả khi hai thay đổi xảy ra trong cùng một giây**. Tuy nhiên, server phải tạo validator đúng và kiểm tra/ghi nhất quán; ETag không tự cấp quyền hay bảo đảm transaction.

Một weak tag `W/"guide-7-v3"` **không thể khớp trong phép strong comparison của `If-Match`**. Client không được tự xóa `W/` để biến weak tag thành strong.

## 9. Thứ tự precondition khi có cả If-Match và If-Unmodified-Since

Đây là một quy tắc quan trọng của RFC 9110: **Nếu request có `If-Match`, origin phải bỏ qua `If-Unmodified-Since`** khi đánh giá precondition.

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-v3"
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 26

{"id":7,"title":"HTTP v2"}
```

Request này có body **26 byte ASCII**. Server không được bỏ qua ETag không khớp rồi dùng mốc ngày có vẻ thuận lợi để chấp nhận thao tác ghi.

### 9.1. Thứ tự các điều kiện liên quan

| Thứ tự khái quát | Trường điều kiện | Ghi chú |
| --- | --- | --- |
| 1 | `If-Match` | Đánh giá trước, dùng strong comparison |
| 2 | `If-Unmodified-Since` | Đánh giá khi phù hợp **nếu không có `If-Match`** |
| 3 | `If-None-Match` | Dùng weak comparison, có quy tắc `304`/`412` tùy method |
| 4 | `If-Modified-Since` | Dành cho `GET`/`HEAD`; **bỏ qua** nếu có `If-None-Match` |
| 5 | `If-Range` | Xét riêng cùng `Range` khi việc xử lý range thích hợp |

Đây là **sơ đồ học tập** của thứ tự RFC 9110, không phải lời hứa mọi precondition đều được xét cho mọi request. Origin còn phải xác định request sẽ có kết quả gì **nếu không có điều kiện**; một request không được phép truy cập không tự biến thành `412` chỉ vì client gửi timestamp cũ.

### 9.2. Ngày không hợp lệ hoặc request thiếu thông tin thời gian

Khi giá trị `If-Unmodified-Since` **không phải HTTP-date hợp lệ**, bên nhận phải **bỏ qua field** theo quy tắc; không tự trả `412` chỉ vì không parse được giá trị.

Ví dụ sai:

```http
If-Unmodified-Since: yesterday
```

Nếu muốn server **bắt buộc có precondition để ghi**, API cần một chính sách rõ ràng và chọn cách phản hồi thích hợp khi thiếu/không đáp ứng điều kiện, thay vì dựa vào một field không hợp lệ để ngầm bảo vệ dữ liệu.

## 10. Server phải kiểm tra và ghi nhất quán, không chỉ so ngày rồi ghi sau

Ngay cả khi mốc Last-Modified **đủ phân biệt hai phiên bản**, server vẫn có thể gây lost update nếu thao tác kiểm tra và cập nhật không đồng bộ:

```text
T0: A đọc Last-Modified = 09:00, so điều kiện -> thỏa.
T1: B đọc Last-Modified = 09:00, so điều kiện -> thỏa.
T2: A ghi bản "From A", sửa trạng thái thành phiên bản mới.
T3: B ghi bản "From B", dựa trên phép so ở T1.
Kết quả: dữ liệu của A vẫn bị ghi đè.
```

**Giải pháp nằm ở thiết kế server và hệ lưu trữ**. Việc xác nhận precondition và cập nhật trạng thái cần được tổ chức nhất quán/atomic đối với các thao tác cạnh tranh.

### 10.1. Một mẫu dùng compare-and-swap với version nội bộ

Nếu database có cột version và API ánh xạ validator thích hợp vào version đó, một thao tác cập nhật có điều kiện có thể trông như:

```sql
-- Ví dụ ý tưởng, các tham số :... được truyền từ tầng truy cập dữ liệu
UPDATE guides
SET title = :new_title,
    version = version + 1,
    modified_at = :new_modified_at
WHERE id = :guide_id
  AND version = :expected_version;
```

Nếu ảnh hưởng đúng **một hàng**, phép kiểm tra version và cập nhật xảy ra trong cùng một thao tác của database. Nếu **không cập nhật hàng nào**, ứng dụng cần xác định nguyên nhân phù hợp: dữ liệu đã đổi, tài nguyên không tồn tại hoặc điều kiện khác. Với precondition `If-Unmodified-Since` thực sự không thỏa, server thường trả `412`.

**Không được coi SQL ở trên là phép triển khai trực tiếp đầy đủ của If-Unmodified-Since.** Server phải xác định trạng thái/version được bảo vệ đúng với điều kiện HTTP-date của selected representation. Với timestamp một giây, việc chỉ so `modified_at` bị làm tròn không tự phát hiện hai phiên bản trong cùng giây. **Version/CAS mạnh hơn** có thể được dùng như lớp bảo vệ bổ sung; trong API có yêu cầu chính xác cao, nên thiết kế strong ETag và `If-Match` rõ ràng.

### 10.2. Cơ chế bảo vệ nghiệp vụ vẫn cần thiết

`If-Unmodified-Since` không thay thế:

- **Xác thực và ủy quyền:** client không có quyền ghi không thể vượt qua `403` chỉ nhờ một timestamp khớp.
- **Validation:** JSON đúng loại, dữ liệu hợp lệ, ràng buộc độ dài và trạng thái vẫn cần kiểm tra.
- **Transaction/locking:** cập nhật nhiều hàng hoặc nhiều hệ thống cần cơ chế nhất quán phù hợp.
- **Idempotency/retry:** các lần gửi lại sau timeout có thể cần idempotency key và cơ chế đối soát riêng.

HTTP quy định **ngữ nghĩa precondition**, không tự đảm bảo hệ lưu trữ thực hiện đúng mọi thao tác song song.

## 11. Phân biệt status 412, 428, 409, 204 và 304

| Status | Ý nghĩa chính | Quan hệ với If-Unmodified-Since |
| --- | --- | --- |
| **`204 No Content`** | Thao tác thành công, không gửi response content | Có thể trả sau `PUT` thành công khi điều kiện thỏa |
| **`200 OK`** | Request thành công, có thể trả representation kết quả | Có thể trả khi thao tác phù hợp thành công |
| **`412 Precondition Failed`** | Một precondition trong request đã không thỏa | **Kết quả thông thường khi mốc hiện tại muộn hơn mốc client gửi** |
| **`428 Precondition Required`** | Origin yêu cầu client gửi precondition theo chính sách | Có thể dùng khi request ghi thiếu điều kiện cần thiết |
| **`409 Conflict`** | Request xung đột với trạng thái hiện tại của tài nguyên | Có thể là xung đột nghiệp vụ dù precondition thời gian thỏa |
| **`304 Not Modified`** | Revalidation của `GET`/`HEAD`; không mang response content | **Không phải** kết quả thông thường của `If-Unmodified-Since` thất bại |
| **`401/403`** | Không xác thực/không được phép theo các quy tắc liên quan | Precondition không cấp quyền truy cập |
| **`404 Not Found`** | Không có biểu diễn hiện tại hoặc server không muốn tiết lộ | Không tự ép thành `412` nếu request vốn không có kết quả thích hợp |

### 11.1. Khi API yêu cầu client bắt buộc gửi điều kiện

Một API có chính sách “mọi request cập nhật phải mang precondition được chấp nhận” có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

`428` được định nghĩa trong **RFC 6585**. **`428` khác `412`**: một bên liên quan đến **thiếu điều kiện theo chính sách**, bên kia là **điều kiện đã được đánh giá nhưng không thỏa**.

### 11.2. Khi đã áp dụng thao tác nhưng response bị mất

Ví dụ A gửi `PUT`, server ghi thành công, nhưng TCP/QUIC bị ngắt trước khi A nhận response. Nếu A gửi lại request cũ, timestamp cũ có thể không còn thỏa và A nhận `412`.

**`412` sau retry không chứng minh lần ghi đầu chưa thành công.** Cần đọc lại trạng thái hoặc dùng cơ chế đối soát/idempotency phù hợp. RFC 9110 còn cho phép **ngoại lệ hẹp** khi origin xác minh tác động được yêu cầu **đã được áp dụng** và có thể trả kết quả 2xx theo các điều kiện chuẩn; điều đó không cho phép client tự bỏ precondition để retry vô điều kiện.

## 12. Cache và content negotiation không thay thế điều kiện ghi

### 12.1. Revalidation đọc khác cập nhật ghi

Cache có thể dùng:

```http
GET /guides/7 HTTP/1.1
Host: api.example.test
If-Modified-Since: Tue, 10 Nov 2026 09:00:00 GMT

```

Nếu biểu diễn chưa đổi, server có thể trả `304 Not Modified` và cache dùng response đã lưu phù hợp. Mục đích là **tránh truyền lại content**, không phải xác nhận quyền ghi.

Với thao tác ghi:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT
Content-Type: application/json
Content-Length: 26

{"id":7,"title":"HTTP v2"}
```

Mục đích là **chỉ thay đổi trạng thái nếu chưa bị sửa sau mốc**. Khi precondition thất bại, kết quả thường là `412` và không thực hiện ghi.

### 12.2. Vary và selected representation

Giả sử server hỗ trợ:

```http
Vary: Accept, Accept-Language
```

Các request chọn JSON tiếng Việt, HTML tiếng Anh hoặc một content coding khác có thể nhận **những selected representations khác nhau**. Một mốc `Last-Modified` của một bản không đương nhiên là validator cho tất cả biến thể.

Đặc biệt, trong API ghi dữ liệu, hãy thiết kế precondition ở một phạm vi **đúng với tài nguyên và trạng thái ứng dụng cần bảo vệ**; tránh để client dùng một timestamp của response không liên quan rồi vô tình vượt qua hoặc thất bại điều kiện.

### 12.3. Thay đổi từ unsafe method và cache

Khi `PUT`, `PATCH` hoặc method không an toàn khác thành công, các cache liên quan phải xét quy tắc **invalidation** theo RFC 9111. Một response ghi có `204` không tự khiến mọi browser/CDN trên mọi chặng lập tức có nội dung mới nếu hệ thống chưa áp dụng đúng quy tắc cache.

## 13. Cùng ngữ nghĩa trên HTTP/1.1, HTTP/2 và HTTP/3

`If-Unmodified-Since` thuộc ngữ nghĩa của HTTP theo RFC 9110. Nó không thay đổi ý nghĩa khi hệ thống chuyển phiên bản giao thức.

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method, target | Request line và `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| `If-Unmodified-Since` | Field line với CRLF | Field `if-unmodified-since` trong HEADERS (HPACK) | Field trong HEADERS (QPACK) |
| JSON request body | Message body theo HTTP/1.1 framing | DATA frames trên HTTP/2 stream | DATA frames trên QUIC stream |
| Status `412` | Status line `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Status `204` | Status line `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| Độ phân giải HTTP-date | **Giây** | **Giây** | **Giây** |
| Ý nghĩa lost update/precondition | RFC 9110 | **Giữ nguyên** | **Giữ nguyên** |

Ở cấp byte, HTTP/1.1 request `PUT` có thể hiển thị:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From A"}
```

`\r\n` đại diện cho **hai byte CR và LF**; dòng trống kết thúc header section. Sau đó có **25 byte body**, không phải “đọc đến khi gặp dấu xuống dòng tiếp theo”.

HTTP/2 và HTTP/3 không truyền nguyên request line dạng text HTTP/1.1. Chúng biểu diễn các trường điều khiển và content bằng HEADERS/DATA frames trên stream, nhưng **không có status mới hoặc quy tắc so thời điểm mới** chỉ vì dùng QUIC.

## 14. Thực hành với curl

Các lệnh dùng endpoint **giả định** tại `http://localhost:8080/guides/7`; chỉ chạy khi có server thử nghiệm hỗ trợ các field điều kiện này. Không thực hiện `PUT` trên dữ liệu quan trọng trước khi xác nhận quyền và tác động.

### 14.1. Bước 1: quan sát Last-Modified

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Tìm response field `Last-Modified` và lưu đúng giá trị. Nếu server không cung cấp field này, không tự đoán từ thời gian hiện tại của máy.

### 14.2. Bước 2: PUT có điều kiện theo ngày

```bash
curl --http1.1 -i -v -X PUT \
  -H 'If-Unmodified-Since: Tue, 10 Nov 2026 09:00:00 GMT' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Thay mốc ngày bằng `Last-Modified` thực tế đã đọc. Nếu server chưa cập nhật biểu diễn sau mốc, request có thể thành công. Nếu đã cập nhật, nó thường trả `412`.

### 14.3. Bước 3: mô phỏng tình huống xung đột

1. Mở hai terminal A và B, cùng gọi `GET` rồi ghi nhận **cùng mốc Last-Modified**.
2. A gửi `PUT` với mốc ấy và nội dung `From A`, kiểm tra status.
3. B gửi `PUT` với **mốc cũ** và nội dung `From B`.
4. Nếu A làm thay đổi Last-Modified sang **một giây khác** và server kiểm tra đúng, B thường nhận `412`.
5. Gọi `GET` cuối cùng để xem nội dung A còn được giữ không.

**Cảnh báo khi kiểm thử:** Nếu cả hai lần ghi xảy ra trong **cùng một giây**, Last-Modified có thể không phát hiện được tranh chấp. Đây chính là hạn chế cần quan sát. Không đánh đồng việc A và B đều thành công với việc cơ chế chống lost update đã hoạt động chính xác.

Trên Windows PowerShell, dùng `curl.exe` và điều chỉnh quoting JSON/header phù hợp với shell. Không chia sẻ log chứa `Authorization`, cookie hoặc token.

## 15. Java 11+: GET lấy mốc ngày, PUT với If-Unmodified-Since

Chương trình dưới đây đọc `Last-Modified` từ `GET`, sau đó gửi `PUT` kèm điều kiện ngày. Nó phân biệt **thành công**, **precondition không thỏa**, và **các status khác**; không tự động bỏ điều kiện để retry.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class IfUnmodifiedSinceExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest get = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> original = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
        if (original.statusCode() != 200) {
            System.out.println("Read failed: HTTP " + original.statusCode());
            return;
        }

        String lastModified = original.headers()
                .firstValue("Last-Modified")
                .orElse(null);
        if (lastModified == null) {
            System.out.println("No Last-Modified; need another version guard.");
            return;
        }

        // Doan JSON nay chi phu hop voi API minh hoa.
        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Unmodified-Since", lastModified)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update succeeded.");
                break;
            case 412:
                System.out.println("Stale data: reload and resolve conflict.");
                // Khong bo precondition roi gui lai request cu!
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            case 409:
                System.out.println("Business/state conflict; inspect API response.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn của demo:** Client chỉ gửi điều kiện; code không bảo đảm origin thực hiện kiểm tra/ghi nguyên tử, không xử lý tất cả media types, retry, cache hoặc merge xung đột. Nếu API cung cấp strong ETag, nên cân nhắc `If-Match` để bảo vệ chính xác hơn.

## 16. Checklist debug và các sai lầm thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `PUT` trả `412` | Origin đã sửa biểu diễn sau mốc client biết | Đọc lại `Last-Modified`/biểu diễn hiện tại, xử lý xung đột |
| `PUT` trả `204` nhưng vẫn mất thay đổi của người khác | Cùng giây hoặc server không kiểm tra/ghi nhất quán | So timestamp độ phân giải giây, transaction, version/CAS |
| `If-Unmodified-Since: yesterday` không ngăn ghi | Giá trị không phải HTTP-date hợp lệ nên bị bỏ qua | Dùng HTTP-date do origin phát |
| Client lấy giờ local làm mốc | Đồng hồ client lệch origin | Giữ nguyên `Last-Modified` của response |
| Client gửi cả `If-Match` và `If-Unmodified-Since` | Điều kiện ngày bị bỏ qua | Kiểm tra kết quả strong comparison của `If-Match` |
| `GET` có `If-Modified-Since` trả `304` | Đó là revalidation, không phải ghi | Phân biệt hai trường điều kiện có chữ “Modified” |
| `PUT` thiếu precondition trả `428` | API bắt buộc gửi điều kiện | Đọc chính sách, dùng validator thích hợp |
| ETag mạnh có sẵn nhưng client chỉ dùng ngày | Bỏ qua cơ chế chính xác hơn | Ưu tiên `If-Match` khi chống lost update |
| Bản JSON/HTML khác nhau dùng lẫn timestamp | Sai phạm vi selected representation | Xem `Vary`, `Accept` và ngữ nghĩa endpoint |
| Timeout rồi retry với mốc cũ, nhận `412` | Lần đầu có thể đã ghi thành công | Đọc lại trạng thái, đối soát tác động |
| API trả `409` dù mốc ngày không đổi | Xung đột nghiệp vụ | Xem validation và API contract |
| Body JSON bị cắt ở client | Framing/kết nối hoặc stream reset | Kiểm tra Content-Length, HTTP version, transport |
| Response `204` không có JSON | Đây là status không có content | Không parse body thành `null` hoặc `{}` |

**Trình tự đọc trace:** (1) method và target URI → (2) `Last-Modified` của lần đọc trước → (3) `If-Unmodified-Since` trong request ghi → (4) selected representation hiện tại → (5) kiểm tra có `If-Match` ưu tiên cao hơn không → (6) so thời điểm → (7) xác định server có ghi nguyên tử không → (8) đọc status và xử lý response/body đúng ngữ nghĩa.

## 17. Bài tập tự kiểm tra có đáp án

**Câu 1.** `If-Unmodified-Since` là request field hay response field?

**Đáp án:** Là **request field**. Client gửi điều kiện dựa trên mốc thời gian, thường lấy từ response field `Last-Modified` của lần đọc trước.

**Câu 2.** Last-Modified hiện tại là 09:00:00, If-Unmodified-Since là 09:00:00. Điều kiện có thỏa không?

**Đáp án:** **Thỏa**, trong phép so ngày thích hợp; biểu diễn không bị sửa **sau** mốc đó. Trường hợp bằng mốc được chấp nhận.

**Câu 3.** Last-Modified hiện tại là 09:04:00, If-Unmodified-Since là 09:00:00. Một `PUT` có precondition ấy thường nhận gì?

**Đáp án:** Điều kiện **không thỏa**; thường **`412 Precondition Failed`**, không thực hiện cập nhật vi phạm điều kiện.

**Câu 4.** Một client gửi `If-Unmodified-Since: now`. Có được xem là một mốc thời gian hợp lệ không?

**Đáp án:** **Không.** `now` không phải HTTP-date; bên nhận **bỏ qua field không hợp lệ** theo RFC.

**Câu 5.** Tại sao không nên dùng giờ hiện tại của máy client thay cho Last-Modified?

**Đáp án:** Đồng hồ client có thể lệch origin và thời điểm hiện tại **không chứng minh** biểu diễn đã được sửa lần cuối vào lúc ấy.

**Câu 6.** Vì sao hai cập nhật trong cùng một giây vẫn có thể gây lost update khi dùng điều kiện thời gian?

**Đáp án:** HTTP-date chỉ có **độ phân giải giây**; hai trạng thái khác nhau có thể có cùng Last-Modified, làm phép so không phát hiện được bản mới.

**Câu 7.** Client có cả ETag mạnh và Last-Modified. Với cập nhật cần độ chính xác cao, nên dùng cách nào?

**Đáp án:** Thường ưu tiên **`If-Match` với strong ETag** do origin quản lý đúng, kết hợp cơ chế ghi nhất quán/nguyên tử.

**Câu 8.** Nếu request có cả `If-Match` và `If-Unmodified-Since`, điều kiện nào được ưu tiên?

**Đáp án:** **`If-Match`**; origin bỏ qua `If-Unmodified-Since` theo thứ tự precondition của RFC 9110.

**Câu 9.** Client gửi `GET` với `If-Modified-Since` và nhận `304`. Có tương đương với `PUT` có `If-Unmodified-Since` bị `412` không?

**Đáp án:** **Không.** `304` thuộc cơ chế revalidation của `GET`/`HEAD`; `412` báo một precondition thất bại, thường được dùng để ngăn thao tác ghi.

**Câu 10.** API trả `428` thay vì `412` khi request ghi thiếu điều kiện. Khác nhau ở đâu?

**Đáp án:** `428` biểu thị server **yêu cầu phải có precondition** theo chính sách; `412` là precondition đã được đánh giá **không thỏa**.

**Câu 11.** Nếu client B nhận `412`, nên tự xóa field điều kiện và retry ngay?

**Đáp án:** **Không.** Cần đọc lại trạng thái, xem thay đổi của người khác và giải quyết xung đột; xóa điều kiện có thể gây lost update.

**Câu 12.** Server có If-Unmodified-Since nhưng kiểm tra timestamp và cập nhật database ở hai thao tác tách rời. Còn nguy cơ gì?

**Đáp án:** **Race condition**: một request khác có thể ghi giữa lần kiểm tra và lần ghi, gây lost update. Cần transaction/CAS/versioning nhất quán.

**Câu 13.** Vì sao `204 No Content` sau `PUT` không nên được parse thành JSON `null`?

**Đáp án:** Vì status `204` **không có response content**; nó không gửi một JSON document `null` hay `{}`.

**Câu 14.** `Last-Modified` có thể dùng làm ngày hết hạn cache thay cho `Cache-Control` không?

**Đáp án:** Không. `Last-Modified` là metadata/validator về thời điểm sửa đổi; **freshness** là khái niệm riêng theo RFC 9111.

**Câu 15.** Chuyển request từ HTTP/1.1 sang HTTP/3 có làm phép so thời điểm chính xác tới mili giây?

**Đáp án:** Không. Các trường điều kiện giữ nguyên ngữ nghĩa HTTP-date với **độ phân giải giây**; chỉ thay cách truyền fields/content trên stream.

**Câu 16.** Khi client retry sau timeout và nhận `412`, có chắc lần ghi đầu thất bại không?

**Đáp án:** Không. Lần ghi đầu có thể đã thành công nhưng response bị mất. Hãy đọc lại trạng thái hoặc áp dụng cơ chế đối soát/idempotency thích hợp.

## Ghi nhớ

- **`If-Unmodified-Since` kiểm tra rằng selected representation chưa sửa đổi sau mốc client gửi**. Khi điều kiện được đánh giá và thất bại, origin thường trả **`412 Precondition Failed`**.
- Giá trị field là **HTTP-date** (IMF-fixdate khi gửi), thường lấy từ `Last-Modified`. Đừng tự lấy giờ local làm validator.
- Trong so sánh thời gian thông thường, **Last-Modified sớm hơn hoặc bằng mốc** thì điều kiện thỏa; **muộn hơn mốc** thì không thỏa.
- **Độ phân giải giây, clock skew và metadata không nhất quán** có thể khiến hai phiên bản khác nhau vẫn có cùng Last-Modified. Vì vậy, với thao tác ghi quan trọng, **strong ETag + `If-Match`** thường đáng tin cậy hơn.
- Nếu có **`If-Match`**, origin **bỏ qua `If-Unmodified-Since`**; không đánh giá các điều kiện tùy ý theo thứ tự tiện lợi.
- **Server phải kiểm tra điều kiện và ghi dữ liệu nhất quán/nguyên tử.** HTTP không tự cung cấp transaction hay giải quyết xung đột nghiệp vụ.
- **`412` khác `428` (thiếu precondition theo chính sách), `409` (xung đột nghiệp vụ) và `304` (cache revalidation)**.
- HTTP/1.1, HTTP/2 và HTTP/3 **giữ cùng ngữ nghĩa `If-Unmodified-Since`**; thay framing và transport không thay độ phân giải HTTP-date.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): §8.8.2 về `Last-Modified`; **§13.1.4 về `If-Unmodified-Since`**; §13.1.1 về `If-Match`; §13.2 về đánh giá precondition; §15.5.13 về `412`.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Vary`, cache freshness, revalidation và invalidation sau unsafe methods.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, header section, CRLF và Content-Length framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames và streams.
