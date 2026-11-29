# Ngăn mất cập nhật (lost update) bằng yêu cầu có điều kiện

Trong một ứng dụng client–server, hai người có thể mở cùng một biểu mẫu, chỉnh sửa độc lập và lưu ở những thời điểm khác nhau. Nếu server chỉ xử lý request ghi theo thứ tự nhận được, **lần ghi sau có thể âm thầm xóa kết quả của lần ghi trước**. Tình huống đó gọi là **mất cập nhật (lost update)**.

HTTP có một cơ chế rất phù hợp để giảm rủi ro này: **conditional request**, đặc biệt là `If-Match` với **strong ETag**. Client đọc biểu diễn tài nguyên và validator, sau đó yêu cầu server chỉ thực hiện `PUT`, `PATCH` hoặc thao tác phù hợp nếu **biểu diễn hiện tại vẫn khớp phiên bản đã đọc**. Khi điều kiện không thỏa, kết quả thường là **`412 Precondition Failed`** thay vì ghi đè dữ liệu.

Tuy nhiên, việc gửi thêm một HTTP field **chưa đủ**. Server phải đánh giá precondition **gắn chặt với thao tác ghi**, thông qua transaction, optimistic locking, compare-and-swap (CAS) hoặc cơ chế tương đương. Bài học kết nối ngữ nghĩa HTTP qua URL, method, status, headers, body, cache, content negotiation và phiên bản giao thức với vấn đề đồng thời ở backend Java.

**Kết quả cần đạt:** Nhận diện lost update; theo dõi trọn vẹn hai client cạnh tranh; chọn `If-Match`, `If-Unmodified-Since` hoặc `If-None-Match: *` đúng mục đích; thiết kế cập nhật nguyên tử; xử lý `412`, `428` và retry an toàn; thực hành bằng HTTP, SQL, Java và `curl`.

## 1. Lost update là vấn đề gì?

Giả sử tài nguyên `/guides/7` đang có nội dung:

```json
{"id":7,"title":"HTTP"}
```

Hai client A và B cùng đọc biểu diễn ấy:

1. A gọi `GET /guides/7`; màn hình hiển thị `HTTP`.
2. B gọi `GET /guides/7`; màn hình cũng hiển thị `HTTP`.
3. A sửa tên thành `From A` và gửi `PUT`. Server lưu thành công.
4. B, vẫn chỉnh từ bản cũ, sửa tên thành `From B` rồi gửi `PUT`.
5. Nếu server chấp nhận request của B mà không kiểm tra phiên bản, thay đổi `From A` của A **bị ghi đè**.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Server
    A->>S: GET /guides/7
    S-->>A: 200 + title HTTP
    B->>S: GET /guides/7
    S-->>B: 200 + title HTTP
    A->>S: PUT title From A
    S-->>A: 204 thành công
    B->>S: PUT title From B, không kèm điều kiện
    S-->>B: 204 thành công
    Note over S: Thay đổi của A bị mất
```

Hai response `204` đều có thể là **thành công về HTTP**, nhưng kết quả **không đúng kỳ vọng cộng tác** của người dùng. Đây là lỗi nhất quán dữ liệu, **không tự động là lỗi mạng**, timeout, JSON sai hoặc status `5xx`.

### 1.1. Vì sao idempotency của PUT không giải quyết vấn đề?

`PUT` là **idempotent** theo HTTP semantics: lặp lại *cùng một* request có cùng hiệu ứng dự định như một lần gửi, xét ở cấp method. Nhưng A và B gửi **hai request với hai nội dung khác nhau**, và mỗi người có thể đã đọc một phiên bản cũ. Idempotency không cung cấp khóa ghi, transaction hoặc chính sách phát hiện xung đột giữa hai client.

Vì vậy:

- **Không có conditional request:** server có thể áp dụng cả hai và tạo lost update.
- **Có conditional request nhưng server xử lý không nhất quán:** vẫn có nguy cơ lost update do race condition.
- **Có precondition phù hợp và server thực thi nguyên tử:** request dựa trên phiên bản lỗi thời bị phát hiện, tránh ghi đè âm thầm.

### 1.2. Mục tiêu không nhất thiết là từ chối mọi cập nhật song song

Hai client có thể sửa những trường **không xung đột**; ứng dụng có thể cho phép merge theo quy tắc nghiệp vụ. Mục tiêu của precondition là **không tự động áp dụng một thao tác dựa trên trạng thái không còn đúng**. Sau khi phát hiện xung đột, ứng dụng có thể hỏi người dùng, hợp nhất có kiểm soát hoặc thực hiện một yêu cầu mới trên phiên bản cập nhật.

## 2. Conditional request bảo vệ cập nhật như thế nào?

Ý tưởng cốt lõi:

```text
Lúc đọc:
  GET /guides/7
  <- 200 OK + ETag: "guide-7-r8" + representation

Lúc ghi:
  PUT /guides/7
  If-Match: "guide-7-r8"
  + representation được chỉnh sửa

Server:
  Nếu phiên bản hiện tại vẫn khớp mạnh -> có thể thực hiện ghi.
  Nếu đã đổi sang phiên bản khác        -> thường trả 412, không ghi.
```

`If-Match` là một **request precondition**. Nó không biến `PUT` thành một method mới; HTTP vẫn xét phương thức và tài nguyên đích, nhưng server phải kiểm tra điều kiện thích hợp trước khi thực hiện thay đổi trạng thái.

| Thành phần | Ví dụ | Vai trò trong kiểm soát đồng thời |
| --- | --- | --- |
| Target URI | `https://api.example.test/guides/7` | Xác định tài nguyên đích |
| Request method | `PUT` hoặc `PATCH` | Thể hiện thao tác cập nhật mong muốn |
| Response validator | `ETag: "guide-7-r8"` | Dấu hiệu phiên bản của selected representation khi đọc |
| Request precondition | `If-Match: "guide-7-r8"` | Chỉ thực hiện method nếu ETag hiện tại khớp mạnh |
| Request content | JSON được sửa | Dữ liệu đề nghị ghi |
| Kết quả | `2xx` hoặc `412` thường gặp | Thành công hoặc từ chối ghi dựa trên phiên bản cũ |

**Validator không phải quyền truy cập.** Dù client có ETag chính xác, origin vẫn phải kiểm tra xác thực, ủy quyền, cú pháp request và ràng buộc nghiệp vụ. `If-Match` không thay thế `Authorization`.

## 3. Chuẩn bị: GET và strong ETag từ origin

Client A và B đều lấy biểu diễn ban đầu:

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
ETag: "guide-7-r8"
Cache-Control: no-cache
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Đọc thông điệp:

- `GET` yêu cầu representation của tài nguyên được chỉ ra bởi request target và authority.
- `200 OK` là response thành công thông thường, có JSON content.
- Body `{"id":7,"title":"HTTP"}` gồm đúng **23 byte ASCII**; không tính newline trang trí của khối Markdown.
- `ETag: "guide-7-r8"` là **strong entity tag** theo cú pháp: không có tiền tố `W/`.
- `Cache-Control: no-cache` **không đồng nghĩa `no-store`**: khi một cache được phép lưu, nó vẫn phải xác thực lại trước khi tái sử dụng theo phạm vi chỉ dẫn.

Client ghi nhớ **cả dữ liệu mà người dùng đang chỉnh và validator đã nhận**. Đừng chỉ lưu body rồi suy ETag mới bằng cách tự tăng `r8` thành `r9`: entity tag là giá trị **opaque** do server cấp.

### 3.1. Strong ETag khác weak ETag thế nào?

```http
ETag: "guide-7-r8"
```

là **strong tag**. Ngược lại:

```http
ETag: W/"guide-7-r8"
```

là **weak tag**. Đây là hai ví dụ riêng, không phải hai field cùng tồn tại trong một response.

Strong validator phải thay đổi khi representation data thay đổi theo yêu cầu strong validator của HTTP. Weak validator có thể cho phép coi các biểu diễn khác byte nhưng tương đương ý nghĩa là cùng nhóm kiểm chứng.

**`If-Match` dùng strong comparison**: hai tag chỉ khớp khi **cả hai đều strong** và phần opaque giống hệt nhau. Nếu một phía là weak, kết quả **không khớp mạnh**, kể cả khi chữ bên trong dấu nháy giống nhau.

| ETag hiện tại | Tag client gửi trong `If-Match` | Strong comparison |
| --- | --- | --- |
| `"r8"` | `"r8"` | **Khớp** |
| `"r8"` | `"r9"` | Không khớp |
| `W/"r8"` | `"r8"` | Không khớp |
| `"r8"` | `W/"r8"` | Không khớp |
| `W/"r8"` | `W/"r8"` | Không khớp |
| `"R8"` | `"r8"` | Không khớp |

Đừng xóa tiền tố `W/`, dấu nháy, hoặc chuyển chữ hoa thành chữ thường. Một client không thể tự “nâng cấp” weak validator thành strong validator.

## 4. Luồng A cập nhật đúng phiên bản và được chấp nhận

A muốn thay toàn bộ biểu diễn bằng tên mới `From A`:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From A"}
```

Các phần phải đọc cùng nhau:

1. **`PUT`** là method yêu cầu tạo/thay thế trạng thái tài nguyên đích theo ngữ nghĩa và hợp đồng API.
2. **`/guides/7` + `Host`** vẫn xác định cùng tài nguyên A đã đọc.
3. **`If-Match: "guide-7-r8"`** có nghĩa: chỉ thực hiện thao tác nếu selected representation hiện tại còn khớp mạnh tag đó.
4. **`Content-Type: application/json`** mô tả request content.
5. Body JSON **25 byte ASCII** được đóng khung bằng `Content-Length: 25` ở HTTP/1.1.

Giả sử hiện tại vẫn là `"guide-7-r8"`, precondition thỏa, server cập nhật thành công và có thể trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204 No Content` là response thành công **không có content**. Không tự tạo JSON `null` từ response này; theo HTTP/1.1, `204` không được có `Content-Length`.

Sau đó, một request đọc mới có thể nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "guide-7-r9"
Content-Length: 25

{"id":7,"title":"From A"}
```

**`r9` chỉ là giá trị giả định do origin tạo**, không phải kết quả client được phép tự suy từ `r8`. Nếu API trả ETag trong response thành công của `PUT`, origin còn phải tuân thủ điều kiện của RFC 9110 về việc lưu representation data **không biến đổi** và validator phản ánh dữ liệu đã lưu; vì vậy ví dụ `204` không tự phát một validator mới.

## 5. Luồng B dùng phiên bản cũ và được ngăn ghi đè

B cũng đã nhận bản với ETag `"guide-7-r8"`. Nhưng A đã cập nhật trước, khiến selected representation hiện tại có ETag `"guide-7-r9"`. B gửi:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Server so sánh:

```text
ETag hiện tại:       "guide-7-r9"
If-Match từ B:       "guide-7-r8"
Strong comparison:   KHÔNG KHỚP
```

Kết quả thông thường:

```http
HTTP/1.1 412 Precondition Failed
Content-Length: 0

```

Đây là **xung đột phiên bản** được HTTP phát hiện trước khi ghi. Server không thực hiện yêu cầu cập nhật vi phạm precondition, theo quy tắc RFC 9110 và ngoại lệ hẹp đối với thao tác đã được áp dụng trước đó.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant S as Origin
    A->>S: GET /guides/7
    S-->>A: 200 + ETag r8 + JSON
    B->>S: GET /guides/7
    S-->>B: 200 + ETag r8 + JSON
    A->>S: PUT + If-Match r8 + From A
    Note over S: Kiểm tra phiên bản, ghi nhất quán
    S-->>A: 204 No Content
    Note over S: ETag hiện tại đổi thành r9
    B->>S: PUT + If-Match r8 + From B
    S-->>B: 412 Precondition Failed
    Note over B: Tải lại bản mới và xử lý xung đột
```

### 5.1. B cần làm gì sau `412`?

**Không bỏ `If-Match` rồi retry request cũ.** Làm vậy sẽ biến một cơ chế bảo vệ tốt thành một thao tác ghi đè mù quáng. Luồng xử lý phù hợp:

1. Giữ các chỉnh sửa mà B vừa nhập, **không xóa dữ liệu người dùng**.
2. Gửi `GET` thích hợp để lấy representation hiện tại và validator mới, chú ý các quy tắc cache.
3. So sánh phiên bản B đã xem, thay đổi B đề xuất và phiên bản hiện tại.
4. Tùy nghiệp vụ, hiển thị xung đột, yêu cầu người dùng quyết định hoặc merge có kiểm soát.
5. Nếu cần lưu tiếp, tạo **một request mới dựa trên phiên bản mới** và gửi `If-Match` với validator tương ứng.

Một `412` có thể kèm body báo lỗi theo API contract; ví dụ ở trên dùng `Content-Length: 0`. Không nhầm response `412` body rỗng với `304 Not Modified` dùng cho cache.

### 5.2. “Có xung đột” không có nghĩa “mọi thay đổi đều phải mất”

Giả sử A sửa tiêu đề còn B sửa mô tả. Một ứng dụng có hỗ trợ merge theo trường có thể hợp nhất, nhưng phải **ra quyết định có chủ đích** dựa trên biểu diễn hiện tại. Nếu A và B cùng sửa tiêu đề theo hai ý khác nhau, việc tự chọn lần ghi cuối có thể gây mất dữ liệu.

HTTP precondition cung cấp tín hiệu **đã có thay đổi đáng quan tâm**; thuật toán giải quyết xung đột vẫn là trách nhiệm ứng dụng.

## 6. Chọn điều kiện phù hợp: If-Match, If-Unmodified-Since và If-None-Match

| Request field | Kiểm chứng gì? | Cách đánh giá | Mục tiêu thường gặp |
| --- | --- | --- | --- |
| `If-Match: "r8"` | Selected representation **phải khớp** tag đã biết | **Strong ETag comparison** | Chống lost update khi cập nhật |
| `If-Unmodified-Since: <HTTP-date>` | Biểu diễn **chưa bị sửa sau** mốc đó | So thời gian khi điều kiện áp dụng | Chống ghi dựa trên trạng thái cũ khi chỉ có ngày |
| `If-None-Match: *` | **Không có** biểu diễn hiện tại | Kiểm tra sự tồn tại | Tạo tài nguyên mà không ghi đè |
| `If-Match: *` | **Có** biểu diễn hiện tại | Kiểm tra sự tồn tại | Chỉ thao tác khi tài nguyên đã có |
| `If-None-Match: "r8"` | Biểu diễn **không khớp** tag đã biết | **Weak ETag comparison** | Conditional `GET`/cache revalidation |
| `If-Modified-Since: <HTTP-date>` | Với `GET`/`HEAD`, đã sửa **sau** mốc chưa | So ngày khi áp dụng | Tránh truyền lại representation |

**Đừng dùng `If-None-Match: "r8"` để yêu cầu “chỉ ghi nếu vẫn là r8”.** Nó mang điều kiện **ngược** với `If-Match`. Tên field rất dễ gây nhầm khi đọc code.

### 6.1. Vì sao mạnh hơn nếu dùng If-Match?

`Last-Modified` và `If-Unmodified-Since` có thể bảo vệ thao tác ghi khi thời điểm sửa đủ đáng tin. Nhưng HTTP-date có độ phân giải **một giây**:

```text
10:00:00.120  A và B cùng đọc bản v8.
10:00:00.450  A lưu bản v9.
10:00:00.780  B gửi If-Unmodified-Since: 10:00:00 GMT.
```

Nếu cả v8 và v9 đều có `Last-Modified: ... 10:00:00 GMT`, server chỉ so mốc bị làm tròn có thể không phát hiện thay đổi của A. Một **strong ETag thay đổi đúng mỗi lần representation data thay đổi** phân biệt được v8/v9 ngay cả trong cùng một giây.

Những hạn chế khác của thời gian gồm clock skew giữa các node và việc cập nhật metadata không nhất quán. Vì vậy, **đối với cập nhật có tần suất cao hoặc hậu quả mất dữ liệu lớn, strong ETag + `If-Match` thường thích hợp hơn**.

### 6.2. Nếu chỉ có Last-Modified?

Client có thể dùng:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Nếu origin xác định selected representation đã được sửa **sau** mốc, precondition không thỏa và thông thường trả `412`. Nếu thời điểm hiện tại **sớm hơn hoặc bằng** mốc, điều kiện thời gian có thể thỏa, nhưng chưa chứng minh request không xung đột ở độ phân giải nhỏ hơn một giây.

**Không tự tạo mốc bằng đồng hồ client.** Hãy dùng giá trị `Last-Modified` origin đã cấp, giữ đúng định dạng HTTP-date (IMF-fixdate khi gửi).

## 7. Conditional create: tránh mất dữ liệu khi cùng tạo một URI

Lost update còn có họ hàng gần: hai client cùng định tạo một tài nguyên tại URI cố định, một request vô tình thay thế bản do client khác vừa tạo.

```http
PUT /profiles/user-7 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json
Content-Length: 17

{"title":"Draft"}
```

`If-None-Match: *` có nghĩa chỉ thực hiện method khi **không có biểu diễn hiện tại** ở tài nguyên đích:

| Tình trạng tài nguyên khi đánh giá | Kết quả điều kiện | Response thường gặp |
| --- | --- | --- |
| Chưa có biểu diễn hiện tại | Thỏa | Có thể tạo tài nguyên và trả `201 Created` |
| Đã có biểu diễn hiện tại | Không thỏa | `412 Precondition Failed`, tránh ghi đè |

Ngược lại, `If-Match: *` yêu cầu **có biểu diễn hiện tại**. Nó không kiểm tra phiên bản cụ thể, nên **không thể thay `If-Match: "r8"` để chống lost update**.

**Lưu ý về hệ lưu trữ:** Cơ chế tạo-if-absent cũng cần được thực thi nhất quán/atomic. Một `SELECT` thấy chưa tồn tại rồi `INSERT` về sau **không đủ** nếu hai request có thể cùng qua bước `SELECT`. Unique constraint và transaction thích hợp là các công cụ backend bổ trợ.

## 8. Trách nhiệm của server: so sánh và ghi phải nhất quán/nguyên tử

Gửi `If-Match` từ client là **điều kiện cần nhưng chưa đủ**. Backend phải đảm bảo không có request khác chen vào giữa lần xác nhận phiên bản và lần ghi.

### 8.1. Mẫu sai: đọc phiên bản rồi ghi tách rời

```text
T0: A đọc current ETag = "r8".
T1: B đọc current ETag = "r8".
T2: A so If-Match "r8" -> khớp.
T3: B so If-Match "r8" -> khớp.
T4: A ghi From A, chuyển version thành r9.
T5: B ghi From B, chuyển version thành r10.
Hệ quả: thay đổi của A vẫn bị ghi đè.
```

Điều này minh họa race condition **ngay cả khi cả hai client đã gửi precondition**. Không thể sửa bằng cách đơn thuần thêm `If-Match` vào controller nếu các bước lưu trữ phía dưới không nhất quán.

### 8.2. Mẫu đúng: compare-and-swap bằng version trong SQL

Một mô hình dữ liệu có thể có:

```text
guides(id, title, version)
Row hiện tại: id=7, title="HTTP", version=8
```

Giả sử API có cơ chế ánh xạ đúng từ ETag của selected representation sang version nội bộ. Server sử dụng một câu lệnh cập nhật có điều kiện:

```sql
-- Các tham số :... do tầng ứng dụng truyền vào một cách an toàn.
UPDATE guides
SET title = :new_title,
    version = version + 1
WHERE id = :guide_id
  AND version = :expected_version;
```

Nếu **một hàng được cập nhật**, version vẫn khớp tại thời điểm ghi và request đã thắng cuộc cạnh tranh cho bản đó. Nếu **không có hàng nào được cập nhật**, server cần phân biệt trường hợp tài nguyên không tồn tại, version đã thay đổi hoặc điều kiện khác; với `If-Match` không thỏa, response thông thường là `412`.

**Không đồng nhất một cách máy móc ETag với cột version.** HTTP strong ETag còn phải phù hợp với **representation data thực sự** mà client nhận. Nếu JSON serializer đổi byte, content coding đổi hoặc một representation khác được chọn, server cần bảo đảm thiết kế ETag vẫn đáp ứng quy tắc strong validator.

### 8.3. Các lựa chọn triển khai backend khác

| Cơ chế | Cách bảo vệ | Lưu ý |
| --- | --- | --- |
| SQL conditional `UPDATE` theo version | Kiểm tra và tăng version trong cùng thao tác | Cần ánh xạ validator–trạng thái đúng |
| Optimistic locking của ORM/JPA | Kiểm tra version khi ghi/flush/commit | Bắt và ánh xạ lỗi xung đột theo API contract |
| Row lock + transaction | Tuần tự hóa kiểm tra và ghi liên quan | Có chi phí lock, deadlock và độ trễ |
| Compare-and-swap của storage | Chỉ ghi nếu giá trị/version hiện tại đúng | Đảm bảo điều kiện ở đúng phạm vi tài nguyên |
| Unique constraint khi tạo | Ngăn hai request cùng sở hữu khóa duy nhất | Cần xử lý xung đột khi insert cạnh tranh |

Nếu một thao tác cập nhật **nhiều bảng hoặc nhiều tài nguyên**, cần cơ chế giao dịch phù hợp ở phạm vi nghiệp vụ. HTTP chỉ mang **precondition**, không tự mở một database transaction.

### 8.4. Thứ tự xử lý của server ở mức khái niệm

```text
1. Nhận request: method, target, headers và content.
2. Kiểm tra cú pháp, quyền truy cập, điều kiện tiên quyết để xử lý.
3. Xác định trạng thái và selected representation hiện tại.
4. Đánh giá precondition HTTP theo thứ tự RFC 9110.
5. Gắn đánh giá điều kiện với thao tác ghi một cách nhất quán.
6. Nếu phiên bản stale: không ghi vi phạm điều kiện, thường trả 412.
7. Nếu điều kiện thỏa: thực hiện xử lý nghiệp vụ và ghi.
8. Trả 2xx hoặc status thích hợp; quản lý validator phiên bản mới.
```

Đây là lưu đồ tư duy, **không** có nghĩa controller có thể kiểm tra ở bước 4, để transaction khác ghi rồi mới thực hiện bước 5. Bước kiểm tra trạng thái và ghi phải được ràng buộc về tính nhất quán như mô tả ở trên.

## 9. PUT, PATCH, DELETE: điều kiện áp dụng cho các thao tác nào?

`If-Match` không bị giới hạn vào `PUT`. Nó có thể bảo vệ những method mà hành vi phụ thuộc trạng thái hiện tại của tài nguyên.

| Method | Ngữ nghĩa liên quan | Ví dụ dùng precondition |
| --- | --- | --- |
| `PUT` | Thay thế/tạo trạng thái tài nguyên đích | Chỉ thay khi phiên bản vẫn khớp |
| `PATCH` | Áp dụng tập thay đổi cho tài nguyên | Chỉ áp dụng patch vào bản đã dựa trên |
| `DELETE` | Xóa liên kết/trạng thái của tài nguyên đích | Chỉ xóa khi phiên bản vẫn khớp |
| `POST` | Xử lý request theo ngữ nghĩa của resource đích | Có thể có precondition nếu API thiết kế phù hợp |
| `GET`/`HEAD` | Lấy thông tin/metadata, không dùng để ghi | Thường dùng `If-None-Match` cho cache validation |

### 9.1. PATCH cũng có thể mất cập nhật

Giả sử A và B cùng dựa trên bản v8. A cập nhật tiêu đề thành `From A`; B gửi patch thay cùng trường thành `From B`. Nếu server cho phép patch của B chạy trên v9 mà không kiểm tra phiên bản, vẫn có thể lost update.

Ví dụ request JSON Patch (RFC 6902) với body **51 byte ASCII** và framing HTTP/1.1 tương ứng:

```http
PATCH /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
Content-Type: application/json-patch+json
Content-Length: 51

[{"op":"replace","path":"/title","value":"From B"}]
```

Đây là ngữ nghĩa bổ sung của PATCH (RFC 5789) và JSON Patch; server phải thực sự hỗ trợ media type này. **Không đồng nhất mọi body `PATCH` với JSON Patch**.

### 9.2. DELETE có thể cần bảo vệ phiên bản

```http
DELETE /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"

```

Nếu tài nguyên đã được A chỉnh sang r9, precondition r8 không khớp và server thường trả `412`, tránh việc B vô tình xóa **một phiên bản mới** mà B chưa từng xem.

## 10. Các status cần phân biệt khi xử lý xung đột

| Status | Nghĩa chính | Ví dụ trong bài |
| --- | --- | --- |
| **`200 OK`** | Request thành công, có thể mang representation | Đọc tài nguyên hoặc cập nhật và trả kết quả |
| **`201 Created`** | Tạo tài nguyên thành công | `PUT` với `If-None-Match: *` khi chưa tồn tại |
| **`204 No Content`** | Thành công nhưng không gửi content | `PUT`/`DELETE` hoàn tất, không trả body |
| **`304 Not Modified`** | Revalidation trên `GET`/`HEAD`, không mang content | Không phải tín hiệu xung đột ghi |
| **`409 Conflict`** | Xung đột với trạng thái tài nguyên hoặc nghiệp vụ | Quy tắc nghiệp vụ không cho phép thao tác dù version hợp lệ |
| **`412 Precondition Failed`** | Precondition đã được đánh giá và không thỏa | Client gửi `If-Match` cũ |
| **`428 Precondition Required`** | API yêu cầu request có precondition | Client gửi `PUT` không có điều kiện mà chính sách bắt buộc |
| **`401/403`** | Xác thực/ủy quyền không đạt | ETag không cấp quyền |
| **`404 Not Found`** | Không tìm thấy hoặc không muốn tiết lộ tài nguyên | Có thể được trả trước việc đánh giá điều kiện theo ngữ nghĩa |

### 10.1. Vì sao 412 không giống 409?

- `412` xuất phát từ **HTTP precondition**: validator/thời điểm client cung cấp không thỏa điều kiện.
- `409` có thể thể hiện **xung đột nghiệp vụ** không liên quan đến việc ETag so không khớp, ví dụ trạng thái tài liệu không cho chuyển từ “đã duyệt” về “bản nháp”.

Không ép mọi lỗi cập nhật thành `409`, và không dùng `412` để thay thế mọi lỗi validation nghiệp vụ.

### 10.2. Khi nào dùng 428?

Một API có thể quy định: “Mọi request `PUT`/`PATCH` phải có precondition được chấp nhận”. Nếu request thiếu điều kiện, server có thể trả:

```http
HTTP/1.1 428 Precondition Required
Content-Length: 0

```

`428` được định nghĩa trong RFC 6585. **Không phải tất cả API đều mặc nhiên bắt buộc dùng `If-Match`**. `428` báo thiếu yêu cầu theo chính sách; `412` báo điều kiện đã được gửi/đánh giá nhưng không thỏa.

## 11. Precondition có thứ tự ưu tiên, không được so tùy tiện

Một request có thể chứa nhiều điều kiện. Theo RFC 9110, các bước đánh giá có thứ tự; một số trường phải bị bỏ qua nếu đã có trường khác ưu tiên hơn.

| Điều kiện | Quy tắc nổi bật |
| --- | --- |
| `If-Match` | Dùng strong comparison và được xét trước các điều kiện ETag khác khi thích hợp |
| `If-Unmodified-Since` | **Bị bỏ qua nếu request có `If-Match`** |
| `If-None-Match` | Dùng weak comparison |
| `If-Modified-Since` | **Bị bỏ qua nếu request có `If-None-Match`**; chỉ dành cho `GET`/`HEAD` |
| `If-Range` | Quy tắc riêng khi kết hợp `Range`, không dùng để chống lost update của PUT |

Ví dụ một request gửi cả ETag và ngày:

```http
PUT /guides/7 HTTP/1.1
Host: api.example.test
If-Match: "guide-7-r8"
If-Unmodified-Since: Tue, 10 Nov 2026 10:00:00 GMT
Content-Type: application/json
Content-Length: 25

{"id":7,"title":"From B"}
```

Nếu `If-Match` không khớp với current strong ETag, server **không được dùng `If-Unmodified-Since` để cứu một request vốn đã thất bại theo điều kiện ETag**. Có `If-Match` thì field thời gian đó bị bỏ qua.

### 11.1. Không đánh giá precondition trước mọi thứ bất kể ngữ cảnh

Server còn phải xét request sẽ có kết quả gì **nếu không có precondition**. Một request bị từ chối vì chưa xác thực, không có quyền truy cập hoặc điều kiện xử lý thông thường khác không nhất thiết biến thành `412` chỉ vì validator stale. RFC 9110 có quy tắc cụ thể cho điều này.

**Bảo mật:** Không tiết lộ trạng thái/phiên bản tài nguyên bị hạn chế chỉ bằng cách áp dụng precondition khi chưa đủ quyền.

## 12. Timeout, retry và ngoại lệ “đã thực hiện thao tác”

Một tình huống khó hơn:

1. Client gửi `PUT` với `If-Match: "r8"`.
2. Server xử lý thành công, chuyển trạng thái sang r9.
3. Kết nối TCP hoặc QUIC bị ngắt **trước khi client nhận response**.
4. Client retry **cùng request cũ** với `If-Match: "r8"`.
5. ETag hiện tại r9 nên precondition không còn khớp.

**`412` ở lần retry không chứng minh lần ghi đầu đã thất bại.** Nó có thể đã thành công rồi mất response, hoặc một client khác đã thay đổi tài nguyên.

RFC 9110 cho phép một ngoại lệ **hẹp**: khi origin đã xác minh **thay đổi trạng thái theo yêu cầu đã được áp dụng** và trạng thái cuối đúng với điều request đề nghị, nó có thể trả một status **2xx** thay cho `412` trong điều kiện chuẩn quy định. Với trường hợp đó, server **không được phát validator field trong 2xx** trừ khi có thể xác minh request là bản lặp của thay đổi ngay trước đó do cùng user agent thực hiện.

### 12.1. Cách xử lý retry an toàn

- Không tự động bỏ `If-Match` hoặc tăng giá trị ETag.
- Đọc lại trạng thái và xem lần ghi trước có thực sự đã có tác dụng không.
- Với nghiệp vụ tác động ngoài phạm vi một tài nguyên, cân nhắc **idempotency key**, transaction và cơ chế đối soát của ứng dụng.
- Phân biệt **lỗi mạng không có response** với **HTTP response `412` hợp lệ**; không suy cả hai cùng một nguyên nhân.

`PUT` có ngữ nghĩa idempotent nhưng điều đó **không bảo đảm exactly-once delivery**; `PATCH` không mặc nhiên idempotent. Conditional request hỗ trợ kiểm soát trạng thái, không thay toàn bộ quy trình retry.

## 13. Cache và content negotiation liên quan đến lost update thế nào?

### 13.1. Cache validation khác conditional write

`GET` có thể dùng:

```http
If-None-Match: "guide-7-r8"
```

để xác thực lại representation đã lưu; khi khớp, server có thể trả `304 Not Modified` **không có body**. Đó là cơ chế **tránh truyền lại dữ liệu**, khác với:

```http
If-Match: "guide-7-r8"
```

nhằm **chỉ ghi khi đúng phiên bản**. Khi điều kiện này thất bại trên thao tác ghi, server thường trả `412`.

Nếu người dùng bắt đầu chỉnh sửa từ một bản **cache cũ**, đó càng là lý do client cần giữ validator của bản ấy và gửi conditional write. Không tự cho rằng việc biểu mẫu vừa tải từ cache đồng nghĩa nó chắc chắn là bản mới nhất ở origin.

### 13.2. Vary, gzip và selected representation

Cùng URI có thể trả JSON hoặc HTML, tiếng Việt hoặc tiếng Anh, gzip hoặc identity. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "guide-7-json-identity-r8"
Content-Length: 23

{"id":7,"title":"HTTP"}
```

Đây là ví dụ bản identity. Nếu server cung cấp bản có `Content-Encoding: gzip`, representation data đã mã hóa **khác byte**; strong ETag cần được quản lý phù hợp với yêu cầu strong validator. Cache phải xét `Vary` và các điều kiện lựa chọn để phục vụ **đúng biến thể**.

**Lưu ý thiết kế:** Với các API có nhiều biểu diễn nhưng cùng một trạng thái nghiệp vụ cần bảo vệ, server phải xác định rõ **phạm vi phiên bản** và cách các ETag được tạo/so sánh. Không tùy tiện dùng ETag strong của bản gzip như bằng chứng mọi byte bản identity giống hệt; cũng không dùng một version nội bộ mà bỏ qua yêu cầu strong ETag đối với representation data.

### 13.3. Sau khi ghi, cache có thể cần invalidation

Sau một unsafe method được xử lý thành công, cache liên quan phải xét **quy tắc invalidation của RFC 9111**. Ghi xong ở origin không có nghĩa mọi browser, CDN hoặc reverse proxy đã lập tức thay body đã lưu bằng nội dung mới.

**Phân biệt ba việc:** (1) kiểm tra phiên bản để cho phép ghi, (2) cập nhật dữ liệu nguồn, (3) làm cho các bản cache hợp lệ/không hợp lệ theo quy tắc. Cả ba quan trọng nhưng không phải cùng một thao tác.

## 14. HTTP/1.1, HTTP/2 và HTTP/3 không tự giải quyết lost update

| Thành phần | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method/target | Request line và `Host` | Pseudo-header `:method`, `:scheme`, `:authority`, `:path` | Pseudo-header tương tự |
| `If-Match` | Field line với CRLF | Field `if-match` trong HEADERS (HPACK) | Field `if-match` trong HEADERS (QPACK) |
| Request JSON | Message body theo framing HTTP/1.1 | DATA frames trên HTTP/2 stream | DATA frames trên QUIC stream |
| Response `412` | `HTTP/1.1 412 Precondition Failed` | `:status: 412` | `:status: 412` |
| Response `204` | `HTTP/1.1 204 No Content` | `:status: 204` | `:status: 204` |
| Cơ chế bảo vệ lost update | Strong ETag + precondition + cập nhật nhất quán | **Cùng ngữ nghĩa** | **Cùng ngữ nghĩa** |

Ví dụ HTTP/1.1 hiển thị CRLF theo ký hiệu:

```text
PUT /guides/7 HTTP/1.1\r\n
Host: api.example.test\r\n
If-Match: "guide-7-r8"\r\n
Content-Type: application/json\r\n
Content-Length: 25\r\n
\r\n
{"id":7,"title":"From B"}
```

Mỗi `\r\n` là **hai byte CR và LF** trên wire; dòng trống kết thúc header section. Sau đó request mang đúng **25 byte JSON** trong ví dụ.

HTTP/2/3 không dùng request line văn bản hay `Transfer-Encoding: chunked` như HTTP/1.1; chúng mã hóa fields và content vào frames/streams. **Multiplexing** cho phép xử lý đồng thời nhiều request, nhưng không cung cấp transaction database hay đảm bảo hai client không cập nhật cùng một bản ghi.

## 15. Thực hành curl: hai client cùng đọc, một client phải được từ chối

Các lệnh sử dụng API **kiểm thử giả định** `http://localhost:8080/guides/7`. Chúng chỉ chạy khi bạn có server hỗ trợ endpoint và ETag tương ứng. **Không chạy PUT/PATCH/DELETE trên dữ liệu sản xuất** nếu chưa xác định quyền và tác động.

### Bước 1: Hai client cùng đọc

Mở hai terminal A và B:

```bash
curl --http1.1 -i -v \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Ghi lại **ETag thực tế** do origin gửi. Ví dụ cả hai cùng thấy `ETag: "guide-7-r8"`. Nếu server chỉ cấp weak ETag (`W/"..."`) thì **không dùng nó như strong validator** trong `If-Match`.

### Bước 2: A cập nhật

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-r8"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From A"}' \
  http://localhost:8080/guides/7
```

Thay ETag mẫu bằng giá trị thật từ bước 1. Nếu current representation còn khớp và server chấp nhận dữ liệu, A có thể nhận `204` hoặc một status `2xx` khác.

### Bước 3: B cập nhật bằng ETag cũ

```bash
curl --http1.1 -i -X PUT \
  -H 'If-Match: "guide-7-r8"' \
  -H 'Content-Type: application/json' \
  --data-binary '{"id":7,"title":"From B"}' \
  http://localhost:8080/guides/7
```

Nếu A đã thay đổi representation và validator đổi, request B thường nhận **`412`**. Hãy gọi `GET` lại để xác minh nội dung A chưa bị B ghi đè.

### Bước 4: Đọc và giải quyết xung đột

```bash
curl --http1.1 -i \
  -H 'Accept: application/json' \
  http://localhost:8080/guides/7
```

Không vội gửi B một `PUT` mới với ETag cập nhật nếu chưa xử lý ý nghĩa của thay đổi do A thực hiện. Đó sẽ là **chấp nhận ghi đè**, không còn là phát hiện xung đột.

**Môi trường:** Ví dụ dùng cú pháp Bash. Trên PowerShell, dùng `curl.exe` và điều chỉnh dấu nháy phù hợp. Khi chia sẻ HTTP trace, loại bỏ `Authorization`, cookie, token và dữ liệu cá nhân.

## 16. Java HttpClient: giữ ETag từ GET và gửi conditional PUT

Đoạn Java 11+ sau chỉ minh họa **client-side flow**. Nó lấy strong ETag từ response `GET` rồi gửi `PUT` với `If-Match`. Khi gặp `412`, chương trình thông báo cần tải lại và giải quyết xung đột — **không tự bỏ điều kiện**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class LostUpdateGuardExample {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create("http://localhost:8080/guides/7");
        HttpClient client = HttpClient.newHttpClient(); // Java 11+

        HttpRequest get = HttpRequest.newBuilder(uri)
                .header("Accept", "application/json")
                .GET()
                .build();
        HttpResponse<String> initial = client.send(
                get, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        if (initial.statusCode() != 200) {
            System.out.println("Cannot read: HTTP " + initial.statusCode());
            return;
        }

        String etag = initial.headers().firstValue("ETag").orElse(null);
        if (etag == null || etag.startsWith("W/")) {
            System.out.println("Need a strong ETag to guard the update.");
            return;
        }

        String json = "{\"id\":7,\"title\":\"From B\"}";
        HttpRequest put = HttpRequest.newBuilder(uri)
                .header("If-Match", etag) // Dùng nguyên tag có dấu nháy
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(
                        json, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> result = client.send(
                put, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        switch (result.statusCode()) {
            case 200:
            case 204:
                System.out.println("Update accepted.");
                break;
            case 412:
                System.out.println("Version changed: reload and resolve conflict.");
                break;
            case 428:
                System.out.println("Server requires an acceptable precondition.");
                break;
            case 409:
                System.out.println("Business conflict; inspect API contract.");
                break;
            default:
                System.out.println("HTTP " + result.statusCode());
        }
    }
}
```

**Giới hạn:** Đây không phải server Java, không triển khai một cache HTTP, không tự merge dữ liệu và không bảo đảm việc ghi nguyên tử. Bảo vệ lost update thực sự cần **origin đánh giá validator và ghi nhất quán**. Nếu API trả một status thành công khác, client cũng phải xử lý theo hợp đồng endpoint.

## 17. Checklist thiết kế API và điều tra lỗi

| Hiện tượng | Lỗi/nhầm lẫn có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| A ghi xong, B vẫn ghi đè | B thiếu precondition hoặc server bỏ qua | Xem request `If-Match` và logic xử lý |
| A/B đều gửi If-Match nhưng vẫn mất cập nhật | Check và write không atomic | Kiểm tra transaction, CAS, version trong DB |
| Server cấp `W/"r8"` nhưng yêu cầu If-Match | Weak tag không khớp mạnh | Cung cấp strong ETag phù hợp hoặc version guard khác |
| B nhận `412` | ETag hiện tại đã khác | Tải lại, hiển thị/hợp nhất xung đột |
| B tự retry với ETag mới và ghi đè | Retry bỏ qua ý nghĩa xung đột | Yêu cầu quyết định của người dùng hoặc merge hợp lệ |
| `PUT` thiếu điều kiện trả `428` | API bắt buộc precondition | Kiểm tra chính sách endpoint |
| `PUT` có ETag đúng vẫn trả `409` | Xung đột nghiệp vụ | Xem trạng thái/ràng buộc và response lỗi |
| Timeout rồi retry nhận `412` | Lần đầu có thể đã thành công | Đọc lại trạng thái, đối soát thao tác |
| Gửi `If-None-Match` rồi nhận `304` | Đang revalidate cache, không chống lost update | Dùng `If-Match` khi cần cập nhật phiên bản |
| Strong ETag khác khi gzip/identity | Representation data khác byte | Kiểm tra `Vary`, `Content-Encoding` |
| Body HTTP/1.1 thiếu byte | Framing hoặc kết nối bị cắt | Kiểm tra `Content-Length`, parser, timeout |
| HTTP/2/3 stream reset | Vấn đề stream/transport | Không tự coi đó là `412` |
| API có CDN nhưng client dùng bản cũ | Cache freshness/invalidation | Kiểm tra cache selection và validator |
| Client có ETag nhưng vẫn bị `403` | Validator không phải quyền truy cập | Xem authentication/authorization |

**Quy trình đọc trace:** Xác định URI/method → validator của lần đọc → request content → `If-Match` hay điều kiện ngày → selected representation hiện tại → kết quả so sánh → ghi nguyên tử ở backend → status trả về → bước xử lý của client.

## 18. Bài tập tình huống và đáp án

**Câu 1.** Hai client cùng `GET` bản r8, A lưu r9 rồi B ghi từ r8 không có precondition. Lỗi nào có thể xảy ra?

**Đáp án:** **Lost update**: thay đổi của A có thể bị B ghi đè mà không được phát hiện.

**Câu 2.** `PUT` là idempotent. Vậy có ngăn được hai client ghi đè nhau không?

**Đáp án:** **Không.** Idempotency xét hiệu ứng lặp lại cùng một request, không giải quyết xung đột của hai request khác nội dung.

**Câu 3.** Client nhận `ETag: "r8"`. Khi cập nhật dựa trên bản r8, nên gửi field nào?

**Đáp án:** **`If-Match: "r8"`** với strong ETag do origin cung cấp.

**Câu 4.** Server hiện có `ETag: "r9"`, client `PUT` với `If-Match: "r8"`. Kết quả thông thường?

**Đáp án:** **`412 Precondition Failed`**, không thực hiện cập nhật vi phạm precondition.

**Câu 5.** `If-Match: W/"r8"` có khớp với current `ETag: "r8"` không?

**Đáp án:** **Không.** `If-Match` dùng strong comparison; một tag weak khiến phép so không khớp.

**Câu 6.** Nếu client gửi `If-Match: "r7", "r8"` còn current là `"r8"` thì cần cả hai tag khớp?

**Đáp án:** **Không.** Chỉ cần một tag trong danh sách **khớp mạnh** với selected representation hiện tại.

**Câu 7.** `If-Match: *` có bảo vệ “chỉ sửa bản r8” không?

**Đáp án:** **Không.** Nó chỉ kiểm tra **có biểu diễn hiện tại**, không ràng buộc một phiên bản cụ thể.

**Câu 8.** Dùng field nào khi `PUT` chỉ được tạo URI chưa tồn tại?

**Đáp án:** **`If-None-Match: *`**; khi tài nguyên đã có biểu diễn hiện tại, precondition thường thất bại với `412`.

**Câu 9.** Vì sao một strong ETag thường tốt hơn Last-Modified trong cập nhật nhanh?

**Đáp án:** HTTP-date có **độ phân giải giây**; hai thay đổi trong cùng giây có thể có cùng timestamp. Strong ETag được quản lý đúng có thể phân biệt representation data đã đổi.

**Câu 10.** Request có cả `If-Match` và `If-Unmodified-Since`. Điều kiện nào được ưu tiên?

**Đáp án:** **`If-Match`**; origin bỏ qua `If-Unmodified-Since` theo quy tắc RFC 9110.

**Câu 11.** A/B đều gửi If-Match r8, backend kiểm tra r8 rồi mới ghi ở hai bước tách rời. Nguy cơ nào còn?

**Đáp án:** **Race condition**: cả hai có thể kiểm tra trước khi một người ghi, rồi cùng ghi. Cần cập nhật phiên bản bằng CAS/transaction/lock nhất quán.

**Câu 12.** API trả `428` khi `PUT` không có validator. Nó khác `412` ra sao?

**Đáp án:** `428` là **thiếu precondition theo chính sách**; `412` là **precondition đã được đánh giá nhưng không thỏa**.

**Câu 13.** Nếu strong ETag khớp nhưng thay đổi vi phạm quy tắc nghiệp vụ, có bắt buộc trả `412`?

**Đáp án:** **Không.** Có thể trả `409` hoặc status phù hợp với vấn đề nghiệp vụ, tùy hợp đồng API.

**Câu 14.** B nhận `412`. Có nên tự bỏ If-Match rồi gửi lại PUT ngay không?

**Đáp án:** **Không.** Cần đọc trạng thái hiện tại và giải quyết xung đột. Tự bỏ điều kiện có thể gây mất cập nhật.

**Câu 15.** Một request PUT đã ghi thành công nhưng response bị mất; retry cùng ETag cũ nhận 412. Có chứng minh lần đầu thất bại?

**Đáp án:** **Không.** Lần đầu có thể đã ghi thành công và đổi ETag. Cần đối soát với trạng thái server.

**Câu 16.** Nếu `GET` có `If-None-Match` trả `304`, đó có phải “lost update đã bị chặn”?

**Đáp án:** **Không.** `304` là **cache revalidation** cho request đọc, không phải một kết quả điều kiện ghi thất bại.

**Câu 17.** Khi dùng HTTP/3, liệu multiplexing/QUIC có tự giúp server tránh lost update?

**Đáp án:** **Không.** HTTP/3 đổi framing/transport, vẫn phải dùng precondition phù hợp và cơ chế ghi nhất quán ở server.

**Câu 18.** Vì sao hai representation JSON identity/gzip không mặc nhiên được dùng chung strong ETag?

**Đáp án:** Content coding có thể khiến **representation data khác byte**. Strong validator phải được quản lý đúng cho selected representation; cache còn cần xét `Vary`.

## Ghi nhớ

- **Lost update** là việc một thao tác ghi dựa trên trạng thái cũ **ghi đè** thay đổi mới của client khác mà không được giải quyết như xung đột.
- Luồng thường dùng: **`GET → strong ETag → PUT/PATCH/DELETE + If-Match → 2xx nếu hợp lệ, 412 nếu phiên bản stale`**.
- `If-Match` dùng **strong comparison**; weak tag `W/"..."` không khớp mạnh. `If-Match: *` chỉ kiểm tra sự tồn tại, không bảo vệ một phiên bản cụ thể.
- `If-Unmodified-Since` kiểm tra mốc sửa đổi khi cần, nhưng **HTTP-date có độ phân giải giây** và có thể bỏ sót thay đổi nhanh. Nếu có `If-Match` thì trường thời gian bị bỏ qua.
- **`If-None-Match: *`** giúp tạo tài nguyên khi chưa có biểu diễn hiện tại; không nhầm với `If-Match` để cập nhật bản đã đọc.
- **Origin phải kết hợp kiểm tra precondition và thao tác ghi một cách nguyên tử/nhất quán**. Chỉ kiểm tra ở controller rồi lưu sau không đủ.
- **`412`** là precondition không thỏa; **`428`** là thiếu điều kiện theo chính sách; **`409`** có thể là xung đột nghiệp vụ; **`304`** dành cho revalidation của `GET`/`HEAD`.
- Retry sau timeout cần đối soát: **`412` của lần retry không chứng minh lần ghi đầu thất bại**.
- HTTP/1.1, HTTP/2 và HTTP/3 có **cùng ngữ nghĩa điều kiện**, dù cách truyền headers, body và streams khác nhau.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validators (§8.8), `If-Match` (§13.1.1), `If-Unmodified-Since` (§13.1.4), thứ tự precondition (§13.2), `PUT` (§9.3.4), `412` (§15.5.13).
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Vary`, cache validation và invalidation sau unsafe methods.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required`.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): ngữ nghĩa `PATCH` và điều kiện để tránh xung đột.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902): định dạng `application/json-patch+json`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, CRLF, message framing và Content-Length.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HEADERS/DATA frames, streams và field representation.
