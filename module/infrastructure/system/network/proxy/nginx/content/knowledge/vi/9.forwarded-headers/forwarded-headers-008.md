# Phân biệt $remote_addr và $realip_remote_addr sau khi khôi phục IP

Khi Nginx đứng trực tiếp trước người dùng, địa chỉ IP của kết nối mạng thường cũng là địa chỉ người dùng. Nhưng khi triển khai phía sau CDN, load balancer hoặc các reverse proxy khác, kết nối đến Nginx lại xuất phát từ **proxy gần nhất**. Nếu dùng trực tiếp địa chỉ ấy để ghi log, giới hạn tốc độ hoặc cho phép truy cập, Nginx có thể nhầm hàng nghìn client thành một địa chỉ duy nhất.

Module `ngx_http_realip_module` cho phép Nginx thay **địa chỉ client hiệu lực** dựa trên thông tin từ **proxy được tin cậy**. Sau đó hai biến quan trọng có vai trò khác nhau:

- **`$remote_addr`:** địa chỉ client **hiệu lực hiện tại**, có thể đã được Real IP thay thế.
- **`$realip_remote_addr`:** địa chỉ **ban đầu của peer kết nối đến Nginx**, được lưu khi module Real IP thực hiện thay thế.

Đây là nội dung trọng tâm của phần **Header và IP gốc** trong module **NETWORK_PROXY_NGINX**. Hiểu đúng hai biến giúp vận hành web server và reverse proxy với virtual host, location, upstream, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, `limit_req` và logging. Quan trọng hơn, nó giúp không biến một HTTP header do client kiểm soát thành bằng chứng giả về danh tính.

Sau bài học, bạn có thể giải thích đường đi của IP qua nhiều proxy, cấu hình `set_real_ip_from`/`real_ip_header`/`real_ip_recursive`, so sánh hai biến trong log, kiểm thử các trường hợp giả mạo XFF và lựa chọn chính sách chuyển tiếp IP đến backend.

## 1. Phân biệt peer TCP, forwarded header và IP hiệu lực

### 1.1. IP của kết nối tới Nginx không nhất thiết là IP client

Xét topology minh họa:

~~~mermaid
flowchart LR
    C["Client<br/>198.51.100.23"] --> E["Edge proxy<br/>10.0.0.10"]
    E --> L["Load balancer<br/>10.0.0.20"]
    L --> N["Nginx origin<br/>10.0.0.30"]
    N --> A["Backend"]
~~~

Các địa chỉ trong hình dành cho ví dụ. Nginx origin nhận kết nối từ **`10.0.0.20`**, không phải trực tiếp từ `198.51.100.23`.

Khi chưa có Real IP:

~~~text
Peer của socket:   10.0.0.20
$remote_addr:      10.0.0.20
$realip_remote_addr: chưa có địa chỉ được Real IP lưu do thay thế
~~~

Ở tầng mạng, `10.0.0.20` là thông tin đúng. Nginx không thể tự suy ra client ở phía trước nhiều tầng proxy nếu không nhận thêm thông tin hợp lệ.

### 1.2. Header X-Forwarded-For mô tả đường đi

Một chuỗi forwarded header có thể là:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10
~~~

Với topology ở trên, phần tử đầu là client; phần tử tiếp theo là edge proxy. Địa chỉ `10.0.0.20` là peer sát Nginx nên **không nhất thiết xuất hiện trong XFF**, vì load balancer có thể gửi nguyên chuỗi header đã nhận.

Quan trọng: `X-Forwarded-For` chỉ là **header HTTP**. Client Internet cũng có thể tự viết:

~~~http
X-Forwarded-For: 192.0.2.99
~~~

Chính vì thế, **`$http_x_forwarded_for` là dữ liệu đầu vào chưa được tin cậy** cho đến khi xác minh nguồn proxy và quy tắc tạo header. Nó không phải giá trị đồng nghĩa với “IP thật”.

### 1.3. Khi Real IP được cấu hình đúng

Nếu Nginx tin các hop proxy phù hợp và chọn client từ chuỗi XFF:

~~~text
Peer TCP ban đầu:          10.0.0.20
XFF nhận được:             198.51.100.23, 10.0.0.10
$remote_addr sau Real IP:  198.51.100.23
$realip_remote_addr:       10.0.0.20
~~~

Địa chỉ dùng cho logic Nginx chuyển thành **IP client hiệu lực**, còn địa chỉ peer ban đầu được giữ để kiểm toán. Như vậy, trong tình huống có Real IP, dùng `$realip_remote_addr` để rate-limit theo client thường là một sai lầm: nó có thể luôn là cùng một IP load balancer.

## 2. Từ điển các biến liên quan

| Biến | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| `$remote_addr` | Địa chỉ client **hiệu lực hiện tại** của request | Ban đầu là peer mạng; có thể được Real IP thay đổi |
| `$realip_remote_addr` | Địa chỉ gốc **trước khi Real IP thay thế** | Thường là proxy sát Nginx; nếu không có thay thế, log có thể hiển thị `-` |
| `$http_x_forwarded_for` | Nội dung request header `X-Forwarded-For` | Có thể chứa nhiều IP, thông tin giả, khoảng trắng |
| `$http_x_real_ip` | Nội dung request header `X-Real-IP` | Thường là một IP do proxy cung cấp; không tự được xác thực |
| `$proxy_protocol_addr` | Địa chỉ nguồn trong phần mở đầu **PROXY protocol** | Chỉ có ý nghĩa với listener nhận PROXY protocol |
| `$binary_remote_addr` | Biểu diễn nhị phân của IP client hiệu lực | Thường dùng làm khóa tiết kiệm bộ nhớ cho `limit_req_zone` |
| `$remote_port` | Cổng nguồn hiệu lực | Real IP có thể cập nhật khi nguồn chứa cổng hợp lệ |
| `$realip_remote_port` | Cổng nguồn gốc trước thay thế | Có ích khi cần chẩn đoán thông tin kết nối |

**Không đánh đồng:**

- `$remote_addr` **không luôn là IP của TCP peer** sau khi Real IP hoạt động.
- `$realip_remote_addr` **không luôn là IP của người dùng ngoài Internet**; trong topology phổ biến, nó là IP proxy gần nhất.
- `$http_x_forwarded_for` **không đồng nghĩa IP đã được xác minh**.
- `$proxy_protocol_addr` **không tự sửa `$remote_addr`** nếu chưa có cách cấu hình Real IP phù hợp.

Khi Real IP không thực hiện thao tác thay thế cho request, việc `$realip_remote_addr` không có giá trị riêng không có nghĩa socket không có địa chỉ nguồn. Lúc đó `$remote_addr` vẫn là địa chỉ hiệu lực đang được biết đến.

## 3. Ba directive quan trọng của Real IP

Module `ngx_http_realip_module` cung cấp các directive sau tại những ngữ cảnh HTTP phù hợp như `http`, `server` và `location`.

### 3.1. `set_real_ip_from` xác định peer được tin

~~~nginx
set_real_ip_from 10.0.0.20;
set_real_ip_from 10.0.0.10;
~~~

Các IP trên là proxy được quản trị theo mô hình phần 1. `set_real_ip_from` cho phép chọn **địa chỉ hoặc dải địa chỉ của những nguồn đáng tin được quyền cung cấp thông tin thay thế IP**.

Cũng có thể dùng CIDR khi thật sự cần:

~~~nginx
set_real_ip_from 10.0.0.0/24;
set_real_ip_from 2001:db8:100::/64;
~~~

Nhưng phạm vi cho phép phải nhỏ nhất có thể. Không dùng:

~~~nginx
# KHÔNG an toàn cho listener có thể nhận kết nối từ Internet:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
~~~

Tin mọi địa chỉ khiến người gửi không đáng tin có thể điều khiển IP hiệu lực bằng header giả. Thêm nữa, `set_real_ip_from` không phải firewall. Cần bảo đảm listener origin chỉ nhận những nguồn được phép qua firewall, security group hoặc network policy phù hợp.

### 3.2. `real_ip_header` chọn nguồn mang địa chỉ

Phổ biến nhất:

~~~nginx
real_ip_header X-Forwarded-For;
~~~

Một proxy có thể gửi header đơn:

~~~nginx
real_ip_header X-Real-IP;
~~~

Hoặc load balancer có thể dùng PROXY protocol:

~~~nginx
real_ip_header proxy_protocol;
~~~

Hãy chọn một nguồn có quy trình bảo đảm tính đúng đắn **ở biên tin cậy**. Không nên thiết kế cấu hình với giả định Nginx tự so sánh và gộp XFF, X-Real-IP và PROXY protocol để chọn giá trị “đáng tin nhất”.

`Forwarded` theo RFC 7239 có cấu trúc như `for=198.51.100.23;proto=https;host=app.example.test`. Nó không cùng định dạng với XFF; không mặc định module Real IP sẽ tự giải mã toàn bộ cấu trúc RFC 7239 để lấy client IP. Nếu hạ tầng chỉ truyền `Forwarded`, cần cơ chế chuẩn hóa đáng tin và đã kiểm chứng.

### 3.3. `real_ip_recursive` chọn IP từ chuỗi XFF

~~~nginx
real_ip_recursive on;
~~~

Giá trị mặc định là `off`:

- **`off`:** khi peer trực tiếp thuộc danh sách tin cậy, dùng **địa chỉ cuối cùng** phù hợp trong chuỗi của header cấu hình.
- **`on`:** khi peer trực tiếp được tin cậy, duyệt chuỗi từ phía phải và tìm **địa chỉ cuối cùng không thuộc tập proxy tin cậy**.

Ví dụ:

~~~text
TCP peer tới Nginx:    10.0.0.20
X-Forwarded-For:       198.51.100.23, 10.0.0.10
set_real_ip_from:      10.0.0.20 và 10.0.0.10
~~~

| Chế độ | `$remote_addr` | `$realip_remote_addr` |
|---|---|---|
| `real_ip_recursive off;` | `10.0.0.10` | `10.0.0.20` |
| `real_ip_recursive on;` | `198.51.100.23` | `10.0.0.20` |

Nếu chỉ có `set_real_ip_from 10.0.0.20;` mà **thiếu `10.0.0.10`**, Nginx ở chế độ đệ quy có thể dừng tại `10.0.0.10` vì đây là địa chỉ không được công nhận là proxy tin cậy.

Bật `real_ip_recursive on` không tự chống giả mạo. Độ tin cậy cuối cùng vẫn phụ thuộc proxy sát Nginx và các proxy được tin cậy đã **tạo, làm sạch và chuyển tiếp header đúng cách** hay chưa.

## 4. Ví dụ cấu hình Nginx đầy đủ với log và rate limit

Ví dụ: client đi qua edge `10.0.0.10` và LB `10.0.0.20`; Nginx origin nghe cổng `8080`; backend API ở `127.0.0.1:9000`.

~~~nginx
events {
    worker_connections 1024;
}

http {
    # Danh sách proxy được tin cậy, không phải mọi máy Internet.
    set_real_ip_from 10.0.0.20;
    set_real_ip_from 10.0.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    # Sau Real IP: remote_addr là IP client hiệu lực.
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=5r/s;
    limit_req_status 429;

    log_format realip_audit
        'effective="$remote_addr" peer="$realip_remote_addr" '
        'xff="$http_x_forwarded_for" '
        'host="$host" request="$request" status=$status '
        'upstream="$upstream_addr"';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/realip-audit.log realip_audit;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            limit_req zone=per_client burst=10 nodelay;

            proxy_set_header Host              $host;
            proxy_set_header X-Real-IP         $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For   $remote_addr;

            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

Đây là **cấu hình nguyên khối minh họa**; nếu bản cài đã có `events` và `http`, chỉ đưa những directive vào đúng ngữ cảnh tương ứng thay vì lồng thêm khối `http`. Các log path, account và thư mục phải có quyền phù hợp; cần backend thật sự chạy để thử endpoint API.

**Lý do dùng `X-Forwarded-For $remote_addr` ở ví dụ:** Nginx origin được coi là điểm xác minh IP cuối cùng trước backend. Backend được cung cấp **một IP client hiệu lực** thay vì một chuỗi XFF chưa được kiểm toán. Cách này không giữ lịch sử đầy đủ các hop; lịch sử có thể được lưu trong log của origin nếu cần truy vết. Nếu ứng dụng cần lịch sử hop, phải thiết kế quy tắc khác có kiểm chứng, không đơn giản append một biến.

### 4.1. Kết quả minh họa

Kết nối origin nhận:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10
~~~

Với peer `10.0.0.20` và `real_ip_recursive on`:

~~~text
$remote_addr         = 198.51.100.23
$realip_remote_addr  = 10.0.0.20
$http_x_forwarded_for = 198.51.100.23, 10.0.0.10
~~~

Một dòng access log có thể như sau:

~~~text
effective="198.51.100.23" peer="10.0.0.20" xff="198.51.100.23, 10.0.0.10" host="api.example.test" request="GET /api/items HTTP/1.1" status=200 upstream="127.0.0.1:9000"
~~~

Trong khi backend nhận:

~~~http
X-Real-IP: 198.51.100.23
X-Forwarded-For: 198.51.100.23
~~~

Như vậy, thông tin **phục vụ ứng dụng** và thông tin **phục vụ kiểm toán mạng** có mục đích khác nhau. Cần giữ cả hai trong thiết kế log/trust, không thay biến này bằng biến kia theo cảm tính.

## 5. Tác động của Real IP đến tính năng Nginx

| Tính năng | Khi Real IP chưa khôi phục | Khi Real IP khôi phục đúng |
|---|---|---|
| `access_log` dùng `$remote_addr` | Thấy IP LB/edge | Thấy IP client hiệu lực |
| Log `$realip_remote_addr` | Có thể trống nếu chưa thay thế | Thấy IP peer ban đầu, thường là LB |
| `limit_req_zone $binary_remote_addr` | Nhiều client bị gộp chung một khóa IP LB | Có thể phân biệt client theo IP ngoài Internet |
| `allow`/`deny` | Áp điều kiện theo IP proxy | Áp điều kiện theo IP client hiệu lực |
| `geo` và các chính sách dựa trên IP | Có thể nhầm vùng IP của proxy | Dựa trên IP đã khôi phục; vẫn có hạn chế với VPN/NAT |
| `proxy_set_header X-Real-IP $remote_addr` | Chuyển IP proxy đến backend | Chuyển client IP đã chọn |
| `$proxy_add_x_forwarded_for` | Nối IP hiệu lực hiện tại | **Có thể nối IP client đã được khôi phục**, không phải peer gốc |

Địa chỉ IP không phải định danh người dùng được xác thực. Nhiều người có thể dùng chung một IP qua NAT hoặc proxy; một người có thể thay IP. Với tài khoản đăng nhập, quota theo API key hay quyền quản trị, cần cơ chế xác thực/ủy quyền phù hợp ngoài IP.

### 5.1. Rate limit bị gộp theo một proxy

Một Nginx chưa có Real IP dùng:

~~~nginx
limit_req_zone $binary_remote_addr zone=rate:10m rate=10r/s;
~~~

Nếu mọi request đến từ `10.0.0.20`, mọi người dùng sau LB chia sẻ **cùng khóa**. Họ có thể đồng loạt nhận 429. Giải pháp không phải tăng tốc độ vô hạn; trước tiên phải xác định đúng nguồn IP client và kiểm tra tính tin cậy của forwarded header.

Sau khi khôi phục IP đúng, `$binary_remote_addr` dựa trên IP client hiệu lực. Vẫn có thể có nhiều người chung NAT, do đó quota cần được thiết kế theo mức độ phù hợp với sản phẩm.

### 5.2. Access control dựa vào IP

Ví dụ một endpoint quản trị:

~~~nginx
location /admin/ {
    allow 198.51.100.0/24;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Nếu Nginx dùng Real IP đúng, điều kiện `allow`/`deny` dựa trên địa chỉ client hiệu lực. Nếu tin header từ Internet, người gửi có thể giả mạo IP nằm trong allowlist và vượt bộ lọc.

IP allowlist chỉ là **một lớp bảo vệ**, không phải phương pháp xác thực đầy đủ; nên kết hợp authentication, authorization và giới hạn đường mạng cho quản trị.

## 6. Cạm bẫy của $proxy_add_x_forwarded_for sau Real IP

Cấu hình phổ biến ở reverse proxy:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

Biến `$proxy_add_x_forwarded_for` tạo giá trị bằng **XFF đã nhận** cộng với `$remote_addr` ở cuối, ngăn cách bởi dấu phẩy. Nhưng nếu Nginx đã chạy Real IP, `$remote_addr` **có thể không còn là peer TCP gốc**.

Ví dụ:

~~~text
Peer TCP ban đầu:         10.0.0.20
XFF trước Nginx:          198.51.100.23, 10.0.0.10
$remote_addr sau Real IP: 198.51.100.23
~~~

Nếu append với `$proxy_add_x_forwarded_for`:

~~~http
X-Forwarded-For: 198.51.100.23, 10.0.0.10, 198.51.100.23
~~~

IP cuối vừa nối là **client IP đã khôi phục**, không phải IP load balancer `10.0.0.20`. Backend nào giả định phần tử cuối luôn là hop sát origin sẽ hiểu nhầm chuỗi này.

Vì vậy phải xác định **chính sách header của từng hop**:

- **Edge nhận Internet trực tiếp:** thông thường nên loại bỏ XFF do client tự mang tới và tạo header từ IP kết nối thật, chẳng hạn `proxy_set_header X-Forwarded-For $remote_addr;` khi edge chưa dùng Real IP.
- **Proxy trung gian quản trị:** nếu chưa thay `$remote_addr` và chỉ nhận từ edge tin cậy, có thể append để ghi nhận peer mà nó thấy.
- **Origin đã khôi phục IP:** chuyển IP hiệu lực đã xác minh đến backend hoặc dùng định dạng chuỗi proxy có kiểm chứng riêng; không tự động cho rằng append sẽ tái tạo được chuỗi hop vật lý.

Không thể dùng một cấu hình `proxy_set_header` giống hệt cho mọi tầng mà không xem xét tại mỗi tầng `$remote_addr` hiện mang IP nào.

## 7. Trust boundary: vì sao không được tin header từ Internet?

### 7.1. Thử giả mạo header trực tiếp

Một client `203.0.113.55` tự gửi:

~~~http
GET /admin/ HTTP/1.1
Host: api.example.test
X-Forwarded-For: 198.51.100.23
~~~

Nếu `203.0.113.55` **không** được khai báo trong `set_real_ip_from`:

~~~text
Peer TCP:              203.0.113.55
XFF client tự gửi:      198.51.100.23
$remote_addr:          203.0.113.55
$realip_remote_addr:   không có giá trị thay thế mới
~~~

Đây là hành vi an toàn mong muốn. Nếu cấu hình `set_real_ip_from 0.0.0.0/0;` cho listener public, Real IP có thể chọn địa chỉ do client giả, ảnh hưởng access log, allowlist, rate limit và các quyết định backend dựa trên `X-Real-IP`.

### 7.2. Proxy trusted vẫn có thể chuyển header không đáng tin

Giả sử client gửi XFF giả `192.0.2.99`, edge thấy IP TCP thật `198.51.100.23` và **append**:

~~~http
X-Forwarded-For: 192.0.2.99, 198.51.100.23
~~~

Nginx origin bật recursive và chỉ tin các proxy phía sau có thể chọn **`198.51.100.23`**, tức địa chỉ không trusted gần bên phải nhất. Nhưng nếu ứng dụng backend lại đọc **địa chỉ ngoài cùng bên trái** từ raw XFF, nó có thể tin `192.0.2.99`.

Giải pháp tốt hơn là edge **ghi đè** header danh tính chưa kiểm soát, và downstream dùng địa chỉ đã được xác định ở ranh giới tin cậy. Sự tồn tại của một proxy tin cậy không tự làm cho mọi byte header đi qua proxy trở nên đáng tin.

### 7.3. Phải bảo vệ cả đường bypass origin

Nếu CDN hay LB bảo đảm nguồn thông tin Real IP nhưng origin vẫn có địa chỉ public, kẻ gửi có thể tìm cách gọi origin trực tiếp. Nếu IP kết nối không trusted, Real IP không thay thế — đó là kết quả tốt, nhưng endpoint vẫn có thể được truy cập qua mạng nếu không có chính sách khác.

Cần kết hợp firewall, network policy, chứng thực giữa các tầng khi thích hợp, và xác thực ứng dụng. `set_real_ip_from` là chính sách **tin nguồn IP được khai báo**, không phải chính sách **chỉ cho phép các nguồn đó truy cập**.

## 8. PROXY protocol và $proxy_protocol_addr

Một số load balancer gửi thông tin IP nguồn bằng **PROXY protocol** ở đầu kết nối, trước nội dung HTTP/TLS. Đây không phải header `X-Forwarded-For`.

Ví dụ bên trong `http`:

~~~nginx
set_real_ip_from 10.0.0.20;
real_ip_header proxy_protocol;

server {
    listen 8080 proxy_protocol;
    server_name api.example.test;

    location / {
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Cần hiểu bốn điều:

1. `listen ... proxy_protocol` khiến listener **mong đợi phần mở đầu PROXY protocol**. Nếu load balancer gửi HTTP thường, hoặc client dùng curl trực tiếp vào listener ấy, kết nối có thể bị từ chối vì sai định dạng.
2. `$proxy_protocol_addr` chứa địa chỉ được khai báo trong PROXY protocol.
3. Khi `real_ip_header proxy_protocol` được cấu hình phù hợp và peer nằm trong `set_real_ip_from`, Nginx có thể đặt `$remote_addr` bằng địa chỉ PROXY protocol và giữ peer TCP ban đầu trong `$realip_remote_addr`.
4. PROXY protocol không tự mã hóa hay xác thực người gửi. Chỉ cho load balancer được tin cậy kết nối tới listener; không mở listener rộng rồi tin chuỗi PROXY do bất kỳ client nào tự gửi.

| Trường hợp | `$remote_addr` | `$realip_remote_addr` | `$proxy_protocol_addr` |
|---|---|---|---|
| HTTP thông thường, không Real IP | Peer TCP | Có thể trống | Trống |
| XFF + Real IP thành công | IP từ chuỗi trusted | Peer TCP ban đầu | Trống nếu không có PROXY |
| PROXY protocol + Real IP thành công | Địa chỉ PROXY protocol | Peer TCP ban đầu | Địa chỉ trong PROXY |
| PROXY protocol được phân tích nhưng không áp dụng Real IP | Peer TCP | Có thể trống | Địa chỉ trong PROXY |

Không giả định PROXY protocol, XFF và header `Forwarded` chứa cùng một IP trong mọi topology. Mỗi nguồn có hành trình tạo dữ liệu và danh sách tin cậy riêng.

## 9. Ghi log đủ để kiểm toán client IP

Đặt `log_format` tại `http`:

~~~nginx
log_format ip_trace
    'client="$remote_addr" peer="$realip_remote_addr" '
    'xff="$http_x_forwarded_for" x_real_ip="$http_x_real_ip" '
    'proxy_protocol="$proxy_protocol_addr" '
    'host="$host" request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
~~~

Đặt `access_log` ở virtual host cần quan sát:

~~~nginx
access_log /var/log/nginx/ip-trace.log ip_trace;
~~~

Cách đọc log:

- **`client`:** IP hiệu lực sau Real IP, nên là địa chỉ mà policy của Nginx dùng.
- **`peer`:** IP kết nối trước thay thế, thường là proxy trực tiếp.
- **`xff`:** chuỗi header đến origin để kiểm toán, không phải danh tính đã xác thực.
- **`proxy_protocol`:** trường PROXY protocol nếu có.
- **`upstream` và `upstream_status`:** phân biệt request bị từ chối bởi Nginx với request đã đi tới backend.

Ví dụ khi thấy:

~~~text
client="198.51.100.23" peer="10.0.0.20" xff="198.51.100.23, 10.0.0.10" status=200 upstream="127.0.0.1:9000"
~~~

đó là dấu hiệu IP đã được khôi phục. Nếu liên tục thấy:

~~~text
client="10.0.0.20" peer="-" xff="198.51.100.23, 10.0.0.10" status=429 upstream="-"
~~~

cần kiểm tra Real IP chưa khôi phục hay đang lấy sai nguồn, và `limit_req` có gộp mọi client dưới IP LB hay không. Chỉ nhìn XFF có IP public chưa đủ để kết luận trust chain đã đúng.

### 9.1. Bảng phân loại lỗi

| Triệu chứng | Nguyên nhân cần kiểm tra | Hành động |
|---|---|---|
| `$remote_addr` luôn là IP load balancer | Chưa bật Real IP, peer chưa trusted, header không được gửi hoặc tên header sai | Đọc `nginx -T`, kiểm tra proxy trước và `set_real_ip_from` |
| `$remote_addr` là IP proxy trung gian | Recursive tắt hoặc thiếu dải trusted cho hop trước | Kiểm tra XFF từ phải sang trái |
| IP hiệu lực bị client điều khiển | Tin dải quá rộng, origin public có nguồn bypass | Thu hẹp trust, kiểm soát kết nối |
| `$realip_remote_addr` là IP LB | Real IP đã khôi phục IP client | Đây thường là điều đúng |
| `$realip_remote_addr` là `-` | Không có thay thế IP được lưu | Kiểm tra có cần Real IP và nguồn có hợp lệ |
| Nhiều client đồng loạt 429 | Dùng khóa IP LB cho limit | Khôi phục đúng IP hoặc chọn khóa quota phù hợp |
| Backend nhận XFF chứa IP lặp | Append sau khi `$remote_addr` đã được thay | Chỉnh quy ước forwarding ở origin |
| IPv4 đúng, IPv6 sai | Chưa cấu hình đúng IPv6 trusted ranges hoặc format | Kiểm tra CIDR, proxy IPv6 và log |
| PROXY listener lỗi ngay khi kết nối | Bên trước gửi HTTP thường, không có PROXY preamble | Đồng bộ cấu hình LB và listener |
| Backend trả 502 nhưng IP đúng | Lỗi upstream không nhất thiết liên quan Real IP | Đọc error log, `$upstream_addr` và timeout |

## 10. Quy trình kiểm thử có thể lặp lại

### 10.1. Xem module và cấu hình thực sự chạy

~~~bash
nginx -V
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` giúp xem tùy chọn build và module; `ngx_http_realip_module` có thể không có sẵn trong một số bản build. `nginx -t` kiểm tra cú pháp/tài nguyên khởi tạo; `nginx -T` in cấu hình tổng hợp, hữu ích khi directive nằm trong nhiều tệp include. Đầu ra cấu hình có thể chứa thông tin nhạy cảm; chỉ chia sẻ sau khi rà soát.

Nếu môi trường dùng systemd và đã kiểm tra cú pháp thành công, có thể dùng `sudo systemctl reload nginx`. Trong container hoặc khi dùng instance tùy chỉnh, cần dùng cơ chế tương ứng với process đang chạy.

### 10.2. Kiểm tra spoofing bằng kết nối không trusted

Ví dụ từ localhost khi `127.0.0.1` **không có** trong `set_real_ip_from`:

~~~bash
curl -i \
  -H 'Host: api.example.test' \
  -H 'X-Forwarded-For: 198.51.100.23' \
  http://127.0.0.1:8080/health
~~~

Mong đợi: `$remote_addr` vẫn là peer loopback, không phải địa chỉ giả trong XFF. Hãy đọc log, vì response `200 ok` tự nó không chứng minh IP không bị thay.

Nếu cố ý cho phép loopback làm proxy trong phòng lab, kết quả sẽ khác; không dùng cấu hình trust thử nghiệm làm mặc định production.

### 10.3. Kiểm tra từ proxy được tin cậy

Phải gửi request qua **proxy thật** trong topology thay vì chỉ thêm XFF tại một nguồn không trusted. Với peer `10.0.0.20` và XFF `198.51.100.23, 10.0.0.10`:

| Test | Cấu hình trusted | Recursive | `$remote_addr` dự kiến | `$realip_remote_addr` dự kiến |
|---|---|---|---|---|
| Qua hai proxy | Tin cả `10.0.0.20` và `10.0.0.10` | off | `10.0.0.10` | `10.0.0.20` |
| Qua hai proxy | Tin cả hai | on | `198.51.100.23` | `10.0.0.20` |
| Qua hai proxy | Chỉ tin `10.0.0.20` | on | `10.0.0.10` | `10.0.0.20` |
| Kết nối trực tiếp không trusted | Không tin peer | on/off | IP peer thực | Thường trống/`-` |

Hãy thử thêm client thứ hai, trường hợp IPv6 và request có header XFF giả. Nếu áp dụng `limit_req`, so sánh 429 và khóa IP giữa hai client. Khi nhiều client chung một public NAT, kết quả cùng khóa có thể **đúng theo IP** dù ứng dụng muốn quota theo tài khoản.

### 10.4. Endpoint debug tạm thời trong lab

Một endpoint chỉ dùng khi thử nghiệm:

~~~nginx
location = /debug/identity {
    default_type text/plain;
    return 200 "client=$remote_addr\npeer=$realip_remote_addr\nxff=$http_x_forwarded_for\n";
}
~~~

Endpoint có thể làm lộ cấu trúc proxy và forwarded header. **Không để public ở production**; giới hạn truy cập, dùng log nội bộ khi cần và xóa sau khi kiểm thử. Việc client tự điều khiển XFF cũng khiến output debug không đáng tin về mặt danh tính.

## 11. Các tình huống triển khai cần chú ý

### 11.1. Nginx đứng trực tiếp trước Internet

Nếu Nginx là edge nhận client trực tiếp, `$remote_addr` đã là peer thực. Không có lý do để bật `real_ip_header X-Forwarded-For` và tin Internet một cách mặc định. Làm vậy có thể khiến IP hiệu lực kém tin cậy hơn.

Khi cùng một Nginx phục vụ cả listener Internet và listener nội bộ sau LB, cần phân biệt chính sách theo luồng/địa chỉ và hạn chế trust ở ngữ cảnh phù hợp.

### 11.2. CDN có header client IP riêng

Một CDN có thể cung cấp header riêng như `CF-Connecting-IP`. Muốn dùng một header như vậy, phải bảo đảm:

- Origin chỉ nhận kết nối từ dải IP CDN được quản trị hoặc nguồn tin cậy có cơ chế bảo vệ thích hợp.
- Danh sách IP CDN được cập nhật khi nhà cung cấp thay đổi.
- Không có đường bypass khiến client gửi trực tiếp header cùng tên.
- Header được CDN ghi đè/kiểm chứng thay vì giữ nguyên giá trị tự khai từ bên ngoài.

Một tên header nghe đáng tin **không phải cơ chế xác thực**.

### 11.3. IPv6, NAT và proxy đa giao thức

IPv6 cần danh sách trusted CIDR riêng và format địa chỉ hợp lệ. NAT có thể gộp nhiều người dùng vào một IP công khai, kể cả khi Real IP được cấu hình đúng. WebSocket và gRPC vẫn bị ảnh hưởng bởi IP hiệu lực khi Nginx áp access policy, rate limit và logging; việc chúng dùng Upgrade hoặc HTTP/2 không thay thế quy tắc trusted proxy.

### 11.4. Quyền riêng tư và bảo vệ log

IP, chuỗi XFF và URL có thể là dữ liệu nhạy cảm. Không mặc định lưu vĩnh viễn tất cả header; đặt thời hạn lưu, phân quyền, tránh log query chứa token và chia sẻ bản log đã che thông tin khi cần. `$realip_remote_addr` giúp kiểm toán topology, nhưng không phải lý do để tiết lộ toàn bộ mạng nội bộ cho client.

## 12. Checklist vận hành và bài tập

Trước khi triển khai chính thức, cần có **sơ đồ tất cả hop**, danh sách peer tin cậy nhỏ nhất, cơ chế tạo XFF/PROXY protocol ở biên, chính sách `real_ip_recursive`, thử nghiệm spoofing, log đối chiếu hai biến địa chỉ và xác nhận các endpoint bảo mật/limit hoạt động trên **IP hiệu lực đã xác minh**.

Các bài tập:

1. Client `198.51.100.23` qua LB `10.0.0.20`; không bật Real IP. `$remote_addr` là gì? Vì sao?
2. Với peer `10.0.0.20` và XFF `198.51.100.23, 10.0.0.10`, tính `$remote_addr`/`$realip_remote_addr` khi recursive `off` và `on` nếu tin cả hai proxy.
3. Vì sao chỉ tin `10.0.0.20` nhưng không tin `10.0.0.10` có thể khiến recursive `on` vẫn cho kết quả là `10.0.0.10`?
4. Khi nào `$realip_remote_addr` hữu ích hơn `$remote_addr` cho việc chẩn đoán và khi nào không nên dùng nó làm khóa rate limit theo client?
5. Một client Internet gửi `X-Forwarded-For: 192.0.2.99`. So sánh khi Nginx không tin peer và khi cấu hình sai `set_real_ip_from 0.0.0.0/0;`.
6. Giải thích vì sao `$proxy_add_x_forwarded_for` có thể nối client IP thêm lần nữa sau khi Real IP đã sửa `$remote_addr`. Đưa ra một cách chuyển IP sang backend rõ ràng.
7. Với `limit_req_zone $binary_remote_addr`, hãy thiết kế phép thử cho hai client khác IP qua cùng LB. Làm sao biết giới hạn không còn gộp vào IP proxy?
8. So sánh ý nghĩa `$http_x_forwarded_for` với `$remote_addr` về nguồn dữ liệu, cách xác minh và ứng dụng vào access control.
9. Một listener bật `proxy_protocol`, nhưng LB gửi HTTP thường. Vì sao kết nối không thành công? Cần đồng bộ gì?
10. Khi Nginx nhận PROXY protocol từ LB và dùng `real_ip_header proxy_protocol;`, ba biến `$proxy_protocol_addr`, `$remote_addr`, `$realip_remote_addr` khác nhau ra sao?
11. Một ứng dụng lấy IP ngoài cùng bên trái của XFF dù origin đã khôi phục IP đúng. Mô tả tình huống client giả XFF ở edge và rủi ro với allowlist.
12. Viết `log_format` chứa IP hiệu lực, peer gốc, XFF, `$status` và `$upstream_status`. Dùng nó phân biệt 429 do rate limit với 502 từ backend.
13. Hệ thống thêm một proxy trước origin. Cần cập nhật gì ở trusted CIDR, nguồn header, cách append và kiểm thử?
14. Một CDN gửi header client IP riêng. Nêu những điều kiện phải thỏa trước khi dùng header đó để thay `$remote_addr`.
15. Với một IP public chung NAT, hai người dùng vẫn bị rate-limit chung sau khi Real IP đúng. Đây có chắc là lỗi Real IP không? Đề xuất một loại khóa hạn mức khác cho ứng dụng đã xác thực.

Khi ghi kết quả thực hành, luôn lưu **IP peer TCP**, **XFF/nguồn địa chỉ**, **danh sách trusted peers**, **chế độ recursive**, **`$remote_addr`** và **`$realip_remote_addr`** cho cùng request. Chỉ khi đối chiếu đủ các dữ kiện này mới có thể kết luận Nginx đang nhận diện đúng client IP và không trao quyền giả mạo danh tính cho nguồn không tin cậy.
