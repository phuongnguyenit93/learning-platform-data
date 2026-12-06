# Khôi phục IP client bằng `set_real_ip_from`, `real_ip_header` và `real_ip_recursive`

Trong chương **Header và IP gốc** của module **NETWORK_PROXY_NGINX**, Nginx thường đứng sau load balancer, CDN, ingress hoặc một reverse proxy khác. Khi đó địa chỉ IP trên kết nối TCP đến Nginx có thể là **IP của proxy đứng trước**, không phải IP của người dùng cuối. Nếu không phân biệt đúng hai địa chỉ này, access log, giới hạn lưu lượng, kiểm soát truy cập, thống kê và các quyết định liên quan đến bảo mật dễ bị sai lệch.

Ba directive của **`ngx_http_realip_module`** giúp Nginx thay địa chỉ client đang dùng bằng địa chỉ được cung cấp từ **nguồn proxy đã được tin cậy**:

- `set_real_ip_from`: xác định **peer/proxy nào được phép cung cấp** địa chỉ client thay thế.
- `real_ip_header`: chọn header HTTP hoặc thông tin PROXY protocol dùng làm **nguồn địa chỉ thay thế**.
- `real_ip_recursive`: kiểm soát cách chọn địa chỉ từ một chuỗi nhiều proxy trong header, đặc biệt `X-Forwarded-For`.

Đây là kiến thức thực hành quan trọng khi triển khai Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. IP client chính xác còn ảnh hưởng tới `allow`/`deny`, `limit_req`, `limit_conn`, logging, chẩn đoán 403/429, phân tích lỗi 502/504 và việc chuyển thông tin sang backend dùng cache, WebSocket hoặc gRPC.

**Mục tiêu học tập:** Sau bài này, bạn có thể đọc một chuỗi proxy, cấu hình ranh giới tin cậy hẹp, giải thích sự khác biệt khi bật/tắt `real_ip_recursive`, quan sát `$remote_addr` và `$realip_remote_addr`, kiểm thử chống giả mạo header và nhận biết trường hợp cần PROXY protocol thay vì HTTP header.

## 1. Vì sao Nginx nhìn thấy IP không phải người dùng?

Khi client kết nối **trực tiếp** tới Nginx, địa chỉ peer của kết nối TCP thường là địa chỉ nguồn của client, hoặc địa chỉ NAT gần nhất nếu có dịch địa chỉ mạng. Nginx có thể dùng `$remote_addr` để ghi địa chỉ này.

Khi có proxy trung gian:

```mermaid
flowchart LR
    C["Trình duyệt<br/>198.51.100.42"] --> E["Load balancer<br/>10.20.0.10"]
    E --> N["Nginx<br/>10.20.0.20"]
    N --> A["Backend<br/>10.20.0.30"]
```

Trong luồng này:

- **Client công khai (minh họa):** `198.51.100.42`.
- **Peer trực tiếp của Nginx:** `10.20.0.10`, tức load balancer.
- **Backend** có thể chỉ thấy kết nối đến từ Nginx, không phải browser.

Nếu load balancer chuyển tiếp HTTP và bổ sung:

```http
X-Forwarded-For: 198.51.100.42
```

thì Nginx có thêm một **giá trị được khai báo trong HTTP header**. Nhưng header là dữ liệu; chỉ khi chắc chắn nó đến qua một proxy tin cậy và được tạo/xử lý đúng, Nginx mới nên sử dụng làm địa chỉ client.

Các địa chỉ `198.51.100.0/24` và `203.0.113.0/24` dùng trong bài là dải dành cho tài liệu; các địa chỉ `10.20.0.0/24` chỉ minh họa mạng nội bộ. Không sao chép chúng làm whitelist cho môi trường thật nếu topology khác.

### 1.1. Ba khái niệm phải tách bạch

| Khái niệm | Ví dụ | Bản chất |
|---|---|---|
| IP của người dùng cuối theo chuỗi proxy | `198.51.100.42` | Danh tính mạng được hệ thống proxy truyền lại, chỉ đáng tin theo chính sách xác minh |
| IP của peer TCP kết nối vào Nginx | `10.20.0.10` | Địa chỉ mà kernel nhìn thấy ở kết nối hiện tại |
| IP của backend | `10.20.0.30` | Máy chủ nhận request sau `proxy_pass` |

**NAT, VPN và các proxy phía client** có thể khiến “IP client” chỉ là một địa chỉ public dùng chung. Real IP không thể tự khám phá IP riêng của thiết bị nằm sau NAT nếu không có một nguồn dữ liệu tin cậy cung cấp.

### 1.2. Header không phải bằng chứng xác thực

Một client tùy ý có thể gửi:

```http
X-Forwarded-For: 203.0.113.77
X-Real-IP: 203.0.113.77
```

Vì vậy, **không được** mặc định lấy `$http_x_forwarded_for` hay `$http_x_real_ip` làm IP thật cho security policy. Hãy thiết kế danh sách proxy đáng tin cậy bằng `set_real_ip_from` và xác minh cách proxy đầu tiên xử lý các header do client gửi.

## 2. Các directive thuộc module nào và đặt ở đâu?

`set_real_ip_from`, `real_ip_header` và `real_ip_recursive` thuộc **`ngx_http_realip_module`**, một mô-đun HTTP không phải lúc nào cũng được biên dịch mặc định. Với một bản build nguồn Nginx thông dụng, mô-đun này được bật bằng tùy chọn như:

```text
--with-http_realip_module
```

Kiểm tra binary mà bạn thực sự đang dùng:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -V 2>&1 | grep -- '--with-http_realip_module'
```

Nếu `nginx -t` báo `unknown directive "set_real_ip_from"`, hãy kiểm tra đúng binary, phiên bản và mô-đun được build. Một số gói/bản build khác nhau có danh sách module khác nhau. Kết quả `grep` chỉ giúp lọc thông tin; hãy đọc đầy đủ `nginx -V` trước khi kết luận.

Các directive trong bài có context hợp lệ:

| Directive | Context HTTP | Giá trị mặc định hoặc ý nghĩa |
|---|---|---|
| `set_real_ip_from` | `http`, `server`, `location` | Khai báo peer/nguồn được tin cậy |
| `real_ip_header` | `http`, `server`, `location` | Mặc định là `X-Real-IP` |
| `real_ip_recursive` | `http`, `server`, `location` | Mặc định `off` |

**Không đặt** các directive HTTP realip bên trong `events`, `upstream` HTTP hay ngữ cảnh `stream`. Nginx stream có mô-đun và directive riêng cho tình huống khác; không thể coi cấu hình HTTP dưới đây tự áp dụng cho TCP/UDP stream proxy.

## 3. `set_real_ip_from`: xác định ai được tin

Cú pháp:

```nginx
set_real_ip_from address | CIDR | unix:;
```

Bạn có thể khai báo nhiều dòng để chỉ định nhiều peer hoặc dải địa chỉ:

```nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;
    # Hoặc một CIDR hẹp thật sự chứa các proxy do bạn quản lý:
    # set_real_ip_from 10.20.0.0/28;
}
```

Các hình thức phổ biến:

- Một IPv4, ví dụ `10.20.0.10`.
- Một CIDR IPv4, ví dụ `10.20.0.0/28`.
- Một IPv6 hoặc CIDR IPv6, ví dụ `2001:db8:10::1` hoặc `2001:db8:10::/64` (các địa chỉ chỉ minh họa).
- `unix:`, khi muốn tin các kết nối Unix-domain socket phù hợp; không liên quan đến HTTP từ Internet thông thường.
- Ở các phiên bản hỗ trợ, có thể dùng hostname, nhưng việc quản lý địa chỉ sau DNS và thay đổi danh sách proxy cần được đánh giá riêng. Ưu tiên danh sách IP/CIDR được quản lý rõ ràng khi đó là chính sách an ninh.

### 3.1. Directive này tin **peer/proxy**, không phải cấp quyền cho client

Một nhầm lẫn nguy hiểm là coi `set_real_ip_from` như `allow`/`deny`:

```nginx
# CHỈ minh họa trust boundary, không phải allow-list người dùng:
set_real_ip_from 10.20.0.10;
```

Điều này có nghĩa: nếu **kết nối vào Nginx đến từ peer `10.20.0.10`**, Nginx được phép sử dụng thông tin địa chỉ từ nguồn được cấu hình trong `real_ip_header`.

Nó **không** có nghĩa chỉ máy `10.20.0.10` được phép truy cập website. Việc quyết định client nào được vào website có thể dùng `allow`/`deny`, WAF, `auth_request`, mTLS, firewall hoặc cơ chế ứng dụng, tùy yêu cầu.

### 3.2. Không tin mọi IP công khai

Cấu hình đặc biệt nguy hiểm nếu Nginx có thể được kết nối trực tiếp:

```nginx
# KHÔNG dùng như cấu hình mặc định trên môi trường public:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
real_ip_header X-Forwarded-For;
```

Hai CIDR trên cho phép tin tất cả địa chỉ IPv4/IPv6. Một client kết nối trực tiếp có thể tự gửi `X-Forwarded-For` giả và ảnh hưởng giá trị `$remote_addr`. Hậu quả có thể là:

- Ghi access log sai IP.
- Lách giới hạn theo IP hoặc làm cạn quota của địa chỉ người khác.
- Tác động đến rule `allow`/`deny` dựa trên IP.
- Làm sai điều tra sự cố và báo cáo an ninh.

**Nguyên tắc:** Chỉ tin **địa chỉ của các proxy thực sự có quyền gửi traffic vào Nginx**, kết hợp firewall/network policy để chặn đường truy cập trực tiếp không mong muốn.

### 3.3. Proxy đầu tiên phải kiểm soát header từ client

Giả sử hệ thống dùng CDN → load balancer → Nginx. Nếu CDN chấp nhận header `X-Forwarded-For` do client tự gửi nhưng không chuẩn hóa/append đúng địa chỉ đã quan sát, chuỗi đến Nginx có thể mang dữ liệu giả.

Thiết kế an toàn cần xác nhận:

1. Proxy ở rìa có ghi lại IP peer mà nó thật sự nhìn thấy không?
2. Header do client tự gửi có được **xóa, ghi đè hoặc phân biệt** với giá trị do proxy tạo không?
3. Proxy kế tiếp có append địa chỉ của hop trước đúng quy ước không?
4. Nginx chỉ tin những proxy được kiểm soát và có thực sự nằm trên đường đi không?

Không chỉ dựa vào việc IP nằm trong mạng private `10.0.0.0/8`: dải private có thể chứa workload không đáng tin cậy hoặc các máy không phải load balancer.

## 4. `real_ip_header`: Nginx lấy IP từ nguồn nào?

Cú pháp:

```nginx
real_ip_header field | X-Real-IP | X-Forwarded-For | proxy_protocol;
```

Các giá trị phổ biến:

| Giá trị | Kiểu dữ liệu | Khi nào dùng |
|---|---|---|
| `X-Real-IP` | Header HTTP thường chứa một địa chỉ | Proxy upstream đã đặt giá trị chính xác, ví dụ một ingress |
| `X-Forwarded-For` | Header HTTP có thể chứa chuỗi IP cách nhau bởi dấu phẩy | Có một hoặc nhiều hop HTTP proxy |
| `proxy_protocol` | Địa chỉ từ metadata PROXY protocol ở tầng kết nối | Load balancer gửi PROXY protocol và listener Nginx được cấu hình hỗ trợ |

**Mặc định `real_ip_header X-Real-IP`.** Nếu hạ tầng của bạn gửi `X-Forwarded-For` mà không gửi `X-Real-IP`, phải chọn rõ nguồn phù hợp:

```nginx
real_ip_header X-Forwarded-For;
```

`real_ip_header` không có chức năng tự suy ra cái nào trong hai header chính xác hơn. Chọn dựa trên hợp đồng của reverse proxy/load balancer thực tế.

### 4.1. `X-Real-IP` và `X-Forwarded-For` khác nhau

- `X-Real-IP` thường chứa **một IP** do proxy gần nhất gán.
- `X-Forwarded-For` thường là **danh sách nhiều IP**, phản ánh chuỗi proxy theo quy ước append từ trái sang phải.
- Cả hai đều là HTTP header mà client có thể tự tạo nếu không có lớp proxy tin cậy xử lý.

Ví dụ:

```http
X-Real-IP: 198.51.100.42
X-Forwarded-For: 198.51.100.42, 10.20.0.10
```

Nếu dùng `real_ip_header X-Real-IP`, `real_ip_recursive` không có ý nghĩa chọn một phần tử trong danh sách XFF bởi nguồn được chọn không phải XFF.

Nếu chọn XFF, cần hiểu cách đọc chuỗi và việc cấu hình `real_ip_recursive`.

### 4.2. Header `Forwarded` theo RFC không tự thay thế XFF

Ngoài hai header phổ biến, có header chuẩn hóa `Forwarded` dạng:

```http
Forwarded: for=198.51.100.42;proto=https;host=app.example.test
```

Đây là cú pháp cấu trúc khác với một địa chỉ IP đơn lẻ. Đừng tự giả định `real_ip_header Forwarded;` sẽ phân tích tham số `for=...` theo RFC giống như một parser `X-Forwarded-For`. Nếu hạ tầng dùng `Forwarded`, cần cơ chế trích xuất và xác minh phù hợp thay vì sao chép tên header một cách máy móc.

`X-Forwarded-Proto` mô tả scheme gốc, còn `X-Forwarded-Host` mô tả host gốc; **chúng không phải nguồn địa chỉ IP** cho `real_ip_header`.

## 5. `real_ip_recursive`: cách chọn địa chỉ từ nhiều hop

Đây là điểm thường gây nhầm lẫn nhất.

Cú pháp:

```nginx
real_ip_recursive on;
real_ip_recursive off;
```

Mặc định là `off`.

Theo cách xử lý của HTTP realip module khi peer kết nối được tin:

- Với `off`, Nginx thường thay IP client bằng **địa chỉ cuối trong trường header đã chọn**.
- Với `on`, Nginx duyệt chuỗi và chọn **địa chỉ không được tin cuối cùng** tính từ phía phải, bỏ qua các hop được tin cậy phía sau nó.

Nói cách khác, `on` có ích khi `X-Forwarded-For` chứa nhiều proxy, nhưng **chỉ khi danh sách `set_real_ip_from` phản ánh đúng ranh giới tin cậy**.

### 5.1. Ví dụ một hop

```text
Client 198.51.100.42
    |
    v
LB 10.20.0.10
    |
    v
Nginx 10.20.0.20
```

Nginx nhận kết nối từ `10.20.0.10` và header:

```http
X-Forwarded-For: 198.51.100.42
```

Cấu hình:

```nginx
set_real_ip_from 10.20.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Sau khi xử lý hợp lệ, `$remote_addr` phản ánh `198.51.100.42`. Với chỉ một IP trong header, `off` và `on` thường cho cùng kết quả.

### 5.2. Ví dụ hai hop đáng tin

Xét luồng:

```text
Client: 198.51.100.42
    |
    v
Proxy A: 10.20.0.10
    |
    v
Proxy B: 10.20.0.11
    |
    v
Nginx
```

Peer TCP của Nginx là `10.20.0.11`. XFF:

```http
X-Forwarded-For: 198.51.100.42, 10.20.0.10
```

Cấu hình:

```nginx
set_real_ip_from 10.20.0.10;
set_real_ip_from 10.20.0.11;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Giải thích với `on`:

1. Nginx xác nhận peer `10.20.0.11` là nguồn được tin.
2. Đi từ **bên phải** XFF: `10.20.0.10` được tin nên bỏ qua.
3. Địa chỉ kế tiếp bên trái `198.51.100.42` **không** nằm trong danh sách được tin.
4. Nginx chọn `198.51.100.42` làm `$remote_addr`.

Nếu cùng chuỗi nhưng đặt `real_ip_recursive off;`, Nginx thường dùng **phần tử cuối `10.20.0.10`** làm IP thay thế. Khi đó IP log và các rule theo địa chỉ có thể vẫn gắn với một proxy, chưa phải client.

### 5.3. Bảng so sánh `off` và `on`

Giả sử peer Nginx luôn là `10.20.0.11`, địa chỉ được tin là `10.20.0.10` và `10.20.0.11`, nguồn là `X-Forwarded-For`:

| Header XFF do peer tin cậy gửi | `recursive off` | `recursive on` | Diễn giải |
|---|---|---|---|
| `198.51.100.42` | `198.51.100.42` | `198.51.100.42` | Chỉ một địa chỉ |
| `198.51.100.42, 10.20.0.10` | `10.20.0.10` | `198.51.100.42` | Bỏ qua proxy A khi recursive on |
| `198.51.100.42, 203.0.113.9` | `203.0.113.9` | `203.0.113.9` | Phần tử cuối không tin; dừng ở đó |
| `198.51.100.42, 10.20.0.10, 10.20.0.11` | `10.20.0.11` | `198.51.100.42` | Bỏ qua các proxy được tin ở cuối chuỗi |

Bảng chỉ có ý nghĩa khi peer và header đúng theo các giả định đã nêu. Nếu peer trực tiếp **không** thuộc danh sách `set_real_ip_from`, Nginx không nên chấp nhận header do peer đó khai báo để thay địa chỉ client.

**Không suy luận rằng `recursive on` luôn chọn phần tử đầu tiên của XFF.** Đó là **phần tử không đáng tin cuối cùng từ bên phải** sau chuỗi các hop tin cậy. Nếu một proxy không đáng tin đứng ngay bên phải một địa chỉ khác, Nginx không thể tin rằng địa chỉ nằm bên trái proxy đó do client thật cung cấp.

### 5.4. Rủi ro tin cậy sai một dải mạng

Cấu hình:

```nginx
set_real_ip_from 10.0.0.0/8;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

có thể quá rộng nếu mạng `10.0.0.0/8` còn chứa workload do nhiều bên kiểm soát. Một máy nằm trong vùng đó, khi có thể truy cập listener Nginx, có thể tự cung cấp địa chỉ giả.

Giải pháp là quản lý **CIDR hẹp, danh sách IP proxy thật và ràng buộc mạng**, không lấy toàn bộ private address space làm một trust zone không phân biệt.

## 6. Cấu hình HTTP realip tối thiểu và an toàn theo topology

Giả sử Nginx chỉ nhận HTTP từ một load balancer đáng tin `10.20.0.10`. Load balancer là thành phần duy nhất được phép gửi request vào cổng nội bộ `8080` của Nginx và cam kết tạo `X-Forwarded-For` đúng.

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # Chỉ trust peer LB thật sự có thể kết nối trực tiếp tới Nginx.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format client_trace
        '$remote_addr peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        '"$request" $status';

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/client-trace.log client_trace;

        location = /health {
            default_type text/plain;
            return 200 "OK\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;

            # XFF được chọn theo chính sách forwarding tin cậy;
            # xem mục 9 trước khi dùng trên nhiều hop.
            proxy_set_header X-Forwarded-For $remote_addr;

            proxy_pass http://app_backend;
        }
    }
}
```

Ví dụ giả định chính xác các điều kiện mạng đã mô tả; cổng `8080` **không được mở cho client tùy ý**. Các IP, hostname và đường dẫn log là mẫu minh họa. Nếu Nginx nằm trong container, Kubernetes hoặc sau một lớp NAT, **địa chỉ peer thực tế** có thể khác `10.20.0.10`. Phải quan sát và xác nhận trước khi điền `set_real_ip_from`.

Trong ví dụ, Nginx dùng địa chỉ đã khôi phục cho `X-Real-IP` và **chủ động tạo lại XFF một địa chỉ** khi gửi đến backend. Cách này có thể phù hợp khi backend chỉ cần IP client đã được Nginx xác minh; nếu cần giữ toàn bộ chuỗi proxy, thiết kế forwarding header phải được xác định riêng và tin cậy theo từng hop.

### 6.1. Cấu hình tại `http` hay từng `server`?

Các directive realip hợp lệ ở `http`, HTTP `server` và `location`. Khai báo ở `http` phù hợp khi **mọi virtual host dùng cùng topology và cùng proxy tin cậy**. Nếu các virtual host nhận request từ các load balancer khác nhau, có thể cần phạm vi hẹp hơn.

Tuy nhiên, cần xem cách kế thừa cấu hình theo cấp. Không nên suy rằng các dòng `set_real_ip_from` ở `location` sẽ tự động cộng dồn với toàn bộ dòng ở `http` trong mọi tình huống. Khi ghi đè ở cấp con, hãy kiểm tra danh sách tin cậy hiệu lực và test từng virtual host/route.

### 6.2. Không bật realip khi chưa có nguồn proxy đáng tin

Nếu Nginx là **edge server trực tiếp** nhận client Internet, `$remote_addr` thường đã là IP peer thật mà Nginx nhìn thấy. Khi đó cấu hình `set_real_ip_from` không cần thiết và có thể tạo rủi ro nếu vô tình trust IP của client.

Điều kiện tiên quyết để dùng realip là có một hop trung gian thực sự được kiểm soát và một kênh/đường mạng đủ đáng tin để truyền thông tin IP client.

## 7. Các biến quan sát: trước và sau khi khôi phục

### 7.1. `$remote_addr`

`$remote_addr` là địa chỉ client hiện tại theo cách Nginx xác định. Khi HTTP realip module chấp nhận thông tin từ peer được tin, biến này phản ánh **địa chỉ đã thay thế**.

Nhiều directive và biểu thức có thể dùng `$remote_addr` trực tiếp hoặc thông qua biến khác, ví dụ:

```nginx
access_log /var/log/nginx/access.log;
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
proxy_set_header X-Real-IP $remote_addr;
```

Cần hiểu `$binary_remote_addr` thường bám theo địa chỉ client hiện tại đã được Nginx xác định, nên realip ảnh hưởng đến việc gom key giới hạn theo IP. Tuy vậy, cần kiểm tra scope cấu hình và thứ tự các giai đoạn xử lý để không đánh đồng mọi module tùy chỉnh.

### 7.2. `$realip_remote_addr`

`$realip_remote_addr` giữ **địa chỉ gốc của peer trước khi HTTP realip thay thế**, hữu ích để biết request thật sự đi qua proxy nào.

Ví dụ log minh họa:

```text
198.51.100.42 peer=10.20.0.10 xff="198.51.100.42" "GET /api/items HTTP/1.1" 200
```

Dòng này có ý nghĩa:

- `$remote_addr`: `198.51.100.42` (địa chỉ đã khôi phục).
- `$realip_remote_addr`: `10.20.0.10` (peer TCP ban đầu).
- `$http_x_forwarded_for`: nội dung header XFF được gửi tới Nginx.

Nếu realip không thay địa chỉ, `$realip_remote_addr` có thể trống/chưa có giá trị tương ứng; đừng luôn coi nó là IP của load balancer cho mọi request. Các biến `$realip_remote_addr`/`$realip_remote_port` có sẵn trong những phiên bản hỗ trợ realip tương ứng.

### 7.3. `$http_x_forwarded_for` là dữ liệu header thô

`$http_x_forwarded_for` đọc nội dung XFF của HTTP request; **nó không tự là một địa chỉ đáng tin**. Nó có thể chứa nhiều phần tử, có thể bị client làm giả ở biên hoặc có định dạng không đúng.

Ví dụ:

```http
X-Forwarded-For: 203.0.113.77, 198.51.100.42, 10.20.0.10
```

Nếu chỉ quan sát header này rồi lấy IP bên trái nhất, bạn có nguy cơ tin địa chỉ `203.0.113.77` do client cố ý đưa vào. Logic trust boundary phải diễn ra trước khi dùng IP cho access control.

### 7.4. `$proxy_add_x_forwarded_for` không phải bước xác minh IP

Biến `$proxy_add_x_forwarded_for` tạo chuỗi XFF mới bằng cách **append `$remote_addr` vào header XFF hiện tại**, hoặc dùng `$remote_addr` nếu không có header. Khi realip đã cập nhật `$remote_addr`, biến này có thể chứa lại địa chỉ client sau khôi phục ở cuối chuỗi; nó không tự loại bỏ các IP bị làm giả.

Ví dụ với hop Nginx đứng sau load balancer:

```text
XFF nhận:                198.51.100.42
remote_addr sau realip: 198.51.100.42
XFF dùng proxy_add:      198.51.100.42, 198.51.100.42
```

Điều này không nhất thiết gây lỗi ngay, nhưng **không nên mặc định** `$proxy_add_x_forwarded_for` là chuỗi hop được chuẩn hóa hoặc sạch giả mạo. Backend cần biết hợp đồng forwarding của hệ thống. Nếu chỉ cần địa chỉ đã được xác minh:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
```

có thể là lựa chọn có chủ đích ở một ranh giới tin cậy. Nếu cần lưu toàn chuỗi hop, cần thiết kế và kiểm tra logic append ở từng proxy, đồng thời lưu ý việc ghi đè header đầu vào từ client ở lớp edge.

## 8. PROXY protocol: trường hợp không dùng header XFF

Có các load balancer chuyển metadata client bằng **PROXY protocol** ở đầu kết nối TCP, thay vì HTTP header. Khi đó cách cấu hình khác:

```nginx
http {
    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;

    server {
        listen 8080 proxy_protocol;
        server_name app.example.test;

        location / {
            return 200 "client=$remote_addr peer=$realip_remote_addr\n";
        }
    }
}
```

Yêu cầu:

1. Load balancer thực sự gửi PROXY protocol theo phiên bản mà Nginx hỗ trợ.
2. Listener có `listen ... proxy_protocol` để tiếp nhận định dạng kết nối.
3. `real_ip_header proxy_protocol;` lấy thông tin client từ metadata đã được parser nhận.
4. `set_real_ip_from` giới hạn peer nào được tin để áp dụng địa chỉ thay thế.
5. Firewall/network policy ngăn client tùy ý kết nối vào listener yêu cầu PROXY protocol.

**Không được** thêm `listen 8080 proxy_protocol;` nếu phía trước chỉ gửi HTTP/1.1 bình thường. Khi đó Nginx chờ phần mở đầu PROXY protocol và request có thể bị từ chối ngay. Ngược lại, nếu proxy thật sự gửi PROXY protocol nhưng Nginx không bật listener tương ứng, dữ liệu đầu kết nối sẽ không được xử lý như HTTP hợp lệ.

`real_ip_recursive` chủ yếu có ý nghĩa khi phân tích chuỗi XFF; không dùng nó như một công cụ “duyệt nhiều IP” trong PROXY protocol.

### 8.1. Phân biệt ba nguồn

| Nguồn | Lớp truyền | Ví dụ | Cấu hình liên quan |
|---|---|---|---|
| `X-Real-IP` | HTTP header | `X-Real-IP: 198.51.100.42` | `real_ip_header X-Real-IP;` |
| `X-Forwarded-For` | HTTP header | `X-Forwarded-For: 198.51.100.42, 10.20.0.10` | `real_ip_header X-Forwarded-For;` + recursive phù hợp |
| PROXY protocol | Metadata đầu TCP connection | PROXY v1/v2 từ LB | `listen ... proxy_protocol;` + `real_ip_header proxy_protocol;` |

Chọn đúng nguồn dựa trên **cách LB/ingress đang thực sự hoạt động**, không dựa trên mong muốn cấu hình của Nginx.

## 9. Forward địa chỉ đã xác minh tới backend

Sau khi Nginx khôi phục địa chỉ client, backend thường cần nhận IP đó cho logging, phát hiện bất thường hoặc chính sách ứng dụng.

Một mẫu rõ ràng:

```nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:9000;
}
```

Giải thích:

- `X-Real-IP` chuyển một địa chỉ client hiện tại tới backend.
- `X-Forwarded-For` ở ví dụ được **ghi lại thành một địa chỉ** đã qua realip nhằm tránh chuyển nguyên chuỗi chưa kiểm soát.
- `X-Forwarded-Proto` mô tả scheme mà **Nginx thấy ở kết nối vào Nginx**.

Nếu HTTPS được kết thúc ở một proxy trước Nginx, `$scheme` có thể là `http`, dù browser đang truy cập `https://...`. Khi đó cần một cơ chế chuyển thông tin scheme gốc đáng tin từ proxy phía trước; không dùng trực tiếp header `X-Forwarded-Proto` do client tùy ý gửi nếu chưa chuẩn hóa.

### 9.1. Đừng chuyển header thô thành “IP đã xác minh”

Tránh viết:

```nginx
# Không dùng làm nguồn IP tin cậy nếu header chưa được xác minh:
proxy_set_header X-Real-IP $http_x_forwarded_for;
```

XFF có thể là **danh sách**, không phải một IP, và có thể chứa phần client giả mạo. Backend nên nhận `$remote_addr` sau khi realip được cấu hình đúng, hoặc tự áp dụng mô hình tin cậy nhiều hop có kiểm tra đầy đủ.

### 9.2. Ảnh hưởng đến cân bằng tải và session

Nếu backend log địa chỉ proxy thay vì client, thống kê theo IP sẽ sai; nhưng sửa realip không làm thay đổi cơ chế session affinity hoặc tự động chia sẻ session giữa các backend trong `upstream`.

Với thuật toán phân phối hoặc giới hạn sử dụng IP làm key, thay đổi `$remote_addr` có thể làm cách gom request thay đổi rõ rệt. Ví dụ một hệ thống trước đây coi mọi request là từ một load balancer sẽ chuyển thành các nhóm IP khác nhau sau khi bật realip. Cần kiểm thử trước khi áp dụng giới hạn mới trên production.

### 9.3. WebSocket và gRPC

WebSocket bắt đầu từ một HTTP handshake; việc khôi phục IP client cho HTTP request ban đầu có thể giúp logging và kiểm soát truy cập trước khi upgrade. Realip không tự xử lý WebSocket frames hay thay các header `Upgrade`/`Connection`.

Với gRPC, phải phân biệt module `grpc_pass` và các metadata/protocol phù hợp. Không suy rằng `proxy_set_header` trong ví dụ HTTP proxy áp dụng y hệt cho gRPC. Nguyên tắc trust boundary cho IP client vẫn cần được thiết kế ở lớp nhận request phù hợp.

## 10. Bài lab: thấy sự khác nhau của `real_ip_recursive on/off`

Có thể mô phỏng proxy tin cậy trong một **instance thử nghiệm chỉ bind loopback**. Trong lab, chính máy cục bộ được cho phép giả lập XFF để quan sát thuật toán; **điều đó cố ý làm môi trường lab kém an toàn hơn production nếu mở cho client khác**.

### 10.1. Cấu hình độc lập cho lab

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    # Chỉ dùng trong lab trên loopback.
    set_real_ip_from 127.0.0.1;

    # Giả lập một hop proxy nội bộ trong chuỗi header.
    set_real_ip_from 10.20.0.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format realip_lab
        'client=$remote_addr peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        '"$request" $status';

    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        access_log /var/log/nginx/realip-lab.log realip_lab;

        location = /whoami {
            return 200
                "client=$remote_addr\n"
                "peer=$realip_remote_addr\n"
                "xff=$http_x_forwarded_for\n";
        }

        location / {
            return 404;
        }
    }
}
```

Đây là **một file cấu hình hoàn chỉnh**, không phải fragment để đưa vào `http` của Nginx khác. Thư mục log và quyền ghi phải tồn tại/phù hợp; nếu môi trường lab không có `/var/log/nginx`, thay bằng đường dẫn log hợp lệ do bạn kiểm soát. Cổng 18080 phải chưa bị process khác chiếm.

Giả sử lưu file ở `/opt/lab/nginx-realip.conf`:

```bash
nginx -t -c /opt/lab/nginx-realip.conf
```

`nginx -t` chỉ kiểm tra, **không khởi chạy instance**. Để thử `curl`, phải nạp cấu hình vào một instance thử nghiệm đã quản lý tách biệt, tránh xung đột prefix/PID/log/cổng với Nginx đang vận hành.

### 10.2. Gửi các chuỗi XFF

Khi Nginx lab đã thực sự lắng nghe:

```bash
# Một địa chỉ client.
curl -i -H 'X-Forwarded-For: 198.51.100.42' \
  http://127.0.0.1:18080/whoami

# Client giả lập và một proxy được tin trong chuỗi.
curl -i -H 'X-Forwarded-For: 198.51.100.42, 10.20.0.10' \
  http://127.0.0.1:18080/whoami

# Có một địa chỉ không được tin đứng bên phải.
curl -i -H 'X-Forwarded-For: 198.51.100.42, 203.0.113.9' \
  http://127.0.0.1:18080/whoami
```

Với `real_ip_recursive on`:

| Header XFF | `client` dự kiến trong response | `peer` dự kiến |
|---|---|---|
| `198.51.100.42` | `198.51.100.42` | `127.0.0.1` |
| `198.51.100.42, 10.20.0.10` | `198.51.100.42` | `127.0.0.1` |
| `198.51.100.42, 203.0.113.9` | `203.0.113.9` | `127.0.0.1` |

Trong lab, vì peer `127.0.0.1` được tin nên header do `curl` tạo được phép quyết định `client`. Điều này **chỉ nhằm minh họa cách hoạt động**, không chứng minh giá trị được gửi là người dùng thật.

### 10.3. Chuyển sang `off` để so sánh

Sửa:

```nginx
real_ip_recursive off;
```

Kiểm tra `nginx -t`, nạp lại đúng instance lab và thử lại request thứ hai:

```bash
curl -i -H 'X-Forwarded-For: 198.51.100.42, 10.20.0.10' \
  http://127.0.0.1:18080/whoami
```

Với `off`, `client` thường chuyển thành `10.20.0.10` (địa chỉ cuối trong header) thay vì `198.51.100.42`.

Cần đặt lại `on` nếu thiết kế triển khai thật của bạn dựa trên việc bỏ qua chuỗi proxy tin cậy. Tuy nhiên, không chọn `on` chỉ để tạo một con số trông giống client: phải kiểm tra danh sách peer đáng tin và chuẩn tạo header.

### 10.4. Thử chống giả mạo tại ranh giới

Trong production, thử gửi request trực tiếp đến Nginx **từ một peer không nằm trong `set_real_ip_from`** (chỉ khi hệ thống cho phép test an toàn và không ảnh hưởng dịch vụ):

```bash
curl -i -H 'X-Forwarded-For: 203.0.113.77' \
  http://<dia-chi-nginx-co-the-truy-cap>:8080/whoami
```

Đây chỉ là **mẫu thao tác**, thay `<dia-chi-nginx-co-the-truy-cap>` bằng địa chỉ thật; endpoint `/whoami` cũng chỉ nên tồn tại trong lab có kiểm soát.

Kỳ vọng: peer không được tin **không thể tùy ý thay `$remote_addr`** chỉ bằng XFF. Nếu thử nghiệm cho thấy ngược lại, cần xem lại `set_real_ip_from`, các proxy/NAT trung gian và cấu hình ingress.

## 11. Kiểm soát truy cập và giới hạn theo IP sau realip

### 11.1. `allow` và `deny`

Ví dụ muốn chỉ cho một địa chỉ quản trị cụ thể gọi các endpoint `/admin/` được proxy đến ứng dụng:

```nginx
location /admin/ {
    allow 198.51.100.42;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
```

Địa chỉ trên chỉ minh họa. Nếu Nginx đứng sau LB, phải bảo đảm **realip đã được đặt đúng ở cấp HTTP phù hợp** trước khi sử dụng IP cho truy cập. Trong mô hình này, rule của access module được xét theo luồng truy cập trước khi handler proxy tạo nội dung; backend vẫn phải xác thực/ủy quyền phù hợp. Không dựa duy nhất vào IP cho chức năng quản trị quan trọng.

**Bẫy cần tránh:** `return` thuộc pha rewrite và có thể kết thúc request **trước** khi Nginx chạy kiểm tra của access module. Do đó, không thể chứng minh một endpoint đã được bảo vệ bằng cách viết `allow`/`deny` cùng `return 200` trong location rồi chỉ nhìn thấy response 200. Hãy kiểm thử cả client được phép lẫn client bị từ chối trên đúng content handler vận hành thực tế.

### 11.2. `limit_req_zone` và `$binary_remote_addr`

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Khi realip chưa bật đúng, có thể **mọi client đều bị tính vào cùng key của load balancer**, dẫn đến chặn nhầm. Khi realip đúng, key phản ánh địa chỉ client đã khôi phục, giúp giới hạn có ý nghĩa hơn. Tuy vậy, NAT khiến nhiều người dùng chia sẻ một public IP; việc phân nhóm theo IP vẫn có thể gây false positive.

Không bật rate limit khắt khe khi chưa thử topology, IPv4/IPv6, tải thật và các trường hợp người dùng chung NAT.

### 11.3. Logging cho quan sát và kiểm toán

Một định dạng log nên cho biết cả IP đã khôi phục và IP peer đã gửi request:

```nginx
http {
    log_format upstream_trace
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        'host="$host" request="$request" '
        'status=$status upstream="$upstream_addr"';

    access_log /var/log/nginx/upstream-trace.log upstream_trace;
}
```

`$http_x_forwarded_for` có thể chứa dữ liệu user-controlled; khi log dài hạn, cần cân nhắc việc ghi địa chỉ cá nhân, quy định lưu giữ và thông tin nhạy cảm. Nên dùng chế độ logging chi tiết có kiểm soát khi điều tra sự cố, không sao chép nguyên chuỗi bất kỳ vào hệ thống phân tích bảo mật rồi coi mọi giá trị là đã xác minh.

## 12. Tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân cần xem | Hướng kiểm tra |
|---|---|---|
| Access log chỉ thấy IP load balancer | Chưa bật realip, trust sai peer, header thiếu hoặc sai nguồn | `nginx -V`, log peer, header thực tế |
| `$remote_addr` là một proxy ở giữa, chưa phải client | `real_ip_recursive off` hoặc danh sách trusted hop thiếu | Đọc XFF từ phải sang trái, đối chiếu `set_real_ip_from` |
| `$remote_addr` đổi theo header client tự tạo | Trusted CIDR quá rộng hoặc đường truy cập trực tiếp không bị chặn | Test spoofing từ peer không tin, kiểm tra firewall |
| Nginx báo `unknown directive "real_ip_header"` | Module realip không có hoặc sai binary | `nginx -V` và đường executable đang chạy |
| `X-Real-IP` đúng nhưng không khôi phục được | `real_ip_header` đang chọn XFF hoặc peer chưa được tin | Kiểm tra directive và đúng peer TCP |
| XFF có nhiều IP nhưng Nginx chọn giá trị lạ | Proxy ghi/append sai, recursive xử lý khác giả định | Xem toàn chuỗi và trust set |
| `$realip_remote_addr` trống | Không có thay thế realip trong request đó hoặc biến không khả dụng | Kiểm tra phiên bản/module và peer |
| Backend thấy XFF bị lặp IP | Dùng `$proxy_add_x_forwarded_for` sau khi realip đã thay `$remote_addr` | Đối chiếu XFF tại từng hop |
| `limit_req` bất ngờ gây nhiều 429 | Key trước/sau realip khác, NAT chung IP hoặc rate chưa phù hợp | Log `$remote_addr` và key/rate |
| `allow`/`deny` hoạt động không như mong muốn | Realip sai hoặc content handler/phases làm policy không chạy | Test route thực tế, auth và access module |
| Nginx không nhận HTTP sau bật `proxy_protocol` | Listener chờ PROXY protocol nhưng LB gửi HTTP thường | Đối chiếu hai đầu của kết nối |
| Một client IPv6 bị xử lý sai | Thiếu IPv6 trusted peer hoặc địa chỉ khác với topology | Log socket peer, đối chiếu IPv6 CIDR |
| Client IP đúng nhưng log HTTPS thành HTTP | TLS termination ở proxy trước Nginx | Kiểm tra `$scheme` và forwarding protocol tin cậy |

### 12.1. Realip không tự khắc phục kết nối backend

Nếu Nginx đã nhận HTTP request và trả 502/504, cần tiếp tục kiểm tra `proxy_pass`, DNS, cổng backend, timeout, TLS đến upstream và response backend. Khôi phục IP client chỉ làm rõ địa chỉ nguồn/telemetry và có thể thay đổi key chính sách; nó không sửa một backend bị tắt.

### 12.2. Thấy XFF không đồng nghĩa realip đã hoạt động

Một response có thể được tạo ra trong hệ thống mà request có XFF đúng, nhưng `$remote_addr` vẫn là load balancer vì:

- Peer không khớp `set_real_ip_from`.
- Header đang được chọn là `X-Real-IP` chứ không phải `X-Forwarded-For`.
- Một ingress đã ghi tên header khác hoặc gỡ header.
- Request đi tới một instance Nginx khác với instance đã sửa.
- Một cấp `server`/`location` ghi đè cấu hình realip ở cấp cha.

Để xác nhận, log cùng lúc `$remote_addr`, `$realip_remote_addr` và header thô trong môi trường kiểm soát.

## 13. Các nguyên tắc về an toàn và privacy

Khôi phục IP có thể ảnh hưởng đến quyết định bảo mật, nên cần giữ ranh giới rõ:

1. **Tin peer chứ không tin header đơn thuần.** Không chấp nhận địa chỉ từ một client bất kỳ có thể tạo XFF.
2. **Giới hạn mạng được tin.** Dùng IP/CIDR hẹp của các proxy thực tế; bảo vệ listener ở network/firewall.
3. **Chuẩn hóa ở rìa.** Edge proxy phải xử lý các header IP mà client tự cung cấp; proxy nội bộ append theo hợp đồng rõ ràng.
4. **Không trộn lẫn nguồn.** PROXY protocol, XFF, X-Real-IP và RFC Forwarded khác nhau về nguồn và cú pháp.
5. **Hiểu recursive.** `on` không đồng nghĩa luôn lấy địa chỉ đầu tiên; chọn địa chỉ không tin cuối cùng từ phải sang trái.
6. **Đừng tin IP như danh tính người dùng.** Nhiều người dùng có thể chia sẻ NAT/VPN, IP có thể thay đổi; quyền truy cập quan trọng cần auth.
7. **Bảo vệ logs.** IP và XFF có thể là dữ liệu cá nhân; đặt chính sách lưu trữ/truy cập phù hợp.
8. **Kiểm thử request bất thường.** Thử header giả, header thiếu, chuỗi nhiều hop và các biến thể IPv4/IPv6.
9. **Theo dõi thay đổi topology.** Khi thay CDN/LB, pool IP, network namespace hoặc ingress, phải rà soát lại `set_real_ip_from`.
10. **Không coi `nginx -t` là kiểm tra an ninh đầy đủ.** Nó xác nhận cú pháp, không chứng minh header upstream được tạo đúng hay trust boundary an toàn.

## 14. Bài tập vận dụng

### Bài 1. Xác định IP nào là peer và client

Hệ thống:

```text
Client: 198.51.100.77
  → CDN: 10.30.0.5
  → LB: 10.30.0.6
  → Nginx
```

XFF đến Nginx:

```http
X-Forwarded-For: 198.51.100.77, 10.30.0.5
```

Hỏi: peer TCP và IP client muốn khôi phục là gì?

**Đáp án:** Peer TCP là `10.30.0.6`; IP client theo chuỗi proxy là `198.51.100.77`, **nếu** CDN/LB và XFF được quản lý tin cậy. Với `set_real_ip_from` cho `10.30.0.5` và `10.30.0.6` cùng `real_ip_recursive on`, Nginx có thể chọn `198.51.100.77`.

### Bài 2. So sánh `on` và `off`

Peer được tin: `10.20.0.11`. XFF là `198.51.100.42, 10.20.0.10`. Cả hai proxy `10.20.0.10` và `10.20.0.11` đều được tin.

**Đáp án:** `real_ip_recursive off` chọn phần tử cuối `10.20.0.10`; `on` bỏ qua proxy đó và chọn `198.51.100.42`.

### Bài 3. Địa chỉ cuối không đáng tin

XFF: `198.51.100.42, 203.0.113.9`; peer TCP Nginx được tin; `203.0.113.9` không nằm trong danh sách trusted proxies.

**Đáp án:** Với `real_ip_recursive on`, kết quả sẽ là `203.0.113.9`, **không phải** mặc định `198.51.100.42`. Phần dữ liệu ở bên trái một hop chưa được tin không thể tự được nâng thành nguồn đáng tin.

### Bài 4. Vì sao `0.0.0.0/0` nguy hiểm?

```nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
```

**Đáp án:** Mọi peer IPv4 được tin. Nếu client kết nối trực tiếp, nó có thể gửi địa chỉ XFF bất kỳ khiến IP được khôi phục sai, tác động đến log và chính sách theo IP.

### Bài 5. PROXY protocol bị lỗi

Nginx dùng:

```nginx
listen 8080 proxy_protocol;
real_ip_header proxy_protocol;
```

Nhưng load balancer chỉ gửi HTTP thường. Vấn đề?

**Đáp án:** Hai đầu không thống nhất protocol tại đầu kết nối TCP. Nginx chờ bản tin PROXY protocol, nên request HTTP thường có thể không được chấp nhận. Phải bật PROXY protocol ở load balancer và kiểm soát peer, hoặc bỏ cấu hình PROXY protocol và dùng header HTTP theo đúng topology.

### Bài 6. Backend nhận XFF bị trùng

Request đến Nginx với:

```http
X-Forwarded-For: 198.51.100.42
```

Sau realip, `$remote_addr` là `198.51.100.42`. Nếu dùng:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

backend có thể thấy gì?

**Đáp án:** Có thể thấy `198.51.100.42, 198.51.100.42` vì biến nối giá trị `$remote_addr` vào header hiện có. Cần thiết kế hợp đồng forwarding header rõ ràng thay vì coi biến này là bước loại giả mạo.

### Bài 7. Rate limit bị chặn hàng loạt

Trước realip, toàn bộ request đi qua LB có `$remote_addr=10.20.0.10`. Người dùng báo nhiều lỗi 429.

**Đáp án:** Nếu `limit_req_zone` dùng `$binary_remote_addr`, mọi request có thể cùng dùng một key LB và chia sẻ hạn mức. Khôi phục IP client từ nguồn đáng tin giúp tách key hơn, nhưng người dùng cùng NAT vẫn có thể dùng chung IP và cần điều chỉnh chính sách.

### Bài 8. Chọn nguồn XFF hay X-Real-IP

Một ingress được kiểm soát đã **ghi đè `X-Real-IP`** bằng IP peer client mà nó quan sát, còn `X-Forwarded-For` có thể chứa chuỗi từ các hop khác.

**Đáp án:** Chọn nguồn dựa trên hợp đồng ingress và ranh giới mạng. Nếu chỉ cần giá trị do ingress cam kết, `real_ip_header X-Real-IP` có thể đơn giản hơn. Nếu cần phân tích nhiều hop, dùng XFF và trusted chain/recursive phù hợp. Không mặc định cả hai header có cùng mức tin cậy.

## 15. Checklist triển khai production

Trước khi thay đổi realip trong một hệ thống Nginx đang phục vụ ứng dụng, hãy xác minh lần lượt:

- [ ] Đã vẽ đường đi **client → CDN/WAF/LB → Nginx → backend**.
- [ ] Biết **peer TCP thực tế** của Nginx tại từng môi trường/container/node.
- [ ] Chỉ khai báo IP/CIDR thuộc **trusted reverse proxies**, không dùng mạng quá rộng theo thói quen.
- [ ] Biết upstream tạo `X-Real-IP`, `X-Forwarded-For` hay PROXY protocol; không trộn chúng tùy tiện.
- [ ] Nếu dùng XFF nhiều hop, đã kiểm chứng chuỗi đúng, có quy tắc append/overwrite tại edge.
- [ ] `real_ip_recursive` được chọn theo số hop và danh sách trusted proxies.
- [ ] Nginx không cho client tùy ý truy cập listener tin PROXY protocol hoặc header từ proxy.
- [ ] Đã thử request từ peer **không tin** mang XFF giả, xác nhận không thay địa chỉ.
- [ ] Đã log và đối chiếu `$remote_addr`, `$realip_remote_addr` và XFF ở môi trường an toàn.
- [ ] `allow`/`deny`, `limit_req`, `limit_conn`, WAF và policy IP đã được kiểm thử sau thay đổi.
- [ ] Header gửi backend không chứa dữ liệu giả mạo ngoài hợp đồng tin cậy đã chọn.
- [ ] Có kế hoạch cập nhật trusted IP khi nhà cung cấp CDN/LB thay dải địa chỉ.
- [ ] Đã chạy `nginx -t`, xác nhận đúng instance, thử đường đi HTTP/HTTPS thật và giám sát sau reload.

## 16. Tóm tắt

Ba directive realip giải quyết ba phần của một bài toán duy nhất:

- `set_real_ip_from` trả lời **“tin proxy nào?”**.
- `real_ip_header` trả lời **“lấy địa chỉ từ trường thông tin nào?”**.
- `real_ip_recursive` trả lời **“nếu có chuỗi nhiều proxy, chọn địa chỉ nào?”**.

Khi được cấu hình đúng với topology, `$remote_addr` phản ánh địa chỉ client đã khôi phục, còn `$realip_remote_addr` giúp quan sát peer ban đầu. Điều này cải thiện logging, phân tích lỗi, kiểm soát truy cập và giới hạn theo IP trong reverse proxy. Nhưng **độ tin cậy không bắt nguồn từ tên header**: nó đến từ kiểm soát các hop proxy, mạng, cách tạo header và kiểm thử chống giả mạo.

## Tài liệu tham khảo

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [NGINX — PROXY protocol](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
