# Thông điệp không có nội dung và nội dung có độ dài bằng không

Trong HTTP, **“không có nội dung” (no content)** và **“nội dung có độ dài bằng không” (zero-length content)** rất dễ bị đánh đồng: trong cả hai trường hợp, ứng dụng có thể không nhìn thấy byte dữ liệu nào sau phần header. Nhưng khi đọc đúng một HTTP request–response, chúng **không nhất thiết cùng ý nghĩa**. Method, status code, quy tắc framing và hợp đồng API quyết định liệu message *không được mang content*, *được phép mang content rỗng*, hay *có một biểu diễn mang ý nghĩa rỗng ở tầng ứng dụng*.

Ví dụ, `204 No Content` quy định **response không có content**. Trong khi đó, `200 OK` với `Content-Length: 0` có thể là **response thành công với nội dung dài 0 byte**. Một response khác có body là `[]` sẽ chứa **2 byte ASCII**, dù ứng dụng hiểu đó là danh sách rỗng.

Hiểu đúng sự khác biệt này giúp đọc status code và header/body chính xác, tránh parse JSON khi không có byte, thiết kế phản hồi API rõ ràng, phân tích cache/redirect, và chẩn đoán lỗi truyền tải trên HTTP/1.1, HTTP/2 và HTTP/3.

## 1. Ba khái niệm cần phân biệt

| Khái niệm | Ở tầng HTTP | Ví dụ | Điều client nên hiểu |
| --- | --- | --- | --- |
| **Không có content** | Method/status hoặc framing xác định rằng không có nội dung của thông điệp | Response `204 No Content`; response của `HEAD` | Không chờ, không parse response body |
| **Content dài 0 byte** | Trường hợp được phép có content, nhưng số byte thực tế bằng 0 | `HTTP/1.1 200 OK` kèm `Content-Length: 0` | Đã hoàn tất phần body có độ dài 0; vẫn xử lý ý nghĩa status |
| **Dữ liệu có nghĩa “rỗng” ở tầng ứng dụng** | Content chứa một biểu diễn hợp lệ, có byte nhưng giá trị ứng dụng trống | JSON `[]`, `{}`, `""` hoặc `null` | Phải đọc và parse các byte để lấy giá trị |

Điểm then chốt: **số byte bằng 0 không tự xác định ngữ nghĩa HTTP**. Muốn biết đây là response `204`, một representation rỗng của `200`, hay request có body rỗng, phải xét **method + status + các trường HTTP + framing + hợp đồng API**.

```mermaid
flowchart TD
    A["Nhận HTTP message"] --> B{"Method/status có cấm response content?"}
    B -->|"Có"| C["Không đọc response content"]
    B -->|"Không"| D["Áp dụng framing theo phiên bản HTTP"]
    D --> E{"Độ dài content bằng 0?"}
    E -->|"Có"| F["Không có byte để parse; diễn giải theo status/API"]
    E -->|"Không"| G["Đọc đủ byte; giải content coding, parse media type"]
    G --> H{"Giá trị ứng dụng có thể rỗng?"}
    H -->|"Có hoặc không"| I["Xử lý theo hợp đồng ứng dụng"]
```

Sơ đồ là **mô hình đọc hiểu**, không phải một parser HTTP đầy đủ: response `205`, `CONNECT`, framing HTTP/1.1 và các phiên bản giao thức có quy tắc riêng sẽ được giải thích bên dưới.

## 2. Response `200` dài 0 byte khác response `204` thế nào?

Xem hai HTTP/1.1 response:

**Trường hợp A: thành công và body dài 0 byte**

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 0

```

**Trường hợp B: status quy định không có content**

```http
HTTP/1.1 204 No Content
ETag: "item-v2"

```

Ở cả hai code block, sau dòng trống kết thúc header không có byte body nào được minh họa. Tuy nhiên:

- `200 OK` là status thành công thông thường. Với `Content-Length: 0`, **độ dài body của response này bằng 0**. Nếu API đã hứa trả một JSON document, client có thể coi body rỗng là vi phạm hợp đồng, dù status là `200`.
- `204 No Content` có ngữ nghĩa **server đã xử lý yêu cầu thành công và không gửi thêm response content**. Client phải biết từ status rằng không cần parse body. Trường `ETag`, nếu được gửi đúng ngữ cảnh, là metadata chứ không phải body.
- Bên gửi **không được đặt `Content-Length` trong response `204`** theo quy tắc HTTP/1.1. Không dùng `Content-Length: 0` để “minh họa” cho `204`.

**Dòng trống trong HTTP/1.1** chỉ kết thúc header section. Cách biết response đã hết phụ thuộc vào status/method và framing. Ở `204`, status tự quy định không có body; ở `200` ví dụ trên, `Content-Length: 0` phân định độ dài body bằng không.

### 2.1. Vì sao client cần biết sự khác biệt?

Giả sử ứng dụng đặt quy tắc:

| Response | Cách ứng dụng thường xử lý |
| --- | --- |
| `200 OK` kèm JSON `{"id":42}` | Parse JSON rồi hiển thị dữ liệu |
| `200 OK` kèm `Content-Length: 0` | Không có JSON document để parse; cần xét hợp đồng API |
| `204 No Content` | Xác nhận thao tác thành công, không kỳ vọng body |
| `404 Not Found` kèm JSON lỗi | Đọc status lỗi rồi có thể parse body giải thích lỗi |
| `304 Not Modified` | Dùng metadata/cache theo quy tắc, không kỳ vọng response content |

Không nên viết logic kiểu “không có body thì chắc chắn server trả `204`” hoặc “mọi `2xx` đều có JSON”. HTTP status và content là hai chiều thông tin liên quan nhưng khác nhau.

## 3. Request không có body và request khai báo body dài 0 byte

Trong HTTP/1.1, một request **không có** `Transfer-Encoding` và **không có** `Content-Length` được phân định là **message body dài 0 byte**:

```http
GET /items/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Trường hợp khác, client có thể gửi request với độ dài được khai báo rõ:

```http
POST /jobs/retry HTTP/1.1
Host: api.example.test
Content-Length: 0

```

Ở request thứ hai, `Content-Length: 0` **nói rõ chiều dài phần body là 0 byte** khi trường này được dùng để phân định request. Không có byte JSON hay form data nào phía sau dòng trống.

So sánh kỹ:

| Tiêu chí | Request không có `Content-Length` / `Transfer-Encoding` | Request có `Content-Length: 0` |
| --- | --- | --- |
| Số byte body theo HTTP/1.1 | 0 | 0 |
| Tín hiệu framing | Độ dài 0 theo quy tắc mặc định của request | Độ dài 0 được khai báo tường minh |
| Có thể phân biệt bằng header? | Có | Có |
| Cùng ý nghĩa nghiệp vụ không? | **Không có kết luận chung** | Do method, endpoint và hợp đồng API quy định |
| Có tự động là JSON document rỗng hợp lệ? | Không | Không |

Một API có thể quyết định phân biệt “không cung cấp payload” với “cung cấp payload rỗng”, ví dụ trong kiểm tra đầu vào. Nhưng **HTTP không quy định một quy tắc nghiệp vụ chung** rằng mọi server phải hành xử khác nhau chỉ vì có hoặc không có `Content-Length: 0`.

### 3.1. Method nào thường không mang request content?

- `GET` chủ yếu yêu cầu lấy representation; HTTP **không định nghĩa ngữ nghĩa chung** cho content của request `GET`. Không nên gửi request body với `GET` nếu không có thỏa thuận và lý do rõ ràng.
- `HEAD` tương tự `GET` về việc yêu cầu metadata của response nhưng **response không chứa content**. Đó là quy tắc response, không nên nhầm với việc xem tất cả request `HEAD` đều được giao thức cấm gửi body.
- `POST` và `PUT` thường có dữ liệu đầu vào, nhưng **không bắt buộc mọi request phải có body dài hơn 0 byte**. Endpoint có thể chấp nhận hoặc từ chối dữ liệu rỗng theo hợp đồng.
- `DELETE` có thể không cần request content; không được suy ra việc gửi body sẽ được mọi thành phần hiểu giống nhau.

**Không dùng sự có mặt/thiếu vắng request body để thay thế method.** Request `POST` có `Content-Length: 0` vẫn là `POST`, không biến thành `GET`.

## 4. Những response không được mang content

HTTP có các trường hợp mà **ngữ nghĩa method/status xác định trước việc không có response content**. Trước khi xem `Content-Type` hay đọc body, client phải nhận diện chúng.

| Trường hợp | Response content? | Lưu ý khi đọc HTTP/1.1 |
| --- | --- | --- |
| Status `1xx` (ví dụ `100 Continue`) | **Không có** | Đây thường là response tạm thời, sau đó còn response cuối cùng |
| Status `204 No Content` | **Không có** | Response kết thúc ngay sau header; không gửi `Content-Length` |
| Status `304 Not Modified` | **Không có** | Dùng với request có điều kiện/cache; một số metadata có thể đi kèm |
| Response cho request `HEAD` | **Không có** | `Content-Length` có thể mô tả độ dài của response `GET` tương ứng nếu đáp ứng điều kiện chuẩn |
| Status `205 Reset Content` | **Không có content** | Trong HTTP/1.1 có thể báo độ dài body 0 bằng `Content-Length: 0` theo quy tắc riêng |
| Response `2xx` cho `CONNECT` thành công | Không có HTTP response content thông thường sau header | Kết nối chuyển thành **tunnel**; các byte tiếp theo là dữ liệu đường hầm |

### 4.1. `HEAD`: có thể có field độ dài mà vẫn không có body

Request:

```http
HEAD /report.pdf HTTP/1.1
Host: files.example.test

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

Ở đây `Content-Length: 4096` **không yêu cầu client đọc thêm 4.096 byte sau dòng trống**. Response của `HEAD` không có body. Khi trường `Content-Length` được gửi hợp lệ trong response `HEAD`, giá trị phải tương ứng số byte content mà response của `GET` tương ứng sẽ gửi theo điều kiện chuẩn.

Sai lầm thường gặp là chỉ dựa vào `Content-Length` để quyết định đọc body mà không biết request ban đầu dùng method `HEAD`. Parser như vậy có thể treo chờ 4.096 byte sẽ không được gửi.

### 4.2. `304`: không gửi lại representation nhưng có thể mô tả nó

Request kiểm tra bản cache:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v4"

```

Response:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v4"
Cache-Control: max-age=120

```

`304` **không có response content**, dù `ETag` và `Cache-Control` có thể giúp cache cập nhật metadata và dùng lại representation đã lưu khi phù hợp. Client không thể tìm nội dung tài nguyên bằng cách parse JSON trong response `304`.

Một response `304` có thể chứa `Content-Length` **chỉ khi** giá trị bằng số byte content sẽ được gửi trong response `200 OK` tương ứng cho request `GET`. Đây là trường hợp đặc biệt: **field độ dài không có nghĩa response `304` đang chuyển từng ấy byte**.

### 4.3. `205 Reset Content`: ví dụ cho thấy `Content-Length: 0` không tự chứng minh content tồn tại

```http
HTTP/1.1 205 Reset Content
Content-Length: 0

```

`205` yêu cầu phía nhận đặt lại giao diện nhập liệu theo ngữ nghĩa status; server **không được tạo response content**. Trong HTTP/1.1, `Content-Length: 0` là một cách hợp lệ để báo body dài 0 cho `205`. Khác với `204`, response `205` có quy tắc riêng cho tín hiệu framing.

Điều này cho thấy vì sao không thể định nghĩa “có content rỗng” chỉ bằng cách thấy `Content-Length: 0`: **status vẫn là yếu tố quyết định**.

## 5. JSON rỗng, giá trị `null` và body không có byte là ba chuyện khác nhau

Giả sử API dùng media type `application/json`. Các payload sau **khác nhau ở cấp byte và cấp dữ liệu**:

| Body thực tế | Số byte ASCII/UTF-8 | Giá trị khi parse JSON | Nhận xét |
| --- | ---: | --- | --- |
| Không có byte nào | 0 | **Không parse được một JSON document** | Input rỗng không phải JSON hợp lệ |
| `null` | 4 | JSON null | Có một giá trị JSON hợp lệ |
| `{}` | 2 | Object rỗng | Có một object JSON hợp lệ |
| `[]` | 2 | Array rỗng | Có một array JSON hợp lệ |
| `""` | 2 | Chuỗi rỗng | Có một chuỗi JSON hợp lệ |
| `0` | 1 | Số 0 | Số 0 không đồng nghĩa body 0 byte |

Ví dụ response trả danh sách rỗng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

[]
```

Đây là **body dài 2 byte**, đủ để parse thành một JSON array rỗng. Nếu đổi thành:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

Thì không có byte để parse: một JSON parser tuân thủ chuẩn sẽ **không thể parse tài liệu rỗng thành `[]` hay `null`**. `Content-Type: application/json` chỉ cung cấp metadata; nó không tự tạo ra một JSON document.

Vì vậy, khi thiết kế API cần công bố rõ trường hợp “không tìm thấy phần tử” hay “tập kết quả rỗng” sẽ trả status và dữ liệu nào. Chẳng hạn, một API danh sách có thể chọn `200 OK` với `[]` để giữ kiểu dữ liệu nhất quán, trong khi thao tác cập nhật không cần kết quả có thể chọn `204 No Content`. Đó là **quyết định hợp đồng API** trong phạm vi ngữ nghĩa HTTP, không phải quy tắc buộc mọi API dùng giống nhau.

### 5.1. Độ dài dữ liệu sau mã hóa có thể khác ý nghĩa rỗng

Một file rỗng có thể được truyền với **nội dung mã hóa** bằng `Content-Encoding: gzip`. Dữ liệu đã nén có thể dài hơn 0 byte dù giải nén ra chuỗi dài 0 byte. `Content-Length`, khi áp dụng trong HTTP/1.1, tính theo **byte message body sau content coding**, không phải số ký tự hay kích thước dữ liệu sau giải mã.

Ngược lại, trong HTTP/1.1 `Transfer-Encoding: chunked` tạo thêm các byte **framing** (dòng kích thước chunk, CRLF, last-chunk) ngay cả khi nội dung ứng dụng dài 0 byte. Không được tính các byte framing thành content của ứng dụng.

## 6. HTTP/1.1 xác định độ dài body như thế nào?

Trên HTTP/1.1, dấu `CRLF` và dòng trống kết thúc phần header. Sau đó, cần biết **có body hay không** và **bao nhiêu byte** thuộc body. Bộ đọc áp dụng quy tắc framing với thứ tự ưu tiên của RFC 9112.

| Tình huống HTTP/1.1 | Ranh giới message body |
| --- | --- |
| Response cho `HEAD`; status `1xx`, `204`, `304` | Không có body; message kết thúc tại dòng trống sau header |
| Response thành công `2xx` cho `CONNECT` | Sau header chuyển sang tunnel |
| Có `Transfer-Encoding` với final coding `chunked` | Đọc đến last-chunk, trailer (nếu có), dòng trống cuối |
| Không có `Transfer-Encoding`, có `Content-Length: N` hợp lệ và được phép | Đọc đúng **N byte** |
| Request thiếu cả `Transfer-Encoding` và `Content-Length` | Body dài **0 byte** |
| Response được phép có body nhưng thiếu cả hai field xác định độ dài | Body kéo dài tới khi kết nối đóng (*close-delimited*) |

Trong bảng, các ngoại lệ status/method được xét **trước** trường hợp `Content-Length` thông thường. Nếu thông điệp có các field framing sai hoặc mâu thuẫn, phải xử lý theo quy tắc lỗi của RFC 9112.

### 6.1. Một `200 OK` dùng chunked nhưng content rỗng

Ví dụ biểu diễn HTTP/1.1 ở dạng dễ đọc:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

0

```

Phần chunked body có thể biểu diễn theo ký hiệu byte:

```text
0\r\n
\r\n
```

`0` là kích thước *last-chunk* (hệ thập lục phân); `CRLF` cuối kết thúc trailer section rỗng. Sau khi giải transfer coding, **content của ví dụ dài 0 byte**, dù trên luồng HTTP/1.1 có các byte phục vụ framing. Đừng nhầm số byte truyền trên wire với số byte content ứng dụng.

### 6.2. Đóng kết nối có thể tạo một response body dài 0 byte

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

```

Giả sử server đóng kết nối **ngay sau dòng trống** mà không gửi byte body nào. Với một response có thể mang body nhưng không có `Content-Length` hay `Transfer-Encoding`, quy tắc close-delimited xác định body kết thúc khi kết nối đóng. Kết quả thu được ở đây là **0 byte body**.

Tuy nhiên, cách này khó phân biệt “server hoàn tất bình thường” với “kết nối bị cắt trước khi gửi đủ dữ liệu” nếu chỉ nhìn độ dài nhận được. Vì vậy, với response có content, framing có độ dài rõ ràng thường giúp kiểm tra tính đầy đủ đáng tin cậy hơn.

### 6.3. Thấy `Content-Length: 0` chưa đủ để suy ra toàn bộ điều kiện hợp lệ

Khi đọc hoặc tạo HTTP/1.1 message:

- Không gửi đồng thời `Transfer-Encoding` và `Content-Length` để mô tả cùng một message; sự khác biệt cách parse có thể dẫn tới request smuggling.
- Với `204`, **không gửi `Content-Length`**, kể cả giá trị `0`.
- Với `HEAD` và `304`, có ngoại lệ cho phép field độ dài mô tả response `GET` tương ứng; **không đọc body** chỉ vì field này có mặt.
- Với `205`, có thể dùng `Content-Length: 0` theo quy tắc riêng nhưng **không được gửi content**.
- Với HTTP/1.1 request không khai báo framing, mặc định message body dài 0 byte.
- Với `200 OK` cho phép content, `Content-Length: 0` chỉ ra chiều dài body là 0; không tự nói body đó “bị thiếu” hay “đúng hợp đồng”.

## 7. HTTP/2 và HTTP/3: kết thúc stream không phải dấu CRLF

Trong HTTP/2 và HTTP/3, method, status, HTTP fields và content vẫn giữ cùng ngữ nghĩa, nhưng cú pháp truyền tải **không dùng start-line, các dòng header và dòng trống của HTTP/1.1**.

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Thông tin điều khiển | Request/status line | Pseudo-header như `:method`, `:status` | Pseudo-header tương tự |
| HTTP fields | Các dòng `Name: value` | HEADERS frame, nén HPACK | HEADERS frame, nén QPACK |
| Dữ liệu content | Byte body theo framing HTTP/1.1 | DATA frame trên stream | DATA frame trên QUIC request stream |
| Kết thúc message | Theo method/status, độ dài, chunked hoặc đóng kết nối | Kết thúc stream, ví dụ cờ `END_STREAM` | Kết thúc request stream (FIN) |
| Thông điệp không có content | Xét method/status và framing | Xét method/status và các frame/stream tương ứng | Tương tự theo QUIC stream |

Trong HTTP/2, một response chỉ có HEADERS frame mang `:status: 204` và đánh dấu `END_STREAM` sẽ kết thúc mà không cần DATA frame. Đối với response `200` có body 0 byte, có thể kết thúc stream ngay sau header mà không gửi DATA chứa byte ứng dụng. Vì thế **việc không quan sát thấy DATA byte không đủ để phân biệt `200` với `204`**: vẫn phải đọc status.

HTTP/3 tương tự: việc không có DATA byte trước khi kết thúc request stream **không tự quy định status**. Stream kết thúc là dấu phân định truyền tải; method/status và API quyết định ý nghĩa content.

> **Lưu ý:** Một DATA frame dài 0 byte, khi hợp lệ, cũng không tạo ra byte content ứng dụng. Không dùng số lượng frame làm thước đo số byte content hoặc thay thế việc đọc method/status.

## 8. Cache, redirect và content negotiation khi response không có content

### 8.1. Cache: `304` không phải một response `200` rỗng

Client có cache biểu diễn trước đó và gửi:

```http
GET /guide HTTP/1.1
Host: docs.example.test
If-None-Match: "guide-v8"

```

Server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "guide-v8"
Cache-Control: max-age=60

```

Response `304` **không có representation content**, nhưng điều đó **không có nghĩa tài nguyên có độ dài 0 byte**. Cache có thể sử dụng bản đã lưu phù hợp sau khi cập nhật metadata theo quy tắc cache. Đánh đồng `304` với `200` và body rỗng có thể khiến client xóa nhầm dữ liệu đã lưu.

### 8.2. Redirect: có thể không gửi body nhưng vẫn yêu cầu hành động tiếp

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

Response `302` này có body **0 byte**. `Location` vẫn cung cấp URI để client cân nhắc gửi request tiếp theo. **Body rỗng không làm mất ngữ nghĩa redirect**; status và header quyết định cách xử lý. Các status `303`, `307` và `308` có quy tắc riêng về method của request tự động theo redirect.

### 8.3. Content negotiation: metadata không tự tạo nội dung

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json

```

Client muốn JSON, nhưng nếu server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0

```

thì response vẫn có **0 byte** để parse. `Accept` ở request là mong muốn của client; `Content-Type` ở response là metadata kiểu dữ liệu, **không đảm bảo có một JSON document hợp lệ**. Nếu API đã cam kết trả JSON object/list cho `200`, client cần nhận diện sự bất nhất này ở **hợp đồng API**.

Trong trường hợp server không thể cung cấp representation phù hợp với yêu cầu thương lượng và chọn từ chối, nó có thể trả `406 Not Acceptable`; mã này cũng không tự quy định bắt buộc có hay không có body.

## 9. Thực hành đọc log và phát hiện lỗi

Khi xem một request/response trong DevTools, proxy log hoặc `curl -v`, hãy phân tích theo thứ tự:

1. **Xác định method và status:** request `HEAD`? response `204`, `205`, `304` hay `200`? Đây là bước quyết định những trường hợp không được mang content.
2. **Đọc header/framing:** có `Content-Length`, `Transfer-Encoding` không? Có field chỉ mô tả representation của `GET` tương ứng như trong `HEAD` hoặc `304` không?
3. **Xem body byte thực tế:** độ dài là 0 hay chỉ hiển thị trống do công cụ không giải mã nội dung? Chữ Unicode, dữ liệu nén và chunk framing có thể khiến số byte khác số ký tự.
4. **Phân biệt rỗng ở cấp HTTP và ứng dụng:** có body `[]`/`{}`/`null` không, hay thật sự không có byte để parse?
5. **Đối chiếu hợp đồng API:** endpoint có hứa `204`, `200` với JSON array, hay cho phép `200` với body 0 byte?
6. **Xem cache/redirect:** `304` có thể sử dụng bản lưu; `302`/`Location` có thể dẫn đến request mới dù response body rỗng.
7. **Kiểm tra transport nếu nghi thiếu dữ liệu:** body còn thiếu so với framing, stream bị reset hoặc kết nối đóng bất thường khác với body có độ dài 0 được phân định hợp lệ.

| Hiện tượng | Kết luận cần tránh | Hướng kiểm tra |
| --- | --- | --- |
| `200` nhưng không parse được JSON | “HTTP `200` bảo đảm JSON hợp lệ” | Kiểm tra số byte, `Content-Type` và hợp đồng |
| `204` có `Content-Type` | “Có header kiểu dữ liệu nghĩa là có body” | Xét status: `204` không có content |
| `HEAD` có `Content-Length: 4096` | “Client phải đọc 4.096 byte” | `HEAD` không trả body |
| `304` không có body | “Bản cache dài 0 byte” | Đọc validator và dữ liệu cache đã lưu |
| Request `POST` có `Content-Length: 0` | “Đây là `GET` hoặc JSON null” | Method vẫn là `POST`; body 0 byte không phải JSON null |
| `200` có chunked với last-chunk `0` ngay | “Đã truyền một ký tự `0` ứng dụng” | Bỏ chunk framing; content dài 0 byte |
| Response đến chậm rồi kết nối reset | “Đó là một body rỗng hợp lệ” | So sánh framing và xác định response đã hoàn tất chưa |

### 9.1. Quan sát bằng curl

Có thể dùng một endpoint kiểm thử mà bạn kiểm soát:

```bash
# Yêu cầu nhận response headers và body (nếu có)
curl --http1.1 -i -v https://example.org/

# Gửi POST với request body rỗng đến endpoint kiểm thử của bạn
curl --http1.1 -i -v -X POST --data-binary '' http://localhost:8080/jobs/retry

# Gửi HEAD: không kỳ vọng response body
curl --http1.1 -I -v https://example.org/
```

Các địa chỉ là ví dụ; lệnh tới `localhost:8080` chỉ chạy thành công khi có server tương ứng. Hãy **xem header mà công cụ thực sự gửi** để xác nhận có `Content-Length: 0` hoặc cách framing khác, thay vì giả định mọi phiên bản client tự tạo header giống nhau. Với HTTPS, output của `curl` là thông tin HTTP sau khi công cụ xử lý TLS, không phải text có thể nhìn trực tiếp trên gói mạng đã mã hóa.

## 10. Câu hỏi tự kiểm tra

**Câu 1.** Hai response `200 OK` với `Content-Length: 0` và `204 No Content` có cùng status semantics không?

**Đáp án:** Không. `200` có thể cho phép content dài 0 byte; `204` khẳng định response không có content. Đối chiếu hợp đồng API để biết cách ứng dụng xử lý.

**Câu 2.** `Content-Type: application/json` với body 0 byte có nghĩa body là JSON `null` không?

**Đáp án:** Không. JSON `null` dài **4 byte ASCII**; body 0 byte không phải một JSON document hợp lệ.

**Câu 3.** Một request `POST` thiếu cả `Content-Length` lẫn `Transfer-Encoding` trong HTTP/1.1 có bao nhiêu byte message body?

**Đáp án:** **0 byte** theo quy tắc framing HTTP/1.1 của request. HTTP không quy định chung endpoint phải chấp nhận thao tác đó.

**Câu 4.** Response `HEAD` có `Content-Length: 4096`. Client phải đọc bao nhiêu byte response body?

**Đáp án:** **0 byte**. Field có thể mô tả độ dài content của response `GET` tương ứng khi hợp lệ.

**Câu 5.** `304 Not Modified` không mang body thì có nghĩa tài nguyên trong cache đã biến thành rỗng?

**Đáp án:** Không. `304` phục vụ xác thực lại và sử dụng biểu diễn đã lưu phù hợp; response `304` không gửi lại representation content.

**Câu 6.** `[]` và body 0 byte đều là “danh sách rỗng” trong JSON?

**Đáp án:** Không. `[]` là JSON array rỗng hợp lệ và có **2 byte ASCII**; body 0 byte không tạo thành bất kỳ JSON value hợp lệ nào.

**Câu 7.** Có thể gửi `Content-Length: 0` kèm response `204` như cách ghi rõ response không có content?

**Đáp án:** **Không** theo HTTP/1.1: không được gửi `Content-Length` trong response `204`. Ngược lại, `205 Reset Content` có quy tắc riêng cho phép thông báo body dài 0 bằng `Content-Length: 0` nhưng vẫn không gửi content.

**Câu 8.** Một response chunked có byte framing `0\r\n\r\n`. Content ứng dụng dài bao nhiêu?

**Đáp án:** **0 byte**. Chuỗi này là last-chunk cùng dấu kết thúc trailer section, không phải ký tự `0` của content ứng dụng.

**Câu 9.** Với HTTP/2, nếu không có DATA frame chứa byte ứng dụng, có thể suy ra status `204` không?

**Đáp án:** Không. Một response `200` cũng có thể hoàn tất với content dài 0 byte. Cần đọc `:status` và ngữ nghĩa message; các stream/frame chỉ cho biết cách truyền tải.

## Ghi nhớ

**“Không có content” là một nhận định về ngữ nghĩa message; “content dài 0 byte” là một nhận định về độ dài dữ liệu.** Chúng có thể trông giống nhau trong log nhưng không tự thay thế cho nhau. Trong HTTP/1.1, request thiếu trường framing có body 0 byte theo mặc định; `Content-Length: 0` nói body có độ dài 0 khi được áp dụng, nhưng chưa đủ xác định ngữ nghĩa response. Response cho `HEAD`, các status `1xx`, `204`, `304` và `205` có quy tắc không mang content; `CONNECT` thành công chuyển sang tunnel. Ở tầng ứng dụng, `[]`, `{}` và `null` là các JSON value **có byte**, hoàn toàn khác một body rỗng.

### Tài liệu chuẩn

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): content, `Content-Length`, ngữ nghĩa method và status `200`/`204`/`205`/`304`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, độ dài body, chunked encoding và các ngoại lệ theo status/method.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): DATA, HEADERS, `END_STREAM` và cách kết thúc stream.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP message trên QUIC request stream.
