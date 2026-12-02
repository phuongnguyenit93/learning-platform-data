# Phân tích URL và xác định phần được gửi trong yêu cầu

Khi người dùng nhập một URL vào trình duyệt hoặc ứng dụng Java tạo một `HttpRequest`, có phải **toàn bộ URL được chuyển nguyên văn vào dòng request HTTP** không? **Không phải trong mọi trường hợp.** Với request thông thường đi trực tiếp đến origin bằng HTTP/1.1, **path và query** nằm trong *request target*; **host và port** được thể hiện trong `Host`; **scheme** quyết định cách kết nối (HTTP hay HTTPS) nhưng không viết vào origin-form request target; còn **fragment sau dấu `#` không được gửi đến server**.

Ví dụ, URL:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

được phân tích khác với request HTTP/1.1 tương ứng:

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

Bạn nhìn thấy `/v1/books/42` và query trong dòng đầu, `api.example.test:8443` trong `Host`, nhưng **không có `#reviews`**. Method `GET` và `Accept` là thông tin **của HTTP request**, không phải thành phần tự có bên trong URL.

Đây là bài **thực hành tổng hợp** trong học phần HTTP request–response fundamentals. Bạn sẽ **tách các thành phần URL**, **dự đoán thông điệp gửi đi**, rồi **đối chiếu bằng trace thực** qua `curl`, trình duyệt DevTools hoặc Java 11+ `URI`/`HttpClient`. Bài cũng xét các trường hợp khác nhau của HTTP/1.1, HTTP/2, HTTP/3, proxy, CONNECT, percent-encoding, redirect và cache để tránh học thuộc một mẫu duy nhất rồi áp dụng sai.

## 1. Mục tiêu và sản phẩm thực hành

Sau bài này, bạn sẽ có thể:

1. Xác định **scheme, authority, userinfo, host, port, path, query và fragment** trong một URL HTTP(S).
2. Phân biệt **URL**, **request target**, **request header fields**, **request body** và **thông tin kết nối**.
3. Viết đúng request line `GET /path?query HTTP/1.1` và `Host` cho một request đi trực tiếp tới origin.
4. Biết URL được biểu diễn ra sao qua **pseudo-headers** của HTTP/2 và HTTP/3.
5. Giải thích vì sao **fragment không gửi đến server**, trong khi query có thể được gửi, và vì sao **method không nằm trong URL**.
6. Phát hiện sai sót liên quan đến encoding, IPv6, port, relative URL, proxy, cache hoặc redirect.
7. Thu trace, lập bảng phân tích và giải các bài tập có đáp án.

**Sản phẩm cần nộp:** Một bảng tách URL; một hoặc nhiều cặp request–response từ lab; một sơ đồ Mermaid thể hiện đường đi; bảng so sánh **“có trong URL / xuất hiện ở đâu trong HTTP / không gửi”**; phần tự kiểm tra có giải thích.

## 2. Cấu trúc một URL HTTP(S)

Xét ví dụ chính:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

```text
  https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
  └─┬─┘   └──────┬─────────┘ └┬┘└────┬─────┘ └──────────┬──────────┘ └──┬──┘
 scheme          host          port    path              query          fragment
            └──────── authority ──────────┘
```

| Thành phần | Giá trị | Tác dụng |
| --- | --- | --- |
| **Scheme** | `https` | Chọn cơ chế truy cập; với HTTPS cần bảo vệ kết nối phù hợp |
| **Authority** | `api.example.test:8443` | Thông tin định danh authority của tài nguyên |
| **Host** | `api.example.test` | Tên host dùng để định tuyến, có thể cần DNS |
| **Port** | `8443` | Cổng TCP hoặc QUIC theo giao thức sử dụng; trong ví dụ là cổng không mặc định |
| **Path** | `/v1/books/42` | Định danh đường dẫn tài nguyên trong target URI |
| **Query** | `lang=vi&fields=id%2Ctitle` | Chuỗi query; nội dung/ý nghĩa do ứng dụng diễn giải |
| **Fragment** | `reviews` | Tham chiếu một phần hoặc trạng thái ở phía client, **không gửi trong HTTP request** |

**Phân biệt các dấu phân cách:** `:` trong `https:` tách scheme, `//` bắt đầu authority, dấu `:` sau host bắt đầu port, `?` bắt đầu query, còn `#` bắt đầu fragment. Những ký tự trong dữ liệu thực tế có thể được percent-encode; không thể cứ tách ở mọi dấu `:` hoặc `/` rồi giả định đã phân tích đúng.

### 2.1. Phần authority có thể có userinfo

Cú pháp URI tổng quát cho phép authority có dạng:

```text
[userinfo@]host[:port]
```

Ví dụ **chỉ dùng để phân tích cú pháp, không khuyến khích sử dụng**:

```text
https://alice:example-password@api.example.test:8443/v1/books/42
```

Ở đây `alice:example-password` là **userinfo** trong URL; nó **không phải** giá trị cần chép vào `Host`. Thực tế trình duyệt hoặc client có thể từ chối hay xử lý đặc biệt URL có userinfo. **Không đặt mật khẩu/token trong URL**: nó có thể bị lộ qua log, lịch sử, báo lỗi hoặc nhiều kênh khác.

**Khuyến nghị cho lab:** Dùng URL không có userinfo. Chọn HTTP authentication phù hợp qua request headers và cơ chế bảo mật đã được hệ thống thiết kế.

## 3. Thành phần nào thực sự xuất hiện trong HTTP request?

Câu trả lời phụ thuộc **phiên bản giao thức** và **đang kết nối với origin hay forward proxy**. Với HTTP/1.1 request **gửi trực tiếp tới origin**, dạng thường gặp là **origin-form**.

| Phần của URL hoặc request | HTTP/1.1 trực tiếp đến origin | Ghi chú |
| --- | --- | --- |
| Scheme `https` | **Không nằm trong origin-form request target** | Xác định cách kết nối/bảo mật; có thể xuất hiện trong dạng request khác |
| Host `api.example.test` | Trường **`Host: api.example.test:8443`** | Không gộp vào `/v1/books/42` |
| Port `8443` | Trong `Host` vì URL có port tường minh | Cũng ảnh hưởng đích kết nối |
| Path `/v1/books/42` | **Có** trong request line | Path có thể cần chuẩn hóa về `/` nếu rỗng ở HTTP origin-form |
| Query `lang=vi&fields=id%2Ctitle` | **Có** sau dấu `?` trong request target | Không phải request body |
| Fragment `reviews` | **Không gửi** | Không nằm trong request line, `Host` hay body tự động |
| Method `GET` | Trong request line | **Không nằm trong URL** |
| `Accept` | Request header field nếu client gửi | Không tự sinh từ query `fields=...` |
| Request body | Phần content riêng nếu method/request có content | URL không tự biến thành JSON body |

**HTTP/1.1 origin-form:**

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443
Accept: application/json

```

**URL trong thanh địa chỉ** có thể vẫn hiện `#reviews`; đây là thông tin ở phía client. Server không thể dựa vào HTTP request target thông thường để biết người dùng đang ở fragment nào, trừ khi ứng dụng **tự gửi thông tin đó bằng một request riêng**.

### 3.1. Host không đồng nghĩa với đường dẫn

`Host` giúp origin hoặc gateway định tuyến đến đúng virtual host. Hai URL khác host nhưng cùng path:

```text
https://api-a.example.test/items/42
https://api-b.example.test/items/42
```

có thể chọn **hai tài nguyên hoặc ứng dụng khác nhau**. Đừng chỉ lưu `/items/42` rồi suy rằng hai request hoàn toàn giống nhau.

### 3.2. Query không phải HTTP request body

Ví dụ:

```http
GET /search?q=java%20http&lang=vi HTTP/1.1
Host: search.example.test

```

Client đã gửi query trong **request target**, dù request **không có body**. Ngược lại:

```http
POST /search HTTP/1.1
Host: search.example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

Đây là request `POST` có JSON body **12 byte ASCII**; URL không chứa `q=java` trong query. Ứng dụng có thể hỗ trợ một hoặc cả hai cách, nhưng **ý nghĩa nghiệp vụ do endpoint quyết định**, không phải HTTP tự đổi query thành body.

## 4. Mẫu phân tích một URL theo từng bước

Hãy áp dụng trình tự **7 câu hỏi** cho URL ví dụ:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

1. **Scheme là gì?** `https` → yêu cầu kết nối bảo mật thích hợp tới endpoint.
2. **Authority là gì?** `api.example.test:8443` → host và port.
3. **Path là gì?** `/v1/books/42`.
4. **Query là gì?** `lang=vi&fields=id%2Ctitle` → vẫn ở request target, dấu `%2C` giữ ý nghĩa dấu phẩy đã mã hóa.
5. **Fragment là gì?** `reviews` → loại bỏ khỏi phần gửi tới HTTP server.
6. **Method và request headers lấy từ đâu?** Do browser/Java/curl tạo; **không** thể suy ra method `GET` hay `POST` chỉ từ URL.
7. **Request line/headers nào được gửi?** Với HTTP/1.1 origin-form và method GET do người gọi chọn:

```http
GET /v1/books/42?lang=vi&fields=id%2Ctitle HTTP/1.1
Host: api.example.test:8443

```

**Kết luận:** Có **dữ liệu URL không nằm trên wire như một chuỗi URL nguyên vẹn**, nhưng server vẫn biết authority và cách giao tiếp qua thông tin của request/kết nối. Không suy từ “scheme không xuất hiện trong request line” rằng HTTPS hoàn toàn không tồn tại hay không được máy chủ biết.

## 5. Các trường hợp URL dễ làm sai bài thực hành

### 5.1. Path rỗng: request target thường là `/`

URL:

```text
https://example.test
```

không có path tường minh. Với HTTP/1.1 gửi trực tiếp tới origin, request target khi truy cập tài nguyên gốc là:

```http
GET / HTTP/1.1
Host: example.test

```

Với URL:

```text
https://example.test?tab=docs#top
```

request thông thường:

```http
GET /?tab=docs HTTP/1.1
Host: example.test

```

**Không** gửi `GET ?tab=docs HTTP/1.1` trong origin-form của ví dụ này; phần path trống được biểu diễn thành `/`, còn fragment `top` không được gửi.

### 5.2. Query rỗng khác query không có mặt

```text
https://example.test/a
https://example.test/a?
```

URL thứ hai có **dấu `?`** nhưng không có ký tự query sau nó. Cách URI/client/server xử lý sự khác nhau này có thể phụ thuộc vào parser và chuẩn hóa, vì vậy hãy dùng **raw query** và trace thực tế nếu sự khác biệt quan trọng. Đừng tự động kết luận cả hai request được định tuyến giống hệt trong mọi hệ thống.

### 5.3. Dấu `#` không gửi; `%23` có thể được gửi

So sánh:

```text
https://example.test/search?q=part#one
https://example.test/search?q=part%23one
```

Trong URL đầu, `one` là **fragment**; query raw chỉ là `q=part`. Trong URL thứ hai, `%23` là dấu `#` đã percent-encode **nằm trong giá trị query** và có thể được gửi tới server.

Hai request target tương ứng:

```http
GET /search?q=part HTTP/1.1
Host: example.test

```

```http
GET /search?q=part%23one HTTP/1.1
Host: example.test

```

**Không** coi hai URL này tương đương về dữ liệu HTTP server nhìn thấy.

### 5.4. Dấu `?` trong query không nhất thiết mở một query mới

```text
https://example.test/search?q=why?how#section
```

Trước `#`, raw query có thể là `q=why?how`. Dấu `?` đầu tiên phân tách path/query; các dấu `?` tiếp theo có thể là **dữ liệu của query**, tùy cú pháp URI. Không tách một URL thành ba chuỗi query chỉ vì thấy nhiều `?`.

## 6. Percent-encoding: phân biệt raw bytes và giá trị đã giải mã

Trong URI, ký tự đặc biệt hoặc ký tự ngoài ASCII thường được biểu diễn bằng **percent-encoding**. Ví dụ:

```text
http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details
```

| Thành phần | Raw text trong URL | Diễn giải |
| --- | --- | --- |
| Path | `/search` | Đường dẫn request target |
| Raw query | `q=c%C3%A0%20ph%C3%AA&lang=vi` | Sẽ nằm sau `?` trong request target |
| Giá trị khi URL-decode theo UTF-8 | `cà phê` | Ví dụ giá trị tham số `q` ở tầng ứng dụng |
| Fragment | `details` | Không gửi trên HTTP |
| Raw `%20` | Byte space đã mã hóa | Không phải dấu cách literal trong request line |
| Raw `%C3%A0` | Các byte UTF-8 của `à` | Không phải ba ký tự server tự suy từ URL theo quy tắc tùy tiện |

HTTP/1.1 request target thường:

```http
GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1
Host: 127.0.0.1:8080

```

**Cực kỳ quan trọng:** Đừng dùng `String.length()` của chuỗi Unicode để tính `Content-Length` cho một request body; `Content-Length` là số **byte content**, không phải số ký tự Java. Query không có `Content-Length` riêng trong request line.

### 6.1. `+` và khoảng trắng không phải một phép đồng nhất phổ quát

```text
/search?q=java+http
/search?q=java%20http
/search?q=java%2Bhttp
```

Ở cú pháp URI, ký tự `+` là một ký tự của query. Trong quy ước **`application/x-www-form-urlencoded`**, parser có thể diễn giải `+` là khoảng trắng, còn `%2B` là dấu cộng literal. **Không giả định** mọi API đều parse query theo quy tắc form-urlencoded, hoặc ba request target trên đều có cùng ý nghĩa.

### 6.2. Percent-encoded slash và dấu chấm

```text
/files/a%2Fb
/files/a/b
/a/../b
```

Hai đường dẫn đầu có thể được router/backend xử lý khác nhau; dấu `%2F` không nên bị tự giải mã trước khi xác định ý nghĩa path segment. Đường dẫn chứa `..` có thể được chuẩn hóa trong quá trình resolve URL. **Luôn quan sát raw request target thật** thay vì nghĩ URI parser hoặc client sẽ giữ nguyên mọi ký tự đầu vào trong mọi tình huống.

## 7. Host, port, IPv6 và tên miền quốc tế

### 7.1. Port mặc định và port tường minh

Các URL:

```text
http://example.test/a
https://example.test/a
https://example.test:8443/a
```

có **scheme/port kết nối khác nhau**. Port thường dùng của HTTP là 80, của HTTPS là 443, nhưng URL có thể chỉ định port khác. Khi port **được ghi tường minh** trong URI, authority/`Host` tương ứng cần được xử lý theo chuẩn; trong ví dụ thứ ba:

```http
GET /a HTTP/1.1
Host: example.test:8443

```

Đừng tự bỏ `:8443`: đó là cổng khác mặc định và có thể là dịch vụ khác.

### 7.2. IPv6 literal có dấu ngoặc vuông

```text
http://[::1]:8080/api/items/42
```

**Host** ở đây là địa chỉ IPv6 loopback `::1`, còn dấu ngoặc vuông phân định phần host để dấu `:` trong địa chỉ không nhầm với dấu `:` của port. HTTP/1.1 request:

```http
GET /api/items/42 HTTP/1.1
Host: [::1]:8080

```

Máy chủ lab trong phần sau chỉ bind vào `127.0.0.1` (IPv4), nên ví dụ IPv6 này dùng để **phân tích cú pháp**, không phải lời hứa server lab sẽ trả response cho `[::1]`.

### 7.3. Hostname chứa Unicode

Tên miền quốc tế có thể được biểu diễn qua **IDNA/Punycode**. Không chép tùy tiện một chuỗi Unicode hostname thành bytes trong `Host` rồi giả định mọi HTTP client/server đều chấp nhận. Java `URI.getHost()` có thể trả `null` với một số dạng authority không chuẩn hoặc chứa ký tự chưa được chuẩn hóa; hãy kiểm tra và dùng cơ chế IDN đúng chuẩn khi cần.

## 8. Relative URL: phải biết base URI trước khi suy request target

Một relative reference **không phải URL tuyệt đối đầy đủ**. Nó cần một base để xác định URI cuối.

Giả sử base:

```text
https://docs.example.test/v1/guides/page.html
```

Relative reference:

```text
../books/42?lang=vi#intro
```

Sau khi resolve theo quy tắc URI, URI cuối là:

```text
https://docs.example.test/v1/books/42?lang=vi#intro
```

Request origin-form:

```http
GET /v1/books/42?lang=vi HTTP/1.1
Host: docs.example.test

```

**Chỉ sau khi resolve**, bạn mới xác định đúng host, path, query và fragment. Không gửi literal `../books/42?lang=vi#intro` như request target từ trang gốc mà không xét base.

Một relative reference chỉ gồm fragment, ví dụ `#intro`, thường chỉ thay đổi vị trí hoặc trạng thái phía client và **có thể không phát sinh HTTP request mới**. Đây là quan sát quan trọng khi dùng DevTools.

## 9. Ngoại lệ quan trọng: request tới proxy không phải lúc nào cũng origin-form

Tất cả ví dụ trước dùng HTTP/1.1 request gửi **trực tiếp tới origin**. HTTP/1.1 còn có các dạng request target khác. Để phân tích chính xác, phải biết **client đang nói chuyện với ai và đang làm thao tác gì**.

| Dạng request target | Ví dụ request line | Khi nào dùng? |
| --- | --- | --- |
| **origin-form** | `GET /items/42?lang=vi HTTP/1.1` | Hầu hết request tới origin |
| **absolute-form** | `GET http://example.test/items/42?lang=vi HTTP/1.1` | Request thông thường gửi tới một **forward proxy** HTTP |
| **authority-form** | `CONNECT api.example.test:443 HTTP/1.1` | Thiết lập tunnel qua proxy bằng `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | `OPTIONS` tác động tới server nói chung, không phải một path cụ thể |

### 9.1. Absolute-form khi sử dụng forward proxy HTTP

```http
GET http://origin.example.test:8080/items/42?lang=vi HTTP/1.1
Host: origin.example.test:8080

```

Ở đây request line **có scheme và authority** vì client gửi request tới proxy bằng **absolute-form**. Không được áp dụng câu “scheme không bao giờ xuất hiện trong request line” cho mọi request HTTP/1.1.

Proxy cần biết origin nào là đích. `Host` vẫn phản ánh target URI theo quy tắc. Địa chỉ TCP peer mà client kết nối có thể là **proxy**, không phải `origin.example.test`.

### 9.2. CONNECT: đích là authority, không có path/query

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Request target là **authority-form**; client đề nghị proxy thiết lập tunnel tới host/port. Nếu proxy chấp nhận, nó có thể trả response thành công, sau đó các bytes của tunnel có ý nghĩa theo giao thức bên trong. Với HTTPS qua HTTP proxy, client có thể thực hiện TLS qua tunnel rồi gửi các HTTP messages đã mã hóa tới origin.

**Không vẽ CONNECT như GET tới `/api.example.test:443`**. Trong HTTP/2, CONNECT được biểu diễn bằng pseudo-header thích hợp, không phải request line nguyên dạng như HTTP/1.1.

### 9.3. OPTIONS *: yêu cầu tới server nói chung

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

Dấu `*` ở đây là **asterisk-form request target** dành cho `OPTIONS`, khác với wildcard `If-Match: *` hoặc `If-None-Match: *` trong conditional requests.

## 10. HTTP/2 và HTTP/3 truyền URL bằng cách nào?

HTTP/2 và HTTP/3 **giữ ngữ nghĩa HTTP** nhưng không gửi request line `GET /... HTTP/1.1` trên wire như HTTP/1.1. Các thông tin tương ứng được đặt trong **pseudo-header fields**.

Với URL ví dụ:

```text
https://api.example.test:8443/v1/books/42?lang=vi&fields=id%2Ctitle#reviews
```

một mô tả **logic** của request HTTP/2:

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /v1/books/42?lang=vi&fields=id%2Ctitle
accept: application/json
```

Đây là **minh họa dễ đọc**, không phải bytes nguyên dạng trên mạng. HTTP/2 dùng HEADERS và DATA frames cùng cơ chế nén header HPACK; HTTP/3 dùng QPACK và QUIC streams.

| Thành phần | HTTP/1.1 origin-form | HTTP/2 và HTTP/3 bình thường |
| --- | --- | --- |
| Method `GET` | Request line | `:method` |
| Scheme `https` | Không có trong origin-form request target | **`:scheme: https`** |
| Authority/host:port | `Host` request field | **`:authority`** pseudo-header |
| Path và query | Origin-form request target | **`:path`** |
| Fragment `#reviews` | **Không gửi** | **Không có pseudo-header fragment** |
| `Accept` | Regular field | Regular field `accept` |
| Request body nếu có | HTTP/1.1 message content | DATA frames trên stream |

**Điểm dễ nhầm:** “Scheme không nằm trong origin-form request line HTTP/1.1” **không có nghĩa scheme luôn bị loại khỏi mọi biểu diễn của HTTP**. Trên HTTP/2 và HTTP/3, `:scheme` là pseudo-header của request thông thường.

### 10.1. HTTP/3 không dùng TCP

HTTP/1.1 và HTTP/2 thường chạy trên TCP; HTTPS thêm TLS phù hợp. HTTP/3 chạy trên **QUIC** với cơ chế bảo mật TLS tích hợp, không dùng TCP handshake riêng. Dù transport khác nhau, `:path` vẫn chứa path/query của selected target mà **không chứa fragment**.

## 11. Sơ đồ từ URL tới một HTTP request thực tế

Sơ đồ Mermaid sau minh họa **một request HTTPS tới origin khi chưa có kết nối**. Các bước DNS/TCP/TLS có thể được cache hoặc tái sử dụng; không phải mỗi request đều mở kết nối mới.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Trình duyệt/Java client
    participant D as DNS resolver (nếu cần)
    participant O as HTTPS origin
    U->>C: Nhập URL có ?query#fragment
    Note over C: Parse URI, giữ fragment phía client
    opt Cần phân giải host
        C->>D: Hỏi địa chỉ IP của host
        D-->>C: Địa chỉ IP
    end
    opt Chưa có kết nối phù hợp với HTTPS qua TCP
        C->>O: TCP handshake
        C->>O: TLS handshake
    end
    C->>O: GET /v1/books/42?lang=vi&fields=id%2Ctitle
    Note over C,O: Authority qua Host (h1) hoặc :authority (h2)
    O-->>C: 200 + response headers + representation body
    C-->>U: Hiển thị nội dung, có thể dùng #reviews
```

**Không** vẽ mũi tên riêng “gửi `#reviews`” tới server. Nếu ứng dụng JavaScript cần biết fragment, nó có thể đọc trong trình duyệt; việc tự gửi nó sau đó trong query/body là **một hành vi ứng dụng bổ sung**, không phải bước mặc định của HTTP.

## 12. Lab độc lập: máy chủ Java hiển thị path/query server thật sự nhận

Để tự kiểm chứng thay vì suy đoán, tạo file `UrlTraceServer.java` trong **thư mục học tập của bạn**. Đây là code người học có thể sao chép và chạy, không cần Spring hoặc thư viện bên ngoài.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class UrlTraceServer {
    static void handle(HttpExchange exchange) throws IOException {
        // Request URI o server KHONG co fragment.
        System.out.println("method       = " + exchange.getRequestMethod());
        System.out.println("raw path     = " +
                exchange.getRequestURI().getRawPath());
        System.out.println("raw query    = " +
                exchange.getRequestURI().getRawQuery());
        System.out.println("raw fragment = " +
                exchange.getRequestURI().getRawFragment());
        System.out.println("Host         = " +
                exchange.getRequestHeaders().getFirst("Host"));

        byte[] body = "{\"ok\":true}".getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/", UrlTraceServer::handle);
        server.start();
        System.out.println("Listening on http://127.0.0.1:8080");
    }
}
```

**Ý nghĩa của chương trình:** Server ghi **method, raw path, raw query, raw fragment và Host** từ request thực tế. Với URL trình duyệt/Java bình thường, raw fragment ở server là `null`. Response JSON `{"ok":true}` dài đúng **11 byte UTF-8**.

### 12.1. Biên dịch và khởi chạy

```bash
javac --add-modules jdk.httpserver UrlTraceServer.java
java --add-modules jdk.httpserver UrlTraceServer
```

Giữ terminal server đang chạy. Nếu cổng `8080` bị chiếm, đổi cổng trong code và tất cả URL thử nghiệm. Server bind vào `127.0.0.1` để chỉ nhận kết nối local trong lab; **đừng tự mở cổng ra Internet**.

### 12.2. Dùng curl để xem request line gửi đi

```bash
curl --http1.1 -i -v \
  'http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details'
```

Trên Bash, dùng dấu nháy để shell không hiểu dấu `&` là toán tử điều khiển tiến trình. Trên Windows PowerShell, dùng `curl.exe` và quoting phù hợp.

Trong output `-v`, tìm request line tương tự:

```http
GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1
Host: 127.0.0.1:8080

```

Server có thể log:

```text
method       = GET
raw path     = /search
raw query    = q=c%C3%A0%20ph%C3%AA&lang=vi
raw fragment = null
Host         = 127.0.0.1:8080
```

Đó là **kết quả dự kiến với URL mẫu**, không phải dữ liệu đo được trên máy bạn. Trace thực tế có thể có thêm headers, port hoặc thông tin kết nối khác do client/server lựa chọn.

**Thử kiểm chứng fragment:** Chạy lại cùng request chỉ đổi `#details` thành `#summary`. Nếu phần trước `#` giữ nguyên, request target tới origin vẫn tương ứng, và server không có cách mặc định để biết fragment đã đổi.

## 13. Java 11+: parse URI và gửi request không có fragment

Java cung cấp `java.net.URI` để phân tích syntax và `java.net.http.HttpClient` để gửi HTTP request. **URI là dữ liệu cú pháp**, không tự tạo kết nối. Quan trọng: `HttpRequest.Builder.uri(...)` trong Java HttpClient **không nhận URI chứa fragment**; phải dùng URI không có fragment khi xây dựng HTTP request.

Ví dụ đầy đủ `UrlTraceClient.java`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class UrlTraceClient {
    public static void main(String[] args) throws Exception {
        String shownUrl =
                "http://127.0.0.1:8080/search"
                + "?q=c%C3%A0%20ph%C3%AA&lang=vi#details";

        URI shown = URI.create(shownUrl);
        System.out.println("scheme       = " + shown.getScheme());
        System.out.println("authority    = " + shown.getRawAuthority());
        System.out.println("host         = " + shown.getHost());
        System.out.println("port         = " + shown.getPort());
        System.out.println("raw path     = " + shown.getRawPath());
        System.out.println("raw query    = " + shown.getRawQuery());
        System.out.println("raw fragment = " + shown.getRawFragment());

        // Loai fragment tu URL mau TRUOC KHI tao HttpRequest.
        int fragmentMarker = shownUrl.indexOf('#');
        String wireUrl = fragmentMarker < 0
                ? shownUrl
                : shownUrl.substring(0, fragmentMarker);
        URI target = URI.create(wireUrl);

        HttpClient client = HttpClient.newHttpClient(); // Java 11+
        HttpRequest request = HttpRequest.newBuilder(target)
                .header("Accept", "application/json")
                .GET()
                .build();

        System.out.println("method       = " + request.method());
        System.out.println("request URI  = " + request.uri());

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());
        System.out.println("HTTP version = " + response.version());
        System.out.println("status       = " + response.statusCode());
        System.out.println("body bytes   = " + response.body().length);
        System.out.println("body         = " +
                new String(response.body(), StandardCharsets.UTF_8));
    }
}
```

Chạy khi server còn hoạt động:

```bash
javac UrlTraceClient.java
java UrlTraceClient
```

Trong ví dụ:

| Lệnh Java | Kết quả mong đợi |
| --- | --- |
| `shown.getScheme()` | `http` |
| `shown.getRawAuthority()` | `127.0.0.1:8080` |
| `shown.getHost()` | `127.0.0.1` |
| `shown.getPort()` | `8080` |
| `shown.getRawPath()` | `/search` |
| `shown.getRawQuery()` | `q=c%C3%A0%20ph%C3%AA&lang=vi` |
| `shown.getRawFragment()` | `details` |
| `request.uri()` | URL **không có fragment** |
| `request.method()` | `GET` |
| `response.body().length` | **11 byte** với server lab mẫu |

**Lưu ý quan trọng:** `getRawQuery()` giữ percent-encoding; `getQuery()` trả dạng đã giải mã theo URI parser, không đồng nghĩa một framework đã parse tham số query thành map. `getRawFragment()` chỉ cho biết **URI đầu vào phía client**, không phải field được server nhận.

### 13.1. Java URI không phải URL parser cho mọi loại input tùy tiện

`URI.create(...)` có thể ném `IllegalArgumentException` khi chuỗi không hợp lệ. Một số Unicode hostname hoặc percent escapes sai có thể cần xử lý/chuẩn hóa trước; không dùng `String.split("/")` làm URI parser tổng quát. Client thực tế còn có chính sách redirect, proxy, kết nối và kiểm soát bảo mật.

### 13.2. Đừng tạo request bằng URL còn fragment

Đoạn:

```java
URI withFragment = URI.create(
        "http://127.0.0.1:8080/search?q=java#details");

// Khong dung withFragment truc tiep cho HttpRequest.Builder.uri(...).
// Can tao URI khong co fragment theo chinh sach client.
```

giúp nhấn mạnh **parser có thể giữ fragment để ứng dụng sử dụng**, trong khi **HTTP request không gửi fragment**. Ứng dụng có thể chọn xử lý fragment trước khi gửi, không chỉ đơn giản ném cả URL vào một HTTP builder.

## 14. Nhánh trình duyệt: quan sát URL so với Network request

Nếu chọn DevTools, hãy thực hiện:

1. Chạy server local ở phần 12, sau đó mở trình duyệt.
2. Mở **Developer Tools → Network**, bật **Preserve log** nếu muốn xem chuỗi nhiều request.
3. Nhập `http://127.0.0.1:8080/search?q=java%20http&lang=vi#details`.
4. Lọc request đến `/search` và xem **Request URL**, **Request Method**, **Request Headers**, **Status Code**, **Response Headers**.
5. Mở terminal server và so sánh log `raw path`, `raw query`, `raw fragment`.
6. Chỉ đổi `#details` thành `#summary`, quan sát xem có request mạng mới không; trong nhiều trường hợp đổi fragment cùng tài liệu **không cần yêu cầu lại tài nguyên**.

### 14.1. Điều có thể thấy và điều không thể khẳng định

| Nguồn quan sát | Dữ liệu hữu ích | Giới hạn |
| --- | --- | --- |
| Thanh địa chỉ | URL đang hiển thị, gồm fragment | Không phản ánh chính xác bytes HTTP trên wire |
| DevTools Network | Method, URL, status, request/response headers, protocol nếu có | UI có thể hiển thị URL đầy đủ gồm fragment như thông tin ứng dụng; điều đó **không** chứng minh fragment đã được truyền |
| Server log `getRequestURI()` | Target URI và raw path/query server nhận | Không thể hiển thị fragment vốn không được gửi |
| `curl -v` | HTTP/1.1 request line và headers quan sát được | Có thể khác do proxy, HTTP version, header tự động |
| Java `URI` | Scheme, authority, host, port, raw path/query/fragment | Chỉ parse chuỗi, chưa nói request đã được gửi |
| Java `HttpClient` response | HTTP version, status, headers, body | Không mặc nhiên cho toàn bộ bytes wire hoặc DNS/TLS packets |

**Đừng khẳng định** mọi lần thay fragment đều tuyệt đối không có request: script của website có thể chủ động gửi request khi `hashchange` hoặc route thay đổi. Khẳng định chuẩn là **fragment không phải thành phần của HTTP request target tự động được gửi**.

## 15. Redirect và cache có thể thay đổi những request bạn thấy

### 15.1. Redirect tạo một URL mới

Giả sử client gọi:

```http
GET /old?lang=vi HTTP/1.1
Host: docs.example.test

```

Origin trả:

```http
HTTP/1.1 302 Found
Location: /new?lang=vi#intro
Content-Length: 0

```

Khi user agent quyết định follow redirect, nó **resolve `Location` thành một URI mới**, rồi gửi **request mới**. Với GET, request tiếp theo có thể là:

```http
GET /new?lang=vi HTTP/1.1
Host: docs.example.test

```

**`#intro` không xuất hiện trong request target mới**. Redirect có thể tác động tới URL và cách xây request tiếp theo; không được kết luận mọi redirect đều giữ nguyên method nếu bạn chuyển sang các method khác hoặc các mã `301`/`302`/`303`/`307`/`308`.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: GET /old?lang=vi
    O-->>C: 302 + Location /new?lang=vi#intro
    Note over C: Resolve URL mới, fragment ở phía client
    C->>O: GET /new?lang=vi
    O-->>C: 200 + representation
```

### 15.2. Cache không nhất thiết tạo request mạng mới

Hai URL:

```text
https://docs.example.test/manual#intro
https://docs.example.test/manual#examples
```

cùng chia sẻ **target URI trước fragment**. Khi trình duyệt chỉ đổi fragment và nội dung đã ở client, có thể **không gửi một HTTP request mới**. Cache sử dụng **target URI** (cùng method và các quy tắc chọn response như `Vary`) để quyết định dùng lại stored representation.

Query khác nhau, ví dụ `?lang=vi` và `?lang=en`, thường tạo **target URI khác nhau**. Không coi mọi query chỉ là “thông tin trình duyệt” rồi bỏ khỏi cache key.

### 15.3. Content negotiation không thay thế query

`Accept-Language: vi` là **request header field**, không phải tự động sinh từ `?lang=vi`. Một API có thể đọc query và/hoặc negotiation headers, tùy hợp đồng. `Vary: Accept-Language` giúp cache biết header nào tham gia lựa chọn representation; nó không tự viết lại query.

## 16. Thực hành đọc HTTP trace như một cuộc điều tra

Áp dụng mẫu bảng sau cho **ít nhất ba URL**. Điền bằng quan sát thực tế, không chỉ lý thuyết.

| Cột | Nội dung cần điền |
| --- | --- |
| Input URL | Chuỗi URL người dùng/ứng dụng đưa vào |
| Base URI (nếu là relative reference) | URI dùng để resolve |
| Scheme | `http` / `https` |
| Authority, host, port | Tách rõ ba giá trị, ghi port tường minh nếu có |
| Raw path | Chuỗi trước `?` sau authority |
| Raw query | Chuỗi sau `?` trước `#` |
| Fragment | Chuỗi sau `#`, **không gửi** |
| Method | `GET` / `POST` / method thực tế |
| Phiên bản HTTP | HTTP/1.1, h2, h3 hoặc chưa quan sát |
| Target/`:path` | Request target hoặc pseudo-header thực tế |
| Host/`:authority` | Authority được truyền trong request theo version |
| Các fields khác | `Accept`, `Content-Type`, `If-None-Match`... nếu có |
| Request body | Có/không, content type, số byte |
| Response | Status, headers, body hoặc không body |
| Nguồn bằng chứng | DevTools, `curl -v`, Java client, server log |
| Giả định hoặc điểm chưa quan sát | Proxy, cache, DNS, connection reuse... |

### 16.1. Một bảng mẫu đã điền

| Trường | Giá trị với request lab `/search` |
| --- | --- |
| Input URL | `http://127.0.0.1:8080/search?q=c%C3%A0%20ph%C3%AA&lang=vi#details` |
| Scheme | `http` |
| Authority | `127.0.0.1:8080` |
| Host | `127.0.0.1` |
| Port | `8080` |
| Raw path | `/search` |
| Raw query | `q=c%C3%A0%20ph%C3%AA&lang=vi` |
| Fragment | `details`, **không gửi** |
| Method | `GET` |
| Request line HTTP/1.1 | `GET /search?q=c%C3%A0%20ph%C3%AA&lang=vi HTTP/1.1` |
| Host field | `Host: 127.0.0.1:8080` |
| Body request | Không có |
| Response lab | `200 OK`, JSON `{"ok":true}` dài 11 byte |

## 17. Bài tập tự làm theo cấp độ

### Bài 1 — Tách URL cơ bản

**Đề:** Phân tích:

```text
https://catalog.example.test:9443/products/15?currency=VND&view=short#price
```

Điền scheme, host, port, path, query và fragment; viết request `GET` HTTP/1.1 origin-form và `Host`. **Gợi ý:** Fragment không được gửi.

### Bài 2 — URL không có path

**Đề:** Biến đổi URL `https://example.test?mode=fast#start` thành request line HTTP/1.1 và `Host`. Giải thích vì sao request target phải bắt đầu bằng `/`.

### Bài 3 — Percent-encoding

**Đề:** So sánh request target của hai URL:

```text
https://example.test/find?q=one#two
https://example.test/find?q=one%23two
```

Giải thích khác nhau ở dữ liệu server nhận.

### Bài 4 — IPv6

**Đề:** Với `http://[::1]:8080/a/b?x=1#footer`, viết `GET` origin-form và `Host`. Trả lời: hostname có dấu ngoặc vuông để làm gì?

### Bài 5 — Relative URL

**Đề:** Base `https://docs.example.test/a/b/page.html`, relative reference `../images/logo.png?size=small#caption`. Resolve URL tuyệt đối rồi viết HTTP/1.1 request target.

### Bài 6 — HTTP/2 pseudo-headers

**Đề:** Chuyển URL `https://api.example.test:8443/items/9?fields=id%2Cname#info` thành bộ `:method`, `:scheme`, `:authority`, `:path` cho GET HTTP/2.

### Bài 7 — Forward proxy

**Đề:** Một HTTP client gửi request qua forward proxy tới `http://store.example.test:8080/items?limit=2`. Viết request line **absolute-form** và `Host`. Giải thích khác origin-form ở đâu.

### Bài 8 — CONNECT

**Đề:** Client muốn kết nối HTTPS đến `secure.example.test:443` qua HTTP proxy. Viết request line CONNECT HTTP/1.1 và nêu vì sao không dùng `GET /secure.example.test:443`.

### Bài 9 — Kiểm chứng bằng server log

**Đề:** Chạy lab, gọi URL `http://127.0.0.1:8080/demo?k=1#alpha` rồi đổi thành `#beta`. Ghi `raw path`, `raw query` và `raw fragment` từ server; giải thích vì sao fragment không có trong log.

### Bài 10 — Query không phải body

**Đề:** So sánh:

```http
GET /search?q=java HTTP/1.1
Host: example.test

```

và:

```http
POST /search HTTP/1.1
Host: example.test
Content-Type: application/json
Content-Length: 12

{"q":"java"}
```

Chỉ rõ method, query, content type và request body. Không suy rằng server bắt buộc thực hiện hai request giống nhau.

### Bài 11 — Redirect

**Đề:** `GET /old` trả `302 Location: /new?page=2#details`. Client theo redirect bằng GET. Viết request target thứ hai và xác định fragment có xuất hiện ở request thứ hai không.

### Bài 12 — Đọc chênh lệch DevTools và wire format

**Đề:** DevTools hiển thị protocol `h2` với Request URL chứa `#intro`. Bạn có được kết luận server nhận một dòng `GET /path#intro HTTP/1.1` không? Trình bày pseudo-headers tương ứng và cách kiểm chứng.

## 18. Đáp án định hướng cho 12 bài tập

**Bài 1.**

| Trường | Kết quả |
| --- | --- |
| Scheme | `https` |
| Host | `catalog.example.test` |
| Port | `9443` |
| Path | `/products/15` |
| Query | `currency=VND&view=short` |
| Fragment | `price`, không gửi |

```http
GET /products/15?currency=VND&view=short HTTP/1.1
Host: catalog.example.test:9443

```

**Bài 2.** Với origin-form path trống, dùng `/`:

```http
GET /?mode=fast HTTP/1.1
Host: example.test

```

Fragment `start` không gửi; HTTPS ảnh hưởng kết nối bảo mật nhưng không đổi origin-form target thành một URL đầy đủ.

**Bài 3.** URL đầu có raw query `q=one`, fragment `two` nên request target `/find?q=one`. URL sau có raw query `q=one%23two`, không có fragment, nên request target là `/find?q=one%23two`. Hai target **khác nhau**.

**Bài 4.**

```http
GET /a/b?x=1 HTTP/1.1
Host: [::1]:8080

```

Dấu ngoặc vuông phân biệt dấu `:` bên trong địa chỉ IPv6 với dấu phân cách port.

**Bài 5.** URI đã resolve là `https://docs.example.test/a/images/logo.png?size=small#caption`. Request target `/a/images/logo.png?size=small`, còn `Host: docs.example.test`; fragment không gửi.

**Bài 6.**

```text
:method: GET
:scheme: https
:authority: api.example.test:8443
:path: /items/9?fields=id%2Cname
```

Không có pseudo-header cho `#info`. Đây là biểu diễn logic, không phải HTTP/2 wire bytes.

**Bài 7.**

```http
GET http://store.example.test:8080/items?limit=2 HTTP/1.1
Host: store.example.test:8080

```

Đây là absolute-form gửi tới **forward proxy**; request line chứa scheme và authority, khác origin-form chỉ mang path/query.

**Bài 8.**

```http
CONNECT secure.example.test:443 HTTP/1.1
Host: secure.example.test:443

```

CONNECT yêu cầu proxy thiết lập tunnel tới authority, không yêu cầu lấy tài nguyên path `/secure.example.test:443`.

**Bài 9.** Với hai URL chỉ đổi fragment, raw path dự kiến là `/demo`, raw query dự kiến là `k=1` và raw fragment ở server là `null`. Việc đổi fragment **không tự gửi lại dữ liệu mới**; nếu có request mới, xem liệu user agent/script có chủ động tạo ra không.

**Bài 10.** `GET` có query `q=java` trong request target và **không có request body**. `POST` có path `/search`, không có query, request body JSON `{"q":"java"}` dài **12 byte** và `Content-Type: application/json`. Server quyết định cách xử lý theo API contract.

**Bài 11.** Nếu client follow redirect bằng GET, request thứ hai là `GET /new?page=2 HTTP/1.1` với `Host` thích hợp của origin. Fragment `details` không xuất hiện trong request target; client có thể sử dụng nó cục bộ.

**Bài 12.** Không. `h2` dùng pseudo-header `:method: GET`, `:scheme`, `:authority` và `:path`; `:path` **không** chứa fragment. DevTools thường hiển thị URL ở mức người dùng, không phải raw HTTP/1.1 request line. Đối chiếu server log và Network protocol.

## 19. Rubric tự chấm (100 điểm)

| Hạng mục | Điểm tối đa | Cách đạt |
| --- | ---: | --- |
| Tách đúng thành phần URL | 20 | Scheme, authority, host, port, path, query, fragment chính xác |
| Dựng đúng HTTP/1.1 origin-form | 20 | Request target có path/query, `Host` đúng; không gửi fragment |
| Hiểu encoding và relative URL | 15 | Phân biệt `%23`/`#`, raw/decoded, resolve base URI |
| Phân biệt HTTP/1.1, HTTP/2/3 và proxy | 15 | Origin-/absolute-/authority-/asterisk-form, pseudo-header đúng |
| Có bằng chứng thực hành | 15 | Trace từ `curl`/DevTools/Java và server log, không bịa giá trị |
| Bảng phân tích và sơ đồ rõ ràng | 10 | Chỉ rõ client/server, method, request, status; có chú thích |
| Bảo mật và nêu giới hạn | 5 | Không đưa secrets vào URL, đánh dấu chỗ không quan sát được |
| **Tổng** | **100** | Tự đánh giá dựa trên dữ liệu thực tế |

## 20. Những lỗi thường gặp và cách chẩn đoán

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Chép nguyên URL có `#fragment` vào request line | Fragment không gửi trong HTTP request target | Bỏ phần sau `#` khi xây target |
| Nghĩ hostname nằm trong path | Host là authority, không phải path | Đặt host vào `Host` hoặc `:authority` |
| Quên `/` khi URL thiếu path | Origin-form cần path thích hợp | Dùng `GET / HTTP/1.1` hoặc `/?query` |
| Bỏ port `:8443` | Cổng khác mặc định | Giữ port trong authority/`Host` đúng chuẩn |
| Nghĩ query là POST body | Query ở URI, content là phần riêng | Xem request target và content separately |
| Suy method GET từ mọi URL | URL không chứa method | Xem cấu hình `HttpRequest` hoặc DevTools |
| Giải mã `%2F` trước khi định tuyến | Có thể thay nghĩa path segment | Phân biệt raw path với decoded path |
| Coi `+` luôn là dấu cách | Phụ thuộc convention/parser | Nêu rõ form-urlencoded hoặc quy tắc API |
| Gửi URI có fragment thẳng cho Java HttpRequest builder | Java HTTP builder không chấp nhận fragment | Tạo URI không fragment để gửi |
| Coi `getQuery()` là raw query | Đã trải qua xử lý decode | Dùng `getRawQuery()` khi đối chiếu bytes URI |
| Coi DevTools “Request URL” là raw HTTP/1.1 line | UI biểu diễn mức ứng dụng | Xem protocol và server log |
| Nghĩ HTTP/2 không mang scheme | `:scheme` là pseudo-header | Dùng bảng HTTP/2/3 |
| Luôn dùng origin-form ngay cả qua forward proxy | Proxy có thể nhận absolute-form | Xác định đích kết nối và proxy |
| Vẽ CONNECT như `GET` một path | CONNECT dùng authority-form | Vẽ tunnel setup |
| Nghĩ thay `#anchor` luôn gọi server | Fragment có thể chỉ đổi client state | Kiểm tra Network và server log |
| Gộp query `?a=1` và `?a=2` trong cache | Target URI có thể khác | Phân biệt URI và quy tắc cache/Vary |
| Lưu password trong query/fragment/userinfo | Có nguy cơ lộ secrets | Dùng auth đúng cách, không lưu bí mật trong URL |
| Nhìn status `304` rồi cho rằng URL mất query | 304 là conditional response | Đọc request target, validator và stored response |

## 21. Checklist trước khi nộp

- [ ] Đã phân tích ít nhất ba URL, gồm URL có `?query` và `#fragment`.
- [ ] Có bảng phân biệt **scheme/authority/host/port/path/query/fragment**.
- [ ] Đã ghi rõ **method không nằm trong URL**.
- [ ] Có ít nhất một request HTTP/1.1 origin-form và `Host` tương ứng.
- [ ] Không có fragment trong request target hoặc `:path`.
- [ ] Có ví dụ về encoding, đặc biệt `%23` so với `#`.
- [ ] Biết cách xử lý path rỗng và relative reference.
- [ ] Phân biệt origin-form, absolute-form, authority-form, asterisk-form.
- [ ] Có mô tả HTTP/2/3 bằng pseudo-headers, không gọi đó là raw HTTP/1.1 text.
- [ ] Có trace quan sát từ `curl`, DevTools hoặc Java và log server.
- [ ] Có chú thích HTTP/HTTPS, port, DNS/TLS/QUIC khi liên quan.
- [ ] Có giải thích query khác request body và `Accept` khác tham số query.
- [ ] Không đưa secret vào URL, log hay bài nộp.
- [ ] Đã đối chiếu đáp án bài tập và tự chấm theo rubric.

## Ghi nhớ

- **URL là mô tả tài nguyên**; một HTTP request còn có **method, header fields và có thể có content** do client tạo độc lập.
- Với **HTTP/1.1 trực tiếp tới origin**, request target thường là **path + `?query`**, authority được phản ánh trong **`Host`**, còn **fragment không được gửi**.
- Với **HTTP/2/3**, thông tin tương ứng nằm trong **`:scheme`, `:authority`, `:path`, `:method`**; `:path` không chứa fragment.
- Khi đi qua **forward proxy** hoặc dùng **CONNECT**, dạng request target có thể khác origin-form. Luôn xác định ai là peer của client.
- **Percent-encoding** là một phần của raw URI; đừng giải mã hoặc chuẩn hóa tùy tiện khiến path/query thay đổi ý nghĩa.
- **Fragment `#...` thường thuộc phía client**; chỉ khi ứng dụng chủ động tạo request riêng thì thông tin tương ứng mới đến server qua một phương tiện khác.
- **Query không phải body**, **method không phải URL**, và **scheme không phải path**. Đây là ba phân biệt quan trọng khi đọc HTTP traces.
- Dùng **raw URI fields và trace thực tế** để kiểm chứng, không suy từ giao diện thanh địa chỉ hay assumptions về cache/redirect.

### Tài liệu tham khảo

- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): cấu trúc scheme/authority/path/query/fragment, percent-encoding và relative reference.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): URI của HTTP(S), target resource, methods, status codes, fields và representation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target dạng origin-/absolute-/authority-/asterisk-form, `Host` và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `:method`, `:scheme`, `:authority`, `:path` và HEADERS/DATA frames.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC, pseudo-headers và QPACK.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, target URI, cache validation và `Vary`.
- [Java SE 11 — URI API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/net/URI.html): `getRawPath()`, `getRawQuery()`, `getRawFragment()` và resolve URI.
- [Java SE 11 — HttpClient API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): xây request, gửi HTTP và nhận response.
- [Java SE 11 — HttpServer API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): server HTTP local dùng trong bài lab.
