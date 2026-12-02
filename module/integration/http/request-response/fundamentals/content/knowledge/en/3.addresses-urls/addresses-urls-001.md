# URI và URL: khái niệm định danh và định vị tài nguyên

Khi một HTTP client gọi API, điều đầu tiên nó cần thường là một địa chỉ như **https://api.example.com/v1/books/42?lang=vi**. Địa chỉ này vừa cho biết tài nguyên mà client muốn tương tác, vừa cung cấp thông tin để client bắt đầu kết nối đến server. Để đọc và tạo HTTP request đúng, cần phân biệt **URI** (định danh tài nguyên), **URL** (định danh gắn với cơ chế truy cập), các thành phần của địa chỉ và cách địa chỉ đó xuất hiện trên đường truyền HTTP.

Sau bài học, bạn có thể:

- Giải thích tài nguyên, URI, URL, URN và quan hệ giữa chúng.
- Tách được scheme, authority, host, port, path, query, fragment từ một URI.
- Phân biệt URI tuyệt đối với URI reference tương đối và xác định kết quả resolve theo base URI.
- Nhận diện ký tự cần percent-encode, tránh thay đổi ý nghĩa khi ghép URL.
- Giải thích client dùng URL như thế nào để tạo HTTP request, vì sao fragment không được gửi cho server và vì sao URL không đồng nhất với nội dung response.
- Áp dụng các nguyên tắc này khi thiết kế endpoint và viết HTTP client bằng Java.

## 1. Trước hết, “tài nguyên” là gì?

Trong ngữ cảnh web và HTTP, **tài nguyên (resource)** là bất cứ thứ gì được xác định bởi một định danh: một tài liệu, ảnh, sản phẩm, đơn hàng, tập dữ liệu, tài khoản, một trang tìm kiếm hay thậm chí một khái niệm. Tài nguyên không nhất thiết là một file vật lý trên ổ đĩa.

Ví dụ, **https://api.example.com/v1/books/42** có thể định danh “cuốn sách mang mã 42” trong hệ thống. Khi client thực hiện **GET**, server có thể trả về JSON mô tả cuốn sách. Khi client thực hiện **HEAD**, server có thể chỉ trả metadata. Nếu dùng content negotiation, cùng tài nguyên có thể được biểu diễn bằng JSON hoặc XML. Như vậy:

- **Tài nguyên** là đối tượng được định danh.
- **Biểu diễn tài nguyên (representation)** là dữ liệu và metadata cụ thể mà server gửi trong một response.
- **URI** giúp xác định tài nguyên; **HTTP method, request headers, trạng thái và logic server** quyết định cách tương tác và biểu diễn nhận được.

Một URI tồn tại về mặt cú pháp ngay cả khi server hiện không truy cập được hoặc trả **404 Not Found**. Không nên đánh đồng “có định danh” với “chắc chắn đang có nội dung để tải”.

## 2. URI, URL và URN khác nhau thế nào?

### 2.1. URI: tên gọi chung cho định danh

**URI (Uniform Resource Identifier)** là chuỗi ký tự được dùng để **định danh một tài nguyên** theo cú pháp chuẩn hóa. “Identifier” trả lời câu hỏi: *Đang nói đến tài nguyên nào?*

Các URI minh họa:

~~~text
https://example.com/articles/123
urn:isbn:9780134685991
mailto:support@example.com
~~~

URI không nhất thiết có tên miền, cũng không phải lúc nào đều là một địa chỉ có thể gửi HTTP GET. Mỗi **scheme** quy định cách diễn giải phần còn lại của URI.

### 2.2. URL: URI cung cấp cơ chế truy cập

**URL (Uniform Resource Locator)** là một dạng URI xác định tài nguyên thông qua **cơ chế truy cập chính** hoặc “vị trí” của tài nguyên. Với HTTP, URL cho client biết giao thức cần dùng, host cần liên hệ, cổng kết nối (nếu có), và mục tiêu cần yêu cầu trên server.

Ví dụ:

~~~text
https://store.example.com/products/42?currency=VND
~~~

Đây là URI, đồng thời là URL dùng scheme **https**. Client có thể dựa vào URL để thiết lập kết nối và tạo request, nhưng việc truy cập thành công còn phụ thuộc mạng, DNS, TLS, quyền truy cập và trạng thái của server.

### 2.3. URN: định danh bằng tên

**URN (Uniform Resource Name)** là URI thuộc không gian tên **urn:**, hướng tới việc gọi tên tài nguyên mà không buộc tên phải chỉ trực tiếp một vị trí mạng. Ví dụ:

~~~text
urn:isbn:9780134685991
~~~

URN trên sử dụng không gian tên ISBN. Để lấy thông tin về sách qua HTTP, một ứng dụng thường cần cơ chế tra cứu hoặc một URL dịch vụ riêng; bản thân URN này không quy định host HTTP nào sẽ phục vụ yêu cầu.

| Khái niệm | Trọng tâm | Ví dụ | Tự cho biết endpoint HTTP? |
|---|---|---|---|
| **URI** | Định danh tài nguyên | urn:isbn:9780134685991 | Không bắt buộc |
| **URL** | Định danh qua cơ chế truy cập | https://api.example.com/books/42 | Có, nếu dùng scheme HTTP(S) |
| **URN** | Định danh bằng tên trong namespace | urn:isbn:9780134685991 | Không |

**Quan hệ cần nhớ:** URL là một loại URI. URN cũng là URI. Hai khái niệm URL/URN nhấn mạnh cách định danh; không phải mọi URI đều là URL HTTP, và không nên coi mọi URI như một đường dẫn web.

> **Lưu ý thuật ngữ:** Trong thực tế phát triển web, người ta thường nói “URL của API” thay vì “HTTP URI của API”. Cách gọi này phù hợp khi địa chỉ thực sự là URL HTTP(S). Các chuẩn vẫn dùng thuật ngữ URI để diễn đạt quy tắc tổng quát.

## 3. Cấu trúc của một URI

RFC 3986 mô tả dạng tổng quát:

~~~text
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]

Một dạng rất thường gặp của HTTP(S) URL:
scheme://authority/path?query#fragment
~~~

Xét địa chỉ:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi&include=author#reviews
└─┬─┘   └────────┬────────┘└──────┬──────┘ └────────────┬───────────┘ └──┬──┘
scheme       authority           path                query             fragment
~~~

| Thành phần | Giá trị trong ví dụ | Ý nghĩa |
|---|---|---|
| **scheme** | https | Cơ chế truy cập/diễn giải URI; với HTTPS là HTTP qua kết nối bảo mật TLS |
| **authority** | api.example.com:8443 | Phần khai báo authority, thường chứa host và port |
| **host** | api.example.com | Tên host cần liên hệ hoặc địa chỉ IP |
| **port** | 8443 | Cổng kết nối được chỉ định tường minh |
| **path** | /v1/books/42 | Đường dẫn xác định mục tiêu trong không gian URI của server |
| **query** | lang=vi&include=author | Chuỗi thông tin bổ sung sau dấu **?** |
| **fragment** | reviews | Phần định danh bên trong hoặc liên quan đến biểu diễn tài nguyên, sau dấu **#** |

### 3.1. Scheme

Scheme đứng trước dấu hai chấm. Các ví dụ: **http**, **https**, **mailto**, **urn**. Scheme không phân biệt chữ hoa/thường; **HTTPS** và **https** biểu thị cùng scheme.

**Không phải URI nào cũng có cấu trúc //authority.** Ví dụ, **mailto:support@example.com** và **urn:isbn:9780134685991** hoàn toàn hợp lệ nhưng không có host HTTP. Chỉ áp dụng cách tách “host/path/query” kiểu HTTP cho URI đúng loại.

### 3.2. Authority, host và port

Ở HTTP(S) URL, authority thông thường là **host** hoặc **host:port**:

~~~text
https://example.com/items
https://example.com:8443/items
https://[2001:db8::1]:8443/items
~~~

Ví dụ thứ ba dùng địa chỉ IPv6: cặp ngoặc vuông phân biệt dấu hai chấm trong IPv6 với dấu hai chấm mở đầu port. Nếu port không ghi rõ thì HTTP mặc định dùng **80**, HTTPS mặc định dùng **443**.

Theo cú pháp URI, authority cũng có thể chứa **userinfo@host:port**. Không nên đặt username, password hoặc token vào userinfo: địa chỉ dễ lộ qua lịch sử, log, clipboard và công cụ giám sát. Trong HTTP hiện đại, thông tin xác thực thường được truyền qua cơ chế riêng, ví dụ header **Authorization**.

Tên host và địa chỉ IP là thông tin tìm điểm kết nối; chúng không phải “ID duy nhất của tài nguyên”. Một host có thể phục vụ rất nhiều tài nguyên, và một tên miền có thể phân giải ra các IP khác nhau theo thời gian.

### 3.3. Path

**Path** thường được tổ chức theo các phân đoạn, ngăn cách bằng dấu **/**:

~~~text
/v1/books/42
/articles/http/intro
/files/report.pdf
~~~

Path mang ý nghĩa do ứng dụng/server quy định. **/books/42** không nhất thiết tương ứng với thư mục **books** và file **42** trên máy chủ; framework có thể ánh xạ nó vào một route động.

Thông thường, **/books** và **/books/** là hai path khác nhau về cú pháp. Server có thể chủ động coi chúng như nhau hoặc redirect giữa chúng, nhưng client không nên tự giả định.

### 3.4. Query

**Query** bắt đầu sau dấu **?** và kết thúc trước dấu **#** nếu có:

~~~text
GET /books?category=java&page=2
GET /search?q=http&sort=relevance
~~~

Quy ước thông dụng của ứng dụng web là các cặp **key=value** ngăn cách bởi **&**. Tuy nhiên, **RFC 3986 không quy định mọi query bắt buộc là tập cặp key-value**; cú pháp và ngữ nghĩa thực tế do server/ứng dụng định nghĩa.

Trong nhiều API, query dùng cho lọc, tìm kiếm, phân trang hoặc chọn cách hiển thị. Một URL có query khác có thể biểu thị mục tiêu yêu cầu khác và có thể tạo ra kết quả cache khác. **Không tự ý đổi thứ tự, xóa tham số trùng, giải mã hoặc sắp xếp query** khi chưa biết quy tắc của ứng dụng hay chữ ký request.

### 3.5. Fragment

**Fragment** bắt đầu sau dấu **#**:

~~~text
https://docs.example.com/http/uri#percent-encoding
~~~

Fragment giúp user agent hoặc phần mềm xử lý biểu diễn định vị một phần, ví dụ một section trong trang HTML. Cách hiểu fragment phụ thuộc loại biểu diễn. Trong trao đổi HTTP bình thường, **fragment không được gửi lên server trong request target**.

Vì vậy, hai địa chỉ:

~~~text
https://docs.example.com/http/uri#intro
https://docs.example.com/http/uri#examples
~~~

thường tạo yêu cầu mạng đến cùng **/http/uri**, rồi trình duyệt xử lý fragment khác nhau ở phía client. Nếu muốn server lọc dữ liệu theo một giá trị, hãy dùng path, query hoặc thành phần request thích hợp, **không dùng fragment**.

## 4. URI tuyệt đối và URI reference tương đối

**URI tuyệt đối (absolute URI)** có scheme, ví dụ:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

Một **relative reference** không chứa scheme và cần **base URI** để xác định đích. Trong chuẩn RFC 3986, thuật ngữ rộng hơn là **URI reference**, bao gồm cả URI và relative reference; vì thế cách nói đời thường “relative URL” không đồng nghĩa nó đã là một URI tuyệt đối.

Cho base URI:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | URI sau khi resolve theo base |
|---|---|
| **../urls.html** | https://docs.example.com/guide/urls.html |
| **./headers.html** | https://docs.example.com/guide/http/headers.html |
| **/assets/logo.svg** | https://docs.example.com/assets/logo.svg |
| **?lang=vi** | https://docs.example.com/guide/http/intro.html?lang=vi |
| **#examples** | https://docs.example.com/guide/http/intro.html#examples |
| **//cdn.example.com/lib.js** | https://cdn.example.com/lib.js |

Các quy tắc thường dùng:

1. Reference bắt đầu bằng **/** thay thế path từ gốc của authority hiện tại.
2. Reference bắt đầu bằng **//** thay authority và giữ scheme của base.
3. Reference như **../urls.html** được gộp với thư mục chứa path của base, sau đó xử lý phân đoạn **.** và **..**.
4. Reference chỉ có **?query** giữ path hiện tại và thay query.
5. Reference chỉ có **#fragment** giữ URI nền và thay fragment.

**Chú ý dấu / cuối base:** **https://example.com/api/v1/** là “thư mục” khi resolve tương đối, còn **https://example.com/api/v1** sẽ được xem như path có phân đoạn cuối **v1** để thay thế. Hai base này có thể cho kết quả khác nhau khi resolve **books/42**.

## 5. Percent-encoding: địa chỉ phải giữ đúng ý nghĩa

URI theo RFC 3986 dùng một tập ký tự cho phép cùng các ký tự có vai trò phân cách. Khi dữ liệu chứa ký tự ngoài tập cho phép hoặc chứa ký tự phân cách với ý nghĩa là *dữ liệu*, cần **percent-encode** chúng theo dạng **%HH** (hai chữ số hexadecimal cho mỗi byte).

Ví dụ một cụm từ tìm kiếm:

~~~text
Từ khóa người dùng: cà phê
Giá trị query đã mã hóa: c%C3%A0%20ph%C3%AA
URL: https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Chữ **à** và **ê** được biểu diễn thành các byte UTF-8 rồi percent-encode; dấu cách thành **%20**.

| Dữ liệu cần biểu diễn | Dạng percent-encoded | Vì sao |
|---|---|---|
| Dấu cách | **%20** | Không viết khoảng trắng thô trong URI chuẩn |
| Ký tự **#** nằm trong giá trị | **%23** | **#** thô mở đầu fragment |
| Ký tự **&** nằm trong giá trị query | **%26** | Nhiều ứng dụng dùng **&** để ngăn tham số |
| Ký tự **/** nằm trong một segment path | **%2F** | **/** thô thường chia các segment |
| Ký tự **%** là dữ liệu | **%25** | **%** thô mở đầu một chuỗi percent-encoding |

Các ký tự **A–Z, a–z, 0–9, -, ., _, ~** thuộc nhóm *unreserved*. Một số ký tự như **/:?#[]@!$&'()*+,;=** có vai trò đặc biệt hoặc được phép trong những phần cụ thể của URI (*reserved*). **Mã hóa theo đúng thành phần** (path segment, query parameter...), không encode cả URL như một chuỗi dữ liệu.

**Lưu ý về dấu +:** Trong dạng mã hóa form **application/x-www-form-urlencoded**, dấu cách thường được biểu diễn bằng **+**. Đó là quy ước của form/query encoder, **không phải** quy tắc tổng quát rằng **+** luôn là dấu cách trong mọi URI. Dấu **+** cũng có thể là dữ liệu thực và cần xử lý theo bộ mã hóa/giải mã tương ứng.

**Không tùy tiện decode rồi ghép lại.** Ví dụ, server, reverse proxy và ứng dụng có thể xử lý **%2F**, **/** hoặc chuỗi double-encoded khác nhau. Việc decode nhiều lần hoặc normalize sai có thể gây lỗi định tuyến, chữ ký request không khớp và thậm chí lỗi kiểm soát truy cập.

### URI và ký tự Unicode

Tên miền hay path mà người dùng nhìn thấy có thể chứa Unicode. **IRI (Internationalized Resource Identifier)** mở rộng biểu diễn để thuận tiện với Unicode; khi dùng ở những vị trí yêu cầu URI ASCII, phần tên miền quốc tế thường được ánh xạ qua IDNA, còn ký tự ngoài ASCII trong path/query được UTF-8 percent-encode theo quy tắc phù hợp. Không nên ghép trực tiếp chuỗi có dấu vào HTTP request mà bỏ qua bộ xử lý URI/URL.

## 6. Từ URL đến HTTP request thực tế

Giả sử người dùng mở:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#reviews
~~~

Hành trình rút gọn:

1. Client phân tích URL: **https** là scheme, **api.example.com** là host, **8443** là port, **/v1/books/42?lang=vi** là path và query.
2. Client xác định địa chỉ mạng để kết nối đến host (thường qua DNS), mở kết nối đến port được chỉ định và thực hiện TLS đối với HTTPS.
3. Client gửi thông điệp HTTP. Path và query giúp server xác định request target; host/authority giúp xác định virtual host.
4. Server xử lý method, target, headers và các thông tin liên quan rồi trả HTTP response, ví dụ status **200**, header **Content-Type** và JSON body.
5. Trình duyệt có thể xử lý **#reviews** sau khi nhận representation. Fragment không cần gửi đến server.

Minh họa request HTTP/1.1 ở bước 3:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

**Quan sát:** Không có **https://** trong *request target* dạng origin-form, không có **#reviews** trong request line. Scheme được dùng cho cơ chế kết nối; host xuất hiện trong header **Host**. Trong những trường hợp đặc biệt như request tới forward proxy, HTTP/1.1 có thể sử dụng request target dạng absolute-form; ví dụ trên minh họa trường hợp truy cập origin server phổ biến.

Với HTTP/2, cùng thông tin định tuyến được thể hiện qua các pseudo-header, ví dụ:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi
accept: application/json
~~~

Không có fragment trong **:path**. HTTP/3 cũng sử dụng pseudo-header tương tự về mặt ngữ nghĩa, dù cách truyền trên mạng khác HTTP/1.1 và HTTP/2.

### 6.1. URL không quyết định HTTP method

Cùng URL có thể được dùng với **GET**, **HEAD**, **POST**, **PUT**, **PATCH** hoặc **DELETE** tùy API:

~~~http
GET /v1/books/42 HTTP/1.1
Host: api.example.com
~~~

~~~http
DELETE /v1/books/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

Hai request có cùng target nhưng ngữ nghĩa khác vì **method** khác nhau. Path không tự biến request thành thao tác đọc, tạo hay xóa; server phải tuân thủ hợp đồng API và ngữ nghĩa method.

### 6.2. Một URL có thể dẫn đến nhiều representation

Cùng **https://api.example.com/v1/books/42**, server có thể phản hồi JSON khác nhau tùy quyền, ngôn ngữ, thời điểm, hoặc header content negotiation:

~~~http
GET /v1/books/42 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
~~~

Vì vậy, **URL định danh tài nguyên hoặc mục tiêu truy cập**, không bảo đảm một chuỗi byte response cố định. Cache HTTP cũng cần xét method, headers liên quan (ví dụ **Vary**), cache directives và các quy tắc khác; chỉ nhìn URL thường chưa đủ để kết luận hai response có thể dùng thay nhau.

### 6.3. Redirect: địa chỉ đích nằm trong header Location

Server có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/books/42
Content-Length: 0
~~~

**Location** có thể chứa một URI reference tương đối như ví dụ trên. Client resolve nó với URI của request gốc để có URL mới rồi xử lý redirect theo ngữ nghĩa của status code. Đừng nhầm **Location** với **Content-Location**: header sau mô tả định danh gắn với representation được trả về, không tự động là chỉ thị điều hướng.

## 7. Ví dụ thực hành trong Java

Trong Java, **java.net.URI** phù hợp để biểu diễn và thao tác với URI; **java.net.http.HttpRequest** dùng URI để chỉ định request target. Ví dụ chỉ phân tích chuỗi, không gửi mạng:

~~~java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com:8443/v1/books/42?lang=vi#reviews"
        );

        System.out.println(uri.getScheme());    // https
        System.out.println(uri.getAuthority()); // api.example.com:8443
        System.out.println(uri.getHost());      // api.example.com
        System.out.println(uri.getPort());      // 8443
        System.out.println(uri.getPath());      // /v1/books/42
        System.out.println(uri.getQuery());     // lang=vi
        System.out.println(uri.getFragment());  // reviews
    }
}
~~~

Khi cần giữ nguyên chuỗi percent-encoded, có thể sử dụng **getRawPath()**, **getRawQuery()** hoặc **getRawFragment()** thay vì dạng đã giải mã. Điều này đặc biệt hữu ích khi kiểm tra log, signature hoặc dữ liệu đầu vào.

Ví dụ dựng target từ một base URI có dấu **/** cuối:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?lang=vi");

HttpRequest request = HttpRequest.newBuilder(target)
    .header("Accept", "application/json")
    .GET()
    .build();

System.out.println(request.uri());
// https://api.example.com/v1/books/42?lang=vi
~~~

Đoạn code trên chỉ tạo request; chưa gửi request đi. Nếu giá trị query lấy từ người dùng, hãy **encode từng giá trị theo ngữ cảnh** trước khi ghép hoặc dùng thư viện URI builder có quy tắc rõ ràng. **java.net.URLEncoder** được thiết kế cho HTML form encoding, nên có thể biến dấu cách thành **+**; không dùng nó để encode nguyên URL hoặc mọi path segment một cách máy móc.

## 8. Chuẩn hóa và so sánh URI: những ranh giới cần biết

Một số biến đổi có thể được dùng khi chuẩn hóa URI:

- **Scheme** và **host** không phân biệt chữ hoa/thường; **HTTPS://EXAMPLE.COM/a** và **https://example.com/a** không khác nhau ở hai thành phần này.
- Percent-encoding có chữ số hex hoa hoặc thường tương đương về byte: **%7E** và **%7e**.
- Percent-encoded *unreserved* có thể được chuẩn hóa về ký tự tương ứng trong các trường hợp thích hợp, ví dụ **%7E** thành **~**.
- Phân đoạn **.** và **..** trong path có quy tắc loại bỏ khi xử lý URI reference.

Tuy nhiên, không được suy ra rằng **mọi** biến đổi đều an toàn:

- **/Products/42** và **/products/42** có thể được server coi là hai path khác nhau.
- **?a=1&b=2** và **?b=2&a=1** có thể cho kết quả khác nếu server, gateway hoặc cơ chế ký request phụ thuộc thứ tự.
- **/a%2Fb** và **/a/b** có thể được định tuyến khác nhau.
- Hai URL HTTP khác nhau có thể cùng đưa tới một tài nguyên, hoặc cùng URL có thể trả các biểu diễn khác nhau. Không có bảo đảm ánh xạ một-một giữa URL và nội dung.

Khi kiểm tra cache key, chữ ký request, authorization hay canonical URL, cần làm theo **quy tắc cụ thể của ứng dụng/giao thức**. Đừng tùy tiện lowercase toàn bộ URI, decode toàn bộ trước khi so sánh, hoặc xóa query.

## 9. Những lỗi dễ gặp khi dùng địa chỉ HTTP

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Xem URI nào cũng là URL truy cập web | **urn:** hoặc **mailto:** không cung cấp HTTP endpoint | Kiểm tra scheme và cơ chế được hỗ trợ |
| Gửi **#section** để API nhận tham số | Fragment không được gửi trong HTTP request target | Dùng query, path hoặc body phù hợp |
| Ghép giá trị người dùng trực tiếp vào URL | Ký tự như **&**, **#**, **/** có thể đổi cấu trúc URI | Encode đúng từng thành phần |
| Encode toàn bộ URL thành một chuỗi | Có thể mã hóa luôn **:**, **/** và **?**, làm hỏng cấu trúc | Parse/build từng component |
| Tưởng path là đường dẫn file thật | Path thường được router xử lý logic | Xem hợp đồng định tuyến của API |
| Dùng query để chứa password/token bí mật | Query có thể xuất hiện trong log, lịch sử duyệt, bản ghi giám sát | Dùng cơ chế xác thực được thiết kế cho bảo mật |
| Tin vào phần chữ nhìn giống domain hợp lệ | URL có thể có userinfo hoặc domain giả mạo | Parse và kiểm tra host, scheme, port một cách tường minh |

Ví dụ dễ đọc nhầm:

~~~text
https://trusted.example@attacker.example/path
~~~

Trong cú pháp authority, phần trước **@** là *userinfo*; **host thực** là **attacker.example**, không phải **trusted.example**. Khi xây hệ thống redirect, gọi URL bên ngoài hoặc cho phép client nhập endpoint, cần kiểm tra host/scheme bằng URI parser và chính sách allowlist phù hợp; không tin vào việc chuỗi “có chứa” tên miền mong muốn.

## 10. Tự kiểm tra

**Bài 1.** Với URI sau, hãy xác định scheme, host, port, path, query và fragment:

~~~text
https://shop.example.com:9443/orders/202?view=full#payment
~~~

**Bài 2.** Hai địa chỉ sau có tạo HTTP request target khác nhau không?

~~~text
https://docs.example.com/guide#intro
https://docs.example.com/guide#summary
~~~

**Bài 3.** Cho base **https://api.example.com/v1/catalog/items/**, hãy resolve **../42?lang=vi**.

**Bài 4.** Người dùng tìm kiếm từ khóa **a&b**. Nếu ứng dụng dùng quy ước query **q=value**, tại sao **/search?q=a&b** không biểu diễn chắc chắn từ khóa mong muốn? Hãy viết dạng đúng.

**Bài 5.** **urn:isbn:9780134685991** có phải URI không? Có thể gửi nguyên chuỗi này làm HTTP URL để client tự kết nối tới một origin server không?

### Đáp án và giải thích

1. Scheme **https**; host **shop.example.com**; port **9443**; path **/orders/202**; query **view=full**; fragment **payment**.
2. **Không**, trong HTTP thông thường cả hai có request target **/guide** (giả sử các thành phần khác của request giống nhau). Fragment được xử lý ở phía client.
3. **https://api.example.com/v1/catalog/42?lang=vi**: **..** đưa path lên thư mục **catalog/** trước khi thêm **42**.
4. Dấu **&** thô có thể bị parser hiểu là dấu ngăn cách tham số, khiến **b** không còn thuộc giá trị của **q**. Dạng đúng: **/search?q=a%26b**.
5. **Có**, đó là URI thuộc scheme **urn**. **Không**, nó không tự cung cấp host và cơ chế HTTP(S); phải có một dịch vụ hoặc quy tắc phân giải riêng để tìm URL truy cập.

## 11. Ghi nhớ khi thiết kế và gọi API

Khi đọc một URL HTTP, hãy phân tách theo thứ tự **scheme → authority/host/port → path → query → fragment**. Scheme và authority cho biết cách client liên hệ dịch vụ; path cùng query xác định request target; fragment được user agent xử lý và không được đưa vào HTTP request target. HTTP method và các header quyết định thêm ngữ nghĩa tương tác với tài nguyên.

Khi tạo URI trong code, ưu tiên URI parser/builder, xác định rõ base khi resolve relative reference, encode riêng từng giá trị dữ liệu và tuân thủ quy tắc chuẩn hóa của server. Đừng dùng string slicing hoặc so sánh chuỗi thô để thực hiện logic bảo mật.

### Tài liệu chuẩn để tra cứu

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): định nghĩa URI, cấu trúc, relative reference, percent-encoding và normalization.
- [RFC 3987 — Internationalized Resource Identifiers (IRIs)](https://www.rfc-editor.org/rfc/rfc3987): mở rộng cách biểu diễn với Unicode.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, representation, content negotiation và redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) và [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): request target và các trường dùng để truyền thông tin địa chỉ trong từng phiên bản giao thức.
