# Kiểm thử kiểu nội dung, bộ mã ký tự và dữ liệu không hợp lệ

Một thông điệp HTTP có thể truyền đến server thành công nhưng vẫn không thể xử lý: client khai báo JSON trong khi gửi văn bản, sử dụng bộ mã ký tự không tương thích, nén dữ liệu sai cách hoặc gửi JSON có cú pháp đúng nhưng vi phạm quy tắc nghiệp vụ. Ngược lại, server có thể xử lý request đúng mà trả về một biểu diễn client không chấp nhận hoặc body có byte không đúng với `Content-Type` đã công bố.

Bài này thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Phạm vi module là hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; thực hành đọc thông điệp, phân tích cache, redirect, content negotiation và lỗi truyền tải để giao tiếp client–server đúng ngữ nghĩa. Ở đây, chúng ta tập trung vào việc xác minh **kiểu nội dung**, **bộ mã ký tự** và **đường xử lý dữ liệu không hợp lệ** ở cả chiều request lẫn response.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

1. Phân biệt vai trò của `Content-Type`, `Accept`, tham số `charset`, `Content-Encoding` và `Accept-Encoding`.
2. Kiểm tra media type của request và response, bao gồm JSON, text, form, multipart và biểu diễn lỗi.
3. Xác minh byte UTF-8 thực tế, nhận diện BOM, byte sequence hỏng và header khai báo sai bộ mã ký tự.
4. Chọn và kiểm thử status phù hợp cho payload không hợp lệ, đặc biệt `400`, `406`, `413`, `415` và `422`.
5. Thiết kế test âm tính có phân biệt lỗi cú pháp, lỗi ngữ nghĩa, lỗi thương lượng nội dung và lỗi framing.
6. Dùng `curl` và Java `HttpClient`/JUnit 5 để xác nhận hành vi quan sát được, đồng thời biết khi nào phải kiểm tra byte thực trên đường truyền.

## 2. Bản đồ từ header đến dữ liệu

Giả sử client tạo một request như sau:

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Accept-Encoding: gzip

{"name":"Hà","age":24}
~~~

Đọc request theo ba lớp:

- **Định dạng của dữ liệu được gửi:** `Content-Type: application/json` cho biết request content là JSON. Từ đó server chọn parser phù hợp.
- **Định dạng phản hồi client mong muốn:** `Accept: application/json` mô tả representation mà client có thể tiếp nhận. Nó không biến request body thành JSON.
- **Cách mã hóa/nén representation:** `Accept-Encoding: gzip` nói client có khả năng nhận content coding gzip trong phản hồi. Nó **không nói** văn bản dùng UTF-8, ISO-8859-1 hay bộ mã ký tự nào.

| Thành phần | Nằm ở đâu | Mục đích | Nhầm lẫn thường gặp |
| --- | --- | --- | --- |
| `Content-Type` | Request hoặc response | Khai báo media type của representation, có thể có tham số như `charset` | Tưởng đây là yêu cầu chọn kiểu phản hồi |
| `Accept` | Request | Khai báo media type phản hồi chấp nhận được, có thể dùng wildcard và trọng số `q` | Tưởng đây là kiểu của request body |
| `charset` | Tham số của một số media type | Diễn giải byte văn bản thành ký tự theo định dạng áp dụng | Tưởng mọi media type đều định nghĩa tham số này |
| `Content-Encoding` | Request hoặc response | Khai báo content coding đã áp dụng, ví dụ `gzip` | Nhầm nén gzip với mã ký tự UTF-8 |
| `Accept-Encoding` | Request | Khai báo content coding phản hồi có thể tiếp nhận | Nghĩ nó chỉ định charset |
| `Accept-Charset` | Request | Tùy chọn thương lượng bộ mã ký tự với media type có hỗ trợ | Mặc định luôn phải hiện diện khi dùng JSON |
| `Content-Length` | Request hoặc response (khi được phép) | Số **byte** nội dung thông điệp theo ngữ nghĩa HTTP | Đếm ký tự Unicode hoặc số phần tử JSON |
| `Vary` | Response | Báo cache biết các trường request ảnh hưởng đến lựa chọn representation | Cache dùng nhầm body của biến thể khác |

**Trình tự suy luận khi kiểm thử:** đọc status và các header → xác định body có được phép xuất hiện không → lấy byte nội dung thực tế → xử lý content coding nếu có → diễn giải bytes theo quy tắc của media type/charset → parse cú pháp → kiểm tra schema và quy tắc nghiệp vụ.

Một response `204 No Content` không có body để parse dù có header metadata; `HEAD` cũng không mang response content. Đừng tự động yêu cầu `Content-Type` và JSON body cho mọi response thành công.

## 3. Kiểm thử Content-Type: server có hiểu đúng representation không?

### 3.1. Media type và tham số

Ví dụ những giá trị thường gặp:

~~~http
Content-Type: application/json
Content-Type: application/problem+json
Content-Type: text/plain; charset=UTF-8
Content-Type: application/x-www-form-urlencoded
Content-Type: multipart/form-data; boundary=abc123
Content-Type: application/octet-stream
~~~

`application/json` chỉ JSON; `application/problem+json` là định dạng thông báo lỗi theo Problem Details; `text/plain` chỉ văn bản thuần; `application/x-www-form-urlencoded` dùng mã hóa tên–giá trị trong body; `multipart/form-data` chứa các phần phân tách bằng boundary; `application/octet-stream` biểu thị dữ liệu byte tổng quát.

Các tên media type, tên tham số và tên header không phân biệt chữ hoa/chữ thường theo cú pháp tương ứng. Vì vậy, một test không nên so sánh raw string `Content-Type` một cách cứng nhắc nếu thứ tự tham số, dấu cách hoặc kiểu chữ được phép khác nhau. **Giá trị boundary** lại phải khớp chính xác với delimiter thực tế của multipart.

Khi API chỉ nhận JSON, có thể định nghĩa các trường hợp:

- Gửi JSON UTF-8 hợp lệ và `Content-Type: application/json` → xử lý thành công.
- Gửi cùng byte JSON nhưng khai báo `text/plain` hoặc `application/xml` → **415 Unsupported Media Type**, nếu hợp đồng yêu cầu JSON.
- Gửi body có nội dung nhưng **thiếu** `Content-Type` → hành vi dựa trên hợp đồng; với API quy định bắt buộc khai báo JSON, nên kiểm thử rằng request bị từ chối bằng status lỗi đã thỏa thuận (thường là 415).
- Gửi `Content-Type: application/json` nhưng bytes không phải JSON hợp lệ → lỗi phân tích cú pháp (thường **400 Bad Request**), không nên mặc định gán 415 khi media type đã được hỗ trợ.

**Không suy đoán media type từ vài byte đầu** để âm thầm chấp nhận một request khai báo sai. Một số hệ thống có cơ chế phát hiện định dạng, nhưng test phải bám vào hợp đồng API và tránh để content sniffing che giấu lỗi tích hợp.

### 3.2. JSON, form và multipart có hợp đồng khác nhau

| Kiểu nội dung | Body minh họa | Điều nên kiểm thử |
| --- | --- | --- |
| `application/json` | `{"name":"Hà"}` | JSON parser, Unicode UTF-8, cấu trúc field, kiểu dữ liệu |
| `application/x-www-form-urlencoded` | `name=H%C3%A0&age=24` | Percent decoding, dấu `+` cho khoảng trắng theo quy tắc form, tên khóa lặp |
| `multipart/form-data; boundary=abc123` | Các part có `Content-Disposition: form-data; name="..."` | Boundary khớp body, field và file part, giới hạn kích thước, filename |
| `text/plain; charset=UTF-8` | `Xin chào` | Byte hợp lệ theo charset được công bố, newline và quy tắc text |
| `application/octet-stream` | Dãy byte nhị phân | So khớp byte/checksum, không chuyển thành String tùy tiện |

Ví dụ multipart tối giản:

~~~http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=demo

--demo
Content-Disposition: form-data; name="title"

Báo cáo
--demo
Content-Disposition: form-data; name="file"; filename="a.txt"
Content-Type: text/plain; charset=UTF-8

Nội dung
--demo--
~~~

Ở multipart, `boundary` là tham số thiết yếu để phân tách part. Thiếu boundary hoặc delimiter không khớp làm representation không parse được; mã lỗi thường là 400 nếu server đã nhận media type multipart nhưng cú pháp body/parameter không hợp lệ. Mỗi part có thể có `Content-Type` riêng; không áp một charset của field văn bản lên byte của file nhị phân.

## 4. Kiểm thử bộ mã ký tự: đừng nhầm ký tự với byte

### 4.1. UTF-8 là dãy byte, không phải một nhãn trang trí

Chuỗi `Hà` có hai ký tự hiển thị cơ bản nhưng biểu diễn UTF-8 gồm ba byte: `H` = `0x48`, `à` = `0xC3 0xA0`. Do đó độ dài ký tự và độ dài byte có thể khác nhau.

Trong Java:

~~~java
String text = "Hà";
byte[] utf8 = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);

System.out.println(text.length()); // 2 đơn vị UTF-16 trong ví dụ này
System.out.println(utf8.length);   // 3 byte UTF-8
~~~

`Content-Length` được hiểu theo **byte**, không phải số ký tự trong String. Với content coding như gzip, độ dài trên wire còn phụ thuộc dạng representation đã mã hóa, không phải độ dài JSON đã giải nén. Trong test thông thường nên để thư viện HTTP tính framing; tránh tự đặt `Content-Length` từ `String.length()`.

### 4.2. JSON và UTF-8

Theo RFC 8259, JSON trao đổi giữa các hệ thống ngoài một hệ sinh thái khép kín **phải dùng UTF-8**. Đăng ký media type `application/json` không định nghĩa tham số `charset`; vì vậy đừng dựa vào `charset=ISO-8859-1` để cho phép body JSON Latin-1. Một số server vẫn gửi hoặc chấp nhận `application/json; charset=utf-8` để tương thích, nhưng giá trị đó không thay đổi quy tắc mã hóa JSON và cần được xem xét theo hợp đồng của API.

Các ca nên có:

1. JSON UTF-8 hợp lệ có dấu tiếng Việt, emoji hoặc ký tự ngoài ASCII → parse đúng và phản hồi giữ nguyên thông tin.
2. JSON chứa byte UTF-8 hỏng (ví dụ `0xC3 0x28` trong chuỗi) → từ chối theo hợp đồng, thường 400; không âm thầm thay byte hỏng bằng ký tự `�`.
3. JSON có BOM UTF-8 đầu nội dung → kiểm thử chính sách rõ ràng: JSON producer **không được thêm BOM**; parser **có thể** bỏ qua BOM để tăng khả năng tương thích theo RFC 8259, vì vậy không mặc định mọi parser phải trả lỗi.
4. JSON có escape Unicode không tạo giá trị Unicode hợp lệ (ví dụ surrogate đơn lẻ `"\uD800"`) → quy định cách xử lý nhất quán; khả năng tương tác giữa các parser có thể khác nhau.
5. JSON hợp lệ về Unicode nhưng sai schema → kiểm thử ở lớp validation, không nhầm là lỗi encoding.

Để nhận biết byte không hợp lệ bằng Java thay vì âm thầm chuyển thành dấu thay thế, dùng decoder báo lỗi:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
~~~

### 4.3. Khi nào cần khai báo charset?

- Với `text/plain; charset=UTF-8`, tham số cho biết cách giải mã byte. Nếu media type có định nghĩa charset thì test nên đối chiếu cách server decode với giá trị đã công bố.
- Khi `text/plain` **không có charset**, không nên ngầm giả định có một mặc định ISO-8859-1 áp dụng cho mọi hệ thống. Cần dựa vào hợp đồng API hoặc ngữ cảnh có thẩm quyền.
- Với XML, encoding có thể được xác định từ BOM, XML declaration và tham số `charset` tùy tình huống; cần kiểm thử trường hợp chúng thống nhất và trường hợp mâu thuẫn theo quy tắc XML/media type.
- `application/x-www-form-urlencoded` dùng percent-encoding theo byte của bộ mã ký tự đã chọn; cùng chữ `à` trong UTF-8 trở thành `%C3%A0`. Test nên kiểm tra các trường hợp dấu cộng, dấu phần trăm, ký tự đặc biệt và khóa trùng nhau.
- Với upload file, không được dùng decoder UTF-8 cho toàn bộ byte nhị phân chỉ vì tên file hoặc field văn bản là Unicode.

## 5. Content negotiation: Content-Type và Accept là hai chiều khác nhau

Một client có thể **gửi JSON** đồng thời **chỉ muốn nhận XML**, như sau:

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"name":"Hà","age":24}
~~~

Nếu server nhận JSON nhưng không có representation XML cho endpoint, hệ thống có thể trả **406 Not Acceptable** theo chính sách thương lượng nghiêm ngặt. HTTP cũng cho phép origin server bỏ qua `Accept` và gửi representation khác trong một số tình huống; vì thế bài test phải dựa trên hợp đồng cụ thể, không coi 406 là kết quả bắt buộc trong mọi implementation.

Các ví dụ `Accept`:

~~~http
Accept: application/json
Accept: application/json, application/problem+json
Accept: application/json;q=0.9, text/plain;q=0.5
Accept: application/*;q=0.8, */*;q=0.1
Accept: application/json;q=0
~~~

`q` từ 0 đến 1 biểu thị độ ưu tiên. `q=0` có nghĩa media range tương ứng **không được chấp nhận**. Khi một media type khớp nhiều media range, quy tắc độ cụ thể và độ ưu tiên cần được xử lý nhất quán; đừng chọn dạng wildcard tùy tiện để vượt qua một khai báo cụ thể không chấp nhận JSON.

Trên response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":42,"name":"Hà"}
~~~

Nếu server lựa chọn representation dựa vào `Accept`, `Vary: Accept` giúp cache phân biệt các biến thể. Tương tự, nếu server thật sự chọn ngôn ngữ hay content coding dựa trên `Accept-Language` hoặc `Accept-Encoding`, hãy kiểm thử `Vary` tương ứng. Không thêm `Vary` cho header không ảnh hưởng đến lựa chọn representation.

**`Content-Encoding: gzip` không phải charset.** Một response có thể đồng thời có:

~~~http
Content-Type: text/plain; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Client giải nén gzip trước khi diễn giải byte văn bản là UTF-8. Với request nén, `Content-Encoding` mô tả cách client mã hóa representation gửi đến server; nếu server không hỗ trợ content coding đó, `415 Unsupported Media Type` cũng là status phù hợp. Request khai báo gzip nhưng body không phải gzip là trường hợp content coding lỗi; nên được kiểm thử riêng với trường hợp media type không hỗ trợ.

## 6. Phân biệt các loại dữ liệu không hợp lệ và status code

Không có một status duy nhất cho tất cả payload sai. Phải xác định **lỗi xảy ra ở tầng nào**:

| Lỗi | Ví dụ | Status thường phù hợp | Ghi chú |
| --- | --- | --- | --- |
| Media type request không được hỗ trợ | API chỉ nhận JSON nhưng request khai báo `text/plain` | **415 Unsupported Media Type** | Phân biệt với `Accept` |
| Content coding request không được hỗ trợ | `Content-Encoding: br` nhưng server không giải nén Brotli | **415 Unsupported Media Type** | 415 cũng liên quan content coding |
| Không có representation đáp ứng `Accept` | Client chỉ chấp nhận XML, API chỉ có JSON | **406 Not Acceptable** | Khi hợp đồng chọn từ chối thay vì bỏ qua `Accept` |
| Body sai cú pháp | `{"name":` hoặc JSON có dấu phẩy sai | **400 Bad Request** | Media type được nhận, cú pháp payload sai |
| Byte UTF-8 hỏng | Body JSON chứa `0xC3 0x28` | **400 Bad Request** thường gặp | Từ chối trước hoặc trong bước parse; hợp đồng phải rõ |
| Body đúng cú pháp nhưng không xử lý được ý nghĩa | `{"name":"An","age":-1}` trong API yêu cầu tuổi không âm | **422 Unprocessable Content** hoặc **400** | Chọn chính sách validation nhất quán |
| Request content vượt giới hạn server | JSON quá lớn, file upload vượt limit | **413 Content Too Large** | Không nhầm với lỗi schema |
| Header request quá lớn | Quá nhiều/ quá dài header | **431 Request Header Fields Too Large** | Khác lỗi kích thước body |
| Xung đột trạng thái tài nguyên | Tạo mã định danh đã tồn tại | **409 Conflict** có thể phù hợp | Lỗi trạng thái/ nghiệp vụ, không phải lỗi cú pháp JSON |
| Body bị ngắt giữa chừng | Kết nối mất khi còn thiếu byte content | Có thể không có response HTTP | Test transport và server log, không ép mọi lỗi thành 400 |

Phân biệt nhanh:

- **415** trả lời câu hỏi: *Server có hỗ trợ định dạng hoặc content coding mà request sử dụng không?*
- **406** trả lời câu hỏi: *Server có thể đưa ra một representation mà client chấp nhận không?*
- **400** thường chỉ request sai cú pháp hoặc không thể phân tích thành cấu trúc hợp lệ.
- **422** phù hợp khi media type được hiểu, cú pháp đúng nhưng nội dung instruction/validation không xử lý được; một số API quy định mọi validation error là 400, và test phải theo quy định đó.

Tránh trả **500 Internal Server Error** chỉ vì parser ném exception đối với dữ liệu do client gửi. Một payload không hợp lệ bình thường là lỗi phía request; lỗi xử lý exception là lỗi cần sửa ở server.

## 7. Ví dụ chuỗi phản hồi: cùng endpoint, lỗi ở các bước khác nhau

Giả sử fixture `POST /people` có hợp đồng:

- Nhận `Content-Type: application/json` với JSON UTF-8.
- Yêu cầu `name` là chuỗi không rỗng và `age` là số nguyên từ 0 đến 120.
- Thành công: `201 Created`, representation JSON của người đã tạo.
- Sai cú pháp hoặc UTF-8: 400; media type sai: 415; validation sai: 422.
- Chỉ xuất representation JSON khi client yêu cầu nội dung phản hồi; `Accept` loại trừ JSON sẽ nhận 406.
- Lỗi được mô tả bằng `application/problem+json` nếu hợp đồng quy định và có body.

**Trường hợp hợp lệ:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"name":"Hà","age":24}

HTTP/1.1 201 Created
Location: /people/101
Content-Type: application/json

{"id":101,"name":"Hà","age":24}
~~~

**Media type request không hỗ trợ:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Accept: application/json

{"name":"Hà","age":24}

HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"type":"about:blank","title":"Unsupported Media Type","status":415}
~~~

**Sai cú pháp JSON:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"name":"Hà","age":

HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
~~~

**JSON hợp lệ nhưng sai quy tắc nghiệp vụ:**

~~~http
POST /people HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"name":"An","age":-1}

HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Unprocessable Content","status":422}
~~~

Các thông điệp trên là **minh họa**, không phải byte dump literal của một kết nối duy nhất. Một số header HTTP/1.1 để đóng khung response đã được lược bỏ cho dễ đọc. Trong kiểm thử thật, cần ghi nhận từng request–response riêng biệt, không gửi một response HTTP như thể nó là phần tiếp nối của request body.

**Problem Details:** `application/problem+json` theo RFC 9457 là một media type riêng để mô tả lỗi máy đọc được, thường có `type`, `title`, `status`, `detail` và `instance`. Không bắt mọi API phải dùng định dạng này; khi đã chọn, test nên xác nhận schema, status và kiểu dữ liệu, đồng thời không yêu cầu thông điệp lỗi tiếng Anh cố định nếu hợp đồng cho phép bản địa hóa.

## 8. Ma trận ca kiểm thử đầu vào và đầu ra

Giữ fixture `POST /people` ổn định, tạo dữ liệu riêng cho mỗi request thành công để tránh trùng identifier. Một ma trận nền tảng:

| ID | Đầu vào/điều kiện | Kết quả mong đợi theo fixture | Lỗi muốn phát hiện |
| --- | --- | --- | --- |
| CT01 | JSON UTF-8 hợp lệ, `Content-Type: application/json`, `Accept: application/json` | 201, JSON đúng schema | Parser hoặc serializer sai |
| CT02 | JSON có tiếng Việt và emoji | 201, ký tự bảo toàn sau round trip | Mojibake, decode sai charset |
| CT03 | JSON đúng byte nhưng khai báo `text/plain` | 415 | Server sniff body, bỏ qua Content-Type |
| CT04 | JSON có nội dung nhưng thiếu Content-Type | Lỗi đã quy định (fixture: 415) | Server tự đoán định dạng |
| CT05 | `Content-Type: application/xml` gửi vào endpoint JSON | 415 | Trộn lỗi media type với lỗi cú pháp |
| CT06 | `Accept: application/xml`, API chỉ trả JSON | 406 theo fixture | Bỏ qua hợp đồng negotiation |
| CT07 | `Accept: application/json;q=0`, không cho kiểu khác | 406 theo fixture | Bỏ qua q=0 |
| CT08 | `Accept: */*` hoặc không gửi Accept | 201, representation JSON | Parser Accept áp điều kiện quá chặt |
| CT09 | JSON thiếu dấu đóng ngoặc | 400 | Parser lỗi làm server trả 500 |
| CT10 | JSON có byte UTF-8 hỏng | 400 | Tự thay byte hỏng bằng ký tự thay thế |
| CT11 | JSON có BOM UTF-8 | Theo chính sách parser đã công bố | Mặc định sai về BOM |
| CT12 | JSON đúng cú pháp nhưng `age: -1` | 422 theo fixture | Nhầm validation với parse |
| CT13 | JSON thiếu field bắt buộc `name` | 422 theo fixture | Bỏ qua validate |
| CT14 | JSON có sai kiểu `age: "24"` | 422 hoặc 400 theo hợp đồng | Coerce kiểu dữ liệu không mong muốn |
| CT15 | Body rỗng với Content-Type JSON | 400 theo fixture | Nhầm body rỗng với JSON hợp lệ |
| CT16 | Request JSON vượt giới hạn kích thước | 413 | OOM hoặc server trả 500 |
| CT17 | Gửi form/multipart vào endpoint chỉ nhận JSON | 415 | Chấp nhận nhầm media type |
| CT18 | Endpoint multipart: thiếu boundary hoặc body sai delimiter | Lỗi cú pháp (thường 400) | Parser bỏ qua ranh giới part |
| CT19 | `Content-Encoding: gzip` nhưng bytes không phải gzip | Lỗi được hợp đồng định nghĩa (thường 400) | Trộn lỗi nén với lỗi JSON |
| CT20 | Content coding không hỗ trợ | 415 | Cố parse byte nén như JSON |
| CT21 | Response JSON có `Content-Type` khác thực tế | Test thất bại dù JSON parser vẫn đọc được | Response metadata sai |
| CT22 | Response thành công dùng biến thể theo Accept | Đúng Content-Type, `Vary: Accept` khi áp dụng | Cache dùng sai representation |
| CT23 | Response lỗi có body Problem Details | Content-Type phù hợp, status/schema khớp | Client không hiểu lỗi |
| CT24 | Request HEAD hoặc response 204 không có content | Không parse JSON body; áp đúng semantics HTTP | Ép mọi response phải có Content-Type/body |

Ca âm tính nên thay đổi **một đặc điểm tại một thời điểm**. Ví dụ, muốn kiểm tra 415 thì body vẫn là JSON hợp lệ, chỉ đổi `Content-Type` sang `text/plain`; nếu vừa đổi media type vừa làm JSON sai, khó biết server từ chối ở bước nào.

Khi test header, nên kiểm tra media type sau khi parse các tham số, thay vì so khớp chuỗi nguyên vẹn. Kiểm tra JSON bằng cấu trúc dữ liệu và kiểu trường, không so sánh thứ tự key nếu API không bảo đảm thứ tự.

## 9. Thực hành với curl

Giả sử server fixture chạy tại `http://localhost:8080` và endpoint tuân theo hợp đồng phần 7. Các lệnh dùng cú pháp shell POSIX, với `printf` tạo byte chủ động.

~~~bash
BASE=http://localhost:8080

# 1. Request hợp lệ: UTF-8 JSON và response JSON.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Hà","age":24}'

# 2. Body vẫn là JSON nhưng media type được khai báo sai.
curl -i "$BASE/people" \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data-binary '{"name":"Hà","age":24}'

# 3. JSON cú pháp không hợp lệ.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"Hà","age":'

# 4. JSON hợp lệ nhưng age vi phạm rule của fixture.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"An","age":-1}'

# 5. Client loại trừ kiểu phản hồi JSON.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/xml' \
  --data-binary '{"name":"An","age":24}'

# 6. Gửi UTF-8 hỏng bên trong chuỗi JSON: byte C3 28.
printf '{"name":"\303\050","age":24}' | \
  curl -i "$BASE/people" \
    -H 'Content-Type: application/json' \
    --data-binary @-

# 7. Content coding được khai báo là gzip nhưng body không nén.
curl -i "$BASE/people" \
  -H 'Content-Type: application/json' \
  -H 'Content-Encoding: gzip' \
  --data-binary '{"name":"An","age":24}'
~~~

Điểm cần quan sát: status, `Content-Type` của **response**, body lỗi, header thay đổi theo `Accept` và thứ tự từ chối khi payload sai. `--data-binary` giữ byte request theo đúng đầu vào hơn các cách nhập dữ liệu có thể biến đổi newline; với byte không hợp lệ, nên xem cả trace/capture ở môi trường thử nghiệm.

**Không gửi payload tạo lỗi vào dữ liệu production.** Nếu dùng request thành công để thử response encoding, hãy tạo resource riêng hoặc dùng endpoint echo chuyên dụng. Body mẫu chỉ chứa dữ liệu giả.

Với response có nén gzip, `curl --compressed` thường giúp nhận representation sau giải nén. Nhưng nếu cần kiểm tra **byte nén gốc** và `Content-Encoding`, hãy dùng công cụ capture/fixture tầng giao thức; output đã giải nén của client không chứng minh byte trên wire đúng.

## 10. Integration test bằng Java HttpClient và JUnit 5

Đoạn mã minh họa JDK 17+ và JUnit Jupiter 5, giả định fixture `POST /people` trả đúng status của phần 7. Tất cả request dùng `BodyPublishers.ofByteArray` để kiểm soát byte gửi. Khi kiểm tra response JSON, parse cấu trúc bằng thư viện JSON của dự án nếu có; ví dụ dưới đây tập trung vào status, media type và encoding.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ContentTypeValidationTest {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI endpoint = URI.create("http://localhost:8080/people");

    private HttpResponse<byte[]> post(byte[] body, String contentType, String accept)
            throws Exception {
        var builder = HttpRequest.newBuilder(endpoint)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body));
        if (contentType != null) {
            builder.header("Content-Type", contentType);
        }
        if (accept != null) {
            builder.header("Accept", accept);
        }
        return client.send(builder.build(), HttpResponse.BodyHandlers.ofByteArray());
    }

    private static byte[] utf8(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    private static String mediaType(HttpResponse<?> response) {
        return response.headers().firstValue("Content-Type")
                .orElseThrow()
                .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
    }

    private static String strictUtf8(byte[] bytes) throws Exception {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    @Test
    void validVietnameseJsonHasCorrectResponseType() throws Exception {
        var response = post(utf8("{\"name\":\"Hà\",\"age\":24}"),
                "application/json", "application/json");
        assertEquals(201, response.statusCode());
        assertEquals("application/json", mediaType(response));
        assertTrue(strictUtf8(response.body()).contains("Hà"));
    }

    @Test
    void unsupportedRequestMediaTypeReturns415() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":24}"),
                "text/plain", "application/json");
        assertEquals(415, response.statusCode());
    }

    @Test
    void malformedJsonReturns400() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":"),
                "application/json", null);
        assertEquals(400, response.statusCode());
    }

    @Test
    void malformedUtf8Returns400() throws Exception {
        // 0xC3 phải có byte tiếp nối hợp lệ; dấu '(' (0x28) không hợp lệ.
        byte[] invalid = {
                '{', '"', 'n', 'a', 'm', 'e', '"', ':', '"',
                (byte) 0xC3, (byte) 0x28,
                '"', ',', '"', 'a', 'g', 'e', '"', ':', '2', '4', '}'
        };
        var response = post(invalid, "application/json", null);
        assertEquals(400, response.statusCode());
    }

    @Test
    void validJsonWithInvalidAgeReturns422() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":-1}"),
                "application/json", null);
        assertEquals(422, response.statusCode());
    }

    @Test
    void unacceptableResponseTypeReturns406() throws Exception {
        var response = post(utf8("{\"name\":\"An\",\"age\":24}"),
                "application/json", "application/xml");
        assertEquals(406, response.statusCode());
    }
}
~~~

Điểm cần điều chỉnh khi đưa vào dự án thực:

- Tránh phụ thuộc `id` tự tăng hoặc dữ liệu đang dùng chung; cấp test data riêng, cleanup sau test theo quy trình dự án.
- Nếu hệ thống trả 400 cho lỗi validation theo hợp đồng, đổi kỳ vọng 422 tương ứng và ghi nhận rõ ở ma trận, không tự coi implementation sai RFC.
- Nếu server được phép không thực thi strict `Accept`, không ép 406 nếu hợp đồng của API không yêu cầu.
- Nếu có client/proxy tự giải nén, `HttpResponse.body()` không nhất thiết phản ánh byte gốc trên wire. Cần bài test tầng HTTP nếu mục tiêu là kiểm tra content coding/framing.
- Không kiểm tra response JSON chỉ bằng `String.contains` trong hệ thống thật; ví dụ dùng cách này để minh họa kiểm tra Unicode, còn assert nghiệp vụ nên parse JSON và so trường cụ thể.

## 11. Các trường hợp biên dễ bị bỏ sót

### 11.1. JSON parser và dữ liệu khó xử lý

JSON hợp lệ không có nghĩa là dữ liệu hợp lệ với ứng dụng. Cần định nghĩa policy cho:

- Key trùng, ví dụ `{"role":"user","role":"admin"}`: RFC 8259 khuyến cáo tên member nên duy nhất; các parser có thể chọn giá trị đầu, cuối hoặc báo lỗi. Đừng để kết quả thay đổi tùy thư viện.
- Số rất lớn hoặc số dấu phẩy động vượt miền dữ liệu: parser có thể mất độ chính xác. Test với integer lớn hơn phạm vi backend hỗ trợ.
- Giá trị `null`, mảng ở root, chuỗi rỗng, field thiếu, field thừa, kiểu boolean thay cho số.
- Escape Unicode lạ, surrogate đơn lẻ, control character chưa escape; phân biệt lỗi ở byte decoder, JSON parser và lớp schema.
- JSON lồng quá sâu, chuỗi cực dài hoặc mảng khổng lồ: server phải áp giới hạn hợp lý; quá lớn có thể 413, giới hạn nesting có thể là lỗi parse/validation theo hợp đồng.

### 11.2. Response lỗi cũng có kiểu nội dung

Khi request thất bại, client cần biết body lỗi là JSON, Problem Details, HTML hay không có body. Không nên giả định mọi status 4xx/5xx đều là JSON; proxy, gateway hoặc authentication middleware có thể tạo response khác hợp đồng của ứng dụng.

Đối với response có JSON, kiểm thử:

1. `Content-Type` là media type JSON phù hợp, ví dụ `application/json` hoặc `application/problem+json` theo hợp đồng.
2. Byte body thực sự là UTF-8 hợp lệ và parse được bằng JSON parser.
3. Trường `status` bên trong Problem Details (nếu có) nhất quán với HTTP status.
4. Thông điệp lỗi không nhúng raw payload chứa bí mật, ký tự điều khiển hoặc dữ liệu nguy hiểm vào output mà thiếu escaping.
5. Response định dạng HTML hoặc text phải có media type tương ứng; với browser, `X-Content-Type-Options: nosniff` có thể được dùng để hạn chế tự suy đoán media type.

### 11.3. Kết nối, framing và dữ liệu đến không đầy đủ

Một body bị cắt giữa chừng do timeout hoặc ngắt kết nối không giống một body JSON hoàn chỉnh nhưng sai cú pháp. Nếu số byte nhận được không đủ theo framing HTTP/1.1, server/client có thể báo lỗi kết nối thay vì tạo một HTTP response đầy đủ. Test tầng transport phải ghi lại timeout, reset và hành vi tái sử dụng connection.

Khi truyền Unicode hay nén, đừng tự sửa `Content-Length` để tạo test trừ khi bạn đang chủ ý kiểm tra lỗi framing. Với HTTP/2/3, cách đóng gói dùng frame/stream nên không diễn giải như raw HTTP/1.1; ngữ nghĩa media type, charset và dữ liệu lỗi vẫn phải giữ nguyên.

## 12. Checklist triển khai kiểm thử

- [ ] Có hợp đồng về media type request được hỗ trợ và media type response có thể thương lượng.
- [ ] Ca test kiểm tra cả `Content-Type` gửi đi và `Content-Type` nhận về, kể cả response lỗi.
- [ ] Có ca JSON UTF-8 với tiếng Việt/ký tự ngoài ASCII và đối chiếu **byte thực** khi cần.
- [ ] Có ca byte UTF-8 hỏng, JSON sai cú pháp, JSON đúng cú pháp nhưng sai schema/nghiệp vụ.
- [ ] Có ca 415 cho media type hoặc content coding không hỗ trợ, và ca 406 khi hợp đồng yêu cầu strict negotiation.
- [ ] Có ca 413 cho content vượt giới hạn, không biến dữ liệu lỗi thông thường thành 500.
- [ ] Test form/multipart kiểm tra percent-encoding, boundary và content type của từng part nếu endpoint dùng.
- [ ] Header `Accept` được kiểm thử với wildcard, trọng số `q` và `q=0`; cache xét `Vary` khi có nhiều biến thể.
- [ ] Thư viện kiểm thử không âm thầm thay byte UTF-8 sai bằng ký tự thay thế khiến assertion giả thành công.
- [ ] Không parse body của HEAD/204/304 như JSON; kiểm tra body theo ngữ nghĩa method/status.
- [ ] Với lỗi đóng gói hoặc nén, có kiểm thử tầng giao thức ngoài assertion của client HTTP thông thường.
- [ ] Test data tách biệt, không rò thông tin nhạy cảm qua response hoặc log lỗi.

## 13. Câu hỏi tự kiểm tra

1. Client gửi `Content-Type: application/json` nhưng `Accept: application/xml`. Header nào nói về body request? **Content-Type**. Header nào nói về body response mong muốn? **Accept**.
2. Vì sao `String.length()` không nên dùng để tự điền `Content-Length`? **Vì HTTP đếm byte**, và UTF-8 dùng số byte khác nhau cho các ký tự; content coding còn có thể thay đổi số byte.
3. JSON đúng cú pháp có `age: -1` phải trả 415 không? **Không** nếu media type đã được hỗ trợ; đây là vấn đề validation, có thể dùng 422 hoặc 400 theo hợp đồng.
4. Nếu server chỉ có JSON nhưng client `Accept: application/xml`, 406 có phải bắt buộc với mọi server không? **Không**; HTTP cho phép một số trường hợp bỏ qua Accept, còn strict negotiation là lựa chọn của hợp đồng API.
5. Gửi JSON với `Content-Encoding: gzip` có đồng nghĩa JSON dùng charset gzip không? **Không**. Gzip là content coding (nén), không phải bộ mã ký tự.
6. `application/json; charset=ISO-8859-1` có làm JSON Latin-1 thành chuẩn trao đổi Internet không? **Không**. Media type JSON không định nghĩa tham số charset đó; JSON trao đổi ngoài hệ sinh thái khép kín phải dùng UTF-8.
7. Tại sao cần test byte UTF-8 không hợp lệ thay vì chỉ dùng chuỗi Java? **Vì String được Java mã hóa hợp lệ khi gửi**, trong khi lỗi cần tái hiện là một dãy byte sai cấu trúc.

**Tài liệu chuẩn tham khảo:** [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (Content-Type, Accept, status code và content coding); [RFC 8259 – The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html) (JSON và Unicode); [RFC 9457 – Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html); [RFC 7578 – multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html); [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html).
