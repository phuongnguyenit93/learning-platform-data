# Encoding, charset và khác biệt giữa nội dung với cách truyền nội dung

## 1. Một thông điệp HTTP có nhiều lớp “mã hóa”

Một hệ thống bán hàng gửi ghi chú có dấu tiếng Việt sang hệ thống vận chuyển:

~~~json
{
  "orderId": "ord-501",
  "deliveryNote": "Giao hàng vào buổi chiều"
}
~~~

Bên gửi cho biết đã gửi **JSON hợp lệ**, nhưng bên nhận lại đọc được ký tự lỗi, không giải nén được response hoặc không biết vì sao header `Content-Length` không bằng độ dài chuỗi JSON. Những sự cố này có thể đến từ các lớp khác nhau:

- **Nội dung/ngữ nghĩa:** `deliveryNote` là ghi chú giao hàng, có ràng buộc nghiệp vụ nào?
- **Định dạng biểu diễn:** dữ liệu có cấu trúc là JSON hay XML, CSV, ảnh hay tệp nhị phân?
- **Character encoding/charset:** ký tự Unicode được biểu diễn thành những byte nào, chẳng hạn UTF-8?
- **Content coding:** representation có được nén như `gzip` trước khi truyền không?
- **Framing/transfer coding:** thông điệp được chia khung hoặc chia chunk để đi qua một kết nối như thế nào?
- **Truyền tải và bảo vệ:** HTTP chạy trên kết nối mạng nào, có TLS để bảo vệ dữ liệu trên đường truyền không?

Nếu gọi chung tất cả là “encoding”, client và server rất dễ hiểu sai hợp đồng. Chẳng hạn, **UTF-8 không phải gzip**, **gzip không phải chunked**, **Base64 không phải mã hóa bảo mật** và **JSON không phải cơ chế truyền tải**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, thiết kế API được xem là xây dựng **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu và HTTP đến lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Bài này thuộc chương **“Biểu diễn dữ liệu và hợp đồng schema”**: mục tiêu là hiểu đúng cách dữ liệu được biểu diễn thành byte, được chuyển qua HTTP và được khôi phục thành dữ liệu nghiệp vụ ở phía nhận.

### Sau bài học, bạn có thể

1. Phân biệt **Unicode**, **charset**, **media type**, **content coding** và **transfer framing**.
2. Giải thích tại sao trao đổi JSON giữa các hệ thống cần dùng **UTF-8**, và vì sao `Content-Type` không thể thay thế việc kiểm tra byte thực tế.
3. Đọc đúng các header `Content-Type`, `Content-Encoding`, `Accept`, `Accept-Encoding`, `Content-Length`, `Transfer-Encoding` và `Vary`.
4. Phân biệt lỗi giải mã ký tự với lỗi giải nén, lỗi cú pháp JSON và lỗi dữ liệu nghiệp vụ.
5. Thiết kế ví dụ tích hợp có nén, xử lý HTTP/1.1 chunked, bảo mật và kiểm thử khả năng tương thích.

## 2. Bản đồ các lớp từ đối tượng nghiệp vụ đến byte trên mạng

Ví dụ, ứng dụng có một đối tượng đơn hàng. Trong một lần gọi HTTP, dữ liệu đi qua các bước khái niệm:

~~~text
Bên gửi
[Đối tượng nghiệp vụ]
      |
      | Chọn schema và định dạng dữ liệu
      v
[JSON: {"note":"Xin chào"}]
      |
      | Mã hóa ký tự theo UTF-8
      v
[Chuỗi byte UTF-8]
      |
      | Content coding nếu được chọn: gzip
      v
[Chuỗi byte gzip]
      |
      | Framing / transfer coding của phiên bản HTTP
      v
[HTTP message trên kết nối; có thể được bảo vệ bằng TLS]
      |
      v
Bên nhận
[Đọc khung / bỏ transfer coding]
      |
[Giải content coding: gunzip nếu Content-Encoding: gzip]
      |
[Giải mã byte UTF-8 thành văn bản]
      |
[Parse JSON, kiểm tra schema và ngữ nghĩa]
      |
[Đối tượng nghiệp vụ]
~~~

**Phân biệt quan trọng:** các bước không nhất thiết luôn hiện diện. Một file ảnh hoặc PDF là nội dung nhị phân, không có bước “giải mã toàn bộ body thành chuỗi UTF-8” trước khi xử lý. Một response JSON có thể không nén. HTTP/2 và HTTP/3 dùng framing riêng, không dùng `Transfer-Encoding: chunked` của HTTP/1.1.

| Lớp | Câu hỏi | Ví dụ | Metadata/công cụ liên quan |
| --- | --- | --- | --- |
| **Schema/ngữ nghĩa** | Những trường nào tồn tại, kiểu và ý nghĩa ra sao? | `orderId` là string không rỗng | JSON Schema, OpenAPI, validation |
| **Media type** | Nội dung là định dạng gì? | JSON, văn bản, PDF | `Content-Type: application/json` |
| **Character encoding** | Ký tự thành byte theo cách nào? | UTF-8 | `charset=utf-8` nơi media type định nghĩa tham số này |
| **Content coding** | Byte representation được mã hóa/nén thêm thế nào? | gzip, br | `Content-Encoding`, `Accept-Encoding` |
| **Thông điệp/truyền tải** | Nội dung được đóng khung và gửi ra sao? | HTTP/1.1 chunked; HTTP/2 DATA frames | `Transfer-Encoding` ở HTTP/1.1, framing HTTP/2/3 |
| **Bảo vệ kết nối** | Ai có thể đọc/chỉnh thông tin khi truyền? | TLS/HTTPS | Cấu hình TLS, xác thực chứng chỉ |

Trong thực tế một bên gửi có thể thao tác với **object**, bên kia nhận **bytes**. Thỏa thuận chỉ ghi “trả JSON” vẫn thiếu những phần cần thiết để tích hợp đúng với Unicode, content coding và xử lý lỗi.

## 3. Unicode không đồng nghĩa UTF-8

### 3.1. Ký tự, code point và byte

**Unicode** là hệ thống biểu diễn ký tự và mã điểm (code point), giúp các ngôn ngữ có thể chia sẻ mô hình văn bản. **UTF-8** là một cơ chế mã hóa Unicode thành chuỗi byte có độ dài biến đổi.

Ví dụ:

| Ký tự | Unicode code point | Byte UTF-8 ở hệ thập lục phân |
| --- | --- | --- |
| `A` | U+0041 | `41` |
| `á` | U+00E1 | `C3 A1` |
| `ệ` | U+1EC7 | `E1 BB 87` |
| `😀` | U+1F600 | `F0 9F 98 80` |

Vì thế `"á"` có thể chiếm **hai byte UTF-8**, không phải một byte. Với chuỗi `Việt` ở dạng đã dựng sẵn (*precomposed*), các byte UTF-8 có thể là:

~~~text
V       i       ệ          t
56      69      E1 BB 87   74

=> 6 byte UTF-8 cho 4 ký tự được nhìn thấy.
~~~

Không nên dùng `string.length` của ngôn ngữ lập trình rồi coi đó là độ dài của body HTTP. Có ngôn ngữ đếm UTF-16 code units, có ngôn ngữ đếm code points; người dùng còn nhìn theo *grapheme clusters* (cụm ký tự hiển thị). **Độ dài byte của nội dung gửi đi** phải được xác định sau khi mã hóa phù hợp.

### 3.2. Charset là gì?

**Charset** trong thông số media type là nhãn xác định **bộ mã ký tự/cách giải mã byte thành ký tự** cho những định dạng có cơ chế charset. Ví dụ:

~~~http
Content-Type: text/plain; charset=utf-8
~~~

Bên nhận biết body là **văn bản thuần** và những byte văn bản đó được mã hóa theo UTF-8.

Các charset từng gặp trong hệ thống cũ có thể gồm `iso-8859-1`, `windows-1252`, `utf-16`. Nhưng **không nên tùy ý dùng charset cũ trong API mới**, nhất là với văn bản tiếng Việt và dữ liệu tích hợp đa nền tảng. Ưu tiên UTF-8 khi định dạng và đối tác hỗ trợ.

**Ghi nhớ:** `charset` là nhãn metadata; ghi `charset=utf-8` **không tự biến** một body đang chứa byte Windows-1252 thành UTF-8 hợp lệ. Sender phải tạo byte đúng, còn receiver phải giải mã theo đúng quy tắc.

### 3.3. Cùng chữ nhìn thấy có thể có các dãy Unicode khác nhau

Một ký tự có dấu có thể được biểu diễn bằng ký tự dựng sẵn hoặc chuỗi ký tự cơ sở + dấu kết hợp. Ví dụ, chữ **á** có thể là:

- Một code point **U+00E1**.
- Hai code points **U+0061 U+0301**, tức `a` và dấu sắc kết hợp.

Hai chuỗi này có thể hiển thị giống nhau nhưng **không giống dãy code point hoặc byte UTF-8**. Điều này ảnh hưởng so sánh chuỗi, tìm kiếm, chữ ký dữ liệu, hash, ETag do ứng dụng tự tạo và khóa nghiệp vụ nếu không có quy tắc chuẩn hóa.

Khi dữ liệu dùng cho định danh hoặc đối chiếu, hãy công bố chính sách **Unicode normalization** (chẳng hạn NFC khi phù hợp). Không tự áp dụng chuẩn hóa với dữ liệu có chữ ký số hoặc hash mà không tính đến khả năng làm thay đổi byte đã ký.

## 4. Content-Type mô tả định dạng nội dung, không phải cách chuyển gói

Header **`Content-Type`** cho biết **media type của representation**:

~~~http
Content-Type: application/json
~~~

~~~http
Content-Type: text/plain; charset=utf-8
~~~

~~~http
Content-Type: application/pdf
~~~

~~~http
Content-Type: image/png
~~~

~~~http
Content-Type: application/octet-stream
~~~

Các media type khác nhau đòi hỏi **cách parse khác nhau**:

- `application/json`: giải mã JSON theo quy tắc JSON, rồi parse giá trị có cấu trúc.
- `text/plain; charset=utf-8`: giải mã văn bản, không tự parse như JSON.
- `application/pdf`: giữ byte và dùng parser PDF, không gọi `UTF8.decode` trên toàn bộ file.
- `image/png`: dữ liệu nhị phân theo định dạng ảnh.
- `application/octet-stream`: các byte nhị phân tổng quát, thường cần hợp đồng bổ sung để hiểu nội dung.

**Content-Type không quy định** nội dung được chia thành bao nhiêu gói mạng, có dùng gzip không hay đang ở HTTP/1.1 hoặc HTTP/2. Các thông tin đó thuộc lớp khác.

### 4.1. Tại sao application/json thường không cần charset?

Theo **RFC 8259**, JSON trao đổi giữa các hệ thống không thuộc một hệ sinh thái đóng **phải được mã hóa UTF-8**. Đăng ký media type `application/json` **không định nghĩa tham số `charset`**.

Vì vậy, cách công bố thông dụng, đúng trọng tâm là:

~~~http
Content-Type: application/json
~~~

Sender vẫn phải tạo body bằng **UTF-8**. Một số framework hoặc API cũ gửi `application/json; charset=utf-8`; đây là hiện tượng thực tế để kiểm thử tương thích, nhưng tham số charset **không mang ý nghĩa chuẩn bổ sung trong đăng ký `application/json`**. Không dựa vào việc thêm `charset` để hợp thức hóa JSON được mã hóa bằng UTF-16 hoặc encoding tùy tiện.

Ví dụ body JSON hợp lệ trao đổi giữa các hệ thống:

~~~json
{
  "customerName": "Nguyễn An",
  "note": "Giao trước 18 giờ"
}
~~~

Dù được hiển thị dễ đọc trong tệp tài liệu, khi truyền qua HTTP, các ký tự ngoài ASCII phải được mã hóa thành byte UTF-8.

### 4.2. JSON escape khác với charset

Hai đoạn JSON này có thể biểu diễn cùng một giá trị chuỗi sau khi parse:

~~~json
{"message":"Chào"}
~~~

~~~json
{"message":"Ch\u00e0o"}
~~~

Trong ví dụ thứ hai, `\u00e0` là **escape sequence trong cú pháp JSON**, không phải tên charset và không phải gzip. Chuỗi JSON sau khi parse có cùng ký tự `à`.

Điều này cũng cho thấy **JSON có thể có hai biểu diễn byte khác nhau dù dữ liệu sau parse tương đương**. Nếu sử dụng checksum, chữ ký số hoặc strong ETag cho byte representation, việc thay escape hoặc khoảng trắng có thể làm thay đổi byte.

Theo RFC 8259, generator trao đổi JSON giữa các hệ thống **không được thêm UTF-8 BOM** ở đầu văn bản JSON. Parser có thể bỏ qua BOM thay vì báo lỗi để tăng khả năng tương thích, nhưng sender mới không nên phát BOM.

### 4.3. Media type không bảo đảm dữ liệu hợp lệ theo schema

Body `{"quantity":"abc"}` có thể là **JSON hợp lệ về cú pháp** nhưng sai hợp đồng nếu `quantity` phải là số nguyên dương. Do đó có ba việc kiểm tra tách biệt:

1. **Decode:** byte có đúng cách mã hóa cần dùng không?
2. **Parse:** body có hợp cú pháp JSON không?
3. **Validate:** giá trị có đúng schema và quy tắc nghiệp vụ không?

Một request có Content-Type đúng vẫn có thể hỏng ở bước parse hoặc validation.

## 5. Charset và Content-Language là hai thông tin khác nhau

Hai header sau không cùng mục đích:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Language: vi
~~~

- `charset=utf-8` cho biết **cách đọc byte thành ký tự**.
- `Content-Language: vi` cho biết **ngôn ngữ tự nhiên của nội dung**, ở đây là tiếng Việt.

Một body UTF-8 hoàn toàn có thể chứa đồng thời tiếng Việt, tiếng Anh, tiếng Nhật và emoji. UTF-8 không “thuộc riêng” một ngôn ngữ.

Tương tự:

- `Accept` cho biết **media type** client sẵn sàng nhận, ví dụ `application/json`.
- `Accept-Language` nói về **ưu tiên ngôn ngữ** của bản biểu diễn, khi server có hỗ trợ.
- `Accept-Encoding` nói về **content coding**, ví dụ gzip hoặc br, chứ không phải charset của nội dung.
- `Accept-Charset` tồn tại trong ngữ nghĩa HTTP nhưng **ít được sử dụng trong API JSON hiện đại**; không nên nhầm nó với `Accept-Encoding`.

Nếu API cung cấp các bản tiếng Việt và tiếng Anh, caching cần phân biệt biến thể phù hợp, ví dụ bằng `Vary: Accept-Language` khi header này thật sự ảnh hưởng selected representation.

## 6. Content-Encoding: nén hoặc mã hóa biểu diễn, không đổi media type

Giả sử response JSON khá lớn. Server có thể **nén các byte biểu diễn** bằng gzip trước khi gửi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Các header này có nghĩa:

- **`Content-Type: application/json`**: sau khi xử lý các content coding, nội dung là JSON.
- **`Content-Encoding: gzip`**: representation đã được áp dụng content coding gzip; receiver phải xử lý gzip trước khi parse JSON.
- **`Vary: Accept-Encoding`**: bản representation server chọn phụ thuộc vào request header `Accept-Encoding`; cache phải dùng thông tin này theo quy tắc của HTTP.

Một quy trình đúng phía client:

~~~text
HTTP response body (byte gzip)
           |
           | gunzip theo Content-Encoding
           v
JSON bytes (UTF-8)
           |
           | giải mã UTF-8
           v
Văn bản JSON
           |
           | parse và validate
           v
Đối tượng ứng dụng
~~~

**Không thể parse byte gzip trực tiếp như JSON UTF-8.** Nếu thư viện HTTP đã tự giải nén body, tầng ứng dụng **không được giải nén lần nữa**. Cần hiểu thư viện trả về body “raw” hay “decoded” và nó có điều chỉnh metadata theo cách tương ứng hay không.

### 6.1. Accept-Encoding thể hiện khả năng của client

Ví dụ request:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Encoding: gzip, br
~~~

Client nêu rằng nó chấp nhận **content coding gzip hoặc br** trong điều kiện thương lượng của HTTP. Server có thể chọn một coding được hỗ trợ và công bố trong `Content-Encoding`, hoặc dùng biểu diễn không content-coded theo các điều kiện chấp nhận. **Request chứa `Accept-Encoding` không có nghĩa response chắc chắn được nén.**

Các tên thường gặp:

| Content coding | Ý nghĩa | Điều cần biết |
| --- | --- | --- |
| `gzip` | Nén theo định dạng gzip | Phổ biến ở HTTP |
| `br` | Brotli | Có thể được thương lượng ở HTTP |
| `deflate` | Content coding deflate theo quy ước HTTP | Cần phân biệt với cách đặt tên tùy ý trong thư viện |
| `identity` | Không áp dụng content coding | Hữu ích khi bàn về byte gốc/range |

**Content coding không phải mã hóa bảo mật.** gzip giúp giảm băng thông, không giữ bí mật nội dung. Muốn bảo vệ nội dung trên đường truyền thường dùng **HTTPS/TLS**, kết hợp xác thực/phân quyền thích hợp.

### 6.2. Request body cũng có thể được nén

Phía client có thể gửi request đã gzip nếu API **công bố hỗ trợ**:

~~~http
POST /v1/events/import HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip

[binary gzip payload representing UTF-8 JSON]
~~~

Dòng trong ngoặc vuông là **ký hiệu minh họa**, không phải HTTP payload văn bản hợp lệ. Trong request thật, body là các byte gzip.

Server cần:

1. Kiểm tra quyền và chính sách kích thước.
2. Xác nhận hỗ trợ `Content-Encoding: gzip` cho endpoint.
3. Giải nén trong giới hạn tài nguyên.
4. Giải mã UTF-8 và parse JSON.
5. Validate schema và xử lý nghiệp vụ.

**Không mặc định mọi server chấp nhận request nén** chỉ vì client có thể nhận response nén. Nếu không hỗ trợ content coding request, server có thể từ chối theo hợp đồng, thường bằng **415 Unsupported Media Type**. API cần phân biệt rõ media type và content coding nào được hỗ trợ ở chiều gửi và chiều nhận.

### 6.3. Khi có nhiều content coding

Nếu representation trải qua nhiều content coding, `Content-Encoding` liệt kê chúng **theo thứ tự đã áp dụng**. Receiver cần giải mã theo **thứ tự ngược lại**. Trong tích hợp thông thường, nên giới hạn vào những coding thực sự được hỗ trợ; không tự suy luận “header nào xuất hiện trước thì giải nén thế nào” ngoài quy tắc HTTP.

### 6.4. Nén ảnh hưởng Content-Length và ETag

Sau gzip, byte body gửi đi thường có kích thước khác với JSON UTF-8 ban đầu. Với HTTP/1.1 response có `Content-Length` chính xác, số đó là **độ dài nội dung thông điệp được gửi sau content coding** (nếu có), không phải số ký tự JSON và không phải kích thước sau giải nén.

Khi cung cấp cả representation có gzip và không gzip, server phải áp dụng validator phù hợp với **từng selected representation**. Hai representation có byte khác nhau vì content coding **không được dùng chung một strong ETag như thể byte giống nhau**; có thể dùng các ETag khác nhau hoặc validator yếu theo quy tắc phù hợp. Nếu cache chọn nội dung theo `Accept-Encoding`, thường cần `Vary: Accept-Encoding`.

## 7. Transfer-Encoding và framing: khác Content-Encoding

**Content coding** mô tả biến đổi của representation. **Transfer coding/framing** mô tả cách nội dung được gửi trong **một thông điệp hoặc trên một kết nối**.

Trong **HTTP/1.1**, `Transfer-Encoding: chunked` có thể được dùng để đóng khung một body có độ dài chưa biết trước. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

~~~

Ví dụ trên là **cách hiển thị dễ đọc** của thông điệp; khi gửi thật, các dòng chunk tuân theo cú pháp CRLF của HTTP/1.1. Chữ số `4` và `5` là **kích thước chunk tính bằng byte ở hệ thập lục phân**, `0` đánh dấu kết thúc các chunk; nội dung sau khi bỏ chunk framing là:

~~~text
Wikipedia
~~~

**Chunked không thay đổi nghĩa của `Content-Type: text/plain`**. Nó cũng **không nén** văn bản. Một response HTTP/1.1 có thể dùng gzip **và** chunked: sau khi bỏ chunk framing, receiver còn phải giải gzip để có byte nội dung gốc.

### 7.1. Content-Encoding gzip và Transfer-Encoding chunked khác nhau thế nào?

| Thuộc tính | `Content-Encoding: gzip` | `Transfer-Encoding: chunked` |
| --- | --- | --- |
| **Tầng** | Content coding của representation | Transfer coding / framing trong HTTP/1.1 |
| **Mục đích** | Thường giảm kích thước representation | Chia body thành các chunk và đánh dấu kết thúc thông điệp |
| **Có đổi byte representation?** | Có, tạo nội dung đã content-code | Không đổi ý nghĩa nội dung sau khi bỏ framing |
| **Phạm vi** | Metadata của representation, có thể ảnh hưởng cache/ETag | Theo hop truyền thông điệp trong HTTP/1.1 |
| **Header** | `Content-Encoding` | `Transfer-Encoding` |
| **Ở HTTP/2, HTTP/3** | Có thể dùng gzip nếu được thương lượng | **Không dùng HTTP/1.1 chunked**; có framing riêng |

Các tầng cần xử lý theo thứ tự hợp lý: **bỏ transfer framing** (nếu có), **giải content coding**, **giải mã ký tự**, rồi **parse định dạng dữ liệu**.

### 7.2. HTTP/2 và HTTP/3 không dùng chunked như HTTP/1.1

HTTP/2 truyền nội dung bằng các **DATA frames** trong các stream; HTTP/3 có cơ chế framing trên QUIC. Các phiên bản này **không dùng header `Transfer-Encoding: chunked` của HTTP/1.1 để chia body**.

Gateway có thể chuyển đổi request/response giữa HTTP/1.1 và HTTP/2/3. Nếu một gateway nhận HTTP/1.1 chunked rồi chuyển sang HTTP/2, nó phải xử lý framing tương ứng; ứng dụng cuối không nên coi chuỗi chunk size là nội dung nghiệp vụ. Ngược lại, ứng dụng HTTP/2 không được tùy tiện thêm `Transfer-Encoding: chunked` vì nghĩ “stream thì phải chunked”.

HTTP/2 có quy tắc đặc biệt với `TE: trailers`, nhưng đây **không phải** cho phép dùng `Transfer-Encoding: chunked` như HTTP/1.1.

### 7.3. Content-Length có còn cần khi stream không?

- Trong HTTP/1.1, cơ chế xác định độ dài body phải nhất quán với framing. **Không cố gửi đồng thời `Content-Length` và `Transfer-Encoding: chunked`** như hai cách xác định độ dài cạnh tranh trong cùng thông điệp; điều này còn liên quan đến rủi ro request smuggling.
- Trong HTTP/2 và HTTP/3, framing xác định ranh giới thông điệp; có thể có `Content-Length` hợp lệ để mô tả độ dài dự kiến, nhưng nó phải nhất quán với dữ liệu được truyền.
- **Content-Length đo byte**, không đo số phần tử trong JSON, số ký tự hiển thị hoặc kích thước resource theo nghiệp vụ.

Không nên tính thủ công độ dài của string Unicode bằng độ dài ký tự rồi ghi vào `Content-Length`. Thư viện HTTP đúng chuẩn thường đảm nhiệm việc đóng khung và tính byte sau mã hóa.

## 8. Base64, percent-encoding, JSON escaping và TLS: bốn việc khác nhau

Từ “encoding” đôi khi dùng cho rất nhiều kỹ thuật. Cần phân biệt rõ phạm vi.

### 8.1. Base64: chuyển byte nhị phân thành ký tự để nhúng trong văn bản

Base64 là cơ chế **binary-to-text encoding**, ví dụ để đặt một chuỗi byte nhỏ vào trường JSON hoặc nơi chỉ nhận ký tự an toàn:

~~~json
{
  "fileName": "icon.png",
  "dataBase64": "iVBORw0KGgoAAAANSUhEUg..."
}
~~~

Ví dụ Base64 trên là chuỗi minh họa bị rút gọn, **không phải file PNG hoàn chỉnh**.

Base64 thường tăng kích thước khoảng **một phần ba** trước khi xét metadata và không bảo đảm bí mật. Nếu tài liệu lớn, gửi **body nhị phân** với `application/octet-stream` hoặc `multipart/form-data` đúng hợp đồng thường phù hợp hơn là nhúng toàn bộ file vào JSON Base64.

**Base64 không phải UTF-8**: Base64 mã hóa **byte thành ký tự ASCII**, còn UTF-8 mã hóa **ký tự Unicode thành byte**.

### 8.2. Percent-encoding: ký tự trong URI, không phải mã hóa body

URI có cách biểu diễn các byte đặc biệt bằng `%HH`. Ví dụ ký tự `á` có UTF-8 là `C3 A1`, nên trong một thành phần URI được mã hóa theo UTF-8 có thể xuất hiện:

~~~text
%C3%A1
~~~

Khi tạo URI, cần percent-encode đúng từng **thành phần path/query** theo quy ước áp dụng; không tự encode cả URL bằng một hàm ngẫu nhiên khiến dấu `/`, `?` hoặc `&` mang nghĩa khác. Dấu `+` có ý nghĩa khoảng trắng trong một số quy ước form URL-encoded, **không phải thay thế chung cho khoảng trắng ở mọi URI**.

Không đưa token hoặc dữ liệu nhạy cảm vào query chỉ vì đã percent-encode; đó **không phải che giấu hoặc mã hóa bảo mật**.

### 8.3. JSON escaping: biểu diễn ký tự trong cú pháp JSON

Trong JSON, `"\n"` thể hiện ký tự xuống dòng bằng escape; `"\u00e1"` thể hiện chữ `á`. Sau khi parser xử lý, ứng dụng nhận **giá trị chuỗi**. Quy tắc escape này khác charset và khác HTTP content coding.

### 8.4. TLS: bảo mật đường truyền

**HTTPS/TLS** bảo vệ tính bí mật và toàn vẹn của dữ liệu **trên đoạn kết nối mà TLS bao phủ**, đồng thời xác thực endpoint theo cấu hình chứng chỉ. Nó **không thay thế** phân quyền tài nguyên, validation hoặc chính sách không ghi bí mật vào log. Dữ liệu có thể vẫn được nén bằng gzip **trong** một kết nối TLS.

Trong một số tình huống có dữ liệu bí mật trộn với đầu vào do attacker điều khiển, nén có thể làm lộ thông tin qua **độ dài bản mã**; cần cân nhắc rủi ro side-channel thay vì bật nén mù cho mọi response nhạy cảm.

## 9. Ví dụ từ đầu đến cuối: gửi JSON tiếng Việt có gzip

Giả sử hệ thống A gửi sự kiện đơn hàng sang B. A muốn truyền JSON UTF-8 nhưng body được nén bằng gzip để giảm băng thông.

**Đối tượng nghiệp vụ trước khi serialize:**

~~~json
{
  "orderId": "ord-501",
  "status": "READY",
  "note": "Giao buổi chiều"
}
~~~

**Luồng tạo request:**

~~~text
Đối tượng
   |
Serialize JSON (đúng schema)
   |
Encode UTF-8 -> byte JSON
   |
gzip -> byte đã nén
   |
Đặt headers:
  Content-Type: application/json
  Content-Encoding: gzip
   |
HTTP library gửi byte body qua framing của phiên bản HTTP
~~~

Ví dụ phần header request:

~~~http
POST /v1/order-events HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip
Accept: application/json
Accept-Encoding: gzip

[request body: gzip bytes of UTF-8 JSON, not printable text]
~~~

Dòng trong ngoặc vuông chỉ là chú thích minh họa; body thật là **byte nhị phân**. Client hoặc thư viện HTTP phải xác định framing và kích thước body thực tế. Server B chỉ nên chấp nhận dạng này nếu endpoint có thỏa thuận hỗ trợ **request gzip**.

**Server B xử lý:**

1. Nhận message và lấy body byte đúng theo framing HTTP.
2. Xác thực bên gọi, kiểm tra quyền và áp dụng giới hạn kích thước phù hợp.
3. Kiểm tra `Content-Encoding`; nếu được phép, giải gzip một lần.
4. Decode JSON bytes bằng UTF-8, kiểm tra byte không hợp lệ.
5. Parse cú pháp JSON.
6. Validate schema: `orderId` không rỗng, `status` thuộc tập được phép, `note` trong giới hạn độ dài.
7. Thực thi nghiệp vụ và trả response theo hợp đồng; có thể nén response riêng nếu client chấp nhận.

**Tách bạch hai chiều:** `Content-Encoding: gzip` của **request** nói về body A gửi. `Accept-Encoding: gzip` của **request** nói về body A **có thể nhận**. B có thể chấp nhận một chiều nhưng không hỗ trợ chiều còn lại; hai header không thể hoán đổi.

## 10. Lỗi thường gặp và cách xác định đúng tầng nguyên nhân

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Chữ tiếng Việt thành `Ã¡` hoặc ký tự lỗi | Giải mã UTF-8 như charset khác | Xem byte thực và đường giải mã; tránh decode hai lần |
| Có ký tự thay thế `�` | Byte không hợp lệ hoặc decoder thay bằng U+FFFD | Kiểm tra encoding gốc, log lỗi an toàn và cách xử lý byte |
| Parse JSON thất bại dù Content-Type là JSON | Body không phải JSON, giải mã sai hoặc parser nhận byte gzip | Kiểm tra Content-Encoding, charset thực tế, rồi cú pháp |
| Thư viện báo “not in gzip format” | Header gzip sai, body bị đổi, hoặc giải nén hai lần | Kiểm tra body raw/decoded từ HTTP library |
| `Content-Length` không bằng `string.length` | Đếm ký tự thay vì byte UTF-8 hoặc chưa xét nén | Tính từ byte đã mã hóa và content-code |
| Client thấy dòng `4`, `Wiki` trong body | Tự xử lý HTTP/1.1 chunked như dữ liệu ứng dụng | Để HTTP stack bỏ framing |
| Endpoint trả 415 | Media type hoặc content coding request không được hỗ trợ | Đối chiếu hợp đồng Content-Type/Content-Encoding |
| Endpoint trả 406 | Server không cung cấp representation đáp ứng yêu cầu Accept/negotiation | Điều chỉnh Accept theo API |
| Response gzip hiển thị ký tự rác | Chưa xử lý Content-Encoding đúng | Kiểm tra thư viện có tự decompress hay không |
| Bộ nhớ tăng đột biến khi nhận gzip nhỏ | Gzip giải nén ra khối dữ liệu quá lớn | Áp dụng giới hạn kích thước sau giải nén |
| Dữ liệu tiếng Việt so sánh không khớp | Khác dạng Unicode normalization | Chốt chính sách NFC hoặc cách so sánh phù hợp |
| Cache nhận nhầm bản gzip và không gzip | Thiếu/không xử lý Vary hoặc validator biến thể | Kiểm tra `Vary: Accept-Encoding` và ETag |
| HTTP/2 báo lỗi protocol khi gửi chunked | Dùng header `Transfer-Encoding: chunked` không hợp lệ ở HTTP/2 | Để HTTP/2 framing quản lý body |

### 10.1. Chọn HTTP status khi xử lý lỗi

Không có một status cố định cho mọi lỗi “encoding”. Một số lựa chọn thông dụng:

- **400 Bad Request:** byte/request sai cú pháp, JSON không parse được hoặc body không phù hợp định dạng đã công bố, tùy hợp đồng.
- **415 Unsupported Media Type:** server không hỗ trợ media type hoặc content coding của request.
- **422 Unprocessable Content:** cú pháp hợp lệ nhưng dữ liệu không đạt ràng buộc ngữ nghĩa/schema khi API chọn quy ước này.
- **406 Not Acceptable:** không có biểu diễn đáp ứng yêu cầu thương lượng nội dung của client và server không trả biểu diễn mặc định phù hợp.
- **413 Content Too Large:** nội dung request vượt giới hạn mà server cho phép.
- **500/502/503:** sự cố phía server/gateway, không nên dùng để che lỗi request có thể xác định rõ.

Client không được retry vô hạn các lỗi cố định như charset không được hỗ trợ hoặc body JSON sai. Cần trả mã lỗi ổn định và thông tin sửa lỗi không làm lộ dữ liệu nhạy cảm.

## 11. Bảo mật và độ tin cậy khi xử lý các lớp encoding

Nhiều lỗi bảo mật xuất phát từ việc **các thành phần diễn giải body khác nhau**:

1. **Không tin Content-Type như bằng chứng an toàn.** Header do bên gửi công bố; server phải kiểm tra cú pháp và schema trước khi sử dụng.
2. **Giới hạn cả kích thước nén và sau giải nén.** Một payload gzip nhỏ có thể mở rộng rất lớn (*decompression bomb*).
3. **Tránh giải mã hoặc chuẩn hóa nhiều lần ngoài kế hoạch.** Các bộ lọc bảo mật và logic ứng dụng cần thống nhất cách xử lý percent-encoding, Unicode và path.
4. **Không tự phân tích framing HTTP bằng chuỗi** khi có HTTP library chuẩn. Framing không nhất quán giữa proxy và origin có thể tạo rủi ro request smuggling.
5. **Giới hạn CPU, thời gian và tỉ lệ giải nén.** Nén/giải nén tiêu tốn tài nguyên; hệ thống cần timeout và quan sát hiệu năng.
6. **Bảo đảm quyền truy cập sau khi parse.** JSON hợp lệ và body được giải nén đúng chưa chứng minh caller có quyền thao tác tài nguyên.
7. **Không log raw token, dữ liệu nhạy cảm hoặc body lớn.** Trace nên ghi metadata phù hợp như request ID, media type, coding, kích thước và mã lỗi.
8. **Nếu xác minh chữ ký/checksum, phải thống nhất chính xác byte nào được ký.** Chuẩn hóa Unicode, thay đổi whitespace JSON, nén hoặc giải nén có thể đổi chuỗi byte.
9. **Dùng HTTPS và xác minh chứng chỉ**; không coi gzip, Base64 hoặc percent-encoding là cơ chế mã hóa bí mật.

Một thiết kế tốt phân tách rõ các lớp để mỗi lớp **giải mã đúng một lần** rồi chuyển kết quả có kiểu đến lớp tiếp theo.

## 12. Chọn định dạng và cách truyền theo nhu cầu tích hợp

| Nhu cầu | Media type/biểu diễn phù hợp | Charset/content coding | Lưu ý |
| --- | --- | --- | --- |
| Đối tượng đơn hàng có trường rõ | `application/json` | JSON UTF-8; gzip nếu thương lượng/hỗ trợ | Schema, số và định danh ổn định |
| Thông báo văn bản thuần | `text/plain; charset=utf-8` | UTF-8, có thể gzip khi đáng giá | Không tự parse JSON |
| Tải báo cáo CSV | `text/csv` theo hợp đồng | Công bố charset/định dạng CSV rõ ràng, ưu tiên UTF-8 | Separator, dấu nháy, newline, BOM, locale cần được thống nhất |
| Tệp PDF | `application/pdf` | Không giải mã cả body như UTF-8 | Dùng byte và kiểm tra tệp |
| Ảnh PNG | `image/png` | Nội dung nhị phân | Có thể đã nén nội tại; gzip thêm thường ít ích |
| Tải lên tệp kèm metadata | `multipart/form-data` | Theo từng part; boundary do media type quy định | Kiểm soát kích thước và loại tệp |
| Luồng dữ liệu dài | Media type theo payload thực | Framing HTTP/1.1 hoặc HTTP/2/3 phù hợp | Không tự đồng nhất streaming với chunked |
| Dữ liệu nhạy cảm | Theo định dạng nghiệp vụ | Có thể hạn chế cache/nén, HTTPS/TLS | Kiểm soát side-channel, xác thực, quyền |

Cần nhớ: **nội dung nghiệp vụ** và **cách truyền nội dung** có thể tiến hóa độc lập, nhưng thay đổi vẫn có thể ảnh hưởng client. Chuyển từ JSON UTF-8 không nén sang JSON UTF-8 gzip với `Content-Encoding` đúng và client hỗ trợ gzip có thể giữ nguyên schema, nhưng vẫn đòi hỏi kiểm thử thư viện, proxy và giới hạn giải nén.

## 13. Tình huống thực hành: tìm lỗi “JSON tiếng Việt bị hỏng”

Hệ thống A gửi đơn hàng sang B, sử dụng JSON. A ghi log “đã gửi `{"note":"Giao sáng"}`”, nhưng B lưu thành chuỗi sai dấu. Nhóm tích hợp cần tránh cách sửa vội như “thêm `charset=utf-8` vào mọi chỗ” khi chưa kiểm chứng byte.

### 13.1. Quy trình chẩn đoán

**Bước 1 — xác định hợp đồng:** endpoint nhận `application/json`, yêu cầu JSON UTF-8, có cho phép request `gzip` hay không?

**Bước 2 — xem metadata request:** kiểm tra `Content-Type`, `Content-Encoding`, phiên bản HTTP và thư viện gửi request. Không nhầm `Accept-Encoding` với `Content-Encoding`.

**Bước 3 — xác định byte thực:** nếu có quyền truy cập một mẫu an toàn, kiểm tra những byte đại diện chữ có dấu; ví dụ ký tự `á` UTF-8 là `C3 A1`. Không chỉ nhìn log đã được phần mềm tự decode.

**Bước 4 — xác minh thứ tự giải mã:** nếu body gzip, phải giải gzip; sau đó decode UTF-8 đúng một lần; rồi parse JSON.

**Bước 5 — kiểm tra lớp dữ liệu:** database column, driver, serializer, normalization và việc ghi/đọc log có thể đổi chuỗi sau khi JSON đã parse đúng.

**Bước 6 — kiểm thử lại bằng payload tiếng Việt/emoji và dữ liệu hợp lệ khác:** so sánh giá trị sau parse với nguồn; không chỉ kiểm tra status 200/201.

### 13.2. Một ma trận kiểm thử tối thiểu

| Trường hợp | Kiểm tra kỳ vọng |
| --- | --- |
| JSON UTF-8 với tiếng Việt | Parse đúng chuỗi, giữ nguyên ngữ nghĩa |
| JSON có escape `\\u00e1` | Parse thành giá trị ký tự tương ứng |
| JSON với byte UTF-8 lỗi | Không âm thầm tạo dữ liệu sai; xử lý theo hợp đồng |
| JSON sai cú pháp | Phản hồi lỗi rõ ràng, không coi là schema hợp lệ |
| Content-Type không hỗ trợ | 415 theo hợp đồng |
| Request gzip được hỗ trợ | Giải nén một lần, parse đúng |
| Gzip được khai báo nhưng body không gzip | Từ chối/ghi lỗi phù hợp, không tiếp tục xử lý dữ liệu sai |
| Payload nén nhỏ nhưng phình quá lớn | Chặn ở giới hạn kích thước giải nén |
| Response có `Content-Encoding: gzip` | Client thư viện xử lý đúng, không decompress hai lần |
| Cùng dữ liệu, response gzip và identity | Giá trị nghiệp vụ sau decode tương đương, validator/cache phù hợp |
| HTTP/1.1 chunked | Receiver nhận đúng body sau bỏ chunk framing |
| HTTP/2 hoặc HTTP/3 | Không phụ thuộc `Transfer-Encoding: chunked` |
| Hai dạng Unicode nhìn giống nhau | So sánh theo chính sách normalization đã công bố |
| Token thiếu hoặc không đủ quyền | Không truy cập được dữ liệu dù JSON/encoding hợp lệ |

## 14. Các ngộ nhận dễ gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “UTF-8 là một cách nén.” | UTF-8 mã hóa ký tự Unicode thành byte |
| “JSON tự nó là cơ chế truyền byte.” | JSON là định dạng dữ liệu; HTTP truyền representation được mã hóa thành byte |
| “Có `Content-Type: application/json` là body chắc chắn UTF-8 hợp lệ.” | Header chỉ là khai báo; sender phải thực sự phát JSON UTF-8 |
| “JSON phải có `charset=utf-8` mới hợp lệ.” | `application/json` không định nghĩa tham số charset; JSON trao đổi liên hệ với UTF-8 theo RFC 8259 |
| “Chữ có dấu chiếm một byte.” | UTF-8 dùng số byte biến đổi, có thể từ 1 đến 4 byte trên code point |
| “Content-Encoding gzip đổi JSON thành định dạng file gzip.” | Media type vẫn nói nội dung sau khi giải coding là JSON |
| “Accept-Encoding và Content-Encoding giống nhau.” | Một bên nêu coding có thể nhận, một bên mô tả coding đã áp dụng trên body |
| “Transfer-Encoding chunked giống nén gzip.” | Chunked là framing HTTP/1.1, không nén dữ liệu |
| “HTTP/2 cũng dùng `Transfer-Encoding: chunked`.” | HTTP/2/3 có framing riêng |
| “Content-Length bằng độ dài string trong ứng dụng.” | Nó đo byte của nội dung thông điệp trong ngữ cảnh HTTP |
| “Base64 giúp bảo mật tệp.” | Base64 không phải encryption |
| “Percent-encoding khiến token trong URL an toàn.” | URI vẫn có thể xuất hiện trong log, lịch sử hoặc analytics |
| “Nếu JSON parse được thì schema đúng.” | Parse cú pháp khác validation dữ liệu/miền |
| “Mọi trường hợp sai charset đều trả cùng một status.” | Status phụ thuộc media type, cú pháp và hợp đồng lỗi |
| “Nén nhỏ hơn luôn tốt hơn.” | Cần xét CPU, bảo mật, kích thước payload và cache |
| “Cùng chữ hiển thị thì byte giống nhau.” | Unicode normalization, escaping và charset có thể khác |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** `Content-Type: application/json` và `Content-Encoding: gzip` có nghĩa body là tệp JSON dạng text có thể parse ngay không?

**Trả lời:** Không. Body chứa byte representation đã nén gzip; phải xử lý content coding trước, rồi decode UTF-8 và parse JSON.

**Câu 2.** Chữ `á` có mã Unicode U+00E1. Vì sao `Content-Length` của body chứa chữ này không thể suy ra từ số ký tự?

**Trả lời:** Vì UTF-8 mã hóa `á` thành hai byte `C3 A1`. `Content-Length` phản ánh byte gửi đi, có thể còn thay đổi khi có gzip.

**Câu 3.** Bên nhận bị lỗi khi xử lý response HTTP/2 có `Transfer-Encoding: chunked`. Lỗi thiết kế là gì?

**Trả lời:** HTTP/2 dùng framing riêng, không dùng chunked transfer coding của HTTP/1.1. Cần để HTTP stack đúng phiên bản quản lý khung nội dung.

**Câu 4.** Client gửi `Accept-Encoding: gzip` nhưng response không có `Content-Encoding`. Có nhất thiết server làm sai không?

**Trả lời:** Không. Header request công bố khả năng/ưu tiên chấp nhận, không phải yêu cầu bắt buộc mọi response phải được nén; còn phải xem nội dung thương lượng và hợp đồng.

**Câu 5.** Một tệp PDF được gửi với `Content-Type: application/pdf`. Có nên decode toàn body bằng UTF-8 trước khi lưu?

**Trả lời:** Không. PDF là định dạng nhị phân; cần xử lý và lưu đúng byte theo hợp đồng.

**Câu 6.** Hai JSON cùng dữ liệu sau parse, nhưng một bản dùng `á`, bản còn lại dùng `\\u00e1`. Chúng có luôn cùng byte và cùng strong ETag không?

**Trả lời:** Không. Byte representation có thể khác do escape; strong ETag cần phản ánh đúng representation được chọn, không tự đồng nhất chỉ vì giá trị sau parse giống nhau.

**Câu 7.** Server chấp nhận 1 MB body gzip nhưng không giới hạn kích thước sau giải nén. Rủi ro gì?

**Trả lời:** Decompression bomb hoặc tiêu thụ tài nguyên quá mức. Cần giới hạn kích thước giải nén, thời gian, CPU và có giám sát phù hợp.

## 16. Checklist hợp đồng API về encoding và truyền tải

- [ ] **Media type** của request và response được công bố chính xác.
- [ ] Với JSON trao đổi giữa các hệ thống, serializer và parser dùng **UTF-8** theo RFC 8259.
- [ ] Với text media type khác, charset được xác định theo quy tắc riêng của media type/hợp đồng.
- [ ] Dữ liệu có dấu, emoji, escape và normalization được kiểm thử, không chỉ ASCII.
- [ ] Phân biệt **schema validation**, **parse JSON**, **decode UTF-8** và **decompress gzip**.
- [ ] `Accept`, `Accept-Encoding`, `Content-Type` và `Content-Encoding` được sử dụng đúng chiều.
- [ ] Nếu API chấp nhận **request gzip**, có giới hạn nội dung nén và giải nén.
- [ ] Nếu API gửi **response gzip/br**, client và proxy hỗ trợ, cache xử lý `Vary` phù hợp.
- [ ] `Content-Length` dựa trên byte nội dung thực, không phải số ký tự hay số phần tử.
- [ ] HTTP/1.1 framing/chunked được xử lý bởi HTTP stack, không nhầm với dữ liệu.
- [ ] HTTP/2/3 không dùng `Transfer-Encoding: chunked` của HTTP/1.1.
- [ ] File PDF/ảnh/binary không bị ép decode toàn body như văn bản UTF-8.
- [ ] Base64/percent-encoding không được coi là phương án bảo mật.
- [ ] Lỗi charset/coding/media type/schema có status và error code nhất quán.
- [ ] Dùng HTTPS, kiểm soát quyền, tránh log bí mật và giới hạn decompression bomb.
- [ ] Trước khi đổi media type, charset, content coding hoặc framing triển khai, kiểm thử **client cũ, proxy/gateway, cache và khả năng tương thích**.

## 17. Ghi nhớ

**Nội dung nghiệp vụ** là những giá trị client và server cần hiểu giống nhau. **Media type** nói nội dung được biểu diễn ở định dạng nào. **Charset/UTF-8** liên quan cách ký tự thành byte. **Content-Encoding** nói về coding của representation (như nén gzip). **Transfer-Encoding/framing** nói cách thông điệp được đóng khung để đi qua kết nối, và phụ thuộc phiên bản HTTP. **TLS** bảo vệ đường truyền; **Base64** hay percent-encoding không thay cho bảo mật.

Vì vậy, đừng chỉ nói “API gửi JSON”. Hãy thống nhất **JSON UTF-8, schema, Content-Type, các content coding hỗ trợ, cách xử lý lỗi và giới hạn vận hành**. Khi mỗi tầng có trách nhiệm rõ, bên tích hợp sẽ tránh lỗi tiếng Việt, lỗi parse, sai độ dài body, giải nén hai lần, sai cache và các rủi ro bảo mật khi hệ thống tiến hóa.

**Tài liệu tham khảo định hướng:** RFC 8259 (*The JavaScript Object Notation Data Interchange Format*); RFC 9110 (*HTTP Semantics*); RFC 9112 (*HTTP/1.1*, message framing); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 3986 (*URI Generic Syntax*); RFC 9457 (*Problem Details for HTTP APIs*); Unicode Standard (UTF-8 và normalization). Các endpoint, dữ liệu và chính sách trong bài là ví dụ học tập, không phải cấu hình mặc định của mọi API.
