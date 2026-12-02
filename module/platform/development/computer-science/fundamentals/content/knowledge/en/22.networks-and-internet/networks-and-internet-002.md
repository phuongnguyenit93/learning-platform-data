# Phân lớp giao thức, đóng gói và mô hình TCP/IP

Khi người học mở trang `https://learn.example.org/courses/cs`, trình duyệt có thể cần tìm địa chỉ máy chủ, thiết lập kết nối, bảo vệ dữ liệu trao đổi, gửi yêu cầu HTTP và nhận phản hồi. Trong lúc ấy, máy tính có thể truyền các bit qua Wi-Fi, qua router tại nhà, qua nhiều mạng của nhà cung cấp dịch vụ rồi tới một hệ thống máy chủ. **Làm sao một ứng dụng viết bằng ngôn ngữ bậc cao có thể giao tiếp qua những công nghệ vật lý khác nhau mà không tự điều khiển từng tín hiệu điện hoặc sóng vô tuyến?**

Câu trả lời quan trọng là **phân lớp giao thức** (*protocol layering*). Mỗi lớp giải quyết một nhóm vấn đề, cung cấp dịch vụ cho lớp bên trên, và dùng cơ chế của lớp bên dưới để trao đổi dữ liệu. Trong quá trình gửi, các lớp thường **đóng gói** (*encapsulation*) dữ liệu bằng thông tin điều khiển riêng; phía nhận thực hiện các bước kiểm tra và **giải đóng gói** (*decapsulation*).

Mô hình **TCP/IP** diễn giải những vai trò cốt lõi ấy và là cách tiếp cận phù hợp để hiểu Internet. Nhưng mô hình không phải bức ảnh chính xác của mọi thiết bị: HTTPS có thể dùng HTTP/1.1 hoặc HTTP/2 trên TCP với TLS, trong khi HTTP/3 chạy trên QUIC qua UDP. VPN có thể tạo gói lồng trong gói; Wi-Fi và Ethernet có cấu trúc frame khác nhau. Vì vậy cần phân biệt **mô hình học tập, chuẩn giao thức và triển khai thực tế**.

Trong chương **Mạng và Internet** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, nội dung này liên hệ **biểu diễn thông tin bằng bit, thuật toán, cấu trúc dữ liệu, độ phức tạp**, cùng cách chương trình vận hành trên **hệ điều hành, mạng và cơ sở dữ liệu**. Ví dụ xuyên suốt là một ứng dụng học tập gửi yêu cầu tới máy chủ. Những tên miền `example.org` và địa chỉ IP trong phạm vi tài liệu được dùng **làm dữ liệu minh họa**, không chỉ một dịch vụ học tập có thật.

Sau bài học, bạn có thể:

1. Trình bày mô hình TCP/IP **bốn lớp** và biến thể **năm lớp**; so sánh cẩn thận với OSI bảy lớp.
2. Phân biệt **dữ liệu ứng dụng, transport segment/datagram, IP packet và link-layer frame**.
3. Lập vết **đóng gói ở phía gửi** và **giải đóng gói ở phía nhận**, kể cả lúc đi qua router.
4. Giải thích vai trò của **MAC, IP, port, DNS, ARP/Neighbor Discovery, TCP, UDP, TLS và HTTP**.
5. Phân tích **MTU, MSS, định tuyến, retransmission, timeout, RTT, băng thông và giới hạn độ tin cậy**.
6. Nhận ra nơi cần cơ chế **xác thực, mã hóa, transaction và idempotency** dù mạng đã vận chuyển dữ liệu thành công.
7. Xác định **lớp nào cần kiểm tra trước** khi một yêu cầu mạng bị lỗi.

## 1. Tại sao mạng máy tính cần nhiều lớp?

Nếu không phân lớp, một lập trình viên viết chức năng tải bài học có thể phải quan tâm đồng thời:

- Một bit được truyền bằng tín hiệu gì?
- Làm sao một thiết bị biết khung dữ liệu có dành cho nó?
- Làm sao tìm đường qua những mạng khác nhau?
- Làm sao chuyển dữ liệu đến đúng ứng dụng trên cùng một máy?
- Làm sao biết dữ liệu đã tới, có đúng thứ tự và còn nguyên vẹn?
- Làm sao xác thực máy chủ và bảo vệ thông tin đăng nhập?
- Làm sao diễn đạt “lấy danh sách bài học”?

Các câu hỏi khác nhau về **phạm vi trách nhiệm**. Phân lớp tổ chức chúng thành những dịch vụ có giao diện tương đối ổn định.

### 1.1. Một phép so sánh với gửi kiện hàng

Hãy hình dung gửi tài liệu:

1. Người viết tạo **nội dung**.
2. Đơn vị vận chuyển đóng thành **kiện hàng** với thông tin gửi/nhận.
3. Mạng trung chuyển chọn **đường đi** tới khu vực đích.
4. Nhân viên giao hàng xử lý **chặng cuối**.

Người viết không cần quyết định mỗi chiếc xe đi tuyến phố nào; nhân viên chặng cuối không cần đọc nội dung tài liệu. Đây chỉ là **ẩn dụ**: Internet có địa chỉ nhiều tầng, lỗi, phân mảnh và nhiều giao thức khác, không phải một hệ bưu chính duy nhất.

### 1.2. Phân lớp tạo hợp đồng dịch vụ

Một lớp cung cấp **dịch vụ** cho lớp trên, ví dụ:

- Lớp liên kết giúp chuyển một frame qua một liên kết hoặc phạm vi liên kết tương ứng.
- Lớp Internet cung cấp khả năng chuyển IP packet qua nhiều mạng.
- Lớp giao vận cho phép những đầu cuối ứng dụng trao đổi bằng TCP/UDP, với ngữ nghĩa khác nhau.
- Lớp ứng dụng quy định nội dung và ý nghĩa trao đổi.

Một dịch vụ **không tự bao gồm mọi bảo đảm**. IP vận chuyển kiểu *best effort* không đồng nghĩa gói chắc chắn tới. TCP cung cấp byte stream đáng tin cậy trong điều kiện kết nối hoạt động, nhưng không tự xác nhận một bản ghi CSDL đã commit.

### 1.3. Ưu điểm và đánh đổi

| Ưu điểm của phân lớp | Đánh đổi cần nhận biết |
| --- | --- |
| Giảm phụ thuộc trực tiếp vào công nghệ vật lý | Thêm header, xử lý và trạng thái |
| Dễ thay Ethernet bằng Wi-Fi ở một chặng | Một số tối ưu cần hiểu nhiều lớp |
| Dễ chuẩn hóa giao diện và kiểm thử | Ranh giới lý thuyết không luôn trùng triển khai |
| Cho phép nhiều ứng dụng dùng chung mạng | Có thể lặp chức năng kiểm tra/retransmission |
| Hỗ trợ tách lỗi theo phạm vi | Cần quan sát nhiều lớp để chẩn đoán đầy đủ |

**Nguyên tắc:** phân lớp là công cụ thiết kế và suy luận, không phải quy tắc cấm tuyệt đối một thành phần thực tế nhìn thông tin từ lớp khác.

## 2. Mô hình TCP/IP bốn lớp và biến thể năm lớp

Một cách trình bày phổ biến của bộ giao thức Internet chia thành **bốn lớp**:

~~~text
      Mô hình TCP/IP bốn lớp
  +----------------------------------+
  | Application                      |
  | HTTP, DNS, SMTP, SSH, ...        |
  +----------------------------------+
  | Transport                        |
  | TCP, UDP, ...                    |
  +----------------------------------+
  | Internet                         |
  | IPv4, IPv6, ICMP và cơ chế IP    |
  +----------------------------------+
  | Link / Network access            |
  | Ethernet, Wi-Fi, ...             |
  +----------------------------------+
~~~

Trong tài liệu nhập môn, lớp **Link/Network access** đôi khi được tách thành hai lớp **Data link** và **Physical** để có **mô hình năm lớp**:

~~~text
Application
Transport
Network / Internet
Data link
Physical
~~~

Cả hai là **cách phân chia để học**, không có nghĩa Internet phải có một cơ quan toàn cầu gán mọi giao thức mới vào đúng một ô duy nhất.

### 2.1. Lớp ứng dụng (*Application*)

Ứng dụng giao tiếp bằng các quy tắc như:

- `HTTP`: request/response và ý nghĩa tài nguyên web.
- `DNS`: truy vấn tên và dữ liệu liên quan tới tên miền.
- `SMTP`: chuyển thư điện tử theo mô hình giao thức tương ứng.
- `SSH`: đăng nhập/quản trị và kênh bảo vệ theo giao thức SSH.

Tầng này quan tâm **ý nghĩa thông điệp**: “lấy bài học”, “cập nhật trạng thái”, “trả lỗi xác thực”. Nó không tự quyết định tín hiệu nào được phát trên Wi-Fi.

### 2.2. Lớp giao vận (*Transport*)

Điển hình:

- **TCP:** cung cấp luồng byte có thứ tự, cơ chế retransmission, flow control và congestion control.
- **UDP:** cung cấp datagram, ít trạng thái hơn; không hứa giao hàng, đúng thứ tự hoặc retransmission.

QUIC là giao thức giao vận hiện đại **chạy trên UDP**, tự cung cấp nhiều chức năng về kết nối, độ tin cậy và bảo mật; vì vậy việc phân tầng QUIC trong một bảng TCP/IP đơn giản cần giải thích ngữ cảnh.

### 2.3. Lớp Internet (*Internet/Network*)

IPv4/IPv6 dùng địa chỉ IP và cơ chế định tuyến để chuyển **IP packet** qua nhiều mạng. Router quyết định **bước chuyển tiếp tiếp theo** dựa trên bảng định tuyến và chính sách.

IP **không đảm bảo** packet tới đích, không đảm bảo không trùng, không đảm bảo đúng thứ tự và không biến yêu cầu HTTP thành transaction.

### 2.4. Lớp liên kết (*Link*)

Lớp liên kết tổ chức việc chuyển dữ liệu trong phạm vi một liên kết/đoạn mạng cụ thể, ví dụ **Ethernet** hoặc **Wi-Fi**. Nó có thể dùng **frame**, địa chỉ lớp liên kết, phát hiện lỗi frame và quy tắc truy cập phương tiện.

Một IP packet qua nhiều chặng có thể được đặt vào **những frame khác nhau** ở các chặng khác nhau.

### 2.5. Lớp vật lý (*Physical*) trong mô hình năm lớp

Lớp vật lý biến các ký hiệu/bit thành tín hiệu điện, quang hoặc vô tuyến và ngược lại. Nó quan tâm mã hóa tín hiệu, thời gian, tốc độ truyền, cáp/ăng-ten và môi trường truyền.

**Không có khẳng định** rằng mỗi bit ở bộ nhớ ứng dụng tương ứng đúng một xung điện đơn lẻ: cơ chế mã hóa đường truyền và điều chế phức tạp hơn nhiều.

## 3. Mô hình OSI bảy lớp so với TCP/IP

Mô hình **OSI** thường chia bảy lớp: Physical, Data link, Network, Transport, Session, Presentation, Application.

| OSI | Chức năng khái niệm | Liên hệ gần đúng trong TCP/IP |
| --- | --- | --- |
| 7. Application | Giao thức ứng dụng | Application |
| 6. Presentation | Biểu diễn, mã hóa/chuyển đổi dữ liệu | Thường xử lý tại ứng dụng/thư viện |
| 5. Session | Phiên hội thoại, trạng thái trao đổi | Thường xử lý tại ứng dụng, giao thức bảo mật hoặc lớp khác |
| 4. Transport | Vận chuyển giữa các đầu cuối | Transport |
| 3. Network | Địa chỉ/định tuyến qua mạng | Internet |
| 2. Data link | Frame và liên kết cục bộ | Link |
| 1. Physical | Tín hiệu/phương tiện | Link hoặc Physical khi dùng mô hình năm lớp |

### 3.1. Không ép ánh xạ một–một

Ví dụ:

- **TLS** thực hiện bảo mật kênh cho nhiều ứng dụng. Nó thường được đặt **giữa ứng dụng và TCP** trong ngăn xếp HTTPS với HTTP/1.1 hoặc HTTP/2, nhưng không phải “một lớp 6 OSI độc lập được mọi hệ thống buộc phải dùng”.
- **DNS** là giao thức ứng dụng dù có thể dùng **UDP, TCP hoặc HTTPS** tùy phương thức.
- **HTTP/3** dùng **QUIC trên UDP**, nên không thể minh họa mọi HTTPS bằng duy nhất `HTTP → TLS → TCP → IP`.

OSI giúp phân loại vấn đề, còn TCP/IP phản ánh các bộ giao thức dùng rộng rãi trên Internet. **Mục đích là hiểu trách nhiệm, không học thuộc một bảng đối chiếu cứng**.

### 3.2. Mô hình phân lớp không phải sơ đồ triển khai

Một sản phẩm có thể tích hợp nhiều lớp trong kernel, phần cứng offload hoặc thư viện. Một firewall hoặc proxy có thể quan sát cả địa chỉ IP, port và thông tin HTTP theo quyền và khả năng giải mã của nó.

Việc một chức năng “thuộc lớp ứng dụng” theo giáo trình không bắt buộc toàn bộ mã xử lý của nó nằm trong một tiến trình ứng dụng riêng.

## 4. Protocol, service, interface và peer

Bốn khái niệm hữu ích khi đọc tài liệu mạng:

- **Protocol (giao thức):** quy tắc về định dạng và trình tự trao đổi giữa các thực thể.
- **Service (dịch vụ):** khả năng một lớp cung cấp cho lớp trên, ví dụ truyền byte stream.
- **Interface (giao diện):** cách bên dùng gọi dịch vụ, ví dụ socket API.
- **Peer (thực thể ngang hàng):** các thành phần tương ứng ở hai đầu trao đổi bằng cùng quy tắc giao thức.

~~~text
Host A                                 Host B
Application A <==== HTTP semantics ===> Application B
     |                                     |
Transport A  <==== TCP semantics =====> Transport B
     |                                     |
Internet A   <==== IP forwarding ====> Internet B
     |                                     |
Link A ---- physical hops/frames ---- Link B
~~~

Mũi tên ngang ở đây mô tả **quan hệ logic giữa peer**, không có nghĩa một byte “nhảy ngang” trực tiếp từ Application A sang Application B mà bỏ qua các tầng dưới.

### 4.1. Protocol có thể quy định nhiều hơn format

Một giao thức có thể quy định:

- Thông điệp có những trường nào.
- Khi nào được gửi thông điệp.
- Cách phản hồi, timeout, retry hoặc đóng kết nối.
- Thứ tự handshake.
- Ý nghĩa lỗi.
- Cách phát hiện phiên bản không tương thích.

Nếu chỉ biết “có header 20 byte” thì chưa hiểu đủ một giao thức.

### 4.2. Socket là interface, không phải packet

Một ứng dụng Python có thể dùng socket để gửi/nhận dữ liệu. **Socket API** là giao diện cho chương trình sử dụng chức năng mạng của OS/runtime. Socket object **không đồng nghĩa một Ethernet frame** và cũng không mặc định bảo đảm một lần `send` tương ứng một lần `recv`.

### 4.3. Điểm dịch vụ của hai lớp không có cùng định danh

Khi truyền một yêu cầu, ta có thể cần:

- Tên miền/tài nguyên HTTP để định danh mục tiêu ứng dụng.
- IP đích để định tuyến trên Internet.
- Port đích để chọn dịch vụ giao vận/endpoint.
- Địa chỉ MAC của **next hop** để chuyển frame qua liên kết Ethernet hiện tại.

Những loại định danh này **giải quyết những câu hỏi khác nhau**.

## 5. Đơn vị dữ liệu: payload, header, trailer và PDU

Khi một lớp nhận dữ liệu từ lớp trên, nó thường xem phần ấy là **payload** và thêm thông tin điều khiển.

~~~text
              +--------------------------+
Application:  |  Dữ liệu HTTP            |
              +--------------------------+

Transport:    +---------+--------------------------+
              | TCP Hdr |  Dữ liệu lớp trên        |
              +---------+--------------------------+

Internet:     +--------+---------+--------------------------+
              | IP Hdr | TCP Hdr |  Dữ liệu lớp trên        |
              +--------+---------+--------------------------+

Link:         +----------+--------+---------+----------+-------+
              | Link Hdr | IP Hdr | TCP Hdr | Payload  | FCS*  |
              +----------+--------+---------+----------+-------+

*Ví dụ frame Ethernet có FCS; không phải link format nào
 cũng có trailer hoặc những trường y hệt.
~~~

### 5.1. PDU nghĩa là gì?

**Protocol Data Unit (PDU)** là đơn vị dữ liệu được một giao thức ở một lớp trao đổi. Những tên thường gặp:

| Phạm vi | Tên thường dùng | Ví dụ |
| --- | --- | --- |
| Application | Message/request/response | HTTP request |
| TCP | Segment | TCP segment chứa một phần byte stream |
| UDP | Datagram | UDP datagram |
| IP | Packet/datagram | IPv4 packet hoặc IPv6 packet |
| Data link | Frame | Ethernet frame |
| Physical | Bit/ký hiệu/tín hiệu | Các tín hiệu được truyền |

Tên gọi **không hoàn toàn đồng nhất** trong mọi tài liệu; “packet” đôi khi được dùng chung cho nhiều tầng. Khi phân tích, nên ghi rõ **IP packet, UDP datagram hay Ethernet frame**.

### 5.2. Header chứa thông tin gì?

Tùy tầng, header có thể chứa:

- Địa chỉ nguồn/đích.
- Port nguồn/đích.
- Độ dài hoặc loại payload.
- Số thứ tự/acknowledgment.
- Cờ điều khiển.
- Trường phát hiện lỗi.

Không phải header nào cũng chứa mọi trường trên; ví dụ **TCP header có sequence number**, còn **IPv4 header có TTL**.

### 5.3. Trailer không có trong mọi lớp

Ethernet frame thường có **Frame Check Sequence (FCS)** ở cuối để phát hiện lỗi frame. Một TCP segment không có FCS Ethernet riêng; TCP có trường checksum theo thiết kế của nó. Đừng học thuộc công thức “mọi lớp đều thêm cả header và trailer”.

### 5.4. Overhead do đóng gói

Nếu dữ liệu ứng dụng dài \(P\) byte, và các header/trailer có kích thước tổng \(H\), phần byte cần truyền trong phạm vi ta đang xét là:

\[
L=P+H.
\]

Tỷ lệ payload:

\[
\eta=\frac{P}{P+H}.
\]

Với \(P=100\) byte và \(H=54\) byte, phần payload chỉ chiếm khoảng \(100/154\approx64{,}9\%\). Con số 54 ở đây là **giả định minh họa**, không tính đầy đủ mọi overhead vật lý của một liên kết cụ thể.

## 6. Đóng gói ở phía gửi: từ HTTP tới frame

Ta mô phỏng một yêu cầu HTTP/1.1 qua TLS và TCP trên IPv4/Ethernet. Đây là **một đường đi điển hình**, không phải mô tả của HTTP/3.

### 6.1. Ứng dụng xây HTTP request

~~~http
GET /courses/cs HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

Trong thông điệp HTTP thực, các dòng kết thúc bằng CRLF theo giao thức; khối trên chỉ cho người đọc thấy các trường. Nếu dùng HTTPS, thông điệp ứng dụng được truyền trong **kênh bảo vệ của TLS**.

### 6.2. TLS bảo vệ dữ liệu ứng dụng

TLS được thiết lập theo handshake trước khi truyền dữ liệu HTTP được bảo vệ. Sau khi thiết lập, nội dung HTTP thường được đóng vào **TLS records** với các cơ chế mã hóa và xác thực của phiên.

~~~text
HTTP data
    |
    v
TLS record / protected bytes
~~~

TLS có header và overhead riêng, nhưng không nên mặc định một HTTP request trùng đúng **một record TLS**.

### 6.3. TCP mang byte stream

TCP nhận các byte được ứng dụng/TLS đưa xuống, gắn thông tin giao vận như **port nguồn/đích, sequence number, acknowledgment, flags, window** rồi gửi các segment phù hợp.

Một yêu cầu HTTP có thể đi trong **nhiều TCP segment**, hoặc nhiều đoạn dữ liệu ứng dụng nhỏ có thể cùng được mang trong một segment. TCP **không bảo toàn ranh giới `send`/`recv` của ứng dụng**.

### 6.4. IPv4 mang TCP segment

Lớp IP thêm header có địa chỉ IP nguồn/đích và trường giao thức phía trên:

~~~text
[IPv4 header: src=IP_A, dst=IP_B, protocol=TCP]
[TCP header: source_port, destination_port, ...]
[TLS-protected data]
~~~

IP đích cho router biết **packet cần tiến tới host nào** ở cấp địa chỉ IP. IP không cần hiểu URL `/courses/cs`.

### 6.5. Link đặt IP packet vào frame

Trên một chặng Ethernet:

~~~text
Ethernet:
  destination MAC = MAC của next hop trên chặng này
  source MAC      = MAC của giao diện gửi ở chặng này
  EtherType       = IPv4
Payload:
  IPv4 packet chứa TCP segment và dữ liệu được bảo vệ
FCS:
  kiểm tra lỗi frame theo Ethernet
~~~

**MAC đích không nhất thiết là MAC của web server**. Nếu server ở mạng khác, host thường đóng frame tới **địa chỉ MAC của router/default gateway trên liên kết cục bộ**.

### 6.6. Bộ phận nào nhìn thấy thông tin nào?

| Thành phần | Thường cần nhìn | Không bắt buộc biết |
| --- | --- | --- |
| Ethernet switch | MAC và thông tin frame/VLAN | Nội dung JSON/HTTP |
| IP router | IP header, route, TTL/hop limit | URL ứng dụng |
| TCP endpoint | Port, sequence, ACK và byte stream | Ý nghĩa nghiệp vụ của `/courses/cs` |
| TLS endpoint | Phiên bảo mật, chứng thực, dữ liệu được bảo vệ | Route của từng router |
| HTTP server | Method, path, headers, body | Tín hiệu RF của Wi-Fi |

Trong thực tế firewall, proxy và các thiết bị mạng có thể kiểm tra nhiều tầng hơn; bảng chỉ thể hiện **trách nhiệm cơ bản của từng chức năng**.

## 7. Giải đóng gói ở phía nhận

Phía server nhận các tín hiệu qua thiết bị mạng; những tầng tương ứng kiểm tra và xử lý:

~~~text
Tín hiệu / frame đến giao diện mạng
                 |
                 v
Link: nhận frame, kiểm tra định dạng/FCS phù hợp
                 |
                 v
IP: kiểm tra IP packet, đích, trường giao thức
                 |
                 v
TCP: kiểm tra segment, đưa byte vào luồng đúng kết nối
                 |
                 v
TLS: xác thực, giải mã dữ liệu được bảo vệ
                 |
                 v
HTTP: parse request, định tuyến tới handler
                 |
                 v
Logic ứng dụng: lấy dữ liệu / gọi CSDL
~~~

### 7.1. “Giải đóng gói” không chỉ là xóa header

Mỗi tầng có thể:

- Kiểm tra độ dài và checksum.
- Từ chối packet không hợp lệ.
- Ghép dữ liệu đã đến từ nhiều segment.
- Phát hiện packet trùng hoặc không theo thứ tự trong phạm vi giao thức.
- Quản lý trạng thái kết nối.
- Áp dụng chính sách quyền.

Vì thế một frame “đã tới card mạng” **không đồng nghĩa** một HTTP request hợp lệ chắc chắn tới handler.

### 7.2. Một số packet bị xử lý ngay ở giữa đường

Router thường đọc IP header để chuyển tiếp packet, **không giải mã toàn bộ tới HTTP** rồi tạo lại HTTP request. Một số thiết bị trung gian có thể làm NAT, tunnel, firewall hoặc proxy theo chức năng; mô hình đơn giản không bao quát hết.

### 7.3. Tầng nào chịu trách nhiệm khi packet lỗi?

Nếu Ethernet frame bị phát hiện lỗi, thiết bị có thể **bỏ frame**; một số liên kết vô tuyến còn có cơ chế **phát lại ở lớp liên kết**. Nếu IP packet bị mất qua chặng khác, TCP (khi được dùng) có thể nhận diện thiếu byte và retransmit. Ứng dụng còn có thể timeout/retry khi toàn bộ thao tác thất bại.

**Nhiều lớp cùng xử lý mất mát** nhưng ở những phạm vi khác nhau. Đừng suy ra “đã có retransmission Ethernet thì TCP không cần”, hoặc “TCP thành công thì API nghiệp vụ chắc chắn đã commit”.

## 8. Lớp liên kết: Ethernet, Wi-Fi và MAC

Một frame lớp liên kết dùng để đưa dữ liệu qua một **phạm vi kết nối cục bộ** theo giao thức link cụ thể.

### 8.1. Ethernet frame ở mức khái niệm

~~~text
  +----------+----------+-----------+---------+--------+
  | Dest MAC | Src MAC  | Type/Len  | Payload | FCS    |
  +----------+----------+-----------+---------+--------+
      6 B        6 B        2 B       biến đổi   4 B
~~~

Đây là ví dụ Ethernet thông dụng **không có VLAN tag** và bỏ qua những thành phần truyền trên dây như preamble và inter-frame gap. VLAN tagging hoặc các mở rộng có thể làm cấu trúc thực khác đi.

### 8.2. MAC address có phạm vi gì?

Một địa chỉ MAC Ethernet điển hình có **48 bit** và định danh một giao diện/địa chỉ lớp liên kết trong ngữ cảnh sử dụng. Có những địa chỉ unicast, multicast, broadcast; thiết bị cũng có thể dùng **MAC ngẫu nhiên hoặc cấu hình lại**.

Vì vậy, MAC **không phải** định danh toàn cầu vĩnh viễn của người dùng, máy tính hoặc thiết bị trong mọi trường hợp.

### 8.3. Switch chuyển frame

Ethernet switch thường học sự liên quan giữa **địa chỉ MAC nguồn** và cổng/VLAN rồi dùng thông tin ấy để quyết định chuyển tiếp frame. Với đích chưa biết hoặc broadcast, nó có thể flood trong **phạm vi broadcast domain/VLAN** theo quy tắc.

Switch Ethernet hoạt động chủ yếu theo thông tin link-layer; router thực hiện quyết định chuyển tiếp theo **địa chỉ IP**. Có thiết bị tích hợp nhiều chức năng, nên nhãn phần cứng “switch” hay “router” không đủ để suy ra nó chỉ làm đúng một việc.

### 8.4. Wi-Fi không có frame y hệt Ethernet

Wi-Fi (IEEE 802.11) có cơ chế frame, điều khiển phương tiện, xác nhận/retransmission và các trường địa chỉ riêng. Giao diện Wi-Fi của máy tính có thể trình bày dữ liệu theo cách gần giống Ethernet cho các lớp trên, nhưng **frame trên sóng** không giống hệt frame Ethernet 802.3.

Trong mô hình TCP/IP, ứng dụng HTTP vẫn hoạt động trên Wi-Fi hay Ethernet vì lớp IP/transport giúp trừu tượng hóa phần khác biệt cục bộ.

### 8.5. FCS không thay TLS

CRC/FCS của Ethernet giúp **phát hiện những lỗi truyền dẫn ngẫu nhiên** trong frame theo thiết kế. Nó **không phải chữ ký mật mã**, không xác thực danh tính người gửi và không bảo vệ nội dung HTTP trên toàn đường truyền. TLS giải quyết một nhóm yêu cầu bảo mật khác.

## 9. IP: địa chỉ logic và định tuyến liên mạng

**Internet Protocol (IP)** tạo một kiểu địa chỉ và định dạng packet chung để chuyển dữ liệu giữa những mạng có công nghệ liên kết khác nhau.

### 9.1. IPv4 và IPv6

- **IPv4** sử dụng địa chỉ **32 bit**, thường ghi ở dạng bốn số thập phân phân cách bằng dấu chấm, ví dụ `192.0.2.10`.
- **IPv6** sử dụng địa chỉ **128 bit**, thường biểu diễn theo nhóm số hexadecimal, ví dụ `2001:db8::10`.

Các địa chỉ ví dụ trên thuộc **dải dành cho tài liệu**. Chúng dùng để giải thích, không phải địa chỉ cần thử kết nối trong môi trường thật.

### 9.2. Địa chỉ IP gắn với giao diện và phạm vi định tuyến

Không nên hiểu “một máy luôn có đúng một IP”. Một host có thể có:

- Nhiều giao diện mạng.
- Cả IPv4 và IPv6.
- Nhiều địa chỉ trên một giao diện.
- Địa chỉ private/nội bộ và địa chỉ public nhìn từ ngoài qua NAT.

IP xác định một đích ở **mức định tuyến**, không tự định danh một tiến trình ứng dụng hay người dùng.

### 9.3. IP packet mang gì?

IPv4 header có những trường như **source address, destination address, TTL, protocol** và độ dài. IPv6 base header có **source/destination, hop limit, next header** và các trường riêng.

Trường **Protocol** của IPv4 hoặc chuỗi **Next Header** của IPv6 giúp bên nhận xác định thành phần tiếp theo, như TCP, UDP hoặc extension header thích hợp.

### 9.4. Best effort

IP chuyển packet theo **best effort**. Packet có thể:

- Bị mất.
- Bị trùng.
- Tới khác thứ tự.
- Bị từ chối do chính sách, tuyến đường hoặc giới hạn tài nguyên.

Địa chỉ hợp lệ và route tồn tại **không phải bảo đảm giao hàng**. Nếu ứng dụng cần độ tin cậy, phải dựa vào tầng giao vận/giao thức ứng dụng cung cấp bảo đảm cần thiết.

### 9.5. TTL và Hop Limit

IPv4 có **Time To Live (TTL)**; IPv6 có **Hop Limit**. Trong định tuyến thông thường, router giảm giá trị theo quy tắc để ngăn packet đi vòng mãi. Khi hop limit/TTL bị tiêu thụ tới mức phải loại packet, router có thể gửi thông báo ICMP thích hợp, tùy tình huống và chính sách.

TTL của IP không phải **thời gian sống của bản ghi DNS cache**; cùng viết tắt TTL nhưng **ý nghĩa khác nhau**.

## 10. CIDR, subnet và chọn next hop

Host cần biết đích có nằm trên phạm vi liên kết trực tiếp thích hợp hay phải gửi qua **router/gateway**.

### 10.1. Prefix CIDR

Ví dụ:

~~~text
Máy A:       192.0.2.10/24
Đích B:      192.0.2.20
Gateway G:   192.0.2.1
Đích C:      198.51.100.7
~~~

Với ví dụ prefix `192.0.2.0/24`, A và B nằm trong cùng prefix IPv4. C nằm ngoài prefix đó. Tuy nhiên, quyết định thực tế còn phụ thuộc **bảng định tuyến và cấu hình giao diện**, không chỉ so sánh một prefix duy nhất.

Các địa chỉ này dùng để minh họa phép tính, không phải cấu hình router thật.

### 10.2. Lựa chọn tuyến theo bảng định tuyến

Một bảng định tuyến trừu tượng:

~~~text
Destination prefix     Next hop         Interface
192.0.2.0/24           directly connected   eth0
198.51.100.0/24        192.0.2.254       eth0
0.0.0.0/0              192.0.2.1         eth0
~~~

Nếu packet tới `198.51.100.7`, tuyến thứ hai phù hợp cụ thể hơn mặc định. Nhiều hệ dùng **longest-prefix match** để chọn tuyến phù hợp với prefix dài nhất, cùng những chính sách/quy tắc bổ sung.

### 10.3. Default route

`0.0.0.0/0` trong ví dụ IPv4 là **default route** khi không có tuyến cụ thể hơn theo cách chọn phù hợp. Với IPv6, default route thường ghi `::/0`.

Không có default route thích hợp hoặc chính sách định tuyến cần thiết, host có thể **không biết gửi packet tới đâu** dù bản thân DNS đã phân giải được tên.

### 10.4. Routing không phải chỉ giải bài toán đường đi ngắn nhất

Trong thực tế, định tuyến phụ thuộc prefix, metric, chính sách, giao thức quảng bá tuyến, khả năng truy cập và nhiều ràng buộc. Thuật toán đồ thị như **đường đi ngắn nhất** là một nền tảng hữu ích, nhưng một router Internet không đơn giản luôn chọn đường có ít hop nhất cho mọi packet.

### 10.5. Địa chỉ đích IP thường không đổi tại mỗi hop

Trên một đường đi bình thường **không NAT/tunnel**, địa chỉ IP nguồn/đích của packet thường được giữ qua các router, trong khi **link-layer frame bị thay** ở từng chặng. Một số trường IP như TTL/hop limit thay đổi.

Nếu có **NAT** hoặc tunnel, địa chỉ/định dạng có thể được biến đổi theo chức năng trung gian. Vì vậy hãy nêu rõ giả thiết trước khi nói “IP không bao giờ đổi”.

## 11. ARP và Neighbor Discovery: tìm địa chỉ next hop

Host có IP đích và biết nên gửi ra giao diện nào, nhưng khi dùng Ethernet nó vẫn cần **địa chỉ lớp liên kết** phù hợp cho frame trên chặng hiện tại.

### 11.1. ARP đối với IPv4 trên Ethernet

**Address Resolution Protocol (ARP)** giúp ánh xạ một **địa chỉ IPv4 của một neighbor trên liên kết** sang địa chỉ MAC tương ứng trong môi trường hỗ trợ ARP.

~~~text
Máy A: "Ai đang có IPv4 192.0.2.1?"
                 |
                 v
         ARP request trên LAN
                 |
                 v
Gateway: "192.0.2.1 ở MAC-G"
                 |
                 v
Máy A lưu mapping trong ARP/neighbor cache
                 |
                 v
Gửi Ethernet frame có đích MAC-G
~~~

Đây là sơ đồ giản lược của ARP request/reply. Những chính sách bảo mật và hành vi cache có thể khác nhau.

### 11.2. Khi server ở ngoài subnet

Nếu A cần tới IP của web server ở xa, A thường **không ARP tìm MAC của web server**. Nó tìm MAC của **next-hop router** trên liên kết hiện tại, rồi đưa IP packet chứa **đích cuối** vào frame gửi tới router ấy.

~~~text
IP destination:      IP_SERVER
Ethernet destination: MAC_GATEWAY
~~~

Hai đích khác nhau vì **IP xử lý đích liên mạng**, còn MAC trong frame phục vụ **chặng cục bộ**.

### 11.3. IPv6 dùng Neighbor Discovery

IPv6 thường dùng **Neighbor Discovery (ND/NDP)** dựa trên ICMPv6 với các message như Neighbor Solicitation và Neighbor Advertisement. Nó làm nhiều việc liên quan đến neighbor, phát hiện router và các chức năng khác theo chuẩn.

Không nên nói **“IPv6 cũng dùng ARP y hệt IPv4”**. IPv6 có cơ chế riêng, và các thông điệp Neighbor Discovery có quy tắc bảo vệ/giới hạn phạm vi của chúng.

### 11.4. Address resolution là vấn đề khác DNS

- **DNS:** hỏi dữ liệu liên quan đến tên như `learn.example.org`, thường để tìm IP đích.
- **ARP/NDP:** giải quyết việc giao tiếp với **neighbor** ở phạm vi mạng cục bộ bằng thông tin lớp liên kết.

DNS không trực tiếp trả “MAC của server ở châu lục khác” để host dùng xuyên nhiều router.

### 11.5. Cache vừa tăng tốc vừa có thời gian sống

Một host có thể cache mapping neighbor để tránh lặp lại các bước tìm địa chỉ. Cache có **cơ chế hết hạn/xác minh** theo hệ thống. Một entry cũ hoặc thông tin giả mạo có thể gây sự cố kết nối hay tấn công trong môi trường thiếu bảo vệ.

Đừng nhầm **ARP cache** với **DNS cache** hay **CPU cache**: chúng lưu những loại thông tin khác nhau.

## 12. Qua hai router: packet và frame thay đổi ra sao?

Hãy xét ba liên kết giả định:

~~~text
Host A ---- Ethernet LAN 1 ---- Router R1
                                  |
                              Link WAN 2
                                  |
                               Router R2
                                  |
                             Ethernet LAN 3
                                  |
                               Server B
~~~

Ta giả định **không có NAT, tunnel, fragment hoặc proxy**. A gửi một IPv4 packet tới B.

### 12.1. Chặng A → R1

~~~text
Ethernet frame (LAN 1)
  src MAC = MAC_A
  dst MAC = MAC_R1_on_LAN1
  payload = IPv4 packet

IPv4 packet
  src IP = IP_A
  dst IP = IP_B
  TTL = 64 (giá trị minh họa)
~~~

Router R1 nhận frame gửi tới giao diện của mình, xử lý IP packet, chọn chặng tiếp.

### 12.2. Chặng R1 → R2

R1 **không mang nguyên Ethernet header của LAN 1** sang WAN 2. Nó tạo cách đóng gói theo **giao thức liên kết của WAN 2**, sau khi xử lý IP theo quy tắc định tuyến:

~~~text
Link-2 frame/encapsulation
  src/dst link address hoặc trường tương ứng của WAN 2
  payload = IPv4 packet đã được forward

IPv4:
  src IP = IP_A
  dst IP = IP_B
  TTL = 63
~~~

Trong IPv4, router phải xử lý những trường header bị ảnh hưởng, ví dụ **header checksum** khi TTL thay đổi. Với IPv6, không có header checksum trong base header tương đương.

### 12.3. Chặng R2 → B

Tới LAN 3, R2 đóng gói IP packet vào một **Ethernet frame mới**:

~~~text
Ethernet frame (LAN 3)
  src MAC = MAC_R2_on_LAN3
  dst MAC = MAC_B
  payload = IPv4 packet

IPv4:
  src IP = IP_A
  dst IP = IP_B
  TTL = 62
~~~

### 12.4. Bảng so sánh

| Thuộc tính | A→R1 | R1→R2 | R2→B |
| --- | --- | --- | --- |
| IP nguồn | IP_A | IP_A | IP_A |
| IP đích | IP_B | IP_B | IP_B |
| TTL IPv4 minh họa | 64 | 63 | 62 |
| Frame header | Ethernet LAN 1 | Theo WAN 2 | Ethernet LAN 3 |
| Link destination | MAC_R1 | Next hop của link 2 | MAC_B |

Nếu có **NAT**, địa chỉ/port IP có thể bị biến đổi. Nếu có **VPN/tunnel**, một packet có thể được bọc trong packet khác, làm khái niệm “IP nguồn/đích” cần nêu rõ là **header trong hay header ngoài**.

### 12.5. Router thường không cần biết HTTP path

R1 và R2 trong sơ đồ chuyển packet dựa trên routing/policy. Chúng không cần đọc `GET /courses/cs` để tìm đường. Một **HTTP reverse proxy** thì khác: nó có thể kết thúc TLS, hiểu URL và chuyển request tới backend. Router và proxy đều là thiết bị/phần mềm trung gian, nhưng **vai trò không giống nhau**.

### 12.6. Liên hệ thuật toán đồ thị

Định tuyến có thể được mô hình hóa bằng:

- Đồ thị đỉnh là router/mạng.
- Cạnh là liên kết.
- Trọng số là metric/policy tương ứng.

Các thuật toán như Dijkstra hoặc Bellman–Ford có vai trò trong những giao thức/khái niệm định tuyến nhất định. Tuy nhiên, không được khẳng định toàn Internet dùng **một thuật toán tìm đường ngắn nhất toàn cục**, vì định tuyến liên miền còn chịu chính sách và giao thức khác.

## 13. TCP: luồng byte đáng tin cậy có thứ tự

**Transmission Control Protocol (TCP)** cung cấp cho ứng dụng một **byte stream hai chiều**, với cơ chế thiết lập kết nối, số thứ tự, xác nhận, phát lại, điều khiển luồng và điều khiển tắc nghẽn.

### 13.1. TCP kết nối hai endpoint

Một endpoint TCP thường được nhận diện bằng **địa chỉ IP và port** trong ngữ cảnh mạng tương ứng:

~~~text
Client
  IP_A:ephemeral_port
         |
       TCP connection
         |
Server
  IP_B:443
~~~

Port `443` thường dùng cho HTTPS, nhưng dịch vụ có thể được cấu hình port khác. Việc port 443 mở **không tự chứng minh TLS đúng hoặc máy chủ đáng tin**.

### 13.2. Bắt tay ba bước

Một kết nối TCP thông thường được thiết lập bằng **three-way handshake**:

~~~text
Client                         Server
   |                              |
   | --------- SYN -------------> |
   | <------ SYN + ACK ---------- |
   | --------- ACK -------------> |
   |                              |
   |       Trao đổi byte stream   |
~~~

Sơ đồ chỉ biểu diễn trình tự chính; TCP thực có sequence number, option và trạng thái phức tạp hơn. Không có bảo đảm rằng mạng luôn thành công sau ba packet: packet handshake có thể mất và phải xử lý retransmission/timeout.

### 13.3. Sequence number và ACK

TCP đánh số **vị trí byte trong stream**, cho phép phát hiện những byte chưa được xác nhận hoặc đến không đúng thứ tự. ACK thông thường **xác nhận đã nhận liên tục đến một vị trí theo ngữ nghĩa sequence number**, không phải một xác nhận nghiệp vụ rằng HTTP handler đã ghi CSDL.

~~~text
Sender:   bytes [0..999] ---->
Receiver: nhận đủ các byte
Receiver: ACK vị trí tiếp theo 1000
~~~

Đây là mô hình minh họa; sequence number thực sử dụng không gian số hữu hạn với quy tắc wraparound và nhiều tùy chọn.

### 13.4. Retransmission

Nếu segment mất, TCP có thể **phát lại dữ liệu chưa được xác nhận** dựa trên timer/ACK và các cơ chế khôi phục mất gói. Điều này giúp ứng dụng thấy **byte stream không bị thiếu và đúng thứ tự**, khi kết nối tiếp tục hoạt động đúng.

Nhưng TCP **không bảo đảm kết nối tồn tại mãi**. Sau những lỗi mạng hoặc timeout kéo dài, kết nối có thể bị báo hỏng; ứng dụng phải quyết định cách phục hồi và có gửi lại request nghiệp vụ hay không.

### 13.5. Flow control và congestion control

Hai mục tiêu khác nhau:

- **Flow control:** tránh gửi nhanh hơn khả năng nhận/buffer của bên nhận, thường dùng advertised receive window.
- **Congestion control:** tránh đẩy quá nhiều dữ liệu vào mạng gây tắc nghẽn, dựa vào phản hồi và thuật toán cụ thể.

Một ứng dụng có thể đang chờ không phải do CPU yếu mà vì **receive window, congestion window, RTT hoặc mất gói**.

### 13.6. TCP không có ranh giới message

Nếu chương trình gửi:

~~~text
send("HELLO")
send("WORLD")
~~~

receiver có thể nhận:

~~~text
"HELLOWORLD"
~~~

hoặc chia thành nhiều lần `recv`:

~~~text
"HE"
"LLOW"
"ORLD"
~~~

Trong cả hai trường hợp, **thứ tự byte vẫn được bảo toàn**. Ứng dụng phải tự xây **message framing**, ví dụ trường độ dài hoặc delimiter được escape đúng.

### 13.7. `send` thành công nghĩa là gì?

Một lời gọi `send` có thể báo đã chấp nhận một số byte vào buffer của hệ thống theo API, **không chứng minh peer đã xử lý chúng**, cũng không bảo đảm toàn bộ buffer đã được gửi trong một lần. API TCP có thể gửi **ít hơn số byte yêu cầu**; `sendall` trong Python cố gửi hết hoặc báo lỗi, nhưng ngay cả thành công cũng **không đồng nghĩa transaction phía server đã commit**.

### 13.8. Kết thúc kết nối

TCP có các cơ chế đóng kết nối như FIN và RST; một bên có thể **đóng chiều gửi** trong khi chiều nhận vẫn có ý nghĩa theo quy tắc TCP. Đóng socket không tự hoàn tác những request đã đi qua kết nối.

**Điểm mấu chốt:** TCP giải quyết tính đúng của **byte stream giữa endpoint TCP**, không thay thế các bất biến nghiệp vụ của ứng dụng.

## 14. UDP và QUIC: khi datagram khác stream

**User Datagram Protocol (UDP)** cung cấp những datagram có port nguồn/đích và checksum theo quy tắc giao thức. UDP đơn giản hơn TCP ở chỗ **không tự thiết lập kết nối đáng tin cậy với thứ tự byte stream, không tự retransmit và không tự congestion control như TCP**.

### 14.1. Một lần gửi UDP tạo datagram logic

~~~text
Ứng dụng: gửi datagram D1
             |
             v
UDP header + payload của D1
             |
             v
IP packet(s) theo quy tắc kích thước/mạng
~~~

UDP giữ **ranh giới datagram** ở giao diện nhận khi datagram được giao; nếu buffer nhận quá nhỏ, API có thể cắt/truncate và báo theo quy tắc nền tảng. Một datagram **có thể bị mất hoặc không đến đúng thứ tự** so với datagram khác.

### 14.2. Vì sao dùng UDP?

UDP phù hợp khi giao thức phía trên muốn **tự quyết định độ tin cậy, timeout hoặc thứ tự**, hoặc khi dữ liệu có tính thời gian thực, chẳng hạn một số ứng dụng âm thanh/video và truy vấn nhỏ.

Không nên kết luận “UDP luôn nhanh hơn TCP”: hiệu năng phụ thuộc workload, giao thức phía trên, mất gói, congestion control, MTU và hệ thống.

### 14.3. QUIC chạy trên UDP

QUIC sử dụng UDP làm lớp mang, rồi cung cấp các chức năng như:

- Thiết lập kết nối và bảo vệ bằng cơ chế gắn với TLS 1.3.
- Quản lý stream.
- Độ tin cậy cho các stream phù hợp.
- Congestion control và khôi phục mất gói.
- Hỗ trợ thay đổi đường mạng/kết nối theo cơ chế giao thức.

Do đó **“UDP không đáng tin cậy” không suy ra “HTTP/3 không đáng tin cậy”**. HTTP/3 dùng QUIC để cung cấp những ngữ nghĩa cần thiết.

### 14.4. TCP và QUIC không hoán đổi đơn giản ở mọi API

QUIC không phải “TCP header đặt trong UDP”. Nó có wire format, connection identifier và cách quản lý stream/handshake riêng. Ứng dụng dùng HTTP/3 có thể vẫn nhận các HTTP request/response quen thuộc, nhưng tầng truyền bên dưới khác đáng kể.

### 14.5. DNS và UDP

Nhiều truy vấn DNS truyền thống dùng **UDP port 53**, nhưng DNS cũng hỗ trợ **TCP**, và những cơ chế như DNS over TLS/HTTPS có đường vận chuyển khác. Không nên nói “DNS luôn dùng UDP” hay “UDP chỉ dành cho video”.

## 15. Port, socket và phân phối dữ liệu tới đúng tiến trình

Địa chỉ IP giúp dữ liệu tới **host/giao diện đích** theo định tuyến. Nhưng cùng một host có thể đang có web server, mail server và nhiều dịch vụ khác. **Port** giúp tầng giao vận phân biệt endpoint.

### 15.1. Port có bao nhiêu bit?

TCP và UDP dùng trường **port 16 bit**, nên giá trị có thể từ 0 tới 65535, nhưng **ý nghĩa/cách sử dụng** của các port do giao thức và OS quy định; không phải mọi giá trị đều được phép dùng trong mọi ngữ cảnh.

Ví dụ thường gặp:

| Giao thức/dịch vụ | Port điển hình | Ghi chú |
| --- | ---: | --- |
| HTTP trên TCP | 80 | Có thể cấu hình khác |
| HTTPS qua TCP | 443 | HTTP/1.1 hoặc HTTP/2 với TLS, tùy thương lượng |
| HTTPS HTTP/3 trên QUIC/UDP | 443 | Port UDP, cơ chế và cấu hình tùy triển khai |
| DNS truyền thống | 53 | UDP và TCP đều được dùng |
| SSH | 22 | Theo cấu hình triển khai |

**Cùng số port trên TCP và UDP không phải cùng một endpoint giao vận.**

### 15.2. Client dùng ephemeral port

Khi mở một kết nối TCP đi tới server `203.0.113.10:443`, OS thường chọn một **source port tạm thời** theo cấu hình:

~~~text
Client: 192.0.2.20:52840   --TCP-->   Server: 203.0.113.10:443
~~~

Số 52840 chỉ là ví dụ; khoảng cấp phát port và chính sách tái sử dụng thay đổi theo OS.

### 15.3. 5-tuple

Một luồng giao tiếp TCP/IP thường được nhận diện bằng:

~~~text
(source IP,
 source port,
 destination IP,
 destination port,
 transport protocol)
~~~

Nó hữu ích khi mô tả connection tracking và phân biệt nhiều kết nối. Thực tế có thêm **network namespace, interface, IPv6 scope, NAT, socket options** và những yếu tố khác; 5-tuple là mô hình nền tảng, không phải khóa đủ cho mọi cấu trúc OS.

### 15.4. Server lắng nghe một port

Server có thể **bind/listen** trên một port rồi chấp nhận nhiều TCP connection từ các client khác nhau. Cùng một port server, các kết nối có thể được phân biệt theo IP/port phía client và ngữ cảnh.

Không phải “một port chỉ phục vụ một request tại một thời điểm”.

### 15.5. Port không có nghĩa port đang chạy ứng dụng dự kiến

Nếu có dữ liệu tới port 443, điều đó chưa chứng minh peer là web server HTTPS hợp lệ. Client cần **thương lượng giao thức, xác minh danh tính TLS khi áp dụng, và kiểm tra response theo ứng dụng**.

### 15.6. NAT/PAT

Một thiết bị NAT có thể thay đổi **địa chỉ IP**, và với PAT/NAPT cũng có thể thay đổi **port** trên đường đi để nhiều host nội bộ dùng chung một địa chỉ public:

~~~text
Inside A 10.0.0.10:50001 --+
                            +-- NAT --> 198.51.100.2:61001
Inside B 10.0.0.11:50001 --+           198.51.100.2:61002
~~~

Địa chỉ trong sơ đồ chỉ minh họa. NAT thường duy trì **trạng thái ánh xạ** để phản hồi quay về đúng endpoint. Có nhiều kiểu NAT với quy tắc và thời gian sống khác nhau.

**NAT không đồng nghĩa firewall bảo mật**. Nó thay đổi địa chỉ/port và có thể ảnh hưởng khả năng kết nối trực tiếp; chính sách lọc truy cập phải được đánh giá riêng.

## 16. DNS: từ tên miền tới dữ liệu địa chỉ

Người dùng thường biết **tên miền**, còn bộ định tuyến IP xử lý **địa chỉ IP**. DNS cung cấp hệ thống đặt tên và truy vấn bản ghi phân tán.

### 16.1. Một truy vấn địa chỉ

~~~text
Ứng dụng cần learn.example.org
          |
          v
Resolver / cache cục bộ
          |
     nếu chưa có thông tin đủ mới
          v
DNS recursive resolver
          |
   tương tác với hệ thống DNS
          |
          v
Kết quả: A hoặc AAAA ... (nếu tồn tại)
          |
          v
Ứng dụng chọn địa chỉ/đường kết nối
~~~

Sơ đồ không khẳng định resolver phải gửi query mới qua mạng **mỗi lần**: thông tin có thể được cache, có thể có nhiều địa chỉ, và cách hệ thống chọn IPv4/IPv6 phụ thuộc chính sách.

### 16.2. Một số loại bản ghi

| Bản ghi | Dùng để biểu diễn | Lưu ý |
| --- | --- | --- |
| `A` | Địa chỉ IPv4 | Có thể có nhiều bản ghi |
| `AAAA` | Địa chỉ IPv6 | Có thể cùng tồn tại với A |
| `CNAME` | Tên alias tới một tên khác theo quy tắc DNS | Không phải chỉ định MAC |
| `MX` | Máy chủ nhận mail cho domain | Dùng trong trao đổi mail |
| `TXT` | Dữ liệu văn bản theo ứng dụng | Nhiều trường hợp sử dụng |
| `NS` | Name server có thẩm quyền cho vùng/tên theo quy tắc | Liên quan phân cấp DNS |

### 16.3. TTL của DNS cache

DNS record có TTL phục vụ **chính sách cache** của DNS. Nó khác với IPv4 TTL/IPv6 Hop Limit giảm khi đi qua router.

~~~text
DNS TTL = khoảng cho phép cache record theo cơ chế DNS
IP TTL  = giới hạn vòng đời packet theo hop/chuyển tiếp
~~~

Nếu thay địa chỉ server, nhiều resolver/client có thể vẫn sử dụng thông tin **đã cache** trong khoảng phù hợp. Vì vậy cập nhật DNS không tự bảo đảm mọi client chuyển sang địa chỉ mới ngay tại cùng một giây.

### 16.4. DNS không chứng minh máy chủ đáng tin

Nhận được IP từ DNS **không tự chứng minh** endpoint là đúng server có thẩm quyền với dữ liệu nhạy cảm. HTTPS cần **xác minh TLS certificate và tên máy chủ** theo mô hình tin cậy, cùng các cơ chế bảo mật ứng dụng khác.

DNSSEC bảo vệ **tính xác thực/toàn vẹn của dữ liệu DNS trong phạm vi và giả thiết triển khai**, nhưng không thay thế TLS để mã hóa nội dung HTTP; DNS over HTTPS/TLS bảo vệ **kênh tới resolver** theo giao thức, không tự làm mọi bản ghi trả về đều đúng với chính sách DNSSEC.

### 16.5. DNS over UDP, TCP và HTTPS

Các biến thể có thể gồm:

- DNS truyền thống qua UDP/TCP.
- DNS over TLS (DoT).
- DNS over HTTPS (DoH).

Nếu dùng DoH, bản thân việc tra DNS có thể **trở thành một yêu cầu HTTPS** tới resolver được chọn. Vì vậy không nên cho rằng “DNS luôn chạy trước mọi TLS/HTTP trong toàn hệ thống”: quan hệ thực tế có bootstrap/cache và phụ thuộc cấu hình.

## 17. TLS: bảo vệ kênh, không thay cho định tuyến

**Transport Layer Security (TLS)** là tập giao thức bảo mật để bảo vệ trao đổi giữa các endpoint theo những hợp đồng như **confidentiality, integrity và peer authentication**.

### 17.1. TLS thường nằm ở đâu?

Với HTTPS dùng HTTP/1.1 hoặc HTTP/2 trên TCP:

~~~text
HTTP message
    |
    v
TLS handshake / protected application data
    |
    v
TCP byte stream
    |
    v
IP packets
    |
    v
Link frames
~~~

Với HTTP/3, bảo mật được **tích hợp trong QUIC** dựa trên TLS 1.3, thay vì cùng một stack TCP/TLS như trên.

### 17.2. Một TLS handshake làm gì?

Tùy phiên bản/cấu hình, handshake giúp các bên:

- Thương lượng các tham số được hỗ trợ.
- Xác thực máy chủ bằng chứng chỉ theo chuỗi tin cậy và tên đích.
- Thiết lập bí mật dùng để bảo vệ dữ liệu.
- Cung cấp bằng chứng mật mã cần thiết để tránh bên ngoài tùy ý sửa dữ liệu được bảo vệ mà không bị phát hiện.

**TLS phiên bản, cơ chế handshake và chế độ tái sử dụng phiên** ảnh hưởng độ trễ và bảo đảm; không nên khẳng định tất cả TLS handshake cần đúng một số RTT cố định.

### 17.3. Certificate và hostname verification

Khi kết nối tới `learn.example.org`, client phải kiểm tra chứng chỉ và danh tính theo chính sách tin cậy được cấu hình. “Có một certificate” **không đủ** nếu certificate không phù hợp với hostname hoặc không được chấp nhận theo chuỗi tin cậy.

Bỏ qua bước xác minh chứng chỉ để “sửa lỗi kết nối” có thể làm ứng dụng dễ bị giả mạo máy chủ.

### 17.4. TLS bảo vệ những gì?

TLS có thể bảo vệ **nội dung ứng dụng giữa hai TLS endpoint**, nhưng một số metadata ở tầng dưới vẫn cần thiết cho định tuyến, chẳng hạn IP, port, kích thước và timing có thể bị quan sát theo các điều kiện mạng. TLS không tự xóa mọi metadata.

Nếu có reverse proxy kết thúc TLS, dữ liệu được giải mã **tại proxy**; từ proxy tới backend là **một chặng tin cậy khác** cần chính sách bảo vệ riêng.

### 17.5. TLS không giải quyết logic nghiệp vụ

Một request được mã hóa và xác thực đúng vẫn có thể:

- Thiếu quyền truy cập bài học.
- Gửi dữ liệu không hợp lệ.
- Đăng ký trùng.
- Bị xử lý hai lần do retry.
- Ghi transaction thất bại.

**Bảo mật kênh** và **đúng đắn của ứng dụng** là hai lớp trách nhiệm khác nhau.

## 18. HTTP/1.1, HTTP/2 và HTTP/3 trên các tầng bên dưới

HTTP là họ giao thức ứng dụng để trao đổi **request/response** và metadata tài nguyên. Các phiên bản hiện đại có nhiều cách biểu diễn và vận chuyển khác nhau.

### 18.1. Một request/response ở mức ý nghĩa

~~~http
GET /courses/cs HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"course":"cs","lessons":12}
~~~

Đoạn trình bày được giản lược để minh họa **ngữ nghĩa**; một thông điệp HTTP/1.1 trên dây còn phải tuân thủ framing, CRLF và các quy tắc header/body. HTTP/2 và HTTP/3 dùng **framing nhị phân** và cơ chế nén header khác; không phát nguyên văn dòng `GET ... HTTP/1.1` như cùng định dạng trên wire.

### 18.2. HTTP/1.1 qua TCP

HTTP/1.1 thường dùng TCP. Có thể duy trì kết nối để phục vụ nhiều request theo quy tắc; cách xử lý request đồng thời và pipelining có những giới hạn thực tế.

Khi dùng HTTPS, TLS bảo vệ dữ liệu được vận chuyển qua TCP.

### 18.3. HTTP/2

HTTP/2 cho phép **multiplex nhiều stream logic** trên một kết nối, thường chạy trên TCP với TLS khi dùng HTTPS trên Internet. HTTP/2 còn có cơ chế frame nhị phân và nén header.

Vì các HTTP/2 stream dùng **chung một TCP byte stream** trong mô hình phổ biến, mất một đoạn TCP có thể làm chậm việc cung cấp dữ liệu tới các stream khác trên cùng kết nối ở tầng TCP (*transport head-of-line blocking*).

### 18.4. HTTP/3 và QUIC

HTTP/3 sử dụng QUIC trên UDP. QUIC cung cấp nhiều stream với cơ chế khôi phục mất dữ liệu tương ứng, giúp tránh một số dạng head-of-line blocking **giữa các stream** ở tầng transport mà HTTP/2/TCP có thể gặp.

Không nên diễn giải “HTTP/3 không bao giờ bị chậm vì mất gói”: congestion control, packet loss, handshake và tải server vẫn ảnh hưởng hiệu năng.

### 18.5. Vì sao cùng một URL có thể dùng nhiều stack?

~~~text
HTTPS + HTTP/1.1:
  HTTP/1.1 -> TLS -> TCP -> IP -> Link

HTTPS + HTTP/2:
  HTTP/2   -> TLS -> TCP -> IP -> Link

HTTPS + HTTP/3:
  HTTP/3   -> QUIC/TLS -> UDP -> IP -> Link
~~~

Cách client chọn phụ thuộc **khả năng hỗ trợ, thông tin quảng bá, chính sách, mạng và thương lượng giao thức**. Không thể nhìn URL `https://...` mà kết luận chắc chắn TCP được dùng ở mọi lần truy cập.

### 18.6. HTTP status khác trạng thái của TCP

- TCP kết nối thành công: tầng vận chuyển hoạt động tới mức thiết lập kết nối.
- TLS xác thực thành công: phiên bảo mật được thiết lập theo chính sách.
- HTTP `200 OK`: server trả status ở tầng HTTP.
- Nghiệp vụ đăng ký thành công bền vững: phụ thuộc **hợp đồng API và CSDL**.

Một HTTP response thành công **không tự chứng minh** các side effect ở dịch vụ downstream đã hoàn tất, trừ khi API quy định và triển khai đúng bảo đảm đó.

## 19. Lập vết toàn bộ một lượt truy cập HTTPS

Tưởng tượng học viên truy cập:

~~~text
https://learn.example.org/courses/cs
~~~

Giả sử trình duyệt chọn **HTTP/2 trên TLS và TCP qua IPv4**, máy chủ ở mạng khác, không có proxy HTTP và không có cache nội dung đủ để trả lời ngay. Một đường đi khái niệm:

~~~text
1. Browser đọc URL và chính sách kết nối.
                |
                v
2. Tìm IP: cache/hosts/resolver/DNS theo cấu hình.
                |
                v
3. Chọn route và next hop trên mạng cục bộ.
                |
                v
4. Tìm địa chỉ MAC của next hop nếu cần ARP.
                |
                v
5. Thiết lập TCP tới IP_SERVER:443.
                |
                v
6. TLS handshake; xác minh danh tính server.
                |
                v
7. HTTP/2 gửi request trên kênh bảo vệ.
                |
                v
8. TCP chia byte thành segment; IP đóng packet;
   mỗi link gửi frame phù hợp qua các hop.
                |
                v
9. Server nhận, giải đóng gói, parse HTTP.
                |
                v
10. Handler xác thực/phân quyền, đọc dữ liệu.
                |
                v
11. Server trả HTTP response; luồng phản hồi
    được đóng gói và định tuyến trở lại.
                |
                v
12. Browser xác thực/giải mã, parse, render UI.
~~~

### 19.1. Đây không phải mười hai bước cứng trong mọi lần tải

Những ngoại lệ thường gặp:

- Browser đã cache DNS.
- Kết nối TCP/TLS cũ được **reuse**, không cần handshake mới.
- Kết nối dùng IPv6.
- HTTP/3 dùng QUIC/UDP.
- CDN hoặc reverse proxy phục vụ response.
- Cache trình duyệt/Service Worker có thể trả nội dung mà không gửi request mạng cùng kiểu.
- Máy chủ có thể thực hiện nhiều truy vấn DB hoặc gọi dịch vụ ngoài.

Một mô hình tốt phải cho biết **giả thiết đang xét**, không coi ví dụ là trình tự bắt buộc.

### 19.2. Cùng nội dung, nhiều “địa chỉ”

| Tầng/giai đoạn | Thông tin đích | Vai trò |
| --- | --- | --- |
| Ứng dụng | `https://learn.example.org/courses/cs` | Tài nguyên, scheme, hostname và path |
| DNS | `learn.example.org` | Lấy các bản ghi cần thiết để tìm endpoint |
| Internet | `IP_SERVER` | Định tuyến packet tới IP đích |
| Transport | `IP_SERVER:443/TCP` | Đúng dịch vụ giao vận theo ví dụ |
| Link đầu tiên | `MAC_GATEWAY` | Đưa frame tới router tại LAN |
| HTTP server | Path `/courses/cs` | Chọn handler/tài nguyên ứng dụng |

Mỗi định danh tồn tại vì **một câu hỏi khác**. Không nên hỏi “IP của URL là gì?” mà bỏ qua trường hợp một tên có nhiều IP, một IP phục vụ nhiều hostname hoặc một request được phục vụ bởi proxy/CDN.

### 19.3. Hai hướng truyền đều được đóng gói

Không chỉ request: response cũng được tạo ở ứng dụng server rồi **đóng gói xuống các tầng** và **giải đóng gói lên các tầng** tại client.

~~~text
Client request: Application ↓ Transport ↓ IP ↓ Link
Server receive: Link ↑ IP ↑ Transport ↑ Application

Server response: Application ↓ Transport ↓ IP ↓ Link
Client receive: Link ↑ IP ↑ Transport ↑ Application
~~~

Mũi tên chỉ **luồng xử lý logic của dữ liệu**, không nhất thiết một packet đi đúng một lần qua mọi chức năng ở mỗi thiết bị trung gian.

### 19.4. Router thường thay link header, không tạo lại HTTP

Ở đường truyền không có proxy/tunnel, router nhận frame, xử lý thông tin IP và gửi packet trong frame mới của **chặng tiếp theo**. Tên miền và nội dung HTTP không cần được router giải mã.

### 19.5. Kết nối tới IP không đồng nghĩa xác thực tên miền

Nếu DNS trả một địa chỉ và TCP bắt tay thành công, client vẫn phải kiểm tra **danh tính peer qua TLS** để bảo vệ HTTPS. Một máy có thể nhận kết nối trên IP:port nhưng không có quyền đại diện cho hostname yêu cầu.

## 20. MTU, MSS và tại sao dữ liệu phải được chia nhỏ

Không thể giả định bất kỳ lượng byte nào từ ứng dụng cũng trở thành **một packet duy nhất**. Mỗi công nghệ liên kết có giới hạn kích thước frame/payload, và một đường đi có thể có giới hạn hiệu dụng của nó.

### 20.1. MTU

**Maximum Transmission Unit (MTU)** là giới hạn kích thước của đơn vị dữ liệu tầng trên mà một liên kết/giao diện có thể chuyển theo cách định nghĩa của nó.

Trên Ethernet phổ biến, **IP MTU 1500 byte** nghĩa là **Ethernet payload mang IP packet** có kích thước tối đa 1500 byte trong cấu hình đó. Không có nghĩa frame Ethernet toàn bộ, kể cả header/FCS/preamble, chỉ dài 1500 byte.

### 20.2. Một Ethernet frame thông thường

Với Ethernet không VLAN tag:

~~~text
Ethernet header:  14 byte
IP packet:      1500 byte (tối đa trong ví dụ)
Ethernet FCS:      4 byte
-------------------------
Frame:           1518 byte
~~~

Con số 1518 chưa tính **preamble/SFD, inter-frame gap** và những thành phần vật lý khác. Ethernet frame có quy tắc **kích thước tối thiểu** và có thể có **padding** khi payload ngắn.

### 20.3. MSS của TCP

**Maximum Segment Size (MSS)** dùng để biểu thị kích thước tối đa **phần dữ liệu TCP** trong segment theo thỏa thuận và các giới hạn phù hợp. Nó **không tính TCP/IP headers**.

Ví dụ trong những điều kiện giản lược:

\[
MSS=MTU-H_{IP}-H_{TCP}.
\]

Với:

- Ethernet IP MTU 1500 byte.
- IPv4 header cơ sở 20 byte, không có IP options.
- TCP header cơ sở 20 byte, không có TCP options.

ta có:

\[
MSS=1500-20-20=1460\ \text{byte}.
\]

Với IPv6 base header 40 byte và TCP header 20 byte, nếu cũng dùng MTU 1500 và không có extension/options làm thay đổi điều kiện:

\[
MSS=1500-40-20=1440\ \text{byte}.
\]

Đây là **ví dụ tính dung lượng payload**, không phải giá trị MSS mọi kết nối bắt buộc sử dụng. Tùy các tùy chọn, tunnel và cấu hình đường đi, giới hạn hiệu dụng có thể thấp hơn.

### 20.4. TLS làm payload ứng dụng nhỏ hơn

Nếu dữ liệu HTTP được mã hóa thành TLS record, một phần byte TCP mang **overhead TLS** chứ không phải nội dung HTTP gốc. Không nên lấy “TCP MSS = 1460” để kết luận mọi TCP segment luôn mang **đúng 1460 byte JSON**.

### 20.5. Nhìn bằng bảng kích thước

| Thành phần minh họa | Byte |
| --- | ---: |
| IP packet tối đa theo MTU ví dụ | 1500 |
| IPv4 base header | 20 |
| TCP base header | 20 |
| TCP payload lớn nhất theo phép tính giản lược | 1460 |
| Ethernet header | 14 |
| Ethernet FCS | 4 |
| Ethernet frame tối đa theo sơ đồ này | 1518 |

Giới hạn ở các lớp được đo trên **những phạm vi byte khác nhau**, nên không thể so số mà không nói đang tính **frame, packet, segment hay payload**.

## 21. Phân mảnh IP và Path MTU Discovery

Nếu một IP packet lớn hơn MTU đường đi, phải có chiến lược phù hợp: **giảm kích thước, chia dữ liệu ở endpoint hoặc xử lý fragment theo quy tắc giao thức**.

### 21.1. IPv4 và phân mảnh

Trong IPv4, packet có thể được phân mảnh theo các quy tắc liên quan đến MTU, cờ DF và chức năng router/host. Khi được phân mảnh, **đích** thực hiện lắp lại packet theo cơ chế IPv4.

Fragmentation có thể gây overhead và khi **một fragment mất**, packet gốc không được phục hồi đầy đủ theo cách thông thường. Nhiều mạng/cấu hình cố tránh phân mảnh ở giữa đường.

### 21.2. IPv6 và phân mảnh

Router IPv6 **không phân mảnh packet đang chuyển tiếp** như cơ chế IPv4 truyền thống. Nếu packet quá lớn, router có thể bỏ packet và gửi **ICMPv6 Packet Too Big** phù hợp. **Nguồn gửi**, nếu cần, mới dùng cơ chế fragmentation extension header của IPv6.

Vì vậy câu “router ở mọi mạng sẽ tự cắt gói cho vừa” là sai, đặc biệt với IPv6.

### 21.3. Path MTU

**Path MTU (PMTU)** là giới hạn kích thước packet mà đường đi có thể chuyển mà không cần phân mảnh ngoài những cơ chế được phép, theo cách định nghĩa và tình trạng đường đi.

Một path từ host đến server đi qua:

~~~text
Link 1 MTU 1500
Link 2 MTU 1400
Link 3 MTU 1500
~~~

Trong trường hợp giản lược không có tunnel và các yếu tố khác, PMTU bị giới hạn bởi **chặng nhỏ nhất: 1400 byte**.

### 21.4. PMTUD

**Path MTU Discovery (PMTUD)** sử dụng các phản hồi/cơ chế giao thức để tìm kích thước phù hợp. Nếu những phản hồi cần thiết như ICMP Packet Too Big bị chặn không đúng, ứng dụng có thể gặp hiện tượng **gói nhỏ hoạt động nhưng gói lớn bị kẹt**, đôi khi gọi là một dạng PMTU black hole.

Không nên “sửa” sự cố bằng cách tắt toàn bộ ICMP một cách tùy tiện: nhiều chức năng mạng phụ thuộc các thông điệp điều khiển phù hợp.

### 21.5. UDP datagram lớn

Một ứng dụng UDP gửi datagram lớn không có bảo đảm datagram sẽ đi qua mọi link. Các giao thức trên UDP như QUIC có cơ chế điều chỉnh kích thước packet/path theo chuẩn. Khi thiết kế giao thức UDP tùy biến, cần kiểm soát **kích thước thông điệp, MTU, mất gói và phân mảnh**, không chỉ kiểm tra `sendto` có trả về thành công hay không.

## 22. TCP byte stream và ranh giới message ứng dụng

TCP cung cấp **byte stream có thứ tự**, không cung cấp “một bản ghi JSON cho mỗi lần `recv`”.

### 22.1. Phản ví dụ

Sender thực hiện hai lần gửi:

~~~text
send(b"HELLO")
send(b"WORLD")
~~~

Receiver có thể đọc:

~~~text
recv -> b"HELLOWORLD"
~~~

hoặc:

~~~text
recv -> b"HE"
recv -> b"LLOWO"
recv -> b"RLD"
~~~

Một chương trình server sai có thể dùng:

~~~python
# Phản mẫu nếu yêu cầu nhận chính xác một message.
data = sock.recv(1024)
process_one_message(data)
~~~

Một lời gọi `recv(1024)` chỉ yêu cầu **tối đa 1024 byte theo hợp đồng socket**, có thể trả ít hơn, hoặc trả `b""` khi peer đóng theo điều kiện thích hợp. Nó không biết message logic dài bao nhiêu.

### 22.2. Cách tạo ranh giới: length prefix

Một thiết kế đơn giản:

~~~text
4 byte độ dài big-endian | N byte payload
-----------------------+-------------------------
        length=N       |  nội dung ứng dụng
~~~

Lưu ý cần quy định:

- Độ dài là **số byte**, không phải số ký tự Unicode.
- Endianness.
- Giới hạn N để tránh cấp phát vô hạn.
- Encoding payload.
- Cách xử lý kết nối đóng nửa chừng.
- Kiểm tra định dạng và quyền nội dung.

### 22.3. Hàm đọc đúng số byte

~~~python
import struct


MAX_MESSAGE_BYTES = 1024 * 1024  # 1 MiB, giới hạn ví dụ


def read_exact(sock, size: int) -> bytes:
    if size < 0:
        raise ValueError("Kích thước âm")
    chunks: list[bytes] = []
    remaining = size

    while remaining:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("Kết nối đóng trước khi nhận đủ byte")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)


def read_message(sock) -> bytes:
    header = read_exact(sock, 4)
    (length,) = struct.unpack("!I", header)

    if length > MAX_MESSAGE_BYTES:
        raise ValueError("Message vượt giới hạn")

    return read_exact(sock, length)
~~~

`!I` nghĩa là số nguyên không dấu 32-bit ở **network byte order** (big-endian) trong API `struct`. Đoạn này minh họa framing cho một **socket TCP kiểu blocking**; mã production cần thêm **deadline/timeout, giới hạn số client, xử lý lỗi và lifecycle**.

### 22.4. Hàm tạo message

~~~python
import struct


def encode_message(payload: bytes) -> bytes:
    if len(payload) > MAX_MESSAGE_BYTES:
        raise ValueError("Message vượt giới hạn")
    return struct.pack("!I", len(payload)) + payload


packet = encode_message("Xin chào".encode("utf-8"))
assert struct.unpack("!I", packet[:4])[0] == len(packet) - 4
~~~

Tên biến `packet` trong ví dụ là **một frame ở tầng ứng dụng**, không nhất thiết trùng **một IP packet**. Khi đặt tên trong code thật, dùng `message_bytes` có thể giúp tránh nhầm lẫn tầng.

### 22.5. Không phải HTTP/2, HTTP/3 cần tự viết framing như trên

HTTP/2 và HTTP/3 có **framing của chính giao thức**. Lập trình viên dùng HTTP library thường không phải tự gắn 4 byte length vào body HTTP. Ví dụ length-prefix chỉ dành cho **giao thức ứng dụng tùy biến** xây trên TCP byte stream.

## 23. Độ trễ, băng thông, RTT và throughput

Một request chậm không nhất thiết do thuật toán server chậm. Có các thành phần:

- Phân giải tên.
- Thiết lập kết nối và handshake bảo mật.
- Thời gian truyền.
- Thời gian chờ phản hồi theo **round-trip time (RTT)**.
- Mất gói/retransmission.
- Tắc nghẽn và flow control.
- Xếp hàng ở các thiết bị và server.
- Thời gian xử lý ứng dụng/DB.

### 23.1. Latency và bandwidth

- **Latency:** độ trễ để một sự kiện/tín hiệu/dữ liệu đi tới trạng thái cần thiết, tùy cách đo.
- **Bandwidth:** khả năng truyền dữ liệu của liên kết hoặc đường truyền trong một đơn vị thời gian.
- **Throughput:** tốc độ dữ liệu/công việc thực sự hoàn tất.
- **Goodput:** tốc độ dữ liệu **hữu ích** ở phạm vi đo, không tính retransmission/overhead tương ứng.

Một đường truyền tốc độ cao vẫn có thể có **RTT lớn**; việc truyền một request nhỏ tới server xa có thể vẫn chậm dù payload chỉ vài trăm byte.

### 23.2. Transmission delay

Giả sử gửi \(B\) bit trên liên kết có tốc độ \(R\) bit/giây, thời gian lý tưởng chỉ để đưa bit lên liên kết:

\[
T_{\text{transmission}}=\frac{B}{R}.
\]

Ví dụ gửi \(8{,}000{,}000\) bit qua liên kết 10 Mb/s (đơn vị SI):

\[
T=\frac{8{,}000{,}000}{10{,}000{,}000}=0.8\ \text{giây}.
\]

Đây **chưa** gồm propagation delay, queueing, handshake, retransmission hoặc overhead.

### 23.3. RTT

**Round-trip time** là khoảng thời gian cho một trao đổi khứ hồi theo cách đo. RTT của kết nối không cố định trong mọi thời điểm, và ping ICMP **không nhất thiết** đại diện chính xác cho độ trễ ứng dụng HTTP (đường đi, ưu tiên xử lý và giao thức khác nhau).

Một thao tác ứng dụng phải chờ nhiều **vòng trao đổi tuần tự** có thể tốn nhiều RTT dù mỗi message rất nhỏ.

### 23.4. Bandwidth-delay product

Lượng dữ liệu đang ở trạng thái “trên đường” cần thiết để tận dụng tốc độ liên kết trong mô hình đường truyền liên tục được minh họa bằng:

\[
BDP=R\cdot RTT,
\]

với \(R\) tính bằng byte/giây nếu muốn kết quả là byte.

Ví dụ \(R=10\) Mb/s và \(RTT=0.06\) giây:

\[
BDP=\frac{10{,}000{,}000\cdot0.06}{8}
=75{,}000\ \text{byte}.
\]

Nếu cửa sổ truyền hiệu dụng quá nhỏ so với BDP và không có ràng buộc khác, throughput có thể bị giới hạn bởi số byte được phép “đang bay”. Nhưng BDP **không bảo đảm** đạt đúng tốc độ danh nghĩa: còn packet loss, congestion control, server, mạng và overhead.

### 23.5. Ảnh hưởng của request tuần tự

Giả sử ứng dụng gọi 20 API **tuần tự**, mỗi call cần chờ một lượt mạng có độ trễ đáng kể. Dù CPU chỉ xử lý vài mili-giây, tổng độ trễ có thể lớn.

Các hướng cân nhắc:

- Gộp nhiều yêu cầu hợp lệ vào một API.
- Dùng kết nối được reuse.
- Gửi song song những request **độc lập**.
- Cache có điều kiện đúng.
- Đặt tài nguyên gần người dùng bằng CDN khi phù hợp.

**Không thể song song hóa tùy tiện** những thao tác có quan hệ phụ thuộc hoặc tác dụng phụ phải tuần tự theo nghiệp vụ.

### 23.6. Giới hạn của so sánh Big-O

Trong thuật toán, xử lý \(n\) bài học bằng vòng lặp có thể là \(O(n)\). Nếu mỗi lượt gây một HTTP request tới server xa, chi phí **network RTT/queue** có thể chi phối. Một phiên bản cũng \(O(n)\) nhưng batch dữ liệu có thể chạy nhanh hơn nhiều.

Do đó phân tích hiệu năng hệ thống phải kết hợp **độ phức tạp tính toán và mô hình chi phí truyền thông**.

## 24. Độ tin cậy theo từng lớp và nguyên lý end-to-end

Một câu hỏi quan trọng là: **lớp nào có thể xác nhận một kết quả đã hoàn thành?**

### 24.1. Những phạm vi bảo đảm khác nhau

| Tầng/sự kiện | Điều có thể biết | Không thể tự suy ra |
| --- | --- | --- |
| Giao diện link gửi frame | Đã đưa frame vào chức năng truyền ở chặng | Frame đã tới ứng dụng cuối |
| Router forward IP packet | Đã chọn/gửi chặng tiếp theo | Server đã nhận/parse HTTP |
| TCP ACK | Byte đã được endpoint TCP xác nhận theo quy tắc | Handler đã commit CSDL |
| TLS record được xác thực | Dữ liệu phù hợp phiên bảo mật | Người dùng có quyền thực hiện nghiệp vụ |
| HTTP response | Server gửi trạng thái ứng dụng | Mọi dịch vụ liên quan đã đồng bộ, trừ khi hợp đồng quy định |
| DB transaction commit | Thay đổi đạt cam kết theo DBMS và cấu hình | Client đã nhận phản hồi hoặc email đã gửi |

Đây là nguyên tắc **không gán cho tầng dưới những bảo đảm mà chỉ tầng trên có thể định nghĩa/kiểm chứng**.

### 24.2. TCP ACK không phải business ACK

Nếu server TCP đã ACK một số byte, điều đó không phải bằng chứng rằng **server đã chấm bài**, bởi dữ liệu có thể vẫn ở buffer của OS hoặc chưa được ứng dụng xử lý.

Ứng dụng cần message phản hồi/tra cứu kết quả theo **hợp đồng của API** để biết trạng thái nghiệp vụ.

### 24.3. Timeout là trạng thái chưa biết

Client gửi:

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Content-Type: application/json

{"attempt_id":"A-123","answers":["A","C"]}
~~~

Nếu client timeout, những tình huống có thể là:

1. Request chưa tới server.
2. Server đã nhận nhưng chưa xử lý xong.
3. Server đã commit kết quả nhưng phản hồi bị mất.
4. Server đã trả lỗi nhưng client không nhận được.

Vì vậy **timeout không đồng nghĩa “chưa ghi”**.

### 24.4. Retry có thể tạo tác dụng phụ trùng

Nếu client gửi lại `POST` không có cơ chế chống trùng, server có thể tạo **hai lần nộp bài** hoặc **tính phí hai lần**. TCP retransmission trong một kết nối khác với việc **ứng dụng chủ động gửi lại request**; tầng ứng dụng phải kiểm soát việc lặp tác dụng phụ.

### 24.5. Idempotency key

Một API có thể gắn một ID ổn định:

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: A-123
Content-Type: application/json

{"attempt_id":"A-123","answers":["A","C"]}
~~~

`Idempotency-Key` ở đây là **ví dụ thiết kế API**, không có nghĩa mọi server HTTP tự hiểu/cung cấp đúng một cơ chế xử lý. Server cần lưu/tìm kết quả theo key và bảo đảm **transaction, phân quyền, giới hạn thời gian, kiểm tra payload** phù hợp.

### 24.6. Delivery không tương đương exactly-once execution

Ngay cả khi tầng truyền giúp dữ liệu tới, một ứng dụng có thể crash sau commit trước phản hồi. Hệ thống **at-least-once delivery** có thể phải xử lý thông điệp trùng; cách đạt một lần tác dụng phụ nghiệp vụ thường đòi **ID, deduplication và transaction** tại nguồn có thẩm quyền.

## 25. Bảo mật nhiều lớp: phát hiện lỗi khác xác thực mật mã

Mạng có nhiều phép “kiểm tra tính đúng” với ý nghĩa khác nhau.

### 25.1. Ethernet FCS/CRC

FCS giúp phát hiện nhiều lỗi truyền dẫn ngẫu nhiên trên frame. Nó **không xác thực người gửi về mặt mật mã**, không chứng minh payload do server tin cậy tạo.

### 25.2. TCP/UDP checksum

Checksum của các giao thức giao vận được thiết kế để **phát hiện lỗi dữ liệu nhất định**. Nó không thay thế các cơ chế integrity có xác thực mật mã.

Ngay cả khi checksum hợp lệ, payload vẫn có thể là một yêu cầu sai quyền hoặc dữ liệu ác ý.

### 25.3. TLS

TLS bảo vệ dữ liệu ứng dụng trong phạm vi **TLS endpoints** và việc xác minh danh tính cấu hình đúng. Tuy nhiên nó không tự xác thực người dùng vào ứng dụng nếu ứng dụng chưa có cơ chế đăng nhập/phân quyền thích hợp.

~~~text
Link checksum -> phát hiện lỗi frame theo link
TCP checksum  -> phát hiện lỗi theo giao vận
TLS           -> bảo vệ dữ liệu/kênh với xác thực mật mã
Application   -> xác thực người dùng và phân quyền nghiệp vụ
~~~

Các chức năng này có thể bổ trợ nhau, không được coi là một chức năng duy nhất.

### 25.4. HTTPS không bảo vệ toàn bộ metadata

Trong một kết nối HTTPS, router vẫn cần biết **địa chỉ IP** và có thể nhìn những đặc điểm mạng khác. Mức độ ẩn tên máy chủ, nội dung handshake và metadata tùy TLS/QUIC và những công nghệ như ECH nếu được hỗ trợ.

Không nên nói “HTTPS khiến mọi thứ trên đường truyền đều vô hình” hoặc “HTTPS tự ẩn địa chỉ IP đích”.

### 25.5. Proxy và trust boundary

Nếu doanh nghiệp dùng proxy terminate TLS để kiểm tra nội dung, kết nối client→proxy và proxy→server/backend có thể là **hai phạm vi bảo mật khác nhau**.

Ứng dụng phải biết:

- Endpoint TLS cuối cùng ở đâu?
- Ai có quyền đọc nội dung sau giải mã?
- Header proxy nào được tin và header nào do client tự đặt?
- Có áp dụng mTLS hoặc xác thực service-to-service khi cần không?

### 25.6. Không trộn xác thực máy chủ với xác thực người dùng

TLS server authentication trả lời “đang giao tiếp với endpoint có danh tính được chấp nhận theo chính sách hay không”. Token/session ứng dụng trả lời “ai đang yêu cầu và có quyền gì”.

Một client HTTPS kết nối tới server đúng **vẫn có thể gửi yêu cầu không được phép**. Cần kiểm tra phân quyền ở **server trên dữ liệu có thẩm quyền**.

## 26. Hệ điều hành và socket API: ứng dụng nhìn thấy gì?

Ứng dụng phần lớn không trực tiếp tạo Ethernet frame. Nó gọi **API mạng của runtime/hệ điều hành**, rồi hệ thống xử lý những tầng bên dưới.

### 26.1. Chu trình TCP client trừu tượng

~~~text
resolve hostname / obtain addresses
             |
             v
create socket
             |
             v
connect to IP:port
             |
             v
write/read byte stream
             |
             v
close / shutdown theo hợp đồng
~~~

Một ứng dụng hiện đại thường dùng **HTTP library** thay vì viết lại toàn bộ DNS, TLS, HTTP framing và connection pooling.

### 26.2. Ví dụ Python TCP client tới loopback

~~~python
import socket


def request_line_on_loopback(port: int) -> bytes:
    # Chỉ là ví dụ giao tiếp với một server thử nghiệm
    # đang lắng nghe trên máy cục bộ; không tự tạo server.
    with socket.create_connection(
        ("127.0.0.1", port),
        timeout=3.0,
    ) as conn:
        conn.settimeout(3.0)
        conn.sendall(b"PING\n")

        # Không phải giao thức HTTP; chỉ đọc tối đa
        # 64 byte phản hồi theo thỏa thuận thử nghiệm.
        return conn.recv(64)
~~~

Ví dụ chỉ hoạt động nếu có **dịch vụ được xây để hiểu `PING\n`** tại port đó. `recv(64)` có thể trả ít byte hơn 64 và không phải hàm đọc đủ một message trừ khi giao thức định nghĩa điều đó.

**Không đưa đoạn mã này lên mạng công cộng để gửi tới một port ngẫu nhiên.** Nó minh họa ranh giới socket, không phải client sản phẩm.

### 26.3. Blocking, nonblocking và async

Một socket ở chế độ blocking có thể khiến thread chờ tới khi có dữ liệu, kết nối thất bại hoặc đạt timeout theo API. Nonblocking socket và event loop cho phép một thread điều phối nhiều connection dựa trên thông báo readiness.

Điều đó nối với chương **Hệ điều hành**: tiến trình và thread có thể **Ready, Running hoặc Waiting** khác nhau theo I/O.

### 26.4. Một lần `sendall` không bằng một lần `recv`

Vì TCP là byte stream:

- `sendall` cố gửi toàn bộ buffer bằng nhiều thao tác nếu cần.
- `recv(n)` có thể trả một phần byte sẵn có.
- Ứng dụng cần framing hoặc giao thức chuẩn để biết đã nhận đủ request/response.

Đừng xem `recv(4096)` tương đương “đọc một JSON hoàn chỉnh”.

### 26.5. Close, half-close và kết nối lỗi

TCP hỗ trợ quy tắc đóng chiều gửi/nhận và hủy kết nối. Một chương trình phải đóng socket đúng lifetime của nó, xử lý exception/timeout và không tự suy ra rằng đóng kết nối **hủy các tác dụng phụ đã thực hiện tại server**.

### 26.6. Thư viện cấp cao có thêm nhiều trạng thái

HTTP client thường quản lý:

- DNS cache.
- Connection pool và keep-alive.
- TLS session.
- Cookie.
- Redirect.
- Proxy.
- Timeout theo pha.
- Retry theo chính sách.

Những chức năng ấy **không tự tồn tại với cùng ngữ nghĩa** nếu tự tạo một raw TCP socket. Hiểu phân lớp giúp biết nên dùng API nào và vì sao một lời gọi cấp cao có thể phát sinh nhiều packet.

## 27. Gỡ lỗi mạng theo lớp: kiểm tra ở đâu trước?

Khi học viên báo “không tải được bài”, câu trả lời **“Internet lỗi”** quá mơ hồ. Một phương pháp tốt là xác định **lớp xảy ra thất bại đầu tiên có bằng chứng**.

### 27.1. Cây câu hỏi chẩn đoán

~~~text
Không mở được https://learn.example.org
             |
             v
Thiết bị có liên kết mạng hoạt động?
  | Không --> kiểm tra Wi-Fi/cáp/adapter/switch/AP
  | Có
  v
Có IP, prefix, route phù hợp?
  | Không --> địa chỉ, DHCP, gateway, VPN, routing
  | Có
  v
Tên miền phân giải đúng theo kỳ vọng?
  | Không --> DNS resolver/cache/record
  | Có
  v
Có đường tới endpoint và port?
  | Không --> route/firewall/NAT/service listening
  | Có
  v
TLS handshake và certificate hợp lệ?
  | Không --> hostname/trust chain/time/TLS config
  | Có
  v
HTTP trả status/headers/body gì?
  | Lỗi --> auth, API, proxy, backend
  | Thành công nhưng UI sai
  v
Kiểm tra JavaScript, dữ liệu, cache và nghiệp vụ
~~~

Sơ đồ **không bắt buộc** mọi lớp được kiểm tra tuần tự từng lần: nhiều công cụ kiểm tra nhiều lớp, và không phải kết nối nào cũng dùng TCP/TLS. Nhưng nó giúp tránh sửa tầng sai.

### 27.2. Các quan sát thường gặp

| Triệu chứng | Nhóm nguyên nhân cần kiểm tra | Không nên kết luận vội |
| --- | --- | --- |
| Wi-Fi mất kết nối | Liên kết, AP, cấu hình radio | DNS chắc chắn sai |
| Host không có route | Cấu hình IP/gateway, VPN | Server HTTP chắc chắn hỏng |
| DNS trả NXDOMAIN | Tên/bản ghi/zone hoặc resolver theo ngữ cảnh | TCP port 443 chắc chắn đóng |
| TCP connect timeout | Đường mạng, lọc, server, congestion | Chắc chắn do server từ chối kết nối |
| TCP connection refused | Endpoint phản hồi từ chối hoặc cơ chế liên quan | DNS chắc chắn không hoạt động |
| TLS certificate error | Trust chain, hostname, hạn dùng, cấu hình | Bỏ xác minh là cách sửa an toàn |
| HTTP 401/403 | Authentication/authorization theo API | Packet bị mất |
| HTTP 404 | Route/tài nguyên không tìm thấy theo ứng dụng | DNS không phân giải được |
| HTTP 500/503 | Lỗi server/phụ thuộc hoặc không sẵn sàng | CPU client thiếu tốc độ |
| Response timeout | Có thể nghẽn I/O, DB, mạng, proxy... | Transaction chắc chắn chưa commit |
| Tải dữ liệu lớn thất bại | MTU/PMTUD, timeout, giới hạn body, backend | Chỉ cần tăng tốc độ CPU |

HTTP status chỉ có ý nghĩa khi **đã nhận một HTTP response hợp lệ**; các lỗi DNS/TCP/TLS có thể khiến không có status HTTP nào.

### 27.3. Quan sát địa chỉ và route

Trên môi trường thích hợp, các công cụ như:

~~~text
ip addr
ip route
ping <IP>
traceroute <destination>
~~~

có thể hỗ trợ kiểm tra địa chỉ, route và đường đi. Đây là các **tên lệnh tham khảo theo môi trường Unix-like**, không phải yêu cầu chạy chúng trong quy trình viết bài.

Trên Windows có các công cụ tương đương hoặc gần tương đương như `ipconfig`, `route print`, `ping` và `tracert`. Cú pháp, quyền và kết quả phụ thuộc hệ điều hành.

**Ping không thành công không chứng minh TCP/HTTPS chắc chắn không thể kết nối**, vì ICMP có thể bị lọc hoặc ưu tiên khác.

### 27.4. Quan sát DNS

~~~text
nslookup learn.example.org
dig learn.example.org A
dig learn.example.org AAAA
~~~

Các công cụ này có thể kiểm tra những record/trả lời DNS theo resolver được dùng. Nhưng:

- DNS response có thể đến từ cache.
- Ứng dụng có thể dùng resolver/DoH riêng.
- Máy chủ có nhiều IP tùy vị trí, thời gian hoặc cân bằng tải.
- Kết quả truy vấn DNS không tự chứng minh HTTPS server hợp lệ.

### 27.5. Quan sát HTTP/TLS

~~~text
curl -I https://learn.example.org/
curl -v https://learn.example.org/
~~~

Đây là **ví dụ cú pháp công cụ**, không thực hiện kết nối trong bài. `-I` yêu cầu HTTP HEAD theo hành vi curl, có thể có quy tắc/khác biệt từ server so với GET. `-v` hiển thị thông tin trao đổi và cấu hình TLS ở mức phù hợp, nhưng **không nên đưa log chứa token/cookie nhạy cảm** lên tài liệu công khai.

### 27.6. Packet capture

Wireshark hoặc công cụ packet capture có thể quan sát:

- Ethernet/Wi-Fi/IP/TCP/UDP headers trong phạm vi bắt được.
- SYN/SYN-ACK/ACK của TCP.
- Retransmission hoặc dấu hiệu mất gói.
- DNS queries/responses chưa mã hóa phù hợp.
- TLS handshake metadata không bị mã hóa theo phiên/cấu hình.

**Payload HTTPS thường được mã hóa** và không tự hiển thị như JSON rõ ràng. Chỉ thu thập lưu lượng **trên hệ thống hoặc mạng bạn có quyền quản trị/được phép phân tích**, tránh ghi lại thông tin riêng tư không cần thiết.

### 27.7. Các trường nên nhìn trong packet capture

| Câu hỏi | Trường hoặc bằng chứng |
| --- | --- |
| Có tới đúng host không? | Destination IP, routing path |
| Có tới đúng dịch vụ không? | TCP/UDP destination port |
| Packet đi chặng nào? | Link-layer next hop, MAC khi phù hợp |
| TCP có bắt tay thành công? | SYN, SYN-ACK, ACK |
| Dữ liệu có mất/chờ? | Sequence/ACK, retransmission, RTT |
| Có lỗi MTU? | ICMP Packet Too Big/fragmentation theo ngữ cảnh |
| TLS có lỗi? | Handshake/alert và kết quả kiểm tra certificate |
| HTTP trả gì? | Status/body ở endpoint hoặc log ứng dụng khi được phép |

### 27.8. Traceroute không luôn cho bản đồ đầy đủ

Traceroute dựa trên các phản hồi điều khiển và chính sách mạng cụ thể. Một router không trả phản hồi **không đồng nghĩa packet dữ liệu không thể đi qua nó**. Các chặng ẩn, cân bằng tải và đường đi bất đối xứng có thể làm kết quả không trực quan.

### 27.9. Đừng sửa bảo mật để che lỗi lớp dưới

Các “cách sửa nhanh” nguy hiểm:

- Tắt kiểm tra chứng chỉ TLS.
- Mở firewall mọi cổng mà không biết yêu cầu.
- Tắt toàn bộ ICMP.
- Bật shell command với dữ liệu người dùng không kiểm soát.
- Gửi lại request ghi liên tục khi timeout mà không có idempotency.

Chẩn đoán tốt phải làm rõ **nguyên nhân và ranh giới trách nhiệm**, không đánh đổi tính đúng/bảo mật lấy một phép thử tạm thời.

## 28. Tunnel, VPN, proxy và những ngăn xếp lồng nhau

Mô hình “Application→TCP→IP→Ethernet” là điểm bắt đầu, nhưng một số hệ thống thêm **những lớp đóng gói lồng**.

### 28.1. IP-in-IP và tunnel

Một tunnel có thể đặt **IP packet bên trong** một packet khác:

~~~text
Outer IP header
    |
    +-- Tunnel-specific header (nếu có)
          |
          +-- Inner IP packet
                |
                +-- TCP/UDP + application data
~~~

Đầu ngoài dùng để định tuyến tới **tunnel endpoint**; đầu trong dùng cho đường mạng logic bên trong. Khi nói đến `destination IP` cần nêu rõ là **đích của inner hay outer packet**.

### 28.2. VPN là tập nhiều thiết kế

Một VPN có thể cung cấp kênh bảo vệ hoặc mạng logic qua Internet, sử dụng những giao thức và cách đóng gói khác nhau.

**Không phải mọi VPN đều cùng tầng, cùng mức bảo mật hoặc cùng mô hình route**. Một VPN có thể đổi default route, ảnh hưởng DNS resolver và MTU hiệu dụng. Khi gỡ lỗi, cần biết lưu lượng nào đi vào tunnel và lưu lượng nào đi trực tiếp.

### 28.3. Proxy HTTP/TLS

Một **forward proxy** có thể đứng giữa client và Internet theo chính sách. Một **reverse proxy** có thể đứng trước các backend, thực hiện TLS termination, load balancing hoặc kiểm tra request.

~~~text
Client --HTTPS--> Reverse proxy --HTTP/HTTPS--> Backend
~~~

Nếu proxy kết thúc TLS, **hai kết nối là hai phiên bảo vệ/đường truyền khác nhau**. HTTP response từ backend có thể được proxy sửa hoặc tổng hợp theo hợp đồng.

### 28.4. NAT làm thay đổi header nhưng không phải proxy ứng dụng

NAT thường biến đổi trường địa chỉ/port IP/transport. Một HTTP proxy có thể hiểu method, path và header HTTP. Hai vai trò khác nhau dù có thể cùng hiện diện trên một thiết bị.

### 28.5. Load balancer

Load balancer có thể hoạt động ở những mức:

- Chọn backend bằng thông tin kết nối/IP/port.
- Đọc thông tin HTTP và định tuyến theo hostname/path.
- Kết thúc TLS hoặc chuyển tiếp TLS tùy cấu hình.

Không được giả định “load balancer luôn nhìn thấy body HTTPS” hoặc “mọi load balancer đều chỉ chuyển packet IP”.

### 28.6. Hậu quả với MTU

Khi tunnel thêm outer header, phần **không gian dành cho payload bên trong** có thể nhỏ hơn. Một hệ thống trước đây truyền IP packet 1500 byte bình thường có thể cần điều chỉnh **PMTU/MSS** sau khi bật VPN.

Đó là ví dụ vì sao phân lớp giúp dự đoán lỗi nhưng cũng cần hiểu **đóng gói nhiều lần**.

## 29. Case study: người học nộp bài qua HTTPS

Ta xây dựng một tình huống xuyên suốt: người học mở trang khóa học, trả lời câu hỏi và nhấn nút **Nộp bài**. Mục tiêu nghiệp vụ là mỗi `attempt_id` được ghi nhận đúng một kết quả theo quy tắc.

### 29.1. Thành phần

~~~text
Browser
   |
   | HTTPS request
   v
Wi-Fi / Ethernet
   |
   v
Default gateway / ISP / routers
   |
   v
Edge proxy / load balancer (nếu có)
   |
   v
Application server
   |
   +----> Database
   |
   +----> Grading queue (nếu xử lý bất đồng bộ)
   |
   v
HTTP response
~~~

Sơ đồ chỉ là thiết kế minh họa; một hệ thống thật có thể dùng CDN, WAF, nhiều datacenter, IPv6 và HTTP/3.

### 29.2. Phần việc mỗi tầng

| Thành phần | Việc chính trong tình huống |
| --- | --- |
| Browser/HTTP | Tạo request chứa attempt ID và câu trả lời theo API |
| DNS | Hỗ trợ tìm endpoint theo hostname khi cần |
| TLS | Bảo vệ trao đổi trong phạm vi TLS endpoint |
| TCP hoặc QUIC | Vận chuyển dữ liệu với ngữ nghĩa kết nối/stream tương ứng |
| IP | Định tuyến packet qua nhiều mạng |
| Link | Đưa frame qua từng chặng Ethernet/Wi-Fi/... |
| OS socket/runtime | Cung cấp giao diện I/O cho ứng dụng |
| Application | Xác thực, phân quyền, kiểm tra nội dung |
| Database | Lưu kết quả dưới transaction/constraint phù hợp |
| Queue/worker | Điều phối chấm điểm bất đồng bộ nếu được thiết kế |

### 29.3. Payload ứng dụng

~~~json
{
  "attempt_id": "attempt-482",
  "course_id": "CS-101",
  "answers": [
    {"question_id": "Q1", "choice": "A"},
    {"question_id": "Q2", "choice": "C"}
  ]
}
~~~

JSON biểu diễn **dữ liệu ứng dụng**, không chứa trực tiếp Ethernet MAC header. Bên gửi có thể mã hóa JSON thành UTF-8 bytes; TLS và transport xử lý các byte đó theo giao thức.

### 29.4. Không cho client quyết định đáp án chuẩn

Client có thể tự gửi mọi payload, kể cả trường `score: 100` hoặc `is_admin: true`. Server phải lấy **đáp án đúng, quyền và luật chấm điểm** từ nguồn có thẩm quyền, thay vì tin các trường do client đưa lên.

Mạng mã hóa đúng **không làm dữ liệu đầu vào đáng tin về nghiệp vụ**.

### 29.5. Đóng gói ở client

Nếu kết nối dùng HTTP/2/TLS/TCP:

~~~text
JSON data / HTTP request semantics
         |
         v
HTTP/2 binary frames
         |
         v
TLS-protected bytes
         |
         v
TCP stream / segments
         |
         v
IPv4/IPv6 packets
         |
         v
Link frames, bits/tín hiệu
~~~

Một JSON body có thể thành nhiều HTTP/2 frames, TLS records, TCP segments và IP packets. Không có quy tắc một JSON = một segment = một frame.

### 29.6. Đường đi qua các router

Mỗi router thông thường chọn next hop theo **IP header và chính sách**, gửi packet trong **frame mới** trên liên kết tiếp theo. Nội dung câu trả lời trong TLS không phải thứ router cần để tìm đường.

Nếu có load balancer hoặc reverse proxy terminate TLS, yêu cầu có thể được chuyển thành **một kết nối HTTP mới** tới backend; những giới hạn tin cậy và log cần được thiết kế rõ.

### 29.7. Điểm kết thúc kết nối và điểm kết thúc nghiệp vụ

Ở server:

1. TCP/QUIC/TLS nhận dữ liệu theo giao thức.
2. HTTP framework parse request.
3. Handler xác thực và kiểm tra schema.
4. Service chấm điểm hoặc tạo job chấm.
5. Transaction ghi trạng thái vào CSDL.
6. API tạo response theo mốc nghiệp vụ đã cam kết.

Việc TCP **ACK byte** ở bước 1 không cho client biết đã hoàn tất bước 5.

### 29.8. Xử lý đồng thời hai lần nộp

Hai request có thể đi qua **hai kết nối, hai backend, hai process**. Nếu cùng `attempt_id`, cần ràng buộc theo ID nghiệp vụ:

~~~sql
CREATE TABLE submissions (
    attempt_id VARCHAR(100) PRIMARY KEY,
    learner_id VARCHAR(100) NOT NULL,
    course_id VARCHAR(100) NOT NULL,
    submission_state VARCHAR(40) NOT NULL
);
~~~

Schema chỉ minh họa ràng buộc **không tạo hai row cùng attempt ID**. Cần thêm transaction, quyền, trạng thái hợp lệ, snapshot đáp án và chính sách cập nhật trong hệ thống thật.

### 29.9. Timeout sau commit

~~~text
Client gửi submission
        |
        v
Server ghi và commit
        |
        X phản hồi mạng mất
        |
Client thấy timeout
~~~

Nếu client retry, server không được **tự động tạo lần nộp mới** cho cùng attempt. Có thể cung cấp:

~~~text
POST /submissions  (kèm attempt_id/idempotency key)
GET  /submissions/{attempt_id}
~~~

để người học đối soát kết quả. Đường dẫn là ví dụ thiết kế API, không phải một website có thật.

### 29.10. Nếu chấm điểm bất đồng bộ

API có thể ghi nhận attempt rồi đưa job vào queue. Khi worker xử lý:

- Có thể nhận job trùng do redelivery.
- Có thể crash sau commit trước ack.
- Có thể nhận job theo thứ tự khác thứ tự submit.

Vì vậy cần phân biệt:

~~~text
RECEIVED → QUEUED → GRADING → COMPLETED / FAILED
~~~

Đó là **state machine ứng dụng**, không phải các trạng thái TCP. Một API có thể trả trạng thái **đã nhận nhưng chưa chấm xong**, nếu hợp đồng được định nghĩa như vậy.

### 29.11. Quan sát theo request ID

Các log có thể chứa:

~~~json
{
  "request_id": "req-812",
  "attempt_id": "attempt-482",
  "phase": "database_commit_completed",
  "transport": "https",
  "worker": "grading-2"
}
~~~

Các trường là ví dụ. Không nên log **mật khẩu, token, cookie phiên, toàn bộ bài làm riêng tư** hoặc dữ liệu nhạy cảm chỉ để dễ tìm lỗi.

### 29.12. Vết end-to-end khi thành công

~~~text
[DNS/route] Có IP và next hop
[Transport] Kết nối theo giao thức
[TLS] Xác minh máy chủ, bảo vệ dữ liệu
[HTTP] Server nhận request đúng định dạng
[Auth] Người học có quyền nộp bài
[Validation] Attempt và câu trả lời hợp lệ
[DB] Transaction commit trạng thái theo hợp đồng
[HTTP] Response được gửi
[Client] Hiển thị hoặc tra cứu kết quả
~~~

Một dòng **“request failed”** không cho biết pha nào đã hoàn tất. Phân lớp cùng **correlation ID** giúp xác định ranh giới xảy ra lỗi.

### 29.13. Bất biến nghiệp vụ

Với tập kết quả \(R\) theo attempt ID, có thể yêu cầu:

\[
\forall a:\ |\{r\in R:r.attempt\_id=a\}|\le1
\]

theo mô hình **một kết quả cuối cùng cho mỗi attempt**.

Nếu hỗ trợ chấm lại hoặc nhiều phiên bản kết quả, thiết kế phải thay bất biến bằng cơ chế **version và lịch sử** có quy tắc rõ, thay vì âm thầm tạo các row trùng.

### 29.14. Chọn đúng tầng để sửa

| Vấn đề | Tầng/nhóm cần tập trung |
| --- | --- |
| Không kết nối được Wi-Fi | Link/physical, cấu hình AP |
| Không tìm được hostname | DNS/configuration |
| Không tới IP/port | Routing, firewall, transport |
| Certificate không hợp lệ | TLS/trust policy |
| HTTP bị từ chối vì thiếu quyền | Application/auth |
| Điểm bị lưu hai lần | Application/DB transaction/idempotency |
| Payload quá lớn đi qua VPN bị kẹt | MTU/PMTUD/tunnel |
| Worker timeout sau commit | Application/queue/DB reconciliation |

**Kết luận case study:** đóng gói cho phép payload đi qua những lớp mạng, nhưng **đúng một lần nộp bài, phân quyền, lưu điểm và xử lý retry** là những bảo đảm phải được thiết kế ở tầng nghiệp vụ và dữ liệu.

## 30. Những ngộ nhận phổ biến về TCP/IP và đóng gói

| Ngộ nhận | Vấn đề | Cách hiểu chính xác |
| --- | --- | --- |
| “Internet luôn có đúng bảy lớp.” | OSI bảy lớp là mô hình; TCP/IP có cách chia 4 hoặc 5 lớp. | Nêu rõ đang dùng mô hình nào. |
| “TCP/IP nghĩa là mọi ứng dụng bắt buộc dùng TCP.” | Có UDP, QUIC và nhiều giao thức khác. | TCP/IP là tên chung của một bộ giao thức/kiến trúc mạng. |
| “Mỗi lớp đều thêm header và trailer.” | Trailer tùy giao thức. | Nêu cấu trúc PDU thực tế. |
| “Một HTTP request luôn bằng một TCP segment.” | TCP là byte stream; segmentation khác message boundaries. | Dùng framing ở ứng dụng. |
| “Một TCP `send` tương ứng một `recv`.” | Số byte mỗi lần gọi không giữ ranh giới. | Đọc đủ độ dài/đúng giao thức. |
| “IP packet và Ethernet frame là cùng một đối tượng.” | IP packet được bọc trong frame theo link. | Phân biệt PDU mỗi tầng. |
| “MAC đích là MAC web server ở xa.” | Frame thường gửi tới next-hop MAC. | IP đích và link đích khác nhau. |
| “Router giữ nguyên Ethernet header qua mọi chặng.” | Header link thay đổi theo next hop. | Router forward IP packet trong frame mới. |
| “Router luôn chọn đường ít hop nhất.” | Có route, metric và chính sách. | Hiểu longest-prefix match và routing policy. |
| “TTL của IP là thời gian cache DNS.” | Hai TTL có nghĩa khác nhau. | IP hop limit và DNS cache TTL. |
| “IPv6 dùng ARP y như IPv4.” | IPv6 dùng Neighbor Discovery. | Phân biệt cơ chế và phạm vi. |
| “Địa chỉ IPv4 định danh ứng dụng.” | IP định danh endpoint định tuyến; port/API thêm tầng. | Phân biệt IP, port, hostname và URL. |
| “NAT là firewall có kiểm soát truy cập đầy đủ.” | Chức năng địa chỉ khác chính sách lọc. | Đánh giá NAT và firewall riêng. |
| “TCP bảo đảm server đã ghi DB.” | TCP bảo vệ byte stream, không biết transaction. | Dùng business ack/tra cứu. |
| “TCP luôn gửi gói đúng một lần.” | Retransmission có thể xảy ra; IP có thể trùng. | TCP che mất/trùng ở cấp byte stream khi kết nối hoạt động. |
| “UDP luôn không đáng tin nên HTTP/3 cũng thế.” | QUIC cung cấp nhiều bảo đảm trên UDP. | Xem giao thức phía trên UDP. |
| “DNS chỉ dùng UDP port 53.” | DNS có TCP, DoT, DoH. | Phân biệt DNS semantics và transport. |
| “DNS trả IP là chứng minh server thật.” | DNS không thay TLS server authentication. | Kiểm tra certificate/hostname. |
| “HTTPS luôn chạy trên TCP.” | HTTP/3 chạy trên QUIC/UDP. | Nêu phiên bản và stack. |
| “HTTPS ẩn mọi metadata, kể cả IP.” | Routing vẫn cần IP và metadata. | Hiểu phạm vi mã hóa. |
| “CRC/FCS xác thực người gửi.” | Nó không có khóa mật mã. | Dùng TLS/cơ chế bảo mật phù hợp. |
| “MTU Ethernet 1500 nghĩa là frame dài 1500.” | 1500 là payload IP theo cấu hình ví dụ. | Phân biệt kích thước frame và packet. |
| “IPv6 router tự phân mảnh gói quá lớn.” | Router IPv6 không làm vậy. | PMTUD, source fragmentation theo chuẩn. |
| “Ping không được thì HTTPS chắc chắn không được.” | ICMP có thể bị lọc khác. | Kiểm tra đúng giao thức/port. |
| “TCP connect được thì HTTPS phải đúng.” | TLS và HTTP còn có thể lỗi. | Kiểm tra từng lớp tiếp theo. |
| “HTTP 200 đồng nghĩa mọi tác dụng phụ đã bền vững.” | Bảo đảm phụ thuộc hợp đồng API/DB. | Xác định mốc commit. |
| “Timeout nghĩa là request chưa đến.” | Có thể đã commit rồi mất response. | Idempotency/đối soát. |
| “VPN không ảnh hưởng kích thước packet.” | Tunnel thêm overhead, giảm MTU hiệu dụng. | Kiểm tra PMTU/MSS. |
| “Một socket là một packet.” | Socket là giao diện, TCP có stream/segment. | Phân biệt API và PDU. |
| “Tăng băng thông giải quyết mọi độ trễ.” | RTT, handshake, queue và xử lý server còn ảnh hưởng. | Đo latency/throughput đúng. |

### 30.1. Một cách tự hỏi khi nhìn bản ghi packet

Nếu thấy “đích 443” hoặc “dữ liệu 1500 byte”, trước hết hỏi:

1. **Đây là dữ liệu ở tầng nào?** Frame, IP packet hay TCP segment?
2. **Địa chỉ nào?** MAC next hop, IP cuối, port hay URL?
3. **Đang xét kết nối nào?** TCP, UDP/QUIC hay tunnel?
4. **Ranh giới bảo đảm ở đâu?** ACK byte, TLS hợp lệ, HTTP response hay DB commit?
5. **Quan sát có đại diện toàn đường đi không?** Packet capture ở client khác ở router hoặc proxy.

Trả lời đúng năm câu hỏi thường giúp tránh nhầm lớp trước khi đưa ra giải pháp.

## 31. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Bốn lớp TCP/IP

**Đề:** Kể tên bốn lớp TCP/IP từ trên xuống và một giao thức/công nghệ thường gặp ở mỗi lớp.

**Hướng dẫn giải:** Application — HTTP/DNS; Transport — TCP/UDP; Internet — IPv4/IPv6; Link — Ethernet/Wi-Fi. Có thể dùng mô hình năm lớp để tách Physical ra khỏi Link.

### Bài 2 — Vì sao phải phân lớp?

**Đề:** Khi chuyển máy từ Ethernet sang Wi-Fi, vì sao ứng dụng HTTP thường không cần viết lại toàn bộ logic HTTP?

**Hướng dẫn giải:** Các tầng cung cấp giao diện/dịch vụ trừu tượng: ứng dụng xử lý HTTP, tầng dưới xử lý IP và truyền frame theo công nghệ link. Thay link có thể ảnh hưởng hiệu năng/MTU nhưng không đòi thay định dạng HTTP.

### Bài 3 — OSI và TCP/IP

**Đề:** Presentation và Session trong OSI ứng với hai lớp TCP/IP độc lập, bắt buộc tồn tại trên mọi host không?

**Hướng dẫn giải:** Không. Trong TCP/IP, các chức năng biểu diễn/phiên có thể được ứng dụng, thư viện hoặc các giao thức khác xử lý. Không nên ánh xạ cứng bảy lớp OSI sang bảy bộ phận chương trình.

### Bài 4 — PDU đúng tầng

**Đề:** Ghép các tên `Ethernet frame`, `IPv4 packet`, `TCP segment`, `HTTP response` vào Link, Internet, Transport, Application.

**Hướng dẫn giải:** Link→Ethernet frame; Internet→IPv4 packet; Transport→TCP segment; Application→HTTP response.

### Bài 5 — Header ngoài cùng

**Đề:** Nếu HTTP/1.1 qua TLS/TCP/IPv4/Ethernet, thông tin địa chỉ MAC ở phần nào của dữ liệu được chuyển qua LAN?

**Hướng dẫn giải:** Trong **Ethernet frame header** của chặng hiện tại. Không nằm trong HTTP body hoặc TCP header.

### Bài 6 — Thứ tự đóng gói

**Đề:** Sắp xếp từ dữ liệu ứng dụng tới frame: `IP header`, `HTTP data`, `TCP header`, `Ethernet header`.

**Hướng dẫn giải:** Khái niệm: `Ethernet header | IP header | TCP header | HTTP/TLS-protected payload`. Nếu là HTTPS trên TCP, cần xét **TLS record** giữa HTTP và TCP. Không có khẳng định mỗi HTTP message nằm vừa trong một segment.

### Bài 7 — Giải đóng gói

**Đề:** Server nhận một Ethernet frame hợp lệ có IP packet/TCP segment. Vì sao chưa chắc ứng dụng nhận được HTTP request hợp lệ?

**Hướng dẫn giải:** IP/TCP có thể từ chối dữ liệu, TCP còn chờ byte thiếu, TLS có thể lỗi xác thực hoặc HTTP parser có thể từ chối request sai cấu trúc. Frame đến link chỉ là một mốc.

### Bài 8 — MAC của next hop

**Đề:** Client ở LAN muốn tới server ở mạng khác. Trong Ethernet frame đầu tiên, MAC đích thường là của server hay của gateway?

**Hướng dẫn giải:** Thường là **MAC của router/next hop trên LAN**. IP đích của packet vẫn là IP server trong trường hợp không NAT/tunnel.

### Bài 9 — Trường thay đổi qua router

**Đề:** IPv4 packet tới router R1 với TTL 64, qua R1 và R2 rồi tới server, không NAT/tunnel. TTL có thể là bao nhiêu khi rời R2?

**Hướng dẫn giải:** 62 theo mô hình mỗi router giảm 1. MAC header được tạo lại theo chặng, còn IP nguồn/đích thường giữ nguyên trong giả thiết.

### Bài 10 — Địa chỉ IP và MAC

**Đề:** Hai địa chỉ `192.0.2.10` và `00:11:22:33:44:55` có cùng chức năng không?

**Hướng dẫn giải:** Không. Thứ nhất là dạng IPv4 địa chỉ **lớp Internet**; thứ hai là dạng MAC 48-bit **lớp liên kết**. Vai trò/phạm vi định tuyến khác nhau.

### Bài 11 — ARP hay DNS?

**Đề:** Muốn tìm IP của `learn.example.org` thì sử dụng giao thức nào? Muốn tìm MAC của gateway IPv4 trên Ethernet thì dùng cơ chế nào?

**Hướng dẫn giải:** Thường dùng **DNS** để lấy bản ghi địa chỉ của hostname (nếu cần); dùng **ARP** để tìm MAC neighbor của IPv4 gateway. IPv6 có Neighbor Discovery.

### Bài 12 — IPv6 Neighbor Discovery

**Đề:** Có đúng IPv6 dùng ARP giống hệt IPv4 không?

**Hướng dẫn giải:** Không. IPv6 dùng **Neighbor Discovery** qua ICMPv6 cho các chức năng neighbor/router phù hợp.

### Bài 13 — Longest-prefix match

**Đề:** Bảng định tuyến có `0.0.0.0/0` và `198.51.100.0/24`. Đích `198.51.100.7` theo tuyến nào nếu không có ràng buộc khác?

**Hướng dẫn giải:** `198.51.100.0/24` vì là prefix cụ thể dài hơn trong các tuyến khớp. Đây là nguyên tắc longest-prefix match trong mô hình IP routing thông dụng.

### Bài 14 — TCP handshake

**Đề:** Điền bước thiếu: `SYN → SYN+ACK → ?`.

**Hướng dẫn giải:** `ACK` từ client để hoàn thành three-way handshake TCP thông thường. Cần lưu ý mất packet/timeout có thể làm việc thiết lập kết nối thất bại.

### Bài 15 — TCP byte stream

**Đề:** Sender gọi `sendall(b"AB")` rồi `sendall(b"CD")`. Receiver có chắc mỗi lần `recv(2)` trả đúng `b"AB"` rồi `b"CD"` không?

**Hướng dẫn giải:** Không. TCP **bảo toàn thứ tự byte**, nhưng không bảo đảm ranh giới các lời gọi gửi. Receiver có thể nhận các phần ngắn khác nhau, cần giao thức framing nếu muốn tách message.

### Bài 16 — TCP và độ tin cậy

**Đề:** TCP ACK của byte stream có cho biết server đã commit điểm học viên vào CSDL không?

**Hướng dẫn giải:** Không. ACK xác nhận **dữ liệu ở phạm vi TCP**, không xác nhận transaction hay nghiệp vụ. Cần phản hồi ứng dụng/tra cứu theo hợp đồng.

### Bài 17 — UDP và QUIC

**Đề:** Vì sao nói “HTTP/3 không có cơ chế khôi phục mất dữ liệu vì nó dùng UDP” là sai?

**Hướng dẫn giải:** QUIC **chạy trên UDP** và tự cung cấp cơ chế stream, retransmission/khôi phục mất dữ liệu và congestion control phù hợp. UDP không tự cung cấp các chức năng đó nhưng giao thức phía trên có thể triển khai.

### Bài 18 — 5-tuple

**Đề:** Một TCP connection đi từ `192.0.2.20:52000` tới `203.0.113.10:443`. Viết 5-tuple khái niệm.

**Hướng dẫn giải:** `(192.0.2.20, 52000, 203.0.113.10, 443, TCP)`. Không được nhầm source port tạm thời với destination port của dịch vụ.

### Bài 19 — TCP và UDP dùng cùng port

**Đề:** TCP port 443 và UDP port 443 có phải là cùng một endpoint không?

**Hướng dẫn giải:** Không. Transport protocol là một phần phân biệt. HTTPS có thể dùng TCP/TLS cho HTTP/1.1/HTTP/2 hoặc QUIC trên UDP cho HTTP/3.

### Bài 20 — DNS TTL

**Đề:** DNS TTL 300 và IPv4 TTL 64 cùng chỉ “được lưu tối đa bao nhiêu giây”?

**Hướng dẫn giải:** Không. DNS TTL liên quan **cache record**; IPv4 TTL giảm theo **chuyển tiếp qua router/hop**, dù tên gọi lịch sử là Time To Live.

### Bài 21 — TLS và DNS

**Đề:** Client nhận IP hợp lệ từ DNS rồi kết nối tới port 443. Vì sao còn phải xác minh certificate và hostname?

**Hướng dẫn giải:** DNS resolution và TCP connect **không xác nhận danh tính server HTTPS**. TLS server authentication giúp bảo vệ trước kết nối tới endpoint không đại diện hợp lệ cho hostname mong muốn.

### Bài 22 — HTTP/2 so với HTTP/3

**Đề:** HTTP/2 HTTPS thường chạy trên tầng nào? HTTP/3 chạy qua giao thức nào?

**Hướng dẫn giải:** HTTP/2 HTTPS thường `HTTP/2 → TLS → TCP → IP`. HTTP/3 là `HTTP/3 → QUIC/TLS → UDP → IP`, rồi qua link phù hợp.

### Bài 23 — MSS IPv4

**Đề:** Với MTU 1500, IPv4 header 20 byte, TCP header 20 byte và không options/tunnel, tính TCP MSS.

**Hướng dẫn giải:** \(1500-20-20=1460\) byte.

### Bài 24 — MSS IPv6

**Đề:** Cùng MTU 1500 nhưng IPv6 base header 40 byte, TCP header 20 byte, không extension/options. TCP payload tối đa theo phép trừ giản lược là bao nhiêu?

**Hướng dẫn giải:** \(1500-40-20=1440\) byte. MSS thực còn phụ thuộc thương lượng và PMTU.

### Bài 25 — Kích thước Ethernet frame

**Đề:** Ethernet header 14 byte, payload 1500 byte, FCS 4 byte. Frame dài bao nhiêu trước khi tính preamble/IFG?

**Hướng dẫn giải:** \(14+1500+4=1518\) byte với frame không VLAN tag trong sơ đồ.

### Bài 26 — Path MTU

**Đề:** Một đường có ba link MTU 1500, 1400 và 1500. PMTU đơn giản nếu không có tunnel hoặc ràng buộc khác?

**Hướng dẫn giải:** Bị giới hạn bởi link nhỏ nhất, tức 1400 byte. IP packet lớn hơn có thể cần điều chỉnh kích thước/PMTUD.

### Bài 27 — IPv6 fragmentation

**Đề:** Router IPv6 nhận packet quá lớn cho link đầu ra. Nó có luôn tự phân mảnh packet như một số trường hợp IPv4?

**Hướng dẫn giải:** Không. Router IPv6 không thực hiện fragmentation kiểu đó; có thể bỏ packet và gửi **ICMPv6 Packet Too Big** để nguồn điều chỉnh.

### Bài 28 — Chi phí truyền

**Đề:** Truyền 8 triệu bit qua liên kết lý tưởng 10 Mb/s cần tối thiểu bao lâu chỉ xét serialization?

**Hướng dẫn giải:** \(8{,}000{,}000/10{,}000{,}000=0.8\) giây, chưa tính propagation, queue, protocol overhead và retransmission.

### Bài 29 — BDP

**Đề:** Liên kết 10 Mb/s và RTT 60 ms có BDP xấp xỉ bao nhiêu byte?

**Hướng dẫn giải:** \((10{,}000{,}000\cdot0.06)/8=75{,}000\) byte. Đây là mô hình lý tưởng, không phải tốc độ được bảo đảm.

### Bài 30 — Checksum và bảo mật

**Đề:** Một Ethernet frame có FCS hợp lệ. Điều đó chứng minh nội dung do server thật gửi và không ai đọc trộm được không?

**Hướng dẫn giải:** Không. FCS phát hiện lỗi truyền dẫn theo cơ chế link; không cung cấp **xác thực mật mã hoặc mã hóa**. TLS và các chính sách bảo mật khác xử lý yêu cầu tương ứng.

### Bài 31 — Timeout sau commit

**Đề:** Server đã commit submission, nhưng phản hồi HTTP bị mất. Client thấy timeout. Có thể gửi lại `POST` tạo bài mới theo mặc định không?

**Hướng dẫn giải:** Không nếu có thể tạo tác dụng phụ trùng. Dùng **attempt ID/idempotency key**, tra cứu và logic xử lý lại an toàn.

### Bài 32 — Phân loại lỗi theo tầng

**Đề:** Browser nhận lỗi “certificate hostname mismatch” trong TLS handshake. Nên bắt đầu ở DNS/link hay TLS? Có nên tắt xác minh certificate?

**Hướng dẫn giải:** Ưu tiên kiểm tra **TLS, hostname, certificate và cấu hình endpoint**; DNS/proxy có thể liên quan tới nguồn gốc sai endpoint nhưng không nên tắt xác minh chứng chỉ.

### Bài 33 — Proxy và hai kết nối

**Đề:** Reverse proxy kết thúc TLS, sau đó dùng HTTP để gọi backend. Có bao nhiêu phạm vi kết nối/bảo vệ cần xem?

**Hướng dẫn giải:** Ít nhất **client→proxy** và **proxy→backend** là hai chặng có chính sách truyền/bảo vệ riêng. TLS ở chặng đầu không tự bảo vệ chặng sau nếu chặng sau không có cơ chế tương ứng.

### Bài 34 — VPN và MTU

**Đề:** Sau khi bật VPN, các request nhỏ hoạt động nhưng upload lớn bị kẹt. Nêu hai nhóm giả thiết cần điều tra.

**Hướng dẫn giải:** Kiểm tra **MTU/PMTUD/MSS** vì tunnel thêm overhead, và **các giới hạn timeout, chính sách firewall, proxy hoặc backend**. Không kết luận duy nhất nguyên nhân khi chưa có bằng chứng.

### Bài 35 — Định danh ở bốn phạm vi

**Đề:** Nối các câu hỏi với dữ liệu: “trang nào?”, “host nào?”, “dịch vụ nào?”, “next hop nào trên Ethernet?”.

**Hướng dẫn giải:** Trang nào→URL/HTTP path; host nào→IP đích; dịch vụ nào→transport port + protocol; next hop nào→MAC lớp liên kết trong LAN.

### Bài 36 — API idempotency và dữ liệu trùng

**Đề:** Hai request có cùng `attempt_id` tới hai backend khác nhau, đều tin request mới. Một mutex trong backend A có đủ không?

**Hướng dẫn giải:** Không. Backend B không dùng cùng mutex; cần **unique constraint/transaction và quy tắc idempotency ở CSDL hoặc nguồn có thẩm quyền**.

## 32. Checklist vận dụng mô hình TCP/IP

~~~text
[ ] Tôi phân biệt mô hình TCP/IP bốn lớp và biến thể năm lớp.
[ ] Tôi không ánh xạ cứng mọi chức năng vào bảy lớp OSI.
[ ] Tôi nêu đúng trách nhiệm của Application, Transport, Internet, Link.
[ ] Tôi biết payload được bọc trong PDU ở mỗi tầng.
[ ] Tôi phân biệt HTTP message, TCP segment, IP packet, link frame.
[ ] Tôi không giả định một message bằng một packet.
[ ] Tôi hiểu đóng gói ở phía gửi và giải đóng gói ở phía nhận.
[ ] Tôi biết router thường đổi link-layer frame ở mỗi hop.
[ ] Tôi phân biệt MAC next hop với IP đích cuối.
[ ] Tôi biết switch thường chuyển frame dựa vào MAC/VLAN.
[ ] Tôi không coi Wi-Fi frame có cấu trúc giống hệt Ethernet frame.
[ ] Tôi biết ARP dùng trong ngữ cảnh IPv4 neighbor và NDP cho IPv6.
[ ] Tôi phân biệt DNS với phân giải địa chỉ lớp liên kết.
[ ] Tôi hiểu địa chỉ IPv4 32 bit và IPv6 128 bit.
[ ] Tôi biết route, default gateway và longest-prefix match.
[ ] Tôi phân biệt IP TTL/hop limit với DNS cache TTL.
[ ] Tôi nhớ IP chỉ cung cấp best-effort delivery.
[ ] Tôi biết TCP handshake, sequence number và acknowledgment.
[ ] Tôi phân biệt TCP byte stream với application framing.
[ ] Tôi hiểu flow control khác congestion control.
[ ] Tôi biết UDP datagram không tự retransmit/sắp thứ tự.
[ ] Tôi hiểu HTTP/3 dùng QUIC trên UDP.
[ ] Tôi phân biệt IP, port, socket và URL.
[ ] Tôi biết NAT có thể đổi IP/port nhưng không tự thay firewall.
[ ] Tôi không tin DNS response tự chứng minh danh tính HTTPS server.
[ ] Tôi kiểm tra certificate/hostname khi dùng TLS.
[ ] Tôi không nhầm CRC/checksum với xác thực mật mã.
[ ] Tôi phân biệt HTTP/1.1, HTTP/2 và HTTP/3 ở tầng truyền.
[ ] Tôi hiểu MTU là giới hạn theo phạm vi link/IP packet.
[ ] Tôi tính được MSS theo giả định kích thước header.
[ ] Tôi biết router IPv6 không fragment packet khi forward.
[ ] Tôi hiểu tunnel/VPN có thể giảm MTU hiệu dụng.
[ ] Tôi phân biệt RTT, throughput, bandwidth và goodput.
[ ] Tôi không coi TCP ACK là xác nhận transaction đã commit.
[ ] Tôi không coi timeout là chắc chắn request chưa được xử lý.
[ ] Tôi có ID và cơ chế idempotency khi retry tác dụng phụ.
[ ] Tôi gỡ lỗi theo từng lớp và dùng bằng chứng phù hợp.
[ ] Tôi dùng packet capture/log với quyền truy cập hợp lệ.
[ ] Tôi không bỏ qua xác minh TLS để che lỗi kết nối.
[ ] Tôi kiểm thử đường thành công và lỗi mạng/DB/worker.
~~~

**Kết luận:** Mô hình **TCP/IP** giúp chia một vấn đề giao tiếp lớn thành những trách nhiệm có ranh giới: **ứng dụng** định nghĩa nội dung và ý nghĩa trao đổi, **giao vận** phục vụ endpoint với ngữ nghĩa TCP/UDP/QUIC thích hợp, **Internet/IP** định tuyến packet qua nhiều mạng, còn **liên kết/vật lý** truyền frame và tín hiệu qua từng chặng. **Đóng gói** cho phép một payload được đặt bên trong nhiều header; **giải đóng gói** cho phép phía nhận kiểm tra và chuyển dữ liệu đến đúng tầng xử lý.

Điều quan trọng hơn bảng tên các lớp là hiểu **bảo đảm nằm ở đâu**. MAC của next hop không phải IP của server; IP packet không phải Ethernet frame; TCP ACK không phải HTTP response; HTTPS đúng chứng chỉ không phải xác thực người học; và một HTTP request tới server không phải giao dịch đã commit. Khi gặp sự cố, hãy xác định **đơn vị dữ liệu, địa chỉ, tầng, trạng thái và mốc hoàn tất** trước khi sửa. Tư duy đó kết nối kiến thức bit, thuật toán, cấu trúc dữ liệu và hệ điều hành với việc xây dựng **các ứng dụng mạng có thể kiểm thử, quan sát và phục hồi đáng tin cậy**.
