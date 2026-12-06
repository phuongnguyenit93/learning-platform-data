# sendfile, tcp_nopush và tcp_nodelay trong phục vụ dữ liệu

## 1. Vì sao đường truyền file cần được tối ưu?

Trong module **NETWORK_PROXY_NGINX**, Nginx vừa phục vụ file tĩnh vừa chuyển tiếp response từ upstream. Với website có nhiều ảnh, CSS, JavaScript, file tải xuống hoặc response lớn, cách dữ liệu đi từ filesystem tới socket có thể ảnh hưởng tới CPU, throughput và độ trễ.

Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; các phần mở rộng còn có cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Hiểu đường truyền dữ liệu giúp người học lựa chọn cấu hình hiệu năng phù hợp với từng loại response trong các kiến trúc đó.

Nginx cung cấp ba chỉ thị thường được dùng cùng nhau:

- **sendfile**: cho phép Nginx dùng system call sendfile để chuyển dữ liệu file tới socket, giảm việc phải đọc file vào user space rồi ghi lại qua một system call khác.
- **tcp_nopush**: trên Linux dùng cơ chế tương ứng TCP_CORK, trên FreeBSD dùng TCP_NOPUSH; giúp gom header và dữ liệu file thành các lần gửi phù hợp hơn khi sendfile hoạt động.
- **tcp_nodelay**: bật TCP_NODELAY để tránh Nagle giữ các lần ghi nhỏ chờ ghép thêm dữ liệu, hữu ích cho các kết nối cần phản hồi nhanh.

Có thể hình dung đường truyền file:

```text
                 NGINX worker
                      |
                      | sendfile()
                      v
                Kernel page cache
                      |
                      | socket send queue
                      v
                 TCP/IP stack
                      |
                      v
                NIC / network
                      |
                      v
                    Client
```

Các chỉ thị này giải quyết những phần khác nhau của đường truyền. **sendfile** tối ưu cách chuyển file từ kernel tới socket; **tcp_nopush** tác động cách gom dữ liệu thành packet; **tcp_nodelay** giảm độ trễ khi gửi các đoạn nhỏ. Chúng không làm backend xử lý nhanh hơn, không tăng băng thông của NIC và không khắc phục một upstream chậm.

Bài học giải thích cơ chế, cách phối hợp các chỉ thị, ảnh hưởng của HTTP keepalive và TLS, cùng cách đo hiệu năng bằng một lab có thể lặp lại.

Sau bài học, người học có thể:

1. Giải thích sendfile và lợi ích của việc tránh vòng đọc/ghi qua user space.
2. Phân biệt TCP_NOPUSH/TCP_CORK với TCP_NODELAY và Nagle algorithm.
3. Giải thích vì sao tcp_nopush chỉ có ý nghĩa khi sendfile được dùng.
4. Hiểu các giai đoạn Nginx bật TCP_NODELAY trên kết nối HTTP.
5. Cấu hình sendfile, tcp_nopush, tcp_nodelay và sendfile_max_chunk đúng context.
6. Phân biệt đường truyền file tĩnh với response được tạo động hoặc proxy.
7. Nhận biết ảnh hưởng của TLS, HTTP/2, HTTP/3 và network offload.
8. Đo throughput, latency, packetization và CPU trước/sau khi thay đổi cấu hình.
9. Chẩn đoán trường hợp bật tối ưu nhưng không cải thiện hoặc làm tăng độ trễ.

## 2. sendfile hoạt động như thế nào?

### 2.1. Đường truyền truyền thống qua user space

Nếu ứng dụng đọc file bằng read rồi gửi dữ liệu bằng write, đường đi khái quát có thể là:

```text
Disk / page cache
       |
       | read()
       v
Kernel buffer
       |
       | copy to user space
       v
NGINX worker buffer
       |
       | write()/send()
       v
Kernel socket buffer
       |
       v
TCP/IP stack -> NIC -> Client
```

Dữ liệu có thể được copy qua nhiều vùng nhớ và cần nhiều lần chuyển giữa kernel với user space. Hệ điều hành vẫn có thể dùng page cache nên không nhất thiết đọc đĩa vật lý ở mỗi request, nhưng worker vẫn phải xử lý các bước đọc và ghi dữ liệu.

### 2.2. Đường truyền với sendfile

Với file phù hợp, Nginx có thể yêu cầu kernel chuyển dữ liệu từ file descriptor tới socket:

```text
Disk / page cache
       |
       | sendfile(file_fd, socket_fd, ...)
       v
Kernel socket path
       |
       v
TCP/IP stack -> NIC -> Client
```

Lợi ích thường gặp:

- Giảm copy dữ liệu qua user space.
- Giảm số thao tác read/write do worker thực hiện.
- Giảm CPU cho workload truyền file lớn.
- Tận dụng page cache của kernel.
- Giải phóng worker khỏi việc tự copy từng khối dữ liệu giữa các buffer.

Đây thường được gọi là zero-copy path ở mức ứng dụng, nhưng không nên hiểu là dữ liệu không đi qua bất kỳ bước copy hoặc xử lý nào trong kernel, driver, NIC hay thiết bị. Kết quả phụ thuộc OS, filesystem, driver, socket và giao thức.

### 2.3. Bật sendfile trong Nginx

Chỉ thị:

```nginx
sendfile on;
```

có thể đặt trong **http**, **server** hoặc **location** context. Ví dụ:

```nginx
http {
    sendfile on;

    server {
        listen 8080;
        server_name files.lab.test;

        root /srv/www/site;
    }
}
```

Mặc định của sendfile là **off**. Có thể bật ở http context để áp dụng rộng, rồi ghi đè ở server hoặc location nếu một route có đặc tính khác.

Nếu một response được tạo hoàn toàn trong memory bởi ứng dụng, sendfile không biến dữ liệu động thành file. Với response proxy được buffer xuống temporary file hoặc response được đọc từ cache file, khả năng dùng sendfile phụ thuộc đường xử lý cụ thể của Nginx.

### 2.4. sendfile không đồng nghĩa mọi request đều nhanh hơn

Lợi ích lớn nhất thường thấy khi phục vụ file lớn hoặc nhiều file tĩnh. Với response nhỏ, bottleneck có thể là:

- Thời gian xử lý ứng dụng.
- TLS handshake hoặc mã hóa.
- Round trip và network latency.
- Database hoặc upstream.
- CPU, memory pressure hoặc context switching.
- Browser hoặc client nhận dữ liệu chậm.

Nếu workload chủ yếu là JSON nhỏ do ứng dụng tạo ra, bật sendfile có thể gần như không thay đổi kết quả.

### 2.5. sendfile_max_chunk

Chỉ thị:

```nginx
sendfile_max_chunk 2m;
```

giới hạn lượng dữ liệu được chuyển trong một lần gọi sendfile. Mục tiêu là tránh một kết nối nhanh chiếm worker quá lâu khi đang truyền file lớn, để worker có cơ hội phục vụ các connection khác.

Giá trị mặc định là **2m** từ Nginx 1.21.4. Các phiên bản cũ có mặc định khác; kiểm tra tài liệu đúng phiên bản đang triển khai.

Đây không phải giới hạn tổng kích thước file hay tốc độ truyền của client. Một file 100 MB vẫn có thể được truyền qua nhiều lần gọi sendfile.

## 3. TCP và cách dữ liệu được gom thành packet

### 3.1. TCP là byte stream

TCP cung cấp một luồng byte có thứ tự. Ranh giới của các lần write từ ứng dụng không được bảo toàn thành ranh giới message ở phía nhận.

Một lần ghi 1 KB có thể được gom với lần ghi tiếp theo, chia thành nhiều segment hoặc kết hợp với dữ liệu khác tùy stack, congestion window, MSS, buffering và trạng thái socket.

Vì vậy không nên suy luận:

- Một lần write tương ứng đúng một TCP packet.
- Một TCP packet tương ứng một HTTP response.
- Một header HTTP luôn nằm trong một packet chỉ vì bật một chỉ thị.
- Packet capture trên loopback phản ánh chính xác packet trên NIC vật lý.

### 3.2. MSS, MTU và segmentation

- **MTU** là kích thước tối đa của packet trên một link.
- **MSS** là lượng TCP payload tối đa trong một segment, thường nhỏ hơn MTU do IP/TCP headers.
- **Segmentation** chia dữ liệu lớn thành các segment phù hợp.
- **GSO/TSO** có thể cho phép kernel hoặc NIC chia dữ liệu thành segment ở giai đoạn muộn.
- **GRO/LRO** có thể gộp packet khi nhận.

Các tính năng offload làm packet capture tại một điểm có thể hiển thị đơn vị lớn hơn segment thực tế trên đường truyền. Khi phân tích packetization, phải biết capture ở host, loopback hay interface vật lý và offload nào đang bật.

### 3.3. Nagle algorithm

Nagle algorithm được thiết kế để giảm các TCP segment nhỏ. Khi đã có dữ liệu chưa được xác nhận, TCP có thể giữ các đoạn nhỏ mới phát sinh cho tới khi ACK tới hoặc có đủ dữ liệu để gửi một segment lớn hơn.

Điều này có thể giảm overhead packet nhưng đôi khi tăng latency cho ứng dụng gửi các message nhỏ và cần phản hồi nhanh.

Ví dụ một ứng dụng gửi header nhỏ rồi gửi một phần dữ liệu sau đó. Nếu lần gửi tiếp theo phải chờ ACK của dữ liệu trước, ứng dụng có thể thấy độ trễ không cần thiết.

### 3.4. TCP_NODELAY

TCP_NODELAY tắt Nagle algorithm cho socket. Khi bật, stack không giữ các lần ghi nhỏ chỉ vì đang có dữ liệu chưa được ACK; dữ liệu có thể được gửi sớm hơn.

Trong Nginx:

```nginx
tcp_nodelay on;
```

Mặc định là **on**. Chỉ thị thuộc **http**, **server** và **location** context.

Tài liệu Nginx mô tả TCP_NODELAY được bật khi connection chuyển sang trạng thái keepalive; ngoài ra nó được bật cho SSL connections, unbuffered proxying và WebSocket proxying. Hành vi cụ thể còn phụ thuộc loại connection và phiên bản.

TCP_NODELAY có thể giảm độ trễ của dữ liệu nhỏ, nhưng cũng có thể tạo nhiều segment nhỏ hơn, tăng packet rate, interrupt và overhead ở các tầng mạng.

### 3.5. TCP_NODELAY không đảm bảo một write thành một packet

Bật TCP_NODELAY chỉ thay đổi chính sách Nagle của socket. Kernel vẫn có thể:

- Gộp hoặc chia dữ liệu theo các cơ chế khác.
- Chờ điều kiện gửi do flow control hoặc congestion control.
- Dùng GSO/TSO và các offload.
- Bị giới hạn bởi socket buffer hoặc receiver window.

Do đó, không dùng packet count đơn lẻ làm bằng chứng rằng TCP_NODELAY tốt hơn. Phải đo latency phía client, throughput, CPU và packet rate cùng lúc.

## 4. tcp_nopush và TCP_CORK/TCP_NOPUSH

### 4.1. Vấn đề khi gửi header và file body

Khi phục vụ file tĩnh, Nginx gửi HTTP response headers rồi gửi body file. Nếu dữ liệu bị chia thành nhiều lần gửi nhỏ, header và phần đầu body có thể tạo thêm packet hoặc overhead.

Với file lớn, mục tiêu thường là:

- Gom response headers hợp lý.
- Gửi body thành các đoạn lớn hơn, tận dụng MSS.
- Tránh tạo nhiều packet nhỏ không cần thiết.
- Giữ worker có cơ hội phục vụ connection khác.

### 4.2. tcp_nopush

Chỉ thị:

```nginx
tcp_nopush on;
```

cho phép Nginx dùng cơ chế tương ứng **TCP_CORK** trên Linux và **TCP_NOPUSH** trên FreeBSD.

Nó cho phép Nginx gửi response header trong một packet và gửi phần đầu file trong các packet phù hợp hơn khi dùng sendfile. Chỉ thị này chỉ có hiệu lực khi sendfile được sử dụng.

Mặc định là **off**. Context: **http**, **server**, **location**.

### 4.3. TCP_CORK trên Linux

TCP_CORK có thể trì hoãn việc phát các frame chưa đầy đủ trong một khoảng thời gian hoặc cho tới khi socket được uncork, giúp ứng dụng gom header và payload trước khi truyền.

Nginx dùng cơ chế này trong đường phục vụ file để giảm packet nhỏ. Kernel vẫn có quy tắc flush và các điều kiện riêng; không nên hiểu cork là giữ dữ liệu vô thời hạn.

### 4.4. TCP_NOPUSH trên FreeBSD

FreeBSD cung cấp tùy chọn TCP_NOPUSH với mục tiêu tương tự cho việc gom header và file data. Chi tiết triển khai khác Linux, nên không giả định hai hệ điều hành có cùng mọi giới hạn hoặc timing.

### 4.5. Khi nào tcp_nopush có ích?

Có thể hữu ích khi:

- Nginx phục vụ nhiều file tĩnh.
- File body đủ lớn để việc gom dữ liệu có ý nghĩa.
- sendfile đang bật và được dùng trên connection.
- Packet rate hoặc CPU overhead là một phần của bottleneck.

Ít hữu ích hơn khi:

- Response rất nhỏ.
- Nội dung được tạo động theo từng đoạn.
- sendfile tắt hoặc không áp dụng cho đường truyền.
- Bottleneck nằm ở ứng dụng, TLS, disk hoặc network.

## 5. Phối hợp tcp_nopush và tcp_nodelay

### 5.1. Hai chỉ thị có mục tiêu khác nhau

| Chỉ thị | Cơ chế | Mục tiêu chính | Trade-off |
| --- | --- | --- | --- |
| sendfile | Kernel file-to-socket transfer | Giảm copy qua user space | Phụ thuộc file path, OS và TLS |
| tcp_nopush | TCP_CORK/TCP_NOPUSH | Gom header và file data | Có thể trì hoãn dữ liệu nhỏ trong giai đoạn cork |
| tcp_nodelay | TCP_NODELAY | Tránh Nagle giữ dữ liệu nhỏ | Có thể tăng packet nhỏ và overhead |

### 5.2. Có thể bật đồng thời

Một cấu hình phổ biến cho file tĩnh:

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
}
```

Không nên nghĩ **tcp_nopush on** và **tcp_nodelay on** mâu thuẫn tuyệt đối. Chúng điều khiển hai cơ chế khác nhau. Nginx sử dụng các tùy chọn theo giai đoạn gửi dữ liệu và trạng thái connection; TCP_CORK/TCP_NOPUSH có thể điều tiết việc phát dữ liệu trong khi TCP_NODELAY ảnh hưởng Nagle.

Mục tiêu là gom file data khi thích hợp nhưng vẫn cho phép gửi dữ liệu nhỏ có độ trễ thấp ở những giai đoạn cần thiết.

### 5.3. Không phải bộ ba tối ưu cho mọi workload

Một website phục vụ file tải xuống lớn có profile khác API trả JSON nhỏ, WebSocket hoặc streaming. Hãy chọn cấu hình dựa trên loại response và đo thực tế.

Ví dụ:

- File tĩnh lớn: thử sendfile và tcp_nopush.
- Response nhỏ qua keepalive: tcp_nodelay thường phù hợp với mặc định.
- WebSocket: cần latency thấp và Nginx có hành vi TCP_NODELAY phù hợp.
- Streaming: buffering và flush behavior của ứng dụng có thể quan trọng hơn việc chỉ đổi TCP_NODELAY.
- HTTP/3: không dùng TCP, nên các tùy chọn TCP này không điều khiển QUIC transport.

## 6. Context, giá trị mặc định và cách ghi đè

### 6.1. Bảng chỉ thị

| Directive | Default | Context | Điều kiện/ghi chú |
| --- | --- | --- | --- |
| sendfile | off | http, server, location | Bật sendfile system call khi đường truyền file hỗ trợ |
| sendfile_max_chunk | 2m từ 1.21.4 | http, server, location | Giới hạn lượng dữ liệu mỗi lần sendfile |
| tcp_nopush | off | http, server, location | Chỉ có hiệu lực cùng sendfile; Linux/FreeBSD |
| tcp_nodelay | on | http, server, location | TCP_NODELAY trên các connection phù hợp |

### 6.2. Kế thừa cấu hình

Có thể cấu hình ở http context:

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;

    server {
        listen 8080;
        server_name static.example.test;

        location /downloads/ {
            root /srv/www;
        }

        location /special-stream/ {
            sendfile off;
            tcp_nopush off;
            tcp_nodelay on;
        }
    }
}
```

Các chỉ thị có thể được ghi đè ở context thấp hơn theo quy tắc cấu hình của Nginx. Khi một location có giá trị khác, hãy đọc cấu hình thực tế bằng **nginx -T** thay vì chỉ xem file server chính.

Không đặt các chỉ thị HTTP này trong **stream {}**. Chúng thuộc HTTP core module; TCP proxy ở stream context có các chỉ thị và semantics khác.

### 6.3. Cấu hình tối thiểu cho file tĩnh

```nginx
http {
    sendfile on;
    tcp_nopush on;
    tcp_nodelay on;
    sendfile_max_chunk 2m;

    server {
        listen 8080;
        server_name files.lab.test;

        root /srv/www/files;

        location / {
            try_files $uri =404;
        }
    }
}
```

Đây là điểm bắt đầu để benchmark, không phải kết luận rằng cấu hình này luôn nhanh nhất. Cần xác định file size, concurrency, TLS, filesystem và network path của workload thực.

## 7. Tác động của proxy buffering và response động

### 7.1. sendfile không điều khiển proxy buffering

Trong reverse proxy, **proxy_buffering** quyết định Nginx đọc response upstream vào buffer hay chuyển tiếp theo kiểu ít buffer hơn. **sendfile** điều khiển cách Nginx chuyển file tới client khi đường truyền file phù hợp.

Hai cơ chế không thay thế nhau.

Ví dụ proxy buffering mặc định thường bật:

```nginx
location /api/ {
    proxy_pass http://app_backend;
    proxy_buffering on;
}
```

Với endpoint streaming:

```nginx
location /events/ {
    proxy_pass http://app_backend;
    proxy_buffering off;
}
```

Tắt buffering có thể giúp dữ liệu từ upstream tới client sớm hơn, nhưng cũng khiến Nginx gắn với tốc độ đọc của client lâu hơn và có thể tăng số connection/resource đang giữ. Phải chọn theo semantics của route.

### 7.2. File tĩnh và response động

| Loại response | sendfile | tcp_nopush | tcp_nodelay |
| --- | --- | --- | --- |
| File lớn từ disk | Có thể mang lại lợi ích rõ | Có thể giúp gom header/body | Vẫn hữu ích ở giai đoạn connection phù hợp |
| CSS/JS/ảnh nhỏ | Có thể dùng | Lợi ích có thể nhỏ | Mặc định thường phù hợp |
| JSON do ứng dụng tạo | Thường không phải đường sendfile trực tiếp | Không nên kỳ vọng lợi ích đáng kể | Có thể ảnh hưởng độ trễ nhỏ tùy connection |
| Proxy response buffer trong memory | Phụ thuộc đường xử lý | Phụ thuộc sendfile có dùng không | Theo trạng thái socket |
| Proxy response được ghi ra temp/cache file | Có thể dùng tùy đường xử lý | Có thể có tác dụng nếu sendfile dùng | Theo trạng thái socket |
| WebSocket | Không phải tối ưu chính | Không phải tối ưu chính | Độ trễ dữ liệu nhỏ cần được xem xét |
| HTTP/3 | Không áp dụng TCP option | Không áp dụng | Không áp dụng |

### 7.3. Streaming cần flush có chủ đích

Ứng dụng streaming có thể ghi từng phần nhỏ. Nginx buffering, upstream buffering, framework flush, TLS record và TCP policy đều có thể ảnh hưởng lúc client nhận dữ liệu.

Nếu cần gửi event theo thời gian thực:

- Thiết kế application flush rõ ràng.
- Kiểm tra proxy_buffering.
- Kiểm tra header X-Accel-Buffering nếu backend sử dụng.
- Kiểm tra heartbeat và timeout.
- Đo thời gian từ lúc backend write tới lúc client nhận.
- Không coi mỗi lần res.write() là một packet hoặc một event chắc chắn tới ngay.

## 8. TLS, HTTP/2 và HTTP/3

### 8.1. TLS thêm bước mã hóa

Với HTTPS, payload cần được mã hóa thành TLS records trước khi truyền. Đường truyền file thông thường bằng sendfile không tự động có nghĩa Nginx có thể chuyển file thẳng vào socket TLS mà bỏ qua mọi bước mã hóa.

Khả năng dùng sendfile trên TLS phụ thuộc Nginx version, TLS library, kernel, kTLS và cấu hình build. Một số phiên bản có hỗ trợ sendfile cho TLS thông qua tính năng chuyên biệt như **ssl_sendfile** khi các điều kiện tương thích được đáp ứng.

Không bật một chỉ thị TLS-specific chỉ vì thấy sendfile on trong http context. Kiểm tra tài liệu phiên bản và thử nghiệm trên đúng kernel/OpenSSL/build đang chạy.

### 8.2. HTTP/2 vẫn chạy trên TCP

HTTP/2 thường chạy trên TCP + TLS. TCP_NODELAY, TCP_CORK/TCP_NOPUSH vẫn thuộc transport TCP, nhưng HTTP/2 multiplex nhiều stream trên một connection và có flow control riêng.

Packetization ở TCP không đồng nhất với ranh giới HTTP/2 frame hoặc stream. Không dùng số packet để suy ra số HTTP/2 request.

### 8.3. HTTP/3 chạy trên QUIC/UDP

HTTP/3 dùng QUIC trên UDP, không dùng TCP. Vì vậy:

- TCP_NODELAY không điều khiển HTTP/3.
- TCP_CORK/TCP_NOPUSH không điều khiển HTTP/3.
- sendfile vẫn là khái niệm đường đọc file ở tầng hệ điều hành, nhưng cách tích hợp với QUIC/TLS phụ thuộc implementation khác.
- Phải đo và cấu hình transport QUIC theo cơ chế riêng.

## 9. Cách benchmark có kiểm soát

### 9.1. Xác định giả thuyết trước khi thay đổi

Ví dụ:

- Giả thuyết A: sendfile giảm CPU khi Nginx phục vụ file lớn.
- Giả thuyết B: tcp_nopush giảm packet nhỏ cho response file.
- Giả thuyết C: tcp_nodelay giảm thời gian nhận các chunk nhỏ trong một route streaming.

Không thay cả ba chỉ thị cùng lúc rồi kết luận chỉ thị nào tạo khác biệt.

### 9.2. Chỉ số cần đo

| Nhóm | Chỉ số |
| --- | --- |
| Throughput | MB/s, request/s, tổng byte truyền |
| Latency | time to first byte, p50, p95, p99, time total |
| CPU | CPU time, usage theo worker, system CPU |
| Memory | RSS, buffer usage, page cache pressure |
| Network | packets/s, bytes/s, retransmissions, RTT |
| Disk | read throughput, IOPS, page cache hit/miss nếu đo được |
| Nginx | active connections, request count, worker load |
| Backend | upstream latency và request rate nếu có proxy |

### 9.3. Thiết lập baseline

Ghi lại:

- Nginx version và build options.
- OS/kernel, filesystem và mount options.
- CPU, RAM, NIC và link speed.
- TLS có bật hay không.
- File size và số lượng file.
- Client ở cùng host, cùng LAN hay mạng xa.
- Số connection đồng thời.
- Cache trạng thái warm/cold.
- Cấu hình Nginx đầy đủ liên quan.

Nếu không ghi lại môi trường, kết quả benchmark khó so sánh hoặc tái tạo.

### 9.4. Thay một biến mỗi lần

Một ma trận đơn giản:

| Run | sendfile | tcp_nopush | tcp_nodelay | Mục tiêu |
| --- | --- | --- | --- | --- |
| A | off | off | on | Baseline |
| B | on | off | on | Đo tác động sendfile |
| C | on | on | on | Đo thêm tcp_nopush |
| D | on | on | off | Thử ảnh hưởng tcp_nodelay trong workload phù hợp |

Giữ nguyên client, file, concurrency, thời gian chạy và môi trường. Chạy mỗi cấu hình nhiều lần, so sánh median và phân vị thay vì dựa vào một lần đo.

Run D chỉ là phép thử có kiểm soát; tắt TCP_NODELAY có thể ảnh hưởng các trạng thái connection khác nhau và không phải phép đo cô lập hoàn hảo nếu workload không có các lần ghi nhỏ cần thiết.

### 9.5. Warm cache và cold cache

Lần đầu đọc file có thể cần lấy dữ liệu từ storage; những lần sau có thể được phục vụ từ kernel page cache. Vì vậy throughput của lần đầu và các lần sau có thể khác đáng kể.

Ghi rõ mỗi phép đo là warm hay cold. Không xóa page cache toàn máy trên môi trường production để làm benchmark. Nếu cần đo cold-cache, dùng máy lab riêng hoặc dataset lớn hơn RAM và ghi lại phương pháp.

### 9.6. Không benchmark chỉ bằng loopback

Loopback giúp lab dễ tái hiện nhưng không có NIC vật lý, link congestion hoặc network path thực. GSO/GRO và các đặc tính loopback có thể làm packet capture khác với traffic trên interface vật lý.

Để đánh giá packetization và throughput production, đo từ một client khác qua interface thật và ghi nhận link speed, RTT, offload, MTU.

## 10. Lab: phục vụ file tĩnh và streaming qua Nginx

Lab sử dụng Linux, Nginx, Node.js và curl. Tất cả listener chỉ bind vào loopback để không mở cổng thử nghiệm ra mạng ngoài.

### 10.1. Sơ đồ

```text
Static client
     |
     v
NGINX 127.0.0.1:18083
     |
     +---- /files/payload.bin ---> filesystem + sendfile
     |
     +---- /stream --------------> Node.js 127.0.0.1:3203
                                      |
                                      +-- small timed chunks
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18083 |
| Node.js streaming backend | 127.0.0.1:3203 |
| Static directory | /srv/nginx-io-lab |
| Host test | perf.lab.test |

### 10.2. Tạo file tĩnh

```bash
sudo mkdir -p /srv/nginx-io-lab/files
sudo dd if=/dev/zero of=/srv/nginx-io-lab/files/payload.bin bs=1M count=64 status=progress
sudo chmod 755 /srv/nginx-io-lab
sudo chmod 755 /srv/nginx-io-lab/files
sudo chmod 644 /srv/nginx-io-lab/files/payload.bin
```

File 64 MiB đủ lớn để quan sát đường truyền file. Với benchmark thực, có thể dùng file có nội dung thực tế và kích thước phù hợp workload.

### 10.3. Tạo Node.js streaming backend

Tạo file **stream-server.js**:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url !== "/stream") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.flushHeaders();

  let count = 0;
  const timer = setInterval(() => {
    count += 1;
    res.write("chunk " + count + " at " + Date.now() + "\n");

    if (count >= 20) {
      clearInterval(timer);
      res.end();
    }
  }, 100);

  res.on("close", () => clearInterval(timer));
});

server.listen(3203, "127.0.0.1", () => {
  console.log("stream backend listening on 127.0.0.1:3203");
});
```

Chạy:

```bash
node stream-server.js
```

Backend phát 20 chunk cách nhau khoảng 100 ms. Đây là mô hình minh họa để quan sát streaming; thời điểm client nhận từng chunk còn phụ thuộc buffering và TCP stack.

### 10.4. Cấu hình Nginx

Tạo file được include trong **http** context:

```nginx
upstream stream_lab_backend {
    server 127.0.0.1:3203;
}

server {
    listen 127.0.0.1:18083;
    server_name perf.lab.test;

    root /srv/nginx-io-lab;

    sendfile on;
    sendfile_max_chunk 2m;
    tcp_nopush on;
    tcp_nodelay on;

    location /files/ {
        try_files $uri =404;
        default_type application/octet-stream;
    }

    location = /stream {
        proxy_pass http://stream_lab_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 10s;
    }
}
```

Nếu file được include bên trong http context hiện có, không bọc thêm một khối http. Các chỉ thị sendfile/tcp_nopush/tcp_nodelay có thể đặt trong server như ví dụ; upstream phải nằm trong http context.

### 10.5. Kiểm tra cấu hình

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Xác nhận Nginx bind loopback ở port 18083 và Node.js ở port 3203. Chỉ reload sau khi nginx -t thành công.

### 10.6. Đo tải file

Chạy:

```bash
curl --noproxy '*' -o /dev/null --resolve 'perf.lab.test:18083:127.0.0.1' -w 'code=%{http_code} bytes=%{size_download} speed=%{speed_download}Bps ttfb=%{time_starttransfer}s total=%{time_total}s\n' http://perf.lab.test:18083/files/payload.bin
```

Lặp lại nhiều lần để quan sát sự khác nhau giữa lần đọc đầu và lần đọc warm page cache. Ghi lại status, byte, speed, time to first byte và total time.

Thử tải đồng thời bằng công cụ benchmark có sẵn, ví dụ:

```bash
wrk -t2 -c20 -d30s http://perf.lab.test:18083/files/payload.bin
```

Điều chỉnh concurrency theo năng lực lab. Không lấy một kết quả từ loopback làm kết luận cho mạng production.

### 10.7. So sánh sendfile on và off

Giữ nguyên mọi cấu hình, chỉ thay:

```nginx
sendfile on;
```

thành:

```nginx
sendfile off;
```

Sau mỗi lần đổi, chạy nginx -t rồi reload. Thực hiện nhiều lượt tải với cùng file, cùng concurrency và cùng trạng thái page cache. So sánh throughput, CPU và latency.

Nếu không thấy khác biệt, có thể workload đang bị giới hạn bởi loopback, CPU khác, client, page cache hoặc file quá nhỏ. Điều đó không chứng minh sendfile vô ích trong workload khác.

### 10.8. So sánh tcp_nopush

Giữ **sendfile on**. Thử hai cấu hình:

```nginx
tcp_nopush off;
```

và:

```nginx
tcp_nopush on;
```

Quan sát packet count, packet size và CPU trên interface phù hợp. Vì loopback có thể chịu ảnh hưởng của offload và không phản ánh packet trên NIC thật, phép đo packetization tốt hơn nên chạy từ client khác qua interface vật lý.

Nếu sendfile off, tcp_nopush không có tác dụng theo mục đích của chỉ thị này.

### 10.9. Quan sát streaming và tcp_nodelay

Gọi:

```bash
curl --noproxy '*' -N --resolve 'perf.lab.test:18083:127.0.0.1' http://perf.lab.test:18083/stream
```

Kỳ vọng thấy các dòng chunk được in dần thay vì đợi toàn bộ body. So sánh khi **tcp_nodelay on** và **off**, giữ **proxy_buffering off** và backend giống nhau.

Dùng đồng hồ ở client hoặc packet capture để quan sát thời gian giữa các chunk. Một lần res.write không nhất thiết thành một TCP packet. Hãy kiểm tra thêm behavior của framework và Nginx buffering trước khi kết luận TCP_NODELAY gây ra khác biệt.

### 10.10. Packet capture

Trên Linux, có thể capture traffic loopback:

```bash
sudo tcpdump -ni lo -s0 -w /tmp/nginx-io-lab.pcap 'tcp port 18083 or tcp port 3203'
```

Chạy một vài request rồi dừng capture bằng Ctrl+C. Đọc summary:

```bash
tcpdump -nn -r /tmp/nginx-io-lab.pcap
```

Để đánh giá packetization thực tế, lặp lại qua interface vật lý từ một client khác. Kiểm tra TSO/GSO/GRO và MTU; packet capture trên host có thể quan sát packet trước hoặc sau offload.

### 10.11. Quan sát socket và system call

Một số lệnh hữu ích:

```bash
ss -ti
ss -lntp
sudo nginx -V
```

Trên Linux có thể dùng strace/perf trong môi trường lab để quan sát sendfile system call và CPU. Attach vào đúng worker process, giới hạn thời gian đo và tránh bật tracing nặng trên production vì tracing có thể làm thay đổi latency.

## 11. Chẩn đoán và tối ưu theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Bật sendfile nhưng CPU không giảm | Workload không phải file path, TLS encryption hoặc bottleneck ở nơi khác | Xác định response source, đo system/user CPU và syscall |
| Tải file lớn không tăng throughput | NIC/link, disk, client hoặc congestion là bottleneck | Đo từ client khác, kiểm tra disk/network throughput |
| tcp_nopush không tạo khác biệt | sendfile không bật hoặc packet capture bị offload che khuất | Kiểm tra sendfile, interface và GSO/TSO/GRO |
| Response nhỏ bị trễ | Buffering, Nagle, upstream hoặc application flush | Đo TTFB, kiểm tra tcp_nodelay và proxy_buffering |
| Packet rate tăng sau tcp_nodelay | Nhiều lần ghi nhỏ được gửi sớm hơn | Đo packets/s, CPU và latency cùng lúc |
| Worker bị chiếm lâu bởi file lớn | Chunk sendfile lớn hoặc connection/client chậm | Kiểm tra sendfile_max_chunk, active connections |
| File qua HTTPS không cải thiện | TLS encryption path không dùng sendfile thông thường | Kiểm tra kTLS/TLS sendfile support của build |
| HTTP/3 không đổi khi sửa tcp_nodelay | QUIC không dùng TCP | Xác nhận protocol và đo QUIC transport riêng |
| Tốc độ lần đầu thấp, lần sau cao | Page cache warm sau lần đầu | Ghi rõ cold/warm và trạng thái filesystem cache |
| Loopback packet capture cho segment rất lớn | GSO/GRO hoặc đặc tính loopback | Capture trên interface vật lý, kiểm tra offload |
| Streaming vẫn dồn chunk cuối | proxy buffering hoặc ứng dụng chưa flush | Kiểm tra proxy_buffering, flushHeaders và client -N |
| Thay đổi config nhưng hành vi không đổi | Location/server ghi đè hoặc config khác được include | nginx -T và kiểm tra context được chọn |

### 11.1. Quy trình điều tra

1. Xác định request là file tĩnh, response proxy buffer hay dữ liệu ứng dụng tạo động.
2. Xác nhận Nginx thực sự nạp cấu hình mong muốn bằng nginx -T.
3. Kiểm tra file size, page cache và filesystem.
4. Đo baseline với cùng client, concurrency và protocol.
5. Thay một directive mỗi lần.
6. So sánh throughput, p95/p99, CPU, packet rate và retransmission.
7. Với TLS, xác định đường mã hóa và kTLS support.
8. Với HTTP/3, không áp dụng kết luận của TCP.
9. Ghi lại OS/kernel, Nginx build, NIC và offload trước khi kết luận.

### 11.2. Những lệnh kiểm tra

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V
sudo ss -ti
sudo ss -lntp
sudo tail -n 100 /var/log/nginx/error.log
```

nginx -T có thể hiển thị cấu hình nội bộ; kiểm duyệt trước khi chia sẻ. Lệnh tcpdump/strace/perf cần quyền phù hợp và có thể tạo overhead.

## 12. Nguyên tắc triển khai

- Bắt đầu từ workload thực: file lớn, file nhỏ, API, streaming hay WebSocket.
- Bật sendfile khi Nginx phục vụ file path tương thích và benchmark xác nhận lợi ích.
- Chỉ kỳ vọng tcp_nopush có tác dụng khi sendfile được dùng.
- Giữ tcp_nodelay mặc định on trừ khi có phép đo chứng minh thay đổi có lợi.
- Dùng sendfile_max_chunk để tránh một lần truyền quá lớn chiếm worker.
- Đo HTTPS riêng với HTTP thường; không suy diễn zero-copy TLS.
- Không dùng TCP option để tối ưu HTTP/3.
- Không thay nhiều chỉ thị cùng lúc khi benchmark.
- Đo từ client qua network path gần production; loopback chỉ là bước kiểm tra ban đầu.
- Theo dõi CPU, latency, throughput và packet rate; không chỉ nhìn một chỉ số.
- Giữ cấu hình theo từng workload, tránh copy một bộ thông số vào mọi location mà không kiểm thử.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| sendfile là zero-copy tuyệt đối từ disk tới NIC | Sai: nó giảm copy qua user space; kernel, driver, TLS hoặc NIC vẫn có thể xử lý/copy dữ liệu |
| sendfile tăng tốc mọi response | Sai: có lợi nhất cho file path phù hợp, không tăng tốc logic ứng dụng |
| tcp_nopush hoạt động độc lập với sendfile | Sai: Nginx chỉ dùng cơ chế này cùng sendfile |
| tcp_nopush và tcp_nodelay không thể bật cùng lúc | Sai: chúng điều khiển cơ chế khác nhau và Nginx sử dụng theo giai đoạn |
| tcp_nodelay tạo đúng một packet cho mỗi write | Sai: TCP segmentation, buffering và offload vẫn chi phối |
| TCP_NODELAY làm tăng throughput trong mọi trường hợp | Sai: có thể giảm latency nhưng tăng packet nhỏ và overhead |
| Một packet capture trên loopback phản ánh NIC | Sai: offload và loopback có thể làm quan sát khác biệt |
| sendfile on bảo đảm HTTPS cũng zero-copy | Sai: TLS cần mã hóa; khả năng sendfile phụ thuộc kTLS và build |
| tcp_nodelay tối ưu HTTP/3 | Sai: HTTP/3 dùng QUIC trên UDP, không dùng TCP |
| proxy_buffering off tương đương tcp_nodelay on | Sai: một chỉ thị điều khiển buffering proxy, một chỉ thị điều khiển TCP |
| sendfile_max_chunk giới hạn kích thước file | Sai: nó giới hạn lượng dữ liệu trong một lần gọi sendfile |
| TTFB thấp chứng minh throughput tốt | Sai: cần đo cả tổng thời gian, throughput và concurrency |

## 14. Bài tập thực hành

### Bài 1 — Mô tả đường truyền

Vẽ hai đường đi: đọc file bằng read/write và truyền file bằng sendfile. Chỉ ra các bước qua user space và kernel space, rồi giải thích vì sao sendfile có thể giảm CPU.

### Bài 2 — Phân biệt ba chỉ thị

Giải thích vai trò sendfile, tcp_nopush và tcp_nodelay. Cho một ví dụ workload phù hợp với từng chỉ thị và một tình huống chúng không tạo khác biệt đáng kể.

### Bài 3 — Tính chất packet

Một ứng dụng gọi write ba lần với payload 100 byte. Giải thích vì sao không thể kết luận phía nhận sẽ thấy đúng ba TCP packet. Nêu ảnh hưởng của Nagle, TCP_NODELAY, MSS và offload.

### Bài 4 — Cấu hình static server

Viết server Nginx phục vụ file từ một document root với sendfile on, tcp_nopush on, tcp_nodelay on và sendfile_max_chunk 2m. Giải thích context của từng chỉ thị.

### Bài 5 — Streaming response

Tạo backend gửi 20 chunk nhỏ theo chu kỳ. Cấu hình proxy_buffering off và đo thời gian client nhận từng chunk. So sánh tcp_nodelay on/off và giải thích giới hạn của phép đo.

### Bài 6 — Benchmark sendfile

Đo tải file lớn với sendfile on và off. Giữ nguyên concurrency, file và trạng thái page cache. Báo cáo throughput, CPU, TTFB, p95 và tổng thời gian.

### Bài 7 — tcp_nopush và packet capture

So sánh tcp_nopush on/off khi sendfile bật. Capture trên interface phù hợp, xem kích thước segment và giải thích tác động của GSO/TSO/GRO.

### Bài 8 — TLS và HTTP/3

Giải thích vì sao kết quả benchmark HTTP thường không thể áp dụng trực tiếp cho HTTPS hoặc HTTP/3. Nêu các thành phần cần xác minh trước khi tối ưu.

### Bài 9 — Phân tích bottleneck

Một file 100 MB được tải ở throughput thấp dù sendfile on. Lập danh sách giả thuyết và thứ tự kiểm tra: disk, page cache, CPU, NIC, client, RTT, congestion và TLS.

### Tiêu chí nghiệm thu

- Giải thích đúng cơ chế sendfile và giới hạn của zero-copy.
- Phân biệt TCP_NOPUSH/TCP_CORK với TCP_NODELAY/Nagle.
- Hiểu điều kiện tcp_nopush cần sendfile.
- Cấu hình đúng context và giá trị mặc định của các directive.
- Phân biệt file tĩnh, response động và proxy buffering.
- Nhận biết giới hạn TLS, HTTP/2, HTTP/3 và offload.
- Thiết kế benchmark có baseline và chỉ thay một biến mỗi lần.
- Đo throughput, latency, CPU và packet rate.
- Chẩn đoán được trường hợp cấu hình không tạo cải thiện.

## 15. Tài liệu tham khảo chính thức

- [NGINX Core Module — sendfile](https://nginx.org/en/docs/http/ngx_http_core_module.html#sendfile): bật/tắt sendfile.
- [NGINX Core Module — sendfile_max_chunk](https://nginx.org/en/docs/http/ngx_http_core_module.html#sendfile_max_chunk): giới hạn dữ liệu trong một lần gọi sendfile.
- [NGINX Core Module — tcp_nopush](https://nginx.org/en/docs/http/ngx_http_core_module.html#tcp_nopush): TCP_NOPUSH/TCP_CORK cho file transfer.
- [NGINX Core Module — tcp_nodelay](https://nginx.org/en/docs/http/ngx_http_core_module.html#tcp_nodelay): TCP_NODELAY trên connection.
- [NGINX HTTP Proxy Module — proxy_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering): buffering response từ upstream.
- [Linux sendfile(2)](https://man7.org/linux/man-pages/man2/sendfile.2.html): system call truyền dữ liệu giữa file descriptor.
- [Linux tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP_NODELAY và TCP_CORK.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): đặc tả TCP.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 trên TCP.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP/3 trên QUIC.
