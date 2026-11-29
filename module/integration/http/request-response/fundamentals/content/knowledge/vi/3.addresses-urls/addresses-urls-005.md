# Đường dẫn tuyệt đối, tương đối và URL cơ sở

Giả sử một trang tài liệu đang mở tại **https://docs.example.com/guide/http/intro.html**. Trong trang có liên kết **../urls.html**. Khi người dùng nhấn liên kết, trình duyệt sẽ đi đến đâu? Nếu API client được cấu hình base URL **https://api.example.com/v1** rồi gọi **books/42**, liệu request có đi tới **/v1/books/42** không?

Để trả lời chính xác, cần hiểu ba khái niệm: **URI/URL tuyệt đối**, **URI reference tương đối** và **URL cơ sở (base URL/base URI)**. Cùng một reference có thể trỏ đến những đích khác nhau tùy base. Quy tắc này tác động trực tiếp đến link trên website, file tĩnh, HTTP redirect, API client, HTTP request target, cache và lỗi định tuyến.

Bài học thuộc chương **Địa chỉ và URL** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung tập trung vào cơ chế định vị tài nguyên để client giao tiếp đúng ngữ nghĩa trong hành trình HTTP request-response.

**Mục tiêu học tập**

- Phân biệt **absolute URI**, **đường dẫn bắt đầu bằng /**, **đường dẫn tương đối**, **reference bắt đầu bằng //**, query-only và fragment-only.
- Giải thích base URI và tính kết quả **resolve** theo RFC 3986.
- Hiểu vai trò của dấu **/** cuối base, các phân đoạn **.**, **..**, query và fragment.
- Nhận diện cách trình duyệt, header **Location** của HTTP redirect và Java xử lý relative reference.
- Biết cách tránh lỗi ghép chuỗi URL, encode sai thành phần, redirect không mong muốn và kiểm tra quyền truy cập dựa trên path chưa chuẩn hóa.
- Tự tính được URL đích, sau đó liên hệ với HTTP request thực tế.

## 1. “Tuyệt đối” và “tương đối” đang nói về điều gì?

Trong hội thoại kỹ thuật, “đường dẫn tuyệt đối” có thể chỉ **path tuyệt đối** hoặc **URL tuyệt đối**, nhưng hai cách gọi này không đồng nhất.

| Dạng | Ví dụ | Đã có scheme? | Cần base để xác định URL HTTP đầy đủ? |
|---|---|---|---|
| **Absolute URI/URL** | **https://api.example.com/v1/books/42** | Có: https | **Không** |
| **Path-absolute reference** | **/v1/books/42** | Không | **Có**, cần scheme và authority |
| **Path-relative reference** | **books/42**, **../books/42** | Không | **Có**, cần vị trí base |
| **Network-path reference** | **//cdn.example.com/app.js** | Không | **Có**, cần scheme từ base |
| **Query-only reference** | **?lang=vi** | Không | **Có**, giữ path từ base |
| **Fragment-only reference** | **#examples** | Không | **Có**, giữ các phần phù hợp của base |

**Absolute URI** có một scheme đứng đầu, ví dụ **https:**. Với HTTP(S), URL tuyệt đối thường có dạng:

~~~text
scheme://authority/path?query#fragment

https://api.example.com:8443/v1/books/42?lang=vi#details
~~~

Reference bắt đầu bằng **/** chỉ tuyệt đối **trong không gian path của một authority hiện tại**; nó chưa nói dùng HTTPS hay HTTP, cũng chưa nói liên hệ hostname nào.

~~~text
/v1/books/42
~~~

Khi base là **https://api.example.com/docs/intro.html**, reference trên trỏ tới **https://api.example.com/v1/books/42**. Khi base thuộc **https://other.example.net/**, nó trỏ tới **https://other.example.net/v1/books/42**.

> **Phân biệt với filesystem:** Đường dẫn **/var/log/app.log** có thể là đường dẫn tuyệt đối của hệ điều hành Unix, nhưng trong URL **https://example.com/var/log/app.log**, path là một tên trong không gian URI do server quyết định. Không thể suy ra server đang dùng một file vật lý tương ứng.

### Thuật ngữ URI reference trong chuẩn

RFC 3986 dùng thuật ngữ **URI reference**, bao gồm **URI** và **relative reference**. Absolute URI có scheme; relative reference thì không. Cách nói “URL tương đối” rất thường gặp trong phát triển web, nhưng về mặt chuẩn xác hơn nên hiểu là **URI reference tương đối có thể được resolve thành URL** khi biết base.

Một URI như **urn:isbn:9780134685991** là absolute URI vì có scheme **urn**, nhưng không phải một URL HTTP có host để HTTP client kết nối. Trong bài này, các ví dụ resolve chủ yếu dùng base URL **HTTP(S)**.

## 2. URL cơ sở (base URI) dùng để làm gì?

**Base URI** là địa chỉ đầy đủ làm ngữ cảnh để giải một relative reference. Phép tính này gọi là **URI reference resolution**.

~~~text
Base URI:   https://docs.example.com/guide/http/intro.html
Reference:  ../urls.html
Result:     https://docs.example.com/guide/urls.html
~~~

Không thể biết chính xác đích của **../urls.html** nếu chỉ nhìn mỗi chuỗi đó. Cần base vì **..** có nghĩa “lùi một mức trong đường dẫn đang được dùng để resolve”, không phải “lùi một thư mục tùy ý trên filesystem”.

### Một base có những thành phần nào?

Xét:

~~~text
https://docs.example.com/guide/http/intro.html?lang=vi#top
~~~

| Thành phần | Giá trị |
|---|---|
| Scheme | https |
| Authority/host | docs.example.com |
| Path | /guide/http/intro.html |
| Query | lang=vi |
| Fragment | top |

Khi resolve, scheme và authority của base thường được kế thừa nếu reference không ghi các phần đó. Path mới được tính theo dạng reference. Query được giữ hay thay tùy reference; **fragment của base không được tự động kế thừa**.

Nếu reference có **scheme riêng**, ví dụ **https://api.example.net/books**, nó đã là absolute URI và không cần “nối thêm” path hoặc host của base.

### Base đến từ đâu?

Base không phải lúc nào cũng được lập trình viên viết ngay cạnh relative reference. Nó có thể đến từ:

- **Địa chỉ tài liệu** đang được mở trên trình duyệt.
- Một thẻ **HTML base** do trang khai báo.
- **URI của request** mà server trả một redirect với **Location** tương đối.
- **Base URL cấu hình** của API client hoặc router.
- Tham số **base URI** truyền trực tiếp cho hàm resolve trong thư viện.

Khi gặp một URL tương đối “đi sai chỗ”, câu hỏi đầu tiên nên là: **Phần mềm thực sự đang dùng base URI nào?**

## 3. Phân loại reference qua ký tự đầu tiên

Cho base:

~~~text
https://docs.example.com/guide/http/intro.html?lang=vi#top
~~~

Các reference sau có ý nghĩa khác nhau:

| Reference | Kết quả sau khi resolve | Diễn giải |
|---|---|---|
| **headers.html** | https://docs.example.com/guide/http/headers.html | Thay phân đoạn cuối của path base |
| **./headers.html** | https://docs.example.com/guide/http/headers.html | **.** chỉ thư mục hiện tại |
| **../urls.html** | https://docs.example.com/guide/urls.html | **..** lùi một mức |
| **/assets/site.css** | https://docs.example.com/assets/site.css | Bắt đầu từ path gốc của authority |
| **//cdn.example.net/app.js** | https://cdn.example.net/app.js | Thay authority, kế thừa scheme |
| **?lang=en** | https://docs.example.com/guide/http/intro.html?lang=en | Giữ path, thay query |
| **#examples** | https://docs.example.com/guide/http/intro.html?lang=vi#examples | Giữ path/query, thay fragment |
| **https://api.example.net/v2** | https://api.example.net/v2 | Absolute URI tự xác định đích |

Quan sát ba dấu mở đầu dễ nhầm:

- **/**: path-absolute, giữ scheme và authority.
- **//**: network-path reference, dùng authority mới nhưng **kế thừa scheme**.
- **https://**: absolute URI, tự có scheme và authority.

Reference **//cdn.example.net/app.js** đôi khi được gọi là *protocol-relative URL*; cách nói chính xác hơn là **network-path reference** hoặc **scheme-relative reference**. Vì nó kế thừa scheme, dùng nó trên trang HTTP có thể tạo kết nối HTTP; thường nên ghi rõ **https://** khi tài nguyên yêu cầu HTTPS.

## 4. Quy tắc cốt lõi khi resolve path tương đối

Với base có authority, cách hiểu thông dụng là: **thay phân đoạn cuối của path base bằng reference tương đối, rồi loại bỏ các phân đoạn dấu chấm theo thuật toán chuẩn**.

Ví dụ:

~~~text
Base:      https://example.com/a/b/page.html
Reference: css/site.css

Phần thư mục của base: /a/b/
Ghép reference:        /a/b/css/site.css
Kết quả:               https://example.com/a/b/css/site.css
~~~

Tại sao không giữ **page.html**? Vì khi reference là relative path không bắt đầu bằng **/**, thuật toán gộp vào path của base theo quy tắc thay phân đoạn cuối. Trường hợp base là một URL có dấu **/** cuối, phân đoạn cuối là rỗng và reference được gộp vào sau dấu **/** đó.

### 4.1. Dấu / cuối base thay đổi kết quả

Đây là lỗi rất thường gặp trong cấu hình API:

~~~text
Base A:     https://api.example.com/v1/
Reference:  books/42
Result:     https://api.example.com/v1/books/42

Base B:     https://api.example.com/v1
Reference:  books/42
Result:     https://api.example.com/books/42
~~~

**Base A** kết thúc bằng **/**, nên **v1/** được xem như path thư mục để thêm **books/42**. **Base B** không có dấu **/** cuối, nên phân đoạn **v1** là phân đoạn cuối bị thay khi resolve reference tương đối.

Đây là **quy tắc cú pháp**; nó không xem xét liệu **/v1** “trông giống thư mục” hay “trông giống endpoint API” trong business logic.

### 4.2. Relative reference không phụ thuộc ý nghĩa của tên file

~~~text
Base:      https://example.com/v1/users/42
Reference: orders
Result:     https://example.com/v1/users/orders
~~~

Dù **42** là ID người dùng trong API, thuật toán URI không biết điều đó. Nó thay **42** bằng **orders**, chứ không mặc định tạo **/v1/users/42/orders**.

Muốn tạo path sau ID, chọn base có dấu **/** phù hợp hoặc ghi reference từ root một cách rõ ràng.

## 5. Dấu chấm . và .. được xử lý thế nào?

Trong path, **.** và **..** là các **dot segments** đặc biệt khi resolve URI:

- **.** trỏ đến vị trí path hiện tại.
- **..** lùi một mức.
- Quá trình chuẩn hóa path loại bỏ những dot segments tương ứng.

Cho base:

~~~text
https://docs.example.com/guide/http/intro.html
~~~

| Reference | Result |
|---|---|
| **./headers.html** | https://docs.example.com/guide/http/headers.html |
| **../urls.html** | https://docs.example.com/guide/urls.html |
| **../../index.html** | https://docs.example.com/index.html |
| **./examples/../headers.html** | https://docs.example.com/guide/http/headers.html |
| **../../../home.html** | https://docs.example.com/home.html |

Ở ví dụ cuối, đi lên quá root không làm path vượt sang một “thư mục cha của hostname”; thuật toán loại bỏ dot segments dẫn tới path ở root của authority.

### Không được nhầm dot segments với chuỗi dữ liệu thông thường

Các ví dụ sau **không tương đương trong mọi môi trường**:

~~~text
/a/b/../c
/a/c
/a/%2E%2E/c
~~~

RFC có các quy tắc chuẩn hóa liên quan dot segments và ký tự percent-encoded. Nhưng proxy, web server, router, chương trình ứng dụng hoặc bộ kiểm tra quyền truy cập có thể giải mã ở những bước khác nhau. Với logic bảo mật, **đừng tự kết luận rằng mọi biến thể encoded đều được diễn giải giống nhau**.

Dấu **/** được percent-encode thành **%2F** khi cần biểu diễn như dữ liệu trong một segment; decode trước khi định tuyến có thể làm thay đổi ranh giới segment. Nên dùng URI builder theo ngữ cảnh và chính sách canonicalization thống nhất ở các lớp.

### Phần query không phải nơi áp dụng dot-segment resolution

Xét:

~~~text
Base:      https://example.com/a/b/page
Reference: ../search?next=/x/../y
Result:     https://example.com/a/search?next=/x/../y
~~~

**../** trong path reference được resolve. Nhưng **/x/../y** bên trong **query value** không bị xem như các phân đoạn path của target; nó là dữ liệu query. Nếu ứng dụng dùng giá trị **next** làm URL khác, đó là **một phép xử lý URL thứ hai**, cần quy tắc riêng.

## 6. Query-only, fragment-only và reference rỗng

Đừng chỉ học mỗi **../**. HTTP API và browser thường dùng các reference chỉ thay query hoặc fragment.

Cho base:

~~~text
https://example.com/catalog/items?page=1#top
~~~

| Reference | Kết quả | Lý do |
|---|---|---|
| **?page=2** | https://example.com/catalog/items?page=2 | Giữ path, thay query |
| **#details** | https://example.com/catalog/items?page=1#details | Giữ path và query, thay fragment |
| **?page=2#results** | https://example.com/catalog/items?page=2#results | Thay query và fragment |
| **items?page=2** | https://example.com/catalog/items?page=2 | Thay phân đoạn cuối bằng **items** |
| **(reference rỗng)** | https://example.com/catalog/items?page=1 | Giữ path/query, không kế thừa fragment |

Trong cú pháp URI, **không có query** và **query rỗng** là hai trạng thái khác nhau. Tương tự, không có fragment khác với một fragment rỗng.

~~~text
https://example.com/catalog/items
https://example.com/catalog/items?
https://example.com/catalog/items#
~~~

Các chuỗi trên khác nhau về cấu trúc dù ứng dụng có thể xử lý giống nhau. Không nên tự xóa dấu **?** hoặc **#** khỏi URL trong quá trình ký request, làm cache key hoặc so sánh bảo mật nếu không có quy tắc cụ thể.

### Fragment không gửi đến server

Khi người dùng mở:

~~~text
https://docs.example.com/guide/http.html#examples
~~~

request HTTP/1.1 truy cập origin server thường có:

~~~http
GET /guide/http.html HTTP/1.1
Host: docs.example.com
~~~

**#examples** phục vụ diễn giải ở phía user agent, không nằm trong request target. Nếu muốn server nhận **section=examples**, ứng dụng phải đưa nó vào path, query, header hoặc body theo hợp đồng API, thay vì dùng fragment.

## 7. Reference bắt đầu bằng / và // liên quan đến origin ra sao?

**Root-relative path** như:

~~~text
/static/app.css
~~~

kế thừa scheme, host và port từ base. Do đó, với base **https://docs.example.com/manual/page.html**, nó trỏ tới **https://docs.example.com/static/app.css**.

Nhưng **network-path reference**:

~~~text
//cdn.example.net/static/app.css
~~~

kế thừa scheme và dùng **authority mới** là **cdn.example.net**. Với base HTTPS, kết quả là **https://cdn.example.net/static/app.css**. Đây là một **origin khác** nếu host khác, dù cùng scheme và port.

### Origin được tính như thế nào?

Với HTTP(S), origin về cơ bản là bộ ba:

~~~text
(scheme, host, effective port)
~~~

Ví dụ **https://docs.example.com/guide/page** và **https://docs.example.com/assets/logo.png** có cùng origin nếu cả hai dùng port hiệu dụng 443. Nhưng **https://cdn.example.net/logo.png** khác origin. Khi đổi base hoặc dùng network-path reference, browser có thể chịu các chính sách như CORS, CSP hoặc mixed content tùy loại tài nguyên.

**Không nên tin rằng mọi relative reference luôn giữ nguyên origin.** Reference bắt đầu bằng **//** có thể đổi host; một URI tuyệt đối có thể đổi cả scheme, host và port.

## 8. Base URL trong HTML: tại sao link có thể đi sai?

Nếu trang HTML không khai báo base khác, relative URL thường được giải dựa vào URL của tài liệu:

~~~text
Document URL: https://docs.example.com/guide/http/intro.html
Link href:    headers.html
Destination:  https://docs.example.com/guide/http/headers.html
~~~

Một trang HTML có thể khai báo thẻ **base**:

~~~html
<head>
  <base href="https://static.example.net/assets/">
</head>
<body>
  <img src="logo.svg" alt="Logo">
</body>
~~~

Trong trường hợp này, **logo.svg** được resolve thành **https://static.example.net/assets/logo.svg**, chứ không dùng thư mục của URL tài liệu.

Quy tắc HTML hiện hành dùng **base href đầu tiên hợp lệ** để xác định document base URL cho các reference liên quan. Thẻ base ảnh hưởng đến nhiều relative URL trong tài liệu, nên đặt hoặc thay đổi nó cần cân nhắc kỹ.

### Những lỗi HTML thường gặp

1. Trang chuyển từ **/guide/** sang **/guide/page.html** nhưng giữ link **assets/site.css**, khiến đường dẫn resolve sang nơi khác.
2. Thẻ **base href** được cấu hình khác trên môi trường phát triển và production.
3. Reference **//cdn.example.net/lib.js** kế thừa scheme HTTP của trang cũ, trong khi tài nguyên mong đợi HTTPS.
4. Link chứa **#section** vẫn liên quan document base URL; nếu base trỏ sang một tài liệu khác, trình duyệt có thể tạo navigation tới URL của tài liệu đó.

Khi debug trong browser, hãy kiểm tra cả **document URL**, **document.baseURI** và URL cuối cùng sau resolution; đọc mỗi giá trị thuộc tính **href** là chưa đủ.

## 9. Base URL trong HTTP redirect

HTTP response chuyển hướng có thể chứa header **Location**. Theo HTTP semantics, **Location** có thể là một **URI reference**, bao gồm reference tương đối. Khi cần, client resolve nó theo **target URI của request liên quan**.

Ví dụ:

~~~text
Request URL:
https://api.example.com/v1/old/42
~~~

Server trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: ../books/42
Content-Length: 0
~~~

Kết quả resolve:

~~~text
Base:       https://api.example.com/v1/old/42
Location:   ../books/42
Resolved:   https://api.example.com/v1/books/42
~~~

Nếu client được cấu hình theo redirect, nó có thể gửi request tiếp theo đến URL đã resolve. **308 Permanent Redirect** giữ method khi redirect. Các mã **301**, **302**, **303**, **307**, **308** có những quy tắc riêng về cách client xử lý method và chuyển hướng; không nên coi chúng hoàn toàn tương đương.

### Redirect khác với nối đường dẫn

**Location: /v2/books/42** giữ scheme/authority hiện tại và thay path từ root. **Location: https://other.example.net/books/42** chỉ đến một absolute URL khác. **Location: //other.example.net/books/42** thay authority nhưng giữ scheme của request URI.

Không phải mọi redirect đều an toàn để tự động đi theo. Khi URL đích có thể đến từ dữ liệu bên ngoài, cần kiểm tra chính sách scheme, host, port và việc chuyển tiếp credentials; không nên mặc định gửi token sang bất kỳ origin nào có trong Location.

Header **Content-Location** không có cùng ý nghĩa điều hướng như **Location**. Nó liên quan đến representation và cần được xử lý theo ngữ nghĩa riêng trong HTTP.

## 10. Base URL trong API client và Java

Các ứng dụng tích hợp HTTP thường có base URL:

~~~text
https://api.example.com/v1/
~~~

rồi dùng các reference như:

~~~text
users/42
orders?page=2
/health
~~~

Sự khác nhau giữa **users/42** và **/health** rất quan trọng: reference đầu tiên đi theo thư mục path của base, trong khi reference có **/** đầu tiên đi từ root path.

### 10.1. Resolve bằng java.net.URI

Java cung cấp **java.net.URI** để biểu diễn URI và phương thức **resolve** để giải URI reference. Ví dụ Java 11+:

~~~java
import java.net.URI;

public class BaseUriDemo {
    public static void main(String[] args) {
        URI base = URI.create("https://api.example.com/v1/");

        System.out.println(base.resolve("books/42"));
        // https://api.example.com/v1/books/42

        System.out.println(base.resolve("../health"));
        // https://api.example.com/health

        System.out.println(base.resolve("/status"));
        // https://api.example.com/status

        System.out.println(base.resolve("//cdn.example.net/app.js"));
        // https://cdn.example.net/app.js
    }
}
~~~

Đoạn code chỉ thực hiện thao tác URI; **không gửi HTTP request**.

### 10.2. Dấu / cuối base trong Java

~~~java
import java.net.URI;

URI withSlash = URI.create("https://api.example.com/v1/");
URI withoutSlash = URI.create("https://api.example.com/v1");

System.out.println(withSlash.resolve("books/42"));
// https://api.example.com/v1/books/42

System.out.println(withoutSlash.resolve("books/42"));
// https://api.example.com/books/42
~~~

Đây là lý do cấu hình base URL cho API client cần quy định rõ có dấu **/** cuối hay không. Nếu ứng dụng muốn coi **/v1** là thư mục, hãy cấu hình base thích hợp rồi kiểm tra kết quả resolve thay vì chỉ nối chuỗi theo cảm tính.

### 10.3. Từ resolved URI thành HTTP request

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

Method **GET** và header **Accept** thuộc HTTP request, không phải nội dung của base URI. Việc resolve chỉ tạo URI đích; client gửi request sau đó mới tạo ra HTTP response và status code.

### 10.4. Khi reference đến từ dữ liệu người dùng

Giả sử người dùng nhập từ khóa **java & http**. Ghép chuỗi thô vào query:

~~~text
/search?q=java & http
~~~

có thể làm hỏng cấu trúc URL hoặc khiến **&** bị hiểu là phân cách các tham số. Một ứng dụng dùng quy ước query dạng form có thể mã hóa **giá trị** như sau:

~~~java
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

URI base = URI.create("https://api.example.com/v1/");
String keyword = "java & http";
String q = URLEncoder.encode(keyword, StandardCharsets.UTF_8);
URI target = base.resolve("search?q=" + q);

System.out.println(target);
// https://api.example.com/v1/search?q=java+%26+http
~~~

Trong **application/x-www-form-urlencoded**, dấu cách thường thành **+** và dấu **&** trong dữ liệu thành **%26**. Đây là quy tắc cho form encoding; **URLEncoder không phải công cụ encode cả URL hay mọi loại path segment**. Các API với quy ước query khác cần chọn bộ mã hóa phù hợp.

### Không nối base và reference bằng phép cộng chuỗi đơn giản

~~~text
base = "https://api.example.com/v1"
path = "books/42"

base + path -> "https://api.example.com/v1books/42"  (sai)
~~~

Ngay cả khi lập trình viên tự thêm dấu **/**, các trường hợp **../**, **?query**, **#fragment**, **//other-host** và absolute URL vẫn rất dễ gây sai. Dùng cơ chế parse/resolve và thiết kế rõ hợp đồng “relative path” tốt hơn việc ghép chuỗi tùy tiện.

## 11. Resolve URL và HTTP request target

Khi đã resolve một reference thành URL HTTP(S), client có thể dùng URL để xác định kết nối và tạo request. Với:

~~~text
Base:      https://api.example.com/v1/
Reference: books/42?lang=vi#reviews
Resolved:  https://api.example.com/v1/books/42?lang=vi#reviews
~~~

Nếu gửi GET trực tiếp tới origin bằng HTTP/1.1, minh họa:

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Chỉ **path và query** đi vào request target dạng origin-form; **fragment** không được gửi. Scheme **https** quyết định cơ chế kết nối bảo mật. HTTP/2/3 biểu diễn thông tin đích bằng pseudo-header như **:scheme**, **:authority** và **:path**.

### Khi target thay đổi, cache và nội dung có thể thay đổi

Đổi reference từ **books/42** thành **/books/42** dưới base **https://api.example.com/v1/** tạo hai target URI:

~~~text
https://api.example.com/v1/books/42
https://api.example.com/books/42
~~~

Đây có thể là hai API route khác nhau, có cache entry khác nhau và status code khác nhau. Không thể kết luận hai request tương đương chỉ vì phần tên cuối đều là **books/42**. Bên cạnh URI, HTTP response còn phụ thuộc method, headers như **Accept**/**Accept-Language**, **Vary**, trạng thái server và cơ chế xác thực.

## 12. Những bẫy thường gặp khi thiết kế URL

### 12.1. Trộn absolute path với absolute URL

Nếu API client dùng base **https://api.example.com/v1/**, gọi reference **/users** sẽ dẫn tới **https://api.example.com/users**, không phải **https://api.example.com/v1/users**.

**Giải pháp:** Xác định rõ mỗi API method nhận relative path theo base nào. Khi cần một endpoint cố định từ root, dùng root-relative path có chủ đích.

### 12.2. Ký tự : ở phân đoạn đầu của relative path

Theo ngữ pháp URI, chuỗi bắt đầu **g:h** được hiểu là một URI có scheme **g**, không phải một relative path có dấu hai chấm trong segment đầu.

~~~text
g:h       -> có dạng scheme:path
./g:h     -> relative path với segment "g:h"
~~~

Khi path thực sự cần dấu hai chấm ở segment đầu, có thể dùng **./** để tránh bị hiểu thành scheme.

### 12.3. Tự chuẩn hóa làm thay đổi ngữ nghĩa path

Tự gộp dấu **//**, lower-case toàn bộ path, decode **%2F**, bỏ dấu **/** cuối hoặc đổi thứ tự query có thể làm request trỏ vào route khác hoặc khiến chữ ký request không khớp.

Ví dụ, server có thể xử lý:

~~~text
/Users/42
/users/42
/users/42/
~~~

theo ba cách khác nhau. RFC cho phép một số hình thức chuẩn hóa URI, nhưng không có quy tắc chung rằng mọi path khác chữ hoa hay khác dấu **/** cuối đều tương đương.

### 12.4. Path traversal và thứ tự decode/normalize

Một đường dẫn chứa **../** hoặc dạng percent-encoded có thể đi qua nhiều lớp: reverse proxy, router, static file server và ứng dụng. Nếu kiểm tra quyền truy cập trên chuỗi chưa chuẩn hóa rồi một lớp khác decode/normalize tiếp, kết quả có thể vượt khỏi thư mục hoặc route được cho phép.

Khi phục vụ file từ đường dẫn do người dùng nhập, cần kiểm tra canonical path theo chính sách filesystem sau khi phân giải trong phạm vi an toàn, đồng thời nhất quán giữa các lớp. **URI.resolve() chỉ là phép xử lý cú pháp URI; không phải chức năng bảo vệ path traversal.**

### 12.5. Network-path reference làm đổi host ngoài dự kiến

Nếu cho phép một redirect URI bất kỳ được resolve với base nội bộ, reference **//attacker.example/path** có thể chuyển đích sang hostname khác. Khi nhận relative reference từ bên ngoài, phải kiểm tra **URL cuối cùng sau resolve**, bao gồm scheme, authority, host, port và địa chỉ kết nối theo chính sách ứng dụng.

Rủi ro này cũng xuất hiện khi backend được yêu cầu tải tài nguyên từ URL do người dùng cung cấp: cần có biện pháp chống **open redirect** hoặc **server-side request forgery (SSRF)** tùy chức năng.

### 12.6. Query chứa URL của một request khác

Ví dụ:

~~~text
https://example.com/login?next=%2Fdashboard%3Fview%3Dfull
~~~

Ở cấp URL bên ngoài, toàn bộ **next=...** là dữ liệu query. Nếu ứng dụng giải mã giá trị này thành **/dashboard?view=full**, rồi đem resolve như một URL khác, nó đang thực hiện **một phép resolve thứ hai**. Cần validate lại URL đích sau bước này, nhất là khi dùng cho redirect hoặc HTTP request phía server.

## 13. Bảng tra nhanh các tình huống

Cho base **https://example.com/a/b/page.html?theme=dark#intro**:

| Reference | URL đích |
|---|---|
| **next.html** | https://example.com/a/b/next.html |
| **./next.html** | https://example.com/a/b/next.html |
| **../next.html** | https://example.com/a/next.html |
| **../../next.html** | https://example.com/next.html |
| **/next.html** | https://example.com/next.html |
| **//cdn.example.net/next.html** | https://cdn.example.net/next.html |
| **?theme=light** | https://example.com/a/b/page.html?theme=light |
| **#advanced** | https://example.com/a/b/page.html?theme=dark#advanced |
| **page.html?theme=light#advanced** | https://example.com/a/b/page.html?theme=light#advanced |

Nhìn vào bảng, có thể xác định thứ gì được kế thừa và thứ gì bị thay:

1. Reference có **scheme**: dùng scheme mới cùng các thành phần được khai báo.
2. Reference bắt đầu bằng **//**: dùng authority mới và kế thừa scheme.
3. Reference bắt đầu bằng **/**: dùng path mới từ root authority hiện tại.
4. Reference có relative path: gộp với path thư mục của base và xử lý dot segments.
5. Reference chỉ có query: giữ path và thay query.
6. Reference chỉ có fragment: giữ path/query và thay fragment.

Đây là cách nhớ thuận tiện. Khi triển khai resolver cho đủ các trường hợp, phải tuân theo thuật toán cụ thể của RFC 3986 thay vì tự viết một vài phép nối chuỗi.

## 14. Thực hành và đáp án

### Bài 1 — Link tương đối trong tài liệu

Base là **https://docs.example.com/java/http/intro.html**, reference là **../uri.html**. URL cuối cùng là gì?

**Đáp án:** **https://docs.example.com/java/uri.html**. Thư mục base **/java/http/** được lùi lên **/java/** trước khi thêm **uri.html**.

### Bài 2 — Path tuyệt đối trong URL

Base **https://api.example.com/v2/books/42**; reference **/health**. Kết quả có giữ **/v2/** không?

**Đáp án:** **https://api.example.com/health**. Dấu **/** đầu reference cho biết path bắt đầu từ root của authority; không giữ thư mục **/v2/**.

### Bài 3 — Thiếu dấu / cuối base

Hãy resolve **users/1** với hai base:

~~~text
A. https://api.example.com/v1/
B. https://api.example.com/v1
~~~

**Đáp án:** A → **https://api.example.com/v1/users/1**. B → **https://api.example.com/users/1**. Vì B coi **v1** là phân đoạn cuối bị thay.

### Bài 4 — Chỉ thay query và fragment

Base **https://example.com/list?page=1#top**. Tính kết quả của **?page=2** và **#bottom**.

**Đáp án:** **?page=2** → **https://example.com/list?page=2**. **#bottom** → **https://example.com/list?page=1#bottom**.

### Bài 5 — Reference đổi origin

Base **https://docs.example.com/a/page.html**. Reference **//cdn.example.net/lib.js** tạo URL nào? Có cùng origin với base không?

**Đáp án:** **https://cdn.example.net/lib.js**, do kế thừa scheme **https** nhưng đổi host sang **cdn.example.net**; **khác origin**.

### Bài 6 — Dot segments và query

Base **https://example.com/a/b/page.html**, reference **../search?next=/x/../y**. Kết quả là gì?

**Đáp án:** **https://example.com/a/search?next=/x/../y**. **../** trước **search** được resolve trong path; **/x/../y** vẫn là giá trị query theo cú pháp URL bên ngoài.

### Bài 7 — HTTP redirect với Location tương đối

Client GET **https://api.example.com/v1/old/42** và nhận **308 Permanent Redirect**, **Location: ../books/42**. URL đích sau resolve là gì?

**Đáp án:** **https://api.example.com/v1/books/42**. Redirect location là relative reference, được giải theo request URI tương ứng.

### Bài 8 — Request target và fragment

Base **https://api.example.com/v1/**, reference **books/42?lang=vi#reviews**. Hãy viết request line của HTTP/1.1 GET khi gọi trực tiếp origin.

**Đáp án:**

~~~http
GET /v1/books/42?lang=vi HTTP/1.1
Host: api.example.com
~~~

Fragment **#reviews** không gửi trong request target.

### Bài 9 — Điều gì xảy ra nếu encode cả URL?

Một lập trình viên percent-encode toàn bộ **https://api.example.com/v1/books** thành một chuỗi dữ liệu, làm các dấu **:** và **/** phân cách bị encode. Điều gì có thể xảy ra?

**Đáp án:** Chuỗi thu được không còn giữ đúng cấu trúc absolute URL HTTP(S) để client parse theo ý định. Phải phân biệt ký tự phân cách trong URL với dữ liệu cần encode bên trong các thành phần.

### Bài 10 — Chứng minh URL cơ sở quan trọng

Trong hai trang **https://example.com/blog/2026/post.html** và **https://example.com/blog/**, cùng một link **images/cover.png** có trỏ cùng URL không?

**Đáp án:** **Không.** Với base **https://example.com/blog/2026/post.html**, kết quả là **https://example.com/blog/2026/images/cover.png**; với base **https://example.com/blog/**, kết quả là **https://example.com/blog/images/cover.png**. Thư mục path của hai base khác nhau. Nếu base đổi thành **https://example.com/blog/2026/** thì kết quả sẽ giống trường hợp đầu.

## 15. Tổng kết

Một URL tuyệt đối như **https://api.example.com/v1/books/42** có scheme và đủ ngữ cảnh để xác định endpoint HTTP. Reference **/v1/books/42** là path-absolute nhưng cần scheme/authority của base; reference **books/42** còn cần cả vị trí thư mục path của base. Reference **//other.example** có thể đổi authority; query-only và fragment-only thay các thành phần tương ứng.

Quy tắc thiết thực nhất là: **xác định base chính xác, resolve theo thuật toán URI, rồi mới phân tích URL cuối cùng để kết nối và gửi HTTP request**. Với API, chú ý dấu **/** cuối base; với trình duyệt, kiểm tra **document base URI**; với redirect, kiểm tra **Location** sau resolve; với dữ liệu từ người dùng, xác thực scheme/host/port/path và encode đúng ngữ cảnh. Những bước này giúp request đến đúng route, tránh lỗi HTTP 404, redirect sai, cache không mong muốn và các lỗi bảo mật liên quan đường dẫn.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986), đặc biệt mục 4.2 về relative reference và mục 5 về reference resolution.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), mục về target URI và Location trong response.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): cách phân tích URL và xử lý relative URL trong môi trường web.
- [HTML Living Standard — The base element](https://html.spec.whatwg.org/multipage/semantics.html#the-base-element): cách HTML định nghĩa document base URL.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse, resolve và normalize URI trong Java.
