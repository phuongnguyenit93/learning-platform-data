# Kiểm tra header chuyển tiếp và khả năng giả mạo IP gốc

## 1. Vì sao phải kiểm thử forwarded headers?

Trong chương **Kiểm thử** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Khi request đi qua load balancer, CDN hoặc reverse proxy, Nginx thường nhìn thấy địa chỉ IP của hop ngay trước nó. Backend phía sau Nginx cũng chỉ nhìn thấy địa chỉ Nginx. Các proxy có thể chuyển tiếp thông tin về client ban đầu bằng các header như:

- `X-Forwarded-For`: danh sách địa chỉ IP trong chuỗi proxy.
- `X-Real-IP`: một địa chỉ client theo quy ước của một số proxy.
- `X-Forwarded-Proto`: scheme phía client, thường là `http` hoặc `https`.
- `X-Forwarded-Host`: host mà client sử dụng.
- `Forwarded`: header chuẩn hóa trong RFC 7239, có thể mang `for`, `by`, `host` và `proto`.

Các header này là dữ liệu HTTP. Client có thể tự gửi chúng, nên giá trị trong header không tự chứng minh địa chỉ đó là IP thật. Nếu Nginx hoặc ứng dụng tin mọi giá trị `X-Forwarded-For`, người dùng có thể giả mạo địa chỉ, né giới hạn request, vượt quy tắc allow/deny, làm sai audit log hoặc khiến hệ thống điều tra nhầm nguồn tấn công.

Bài này xây dựng một quy trình kiểm thử để xác định:

1. Nginx nhận kết nối trực tiếp từ client hay từ proxy.
2. Proxy nào được phép cung cấp địa chỉ client thay thế.
3. Nginx có chọn đúng địa chỉ trong chuỗi nhiều proxy không.
4. Header giả mạo từ nguồn không tin cậy có bị bỏ qua không.
5. Header chuyển tới backend đã được chuẩn hóa chưa.
6. Ứng dụng, rate limit, access control và log có dùng đúng địa chỉ đã xác minh không.

Nguyên tắc xuyên suốt là chỉ tin địa chỉ được chuyển tiếp từ proxy đã xác thực và được khai báo rõ trong cấu hình. Các header do client gửi trực tiếp phải được xem là dữ liệu có thể giả mạo.

## 2. Hiểu các header chuyển tiếp

### 2.1. X-Forwarded-For

`X-Forwarded-For` (XFF) là header được sử dụng rộng rãi để truyền địa chỉ client qua các proxy. Một giá trị có thể gồm nhiều địa chỉ, phân cách bằng dấu phẩy:

```http
X-Forwarded-For: 198.51.100.77, 192.0.2.10, 192.0.2.20
```

Trong một chuỗi proxy được cấu hình đúng, các địa chỉ thường được thêm từ trái sang phải:

- Địa chỉ client ban đầu ở phía trái.
- Các proxy trung gian nằm phía sau.
- Proxy gần server nhận request nhất thường nằm phía phải.

Đây chỉ là quy ước của chuỗi proxy. Client có thể tự gửi một header có nội dung tương tự. Không thể chỉ nhìn vị trí bên trái rồi kết luận đó là client thật.

Ví dụ một client có địa chỉ thực 203.0.113.50 gửi trực tiếp:

```http
GET / HTTP/1.1
Host: example.test
X-Forwarded-For: 198.51.100.77
```

Nếu Nginx nhận TCP connection trực tiếp từ 203.0.113.50 thì địa chỉ này là thông tin mạng mà Nginx quan sát được. Giá trị 198.51.100.77 trong header là dữ liệu do client cung cấp và có thể hoàn toàn giả.

### 2.2. X-Real-IP

`X-Real-IP` thường chứa một địa chỉ IP đơn:

```http
X-Real-IP: 203.0.113.50
```

Header này cũng có thể bị client tự gửi. Chỉ sử dụng nó làm nguồn thay thế khi request đến từ một proxy tin cậy và proxy đó được cấu hình để ghi đè giá trị do client cung cấp.

Nginx Real IP module mặc định sử dụng `X-Real-IP` nếu không khai báo `real_ip_header` khác. Trong cấu hình production, nên ghi rõ header đang được tin cậy để tránh phụ thuộc vào mặc định.

### 2.3. X-Forwarded-Proto và X-Forwarded-Host

`X-Forwarded-Proto` thường cho biết giao thức phía client:

```http
X-Forwarded-Proto: https
```

`X-Forwarded-Host` thường mang hostname mà client truy cập:

```http
X-Forwarded-Host: app.example.test
```

Các giá trị này cũng có thể bị giả mạo. Nếu Nginx trực tiếp kết thúc TLS, `$scheme` phản ánh giao thức Nginx nhận được. Nếu load balancer kết thúc TLS rồi chuyển HTTP nội bộ tới Nginx, `$scheme` ở Nginx sẽ là `http`, dù client đã dùng HTTPS.

Trong kiến trúc TLS offload, chỉ dùng proto/host từ load balancer đã tin cậy và phải bảo đảm load balancer ghi đè header đầu vào. Không sao chép mù quáng `$http_x_forwarded_proto` hoặc `$http_x_forwarded_host` từ mọi request.

### 2.4. Forwarded theo RFC 7239

RFC 7239 định nghĩa header `Forwarded` với các tham số như `for`, `by`, `host` và `proto`:

```http
Forwarded: for=203.0.113.50;proto=https;host=app.example.test
```

Với IPv6, giá trị `for` cần biểu diễn theo cú pháp node của RFC, ví dụ:

```http
Forwarded: for="[2001:db8::50]";proto=https
```

`Forwarded` là chuẩn hóa hơn nhóm `X-Forwarded-*`, nhưng vẫn không tự đáng tin. RFC nêu rõ client hoặc proxy trung gian có thể sửa header này. Muốn sử dụng an toàn, phải xác định proxy nào đáng tin và bảo vệ đường truyền giữa các hop.

Nginx Real IP module không phân tích cú pháp tham số `for=` của RFC 7239. Directive `real_ip_header` cần một trường chứa địa chỉ theo định dạng mà module mong đợi; không đặt `real_ip_header Forwarded` rồi kỳ vọng Nginx tự tách `for=...`. Nếu hệ thống cần RFC 7239, hãy để proxy tin cậy chuẩn hóa thành header mà Nginx hỗ trợ hoặc xử lý bằng thành phần có parser RFC 7239 đúng chuẩn.

### 2.5. Không có header nào tự xác thực người gửi

Các header sau đều có thể bị client tự đặt nếu ingress không xóa hoặc ghi đè:

| Header | Nội dung | Rủi ro nếu tin trực tiếp |
| --- | --- | --- |
| `X-Forwarded-For` | Chuỗi IP | Giả mạo IP, né rate limit/ACL |
| `X-Real-IP` | IP đơn | Giả mạo nguồn client |
| `X-Forwarded-Proto` | http/https | Sai redirect, URL tuyệt đối hoặc cookie policy |
| `X-Forwarded-Host` | Host gốc | Host header poisoning, tạo link độc hại |
| `X-Forwarded-Port` | Port gốc | Tạo URL hoặc redirect sai |
| `Forwarded` | Chuỗi tham số proxy | Giả mạo chain và tiết lộ cấu trúc mạng |

## 3. Mô hình tin cậy giữa client, proxy và Nginx

### 3.1. Trust boundary

Một mô hình thường gặp:

```mermaid
flowchart LR
    C["Client không tin cậy"] --> P["Load balancer / proxy tin cậy"]
    P --> N["Nginx Real IP"]
    N --> A["Backend application"]
    N -. "Ghi log, rate limit, ACL" .-> O["Observability / Security"]
```

Load balancer là thành phần nhìn thấy TCP source của client. Nó cần loại bỏ hoặc ghi đè các header client có thể tự đặt, rồi tạo header chuyển tiếp theo chính sách đã thống nhất.

Nginx chỉ chấp nhận địa chỉ thay thế khi TCP peer hiện tại thuộc danh sách proxy tin cậy. Nginx có thể dùng địa chỉ đã xác minh cho log, rate limiting, allow/deny và header gửi tới backend.

Backend nên chỉ nhận traffic từ Nginx và sử dụng header đã được Nginx chuẩn hóa. Nếu backend vẫn nhận traffic trực tiếp từ Internet, người dùng có thể bỏ qua toàn bộ trust boundary ở Nginx.

### 3.2. Phân biệt socket peer và client address

Nginx cung cấp hai biến quan trọng:

| Biến | Ý nghĩa |
| --- | --- |
| `$remote_addr` | Địa chỉ client hiện tại; có thể được Real IP module thay bằng địa chỉ từ proxy tin cậy |
| `$realip_remote_addr` | Địa chỉ peer ban đầu mà Nginx nhận TCP connection trước khi thay thế |

Ví dụ Nginx nhận TCP connection từ load balancer 192.0.2.10 và header chứa client 203.0.113.50:

- `$remote_addr` sau xử lý Real IP: 203.0.113.50.
- `$realip_remote_addr`: 192.0.2.10.

Giữ cả hai giá trị giúp phân biệt người dùng với proxy đã kết nối tới Nginx. Khi điều tra sự cố, log cả địa chỉ đã xác minh và peer ban đầu; không log toàn bộ header chưa tin cậy trong production nếu không có nhu cầu cụ thể.

### 3.3. Trust list phải phản ánh địa chỉ nguồn thực tế

Chỉ khai báo địa chỉ hoặc CIDR của proxy thực sự kết nối tới Nginx:

```nginx
set_real_ip_from 192.0.2.10;
set_real_ip_from 10.20.0.0/24;
set_real_ip_from 2001:db8:100::/48;
```

Các địa chỉ trên là dải dành cho tài liệu ví dụ. Thay bằng địa chỉ egress thực tế của load balancer hoặc reverse proxy.

Không khai báo toàn bộ Internet như một proxy tin cậy:

```nginx
# Không dùng trong production:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
```

Nếu tin mọi nguồn, bất kỳ client nào có thể gửi header giả và khiến Nginx thay địa chỉ client theo dữ liệu đó. Directive `set_real_ip_from unix:` cũng tin mọi UNIX-domain socket; chỉ sử dụng nếu mọi process có quyền truy cập socket đều nằm trong trust boundary đã kiểm soát.

### 3.4. Bảo vệ đường truy cập trực tiếp tới origin

Nếu kiến trúc yêu cầu mọi request đi qua CDN hoặc load balancer, hãy giới hạn kết nối tới origin bằng firewall, security group, private network hoặc ACL ở hạ tầng. Danh sách Real IP chỉ xác định peer được phép cung cấp địa chỉ thay thế; nó không tự ngăn client truy cập trực tiếp vào Nginx.

Nếu origin vẫn công khai, client có thể bỏ qua WAF, bot control hoặc rate limit ở lớp proxy phía trước. Khi đó, phải xử lý request trực tiếp như một ingress độc lập và không tin header của nó.

## 4. Cấu hình ngx_http_realip_module

### 4.1. Kiểm tra module

`ngx_http_realip_module` thay đổi địa chỉ client theo header được chỉ định. Module này không được build mặc định trong mọi bản Nginx; cần build với:

```text
--with-http_realip_module
```

Kiểm tra:

```bash
nginx -V 2>&1
```

Tìm tham số `--with-http_realip_module` trong configure arguments. Nếu thiếu, cần dùng package/build có module hoặc build lại Nginx theo quy trình triển khai của hệ thống.

### 4.2. Ba directive cốt lõi

| Directive | Vai trò |
| --- | --- |
| `set_real_ip_from` | Khai báo địa chỉ/CIDR proxy tin cậy |
| `real_ip_header` | Chọn header chứa địa chỉ thay thế |
| `real_ip_recursive` | Quyết định cách tìm địa chỉ không tin cậy cuối cùng trong chuỗi |

Cấu hình cơ bản:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

`set_real_ip_from` có thể nhận một địa chỉ, CIDR hoặc `unix:`. IPv4 và IPv6 đều được hỗ trợ. `real_ip_header` mặc định là `X-Real-IP`; khi dùng XFF, khai báo rõ `X-Forwarded-For`.

### 4.3. real_ip_recursive off và on

Mặc định `real_ip_recursive` là `off`.

- Khi `off`, nếu peer kết nối tới Nginx thuộc trust list, Nginx thay địa chỉ bằng địa chỉ cuối cùng trong header.
- Khi `on`, Nginx đi từ phải sang trái trong chuỗi header, bỏ qua các địa chỉ thuộc trust list và chọn địa chỉ không tin cậy cuối cùng.

Ví dụ peer kết nối tới Nginx là proxy B (192.0.2.20). Header nhận được:

```http
X-Forwarded-For: 203.0.113.50, 192.0.2.10
```

Giả sử cả proxy A 192.0.2.10 và proxy B 192.0.2.20 đều được tin cậy:

- `real_ip_recursive off` chọn địa chỉ cuối trong header là 192.0.2.10.
- `real_ip_recursive on` bỏ qua 192.0.2.10 vì đó là proxy tin cậy, rồi chọn 203.0.113.50 là địa chỉ không tin cậy cuối cùng.

Đây là cách xử lý chuỗi nhiều proxy khi mỗi proxy trong chuỗi được kiểm soát và có quy tắc ghi header nhất quán. Nếu chỉ có một proxy trước Nginx và nó ghi một địa chỉ client đã xác minh, cả hai chế độ có thể cho cùng kết quả.

### 4.4. Trust list phải bao gồm các proxy trung gian

Với chuỗi:

```text
Client 203.0.113.50
  -> Proxy A 192.0.2.10
  -> Proxy B 192.0.2.20
  -> Nginx
```

Proxy A phải khởi tạo XFF từ địa chỉ client mà nó quan sát được, không giữ tiền tố giả mạo do client gửi. Proxy B thêm địa chỉ của Proxy A vào cuối chuỗi. Nginx nhận TCP connection từ Proxy B.

Nginx cần tin cậy Proxy B và các proxy trung gian được ghi trong chain. Nếu thiếu một proxy trung gian trong trust list, thuật toán recursive có thể dừng ở địa chỉ proxy đó và chọn sai địa chỉ client. Nếu trust nhầm một dải mạng có client không kiểm soát được, client có thể giả mạo phần chain tương ứng.

### 4.5. Không trust header nếu peer không tin cậy

Real IP module chỉ thay địa chỉ khi peer kết nối tới Nginx khớp với một địa chỉ trong trust list. Nếu client kết nối trực tiếp từ một địa chỉ không nằm trong danh sách, giá trị XFF hoặc X-Real-IP do client gửi không làm thay đổi `$remote_addr`.

Đây là thuộc tính cốt lõi để ngăn giả mạo IP: trust peer trước, sau đó mới diễn giải header.

## 5. Chuẩn hóa header khi proxy tới backend

### 5.1. Ghi đè header đầu vào

Ở ingress trực tiếp, Nginx có thể đặt lại các header bằng giá trị mà nó quan sát được:

```nginx
location / {
    proxy_pass http://app_backend;

    proxy_set_header Host $server_name;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host $server_name;
    proxy_set_header X-Forwarded-Port $server_port;

    proxy_set_header Forwarded "";
}
```

Cấu hình này dùng khi Nginx là trust boundary cuối cùng trước backend. `$remote_addr` đã là địa chỉ client được xác minh; gán XFF bằng giá trị đó sẽ bỏ tiền tố giả mạo do client gửi.

`proxy_set_header Forwarded ""` yêu cầu Nginx không chuyển header Forwarded nhận từ client tới backend. Nếu ứng dụng cần RFC 7239, hãy tạo header chuẩn hóa bằng thành phần hiểu cú pháp RFC và có quy tắc IPv6/escaping phù hợp.

### 5.2. Nginx đứng sau load balancer tin cậy

Khi Nginx nhận request từ load balancer, khai báo peer tin cậy và bật Real IP:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    set_real_ip_from 2001:db8:100::10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.internal;

        location / {
            proxy_pass http://app_backend;

            proxy_set_header Host $server_name;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $server_name;
            proxy_set_header X-Proxy-Peer-IP $realip_remote_addr;
            proxy_set_header Forwarded "";
        }
    }
}
```

Các địa chỉ proxy trong ví dụ là tài liệu. Với cấu hình này, Nginx xác minh peer bằng TCP source, tính địa chỉ client từ XFF, rồi gửi một giá trị XFF chuẩn hóa tới backend. Header X-Proxy-Peer-IP giữ địa chỉ proxy kết nối trực tiếp tới Nginx để hỗ trợ chẩn đoán nội bộ.

Trong thực tế, cần giới hạn cổng 8080 chỉ cho load balancer kết nối. Nếu client có thể truy cập trực tiếp listener này, header giả mạo từ nguồn khác sẽ không được Real IP module tin, nhưng vẫn có thể truy cập origin nếu firewall không chặn.

Trong ví dụ, `$server_port` là cổng listener nội bộ 8080. Nếu load balancer kết thúc TLS ở cổng ngoài 443 rồi chuyển HTTP tới Nginx ở 8080, không dùng `$server_port` làm cổng public. Hãy dùng cổng public cố định hoặc một giá trị do load balancer tin cậy gửi và Nginx xác thực theo peer, tương tự cách chuẩn hóa `X-Forwarded-Proto`.

### 5.3. Vì sao proxy_add_x_forwarded_for có thể nguy hiểm?

Biến `$proxy_add_x_forwarded_for` tạo giá trị bằng cách nối header XFF request nhận vào với `$remote_addr`, phân cách bằng dấu phẩy. Nếu client trực tiếp gửi:

```http
X-Forwarded-For: 198.51.100.77
```

và TCP source thực là 203.0.113.50, Nginx có thể gửi tới backend:

```http
X-Forwarded-For: 198.51.100.77, 203.0.113.50
```

Giá trị giả vẫn còn ở bên trái. Nếu backend hoặc middleware tin địa chỉ đầu tiên, kẻ gửi request có thể giả mạo IP.

Chỉ dùng `$proxy_add_x_forwarded_for` khi chuỗi đầu vào đã được làm sạch bởi proxy tin cậy và backend có thuật toán phân tích chain từ phải sang trái dựa trên trust list rõ ràng. Ở ingress công khai đơn giản, dùng `$remote_addr` để ghi đè XFF thường dễ kiểm chứng hơn.

Khi Real IP module đã thay `$remote_addr` bằng địa chỉ client, `$proxy_add_x_forwarded_for` sẽ nối thêm địa chỉ đã thay thế đó. Nó không nhất thiết đại diện cho địa chỉ socket peer ban đầu; dùng `$realip_remote_addr` nếu cần ghi lại peer kết nối trực tiếp tới Nginx.

### 5.4. Chú ý kế thừa proxy_set_header

Các directive `proxy_set_header` ở context con chỉ được kế thừa từ cấp cha nếu cấp con không khai báo bất kỳ directive `proxy_set_header` nào. Nếu một location thêm một header riêng, các header đã đặt ở cấp server có thể không còn được kế thừa như dự định.

Ví dụ, nếu cấu hình chuẩn hóa header nằm ở server nhưng location có thêm `proxy_set_header X-Debug test;`, cần kiểm tra lại toàn bộ danh sách header trong location đó. Có thể dùng file include chung để giữ cấu hình đồng nhất, nhưng hãy bảo đảm include chứa đầy đủ header bắt buộc và được đặt trong đúng context.

### 5.5. Không tin proto và host từ mọi client

Nếu Nginx kết thúc TLS trực tiếp, `$scheme` có thể dùng để tạo X-Forwarded-Proto. Nếu TLS được kết thúc tại load balancer, Nginx nhìn thấy giao thức của chặng LB → Nginx, thường là HTTP nội bộ. Khi đó, chỉ dùng proto do LB đã xác thực và ghi đè.

Ví dụ chỉ chấp nhận proto từ một LB cụ thể:

Directive `map` được khai báo trong context `http`:

```nginx
map "$realip_remote_addr:$http_x_forwarded_proto" $client_scheme {
    default                  $scheme;
    "192.0.2.10:http"        http;
    "192.0.2.10:https"       https;
}
```

Sau đó:

```nginx
proxy_set_header X-Forwarded-Proto $client_scheme;
```

Ví dụ map trên chỉ phù hợp khi peer 192.0.2.10 thực sự là LB duy nhất được tin cậy cho listener này và LB ghi đè header. Với nhiều LB, khai báo từng địa chỉ/CIDR và kiểm tra giá trị proto hợp lệ. Đối với Host, dùng server name đã xác định hoặc một allowlist host rõ ràng; không phản chiếu Host tùy ý vào backend.

## 6. PROXY protocol khác với HTTP forwarded headers

### 6.1. PROXY protocol là metadata ở tầng kết nối

PROXY protocol được load balancer gửi trước dữ liệu ứng dụng để truyền thông tin địa chỉ nguồn/đích. Nó không phải HTTP header như XFF. Nginx phải bật tham số `proxy_protocol` trên listener tương ứng trước khi đọc metadata này.

Ví dụ HTTP listener nhận TLS sau PROXY preamble:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    real_ip_header proxy_protocol;

    server {
        listen 443 ssl proxy_protocol;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
        }
    }
}
```

Load balancer phải được cấu hình gửi PROXY protocol và nguồn kết nối phải khớp trust list. Listener chờ PROXY preamble; client gửi TLS/HTTP trực tiếp mà không có preamble sẽ không được xử lý như kết nối thông thường.

### 6.2. PROXY protocol không tự có xác thực mật mã

PROXY protocol truyền metadata ở tầng kết nối, nhưng bản thân preamble không thay thế xác thực peer hoặc mã hóa đường truyền. Chỉ cho phép load balancer được kiểm soát kết nối tới listener đó; dùng private network/firewall và TLS hoặc mTLS giữa các hop nếu kiến trúc yêu cầu.

PROXY protocol có phiên bản 1 dạng văn bản và phiên bản 2 dạng nhị phân. Load balancer và listener Nginx phải thống nhất việc gửi/nhận protocol này. Listener bật `proxy_protocol` chờ preamble trước dữ liệu TLS/HTTP; không dùng chung listener đó cho client trực tiếp không gửi PROXY header.

### 6.3. Stream Real IP module

Với module stream, Real IP module riêng dùng PROXY protocol:

```nginx
stream {
    server {
        listen 9000 proxy_protocol;

        set_real_ip_from 192.0.2.10;

        proxy_pass tcp_backend;
    }
}
```

`ngx_stream_realip_module` không phân tích X-Forwarded-For. Module này dùng địa chỉ trong PROXY protocol header, cần build với `--with-stream_realip_module` và listener phải bật `proxy_protocol`. Đừng nhầm module stream với `ngx_http_realip_module`.

## 7. Kiểm thử giả mạo IP theo ma trận

### 7.1. Các tình huống cần kiểm tra

| Tình huống | TCP peer | Header nhận vào | Kết quả mong đợi |
| --- | --- | --- | --- |
| Client trực tiếp, không có XFF | Không tin cậy | Không có | `$remote_addr` bằng TCP peer |
| Client trực tiếp, XFF giả | Không tin cậy | XFF chứa IP giả | Header không thay đổi `$remote_addr` |
| Client trực tiếp, X-Real-IP giả | Không tin cậy | X-Real-IP chứa IP giả | Header không thay đổi `$remote_addr` |
| Proxy tin cậy, một IP client | Trust list | XFF chứa IP client | `$remote_addr` bằng IP do proxy gửi |
| Proxy tin cậy, nhiều hop | Trust list | XFF chứa client và proxy trung gian | Recursive on chọn địa chỉ không tin cậy cuối cùng |
| Proxy tin cậy, thiếu XFF | Trust list | Không có | Nginx chỉ biết địa chỉ peer proxy |
| Proxy không nằm trong trust list | Không tin cậy | XFF có IP giả | Nginx giữ TCP peer |

### 7.2. Dấu hiệu một bài test thành công

Không chỉ kiểm tra response status. Cần quan sát đồng thời:

- `$remote_addr` trong Nginx access log.
- `$realip_remote_addr` để xác nhận peer ban đầu.
- `X-Real-IP` và `X-Forwarded-For` backend thực sự nhận.
- Header `Forwarded` giả có bị loại bỏ hay không.
- Kết quả rate limit hoặc ACL nếu chúng dùng IP client.
- Error log khi header sai định dạng hoặc module thiếu.

Một bài test giả mạo thành công về mặt phòng thủ khi giá trị giả không làm thay đổi địa chỉ client đã xác minh và không được chuyển tiếp nguyên vẹn tới backend.

## 8. Lab: kiểm tra header từ client tin cậy và không tin cậy

Lab tạo Nginx ở loopback, một Python backend chỉ để echo header và hai địa chỉ nguồn loopback đại diện cho proxy. Chạy trong Linux cục bộ. Các địa chỉ 127.0.0.2, 127.0.0.3 và 127.0.0.4 chỉ dùng cho lab; không đưa dải loopback vào trust list production.

Trên Linux, loopback thường có route cho dải 127.0.0.0/8. Kiểm tra trước bằng `ip addr show lo`. Nếu curl không bind được các địa chỉ phụ, thêm tạm các địa chỉ nguồn cho lab rồi gỡ sau khi dừng:

```bash
sudo ip addr add 127.0.0.2/8 dev lo
sudo ip addr add 127.0.0.3/8 dev lo
sudo ip addr add 127.0.0.4/8 dev lo
```

Sau khi hoàn thành lab:

```bash
sudo ip addr del 127.0.0.2/8 dev lo
sudo ip addr del 127.0.0.3/8 dev lo
sudo ip addr del 127.0.0.4/8 dev lo
```

Chỉ thêm địa chỉ nếu chúng chưa được cấu hình sẵn; chỉ gỡ những địa chỉ mà bạn đã thêm riêng cho lab.

### 8.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-forwarded-lab/logs
cd /tmp/nginx-forwarded-lab
```

### 8.2. Tạo backend echo header

Tạo file `backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

HEADER_NAMES = [
    "Host",
    "X-Real-IP",
    "X-Forwarded-For",
    "X-Forwarded-Proto",
    "X-Forwarded-Host",
    "X-Forwarded-Port",
    "X-Proxy-Peer-IP",
    "Forwarded",
]

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        received = {
            name: self.headers.get(name)
            for name in HEADER_NAMES
        }

        payload = json.dumps({
            "backend_peer": self.client_address[0],
            "path": self.path,
            "received_headers": received,
        }, ensure_ascii=False, indent=2).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19092), Handler)
    print("header echo backend listening on 127.0.0.1:19092")
    server.serve_forever()
```

Backend chỉ bind loopback. Nó trả lại các header Nginx gửi tới để người học nhìn thấy kết quả chuẩn hóa. Chạy ở terminal riêng:

```bash
python3 backend.py
```

### 8.3. Tạo cấu hình Nginx

Tạo file `/tmp/nginx-forwarded-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-forwarded-lab/nginx.pid;
error_log /tmp/nginx-forwarded-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    # Chỉ dùng các địa chỉ loopback này trong lab.
    set_real_ip_from 127.0.0.2;
    set_real_ip_from 127.0.0.3;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format realip_lab escape=json
        '{"time":"$time_iso8601",'
        '"peer":"$realip_remote_addr",'
        '"client":"$remote_addr",'
        '"xff_received":"$http_x_forwarded_for",'
        '"status":$status}';

    access_log /tmp/nginx-forwarded-lab/logs/access.json realip_lab;

    server {
        listen 127.0.0.1:18092;
        server_name localhost;

        location /echo {
            proxy_pass http://127.0.0.1:19092;

            # Ghi đè header do client gửi bằng giá trị Nginx đã xác minh.
            proxy_set_header Host $server_name;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $server_name;
            proxy_set_header X-Forwarded-Port $server_port;
            proxy_set_header X-Proxy-Peer-IP $realip_remote_addr;

            # Không chuyển tiếp Forwarded thô do client gửi.
            proxy_set_header Forwarded "";
        }
    }
}
```

Access log lab ghi XFF đầu vào để nhìn thấy giá trị giả. Không sao chép cách log header thô này sang production nếu không có nhu cầu, giới hạn truy cập và kiểm soát dữ liệu.

### 8.4. Kiểm tra và khởi động Nginx

```bash
nginx -V 2>&1
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf
```

Nếu Nginx báo không nhận directive Real IP, kiểm tra build option `--with-http_realip_module`. Đảm bảo cổng 18092 và 19092 chưa được process khác sử dụng.

### 8.5. Test 1 — Client trực tiếp gửi XFF giả

Giả lập client không tin cậy ở địa chỉ 127.0.0.4:

```bash
curl --interface 127.0.0.4 -sS \
  -H 'X-Forwarded-For: 198.51.100.66' \
  -H 'X-Real-IP: 203.0.113.66' \
  -H 'Forwarded: for=203.0.113.66;proto=https' \
  http://127.0.0.1:18092/echo
```

Kết quả mong đợi trong JSON backend:

- `backend_peer` là 127.0.0.1 vì backend nhận TCP connection từ Nginx.
- `X-Real-IP` là 127.0.0.4.
- `X-Forwarded-For` là 127.0.0.4.
- `X-Proxy-Peer-IP` là 127.0.0.4.
- `Forwarded` không xuất hiện vì Nginx đã loại header đầu vào.

Nginx không tin 127.0.0.4 vì địa chỉ này không nằm trong trust list. Hai header giả không làm thay đổi `$remote_addr`. XFF gửi tới backend đã được ghi đè bằng địa chỉ Nginx quan sát được.

### 8.6. Test 2 — Proxy tin cậy gửi một IP client

Giả lập kết nối tới Nginx từ peer 127.0.0.2, là địa chỉ được khai báo tin cậy:

```bash
curl --interface 127.0.0.2 -sS \
  -H 'X-Forwarded-For: 198.51.100.77' \
  http://127.0.0.1:18092/echo
```

Kết quả mong đợi:

- `$realip_remote_addr` là 127.0.0.2.
- `$remote_addr` là 198.51.100.77.
- Backend nhận `X-Real-IP` và `X-Forwarded-For` là 198.51.100.77.
- Backend nhận `X-Proxy-Peer-IP` là 127.0.0.2.

Lab đang mô phỏng proxy bằng cách bind nguồn curl vào địa chỉ được tin cậy. Trong production, chỉ load balancer thật mới được phép dùng địa chỉ nguồn đó và nó phải ghi đè XFF theo chính sách.

### 8.7. Test 3 — Chuỗi có proxy trung gian

Giả lập XFF chứa client ở trái và proxy trung gian ở phải:

```bash
curl --interface 127.0.0.2 -sS \
  -H 'X-Forwarded-For: 198.51.100.77, 127.0.0.3' \
  http://127.0.0.1:18092/echo
```

Với `real_ip_recursive on` và trust list gồm 127.0.0.2 cùng 127.0.0.3, Nginx bỏ qua địa chỉ proxy trung gian 127.0.0.3 và chọn 198.51.100.77.

Backend phải nhận:

```text
X-Real-IP: 198.51.100.77
X-Forwarded-For: 198.51.100.77
X-Proxy-Peer-IP: 127.0.0.2
```

### 8.8. Test 4 — So sánh recursive off

Chỉ thay cấu hình lab:

```bash
sed -i 's/real_ip_recursive on;/real_ip_recursive off;/' \
  /tmp/nginx-forwarded-lab/nginx.conf
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s reload
```

Gửi lại request có chain ở Test 3. Với recursive off, Nginx chọn địa chỉ cuối cùng trong header, tức 127.0.0.3. Đây là địa chỉ proxy trung gian, không phải client ban đầu.

Khôi phục recursive on sau khi so sánh:

```bash
sed -i 's/real_ip_recursive off;/real_ip_recursive on;/' \
  /tmp/nginx-forwarded-lab/nginx.conf
nginx -t -c /tmp/nginx-forwarded-lab/nginx.conf
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s reload
```

### 8.9. Test 5 — Proxy tin cậy không gửi XFF

Gửi request từ peer 127.0.0.2 nhưng không có XFF:

```bash
curl --interface 127.0.0.2 -sS \
  http://127.0.0.1:18092/echo
```

Nginx không có dữ liệu để khôi phục địa chỉ client ban đầu, nên `$remote_addr` vẫn là 127.0.0.2. Không thể suy ra client thật chỉ từ việc peer là một load balancer. Cần sửa cấu hình load balancer để nó gửi header hợp lệ, đồng thời bảo đảm chỉ proxy tin cậy mới kết nối được tới listener.

### 8.10. Kiểm tra log

```bash
tail -n 20 /tmp/nginx-forwarded-lab/logs/access.json
tail -n 30 /tmp/nginx-forwarded-lab/logs/error.log
```

So sánh trường `peer` với `client`:

- `peer` là địa chỉ kết nối ban đầu.
- `client` là địa chỉ sau khi Real IP module xử lý.

Với client trực tiếp không tin cậy, hai giá trị bằng nhau. Với proxy tin cậy và XFF hợp lệ, hai giá trị khác nhau.

### 8.11. Dừng lab

```bash
nginx -c /tmp/nginx-forwarded-lab/nginx.conf -s quit
```

Dừng Python backend bằng Ctrl+C. Chỉ xóa thư mục lab sau khi xác nhận hai process đã dừng và dữ liệu không còn cần thiết.

## 9. Kiểm thử rate limit và access control

### 9.1. Dùng địa chỉ đã xác minh làm khóa rate limit

Sau khi trust boundary được cấu hình đúng, có thể dùng `$binary_remote_addr` để tạo khóa rate limit theo địa chỉ client:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
```

`$binary_remote_addr` dựa trên địa chỉ client hiện tại của Nginx. Khi Real IP module hoạt động, nó dùng địa chỉ đã thay thế. Không dùng `$http_x_forwarded_for` trực tiếp làm khóa vì client có thể tự thay giá trị và tạo vô số khóa giả.

### 9.2. Kiểm thử allow/deny

Các quy tắc IP access control cũng cần dùng địa chỉ đã xác minh:

```nginx
location /internal/ {
    allow 198.51.100.0/24;
    deny all;

    proxy_pass http://internal_backend;
}
```

Địa chỉ mạng trên chỉ là ví dụ. Nếu Nginx nhận request từ trusted proxy, hãy xác nhận `$remote_addr` được thay đúng trước khi áp dụng allow/deny. Nếu client có thể truy cập origin trực tiếp, kiểm thử cả đường đi trực tiếp và đường qua proxy.

### 9.3. Test né rate limit bằng header giả

Thử gửi nhiều request với XFF thay đổi nhưng cùng một TCP source không tin cậy. Nếu rate limit dùng `$binary_remote_addr` sau Real IP, các request vẫn được tính cùng một client source. Nếu khóa dùng raw `$http_x_forwarded_for`, mỗi giá trị giả có thể tạo khóa khác và làm sai chính sách.

### 9.4. Backend chỉ tin Nginx

Nếu backend hỗ trợ trust proxy, cấu hình để nó chỉ tin header từ Nginx hoặc proxy nội bộ được xác định. Không bật chế độ "trust all proxies" trong framework khi ứng dụng vẫn có thể nhận request trực tiếp từ client.

Kiểm tra:
- Backend chỉ nhận kết nối từ Nginx qua firewall/private network.
- Header IP được Nginx ghi đè.
- Framework chỉ trust số hop hoặc dải proxy đã khai báo.
- Không có đường truy cập khác bỏ qua Nginx.
- Log backend ghi peer socket và địa chỉ client đã xác minh khi cần điều tra.

## 10. Kiểm thử IPv4, IPv6 và nhiều định dạng

### 10.1. IPv4 và IPv6

Trust list có thể chứa IPv4, IPv6 và CIDR:

```nginx
set_real_ip_from 192.0.2.10;
set_real_ip_from 192.0.2.0/24;
set_real_ip_from 2001:db8:100::10;
set_real_ip_from 2001:db8:100::/48;
```

Kiểm thử client IPv6 qua proxy IPv6 và xác nhận địa chỉ được giữ đúng định dạng. Không tự cắt chuỗi IPv6 bằng dấu hai chấm để lấy port; IPv6 có nhiều dấu hai chấm và phải được xử lý bằng parser địa chỉ.

### 10.2. Địa chỉ kèm port

Real IP module có thể thay cả địa chỉ và port nếu header chứa port theo cú pháp phù hợp RFC 3986. Kiểm tra hành vi trên phiên bản Nginx đang dùng nếu log hoặc ứng dụng phụ thuộc port client.

Không dùng chuỗi tự ghép kiểu `2001:db8::1:443` để phân biệt địa chỉ và port vì cách viết có thể mơ hồ. Dùng định dạng IPv6 có ngoặc vuông khi cần chỉ rõ port.

### 10.3. Nhiều header XFF

Một request có thể chứa nhiều trường XFF hoặc một trường với nhiều địa chỉ. Kiểm tra toàn bộ chuỗi mà proxy thực tế gửi, thứ tự append và việc mỗi proxy có ghi đè header do client gửi hay không.

Không tự giả định tất cả CDN, load balancer và framework xử lý nhiều header giống nhau. Dùng packet capture hoặc access log ở từng hop trong môi trường kiểm thử để xác minh.

## 11. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx luôn ghi IP load balancer | Chưa bật Real IP hoặc thiếu trust peer | Kiểm tra module, set_real_ip_from và real_ip_header |
| Nginx nhận IP do client tự gửi | Trust CIDR quá rộng hoặc origin có thể bị truy cập từ nguồn tin cậy giả | Kiểm tra trust list và firewall |
| Multi-hop chọn IP của proxy trung gian | real_ip_recursive off hoặc thiếu trust proxy trung gian | Kiểm tra thứ tự XFF và trust list |
| IP client sai sau khi thêm CDN | CDN append/overwrite XFF khác giả định | Xem header thực tế giữa các hop |
| Backend thấy XFF có tiền tố lạ | Nginx dùng proxy_add_x_forwarded_for với XFF đầu vào chưa sạch | Ghi đè XFF bằng $remote_addr hoặc chuẩn hóa chain |
| X-Real-IP khác XFF | Hai header được xử lý ở các proxy khác nhau | Chuẩn hóa một nguồn IP tại ingress |
| Backend nhận Forwarded giả | Header gốc chưa bị xóa hoặc chuẩn hóa | Dùng proxy_set_header Forwarded "" nếu không dùng |
| HTTPS bị nhận thành HTTP | TLS kết thúc ở LB, Nginx dùng $scheme nội bộ | Chỉ tin proto từ LB đã xác thực |
| Header không được ghi đè ở một location | proxy_set_header ở context con làm thay đổi kế thừa | Kiểm tra toàn bộ directive ở location |
| nginx báo unknown directive | Real IP module không được build/load | Kiểm tra nginx -V hoặc package |
| IP ACL chặn nhầm client | Địa chỉ được tính trước/sau proxy không như dự kiến | So sánh remote_addr và realip_remote_addr |
| Rate limit bị né | Khóa dùng raw forwarded header hoặc origin bypass | Dùng binary_remote_addr sau trust và chặn bypass |

## 12. Quy trình điều tra khi nghi ngờ giả mạo IP

1. Xác định địa chỉ TCP peer thực tế từ log Nginx hoặc packet capture.
2. Kiểm tra peer có nằm trong trust list hay không.
3. Ghi nhận XFF đầu vào và thứ tự các proxy trong môi trường kiểm thử.
4. So sánh `$remote_addr` với `$realip_remote_addr`.
5. Kiểm tra `real_ip_recursive` và từng CIDR của proxy trung gian.
6. Kiểm tra proxy gần client nhất có xóa/ghi đè XFF client gửi hay không.
7. Kiểm tra header Nginx gửi tới backend sau khi chuẩn hóa.
8. Kiểm tra backend framework có tin mọi proxy hay không.
9. Kiểm tra rate limit, allow/deny và audit log có dùng IP đã xác minh không.
10. Kiểm tra origin có thể bị truy cập trực tiếp ngoài proxy không.
11. Kiểm tra IPv4, IPv6, port và nhiều XFF header nếu hệ thống sử dụng.
12. Lưu lại request mẫu, config liên quan và kết quả test để tái hiện.

Không kết luận IP giả mạo chỉ từ việc XFF khác TCP peer. Với request qua proxy, hai địa chỉ vốn dĩ thường khác nhau. Cần xác định proxy nào tạo header và peer đó có được tin cậy hay không.

## 13. Bài tập thực hành

### Bài tập A — Header giả từ client trực tiếp

Nginx nhận TCP source 203.0.113.50 và XFF là 198.51.100.77. Source không thuộc trust list.

**Đáp án:** `$remote_addr` phải giữ 203.0.113.50. XFF không được dùng để thay địa chỉ client. Nếu proxy tới backend, ghi đè XFF bằng địa chỉ đã xác minh.

### Bài tập B — Một proxy tin cậy

Nginx nhận TCP source 192.0.2.10, proxy được tin cậy và XFF là 203.0.113.50.

**Đáp án:** Real IP module có thể thay `$remote_addr` thành 203.0.113.50; `$realip_remote_addr` giữ 192.0.2.10.

### Bài tập C — Hai proxy trung gian

Nginx nhận từ proxy B 192.0.2.20. XFF là `203.0.113.50, 192.0.2.10`. Cả proxy A và B đều được tin cậy.

**Đáp án:** Với `real_ip_recursive on`, Nginx bỏ qua proxy A ở cuối chain và chọn 203.0.113.50. Với `off`, Nginx chọn địa chỉ cuối 192.0.2.10.

### Bài tập D — Vì sao proxy_add_x_forwarded_for chưa đủ an toàn?

Client gửi XFF giả, Nginx nối thêm remote_addr và chuyển cả chuỗi tới backend.

**Đáp án:** Địa chỉ giả vẫn tồn tại trong chuỗi. Nếu backend tin phần tử đầu tiên, nó có thể bị đánh lừa. Cần làm sạch header ở ingress và thống nhất cách backend parse proxy chain.

### Bài tập E — HTTPS bị nhận thành HTTP

Load balancer kết thúc TLS, sau đó chuyển HTTP tới Nginx. Nginx gửi X-Forwarded-Proto bằng `$scheme`.

**Đáp án:** Nginx thấy chặng LB → Nginx là HTTP nên gửi giá trị http. Cần chỉ dùng proto do load balancer tin cậy ghi đè và chỉ nhận từ peer đó.

### Bài tập F — Forwarded không được Real IP module nhận

Cấu hình `real_ip_header Forwarded` nhưng header là `Forwarded: for=203.0.113.50;proto=https`.

**Đáp án:** Real IP module không parse tham số RFC 7239. Dùng XFF hoặc PROXY protocol theo cấu hình tin cậy, hoặc chuyển đổi header ở một thành phần hiểu đúng RFC 7239.

### Bài tập G — Origin có thể bị truy cập trực tiếp

CDN là proxy tin cậy, nhưng Nginx origin vẫn mở cổng công khai.

**Đáp án:** Client có thể bỏ qua CDN và các kiểm soát ở lớp đó. Giới hạn nguồn kết nối tới origin bằng firewall/private network và kiểm thử cả đường truy cập trực tiếp.

## 14. Checklist kiểm thử và triển khai

- [ ] Đã xác định chính xác proxy nào kết nối tới Nginx.
- [ ] Đã kiểm tra Real IP module có trong build.
- [ ] Chỉ khai báo IP/CIDR egress thực tế của proxy tin cậy.
- [ ] Không trust toàn bộ IPv4/IPv6 hoặc mọi UNIX socket nếu không có ranh giới kiểm soát.
- [ ] Đã khai báo rõ real_ip_header.
- [ ] Đã chọn real_ip_recursive theo topology và thứ tự header.
- [ ] Đã hiểu khác biệt giữa $remote_addr và $realip_remote_addr.
- [ ] Proxy đầu tiên xóa/ghi đè header do client gửi.
- [ ] Các proxy trung gian append theo một quy ước đã kiểm thử.
- [ ] Header tới backend được chuẩn hóa và ghi đè tại đúng location.
- [ ] Đã kiểm tra proxy_set_header inheritance ở các context con.
- [ ] Forwarded thô bị loại bỏ nếu backend không sử dụng RFC 7239.
- [ ] Proto/host/port chỉ được nhận từ proxy tin cậy và đã xác thực.
- [ ] Backend chỉ trust Nginx/proxy có trong allowlist.
- [ ] Backend không có đường truy cập công khai bỏ qua trust boundary.
- [ ] Rate limit dùng địa chỉ đã xác minh như $binary_remote_addr.
- [ ] Allow/deny dùng địa chỉ đã xác minh.
- [ ] Đã test client trực tiếp gửi XFF/X-Real-IP/Forwarded giả.
- [ ] Đã test một proxy tin cậy và nhiều proxy trung gian.
- [ ] Đã test recursive on/off và request thiếu XFF.
- [ ] Đã test IPv4, IPv6, port và nhiều header nếu có dùng.
- [ ] Đã kiểm tra PROXY protocol riêng nếu load balancer sử dụng.
- [ ] Access log phân biệt client address với peer address.
- [ ] Không log toàn bộ forwarded header không tin cậy trong production nếu không cần.
- [ ] Đã kiểm tra cấu hình bằng nginx -t và xác nhận header ở backend.

## 15. Tài liệu tham khảo

- [NGINX ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — set_real_ip_from, real_ip_header, real_ip_recursive và biến remote address.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_set_header, proxy_add_x_forwarded_for, kế thừa header và loại bỏ header bằng giá trị rỗng.
- [NGINX ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — Real IP cho stream dựa trên PROXY protocol.
- [RFC 7239: Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html) — cú pháp Forwarded, chuỗi proxy và các cân nhắc về tính toàn vẹn.
- [MDN: X-Forwarded-For](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For) — cách diễn giải chuỗi XFF và rủi ro khi dùng địa chỉ không tin cậy.

---

### Ghi nhớ

Forwarded headers không tự xác thực địa chỉ client. Nginx chỉ nên thay `$remote_addr` khi TCP peer hiện tại thuộc trust list và header được tạo bởi proxy có kiểm soát. `real_ip_recursive on` giúp bỏ qua các proxy trung gian đã tin cậy và chọn địa chỉ không tin cậy cuối cùng trong chuỗi.

Sau khi xác minh, chuẩn hóa header gửi tới backend bằng địa chỉ đã chọn. Không giữ nguyên tiền tố XFF do client gửi nếu chưa có quy trình trust chain rõ ràng. Bảo vệ origin khỏi truy cập trực tiếp, kiểm tra IPv4/IPv6 và nhiều hop, rồi xác nhận cùng một địa chỉ đã xác minh được dùng trong log, rate limit, access control và ứng dụng.
