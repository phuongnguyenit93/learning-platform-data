# Request-target trong HTTP/1.1 và các dạng biểu diễn theo tình huống

Khi một ứng dụng gọi `https://api.example.test/products/42?lang=vi`, lập trình viên thường nghĩ rằng **toàn bộ URL** sẽ được gửi nguyên vẹn trong HTTP request. Tuy nhiên, với HTTP/1.1, phần đứng sau method trong dòng đầu tiên có tên là **request-target**. Tùy mục đích gửi thẳng tới origin server, làm việc qua forward proxy, thiết lập tunnel hoặc hỏi cấu hình của toàn server, request-target được viết theo **bốn dạng khác nhau**.

Bài học thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình request–response, hiểu request-target giúp phân tích đúng URL, method, header `Host`, cách proxy chuyển tiếp, cache, redirect và những lỗi định tuyến giữa client–server. Nội dung tập trung vào **cú pháp và ngữ nghĩa đích yêu cầu trên HTTP/1.1**; cuối bài chỉ ra cách ánh xạ khái niệm đó sang HTTP/2 và HTTP/3.

> Tất cả hostname `*.example.test` và địa chỉ trong bài đều dùng để minh họa. Các mẫu request là thông điệp HTTP/1.1 dễ đọc; trên đường truyền, mỗi dòng phải kết thúc bằng CRLF (`\r\n`).

## 1. Request-target là gì?

Một request HTTP/1.1 thường bắt đầu bằng **request-line**:

```http
GET /products/42?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

Cú pháp khái quát:

```text
request-line = method SP request-target SP HTTP-version CRLF
                 GET       /products/42?lang=vi      HTTP/1.1
```

Trong đó:

| Phần | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| `method` | Client muốn **làm gì** với đích? | `GET` — lấy biểu diễn tài nguyên |
| `request-target` | Client nhắm tới **tài nguyên/đích nào**? | `/products/42?lang=vi` |
| `HTTP-version` | Thông điệp được biểu diễn theo phiên bản nào? | `HTTP/1.1` |
| `Host` | Đích thuộc **host nào**? | `api.example.test` |

Request-target là thành phần **cú pháp của thông điệp HTTP/1.1**. Nó có liên hệ chặt chẽ nhưng không đồng nhất với **target URI** — URI xác định tài nguyên đích cuối cùng. Với ví dụ trên, request-target chỉ gồm path và query; thông tin về scheme `https` và authority `api.example.test` đến từ ngữ cảnh kết nối và `Host`.

Nhờ phân biệt hai khái niệm này, ta tránh được hai suy luận sai: “request-target lúc nào cũng là URL đầy đủ” và “chỉ cần đọc path thì đủ biết request đến server nào”. Một server có thể phục vụ nhiều virtual host trên cùng địa chỉ IP; cùng `/products/42` nhưng `Host` khác có thể trỏ đến tài nguyên khác.

## 2. Từ URL tới target URI và request-target

Xét URL mà người dùng mở trong trình duyệt:

```text
https://docs.example.test:8443/guides/http?edition=2026#request-line
|https| |docs.example.test:8443| |/guides/http| |edition=2026| |request-line|
 scheme           authority            path             query           fragment
```

| Thành phần URI | Ý nghĩa | Có mặt trong request-target HTTP/1.1 thông thường? |
|---|---|---|
| **Scheme**: `https` | Cách truy cập tài nguyên; thường kết hợp TLS | Không xuất hiện trực tiếp trong **origin-form** |
| **Authority**: `docs.example.test:8443` | Host và cổng, nếu có | Không nằm trong origin-form; thường được biểu diễn qua `Host` |
| **Path**: `/guides/http` | Đường dẫn đến tài nguyên | Có |
| **Query**: `edition=2026` | Dữ liệu truy vấn gắn với đích | Có, đứng sau `?` |
| **Fragment**: `request-line` | Mốc điều hướng phía client | **Không bao giờ gửi** như fragment trong HTTP request-target |

Nếu kết nối trực tiếp tới origin server bằng HTTPS trên cổng `8443`, request HTTP/1.1 có dạng:

```http
GET /guides/http?edition=2026 HTTP/1.1
Host: docs.example.test:8443

```

Không có `#request-line` trên dòng request: fragment được user agent xử lý khi điều hướng tài liệu. Nếu ký tự `#` thực sự là **dữ liệu** nằm trong path hoặc query, nó cần được mã hóa percent thành `%23`; điều đó khác với gửi fragment.

**Lưu ý về tên gọi:** URI/URL hoàn chỉnh gồm các thành phần để nhận diện tài nguyên; **request-target** là chuỗi trong vị trí cú pháp của request-line. Chỉ khi dùng dạng `absolute-form`, chuỗi request-target mới chứa cả scheme và authority. Đối với URL có path rỗng, client dùng `/` làm đường dẫn trong origin-form, ví dụ `GET / HTTP/1.1`, chứ không để trống request-target.

## 3. Bốn dạng request-target của HTTP/1.1

Theo HTTP/1.1, request-target có bốn dạng chính:

```text
request-target = origin-form
               / absolute-form
               / authority-form
               / asterisk-form
```

| Dạng | Hình thức | Tình huống điển hình | Ví dụ |
|---|---|---|---|
| **Origin-form** | `absolute-path [ ? query ]` | Request thông thường tới origin server | `GET /books/42?lang=vi HTTP/1.1` |
| **Absolute-form** | `absolute-URI` | Request HTTP gửi tới **forward proxy** | `GET http://books.example.test/books/42 HTTP/1.1` |
| **Authority-form** | `host:port` | Method **`CONNECT`** yêu cầu proxy mở tunnel | `CONNECT api.example.test:443 HTTP/1.1` |
| **Asterisk-form** | Ký tự `*` | Method **`OPTIONS`** hỏi khả năng của server nói chung | `OPTIONS * HTTP/1.1` |

Các dạng trên không phải bốn cách viết tùy ý thay thế cho nhau. **Method, cách client đi qua proxy và phạm vi yêu cầu** quyết định dạng phù hợp.

### 3.1. Origin-form: path và query cho request thông thường

Đây là dạng gặp nhiều nhất khi client gửi request trực tiếp đến origin server hoặc gửi request ở chặng cuối tới origin qua một reverse proxy:

```http
GET /catalog/items?category=books&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Request-target là **`/catalog/items?category=books&page=2`**. Nó bắt đầu bằng dấu `/`, theo sau là path; phần query là tùy chọn. `Host` chứa authority cần để biết tài nguyên thuộc host nào.

Các ví dụ hợp lệ về cấu trúc origin-form:

```http
GET / HTTP/1.1
Host: shop.example.test

GET /books/42 HTTP/1.1
Host: shop.example.test

GET /search?q=java%20http&sort=new HTTP/1.1
Host: shop.example.test

```

*Ba đoạn trên minh họa ba request riêng biệt; khi thực sự truyền một thông điệp, mỗi request có header riêng và body nếu cần.*

**Những điểm dễ nhầm:**

- `/search?q=java%20http` có path là `/search`, query là `q=java%20http`. Dấu `?` phân tách hai phần; các ký tự `&` và `=` thường được ứng dụng dùng để phân tách tham số nhưng **không tự động định nghĩa ngữ nghĩa HTTP**.
- `GET products/42 HTTP/1.1` **không phải** origin-form hợp lệ, vì thiếu `/` đầu path. `GET ?q=java HTTP/1.1` cũng không đúng origin-form; phải dùng `GET /?q=java HTTP/1.1` nếu URL không có path.
- `/Books` và `/books` không mặc nhiên tương đương. Việc định tuyến phân biệt chữ hoa/chữ thường phụ thuộc tài nguyên và ứng dụng.
- Query có thể thay đổi dữ liệu trả về, nên khi kiểm tra cache và chữ ký URL không thể tùy tiện bỏ, sắp xếp lại hoặc giải mã query nếu chưa biết quy tắc của hệ thống.

Origin-form được dùng với nhiều method: `GET /products/42`, `PATCH /products/42`, `DELETE /products/42` có **cùng request-target** nhưng yêu cầu server thực hiện **các thao tác khác nhau**. Request-target xác định đối tượng; method thể hiện ngữ nghĩa thao tác.

### 3.2. Absolute-form: URI đầy đủ khi đi qua forward proxy

Khi client gửi một HTTP request thông thường đến **forward proxy** theo mô hình HTTP/1.1, proxy cần biết chính xác origin nào phải nhận request. Client gửi **absolute-form**:

```http
GET http://catalog.example.test:8080/books?sort=popular HTTP/1.1
Host: catalog.example.test:8080
Accept: application/json

```

Lúc này request-target là toàn bộ URI **`http://catalog.example.test:8080/books?sort=popular`**, gồm scheme, authority, path và query. Proxy có thể xác định origin `catalog.example.test:8080` ngay từ request-line.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward proxy
    participant O as Origin server
    C->>P: GET http://catalog.example.test:8080/books HTTP/1.1
    Note over P: Đọc URI đầy đủ để chọn origin
    P->>O: GET /books HTTP/1.1 + Host: catalog.example.test:8080
    O-->>P: HTTP/1.1 200 OK
    P-->>C: HTTP/1.1 200 OK
```

Sơ đồ thể hiện **trường hợp phổ biến**: forward proxy nhận absolute-form rồi chuyển thành origin-form ở chặng tiếp theo tới origin. Nếu tiếp tục chuyển đến một proxy khác, request trên chặng đó có thể vẫn dùng absolute-form. Một HTTP/1.1 origin server cũng **phải chấp nhận** absolute-form khi nhận được, dù client thông thường gửi origin-form tới origin.

**Quy tắc quan trọng của proxy:** Nếu absolute-form chứa authority khác giá trị `Host` gửi kèm, proxy xử lý theo authority trong **request-target**, phải bỏ qua `Host` nhận được cho mục đích xác định đích, và tạo `Host` phù hợp khi chuyển tiếp. Ví dụ:

```http
GET http://catalog.example.test/books HTTP/1.1
Host: wrong.example.test

```

Một proxy tuân thủ chuẩn không được chọn `wrong.example.test` làm origin chỉ vì header này. Trong thực tế, mismatch giữa URI, `Host` và định tuyến proxy cũng là tín hiệu cần kiểm tra cấu hình và khả năng tấn công nhầm host.

**HTTP khác HTTPS qua proxy:** Dạng absolute-form ở ví dụ áp dụng cho việc forward một request HTTP thông thường. Với HTTPS qua một HTTP forward proxy truyền thống, client **thường gửi `CONNECT host:port` trước** để mở tunnel, sau đó thực hiện bắt tay TLS và gửi HTTP bên trong tunnel. Không nên đồng nhất mọi request HTTPS qua proxy với một request-line `GET https://...` gửi trực tiếp cho proxy.

### 3.3. Authority-form: chỉ định host và port cho `CONNECT`

Client yêu cầu proxy thiết lập đường hầm TCP (hoặc cơ chế tunnel tương ứng được hỗ trợ) bằng method `CONNECT`:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Request-target lúc này chỉ gồm **host và port**. Nó không có scheme `https://`, không có `/path` và không có query. Cổng phải được chỉ rõ; với địa chỉ IPv6 literal, cần dấu ngoặc vuông:

```http
CONNECT [2001:db8::10]:443 HTTP/1.1
Host: [2001:db8::10]:443

```

Luồng HTTPS qua HTTP forward proxy thường diễn ra như sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as HTTP proxy
    participant O as api.example.test:443
    C->>P: CONNECT api.example.test:443 HTTP/1.1
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,O: Tunnel được thiết lập sau phản hồi 2xx
    C->>O: TLS handshake qua tunnel
    Note over C,O: Sau TLS: HTTP request bình thường tới origin
    C->>O: GET /orders/42 (trong kênh bảo vệ)
    O-->>C: HTTP response (trong kênh bảo vệ)
```

Ở đây `200 Connection Established` là ví dụ response 2xx của proxy cho `CONNECT`, **không phải** status của request `GET /orders/42` được gửi sau đó. Khi tunnel đã được mở, proxy truyền byte giữa hai đầu; với TLS từ client tới origin, proxy thông thường không nhìn thấy nội dung HTTP đã mã hóa bên trong tunnel. `CONNECT` không tự động cung cấp TLS: đó là bước riêng của client và origin.

Một proxy có thể từ chối CONNECT vì chính sách, quyền truy cập hoặc cổng không được phép; không thể suy luận CONNECT luôn thành công. Không nhầm lẫn authority-form với header `Host`: trong request `CONNECT` thông thường, cả hai có thể có chuỗi `host:port` giống nhau nhưng nằm ở hai vị trí cú pháp khác nhau.

### 3.4. Asterisk-form: `OPTIONS *` nhắm đến server nói chung

Đôi khi client muốn hỏi tùy chọn giao tiếp ở **cấp server** thay vì một path cụ thể. Khi đó HTTP/1.1 dùng ký tự `*` làm toàn bộ request-target:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

So sánh:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test

```

`OPTIONS *` hỏi các tùy chọn dành cho **server nói chung**; `OPTIONS /orders` nhắm vào **tài nguyên `/orders`**. Dấu `*` **không phải wildcard glob** để tìm mọi đường dẫn, cũng không thay cho `/*`. Khả năng hỗ trợ `OPTIONS *` và các header trong phản hồi tùy server; không mặc định response phải trả đầy đủ danh sách endpoint.

Trong HTTP/1.1, asterisk-form dành cho `OPTIONS` trong tình huống đặc biệt này; không viết `GET * HTTP/1.1` để yêu cầu “lấy tất cả dữ liệu”.

## 4. Chọn đúng dạng theo tình huống

```mermaid
flowchart TD
    A[Chuẩn bị một request HTTP/1.1] --> B{Method là CONNECT?}
    B -- Có --> C[Authority-form: host:port]
    B -- Không --> D{OPTIONS cho toàn server?}
    D -- Có --> E[Asterisk-form: *]
    D -- Không --> F{Gửi request HTTP tới forward proxy?}
    F -- Có --> G[Absolute-form: scheme://authority/path?query]
    F -- Không --> H[Origin-form: /path?query]
```

Đây là quy tắc chọn **cho các tình huống thông thường**, không thay thế toàn bộ ngoại lệ và quy định của HTTP. Đặc biệt, **reverse proxy** nằm phía server thường tiếp nhận origin-form từ client, trong khi **forward proxy** phía client dùng absolute-form cho HTTP không qua tunnel.

| Bối cảnh | Request-line client gửi | Thành phần bổ sung đáng chú ý |
|---|---|---|
| Mở trang tại origin | `GET /news/today HTTP/1.1` | `Host: news.example.test` |
| Tìm kiếm tại origin | `GET /search?q=http%20cache HTTP/1.1` | Query nằm trong request-target |
| Gửi HTTP qua forward proxy | `GET http://news.example.test/news HTTP/1.1` | Proxy xác định đích từ absolute URI |
| Thiết lập tunnel tới máy chủ HTTPS | `CONNECT news.example.test:443 HTTP/1.1` | Proxy phản hồi 2xx trước khi trao đổi byte qua tunnel |
| Hỏi cấu hình chung của server | `OPTIONS * HTTP/1.1` | Phạm vi không phải một đường dẫn tài nguyên |

### 4.1. `Host` và cách nhận diện đích cuối cùng

HTTP/1.1 yêu cầu client gửi header **`Host`**. Trong request origin-form, thông tin host không có trong request-target nên `Host` đặc biệt quan trọng để server nhận diện virtual host. Cách thể hiện cổng cần phù hợp với authority của target URI: cổng khác mặc định thường xuất hiện như `Host: api.example.test:8443`.

Một server HTTP/1.1 phải phản hồi **`400 Bad Request`** nếu request không có `Host`, có nhiều dòng `Host` hoặc có giá trị `Host` không hợp lệ. Ví dụ:

```http
GET /account HTTP/1.1
Host: api.example.test
Host: attacker.example.test

```

Đây không phải hai lựa chọn hợp lệ để server tự chọn. Với absolute-form qua forward proxy, URI trong request-target cung cấp authority có ưu tiên như đã giải thích; khi chuyển tiếp, proxy phải tạo `Host` nhất quán.

Không nên nhầm **địa chỉ kết nối mạng** với **authority của target URI**. Client có thể kết nối tới IP của CDN hoặc load balancer; `Host` vẫn xác định website đích. Reverse proxy có thể chuyển tiếp vào upstream nội bộ có hostname khác, nhưng điều đó không tự đổi URI mà client đã yêu cầu. Nếu hệ thống dùng `Forwarded` hoặc `X-Forwarded-Host`, chỉ được tin các giá trị này khi chúng do proxy đáng tin cậy quản lý theo cấu hình của hệ thống.

### 4.2. Tái dựng target URI từ thông điệp

Trong origin-form, request-line chỉ chứa `/path?query`. Server cần biết **scheme** và **authority** từ ngữ cảnh truy cập và metadata đã được xác thực để xác định target URI. Ví dụ:

```text
Thông tin kết nối: HTTPS tới virtual host api.example.test, cổng 443
Request-line:        GET /orders/42?view=compact HTTP/1.1
Host:                api.example.test

Target URI:          https://api.example.test/orders/42?view=compact
```

Với absolute-form, URI đã nằm trong request-target; với authority-form, request đích là endpoint tunnel; với asterisk-form, yêu cầu nhắm tới server như một tổng thể. Cách tái dựng scheme/authority còn chịu ảnh hưởng từ cấu hình của gateway, proxy và kết nối thực tế. Đừng suy luận `https` chỉ vì có port `443`, hoặc `http` chỉ vì chuỗi request-target không chứa scheme.

## 5. Cú pháp, percent-encoding và những trường hợp dễ phân tích sai

Request-target là chuỗi có cú pháp rõ ràng. Các ký tự dành riêng của URI cần được đặt đúng vai trò, đặc biệt khi đi qua router, WAF, reverse proxy hoặc bộ nhớ đệm.

| Chuỗi minh họa | Cách hiểu cần giữ |
|---|---|
| `/search?q=hello%20world` | `%20` biểu diễn dấu cách trong giá trị query, không chèn dấu cách thô vào request-line |
| `/search?q=a%26b` | `%26` là `&` được mã hóa trong dữ liệu, không phải dấu phân tách tham số gốc |
| `/docs/v1%2Fbeta` | `%2F` là slash được percent-encode; tác động của việc giải mã đến route phụ thuộc hệ thống |
| `/search?q=one+two` | Một số quy ước `application/x-www-form-urlencoded` dùng `+` cho dấu cách; HTTP/URI không áp dụng quy tắc đó cho mọi path/query |
| `/item?tag=a&tag=b` | Query có khóa lặp; không được tự bỏ một giá trị nếu chưa biết hợp đồng của ứng dụng |
| `/item?ref=%23section` | `%23` là ký tự `#` như dữ liệu query; khác fragment `#section` của URL trình duyệt |

Một số nguyên tắc khi xây dựng và xử lý request-target:

1. **Dùng API tạo URI của thư viện**, encode đúng *từng thành phần* path/query thay vì ghép chuỗi rồi encode cả URL. Nếu encode cả chuỗi, dấu `/`, `?`, `&` có thể mất vai trò phân tách.
2. **Không gửi dấu cách trực tiếp** trong request-line; mã hóa dữ liệu chứa khoảng trắng, ví dụ `hello%20world`.
3. **Không giải mã hai lần** hoặc chuẩn hóa đường dẫn theo những quy tắc khác nhau ở proxy và ứng dụng. Khác biệt có thể dẫn tới route sai, bypass kiểm soát truy cập hoặc path traversal.
4. **Không mặc định các URI khác nhau là một tài nguyên**: thứ tự query, chữ hoa/chữ thường, dấu `/` cuối, `%2F` và các kiểu Unicode có thể có ngữ nghĩa riêng do server định nghĩa.
5. **Giữ fragment phía client**: `#tab=details` có thể điều khiển UI trình duyệt nhưng không nằm trong request-target gửi qua HTTP.

### Ví dụ so sánh encoding

Giả sử người dùng tìm sản phẩm có tên `C++ & Java`. Nếu API định nghĩa tham số `q` theo quy tắc percent-encoding, request đúng có thể là:

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: shop.example.test

```

Đừng gửi `GET /search?q=C++ & Java HTTP/1.1`: dấu cách thô làm sai request-line, `&` không mã hóa có thể bị ứng dụng hiểu là dấu tách tham số, còn dấu `+` có thể bị parser form diễn giải thành dấu cách. Chính **cách encode dữ liệu** ảnh hưởng đến target mà server phân tích.

## 6. Request-target liên quan thế nào tới response, cache và redirect?

Tài nguyên đích được nhận diện trước khi server quyết định trả gì. Vì vậy, cùng một request-target có thể tạo ra nhiều response tùy method, quyền, header điều kiện và trạng thái dữ liệu.

**Ví dụ conditional GET:**

```http
GET /articles/42?lang=vi HTTP/1.1
Host: docs.example.test
If-None-Match: "article42-v3-vi"
Accept: text/html

```

- Request-target `/articles/42?lang=vi` xác định tài nguyên được yêu cầu; `If-None-Match` không thay đổi target.
- Nếu điều kiện ETag phù hợp và các điều kiện HTTP tương ứng được đáp ứng, server có thể trả `304 Not Modified` để client tái sử dụng bản đã lưu; nếu nội dung khác, thường trả `200 OK` với biểu diễn mới.
- Nếu có `Accept-Language`, `Accept-Encoding` hoặc `Accept`, server có thể chọn các biến thể biểu diễn cho cùng tài nguyên; `Vary` trong response cho cache biết request headers nào ảnh hưởng tới lựa chọn biểu diễn. Các header thương lượng nội dung **không tự sửa chuỗi request-target**.
- Một cache thông thường phân biệt các target URI khác nhau (bao gồm query theo quy tắc khóa cache). Không được tự gộp `/articles/42?lang=vi` và `/articles/42?lang=en` nếu không có cơ sở từ chính sách hệ thống.

**Ví dụ redirect:**

```http
GET /old-guide HTTP/1.1
Host: docs.example.test

HTTP/1.1 308 Permanent Redirect
Location: /guides/http

```

*Hai khối dòng ở ví dụ biểu diễn lần lượt phần request và response; được đặt gần nhau để dễ đối chiếu.* `Location: /guides/http` là tham chiếu URI tương đối trong response. Nếu client quyết định theo redirect, nó tạo **một request mới** tới `/guides/http`, giữ hoặc điều chỉnh method theo ngữ nghĩa status redirect. Request-target cũ `/old-guide` không tự biến đổi ngay trong request đang xử lý. Với redirect sang host khác, client còn phải xác định authority và header thích hợp cho request kế tiếp.

## 7. Đối chiếu với HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 giữ khái niệm **method**, **target URI** và **đích tài nguyên**, nhưng không truyền dòng chữ `GET /path HTTP/1.1` trên wire. Các thành phần request được đặt vào **pseudo-header fields** trong header block. Ví dụ request thông thường:

```text
:method: GET
:scheme: https
:authority: docs.example.test
:path: /guides/http?edition=2026
accept: text/html
```

Đây là **biểu diễn logic** để học cách đọc request, không phải wire dump. HTTP/2 nén header bằng HPACK; HTTP/3 dùng QPACK. So với HTTP/1.1:

| Ý nghĩa | HTTP/1.1 thông thường | HTTP/2/HTTP/3 thông thường |
|---|---|---|
| Method | Trong request-line | `:method` |
| Scheme | Từ ngữ cảnh kết nối/target URI | `:scheme` |
| Authority | Header `Host` | `:authority` |
| Path và query | Origin-form request-target | `:path` |
| Phiên bản | `HTTP/1.1` trong request-line | Xác định theo giao thức kết nối, không có request-line |

**Trường hợp đặc biệt:** Với `OPTIONS *`, `:path` có thể mang giá trị `*`. Với `CONNECT` truyền thống, HTTP/2/3 dùng `:method: CONNECT` cùng `:authority: host:port` và không gửi `:scheme`/`:path` theo mẫu của request thông thường. Các cơ chế **extended CONNECT** là ngoại lệ nâng cao có quy tắc riêng; không lấy ví dụ trên để suy ra mọi CONNECT có cùng bộ pseudo-header.

Vì các phiên bản có cách biểu diễn khác nhau, khi chuyển đổi giữa HTTP/1.1 và HTTP/2/3, gateway phải bảo toàn **ngữ nghĩa target URI và authority**, tránh dựng URL từ các trường mâu thuẫn hoặc chuyển tiếp header đặc thù kết nối không hợp lệ.

## 8. Thực hành đọc request với `curl`

Các lệnh dưới đây minh họa cách tạo request **trong môi trường bạn kiểm soát**. Giả sử có web server tại `http://localhost:8080`. Tùy server, kết quả cụ thể có thể là `200`, `404`, `405` hoặc mã khác; mục đích là quan sát **request-line và header**, không kiểm tra một mã status cố định.

### 8.1. Quan sát origin-form

```bash
curl --http1.1 -v 'http://localhost:8080/catalog/items?category=books&page=2'
```

Trong phần thông tin verbose, bạn có thể thấy biểu diễn tương tự:

```http
GET /catalog/items?category=books&page=2 HTTP/1.1
Host: localhost:8080

```

`curl -v` còn hiển thị nhiều header tự động do công cụ thêm vào. Dòng `Host` có cổng vì `8080` khác cổng mặc định của HTTP.

### 8.2. Quan sát absolute-form qua HTTP forward proxy

Giả sử đã có proxy thử nghiệm đang lắng nghe tại `127.0.0.1:3128`:

```bash
curl --http1.1 -v --proxy http://127.0.0.1:3128 \
  'http://catalog.example.test:8080/books?sort=popular'
```

Thông điệp gửi **đến proxy** thường có request-line:

```http
GET http://catalog.example.test:8080/books?sort=popular HTTP/1.1
Host: catalog.example.test:8080

```

Hostname và proxy ở đây là môi trường giả định. Không chạy lệnh nếu chưa cấu hình một proxy được phép sử dụng. Một số thiết lập môi trường như `NO_PROXY` hoặc cấu hình `curl` có thể làm thay đổi tuyến kết nối; khi debug phải kiểm tra thực sự request đã gửi tới đâu.

### 8.3. Quan sát authority-form trong tunnel HTTPS

Với cùng một proxy thử nghiệm, nếu yêu cầu URL `https://api.example.test/`:

```bash
curl --http1.1 -v --proxy http://127.0.0.1:3128 \
  'https://api.example.test/orders/42'
```

`curl` thường gửi `CONNECT api.example.test:443 HTTP/1.1` tới HTTP proxy trước. Khi tunnel và TLS thành công, nó mới gửi request HTTP bên trong tunnel. Nếu proxy yêu cầu chứng thực, từ chối CONNECT hoặc tên miền thử nghiệm không phân giải được, lệnh sẽ thất bại; đây không phải dấu hiệu cú pháp authority-form sai.

### 8.4. Gửi OPTIONS tới server nói chung

```bash
curl --http1.1 -i -X OPTIONS --request-target '*' http://localhost:8080/
```

Tùy phiên bản `curl` và server, lệnh này cho phép quan sát `OPTIONS * HTTP/1.1`; một số server không hỗ trợ thao tác này. Nếu viết `curl -X OPTIONS http://localhost:8080/orders`, đó lại là request `OPTIONS /orders` theo origin-form.

## 9. Chẩn đoán lỗi request-target và định tuyến

| Triệu chứng | Phân tích request-target/authority cần làm |
|---|---|
| `400 Bad Request` | Kiểm tra request-line có đúng dạng, ký tự khoảng trắng, `Host` thiếu/trùng/lỗi, cú pháp URI không hợp lệ |
| `404 Not Found` | Kiểm tra host đích, path, query, slash cuối và rewrite qua proxy; cũng có thể do chính sách ứng dụng |
| `405 Method Not Allowed` | Target có thể đúng nhưng method không được hỗ trợ cho tài nguyên; kiểm tra `Allow` trong response |
| `421 Misdirected Request` | Kết nối/server hiện tại không phù hợp với authority mà request nhắm tới |
| `502 Bad Gateway` | Proxy/gateway không lấy được response hợp lệ từ upstream; cần kiểm tra target URI, cấu hình chuyển tiếp và kết nối |
| `403 Forbidden` khi `CONNECT` | Có thể proxy từ chối tunnel theo chính sách; kiểm tra host, port và quyền truy cập |
| Sai virtual host | Đối chiếu `Host`, authority trong absolute-form, TLS SNI và cấu hình ingress/reverse proxy |
| Cache trả dữ liệu sai | Đối chiếu scheme, authority, path, query, `Vary` và quy tắc tạo cache key |

Các lỗi định tuyến không nhất thiết tạo HTTP response: DNS thất bại, TLS handshake lỗi hoặc timeout có thể xảy ra **trước khi có status code**. Nên ghi log có cấu trúc của method, target URI đã được xác thực, status, request ID và upstream thực tế, đồng thời che dữ liệu nhạy cảm trong path/query/token.

### Sai khác giữa proxy và ứng dụng là vấn đề bảo mật

Hai thành phần xử lý request có thể giải mã hoặc chuẩn hóa URI khác nhau. Ví dụ proxy áp dụng chính sách cho `/private/`, còn ứng dụng lại giải mã `%2F` hoặc các đoạn `..` để ra một path khác; từ đó phát sinh nguy cơ bypass kiểm soát truy cập. Tương tự, một hệ thống coi `Host` không đáng tin cậy nhưng lại dùng nó trực tiếp để sinh redirect hoặc liên kết tuyệt đối có thể gặp lỗi chuyển hướng sai host.

Nguyên tắc phòng tránh là **chuẩn hóa và xác thực URI/authority một cách nhất quán**, chỉ tin metadata do proxy đáng tin cậy cung cấp, kiểm soát chặt danh sách host hợp lệ và không đưa giá trị Host hoặc request-target chưa kiểm tra vào quyết định bảo mật.

## 10. Bài tập nhận diện request-target

### Bài 1 — Chọn dạng cho từng thông điệp

Hãy xác định dạng request-target, tài nguyên/endpoint đích và hoàn cảnh phù hợp:

```http
# A
GET /images/logo.svg?v=4 HTTP/1.1
Host: cdn.example.test

# B
GET http://archive.example.test:8080/files HTTP/1.1
Host: archive.example.test:8080

# C
CONNECT archive.example.test:443 HTTP/1.1
Host: archive.example.test:443

# D
OPTIONS * HTTP/1.1
Host: archive.example.test
```

**Đáp án:** A là **origin-form**, request tới tài nguyên `/images/logo.svg` với query `v=4` trên `cdn.example.test`. B là **absolute-form**, phù hợp khi client gửi HTTP tới forward proxy; URI đầy đủ chỉ tới `archive.example.test:8080/files`. C là **authority-form** dùng cho `CONNECT`, mục đích yêu cầu proxy mở tunnel tới `archive.example.test:443`. D là **asterisk-form** trong `OPTIONS *`, hỏi khả năng của server `archive.example.test` nói chung. Những dòng bắt đầu bằng `# A`, `# B`... chỉ là **nhãn trong bài tập**, không thuộc thông điệp HTTP thực tế.

### Bài 2 — Tìm chỗ sai

Giả sử client gọi trực tiếp HTTP/1.1 tới origin server. Những dòng sau có vấn đề gì?

```http
GET products?tag=java HTTP/1.1
Host: shop.example.test
```

**Đáp án:** Origin-form thiếu `/` đầu path. Nếu path mong muốn là `/products`, request-line phải là `GET /products?tag=java HTTP/1.1`.

```http
GET /articles#summary HTTP/1.1
Host: docs.example.test
```

**Đáp án:** Fragment `#summary` không thuộc request-target gửi qua HTTP. Nếu URL trình duyệt là `https://docs.example.test/articles#summary`, request-line phải là `GET /articles HTTP/1.1`. Nếu `#` là dữ liệu thực sự của path, nó cần được mã hóa theo đúng quy tắc URI.

```http
GET /account HTTP/1.1
Host: shop.example.test
Host: admin.example.test
```

**Đáp án:** Hai dòng `Host` không hợp lệ trong HTTP/1.1; server phải phản hồi `400 Bad Request`. Client cần gửi đúng một giá trị authority hợp lệ.

### Bài 3 — Suy luận từ các chặng truyền tải

Client muốn gọi `https://payments.example.test/checkout?order=42` thông qua một HTTP forward proxy. Hãy nêu request-target mà proxy nhận **trước TLS**, và request-target đi tới origin **bên trong tunnel** sau khi kết nối TLS thành công, giả sử hai chặng dùng HTTP/1.1.

**Đáp án:** Đầu tiên client gửi `CONNECT payments.example.test:443 HTTP/1.1` đến proxy — **authority-form**. Sau phản hồi 2xx cho CONNECT và TLS handshake thành công, client gửi `GET /checkout?order=42 HTTP/1.1` cùng `Host: payments.example.test` bên trong tunnel — **origin-form**. Proxy truyền dữ liệu tunnel mà không cần biết path đã mã hóa. Hai request-line tương ứng **hai mục đích khác nhau**: tạo đường hầm và lấy tài nguyên.

## Ghi nhớ

- **Origin-form**: `/path?query` — request thông thường tới origin server.
- **Absolute-form**: `scheme://authority/path?query` — client gửi HTTP qua forward proxy.
- **Authority-form**: `host:port` — `CONNECT` thiết lập tunnel.
- **Asterisk-form**: `*` — `OPTIONS *` hỏi server nói chung.

Request-target là **đích được biểu diễn trong request-line HTTP/1.1**, còn **target URI** là danh tính của tài nguyên/đích được yêu cầu sau khi xét scheme, authority và ngữ cảnh. Khi đọc lỗi HTTP, luôn kiểm tra **method + request-target + Host + đường đi qua proxy**, sau đó mới kết luận về route, cache hoặc response.

**Nguồn chuẩn để tra cứu:** RFC 9112 (*HTTP/1.1*, đặc biệt mục về `request-target` và `Host`), RFC 9110 (*HTTP Semantics*, target URI, method và conditional requests), RFC 3986 (*URI Generic Syntax*), RFC 9113 (*HTTP/2*) và RFC 9114 (*HTTP/3*).
