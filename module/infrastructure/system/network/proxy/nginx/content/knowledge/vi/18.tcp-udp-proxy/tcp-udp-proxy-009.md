# Nhận và gửi PROXY protocol trong chuỗi proxy TCP

## 1. Vì sao backend chỉ nhìn thấy địa chỉ của proxy?

Một ứng dụng TCP có thể nhận kết nối qua nhiều lớp load balancer và reverse proxy:

~~~mermaid
flowchart LR
    C["TCP client\n198.51.100.25"] --> LB["Load balancer\nL4"]
    LB --> N["Nginx stream\nTCP proxy"]
    N --> A["TCP backend\nỨng dụng"]
~~~

Khi load balancer kết thúc kết nối TCP từ client và mở một kết nối TCP mới tới Nginx, Nginx nhìn thấy địa chỉ peer trực tiếp là **load balancer**. Khi Nginx mở kết nối TCP thứ hai tới backend, backend lại nhìn thấy địa chỉ peer trực tiếp là **Nginx**.

Nếu ứng dụng cần địa chỉ client ban đầu để ghi log, kiểm soát truy cập, áp dụng quota theo IP hoặc điều tra sự cố, địa chỉ socket mà backend tự nhận được không đủ.

**PROXY protocol** giải quyết việc truyền thông tin đầu cuối của kết nối qua các lớp proxy. Proxy gửi một header chứa thông tin kết nối ở đầu luồng TCP; proxy hoặc server nhận đọc header đó trước khi xử lý dữ liệu ứng dụng.

Trong Nginx Stream, có hai thao tác độc lập:

- **Nhận PROXY protocol:** thêm tham số **proxy_protocol** vào directive **listen**. Nginx đọc header do load balancer/proxy phía trước gửi.
- **Gửi PROXY protocol:** dùng directive **proxy_protocol on;** hoặc **proxy_protocol v2;** trong **stream** server. Nginx thêm header vào kết nối đi tới upstream.

Hai thao tác này phải được cấu hình theo đúng hợp đồng giữa từng cặp sender/receiver. Một listener đang chờ PROXY protocol sẽ không hoạt động như listener TCP thông thường cho client gửi payload thuần.

Bài học thuộc chương **Proxy TCP/UDP** của mô-đun **NETWORK_PROXY_NGINX**. Nội dung tập trung vào chuỗi proxy TCP, cách Nginx làm TCP proxy ở **stream**, giữ thông tin client qua nhiều hop, tương thích phiên bản, trust boundary và chẩn đoán lỗi giao thức.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP proxy làm thay đổi địa chỉ peer mà backend nhìn thấy.
2. Mô tả vị trí PROXY protocol header trong luồng TCP và dữ liệu mà header mang theo.
3. Phân biệt định dạng PROXY protocol v1 và v2.
4. Cấu hình Nginx Stream nhận PROXY protocol bằng **listen ... proxy_protocol**.
5. Cấu hình Nginx Stream gửi PROXY protocol tới upstream bằng **proxy_protocol on** hoặc **proxy_protocol v2**.
6. Phân biệt **$remote_addr**, **$proxy_protocol_addr**, **$realip_remote_addr** và tác dụng của Stream RealIP module.
7. Giữ địa chỉ client gốc qua nhiều hop mà không nhầm metadata với source IP thực ở tầng mạng.
8. Xây dựng trust boundary để ngăn client không tin cậy giả mạo địa chỉ trong header.
9. Kiểm tra tương thích v1/v2 giữa load balancer, Nginx và backend.
10. Thực hành một chuỗi TCP proxy có backend đọc PROXY header và đối chiếu log.

## 2. PROXY protocol là gì?

PROXY protocol là một metadata preamble do proxy gửi ở **đầu mỗi kết nối**. Header mô tả các endpoint của kết nối mà proxy đang chuyển tiếp, ví dụ:

- Địa chỉ IP nguồn mà client ban đầu sử dụng.
- Địa chỉ IP đích mà client muốn kết nối tới.
- Cổng nguồn và cổng đích.
- Address family và loại transport, chẳng hạn IPv4/TCP hoặc IPv6/TCP.
- Một số metadata mở rộng dạng TLV trong phiên bản 2.

Ví dụ header v1:

~~~text
PROXY TCP4 198.51.100.25 203.0.113.10 53124 443\r\n
~~~

Header trên có thể được đọc như sau:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Protocol marker | PROXY | Dấu nhận diện định dạng v1. |
| Protocol/family | TCP4 | TCP trên IPv4. |
| Source address | 198.51.100.25 | Địa chỉ client được proxy thông báo. |
| Destination address | 203.0.113.10 | Địa chỉ đích mà client kết nối tới. |
| Source port | 53124 | Cổng nguồn của client. |
| Destination port | 443 | Cổng đích của kết nối. |
| Kết thúc dòng | CRLF | Hai byte carriage return và line feed. |

Sau header, dữ liệu ứng dụng bắt đầu ngay. Nếu luồng tiếp theo là TLS passthrough, byte đầu tiên sau header là TLS ClientHello. Nếu luồng là giao thức TCP riêng, byte tiếp theo là dữ liệu của giao thức đó.

~~~text
Một TCP connection từ proxy tới receiver
┌──────────────────────────────────────────────────────┐
│ PROXY protocol header                                │
├──────────────────────────────────────────────────────┤
│ Native application bytes                             │
│                                                      │
│ HTTP / TLS / database protocol / custom TCP protocol │
└──────────────────────────────────────────────────────┘
~~~

PROXY protocol không thay đổi gói TCP/IP trên mạng thành gói có source IP của client gốc. Kết nối TCP thực tế vẫn được thiết lập giữa hai proxy hoặc giữa proxy và backend. Header chỉ **thông báo metadata kết nối** để receiver có thể sử dụng địa chỉ được quảng bá.

Điều này khác với transparent proxy, nơi proxy cố làm cho kết nối đi ra có source IP của client ở tầng mạng và cần định tuyến trả về tương ứng. PROXY protocol cho phép đường trả về vẫn đi qua proxy bình thường.

## 3. PROXY protocol nằm ở đâu trong luồng TCP?

Một sender PROXY protocol phải gửi header ngay sau khi kết nối TCP được thiết lập, trước payload của giao thức ứng dụng. Receiver phải đọc đủ header hợp lệ trước khi chuyển dữ liệu tiếp theo cho ứng dụng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy sender
    participant R as PROXY-aware receiver
    participant A as Application
    C->>P: Mở TCP và gửi payload
    P->>R: Mở TCP tới receiver
    P->>R: PROXY header
    Note over R: Parse header, lấy địa chỉ nguồn/đích
    P->>R: Native application bytes
    R->>A: Chuyển payload sau header
    A-->>R: Application response
    R-->>P: Response bytes
    P-->>C: Response bytes
~~~

Các đặc điểm quan trọng:

- Header được gửi một lần ở đầu kết nối TCP, không phải trước từng packet hoặc từng message ứng dụng.
- Receiver không được coi header là payload HTTP, TLS, SSH hay database.
- PROXY protocol không có bước thương lượng phiên bản trên kết nối. Hai đầu phải biết định dạng nào được phép gửi/nhận.
- TCP là byte stream, nên receiver phải xử lý việc header có thể đến qua nhiều lần đọc; không được giả định một lần đọc luôn nhận toàn bộ header.
- PROXY protocol không yêu cầu receiver phản hồi riêng cho header. Sau khi gửi header, sender tiếp tục gửi dữ liệu ứng dụng.

### Không phải header HTTP

PROXY protocol không phải X-Forwarded-For, Forwarded, X-Real-IP hay một HTTP request header.

| Đặc điểm | PROXY protocol | X-Forwarded-For |
| --- | --- | --- |
| Lớp sử dụng | Thông tin kết nối trước payload TCP | HTTP header trong request |
| Thời điểm gửi | Đầu mỗi kết nối | Trong từng HTTP request |
| Có dùng cho raw TCP/TLS passthrough? | Có, nếu cả hai đầu hỗ trợ | Không, vì chưa có HTTP request để mang header |
| Có mô tả port và địa chỉ đích? | Có | Thường chỉ mô tả chuỗi địa chỉ client/proxy theo quy ước HTTP |
| Có thể dùng với HTTP/2 multiplexing? | Không dùng để mô tả từng request trên một kết nối multiplexed | Có thể mang thông tin theo từng HTTP request/stream |

Một kết nối HTTP/2 có thể chứa nhiều request/stream từ các client logic khác nhau. PROXY protocol chỉ mô tả endpoint của **kết nối TCP**, không thay thế metadata theo từng HTTP request.

## 4. Hai định dạng: v1 và v2

### 4.1. PROXY protocol v1: dòng ASCII dễ quan sát

v1 dùng một dòng ASCII bắt đầu bằng từ PROXY, theo sau là loại transport/family, địa chỉ nguồn/đích và port.

Ví dụ TCP IPv4:

~~~text
PROXY TCP4 198.51.100.25 203.0.113.10 53124 443\r\n
~~~

Ví dụ TCP IPv6:

~~~text
PROXY TCP6 2001:db8:1::25 2001:db8:2::10 53124 443\r\n
~~~

Ví dụ không có thông tin địa chỉ có thể sử dụng:

~~~text
PROXY UNKNOWN\r\n
~~~

v1 dễ đọc khi capture hoặc debug vì header là văn bản. v1 chỉ mô tả TCP IPv4 (TCP4), TCP IPv6 (TCP6) hoặc trạng thái UNKNOWN; không có cấu trúc TLV mở rộng như v2.

### 4.2. PROXY protocol v2: header nhị phân

v2 dùng định dạng nhị phân. Header bắt đầu bằng signature 12 byte:

~~~text
0D 0A 0D 0A 00 0D 0A 51 55 49 54 0A
~~~

Sau signature có các trường:

| Trường | Kích thước | Vai trò |
| --- | ---: | --- |
| Signature | 12 byte | Nhận diện PROXY protocol v2. |
| VER/CMD | 1 byte | Phiên bản và command. |
| FAM/PROTO | 1 byte | Address family và transport protocol. |
| Length | 2 byte | Độ dài phần còn lại của header. |
| Address block | Thay đổi | Source/destination address và port theo family. |
| TLV extensions | Tùy chọn | Metadata mở rộng dạng Type-Length-Value. |

Ví dụ giá trị thường gặp:

- 0x21: version 2 và command PROXY.
- 0x11: IPv4 và transport STREAM (TCP).
- 0x21 ở trường FAM/PROTO: IPv6 và transport STREAM (TCP).
- 0x00 ở command: LOCAL, receiver sử dụng endpoint của kết nối thực và bỏ qua thông tin địa chỉ được mô tả trong header theo quy tắc giao thức.

Không nhầm byte 0x21 ở trường VER/CMD với byte 0x21 ở trường FAM/PROTO: ý nghĩa của một byte phụ thuộc vị trí trường trong header.

### 4.3. TLV trong v2

v2 có thể chứa các extension TLV. Mỗi TLV có type, length và value. Một số loại thông tin có thể được truyền gồm:

- ALPN: giao thức tầng trên đã thương lượng.
- Authority: hostname liên quan tới kết nối.
- Unique ID: định danh kết nối.
- SSL: metadata TLS do proxy phía trước cung cấp, có thể chứa phiên bản TLS, cipher, thông tin certificate hoặc kết quả xác minh.
- Metadata riêng của một số nền tảng/cloud.

TLV là **metadata do sender quảng bá**. Receiver phải tin cậy sender trước khi dùng thông tin này cho quyết định bảo mật. Ví dụ, SSL TLV không tự chứng minh Nginx đã trực tiếp xác minh certificate của client; nó chỉ là thông tin mà proxy trước đó gửi.

Nginx có thể đọc một số TLV thông qua biến **$proxy_protocol_tlv_*** trong các phiên bản hỗ trợ. Không giả định mọi TLV đều được Nginx hiểu hoặc mọi TLV đầu vào sẽ tự động được giữ nguyên khi Nginx tạo một header mới gửi tới upstream.

### 4.4. So sánh v1 và v2

| Tiêu chí | v1 | v2 |
| --- | --- | --- |
| Định dạng | ASCII text | Binary |
| Debug bằng mắt | Dễ | Cần parser/hex dump |
| TCP IPv4/IPv6 | Có | Có |
| UDP metadata | Không có biểu diễn TCP/UDP riêng trong v1 | Có family/protocol cho datagram |
| TLV | Không | Có |
| Độ dài header | Dòng văn bản giới hạn theo định dạng | Có length field và TLV |
| Nginx nhận | Stream listen proxy_protocol | Từ Nginx 1.13.11 |
| Nginx gửi | proxy_protocol on | proxy_protocol v2 từ Nginx 1.31.4 |

**Định dạng nhận và định dạng gửi là hai khả năng khác nhau.** Một Nginx có thể đọc v2 từ load balancer nhưng chỉ phát v1 tới upstream nếu dùng **proxy_protocol on;**.

## 5. Hai directive Nginx có tên gần giống nhưng làm hai việc khác nhau

Đây là điểm cấu hình quan trọng nhất.

### 5.1. Nhận header: tham số của listen

~~~nginx
stream {
    server {
        listen 9000 proxy_protocol;
        proxy_pass tcp_backend;
    }
}
~~~

**listen 9000 proxy_protocol;** yêu cầu Nginx đọc PROXY protocol từ peer trực tiếp khi nhận kết nối vào cổng 9000.

- Header được parse trước khi Nginx xử lý payload TCP.
- Các biến **$proxy_protocol_addr** và **$proxy_protocol_port** có thể được sử dụng.
- Cổng này được thiết kế cho sender biết gửi PROXY protocol.
- Client TCP thuần không gửi header sẽ không được xử lý như một client TCP thông thường.

Tham số proxy_protocol trên listen xuất hiện trong Stream từ Nginx 1.11.4. Hỗ trợ nhận phiên bản 2 có từ Nginx 1.13.11.

### 5.2. Gửi header: directive trong stream proxy module

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

**proxy_protocol on;** yêu cầu Nginx thêm PROXY protocol header vào kết nối đi tới upstream.

Nó không tự bật nhận header trên listener. Nếu Nginx cần nhận từ load balancer và gửi tiếp tới backend, phải cấu hình cả hai:

~~~nginx
stream {
    server {
        listen 9000 proxy_protocol;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

Trong ví dụ này, listener nhận metadata đầu vào và Nginx tạo PROXY header trên kết nối upstream mới. Backend phải được cấu hình để đọc đúng phiên bản header mà Nginx gửi.

### 5.3. Nginx gửi v1 hay v2?

Directive gửi có cú pháp:

~~~nginx
proxy_protocol on;
~~~

**on** phát PROXY protocol v1 dạng văn bản.

Từ Nginx **1.31.4**, có thể yêu cầu phát v2:

~~~nginx
proxy_protocol v2;
~~~

Bảng tương thích:

| Phiên bản Nginx | Nhận v1 | Nhận v2 | Gửi v1 | Gửi v2 |
| --- | --- | --- | --- | --- |
| 1.9.2 đến trước 1.11.4 | Không | Không | Có | Không |
| 1.11.4 đến trước 1.13.11 | Có | Không | Có | Không |
| 1.13.11 đến trước 1.31.4 | Có | Có | Có | Không |
| 1.31.4 trở lên | Có | Có | Có | Có, dùng proxy_protocol v2 |

Bảng chỉ mô tả các mốc tính năng của Nginx Stream liên quan đến bài học: directive gửi PROXY protocol có từ 1.9.2, còn tham số nhận trên Stream listener có từ 1.11.4. Hãy kiểm tra đúng binary đang chạy bằng **nginx -v** và **nginx -V**; các bản vendor có thể backport tính năng hoặc đóng gói module theo cách riêng. Trước Nginx 1.9.2, Stream proxy protocol sender chưa có.

**Không viết proxy_protocol v2; trên Nginx cũ rồi mong nó tự fallback sang v1.** Nếu phiên bản không hỗ trợ cú pháp này, **nginx -t** sẽ báo lỗi cấu hình.

## 6. Nginx cần những module nào?

Nginx Stream module cung cấp TCP proxy:

- Module **ngx_stream_core_module** và **ngx_stream_proxy_module** cần có trong build.
- Nginx Open Source không bật Stream module mặc định ở mọi gói; build source có thể cần **--with-stream**.
- **ngx_stream_realip_module** dùng để thay địa chỉ client nội bộ bằng địa chỉ từ PROXY header sau khi kiểm tra peer gửi có nằm trong trust list hay không.
- Stream RealIP module không được build mặc định trong Nginx Open Source; build source cần **--with-stream_realip_module**.

Kiểm tra:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Tìm các tùy chọn build:

~~~text
--with-stream
--with-stream_realip_module
~~~

Một số bản Nginx dùng dynamic modules. Khi đó cần kiểm tra module đã được cài và load trong cấu hình hiệu lực. Nếu **nginx -t** báo unknown directive "stream" hoặc unknown directive "set_real_ip_from" trong context Stream, hãy xác minh module/build trước khi sửa cú pháp.

## 7. Địa chỉ client: remote_addr và proxy_protocol_addr

Khi load balancer mở kết nối mới tới Nginx, địa chỉ socket peer của Nginx là load balancer. PROXY protocol cung cấp địa chỉ client ban đầu trong header.

Giả sử:

~~~text
Client gốc:          198.51.100.25:53124
Load balancer:       10.0.0.5:42000
Nginx listener:      10.0.1.10:9000
Nginx upstream:      10.0.2.20:9001
~~~

Trên Nginx sau khi parse PROXY header:

| Biến | Không dùng Stream RealIP | Có Stream RealIP tin cậy |
| --- | --- | --- |
| $remote_addr | Địa chỉ peer TCP trực tiếp: load balancer | Địa chỉ client lấy từ PROXY header |
| $remote_port | Port của load balancer | Port client từ PROXY header |
| $proxy_protocol_addr | Client address được quảng bá trong header | Vẫn là client address được quảng bá |
| $proxy_protocol_port | Client port được quảng bá | Vẫn là client port được quảng bá |
| $realip_remote_addr | Không có ý nghĩa nếu không dùng Stream RealIP | Địa chỉ peer gốc trước khi rewrite, thường là load balancer |
| $realip_remote_port | Không có ý nghĩa nếu không dùng Stream RealIP | Port peer gốc trước khi rewrite |

Hai cách lấy địa chỉ client:

1. Dùng **$proxy_protocol_addr** khi chỉ cần đọc metadata PROXY header trong log hoặc logic phù hợp.
2. Dùng Stream RealIP để thay **$remote_addr**/**$remote_port** bằng địa chỉ client từ header, sau khi xác định peer trực tiếp là proxy đáng tin cậy.

### 7.1. Cấu hình Stream RealIP

~~~nginx
stream {
    upstream tcp_backend {
        server 10.0.2.20:9001;
    }

    server {
        listen 10.0.1.10:9000 proxy_protocol;

        # Chỉ tin load balancer trong subnet đã được cấp.
        set_real_ip_from 10.0.0.0/24;

        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

Trong ví dụ, Nginx chỉ tin PROXY header đến từ peer có IP thuộc **10.0.0.0/24**. Cần bảo đảm mạng/firewall cũng chỉ cho phép các load balancer hợp lệ kết nối tới listener.

Stream RealIP module giúp Nginx dùng địa chỉ được quảng bá như địa chỉ client nội bộ. Khi Nginx mở kết nối tiếp tới upstream và phát PROXY protocol, việc thay địa chỉ này giúp chuyển tiếp danh tính client qua hop kế tiếp.

Nếu không có Stream RealIP module hoặc không có cấu hình trust phù hợp, **$proxy_protocol_addr** vẫn có thể hiển thị địa chỉ được quảng bá, trong khi **$remote_addr** vẫn là địa chỉ proxy trực tiếp. Đừng mặc định rằng chỉ thêm **proxy_protocol on;** sẽ luôn giữ đúng IP client gốc trong mọi chuỗi proxy.

### 7.2. Vì sao không tin mọi nguồn?

Không cấu hình:

~~~nginx
# Không dùng cấu hình trust rộng như thế này trên listener public.
set_real_ip_from 0.0.0.0/0;
~~~

PROXY protocol không tự xác thực sender bằng chữ ký hay mã hóa. Nếu một client không tin cậy có thể gửi header, nó có thể quảng bá một địa chỉ nguồn giả. Nếu Nginx dùng địa chỉ đó cho ACL, log, rate limit hoặc upstream, thông tin bị giả mạo có thể tác động tới quyết định bảo mật.

Trust cần được thiết lập theo cả hai lớp:

- **Network access:** firewall/security group chỉ cho phép load balancer/proxy hợp lệ truy cập listener.
- **Nginx trust:** **set_real_ip_from** chỉ khai báo địa chỉ hoặc CIDR của sender thực sự được tin.

Không mở listener yêu cầu PROXY protocol trực tiếp cho Internet nếu client Internet có thể tự gửi header tùy ý.

## 8. Nhận PROXY protocol từ load balancer

Một cấu hình Stream điển hình:

~~~nginx
stream {
    log_format tcp_proxy
        '$remote_addr:$remote_port '
        'proxy_src=$proxy_protocol_addr:$proxy_protocol_port '
        'realip_peer=$realip_remote_addr:$realip_remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time';

    upstream application_tcp {
        server 10.0.2.20:9001;
        server 10.0.2.21:9001;
    }

    server {
        listen 10.0.1.10:9000 proxy_protocol;

        set_real_ip_from 10.0.0.0/24;
        proxy_protocol_timeout 5s;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;

        access_log /var/log/nginx/tcp-proxy.log tcp_proxy;
        error_log  /var/log/nginx/tcp-proxy-error.log info;

        proxy_pass application_tcp;
    }
}
~~~

Trong cấu hình:

- **listen ... proxy_protocol** đọc header trước khi chuyển tiếp dữ liệu.
- **set_real_ip_from** xác định peer nào được tin khi thay client address.
- **proxy_protocol_timeout 5s** giới hạn thời gian chờ header đầu vào hoàn tất. Mặc định của directive này là 30 giây.
- **proxy_connect_timeout** giới hạn thời gian kết nối tới upstream.
- **proxy_timeout** trong Stream kiểm soát khoảng chờ giữa các thao tác đọc/ghi dữ liệu qua kết nối proxy; nó không phải tuổi thọ tổng của một TCP session.
- **access_log** ghi cả peer trực tiếp, địa chỉ được quảng bá và thời gian session để hỗ trợ điều tra.

Không copy subnet ví dụ vào production. Thay bằng CIDR thật của load balancer và giới hạn listener theo topology mạng.

### 8.1. Khi chỉ cần log IP client

Nếu mục tiêu chỉ là log địa chỉ client từ header, có thể dùng **$proxy_protocol_addr**:

~~~nginx
stream {
    log_format client_identity
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'socket_peer=$remote_addr:$remote_port '
        'status=$status time=$session_time';

    server {
        listen 9000 proxy_protocol;
        access_log /var/log/nginx/client-identity.log client_identity;
        proxy_pass 10.0.2.20:9001;
    }
}
~~~

Cấu hình log này không thay thế network trust. Trước khi dùng địa chỉ được quảng bá cho ACL hoặc security decision, cần bảo đảm sender là proxy được tin cậy và listener không thể bị client tùy ý truy cập.

## 9. Gửi PROXY protocol từ Nginx tới upstream

Khi backend cũng hiểu PROXY protocol, Nginx có thể gửi header trên kết nối TCP đi ra:

~~~nginx
stream {
    upstream backend_accepts_proxy {
        server 10.0.2.20:9001;
    }

    server {
        listen 9000;
        proxy_pass backend_accepts_proxy;

        proxy_protocol on;
    }
}
~~~

Ở đây Nginx phát v1. Backend phải đọc dòng PROXY trước khi parse payload ứng dụng.

Nếu backend không hỗ trợ PROXY protocol, không bật directive này. Header sẽ trở thành những byte đầu tiên mà backend nhận được. Ví dụ:

- Backend TLS chờ ClientHello nhưng nhận PROXY TCP4 trước.
- Backend SSH chờ SSH identification string nhưng nhận PROXY.
- Backend database chờ startup packet nhưng nhận header PROXY.
- Backend HTTP chờ request line nhưng nhận dòng PROXY.

Các trường hợp này thường dẫn đến protocol error, kết nối bị reset hoặc timeout.

### 9.1. Gửi v2 tới backend

Với Nginx 1.31.4 trở lên:

~~~nginx
stream {
    upstream backend_accepts_v2 {
        server 10.0.2.20:9001;
    }

    server {
        listen 9000;
        proxy_pass backend_accepts_v2;

        proxy_protocol v2;
    }
}
~~~

Receiver phải hỗ trợ PROXY protocol v2. Không chỉ kiểm tra Nginx có hỗ trợ gửi v2; phải xác minh backend hoặc proxy kế tiếp cũng có parser v2.

### 9.2. Nhận v2 rồi gửi v1

Nginx có thể nhận PROXY v2 từ load balancer trên listener hỗ trợ v2, sau đó phát v1 tới upstream bằng:

~~~nginx
listen 9000 proxy_protocol;
proxy_protocol on;
~~~

Điều này hữu ích khi load balancer phía trước chỉ phát v2 nhưng backend cũ chỉ đọc v1. Nginx parse thông tin kết nối rồi tạo header outbound theo phiên bản được chọn.

Tương tự, trên Nginx 1.31.4 trở lên có thể nhận header đầu vào và phát v2 ra upstream bằng **proxy_protocol v2;**.

**Đừng giả định TLV từ header v2 đầu vào được giữ nguyên khi Nginx tạo header outbound.** Nếu ứng dụng cần TLV cụ thể, kiểm tra khả năng đọc bằng biến Nginx và thiết kế cơ chế truyền tiếp riêng; thử nghiệm với đúng phiên bản/build đang chạy.

## 10. Chuỗi proxy nhiều hop

Một chuỗi có ba tầng:

~~~mermaid
flowchart LR
    C["Client\n198.51.100.25"] -->|"TCP"| L["Load balancer"]
    L -->|"PROXY + TCP payload"| N["Nginx stream"]
    N -->|"PROXY + TCP payload"| H["Proxy / HAProxy"]
    H -->|"PROXY + TCP payload"| A["Backend application"]
~~~

Mỗi hop có một hợp đồng rõ:

| Hop | Sender | Receiver | Việc cần cấu hình |
| --- | --- | --- | --- |
| 1 | Load balancer | Nginx | Load balancer phát PROXY; Nginx listen proxy_protocol. |
| 2 | Nginx | Proxy kế tiếp | Nginx proxy_protocol on hoặc proxy_protocol v2; proxy kế tiếp bật parser phù hợp. |
| 3 | Proxy kế tiếp | Backend | Proxy kế tiếp phát PROXY; backend bật parser tương ứng. |

Mỗi proxy trung gian cần:

1. Parse header đầu vào trước payload.
2. Kiểm tra nguồn gửi theo trust boundary.
3. Giữ hoặc chuyển đổi địa chỉ client theo policy.
4. Tạo header đầu ra với version tương thích.
5. Chuyển tiếp payload ứng dụng sau header.

Nếu một hop không nhận header nhưng sender vẫn phát, dữ liệu PROXY có thể bị coi là payload. Nếu một hop đọc header nhưng không gửi tiếp, thông tin client gốc sẽ bị mất đối với các tầng sau, trừ khi có một cơ chế khác truyền metadata.

### 10.1. Không dùng địa chỉ peer của hop trước thay cho client gốc

Giả sử:

~~~text
Client → LB-A → Nginx-B → Proxy-C → Backend-D
~~~

Backend-D tự nhìn thấy Proxy-C là peer TCP. Nếu Proxy-C nhận header nhưng không giữ client address, backend sẽ chỉ biết địa chỉ Proxy-C. Khi có nhiều lớp NAT/proxy, cần kiểm tra source address tại **từng ranh giới**, không chỉ ở Nginx đầu tiên.

### 10.2. Đích và nguồn trong header

PROXY header mang cả địa chỉ nguồn và đích của kết nối mà sender đại diện. Khi proxy mở một kết nối mới tới upstream, địa chỉ đích thực tế ở tầng mạng của hop mới có thể khác endpoint ban đầu. Sender phải tạo header theo semantics của kết nối được chuyển tiếp và receiver phải hiểu rằng đây là metadata do proxy cung cấp, không phải kết quả getpeername của socket mới.

Nếu ứng dụng chỉ cần client source address, hãy xác định chính xác field nguồn cần sử dụng. Nếu cần destination address/port để xử lý multi-listener hoặc policy, kiểm tra cả **$proxy_protocol_server_addr** và **$proxy_protocol_server_port** khi phiên bản hỗ trợ.

## 11. PROXY protocol và TLS passthrough

Nginx Stream có thể proxy TCP mà không giải mã TLS. Khi có PROXY protocol, thứ tự byte trên chặng Nginx → backend là:

~~~text
PROXY header
TLS ClientHello
TLS records
Application data (được mã hóa)
~~~

Nếu Nginx nhận PROXY protocol từ load balancer và chuyển tiếp tới backend TLS:

~~~nginx
stream {
    upstream tls_origin {
        server 10.0.2.20:443;
    }

    server {
        listen 443 proxy_protocol;

        set_real_ip_from 10.0.0.0/24;

        proxy_pass tls_origin;
        proxy_protocol on;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
    }
}
~~~

Backend phải có khả năng parse PROXY header **trước khi** bắt đầu TLS handshake. Nếu backend chỉ mở TLS listener thuần, nó sẽ nhận chuỗi PROXY thay cho TLS ClientHello và handshake thất bại.

### 11.1. TLS termination tại Nginx Stream

Nginx Stream cũng có thể nhận PROXY protocol trước khi xử lý TLS:

~~~nginx
stream {
    server {
        listen 443 ssl proxy_protocol;

        ssl_certificate     /etc/nginx/tls/service.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/service.key;

        set_real_ip_from 10.0.0.0/24;

        proxy_pass 10.0.2.20:8443;
        proxy_protocol on;
    }
}
~~~

Trong cấu hình này, load balancer gửi PROXY header trước TLS ClientHello; Nginx parse header, sau đó xử lý TLS theo cấu hình ssl. Chặng upstream lại bắt đầu bằng PROXY header vì **proxy_protocol on** được bật.

Hãy phân biệt:

- **listen 443 ssl proxy_protocol;** nhận PROXY header trước TLS handshake.
- **proxy_protocol on;** gửi PROXY header tới upstream.
- **proxy_ssl** trong Stream bật TLS trên kết nối đi tới upstream, là một tính năng riêng.

Không bật ssl hoặc proxy_ssl chỉ vì đang dùng PROXY protocol. PROXY protocol và TLS có thể cùng xuất hiện nhưng phục vụ hai mục đích khác nhau.

## 12. PROXY protocol và X-Forwarded-For trong kiến trúc Nginx

Nếu Nginx làm HTTP reverse proxy, có thể chuyển thông tin client sang backend qua HTTP header:

~~~nginx
location / {
    proxy_pass http://http_backend;

    proxy_set_header X-Real-IP $proxy_protocol_addr;
    proxy_set_header X-Forwarded-For $proxy_protocol_addr;
}
~~~

Đây là mô hình HTTP: Nginx parse PROXY header ở listener, sau đó dùng thông tin địa chỉ client trong HTTP headers tới upstream.

Nếu Nginx làm TCP proxy cho database, SMTP, SSH, TLS passthrough hoặc giao thức riêng, không có HTTP request header để đặt X-Forwarded-For. PROXY protocol là cách phù hợp khi cả hai đầu TCP đều hỗ trợ nó.

Không ghi đè hoặc tin X-Forwarded-For tùy ý từ client public. Hãy xây dựng trust chain cho HTTP header riêng; PROXY protocol cũng cần trust chain riêng.

## 13. Lab: Nginx nhận PROXY v1 và gửi tiếp tới TCP backend

Lab này dùng hai tiến trình:

- Nginx Stream nghe tại **127.0.0.1:19000**, bắt buộc nhận PROXY protocol.
- Node.js TCP backend nghe tại **127.0.0.1:19001**, đọc PROXY v1 rồi in metadata.
- Một client Node.js mô phỏng load balancer bằng cách gửi PROXY header trước payload.

Mục tiêu là nhìn thấy cùng một địa chỉ client xuất hiện trong header đầu vào và header Nginx gửi tới backend.

**Điều kiện:** Linux lab có Nginx với Stream và Stream RealIP modules, Node.js và quyền chỉnh cấu hình Nginx. Hai cổng 19000 và 19001 chưa bị chiếm. Lab chỉ bind loopback; không dùng listener thử nghiệm trên mạng public.

### 13.1. Tạo thư mục lab

~~~bash
mkdir -p proxy-protocol-lab
cd proxy-protocol-lab
~~~

### 13.2. Tạo TCP backend đọc PROXY v1

Tạo file backend.js:

~~~javascript
const net = require("node:net");

const server = net.createServer((socket) => {
  let buffer = Buffer.alloc(0);
  let headerParsed = false;

  socket.on("data", (chunk) => {
    if (headerParsed) {
      socket.write(chunk);
      return;
    }

    buffer = Buffer.concat([buffer, chunk]);

    if (buffer.length > 512 && buffer.indexOf("\r\n") === -1) {
      socket.destroy();
      return;
    }

    const end = buffer.indexOf("\r\n");
    if (end === -1) return;

    const header = buffer.subarray(0, end).toString("ascii");

    if (!header.startsWith("PROXY ")) {
      console.error("Missing PROXY header:", header);
      socket.destroy();
      return;
    }

    const fields = header.split(" ");
    const validV1 =
      fields[0] === "PROXY" &&
      (fields[1] === "TCP4" || fields[1] === "TCP6") &&
      fields.length === 6;

    if (!validV1) {
      console.error("Unsupported or invalid PROXY v1 header:", header);
      socket.destroy();
      return;
    }

    headerParsed = true;
    const payload = buffer.subarray(end + 2);

    console.log("PROXY header received:", header);
    socket.write("backend parsed: " + header + "\n");

    if (payload.length > 0) {
      socket.write("payload: " + payload.toString("utf8"));
    }

    buffer = Buffer.alloc(0);
  });

  socket.on("error", (error) => {
    console.error("backend socket error:", error.message);
  });
});

server.listen(19001, "127.0.0.1", () => {
  console.log("PROXY-aware backend listening on 127.0.0.1:19001");
});
~~~

Chạy backend:

~~~bash
node backend.js
~~~

Backend lab chỉ parse v1 TCP4/TCP6 đơn giản để quan sát. Nó không phải parser production đầy đủ: chưa xử lý UNKNOWN, PROXY v2, TLV, mọi trường hợp phân mảnh/phòng vệ nâng cao hoặc authentication. Không dùng code lab này làm listener public.

### 13.3. Cấu hình Nginx Stream

Đặt cấu hình trong file được include bên trong context stream. Nếu Nginx chưa có stream block, phải cấu hình đúng nơi include theo cấu trúc cài đặt của máy lab.

~~~nginx
stream {
    log_format proxy_protocol_lab
        'socket_peer=$realip_remote_addr:$realip_remote_port '
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'remote_after_realip=$remote_addr:$remote_port '
        'status=$status received=$bytes_received sent=$bytes_sent '
        'session=$session_time';

    upstream proxy_protocol_lab_backend {
        server 127.0.0.1:19001;
    }

    server {
        listen 127.0.0.1:19000 proxy_protocol;

        # Chỉ tin sender mô phỏng đang kết nối từ loopback.
        set_real_ip_from 127.0.0.1;

        proxy_protocol_timeout 5s;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;

        access_log /var/log/nginx/proxy-protocol-lab.log proxy_protocol_lab;
        error_log  /var/log/nginx/proxy-protocol-lab-error.log info;

        proxy_pass proxy_protocol_lab_backend;

        # Nginx phát PROXY v1 tới backend Node.js.
        proxy_protocol on;
    }
}
~~~

Các điểm cần lưu ý:

- Listener chỉ nhận từ loopback và yêu cầu PROXY protocol.
- Stream RealIP module được dùng để thay địa chỉ peer bằng source address được quảng bá.
- **proxy_protocol on** phát v1 tới backend Node.js.
- Nếu build thiếu Stream RealIP module, **set_real_ip_from** có thể báo unknown directive. Kiểm tra **nginx -V** và module trước khi tiếp tục.

### 13.4. Kiểm tra và nạp cấu hình

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload khi **nginx -t** thành công. Nếu Nginx trong container không dùng systemd, dùng cơ chế quản lý Nginx của container. Xác nhận listener loopback 19000 và Node backend loopback 19001 đang hoạt động.

### 13.5. Tạo client mô phỏng load balancer

Tạo file client.js:

~~~javascript
const net = require("node:net");

const socket = net.connect(19000, "127.0.0.1", () => {
  const proxyHeader =
    "PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000\r\n";

  const payload = "hello-from-client\r\n";

  console.log("Sending PROXY header and payload");
  socket.write(proxyHeader + payload);
});

socket.on("data", (chunk) => {
  process.stdout.write(chunk.toString("utf8"));
});

socket.on("end", () => {
  console.log("server ended the connection");
});

socket.on("error", (error) => {
  console.error("client socket error:", error.message);
});

setTimeout(() => {
  socket.end();
}, 1500);
~~~

Địa chỉ 198.51.100.25 thuộc dải địa chỉ dành cho tài liệu, được dùng để mô phỏng client. Client chạy trên loopback và được Nginx lab tin vì cấu hình **set_real_ip_from 127.0.0.1;**. **Đây là mô phỏng load balancer tin cậy, không phải cách client Internet được phép tự khai báo IP.**

Chạy:

~~~bash
node client.js
~~~

### 13.6. Kết quả kỳ vọng

Terminal client nhận response tương tự:

~~~text
backend parsed: PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000
payload: hello-from-client
~~~

Terminal backend cũng ghi:

~~~text
PROXY header received: PROXY TCP4 198.51.100.25 127.0.0.1 53124 19000
~~~

Kết quả cho thấy:

1. Nginx đọc header v1 từ client mô phỏng load balancer.
2. Nginx tạo một kết nối mới tới backend.
3. Nginx gửi một PROXY header trên kết nối mới.
4. Backend parse header rồi mới đọc payload hello-from-client.

### 13.7. So sánh khi không dùng Stream RealIP

Tạm thời bỏ dòng:

~~~nginx
set_real_ip_from 127.0.0.1;
~~~

Sau đó chạy **nginx -t**, reload và chạy lại client.

Nginx vẫn có thể đọc **$proxy_protocol_addr** từ header đầu vào. Tuy nhiên **$remote_addr** vẫn đại diện cho peer TCP trực tiếp là 127.0.0.1. Header Nginx phát đi có thể mang địa chỉ của peer trực tiếp thay vì địa chỉ client được quảng bá, vì địa chỉ kết nối nội bộ chưa được Stream RealIP thay thế.

Khôi phục **set_real_ip_from** để thử lại. So sánh các giá trị trong access log:

- **client=$proxy_protocol_addr:$proxy_protocol_port**: địa chỉ được quảng bá trong header đầu vào.
- **socket_peer=$realip_remote_addr:$realip_remote_port**: peer TCP trực tiếp trước khi rewrite.
- **remote_after_realip=$remote_addr:$remote_port**: địa chỉ Nginx dùng sau Stream RealIP.

### 13.8. Thử client không gửi PROXY header

Tạo một client kết nối tới cổng 19000 nhưng chỉ gửi payload thuần:

~~~javascript
const net = require("node:net");

const socket = net.connect(19000, "127.0.0.1", () => {
  socket.write("plain TCP payload without PROXY header\n");
});

socket.on("data", (chunk) => process.stdout.write(chunk.toString()));
socket.on("close", () => console.log("connection closed"));

setTimeout(() => socket.end(), 7000);
~~~

Listener đang yêu cầu PROXY protocol, nên payload thuần không phải một header hợp lệ. Với **proxy_protocol_timeout 5s**, Nginx có thể đóng kết nối nếu không nhận được một header hoàn chỉnh trong thời gian quy định; header không hợp lệ cũng có thể khiến session bị từ chối.

Đây là hành vi mong đợi khi cổng được dành riêng cho sender hỗ trợ PROXY protocol. Nếu cần nhận cả client TCP thuần và client PROXY, phải thiết kế listener/port riêng hoặc một proxy phía trước có cơ chế phân loại rõ ràng; không để Nginx đoán tùy tiện.

### 13.9. Thử Nginx gửi v2

Nếu backend hỗ trợ PROXY v2 và Nginx từ 1.31.4 trở lên, thay:

~~~nginx
proxy_protocol on;
~~~

bằng:

~~~nginx
proxy_protocol v2;
~~~

Chạy **nginx -t** rồi reload. Backend Node.js trong lab hiện chỉ parse v1, nên nó sẽ từ chối header v2. Đây là kết quả đúng để minh họa mismatch phiên bản.

Muốn thử v2 thành công, dùng backend/proxy có parser v2, chẳng hạn HAProxy listener với **accept-proxy**, hoặc một implementation PROXY v2 đầy đủ. Không chỉ đổi sender mà quên nâng cấp receiver.

### 13.10. Dọn dẹp lab

- Gỡ server block thử nghiệm khỏi file được include.
- Chạy **nginx -t** và reload đúng instance.
- Dừng Node.js backend và các client.
- Xóa log, thư mục lab và file test theo chính sách máy thử.
- Xác nhận không còn listener loopback 19000/19001.
- Không mở listener yêu cầu PROXY protocol ra public trong khi vẫn tin loopback hoặc subnet thử nghiệm.

## 14. Tích hợp với HAProxy

HAProxy là một ví dụ phổ biến về sender/receiver PROXY protocol.

Một frontend HAProxy có thể nhận header từ Nginx:

~~~haproxy
frontend from_nginx
    bind 10.0.3.10:9001 accept-proxy
    mode tcp
    default_backend application

backend application
    mode tcp
    server app1 10.0.4.20:9002
~~~

**accept-proxy** yêu cầu listener HAProxy đọc PROXY header đầu vào. Nếu Nginx gửi v1 hoặc v2, kiểm tra phiên bản/cấu hình HAProxy và khả năng parser tương ứng.

Nếu HAProxy cần gửi tiếp header tới backend:

~~~haproxy
backend application
    mode tcp
    server app1 10.0.4.20:9002 send-proxy
~~~

**send-proxy** phát v1. Có thể dùng:

~~~haproxy
server app1 10.0.4.20:9002 send-proxy-v2
~~~

để phát v2 tới backend hỗ trợ v2.

Một chuỗi nhiều tầng cần kiểm tra cả accept-proxy lẫn send-proxy/send-proxy-v2 ở từng listener/backend. Không bật accept-proxy trên một cổng mà client thường có thể truy cập trực tiếp nếu client đó không được phép gửi metadata địa chỉ.

## 15. PROXY protocol với UDP: điểm khác biệt cần nhớ

Bài này tập trung vào TCP. PROXY protocol v2 có thể mô tả cả TCP (STREAM) và UDP (DGRAM). Tuy nhiên, UDP không có byte stream liên tục như TCP.

Theo đặc tả, với UDP, PROXY header và payload UDP được gửi trong **cùng một datagram**. Sender không chia header qua nhiều datagram; receiver phải parse header độc lập trên từng datagram. Vì vậy không áp dụng nguyên cách đọc dòng v1/TCP hoặc parser stream cho UDP.

Nginx Stream hỗ trợ proxy UDP, nhưng cần xác minh tính năng và phiên bản của sender/receiver. Không suy ra rằng cấu hình TCP listen proxy_protocol và proxy_protocol on đã tự động đáp ứng mọi yêu cầu PROXY v2 DGRAM.

## 16. Logging, biến và quan sát

Trong Stream, các biến hữu ích gồm:

| Biến | Ý nghĩa |
| --- | --- |
| $remote_addr | Địa chỉ client/peer Nginx đang dùng sau xử lý RealIP nếu module được cấu hình. |
| $remote_port | Port tương ứng với $remote_addr. |
| $proxy_protocol_addr | Địa chỉ client được quảng bá trong PROXY header. |
| $proxy_protocol_port | Port client được quảng bá trong header. |
| $proxy_protocol_server_addr | Địa chỉ server được quảng bá trong header; có từ Nginx 1.17.6. |
| $proxy_protocol_server_port | Port server được quảng bá trong header; có từ Nginx 1.17.6. |
| $realip_remote_addr | Địa chỉ peer ban đầu trước khi Stream RealIP rewrite. |
| $realip_remote_port | Port peer ban đầu trước khi Stream RealIP rewrite. |
| $protocol | Protocol kết nối Stream, ví dụ TCP hoặc UDP. |
| $status | Trạng thái session Stream, ví dụ 200, 400, 403, 500, 502 hoặc 503. |
| $session_time | Thời gian session. |
| $bytes_received | Số byte Nginx nhận từ client. |
| $bytes_sent | Số byte Nginx gửi tới client. |

Ví dụ log format:

~~~nginx
stream {
    log_format proxy_audit
        'time=$time_iso8601 '
        'client=$proxy_protocol_addr:$proxy_protocol_port '
        'peer=$realip_remote_addr:$realip_remote_port '
        'remote=$remote_addr:$remote_port '
        'status=$status protocol=$protocol '
        'received=$bytes_received sent=$bytes_sent '
        'session=$session_time';

    server {
        listen 9000 proxy_protocol;
        set_real_ip_from 10.0.0.0/24;

        access_log /var/log/nginx/proxy-audit.log proxy_audit;
        proxy_pass 10.0.2.20:9001;
    }
}
~~~

Khi điều tra, hãy log cả địa chỉ được quảng bá và peer TCP trực tiếp. Nếu chỉ log **$remote_addr** sau RealIP, có thể khó xác định proxy nào đã kết nối tới Nginx. Nếu chỉ log **$proxy_protocol_addr**, có thể bỏ qua việc một nguồn không tin cậy đang gửi địa chỉ giả.

### 16.1. TLV variables

Từ Nginx 1.23.2, có thể truy cập một số TLV bằng các biến dạng:

~~~nginx
$proxy_protocol_tlv_alpn
$proxy_protocol_tlv_authority
$proxy_protocol_tlv_unique_id
$proxy_protocol_tlv_ssl_version
$proxy_protocol_tlv_ssl_cn
$proxy_protocol_tlv_ssl_cipher
~~~

Các biến chỉ có dữ liệu nếu sender gửi TLV tương ứng và Nginx build/version hỗ trợ. Giá trị TLV là metadata từ proxy trước; không coi trường như ssl_verify hoặc ssl_cn là bằng chứng độc lập nếu sender chưa được xác thực và tin cậy.

Không log toàn bộ TLV một cách không chọn lọc. TLV có thể chứa thông tin định danh hoặc metadata nhạy cảm tùy môi trường.

## 17. Bảo mật và trust boundary

PROXY protocol rất hữu ích nhưng **không phải cơ chế xác thực sender**. Một client có thể tự tạo chuỗi v1 hợp lệ hoặc binary v2 hợp lệ nếu nó được phép gửi byte tới listener.

Rủi ro khi listener nhận PROXY protocol từ nguồn không tin cậy:

- Giả mạo IP client trong log.
- Vượt qua IP allowlist/denylist nếu hệ thống tin địa chỉ được quảng bá.
- Né rate limit dựa trên IP.
- Làm sai lệch geo/IP analytics.
- Làm backend chọn policy hoặc tenant dựa trên địa chỉ giả.
- Đưa TLV giả vào hệ thống ghi log hoặc xử lý metadata.

### 17.1. Quy tắc bảo vệ listener

1. Chỉ bind listener trên interface/private network phù hợp.
2. Firewall/security group chỉ cho phép load balancer/proxy hợp lệ kết nối.
3. Dùng **set_real_ip_from** với IP/CIDR chính xác của sender.
4. Không dùng **set_real_ip_from 0.0.0.0/0** hoặc trust tất cả nguồn trên listener public.
5. Không dùng **$proxy_protocol_addr** làm bằng chứng identity nếu sender không được xác thực.
6. Ghi log peer TCP thật và địa chỉ được quảng bá để điều tra spoofing.
7. Kiểm tra phiên bản và loại header được backend chấp nhận.
8. Cấu hình timeout đọc header phù hợp để giảm thời gian giữ connection chưa gửi đủ header.
9. Tách cổng dành cho PROXY sender khỏi cổng nhận TCP thuần.
10. Kiểm tra mọi hop sau khi thay đổi load balancer, NAT, firewall hoặc topology.

### 17.2. PROXY protocol không mã hóa payload

Header PROXY protocol không mã hóa dữ liệu và không tạo confidentiality. Nếu payload TCP là TLS, TLS vẫn bảo vệ payload theo cấu hình của ứng dụng; PROXY header nằm trước TLS handshake và bản thân header không được bảo vệ bởi TLS ở chặng đó.

Nếu cần bảo vệ metadata khỏi người có thể truy cập mạng, hãy dùng network segmentation và cơ chế bảo vệ transport phù hợp cho các proxy. Không giả định rằng dùng v2 nhị phân sẽ làm header bí mật hoặc chống giả mạo.

## 18. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Client TCP thuần kết nối tới listener rồi bị đóng | Listener yêu cầu PROXY header nhưng client không gửi. | Kiểm tra listen proxy_protocol, firewall và log error. |
| TLS handshake thất bại ngay đầu kết nối | Backend TLS nhận PROXY header như byte TLS, hoặc Nginx gửi header tới backend không hỗ trợ parser. | Kiểm tra thứ tự PROXY header trước ClientHello và khả năng receiver. |
| Backend thấy chuỗi PROXY TCP4 thay vì payload | Backend không parse header hoặc Nginx gửi PROXY protocol ngoài dự kiến. | Xem proxy_protocol on và cấu hình backend. |
| Nginx báo lỗi khi nginx -t | Dùng proxy_protocol v2 trên phiên bản chưa hỗ trợ, hoặc thiếu Stream module. | nginx -v, nginx -V, error output. |
| Nginx nhận được v2 nhưng backend parse thất bại | Nginx đang phát v1/v2 khác với receiver mong đợi. | Đối chiếu proxy_protocol on và proxy_protocol v2. |
| $proxy_protocol_addr đúng nhưng $remote_addr là load balancer | Stream RealIP chưa bật hoặc sender không nằm trong trust list. | Kiểm tra --with-stream_realip_module và set_real_ip_from. |
| $remote_addr là IP client nhưng log không thấy proxy peer | Không log $realip_remote_addr. | Ghi cả hai biến địa chỉ. |
| Backend nhận IP Nginx thay vì IP client gốc | Nginx chưa rewrite địa chỉ nội bộ trước khi phát header outbound, hoặc một hop trung gian bỏ metadata. | Kiểm tra Stream RealIP và header ở từng hop. |
| PROXY header bị cắt/không hoàn chỉnh | Sender lỗi, TCP reset, header phân mảnh hoặc timeout quá ngắn. | Kiểm tra log, packet capture và proxy_protocol_timeout. |
| Một số client được, một số client lỗi | Các sender đang phát định dạng/phiên bản khác nhau hoặc có đường đi bỏ qua proxy. | Xác định từng nguồn và kiểm tra hợp đồng giao thức. |
| Access log ghi địa chỉ client bất thường | Sender không tin cậy hoặc cấu hình trust quá rộng. | Đối chiếu peer thật, firewall và set_real_ip_from. |
| Header v2 có TLV nhưng biến Nginx rỗng | TLV không có, type không được hỗ trợ hoặc phiên bản cũ. | Kiểm tra raw header, Nginx version và tên biến. |
| Listener vừa nhận client thuần vừa nhận PROXY sender nhưng chỉ một loại chạy | Cổng đang yêu cầu PROXY header cho tất cả connection. | Tách listener/port và thống nhất sender. |
| Proxy chain nhiều hop nhưng backend chỉ thấy proxy gần nhất | Một hop không phát tiếp header hoặc không giữ source address. | Kiểm tra từng hop nhận, trust, rewrite và gửi. |

### 18.1. Phân biệt lỗi parse header và lỗi kết nối upstream

- Header không hợp lệ hoặc không hoàn chỉnh thường lỗi ở giai đoạn nhận kết nối; Nginx chưa cần mở upstream.
- Header hợp lệ nhưng upstream không reachable thường liên quan **proxy_connect_timeout**, địa chỉ/port backend hoặc network.
- Header outbound sai phiên bản thường khiến receiver đóng hoặc hiểu sai kết nối sau khi Nginx đã connect thành công.
- Backend parse header thành công nhưng ứng dụng lỗi là sự cố ở payload/protocol tầng trên.

Dùng error log cùng access log và packet capture ở cả hai phía của Nginx để phân biệt.

## 19. Checklist triển khai theo từng hop

### Sender phía trước Nginx

- Load balancer đã bật PROXY protocol trên đúng listener/backend pool.
- Đã xác định sender phát v1 hay v2.
- Source address/port trong header phản ánh đúng client connection theo hợp đồng.
- Chỉ các sender tin cậy có thể truy cập listener Nginx.

### Nginx nhận header

- Stream module có trong build.
- Listener có **proxy_protocol** đúng cổng.
- Nếu cần nhận v2, Nginx từ 1.13.11 trở lên.
- **proxy_protocol_timeout** phù hợp với mạng và sender.
- Stream RealIP module có nếu cần thay **$remote_addr**.
- **set_real_ip_from** chỉ chứa peer tin cậy.
- Log cả địa chỉ peer và địa chỉ được quảng bá.

### Nginx gửi tới upstream

- Backend/proxy kế tiếp có parser PROXY protocol.
- Chọn v1 (**proxy_protocol on**) hay v2 (**proxy_protocol v2**) đúng khả năng receiver.
- Nếu gửi v2, Nginx phải từ 1.31.4 trở lên.
- Nếu cần giữ IP client gốc qua nhiều hop, kiểm tra Stream RealIP và source address của header outbound.
- Không giả định TLV đầu vào được giữ nguyên khi tạo header đầu ra.

### Backend và ứng dụng

- Backend parse header trước payload.
- Backend phân biệt socket peer với client address được proxy quảng bá.
- ACL/rate limit chỉ tin địa chỉ từ proxy đã xác thực ở network boundary.
- Ứng dụng log được client address, proxy peer và connection ID khi cần.
- Test cả kết nối hợp lệ, header sai, header thiếu và sai version.

### Rollout và vận hành

1. Xác nhận version/module trên mọi Nginx node.
2. Cấu hình backend nhận PROXY protocol trước.
3. Cấu hình Nginx phát đúng version.
4. Cấu hình load balancer phát header đầu vào.
5. Chạy test từ mạng tin cậy.
6. Chạy **nginx -t** trên mọi node trước reload.
7. Theo dõi log địa chỉ peer/client và số lỗi parse.
8. Rollout theo từng nhóm node, có phương án rollback đồng bộ sender/receiver.
9. Không mở rộng trust CIDR chỉ để làm một node lỗi hoạt động.
10. Kiểm tra packet capture ở hai chặng khi kết quả không khớp.

~~~mermaid
flowchart TD
    A["Client mở TCP"] --> B["Load balancer có phát PROXY?"]
    B -->|"Không"| C["Nginx listener TCP thường"]
    B -->|"Có"| D["Nginx listen proxy_protocol"]
    D --> E["Parse header và xác minh peer tin cậy"]
    E --> F{"Header hợp lệ?"}
    F -->|"Không"| G["Đóng kết nối / kiểm tra version, timeout, sender"]
    F -->|"Có"| H["Lấy client address và port"]
    H --> I{"Cần chuyển PROXY tới upstream?"}
    I -->|"Không"| J["Proxy payload TCP"]
    I -->|"Có"| K["RealIP nếu cần giữ client source"]
    K --> L["Chọn v1 hoặc v2 tương thích"]
    L --> M["Backend parse PROXY trước payload"]
    M --> N["Ứng dụng xử lý TCP payload"]
    J --> N
~~~

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao backend TCP thường nhìn thấy IP của Nginx thay vì IP client gốc?

**Câu 2.** PROXY protocol header được đặt ở đâu trong kết nối TCP?

**Câu 3.** **listen 9000 proxy_protocol;** và **proxy_protocol on;** khác nhau thế nào?

**Câu 4.** **proxy_protocol on;** phát định dạng v1 hay v2?

**Câu 5.** Nginx hỗ trợ nhận PROXY protocol v2 trong Stream từ phiên bản nào?

**Câu 6.** Nginx hỗ trợ gửi PROXY protocol v2 bằng **proxy_protocol v2;** từ phiên bản nào?

**Câu 7.** **$proxy_protocol_addr** khác **$remote_addr** thế nào khi Nginx đứng sau load balancer?

**Câu 8.** Stream RealIP module có tác dụng gì?

**Câu 9.** Vì sao phải giới hạn **set_real_ip_from** theo địa chỉ load balancer tin cậy?

**Câu 10.** Nếu Nginx gửi PROXY header tới backend TLS không hỗ trợ parser, điều gì có thể xảy ra?

**Câu 11.** PROXY protocol có mã hóa hoặc xác thực địa chỉ nguồn được quảng bá không?

**Câu 12.** PROXY protocol v2 TLV có thể mang những loại metadata nào?

**Câu 13.** Một listener **listen ... proxy_protocol** có thể đồng thời nhận client TCP thuần mà không gửi header không?

**Câu 14.** Vì sao **proxy_protocol_timeout** hữu ích?

**Câu 15.** PROXY protocol khác X-Forwarded-For ở điểm nào?

**Câu 16.** Nếu Nginx nhận v2 nhưng gửi v1 tới upstream, backend cần hỗ trợ gì?

**Câu 17.** Vì sao không nên giả định TLV đầu vào được Nginx chuyển tiếp nguyên vẹn tới upstream?

**Câu 18.** Khi một chuỗi có ba proxy, cần kiểm tra những gì ở từng hop để giữ client address?

### Đáp án tham khảo

1. Vì mỗi proxy mở một TCP connection mới tới hop kế tiếp; backend thấy peer trực tiếp là proxy gần nhất.
2. Ngay sau khi TCP connection được thiết lập và trước payload ứng dụng.
3. **listen ... proxy_protocol** nhận/parse header; **proxy_protocol on** gửi header tới upstream.
4. v1 dạng văn bản. Muốn phát v2 cần **proxy_protocol v2;** trên Nginx 1.31.4 trở lên.
5. Nginx 1.13.11.
6. Nginx 1.31.4.
7. **$remote_addr** thường là peer TCP trực tiếp (load balancer); **$proxy_protocol_addr** là client address được quảng bá trong header. Sau Stream RealIP, **$remote_addr** có thể được thay bằng client address.
8. Thay địa chỉ/port client nội bộ bằng giá trị từ PROXY header khi peer gửi nằm trong trust list.
9. Vì PROXY protocol không xác thực sender; nguồn không tin cậy có thể giả mạo client IP để tác động log, ACL và quota.
10. Backend có thể coi dòng/bytes PROXY là dữ liệu TLS, làm handshake thất bại hoặc đóng kết nối.
11. Không. Header không có cơ chế xác thực hay integrity tích hợp.
12. ALPN, authority, unique ID và metadata TLS/SSL hoặc metadata riêng theo implementation.
13. Không theo cùng listener contract; mọi connection trên listener đó phải gửi PROXY header hợp lệ.
14. Giới hạn thời gian chờ header hoàn chỉnh và đóng connection gửi header thiếu/chậm.
15. PROXY protocol mang metadata ở đầu TCP connection; X-Forwarded-For là HTTP header theo từng request.
16. Backend chỉ cần parser v1 cho header outbound; nó không cần đọc v2 ở hop này.
17. Nginx tạo header outbound mới theo directive và phiên bản; không nên mặc định TLV được bảo toàn nếu chưa xác minh implementation.
18. Mỗi hop phải parse header, tin đúng peer, giữ source address, phát đúng version và bảo đảm receiver kế tiếp parse trước payload.

## 21. Tài liệu tham khảo

- [Nginx Stream core module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html) — listen proxy_protocol, proxy_protocol_timeout và các biến PROXY protocol.
- [Nginx Stream proxy module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — proxy_protocol on, proxy_protocol v2 và proxy_pass.
- [Nginx Stream RealIP module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html) — set_real_ip_from, $realip_remote_addr và $realip_remote_port.
- [HAProxy PROXY protocol specification](https://github.com/haproxy/haproxy/blob/master/doc/proxy-protocol.txt) — định dạng v1/v2, address family, transport và TLV.
- [NGINX Admin Guide: Accepting the PROXY Protocol](https://github.com/nginx/documentation/blob/main/content/nginx/admin-guide/load-balancer/using-proxy-protocol.md) — cấu hình nhận, log và chuyển PROXY protocol tới TCP upstream.

**Kết luận:** để giữ địa chỉ client trong chuỗi proxy TCP, mỗi hop phải thống nhất rõ **ai gửi, ai nhận, dùng v1 hay v2 và ai được tin**. Nginx nhận bằng **listen ... proxy_protocol**, gửi bằng **proxy_protocol on** (v1) hoặc **proxy_protocol v2** (từ 1.31.4). Khi cần chuyển tiếp client source thay cho địa chỉ load balancer, dùng Stream RealIP với **set_real_ip_from** giới hạn đúng sender. PROXY protocol chỉ là metadata ở đầu kết nối; nó không xác thực sender, không mã hóa payload và không thay thế việc bảo vệ listener ở tầng mạng.
