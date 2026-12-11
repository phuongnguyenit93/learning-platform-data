# Slow Client, kết nối nhàn rỗi và cạn tài nguyên

Một TCP server có thể bị cạn tài nguyên dù lưu lượng dữ liệu và CPU không cao. Nguyên nhân là nhiều client mở kết nối rồi gửi request rất chậm, đọc response rất chậm hoặc giữ kết nối nhàn rỗi trong thời gian dài. Mỗi kết nối có thể giữ socket, trạng thái TCP trong kernel, file descriptor, buffer và trạng thái ứng dụng. Nếu server dùng mô hình một thread cho mỗi kết nối, nó còn giữ thêm thread và stack cho từng client.

Nhóm tình huống này thường được gọi là **slow-client problem**. Khi bị khai thác có chủ đích, một biến thể nổi tiếng là **Slowloris**: client hoàn tất TCP handshake rồi gửi HTTP header từng phần với khoảng nghỉ đủ ngắn để tránh timeout nhàn rỗi, khiến server tiếp tục giữ kết nối chờ request hoàn chỉnh. Các biến thể khác gửi body rất chậm hoặc đọc response rất chậm. Kết quả là server giữ nhiều tài nguyên cho những kết nối tạo ra rất ít công việc hữu ích.

Phòng vệ cần kết hợp timeout theo từng giai đoạn, deadline tổng thể, giới hạn kích thước và tốc độ, giới hạn kết nối đồng thời, hàng đợi có giới hạn, backpressure và giám sát. Chỉ tăng backlog hoặc timeout không giải quyết được vấn đề; timeout quá dài giữ tài nguyên lâu, còn timeout quá ngắn có thể loại nhầm người dùng trên mạng chậm.

## 1. Slow Client là gì?

Slow Client là client gửi hoặc nhận dữ liệu chậm đến mức server phải giữ connection và tài nguyên lâu hơn dự kiến. Nguyên nhân có thể vô tình, như mạng di động yếu hoặc thiết bị ngủ, hoặc có chủ ý nhằm làm cạn tài nguyên.

Các kiểu thường gặp:

- **Slow headers:** client mở kết nối nhưng gửi request line/header từng chút một, không kết thúc header bằng delimiter theo giao thức.
- **Slow body:** client khai báo body lớn rồi gửi từng phần rất chậm.
- **Slow reader:** client nhận response rất chậm hoặc ngừng đọc, khiến send buffer và luồng xử lý phía server bị giữ.
- **Idle keep-alive:** client giữ kết nối HTTP persistent nhưng không gửi request mới trong thời gian dài.
- **Kết nối nhàn rỗi ở tầng ứng dụng:** TCP connection vẫn tồn tại nhưng session hoặc giao thức ứng dụng không có hoạt động hữu ích.
- **TLS handshake chậm:** client bắt đầu kết nối bảo mật nhưng không hoàn tất handshake trong thời gian hợp lý, giữ state và có thể tiêu thụ CPU.

Slow Client không đồng nghĩa mọi kết nối chậm đều là tấn công. Chính sách phòng vệ phải giới hạn tài nguyên và thời gian theo cách vẫn hỗ trợ người dùng hợp lệ có RTT cao hoặc băng thông thấp.

## 2. Vì sao một kết nối chậm vẫn tiêu tốn tài nguyên?

Một kết nối TCP đã thiết lập có thể giữ nhiều tài nguyên ở cả kernel và ứng dụng:

| Tài nguyên | Vì sao bị giữ |
|---|---|
| Socket và TCP state | Kernel duy trì sequence number, ACK state, timer, congestion/flow state và thông tin peer |
| File descriptor/handle | Ứng dụng cần một descriptor/handle cho connected socket |
| Receive buffer | Byte client đã gửi nhưng ứng dụng chưa đọc hoặc chưa xử lý |
| Send buffer | Response đã tạo nhưng chưa được TCP stack gửi hết hoặc peer chưa nhận/đọc |
| Thread/stack | Thread-per-connection có thể block chờ dữ liệu hoặc chờ ghi |
| Request parser state | Server giữ header, body progress, framing và trạng thái xác thực đang dang dở |
| Application session | Session, context, lock, timer và tài nguyên downstream có thể gắn với connection |
| TLS state | Buffer, key state và tiến trình handshake hoặc record processing |

Một thread đang block trong `recv()` thường không chạy CPU liên tục, nhưng nó vẫn giữ stack, descriptor và state. Vì vậy, CPU thấp không chứng minh server còn đủ capacity. Nếu hàng nghìn connection giữ thread và socket, server có thể hết descriptor hoặc bộ nhớ trước khi CPU bão hòa.

Với mô hình event loop, một thread có thể quản lý nhiều socket, giảm chi phí thread-per-connection. Tuy vậy, mỗi socket vẫn giữ TCP state, buffer và metadata; event loop không làm cho số kết nối có thể tăng vô hạn.

## 3. Slowloris và các kiểu giữ connection

### Slow headers

HTTP server thường cần nhận đủ request line và header trước khi chuyển request cho ứng dụng. Nếu client gửi một header nhỏ mỗi vài giây và server chỉ áp dụng idle timeout dài, server có thể tiếp tục giữ connection. Nhiều kết nối như vậy có thể chiếm hết giới hạn connection hoặc thread.

### Slow body

Client có thể gửi header hợp lệ với Content-Length lớn, sau đó gửi body từng phần. Server phải quyết định có tiếp tục giữ connection và buffer hay không. Nếu không có giới hạn body size, read timeout và deadline tổng, một request có thể chiếm tài nguyên lâu.

### Slow reader

Server có thể tạo response nhanh nhưng client không đọc. TCP flow control sẽ dần làm giảm lượng dữ liệu có thể gửi khi receive window của client nhỏ hoặc đóng. Send queue của server có thể tích tụ; nếu handler dùng blocking write, thread có thể bị giữ khi buffer không còn chỗ.

### Idle keep-alive

HTTP keep-alive cho phép tái sử dụng một TCP connection cho nhiều request. Điều này giảm chi phí handshake và có thể cải thiện hiệu năng, nhưng mỗi kết nối nhàn rỗi vẫn có chi phí. Giữ idle connection quá lâu với giới hạn quá cao làm giảm capacity dành cho kết nối mới.

### Phân biệt với SYN flood

Slowloris thường giữ các kết nối **đã hoàn tất TCP handshake** ở trạng thái established và làm chậm trao đổi ứng dụng. SYN flood nhắm vào quá trình bắt tay và hàng đợi kết nối chưa hoàn tất (SYN queue). Hai kiểu tấn công có điểm quan sát và biện pháp xử lý khác nhau:

| Đặc điểm | Slow Client / Slowloris | SYN flood |
|---|---|---|
| Giai đoạn | Thường sau khi TCP handshake hoàn tất | Trong quá trình TCP handshake |
| State bị giữ | Established socket và state ứng dụng | Half-open/SYN state |
| Dấu hiệu | Nhiều connection lâu, request không hoàn chỉnh hoặc tốc độ byte rất thấp | SYN tăng mạnh, tỷ lệ handshake hoàn tất thấp |
| Phòng vệ chính | Header/body/read deadline, idle timeout, connection limits, proxy buffering | SYN protection/cookies, filtering và capacity của SYN queue |

Tăng SYN backlog không giải quyết trực tiếp Slowloris vì các kết nối mục tiêu đã có thể ở trạng thái established.

## 4. Idle keep-alive: lợi ích và chi phí

Giữ TCP connection để tái sử dụng có lợi khi client gửi nhiều request đến cùng server:

- Tránh lặp lại TCP handshake cho từng request.
- Có thể tái sử dụng TLS session/connection và giảm chi phí mã hóa thiết lập.
- Giảm packet và độ trễ cho request tiếp theo.

Nhưng server cần đặt giới hạn:

- Thời gian giữ idle connection.
- Số connection tối đa toàn server.
- Số connection tối đa theo client, tenant hoặc identity khi phù hợp.
- Số request được xử lý trên một connection nếu giao thức cần giới hạn.
- Thời gian tối đa một request có thể tồn tại.

Không nên chỉ giới hạn theo IP mà không cân nhắc NAT và proxy. Nhiều người dùng hợp lệ có thể cùng xuất hiện dưới một public IP; giới hạn quá thấp theo IP có thể chặn nhầm cả văn phòng, trường học hoặc mạng di động.

## 5. Timeout theo giai đoạn và absolute deadline

Một timeout đơn lẻ thường không đủ. Server nên kiểm soát các giai đoạn riêng:

| Giai đoạn | Giới hạn cần cân nhắc | Mục tiêu |
|---|---|---|
| TCP handshake | SYN/connection timeout ở kernel, load balancer hoặc firewall | Hạn chế state bắt tay tồn tại quá lâu |
| TLS handshake | Handshake deadline và giới hạn concurrent handshakes | Không giữ tài nguyên TLS vô thời hạn |
| Request line/header | Header read timeout và header size limit | Chặn header gửi nhỏ giọt hoặc quá lớn |
| Request body | Body read timeout, maximum body size và minimum data rate nếu phù hợp | Tránh body kéo dài vô hạn |
| Xử lý nghiệp vụ | Application deadline và timeout cho database/downstream | Giới hạn thời gian request giữ worker |
| Gửi response | Write timeout và response size limit | Tránh slow reader giữ handler vô hạn |
| Keep-alive idle | Idle timeout và connection cap | Thu hồi connection không có request |

### Inactivity timeout khác total deadline

Một inactivity timeout giới hạn thời gian không có byte mới giữa hai lần đọc. Nó giúp loại client im lặng, nhưng client có thể gửi một byte ngay trước khi timeout hết rồi tiếp tục chờ. Như vậy, một request vẫn có thể kéo dài rất lâu dù mỗi khoảng nghỉ đều ngắn hơn inactivity timeout.

**Absolute deadline** giới hạn tổng thời gian từ lúc bắt đầu một giai đoạn đến lúc hoàn tất. Ví dụ, server có thể cho request header tối đa 10 giây tổng cộng, dù client có gửi byte rải rác trong khoảng đó. Với body lớn, deadline có thể phụ thuộc kích thước được phép và mức dữ liệu tối thiểu cần nhận.

Mã giả:

```text
deadline = request_start + max_request_duration

while not request_complete:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        reject_and_close()
    read_timeout = min(idle_timeout, remaining)
    read_next_chunk(timeout=read_timeout)
```

Nên dùng đồng hồ monotonic để tính thời gian trôi qua; đồng hồ hệ thống có thể thay đổi do đồng bộ thời gian. Khi request chuyển qua proxy và nhiều service, deadline cần được truyền hoặc tính lại sao cho tổng thời gian không bị nhân lên ở mỗi hop.

## 6. Giới hạn kích thước, tốc độ và số lượng

Timeout cần đi cùng giới hạn tài nguyên. Các giới hạn phổ biến:

- **Header size:** giới hạn tổng byte header và số lượng header field.
- **Body size:** giới hạn kích thước request body; kiểm tra cả Content-Length và cơ chế streaming/chunked.
- **Minimum receive rate:** với body đủ lớn, yêu cầu tốc độ nhận trung bình tối thiểu trong một cửa sổ thời gian, có dung sai cho burst và jitter.
- **Connection cap:** giới hạn số connection đồng thời toàn server.
- **Per-identity/per-tenant cap:** giới hạn theo tài khoản, API key hoặc tenant sau khi xác thực.
- **Request concurrency:** giới hạn số request đang xử lý trên một connection hoặc identity.
- **Queue bound:** giới hạn số request và tổng byte đang chờ trong memory.
- **Response size/write deadline:** giới hạn dữ liệu và thời gian gửi đến client chậm.

Không phải mọi giới hạn đều nên dùng đồng thời hoặc cùng một giá trị. Ví dụ, một API upload file hợp lệ cần body lớn và thời gian truyền dài hơn API JSON nhỏ. Hãy áp dụng policy theo endpoint, loại client và yêu cầu nghiệp vụ.

## 7. Reverse proxy và load balancer

Reverse proxy có thể giúp bảo vệ application server bằng cách:

- Nhận kết nối Internet ở lớp biên và áp dụng giới hạn header/body/idle.
- Buffer request body trước khi chuyển tiếp, nếu workload và cấu hình cho phép.
- Dùng connection pool và giới hạn số kết nối đến backend.
- Đặt timeout riêng giữa client-proxy và proxy-backend.
- Giới hạn request rate, concurrent request và kích thước payload.
- Từ chối sớm client vi phạm policy trước khi chiếm worker ở backend.

Proxy không loại bỏ rủi ro hoàn toàn. Proxy cũng phải giữ socket, buffer và state; nếu timeout và connection limits ở proxy quá rộng, chính proxy có thể bị cạn tài nguyên. Cần bảo vệ mọi hop, gồm edge load balancer, reverse proxy, application server và downstream service.

### Buffering và streaming

Request buffering có thể tách tốc độ client khỏi tốc độ backend: proxy nhận body trước rồi mới chuyển tiếp, giúp backend không phải giữ worker trong lúc client gửi chậm. Nhưng buffering tiêu thụ RAM hoặc disk và có thể tăng latency. Với streaming media hoặc upload cần xử lý từng phần, buffering toàn bộ có thể không phù hợp.

Response buffering có thể giúp backend giải phóng worker sớm sau khi tạo response, nhưng proxy vẫn phải quản lý client đọc chậm và giới hạn buffer. Hãy chọn buffering theo semantics của ứng dụng, không bật một cách máy móc.

## 8. Ví dụ cấu hình giới hạn ở Nginx

Ví dụ dưới đây minh họa một số directive thường dùng cho HTTP server. Giá trị chỉ là điểm bắt đầu cho môi trường thử nghiệm; cần điều chỉnh theo kích thước request, RTT, tốc độ client và yêu cầu sản phẩm.

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=perip:10m;

    server {
        listen 443 ssl;

        client_header_timeout 10s;
        client_body_timeout   15s;
        send_timeout          15s;
        keepalive_timeout     15s;
        client_max_body_size  10m;

        limit_conn perip 20;
    }
}
```

Ý nghĩa:

- client_header_timeout: giới hạn thời gian đọc request header.
- client_body_timeout: giới hạn khoảng thời gian giữa hai lần đọc body liên tiếp; đây không phải deadline tổng cho toàn body.
- send_timeout: giới hạn khoảng thời gian giữa hai lần ghi response liên tiếp đến client; không phải tổng thời gian truyền toàn response.
- keepalive_timeout: giới hạn thời gian connection keep-alive được giữ nhàn rỗi.
- client_max_body_size: giới hạn kích thước request body.
- limit_conn: giới hạn số connection theo key đã định nghĩa; cần hiểu cách module đếm request/connection của phiên bản và giao thức đang dùng.

Nginx có các directive và semantics cụ thể theo phiên bản. Hãy kiểm tra tài liệu phiên bản đang chạy, thử cấu hình bằng nginx -t và theo dõi log trước khi triển khai. Giới hạn theo $binary_remote_addr có thể gom nhiều người dùng sau NAT thành một key; cần cân nhắc proxy trusted và identity ở tầng ứng dụng.

## 9. Ví dụ giới hạn thời gian trong ứng dụng

Ứng dụng cần phân biệt socket read timeout với deadline tổng của request. Ví dụ Python socket.settimeout(5) giới hạn thời gian chờ cho một thao tác socket; nếu client gửi một phần dữ liệu trước mỗi lần timeout, vòng lặp đọc có thể chạy lâu hơn 5 giây tổng cộng.

Mã giả xử lý framing với deadline:

```python
import time

def read_request(sock, max_header_bytes, total_seconds):
    deadline = time.monotonic() + total_seconds
    header = bytearray()

    while b"\r\n\r\n" not in header:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("header deadline exceeded")

        sock.settimeout(min(2.0, remaining))
        chunk = sock.recv(1024)
        if not chunk:
            raise ConnectionError("peer closed before header completed")

        header.extend(chunk)
        if len(header) > max_header_bytes:
            raise ValueError("header too large")

    return bytes(header)
```

Đây là ví dụ minh họa deadline tổng cho header; server thật cần xử lý phần body, byte dư sau delimiter, parser HTTP đúng chuẩn, TLS, cancellation và cleanup. Không nên tự viết HTTP parser cho production nếu có thư viện server đã được kiểm chứng.

## 10. TCP keepalive, HTTP keep-alive và application timeout

Ba khái niệm dễ bị nhầm:

| Cơ chế | Lớp | Mục đích |
|---|---|---|
| TCP keepalive | TCP/kernel | Thăm dò peer trên một kết nối idle lâu để phát hiện peer không còn phản hồi; thời gian mặc định có thể rất dài |
| HTTP keep-alive | HTTP/application | Giữ TCP connection để tái sử dụng cho request tiếp theo |
| Application idle/request timeout | Ứng dụng hoặc proxy | Thu hồi connection/request không hoạt động hoặc xử lý quá lâu |

TCP keepalive không thay thế HTTP keep-alive timeout hay request deadline. Một client có thể phản hồi TCP keepalive nhưng vẫn giữ HTTP request chưa hoàn tất. Ngược lại, HTTP connection có thể được đóng theo idle policy dù TCP peer vẫn còn sống.

## 11. HTTP/2 và HTTP/3: giới hạn stream và connection

HTTP/2 multiplex nhiều stream trên một TCP connection. Một client có thể dùng ít TCP connection hơn nhưng mở nhiều stream đồng thời. Do đó, chỉ giới hạn số TCP connection có thể chưa đủ; server cần giới hạn concurrent streams, số request đang xử lý và tổng buffer theo connection/stream.

HTTP/2 vẫn chạy trên TCP, nên packet loss có thể làm chậm việc giao dữ liệu TCP cho toàn bộ connection dù các stream độc lập ở tầng HTTP. Server cần giới hạn stream và request queue để một connection không chiếm quá nhiều tài nguyên.

HTTP/3 chạy trên QUIC/UDP. QUIC có stream flow control và congestion control riêng, nhưng server vẫn phải giới hạn số connection, stream, handshake, buffer và thời gian xử lý. Dùng UDP không làm server miễn nhiễm slow-client hoặc resource exhaustion.

## 12. TLS handshake và tài nguyên trước xác thực

Kết nối TLS có thể tiêu thụ CPU và memory trước khi ứng dụng xác thực danh tính người dùng. Client chậm hoặc không hoàn tất handshake có thể giữ state và chiếm slot. Biện pháp:

- Đặt TLS handshake timeout ở load balancer/proxy/server nếu nền tảng hỗ trợ.
- Giới hạn concurrent handshakes và tốc độ tạo kết nối mới.
- Dùng cấu hình TLS hiện đại, tắt cipher/protocol không cần thiết theo policy.
- Tránh cấp phát buffer lớn trước khi biết kích thước request hợp lệ.
- Theo dõi số handshake bắt đầu, hoàn tất, thất bại và thời gian xử lý.

Không nên nhầm TLS handshake timeout với HTTP header timeout: chúng kiểm soát các giai đoạn khác nhau.

## 13. Admission control, backpressure và giới hạn queue

**Admission control** quyết định có nhận thêm connection hoặc request hay không dựa trên capacity hiện tại. **Backpressure** làm chậm hoặc dừng việc nhận thêm dữ liệu/công việc khi downstream không theo kịp.

Các điểm nên có giới hạn:

| Thành phần | Giới hạn ví dụ |
|---|---|
| Listener | Backlog và tốc độ accept |
| Edge proxy | Tổng connection, connection theo nguồn/identity |
| HTTP parser | Header bytes, header count, body bytes |
| Request handler | Concurrent request và absolute deadline |
| Worker pool | Số worker và bounded queue |
| Database/API client | Connection pool, request concurrency, timeout |
| Outbound response | Buffer bytes, write timeout và slow-consumer policy |

Queue không giới hạn chỉ trì hoãn thời điểm cạn tài nguyên. Khi đầy, hệ thống nên từ chối sớm với phản hồi retryable phù hợp (nếu đã parse được request), shed load hoặc đóng connection theo policy. Nếu client retry, cần Retry-After, exponential backoff, jitter và idempotency cho thao tác có tác dụng phụ.

## 14. Rate limit theo IP có giới hạn

Giới hạn theo địa chỉ IP dễ triển khai ở edge nhưng có thể gây false positive:

- Nhiều người dùng trong văn phòng hoặc mạng di động dùng chung một public IP.
- Proxy/CDN làm server chỉ nhìn thấy IP proxy nếu không cấu hình trusted forwarding đúng cách.
- IPv6 privacy addresses có thể thay đổi theo thời gian.
- Client có thể mở nhiều connection từ nhiều IP; per-IP limit không phải cơ chế xác thực.

Khi có identity đáng tin cậy, có thể kết hợp giới hạn theo user, API key, tenant, route và IP. Trước khi xác thực, chỉ dùng thông tin nguồn đã được proxy tin cậy chuyển tiếp đúng cách; không tin header X-Forwarded-For từ client bất kỳ.

## 15. Chẩn đoán Slow Client và cạn tài nguyên

Khi server có nhiều kết nối nhưng ít request hoàn tất, thu thập số liệu ở nhiều lớp:

| Chỉ số | Dấu hiệu cần tìm |
|---|---|
| Connection count theo state | Nhiều ESTABLISHED sống lâu, nhiều idle connection |
| Connection age | Kết nối tồn tại lâu hơn policy |
| Header/body progress | Nhiều request chưa hoàn tất hoặc tốc độ byte rất thấp |
| Thread count | Thread-per-connection tăng gần số connection |
| File descriptor/handle | Tiến gần giới hạn process |
| Socket memory/queue | Receive/send queue tăng, slow reader |
| Request queue | Queue dài hoặc worker pool bão hòa |
| Timeout/reject counters | Header/body/read/write timeout và admission reject tăng |
| TLS metrics | Handshake đang chờ hoặc thất bại bất thường |
| Latency | p95/p99 tăng trong khi throughput hữu ích giảm |

### Linux

Kiểm tra connection state và tuổi kết nối:

```bash
ss -tan
ss -tan state established
ss -ltn
```

Kiểm tra process:

```bash
ps -o pid,nlwp,comm -p <PID>
ls /proc/<PID>/fd | wc -l
ulimit -n
```

ss -tan giúp xem TCP state và queue theo socket; Recv-Q/Send-Q cần được diễn giải theo trạng thái và hướng dữ liệu. Nhiều ESTABLISHED không tự chứng minh có tấn công; cần đối chiếu tuổi kết nối, request progress, nguồn và log ứng dụng.

### Windows

```powershell
Get-NetTCPConnection |
  Group-Object -Property State |
  Select-Object Name, Count

Get-Process -Id <PID> |
  Select-Object Id, ProcessName, Threads, Handles, WorkingSet64
```

Các lệnh này cho số socket theo state và tài nguyên process. Để hiểu request đang bị giữ ở giai đoạn nào, cần thêm log của reverse proxy/application và trace theo connection/request ID.

### Packet capture

Wireshark/tcpdump có thể cho thấy:

- TCP handshake hoàn tất hay không.
- Client gửi header/body thành từng đợt nhỏ.
- Server có gửi ACK/window update hay không.
- Server gửi response nhưng client không ACK/đọc tiếp.
- Connection đóng bằng FIN/RST hay chỉ im lặng.

Packet capture không thể tự biết parser ứng dụng đã xem request là hoàn chỉnh hay chưa. Hãy ghép capture với access log, request duration, bytes received, bytes sent và trạng thái parser.

## 16. Quy trình ứng phó khi nghi bị Slow Client

1. Xác định lớp đang chịu tải: edge proxy, application server, kernel socket, TLS hay downstream.
2. So sánh số connection established với số request hoàn tất và connection age.
3. Tìm request header/body chưa hoàn chỉnh, tốc độ byte thấp và client giữ socket lâu.
4. Kiểm tra thread count, FD/handle, memory, socket queue và worker queue.
5. Bật hoặc điều chỉnh header/body/handshake/read/write timeout và absolute deadline phù hợp.
6. Giới hạn header/body size, active connection, concurrent request và queue bytes.
7. Đặt rate/concurrency limit theo identity/tenant và IP với ngoại lệ hợp lý cho NAT/proxy.
8. Dùng reverse proxy để cách ly backend, nhưng giám sát và giới hạn tài nguyên của proxy.
9. Từ chối hoặc đóng connection vi phạm policy; tránh giữ tài nguyên vô hạn chỉ vì client vẫn gửi một ít byte.
10. Kiểm thử với client chậm hợp lệ và client gửi nhỏ giọt để xác nhận không tạo false positive quá mức.
11. Sau sự cố, rà soát log, timeout, capacity và chính sách retry; tránh retry storm từ client bị ngắt.

## 17. Những hiểu lầm cần tránh

**“CPU thấp nghĩa là server chưa bị quá tải.”** Không đúng. Server có thể hết thread, descriptor, memory hoặc socket buffer trong khi CPU thấp.

**“Tăng backlog sẽ chữa được Slowloris.”** Không đúng. Backlog chủ yếu liên quan kết nối chờ accept; Slowloris thường giữ established connections và tài nguyên tầng ứng dụng.

**“Một inactivity timeout là đủ.”** Không đúng. Client có thể gửi từng byte trước khi timeout; cần absolute deadline và/hoặc minimum data rate phù hợp.

**“TCP keepalive tự đóng mọi HTTP request bị treo.”** Không đúng. TCP keepalive thăm dò peer ở tầng TCP; ứng dụng cần request/idle timeout riêng.

**“Giới hạn theo IP luôn công bằng.”** Không đúng. Nhiều người dùng hợp lệ có thể chia sẻ IP sau NAT hoặc proxy.

**“Event loop loại bỏ mọi giới hạn kết nối.”** Không đúng. Socket, kernel state, buffer, stream, memory và CPU vẫn bị giới hạn.

**“HTTP/2 hoặc HTTP/3 không bị slow-client.”** Không đúng. Multiplexing thay đổi cách dùng connection nhưng không loại bỏ resource exhaustion; cần giới hạn stream, request, buffer và deadline.

**“Mọi client gửi chậm đều là attacker.”** Không đúng. Mạng yếu và thiết bị di động có thể gửi chậm hợp lệ; policy cần cân bằng bảo vệ và trải nghiệm.

## 18. Checklist phòng vệ

Trước khi triển khai dịch vụ TCP/HTTP:

1. Đặt header, body, TLS handshake, read, write và idle timeout riêng.
2. Dùng absolute deadline để ngăn client kéo dài request bằng cách gửi nhỏ giọt.
3. Giới hạn header bytes, body bytes, concurrent streams/requests và connection count.
4. Đặt bounded queue và giới hạn tổng byte đang buffer.
5. Có admission control, backpressure và overload response rõ ràng.
6. Giới hạn slow reader bằng write timeout, response cap và slow-consumer policy.
7. Theo dõi connection age, request progress, thread/FD, socket memory và tail latency.
8. Cân nhắc reverse proxy/buffering để bảo vệ backend, đồng thời bảo vệ chính proxy.
9. Kiểm tra chính sách theo tenant/identity; tránh rate limit IP gây ảnh hưởng người dùng sau NAT.
10. Kiểm thử slow headers, slow body, idle keep-alive, slow reader và client mạng chậm hợp lệ.

Slow Client làm cạn tài nguyên bằng cách kéo dài thời gian server phải giữ connection và trạng thái cho rất ít công việc hữu ích. Phòng vệ hiệu quả cần giới hạn cả thời gian, kích thước, tốc độ, concurrency và queue ở từng lớp. Kết hợp deadline tổng với timeout theo giai đoạn, admission control, backpressure và quan sát connection age giúp server giữ capacity cho client hợp lệ mà vẫn chống được các kết nối cố tình kéo dài.
