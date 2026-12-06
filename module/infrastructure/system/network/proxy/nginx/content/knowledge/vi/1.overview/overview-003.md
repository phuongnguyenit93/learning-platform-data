# Vị trí của Nginx trong luồng trình duyệt → proxy → ứng dụng → dữ liệu

Khi người dùng mở một website, trình duyệt thường không kết nối trực tiếp đến chương trình xử lý nghiệp vụ hay cơ sở dữ liệu. Trong nhiều hệ thống, **Nginx đứng ở rìa tầng HTTP**, nhận yêu cầu từ trình duyệt, lựa chọn cách xử lý và chuyển những yêu cầu cần thiết đến ứng dụng phía sau. Sau khi ứng dụng truy cập dữ liệu và tạo kết quả, phản hồi đi ngược lại qua Nginx để trở về trình duyệt.

Bài học đặt Nginx vào đúng vị trí trong kiến trúc đó, từ DNS, HTTPS, virtual host và location đến upstream, backend và kho dữ liệu. Đây là nền tảng để thực hành cấu hình Nginx làm **web server** và **reverse proxy**, trước khi đi sâu vào cân bằng tải, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi.

## 1. Bức tranh tổng thể

Xét một ứng dụng bán hàng có giao diện web, API quản lý đơn hàng, hai phiên bản ứng dụng đang chạy và một cơ sở dữ liệu. Một đường đi phổ biến của yêu cầu động là:

~~~mermaid
flowchart LR
    B["Trình duyệt<br/>Browser"] -->|"HTTPS: GET /api/orders/42"| N["Nginx<br/>Web server + Reverse proxy"]
    N -->|"HTTP/HTTPS nội bộ"| A1["Ứng dụng A<br/>API"]
    N -->|"HTTP/HTTPS nội bộ"| A2["Ứng dụng B<br/>API"]
    A1 -->|"Truy vấn dữ liệu"| D[("Cơ sở dữ liệu")]
    A2 -->|"Truy vấn dữ liệu"| D
    A1 -.->|"Đọc/ghi cache nếu có"| C[("Redis / cache")]
    A2 -.->|"Đọc/ghi cache nếu có"| C
    N -.->|"Tự trả nội dung tĩnh"| S["HTML, CSS, JS, ảnh"]
~~~

Các mũi tên biểu diễn luồng giao tiếp, không có nghĩa mỗi yêu cầu đều đi qua mọi thành phần. Một yêu cầu lấy ảnh có thể kết thúc ngay tại Nginx. Một yêu cầu lấy đơn hàng thường đi tới ứng dụng, rồi ứng dụng mới truy cập cơ sở dữ liệu. Trình duyệt không cần biết có bao nhiêu ứng dụng ở phía sau.

**Hai nhánh xử lý quan trọng:**

1. **Nội dung tĩnh:** Trình duyệt yêu cầu /assets/logo.svg; Nginx tìm tệp phù hợp và trả về trực tiếp, không cần gọi API.
2. **Nội dung động:** Trình duyệt yêu cầu /api/orders/42; Nginx chọn một upstream, chuyển yêu cầu đến ứng dụng; ứng dụng kiểm tra quyền, đọc dữ liệu và trả JSON để Nginx chuyển về trình duyệt.

Theo quy ước kiến trúc thông thường, **Nginx là điểm vào HTTP**, **ứng dụng sở hữu logic nghiệp vụ**, còn **cơ sở dữ liệu sở hữu việc lưu trữ và truy vấn dữ liệu**. Nginx có các mô-đun xử lý giao thức khác, nhưng không tự biến thành ứng dụng nghiệp vụ chỉ vì đứng trước ứng dụng.

## 2. Mỗi thành phần chịu trách nhiệm gì?

| Thành phần | Nhận thông tin gì? | Trách nhiệm chính | Không nên nhầm với |
| --- | --- | --- | --- |
| **Trình duyệt** | URL, HTML, JavaScript, dữ liệu JSON, cookie | Tạo yêu cầu HTTP(S), thực thi giao diện, hiển thị kết quả | Nơi thực thi SQL hoặc giữ bí mật truy cập DB |
| **DNS** | Tên miền, ví dụ shop.example.test | Phân giải tên miền thành địa chỉ đích | Reverse proxy; DNS không xử lý các đường dẫn /api/ |
| **Nginx** | Kết nối TCP/TLS, HTTP request, Host, path, header | Kết thúc TLS khi được cấu hình, chọn virtual host/location, phục vụ file tĩnh, proxy đến backend, ghi log và áp dụng chính sách ở tầng HTTP | Chương trình tính tiền, xác nhận đơn hàng hay lưu dữ liệu nghiệp vụ |
| **Ứng dụng/backend** | HTTP request đã được chuyển tiếp | Xác thực, phân quyền, kiểm tra dữ liệu, chạy logic, gọi dịch vụ và kho dữ liệu | Bộ định tuyến internet hoặc TLS endpoint công khai bắt buộc |
| **Cơ sở dữ liệu** | Truy vấn từ ứng dụng qua giao thức DB | Duy trì bản ghi, giao dịch, chỉ mục, tính nhất quán | Điểm nhận yêu cầu HTTP của người dùng |
| **Cache/dịch vụ phụ trợ** | Các lệnh từ ứng dụng, đôi khi từ Nginx nếu cấu hình | Giảm chi phí đọc/tính toán hoặc hỗ trợ phiên, hàng đợi, tác vụ | Bắt buộc phải hiện diện trong mọi request |

Phía trước Nginx đôi khi có **CDN, WAF hoặc load balancer**; khi đó các thành phần này nhận kết nối từ internet trước. Vị trí thực tế của Nginx phụ thuộc thiết kế triển khai, nhưng vai trò reverse proxy của nó trong luồng HTTP vẫn giống nhau. Một hệ thống nhỏ có thể chỉ có một Nginx và một backend; hệ thống lớn có thể có nhiều lớp proxy.

## 3. Theo dấu một yêu cầu từ đầu đến cuối

Giả sử người dùng truy cập **https://shop.example.test/api/orders/42**. Tên miền và IP sau đây chỉ dùng để minh họa; không phải dịch vụ đang hoạt động.

~~~text
Tên miền công khai: shop.example.test
IP công khai của điểm vào: 203.0.113.10
Nginx:               :443 (HTTPS)
Backend A:           10.0.1.11:8080
Backend B:           10.0.1.12:8080
Database:            10.0.2.15:5432
~~~

| Bước | Thành phần | Diễn biến |
| --- | --- | --- |
| 1 | Trình duyệt và DNS | Trình duyệt xác định địa chỉ đích của shop.example.test; có thể sử dụng bản ghi DNS đã lưu trong cache. |
| 2 | Trình duyệt và điểm vào | Thiết lập kết nối TCP và phiên TLS nếu dùng HTTPS qua TCP; xác minh chứng chỉ phù hợp tên miền. Với kết nối HTTP/2 đang mở, nhiều request có thể dùng chung một kết nối. |
| 3 | Nginx | Nhận request như GET /api/orders/42, đọc Host, URI, phương thức và header; lựa chọn server block rồi location phù hợp. |
| 4 | Nginx → backend | Chọn một máy chủ thuộc nhóm upstream, xây dựng request chuyển tiếp, bổ sung các header theo cấu hình và gửi đến backend. |
| 5 | Backend → dữ liệu | Ứng dụng kiểm tra danh tính/quyền truy cập, thực thi nghiệp vụ và truy vấn DB hoặc cache khi cần. |
| 6 | Backend → Nginx | Ứng dụng tạo HTTP response, chẳng hạn 200 và JSON, hoặc 404/403 nếu yêu cầu không hợp lệ theo logic nghiệp vụ. |
| 7 | Nginx → trình duyệt | Nginx nhận phản hồi upstream, có thể ghi log, đệm hoặc áp dụng chính sách; sau đó gửi status, header và body về client. |
| 8 | Trình duyệt | JavaScript xử lý JSON, cập nhật giao diện; một thao tác tiếp theo có thể phát sinh request mới. |

Ví dụ request và response ở mức HTTP:

~~~http
GET /api/orders/42 HTTP/1.1
Host: shop.example.test
Accept: application/json
Cookie: session=...
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":42,"status":"shipped"}
~~~

Đây là minh họa nội dung HTTP ở tầng ứng dụng; trên internet, khi dùng HTTPS, dữ liệu HTTP được mã hóa trong phiên TLS. Backend có thể dùng HTTP/1.1 dù trình duyệt kết nối bằng HTTP/2; Nginx có thể giao tiếp bằng giao thức khác trên từng chặng.

Điểm cần nắm: **Nginx không tự tạo bản ghi đơn hàng**. Khi request cần dữ liệu, ứng dụng quyết định truy vấn nào được thực hiện, quyền truy cập ra sao và phản hồi mang ý nghĩa gì. Nginx chủ yếu kiểm soát việc *request đến đúng dịch vụ* và *response trở về đúng client*.

## 4. Nginx quyết định chuyển request đi đâu?

Ở tầng HTTP, ba khái niệm phối hợp:

- **server block (virtual host):** Nhóm cấu hình dành cho một địa chỉ cổng và tên miền. Ví dụ shop.example.test và admin.example.test có thể được xử lý khác nhau dù cùng dùng một Nginx.
- **location:** Xác định cách xử lý URI trong server block, như /assets/ cho tệp tĩnh và /api/ cho API.
- **upstream:** Tên của một nhóm backend. Nginx có thể phân phối các request đến nhiều máy chủ, mặc định thường dùng round-robin nếu không cấu hình thuật toán khác.

Mô hình định tuyến cho ví dụ:

~~~mermaid
flowchart TD
    R["Request đến Nginx"] --> H{"Host ứng với virtual host nào?"}
    H -->|"shop.example.test"| P{"URI yêu cầu?"}
    H -->|"Tên miền khác"| V["server block tương ứng<br/>hoặc virtual host mặc định"]
    P -->|"/assets/..."| F["Đọc file tĩnh"]
    P -->|"/api/..."| U["proxy_pass tới api_backend"]
    P -->|"Các đường dẫn khác"| W["Trả giao diện web / index.html"]
    U --> A["Ứng dụng xử lý nghiệp vụ"]
    A --> D[("DB / cache khi cần")]
~~~

Nginx có quy tắc ưu tiên location chi tiết hơn phép so khớp chuỗi đơn thuần: location chính xác (=), prefix (kể cả ^~) và biểu thức chính quy có thứ tự xét riêng. Trong ví dụ dưới đây, các prefix /api/ và /assets/ đủ để phân biệt các nhánh cơ bản.

### Cấu hình mẫu có thể đọc theo từng bước

Đoạn sau minh họa cấu trúc thường gặp. Nó giả định DNS, chứng chỉ, thư mục giao diện và địa chỉ backend đã được chuẩn bị. Các tên miền, IP và đường dẫn chứng chỉ phải được thay theo môi trường thực tế.

~~~nginx
# Trong ngữ cảnh http { ... }
upstream api_backend {
    server 10.0.1.11:8080 max_fails=3 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=3 fail_timeout=10s;
    keepalive 32;
}

# Đưa người dùng từ HTTP sang HTTPS.
server {
    listen 80;
    server_name shop.example.test;
    return 301 https://$host$request_uri;
}

# Điểm vào HTTPS.
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/certs/shop.crt;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    root /srv/shop-ui;
    index index.html;

    # Hữu ích khi đối chiếu log ở Nginx với backend.
    add_header X-Request-ID $request_id always;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        proxy_pass http://api_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

**Đọc cấu hình theo luồng:**

1. Request tới cổng 80 được chuyển hướng sang HTTPS; request HTTPS tới shop.example.test được xử lý bởi server block ở cổng 443.
2. **/assets/logo.svg:** Nginx tìm /srv/shop-ui/assets/logo.svg và trả về nếu tồn tại, nếu không thì trả 404.
3. **/api/orders/42:** Nginx chuyển request đến một thành viên của api_backend; backend nhận đường dẫn /api/orders/42 và tự xử lý.
4. **/orders:** Nginx có thể trả /srv/shop-ui/index.html để JavaScript router phía trình duyệt xử lý đường dẫn giao diện.

Các chỉ thị timeout trong ví dụ giới hạn các lần chờ kết nối, gửi request và đọc response ở phía upstream; chúng **không phải** giới hạn tổng thời gian hoàn thành nghiệp vụ một cách tuyệt đối. Hành vi retry, buffering và thời gian chờ trên client còn phụ thuộc cấu hình khác.

### Một dấu gạch chéo làm thay đổi đường dẫn

Với prefix location /api/, hai cấu hình sau **không tương đương**:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
# /api/orders/42 -> backend nhận /api/orders/42

location /api/ {
    proxy_pass http://api_backend/;
}
# /api/orders/42 -> backend nhận /orders/42
~~~

Trong trường hợp prefix location cơ bản này, khi proxy_pass có phần URI là **/**, Nginx thay prefix location đã khớp bằng phần URI đó. Nếu backend được lập trình để nhận /api/orders/42, vô tình thêm dấu / ở cuối proxy_pass có thể làm API trả 404. Đây là lỗi cấu hình rất thường gặp. Quy tắc thay URI có thêm ngoại lệ đối với regex location, biến và rewrite; cần xét riêng khi dùng các dạng đó.

## 5. Vì sao có upstream và nhiều backend?

Một backend đơn lẻ đủ cho môi trường thử nghiệm, nhưng thực tế thường chạy nhiều bản sao của cùng ứng dụng. **upstream** cho Nginx một tên logic để gửi request đến nhóm máy chủ này.

~~~text
Trình duyệt --HTTPS--> Nginx --HTTP--> app A :8080
                           |
                           +--HTTP--> app B :8080
~~~

Lợi ích gồm phân phối tải, có khả năng tiếp tục phục vụ nếu một bản sao gặp lỗi và tăng số bản sao ứng dụng khi cần. Tuy nhiên, **Nginx không tự bảo đảm hệ thống có độ sẵn sàng cao**: nếu chỉ có một Nginx, Nginx vẫn có thể là điểm lỗi đơn; nếu cả hai backend phụ thuộc một DB duy nhất, DB cũng là điểm lỗi.

Nginx bản thông dụng hỗ trợ kiểm tra lỗi upstream theo các lần giao tiếp thực tế (passive failure detection) qua các tham số như max_fails và fail_timeout trong ví dụ; cơ chế health check chủ động có điều kiện theo phiên bản/sản phẩm và cấu hình. Đừng mặc định rằng khai báo hai server sẽ tự có cơ chế kiểm tra sức khỏe nghiệp vụ tại /health.

Nếu ứng dụng giữ trạng thái đăng nhập hoặc giỏ hàng trong bộ nhớ riêng của từng instance, việc chuyển request giữa A và B có thể gây sai lệch. Thực tế cần cân nhắc cookie phiên được ký hoặc kho session dùng chung, tính nhất quán dữ liệu và việc thiết kế backend ít phụ thuộc trạng thái cục bộ. Cân bằng tải không thay thế việc thiết kế ứng dụng đúng.

## 6. Ranh giới TLS, mạng và niềm tin

Khi trình duyệt dùng **https://**, nó thiết lập kết nối bảo mật tới **điểm kết thúc TLS mà nó thực sự truy cập**. Trong kiến trúc mẫu, điểm đó là Nginx:

~~~text
Browser == HTTPS/TLS ==> Nginx -- HTTP nội bộ --> Backend -- giao thức DB --> Database
~~~

Nginx giải mã request để định tuyến ở tầng HTTP, sau đó mở kết nối khác tới backend. Nếu nội bộ cần mã hóa, có thể cấu hình HTTPS từ Nginx đến backend; nếu có CDN hoặc load balancer phía trước, TLS có thể kết thúc hoặc được thiết lập lại ở một hoặc nhiều lớp. **HTTPS giữa browser và Nginx không tự động mã hóa đường truyền Nginx → backend hay backend → DB.**

Các header khi làm reverse proxy mang nhiều ngữ cảnh:

| Header | Dùng để làm gì? | Điểm cần lưu ý |
| --- | --- | --- |
| **Host** | Backend biết tên miền mà client đang truy cập | Cần chuyển tiếp đúng nếu backend định tuyến theo tên miền |
| **X-Forwarded-For** | Mang thông tin chuỗi địa chỉ IP qua các proxy | Client có thể tự gửi giá trị giả; backend chỉ được tin các proxy đã cấu hình tin cậy |
| **X-Real-IP** | Thường ghi lại IP client hoặc IP do tầng proxy đáng tin cậy xác định | Nếu phía trước còn CDN/LB, $remote_addr mặc định có thể là IP của tầng đó |
| **X-Forwarded-Proto** | Cho backend biết scheme mà proxy nhìn thấy, thường http/https | Nếu TLS kết thúc ở tầng trước Nginx thì $scheme tại Nginx có thể là http |
| **X-Request-ID** | Ghép log của cùng một request giữa các tầng | Cần thống nhất quy tắc tạo và chuyển tiếp ID trong toàn chuỗi |

**Ranh giới tin cậy rất quan trọng:** ví dụ dùng $proxy_add_x_forwarded_for để thêm IP của peer vào chuỗi, nhưng chuỗi có thể chứa các giá trị do client tự cung cấp. Ứng dụng không được coi toàn bộ chuỗi là bằng chứng danh tính. Nếu Nginx đứng sau một proxy tin cậy, cần xác định rõ những IP proxy nào được tin và cấu hình xử lý địa chỉ client cho phù hợp. Tương tự, backend không nên nhận truy cập trực tiếp từ internet nếu thiết kế chỉ cho phép đi qua điểm kiểm soát Nginx.

Tại mỗi lớp, trách nhiệm bảo mật khác nhau: Nginx thường xử lý TLS, giới hạn kích thước request, giới hạn tốc độ và chính sách truy cập ở biên; backend xử lý xác thực, phân quyền theo tài nguyên, kiểm tra dữ liệu đầu vào; DB thực thi quyền truy cập dữ liệu và giao dịch. Không nên coi việc request đã đi qua Nginx là bằng chứng người dùng có quyền xem đơn hàng.

## 7. Những luồng có hình dáng khác nhau

Không phải mọi request từ trình duyệt đều là một HTTP request ngắn trả JSON. Định vị Nginx đúng trong các trường hợp khác giúp tránh nhầm lẫn khi mở rộng hệ thống.

| Trường hợp | Nginx làm gì? | Dòng dữ liệu tiếp theo |
| --- | --- | --- |
| **Web tĩnh/SPA** | Phục vụ HTML, JS, CSS, ảnh hoặc chuyển về index.html | Trình duyệt tải mã giao diện; JavaScript có thể gọi API riêng |
| **API REST/HTTP** | Proxy request theo host/path, chọn upstream | Backend chạy nghiệp vụ và gọi DB/cache |
| **HTTP cache tại proxy** | Nếu bật và cấu hình đúng, có thể trả phản hồi đã lưu mà chưa gọi backend | Cần kiểm soát cache key, TTL và dữ liệu riêng tư; mặc định không tự cache mọi API |
| **WebSocket** | Xử lý HTTP Upgrade và duy trì đường chuyển tiếp hai chiều khi được cấu hình | Client và backend trao đổi trên kết nối lâu dài; timeout cần phù hợp |
| **gRPC** | Dùng cơ chế proxy gRPC, chẳng hạn grpc_pass, với yêu cầu giao thức HTTP/2 phù hợp | Backend gRPC nhận RPC; không thay thế bằng proxy_pass HTTP thường một cách tùy ý |
| **Upload/download lớn** | Có thể điều tiết hoặc đệm dữ liệu request/response theo cấu hình | Cần cân nhắc client_max_body_size, buffering và timeout |

Ví dụ với WebSocket, chỉ chuyển tiếp HTTP thông thường mà thiếu header Upgrade/Connection phù hợp có thể khiến handshake thất bại. Khi đưa WebSocket vào hệ thống, phải thiết kế location riêng và kiểm tra kết nối sống dài. Với gRPC, phải xét hỗ trợ HTTP/2 và dùng chỉ thị dành cho gRPC. Những kỹ thuật này bổ sung cho đường đi tổng quát **client → Nginx → dịch vụ** chứ không thay thế vị trí của các lớp.

**Cache tại Nginx** cũng khác với cache trong backend. Cache ở reverse proxy lưu HTTP response theo quy tắc HTTP và cấu hình Nginx; Redis do ứng dụng dùng thường lưu các đối tượng, phiên hoặc kết quả truy vấn. Một response chứa thông tin đơn hàng cá nhân không được đưa vào cache chia sẻ nếu chưa có chính sách khóa cache và kiểm soát dữ liệu an toàn.

## 8. Lỗi xuất hiện ở lớp nào?

Khi người dùng nói “website không hoạt động”, cần xác định request đã đi được đến đâu. Mã trạng thái HTTP giúp khoanh vùng nhưng **không đủ để kết luận lỗi thuộc lớp nào**: cả Nginx lẫn backend đều có thể tạo mã 404 hoặc 503.

| Hiện tượng | Khả năng cần kiểm tra | Nơi quan sát trước |
| --- | --- | --- |
| Không phân giải được tên miền | Sai bản ghi DNS, DNS cache, tên miền không tồn tại | DNS và cấu hình tên miền |
| Lỗi chứng chỉ hoặc TLS handshake | Chứng chỉ sai tên miền/hết hạn, cấu hình TLS hoặc tầng TLS phía trước | Chứng chỉ, server block và TLS endpoint |
| **301/302** bất ngờ hoặc redirect loop | Sai chuyển hướng HTTP/HTTPS, backend nhận sai scheme, nhiều lớp proxy cùng redirect | Location/server block, X-Forwarded-Proto và ứng dụng |
| **404** | Nginx không tìm thấy file/location mong đợi, hoặc backend không có route/tài nguyên | Access log, upstream_status, URL backend nhận |
| **502 Bad Gateway** | Nginx không kết nối được upstream, bị từ chối kết nối hoặc nhận phản hồi upstream không hợp lệ | Error log Nginx, cổng backend, tiến trình ứng dụng |
| **504 Gateway Timeout** | Nginx đã chờ upstream quá hạn tương ứng | Timeout, latency backend, DB và network |
| **413 Request Entity Too Large** | Body vượt giới hạn Nginx hoặc một proxy phía trước | client_max_body_size và giới hạn upload |
| **429/503 khi tăng lưu lượng** | Rate limit, quá tải hoặc dịch vụ chủ động từ chối; mã cụ thể phụ thuộc cấu hình | Access log, cấu hình limit và tình trạng backend |
| **499 trong access log Nginx** | Client đóng kết nối trước khi Nginx hoàn tất response | Thời gian xử lý, client timeout và log từng tầng |

Ví dụ: request /api/orders/42 trả 404. Đừng vội sửa dữ liệu trong DB. Trước tiên cần hỏi request có được định tuyến vào location /api/ hay bị đưa vào /index.html; Nginx đã chuyển URI /api/orders/42 hay biến thành /orders/42; và 404 xuất hiện do Nginx tự tạo hay do backend trả về.

Ngược lại, khi Nginx ghi “connect() failed (111: Connection refused) while connecting to upstream”, vấn đề nằm ở giao tiếp từ Nginx tới backend: dịch vụ có thể chưa chạy, nghe sai cổng, chỉ bind vào localhost hoặc bị chính sách mạng chặn. Một mã 502 lúc này không đồng nghĩa DB hỏng.

## 9. Quan sát và chẩn đoán theo thứ tự đường đi

Nginx có hai nguồn log cơ bản:

- **Access log** cho biết request nào đến, status, thời gian, địa chỉ upstream và trạng thái upstream nếu được cấu hình ghi các trường này.
- **Error log** ghi sự cố lúc Nginx xử lý request, kết nối hoặc giao tiếp với upstream; cần đối chiếu mốc thời gian và request liên quan.

Có thể khai báo định dạng log trong ngữ cảnh http như sau:

~~~nginx
log_format edge '$remote_addr "$request" status=$status '
                'request_time=$request_time '
                'upstream_addr=$upstream_addr '
                'upstream_status=$upstream_status '
                'upstream_time=$upstream_response_time '
                'request_id=$request_id';

access_log /var/log/nginx/access.log edge;
~~~

Các biến thời gian tính bằng giây. **$request_time** đo toàn bộ thời gian xử lý request tại Nginx; **$upstream_response_time** đo thời gian gắn với giao tiếp upstream. Một request phục vụ file tĩnh thường không có upstream_addr. Trong các trường hợp retry hoặc nhiều upstream, các trường upstream có thể chứa nhiều giá trị. Không suy diễn độ trễ DB chỉ từ request_time.

Một quy trình kiểm tra thực tế:

1. **Xác minh từ phía client:** tên miền có phân giải đúng không, HTTPS có hợp lệ không, status và response header/body là gì?
2. **Kiểm tra Nginx có nhận request:** tìm access log tương ứng, xác định Host, URI, status, request ID và thời gian.
3. **Xác minh định tuyến:** server block và location nào được chọn, proxy_pass giữ hay đổi đường dẫn, upstream nào thực sự được gọi?
4. **Kiểm tra kết nối Nginx → backend:** backend có lắng nghe đúng địa chỉ/cổng không, đường mạng và timeout có phù hợp không?
5. **Kiểm tra backend:** truy vết request ID, kiểm tra route, nghiệp vụ, lỗi ứng dụng, thời gian xử lý và kết nối DB/cache.
6. **Kiểm tra tầng dữ liệu khi có bằng chứng:** truy vấn chậm, khóa, cạn connection pool, timeout DB hoặc lỗi dữ liệu.

Các lệnh tham khảo khi có quyền truy cập môi trường tương ứng:

~~~bash
# Xem status, header và chi tiết kết nối từ phía client.
curl -i https://shop.example.test/api/health
curl -sv -o /dev/null https://shop.example.test/api/health

# Kiểm tra cú pháp cấu hình Nginx trước khi áp dụng.
nginx -t

# Sau khi cấu hình hợp lệ và đã duyệt thay đổi vận hành.
nginx -s reload

# Từ máy/mạng có thể kết nối trực tiếp tới backend:
curl -i http://10.0.1.11:8080/api/health
~~~

Lệnh curl dùng tên miền minh họa chỉ có ý nghĩa sau khi đã cấu hình môi trường tương ứng; không dùng tùy chọn bỏ xác minh chứng chỉ để che lỗi TLS. Trên hệ thống thật, tên dịch vụ, địa chỉ, route health, quyền thực thi và cách reload (systemd, container, orchestration) có thể khác.

**Cách suy luận từ log:** nếu access log có status=502 và upstream_addr=10.0.1.11:8080, request đã tới Nginx và Nginx ít nhất đã thử chọn backend đó. Nếu backend không có log request tương ứng, hãy xem error log và trạng thái kết nối trước. Nếu backend có log, dùng request ID để tìm lỗi nghiệp vụ hoặc truy vấn dữ liệu. Nếu không thấy request trong access log Nginx, hãy kiểm tra DNS, mạng và các proxy phía trước.

## 10. Bài tập vận dụng kiến trúc

**Tình huống A — Giao diện hoạt động, API lỗi 502.** Trình duyệt tải được /assets/app.js nhưng gọi /api/me thất bại. Hãy xác định hai request đã đi qua những nhánh nào, cần kiểm tra những log nào và tại sao việc tải thành công JavaScript không chứng minh backend đang hoạt động.

**Tình huống B — API chạy trực tiếp nhưng qua Nginx lại 404.** Backend trả dữ liệu cho /api/orders/42, còn truy cập qua Nginx thì trả 404. So sánh hai biến thể proxy_pass có và không có dấu / cuối, sau đó kiểm tra xem backend thực tế nhận URI nào.

**Tình huống C — Backend thấy mọi request đến từ cùng một IP.** Hệ thống nằm sau một CDN rồi tới Nginx. Hãy phân biệt IP kết nối trực tiếp tới Nginx với IP người dùng cuối, giải thích vì sao không được tin một header X-Forwarded-For bất kỳ và xác định nơi cần cấu hình danh sách proxy tin cậy.

**Tình huống D — 504 khi xuất báo cáo.** Request vào Nginx bình thường nhưng API xuất báo cáo cần nhiều thời gian truy vấn DB. Hãy đề xuất thứ tự xem request_time, upstream_response_time, log backend và truy vấn DB; giải thích vì sao chỉ tăng proxy_read_timeout chưa giải quyết được nguyên nhân gốc.

### Các điểm cần tự kiểm tra sau bài học

1. Vì sao trình duyệt không nên có thông tin kết nối và mật khẩu DB, kể cả khi trang web đang dùng Nginx?
2. Request /assets/logo.svg và /api/orders/42 khác nhau ở nhánh xử lý nào?
3. Virtual host, location và upstream giải quyết ba bài toán định tuyến khác nhau ra sao?
4. HTTPS từ trình duyệt đến Nginx bảo vệ chặng nào, và khi nào cần TLS thêm ở chặng backend?
5. Có thể suy ra backend hoặc DB bị lỗi chỉ từ mã HTTP 404, 502 hay 504 không? Cần thêm bằng chứng gì?

Một cách tự kiểm chứng kiến thức là vẽ lại luồng cho hệ thống thực tế của bạn, ghi rõ **điểm nhận kết nối công khai**, **nơi kết thúc TLS**, **địa chỉ backend**, **tầng đọc/ghi dữ liệu** và **nơi ghi log tương ứng**. Khi phân biệt được từng chặng, các cấu hình nâng cao như cân bằng tải, cache, WebSocket, gRPC và giới hạn lưu lượng sẽ có vị trí rõ ràng trong kiến trúc.
