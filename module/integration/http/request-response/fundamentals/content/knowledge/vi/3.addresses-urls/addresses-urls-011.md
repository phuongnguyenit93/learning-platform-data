# Chuẩn hóa URL, dấu gạch chéo cuối và phân biệt chữ hoa chữ thường

Hãy so sánh các địa chỉ sau:

~~~text
https://EXAMPLE.com:443/docs
https://example.com/docs
https://example.com/docs/
https://example.com/Docs
https://example.com/docs?sort=asc
~~~

Trong một số tình huống, chúng có thể dẫn đến nội dung trông giống nhau. Nhưng **không có quy tắc nào cho phép tùy ý đổi mọi URL thành một chuỗi duy nhất**. Scheme và hostname có quy tắc so sánh riêng; port mặc định có thể được bỏ trong những phép chuẩn hóa thích hợp; dấu **/** cuối, chữ hoa trong path và query có thể thay đổi target URI, route, cache key hoặc chữ ký request.

**Chuẩn hóa URL (URL normalization)** là quá trình đưa các cách biểu diễn về dạng thống nhất theo **những quy tắc có căn cứ**. Làm đúng giúp liên kết và request được xử lý nhất quán; làm quá mức có thể gọi sai endpoint, đổi ngữ nghĩa API hoặc tạo lỗ hổng trong việc kiểm tra quyền truy cập.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Chúng ta sẽ kết nối cú pháp URL với hành trình HTTP request-response: client phân tích URL, chọn scheme/host/port, gửi request target, server định tuyến, có thể redirect và trả status/headers/body, trong khi cache và gateway cũng có thể áp dụng các quy tắc chuẩn hóa.

Sau bài học, bạn có thể:

- Phân biệt **tương đương cú pháp**, **tương đương theo scheme** và **tương đương theo logic ứng dụng**.
- Xác định thành phần nào không phân biệt chữ hoa/chữ thường và thành phần nào **có thể** phân biệt.
- Giải thích dấu **/** cuối tác động đến target URI, API routing, thư mục/relative reference và redirect.
- Áp dụng những quy tắc chuẩn hóa hợp lý cho **scheme, host, default port, percent-encoding và dot segments**.
- Không nhầm **canonical URL**, HTTP redirect, origin và HTTP cache key.
- Dùng Java **URI**, HTTP request và công cụ kiểm tra để phát hiện normalization không nhất quán.
- Tránh lỗi bảo mật khi proxy, router và application hiểu khác nhau về chữ hoa, dấu slash và đường dẫn đã decode.

## 1. URL là một chuỗi có cấu trúc, không chỉ là đường dẫn

URL HTTP(S) thường có cấu trúc:

~~~text
scheme://authority/path?query#fragment
~~~

Ví dụ:

~~~text
https://Api.Example.com:8443/v1/Books/42/?lang=vi#overview

scheme    = https
host      = Api.Example.com
port      = 8443
path      = /v1/Books/42/
query     = lang=vi
fragment  = overview
~~~

| Thành phần | Quy tắc cần nhớ | Hệ quả |
|---|---|---|
| **Scheme** | Tên scheme không phân biệt chữ hoa/chữ thường | **HTTPS** và **https** biểu diễn cùng scheme |
| **Host dạng tên DNS** | Tên DNS được so khớp không phân biệt chữ hoa/chữ thường | **API.example.com** và **api.example.com** cùng tên DNS |
| **Port** | Có thể ghi tường minh hoặc dùng mặc định của scheme | **https://x:443** có effective port 443 |
| **Path** | Thường phân biệt chữ hoa/chữ thường trong cú pháp | **/Books** có thể khác **/books** |
| **Query** | Chuỗi do URI lưu giữ; ngữ nghĩa tham số do ứng dụng quy định | **id=A** không bắt buộc giống **id=a** |
| **Fragment** | Phần client xử lý, không nằm trong HTTP request target | **#top** và **#bottom** có cùng target HTTP nếu các phần khác giống nhau |

**Path của URL không phải mặc định là đường dẫn filesystem.** Với **/books/42**, server có thể truy vấn cơ sở dữ liệu, gọi service khác hoặc tạo response động. Không thể suy ra server dùng Linux hay Windows chỉ từ việc path có dấu slash.

### Địa chỉ giống nhau về nội dung không có nghĩa cùng URI

Hai URL:

~~~text
https://example.com/books
https://example.com/books/
~~~

có thể trả cùng HTML nếu server tự xử lý hoặc redirect, nhưng vẫn là **hai cách viết path khác nhau**. Một route framework có thể xem chúng tương đương, framework khác không. HTTP không tự buộc server trả cùng status và body.

> Nguyên tắc xuyên suốt: **Chuẩn hóa chỉ được thực hiện khi biết phép biến đổi không đổi ý nghĩa trong lớp đang xét**.

## 2. Ba mức tương đương cần phân biệt

Không phải mọi quy tắc về URL đều có cùng phạm vi.

### 2.1. Tương đương dựa trên cú pháp (syntax-based)

RFC 3986 mô tả những phép chuẩn hóa có cơ sở từ cú pháp URI, ví dụ:

- Chuẩn hóa chữ hoa/chữ thường ở các phần được phép, nhất là **scheme** và **host**.
- Chuẩn hóa biểu diễn percent escapes, như **%7e → %7E**.
- Có thể giải mã percent escape của **unreserved** characters, ví dụ **%7E → ~**, trong các phép so sánh phù hợp.
- Loại bỏ **dot segments** như **.** và **..** trong path theo thuật toán URI.

Những phép đó khác với việc tùy tiện gộp các dấu slash, đổi chữ hoa toàn path hoặc sắp xếp query.

### 2.2. Tương đương dựa trên scheme (scheme-based)

Scheme cụ thể quy định thêm một số trường hợp. Với HTTP(S):

~~~text
http://example.com:80/a
http://example.com/a

https://example.com:443/a
https://example.com/a
~~~

Mỗi cặp có **effective port** giống nhau trong HTTP hoặc HTTPS tương ứng, nên việc bỏ port mặc định có thể phù hợp trong so sánh/chuẩn hóa theo HTTP(S).

Ngược lại:

~~~text
https://example.com:8443/a
https://example.com/a
~~~

**không tương đương về cổng kết nối**: 8443 khác 443. Tương tự, **http://** và **https://** không phải cùng scheme, không phải cùng origin, ngay cả khi server redirect từ HTTP sang HTTPS.

### 2.3. Tương đương do ứng dụng quyết định (application-specific)

Một API có thể định nghĩa:

~~~text
/Books/42       -> cùng tài nguyên với /books/42
/books/42/      -> redirect tới /books/42
?tag=a&tag=b    -> cùng bộ lọc với ?tag=b&tag=a
~~~

Nhưng đây chỉ là các lựa chọn của ứng dụng. Không có phép chuẩn hóa URI tổng quát nào được phép mặc định hóa tất cả các quan hệ trên. Đặc biệt khi query chứa nhiều giá trị hoặc khi URI được ký, tự thay đổi thứ tự có thể làm request khác nghĩa.

## 3. Phân biệt chữ hoa/chữ thường theo từng thành phần

Một nhầm lẫn thường gặp: “URL có phân biệt chữ hoa không?” **Câu trả lời phải tách theo thành phần.**

### 3.1. Scheme không phân biệt chữ hoa

~~~text
HTTPS://example.com/path
https://example.com/path
~~~

Hai chuỗi dùng cùng scheme **https**, dù cách viết khác nhau. Khi serialize, thư viện thường đưa scheme về chữ thường để nhất quán.

Đừng lấy quy tắc scheme này áp dụng cho **path** hoặc query.

### 3.2. Hostname dạng tên DNS không phân biệt chữ hoa

~~~text
https://API.Example.COM/books
https://api.example.com/books
~~~

**API.Example.COM** và **api.example.com** là cùng tên DNS khi so khớp tên miền. Chuẩn hóa host về chữ thường là lựa chọn phổ biến cho URI HTTP(S).

Chú ý những trường hợp khác:

- **www.example.com** và **example.com** là **hai hostname khác nhau**. Chúng có thể trỏ cùng IP, nhưng không được tự xóa **www.**.
- Host có **dấu chấm cuối** như **example.com.** có thể có ý nghĩa DNS tương ứng với FQDN, nhưng không nên tự bỏ dấu chấm trong mọi phép so sánh URL, cookie, origin hoặc chứng chỉ.
- Host quốc tế hóa cần chính sách **IDNA** phù hợp; không dùng phép lowercase văn bản tùy tiện để thay toàn bộ quy trình chuẩn hóa tên miền.

### 3.3. Path có thể phân biệt chữ hoa

~~~text
/Users/42
/users/42
/users/42/
~~~

Đây là **ba path khác nhau về chuỗi URI**. Ứng dụng có thể cấu hình router case-insensitive hoặc redirect giữa các dạng, nhưng client không nên tự đổi:

~~~text
/Invoice/ABC123 -> /invoice/abc123
~~~

vì chữ hoa trong ID tài nguyên có thể mang ý nghĩa. Một mã sản phẩm **ABC123** không nhất thiết là cùng mã với **abc123**. Chuyển toàn path sang chữ thường có thể dẫn tới **404 Not Found**, trả dữ liệu sai hoặc làm hỏng chữ ký request.

**Quy tắc thực hành:** Chỉ chuẩn hóa chữ hoa path khi hợp đồng API, route và định danh dữ liệu **đã định nghĩa rõ** rằng phép biến đổi giữ nguyên ngữ nghĩa.

### 3.4. Query và giá trị query không có quy tắc lowercase chung

~~~text
?sort=asc
?Sort=asc
?sort=ASC
?sort=asc&tag=Java
?sort=asc&tag=java
~~~

Raw query khác nhau; server có thể:

- phân biệt **Sort** và **sort**;
- chấp nhận **asc**, **ASC** như cùng enum;
- phân biệt giá trị **Java** và **java** khi tìm kiếm chính xác;
- so sánh case-insensitive trong một bộ lọc toàn văn.

Đây là quy tắc nghiệp vụ/parser. **Không lowercase query key hoặc value trong cơ chế chuẩn hóa URL dùng chung** nếu không có hợp đồng tương ứng.

### 3.5. Percent escapes: chữ hex hoa/thường không ảnh hưởng byte

~~~text
%2f và %2F
%c3%a0 và %C3%A0
~~~

Hex digits trong một percent escape **không phân biệt hoa/thường**; cả hai cách viết mỗi cặp trên biểu diễn cùng byte tương ứng. Chuẩn hóa ký tự hex về chữ hoa thường thuận tiện khi log hoặc xây canonical form.

Nhưng:

~~~text
/a%2Fb
/a/b
~~~

**không được thay thế cho nhau chỉ vì %2F là dấu slash**. Dấu slash decoded có thể thay đổi ranh giới path segments và routing.

### 3.6. HTTP method và header không thuộc cùng quy tắc URL

Các tiêu chí khác của HTTP có quy tắc riêng:

- **HTTP method names** phân biệt chữ hoa/chữ thường theo chuẩn, ví dụ **GET** là token method chuẩn khác với **get**.
- **HTTP field names** không phân biệt chữ hoa/chữ thường, ví dụ **Content-Type** và **content-type** là cùng tên field.
- **Giá trị header** không có một phép so sánh chữ hoa chung cho tất cả; phụ thuộc định nghĩa từng field.

Đừng áp dụng cách normalize scheme/host vào cả method, headers và body của HTTP request.

## 4. Dấu gạch chéo cuối là một phần của path

So sánh:

~~~text
https://example.com/docs
https://example.com/docs/
~~~

Sự khác nhau là một ký tự **/** cuối path. Hai URL có thể cho response khác nhau:

| Trường hợp server | **/docs** | **/docs/** |
|---|---|---|
| Hai route riêng | Trả tài nguyên A | Trả tài nguyên B |
| Server quy ước slash cuối | Có thể redirect | Trả trang hoặc API |
| Server quy ước không slash cuối | Trả trang hoặc API | Có thể redirect |
| Router cho phép cả hai | Cùng nội dung hoặc logic | Cùng nội dung hoặc logic |
| Không có route tương ứng | Có thể 404 | Có thể 404 |

Không có quy tắc chung rằng dấu slash cuối “luôn chỉ là trang trí”. Các proxy, framework, static hosting và ứng dụng có thể triển khai khác nhau.

### 4.1. Dấu slash cuối ảnh hưởng resolution của URL tương đối

Đây là ví dụ quan trọng nhất:

~~~text
Base A:     https://example.com/guide
Reference:  next.html
Result:     https://example.com/next.html

Base B:     https://example.com/guide/
Reference:  next.html
Result:     https://example.com/guide/next.html
~~~

Với Base A, **guide** là phân đoạn cuối bị thay khi resolve relative reference. Với Base B, path kết thúc bằng slash, nên reference được ghép tiếp vào thư mục **/guide/**.

Một bảng để luyện:

| Base URL | Relative reference | URL sau resolve |
|---|---|---|
| https://example.com/a/b | **c** | https://example.com/a/c |
| https://example.com/a/b/ | **c** | https://example.com/a/b/c |
| https://example.com/a/b | **../c** | https://example.com/c |
| https://example.com/a/b/ | **../c** | https://example.com/a/c |
| https://example.com/a/b/ | **/c** | https://example.com/c |

**Không được coi normalize slash cuối là phép biến đổi an toàn** khi còn relative links, base URI, đường dẫn đến CSS/JS hoặc URL được đưa vào header Location.

### 4.2. Dấu slash gốc / và path rỗng

So sánh:

~~~text
https://example.com
https://example.com/
~~~

Với URL HTTP(S), path rỗng và path **/** có thể được xem là tương đương trong một số phép chuẩn hóa theo scheme; khi gửi HTTP/1.1 origin-form request, client thường gửi **/** làm request target path:

~~~http
GET / HTTP/1.1
Host: example.com
~~~

Tuy nhiên, **chuỗi URI ban đầu vẫn khác nhau**; không vì thế mà suy ra mọi parser, chữ ký tùy biến hoặc bước serialize lại đều coi hai chuỗi raw giống hệt nhau.

Đừng mở rộng quy tắc root này thành:

~~~text
/books   và /books/
~~~

vì đây là hai path không rỗng có cấu trúc khác nhau.

### 4.3. Nhiều dấu slash liên tiếp có được gộp không?

~~~text
/api//books
/api/books
~~~

Hai raw path khác nhau. Một số framework có thể gộp slash liên tiếp, nhưng RFC không cho phép mặc định coi mọi số lượng slash thô trong path là tương đương về tài nguyên.

Đặc biệt khi proxy và backend có chính sách khác nhau, “tự gộp mọi // thành /” có thể thay đổi route hoặc ảnh hưởng kiểm tra quyền.

## 5. Redirect tạo URL chính tắc khác với tự chuẩn hóa ở client

Một server có thể chọn **canonical URL** cho nội dung, ví dụ muốn mọi liên kết tài liệu có slash cuối:

~~~text
GET https://example.com/guide
      |
      v
HTTP 308 Permanent Redirect
Location: /guide/
      |
      v
GET https://example.com/guide/
~~~

Một response HTTP/1.1 minh họa:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /guide/
Content-Length: 0
~~~

**Redirect là một HTTP response**, có status code và header **Location**. Không phải trình duyệt tự động thêm slash chỉ vì chuẩn URI yêu cầu; server hoặc middleware đã quyết định hướng đi.

### 5.1. 301, 302, 303, 307 và 308 có giống nhau không?

Không.

| Mã | Tính chất chính | Lưu ý |
|---|---|---|
| **301 Moved Permanently** | Di chuyển lâu dài | Có lịch sử client có thể đổi POST thành GET |
| **302 Found** | Redirect tạm thời | Có lịch sử client có thể đổi POST thành GET |
| **303 See Other** | Chỉ tài nguyên khác để lấy kết quả, thường bằng GET | Thường dùng sau POST để chuyển đến trang kết quả |
| **307 Temporary Redirect** | Redirect tạm thời và giữ method | Không được tự đổi POST thành GET do redirect |
| **308 Permanent Redirect** | Redirect lâu dài và giữ method | Hữu ích khi cần giữ phương thức |

Chọn mã redirect phù hợp với contract, nhất là với các method có body. Không suy ra “thêm slash chỉ là đổi giao diện URL” nếu nó có thể khiến request POST bị thay đổi cách xử lý.

### 5.2. Redirect không có nghĩa hai URI bằng nhau

Nếu **/docs** redirect đến **/docs/** thì client có thể cuối cùng nhận cùng tài liệu, nhưng ban đầu nó đã yêu cầu hai URI khác nhau. Có thể có thêm round trip, response 3xx, Location, logic redirect theo method, cache policy và kết quả khác khi client không theo redirect.

Điều này đặc biệt quan trọng với API client vì không phải thư viện HTTP nào cũng tự động follow redirect trong mọi cấu hình.

### 5.3. Canonical link không đồng nghĩa HTTP redirect

Một trang HTML có thể khai báo canonical link để gợi ý địa chỉ ưu tiên cho hệ thống sử dụng metadata:

~~~html
<link rel="canonical" href="https://example.com/guide/">
~~~

Đây **không** phải HTTP 301/308 và tự nó không buộc HTTP client gửi request khác. Khi cần chuyển hướng thật, server phải trả redirect phù hợp hoặc client có logic điều hướng riêng.

## 6. Chuẩn hóa scheme, host và port: làm đúng theo HTTP(S)

### 6.1. Scheme và host thường được lowercase

~~~text
HTTPS://API.EXAMPLE.COM:443/Books
https://api.example.com:443/Books
~~~

Hai URL có cùng scheme và host theo quy tắc so sánh áp dụng cho HTTP(S). Nhưng path **/Books** phải được giữ nguyên; phép lowercase **toàn URL** là sai.

### 6.2. Chỉ bỏ default port phù hợp với scheme

| URL | Effective port | Nhận xét |
|---|---|---|
| **http://example.com/a** | 80 | Cổng mặc định HTTP |
| **http://example.com:80/a** | 80 | Có thể bỏ **:80** trong chuẩn hóa thích hợp |
| **https://example.com/a** | 443 | Cổng mặc định HTTPS |
| **https://example.com:443/a** | 443 | Có thể bỏ **:443** trong chuẩn hóa thích hợp |
| **https://example.com:8443/a** | 8443 | Không được tự bỏ |
| **http://example.com:443/a** | 443 | Không tự biến thành HTTPS |

**Cùng IP hoặc cùng port không làm hai scheme khác nhau thành một.** HTTP và HTTPS có ngữ nghĩa kết nối/bảo mật khác nhau, origin khác nhau và không tự tương đương.

### 6.3. Đổi HTTP sang HTTPS thường là chính sách redirect/nâng cấp

Ví dụ:

~~~text
http://example.com/guide
https://example.com/guide
~~~

Chúng là các URI khác scheme. Một website có thể redirect từ HTTP sang HTTPS, sử dụng HSTS hoặc quy tắc nâng cấp URL của client, nhưng không nên mô tả thao tác đó là “lowercase/normalize scheme”.

### 6.4. Hostname khác nhau dù cùng IP

~~~text
https://api.example.com/books
https://docs.example.com/books
~~~

Hai hostname có thể cùng trỏ đến một IP, nhưng origin khác nhau. Server có thể chọn virtual host dựa vào HTTP **Host** hoặc **:authority**, và HTTPS còn có bước xác minh chứng chỉ theo hostname. Không chuẩn hóa URL bằng cách thay hostname với IP rồi cho rằng hai địa chỉ tương đương.

## 7. Percent-encoding và chuẩn hóa đúng phạm vi

URI có thể chứa byte dữ liệu được biểu diễn bằng **%HH**. Ví dụ:

~~~text
/search?q=c%C3%A0%20ph%C3%AA
~~~

### 7.1. Chữ hex hoa/thường có thể thống nhất

~~~text
%2f     -> %2F
%c3%a0  -> %C3%A0
~~~

Hexadecimal digits trong percent escape không phân biệt chữ hoa/chữ thường. Chuẩn hóa sang chữ hoa là một bước biểu diễn nhất quán; nó không yêu cầu giải mã dấu phân cách.

### 7.2. Unreserved có thể giải mã trong phép chuẩn hóa URI

Nhóm unreserved gồm:

~~~text
A-Z a-z 0-9 - . _ ~
~~~

Ví dụ:

~~~text
/%7Ealice   -> /~alice
/%41pi      -> /Api
~~~

**%7E** biểu diễn dấu **~** và **%41** biểu diễn chữ **A**, đều thuộc unreserved. Nhưng chú ý: **/Api** không phải **/api**. Chuẩn hóa percent-encoding của ký tự unreserved không tự thay đổi chữ hoa/chữ thường thực của path.

Với các hệ thống ký URL, các phép chuẩn hóa byte có thể phải diễn ra **trước bước ký** và đúng theo tài liệu dịch vụ. Không thay đổi raw URI sau khi đã tính chữ ký.

### 7.3. Không tùy tiện giải mã reserved characters

~~~text
/files/a%2Fb    (slash nằm trong dữ liệu đã encoded của một segment)
/files/a/b      (slash thô phân tách segment)
~~~

Giải mã **%2F → /** có thể làm thay đổi số lượng path segments. Tương tự:

~~~text
Raw query: q=a%26b
Giá trị q sau decode đúng quy ước: a&b

Sai nếu decode cả query rồi parse lại:
q=a&b
~~~

**%26** là dữ liệu dấu ampersand trong value; **&** thô thường được ứng dụng dùng ngăn cặp query. Nếu decode toàn raw query trước khi phân tách, ranh giới dữ liệu có thể bị hiểu sai.

Không có phép chuẩn hóa URI tổng quát nào cho phép thay mọi reserved percent escape bằng ký tự thô mà vẫn giữ nguyên ngữ nghĩa.

### 7.4. Double-encoding và double-decoding

~~~text
Dữ liệu ban đầu: /
Encode lần 1:    %2F
Encode lần 2:    %252F

Decode lần 1 của %252F: %2F
Decode lần 2:           /
~~~

**%25** là percent-encoding của dấu **%**. Khi một URI đã encoded bị đưa vào một builder dự kiến nhận dữ liệu chưa encoded, nó có thể bị encode thêm. Mặt khác, có trường hợp **URI lồng bên trong query value** mà nhiều lớp encoding là chủ đích. Đừng coi mọi **%25** là lỗi.

Nguyên tắc: **mỗi lớp biểu diễn phải được decode đúng ranh giới**, không lặp lại decode cho đến khi hết ký tự phần trăm.

## 8. Dot segments: . và .. được chuẩn hóa khác slash cuối

Các path segment **.** và **..** có vai trò đặc biệt trong thuật toán URI reference resolution:

~~~text
Base:      https://example.com/docs/http/intro.html
Reference: ../urls.html
Resolved:  https://example.com/docs/urls.html
~~~

Theo quy tắc RFC 3986, loại bỏ dot segments có thể đưa:

~~~text
/a/./b/../c   -> /a/c
/a/b/../../c  -> /c
~~~

Đừng nhầm với phần mở rộng tệp:

~~~text
/docs/guide.md
~~~

**guide.md** không phải dot segment chỉ vì chứa dấu chấm.

### 8.1. Dấu slash có thể được giữ ở kết quả chuẩn hóa

~~~text
/a/b/..   -> /a/
/a/b/.    -> /a/b/
~~~

Xử lý dot segments cần theo thuật toán chuẩn; không được thực hiện bằng thao tác xóa mọi dấu **.** hoặc **..** trong chuỗi. Nó còn phải bảo toàn cấu trúc path phù hợp, bao gồm dấu slash cuối khi cần.

### 8.2. Encoded dot và dấu slash cần đặc biệt thận trọng

Các path có thể chứa:

~~~text
/public/a/../b
/public/a/%2E%2E/b
/public/a%2Fb
~~~

Việc decode, normalize và chọn route theo thứ tự khác nhau có thể tạo target khác nhau giữa proxy, gateway, framework và ứng dụng. **Không nên coi encoded dot segments chỉ là văn bản vô hại**, cũng không tự giải mã chúng nhiều lần.

Khi kiểm tra an ninh, cần xác định **đích thực sự sau các bước parse/normalize được phép**, thay vì kiểm tra một chuỗi raw rồi giao cho tầng khác giải mã theo quy tắc không đồng nhất.

### 8.3. Unicode normalization là một khái niệm khác

Unicode có thể biểu diễn một số văn bản hiển thị giống nhau bằng các dãy code point khác nhau, ví dụ **é** dựng sẵn so với **e** kết hợp dấu sắc. **NFC/NFD** xử lý chuẩn hóa văn bản Unicode; đó **không phải** thuật toán xử lý slash/dot segments của URI.

Không tự áp NFC mọi path hoặc query trong API đã ký request, vì raw percent-encoded bytes và chữ ký có thể thay đổi. Nếu ứng dụng cần so sánh tên tài nguyên Unicode theo một dạng chuẩn, hãy quy định nhất quán ở client và server.

## 9. Query: đừng tự sắp xếp, lowercase hoặc bỏ tham số

Xét:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

Nếu API dùng tập hợp tag theo logic **OR** và không quan tâm thứ tự, hai request có thể trả cùng dữ liệu. Nhưng điều đó không tự làm hai chuỗi URI tương đương trong mọi phép so sánh.

| Phép biến đổi | Có luôn giữ nguyên ngữ nghĩa không? | Lý do |
|---|---|---|
| **?Sort=asc → ?sort=asc** | Không | Tên tham số có thể phân biệt hoa/thường |
| **?q=Java → ?q=java** | Không | Tìm kiếm có thể phân biệt kiểu chữ |
| Đổi thứ tự **tag=a&tag=b** | Không | Thứ tự có thể quan trọng |
| Bỏ một giá trị trùng **tag=a&tag=a** | Không | Một API có thể giữ số lần xuất hiện |
| **?q= → bỏ q** | Không | Missing và empty có thể khác |
| **?debug → ?debug=** | Không mặc định | Bare key và value rỗng có thể có nghĩa khác |
| **%2B → +** trong query value | Không | Form decoder có thể hiểu **+** là dấu cách |

Query là thành phần của **target URI**, không phải phần trang trí. Với cùng path:

~~~text
/books?page=1
/books?page=2
~~~

server có thể trả hai trang dữ liệu khác nhau, với các cache entry khác nhau. Một bộ normalize dùng chung không nên bỏ query chỉ vì “route vẫn là /books”.

### Query rỗng và không có query

~~~text
https://example.com/books
https://example.com/books?
~~~

Một URL không có query, URL còn lại có **query rỗng**. Ứng dụng có thể trả cùng response, nhưng hai chuỗi URI không giống nhau và chữ ký/canonicalization cần tuân theo quy tắc cụ thể.

### Fragment không thuộc HTTP request target

~~~text
https://example.com/books#intro
https://example.com/books#examples
~~~

Đối với HTTP request lấy tài nguyên chính, hai URL có target URI không mang fragment:

~~~http
GET /books HTTP/1.1
Host: example.com
~~~

Fragment có thể ảnh hưởng điều hướng phía trình duyệt, nhưng không được client tự động đưa vào request target. Do đó, HTTP cache không cần phân biệt response theo fragment của URL gốc. Tuy nhiên, JavaScript có thể chủ động thực hiện những request API khác khi fragment thay đổi.

## 10. Chuẩn hóa URL liên quan thế nào đến origin?

Trong mô hình web, origin của URL HTTP(S) được xác định dựa trên:

~~~text
(scheme, hostname, effective port)
~~~

Ví dụ:

| URL | Origin | Quan hệ |
|---|---|---|
| https://EXAMPLE.com/a | (https, example.com, 443) | Origin A |
| https://example.com:443/b | (https, example.com, 443) | Cùng origin A |
| https://example.com:8443/a | (https, example.com, 8443) | Khác origin A |
| http://example.com/a | (http, example.com, 80) | Khác origin A |
| https://www.example.com/a | (https, www.example.com, 443) | Khác origin A |

**Cùng origin không có nghĩa cùng tài nguyên.** Hai URL **/a** và **/b** có thể cùng origin nhưng target URI khác. Ngược lại, cùng IP không đủ để xác định cùng origin nếu host hoặc port/scheme khác.

Các chính sách như CORS, cookie hoặc mixed content liên quan đến những quy tắc riêng, không thể suy ra chỉ từ việc hai response nhìn giống nhau. Normalization phải giữ ranh giới bảo mật của URL, nhất là scheme, hostname và port.

## 11. URL chuẩn hóa được gửi trong HTTP request-response như thế nào?

Giả sử client nhận URL:

~~~text
HTTPS://API.EXAMPLE.COM:443/v1/Books/42/?lang=vi#details
~~~

Client có thể chuẩn hóa cách viết scheme/host và xử lý default port trong đối tượng URL. Nhưng **path chữ hoa** và **slash cuối** không được tự biến đổi nếu không có chính sách tương ứng.

HTTP/1.1 request trực tiếp origin server có thể là:

~~~http
GET /v1/Books/42/?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Nếu client giữ port mặc định tường minh trong authority, header **Host** có thể thể hiện **api.example.com:443** tùy cách serialize phù hợp. Ví dụ trên giả định client đã bỏ default port. Fragment **#details** không xuất hiện trong request target.

Trong HTTP/2:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/Books/42/?lang=vi
accept: application/json
~~~

HTTP/3 dùng ngữ nghĩa pseudo-header tương tự. **Không phải vì HTTP/2 hay HTTP/3 hiện đại mà server phải coi /Books và /books là tương đương.**

### Status code cho biết điều gì?

| Kết quả | Cách diễn giải |
|---|---|
| **200 OK** | Server đã cung cấp response thành công cho target đã xử lý |
| **301/308** | Server có thể đang chuyển sang canonical URL lâu dài |
| **302/307** | Server có thể đang redirect tạm thời |
| **404 Not Found** | Server hoặc gateway không tìm thấy tài nguyên/route theo xử lý thực tế |
| **400 Bad Request** | Request hoặc URI bị từ chối theo cú pháp/validation/chính sách |
| **421 Misdirected Request** | Server không thể hoặc không muốn phục vụ request cho target authority qua kết nối hiện tại trong tình huống tương ứng |

**Không có một mã status riêng có nghĩa “thiếu dấu slash cuối”.** Server có thể redirect, trả 404 hoặc xử lý trực tiếp. Cần xem **Location**, **Content-Type**, **Cache-Control**, response body và log.

## 12. Java: parse, normalize, resolve và so sánh URI

**java.net.URI** cung cấp công cụ phân tích và thao tác URI, nhưng **URI.normalize() không phải một trình chuẩn hóa HTTP đầy đủ cho mọi nhu cầu**.

### 12.1. Phân biệt các thành phần và chữ hoa

~~~java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "HTTPS://API.Example.COM:443/v1/Books/42/?lang=VI#details"
        );

        System.out.println("Scheme: " + uri.getScheme());
        System.out.println("Host: " + uri.getHost());
        System.out.println("Port: " + uri.getPort());
        System.out.println("Raw path: " + uri.getRawPath());
        System.out.println("Raw query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getRawFragment());
    }
}
~~~

Đầu ra về nội dung:

~~~text
Scheme: HTTPS
Host: API.Example.COM
Port: 443
Raw path: /v1/Books/42/
Raw query: lang=VI
Fragment: details
~~~

**getScheme()** và **getHost()** trả các thành phần của URI theo cách parse; đừng suy rằng chúng luôn được lowercase trong bộ nhớ. **getRawPath()** giữ đúng chữ hoa của path. **getRawQuery()** giữ raw query, chưa biến thành một map key/value.

### 12.2. URI.normalize() xử lý dot segments, không tự chuẩn hóa toàn HTTP URL

~~~java
import java.net.URI;

public class DotSegmentDemo {
    public static void main(String[] args) {
        URI original = URI.create(
            "https://EXAMPLE.com/a/./b/../c?Sort=ASC"
        );

        URI normalized = original.normalize();

        System.out.println(original);
        // https://EXAMPLE.com/a/./b/../c?Sort=ASC

        System.out.println(normalized);
        // https://EXAMPLE.com/a/c?Sort=ASC
    }
}
~~~

Phương thức **normalize()** của Java URI loại bỏ những thành phần path **.** và **..** theo quy tắc của lớp URI. Nó **không** có nghĩa “lowercase path và query, bỏ default port, merge mọi slash và chọn canonical URL của server”. Cần đặc biệt cẩn trọng khi URI đã được ký hoặc khi thư viện/server có chính sách URL khác.

### 12.3. URI.equals không phải phép thử hai URL trả cùng response

~~~java
import java.net.URI;

public class UriComparisonDemo {
    public static void main(String[] args) {
        URI a = URI.create("https://EXAMPLE.com/docs");
        URI b = URI.create("https://example.com/docs");
        URI c = URI.create("https://example.com/Docs");
        URI d = URI.create("https://example.com/docs/");

        System.out.println(a.equals(b));
        // true: host được so sánh không phân biệt chữ hoa

        System.out.println(b.equals(c));
        // false: path khác chữ hoa

        System.out.println(b.equals(d));
        // false: khác dấu slash cuối
    }
}
~~~

**URI.equals()** theo quy tắc của Java URI có xử lý một số khác biệt cú pháp như chữ hoa của scheme/host và hex digits của percent escapes, nhưng không phải một phép gọi HTTP để hỏi server liệu các URL có cùng tài nguyên hay không. Cũng không nên xem **URI.equals()** là một canonicalizer đầy đủ theo mọi quy tắc HTTP(S).

### 12.4. Dấu slash cuối khi dùng URI.resolve()

~~~java
import java.net.URI;

public class BaseUriDemo {
    public static void main(String[] args) {
        URI baseA = URI.create("https://api.example.com/v1");
        URI baseB = URI.create("https://api.example.com/v1/");

        System.out.println(baseA.resolve("books/42"));
        // https://api.example.com/books/42

        System.out.println(baseB.resolve("books/42"));
        // https://api.example.com/v1/books/42
    }
}
~~~

**URI.resolve()** là phép xử lý cú pháp relative reference, không hỏi server xem **/v1** là directory, API version hay resource. Vì vậy, khi cấu hình base URL cho HTTP client, dấu slash cuối cần được thiết kế có chủ đích.

### 12.5. Tính effective port nhưng không làm sai URI

~~~java
import java.net.URI;

public class EffectivePortDemo {
    static int effectivePort(URI uri) {
        if (uri.getPort() != -1) {
            return uri.getPort();
        }

        String scheme = uri.getScheme();
        if ("https".equalsIgnoreCase(scheme)) {
            return 443;
        }
        if ("http".equalsIgnoreCase(scheme)) {
            return 80;
        }

        throw new IllegalArgumentException("Unsupported scheme");
    }

    public static void main(String[] args) {
        URI a = URI.create("https://example.com/docs");
        URI b = URI.create("https://example.com:443/docs");

        System.out.println(a.getPort());       // -1
        System.out.println(effectivePort(a));   // 443
        System.out.println(effectivePort(b));   // 443
    }
}
~~~

**getPort() trả -1** khi port không được ghi tường minh, không có nghĩa HTTPS kết nối tới port -1. Effective port là phần của quy tắc scheme/client. Ví dụ chỉ hỗ trợ **http** và **https**, không tự suy port mặc định cho scheme khác.

### 12.6. HttpClient và redirect

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class RedirectInspectionDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/docs")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        response.headers()
            .firstValue("Location")
            .ifPresent(System.out::println);
    }
}
~~~

Đây là code minh họa cho một **HTTP request thực tế** nếu chạy trong môi trường có mạng. URL **example.com** không được giả định sẽ redirect ở path **/docs**. Cấu hình **Redirect.NEVER** giúp quan sát response 3xx và Location nếu có, thay vì tự động đi theo; không nên khẳng định sẽ nhận status cụ thể từ endpoint minh họa.

Nếu mục tiêu là kiểm tra **trailing slash**, hãy thử **/docs** và **/docs/** trong **API của chính bạn**, đồng thời quan sát request URI, response status và Location.

## 13. Trình duyệt JavaScript: URL object có thể canonicalize biểu diễn

Ví dụ sử dụng WHATWG URL API:

~~~javascript
const url = new URL("HTTPS://EXAMPLE.COM:443/a/../Docs?Sort=ASC");

console.log(url.href);
// https://example.com/Docs?Sort=ASC

console.log(url.origin);
// https://example.com

console.log(url.pathname);
// /Docs

console.log(url.search);
// ?Sort=ASC
~~~

URL parser của browser có thể lower-case scheme/host, bỏ default port và xử lý dot segments. Nhưng path **/Docs** và query **Sort=ASC** vẫn giữ ý nghĩa chữ hoa của chúng, không tự trở thành **/docs?sort=asc**.

### Không để serialization làm hỏng chữ ký

~~~javascript
const url = new URL("https://example.com/search?b=2&a=1");

url.searchParams.sort();
console.log(url.search);
// ?a=1&b=2
~~~

Thao tác sắp xếp có thể hữu ích khi API quy định canonical query rõ ràng. Nhưng **không được mặc định** việc sort giữ nguyên nghĩa và chữ ký của mọi API. URLSearchParams còn có thể serialize dấu cách và những ký tự khác theo quy tắc form encoding, tạo raw query mới.

Nếu bạn đang tạo URL đã ký, hãy tuân theo chính xác quy tắc canonicalization của dịch vụ **trước khi ký và trước khi gửi**, không thay encoder hoặc sort sau đó.

## 14. Cache, redirect và canonicalization có thể ảnh hưởng nhau

HTTP cache thường dùng **method và target URI** làm phần cốt lõi của khóa tra cứu, cùng các điều kiện khác như **Vary** để chọn biến thể.

~~~text
GET /books
GET /books/
GET /Books
GET /books?page=2
~~~

Không có cơ sở tổng quát để gộp bốn target URI trên thành một cache entry. Backend có thể xem một số dạng tương đương, nhưng cache hoặc CDN cần **quy tắc chuẩn hóa phù hợp đúng với ngữ nghĩa backend**.

### 14.1. Redirect có thể được cache theo điều kiện HTTP

Một response 301/308 có thể được cache theo các quy tắc HTTP phù hợp. Khi thay đổi chiến lược canonical path (ví dụ đổi **/docs → /docs/**), những redirect đã được cache có thể ảnh hưởng đến quá trình kiểm thử hoặc triển khai.

Vì vậy, ngoài kiểm tra HTTP 200 cuối cùng, hãy quan sát **chuỗi redirect** và header **Cache-Control** của từng response, nhất là khi đổi canonical scheme/host/slash.

### 14.2. Cache và backend cần đồng thuận về chữ hoa

Ví dụ backend thực sự phân biệt:

~~~text
/Products/ABC   -> tài nguyên A
/products/abc   -> tài nguyên B
~~~

Nếu CDN lower-case path làm cache key trong khi origin còn phân biệt, cache có thể trả response của tài nguyên không đúng. Ngược lại, khi backend cố tình xem path case-insensitive, việc không chuẩn hóa có thể tạo cache entry trùng công dụng.

**Sự tương thích giữa normalization của cache và semantics của origin mới là yếu tố quyết định**, không phải quy tắc “càng lowercase càng tốt”.

### 14.3. URL và Content-Location không đồng nhất với redirect

HTTP **Location** trong response 3xx chỉ URI reference dùng cho chuyển hướng. **Content-Location**, nếu có, mô tả URI liên hệ đến representation theo ngữ nghĩa HTTP; không mặc định là lệnh client phải điều hướng đến nó.

Tương tự, **canonical link** trong HTML là metadata, không có tác dụng giống một response 301/308.

### 14.4. Cẩn thận với URL ký sẵn

Các dịch vụ có URL mang chữ ký hoặc canonical request có thể phụ thuộc:

- Scheme/host theo cách xây canonical target.
- Raw path, dấu slash cuối và percent-encoding.
- Số lần xuất hiện/thứ tự query parameters.
- Cách xử lý default port, query rỗng hoặc fragment.
- Các header được đưa vào chữ ký.

Không nên tự normalize URI **sau khi ký**, vì server có thể xác minh trên biểu diễn khác. Quy tắc chuẩn hóa phải đến từ tài liệu dịch vụ và được áp dụng nhất quán ở tất cả các thành phần.

## 15. Bảo mật: normalizer khác nhau có thể tạo lỗ hổng

Một hệ thống thực tế thường có chuỗi:

~~~text
Client
  |
  v
CDN / Reverse proxy
  |
  v
API gateway
  |
  v
Router / Framework
  |
  v
Ứng dụng / File server
~~~

Nếu mỗi tầng dùng một cách chuẩn hóa path khác nhau, cùng raw URL có thể được hiểu là hai tài nguyên khác nhau.

### 15.1. Rủi ro khi kiểm tra quyền trên path chưa canonicalize

Ví dụ minh họa:

~~~text
Raw path:             /public/../admin
Sau dot-segments:     /admin
~~~

Trong trường hợp thực tế, chính sách truy cập phải được áp dụng trên **đường dẫn đích mà ứng dụng cuối thực sự xử lý**, không chỉ trên tiền tố **/public/** trong raw path. Một kiểm tra kiểu “raw string startsWith('/public/')” không đủ để đảm bảo request luôn đi tới vùng tài nguyên public.

Tương tự, encoded slash và encoded dot segments có thể bị decode ở nhiều lớp với thứ tự khác nhau. Cần xác định rõ normalization, routing và authorization liên quan nhau ra sao.

### 15.2. Case-insensitive gateway vs case-sensitive backend

Giả sử gateway chặn route **/admin** nhưng backend có luật ánh xạ path case-insensitive. Nếu một lớp kiểm tra chữ hoa khác lớp xử lý thật, chính sách bảo mật có thể không còn bảo vệ đúng tài nguyên.

Đây là lý do cần **thống nhất luật route/canonicalization ở chỗ kiểm tra quyền và chỗ xử lý request**. Không dùng lowercase như một phép sửa tạm mà chưa xem xét cả chuỗi.

### 15.3. Encoded slash và double decoding

~~~text
Raw:             /files/a%2Fb
Sau decode:      /files/a/b

Raw:             /files/a%252Fb
Sau decode 1:    /files/a%2Fb
Sau decode 2:    /files/a/b
~~~

Nếu gateway kiểm tra raw path còn framework decode sâu hơn, các tầng có thể không đồng ý về ranh giới segment. **Không decode cho đến khi hết %**; mỗi lớp dữ liệu phải được giải mã đúng một lần ở ranh giới đã xác định.

### 15.4. URL do người dùng cung cấp: tránh so sánh chuỗi đơn giản

Một backend nhận URL rồi tải tài nguyên cần kiểm tra scheme, authority, host, port, IP đích và redirect theo chính sách. Chỉ kiểm tra raw string có chứa một hostname đáng tin là không đủ.

Ví dụ URI có thể chứa userinfo:

~~~text
https://trusted.example@other.example/path
~~~

Hostname đích là **other.example**, không phải **trusted.example**. Cần parse và normalize theo quy tắc phù hợp trước khi đưa ra quyết định tin cậy, đồng thời ngăn redirect sang endpoint ngoài chính sách.

### 15.5. URL cũng có thể mang thông tin bí mật

Percent-encoding không che giấu token. Path và query đều có thể xuất hiện trong log, lịch sử browser hoặc telemetry. Đổi chữ hoa, dấu slash hoặc percent-encoding không phải biện pháp bảo mật cho dữ liệu nhạy cảm. Hãy dùng HTTPS và cơ chế xác thực được thiết kế đúng, kèm chính sách log phù hợp.

**Kết luận bảo mật:** Các lớp reverse proxy, gateway, cache, router và authorization cần cùng một cách hiểu **đích request đã parse/normalized**. Khác biệt giữa chúng là rủi ro lớn hơn việc URL trông không đồng nhất.

## 16. Quy trình debug một URL có vẻ “giống nhau” nhưng trả kết quả khác

Khi gặp response **404**, vòng redirect, sai bộ lọc hoặc lỗi chữ ký, đừng vội thêm slash hay lowercase toàn URL. Hãy phân tích có hệ thống.

### Bước 1 — Ghi rõ URL gốc và URI cuối cùng client gửi

~~~text
Người dùng nhập: HTTPS://API.EXAMPLE.COM:443/Docs/?Page=2
URI sau parse:   https://api.example.com/Docs/?Page=2
~~~

Sự khác biệt giữa chuỗi hiển thị và chuỗi serialize có thể là kết quả của URL parser. Kiểm tra rõ path **/Docs/** và query **Page=2** có giữ đúng case và slash cuối không.

### Bước 2 — Tách các thành phần, không biến đổi tất cả cùng lúc

Đối chiếu lần lượt:

1. **Scheme:** http hay https? Viết hoa hay viết thường?
2. **Authority:** hostname, userinfo nếu có, port tường minh, effective port.
3. **Raw path:** dấu slash cuối, slash liên tiếp, chữ hoa, dot segments, percent-encoding.
4. **Raw query:** tên tham số, thứ tự, duplicate keys, bare/empty, percent escapes.
5. **Fragment:** không tham gia HTTP request target, nhưng có thể ảnh hưởng logic client.

### Bước 3 — Kiểm tra request target thực tế

Sử dụng log HTTP đã được làm sạch dữ liệu nhạy cảm hoặc chế độ verbose của công cụ:

~~~bash
curl -v 'https://example.com/docs'
curl -v 'https://example.com/docs/'
curl -v 'https://example.com/Docs'
~~~

Công cụ sẽ hiển thị thông tin kết nối và một số thông tin HTTP. Kết quả từ **example.com** không đại diện cho API của bạn; muốn xác định routing thực, phải chạy trên hệ thống có quyền kiểm tra.

**Không dùng ping hoặc DNS lookup để chứng minh hai URL path trả cùng response.** DNS phân giải hostname thành địa chỉ, không phân tích path hoặc query của HTTP request.

### Bước 4 — Kiểm tra redirect từng bước

~~~bash
curl -I 'https://example.com/docs'
curl -L -v 'https://example.com/docs'
~~~

**-I** yêu cầu lấy headers bằng HEAD theo cách curl hoạt động; điều đó có thể khác response của GET nếu server xử lý HEAD và GET khác nhau. **-L** cho phép curl theo redirect theo chính sách của công cụ. Khi kiểm tra API có method không phải GET, hãy hiểu rõ cách client xử lý 301/302/303/307/308.

Quan sát status và header **Location** tại từng bước. Phân biệt redirect **/docs → /docs/** với xử lý nội dung trực tiếp tại **/docs**.

### Bước 5 — Kiểm tra server/router và các tầng trung gian

Các câu hỏi nên đặt:

- Reverse proxy có tự normalize **//**, encoded slash, dot segments hoặc path case không?
- Framework có **strict trailing slash** hoặc tự redirect theo quy ước của router không?
- Route **/v1/Books/{id}** có tồn tại và khác **/v1/books/{id}** không?
- Có static file server, SPA fallback hoặc rewrite path nào can thiệp không?
- Authorization kiểm tra URI ở dạng nào so với route thực sự được handler xử lý?
- Cache key có phân biệt case/slash/query đúng theo backend không?

Nếu cùng URL gây khác kết quả giữa các môi trường, cần so sánh **cấu hình từng tầng**, không chỉ source code handler.

### Bước 6 — Kiểm tra response và chính sách dữ liệu

| Quan sát | Điều cần kiểm tra |
|---|---|
| **301/308** kèm Location | Canonical redirect, policy method và cache |
| **302/307** kèm Location | Redirect tạm thời, path/query mới |
| **200 OK** nhưng body khác | Route, query, representation, negotiation, quyền |
| **404 Not Found** chỉ khi thay case/slash | Router, static host, identifier hoặc canonicalization |
| **403 Forbidden** chỉ ở một dạng viết | Kiểm tra quyền và normalization giữa gateway/backend |
| API ký request báo lỗi | Raw path/query đã bị canonicalize sai hoặc sau bước ký |
| Cache/CDN trả nội dung không phù hợp | Cache key, Vary, URL normalization, invalidation |

Trình tự trên giúp định vị lỗi là do **tạo URL**, **phân giải URI**, **HTTP redirect**, **server routing**, **HTTP cache** hay **logic ứng dụng**, thay vì sửa URL bằng thao tác chuỗi không có căn cứ.

## 17. Bài tập tự kiểm tra có đáp án

### Bài 1 — Scheme và host

Hai URL:

~~~text
HTTPS://API.EXAMPLE.COM/books
https://api.example.com/books
~~~

có cùng scheme và hostname theo quy tắc HTTP(S) không?

**Đáp án:** **Có.** Scheme và tên DNS hostname không phân biệt chữ hoa/chữ thường. Phần path trong ví dụ giống nhau.

### Bài 2 — Case của path

So sánh:

~~~text
https://example.com/Books/42
https://example.com/books/42
~~~

Có thể khẳng định chúng luôn trả cùng tài nguyên không?

**Đáp án:** **Không.** Path có thể phân biệt chữ hoa/chữ thường; ứng dụng tự quyết định có hỗ trợ alias hoặc redirect giữa hai path hay không.

### Bài 3 — Case của query

**?Sort=ASC** và **?sort=asc** có mặc định tương đương không?

**Đáp án:** **Không.** Cả tên key lẫn value đều có thể được ứng dụng xử lý theo cách phân biệt chữ hoa/chữ thường.

### Bài 4 — Default port

**https://example.com:443/a** và **https://example.com/a** có effective port khác nhau không?

**Đáp án:** **Không.** Cả hai sử dụng effective port **443** theo HTTPS. Bỏ **:443** là phép chuẩn hóa có cơ sở khi so sánh HTTP(S) URI phù hợp.

### Bài 5 — Non-default port

**https://example.com:8443/a** có mặc nhiên tương đương với **https://example.com/a** không?

**Đáp án:** **Không.** Effective port lần lượt là 8443 và 443. Có thể là hai service hoặc hai origin khác nhau.

### Bài 6 — HTTP so với HTTPS

Nếu **http://example.com/a** redirect sang **https://example.com/a**, hai URL có cùng origin không?

**Đáp án:** **Không.** Chúng khác scheme và effective port; redirect là hành vi của server/client, không làm hai origin trở thành một.

### Bài 7 — Dấu slash cuối

**/docs** và **/docs/** có bắt buộc phải trả cùng status/body không?

**Đáp án:** **Không.** Server có thể có hai route, redirect một dạng sang dạng kia, chấp nhận cả hai hoặc trả 404 cho một dạng.

### Bài 8 — Relative reference theo base

Với reference **next.html**, hãy resolve theo:

~~~text
A. https://example.com/guide
B. https://example.com/guide/
~~~

**Đáp án:** A → **https://example.com/next.html**; B → **https://example.com/guide/next.html**. Dấu slash cuối làm thay đổi thư mục base.

### Bài 9 — Path rỗng và root

Với HTTP(S), **https://example.com** và **https://example.com/** có thể gửi GET origin-form với request target path nào?

**Đáp án:** Thông thường đều gửi path **/**. Nhưng chuỗi URI ban đầu khác nhau và không thể suy rằng các thành phần khác của URL cũng được phép bỏ slash tùy ý.

### Bài 10 — Nhiều slash

**/api//books** và **/api/books** luôn có cùng route không?

**Đáp án:** **Không.** Chuỗi path khác nhau; proxy/framework có thể gộp hoặc giữ nguyên slash theo cấu hình riêng.

### Bài 11 — Percent hex

**%2f** và **%2F** có biểu diễn cùng byte không? Từ đó có thể tự thay **%2F** bằng dấu slash thô không?

**Đáp án:** **Cùng byte**, nhưng **không được tự thay bằng dấu /** vì slash thô có thể đổi ranh giới path segments và ngữ nghĩa định tuyến.

### Bài 12 — Unreserved normalization

Chuẩn hóa **/%7Ealice** thành **/~alice** có cơ sở trong RFC 3986 không?

**Đáp án:** **Có**, vì **~** là unreserved. Tuy nhiên hệ thống ký request cần tuân theo chính sách canonicalization của dịch vụ, không thay đổi raw URI sau khi ký.

### Bài 13 — Chữ A và a trong path

**/%41pi** có thể được chuẩn hóa thành **/Api**. Có thể tiếp tục thành **/api** chỉ nhờ quy tắc unreserved không?

**Đáp án:** **Không.** Percent escape **%41** biểu diễn chữ **A**, không phải chữ thường **a**.

### Bài 14 — Dot segments

Sau khi xử lý dot segments theo cú pháp URI, path **/a/./b/../c** thành gì?

**Đáp án:** **/a/c**. Thành phần **.** và **b/..** được loại bỏ theo thuật toán URI.

### Bài 15 — Dấu slash trong encoded path

Có thể chắc chắn **/files/a%2Fb** và **/files/a/b** được mọi server định tuyến giống nhau không?

**Đáp án:** **Không.** Raw path khác nhau; một số tầng giữ, decode hoặc từ chối encoded slash. Phải kiểm tra quy tắc của proxy/router và ứng dụng.

### Bài 16 — Query order

**?tag=a&tag=b** và **?tag=b&tag=a** có bắt buộc tương đương không?

**Đáp án:** **Không.** Thứ tự có thể có ý nghĩa với ứng dụng, parser, cache key hoặc chữ ký.

### Bài 17 — Fragment

Hai URL **https://example.com/docs#one** và **https://example.com/docs#two** có gửi fragment trong request target HTTP thông thường không?

**Đáp án:** **Không.** Fragment được client xử lý; request target của GET tới tài nguyên chính có thể đều là **/docs**.

### Bài 18 — Redirect và slash

Server trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /docs/
Content-Length: 0
~~~

Mã 308 có ý nghĩa gì khi client theo redirect?

**Đáp án:** **308** biểu thị redirect lâu dài và yêu cầu giữ method khi client theo chuyển hướng, thay vì tự đổi POST thành GET như một số hành vi lịch sử của 301/302.

### Bài 19 — Canonical link

Một HTML document chứa **rel="canonical"** trỏ tới **/docs/**. Điều đó có tự tạo HTTP 308 không?

**Đáp án:** **Không.** Canonical link là metadata; HTTP redirect phải được thể hiện bằng response với status và Location hoặc logic điều hướng khác.

### Bài 20 — Java URI.normalize

Đoạn code Java:

~~~java
URI uri = URI.create(
    "https://example.com/a/./b/../c"
);
System.out.println(uri.normalize());
~~~

Kết quả path là gì? Nó có lowercase toàn URL không?

**Đáp án:** Path trở thành **/a/c**. **URI.normalize()** không phải công cụ lowercase toàn URL; nó không làm query/path tùy ý mất chữ hoa.

### Bài 21 — Quy tắc cache

Một CDN tự lower-case path của cache key, nhưng origin phân biệt **/Products/ABC** và **/products/abc**. Có an toàn không?

**Đáp án:** **Không nhất thiết.** Cache có thể gộp hai target mà origin coi là hai tài nguyên. Cần thống nhất normalization của cache với semantics của origin.

### Bài 22 — Rủi ro của prefix check

Một middleware chỉ kiểm tra raw path bắt đầu bằng **/public/**. Vì sao điều đó chưa đủ nếu tầng khác sau đó resolve **..**?

**Đáp án:** Raw path **/public/../admin** có prefix **/public/** nhưng chuẩn hóa dot segments dẫn đến **/admin**. Kiểm tra quyền phải thực hiện trên đích mà ứng dụng cuối thực sự xử lý.

### Bài 23 — URI có port nhưng vẫn cùng hostname

**https://api.example.com:443/books** và **https://api.example.com:8443/books** có cùng origin không?

**Đáp án:** **Không.** Effective port khác nhau: 443 so với 8443.

### Bài 24 — So sánh sau normalize

Một API chấp nhận cả **/books** và **/books/**, trả cùng JSON. Có thể từ đó kết luận mọi API đều cho phép tự xóa slash cuối không?

**Đáp án:** **Không.** Đây là lựa chọn của API cụ thể. Với API khác, slash cuối có thể ảnh hưởng route, redirect, relative resolution và chữ ký.

## 18. Tổng kết

**Chuẩn hóa URL** không phải thao tác “xóa hết khác biệt nhìn thấy”. Cần phân biệt rõ **những quy tắc chung của cú pháp URI** và **những quy ước do HTTP(S), browser hoặc ứng dụng quyết định**.

| Có cơ sở chuẩn hóa chung/trong ngữ cảnh thích hợp | Không được tự giả định tương đương |
|---|---|
| Lowercase **scheme** | Lowercase **toàn path/query** |
| Lowercase **DNS hostname** theo quy tắc phù hợp | Xóa **www.** hoặc đổi hostname sang IP |
| Đồng nhất chữ hex **%2f/%2F** | Decode **%2F** thành slash thô trong path |
| Decode percent escapes của **unreserved** khi thích hợp | Decode tất cả reserved characters |
| Loại dot segments theo thuật toán URI | Gộp tất cả slash liên tiếp |
| Bỏ cổng HTTP(S) mặc định khi phù hợp | Bỏ non-default port |
| Chuẩn hóa path rỗng/root theo quy tắc HTTP(S) thích hợp | Tự bỏ/thêm slash cuối ở mọi path |

Một sơ đồ ghi nhớ:

~~~text
URL người dùng / URI reference
            |
            v
Parse thành scheme, authority, path, query, fragment
            |
            v
Áp dụng đúng quy tắc normalization của lớp liên quan
            |
            v
Xác định target URI HTTP (không chứa fragment)
            |
            v
Kết nối -> TLS nếu HTTPS -> Gửi method/target/headers/body
            |
            v
Server/gateway route -> Response status/headers/body
                         |
                         +-> Có thể redirect bằng Location
                         +-> Có thể cache theo HTTP semantics
~~~

**Ba nguyên tắc thực hành:**

1. **Giữ nguyên những phần có thể mang ý nghĩa tài nguyên:** case của path, slash cuối, raw query, thứ tự/giá trị tham số, reserved percent escapes. Chỉ đổi khi có quy tắc cụ thể và đã kiểm chứng.
2. **Không đánh đồng URL canonical, same-origin và cùng HTTP response:** hostname, scheme, port, path, query và hành vi server đều có phạm vi so sánh khác nhau.
3. **Thống nhất normalization xuyên suốt client → proxy → cache → router → authorization:** sự khác biệt giữa các tầng có thể gây 404, vòng redirect, cache sai, chữ ký không khớp hoặc rủi ro bảo mật.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cú pháp URI, relative reference, dot-segment removal, phép so sánh và normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, authority, method, status và redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và trường :path.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache key, response selection và Vary.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing/serialization và các phép chuẩn hóa trong browser.
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL): thao tác URL bằng JavaScript.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): normalize, resolve, equals, raw components.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): cấu hình HTTP client và redirect.



