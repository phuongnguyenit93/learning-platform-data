# Ảnh hưởng của việc khôi phục IP client đến quyết định truy cập

## 1. Vì sao IP client phải được khôi phục đúng?

Trong kiến trúc reverse proxy, Nginx thường không kết nối trực tiếp với trình duyệt hoặc thiết bị gốc. Request có thể đi qua CDN, load balancer, ingress controller hoặc một proxy biên trước khi tới Nginx:

~~~text
Client 203.0.113.25
      |
      v
CDN / Load balancer 198.51.100.10
      |
      v
Nginx reverse proxy 10.0.0.10
      |
      v
Application backend 10.0.1.20
~~~

Ở tầng TCP, peer kết nối trực tiếp tới Nginx là load balancer 198.51.100.10. Nếu Nginx không được cấu hình khôi phục địa chỉ client, biến `$remote_addr` sẽ là địa chỉ của load balancer.

Điều đó ảnh hưởng trực tiếp đến quyết định truy cập:

- ACL `allow`/`deny` có thể cho phép toàn bộ request từ load balancer hoặc từ chối tất cả client thật.
- GeoIP hoặc `geo` có thể phân loại mọi request theo địa chỉ proxy.
- `limit_req` và `limit_conn` có thể gom tất cả người dùng vào một bucket theo IP của proxy.
- Access log chỉ ghi địa chỉ proxy, làm mất khả năng điều tra client nguồn.
- Backend nhận `X-Real-IP` hoặc `X-Forwarded-For` sai nếu Nginx chuyển tiếp địa chỉ chưa được xác minh.

Khôi phục IP client vì vậy là một phần của ranh giới tin cậy. Khi làm đúng, Nginx có thể đưa ra quyết định theo địa chỉ client đã được proxy tin cậy xác nhận. Khi làm sai, kẻ gửi request có thể giả mạo IP, vượt ACL, né rate limit hoặc làm sai log.

Bài học này tập trung vào mối liên hệ giữa **real client IP**, **trusted proxy**, **access control** và các module dùng địa chỉ nguồn trong Nginx.

**Mục tiêu học tập:**

- Phân biệt địa chỉ TCP peer với địa chỉ client gốc.
- Hiểu vai trò của `ngx_http_realip_module` và `ngx_stream_realip_module`.
- Cấu hình `set_real_ip_from`, `real_ip_header` và `real_ip_recursive`.
- Đọc đúng `$remote_addr`, `$realip_remote_addr` và forwarded headers.
- Dùng IP đã khôi phục cho `allow`/`deny`, `geo`, `map`, `limit_req` và `limit_conn`.
- Nhận biết rủi ro khi tin header từ nguồn không đáng tin cậy.
- Kiểm tra cấu hình bằng log và các tình huống giả mạo có kiểm soát.

## 2. Địa chỉ peer và địa chỉ client là hai khái niệm khác nhau

### 2.1. Địa chỉ peer ở tầng kết nối

Khi client mở TCP connection trực tiếp tới Nginx, địa chỉ peer thường trùng với địa chỉ client quan sát được tại Nginx.

Khi có proxy trung gian, TCP connection được tạo từ proxy tới Nginx. Do đó:

- `$remote_addr` ban đầu là địa chỉ nguồn của kết nối mà Nginx nhận.
- `$remote_port` ban đầu là source port của peer đó.
- Nginx không tự suy ra địa chỉ người dùng ở phía trước từ TCP packet của kết nối proxy.

Ví dụ, 5.000 người dùng đi qua một load balancer có thể khiến Nginx nhìn thấy cùng một peer IP. Nếu lấy địa chỉ này làm danh tính người dùng, mọi quyết định theo IP sẽ áp dụng cho load balancer thay vì 5.000 client riêng.

### 2.2. Địa chỉ client được proxy chuyển tiếp

Proxy trung gian có thể chuyển thông tin nguồn qua một trong các cơ chế:

- HTTP header `X-Forwarded-For`.
- HTTP header `X-Real-IP`.
- Header `Forwarded` theo RFC 7239.
- PROXY protocol ở tầng TCP/UDP.
- Cơ chế metadata riêng của nền tảng CDN/load balancer.

Các cơ chế này không tự động đáng tin cậy. Header là dữ liệu trong request và có thể do client gửi. Nginx chỉ nên dùng thông tin đó để thay đổi địa chỉ client khi kết nối hiện tại đến từ proxy đã được khai báo tin cậy.

### 2.3. Ranh giới tin cậy

Một thiết kế đúng phải trả lời được:

1. Những địa chỉ hoặc subnet nào thực sự thuộc proxy được quản lý?
2. Proxy có xóa header do client gửi rồi ghi lại địa chỉ quan sát được không?
3. Nếu có nhiều proxy nối tiếp, proxy nào thêm địa chỉ vào chuỗi và theo thứ tự nào?
4. Nginx nhận request trực tiếp từ Internet hay chỉ từ load balancer?
5. Có đường mạng nào cho phép client bỏ qua proxy và kết nối thẳng tới listener không?
6. Backend có tin header IP do Nginx forward hay còn nhận request từ nguồn khác?

Không khai báo một subnet rộng chỉ vì nó chứa địa chỉ load balancer hiện tại. Chỉ tin các địa chỉ proxy có quyền ghi metadata client và được kiểm soát vận hành.

## 3. Các biến địa chỉ trong Nginx

### 3.1. `$remote_addr`

`$remote_addr` là địa chỉ client mà Nginx đang sử dụng sau khi Real IP module xử lý. Trước khi khôi phục IP, nó là địa chỉ peer kết nối trực tiếp. Sau khi Real IP module thay địa chỉ thành công, nó biểu diễn địa chỉ client được lấy từ header hoặc PROXY protocol.

Các module như access, geo, rate limit và connection limit thường dùng `$remote_addr` hoặc biến được xây dựng từ nó. Vì thế, thứ tự xử lý và cấu hình trust có ảnh hưởng tới chính sách.

### 3.2. `$realip_remote_addr`

`$realip_remote_addr` giữ địa chỉ peer ban đầu trước khi Real IP module thay `$remote_addr`. Đây là giá trị quan trọng để kiểm toán đường đi:

- `$remote_addr`: địa chỉ client hiệu lực sau khi khôi phục.
- `$realip_remote_addr`: địa chỉ proxy kết nối trực tiếp tới Nginx.

Ví dụ:

| Biến | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| `$remote_addr` | `203.0.113.25` | Client gốc được proxy tin cậy xác nhận |
| `$realip_remote_addr` | `198.51.100.10` | Load balancer kết nối tới Nginx |
| `$http_x_forwarded_for` | `203.0.113.25` | Header nhận được từ request; cần đánh giá nguồn tin cậy |

Nếu không có Real IP module hoặc request không khớp nguồn tin cậy, `$remote_addr` có thể vẫn là peer ban đầu; không giả định rằng chỉ cần có header XFF là Nginx đã khôi phục IP.

### 3.3. `$remote_port` và `$realip_remote_port`

Khi địa chỉ client được thay thế, port tương ứng cũng có thể được cập nhật theo metadata. `$realip_remote_port` lưu port của peer ban đầu trước khi thay đổi.

Không nên xem source port là danh tính người dùng ổn định. NAT, mobile network và proxy có thể thay đổi port; dùng port trong key/rate policy có thể tạo nhiều identity hoặc làm hành vi không ổn định.

### 3.4. Forwarded headers vẫn là dữ liệu request

- `$http_x_forwarded_for` đọc header `X-Forwarded-For`.
- `$http_x_real_ip` đọc header `X-Real-IP`.
- `$http_forwarded` đọc header `Forwarded`.

Các biến này phản ánh header nhận được; chúng không tự chứng minh header được proxy đáng tin cậy tạo ra. Khi Real IP module đã xử lý, ưu tiên `$remote_addr` cho quyết định truy cập. Dùng `$realip_remote_addr` để biết peer proxy và dùng raw header chủ yếu cho điều tra có kiểm soát.

Nginx Real IP module hỗ trợ một header được chỉ định qua `real_ip_header`; nó không tự phân tích toàn bộ cú pháp RFC 7239 `Forwarded` thành địa chỉ client theo mọi tham số `for=`, `by=`, `proto=`. Với `Forwarded`, cần một lớp parser phù hợp hoặc proxy trước đó chuyển sang header mà Nginx Real IP module hỗ trợ.

## 4. Real IP module của HTTP

### 4.1. Module và các chỉ thị chính

`ngx_http_realip_module` không được build mặc định trong mọi bản Nginx. Với bản tự build, module thường được bật bằng:

~~~bash
./configure --with-http_realip_module
~~~

Kiểm tra bản đang chạy:

~~~bash
nginx -V 2>&1
~~~

Ba chỉ thị cốt lõi:

| Chỉ thị | Vai trò |
|---|---|
| `set_real_ip_from` | Khai báo địa chỉ/subnet hoặc UNIX-domain socket được tin để cung cấp IP client |
| `real_ip_header` | Chọn header hoặc PROXY protocol làm nguồn địa chỉ |
| `real_ip_recursive` | Điều khiển cách chọn địa chỉ khi header chứa chuỗi nhiều proxy |

`set_real_ip_from` có thể khai báo IPv4, IPv6, CIDR hoặc `unix:` theo hỗ trợ của phiên bản. Khai báo ở ngữ cảnh `http`, `server` hoặc `location` theo phạm vi cần áp dụng.

Nếu không cấu hình, `real_ip_header` mặc định là `X-Real-IP` và `real_ip_recursive` mặc định là `off`. Không dựa vào mặc định trong cấu hình production; khai báo tường minh để người vận hành biết Nginx đang tin header nào và xử lý chuỗi proxy ra sao.

### 4.2. Ví dụ với X-Real-IP từ một load balancer

Giả sử chỉ load balancer `198.51.100.10` được phép kết nối tới Nginx và nó ghi đè `X-Real-IP` bằng địa chỉ client quan sát được:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;
    real_ip_recursive off;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
~~~

Ở đây `198.51.100.10` là địa chỉ ví dụ dành cho tài liệu. Thay bằng IP/CIDR thực tế của load balancer đã được xác minh.

Vì chỉ có một header IP do load balancer ghi đè, `real_ip_recursive off` là đủ. Sau khi Real IP module xử lý, `$remote_addr` là client đã được load balancer xác nhận. Nginx forward địa chỉ đó cho backend.

Cấu hình này giả định load balancer **ghi đè** `X-Real-IP` bằng giá trị nó tự quan sát, không chuyển nguyên header do client cung cấp. Nếu load balancer chỉ chuyển tiếp header đầu vào, client có thể tự đặt giá trị giả.

### 4.3. Ví dụ với X-Forwarded-For

Một proxy có thể gửi `X-Forwarded-For` chứa địa chỉ client:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive off;
}
~~~

Nếu proxy luôn ghi đè XFF bằng một địa chỉ client duy nhất, `off` phù hợp với mô hình đó. Nếu proxy nối thêm địa chỉ vào chuỗi có nhiều hop, phải xác định chính xác thứ tự và dùng recursive phù hợp với trust chain.

Không sao chép cấu hình `off` cho mọi chuỗi XFF. Chỉ thị này không có nghĩa “bỏ qua proxy không tin”; nó chọn địa chỉ cuối cùng trong header khi peer kết nối thuộc danh sách trusted.

## 5. Chuỗi X-Forwarded-For và real_ip_recursive

### 5.1. Cách hình thành chuỗi XFF

Khi request đi qua nhiều proxy, mỗi proxy có thể nối địa chỉ peer mà nó quan sát vào cuối `X-Forwarded-For`.

Ví dụ chuỗi minh họa: Nginx nhận TCP connection trực tiếp từ proxy gần nhất `198.51.100.10`; proxy đó đã nối địa chỉ peer trước nó vào XFF:

~~~text
TCP peer: 198.51.100.10
X-Forwarded-For: 203.0.113.25, 198.51.100.20
~~~

Có thể hiểu XFF lần lượt là client và proxy trung gian; peer `198.51.100.10` được Nginx nhìn thấy từ socket và không nhất thiết xuất hiện trong header. Mỗi proxy có thể append địa chỉ peer mà nó quan sát ở hop trước. Chuỗi thực tế phụ thuộc sản phẩm và chính sách cấu hình. Không suy luận thứ tự chỉ từ tên header; kiểm tra tài liệu và log của từng hop.

### 5.2. `real_ip_recursive off`

Khi peer kết nối trực tiếp thuộc `set_real_ip_from` và `real_ip_recursive off`, Nginx thay địa chỉ client bằng địa chỉ cuối cùng được gửi trong header đã chọn.

Điều này phù hợp khi trusted proxy ở cạnh Nginx đảm bảo header chứa duy nhất IP client đã xác minh/ghi đè. Nếu header là một chuỗi nhiều proxy, địa chỉ cuối có thể là proxy trung gian chứ không phải client gốc.

### 5.3. `real_ip_recursive on`

Khi bật recursive, Nginx đi qua chuỗi địa chỉ và chọn địa chỉ không thuộc các dải trusted gần nhất từ phía proxy kết nối vào. Cách hiểu thực hành là:

1. Peer kết nối trực tiếp phải thuộc danh sách trusted.
2. Nginx đi từ địa chỉ cuối chuỗi XFF về bên trái, bỏ qua các địa chỉ thuộc dải trusted.
3. Khai báo các proxy có quyền tham gia chuỗi bằng `set_real_ip_from`.
4. Nginx chọn địa chỉ không trusted đầu tiên gặp khi đi ngược từ phía proxy; đây là địa chỉ client gần nhất có thể xác minh theo trust chain.

Ví dụ:

~~~nginx
http {
    # Proxy gần Nginx nhất
    set_real_ip_from 198.51.100.10;

    # Proxy trung gian khác trong chuỗi
    set_real_ip_from 198.51.100.20;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
~~~

Nếu các proxy được tin cậy có dải địa chỉ khác, phải khai báo chính xác từng dải cần thiết. Đừng thêm toàn bộ private network hoặc toàn bộ dải cloud nếu không phải tất cả máy trong đó đều là proxy có quyền xác nhận client IP.

Với ví dụ XFF ở trên, nếu `198.51.100.20` cũng là proxy được tin cậy, Nginx bỏ qua địa chỉ đó và chọn `203.0.113.25`. Nếu `198.51.100.20` không nằm trong trust list, Nginx dừng tại địa chỉ đó và xem nó là client hiệu lực.

### 5.4. Vì sao trust chain sai làm IP sai?

Giả sử chuỗi chứa một proxy trung gian không được khai báo trusted. Nginx có thể dừng tại địa chỉ đó và coi nó là client. Đây thường là hành vi an toàn hơn việc tin mù quáng mọi địa chỉ bên trái, nhưng IP được khôi phục có thể là proxy chứ không phải người dùng.

Ngược lại, nếu tin một subnet rộng mà máy không đáng tin có thể gửi request trực tiếp tới Nginx, máy đó có thể giả mạo header và chọn địa chỉ tùy ý. Danh sách trusted phải khớp với đường đi mạng thực tế và quyền ghi header.

### 5.5. XFF do client tự gửi

Client có thể gửi một header giả như:

~~~http
X-Forwarded-For: 10.0.0.5
~~~

Nếu client kết nối trực tiếp từ Internet và peer IP không thuộc `set_real_ip_from`, Nginx không nên dùng giá trị đó để thay `$remote_addr`. Tuy nhiên, raw header vẫn tồn tại trong `$http_x_forwarded_for` và có thể xuất hiện trong log nếu cấu hình ghi nó.

Nếu client đi qua proxy được tin cậy nhưng proxy không xóa hoặc không append địa chỉ quan sát được một cách an toàn, header giả có thể lọt vào chuỗi. Cần sửa proxy biên để ghi đè/append theo hợp đồng rõ ràng; không cố sửa một trust chain không xác định chỉ bằng cách bật `real_ip_recursive on`.

## 6. PROXY protocol: chuyển metadata ở tầng kết nối

### 6.1. PROXY protocol khác HTTP header

PROXY protocol truyền metadata địa chỉ nguồn/đích ở đầu kết nối trước dữ liệu ứng dụng. Nó thường được dùng khi load balancer TCP hoặc proxy L4 cần giữ thông tin client gốc trong khi kết nối TCP tới Nginx được mở từ địa chỉ proxy.

Khác biệt:

| Cơ chế | Lớp | Dữ liệu được chuyển |
|---|---|---|
| `X-Forwarded-For` | HTTP | Chuỗi địa chỉ trong request header |
| `X-Real-IP` | HTTP | Một địa chỉ được proxy chọn |
| PROXY protocol | Trước application protocol trên connection | Metadata địa chỉ/port nguồn và đích |

PROXY protocol không tự xác thực sender và không mã hóa. Nginx phải chỉ chấp nhận nó trên listener chỉ có trusted proxy được phép kết nối.

### 6.2. Ví dụ HTTP listener nhận PROXY protocol

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header proxy_protocol;

    server {
        listen 8443 proxy_protocol;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
~~~

Load balancer phải được cấu hình gửi PROXY protocol đúng phiên bản tới listener này. `listen ... proxy_protocol` khiến Nginx mong đợi preamble PROXY protocol trước request HTTP; client HTTP thông thường kết nối trực tiếp sẽ không gửi preamble và không thể dùng listener như một HTTP port bình thường.

Bảo vệ port 8443 bằng firewall/security group để chỉ load balancer được phép truy cập. Nếu Internet client có thể kết nối trực tiếp và tự gửi PROXY preamble, họ có thể giả mạo source address.

### 6.3. PROXY protocol v1 và v2

- v1 là dạng văn bản dễ đọc.
- v2 là dạng nhị phân, hỗ trợ metadata mở rộng.
- Sender và receiver phải thống nhất phiên bản và khả năng hỗ trợ.
- Không nhầm PROXY protocol với HTTP `Forwarded` hoặc header `X-Forwarded-For`.

Nếu dùng PROXY protocol cho HTTPS, load balancer gửi preamble trước TLS handshake; Nginx listener phải được cấu hình tương ứng với cả `proxy_protocol` và TLS nếu Nginx terminate TLS. Kiểm thử handshake từ load balancer thật, vì gửi nhầm thứ tự byte có thể khiến TLS handshake thất bại.

### 6.4. PROXY protocol trong Stream

Với TCP/UDP proxy thuộc Stream module, cần phân biệt module Real IP HTTP và Stream. Bản build phải có Stream và Stream Real IP module theo tính năng cần dùng. Cấu hình Stream có thể nhận PROXY protocol trên listener và dùng `real_ip_header proxy_protocol` cùng `set_real_ip_from` trong ngữ cảnh Stream.

Không giả định `ngx_http_realip_module` tự áp dụng cho Stream. Kiểm tra build option/package và tài liệu đúng phiên bản trước khi triển khai.

## 7. Dùng IP đã khôi phục trong allow/deny

### 7.1. Access module quyết định theo địa chỉ client hiệu lực

Nginx HTTP access module cung cấp `allow` và `deny`. Các rule được kiểm tra tuần tự cho tới khi gặp rule khớp:

~~~nginx
location /internal/ {
    allow 203.0.113.0/24;
    allow 2001:db8:1234::/48;
    deny all;

    proxy_pass http://internal_backend;
}
~~~

Khi Real IP module đã khôi phục địa chỉ client hợp lệ trước access phase, rule `allow`/`deny` sẽ đánh giá địa chỉ client hiệu lực thay vì IP load balancer. Nếu không khôi phục, mọi request đi qua cùng load balancer có thể bị nhìn thấy như cùng một địa chỉ.

### 7.2. Ví dụ bảo vệ trang quản trị sau load balancer

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;

    server {
        listen 8080;
        server_name admin.example.test;

        location /admin/ {
            allow 203.0.113.0/24;
            allow 2001:db8:1234::/48;
            deny all;

            proxy_pass http://admin_backend;
        }
    }
}
~~~

Trong ví dụ, chỉ client nằm trong các subnet được cho phép mới qua ACL, dù tất cả request đều tới từ load balancer. Các dải IP là ví dụ tài liệu; thay bằng dải quản trị đã xác nhận.

ACL IP chỉ là một lớp kiểm soát. Trang quản trị vẫn cần authentication, authorization ở ứng dụng, TLS và kiểm soát session. IP allowlist không thay thế danh tính người dùng.

### 7.3. Không dùng `$http_x_forwarded_for` làm danh tính ACL

Không viết chính sách truy cập dựa trên raw XFF chưa xác minh. Header có thể do client tùy ý gửi, có nhiều địa chỉ, có khoảng trắng hoặc định dạng không hợp lệ. Với quyết định truy cập, dùng `$remote_addr` sau Real IP module và giới hạn nguồn trusted.

### 7.4. `satisfy` và nhiều cơ chế access

Nginx có thể kết hợp access module với authentication module qua `satisfy`. Khi dùng `satisfy any`, một cơ chế được chấp nhận có thể đủ để request đi tiếp; khi dùng `satisfy all`, các cơ chế cần cùng thỏa mãn. Cần đọc rõ policy để tránh cấu hình IP allowlist vô tình trở thành đường bỏ qua authentication.

### 7.5. ACL cho TCP/UDP trong Stream

Stream có access module riêng cho kết nối TCP/UDP. Nếu dùng Stream Real IP module để khôi phục địa chỉ từ PROXY protocol, ACL Stream có thể dựa trên địa chỉ client hiệu lực:

~~~nginx
stream {
    set_real_ip_from 198.51.100.10;
    real_ip_header proxy_protocol;

    upstream tcp_backend {
        server 10.0.1.20:9000;
    }

    server {
        listen 9000 proxy_protocol;
        allow 203.0.113.0/24;
        deny all;
        proxy_pass tcp_backend;
    }
}
~~~

Đây là cấu hình Stream riêng; bản tự build cần bật Stream và Stream Real IP module, thường bằng `--with-stream --with-stream_realip_module`; Stream access module cũng phải có trong package/build. Listener chỉ nhận PROXY protocol từ proxy trusted. Không áp dụng nhầm cấu hình HTTP `allow`/`deny` vào Stream hoặc giả định HTTP Real IP module xử lý socket Stream.

## 8. Dùng địa chỉ client cho geo và map

### 8.1. Geo module mặc định dựa trên `$remote_addr`

`geo` cho phép ánh xạ IP thành biến phục vụ policy:

~~~nginx
http {
    geo $remote_addr $is_internal_client {
        default 0;
        10.0.0.0/8 1;
        192.168.0.0/16 1;
        2001:db8:1234::/48 1;
    }

    server {
        location /internal-api/ {
            if ($is_internal_client = 0) {
                return 403;
            }

            proxy_pass http://api_backend;
        }
    }
}
~~~

Ví dụ chỉ minh họa cơ chế map IP. Không dùng `if` một cách tùy tiện cho logic phức tạp; với policy đơn giản có thể cân nhắc `map`/ACL hoặc tách server/location. Các private subnet chỉ nên được xem là internal nếu network architecture thực sự đảm bảo địa chỉ đó không thể bị giả mạo từ vùng không tin cậy.

Khi Real IP module đã xử lý, `$remote_addr` phản ánh client đã xác nhận, nên `geo $remote_addr` có thể phân loại client. Nếu cần phân loại peer proxy thay vì client, dùng biến địa chỉ peer ban đầu một cách có chủ đích.

### 8.2. Phân biệt client IP với proxy peer trong geo

Có thể tạo hai biến:

~~~nginx
http {
    geo $remote_addr $client_region_class {
        default public;
        10.20.0.0/16 corporate;
        203.0.113.0/24 partner;
    }

    geo $realip_remote_addr $proxy_peer_class {
        default unknown_peer;
        198.51.100.10/32 edge_lb;
        198.51.100.20/32 internal_proxy;
    }
}
~~~

`$client_region_class` phân loại client sau khi khôi phục; `$proxy_peer_class` phân loại proxy kết nối trực tiếp. Dùng hai biến cho hai mục đích khác nhau: client policy và network/trust diagnostics.

### 8.3. Map header thành policy có allowlist

`map` có thể chuẩn hóa một giá trị header thành nhóm được phép. Tuy nhiên, map không thay thế xác thực nguồn header. Chỉ dùng header tenant/device/region do proxy tin cậy ghi lại, hoặc xác minh nó ở ứng dụng.

Ví dụ, nếu edge proxy cung cấp một nhóm mạng đã xác định, có thể map địa chỉ client đã khôi phục sang biến policy thay vì so sánh chuỗi XFF trong từng location.

## 9. Rate limiting và connection limiting theo IP client

### 9.1. Vì sao khôi phục IP ảnh hưởng limit_req?

`limit_req_zone` thường dùng `$binary_remote_addr` làm key để giới hạn tốc độ theo địa chỉ client:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Nếu không khôi phục IP, mọi người dùng sau một load balancer có thể dùng chung một key là IP load balancer. Khi đó:
- Một người dùng có thể tiêu thụ quota của tất cả.
- Traffic hợp lệ bị trả 503/429 tùy `limit_req_status`.
- Tải phân bổ không công bằng.
- Một attacker có thể gây từ chối dịch vụ cho nhiều người dùng khác qua cùng proxy.

Sau khi khôi phục IP tin cậy, `$binary_remote_addr` có thể phân biệt client. Điều này vẫn là giới hạn theo IP, không phải theo tài khoản; NAT/CGNAT có thể khiến nhiều người dùng hợp lệ dùng chung một public IP.

### 9.2. Cấu hình status code và quan sát

Có thể đặt status khi từ chối:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

Mã mặc định và khả năng quan sát có thể khác theo module/version; cấu hình rõ status và theo dõi log/metrics. Với phiên bản hỗ trợ, `limit_req_dry_run on` cho phép quan sát request sẽ bị giới hạn mà chưa từ chối thực tế. Chỉ bật sau khi kiểm tra hỗ trợ của phiên bản và dùng trong giai đoạn đo policy.

### 9.3. Connection limit cũng cần IP đúng

Ví dụ:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_client_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_client_conn 5;
            proxy_pass http://download_backend;
        }
    }
}
~~~

Nếu key là IP proxy, mọi client sau proxy có thể bị gộp vào một nhóm và cùng chạm giới hạn. Khôi phục IP client giúp limit theo client address. Nhưng nếu người dùng đi qua NAT lớn, limit theo IP vẫn có thể gom nhiều người; cân nhắc auth identity hoặc quota ở tầng ứng dụng.

Với HTTP/2 và HTTP/3, mỗi request đồng thời được tính riêng cho mục đích `limit_conn`; số TCP connection vật lý vì vậy không nhất thiết bằng số request đồng thời mà module đang đếm.

### 9.4. Rate limit không phải authentication

IP có thể thay đổi, chia sẻ hoặc bị giả mạo nếu trust boundary sai. Rate limit theo IP giúp bảo vệ tài nguyên trước burst và abuse, nhưng không xác minh người dùng. API nhạy cảm nên kết hợp rate limit theo API key/account/tenant ở gateway hoặc ứng dụng.

### 9.5. Địa chỉ IPv4 và IPv6

`$binary_remote_addr` là biểu diễn nhị phân phù hợp làm key, có độ dài khác nhau tùy IPv4/IPv6. Khi người dùng chuyển giữa IPv4 và IPv6, họ có thể được xem như hai key khác nhau. Nếu policy cần gom theo subnet IPv6, thiết kế prefix/quota ở lớp phù hợp thay vì giả định mọi địa chỉ IPv6 thuộc cùng một người.


## 10. Ghi log cả client và proxy peer

### 10.1. Log format cho HTTP

Để kiểm toán IP đã khôi phục, ghi cả địa chỉ hiệu lực và peer gốc:

~~~nginx
http {
    log_format client_identity
        'time=$time_iso8601 '
        'client=$remote_addr:$remote_port '
        'peer=$realip_remote_addr:$realip_remote_port '
        'xff="$http_x_forwarded_for" '
        'xreal="$http_x_real_ip" '
        'host=$host status=$status '
        'request="$request"';

    access_log /var/log/nginx/client-identity.log client_identity;
}
~~~

Giải thích:
- `client`: địa chỉ client Nginx dùng sau Real IP processing.
- `peer`: địa chỉ/port kết nối trực tiếp tới Nginx.
- `xff` và `xreal`: header nhận được để kiểm toán chuỗi proxy.

Raw header có thể chứa dữ liệu do client kiểm soát. Giới hạn quyền đọc log, retention và quyền truy cập hệ thống log. Không log token hoặc query nhạy cảm chỉ để tiện điều tra IP.

### 10.2. Log format cần tương thích với realip scope

`set_real_ip_from` có thể đặt ở `http`, `server` hoặc `location`. Nếu log format dùng chung nhưng chỉ một số virtual host bật Real IP, `$remote_addr` có thể có ý nghĩa khác nhau giữa các server. Tốt nhất chuẩn hóa trust policy ở scope phù hợp và ghi rõ server/route nào nhận traffic qua proxy.

### 10.3. Đối chiếu log giữa các hop

Nếu có CDN → LB → Nginx → backend:
- CDN log client IP và peer/source mà nó nhận.
- LB log header đầu vào/đầu ra và client IP quan sát được.
- Nginx log `$remote_addr`, `$realip_remote_addr`, raw XFF.
- Backend log IP do Nginx forward cùng request ID.

Các giá trị phải khớp với topology và quy tắc append/overwrite đã thiết kế. Khi không khớp, tìm hop đầu tiên làm sai metadata; không sửa bằng cách tin thêm subnet một cách tùy tiện.

## 11. Những sai lầm và rủi ro bảo mật thường gặp

### 11.1. Tin mọi nguồn có thể kết nối

Cấu hình:

~~~nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
~~~

khiến mọi peer IPv4 được tin để cung cấp địa chỉ thay thế. Nếu client có thể kết nối trực tiếp, họ có thể tự chọn IP trong XFF và vượt allowlist hoặc né rate limit. Không dùng cấu hình này trên listener public.

Chỉ khai báo dải địa chỉ của proxy được quản lý và bảo vệ listener để không có đường bypass proxy.

### 11.2. Tin toàn bộ private network

`10.0.0.0/8` hoặc `172.16.0.0/12` có thể chứa nhiều workload không liên quan. Nếu một workload bất kỳ trong subnet được phép kết nối tới Nginx và gửi header, nó có thể giả mạo IP client.

Trust proxy phải theo danh sách thành phần có quyền ghi metadata, không theo khái niệm “địa chỉ private là an toàn”.

### 11.3. Dùng nhầm `$proxy_add_x_forwarded_for`

Trong `proxy_set_header`, biến `$proxy_add_x_forwarded_for` thường tạo header bằng cách nối `$remote_addr` vào giá trị XFF hiện có. Nếu XFF đầu vào chưa được làm sạch, chuỗi có thể giữ phần giả mạo do client gửi.

Sau khi Real IP module đã khôi phục client address từ trusted peer, có thể chọn:
- Ghi đè XFF bằng `$remote_addr` nếu muốn backend chỉ nhận một client address đã xác nhận.
- Hoặc giữ chuỗi chain đã được xác minh theo policy nếu backend cần toàn bộ proxy path.

Không mặc định giữ mọi giá trị XFF đầu vào chỉ vì biến `$proxy_add_x_forwarded_for` tiện dùng.

### 11.4. Header và listener không cùng hợp đồng

Một load balancer gửi PROXY protocol nhưng Nginx listener chờ HTTP thường, hoặc ngược lại, sẽ làm request lỗi ngay từ đầu. Tương tự, proxy ghi `X-Real-IP` nhưng Nginx lại đọc `X-Forwarded-For` thì `$remote_addr` không được cập nhật như mong muốn.

Tài liệu hóa hợp đồng giữa sender và receiver: protocol, listener port, header name, thứ tự chain, overwrite/append, IPv4/IPv6 và trusted source ranges.

### 11.5. ACL dựa trên địa chỉ sai có thể gây sự cố diện rộng

Nếu Nginx chỉ thấy LB IP và cấu hình `allow` chỉ cho subnet client, mọi request có thể bị deny. Nếu allow LB IP, mọi client sau LB có thể được phép dù họ không nằm trong allowlist. Cả hai đều là lỗi policy do nhầm peer với client.

### 11.6. IP không phải định danh ổn định của người dùng

Một địa chỉ public có thể đại diện cho:
- Nhiều người dùng sau NAT/CGNAT.
- Một văn phòng hoặc mạng trường học.
- Một VPN egress.
- Một proxy bảo mật doanh nghiệp.
- Một thiết bị di động có IP thay đổi thường xuyên.

Dùng IP cho network ACL và abuse controls phù hợp, nhưng không coi IP là user identity. Quyền truy cập nghiệp vụ cần authentication và authorization ở tầng ứng dụng.

## 12. IPv4, IPv6, NAT và proxy chain

### 12.1. Hỗ trợ IPv4 và IPv6

Trusted proxy ranges có thể cần khai báo cả IPv4 và IPv6. Nếu load balancer kết nối Nginx qua IPv6 nhưng chỉ khai báo IPv4, Real IP module không tin peer IPv6 đó và không thay địa chỉ.

Kiểm tra:
- Listener bind IPv4/IPv6.
- Địa chỉ peer thực tế trong log.
- Dải CIDR proxy IPv6.
- Header chứa IPv4, IPv6 có bracket/port theo format nào.
- Firewall có cùng chính sách cho hai address family không.

Không copy một CIDR IPv4 sang môi trường IPv6 mà không xác minh topology.

### 12.2. NAT có thể làm nhiều client thành một IP

Nếu client đi qua NAT, Nginx chỉ có thể khôi phục địa chỉ mà proxy quan sát được ở phía trước nó. Nếu NAT đã thay IP trước proxy, địa chỉ gốc trước NAT không còn trong thông tin nguồn thông thường.

Điều này ảnh hưởng rate limit: nhiều người dùng sau cùng NAT có thể chia sẻ một bucket. Nếu cần công bằng hơn, dùng quota theo account/API key ở tầng ứng dụng, đồng thời vẫn giữ giới hạn theo IP để bảo vệ network.

### 12.3. Proxy chain và dải trusted thay đổi

CDN và cloud load balancer có thể thay đổi dải IP theo vùng hoặc thời gian. Nếu dùng danh sách CIDR do nhà cung cấp công bố:
- Đồng bộ theo nguồn chính thức và quy trình cập nhật.
- Có kiểm tra thay đổi và cảnh báo khi peer mới xuất hiện.
- Không mở trust cho toàn bộ ASN/cloud network nếu không cần.
- Kiểm tra cả IPv4 và IPv6.
- Giữ firewall policy đồng bộ với Real IP trust policy.

Một CIDR cũ có thể làm request hợp lệ không được khôi phục IP; một CIDR quá rộng có thể tạo trust boundary nguy hiểm.

## 13. Triển khai an toàn theo từng bước

### Bước 1 — Xác định topology

Vẽ đường đi thực tế: client, CDN, LB, ingress, Nginx và backend. Ghi IP/CIDR, protocol và chức năng từng hop.

### Bước 2 — Xác minh header/protocol

Kiểm tra proxy gần Nginx:
- Ghi đè hay append XFF?
- Có gửi X-Real-IP không?
- Có gửi PROXY protocol không?
- Có thể để client tự đặt header không?
- Có nhiều proxy hop không?

### Bước 3 — Giới hạn peer được phép kết nối

Firewall/security group chỉ cho các proxy cần thiết truy cập listener. Không dựa riêng vào `set_real_ip_from`; Real IP module xử lý metadata, còn firewall bảo vệ đường kết nối.

### Bước 4 — Cấu hình module và trusted ranges

Kiểm tra build/package. Khai báo đúng proxy CIDR, header và recursive behavior. Tránh áp policy rộng hơn phạm vi virtual host nhận proxy traffic.

### Bước 5 — Log cả hai địa chỉ

Trong giai đoạn rollout, ghi `$remote_addr`, `$realip_remote_addr`, raw forwarded header và request ID. So sánh với log của load balancer.

### Bước 6 — Test negative cases

Thử client trực tiếp gửi XFF giả, peer không nằm trong trusted range, chain có proxy chưa được khai báo, IPv6 và request qua đúng LB. Đảm bảo nguồn không trusted không thể chọn địa chỉ ACL.

### Bước 7 — Áp dụng ACL/rate policy

Chỉ sau khi IP được xác minh, mới bật allow/deny, geo, limit_req/limit_conn dựa trên `$remote_addr`. Kiểm tra policy không khóa nhầm NAT/shared users.

### Bước 8 — Kiểm tra và rollout

Chạy `nginx -t`, triển khai ở staging/canary, quan sát 403/429/5xx và log peer/client. Rollout dần và giữ khả năng rollback về policy trước nếu metadata không đúng.

## 14. Bài lab: khôi phục IP và kiểm tra allowlist

### 14.1. Topology lab

Dùng ba thành phần:
- Client test có địa chỉ minh họa `203.0.113.25`.
- Proxy test có địa chỉ minh họa `198.51.100.10`.
- Nginx nhận kết nối từ proxy test trên port 8080.

Các dải IP trên thuộc TEST-NET dùng trong tài liệu; thay bằng địa chỉ lab thật. Không cấu hình chúng như địa chỉ public đang hoạt động.

### 14.2. Cấu hình Nginx

Giả sử proxy test ghi đè `X-Real-IP`:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    real_ip_header X-Real-IP;

    upstream admin_backend {
        server 127.0.0.1:9000;
    }

    log_format realip_lab
        'client=$remote_addr peer=$realip_remote_addr '
        'xreal="$http_x_real_ip" status=$status request="$request"';

    server {
        listen 8080;
        server_name lab.example.test;

        access_log /var/log/nginx/realip-lab.log realip_lab;

        location /admin/ {
            allow 203.0.113.0/24;
            deny all;

            proxy_pass http://admin_backend;
        }

        location /whoami {
            default_type text/plain;
            return 200 "client=$remote_addr peer=$realip_remote_addr\n";
        }
    }
}
~~~

Trong môi trường thực tế, không để `/whoami` public vì nó tiết lộ network metadata. Đây là endpoint lab để quan sát hai địa chỉ.

Chạy một HTTP backend thử nghiệm trên `127.0.0.1:9000` để trả response cho `/admin/`. Access module kiểm tra ACL ở access phase trước khi Nginx chuyển request tới content handler/proxy; dùng `proxy_pass` trong location giúp phép thử thực sự đi qua `allow`/`deny`. Một `return` trong rewrite phase có thể kết thúc request trước khi access module chạy.

### 14.3. Test qua proxy tin cậy

Proxy test nhận request từ client và đặt `X-Real-IP` theo địa chỉ peer nó quan sát. Khi request tới Nginx:
- `$remote_addr` phải là IP client do proxy ghi.
- `$realip_remote_addr` phải là IP proxy test.
- `/admin/` chỉ cho qua nếu client IP thuộc allowlist.

### 14.4. Test giả mạo trực tiếp

Gửi request trực tiếp tới Nginx từ một peer không nằm trong trusted list nhưng tự đặt:

~~~bash
curl -i http://nginx-lab:8080/whoami \
  -H 'X-Real-IP: 203.0.113.25'
~~~

Kết quả mong đợi: `$remote_addr` vẫn là địa chỉ peer trực tiếp; header giả không được dùng để thay địa chỉ. Nếu kết nối trực tiếp có thể tới Nginx từ mạng không tin cậy, firewall nên chặn đường đó trong kiến trúc production.

Lưu ý: nếu chạy curl ngay trên máy Nginx và đã khai báo `127.0.0.1` là trusted, test này không còn là negative test vì localhost được tin. Dùng một máy/container có địa chỉ peer không trusted để kiểm tra đúng ranh giới.

### 14.5. Test chuỗi XFF

Trong lab riêng, cấu hình proxy chain tạo XFF có nhiều hop và khai báo từng proxy CIDR. So sánh `real_ip_recursive off` và `on` với cùng chuỗi đã biết.

Ghi lại:
- Peer kết nối trực tiếp.
- XFF nguyên bản.
- `$remote_addr` sau xử lý.
- `$realip_remote_addr`.
- Kết quả ACL.
- Log từ từng proxy.

Không dùng chuỗi tự tạo trên một peer không trusted để kết luận recursive hoạt động; Real IP module chỉ thay địa chỉ khi peer phù hợp trust policy.

## 15. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `$remote_addr` luôn là LB IP | Chưa nạp module, sai header hoặc LB CIDR chưa trusted | `nginx -V`, error log, peer log và header thực tế |
| Client gửi XFF giả nhưng IP bị đổi | Peer giả mạo đang nằm trong trusted range | Kiểm tra CIDR, firewall và đường kết nối trực tiếp |
| Tất cả user bị deny | ACL dùng client subnet nhưng Nginx vẫn thấy proxy IP | Log `$remote_addr` và `$realip_remote_addr` |
| Tất cả user bị gom vào một rate bucket | Key limit dùng IP proxy vì chưa khôi phục | Kiểm tra realip trước `limit_req_zone`/`limit_conn_zone` |
| Chỉ sai khi có nhiều proxy | `real_ip_recursive` hoặc trust chain không đúng | Kiểm tra thứ tự XFF và từng trusted hop |
| IPv4 đúng, IPv6 sai | Thiếu trusted IPv6 CIDR hoặc listener path khác | Kiểm tra peer IPv6 và firewall |
| PROXY protocol báo lỗi parse | Listener và sender không cùng protocol/version | Kiểm tra `listen ... proxy_protocol` và cấu hình LB |
| Header `Forwarded` không cập nhật IP | Real IP module không tự parse đầy đủ RFC 7239 | Dùng header tương thích hoặc parser chuyên trách |
| Log chỉ có proxy IP | Log format không ghi `$remote_addr` sau realip hoặc module chưa áp dụng | Log đồng thời client/peer/raw header |
| Backend nhận IP sai | Nginx forward raw header thay vì `$remote_addr` | Kiểm tra `proxy_set_header` và trusted chain |
| Rate limit khóa người dùng NAT | Policy theo IP không phản ánh account identity | Điều chỉnh quota theo account/tenant và giữ network protection |
| Sau khi đổi CIDR request đột ngột sai | Danh sách trusted không còn khớp proxy provider | Đối chiếu CIDR chính thức, log peer và change history |

### 15.1. Trình tự điều tra

1. Xác định IP peer kết nối trực tiếp từ `$realip_remote_addr` hoặc log socket trước khi thay đổi.
2. Xác minh peer đó có thuộc `set_real_ip_from` không.
3. Xem header/protocol thực tế proxy gửi tới Nginx.
4. Xác minh Nginx chọn đúng địa chỉ sau Real IP processing.
5. Kiểm tra ACL, geo, rate limit và connection limit dùng biến nào.
6. Đối chiếu firewall và log của proxy để tìm hop đầu tiên tạo sai metadata.

Không sửa lỗi bằng cách mở rộng trust range trước khi biết peer nào đang kết nối và header nào đang được gửi.

## 16. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Nhiều người dùng, một peer

Nginx nhận 2.000 request từ cùng IP load balancer. `$remote_addr` giống nhau ở mọi request.

**Hỏi:** Có thể dùng IP đó làm rate-limit key theo client không?

**Gợi ý:** Không nếu chưa khôi phục client IP. Cần trust đúng LB, đọc header/protocol do LB tạo rồi dùng `$binary_remote_addr` sau Real IP processing.

### Bài 2 — XFF giả từ Internet

Client gửi `X-Forwarded-For: 10.0.0.5` trực tiếp tới Nginx; peer không nằm trong trusted range.

**Gợi ý:** `$remote_addr` không được thay bằng giá trị XFF. Nếu bị thay, kiểm tra trust range quá rộng hoặc có proxy trung gian được tin đang chuyển tiếp header giả.

### Bài 3 — Hai proxy nối tiếp

CDN và LB đều nối địa chỉ vào XFF. Nginx chỉ trust LB nhưng bật recursive.

**Gợi ý:** Nếu CDN là hop trong chain cần được bỏ qua, phải xác định CIDR và chính sách của CDN. Thiếu trusted hop có thể khiến Nginx chọn địa chỉ proxy làm client. Không thêm CIDR nếu chưa xác minh nguồn.

### Bài 4 — `real_ip_recursive off`

LB ghi đè XFF bằng đúng một IP client đã xác minh.

**Gợi ý:** `off` phù hợp vì header có một địa chỉ do LB quản lý. Ghi rõ hợp đồng overwrite để tránh thay đổi hành vi khi LB đổi cấu hình.

### Bài 5 — ACL trang quản trị

Nginx cho phép `203.0.113.0/24`, nhưng log client cho thấy tất cả request là `198.51.100.10`.

**Gợi ý:** Nginx đang thấy LB peer. Kiểm tra Real IP module và header; sau khi khôi phục, ACL sẽ áp dụng theo client IP.

### Bài 6 — Rate limit bất công

Một user tải nhiều request làm tất cả user sau cùng LB bị 429.

**Gợi ý:** Các request đang dùng chung key IP proxy. Khôi phục IP client; sau đó đánh giá NAT/CGNAT và thêm quota theo account nếu cần.

### Bài 7 — PROXY protocol trên listener public

Một listener `listen 443 proxy_protocol` được mở cho Internet.

**Gợi ý:** Client trực tiếp có thể gửi PROXY preamble giả nếu kết nối được. Giới hạn listener/firewall chỉ cho proxy trusted và tách port/endpoint phù hợp.

### Bài 8 — Backend nhận XFF sai

Nginx đã có `$remote_addr` đúng nhưng backend vẫn log một chuỗi XFF do client gửi.

**Gợi ý:** Kiểm tra `proxy_set_header X-Forwarded-For`. Ghi đè bằng `$remote_addr` nếu chỉ muốn forward client IP đã xác nhận; chỉ giữ chain khi đã chuẩn hóa và có nhu cầu.

### Bài 9 — IPv6 không được ACL

Client IPv6 hợp lệ bị deny trong khi IPv4 cùng mạng được allow.

**Gợi ý:** Kiểm tra CIDR IPv6 trong ACL và trusted proxy list, xác minh listener và address format. Đừng chỉ thêm IPv4 rule.

### Bài 10 — Chọn đúng identity cho quota

Nhiều người dùng di động dùng chung NAT; rate limit theo IP gây false positive.

**Gợi ý:** IP vẫn hữu ích cho network abuse control nhưng quota nghiệp vụ nên dựa thêm vào API key/account/tenant đã xác thực. Không thay thế bằng raw forwarded header.

## 17. Checklist trước khi dùng IP cho quyết định truy cập

- **Topology:** Đã vẽ đủ client, CDN, LB, ingress, Nginx và backend chưa?
- **Peer:** Nginx thực sự nhận kết nối từ IP/CIDR nào?
- **Trust:** `set_real_ip_from` chỉ gồm proxy có quyền ghi metadata chưa?
- **Header:** Proxy overwrite hay append XFF? Nginx đang đọc đúng header chưa?
- **Recursive:** `real_ip_recursive` có phù hợp với chain và thứ tự proxy không?
- **PROXY protocol:** Listener và sender có cùng protocol/version? Port có bị giới hạn vào proxy trusted không?
- **Module:** HTTP Real IP hoặc Stream Real IP module đã có trong build/package chưa?
- **Client identity:** `$remote_addr` sau xử lý có đúng với log của proxy không?
- **Peer identity:** Có log `$realip_remote_addr` để audit nguồn kết nối không?
- **ACL:** `allow`/`deny` đang dùng địa chỉ client hiệu lực và có default deny phù hợp không?
- **Geo/map:** Policy dựa trên IP có xử lý IPv4/IPv6 và host/network boundary đúng không?
- **Rate limit:** `limit_req_zone` và `limit_conn_zone` có dùng key phù hợp? Có xét NAT/CGNAT không?
- **Backend:** Nginx forward `$remote_addr` hay raw header? Backend có tin đúng proxy không?
- **Negative tests:** Đã thử spoof XFF từ peer không trusted và đường bypass proxy chưa?
- **Operations:** Có quy trình cập nhật proxy CIDR, kiểm tra config, canary và rollback không?

## 18. Tổng kết

1. **Peer IP và client IP không giống nhau khi có reverse proxy.** `$remote_addr` ban đầu là peer kết nối trực tiếp.
2. **Real IP module chỉ nên tin proxy đã xác minh.** `set_real_ip_from` xác định nguồn được quyền cung cấp địa chỉ thay thế.
3. **`real_ip_header` chọn nguồn metadata.** XFF, X-Real-IP và PROXY protocol có cách truyền và yêu cầu khác nhau.
4. **`real_ip_recursive` phụ thuộc proxy chain.** Chỉ bật recursive khi hiểu thứ tự header và khai báo đúng trusted hops.
5. **`$remote_addr` là client IP hiệu lực; `$realip_remote_addr` giữ peer ban đầu.** Log cả hai để kiểm toán.
6. **ACL phải dùng IP đã xác minh.** Nếu không, `allow`/`deny` có thể áp dụng lên load balancer hoặc cho phép toàn bộ người dùng phía sau nó.
7. **Geo và rate/connection limit cũng chịu ảnh hưởng.** Khôi phục IP đúng giúp phân loại và chia quota theo client; NAT vẫn có thể gom nhiều người.
8. **PROXY protocol không tự xác thực sender.** Listener phải chỉ nhận kết nối từ proxy tin cậy.
9. **IP không phải danh tính người dùng.** Kết hợp authentication/authorization và quota theo account cho quyết định nghiệp vụ.
10. **Kiểm tra cả positive lẫn negative case.** Đường qua proxy trusted phải cho IP đúng; đường trực tiếp với header giả phải không thể đổi danh tính.

Quyết định truy cập dựa trên IP chỉ đáng tin khi Nginx biết ai đã cung cấp địa chỉ đó và peer nào được phép xác nhận nó. Hãy bảo vệ trust boundary trước, khôi phục địa chỉ client có kiểm chứng, rồi mới dùng địa chỉ đó cho ACL, geo, rate limit, connection limit và log.

**Tài liệu tham khảo chính thức:**

- [Nginx Real IP module — HTTP](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx Real IP module — Stream](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html)
- [Nginx Access module — allow and deny](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [Nginx Geo module](https://nginx.org/en/docs/http/ngx_http_geo_module.html)
- [Nginx Limit Req module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx Limit Conn module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [HAProxy PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)

