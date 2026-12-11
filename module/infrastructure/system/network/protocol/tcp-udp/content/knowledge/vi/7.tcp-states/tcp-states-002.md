# CLOSED và LISTEN

TCP dùng một máy trạng thái để quản lý vòng đời của kết nối. Hai trạng thái **CLOSED** và **LISTEN** nằm ở phần đầu của vòng đời đó: CLOSED biểu thị chưa có kết nối TCP đang hoạt động trong TCP control block; LISTEN biểu thị một socket máy chủ đang chờ yêu cầu kết nối đến. Hiểu đúng hai trạng thái này giúp phân biệt một cổng chưa có dịch vụ lắng nghe với một dịch vụ đã sẵn sàng nhận kết nối.

Trong ứng dụng TCP, trạng thái giao thức có liên hệ với các lời gọi socket như `socket()`, `bind()`, `listen()` và `accept()`, nhưng không nên coi chúng là cùng một khái niệm. Một tiến trình có thể đã tạo socket descriptor nhưng chưa bind hoặc listen; khi đó chưa có socket ở trạng thái LISTEN. Ngược lại, một socket đang LISTEN có thể tiếp tục chờ kết nối trong khi các socket riêng biệt đã được tạo ra để phục vụ những client đã kết nối.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa CLOSED và LISTEN trong TCP state machine.
- Phân biệt socket descriptor, socket đang bind và TCP endpoint đang LISTEN.
- Mô tả passive open và vai trò của `bind()`, `listen()`, `accept()`.
- Giải thích server xử lý SYN đến và chuyển sang SYN-RECEIVED như thế nào.
- Phân biệt socket lắng nghe với socket kết nối đã được accept.
- Kiểm tra trạng thái LISTEN và khoanh vùng lỗi “connection refused” hoặc timeout.

## 1. TCP state machine nhìn từ CLOSED và LISTEN

### 1.1. CLOSED là trạng thái không có kết nối TCP

**CLOSED** là trạng thái không có TCP connection control block (TCB) đang quản lý một kết nối. Nó là trạng thái ban đầu và cũng là điểm kết thúc của vòng đời kết nối trong mô hình TCP. Ở trạng thái này, TCP chưa duy trì sequence number, cửa sổ, trạng thái retransmission hay thông tin peer cho một kết nối cụ thể.

CLOSED không có nghĩa máy tính đã tắt mạng hoặc tiến trình máy chủ không tồn tại. Máy có thể có giao diện mạng hoạt động và ứng dụng có thể đang chạy. Chỉ có nghĩa là chưa có TCP connection tương ứng được thiết lập hoặc duy trì trong trạng thái đó.

Ví dụ:

- Một máy chưa có ứng dụng nào bind cổng TCP 8080 và listen trên cổng đó.
- Một client chưa gọi `connect()` đến server.
- Một kết nối TCP đã kết thúc hoàn toàn và TCB đã được giải phóng.

Các tình huống này đều có thể tương ứng với CLOSED đối với một endpoint/connection cụ thể. Một máy chủ vẫn có thể đồng thời có hàng trăm kết nối ESTABLISHED và một socket khác ở LISTEN; không có một trạng thái duy nhất đại diện cho toàn bộ máy.

### 1.2. LISTEN là trạng thái chờ kết nối đến

**LISTEN** là trạng thái TCP của endpoint đang chờ một yêu cầu kết nối từ peer. Đây là trạng thái điển hình của socket máy chủ sau khi ứng dụng thực hiện passive open.

Trong LISTEN, server đã xác định địa chỉ/cổng cục bộ mà nó muốn phục vụ. Địa chỉ có thể là một IP cụ thể hoặc wildcard, chẳng hạn `0.0.0.0` cho IPv4 hoặc `::` cho IPv6 tùy cấu hình. Socket lắng nghe chưa gắn với một client cụ thể; nó có thể tiếp nhận yêu cầu từ nhiều địa chỉ nguồn khác nhau nếu chính sách định tuyến và firewall cho phép.

Khi TCP nhận một segment SYN phù hợp với listener, nó tạo trạng thái cho kết nối mới và chuyển connection đó sang **SYN-RECEIVED** trong quá trình bắt tay. Socket lắng nghe thường vẫn ở LISTEN để nhận các kết nối tiếp theo.

### 1.3. CLOSED và LISTEN trong sơ đồ khái quát

```text
                         Ứng dụng server
                         socket()
                            |
                            v
                         CLOSED
                            |
                    bind() + listen()
                            |
                            v
                         LISTEN
                            |
                      nhận SYN phù hợp
                            |
                            v
                       SYN-RECEIVED
                            |
                       nhận ACK cuối
                            |
                            v
                        ESTABLISHED
```

Sơ đồ mô tả đường đi cơ bản của một kết nối được mở thụ động. Trong thực tế, `socket()` chỉ tạo endpoint ở API hệ điều hành; `bind()` gắn địa chỉ cục bộ; `listen()` yêu cầu hệ điều hành đưa socket TCP vào chế độ chờ kết nối. Mỗi SYN đến tạo một tiến trình trạng thái kết nối riêng, còn listener tiếp tục chờ.

Client chủ động mở kết nối theo đường đi khác: từ CLOSED gọi `connect()`, TCP gửi SYN và đi vào **SYN-SENT**. Vì vậy, CLOSED không chỉ dành cho server và LISTEN không phải trạng thái mà client cần đi qua khi kết nối đến server.

## 2. Từ socket API đến trạng thái LISTEN

### 2.1. Tạo socket bằng `socket()`

Ứng dụng thường bắt đầu bằng việc yêu cầu hệ điều hành tạo socket TCP:

```c
int fd = socket(AF_INET, SOCK_STREAM, 0);
```

Trong ví dụ:

- `AF_INET` chọn họ địa chỉ IPv4.
- `SOCK_STREAM` yêu cầu kiểu socket luồng, thường được dùng với TCP.
- Giá trị `0` yêu cầu hệ điều hành chọn giao thức mặc định phù hợp với họ địa chỉ và kiểu socket.

Lệnh này tạo một descriptor để ứng dụng thao tác với socket. Nó chưa tự động làm cho cổng nào đó có thể nhận kết nối từ mạng. Socket chưa nhất thiết có địa chỉ/cổng cục bộ cụ thể, và chưa ở trạng thái LISTEN.

### 2.2. Gắn địa chỉ bằng `bind()`

Server thường gọi `bind()` để gắn socket với địa chỉ IP và cổng cục bộ:

```c
struct sockaddr_in addr = {0};
addr.sin_family = AF_INET;
addr.sin_port = htons(8080);
addr.sin_addr.s_addr = htonl(INADDR_ANY);

if (bind(fd, (struct sockaddr *)&addr, sizeof(addr)) < 0) {
    /* xử lý lỗi */
}
```

`INADDR_ANY` tương ứng địa chỉ wildcard IPv4 `0.0.0.0`. Nó yêu cầu socket nhận kết nối qua các địa chỉ IPv4 cục bộ phù hợp, tùy cấu hình hệ điều hành. Nếu bind vào một địa chỉ cụ thể, ví dụ `192.168.10.20`, socket sẽ gắn với địa chỉ đó.

`bind()` có thể thất bại nếu cổng đang được một socket khác chiếm theo quy tắc xung đột của hệ điều hành, địa chỉ IP không được gán cho máy, hoặc tiến trình không có quyền cần thiết. Bind thành công vẫn chưa có nghĩa socket đã bắt đầu chờ kết nối.

### 2.3. Bắt đầu chờ bằng `listen()`

Sau khi bind, server gọi:

```c
if (listen(fd, 128) < 0) {
    /* xử lý lỗi */
}
```

Lời gọi `listen()` chuyển socket kiểu stream phù hợp sang chế độ thụ động, để TCP nhận yêu cầu kết nối đến. Khi thao tác thành công, socket xuất hiện ở trạng thái LISTEN trong công cụ quan sát hệ điều hành.

Tham số `128` là backlog được ứng dụng yêu cầu. Đây là gợi ý về số kết nối đang chờ ứng dụng chấp nhận, nhưng giới hạn thực tế và cách hệ điều hành quản lý hàng đợi phụ thuộc nền tảng. Backlog không phải số kết nối tối đa mà server có thể phục vụ trong toàn bộ vòng đời.

### 2.4. `accept()` tạo socket phục vụ client

Khi một kết nối hoàn tất bắt tay và sẵn sàng được ứng dụng nhận, server gọi:

```c
struct sockaddr_in peer;
socklen_t peer_len = sizeof(peer);
int client_fd = accept(fd, (struct sockaddr *)&peer, &peer_len);
```

`accept()` trả về một socket descriptor mới đại diện cho kết nối với client cụ thể. Descriptor listener `fd` vẫn tồn tại và tiếp tục ở trạng thái LISTEN; `client_fd` được dùng để gửi/nhận dữ liệu với peer đã accept.

Đây là điểm quan trọng: server không biến listener thành kết nối ESTABLISHED rồi mất khả năng nghe tiếp. Listener và socket kết nối là hai đối tượng sử dụng khác nhau.

## 3. Listener và kết nối đã accept

### 3.1. Hai socket có vai trò khác nhau

Giả sử server bind `0.0.0.0:8080` và listen. Client A kết nối từ `192.168.10.50:53001`, client B kết nối từ `192.168.10.60:53002`.

| Đối tượng | Local endpoint | Remote endpoint | Trạng thái/ vai trò |
|---|---|---|---|
| Listener | `0.0.0.0:8080` hoặc địa chỉ bind hiển thị theo OS | Chưa gắn một peer cụ thể | LISTEN; nhận kết nối mới. |
| Kết nối A | `192.168.10.20:8080` | `192.168.10.50:53001` | ESTABLISHED sau handshake; phục vụ client A. |
| Kết nối B | `192.168.10.20:8080` | `192.168.10.60:53002` | ESTABLISHED sau handshake; phục vụ client B. |

Một listener có thể tạo ra nhiều kết nối đồng thời. Các kết nối được phân biệt bằng bộ bốn địa chỉ/cổng nguồn và đích cùng giao thức vận chuyển (thường gọi là 4-tuple). Listener có thể được biểu diễn bằng địa chỉ wildcard trong công cụ, trong khi các kết nối đã accept thường hiển thị địa chỉ IP cục bộ cụ thể được dùng cho từng phiên.

### 3.2. Ví dụ server Python

Ví dụ sau tạo listener TCP trên loopback, nhận một client và trả lời:

```python
import socket

HOST = "127.0.0.1"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(5)
    print("Listening on", (HOST, PORT))

    conn, peer = listener.accept()
    with conn:
        print("Accepted", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"Received: " + data)
```

Trong ví dụ:

1. `socket()` tạo listener socket nhưng chưa lắng nghe.
2. `bind()` gắn listener vào `127.0.0.1:8080`.
3. `listen()` đưa listener vào trạng thái chờ kết nối.
4. `accept()` chờ một kết nối và trả về `conn` cùng địa chỉ peer.
5. `conn` được dùng để trao đổi dữ liệu với client; listener vẫn có thể tiếp tục accept kết nối khác sau khi xử lý xong.

Vì bind vào `127.0.0.1`, chỉ chương trình trên cùng máy mới có thể kết nối qua địa chỉ loopback đó. Muốn nhận từ mạng LAN, server cần bind vào địa chỉ LAN cụ thể hoặc wildcard phù hợp và cấu hình firewall cho phép lưu lượng.

## 4. Server xử lý SYN khi ở LISTEN

### 4.1. Passive open và SYN-RECEIVED

Khi một SYN đến địa chỉ/cổng đang có listener, TCP xử lý yêu cầu mở kết nối theo quy trình bắt tay:

```text
Client                                           Server
  |                                                 |
  |---------------- SYN --------------------------->| LISTEN
  |                                                 | tạo trạng thái phiên
  |<--------------- SYN + ACK ---------------------| SYN-RECEIVED
  |                                                 |
  |---------------- ACK --------------------------->| ESTABLISHED
  |                                                 |
  |<============= dữ liệu hai chiều ===============>|
```

Server không chuyển listener duy nhất từ LISTEN sang SYN-RECEIVED. Nó tạo trạng thái cho phiên đang bắt tay; listener tiếp tục ở LISTEN để nhận SYN khác. Khi ACK cuối đến và bắt tay hoàn tất, connection mới ở ESTABLISHED và có thể được đưa vào hàng đợi chờ `accept()`.

### 4.2. SYN không đến listener

Nếu không có socket TCP nào lắng nghe trên địa chỉ/cổng đích và hệ điều hành nhận được SYN, hệ điều hành thường phản hồi RST để từ chối kết nối. Ứng dụng client thường thấy lỗi kiểu “connection refused” hoặc “actively refused”.

Tuy nhiên, nếu firewall hoặc thiết bị trung gian âm thầm loại bỏ SYN hoặc RST, client có thể chỉ thấy timeout. Vì thế:

- **Connection refused** thường gợi ý máy đích hoặc thiết bị trung gian chủ động từ chối.
- **Connection timed out** có thể gợi ý packet bị lọc, mất trên đường đi, server không phản hồi hoặc có vấn đề định tuyến.

Đây là dấu hiệu định hướng chẩn đoán, không phải bằng chứng tuyệt đối. Cần kiểm tra listener, firewall, địa chỉ đích và packet capture.

### 4.3. Các trường hợp đặc biệt ở LISTEN

Ở mức khái quát, listener chờ SYN để bắt đầu một kết nối. Các segment không phù hợp với trạng thái LISTEN không được xử lý như dữ liệu của một kết nối ESTABLISHED. Ví dụ, một ACK không có SYN gửi đến cổng đang LISTEN không phải là bước bắt tay hợp lệ; TCP có thể phản hồi RST theo quy tắc state machine. Segment RST không làm listener trở thành một kết nối mới.

Một server có thể nhận SYN lặp lại nếu SYN-ACK bị mất hoặc client retransmit SYN. TCP stack xử lý việc này như một phần của bắt tay và retransmission, không nhất thiết tạo nhiều kết nối ứng dụng độc lập.

## 5. Backlog và hàng đợi kết nối

### 5.1. Backlog không phải số phiên tối đa

Tham số backlog của `listen()` cho biết mức hàng đợi kết nối mà ứng dụng yêu cầu hệ điều hành duy trì. Hệ điều hành có thể giới hạn hoặc diễn giải giá trị này theo chính sách riêng. Số kết nối đang ESTABLISHED mà server phục vụ còn phụ thuộc tài nguyên, giới hạn file descriptor, kiến trúc worker, cấu hình kernel và tải ứng dụng.

Trong triển khai TCP phổ biến, cần phân biệt hai nhóm trạng thái chờ:

- **SYN queue / hàng đợi kết nối chưa hoàn tất:** các phiên đã nhận SYN và đang ở giai đoạn bắt tay, thường tương ứng SYN-RECEIVED.
- **Accept queue / hàng đợi kết nối đã hoàn tất:** các phiên đã hoàn tất bắt tay nhưng ứng dụng chưa lấy ra bằng `accept()`.

Chi tiết triển khai và cách backlog áp dụng cho từng hàng đợi khác nhau giữa hệ điều hành. Trên Linux hiện đại, backlog của `listen()` chủ yếu giới hạn hàng đợi kết nối hoàn tất; giới hạn hàng đợi SYN được điều khiển riêng bằng tham số kernel. Không nên áp dụng quy tắc riêng của Linux cho mọi hệ điều hành.

### 5.2. Điều gì xảy ra khi hàng đợi đầy?

Nếu server nhận kết nối nhanh hơn khả năng ứng dụng gọi `accept()` hoặc xử lý, hàng đợi có thể đầy. Hành vi cụ thể phụ thuộc hệ điều hành và cấu hình: SYN có thể bị bỏ, bị trì hoãn, được xử lý bằng SYN cookies trong một số điều kiện hoặc khiến client phải retransmit.

Triệu chứng ở client có thể là kết nối chậm, timeout hoặc lỗi kết nối không ổn định. Ở server, cần xem số liệu listen overflow, SYN cookies, backlog, tốc độ accept và thời gian xử lý ứng dụng.

Tăng backlog có thể giúp hấp thụ đợt tăng tải ngắn, nhưng không khắc phục một ứng dụng accept quá chậm hoặc thiếu năng lực xử lý lâu dài. Cần đo tải và điều chỉnh worker, event loop hoặc giới hạn tài nguyên phù hợp.

## 6. Kiểm tra CLOSED và LISTEN trên hệ điều hành

### 6.1. Linux: `ss`

Để liệt kê socket TCP đang LISTEN:

```bash
ss -lnt
```

Để hiển thị thêm tiến trình sở hữu socket (thường cần quyền phù hợp):

```bash
sudo ss -lntp
```

Ví dụ đầu ra rút gọn:

```text
State   Recv-Q Send-Q Local Address:Port  Peer Address:Port
LISTEN  0      128    0.0.0.0:8080         0.0.0.0:*
LISTEN  0      128    127.0.0.1:5432       0.0.0.0:*
```

Diễn giải:

- `0.0.0.0:8080` cho biết listener IPv4 bind wildcard trên cổng 8080.
- `127.0.0.1:5432` cho biết listener chỉ bind loopback IPv4 trên cổng 5432.
- `Recv-Q` và `Send-Q` ở dòng LISTEN có ý nghĩa hàng đợi listener theo cách hiển thị của `ss`; `Send-Q` thường cho biết backlog tối đa được cấu hình và `Recv-Q` thể hiện số kết nối đang chờ accept trên Linux. Hãy đối chiếu với phiên bản kernel/iproute2 và tài liệu nền tảng.

Để xem các socket TCP nói chung, kể cả những kết nối đang hoạt động:

```bash
ss -tan
```

Không thấy dòng LISTEN cho một cổng có thể nghĩa là không có listener trong network namespace đang quan sát. Nếu ứng dụng chạy trong container hoặc namespace riêng, cần chạy lệnh trong đúng namespace hoặc kiểm tra bằng công cụ container tương ứng.

### 6.2. Windows: `Get-NetTCPConnection` và `netstat`

PowerShell có thể liệt kê các kết nối ở trạng thái Listen:

```powershell
Get-NetTCPConnection -State Listen
```

Để xem thêm tiến trình sở hữu:

```powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess
```

Hoặc dùng:

```powershell
netstat -ano -p tcp
```

Trong `netstat`, cột `State` hiển thị `LISTENING` cho listener TCP; PID ở cột cuối giúp xác định tiến trình sở hữu. Có thể tra PID bằng:

```powershell
Get-Process -Id 1234
```

Thay `1234` bằng PID thực tế.

### 6.3. CLOSED thường không hiện như listener

CLOSED là trạng thái không có connection TCB, vì vậy công cụ liệt kê listener sẽ không hiển thị một dòng CLOSED cho mọi cổng chưa dùng. Nếu cần biết một cổng có đang mở để nhận kết nối hay không, câu hỏi thực tế là có socket LISTEN phù hợp hay không.

Một socket đã được tạo nhưng chưa gọi `listen()` không phải listener. Một client chưa gọi `connect()` cũng không có kết nối ESTABLISHED. Không nên suy luận “CLOSED” chỉ từ việc không thấy cổng trong `ss -lnt`; lệnh đó chỉ liệt kê listener, không phải toàn bộ vòng đời socket.

## 7. Chẩn đoán khi client không kết nối được

### 7.1. Kiểm tra đúng địa chỉ và cổng

Trước tiên xác nhận client kết nối đến đúng IP, hostname và port. Một server có thể listen trên `127.0.0.1:8080` nhưng client lại kết nối qua địa chỉ LAN `192.168.10.20:8080`. Hai địa chỉ này không tương đương về phạm vi bind.

Kiểm tra listener trên server:

```bash
ss -lntp '( sport = :8080 )'
```

Nếu không có kết quả, kiểm tra ứng dụng đã gọi `listen()` thành công chưa, có bind nhầm port hoặc họ địa chỉ không, và tiến trình có bị dừng không.

### 7.2. Phân biệt bind, listen và firewall

| Quan sát | Hướng kiểm tra |
|---|---|
| Không có listener trên cổng | Ứng dụng chưa chạy, bind/listen thất bại, cấu hình sai port hoặc tiến trình đã thoát. |
| Listener chỉ ở `127.0.0.1` | Client từ máy khác không thể truy cập qua địa chỉ LAN; xem lại địa chỉ bind. |
| Listener ở wildcard hoặc IP LAN nhưng client bị từ chối | Kiểm tra firewall cục bộ, firewall mạng, security group và chính sách từ chối chủ động. |
| Client timeout, server không thấy SYN | Kiểm tra DNS, tuyến đường, VLAN, NAT, firewall hoặc địa chỉ đích. |
| Server thấy SYN nhưng không có SYN-ACK | Kiểm tra backlog/SYN queue, firewall, TCP stack và tài nguyên máy. |
| Server thấy handshake hoàn tất nhưng ứng dụng không xử lý | Kiểm tra accept queue, vòng lặp `accept()`, worker và logic ứng dụng. |

### 7.3. Dùng packet capture

Có thể thu gói tại server bằng:

```bash
sudo tcpdump -ni eth0 'tcp port 8080'
```

Quan sát:

- Không thấy SYN: yêu cầu chưa đến giao diện đang capture hoặc filter/địa chỉ chưa đúng.
- Thấy SYN rồi server gửi RST: thường không có listener phù hợp hoặc hệ điều hành chủ động từ chối.
- Thấy SYN nhưng không có phản hồi: kiểm tra firewall, backlog, tài nguyên hoặc đường trả về.
- Thấy SYN, SYN-ACK, ACK: handshake TCP đã hoàn tất; nếu ứng dụng vẫn lỗi, tiếp tục kiểm tra `accept()` và giao thức tầng ứng dụng.

Capture ở một điểm không luôn cho biết toàn bộ đường đi. Khi cần, thu ở cả client và server để xác định packet bị mất hoặc thay đổi ở đâu.

## 8. Các nhầm lẫn thường gặp

| Nhầm lẫn | Giải thích |
|---|---|
| `socket()` thành công nghĩa là cổng đã LISTEN | `socket()` chỉ tạo socket descriptor. Server còn cần bind và listen. |
| CLOSED nghĩa là máy chủ đã tắt | CLOSED chỉ mô tả trạng thái không có TCB cho một kết nối; máy vẫn có thể hoạt động bình thường. |
| LISTEN là trạng thái của toàn bộ server | LISTEN thuộc một socket/endpoint cụ thể; cùng máy có thể có nhiều listener và nhiều kết nối ở trạng thái khác. |
| `accept()` làm listener biến mất | `accept()` trả về socket mới cho một client; listener tiếp tục chờ kết nối khác. |
| Backlog là giới hạn tổng số client | Backlog liên quan hàng đợi kết nối chờ xử lý; số client đồng thời còn phụ thuộc kiến trúc và tài nguyên. |
| Không thấy LISTEN trong một namespace nghĩa là không có listener ở máy | Listener có thể nằm trong network namespace/container khác hoặc bind vào họ địa chỉ khác. |
| Client timeout luôn có nghĩa server không chạy | Firewall, định tuyến, mất packet hoặc đường trả về cũng có thể gây timeout. |

## 9. Tự kiểm tra

**Tình huống 1:** Ứng dụng gọi `socket()` thành công nhưng client từ máy khác không kết nối được. Vì sao chưa thể kết luận server đã mở cổng?

**Gợi ý:** `socket()` chỉ tạo descriptor. Cần kiểm tra ứng dụng đã bind đúng địa chỉ/cổng và gọi `listen()` thành công hay chưa.

**Tình huống 2:** Server đang LISTEN trên `127.0.0.1:8080`. Client ở máy khác kết nối đến IP LAN của server và nhận lỗi từ chối. Cần thay đổi điều gì?

**Gợi ý:** Listener chỉ nhận trên loopback. Nếu cần phục vụ LAN, bind vào IP LAN cụ thể hoặc wildcard phù hợp, sau đó kiểm tra firewall.

**Tình huống 3:** Server đã accept một client và socket kết nối chuyển sang ESTABLISHED. Listener có còn ở LISTEN không?

**Gợi ý:** Có. `accept()` tạo socket riêng cho client; listener tiếp tục nhận các kết nối mới.

**Tình huống 4:** Client timeout khi kết nối đến cổng 8080. Trên server, `ss -lntp` không hiển thị listener ở cổng này. Nên kiểm tra những gì?

**Gợi ý:** Xác minh tiến trình, cấu hình port, kết quả bind/listen và network namespace. Sau đó kiểm tra firewall và packet capture để biết SYN có đến server hay không.

## Kết luận

CLOSED biểu thị chưa có TCP connection control block cho phiên đang xét; LISTEN biểu thị endpoint thụ động đang chờ kết nối đến. Trong ứng dụng server, `socket()` tạo descriptor, `bind()` gắn địa chỉ/cổng, `listen()` đưa socket vào trạng thái chờ và `accept()` trả về socket riêng cho từng client. Khi SYN đến, TCP tạo trạng thái bắt tay cho phiên mới mà listener vẫn tiếp tục ở LISTEN. Phân biệt listener với connection đã accept, cùng việc kiểm tra địa chỉ bind, backlog, firewall và packet capture, giúp xác định chính xác vì sao một dịch vụ chưa nhận được kết nối.
