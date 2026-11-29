# Cấu trúc URL: scheme, host, port, path, query và fragment

Một URL có vẻ chỉ là một chuỗi ký tự, nhưng từng phần của nó có vai trò khác nhau trong hành trình HTTP request-response. Client cần biết **dùng giao thức nào**, **liên hệ server nào**, **qua cổng nào**, **yêu cầu tài nguyên nào** và **mang tham số gì**. Trình duyệt còn có thể dùng một phần của URL để điều hướng bên trong trang mà không gửi phần đó lên server.

Xét URL:

~~~text
https://shop.example.com:8443/products/books/42?lang=vi&view=full#reviews
~~~

Bài này giải phẫu URL HTTP(S) từ trái sang phải, giải thích ý nghĩa của từng thành phần trên đường truyền, cách đọc/ghép URL an toàn và cách kiểm tra trong Java. Đây là nền tảng để đọc chính xác request line, header, response, redirect, cache và lỗi giao tiếp giữa client với server.

**Mục tiêu học tập**

- Nhận diện và tách chính xác **scheme**, **host**, **port**, **path**, **query**, **fragment**.
- Phân biệt **authority** với **host**; hiểu vai trò của tên miền, cổng mặc định và HTTPS.
- Hiểu phần nào của URL có mặt trong HTTP request và phần nào được xử lý ở client.
- Phân biệt ký tự phân cách với dữ liệu cần percent-encode.
- Đọc và tạo URL trong Java; giải thích các trường hợp dễ nhầm khi debug API.

## 1. Bản đồ cấu trúc của URL HTTP(S)

Đối với URL HTTP(S) thường gặp, dạng tổng quát là:

~~~text
scheme://authority/path?query#fragment
~~~

Trong đó, authority thường có dạng:

~~~text
[userinfo@]host[:port]
~~~

Phần **userinfo** có trong cú pháp URI nhưng nên tránh khi xây URL HTTP vì dễ làm lộ thông tin đăng nhập và gây hiểu nhầm host. Đối với HTTP(S), thành phần host rất quan trọng; port có thể vắng mặt.

Áp dụng vào URL ví dụ:

| Thành phần | Giá trị | Ranh giới cú pháp | Vai trò |
|---|---|---|---|
| **scheme** | `https` | Trước `:` | Cho biết cơ chế HTTP qua TLS |
| **authority** | `shop.example.com:8443` | Sau `//`, trước dấu `/` đầu path, `?` hoặc `#` | Thông tin xác định điểm truy cập |
| **host** | `shop.example.com` | Bên trong authority | Tên host đích |
| **port** | `8443` | Sau dấu `:` phân cách port trong authority | Cổng mạng đích |
| **path** | `/products/books/42` | Sau authority, trước `?` hoặc `#` | Định danh đường dẫn mục tiêu |
| **query** | `lang=vi&view=full` | Sau dấu `?`, trước `#` | Thông tin bổ sung cho mục tiêu |
| **fragment** | `reviews` | Sau `#` | Phần tham chiếu do client xử lý |

Các dấu **:**, **//**, **?**, **#** ở đúng vị trí đóng vai trò phân cách. Bản thân chúng không phải là dữ liệu của các thành phần. Dấu **/** ở đầu path ngăn phần authority với path và cũng là ký tự trong path.

Một số URL hợp lệ có thể không chứa đầy đủ các phần tùy chọn:

~~~text
https://example.com
https://example.com/
https://example.com/search?q=http
https://example.com/manual#install
https://example.com:9443/api/v1
~~~

**Chú ý:** HTTP(S) URL là một trường hợp cụ thể của URI. Không áp dụng công thức có `//host` cho mọi scheme, chẳng hạn `mailto:help@example.com` hay `urn:isbn:9780134685991`.

## 2. Scheme: client sẽ dùng cơ chế truy cập nào?

**Scheme** đứng trước dấu hai chấm. Với HTTP request-response, hai scheme quan trọng nhất là:

| Scheme | Cơ chế thông thường | Port mặc định |
|---|---|---|
| `http` | HTTP không có bảo vệ TLS trực tiếp | **80** |
| `https` | HTTP qua kết nối bảo mật TLS | **443** |

Ví dụ:

~~~text
http://api.example.com/v1/items
https://api.example.com/v1/items
~~~

Hai URL này **khác scheme**, nên không được xem là cùng origin. HTTPS yêu cầu thiết lập kết nối an toàn và kiểm tra chứng chỉ theo cơ chế TLS tương ứng. Đổi chữ `http` thành `https` trong chuỗi không tự bảo đảm server đang hỗ trợ HTTPS tại địa chỉ đó.

Tên scheme **không phân biệt chữ hoa/chữ thường**. Tuy nhiên, khi biểu diễn URL nên dùng chữ thường cho nhất quán.

### Scheme không phải HTTP method

Scheme trả lời câu hỏi “**truy cập bằng cơ chế nào?**”; method như **GET**, **POST**, **PUT**, **DELETE** trả lời “**muốn thực hiện thao tác HTTP nào?**”. Cùng một URL HTTPS có thể xuất hiện trong nhiều request với các method khác nhau tùy hợp đồng API.

~~~http
GET /v1/items/42 HTTP/1.1
Host: api.example.com
~~~

~~~http
DELETE /v1/items/42 HTTP/1.1
Host: api.example.com
~~~

Hai request có cùng host và path nhưng ngữ nghĩa khác nhau do method khác nhau.

## 3. Authority và host: client liên hệ tên máy nào?

Trong URL HTTP(S):

~~~text
https://api.example.com:8443/orders
        └─────────── authority ──┘
        host = api.example.com
        port = 8443
~~~

**Authority** là phần lớn hơn, có thể gồm `userinfo`, `host`, `port`; **host** là một thành phần bên trong authority. Vì vậy, khi phân tích URL có port, không nên coi toàn bộ `api.example.com:8443` là host.

Host có thể là:

- **Tên miền:** `api.example.com`.
- **Địa chỉ IPv4:** `192.0.2.15`.
- **Địa chỉ IPv6:** `[2001:db8::15]` trong cú pháp URL.
- **Tên host cục bộ:** `localhost` khi kiểm thử trên máy phát triển.

~~~text
http://localhost:8080/health
http://192.0.2.15:8080/health
https://[2001:db8::15]:9443/health
~~~

Trong URL IPv6, ngoặc vuông dùng để bao địa chỉ IP có nhiều dấu `:`. Dấu `:` sau ngoặc vuông mới đánh dấu port. Dải `192.0.2.0/24` và `2001:db8::/32` là dải ví dụ dành cho tài liệu; các URL trên nhằm minh họa cú pháp.

### Host tác động thế nào đến hành trình request?

Thông thường, client phân giải tên miền để tìm địa chỉ mạng, sau đó mở kết nối tới endpoint thích hợp. Nhưng một IP có thể phục vụ nhiều tên miền hoặc nhiều website; trong HTTP, thông tin host/authority giúp server và reverse proxy xác định ứng dụng đích (*virtual hosting*).

Ở HTTP/1.1, request gửi thẳng đến origin server thường có:

~~~http
GET /orders HTTP/1.1
Host: api.example.com:8443
~~~

Với HTTP/2 và HTTP/3, authority thường được mang bằng pseudo-header **:authority**. Host có ý nghĩa ngay cả khi client đã biết IP dùng để kết nối.

### Tên miền và giới hạn tin cậy

Host không nên được xác định bằng cách kiểm tra chuỗi URL có chứa tên miền mong muốn hay không:

~~~text
https://trusted.example@untrusted.example/path
~~~

Ở đây, **untrusted.example** mới là host. **trusted.example** là userinfo, không phải tên miền cần kết nối. Với những ứng dụng nhận URL từ bên ngoài (gọi API hoặc redirect), cần parse URL thành các thành phần rồi xác thực scheme, host và port theo chính sách của ứng dụng.

Host cũng có thể chứa tên miền quốc tế hóa. Tùy tầng phần mềm, tên hiển thị Unicode có thể cần chuyển đổi qua quy tắc **IDNA** để dùng làm tên miền phù hợp trên hệ thống mạng. Đừng tự suy host bằng thao tác cắt chuỗi quanh dấu chấm hoặc dấu hai chấm.

## 4. Port: client kết nối qua cổng nào?

**Port** là số trong authority, đứng sau host và dấu `:`; ngoại trừ trường hợp host IPv6 có dấu ngoặc vuông để phân định rõ:

~~~text
https://api.example.com:9443/v1/items
https://[2001:db8::5]:9443/v1/items
~~~

Port cho biết cổng dịch vụ trên điểm kết nối đích. Khoảng giá trị cổng TCP/UDP được biểu diễn bằng số từ **0 đến 65535**; khả năng sử dụng từng cổng còn phụ thuộc hệ điều hành và dịch vụ. Port được cấu hình trong URL có thể khác cổng nội bộ của ứng dụng nếu có proxy hoặc gateway phía trước.

Nếu không chỉ rõ port, client sử dụng **port mặc định của scheme**:

~~~text
http://example.com/items        -> thường là port 80
https://example.com/items       -> thường là port 443
https://example.com:8443/items  -> port 8443
~~~

Khi xác định **origin** trong mô hình bảo mật web, ba yếu tố quan trọng là **scheme + host + port**. Vì vậy:

~~~text
https://example.com/items
https://example.com:443/items
~~~

thường tương đương về **origin** do port mặc định HTTPS là 443, dù hai chuỗi URL không giống hệt nhau. Nhưng:

~~~text
https://example.com:8443/items
https://example.com:9443/items
~~~

là **hai origin khác nhau** vì port khác nhau. Cùng tên miền không có nghĩa là cùng dịch vụ hoặc cùng quyền truy cập.

**Lỗi hay gặp:** backend chạy trên `localhost:8080`, client lại gọi `http://localhost` (ngầm dùng port 80), dẫn đến lỗi kết nối hoặc đến nhầm dịch vụ. Khi debug, hãy kiểm tra đồng thời scheme, host và port.

## 5. Path: mục tiêu cụ thể trong không gian địa chỉ của server

**Path** nằm sau authority và trước query/fragment:

~~~text
https://api.example.com/v1/users/42/orders
                       └────── path ──────┘
~~~

Ở API, path thường mã hóa thứ bậc tài nguyên:

~~~text
/v1/users
/v1/users/42
/v1/users/42/orders
/v1/users/42/orders/987
~~~

Ý nghĩa của path do server/router quy định. `/v1/users/42` không nhất thiết tương ứng với một thư mục và file vật lý trên ổ cứng.

### Segment và dấu gạch chéo

Các đoạn nằm giữa dấu `/` gọi là **path segment**. Ví dụ `/v1/users/42` có các segment `v1`, `users`, `42`. Dấu `/` thường quan trọng trong hệ thống định tuyến.

Cần phân biệt:

~~~text
/users/42
/users/42/
/Users/42
~~~

Chúng là các path khác nhau về mặt cú pháp. Server có thể chủ động ánh xạ chúng đến cùng tài nguyên hoặc trả redirect, nhưng client không được tự cho rằng ba URL luôn tương đương. Chữ hoa/chữ thường trong path có thể quan trọng.

### Path rỗng và path gốc

~~~text
https://example.com
https://example.com/
~~~

URL thứ nhất có path rỗng, URL thứ hai có path `/`. Với truy cập HTTP origin thông thường, client gửi request target `/` trong cả hai trường hợp nếu không có path/query khác. Tuy vậy, khi xử lý URI string hay so sánh ở các tầng khác, cần biết path rỗng và path `/` là hai dạng cú pháp riêng.

### Path và tham số không nhất thiết giống query

Trong API, `/orders/42` thường xác định đơn hàng cụ thể còn `/orders?status=paid` thường xác định truy vấn trên tập đơn hàng. Đây là **quy ước thiết kế ứng dụng**, không phải luật bắt buộc của giao thức HTTP: server mới là bên quyết định ý nghĩa.

## 6. Query: thông tin bổ sung sau dấu hỏi chấm

**Query** là phần sau `?` đầu tiên của URL (nếu có) và trước `#`:

~~~text
https://api.example.com/books?category=java&page=2&sort=title
                              └───────── query ─────────┘
~~~

Quy ước phổ biến là `key=value` và dùng `&` để phân cách các cặp, ví dụ:

| Key | Value | Ý nghĩa do ứng dụng quy định |
|---|---|---|
| `category` | `java` | Lọc thể loại |
| `page` | `2` | Phân trang |
| `sort` | `title` | Sắp xếp |

Tuy nhiên, **cú pháp URI không bắt buộc query phải là danh sách cặp key-value**. URL có thể có:

~~~text
https://example.com/search?q=http
https://example.com/filter?tag=java&tag=network
https://example.com/options?debug&empty=
https://example.com/resource?
~~~

Lưu ý:

- Query có thể có **key trùng nhau** (`tag=java&tag=network`). Server quyết định xử lý một hay nhiều giá trị.
- `debug` và `empty=` có thể được ứng dụng hiểu khác nhau.
- Dấu `?` cuối URL biểu thị **query rỗng**, khác về mặt cú pháp với việc không có thành phần query.
- Query là một phần của địa chỉ mục tiêu; cache, proxy hoặc cơ chế ký request có thể quan tâm đến query và thứ tự tham số.

**Query không đồng nghĩa với HTTP body.** Query nằm trong URL; body là dữ liệu riêng của thông điệp request. Một request POST vẫn có thể chứa query, và GET không cần phải có query.

### Query và nội dung nhạy cảm

Thông tin trong query dễ hiện diện trong log server, lịch sử trình duyệt, công cụ giám sát và các bản ghi khác. Tránh đưa password, access token hoặc bí mật vào URL. Dùng cơ chế xác thực thích hợp như header **Authorization** và áp dụng chính sách bảo vệ dữ liệu phù hợp.

### Query ảnh hưởng cache và content negotiation ra sao?

Với HTTP cache, hai URL khác query thường được xem là hai target khác nhau. Nhưng **cùng URL không bảo đảm luôn nhận cùng response**: method, header **Accept**, **Accept-Language**, quyền truy cập, thời điểm, metadata cache như **Vary** và trạng thái server cũng có thể thay đổi kết quả.

~~~http
GET /books/42?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Trong ví dụ, `lang=vi` thuộc query; `Accept: application/json` thuộc **request header**. Chúng có thể cùng ảnh hưởng biểu diễn response nhưng thuộc hai bộ phận khác nhau của request.

## 7. Fragment: phần sau dấu thăng dành cho client

**Fragment** là phần sau ký tự `#` đầu tiên trong URL:

~~~text
https://docs.example.com/http/urls#percent-encoding
                                  └── fragment ──┘
~~~

Với HTML, fragment thường định vị một phần tử có `id` tương ứng. Cách diễn giải fragment thực tế phụ thuộc loại tài nguyên và phần mềm xử lý, không phải mọi fragment đều có nghĩa là một section HTML.

Điểm cốt lõi khi học HTTP: **fragment không được đưa vào HTTP request target**. Ví dụ, mở hai URL:

~~~text
https://docs.example.com/http/urls#intro
https://docs.example.com/http/urls#examples
~~~

client thường gửi cùng request target:

~~~http
GET /http/urls HTTP/1.1
Host: docs.example.com
~~~

Trình duyệt có thể điều hướng đến hai vị trí khác nhau trong nội dung sau khi xử lý phản hồi. Nếu ứng dụng muốn server nhận thông số `section`, cần đưa nó vào path, query hoặc vị trí request được quy định, không thể trông chờ vào fragment.

### Dấu # là ký tự dữ liệu thì sao?

Nếu cần tìm kiếm đúng chuỗi `a#b`, không thể ghép thẳng:

~~~text
https://example.com/search?q=a#b
~~~

Khi đó `q=a` là query và `b` trở thành fragment. Cách biểu diễn dữ liệu `a#b` trong query là:

~~~text
https://example.com/search?q=a%23b
~~~

Đó là lý do cần hiểu **ký tự phân cách** trước khi ghép dữ liệu vào URL.

## 8. Percent-encoding: giữ nguyên ranh giới giữa dữ liệu và cú pháp

Trong URI, một số ký tự là phân cách có ý nghĩa đặc biệt. Khi ký tự cần dùng như **dữ liệu** thay vì dấu phân cách, hoặc chứa ký tự không thuộc tập ký tự được phép, cần mã hóa phù hợp theo dạng **%HH** (hex của từng byte).

Ví dụ:

| Dữ liệu | Dạng percent-encoded | Lý do |
|---|---|---|
| Dấu cách | `%20` | Không viết dấu cách thô trong URI chuẩn |
| `#` trong query | `%23` | `#` thô bắt đầu fragment |
| `&` trong giá trị query kiểu key-value | `%26` | `&` thường phân cách tham số |
| `/` trong một path segment | `%2F` | `/` thô phân cách segment |
| `%` là dữ liệu | `%25` | `%` mở đầu cú pháp percent-encoding |

Ví dụ với tên tiếng Việt:

~~~text
Từ khóa người dùng: cà phê
Giá trị query: c%C3%A0%20ph%C3%AA
URL: https://example.com/search?q=c%C3%A0%20ph%C3%AA
~~~

Các ký tự có dấu được chuyển thành byte UTF-8 rồi percent-encode. Với tên miền quốc tế hóa, quy trình còn có thể cần chuyển đổi tên host theo IDNA; cách xử lý tên miền **khác** với việc mã hóa path/query.

**Phân biệt dấu `+` và `%20`:** trong `application/x-www-form-urlencoded`, dấu cách thường được mã hóa thành `+`. Nhưng trong cú pháp URI tổng quát, `+` không đương nhiên có nghĩa là dấu cách; cách giải mã còn phụ thuộc định dạng dữ liệu và quy ước của ứng dụng.

**Không encode cả URL như một giá trị duy nhất.** Làm như thế có thể mã hóa cả `https://`, `/` chia path hay `?` mở query. Thay vào đó, xác định đúng thành phần đang xây (host, path segment, query value...), rồi mã hóa theo ngữ cảnh thành phần đó. Khi làm việc với URL từ bên ngoài, tránh decode nhiều lần hoặc tự chuẩn hóa `%2F` thành `/` vì có thể đổi cách định tuyến và phá chữ ký request.

## 9. URL được chuyển thành thông điệp HTTP như thế nào?

Xét:

~~~text
https://api.example.com:8443/v1/books/42?lang=vi#details
~~~

Một hành trình phổ biến gồm:

1. **Parse URL:** xác định scheme `https`, host `api.example.com`, port `8443`, path `/v1/books/42`, query `lang=vi`, fragment `details`.
2. **Thiết lập kết nối:** client xác định địa chỉ kết nối thích hợp, kết nối đến cổng tương ứng và thực hiện TLS cho HTTPS.
3. **Tạo HTTP request:** method, request target và header được xây từ yêu cầu của ứng dụng. Fragment không được đưa vào request target.
4. **Nhận HTTP response:** server trả status code, headers và có thể có body; client xử lý biểu diễn nhận được và fragment theo nhu cầu.

### HTTP/1.1

Khi gọi trực tiếp origin server, một request có thể như sau:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Trong trường hợp thông thường trên:

- Path cùng query tạo **request target** ở dạng *origin-form*.
- Host cùng port có trong header **Host**.
- Scheme được dùng để chọn cơ chế kết nối nhưng không được viết ở đầu origin-form request target.
- Fragment **#details** không xuất hiện trong request gửi đi.

HTTP/1.1 còn có các dạng request target khác theo từng trường hợp (chẳng hạn absolute-form với một số proxy). Không nên khẳng định rằng request line của HTTP/1.1 *luôn* thiếu scheme.

### HTTP/2 và HTTP/3

Trong HTTP/2, thông tin tương ứng thường được truyền bằng pseudo-header:

~~~http
:method: GET
:scheme: https
:authority: api.example.com:8443
:path: /v1/books/42?lang=vi
accept: application/json
~~~

HTTP/3 cũng dùng hệ pseudo-header có ngữ nghĩa tương tự dù vận chuyển thông điệp khác HTTP/2. Dấu `#` và fragment không nằm trong `:path`.

### Bảng đối chiếu URL và HTTP

| Thông tin | Nơi xuất hiện trong URL | Khi gửi HTTP |
|---|---|---|
| Scheme | `https` | Xác định kiểu kết nối; HTTP/2+ có `:scheme` |
| Host + port | Authority | HTTP/1.1 `Host`; HTTP/2+ `:authority` |
| Path | `/v1/books/42` | Request target hoặc `:path` |
| Query | `lang=vi` | Đi cùng path trong request target hoặc `:path` |
| Fragment | `details` | Không gửi trong request target |
| Method | Không phải bộ phận URL | `GET`, `POST`, `DELETE`... |
| Status code | Không phải bộ phận URL | Thuộc HTTP response |

## 10. URL tương đối và giải quyết theo base

Trong HTML, API client hay cấu hình đường dẫn, bạn thường gặp một **URI reference** tương đối thay vì URL đầy đủ.

Cho base:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | Kết quả resolve |
|---|---|
| `headers.html` | `https://docs.example.com/guide/http/headers.html` |
| `../urls.html` | `https://docs.example.com/guide/urls.html` |
| `/assets/logo.svg` | `https://docs.example.com/assets/logo.svg` |
| `?lang=vi` | `https://docs.example.com/guide/http/intro.html?lang=vi` |
| `#examples` | `https://docs.example.com/guide/http/intro.html#examples` |
| `//cdn.example.com/app.js` | `https://cdn.example.com/app.js` |

Reference có `//` thay authority nhưng giữ scheme từ base. Reference bắt đầu bằng `/` thay path từ gốc authority. `../` đi lên một mức theo thuật toán resolve; chỉ có `#` thay fragment.

**Dấu `/` cuối base rất quan trọng:**

~~~text
Base A: https://api.example.com/v1/
Resolve "books/42" -> https://api.example.com/v1/books/42

Base B: https://api.example.com/v1
Resolve "books/42" -> https://api.example.com/books/42
~~~

Ở base B, phân đoạn `v1` được xem như tên phần tử cuối để thay thế khi resolve reference tương đối. Đây là lỗi thường gặp khi cấu hình API base URL.

## 11. Đọc cấu trúc URL bằng Java

Java cung cấp **java.net.URI** để parse và thao tác trên URI; lớp **java.net.http.HttpRequest** sử dụng URI khi tạo request.

Ví dụ phân tích từng thành phần mà **không gửi request mạng**:

~~~java
import java.net.URI;

public class UrlStructureDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://shop.example.com:8443/products/books/42"
            + "?lang=vi&view=full#reviews"
        );

        System.out.println("Scheme   : " + uri.getScheme());
        System.out.println("Authority: " + uri.getRawAuthority());
        System.out.println("Host     : " + uri.getHost());
        System.out.println("Port     : " + uri.getPort());
        System.out.println("Path     : " + uri.getRawPath());
        System.out.println("Query    : " + uri.getRawQuery());
        System.out.println("Fragment : " + uri.getRawFragment());
    }
}
~~~

Kết quả:

~~~text
Scheme   : https
Authority: shop.example.com:8443
Host     : shop.example.com
Port     : 8443
Path     : /products/books/42
Query    : lang=vi&view=full
Fragment : reviews
~~~

**Giải thích API:**

- `getPort()` trả `-1` nếu URL không chỉ rõ port; nó **không tự trả 443** chỉ vì scheme là `https`.
- `getRawPath()`, `getRawQuery()`, `getRawFragment()` giữ các chuỗi percent-encoded; `getPath()`, `getQuery()`, `getFragment()` cho phần đã giải mã tương ứng.
- `getHost()` có thể là `null` nếu URI không có host đúng dạng mà Java nhận diện; cần kiểm tra giá trị khi ứng dụng yêu cầu HTTP(S) URL hợp lệ.
- `java.net.URI` là mô hình cú pháp URI, không kiểm tra URL đó có trỏ tới một server đang hoạt động hay không.

### Resolve URL tương đối trong Java

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI target = base.resolve("books/42?page=2");

System.out.println(target);
// https://api.example.com/v1/books/42?page=2
~~~

### Dữ liệu người dùng trong query

Giả sử từ khóa đầu vào là `java & http`. Ghép trực tiếp vào `?q=` có thể làm `&` trở thành dấu phân cách tham số. Với ứng dụng sử dụng quy ước query kiểu form, có thể mã hóa **giá trị** như sau:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String keyword = "java & http";
String encoded = URLEncoder.encode(keyword, StandardCharsets.UTF_8);
URI target = URI.create("https://example.com/search?q=" + encoded);

System.out.println(target);
// https://example.com/search?q=java+%26+http
~~~

Ví dụ này dùng **application/x-www-form-urlencoded**: dấu cách thành `+`, dấu `&` là dữ liệu thành `%26`. Server phải giải mã theo cùng quy ước. **URLEncoder không phải bộ mã hóa chung cho mọi URL**: đừng dùng nó cho nguyên chuỗi `https://...`, host hay mọi path segment. Với các quy ước API khác, hãy dùng URI builder hoặc bộ mã hóa đúng ngữ cảnh.

## 12. Chẩn đoán lỗi URL theo từng thành phần

Khi một HTTP request thất bại, cách phân tích hiệu quả là tách URL trước rồi liên hệ từng phần với tầng có khả năng gây lỗi.

| Hiện tượng | Thành phần nên kiểm tra | Ví dụ nguyên nhân |
|---|---|---|
| Không kết nối được | Scheme, host, port | Sai port; service chưa lắng nghe; DNS chưa phân giải |
| Lỗi TLS/chứng chỉ | Scheme, host, kết nối | HTTPS chưa được cấu hình phù hợp; chứng chỉ không hợp lệ với host |
| `404 Not Found` | Path, router, query nếu API dùng | Sai version `/v1`; thiếu segment; router phân biệt dấu `/` cuối |
| API lọc sai hoặc không có dữ liệu | Query và cách encode | Tham số sai tên, lặp tham số, `&` chưa encode |
| URL mở được nhưng không nhảy đến section | Fragment, nội dung nhận về | Không có element tương ứng, fragment không phù hợp với biểu diễn |
| Redirect đến URL ngoài dự tính | `Location` và base URI | Resolve reference tương đối theo base không như mong đợi |
| Cache trả nội dung không như kỳ vọng | Target URI, headers, cache directives | Query hoặc header liên quan đến biến thể biểu diễn được xử lý khác dự tính |

Một response **404** chưa đủ để kết luận path sai; server có thể chủ động trả 404 theo logic ứng dụng hoặc bảo mật. Tương tự, thay đổi URL không phải cách duy nhất để sửa lỗi: cần xem method, status code, headers và body để hiểu đầy đủ request-response.

### Bốn nhầm lẫn quan trọng

1. **Host không phải authority:** `example.com:8443` gồm host và port; IPv6 cần ngoặc vuông.
2. **Query không phải fragment:** `?page=2` đi cùng mục tiêu HTTP; `#intro` không được gửi trong request target.
3. **Path không phải đường dẫn file:** đó là không gian định danh/định tuyến do server điều khiển.
4. **URL không phải toàn bộ request:** method, headers, body và chính sách server còn quyết định kết quả.

## 13. Thực hành và đáp án

### Câu 1 — Tách một URL

Cho:

~~~text
https://media.example.com:9443/videos/2026/intro.mp4?quality=hd&lang=vi#chapter-2
~~~

Hãy ghi lại scheme, host, port, path, query, fragment. Phần nào không được gửi trong HTTP request target?

**Đáp án:** scheme `https`; host `media.example.com`; port `9443`; path `/videos/2026/intro.mp4`; query `quality=hd&lang=vi`; fragment `chapter-2`. Fragment không được gửi trong request target.

### Câu 2 — Port mặc định

Các URL sau có cùng origin không?

~~~text
A. https://example.com/items
B. https://example.com:443/items
C. https://example.com:8443/items
D. http://example.com/items
~~~

**Đáp án:** A và B cùng origin theo scheme, host và port hiệu dụng. C khác port; D khác scheme (và port mặc định).

### Câu 3 — Ký tự phân cách trong query

Người dùng nhập từ khóa `a&b#c`. Ứng dụng muốn đưa **toàn bộ chuỗi đó** vào giá trị của tham số `q`. Cách nào đúng?

~~~text
A. /search?q=a&b#c
B. /search?q=a%26b%23c
~~~

**Đáp án:** B. Trong A, dấu `&` thường bị xử lý như dấu ngăn tham số và `#` mở fragment.

### Câu 4 — Từ URL đến request HTTP

Cho:

~~~text
https://api.example.com:8443/orders/42?detail=true#history
~~~

Hãy viết request line và header **Host** cho HTTP/1.1, giả sử client truy cập origin server bằng method GET.

**Đáp án:**

~~~http
GET /orders/42?detail=true HTTP/1.1
Host: api.example.com:8443
~~~

Không đưa `#history` vào request line.

### Câu 5 — Resolve base URL

Cho base `https://api.example.com/v2/products/`. Khi resolve `../orders/42?page=1`, URL kết quả là gì?

**Đáp án:** `https://api.example.com/v2/orders/42?page=1`. `../` đưa path từ thư mục `products/` lên `v2/`.

### Câu 6 — Phân biệt phần request và response

Một client gửi GET đến `/books/42?lang=vi` với header `Accept: application/json` và nhận **200 OK** cùng body JSON. Các thông tin nào thuộc URL, request header, response status, response body?

**Đáp án:** `/books/42` là path; `lang=vi` là query, cả hai thuộc URL/request target; `Accept: application/json` là request header; `200 OK` là response status; JSON là response body. URL tự nó không quyết định status code hay định dạng body.

## 14. Tổng kết cấu trúc cần ghi nhớ

Khi đọc một URL HTTP(S), hãy dùng thứ tự:

~~~text
scheme://host:port/path?query#fragment
  |       |    |    |     |      |
  |       |    |    |     |      +-- Fragment: client xử lý
  |       |    |    |     +--------- Query: tham số mục tiêu
  |       |    |    +--------------- Path: tài nguyên/route
  |       |    +-------------------- Port: cổng kết nối
  |       +------------------------- Host: tên máy/địa chỉ IP
  +--------------------------------- Scheme: cơ chế truy cập
~~~

Thực tế, **host và port nằm trong authority**; scheme + host + port xác định origin trong mô hình web. **Path và query** được dùng để tạo request target; **fragment** thường chỉ được xử lý phía client. Khi gặp lỗi, hãy tách đúng các phần URL trước, rồi mới xét method, headers, body, status code và cơ chế kết nối của HTTP.

### Tài liệu tham khảo

- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cú pháp URI, các thành phần, percent-encoding và resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, method, representation, content negotiation và redirect.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers `:scheme`, `:authority`, `:path`.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): cách parse, lấy component và resolve.
