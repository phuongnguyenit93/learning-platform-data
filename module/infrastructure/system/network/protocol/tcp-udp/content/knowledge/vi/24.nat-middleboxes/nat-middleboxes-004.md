# Timeout nhàn rỗi của NAT, firewall và load balancer

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao NAT, stateful firewall và load balancer lưu trạng thái luồng trong một khoảng thời gian hữu hạn.
- Phân biệt idle timeout với connect timeout, request timeout, read timeout và giới hạn tuổi thọ kết nối.
- Mô tả cách timeout ảnh hưởng đến TCP connection và UDP mapping.
- Nhận biết hiện tượng kết nối còn tồn tại ở ứng dụng nhưng trạng thái middlebox đã hết hạn.
- Chọn TCP keepalive, heartbeat ở tầng ứng dụng, UDP keepalive hoặc chiến lược đóng kết nối theo nhu cầu.
- Cấu hình connection pool và timeout nhiều tầng để giảm lỗi sau thời gian nhàn rỗi.
- Chẩn đoán bằng packet capture, socket state, conntrack và log của load balancer.

## 1. Vì sao middlebox cần idle timeout?

NAT, firewall có trạng thái và load balancer thường phải ghi nhớ thông tin về các luồng mạng đang hoạt động. Ví dụ, một NAT lưu ánh xạ giữa địa chỉ/cổng nội bộ và địa chỉ/cổng công khai; firewall lưu trạng thái để biết packet thuộc luồng đã được cho phép; load balancer có thể ghi nhớ client đang gắn với backend nào.

Mỗi mục trạng thái chiếm bộ nhớ và tài nguyên xử lý. Nếu thiết bị giữ mọi mục mãi mãi, bảng trạng thái có thể tăng không giới hạn khi client tắt máy, mất mạng hoặc ứng dụng quên đóng socket. Vì vậy, thiết bị thường dùng **idle timeout**: nếu một luồng không có hoạt động được thiết bị xem là hợp lệ trong một khoảng thời gian, mục trạng thái sẽ bị xóa hoặc kết nối bị đóng.

Khi trạng thái hết hạn, ứng dụng ở hai đầu có thể vẫn nghĩ socket đang mở. TCP không nhất thiết nhận được thông báo rằng NAT mapping hoặc firewall entry đã biến mất. Lần gửi tiếp theo có thể bị drop, bị reset bởi một thiết bị trung gian hoặc phải chờ retransmission rồi timeout.

~~~mermaid
flowchart TD
    A[Client mở kết nối] --> B[NAT / firewall / load balancer tạo state]
    B --> C[Ứng dụng trao đổi dữ liệu]
    C --> D[Không có traffic trong một khoảng thời gian]
    D --> E{Idle timeout đã hết?}
    E -->|Chưa| F[State vẫn được giữ]
    F --> C
    E -->|Rồi| G[Middlebox xóa mapping hoặc đóng flow]
    G --> H[Ứng dụng vẫn có thể nghĩ socket còn mở]
    H --> I[Packet tiếp theo có thể bị drop hoặc reset]
    I --> J[Timeout, reconnect hoặc phục hồi ở ứng dụng]
~~~

Idle timeout là cơ chế quản lý trạng thái, không phải một đặc tính của TCP hay UDP. Mỗi thiết bị, giao thức, trạng thái TCP và chính sách có thể có thời hạn khác nhau. Không có một giá trị timeout chung áp dụng cho mọi NAT, firewall hoặc load balancer.

## 2. Phân biệt các loại timeout

Các timeout thường xuất hiện cùng nhau nhưng đo những khoảng thời gian khác nhau:

| Loại timeout | Bắt đầu tính từ đâu? | Mục đích |
|---|---|---|
| Connect timeout | Khi client bắt đầu thiết lập kết nối | Giới hạn thời gian chờ TCP handshake hoặc quá trình kết nối tương ứng. |
| Idle timeout | Từ lần hoạt động cuối cùng được thiết bị ghi nhận | Xóa state khi luồng không có traffic trong một khoảng thời gian. |
| Request timeout | Khi ứng dụng gửi hoặc bắt đầu xử lý một request | Giới hạn thời gian hoàn thành một thao tác nghiệp vụ. |
| Read timeout | Khi ứng dụng chờ dữ liệu tiếp theo | Tránh chờ vô hạn nếu peer không gửi dữ liệu. |
| Write timeout | Khi ứng dụng chờ ghi hoặc gửi dữ liệu | Giới hạn thời gian dữ liệu bị kẹt ở phía gửi. |
| Maximum connection age | Khi kết nối được tạo | Buộc tái tạo kết nối sau một tuổi thọ tối đa, dù vẫn có traffic. |
| Keepalive interval | Từ lần probe/heartbeat trước hoặc theo lịch cấu hình | Kiểm tra hoặc duy trì hoạt động của kết nối; không phải timeout đóng kết nối. |

Ví dụ: client có thể đặt read timeout 30 giây, trong khi NAT xóa mapping sau 5 phút không có packet. Một request chạy 40 giây có thể vượt read timeout dù NAT mapping vẫn còn. Ngược lại, một socket pool có thể giữ connection nhàn rỗi 10 phút, vượt idle timeout của NAT dù không có request nào đang chạy.

Khi đọc cấu hình, hãy hỏi rõ timeout áp dụng cho chiều client-facing, backend-facing hay toàn flow; nó tính theo byte/packet ở tầng transport hay theo request ở tầng ứng dụng; và packet nào được xem là hoạt động để làm mới timer.

## 3. NAT giữ mapping như thế nào?

NAT thường ghi một ánh xạ giữa endpoint bên trong và endpoint bên ngoài. Với TCP, mapping gắn với địa chỉ/cổng và trạng thái kết nối; với UDP, NAT thường tạo một mapping có thời hạn dựa trên datagram đã quan sát, dù UDP không có handshake hoặc trạng thái kết nối ở tầng transport.

### TCP mapping

Khi client mở TCP connection đi qua NAT, thiết bị tạo mapping để các packet trả lời từ server được dịch ngược về đúng client. NAT có thể theo dõi handshake, dữ liệu, FIN, RST và các trạng thái TCP liên quan. Timeout có thể khác nhau giữa trạng thái established, closing, time-wait hoặc các trường hợp chưa hoàn tất handshake.

Khi không có packet phù hợp trong thời gian idle timeout, NAT có thể xóa mapping. TCP endpoint không được thông báo trực tiếp rằng mục NAT đã hết hạn. Khi client gửi dữ liệu sau đó, NAT có thể không còn biết cần chuyển packet đến endpoint nội bộ nào; packet trả lời cũng không thể quay về đúng mapping cũ.

### UDP mapping

UDP không có SYN/ACK hoặc FIN để báo bắt đầu và kết thúc phiên. NAT thường tạo hoặc làm mới mapping khi quan sát datagram phù hợp. Mapping có thể hết hạn sau một khoảng không có datagram. Nếu ứng dụng gửi lại sau thời gian dài, mapping mới có thể được cấp và public port có thể thay đổi.

Một số NAT dùng endpoint-independent mapping, một số dùng mapping phụ thuộc endpoint; chính sách lọc inbound cũng khác nhau. Vì vậy, việc một UDP mapping được tạo bởi datagram gửi đến server A không đảm bảo mọi datagram trả lời từ server B đều được chấp nhận.

| Đặc điểm | TCP qua NAT | UDP qua NAT |
|---|---|---|
| Tạo state | Thường quan sát TCP handshake/packet và theo dõi state | Thường tạo state khi thấy datagram outbound hoặc theo chính sách thiết bị |
| Nhận biết đóng | Có thể theo dõi FIN/RST và trạng thái TCP | Không có handshake/FIN ở UDP; mapping thường hết hạn theo timer |
| Làm mới state | Packet TCP được thiết bị coi là hoạt động | Datagram phù hợp được thiết bị coi là hoạt động |
| Khi hết hạn | TCP socket có thể còn mở nhưng mapping đã mất | UDP socket vẫn tồn tại, nhưng mapping inbound có thể mất |
| Phục hồi | Có thể cần reconnect TCP sau lỗi | Có thể cần gửi datagram mới, khám phá lại endpoint hoặc thiết lập mapping mới |

## 4. Stateful firewall cũng có timer

Stateful firewall theo dõi luồng để áp dụng chính sách dựa trên trạng thái, thay vì đánh giá từng packet hoàn toàn độc lập. Với TCP, firewall thường nhận diện các trạng thái như NEW, ESTABLISHED và RELATED (tên gọi cụ thể phụ thuộc sản phẩm). Với UDP, firewall có thể tạo một trạng thái giả lập dựa trên tuple và thời điểm thấy packet.

Khi idle timeout hết hạn, firewall xóa entry. Packet tiếp theo có thể bị xem như một luồng mới. Nếu rule chỉ cho phép kết nối được khởi tạo từ một phía, packet tiếp theo ở chiều ngược có thể bị chặn vì không còn state cho phép.

Một số firewall gửi TCP RST hoặc ICMP khi đóng flow; một số chỉ xóa state và drop packet. Không nên mặc định rằng hết timeout luôn tạo một FIN/RST nhìn thấy được ở client. Cách xử lý phụ thuộc sản phẩm, cấu hình và loại flow.

Ngoài idle timeout, firewall có thể có timeout riêng cho handshake chưa hoàn tất, TCP closing, UDP, ICMP, fragment hoặc các protocol helper. Các giá trị này thường được quản trị viên cấu hình theo chính sách bảo mật và tải thiết bị.

## 5. Load balancer và hai phía kết nối

Load balancer có thể hoạt động ở tầng 4 hoặc tầng 7. Nó thường duy trì thông tin về flow hoặc phiên để chuyển traffic đến backend phù hợp.

- **L4 load balancer:** thường theo dõi flow TCP/UDP dựa trên địa chỉ và cổng, sau đó duy trì quyết định chuyển tiếp trong một khoảng thời gian.
- **L7 load balancer/proxy:** kết thúc kết nối từ client, xử lý giao thức ứng dụng rồi tạo hoặc tái sử dụng một kết nối riêng đến backend.

Trong mô hình proxy, có hai kết nối độc lập:

1. Client ↔ load balancer.
2. Load balancer ↔ backend server.

Mỗi phía có thể có idle timeout, connect timeout, request timeout và keepalive policy riêng. Client-facing connection còn sống không đảm bảo backend connection trong pool vẫn còn sống. Ngược lại, backend có thể đóng connection trước trong khi client-facing connection vẫn được giữ để phục vụ request tiếp theo.

~~~mermaid
flowchart LR
    C[Client] <-->|Client-side idle timer| L[Load balancer / proxy]
    L <-->|Backend-side idle timer| B[Backend server]
    L --> P[Connection pool]
    P --> B
~~~

Ví dụ, proxy giữ client connection trong 10 phút nhưng backend server đóng connection nhàn rỗi sau 2 phút. Proxy cần phát hiện backend connection đã stale trước khi tái sử dụng, hoặc loại bỏ connection đó khỏi pool. Nếu không, request đầu tiên sau một thời gian idle có thể gặp RST, lỗi ghi hoặc timeout.

Đối với L7, idle timeout có thể đo thời gian không có byte nào trên connection, còn request timeout đo thời gian xử lý một request. Một HTTP connection có thể mở lâu nhưng không có request; một request đang chạy lâu có thể vượt request timeout dù connection vẫn có traffic. Hãy xem tài liệu thiết bị để biết chính xác timer nào được áp dụng.

## 6. Triệu chứng thường gặp sau thời gian nhàn rỗi

Các lỗi do middlebox idle timeout thường khó nhận ra vì kết nối hoạt động bình thường ngay sau khi được tạo. Vấn đề chỉ xuất hiện khi connection nằm yên đủ lâu.

| Triệu chứng | Nguyên nhân có thể |
|---|---|
| Request đầu tiên sau vài phút idle bị treo, request sau lại thành công | Packet đầu bị drop do mapping/state đã hết hạn; retransmission hoặc retry mới giúp phục hồi. |
| Client nhận RST ngay khi ghi vào socket cũ | Server, proxy hoặc firewall chủ động reset connection đã bị đóng. |
| TCP socket vẫn ở ESTABLISHED nhưng dữ liệu không đi qua | Endpoint còn giữ state cục bộ trong khi middlebox đã xóa state trên đường đi. |
| Backend connection pool thỉnh thoảng trả lỗi broken pipe hoặc reset | Pool tái sử dụng connection đã bị backend hoặc thiết bị trung gian đóng. |
| UDP request đi được nhưng response không quay về sau thời gian idle | NAT mapping hoặc firewall state đã hết hạn, hoặc endpoint filtering không cho phép response. |
| Kết nối hoạt động khi gửi traffic định kỳ nhưng lỗi nếu để yên | Traffic định kỳ đang làm mới một hoặc nhiều state timer. |

Lỗi sau idle cũng có thể do server đóng socket, process restart, Wi-Fi đổi mạng, NAT rebinding, DNS thay đổi hoặc ứng dụng giữ connection quá lâu. Cần đối chiếu packet và log hai phía trước khi kết luận timeout là nguyên nhân.

## 7. TCP keepalive ở tầng transport

TCP keepalive là cơ chế của TCP stack gửi probe khi kết nối không có dữ liệu trong một khoảng thời gian. Nếu peer còn phản hồi, TCP stack nhận ACK và giữ kết nối; nếu nhiều probe không được phản hồi, stack có thể coi peer không còn reachable và báo lỗi cho ứng dụng.

Ứng dụng thường phải bật `SO_KEEPALIVE` trên socket. Trên nhiều hệ điều hành, chỉ bật tùy chọn này chưa đủ để có phát hiện nhanh: timer mặc định có thể dài và tham số điều chỉnh khác nhau theo nền tảng.

Ví dụ C trên Linux:

~~~c
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>

int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
           &enabled, sizeof(enabled));

int idle_seconds = 60;
int interval_seconds = 15;
int probe_count = 4;

setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
           &idle_seconds, sizeof(idle_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
           &interval_seconds, sizeof(interval_seconds));
setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
           &probe_count, sizeof(probe_count));
~~~

Các tùy chọn `TCP_KEEPIDLE`, `TCP_KEEPINTVL` và `TCP_KEEPCNT` là giao diện phổ biến trên Linux; tên, phạm vi và cách cấu hình khác nhau giữa hệ điều hành. Cần kiểm tra giá trị trả về của `setsockopt()` và tài liệu của nền tảng. Các số 60/15/4 chỉ là ví dụ minh họa, không phải cấu hình phù hợp cho mọi mạng.

Java có `Socket.setKeepAlive(true)` để yêu cầu TCP keepalive. API chuẩn này không cung cấp một bộ tham số timer portable cho mọi JVM và hệ điều hành; việc tinh chỉnh thường cần cấu hình hệ điều hành hoặc API mở rộng được nền tảng hỗ trợ.

### Keepalive có giới hạn gì?

- Probe TCP keepalive kiểm tra khả năng phản hồi của TCP peer, không xác nhận ứng dụng từ xa còn xử lý request đúng.
- Nếu peer TCP stack còn sống nhưng process ứng dụng bị treo, keepalive vẫn có thể được ACK.
- Timer mặc định có thể dài hơn idle timeout của NAT/firewall/load balancer.
- Một số middlebox làm mới timer khi thấy packet TCP; hành vi với probe không payload có thể khác giữa thiết bị.
- Keepalive chỉ hữu ích nếu probe đi qua đúng đường mạng cần duy trì và được thiết bị liên quan xem là hoạt động.

## 8. Heartbeat ở tầng ứng dụng

Heartbeat là thông điệp do giao thức ứng dụng định kỳ gửi để kiểm tra hoặc duy trì phiên. Ví dụ:

- Client gửi ping và server trả pong.
- Một giao thức streaming gửi frame keepalive định kỳ.
- Một dịch vụ gửi thông điệp health-check có sequence number và timestamp.
- HTTP/2 dùng PING frame để kiểm tra hoạt động của connection; cách proxy xử lý và timeout liên quan phụ thuộc triển khai.

Heartbeat ở tầng ứng dụng có thể kiểm tra sâu hơn TCP keepalive vì server cần thực sự xử lý thông điệp và trả lời. Tuy nhiên, nó phải có deadline và chính sách xử lý nếu không nhận phản hồi.

Nếu heartbeat đi qua cùng TCP connection, packet vẫn tạo traffic mà middlebox có thể quan sát ở tầng mạng. Nhưng một load balancer L7 có thể áp dụng quy tắc riêng cho request hoặc stream; nó không nhất thiết xem mọi loại heartbeat là hoạt động ứng dụng hợp lệ. Hãy xác minh semantics của proxy và protocol thay vì giả định mọi ping đều làm mới mọi timer.

Ví dụ pseudocode:

~~~text
every heartbeat_interval:
    if connection is open:
        send PING(sequence, timestamp)
        start response deadline

on PONG(sequence):
    record round-trip time
    cancel matching deadline

if deadline expires:
    mark connection unhealthy
    stop assigning new requests
    close or reconnect with backoff
~~~

Heartbeat nên có jitter để hàng nghìn client không gửi cùng thời điểm. Không đặt interval quá ngắn nếu không cần thiết; traffic định kỳ tiêu tốn băng thông, CPU, pin và state trên thiết bị mạng.

## 9. UDP keepalive và NAT mapping

UDP không có TCP keepalive. Nếu ứng dụng cần duy trì NAT mapping cho UDP, nó thường gửi datagram định kỳ đến peer hoặc endpoint được thiết kế trong giao thức. Datagram đó phải đi qua mapping và được NAT/firewall xem là hoạt động để timer được làm mới.

Các điểm cần chú ý:

- Một datagram gửi đến một peer có thể làm mới mapping liên quan đến peer đó, nhưng hành vi phụ thuộc NAT mapping/filtering policy.
- Nếu ứng dụng cần nhận packet từ một địa chỉ/port cụ thể, phải kiểm tra endpoint filtering; chỉ gửi datagram ra ngoài không đảm bảo mọi nguồn bên ngoài được phép gửi ngược vào.
- Khi mapping hết hạn, NAT có thể cấp public port mới. Peer từ xa cần cơ chế cập nhật endpoint hoặc khám phá lại nếu protocol yêu cầu.
- Datagram keepalive cần nhỏ, có định dạng rõ và không kích hoạt thao tác nghiệp vụ ngoài ý muốn.
- UDP keepalive không chứng minh peer đang xử lý được request; có thể cần request/response heartbeat.

Ví dụ Python gửi heartbeat UDP:

~~~python
import socket
import time

peer = ("203.0.113.20", 9000)
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(2.0)

while True:
    sock.sendto(b"PING", peer)
    try:
        data, address = sock.recvfrom(256)
        if data == b"PONG":
            print("peer alive:", address)
    except socket.timeout:
        print("heartbeat timeout")
    time.sleep(30)
~~~

Ví dụ dùng một peer và interval cố định để minh họa. Ứng dụng thực tế cần sequence number, xác thực hoặc chống giả mạo phù hợp, jitter, backoff, xử lý nhiều peer và đóng socket đúng cách. Không nên dùng một chu kỳ 30 giây như giá trị mặc định cho mọi NAT; hãy chọn theo timeout nhỏ nhất trên đường đi và đo traffic thực tế.

## 10. Chọn interval keepalive so với idle timeout

Nếu middlebox xóa state sau một khoảng idle `T`, interval keepalive `K` cần nhỏ hơn `T` với một khoảng dự phòng. Không nên đặt `K` sát bằng `T`, vì scheduling delay, packet loss, jitter, sleep/resume hoặc congestion có thể làm probe đến muộn.

Ví dụ minh họa: nếu tài liệu của một đường đi xác nhận idle timeout là 300 giây, ứng dụng có thể thử heartbeat khoảng 120–180 giây, sau đó kiểm chứng bằng capture và log. Đây chỉ là ví dụ; khi có nhiều thiết bị trên đường đi, hãy dùng timeout nhỏ nhất trong các thiết bị áp dụng cho flow đó.

~~~mermaid
flowchart TD
    A[Thu thập idle timeout từng chặng] --> B[Chọn timeout nhỏ nhất T]
    B --> C[Chọn heartbeat K thấp hơn T có safety margin]
    C --> D[Thêm jitter và deadline]
    D --> E[Đo packet và state timer thực tế]
    E --> F{Mapping/state còn sống ổn định?}
    F -->|Có| G[Theo dõi và hiệu chỉnh]
    F -->|Không| H[Giảm K hoặc thay đổi pool/timeout policy]
    H --> D
~~~

Không thể suy ra `T` chỉ từ cấu hình của NAT nếu còn firewall, proxy, load balancer hoặc VPN ở giữa. Một flow có thể gặp nhiều timer nối tiếp; timer ngắn nhất thường là giới hạn thực tế nếu tất cả đều yêu cầu traffic để giữ state.

Đặt heartbeat quá dày cũng có chi phí. Nếu có 100.000 connection và mỗi connection gửi một probe mỗi 10 giây, hệ thống tạo khoảng 10.000 probe/giây, chưa tính response và overhead. Hãy tính packet rate, CPU, băng thông và tải state trước khi chọn interval.

## 11. Connection pool và tái sử dụng connection

Connection pool giữ sẵn các TCP connection để tránh handshake lặp lại. Nhưng connection nhàn rỗi trong pool có thể bị server, NAT, firewall hoặc load balancer đóng trước khi pool sử dụng lại.

Các chiến lược thường dùng:

- **Idle eviction:** loại bỏ connection khỏi pool trước khi vượt idle timeout dự kiến của đường đi.
- **Maximum lifetime:** đóng và tạo mới connection sau một tuổi thọ tối đa, kể cả khi connection vẫn hoạt động.
- **Validation before use:** kiểm tra connection theo cơ chế phù hợp trước khi giao cho request; lưu ý một phép kiểm tra TCP đơn giản không luôn chứng minh request nghiệp vụ sẽ thành công.
- **Keepalive/heartbeat:** duy trì connection nhàn rỗi nếu chi phí giữ kết nối thấp hơn chi phí tạo lại.
- **Retry có điều kiện:** nếu request thất bại do connection stale, chỉ retry tự động khi thao tác idempotent hoặc có idempotency key và chính sách chống xử lý trùng.

Một pool nên đặt idle eviction thấp hơn idle timeout nhỏ nhất đã biết, có safety margin. Nếu timeout middlebox không biết hoặc thay đổi, pool cần chịu được connection bị đóng bất ngờ và tạo connection mới.

### Timeout giữa các tầng

Hãy lập bảng các timer liên quan thay vì chỉnh một giá trị riêng lẻ:

| Thành phần | Timer cần xem | Câu hỏi |
|---|---|---|
| Client | Pool max idle, connect/read timeout, keepalive | Client giữ socket nhàn rỗi bao lâu và xử lý stale connection thế nào? |
| NAT | TCP/UDP mapping idle timeout | Mapping được làm mới bởi loại packet nào? |
| Firewall | Established/UDP idle timeout | Firewall drop, reset hay gửi thông báo khi state hết hạn? |
| Load balancer | Frontend/backend idle timeout, max connection age | Hai phía connection có timer độc lập không? |
| Application server | Keepalive, request timeout, max connection age | Server đóng connection nhàn rỗi hoặc request chậm theo chính sách nào? |
| Connection pool | Idle eviction, validation, max lifetime | Pool có loại connection trước khi middlebox xóa state không? |

## 12. Chẩn đoán timeout bằng packet capture và hệ điều hành

Để xác định một kết nối có bị idle timeout hay không, hãy tái hiện với khoảng nhàn rỗi có kiểm soát và quan sát ở nhiều điểm.

### Quy trình TCP

1. Tạo TCP connection và xác nhận handshake hoàn tất.
2. Ghi timestamp của packet cuối cùng theo cả hai chiều.
3. Để connection không có traffic trong khoảng nghi ngờ.
4. Gửi một request nhỏ sau idle period và capture tại client, server hoặc hai phía NAT/LB nếu có thể.
5. Kiểm tra packet có rời client không, có xuất hiện ở phía server không, và có response quay về không.
6. Tìm retransmission, RST, FIN, ICMP hoặc khoảng lặng trước khi ứng dụng báo timeout.
7. Đối chiếu log load balancer, conntrack/firewall và application pool để tìm thiết bị đã xóa state.

### Quy trình UDP

1. Gửi một datagram outbound để tạo mapping.
2. Ghi lại source IP/port nội bộ và endpoint công khai quan sát được nếu có.
3. Để yên quá khoảng timeout nghi ngờ.
4. Thử nhận datagram inbound hoặc gửi datagram mới, ghi lại endpoint và phản hồi.
5. Kiểm tra mapping có hết hạn, public port có đổi hoặc firewall có chặn packet đầu tiên không.

### Công cụ Linux

~~~bash
ss -to
ss -tn state established
conntrack -L -p tcp
conntrack -L -p udp
~~~

`ss -to` hiển thị timer TCP ở mức socket khi có; `conntrack` cần công cụ và quyền phù hợp, đồng thời chỉ cho biết bảng conntrack của host đang chạy lệnh. Nếu NAT hoặc firewall nằm trên thiết bị khác, cần log hoặc quyền quan sát thiết bị đó. Không phải mọi hệ thống đều cài `conntrack`.

### Wireshark

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1` | Xem SYN và SYN-ACK khi tạo connection hoặc reconnect. |
| `tcp.analysis.retransmission` | Tìm TCP retransmission sau khi packet không được ACK. |
| `tcp.flags.reset == 1` | Tìm TCP RST do endpoint hoặc middlebox phát. |
| `tcp.flags.fin == 1` | Tìm FIN khi một phía đóng chiều gửi. |
| `udp` | Quan sát datagram UDP và thời điểm gửi/nhận. |
| `icmp || icmpv6` | Tìm một số thông báo lỗi hoặc unreachable liên quan đến đường đi. |

Một capture tại client không thể chứng minh packet đã đến server. Nếu packet rời client nhưng không thấy ở server, điểm mất nằm trên đường đi hoặc tại một interface chưa được capture. Capture đồng thời hai phía và log thiết bị trung gian giúp khoanh vùng chính xác hơn.

## 13. Phân biệt idle timeout với server đóng kết nối

Một socket có thể bị đóng bởi server, application framework hoặc middlebox. Dấu hiệu trên mạng có thể giống nhau, nên hãy kết hợp packet capture và log:

| Quan sát | Diễn giải có thể |
|---|---|
| Server gửi FIN khi không còn request | Server chủ động đóng kết nối một cách graceful. |
| Server hoặc thiết bị gửi RST | Kết nối bị reset; cần xác định địa chỉ MAC/interface/điểm capture để tìm nguồn. |
| Không thấy FIN/RST, packet sau idle bị retransmit nhiều lần | Có thể state bị drop âm thầm hoặc đường truyền đang mất packet. |
| LB log ghi idle timeout cùng thời điểm FIN/RST | Có bằng chứng mạnh cho việc LB đóng flow vì idle. |
| Client socket ở ESTABLISHED nhưng peer không phản hồi | Có thể state giữa đường đã mất, server không phản hồi hoặc packet bị lọc. |

TCP socket state tại endpoint chỉ mô tả trạng thái mà TCP stack cục bộ biết. Nó không phải bản sao đồng bộ của state trên NAT, firewall hay load balancer.

## 14. Các biện pháp giảm lỗi

Chọn biện pháp theo loại traffic và yêu cầu ứng dụng:

1. **Đặt pool idle eviction hợp lý:** đóng connection trước khi vượt timer middlebox đã biết.
2. **Bật TCP keepalive khi phù hợp:** dùng probe để duy trì/kiểm tra TCP path; tinh chỉnh timer theo nền tảng và timer nhỏ nhất trên đường đi.
3. **Dùng heartbeat tầng ứng dụng:** khi cần biết dịch vụ thực sự còn phản hồi, dùng ping/pong hoặc health message có deadline.
4. **Với UDP, gửi datagram keepalive:** nếu protocol cần duy trì NAT mapping, gửi traffic hợp lệ theo interval có safety margin và kiểm tra endpoint filtering.
5. **Đặt timeout nhất quán:** connect, request, read, idle và maximum connection age phải được thiết kế cùng nhau.
6. **Phục hồi stale connection:** loại connection lỗi khỏi pool, reconnect với exponential backoff và jitter.
7. **Retry an toàn:** chỉ retry tự động thao tác idempotent hoặc có cơ chế chống thực hiện trùng.
8. **Cấu hình middlebox nếu được quản trị:** tăng idle timeout cho traffic cần giữ lâu hoặc dùng health check theo yêu cầu vận hành; đánh giá tác động lên state table và tài nguyên.
9. **Theo dõi metrics:** đo số connection bị evict, reset, timeout, reconnect, stale pool reuse và heartbeat failure.

Không nên bật keepalive quá ngắn cho mọi socket mà không đo tải. Với hệ thống có hàng trăm nghìn kết nối, mỗi probe và response đều tạo packet, wakeup và state processing. Có thể tốt hơn khi chủ động đóng connection nhàn rỗi rồi mở lại khi cần.

## 15. Những nhầm lẫn thường gặp

- **“TCP ESTABLISHED nghĩa là NAT mapping vẫn còn.”** Trạng thái TCP cục bộ không đảm bảo middlebox còn giữ mapping.
- **“TCP keepalive luôn chạy nhanh khi bật `SO_KEEPALIVE`.”** Timer mặc định có thể dài; phải kiểm tra và tinh chỉnh theo hệ điều hành.
- **“TCP keepalive chứng minh ứng dụng server khỏe.”** TCP stack có thể ACK probe dù process ứng dụng không xử lý được request.
- **“UDP không có connection nên không bị idle timeout.”** NAT và firewall vẫn tạo state/mapping cho UDP và có thể xóa chúng khi idle.
- **“Một heartbeat bất kỳ làm mới mọi timer.”** Thiết bị có thể chỉ đếm packet phù hợp hoặc áp dụng timer tầng L7 riêng; cần kiểm chứng từng chặng.
- **“Load balancer chỉ có một idle timeout.”** Proxy có thể có timer riêng cho client connection, backend connection, request và connection pool.
- **“Không thấy RST nghĩa là không có timeout.”** Nhiều thiết bị xóa state và drop packet âm thầm.
- **“Cứ tăng idle timeout là hết lỗi.”** Timer dài hơn làm tăng lượng state và tài nguyên giữ lại; cần cân bằng với tải và chính sách.
- **“Retry mọi request sau lỗi socket đều an toàn.”** Server có thể đã xử lý request trước khi response bị mất; retry thao tác không idempotent có thể tạo tác động lặp.

## Ghi nhớ

NAT, stateful firewall và load balancer giữ state trong thời gian hữu hạn để quản lý tài nguyên. Khi idle timeout hết hạn, middlebox có thể xóa mapping hoặc đóng flow trong khi socket ở endpoint vẫn trông như đang mở. TCP keepalive có thể duy trì hoặc kiểm tra TCP path nhưng không xác nhận ứng dụng khỏe; UDP cần datagram keepalive nếu muốn duy trì NAT mapping; heartbeat tầng ứng dụng kiểm tra được phản hồi sâu hơn. Chọn interval thấp hơn idle timeout nhỏ nhất với safety margin, thêm jitter và cân nhắc packet rate. Connection pool nên loại connection trước khi stale, có cơ chế reconnect/backoff và chỉ retry thao tác an toàn. Chẩn đoán bằng capture hai phía, socket state, conntrack và log middlebox để xác định chính xác timer đã hết ở đâu.
