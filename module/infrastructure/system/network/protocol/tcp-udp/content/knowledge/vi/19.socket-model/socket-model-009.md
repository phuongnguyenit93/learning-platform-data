# SO_REUSEADDR và SO_REUSEPORT phụ thuộc hệ điều hành

Khi một ứng dụng gọi bind để gắn socket vào địa chỉ IP và port cục bộ, hệ điều hành kiểm tra xem endpoint đó có đang được socket khác sử dụng hay không. Nếu endpoint đã được giữ, bind có thể thất bại với lỗi địa chỉ đang được sử dụng. Các tùy chọn socket như **SO_REUSEADDR** và **SO_REUSEPORT** thay đổi một phần quy tắc kiểm tra này, nhưng ý nghĩa và cách triển khai không giống nhau trên mọi hệ điều hành.

Hai tùy chọn có tên gần giống nhưng phục vụ những mục đích khác nhau. SO_REUSEADDR thường nới lỏng một số điều kiện bind để hỗ trợ khởi động lại dịch vụ, bind địa chỉ cụ thể hoặc một số kiểu nhận multicast/broadcast. SO_REUSEPORT được một số hệ điều hành hỗ trợ để nhiều socket cùng bind vào một địa chỉ và port, thường nhằm phân phối lưu lượng giữa nhiều worker. Không nên bật cả hai theo thói quen hoặc cho rằng chúng có cùng hành vi trên Linux, BSD, macOS và Windows.

Bài học này giải thích quy tắc bind, cách dùng setsockopt trước bind, khác biệt nền tảng, rủi ro bảo mật và cách kiểm tra khi gặp lỗi EADDRINUSE. Trọng tâm là hiểu chính xác mục đích của socket trước khi chọn tùy chọn.

## 1. Bind và xung đột địa chỉ/port

Một socket UDP hoặc TCP thường được gắn với endpoint cục bộ bằng lời gọi bind. Endpoint này gồm họ địa chỉ, địa chỉ IP cục bộ và port. Ví dụ:

~~~text
TCP  0.0.0.0:8080
UDP  192.168.1.20:9000
TCP  [::]:443
~~~

Địa chỉ wildcard như 0.0.0.0 thường có nghĩa socket nhận trên các giao diện IPv4 cục bộ phù hợp. Địa chỉ cụ thể như 192.168.1.20 chỉ gắn socket với giao diện/địa chỉ đó. Với IPv6, :: là wildcard; hành vi socket IPv6 có nhận cả IPv4-mapped traffic hay không còn phụ thuộc IPV6_V6ONLY và cấu hình hệ điều hành.

Nếu một socket đã bind vào endpoint xung đột, lần bind tiếp theo có thể trả lỗi:

- Trên Unix-like, thường thấy EADDRINUSE.
- Trên Windows Winsock, thường thấy WSAEADDRINUSE.

Xung đột không chỉ phụ thuộc số port. Hệ điều hành xét giao thức, địa chỉ cụ thể hay wildcard, trạng thái socket, tùy chọn đã đặt và quy tắc riêng của nền tảng. TCP và UDP có không gian endpoint tách biệt; một TCP socket và một UDP socket có thể cùng dùng một số port vì chúng là hai giao thức vận chuyển khác nhau.

### Ví dụ về wildcard và địa chỉ cụ thể

Giả sử một server đã bind TCP vào 0.0.0.0:8080. Socket đó đại diện cho port 8080 trên mọi giao diện IPv4 phù hợp. Một tiến trình khác cố bind 192.168.1.20:8080 có thể gặp xung đột vì địa chỉ cụ thể nằm trong phạm vi wildcard đã chiếm. Quy tắc chính xác khi có reuse options phụ thuộc hệ điều hành.

Nếu server chỉ bind 127.0.0.1:8080, nó chỉ phục vụ loopback IPv4. Một tiến trình khác bind vào địa chỉ LAN có thể được phép trong một số cấu hình vì hai địa chỉ cục bộ khác nhau. Đừng dùng phép thử này để suy luận một quy tắc portable; cần kiểm tra hành vi trên hệ điều hành mục tiêu.

## 2. SO_REUSEADDR dùng để làm gì?

SO_REUSEADDR là tùy chọn ở mức SOL_SOCKET. Trên nhiều hệ điều hành, nó nới lỏng một số kiểm tra khi bind để ứng dụng có thể sử dụng lại địa chỉ cục bộ trong những tình huống được hệ điều hành cho phép.

Một trường hợp phổ biến là khởi động lại TCP server. Sau khi kết nối TCP đóng, một endpoint có thể còn ở trạng thái TIME_WAIT trong một khoảng thời gian. Nếu server khởi động lại và bind cùng địa chỉ/port ngay lập tức, bind có thể thất bại nếu không có chính sách reuse phù hợp. Trên các hệ thống Unix-like phổ biến, đặt SO_REUSEADDR trước bind thường cho phép server bind lại trong một số tình huống TIME_WAIT.

Điều này không có nghĩa SO_REUSEADDR cho phép hai TCP server đang hoạt động cùng nhận một kết nối trên cùng endpoint. Nó cũng không phải lệnh xóa TIME_WAIT khỏi kernel. TCP vẫn phải bảo vệ sequence space và xử lý segment cũ theo quy tắc giao thức.

### Mẫu gọi setsockopt

~~~c
int enabled = 1;

if (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR,
               &enabled, sizeof(enabled)) < 0) {
    /* Xử lý lỗi theo hệ điều hành. */
}

/* Sau đó mới gọi bind(). */
~~~

Thứ tự rất quan trọng: tùy chọn phải được đặt trên socket trước khi bind. Đặt sau khi bind thường không thay đổi quyết định bind đã được kernel thực hiện.

### Các tình huống có thể liên quan

- Khởi động lại TCP server khi endpoint cũ còn liên quan đến TIME_WAIT.
- Bind một địa chỉ cụ thể trong khi có socket khác dùng địa chỉ khác, tùy quy tắc nền tảng.
- Một số cấu hình UDP multicast hoặc broadcast cần nhiều socket tham gia nhận cùng port.
- Ứng dụng server cần kiểm soát cách bind địa chỉ trong môi trường có nhiều giao diện.

Không nên suy ra rằng SO_REUSEADDR luôn cho phép nhiều tiến trình cùng bind cùng một địa chỉ và port. Hành vi cụ thể phụ thuộc OS, loại socket, địa chỉ wildcard/cụ thể, thứ tự bind và các tùy chọn khác.

## 3. SO_REUSEPORT dùng để làm gì?

Trên các hệ điều hành hỗ trợ SO_REUSEPORT, tùy chọn này cho phép nhiều socket bind cùng một địa chỉ IP và port theo một nhóm reuse port. Mục đích thường gặp là chạy nhiều worker hoặc nhiều tiến trình nhận lưu lượng trên cùng một service endpoint.

Ví dụ, một server có thể tạo nhiều worker, mỗi worker có socket riêng nhưng cùng bind UDP port 9000 hoặc TCP listener trên port 8080. Kernel có thể phân phối datagram hoặc kết nối mới giữa các socket trong nhóm theo chính sách của nền tảng.

~~~text
                   Client traffic
                         |
                         v
                 IP:port của dịch vụ
                         |
                  Kernel dispatch
                   /     |     \
                  v      v      v
              Socket A Socket B Socket C
               Worker  Worker  Worker
                  A      B       C
~~~

Mục tiêu là cho nhiều worker nhận trực tiếp từ kernel, có thể giảm tranh chấp trên một socket dùng chung hoặc giảm nhu cầu chuyển tiếp dữ liệu giữa các thread. Kết quả hiệu năng phụ thuộc workload, CPU affinity, số worker, thuật toán phân phối và cách ứng dụng xử lý dữ liệu.

### Điều kiện quan trọng trên Linux

Trên Linux, SO_REUSEPORT được hỗ trợ từ kernel 3.9. Các socket trong cùng nhóm phải đặt SO_REUSEPORT trước khi bind. Với socket TCP/UDP thông thường, các tiến trình tham gia nhóm còn phải đáp ứng điều kiện effective user ID giống nhau để hạn chế việc một tiến trình khác chiếm port của dịch vụ.

Kernel có thể phân phối lưu lượng giữa các socket trong nhóm. Với UDP, datagram có thể được chọn vào một socket trong nhóm; với TCP, listener được chọn cho kết nối mới. Linux còn hỗ trợ cơ chế BPF cho SO_REUSEPORT để ứng dụng kiểm soát lựa chọn socket trong những trường hợp phù hợp. Những chi tiết này là đặc tính triển khai Linux, không phải cam kết chung của API socket trên mọi hệ điều hành.

### SO_REUSEPORT không đồng nghĩa broadcast

SO_REUSEPORT không biến unicast thành broadcast và không yêu cầu kernel sao chép mọi datagram đến tất cả socket trong nhóm. Mục đích thông thường là chia tải giữa socket. Hành vi với multicast/broadcast có thể khác tùy OS và cách socket tham gia nhóm multicast.

Nếu yêu cầu của ứng dụng là mọi worker đều phải nhận cùng một thông điệp, cần thiết kế fan-out ở tầng ứng dụng hoặc dùng cơ chế multicast phù hợp. Đừng dùng SO_REUSEPORT như một cơ chế pub/sub.

## 4. So sánh SO_REUSEADDR và SO_REUSEPORT

| Thuộc tính | SO_REUSEADDR | SO_REUSEPORT |
|---|---|---|
| Mục tiêu thường gặp | Nới lỏng một số quy tắc bind/rebind | Cho nhiều socket cùng bind endpoint để chia tải hoặc dùng chung port theo quy tắc OS |
| Trường hợp TCP server restart | Thường hữu ích khi endpoint cũ còn TIME_WAIT | Không phải mục đích thay thế SO_REUSEADDR |
| Nhiều listener TCP trên cùng endpoint | Không nên giả định được phép | Có thể được hỗ trợ nếu mọi listener đáp ứng quy tắc của OS |
| Nhiều UDP socket cùng port | Có thể hỗ trợ trong một số tình huống, đặc biệt tùy multicast/broadcast và OS | Có thể tạo nhóm nhận và phân phối datagram trên OS hỗ trợ |
| Hành vi giữa các hệ điều hành | Khác nhau đáng kể | Khác nhau đáng kể; có OS không cung cấp semantics tương đương |
| Có bảo đảm mọi socket đều nhận cùng dữ liệu? | Không | Không; thường là lựa chọn một socket để phân phối unicast |

Một quy tắc thực hành hữu ích:

- Nếu cần server khởi động lại và bind lại port trong tình huống được OS cho phép, xem xét SO_REUSEADDR.
- Nếu cần nhiều worker cùng bind một endpoint và kernel phân phối lưu lượng, xem xét SO_REUSEPORT trên nền tảng hỗ trợ.
- Nếu cần nhiều ứng dụng nhận cùng một multicast group, đọc tài liệu multicast và quy tắc bind riêng của OS; không suy ra từ tên reuse option.

## 5. Khác biệt giữa Linux, BSD/macOS và Windows

Các tên tùy chọn đến từ socket API, nhưng semantics không hoàn toàn portable. Cùng một chương trình có thể bind thành công trên một OS và thất bại trên OS khác, hoặc cùng thành công nhưng phân phối lưu lượng khác nhau.

### Linux

- SO_REUSEADDR cho phép một số trường hợp bind/rebind mà không có tùy chọn thì bị từ chối. Với nhiều trường hợp bind lại địa chỉ cục bộ đang ở trạng thái liên quan đến TIME_WAIT, đây là tùy chọn quen thuộc của server TCP.
- Linux thường yêu cầu cả socket đã bind trước đó và socket bind sau đều đặt SO_REUSEADDR để áp dụng một số quy tắc reuse.
- SO_REUSEADDR không cho phép tùy ý tạo hai TCP listener hoạt động trên cùng một địa chỉ/port.
- SO_REUSEPORT cho phép nhóm socket bind cùng địa chỉ/port nếu các socket tham gia đáp ứng điều kiện, bao gồm đặt tùy chọn trước bind và điều kiện effective UID.
- SO_REUSEPORT có thể dùng để phân phối lưu lượng đến nhiều worker; Linux hỗ trợ thêm lựa chọn socket bằng BPF trong cấu hình phù hợp.

### BSD và macOS

Các hệ BSD và macOS có lịch sử semantics reuse khác Linux. SO_REUSEADDR thường được dùng trong server restart và một số trường hợp multicast. SO_REUSEPORT có thể có vai trò khác so với Linux; trên một số hệ thống, nó liên quan đến cho phép nhiều socket bind cùng port và có thể tương tác với SO_REUSEADDR.

Không nên lấy điều kiện effective UID, thuật toán phân phối hay quy tắc hai socket cùng đặt option của Linux áp dụng cho BSD/macOS. Cần đọc man page của phiên bản hệ điều hành cụ thể và kiểm tra bằng chương trình nhỏ có kiểm soát.

### Windows

Winsock có SO_REUSEADDR, nhưng cách dùng và hệ quả bảo mật khác với mô hình Linux thường được mô tả. Trên Windows, SO_REUSEADDR có thể cho phép bind vào port đang được socket khác sử dụng trong những điều kiện nhất định; hành vi nhận dữ liệu khi nhiều socket cùng bind có thể không xác định hoặc phụ thuộc thứ tự và cấu hình. Điều này có thể tạo nguy cơ một ứng dụng khác chiếm port mà ứng dụng server tưởng rằng mình đang độc quyền.

Windows cung cấp SO_EXCLUSIVEADDRUSE để ứng dụng server yêu cầu quyền sử dụng địa chỉ/port một cách độc quyền. Server thông thường cần cân nhắc tùy chọn này để tránh ứng dụng khác bind cạnh tranh. SO_REUSEPORT theo nghĩa nhóm load balancing của Linux không phải là một tùy chọn Winsock portable tương đương; không nên giả định mã Linux dùng SO_REUSEPORT sẽ biên dịch và hoạt động như nhau trên Windows.

### Bảng ghi nhớ theo nền tảng

| Nền tảng | SO_REUSEADDR | SO_REUSEPORT / lựa chọn liên quan |
|---|---|---|
| Linux | Rebind trong một số tình huống; quy tắc phụ thuộc các socket cùng đặt option và endpoint | Hỗ trợ nhóm socket cùng bind, thường dùng để phân phối tải |
| BSD/macOS | Có semantics riêng, thường gặp ở server restart và multicast | Có hỗ trợ trên nhiều hệ BSD/macOS nhưng chi tiết không đồng nhất với Linux |
| Windows | Có thể cho phép bind trùng trong các trường hợp nhất định; cần chú ý rủi ro chiếm port | SO_EXCLUSIVEADDRUSE dùng để yêu cầu độc quyền; không giả định có SO_REUSEPORT tương đương Linux |

Đây là hướng dẫn định hướng, không phải bảng thay thế tài liệu chính thức. Phiên bản kernel, Winsock, cấu hình dual-stack và loại socket có thể làm thay đổi kết quả. Khi phát triển đa nền tảng, hãy dùng abstraction của thư viện mạng và kiểm thử trên từng OS mục tiêu.

## 6. Ví dụ cấu hình TCP server

Một TCP server kiểu Unix có thể đặt SO_REUSEADDR trước bind để hỗ trợ khởi động lại trong những trường hợp phù hợp:

~~~c
int fd = socket(AF_INET, SOCK_STREAM, 0);
if (fd < 0) {
    /* Xử lý lỗi socket. */
}

int enabled = 1;
if (setsockopt(fd, SOL_SOCKET, SO_REUSEADDR,
               &enabled, sizeof(enabled)) < 0) {
    /* Xử lý lỗi setsockopt. */
}

struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(8080);
addr.sin_addr.s_addr = htonl(INADDR_ANY);

if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
    /* Xử lý EADDRINUSE hoặc lỗi khác. */
}

if (listen(fd, 128) < 0) {
    /* Xử lý lỗi listen. */
}
~~~

Đây là mẫu minh họa cho môi trường POSIX. Trên Windows, kiểu dữ liệu, hàm khởi tạo Winsock và lựa chọn bảo vệ port độc quyền khác nhau. Không sao chép nguyên đoạn code này vào ứng dụng Windows mà không điều chỉnh.

### Khi nào dùng SO_REUSEPORT cho TCP?

Trên Linux hoặc OS hỗ trợ semantics tương ứng, nhiều worker có thể tạo listener socket riêng và đặt SO_REUSEPORT trước bind. Mỗi worker bind cùng IP/port rồi gọi listen. Kernel chọn một listener cho kết nối mới theo cơ chế của nền tảng.

~~~text
Worker 1: socket -> SO_REUSEPORT -> bind(:8080) -> listen()
Worker 2: socket -> SO_REUSEPORT -> bind(:8080) -> listen()
Worker 3: socket -> SO_REUSEPORT -> bind(:8080) -> listen()
~~~

Không phải mọi framework cần tự triển khai mô hình này. Một số server dùng một listener rồi chia socket accepted cho worker; một số runtime có cơ chế cluster riêng. Hãy đo throughput, tail latency, phân bố kết nối và độ ổn định trước khi chọn kiến trúc.

## 7. Ví dụ cấu hình UDP server

Một UDP server có thể cần nhiều worker nhận trên cùng port. Trên Linux hỗ trợ SO_REUSEPORT, mỗi worker có thể tạo socket riêng và đặt option trước bind:

~~~c
int fd = socket(AF_INET, SOCK_DGRAM, 0);
if (fd < 0) {
    /* Xử lý lỗi socket. */
}

int enabled = 1;
if (setsockopt(fd, SOL_SOCKET, SO_REUSEPORT,
               &enabled, sizeof(enabled)) < 0) {
    /* Xử lý lỗi setsockopt. */
}

struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(9000);
addr.sin_addr.s_addr = htonl(INADDR_ANY);

if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
    /* Xử lý lỗi bind. */
}

/* Worker nhận datagram bằng recvfrom() hoặc recvmsg(). */
~~~

Các worker phải tham gia nhóm theo điều kiện của Linux. Kernel có thể phân phối datagram unicast đến một socket trong nhóm. Ứng dụng cần xác nhận phân bố có phù hợp không; một số peer hoặc flow có thể được ánh xạ nhất quán vào cùng worker, nên số packet giữa các worker không nhất thiết cân bằng tuyệt đối.

Nếu chỉ đặt SO_REUSEADDR, kết quả bind và phân phối datagram có thể khác theo hệ điều hành. Đừng dùng SO_REUSEADDR như một giải pháp load balancing portable.

## 8. SO_REUSEADDR không thay thế multicast membership

Một số ứng dụng UDP cần nhiều tiến trình hoặc socket nhận cùng một nhóm multicast. Trong trường hợp đó, reuse option chỉ giải quyết một phần quy tắc bind. Mỗi socket còn phải tham gia multicast group bằng tùy chọn phù hợp, ví dụ IP_ADD_MEMBERSHIP cho IPv4 hoặc IPV6_JOIN_GROUP cho IPv6.

~~~text
Bind UDP socket vào port nhóm
          |
          v
Đặt tùy chọn reuse phù hợp với OS
          |
          v
Join multicast group trên giao diện cần nhận
          |
          v
Nhận datagram multicast
~~~

Các socket tham gia cùng nhóm có thể nhận bản sao multicast theo quy tắc của hệ điều hành và cấu hình giao diện. Điều này khác với unicast load balancing của SO_REUSEPORT. Cần kiểm tra cả địa chỉ group, interface, TTL/hop limit, IGMP/MLD và chính sách router/switch.

## 9. Rủi ro bảo mật và quyền sở hữu port

Reuse options ảnh hưởng đến việc tiến trình nào có thể bind vào một endpoint. Nếu dùng sai, ứng dụng có thể nhận dữ liệu ngoài dự kiến hoặc để tiến trình khác chiếm port.

Trên Windows, SO_REUSEADDR đặc biệt cần thận trọng khi server cần độc quyền port. SO_EXCLUSIVEADDRUSE được thiết kế cho trường hợp server muốn ngăn socket khác bind cùng địa chỉ/port trong các điều kiện liên quan. Cấu hình thứ tự option và bind cần tuân theo tài liệu Winsock.

Trên Linux, điều kiện effective UID khi tham gia nhóm SO_REUSEPORT giúp ngăn người dùng khác dễ dàng tham gia nhóm socket của dịch vụ. Dù vậy, quyền truy cập hệ thống, namespace, container và cấu hình mạng vẫn cần được xem xét.

Các nguyên tắc an toàn:

- Chỉ bật reuse option khi có yêu cầu rõ ràng.
- Đặt option trước bind và kiểm tra lỗi setsockopt.
- Dùng quyền hệ điều hành và tài khoản dịch vụ phù hợp.
- Tránh để tiến trình không tin cậy bind vào port nhạy cảm.
- Kiểm tra socket nào đang giữ port trước khi thay đổi cấu hình.
- Không dựa vào reuse option để thay thế firewall, xác thực hoặc kiểm soát truy cập.

## 10. Chẩn đoán lỗi bind và phân phối lưu lượng

Khi bind thất bại hoặc worker không nhận dữ liệu như dự kiến, kiểm tra theo thứ tự:

1. **Xác định endpoint chính xác:** TCP hay UDP, IPv4 hay IPv6, wildcard hay địa chỉ cụ thể, port nào?
2. **Tìm socket đang giữ port:** kiểm tra tiến trình, địa chỉ bind và trạng thái socket.
3. **Xác minh option:** SO_REUSEADDR hoặc SO_REUSEPORT đã được đặt trên socket trước bind chưa? Có lỗi setsockopt bị bỏ qua không?
4. **Kiểm tra điều kiện nhóm:** với SO_REUSEPORT trên Linux, tất cả socket tham gia đã đặt option và có cùng effective UID chưa?
5. **Kiểm tra wildcard và dual-stack:** socket IPv6 wildcard có thể ảnh hưởng bind IPv4 tùy IPV6_V6ONLY và cấu hình hệ thống.
6. **Kiểm tra chính sách OS:** đọc tài liệu đúng phiên bản Linux/BSD/macOS/Windows; không suy luận từ máy khác.
7. **Quan sát lưu lượng:** xác nhận packet đến máy và port bằng Wireshark/tcpdump; sau đó xác nhận worker nào thực sự đọc socket.

### Lệnh kiểm tra thường dùng

Trên Linux:

~~~bash
ss -ltnp
ss -lunp
sudo lsof -nP -iTCP:8080
sudo lsof -nP -iUDP:9000
~~~

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8080
Get-NetUDPEndpoint -LocalPort 9000
netstat -ano
~~~

Trên macOS, có thể dùng lsof để xem socket và tiến trình đang giữ port:

~~~bash
sudo lsof -nP -i :8080
~~~

Lệnh và quyền hiển thị PID có thể khác theo phiên bản và quyền người dùng. Nếu công cụ không hiện tiến trình, thử với quyền phù hợp và xác nhận port đang được bind trên đúng network namespace.

### Quan sát packet và socket

Wireshark có thể lọc lưu lượng:

~~~text
tcp.port == 8080
udp.port == 9000
ip.addr == 192.0.2.10 && udp.port == 9000
~~~

tcpdump trên Linux:

~~~bash
sudo tcpdump -nn -i any 'tcp port 8080'
sudo tcpdump -nn -i any 'udp port 9000'
~~~

Nếu packet đến đúng IP/port nhưng ứng dụng không nhận, kiểm tra bind address, socket buffer, firewall cục bộ và cách kernel phân phối. Nếu một worker nhận hầu hết lưu lượng, xem xét thuật toán phân phối, tính chất flow, số worker và cấu hình CPU. Không kết luận SO_REUSEPORT bị lỗi chỉ từ một phép đo ngắn hoặc một peer gửi ít packet.

## 11. Các sai lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| SO_REUSEADDR và SO_REUSEPORT là hai tên cho cùng một chức năng. | Chúng có mục đích và semantics khác nhau; SO_REUSEPORT thường liên quan đến nhiều socket cùng bind và phân phối tải trên OS hỗ trợ. |
| Bật SO_REUSEADDR luôn cho phép hai TCP server cùng listen một endpoint. | Không. Nó không phải cơ chế cho phép tùy ý nhiều listener hoạt động trên cùng endpoint. |
| SO_REUSEPORT luôn phân phối đều packet cho mọi worker. | Kernel dùng thuật toán của nền tảng; phân bố có thể phụ thuộc flow và không nhất thiết cân bằng tuyệt đối. |
| Một chương trình dùng được trên Linux sẽ có hành vi giống trên Windows. | Winsock có semantics và lựa chọn bảo vệ port khác; phải kiểm tra từng nền tảng. |
| SO_REUSEADDR xóa TIME_WAIT. | Nó chỉ ảnh hưởng quy tắc bind trong một số trường hợp; kernel vẫn quản lý TCP state theo giao thức. |
| SO_REUSEPORT làm mọi socket nhận bản sao của cùng datagram unicast. | Thông thường nó chọn socket để phân phối; fan-out cần cơ chế khác. |
| Reuse option thay thế firewall hoặc xác thực. | Reuse chỉ ảnh hưởng bind/socket; nó không kiểm soát quyền truy cập ở tầng ứng dụng hay mạng. |

## 12. Ghi nhớ

- Bind gắn socket với địa chỉ IP và port cục bộ; xung đột phụ thuộc giao thức, địa chỉ wildcard/cụ thể, trạng thái và quy tắc hệ điều hành.
- SO_REUSEADDR nới lỏng một số điều kiện bind/rebind, thường hữu ích khi server khởi động lại hoặc trong một số cấu hình multicast.
- SO_REUSEPORT trên hệ điều hành hỗ trợ cho phép nhiều socket cùng bind một endpoint và thường dùng để phân phối lưu lượng giữa worker.
- Trên Linux, các socket trong nhóm SO_REUSEPORT phải đặt option trước bind và đáp ứng điều kiện effective UID.
- BSD/macOS và Windows có semantics khác Linux. Windows còn có SO_EXCLUSIVEADDRUSE để server yêu cầu quyền bind độc quyền.
- Đặt option trước bind; luôn kiểm tra lỗi setsockopt và bind.
- SO_REUSEPORT không phải cơ chế broadcast; SO_REUSEADDR không phải load balancer portable.
- Reuse options không thay thế multicast membership, firewall, xác thực hoặc kiểm soát quyền sở hữu port.
- Khi debug, kiểm tra endpoint, tiến trình giữ port, option, wildcard/dual-stack, quy tắc OS và packet capture.

### Tự kiểm tra

1. SO_REUSEADDR và SO_REUSEPORT giải quyết hai nhu cầu khác nhau nào?
2. Vì sao một TCP server có thể cần SO_REUSEADDR khi khởi động lại sau khi kết nối cũ vừa đóng?
3. Trên Linux, những điều kiện quan trọng nào áp dụng cho các socket tham gia cùng nhóm SO_REUSEPORT?
4. Vì sao không nên giả định SO_REUSEADDR trên Windows có hành vi giống Linux?
5. Server Windows cần cân nhắc SO_EXCLUSIVEADDRUSE trong tình huống nào?
6. Một UDP server có bốn worker cùng bind port bằng SO_REUSEPORT. Vì sao không thể kết luận mỗi worker sẽ nhận đúng 25% datagram?
7. Nếu nhiều socket cần nhận cùng multicast group, vì sao reuse option vẫn chưa đủ và còn cần thao tác nào?
8. Khi bind trả EADDRINUSE, hãy nêu thứ tự kiểm tra để xác định socket hoặc tiến trình đang gây xung đột.
