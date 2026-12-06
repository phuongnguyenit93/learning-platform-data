# Chuyển hướng tên miền chính, www và tên miền thay thế

## 1. Bài toán và mục tiêu

Một ứng dụng web thường có nhiều địa chỉ cùng dẫn đến một dịch vụ:

- `example.com` — tên miền gốc (apex), được chọn làm **tên miền chính**.
- `www.example.com` — biến thể có tiền tố `www`.
- `example.net`, `www.example.net` — **tên miền thay thế**, có thể là tên miền cũ hoặc tên miền khác của cùng thương hiệu.
- Các địa chỉ ở cả `http://` và `https://`.

Nếu các địa chỉ đều phục vụ nội dung như nhau mà không có quy tắc thống nhất, người dùng có thể gặp cookie hoặc phiên đăng nhập hoạt động khác nhau giữa các host, liên kết bị phân tán, chính sách bảo mật không đồng nhất và khó theo dõi traffic. Với máy chủ Nginx, một cách thường dùng là xác định **canonical host** và chuyển mọi host/HTTP không phải đích về một URL chuẩn bằng mã trạng thái chuyển hướng thích hợp.

Bài học thuộc chương **Virtual host** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành triển khai Nginx làm web server và reverse proxy với `server`, `location`, `upstream`, cân bằng tải, TLS/HTTPS; các nguyên tắc ở đây còn áp dụng khi ứng dụng dùng cache, WebSocket, gRPC, kiểm soát truy cập, rate limit, logging và chẩn đoán backend.

Sau bài học, người đọc có thể:

1. Chọn tên miền chính có hoặc không có `www` và mô tả sơ đồ chuyển hướng một bước.
2. Phân biệt các vai trò của DNS, chứng chỉ TLS, lựa chọn virtual host và phản hồi HTTP 3xx.
3. Viết cấu hình Nginx chuyển từ HTTP sang HTTPS, từ `www` và tên miền thay thế về host chính, đồng thời giữ nguyên đường dẫn/query string khi cần.
4. Hiểu trường hợp nên dùng 301/302/307/308; tránh tạo vòng lặp hoặc làm thay đổi phương thức request ngoài ý muốn.
5. Kiểm tra kết quả với `nginx -t`, `curl` và log; xác định các sự cố ở tầng proxy, CDN hoặc ứng dụng.

## 2. Đặt mục tiêu chuyển hướng rõ ràng trước khi cấu hình

Trong bài, quy ước **URL chuẩn** là `https://example.com`, không có `www`. Đây là quyết định cho ví dụ, **không có quy tắc kỹ thuật bắt buộc mọi website phải bỏ `www`**. Có thể chọn `https://www.example.com` nếu đó là URL đã được sử dụng ổn định, có ràng buộc DNS/CDN/cookie hoặc được nhóm sản phẩm quyết định.

Bảng mong muốn:

| URL người dùng nhập | Kết quả mong muốn | Lý do |
|---|---|---|
| `http://example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Nâng lên HTTPS, giữ nguyên path/query |
| `http://www.example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Đồng thời nâng HTTPS và bỏ `www` |
| `https://www.example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Bỏ `www` |
| `http://example.net/about?lang=vi` | `https://example.com/about?lang=vi` | Đưa tên miền thay thế về host chính |
| `https://example.net/about?lang=vi` | `https://example.com/about?lang=vi` | Redirect tên miền thay thế trong HTTPS |
| `https://example.com/about?lang=vi` | **200/ứng dụng xử lý**, không redirect host | Đã ở tên miền và giao thức chuẩn |

Có thể hình dung:

~~~text
 http://example.com:80  ───────────────────────┐
 http://www.example.com:80 ────────────────────┤
 http://example.net:80 ────────────────────────┤
 http://www.example.net:80 ────────────────────┤
 https://www.example.com:443 ──────────────────┤ 301 + Location
 https://example.net:443 ──────────────────────┤ https://example.com$request_uri
 https://www.example.net:443 ──────────────────┘
                                                  │
                                                  ▼
                                     https://example.com:443
                                                  │
                                     Nginx reverse proxy / web
                                                  │
                                         app_backend upstream
~~~

Mục tiêu tốt là một request đến host phụ hoặc HTTP nhận **một lần redirect** trực tiếp tới URL chuẩn. Ví dụ chuyển `http://www.example.com` sang `https://www.example.com` rồi mới sang `https://example.com` tạo hai lượt đi, tăng RTT và khó theo dõi hơn.

### 2.1. Đặt quy tắc cho đường dẫn

Chuyển hướng nguyên path/query là phù hợp khi tên miền cũ và mới có cùng cấu trúc route. Nếu trước đây `example.net/blog/post-1` cần đến `example.com/articles/post-1`, phải khai báo mapping tương ứng thay vì redirect mọi request về `/blog/post-1` một cách máy móc.

Phân biệt **giữ nguyên URL** với **giữ nguyên hành vi**: hệ thống có thể cần chính sách xử lý tham số query, ngôn ngữ, cookie, login callback và form submit trên tên miền mới. Đặc biệt, tránh vô tình mang token nhạy cảm trong query sang một hệ thống khác nếu hai tên miền không cùng phạm vi tin cậy.

## 3. DNS, TLS và HTTP redirect là ba bước khác nhau

### 3.1. DNS phải đưa request tới nơi có khả năng xử lý redirect

Người dùng không thể nhận phản hồi 301 từ Nginx nếu tên miền phụ không phân giải được hoặc trỏ sai địa chỉ. Cần cấu hình DNS cho các hostname sẽ chuyển hướng:

| Host | Ví dụ bản ghi DNS | Vai trò |
|---|---|---|
| `example.com` | `A`/`AAAA` đến IP reverse proxy hoặc cơ chế apex được nhà cung cấp DNS hỗ trợ | Host chuẩn |
| `www.example.com` | `CNAME` về `example.com`, hoặc bản ghi tương đương | Host phụ |
| `example.net` | `A`/`AAAA` đến nơi xử lý redirect | Tên miền thay thế |
| `www.example.net` | `CNAME` về `example.net`, hoặc bản ghi tương đương | Biến thể của tên miền thay thế |

Bảng chỉ là **một phương án**. Khi dùng CDN, load balancer hoặc dịch vụ DNS đặc thù, record có thể trỏ đến edge thay vì trực tiếp tới máy chạy Nginx. `CNAME`/`A`/`AAAA` **không tự tạo HTTP redirect**: chúng quyết định kết nối đi đâu, còn HTTP response `Location` mới hướng client đến URL khác.

Nếu có IPv6 (`AAAA`), phải kiểm tra cả đường IPv6. Một bản ghi cũ có thể làm một bộ phận client đi sai máy dù thử bằng IPv4 thấy thành công.

### 3.2. HTTPS phải hoàn tất TLS trước khi trả HTTP 301

Đây là một điểm thường gây lỗi:

~~~text
https://www.example.com
        │
        ▼
DNS → TCP 443 → TLS handshake (SNI, certificate validation)
        │             └─ Nếu certificate không hợp lệ: trình duyệt có thể chặn
        ▼
HTTP request GET /
        │
        ▼
Nginx trả 301 Location: https://example.com/
~~~

Nginx **không thể sửa lỗi chứng chỉ của host nguồn bằng một HTTP redirect** bởi trình duyệt kiểm tra chứng chỉ ngay trong bước TLS handshake, trước khi đọc HTTP status.

Vì thế, nếu hỗ trợ redirect từ `https://www.example.com`, `https://example.net` và `https://www.example.net`, endpoint HTTPS ở nơi nhận những hostname ấy phải cung cấp chứng chỉ có tên phù hợp và chain được client tin cậy.

Có thể dùng một chứng chỉ SAN chứa đủ host hoặc nhiều chứng chỉ trên các virtual host khác nhau. Ví dụ cấu hình bên dưới giả định chứng chỉ mẫu bao phủ:

~~~text
example.com
www.example.com
example.net
www.example.net
~~~

Đây là điều kiện của **ví dụ**; chứng chỉ thực tế phải được cấp và xác thực bởi CA được các client dự kiến tin cậy. Không được dùng chứng chỉ chỉ có `example.com` cho request HTTPS `www.example.net` rồi mong 301 xử lý phần còn lại.

## 4. Cấu hình Nginx hoàn chỉnh với tên miền chính không có www

### 4.1. Một bản cấu hình mẫu độc lập

Ví dụ Nginx có backend HTTP ở `127.0.0.1:9000`. Các tệp chứng chỉ giả định đã tồn tại và có quyền phù hợp. Đây là **cấu hình học tập đầy đủ**, được đặt như một tệp Nginx độc lập; khi lắp vào máy có sẵn `http`, `events` và `include`, chỉ trích các khối tương ứng vào đúng ngữ cảnh để tránh khai báo lặp.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    # 1. Các tên miền được quản lý khi truy cập HTTP.
    # Redirect thẳng đến HTTPS + host chính trong một lượt.
    server {
        listen 80;
        server_name example.com www.example.com
                    example.net www.example.net;

        return 301 https://example.com$request_uri;
    }

    # 2. Host phụ/tên miền thay thế khi truy cập HTTPS.
    # Certificate phải hợp lệ cho mọi hostname trong server_name.
    server {
        listen 443 ssl;
        server_name www.example.com example.net www.example.net;

        ssl_certificate     /etc/nginx/tls/all-hosts/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/all-hosts/privkey.pem;

        return 301 https://example.com$request_uri;
    }

    # 3. Virtual host chuẩn nhận và xử lý lưu lượng HTTPS.
    server {
        listen 443 ssl;
        server_name example.com;

        ssl_certificate     /etc/nginx/tls/all-hosts/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/all-hosts/privkey.pem;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

**Đọc lần lượt ba khối `server`:**

- Khối thứ nhất nghe cổng 80, nhận bốn hostname đã khai báo và chuyển **thẳng** về `https://example.com`.
- Khối thứ hai nghe 443 với TLS hợp lệ cho host phụ, sau đó chuyển từ bất kỳ host phụ đã nêu về host chính.
- Khối thứ ba nghe 443 và phục vụ host chính; request của host chuẩn không bị redirect ngược về nơi khác. Backend nhận header `Host: example.com` ở luồng truy cập thông thường.

Vì host chuẩn và host phụ có cùng chứng chỉ SAN trong ví dụ, có thể dùng cùng đường dẫn chứng chỉ ở hai khối HTTPS. Nếu dùng các chứng chỉ khác nhau, chỉ cần chỉ định đúng file của từng `server`. Nên kiểm soát quyền truy cập private key; `nginx -t` sẽ phát hiện một số lỗi load cert/key trước khi reload.

**Lưu ý về `default_server`:** nếu đây là các virtual host đầu tiên trên cổng 80/443, Nginx có thể dùng một trong chúng làm mặc định cho những hostname không khớp. Không nên mặc nhiên coi `server_name` là một firewall chặn host lạ. Trong hệ thống production, cần thiết kế default virtual host riêng, trả lỗi/phản hồi phù hợp với chính sách và TLS/SNI, đồng thời kiểm tra toàn bộ các listener đã được khai báo.

### 4.2. Vì sao dùng `$request_uri`?

Ở các lệnh `return`:

~~~nginx
return 301 https://example.com$request_uri;
~~~

`$request_uri` giữ **request URI gốc**, bao gồm phần đường dẫn và query string của client trong những trường hợp thông thường. Ví dụ:

~~~text
GET /products?id=42&lang=vi HTTP/1.1
Host: www.example.com
~~~

Nginx trả về phản hồi theo dạng:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/products?id=42&lang=vi
~~~

So sánh một số biến:

| Biến | Ý nghĩa trong xử lý redirect |
|---|---|
| `$request_uri` | URI gốc client gửi, thường gồm path + query; phù hợp khi muốn giữ nguyên địa chỉ |
| `$uri` | Đường dẫn đã được Nginx chuẩn hóa và có thể thay đổi trong xử lý nội bộ; không gồm query |
| `$args` | Phần query string hiện tại, không có dấu `?` |
| `$host` | Giá trị host được Nginx xác định từ request/server; không nên cho vào URL đích khi mục tiêu là khóa một host chuẩn cố định |
| `$scheme` | Giao thức Nginx **nhìn thấy** tại điểm nhận request, có thể khác HTTPS ở client nếu có proxy TLS phía trước |

Nếu viết `return 301 https://example.com$uri;`, query string có thể không được giữ. Nếu cần **cố ý bỏ** query, chọn `$uri` hoặc đường dẫn đích cụ thể, nhưng phải kiểm tra tác động lên tham số tìm kiếm, phân trang và callback.

Với dịch vụ yêu cầu mã hóa/chuyển đổi URL chính xác, kiểm tra cả Unicode, ký tự được percent-encode, dấu `?`, fragment và các tuyến đặc biệt. Fragment dạng `#section` được trình duyệt giữ phía client và **không gửi tới máy chủ trong HTTP request**, vì vậy Nginx không thể đọc fragment để tự xử lý riêng nó.

### 4.3. Vì sao không ghép URL bằng `$host`?

Cấu hình sau thường **không đạt mục tiêu thống nhất host**:

~~~nginx
return 301 https://$host$request_uri;
~~~

Với `Host: www.example.com`, lệnh giữ lại `www.example.com`. Với những virtual host chấp nhận host không xác định, việc dùng host do request mang tới để xây `Location` còn có thể gây redirect tới host ngoài ý muốn. Để enforce một canonical domain, dùng **đích cố định**:

~~~nginx
return 301 https://example.com$request_uri;
~~~

Nếu cần chọn đích khác nhau theo tenant hoặc domain, phải xây bảng ánh xạ được kiểm soát, xác nhận hostname cho phép và kiểm thử mọi trường hợp, thay vì sao chép `$http_host` tùy ý.

## 5. Chọn HTTP status: 301, 302, 307 và 308

Các mã redirect đều yêu cầu client tham chiếu `Location`, nhưng khác nhau ở tính chất lâu dài và cách bảo toàn phương thức request.

| Mã | Ý nghĩa | Phương thức/body khi redirect | Thường dùng |
|---|---|---|---|
| **301 Moved Permanently** | Chuyển vĩnh viễn | Trong thực tế, một số client đổi `POST` thành `GET` | Chuyển canonical host cho các URL truy cập bằng GET/HEAD |
| **302 Found** | Chuyển tạm thời | Một số client đổi `POST` thành `GET` | Thử nghiệm hoặc thay đổi chưa cố định |
| **307 Temporary Redirect** | Chuyển tạm thời | Giữ phương thức và request body theo ngữ nghĩa tiêu chuẩn | Chuyển tạm thời endpoint có POST/PUT |
| **308 Permanent Redirect** | Chuyển vĩnh viễn | Giữ phương thức và request body theo ngữ nghĩa tiêu chuẩn | Chuyển vĩnh viễn endpoint cần giữ method, client tương thích |

Đổi `301` thành `308` trong cấu hình:

~~~nginx
return 308 https://example.com$request_uri;
~~~

Điều này hữu ích nếu URL có API nhận `POST`/`PUT` và cần giữ method/body. Tuy nhiên, phải thử bằng client thật, kiểm tra khả năng phát lại body và chính sách redirect của thư viện HTTP: **client có thể không tự theo redirect**, nhất là với request nhạy cảm, streaming hoặc có xác thực.

Nginx có thể phát phản hồi 308 ở các phiên bản phổ biến hiện đại. Khi dùng bản Nginx rất cũ, cần kiểm tra cách phiên bản đó xử lý mã redirect trong `return`.

Về thực hành:

- Website thông thường chuyển host vĩnh viễn: **301** là lựa chọn phổ biến.
- API cần bảo toàn phương thức khi chuyển vĩnh viễn: cân nhắc **308**, đồng thời kiểm tra client và thỏa thuận API.
- Thời gian thử nghiệm hoặc migration chưa quyết định: dùng **302/307**, sau đó chuyển sang permanent khi đã xác minh.

Redirect 301/308 có thể được trình duyệt và cache ghi nhớ lâu, làm thử nghiệm sau thay đổi khó quan sát. Dùng `curl`, cửa sổ/profile thử nghiệm riêng và kiểm tra header cache khi cần. Đừng đẩy redirect vĩnh viễn cho toàn bộ traffic trước khi xác nhận host đích, TLS và lộ trình rollback.

## 6. Trường hợp doanh nghiệp chọn www làm tên miền chính

Nếu yêu cầu là `https://www.example.com`, đảo cấu hình: tên miền gốc và các alias phải redirect về `www.example.com`, còn virtual host chính phải xử lý trên `www.example.com`.

Ví dụ rút gọn chỉ cho hai host `example.com` và `www.example.com`, đặt các khối trong một `http` đã tồn tại:

~~~nginx
server {
    listen 80;
    server_name example.com www.example.com;
    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name example.com;
    ssl_certificate     /etc/nginx/tls/example/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/example/privkey.pem;

    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name www.example.com;
    ssl_certificate     /etc/nginx/tls/example/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/example/privkey.pem;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Ở đây `app_backend` phải được khai báo trong `http` ở phần khác của cấu hình. Chứng chỉ HTTPS cần bao phủ **cả** `example.com` và `www.example.com`. Đừng đặt `return` chuyển hướng ngược lại trong virtual host chính: nếu `example.com` redirect sang `www.example.com` mà `www.example.com` redirect về `example.com`, trình duyệt sẽ mắc vòng lặp.

**Tên miền gốc hay www tốt hơn?** Không có đáp án chung cho mọi hệ thống. Cần xét lịch sử liên kết, SEO/migration, chính sách cookie, CDN, DNS apex, CDN cache và thiết kế đa dịch vụ. Quan trọng nhất là có **một canonical host rõ ràng** và tất cả các tên miền phụ được sở hữu, duy trì và thử nghiệm.

## 7. Tên miền thay thế có thể cần quy tắc đặc biệt

Không phải lúc nào redirect toàn bộ path cũng đúng. Ba tình huống:

### 7.1. Tên miền cũ có cấu trúc đường dẫn tương đương

Nếu `old-example.net/docs/intro` cần sang `example.com/docs/intro`, redirect giữ `$request_uri` phù hợp:

~~~nginx
server {
    listen 80;
    server_name old-example.net;
    return 301 https://example.com$request_uri;
}
~~~

Nếu nguồn là HTTPS, bổ sung virtual host 443 có **chứng chỉ hợp lệ cho `old-example.net`**. Phải cập nhật DNS để request tới đúng nơi xử lý chuyển hướng.

### 7.2. Tên miền cũ có route đã đổi

Ví dụ `old-example.net/v1/help` nay là `example.com/support`:

~~~nginx
server {
    listen 80;
    server_name old-example.net;

    location = /v1/help {
        return 301 https://example.com/support;
    }

    location / {
        return 301 https://example.com$request_uri;
    }
}
~~~

Khối exact `location = /v1/help` xử lý đường dẫn chính xác `/v1/help`; route còn lại giữ path/query. Nếu muốn giữ tham số query của tuyến đã đổi, có thể thêm logic riêng phù hợp với chính sách ứng dụng. Không nên giả định đường dẫn cũ và mới trùng nhau khi đã đổi cấu trúc site.

### 7.3. Tên miền thay thế chỉ dành cho một chiến dịch

Nếu `campaign.example.net` phục vụ landing page riêng, redirect toàn bộ về homepage của host chính có thể làm mất mục đích truy cập. Đặt quyết định domain theo sản phẩm: cân nhắc dẫn tới một landing URL cố định, dùng 302/307 khi còn tạm thời, hoặc để chạy `server` riêng với chứng chỉ đúng. Không chuyển toàn bộ tên miền về homepage chỉ vì có cùng chủ sở hữu.

**Lưu ý:** Các khối trong mục 7 minh họa **phương án thay thế**, không dùng đồng thời với ví dụ đầy đủ ở mục 4 khi trùng `listen`/`server_name`. Chỉ lựa chọn và ghép các phần cần thiết vào hệ thống thực tế.

## 8. Phối hợp với reverse proxy, TLS termination và CDN

### 8.1. Khi Nginx trực tiếp kết thúc TLS

Sơ đồ:

~~~text
Browser ── HTTPS ──> Nginx (:443) ── HTTP hoặc HTTPS ──> Backend
                         │
                         └─ Redirect alias -> canonical trước khi proxy
~~~

Nginx nhận biết request từ client là HTTPS qua `$scheme` ở listener 443 và có thể truyền `X-Forwarded-Proto: https` cho backend. Backend nên biết canonical public origin để không tạo redirect ngược.

Khi app cũng có quy tắc ép HTTPS hoặc ép www, cần thống nhất nguồn chịu trách nhiệm. Thường nên định nghĩa canonical redirect ở lớp edge/proxy và cấu hình ứng dụng tạo link theo public origin. Nếu hai bên mỗi bên chuyển về một hostname khác nhau, vòng lặp sẽ xảy ra.

### 8.2. Khi CDN/load balancer kết thúc TLS trước Nginx

Sơ đồ khác:

~~~text
Browser --HTTPS--> CDN / Load Balancer --HTTP--> Nginx --HTTP--> Backend
                         │                      │
                    TLS đã kết thúc        $scheme = http
~~~

Nếu Nginx chỉ nhận HTTP nội bộ sau edge, một quy tắc `return 301 https://example.com$request_uri;` **vô điều kiện trên mọi request** có thể tạo vòng lặp: browser gửi HTTPS tới CDN → CDN chuyển HTTP tới Nginx → Nginx luôn yêu cầu HTTPS → browser lặp lại.

Các cách thiết kế hợp lý:

- Thực hiện redirect host/HTTPS ngay tại **edge/CDN** và để Nginx nội bộ chỉ xử lý request chuẩn.
- Hoặc cấu hình Nginx nội bộ nhận thông tin giao thức gốc **từ một proxy thực sự được tin cậy**, xây chính sách theo kiến trúc cụ thể. Không được coi mọi header `X-Forwarded-Proto` do client bất kỳ gửi là đáng tin cậy.
- Nếu edge hỗ trợ origin HTTPS, cấu hình đường đi TLS từ edge đến origin để giảm nhầm lẫn; vẫn phải tránh chính sách redirect ở các lớp xung đột.

Đặc biệt, sử dụng `return 301 https://$host$request_uri;` tại Nginx nội bộ để “sửa HTTPS” cũng không giải quyết chuyện loop và còn bỏ qua canonical host. Hãy vẽ đường đi thực tế của request trước khi chọn vị trí đặt redirect.

### 8.3. HSTS có vai trò khác 301

`Strict-Transport-Security` (HSTS) là header yêu cầu trình duyệt đủ điều kiện ưu tiên HTTPS đối với hostname và có thể với subdomain theo chính sách. HSTS **không thay thế redirect đổi host** từ `www.example.com` sang `example.com`, cũng không cấp chứng chỉ hợp lệ cho các host nguồn.

Có thể cân nhắc HSTS sau khi HTTPS hoạt động ổn định, nhưng tránh bật `includeSubDomains` hoặc `preload` khi chưa đánh giá tất cả subdomain vì chính sách có thể ảnh hưởng lâu dài tới những dịch vụ chưa hỗ trợ HTTPS. Trong ví dụ này, HSTS không được tự bật để tập trung vào cơ chế canonical redirect.

## 9. Kiểm tra cấu hình và phản hồi chuyển hướng

### 9.1. Kiểm tra cấu hình trước khi reload

Trên máy Nginx:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` kiểm tra cú pháp và một số bước khởi tạo/tệp tham chiếu, gồm khả năng đọc chứng chỉ theo cấu hình.
- `nginx -T` kiểm tra và in cây tệp cấu hình đã đọc, giúp tìm duplicate `server_name`, `listen`, thiếu `include` và các rule redirect chồng nhau.

Cả hai không chứng minh DNS, backend, TLS hostname validation hay redirect chain hoạt động đúng. Chỉ reload sau khi kiểm tra cấu hình đạt và thay đổi đã được rà soát:

~~~bash
sudo systemctl reload nginx
~~~

Lệnh reload trên áp dụng khi Nginx được quản lý bằng systemd với service tên `nginx`. Môi trường container hoặc supervisor khác dùng cơ chế riêng; kiểm tra status và error log sau reload.

### 9.2. Dùng curl kiểm tra status và header Location

Không dùng `-L` ở bước đầu để nhìn thấy **lượt redirect đầu**:

~~~bash
curl -I http://www.example.com/about?lang=vi
curl -I https://www.example.com/about?lang=vi
curl -I https://example.net/about?lang=vi
curl -I https://example.com/about?lang=vi
~~~

Với quy tắc đã mô tả, ba lệnh đầu dự kiến trả mã 301 và `Location: https://example.com/about?lang=vi`. Lệnh thứ tư dự kiến đi tới virtual host chính và có status do ứng dụng hoặc web server trả, không có redirect canonical bất ngờ.

`curl -I` gửi phương thức HEAD; nếu ứng dụng có hành vi HEAD khác GET, dùng lệnh sau để gửi GET nhưng chỉ in response header:

~~~bash
curl -sS -D - -o /dev/null 'https://www.example.com/about?lang=vi'
~~~

Để quan sát cả chuỗi redirect, dùng `-L` và giới hạn số bước:

~~~bash
curl -IL --max-redirs 5 'http://www.example.com/about?lang=vi'
~~~

Nếu xuất hiện nhiều `Location` nối tiếp, tìm nguyên nhân redirect thừa; nếu vượt giới hạn, kiểm tra vòng lặp giữa proxy và app/edge.

### 9.3. Thử hostname khi DNS chưa trỏ về máy mới

Dùng `--resolve` để gửi tới một IP thử nghiệm nhưng vẫn giữ hostname trong URL và SNI phù hợp:

~~~bash
curl -I --resolve www.example.com:443:203.0.113.10 \
  'https://www.example.com/about?lang=vi'
~~~

`203.0.113.10` là địa chỉ dành cho ví dụ, **phải thay** bằng IP máy kiểm thử thật. Lệnh này không tắt xác thực chứng chỉ; máy Nginx thử nghiệm phải cung cấp chứng chỉ có tên `www.example.com` hợp lệ với client. Với HTTP:

~~~bash
curl -I --resolve example.net:80:203.0.113.10 \
  'http://example.net/about?lang=vi'
~~~

Nếu không có certificate hợp lệ cho môi trường thử nghiệm, có thể kiểm tra cấu hình bằng `nginx -t` và dựng môi trường có CA tin cậy riêng. Tránh dùng `-k` như bằng chứng HTTPS production đã đúng, vì nó bỏ qua xác thực chứng chỉ.

### 9.4. Kiểm tra cả IPv4, IPv6 và browser

Nếu domain có `A` và `AAAA`, thử qua hai đường:

~~~bash
curl -4 -I 'https://www.example.com/about'
curl -6 -I 'https://www.example.com/about'
~~~

`curl -6` có thể thất bại nếu môi trường client không có IPv6; phân biệt tình huống đó với lỗi của DNS hoặc listener. Trình duyệt còn có cache 301, HSTS, cookie và service worker, nên kết quả quan sát có thể khác curl. Kiểm tra với profile thử nghiệm mới và xem network waterfall khi cần.

### 9.5. Ghi log để truy vết host nguồn

Có thể định nghĩa log format để thấy request tới host nào và status/Location trả về:

~~~nginx
http {
    log_format redirect_audit
        '$remote_addr host="$host" request="$request" '
        'status=$status location="$sent_http_location"';

    access_log /var/log/nginx/redirect-audit.log redirect_audit;

    # Các server được cấu hình tại đây hoặc include từ tệp khác.
}
~~~

Đây là **ví dụ về cấu trúc** cần ghép vào `http` hiện có, không đặt thêm một `http` lồng trong `http`. Các request 301 có thể xuất hiện với `status=301`, host nguồn và URL `Location`. Tránh ghi dữ liệu nhạy cảm trong query vào log nếu không cần; cần có chính sách bảo vệ và lưu trữ log thích hợp.

Khi số lượng alias lớn, có thể dùng thêm thống kê theo host, 3xx rate, 4xx/5xx, lỗi chứng chỉ, cache status và kết nối upstream để phát hiện cấu hình sai.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách chẩn đoán |
|---|---|---|
| `www` không redirect nhưng apex có | DNS/AAAA của www sai, `server_name` thiếu, config chưa reload | `dig`/`nslookup`, `nginx -T`, `curl --resolve` |
| HTTPS host phụ báo lỗi certificate | Certificate không có SAN cho host nguồn, chain sai, SNI chọn nhầm site | `curl -v`, xem chứng chỉ theo SNI, kiểm tra đường `ssl_certificate` |
| Trang báo “too many redirects” | Edge và origin ép HTTPS trái chiều, hoặc app đổi www ↔ apex | Theo dõi từng `Location` bằng `curl -IL`, xem sơ đồ proxy |
| URL path hoặc query bị mất | Redirect về `/` hoặc dùng `$uri` không kèm query | Kiểm tra rule `return`; thử path/query cụ thể |
| Một host alias bị proxy thẳng vào backend | `server_name` không khớp, listener default khác | Kiểm tra `listen`, `server_name` và khối default |
| Đăng nhập bị mất sau redirect | Cookie domain/path, SameSite/Secure, public origin hoặc OAuth callback không đồng nhất | Kiểm tra DevTools và cấu hình ứng dụng, callback URL |
| Redirect 301 vẫn còn dù đã sửa rule | Browser/proxy/CDN cache hoặc HSTS | Thử curl, cache mới, kiểm tra header/cấu hình edge |
| API POST đổi thành GET | Client xử lý 301/302 theo cách chuyển method | Cân nhắc 307/308 và thử thư viện client |
| Chỉ chạy đúng trên IPv4 | `AAAA` còn trỏ đến server cũ hoặc listener thiếu IPv6 | Kiểm tra DNS IPv6 và lệnh `curl -6` |
| Redirect về host không mong muốn | Dùng `$host`/`$http_host` từ request hoặc default host rộng | Khóa URL đích và giới hạn hostname chấp nhận |

### 10.1. Một vòng lặp cụ thể

Cấu hình Nginx A:

~~~nginx
server {
    listen 443 ssl;
    server_name example.com;
    # Các chỉ thị ssl_certificate cần khai báo tương ứng.
    return 301 https://www.example.com$request_uri;
}
~~~

Cấu hình Nginx B:

~~~nginx
server {
    listen 443 ssl;
    server_name www.example.com;
    # Các chỉ thị ssl_certificate cần khai báo tương ứng.
    return 301 https://example.com$request_uri;
}
~~~

Hai khối trên thể hiện lỗi logic (đã lược bỏ khai báo certificate để tập trung vào redirect). Khi cả hai được triển khai với chứng chỉ hợp lệ, trình duyệt bị chuyển qua lại mãi. `nginx -t` có thể báo cấu hình hợp lệ nếu các chỉ thị TLS được cung cấp đầy đủ; lỗi cần được phát hiện bằng **kiểm tra chuỗi redirect**.

### 10.2. Những lỗi không thể xử lý chỉ bằng 301

301 chỉ có hiệu lực sau khi client kết nối tới một HTTP endpoint. Những tình huống sau phải xử lý ở tầng khác:

- DNS không phân giải được hoặc domain đã hết hạn.
- TLS handshake/certificate validation thất bại ở host HTTPS nguồn.
- CDN/router không chuyển request tới Nginx đang chứa rule.
- Firewall chặn cổng 80/443 hoặc server không lắng nghe địa chỉ/cổng cần thiết.
- CNAME/AAAA trỏ đến endpoint khác, dù A record của cùng tên đúng.

Hãy kiểm tra theo đường đi **DNS → mạng → TLS → lựa chọn virtual host → HTTP redirect → site đích**.

## 11. Tác động tới ứng dụng và các chức năng reverse proxy

### 11.1. Cookies, session và OAuth/OIDC

Cookie gắn với `www.example.com` có thể không được gửi tới `example.com` do thuộc tính Domain, Path hoặc chính sách trình duyệt. Nếu muốn chuyển hẳn sang host chính, thiết kế lại cookie/session nhất quán; không dùng redirect để giả định tự chuyển session.

Với OAuth/OIDC, callback URI thường phải được đăng ký chính xác. Nếu app trả về `https://www.example.com/callback` nhưng canonical redirect đưa sang `https://example.com/callback`, trạng thái phiên/cookie hoặc đối chiếu redirect URI có thể không khớp. Kiểm tra cả flow login/logout trên host cuối cùng.

### 11.2. Cache, SEO và URL tuyệt đối

Permanent redirects thường phù hợp cho việc di chuyển canonical domain lâu dài, nhưng chỉ redirect 301 **không tự giải quyết toàn bộ SEO**. Nên đồng bộ sitemap, liên kết nội bộ, thẻ canonical của HTML khi sử dụng, URL tuyệt đối do backend sinh và các tích hợp bên ngoài. Cân nhắc giữ tên miền cũ và chứng chỉ trong khoảng thời gian migration phù hợp.

Với cache/CDN, xác nhận cache key, chính sách cache cho phản hồi 301/308, TTL và khả năng purge khi cần rollback. Nếu cache giữ redirect cũ, việc sửa origin không đồng nghĩa người dùng thấy thay đổi ngay.

### 11.3. WebSocket, gRPC và API

Với ứng dụng HTTP thông thường, redirect `GET`/`HEAD` khá phổ biến. Nhưng nhiều client WebSocket, gRPC hoặc API **không theo redirect giống trình duyệt**. Một kết nối WebSocket bắt đầu bằng handshake, còn gRPC đòi hỏi giao thức và cách xử lý status cụ thể; không nên coi một response 301 là cơ chế chuẩn để định tuyến lại stream.

Ưu tiên cấu hình client WebSocket/gRPC trỏ **trực tiếp** tới hostname canonical và giao thức đúng, dùng TLS/SNI tương ứng. Với API có POST/PUT, kiểm tra phương thức, request body và chính sách theo redirect; cân nhắc 307/308 hoặc cập nhật endpoint client tại nguồn.

### 11.4. Logging, rate limit và access control

Redirect thường được xử lý nhanh ở khối `server`. Nếu cần giới hạn request hoặc policy truy cập trên host alias, phải xác định các chỉ thị thực sự có hiệu lực trong cấu hình, ngữ cảnh và thứ tự xử lý. Không mặc định rằng cấu hình `location /` ở host chính cũng áp dụng cho host alias, vì đó là **hai virtual host khác nhau**.

Phân tích access log của host redirect để thấy hostname nào vẫn được sử dụng. Điều này giúp quyết định bao lâu cần duy trì DNS/chứng chỉ cho tên miền thay thế.

## 12. Thực hành theo từng bước

### Bài tập 1 — Chọn URL chuẩn

Website đã quyết định dùng `https://www.example.com`. Liệt kê đích cho ba URL: `http://example.com/a?x=1`, `https://example.com/a?x=1` và `https://www.example.com/a?x=1`.

**Gợi ý đáp án:** hai URL đầu chuyển một lần tới `https://www.example.com/a?x=1`; URL thứ ba được xử lý trực tiếp bởi site chính. Chứng chỉ 443 phải bao phủ cả apex và www.

### Bài tập 2 — Tìm lỗi trong Location

Cấu hình:

~~~nginx
server {
    listen 80;
    server_name www.example.com;
    return 301 https://$host$uri;
}
~~~

Request tới `http://www.example.com/search?q=nginx`.

**Câu hỏi:** cấu hình sai mục tiêu canonical ở đâu? Query có được giữ không?

**Gợi ý:** `$host` giữ `www.example.com` nên không chuyển về apex; `$uri` không gồm query `?q=nginx`. Với canonical apex và giữ query, dùng `return 301 https://example.com$request_uri;`.

### Bài tập 3 — Giải thích lỗi HTTPS trên alias

Nhóm đã đặt DNS `example.net` về đúng Nginx và cấu hình:

~~~nginx
server {
    listen 80;
    server_name example.net;
    return 301 https://example.com$request_uri;
}
~~~

HTTP hoạt động, nhưng truy cập `https://example.net` báo chứng chỉ không hợp lệ.

**Gợi ý:** cần listener 443 phục vụ hostname nguồn với chứng chỉ phù hợp `example.net` (hoặc redirect được thực hiện tại edge có chứng chỉ tương ứng); HTTP 301 trên cổng 80 không có tác dụng cho TLS handshake trên 443.

### Bài tập 4 — Phát hiện vòng lặp với CDN

Browser gọi `https://example.com`, CDN kết thúc TLS và chuyển tiếp bằng HTTP tới Nginx. Nginx trả 301 `https://example.com$request_uri` cho mọi request đến cổng nội bộ.

**Câu hỏi:** vì sao redirect lặp? Nên đổi trách nhiệm của tầng nào?

**Gợi ý:** Nginx luôn nhìn thấy HTTP sau CDN, nên lặp lại 301 ngay cả khi browser đã dùng HTTPS. Nên thực hiện canonical redirect ở edge hoặc cấu hình backend nội bộ nhận request chuẩn mà không luôn ép redirect; các điều kiện dựa vào forwarded headers phải có ranh giới tin cậy rõ ràng.

### Bài tập 5 — Viết checklist kiểm thử

Sau khi đổi `www.example.com` sang `example.com`, hãy thiết kế bộ kiểm tra tối thiểu cho: HTTP apex, HTTP www, HTTPS www, HTTPS apex, HTTPS alias, đường dẫn/query, POST API, chứng chỉ nguồn, IPv6 và cache 301.

**Gợi ý:** kết hợp `nginx -t`, `nginx -T`, `curl -I`, `curl -IL`, `curl --resolve`, `curl -4/-6`, request GET/POST thật và log. Không dùng `-k` làm bằng chứng chứng chỉ hợp lệ.

## 13. Những điểm cần nhớ

- **Canonical host** là quyết định nhất quán của hệ thống; có thể chọn apex hoặc www. Mọi nguồn cần chuyển tới **một đích rõ ràng**, không đi lòng vòng qua nhiều host.
- **DNS không phải redirect**, và **HTTPS cần chứng chỉ hợp lệ ở hostname nguồn trước khi HTTP 301 có hiệu lực**.
- Dùng `return 301 https://example.com$request_uri;` cho website chuyển host vĩnh viễn khi muốn giữ path/query; cân nhắc 308 với API cần giữ method.
- Đích cố định thường an toàn và dễ kiểm soát hơn việc ghép URL bằng `$host` từ request.
- Khi TLS kết thúc ở CDN/load balancer, phải xác định lớp chịu trách nhiệm redirect và tránh ép HTTPS vô điều kiện ở origin HTTP.
- `nginx -t` chỉ kiểm tra cấu hình, còn `curl`/trình duyệt mới xác nhận redirect chain, TLS, trạng thái service và ứng dụng. Kiểm tra cả IPv4/IPv6 và môi trường có cache.
- Với WebSocket, gRPC, API, session và login, hãy ưu tiên cập nhật public URL của client và backend theo canonical host; không giả định mọi giao thức tự theo 301.

Một cấu hình virtual host tốt giúp người dùng đi tới một địa chỉ chính ổn định, đồng thời giữ khả năng truy cập các tên miền cũ trong giai đoạn chuyển đổi. Quy tắc chuyển hướng là một phần của thiết kế DNS, TLS, reverse proxy và vận hành ứng dụng, vì vậy phải thử nghiệm toàn bộ chuỗi từ kết nối đầu tiên tới backend.
