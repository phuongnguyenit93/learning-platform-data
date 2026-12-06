# SNI và phục vụ nhiều tên miền trên cùng địa chỉ trong Nginx

Trong chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**, một bài toán phổ biến là sử dụng **một địa chỉ IP công khai và cổng 443 để phục vụ nhiều website HTTPS**, chẳng hạn `app.example.test`, `api.example.test` và `admin.example.test`. Mỗi website có thể dùng chứng chỉ, cấu hình proxy, backend, logging và chính sách truy cập khác nhau.

Nginx giải quyết bài toán này bằng sự phối hợp giữa **Server Name Indication (SNI)** ở bước bắt tay TLS và **HTTP virtual host** ở bước xử lý request. SNI giúp máy chủ biết tên miền mà client muốn truy cập **trước khi chọn chứng chỉ để gửi**; HTTP `Host` hoặc `:authority` lại tham gia xác định virtual host xử lý request sau khi kết nối bảo mật đã được thiết lập.

Bài học kết nối SNI với những thao tác thực tế của Nginx: `listen 443 ssl`, `server_name`, `default_server`, `ssl_certificate`, `ssl_certificate_key`, `proxy_pass`, `upstream`, HTTPS, kiểm soát truy cập và logging. Nó cũng làm rõ cách SNI liên quan đến cache, WebSocket, gRPC và các backend phía sau reverse proxy.

Sau khi học, bạn có thể:

- Giải thích vì sao một IP có thể phục vụ nhiều tên HTTPS với các certificate khác nhau.
- Phân biệt DNS, TCP destination, TLS SNI, certificate SAN và HTTP `Host`/`:authority`.
- Viết cấu hình Nginx có nhiều `server` dùng chung một địa chỉ/cổng HTTPS.
- Dự đoán hành vi khi client không gửi SNI, gửi SNI lạ hoặc khi tên trong Host khác SNI.
- Cấu hình virtual host mặc định an toàn và hiểu giới hạn của `ssl_reject_handshake`.
- Phân biệt SNI ở **TLS client → Nginx** với SNI ở **TLS Nginx → HTTPS upstream**.
- Tự tạo chứng chỉ thử nghiệm, dùng `curl --resolve` và `openssl s_client` kiểm tra certificate cùng response.
- Chẩn đoán lỗi chứng chỉ, định tuyến nhầm virtual host, hostname không hợp lệ, proxy TLS và cấu hình IPv4/IPv6.

## 1. Bài toán: nhiều website, một IP và cổng 443

Giả sử cả ba tên miền trỏ cùng một địa chỉ IP:

```text
app.example.test    A    203.0.113.10
api.example.test    A    203.0.113.10
admin.example.test  A    203.0.113.10
```

Địa chỉ `203.0.113.10` thuộc dải dùng làm ví dụ trong tài liệu, không phải IP production.

Trong hệ thống này, mọi client đều có thể kết nối tới **`203.0.113.10:443`**. Nhưng khi client muốn `https://app.example.test`, nó cần thấy chứng chỉ hợp lệ cho `app.example.test`; khi muốn `https://api.example.test`, nó cần thấy chứng chỉ hợp lệ cho `api.example.test`.

```mermaid
flowchart LR
    B1["Browser: app.example.test"] --> N["Nginx<br/>203.0.113.10:443"]
    B2["Browser: api.example.test"] --> N
    B3["Browser: admin.example.test"] --> N
    N --> A["app_backend"]
    N --> P["api_backend"]
    N --> D["admin_backend"]
```

Nếu Nginx chỉ dựa trên **IP đích**, ba yêu cầu trông giống nhau ở tầng TCP. HTTP có header `Host` để phân biệt website, nhưng chứng chỉ TLS phải được gửi **trước khi Nginx đọc HTTP request đã mã hóa**.

SNI chính là cơ chế để phân biệt tên miền mong muốn ngay trong quá trình bắt tay TLS.

### 1.1. Vì sao HTTP Host chưa đủ?

Một trình tự HTTPS giản lược:

```text
1. DNS: client tra tên app.example.test → 203.0.113.10
2. TCP: kết nối tới 203.0.113.10:443
3. TLS: client gửi ClientHello (thường có SNI=app.example.test)
4. TLS: Nginx chọn và gửi certificate cho tên tương ứng
5. TLS: client xác minh certificate và hoàn tất kết nối bảo mật
6. HTTP: client gửi GET / cùng Host: app.example.test (hoặc :authority)
7. HTTP: Nginx chọn route/location và phục vụ hoặc proxy backend
```

Nếu server chờ đến bước 6 mới tìm tên miền, nó đã quá muộn để chọn chứng chỉ ở bước 4. SNI cung cấp hostname **đủ sớm**.

### 1.2. SNI không tạo IP hoặc DNS record

SNI không tự sửa DNS. Để client truy cập một website, tên miền vẫn phải phân giải đến địa chỉ mà client có thể kết nối.

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| DNS A/AAAA | `app.example.test → 203.0.113.10` | Chọn địa chỉ mạng |
| Địa chỉ đích TCP | `203.0.113.10:443` | Xác định listener Nginx |
| TLS SNI | `app.example.test` | Gợi ý tên TLS server cho việc chọn chứng chỉ/cấu hình |
| X.509 certificate SAN | `DNS:app.example.test` | Chứng minh danh tính hostname theo kiểm tra của client |
| HTTP Host / :authority | `app.example.test` | Chọn HTTP virtual host và route |
| HTTP URI | `/api/items` | Chọn location/path xử lý request |

Không thành phần nào có thể thay thế mọi thành phần còn lại.

## 2. SNI thực chất là gì?

**Server Name Indication (SNI)** là một phần mở rộng của TLS trong `ClientHello`. Client có thể gửi tên DNS mà nó muốn kết nối đến, ví dụ:

```text
ClientHello
  server_name extension:
    host_name: api.example.test
```

Nginx đọc tên này trong lúc thực hiện TLS handshake và chọn cấu hình chứng chỉ của virtual server tương ứng với tên đã khai báo.

SNI giải quyết một vấn đề lịch sử: trước khi client phổ biến hỗ trợ SNI, các website HTTPS muốn dùng certificate khác nhau thường phải có IP riêng, hoặc phải sử dụng một chứng chỉ bao phủ nhiều tên miền.

### 2.1. SNI có được mã hóa không?

Trong TLS truyền thống, SNI của `ClientHello` thường có thể quan sát trên đường truyền, dù HTTP request được mã hóa sau khi handshake hoàn tất. Vì vậy, **SNI không phải một cơ chế giữ bí mật tên website**.

Có những cơ chế TLS hiện đại như **Encrypted ClientHello (ECH)** nhằm che các thành phần ClientHello nhất định khi cả client và hạ tầng hỗ trợ. Không tự suy rằng mọi Nginx, thư viện TLS, CDN hoặc browser đều sử dụng ECH; phạm vi hỗ trợ và kiến trúc kết thúc TLS phải được xác minh riêng.

### 2.2. SNI không phải xác thực người dùng

Client có thể chọn giá trị SNI mà nó gửi. Tên `admin.example.test` trong ClientHello **không chứng minh** request đến từ quản trị viên, cũng không chứng minh người dùng có quyền vào hệ thống admin.

SNI được dùng để chọn danh tính TLS phía server. Chính sách người dùng phải dựa trên xác thực, phân quyền, mTLS khi phù hợp, kiểm soát mạng và backend — không dựa duy nhất vào một chuỗi SNI.

### 2.3. SNI thường mang tên DNS, không phải địa chỉ IP literal

Khi client truy cập `https://203.0.113.10/`, nhiều client không gửi SNI dạng địa chỉ IP. Ngay cả khi Nginx chọn một certificate mặc định, trình duyệt vẫn cần xác minh certificate hợp lệ **cho địa chỉ IP** nếu URL sử dụng IP.

Một certificate chỉ có `DNS:app.example.test` không tự hợp lệ cho `https://203.0.113.10`. Muốn xác thực một IP literal bằng certificate, nó cần SAN loại **IP Address** phù hợp và chuỗi tin cậy hợp lệ.

Vì thế, không dùng việc truy cập trực tiếp bằng IP làm phép thử duy nhất để đánh giá SNI của website theo hostname.

## 3. Nginx chọn virtual server theo những giai đoạn nào?

Một request HTTPS đi qua nhiều giai đoạn, và việc lựa chọn virtual server có thể chịu ảnh hưởng của nhiều thông tin:

1. **Listener theo IP và port:** kết nối đến `203.0.113.10:443` sẽ nằm trong nhóm các `server` tương ứng với địa chỉ/cổng.
2. **Default server:** trước khi biết tên miền hoặc khi không khớp tên nào, Nginx có một server mặc định cho nhóm listen đó.
3. **SNI trong TLS handshake:** nếu client gửi tên khớp `server_name`, Nginx có thể chọn certificate/TLS context của server đó.
4. **HTTP request line / Host / :authority:** sau handshake, request HTTP có thể cung cấp tên host dùng để chọn HTTP virtual server.
5. **URI và `location`:** Nginx chọn location trong HTTP server cuối cùng và thực hiện `return`, static file, `proxy_pass`, `grpc_pass` hoặc handler tương ứng.

```mermaid
flowchart TD
    TCP["TCP vào IP:443"] --> LISTEN["Nhóm server theo listen address:port"]
    LISTEN --> DEF["Default server của listener"]
    DEF --> SNI{"ClientHello có SNI khớp?"}
    SNI -->|Có| CERT["Chọn TLS server / certificate khớp"]
    SNI -->|Không| DEFCERT["Sử dụng TLS default hoặc reject handshake"]
    CERT --> HS["TLS handshake"]
    DEFCERT --> HS
    HS --> HOST["Đọc HTTP Host hoặc :authority"]
    HOST --> HTTP["Chọn HTTP virtual server phù hợp"]
    HTTP --> LOC["Chọn location"]
    LOC --> PROXY["Trả nội dung / reverse proxy"]
```

Sơ đồ mô tả các quyết định chính, không có nghĩa Nginx luôn hoàn tất một bước rồi không bao giờ xét tên server nữa. Một số directive được xử lý rất sớm, khi chỉ biết default server; một số được áp dụng sau SNI; những directive khác có thể chịu ảnh hưởng của tên trong HTTP request.

**Hệ quả quan trọng:** certificate đã gửi trong handshake **không thể được thay lại bằng cách đọc Host header sau đó**.

### 3.1. `listen` nhóm các server theo địa chỉ/cổng

Ví dụ:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
    # certificate mặc định ...
}

server {
    listen 443 ssl;
    server_name app.example.test;
    # certificate app ...
}

server {
    listen 443 ssl;
    server_name api.example.test;
    # certificate api ...
}
```

Ba server dùng chung cổng 443 nhưng mỗi server có thể cấu hình certificate và route riêng.

Nếu hệ thống còn dùng IPv6, cần kiểm tra cả listener `[::]:443`, binding và default server tương ứng. Không mặc nhiên suy rằng cấu hình IPv4 đã có nghĩa listener IPv6 cũng có cùng tập virtual host.

### 3.2. `server_name` dùng để match tên

Ví dụ:

```nginx
server_name app.example.test www.app.example.test;
```

Một block server có thể phục vụ nhiều tên. Nginx không yêu cầu mỗi tên miền phải dùng một server block, cũng không bắt buộc mỗi server block phải có IP riêng.

Nhưng **certificate được dùng vẫn phải bao phủ tất cả hostname hợp lệ mà client truy cập**. Thêm `www.app.example.test` vào `server_name` không tự thêm tên đó vào certificate.

### 3.3. `default_server` thuộc listener, không thuộc một tên đặc biệt

Trong cấu hình:

```nginx
listen 443 ssl default_server;
server_name _;
```

`default_server` đánh dấu server mặc định cho tổ hợp địa chỉ/cổng listen tương ứng. Chuỗi `_` chỉ là một giá trị `server_name` không có ý nghĩa wildcard mặc định. **Nó không phải ký hiệu bắt mọi tên miền**.

Nếu không khai báo `default_server`, server đầu tiên trong nhóm listen có thể được xem là mặc định. Để tránh phụ thuộc thứ tự file include và thứ tự block, nên khai báo mặc định một cách có chủ ý.

## 4. Hai HTTPS virtual host cùng một IP

Giả sử có hai tên công khai:

- `app.example.test` → reverse proxy tới web app ở `127.0.0.1:9001`.
- `api.example.test` → reverse proxy tới API ở `127.0.0.1:9002`.

Một cấu hình mẫu, giả định certificate và private key đã tồn tại:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9001;
    }

    upstream api_backend {
        server 127.0.0.1:9002;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }
    }
}
```

Điểm chính:

- Cả hai block có `listen 443 ssl;` nên có thể chia sẻ cùng IP/cổng.
- SNI `app.example.test` giúp chọn certificate app.
- SNI `api.example.test` giúp chọn certificate API.
- HTTP Host và route giúp request được phục vụ bởi virtual server phù hợp.
- `proxy_pass` đến hai upstream khác nhau **không phải** cơ chế chọn certificate cho client; nó diễn ra sau TLS handshake.

**Đây là fragment ở cấp `http`, không phải file Nginx độc lập:** cần có cấu trúc `main`/`events` phù hợp và các tài nguyên certificate/backend hợp lệ. Nếu dùng file `conf.d/*.conf` được include bên trong `http`, phải đặt nội dung phù hợp với context đó, tránh lồng thêm một block `http`.

### 4.1. Một certificate có thể dùng cho nhiều tên không?

Có. Nếu một certificate có danh sách SAN chứa cả `app.example.test` và `api.example.test`, cả hai virtual server có thể tham chiếu cùng certificate nếu chính sách quản lý cho phép.

Nhưng tách certificate có lợi khi:

- Hai đội sở hữu/chu kỳ gia hạn khác nhau.
- Muốn giảm phạm vi chia sẻ private key.
- Một domain cần chính sách xác minh/danh tính riêng.
- Cần chuyển domain tới hạ tầng khác về sau.

Ngược lại, một chứng chỉ SAN đa tên có thể thuận tiện khi các domain cùng vòng đời và phạm vi tin cậy.

## 5. Certificate SAN, Common Name và wildcard

Client HTTPS xác minh hostname dựa trên danh tính trong certificate, đặc biệt danh sách **Subject Alternative Name (SAN)**. Một certificate được ký bởi CA đáng tin nhưng không bao phủ hostname vẫn có thể bị trình duyệt từ chối.

### 5.1. SAN của hai website

Ví dụ một certificate có:

```text
Subject Alternative Name:
    DNS:app.example.test
    DNS:api.example.test
```

Nó có thể được dùng cho cả hai hostname, nếu các điều kiện khác như chuỗi CA, thời hạn và thuật toán ký được client chấp nhận.

### 5.2. Wildcard certificate

Một certificate có:

```text
DNS:*.example.test
```

thông thường bao phủ **một nhãn con** như:

- `app.example.test`
- `api.example.test`
- `admin.example.test`

Nhưng không tự bao phủ:

- `example.test` (apex).
- `v1.api.example.test` (hai nhãn bên dưới).
- `other.example.org` (domain khác).

Nếu cần cả apex và wildcard, certificate thường phải chứa **hai SAN phù hợp**, chẳng hạn `DNS:example.test` và `DNS:*.example.test`.

### 5.3. Wildcard của Nginx `server_name` không đồng nhất wildcard certificate

Nginx cho phép những dạng server name khác nhau, bao gồm:

```nginx
server_name app.example.test;
server_name *.example.test;
server_name mail.*;
server_name ~^user[0-9]+\.example\.test$;
```

Đây là **quy tắc chọn virtual host**, còn certificate wildcard và SAN có quy tắc xác minh riêng do TLS client thực hiện.

Ví dụ, một cấu hình Nginx có thể match nhiều tên qua regex, nhưng nếu certificate chỉ hợp lệ cho `app.example.test` thì browser truy cập `user42.example.test` vẫn có thể từ chối TLS.

### 5.4. Thứ tự ưu tiên `server_name`

Khi một hostname khớp nhiều quy tắc server name trên cùng nhóm listen, Nginx có thứ tự ưu tiên điển hình:

1. Tên chính xác.
2. Wildcard bắt đầu bằng `*` có phần tên phù hợp dài nhất, ví dụ `*.example.test`.
3. Wildcard kết thúc bằng `*` có phần phù hợp dài nhất, ví dụ `mail.*`.
4. Regex đầu tiên khớp theo thứ tự xuất hiện trong cấu hình.

Ví dụ:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;
    # certificate phù hợp api.example.test
}

server {
    listen 443 ssl;
    server_name *.example.test;
    # certificate wildcard phù hợp
}
```

Tên `api.example.test` khớp exact, nên cấu hình exact được ưu tiên. Tên `blog.example.test` có thể rơi vào wildcard nếu certificate thực sự bao phủ tên đó.

**Không dùng regex `server_name` như cách chữa lỗi certificate:** regex giúp chọn block, không mở rộng SAN của certificate.

## 6. Khách không gửi SNI và default certificate

Không phải mọi kết nối TLS đều mang SNI. Một số client cũ, công cụ thô hoặc kết nối trực tiếp bằng IP có thể không gửi hostname.

Khi Nginx chưa biết tên trong ClientHello, nó bắt đầu với **default TLS server** cho địa chỉ/cổng và có thể gửi certificate của default server.

Giả sử:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;

    location / {
        return 421;
    }
}
```

Nếu client truy cập `https://unknown.example.test` mà không có cấu hình tên tương ứng:

1. SNI có thể không khớp server nào.
2. Nginx dùng TLS server mặc định và certificate mặc định.
3. Client có thể từ chối certificate vì SAN không bao phủ hostname.
4. Chỉ khi client hoàn tất TLS và gửi HTTP request, Nginx mới có cơ hội trả HTTP 421.

**Điểm quan trọng:** `return 421;` không thay thế certificate hợp lệ. Nếu TLS validation thất bại, client có thể dừng trước khi nhận bất kỳ HTTP response nào.

### 6.1. Certificate mặc định nên chọn thế nào?

Có một số cách:

- Dùng certificate hợp lệ cho một hostname phục vụ mục đích fallback nếu đó là chủ đích.
- Dùng certificate riêng cho default server và không phục vụ nội dung nhạy cảm.
- Dùng cơ chế **từ chối TLS handshake** cho tên không được nhận diện, nếu phiên bản Nginx hỗ trợ.

Không nên để default virtual host vô tình proxy vào dashboard, API nội bộ hoặc service có quyền truy cập rộng chỉ vì tên miền không khớp.

### 6.2. `ssl_reject_handshake`

Các bản Nginx hỗ trợ directive `ssl_reject_handshake` có thể từ chối TLS handshake tại default server:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
```

Cấu hình này minh họa chủ đích: tên hợp lệ được xử lý ở virtual host riêng; các kết nối mặc định không được chấp nhận TLS theo cách thông thường.

`ssl_reject_handshake` có từ Nginx **1.19.4**. Hãy xác minh binary và phiên bản, cùng những listener hiện có, trước khi dùng trong production. Không sao chép đoạn mặc định nếu nó làm ngắt client hợp lệ chưa hỗ trợ SNI mà hệ thống còn cần phục vụ.

Một default server từ chối handshake có thể khiến các công cụ health check chỉ kết nối IP mà không gửi SNI báo lỗi. Bộ kiểm tra TLS phải được cấu hình gửi đúng server name.

### 6.3. Không SNI không có nghĩa Nginx chắc chắn trả response của default HTTP server

Ngay cả khi handshake ban đầu dùng default certificate, request HTTP sau đó vẫn có thể chứa Host khớp một virtual server khác. Tùy cấu hình và giai đoạn xử lý, HTTP request có thể được chọn vào virtual server theo Host.

Điều không thể thay đổi sau handshake là **certificate đã gửi**. Vì vậy, một client không SNI có thể nhận certificate mặc định nhưng HTTP content của một host cụ thể nếu nó bỏ qua bước xác minh TLS.

Khi debug, phải quan sát riêng **certificate TLS** và **HTTP response**; không suy kết quả của cái này hoàn toàn từ cái kia.

## 7. SNI khác HTTP Host và `:authority`

SNI và HTTP Host thường có cùng hostname trong một request browser thông thường, nhưng chúng **không phải cùng trường dữ liệu**:

| Thuộc tính | SNI | Host / :authority |
|---|---|---|
| Nằm ở đâu? | TLS ClientHello | HTTP request đã được bảo vệ bởi TLS |
| Khi nào xuất hiện? | Trước khi gửi certificate | Sau khi TLS handshake |
| Vai trò chủ yếu | Chọn TLS identity/certificate | Chọn HTTP virtual host/route |
| Giá trị có thể do client đặt? | Có | Có |
| Có bao gồm port không? | SNI DNS host name không dùng port | HTTP authority có thể gồm port |
| Có thể khác nhau không? | Có | Có |
| Có thể dùng làm auth user không? | Không | Không |

Ví dụ một request có thể có:

```text
TLS SNI: app.example.test
HTTP Host: api.example.test
GET /v1/items HTTP/1.1
```

Điều này có thể xuất hiện trong kiểm thử cố ý, cấu hình proxy bất thường, hoặc những trường hợp kết nối HTTP/2 được tái sử dụng giữa các origin khi các điều kiện giao thức/certificate cho phép.

### 7.1. Nginx có thể chọn certificate của SNI và HTTP virtual host của Host

Giả sử client kết nối với SNI `app.example.test` nhưng sau TLS handshake gửi Host `api.example.test`. Nginx có thể sử dụng TLS certificate của app, rồi chọn HTTP virtual host API cho request theo Host.

Sự khác biệt đó không phải một phép xác thực danh tính. Nếu hệ thống chỉ kiểm tra SNI mà không xét Host, route và quyền truy cập cuối, có thể phát sinh sai sót, nhất là trong môi trường đa tenant.

### 7.2. Những biến hỗ trợ chẩn đoán

Nginx có các biến hữu ích:

| Biến | Vai trò |
|---|---|
| `$ssl_server_name` | Giá trị server name từ SNI client gửi, khi có |
| `$host` | Hostname HTTP do Nginx xác định từ request/header hoặc fallback theo quy tắc |
| `$http_host` | Nội dung header Host HTTP thô, có thể gồm port |
| `$server_name` | Tên server chính của HTTP virtual server đang xử lý |
| `$ssl_protocol` | TLS protocol được thương lượng |
| `$ssl_cipher` | Cipher được thương lượng |
| `$scheme` | Scheme Nginx thấy ở kết nối/request hiện tại |

Một định dạng log thử nghiệm:

```nginx
log_format tls_vhost
    'client=$remote_addr '
    'sni="$ssl_server_name" '
    'http_host="$http_host" host="$host" '
    'server="$server_name" '
    'tls="$ssl_protocol" cipher="$ssl_cipher" '
    '"$request" status=$status';
```

`log_format` được khai báo trong `http`; ví dụ này không phải file độc lập.

### 7.3. Có nên luôn yêu cầu SNI bằng HTTP Host?

Trong một số hệ thống, người vận hành muốn nhận diện request có SNI/Host bất thường. Tuy nhiên, **một phép so sánh chuỗi đơn giản chưa đủ cho mọi trường hợp**:

- Host có thể có port hoặc cách viết chữ hoa/chữ thường khác.
- `$host` có fallback khi request thiếu Host.
- Một certificate SAN bao phủ nhiều origin; HTTP/2 có khả năng tái sử dụng kết nối theo điều kiện giao thức, và request `:authority` có thể không trùng SNI của kết nối ban đầu.
- Nginx có thể đứng sau một proxy TLS-terminating khác; SNI ở kết nối hiện tại không còn là SNI của client gốc.
- Các route đặc biệt như health check hoặc internal proxy có thể có hợp đồng khác browser thông thường.

Không nên vô điều kiện thêm `if ($ssl_server_name != $host) { return 403; }` vào mọi server rồi coi đó là bảo vệ hoàn chỉnh. Cần thiết kế **chính sách host/origin được phép** và xác minh trên HTTP/1.1, HTTP/2, các clients thực tế. Khi request được gửi đến authority mà kết nối không thể phục vụ đúng, **HTTP 421 Misdirected Request** là một status phù hợp trong các tình huống tương ứng.

**Với dữ liệu đa tenant, backend vẫn phải xác minh tenant và quyền trên request thật.** Routing theo SNI hoặc Host không tự thay thế authorization.

## 8. Chọn certificate trong TLS handshake

Một certificate TLS được gửi trong giai đoạn handshake, vì vậy việc chọn certificate xảy ra **trước khi Nginx biết nội dung HTTP**.

### 8.1. Dùng certificate khác nhau cho mỗi server block

```nginx
server {
    listen 443 ssl;
    server_name alpha.example.test;

    ssl_certificate /etc/nginx/tls/alpha/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/alpha/privkey.pem;
}

server {
    listen 443 ssl;
    server_name beta.example.test;

    ssl_certificate /etc/nginx/tls/beta/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/beta/privkey.pem;
}
```

Nginx sử dụng SNI để tìm server phù hợp theo listener và chọn certificate đã cấu hình cho server đó.

**Không cần** thêm `if` bên trong location để chọn certificate. Khi location được xử lý thì TLS handshake đã xảy ra.

### 8.2. Certificate chain và private key

Hai directive có chức năng khác:

- `ssl_certificate`: chỉ đến certificate (thường là fullchain phù hợp) mà Nginx gửi cho client.
- `ssl_certificate_key`: chỉ đến private key tương ứng, phải được bảo vệ nghiêm ngặt.

Một certificate hợp lệ nhưng private key không khớp có thể làm Nginx không nạp được cấu hình. Một certificate thiếu intermediate chain có thể khiến một số client không xác minh được dù tên miền đúng.

Khi sửa nhiều virtual hosts, xác nhận **mỗi cặp certificate/key** đã tồn tại, có quyền đọc phù hợp và đúng tên SAN.

### 8.3. Giới hạn lựa chọn cấu hình TLS theo từng server

Một số tùy chọn TLS được xử lý rất sớm trong handshake, trước khi Nginx có đủ thông tin để chọn server theo SNI. Theo tài liệu Nginx, `ssl_protocols` nên được cấu hình ở **default server** cho listener vì danh sách protocol có thể được OpenSSL xét trước khi cấu hình theo SNI được áp dụng.

Ví dụ định hướng:

```nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_certificate /etc/nginx/tls/default/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/default/privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;
}
```

Khả năng dùng TLSv1.3 phụ thuộc bản Nginx và TLS library. Không suy rằng có thể đặt các chính sách protocol hoàn toàn khác nhau cho mỗi hostname dùng chung listen rồi tất cả đều được áp dụng đúng trong mọi TLS client.

### 8.4. Certificate không phải route backend

Một máy chủ có thể dùng certificate SAN bao phủ `app.example.test` và `api.example.test` nhưng vẫn proxy mỗi tên sang backend khác. Ngược lại, nhiều certificate khác nhau có thể cùng proxy tới một upstream.

Cần thiết kế hai tầng tách biệt:

1. **TLS identity:** client nhận chứng chỉ phù hợp URL hostname.
2. **HTTP routing:** request được chuyển đúng app/backend và áp dụng security policy tương ứng.

## 9. Lab tự chứa: hai tên HTTPS trên một cổng

Lab này minh họa lựa chọn certificate **và** virtual host khi hai tên trỏ tới **cùng loopback IP**:

- `alpha.test` → `127.0.0.1:18443`, certificate alpha.
- `beta.test` → `127.0.0.1:18443`, certificate beta.
- Cùng một Nginx instance có ba server block: default, alpha và beta.
- Response từ mỗi block có marker riêng để phân biệt HTTP routing.

Tên miền `.test` dành cho thử nghiệm. Hai certificate tự ký chỉ dùng trong lab, **không** dùng cho website production.

### 9.1. Chuẩn bị thư mục riêng

Trên Linux với Nginx và OpenSSL đã cài:

```bash
mkdir -p /tmp/nginx-sni-lab/certs
mkdir -p /tmp/nginx-sni-lab/logs
```

Bảo đảm đường dẫn này không trùng với cấu hình/certificate của production. Quyền đọc private key cần đủ cho tiến trình Nginx tương ứng và không mở rộng cho người dùng khác.

### 9.2. Tạo certificate tự ký có SAN

Certificate cho alpha:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-sni-lab/certs/alpha.key \
  -out /tmp/nginx-sni-lab/certs/alpha.crt \
  -days 2 \
  -subj "/CN=alpha.test" \
  -addext "subjectAltName=DNS:alpha.test"
```

Certificate cho beta:

```bash
openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout /tmp/nginx-sni-lab/certs/beta.key \
  -out /tmp/nginx-sni-lab/certs/beta.crt \
  -days 2 \
  -subj "/CN=beta.test" \
  -addext "subjectAltName=DNS:beta.test"
```

`-addext` được hỗ trợ trong các phiên bản OpenSSL hiện đại; nếu phiên bản cũ không hỗ trợ, cần tạo certificate bằng file cấu hình extension tương đương. Không bỏ SAN rồi kỳ vọng browser hiện đại chấp nhận certificate chỉ có Common Name.

Hai lệnh tạo private key chưa mã hóa bằng passphrase để thuận tiện cho **lab cô lập**. Trong production, cần cơ chế lưu trữ/kiểm soát secret phù hợp, certificate do CA tin cậy cấp và quy trình gia hạn.

Xem SAN:

```bash
openssl x509 -in /tmp/nginx-sni-lab/certs/alpha.crt -noout -text
openssl x509 -in /tmp/nginx-sni-lab/certs/beta.crt -noout -text
```

Tìm phần `X509v3 Subject Alternative Name` và xác nhận từng certificate có tên đúng.

### 9.3. Cấu hình Nginx lab hoàn chỉnh

Lưu file `/tmp/nginx-sni-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-sni-lab/nginx.pid;
error_log /tmp/nginx-sni-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format tls_lab
        'sni="$ssl_server_name" '
        'host="$host" http_host="$http_host" '
        'selected="$server_name" '
        'tls="$ssl_protocol" '
        '"$request" status=$status';

    access_log /tmp/nginx-sni-lab/logs/access.log tls_lab;

    # Server mặc định của loopback:18443.
    # Dùng certificate alpha làm fallback chỉ cho lab.
    server {
        listen 127.0.0.1:18443 ssl default_server;
        server_name _;

        ssl_certificate /tmp/nginx-sni-lab/certs/alpha.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/alpha.key;

        default_type text/plain;

        location / {
            return 421 "default virtual host\n";
        }
    }

    # Tên HTTPS thứ nhất.
    server {
        listen 127.0.0.1:18443 ssl;
        server_name alpha.test;

        ssl_certificate /tmp/nginx-sni-lab/certs/alpha.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/alpha.key;

        default_type text/plain;

        location / {
            return 200
                "virtual_host=alpha\n"
                "sni=$ssl_server_name\n"
                "host=$host\n"
                "selected=$server_name\n";
        }
    }

    # Tên HTTPS thứ hai, cùng IP/cổng.
    server {
        listen 127.0.0.1:18443 ssl;
        server_name beta.test;

        ssl_certificate /tmp/nginx-sni-lab/certs/beta.crt;
        ssl_certificate_key /tmp/nginx-sni-lab/certs/beta.key;

        default_type text/plain;

        location / {
            return 200
                "virtual_host=beta\n"
                "sni=$ssl_server_name\n"
                "host=$host\n"
                "selected=$server_name\n";
        }
    }
}
```

**Các điểm cần xác minh:**

- Có ba server block cùng `listen 127.0.0.1:18443 ssl`.
- Chỉ một block đánh dấu `default_server` cho listener đó.
- Alpha và beta mỗi tên có cặp certificate/key riêng.
- Response in `$ssl_server_name` (TLS) và `$host` (HTTP).
- Không dùng backend ngoài: mục tiêu lab là SNI/virtual host, nên mọi response trả trực tiếp.

Đây là cấu hình đầy đủ cho instance lab riêng, không phải đoạn paste vào file `conf.d` đã nằm trong `http`.

### 9.4. Kiểm tra và khởi động đúng instance

Kiểm tra cú pháp/certificate path:

```bash
nginx -t \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

`nginx -t` chỉ kiểm tra cấu hình và một số tài nguyên, **không khởi động instance**. Sau khi bảo đảm cổng còn trống, tiến trình có quyền đọc private key và đang ở môi trường lab:

```bash
nginx \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Không khởi động lại thêm một process nếu instance lab đã chạy. Khi sửa cấu hình, hãy dùng kiểm tra/reload với đúng `-c`/`-p` và PID riêng thay vì tác động vào Nginx production.

### 9.5. Dùng `curl --resolve` thay vì sửa DNS

`curl --resolve` ép client dùng IP được chỉ định cho hostname trong URL, đồng thời vẫn giữ hostname URL cho SNI và việc xác minh certificate.

Kiểm tra alpha với certificate tự ký được tin có chủ đích:

```bash
curl --noproxy '*' -i \
  --resolve alpha.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/alpha.crt \
  https://alpha.test:18443/
```

Kiểm tra beta:

```bash
curl --noproxy '*' -i \
  --resolve beta.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/beta.crt \
  https://beta.test:18443/
```

`--cacert` ở đây dùng certificate tự ký làm trust anchor cho lab; cách chấp nhận self-signed leaf có thể khác theo TLS backend/phiên bản curl. Nếu công cụ không chấp nhận certificate như CA, dùng trust store/certificate lab phù hợp hoặc chỉ quan sát với `-k` trong môi trường cô lập.

**Dự kiến:**

| URL trong curl | IP kết nối | SNI thông thường | Certificate phù hợp | HTTP marker |
|---|---|---|---|---|
| `https://alpha.test:18443/` | `127.0.0.1` | `alpha.test` | Alpha | `virtual_host=alpha` |
| `https://beta.test:18443/` | `127.0.0.1` | `beta.test` | Beta | `virtual_host=beta` |

Đây là minh họa cơ chế SNI; hai URL dùng **cùng một listener** nhưng gửi hai certificate khác nhau.

### 9.6. Dùng `openssl s_client` kiểm tra SNI và certificate

Chỉ xem handshake của alpha:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername alpha.test \
  -showcerts < /dev/null
```

Thử beta:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername beta.test \
  -showcerts < /dev/null
```

`-servername` đặt SNI trong ClientHello. `-showcerts` giúp hiển thị certificate chain mà server gửi. Lệnh này chưa tự gửi HTTP GET; nó chủ yếu phục vụ kiểm tra TLS.

Để kiểm chứng hostname và tin cậy cho certificate thử nghiệm, có thể sử dụng các tùy chọn phù hợp như `-verify_hostname` và `-CAfile`:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername beta.test \
  -verify_hostname beta.test \
  -CAfile /tmp/nginx-sni-lab/certs/beta.crt \
  < /dev/null
```

Nếu dùng tùy chọn xác minh, cần đọc cả **verification result**, không chỉ thấy kết nối TCP/TLS được mở. Lệnh bắt tay thành công về mặt mạng chưa chứng minh client chấp nhận hostname hoặc chain.

### 9.7. Thử không gửi SNI

Trên OpenSSL có hỗ trợ `-noservername`:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  -showcerts < /dev/null
```

Trong lab, certificate mặc định được cấu hình là **alpha**, nên kết nối không SNI thường nhận certificate alpha. Nếu bản OpenSSL không hỗ trợ `-noservername`, có thể thử không truyền `-servername` khi `-connect` là địa chỉ IP literal; kiểm tra đầu ra để xác nhận client thật sự không gửi SNI.

Vì không có HTTP request ở lệnh trên, chưa thể kết luận client sẽ nhận body `default virtual host`. Nếu muốn kiểm tra HTTP fallback, sử dụng một request có Host không khớp sau khi TLS hoàn tất.

### 9.8. Thử tên lạ

```bash
curl --noproxy '*' -k -i \
  --resolve gamma.test:18443:127.0.0.1 \
  https://gamma.test:18443/
```

`gamma.test` không được khai báo trong lab. SNI không khớp alpha/beta nên default TLS server thường gửi certificate alpha; nếu bỏ kiểm tra certificate bằng `-k` và gửi Host gamma, HTTP request thường đi vào default server và nhận 421.

**Không dùng `-k` trong production.** Nó bỏ bước xác minh certificate, chỉ phù hợp cho thao tác chẩn đoán có chủ đích trong môi trường kiểm soát.

### 9.9. Thử SNI khác HTTP Host

```bash
curl --noproxy '*' --http1.1 -k -i \
  --resolve alpha.test:18443:127.0.0.1 \
  -H 'Host: beta.test' \
  https://alpha.test:18443/
```

Ở đây:

- URL hostname và SNI thường là `alpha.test`.
- HTTP Host được cố ý đặt thành `beta.test`.
- Certificate trong handshake được chọn theo alpha.
- HTTP virtual host xử lý request có thể được chọn theo beta.

Hãy kiểm tra output và log `sni="alpha.test"`, `host="beta.test"`, `selected="beta.test"` trong điều kiện cấu hình lab, thay vì giả định SNI và Host luôn trùng nhau.

Đây là **phép thử chẩn đoán**, không phải mẫu request mà ứng dụng nên yêu cầu người dùng thực hiện.

### 9.10. Đọc log

```bash
tail -n 30 /tmp/nginx-sni-lab/logs/access.log
tail -n 30 /tmp/nginx-sni-lab/logs/error.log
```

Tìm các trường:

- `sni`: tên được gửi trong TLS handshake, nếu có.
- `host` và `http_host`: hostname HTTP.
- `selected`: server name của virtual server đang xử lý.
- `tls`: protocol được thương lượng.
- `status`: HTTP response cuối.

Không nên log session token, Authorization header hoặc dữ liệu cá nhân khi mục đích chỉ là kiểm tra SNI. Trong production, cần cân nhắc chính sách lưu trữ và quyền truy cập log.

### 9.11. Kết thúc lab

Sau khi kiểm tra xong:

```bash
nginx -s quit \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Chỉ xóa thư mục `/tmp/nginx-sni-lab` sau khi xác minh instance đã dừng. Không dùng lệnh `nginx -s quit` trỏ nhầm tới PID/config của production.

## 10. Khi front Nginx reverse proxy đến HTTPS backend

Có hai **TLS hops** trong kiến trúc:

```mermaid
flowchart LR
    C["Client<br/>SNI app.example.test"] -->|"TLS #1"| N["Nginx front"]
    N -->|"TLS #2<br/>SNI api.internal.test"| U["HTTPS upstream"]
```

Nếu Nginx kết thúc TLS từ browser rồi tạo một TLS connection mới đến backend, **SNI phía client và SNI phía upstream là hai giá trị có thể khác nhau**.

- **TLS #1:** client → Nginx; SNI do client gửi, Nginx chọn certificate công khai.
- **TLS #2:** Nginx → backend; Nginx là TLS client, phải quyết định có gửi SNI gì và xác minh certificate backend ra sao.

### 10.1. `proxy_ssl_server_name`

Với HTTP proxy đến HTTPS upstream:

```nginx
location /api/ {
    proxy_pass https://api.internal.test:9443;
    proxy_ssl_server_name on;
}
```

`proxy_ssl_server_name on;` cho phép gửi server name trong TLS SNI khi Nginx kết nối upstream. Mặc định của directive này là `off` trong những bản Nginx thông dụng; đừng giả định Nginx sẽ luôn gửi SNI cho backend chỉ vì URL bắt đầu bằng `https://`.

Khi backend có nhiều HTTPS virtual hosts cùng IP, thiếu SNI ở chặng thứ hai có thể khiến backend chọn default certificate hoặc default virtual host, dù **frontend SNI hoàn toàn đúng**.

### 10.2. `proxy_ssl_name`

Ví dụ nhóm upstream có tên logic `backend_tls`:

```nginx
http {
    upstream backend_tls {
        server 10.20.0.21:9443;
        server 10.20.0.22:9443;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass https://backend_tls;

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.test;

            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

            proxy_set_header Host api.internal.test;
        }
    }
}
```

Ở ví dụ này:

1. Frontend chọn certificate cho `app.example.test` khi client gửi SNI đó.
2. Nginx chọn một IP trong nhóm `backend_tls`.
3. Nginx tạo TLS connection tới backend và gửi **SNI `api.internal.test`**.
4. Với `proxy_ssl_verify on;` và trust store hợp lệ, Nginx xác minh certificate upstream theo tên đã cấu hình bằng `proxy_ssl_name`.
5. HTTP Host gửi tới upstream được chủ động đặt thành `api.internal.test`.

**Không đặt `proxy_ssl_name` bằng IP backend chỉ vì TCP đích là IP.** Tên dùng cho SNI/xác minh nên khớp với danh tính DNS được phép trên certificate upstream.

### 10.3. `proxy_ssl_verify on` quan trọng

Bật SNI **không đồng nghĩa** đã xác minh danh tính backend. Với HTTP proxy, `proxy_ssl_verify` mặc định thường `off`; nếu cần bảo vệ kết nối Nginx → backend khỏi sai đích hoặc giả mạo, hãy cấu hình:

```nginx
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_ssl_server_name on;
proxy_ssl_name api.internal.test;
```

Yêu cầu là CA phù hợp, certificate chain và SAN đúng cho upstream. Cần cân nhắc `proxy_ssl_verify_depth` nếu chuỗi CA nhiều tầng. Nếu chứng chỉ backend không hợp lệ, request có thể thất bại với lỗi TLS upstream thay vì âm thầm bỏ xác minh.

### 10.4. Host HTTP của backend và SNI backend có phải luôn giống nhau?

Không nhất thiết, nhưng thường nên thiết kế nhất quán. Một backend có thể cần Host `api.internal.test` để route đúng virtual host, trong khi public URL vẫn là `app.example.test`. Khi đó gửi cả SNI và Host nội bộ như ví dụ là một lựa chọn rõ ràng.

Không tự suy rằng:

```nginx
proxy_set_header Host $host;
```

tự làm `proxy_ssl_server_name` bật hoặc tự sửa `proxy_ssl_name`. HTTP header và TLS extension thuộc **hai giai đoạn khác nhau**.

## 11. SNI trong hệ thống có CDN, ingress và TLS termination

Một kiến trúc khác:

```text
Browser --TLS--> CDN/LB --HTTP--> Nginx --HTTP--> Backend
```

Ở đây CDN/LB kết thúc TLS của browser. Nginx phía sau nhận HTTP không có TLS handshake từ browser, nên `$ssl_server_name` tại Nginx **không phản ánh SNI gốc** của client theo cách một listener HTTPS trực tiếp nhận được.

Nếu cần định tuyến theo tên public, có thể dùng HTTP Host đã được proxy phía trước kiểm soát đúng. Nếu cần truyền metadata về kết nối gốc, phải xác định một hợp đồng header/tin cậy với edge proxy; không dùng một header tùy ý của client làm bằng chứng SNI.

Một cấu trúc khác:

```text
Browser --TLS passthrough--> TCP load balancer --> Nginx HTTPS
```

Ở đây TCP load balancer không kết thúc TLS, nên Nginx vẫn nhìn thấy ClientHello/SNI gốc. Nginx sẽ chọn certificate cho public hostname.

### 11.1. TLS passthrough khác TLS termination

| Cấu trúc | Ai chọn certificate cho browser? | Nginx có thấy SNI gốc trực tiếp? |
|---|---|---|
| Browser → Nginx HTTPS | Nginx | Có nếu client gửi |
| Browser → CDN TLS termination → Nginx HTTP | CDN | Không, Nginx nhận HTTP |
| Browser → LB TLS termination → Nginx HTTPS mới | LB cho TLS #1; Nginx cho TLS #2 | Chỉ thấy SNI do LB gửi ở TLS #2 |
| Browser → TCP LB passthrough → Nginx HTTPS | Nginx | Có nếu LB chuyển nguyên TLS handshake |

Đây là lý do không thể chẩn đoán thiếu SNI chỉ bằng cách xem hostname trong browser. Cần biết **TLS đang được kết thúc ở đâu**.

### 11.2. `stream ssl_preread` khi không muốn kết thúc TLS

Trong một số kiến trúc, Nginx ở lớp `stream` có thể đọc tên SNI từ ClientHello bằng module `ngx_stream_ssl_preread_module` để chuyển TCP tới các TLS servers khác, **không tự giải mã HTTP**.

Ví dụ minh họa có điều kiện về module:

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        app.example.test   127.0.0.1:9443;
        api.example.test   127.0.0.1:9543;
        default            127.0.0.1:9643;
    }

    server {
        listen 443;
        proxy_pass $tls_target;
        ssl_preread on;
    }
}
```

Trong mô hình này:

- Nginx stream không gửi certificate đến browser.
- TLS handshake được chuyển tới backend TLS đích.
- HTTP `server_name`, `location` và `proxy_cookie_*` của HTTP module **không hoạt động trên luồng TCP chưa giải mã**.
- Tính năng phụ thuộc module `ngx_stream_ssl_preread_module` và cấu hình stream hợp lệ.

Đừng dùng ví dụ `stream` để kết luận nó tương đương một HTTP reverse proxy với `listen 443 ssl`. Hai kiến trúc phục vụ nhu cầu khác nhau.

## 12. HTTPS redirect, HSTS và SNI

Một hệ thống có nhiều HTTPS virtual hosts thường muốn chuyển HTTP port 80 sang HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 301 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9001;
    }
}
```

Redirect từ HTTP sang HTTPS là **response HTTP**; sau đó client mở kết nối HTTPS mới và thường gửi SNI theo tên trong URL đích.

### 12.1. Không dựa vào Host chưa kiểm soát cho redirect

Mẫu:

```nginx
return 301 https://$host$request_uri;
```

có thể phù hợp trong một cấu hình đã giới hạn hostname hợp lệ, nhưng nếu Host đến từ nguồn không đáng tin và default server nhận mọi tên, có nguy cơ redirect tới hostname ngoài ý định.

Khi có danh sách domain cố định, redirect đến hostname **được khai báo rõ** trong virtual server thường dễ kiểm soát hơn. Đồng thời bảo đảm website HTTPS có certificate hợp lệ cho hostname đích.

### 12.2. HSTS không sửa lỗi certificate

`Strict-Transport-Security` khuyến khích browser ưu tiên HTTPS cho hostname đã được thiết lập chính sách. Ví dụ:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

Nhưng HSTS **không thay thế** certificate TLS hợp lệ hay SNI. Nếu certificate của `api.example.test` sai, bật HSTS có thể khiến người dùng càng khó truy cập khi gặp lỗi.

Đừng bật `includeSubDomains` hoặc `preload` cho toàn bộ domain nếu chưa kiểm kê mọi subdomain, chứng chỉ và kế hoạch vận hành HTTPS lâu dài.

### 12.3. Giao thức HTTP/2 và nhiều tên miền

Với HTTP/2, một connection TLS có thể mang nhiều request streams. Trong một số điều kiện, client có thể tái sử dụng kết nối cho nhiều origin mà certificate và chính sách kết nối cho phép.

Điều này củng cố nguyên tắc: **SNI được gửi khi thiết lập TLS connection**, còn HTTP `:authority` gắn với từng request/stream. Vì thế, không thể mặc định mọi request HTTP/2 trên một kết nối có `:authority` trùng SNI ban đầu.

Nginx có thể sử dụng HTTP 421 trong tình huống một connection được sử dụng cho origin mà server không thể phục vụ đúng. Khi kiểm tra cơ chế này, cần dùng client/giao thức thật thay vì chỉ gửi HTTP/1.1.

## 13. Lỗi thường gặp và cách xác định nguyên nhân

| Triệu chứng | Khả năng cần xem | Hướng kiểm tra |
|---|---|---|
| `app.example.test` nhận certificate của `api.example.test` | SNI không gửi, server_name không match hoặc default server khác kỳ vọng | `openssl s_client -servername`, `curl --resolve`, listen/server_name |
| Certificate được gửi nhưng browser báo name mismatch | SAN không chứa URL hostname | `openssl x509 -text`, kiểm tra SAN |
| Browser báo self-signed/untrusted | CA không được tin hoặc chain thiếu | Chain và trust store, không chỉ SNI |
| Truy cập bằng IP báo certificate mismatch | Certificate chỉ có DNS SAN, URL dùng IP | Dùng hostname thật hoặc certificate IP SAN hợp lệ |
| Một tên trả nội dung website khác | HTTP Host/:authority hoặc server_name/route sai | Log `$ssl_server_name`, `$host`, `$server_name` |
| Tên lạ vào default app | Default server proxy tới app thay vì reject/fallback | Xem `default_server` và chính sách fallback |
| Nginx không khởi động khi thêm HTTPS vhost | Sai certificate/key/path, duplicate listen/config, syntax | `nginx -t`, error log |
| Sau TLS termination, Nginx không thấy SNI gốc | TLS đã kết thúc ở CDN/LB | Vẽ lại topology và nguồn Host |
| Frontend đúng cert nhưng upstream HTTPS lỗi | TLS hop thứ hai không gửi SNI, verify name/CA sai | `proxy_ssl_server_name`, `proxy_ssl_name`, upstream log |
| HTTP/2 gặp 421 ở một số request | Connection reuse/origin authority không được chấp nhận | Kiểm tra SNI/authority/certificate và client |
| IPv4 hoạt động, IPv6 sai cert | Listen/default server IPv6 khác | Kiểm tra `listen [::]:443 ssl` và AAAA |
| Chỉ một số domain lỗi sau gia hạn | Sai file fullchain hoặc certificate mới chưa được nạp | Kiểm tra SAN, đường dẫn, reload đúng instance |
| WebSocket hoạt động ở domain A, lỗi domain B | HTTP route, header Upgrade/Connection hoặc certificate/Host | Test handshake và virtual host |
| Redirect lặp HTTP ↔ HTTPS | Scheme đo ở proxy sau TLS offload không giống browser | X-Forwarded-Proto từ proxy tin cậy và redirect policy |
| Bật strict SNI=Host khiến request HTTP/2 lỗi | Connection coalescing hoặc proxy topology hợp lệ | So sánh client protocol và policy 421 |

### 13.1. Certificate sai nhưng request vào đúng backend

Đây là hai lớp độc lập. Client thường xác minh certificate **trước** khi gửi HTTP request. Một công cụ dùng `curl -k` có thể truy cập backend đúng và trả 200 dù certificate sai. Điều đó không chứng minh website an toàn hoặc browser bình thường sẽ chấp nhận kết nối.

Vì vậy, cần kiểm thử **cả TLS validation và HTTP routing**.

### 13.2. Certificate đúng nhưng nội dung website sai

Nếu SNI chọn đúng certificate nhưng Host hoặc `server_name` của HTTP virtual server bị cấu hình không đúng, client có thể nhận nội dung của website khác trên cùng IP.

Lúc này không nên phát hành thêm certificate mới ngay; hãy log và kiểm tra sự lựa chọn server ở HTTP layer, các `location` và `proxy_pass`.

### 13.3. Không sửa bằng cách để mọi hostname vào một default backend

Một default server proxy mọi request chưa nhận diện vào `admin_backend` sẽ làm tăng rủi ro lộ ứng dụng không intended. Nên đặt chính sách rõ ràng cho hostname không được hỗ trợ: từ chối handshake theo khả năng phiên bản, hoặc certificate/fallback HTTP không phục vụ nội dung nhạy cảm.

## 14. Chẩn đoán theo tầng: DNS → TCP → TLS → HTTP → upstream

Khi một domain không hoạt động, đi theo thứ tự sẽ tránh sửa sai tầng.

### 14.1. Tầng DNS

```bash
dig app.example.test A
dig app.example.test AAAA
```

Kiểm tra hostname có trỏ đúng địa chỉ load balancer/Nginx hay không. Nếu dùng CDN, DNS có thể trỏ tới CDN thay vì IP máy Nginx.

### 14.2. Tầng TCP/listener

Kiểm tra đúng địa chỉ/cổng đang lắng nghe trong cấu hình và hệ thống. Một server có:

```nginx
listen 127.0.0.1:18443 ssl;
```

chỉ lắng nghe loopback và không cho client Internet kết nối trực tiếp tới public IP. Đây là chủ đích của lab, **không phải cấu hình public service**.

### 14.3. Tầng TLS/SNI/certificate

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.test \
  -showcerts < /dev/null
```

Địa chỉ trên chỉ là minh họa, thay bằng IP môi trường thực. Xem certificate được gửi và xác minh hostname/CA/expiry qua công cụ phù hợp.

### 14.4. Tầng HTTP vhost

```bash
curl -i \
  --resolve app.example.test:443:203.0.113.10 \
  https://app.example.test/
```

Nếu certificate hợp lệ và nguồn mạng đúng, quan sát response header/body và log server được chọn. Không dùng `-k` để kết luận bước TLS đã đạt.

### 14.5. Tầng upstream/backend

Nếu TLS và virtual host đều đúng nhưng API trả 502/504, kiểm tra `proxy_pass`, `$upstream_addr`, `$upstream_status`, thời gian kết nối, certificate upstream (nếu HTTPS) và backend.

SNI của browser không sửa một backend bị tắt hoặc DNS nội bộ của upstream không được phân giải.

## 15. Vận hành nhiều tên miền và certificate

### 15.1. Thêm một HTTPS domain mới

Một quy trình có kiểm soát:

1. Xác nhận DNS domain mới sẽ trỏ đến listener nào.
2. Chuẩn bị certificate có SAN đúng domain, private key và chain.
3. Tạo hoặc cập nhật HTTP `server` với `listen` và `server_name` chính xác.
4. Gắn certificate/key vào đúng server.
5. Chọn `location`, `proxy_pass`/`grpc_pass` và policy auth, cache, rate limit phù hợp.
6. Kiểm tra default server không bắt nhầm domain mới.
7. Chạy `nginx -t`, áp dụng cấu hình vào đúng instance.
8. Dùng `curl --resolve` và `openssl s_client -servername` kiểm tra certificate/HTTP response trước khi chuyển DNS nếu cần.
9. Quan sát error log/access log, lỗi TLS và status backend sau khi đưa vào hoạt động.
10. Duy trì quy trình gia hạn certificate và cảnh báo ngày hết hạn.

### 15.2. Gia hạn certificate

Đổi file certificate trên đĩa chưa đồng nghĩa mọi TLS handshake mới đang dùng certificate đã thay. Nginx thường cần reload theo quy trình triển khai để các worker sử dụng cặp certificate/key mới, tùy cơ chế nạp certificate được cấu hình.

Phải kiểm tra certificate **thực tế được phục vụ qua mạng sau khi reload**, không chỉ đọc certificate file mới trên đĩa.

Nếu có nhiều Nginx instances sau load balancer, từng instance có thể phục vụ certificate khác nhau nếu cập nhật chưa đồng bộ.

### 15.3. Chứng chỉ dùng chung hay riêng?

| Phương án | Lợi ích | Đánh đổi |
|---|---|---|
| Mỗi domain một certificate | Cô lập private key/vòng đời, rõ ownership | Nhiều certificate và công việc gia hạn |
| SAN certificate nhiều domain | Gọn khi cùng quản lý | Sửa danh sách tên có thể cần cấp lại certificate, chia sẻ key |
| Wildcard `*.example.test` | Bao phủ nhiều subdomain một nhãn | Không bao phủ apex/tầng sâu; private key có phạm vi lớn |
| Certificate động theo tên | Có thể hữu ích với hệ thống đa tenant | Cần quản lý key/cert/caching và đánh giá phiên bản/hiệu năng |

Không dùng wildcard certificate chỉ vì có nhiều tên: hãy cân nhắc ai kiểm soát private key, phạm vi bị ảnh hưởng khi khóa lộ và chính sách cấp phát/gia hạn của tổ chức.

### 15.4. Một IP với hàng trăm tenant

Một Nginx server có thể phục vụ nhiều tên miền, nhưng hệ thống nhiều tenant cần thêm:

- Quản lý DNS và domain ownership.
- Cấp/gia hạn certificate tự động và giới hạn của CA.
- Quản lý cấu hình `server_name` và tránh tên trùng.
- Cô lập dữ liệu/cookie/cache giữa tenant.
- Xác thực hostname/Host được phép và quyền truy cập tenant.
- Quan sát SNI, HTTP hostname và upstream routing.
- Giới hạn số kết nối, handshake rate và tài nguyên TLS/HTTP.

SNI hỗ trợ **chọn TLS identity**, không tự thực hiện toàn bộ quản lý tenant.

## 16. SNI, cookie, cache, WebSocket và gRPC

### 16.1. Cookie

Cookie Domain và Path được browser quyết định theo **URL HTTP/HTTPS mà browser nhìn thấy**. Một certificate hợp lệ cho `app.example.test` không có nghĩa cookie mang `Domain=api.example.test` sẽ được gửi ở `app.example.test`.

Khi ứng dụng phía sau Nginx phát hành `Set-Cookie`, phải đảm bảo cookie Domain/Path/flags phù hợp public hostname và route; có thể cần cấu hình `proxy_cookie_domain`/`proxy_cookie_path`/`proxy_cookie_flags` đúng nhu cầu.

### 16.2. Proxy cache

Nếu nhiều HTTPS domains đi qua cùng Nginx, không tự suy rằng chúng có thể dùng chung một cache key dựa trên path. Ví dụ `/profile` của hai tenant có thể chứa dữ liệu hoàn toàn khác.

Khi cấu hình `proxy_cache_key`, xem xét scheme, hostname, path, query, auth và policy HTTP; **SNI không thay thế việc thiết kế cache key có cô lập tenant**.

### 16.3. WebSocket

WebSocket từ browser bắt đầu bằng kết nối HTTPS/WSS với TLS handshake. SNI có thể giúp chọn certificate cho `wss://app.example.test/ws`; sau đó HTTP Upgrade và routing WebSocket phụ thuộc virtual host, location, header `Upgrade`/`Connection` và backend.

Sau khi tunnel được thiết lập, SNI không tiếp tục chọn backend cho từng WebSocket frame.

### 16.4. gRPC và HTTP/2

gRPC thường dùng HTTP/2 và có thể chạy qua TLS. Server certificate/SNI là bước TLS; HTTP `:authority`, path dịch vụ/phương thức và `grpc_pass` là bước routing phía ứng dụng.

Nếu backend gRPC cũng dùng TLS, phải đánh giá cấu hình SNI/verify phù hợp cho **chặng upstream** theo directive/module gRPC tương ứng, không lấy `proxy_ssl_*` của HTTP proxy áp dụng máy móc cho mọi trường hợp.

## 17. Các kịch bản cần phân tích

### Kịch bản 1: hai domain A và B cùng một IP

DNS của `a.example.test` và `b.example.test` trỏ cùng IP. Mỗi domain có certificate riêng, và hai HTTP `server` có cùng `listen 443 ssl`.

**Kết luận:** Đây là trường hợp SNI điển hình. Client gửi SNI tương ứng để Nginx chọn certificate trước khi xử lý Host và URI.

### Kịch bản 2: certificate chỉ chứa tên A

`server_name a.example.test b.example.test;` nhưng `ssl_certificate` chỉ có SAN `DNS:a.example.test`.

**Kết luận:** Routing có thể nhận cả A và B, nhưng client truy cập B có thể từ chối TLS vì certificate không bao phủ B. Cần certificate có SAN đúng hoặc certificate riêng.

### Kịch bản 3: client không gửi SNI

Client mở TLS tới IP Nginx, không có SNI, rồi gửi HTTP Host `b.example.test`.

**Kết luận:** TLS handshake dùng default certificate; sau đó HTTP request có thể được xử lý theo Host B. Nếu certificate mặc định không hợp lệ cho hostname B, client chuẩn có thể ngắt trước khi gửi HTTP.

### Kịch bản 4: URL app, HTTP Host api

TLS SNI là `app.example.test` nhưng HTTP Host là `api.example.test`.

**Kết luận:** Không thể giả định hai trường luôn giống nhau. Log cả `$ssl_server_name` và `$host`; thiết kế route và authorization phù hợp thay vì chỉ tin SNI.

### Kịch bản 5: front đúng SNI, backend HTTPS sai chứng chỉ

Client nhận certificate đúng của `app.example.test` nhưng front Nginx proxy đến HTTPS backend sử dụng default certificate cho tên khác.

**Kết luận:** Kiểm tra TLS hop Nginx → backend: `proxy_ssl_server_name`, `proxy_ssl_name`, trust CA và upstream Host. Chứng chỉ frontend đúng không bảo đảm TLS upstream đúng.

### Kịch bản 6: DNS có AAAA trỏ tới listener khác

IPv4 đi vào Nginx có đủ vhosts; IPv6 đi vào listener/default server chưa cấu hình beta.

**Kết luận:** Một số client có thể nhận certificate khác tùy IPv4/IPv6. Kiểm tra cả A/AAAA và các nhóm `listen`; SNI chỉ chọn trong tập server của listener thực sự nhận kết nối.

### Kịch bản 7: CDN kết thúc TLS

Browser gửi SNI tới CDN; CDN chuyển HTTP tới Nginx origin.

**Kết luận:** Origin Nginx không nhận SNI gốc như một TLS endpoint, vì kết nối đến origin là HTTP. Cần kiểm tra định tuyến Host và hợp đồng headers với CDN; không dùng `$ssl_server_name` ở origin HTTP để đo SNI browser.

### Kịch bản 8: website dùng wildcard certificate

Certificate có `DNS:*.example.test`; website mới là `v1.api.example.test`.

**Kết luận:** Wildcard một nhãn thường không hợp lệ cho tên hai nhãn con. Cần SAN đúng, ví dụ `DNS:v1.api.example.test` hoặc certificate có pattern phù hợp theo quy tắc client.

## 18. Bài tập vận dụng có đáp án

### Bài 1. Vì sao cần SNI?

Hai website HTTPS A/B cùng IP:443, mỗi website cần certificate khác nhau. Vì sao chỉ có HTTP Host là chưa đủ?

**Đáp án:** Certificate được chọn và gửi trong TLS handshake trước khi HTTP Host có thể được đọc. SNI gửi hostname trong ClientHello để máy chủ chọn certificate sớm.

### Bài 2. Đặt directive đúng context

```nginx
http {
    server {
        listen 443 ssl;
        server_name alpha.test;
        ssl_certificate /etc/nginx/tls/alpha.crt;
        ssl_certificate_key /etc/nginx/tls/alpha.key;
    }
}
```

Đây có phải cách cơ bản để cấu hình SNI cho alpha không?

**Đáp án:** Có, nếu certificate/key hợp lệ và listener phù hợp. SNI không cần một directive `sni on` riêng trong HTTP virtual server; Nginx chọn server theo tên được client gửi và `server_name`.

### Bài 3. Default server

```nginx
server {
    listen 443 ssl default_server;
    server_name _;
}
```

Có phải `server_name _;` tự bắt mọi hostname?

**Đáp án:** Không. `default_server` của listener xác định fallback. `_` chỉ là một giá trị server_name, không phải wildcard đặc biệt.

### Bài 4. Certificate wildcard

Certificate chỉ có `DNS:*.example.test`. Những tên nào được bao phủ?

- `api.example.test`
- `example.test`
- `v2.api.example.test`

**Đáp án:** Theo quy tắc wildcard DNS phổ biến, `api.example.test` được bao phủ. Apex `example.test` và tên sâu hơn `v2.api.example.test` không tự được bao phủ.

### Bài 5. Hai trường tên khác nhau

SNI = `alpha.test`, Host = `beta.test`. Nginx luôn phải trả certificate beta vì Host beta, đúng không?

**Đáp án:** Sai. Certificate được chọn trong handshake theo SNI/default TLS server **trước khi HTTP Host được đọc**. Sau đó HTTP request có thể được route theo Host beta.

### Bài 6. Kiểm tra SNI bằng curl

Muốn thử domain `api.example.test` trên IP mới mà **chưa sửa DNS công khai**, dùng gì?

**Đáp án:** Dùng `curl --resolve api.example.test:443:<IP> https://api.example.test/`, với TLS validation bình thường và certificate hợp lệ. URL hostname vẫn được dùng cho SNI/kiểm tra certificate.

### Bài 7. Đổi Host có đồng nghĩa đổi SNI?

Dùng `curl -H 'Host: beta.test' https://alpha.test/`. TLS SNI có chắc thành beta không?

**Đáp án:** Không. URL hostname thường quyết định SNI; `-H Host` thay HTTP header. Cần quan sát riêng TLS và HTTP.

### Bài 8. Kết nối bằng IP

Website có certificate hợp lệ cho `app.example.test`; người dùng truy cập `https://203.0.113.10` và gặp lỗi certificate.

**Đáp án:** URL hostname ở đây là IP literal. Certificate chỉ có DNS SAN cho `app.example.test` không chứng minh danh tính IP. Dùng domain đúng hoặc certificate có IP SAN phù hợp nếu chủ đích phục vụ bằng IP.

### Bài 9. TLS upstream

Nginx có:

```nginx
proxy_pass https://backend_tls;
```

Backend HTTPS chọn virtual host theo SNI nhưng luôn trả default certificate. Cần xem gì?

**Đáp án:** Kiểm tra `proxy_ssl_server_name on;`, `proxy_ssl_name` đúng danh tính backend, certificate upstream và `proxy_ssl_verify`/trust CA. Đây là TLS hop thứ hai, khác SNI browser.

### Bài 10. Certificate SAN nhiều domain

Một certificate chứa cả `DNS:alpha.test` và `DNS:beta.test`. Có nhất thiết tạo hai certificate riêng cho hai server block không?

**Đáp án:** Không. Hai server có thể tham chiếu cùng certificate nếu phù hợp chính sách, nhưng vẫn cần cấu hình `server_name`/routing rõ ràng.

### Bài 11. Nginx phía sau TLS termination

CDN kết thúc TLS rồi gửi HTTP tới Nginx. `$ssl_server_name` ở origin có hiển thị SNI browser không?

**Đáp án:** Không theo cách một TLS listener trực tiếp nhìn ClientHello; origin nhận HTTP. Cần xác định contract proxy và không xem dữ liệu header không tin cậy là bằng chứng SNI gốc.

### Bài 12. HTTP/2 authority

Một TLS connection được thiết lập với SNI `alpha.test`, sau đó có request HTTP/2 `:authority=beta.test` theo điều kiện tái sử dụng kết nối.

**Đáp án:** SNI gắn với TLS connection ban đầu; `:authority` gắn với request. Hệ thống cần xử lý origin/authority đúng, có thể sử dụng HTTP 421 khi không thể phục vụ request qua connection đó; không coi SNI bằng authority là định luật bất biến.

### Bài 13. Lỗi thiếu intermediate

Certificate SAN đúng tên nhưng một số client báo lỗi chain.

**Đáp án:** Xem file certificate/fullchain và danh sách intermediate CA mà Nginx gửi, trust store client và thời hạn certificate. SNI chọn đúng certificate không tự sửa chain thiếu.

### Bài 14. Vhost fallback phục vụ admin

Một default server trả `proxy_pass http://admin_backend;` cho mọi hostname không match.

**Đáp án:** Đây là cấu hình rủi ro. Default host nên có hành vi không phục vụ nội dung nhạy cảm; cân nhắc reject handshake theo khả năng phiên bản hoặc fallback HTTP an toàn.

### Bài 15. Thêm domain mới

Đã thêm `server_name new.example.test` và DNS trỏ đúng IP, nhưng browser vẫn thấy certificate cũ.

**Đáp án:** Cần kiểm tra SAN certificate mới, cặp `ssl_certificate`/`ssl_certificate_key`, virtual server và nhóm listener, config/reload đúng instance, DNS/IPv6 và kết quả `openssl s_client -servername new.example.test`.

## 19. Checklist trước khi triển khai nhiều HTTPS vhosts

- [ ] DNS A/AAAA của từng hostname trỏ đến đúng TLS endpoint.
- [ ] Đã xác định chính xác TLS kết thúc ở Nginx, CDN, load balancer hay upstream khác.
- [ ] Mỗi nhóm `listen` có default server được chỉ định có chủ ý.
- [ ] Từng `server_name` đúng hostname và không có rule exact/wildcard/regex xung đột ngoài ý muốn.
- [ ] Certificate SAN bao phủ đầy đủ URL hostname cần phục vụ.
- [ ] Certificate chain và private key đúng cặp, có quyền đọc phù hợp và được bảo vệ.
- [ ] Đã kiểm tra wildcard certificate không bị hiểu là bao phủ apex hoặc nhiều nhãn sâu.
- [ ] Nếu dùng `ssl_reject_handshake`, đã kiểm tra phiên bản và health check client có gửi SNI.
- [ ] Đã thử client không SNI, SNI lạ và tên không có trong cấu hình.
- [ ] Đã phân biệt SNI, `$host`, `$http_host` và `$server_name` trong logs.
- [ ] Đã kiểm tra HTTP Host khác SNI và chính sách authority/tenant phù hợp.
- [ ] Đã xác nhận HTTP/2/HTTP/1.1 và kết nối tái sử dụng hoạt động đúng.
- [ ] Nếu proxy tới HTTPS backend, đã thiết kế riêng `proxy_ssl_server_name`, `proxy_ssl_name` và xác minh upstream.
- [ ] Đã cấu hình Host/forwarded headers phù hợp với TLS termination ở những hop khác nhau.
- [ ] Đã test WebSocket/gRPC/TLS nếu các giao thức này dùng chung hostname hoặc listener.
- [ ] Đã xác minh không dùng Host/SNI như cơ chế authentication/authorization.
- [ ] Đã chạy `nginx -t`, reload đúng instance và kiểm tra certificate thực sự được phục vụ.
- [ ] Có theo dõi thời hạn certificate, lỗi TLS handshake, response status và upstream errors.
- [ ] Có kế hoạch rollback và bảo đảm default host không lộ ứng dụng nội bộ.

## 20. Tổng kết

**SNI cho phép một địa chỉ IP và cổng HTTPS phục vụ nhiều tên miền bằng những certificate khác nhau.** Nó hoạt động trong TLS ClientHello, trước HTTP request, giúp Nginx chọn certificate của virtual server tương ứng với `server_name`.

Cần luôn tách bạch:

- **DNS/IP** xác định nơi client kết nối.
- **SNI** giúp chọn TLS server/certificate.
- **SAN trên certificate** quyết định client có chấp nhận danh tính hostname không.
- **HTTP Host hoặc :authority** tham gia chọn HTTP virtual server và route.
- **`location`/`proxy_pass`/`grpc_pass`** quyết định cách phục vụ tài nguyên hoặc backend.
- **TLS upstream** là một kết nối riêng với SNI/verify policy riêng nếu Nginx proxy tới HTTPS backend.

Để cấu hình an toàn, kiểm tra cả client có và không có SNI, default server, SAN/wildcard, Host khác SNI, giao thức HTTP/2 và certificate ở cả hai chặng TLS khi có reverse proxy. **Một TLS handshake thành công không chứng minh HTTP route đúng; một HTTP response 200 không chứng minh TLS certificate đã được xác minh.**

## Tài liệu tham khảo

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [NGINX — Server names](https://nginx.org/en/docs/http/server_names.html)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [NGINX — ngx_http_proxy_module: proxy_ssl_server_name, proxy_ssl_name và proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_server_name)
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [RFC 6066 — TLS Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
