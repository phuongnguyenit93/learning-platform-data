# Giới hạn thương lượng nội dung và quy ước trong hợp đồng ứng dụng

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Phân biệt **ngữ nghĩa do HTTP quy định** với **quy ước mà một API hoặc ứng dụng phải tự công bố** khi thương lượng nội dung (*content negotiation*).
2. Giải thích các giới hạn của `Accept`, `Accept-Language` và `Accept-Encoding`: chúng nêu sở thích hoặc khả năng nhận, **không tự tạo** định dạng, bản dịch, bộ nén hoặc phiên bản API mới.
3. Thiết kế chính sách chọn biểu diễn, fallback, lỗi `406 Not Acceptable`, `415 Unsupported Media Type` và response lỗi mà client có thể xử lý.
4. Xác định đúng quan hệ giữa **media type**, **schema/version**, **ngôn ngữ**, **content coding**, URI, method và body.
5. Viết **hợp đồng endpoint** nêu rõ đầu vào, đầu ra, biến thể hỗ trợ, ưu tiên, fallback, cache, bảo mật và kiểm thử tương thích.
6. Đọc request–response thực tế để chẩn đoán trường hợp server và client **hiểu khác nhau về cùng một hợp đồng**.

Bài thuộc chương **Thương lượng nội dung** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, nơi chúng ta học toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối, redirect, cache và lỗi truyền tải. Trọng tâm ở đây là **ranh giới trách nhiệm**: HTTP cung cấp công cụ diễn đạt sở thích và mô tả biểu diễn; ứng dụng quyết định những biểu diễn nào tồn tại và lời hứa tương thích cụ thể giữa client với server.

> **Nguyên tắc xuyên suốt:** Thương lượng HTTP là cơ chế lựa chọn **trong số những khả năng thật sự được hỗ trợ**. Một request chứa `Accept: application/xml` không khiến server tự sinh XML; `Accept-Language: ja` không tự dịch sang tiếng Nhật; `Accept-Encoding: br` không bắt server cài bộ nén Brotli.

---

## 1. Đặt đúng câu hỏi: HTTP giải quyết phần nào?

Giả sử một nền tảng học tập có tài nguyên:

```text
https://learn.example.test/lessons/42
```

Server có thể trả cùng tài nguyên dưới các biểu diễn:

| Biểu diễn | Media type | Ngôn ngữ | Content coding có sẵn |
| --- | --- | --- | --- |
| Bản A | `application/json` | `vi` | Không nén, `gzip` |
| Bản B | `application/json` | `en` | Không nén, `gzip` |
| Bản C | `text/html` | `vi` | Không nén, `gzip` |
| Bản D | `text/html` | `en` | Không nén, `gzip` |

Client có thể gửi:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Language: vi, en;q=0.5
Accept-Encoding: gzip, identity;q=0.8
```

Nhìn vào request, server biết client thích JSON, tiếng Việt và có thể nhận gzip. Nhưng chỉ riêng request **chưa đủ** để biết chính xác response:

- Server có thật sự cung cấp JSON tiếng Việt không?
- Nội dung có đủ lớn để việc nén hữu ích không?
- Server ưu tiên ngôn ngữ hay định dạng nếu không có tổ hợp mong muốn?
- Endpoint có chính sách trả fallback hay `406`?
- Client có đang gọi phiên bản API/schema phù hợp?
- Response này có thể được chia sẻ qua CDN/cache không?

**HTTP không tự trả lời tất cả câu hỏi đó.** Những quyết định còn lại phải nằm trong hợp đồng và cách triển khai ứng dụng.

### Tài nguyên và biểu diễn không phải một

- **Resource** là thực thể được nhận diện bởi URI, chẳng hạn bài học số 42.
- **Representation** là dữ liệu và metadata thể hiện trạng thái tài nguyên, chẳng hạn JSON tiếng Việt.
- **Variant** là một lựa chọn biểu diễn cụ thể trong tập server cung cấp, chẳng hạn HTML tiếng Anh nén gzip.

Một URI có thể dẫn tới nhiều biểu diễn; ngược lại, ứng dụng hoàn toàn có thể có một URI chỉ trả JSON. Content negotiation không bắt buộc một tài nguyên phải có nhiều biến thể.

## 2. Những gì HTTP quy định và những gì ứng dụng phải tự thỏa thuận

Phân chia trách nhiệm là nền tảng để tránh hiểu lầm về “HTTP hỗ trợ” và “API hỗ trợ”.

| Vấn đề | Ngữ nghĩa HTTP cung cấp | Hợp đồng ứng dụng cần xác định |
| --- | --- | --- |
| `Accept` | Cách client khai báo media range và trọng số ưu tiên | Endpoint có JSON, HTML, XML hay media type riêng nào; có fallback không |
| `Accept-Language` | Cách client nêu language range và `q` | Bản dịch có sẵn, cách đối sánh vùng, fallback, ngôn ngữ mặc định |
| `Accept-Encoding` | Cách bên nhận nêu content coding và `identity` | Server thực hiện coding nào, ngưỡng nén, nơi nén, kiểm thử client |
| `Content-Type` | Mô tả media type của biểu diễn đang gửi | Schema, các trường bắt buộc, cách diễn giải dữ liệu ở media type đó |
| `Content-Language` | Mô tả ngôn ngữ hướng tới người đọc của biểu diễn | Nội dung được dịch và duy trì thế nào |
| `Content-Encoding` | Mô tả các lớp content coding đã áp dụng | Bộ nén/giải nén được hỗ trợ và cách xử lý khi lỗi |
| `406` | Không có biểu diễn chấp nhận được và server không cấp mặc định | Khi nào dùng strict negotiation; hình dạng response lỗi |
| `415` | Từ chối request content vì định dạng không được hỗ trợ | Các input media type/coding được chấp nhận cho từng method/URI |
| `Vary` | Điều kiện so khớp các request header trước khi dùng lại response đã lưu | Những request header thực sự quyết định biến thể; chính sách cache ở CDN |
| `ETag`, `Cache-Control` | Cơ chế validator và cache | TTL, dữ liệu nào được cache chung, validator cho từng biến thể |
| API version | Không có một cơ chế thương lượng phiên bản ứng dụng duy nhất bắt buộc | Quy tắc chọn version qua URI, media type hoặc cơ chế riêng |

**Thông điệp kỹ thuật:** RFC xác định cách hiểu một trường và một status; tài liệu API xác định **hợp đồng khả dụng**. Không được dùng các ví dụ trong RFC để khẳng định một endpoint thực tế có tính năng chưa được triển khai.

## 3. Giới hạn của `Accept`: chấp nhận không đồng nghĩa được cung cấp

`Accept` cho server biết media type client có thể nhận và mức độ ưu tiên:

```http
Accept: application/json;q=1, text/html;q=0.6, */*;q=0.1
```

Ở đây:

- `application/json` được ưu tiên nhất.
- `text/html` vẫn được chấp nhận.
- `*/*` cho phép các media type khác với ưu tiên thấp.

Trọng số `q` từ `0` đến `1`; nếu bỏ qua `q` cho một mục thì mặc định là `1`. `q=0` có nghĩa media range khớp **không được chấp nhận** theo quy tắc thương lượng. Trọng số không phải xác suất một kiểu dữ liệu sẽ xuất hiện trong response.

### Giới hạn 1: server chỉ chọn từ khả năng có thật

Giả sử endpoint chỉ trả `application/json`, client gửi:

```http
Accept: application/xml
```

Server **không tự có XML** vì client yêu cầu. Nó có thể:

1. Trả `406 Not Acceptable` nếu không có biểu diễn phù hợp và không muốn cấp biểu diễn mặc định.
2. Trả JSON mặc định nếu chính sách ứng dụng cho phép bỏ qua sở thích này.

Một API chuyên phục vụ chương trình thường cần chính sách rõ ràng để client không thử parse nhầm định dạng. Một trang web có thể ưu tiên hiển thị được nội dung khi không khớp sở thích, nhưng cả hai hướng xử lý đều cần được công bố và kiểm thử.

### Giới hạn 2: wildcard và độ cụ thể phải được xử lý đúng

```http
Accept: application/json;q=0, application/*;q=0.9, */*;q=0.3
```

Nếu server có JSON, XML và HTML:

| Biểu diễn | Media range cụ thể nhất khớp | `q` hiệu lực |
| --- | --- | --- |
| `application/json` | `application/json;q=0` | `0`: bị loại |
| `application/xml` | `application/*;q=0.9` | `0.9` |
| `text/html` | `*/*;q=0.3` | `0.3` |

Không được chọn JSON chỉ vì nó cũng khớp `application/*;q=0.9`. Với `Accept`, độ cụ thể của media range (kể cả media parameter thích hợp) ảnh hưởng đến trọng số áp dụng cho biểu diễn.

Đặc biệt, **không mặc định** `Accept: application/json` chấp nhận mọi media type có hậu tố `+json`. Ví dụ `application/problem+json` và `application/vnd.acme.lesson+json` là media type riêng. Chúng có thể dùng parser JSON chung ở cấp cú pháp, nhưng **việc chấp nhận và cách xử lý schema là chuyện khác**.

### Giới hạn 3: thiếu `Accept` không phải lời hứa về một định dạng

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
```

Không có `Accept` nghĩa là request **không đặt giới hạn media type qua trường đó**. Trong hệ thống thực tế, client vẫn nên biết định dạng mặc định mà hợp đồng endpoint công bố. Server có thể chọn JSON hoặc HTML mặc định; HTTP không bắt tất cả API chọn JSON.

**Đề xuất cho hợp đồng:** Với endpoint có người dùng lập trình, hãy ghi rõ `Accept` nào được hỗ trợ, response thành công dùng media type nào, và hành vi khi client không gửi `Accept` hoặc yêu cầu media type không hỗ trợ.

## 4. Giới hạn của `Accept-Language`: sở thích không phải chức năng dịch

Một request có thể chứa:

```http
Accept-Language: vi-VN, vi;q=0.9, en;q=0.5
```

Client ưu tiên tiếng Việt cho Việt Nam, sau đó tiếng Việt nói chung, rồi tiếng Anh. Nhưng server có thể chỉ lưu bản `vi` và `en`; nó không tự sinh bản `vi-VN` riêng.

### Language range không phải bản dịch có sẵn

- `vi-VN` và `vi` là các thẻ có mức cụ thể khác nhau.
- Cách *matching* và *fallback* phụ thuộc thuật toán lựa chọn và chính sách triển khai; không tự suy rằng mọi server đều xử lý giống nhau.
- Một bản `vi` có thể đáp ứng người dùng `vi-VN` theo chính sách fallback, dù không phải tag khớp chính xác.
- `Content-Language` trong response mô tả ngôn ngữ của **biểu diễn đã chọn**, không mô tả ngôn ngữ người dùng lẽ ra muốn có.

Ví dụ nếu server chỉ có tiếng Anh:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept-Language: ja, vi;q=0.8
```

Có thể trả bản tiếng Anh mặc định:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: en
Vary: Accept-Language

<html lang="en"><body><h1>HTTP basics</h1></body></html>
```

Hoặc một API với chính sách ngôn ngữ nghiêm ngặt có thể chọn `406`. Với nội dung người dùng đọc, HTTP khuyến khích không từ chối chỉ vì sở thích ngôn ngữ không khớp: người đọc có thể hiểu những ngôn ngữ khác chưa được cấu hình trên client.

### Sở thích đến từ nhiều nơi, HTTP không định nghĩa ưu tiên sản phẩm

Ứng dụng có thể lấy ngôn ngữ từ:

| Nguồn lựa chọn | Ví dụ | Quy ước cần công bố |
| --- | --- | --- |
| `Accept-Language` | `vi, en;q=0.6` | Cách ghép range với bản dịch |
| URI | `/vi/lessons/42` | Ngôn ngữ trong URI có ưu tiên hơn header không |
| Cấu hình tài khoản | `preferredLanguage=vi` | Có ghi đè header browser không |
| Cookie/session | `locale=en` | Cache chung có được phục vụ response cá nhân hóa không |
| Mặc định của sản phẩm | `en` | Dùng khi thiếu ngôn ngữ phù hợp nào |

Một chính sách **ví dụ**: “Lựa chọn tường minh trên URL thắng; nếu không có thì dùng cài đặt người dùng; tiếp đến dùng `Accept-Language`; cuối cùng fallback tiếng Việt.” HTTP không bắt buộc đúng thứ tự này. Việc dùng URI tường minh có thể giúp link ổn định, bookmark và cache dễ dự đoán hơn.

## 5. Giới hạn của `Accept-Encoding`: nén phụ thuộc khả năng giải mã thực tế

`Accept-Encoding` cho biết content coding bên nhận chấp nhận:

```http
Accept-Encoding: br;q=1, gzip;q=0.8, identity;q=0.5
```

Server có thể chọn Brotli, gzip hoặc không nén (`identity`), nếu các lựa chọn đó phù hợp với khả năng server và chính sách nén. Nó không được chọn coding client đã loại trừ theo quy tắc thương lượng.

### Ba trường hợp cần tách biệt

| Request | Ý nghĩa HTTP chính |
| --- | --- |
| Không gửi `Accept-Encoding` | Không nêu giới hạn content coding qua trường này |
| Gửi `Accept-Encoding:` với giá trị rỗng | Client không muốn nhận content coding |
| Gửi `Accept-Encoding: gzip` | Gzip được chấp nhận; `identity` thông thường vẫn chấp nhận nếu không bị loại |

Với `identity`, dạng không nén mặc định được chấp nhận **trừ khi** bị loại rõ bằng `identity;q=0`, hoặc `*;q=0` mà không có mục `identity` riêng ghi giá trị cho phép.

Nếu client gửi:

```http
Accept-Encoding: br;q=1, identity;q=0, *;q=0
```

mà server không hỗ trợ Brotli, thì không có coding phản hồi nào phù hợp với các giới hạn này. `406` có thể là một hướng xử lý. Ngược lại, nếu `identity` được chấp nhận, server **không được dùng `406` chỉ vì không tạo được coding nén phù hợp**: có thể gửi không nén.

### `Content-Encoding` và `Content-Type` không thay thế nhau

Ví dụ response JSON đã nén:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[byte JSON đã được nén gzip]
```

Client giải gzip **trước** khi parse JSON. `Content-Type` vẫn là media type của dữ liệu sau khi giải content coding. Một số HTTP client tự giải nén; không giải nén lần hai khi thư viện đã xử lý.

**Giới hạn thực tế:** Một proxy/CDN có thể tự nén hoặc bỏ nén. Hợp đồng vận hành cần quy định tầng nào nén, thuật toán nào được hỗ trợ, và metadata `Content-Encoding`, `Content-Length`, `ETag`, `Vary` có được cập nhật nhất quán sau biến đổi hay không.

## 6. Giới hạn quan trọng nhất của API: đầu vào và đầu ra độc lập

Khi client gửi request có body:

- **`Content-Type` của request** mô tả **dữ liệu đã gửi lên**.
- **`Content-Encoding` của request** mô tả cách request body đã được mã hóa/nén (nếu có).
- **`Accept` của request** nêu **media type muốn nhận trong response**.

Giả sử endpoint tạo báo cáo nhận JSON, có thể trả HTML xem trước:

```http
POST /reports/preview HTTP/1.1
Host: learn.example.test
Content-Type: application/json
Accept: text/html

{"title":"Báo cáo tuần","includeCharts":true}
```

Một response hợp lý:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html lang="vi">
  <body><h1>Báo cáo tuần</h1></body>
</html>
```

**JSON đầu vào và HTML đầu ra không mâu thuẫn.** Định dạng response không nhất thiết trùng với định dạng request.

Ngược lại, nếu client gửi XML tới endpoint chỉ chấp nhận JSON:

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

server có thể trả `415 Unsupported Media Type`. `Accept: application/json` không làm XML trở thành JSON. Muốn sửa đúng, client phải tạo **body JSON thực** và khai báo `Content-Type: application/json`.

### Khi nào báo `415`, khi nào báo `400` hoặc `422`?

| Tình huống | Status thường phù hợp | Lý do |
| --- | --- | --- |
| Endpoint chỉ nhận JSON nhưng request công bố XML | `415 Unsupported Media Type` | Media type của request content không được hỗ trợ |
| Endpoint nhận JSON nhưng client gửi `Content-Encoding: br` không được hỗ trợ | `415 Unsupported Media Type` | Content coding của request content không được hỗ trợ |
| Endpoint nhận JSON nhưng body `{"title":` sai cú pháp | `400 Bad Request` | Media type được hỗ trợ, cú pháp payload lỗi |
| JSON đúng cú pháp nhưng nội dung không thể xử lý theo ràng buộc ứng dụng | Có thể `422 Unprocessable Content` hoặc `400` | Hợp đồng quyết định cách phân loại validation |
| Client muốn XML response nhưng server chỉ có JSON và không cấp mặc định | `406 Not Acceptable` | Vấn đề **biểu diễn response** |
| Request content quá lớn so với giới hạn server | `413 Content Too Large` | Vấn đề kích thước, không phải thương lượng định dạng |

Không có một thứ tự kiểm tra lỗi bắt buộc ở tất cả framework: xác thực, phân quyền, kích thước, parsing và media type có thể được kiểm tra theo pipeline khác nhau. **Client cần dựa trên status và body lỗi thực tế**, thay vì đoán status từ một header đơn lẻ.

## 7. Không có thuật toán kết hợp sở thích duy nhất cho mọi server

HTTP định nghĩa ngữ nghĩa từng header, `q` và các quy tắc khớp cần thiết, nhưng không bắt origin server dùng cùng thuật toán **kết hợp sở thích từ các chiều khác nhau**.

Giả sử server có đúng hai biểu diễn:

| Biến thể | Media type | Ngôn ngữ |
| --- | --- | --- |
| A | `application/json` | `en` |
| B | `text/html` | `vi` |

Client gửi:

```http
Accept: application/json;q=1, text/html;q=0.7
Accept-Language: vi;q=1, en;q=0.6
```

Xét độc lập:

- Theo **media type**, A được ưu tiên.
- Theo **ngôn ngữ**, B được ưu tiên.

**Không có một công thức chuẩn HTTP bắt buộc chọn A hoặc B** trong mọi ứng dụng. Phép nhân các trọng số `q` thành một “điểm tổng” có thể là quyết định của server, nhưng không phải thuật toán bắt buộc của giao thức.

### Ví dụ ba chính sách hợp lệ về mặt thiết kế

| Chính sách ứng dụng | Quyết định cho ví dụ | Đổi lại |
| --- | --- | --- |
| Ưu tiên media type trước | A: JSON tiếng Anh | Dễ phục vụ SDK cần JSON |
| Ưu tiên ngôn ngữ trước | B: HTML tiếng Việt | Dễ phục vụ nội dung hướng người đọc |
| Chỉ nhận khi khớp cả định dạng và ngôn ngữ mong muốn cao nhất | Có thể từ chối/fallback theo quy tắc riêng | Chặt chẽ nhưng có thể từ chối nhiều request |

Trong hợp đồng, cần nêu rõ **chiều nào là ràng buộc cứng**, **chiều nào chỉ là ưu tiên**, cách xử lý đồng hạng, khi thiếu biến thể và danh sách fallback.

Đừng tự nhận rằng `q=0.9` trong `Accept` có thể so trực tiếp với `q=0.9` trong `Accept-Language` theo cùng một thước đo hiệu năng hoặc xác suất. `q` là trọng số sở thích **trong phạm vi trường thương lượng tương ứng**.

## 8. Phiên bản API, schema và profile là quy ước ứng dụng

Đây là giới hạn quan trọng khi xây hệ thống tích hợp: **HTTP content negotiation không tự định nghĩa API versioning hoặc tương thích schema**.

Hai response đều là `application/json` nhưng có thể không tương thích:

**Response dạng v1:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"title":"HTTP"}
```

**Response dạng v2:**

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"lessonId":42,"localizedTitle":{"vi":"HTTP"}}
```

Cùng media type JSON **không bảo đảm cùng cấu trúc trường**, kiểu dữ liệu, enum, cách phân trang hay hành vi nghiệp vụ.

### Các cách chọn version thường dùng

| Chiến lược | Ví dụ | Điều cần thỏa thuận |
| --- | --- | --- |
| Version trong URI | `/api/v2/lessons/42` | Đường dẫn, vòng đời hỗ trợ, khác biệt schema |
| Version trong media type | `Accept: application/vnd.learn.lesson.v2+json` | Server hỗ trợ đúng media type; `Content-Type` của response phản ánh version |
| Profile/parameter theo quy ước | Một media type có profile đã định nghĩa | Giá trị profile, quy tắc khớp, schema tương ứng |
| Header ứng dụng riêng | `API-Version: 2` | Cách server hiểu, đặt default, khai báo `Vary` nếu response cache theo header |
| Query parameter | `/lessons/42?version=2` | Tương thích cache, lựa chọn và ghi nhớ phiên bản |

Những cách trên là **quy ước thiết kế API**, không phải trường `Accept-Version` hay `API-Version` được HTTP chuẩn hóa dùng chung cho mọi server.

Ví dụ một API cố định version bằng media type:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/vnd.learn.lesson.v2+json
```

Nếu hỗ trợ, server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.learn.lesson.v2+json
Vary: Accept

{"lessonId":42,"localizedTitle":{"vi":"HTTP"}}
```

Client phải hiểu **cả media type và schema v2**. Bộ parser JSON chỉ biến byte thành cấu trúc dữ liệu; nó không tự bảo đảm client hiểu tên trường hoặc quy tắc nghiệp vụ mới.

**Lưu ý:** Version `v2` trong media type hoặc URL **không phải HTTP/2**. HTTP/2 và HTTP/3 quy định cách truyền/framing thông điệp; version API quy định dữ liệu và hành vi ứng dụng.

### Thay đổi schema cần chính sách riêng

Hợp đồng nên quy định:

- Trường mới có thể được thêm theo cách tương thích ngược không?
- Trường cũ có thể đổi tên hoặc mất đi khi nào?
- Giá trị enum không biết trước phải xử lý thế nào?
- Số, thời gian, timezone, null và trường không có được diễn giải ra sao?
- Client có phải bỏ qua trường không biết, hay phải từ chối schema không tương thích?
- Version cũ được hỗ trợ bao lâu; có cơ chế thông báo ngừng hỗ trợ không?

`Accept` giúp chọn **biểu diễn có kiểu mong muốn**, nhưng không thay thế thiết kế phiên bản hoặc tài liệu schema.

## 9. Hợp đồng ứng dụng cần ghi những gì?

Hãy thiết kế một endpoint cụ thể, có thể kiểm chứng. Ví dụ giả định sau cho hệ thống bài học; **mọi giá trị là quy ước của API minh họa**, không phải quy tắc áp dụng cho mọi HTTP server.

### Hợp đồng ví dụ: `GET /lessons/{id}`

| Hạng mục | Quy ước công bố |
| --- | --- |
| Method và URI | `GET /lessons/{id}` |
| Resource | Một bài học được nhận diện bằng `id` |
| Media type phản hồi | `application/json` và `text/html` |
| Ngôn ngữ có sẵn | `vi` và `en` |
| Content coding phục vụ | `gzip` và không nén; nén có thể phụ thuộc kích thước |
| Mặc định khi không gửi `Accept` | `application/json` |
| Mặc định khi không gửi `Accept-Language` | `vi` |
| Ưu tiên biến thể | Lọc media type được chấp nhận; sau đó chọn ngôn ngữ trong tập còn lại |
| Khi thiếu media type phù hợp | `406 Not Acceptable`, không fallback media type |
| Khi thiếu ngôn ngữ phù hợp | Fallback `vi`; response ghi `Content-Language: vi` |
| Nếu không chấp nhận content coding nén | Dùng `identity` nếu còn chấp nhận |
| Response thành công | `200 OK`, `Content-Type` tương ứng; `Content-Language` chính xác |
| Cache | Cho phép public cache các bài học công khai theo `Cache-Control` |
| `Vary` | Khi thực tế chọn theo cả ba chiều: `Accept, Accept-Language, Accept-Encoding` |
| Response lỗi `406` | `application/problem+json`, cấu trúc lỗi và tập media type hỗ trợ được công bố |
| Resource không tồn tại | `404 Not Found` |
| Schema JSON | Có tài liệu tên/kiểu trường và cách xử lý tương thích |

Bảng này là hợp đồng có thể đưa cho client SDK, người kiểm thử và đội vận hành. Việc ghi rõ fallback ngôn ngữ và chính sách strict media type giúp tránh một phía nghĩ “server luôn trả JSON” còn phía kia nghĩ “server luôn theo ngôn ngữ browser”.

### Hợp đồng ví dụ: `POST /lessons`

| Hạng mục | Quy ước công bố |
| --- | --- |
| Request body media type | Chỉ `application/json` |
| Request body content coding | Chấp nhận không nén; `gzip` nếu endpoint đã triển khai giải nén |
| Schema input | `title` là chuỗi không rỗng, `language` là tag hợp lệ |
| `Accept` response | Chỉ `application/json` cho response thành công |
| Thành công | `201 Created` và `Location` tới bài học được tạo |
| Input media type/coding không hỗ trợ | `415 Unsupported Media Type` |
| Body JSON sai cú pháp | `400 Bad Request` |
| Body đúng cú pháp nhưng vi phạm ràng buộc nghiệp vụ | `422` hoặc `400`, chọn một quy ước thống nhất |
| Response lỗi | Mã lỗi, `Content-Type` và schema lỗi rõ ràng |
| Retry | Client không tự động gửi lại `POST` sau lỗi không rõ trạng thái nếu chưa có cơ chế idempotency thích hợp |

**Hai hợp đồng khác nhau dù cùng tài nguyên `/lessons`:** `GET` nói về các biểu diễn đầu ra; `POST` còn có vấn đề media type và schema **đầu vào**. HTTP không suy được các điều kiện input từ `Accept`.

## 10. Viết chính sách chọn biểu diễn thành quy trình rõ ràng

Từ hợp đồng `GET` ở trên, có thể mô hình hóa quyết định server:

```mermaid
flowchart TD
    A[Nhận GET và các header thương lượng] --> B[Định danh tài nguyên bằng URI]
    B --> C{Tài nguyên tồn tại?}
    C -- Không --> D[404 Not Found]
    C -- Có --> E[Xác định các biểu diễn có sẵn]
    E --> F[Lọc media type theo Accept]
    F --> G{Còn biểu diễn phù hợp?}
    G -- Không --> H[406 theo hợp đồng strict]
    G -- Có --> I[Chọn ngôn ngữ theo chính sách fallback]
    I --> J[Chọn coding chấp nhận được]
    J --> K{Có coding hợp lệ?}
    K -- Không --> L[Xử lý lỗi thương lượng thích hợp]
    K -- Có --> M[Trả status, Content-*, Vary và body nhất quán]
```

Đây là mô hình học thuật, **không phải pipeline HTTP bắt buộc**; xác thực, phân quyền, conditional request, cache, các lỗi truyền tải và chính sách bảo mật có thể tham gia theo thứ tự khác.

### Giả mã minh họa

```text
resource = findLesson(request.uri)
if resource does not exist:
    return 404

variants = listAvailableRepresentations(resource)

mediaCandidates = filterByAccept(
    variants,
    request.Accept,
    policy.mediaTypeDefaults
)

if mediaCandidates is empty:
    return problem(406, supportedMediaTypes=...)

chosenLanguage = selectLanguage(
    mediaCandidates,
    request.Accept-Language,
    fallback="vi"
)

chosenCoding = selectContentCoding(
    chosenLanguage,
    request.Accept-Encoding,
    serverSupportedCodings
)

if chosenCoding is absent:
    return negotiationFailureAccordingToPolicy()

response = serializeAndMaybeCompress(chosenLanguage, chosenCoding)
response.Content-Type = response.actualMediaType
response.Content-Language = response.actualLanguage
response.Content-Encoding = response.codingIfAny
response.Vary = fieldsActuallyUsedForSelection
return response
```

Các hàm trong giả mã chỉ là **khái niệm**, không thuộc một thư viện HTTP chuẩn nào. Trong code thật, phải áp dụng quy tắc `q`/wildcard đúng cho từng header và bảo đảm `Content-*` khớp byte thực sự gửi đi.

### Chính sách khi không có lựa chọn phù hợp cần tường minh

| Trường hợp | Khả năng HTTP cho phép | Quyết định API cần công bố |
| --- | --- | --- |
| Không có media type phù hợp theo `Accept` | Có thể `406` hoặc cấp biểu diễn mặc định tùy server | Strict → `406` |
| Không có bản dịch phù hợp theo `Accept-Language` | Thường nên fallback hơn là từ chối | Fallback `vi` |
| Không có content coding nén phù hợp nhưng `identity` được chấp nhận | Có thể và nên phục vụ không nén; không `406` chỉ vì coding | Dùng `identity` |
| Client loại `identity` và mọi coding server có | Không có coding đáp ứng thông tin nhận | Xử lý thất bại thương lượng, có thể `406` |
| `Content-Type` của request không được hỗ trợ | `415` | `415`, nêu media type input hỗ trợ |
| Response lỗi xảy ra khi `Accept` rất hẹp | Body lỗi có thể không đúng media type mong muốn | Công bố error media type, client đọc status trước |

## 11. Ranh giới của `Vary` và cache: hợp đồng phải bao gồm hạ tầng

Server có thể trả JSON/HTML/tiếng Việt/tiếng Anh/gzip tại **cùng URI**. Cache không được tái sử dụng biến thể cho request không phù hợp chỉ vì URI giống nhau.

Ví dụ:

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Content-Encoding: gzip
Cache-Control: public, max-age=300
Vary: Accept, Accept-Language, Accept-Encoding

[body JSON tiếng Việt đã được nén gzip]
```

`Vary` mô tả **các tên request header ảnh hưởng đến lựa chọn response**; cache so khớp thông tin này khi dùng lại response đã lưu. Nó không liệt kê giá trị cụ thể như `vi`, `gzip` hoặc `application/json`, và không thay thế `Cache-Control`.

### Ba giới hạn quan trọng

1. **`Vary` không khiến response tự động cacheable.** `Cache-Control: no-store` vẫn không cho cache lưu; `no-cache` cho phép lưu nhưng đòi revalidate trước khi dùng lại.
2. **`Vary` không đủ để bảo vệ dữ liệu cá nhân.** Response theo tài khoản, cookie hoặc authorization cần chính sách như `private` hoặc `no-store` khi phù hợp; không xem `Vary: Cookie` là biện pháp phân quyền.
3. **`Vary` phải phản ánh input thực tế.** Nếu ứng dụng chọn ngôn ngữ theo cookie mà chỉ ghi `Vary: Accept-Language`, cache có thể chọn nhầm biến thể.

Với response nén, dữ liệu gzip và identity có **byte biểu diễn khác nhau**. Strong `ETag` cần phản ánh đúng biến thể; cache có thể dùng `If-None-Match` và `304 Not Modified` để revalidate nhưng vẫn phải tuân `Vary`. `ETag` giúp xác thực biểu diễn; `Vary` quyết định request nào có thể dùng lại biểu diễn đó.

Khi CDN hoặc reverse proxy nén/chuyển đổi body, cần kiểm tra metadata cuối cùng như `Content-Encoding`, `Content-Length`, `ETag` và `Vary`. Một cấu hình cache key riêng của CDN có thể làm khác hành vi kỳ vọng từ origin, nên kiểm thử qua **đường đi thực tế**.

### Khi nào URI tường minh dễ hơn header thương lượng?

Nếu muốn đường dẫn có ngôn ngữ cố định:

```text
/vi/lessons/42
/en/lessons/42
```

hoặc schema version rõ ràng:

```text
/api/v1/lessons/42
/api/v2/lessons/42
```

thì mỗi URI có thể có ý nghĩa rõ ràng khi bookmark, định tuyến và cache. Tuy nhiên, việc có URI riêng không tự cấm server dùng `Accept-Encoding` để chọn gzip/identity. Các chiều vẫn có thể tồn tại song song; thiết kế hợp đồng quyết định mức độ kết hợp.

## 12. Response lỗi cũng là một phần của hợp đồng

Một API “hỗ trợ JSON” cần trả lời: **JSON chỉ cho response thành công, hay cả response lỗi?** Nếu client gửi `Accept: application/json` nhưng server trả lỗi HTML, client có thể parse thất bại dù status đã được trả đúng.

### `406`: lỗi lựa chọn biểu diễn response

```http
GET /lessons/42 HTTP/1.1
Host: learn.example.test
Accept: application/xml
```

Nếu API chỉ có JSON/HTML và strict policy:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "Không có biểu diễn XML cho tài nguyên này.",
  "supportedMediaTypes": ["application/json", "text/html"]
}
```

Trường `supportedMediaTypes` do API minh họa tự bổ sung; không phải trường chuẩn bắt buộc. `application/problem+json` là **media type riêng**, không được coi là `application/json` chỉ vì có hậu tố `+json`. Client cần đọc **status và `Content-Type` thực tế**, có xử lý response lỗi ngay cả khi nó khác media type mong muốn.

### `415`: lỗi định dạng request content

```http
POST /lessons HTTP/1.1
Host: learn.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

Nếu endpoint chỉ nhận JSON:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "POST /lessons chỉ nhận application/json."
}
```

Với `415` do **request content coding** không được hỗ trợ, server **nên** gửi `Accept-Encoding` trong response để thông báo những coding nó chấp nhận cho request content. Không nhầm header này trong response `415` với `Content-Encoding` mô tả body lỗi đã nén.

### Hợp đồng lỗi cần quy định ít nhất

- Danh sách status có thể trả theo **hướng lỗi**: đầu vào, thương lượng đầu ra, xác thực, quyền, thiếu tài nguyên, validation.
- Media type, charset và schema **body lỗi** (nếu có).
- Mã lỗi ứng dụng ổn định, thông báo cho người dùng, trường chẩn đoán hữu ích.
- Các lựa chọn media type/ngôn ngữ/coding có sẵn được thông báo thế nào.
- Khi nào client có thể thử lại, sửa `Accept`, sửa serializer hoặc cần đổi phiên bản API.
- Chính sách lưu cache và không rò rỉ thông tin nhạy cảm trong body/log lỗi.

Một HTTP status **không thay thế** tài liệu về hình dạng payload và hành vi phía client.

## 13. Hạn chế vận hành, bảo mật và hiệu năng

Thương lượng chỉ hữu ích khi hợp đồng có thể thực hiện nhất quán từ client qua CDN/proxy đến server. Một số ranh giới thường bị bỏ quên:

### 13.1. Content sniffing không phải hợp đồng

Nếu server khai báo:

```http
Content-Type: application/json

<html><body>Internal error</body></html>
```

thì header và body không khớp. Client parser có thể thất bại hoặc trình duyệt có thể diễn giải nội dung ngoài ý định. Hãy khai báo đúng `Content-Type`, kiểm tra serializer và cân nhắc `X-Content-Type-Options: nosniff` trong bối cảnh trình duyệt phù hợp. **Đừng trông chờ client tự đoán đúng định dạng.**

### 13.2. Nén thay đổi hiệu năng và rủi ro

Nén thường hữu ích cho JSON/HTML lớn nhưng có thể không hữu ích với ảnh/video vốn đã nén hoặc response rất nhỏ. Ngoài CPU và độ trễ, nén chung dữ liệu bí mật với nội dung do bên khác kiểm soát có thể tạo rủi ro rò rỉ thông tin qua độ dài body nén. Quyết định dùng gzip/Brotli phải tính đến môi trường triển khai và loại dữ liệu.

### 13.3. Header sở thích không phải bằng chứng định danh

`Accept-Language` không chứng minh quốc tịch hay vùng địa lý của người dùng; `User-Agent` cũng không thay thế phép xác thực quyền truy cập. Một số danh sách sở thích rất chi tiết có thể góp phần nhận dạng trình duyệt; log và xử lý dữ liệu nên giới hạn theo nhu cầu.

### 13.4. Khả năng của thư viện không đồng nghĩa ứng dụng đã tích hợp

Một HTTP library có thể tự thêm `Accept-Encoding`, tự giải nén response, hoặc tự chọn `Content-Type` khi dùng body builder. Việc code “đã đặt header” không chứng minh **request cuối cùng trên đường mạng** giống dự định. Khi debug, quan sát request/response thực tế sau các tầng middleware và proxy.

### 13.5. Một media type không bảo đảm một schema

Parser nhận JSON không có nghĩa hiểu mọi JSON. Định dạng byte, schema, giới hạn kích thước, validation, version và quyền truy cập là các mối quan tâm tách biệt. Contract test cần bao trùm cả **kiểu dữ liệu và quy tắc nghiệp vụ**.

## 14. Thực hành: kiểm chứng hợp đồng với `curl`

Các lệnh dưới đây dành cho một API **do bạn tự triển khai** tại `http://localhost:8080`. Giả sử `GET /lessons/42` hỗ trợ JSON/HTML, tiếng Việt/Anh; `POST /lessons` chỉ nhận JSON. Không thể suy endpoint có thật hoặc đã triển khai chính sách này từ chính các lệnh.

### 14.1. Yêu cầu JSON tiếng Việt

```bash
curl -i \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi' \
  http://localhost:8080/lessons/42
```

**Kiểm tra:** status, `Content-Type`, `Content-Language`, body, `Vary`. Nếu hợp đồng công bố JSON tiếng Việt, response phải có metadata và dữ liệu đúng khả năng đó.

### 14.2. Đổi sang HTML và ngôn ngữ Anh

```bash
curl -i \
  -H 'Accept: text/html' \
  -H 'Accept-Language: en' \
  http://localhost:8080/lessons/42
```

**Kiểm tra:** body HTML có đúng ngôn ngữ, `Content-Type` có phải HTML; server và cache có phân biệt với request trước không.

### 14.3. Yêu cầu định dạng không hỗ trợ

```bash
curl -i \
  -H 'Accept: application/xml' \
  http://localhost:8080/lessons/42
```

Với hợp đồng **strict media type** minh họa ở mục 9, kỳ vọng `406`. Với ứng dụng fallback, kết quả có thể khác. Đọc `Content-Type` của response lỗi rồi kiểm tra body; không cố parse mọi response theo `Accept` đã gửi.

### 14.4. Gửi XML vào endpoint chỉ nhận JSON

```bash
curl -i \
  -H 'Content-Type: application/xml' \
  -H 'Accept: application/json' \
  --data '<lesson><title>HTTP</title></lesson>' \
  http://localhost:8080/lessons
```

Theo hợp đồng minh họa, kỳ vọng `415`. Sửa đúng bằng cách chuyển payload thành JSON và khai báo media type tương ứng:

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"title":"HTTP","language":"vi"}' \
  http://localhost:8080/lessons
```

`curl --data` có thể dùng mặc định `application/x-www-form-urlencoded` nếu không đặt `Content-Type`; vì thế hãy khai báo rõ khi gửi JSON.

### 14.5. Thử nén và không nén

```bash
curl -i --compressed \
  -H 'Accept-Encoding: gzip' \
  http://localhost:8080/lessons/42

curl -i \
  -H 'Accept-Encoding: identity' \
  http://localhost:8080/lessons/42
```

`--compressed` có thể khiến curl hiển thị body **đã tự giải nén**. Cần quan sát cả `Content-Encoding` của response và các byte trên đường truyền khi xác minh nén thực tế.

### 14.6. Kiểm thử cache có điều kiện

Gửi hai request cùng URI nhưng khác `Accept` hoặc `Accept-Language` **qua cache thực sự** (browser cache, reverse proxy hoặc CDN). Chỉ chạy `curl` tới server local không tự chứng minh có cache. Khi phân tích cache, ghi nhận:

1. Những header client thực sự gửi.
2. `Cache-Control`, `Vary`, `ETag`, `Age` (nếu có).
3. Response status và body thực tế.
4. Log cache hit/miss ở proxy/CDN, và request có đến origin không.
5. Có trường hợp trả nhầm JSON/HTML, ngôn ngữ hoặc coding không.

## 15. Ma trận kiểm thử hợp đồng ứng dụng

Thay vì chỉ test “`200` trả JSON”, hãy kiểm tra **ranh giới và fallback** theo một ma trận dễ mở rộng:

| Ca | Đầu vào / điều kiện | Kỳ vọng theo hợp đồng `GET`/`POST` minh họa |
| --- | --- | --- |
| T1 | `GET`, `Accept: application/json` | Thành công với JSON |
| T2 | `GET`, `Accept: text/html` | Thành công với HTML |
| T3 | `GET`, `Accept: application/xml` | `406` vì strict media type |
| T4 | `GET` không gửi `Accept` | Mặc định JSON |
| T5 | `GET`, `Accept-Language: en` | Bản tiếng Anh nếu có |
| T6 | `GET`, `Accept-Language: ja`, không có bản Nhật | Fallback tiếng Việt theo chính sách |
| T7 | `GET`, `Accept-Encoding: gzip` | Có thể gzip hoặc identity, response metadata đúng |
| T8 | `GET`, `Accept-Encoding: identity` | Body không nén và đọc được |
| T9 | `GET`, media type JSON bị `q=0` loại, HTML còn chấp nhận | Có thể trả HTML, không bắt buộc `406` |
| T10 | `GET`, mọi media type khả dụng bị loại | `406` theo strict policy |
| T11 | `POST` gửi XML, `Content-Type: application/xml` | `415` |
| T12 | `POST` gửi JSON sai cú pháp | `400` |
| T13 | `POST` gửi JSON đúng cú pháp nhưng vi phạm schema/nghiệp vụ | Lỗi validation đúng hợp đồng |
| T14 | Response đổi theo `Accept` nhưng qua shared cache | Không trả nhầm media type; `Vary` phù hợp |
| T15 | Response đổi theo `Accept-Language` | Không trả nhầm ngôn ngữ |
| T16 | Response có `Cache-Control: no-store` | Không được cache để tái sử dụng |
| T17 | Dùng media type version mới | Client/server hiểu đúng schema hoặc báo không hỗ trợ |
| T18 | Lỗi `406`/`415` | Body lỗi và `Content-Type` khớp hợp đồng lỗi |
| T19 | Cache stale có `ETag` | Revalidate đúng biến thể, không dùng nhầm body khác |
| T20 | Đổi header do client library tự sinh | Request thực tế và kết quả server vẫn đúng |

Mỗi ca nên ghi **request thực tế**, **policy được công bố**, **status**, **metadata response**, **body** và **kết quả từ cache**. Một server trả `200` không chứng minh đúng hợp đồng nếu body JSON mang schema sai hoặc metadata sai loại.

## 16. Những hiểu nhầm thường dẫn đến lỗi tích hợp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “HTTP có `Accept` thì server phải tự chuyển mọi định dạng.” | Server chỉ có thể chọn hoặc tạo những biến thể mà ứng dụng hỗ trợ |
| “`Accept-Language` bảo đảm có bản dịch đúng.” | Nó nêu sở thích; bản dịch và fallback là khả năng/chính sách sản phẩm |
| “`Accept-Encoding: gzip` bắt buộc server nén gzip.” | `identity` thường vẫn được chấp nhận khi không bị loại |
| “`q` là xác suất server chọn biến thể.” | `q` là trọng số sở thích, không phải xác suất |
| “Nhân các `q` từ mọi header là thuật toán HTTP chuẩn.” | HTTP không bắt buộc công thức kết hợp đa chiều duy nhất |
| “`Content-Type: application/json` bảo đảm schema client hiểu.” | Media type mô tả định dạng; schema/version cần hợp đồng riêng |
| “`Accept: application/json` tự chấp nhận mọi `+json`.” | Media type khác nhau không tự tương đương trong thương lượng |
| “`Content-Type` của request và response phải giống nhau.” | Input và output có thể dùng các media type khác nhau |
| “`406` và `415` đều do server không thích JSON.” | `406` là vấn đề biểu diễn response; `415` là định dạng request content |
| “Chỉ cần `Vary` thì dữ liệu cá nhân được cache công khai an toàn.” | Cần `Cache-Control`, phân quyền và chính sách shared cache phù hợp |
| “Response lỗi chắc chắn dùng đúng media type trong `Accept`.” | Client cần đọc status và `Content-Type` thực tế; error contract có thể khác |
| “HTTP/2 là API version 2.” | Protocol version và API schema version là hai khái niệm độc lập |
| “Không gửi `Accept` nghĩa là chỉ chấp nhận JSON.” | HTTP không áp giới hạn media type khi header vắng mặt |
| “Đổi header đủ để sửa lỗi định dạng.” | Body thật phải được tạo/giải mã đúng, không chỉ sửa metadata |
| “Mọi hệ thống đa ngôn ngữ đều phải `Vary: Accept-Language`.” | Chỉ cần khi response tại cùng URI thật sự được chọn theo header đó |

## 17. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Server chỉ có JSON nhưng client gửi `Accept: application/xml`. HTTP có buộc server chuyển đổi JSON sang XML không? Vì sao?

**Câu 2.** Điều gì khác nhau giữa việc HTTP **định nghĩa `Accept-Language`** và việc ứng dụng **có bản dịch tiếng Nhật**?

**Câu 3.** Nếu server có JSON tiếng Anh và HTML tiếng Việt, còn client thích JSON và tiếng Việt, HTTP có một công thức chuẩn nào bắt buộc chọn một trong hai không?

**Câu 4.** Vì sao `Accept: application/json` không bảo đảm client hiểu schema JSON v2 hoặc `application/problem+json`?

**Câu 5.** Một request `POST` có `Content-Type: application/xml` và `Accept: application/json`. Endpoint chỉ nhận JSON input nhưng trả JSON output. Khi lỗi, nguyên nhân phù hợp với `406` hay `415`?

**Câu 6.** Tại sao một hệ thống phải công bố ngôn ngữ mặc định và thứ tự ưu tiên giữa URL, tài khoản và `Accept-Language`?

**Câu 7.** Nếu response thay đổi theo `Accept-Encoding` nhưng `Vary` chỉ có `Accept`, cache có thể gặp lỗi nào?

**Câu 8.** Vì sao `Cache-Control: private` hoặc `no-store` có thể cần thiết với dữ liệu cá nhân dù đã khai báo `Vary: Cookie`?

**Câu 9.** Một API dùng `application/vnd.learn.lesson.v2+json`. Đó là phiên bản HTTP/2 hay version của biểu diễn ứng dụng? Client cần tài liệu nào để hiểu body?

**Câu 10.** Nếu `Accept-Encoding: gzip` mà server không hỗ trợ gzip, có nhất thiết phải trả `406` không? Hãy xét `identity`.

**Câu 11.** Một response `406` có `Content-Type: application/problem+json` dù client yêu cầu XML. Client nên xử lý thế nào?

**Câu 12.** Hãy soạn ba điều khoản tối thiểu cho hợp đồng của endpoint có JSON/HTML, tiếng Việt/Anh và `gzip`.

### Gợi ý trả lời

1. Không. `Accept` là sở thích; server chỉ tạo hoặc chọn biến thể được triển khai.
2. Header là cú pháp/giao tiếp HTTP; bản dịch là dữ liệu và nghiệp vụ ứng dụng phải cung cấp.
3. Không. Cách ưu tiên media type, ngôn ngữ hay điểm tổng hợp thuộc chính sách server.
4. `application/json` chỉ nói về media type; version/schema và các media type `+json` cụ thể cần hợp đồng riêng.
5. `415` vì vấn đề là **request content XML** không được hỗ trợ; `Accept` nêu định dạng response mong muốn.
6. Nếu không công bố, client và server có thể hiểu khác nhau về fallback và người dùng nhận ngôn ngữ không mong muốn.
7. Cache có thể dùng lại body gzip cho client chỉ nhận identity hoặc ngược lại; cần `Vary: Accept-Encoding` khi lựa chọn phụ thuộc header đó.
8. `Vary` không thay thế chính sách lưu trữ và quyền truy cập; shared cache có thể gây lộ dữ liệu nếu cấu hình sai.
9. Version của media type/schema ứng dụng, không phải HTTP/2; cần schema và tài liệu tương thích của v2.
10. Không, nếu `identity` còn chấp nhận server có thể gửi không nén.
11. Đọc status trước và `Content-Type` thực tế; xử lý Problem Details JSON nếu client hỗ trợ, hoặc báo lỗi theo cách an toàn.
12. Ví dụ: “Mặc định JSON nếu thiếu `Accept`”; “Fallback `vi` nếu không khớp `Accept-Language`”; “Nén gzip chỉ khi chấp nhận, và dùng `Vary` đúng các chiều chọn biến thể”. Có thể bổ sung quy tắc `406`, `415`, version và cache.

## Ghi nhớ

- **HTTP định nghĩa ngữ nghĩa thương lượng; ứng dụng định nghĩa danh sách khả năng, schema, fallback và hợp đồng tương thích.**
- **`Accept`, `Accept-Language`, `Accept-Encoding` nêu sở thích/khả năng**, không tự tạo định dạng, bản dịch hay bộ nén mới.
- **Định dạng không đồng nhất với schema/version.** Một parser JSON hoạt động không đồng nghĩa client hiểu nội dung nghiệp vụ; API versioning cần quy ước riêng.
- **Đầu vào và đầu ra độc lập:** `Content-Type` của request mô tả body client gửi, còn `Accept` mô tả response client muốn. `415` liên quan đầu vào; `406` liên quan thương lượng đầu ra và chính sách server.
- **Hợp đồng phải bao gồm lỗi, cache và vận hành:** `Content-*` của response phải mô tả đúng byte đã gửi; `Vary` phản ánh input chọn biến thể; `Cache-Control` bảo vệ tính đúng đắn và dữ liệu riêng tư.
- **Kiểm thử một cặp request–response đầy đủ** bao gồm URI, method, header, status, body, biến thể có sẵn, phiên bản/schema và các tầng cache.

Khi một client và một server bất đồng về content negotiation, câu hỏi cần đặt không chỉ là “header có hợp lệ theo HTTP không?” mà còn là **“hai phía đã công bố và thực hiện cùng một hợp đồng ứng dụng chưa?”**. Đó là ranh giới then chốt để giao tiếp HTTP đúng ngữ nghĩa và duy trì khả năng tương thích lâu dài.
