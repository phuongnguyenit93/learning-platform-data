# lsof: ánh xạ socket với tiến trình

Khi một dịch vụ TCP/UDP không khởi động được, cổng đã bị chiếm dụng, hoặc một kết nối có vẻ bất thường, câu hỏi đầu tiên thường là: **tiến trình nào đang giữ socket này?** Công cụ lsof trả lời bằng cách liệt kê các file đang được tiến trình mở. Trên hệ điều hành Unix-like, socket cũng được biểu diễn như một file descriptor, vì vậy lsof có thể nối thông tin mạng với tiến trình, PID, người dùng và descriptor đang giữ socket.

lsof hữu ích khi cần tìm tiến trình đang LISTEN trên một TCP port, xem các kết nối ESTABLISHED, tìm UDP endpoint, hoặc kiểm tra những socket mà một PID đang sử dụng. Tuy nhiên, kết quả là ảnh chụp trạng thái tại thời điểm chạy lệnh. Quyền truy cập, network namespace, container, race khi tiến trình thoát và việc nhiều tiến trình cùng chia sẻ socket đều có thể ảnh hưởng cách diễn giải.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, chương **Công cụ chẩn đoán**. Nội dung tập trung vào cách dùng lsof để ánh xạ socket với tiến trình, đọc kết quả, xử lý các tình huống thường gặp và phối hợp với ss, netstat, Wireshark hoặc log ứng dụng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao socket xuất hiện trong danh sách file descriptor của tiến trình.
- Đọc các cột COMMAND, PID, USER, FD, TYPE và NAME của lsof.
- Tìm tiến trình đang LISTEN trên TCP port cụ thể.
- Liệt kê TCP connection và UDP endpoint.
- Lọc socket theo PID, port, protocol, địa chỉ hoặc họ IP.
- Hiểu khi nào cần quyền quản trị và vì sao kết quả có thể thiếu.
- Nhận biết giới hạn khi nhiều tiến trình chia sẻ socket hoặc socket thay đổi trong lúc kiểm tra.
- Dùng lsof cùng ss, fuser, netstat và công cụ hệ điều hành để xác minh kết quả.

## 1. lsof là gì?

Tên lsof xuất phát từ list open files. Trên Unix và các hệ điều hành tương tự, nhiều tài nguyên được tiến trình truy cập thông qua file descriptor, bao gồm:

- File thông thường và thư mục.
- Pipe và FIFO.
- Terminal và thiết bị.
- Socket mạng và Unix domain socket.

Khi ứng dụng tạo TCP socket, bind vào địa chỉ/cổng hoặc thiết lập kết nối, kernel cấp một socket object. Tiến trình giữ một file descriptor tham chiếu đến socket đó. lsof đọc thông tin tiến trình và descriptor mà hệ điều hành cho phép truy cập, rồi hiển thị mối liên hệ giữa tiến trình và socket.

~~~text
Ứng dụng / Process
       |
       | file descriptor, ví dụ FD 7
       v
Bảng descriptor của tiến trình
       |
       v
Socket object trong kernel
       |
       +---- Local IP:port
       +---- Remote IP:port
       +---- TCP state hoặc UDP endpoint
       |
       v
      Mạng
~~~

lsof không tạo kết nối, không gửi packet và không thay đổi trạng thái socket. Đây là công cụ quan sát cục bộ để trả lời tiến trình nào đang giữ tham chiếu đến socket tại thời điểm truy vấn.

### Socket là file descriptor, nhưng không phải file thông thường

Trong output, socket thường có TYPE là IPv4, IPv6 hoặc unix, và FD có thể có hậu tố cho biết quyền truy cập. Ví dụ:

- FD 7u: descriptor số 7 được mở để đọc/ghi.
- FD 3r: descriptor số 3 chỉ đọc.
- FD 5w: descriptor số 5 chỉ ghi.

Với socket TCP, descriptor có thể đại diện cho socket đang LISTEN hoặc một kết nối cụ thể. Với UDP, descriptor thường đại diện cho socket được bind vào một local endpoint; UDP không có trạng thái LISTEN giống TCP.

## 2. Cài đặt và quyền truy cập

lsof thường có sẵn hoặc được cung cấp qua package manager trên Linux và macOS.

Trên Debian/Ubuntu:

~~~bash
sudo apt install lsof
~~~

Trên Fedora/RHEL family:

~~~bash
sudo dnf install lsof
~~~

Trên macOS, lsof thường có sẵn trong hệ thống. Nếu không tìm thấy, kiểm tra PATH và công cụ hệ thống trước khi cài thêm.

### Vì sao thường cần sudo?

Người dùng thường chỉ xem được đầy đủ các file descriptor của tiến trình mà họ có quyền truy cập. Khi kiểm tra socket thuộc user khác, tiến trình hệ thống hoặc service chạy với quyền cao, lsof có thể bỏ sót hoặc không đọc được một số thông tin.

~~~bash
lsof -nP -iTCP:8080
sudo lsof -nP -iTCP:8080
~~~

Chỉ dùng quyền quản trị trong phạm vi được phép. Output có thể tiết lộ tên tiến trình, user, địa chỉ nội bộ, port và cấu trúc dịch vụ. Hãy bảo vệ output khi chia sẻ.

## 3. Cấu trúc output của lsof

Ví dụ minh họa:

~~~text
COMMAND    PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
api-server 2410 app    7u  IPv4  81234      0t0  TCP *:8080 (LISTEN)
api-server 2410 app    9u  IPv4  81241      0t0  TCP 192.0.2.10:8080->192.0.2.50:53122 (ESTABLISHED)
worker     2577 app    5u  IPv6  92311      0t0  TCP [2001:db8::10]:443->[2001:db8::20]:51000 (ESTABLISHED)
~~~

Các cột thường gặp:

| Cột | Ý nghĩa |
|---|---|
| COMMAND | Tên lệnh hoặc tiến trình |
| PID | Process ID |
| USER | User sở hữu tiến trình |
| FD | File descriptor và mode truy cập |
| TYPE | Loại đối tượng, ví dụ IPv4, IPv6 hoặc unix |
| DEVICE | Thông tin device/kernel tùy hệ điều hành |
| SIZE/OFF | Kích thước hoặc offset; với socket thường không phải kích thước payload |
| NODE | Node ID; với socket có thể là socket inode |
| NAME | Địa chỉ, port, cặp endpoint hoặc trạng thái |

### Đọc cột NAME

Một số dạng thường thấy:

- TCP *:8080 (LISTEN): socket TCP đang lắng nghe trên wildcard IPv4.
- TCP 127.0.0.1:8080 (LISTEN): chỉ bind loopback IPv4.
- TCP [::]:8080 (LISTEN): wildcard IPv6; nhận IPv4-mapped traffic hay không phụ thuộc cấu hình socket và hệ điều hành.
- TCP 192.0.2.10:53122->198.51.100.20:443 (ESTABLISHED): kết nối TCP với local và remote endpoint.
- UDP *:5353: UDP socket gắn với local port 5353; không có trạng thái LISTEN kiểu TCP.

Tên địa chỉ và trạng thái chính xác phụ thuộc platform, cấu hình lsof và hệ điều hành. Dùng tùy chọn -nP để giữ địa chỉ IP và port ở dạng số, giúp output ổn định và tránh DNS/service-name lookup.

## 4. Tìm tiến trình đang LISTEN trên TCP port

Đây là tình huống phổ biến khi ứng dụng báo lỗi address already in use hoặc port already allocated.

Tìm tiến trình lắng nghe TCP port 8080:

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Tìm listener trên TCP port 443:

~~~bash
sudo lsof -nP -iTCP:443 -sTCP:LISTEN
~~~

Tìm tất cả TCP listener:

~~~bash
sudo lsof -nP -iTCP -sTCP:LISTEN
~~~

Ý nghĩa các tùy chọn:

- -iTCP: chọn các Internet socket dùng TCP.
- :8080: giới hạn theo port 8080.
- -sTCP:LISTEN: giới hạn theo TCP state LISTEN.
- -n: không phân giải địa chỉ IP thành hostname.
- -P: không chuyển port number thành service name.

Nếu lệnh trả về PID, có thể xem chi tiết tiến trình:

~~~bash
ps -fp 2410
~~~

Thay PID ví dụ bằng PID thực tế. Trước khi restart hoặc dừng tiến trình, xác minh đó là service dự kiến và kiểm tra ảnh hưởng đến người dùng hoặc workload khác. Việc tìm được PID không tự động có nghĩa tiến trình đó nên bị kết thúc.

### Chỉ lấy PID

Có thể yêu cầu lsof chỉ in PID:

~~~bash
sudo lsof -t -nP -iTCP:8080 -sTCP:LISTEN
~~~

Đầu ra này tiện cho script, nhưng sẽ bỏ mất tên command, user, FD và endpoint. Trong quá trình chẩn đoán thủ công, nên xem output đầy đủ trước để tránh hành động nhầm PID.

## 5. Liệt kê TCP connection

Xem các kết nối TCP đang ở trạng thái ESTABLISHED:

~~~bash
sudo lsof -nP -iTCP -sTCP:ESTABLISHED
~~~

Xem các kết nối TCP liên quan một port:

~~~bash
sudo lsof -nP -iTCP:443
~~~

Xem socket mạng của một tiến trình:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

Ở lệnh cuối, -a yêu cầu kết hợp các tiêu chí chọn theo phép AND: descriptor phải thuộc PID đã chọn và là Internet socket. Nếu bỏ -a, các nhóm tiêu chí chọn của lsof thường được kết hợp theo phép OR, có thể trả về nhiều file hơn mong đợi.

### Phân biệt local và remote endpoint

Với một dòng ESTABLISHED, đọc NAME theo dạng:

~~~text
local-address:local-port->remote-address:remote-port
~~~

Ví dụ:

~~~text
TCP 192.0.2.10:53122->198.51.100.20:443 (ESTABLISHED)
~~~

Có thể diễn giải:

- Local IP: 192.0.2.10.
- Local ephemeral port: 53122.
- Remote IP: 198.51.100.20.
- Remote service port: 443.
- TCP state: ESTABLISHED.

Đây là góc nhìn của máy đang chạy lsof. Nếu có NAT, proxy hoặc load balancer, endpoint nhìn thấy ở host này có thể khác endpoint được quan sát từ host khác.

## 6. Liệt kê UDP socket

Tìm UDP endpoint:

~~~bash
sudo lsof -nP -iUDP
~~~

Tìm UDP port 5353:

~~~bash
sudo lsof -nP -iUDP:5353
~~~

Tìm UDP port 53:

~~~bash
sudo lsof -nP -iUDP:53
~~~

UDP không có handshake và state machine kết nối như TCP. Vì vậy, không dùng -sTCP:LISTEN để lọc UDP. Một UDP socket có thể bind vào port và nhận datagram mà không xuất hiện trạng thái LISTEN.

### UDP connected socket

Ứng dụng có thể gọi connect() trên UDP socket để đặt default peer. Điều này không tạo handshake TCP và không chứng minh remote endpoint đã sẵn sàng. Kernel dùng peer đó làm đích mặc định cho send và có thể lọc datagram nhận theo peer tùy API/platform.

Do đó, output UDP có thể có endpoint remote hoặc chỉ có local bind endpoint. Hãy hiểu connect() trên UDP theo semantics datagram, không diễn giải nó như một TCP connection đã thiết lập.

## 7. Lọc theo PID, user, host và họ địa chỉ

### Theo PID

Xem các file descriptor của một tiến trình:

~~~bash
sudo lsof -p 2410
~~~

Chỉ xem Internet socket của tiến trình:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

Xem tất cả TCP socket của PID:

~~~bash
sudo lsof -nP -a -p 2410 -iTCP
~~~

### Theo user

Xem Internet socket thuộc user app:

~~~bash
sudo lsof -nP -u app -i
~~~

Tên user phải tồn tại trên máy. Một số phiên bản lsof hỗ trợ biểu thức user phức tạp; khi cần lọc chính xác, xác minh cú pháp theo man page của hệ điều hành.

### Theo địa chỉ hoặc host

lsof hỗ trợ biểu thức Internet address qua tùy chọn -i. Ví dụ:

~~~bash
sudo lsof -nP -i@192.0.2.10
~~~

Lọc TCP port 443:

~~~bash
sudo lsof -nP -iTCP:443
~~~

Lọc IPv4 hoặc IPv6:

~~~bash
sudo lsof -nP -i4
sudo lsof -nP -i6
~~~

Nếu cần một địa chỉ cụ thể, kiểm tra cách phiên bản lsof trên máy diễn giải hostname, địa chỉ, protocol và port trong biểu thức -i. Dùng -n để tránh việc phân giải tên làm chậm hoặc thay đổi cách hiển thị.

### AND và OR trong lựa chọn

lsof có thể nhận nhiều tiêu chí chọn. Theo mặc định, nhiều nhóm lựa chọn có thể được kết hợp theo OR. Tùy chọn -a yêu cầu kết hợp AND.

Ví dụ tìm socket Internet của một PID:

~~~bash
sudo lsof -nP -a -p 2410 -i
~~~

Ví dụ tìm TCP listener trên port 8080 không cần kết hợp PID:

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Khi kết quả quá rộng, hãy thêm -a và kiểm tra lại nhóm lựa chọn thay vì giả định các điều kiện đã được kết hợp như biểu thức shell.

## 8. Tìm Unix domain socket

Không phải mọi socket đều dùng IP và TCP/UDP. Ứng dụng local có thể giao tiếp qua Unix domain socket, thường dùng cho IPC giữa process trên cùng máy.

Liệt kê Unix domain socket:

~~~bash
sudo lsof -U
~~~

Tìm socket theo đường dẫn nếu tên socket được hiển thị:

~~~bash
sudo lsof -nP | grep '/run/example.sock'
~~~

Unix domain socket không có IP/port mạng. Nếu service local không xuất hiện trong -i, hãy kiểm tra -U hoặc đường dẫn socket trong cấu hình ứng dụng.

## 9. Hiểu các trạng thái TCP khi đọc lsof

lsof có thể hiển thị TCP state bên cạnh endpoint. Một số state quan trọng:

| State | Ý nghĩa |
|---|---|
| LISTEN | Socket chờ yêu cầu kết nối mới |
| ESTABLISHED | Kết nối đã thiết lập, có thể truyền dữ liệu |
| SYN_SENT | Local đã gửi SYN và đang chờ phản hồi |
| SYN_RECEIVED | Đã nhận SYN và đang chờ bước tiếp theo của handshake |
| FIN_WAIT_1 | Local đã gửi FIN và chờ ACK/đóng tiếp |
| FIN_WAIT_2 | FIN local đã được ACK; chờ peer kết thúc chiều gửi |
| CLOSE_WAIT | Peer đã gửi FIN; local application chưa đóng chiều gửi |
| LAST_ACK | Local đã gửi FIN sau khi nhận FIN của peer và chờ ACK cuối |
| TIME_WAIT | TCP giữ trạng thái chờ để xử lý segment trễ và đảm bảo đóng kết nối an toàn |

Các state là trạng thái TCP, không phải trạng thái tiến trình. Ví dụ, CLOSE_WAIT thường cho biết peer đã đóng chiều gửi nhưng ứng dụng local vẫn chưa đóng socket của mình. Nhiều socket CLOSE_WAIT kéo dài có thể gợi ý ứng dụng quên close hoặc một đường xử lý cleanup bị kẹt.

TIME_WAIT thường là trạng thái bình thường sau khi một endpoint chủ động đóng kết nối. Không nên coi mọi TIME_WAIT là leak hoặc lỗi.

## 10. Dùng lsof để xử lý sự cố thường gặp

### Tình huống A: ứng dụng báo port đã được sử dụng

Giả sử server không bind được TCP port 8080.

~~~bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Quy trình:

1. Xác định PID và command đang giữ listener.
2. Xem user và FD để biết service chạy dưới tài khoản nào.
3. Kiểm tra thông tin tiến trình bằng ps hoặc công cụ quản lý service.
4. Xác định đó là instance dự kiến, instance cũ hay ứng dụng khác.
5. Kiểm tra cấu hình bind address và IPv4/IPv6.
6. Chỉ restart hoặc dừng tiến trình theo quy trình vận hành được phép.

Không nên dùng lệnh kill tự động ngay sau khi lấy PID. PID có thể đã được tái sử dụng hoặc listener thuộc service quan trọng.

### Tình huống B: có kết nối đến server nhưng không biết process nào tạo ra

Xem các TCP connection:

~~~bash
sudo lsof -nP -iTCP -sTCP:ESTABLISHED
~~~

Lọc theo port dịch vụ:

~~~bash
sudo lsof -nP -iTCP:8443
~~~

Đọc COMMAND, PID, USER và local/remote endpoint. Sau đó đối chiếu PID với log ứng dụng, connection ID và thời điểm request.

### Tình huống C: tiến trình có quá nhiều kết nối outbound

~~~bash
sudo lsof -nP -a -p 2410 -iTCP
~~~

Đếm số dòng connection theo PID hoặc remote endpoint bằng công cụ xử lý output phù hợp. Kiểm tra:

- Có nhiều connection đến cùng một remote service không?
- Kết nối có ở ESTABLISHED quá lâu không?
- Có nhiều CLOSE_WAIT hoặc SYN_SENT bất thường không?
- Ứng dụng có connection pool và timeout đúng không?
- Downstream có chậm hoặc không phản hồi không?

lsof cho biết socket đang mở; nó không tự xác định nguyên nhân latency hay packet loss. Kết hợp ss, metrics, log và packet capture.

### Tình huống D: UDP service không nhận được datagram

Tìm process giữ UDP endpoint:

~~~bash
sudo lsof -nP -iUDP:9000
~~~

Nếu socket tồn tại, kiểm tra:

- Địa chỉ bind là wildcard hay chỉ loopback.
- Port thực tế có đúng cấu hình không.
- Process có đang chạy trong network namespace khác không.
- Firewall có cho phép datagram đến không.
- Socket receive queue có bị drop không.
- Ứng dụng có nhận datagram nhưng parser từ chối không.

lsof chỉ xác nhận socket được mở; nó không chứng minh packet đã đến host hoặc được ứng dụng xử lý.

### Tình huống E: nhiều socket CLOSE_WAIT

~~~bash
sudo lsof -nP -iTCP -sTCP:CLOSE_WAIT
~~~

CLOSE_WAIT xuất hiện sau khi peer gửi FIN và local TCP stack đã thông báo EOF cho ứng dụng. Ứng dụng cần đóng socket khi đã xử lý xong. Nếu state tích lũy, kiểm tra:

- Code có xử lý EOF trong mọi nhánh không?
- Exception có bỏ qua cleanup không?
- Worker có giữ reference đến socket quá lâu không?
- Có callback hoặc task bất đồng bộ không hoàn tất?
- Connection pool có trả socket về pool sai trạng thái không?

Đừng kết luận chỉ từ một snapshot. Lấy nhiều mẫu theo thời gian và đối chiếu với số lượng connection đang hoạt động.

## 11. Giới hạn và các trường hợp cần thận trọng

### Kết quả là snapshot

Trong lúc lsof chạy, process có thể thoát, socket có thể đóng hoặc port có thể được tái sử dụng. Một dòng output có thể không còn đúng ngay sau khi lệnh hoàn tất.

Nếu kết quả thay đổi liên tục:

- Chạy lại lsof và so sánh timestamp.
- Ghi nhận PID cùng thời điểm.
- Kiểm tra process start time nếu cần phân biệt PID được tái sử dụng.
- Dùng ss hoặc công cụ hệ điều hành để xác minh trạng thái socket.
- Dùng packet capture nếu cần biết packet thực sự đi qua interface.

### Nhiều process có thể cùng tham chiếu socket

Socket descriptor có thể được kế thừa sau fork, được duplicate hoặc được chia sẻ giữa thread/process theo kiến trúc ứng dụng. Vì vậy, nhiều PID có thể xuất hiện cho cùng socket inode hoặc cùng endpoint.

Không nên giả định một socket chỉ có một dòng hoặc một PID duy nhất. Hãy kiểm tra FD, inode, process tree và cơ chế socket activation.

### Quyền và procfs

Trên Linux, lsof thường dựa vào thông tin trong /proc và các giao diện kernel. Cấu hình hidepid, container isolation, quyền user hoặc chính sách bảo mật có thể làm kết quả không đầy đủ.

Nếu lsof không hiển thị PID:

- Kiểm tra quyền chạy lệnh.
- Kiểm tra process có nằm trong namespace khác không.
- Xác minh lsof có phiên bản tương thích với kernel.
- Kiểm tra socket có thuộc kernel service hoặc đối tượng không được hiển thị như file descriptor user process không.

### Network namespace và container

Mỗi network namespace có thể có bảng interface, route và socket riêng. Một lệnh chạy bên trong container có thể chỉ thấy process và socket trong namespace mà nó được phép quan sát.

Khi điều tra container:

1. Xác định container và host PID tương ứng.
2. Kiểm tra network namespace của process.
3. Chạy lsof trong đúng môi trường hoặc từ host với quyền phù hợp.
4. So sánh port trong container với port được publish/NAT ra host.
5. Dùng ss trong namespace thích hợp để xác minh socket state.

Port 8080 bên trong container có thể được publish thành port 18080 trên host. lsof trong container và lsof trên host có thể hiển thị endpoint khác nhau vì chúng quan sát hai lớp khác nhau.

### IPv4 và IPv6

Một listener wildcard IPv6 có thể hoặc không nhận kết nối IPv4-mapped tùy cấu hình dual-stack của socket và hệ điều hành. Nếu một port có vẻ đã được sử dụng nhưng lsof chỉ hiện IPv6, kiểm tra bind option và listener IPv4 riêng.

Đừng suy luận rằng một listener IPv6 luôn chiếm cùng phạm vi với IPv4. Xác minh bằng ss, cấu hình ứng dụng và thử kết nối từ cả hai họ địa chỉ trong môi trường kiểm soát.

## 12. Kết hợp lsof với công cụ khác

lsof trả lời câu hỏi process nào đang giữ socket. Những công cụ khác bổ sung góc nhìn về socket state, traffic hoặc mapping trên nền tảng cụ thể.

| Công cụ | Thông tin chính | Ví dụ |
|---|---|---|
| lsof | PID, FD, user, endpoint và socket state | sudo lsof -nP -iTCP:8080 |
| ss | Socket table và TCP state; có thể hiển thị process | sudo ss -lntp |
| fuser | PID đang dùng file hoặc port | sudo fuser -v 8080/tcp |
| netstat | Network connection và listener trên hệ thống cũ | netstat -ano trên Windows |
| Wireshark | Packet, handshake, retransmission và payload đã giải mã | Display filter theo TCP/UDP |
| tcpdump | Capture packet theo BPF filter | tcpdump -ni eth0 tcp port 443 |
| ps | Thông tin tiến trình | ps -fp 2410 |

### Linux: ss

Xem TCP listener cùng process:

~~~bash
sudo ss -lntp
~~~

Xem TCP/UDP socket:

~~~bash
sudo ss -tunap
~~~

ss thường nhanh và trực tiếp khi cần xem socket table. lsof hữu ích hơn khi muốn xem cùng PID đang mở những file descriptor nào khác.

### fuser

Tìm PID dùng TCP port 8080:

~~~bash
sudo fuser -v 8080/tcp
~~~

fuser có thể hỗ trợ tìm process sử dụng một tài nguyên, nhưng output và khả năng phụ thuộc hệ điều hành.

### Windows

lsof không phải công cụ mặc định trên Windows. Có thể dùng PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
~~~

Tra PID:

~~~powershell
Get-Process -Id 2410
~~~

Với UDP endpoint:

~~~powershell
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Hoặc dùng netstat:

~~~powershell
netstat -ano
~~~

Cột PID trong netstat -ano có thể được dùng với Get-Process để tìm tiến trình. Quyền quản trị có thể cần thiết để xem đầy đủ process khác user.

## 13. Script và output dễ xử lý

Để script tự động xử lý, lsof hỗ trợ output chọn field. Ví dụ chỉ in PID:

~~~bash
sudo lsof -t -nP -iTCP:8080 -sTCP:LISTEN
~~~

Với output phục vụ máy đọc, lsof có tùy chọn field output -F. Ví dụ:

~~~bash
sudo lsof -nP -Fpcfn -iTCP:8080
~~~

Các field được chọn cần được giải mã theo tài liệu lsof của phiên bản cài đặt. Không nên parse output dạng cột bằng cách giả định khoảng trắng luôn cố định: tên command, endpoint và tên file có thể chứa khoảng trắng hoặc độ dài khác nhau.

Khi viết script:

- Kiểm tra exit code và trường hợp không có kết quả.
- Xử lý nhiều PID hoặc nhiều socket.
- Không giả định PID tồn tại sau khi lsof trả về.
- Không dùng output chưa xác minh làm đối số cho hành động phá hủy.
- Ghi timestamp và host để hỗ trợ điều tra sau này.

## 14. Quy trình chẩn đoán theo từng câu hỏi

### Ai đang giữ port này?

1. Chạy lsof với protocol và port cụ thể.
2. Dùng quyền phù hợp nếu kết quả thiếu.
3. Xác định PID, command, user và FD.
4. Xác minh process bằng ps hoặc service manager.
5. Kiểm tra bind address và IPv4/IPv6.
6. Đối chiếu cấu hình triển khai trước khi thay đổi process.

### Process này đang kết nối tới đâu?

1. Lọc theo PID và Internet socket.
2. Đọc local/remote endpoint.
3. Phân biệt TCP state với UDP endpoint.
4. Lặp lại snapshot nếu trạng thái thay đổi nhanh.
5. Đối chiếu destination với cấu hình và log ứng dụng.
6. Dùng packet capture để xác nhận traffic thực tế.

### Vì sao số lượng connection tăng liên tục?

1. Lấy snapshot ESTABLISHED và các state liên quan.
2. Nhóm theo PID và remote endpoint.
3. Theo dõi qua nhiều thời điểm.
4. Kiểm tra connection pool, timeout và cleanup.
5. Đo request rate, downstream latency và retry.
6. Dùng ss và metrics để phân biệt connection hợp lệ với leak.

### Port có socket nhưng client vẫn không kết nối được?

1. Xác nhận listener bind đúng interface/address.
2. Kiểm tra IPv4/IPv6 và network namespace.
3. Xem firewall, route và NAT.
4. Capture SYN ở server và client.
5. Kiểm tra backlog, process health và TCP state.
6. Đối chiếu log ứng dụng để xác định lỗi xảy ra trước hay sau accept().

## 15. Bảo vệ thông tin trong quá trình chẩn đoán

Output của lsof có thể tiết lộ tên service và user hệ thống, cổng nội bộ và địa chỉ remote, cấu trúc triển khai, PID, command line hoặc đường dẫn file, cũng như kết nối tới hệ thống đối tác.

Chỉ thu thập và chia sẻ output trong phạm vi được phép. Trước khi đưa vào ticket hoặc tài liệu công khai, cân nhắc che địa chỉ nội bộ, username, hostname và thông tin không cần thiết. Không đưa credential hoặc secret vào command line hay log.

## 16. Những nhầm lẫn thường gặp

- **lsof chỉ liệt kê file trên đĩa.** Sai. Nó cũng liệt kê socket, pipe, device và các file descriptor khác.
- **Mọi socket đều là TCP connection.** Sai. Có UDP socket, Unix domain socket và nhiều loại socket khác.
- **UDP có trạng thái LISTEN như TCP.** Sai. UDP socket có thể bind port nhưng không dùng TCP state LISTEN.
- **PID xuất hiện nghĩa là process đó duy nhất sở hữu socket.** Sai. Descriptor có thể được kế thừa hoặc chia sẻ.
- **Không có output nghĩa là port chắc chắn không được dùng.** Sai. Quyền, namespace, race và giới hạn công cụ có thể làm kết quả thiếu.
- **Một dòng lsof luôn phản ánh trạng thái hiện tại.** Sai. Đây là snapshot; socket có thể thay đổi ngay sau truy vấn.
- **Cứ tìm được PID là có thể kill.** Sai. Phải xác minh process và ảnh hưởng vận hành trước khi dừng.
- **lsof cho biết packet đã đến ứng dụng.** Sai. Nó cho biết socket/FD được mở, không chứng minh packet đã được nhận hoặc xử lý.
- **Một port trong container luôn giống port host.** Sai. Port publishing và NAT có thể ánh xạ khác nhau.
- **lsof thay thế Wireshark hoặc ss.** Sai. lsof ánh xạ process/FD; ss xem socket table; Wireshark/tcpdump quan sát packet.

## 17. Tự kiểm tra

**Câu 1:** Vì sao lsof có thể ánh xạ socket với PID?

**Trả lời:** Vì socket được tiến trình giữ thông qua file descriptor; lsof liên kết descriptor trong process với socket object mà kernel cung cấp thông tin.

**Câu 2:** Lệnh nào tìm TCP listener trên port 8080?

**Trả lời:** sudo lsof -nP -iTCP:8080 -sTCP:LISTEN.

**Câu 3:** Vì sao nên dùng -nP khi chẩn đoán?

**Trả lời:** -n ngăn phân giải IP thành hostname, còn -P giữ port dạng số thay vì service name. Output nhất quán và tránh lookup làm chậm.

**Câu 4:** UDP socket có trạng thái LISTEN như TCP không?

**Trả lời:** Không. UDP không có TCP connection state machine; socket có thể bind vào local port và nhận datagram.

**Câu 5:** Vì sao nhiều PID có thể xuất hiện cho cùng một socket?

**Trả lời:** Socket descriptor có thể được kế thừa qua fork, duplicate hoặc chia sẻ giữa các tiến trình. Cần kiểm tra FD, inode và process tree.

**Câu 6:** lsof có chứng minh packet đã đến ứng dụng không?

**Trả lời:** Không. lsof cho biết process đang giữ socket; cần log ứng dụng, socket counters hoặc packet capture để xác định packet có được nhận và xử lý hay không.

## Ghi nhớ

lsof ánh xạ file descriptor của tiến trình với socket mà tiến trình đang giữ. Dùng -iTCP và -sTCP:LISTEN để tìm TCP listener, -iTCP để xem TCP connection, -iUDP để tìm UDP endpoint, -p để lọc PID và -a để kết hợp tiêu chí theo AND. -nP giúp giữ địa chỉ và port ở dạng số. Đọc COMMAND, PID, USER, FD, TYPE, NODE và NAME để xác định process cùng endpoint; nhớ rằng output chỉ là snapshot và socket có thể được nhiều process chia sẻ. Khi kết quả thiếu, kiểm tra quyền, IPv4/IPv6 và network namespace. Kết hợp lsof với ss, fuser, PowerShell, log và packet capture để xác minh nguyên nhân trước khi thay đổi hoặc dừng tiến trình.
