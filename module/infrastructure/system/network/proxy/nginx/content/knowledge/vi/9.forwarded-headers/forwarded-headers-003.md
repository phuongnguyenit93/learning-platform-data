# Truyền Host, giao thức gốc, IP gốc và cổng gốc cho ứng dụng

Khi trình duyệt kết nối trực tiếp đến ứng dụng, ứng dụng thường quan sát được tên miền trong HTTP Host, giao thức HTTP/HTTPS, địa chỉ IP của peer và cổng mà nó đang lắng nghe. Nhưng khi đặt **Nginx làm reverse proxy**, các giá trị mà backend trực tiếp nhìn thấy thường là **thông tin của kết nối Nginx → backend**, không phải thông tin kết nối ban đầu từ người dùng.

Ví dụ, người dùng truy cập **https://shop.example.test:443/api/orders** từ IP công khai **198.51.100.25**. Nginx nhận HTTPS rồi proxy qua HTTP tới backend **10.0.1.11:8080**. Nếu không có quy ước chuyển tiếp rõ ràng, backend có thể hiểu nhầm rằng request dùng HTTP, đến từ IP của Nginx hoặc có hostname nội bộ. Hệ quả có thể là tạo sai redirect, sinh liên kết HTTP thay vì HTTPS, ghi sai IP trong audit log, giới hạn tốc độ sai người dùng hoặc phát sinh lỗi cookie Secure và đăng nhập.

Bài học thuộc chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**. Trọng tâm là cách chuyển **Host, giao thức gốc, IP gốc và cổng gốc** tới ứng dụng bằng các header được kiểm soát; đồng thời xác định **ranh giới tin cậy** để tránh client giả mạo IP hoặc protocol. Các ví dụ dùng trong hệ thống Nginx làm web server/reverse proxy với virtual host, location, upstream, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

## 1. Vì sao backend nhìn thấy thông tin khác client?

Xét luồng:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.25<br/>https://shop.example.test:443"] -->|"HTTPS :443"| N["Nginx<br/>public edge"]
    N -->|"HTTP tới 10.0.1.11:8080"| A["Backend API"]
    A --> D[("Database")]
~~~

Nginx tạo một kết nối mới đến backend. Kết nối mới đó có thể dùng protocol, địa chỉ peer và cổng khác kết nối ban đầu.

| Thuộc tính | Client → Nginx | Nginx → backend |
| --- | --- | --- |
| Scheme | HTTPS | Có thể là HTTP |
| Tên miền công khai | shop.example.test | Có thể được Nginx chuyển đúng, hoặc mặc định là tên upstream |
| Cổng | 443 | 8080 |
| Địa chỉ IP của peer | 198.51.100.25, nếu kết nối trực tiếp | IP của Nginx |
| TLS | Nginx nhận và kết thúc TLS | Không tự động có TLS nếu proxy_pass dùng http:// |

**IP gốc** là địa chỉ client được quan sát đáng tin cậy tại ranh giới truy cập, không nhất thiết luôn là IP của thiết bị cuối: NAT, VPN hoặc CDN có thể che giấu địa chỉ nội bộ của người dùng. Các header forwarded không thể tự khám phá danh tính hoặc thiết bị thực đằng sau NAT.

Nginx cần chủ động chuyển metadata công khai vào **HTTP header của request gửi sang backend**. Backend phải được cấu hình để **chỉ tin các header đó khi request đến qua chuỗi proxy đã kiểm soát**.

## 2. Bốn thuộc tính và các header thường dùng

| Thông tin cần truyền | Header thường dùng | Ý nghĩa | Ghi chú về tin cậy |
| --- | --- | --- | --- |
| Host công khai | **Host** và có thể **X-Forwarded-Host** | Domain/tên đích client yêu cầu | Client tự gửi Host; phải có chính sách domain hợp lệ |
| Giao thức gốc | **X-Forwarded-Proto** | Scheme ở điểm vào ngoài cùng, ví dụ https | Không lấy trực tiếp từ client không tin cậy |
| IP client tại edge | **X-Real-IP**, **X-Forwarded-For** | Một IP được xác định hoặc chuỗi hop đã đi qua | Header có thể bị client giả mạo nếu không kiểm soát |
| Cổng công khai | **X-Forwarded-Port** | Cổng mà client dùng, ví dụ 443 hoặc 8443 | Header thực tế theo quy ước triển khai, không tự có tính xác thực |

Một nhóm header khác là **Forwarded** theo chuẩn HTTP (RFC 7239), có thể gộp những thuộc tính như for, proto và host trong một trường. Nó không đồng nghĩa Nginx luôn tự tạo header đó; một số framework ưu tiên **Forwarded**, số khác ưu tiên nhóm **X-Forwarded-***. Phải thống nhất hợp đồng ở **cả proxy lẫn backend**, đặc biệt tránh hai nhóm header cùng tồn tại nhưng mâu thuẫn.

Ví dụ metadata của một request công khai:

~~~http
GET /api/orders HTTP/1.1
Host: shop.example.test
X-Forwarded-Host: shop.example.test
X-Forwarded-Proto: https
X-Forwarded-Port: 443
X-Real-IP: 198.51.100.25
X-Forwarded-For: 198.51.100.25
~~~

Đây là **request mà backend có thể nhận** sau Nginx, không phải lời khuyên để client bên ngoài tự đặt các header forwarded rồi được backend tin tưởng. Trong kiến trúc an toàn, **proxy đáng tin cậy là bên sinh, thay hoặc chuẩn hóa** metadata này.

## 3. Host: tên miền công khai và tên upstream không phải một

Theo mặc định, nếu không có cấu hình khác, Nginx proxy module thường gửi upstream một header **Host** dựa trên **$proxy_host**. Với **proxy_pass http://api_backend**, Host gửi đi mặc định có thể là **api_backend**, không phải tên miền công khai **shop.example.test**.

Ví dụ:

~~~nginx
upstream api_backend {
    server 127.0.0.1:9000;
}

server {
    listen 80;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://api_backend;
        proxy_set_header Host $host;
    }
}
~~~

**proxy_set_header Host $host** yêu cầu backend nhận Host mà Nginx xác định cho HTTP request, thường là **shop.example.test** trong ví dụ. Điều này hữu ích khi backend cần:

- Sinh URL tuyệt đối trong email, redirect hoặc response.
- Chọn tenant/site trong ứng dụng có nhiều hostname.
- Kiểm tra danh sách host hợp lệ.
- Tạo đường dẫn callback theo domain công khai.

### 3.1. Phân biệt $host, $http_host và $proxy_host

| Biến | Đại diện cho | Lưu ý |
| --- | --- | --- |
| **$host** | Hostname Nginx xác định từ request line, header Host hoặc server_name theo thứ tự fallback | Thường không mang cổng; có thể dùng giá trị tên thay thế khi request không có Host |
| **$http_host** | Giá trị của header HTTP Host mà Nginx nhận | Có thể gồm cổng, ví dụ shop.example.test:8443; có thể rỗng; là dữ liệu client gửi |
| **$proxy_host** | Tên host/cổng từ đích proxy_pass | Có thể là tên upstream nội bộ, không phải tên công khai |
| **$server_name** | Tên của server block xử lý request | Là cấu hình vhost, không nhất thiết giống tên client gửi |

Ví dụ client gửi **Host: shop.example.test:8443**: thông thường **$host** cung cấp tên host **shop.example.test**, còn **$http_host** giữ giá trị có cổng. Nếu ứng dụng phải biết **cổng công khai**, nên thiết kế rõ việc chuyển **X-Forwarded-Port** hoặc một authority hợp lệ, thay vì giả định mọi Host luôn có cổng.

**Quan trọng:** sử dụng **$host** không tự biến Host thành dữ liệu an toàn. Nó có thể xuất phát từ request của client. Nên cấu hình virtual host mặc định xử lý tên lạ rõ ràng và backend chỉ chấp nhận những hostname được phép.

### 3.2. X-Forwarded-Host được dùng khi nào?

Nếu Nginx cần đặt header **Host** theo hostname nội bộ để backend định tuyến, nhưng ứng dụng cần biết hostname bên ngoài để tạo URL, có thể:

~~~nginx
location / {
    proxy_pass http://api_backend;
    proxy_set_header Host api.internal.example.test;
    proxy_set_header X-Forwarded-Host $host;
}
~~~

Khi đó, backend có thể đọc **Host: api.internal.example.test** để xác định upstream virtual host và **X-Forwarded-Host: shop.example.test** cho ngữ cảnh công khai. **Không phải framework nào cũng tự ưu tiên X-Forwarded-Host**: cần cấu hình ứng dụng và bảo vệ đường kết nối backend.

Nếu backend không cần tên host nội bộ, cách đơn giản hơn thường là gửi **Host $host** nhất quán. Tránh thiết lập cả Host và X-Forwarded-Host theo hai cách trái nhau mà không có hợp đồng rõ ràng.

## 4. Giao thức gốc: $scheme khác X-Forwarded-Proto

Biến **$scheme** phản ánh scheme mà **Nginx nhận ở kết nối hiện tại**: http hoặc https. Trong mô hình Nginx trực tiếp nhận TLS từ client, ta có thể dùng:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
    proxy_set_header X-Forwarded-Proto $scheme;
}
~~~

Khi người dùng gọi **https://shop.example.test/api/orders**, Nginx nhận HTTPS nên **$scheme=https**, dù Nginx chuyển sang backend bằng HTTP. Backend biết URL công khai dùng HTTPS và có thể tạo callback hoặc redirect cùng scheme.

### 4.1. Khi TLS kết thúc ở CDN/load balancer

Xét một kiến trúc khác:

~~~mermaid
flowchart LR
    C["Client<br/>HTTPS :443"] -->|"TLS"| L["Load balancer<br/>TLS termination"]
    L -->|"HTTP :8080"| N["Nginx nội bộ"]
    N -->|"HTTP :9000"| A["Backend"]
~~~

Trong sơ đồ này, Nginx nội bộ có thể nhìn thấy:

~~~text
$scheme       = http
$server_port  = 8080
$remote_addr  = IP của load balancer, nếu chưa xử lý realip
~~~

Nhưng **ngữ cảnh công khai** của người dùng là:

~~~text
scheme ngoài  = https
port ngoài    = 443
client IP     = giá trị do load balancer đáng tin cậy xác định
~~~

Nếu Nginx chuyển **X-Forwarded-Proto $scheme**, backend sẽ nhận **http**, có thể sinh URL HTTP hoặc gây vòng lặp chuyển HTTP → HTTPS. Nếu chuyển **X-Forwarded-Port $server_port**, backend nhận **8080** thay vì 443.

Vì thế cần phân biệt **giao thức/cổng mà Nginx nhận** với **giao thức/cổng của client ở biên ngoài**. Khi có nhiều tầng proxy, chỉ sử dụng metadata được **tầng đáng tin cậy cấp**, hoặc đặt một giá trị cố định đã biết đúng theo hợp đồng mạng.

## 5. Cổng gốc: $server_port không luôn là cổng công khai

Cổng trong URL là một phần của authority. Với URL **https://shop.example.test/**, cổng mặc định của HTTPS là **443**. Với **https://shop.example.test:8443/**, cổng công khai là **8443**.

| Kịch bản | Cổng client dùng | Nginx nghe | Cách suy luận cổng công khai |
| --- | --- | --- | --- |
| Client → Nginx trực tiếp, HTTPS chuẩn | 443 | 443 | $server_port có thể đại diện đúng 443 |
| Client → Nginx trực tiếp, HTTPS tùy chỉnh | 8443 | 8443 | $server_port có thể đại diện đúng 8443 |
| Client → LB:443 → Nginx:8080 | 443 | 8080 | $server_port **không** phải cổng công khai |
| Client → CDN:8443 → LB → Nginx:8080 | 8443 | 8080 | Phải lấy từ hợp đồng/tín hiệu đáng tin cậy của edge |

**X-Forwarded-Port** là quy ước phổ biến nhưng không phải cơ chế chứng thực. Với Nginx trực tiếp nhận kết nối công khai, thường có thể dùng:

~~~nginx
proxy_set_header X-Forwarded-Port $server_port;
~~~

Khi đứng sau LB chỉ cung cấp HTTPS ngoài cổng 443, có thể chủ động gửi:

~~~nginx
# Chỉ đúng nếu hợp đồng mạng bảo đảm client ngoài luôn dùng HTTPS:443.
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Port 443;
~~~

Nếu LB hỗ trợ nhiều scheme hoặc nhiều cổng công khai, không gắn cứng **https/443**. Thay vào đó, LB phải **ghi đè** metadata đầu vào bằng thông tin do chính nó quan sát và Nginx phải **chỉ tin LB đã được xác định**. Không có biến Nginx nào tự động đọc được cổng thực của client nếu tầng trước không chuyển thông tin đó.

## 6. IP gốc: $remote_addr, X-Real-IP và X-Forwarded-For

Với Nginx trực tiếp nhận request từ client, **$remote_addr** thường là IP của peer kết nối TCP; có thể là IP công khai của người dùng, gateway NAT hoặc proxy trung gian. Khi Nginx đứng sau LB, **$remote_addr** thường là IP của LB, trừ khi có cấu hình realip đáng tin cậy hoặc cách truyền địa chỉ ở tầng kết nối khác.

### 6.1. X-Real-IP chứa một địa chỉ

~~~nginx
proxy_set_header X-Real-IP $remote_addr;
~~~

Header **X-Real-IP** là một quy ước phổ biến, chứa một địa chỉ IP do proxy quyết định. Nó không tạo ra một giao thức xác thực mới. Nếu Nginx ở biên công khai, giá trị này có thể là địa chỉ peer mà Nginx quan sát. Nếu đứng sau proxy đáng tin cậy và đã áp dụng realip chính xác, nó có thể là địa chỉ client được xác định từ chuỗi proxy.

### 6.2. X-Forwarded-For là một danh sách

Header **X-Forwarded-For (XFF)** thường lưu chuỗi IP qua các hop, thường ngăn cách bằng dấu phẩy:

~~~http
X-Forwarded-For: 198.51.100.25, 10.20.0.11, 10.30.0.7
~~~

Thứ tự thường được hiểu từ trái sang phải là client do các proxy báo cáo rồi đến những hop được thêm vào tiếp theo. Nhưng **phần bên trái có thể do client tự điền**. Không thể lấy IP đầu tiên của mọi header XFF rồi mặc định đó là IP client đã được xác thực.

Nginx cung cấp biến:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

**$proxy_add_x_forwarded_for** bằng giá trị **X-Forwarded-For nhận được** cộng thêm **$remote_addr**, phân tách bằng dấu phẩy; nếu không có header cũ, giá trị là **$remote_addr**. Đây là cách nối chuỗi thường gặp **sau khi** các thành phần trước đã xử lý đúng ranh giới tin cậy.

Ví dụ nếu client công khai tự gửi header giả:

~~~http
X-Forwarded-For: 203.0.113.99
~~~

và Nginx thực sự quan sát peer **198.51.100.25**, việc append đơn thuần có thể tạo:

~~~http
X-Forwarded-For: 203.0.113.99, 198.51.100.25
~~~

Nếu backend ngây thơ tin **địa chỉ đầu tiên**, kẻ tấn công có thể giả mạo IP. Vì thế ở **proxy biên đầu tiên do tổ chức kiểm soát**, nếu không cần lưu chuỗi client tự khai báo, một chính sách an toàn dễ hiểu là **ghi đè XFF bằng IP peer đã quan sát**:

~~~nginx
# Nginx trực tiếp nhận kết nối từ client.
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Real-IP $remote_addr;
~~~

Khi đó, header XFF do client tự gửi không được chuyển nguyên xi tới backend. Ở các proxy trung gian đáng tin cậy, chuỗi XFF có thể được mở rộng, nhưng backend vẫn phải dùng thuật toán nhận diện proxy tin cậy thay vì chỉ lấy phần tử đầu tiên tùy ý.

## 7. Ranh giới tin cậy: tránh spoof IP, protocol và Host

**Forwarded header là dữ liệu HTTP thông thường.** Bất kỳ client nào cũng có thể gửi chúng trong request ban đầu, trừ khi một proxy đáng tin cậy xóa, ghi đè hoặc kiểm soát nguồn trước khi chuyển tới backend.

Ba nhóm tấn công hay gặp:

1. **Giả mạo IP:** client gửi X-Forwarded-For giả để vượt chính sách rate limit hoặc IP allowlist nếu ứng dụng tin nhầm.
2. **Giả mạo protocol:** client gửi X-Forwarded-Proto: https dù thực tế dùng HTTP, khiến ứng dụng hiểu sai đường truyền an toàn hoặc sinh URL không đúng.
3. **Host header injection:** client gửi Host hoặc X-Forwarded-Host bất thường, khiến ứng dụng tạo redirect hay liên kết đặt lại mật khẩu tới tên miền không hợp lệ.

Hệ thống cần thực hiện cả **hai điều kiện**:

- **Tại proxy:** chỉ cho phép proxy đã biết kết nối tới backend; đặt lại/chuẩn hóa header mà ứng dụng tin; xác định đúng scheme/port/host công khai.
- **Tại backend:** chỉ bật tính năng tin forwarded header cho các hop đáng tin cậy, xác minh danh sách hostname và thực hiện xác thực/phân quyền nghiệp vụ độc lập với IP hoặc Host.

**Không nên cấu hình tin cậy mọi IP**, ví dụ mặc định tin XFF từ toàn internet. IP allowlist là một lớp bảo vệ phụ trợ, không phải hệ thống danh tính; đặc biệt client có thể dùng NAT, VPN hoặc nhiều địa chỉ động.

## 8. Module realip: lấy IP client qua một proxy tin cậy

Nginx có module **ngx_http_realip_module**, dùng để thay địa chỉ mà Nginx biểu diễn là IP client khi request đến từ proxy đã tin. Các chỉ thị quan trọng:

~~~nginx
# Đặt trong http hoặc server được Nginx cấp quyền dùng các chỉ thị này.
# Địa chỉ 10.20.0.0/16 chỉ là subnet LB minh họa.
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
~~~

Ý nghĩa:

- **set_real_ip_from:** xác định IP/CIDR của các peer đáng tin cậy được phép cung cấp địa chỉ qua header realip. Phải là danh sách thực tế của LB/CDN/proxy, không phải mạng quá rộng tùy tiện.
- **real_ip_header:** header có chứa thông tin IP mà module realip sử dụng. Ở đây là X-Forwarded-For.
- **real_ip_recursive on:** khi có nhiều địa chỉ trong XFF, Nginx tìm theo chuỗi phù hợp để xác định **địa chỉ cuối cùng không thuộc mạng proxy đáng tin cậy**. Nếu tắt, khi peer hiện tại được tin, Nginx thường dùng địa chỉ cuối cùng trong header.

Giả sử:

~~~text
Client thật:           198.51.100.25
Load balancer tin cậy: 10.20.0.11
Nginx nhận kết nối từ: 10.20.0.11
LB đã kiểm soát XFF:   198.51.100.25
~~~

Sau khi realip xử lý thành công:

~~~text
$remote_addr        -> 198.51.100.25 (IP client sau realip)
$realip_remote_addr -> 10.20.0.11 (IP peer ban đầu trước realip)
~~~

**$realip_remote_addr** hữu ích khi cần điều tra Nginx nhận request trực tiếp từ proxy nào. Nếu module realip không thực hiện thay địa chỉ, biến này có thể không có giá trị như tình huống trên.

### 8.1. Điều kiện bắt buộc trước khi tin XFF

Không phải cứ có **set_real_ip_from** là an toàn. Bạn phải biết chính xác LB đang làm gì với header do client gửi:

- Nếu LB **ghi đè** XFF thành IP peer thực, chuỗi tại Nginx bắt đầu từ dữ liệu đã được LB kiểm soát.
- Nếu LB **nối thêm** IP peer thực vào một chuỗi chưa tin cậy, Nginx và backend phải chọn địa chỉ ở ranh giới proxy tin cậy, không đọc bừa giá trị đầu tiên.
- Nếu LB chỉ **chuyển nguyên** XFF do client gửi, thông tin có thể bị giả mạo, dù request đến từ IP LB tin cậy.

Nếu công cụ LB dùng header **X-Real-IP** đã được LB ghi đè và có hợp đồng rõ ràng, Nginx có thể cấu hình **real_ip_header X-Real-IP** thay vì XFF. Chỉ chọn một nguồn IP phù hợp với cách LB thật sự hoạt động; không suy từ tên header mà cho rằng nó chính xác.

### 8.2. Realip ảnh hưởng cả log và giới hạn tốc độ

Sau khi realip sửa **$remote_addr**, các chỉ thị hoặc biến dựa trên địa chỉ client (ví dụ **$binary_remote_addr** trong limit_req_zone, access log dùng $remote_addr) có thể sử dụng IP đã được realip xác định. Vì vậy, lỗi trust chain có thể làm hỏng **rate limit, audit log và allow/deny**, không chỉ một header gửi về backend.

**Không đặt set_real_ip_from 0.0.0.0/0** chỉ để “lấy IP thật”. Cấu hình đó tin mọi nguồn IPv4 cung cấp header và có thể cho phép client giả danh địa chỉ khi tiếp cận Nginx trực tiếp. Khi cần tin nhiều proxy, khai báo chính xác các dải IP của chúng và duy trì cập nhật khi hạ tầng thay đổi.

## 9. Cấu hình mẫu A: Nginx trực tiếp nhận HTTPS công khai

Giả định:

- Client kết nối **trực tiếp** vào Nginx bằng HTTPS cổng 443.
- Nginx là proxy công khai đầu tiên do tổ chức kiểm soát, không có CDN/LB phía trước.
- Backend API chạy ở **10.0.1.11:8080** và **10.0.1.12:8080**; backend không thể bị gọi trực tiếp từ internet.
- Domain được phép là **shop.example.test** và có chứng chỉ TLS tương ứng.

Ví dụ cấu hình đặt trong **http { ... }** của Nginx:

~~~nginx
upstream shop_api {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name shop.example.test;
    return 301 https://shop.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;

        # Nginx là edge; không giữ XFF do client tự gửi.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        # Nếu backend ưu tiên RFC Forwarded, không cho header client
        # chưa được kiểm soát đi qua dưới tên Forwarded.
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Với request tới **https://shop.example.test/api/orders**, backend có thể nhận:

~~~text
Host:               shop.example.test
X-Forwarded-Host:   shop.example.test
X-Forwarded-Proto:  https
X-Forwarded-Port:   443
X-Real-IP:          198.51.100.25
X-Forwarded-For:    198.51.100.25
X-Request-ID:       (ID do Nginx cung cấp)
~~~

Các giá trị trên mang tính minh họa; địa chỉ client thực do kết nối tới Nginx quyết định. Trong ví dụ, **proxy_pass http://shop_api** không chỉ định phần URI nên thường giữ đường dẫn **/api/orders**, trong khi các **proxy_set_header** chỉ quản lý metadata HTTP và không đổi path.

Chứng chỉ và quyền truy cập khóa riêng cần được bảo vệ. Nếu dùng Nginx phía sau một proxy khác, **không sao chép nguyên mẫu A**, vì $scheme, $server_port và $remote_addr có thể không còn mô tả kết nối công khai.

## 10. Cấu hình mẫu B: HTTPS kết thúc ở load balancer

Giả định:

- Client **chỉ được phép** truy cập hệ thống qua LB ngoài **HTTPS:443**.
- LB ở mạng **10.20.0.0/16** chuyển request qua HTTP tới Nginx cổng **8080**; Nginx **không mở cổng này cho internet**.
- LB ghi đè Host theo tên miền được phép, ghi đè hoặc xây dựng XFF có kiểm soát, và thông tin client IP có thể được Nginx lấy qua realip.
- Scheme và port ngoài luôn là **https/443** theo hợp đồng mạng. Nếu không đúng, mẫu này phải được điều chỉnh.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Trusted LB
    participant N as Internal Nginx
    participant A as Backend
    C->>L: HTTPS :443, Host=shop.example.test
    Note over L: Xác định IP client thật và lọc Host
    L->>N: HTTP :8080, XFF do LB kiểm soát
    Note over N: realip chỉ tin IP nguồn của LB
    N->>A: HTTP :9000, XFP=https, XPort=443
    Note over A: Tin header chỉ từ Nginx đã được bảo vệ
    A-->>N: 200 OK
    N-->>L: 200 OK
    L-->>C: HTTPS response
~~~

Ví dụ:

~~~nginx
# Trong http { ... } của Nginx nội bộ.
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

upstream shop_api {
    server 10.30.0.21:9000;
    server 10.30.0.22:9000;
}

server {
    listen 8080;
    server_name shop.example.test;

    location /api/ {
        proxy_pass http://shop_api;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;

        # Scheme và port ngoài do hợp đồng LB bảo đảm.
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # $remote_addr đã được realip xác định nếu request đến từ LB tin cậy.
        # Gửi một giá trị đã kiểm soát thay vì chuyển chuỗi XFF nguyên xi.
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Ở đây, **$scheme=http** và **$server_port=8080** là thông tin chặng LB → Nginx, nên không được dùng thay thế giao thức/cổng ngoài. Việc đặt **https** và **443** là **cố ý**, chỉ đúng vì ví dụ giả định LB bắt buộc client vào HTTPS:443.

Nếu LB nhận cả HTTP:80, HTTPS:443 và cổng tùy chỉnh, Nginx phải dùng metadata **được LB ghi đè và bảo đảm**, chẳng hạn scheme/port do LB báo, kèm xác thực nguồn kết nối và kiểm tra các giá trị được phép; không tự tin **$http_x_forwarded_proto** hoặc **$http_x_forwarded_port** từ request internet.

Mẫu B cũng cần cấu hình mạng: firewall, security group hoặc network policy chỉ cho LB được kết nối vào Nginx:8080 và chỉ Nginx được kết nối tới backend. Cấu hình header đúng không bảo vệ được backend nếu attacker có thể gọi thẳng backend và tự đặt những header mà backend tin.

## 11. Khi có nhiều proxy: xây dựng và đọc chuỗi XFF

Ví dụ:

~~~text
Client 198.51.100.25
    |
    v
CDN
    |
    v
LB 10.20.0.11
    |
    v
Nginx 10.30.0.10
    |
    v
Backend
~~~

Nếu CDN/LB đã được cấu hình đúng để **không tin dữ liệu XFF tùy ý do client đưa vào**, một chuỗi được kiểm soát có thể biểu diễn các địa chỉ đã đi qua. Mỗi hop đáng tin cậy có thể thêm địa chỉ peer mà nó trực tiếp quan sát.

~~~http
X-Forwarded-For: 198.51.100.25, 203.0.113.10, 10.20.0.11
~~~

**Đừng suy rằng mọi địa chỉ trong chuỗi đều đáng tin** chỉ vì header có vẻ hợp lệ. Cần biết dải IP của từng proxy, ai có quyền ghi đè, ai có quyền append, có đường đi tắt tới backend không và framework backend lựa chọn IP nào từ chuỗi.

Khi dùng **real_ip_recursive on** với danh sách proxy tin cậy chính xác, Nginx xác định IP cần dùng theo ranh giới tin cậy, thay vì chỉ đọc địa chỉ đầu tiên. Với các hệ thống cần audit toàn chuỗi, có thể ghi giá trị XFF như một tín hiệu điều tra **đã đánh dấu nguồn**, nhưng không đưa dữ liệu chưa xác thực vào quyết định phân quyền.

Khi forward từ Nginx tới backend, có hai chiến lược hợp lệ nếu được thiết kế nhất quán:

| Chiến lược | Nginx gửi | Phù hợp khi |
| --- | --- | --- |
| **Gửi IP đã xác định** | X-Forwarded-For: $remote_addr, sau realip đáng tin cậy | Backend chỉ cần client IP, giảm nguy cơ tin nhầm phần tử giả |
| **Duy trì chuỗi proxy** | X-Forwarded-For: $proxy_add_x_forwarded_for, với chuỗi đầu vào đã được kiểm soát | Backend/observability cần các hop và hiểu trusted proxy boundary |

Không dùng chiến lược thứ hai chỉ vì ví dụ cấu hình trên mạng có sẵn một dòng **$proxy_add_x_forwarded_for**. Phải xác định rõ LB/CDN có làm sạch header ban đầu không, Nginx có nhận kết nối trực tiếp từ client không, và backend dùng thuật toán tin proxy nào.

## 12. Header Forwarded chuẩn hóa và các header X-Forwarded-*

Một số hệ thống dùng trường chuẩn:

~~~http
Forwarded: for=198.51.100.25;proto=https;host=shop.example.test
~~~

Trường **Forwarded** có cú pháp theo HTTP, hỗ trợ nhiều hop và cần xử lý đúng dấu nháy, địa chỉ IPv6, tên host chứa cổng hoặc các ký tự đặc biệt. Không đơn giản nối chuỗi tùy ý để tạo Forwarded khi chưa hiểu quy tắc escape.

| Thuộc tính | Nhóm X-Forwarded-* | Forwarded |
| --- | --- | --- |
| IP client | X-Forwarded-For | for=... |
| Scheme | X-Forwarded-Proto | proto=... |
| Tên host | X-Forwarded-Host | host=... |
| Cổng công khai | Thường X-Forwarded-Port | Có thể biểu diễn trong host=... khi phù hợp |
| Mức độ chuẩn hóa | Các quy ước được sử dụng rộng rãi | Cú pháp chuẩn HTTP |

**Nginx không tự sinh Forwarded chuẩn RFC chỉ vì bạn dùng proxy_pass.** Nếu backend tin Forwarded, phải có thành phần đáng tin cậy tạo trường này chính xác và xóa dữ liệu client chưa được xác thực. Nếu backend ưu tiên Forwarded nhưng Nginx chỉ ghi đè X-Forwarded-Proto, một header Forwarded do client gửi qua mà không kiểm soát có thể gây xung đột. Ví dụ cấu hình trước **proxy_set_header Forwarded ""** để không chuyển trường Forwarded ngoài ý muốn.

Không có một header nào đảm bảo ứng dụng tự khôi phục chính xác mọi thông tin nếu các tầng proxy không thống nhất cách sử dụng.

## 13. Lab: quan sát header thực tế tại backend Nginx echo

Lab sau dùng hai server Nginx trên cùng máy thử nghiệm:

- Proxy lắng nghe **127.0.0.1:18080**.
- Backend giả lập lắng nghe **127.0.0.1:18081**.
- Proxy **ghi đè** các header forwarded nhận từ client.
- Backend trả ra những giá trị mà nó nhận được.

Chỉ chạy lab ở môi trường thử nghiệm; không công khai một endpoint echo header chứa thông tin có thể nhạy cảm. Đặt cấu hình sau trong file được include **bên trong http { ... }**.

~~~nginx
server {
    listen 127.0.0.1:18081;
    server_name _;
    default_type text/plain;

    location / {
        return 200 "host=$http_host\nforwarded_host=$http_x_forwarded_host\nforwarded_proto=$http_x_forwarded_proto\nforwarded_port=$http_x_forwarded_port\nreal_ip=$http_x_real_ip\nforwarded_for=$http_x_forwarded_for\npeer=$remote_addr\n";
    }
}

server {
    listen 127.0.0.1:18080;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:18081;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header Forwarded "";
    }
}
~~~

Thử cấu hình rồi reload đúng instance Nginx:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Trên máy sử dụng systemd có hỗ trợ reload, có thể dùng **sudo systemctl reload nginx** thay lệnh gửi tín hiệu trực tiếp. Không cần gọi đồng thời cả hai khi chúng cùng điều khiển một master.

### 13.1. Request thông thường

~~~bash
curl -i -H 'Host: shop.example.test' \
  http://127.0.0.1:18080/demo
~~~

Backend giả lập thường sẽ báo:

~~~text
host=shop.example.test
forwarded_host=shop.example.test
forwarded_proto=http
forwarded_port=18080
real_ip=127.0.0.1
forwarded_for=127.0.0.1
peer=127.0.0.1
~~~

Ở đây, **http**, **18080** và **127.0.0.1** là giá trị đúng cho lab localhost, **không** phải các giá trị mong đợi nếu kiến trúc thật có TLS ở ngoài cổng 443.

### 13.2. Thử client giả mạo forwarded header

~~~bash
curl -i \
  -H 'Host: shop.example.test' \
  -H 'X-Forwarded-For: 203.0.113.99' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Port: 443' \
  -H 'X-Real-IP: 203.0.113.99' \
  http://127.0.0.1:18080/demo
~~~

Trong lab này, proxy ghi đè các header đó. Backend vẫn nhận giá trị từ kết nối thật tới Nginx (**127.0.0.1**, **http**, **18080**) thay vì tin metadata do client tự khai. Đây là khác biệt giữa **quan sát tại proxy** và **tin lời khai HTTP của client**.

### 13.3. So sánh append với overwrite XFF

Trên máy lab, có thể thử **trên bản sao cấu hình** thay:

~~~nginx
proxy_set_header X-Forwarded-For $remote_addr;
~~~

bằng:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Sau nginx -t và reload, gửi lại request giả XFF. Backend có thể thấy:

~~~text
forwarded_for=203.0.113.99, 127.0.0.1
~~~

Điều đó chứng minh **append không xác thực phần tử cũ**. Kết thúc thực hành, khôi phục cấu hình overwrite của lab nếu muốn giữ hành vi biên an toàn hơn. Không nên biến thử nghiệm giả mạo thành cấu hình production.

### 13.4. Kiểm tra Host giả

~~~bash
curl -i -H 'Host: unexpected.example.test' \
  http://127.0.0.1:18080/demo
~~~

Trong lab có một server block, Nginx vẫn có thể chọn nó làm default và gửi Host không mong muốn đến echo. Đây là minh họa vì sao **proxy_set_header Host $host** không đồng nghĩa đã kiểm tra tên miền hợp lệ. Môi trường production cần default virtual host và chính sách hostname phù hợp.

## 14. Logging: nhìn thấy từng lớp địa chỉ và header

Access log ở Nginx giúp phân biệt peer mạng, IP sau realip và các header forwarded mà Nginx nhận được. Có thể khai báo trong ngữ cảnh **http**:

~~~nginx
log_format proxy_context
    'request_id="$request_id" '
    'remote="$remote_addr" original_peer="$realip_remote_addr" '
    'host="$host" raw_host="$http_host" '
    'scheme="$scheme" local_port="$server_port" '
    'received_xff="$http_x_forwarded_for" '
    'received_proto="$http_x_forwarded_proto" '
    'status=$status upstream="$upstream_addr" '
    'request="$request"';

access_log /var/log/nginx/proxy-context.log proxy_context;
~~~

Các trường này có ý nghĩa khác nhau:

- **remote:** IP mà Nginx sử dụng sau bước realip (nếu có).
- **original_peer:** IP peer ban đầu được giữ lại khi realip thực hiện thay địa chỉ.
- **received_xff/received_proto:** dữ liệu header **Nginx nhận**, có thể chưa tin cậy; không nhất thiết là giá trị đã được Nginx gửi tới backend.
- **host/raw_host:** tên mà Nginx xác định và header Host đầu vào.
- **scheme/local_port:** thông tin **chặng Nginx nhận**, không nhất thiết là giao thức/cổng công khai.
- **upstream:** nơi request được chuyển tới; nếu Nginx trả response trực tiếp, có thể không có giá trị.

Không có một biến chuẩn của Nginx tự động cung cấp đầy đủ **Host/Proto/Port/IP cuối cùng backend đã sử dụng** trong mọi kiến trúc. Hãy liên kết access log ở Nginx với log của ứng dụng bằng **X-Request-ID** hoặc trace ID, đồng thời kiểm tra định dạng thực sự backend nhận và tin.

Khi bật log, tránh ghi cookie, Authorization hoặc body chứa dữ liệu nhạy cảm. Những header do client gửi cần được coi là **untrusted** cả trong log để tránh giả mạo và thao túng việc điều tra.

## 15. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra trước |
| --- | --- | --- |
| Backend sinh redirect về http:// dù client dùng HTTPS | Nginx sau LB dùng X-Forwarded-Proto $scheme = http; backend không tin proxy hoặc scheme bị mất | Sơ đồ TLS termination, header proto tại backend, cài đặt trusted proxy |
| Redirect lặp HTTPS ↔ HTTP | LB và Nginx/backend hiểu scheme công khai khác nhau | Chuỗi Location, LB policy, X-Forwarded-Proto, $scheme |
| URL từ backend chứa :8080 thay vì :443 | Dùng $server_port của listener nội bộ | X-Forwarded-Port, Host và contract của LB |
| Backend redirect sang tên upstream nội bộ | Không chuyển Host công khai hoặc app ưu tiên nhầm Host | Host ở upstream, $proxy_host, X-Forwarded-Host |
| IP tất cả request trong log giống IP load balancer | Chưa có realip, trusted network chưa đúng hoặc chỉ ghi IP peer | $remote_addr, $realip_remote_addr, XFF từ LB |
| Kẻ tấn công đổi được IP trong rate limit | Tin XFF từ client hoặc quá rộng set_real_ip_from | Ranh giới trusted proxy, real_ip_recursive, policy rate |
| Reset-password URL tới tên miền lạ | Host/X-Forwarded-Host injection, thiếu allowlist | Default virtual host, backend allowed hosts, redirect generation |
| Backend nhận IP giả ở đầu danh sách XFF | Edge append header client chưa kiểm soát và backend chọn phần tử đầu | XFF raw, cấu hình overwrite/append và thuật toán backend |
| Cookie Secure hoặc callback OAuth không đúng | Backend hiểu sai scheme/host/port công khai | X-Forwarded-Proto, Host, forwarded port, cấu hình framework |
| Forwarded báo https nhưng X-Forwarded-Proto là http | Hai bộ header mâu thuẫn, backend ưu tiên header khác proxy đang sửa | Quan sát cả Forwarded và X-Forwarded-*, thống nhất nguồn |
| IP trong backend không khớp Nginx log | Backend đang chọn địa chỉ khác từ XFF hoặc dùng peer connection | Log trước/sau realip và cách backend thiết lập trusted proxies |

**Thứ tự điều tra nên đi từ ngoài vào trong:** client dùng URL nào → CDN/LB có kết thúc TLS không → Nginx thấy peer và scheme gì → Nginx gửi những header nào → backend tin header nào → ứng dụng sinh URL, log hoặc chính sách truy cập ra sao.

Đừng tự sửa proxy_set_header ở nhiều tầng cùng lúc khi chưa biết **tầng nào sở hữu sự thật** về scheme, hostname, client IP và port.

## 16. Quy trình triển khai và kiểm chứng

1. **Vẽ rõ topology:** xác định mọi hop từ client đến backend, nơi kết thúc TLS, port ngoài và port nội bộ.
2. **Quy định nguồn đáng tin cậy:** CDN/LB nào được phép đặt header nào, có overwrite hay append, Nginx được gọi trực tiếp hay không.
3. **Tạo contract header:** định nghĩa Host, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-Port, X-Real-IP, XFF hoặc Forwarded được sinh ở đâu.
4. **Bảo vệ mạng:** backend chỉ chấp nhận request từ Nginx, Nginx nội bộ chỉ chấp nhận kết nối từ LB phù hợp.
5. **Cấu hình realip có giới hạn:** set_real_ip_from theo CIDR thật, real_ip_header đúng nguồn, real_ip_recursive khi cần.
6. **Cấu hình backend:** trusted proxy, allowed hosts, xử lý URL/cookie/redirect và thuật toán xác định IP thực.
7. **Kiểm tra cấu hình:** chạy nginx -t rồi reload đúng instance.
8. **Kiểm tra request bình thường và giả mạo:** so sánh HTTP/HTTPS, hostname hợp lệ/không hợp lệ, XFF giả, X-Forwarded-Proto giả và port tùy chỉnh.
9. **Đối chiếu log Nginx/backend:** dùng request ID; bảo đảm auth, rate limit và audit dùng IP đáng tin cậy.
10. **Kiểm tra khi thay topology:** nếu thêm CDN, LB hoặc đổi cổng, đánh giá lại contract thay vì copy cấu hình cũ.

Ví dụ các thao tác kiểm tra:

~~~bash
sudo nginx -t
sudo nginx -s reload

# Kiểm tra HTTP/HTTPS theo hệ thống thật, thay tên miền minh họa.
curl -i https://shop.example.test/api/health

# Thử giả mạo trên môi trường được phép để chứng minh header client
# không thay thế được metadata proxy kiểm soát.
curl -i \
  -H 'X-Forwarded-For: 203.0.113.99' \
  -H 'X-Forwarded-Proto: http' \
  https://shop.example.test/api/health
~~~

Trên hệ thống thật, endpoint /api/health phải có sẵn mới thử được. Không dùng tùy chọn bỏ kiểm tra TLS chỉ để che lỗi chứng chỉ; nếu cần kiểm thử một IP trước khi DNS thay đổi, có thể dùng curl **--resolve** với hostname và chứng chỉ hợp lệ.

## 17. Bài tập vận dụng

### Tình huống A — Nginx là TLS edge duy nhất

Client truy cập **https://shop.example.test:443** từ **198.51.100.25**, backend chạy **http://10.0.1.11:8080**. Hãy viết location proxy_pass và các proxy_set_header để backend nhận đúng **Host, scheme, IP và port**. Vì sao trong trường hợp này nên cân nhắc **ghi đè XFF** thay vì append XFF do internet client tự gửi?

**Gợi ý:** Host $host; X-Forwarded-Proto $scheme; X-Forwarded-Port $server_port; X-Real-IP và XFF lấy từ $remote_addr. Backend vẫn phải bảo vệ allowed hosts và tin header chỉ từ Nginx.

### Tình huống B — Load balancer kết thúc TLS

Client vào LB bằng **HTTPS:443**; LB gọi Nginx bằng **HTTP:8080**; Nginx gọi API bằng **HTTP:9000**. Backend đang tạo redirect đến **http://shop.example.test:8080/login**.

**Yêu cầu:** xác định vì sao **$scheme** và **$server_port** gây sai, rồi đề xuất cách truyền https/443 đúng dựa trên contract của LB. Chỉ ra tác dụng của firewall và trusted proxy. Không dùng nguyên xi giá trị X-Forwarded-Proto do internet client gửi.

### Tình huống C — Giả mạo địa chỉ XFF

Client thật có IP **198.51.100.25** gửi **X-Forwarded-For: 203.0.113.99** tới Nginx công khai. Backend đang chọn IP đầu tiên của XFF để giới hạn số lần gửi OTP.

**Yêu cầu:** viết header mà backend có thể nhận nếu Nginx dùng $proxy_add_x_forwarded_for, phân tích lỗ hổng, rồi viết cách cấu hình Nginx sửa theo chính sách edge. Nêu thêm vì sao quota OTP vẫn cần được backend áp dụng theo tài khoản/số điện thoại chứ không chỉ theo IP.

### Tình huống D — Host và cổng tùy chỉnh

Website công khai dùng **https://shop.example.test:8443** và Nginx trực tiếp lắng nghe **8443 ssl**. Backend sinh URL tuyệt đối nhưng bỏ mất **:8443**.

**Yêu cầu:** phân biệt **$host**, **$http_host** và **X-Forwarded-Port**; chọn cách truyền domain/port phù hợp và xác minh backend có đọc những header đó không. Nếu Nginx nằm sau LB đổi cổng, giá trị nào cần lấy từ LB thay vì listener nội bộ?

### Tình huống E — Nhiều lớp proxy

Chuỗi gồm Client → CDN → LB → Nginx → Backend. Một client cố ý gửi XFF chứa hai IP giả.

**Yêu cầu:** chỉ ra tầng đầu tiên do tổ chức kiểm soát cần xử lý header client như thế nào; xác định danh sách proxy nào được realip tin; giải thích khác biệt giữa **remote_addr**, **realip_remote_addr** và **proxy_add_x_forwarded_for**.

### Tình huống F — Lab thử spoof và ghi log

Dùng lab phần 13, thử một request bình thường và một request tự chèn X-Forwarded-For, X-Forwarded-Proto, X-Forwarded-Port. Đoán kết quả backend echo trong hai chế độ **overwrite** và **append**. Hãy giải thích tại sao bài thử localhost không thể dùng làm bằng chứng rằng hệ thống nhiều tầng proxy trên production đã an toàn.

### Câu hỏi tự kiểm tra

1. Backend nhìn thấy IP nào ở tầng kết nối khi request đi qua Nginx?
2. Khác biệt giữa **Host**, **X-Forwarded-Host** và **$proxy_host** là gì?
3. Vì sao **$scheme** không còn là scheme công khai khi TLS kết thúc ở LB?
4. Khi nào **$server_port** biểu diễn đúng cổng công khai, khi nào không?
5. **X-Real-IP** khác **X-Forwarded-For** về cấu trúc như thế nào?
6. **$proxy_add_x_forwarded_for** có xác thực các IP đã có trong header cũ không?
7. Tại sao không nên tin phần tử XFF đầu tiên nếu không có trust boundary?
8. Các chỉ thị **set_real_ip_from**, **real_ip_header**, **real_ip_recursive on** được dùng để giải quyết vấn đề gì?
9. Sau khi realip thay $remote_addr, biến nào giúp nhìn lại IP peer ban đầu?
10. Vì sao truyền Host không qua allowlist có thể tạo lỗi redirect hoặc reset-password URL?
11. Nếu backend ưu tiên Forwarded nhưng Nginx chỉ kiểm soát X-Forwarded-Proto, điều gì có thể xảy ra?
12. Vì sao vẫn cần backend kiểm tra quyền nghiệp vụ dù Nginx đã cung cấp IP đáng tin cậy?

**Nguyên tắc kết luận:** Nginx chuyển tiếp **Host, giao thức, IP và cổng gốc** không phải bằng cách sao chép mù quáng các header client gửi, mà bằng cách **xác định thông tin nào chính Nginx quan sát được, thông tin nào chỉ proxy phía trước đáng tin cậy mới biết, và backend được phép tin nguồn nào**. Nếu Nginx trực tiếp nhận HTTPS, các biến **$host**, **$scheme**, **$server_port**, **$remote_addr** thường hữu ích. Nếu TLS hoặc client IP đã được xử lý ở CDN/LB, cần một hợp đồng forwarded header rõ ràng, realip được giới hạn đúng, backend có danh sách trusted proxies và hệ thống có log kiểm chứng xuyên từng hop.
