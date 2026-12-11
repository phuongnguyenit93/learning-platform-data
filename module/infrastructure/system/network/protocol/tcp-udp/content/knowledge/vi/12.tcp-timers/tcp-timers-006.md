# Keepalive: thời gian nhàn rỗi, khoảng thăm dò và số lần thử

Một kết nối TCP có thể không truyền dữ liệu trong thời gian dài nhưng ứng dụng vẫn muốn giữ socket để sử dụng lại. Trong lúc đó, máy đối tác có thể tắt đột ngột, mất nguồn, mất mạng hoặc bị thiết bị trung gian xóa trạng thái NAT/firewall. Nếu không có dữ liệu đi qua, một đầu có thể chưa biết kết nối đã mất. **TCP keepalive** giải quyết một phần vấn đề này bằng cách gửi các probe nhỏ sau một khoảng thời gian nhàn rỗi và chờ phản hồi.

Keepalive có ba tham số thời gian thường cần hiểu:

- **Idle time (thời gian nhàn rỗi):** khoảng không hoạt động trước khi gửi probe đầu tiên.
- **Probe interval (khoảng thăm dò):** thời gian chờ giữa các probe khi chưa nhận được phản hồi phù hợp.
- **Probe count (số lần thử):** số probe không được xác nhận mà hệ điều hành cho phép trước khi xem kết nối đã thất bại.

Ba tham số này quyết định độ trễ phát hiện một peer không còn phản hồi và lượng lưu lượng nền do keepalive tạo ra. Chúng không kiểm tra trực tiếp ứng dụng từ xa còn khỏe hay không: nếu máy từ xa vẫn chạy TCP stack nhưng tiến trình ứng dụng bị treo, TCP stack vẫn có thể trả lời probe.

Sau bài học, bạn có thể giải thích vòng đời keepalive probe, ước lượng thời gian phát hiện lỗi, bật và cấu hình keepalive trên socket, phân biệt keepalive với retransmission timer và heartbeat ở tầng ứng dụng, đồng thời đọc dấu vết keepalive trong Wireshark.

## 1. Vì sao một kết nối nhàn rỗi cần keepalive?

TCP là giao thức hướng kết nối. Sau khi bắt tay hoàn tất, hai đầu có thể giữ socket ở trạng thái ESTABLISHED ngay cả khi không có dữ liệu đang truyền. Trạng thái này không tự chứng minh đường mạng vẫn hoạt động.

Ví dụ, một ứng dụng quản lý kết nối lâu dài đến máy chủ:

1. Client mở kết nối TCP và trao đổi dữ liệu bình thường.
2. Ứng dụng tạm thời không có yêu cầu mới; socket vẫn được giữ trong pool.
3. Router NAT hoặc firewall xóa trạng thái luồng sau một thời gian không thấy packet.
4. Peer có thể đã tắt hoặc đường truyền có thể đã đứt.
5. Khi client gửi dữ liệu sau thời gian dài, nó mới phát hiện kết nối không còn sử dụng được qua retransmission hoặc lỗi gửi/nhận.

Keepalive gửi probe định kỳ để kiểm tra xem TCP peer còn phản hồi qua kết nối đó không. Các probe cũng có thể giúp một số thiết bị trung gian duy trì trạng thái luồng, nhưng không nên dựa vào điều này nếu chưa biết chính sách timeout của thiết bị.

Keepalive thường là tùy chọn phải bật ở từng socket. Nếu ứng dụng không bật, TCP không mặc nhiên gửi probe keepalive cho mọi kết nối nhàn rỗi. Hệ điều hành có thể cung cấp giá trị mặc định toàn cục, nhưng việc sử dụng vẫn phụ thuộc tùy chọn socket và cấu hình nền tảng.

## 2. Ba tham số chính

### Idle time

Idle time là thời gian kết nối không có hoạt động phù hợp trước khi hệ điều hành bắt đầu thăm dò. Khi hết khoảng này, TCP gửi probe đầu tiên.

Idle time dài giúp giảm số probe trên các kết nối ít hoạt động, nhưng cũng làm chậm việc phát hiện một peer đã biến mất. Idle time ngắn phát hiện lỗi sớm hơn, đổi lại tạo thêm packet nền và có thể đánh thức thiết bị hoặc ứng dụng thường xuyên hơn.

Hoạt động dữ liệu bình thường trên kết nối thường làm mới bộ định thời nhàn rỗi. Chi tiết chính xác về packet nào làm mới timer phụ thuộc ngăn xếp TCP và hệ điều hành; hãy xem tài liệu của nền tảng khi cần thời hạn chính xác.

### Probe interval

Probe interval là khoảng chờ giữa các lần thăm dò khi probe trước chưa nhận được phản hồi hợp lệ. Interval ngắn giúp phát hiện lỗi nhanh hơn sau probe đầu tiên, nhưng làm tăng số packet thăm dò trong một đơn vị thời gian.

Interval dài giảm lưu lượng nền nhưng kéo dài thời gian xác định peer không phản hồi. Nếu mạng có độ trễ cao hoặc mất packet ngẫu nhiên, interval quá ngắn có thể khiến một kết nối khỏe bị đánh giá là không phản hồi.

### Probe count

Probe count là số lần probe không được phản hồi mà hệ điều hành cho phép trước khi đánh dấu kết nối là không còn hoạt động. Khi đạt giới hạn, thao tác I/O tiếp theo có thể báo lỗi; socket và trạng thái kết nối được xử lý theo chính sách của hệ điều hành.

Count thấp làm phát hiện nhanh hơn nhưng nhạy hơn với mất packet tạm thời. Count cao chịu đựng mất packet tốt hơn nhưng giữ kết nối lỗi lâu hơn.

| Tham số | Tác động khi tăng | Tác động khi giảm |
|---|---|---|
| Idle time | Ít probe hơn; phát hiện peer chết chậm hơn | Probe bắt đầu sớm; nhiều lưu lượng nền hơn |
| Probe interval | Probe thưa hơn; phát hiện lỗi chậm hơn | Probe dày hơn; phát hiện lỗi nhanh hơn nhưng nhạy với mất packet |
| Probe count | Chịu được nhiều probe không phản hồi; giữ socket lỗi lâu hơn | Từ bỏ kết nối sớm hơn; dễ bị ảnh hưởng bởi mất packet tạm thời |

## 3. Dòng thời gian của một lần thăm dò

Giả sử một socket đã bật keepalive với các giá trị minh họa:

- Idle time: 60 giây.
- Probe interval: 10 giây.
- Probe count: 5.

Nếu kết nối không có hoạt động trong suốt thời gian này và không có probe nào được phản hồi:

~~~text
Thời điểm gần đúng
0s       Kết nối bắt đầu nhàn rỗi
60s      Probe 1
70s      Probe 2
80s      Probe 3
90s      Probe 4
100s     Probe 5
~110s    Có thể kết luận peer không phản hồi
~~~

Thời gian phát hiện gần đúng thường được ước lượng theo:

~~~text
Detection time ≈ Idle time + Probe interval × Probe count
~~~

Với ví dụ trên:

~~~text
60 + 10 × 5 ≈ 110 giây
~~~

Đây là phép ước lượng để lập kế hoạch, không phải cam kết chính xác cho mọi hệ điều hành. Thời điểm gửi probe đầu tiên, thời hạn chờ phản hồi cuối cùng, lịch timer và cách đếm probe có thể khác nhau giữa các triển khai. Nếu cần SLA phát hiện lỗi, hãy đo trên đúng hệ điều hành và phiên bản đang triển khai.

Nếu peer phản hồi probe, kết nối vẫn được xem là còn sống ở mức TCP và bộ định thời keepalive tiếp tục chu kỳ nhàn rỗi. Nếu có dữ liệu ứng dụng được truyền trong lúc đó, hoạt động bình thường có thể làm mới chu kỳ và không cần chờ probe tiếp theo.

## 4. Probe và phản hồi keepalive hoạt động ra sao?

Keepalive probe là segment TCP đặc biệt được dùng để kiểm tra peer. Nó không phải thông điệp nghiệp vụ của ứng dụng và không mang heartbeat tùy chỉnh của ứng dụng.

Ở mức khái quát:

1. Kết nối đã ESTABLISHED và không có hoạt động trong khoảng idle time.
2. TCP gửi một probe tới peer trên cùng kết nối.
3. Nếu peer còn giữ trạng thái TCP phù hợp, TCP stack ở peer thường trả ACK.
4. Nếu không nhận được phản hồi, bên gửi đợi probe interval rồi thử lại.
5. Khi số probe không phản hồi đạt probe count, hệ điều hành xem peer không còn phản hồi và báo lỗi cho ứng dụng theo API của nền tảng.

Một số triển khai tạo probe bằng cách dùng sequence number nằm ngoài vùng dữ liệu hiện tại để peer phản hồi bằng ACK. Cách biểu diễn cụ thể trong packet capture phụ thuộc implementation; không nên nhầm probe với một byte dữ liệu ứng dụng thông thường.

Các kết quả có thể gặp:

- **ACK phù hợp:** peer TCP còn phản hồi trên đường kết nối.
- **RST:** peer hoặc thiết bị trung gian báo kết nối không còn hợp lệ; socket có thể bị reset.
- **Không có phản hồi:** probe có thể bị mất, peer đã tắt, đường truyền hỏng hoặc firewall/NAT đang loại bỏ packet.

Keepalive không thể tự phân biệt chắc chắn các nguyên nhân của việc không có phản hồi. Nó chỉ cung cấp tín hiệu rằng kết nối không nhận được phản hồi trong giới hạn đã cấu hình.

## 5. Keepalive không kiểm tra sức khỏe ứng dụng

Đây là giới hạn quan trọng nhất của TCP keepalive. Probe được xử lý ở tầng TCP của hệ điều hành. Ứng dụng từ xa có thể không chạy hoặc bị deadlock nhưng máy vẫn có TCP stack hoạt động và trả ACK.

Ví dụ:

- Process máy chủ bị treo nhưng hệ điều hành vẫn chạy: keepalive có thể nhận ACK.
- Worker ứng dụng bị kẹt trong truy vấn cơ sở dữ liệu: TCP stack vẫn trả lời probe.
- Dịch vụ đã ngừng nhận request nhưng socket vẫn tồn tại: keepalive có thể thành công.
- Máy chủ tắt nguồn hoặc mất kết nối mạng hoàn toàn: probe thường không nhận được ACK.

Nếu cần xác minh ứng dụng còn xử lý công việc, dùng **application heartbeat** hoặc health-check theo giao thức ứng dụng. Ví dụ, client gửi thông điệp PING và yêu cầu server trả PONG trong một khoảng thời gian. Phản hồi này có thể được tạo sau khi ứng dụng xử lý logic, nên kiểm tra được nhiều tầng hơn TCP keepalive.

| Cơ chế | Kiểm tra điều gì? | Có thể phát hiện |
|---|---|---|
| TCP keepalive | TCP peer còn phản hồi trên kết nối không? | Peer/host mất kết nối, trạng thái TCP bị mất |
| Application heartbeat | Ứng dụng có nhận và xử lý thông điệp kiểm tra không? | Worker treo, dịch vụ không phản hồi, một số lỗi phụ thuộc ứng dụng |
| Health endpoint | Dịch vụ có vượt qua phép kiểm tra sức khỏe được định nghĩa không? | Tình trạng phụ thuộc logic health check và các dependency |

Các cơ chế này bổ sung cho nhau. Một hệ thống có thể dùng TCP keepalive để dọn socket bị bỏ lại và heartbeat ứng dụng để quyết định một phiên làm việc có còn hữu ích hay không.

## 6. Phân biệt keepalive với các timer TCP khác

TCP có nhiều bộ định thời phục vụ mục đích khác nhau. Không nên dùng một timer để thay thế vai trò của timer khác.

| Timer/cơ chế | Khi nào hoạt động? | Mục đích |
|---|---|---|
| Keepalive timer | Kết nối nhàn rỗi và socket đã bật keepalive | Thăm dò peer sau thời gian không hoạt động |
| Retransmission timer (RTO) | Có dữ liệu đã gửi nhưng chưa được ACK | Truyền lại dữ liệu khi ACK không đến đúng hạn |
| Persist timer | Peer quảng bá receive window bằng 0 | Gửi zero-window probe để phát hiện cửa sổ đã mở lại |
| Delayed ACK timer | Bên nhận có dữ liệu cần ACK và có thể trì hoãn ACK trong giới hạn | Giảm số ACK riêng lẻ |
| TIME-WAIT timer | Kết nối đã đi đến giai đoạn đóng tương ứng | Giữ trạng thái để xử lý segment trễ và tránh nhầm với kết nối mới |

Keepalive chủ yếu dành cho kết nối nhàn rỗi. Nếu có dữ liệu đang chờ xác nhận, retransmission timer và cơ chế phục hồi dữ liệu mới là những cơ chế quan trọng. Một kết nối có RTO liên tục không cần đợi keepalive để phát hiện vấn đề.

Persist timer cũng không phải keepalive. Khi rwnd bằng 0, bên gửi cần kiểm tra khi nào peer mở lại cửa sổ nhận. Zero-window probe phục vụ flow control, không phải kiểm tra một kết nối nhàn rỗi có còn sống hay không.

## 7. Bật keepalive trên Linux

Ứng dụng thường bật keepalive theo từng socket bằng tùy chọn SO_KEEPALIVE. Trên Linux, có thể cấu hình thời gian và số lần thử ở mức socket bằng các tùy chọn TCP_KEEPIDLE, TCP_KEEPINTVL và TCP_KEEPCNT nếu kernel hỗ trợ.

Ví dụ C trên Linux:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <stdio.h>

int enable_keepalive(int fd) {
    int enabled = 1;
    int idle_seconds = 60;
    int interval_seconds = 10;
    int probe_count = 5;

    if (setsockopt(fd, SOL_SOCKET, SO_KEEPALIVE,
                   &enabled, sizeof(enabled)) < 0) {
        perror("SO_KEEPALIVE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPIDLE,
                   &idle_seconds, sizeof(idle_seconds)) < 0) {
        perror("TCP_KEEPIDLE");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPINTVL,
                   &interval_seconds, sizeof(interval_seconds)) < 0) {
        perror("TCP_KEEPINTVL");
        return -1;
    }

    if (setsockopt(fd, IPPROTO_TCP, TCP_KEEPCNT,
                   &probe_count, sizeof(probe_count)) < 0) {
        perror("TCP_KEEPCNT");
        return -1;
    }

    return 0;
}
~~~

Các hằng TCP_KEEPIDLE, TCP_KEEPINTVL và TCP_KEEPCNT là giao diện phổ biến trên Linux; hệ điều hành khác có thể dùng tên hoặc API khác. Ứng dụng cần kiểm tra lỗi setsockopt thay vì giả định mọi tùy chọn đều được hỗ trợ.

### Xem giá trị mặc định trên Linux

~~~bash
# Thời gian nhàn rỗi trước probe đầu tiên (giây)
sysctl net.ipv4.tcp_keepalive_time

# Khoảng giữa các probe (giây)
sysctl net.ipv4.tcp_keepalive_intvl

# Số probe không phản hồi trước khi kết luận lỗi
sysctl net.ipv4.tcp_keepalive_probes
~~~

Trên nhiều kernel Linux, các giá trị mặc định thường gặp là 7200 giây idle, 75 giây interval và 9 probe. Giá trị thực tế có thể bị thay đổi bởi cấu hình hệ thống, container hoặc ứng dụng; hãy đọc trực tiếp trên máy cần chẩn đoán.

Các sysctl trên là mặc định hệ thống cho socket không đặt giá trị riêng. Thay đổi sysctl ảnh hưởng phạm vi rộng hơn so với cấu hình từng socket, nên cần hiểu ứng dụng nào đang dựa vào mặc định trước khi điều chỉnh.

### Xem timer của socket

~~~bash
# Xem socket TCP cùng timer
ss -to state established

# Xem chi tiết TCP, timer và thông tin kết nối
ss -tin
~~~

Đầu ra phụ thuộc phiên bản iproute2 và kernel. Nếu không thấy timer keepalive trên một socket, kiểm tra socket đã bật SO_KEEPALIVE chưa và hệ điều hành có đang hiển thị loại timer đó hay không.

## 8. Cấu hình keepalive trên Windows

Winsock hỗ trợ SO_KEEPALIVE để bật keepalive cho socket. Windows cung cấp ioctl SIO_KEEPALIVE_VALS để cấu hình thời gian nhàn rỗi và khoảng giữa các probe theo đơn vị mili giây cho một socket.

Ví dụ C/C++ minh họa với Winsock:

~~~c
#include <winsock2.h>
#include <mstcpip.h>

int configure_keepalive(SOCKET s) {
    BOOL enabled = TRUE;
    tcp_keepalive settings = {0};
    DWORD bytes_returned = 0;

    settings.onoff = 1;
    settings.keepalivetime = 60000;      /* 60 giây */
    settings.keepaliveinterval = 10000;  /* 10 giây */

    if (setsockopt(s, SOL_SOCKET, SO_KEEPALIVE,
                   (const char *)&enabled, sizeof(enabled)) == SOCKET_ERROR) {
        return WSAGetLastError();
    }

    if (WSAIoctl(s, SIO_KEEPALIVE_VALS,
                 &settings, sizeof(settings),
                 NULL, 0, &bytes_returned,
                 NULL, NULL) == SOCKET_ERROR) {
        return WSAGetLastError();
    }

    return 0;
}
~~~

Ví dụ cần được biên dịch trong ứng dụng Winsock và liên kết thư viện phù hợp. SIO_KEEPALIVE_VALS cấu hình idle time và interval; cách cấu hình số lần thử có thể phụ thuộc phiên bản Windows và chính sách TCP của hệ thống. Không nên giả định API này cung cấp cùng bộ ba tùy chọn per-socket như Linux.

Trên Windows, kiểm tra tài liệu của phiên bản hệ điều hành và cấu hình TCP đang áp dụng. Các chính sách keepalive mặc định có thể khác giữa các phiên bản và có thể chịu ảnh hưởng của thiết lập hệ thống hoặc ứng dụng.

## 9. Keepalive và NAT/firewall timeout

NAT và firewall stateful thường lưu trạng thái cho một luồng TCP. Nếu không thấy packet trong thời gian dài, thiết bị có thể xóa entry để giải phóng tài nguyên. Khi ứng dụng gửi dữ liệu sau đó, packet có thể không còn được chuyển tiếp đúng cách.

Keepalive probe tạo traffic trên kết nối nhàn rỗi và trong một số mạng có thể làm mới trạng thái NAT/firewall. Tuy nhiên, không có bảo đảm rằng mọi thiết bị trung gian đều coi probe là traffic đủ để giữ session. Chính sách timeout và xử lý packet phụ thuộc nhà sản xuất, cấu hình và loại mạng.

Khi thiết kế thời gian keepalive cho một kết nối qua NAT:

1. Tìm hiểu timeout nhàn rỗi của thiết bị trung gian nếu có thể.
2. Chọn idle time ngắn hơn timeout cần tránh, có tính đến sai lệch timer và độ trễ.
3. Chọn interval/count phù hợp với độ trễ mạng và thời gian phát hiện lỗi mong muốn.
4. Thử trên đường đi thật, vì thiết bị di động, VPN và mạng doanh nghiệp có thể có chính sách khác nhau.
5. Không dùng keepalive để thay thế quản lý vòng đời kết nối hoặc heartbeat ứng dụng.

Nếu idle time dài hơn timeout của NAT, trạng thái NAT có thể đã bị xóa trước khi probe đầu tiên được gửi. Ngược lại, idle time quá ngắn trên hàng triệu socket có thể tạo lưu lượng nền đáng kể.

## 10. Ước lượng lưu lượng và lựa chọn tham số

Giả sử một máy chủ duy trì N kết nối nhàn rỗi và mỗi kết nối gửi một probe sau mỗi khoảng T giây khi peer không phản hồi. Khi mọi kết nối đều ở trạng thái thăm dò, tốc độ probe trung bình xấp xỉ:

~~~text
Probe rate ≈ N / T probes per second
~~~

Ví dụ, 20.000 kết nối với interval 30 giây:

~~~text
20,000 / 30 ≈ 667 probes/second
~~~

Đây là ước lượng đơn giản cho trạng thái probe lặp; lưu lượng thực tế còn phụ thuộc thời gian nhàn rỗi, phản hồi peer, số lần thử, kích thước packet và việc các timer có đồng bộ hay không. Nếu nhiều socket được tạo cùng lúc với cùng tham số, probe có thể dồn thành burst; hệ thống có thể phân tán thời điểm tạo kết nối hoặc dùng cơ chế jitter ở tầng ứng dụng khi thích hợp.

Khi chọn tham số:

- Ưu tiên yêu cầu phát hiện lỗi của ứng dụng, không chọn giá trị chỉ vì một hệ điều hành có mặc định như vậy.
- Đảm bảo interval đủ dài so với RTT và biến động độ trễ thông thường.
- Chọn probe count để chịu được mất packet ngắn hạn nhưng vẫn đáp ứng thời hạn phát hiện.
- Tính số lượng kết nối đồng thời và tổng lưu lượng probe.
- Đánh giá thời gian idle của NAT/firewall trên đường đi.
- Kiểm tra tác động đến pin và mạng trên thiết bị di động.

Không có một bộ giá trị tối ưu cho mọi ứng dụng. Một kết nối cơ sở dữ liệu lâu dài, một kết nối SSH và một phiên điều khiển thiết bị có thể có yêu cầu phát hiện lỗi khác nhau.

## 11. Đọc keepalive trong Wireshark

Trong Wireshark, chọn TCP stream và quan sát packet sau một khoảng nhàn rỗi. Keepalive thường được công cụ nhận diện qua sequence number và nội dung segment đặc trưng.

Display filter hữu ích:

~~~text
# TCP keepalive được Wireshark nhận diện
tcp.analysis.keep_alive

# ACK phản hồi keepalive được Wireshark nhận diện
tcp.analysis.keep_alive_ack

# Chỉ xem một TCP stream
tcp.stream eq N

# TCP reset
tcp.flags.reset == 1
~~~

Tên trường phân tích có thể khác theo phiên bản Wireshark. Nếu filter không được nhận diện, mở TCP details và xem phần Analysis hoặc dùng autocomplete để tra trường hiện có.

Khi đọc trace:

1. Xác định kết nối đã nhàn rỗi trong bao lâu trước probe đầu tiên.
2. Ghi lại thời điểm từng probe và khoảng cách giữa chúng.
3. Tìm ACK phản hồi tương ứng.
4. Nếu không có ACK, xem probe tiếp theo có được gửi theo interval hay không.
5. Tìm RST hoặc packet khác có thể kết thúc kết nối.
6. Đối chiếu cùng thời điểm với log ứng dụng và trạng thái socket trên hai đầu.

Một capture chỉ ở phía gửi không thể chứng minh packet đã đến peer. Nếu probe rời client nhưng không có ACK, bắt gói ở server hoặc phía bên kia firewall để tìm điểm packet bị mất.

## 12. Quy trình chẩn đoán kết nối nhàn rỗi bị đóng

Giả sử ứng dụng báo một socket trong pool không sử dụng được sau nhiều phút không hoạt động:

1. **Xác nhận socket có bật keepalive không:** kiểm tra cấu hình ứng dụng hoặc socket option.
2. **Đọc ba tham số:** idle time, interval và probe count thực tế trên socket/hệ điều hành.
3. **Kiểm tra trạng thái kết nối:** xem socket còn ESTABLISHED không và có timer nào đang chạy.
4. **Bắt gói:** xác định probe đầu tiên có được gửi sau idle time hay không và peer có ACK không.
5. **Kiểm tra NAT/firewall:** tìm timeout nhàn rỗi và log xóa session.
6. **So sánh với heartbeat ứng dụng:** TCP ACK thành công có đồng nghĩa ứng dụng trả lời request không?
7. **Đo thời gian lỗi:** so sánh thời điểm probe đầu tiên, probe cuối và thời điểm ứng dụng nhận lỗi.
8. **Điều chỉnh có kiểm soát:** thử idle/interval/count trên một nhóm kết nối, đo lưu lượng nền và thời gian phát hiện trước khi áp dụng rộng.

### Ví dụ: peer mất mạng

Một socket được cấu hình idle 60 giây, interval 10 giây, count 5. Sau khi peer mất mạng, client không nhận ACK cho các probe. Client tiếp tục thăm dò theo lịch, rồi đánh dấu kết nối lỗi sau khi vượt giới hạn thử. Thời gian phát hiện xấp xỉ 110 giây trong mô hình đơn giản; giá trị thực tế cần đo trên nền tảng.

### Ví dụ: ứng dụng peer bị treo nhưng máy vẫn chạy

Client gửi keepalive probe và nhận ACK. Điều đó cho thấy TCP stack ở máy peer còn phản hồi. Nếu process ứng dụng bị deadlock, nó có thể không xử lý request dù keepalive vẫn thành công. Cần heartbeat ở tầng ứng dụng hoặc health check kiểm tra chức năng cần thiết.

## 13. Những nhầm lẫn thường gặp

- **Keepalive không tự bật cho mọi socket.** Ứng dụng thường phải bật SO_KEEPALIVE hoặc tùy chọn tương ứng.
- **Idle time không phải thời gian tối đa của mọi kết nối.** Nó là khoảng nhàn rỗi trước khi probe bắt đầu.
- **Probe interval không phải probe count.** Interval là thời gian giữa probe; count là số probe không phản hồi được cho phép.
- **TCP ACK cho keepalive không chứng minh ứng dụng còn khỏe.** TCP stack có thể trả lời khi process ứng dụng bị treo.
- **Keepalive khác retransmission timer.** RTO phục hồi dữ liệu chưa được ACK; keepalive thăm dò kết nối nhàn rỗi.
- **Keepalive không bảo đảm giữ được mọi NAT mapping.** Thiết bị trung gian có thể có chính sách timeout riêng.
- **Thời gian phát hiện không luôn bằng một công thức tuyệt đối.** Timer scheduling và cách triển khai làm thay đổi thời điểm kết luận.
- **Giảm idle/interval/count quá mức có thể tạo lưu lượng nền và false positive.** Cần cân bằng giữa tốc độ phát hiện và khả năng chịu mất packet.

## Tự kiểm tra

1. Một socket có idle time 90 giây, probe interval 15 giây và probe count 4. Theo ước lượng đơn giản, thời gian phát hiện peer không phản hồi vào khoảng bao lâu?
2. Vì sao một server process bị treo vẫn có thể trả ACK cho TCP keepalive?
3. NAT xóa mapping sau 5 phút không hoạt động. Vì sao idle time 10 phút có thể không giữ được mapping?
4. RTO và keepalive khác nhau ở điều kiện kích hoạt và mục đích nào?
5. Có 12.000 socket nhàn rỗi và interval probe là 20 giây. Tốc độ probe trung bình trong trạng thái thăm dò xấp xỉ bao nhiêu?

**Gợi ý trả lời:** (1) Khoảng 90 + 15 × 4 = 150 giây; thời gian thực tế phụ thuộc cách hệ điều hành tính lần thử cuối. (2) Keepalive được xử lý bởi TCP stack của hệ điều hành, không cần process ứng dụng trả lời. (3) NAT có thể xóa trạng thái trước khi probe đầu tiên xuất hiện, nên packet sau đó không còn mapping để chuyển tiếp. (4) RTO áp dụng khi có dữ liệu đã gửi chưa được ACK và dùng để retransmit; keepalive áp dụng cho socket nhàn rỗi đã bật tùy chọn để thăm dò peer. (5) 12.000 / 20 = khoảng 600 probe mỗi giây khi tất cả socket đang ở chu kỳ thăm dò.
