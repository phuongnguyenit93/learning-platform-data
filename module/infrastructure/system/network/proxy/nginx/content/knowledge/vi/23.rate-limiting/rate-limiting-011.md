# Ảnh hưởng của NAT, CDN và IP dùng chung đến tính công bằng

## 1. Vì sao giới hạn theo IP có thể không công bằng?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Một cách phổ biến để giới hạn request là dùng địa chỉ IP làm khóa cho module limit_req:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:20m rate=10r/s;
}
~~~

Cách này dễ triển khai và hữu ích khi cần giới hạn một nguồn gửi quá nhiều request. Tuy nhiên, **một địa chỉ IP không tương đương với một người dùng**.

Nhiều người có thể dùng chung một IP public thông qua NAT, CGNAT, proxy doanh nghiệp, mạng trường học, VPN hoặc CDN. Khi đó, mọi request có cùng địa chỉ nguồn nhìn thấy ở Nginx có thể cùng dùng một bộ đếm. Một người dùng gửi nhiều request có thể làm những người khác bị chậm hoặc nhận 429.

Ở chiều ngược lại, một người dùng có thể thay đổi IP, chuyển mạng hoặc dùng nhiều điểm thoát VPN. Nếu quota chỉ gắn với IP, họ có thể nhận nhiều bucket khác nhau và vượt qua giới hạn dự kiến.

Vì vậy, giới hạn theo IP là một tín hiệu bảo vệ ở lớp mạng, không phải cách đo công bằng theo danh tính người dùng. Thiết kế tốt cần hiểu đường đi của request, biết Nginx đang nhìn thấy địa chỉ nào và kết hợp IP với danh tính đã được xác thực khi phù hợp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao nhiều người dùng có thể chia sẻ một địa chỉ IP public.
2. Phân biệt NAT, CGNAT, proxy, VPN và CDN trong góc nhìn rate limiting.
3. Dự đoán tác động của IP dùng chung tới quota, burst và HTTP 429.
4. Nhận diện trường hợp Nginx đang giới hạn theo IP của CDN thay vì IP người truy cập.
5. Cấu hình Real IP module với danh sách trusted proxy chính xác.
6. Phân biệt X-Forwarded-For, CF-Connecting-IP và PROXY protocol.
7. Thiết kế rate limit theo IP, user, API key hoặc tenant phù hợp với mục tiêu.
8. Kết hợp giới hạn IP thô với quota danh tính để giảm false positive.
9. Hiểu ảnh hưởng của IPv6 privacy address và prefix grouping.
10. Nhận biết giới hạn đồng bộ bộ đếm giữa nhiều Nginx instance.
11. Dùng dry run, log và ma trận kiểm thử để đo tính công bằng trước khi enforce.
12. Xử lý khiếu nại 429 từ mạng NAT, CDN hoặc mạng dùng chung.

## 2. Nginx đang giới hạn ai?

Nginx HTTP rate limiting sử dụng module **ngx_http_limit_req_module**. Module này áp dụng thuật toán leaky bucket cho một khóa được định nghĩa trong limit_req_zone.

Ví dụ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

Với cấu hình này:

- Khóa là giá trị của $binary_remote_addr.
- Mỗi khóa có một trạng thái rate limit riêng trong shared memory zone.
- Tốc độ trung bình là 10 request/giây cho mỗi khóa.
- Burst cho phép một lượng request vượt tốc độ trung bình trong giới hạn cấu hình.
- Khi vượt quá khả năng xử lý, request bị từ chối với status 429.

Điều cần xác định là **$binary_remote_addr đại diện cho địa chỉ nào tại thời điểm Nginx xử lý request?**

Nếu client kết nối trực tiếp tới Nginx, đó thường là địa chỉ nguồn của kết nối client.

Nếu request đi qua một reverse proxy hoặc CDN, địa chỉ nguồn TCP mà Nginx nhận được thường là địa chỉ của proxy đó. Khi chưa khôi phục client IP từ một nguồn đáng tin cậy, nhiều người truy cập có thể bị gộp vào một khóa.

Sau khi Real IP module thay đổi địa chỉ client dựa trên header từ trusted proxy, $remote_addr và $binary_remote_addr phản ánh địa chỉ client đã được khôi phục. Biến $realip_remote_addr giữ địa chỉ peer ban đầu, tức proxy đã kết nối tới Nginx.

## 3. NAT: nhiều thiết bị dùng chung một IP public

NAT (Network Address Translation) cho phép nhiều thiết bị trong một mạng riêng dùng chung một hoặc một số địa chỉ IP public khi truy cập Internet.

Ví dụ:

~~~text
Laptop A: 192.168.1.10 \
Phone B:  192.168.1.11  \
Laptop C: 192.168.1.12   +--> Router NAT
Tablet D: 192.168.1.13  /        |
                                  | Public IP: 203.0.113.25
                                  v
                              Internet
                                  |
                                  v
                              Nginx
~~~

Nginx nhìn thấy các request từ cùng public IP 203.0.113.25 nếu các thiết bị đi ra Internet qua router đó.

### 3.1. Tác động tới quota

Giả sử rate limit là 10 request/giây cho mỗi IP:

- Người dùng A gửi 7 request/giây.
- Người dùng B gửi 5 request/giây.
- Người dùng C gửi 4 request/giây.

Tổng lưu lượng từ public IP là 16 request/giây. Bộ đếm theo IP chỉ thấy một khóa có tốc độ 16 request/giây. Những request vượt ngưỡng có thể bị trì hoãn hoặc từ chối, dù từng người dùng riêng lẻ chưa gửi quá nhiều.

Bảng minh họa:

| Thiết bị/người dùng | Request mỗi giây | Khóa IP nhìn thấy ở Nginx |
| --- | ---: | --- |
| A | 7 | 203.0.113.25 |
| B | 5 | 203.0.113.25 |
| C | 4 | 203.0.113.25 |
| Tổng | 16 | Một bucket chung |

Một chính sách có vẻ công bằng nếu mỗi IP được 10 request/giây có thể gây bất công khi một IP đại diện cho hàng trăm người.

### 3.2. CGNAT làm phạm vi chia sẻ lớn hơn

Carrier-Grade NAT (CGNAT) được nhà cung cấp Internet dùng để nhiều thuê bao chia sẻ một địa chỉ IPv4 public. Đây là cách bảo tồn địa chỉ IPv4 trong mạng truy cập quy mô lớn.

~~~text
Thiết bị của thuê bao A \
Thiết bị của thuê bao B  \
Thiết bị của thuê bao C   +--> Mạng ISP / CGNAT
Thiết bị của thuê bao D  /          |
                                   Public egress IP
                                        |
                                        v
                                      Nginx
~~~

Một địa chỉ public có thể đại diện cho nhiều hộ gia đình hoặc nhiều thuê bao không liên quan. Vì vậy, giới hạn thấp theo IP có thể khiến người dùng hợp lệ bị ảnh hưởng cùng nhau.

### 3.3. Những mạng thường có IP dùng chung

Các trường hợp thường gặp:

- Mạng văn phòng đi qua một NAT gateway.
- Mạng trường học, ký túc xá hoặc thư viện.
- Mạng Wi-Fi công cộng.
- Mạng di động sử dụng CGNAT.
- Nhiều máy chủ trong cùng một NAT gateway.
- VPN doanh nghiệp có một vài egress IP.
- Proxy forward hoặc secure web gateway của tổ chức.

Khi thiết kế quota, cần xem IP là một nhóm kết nối có thể chứa nhiều người dùng độc lập.

## 4. CDN: origin có thể nhìn thấy IP của edge

CDN thường hoạt động như reverse proxy. Client kết nối tới edge của CDN; edge mở kết nối riêng tới origin.

~~~text
Client A ----\
Client B -----+--> CDN edge POP 1 ----\
Client C ----/                         \
                                         +--> Nginx origin
Client D ----\                         /
Client E -----+--> CDN edge POP 2 ----/
~~~

Nếu Nginx origin dùng địa chỉ TCP peer làm khóa rate limit mà chưa khôi phục client IP, nó sẽ giới hạn theo địa chỉ edge của CDN.

Điều này có hai hệ quả:

1. Nhiều client được phục vụ bởi cùng edge IP có thể chia sẻ một bucket.
2. Một client có thể được phục vụ bởi các edge IP khác nhau theo định tuyến, nên quota theo IP edge không phản ánh ổn định danh tính client.

CDN có thể cung cấp header chứa địa chỉ client ban đầu, nhưng origin chỉ được tin header đó khi kết nối thực sự đến từ CDN/proxy đã được xác minh.

### 4.1. Ví dụ với Cloudflare

Cloudflare cung cấp header **CF-Connecting-IP** để chuyển địa chỉ client tới origin trong traffic từ Cloudflare edge.

Một cấu hình minh họa:

~~~nginx
http {
    # Ví dụ minh họa. Thay bằng toàn bộ CIDR hiện hành
    # được công bố bởi nhà cung cấp CDN đang sử dụng.
    set_real_ip_from 192.0.2.0/24;

    real_ip_header CF-Connecting-IP;
    real_ip_recursive off;

    limit_req_zone $binary_remote_addr
        zone=per_client:20m
        rate=10r/s;
}
~~~

Dải 192.0.2.0/24 là dải tài liệu minh họa, không phải danh sách IP Cloudflare. Trong production, phải lấy toàn bộ CIDR hiện hành từ nhà cung cấp CDN và duy trì chúng khi provider cập nhật.

Khi Real IP module xử lý request từ một peer nằm trong trusted range, Nginx có thể thay $remote_addr bằng địa chỉ trong CF-Connecting-IP. Bộ đếm per_client khi đó dùng địa chỉ client thay vì địa chỉ CDN edge.

### 4.2. Chỉ tin header từ proxy được xác minh

Không cấu hình:

~~~nginx
real_ip_header CF-Connecting-IP;
~~~

mà bỏ qua trusted proxy list. Header IP có thể bị client tự gửi nếu origin nhận kết nối trực tiếp.

Cần kết hợp:

- set_real_ip_from chỉ cho các địa chỉ/CIDR proxy tin cậy.
- Firewall/security group giới hạn origin chỉ nhận traffic từ CDN hoặc load balancer theo kiến trúc.
- Xác thực nguồn kết nối tới origin nếu provider hỗ trợ, ví dụ authenticated origin connection hoặc tunnel.
- Theo dõi thay đổi CIDR từ provider và cập nhật cấu hình có kiểm soát.
- Kiểm tra cả đường truy cập trực tiếp tới origin, không chỉ hostname public qua CDN.

Nếu origin có thể truy cập trực tiếp từ Internet, client có thể bỏ qua lớp rate limit ở CDN. Real IP module sẽ không tin header của kết nối không xuất phát từ trusted proxy, nhưng đường truy cập trực tiếp vẫn cần được xử lý bằng firewall và policy phù hợp.

Nếu kiến trúc có CDN Worker, edge function hoặc stacked CDN, hãy kiểm tra riêng quy tắc header client IP của các subrequest. Một số loại subrequest có thể cho phép thành phần trung gian thay đổi giá trị header; khi đó cần xác thực origin bằng cơ chế của provider như authenticated origin connection hoặc tunnel, thay vì chỉ dựa vào tên header.

### 4.3. Header từ CDN không phải lúc nào cũng giống nhau

Mỗi CDN có thể dùng header khác nhau và có quy tắc riêng cho proxy chaining, worker hoặc subrequest. Không sao chép tên header của một nhà cung cấp sang CDN khác.

Cloudflare khuyến nghị dùng CF-Connecting-IP hoặc True-Client-IP trong trường hợp phù hợp; X-Forwarded-For có thể chứa nhiều địa chỉ proxy trong một chuỗi. Nếu dùng worker/subrequest hoặc stacked CDN, cần đọc kỹ quy tắc của provider và xác thực nguồn gửi header.

## 5. X-Forwarded-For và chuỗi proxy

X-Forwarded-For (XFF) thường chứa danh sách địa chỉ IP được nối thêm qua nhiều proxy.

Ví dụ:

~~~http
X-Forwarded-For: 198.51.100.24, 10.20.0.10, 10.20.0.11
~~~

Một request có thể đi qua:

1. Client có IP 198.51.100.24.
2. Proxy A có IP 10.20.0.10.
3. Proxy B có IP 10.20.0.11.
4. Nginx origin.

Các proxy có thể nối địa chỉ peer vào XFF. Nhưng một client cũng có thể gửi sẵn header X-Forwarded-For giả trước khi đi vào chuỗi proxy. Vì vậy, không được lấy phần tử đầu tiên của XFF theo cách ngây thơ.

### 5.1. Cấu hình Real IP với trusted proxies

Ví dụ Nginx chỉ nhận kết nối từ hai load balancer nội bộ:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=client_rate:20m
        rate=10r/s;
}
~~~

Real IP module không được build mặc định trong mọi binary Nginx. Kiểm tra kết quả **nginx -V** và tìm tùy chọn **--with-http_realip_module** trước khi triển khai cấu hình này.

Với real_ip_recursive on, Nginx duyệt chuỗi địa chỉ trong header và chọn địa chỉ không đáng tin cậy cuối cùng sau các proxy được khai báo tin cậy. Cách diễn giải phụ thuộc đúng thứ tự proxy đã nối header.

Chỉ khai báo các proxy thực sự kiểm soát và biết cách ghi XFF. Không dùng một dải mạng quá rộng chỉ vì nó là private address.

### 5.2. Vì sao không dùng trực tiếp $http_x_forwarded_for làm key?

Không nên viết:

~~~nginx
limit_req_zone $http_x_forwarded_for
    zone=bad_key:20m
    rate=10r/s;
~~~

Lý do:

- Client có thể tự gửi giá trị XFF.
- Header có thể chứa nhiều địa chỉ và thay đổi theo số hop.
- Một client có thể thay đổi chuỗi header để tạo nhiều key.
- Các request của cùng client có thể không cùng key nếu proxy chain thay đổi.
- Key có thể rất dài hoặc có cardinality cao, gây áp lực lên shared memory.

Hãy khôi phục địa chỉ client bằng Real IP module từ trusted peer, rồi dùng $binary_remote_addr làm key.

### 5.3. Giữ lại địa chỉ peer để điều tra

Sau khi Real IP module thay đổi địa chỉ client:

- **$remote_addr** là địa chỉ client đã được khôi phục.
- **$binary_remote_addr** là địa chỉ client dạng nhị phân, phù hợp cho rate-limit key.
- **$realip_remote_addr** giữ địa chỉ peer ban đầu đã kết nối tới Nginx, thường là load balancer/CDN.

Ghi cả địa chỉ client và peer giúp phân biệt người truy cập với proxy trung gian.

## 6. PROXY protocol trong load balancer

Một số load balancer truyền địa chỉ client bằng PROXY protocol thay vì HTTP header. Đây là metadata được gửi trước dữ liệu giao thức phía sau.

Ví dụ:

~~~nginx
server {
    listen 443 ssl proxy_protocol;

    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;
}
~~~

Load balancer phải thực sự gửi PROXY protocol tới listener này. Nếu không, Nginx có thể không phân tích được kết nối như mong đợi.

Chỉ bật proxy_protocol trên listener dành cho peer tin cậy. Không mở listener nhận PROXY protocol cho Internet tùy ý, vì client có thể tự tạo metadata địa chỉ giả nếu kết nối được chấp nhận.

Nếu dùng HTTP header ở một listener khác, không trộn lẫn hai cơ chế. Kiểm tra cấu hình load balancer và Nginx cùng một lúc.

## 7. NAT ảnh hưởng limit_req và limit_conn ra sao?

Hai module có mục tiêu khác nhau:

- **limit_req** giới hạn tốc độ xử lý request theo key.
- **limit_conn** giới hạn số request/kết nối đồng thời được tính theo key.

Nếu dùng cùng key IP, NAT cũng ảnh hưởng cả hai.

Ví dụ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip_rate:20m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:20m;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=20;
            limit_conn per_ip_conn 30;

            proxy_pass http://application;
        }
    }
}
~~~

Nhiều người dùng sau NAT cùng chia sẻ:

- Một bucket tốc độ request.
- Một bộ đếm concurrency.

Một người dùng tải nhiều file hoặc mở nhiều request song song có thể khiến người dùng khác cùng public IP bị từ chối.

Với HTTP/2 và HTTP/3, limit_conn tính các request đồng thời theo quy tắc của module, không đơn giản là đếm số TCP socket vật lý. Hãy kiểm thử trên giao thức thực tế của hệ thống.

## 8. Công bằng theo IP khác công bằng theo người dùng

Rate limit cần trả lời câu hỏi: muốn bảo vệ tài nguyên khỏi ai hoặc khỏi loại hành vi nào?

| Khóa giới hạn | Đơn vị được giới hạn | Ưu điểm | Rủi ro |
| --- | --- | --- | --- |
| IP | Một địa chỉ nguồn | Đơn giản, hữu ích cho anonymous traffic | NAT/CDN/VPN làm nhiều người chia sẻ quota; IP rotation có thể né quota. |
| User ID | Một danh tính đã xác thực | Gần với quota theo người dùng | Cần xác thực trước khi có danh tính đáng tin; user có thể có nhiều account. |
| API key | Một credential/service client | Phù hợp API integration | Key bị chia sẻ hoặc xoay vòng; không nên log secret. |
| Tenant ID | Một tổ chức/khách hàng | Kiểm soát mức tiêu thụ theo hợp đồng | Một tenant có nhiều người dùng và workload khác nhau. |
| Route + identity | Một danh tính trên một nhóm endpoint | Quota phản ánh chi phí từng API | Cần thiết kế nhiều zone và giám sát phức tạp hơn. |
| IP + identity | Hai lớp guardrail | Hạn chế abuse từ một IP và quota theo user | IP guard quá chặt vẫn ảnh hưởng nhóm NAT. |

Không có một khóa duy nhất phù hợp cho mọi endpoint. Hãy chọn khóa dựa trên tài nguyên cần bảo vệ và đối tượng được cấp quota.

### 8.1. Dùng IP làm guardrail, danh tính làm quota chính

Một chiến lược thường hợp lý:

- Giới hạn IP ở mức tương đối rộng để giảm một nguồn gửi traffic bất thường.
- Giới hạn user/API client ở mức phù hợp với quota sử dụng.
- Giới hạn tenant hoặc toàn dịch vụ để bảo vệ capacity tổng.
- Đặt quota riêng cho endpoint đắt như export, search hoặc login.

Ví dụ, một văn phòng có hàng trăm nhân viên có thể được phép gửi nhiều request tổng cộng từ cùng IP, nhưng mỗi user vẫn có quota riêng. Nếu một thiết bị trong văn phòng gửi traffic bất thường, IP guardrail vẫn giúp giảm rủi ro.

### 8.2. Quota theo user phải dùng danh tính đã xác thực

Nginx không tự biết user ID chỉ từ một request HTTP bất kỳ. Có thể cần API gateway hoặc authentication service xác minh user trước và cung cấp một định danh nội bộ đáng tin cậy cho lớp rate limiting.

Nếu một trusted gateway đã xác thực và ghi đè header định danh, Nginx ở phía sau có thể dùng header đó làm key. Chỉ làm vậy khi:

- Nginx chỉ nhận traffic từ gateway tin cậy.
- Gateway xóa header cùng tên do client gửi và tự đặt giá trị mới.
- Header mang một subject ID ổn định, không phải password hoặc bearer token.
- Nginx có thể xác định rõ request nào chưa xác thực.
- Log không ghi raw credential hoặc dữ liệu định danh nhạy cảm không cần thiết.

Không dùng một header client có thể tự chọn làm user identity hoặc quota key trong production.

### 8.3. Không dùng raw API key hoặc session cookie làm key tùy tiện

API key và session cookie là bí mật xác thực. Dùng trực tiếp chúng làm key có thể đưa secret vào vùng shared memory, tăng rủi ro lộ qua dump/debug và làm state cardinality khó kiểm soát.

Ưu tiên một subject identifier ổn định, opaque do authentication gateway cung cấp. Nếu ứng dụng cần quota theo API key, có thể ánh xạ key sang ID nội bộ rồi áp dụng quota ở API gateway hoặc application layer.

## 9. Kết hợp per-IP guardrail và per-user limit trong Nginx

Ví dụ dưới đây giả định một API gateway đáng tin cậy đứng trước Nginx và gửi header X-Verified-Subject sau khi xác thực. Gateway phải xóa header do client tự gửi, rồi đặt lại giá trị đã xác minh. Origin Nginx chỉ được phép nhận traffic từ gateway.

~~~nginx
http {
    # Nếu gateway không gửi subject, dùng IP làm khóa fallback.
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    # Guardrail rộng theo địa chỉ client.
    limit_req_zone $binary_remote_addr
        zone=per_ip_guard:20m
        rate=100r/s;

    # Quota theo subject đã được gateway xác minh;
    # request anonymous dùng IP fallback trong requester_key.
    limit_req_zone $requester_key
        zone=per_requester:20m
        rate=5r/s;

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name api.internal.example;

        location /api/ {
            limit_req zone=per_ip_guard burst=200 nodelay;
            limit_req zone=per_requester burst=10;
            limit_req_status 429;

            proxy_pass http://application;
        }
    }
}
~~~

Giải thích:

- **per_ip_guard** bảo vệ Nginx/backend trước một nguồn IP có tốc độ rất cao.
- **per_requester** giới hạn từng subject đã xác thực; request không có subject dùng IP làm fallback.
- Một request phải đáp ứng cả hai giới hạn.
- Nếu IP guard quá thấp, nhóm người dùng sau NAT vẫn có thể bị ảnh hưởng. Ngưỡng IP cần đủ rộng và được kiểm chứng bằng traffic thật.
- Subject header chỉ an toàn khi gateway ghi đè header client và đường kết nối tới Nginx được giới hạn.

Cấu hình này không tự xác thực X-Verified-Subject. Nó chỉ sử dụng giá trị header làm khóa. Authentication và quyền truy cập vẫn phải được kiểm tra ở gateway hoặc ứng dụng.

### 9.1. Nếu cần quota theo tenant

Nếu gateway cung cấp một tenant ID ổn định và đáng tin cậy, có thể tạo zone riêng:

~~~nginx
limit_req_zone $http_x_verified_tenant
    zone=per_tenant:20m
    rate=100r/s;
~~~

Sau đó áp dụng cùng với per-user hoặc per-IP zone:

~~~nginx
location /api/ {
    limit_req zone=per_ip_guard burst=200 nodelay;
    limit_req zone=per_requester burst=10;
    limit_req zone=per_tenant burst=200;
    limit_req_status 429;

    proxy_pass http://application;
}
~~~

Không dùng header này nếu client có thể tự gửi hoặc thay đổi tenant ID. Khi chưa có identity gateway, quota theo tenant nên được xử lý ở ứng dụng sau khi xác thực và phân giải tenant.

### 9.2. Một request có thể chịu nhiều limit_req

Nginx cho phép nhiều directive limit_req trong cùng context. Mỗi zone được kiểm tra; request có thể bị delay hoặc reject nếu bất kỳ giới hạn nào yêu cầu.

Điều này cho phép kết hợp:

- Per-IP guard.
- Per-user quota.
- Per-tenant quota.
- Per-server hoặc global guard.

Tuy nhiên, nhiều zone cũng làm chính sách khó giải thích hơn. Hãy ghi rõ mỗi zone bảo vệ tài nguyên nào và theo dõi trạng thái từng zone nếu cần.

## 10. CDN edge limit và origin limit là hai lớp khác nhau

Một kiến trúc có CDN và Nginx origin có thể đặt giới hạn ở cả hai nơi.

~~~text
Client
  |
  v
CDN / Edge
  |-- per-client IP rate limit
  |-- bot detection / challenge
  |-- network DDoS mitigation
  |
  v
Nginx origin
  |-- restored client IP
  |-- per-IP safety limit
  |-- trusted identity limit
  |-- upstream connection protection
  |
  v
Application
  |-- per-user / per-tenant quota
  |-- business limits
  |-- concurrency and job queue
  |
  v
Database
~~~

Mỗi lớp có góc nhìn khác nhau:

- CDN nhìn thấy client IP tại edge.
- Nginx origin nhìn thấy CDN peer và có thể khôi phục client IP từ header tin cậy.
- Application biết user, tenant, role và chi phí nghiệp vụ.
- Database biết transaction/query workload thực tế.

Không nên cấu hình cùng một con số ở mọi lớp mà không tính việc request có thể bị đếm nhiều lần. Ví dụ, CDN đã giới hạn 100 request/giây mỗi client; Nginx có thể dùng ngưỡng khác để bảo vệ origin capacity, còn ứng dụng đặt quota theo user.

### 10.1. CDN có thể làm thay đổi địa chỉ và header

Khi chuyển traffic qua CDN, địa chỉ peer tại origin thay đổi. Nếu ứng dụng trước đây dùng source IP trực tiếp để xác thực hoặc rate limit, cần cập nhật thiết kế trước khi bật proxying.

Không triển khai CDN trước rồi mới phát hiện toàn bộ user bị gom vào một vài địa chỉ edge. Hãy kiểm tra Real IP ở staging và so sánh số lượng client IP duy nhất với metrics ở CDN.

### 10.2. Origin không nên có đường bypass CDN ngoài ý muốn

Nếu CDN là nơi thực hiện bot management và DDoS filtering, cần ngăn client truy cập thẳng origin để bỏ qua edge policy. Có thể giới hạn firewall theo CDN IP ranges, dùng authenticated origin connection hoặc tunnel theo kiến trúc.

Đây là yêu cầu về mạng và trust boundary, không chỉ là một directive rate limit.

## 11. IPv6 và địa chỉ tạm thời

IPv6 có không gian địa chỉ lớn. Một thiết bị có thể dùng địa chỉ privacy tạm thời và thay đổi địa chỉ nguồn theo thời gian.

Nếu dùng toàn bộ IPv6 address làm rate-limit key:

- Một thiết bị thay đổi địa chỉ có thể tạo key mới.
- Nhiều thiết bị trong cùng một mạng có thể có địa chỉ khác nhau.
- Một prefix được cấp cho hộ gia đình hoặc tổ chức có thể bao gồm nhiều thiết bị/người dùng.

### 11.1. Có nên gom IPv6 theo /64?

Gom theo prefix, ví dụ /64, có thể giảm khả năng một thiết bị né giới hạn bằng cách xoay địa chỉ trong cùng prefix. Nhưng nó cũng làm nhiều thiết bị trong cùng mạng chia sẻ quota.

Không tự động gom mọi IPv6 về /64 mà không đo tác động:

- Một thuê bao gia đình có thể có nhiều thiết bị.
- Một tổ chức có thể dùng nhiều subnet.
- ISP có thể cấp prefix lớn hơn hoặc thay đổi delegation.
- Một mạng công cộng có thể chứa rất nhiều người dùng.

Nginx không tự động biến $binary_remote_addr thành IPv6 /64 trong limit_req_zone. Nếu cần prefix grouping, hãy dùng cơ chế chuẩn hóa IP được kiểm thử ở edge/gateway hoặc module phù hợp. Không dùng regex chuỗi IPv6 tự viết để cắt địa chỉ một cách đơn giản vì IPv6 có nhiều dạng biểu diễn rút gọn.

### 11.2. Identity quota bền vững hơn địa chỉ IP

Với người dùng đã đăng nhập, user ID hoặc tenant ID được xác minh thường ổn định hơn IP. IP vẫn có ích làm tín hiệu phụ để phát hiện abuse, nhưng không nên là định danh duy nhất cho quota nghiệp vụ.

## 12. Mạng dùng chung và chính sách ngoại lệ

Một số hệ thống muốn cho mạng nội bộ có ngưỡng cao hơn. Có thể thiết kế nhiều rate zone hoặc dùng map để phân nhóm nguồn. Tuy nhiên, allowlist không nên đồng nghĩa bỏ toàn bộ giới hạn.

Ví dụ:

- Mạng văn phòng có thể nhận ngưỡng cao hơn cho API nội bộ.
- Mạng đối tác có thể nhận quota theo API key.
- Mạng công cộng vẫn dùng IP guard rộng và quota theo account.
- Endpoint login có thể có giới hạn theo IP và theo account/email ở application layer.

Không bỏ rate limit hoàn toàn cho IP nội bộ nếu thiết bị bị xâm nhập có thể gửi traffic lớn. Hãy dùng ngưỡng khác nhau thay vì miễn trừ vô điều kiện.

### 12.1. Không để một NAT gateway quyết định quyền của cả tổ chức

Nếu IP allowlist được dùng cho quyền truy cập, mọi thiết bị đi qua gateway đó có thể được xem là cùng một nguồn tin cậy. Điều này có thể không phù hợp với thiết bị cá nhân hoặc mạng khách.

Kết hợp VPN identity, mTLS, SSO hoặc authentication ở ứng dụng khi cần phân biệt người dùng bên trong cùng một mạng.

## 13. Shared memory zone và giới hạn nhiều Nginx instance

limit_req_zone lưu trạng thái trong shared memory zone để các worker của cùng Nginx instance dùng chung bộ đếm.

Ví dụ:

~~~nginx
limit_req_zone $binary_remote_addr
    zone=per_client:20m
    rate=10r/s;
~~~

Các worker trong cùng instance dùng chung zone. Nhưng nếu hệ thống có nhiều máy Nginx độc lập với cache/zone riêng, bộ đếm không tự động được chia sẻ giữa tất cả các máy.

Ví dụ:

~~~text
Client
  |
  v
Load balancer
  |------------------|
  v                  v
Nginx A              Nginx B
zone A               zone B
counter A            counter B
~~~

Một client được chia traffic qua hai node có thể nhận tổng quota lớn hơn giới hạn cấu hình trên từng node, vì mỗi node duy trì trạng thái riêng.

### 13.1. Cách xử lý trong cụm

Các lựa chọn:

- Giới hạn tập trung tại CDN hoặc load balancer có state chung.
- Đặt quota theo user/tenant trong application hoặc API gateway có storage dùng chung.
- Dùng NGINX commercial zone synchronization nếu phiên bản/gói và kiến trúc hỗ trợ.
- Dùng một dịch vụ rate-limit phân tán bên ngoài Nginx.
- Chấp nhận per-node approximation nếu mục tiêu chỉ là bảo vệ cục bộ và mức sai lệch được cho phép.

Tài liệu Nginx mô tả tham số sync và cơ chế zone synchronization cho việc đồng bộ thông tin excessive HTTP requests là tính năng thuộc commercial subscription. Không giả định một shared memory zone open source tự đồng bộ giữa các máy.

### 13.2. Không phải lúc nào cũng cần quota phân tán chính xác

Nếu mục tiêu là bảo vệ mỗi origin node khỏi bị quá tải, per-node limit có thể hữu ích. Nếu mục tiêu là cấp đúng 1.000 request/phút cho mỗi user trên toàn hệ thống, bộ đếm per-node có thể không đủ chính xác.

Hãy xác định yêu cầu:

- **Safety limit:** giữ mỗi node trong capacity an toàn.
- **Fair-use quota:** chia sẻ quota công bằng theo user/tenant trên toàn hệ thống.
- **Billing quota:** đo chính xác mức sử dụng để tính phí hoặc áp dụng hợp đồng.

Ba mục tiêu này có yêu cầu state và độ chính xác khác nhau.

## 14. Shared memory, số lượng key và key cardinality

Mỗi giá trị key có thể cần một trạng thái trong shared memory zone. Nếu dùng key có cardinality quá lớn, zone có thể đầy.

Ví dụ tốt hơn:

- $binary_remote_addr.
- Một subject ID đã được xác minh.
- Một tenant ID có số lượng hữu hạn.
- Một khóa kết hợp từ các biến đã được chuẩn hóa.

Ví dụ rủi ro:

- Request ID mới cho mỗi request.
- Một header tùy ý do client kiểm soát.
- Toàn bộ query string chứa giá trị ngẫu nhiên.
- Raw cookie hoặc bearer token có thể xoay liên tục.
- Chuỗi dài không có giới hạn.

Khi zone đầy, Nginx có thể loại state ít được dùng gần đây để tạo state mới. Nếu vẫn không thể tạo state, request có thể bị kết thúc với lỗi. Do đó, key không kiểm soát có thể gây áp lực bộ nhớ và làm sai hành vi rate limiting.

### 14.1. Khóa rỗng không được tính

Tài liệu limit_req_zone quy định request có key rỗng không được tính vào zone.

Điều này có thể dùng có chủ đích khi map tạo key rỗng cho một nhóm được miễn một giới hạn cụ thể. Tuy nhiên, phải chắc chắn việc bỏ qua giới hạn là policy mong muốn và không thể bị client giả mạo.

Không để biến key rỗng do lỗi map hoặc thiếu header khiến toàn bộ traffic vô tình thoát rate limit.

## 15. Dry run và đánh giá tính công bằng trước khi enforce

Khi thay đổi rate limit cho mạng có NAT/CDN, không nên triển khai ngay ngưỡng chặt. Nên dùng **limit_req_dry_run** để quan sát request vượt ngưỡng mà chưa thực sự từ chối.

Ví dụ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_client:20m
        rate=10r/s;

    limit_req_dry_run on;

    server {
        location /api/ {
            limit_req zone=per_client burst=20;
            limit_req_status 429;
            proxy_pass http://application;
        }
    }
}
~~~

Trong dry run, Nginx ghi nhận trạng thái request vượt ngưỡng trong zone nhưng không thực sự giới hạn request.

### 15.1. Quan sát biến limit_req_status

Nginx cung cấp biến:

- **PASSED**: request nằm trong giới hạn.
- **DELAYED**: request bị trì hoãn.
- **REJECTED**: request bị từ chối.
- **DELAYED_DRY_RUN**: nếu dry run, request đáng lẽ bị trì hoãn.
- **REJECTED_DRY_RUN**: nếu dry run, request đáng lẽ bị từ chối.

Ví dụ log:

~~~nginx
log_format rate_limit
    'time=$time_iso8601 '
    'client=$remote_addr '
    'peer=$realip_remote_addr '
    'method=$request_method '
    'uri=$uri '
    'status=$status '
    'limit=$limit_req_status';

access_log /var/log/nginx/rate-limit.log rate_limit;
~~~

Không log raw API key, cookie hoặc Authorization để điều tra rate limiting. Nếu cần phân tích theo user, dùng mã định danh nội bộ đã được kiểm soát hoặc metrics tổng hợp.

### 15.2. Đo false positive

Theo dõi:

- Tỷ lệ 429 theo endpoint.
- Số lượng IP có nhiều 429.
- Tỷ lệ user bị 429 trong cùng một NAT group.
- Request rate ở CDN và Nginx origin.
- Mức sử dụng backend trước/sau khi áp dụng.
- Số lượng user gửi ticket khiếu nại.
- Sự khác biệt giữa giờ cao điểm và bình thường.

Nếu một IP có rất nhiều user hợp lệ và tỷ lệ 429 cao, đó có thể là dấu hiệu quota per-IP quá chặt. Không tự động allowlist IP đó mà chưa hiểu ai đang dùng chung địa chỉ.

## 16. Cấu hình mẫu: CDN + Nginx + rate limit nhiều tầng

Ví dụ sau minh họa một origin Nginx nhận traffic từ CDN, khôi phục client IP và áp dụng hai lớp giới hạn. Dải IP trong cấu hình là placeholder tài liệu; phải thay bằng danh sách chính thức của CDN đang sử dụng.

~~~nginx
http {
    # 1. Tin cậy các CDN edge CIDR đã xác minh.
    # Thay dải ví dụ bằng toàn bộ danh sách provider hiện hành.
    set_real_ip_from 192.0.2.0/24;

    # Ví dụ Cloudflare. CDN khác dùng header theo tài liệu provider.
    real_ip_header CF-Connecting-IP;
    real_ip_recursive off;

    # 2. Khóa theo subject do identity gateway tin cậy cung cấp.
    # Không nhận header client tự đặt: gateway phải strip và overwrite.
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    # 3. IP guard rộng để bảo vệ origin.
    limit_req_zone $binary_remote_addr
        zone=per_ip_guard:20m
        rate=100r/s;

    # 4. Quota theo subject; anonymous fallback dùng IP.
    limit_req_zone $requester_key
        zone=per_requester:20m
        rate=5r/s;

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    log_format rate_limit
        'time=$time_iso8601 '
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'limit=$limit_req_status';

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/rate-limit.log rate_limit;

        location /api/ {
            limit_req zone=per_ip_guard burst=200 nodelay;
            limit_req zone=per_requester burst=10;
            limit_req_status 429;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            # Gửi địa chỉ client đã được Real IP module xác minh.
            # Chỉ giữ chuỗi XFF nhiều hop nếu ứng dụng thực sự cần
            # và toàn bộ proxy chain đã được chuẩn hóa, tin cậy.
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://application;
        }
    }
}
~~~

Điều kiện triển khai:

- Real IP module phải có trong binary Nginx.
- Firewall origin chỉ cho phép nguồn CDN hợp lệ nếu CDN là trust boundary.
- Danh sách CIDR phải được cập nhật khi provider thay đổi.
- Header X-Verified-Subject chỉ được nhận từ gateway đã xác thực và ghi đè header client.
- Nếu không có identity gateway, bỏ phần per_requester theo subject và dùng quota ở application.
- Rate 100r/s và 5r/s chỉ là giá trị ví dụ, phải đo bằng traffic thực.
- Chạy dry run, kiểm thử nhiều người dùng sau NAT và xác minh 429 trước khi enforce.

## 17. Troubleshooting: mọi người dùng sau NAT cùng nhận 429

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nhiều người dùng trong văn phòng cùng nhận 429 | Họ dùng chung một public NAT IP và cùng bucket | So sánh $remote_addr, egress IP và số người dùng bị ảnh hưởng. |
| Người dùng mạng di động thường xuyên bị giới hạn | ISP dùng CGNAT cho nhiều thuê bao | Kiểm tra egress IP và tỷ lệ 429 theo mạng/nhà cung cấp. |
| Nginx chỉ thấy vài IP CDN | Real IP chưa được cấu hình hoặc header không được tin cậy đúng cách | Kiểm tra $remote_addr, $realip_remote_addr và CDN header. |
| Tất cả client qua CDN dùng chung quota | Rate key vẫn là IP edge | Cấu hình Real IP từ trusted CDN ranges và test nhiều client. |
| Client gửi XFF giả và thay đổi quota | Nginx dùng trực tiếp $http_x_forwarded_for hoặc trust proxy quá rộng | Dùng Real IP module và thu hẹp set_real_ip_from. |
| Request qua CDN hoạt động nhưng direct origin bị chặn | Firewall chỉ cho phép CDN | Đây có thể là policy mong muốn; xác minh health check và quản trị. |
| Một user thay IP và có thêm quota | Rate limit chỉ theo IP | Bổ sung quota theo user/API client đã xác thực. |
| Nhiều user dùng chung API key | Quota theo key gom nhiều người dùng | Xác định key đại diện cho service hay user; chọn quota phù hợp. |
| Một tenant làm cạn quota của tenant khác | Key dùng chung hoặc tenant ID không được phân giải đúng | Kiểm tra identity gateway và key construction. |
| Zone đầy hoặc state bị loại liên tục | Key cardinality quá cao hoặc zone quá nhỏ | Kiểm tra key, kích thước zone và số lượng identity/IP duy nhất. |
| Một số request không bị tính | Key map trả chuỗi rỗng | Kiểm tra map, header identity và log. |
| Một node chặn, node khác cho qua | Các Nginx instance có zone state riêng | Kiểm tra traffic distribution và giải pháp zone synchronization/quota tập trung. |
| HTTP/2 user bị 429 dù ít TCP socket | Nhiều request multiplexed cùng một client key | Kiểm tra request rate và limit_conn semantics. |
| Sau khi bật Real IP, log peer biến mất | Chỉ log $remote_addr | Ghi thêm $realip_remote_addr để thấy proxy peer ban đầu. |
| CDN đã rate limit nhưng origin vẫn quá tải | Origin có direct path hoặc ngưỡng origin không phù hợp | Kiểm tra firewall, CDN bypass và backend capacity. |

### Quy trình chẩn đoán

1. Xác định Nginx đang nhận request trực tiếp, qua NAT, load balancer hay CDN.
2. Ghi nhận $remote_addr và $realip_remote_addr.
3. Xác định limit_req_zone dùng key nào.
4. Kiểm tra Real IP module có được build và cấu hình không.
5. Kiểm tra peer có nằm trong set_real_ip_from không.
6. Kiểm tra header client IP do proxy gửi và thứ tự proxy chain.
7. So sánh request của nhiều client sau cùng NAT hoặc CDN edge.
8. Kiểm tra $limit_req_status và tỷ lệ 429 theo route.
9. Kiểm tra key cardinality và trạng thái shared memory zone.
10. Nếu có nhiều Nginx node, xác định bộ đếm được chia sẻ hay độc lập.
11. Đánh giá có cần quota theo user, API client hoặc tenant không.
12. Không nới rate limit cho cả hệ thống chỉ dựa trên một khiếu nại; đo false positive và điều chỉnh đúng nhóm.

## 18. Lab A: quan sát NAT dùng chung một bucket

Mục tiêu là chứng minh rate limit theo IP gom request của nhiều thiết bị sau cùng một NAT.

### 18.1. Sơ đồ

~~~text
Client A ----\
Client B -----+--> NAT gateway --> Nginx :8080 --> Test backend
Client C ----/
~~~

Điều kiện:

- Một Nginx lab có limit_req module.
- Một backend thử nghiệm.
- Hai hoặc nhiều client đi qua cùng public egress IP.
- Chỉ thực hiện trong mạng lab được phép.

### 18.2. Cấu hình

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=nat_lab:10m
        rate=2r/s;

    log_format nat_lab
        'client=$remote_addr '
        'status=$status '
        'limit=$limit_req_status '
        'uri=$uri';

    server {
        listen 8080;
        server_name localhost;

        access_log /var/log/nginx/nat-lab.log nat_lab;

        location /test/ {
            limit_req zone=nat_lab burst=2 nodelay;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

### 18.3. Kiểm tra cú pháp

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

### 18.4. Gửi request từ client A

~~~bash
curl -i http://nginx-lab.example.test:8080/test/ping
~~~

Gửi một chuỗi request nhỏ từ client A, quan sát status và log.

### 18.5. Gửi request từ client B cùng NAT

Trong khi bucket vẫn còn trạng thái từ client A, gửi request từ client B. Nếu hai client đi qua cùng public egress IP, Nginx dùng cùng key và trạng thái bucket.

Kết quả có thể là client B bị delay hoặc nhận 429 dù bản thân client B chưa gửi nhiều request.

### 18.6. So sánh với hai egress IP khác nhau

Lặp lại thử nghiệm từ một client đi qua public egress IP khác. Nginx sẽ tạo một key khác và bucket khác.

Ghi lại:

- Client nào dùng chung IP.
- Giá trị $remote_addr.
- Số request gửi trong khoảng thời gian.
- Trạng thái PASSED/DELAYED/REJECTED.
- Tỷ lệ request hợp lệ bị từ chối.

## 19. Lab B: mô phỏng CDN và khôi phục client IP

Lab này kiểm tra tình huống origin chỉ thấy địa chỉ proxy nếu chưa cấu hình Real IP.

### 19.1. Mô hình

~~~text
Client A ----\
              +--> Reverse proxy lab --> Nginx origin
Client B ----/       proxy IP: 10.20.0.10
~~~

Reverse proxy lab phải ghi đè hoặc tạo header client IP theo một quy tắc được kiểm soát. Không dùng header do client gửi trực tiếp làm dữ liệu thử nghiệm đáng tin.

### 19.2. Cấu hình origin trước khi bật Real IP

~~~nginx
limit_req_zone $binary_remote_addr
    zone=origin_ip:10m
    rate=2r/s;

server {
    listen 8080;

    location / {
        limit_req zone=origin_ip burst=2 nodelay;
        limit_req_status 429;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Gửi request từ nhiều client qua cùng proxy. Nếu không có Real IP, origin thấy peer của proxy và các client dùng chung bucket.

### 19.3. Cấu hình Real IP

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=origin_client:10m
        rate=2r/s;
}
~~~

Proxy lab phải nằm trong trusted range và tạo XFF đúng quy tắc. Gửi lại request từ hai client với hai địa chỉ client khác nhau. Nginx sẽ dùng địa chỉ đã khôi phục để tạo key riêng.

### 19.4. Kiểm thử spoofing từ nguồn không tin cậy

Gửi request trực tiếp tới origin từ một nguồn không thuộc trusted proxy và tự đặt X-Forwarded-For:

~~~bash
curl -i -H 'X-Forwarded-For: 198.51.100.77' \
  http://origin-lab.example.test:8080/
~~~

Nếu peer không nằm trong set_real_ip_from, header không được dùng để thay địa chỉ client. Kiểm tra $remote_addr trong log.

## 20. Lab C: kết hợp IP guard với identity key

Lab này mô phỏng một trusted gateway đã xác thực người dùng và chuyển subject ID nội bộ cho Nginx. Không gửi header identity từ client Internet trực tiếp vào production.

### 20.1. Cấu hình Nginx lab

~~~nginx
http {
    map $http_x_verified_subject $requester_key {
        ""      "ip:$binary_remote_addr";
        default "subject:$http_x_verified_subject";
    }

    limit_req_zone $binary_remote_addr
        zone=ip_guard:10m
        rate=20r/s;

    limit_req_zone $requester_key
        zone=per_subject:10m
        rate=2r/s;

    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        location /api/ {
            limit_req zone=ip_guard burst=20 nodelay;
            limit_req zone=per_subject burst=2;
            limit_req_status 429;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Chuẩn bị backend test ở **127.0.0.1:9000** trước khi chạy lab. Dùng proxy_pass để request đi qua access/preaccess phases và rate limiter thực sự được kiểm tra; không thay bằng return trong location vì return có thể kết thúc request ở rewrite phase trước khi limit_req chạy.

Trong môi trường lab loopback, có thể gửi header để quan sát key:

~~~bash
curl -i -H 'X-Verified-Subject: user-a' \
  http://127.0.0.1:8081/api/test
~~~

Gửi nhiều request với user-a, sau đó thử user-b. Mỗi subject có trạng thái quota riêng. Request không có subject dùng IP fallback.

Lưu ý: directive return trong ví dụ chỉ trả response lab để kiểm tra limit phase; trong production, header identity phải được một gateway đáng tin cậy xác minh và Nginx phải bị giới hạn nguồn truy cập.

### 20.2. Quan sát hai lớp

Gửi nhiều request với cùng một subject nhưng qua hai địa chỉ client khác nhau:

- Per-subject zone vẫn gom theo subject.
- Per-IP guard tách theo địa chỉ client.
- Nếu nhiều user khác nhau đi qua cùng NAT, per-IP guard vẫn là một giới hạn chung.

Hãy chọn ngưỡng IP đủ rộng để guardrail không trở thành nguồn false positive thường xuyên.

## 21. Checklist thiết kế rate limit công bằng

### Xác định đối tượng

- Xác định quota dành cho IP, user, API client, tenant hay toàn dịch vụ.
- Không coi một IP là một người dùng.
- Xác định mạng NAT, CGNAT, VPN, proxy và CDN trong đường đi.
- Phân loại endpoint theo chi phí và mức độ nhạy cảm.

### Xác định client IP

- Kiểm tra địa chỉ peer Nginx nhận được.
- Dùng Real IP module khi có trusted proxy.
- Chỉ khai báo CIDR của proxy thực sự được tin cậy.
- Dùng header client IP theo tài liệu provider.
- Không lấy X-Forwarded-For trực tiếp làm rate-limit key.
- Giữ log $realip_remote_addr để điều tra proxy peer.
- Giới hạn truy cập trực tiếp tới origin khi CDN là trust boundary.

### Thiết kế quota

- Dùng IP guardrail rộng cho anonymous/abuse traffic.
- Dùng identity quota khi danh tính đã được xác minh.
- Dùng tenant quota cho tài nguyên chia sẻ theo tổ chức.
- Đặt rate và burst theo endpoint.
- Kiểm tra NAT fairness trước khi chọn ngưỡng thấp.
- Không cho key tùy ý do client gửi tạo vô hạn state.
- Theo dõi shared memory zone và số lượng key.

### Triển khai và vận hành

- Bật dry run để đo traffic trước khi enforce.
- Ghi $limit_req_status và địa chỉ client/peer phù hợp.
- Theo dõi 429 theo route, NAT group và user.
- Kiểm tra nhiều Nginx node có chia sẻ state hay không.
- Kiểm tra CDN edge limit và origin limit có mục tiêu khác nhau.
- Có quy trình điều chỉnh ngưỡng và xử lý khiếu nại.
- Không ghi raw token, API key hoặc cookie vào log.

## 22. Bài tập và câu hỏi tự kiểm tra

### Bài 1. NAT và fairness

Một văn phòng có 300 nhân viên dùng chung một public IP. API được giới hạn 10 request/giây/IP. Hãy giải thích vì sao một nhóm người dùng có thể làm những người khác nhận 429. Đề xuất một chính sách có IP guard và quota theo user.

### Bài 2. CGNAT

Một ứng dụng di động nhận nhiều phản ánh 429 từ thuê bao của cùng một nhà mạng. Hãy xác định CGNAT có thể là nguyên nhân như thế nào và đề xuất dữ liệu cần thu thập trước khi tăng ngưỡng.

### Bài 3. CDN và Real IP

Origin Nginx đứng sau CDN nhưng log chỉ ghi một số IP edge. Hãy viết cấu hình Real IP theo header do CDN cung cấp và giải thích vai trò của set_real_ip_from.

### Bài 4. X-Forwarded-For spoofing

Một cấu hình dùng trực tiếp $http_x_forwarded_for làm limit key. Nêu ít nhất ba cách key này có thể bị thay đổi hoặc không ổn định. Viết phương án thay thế.

### Bài 5. Chuỗi proxy

Request đi qua client, proxy A, proxy B và Nginx. Giải thích cách real_ip_recursive on hoạt động khi chỉ A và B được khai báo trusted. Vì sao phải biết thứ tự proxy append XFF?

### Bài 6. Cloudflare header

Cloudflare gửi CF-Connecting-IP tới origin. Hãy giải thích vì sao chỉ khai báo real_ip_header là chưa đủ và vì sao origin nên giới hạn traffic theo Cloudflare IP ranges hoặc cơ chế xác thực origin.

### Bài 7. API key và user quota

Một dịch vụ có API key được nhiều tiến trình dùng chung. Bạn muốn quota theo customer account thay vì theo secret key. Đề xuất cách gateway ánh xạ API key thành subject ID và chuyển thông tin đã xác minh tới Nginx/application.

### Bài 8. IPv6 privacy address

Một client có thể thay đổi IPv6 privacy address. So sánh limit key theo /128 với grouping theo /64. Nêu nguy cơ false positive khi nhiều thiết bị cùng prefix.

### Bài 9. Nhiều Nginx instance

Một user được phân traffic qua ba Nginx node, mỗi node có zone riêng với rate 10r/s. Vì sao tổng quota có thể lớn hơn 10r/s? Nêu các lựa chọn đồng bộ hoặc quota tập trung.

### Bài 10. Dry run và khiếu nại

Một đợt rollout rate limit tạo nhiều 429 ở mạng trường học. Hãy đề xuất quy trình dùng dry run, log client/peer, đo số user chia sẻ IP và điều chỉnh ngưỡng mà vẫn giữ guardrail chống abuse.

### Câu hỏi tự kiểm tra

1. Vì sao một IP public không tương đương một user?
2. NAT làm các request được gom vào bucket như thế nào?
3. CGNAT khác NAT gia đình ở phạm vi chia sẻ ra sao?
4. Vì sao mạng trường học hoặc doanh nghiệp dễ gặp false positive?
5. CDN khiến origin nhìn thấy địa chỉ nào?
6. CF-Connecting-IP có vai trò gì?
7. Vì sao phải cấu hình set_real_ip_from?
8. real_ip_header xác định điều gì?
9. real_ip_recursive on chọn địa chỉ nào trong chuỗi trusted proxy?
10. $remote_addr khác $realip_remote_addr như thế nào sau khi khôi phục IP?
11. Vì sao không nên dùng $http_x_forwarded_for trực tiếp làm key?
12. PROXY protocol truyền thông tin gì?
13. limit_conn cũng bị ảnh hưởng bởi NAT như thế nào?
14. Per-IP quota khác per-user quota ở điểm nào?
15. Khi nào nên dùng per-tenant quota?
16. Vì sao raw API key không phải subject ID tốt?
17. Gateway phải làm gì với header identity do client gửi?
18. Vì sao per-IP guard nên rộng hơn quota user trong mạng dùng chung?
19. IPv6 privacy address ảnh hưởng /128 rate key ra sao?
20. Grouping theo /64 có thể gây false positive nào?
21. Shared memory zone được chia sẻ giữa những process nào?
22. Nginx open source có tự đồng bộ limit state giữa các máy không?
23. Commercial zone synchronization có vai trò gì?
24. Key cardinality cao ảnh hưởng shared memory thế nào?
25. Vì sao key rỗng không được tính?
26. limit_req_dry_run giúp đánh giá policy ra sao?
27. $limit_req_status có các giá trị nào?
28. Vì sao CDN limit và origin limit có thể dùng ngưỡng khác nhau?
29. Khi nào nên chuyển quota sang application layer?
30. Cần log gì để điều tra 429 mà không lộ credential?

## 23. Kiến thức cần ghi nhớ

- Một IP public có thể đại diện cho nhiều người dùng do NAT, CGNAT, proxy, VPN hoặc CDN.
- Rate limit theo $binary_remote_addr là giới hạn theo địa chỉ mà Nginx đang nhận diện, không phải quota theo người dùng.
- NAT làm nhiều client chia sẻ một bucket; quota quá thấp có thể khiến người dùng hợp lệ cùng nhận 429.
- Khi đứng sau CDN, origin thường thấy IP edge. Cần khôi phục client IP từ header do CDN cung cấp và chỉ tin kết nối từ trusted proxy.
- Real IP module dùng set_real_ip_from để xác định peer đáng tin, real_ip_header để chọn header và real_ip_recursive để xử lý chuỗi proxy.
- Không dùng trực tiếp $http_x_forwarded_for làm rate-limit key; hãy khôi phục IP trước rồi dùng $binary_remote_addr.
- $remote_addr sau Real IP phản ánh client đã khôi phục; $realip_remote_addr giữ peer proxy ban đầu.
- limit_conn cũng có thể gom nhiều người dùng sau NAT vào một bộ đếm concurrency.
- Per-IP guardrail hữu ích cho abuse traffic; quota theo user/API client/tenant phù hợp hơn với công bằng và chính sách sử dụng.
- Identity header chỉ đáng tin khi gateway xác thực, xóa header client và ghi đè bằng subject ID nội bộ.
- IPv6 privacy address có thể thay đổi; grouping theo prefix giảm né quota nhưng tăng nguy cơ gộp nhiều thiết bị.
- Shared memory zone chia sẻ state giữa worker của cùng Nginx instance; nhiều node độc lập cần cơ chế đồng bộ hoặc quota tập trung nếu cần giới hạn toàn cụm chính xác.
- Key cardinality quá cao làm tăng áp lực shared memory; tránh key từ header tùy ý, token hoặc request ID.
- Dùng dry run, $limit_req_status, log client/peer và metrics 429 để đo false positive trước khi enforce.
- CDN, Nginx và application có góc nhìn khác nhau; đặt rate limit ở đúng lớp và theo đúng mục tiêu.

### Tài liệu chính thức để đối chiếu

- Nginx — HTTP request rate limiting module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- Nginx — HTTP Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — HTTP connection limiting module: https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Nginx — Stream zone synchronization module: https://nginx.org/en/docs/stream/ngx_stream_zone_sync_module.html
- Cloudflare — HTTP headers, CF-Connecting-IP and X-Forwarded-For: https://developers.cloudflare.com/fundamentals/reference/http-headers/
- Cloudflare — Restoring original visitor IPs: https://developers.cloudflare.com/support/troubleshooting/restoring-visitor-ips/restoring-original-visitor-ips/

Các IP, CIDR, rate, burst, hostname và subject ID trong ví dụ chỉ để minh họa. Trước production, xác minh proxy chain và danh sách trusted CIDR hiện hành, kiểm tra origin không bị truy cập vòng qua CDN ngoài ý muốn, đo tỷ lệ 429 trên các mạng dùng chung và thử policy ở dry run trước khi enforce.
