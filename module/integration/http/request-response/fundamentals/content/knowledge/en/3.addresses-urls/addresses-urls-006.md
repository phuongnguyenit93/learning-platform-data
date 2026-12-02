# Phân biệt thành phần path với tham số query

Một client gửi yêu cầu đến hai URL sau:

~~~text
https://api.example.com/v1/books/42
https://api.example.com/v1/books?category=java&page=2
~~~

Cả hai đều chỉ đến cùng một API host, nhưng cách biểu diễn **mục tiêu yêu cầu** khác nhau. URL đầu chứa **42** trong **path**; URL thứ hai chứa thông tin lọc và phân trang trong **query**. Để giao tiếp HTTP chính xác, cần biết đâu là đường dẫn định tuyến, đâu là chuỗi tham số bổ sung, ranh giới của chúng nằm ở đâu và chúng tác động đến request-response như thế nào.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung tập trung vào path và query trong một URL HTTP(S), gắn với HTTP method, status code, header, body, cache, redirect và việc xử lý request trong ứng dụng Java.

Sau bài học, bạn có thể:

- Tách chính xác **path** và **query** của một URL, kể cả khi có fragment hoặc ký tự mã hóa.
- Phân biệt **path segment**, **path variable** và **query parameter**, đồng thời biết giới hạn của cách gọi “tham số”.
- Giải thích khi nào nên biểu diễn định danh tài nguyên bằng path và khi nào nên dùng query cho lọc, phân trang, lựa chọn biểu diễn.
- Hiểu path và query xuất hiện như thế nào trong HTTP/1.1, HTTP/2 và HTTP/3.
- Tránh lỗi ghép chuỗi URL, percent-encoding, tham số trùng và thay đổi cache key.
- Đọc path/query bằng Java và nhận chúng qua một HTTP endpoint Spring.

## 1. Path và query nằm ở đâu trong URL?

Với HTTP(S), URL phổ biến có dạng:

~~~text
scheme://authority/path?query#fragment
~~~

Ví dụ:

~~~text
https://shop.example.com:8443/v1/products/42?lang=vi&include=stock#details

scheme    = https
authority = shop.example.com:8443
path      = /v1/products/42
query     = lang=vi&include=stock
fragment  = details
~~~

Trong ví dụ này:

| Thành phần | Dấu nhận biết | Nội dung | Vai trò thường gặp |
|---|---|---|---|
| **Path** | Sau authority, trước dấu hỏi chấm hoặc fragment | **/v1/products/42** | Chỉ ra đích trong không gian định tuyến |
| **Query** | Sau dấu **?**, trước dấu **#** | **lang=vi&include=stock** | Bổ sung thông tin cho đích yêu cầu |
| **Fragment** | Sau dấu **#** | **details** | Tham chiếu do client xử lý; không gửi trong HTTP request target |

**Dấu hỏi chấm đầu tiên xuất hiện ở vị trí phân cách của URI** đánh dấu điểm bắt đầu query. Dấu thăng bắt đầu fragment. Dấu phân cách **?** và **#** không phải nội dung của path hoặc query.

Các trường hợp:

~~~text
https://example.com/books/42           path: /books/42; query: không có
https://example.com/books/42?          path: /books/42; query: rỗng
https://example.com/books/42?page=2    path: /books/42; query: page=2
https://example.com/books/42#reviews   path: /books/42; query: không có
https://example.com/?q=java            path: /; query: q=java
https://example.com                    path: rỗng; query: không có
~~~

Về cú pháp URI, **không có query** khác với **có query rỗng**. Với HTTP(S), URL có path rỗng thường được trình bày thành request target **/** khi gửi theo origin-form của HTTP/1.1; điều đó không có nghĩa parser URI ban đầu đã chứa ký tự **/** trong path.

> **Quy tắc đầu tiên:** Muốn biết đoạn nào là path, đoạn nào là query, hãy parse theo cú pháp URI. Không phỏng đoán dựa vào tên field, giá trị số hay dấu gạch chéo xuất hiện trong dữ liệu.

## 2. Path: một đường dẫn định danh trong không gian tài nguyên

**Path** là thành phần phân cấp của URI. Khi URL chứa authority, path HTTP(S) thường bắt đầu bằng **/** hoặc rỗng. Path có thể được chia thành các **segment** bởi dấu gạch chéo.

~~~text
/v1/users/42/orders/987
 |   |   |     |    |
 v1 users 42  orders 987
~~~

Ở nhiều REST API, path biểu diễn tài nguyên hoặc quan hệ thứ bậc:

| Path | Ý nghĩa *có thể* được API quy ước |
|---|---|
| **/v1/books** | Tập sách |
| **/v1/books/42** | Sách có định danh 42 |
| **/v1/users/7/orders** | Tập đơn hàng thuộc người dùng 7 |
| **/v1/users/7/orders/987** | Đơn hàng 987 trong phạm vi người dùng 7 |
| **/health** | Endpoint kiểm tra trạng thái dịch vụ |

Những ý nghĩa này do **ứng dụng** quyết định; RFC 3986 không bắt buộc tên segment phải là tên bảng, khóa chính, controller hoặc đường dẫn file thật trên server.

### 2.1. Path segment và path variable không đồng nhất

**Path segment** là khái niệm cú pháp URI: chuỗi nằm giữa các dấu **/**. **Path variable** là khái niệm của router/framework: một phần của đường dẫn được gán thành biến theo mẫu route.

Ví dụ route:

~~~text
Route template: /v1/books/{bookId}
Actual path:    /v1/books/42
Path variable:  bookId = "42"
~~~

Trong URL thật, không có ký tự đặc biệt cho biết **42** “là biến”. Nó chỉ là dữ liệu của một path segment. Framework dùng route template để trích giá trị.

Hai mẫu có thể cùng chấp nhận các path tương tự tùy luật router:

~~~text
/v1/books/{bookId}
/v1/books/latest
~~~

Nếu server triển khai cả hai, nó phải có quy tắc chọn route rõ ràng. Đường dẫn **/v1/books/latest** có thể là một endpoint cố định, không nhất thiết là **bookId = "latest"**.

### 2.2. Dấu / cuối và chữ hoa có thể quan trọng

Các path sau khác nhau về mặt cú pháp:

~~~text
/books/42
/books/42/
/Books/42
~~~

Server *có thể* cấu hình xem chúng là tương đương hoặc redirect, nhưng không có bảo đảm chung. Khi tìm lỗi **404 Not Found**, cần kiểm tra chính xác path mà HTTP client đã gửi, bao gồm dấu **/** cuối và chữ hoa/chữ thường.

### 2.3. Dấu chấm và phân đoạn đặc biệt

Trong URI reference, các segment **.** và **..** có vai trò đặc biệt khi resolve/normalize path:

~~~text
Base:      https://example.com/catalog/2026/page.html
Reference: ../books/42
Resolved:  https://example.com/catalog/books/42
~~~

Quy tắc dot-segment là một phần của việc giải URI reference, không có nghĩa API tự động cấp quyền truy cập filesystem. Không nên để các lớp proxy, router và ứng dụng giải mã/chuẩn hóa path theo những thứ tự mâu thuẫn nhau, đặc biệt khi path được dùng để chọn file hoặc quyết định quyền truy cập.

## 3. Query: dữ liệu bổ sung cho mục tiêu yêu cầu

**Query** là thành phần sau dấu **?**. Ví dụ:

~~~text
GET /v1/books?category=java&page=2&sort=title HTTP/1.1
~~~

Nhiều ứng dụng diễn giải query theo dạng **key=value**, các cặp ngăn bởi **&**:

| Key | Value | Ý nghĩa do API quy định |
|---|---|---|
| **category** | **java** | Lọc theo thể loại |
| **page** | **2** | Chọn trang kết quả |
| **sort** | **title** | Chọn thứ tự sắp xếp |

Đây là một **quy ước ứng dụng phổ biến**, không phải luật bắt buộc của cú pháp URI. RFC 3986 cho phép query là một chuỗi có cú pháp rộng hơn; server và framework quyết định liệu chuỗi đó có được diễn giải thành tham số hay không.

### 3.1. Query parameter có thể tùy chọn, bắt buộc hoặc lặp lại

Các ví dụ đều có thể là API hợp lệ nếu server định nghĩa rõ:

~~~text
/search?q=java
/search?q=
/search
/books?tag=java&tag=http
/books?fields=id,name
/books?include=author&include=publisher
~~~

Không được tự giả định:

- Thiếu **q** giống **q=**.
- Hai tham số **tag** trùng nhau luôn bị giữ giá trị đầu hoặc cuối.
- **fields=id,name** luôn giống **fields=id&fields=name**.
- Query parameter nào cũng tùy chọn.
- Thứ tự query parameter luôn không quan trọng.

Những điều này phụ thuộc **hợp đồng API** và parser của hệ thống. Với query có chữ ký, cache key hoặc cơ chế chọn nhiều giá trị, việc đổi thứ tự hoặc loại bỏ tham số trùng có thể thay đổi hành vi.

### 3.2. Một query có thể mang nhiều kiểu dữ liệu

Ví dụ:

~~~text
/products?minPrice=100&maxPrice=500
/events?from=2026-11-01&to=2026-11-30
/articles?page=3&pageSize=20
/search?q=java%20http
/books?include=author,category
~~~

Giá trị query bản chất xuất hiện dưới dạng chuỗi ký tự trong URI. Server sẽ parse, validate và chuyển đổi thành số, ngày, enum, danh sách hay kiểu miền nghiệp vụ theo đặc tả API. Việc người dùng truyền **page=abc** không biến đây thành lỗi DNS hoặc TLS; đó thường là lỗi xác thực tham số ở tầng ứng dụng.

### 3.3. Query không phải HTTP request body

Query là **một phần của target URI**; body là dữ liệu riêng trong thông điệp HTTP:

~~~http
POST /v1/books?dryRun=true HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"title":"HTTP Fundamentals","author":"An"}
~~~

Trong ví dụ:

- **/v1/books** là path.
- **dryRun=true** là query do ứng dụng định nghĩa.
- JSON sau dòng trống là **request body**.
- **POST** là HTTP method, không phải bộ phận URL.

Query có thể xuất hiện trong request **GET, POST, PUT, PATCH, DELETE** hoặc các method khác theo hợp đồng của API. Không có quy tắc “GET có query còn POST chỉ có body”.

## 4. Path và query có vai trò khác nhau, nhưng đều góp phần xác định target URI

Trong thiết kế API, người ta hay áp dụng nguyên tắc:

- **Path** nêu tên tài nguyên, tập tài nguyên hoặc route.
- **Query** bổ sung tiêu chí tìm kiếm, lọc, phân trang, sắp xếp, lựa chọn dữ liệu.

Ví dụ đối chiếu:

| Nhu cầu | URL minh họa | Cách đọc |
|---|---|---|
| Lấy sách có ID 42 | **/books/42** | Path chứa ID của tài nguyên cụ thể |
| Lấy sách theo thể loại | **/books?category=java** | Path chọn tập sách, query lọc |
| Phân trang tập sách | **/books?page=2&size=20** | Query điều khiển phân trang |
| Chi tiết đơn hàng 987 | **/orders/987** | Path chứa ID đơn hàng |
| Tìm đơn hàng theo trạng thái | **/orders?status=paid** | Query lọc tập đơn hàng |
| Chọn thông tin trả về | **/books/42?include=author** | Path chọn sách, query chọn dữ liệu mở rộng |
| Tìm kiếm từ khóa | **/search?q=java%20http** | Path là endpoint tìm kiếm, query chứa từ khóa |

Tuy nhiên, **HTTP không bắt buộc ID phải ở path hay bộ lọc phải ở query**. Một API hoàn toàn có thể cho phép **/books?bookId=42** hoặc **/search/java**. Hợp đồng ứng dụng quyết định ý nghĩa, còn chuẩn HTTP quyết định ngữ nghĩa truyền thông giữa client và server.

### Một đích yêu cầu khác query có thể là tài nguyên khác

Hai URL:

~~~text
https://api.example.com/books?category=java
https://api.example.com/books?category=network
~~~

có **cùng path nhưng target URI khác**. Kết quả lọc, header, body hoặc status code có thể khác. Vì vậy không nên nói rằng “query chỉ là trang trí, không thuộc định danh HTTP”.

Tương tự:

~~~text
https://api.example.com/books/42?lang=vi
https://api.example.com/books/42?lang=en
~~~

có thể được server xem là hai phiên bản theo ngôn ngữ của cùng thực thể hoặc hai mục tiêu xử lý khác nhau tùy API. Hãy dùng hợp đồng API thay vì suy luận rằng riêng path quyết định toàn bộ response.

### Có cần đưa dữ liệu lọc vào path không?

Không có đáp án duy nhất. Một số gợi ý thiết kế:

1. Dùng path dễ hiểu, ổn định để mô tả các tài nguyên/quan hệ cốt lõi.
2. Dùng query cho tập tham số tìm kiếm, lọc, sắp xếp và phân trang có thể tổ hợp linh hoạt.
3. Tránh dùng path để mã hóa quá nhiều tùy chọn độc lập, khiến route phình to và khó tiến hóa.
4. Định nghĩa rõ cách xử lý tham số thiếu, trùng, rỗng, không hợp lệ và các giá trị mặc định.
5. Khi API có tài nguyên tìm kiếm phức tạp, một request body có thể phù hợp theo method và thiết kế API; không ép mọi biểu thức dài vào URL.

Điều quan trọng là **nhất quán**, có đặc tả và có khả năng xử lý đúng từ phía client.

## 5. Ký tự phân cách và percent-encoding

Khi ghép path/query, ký tự được sử dụng làm **cú pháp** phải được phân biệt với ký tự là **dữ liệu**. URI cho phép percent-encoding bằng **%HH**, với **HH** là hai chữ số thập lục phân biểu diễn byte.

Ví dụ người dùng tìm đúng chuỗi **a&b#c**:

~~~text
Ghép thô (sai ý định):
https://example.com/search?q=a&b#c

Query đúng theo quy ước key=value:
https://example.com/search?q=a%26b%23c
~~~

Với URL ghép thô, **&** thường bị parser của ứng dụng coi là dấu phân cách query parameter, **#** bắt đầu fragment nên phần sau nó không đi vào HTTP request target. Với URL đã encode, toàn bộ **a&b#c** có thể được giải thành giá trị **q**.

| Ký tự dữ liệu | Cách percent-encode điển hình | Nguy cơ nếu giữ ở vị trí phân cách |
|---|---|---|
| Khoảng trắng | **%20** | Khoảng trắng thô không hợp lệ trong URI chuẩn |
| **#** | **%23** | Bắt đầu fragment |
| **&** trong query value | **%26** | Nhiều ứng dụng coi là dấu ngăn tham số |
| **=** trong query value | **%3D** khi cần giữ nguyên dữ liệu | Nhiều parser dùng để tách key/value |
| **/** trong một path segment | **%2F** khi được hỗ trợ | Dấu **/** thô phân tách segment |
| **?** khi cần làm dữ liệu path | **%3F** | Bắt đầu query |
| **%** là dữ liệu | **%25** | Bắt đầu dạng mã hóa **%HH** |

### 5.1. Mã hóa khác nhau theo ngữ cảnh

Trong URI tổng quát, các ký tự có ý nghĩa dành riêng (*reserved*) có thể hợp lệ ở một số thành phần. Dấu **/** hoặc **?** có thể xuất hiện trong **query** theo cú pháp RFC 3986 mà không nhất thiết làm query kết thúc; còn dấu **#** đánh dấu bắt đầu fragment. Nhưng ứng dụng có thể áp dụng quy ước key/value cần encode một số ký tự được phép về mặt URI.

**Đừng mã hóa nguyên URL thành một giá trị duy nhất**:

~~~text
URL đúng:
https://api.example.com/books/42?lang=vi

Sai cách: mã hóa luôn các ký tự phân cách scheme, path và query,
khiến chuỗi không còn là HTTP(S) URL theo ý định ban đầu.
~~~

Hãy dùng URI parser/builder và encoder phù hợp cho **path segment**, **query parameter value** hay thành phần cụ thể bạn đang tạo.

### 5.2. Dấu + có phải dấu cách không?

Trong quy ước **application/x-www-form-urlencoded**, dấu cách thường được mã hóa thành **+**. Ví dụ:

~~~text
Giá trị người dùng: java & http
Form-encoded:       java+%26+http
Query:              q=java+%26+http
~~~

Trong cú pháp URI tổng quát, **+ không mặc định là dấu cách**. Việc giải mã phụ thuộc quy ước của ứng dụng. Nếu dấu **+** là dữ liệu thật trong form encoding, nó thường cần được biểu diễn thành **%2B**.

### 5.3. Ký tự Unicode

Ví dụ từ khóa **cà phê**:

~~~text
https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Ký tự có dấu được mã hóa theo byte UTF-8 và biểu diễn bằng percent-encoding, còn khoảng trắng trong ví dụ dùng **%20**. Bên trong code nên sử dụng thư viện xử lý URL rõ ràng về UTF-8 và quy ước query để tránh biến đổi sai dữ liệu.

### 5.4. Slash đã encode là một trường hợp nhạy cảm

~~~text
/files/a%2Fb
/files/a/b
~~~

Hai path trên khác nhau về cú pháp URI. Một số server/proxy/framework có thể giải mã **%2F** và xem nó như dấu **/**, trong khi những hệ thống khác từ chối hoặc giữ nguyên. Nếu giá trị path variable có thể chứa dấu slash, phải biết trước quy tắc của router và gateway; đừng giả định chỉ cần encode một lần là có thể truyền mọi chuỗi tùy ý trong một segment.

## 6. Path và query xuất hiện ở đâu trong HTTP request?

Xét URL:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi&include=author#reviews
~~~

### 6.1. HTTP/1.1 gửi trực tiếp tới origin server

Request ví dụ:

~~~http
GET /v1/books/42?lang=vi&include=author HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Trong **origin-form** của HTTP/1.1:

- Request target chứa **path và query**.
- **Host** header chỉ authority của target, gồm host và port khi cần.
- Scheme **https** được dùng cho cơ chế kết nối; nó không nằm ở đầu request target origin-form.
- Fragment **#reviews** **không** được gửi cho origin server trong request target.

Một số tình huống như forward proxy có thể dùng request target **absolute-form** trong HTTP/1.1; vì vậy không nên kết luận rằng request line HTTP/1.1 *luôn* thiếu scheme.

### 6.2. HTTP/2 và HTTP/3

Với HTTP/2, thông tin thường được truyền bằng pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi&include=author
accept: application/json
~~~

HTTP/3 dùng các pseudo-header cùng ngữ nghĩa ở tầng HTTP dù phương thức vận chuyển trên QUIC khác HTTP/2. **:path** chứa path cùng query của target URI; fragment không được truyền trong :path.

### 6.3. Đổi path hay query có thể dẫn đến response khác

~~~text
GET /v1/books/42?include=author
GET /v1/books/42?include=publisher
GET /v1/books/99?include=author
~~~

Không thể suy chắc status code hay body chỉ từ URL. Trong một API điển hình, request thứ ba có thể lấy tài nguyên khác do path ID đổi; hai request đầu có thể nhận representation khác nhau do query đổi. Server vẫn phải xét method, quyền, header, trạng thái tài nguyên và logic xử lý.

## 7. Path/query liên quan thế nào đến HTTP cache và redirect?

### 7.1. Cache

Một HTTP cache thông thường dùng **request method và target URI** trong khóa chính để tra cứu response được cache; các request headers có thể ảnh hưởng lựa chọn biến thể qua **Vary** và các quy tắc cache khác.

~~~text
GET /books?category=java
GET /books?category=network
~~~

Hai request có **target URI khác nhau** nên không nên gộp cache entry chỉ vì chúng có cùng path. Ngược lại, nếu path và query giống nhau, vẫn phải xét những thông tin khác như **Vary**, Cache-Control, quyền truy cập và tính hợp lệ của response.

Thận trọng khi tự chuẩn hóa query:

~~~text
?tag=java&tag=http
?tag=http&tag=java
~~~

Hai chuỗi có thể được server diễn giải giống hoặc khác nhau. **RFC 3986 không khẳng định đổi thứ tự query parameter là phép biến đổi luôn giữ nguyên ý nghĩa**.

### 7.2. Redirect

Server có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/books/42?lang=vi
Content-Length: 0
~~~

**Location** chứa một URI reference mới. Khi theo redirect, client xác định URL đích rồi gửi request tiếp theo theo quy tắc status code và chính sách client. Path và query của URL mới có thể hoàn toàn khác request gốc. Redirect không đồng nghĩa đổi query ở phía client mà không tạo request mới.

Một **Location** chỉ gồm **?page=2** có thể giữ nguyên path của request URI và thay query khi resolve. Khi debug redirect, hãy kiểm tra URL gốc, header Location và URL cuối cùng sau resolution.

## 8. Đọc path và query bằng Java

### 8.1. java.net.URI phân tích từng thành phần

~~~java
import java.net.URI;

public class PathQueryDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.com/v1/books/42?lang=vi&include=author#reviews"
        );

        System.out.println("Path: " + uri.getPath());
        System.out.println("Raw path: " + uri.getRawPath());
        System.out.println("Query: " + uri.getQuery());
        System.out.println("Raw query: " + uri.getRawQuery());
        System.out.println("Fragment: " + uri.getFragment());
    }
}
~~~

Đầu ra mong đợi:

~~~text
Path: /v1/books/42
Raw path: /v1/books/42
Query: lang=vi&include=author
Raw query: lang=vi&include=author
Fragment: reviews
~~~

**getRawPath()** và **getRawQuery()** giữ nguyên chuỗi percent-encoded; các phương thức không có tiền tố **Raw** trả giá trị đã giải mã theo API URI. Lưu ý: **getQuery()** chỉ trả một chuỗi query, không tự sinh bản đồ các tham số **key/value** cho ứng dụng. Nếu query chứa **q=a%26b**, **getQuery()** có thể trả **q=a&b**; tách chuỗi đã decode bằng dấu **&** sẽ làm mất ranh giới dữ liệu ban đầu. Hãy dùng parser tham số theo đúng quy ước, dựa trên raw query nếu cần.

### 8.2. Tạo giá trị query với bộ mã hóa đúng quy ước

Ví dụ một API nhận query theo quy ước HTML form:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

public class QueryValueDemo {
    public static void main(String[] args) {
        String keyword = "java & http";
        String encoded = URLEncoder.encode(
            keyword,
            StandardCharsets.UTF_8
        );

        URI target = URI.create(
            "https://api.example.com/search?q=" + encoded
        );

        System.out.println(target);
        // https://api.example.com/search?q=java+%26+http
    }
}
~~~

**URLEncoder** được thiết kế cho **application/x-www-form-urlencoded**, vì vậy dấu cách thành dấu **+**. Không dùng bộ mã hóa này cho nguyên URL hoặc một path segment rồi mặc định rằng kết quả sẽ đúng trong mọi API. Nếu cần xây URL phức tạp, ưu tiên URI builder có phân biệt path segment và query value.

### 8.3. Tránh lỗi khi ghép path tương đối vào base URI

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?page=2");

System.out.println(target);
// https://api.example.com/v1/books/42?page=2
~~~

Nếu base bị đổi thành **https://api.example.com/v1** (không có dấu slash cuối), Java URI resolution có thể cho **https://api.example.com/books/42?page=2**. Đây là quy tắc relative reference, không phải lỗi query hay lỗi router.

## 9. Path variable và query parameter trong Spring Boot

Ở ứng dụng Java dùng Spring Web, hai khái niệm thường ánh xạ như sau:

- **@PathVariable** lấy giá trị từ các vị trí được định nghĩa trong **route template**.
- **@RequestParam** lấy tham số từ request parameters, thường bao gồm dữ liệu từ **query string**. Tùy framework và loại request, request parameters cũng có thể bao gồm dữ liệu form; không nên đồng nhất annotation này với mọi kiểu dữ liệu HTTP body.

Ví dụ một controller tối giản:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BookController {

    @GetMapping("/books/{bookId}")
    public String readBook(
        @PathVariable("bookId") long bookId,
        @RequestParam(name = "lang", defaultValue = "vi") String lang,
        @RequestParam(name = "include", required = false) String include
    ) {
        return "bookId=" + bookId
             + ", lang=" + lang
             + ", include=" + include;
    }
}
~~~

Với request:

~~~http
GET /books/42?lang=en&include=author HTTP/1.1
Host: localhost:8080
~~~

framework ánh xạ:

| Giá trị Java | Nguồn trong HTTP URL | Kết quả |
|---|---|---|
| **bookId** | Segment được route mẫu **/books/{bookId}** chấp nhận | **42** |
| **lang** | Query parameter **lang=en** | **en** |
| **include** | Query parameter **include=author** | **author** |

Nếu gọi **/books/42** mà không có tham số, **lang** nhận mặc định **vi** và **include** nhận **null** trong ví dụ. Nếu **bookId** không chuyển đổi được sang **long**, Spring có thể trả lỗi HTTP 400 theo xử lý mặc định/cấu hình ứng dụng.

**Phân biệt:** Dấu ngoặc nhọn **{bookId}** xuất hiện trong **route template của code**, không phải cú pháp “đặc biệt” được gửi nguyên trạng trong URL thực tế.

### Vị trí tham số là một phần của hợp đồng API

Nếu controller được định nghĩa **/books/{bookId}**, request:

~~~text
/books?bookId=42
~~~

không mặc nhiên khớp với route **/books/42**. Chỉ khi server có một route hoặc cơ chế ánh xạ khác tương ứng thì nó mới xử lý yêu cầu này. Truyền đúng tên **bookId** nhưng đặt ở query thay vì path vẫn có thể gây **404** hoặc kết quả khác.

## 10. Khi nào nên dùng path, khi nào nên dùng query?

Để thiết kế API dễ hiểu, có thể dùng bảng định hướng sau:

| Tình huống | Thường chọn | Ví dụ |
|---|---|---|
| Định danh một tài nguyên | Path | **/books/42** |
| Quan hệ cha - con | Path | **/users/7/orders/987** |
| Tập tài nguyên | Path | **/orders** |
| Lọc tập theo nhiều điều kiện | Query | **/orders?status=paid&year=2026** |
| Phân trang | Query | **/orders?page=3&size=20** |
| Sắp xếp | Query | **/orders?sort=createdAt,desc** |
| Chọn trường/biểu diễn mở rộng | Query, hoặc header theo hợp đồng | **/books/42?include=author** |
| Tìm kiếm | Query với endpoint tìm kiếm, hoặc API đặc thù | **/search?q=java** |

Bảng là **hướng dẫn thiết kế**, không phải ràng buộc của HTTP. Tài nguyên có thể được định danh bằng cả path và query. Không có phương pháp duy nhất đúng cho mọi API; điều quan trọng là hợp đồng nhất quán, được kiểm tra và có thể mở rộng.

### 10.1. Những câu hỏi nên trả lời trong đặc tả API

1. Path có yêu cầu dấu **/** cuối không? Route có phân biệt chữ hoa không?
2. Query nào bắt buộc, query nào có default? **Thiếu**, **rỗng** hoặc **trùng** sẽ xử lý ra sao?
3. Tham số có phân biệt chữ hoa/chữ thường không? Có hỗ trợ nhiều giá trị không?
4. Cách encode ký tự đặc biệt và Unicode là gì? Có dùng quy ước form encoding không?
5. Giá trị query ảnh hưởng tập kết quả, thứ tự, phân trang hoặc dạng representation thế nào?
6. Những trạng thái lỗi khi path không khớp, tài nguyên không có, tham số query không hợp lệ được mô tả ra sao?
7. Cache/proxy và chữ ký request xử lý thứ tự, duplicate parameter và normalization thế nào?

Đưa các quy tắc này vào API contract giúp client tránh lỗi định tuyến và tránh suy diễn từ ví dụ URL riêng lẻ.

## 11. Lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Có thể liên quan | Cách kiểm tra |
|---|---|---|
| **404 Not Found** | Path sai route, sai chữ hoa, khác dấu **/** cuối, tài nguyên không tồn tại | Log request target và route mapping |
| **400 Bad Request** | Query không hợp lệ, path variable sai định dạng, percent-encoding sai | Kiểm tra lỗi parser/validation, hợp đồng API |
| Kết quả lọc sai | Query parameter sai tên, giá trị rỗng, trùng, thứ tự hoặc encoding | In/log có chọn lọc raw query và giá trị đã parse |
| Phân trang lặp hoặc thiếu | Query **page**, **size**, **sort** không nhất quán | Xác định indexing, default, thứ tự sort ổn định |
| Cache trả dữ liệu không mong đợi | Cache key gộp query hoặc bỏ qua **Vary** | Kiểm tra target URI và cache directives |
| Route sai khi có dấu slash trong ID | Path segment encoding/decoding không đồng nhất | Kiểm tra proxy, container và router |
| Tham số chuyển sang fragment | Giá trị chứa **#** chưa encode | Dùng **%23** trong dữ liệu |
| Request sai sau redirect | **Location** tương đối thay path/query theo base khác dự kiến | Resolve Location rồi kiểm tra target URI cuối cùng |

**Không suy ra nguyên nhân chỉ từ status code**: 404 có thể đến từ tầng ứng dụng, gateway hoặc chính sách quyền; 400 có thể phản ánh nhiều lỗi đầu vào. Đọc thêm response body, headers và log phía server trong phạm vi cho phép.

### 11.1. Quy trình kiểm tra một URL bị lỗi

1. Lấy đúng URL đã tạo ra tại client, gồm cả **path**, **query**; bỏ thông tin bí mật trước khi chia sẻ.
2. Parse bằng công cụ URI thay vì tự cắt chuỗi. Kiểm tra scheme, authority, raw path, raw query và fragment.
3. Xác minh path có khớp route template và phân đoạn động không.
4. Xác minh query theo contract: tên, giá trị, lặp, mặc định, encoding và quy tắc parse.
5. Nếu có reverse proxy hoặc gateway, xem cách từng tầng decode và normalize path/query.
6. Khi request đã tới server, đối chiếu status code và response với method, headers, body và chính sách cache/redirect.

### 11.2. Thông tin nhạy cảm trong URL

Đặt mật khẩu, access token hoặc dữ liệu bí mật trong query có thể khiến chúng lộ qua log, lịch sử trình duyệt, công cụ giám sát hoặc những nơi URL được truyền tiếp. **Path cũng là một phần của URL và có thể bị ghi log**; chuyển bí mật từ query sang path không phải biện pháp bảo vệ. Hãy dùng HTTPS cùng cơ chế xác thực và truyền dữ liệu nhạy cảm được API thiết kế đúng.

## 12. Bài tập tự kiểm tra

### Bài 1 — Tách path và query

Cho URL:

~~~text
https://api.example.com:9443/users/7/orders?status=paid&page=2#recent
~~~

Hãy xác định path, query, fragment. Thành phần nào không đi vào HTTP request target?

**Đáp án:** Path **/users/7/orders**; query **status=paid&page=2**; fragment **recent**. Fragment không được gửi trong HTTP request target.

### Bài 2 — Tham số path và query

Cho mẫu route **/books/{bookId}** và query **lang=vi**. Với URL **/books/42?lang=vi**, giá trị của **bookId** và **lang** là gì?

**Đáp án:** **bookId=42** được lấy từ segment theo route template; **lang=vi** nằm trong query string.

### Bài 3 — Cùng path có chắc cùng target URI?

So sánh:

~~~text
/books?tag=java
/books?tag=http
~~~

**Đáp án:** Không. Hai request có cùng path **/books** nhưng query khác, vì vậy target URI khác. Server có thể trả dữ liệu và cache entry khác.

### Bài 4 — Encode ký tự đặc biệt

Người dùng tìm từ khóa **a&b#c**. Ứng dụng dùng query **q=value**; URL nào biểu diễn toàn bộ từ khóa?

~~~text
A. /search?q=a&b#c
B. /search?q=a%26b%23c
~~~

**Đáp án:** **B**. **%26** biểu diễn dấu **&** của dữ liệu; **%23** biểu diễn dấu **#** của dữ liệu. Trong A, chúng có thể bị hiểu là dấu phân cách tham số và fragment.

### Bài 5 — Query không bắt buộc là key=value

Chuỗi **https://example.com/options?debug** có hợp lệ về cú pháp URI không dù không có dấu **=**?

**Đáp án:** **Có.** Phần query trong URI không bắt buộc là danh sách key=value. Server quyết định diễn giải **debug** là cờ, tham số trống hay hình thức khác.

### Bài 6 — POST có thể có query không?

Một client gửi **POST /orders?dryRun=true** với body JSON. Tham số **dryRun** thuộc query hay body?

**Đáp án:** **dryRun=true** thuộc **query** trong target URI. JSON là body riêng của request. POST hoàn toàn có thể chứa cả query và body.

### Bài 7 — Trùng query parameter

So sánh **?tag=java&tag=http** với **?tag=java,http**. Có thể khẳng định hai cách luôn tương đương không?

**Đáp án:** **Không.** Cú pháp và parser của API quyết định có hỗ trợ danh sách lặp, phân tách bằng dấu phẩy hay giữ một giá trị.

### Bài 8 — Path segment có dấu /

Ứng dụng muốn truyền một ID chứa chuỗi **a/b** như **một path segment**. Viết thẳng **/files/a/b** có giữ nguyên ý nghĩa ID không?

**Đáp án:** Không chắc. Dấu **/** thô phân cách hai segment. Có thể cần encode **/** thành **%2F**, nhưng phải xác minh router/proxy có giữ và xử lý đúng encoded slash không. Một số API nên chọn thiết kế tham số khác để truyền loại ID này.

### Bài 9 — Query và cache

Cache có thể coi **GET /books?page=1** và **GET /books?page=2** là cùng một request chỉ vì path giống nhau không?

**Đáp án:** Không nên. Target URI gồm cả query; hai URI khác nhau. Cơ chế cache phải tuân thủ quy tắc về method, target URI, Vary và các chỉ thị cache tương ứng.

### Bài 10 — Tạo HTTP/1.1 request line

URL đầu vào:

~~~text
https://api.example.com/v1/books/42?include=author#summary
~~~

Hãy viết request line và Host header của GET trực tiếp đến origin server.

**Đáp án:**

~~~http
GET /v1/books/42?include=author HTTP/1.1
Host: api.example.com
~~~

Fragment **#summary** không được gửi.

### Bài 11 — Phân biệt missing query và empty query

Hai URL **https://example.com/books** và **https://example.com/books?** có chuỗi URI giống hệt nhau không?

**Đáp án:** Không. URL thứ nhất không có thành phần query; URL thứ hai có thành phần query rỗng. Ứng dụng có thể chọn xử lý giống nhau, nhưng không được khẳng định chúng luôn tương đương trong mọi phép so sánh, chữ ký hoặc cache.

### Bài 12 — Path thay đổi sau URI resolution

Base **https://api.example.com/v1/**, reference **books?page=2**. Sau khi resolve, path và query là gì?

**Đáp án:** URL **https://api.example.com/v1/books?page=2**; path là **/v1/books**, query là **page=2**. Việc resolve base ảnh hưởng path của URL cuối cùng nhưng không làm giá trị **page=2** trở thành một path segment.

## 13. Những điều cần ghi nhớ

~~~text
https://api.example.com/v1/books/42?lang=vi&include=author#reviews
                         |              |                       |
                         |              |                       +-- Fragment
                         |              +-------------------------- Query
                         +----------------------------------------- Path

HTTP request target (origin-form): /v1/books/42?lang=vi&include=author
~~~

**Path** là thành phần phân cấp trong URI và thường được framework dùng để chọn route hoặc định danh tài nguyên. **Query** là phần sau **?**, thường được API diễn giải thành các tham số lọc, tìm kiếm, phân trang hoặc lựa chọn biểu diễn. Nhưng cả **path và query** đều là thành phần của **target URI**; chỉ nhìn path không đủ để hiểu mọi request.

Khi viết HTTP client, hãy xây URL bằng parser/builder và encoder theo từng thành phần, tôn trọng contract về tham số rỗng/trùng và cẩn thận với encoded slash. Khi server trả lỗi, kiểm tra path và query trước khi phân tích tiếp method, status, header, body, cache hoặc redirect. Đây là kỹ năng nền tảng để thực hiện đúng hành trình HTTP request-response.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cấu trúc path/query, percent-encoding, URI reference và normalization.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, response status và semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, Host và dạng request target.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers và trường :path.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): primary cache key, Vary và quy tắc cache.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse, raw path/query, resolution.
- [Spring Framework — @PathVariable](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/uri-templates.html) và [@RequestParam](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/requestparam.html): cách ánh xạ path variable và request parameter.
