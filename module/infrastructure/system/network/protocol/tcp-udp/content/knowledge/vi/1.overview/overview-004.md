# Luồng byte, đoạn TCP, gói UDP và gói IP

Khi một ứng dụng gửi dữ liệu qua mạng, dữ liệu đi qua nhiều tầng. Mỗi tầng nhìn dữ liệu theo một đơn vị khác nhau: ứng dụng có thông điệp hoặc luồng dữ liệu riêng, TCP cung cấp luồng byte và đóng gói byte vào các đoạn TCP, UDP gửi từng datagram, còn IP vận chuyển các gói giữa các máy. Phân biệt đúng các đơn vị này giúp thiết kế giao thức ứng dụng và đọc bản ghi mạng chính xác.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, tập trung vào khác biệt giữa TCP truyền luồng byte có kết nối và UDP chuyển datagram gọn nhẹ. Đây là nền tảng để hiểu thứ tự, độ tin cậy, độ trễ, socket và cách chẩn đoán bằng công cụ phân tích gói tin.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt dữ liệu ứng dụng, luồng byte TCP, đoạn TCP, datagram UDP, gói IP và khung liên kết dữ liệu.
- Giải thích vì sao ranh giới một lần `send` không nhất thiết trùng với một lần `recv` trên TCP.
- Mô tả cách TCP chia dữ liệu thành đoạn, đánh số byte, xác nhận và truyền lại dữ liệu.
- Giải thích đặc tính của UDP datagram và giới hạn của việc dựa vào UDP để bảo đảm tin cậy.
- Đọc các trường cơ bản trong Wireshark hoặc tcpdump để xác định dữ liệu thuộc TCP hay UDP và IP đang vận chuyển gì.

## 1. Dữ liệu đi qua những tầng nào?

Một ứng dụng có thể tạo ra một thông điệp như yêu cầu HTTP, truy vấn DNS hoặc dữ liệu trò chơi. Giao thức tầng vận chuyển đưa dữ liệu từ tiến trình trên máy gửi đến tiến trình trên máy nhận bằng số cổng. IP đưa dữ liệu qua các mạng đến địa chỉ IP đích. Tầng liên kết dữ liệu chuyển từng gói IP qua một chặng mạng cụ thể.

| Đơn vị | Tầng | Ý nghĩa |
|---|---|---|
| Thông điệp hoặc dữ liệu ứng dụng | Ứng dụng | Nội dung theo quy ước của giao thức ứng dụng, ví dụ một yêu cầu HTTP hoặc một truy vấn DNS |
| Luồng byte | TCP | Dãy byte có thứ tự mà ứng dụng đọc và ghi qua kết nối TCP; không có ranh giới thông điệp tích hợp |
| Đoạn TCP (TCP segment) | Vận chuyển | Header TCP và một phần byte của luồng TCP |
| Datagram UDP | Vận chuyển | Header UDP và dữ liệu của một lần gửi UDP |
| Gói IP (IP packet/datagram) | Mạng | Header IP và payload; payload thường chứa một đoạn TCP hoặc một datagram UDP |
| Khung (frame) | Liên kết dữ liệu | Đơn vị được truyền trên một liên kết cụ thể, thường chứa gói IP |

Các đơn vị này lồng nhau. Ví dụ, một khung Ethernet có thể chứa một gói IPv4; payload của gói IPv4 có thể là một đoạn TCP; payload TCP chứa byte của giao thức ứng dụng.

Tên gọi “packet” đôi khi được dùng chung trong giao tiếp hằng ngày để chỉ một đơn vị dữ liệu mạng. Khi phân tích kỹ thuật, nên nói rõ đó là **TCP segment**, **UDP datagram**, **IP packet** hay **Ethernet frame**.

## 2. TCP cung cấp luồng byte

TCP (Transmission Control Protocol) tạo một kết nối logic giữa hai socket. Trước khi truyền dữ liệu thông thường, hai đầu thực hiện bắt tay ba bước:

1. Máy khách gửi `SYN` để yêu cầu mở kết nối và thông báo số thứ tự khởi đầu.
2. Máy chủ trả lời `SYN-ACK`, xác nhận yêu cầu và thông báo số thứ tự của phía máy chủ.
3. Máy khách gửi `ACK`; hai bên có thể bắt đầu trao đổi dữ liệu.

Bắt tay giúp hai đầu đồng bộ trạng thái kết nối và các số thứ tự ban đầu. Nó không có nghĩa mỗi thông điệp ứng dụng đều cần một lần bắt tay mới: nhiều lần đọc/ghi diễn ra trong cùng một kết nối.

### TCP không giữ ranh giới thông điệp

Điểm quan trọng nhất khi lập trình TCP là TCP cung cấp **luồng byte liên tục, có thứ tự**, không cung cấp danh sách thông điệp. Giả sử ứng dụng gửi hai lần:

- Lần 1: `HELLO`
- Lần 2: `WORLD`

Phía nhận có thể đọc được `HELLOWORLD` trong một lần đọc, hoặc đọc `HEL` rồi `LOWORLD`, hoặc nhận thành nhiều phần khác. Cách chia lần đọc phụ thuộc bộ đệm, lịch chạy tiến trình, kích thước dữ liệu và hoạt động của mạng. Nó không phản ánh ranh giới giữa các lần ghi ở phía gửi.

Tương tự, một lời gọi `send` có thể chỉ ghi được một phần dữ liệu vào bộ đệm. API `sendall` trong một số thư viện sẽ tiếp tục ghi cho đến khi gửi hết dữ liệu hoặc gặp lỗi, nhưng vẫn không tạo ra ranh giới thông điệp ở phía nhận.

Nếu giao thức ứng dụng cần thông điệp riêng biệt, ứng dụng phải tự định nghĩa cách đóng khung (framing). Hai cách phổ biến:

- **Tiền tố độ dài:** gửi một trường độ dài cố định trước payload, chẳng hạn 4 byte biểu diễn số byte tiếp theo. Bên nhận đọc đủ trường độ dài, giải mã `N`, rồi đọc đúng `N` byte.
- **Dấu phân cách:** kết thúc thông điệp bằng một chuỗi đặc biệt, chẳng hạn ký tự xuống dòng. Cách này chỉ an toàn khi giao thức quy định cách escape hoặc mã hóa trường hợp dữ liệu chứa chính dấu phân cách đó.

Một lựa chọn khác là thông điệp có kích thước cố định. Dù dùng cách nào, mã nhận phải xử lý trường hợp dữ liệu đến từng phần và không giả định một lần `recv` sẽ trả về toàn bộ thông điệp.

### TCP segment, số thứ tự và ACK

TCP chia luồng byte thành các đoạn để truyền. Mỗi đoạn có header TCP và một phần dữ liệu. Header chứa cổng nguồn/đích, số thứ tự (sequence number), số xác nhận (acknowledgment number), các cờ điều khiển và thông tin cửa sổ.

- **Sequence number** xác định vị trí byte trong luồng. Số thứ tự của TCP gắn với byte, không phải số thứ tự của thông điệp ứng dụng.
- **ACK** cho biết byte tiếp theo mà bên nhận mong đợi. ACK tích lũy có thể xác nhận rằng toàn bộ byte trước vị trí đó đã được nhận liên tục.
- **Retransmission** xảy ra khi TCP suy ra dữ liệu chưa đến nơi, ví dụ từ timeout hoặc tín hiệu ACK trùng lặp. TCP gửi lại phần dữ liệu cần thiết.
- **SACK (Selective Acknowledgment)**, nếu được hai đầu hỗ trợ và thương lượng, giúp bên gửi biết những khối dữ liệu ngoài thứ tự đã đến, để truyền lại phần còn thiếu hiệu quả hơn.

Mạng có thể làm mất hoặc đảo thứ tự các gói. TCP sắp xếp lại dữ liệu và chỉ cung cấp cho ứng dụng luồng byte theo đúng thứ tự. Điều này đem lại độ tin cậy, nhưng có thể tạo **head-of-line blocking**: byte phía sau một đoạn bị mất phải chờ phần còn thiếu được truyền lại trước khi ứng dụng đọc tiếp luồng đó.

### Flow control và congestion control

TCP có hai cơ chế điều tiết khác mục đích:

- **Flow control** bảo vệ bên nhận khỏi bị tràn bộ đệm. Bên nhận quảng bá receive window (`rwnd`) để cho biết còn có thể nhận bao nhiêu dữ liệu chưa được ứng dụng đọc.
- **Congestion control** giúp bên gửi điều chỉnh lượng dữ liệu đang truyền để tránh làm quá tải mạng. Thuật toán điều khiển tắc nghẽn duy trì congestion window (`cwnd`) và thay đổi tốc độ gửi dựa trên tín hiệu mạng.

Lượng dữ liệu TCP có thể gửi mà chưa được xác nhận bị giới hạn bởi cả cửa sổ nhận và cửa sổ tắc nghẽn. Vì vậy, TCP không chỉ xác nhận dữ liệu; nó còn điều chỉnh luồng truyền theo khả năng của máy nhận và tình trạng mạng.

## 3. UDP gửi từng datagram

UDP (User Datagram Protocol) là giao thức vận chuyển không thiết lập kết nối theo kiểu bắt tay TCP. Mỗi lần gửi UDP tạo một **datagram** riêng. Header UDP ngắn, gồm cổng nguồn, cổng đích, độ dài và checksum.

UDP giữ ranh giới datagram ở tầng vận chuyển: một lần gửi tạo một datagram, và một lần nhận lấy dữ liệu của một datagram. Nếu vùng đệm nhận quá nhỏ, datagram có thể bị cắt cụt theo API/hệ điều hành; ứng dụng cần cấp vùng đệm đủ lớn và kiểm tra kết quả nhận.

UDP không tự cung cấp:

- Bảo đảm datagram sẽ đến đích.
- Truyền lại khi mất dữ liệu.
- Thứ tự giữa các datagram.
- Loại bỏ bản sao ở tầng vận chuyển.
- Flow control hoặc congestion control tích hợp như TCP.

Datagram có thể đến trễ, đến sai thứ tự, bị mất hoặc bị lặp. Nếu ứng dụng cần những bảo đảm đó, nó phải xây dựng cơ chế phù hợp ở tầng ứng dụng hoặc dùng một giao thức khác chạy trên UDP. Ví dụ, ứng dụng có thể thêm số thứ tự, ACK, timeout và truyền lại; nhưng khi làm vậy, ứng dụng cũng phải thiết kế điều khiển tốc độ để không gây tắc nghẽn mạng.

UDP phù hợp khi ứng dụng cần giữ ranh giới thông điệp, có thể tự chấp nhận hoặc xử lý mất mát, hoặc cần kiểm soát hành vi truyền ở tầng ứng dụng. DNS thường dùng UDP cho các truy vấn phù hợp kích thước; thoại thời gian thực và trò chơi trực tuyến cũng thường dùng UDP để tránh việc chờ truyền lại làm tăng độ trễ. Các hệ thống này vẫn cần xử lý mất gói, jitter và tắc nghẽn theo cách riêng.

**Không nên kết luận UDP luôn nhanh hơn TCP.** UDP có ít chức năng tích hợp và header cơ bản nhỏ hơn, nhưng độ trễ thực tế còn phụ thuộc kích thước dữ liệu, đường truyền, xử lý của ứng dụng, mất gói và cơ chế bổ sung. Một ứng dụng UDP tự truyền lại quá nhiều có thể hoạt động kém hơn một kết nối TCP được điều chỉnh tốt.

## 4. IP vận chuyển segment và datagram

IP (Internet Protocol) chịu trách nhiệm địa chỉ hóa và chuyển tiếp gói giữa các mạng. Header IP chứa địa chỉ nguồn, địa chỉ đích và trường xác định giao thức tầng trên. Với IPv4, trường Protocol thường có giá trị tương ứng với TCP hoặc UDP; với IPv6, trường Next Header xác định header tiếp theo.

IP cung cấp dịch vụ **best effort**: cố gắng chuyển gói đến đích nhưng không tự bảo đảm giao hàng, thứ tự hay truyền lại. Một gói IP có thể bị mất, trùng hoặc đến sai thứ tự. TCP xử lý một phần các vấn đề này ở tầng vận chuyển; UDP để ứng dụng quyết định có cần xử lý hay không.

### MTU, MSS và phân mảnh

Mỗi liên kết có giới hạn kích thước khung truyền được gọi là MTU. Nếu gói IP lớn hơn MTU của chặng mạng, việc truyền có thể thất bại hoặc cần xử lý phân mảnh tùy phiên bản IP và cấu hình đường truyền.

Với TCP, **MSS (Maximum Segment Size)** là lượng dữ liệu TCP tối đa trong một segment, không tính header TCP và IP. MSS thường được hai đầu trao đổi khi bắt tay và được chọn để segment phù hợp với MTU đường truyền. MSS không đồng nghĩa với MTU: MTU tính kích thước gói IP trên liên kết, còn MSS tính payload TCP.

Với UDP, một datagram lớn có thể cần phân mảnh ở tầng IP hoặc bị loại bỏ nếu kích thước vượt giới hạn cho phép trên đường đi. Khi một datagram IP bị phân mảnh, mất một mảnh có thể khiến toàn bộ datagram không thể ghép lại. Vì vậy, ứng dụng UDP thường nên giữ datagram nhỏ và cân nhắc Path MTU Discovery (PMTUD) hoặc kỹ thuật tương đương.

Một khác biệt cần nhớ: IPv4 có thể phân mảnh gói tại nguồn hoặc tại router nếu các cờ và điều kiện cho phép; router IPv6 không phân mảnh gói, việc phân mảnh IPv6 (nếu cần) do nút nguồn thực hiện bằng Fragment extension header.

## 5. So sánh khi dữ liệu đi qua mạng

| Đặc điểm | TCP | UDP |
|---|---|---|
| Mô hình | Có kết nối, duy trì trạng thái | Không cần bắt tay thiết lập kết nối |
| Đơn vị dữ liệu tầng vận chuyển | Segment mang một phần luồng byte | Datagram riêng biệt |
| Ranh giới thông điệp | Không giữ; ứng dụng tự đóng khung | Được giữ giữa các lần gửi/nhận datagram |
| Thứ tự | Cung cấp byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Mất dữ liệu | Có ACK và truyền lại | Không tự truyền lại |
| Điều tiết | Có flow control và congestion control | Ứng dụng tự xử lý nếu cần |
| Header cơ bản | Tối thiểu 20 byte | 8 byte |
| Ví dụ sử dụng | HTTP/1.1, SSH, truyền tệp | DNS, RTP/thoại thời gian thực, một số giao thức trò chơi |

Ví dụ, ứng dụng gửi 3.000 byte qua TCP. TCP có thể chia luồng byte thành nhiều segment dựa trên MSS và điều kiện truyền. Mỗi segment được đặt trong một gói IP, rồi được đóng vào khung của liên kết hiện tại. Ở phía nhận, TCP sắp xếp và ghép các byte thành luồng; ứng dụng đọc luồng và tự tìm ranh giới thông điệp theo giao thức của mình.

Nếu ứng dụng gửi một UDP datagram 1.200 byte, UDP tạo một datagram có header và payload đó. Datagram được đặt trong gói IP. Nếu kích thước phù hợp với MTU đường đi, thường có thể truyền trong một gói IP; nếu không, có thể xảy ra phân mảnh hoặc lỗi tùy đường truyền và cấu hình. Vì vậy, không nên đồng nhất “một UDP datagram” với “luôn luôn đúng một IP packet”.

## 6. Liên hệ với socket

Socket là giao diện để tiến trình sử dụng dịch vụ mạng. Với TCP, máy chủ thường gọi `socket`, `bind`, `listen`, rồi `accept`; máy khách gọi `socket` và `connect`. Sau khi kết nối được thiết lập, hai phía đọc/ghi luồng byte bằng các thao tác như `recv` và `send`.

Với UDP, ứng dụng thường gọi `socket` với kiểu socket datagram, sau đó dùng `sendto` và `recvfrom` để gửi/nhận datagram cùng địa chỉ đầu kia. UDP cũng có thể gọi `connect` trên socket để gắn một peer mặc định và lọc địa chỉ nhận/gửi theo hành vi của hệ điều hành. Lệnh này không thực hiện bắt tay hay tạo một kết nối tin cậy như TCP.

Khi chọn socket, hãy bắt đầu từ yêu cầu của giao thức ứng dụng:

- Nếu cần luồng byte tin cậy, có thứ tự và muốn TCP quản lý truyền lại, dùng TCP và thiết kế framing ở tầng ứng dụng.
- Nếu cần datagram riêng biệt và ứng dụng có thể xử lý mất mát, thứ tự hoặc thời hạn dữ liệu, cân nhắc UDP.
- Nếu chạy trên UDP nhưng cần độ tin cậy hoặc điều khiển tắc nghẽn, phải dùng một giao thức ứng dụng đã thiết kế các cơ chế đó một cách đầy đủ.

## 7. Quan sát bằng Wireshark và tcpdump

Bắt gói tin cho thấy các đơn vị ở từng tầng, nhưng cần đọc đúng tầng và lưu ý vị trí bắt gói.

Trong Wireshark, hãy thử các display filter:

- `tcp` — chỉ hiển thị gói TCP.
- `udp` — chỉ hiển thị gói UDP.
- `tcp.port == 443` — lọc TCP có cổng 443 ở một trong hai đầu.
- `udp.port == 53` — lọc UDP có cổng 53.
- `ip.addr == 192.0.2.10` — lọc gói IPv4 có địa chỉ đó ở nguồn hoặc đích; đây là địa chỉ thuộc dải dành cho tài liệu minh họa.

Khi chọn một gói TCP, kiểm tra các trường:

- `tcp.seq` và `tcp.ack`: vị trí byte và byte tiếp theo được xác nhận.
- `tcp.len`: số byte payload TCP trong segment.
- `tcp.flags`: các cờ như SYN, ACK, FIN và RST.
- Các phân tích như retransmission, duplicate ACK và out-of-order: dấu hiệu để điều tra mất gói hoặc thay đổi thứ tự.

Với UDP, xem `udp.srcport`, `udp.dstport` và `udp.length`. Với IP, xem địa chỉ nguồn/đích, độ dài gói và các trường phân mảnh nếu có.

Có thể dùng tcpdump để lưu lưu lượng TCP/UDP:

~~~bash
tcpdump -ni eth0 'tcp or udp'
~~~

Sau đó mở tệp capture trong Wireshark để xem chi tiết. Khi phân tích TCP, chức năng **Follow TCP Stream** giúp xem luồng byte đã được ghép theo thứ tự. Nội dung ứng dụng có thể vẫn khó đọc nếu được mã hóa bằng TLS; metadata TCP/IP vẫn hữu ích để chẩn đoán kết nối, retransmission và kích thước dữ liệu.

Lưu ý rằng capture trên máy gửi hoặc máy nhận có thể chịu ảnh hưởng của checksum offload, segmentation offload hoặc cơ chế gộp gói của card mạng và hệ điều hành. Vì vậy, một bản ghi cục bộ đôi khi hiển thị segment lớn hoặc checksum có vẻ sai dù dữ liệu trên đường truyền thực tế được chia và xử lý khác. Khi kết quả bất thường, hãy so sánh capture ở nhiều điểm hoặc kiểm tra cấu hình offload trước khi kết luận mạng gửi gói sai.

## 8. Những nhầm lẫn thường gặp

- **“Một lần ghi TCP tương ứng một segment.”** Không đúng. TCP xử lý luồng byte và tự chia dữ liệu; ranh giới ghi/đọc của ứng dụng không phải ranh giới segment.
- **“Một segment TCP là một gói IP.”** Thông thường một segment được mang trong payload của một gói IP, nhưng thuật ngữ chỉ hai tầng khác nhau; phân mảnh IP và các cơ chế offload có thể làm quan sát phức tạp hơn.
- **“Một UDP datagram luôn là một gói IP.”** Không đúng khi datagram bị phân mảnh ở IP; cũng có thể bị loại bỏ trước khi đến ứng dụng.
- **“UDP không có kết nối nên không cần quan tâm đến trạng thái.”** Ứng dụng vẫn có thể cần theo dõi peer, phiên, timeout, số thứ tự hoặc trạng thái bảo mật.
- **“TCP bảo đảm dữ liệu đến đúng hạn.”** TCP bảo đảm luồng byte tin cậy theo cơ chế của nó khi kết nối còn hoạt động, nhưng không đưa ra cam kết thời hạn. Truyền lại có thể làm tăng độ trễ.
- **“UDP luôn có độ trễ thấp hơn.”** Độ trễ phụ thuộc cả đường truyền và thiết kế ứng dụng; UDP không tự loại bỏ tắc nghẽn hay mất gói.

## 9. Tự kiểm tra

**Tình huống 1:** Một chương trình TCP gửi hai lần `send`, mỗi lần 10 byte. Phía nhận gọi `recv` một lần và nhận 20 byte. Đây có phải lỗi giao thức không?

**Trả lời:** Không. TCP cung cấp luồng byte nên hai lần ghi có thể được đọc trong một lần nhận. Nếu ứng dụng cần tách hai thông điệp, nó phải dùng framing như tiền tố độ dài hoặc dấu phân cách.

**Tình huống 2:** Một ứng dụng UDP gửi ba datagram theo thứ tự A, B, C. Phía nhận thấy A, C, B. UDP có vi phạm cam kết không?

**Trả lời:** Không. UDP không bảo đảm thứ tự datagram. Nếu thứ tự quan trọng, ứng dụng phải gắn số thứ tự và tự xử lý việc sắp xếp hoặc loại bỏ dữ liệu đến trễ.

**Tình huống 3:** Wireshark cho thấy TCP retransmission. Có thể kết luận chắc chắn máy chủ bị lỗi không?

**Trả lời:** Không. Retransmission cho biết TCP đã phải gửi lại dữ liệu, thường do mất gói hoặc ACK bị mất/trễ. Nguyên nhân có thể nằm ở nhiều vị trí trên đường truyền, quá tải, nhiễu hoặc thiết bị trung gian. Cần đối chiếu sequence/ACK, thời điểm, hai chiều lưu lượng và điểm capture.

## Ghi nhớ

TCP segment là cách TCP vận chuyển từng phần của một **luồng byte có thứ tự và tin cậy**; ứng dụng tự xác định ranh giới thông điệp. UDP datagram là một **đơn vị thông điệp riêng biệt**, nhưng UDP không tự bảo đảm giao hàng hay thứ tự. Cả hai đều được IP vận chuyển trong các gói IP, rồi được đóng vào khung của từng liên kết. Giữ rõ ranh giới giữa các tầng là chìa khóa để thiết kế socket đúng và đọc packet capture mà không nhầm đơn vị dữ liệu.

