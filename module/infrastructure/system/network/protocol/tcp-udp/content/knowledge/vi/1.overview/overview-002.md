# Vai trò của tầng giao vận trong mô hình TCP/IP

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Xác định vị trí và nhiệm vụ của tầng giao vận trong mô hình TCP/IP.
- Giải thích cách địa chỉ IP và số cổng phối hợp để đưa dữ liệu đến đúng tiến trình.
- Phân biệt TCP với UDP về kết nối, thứ tự dữ liệu, độ tin cậy, độ trễ và chi phí xử lý.
- Mô tả handshake, ACK, retransmission, flow control và congestion control ở mức khái niệm.
- Hiểu socket là điểm giao tiếp giữa ứng dụng và tầng giao vận, đồng thời biết chọn công cụ phù hợp để quan sát lưu lượng.

## 1. Tầng giao vận nằm ở đâu và giải quyết vấn đề gì?

Trong mô hình TCP/IP bốn tầng thường dùng, tầng giao vận nằm giữa tầng ứng dụng và tầng Internet. Tầng Internet dùng IP để chuyển gói tin giữa các máy; tầng giao vận bổ sung cách các chương trình trên hai máy trao đổi dữ liệu với nhau.

~~~mermaid
flowchart TD
    A[Ứng dụng: HTTP, DNS, SSH, ...]
    T[Tầng giao vận: TCP hoặc UDP]
    I[Tầng Internet: IP]
    N[Tầng truy cập mạng: Ethernet, Wi-Fi, ...]
    A --> T --> I --> N
~~~

IP chủ yếu cung cấp khả năng chuyển gói từ địa chỉ IP nguồn đến địa chỉ IP đích. IP hoạt động theo kiểu best effort: gói có thể bị mất, đến sai thứ tự hoặc bị trùng; bản thân IP không xác định dữ liệu thuộc về tiến trình nào trên máy đích. Tầng giao vận xử lý phần giao tiếp giữa các tiến trình và cung cấp những đặc tính truyền tải mà ứng dụng cần.

Ví dụ, khi trình duyệt mở một trang web, IP giúp các gói tin đi đến máy chủ. Số cổng đích giúp hệ điều hành chuyển dữ liệu đến dịch vụ đang chờ nhận kết nối, chẳng hạn máy chủ HTTPS. Nếu chỉ có địa chỉ IP, hệ điều hành biết máy nào nhận gói nhưng chưa biết ứng dụng nào cần xử lý dữ liệu đó.

Các nhiệm vụ chính của tầng giao vận gồm:

1. **Giao tiếp tiến trình với tiến trình:** dùng số cổng để phân biệt các dịch vụ và ứng dụng trên cùng một máy.
2. **Ghép kênh và phân kênh:** cho phép nhiều ứng dụng cùng sử dụng mạng; khi dữ liệu đến, hệ điều hành phân phối nó đến socket phù hợp.
3. **Phân đoạn và tái tạo dữ liệu:** chia dữ liệu ứng dụng thành đơn vị phù hợp để truyền, sau đó xử lý dữ liệu nhận được theo cơ chế của giao thức.
4. **Cung cấp ngữ nghĩa truyền tải:** tùy giao thức, có thể hỗ trợ truyền tin cậy, đúng thứ tự, điều tiết tốc độ gửi hoặc truyền datagram gọn nhẹ.
5. **Kiểm tra lỗi truyền dẫn:** TCP và UDP có checksum để phát hiện một số dạng hỏng dữ liệu; checksum không tự sửa dữ liệu và cũng không bảo đảm gói sẽ đến nơi.

## 2. Địa chỉ IP, số cổng và socket

Địa chỉ IP xác định giao diện mạng hoặc máy đích ở tầng Internet. Số cổng 16 bit xác định điểm giao tiếp của một dịch vụ ở tầng giao vận. Vì vậy, một máy có thể chạy đồng thời máy chủ web, máy chủ DNS và nhiều ứng dụng khách mà không cần mỗi ứng dụng có một địa chỉ IP riêng.

Các dải cổng thường được phân loại như sau:

| Dải cổng | Tên gọi | Ý nghĩa |
|---|---|---|
| 0–1023 | Well-known ports | Các dịch vụ phổ biến, ví dụ HTTP dùng TCP 80 và HTTPS thường dùng TCP 443. |
| 1024–49151 | Registered ports | Các cổng được đăng ký cho ứng dụng hoặc dịch vụ. |
| 49152–65535 | Dynamic/private ports | Thường được hệ điều hành cấp tạm cho kết nối phía máy khách. |

Một socket là giao diện mà ứng dụng dùng để gửi và nhận dữ liệu qua mạng. Trong lập trình, socket thường được tạo với họ địa chỉ, kiểu socket và giao thức, chẳng hạn TCP dạng stream hoặc UDP dạng datagram. Một điểm cuối giao tiếp thường được mô tả bằng địa chỉ IP, số cổng và giao thức.

Để phân biệt các luồng mạng, công cụ phân tích thường dùng bộ năm thành phần (5-tuple):

- IP nguồn
- Cổng nguồn
- IP đích
- Cổng đích
- Giao thức tầng giao vận (TCP hoặc UDP)

Ví dụ, hai kết nối từ cùng một máy khách đến cùng máy chủ web vẫn có thể được phân biệt nhờ cổng nguồn khác nhau. Với TCP, tổ hợp địa chỉ và cổng ở hai đầu xác định một kết nối cụ thể; giao thức TCP cũng là một phần của định danh luồng khi xét cùng UDP.

## 3. TCP: truyền luồng byte tin cậy và có kết nối

TCP (Transmission Control Protocol) cung cấp một luồng byte hai chiều giữa hai đầu kết nối. Ứng dụng ghi byte vào socket; TCP chịu trách nhiệm chia dữ liệu thành các segment, truyền chúng và sắp xếp lại thành luồng byte ở đầu nhận. Ranh giới giữa các lần gọi gửi của ứng dụng không được giữ nguyên như ranh giới thông điệp ở phía nhận. Nếu ứng dụng cần thông điệp, ứng dụng phải tự định nghĩa cách đóng khung dữ liệu, chẳng hạn dùng độ dài ở đầu thông điệp hoặc dấu phân cách.

### Thiết lập kết nối bằng three-way handshake

Trước khi trao đổi dữ liệu thông thường, TCP thiết lập trạng thái kết nối bằng bắt tay ba bước:

~~~mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN (đề nghị mở kết nối)
    S->>C: SYN-ACK (đồng ý và xác nhận)
    C->>S: ACK (xác nhận cuối)
    Note over C,S: Kết nối được thiết lập; hai bên có thể trao đổi dữ liệu
~~~

SYN và SYN-ACK cũng trao đổi thông tin điều khiển như số thứ tự ban đầu và các tùy chọn TCP được hỗ trợ. Bắt tay giúp hai đầu đồng bộ trạng thái và xác nhận khả năng giao tiếp hai chiều. Nó tạo thêm một lượt trao đổi mạng trước khi ứng dụng có thể gửi dữ liệu theo cách TCP thông thường, vì vậy độ trễ thiết lập kết nối có thể quan trọng với các giao dịch ngắn.

### ACK, số thứ tự và retransmission

TCP đánh số byte trong luồng dữ liệu. Trường sequence number cho biết vị trí dữ liệu trong luồng; ACK thường xác nhận số thứ tự của byte tiếp theo mà bên nhận mong đợi. Cơ chế này cho phép TCP nhận biết dữ liệu đã được xác nhận và phát hiện khoảng trống do segment bị mất hoặc đến sai thứ tự.

Khi dữ liệu chưa được xác nhận trong khoảng thời gian phù hợp, hoặc khi bên gửi nhận được tín hiệu cho thấy có dữ liệu bị thiếu, TCP có thể truyền lại phần dữ liệu đó. Việc gửi lại được gọi là retransmission. Bên nhận dùng số thứ tự để sắp xếp dữ liệu và loại bỏ ảnh hưởng của các bản truyền trùng, nhờ đó ứng dụng nhận được luồng byte theo thứ tự.

Độ tin cậy của TCP là độ tin cậy trong phạm vi kết nối: TCP phát hiện mất mát và cố gắng khôi phục bằng ACK và truyền lại. Nếu kết nối không thể tiếp tục, ứng dụng vẫn có thể nhận lỗi; TCP không bảo đảm dữ liệu luôn đến được đích trong mọi tình huống.

### Flow control và congestion control

Hai cơ chế này giải quyết hai vấn đề khác nhau:

- **Flow control (điều khiển luồng):** bảo vệ bên nhận khỏi bị gửi dữ liệu nhanh hơn khả năng xử lý hoặc dung lượng bộ đệm của nó. TCP dùng cửa sổ nhận (receive window) để thông báo lượng dữ liệu bên gửi có thể đưa vào mà chưa cần chờ xác nhận.
- **Congestion control (điều khiển tắc nghẽn):** hạn chế tải đưa vào mạng để tránh làm nghẽn đường truyền. TCP điều chỉnh lượng dữ liệu đang bay trên mạng dựa vào tín hiệu tắc nghẽn và thuật toán điều khiển của nó.

Flow control quan tâm đến năng lực của máy nhận; congestion control quan tâm đến tình trạng của mạng trên đường đi. Một kết nối có thể bị giới hạn bởi một trong hai cơ chế, tùy điều kiện thực tế.

TCP cũng có cơ chế đóng kết nối có trật tự, thường dùng FIN và ACK để mỗi chiều luồng dữ liệu có thể kết thúc độc lập. RST có thể được dùng để đặt lại kết nối khi gặp tình huống cần hủy ngay trạng thái kết nối.

## 4. UDP: truyền datagram gọn nhẹ

UDP (User Datagram Protocol) gửi dữ liệu dưới dạng các datagram độc lập. Mỗi lần gửi tạo ra một datagram; ranh giới thông điệp được giữ nguyên ở phía nhận nếu datagram đến nơi. UDP không thiết lập kết nối trước khi gửi và có phần tiêu đề cố định ngắn 8 byte.

UDP cung cấp số cổng nguồn, số cổng đích, độ dài và checksum. Bản thân UDP không có cơ chế ACK, truyền lại, sắp xếp datagram theo thứ tự, flow control hay congestion control như TCP. Vì vậy, datagram có thể bị mất, đến trùng hoặc đến sai thứ tự. Ứng dụng cần tự xử lý những yêu cầu bổ sung nếu bài toán đòi hỏi.

Do không cần bắt tay và không phải duy trì trạng thái tin cậy như TCP, UDP thường phù hợp khi ứng dụng ưu tiên độ trễ thấp, thông điệp độc lập hoặc tự xây dựng cơ chế truyền tải riêng. Tuy vậy, UDP không tự làm cho một ứng dụng nhanh hơn trong mọi trường hợp: mất gói, kích thước datagram, tắc nghẽn và cách ứng dụng xử lý dữ liệu vẫn ảnh hưởng trực tiếp đến trải nghiệm.

Một số ví dụ:

- DNS thường dùng UDP cho truy vấn thông thường; DNS cũng có thể dùng TCP trong những trường hợp cần thiết.
- Thoại và video thời gian thực thường dùng UDP để tránh chờ truyền lại một gói đã quá hạn sử dụng. Ứng dụng có thể dùng bộ đệm, sửa lỗi hoặc thích nghi chất lượng để xử lý mất gói.
- DHCP và một số giao thức khám phá dịch vụ dùng UDP vì trao đổi thông điệp ngắn theo mô hình phù hợp với datagram.
- QUIC chạy trên UDP nhưng tự triển khai các cơ chế như truyền tin cậy, điều khiển tắc nghẽn và mã hóa. HTTP/3 sử dụng QUIC. Đây là ví dụ cho thấy ứng dụng có thể xây dựng giao thức truyền tải giàu tính năng trên nền UDP.

## 5. So sánh TCP và UDP

| Tiêu chí | TCP | UDP |
|---|---|---|
| Đơn vị dữ liệu | Luồng byte; TCP chia luồng thành segment khi truyền | Datagram; giữ ranh giới từng thông điệp |
| Thiết lập | Có kết nối và thường cần three-way handshake | Không cần bắt tay trước khi gửi |
| Độ tin cậy | ACK, số thứ tự và retransmission | Không có bảo đảm giao nhận tích hợp |
| Thứ tự | Cung cấp luồng byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Điều khiển luồng | Có receive window | Không có sẵn trong UDP |
| Điều khiển tắc nghẽn | Có cơ chế congestion control | Ứng dụng hoặc giao thức phía trên phải xử lý phù hợp |
| Chi phí giao thức | Nhiều trạng thái và cơ chế điều khiển hơn | Tiêu đề ngắn, cơ chế tối giản |
| Trường hợp thường gặp | Web truyền thống, SSH, truyền tệp, kết nối cơ sở dữ liệu | DNS, thoại/video thời gian thực, DHCP; QUIC cũng dùng UDP làm nền |

Không nên kết luận rằng TCP luôn chậm hoặc UDP luôn nhanh. TCP có thể tận dụng đường truyền hiệu quả và tránh việc ứng dụng phải tự xây dựng nhiều cơ chế. UDP giảm phần việc mà giao thức cung cấp, nhưng nếu ứng dụng cần xác nhận, truyền lại, sắp xếp hoặc điều khiển tắc nghẽn thì các chức năng đó phải được triển khai ở tầng khác.

## 6. Ứng dụng làm việc với tầng giao vận qua socket

Socket API che giấu phần lớn chi tiết của segment và datagram. Ứng dụng chọn loại socket phù hợp với mô hình trao đổi:

- Với TCP, máy chủ thường tạo socket, bind vào địa chỉ/cổng, listen và accept kết nối. Máy khách tạo socket rồi connect. Sau khi kết nối được thiết lập, hai phía gửi và nhận một luồng byte.
- Với UDP, ứng dụng thường tạo socket datagram và bind nếu cần nhận tại một cổng cụ thể. Ứng dụng có thể gửi bằng sendto và nhận bằng recvfrom; không có bước listen/accept hay handshake TCP.

Ví dụ Python minh họa cách tạo socket cho hai giao thức:

    import socket

    # Socket TCP: SOCK_STREAM
    tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    # Socket UDP: SOCK_DGRAM
    udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    tcp_socket.close()
    udp_socket.close()

Đoạn mã chỉ minh họa cách chọn kiểu socket; để trao đổi dữ liệu thực tế, ứng dụng còn cần địa chỉ, cổng và logic giao thức ở hai đầu. Với TCP, một lần gọi send không nhất thiết tương ứng một lần recv ở đầu kia. Với UDP, mỗi lần gửi tạo một datagram riêng, nhưng datagram vẫn có thể bị mất trên đường truyền.

## 7. Quan sát và chẩn đoán lưu lượng

Khi một ứng dụng không kết nối được, hãy xác định trước nó đang dùng TCP hay UDP, địa chỉ và cổng nào, rồi quan sát từng lớp. Một số công cụ hữu ích:

| Công cụ | Công dụng |
|---|---|
| Wireshark | Xem từng gói, đọc trường TCP/UDP, theo dõi handshake, ACK và retransmission. |
| tcpdump | Bắt gói nhanh trên máy Linux hoặc hệ thống có cài tcpdump. |
| ss | Xem socket, cổng đang lắng nghe và trạng thái kết nối trên Linux. |
| netstat hoặc Get-NetTCPConnection | Kiểm tra cổng và kết nối trên các hệ điều hành tương ứng. |

Ví dụ lệnh trên Linux:

    ss -lntup
    sudo tcpdump -nn -i any 'tcp or udp'

Trong Wireshark, có thể bắt đầu với các display filter sau:

    tcp.flags.syn == 1 && tcp.flags.ack == 0
    tcp.analysis.retransmission
    udp.port == 53

Một quy trình kiểm tra thực tế:

1. Xác nhận ứng dụng đang kết nối đúng IP, cổng và giao thức.
2. Kiểm tra máy chủ có socket đang lắng nghe trên địa chỉ/cổng mong đợi hay không.
3. Với TCP, quan sát handshake. Nếu chỉ thấy SYN được gửi lặp lại mà không có SYN-ACK, hãy kiểm tra đường mạng, firewall, địa chỉ đích và trạng thái dịch vụ.
4. Nếu TCP đã thiết lập nhưng ứng dụng vẫn chậm hoặc treo, xem retransmission, cửa sổ nhận và thời gian phản hồi của ứng dụng; handshake thành công chưa chứng minh toàn bộ giao dịch ứng dụng hoạt động đúng.
5. Với UDP, xác nhận datagram có đến máy đích và có phản hồi quay về hay không. UDP không có handshake hoặc ACK tích hợp, nên việc không thấy phản hồi không tự nó cho biết datagram bị mất ở đâu.

Các công cụ này giúp quan sát hành vi mạng, nhưng cần đối chiếu với log ứng dụng và cấu hình firewall. Một gói tin xuất hiện trên máy bắt gói chưa chắc đã được ứng dụng nhận hoặc xử lý thành công.

## 8. Chọn TCP hay UDP theo yêu cầu ứng dụng

Hãy bắt đầu từ yêu cầu của dữ liệu:

- Nếu ứng dụng cần luồng byte đầy đủ, đúng thứ tự và muốn giao thức xử lý ACK, truyền lại, flow control cùng congestion control, TCP thường là lựa chọn phù hợp.
- Nếu ứng dụng trao đổi các thông điệp độc lập, cần giảm độ trễ do thiết lập kết nối hoặc có cơ chế riêng để xử lý mất gói, UDP có thể phù hợp.
- Nếu cần các luồng tin cậy và độ trễ thiết lập thấp trên nền UDP, hãy xem xét một giao thức được thiết kế cho mục đích đó như QUIC thay vì giả định UDP tự cung cấp độ tin cậy.

TCP và UDP đều không tự mã hóa nội dung ứng dụng. Khi cần bảo mật, xác thực hoặc bảo vệ tính toàn vẹn ở cấp ứng dụng, hệ thống phải dùng TLS, DTLS hoặc cơ chế bảo mật phù hợp với giao thức đang triển khai.

## Ghi nhớ

Tầng giao vận nối ứng dụng với khả năng chuyển gói của IP. IP đưa gói đến máy; số cổng và socket giúp dữ liệu đến đúng điểm giao tiếp trên máy. TCP cung cấp luồng byte tin cậy, có thứ tự cùng các cơ chế điều khiển kết nối. UDP cung cấp datagram đơn giản, giữ ranh giới thông điệp và để ứng dụng quyết định cách xử lý mất gói, thứ tự và tắc nghẽn. Việc chọn giao thức cần dựa trên yêu cầu của ứng dụng về độ tin cậy, độ trễ, thông điệp và khả năng tự quản lý truyền tải.
