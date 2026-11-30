# ICMP, TTL, Hop Limit và cách ping, traceroute hoạt động

Khi một gói IP đi qua mạng, router có thể cần báo cho sender biết một vấn đề: đích không thể tới được, thời gian sống của gói đã hết hoặc một tham số trong header không hợp lệ. Giao thức **ICMP (Internet Control Message Protocol)** cung cấp các thông điệp điều khiển và báo lỗi như vậy. Hai công cụ quen thuộc là **ping**, dùng ICMP Echo để kiểm tra khả năng trao đổi với một host, và **traceroute**, dùng các gói thăm dò có TTL hoặc Hop Limit tăng dần để khám phá các router trên đường đi.

Trong IPv4, trường **TTL (Time To Live)** giới hạn số lần một gói được chuyển tiếp qua router. Trong IPv6, trường tương ứng là **Hop Limit**. Mỗi router giảm giá trị này khi chuyển tiếp; nếu giá trị hết, router loại bỏ gói và thường gửi ICMP Time Exceeded về nguồn. Traceroute tận dụng phản hồi này để xác định từng chặng.

Bài học thuộc chương **Ethernet và IP** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối địa chỉ IP, định tuyến, ICMPv4/ICMPv6, TTL, Hop Limit và chẩn đoán mạng để giải thích vì sao ping và traceroute hoạt động, cũng như giới hạn của kết quả mà chúng trả về.

Sau bài này, bạn có thể:

- Giải thích vai trò của ICMP trong IPv4 và ICMPv6 trong IPv6.
- Nhận diện các loại ICMP Echo, Time Exceeded và Destination Unreachable.
- Mô tả cách router giảm TTL hoặc Hop Limit khi chuyển tiếp gói.
- Phân biệt TTL của IP với TTL trong DNS hoặc thời gian timeout của ứng dụng.
- Giải thích ping đo RTT và packet loss như thế nào.
- Mô tả cách traceroute tăng TTL/Hop Limit để khám phá các hop.
- Phân biệt traceroute dùng UDP, ICMP Echo và TCP probe.
- Đọc các dấu `*` và hiểu vì sao một hop có thể không trả lời.
- Dùng ping, traceroute/tracert và các công cụ liên quan để chẩn đoán mạng.
- Diễn giải kết quả trong bối cảnh firewall, rate limiting, NAT và định tuyến bất đối xứng.

## 1. ICMP làm nhiệm vụ gì?

**ICMP** là giao thức điều khiển ở tầng Internet, đi cùng IP để các host và router trao đổi thông tin trạng thái và báo lỗi. ICMP không vận chuyển dữ liệu ứng dụng như TCP hoặc UDP; nó hỗ trợ hoạt động và chẩn đoán của IP.

Một số tình huống ICMP thường gặp:

- Router không thể chuyển tiếp packet tới mạng hoặc host đích.
- TTL/Hop Limit của packet hết trong quá trình chuyển tiếp.
- Packet không thể được xử lý do header có tham số không hợp lệ.
- Host gửi Echo Request và nhận Echo Reply để kiểm tra khả năng phản hồi.
- Thiết bị mạng báo một giới hạn liên quan đến kích thước packet.

ICMP được đóng gói bên trong IP. Với IPv4, trường Protocol của IP có giá trị 1 cho ICMP. Với IPv6, ICMPv6 là Next Header 58. ICMPv6 còn tham gia các chức năng thiết yếu như Neighbor Discovery và Path MTU Discovery.

### 1.1. ICMP không phải giao thức bảo đảm kết nối

ICMP không thiết lập phiên như TCP và không bảo đảm mọi thông điệp sẽ tới nơi. Một thông điệp ICMP có thể bị mất, bị firewall lọc hoặc bị router giới hạn tốc độ phản hồi.

Do đó, việc không nhận được ICMP reply không đủ để kết luận host hoặc đường truyền đã hỏng. Cần kết hợp với kết nối TCP/UDP thực tế, log ứng dụng và thông tin từ các hop khác.

### 1.2. Cấu trúc thông điệp

Thông điệp ICMP thường có các trường:

- **Type:** loại thông điệp, ví dụ Echo Request hoặc Time Exceeded.
- **Code:** chi tiết hơn trong một loại thông điệp.
- **Checksum:** kiểm tra tính toàn vẹn của thông điệp ICMP.
- **Rest of Header / fields:** các trường phụ thuộc loại thông điệp.
- **Data:** dữ liệu bổ sung hoặc phần packet gốc được trích dẫn trong thông điệp báo lỗi.

Các thông điệp báo lỗi IPv4 thường kèm header và một phần dữ liệu của packet gây lỗi để sender xác định packet hoặc luồng nào gặp vấn đề. ICMPv6 cũng chứa một phần packet gốc trong các thông điệp lỗi theo quy tắc của giao thức.

## 2. Các loại ICMP quan trọng

ICMPv4 và ICMPv6 có không gian Type/Code riêng. Không nên lấy số Type của phiên bản này áp dụng cho phiên bản kia.

### 2.1. Echo Request và Echo Reply

Ping dùng cặp thông điệp Echo:

| Phiên bản | Echo Request | Echo Reply |
| --- | --- | --- |
| ICMPv4 | Type 8, Code 0 | Type 0, Code 0 |
| ICMPv6 | Type 128, Code 0 | Type 129, Code 0 |

Sender gửi Echo Request chứa identifier, sequence number và payload. Receiver có thể trả Echo Reply với thông tin tương ứng để sender ghép phản hồi với lần thăm dò đã gửi.

### 2.2. Time Exceeded

Router gửi Time Exceeded khi TTL hoặc Hop Limit hết trong quá trình chuyển tiếp:

| Phiên bản | Type | Code thường gặp |
| --- | ---: | --- |
| ICMPv4 | 11 | 0: TTL hết khi đang chuyển tiếp; 1: timeout khi lắp ghép fragment |
| ICMPv6 | 3 | 0: Hop Limit hết khi đang chuyển tiếp; 1: timeout khi lắp ghép fragment |

Traceroute dựa chủ yếu vào phản hồi Type/Code tương ứng với hop limit exceeded.

### 2.3. Destination Unreachable

Thông điệp Destination Unreachable báo rằng packet không thể được chuyển tới đích hoặc dịch vụ đích theo một nguyên nhân cụ thể.

Ví dụ:

- ICMPv4 Type 3 có các code cho network unreachable, host unreachable, protocol unreachable, port unreachable và fragmentation needed.
- ICMPv6 Type 1 có các code như no route, administratively prohibited, address unreachable và port unreachable.

Với traceroute cổ điển dùng UDP tới một port cao chưa mở ở đích, host đích có thể trả ICMPv4 Destination Unreachable, Code 3 (Port Unreachable). Đây là dấu hiệu probe đã tới host đích và quá trình traceroute kết thúc.

### 2.4. Một số thông điệp khác

- ICMPv4 Parameter Problem (Type 12) báo vấn đề trong header IPv4.
- ICMPv4 Redirect (Type 5) từng được dùng để thông báo route tốt hơn trong một số môi trường; việc sử dụng phụ thuộc chính sách bảo mật và cấu hình.
- ICMPv6 Packet Too Big (Type 2) báo packet vượt khả năng MTU của một liên kết trên đường đi, rất quan trọng với IPv6 Path MTU Discovery.
- ICMPv6 Parameter Problem (Type 4) báo lỗi khi xử lý header hoặc option IPv6.

ICMPv6 còn có Neighbor Solicitation, Neighbor Advertisement và Router Solicitation/Advertisement thuộc Neighbor Discovery. Chúng không phải các thông điệp ping và có vai trò riêng trong vận hành IPv6.

## 3. TTL trong IPv4 và Hop Limit trong IPv6

### 3.1. TTL của IPv4

Header IPv4 có trường TTL dài 8 bit. Ý tưởng ban đầu là giới hạn thời gian tồn tại của packet, nhưng trong hoạt động mạng hiện đại, router giảm TTL ít nhất một đơn vị mỗi lần chuyển tiếp. Giá trị thực tế vì vậy thường được hiểu như giới hạn số hop.

Khi router nhận packet để chuyển tiếp:

1. Router xử lý header và giảm TTL.
2. Nếu TTL sau khi giảm bằng 0, router loại bỏ packet.
3. Router thường gửi ICMP Time Exceeded về địa chỉ nguồn, nếu chính sách và điều kiện cho phép.
4. Nếu TTL vẫn lớn hơn 0, router tiếp tục chuyển tiếp theo bảng định tuyến.

TTL giúp packet không đi vòng vô hạn khi có routing loop. Nếu không có giới hạn này, packet có thể tiếp tục quay vòng và tiêu thụ tài nguyên mạng.

### 3.2. Hop Limit của IPv6

IPv6 dùng trường **Hop Limit** dài 8 bit thay cho TTL. Mỗi router giảm Hop Limit một đơn vị khi chuyển tiếp. Nếu giá trị hết, router loại bỏ packet và có thể gửi ICMPv6 Time Exceeded, Type 3 Code 0.

Tên gọi Hop Limit phản ánh đúng cách sử dụng hiện tại: giới hạn số lần chuyển tiếp qua router. IPv6 không có trường TTL riêng trong base header.

### 3.3. Ví dụ qua các router

Giả sử sender phát packet IPv4 với TTL ban đầu bằng 3:

```text
Sender -- TTL 3 --> Router A
Router A giảm còn 2, rồi chuyển tiếp
       -- TTL 2 --> Router B
Router B giảm còn 1, rồi chuyển tiếp
       -- TTL 1 --> Router C
Router C giảm còn 0, loại bỏ packet
Router C -- ICMP Time Exceeded --> Sender
```

Với cách đếm này, packet có TTL 1 sẽ hết tại router đầu tiên mà nó gặp khi router đó thực hiện chuyển tiếp. Traceroute gửi nhiều probe với TTL/Hop Limit tăng dần để lần lượt nhận phản hồi từ router ở các chặng xa hơn.

### 3.4. TTL không phải đồng hồ đo thời gian chính xác

TTL trong header IPv4 có nguồn gốc từ khái niệm thời gian sống, nhưng router hiện đại thường giảm ít nhất một cho mỗi hop. Không nên diễn giải TTL còn lại thành số giây packet còn sống hoặc dùng nó để tính thời gian truyền.

TTL của IP cũng khác TTL của DNS, vốn chỉ thời gian một bản ghi được cache, và khác timeout của socket hoặc ứng dụng.

## 4. Ping hoạt động như thế nào?

**Ping** gửi Echo Request tới địa chỉ đích và chờ Echo Reply. Nếu nhận được reply, công cụ tính thời gian khứ hồi (RTT) dựa trên thời điểm gửi và nhận.

### 4.1. Trình tự cơ bản

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Router / Network
    participant H as Host đích
    S->>R: ICMP Echo Request
    R->>H: Chuyển tiếp IP packet
    H-->>R: ICMP Echo Reply
    R-->>S: Chuyển tiếp về nguồn
    Note over S: Tính RTT từ thời điểm gửi đến khi nhận reply
```

Ping không yêu cầu thiết lập TCP connection. Nó kiểm tra việc gửi và nhận Echo qua IP, nhưng không chứng minh một cổng TCP cụ thể hoặc ứng dụng cụ thể đang hoạt động.

### 4.2. Identifier, sequence và payload

Ping thường gắn identifier và sequence number vào Echo Request. Sequence giúp nhận diện từng probe; payload có thể chứa dữ liệu mẫu và timestamp tùy công cụ.

Receiver trả Echo Reply để sender đối chiếu. Nếu reply không tới trước timeout, ping ghi nhận probe không có phản hồi trong khoảng chờ đó.

### 4.3. RTT đo những gì?

RTT của ping bao gồm tổng thời gian từ sender tới đích và quay lại sender, trong đó có thể gồm:

- Thời gian truyền trên các liên kết.
- Thời gian xử lý và xếp hàng tại router.
- Thời gian xử lý ICMP tại host đích.
- Đường đi chiều về, có thể khác chiều đi.
- Lập lịch và độ trễ tại hai endpoint.

RTT không phải one-way latency. Muốn đo độ trễ một chiều cần đồng bộ thời gian giữa hai đầu đủ chính xác và dùng phương pháp đo phù hợp.

### 4.4. Packet loss và thống kê

Ping thường báo số packet gửi, nhận, mất và các thống kê RTT như minimum, average, maximum hoặc độ biến thiên. Packet loss của ping là tỷ lệ Echo Request không nhận được Echo Reply trong thời gian đo.

Mất Echo Reply không nhất thiết có nghĩa dữ liệu TCP/UDP của ứng dụng cũng bị mất. Router hoặc firewall có thể ưu tiên thấp hoặc giới hạn ICMP, trong khi traffic ứng dụng vẫn được chuyển tiếp.

## 5. Chạy ping và đọc kết quả

### 5.1. Ví dụ trên Linux

```bash
# Gửi 4 Echo Request tới một địa chỉ IPv4 mẫu
ping -4 -c 4 192.0.2.10

# Gửi 4 Echo Request tới một địa chỉ IPv6 mẫu
ping -6 -c 4 2001:db8::10

# Chỉ định khoảng cách giữa các lần gửi
ping -i 0.5 -c 10 192.0.2.10
```

Các địa chỉ 192.0.2.0/24 và 2001:db8::/32 dành cho tài liệu, ví dụ và kiểm thử; chúng không phải địa chỉ host công cộng để truy cập Internet.

### 5.2. Ví dụ trên Windows

```powershell
# Gửi 4 Echo Request IPv4
ping -4 -n 4 192.0.2.10

# Gửi Echo Request IPv6
ping -6 -n 4 2001:db8::10
```

Tham số của ping khác nhau giữa hệ điều hành. Hãy xem trợ giúp của công cụ trên máy đang dùng trước khi áp dụng các tùy chọn nâng cao.

### 5.3. Ví dụ kết quả

```text
Reply from 192.0.2.10: bytes=32 time=12ms TTL=58
Reply from 192.0.2.10: bytes=32 time=11ms TTL=58
Reply from 192.0.2.10: bytes=32 time=13ms TTL=58
Reply from 192.0.2.10: bytes=32 time=12ms TTL=58

Packets: Sent = 4, Received = 4, Lost = 0 (0% loss)
Approximate round trip times:
  Minimum = 11ms, Maximum = 13ms, Average = 12ms
```

Đây là kết quả giả định để minh họa:

- `time` là RTT đo được cho từng Echo Reply.
- 0% loss nghĩa là cả bốn probe đều có phản hồi trong thời gian chờ.
- `TTL=58` là TTL còn lại trong Echo Reply khi tới sender, không phải RTT và không tự nó cho biết chính xác host đích đã đặt TTL ban đầu bằng bao nhiêu.

### 5.4. Vì sao ping có thể thất bại?

- Host đích tắt hoặc không có route phù hợp.
- Firewall chặn Echo Request hoặc Echo Reply.
- Router giới hạn tốc độ phản hồi ICMP.
- Đường truyền có packet loss hoặc sự cố tạm thời.
- Host bận và xử lý ICMP chậm.
- Địa chỉ đích không đúng hoặc chọn sai phiên bản IP.

Ping thất bại là bằng chứng rằng phép thử Echo không nhận được phản hồi, không phải bằng chứng tuyệt đối rằng host không tồn tại hoặc dịch vụ ứng dụng không hoạt động.

## 6. Traceroute hoạt động như thế nào?

**Traceroute** khám phá các router trên đường đi từ nguồn tới đích bằng cách gửi probe với TTL hoặc Hop Limit tăng dần.

### 6.1. Tăng TTL từng bước

Traceroute gửi probe đầu tiên với TTL/Hop Limit bằng 1. Router đầu tiên giảm giá trị về 0, loại bỏ probe và gửi Time Exceeded. Sau đó công cụ gửi probe với giá trị 2, rồi 3 và tiếp tục cho tới khi nhận được phản hồi từ đích hoặc đạt giới hạn hop.

```mermaid
flowchart TD
    A["Probe TTL/Hop Limit = 1"] --> B["Router hop 1 hết giới hạn"]
    B --> C["ICMP Time Exceeded về sender"]
    C --> D["Probe TTL/Hop Limit = 2"]
    D --> E["Router hop 1 chuyển tiếp; hop 2 hết giới hạn"]
    E --> F["ICMP Time Exceeded về sender"]
    F --> G["Tăng giới hạn và tiếp tục"]
    G --> H["Đích phản hồi hoặc đạt max hops"]
```

Mỗi lần tăng giới hạn giúp probe đi xa hơn một router trong điều kiện đường đi và phản hồi bình thường.

### 6.2. Probe đến đích được nhận diện ra sao?

Cách nhận diện phụ thuộc loại probe:

- UDP traceroute cổ điển thường gửi tới port đích cao chưa mở. Khi probe tới host đích, host trả Destination Unreachable, Port Unreachable.
- ICMP traceroute gửi Echo Request; đích trả Echo Reply.
- TCP traceroute gửi TCP SYN tới một port; đích có thể trả SYN-ACK nếu port mở hoặc RST nếu port đóng.

Khi nhận được phản hồi xác nhận probe đã tới đích, traceroute dừng.

### 6.3. RTT của từng hop

Traceroute thường gửi nhiều probe cho cùng một TTL/Hop Limit và đo thời gian từ sender tới khi nhận phản hồi từ router tương ứng. Vì vậy, các cột thời gian là RTT tới hop đó, không phải thời gian riêng mà router dùng để chuyển tiếp packet.

RTT của hop sau không nhất thiết lớn hơn hop trước theo từng mẫu. Router có thể ưu tiên xử lý ICMP thấp hơn traffic chuyển tiếp, và đường về của ICMP reply có thể khác đường đi của probe.

## 7. Các kiểu probe của traceroute

Không phải mọi chương trình traceroute đều dùng cùng loại packet. Điều này giải thích vì sao hai công cụ có thể cho kết quả khác nhau trên cùng mạng.

### 7.1. UDP traceroute

Nhiều phiên bản traceroute trên Unix/Linux mặc định gửi UDP tới các port cao, thường bắt đầu từ một dải port được công cụ chọn.

- Router trung gian hết TTL trả ICMP Time Exceeded.
- Host đích nhận UDP tới port không có dịch vụ và thường trả ICMP Port Unreachable.
- Nếu firewall chặn UDP hoặc ICMP, một số hop có thể không xuất hiện.

### 7.2. ICMP Echo traceroute

Một số công cụ gửi ICMP Echo Request với TTL/Hop Limit tăng dần. Router trung gian trả Time Exceeded; đích trả Echo Reply.

Trên Linux, có thể chọn kiểu này bằng tùy chọn `-I` của traceroute trong các phiên bản hỗ trợ.

### 7.3. TCP traceroute

TCP traceroute gửi TCP SYN tới một port cụ thể, thường là port của dịch vụ cần kiểm tra như 443. Cách này hữu ích khi mạng cho phép traffic TCP tới dịch vụ nhưng chặn UDP hoặc Echo.

- Router trung gian vẫn có thể trả ICMP Time Exceeded.
- Đích có port mở có thể trả SYN-ACK.
- Đích có port đóng có thể trả RST.
- Firewall có thể im lặng drop probe hoặc trả thông điệp từ chối.

TCP traceroute kiểm tra đường đi với loại traffic gần với kết nối ứng dụng hơn, nhưng vẫn không bảo đảm request ứng dụng thực tế sẽ có cùng đường đi hoặc chính sách.

### 7.4. Paris traceroute và load balancing

Mạng có thể dùng ECMP hoặc load balancing theo flow. Nếu các probe của traceroute thay đổi trường header dùng để hash flow, chúng có thể đi qua các đường khác nhau và tạo ra một sơ đồ hop không nhất quán.

Paris traceroute cố giữ các trường nhận diện flow ổn định giữa các probe để giảm hiện tượng mỗi probe bị định tuyến sang một nhánh khác. Dù vậy, route vẫn có thể thay đổi theo thời gian hoặc chính sách mạng.

## 8. Chạy traceroute và đọc kết quả

### 8.1. Linux

```bash
# Traceroute mặc định theo cách triển khai trên hệ thống
traceroute 203.0.113.10

# Dùng ICMP Echo probe
traceroute -I 203.0.113.10

# Dùng TCP SYN probe tới cổng HTTPS
traceroute -T -p 443 203.0.113.10

# Công cụ tracepath cũng có thể hiển thị thông tin đường đi và PMTU
tracepath 203.0.113.10
```

Tùy chọn và kiểu probe phụ thuộc implementation. Một số hệ thống cần cài thêm gói traceroute hoặc quyền phù hợp.

### 8.2. Windows

```powershell
# Traceroute IPv4
tracert -4 203.0.113.10

# Traceroute IPv6
tracert -6 2001:db8::10

# Theo dõi đường đi và thống kê loss theo từng hop
pathping 203.0.113.10
```

`tracert` trên Windows thường dùng ICMP Echo Request với TTL tăng dần. `pathping` bổ sung thời gian quan sát để ước lượng loss theo hop; việc một router không trả ICMP vẫn có thể ảnh hưởng cách diễn giải.

### 8.3. Ví dụ kết quả traceroute

```text
traceroute to 203.0.113.10, 5 hops max
 1  192.0.2.1       1.2 ms  1.1 ms  1.3 ms
 2  198.51.100.9    8.4 ms  8.1 ms  8.6 ms
 3  *               *       *
 4  203.0.113.10   22.3 ms 21.9 ms 22.5 ms
```

Đây là dữ liệu minh họa:

- Hop 1 và 2 đã trả lời các probe.
- Hop 3 không trả lời trong thời gian chờ; nó có thể lọc hoặc rate-limit ICMP, hoặc probe/response bị mất.
- Hop 4 là đích và đã phản hồi, nên traceroute hoàn tất.
- RTT khoảng 22 ms ở hop đích là thời gian khứ hồi từ nguồn tới đích, không phải tổng của các cột ở hop 1, 2 và 4.

### 8.4. Dấu sao có nghĩa gì?

Dấu `*` thường có nghĩa probe không nhận được phản hồi phù hợp trước timeout. Nguyên nhân có thể là:

- Router không gửi ICMP Time Exceeded.
- Firewall hoặc ACL chặn probe hoặc thông điệp ICMP trả về.
- Router giới hạn tốc độ phản hồi control-plane.
- Packet hoặc reply bị mất.
- Đường về của reply gặp vấn đề.

Nếu hop 3 hiện `*` nhưng hop 4 và đích vẫn trả lời, không thể kết luận hop 3 làm rơi traffic chuyển tiếp. Router có thể chuyển tiếp packet bình thường nhưng không phản hồi probe.

## 9. Traceroute với IPv6

IPv6 dùng Hop Limit thay cho TTL. Cách tiếp cận traceroute vẫn tương tự: gửi probe với Hop Limit tăng dần và chờ ICMPv6 Time Exceeded từ router trung gian.

### 9.1. ICMPv6 Time Exceeded

Khi Hop Limit hết trong quá trình chuyển tiếp, router IPv6 loại bỏ packet và có thể gửi ICMPv6 Type 3 Code 0 về nguồn. Traceroute dùng địa chỉ nguồn của thông điệp này để hiển thị hop.

### 9.2. Ví dụ lệnh

```bash
traceroute -6 2001:db8::10
```

Trên Windows:

```powershell
tracert -6 2001:db8::10
```

Tên lệnh và tùy chọn có thể khác trên một số bản phân phối hoặc hệ điều hành. Có thể dùng phiên bản traceroute dành cho IPv6 nếu công cụ hiện tại không hỗ trợ.

### 9.3. Không chặn ICMPv6 một cách tùy tiện

ICMPv6 không chỉ phục vụ ping và traceroute. Neighbor Discovery, Packet Too Big và một số thông điệp điều khiển khác cần ICMPv6 để IPv6 hoạt động đúng.

Firewall nên lọc theo loại và code phù hợp với chính sách thay vì chặn toàn bộ ICMPv6. Chặn Packet Too Big có thể làm Path MTU Discovery thất bại, khiến kết nối bị treo hoặc chỉ truyền được một số kích thước dữ liệu nhất định.

## 10. Giới hạn và cách diễn giải kết quả

Ping và traceroute là công cụ quan sát hữu ích, nhưng chúng không nhìn thấy toàn bộ trạng thái mạng.

### 10.1. ICMP có thể bị lọc hoặc rate-limit

Router có thể ưu tiên chuyển tiếp packet dữ liệu hơn việc tạo ICMP Time Exceeded. Một router bận có thể phản hồi probe chậm hoặc bỏ qua một số probe, dù vẫn chuyển tiếp traffic bình thường.

Một firewall có thể cho phép TCP 443 nhưng chặn Echo Request hoặc UDP probe. Trong trường hợp đó, TCP traceroute có thể đi xa hơn ping hoặc UDP traceroute.

### 10.2. Đường đi chiều về có thể khác

Traceroute nhận phản hồi từ router hoặc host quay về sender. Mạng IP có thể định tuyến bất đối xứng: probe đi theo một đường, ICMP reply quay về theo đường khác.

RTT đo được vì vậy bao gồm cả chiều đi và chiều về. Nó không cho biết chính xác độ trễ một chiều tại hop.

### 10.3. Load balancing làm đường đi thay đổi

ECMP hoặc policy routing có thể chọn next hop dựa trên flow. Probe khác nhau có thể đi theo nhánh khác nhau; traceroute có thể hiển thị các router không nằm trên cùng một đường tuyến tính.

Giữ flow identifier ổn định, chạy nhiều lần và so sánh theo thời gian giúp giảm nhầm lẫn, nhưng không loại bỏ mọi biến động route.

### 10.4. RTT của router không phải latency chuyển tiếp

Router trả lời ICMP thường xử lý gói control-plane theo chính sách ưu tiên riêng. RTT tới router có thể cao hơn hop kế tiếp hoặc đích mà không có nghĩa router đó đang làm chậm traffic transit.

Nếu RTT tăng tại một hop và tiếp tục cao ở tất cả hop sau, đó là dấu hiệu đáng kiểm tra thêm. Nếu chỉ một hop có RTT cao nhưng các hop sau thấp trở lại, có thể router chỉ phản hồi ICMP chậm.

### 10.5. TTL ban đầu không luôn biết được

Ping có thể hiển thị TTL còn lại của Echo Reply. Nếu không biết TTL ban đầu mà host đích đặt, không thể xác định chính xác số hop chỉ từ giá trị còn lại. Các hệ điều hành thường có giá trị khởi tạo phổ biến, nhưng không nên coi đó là quy tắc chắc chắn.

### 10.6. Traceroute không đo băng thông

Traceroute chủ yếu cho biết phản hồi theo từng hop và RTT tới các hop đó. Nó không trực tiếp đo throughput, packet loss của ứng dụng hoặc chất lượng của mọi luồng. Để kiểm tra thông lượng, cần công cụ phù hợp như iperf và phép thử ứng dụng.

## 11. ICMP báo lỗi và Path MTU Discovery

Một số thông điệp ICMP quan trọng không liên quan trực tiếp tới ping/traceroute nhưng giúp hiểu vì sao không nên chặn ICMP toàn bộ.

### 11.1. IPv4 Fragmentation Needed

Khi router cần chuyển tiếp packet IPv4 nhưng packet lớn hơn MTU của liên kết kế tiếp và không được phép fragment (ví dụ cờ DF được đặt), router có thể gửi ICMP Destination Unreachable, Code 4 (Fragmentation Needed). Sender dùng thông tin này để giảm kích thước packet.

### 11.2. IPv6 Packet Too Big

Router IPv6 không fragment packet thay cho sender. Nếu packet vượt MTU của liên kết kế tiếp, router gửi ICMPv6 Packet Too Big. Sender điều chỉnh kích thước packet hoặc PMTU dựa trên thông tin nhận được.

### 11.3. Liên hệ với chẩn đoán

Nếu ping payload nhỏ thành công nhưng ứng dụng truyền dữ liệu lớn bị treo, có thể cần kiểm tra PMTU, ICMP Fragmentation Needed/Packet Too Big, firewall và tunnel overhead. Ping nhỏ không chứng minh mọi kích thước packet đều đi qua được.

## 12. Quy trình chẩn đoán bằng ping và traceroute

Khi người dùng báo không truy cập được một dịch vụ, hãy kiểm tra theo từng lớp và giữ nguyên đích, phiên bản IP và loại traffic khi so sánh.

1. Xác nhận hostname phân giải ra địa chỉ IPv4 hay IPv6.
2. Ping gateway hoặc một địa chỉ nội bộ được phép để kiểm tra đường truy cập gần.
3. Ping địa chỉ đích nếu chính sách mạng cho phép ICMP Echo.
4. Chạy traceroute/tracert để xem các hop có phản hồi tới đâu.
5. Nếu UDP/ICMP probe bị chặn, thử TCP traceroute tới port dịch vụ.
6. Kiểm tra kết nối thực tế bằng TCP tới đúng port hoặc bằng client ứng dụng.
7. So sánh kết quả ở nhiều thời điểm để nhận diện lỗi tạm thời hoặc route thay đổi.
8. Kiểm tra firewall, NAT, ACL, route và thống kê interface tại các điểm có quyền quản trị.

### 12.1. Ví dụ phân tích

Giả sử:

- Ping gateway thành công.
- Ping server thất bại.
- UDP traceroute dừng ở hop 2.
- TCP traceroute tới port 443 đi tới server và kết nối HTTPS hoạt động.

Kết quả này gợi ý ICMP Echo hoặc UDP probe bị lọc ở một đoạn đường, trong khi TCP 443 được phép. Không thể kết luận server down chỉ từ ping thất bại.

Ngược lại, nếu TCP 443 cũng timeout và traceroute dừng tại cùng khu vực, cần kiểm tra route, ACL, firewall và trạng thái liên kết ở đoạn đó. Traceroute chỉ khoanh vùng; cần log thiết bị hoặc phép đo khác để xác định nguyên nhân.

### 12.2. Ghi lại điều kiện thử nghiệm

Khi báo cáo sự cố, ghi:

- Thời điểm và timezone.
- Địa chỉ IP đích và phiên bản IPv4/IPv6.
- Số probe, interval và timeout.
- Kích thước payload nếu có thay đổi.
- Kiểu traceroute: UDP, ICMP hay TCP; port đích nếu dùng TCP.
- Kết quả đầy đủ, không chỉ dòng hop cuối.
- Mạng nguồn, VPN, interface và vị trí thực hiện phép thử.

Các thông tin này giúp so sánh các lần đo và tránh kết luận từ những phép thử có điều kiện khác nhau.

## 13. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Ping dùng TCP để kiểm tra host.” | Ping thường dùng ICMP Echo Request/Reply; nó không kiểm tra trực tiếp một cổng TCP. |
| “Ping không trả lời nghĩa là host đã tắt.” | ICMP có thể bị firewall lọc, rate-limit hoặc reply bị mất; cần kiểm tra traffic ứng dụng. |
| “TTL là số giây packet còn sống.” | Trong mạng hiện đại, TTL thường giảm ít nhất một mỗi hop và được dùng như giới hạn số lần chuyển tiếp. |
| “IPv6 cũng có trường TTL.” | IPv6 dùng Hop Limit với ý nghĩa giới hạn số hop. |
| “Traceroute đo thời gian xử lý riêng của router.” | Nó đo RTT từ nguồn tới router và quay về, gồm cả đường về và xử lý control-plane. |
| “Dấu sao ở một hop chứng minh router làm rơi packet.” | Router có thể chuyển tiếp traffic nhưng không trả lời probe hoặc ICMP bị lọc. |
| “RTT của hop sau phải lớn hơn hop trước.” | Đường về và ưu tiên phản hồi ICMP khác nhau; các RTT không nhất thiết tăng đơn điệu. |
| “Mọi traceroute đều dùng UDP.” | Công cụ có thể dùng UDP, ICMP Echo hoặc TCP probe. |
| “Traceroute hiển thị một đường đi duy nhất luôn ổn định.” | ECMP, policy routing và thay đổi route có thể làm probe đi theo nhiều nhánh. |
| “Chặn toàn bộ ICMPv6 không ảnh hưởng IPv6.” | ICMPv6 hỗ trợ Neighbor Discovery, Packet Too Big và các chức năng thiết yếu khác. |
| “Ping payload nhỏ thành công nghĩa packet lớn cũng đi được.” | MTU/PMTU có thể gây lỗi với packet lớn dù Echo nhỏ thành công. |
| “TTL còn lại trong ping cho biết chính xác số router.” | Cần biết TTL ban đầu; nếu không, chỉ có thể suy đoán theo giá trị mặc định phổ biến. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** ICMP có vai trò gì trong IP?

**Trả lời:** ICMP mang thông điệp điều khiển và báo lỗi giúp host/router thông báo tình trạng chuyển tiếp, khả năng tới đích và một số vấn đề của packet.

**Câu 2.** ICMPv4 Echo Request và Echo Reply có Type nào?

**Trả lời:** Echo Request là Type 8 Code 0; Echo Reply là Type 0 Code 0.

**Câu 3.** ICMPv6 Echo Request và Echo Reply có Type nào?

**Trả lời:** Echo Request là Type 128 Code 0; Echo Reply là Type 129 Code 0.

**Câu 4.** Router làm gì khi TTL hoặc Hop Limit hết?

**Trả lời:** Router loại bỏ packet và thường gửi ICMP Time Exceeded về nguồn nếu được phép và có thể tạo phản hồi.

**Câu 5.** Vì sao packet có TTL bằng 1 thường không qua được router đầu tiên?

**Trả lời:** Router giảm TTL khi chuyển tiếp; giá trị 1 giảm về 0 nên packet bị loại bỏ tại router đó.

**Câu 6.** Ping đo RTT hay one-way latency?

**Trả lời:** Ping đo RTT, tức thời gian từ sender tới đích và quay lại sender.

**Câu 7.** Traceroute tìm hop bằng cách nào?

**Trả lời:** Gửi probe với TTL/Hop Limit tăng dần; router làm giá trị hết trả ICMP Time Exceeded, nhờ đó sender nhận diện từng hop.

**Câu 8.** Vì sao traceroute có thể hiện dấu `*` ở một hop nhưng vẫn tới được đích?

**Trả lời:** Router có thể không trả lời hoặc giới hạn ICMP control-plane nhưng vẫn chuyển tiếp packet; các probe sau vẫn có thể tới đích.

**Câu 9.** Traceroute UDP thường nhận loại phản hồi nào khi probe tới một port UDP không mở ở đích IPv4?

**Trả lời:** Thường là ICMP Destination Unreachable, Code 3 (Port Unreachable).

**Câu 10.** Vì sao không nên chặn toàn bộ ICMPv6?

**Trả lời:** ICMPv6 còn hỗ trợ Neighbor Discovery và Path MTU Discovery; chặn tùy tiện có thể làm IPv6 không hoạt động đúng.

## Ghi nhớ

ICMP hỗ trợ IP bằng thông điệp điều khiển và báo lỗi. Ping dùng Echo Request/Reply để đo RTT và tỷ lệ phản hồi; kết quả không chứng minh một dịch vụ TCP cụ thể đang hoạt động. IPv4 dùng TTL, IPv6 dùng Hop Limit; router giảm trường này khi chuyển tiếp và loại bỏ packet khi giá trị hết, thường kèm ICMP Time Exceeded.

Traceroute tăng TTL/Hop Limit từng bước để nhận phản hồi từ router trung gian. Công cụ có thể dùng UDP, ICMP Echo hoặc TCP probe; dấu sao thường chỉ có nghĩa không nhận được phản hồi đúng hạn. RTT của từng hop là thời gian khứ hồi tới hop đó, không phải thời gian xử lý chuyển tiếp. Firewall, rate limiting, ECMP và định tuyến bất đối xứng có thể làm kết quả không đầy đủ. Khi chẩn đoán, hãy kết hợp ping/traceroute với kiểm tra TCP/UDP thực tế, route, firewall, PMTU và telemetry thiết bị mạng.
