# TCP và UDP là gì, giải quyết bài toán truyền dữ liệu nào

Khi hai ứng dụng chạy trên các máy khác nhau cần trao đổi dữ liệu, chúng cần biết dữ liệu phải đến đúng máy và đúng chương trình, được chia thành đơn vị nào, và xử lý ra sao nếu mạng làm mất hoặc đảo thứ tự gói tin. IP đảm nhiệm việc định địa chỉ và chuyển gói tin giữa các máy. Ở tầng vận chuyển, **TCP** và **UDP** cung cấp hai cách giao tiếp khác nhau để ứng dụng sử dụng IP.

TCP ưu tiên một luồng byte tin cậy, có thứ tự giữa hai đầu kết nối. UDP gửi từng datagram độc lập với phần điều khiển tối giản. Không có giao thức nào luôn tốt hơn: lựa chọn phụ thuộc vào việc ứng dụng cần độ tin cậy, ranh giới thông điệp, khả năng chịu mất gói, độ trễ và mức kiểm soát của chính ứng dụng.

## 1. Bài toán của tầng vận chuyển

IP giúp gói tin đi từ một máy đến một máy khác, nhưng ứng dụng trên cùng một máy có thể chạy nhiều dịch vụ cùng lúc. Tầng vận chuyển bổ sung **số cổng (port)** để hệ điều hành chuyển dữ liệu đến đúng tiến trình hoặc socket. Ví dụ, một máy chủ có thể đồng thời phục vụ web qua cổng 443 và truy vấn DNS qua cổng 53.

Một địa chỉ IP kết hợp với số cổng xác định một đầu cuối giao tiếp ở tầng vận chuyển. Với TCP, một kết nối thường được nhận diện bằng bộ bốn: IP nguồn, cổng nguồn, IP đích và cổng đích, cùng với giao thức TCP. Nhờ đó, một máy khách có thể mở nhiều kết nối đến cùng một máy chủ.

**Socket** là giao diện mà hệ điều hành cung cấp để chương trình gửi và nhận dữ liệu qua mạng. Tùy loại socket, ứng dụng có thể làm việc với luồng byte TCP hoặc các datagram UDP. Socket không đồng nghĩa với một kết nối TCP: socket UDP cũng tồn tại mà không cần thiết lập kết nối ở tầng vận chuyển.

## 2. TCP: kết nối và luồng byte tin cậy

**TCP (Transmission Control Protocol)** là giao thức hướng kết nối. Trước khi trao đổi dữ liệu thông thường, hai đầu thiết lập trạng thái kết nối. Trong suốt kết nối, TCP cung cấp một luồng byte hai chiều, có thứ tự và cơ chế phục hồi khi dữ liệu bị mất trên đường truyền.

### Thiết lập kết nối: three-way handshake

TCP thường bắt đầu bằng quá trình bắt tay ba bước:

1. Máy khách gửi `SYN` để yêu cầu mở kết nối và thông báo số thứ tự khởi đầu của nó.
2. Máy chủ trả `SYN-ACK`: xác nhận yêu cầu của máy khách và thông báo số thứ tự khởi đầu của máy chủ.
3. Máy khách gửi `ACK` để xác nhận lại. Hai bên có thể bắt đầu trao đổi dữ liệu.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN, seq = x
    S->>C: SYN-ACK, seq = y, ack = x + 1
    C->>S: ACK, ack = y + 1
    C->>S: Dữ liệu ứng dụng
    S-->>C: ACK / dữ liệu
```

Handshake giúp hai đầu đồng bộ trạng thái và số thứ tự. Nó cũng có nghĩa là một kết nối TCP mới cần trao đổi gói tin trước khi dữ liệu ứng dụng có thể được gửi theo cách thông thường. Ứng dụng có thể giảm chi phí này bằng cách tái sử dụng kết nối khi phù hợp.

### ACK, số thứ tự và truyền lại

TCP đánh số byte trong luồng. Trường `Sequence Number` cho biết vị trí byte trong dữ liệu gửi đi; `Acknowledgment Number` thường xác nhận byte kế tiếp mà bên nhận đang chờ. ACK tích lũy vì vậy có thể xác nhận rằng mọi byte trước vị trí đó đã được nhận theo thứ tự.

Nếu một đoạn dữ liệu bị mất, bên gửi có thể không nhận được ACK tiến triển như mong đợi. TCP sử dụng bộ định thời truyền lại (retransmission timeout, RTO), và trong một số tình huống có thể truyền lại sớm khi nhận nhiều ACK trùng lặp. Các cơ chế như Selective Acknowledgment (SACK), khi được hai bên hỗ trợ, giúp bên gửi biết những vùng dữ liệu nào đã đến để chỉ truyền lại phần còn thiếu.

Nhờ số thứ tự, ACK và retransmission, TCP đưa dữ liệu đến ứng dụng theo đúng thứ tự byte. Nếu các đoạn đến sai thứ tự, TCP giữ chúng trong bộ đệm và chờ phần còn thiếu trước khi cung cấp luồng liên tục cho ứng dụng. Điều này có thể tạo ra hiện tượng chờ dữ liệu phía sau một đoạn bị mất, thường gọi là head-of-line blocking trong một luồng TCP.

### Flow control và congestion control

TCP có hai cơ chế điều tiết khác nhau:

- **Flow control (điều khiển luồng)** bảo vệ bên nhận khỏi bị bên gửi làm tràn bộ đệm. Bên nhận quảng bá receive window (cửa sổ nhận, `rwnd`) để cho biết còn có thể nhận bao nhiêu dữ liệu chưa được xác nhận.
- **Congestion control (điều khiển tắc nghẽn)** giúp hạn chế lượng dữ liệu đưa vào mạng khi đường truyền có dấu hiệu quá tải. Bên gửi duy trì congestion window (`cwnd`) và điều chỉnh tốc độ gửi theo thuật toán điều khiển tắc nghẽn.

Lượng dữ liệu đang bay trên mạng bị giới hạn bởi cả cửa sổ nhận và cửa sổ tắc nghẽn. Vì vậy, một ứng dụng có thể có băng thông khả dụng cao nhưng vẫn gửi chậm nếu bên nhận đọc dữ liệu không kịp hoặc mạng đang tắc nghẽn.

### Đóng kết nối

Khi một bên hoàn tất việc gửi, nó thường gửi `FIN` để báo rằng không còn byte nào cần gửi theo chiều đó. Hai chiều của TCP có thể được đóng độc lập; các bên xác nhận bằng `ACK` và mỗi bên có thể gửi `FIN` khi hoàn tất chiều của mình. `RST` được dùng để đặt lại kết nối trong các tình huống bất thường hoặc khi một đầu từ chối kết nối. Trạng thái `TIME_WAIT` ở một đầu sau khi đóng là một phần bình thường của TCP, giúp xử lý các gói tin cũ còn tồn tại trên mạng.

TCP phù hợp khi ứng dụng cần dữ liệu đến đầy đủ và đúng thứ tự, chẳng hạn tải trang web, truyền tệp, truy cập cơ sở dữ liệu hoặc trao đổi lệnh. Tuy nhiên, TCP chỉ đảm bảo luồng byte ở tầng vận chuyển; ứng dụng vẫn phải định nghĩa cấu trúc thông điệp của riêng mình.

## 3. UDP: gửi datagram gọn nhẹ

**UDP (User Datagram Protocol)** là giao thức không hướng kết nối ở tầng vận chuyển. Ứng dụng gửi một datagram đến địa chỉ IP và cổng đích; UDP đóng gói datagram để IP chuyển đi. UDP không thực hiện handshake trước khi gửi và không tự cung cấp ACK, truyền lại, sắp xếp lại dữ liệu hay điều khiển luồng như TCP.

Mỗi lần gửi UDP tạo ra một **datagram** có ranh giới riêng. Bên nhận đọc từng datagram thay vì đọc một luồng byte liên tục. Nếu một datagram bị mất, bị trùng hoặc đến sai thứ tự, UDP không tự khôi phục hoặc sắp xếp lại. Ứng dụng có thể chấp nhận tình trạng đó, bỏ dữ liệu cũ, hoặc tự xây dựng cơ chế xác nhận và truyền lại nếu bài toán yêu cầu.

UDP có trường checksum để phát hiện lỗi trên dữ liệu và một số trường của header. Checksum không sửa dữ liệu bị lỗi. Checksum UDP có thể được bỏ qua trong IPv4 theo quy tắc giao thức; trong IPv6, checksum UDP thông thường là bắt buộc, với một số ngoại lệ hẹp dành cho cơ chế đường hầm được quy định riêng.

Do phần điều khiển ở tầng vận chuyển ít hơn, UDP thường phù hợp với ứng dụng cần thông điệp độc lập, muốn tự quyết định cách xử lý mất gói hoặc cần tránh chờ truyền lại. Ví dụ gồm truy vấn DNS phổ biến, thoại và video thời gian thực, trò chơi trực tuyến, telemetry và khám phá dịch vụ trong mạng cục bộ.

UDP tự thân không cung cấp điều khiển tắc nghẽn. Ứng dụng gửi UDP qua Internet cần có hành vi gửi phù hợp với tình trạng mạng và công bằng với lưu lượng khác; không nên coi việc bỏ qua cơ chế của TCP là cách an toàn để tăng tốc độ.

## 4. So sánh TCP và UDP

| Tiêu chí | TCP | UDP |
|---|---|---|
| Mô hình | Hướng kết nối, có trạng thái kết nối | Không cần thiết lập kết nối ở tầng vận chuyển |
| Đơn vị dữ liệu ứng dụng nhận | Luồng byte liên tục | Từng datagram có ranh giới |
| Độ tin cậy | ACK và truyền lại để cung cấp luồng byte tin cậy | Không có ACK hoặc truyền lại tích hợp |
| Thứ tự | Cung cấp byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Điều tiết | Có flow control và congestion control | Ứng dụng tự đảm nhiệm nhu cầu điều tiết |
| Chi phí ban đầu | Thường cần handshake | Có thể gửi ngay khi biết đích |
| Phù hợp | Tệp, web, giao dịch và dữ liệu cần đầy đủ | Thoại/video thời gian thực, truy vấn ngắn, thông điệp độc lập |

Không nên kết luận rằng UDP luôn nhanh hơn TCP. UDP tránh được một số cơ chế và trạng thái của TCP, nhưng ứng dụng có thể phải tự xây dựng xác nhận, truyền lại, sắp xếp và kiểm soát tốc độ. TCP có thể hoạt động hiệu quả nhờ thuật toán tối ưu, cửa sổ lớn và tái sử dụng kết nối. Độ trễ thực tế còn phụ thuộc vào RTT, mất gói, tắc nghẽn, kích thước dữ liệu và cách ứng dụng xử lý.

### Ví dụ chọn giao thức

- **Tải tệp hoặc thực hiện giao dịch cần đủ dữ liệu:** TCP thường là lựa chọn phù hợp vì byte bị mất sẽ được truyền lại và dữ liệu được cung cấp theo thứ tự.
- **Cuộc gọi thoại hoặc trò chơi thời gian thực:** dữ liệu quá cũ có thể không còn giá trị. Ứng dụng có thể dùng UDP để ưu tiên thông tin mới và tự quyết định cách xử lý mất gói.
- **DNS:** truy vấn thông thường thường dùng UDP vì thông điệp ngắn và không cần mở kết nối trước. DNS cũng dùng TCP trong các trường hợp như truyền vùng (zone transfer), hoặc khi cần chuyển sang TCP theo cơ chế của DNS.
- **HTTP:** HTTP/1.1 và HTTP/2 thường chạy trên TCP. HTTP/3 sử dụng QUIC chạy trên UDP; QUIC tự triển khai độ tin cậy, điều khiển tắc nghẽn và bảo mật ở tầng giao thức của nó. Vì vậy, thấy UDP trong bản bắt gói HTTP/3 không có nghĩa dữ liệu HTTP/3 được truyền theo kiểu “không tin cậy” của UDP thuần.

## 5. Socket và cách ứng dụng sử dụng TCP/UDP

Chương trình thường tạo socket bằng cách chọn họ địa chỉ, kiểu socket và giao thức. Trên hệ thống kiểu POSIX, các kiểu phổ biến là `SOCK_STREAM` cho TCP và `SOCK_DGRAM` cho UDP.

Với TCP, máy chủ thường thực hiện chuỗi thao tác `socket` → `bind` → `listen` → `accept`. Lệnh `accept` trả về một socket riêng cho kết nối của từng máy khách; socket đang `listen` tiếp tục chờ kết nối mới. Máy khách thường gọi `socket` rồi `connect`, sau đó hai phía dùng `send`/`recv` hoặc các API tương đương để trao đổi luồng byte.

Với UDP, chương trình có thể tạo socket datagram, `bind` vào cổng cần nhận và dùng `sendto`/`recvfrom` để gửi hoặc nhận datagram kèm địa chỉ đầu kia. Không có thao tác `listen` và handshake TCP. Một socket UDP có thể gọi `connect` để gắn một địa chỉ ngang hàng mặc định ở cấp API của hệ điều hành; thao tác này không tạo handshake hay biến UDP thành TCP.

Một máy chủ thường lắng nghe trên cổng đã biết, còn máy khách thường dùng cổng nguồn tạm thời (ephemeral port) do hệ điều hành cấp. Khi chẩn đoán, cần kiểm tra đúng địa chỉ IP, giao thức và cổng: TCP port 53 và UDP port 53 là hai điểm cuối khác nhau, dù cùng mang số cổng 53.

## 6. Phân tích gói tin để chẩn đoán

Khi kết nối không hoạt động, hãy xác định trước ứng dụng đang dùng TCP hay UDP, máy nguồn và đích, cổng, thời điểm xảy ra lỗi, rồi đối chiếu trạng thái socket với bản bắt gói. Một quy trình cơ bản:

1. **Kiểm tra phân giải tên:** xác nhận tên máy chủ trỏ đến địa chỉ IP dự kiến. Có thể dùng `dig example.com` trên Linux/macOS hoặc `Resolve-DnsName example.com` trên Windows.
2. **Kiểm tra socket đang lắng nghe:** trên Linux, dùng `ss -lntp` để xem TCP đang listen và `ss -lunp` để xem UDP; `ss -ntp` hiển thị các kết nối TCP. Trên Windows, dùng `Get-NetTCPConnection -State Listen` hoặc `netstat -ano`.
3. **Thử khả năng mở kết nối TCP:** `nc -vz example.com 443` trên hệ thống có netcat, hoặc `Test-NetConnection example.com -Port 443` trên PowerShell. Sau đó dùng `curl -v https://example.com/` để quan sát thêm quá trình HTTP/TLS.
4. **Bắt gói tại đúng giao diện:** trên Linux, có thể dùng `sudo tcpdump -nn -i any 'host 203.0.113.10 and tcp port 443'`. Thay địa chỉ ví dụ bằng IP đích thực tế. Trên Windows, Wireshark cùng Npcap thường được dùng để bắt gói.
5. **Đối chiếu hai đầu nếu có thể:** bắt gói ở cả máy khách và máy chủ giúp xác định gói tin đã rời một đầu, đến đầu kia hay bị mất trên đường đi.

Trong Wireshark, một số display filter hữu ích:

| Bộ lọc | Mục đích |
|---|---|
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Tìm gói SYN mở kết nối TCP |
| `tcp.analysis.retransmission` | Tìm các đoạn TCP được Wireshark nhận diện là truyền lại |
| `tcp.analysis.zero_window` | Tìm thông báo cửa sổ nhận bằng 0 |
| `udp.port == 53` | Lọc lưu lượng UDP dùng cổng 53 |

### Đọc một số dấu hiệu thường gặp

- **Thấy SYN lặp lại nhưng không có SYN-ACK:** máy khách đang thử mở kết nối nhưng chưa nhận phản hồi. Nguyên nhân có thể là máy chủ không tới được, dịch vụ không phản hồi, tường lửa hoặc đường đi đang loại bỏ gói. Cần kiểm tra cả hai đầu để khoanh vùng.
- **Nhận RST ngay sau SYN:** có thể máy đích đã nhận yêu cầu nhưng không có dịch vụ chấp nhận cổng đó, hoặc thiết bị trung gian chủ động từ chối.
- **Handshake hoàn tất nhưng ứng dụng vẫn lỗi:** TCP đã kết nối được; hãy kiểm tra tiếp TLS, HTTP, xác thực, proxy và logic ứng dụng.
- **Nhiều retransmission:** có thể có mất gói, tắc nghẽn hoặc ACK bị mất. Bản bắt gói ở một phía chỉ cho biết hiện tượng quan sát được, chưa luôn xác định được vị trí gây lỗi.
- **Zero window:** bên nhận thông báo không còn chỗ trong bộ đệm TCP. Ứng dụng nhận có thể đang đọc chậm, bị treo hoặc máy đang thiếu tài nguyên.
- **Gửi UDP nhưng không thấy phản hồi:** UDP không có handshake để chứng minh đầu kia đang hoạt động. Có thể dịch vụ không trả lời, cổng sai, gói bị lọc, phản hồi bị mất hoặc ứng dụng chủ động bỏ qua truy vấn. Kiểm tra log ứng dụng và bắt gói ở hai đầu.

`ping` kiểm tra ICMP Echo, không chứng minh rằng một cổng TCP hoặc UDP đang mở. Tương tự, traceroute cho biết một phần đường đi theo phương thức thăm dò mà công cụ sử dụng; kết quả có thể khác nhau giữa các chế độ ICMP, UDP và TCP. Một phép thử kết nối thành công cũng chưa chứng minh toàn bộ ứng dụng hoạt động đúng.

## 7. Những hiểu lầm cần tránh

**TCP giữ nguyên ranh giới thông điệp.** Không đúng. TCP cung cấp luồng byte. Nếu ứng dụng gửi hai lần `send`, phía nhận có thể đọc dữ liệu thành một lần hoặc nhiều lần tùy cách phân đoạn và bộ đệm. Giao thức ứng dụng phải tự quy định cách đóng khung thông điệp, chẳng hạn độ dài cố định, dấu phân cách hoặc trường độ dài ở đầu thông điệp.

**ACK TCP nghĩa là ứng dụng đích đã xử lý dữ liệu.** Không đúng. ACK xác nhận dữ liệu đã được ngăn xếp TCP ở đầu nhận tiếp nhận theo quy tắc TCP. Nó không chứng minh tiến trình ứng dụng đã đọc, ghi xuống đĩa hay hoàn tất giao dịch. Nếu cần xác nhận nghiệp vụ, ứng dụng phải có phản hồi ở tầng ứng dụng.

**UDP luôn có độ trễ thấp hơn và luôn phù hợp với dữ liệu thời gian thực.** Không đúng. UDP giảm chi phí giao thức, nhưng mất gói có thể làm chất lượng cuộc gọi hoặc trò chơi xấu đi. Ứng dụng vẫn cần cân nhắc jitter, bộ đệm, tốc độ gửi và phản ứng khi mạng tắc nghẽn.

**Dùng UDP thì không thể có độ tin cậy.** Không đúng. Ứng dụng hoặc giao thức xây trên UDP có thể tự thêm ACK, truyền lại, sắp xếp, mã hóa và điều khiển tắc nghẽn. QUIC là ví dụ phổ biến về giao thức xây trên UDP nhưng cung cấp các tính năng truyền tin cậy cho luồng của nó.

**TCP/UDP tự mã hóa dữ liệu.** Không đúng. TCP và UDP không tự cung cấp mã hóa hay xác thực ứng dụng. HTTPS thường dùng TLS trên TCP; QUIC tích hợp TLS; DTLS cung cấp cơ chế bảo mật cho datagram trong các trường hợp phù hợp. Ứng dụng cần chọn cơ chế bảo mật đáp ứng mô hình đe dọa của mình.

## 8. Cách quyết định

Hãy chọn TCP khi ứng dụng cần luồng byte đầy đủ, đúng thứ tự và muốn dựa vào cơ chế truyền lại cùng điều khiển tắc nghẽn đã được TCP cung cấp. Chọn UDP khi ranh giới từng datagram có ý nghĩa, ứng dụng cần tự quyết định cách phản ứng với mất gói hoặc một giao thức cấp cao hơn đã cung cấp các cơ chế cần thiết. Với cả hai lựa chọn, cần đo độ trễ và hành vi trong điều kiện mạng thực tế, đồng thời xác định rõ ứng dụng chịu trách nhiệm cho phần nào.

Khi chẩn đoán, luôn lần theo từng tầng: DNS có phân giải đúng không, socket có bind/listen đúng địa chỉ và cổng không, gói tin có rời máy nguồn và đến máy đích không, handshake TCP có hoàn tất không, và cuối cùng ứng dụng có phản hồi đúng không. Cách phân tầng này giúp tránh kết luận rằng “mạng lỗi” khi vấn đề thực tế nằm ở cổng, TLS hoặc xử lý của ứng dụng.
