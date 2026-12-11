# UDP socket đã connect và khác biệt với kết nối TCP

UDP là giao thức truyền datagram không thiết lập kết nối. Tuy nhiên, API socket của hệ điều hành vẫn cho phép ứng dụng gọi hàm **connect()** trên một UDP socket. Điều này dễ gây nhầm lẫn: UDP socket ở trạng thái đã connect không có nghĩa UDP đã tạo một phiên kết nối như TCP.

Với UDP, thao tác connect chủ yếu thiết lập một peer mặc định ở phía socket cục bộ. Ứng dụng có thể gửi dữ liệu bằng send() mà không phải chỉ định lại địa chỉ đích ở mỗi lần gửi; hệ điều hành cũng thường giới hạn dữ liệu nhận vào socket theo peer đã chọn. Không có TCP three-way handshake, không có trạng thái phiên tin cậy được thương lượng với máy bên kia, và UDP vẫn giữ ngữ nghĩa datagram.

Bài học này giải thích ý nghĩa của UDP connect(), cách dùng socket đã connect và chưa connect, cùng sự khác nhau giữa thao tác đó với connect() của TCP.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao UDP socket có thể gọi connect() dù UDP là giao thức không kết nối.
- Phân biệt peer association ở API socket với kết nối TCP ở tầng giao thức.
- Chọn giữa UDP socket đã connect và chưa connect theo mô hình giao tiếp của ứng dụng.
- Sử dụng send()/recv() hoặc sendto()/recvfrom() đúng với kiểu socket.
- So sánh cách thiết lập socket phía client và server cho TCP và UDP.
- Chẩn đoán các lỗi thường gặp khi dùng UDP socket đã connect.

## 1. Hai ý nghĩa khác nhau của từ connect

Cùng tên hàm connect() nhưng ngữ nghĩa phụ thuộc vào loại socket.

Với TCP, connect() yêu cầu hệ điều hành thiết lập kết nối TCP tới địa chỉ đích. Quá trình này bao gồm trao đổi SYN, SYN-ACK và ACK trong three-way handshake. Khi hoàn tất, hai đầu có trạng thái TCP tương ứng và có thể trao đổi một luồng byte tin cậy, có thứ tự. Nếu không thể thiết lập kết nối, connect() có thể thất bại hoặc chờ đến khi timeout.

Với UDP, connect() chỉ cấu hình socket cục bộ để gắn với một địa chỉ peer mặc định. Thao tác này thường:

- Lưu địa chỉ IP và cổng đích mặc định cho các lần gửi.
- Cho phép dùng send() thay cho sendto() vì địa chỉ đích đã được thiết lập.
- Cho phép dùng recv() thay cho recvfrom(); trên các hệ điều hành phổ biến, datagram từ nguồn khác peer đã chọn sẽ không được chuyển tới socket đó.
- Giúp hệ điều hành áp dụng lựa chọn route và địa chỉ nguồn phù hợp với peer.

UDP connect() không gửi gói bắt tay để xác nhận peer đang tồn tại. Thông thường, bản thân lệnh connect() không phát ra UDP datagram nào; dữ liệu chỉ được gửi khi ứng dụng gọi send() hoặc API gửi tương ứng. Một số lỗi cục bộ, chẳng hạn không có route phù hợp, vẫn có thể được phát hiện ngay khi gọi connect().

Do đó, cần phân biệt hai khái niệm:

| Khái niệm | UDP socket đã connect | TCP socket đã connect |
|---|---|---|
| Mục đích của connect() | Ghi nhận peer mặc định ở socket cục bộ. | Thiết lập kết nối TCP tới peer. |
| Trao đổi bắt tay | Không có handshake UDP. | Có TCP three-way handshake. |
| Peer có được xác nhận đang hoạt động? | Không. | Handshake thành công chứng minh có peer TCP trả lời tại thời điểm đó. |
| Cơ chế truyền | Datagram độc lập. | Luồng byte liên tục. |
| Độ tin cậy và thứ tự | UDP không tự bảo đảm. | TCP cung cấp truyền tin cậy, có thứ tự. |
| Gửi dữ liệu | send() dùng peer mặc định; sendto() có thể chỉ định đích tùy API và hệ điều hành. | send() ghi byte vào luồng đã kết nối. |
| Nhận dữ liệu | recv() nhận datagram phù hợp với peer đã chọn. | recv() đọc byte từ luồng TCP. |

Điểm cốt lõi: **connected UDP là trạng thái cấu hình của socket ở máy cục bộ, không phải một kết nối tin cậy được tạo bởi giao thức UDP.**

## 2. UDP socket chưa connect: chỉ định peer theo từng datagram

Một UDP socket chưa connect không gắn với một peer duy nhất. Ứng dụng có thể chỉ định địa chỉ đích mỗi lần gửi bằng sendto() và lấy địa chỉ nguồn của từng datagram bằng recvfrom().

Mô hình này phù hợp với máy chủ UDP phục vụ nhiều client hoặc ứng dụng cần trao đổi với nhiều peer qua cùng một socket.

Ví dụ Python cho một máy chủ UDP đơn giản:

~~~python
import socket

server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
server.bind(("0.0.0.0", 9000))

while True:
    payload, client_address = server.recvfrom(2048)
    print("Received", len(payload), "bytes from", client_address)

    reply = b"ACK from UDP server"
    server.sendto(reply, client_address)
~~~

Máy chủ bind() vào cổng 9000 để nhận datagram. recvfrom() trả về hai phần: payload và địa chỉ IP/cổng của bên gửi. Máy chủ có thể gửi phản hồi tới chính địa chỉ đó bằng sendto().

Không có accept() trong UDP. Mỗi datagram được xử lý độc lập; ứng dụng tự quyết định có lưu trạng thái client ở tầng ứng dụng hay không.

Ví dụ client gửi một datagram mà không connect():

~~~python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.sendto(b"Hello UDP", ("127.0.0.1", 9000))

reply, server_address = client.recvfrom(2048)
print("Reply from", server_address, ":", reply)

client.close()
~~~

Ứng dụng chỉ định đích trong sendto(). Khi nhận, recvfrom() cung cấp địa chỉ nguồn để ứng dụng biết datagram đến từ đâu.

## 3. UDP socket đã connect: một peer mặc định

Khi ứng dụng thường xuyên trao đổi với một peer duy nhất, có thể gọi connect() một lần rồi dùng send() và recv() cho các datagram tiếp theo.

Ví dụ:

~~~python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.connect(("127.0.0.1", 9000))

client.send(b"Hello connected UDP")
reply = client.recv(2048)

print("Reply:", reply)
client.close()
~~~

Địa chỉ peer đã được thiết lập bằng connect(), vì vậy send() không cần nhận thêm địa chỉ đích. Trên các hệ điều hành phổ biến, socket cũng chỉ nhận datagram từ peer đã gắn với nó. Ứng dụng không cần lấy lại địa chỉ nguồn ở mỗi lần recv() nếu đã biết peer.

Ví dụ này vẫn cần một máy chủ UDP đang bind cổng 9000 và gửi phản hồi. connect() ở client không tự làm máy chủ khởi động, không buộc máy chủ phải trả lời và không bảo đảm datagram sẽ tới nơi.

### Điều gì xảy ra khi gọi connect()?

Có thể hình dung trạng thái ở phía client như sau:

~~~text
UDP socket mới
      |
      | connect(peer_ip, peer_port)
      v
Socket lưu peer mặc định
      |
      +---- send(payload) ----> gửi UDP datagram tới peer
      |
      +---- recv() -----------> nhận datagram phù hợp với peer
~~~

Không có bước SYN/SYN-ACK/ACK. Nếu bắt gói trên mạng ngay sau connect() nhưng trước send(), thông thường sẽ không thấy datagram UDP nào do chính thao tác connect() tạo ra. Khi gọi send(), kernel mới tạo UDP datagram và gửi tới địa chỉ peer đã cấu hình.

## 4. So sánh vòng đời socket TCP và UDP

Cách tổ chức API phía client và server thể hiện rõ sự khác biệt.

| Vai trò | TCP | UDP chưa connect |
|---|---|---|
| Client | socket() → connect() → send()/recv() → close() | socket() → sendto()/recvfrom() → close() |
| Server | socket() → bind() → listen() → accept() → send()/recv() | socket() → bind() → recvfrom()/sendto() → close() |
| Đơn vị dữ liệu | Luồng byte; ranh giới lần send() không được giữ lại ở phía nhận. | Datagram; mỗi lần gửi tạo một thông điệp riêng. |
| Trạng thái peer | TCP duy trì trạng thái kết nối ở hai đầu. | Ứng dụng có thể lưu trạng thái riêng; UDP không tạo phiên kết nối. |

TCP server gọi listen() để chờ yêu cầu kết nối và accept() để nhận một socket đại diện cho kết nối với client. UDP server không listen() và không accept(); nó nhận các datagram trên socket đã bind.

Một UDP server cũng có thể tạo socket đã connect tới một client cụ thể, nhưng điều đó biến socket thành socket trao đổi với peer mặc định đó. Nếu cần phục vụ nhiều client bằng một socket, mô hình chưa connect với recvfrom()/sendto() thường phù hợp hơn.

## 5. Những gì UDP connect() không cung cấp

Việc gọi connect() trên UDP socket không bổ sung các đặc tính mà TCP cung cấp.

- **Không có xác nhận nhận dữ liệu:** send() thành công thường chỉ cho biết kernel chấp nhận datagram để gửi. Nó không chứng minh peer đã nhận hoặc xử lý dữ liệu.
- **Không có retransmission tự động:** nếu datagram mất, UDP không tự gửi lại.
- **Không có thứ tự:** nhiều datagram có thể tới sai thứ tự hoặc bị mất độc lập.
- **Không có flow control và congestion control tích hợp như TCP:** ứng dụng phải điều chỉnh tốc độ gửi và xử lý tắc nghẽn phù hợp.
- **Không có byte stream:** mỗi lần gửi là một datagram riêng; ranh giới thông điệp được giữ lại.
- **Không có trạng thái phiên ở peer:** máy đích không nhất thiết biết socket bên gửi vừa gọi connect().

Nếu ứng dụng cần ACK, retry, sequence number, timeout hoặc chống xử lý trùng lặp, nó phải tự xây dựng những cơ chế này hoặc sử dụng giao thức tầng trên có cung cấp chúng. Khi thiết kế retry cho thao tác có tác động, nên dùng request ID hoặc idempotency key để tránh xử lý một yêu cầu hai lần khi phản hồi bị mất.

## 6. Lỗi và thông báo ICMP trên UDP socket đã connect

Một lợi ích thực tế của UDP connect() là hệ điều hành có thể gắn một số lỗi mạng với socket và peer cụ thể. Ví dụ, nếu máy đích gửi ICMP Destination Unreachable với mã Port Unreachable vì không có tiến trình lắng nghe cổng UDP đó, hệ điều hành có thể chuyển lỗi tới ứng dụng đang dùng socket.

Trên Linux, lỗi ICMP liên quan tới datagram đã gửi có thể được báo cho socket UDP đã connect ở một thao tác I/O tiếp theo. Chi tiết thời điểm và cách báo lỗi phụ thuộc hệ điều hành, cấu hình socket và tình huống mạng. Không nên giả định rằng mọi datagram mất đều tạo ra một lỗi có thể quan sát được.

Cần phân biệt:

- **ICMP Port Unreachable:** có thiết bị hoặc máy đích phản hồi rằng không có ứng dụng nhận tại cổng UDP tương ứng.
- **Mất datagram im lặng:** gói có thể bị mất trên đường truyền hoặc bị lọc mà không có ICMP phản hồi.
- **Không có phản hồi ứng dụng:** peer có thể đã nhận datagram nhưng không gửi phản hồi, hoặc ứng dụng ở peer không xử lý yêu cầu.

Nếu recv() chờ vô hạn, ứng dụng cần đặt timeout hoặc dùng cơ chế deadline riêng. Ví dụ Python:

~~~python
import socket

client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
client.settimeout(2.0)
client.connect(("192.0.2.10", 9000))

try:
    client.send(b"status?")
    response = client.recv(2048)
    print("Response:", response)
except socket.timeout:
    print("No UDP response before the deadline")
finally:
    client.close()
~~~

Timeout ở ví dụ này là giới hạn chờ phản hồi do ứng dụng đặt. Nó không biến UDP thành giao thức tin cậy và không tự động chứng minh datagram đã mất. Ứng dụng chỉ biết rằng chưa nhận được phản hồi trong khoảng thời gian đã chọn.

## 7. Ranh giới datagram và kết quả recv()

UDP giữ ranh giới thông điệp. Nếu bên gửi gửi hai datagram riêng biệt, bên nhận đọc chúng như hai datagram, không gộp thành một luồng byte như TCP.

Ví dụ, bên gửi gọi:

~~~python
sock.send(b"ABC")
sock.send(b"DEFG")
~~~

Bên nhận sẽ nhận hai datagram có payload lần lượt là ABC và DEFG, nếu cả hai được chuyển tới socket. Một lần recv() chỉ lấy một datagram; nếu bộ đệm nhận nhỏ hơn datagram, phần dữ liệu vượt quá bộ đệm có thể bị loại bỏ. Ứng dụng cần chọn kích thước bộ đệm phù hợp hoặc dùng API cho phép phát hiện truncation khi cần.

Một trường hợp đặc biệt là datagram có payload dài 0 byte. Với UDP, recv() trả về độ dài 0 có thể biểu thị đã nhận một datagram rỗng. Điều này khác TCP: recv() trả về 0 trên một TCP stream thường biểu thị peer đã đóng luồng theo hướng gửi (EOF). Không được áp dụng cách diễn giải EOF của TCP cho UDP socket.

## 8. Khi nào nên dùng UDP socket đã connect?

UDP socket đã connect phù hợp khi ứng dụng chủ yếu giao tiếp với một peer cố định:

- Client DNS hoặc client dịch vụ UDP gửi nhiều truy vấn tới cùng một máy chủ.
- Ứng dụng telemetry gửi datagram tới một collector cố định.
- Trò chơi trực tuyến hoặc ứng dụng thời gian thực gửi thông điệp tới endpoint đã chọn.
- Một thành phần mạng cần nhận datagram từ một peer cụ thể và muốn kernel lọc nguồn khác.

UDP socket chưa connect phù hợp khi:

- Server nhận yêu cầu từ nhiều client trên cùng một cổng.
- Ứng dụng gửi datagram tới nhiều đích khác nhau.
- Ứng dụng cần biết địa chỉ nguồn của từng datagram để trả lời hoặc định tuyến.
- Ứng dụng xử lý multicast hoặc các mô hình giao tiếp có nhiều nguồn gửi.

Việc chọn socket đã connect hay chưa connect là quyết định ở tầng API. Nó không thay đổi các thuộc tính cơ bản của UDP như không bảo đảm giao hàng, không bảo đảm thứ tự và không có luồng byte.

## 9. Chẩn đoán bằng tcpdump và Wireshark

Để kiểm tra UDP connect() có tạo handshake hay không, hãy bắt gói trước khi chạy client, sau đó quan sát các gói khi ứng dụng gọi connect() và send().

Ví dụ bắt lưu lượng UDP tới cổng 9000:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 'udp port 9000'
~~~

Một số display filter hữu ích trong Wireshark:

| Filter | Mục đích |
|---|---|
| udp | Hiển thị các datagram UDP. |
| udp.port == 9000 | Lọc datagram có cổng nguồn hoặc đích là 9000. |
| tcp.flags.syn == 1 | Tìm segment TCP có cờ SYN để quan sát quá trình bắt tay TCP. |
| icmp.type == 3 | Tìm ICMP Destination Unreachable trong IPv4. |
| icmpv6.type == 1 | Tìm ICMPv6 Destination Unreachable. |

Khi kiểm tra, hãy chú ý:

1. UDP connect() tự nó không tạo SYN hay UDP datagram bắt tay.
2. Sau khi ứng dụng gọi send(), sẽ xuất hiện UDP datagram hướng tới peer đã cấu hình.
3. Nếu peer không có cổng nhận, có thể xuất hiện ICMP Port Unreachable; điều này phụ thuộc thiết bị, firewall và chính sách mạng.
4. Nếu không thấy phản hồi, chưa thể kết luận datagram không tới nơi. Kiểm tra capture ở cả hai đầu và log ứng dụng.
5. Nếu socket đã connect nhưng ứng dụng gửi tới một địa chỉ khác, xem lại API và hành vi cụ thể của hệ điều hành; mô hình thông thường dùng send() cho peer mặc định và sendto() cho đích được chỉ định.

## 10. Những nhầm lẫn thường gặp

- **UDP socket gọi connect() nghĩa là UDP đã bắt tay với máy chủ.** Sai; đây là thao tác cấu hình peer ở socket cục bộ, không có handshake UDP.
- **connect() thành công nghĩa là máy chủ đang chạy.** Sai; connect() có thể chỉ hoàn tất việc thiết lập peer cục bộ và tra cứu route.
- **send() thành công nghĩa là datagram đã tới ứng dụng từ xa.** Sai; nó thường chỉ cho biết kernel chấp nhận dữ liệu gửi.
- **UDP socket đã connect trở nên tin cậy như TCP.** Sai; UDP vẫn không có ACK, retransmission, thứ tự hay flow control tích hợp như TCP.
- **UDP server phải gọi listen() và accept().** Sai; UDP server thường bind() rồi dùng recvfrom() hoặc recv().
- **recv() trả về 0 luôn có nghĩa peer đóng kết nối.** Sai; với UDP, đó có thể là một datagram rỗng.
- **Một UDP socket đã connect chỉ có thể gửi đúng một datagram.** Sai; ứng dụng có thể gửi nhiều datagram tới peer mặc định qua cùng socket.

## Kết luận

UDP socket có thể gọi connect() để lưu peer mặc định, đơn giản hóa send()/recv() và giới hạn nguồn datagram được nhận. Thao tác này không tạo kết nối ở tầng UDP, không trao đổi handshake và không bổ sung độ tin cậy của TCP. Hãy chọn socket đã connect khi giao tiếp chủ yếu với một peer; chọn socket chưa connect khi cần trao đổi với nhiều peer. Dù chọn cách nào, ứng dụng vẫn phải tự xử lý timeout, mất gói, thứ tự và xác nhận nếu nghiệp vụ yêu cầu.
