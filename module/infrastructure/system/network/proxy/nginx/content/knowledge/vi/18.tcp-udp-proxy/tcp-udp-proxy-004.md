# Chuyển tiếp datagram UDP và quản lý phiên

## 1. Bài toán: UDP không có kết nối nhưng proxy vẫn cần theo dõi phiên

UDP (User Datagram Protocol) gửi dữ liệu theo từng **datagram** độc lập. Khác TCP, UDP không thực hiện bắt tay ba bước, không thiết lập byte stream có thứ tự và không tự truyền lại datagram bị mất. Ứng dụng gửi một datagram và có thể nhận zero, một hoặc nhiều datagram phản hồi tùy giao thức.

Nginx có thể chuyển tiếp UDP ở lớp transport bằng **Stream module**. Tuy vậy, để ghép datagram từ cùng một client, chuyển response về đúng nơi và giải phóng trạng thái đúng lúc, Nginx phải quản lý một trạng thái nội bộ gọi là **UDP session**.

~~~text
Client A (IP:port)
       │ datagram #1
       │ datagram #2
       │
       ▼
Nginx Stream listener (UDP)
       │
       ├── tạo/tra cứu UDP session cho client tuple
       ├── chọn upstream peer
       ├── gửi datagram tới peer
       ├── nhận datagram response
       └── chuyển response về client
       │
       ▼
Backend UDP service
~~~

Điểm quan trọng: UDP session của Nginx là **trạng thái proxy tạm thời**, không phải một kết nối UDP có handshake. Session giúp Nginx liên kết các datagram và response trong một khoảng thời gian. Nó có thể kết thúc khi đã nhận đủ số response dự kiến hoặc khi hết timeout.

Bài học thuộc chương **Proxy TCP/UDP** của mô-đun **NETWORK_PROXY_NGINX**. Nội dung gắn với thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; phần UDP mở rộng sang DNS, syslog, game telemetry, dịch vụ discovery và các giao thức datagram trước backend.

**Mục tiêu học tập:**

- Phân biệt UDP datagram với TCP byte stream và hiểu giới hạn bảo đảm của UDP.
- Cấu hình `stream` listener với `listen ... udp` và chuyển tiếp bằng `proxy_pass`.
- Hiểu vì sao `reuseport` quan trọng khi nhiều worker cùng nhận UDP.
- Quản lý vòng đời pseudo-session bằng `proxy_timeout`, `proxy_requests` và `proxy_responses`.
- Chọn upstream peer, hiểu ảnh hưởng của NAT/source port và cách duy trì tính nhất quán.
- Bảo vệ UDP listener bằng ACL, giới hạn session, firewall và kiểm soát tải.
- Ghi log session, đo byte/latency và chẩn đoán timeout, mất datagram, sai route.
- Kiểm thử UDP proxy bằng `dig`, `nc` hoặc client chuyên dụng trong môi trường lab.

## 2. UDP datagram khác TCP stream như thế nào?

| Đặc điểm | UDP | TCP |
|---|---|---|
| Đơn vị dữ liệu | Datagram/message riêng | Byte stream liên tục |
| Bắt tay kết nối | Không có handshake transport | Có handshake TCP |
| Thứ tự | Không bảo đảm thứ tự đến | TCP sắp xếp byte theo thứ tự |
| Độ tin cậy | Không tự bảo đảm giao/nhận | Có ACK và truyền lại |
| Kiểm soát tắc nghẽn | Do ứng dụng/giao thức xây dựng hoặc cơ chế khác | TCP có congestion control |
| Boundary | Giữ ranh giới datagram | Không giữ ranh giới message |
| Mất gói | Datagrams có thể bị mất | TCP retransmit để phục hồi byte stream |
| Trạng thái ở Nginx | UDP pseudo-session do proxy quản lý | TCP connection/session |

UDP phù hợp với DNS, NTP, một số syslog, media, game, discovery và giao thức có cơ chế riêng để xử lý mất gói hoặc deadline. UDP không tự làm dữ liệu nhanh hơn trong mọi trường hợp; ứng dụng phải tự quyết định cách xử lý mất, trùng, đảo thứ tự và timeout.

### 2.1. Nginx Stream proxy làm gì?

Stream module chuyển tiếp dữ liệu ở lớp transport. Với UDP, Nginx có thể:

1. Nhận datagram tại một địa chỉ/port UDP.
2. Xác định client source address và source port.
3. Tra cứu hoặc tạo trạng thái session cho client.
4. Chọn một server trong upstream group.
5. Gửi datagram tới upstream.
6. Nhận datagram phản hồi và gửi về client.
7. Đóng session khi hoàn thành theo cấu hình hoặc hết timeout.

Nginx không tự phân tích DNS record, NTP timestamp, game packet hay schema nghiệp vụ. `proxy_pass` chỉ chuyển tiếp datagram; muốn lọc theo nội dung, xác thực ở tầng ứng dụng hoặc chuyển đổi payload, cần một thành phần protocol-aware phù hợp.

### 2.2. Một datagram có thể có zero, one hoặc nhiều response

| Mô hình giao thức | Ví dụ | Cách cân nhắc session |
|---|---|---|
| Một request, một response | DNS query/response thông thường | `proxy_requests 1; proxy_responses 1;` |
| Một request, không có response | Telemetry/fire-and-forget | Có thể dùng `proxy_responses 0;` và timeout phù hợp |
| Một request, nhiều response | Một số discovery/service protocol | Đặt số response dự kiến theo giao thức hoặc dùng timeout |
| Nhiều request trên cùng một session | Một số giao thức UDP có trao đổi nhiều datagram | Chọn `proxy_requests` phù hợp và timeout đủ dài |

Không giả định mọi UDP protocol đều có mô hình một request/một response. Nếu đặt số response sai, session có thể kết thúc quá sớm hoặc giữ trạng thái lâu hơn cần thiết.

## 3. UDP session trong Nginx được hình thành ra sao?

### 3.1. Session là ánh xạ tạm thời theo client endpoint

Nginx dùng địa chỉ và port của client để phân biệt luồng datagram. Các datagram từ cùng địa chỉ IP và port nguồn có thể được xử lý trong cùng một UDP session, nhờ đó Nginx liên kết được datagram kế tiếp với trạng thái/upstream tương ứng.

~~~text
Client 192.0.2.25:53001
       │
       ├── datagram #1 ───────┐
       ├── datagram #2 ───────┤
       └── datagram #3 ───────┤
                              ▼
                       UDP session A
                       upstream peer 10.0.0.53:53
                              │
                              ├── response #1
                              └── response #2
~~~

Nếu client đổi source port, ví dụ sau NAT rebinding hoặc mở socket mới, Nginx có thể xem đó là client endpoint khác và tạo session mới. Session UDP không đồng nghĩa với user session, login session hay phiên nghiệp vụ ở backend.

### 3.2. Vòng đời khái quát

~~~text
Datagram đầu tiên từ client
          │
          ▼
   Tạo UDP session
          │
          ▼
   Chọn upstream peer
          │
          ├──── chuyển datagram tới upstream
          │
          ├──── nhận response và chuyển về client
          │
          ├──── tiếp tục nhận datagram từ client
          │
          ▼
 Đã nhận đủ response dự kiến?
          │
    ┌─────┴─────┐
    │           │
   Có          Chưa
    │           │
    ▼           ▼
 Kết thúc    Chờ datagram tiếp theo
 session     hoặc proxy_timeout
                │
                ▼
          Hết timeout?
             │
          Có └──> Kết thúc session
~~~

Đây là mô hình khái quát. Việc một session kết thúc còn phụ thuộc `proxy_requests`, `proxy_responses`, số datagram đã gửi/nhận và `proxy_timeout`.

### 3.3. Vì sao UDP cần reuseport khi có nhiều worker?

Trong Nginx, một worker process xử lý các event và trạng thái session mà nó quản lý. Nếu datagram từ cùng client endpoint bị phân phối sang worker khác, worker đó có thể không có trạng thái session ban đầu.

Vì vậy, Nginx khuyến nghị dùng tham số `reuseport` trên UDP listener để các datagram từ cùng địa chỉ/port được phân phối nhất quán tới cùng worker trên các hệ điều hành hỗ trợ cơ chế này.

~~~nginx
stream {
    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass 127.0.0.1:5354;
    }
}
~~~

`reuseport` tạo socket listener riêng cho mỗi worker và để kernel phân phối datagram. Nó không phải tham số của upstream và không phải cơ chế bảo đảm delivery/reliability của UDP.

- Trên Linux và một số hệ điều hành hỗ trợ `SO_REUSEPORT`, kernel có thể phân phối datagram theo flow/socket tuple.
- Trên nền tảng không có cơ chế phân phối phù hợp, việc bảo đảm các packet cùng client endpoint vào cùng worker có thể bị giới hạn; cấu hình single-worker là phương án cần đánh giá nếu bắt buộc giữ session affinity.
- Không bật `reuseport` một cách máy móc khi hệ điều hành, kernel hoặc kiến trúc network chưa được xác minh.

### 3.4. Nhiều worker không có nghĩa một UDP session chạy song song

Một UDP session được xử lý theo trạng thái của worker sở hữu session đó. `reuseport` giúp duy trì affinity của datagram cùng client endpoint; nó không chia các datagram của cùng session cho nhiều worker để xử lý song song.

Nếu một client phát rất nhiều datagram trên một source tuple, một worker có thể trở thành điểm nóng. Cần theo dõi phân bố tải, số session và datagram rate theo worker.

## 4. Cấu hình UDP proxy tối thiểu

### 4.1. Bật Stream module

Stream module có từ Nginx 1.9.0; hỗ trợ proxy UDP có từ 1.9.13. Module này không được build mặc định trong mọi bản Nginx.

Kiểm tra binary:

~~~bash
nginx -V
nginx -t
~~~

Trong output build, tìm `--with-stream` hoặc thông tin module dynamic tương ứng. Nếu bản phân phối đóng gói Stream module riêng, cần nạp module theo hướng dẫn của package, ví dụ bằng `load_module` ở ngữ cảnh `main`; đường dẫn file `.so` khác nhau theo hệ điều hành/package.

Khối `stream {}` là sibling của `http {}` ở ngữ cảnh cấu hình cấp cao nhất. Không đặt `stream {}` bên trong `http {}`.

### 4.2. Ví dụ UDP forwarding cơ bản

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream udp_backend {
        server 10.20.0.21:9000;
    }

    server {
        listen 127.0.0.1:9001 udp reuseport;

        proxy_pass udp_backend;
        proxy_timeout 30s;
    }
}
~~~

Giải thích:

- `listen 127.0.0.1:9001 udp reuseport;` tạo UDP listener chỉ trên loopback để thử nghiệm.
- `upstream udp_backend` khai báo địa chỉ backend UDP.
- `proxy_pass udp_backend;` chuyển tiếp datagram tới upstream group.
- `proxy_timeout 30s;` đóng session nếu không có hoạt động đọc/ghi trong khoảng timeout theo quy tắc của Stream proxy.

Đây là cấu hình tối thiểu để minh họa. Backend phải thật sự lắng nghe UDP port 9000 và hiểu payload mà client gửi. Nginx không tự biến một UDP backend thành TCP service hoặc ngược lại.

### 4.3. Phân biệt UDP và TCP listener

Hai server block sau dùng cùng port number nhưng khác transport protocol:

~~~nginx
stream {
    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass 10.20.0.53:53;
    }

    server {
        listen 127.0.0.1:5353;
        proxy_pass 10.20.0.53:53;
    }
}
~~~

Listener đầu nhận UDP; listener thứ hai nhận TCP. UDP và TCP có không gian socket riêng, nên có thể cùng dùng số port 5353 trên cùng địa chỉ nếu hệ điều hành cho phép và không có cấu hình xung đột.

Hai listener không tự chuyển đổi giao thức cho nhau. Client gửi UDP phải tới listener UDP; client dùng TCP phải tới listener TCP.

## 5. Quản lý session bằng proxy_timeout, proxy_requests và proxy_responses

Ba chỉ thị này quyết định cách Nginx giữ, tái sử dụng và kết thúc trạng thái UDP session. Chúng không phải timeout hoặc retry của ứng dụng.

### 5.1. proxy_timeout: khoảng im lặng tối đa

~~~nginx
proxy_timeout 10s;
~~~

`proxy_timeout` đặt thời gian giữa hai hoạt động đọc hoặc ghi liên tiếp trên kết nối client hoặc upstream. Nếu không có dữ liệu được truyền trong khoảng thời gian này, session bị đóng.

Nó không có nghĩa:
- Một datagram phải được xử lý trong đúng 10 giây kể từ lúc client gửi.
- Nginx sẽ tự retransmit datagram bị mất.
- Mọi session có tuổi thọ tối đa 10 giây kể từ lúc tạo, kể cả khi đang có traffic.
- Backend đã được kiểm tra sức khỏe chỉ vì socket UDP được tạo thành công.

Một session có thể tồn tại lâu hơn `proxy_timeout` tổng cộng nếu vẫn có hoạt động đều đặn. Ngược lại, session có thể kết thúc sau 10 giây idle dù client vẫn giữ socket UDP ở phía mình.

### 5.2. proxy_responses: số datagram phản hồi dự kiến

~~~nginx
proxy_responses 1;
~~~

`proxy_responses` đặt số datagram Nginx dự kiến nhận từ upstream để phản hồi một datagram client khi dùng UDP. Đây là gợi ý cho việc kết thúc session.

- Nếu đặt `1`, Nginx dự kiến một datagram response cho mỗi client datagram.
- Nếu không đặt, số response mặc định không bị giới hạn bởi chỉ thị này.
- Nếu đặt `0`, Nginx không kỳ vọng response; nếu response vẫn đến khi session chưa kết thúc, response đó vẫn được xử lý theo quy tắc của module.

Không đặt `proxy_responses 1` cho giao thức có nhiều response datagram cho một request. Cũng không nhầm số response dự kiến với số request client được phép gửi.

### 5.3. proxy_requests: số datagram client trước khi tách binding session

~~~nginx
proxy_requests 1;
~~~

`proxy_requests` đặt số datagram client tại đó binding giữa client và UDP stream session hiện tại được bỏ. Sau khi nhận đủ số datagram cấu hình, datagram tiếp theo từ cùng client endpoint sẽ bắt đầu một session mới.

Ví dụ `proxy_requests 1`:
1. Client gửi datagram đầu tiên, Nginx tạo/tra cứu session A.
2. Datagram đó được gửi tới upstream.
3. Binding cho datagram client tiếp theo được tách theo ngưỡng cấu hình.
4. Datagrams tiếp theo từ cùng client endpoint có thể bắt đầu session mới, trong khi session A vẫn có thể chờ response dự kiến hoặc timeout.

Giá trị mặc định là `0`, nghĩa là không tự tách binding theo số datagram client. Chỉ dùng giá trị khác 0 khi mô hình request/response của giao thức đã được hiểu rõ.

### 5.4. Bảng chọn nhanh

| Giao thức/kiểu trao đổi | proxy_requests | proxy_responses | Ghi chú |
|---|---:|---:|---|
| Một datagram request, một response | 1 | 1 | Phù hợp với DNS UDP thông thường |
| Một datagram request, không có response | 1 | 0 | Fire-and-forget; cần timeout và logging phù hợp |
| Nhiều request trong một phiên, mỗi request một response | Theo thiết kế giao thức | 1 | Không tách binding quá sớm nếu cần giữ affinity |
| Một request, nhiều response | Theo thiết kế giao thức | Số response dự kiến | Có thể cần timeout đủ dài |
| Traffic datagram liên tục/stream-like | 0 hoặc giá trị theo protocol | Theo protocol hoặc không giới hạn | Quản lý idle timeout và tài nguyên kỹ |

Các giá trị chỉ là điểm bắt đầu. Hãy kiểm thử bằng packet capture và client thật, vì số datagram phản hồi và thời điểm kết thúc session phụ thuộc giao thức ứng dụng.

### 5.5. Session kết thúc khi nào?

Một UDP session có thể kết thúc khi:
- Nginx đã chuyển tiếp các datagram client thuộc session và nhận đủ số response dự kiến.
- Session không còn hoạt động trong khoảng `proxy_timeout`.
- Client/upstream socket gặp lỗi hoặc session bị đóng theo cơ chế hệ thống.
- Một cơ chế quản lý upstream/session khác chủ động loại bỏ session trong phiên bản/tính năng tương ứng.

Nginx không xác minh rằng payload response là đúng nghiệp vụ. Nếu backend trả một datagram sai nội dung nhưng đúng số lượng, tầng proxy không tự biết response đó có hợp lệ hay không.

### 5.6. Phiên bản hỗ trợ và mặc định cần kiểm tra

Các mốc phiên bản quan trọng:
- Stream module có từ Nginx 1.9.0; UDP listener và UDP proxying có từ 1.9.13.
- `proxy_responses` có từ 1.9.13.
- `proxy_requests` có từ 1.15.7.
- `reuseport` phụ thuộc hệ điều hành/kernel hỗ trợ socket option tương ứng.

`proxy_timeout` có mặc định thường gặp là 10 phút; `proxy_requests` mặc định là 0; nếu không cấu hình `proxy_responses` thì số response không bị giới hạn bởi chỉ thị này. Không dựa vào mặc định khi giao thức có deadline ngắn hoặc mô hình response count rõ ràng.

Kiểm tra `nginx -V`, package module và tài liệu đúng phiên bản trước khi triển khai. Một directive không được hỗ trợ có thể khiến `nginx -t` thất bại.

## 6. Ví dụ thực tế: chuyển tiếp DNS qua UDP và TCP

DNS là ví dụ dễ quan sát vì truy vấn UDP thường có một datagram request và một datagram response. DNS cũng hỗ trợ TCP; khi UDP response bị truncate hoặc client cần trao đổi qua TCP, client có thể thực hiện một truy vấn TCP riêng.

### 6.1. Cấu hình DNS proxy chỉ trên loopback

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream dns_udp_backend {
        server 10.20.0.53:53;
        server 10.20.0.54:53;
    }

    upstream dns_tcp_backend {
        server 10.20.0.53:53;
        server 10.20.0.54:53;
    }

    # Một DNS query UDP thông thường nhận một DNS response datagram.
    server {
        listen 127.0.0.1:5353 udp reuseport;

        proxy_pass dns_udp_backend;
        proxy_connect_timeout 1s;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }

    # DNS over TCP là listener riêng, không phải tự động fallback từ UDP.
    server {
        listen 127.0.0.1:5353;

        proxy_pass dns_tcp_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
~~~

Trong ví dụ:
- Client thử UDP tới `127.0.0.1:5353`.
- Client dùng TCP tới cùng port sẽ đi vào server block TCP.
- Backend DNS thật lắng nghe `10.20.0.53:53` và `10.20.0.54:53`.
- `proxy_requests 1` tách binding sau một datagram client.
- `proxy_responses 1` cho biết mỗi datagram query thường kỳ vọng một response.
- `proxy_timeout 5s` giới hạn khoảng idle của phiên DNS UDP trong lab.

Đây là cấu hình lab. Địa chỉ backend phải thay bằng DNS resolver nội bộ được phép sử dụng. Không bind một DNS forwarder không kiểm soát ra mọi interface công khai; DNS resolver mở có thể bị lạm dụng để khuếch đại lưu lượng.

### 6.2. Kiểm thử bằng dig

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
~~~

Kiểm thử TCP riêng:

~~~bash
dig @127.0.0.1 -p 5353 example.com A +tcp +time=3 +tries=1
~~~

Nếu query UDP thành công nhưng TCP thất bại, kiểm tra TCP listener, upstream firewall và backend DNS TCP. Nginx không tự chuyển một UDP packet thành TCP query khi nhận response có cờ truncation; client DNS thực hiện truy vấn TCP riêng theo logic DNS.

### 6.3. Quan sát packet

Có thể dùng `tcpdump` trong lab:

~~~bash
sudo tcpdump -ni any 'udp port 5353 or udp port 53'
~~~

Quan sát:
- Datagram client tới Nginx listener.
- Datagram Nginx gửi tới upstream.
- Response upstream về Nginx.
- Response Nginx gửi lại client.

Khi kiểm tra trên máy khác, lọc theo interface/IP cụ thể để tránh lẫn DNS traffic không liên quan. Packet capture có thể chứa tên miền và metadata nhạy cảm; lưu trữ/chia sẻ theo chính sách bảo mật.

## 7. Chọn upstream peer và cân bằng tải UDP

### 7.1. Round robin mặc định

Khai báo nhiều server trong upstream group:

~~~nginx
stream {
    upstream game_udp_backend {
        server 10.30.0.11:7000;
        server 10.30.0.12:7000;
        server 10.30.0.13:7000;
    }

    server {
        listen 127.0.0.1:7001 udp reuseport;
        proxy_pass game_udp_backend;
        proxy_timeout 60s;
    }
}
~~~

Nếu không cấu hình phương pháp cân bằng tải khác, Nginx dùng round robin mặc định để chọn upstream peer cho session mới. Các datagram thuộc cùng session tiếp tục đi theo trạng thái upstream của session đó; Nginx không chọn lại peer ngẫu nhiên cho từng datagram trong cùng session.

Điều này quan trọng với giao thức mà backend giữ trạng thái tạm thời theo client endpoint. Nếu mỗi datagram bị chuyển tới backend khác nhau, backend có thể không hiểu chuỗi trao đổi.

### 7.2. Hash theo client để giữ affinity giữa các session

Nếu cần các session mới từ cùng client IP có xu hướng đến cùng backend, có thể cân nhắc hash:

~~~nginx
stream {
    upstream game_udp_backend {
        hash $remote_addr consistent;

        server 10.30.0.11:7000;
        server 10.30.0.12:7000;
        server 10.30.0.13:7000;
    }

    server {
        listen 127.0.0.1:7001 udp reuseport;
        proxy_pass game_udp_backend;
        proxy_timeout 60s;
    }
}
~~~

`hash $remote_addr consistent` ánh xạ source IP tới một peer theo consistent hashing. Khi thêm/bớt backend, consistent hashing có thể giảm số key phải remap so với hash thông thường; nó không bảo đảm mọi client luôn ở cùng backend nếu topology thay đổi hoặc server bị unavailable.

Không phải lúc nào hash theo IP cũng tốt:
- Nhiều người dùng sau cùng NAT/public IP có thể bị dồn vào một backend.
- Client đổi mạng hoặc source IP thì mapping thay đổi.
- Một client có lưu lượng lớn có thể tạo hotspot.
- Hash không thay thế session store dùng chung hoặc cơ chế đồng bộ trạng thái backend.

### 7.3. Hash theo IP và port

Nếu giao thức nhận diện endpoint bằng cả source IP và source port, có thể cân nhắc key kết hợp:

~~~nginx
upstream game_udp_backend {
    hash $remote_addr:$remote_port consistent;

    server 10.30.0.11:7000;
    server 10.30.0.12:7000;
}
~~~

Cách này phân biệt các socket client khác nhau cùng nằm sau một NAT IP. Tuy nhiên, source port có thể thay đổi khi client reconnect, NAT mapping hết hạn hoặc thiết bị đổi mạng; khi đó hash key cũng đổi. Chọn key dựa trên định danh ổn định mà hệ thống thực sự quan sát được, không giả định UDP source port là user ID.

### 7.4. Cân nhắc max_conns, max_fails và health check

Các tham số upstream như `weight`, `max_conns`, `max_fails` và `fail_timeout` có thể ảnh hưởng việc chọn peer và theo dõi lỗi kết nối theo tính năng/phiên bản module. Tuy nhiên, UDP không có handshake ứng dụng như TCP:
- Tạo socket UDP hoặc gọi connect ở phía proxy không chứng minh backend application đang xử lý đúng.
- Backend có thể im lặng khi nhận datagram, do đó không có response để Nginx phân biệt với packet loss hoặc lỗi logic.
- Timeout ở tầng proxy không phải health check hiểu giao thức.

Với UDP service quan trọng, cần health probe protocol-aware, metric phía backend hoặc hệ thống health checking chuyên dụng. Không chỉ dựa vào việc upstream socket được tạo thành công.

## 8. NAT, source address và cách backend nhận diện client

### 8.1. Backend thường nhìn thấy địa chỉ của Nginx

Trong cấu hình proxy thông thường, Nginx tạo socket outbound tới upstream. Backend thường thấy source IP/port của socket Nginx, không tự động thấy địa chỉ client gốc.

~~~text
Client 198.51.100.20:54000
       │
       │ UDP datagram
       ▼
Nginx 10.0.0.10:ephemeral
       │
       │ UDP datagram mới ở chặng upstream
       ▼
Backend 10.0.0.53:9000

Backend mặc định thấy source của Nginx (10.0.0.10),
không tự động thấy client gốc (198.51.100.20).
~~~

Nếu backend cần nhận diện client gốc, cần một thiết kế rõ ràng:

- Giao thức ứng dụng có field định danh/client metadata và được xác thực.
- PROXY protocol nếu cả Nginx và backend hỗ trợ cùng phiên bản/transport framing.
- Transparent proxying với `proxy_bind ... transparent` và routing/capability phù hợp.

Không thêm một header tùy ý vào UDP payload nếu protocol backend không hiểu định dạng đó.

### 8.2. PROXY protocol phải được backend hỗ trợ

Nginx Stream proxy có thể gửi PROXY protocol tới upstream qua `proxy_protocol`. PROXY protocol v2 là định dạng nhị phân và có thể mang thông tin endpoint; hỗ trợ cấu hình v2 phụ thuộc phiên bản Nginx.

Nếu backend không được thiết kế để đọc PROXY protocol, byte header sẽ bị coi là payload UDP ứng dụng và làm hỏng protocol. Chỉ bật khi:
- Backend hỗ trợ đúng PROXY protocol version.
- Hai bên thống nhất framing/transport và thứ tự byte.
- Có kiểm thử packet capture và integration test.
- Network không cho client không tin cậy giả mạo header đến backend.

PROXY protocol là metadata transport giữa proxy và backend, không phải cơ chế xác thực người dùng.

### 8.3. Transparent proxying là cấu hình nâng cao

`proxy_bind $remote_addr transparent` cho phép kết nối outbound dùng source IP không phải địa chỉ local của Nginx. Cách này cần capability/quyền hệ điều hành và kernel routing để response từ backend quay lại qua Nginx.

Đây không phải chỉ thị “bật preserve client IP” đơn giản. Nếu routing sai, response có thể đi thẳng về client hoặc bị drop; cần thiết kế policy routing, firewall và return path trước khi bật.

### 8.4. NAT làm thay đổi ý nghĩa session

NAT thường ánh xạ nhiều client nội bộ ra cùng public IP với các source port khác nhau. Nginx nhìn thấy endpoint sau NAT, không nhìn thấy địa chỉ riêng bên trong mạng NAT.

Nếu NAT thay source port giữa các datagram, Nginx có thể tạo session mới. Nếu NAT hết hạn mapping trong khi Nginx vẫn giữ pseudo-session, datagram phản hồi có thể không tới được client. Cần phối hợp:
- Idle timeout của NAT/firewall.
- `proxy_timeout` của Nginx.
- Heartbeat/keepalive ở tầng ứng dụng nếu protocol cần.
- Cách client reconnect và tái tạo session.

## 9. Bảo mật UDP listener và kiểm soát tài nguyên

### 9.1. Không mở UDP listener rộng hơn nhu cầu

UDP không có handshake để xác minh client trước khi nhận datagram. Một listener công khai có thể nhận lượng lớn packet rác, packet spoofed hoặc request được thiết kế để tạo response lớn từ backend.

Thực hành:
- Bind vào địa chỉ private/loopback nếu chỉ nội bộ sử dụng.
- Dùng firewall/security group để giới hạn nguồn và port.
- Chỉ forward tới backend đã định nghĩa.
- Không để DNS resolver nội bộ trở thành open resolver công khai.
- Giới hạn datagram rate/byte rate tại firewall hoặc hệ thống chống DDoS khi cần.
- Theo dõi lưu lượng response lớn bất thường để phát hiện amplification.

### 9.2. allow và deny trong Stream

Nếu module access được build, có thể giới hạn nguồn ngay tại Stream server:

~~~nginx
stream {
    upstream telemetry_backend {
        server 10.40.0.21:7000;
    }

    server {
        listen 0.0.0.0:7000 udp reuseport;

        allow 192.0.2.0/24;
        allow 198.51.100.10;
        deny all;

        proxy_pass telemetry_backend;
        proxy_timeout 15s;
    }
}
~~~

Các rule được kiểm tra theo thứ tự; rule khớp đầu tiên quyết định kết quả. Ví dụ chỉ cho subnet `192.0.2.0/24` và host `198.51.100.10` đi qua.

Địa chỉ trong ví dụ là dải tài liệu dành cho minh họa; thay bằng CIDR thực tế. Nếu Nginx nằm sau load balancer, hãy xác định `$remote_addr` đang là IP của client hay IP của proxy phía trước. Không tin source address do proxy ngoài cung cấp nếu PROXY protocol chưa được bật và nguồn gửi chưa được xác thực ở network layer.

### 9.3. limit_conn giới hạn số session đồng thời, không giới hạn packet rate

Stream module có `limit_conn_zone` và `limit_conn`. Với UDP, các session do Nginx quản lý được tính vào giới hạn connection/session tương ứng.

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=udp_per_ip:10m;

    upstream telemetry_backend {
        server 10.40.0.21:7000;
    }

    server {
        listen 0.0.0.0:7000 udp reuseport;

        limit_conn udp_per_ip 50;

        proxy_pass telemetry_backend;
        proxy_timeout 15s;
    }
}
~~~

Cấu hình giới hạn số session đồng thời theo địa chỉ IP client. Một client vượt ngưỡng sẽ bị đóng session theo hành vi của Stream limit connection module.

Giới hạn này **không phải packets-per-second limit**. Một session có thể gửi rất nhiều datagram trong thời gian tồn tại. Để giới hạn packet rate hoặc chống UDP flood, cần firewall/kernel, dịch vụ chống DDoS hoặc gateway hiểu protocol.

### 9.4. Giới hạn tốc độ byte theo session

Stream proxy có `proxy_upload_rate` và `proxy_download_rate` trong các phiên bản hỗ trợ:

~~~nginx
server {
    listen 127.0.0.1:7001 udp reuseport;
    proxy_pass telemetry_backend;

    proxy_upload_rate 64k;
    proxy_download_rate 128k;
}
~~~

Hai chỉ thị giới hạn tốc độ đọc dữ liệu từ client và từ upstream theo byte/giây trên mỗi connection/session. Chúng không phải giới hạn số datagram mỗi giây, và tổng băng thông có thể tăng theo số session đồng thời.

Không coi rate limit per-session là giải pháp DDoS toàn diện. Cần tính tổng số session, tổng băng thông, số packet, chi phí parse ở backend và capacity mạng.

### 9.5. Chống amplification và spoofing

UDP có thể bị lợi dụng để giả mạo source IP nếu network cho phép spoofing. Kẻ tấn công có thể gửi request nhỏ với source giả, khiến server trả response lớn tới nạn nhân.

Nên:
- Áp dụng ingress/egress anti-spoofing ở network.
- Không public resolver hoặc service phản hồi lớn nếu không có ACL.
- Giới hạn response size và chức năng phản hồi ở tầng ứng dụng.
- Giám sát tỷ lệ bytes sent/received theo client/network.
- Dùng DDoS protection ở edge cho dịch vụ public.
- Không cho backend phản hồi tới địa chỉ tùy ý nếu request chưa được xác thực theo thiết kế protocol.

Nginx proxy ở L4 không tự hiểu một request có hợp lệ hay response có tạo amplification hay không.

## 10. Logging và quan sát UDP session

### 10.1. Stream log ghi session, không phải từng datagram

Stream log ghi kết quả xử lý session. Một session UDP có thể chứa nhiều datagram; log thường được ghi khi session kết thúc, vì vậy nó không phải packet-by-packet log.

Ví dụ đặt trong ngữ cảnh `stream`:

~~~nginx
stream {
    log_format udp_session
        'time=$time_iso8601 client=$remote_addr:$remote_port '
        'server=$server_addr:$server_port protocol=$protocol '
        'status=$status session_time=$session_time '
        'bytes_received=$bytes_received bytes_sent=$bytes_sent '
        'upstream=$upstream_addr upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    upstream dns_backend {
        server 10.20.0.53:53;
    }

    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass dns_backend;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;

        access_log /var/log/nginx/udp-session.log udp_session;
    }
}
~~~

Các biến chính:

| Biến | Ý nghĩa |
|---|---|
| `$protocol` | Transport client dùng, ví dụ UDP hoặc TCP |
| `$remote_addr:$remote_port` | Endpoint nguồn mà Nginx quan sát được |
| `$server_addr:$server_port` | Địa chỉ/port listener nhận session |
| `$status` | Kết quả xử lý Stream session |
| `$session_time` | Thời lượng session tính bằng giây |
| `$bytes_received` | Số byte nhận từ client |
| `$bytes_sent` | Số byte gửi về client |
| `$upstream_addr` | Địa chỉ upstream được chọn |
| `$upstream_connect_time` | Thời gian thiết lập upstream socket |
| `$upstream_bytes_sent` | Số byte gửi tới upstream |
| `$upstream_bytes_received` | Số byte nhận từ upstream |

### 10.2. Đọc log để tìm bất thường

Ví dụ log minh họa:

~~~text
client=192.0.2.25:53001 protocol=UDP status=200 session_time=0.004 bytes_received=48 bytes_sent=96 upstream=10.20.0.53:53
client=192.0.2.25:53002 protocol=UDP status=200 session_time=0.003 bytes_received=52 bytes_sent=0 upstream=10.20.0.54:53
client=198.51.100.8:41000 protocol=UDP status=502 session_time=1.001 bytes_received=64 bytes_sent=0 upstream=10.20.0.53:53
~~~

Có thể quan sát:
- Client gửi request nhưng không có byte response về.
- Một số upstream có thời gian thiết lập cao hoặc thất bại.
- Session tồn tại lâu bất thường do timeout/response count.
- Một nguồn tạo quá nhiều session hoặc byte traffic.
- Phân bố request giữa upstream peer có bị lệch hay không.

Không kết luận backend đã xử lý thành công chỉ từ `$status=200`; đây là trạng thái Stream session, không phải HTTP status hoặc xác nhận nghiệp vụ của UDP protocol.

### 10.3. Metric nên theo dõi

- Số UDP session đang hoạt động và session mới mỗi giây.
- Số datagram/packet mỗi giây tại NIC, firewall và backend.
- Bytes received/sent theo listener, client network và upstream.
- Session duration p50/p95/p99.
- Số session hết `proxy_timeout`.
- Tỷ lệ session không có response hoặc response ít hơn kỳ vọng.
- Upstream connect errors, socket errors, ICMP unreachable.
- Kernel UDP receive errors, receive buffer drops và network drops.
- CPU, memory, file descriptor, worker load và network bandwidth.
- Tỷ lệ response/request và kích thước response trung bình.

Nginx Stream session log không cho biết mọi packet bị mất ở network. Cần kết hợp metric kernel, packet capture, log backend và telemetry của protocol.

### 10.4. Bảo vệ log và dữ liệu

UDP payload có thể chứa DNS name, device ID, telemetry hoặc dữ liệu người dùng. Stream access log phù hợp để ghi metadata/session counters; không ghi toàn bộ payload nếu chưa đánh giá quyền riêng tư và rủi ro lưu trữ.

Không log token, secret hoặc payload xác thực dạng rõ. Hạn chế quyền đọc log và đặt retention theo chính sách vận hành.

## 11. Kích thước datagram, buffer và giới hạn mạng

### 11.1. Giữ ranh giới datagram

UDP bảo toàn ranh giới message ở tầng transport: một lần gửi datagram là một đơn vị dữ liệu riêng. Nginx Stream proxy chuyển tiếp dữ liệu UDP theo datagram, không ghép nhiều datagram thành một byte stream như TCP.

Điều này có nghĩa:
- Hai datagram liên tiếp vẫn là hai đơn vị riêng.
- Một datagram bị mất không khiến Nginx tự truyền lại.
- Một datagram có thể đến trễ, trùng hoặc đảo thứ tự so với datagram khác.
- Ứng dụng phải có sequence number, request ID, deduplication hoặc retry nếu giao thức cần.

Không dùng logic đọc TCP stream để diễn giải UDP payload. Nếu giao thức ứng dụng có message dài hơn một datagram, việc phân mảnh/ghép message phải được định nghĩa ở tầng ứng dụng.

### 11.2. proxy_buffer_size

Trong Stream proxy, `proxy_buffer_size` đặt kích thước buffer dùng để đọc dữ liệu từ client và proxied server. Giá trị mặc định thường gặp là 16k; cần đối chiếu phiên bản Nginx và nền tảng đang dùng.

~~~nginx
stream {
    server {
        listen 127.0.0.1:9001 udp reuseport;
        proxy_pass udp_backend;
        proxy_buffer_size 16k;
    }
}
~~~

Không tăng buffer tùy tiện để “sửa UDP mất gói”. Buffer lớn hơn có thể làm tăng bộ nhớ tiêu thụ khi có nhiều session đồng thời. Cần thử payload lớn nhất thực tế, kiểm tra datagram có bị cắt/truncated ở đường đi và xem giới hạn của kernel/network.

### 11.3. MTU và IP fragmentation

Datagram UDP lớn có thể khiến IP phải phân mảnh packet trên đường truyền, tùy MTU và cơ chế path MTU discovery. Nếu một fragment bị mất, toàn bộ IP datagram có thể không được giao lên UDP socket.

Khuyến nghị:
- Giữ payload UDP nhỏ trong khả năng của path MTU.
- Tránh gửi datagram lớn chỉ vì buffer Nginx có thể chứa.
- Dùng packet capture để kiểm tra IP fragmentation/ICMP Packet Too Big khi có hiện tượng mất datagram.
- Nếu ứng dụng cần truyền dữ liệu lớn, cân nhắc giao thức có phân mảnh/đánh số/ghép lại được thiết kế rõ ràng hoặc dùng TCP/transport phù hợp.

`proxy_buffer_size` là buffer của Nginx; nó không thay đổi MTU của NIC, router, VPN hay đường Internet.

### 11.4. Không suy diễn từ kích thước UDP tối đa lý thuyết

Giới hạn datagram theo IP/UDP phụ thuộc IPv4/IPv6, header, MTU, tunnel, VPN, NAT và thiết bị trung gian. Một datagram hợp lệ theo giới hạn giao thức vẫn có thể không đi qua được toàn tuyến nếu vượt MTU thực tế hoặc bị firewall chặn.

Hãy đo kích thước payload thực tế trong môi trường triển khai thay vì đặt một con số tối đa lý thuyết làm mục tiêu mặc định.

## 12. Timeout, retry và tính sẵn sàng

### 12.1. proxy_connect_timeout không phải thời gian chờ response của ứng dụng

~~~nginx
proxy_connect_timeout 1s;
proxy_timeout 5s;
~~~

- `proxy_connect_timeout` quy định thời gian thiết lập kết nối tới proxied server theo cơ chế Stream proxy.
- `proxy_timeout` quy định khoảng giữa các hoạt động đọc/ghi liên tiếp trên client hoặc upstream.

Với UDP, không có TCP handshake tới backend. Việc Nginx tạo/thiết lập socket UDP không chứng minh ứng dụng backend đang hoạt động hoặc sẽ trả lời query. Để biết backend có xử lý đúng hay không, cần quan sát response, health probe ở tầng protocol hoặc metric của dịch vụ.

### 12.2. Nginx không tự retransmit datagram bị mất

UDP không có ACK/retransmission ở tầng transport. Nginx Stream proxy không tự biến UDP thành giao thức reliable và không tự phát lại mọi datagram khi không nhận được response.

Nếu ứng dụng cần retry:
- Client hoặc protocol handler phải biết request nào cần gửi lại.
- Request cần ID để backend phát hiện duplicate nếu thao tác không idempotent.
- Retry phải có deadline, backoff và giới hạn số lần.
- Không retry vô hạn khi backend đang quá tải.
- Không giả định không có response đồng nghĩa backend chưa xử lý request; response có thể bị mất sau khi backend đã thực hiện tác vụ.

`proxy_next_upstream` trong Stream module liên quan việc chuyển client session sang upstream khác khi không thể thiết lập kết nối tới peer theo điều kiện cấu hình. Nó không phải cơ chế retransmit datagram bị mất hoặc phát lại một thao tác nghiệp vụ đã gửi.

### 12.3. UDP không có response có thể là hành vi hợp lệ

Một số protocol gửi datagram fire-and-forget. Nginx không thể phân biệt “backend xử lý thành công nhưng không cần trả lời” với “backend không nhận được datagram” chỉ bằng việc không có response.

Với loại traffic này, không đặt `proxy_responses` như thể có response chắc chắn. Chọn timeout và logging theo mô hình ứng dụng; nếu cần độ tin cậy, ứng dụng phải có acknowledgement, sequence tracking hoặc telemetry phù hợp.

### 12.4. Session timeout và application deadline là hai lớp khác nhau

| Giới hạn | Do ai quản lý? | Ý nghĩa |
|---|---|---|
| `proxy_timeout` | Nginx Stream proxy | Khoảng im lặng giữa hoạt động đọc/ghi |
| Client request deadline | Client/application | Thời gian client chờ kết quả cho một request |
| Backend processing timeout | Backend | Thời gian backend dành cho xử lý nghiệp vụ |
| NAT/firewall idle timeout | Network | Thời gian giữ mapping/trạng thái UDP |
| Retry/backoff | Application | Khi nào và bao nhiêu lần gửi lại |

Chọn timeout theo đường đi toàn tuyến. Nếu NAT hết mapping sau 30 giây nhưng Nginx giữ session 5 phút, Nginx có thể còn trạng thái nội bộ nhưng response không còn đường quay về client.

## 13. Chẩn đoán UDP proxy theo từng lớp

### 13.1. Kiểm tra Nginx có hỗ trợ Stream/UDP

~~~bash
nginx -V
nginx -t
nginx -T
~~~

- `nginx -V`: kiểm tra build options và module liên quan.
- `nginx -t`: kiểm tra cú pháp và một số tham chiếu.
- `nginx -T`: hiển thị cấu hình sau include để kiểm tra khối `stream`, listener, upstream và logging.

`nginx -t` thành công không chứng minh backend UDP đang trả lời. `nginx -T` có thể hiển thị đường dẫn và thông tin nhạy cảm; không đăng nguyên output lên nơi công khai.

### 13.2. Kiểm tra socket listener

Trên Linux có thể dùng:

~~~bash
sudo ss -lunp
~~~

Kiểm tra:
- Nginx có bind đúng địa chỉ/port UDP không.
- Port có bị process khác chiếm không.
- Listener có bind vào loopback, private interface hay public interface đúng chủ đích không.
- Có nhiều worker/socket theo `reuseport` như dự kiến không.

Nếu listener không xuất hiện, kiểm tra module Stream, syntax, quyền bind port và log khởi động.

### 13.3. Kiểm tra packet ở hai chặng

~~~bash
sudo tcpdump -ni any 'udp port 5353 or host 10.20.0.53'
~~~

Nếu thấy datagram tới Nginx nhưng không thấy packet đi upstream:
- Kiểm tra `proxy_pass`, upstream resolution và cấu hình `stream`.
- Kiểm tra access control, limit_conn và worker/session errors.
- Đọc error log Nginx.

Nếu thấy Nginx gửi datagram tới upstream nhưng không có response:
- Kiểm tra backend có lắng nghe UDP đúng port không.
- Kiểm tra firewall, routing và security group.
- Kiểm tra backend có yêu cầu source IP allowlist không.
- Kiểm tra protocol payload có hợp lệ không.

Nếu upstream có response nhưng client không nhận:
- Kiểm tra route trả về, NAT mapping và firewall.
- Kiểm tra session còn sống hay đã hết `proxy_timeout`/đủ `proxy_responses`.
- Kiểm tra response có bị gửi về sai endpoint do source port thay đổi không.

### 13.4. Phân biệt lỗi socket và lỗi ứng dụng

| Triệu chứng | Khả năng | Cách kiểm tra |
|---|---|---|
| Nginx không bind port | Module/port/config/permission | `nginx -t`, error log, `ss -lunp` |
| Client gửi nhưng Nginx không thấy | Firewall, route, sai IP/port | `tcpdump` ở interface nhận |
| Nginx gửi nhưng backend không thấy | Egress firewall, route, upstream sai | Capture ở Nginx và backend |
| Backend nhận nhưng im lặng | Payload sai, backend không phản hồi, protocol one-way | Backend log và client test trực tiếp |
| Backend trả nhưng client không nhận | Return route, NAT, session đã đóng | Capture cả hai phía, kiểm tra timeout |
| Chỉ lỗi khi nhiều worker | Worker affinity/session mapping | Kiểm tra `reuseport`, kernel/platform |
| Lỗi khi client đổi mạng | Source IP/port đổi, NAT rebinding | So sánh endpoint và session log |
| Session tồn tại quá lâu | `proxy_timeout` quá lớn hoặc traffic nền liên tục | `$session_time`, datagram rate |
| Session đóng quá sớm | Timeout hoặc `proxy_responses` sai | Đếm response thực tế và cấu hình |
| Backend phân tải lệch | Hash key/NAT/source IP tập trung | Phân bố `$upstream_addr` theo client |
| CPU/network tăng đột biến | UDP flood, datagram rate quá cao | Packet rate, firewall, rate policy |

### 13.5. Quy trình điều tra tuần tự

1. Xác nhận client gửi đúng UDP destination IP/port.
2. Xác nhận Stream module và UDP listener đã được nạp.
3. Dùng `ss` và `tcpdump` xác nhận packet tới Nginx.
4. Kiểm tra `proxy_pass`, upstream address và ACL.
5. Capture ở backend để xác nhận datagram đã tới.
6. Xác định backend có cần response hay protocol one-way.
7. Nếu có response, kiểm tra packet quay về Nginx và client.
8. Đọc Stream session log: `$status`, `$session_time`, bytes và `$upstream_addr`.
9. Kiểm tra `proxy_timeout`, `proxy_requests`, `proxy_responses`, NAT và worker affinity.
10. Thử một thay đổi tại một lớp, sau đó chạy lại cùng test packet.

Đừng tăng `proxy_timeout` trước khi biết datagram bị mất ở đâu. Timeout dài hơn có thể chỉ làm session chiếm tài nguyên lâu hơn mà không sửa được firewall, routing hoặc backend.

## 14. Phân biệt UDP proxy với DTLS, QUIC, HTTP/3 và gRPC

### 14.1. listen udp không có nghĩa Nginx đang terminate DTLS

`listen ... udp` mở listener nhận datagram UDP và Stream proxy chuyển tiếp chúng. Tham số `ssl` trong Stream module dùng TLS cho kết nối stream/TCP theo mô hình TLS thông thường; nó không tự biến UDP listener thành DTLS endpoint.

DTLS là giao thức bảo mật datagram riêng, có cơ chế handshake và record layer riêng. Nếu backend chạy DTLS, Nginx UDP proxy thông thường có thể chuyển tiếp datagram mã hóa như payload opaque, nhưng không tự terminate DTLS, xác thực certificate hay đọc nội dung ứng dụng.

Nếu cần terminate DTLS, phải dùng thành phần có hỗ trợ DTLS đúng chuẩn và thiết kế session/security tương ứng.

### 14.2. QUIC và HTTP/3 dùng UDP nhưng không phải UDP application proxy thông thường

QUIC chạy trên UDP và cung cấp transport đáng tin cậy, multiplexing và bảo mật TLS 1.3 tích hợp. HTTP/3 chạy trên QUIC.

Nginx Stream UDP proxy có thể chuyển tiếp datagram QUIC ở lớp transport, nhưng nó không tự hiểu HTTP/3 request, authority, path hoặc stream ID. QUIC connection có Connection ID và có thể hỗ trợ migration giữa địa chỉ mạng; nếu client đổi IP/port, cách Nginx ánh xạ pseudo-session UDP theo endpoint có thể không còn tương ứng với logic connection QUIC.

Với HTTP/3 public production, dùng kiến trúc hỗ trợ QUIC/HTTP/3 ở đúng lớp thay vì giả định một UDP listener L4 đã trở thành HTTP/3-aware reverse proxy.

### 14.3. gRPC thông thường chạy trên HTTP/2 qua TCP

gRPC thường sử dụng HTTP/2 trên TCP. Một Stream TCP proxy có thể chuyển tiếp byte stream gRPC ở L4, nhưng không phân tích service/method hoặc message protobuf. UDP listener không phải transport gRPC thông thường.

Không nhầm:
- gRPC over HTTP/2: thường là TCP.
- HTTP/3: HTTP trên QUIC/UDP.
- UDP proxy: chuyển tiếp datagram theo trạng thái session của Stream module.

## 15. Vận hành nhiều worker và mở rộng quy mô

### 15.1. worker_connections vẫn là giới hạn tài nguyên cần theo dõi

`worker_connections` giới hạn số connection mà mỗi worker có thể mở theo cơ chế Nginx. UDP không có TCP connection handshake nhưng Stream module vẫn quản lý socket/session và tiêu thụ tài nguyên worker, file descriptor, buffer và memory.

Không tính capacity chỉ bằng số client. Cần đo:
- Số UDP pseudo-session đồng thời.
- Số listener/upstream socket.
- Số datagram và byte mỗi giây.
- Buffer size và memory theo session.
- Số worker và phân bố tải qua `reuseport`.
- File descriptor limit của worker và hệ điều hành.

### 15.2. Session timeout ảnh hưởng trực tiếp memory/capacity

Nếu `proxy_timeout` quá dài, session không còn traffic có thể vẫn giữ trạng thái lâu hơn mức cần thiết. Nếu timeout quá ngắn, các client có khoảng idle hợp lệ có thể bị tạo session mới thường xuyên.

Chọn timeout theo protocol:
- DNS query/response ngắn thường cần timeout ngắn.
- Discovery protocol có nhiều response cần timeout đủ để nhận hết datagram.
- Game/telemetry có traffic định kỳ cần tính chu kỳ gửi.
- UDP session lâu dài cần capacity planning và giới hạn idle phù hợp.

### 15.3. reuseport giúp affinity, không thay thế load balancing upstream

Có hai quyết định phân phối khác nhau:

1. Kernel phân phối datagram tới Nginx worker qua listener `reuseport`.
2. Nginx chọn backend peer trong upstream group cho session.

Cả hai cần được quan sát. Một worker có thể nhận nhiều session hơn worker khác; một upstream có thể nhận nhiều session hơn do hash key/NAT. Không dùng một con số tổng để kết luận tải đã cân bằng.

### 15.4. Rolling deployment và backend drain

Khi thay backend:
- Ngừng đưa session mới tới backend sắp rút khỏi pool theo cách phù hợp với cơ chế upstream.
- Theo dõi session đang hoạt động và thời gian tồn tại.
- Cho session hoàn tất hoặc để timeout đóng theo protocol.
- Có kế hoạch cho client reconnect hoặc gửi request mới tới backend còn khỏe.
- Nếu backend giữ trạng thái phiên, đồng bộ state hoặc thiết kế client để tái tạo session.

UDP pseudo-session của Nginx không chuyển trạng thái nghiệp vụ từ backend cũ sang backend mới. Thay IP/DNS không làm một session đang tồn tại tự động migrate.

## 16. Bài thực hành kiểm tra UDP proxy
### 16.1. Kiểm tra cấu hình trước khi reload

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Xác nhận:
- Stream module đã nạp.
- `stream` block ở đúng cấp cấu hình.
- UDP listener có `udp` và `reuseport` theo yêu cầu.
- Upstream trỏ đúng địa chỉ/port.
- `proxy_timeout`, `proxy_requests`, `proxy_responses` phù hợp protocol.
- ACL và log format đặt đúng ngữ cảnh.

Chỉ reload trong lab/staging sau khi syntax test thành công và đã xác nhận đúng file cấu hình đang chạy.

### 16.2. Kiểm tra DNS UDP và TCP

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
dig @127.0.0.1 -p 5353 example.com A +tcp +time=3 +tries=1
~~~

So sánh hai phép thử để xác nhận listener UDP và TCP độc lập. Nếu một phép thử thất bại, dùng `tcpdump` để xác định packet có đến listener, có đi upstream và có response quay về không.

### 16.3. Kiểm tra session logging

Gửi nhiều query từ cùng một client và quan sát:
- `$remote_addr:$remote_port` có giữ nguyên không.
- `$upstream_addr` có phân phối theo cấu hình không.
- `$session_time` có phù hợp với timeout không.
- `$bytes_received` và `$bytes_sent` có tương quan với request/response không.
- Có session không nhận response hoặc kết thúc vì timeout không.

Nếu mỗi query dùng source port khác nhau, Nginx có thể tạo pseudo-session khác nhau. Điều này là bình thường với client sử dụng UDP socket/port ephemeral riêng cho mỗi request.

### 16.4. Kiểm tra lỗi backend và NAT

Trong lab, tạo các tình huống có kiểm soát:
- Backend dừng lắng nghe UDP.
- Backend nhận request nhưng không gửi response.
- Firewall chặn chiều response.
- Client thay source port.
- Client gửi datagram lớn hơn payload bình thường.
- Tăng số session đồng thời tới gần ngưỡng `limit_conn`.

Quan sát Nginx error log, stream session log, packet capture và metric backend. Không chạy thử flood trên mạng production hoặc dịch vụ không thuộc quyền kiểm soát.

## 17. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `unknown directive "stream"` | Stream module chưa được build/nạp | Kiểm tra `nginx -V`, package module và `load_module` |
| UDP listener không bind | Thiếu `udp`, sai port/interface hoặc quyền | Kiểm tra `listen`, `ss -lunp` và error log |
| Datagrams từ cùng client đi vào worker khác | Thiếu `reuseport` hoặc nền tảng không bảo đảm affinity | Kiểm tra kernel/platform; cân nhắc single worker |
| Client gửi được nhưng không có response | Backend im lặng, firewall hoặc `proxy_responses`/timeout không phù hợp | Capture hai chặng, kiểm tra protocol/backend |
| Session đóng quá sớm | `proxy_timeout` quá ngắn hoặc response count cấu hình sai | Đối chiếu packet timeline và response thực tế |
| Session tồn tại quá lâu | Timeout quá dài, client giữ traffic nền hoặc không tách binding | Kiểm tra `proxy_requests`, `proxy_responses`, timeout |
| Backend chỉ thấy IP Nginx | Source address mặc định của proxy | Thiết kế metadata/PROXY protocol/transparent routing |
| UDP service sau NAT bị lệch backend | Hash key dựa vào source endpoint thay đổi | Chọn key/affinity phù hợp và đồng bộ state |
| Một upstream bị quá tải | Hash skew hoặc nhiều client cùng NAT IP | Đo phân bố, cân nhắc round robin/key khác |
| Nginx không tự retry request | UDP không có retransmission mặc định | Thiết kế retry/idempotency ở ứng dụng |
| `limit_conn` không chặn packet flood | Chỉ giới hạn session đồng thời | Dùng firewall/DDoS protection và rate policy |
| Datagram lớn bị mất | MTU/fragmentation/buffer/network drop | Giảm payload, kiểm tra PMTU và packet capture |

### 17.1. Nguyên tắc điều tra

Bắt đầu từ packet tại listener, sau đó theo dõi packet ra upstream và response quay lại. Dùng session log để hiểu trạng thái Nginx, dùng backend log để biết ứng dụng có xử lý hay không, và dùng metric network để phát hiện drop/fragmentation.

Một dòng log session không thay thế packet trace; một packet capture cũng không chứng minh backend đã commit tác vụ. Cần ghép dữ liệu của proxy, network và ứng dụng bằng thời gian, client endpoint và request ID nếu protocol có hỗ trợ.
## 18. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — UDP session là gì?

Một client gửi ba datagram từ cùng IP và source port tới một UDP listener có `reuseport`.

**Hỏi:** Nginx có thể liên kết các datagram đó với cùng session không?

**Gợi ý:** Có, khi worker affinity được duy trì và session còn tồn tại. UDP session là trạng thái proxy theo endpoint/timing, không phải TCP connection.

### Bài 2 — Một request, một response

Một DNS client gửi một query UDP và thường nhận một response datagram.

**Hỏi:** Những chỉ thị nào có thể biểu diễn mô hình này?

**Gợi ý:** Có thể thử `proxy_requests 1; proxy_responses 1;` cùng `proxy_timeout` phù hợp. Kiểm thử thêm trường hợp client gửi query tiếp theo và DNS response bị truncate cần TCP fallback.

### Bài 3 — proxy_timeout không phải max lifetime

Một UDP client gửi datagram đều đặn mỗi 5 giây; Nginx đặt `proxy_timeout 10s`.

**Hỏi:** Session có tự đóng sau đúng 10 giây kể từ lúc tạo không?

**Gợi ý:** Không. Đây là khoảng giữa các hoạt động đọc/ghi; session có thể tiếp tục lâu hơn nếu traffic đều đặn.

### Bài 4 — proxy_responses đặt sai

Một discovery service trả ba datagram cho mỗi request, nhưng Nginx cấu hình `proxy_responses 1;`.

**Gợi ý:** Session có thể bị xem là hoàn tất sớm theo số response dự kiến. Cần hiểu response count thực tế, điều chỉnh theo protocol và kiểm thử nhiều response.

### Bài 5 — Nhiều worker và reuseport

Một Nginx chạy nhiều worker nhận UDP. Khi tải tăng, response đôi khi đi sai session hoặc không quay về client như kỳ vọng.

**Gợi ý:** Kiểm tra `listen ... udp reuseport`, kernel support và việc các packet cùng source endpoint có được đưa về cùng worker hay không. Đánh giá single-worker trên nền tảng không có cơ chế affinity phù hợp.

### Bài 6 — Backend không thấy client IP

Backend log source address là IP của Nginx, trong khi client ở IP khác.

**Gợi ý:** Đây là hành vi proxy thông thường. Muốn truyền client identity, dùng metadata ở application protocol, PROXY protocol nếu backend hỗ trợ đúng framing, hoặc transparent proxying với routing/capability đầy đủ.

### Bài 7 — limit_conn và UDP flood

Một IP chỉ có một UDP pseudo-session nhưng gửi hàng nghìn datagram mỗi giây.

**Hỏi:** `limit_conn` có chặn được packet rate đó không?

**Gợi ý:** Không. Nó giới hạn số session đồng thời theo key, không giới hạn packet/second. Dùng firewall/kernel, DDoS service hoặc gateway protocol-aware.

### Bài 8 — Hash upstream sau NAT

Hàng nghìn người dùng nằm sau cùng một NAT public IP; upstream dùng `hash $remote_addr consistent;`.

**Gợi ý:** Nhiều client có thể bị dồn vào cùng backend. Cân nhắc key có source port nếu protocol phù hợp, hoặc round robin; đo tải và xem cách NAT thay đổi port.

### Bài 9 — UDP không có response

Một telemetry service nhận datagram nhưng không phản hồi. Nginx log session timeout.

**Gợi ý:** Có thể là hành vi fire-and-forget hợp lệ. Đặt `proxy_responses 0;` nếu đúng protocol, chọn timeout và logging phù hợp; nếu cần xác nhận giao nhận, thiết kế acknowledgement ở ứng dụng.

### Bài 10 — Thiết kế triển khai DNS proxy

Thiết kế một Nginx Stream proxy cho DNS resolver nội bộ, hỗ trợ UDP và TCP trên port lab 5353, chỉ cho phép truy cập loopback, có session log và timeout ngắn.

**Gợi ý:** Dùng hai server block khác transport, `listen 127.0.0.1:5353 udp reuseport;` cho UDP và `listen 127.0.0.1:5353;` cho TCP. UDP dùng `proxy_requests 1; proxy_responses 1;`, timeout theo SLA resolver; bật stream access log và kiểm tra cả `dig` UDP/TCP cùng packet capture.

## 19. Checklist trước khi triển khai

- **Module:** Stream module đã được build/nạp và đúng phiên bản hỗ trợ UDP chưa?
- **Listener:** Địa chỉ/port và `udp` đã đúng chưa? Có cần `reuseport` theo số worker/platform không?
- **Upstream:** Backend có lắng nghe UDP đúng port và hiểu payload không?
- **Session:** Đã xác định client tuple, response count, request count và timeout theo protocol chưa?
- **Worker affinity:** Datagram cùng client endpoint có được phân phối tới đúng worker không?
- **Load balancing:** Round robin/hash có phù hợp NAT, source port và state của backend không?
- **Client identity:** Backend cần thấy IP Nginx hay IP client gốc? Có PROXY protocol/transparent routing tương thích không?
- **Network:** Firewall, route, NAT timeout, MTU và ICMP/fragmentation đã được kiểm tra chưa?
- **Security:** ACL, `limit_conn`, firewall, packet-rate limit và anti-spoofing đã có chưa?
- **Capacity:** Worker, file descriptor, session memory, buffer, packet rate và bandwidth đã được đo chưa?
- **Observability:** Có stream session log, backend metrics, packet capture và kernel UDP drop metrics không?
- **Validation:** Đã thử UDP/TCP riêng, timeout, backend im lặng, NAT/source port change và nhiều worker chưa?
- **Deployment:** Đã chạy `nginx -t`, kiểm tra cấu hình thực tế và có kế hoạch drain/rollback chưa?

## 20. Tổng kết

1. **UDP truyền datagram**, không có handshake, không bảo đảm thứ tự, delivery hoặc retransmission như TCP.
2. **Nginx Stream tạo pseudo-session UDP** để liên kết datagram từ cùng client endpoint và response từ upstream trong một khoảng thời gian.
3. **`listen ... udp reuseport` quan trọng khi có nhiều worker**, vì datagram của cùng client endpoint cần được xử lý với trạng thái session nhất quán.
4. **`proxy_timeout` giới hạn khoảng im lặng**, `proxy_requests` điều khiển số datagram client trước khi tách binding session, còn `proxy_responses` mô tả số datagram response dự kiến.
5. **Một UDP session không phải phiên nghiệp vụ.** Nginx không xác minh payload, không tự retransmit và không biết backend đã commit thao tác hay chưa.
6. **Upstream selection và affinity cần tính tới NAT.** Hash theo IP có thể dồn người dùng sau cùng NAT; source port thay đổi có thể tạo mapping mới.
7. **Backend mặc định thường thấy source của Nginx.** PROXY protocol hoặc transparent proxying chỉ dùng khi backend, routing và capability đã được thiết kế tương thích.
8. **Bảo mật phải kiểm soát session lẫn packet rate.** `limit_conn` giới hạn session đồng thời, không phải packets per second; firewall và DDoS protection vẫn quan trọng.
9. **Quan sát toàn tuyến:** Stream log ghi session, packet capture cho thấy datagram, backend log xác nhận xử lý nghiệp vụ và metric kernel cho biết network drops.
10. **DTLS, QUIC/HTTP/3 và gRPC là những giao thức khác nhau.** UDP L4 forwarding không tự trở thành proxy hiểu ứng dụng hoặc terminate bảo mật của các giao thức đó.

Chuyển tiếp UDP hiệu quả đòi hỏi hiểu rõ **datagram, pseudo-session, worker affinity, upstream selection và timeout**. Cấu hình Nginx chỉ là một phần của hệ thống; ứng dụng vẫn chịu trách nhiệm về độ tin cậy, định danh, retry, deduplication và ý nghĩa nghiệp vụ của từng datagram.

**Tài liệu tham khảo chính thức:**

- [Nginx Stream core module — listen udp, reuseport và biến session](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [Nginx Stream proxy module — proxy_pass, proxy_timeout, proxy_requests, proxy_responses](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [Nginx Stream upstream module — load balancing](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [Nginx Stream access module — allow/deny](https://nginx.org/en/docs/stream/ngx_stream_access_module.html)
- [Nginx Stream limit connection module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx Stream log module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [How Nginx processes a TCP/UDP session](https://nginx.org/en/docs/stream/stream_processing.html)
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768)
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
