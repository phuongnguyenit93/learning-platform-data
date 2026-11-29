# Host và authority: xác định máy chủ đích trong yêu cầu

Một địa chỉ IP có thể phục vụ hàng chục website, và một hostname có thể trỏ đến nhiều địa chỉ IP qua DNS hoặc CDN. Vì vậy, **biết client đang kết nối đến địa chỉ IP nào chưa đủ để biết HTTP request nhắm đến website hoặc tài nguyên nào**. HTTP sử dụng thông tin về **authority** — thường được thể hiện bằng trường `Host` trong HTTP/1.1 và pseudo-header `:authority` trong HTTP/2, HTTP/3 — để nhận diện máy chủ đích trong ngữ cảnh target URI.

Đây là bài học thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu của module là hiểu trọn hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; từ đó phân tích đúng cache, redirect, content negotiation và lỗi truyền tải. Bài này tập trung vào **Host và authority**, đặc biệt là cách chúng tác động đến định tuyến, virtual hosting, proxy, TLS và xử lý lỗi.

Sau bài học, bạn có thể:

- Tách `scheme`, `host`, `port`, `authority`, `path` và `query` của một URI.
- Giải thích tại sao HTTP/1.1 cần `Host`, và tại sao HTTP/2/3 sử dụng `:authority`.
- Phân tích đúng máy chủ đích khi client đi qua forward proxy, reverse proxy, load balancer hoặc TLS.
- Nhận diện những trường hợp sai `Host`/`:authority` gây lỗi định tuyến, cache và bảo mật.

## 1. Phân biệt host, authority, origin và địa chỉ kết nối

Xét URI:

```text
https://api.example.test:8443/orders/42?view=short#details
│       │                │    │          │         │
scheme  host             port path       query     fragment
        └──────── authority ────────┘
```

Trong hình, **authority chỉ gồm `api.example.test:8443`**; dấu ngoặc minh họa khái niệm, không phải cú pháp URI. Phần `/orders/42` là path và **không thuộc authority**.

| Khái niệm | Giá trị ví dụ | Dùng để làm gì? |
|---|---|---|
| Scheme | `https` | Xác định giao thức truy cập và ngữ cảnh kết nối bảo vệ bằng TLS. |
| Host | `api.example.test` | Định danh máy chủ logic theo tên DNS hoặc địa chỉ IP literal. |
| Port | `8443` | Xác định cổng dịch vụ trên đích; là một phần của authority nếu được nêu. |
| Authority | `api.example.test:8443` | Phần định danh máy chủ và cổng trong URI HTTP. |
| Origin | `https://api.example.test:8443` | Bộ ba `scheme`, `host`, `port` được chuẩn hóa theo quy tắc origin; dùng trong các mô hình như same-origin. |
| Path + query | `/orders/42?view=short` | Xác định tài nguyên/truy vấn bên trong đích. |
| Fragment | `#details` | Do client dùng để điều hướng; không được gửi như fragment trong HTTP request-target. |
| Địa chỉ kết nối | Ví dụ `192.0.2.10:8443` | Địa chỉ mạng client thực sự mở kết nối; có thể là CDN hoặc load balancer. |

**Host khác authority:** `api.example.test` là host, còn `api.example.test:8443` là authority. Khi cổng không được nêu trong URI, authority chỉ gồm hostname, ví dụ `api.example.test`. Với HTTP, cổng mặc định của `http` là **80**, của `https` là **443**. Ví dụ `https://api.example.test/` và `https://api.example.test:443/` có cùng origin sau chuẩn hóa, nhưng **chuỗi authority trong hai URI có thể khác nhau** vì URI thứ hai ghi cổng tường minh.

**Host không phải luôn là tên DNS:** địa chỉ IPv4 hoặc IPv6 literal cũng có thể làm host. Với IPv6, cú pháp URI cần dấu ngoặc vuông để không lẫn dấu `:` trong địa chỉ với dấu tách cổng:

```text
http://127.0.0.1:8080/health
http://[2001:db8::10]:8080/health
```

Khi dùng hostname quốc tế hóa, client cần chuyển đổi sang biểu diễn tên miền phù hợp với DNS và cú pháp URI (thường là IDNA/Punycode). Không nên tự ghép hostname Unicode hoặc chuỗi chứa dấu cách vào header mà không qua thư viện URI hợp lệ.

Một URI HTTP thông thường **không chứa username/password trong authority**. Dù cú pháp URI tổng quát có khái niệm `userinfo`, không nên tạo hoặc chấp nhận `https://user:password@api.example.test/` làm địa chỉ đích trong giao tiếp HTTP hiện đại: việc này dễ gây nhầm lẫn danh tính host và rò rỉ thông tin.

## 2. Vì sao một địa chỉ IP có thể cần nhiều Host?

Giả sử cùng một reverse proxy lắng nghe tại `203.0.113.20:443` cho hai tên miền:

```text
             DNS                          TLS / HTTP
shop.example.test  ──┐
                     ├──> 203.0.113.20:443 ──> Reverse proxy
blog.example.test  ──┘                              │
                                               ┌─────┴─────┐
                                               ▼           ▼
                                             Shop         Blog
```

Client gửi `GET / HTTP/1.1` đến cùng IP nhưng với `Host: shop.example.test` hoặc `Host: blog.example.test`. Reverse proxy có thể chọn ứng dụng tương ứng dựa trên host; ứng dụng sau đó định tuyến bằng path và method.

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

```http
GET /articles/42 HTTP/1.1
Host: blog.example.test
Accept: text/html

```

Ở cả hai ví dụ, **địa chỉ socket có thể giống nhau**, nhưng **target URI** khác nhau. Ngay cả `GET / HTTP/1.1` với hai `Host` khác nhau cũng có thể nhận hai website hoàn toàn khác nhau. Cơ chế này được gọi là **name-based virtual hosting**.

> Các tên miền `example.test` và IP thuộc dải ví dụ như `203.0.113.20` chỉ nhằm mô tả; chúng không giả định có máy chủ thực tế đang hoạt động.

## 3. Header `Host` trong HTTP/1.1

HTTP/1.1 gửi yêu cầu thông thường bằng một **request-line** và các header field:

```http
GET /orders/42?view=short HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

Ở đây:

- `GET` là method.
- `/orders/42?view=short` là **request-target dạng origin-form**, không chứa host.
- `Host: api.example.test:8443` cung cấp authority của target URI.
- `HTTP/1.1` biểu diễn phiên bản giao thức trên request-line.

Với kết nối HTTPS được cấu hình cho `api.example.test:8443`, server có thể xác định target URI tương ứng là `https://api.example.test:8443/orders/42?view=short`. Trong HTTP/1.1, request-line **không tự mang scheme** khi dùng origin-form; scheme được xác định từ ngữ cảnh nhận request.

### 3.1. Quy tắc bắt buộc của `Host`

Theo HTTP/1.1:

1. **Client phải gửi trường `Host`** trong request HTTP/1.1; kể cả request `OPTIONS *` hoặc `CONNECT` thông thường cũng có `Host`.
2. Nếu target URI có authority, client tạo `Host` từ authority đó, **không đưa userinfo vào**.
3. Một request chỉ được có **một trường `Host`**, với giá trị hợp lệ. Server phải phản hồi **`400 Bad Request`** nếu request HTTP/1.1 thiếu `Host`, có nhiều trường `Host`, hoặc `Host` không hợp lệ.
4. `Host` phải biểu diễn đúng host và cổng của đích mà client định yêu cầu. Không tùy tiện dùng IP kết nối thay cho hostname chỉ vì DNS phân giải hostname đó ra IP.
5. Khi cổng là một phần được ghi tường minh trong authority của target URI, `Host` cần mang cổng tương ứng.

Ví dụ request thiếu Host:

```http
GET /health HTTP/1.1
Accept: application/json

```

Ví dụ chứa hai Host:

```http
GET /health HTTP/1.1
Host: api.example.test
Host: admin.example.test

```

Cả hai đều phải được server HTTP/1.1 xem là request không hợp lệ và trả `400 Bad Request`. **Không có quy tắc “Host cuối cùng thắng” hoặc “Host đầu tiên thắng”** để ứng dụng tự lựa chọn.

### 3.2. Cổng trong `Host`: có và không có

```http
GET /health HTTP/1.1
Host: api.example.test

```

Nếu target URI là `https://api.example.test/health`, authority không ghi cổng. Ngược lại, với `https://api.example.test:8443/health`, request có:

```http
GET /health HTTP/1.1
Host: api.example.test:8443

```

Đừng suy luận “thấy `:443` trong `Host` thì chắc chắn request đang dùng HTTPS”. `Host` **không mang scheme**, và cổng tùy ý có thể chạy nhiều loại dịch vụ. Scheme được biết từ target URI hoặc ngữ cảnh kết nối. Ngược lại, `Host: api.example.test` không tự quyết định cổng mạng mà client đã kết nối.

Tên DNS không phân biệt chữ hoa/chữ thường trong phép so sánh theo DNS, nhưng **path và query có thể phân biệt**, còn cách chuẩn hóa authority phải dựa trên URI và quy tắc hệ thống. Khi lưu log hoặc tạo cache key, nên dùng parser URI có quy tắc rõ ràng thay vì so sánh những chuỗi chưa chuẩn hóa tùy tiện.

### 3.3. `Host` trong bốn dạng request-target

| Request-target HTTP/1.1 | Request-line minh họa | Vai trò của `Host` |
|---|---|---|
| **Origin-form** | `GET /items/42 HTTP/1.1` | Chỉ ra host/port vì request-line chỉ mang path và query. |
| **Absolute-form** | `GET http://shop.example.test/items HTTP/1.1` | Client vẫn gửi `Host`; proxy sử dụng authority trong URI của request-line để xác định đích. |
| **Authority-form** | `CONNECT shop.example.test:443 HTTP/1.1` | Header `Host` cũng mang authority đích; request-target dành riêng cho CONNECT. |
| **Asterisk-form** | `OPTIONS * HTTP/1.1` | `Host` xác định server được hỏi, còn `*` nghĩa là không nhắm tới một path cụ thể. |

**Absolute-form qua forward proxy** cần đặc biệt chú ý. Nếu request-line ghi URI đầy đủ:

```http
GET http://shop.example.test/catalog HTTP/1.1
Host: unexpected.example.test

```

Một **forward proxy HTTP/1.1** tuân thủ chuẩn phải lấy authority từ **absolute-form request-target**, bỏ qua giá trị `Host` nhận được khi xác định đích, và tạo lại `Host` phù hợp khi chuyển tiếp. Nó không được chọn `unexpected.example.test` làm đích chỉ vì trường Host mâu thuẫn. Đây là quy tắc của proxy khi xử lý absolute-form, **không phải** giấy phép để client cố tình tạo request thiếu nhất quán.

### 3.4. `Host` không phải thông tin xác thực

`Host: admin.example.test` chỉ là một **giá trị do client gửi**; tự nó không chứng minh client là quản trị viên, đang ở mạng nội bộ hoặc có quyền truy cập tài nguyên. Server cần xác thực và phân quyền độc lập, kể cả khi chỉ một số hostname dành cho giao diện quản trị.

## 4. HTTP/2 và HTTP/3: `:authority` thay cho request-line

HTTP/2 và HTTP/3 giữ ngữ nghĩa của target URI nhưng **không truyền** dòng văn bản `GET /orders HTTP/1.1`. Chúng biểu diễn method, scheme, authority và path trong **pseudo-header fields**.

Ví dụ logic cho request HTTP/2 hoặc HTTP/3:

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /orders/42?view=short
accept: application/json
```

| Ý nghĩa | HTTP/1.1 với origin-form | HTTP/2 và HTTP/3 |
|---|---|---|
| Method | Trong request-line | `:method` |
| Scheme | Từ target URI/ngữ cảnh kết nối | `:scheme` |
| Authority | `Host: api.example.test:8443` | `:authority: api.example.test:8443` |
| Path và query | `/orders/42?view=short` trong request-line | `:path: /orders/42?view=short` |
| Phiên bản | `HTTP/1.1` trong request-line | Từ giao thức kết nối |

**Lưu ý:** ví dụ trên là cách hiển thị **ngữ nghĩa**, không phải dữ liệu wire. HTTP/2 dùng framing và nén header HPACK; HTTP/3 dùng QUIC và nén header QPACK. Pseudo-header phải xuất hiện trước header thông thường, còn tên header thông thường ở dạng chữ thường.

Trong các request HTTP/2/3 thông thường, `:authority` diễn đạt authority của target URI. Nếu đồng thời tồn tại header `host`, hai giá trị không nên mâu thuẫn; gateway và server cần áp dụng kiểm tra cú pháp/nhất quán đúng giao thức, tránh tự ý chọn một trong hai. Khi `:authority` có mặt, intermediary không nên dùng một `host` khác để suy đoán target URI.

### `CONNECT` và `OPTIONS *` vẫn có ngoại lệ

Với `CONNECT` theo ngữ nghĩa truyền thống trên HTTP/2:

```text
:method: CONNECT
:authority: api.example.test:443
```

Request này không mang `:scheme` và `:path` như request thường. Các biến thể **extended CONNECT** được mở rộng bằng giao thức khác có quy tắc riêng, nên không áp dụng ví dụ này cho mọi loại tunnel.

Với `OPTIONS *` khi biểu diễn bằng HTTP/2/3, `:path` có thể là `*` theo ngữ nghĩa nhắm đến server nói chung.

### Gateway chuyển đổi giữa HTTP/1.1 và HTTP/2/3

Một gateway nhận:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /health
```

Nếu chuyển thành HTTP/1.1 ở chặng sau, nó cần biểu diễn request nhất quán, ví dụ:

```http
GET /health HTTP/1.1
Host: api.example.test

```

Khi chuyển đổi, gateway phải giữ **đúng target URI và authority**, kiểm tra các giá trị mâu thuẫn, đồng thời tuân thủ quy tắc riêng về header kết nối. Việc “hạ cấp” giao thức không cho phép đổi âm thầm đích mà client đã yêu cầu.

## 5. DNS, IP đích, TLS SNI và Host là những lớp khác nhau

Khi gọi một HTTPS URL, client thường trải qua các bước:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant D as DNS resolver
    participant E as CDN / TLS endpoint
    participant A as HTTP application
    C->>D: Tra địa chỉ api.example.test
    D-->>C: Trả về IP (có thể có nhiều IP)
    C->>E: Kết nối tới IP:443
    C->>E: TLS ClientHello (có thể có SNI và ALPN)
    E-->>C: TLS handshake, chứng chỉ
    Note over C,E: Client kiểm tra danh tính server theo hostname dự định
    C->>E: HTTP request tới api.example.test
    E->>A: Định tuyến theo authority, path, method...
    A-->>E: HTTP response
    E-->>C: HTTP response
```

Các thông tin này đóng vai trò khác nhau:

| Lớp | Giá trị thường gặp | Mục đích |
|---|---|---|
| DNS | `api.example.test → 203.0.113.20` | Tìm địa chỉ mạng để mở kết nối. |
| TCP/QUIC | `203.0.113.20:443` | Chọn endpoint vận chuyển. |
| TLS SNI | `api.example.test` | Giúp máy chủ chọn cấu hình/chứng chỉ TLS khi cần. |
| TLS certificate | Danh tính hợp lệ cho hostname | Client xác minh máy chủ được kết nối có quyền đại diện cho hostname yêu cầu. |
| ALPN | Ví dụ `h2`, `http/1.1` | Thương lượng giao thức ứng dụng trên kết nối TLS. |
| HTTP `Host` / `:authority` | `api.example.test` | Chọn đích HTTP logic và virtual host. |
| Path + method | `GET /orders/42` | Chọn tài nguyên và thao tác của request. |

**SNI không phải `Host`.** SNI là một phần của bước TLS handshake, còn `Host`/`:authority` thuộc thông điệp HTTP. Chúng thường cùng hostname trong request đơn giản, nhưng có thể khác trong hệ thống dùng kết nối chung, proxy hoặc HTTP/2 connection coalescing; server vẫn phải xác định quyền phục vụ authority của từng request.

**Địa chỉ IP không phải bằng chứng về quyền phục vụ mọi hostname.** CDN có thể dùng cùng IP cho nhiều miền. Trình duyệt/client cần kiểm tra chứng chỉ TLS phù hợp hostname của URL; một kết nối mã hóa thành công không tự làm cho bất kỳ `Host` nào trở thành hợp lệ.

**CORS `Origin` khác host đích.** Header `Origin: https://app.example.test` mô tả origin của ngữ cảnh gửi yêu cầu (ví dụ ứng dụng web), trong khi `Host: api.example.test` chỉ máy chủ nhận yêu cầu:

```http
GET /profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test

```

Ở đây `app.example.test` là nguồn gửi trong ngữ cảnh CORS; `api.example.test` là đích. Không được dùng `Origin` thay `Host` để định tuyến, cũng không được xem bất kỳ header nào trong hai header đó là cơ chế xác thực người dùng.

## 6. Proxy và load balancer: authority đi qua nhiều chặng

### 6.1. Forward proxy phục vụ phía client

Khi gửi HTTP qua forward proxy, client thường dùng **absolute-form** để proxy biết origin:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward proxy
    participant O as Origin
    C->>P: GET http://shop.example.test/items/42 HTTP/1.1
    Note over P: Xác định đích từ absolute URI
    P->>O: GET /items/42 HTTP/1.1, Host: shop.example.test
    O-->>P: HTTP/1.1 200 OK
    P-->>C: HTTP/1.1 200 OK
```

Trong ví dụ này, proxy có thể gửi origin-form khi nói chuyện trực tiếp với origin, nhưng nếu proxy tiếp tục chuyển cho **một proxy khác**, chặng đó có thể vẫn cần absolute-form.

Với HTTPS qua HTTP forward proxy truyền thống, client thường yêu cầu tunnel trước:

```http
CONNECT shop.example.test:443 HTTP/1.1
Host: shop.example.test:443

```

Sau response 2xx cho `CONNECT`, client thực hiện TLS handshake với đích trong tunnel rồi gửi HTTP request bình thường. Proxy chỉ thấy endpoint tunnel; với TLS end-to-end, proxy không mặc nhiên đọc được path, body hay `Host` HTTP bên trong.

### 6.2. Reverse proxy và ingress phục vụ phía server

Ở mô hình reverse proxy, client gọi URL công khai; proxy nhận request và lựa chọn upstream phù hợp:

```text
Client: https://api.example.test/orders/42
             │
             ▼
    Ingress / reverse proxy
      ├── Host: api.example.test  -> order-service.internal:8080
      └── Host: blog.example.test -> content-service.internal:8081
```

Ở chặng giữa client và proxy, authority công khai là `api.example.test`. Ở chặng proxy tới upstream, host kết nối mạng có thể là `order-service.internal`; tùy cấu hình proxy, header `Host` được giữ nguyên hoặc viết lại để upstream định tuyến. Vì thế:

- **Host nhìn từ client** không nhất thiết bằng hostname của upstream.
- **Host được upstream nhận** phụ thuộc chính sách rewrite của proxy.
- Nếu backend cần tạo URL tuyệt đối hoặc redirect, nó phải dùng **public origin đã xác thực qua cấu hình đáng tin cậy**, không tự suy đoán từ một header client có thể làm giả.

Trong một số triển khai, proxy thêm `Forwarded: host=api.example.test;proto=https` hoặc các header phổ biến như `X-Forwarded-Host` và `X-Forwarded-Proto`. Những header này phản ánh metadata của chặng trước **chỉ khi proxy đáng tin cậy quản lý chúng**. Ứng dụng phải biết danh sách proxy được tin cậy và cách loại bỏ header giả mạo do client tự đưa vào.

### 6.3. Connection coalescing và `421 Misdirected Request`

HTTP/2 có thể tái sử dụng một kết nối TLS cho nhiều origin khi thỏa các điều kiện nghiêm ngặt về danh tính và khả năng phục vụ. Điều đó **không biến các origin thành một**: từng request vẫn mang `:authority` của đích riêng.

Nếu server nhận request trên một kết nối mà nó không được cấu hình hoặc không có quyền phục vụ target URI được chỉ định, server có thể trả:

```http
HTTP/1.1 421 Misdirected Request
Content-Length: 0

```

`421` minh họa rằng **authority và kết nối không phù hợp**. Mã này có thể xuất hiện trong các tình huống liên quan đến lựa chọn kết nối, SNI, định tuyến upstream và connection reuse. Không nên “chữa” mọi lỗi `421` bằng cách cố gửi một Host khác; phải kiểm tra cấu hình phục vụ origin, chứng chỉ, tuyến proxy và kết nối.

## 7. Host/authority ảnh hưởng thế nào đến cache, redirect và bảo mật?

### 7.1. Cache phải phân biệt đúng đích

Hai request sau **không nhắm cùng target URI**, dù method và path giống nhau:

```http
GET /offers HTTP/1.1
Host: store-a.example.test

```

```http
GET /offers HTTP/1.1
Host: store-b.example.test

```

Cache dùng khóa đúng phải phân biệt **scheme, authority và path/query** theo quy tắc khóa cache. `Vary` trong response giúp xét thêm những header chọn biểu diễn (ví dụ `Accept-Language`), nhưng **không thay thế authority trong cache key**. Nếu proxy chỉ tạo cache key từ path `/offers`, dữ liệu của site A có thể bị trả nhầm cho site B — một lỗi nghiêm trọng trong hệ thống đa tenant.

### 7.2. Redirect và URL tuyệt đối phải dùng authority đúng

Giả sử server muốn đưa người dùng từ `/old` tới `/new`:

```http
HTTP/1.1 308 Permanent Redirect
Location: /new
Content-Length: 0

```

Đây là redirect bằng **tham chiếu tương đối**, client giải quyết `/new` theo URI của request hiện tại. Nếu server tạo `Location: https://api.example.test/new`, hostname trong URL tuyệt đối phải dựa trên cấu hình/authority hợp lệ. Không ghép trực tiếp giá trị `Host` chưa kiểm tra vào `Location`, link xác nhận email hoặc đường dẫn đặt lại mật khẩu; kẻ tấn công có thể gửi Host giả để gây **Host header injection**, open redirect hoặc liên kết sai miền.

### 7.3. Quy tắc ứng dụng không thay thế xác thực đích

Một số hệ thống dùng subdomain để chia tenant, ví dụ `tenant-a.example.test` và `tenant-b.example.test`. Khi đó `Host` có thể giúp xác định **tenant được yêu cầu**, nhưng backend vẫn cần kiểm tra **người dùng có quyền truy cập tenant đó hay không**. Chỉ dựa vào hostname do client gửi sẽ dễ dẫn tới truy cập chéo tenant.

Về bảo mật, có ba ranh giới cần giữ rõ:

1. **Host/authority là đầu vào của định tuyến, có thể do client kiểm soát.** Validate theo danh sách host, suffix hợp lệ và cổng được phép; không tin mọi hostname trỏ cùng IP.
2. **TLS xác thực danh tính endpoint cho hostname dự định**, còn HTTP authorization xác thực và phân quyền người dùng/token. Hai việc này độc lập.
3. **Proxy/gateway phải thống nhất cách đọc authority**, tránh lớp đầu cho phép một Host nhưng lớp sau định tuyến theo header hoặc request-target khác. Những sai lệch có thể dẫn tới cache poisoning, bypass chính sách hoặc định tuyến nhầm upstream.

## 8. Thực hành phân tích Host bằng `curl`

Các ví dụ dùng một HTTP server thử nghiệm do bạn kiểm soát ở `127.0.0.1:8080`. Chúng minh họa `Host` mà request gửi tới server; không giả định server đã có các route tương ứng.

### 8.1. Một IP, hai Host khác nhau

```bash
curl --http1.1 -v \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1:8080/'
```

```bash
curl --http1.1 -v \
  -H 'Host: blog.example.test' \
  'http://127.0.0.1:8080/'
```

Trong cả hai lần, kết nối TCP đi đến `127.0.0.1:8080`, nhưng giá trị `Host` khác nhau. Nếu server có cấu hình name-based virtual hosting, nó có thể định tuyến hai request tới hai website khác nhau. Nếu không, nó có thể dùng site mặc định hoặc trả lỗi; đó là hành vi cấu hình của server.

### 8.2. Kiểm tra Host và SNI nhất quán khi dùng HTTPS

Nếu bạn có **HTTPS server thử nghiệm** tại `127.0.0.1:8443` với chứng chỉ hợp lệ cho `api.example.test`, có thể định tuyến kết nối bằng `--resolve` mà vẫn giữ hostname trong URL:

```bash
curl --http1.1 -v \
  --resolve 'api.example.test:8443:127.0.0.1' \
  'https://api.example.test:8443/health'
```

Lệnh yêu cầu curl kết nối tới địa chỉ kiểm thử nhưng vẫn dùng hostname `api.example.test` cho việc xác minh TLS/SNI phù hợp và tạo `Host: api.example.test:8443`. Nếu chứng chỉ không khớp hoặc CA chưa được tin cậy, curl có thể dừng ở lỗi TLS **trước khi gửi HTTP request**. Không cần tắt xác thực chứng chỉ chỉ để kiểm tra Host.

### 8.3. Quan sát HTTP/2 `:authority`

Với server có hỗ trợ HTTP/2 và curl được build cùng hỗ trợ HTTP/2:

```bash
curl --http2 -v 'https://api.example.test/health'
```

Phần verbose của curl có thể hiển thị thông tin được diễn giải dưới dạng `:authority: api.example.test`. Đây là mô tả logic của header block; HTTP/2 không truyền request-line dạng HTTP/1.1. Nếu mục đích là kiểm tra virtual host trong HTTP/2, hãy đối chiếu `:scheme`, `:authority`, `:path` và ngữ cảnh TLS, thay vì chỉ tìm chuỗi `Host:`.

## 9. Chẩn đoán lỗi theo từng lớp

| Triệu chứng | Kiểm tra trước | Diễn giải thường gặp |
|---|---|---|
| `400 Bad Request` | Số lượng `Host`, cú pháp authority, dấu ngoặc IPv6, cổng | Request HTTP/1.1 thiếu/trùng/sai Host hoặc cú pháp request không hợp lệ. |
| `404 Not Found` | `Host`/`:authority`, route, path, cấu hình virtual host | Request có thể bị chuyển vào site hoặc ứng dụng không có tài nguyên đó. |
| `421 Misdirected Request` | Origin được phục vụ, SNI, chứng chỉ, HTTP/2 reuse, ingress | Server/kết nối không phù hợp với authority của request. |
| `502 Bad Gateway` | Mapping host đến upstream, địa chỉ/cổng upstream | Gateway có thể không nhận được response hợp lệ từ upstream; chưa đủ kết luận Host sai. |
| `403 Forbidden` | Host allowlist, chính sách truy cập, quyền tài khoản | Server có thể từ chối host hoặc thao tác theo chính sách; kiểm tra log. |
| TLS certificate mismatch | Hostname URL, SNI, SAN trong chứng chỉ | Xảy ra trước HTTP status; đổi `Host` không sửa được chứng chỉ sai. |
| Redirect sang miền lạ | `Host`, `Forwarded`, `X-Forwarded-Host`, base URL | Server có thể xây URL tuyệt đối từ metadata không đáng tin cậy. |
| Nội dung của site khác | Host/authority, cache key, virtual host, proxy rewrite | Có thể do định tuyến hoặc cache không phân biệt authority. |

Khi debug một request qua nhiều chặng, ghi lại **scheme ban đầu**, **authority mà client định gọi**, **IP/cổng kết nối**, **Host hoặc `:authority` ở từng chặng**, **SNI/TLS**, **upstream được chọn** và **status cuối cùng**. Chỉ ghi những dữ liệu cần thiết; tránh log cookie, access token hoặc thông tin nhạy cảm trong query.

Quy trình đọc log đơn giản:

1. **Xác định URI người dùng định gọi:** ví dụ `https://api.example.test/orders/42`.
2. **Xác định kết nối tới đâu:** DNS, load balancer, TLS endpoint, proxy.
3. **So sánh thông tin đích ở từng lớp:** SNI, `Host`/`:authority`, `Forwarded` đáng tin cậy.
4. **Kiểm tra route sau khi chọn host:** method và path, upstream/service thực tế.
5. **Đối chiếu response:** `400`, `404`, `421`, lỗi TLS hoặc timeout chỉ ra các nhóm nguyên nhân khác nhau.

## 10. Bài tập áp dụng

### Bài 1 — Tách authority

Với URI `https://[2001:db8::10]:9443/v1/items?lang=vi#top`, hãy tìm scheme, host, port, authority, path, query và phần không gửi trong HTTP request.

**Đáp án:** Scheme `https`; host là IPv6 literal `[2001:db8::10]` theo cú pháp URI; port `9443`; authority `[2001:db8::10]:9443`; path `/v1/items`; query `lang=vi`. Fragment `#top` chỉ dùng ở phía client, không được gửi như fragment trong request-target. Với origin-form HTTP/1.1, request-line là `GET /v1/items?lang=vi HTTP/1.1`, header Host là `[2001:db8::10]:9443`.

### Bài 2 — Hai request tới cùng IP

Client kết nối đến `203.0.113.20:80` và gửi:

```http
GET / HTTP/1.1
Host: tenant-a.example.test

```

Lần sau vẫn kết nối cùng IP/cổng và gửi `Host: tenant-b.example.test`. Hai request có bắt buộc nhận cùng nội dung không?

**Đáp án:** Không. Cùng địa chỉ mạng không đồng nghĩa cùng target URI. Với name-based virtual hosting, server có thể chọn hai site/tenant khác nhau theo `Host`. Quyền đọc dữ liệu tenant vẫn phải được ứng dụng kiểm tra độc lập.

### Bài 3 — Thiếu hoặc trùng `Host`

Một HTTP/1.1 client gửi:

```http
GET /health HTTP/1.1
Host: api.example.test
Host: backup.example.test

```

Server được chọn `backup.example.test` vì dòng Host cuối cùng không?

**Đáp án:** Không. Nhiều dòng `Host` trong một request HTTP/1.1 là không hợp lệ; server phải trả `400 Bad Request` thay vì tự chọn một dòng.

### Bài 4 — Forward proxy và Host không khớp

```http
GET http://catalog.example.test/items HTTP/1.1
Host: portal.example.test

```

Nếu forward proxy HTTP/1.1 nhận request này, nó dựa vào đâu để chọn origin?

**Đáp án:** Với absolute-form, proxy xác định đích từ URI trong request-line: `catalog.example.test`. Proxy phải bỏ qua giá trị `Host` mâu thuẫn khi xác định đích và tạo `Host` phù hợp nếu chuyển tiếp. Client nên tạo request nhất quán để tránh các tầng xử lý khác nhau.

### Bài 5 — Phân biệt Origin và Host

```http
POST /checkout HTTP/1.1
Host: payments.example.test
Origin: https://store.example.test
Content-Length: 0

```

Hostname nào là đích HTTP và hostname nào là nguồn của ngữ cảnh gọi?

**Đáp án:** Đích là `payments.example.test`; origin của ngữ cảnh gửi là `https://store.example.test`. `Origin` không thay thế `Host`, và server vẫn phải kiểm tra xác thực/phân quyền cho thao tác checkout.

### Bài 6 — `:authority` trên HTTP/2

Gateway nhận header block logic:

```text
:method: GET
:scheme: https
:authority: docs.example.test
:path: /guides/http?edition=2026
```

Khi chuyển sang HTTP/1.1 trực tiếp tới origin, request-line và Host hợp lý là gì?

**Đáp án:** `GET /guides/http?edition=2026 HTTP/1.1` và `Host: docs.example.test`. Gateway phải giữ đúng ngữ nghĩa của target URI khi đổi biểu diễn giao thức.

## Ghi nhớ

**Host** là hostname hoặc địa chỉ IP literal xác định máy chủ logic; **authority** thường là `host[:port]`; **origin** là `scheme + host + port` sau chuẩn hóa. HTTP/1.1 dùng header **`Host`** bắt buộc, còn HTTP/2 và HTTP/3 biểu diễn authority chủ yếu qua **`:authority`**.

Khi xác định máy chủ đích, luôn tách bạch **DNS/IP kết nối**, **TLS SNI và danh tính chứng chỉ**, **HTTP Host/authority**, **path/method** và **quyền người dùng**. Sai khác giữa các lớp này giải thích nhiều lỗi virtual hosting, redirect, cache và giao tiếp qua proxy.

**Tài liệu chuẩn để tra cứu:** RFC 9110 (*HTTP Semantics*: URI, origin, target URI, Host, `421`), RFC 9112 (*HTTP/1.1*: Host và request-target), RFC 9113 (*HTTP/2*: pseudo-header), RFC 9114 (*HTTP/3*), RFC 3986 (*URI Generic Syntax*) và RFC 6454 (*The Web Origin Concept*).
