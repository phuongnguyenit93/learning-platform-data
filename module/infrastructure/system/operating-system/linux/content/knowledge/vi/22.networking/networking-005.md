# Kiểm tra cổng bằng ss, lsof và nc

## 1. “Cổng mở” cần được nói rõ ở đâu và bằng cách nào

Một service báo đang chạy chưa chắc đã tạo socket lắng nghe. Một socket lắng nghe trên loopback chưa chắc nhận kết nối từ máy khác. Một kết nối TCP thành công cũng chưa chứng minh TLS, đăng nhập hoặc chức năng ứng dụng hoạt động.

Khi kiểm tra cổng trên Ubuntu, tách ba câu hỏi:

~~~text
Socket nào đang tồn tại trong hệ thống/ngữ cảnh đang quan sát?
  → Tiến trình nào đang giữ socket đó?
    → Từ nguồn thử đã chọn, có giao tiếp với endpoint đích được không?
~~~

Ba công cụ trong bài bổ sung cho nhau:

| Công cụ | Góc nhìn chính | Điều không tự chứng minh |
|---|---|---|
| ss | Socket, family, địa chỉ, trạng thái và thông tin kernel | Dịch vụ thực hiện đúng nghiệp vụ hoặc mọi client đều truy cập được |
| lsof | File descriptor/socket đang gắn với tiến trình | Mọi đường mạng tới endpoint đều thông |
| nc | Chủ động listen/connect/gửi dữ liệu theo chế độ được chọn | TCP success là ứng dụng khỏe; UDP success là đích đang lắng nghe |

Sau bài này, bạn có thể:

- Chọn đúng TCP/UDP, IPv4/IPv6, local address và port.
- Dùng bộ lọc ss để tìm listener và kết nối có mục tiêu.
- Dùng lsof liên hệ socket với PID/FD mà không chọn nhầm do phép OR.
- Dùng nc thử một endpoint có timeout và ghi nhận mã trả về.
- Giải thích Connection refused, timeout, lỗi DNS và kết nối thành công đúng phạm vi.
- Quan sát một listener loopback nhỏ do mình tạo rồi dọn đúng tiến trình.
- Viết kết luận phân biệt listener local, reachability từ nguồn thử và kiểm tra ứng dụng.

Lab dùng VM Ubuntu riêng với netcat-openbsd đã có sẵn, chỉ bind loopback và cổng cao không dùng. Không quét dải mạng, không thay firewall, không chạy shell qua socket và không dừng service hệ thống để lấy cổng.

## 2. Xác định endpoint trước khi chạy lệnh

### 2.1. Port là một phần của endpoint

Mẫu cần ghi:

~~~text
Giao thức: TCP hay UDP
Family: IPv4 hay IPv6
Nguồn thử: host/container/namespace và địa chỉ nguồn khi cần
Đích: địa chỉ hoặc hostname nào
Port đích: số nào
Thời điểm: lúc nào
Mục tiêu: listener, TCP connect hay giao dịch ứng dụng
~~~

Cùng số port TCP và UDP là hai không gian giao thức khác nhau. Một UDP socket ở 443 không tự tạo TCP listener ở 443. Cùng port trong hai network namespace cũng có thể là hai đối tượng độc lập.

Một TCP connection thường có hai endpoint gồm IP/port local và IP/port peer. “Local” trong output là phía của máy/ngữ cảnh đang chạy công cụ, không phải luôn phía server. Khi client của máy này kết nối tới server 443, port 443 thường nằm ở cột peer, còn local là ephemeral port.

Không tìm mọi chuỗi `:443` rồi kết luận máy đang chạy HTTPS server.

### 2.2. Local address quyết định phạm vi bind

| Bind thường gặp | Ý nghĩa bước đầu |
|---|---|
| 127.0.0.1:8080 | IPv4 loopback của network namespace đó |
| 192.168.50.20:8080 | Một địa chỉ local cụ thể |
| 0.0.0.0:8080 | Wildcard IPv4 trên các địa chỉ local phù hợp |
| [::1]:8080 | IPv6 loopback |
| [::]:8080 | Wildcard IPv6; khả năng nhận IPv4 còn phụ thuộc socket/config |
| UNIX socket path | Endpoint nội bộ kiểu UNIX, không phải port TCP/UDP |

Wildcard bind không có nghĩa firewall mở mọi nơi, cũng không phải địa chỉ đích thông thường để client ngoài máy dùng. Client phải nhắm tới địa chỉ thật được route tới.

Một listener 127.0.0.1 ở host và một listener 127.0.0.1 ở container không tự là cùng loopback. Không lấy kết quả trong container làm bằng chứng host có listener ở cùng endpoint.

### 2.3. IPv6 wildcard chưa bảo đảm dual stack

Trên Linux, một IPv6 socket có thể xử lý IPv4-mapped address theo cấu hình phù hợp. Tuy nhiên, ứng dụng có thể đặt IPV6_V6ONLY, và các giá trị mặc định/chính sách có thể khác.

Thấy `[::]:8080` chưa đủ kết luận IPv4 `192.168.50.20:8080` chắc chắn nhận được. Cần thử đúng từng family và đọc cấu hình ứng dụng/socket khi cần. Cơ chế dùng IPv4-mapped address được mô tả trong [ipv6(7)](https://man7.org/linux/man-pages/man7/ipv6.7.html).

Không đổi sysctl bindv6only toàn máy chỉ để làm một phép thử thành công. Đó là thay đổi chính sách có ảnh hưởng rộng hơn listener đang xét.

### 2.4. Hostname có thể tạo nhiều lựa chọn đích

Một hostname có thể resolve ra nhiều IPv4/IPv6, qua load balancer hoặc các backend khác nhau. Hai lần thử bằng cùng tên không luôn chạm cùng address.

Khi cần tách DNS khỏi transport, dùng một địa chỉ số đã biết đúng mục tiêu và force family. Đó là một phép thử riêng; ứng dụng dùng tên còn có TLS SNI, HTTP Host hoặc logic khác.

Không dùng lệnh nc với `-n` và một hostname rồi diễn giải lỗi không resolve là “cổng đóng”. `-n` chủ đích bỏ bước phân giải tên theo khả năng/cú pháp của bản nc.

## 3. ss: nhìn socket từ phía kernel

### 3.1. Bắt đầu bằng lựa chọn rõ giao thức và trạng thái

~~~bash
ss -lnt
ss -lnu
~~~

Ý nghĩa những cờ dùng trong bài:

| Cờ | Vai trò |
|---|---|
| -l | Chỉ các socket lắng nghe theo cách công cụ phân loại |
| -n | Hiển thị số thay vì thử đổi tên dịch vụ/địa chỉ |
| -t | TCP |
| -u | UDP |
| -a | Mở rộng cả listening và non-listening trong phạm vi đã chọn |
| -p | Hiển thị process nếu quyền/khả năng quan sát cho phép |
| -4 / -6 | Giới hạn family |
| -H | Bỏ header, hữu ích cho kiểm tra output có mục tiêu |
| -i | Thông tin TCP bổ sung khi cần, không dùng để thay kiểm tra ứng dụng |

Khi không có lựa chọn thích hợp, output mặc định của ss không phải danh sách mọi listener. Đọc ý nghĩa tùy chọn theo [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html), đồng thời kiểm tra `ss --version`/`ss --help` nếu phiên bản khác.

Dùng `-n` giúp tránh đổi số 22 thành tên ssh rồi nhầm tên đó với bằng chứng tiến trình OpenSSH đang khỏe. Tên dịch vụ của một số port là quy ước, không xác thực chương trình thật.

### 3.2. Đọc một dòng TCP LISTEN

Ví dụ minh họa:

~~~text
State   Recv-Q Send-Q Local Address:Port Peer Address:Port
LISTEN  0      128    127.0.0.1:8080      0.0.0.0:*
~~~

Có thể kết luận tại thời điểm chụp:

- Có TCP listener ở local endpoint 127.0.0.1:8080 trong namespace đang quan sát.
- Nó không phải một listener bind wildcard IPv4 hoặc IP LAN theo dòng này.
- Peer wildcard ở listener không có nghĩa một kết nối cụ thể đã được thiết lập.
- Các cột queue phải đọc theo trạng thái socket, không gán cùng ý nghĩa byte cho mọi dòng.

Với TCP LISTEN, Recv-Q/Send-Q liên quan hàng chờ/kích thước backlog mà kernel báo; không đọc128 thành128 byte dữ liệu ứng dụng đang gửi, cũng không phải tổng số client đã phục vụ. Với TCP established, các queue thường liên quan dữ liệu chưa được ứng dụng đọc hoặc chưa được xác nhận theo giao diện.

Nếu nghi accept queue quá tải, cần chuỗi số liệu và TCP/listen counters/log cùng tải; một ảnh queue0 không chứng minh không từng có burst. Không đổi backlog chỉ vì thấy một con số khác ví dụ.

### 3.3. UDP không có TCP handshake hoặc trạng thái LISTEN giống TCP

~~~bash
ss -lnu
ss -aun
~~~

UDP socket bound có thể hiện `UNCONN` hoặc trạng thái khác theo socket/công cụ, không dùng quy tắc “không có chữ LISTEN thì UDP server chết”.

Một UDP socket có thể gọi connect để đặt peer mặc định và lọc phía nhận theo cơ chế, nhưng không tạo TCP handshake. Có peer trong output không tự chứng minh đích UDP đã nhận hoặc phản hồi.

Muốn kiểm chứng ứng dụng UDP, cần một trao đổi phù hợp giao thức hoặc quan sát ở phía nhận. Không dùng output TCP ở cùng số port để đại diện cho UDP.

### 3.4. Lọc đúng local port bằng biểu thức

Ví dụ xem TCP listener ở 8080:

~~~bash
ss -lnt 'sport = :8080'
~~~

Sử dụng dấu nháy để shell không diễn giải các ký tự của biểu thức. `sport` là source/local port trong góc nhìn socket của ss; listener có port cần kiểm tra ở phía local.

Tách family:

~~~bash
ss -4 -lnt 'sport = :8080'
ss -6 -lnt 'sport = :8080'
~~~

Khi cần process và được phép dùng sudo:

~~~bash
sudo ss -lntp 'sport = :8080'
~~~

Không có dòng trả về chỉ là không thấy listener phù hợp trong phạm vi/thời điểm/filter/quyền của lần đọc đó. Phải kiểm tra lệnh có lỗi cú pháp, sai family hoặc sai namespace không trước khi kết luận ứng dụng không bind.

Tránh cách:

~~~bash
ss -ant | grep 80
~~~

Nó có thể khớp 8080, port nguồn 18080, phần của IP hoặc một established client tới 80. Bộ lọc socket làm rõ bạn đang hỏi local hay peer, listener hay trạng thái khác.

### 3.5. Tìm kết nối theo cả hai hướng

Xem TCP established với local 8080:

~~~bash
ss -nt state established '( sport = :8080 )'
~~~

Xem established mà peer port 443:

~~~bash
ss -nt state established '( dport = :443 )'
~~~

Khi muốn thấy cả local và peer ở cổng lab:

~~~bash
ss -ant '( sport = :49152 or dport = :49152 )'
~~~

Các dòng có local 49152 và các dòng có peer 49152 có thể là hai đầu loopback khác nhau. Chúng không phải tự động hai client ngoài máy.

Để bổ sung thông tin TCP cho một tập nhỏ:

~~~bash
ss -ntpi state established '( sport = :8080 )'
~~~

Nếu kết nối rất ngắn, một lần chụp có thể bỏ lỡ. Ghi timestamp và thực hiện vài mẫu hữu hạn trong cửa sổ phù hợp; không chạy vòng quét dày toàn host chỉ để bắt một socket biến mất nhanh.

### 3.6. Những trạng thái không phải listener

| State | Cách hiểu phục vụ bước đầu |
|---|---|
| LISTEN | TCP socket chờ kết nối mới |
| SYN-SENT | Phía local đã bắt đầu mở kết nối và đang ở giai đoạn tương ứng |
| SYN-RECV | Đang ở giai đoạn thiết lập phía nhận theo cơ chế TCP |
| ESTAB/ESTABLISHED | TCP đã ở trạng thái established theo kernel |
| CLOSE-WAIT | Đã nhận đóng chiều từ peer, ứng dụng local còn phần đóng/xử lý |
| FIN-WAIT-* | Một phần quá trình đóng TCP |
| TIME-WAIT | Trạng thái sau đóng theo cơ chế TCP, không phải listener còn phục vụ |

Không kill một process khác chỉ vì thấy TIME-WAIT ở port. TIME-WAIT có thể không còn process giữ FD như một established socket, và khả năng bind còn phụ thuộc tuple/options/chính sách.

Nhiều CLOSE-WAIT kéo dài có thể gợi ý kiểm tra vòng đời socket của ứng dụng, nhưng cần chuỗi dữ liệu và logic kết nối. Một dòng đơn lẻ trong lúc đóng bình thường chưa chứng minh leak FD.

## 4. Liên hệ socket với tiến trình bằng ss và lsof

### 4.1. Process trong ss phụ thuộc quyền và vòng đời

~~~bash
sudo ss -lntp 'sport = :8080'
~~~

Output có thể có dạng:

~~~text
users:(("example",pid=4321,fd=7))
~~~

Ghi PID và FD, rồi xác minh danh tính:

~~~bash
socket_pid=4321
ps -p "$socket_pid" -o pid,ppid,user,lstart,comm
~~~

4321 là placeholder phải thay bằng PID thật đã đọc. Không gửi signal tới số này từ ví dụ.

Process name có thể rút gọn và PID có thể được dùng lại. Giữ start time/unit/container để tránh gắn một số PID cũ với process mới.

Không thấy `users:` chưa tự là “socket không thuộc process nào” hoặc “kernel lỗi”. Quyền procfs, namespace và socket state/vòng đời đều có thể ảnh hưởng.

### 4.2. lsof nhìn socket như một loại file đang mở

Lsof liệt kê nhiều loại open file, trong đó có network socket. Với TCP listener:

~~~bash
sudo lsof -nP -iTCP -sTCP:LISTEN
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Với UDP:

~~~bash
sudo lsof -nP -iUDP:8080
~~~

`-n` bỏ hostname resolution, `-P` giữ port dạng số. Lsof không dùng cùng chữ/cờ với ss cho mọi chức năng. Đọc tài liệu [lsof(8)](https://man7.org/linux/man-pages/man8/lsof.8.html) khi thêm điều kiện phức tạp.

Không yêu cầu lsof UDP in chữ LISTEN như TCP. `-iTCP:8080` nói tới socket TCP có port phù hợp, có thể liên quan local hoặc peer nếu chưa thêm điều kiện trạng thái; `-sTCP:LISTEN` làm rõ nhánh listener.

### 4.3. Đọc cột lsof và không đếm dòng thành số kết nối duy nhất

Ví dụ đã giản lược:

~~~text
COMMAND PID  USER FD TYPE DEVICE SIZE/OFF NODE NAME
example 4321 app  7u IPv4 ...    0t0      TCP 127.0.0.1:8080 (LISTEN)
~~~

| Cột | Điều cần đọc |
|---|---|
| COMMAND | Tên lệnh theo cách lsof hiển thị, có thể rút gọn |
| PID | Process đang giữ tham chiếu được liệt kê |
| USER | User theo góc nhìn process |
| FD | File descriptor/mode được biểu diễn, chẳng hạn 7u |
| TYPE | Loại file/socket/family theo output |
| NODE/NAME | Giao thức, endpoint, trạng thái hoặc tên liên quan |

Không đọc `7u` thành “7 users”; nó là thông tin FD/mode. Không dùng DEVICE/inode trong một dòng đơn lẻ để định vị một server Internet.

Một socket có thể được nhiều FD/process giữ do fork, inheritance hoặc cơ chế chia sẻ. Nhiều dòng không tự là nhiều endpoint khác nhau. Ngược lại, SO_REUSEPORT có thể cho phép nhiều listener phù hợp ở cùng địa chỉ/port dưới điều kiện của hệ thống.

Đừng dừng mọi PID trong lsof chỉ để “giải phóng cổng” trước khi biết ai quản lý workload và phạm vi tác động.

### 4.4. Phép OR mặc định và vai trò của -a

Một bẫy quan trọng:

~~~bash
sudo lsof -nP -p "$socket_pid" -iTCP
~~~

Các tiêu chí chọn file của lsof thường kết hợp theo OR, nên câu lệnh trên không phải cách rõ ràng để nói “chỉ TCP của PID này”.

Dùng `-a` để kết hợp AND:

~~~bash
sudo lsof -nP -a -p "$socket_pid" -iTCP
sudo lsof -nP -a -p "$socket_pid" -iTCP:8080 -sTCP:LISTEN
~~~

Không dựa vào việc đặt `-p` trước `-i` để đổi OR thành AND. Nếu cần kết quả dùng trong tự động hóa, tìm hiểu field output của lsof thay vì parse một bảng người đọc có thể đổi theo phiên bản.

### 4.5. Đúng namespace, đúng service manager

Trong host có container/VPN/netns, ss đang chạy trong network namespace nào là dữ kiện bắt buộc. Lsof còn phụ thuộc khả năng nhìn process/procfs. Không so output từ hai phạm vi khác nhau rồi kết luận chúng mâu thuẫn.

Với service do systemd quản lý, có thể đọc:

~~~bash
systemctl status ten-unit-da-xac-minh.service --no-pager -l
systemctl list-sockets --all --no-pager
~~~

Có thể có socket activation: systemd giữ listener rồi truyền FD cho service theo cơ chế. Listener tồn tại khi process ứng dụng chưa ở trạng thái bạn mong đợi không tự là cổng bị chiếm trái phép. Tham khảo [systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html).

Một container port được publish bằng NAT/forwarding không bắt buộc tạo process listener ở host như ứng dụng bind trực tiếp. Nếu host ss không thấy đúng cổng công khai, còn cần xem thiết kế runtime/proxy/forwarding theo quyền và phạm vi.

Không dừng socket unit, flush NAT hay restart container chỉ từ một kết quả ss trống.

## 5. nc: chủ động thử đúng endpoint

### 5.1. Kiểm tra bản nc đang dùng

Netcat có nhiều biến thể: netcat-openbsd, netcat-traditional, Ncat và các bản rút gọn khác. Cùng tên `nc` không bảo đảm có cùng tùy chọn hoặc hành vi.

Đọc:

~~~bash
command -v nc
nc -h
ss --version
lsof -v
~~~

Một số công cụ in help/version ra stderr, vì vậy không coi output ở stderr tự là lỗi kết nối.

Các lệnh thực hành trong bài nhắm tới netcat-openbsd trên Ubuntu, có `-4`, `-6`, `-n`, `-l`, `-d`, `-N`, `-w`, `-z`. Nếu help không khớp, dừng nhánh lab hoặc điều chỉnh theo tài liệu đúng bản đang có; không đoán cờ.

Không lấy tài liệu OpenBSD mới có tùy chọn TLS rồi giả định bản netcat-openbsd của Ubuntu có cùng tính năng. Có thể đối chiếu [nc của Ubuntu Noble, gói netcat-openbsd](https://manpages.ubuntu.com/manpages/noble/man1/nc_openbsd.1.html), nhưng tài liệu cài trên chính máy vẫn cần được kiểm tra.

Nếu thiếu công cụ, ghi thiếu. Việc cài gói hoặc thay alternatives là một thay đổi riêng theo chính sách môi trường, không thực hiện mù chỉ để một ví dụ chạy được.

### 5.2. TCP connect hữu hạn bằng -z

Mẫu cho một địa chỉ số và một port:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
nc_rc=$?
printf 'nc exit=%s\n' "$nc_rc"
~~~

Vai trò:

| Cờ | Trong nhánh netcat-openbsd của bài |
|---|---|
| -4 | Chỉ IPv4 |
| -n | Dùng số, không phân giải hostname/service name theo cơ chế công cụ |
| -z | Thử endpoint mà không gửi payload ứng dụng theo chế độ này |
| -v | Thêm thông tin kết quả |
| -w 3 | Giới hạn chờ connect/idle theo ngữ nghĩa của bản nc |
| Địa chỉ và port | Một endpoint đích cụ thể |

Đây vẫn là một kết nối TCP chủ động. Nó có thể làm server accept, ghi log hoặc kết thúc một listener chỉ nhận một connection. Không gọi `-z` là “chỉ đọc hoàn toàn, không chạm service”.

Mã 0 trong phép thử TCP đơn endpoint thường đi với connect thành công theo công cụ; lưu cả thông báo, thời điểm và target. Mã khác 0 cần đọc lỗi, không tự gắn “firewall”.

`-w` không phải đồng hồ tổng quát cho mọi thứ trong mọi chế độ, chẳng hạn chờ phân giải tên hoặc listen theo biến thể. Khi cần chặn thời gian tổng của một phép thử trong lab, có thể dùng GNU timeout như phần thực hành, đồng thời giữ ý nghĩa mã trả về của wrapper.

### 5.3. Source port khác destination port

Mặc định, client thường được kernel chọn source port phù hợp. Trong các bản nc hỗ trợ, `-p` dùng cho source port ở chế độ client; không phải một cờ universal để chỉ destination port.

~~~text
Client local: 127.0.0.1:ephemeral
Peer/server: 127.0.0.1:49152
~~~

Khi chạy ss trên cùng máy loopback, có thể thấy hai phía, mỗi phía có local/peer đảo nhau. Đừng kết luận source port cao của client là một service khác đang mở ra LAN.

Nếu cần source address cụ thể, phải biết nó thực sự thuộc máy và route phù hợp; tùy chọn chọn source của công cụ không tự tạo địa chỉ hoặc sửa route.

Bài không cố định source port của client để tránh tạo xung đột không cần thiết và tránh nhầm nó với listener.

### 5.4. Dùng hostname và tách family

Mẫu minh họa cho một dịch vụ bạn được phép kiểm tra:

~~~bash
nc -4 -z -v -w 3 dich-vu-da-duoc-phep.example 443
nc -6 -z -v -w 3 dich-vu-da-duoc-phep.example 443
~~~

Hostname trên là placeholder, không phải lệnh bắt buộc chạy. Dùng tên thật trong phạm vi được phép, ghi address thực mà công cụ đã thử nếu output cho biết. Không thêm `-n` nếu đang chủ đích cần phân giải hostname.

Một tên không có AAAA, một máy thiếu route IPv6 hoặc một endpoint IPv6 không nhận là các tình huống khác nhau. Không quy mọi thất bại của nhánh -6 thành “IPv6 bị chặn port”.

Nếu thử địa chỉ số thành công mà tên lỗi, kiểm tra resolution và target đã được chọn. Nếu muốn kiểm tra HTTPS thật, còn cần client TLS/HTTP phù hợp với hostname/SNI; nc TCP thuần chưa thực hiện việc đó.

### 5.5. Thành công transport chưa là thành công ứng dụng

Ví dụ TCP 443 connect thành công có thể chỉ ra đường từ nguồn thử tới một endpoint đã hoàn tất connect. Endpoint đó có thể là proxy hoặc load balancer, chưa chắc backend khỏe.

Nó chưa kiểm chứng:

- TLS handshake, certificate, SNI hoặc trust.
- HTTP status và virtual host đúng.
- Xác thực/ủy quyền.
- Database query hoặc giao dịch nghiệp vụ.
- Dịch vụ đúng phiên bản mong đợi.
- Mọi source network hoặc mọi address sau load balancer.

Không gõ ngẫu nhiên payload vào database, SMTP hoặc service có trạng thái để “thấy có trả lời không”. Muốn kiểm tra layer ứng dụng, dùng yêu cầu phù hợp và có phạm vi rõ bằng client thích hợp.

### 5.6. UDP: -uz thành công không xác nhận đích đang mở

UDP không có TCP handshake. Một lần send/connect ở phía local có thể thành công mà chưa có thông điệp nào chứng minh process phía đích đã nhận.

Đặc biệt, tài liệu các bản netcat-openbsd cảnh báo hạn chế của việc scan UDP bằng `-u -z`; không dùng một thông báo success làm bằng chứng một UDP service hoạt động. Xem [nc, mục Caveats của bản Ubuntu](https://manpages.ubuntu.com/manpages/stonking/man1/nc_openbsd.1.html).

Để kiểm chứng UDP cần một trong các loại chứng cứ phù hợp:

- Request/response đúng giao thức, chẳng hạn dùng client chuyên dụng cho dịch vụ.
- Payload thử có nhận diện được quan sát ở listener thử do bạn sở hữu.
- Log/counter/packet capture có mục tiêu tại phía phù hợp, nếu thuộc phạm vi điều tra.
- ICMP/lỗi mạng được giải thích theo ngữ cảnh, không biến thiếu phản hồi thành khẳng định tuyệt đối.

Một UDP server có thể chủ đích không trả lời payload vô nghĩa. Không có response không tự phân biệt được closed, filtered, request không hợp lệ hoặc ứng dụng chỉ nhận một chiều. Cơ chế UDP/Linux được mô tả trong [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html).

### 5.7. Listen khác connect và timeout khác nhau

Mẫu listener OpenBSD-netcat ở loopback:

~~~bash
nc -4 -n -d -l 127.0.0.1 49152
~~~

`-l` tạo phía nhận kết nối, `-d` không đọc stdin. Nếu bỏ địa chỉ bind hoặc dùng wildcard, phạm vi có thể rộng hơn chủ đích. Lab luôn ghi rõ loopback.

Ở bản dùng trong bài, `-w` không giới hạn thời gian chờ của chế độ -l như nhiều người mong đợi. Vì vậy `nc -l -w 3 ...` không phải cách bảo đảm listener tự dừng sau 3 giây.

Dùng timeout bên ngoài cho listener lab hoặc dừng foreground bằng Ctrl+C trong đúng terminal của nó. Không để listener chạy nền vô hạn rồi dùng pkill nc, vì lệnh đó có thể chạm phiên nc khác.

`-k` cho phép tiếp tục nhận kết nối sau một kết nối theo ngữ nghĩa bản dùng. Lab chính cố ý không dùng -k để thấy một probe có thể tiêu thụ listener one-shot. Chỉ thêm -k khi mục tiêu và vòng đời đã rõ.

## 6. Đọc kết quả nc theo mức chứng cứ

| Kết quả/dấu hiệu | Có thể gợi ý | Chưa đủ để kết luận |
|---|---|---|
| TCP succeeded, exit 0 | Connect thành công cho endpoint/source/time đã thử | Ứng dụng/TLS/backend khỏe, mọi family và source đều được |
| Connection refused | Có từ chối chủ động/ECONNREFUSED trong đường thử | Duy nhất nguyên nhân là app chết; firewall reject cũng cần xét |
| Timeout | Không hoàn thành điều kiện chờ trong khoảng thử | Chắc chắn firewall drop; còn route, mất gói, đích, tải, đường về |
| Network is unreachable | Có lỗi về đường đi theo ngữ cảnh | Port đích đã được kiểm chứng là đóng |
| Name resolution error | Không hoàn thành bước xử lý tên | Địa chỉ IP đúng của service đã được thử connect |
| Permission denied/Operation not permitted | Chính sách local/quyền/capability có thể liên quan | Đích từ xa không lắng nghe |
| TCP connect rồi reset/đóng | Đã có một mức giao tiếp rồi bị kết thúc | Transaction ứng dụng thành công |
| UDP command exit 0 | Công cụ hoàn tất hành vi local theo chế độ | Receiver chắc chắn mở/đã nhận/đã xử lý |

Các lỗi connect ở API có nhiều nguyên nhân được mô tả trong [connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html). Thông báo ở nc có thể gộp hoặc diễn đạt khác; giữ nguyên lỗi thực, không sửa lời nó thành nguyên nhân đã xác nhận.

### 6.1. Lưu mã trả về ngay sau lệnh

Đúng:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
probe_rc=$?
printf 'probe exit=%s\n' "$probe_rc"
~~~

Sai nếu muốn lấy mã của nc:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
date -Is
printf '%s\n' "$?"
~~~

Mã cuối trong ví dụ sai thuộcdate, không còn là nc.

Nếu dùng pipeline, `$?` thông thường thuộc lệnh cuối của pipeline trừ các chế độ shell liên quan. Không pipe qua grep rồi lấy mã grep làm exit của nc. Trong bài, ghi exit nc trực tiếp; khi có pipeline gửi payload mà nc ở cuối, nói rõ ngữ cảnh đó.

### 6.2. Phân biệt timeout wrapper với kết quả bên trong

Mẫu tổng thời gian hữu hạn cho một client:

~~~bash
timeout --signal=TERM --kill-after=2s 8s \
  nc -4 -n -z -v -w 3 127.0.0.1 49152
wrapped_rc=$?
printf 'wrapped exit=%s\n' "$wrapped_rc"
~~~

Với GNU timeout mặc định,124 thường thể hiện wrapper đã hết hạn, còn137 có thể liên quan kill ở tình huống tương ứng. Không gọi các mã này là một phản hồi port của server. Xem [timeout(1)](https://man7.org/linux/man-pages/man1/timeout.1.html) về mã trả về và tín hiệu. Các mã126/127 cũng có thể là lỗi gọi lệnh, không phải closed.

Nếu nc kết thúc trước hạn, wrapper thường trả exit của nó theo chế độ này. Luôn ghi rõ bạn đã chạy lệnh trực tiếp hay qua wrapper. Timeout không làm một UDP probe thành phép kiểm tra đáng tin cậy của service.

Trong lab, hết hạn của listener có thể là điều dự kiến để dọn phạm vi thử, không phải sự cố mạng. Kiểm tra trạng thái socket sau đó để xác nhận tài nguyên đã được thu hồi.

## 7. Lab TCP loopback: nối ba góc nhìn

### 7.1. Môi trường và quy ước terminal

Dùng VM Ubuntu riêng, không có workload quan trọng, cùng một network namespace. Cần ss, lsof, netcat-openbsd và GNU timeout đã có. Không cần bind cổng thấp hoặc chạy listener bằng root.

Dùng ba terminal nếu thuận tiện:

| Terminal | Vai trò |
|---|---|
| A | Chạy foreground listener do lab tạo, nhìn payload nhận |
| B | Chạy client/probe tới loopback |
| C | Đọc ss/lsof trong khi socket đang tồn tại |

Có thể chuyển giữa hai terminal, nhưng phải giữ đúng vòng đời; socket ngắn có thể kết thúc trước khi quan sát.

Port49152 là số ví dụ trong vùng cổng cao, không phải port được dành riêng cho bài. Chỉ dùng nếu kiểm tra nó chưa có đối tượng liên quan. Nếu đã dùng, chọn một số cao khác không dùng theo quy định VM và thay nhất quán trong mọi lệnh.

Không dừng process đang chiếm port 49152 để làm lab. Thay port hoặc hoãn; việc đang có dịch vụ hợp lệ trên port đó không phải lỗi cần sửa.

### 7.2. Chụp baseline và xác nhận phạm vi

Trong terminal C:

~~~bash
date -Is
ss -4 -lnt 'sport = :49152'
ss -6 -lnt 'sport = :49152'
ss -ant '( sport = :49152 or dport = :49152 )'
lsof -nP -iTCP:49152
~~~

Đọc lỗi/quyền và các kết quả thực. Nếu cần quyền được cấp để nhìn process khác, dùng sudo cho lệnh đọc riêng; không chạy listener theo quyền cao để bù lỗi quan sát.

TIME-WAIT cũ hoặc một socket khác cần được ghi nhận, không xóa/kill. Preflight chỉ là ảnh tại thời điểm này; một process khác có thể bind sau đó, vì vậy kết quả bind và chủ sở hữu sau khi tạo listener vẫn phải được xác minh.

Đọc address loopback:

~~~bash
ip -4 address show dev lo
~~~

Nếu môi trường khác dự kiến, dừng nhánh thay vì thêm địa chỉ hoặc sửalo. Trong VM Ubuntu thông thường,127.0.0.1 là local loopback phù hợp cho lab.

### 7.3. Tạo listener một kết nối, thời gian chờ hữu hạn

TerminalA:

~~~bash
timeout --signal=TERM --kill-after=2s 45s \
  nc -4 -n -d -l 127.0.0.1 49152
listener_rc=$?
printf 'listener wrapper exit=%s\n' "$listener_rc"
~~~

Lệnh đầu chạy foreground. Hai dòng sau chỉ thực hiện khi listener/wrapper đã kết thúc. Đừng nghĩ prompt chưa về là lỗi chỉ vì chương trình đang chờ client.

Nếu bind báo address in use hoặc một lỗi khác, dừng và kiểm tra. Không mở một terminal khác tạo listener cùng port để “thử tiếp” khi chưa hiểu tiến trình hiện tại.

Timeout bao ngoài giữ thời gian chờ hữu hạn; `-d` tránh gửi những gì gõ vào stdin của terminal A. Dữ liệu từ client sẽ xuất ra stdout của listener nếu được nhận.

Trong khi A đang chờ, terminal C:

~~~bash
ss -4 -lntp 'sport = :49152'
lsof -nP -iTCP:49152 -sTCP:LISTEN
~~~

Kỳ vọng đúng local endpoint 127.0.0.1:49152. Ghi PID nc và FD nếu quan sát được. Timeout là process bao ngoài; socket thường thuộc process nc, không lấy PID wrapper rồi đòi lsof của nó phải hiện cùng FD.

Không kỳ vọng mọi Recv-Q/Send-Q giống số mẫu của tài liệu; mục tiêu là endpoint, state và owner đúng.

### 7.4. Probe -z và tác động tới listener one-shot

Terminal B:

~~~bash
date -Is
nc -4 -n -z -v -w 3 127.0.0.1 49152
probe_rc=$?
printf 'TCP probe exit=%s\n' "$probe_rc"
~~~

Kỳ vọng connect thành công khi listener A vẫn đang chờ và điều kiện local phù hợp.

Terminal A có thể kết thúc sau probe vì listener không dùng -k: probe đã mở rồi đóng một connection. Dù không gửi payload ứng dụng, nó vẫn tạo tương tác ở TCP.

Terminal C đọc lại:

~~~bash
ss -4 -lnt 'sport = :49152'
ss -ant '( sport = :49152 or dport = :49152 )'
lsof -nP -iTCP:49152
~~~

Nếu listener one-shot đã kết thúc, không có LISTEN là kết quả phù hợp với vòng đời, không phải bằng chứng một service thật tự crash.

Có thể còn TIME-WAIT tùy phía đóng/timing; không yêu cầu một state cố định sau probe. Nếu listener vẫn còn theo hành vi bản đang dùng, dừng nó bằng Ctrl+C ở đúng terminal A hoặc chờ wrapper hết hạn rồi xác nhận vắng trước bước tạo mới.

### 7.5. Tạo lại listener rồi gửi một dòng dữ liệu thử

Chỉ khi phiên A trước đã kết thúc và port không còn listener lab cũ, chạy lại đúng khối listener 45 giây ở terminal A.

Xác nhận LISTEN bằng ss/lsof ở C. Sau đó terminal B:

~~~bash
printf 'lab-tcp-payload-01\n' |
  nc -4 -n -N -w 3 127.0.0.1 49152
payload_nc_rc=$?
printf 'payload nc exit=%s\n' "$payload_nc_rc"
~~~

Ở pipeline này, nc là lệnh cuối nên `$?` là kết quả pipeline theo chế độ shell thông thường; để kiểm tra đầy đủ producer và client trong tự động hóa phải xử lý thêm trạng thái từng thành phần/chế độ pipeline. Ở đây printf chỉ phát một marker ngắn cố định.

`-N` yêu cầu shutdown chiều gửi sau EOF stdin theo bản nc này. Nó không gửi lệnh QUIT và không bảo đảm mọi server chuyên dụng sẽ hoàn thành giao dịch; server lab chỉ nhận marker.

Quan sát terminal A có đúng dòng `lab-tcp-payload-01`. Exit 0 của client chưa thay bằng chứng receiver đã in marker. Ghi hai chứng cứ riêng:

~~~text
Client hoàn tất lệnh gửi theo kết quả đã ghi.
Receiver lab quan sát được đúng marker một lần.
~~~

Nếu không thấy marker, kiểm tra đúng phiên listener, endpoint/thời điểm, output và mã lỗi. Không kết luận đã nhận chỉ vì client không báo lỗi.

### 7.6. Quan sát ESTABLISHED bằng phiên tương tác ngắn

Nếu muốn thấy connection sống đủ lâu, tạo lại listener 45 giây ở A, rồi terminal B:

~~~bash
timeout --signal=TERM --kill-after=2s 20s \
  nc -4 -n -w 10 127.0.0.1 49152
~~~

Không dùng -z. Khi client đang kết nối và chờ, chuyển ngay sang C:

~~~bash
ss -4 -nt state established '( sport = :49152 or dport = :49152 )'
lsof -nP -iTCP:49152
~~~

Có thể thấy hai đầu loopback của cùng phiên, với local/peer đảo nhau. Source port phía client thường là một số khác 49152.

Có thể gõ một marker ngắn ở B rồi Enter và nhìn A. Không gõ secret hoặc câu lệnh hệ thống vào phiên raw TCP này.

Client có idle timeout 10 giây và wrapper 20 giây, nên cửa sổ quan sát ngắn. Không thấy ESTAB sau thời hạn không phủ nhận một connect đã xảy ra; cần khớp thời điểm và vòng đời. Kết thúc phiên trong đúng terminal của nó bằng Ctrl+C nếu cần, sau đó xác nhận listener cũng đã dừng trước lần thử mới.

### 7.7. Mốc không có listener

Khi tất cả phiên listener lab đã dừng:

~~~bash
ss -4 -lnt 'sport = :49152'
lsof -nP -iTCP:49152 -sTCP:LISTEN
~~~

Đọc các lệnh thành công và kết quả không có listener. Lsof không có match có thể trả mã khác 0; phân biệt no-match với lỗi quyền/cú pháp bằng thông báo và ngữ cảnh, không bỏ qua mọi mã khác 0.

Terminal B thử đúng endpoint một lần:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
closed_probe_rc=$?
printf 'probe without lab listener exit=%s\n' "$closed_probe_rc"
~~~

Trên loopback VM không có policy can thiệp, thường nhận Connection refused. Nếu kết quả khác, ghi trạng thái thực thay vì chỉnh firewall để ép giống bài. Một process khác có thể đã dùng port sau preflight.

Không dùng ca này để nói mọi Connection refused trên mạng đều chắc chắn ứng dụng chết; ca local được kiểm soát chỉ minh họa một nguyên nhân cụ thể.

### 7.8. Kết thúc và báo cáo lab TCP

Không còn listener lab, client lab hoặc wrapper của phiên chưa hoàn tất. Kiểm tra với các lệnh ss/lsof ở trên và terminal đã chạy chúng.

Nếu còn socket do process khác sở hữu, giữ nguyên và ghi rõ; không dùng `pkill nc`, `killall nc`, `fuser -k` hoặc `ss -K` để dọn hàng loạt. Không có file dữ liệu hoặc cấu hình hệ thống nào được tạo bởi nhánh TCP này.

Bảng báo cáo có thể gồm:

| Mốc | ss/lsof local | nc từ B | Chứng cứ payload |
|---|---|---|---|
| Baseline | Không có listener lab | Chưa thử | Không |
| Listener A chờ | 127.0.0.1:49152 LISTEN, PID/FD | Probe TCP nếu làm | Không bắt buộc với -z |
| Sau probe one-shot | Đọc thực tế | Exit/thông báo đã ghi | Không có payload là dự kiến |
| Listener tạo lại | LISTEN của phiên mới | Gửi marker | A thấy marker |
| Phiên tương tác | ESTAB nếu bắt đúng lúc | Client đang sống | Marker nếu đã gửi |
| Dọn xong | Không còn listener/connection lab | Probe closed nếu làm | Không thêm |

Lab kiểm chứng TCP loopback trong namespace đó, không kiểm chứng LAN, Internet, port forwarding, load balancer, TLS hoặc nghiệp vụ ứng dụng.

## 8. Hai nhánh mở rộng nhỏ: IPv6 và UDP loopback

Các nhánh này tùy chọn và chỉ chạy sau khi lab TCP chính đã dọn xong. Chúng vẫn dùng VM riêng, công cụ đúng biến thể, endpoint loopback và thời gian hữu hạn.

### 8.1. IPv6 loopback phải được kiểm tra riêng

Đọc trạng thái:

~~~bash
ip -6 address show dev lo
ss -6 -lnt 'sport = :49153'
lsof -nP -iTCP:49153 -sTCP:LISTEN
~~~

Chỉ tiếp tục nếu IPv6 loopback có thể dùng và cổng không có đối tượng cần giữ. Nếu IPv6 bị tắt hoặc bản nc không hỗ trợ, ghi giới hạn và bỏ nhánh; không bật IPv6 hoặc đổi sysctl trong lab.

Terminal A:

~~~bash
timeout --signal=TERM --kill-after=2s 45s \
  nc -6 -n -d -l ::1 49153
~~~

Terminal C, khi listener còn đang chờ:

~~~bash
ss -6 -lntp 'sport = :49153'
lsof -nP -i6TCP:49153 -sTCP:LISTEN
~~~

Terminal B:

~~~bash
nc -6 -n -z -v -w 3 ::1 49153
ipv6_probe_rc=$?
printf 'IPv6 TCP probe exit=%s\n' "$ipv6_probe_rc"
~~~

Đích truyền cho nc là `::1` và port là một đối số riêng; không dùng cú pháp URL `[::1]:49153` làm nguyên đối số address nếu công cụ yêu cầu tách như ở đây.

Đây là listener chỉ bind IPv6 loopback. Không suy thành đã có listener IPv4 hoặc đường IPv6 ra LAN. Nếu muốn kiểm chứng IPv4, thực hiện phép thử IPv4 tương ứng với một listener được thiết kế cho family đó.

Dọn phiên ở đúng terminal A hoặc chờ hết hạn, rồi đọc lại ss/lsof. Không tạo thêm wildcard listener để làm cả hai family cùng được.

### 8.2. UDP: quan sát payload tại nơi nhận do mình sở hữu

Chọn cổng 49154 cho ví dụ UDP, kiểm tra trước:

~~~bash
ss -4 -lnu 'sport = :49154'
lsof -nP -iUDP:49154
~~~

Nếu cổng đang dùng, không dừng service khác. Chọn cổng cao khác có điều kiện phù hợp và thay nhất quán, hoặc bỏ nhánh.

Với netcat-openbsd đã xác minh có `-W` nhận số packet, terminal A:

~~~bash
timeout --signal=TERM --kill-after=2s 45s \
  nc -4 -n -d -u -l -W 1 127.0.0.1 49154
~~~

`-u` chọn UDP. `-W 1` yêu cầu kết thúc sau giới hạn packet nhận theo ngữ nghĩa bản nc; timeout vẫn bao ngoài phòng trường hợp không có dữ liệu. Không có TCP handshake ở nhánh này.

Trong khi A đang chờ, terminal C:

~~~bash
ss -4 -lnup 'sport = :49154'
lsof -nP -iUDP:49154
~~~

Đừng yêu cầu xuất hiện TCP LISTEN. Ghi local endpoint, giao thức và PID/FD nếu đọc được.

Terminal B gửi một marker ngắn:

~~~bash
printf 'lab-udp-payload-01\n' |
  nc -4 -n -u -w 1 127.0.0.1 49154
udp_sender_rc=$?
printf 'UDP sender exit=%s\n' "$udp_sender_rc"
~~~

Xác minh terminal A thật sự hiện đúng marker. Đây là chứng cứ receiver lab đã quan sát payload tương ứng, mạnh hơn việc phía gửi chỉ hoàn tất lệnh.

Nhánh này là gửi một chiều, không tạo server echo và không chứng minh response về client. Không nói request/response UDP đều tốt nếu chưa có phản hồi ứng dụng được kiểm tra.

Nếu sender hoàn tất nhưng A không in marker, không kết luận nhận thành công. Kiểm tra đúng port/family, listener có còn chờ, output và variant; không tăng thành vòng gửi vô hạn để làm dữ liệu xuất hiện.

### 8.3. Không dùng probe UDP để tạo một sự bảo đảm giả

Không cần chạy `nc -u -z` tới cổng trống để chứng minh cả hai đều thành công. Hạn chế của phương pháp đã được mô tả; phép thử có giá trị là quan sát tại receiver hoặc response đúng giao thức.

Việc một datagram được gửi trên loopback hôm nay không kiểm chứng DNS, UDP qua firewall, packet loss ngoài mạng hoặc service thật. UDP payload sai giao thức có thể bị một dịch vụ hợp lệ bỏ qua hoàn toàn.

Sau nhánh, xác nhận listener/wrapper lab kết thúc và không còn UDP socket lab trong ss/lsof. Không xóa cache, route hoặc file hệ thống; lab không tạo các cấu hình đó.

## 9. Quy trình chẩn đoán một cổng dịch vụ thật

Không bắt đầu bằng một lệnh scan nhiều port. Một kiểm tra nhỏ, có mục tiêu sẽ giúp khoanh phạm vi và giữ kết quả dễ giải thích.

### 9.1. Bước 1: định nghĩa triệu chứng và nguồn thử

Ghi câu hỏi cụ thể:

~~~text
Từ máy/namespace X, lúc T, TCP IPv4 tới IP Y port Z có connect được không?
~~~

Không dùng một câu chung như port 8080 lỗi khi người này thử localhost, người khác thử IP LAN và người khác thử hostname qua load balancer.

Thu thập:

- Tên dịch vụ/unit/container nếu biết.
- Giao thức, family, địa chỉ/hostname và port.
- Client ở đâu, có proxy/VPN hay không.
- Thời điểm và tần suất lỗi.
- Lỗi connect, timeout, reset hay lỗi ứng dụng sau connect.
- Thay đổi gần đây về bind, deployment, firewall hoặc đường mạng.

Nếu chỉ lỗi một family hoặc một nguồn, giữ sự khác biệt đó trong báo cáo thay vì gộp thành server down.

### 9.2. Bước 2: nhìn listener ngay trong phạm vi server

Với port 8080 làm ví dụ đã được xác định:

~~~bash
date -Is
ss -4 -lnt 'sport = :8080'
ss -6 -lnt 'sport = :8080'
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Nếu là UDP, đổi nhóm lệnh theo giao thức. Nếu ứng dụng dùng UNIX socket phía sau proxy, tìm socket/port đúng kiến trúc thay vì yêu cầu mọi worker đều có một listener TCP công khai.

Đối chiếu local address với đích client:

- Bind 127.0.0.1 nhưng client nhắm IP LAN: có một chênh lệch phạm vi bind cần xem xét.
- Bind một IP cụ thể khác IP client dùng: kiểm tra cấu hình/ngữ cảnh.
- Chỉ thấy IPv6: chưa suy IPv4 được nhận.
- Không thấy listener: kiểm tra app log, family, timing, namespace, socket activation và forwarding.

Không coi một ảnh không có listener ở host là đủ phủ nhận một dịch vụ container được publish qua một cơ chế khác.

### 9.3. Bước 3: xác minh owner và cấu hình ứng dụng

Từ PID/FD, xác minh process/start time và unit/container. Đọc log ngay quanh thời điểm app bind/khởi động.

Ví dụ với một unit thật đã biết:

~~~bash
systemctl status ten-unit-da-xac-minh.service --no-pager -l
sudo journalctl -u ten-unit-da-xac-minh.service -b \
  --since '-15 minutes' -o short-iso --no-pager
~~~

Tên unit là placeholder. Không chạy stop/restart chỉ vì đã tìm thấy nó.

Tìm các lỗi như bind address không tồn tại, permission, address in use hoặc cấu hình sai port. Address in use không đồng nghĩa process chiếm cổng là rác. Có thể socket unit, process hợp lệ, wildcard/dual stack hoặc cơ chế reuse tham gia.

Nếu ownership chưa rõ do quyền, ghi điều đó; đừng thay nó bằng một phỏng đoán PID.

### 9.4. Bước 4: thử transport từ các nguồn có ý nghĩa

Chỉ tới endpoint đã được phép kiểm tra, một port mỗi phép thử và timeout rõ ràng:

~~~bash
nc -4 -n -z -v -w 3 DIA_CHI_IPV4_THAT 8080
~~~

Placeholder không phải chuỗi để chạy nguyên văn. Thay bằng address số đã xác minh.

Có thể cần hai vị trí:

| Nguồn thử | Câu hỏi được thu hẹp |
|---|---|
| Cùng namespace server, tới loopback nếu đúng bind | Listener/local path có nhận ở endpoint đó không? |
| Cùng server tới IP local cụ thể | Endpoint có hợp với address/family đã bind không? |
| Client thật được phép | Đường giữa client và endpoint có cho phép connect lúc thử không? |
| Phía sau proxy/load balancer theo quyền | Backend/direct path có khác public path không? |

Không suy thành công ở loopback là thành công từ client LAN. Nếu chỉ client ngoài lỗi, kiểm tra route/return path, policy, firewall/ACL, NAT và proxy theo kiến trúc.

Bài không mở firewall để thử xem. Đầu tiên phải xác định sự khác biệt và đọc chính sách hiện có trong phạm vi được phép; thay đổi policy cần đúng mục tiêu và kiểm chứng.

### 9.5. Bước 5: kiểm tra đúng giao thức ứng dụng

Nếu TCP connect được nhưng người dùng vẫn lỗi, chuyển câu hỏi lên lớp ứng dụng:

- TLS certificate/SNI/trust có đúng không?
- HTTP request tới đúng host/path và trả status/body mong đợi không?
- Database handshake/query có hoàn thành với quyền phù hợp không?
- Proxy nhận connect nhưng backend có lỗi không?
- Service có accept connection rồi chờ một thông điệp mở đầu cụ thể không?

Dùng client ứng dụng phù hợp và yêu cầu có kiểm soát. Một raw nc TCP không tự hiểu TLS hoặc phiên đăng nhập.

Không gửi credential plaintext qua nc để test login. Khi cần xác thực thật, dùng cơ chế/client bảo vệ và môi trường đúng yêu cầu.

### 9.6. Bước 6: kiểm chứng sau sửa với cùng điều kiện

Sau một thay đổi có chủ đích, đo lại:

~~~text
Đúng protocol/family/endpoint
Đúng namespace và source thử
Đúng listener/owner được mong đợi
Transport và ứng dụng theo mục tiêu
Không tạo ảnh hưởng ngoài phạm vi
~~~

Ghi trước/sau thay vì chỉ nói đã mở port. Một fix bind làm listener chuyển từ loopback sang wildcard có thể mở phạm vi tiếp nhận rộng hơn; nó phải phù hợp thiết kế, không phải mặc định tốt hơn.

Nếu chỉ hoàn tất TCP probe, báo hoàn tất bước đó và ghi phần application chưa kiểm chứng. Không nâng kết luận theo mong muốn của người thực hiện.

## 10. Ca chẩn đoán có lời giải thích

### 10.1. Có listener loopback, client LAN timeout

Dữ kiện học tập:

~~~text
Server ss: TCP LISTEN 127.0.0.1:8080
Local nc 127.0.0.1:8080: succeeded
Client LAN nhắm 192.168.50.20:8080: timeout
~~~

Điều đã biết: local listener nhận kết nối loopback ở lần thử. Nó không phải listener bind IP LAN theo dòng được cho.

Chưa thể quy timeout duy nhất cho bind. Đích client có thể còn bị firewall/drop hoặc đường truyền khác, nhưng có một chênh lệch endpoint rõ cần xử lý theo thiết kế.

Nếu dịch vụ vốn chỉ nên ở sau proxy local, bind loopback có thể đúng; client phải đi qua proxy dự kiến. Không tự chuyển 0.0.0.0 để cho mọi người vào mà bỏ kiến trúc.

### 10.2. ss thấy peer 443 nhưng máy không chạy web server

Dữ liệu:

~~~text
ESTAB local 192.168.50.20:54718 peer 203.0.113.10:443
Không có TCP LISTEN local 443 trong phạm vi đã đọc.
~~~

Dòng ESTAB phù hợp một client connection từ máy local tới peer 443. Nó không tự chứng minh máy này là server 443.

Cần hỏi cổng nào là local và cổng nào là peer. Lọc dport 443 để xem kết nối outbound theo góc nhìn socket, lọc sport 443 cùng LISTEN nếu đang tìm server local.

Dải 203.0.113 là địa chỉ tài liệu, không phải đích phải probe trong bài.

### 10.3. lsof trả nhiều dòng ngoài PID dự kiến

Bạn chạy `lsof -p PID -iTCP` và thấy socket của nhiều process. Trước khi gọi đó là lỗi lsof hoặc process giả mạo, kiểm tra cách kết hợp tiêu chí.

Dùng `-a` cho câu hỏi giao giữa PID và tập TCP, rồi đọc lại. Xác minh PID thật/start time. Không lấy mọi PID trong output OR ban đầu để dừng hàng loạt.

### 10.4. Listener đã hết sau probe đầu

Một người tạo `nc -l` không có -k, sau đó dùng `nc -z` để test. Lần đầu thành công, lần sau refused, và ss không còn LISTEN.

Điều này có thể đúng với vòng đời listener one-shot: một connection đã được accept rồi chương trình kết thúc. -z không phải hành vi quan sát không kết nối.

Muốn test payload, tạo lại listener đã xác minh hoặc thiết kế listener nhiều connection có giới hạn rõ. Không thêm service manager/restart loop vô hạn chỉ để một lab nhỏ luôn xanh.

### 10.5. UDP success nhưng receiver không có marker

Sender báo thành công theo công cụ, nhưng listener UDP do lab sở hữu không ghi marker. Chưa có chứng cứ delivery tại nơi nhận.

Kiểm tra endpoint/family/timing, listener đã bind trước khi gửi chưa, variant và output. Nếu là dịch vụ thật, payload có đúng protocol không và có phản hồi hợp lệ nào không?

Không suy từ exit 0 của phía gửi rằng firewall hay ứng dụng đã được kiểm chứng.

### 10.6. TCP 443 thành công, HTTPS vẫn lỗi

Các khả năng cần kiểm tra ở lớp sau connect gồm TLS version/certificate/SNI, virtual host, proxy/backend, authentication và request path.

Nc TCP success chỉ giúp thu hẹp rằng connect tới endpoint thử đã được thiết lập tại thời điểm đó. Nó không cho phép bỏ qua mọi vấn đề mạng trong request thật, vì request thật có thể resolve ra address khác hoặc đi qua proxy khác.

Ghi đúng hostname/IP/family/source của cả hai phép thử để tránh so hai đường không giống nhau.

## 11. Các giới hạn và lựa chọn vận hành

Network namespace cách ly các thành phần như protocol stack, route và socket port; xem [network_namespaces(7)](https://man7.org/linux/man-pages/man7/network_namespaces.7.html) khi cần đối chiếu phạm vi.

### 11.1. Snapshot không phải lịch sử

Ss và lsof phản ánh trạng thái trong khoảng chúng thu thập. Process có thể thoát, FD có thể được đóng/tái sử dụng và listener có thể restart giữa hai lần đọc.

Nếu cần chụp lại, dùng vài mẫu hữu hạn với timestamp. Một vòng đọc port lab ví dụ:

~~~bash
for socket_sample in 1 2 3; do
    date -Is
    ss -lnt 'sport = :49152'
    sleep 1
done
~~~

Đây không phải đo tải chính xác từng millisecond. Không quét mọi socket và mọi process liên tục nếu chỉ hỏi một endpoint.

### 11.2. Không vội giết process chiếm cổng

Cổng đang được dùng có thể do service đúng, proxy, socket activation hoặc phiên khác mà người vận hành chưa biết. Trước thay đổi, phải xác minh danh tính và quy trình quản lý.

Các lệnh ngắt process/socket là hành động có thể làm mất kết nối. Chúng không cần thiết để đọc cổng và không dùng trong lab.

Nếu cần khởi động ứng dụng mới mà port bị chiếm, có thể chọn port thử khác hoặc điều chỉnh thiết kế theo quyền. Đừng tự dừng process đang phục vụ người khác.

### 11.3. Chọn phạm vi chủ động nhỏ nhất đủ câu hỏi

Một TCP probe cũng có thể tạo log/metrics/accept và tác động listener one-shot. Một UDP payload có thể được ứng dụng xử lý nếu vô tình tới service thật.

Vì vậy, bài chỉ tạo listener loopback riêng và dùng một marker không nhạy cảm. Khi kiểm tra ngoài VM, phải có quyền với endpoint/source và giao thức tương ứng.

Không mở rộng một lỗi port 8080 thành quét 1–65535 hay nhiều host. Port range là tính năng công cụ, không phải điều kiện cần để làm chẩn đoán của bài.

### 11.4. Bảo vệ dữ liệu quan sát

Output process/socket có thể lộ IP nội bộ, user, tên service hoặc đường dẫn. Payload/banner có thể chứa thông tin nhạy cảm của ứng dụng.

Chỉ lưu phần cần thiết, xử lý dữ liệu theo môi trường và không gửi secret qua listener lab. Bài không dùng nc để truyền file thật, tạo reverse shell hoặc gắn stdin/stdout của shell vào mạng.

## 12. Bài tập tự thực hành và phân tích

Hoàn thành phần đề trước khi đọc đáp án ở phần 13. Các ca độc lập, không yêu cầu kết nối tới hệ thống ngoài phạm vi được phép hoặc chạy lệnh ngắt process.

### Bài 1 — Ba góc nhìn

Giải thích khác nhau giữa ba kết quả:

1. `ss -lnt 'sport = :8080'` có dòng listener.
2. `lsof -nP -iTCP:8080 -sTCP:LISTEN` cho biết PID/FD.
3. Một phép nc TCP thành công từ một client xác định tới address/port đã ghi.

Đã đủ khẳng định mọi người dùng truy cập HTTPS thành công chưa? Nêu điều còn thiếu.

### Bài 2 — Local hay peer?

Dữ liệu minh họa:

~~~text
ESTAB local 192.168.50.20:54718 peer 203.0.113.10:443
~~~

1. Có phải local đang lắng nghe port 443 không?
2. Muốn tìm listener local 443, chọn bộ lọc và trạng thái nào?
3. Muốn xem established với peer port 443, chọn bộ lọc nào?

Địa chỉ peer thuộc dải tài liệu, không cần probe thật.

### Bài 3 — Loopback khác wildcard

Server chỉ có listener TCP `127.0.0.1:8080`. Client ở máy khác nhắm `192.168.50.20:8080` không kết nối được.

1. Local address trong listener cho biết điều gì?
2. Có nên tự đổi sang `0.0.0.0` không?
3. Nếu dịch vụ dự kiến nằm sau reverse proxy local thì cần xem đường truy cập nào?
4. Có thể khẳng định mọi timeout trong ca này đều chỉ do bind không?

### Bài 4 — IPv4 và IPv6

Ss cho thấy listener `[::]:8443`. Bạn chưa xem IPV6_V6ONLY/cấu hình app và chưa có phép thử IPv4.

Có thể báo IPv4 và IPv6 đều tốt không? Viết cách tách phép thử mà không chỉnh sysctl toàn máy. Nếu hostname có nhiều A/AAAA, cần ghi thêm dữ kiện nào?

### Bài 5 — Bẫy grep

Một người dùng:

~~~bash
ss -ant | grep 80
~~~

rồi báo máy có web server ở port 80.

Nêu ít nhất ba kiểu khớp không chứng minh listener local 80. Viết lệnh ss có bộ lọc rõ để xem TCP listener local 80.

### Bài 6 — Lsof và phép AND

Bạn cần chỉ xem TCP socket thuộc PID 4321 đã được xác minh. Đánh giá:

~~~bash
lsof -nP -p 4321 -iTCP
~~~

Viết cách kết hợp điều kiện phù hợp. Muốn chỉ listener 8080 của PID này, viết mẫu lệnh và giải thích vì sao thứ tự đặt `-p`/`-i` không thay cho `-a`.

### Bài 7 — PID/FD và quyền

Ss có listener nhưng không có phần users/process trong output của user hiện tại. Lsof không hiện owner mong đợi.

Có đủ để kết luận socket không có process hoặc bị ẩn độc hại không? Cần xem quyền, namespace và vòng đời thế nào? Có được dùng một PID phỏng đoán rồi kill không?

### Bài 8 — Mã trả về bị mất

Bạn chạy:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
date -Is
printf '%s\n' "$?"
~~~

Mã cuối thuộc lệnh nào? Sửa mẫu để lưu đúng exit của nc. Nếu pipe nc qua grep, cần thận trọng điều gì khi đọc `$?`?

### Bài 9 — Probe tiêu thụ listener

Trong lab, listener nc không có -k được tạo và xác minh LISTEN. Probe -z lần đầu thành công; listener kết thúc. Probe lần hai nhận refused.

Đây có bắt buộc chứng minh một lỗi mạng hoặc crash không? -z có thực hiện connection không? Muốn gửi marker tiếp thì cần làm gì trước?

### Bài 10 — TCP success khác HTTPS

Client nc tới TCP 443 thành công. Client HTTPS vẫn báo certificate/SNI hoặc HTTP lỗi.

Nêu phạm vi kết luận của nc và các lớp phải kiểm tra tiếp. Vì sao không nên sửa firewall ngay chỉ từ lỗi HTTPS này?

### Bài 11 — Timeout và refused

Hai ca độc lập:

- Ca A: nc TCP báo Connection refused.
- Ca B: nc TCP hết thời gian chờ.

Có thể gán A = ứng dụng chết và B = firewall drop như nguyên nhân duy nhất không? Nêu ít nhất hai hướng cần xem cho mỗi ca.

### Bài 12 — UDP exit 0

Bạn chạy một lệnh nc UDP và nó trả 0, nhưng không có response. Bạn định báo UDP service đang mở.

Vì sao chưa đủ? Nếu receiver lab do bạn sở hữu, chứng cứ đơn giản nào mạnh hơn? Với một DNS server thật được phép kiểm tra, vì sao client DNS phù hợp hữu ích hơn raw payload vô nghĩa?

### Bài 13 — Timeout của listener

Một người tạo:

~~~bash
nc -4 -n -l -w 3 127.0.0.1 49152
~~~

và mong listener tự dừng sau 3 giây với bản netcat-openbsd dùng trong bài.

Điều gì cần sửa trong kỳ vọng? Viết cách giới hạn tổng thời gian bằng wrapper như lab. Exit 124 của GNU timeout có phải phản hồi port đóng từ server không?

### Bài 14 — Namespace và container

Host ss không có listener TCP 8080. Một container có listener 8080 trong namespace của nó và runtime đã publish host port theo thiết kế.

1. Output trống của host ss có tự phủ nhận việc publish không?
2. Cần phân biệt application listener, proxy/NAT/forwarding và network namespace thế nào?
3. Vì sao 127.0.0.1 trong container không tự là loopback của host?

### Bài 15 — Trạng thái socket

Phân biệt TCP LISTEN, ESTAB, CLOSE-WAIT và TIME-WAIT ở mức quản trị cơ bản.

Một dòng TIME-WAIT có buộc phải kill process để lấy port không? Nhiều CLOSE-WAIT kéo dài gợi ý kiểm tra gì và còn cần dữ kiện nào trước khi gọi là leak?

### Bài 16 — Dọn lab đúng phạm vi

Trong VM có hai phiên nc: một listener lab của bạn và một phiên của người khác. Bạn muốn kết thúc lab.

Vì sao `pkill nc` hoặc `killall nc` không phù hợp? Cách nào kiểm soát vòng đời listener lab ngay từ lúc chạy? Cần đọc lại trạng thái nào sau dọn?

### Bài 17 — Viết báo cáo đúng mức chứng cứ

Dữ liệu độc lập được cung cấp:

~~~text
14:20:10, namespace của service:
TCP LISTEN 127.0.0.1:8080, PID 4321 FD 7.
14:20:15, local nc TCP tới 127.0.0.1:8080 thành công.
Chưa thử từ client LAN.
Chưa kiểm tra HTTP/TLS.
~~~

Viết báo cáo 4–6 câu, nêu điều đã xác nhận và điều chưa kiểm chứng. Không ghi port đã mở cho toàn mạng hoặc ứng dụng hoàn toàn khỏe.

### Bài 18 — Kết quả lab UDP

Trong nhánh UDP loopback, sender hoàn thành lệnh và terminal A hiện đúng marker. Listener dừng sau giới hạn nhận, không tạo echo.

Được kết luận gì về payload và phạm vi? Có chứng minh response về client, UDP Internet và mọi UDP service không? Nêu các giới hạn cần ghi.

## 13. Hướng dẫn đáp án và tự đối chiếu

### Đáp án 1

Ss hỗ trợ nhận diện socket/state/bind trong namespace và thời điểm quan sát. Lsof bổ sung process/FD giữ tham chiếu theo quyền và góc nhìn của nó. Nc cung cấp một phép thử chủ động từ nguồn tới endpoint theo chế độ đã dùng.

Ngay cả khi cả ba phù hợp, chưa đủ để khẳng định mọi người dùng có HTTPS tốt. Cần kiểm tra đúng hostname/family/source, TLS, certificate/SNI, request HTTP, authentication/backend và phạm vi người dùng mục tiêu. Chỉ báo phạm vi đã thử.

### Đáp án 2

1. Không. Port 443 ở phía peer trong dòng này; local port là 54718.
2. Ví dụ `ss -lnt 'sport = :443'`, tách -4/-6 khi cần.
3. Ví dụ `ss -nt state established '( dport = :443 )'`.

Không dùng dòng ESTAB như bằng chứng LISTEN. Khi ss chạy ở phía khác của cùng kết nối, góc local/peer cũng đổi.

### Đáp án 3

Listener được đưa ra chỉ bind IPv4 loopback trong namespace đó. Nó không tự nhận kết nối tới IP LAN của host.

Không mặc định đổi wildcard. Nếu thiết kế dùng reverse proxy, người dùng có thể cần nhắm endpoint proxy, còn backend loopback là chủ đích hợp lệ. Cần xem config proxy, route và policy đúng phạm vi.

Dữ liệu cho thấy chênh lệch endpoint đáng kiểm tra, nhưng timeout bên ngoài vẫn có thể liên quan policy/drop hoặc đường mạng. Không gán duy nhất nguyên nhân khi chưa có chứng cứ.

### Đáp án 4

Chưa đủ. IPv6 wildcard có thể hoặc không nhận IPv4 theo socket options/app config. Thực hiện client probe đúng IPv4 và IPv6 tới endpoint đã biết, không suy từ một dòng.

Với tên có nhiều address, ghi address/family đã thử, nguồn/thời điểm và việc đi qua proxy/load balancer nếu có. Không thay sysctl toàn máy để loại bỏ sự khác nhau mà chưa hiểu.

### Đáp án 5

Có thể khớp 8080, 18080, một phần IP, peer 80 của outbound connection hoặc một socket không LISTEN. Câu hỏi listener cần state/giao thức và local port rõ:

~~~bash
ss -lnt 'sport = :80'
~~~

Thêm -4/-6 theo mục tiêu. Cổng 80 theo quy ước không tự xác minh nội dung web server.

### Đáp án 6

Dùng:

~~~bash
lsof -nP -a -p 4321 -iTCP
lsof -nP -a -p 4321 -iTCP:8080 -sTCP:LISTEN
~~~

`-a` kết hợp các tiêu chí chọn theo AND trong câu hỏi này. Các tiêu chí chọn thường OR nếu không có -a; đặt -p trước -i không thay đổi điều đó.

PID 4321 phải được xác minh là tiến trình mục tiêu trong lần chạy hiện tại. Không sao chép số ví dụ thành PID thật.

### Đáp án 7

Chưa đủ. Thông tin process phụ thuộc quyền/procfs/namespace và vòng đời. Socket có thể hết trước khi lsof đọc, hoặc có trạng thái không còn FD như một listener thông thường.

Dùng quyền đọc được cấp, xác nhận cùng namespace, chụp thời điểm và xác minh PID/start time khi có dữ liệu. Không kill một PID phỏng đoán để thử.

### Đáp án 8

Mã cuối thuộc lệnh date. Cần lưu ngay:

~~~bash
nc -4 -n -z -v -w 3 127.0.0.1 49152
nc_rc=$?
printf 'nc exit=%s\n' "$nc_rc"
~~~

Trong pipeline, mã cuối thường là mã lệnh cuối theo chế độ Bash thông thường; nếu đó là grep thì không còn đại diện exit nc. Muốn tự động hóa đầy đủ phải xử lý trạng thái pipeline/các lệnh thành phần có chủ đích, không thêm một grep rồi đổi ý nghĩa kết quả.

### Đáp án 9

Không bắt buộc là lỗi. -z thực hiện một TCP connection dù không gửi payload ứng dụng; listener one-shot có thể accept rồi kết thúc đúng vòng đời.

Cần xác nhận phiên cũ đã dừng, port không có listener lạ, tạo lại listener lab đúng endpoint và xác minh LISTEN trước khi gửi marker. Không chạy nhiều listener chồng nhau hoặc tạo restart loop vô hạn.

### Đáp án 10

Nc TCP success là bằng chứng connect cho endpoint/source/time đã thử. Nó không kiểm chứng TLS, certificate/SNI, HTTP virtual host/path, quyền hay backend.

Dùng client TLS/HTTP phù hợp và đối chiếu đúng hostname/address/family. Firewall không phải lời giải đầu tiên cho một lỗi certificate/SNI đã có connect; vẫn phải giữ đúng phạm vi và đường đi của request thật.

### Đáp án 11

Không. Refused có thể phù hợp endpoint không có listener hoặc một cơ chế reject chủ động; cần ss/lsof đúng phạm vi, address/family và policy. Không đồng nhất nó với một process cụ thể chết.

Timeout có thể liên quan drop, route/return path, đích không phản hồi, packet loss, tải hoặc một đường qua NAT/proxy. Cần source, target, time và chứng cứ phía server/mạng. Không khẳng định duy nhất firewall từ một thời hạn.

### Đáp án 12

UDP không có handshake TCP và successful send/connect ở local không chứng minh receiver nhận. Một số chế độ -uz của netcat-openbsd có giới hạn đã được cảnh báo, không dùng làm health check service.

Ở lab, A hiện đúng marker giúp chứng minh receiver đã quan sát payload tương ứng. Với DNS service, một request DNS đúng và response được parse phù hợp trả lời câu hỏi tốt hơn raw payload mà server có thể bỏ qua. Vẫn cần đúng source/family/target và phạm vi.

### Đáp án 13

-w không giới hạn thời gian listen như kỳ vọng trong bản dùng ở bài. Một wrapper hữu hạn:

~~~bash
timeout --signal=TERM --kill-after=2s 45s \
  nc -4 -n -d -l 127.0.0.1 49152
~~~

124 thuộc việc timeout đã hết hạn theo ngữ nghĩa mặc định, không phải refused từ server. Ghi rõ mã của wrapper và đọc lại ss/lsof để xác nhận listener lab đã dừng.

### Đáp án 14

Không phủ nhận tự động. Runtime có thể publish bằng proxy hoặc NAT/forwarding; cơ chế đó không luôn tạo một listener process ở host giống application bind trực tiếp.

Cần xem app socket trong namespace đúng, mapping public/backend và cách runtime quản lý nó. Network namespace cách ly stack/route/socket port theo mô hình Linux; 127.0.0.1 là loopback trong namespace đó, không mặc nhiên là host. Không flush NAT hoặc restart container từ một ảnh ss trống.

### Đáp án 15

LISTEN chờ connection mới; ESTAB là trạng thái TCP đã established; CLOSE-WAIT thường đã nhận đóng chiều từ peer và local còn xử lý/đóng; TIME-WAIT là một phần giai đoạn sau đóng.

TIME-WAIT không phải listener còn phục vụ và không buộc kill process. Nhiều CLOSE-WAIT kéo dài gợi ý xem logic đóng FD, nhưng cần xu hướng, số connection, traffic và vòng đời ứng dụng trước khi kết luận leak.

### Đáp án 16

Lệnh ngắt mọi nc chọn theo tên quá rộng và có thể ảnh hưởng phiên người khác. Lab giữ listener foreground ở terminal riêng, bind loopback, timeout bao ngoài và dừng Ctrl+C đúng phiên nếu cần.

Sau đó dùng ss/lsof lọc đúng protocol/family/local port để xác nhận không còn listener lab; kiểm tra các client/wrapper của lab đã kết thúc. Đối tượng khác còn trên port phải được giữ nguyên và ghi đúng owner.

### Đáp án 17

Một cách viết:

~~~text
Tại 14:20:10 trong namespace của service, có TCP listener 127.0.0.1:8080,
được ghi gắn với PID 4321 FD 7.
Phép thử nc TCP từ local tới đúng loopback endpoint thành công lúc 14:20:15.
Kết quả này xác nhận listener/connect trong phạm vi đó ở thời điểm thử.
Chưa kiểm chứng client LAN hoặc các address/family khác.
Chưa kiểm tra HTTP/TLS, backend và nghiệp vụ ứng dụng.
~~~

Không biến một loopback connect thành kết luận mọi client đều truy cập được. Nếu là dữ liệu học tập, chỉ báo phân tích dữ liệu cung cấp, chưa thực thi lệnh.

### Đáp án 18

Có thể kết luận receiver lab trong namespace/loopback đó đã quan sát marker được gửi, theo timeline và endpoint đã ghi nhận. Sender exit và dòng marker là hai chứng cứ khác nhau.

Chưa có echo/response về client, chưa kiểm chứng UDP qua mạng ngoài, firewall/route khác, packet loss hoặc service protocol thật. Kết quả không mở rộng thành mọi UDP port đều tốt.

## 14. Mẫu báo cáo kiểm tra cổng

Có thể điền khung sau bằng dữ liệu thực:

~~~text
Mục tiêu:
  Listener local / transport connect / giao thức ứng dụng.

Nguồn và ngữ cảnh:
  Host/VM/container, network namespace, địa chỉ nguồn khi liên quan.
  Timestamp/timezone.

Endpoint:
  TCP hay UDP, IPv4 hay IPv6.
  Hostname nếu có, IP thực được thử, port.

Socket local:
  ss: endpoint, state, thời điểm, filter đã dùng.
  lsof: PID/start time/FD, quyền và giới hạn quan sát.
  Bind loopback, IP cụ thể hay wildcard.

Phép thử chủ động:
  Lệnh/variant, timeout, mã trả về và thông báo.
  TCP connect hay payload/request phù hợp.
  Receiver/response quan sát được nếu có.

Kết luận:
  Điều được chứng minh ở đúng phạm vi.
  Điều chưa kiểm chứng và dữ liệu còn thiếu.

Sau thay đổi/lab:
  Listener/client/wrapper nào đã dừng.
  Các service ngoài phạm vi giữ nguyên.
~~~

Không lấy một kết quả duy nhất để điền mọi mục thành PASS. Nếu chỉ đọc ss, mục connect chưa được thực hiện; nếu chỉ TCP connect, mục TLS/ứng dụng chưa thành công theo đó.

Mục tiêu là dùng ss xác định socket, lsof xác định chủ thể giữ socket và nc thực hiện một phép thử có ý nghĩa. Khi giữ rõ protocol, family, bind address, namespace, nguồn thử và thời điểm, kết luận kiểm tra cổng sẽ cụ thể và có thể đối chiếu.
