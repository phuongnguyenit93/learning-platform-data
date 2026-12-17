# TCP, UDP, socket, cổng lắng nghe và trạng thái kết nối

Một dịch vụ có tiến trình đang chạy chưa chắc đã mở socket cần thiết. Một socket đang lắng nghe cũng chưa chứng minh người dùng bên ngoài truy cập được. Để chẩn đoán đúng, cần phân biệt giao thức vận chuyển, địa chỉ bind, cổng local/peer, trạng thái socket và phạm vi quan sát.

Bài này giải thích TCP và UDP theo cách dùng trong quản trị Ubuntu, rồi hướng dẫn đọc `ss` để trả lời những câu hỏi cụ thể: dịch vụ có lắng nghe không, trên địa chỉ nào, bằng giao thức nào, ai đang giữ socket, kết nối đang ở giai đoạn nào và hàng đợi đang nói điều gì.

Phần quan sát dùng lệnh chỉ đọc. Phần thực hành tùy chọn tạo hai chương trình trao đổi văn bản trên loopback, có thời gian chạy hữu hạn. Không cần quét cổng mạng ngoài, thay firewall hay chỉnh tham số TCP để hoàn thành bài.

## 1. Từ IP tới dịch vụ: cổng thêm thông tin gì?

Địa chỉ IP giúp định danh điểm nhận ở lớp mạng trong một phạm vi. Cổng TCP hoặc UDP giúp hệ điều hành chuyển dữ liệu tới socket phù hợp của ứng dụng.

Một endpoint IP thường được mô tả bằng:

```text
họ địa chỉ + địa chỉ IP + giao thức vận chuyển + cổng
```

Ví dụ giả định:

```text
IPv4, 192.0.2.20, TCP, cổng 443
IPv4, 192.0.2.20, UDP, cổng 443
```

Hai endpoint trên khác giao thức. Cùng số cổng không làm TCP và UDP trở thành cùng một dịch vụ hay cùng một kiểu socket.

Một kết nối TCP đã hình thành thường được nhận diện trong ngữ cảnh network namespace bằng cặp địa chỉ/cổng local và peer, cùng giao thức:

```text
TCP
local: 192.0.2.20:443
peer:  198.51.100.30:52144
```

Các địa chỉ ngoài loopback trong bài là dữ liệu minh họa. Không dùng chúng làm đích kết nối thật.

### 1.1. Cổng không phải PID

PID nhận diện tiến trình trong phạm vi của nó; cổng thuộc cơ chế socket. Một tiến trình có thể giữ nhiều socket. Một socket có thể được nhiều tiến trình giữ tham chiếu, chẳng hạn sau khi fork hoặc qua cơ chế chia sẻ.

Không dùng số cổng để suy ra PID. Nếu thấy cổng 8080 và PID 8080, sự trùng số không tạo quan hệ đặc biệt.

### 1.2. Số cổng chỉ là một đầu mối về ứng dụng

Những quy ước như 22/TCP thường liên quan SSH hoặc 443/TCP thường liên quan HTTPS giúp đọc nhanh. Chúng không xác minh giao thức ứng dụng thật sự đang chạy.

Một ứng dụng tự viết có thể bind TCP 443 nhưng không nói TLS. UDP 443 có thể được dùng cho một giao thức ứng dụng khác với TCP 443. Vì thế bản ghi cần giữ cả transport và bằng chứng ứng dụng khi kết luận.

Dùng tùy chọn số của công cụ giúp tránh nhãn dịch vụ tạo cảm giác đã xác minh đúng ứng dụng.

### 1.3. Cổng client thường được cấp tự động

Khi chương trình tạo kết nối đi ra mà không tự bind cổng nguồn, kernel thường chọn một cổng local tạm thời theo chính sách.

Có thể đọc khoảng được cấu hình trên Linux:

```bash
cat /proc/sys/net/ipv4/ip_local_port_range
```

Giá trị này là cấu hình của máy, không phải danh sách tất cả cổng đang dùng. Không giả định mọi Ubuntu dùng cùng khoảng, và không đổi nó trong bài.

Một phía client có cổng local 52144 trong ví dụ không có nghĩa nó là listener ở 52144. Vai trò được xác định từ trạng thái và cách dùng socket, không chỉ từ số lớn hay nhỏ.

## 2. TCP và UDP: khác biệt cần cho việc đọc số liệu

| Đặc tính | TCP | UDP |
| --- | --- | --- |
| Dạng dữ liệu ứng dụng | Luồng byte | Datagram có ranh giới thông điệp |
| Thiết lập transport | Có cơ chế hình thành kết nối | Không có bắt tay thiết lập kiểu TCP |
| Thứ tự/gửi lại | TCP cung cấp các cơ chế đảm bảo luồng theo thứ tự và truyền lại khi cần | UDP không tự cung cấp đảm bảo giao nhận, thứ tự hay chống trùng ở mức tương tự |
| Theo dõi trạng thái | Có các trạng thái như LISTEN, ESTAB, CLOSE-WAIT | Có trạng thái socket Linux, nhưng không mang cùng ý nghĩa bắt tay/đóng như TCP |
| Kiểm tra ứng dụng | Kết nối transport chưa đủ chứng minh yêu cầu đã được xử lý | Gửi datagram chưa đủ chứng minh phía nhận đã nhận hoặc xử lý |

TCP cung cấp một luồng hai chiều; ứng dụng phải tự định nghĩa ranh giới yêu cầu, chẳng hạn theo độ dài, ký tự phân cách hoặc cấu trúc giao thức. UDP giữ đơn vị datagram, nhưng ứng dụng phải xử lý các yêu cầu về tin cậy nếu cần. [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html), [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html).

### 2.1. TCP không giữ ranh giới của từng lần write

Giả sử ứng dụng phía gửi ghi:

```text
lần 1: ABC
lần 2: DEF
```

Phía nhận không được giả định mỗi lần đọc sẽ nhận đúng một chuỗi tương ứng. Nó có thể nhận `ABCDEF` cùng lúc hoặc nhiều phần nhỏ, tùy dữ liệu sẵn có và cách đọc.

Vì vậy `ESTAB` không chứng minh hai chương trình hiểu cùng định dạng. Một ứng dụng có thể chờ ký tự kết thúc mà phía kia chưa gửi, dù TCP vẫn hoạt động.

### 2.2. ACK của TCP không phải biên nhận xử lý nghiệp vụ

Nếu dữ liệu được TCP phía nhận xác nhận, điều đó không đồng nghĩa ứng dụng đã ghi dữ liệu bền vững, thực hiện giao dịch hay trả kết quả đúng.

Một socket có hàng đợi bằng 0 cũng chưa chứng minh tác vụ nghiệp vụ thành công. Muốn xác nhận cần phản hồi ứng dụng, log hoặc chỉ số phù hợp.

### 2.3. UDP không phải “TCP nhanh hơn”

UDP không thực hiện cùng cơ chế kết nối và tin cậy như TCP. Ứng dụng có thể xây thêm kiểm soát truyền lại, thứ tự, tắc nghẽn hoặc xác thực trên UDP. Khi đó chi phí và hành vi thuộc cả giao thức ứng dụng, không chỉ tên transport.

Không chọn UDP chỉ vì nghĩ không có bắt tay nghĩa là luôn nhanh và không mất dữ liệu. Không chọn TCP rồi cho rằng ứng dụng không cần timeout hoặc xử lý lỗi.

Đặc tả TCP hiện hành được tổng hợp trong RFC 9293; UDP cơ bản được mô tả trong RFC 768. [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html), [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html).

## 3. Socket là tài nguyên của hệ điều hành

Socket là giao diện giữa chương trình và cơ chế giao tiếp trong kernel. Một socket được tiến trình dùng thông qua file descriptor, nhưng không phải tệp dữ liệu thông thường.

Các thao tác khái niệm cần biết:

| Thao tác | Vai trò |
| --- | --- |
| `socket` | Tạo socket theo family/type/protocol |
| `bind` | Gắn với địa chỉ local |
| `listen` | Đặt socket phù hợp vào chế độ chờ kết nối |
| `accept` | Lấy socket cho một kết nối đến |
| `connect` | Khởi tạo kết nối hoặc gắn peer theo ngữ nghĩa giao thức |
| `send/recv` và các biến thể | Trao đổi dữ liệu |
| `shutdown/close` | Kết thúc một phần giao tiếp hoặc bỏ tham chiếu |

Đây là các thao tác của API, không phải lệnh shell cần chạy trong bài. Chúng giúp giải thích vì sao có socket đang chờ kết nối bên cạnh các socket đã nhận kết nối. [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html).

### 3.1. Listener không biến thành toàn bộ các kết nối client

Với máy chủ TCP thông thường:

```text
socket lắng nghe tại 192.0.2.20:443
         |
         +-- accept -> socket với peer 198.51.100.30:52144
         |
         +-- accept -> socket với peer 198.51.100.31:53002
```

Các socket kết nối có thể cùng local port 443 nhưng khác peer. Listener tiếp tục chờ trong mô hình máy chủ nhiều kết nối.

Không yêu cầu mỗi client phải được cấp một cổng server mới. Chính các endpoint đầy đủ giúp phân biệt các kết nối.

Một chương trình nhỏ dùng một lần accept rồi không tiếp tục listen có thể có hành vi khác. Vì vậy bài thực hành với netcat không được dùng làm bằng chứng mọi server chỉ nhận một client.

### 3.2. Socket không chỉ là TCP/UDP qua IP

Linux còn có UNIX domain socket để giao tiếp trên cùng máy, có thể gắn với pathname hoặc abstract namespace. Nó không có cổng TCP/UDP theo cách đang học. [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html).

Có thể xem riêng:

```bash
ss -x -a
```

Nếu một ứng dụng giao tiếp qua UNIX socket, không thấy listener TCP của nó chưa chắc là lỗi. Không xóa tệp socket dưới `/run` để thử giải quyết khi mới nhận diện.

Bài tập chính từ đây giới hạn vào TCP/UDP IP; những kết luận về datagram UDP không được áp dụng nguyên xi cho mọi loại SOCK_DGRAM khác.

## 4. Bind address quyết định phạm vi local cần đọc

### 4.1. Bảng đọc địa chỉ lắng nghe

| Local address hiển thị | Ý nghĩa cần giữ |
| --- | --- |
| `127.0.0.1:18080` | Bind vào loopback IPv4 trong namespace đó |
| `192.0.2.20:8080` | Bind vào địa chỉ IPv4 cụ thể của ví dụ |
| `0.0.0.0:8080` | Wildcard IPv4 local, không phải địa chỉ client để truy cập |
| `[::1]:18080` | Loopback IPv6 |
| `[::]:8080` | Wildcard IPv6; khả năng nhận IPv4 cần xét thêm |
| `*:8080` | Dạng rút gọn phụ thuộc ngữ cảnh công cụ; tách họ địa chỉ trước khi kết luận |

Wildcard không chứng minh dịch vụ truy cập được từ Internet. Route, namespace, firewall, thiết bị biên và chính sách vẫn có thể chặn.

Loopback trong container thuộc namespace container, không phải loopback của host hay của một container khác.

### 4.2. IPv6 wildcard không tự chứng minh dual stack

Socket IPv6 có thể nhận IPv4-mapped tùy tùy chọn như `IPV6_V6ONLY`, cấu hình ứng dụng và môi trường. Vì thế một dòng `[::]:8080` không đủ để kết luận “chắc chắn có IPv4” hoặc “chắc chắn chỉ IPv6”.

Có thể tách danh sách:

```bash
ss -4 -l -t -n
ss -6 -l -t -n
```

Nhưng việc một socket hiện trong danh sách IPv6 vẫn chưa thay cho kiểm tra hành vi dual stack. Khi cần xác nhận, dùng cấu hình socket/ứng dụng và thử kết nối IPv4/IPv6 có kiểm soát tới chính dịch vụ được phép. [ipv6(7)](https://man7.org/linux/man-pages/man7/ipv6.7.html).

Không đổi `net.ipv6.bindv6only` toàn hệ thống để sửa một dịch vụ chưa được chẩn đoán.

### 4.3. Số cổng cần đi cùng transport và family

Một báo cáo “cổng 53 đang mở” thiếu ít nhất ba câu hỏi:

- TCP hay UDP?
- IPv4 hay IPv6?
- Bind địa chỉ nào và trong namespace nào?

Cách viết cụ thể hơn:

> Trong namespace host tại thời điểm đo, có UDP socket bind 127.0.0.53:53; chưa kết luận dịch vụ nhận truy vấn từ máy khác.

Không dùng `0.0.0.0` như địa chỉ đích của người dùng vì đó là ký hiệu bind wildcard. Chọn loopback hoặc IP cụ thể theo câu hỏi kiểm tra.

## 5. Bắt đầu với ss trên Ubuntu

### 5.1. Ghi thời gian, phiên bản và phạm vi

```bash
date -Is
ss --version
readlink "/proc/$$/ns/net"
```

Ghi host/VM/container và tài khoản đang quan sát. Một ảnh chụp socket rất ngắn có thể bỏ lỡ trạng thái diễn ra nhanh.

### 5.2. Bộ tùy chọn thiết yếu

| Tùy chọn | Mục đích |
| --- | --- |
| `-t` | TCP |
| `-u` | UDP |
| `-l` | Các socket chờ nhận theo cách lọc của công cụ |
| `-a` | Mở rộng tới mọi trạng thái thuộc phạm vi chọn |
| `-n` | Giữ địa chỉ/cổng dạng số |
| `-p` | Thông tin tiến trình đang dùng socket nếu đọc được |
| `-4`, `-6` | Tách họ địa chỉ |
| `-i` | Thông tin TCP chi tiết |
| `-o` | Timer |
| `-H` | Bỏ dòng tiêu đề khi thật sự cần xử lý dữ liệu |

Lệnh `ss` mặc định không phải danh sách đầy đủ listener. Hãy chọn rõ transport, trạng thái và định dạng thay vì đoán từ một lần gọi không tham số. [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html).

Các lệnh nền:

```bash
ss -l -t -n
ss -l -u -n
ss -t -a -n
ss -u -a -n
```

Ở phần đầu, giữ header để biết các cột. Không cần `sudo` chỉ để học cách đọc các endpoint nhìn thấy trong namespace hiện tại.

## 6. Đọc một dòng ss theo đúng góc nhìn local

### 6.1. Ví dụ listener TCP

Đầu ra giả định của `ss -ltnp`:

```text
State   Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN  0      128    127.0.0.1:18080    0.0.0.0:*         users:(("nc",pid=4201,fd=3))
```

Đọc lần lượt:

- `LISTEN`: socket đang chờ kết nối TCP.
- `127.0.0.1:18080`: bind loopback IPv4, cổng 18080.
- `0.0.0.0:*` ở cột peer: chưa gắn với một peer cụ thể; không phải server đang kết nối tới 0.0.0.0.
- Thông tin `users`: công cụ đọc được tiến trình `nc`, PID 4201, descriptor 3 đang dùng socket trong snapshot đó.
- Hai cột Q phải được giải thích theo trạng thái LISTEN, không lấy ý nghĩa byte của ESTAB áp sang.

Số PID, fd và backlog trong dữ liệu này chỉ minh họa, không phải kết quả cần xuất hiện đúng trên máy bạn.

### 6.2. Ví dụ hai đầu của kết nối loopback

Sau khi có một client local kết nối, có thể thấy:

```text
State Recv-Q Send-Q Local Address:Port  Peer Address:Port
ESTAB 0      0      127.0.0.1:18080     127.0.0.1:52412
ESTAB 0      0      127.0.0.1:52412     127.0.0.1:18080
```

Vì cả client và server đều ở cùng namespace của máy thực hành, công cụ thấy hai socket ở hai đầu của cùng một kết nối TCP.

Một dòng có local port server 18080, dòng kia có local port client 52412. Không đếm thành hai phiên người dùng chỉ vì có hai dòng ESTAB trên cùng máy.

Nếu client ở máy khác, snapshot phía server thường chỉ có đầu local của server. Không được áp quy tắc “chia mọi số dòng cho hai” cho hệ thống thật.

### 6.3. Local không luôn đồng nghĩa server

Đối với một ứng dụng client trên host:

```text
Local Address:Port      Peer Address:Port
192.0.2.20:52412        198.51.100.30:443
```

Cổng 443 nằm ở peer. Nếu lọc local port 443, bạn sẽ bỏ qua socket client đó. Vai trò local/peer luôn tương đối với socket đang được quan sát.

Đối với server, local port thường là cổng dịch vụ. Nhưng một proxy có thể vừa nhận kết nối trên local port dịch vụ, vừa tạo các kết nối đi ra với local port tạm. Cần xem từng socket, không gắn một vai trò duy nhất cho cả tiến trình.

## 7. Lọc theo transport, cổng và trạng thái

### 7.1. Lọc bằng biểu thức của ss

Listener TCP local port 18080:

```bash
ss -l -t -n -p 'sport = :18080'
```

Các socket TCP ở mọi trạng thái có local port 18080:

```bash
ss -t -a -n -p 'sport = :18080'
```

Các socket TCP có local hoặc peer port 18080:

```bash
ss -t -a -n -p '( sport = :18080 or dport = :18080 )'
```

Các kết nối TCP đã thiết lập có peer port 443:

```bash
ss -t -n -p state established 'dport = :443'
```

Trong biểu thức lọc này, `sport` ứng với cổng local của socket đang hiển thị và `dport` ứng với cổng peer. Giữ biểu thức trong dấu nháy để shell không xử lý các ký tự như dấu ngoặc theo cách khác. [ss: filters](https://man7.org/linux/man-pages/man8/ss.8.html#EXPRESSION).

Không dùng `grep 443` làm cách chính để đếm socket cổng 443; chuỗi đó có thể xuất hiện trong địa chỉ, PID hoặc một cổng khác.

### 7.2. Tách IPv4/IPv6 khi đầu ra dễ nhầm

```bash
ss -4 -l -t -n -p
ss -6 -l -t -n -p
ss -4 -a -u -n -p
ss -6 -a -u -n -p
```

Nếu không thấy dòng trong một họ IP, báo đúng là chưa thấy theo bộ lọc đã chạy. Đừng kết luận transport khác hoặc namespace khác cũng không có socket.

### 7.3. Bỏ header chỉ khi cần đếm đúng phạm vi

Ví dụ đếm socket ESTAB có local port 18080:

```bash
ss -H -t -n state established 'sport = :18080' | wc -l
```

Đây là số dòng socket khớp snapshot, không phải số request, người dùng hay số giao dịch đã hoàn thành. Một kết nối có thể phục vụ nhiều request; một người dùng có thể mở nhiều kết nối.

Không dùng `-i` rồi đếm mọi dòng, vì thông tin chi tiết có thể xuống dòng. Không cộng các snapshot theo thời gian để tính số kết nối duy nhất nếu chưa định danh và xử lý vòng đời.

### 7.4. Phân biệt tùy chọn quan sát và tác động

Trong bài không dùng `ss -K`: đây là tùy chọn cố đóng socket, không phải một dạng “xem sâu”. Không cần đóng socket sản xuất để xác nhận trạng thái.

Những bộ lọc hẹp giúp quan sát ít dữ liệu hơn và tránh nhầm dịch vụ. Chúng không tự cấp quyền xem process của người khác hoặc mở rộng sang namespace khác.

## 8. TCP bắt tay và các trạng thái mở kết nối

Một mô hình thiết lập thông thường:

```text
Client                                        Server
CLOSED                                        LISTEN
   |                                             |
   | -------- SYN -----------------------------> |
SYN-SENT                                      SYN-RECV
   | <------- SYN + ACK ------------------------ |
   | -------- ACK -----------------------------> |
ESTABLISHED                                   ESTABLISHED
```

Sơ đồ giúp hiểu thứ tự khái niệm. Không phải mỗi trạng thái đều sẽ kịp xuất hiện trong một ảnh chụp `ss`, đặc biệt trên loopback có độ trễ rất thấp.

| Trạng thái hiển thị thường gặp | Cách đọc |
| --- | --- |
| `LISTEN` | Chờ yêu cầu kết nối |
| `SYN-SENT` | Phía local đang chờ hoàn tất việc thiết lập sau mở chủ động |
| `SYN-RECV` | Có yêu cầu đến, việc thiết lập chưa hoàn tất theo trạng thái local |
| `ESTAB` | Kết nối TCP đã thiết lập trong trạng thái kernel hiện quan sát |

Các trạng thái mô tả tiến trình của TCP, không phải trạng thái đăng nhập, TLS hay nghiệp vụ ứng dụng. [RFC 9293: state machine](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.3.2).

### 8.1. SYN-SENT kéo dài nói điều gì?

Nếu một socket ở SYN-SENT qua nhiều mẫu, có cơ sở nói kết nối transport chưa được thiết lập trong cửa sổ đó. Chưa đủ để kết luận nguyên nhân duy nhất là “server tắt”.

Các hướng cần đối chiếu gồm:

- Đúng đích và cổng ứng dụng định dùng chưa.
- Có route và neighbour phù hợp không.
- Gói yêu cầu hoặc phản hồi có bị chặn.
- Server có listener phù hợp.
- Đường về và các thiết bị trung gian.
- Timeout/cách chọn địa chỉ của ứng dụng.

Không tạo hàng loạt kết nối chưa hoàn tất để quan sát trạng thái này. Có thể dùng dữ liệu giả định và các kết nối được phép đã xảy ra.

### 8.2. SYN-RECV nhiều không tự xác định một cuộc tấn công

Có thể là tải kết nối, độ trễ, lỗi đường phản hồi hoặc các tình huống khác. Cần xu hướng, tỷ lệ, tài nguyên và dữ liệu liên quan trước khi quy nguyên nhân.

Không chỉnh backlog hay bật/tắt cơ chế kernel chỉ vì một snapshot có vài dòng SYN-RECV.

### 8.3. ESTAB có giới hạn gì?

ESTAB xác nhận giai đoạn thiết lập TCP theo trạng thái local, nhưng không đảm bảo:

- TLS đã xong.
- Xác thực thành công.
- Request đã được đọc.
- Dịch vụ đang khỏe.
- Peer chưa chết mà local đã biết ngay.

Một phiên không trao đổi dữ liệu có thể giữ ESTAB khi sự cố phía xa chưa được phát hiện. Cần timeout và health check ở lớp phù hợp, không dùng nhãn ESTAB làm một kiểm tra sức khỏe toàn diện.

## 9. TCP đóng kết nối, half-close và các trạng thái chờ

TCP là hai chiều. Một phía có thể kết thúc chiều gửi của mình bằng FIN trong khi vẫn nhận dữ liệu. Đây là cơ sở của half-close; việc đóng không phải luôn là một thao tác xảy ra đồng thời ở hai đầu.

Một luồng đóng thông thường được đơn giản hóa:

```text
Phía chủ động đóng                            Phía nhận FIN
ESTAB                                         ESTAB
  | ------ FIN -----------------------------> |
FIN-WAIT-1                                    CLOSE-WAIT
  | <----- ACK ------------------------------ |
FIN-WAIT-2                                      |
  | <----- FIN ------------------------------ | ứng dụng local đóng
  | ------ ACK -----------------------------> |
TIME-WAIT                                     CLOSED
  |
CLOSED sau giai đoạn chờ thích hợp
```

Có các nhánh và trường hợp khác, như FIN/ACK kết hợp hoặc đóng đồng thời. Không dùng sơ đồ để đòi mọi kết nối thật đi qua từng dòng theo đúng thứ tự snapshot.

### 9.1. Bảng trạng thái cần nhận ra

| Trạng thái | Góc nhìn local |
| --- | --- |
| `FIN-WAIT-1` | Local đã bắt đầu đóng chiều gửi, đang chờ các bước xác nhận/đóng tiếp |
| `FIN-WAIT-2` | FIN local đã được xác nhận, còn chờ FIN từ peer |
| `CLOSE-WAIT` | Local đã nhận FIN; ứng dụng local chưa hoàn tất đóng phần của mình |
| `LAST-ACK` | Sau đóng phía local, còn chờ xác nhận FIN |
| `CLOSING` | Một nhánh liên quan đóng đồng thời |
| `TIME-WAIT` | Giai đoạn giữ trạng thái phục vụ kết thúc TCP và xử lý segment cũ |
| `CLOSED` | Không có kết nối TCP đang hoạt động theo trạng thái đó; không nhất thiết còn một dòng để xem |

Để lọc:

```bash
ss -t -a -n -p state close-wait
ss -t -a -n -o state time-wait
```

Thông tin timer có thể hữu ích khi quan sát vòng đời. Không sửa timer toàn hệ thống để làm danh sách TIME-WAIT ngắn hơn trong bài.

### 9.2. CLOSE-WAIT thường hướng câu hỏi về ứng dụng local

Một CLOSE-WAIT ngắn có thể là phần bình thường của quá trình đóng. Nếu cùng nhóm socket tích lũy lâu, cần xem ứng dụng local có bị chậm, kẹt hoặc quên đóng descriptor.

Một snapshot có CLOSE-WAIT chưa chứng minh rò rỉ. Ghi xu hướng theo thời gian, PID/vòng đời, cổng và tác động. Đừng đổ toàn bộ trách nhiệm cho peer chỉ vì peer là phía gửi FIN trước.

### 9.3. TIME-WAIT không đồng nghĩa socket bị rò rỉ

TIME-WAIT là cơ chế bình thường của TCP. Dòng này thường không còn gắn với một descriptor ứng dụng theo cách đọc `-p`; không thấy PID không tự là lỗi quyền hoặc tiến trình bí ẩn.

Một lượng lớn TIME-WAIT có thể là dấu hiệu của tải kết nối ngắn cần đánh giá, nhưng không nên coi là mục tiêu phải xóa. Trước khi tuning, cần biết tốc độ tạo kết nối, pooling, giới hạn cổng và vấn đề thực tế.

Không quy cứng “TIME-WAIT luôn ở client”. Phía chủ động đóng thường đi vào trạng thái này trong luồng thông thường, và server cũng có thể là phía đó.

### 9.4. RST khác luồng đóng bằng FIN

Một reset kết thúc transport theo cách khác với đóng có trật tự bằng FIN. Socket có thể biến mất nhanh, ứng dụng báo reset hoặc lỗi liên quan.

Chưa đủ để nói reset do một lỗi cụ thể của code hoặc do firewall. Cần log, thời điểm, điểm phát và ngữ cảnh của giao tiếp. Bài không cần tạo reset cưỡng bức hoặc dùng lệnh kill socket để minh họa.

## 10. Đọc Recv-Q và Send-Q theo trạng thái

### 10.1. TCP ESTAB: đại lượng dữ liệu đang chờ

Với kết nối TCP đã thiết lập trong phạm vi thông thường:

- Recv-Q liên quan dữ liệu đã vào phía nhận local nhưng ứng dụng chưa đọc hết.
- Send-Q liên quan dữ liệu local còn chưa được phía TCP bên kia xác nhận, có thể gồm phần đang chờ truyền/đang trên đường.

Đơn vị được đọc theo byte ở loại trạng thái này, không phải số kết nối. Gần các bước đóng, còn có chi tiết sequence của TCP; tránh biến một giá trị nhỏ thành phép đo nghiệp vụ tuyệt đối.

Ví dụ giả định:

```text
State Recv-Q Send-Q Local Address:Port Peer Address:Port
ESTAB 8192   0      192.0.2.20:8080    198.51.100.30:52144
```

Có dữ liệu đang chờ ứng dụng local đọc tại snapshot. Nó có thể chỉ là một đợt ngắn. Nếu giá trị giữ cao hoặc tăng qua nhiều mẫu cùng với độ trễ, hướng kiểm tra ứng dụng đọc chậm có cơ sở hơn.

Send-Q tăng kéo dài có thể liên quan peer, đường truyền, kiểm soát luồng/tắc nghẽn hoặc tốc độ ghi của local. Không chọn ngay một nguyên nhân từ một cột.

### 10.2. TCP LISTEN: số kết nối trong hàng chờ accept

Với listener TCP trên Linux, Recv-Q phản ánh số kết nối đã hoàn tất thiết lập đang chờ được accept; Send-Q là giới hạn hàng chờ accept mà giao diện báo cáo. Không đọc thành byte hoặc thông lượng.

Ví dụ:

```text
State   Recv-Q Send-Q Local Address:Port Peer Address:Port
LISTEN  3      128    0.0.0.0:8080       0.0.0.0:*
```

Nhận định hẹp: có 3 kết nối chờ accept theo snapshot, giới hạn được báo là 128. Đây không phải 3 byte trên tổng buffer 128 byte.

Đừng đồng nhất hàng chờ accept với số SYN đang chờ bắt tay. Hai phần của quá trình nhận kết nối có ngữ nghĩa khác nhau. Trên Linux, việc triển khai listen/backlog và dữ liệu chẩn đoán tách các trường này. [listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html), [Linux 6.8: tcp_diag](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/ipv4/tcp_diag.c).

### 10.3. UDP: không lấy ý nghĩa LISTEN TCP áp sang

Các cột hàng đợi UDP có hạch toán riêng trong kernel; không coi chúng là backlog accept hoặc số datagram chưa được ứng dụng xác nhận.

Khi điều tra chi tiết bộ nhớ socket, có thể dùng `ss -u -a -n -m` và đối chiếu trường `skmem` theo phiên bản. Không suy số gói bằng cách chia một hàng đợi UDP cho kích thước payload giả định vì còn cách hạch toán/chi phí của kernel. [Linux 6.8: udp_diag](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/ipv4/udp_diag.c).

Bài cơ bản chỉ cần nhận ra không có một cách đọc Q duy nhất cho mọi transport và trạng thái.

## 11. UDP trong ss: UNCONN và ESTAB không phải bắt tay TCP

### 11.1. Một socket UDP bind để nhận datagram

Đầu ra giả định:

```text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port
UNCONN 0      0      127.0.0.1:18081    0.0.0.0:*
```

Đọc là socket UDP đang gắn local endpoint nhưng chưa được gắn với một peer cố định theo trạng thái này. `UNCONN` không có nghĩa socket hỏng; nó có thể là dạng hoạt động bình thường của một chương trình nhận datagram từ nhiều nguồn.

UDP không gọi `listen/accept` để thực hiện bắt tay kết nối như TCP. Tùy chọn `ss -lun` vẫn thường hữu ích để xem các UDP socket chờ nhận theo cách lọc của công cụ, nhưng ngữ nghĩa transport cần được giữ riêng.

Dùng:

```bash
ss -u -a -n -p
```

khi muốn tránh bỏ sót UDP socket đã gắn peer.

### 11.2. UDP connect gắn một peer ở phía local

Một chương trình UDP có thể gọi `connect` để đặt đích mặc định và giới hạn peer nhận theo API. Việc đó không trao đổi SYN/SYN-ACK/ACK như TCP. [connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html).

Ví dụ:

```text
State Recv-Q Send-Q Local Address:Port Peer Address:Port
ESTAB 0      0      127.0.0.1:53122    127.0.0.1:18081
```

Vì lệnh đang chọn UDP, ESTAB ở đây không được đọc thành “server đã xác nhận bắt tay” hoặc “datagram đã được giao”. Nó mô tả liên kết peer của socket theo cách Linux/công cụ hiển thị.

Một lệnh tạo UDP socket thành công có thể diễn ra dù phía đích chưa có ứng dụng nhận. Lỗi cũng có thể xuất hiện sau dưới dạng không đồng bộ; việc không thấy phản hồi chưa đủ phân biệt không có dịch vụ, chặn mạng hay ứng dụng không trả lời.

### 11.3. Gửi thành công không phải biên nhận UDP

Nếu thao tác gửi được local kernel chấp nhận, cần thêm bằng chứng phía nhận hoặc phản hồi hợp lệ để xác nhận dữ liệu đã đi tới ứng dụng.

Trong bài thực hành, việc văn bản hiện trên terminal nhận là bằng chứng mạnh hơn chỉ thấy socket client ESTAB. Nó vẫn chỉ xác nhận mẫu trao đổi local đó, không chứng minh UDP luôn không mất gói.

Một ứng dụng UDP không được thiết kế trả lời văn bản tùy ý có thể im lặng đúng thiết kế. Không dùng việc gửi một chuỗi ngẫu nhiên rồi không nhận được trả lời để kết luận cổng đóng.

### 11.4. Firewall có trạng thái không làm UDP thành TCP

Công cụ firewall/conntrack có thể theo dõi luồng UDP và dùng các trạng thái của riêng nó. Điều đó khác với state machine TCP và khác với trạng thái socket mà `ss` báo.

Giữ rõ nguồn dữ liệu trong báo cáo: “trạng thái socket UDP theo ss”, “bản ghi conntrack” hoặc “phản hồi ứng dụng”. Không trộn chúng thành một trạng thái kết nối duy nhất.

## 12. Xác định tiến trình sử dụng socket

### 12.1. Đọc process khi có quyền

```bash
ss -l -t -n -p
ss -u -a -n -p
```

Một trường mẫu:

```text
users:(("example-api",pid=5820,fd=7))
```

Đây là tiến trình/descriptor mà công cụ liên kết được với socket tại thời điểm đọc. Để đối chiếu PID đã xác định:

```text
ps -p PID_DA_XAC_DINH -o pid,ppid,user,lstart,comm
```

`PID_DA_XAC_DINH` là chỗ thay thế, không phải tham số để chép nguyên. Ghi thời điểm khởi chạy khi cần nối quan sát qua nhiều mẫu; PID có thể được tái sử dụng.

Không cần đọc toàn bộ command line hoặc biến môi trường để học socket; chúng có thể chứa thông tin không liên quan.

### 12.2. Không có Process không đồng nghĩa socket không thuộc ai

Các khả năng gồm:

- Thiếu quyền đọc thông tin tiến trình khác.
- Tiến trình vừa kết thúc hoặc descriptor thay đổi trong lúc thu dữ liệu.
- Trạng thái như TIME-WAIT không còn descriptor ứng dụng để liên kết theo cách đó.
- Khác biệt namespace, cách gắn `/proc` hoặc điều kiện hệ thống.

Nếu nhiệm vụ vận hành đã cho quyền đọc process toàn máy, có thể chạy lại cùng bộ lọc hẹp bằng `sudo`. Trong bài thực hành, các chương trình đều do tài khoản hiện tại tạo nên thường không cần quyền đó.

Ghi “không lấy được thông tin process” khi phù hợp; không điền PID 0 hoặc tự chọn tiến trình cùng tên làm chủ sở hữu.

### 12.3. Một listener có thể do systemd giữ

Với socket activation, systemd có thể tạo/giữ socket và khởi động dịch vụ khi có hoạt động. Cần xem cả unit `.socket`, không chỉ trạng thái `.service`. [systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html).

Một bước quan sát:

```bash
systemctl list-sockets --all --no-pager
```

Sau khi xác định đúng tên:

```text
systemctl status TEN_SOCKET.socket --no-pager
systemctl cat TEN_SOCKET.socket
```

Không dừng socket unit chỉ vì service đang inactive; đó có thể là thiết kế khởi động theo nhu cầu. Không bắt buộc mọi Ubuntu đều dùng socket activation cho cùng một dịch vụ.

### 12.4. Nhiều PID hoặc nhiều dòng cùng cổng cần được đọc đầy đủ

Có thể do tiến trình con giữ descriptor, nhiều socket với cơ chế chia sẻ phù hợp, IPv4/IPv6 riêng, bind trên địa chỉ khác nhau hoặc namespace khác.

Không kết luận “hai dịch vụ tranh cùng cổng” chỉ từ số cổng trùng. Cần so transport, family, địa chỉ local, namespace, tùy chọn chia sẻ và lỗi bind thực tế.

Lỗi `Address already in use` trong một lần tạo listener là dữ kiện cần giữ. Không dùng `killall` để giải quyết trước khi xác định socket đang thuộc công việc nào.

## 13. Phạm vi chẩn đoán: listener local không phải cổng được truy cập từ ngoài

Một thứ tự xác nhận theo lớp:

```text
Tiến trình / socket activation
             |
             v
Socket đúng transport, family và bind address?
             |
             v
Đúng namespace và đường công bố cổng?
             |
             v
Route / firewall / đường đi và đường về?
             |
             v
Thiết lập transport?
             |
             v
TLS / xác thực / yêu cầu ứng dụng?
             |
             v
Kết quả nghiệp vụ?
```

### 13.1. Một số kết luận phải giữ hẹp

| Quan sát | Kết luận được hỗ trợ | Phần chưa được xác nhận |
| --- | --- | --- |
| Có TCP LISTEN loopback | Có listener local ở endpoint đó | Truy cập qua IP card hoặc từ máy khác |
| Có wildcard TCP LISTEN | Socket nhận trên phạm vi wildcard theo family/chính sách | Firewall và Internet có tới được |
| Có TCP ESTAB | Transport ở trạng thái established trong snapshot | TLS, đăng nhập, nội dung ứng dụng |
| UDP client gắn peer | Có liên kết local tới đích mặc định | Datagram đã tới hoặc có phản hồi |
| Có văn bản nhận trong lab | Mẫu dữ liệu đó tới chương trình nhận local | Đường mạng ngoài và tải thật |
| Không có dòng theo bộ lọc | Chưa thấy socket khớp tại lúc/namespace đó | Mọi transport, family hoặc thời điểm khác |

Không đổi firewall chỉ để làm một listener loopback được truy cập từ ngoài. Nếu bind chỉ ở `127.0.0.1`, đó là một điều kiện khác với luật cho phép gói vào.

### 13.2. Refused và timeout không phải cùng tín hiệu

Một lỗi connect bị từ chối và một timeout phản ánh những kết quả khác nhau. Tuy vậy chỉ từ thông báo phía client vẫn cần đối chiếu để định danh nguyên nhân, nhất là có firewall, proxy hoặc thiết bị trung gian.

Khi không có listener đúng endpoint, từ chối là một khả năng trong trường hợp thông thường. Khi không nhận phản hồi đúng hạn, nhiều lớp có thể liên quan. [connect(2): errors](https://man7.org/linux/man-pages/man2/connect.2.html#ERRORS).

Không gọi timeout là “chắc chắn cổng đóng”. Không gọi refused là “chắc chắn dây mạng tốt và ứng dụng khỏe”.

### 13.3. Namespace và công bố cổng container

Một ứng dụng có thể listen `0.0.0.0:8080` trong container nhưng chưa được công bố ra host. Một đường NAT công bố cổng cũng không nhất thiết hiện thành một process listener TCP trên host theo cùng cách mọi triển khai.

Cần xem ở đúng lớp: namespace ứng dụng, cơ chế công bố cổng, firewall/NAT và đích client đang dùng. `ss` trong một namespace không tự hiển thị toàn bộ chính sách mạng của runtime container.

Nếu chỉ có quyền bên trong container, giới hạn kết luận ở đó. Không suy bind loopback container có thể được truy cập bằng loopback host.

## 14. Thực hành TCP loopback bằng netcat-openbsd

Phần này tạo socket và gửi văn bản nhỏ trên chính máy Ubuntu. Dùng ba terminal cùng tài khoản và cùng namespace: A là listener, B là client, C là quan sát. Không dùng dữ liệu nhạy cảm hoặc chuyển hướng tới tệp.

### 14.1. Chuẩn bị công cụ

```bash
command -v ss
command -v nc.openbsd
nc.openbsd -h
```

Ví dụ dùng biến thể `netcat-openbsd` có trên Ubuntu. Nếu chưa cài và bạn muốn làm bài thực hành:

```bash
sudo apt update
sudo apt install netcat-openbsd
```

Cài gói là thay đổi máy; phần đọc dữ liệu mẫu vẫn làm được khi không cài. Không dùng cú pháp của netcat khác mà chưa kiểm tra trợ giúp.

Tài liệu biến thể OpenBSD mô tả `-l` để nhận, `-u` cho UDP, `-N` đóng chiều gửi sau EOF của đầu vào. Timeout `-w` không phải lớp chặn thời gian cho listener `-l`, nên bài dùng lệnh `timeout` bên ngoài. [netcat-openbsd: nc(1)](https://manpages.debian.org/bookworm/netcat-openbsd/nc.1.en.html).

### 14.2. Kiểm tra cổng mẫu chưa thuộc công việc khác

Tại terminal C:

```bash
ss -4 -t -a -n 'sport = :18080'
ss -4 -u -a -n 'sport = :18081'
```

Nếu có socket local dùng các cổng mẫu, chọn hai cổng cao khác và thay nhất quán trong toàn bộ lệnh thực hành. Không dừng chủ sở hữu hiện có để lấy cổng.

Kiểm tra này không loại bỏ cuộc đua giữa lúc đọc và lúc bind hoặc mọi trạng thái đặc biệt. Nếu listener báo bận, dừng, ghi lỗi và chọn cổng khác; không coi lỗi bind là kết quả TCP/UDP đã chạy.

### 14.3. Tạo TCP listener chỉ trên loopback

Tại terminal A:

```bash
timeout 120s nc.openbsd -4 -n -k -l 127.0.0.1 18080
```

Giữ terminal A mở. `-k` cho chương trình tiếp tục chờ lượt kết nối sau theo cách của biến thể này; đây không phải máy chủ xử lý đồng thời hoặc máy chủ HTTP.

Tại terminal C:

```bash
date -Is
ss -4 -l -t -n -p 'sport = :18080'
```

Phải xác nhận local address là `127.0.0.1:18080`. Nếu không có dòng, kiểm tra thông báo ở A và thời gian 120 giây đã hết hay chưa. Không đổi sang wildcard để làm ví dụ chạy.

### 14.4. Tạo một client local

Tại terminal B:

```bash
timeout 90s nc.openbsd -4 -n -N 127.0.0.1 18080
```

Gõ một dòng ngắn và Enter:

```text
hello-tcp
```

Nếu kết nối và chương trình hoạt động như dự kiến, dòng sẽ xuất hiện ở A. Có thể gõ một dòng trả lời ở A để thấy luồng hai chiều. Không gõ lệnh shell với ý định phía kia thực thi; netcat trong bài chỉ chuyển văn bản.

Tại terminal C:

```bash
ss -4 -t -a -n -p '( sport = :18080 or dport = :18080 )'
```

Ghi hai endpoint của các dòng ESTAB. Cổng tạm của client sẽ do máy chọn; không cần khớp 52412 của dữ liệu mẫu.

Có thể vẫn thấy listener cùng socket kết nối tùy vòng xử lý của netcat và thời điểm lấy mẫu. Đọc trạng thái từng dòng thay vì chỉ đếm cổng 18080.

### 14.5. Quan sát đóng mà không ép đủ mọi trạng thái

Khi muốn kết thúc client, tại B có thể gửi EOF bằng Ctrl+D khi dòng nhập đã trống. Với `-N`, chương trình yêu cầu đóng chiều gửi sau EOF. Hành vi dừng cuối còn phụ thuộc trao đổi hai chiều và chương trình ở A.

Tại C đọc:

```bash
ss -4 -t -a -n -o '( sport = :18080 or dport = :18080 )'
```

Có thể thấy TIME-WAIT hoặc trạng thái đóng khác, hoặc đã bỏ lỡ vì chuyển quá nhanh. Không quan sát được CLOSE-WAIT không có nghĩa mô hình đóng TCP sai.

Nếu chương trình còn chờ, dùng Ctrl+C tại đúng terminal thử. Timeout ngoài cũng giới hạn tuổi thọ. Việc Ctrl+C/timeout có thể làm cách đóng khác với một phiên FIN thông thường; ghi thao tác đã làm thay vì gán mọi kết quả cho một luồng chuẩn.

Không tăng số client hoặc làm peer im lặng kéo dài chỉ để bắt một trạng thái khó chụp.

## 15. Thực hành UDP loopback và so ý nghĩa trạng thái

### 15.1. Khởi động một đầu nhận

Sau khi kết thúc pha TCP hoặc giữ rõ các endpoint riêng, tại terminal A:

```bash
timeout 120s nc.openbsd -4 -n -u -l 127.0.0.1 18081
```

Tại C:

```bash
ss -4 -u -a -n -p 'sport = :18081'
```

Trước dữ liệu đầu tiên có thể thấy UDP socket UNCONN. Không chờ LISTEN của TCP để công nhận socket UDP đã bind.

### 15.2. Tạo client và gửi một dòng nhỏ

Tại terminal B:

```bash
timeout 90s nc.openbsd -4 -n -u 127.0.0.1 18081
```

Gõ:

```text
hello-udp
```

rồi Enter. Ghi xem dòng có hiện ở A hay không.

Tại C:

```bash
ss -4 -u -a -n -p '( sport = :18081 or dport = :18081 )'
```

Client có thể hiện ESTAB vì socket đã gắn peer. Đầu nhận của netcat cũng có thể gắn với peer đầu tiên theo cách biến thể hoạt động; hãy ghi trạng thái thực tế.

Nếu muốn hiểu vì sao listener UDP đổi trạng thái sau datagram, đối chiếu tùy chọn và hành vi chương trình. Không viết “UDP vừa bắt tay thành công” từ thay đổi đó.

### 15.3. Những gì pha này xác nhận

Nếu văn bản xuất hiện ở A:

- Có socket nhận loopback phù hợp trong cửa sổ đó.
- Mẫu dữ liệu đã đến chương trình nhận local.
- Trạng thái UDP trong ss không cần mô hình SYN/FIN của TCP để giải thích.

Pha này chưa đo tỷ lệ mất datagram, thông lượng, giới hạn kích thước, đường mạng ngoài hay độ tin cậy ứng dụng. Một dòng gõ Enter cũng không phải công cụ xác minh ranh giới datagram của mọi giao thức.

Không dùng `nc -u -z` hoặc thông báo kiểu “succeeded” của một phép thử UDP đơn giản làm bằng chứng server đang nhận và xử lý. Phản hồi hợp lệ của ứng dụng hoặc quan sát phía nhận có giá trị hơn.

### 15.4. Kết thúc và kiểm tra lại

Dùng Ctrl+C tại các terminal netcat của chính bài hoặc chờ timeout, rồi ở C:

```bash
ss -4 -l -t -n 'sport = :18080'
ss -4 -u -a -n 'sport = :18081'
ss -4 -t -a -n -o '( sport = :18080 or dport = :18080 )'
```

Listener và UDP socket thử nên không còn sau khi chương trình kết thúc. Các trạng thái TCP như TIME-WAIT có thể còn trong một giai đoạn bình thường.

Không dùng killall, không đóng socket bằng `ss -K`, không xóa TIME-WAIT và không đổi sysctl. Nếu vẫn có socket có process, xác định đúng PID/terminal trước; không suy mọi dòng còn lại đều do chương trình thử cũ.

## 16. Mở thêm chi tiết TCP khi có câu hỏi cụ thể

Với một nhóm socket đã được xác định:

```bash
ss -t -n -i -o '( sport = :18080 or dport = :18080 )'
```

Các phiên bản có thể hiển thị những trường như RTT, retransmission timer, congestion window hoặc lượng byte được xác nhận. Mỗi trường có đơn vị và ngữ nghĩa riêng; không cộng chúng thành một “điểm chất lượng kết nối”.

Ví dụ hai cách tránh đọc sai:

- RTT là góc nhìn transport của kết nối, không phải thời gian xử lý toàn bộ request.
- Byte đã được ACK không phải số byte nghiệp vụ đã được lưu bền vững.
- Timer retransmission đang tồn tại không có nghĩa mọi dữ liệu đều mất.
- Một bộ đếm tích lũy cao cần gắn với vòng đời và mức tăng trong cửa sổ đo.

Tài liệu `ss` mô tả các trường chi tiết và timer. Không phải trường nào cũng hiện trên mọi socket/kernel. [ss: TCP info](https://man7.org/linux/man-pages/man8/ss.8.html#OPTIONS).

Nếu không cần câu hỏi về retransmission hoặc lưu lượng chờ, danh sách endpoint/trạng thái có thể đã đủ cho bước nhận diện. Không thu mọi tùy chọn chỉ vì công cụ hỗ trợ.

### 16.1. Lấy vài mẫu có giới hạn

Ví dụ chỉ theo dõi cổng TCP thử:

```bash
for sample_no in 1 2 3 4 5; do
    date -Is
    ss -t -a -n -p '( sport = :18080 or dport = :18080 )'
    if [ "$sample_no" -lt 5 ]; then
        sleep 1
    fi
done
```

Năm snapshot không phải ghi lại mọi chuyển trạng thái. Một socket có thể hình thành và đóng giữa hai mẫu. Nếu số dòng thay đổi, chưa biết đó là cùng các socket đi qua trạng thái mới hay các socket khác, trừ khi có endpoint/vòng đời đủ để đối chiếu.

Không lấy số socket ESTAB ở năm mẫu rồi cộng để tính tổng người dùng duy nhất. Cùng một socket có thể xuất hiện ở cả năm mẫu.

### 16.2. Không biến quan sát thành tuning sớm

Các bước trong bài chưa yêu cầu:

- Tăng buffer toàn hệ thống.
- Đổi backlog để làm hết hàng chờ.
- Giảm thời gian TIME-WAIT.
- Bật cơ chế reuse theo một hướng dẫn không rõ phiên bản.
- Restart dịch vụ chỉ để làm danh sách trạng thái gọn hơn.

Nếu một hàng đợi tăng kéo dài và ảnh hưởng ứng dụng, cần hiểu tốc độ xử lý, resource limit và điều kiện mạng trước khi chọn thay đổi. Giữ dữ liệu nền để biết thay đổi sau này có giúp đúng mục tiêu hay không.

## 17. Quy trình chẩn đoán từ một phản ánh cụ thể

Giả sử người dùng nói “không vào được dịch vụ”. Chuyển câu này thành những dữ kiện cần xác minh.

### Bước 1 — Xác định câu hỏi kết nối

Ghi:

```text
Client ở đâu:
Đích IP hoặc tên đang dùng:
Transport TCP/UDP:
Cổng:
IPv4/IPv6:
Thời điểm và triệu chứng:
Host/VM/container/namespace đang quan sát:
```

Nếu người dùng chỉ đưa tên miền, địa chỉ được chọn bởi ứng dụng là câu hỏi phải xác định trước khi so với socket. Tên có thể có nhiều địa chỉ và hai họ IP.

Không gán mặc định “HTTPS là TCP 443” nếu dịch vụ đang dùng một transport hoặc cổng khác theo cấu hình thực tế.

### Bước 2 — Xem listener/bind của đúng transport

```text
ss -l -t -n -p 'sport = :CONG_DA_XAC_DINH'
ss -u -a -n -p 'sport = :CONG_DA_XAC_DINH'
```

Các token viết hoa là chỗ thay thế. Chọn lệnh phù hợp; không báo TCP listener từ danh sách UDP hoặc ngược lại.

Nếu không thấy socket, kiểm tra thời điểm, family, namespace và socket activation. Chưa cần sửa firewall nếu dịch vụ chưa bind endpoint đúng.

### Bước 3 — Đối chiếu tiến trình hoặc unit

Nếu đọc được PID, kiểm tra tiến trình và vòng đời. Với dịch vụ systemd, xem đúng unit và journal trong cửa sổ lỗi:

```text
systemctl status TEN_DICH_VU.service --no-pager
journalctl -u TEN_DICH_VU.service --since THOI_DIEM --no-pager
```

Chỉ dùng tên/thời điểm đã xác định; không thu toàn bộ journal hệ thống khi một bộ lọc hẹp đủ trả lời.

Nếu là socket activation, xem cả `.socket`. Không suy service inactive nghĩa là không ai giữ cổng.

### Bước 4 — Quan sát kết nối của chính lần thử được phép

Với TCP, lọc socket theo cổng local/peer và trạng thái. Xem client có đang SYN-SENT, đã ESTAB hay đang đóng. Giữ góc nhìn local ở từng máy.

Với UDP, cần bằng chứng gửi/nhận hoặc phản hồi ứng dụng; nhãn socket đơn lẻ không tạo biên nhận.

Một phép thử trong lab chỉ cần một client và một dòng văn bản. Khi vận hành, chỉ tạo kết nối tới endpoint đã được phép kiểm tra; bài không yêu cầu quét nhiều cổng hoặc nhiều host.

### Bước 5 — Tách transport khỏi ứng dụng

Nếu TCP ESTAB nhưng yêu cầu vẫn lỗi, xem TLS, xác thực, định dạng, thời hạn và tài nguyên ứng dụng. Nếu listener chỉ bind loopback, xem kiến trúc có proxy local đứng trước hay không trước khi thay bind.

Nếu có proxy, một kết nối tới proxy không chứng minh đường proxy → backend đã hoạt động. Cần xem endpoint ở từng chặng, không gộp thành một socket xuyên mọi lớp.

### Bước 6 — Viết quan sát, giả thuyết và dữ liệu còn thiếu

Ví dụ:

> Tại thời điểm đo trong namespace host, có TCP listener 127.0.0.1:8080 do tiến trình X giữ. Chưa thấy listener IPv4 trên địa chỉ card tại cổng đó. Client bên ngoài đang dùng IP card, nên bind hiện tại là đầu mối cần đối chiếu với cấu hình proxy. Chưa kiểm tra kiến trúc công bố dịch vụ hoặc firewall; chưa thay đổi cấu hình.

Cách viết này hữu ích hơn “cổng 8080 đóng” vì giữ được địa chỉ, transport và phạm vi.

## 18. Bốn bộ dữ liệu độc lập để luyện nhận định

### Bộ A — Listener loopback và client từ xa

```text
TCP LISTEN 127.0.0.1:8080
Process: example-api
Client từ xa dùng địa chỉ IPv4 của card host, cổng 8080
Chưa có dữ kiện proxy hay chuyển tiếp cổng
```

Có listener local, nhưng endpoint không trùng đích mà client từ xa đang dùng. Chưa có bằng chứng trực tiếp về listener trên IP card.

Bước tiếp theo là xác nhận thiết kế: dịch vụ có chủ ý chỉ phục vụ proxy local không? Không tự sửa thành `0.0.0.0` vì có thể mở rộng phạm vi ngoài ý định.

### Bộ B — ESTAB nhưng Recv-Q tăng kéo dài

```text
Cùng một endpoint TCP và cùng vòng đời tiến trình
Recv-Q qua ba mẫu: 4096 -> 16384 -> 32768 byte
Send-Q: 0
Độ trễ xử lý request tăng
```

Dữ liệu phù hợp với việc ứng dụng local chưa đọc kịp phần nhận trong cửa sổ. Cần xem tài nguyên, luồng xử lý và log của ứng dụng; một phía gửi nhanh cũng là bối cảnh cần biết.

Chưa đủ để nói dây mạng chậm hoặc mất gói. Đây là dữ liệu phía nhận local, không phải phép đo băng thông đường truyền.

### Bộ C — CLOSE-WAIT còn nhiều trong cùng ứng dụng

```text
Một nhóm endpoint của cùng dịch vụ
Số dòng CLOSE-WAIT tăng qua nhiều cửa sổ
Tiến trình giữ nguyên thời điểm khởi chạy
Descriptor và thời gian phản hồi có xu hướng xấu đi
```

Có lý do điều tra việc đóng socket trong ứng dụng local hoặc sự chậm/kẹt của nó. Cần đối chiếu số liệu descriptor và vòng đời; không chỉ xóa socket để che hiện tượng.

Không gọi đây là một kết luận chắc chắn về rò rỉ code chỉ từ tên trạng thái. Cần bằng chứng ứng dụng trước khi sửa.

### Bộ D — UDP ESTAB nhưng không có phản hồi

```text
UDP socket local gắn peer 198.51.100.30:9999
ss hiển thị ESTAB
Ứng dụng chưa nhận datagram trả lời
Chưa có log phía server
```

Chỉ xác nhận trạng thái socket local gắn peer. Chưa biết phía server có nhận, có được thiết kế trả lời, có loại bỏ payload hoặc có lỗi trên đường.

Không báo “kết nối UDP đã bắt tay thành công nên server lỗi”. Ghi rõ dữ liệu còn thiếu và chọn phép kiểm tra phản hồi hợp lệ nếu được phép.

## 19. Bảng sửa những phát biểu dễ sai

| Phát biểu quá rộng | Cách hiểu cần dùng |
| --- | --- |
| “Có tiến trình nên có cổng” | Phải xem socket và bind thực tế |
| “Cổng 443 là HTTPS đã xác minh” | Số cổng là quy ước; cần transport và hành vi ứng dụng |
| “TCP mỗi write ứng với một read” | TCP là byte stream, không giữ ranh giới write |
| “TCP ACK nghĩa là giao dịch đã hoàn tất” | ACK thuộc transport, chưa thay cho kết quả nghiệp vụ |
| “UDP không có kết nối nên không thể hiện ESTAB” | Linux có thể hiển thị trạng thái gắn peer của UDP socket |
| “UDP ESTAB nghĩa là bắt tay thành công” | UDP connect không thực hiện handshake TCP |
| “LISTEN nghĩa là Internet tới được” | Cần bind, namespace, route, firewall và đường công bố |
| “0.0.0.0 là địa chỉ client nên truy cập” | Đó là wildcard bind; dùng đích cụ thể phù hợp |
| “IPv6 wildcard chắc chắn nhận IPv4” | Cần xét socket option/cấu hình và hành vi |
| “Recv-Q/Send-Q luôn là byte” | TCP LISTEN dùng số kết nối/hàng chờ accept theo giao diện |
| “CLOSE-WAIT do peer chưa chịu đóng” | Local đã nhận FIN, cần xem phần đóng của ứng dụng local |
| “TIME-WAIT là rò rỉ cần xóa” | Đây là trạng thái TCP bình thường, đánh giá theo vấn đề thực |
| “Không có PID nghĩa là socket không thuộc tiến trình” | Xét quyền, snapshot và trạng thái như TIME-WAIT |
| “Hai dòng ESTAB loopback là hai kết nối” | Có thể là hai socket của cùng một kết nối local |
| “SYN-SENT nghĩa là chắc chắn server tắt” | Có nhiều lớp có thể ngăn thiết lập |
| “Cổng bận thì killall chương trình cùng tên” | Xác định đúng endpoint, PID và quyền sở hữu trước |

## 20. Bài tập thực hành chỉ đọc

Nếu không tạo lab, vẫn có thể hoàn thành phần này bằng socket của tài khoản đang dùng hoặc dữ liệu mẫu, giữ rõ nguồn dữ liệu.

### Bài 1 — Kiểm kê listener

1. Ghi thời gian, phiên bản và namespace.
2. Lấy TCP listener IPv4/IPv6 riêng.
3. Lấy UDP socket theo bộ lọc phù hợp.
4. Chọn tối đa ba endpoint để mô tả transport, family và bind.
5. Nêu phần chưa thể kết luận về truy cập từ xa.

Sản phẩm: bảng ngắn, không cần tìm đủ mọi loại socket trên máy.

### Bài 2 — Nhìn hai đầu của một kết nối

Dùng một cặp endpoint giả định hoặc lab TCP loopback.

1. Ghi local/peer của từng socket.
2. Chỉ ra cổng dịch vụ và cổng client.
3. Giải thích vì sao có hai dòng trong namespace local.
4. Viết bộ lọc chỉ lấy phía server theo local port.
5. Viết bộ lọc lấy cả hai phía theo local hoặc peer port.

Sản phẩm: không nhầm số socket với số kết nối người dùng.

### Bài 3 — Đọc trạng thái mà không quy nguyên nhân sớm

Chọn một trạng thái trong SYN-SENT, CLOSE-WAIT, TIME-WAIT.

1. Mô tả góc nhìn local.
2. Nêu một tình huống bình thường hoặc một dữ kiện cần bổ sung.
3. Nêu một kết luận chưa được hỗ trợ.
4. Chọn cách lấy thêm mẫu hữu hạn.
5. Không thay sysctl hoặc đóng socket để làm dữ liệu biến mất.

### Bài 4 — So ý nghĩa hàng đợi

Phân tích ba dòng mẫu:

```text
TCP LISTEN Recv-Q=4    Send-Q=128
TCP ESTAB  Recv-Q=8192 Send-Q=0
UDP UNCONN Recv-Q=0   Send-Q=0
```

Với từng dòng, viết một câu đúng về phạm vi. Không gán cùng đơn vị byte cho cả ba và không kết luận UDP chắc chắn nhận được mọi datagram từ hai số 0.

## 21. Câu hỏi tự kiểm tra

1. Vì sao TCP 443 và UDP 443 không phải cùng một endpoint transport?
2. Vì sao cổng không thể được dùng thay cho PID?
3. Hai lần write “ABC” và “DEF” có bắt buộc tạo hai lần read tương ứng ở TCP không?
4. TCP ACK có xác nhận ứng dụng đã lưu bền vững dữ liệu không?
5. Một TCP listener có thể phục vụ nhiều kết nối cùng local port như thế nào?
6. `127.0.0.1:18080` khác `0.0.0.0:18080` ở phạm vi bind ra sao?
7. Một dòng `[::]:8080` có đủ để kết luận hỗ trợ IPv4 không?
8. Trong socket client có local 52412 và peer 443, cần dùng sport hay dport để lọc cổng dịch vụ phía xa?
9. Vì sao ss không có tùy chọn -l có thể bỏ listener?
10. `SYN-SENT` qua nhiều mẫu xác nhận điều gì và chưa xác nhận điều gì?
11. `ESTAB` có chứng minh TLS hoặc đăng nhập đã hoàn thành không?
12. `CLOSE-WAIT` hướng câu hỏi về phần đóng nào?
13. Vì sao TIME-WAIT không cần bị xóa chỉ để làm danh sách gọn?
14. Với TCP LISTEN Recv-Q=3 Send-Q=128, nên đọc đơn vị và hàng chờ thế nào?
15. Với TCP ESTAB Recv-Q tăng, hướng kiểm tra nào hợp lý mà chưa đủ kết luận nguyên nhân?
16. UDP UNCONN có phải socket hỏng không?
17. UDP ESTAB có nghĩa server đã trả lời một handshake không?
18. Tại sao không thấy process trong ss -p chưa đủ để điền PID 0?
19. Tại sao service inactive nhưng có listener do systemd giữ có thể là thiết kế đúng?
20. Tại sao không được chia mọi số dòng ESTAB cho hai để tính kết nối?
21. Nếu lab kết thúc mà TIME-WAIT còn lại, có cần kill process không?
22. Một listener trong container chưa công bố cổng có được suy là truy cập được từ host không?
23. Dữ liệu nào cần ghi để phân biệt không có listener, timeout transport và lỗi ứng dụng?
24. Khi không kịp thấy SYN-RECV trên loopback, bài thực hành có thất bại về mô hình TCP không?

## 22. Gợi ý tự đối chiếu

1. Transport là một phần định danh; hai socket không dùng chung ngữ nghĩa chỉ vì trùng số cổng.
2. PID thuộc tiến trình, cổng thuộc socket; quan hệ có thể nhiều-nhiều qua tham chiếu/chia sẻ.
3. Không. TCP không giữ ranh giới write; ứng dụng phải xác định framing.
4. Không. Cần phản hồi/log hoặc cơ chế xác nhận nghiệp vụ.
5. Listener chờ accept; socket kết nối phân biệt bằng các endpoint đầy đủ.
6. Một bên bind loopback cụ thể, bên kia wildcard IPv4 local; cả hai vẫn cần đúng namespace/chính sách để diễn giải.
7. Chưa. Cần xét IPV6_V6ONLY/cấu hình socket và phép kiểm tra được phép.
8. Dport đối với cổng peer trong snapshot đó.
9. Listener bị bỏ khỏi phạm vi mặc định của cách gọi thông thường; cần chọn rõ.
10. Việc thiết lập chưa hoàn tất trong cửa sổ; chưa định danh được server tắt, firewall, đường đi hay đường về.
11. Không. Đó là trạng thái transport local.
12. Local đã nhận FIN; ứng dụng local còn cần hoàn tất đóng. Nếu tích lũy lâu, điều tra phía local.
13. Nó phục vụ vòng đời đóng TCP; chỉ đánh giá tuning khi có vấn đề được đo.
14. Số kết nối chờ accept và giới hạn hàng chờ được báo; không phải byte và không thay cho SYN backlog.
15. Xem ứng dụng local đọc chậm, tài nguyên và tải; một snapshot chưa chứng minh lỗi code hay mạng.
16. Không. Có thể là UDP socket bind bình thường, chưa gắn peer.
17. Không. Đó có thể chỉ là liên kết peer local của UDP socket.
18. Có thể thiếu quyền, có cuộc đua snapshot hoặc trạng thái không còn descriptor ứng dụng.
19. Socket activation có thể giữ socket và khởi động service theo hoạt động; xem cả .socket unit.
20. Hai phía chỉ cùng được thấy khi điều kiện quan sát phù hợp, như lab loopback; máy thật thường chỉ thấy đầu local của các kết nối khác nhau.
21. Không. Tiến trình thử có thể đã đóng, kernel còn giữ trạng thái TCP bình thường.
22. Chưa. Cần xem namespace và cơ chế công bố/NAT/proxy.
23. Đích, transport, family, bind, namespace, thời gian, trạng thái socket, lỗi cụ thể và dữ liệu ứng dụng liên quan.
24. Không. Trạng thái ngắn có thể bị bỏ lỡ giữa các snapshot; không cần tạo tải bất thường để chụp đủ.

## 23. Mẫu báo cáo và tiêu chí hoàn thành

```text
Thời điểm / máy / namespace:
Phiên bản công cụ và quyền quan sát:

Câu hỏi:
- Client:
- Đích, transport, cổng, family:
- Triệu chứng và thời gian:

Socket:
- Bộ lọc ss đã dùng:
- Local endpoint:
- Peer endpoint nếu có:
- Trạng thái:
- Recv-Q / Send-Q và ngữ nghĩa tương ứng:
- Process/PID/fd nếu đọc được:
- Socket activation nếu liên quan:

Chuỗi quan sát:
- Các mẫu cùng vòng đời:
- Dữ liệu đã trao đổi được hoặc lỗi cụ thể:
- Hành vi đóng và thao tác đã thực hiện:

Nhận định:
- Điều đã xác nhận ở transport:
- Điều đã xác nhận ở ứng dụng:
- Điều chưa thể kết luận:
- Bước tiếp theo có lý do:

Kết thúc lab nếu có:
- Chương trình thử đã dừng:
- Không còn listener/UDP socket thử:
- TIME-WAIT còn lại nếu quan sát:
```

Bạn hoàn thành bài khi đọc được endpoint từ góc nhìn local, phân biệt listener với socket đã kết nối, giải thích TCP/UDP state đúng ngữ cảnh và chọn bộ lọc `ss` đủ hẹp. Kỹ năng quan trọng nhất là giữ ranh giới giữa bằng chứng transport và kết quả ứng dụng.

## 24. Tài liệu tra cứu

- [ss(8)](https://man7.org/linux/man-pages/man8/ss.8.html): chọn transport, trạng thái, process, timer và bộ lọc.
- [socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html): giao diện socket của Linux.
- [tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP trên Linux.
- [udp(7)](https://man7.org/linux/man-pages/man7/udp.7.html): datagram và UDP socket.
- [RFC 9293](https://www.rfc-editor.org/rfc/rfc9293.html): đặc tả TCP và state machine.
- [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html): UDP cơ bản.
- [connect(2)](https://man7.org/linux/man-pages/man2/connect.2.html), [bind(2)](https://man7.org/linux/man-pages/man2/bind.2.html) và [listen(2)](https://man7.org/linux/man-pages/man2/listen.2.html): ngữ nghĩa API cần để hiểu trạng thái.
- [ipv6(7)](https://man7.org/linux/man-pages/man7/ipv6.7.html): family IPv6 và tương tác IPv4.
- [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html): socket giao tiếp local.
- [systemd.socket](https://www.freedesktop.org/software/systemd/man/latest/systemd.socket.html): socket activation.
- [netcat-openbsd: nc(1)](https://manpages.debian.org/bookworm/netcat-openbsd/nc.1.en.html): biến thể netcat dùng trong ví dụ.
- [Linux 6.8 tcp_diag](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/ipv4/tcp_diag.c) và [udp_diag](https://raw.githubusercontent.com/torvalds/linux/v6.8/net/ipv4/udp_diag.c): đối chiếu trường chẩn đoán hàng đợi.

Định dạng và trường có thể khác theo kernel/iproute2 hoặc biến thể netcat. Dùng man page và trợ giúp trên Ubuntu đang học để đối chiếu; giữ dữ liệu thực tế, không sửa đầu ra cho giống bảng mẫu.
