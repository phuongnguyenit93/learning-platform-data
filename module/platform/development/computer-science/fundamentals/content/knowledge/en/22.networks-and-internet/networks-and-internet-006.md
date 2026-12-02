# TCP, UDP và sự khác nhau giữa luồng byte với datagram

Một lập trình viên gửi hai chuỗi `"HELLO"` và `"WORLD"` qua kết nối TCP. Bên nhận gọi `recv()` hai lần và cho rằng lần thứ nhất chắc chắn trả `"HELLO"`, lần thứ hai trả `"WORLD"`. Chương trình chạy đúng trong vài bài thử, nhưng khi đưa lên mạng thật, lần đọc đầu có thể chỉ được `"HE"`, hoặc được cả `"HELLOWORLD"`. Đây không nhất thiết là lỗi của TCP: **TCP không truyền các thông điệp có ranh giới mà ứng dụng gửi; TCP cung cấp một luồng byte có thứ tự**.

Ngược lại, khi gửi hai **UDP datagram**, mỗi lần gửi tạo một đơn vị thông điệp riêng ở tầng UDP. Bên nhận không thấy chúng bị nối thành một datagram, nhưng **một hoặc cả hai có thể không đến**, có thể đến ngược thứ tự hoặc bị lặp qua những cơ chế mạng/ứng dụng. Nếu bộ đệm nhận quá nhỏ, một datagram còn có thể bị cắt cụt theo API.

Hiểu đúng khác biệt **byte stream** và **datagram** là nền tảng để viết giao thức ứng dụng, chọn phương pháp đọc/ghi socket, xử lý lỗi, tối ưu độ trễ và thiết kế hệ thống mạng có thể mở rộng. Bài thuộc chương **Mạng và Internet** của **COMPUTER_SCIENCE_FUNDAMENTALS**, liên hệ với biểu diễn dữ liệu nhị phân, thuật toán xử lý buffer, hệ điều hành, lập trình đồng thời, cơ sở dữ liệu và những vấn đề trong dịch vụ thực tế.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt vai trò **IP**, **TCP**, **UDP** và giao thức ứng dụng.
2. Mô tả TCP là **luồng byte hai chiều, có thứ tự**, không bảo tồn ranh giới từng lần gửi.
3. Mô tả UDP là **dịch vụ datagram**, phân biệt ranh giới thông điệp với bảo đảm giao hàng.
4. Giải thích tình huống một lần `send()` tương ứng **nhiều lần `recv()`**, hoặc nhiều lần gửi được đọc trong một lần.
5. Phân biệt **TCP segment**, **UDP datagram**, **IP packet/datagram** và lần gọi API socket.
6. Giải thích **3-way handshake**, sequence/acknowledgment, retransmission, flow control và congestion control của TCP ở mức khái niệm.
7. Phân tích nguyên nhân **loss, duplication, reordering, truncation, fragmentation** và cách ứng dụng cần phản ứng.
8. Thiết kế **message framing** trên TCP bằng độ dài, delimiter hoặc cấu trúc giao thức.
9. Viết hàm `recv_exact` và đọc thông điệp length-prefix có kiểm tra EOF, kích thước và lỗi.
10. Tạo ví dụ TCP/UDP socket Python và nêu rõ những giả định về timeout, encoding, ranh giới dữ liệu.
11. Phân biệt tính tin cậy của **vận chuyển byte** với việc ứng dụng đã **xử lý giao dịch đúng một lần**.
12. Đưa ra lựa chọn TCP/UDP dựa trên đặc điểm yêu cầu thay vì những khẩu hiệu như “UDP luôn nhanh hơn”.

## 1. TCP và UDP nằm ở đâu trong kiến trúc mạng?

Một ứng dụng thường trao đổi dữ liệu qua nhiều lớp chức năng:

~~~mermaid
flowchart TD
    A["Ứng dụng: HTTP, DNS, trò chơi, giao thức tự định nghĩa"] --> T["Transport: TCP hoặc UDP / QUIC trên UDP"]
    T --> I["Internet: IP, định tuyến và địa chỉ IP"]
    I --> L["Liên kết: Ethernet, Wi-Fi, ..."]
    L --> P["Tín hiệu vật lý: cáp, sóng vô tuyến, ..."]
~~~

Mô hình trên nhằm phân chia **trách nhiệm**, không khẳng định mọi giao thức thực đều khớp hoàn toàn với một sơ đồ năm tầng.

| Thành phần | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Ứng dụng | Những byte này có nghĩa gì? | HTTP request, bản ghi học viên, sự kiện trò chơi |
| **TCP** | Làm sao cung cấp luồng byte có thứ tự giữa hai đầu kết nối? | Truyền một luồng dữ liệu của ứng dụng |
| **UDP** | Làm sao gửi một datagram tới endpoint đích? | Truyền một thông điệp ngắn không có kết nối theo mô hình UDP |
| **IP** | Làm sao địa chỉ hóa và chuyển packet giữa các mạng? | IPv4/IPv6, định tuyến qua router |
| Liên kết | Làm sao chuyển frame trên một đoạn mạng? | Ethernet frame, Wi-Fi frame |

### 1.1. TCP và UDP không tự hiểu JSON hay văn bản

TCP/UDP truyền **byte**, không kiểm tra một chuỗi có phải UTF-8, JSON, Protobuf hay cấu trúc nghiệp vụ hợp lệ. Nếu ứng dụng muốn gửi số nguyên, danh sách hoặc record, nó phải chọn **biểu diễn byte** và cách phân định thông điệp thích hợp.

Ví dụ:

~~~python
message = "Xin chào"
payload = message.encode("utf-8")
print(len(message))  # Số ký tự theo phép len của Python.
print(len(payload))  # Số byte UTF-8, có thể khác số ký tự.
~~~

Độ dài tính bằng **byte** mới phù hợp nếu giao thức khai báo trường length theo byte.

### 1.2. Những tên viết tắt cần phân biệt

- **TCP**: *Transmission Control Protocol*.
- **UDP**: *User Datagram Protocol*.
- **IP**: *Internet Protocol*.
- **MTU**: *Maximum Transmission Unit*, giới hạn kích thước gói trên một liên kết/đường đi theo ngữ cảnh.
- **MSS**: *Maximum Segment Size*, tham số liên quan payload TCP có thể chứa trong một segment theo điều kiện.
- **RTT**: *Round-Trip Time*, thời gian cho một trao đổi hai chiều theo phép đo.

Không nên gộp **MTU**, **MSS** và **kích thước một lần `send`** thành một đại lượng.

## 2. Trước khi chọn transport: “thông điệp” của ứng dụng là gì?

Giả sử một dịch vụ nhận yêu cầu:

~~~json
{"action":"enroll","course":"CS101","student":"SV001"}
~~~

Đó là **một thông điệp logic** của ứng dụng, với một đối tượng JSON làm payload. Ứng dụng cần biết:

- Nó bắt đầu và kết thúc ở đâu?
- Nó được mã hóa bằng charset/schema nào?
- Tối đa bao nhiêu byte?
- Nếu đọc một nửa rồi kết nối bị ngắt thì làm gì?
- Nếu request bị gửi lại thì có tạo đăng ký trùng không?

TCP và UDP cung cấp **những hợp đồng khác nhau** về việc vận chuyển byte, nhưng **không tự trả lời** tất cả câu hỏi nghiệp vụ đó.

### 2.1. Ba mức ranh giới cần tách

1. **Ranh giới record/message của ứng dụng:** ví dụ một JSON request.
2. **Ranh giới ở transport:** TCP là stream, UDP có datagram.
3. **Ranh giới ở mạng/liên kết:** IP packet, Ethernet/Wi-Fi frame, IP fragmentation nếu có.

Chúng không phải ba cách gọi khác nhau cho cùng một đối tượng. Một bản ghi ứng dụng có thể cần **nhiều TCP segment** hoặc nhiều IP packet; một TCP segment cũng có thể chứa byte của **nhiều bản ghi ứng dụng**.

### 2.2. Giới hạn của phép tương tự “TCP như gọi điện, UDP như bưu thiếp”

Phép ví von có thể giúp nhớ TCP cần thiết lập kết nối và UDP truyền datagram, nhưng dễ gây hiểu sai: TCP **không bảo đảm** đối tác ứng dụng đã xử lý mọi yêu cầu, UDP **không mặc nhiên** gửi được broadcast, và lựa chọn hiệu năng **không chỉ** do số bước handshake.

Khi thiết kế chương trình, hãy dựa vào **ngữ nghĩa cụ thể** ở phần sau.

## 3. TCP: một luồng byte có thứ tự

Với một kết nối TCP hoạt động bình thường, ứng dụng ở mỗi đầu có thể **ghi byte** vào socket và **đọc chuỗi byte** do đầu kia gửi. TCP tổ chức thông tin để cung cấp một **luồng byte đáng tin cậy và có thứ tự trong giới hạn kết nối đang tồn tại**, theo quy tắc giao thức.

Ví dụ bên A gọi:

~~~text
sendall(b"ABC")
sendall(b"DEF")

Luồng byte logic: A B C D E F
~~~

Bên B **không được giả định** mỗi lần `recv` sẽ khớp một lần `sendall`.

### 3.1. Những kết quả đọc có thể hợp lệ

Giả sử tất cả sáu byte đã được chuyển tới và ứng dụng đọc liên tục đến khi nhận đủ, một số cách chia kết quả:

~~~text
Kịch bản 1:
recv -> b"ABC"
recv -> b"DEF"

Kịch bản 2:
recv -> b"A"
recv -> b"BCDEF"

Kịch bản 3:
recv -> b"ABCD"
recv -> b"EF"

Kịch bản 4:
recv -> b"ABCDEF"
~~~

Các chuỗi trên đều tương ứng **cùng một luồng byte `ABCDEF`**. Lý do chia thành những phần khác nhau có thể liên quan tới thời điểm dữ liệu tới, buffer, số byte tối đa được yêu cầu và lịch thực thi.

**Bảo đảm cốt lõi:** byte của luồng được cung cấp cho ứng dụng **theo thứ tự**; TCP **không giữ ranh giới** của từng lời gọi ghi ở tầng ứng dụng.

### 3.2. “Reliable” ở đây không phải không bao giờ mất kết nối

TCP có cơ chế phát hiện mất segment, truyền lại, kiểm tra thứ tự và báo lỗi, nhưng:

- Kết nối có thể bị reset, timeout hoặc đứt do mạng/hệ thống.
- Ứng dụng có thể mới gửi **một phần** dữ liệu trước lỗi.
- Khi một đầu không nhận được phản hồi, nó có thể **không biết chắc** đầu kia đã nhận/xử lý một yêu cầu hay chưa.

Vì vậy hãy hiểu TCP là **dịch vụ vận chuyển luồng byte với cơ chế tin cậy**, không phải cam kết rằng mọi lệnh kinh doanh sẽ được thực thi đúng một lần trong mọi sự cố.

## 4. UDP: mỗi lần gửi mang một datagram

UDP cung cấp dịch vụ **datagram**: một đơn vị gửi UDP có payload riêng, với các trường transport như source port, destination port, length và checksum theo ngữ cảnh giao thức.

Ví dụ:

~~~text
sendto(b"ABC", destination)  -> Datagram 1
sendto(b"DEF", destination)  -> Datagram 2
~~~

Một lần nhận datagram thành công **không hợp nhất** hai datagram thành `ABCDEF` như một đơn vị UDP. Bên nhận có thể nhận:

~~~text
recvfrom(...) -> b"ABC", peer  (Datagram 1)
recvfrom(...) -> b"DEF", peer  (Datagram 2)
~~~

Nhưng cũng có thể chỉ nhận một, không nhận cái nào, nhận theo thứ tự khác, hoặc trong một số môi trường quan sát trùng lặp. **UDP không cam kết delivery, ordering, deduplication hoặc tự retransmit**.

### 4.1. Ranh giới datagram khác bảo đảm giao hàng

| Thuộc tính | UDP cung cấp? | Ghi chú |
| --- | --- | --- |
| **Ranh giới giữa các datagram** | Có | Mỗi datagram là một đơn vị nhận |
| Đảm bảo mọi datagram đến | Không | Có thể bị drop trên đường đi hoặc ở host |
| Đảm bảo thứ tự đến | Không | Có thể reorder |
| Đảm bảo không trùng | Không | Ứng dụng cần xử lý nếu quan trọng |
| Tự phát lại khi mất | Không | Logic ứng dụng/giao thức tầng trên có thể bổ sung |
| Điều khiển tắc nghẽn kiểu TCP | Không có sẵn trong UDP cơ bản | Ứng dụng/giao thức dùng UDP phải tự có hành vi phù hợp |
| Kiểm tra lỗi payload qua checksum | Có cơ chế checksum UDP | Không đồng nghĩa bảo mật hoặc giao hàng |

**Không được kết luận** “UDP luôn mất gói” hoặc “UDP không có bất kỳ khả năng kiểm tra lỗi nào”. Nó có thể hoạt động ổn định trên nhiều mạng, nhưng **không có bảo đảm delivery** giống TCP.

### 4.2. UDP cũng có socket dạng connected

Trong socket API, ta có thể gọi `connect()` trên UDP để gắn **peer mặc định**, dùng `send()`/`recv()` và trong nhiều hệ lọc nhận theo peer. Điều này **không biến UDP thành TCP**, không có TCP three-way handshake và không tạo luồng byte. “Connectionless” nói tới **ngữ nghĩa transport UDP**, không cấm API có thao tác `connect`.

### 4.3. Datagram rỗng có thể hợp lệ

UDP có thể mang **payload dài 0 byte**. Với API thông dụng, một `recvfrom()` trả `b""` có thể là **datagram rỗng hợp lệ**, khác với `recv()` trả `b""` trên TCP biểu thị **EOF** khi phía bên kia đóng chiều gửi một cách có trật tự. Không được dùng chung một quy tắc “`b""` nghĩa kết nối UDP đóng”.

## 5. So sánh TCP và UDP trên đúng hợp đồng

| Tiêu chí | TCP | UDP |
| --- | --- | --- |
| Mô hình dữ liệu | **Byte stream** | **Datagram/message-oriented** |
| Ranh giới lần gửi | **Không bảo tồn** ở mức `recv` | **Bảo tồn** đơn vị datagram nếu nhận đầy đủ |
| Thiết lập transport | Có connection setup thông thường | Không có TCP-style handshake |
| Đảm bảo thứ tự dữ liệu | Luồng byte đọc theo thứ tự | Không đảm bảo thứ tự datagram |
| Phát hiện/khắc phục mất dữ liệu | ACK, retransmission và cơ chế kiểm soát | Không tự retransmit |
| Điều khiển luồng (*flow control*) | Có, dựa trên khả năng tiếp nhận | Không có cơ chế tương đương TCP trong UDP cơ bản |
| Điều khiển tắc nghẽn (*congestion control*) | Có thuật toán theo triển khai TCP | Do ứng dụng/giao thức bên trên chịu trách nhiệm nếu cần |
| Đơn vị nhận | Số byte bất kỳ tối đa theo buffer/request | Một datagram (có thể bị cắt nếu buffer không đủ) |
| Broadcast/multicast transport | TCP không cung cấp kiểu broadcast/multicast connection | UDP có thể dùng với multicast/broadcast khi mạng/OS cho phép |
| Trường hợp sử dụng điển hình | Luồng dữ liệu, nhiều giao thức ứng dụng dựa trên stream | Truy vấn ngắn, media, game, QUIC và giao thức custom |

**Không nên dùng bảng này để kết luận mọi ứng dụng truyền trên UDP nhanh hơn TCP**. Một giao thức chạy trên UDP nhưng tự bổ sung xác nhận, truyền lại, encryption và congestion control có thể phức tạp; hiệu năng còn phụ thuộc RTT, loss, kích thước payload, mạng và chất lượng triển khai.

## 6. TCP segment không phải thông điệp ứng dụng

Trên mạng, TCP có thể chia luồng byte thành **segment** để gửi qua IP. Nhưng ranh giới segment do stack mạng quyết định và có thể bị ảnh hưởng bởi MSS, trạng thái congestion, pacing hoặc offload.

~~~mermaid
flowchart LR
    A["App: send ABC"] --> S["TCP byte stream ABCDEF"]
    B["App: send DEF"] --> S
    S --> T1["TCP segment: AB"]
    S --> T2["TCP segment: CDEF"]
    T1 --> I["IP/network"]
    T2 --> I
    I --> R["Receiver TCP: sắp thứ tự thành ABCDEF"]
    R --> D["App: recv tùy số byte có sẵn"]
~~~

Đây là **một cách chia minh họa**. Stack thực có thể dùng ranh giới segment khác, và các cơ chế offload có thể khiến packet capture ở host không khớp từng frame trên dây.

### 6.1. `send(1000 byte)` không đảm bảo một segment 1000 byte

Số byte truyền trong một segment còn chịu giới hạn MSS/MTU và trạng thái stack. Một lần gửi có thể trở thành **nhiều segment**, nhiều lần gửi có thể được **gộp** trong một segment. TCP receiver sẽ làm việc để cung cấp lại luồng byte theo thứ tự, không xuất “các segment gửi” như message của ứng dụng.

### 6.2. `recv(4096)` không có nghĩa đợi đủ 4096 byte

Trong blocking TCP socket thông thường, `recv(4096)` yêu cầu nhận **tối đa 4096 byte**, có thể trả ít hơn khi có dữ liệu sẵn. Nó không phải lệnh “chỉ trả khi đã nhận chính xác 4096 byte”.

Nếu giao thức cần **chính xác N byte**, chương trình phải lặp và xử lý EOF, timeout, lỗi.

### 6.3. Segment arrival không đồng nhất với event ứng dụng

Một event “socket readable” có thể báo rằng **một phần** dữ liệu đã sẵn sàng. Nó không có nghĩa một JSON hoàn chỉnh đã đến. Với TCP, parser ứng dụng cần **buffer** dữ liệu và chỉ phát thông điệp khi đủ ranh giới frame.

## 7. UDP datagram không đồng nghĩa IP packet duy nhất

Một UDP datagram thường được mang trong payload của IP. Nhưng nếu kích thước quá lớn so với đường đi:

- Ở **IPv4**, có những tình huống IP fragmentation theo cơ chế và chính sách cho phép.
- Ở **IPv6**, router trên đường đi không thực hiện fragmentation giống IPv4; sender có thể sử dụng cơ chế fragment phù hợp trong những trường hợp được hỗ trợ.
- Mảnh bị mất có thể khiến toàn bộ datagram **không được tái lắp ráp đầy đủ**.
- Nhiều môi trường mạng, firewall hoặc NAT xử lý fragment khó đoán hơn những packet nhỏ.

**Đừng suy** mỗi `sendto` UDP luôn tạo đúng một packet IP trên dây. Đơn vị giao cho **UDP socket receiver** vẫn là một datagram được tái lắp ráp đầy đủ hoặc **không có datagram hoàn chỉnh để giao**.

### 7.1. MTU không chỉ định kích thước datagram nên dùng

MTU là giới hạn liên quan **packet trên đường truyền cụ thể**. Payload UDP cần trừ overhead IP, UDP và có thể overhead tunnel/VPN. Đường đi thực tế có thể có MTU nhỏ hơn Ethernet thông thường.

Vì vậy không có con số “mọi UDP datagram dưới X byte đều đi tốt trên toàn Internet” mà không kèm giả định. Nhiều ứng dụng chọn **payload nhỏ, có chính sách path MTU discovery** hoặc chunking ở tầng ứng dụng để giảm rủi ro.

### 7.2. Payload UDP tối đa và payload nên dùng

Các trường độ dài của IPv4/UDP và giới hạn hệ điều hành đặt giới hạn kỹ thuật cho datagram. Tuy nhiên **giới hạn kỹ thuật tối đa** không phải kích thước thích hợp để gửi mỗi lần. Payload gần tối đa thường gây fragmentation hoặc lỗi đường đi ở nhiều môi trường.

### 7.3. TCP segmentation và IP fragmentation khác nhau

| Cơ chế | Tầng | Ý nghĩa |
| --- | --- | --- |
| **TCP segmentation** | Transport | Chia byte stream thành các segment TCP với sequence numbers |
| **IP fragmentation** | IP | Chia packet IP thành các mảnh theo quy tắc IP |
| **Application chunking** | Ứng dụng | Chia một record/file lớn thành các đơn vị logic có metadata riêng |

Một chương trình tự chia file thành 100 chunk 1 KB **không đồng nghĩa** TCP sẽ gửi đúng 100 segment, và UDP cũng không tự làm việc **ghép lại các chunk ở mức file** thay ứng dụng.

## 8. TCP bảo toàn thứ tự byte theo cách nào?

Ở mức khái niệm, TCP dùng **sequence numbers** để đánh dấu vị trí dữ liệu trong luồng, **acknowledgment** để xác nhận tiến độ đã nhận và **retransmission** khi nhận định dữ liệu bị mất.

~~~text
Sender logical stream:  A B C D E F
Segment S1 chứa A B C
Segment S2 chứa D E F

S2 đến trước:
Receiver có thể giữ S2 tạm thời
Ứng dụng chưa được trao D E F trước A B C

S1 đến sau:
TCP sắp xếp luồng thành A B C D E F
Ứng dụng đọc theo thứ tự.
~~~

### 8.1. Vì sao không đơn giản “một ACK cho mỗi send”?

TCP ACK gắn với **vị trí trong luồng byte**, không gắn với từng lần ứng dụng gọi `send()`. Cơ chế ACK có thể cộng dồn hoặc sử dụng những tùy chọn mở rộng; cách chia segment và nhịp xác nhận không tương ứng một-một với API calls.

### 8.2. Dữ liệu có thể bị giữ lại để duy trì thứ tự

Nếu một segment trước bị mất nhưng segment sau đã đến, việc đảm bảo byte stream **in-order** có thể khiến dữ liệu sau phải đợi trước khi ứng dụng đọc được, dù dữ liệu sau đã đến host. Đây là một dạng **head-of-line blocking** ở tầng luồng TCP.

Không phải mọi hệ thống trên UDP đều tránh được vấn đề tương tự: nếu giao thức tầng ứng dụng yêu cầu phát mọi dữ liệu đúng thứ tự, nó vẫn có thể phải đợi phần thiếu.

### 8.3. Retransmission không phải gửi yêu cầu ứng dụng lần thứ hai

Nếu TCP retransmit một phần byte, receiver TCP nhận diện vị trí byte để tái lập luồng **không tự chuyển thành hai bản sao thông điệp cho ứng dụng** chỉ vì retransmission. Đây là vấn đề **khác với việc client HTTP tự retry một yêu cầu** sau timeout: retry ở tầng ứng dụng có thể tạo hai transaction nếu không có idempotency.

## 9. Luồng byte TCP là hai chiều nhưng không bắt buộc đồng thời hoạt động

Một kết nối TCP thường cung cấp **hai hướng luồng byte** giữa hai endpoint. Ứng dụng có thể gửi và nhận theo những thời điểm khác nhau.

~~~mermaid
flowchart LR
    A["Endpoint A"] -->|"Byte stream A → B"| B["Endpoint B"]
    B -->|"Byte stream B → A"| A
~~~

### 9.1. Half-close

Một ứng dụng có thể gọi `shutdown(socket.SHUT_WR)` theo API hỗ trợ để **đóng chiều gửi** sau khi đã gửi hết dữ liệu, nhưng vẫn tiếp tục **nhận phản hồi** ở chiều còn lại.

~~~text
Client: gửi request bytes
Client: shutdown chiều ghi
Server: đọc tới EOF chiều request
Server: gửi response bytes
Client: vẫn có thể đọc response
~~~

Kiểu giao thức “EOF đánh dấu hết request” có thể hợp lý nếu mỗi kết nối chỉ mang một request và cấu trúc giao tiếp quy định rõ, nhưng nó **không phù hợp** với kết nối giữ lâu để gửi nhiều request xen kẽ.

### 9.2. FIN, RST và các kiểu kết thúc

- **FIN** thường dùng để biểu thị đầu gửi đã **hoàn tất có trật tự** chiều gửi.
- **RST** có thể biểu thị kết nối bị reset/huỷ theo những điều kiện giao thức.
- Timeout, lỗi mạng và tiến trình chết có thể khiến bên kia **không được thông báo ngay lập tức**.

Không được coi “đóng socket ở máy mình” là bằng chứng máy đối diện đã **xử lý nghiệp vụ thành công**.

### 9.3. TCP `recv()` trả `b""` nói lên điều gì?

Trên một TCP stream socket thông thường với yêu cầu `recv` có kích thước dương, `b""` là dấu hiệu **EOF của chiều nhận**: peer đã đóng chiều gửi theo cách làm cho ứng dụng quan sát EOF. Điều này khác với **đọc thiếu dữ liệu** (`b"ABC"` khi mong 10 byte) và khác với **UDP datagram payload rỗng**.

## 10. `send`, `sendall`, `recv`: hiểu đúng hợp đồng API

Với Python socket stream ở chế độ blocking:

- `sock.send(data)` có thể trả **số byte đã được chấp nhận**, ít hơn số byte đề nghị. Caller phải xử lý phần chưa gửi.
- `sock.sendall(data)` cố gửi **toàn bộ** dữ liệu qua các lần gửi nếu không lỗi; khi lỗi xuất hiện, không có bảo đảm đơn giản về **bao nhiêu byte đã được phía peer xử lý**.
- `sock.recv(n)` trả **tối đa n byte**, có thể ít hơn; trên TCP thường `b""` báo EOF.
- Timeout và lỗi socket phải được xử lý theo hợp đồng của API.

### 10.1. Vì sao `sendall` không tạo message boundary?

~~~python
sock.sendall(b"ONE")
sock.sendall(b"TWO")
~~~

`sendall` giúp caller không phải lặp một phần gửi ở chế độ blocking, nhưng vẫn chỉ ghi **sáu byte `ONETWO`** vào stream. Nó **không thêm** độ dài, dấu phân cách hoặc một record header mà receiver có thể dựa vào.

### 10.2. Một đoạn đọc cố định vẫn có thể thiếu

~~~python
chunk = sock.recv(1024)
~~~

Nếu đã tới một phần của frame, đoạn này chỉ nhận phần đó. Parser phải **giữ lại** phần chưa đủ và tiếp tục nhận, không được decode toàn bộ như một JSON hoàn chỉnh theo giả định.

### 10.3. Đọc quá ít rồi bỏ qua byte còn lại

Nếu lệnh `recv(10)` trả 3 byte, **bảy byte còn thiếu không bị TCP tự chuyển thành “message mới”**. Chúng vẫn thuộc cùng luồng logic; ứng dụng phải tiếp tục đọc tới khi đủ frame hoặc gặp điều kiện kết thúc.

## 11. TCP không cung cấp ranh giới thông điệp cho ứng dụng

Giả sử ứng dụng gửi ba JSON:

~~~text
{"n":1}
{"n":2}
{"n":3}
~~~

Với TCP, receiver có thể nhận:

~~~text
recv #1 = b'{"n":1}{"n"'
recv #2 = b':2}{"n":3}'
~~~

**Mã JSON thứ hai bị cắt qua hai lần recv, mã thứ nhất và một phần mã thứ hai lại được gộp trong lần đầu.** Nếu parser cứ gọi `json.loads(recv(...))`, nó có thể báo lỗi dù byte stream đang hợp lệ.

### 11.1. Kết luận về cách parse

Một receiver TCP đúng phải:

1. Nhận byte vào buffer.
2. **Tìm ranh giới thông điệp** theo protocol đã định.
3. Chỉ parse khi đã nhận đủ một frame.
4. Giữ phần byte dư để parse frame tiếp theo.
5. Áp dụng giới hạn kích thước và timeout.
6. Xử lý EOF giữa chừng hoặc frame sai.

Việc chọn framing là **trách nhiệm của giao thức ứng dụng hoặc thư viện tầng cao**, không phải công việc mặc định của TCP.

### 11.2. Tại sao lỗi này thường chỉ xuất hiện sau triển khai?

Trên loopback, những lần gửi/đọc có thể tình cờ rơi vào cách chia gần nhau, khiến `recv` trông như “một lần gửi = một lần nhận”. Khi có thay đổi RTT, congestion, kích thước dữ liệu, Nagle/delayed ACK, load hoặc scheduling, cách chia byte quan sát được thay đổi.

**Một lần test khớp ranh giới không chứng minh chương trình đã thiết kế đúng framing.**

## 12. Các chiến lược framing trên TCP

| Cách framing | Quy tắc | Lợi ích | Cần lưu ý |
| --- | --- | --- | --- |
| **Fixed length** | Mọi record dài đúng N byte | Dễ đọc theo số byte | Lãng phí hoặc không phù hợp dữ liệu biến độ dài |
| **Delimiter-based** | Kết thúc bằng ký hiệu như newline | Thuận tiện cho text line protocol | Cần escape/encoding quy tắc, giới hạn độ dài |
| **Length-prefix** | Header cho biết số byte payload | Hỗ trợ dữ liệu nhị phân, parse rõ | Phải kiểm tra length, endian, overflow và size cap |
| **Self-describing parser** | Grammar cho biết frame hoàn chỉnh | Linh hoạt khi có format chuẩn | Parser phức tạp, cần chống đầu vào độc hại |
| **Connection close/EOF** | Đọc tới EOF là hết nội dung | Đơn giản cho một dữ liệu/chiều | Không tiện multiplex nhiều message trên một stream |

### 12.1. Fixed-size frame

Nếu mỗi record đúng 16 byte:

~~~text
Record 1: 16 byte
Record 2: 16 byte
Record 3: 16 byte
~~~

Receiver vẫn phải lặp `recv` để lấy **đủ 16 byte mỗi record**. “Fixed-size” **không có nghĩa** `recv(16)` chắc chắn trả 16 byte trong một lần.

### 12.2. Delimiter: newline

Ví dụ:

~~~text
LOGIN alice\n
PING\n
QUIT\n
~~~

Nếu payload có thể chứa newline, giao thức phải quy định **escape, quoting hoặc encode**. Khi sử dụng JSON Lines/NDJSON, mỗi dòng thường là một JSON value được biểu diễn **trên một dòng**, cần thống nhất encoding, giới hạn byte, quy tắc newline và điều kiện lỗi.

### 12.3. Length-prefix

Một giao thức đơn giản:

~~~text
+-------------------+---------------------------+
| 4-byte length     | length byte payload       |
| unsigned, big-end | application-defined bytes |
+-------------------+---------------------------+
~~~

Header luôn **4 byte**, mô tả độ dài **payload**, không tính chính header. Với payload `b"CAT"`, frame:

~~~text
Header length = 3 = 0x00000003
Payload = 43 41 54
Frame = 00 00 00 03 43 41 54
~~~

Receiver phải đọc **đủ 4 byte header**, rồi đọc **đúng length byte payload**. Sau đó các byte tiếp theo — nếu có — thuộc frame mới.

## 13. Vấn đề byte order: hằng số và header

Giả sử length = 258 thập phân:

\[
258 = \texttt{0x00000102}.
\]

Với **big-endian**, header bốn byte là:

~~~text
00 00 01 02
~~~

Với **little-endian**, bốn byte sẽ là:

~~~text
02 01 00 00
~~~

Hai bên phải **đồng ý byte order**, vì TCP và UDP **không tự giải thích** số nguyên trong payload ứng dụng. Trong các giao thức Internet, big-endian thường được gọi là *network byte order*, nhưng một giao thức tự định nghĩa vẫn phải **ghi rõ**.

### 13.1. Byte count không phải character count

~~~python
text = "Việt Nam"
payload = text.encode("utf-8")

length = len(payload)  # Độ dài header phải tính bằng byte.
header = length.to_bytes(4, byteorder="big")
assert int.from_bytes(header, "big") == len(payload)
~~~

Vì ký tự Unicode có thể cần nhiều byte UTF-8, không được dùng `len(text)` để xác định length của payload UTF-8 nếu wire format định nghĩa length theo byte.

### 13.2. Kiểm tra input không tin cậy

Một client độc hại có thể gửi header yêu cầu payload dài 4 GiB rồi không gửi gì thêm. Receiver **không nên** cấp ngay buffer khổng lồ hoặc chờ vô hạn chỉ dựa vào length chưa được xác minh.

Cần:

- `MAX_FRAME_SIZE` rõ ràng.
- Kiểm tra length **trước cấp phát**.
- Timeout/điều kiện hủy phù hợp.
- Đóng kết nối hoặc phản hồi lỗi khi length không hợp lệ.
- Giới hạn số connection/frame đang chờ.

**Framing đúng là điều kiện cần của tính đúng và độ bền vững**, không chỉ mẹo decode.

## 14. Phân biệt gửi thành công với đối tác đã xử lý

Giả sử client gửi yêu cầu tạo đơn hàng trên TCP:

~~~text
Client gửi request
Server nhận request, commit DB
Server gửi response
Response bị mất hoặc client timeout trước khi nhận
~~~

Client thấy **timeout**, nhưng server **có thể đã commit**. Nếu client gửi lại cùng request mà server không nhận diện trùng, có thể tạo **hai đơn hàng**.

### 14.1. Ba mức thành công

| Mức | Ví dụ trạng thái | Điều chưa thể suy ra |
| --- | --- | --- |
| Buffer gửi local chấp nhận byte | `sendall` không báo lỗi | Peer đã parse hoặc xử lý |
| Vận chuyển TCP tiến triển | TCP ACK cho byte | Ứng dụng peer đã commit DB |
| Phản hồi nghiệp vụ xác nhận | Server trả ID đơn hàng | Nếu response thất lạc, client có thể chưa biết kết quả |

Một **TCP acknowledgment** không phải “ACK nghiệp vụ”. Nó thường phản ánh tình trạng byte ở tầng TCP nhận, không xác nhận đã ghi dữ liệu vĩnh viễn.

### 14.2. Idempotency key

Để xử lý retry:

~~~text
Request ID: 87b2...
Operation: create_order(product, quantity)

Server:
  nếu ID đã có kết quả bền vững -> trả lại kết quả cũ
  nếu chưa có -> xử lý dưới transaction/constraint phù hợp
  lưu ID + kết quả theo cùng hợp đồng commit
~~~

Không nên giải quyết vấn đề này bằng “chỉ bật TCP reliability” hoặc “gửi lại nếu timeout” mà không quy định idempotency.

## 15. TCP connection setup và vòng đời

TCP thường thiết lập một kết nối theo **three-way handshake**:

~~~mermaid
sequenceDiagram
    participant C as Client TCP
    participant S as Server TCP
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: Luồng byte TCP sẵn sàng theo trạng thái kết nối
~~~

Hình minh họa quá trình cơ bản; các tính năng như **TCP Fast Open**, retransmission handshake hoặc cơ chế khác có thể thay đổi những quan sát chi tiết.

### 15.1. Hai thành phần làm nên endpoint TCP

Một endpoint mạng có thể được mô tả bởi **địa chỉ IP và cổng (port)**. Một kết nối TCP thông thường được nhận diện trong stack bằng tổ hợp địa chỉ/cổng nguồn và đích cùng ngữ cảnh protocol (thường gọi *4-tuple*).

Ví dụ:

~~~text
Client endpoint: 192.0.2.10:53000
Server endpoint: 198.51.100.20:443
TCP connection: tổ hợp hai endpoint tương ứng
~~~

Hai địa chỉ trên thuộc những dải địa chỉ ví dụ dành cho tài liệu, không phải lời khẳng định về máy chủ thực.

### 15.2. Server listening socket và accepted socket

Với API TCP thông thường:

1. Server tạo socket `SOCK_STREAM`.
2. `bind` vào địa chỉ/port phù hợp.
3. `listen` để nhận yêu cầu kết nối.
4. `accept` tạo **socket đại diện cho một kết nối đã được chấp nhận**, thường dùng riêng với từng client.

Listening socket **không phải** nơi server gọi `recv` byte dữ liệu nghiệp vụ từ mọi client. Server đọc/ghi qua socket kết nối được chấp nhận.

### 15.3. Kết nối TCP không giống session ứng dụng

Một session đăng nhập có thể vượt qua nhiều kết nối TCP; một kết nối TCP có thể mang nhiều HTTP request theo giao thức áp dụng. Không được coi “TCP socket còn mở” là bằng chứng user còn đăng nhập hợp lệ.

## 16. Cơ chế tin cậy TCP: ACK, retransmission, flow và congestion

TCP còn làm nhiều việc hơn “chia byte thành segment”:

| Cơ chế | Mục tiêu | Không nên nhầm với |
| --- | --- | --- |
| Sequence numbers | Theo dõi vị trí byte trong stream | ID message của ứng dụng |
| ACK | Phản hồi tiến độ nhận byte theo cơ chế TCP | Xác nhận DB commit |
| Retransmission | Gửi lại dữ liệu được xác định là thiếu | Retry nguyên request nghiệp vụ |
| Receive window/flow control | Không đẩy dữ liệu vượt khả năng buffer nhận theo quy tắc | Giới hạn số đơn hàng trong DB |
| Congestion control | Điều chỉnh tốc độ gửi theo trạng thái/tắc nghẽn mạng | Backpressure ứng dụng đầy đủ |
| Checksum TCP | Phát hiện một số lỗi truyền dữ liệu | Bảo mật chống sửa thông điệp |

### 16.1. Flow control và congestion control khác nhau

**Flow control** quan tâm: “Peer có đủ khả năng nhận/giữ byte chưa?”  
**Congestion control** quan tâm: “Đường mạng có dấu hiệu quá tải khiến cần giảm tốc độ gửi không?”

Một server có thể đọc socket rất chậm làm receive window nhỏ, dù mạng không congested. Ngược lại, peer có buffer lớn nhưng đường mạng congested vẫn khiến bên gửi phải điều chỉnh tốc độ theo thuật toán.

### 16.2. Điều gì xảy ra khi peer đọc quá chậm?

Trong mô hình thông thường, dữ liệu nằm trong buffer TCP có giới hạn. Khi ứng dụng peer không đọc đủ nhanh, cơ chế flow control và bộ đệm có thể khiến `send`/`sendall` phía gửi **chặn, trả phần dữ liệu hoặc báo lỗi/timeout** tùy chế độ socket.

Không được mặc định bộ đệm socket là vô hạn, cũng không được dùng `sendall` như một phép gửi không bao giờ block.

### 16.3. Retransmission vẫn có thể mất thời gian

Truyền lại và kiểm soát tắc nghẽn giúp TCP khôi phục khi có thể, nhưng có thể làm **latency tăng**. Với ứng dụng tương tác nhạy thời gian như trạng thái vị trí liên tục, đôi khi một mẫu dữ liệu cũ đã quá hạn sử dụng trước khi được truyền lại thành công.

Đó là một trong những lý do ứng dụng cân nhắc UDP hoặc giao thức chạy trên UDP với chính sách phù hợp cho từng loại dữ liệu.

## 17. Cài đặt hàm `recv_exact`: đọc đúng N byte từ TCP

Bài toán: sau khi đọc header, parser biết cần chính xác N byte. Nhưng mỗi lần `recv` có thể trả từ **một số byte dương tới N** khi có dữ liệu, hoặc trả EOF/lỗi. Vì vậy phải lặp:

~~~python
def recv_exact(sock, count: int, *, allow_eof: bool = False):
    """Đọc đúng count byte từ TCP socket blocking.

    Trả None khi EOF đến NGAY ĐẦU và allow_eof=True.
    EOF sau khi đã đọc một phần là lỗi frame chưa hoàn chỉnh.
    Timeout/lỗi socket được đưa cho caller xử lý.
    """
    if type(count) is not int or count < 0:
        raise ValueError("count phải là số nguyên không âm")

    chunks = []
    remaining = count
    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            if allow_eof and remaining == count:
                return None
            raise EOFError("TCP đóng trước khi đọc đủ số byte")
        chunks.append(part)
        remaining -= len(part)
    return b"".join(chunks)
~~~

### 17.1. Những bảo đảm và giả định

- Hàm được thiết kế cho **socket TCP blocking thông thường** với `recv` trả bytes.
- Khi `count=0`, trả `b""` ngay; **không gọi `recv(0)`** để tránh nhập nhằng.
- Chỉ cho phép EOF sạch ở **đầu frame** khi `allow_eof=True`.
- Nếu `recv` trả `b""` sau khi đã nhận một phần, báo **frame bị cắt**, không trả payload thiếu như thành công.
- Không xử lý socket nonblocking với `BlockingIOError`; chương trình nonblocking phải dùng event loop hoặc cơ chế readiness thích hợp.
- Timeout/exception khi đang đọc một phần phải khiến caller **hủy parser hoặc giữ chính xác trạng thái đã đọc**. Nếu không có cơ chế lưu trạng thái, cách đơn giản và an toàn là **đóng kết nối**, không đọc tiếp như bắt đầu frame mới.

### 17.2. Vì sao không chỉ dùng `sock.recv(N)`?

Trong stream, một lần `recv(N)` **không có nghĩa** trả đủ N byte. Một parser không kiểm tra số byte nhận có thể:

- Giải mã sai số nguyên vì thiếu header.
- Cắt payload hoặc đọc nhầm phần frame tiếp.
- Báo lỗi JSON ngẫu nhiên theo tốc độ mạng.
- Xử lý frame chưa đủ dữ liệu như request hợp lệ.

Hàm `recv_exact` làm rõ một **hợp đồng nội bộ**: thành công nghĩa là nhận **đúng số byte** được yêu cầu, trừ trường hợp EOF đầu frame được cho phép tường minh.

### 17.3. Không được lặp vô hạn mà không có chính sách tài nguyên

Nếu peer gửi 2 byte của header rồi im lặng, một socket blocking không timeout có thể đợi rất lâu. Cần đặt **deadline/timeout**, chính sách hủy và giới hạn số kết nối chưa hoàn tất trong server.

## 18. Hoàn thiện giao thức TCP length-prefix có giới hạn

Quy ước của một giao thức **tự định nghĩa chỉ để học**:

- Header gồm **4 byte unsigned big-endian**.
- Length là số byte payload, **không tính header**.
- Payload dài từ **0 đến 1 MiB** (\(2^{20}\) byte).
- Trên một kết nối có thể có **nhiều frame liên tiếp**.
- EOF tại đầu một header được xem là **hết stream có trật tự**.
- EOF giữa header hoặc payload là **lỗi frame không hoàn chỉnh**.
- Payload là byte tùy ý; encoding/schema được thỏa thuận riêng.

~~~python
HEADER_SIZE = 4
MAX_FRAME_SIZE = 1024 * 1024


def send_frame(sock, payload: bytes) -> None:
    if not isinstance(payload, bytes):
        raise TypeError("payload phải là bytes")
    if len(payload) > MAX_FRAME_SIZE:
        raise ValueError("Frame vượt giới hạn 1 MiB")

    header = len(payload).to_bytes(HEADER_SIZE, byteorder="big")
    sock.sendall(header + payload)


def receive_frame(sock):
    header = recv_exact(sock, HEADER_SIZE, allow_eof=True)
    if header is None:
        return None

    length = int.from_bytes(header, byteorder="big")
    if length > MAX_FRAME_SIZE:
        raise ValueError(f"Frame quá lớn: {length} byte")
    return recv_exact(sock, length)
~~~

Hàm `receive_frame` phân biệt rõ:

| Tình huống | Kết quả |
| --- | --- |
| Header đủ, length=0 | `b""` (**frame rỗng hợp lệ**) |
| Header đủ, payload N byte đầy đủ | Trả đúng N byte |
| EOF ngay đầu header | `None` (**hết stream**) |
| EOF giữa header/payload | `EOFError` |
| Length lớn hơn 1 MiB | `ValueError` |
| Socket timeout / reset | Exception từ socket được chuyển tới caller |

### 18.1. Vì sao trả `None` thay vì `b""` ở EOF?

Do giao thức cho phép **payload rỗng**, nếu vừa dùng `b""` cho EOF vừa dùng `b""` cho frame length=0 thì caller không phân biệt được hai trạng thái. Dùng `None` cho EOF giải quyết nhập nhằng này.

### 18.2. Đọc header trước khi cấp phát

Không thể cấp buffer 4 GiB chỉ vì header nói “payload dài 4 GiB”. Trong hàm trên, `length > MAX_FRAME_SIZE` được kiểm tra **trước khi đọc payload**.

Trong hệ sản xuất còn cần quản lý **tổng bộ nhớ của tất cả kết nối**. Nếu 10.000 kết nối đều hợp lệ và mỗi frame tới gần 1 MiB, giới hạn 1 MiB **cho từng frame** vẫn cho phép tiêu thụ tài nguyên lớn khi xử lý đồng thời.

### 18.3. `sendall` không báo peer xử lý xong

Ngay cả khi `send_frame` trả về bình thường, server không thể kết luận client đã nhận đầy đủ hoặc parse thành công. Nếu cần xác nhận tầng ứng dụng, thiết kế **response message có request ID**, timeout và quy tắc retry riêng.

## 19. Ví dụ TCP server/client có framing đúng

Ví dụ dùng **loopback IPv4** `127.0.0.1`, một kết nối thử nghiệm và một frame request/response. Không cần phụ thuộc công cụ ngoài thư viện chuẩn Python.

### 19.1. TCP server

Mã sau **dùng lại** `recv_exact`, `receive_frame`, `send_frame` ở phần 17–18; khi thực hành, đặt các định nghĩa ấy trước mã server.

~~~python
import socket

HOST = "127.0.0.1"
TCP_PORT = 50506


def serve_once() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((HOST, TCP_PORT))
        server.listen(1)
        print("TCP server đang lắng nghe...")

        conn, peer = server.accept()
        with conn:
            conn.settimeout(10.0)
            payload = receive_frame(conn)
            if payload is None:
                print("Peer đóng chiều gửi khi chưa có frame")
                return

            print("Peer:", peer, "payload:", payload)
            # ACK echo có thêm 4 byte tiền tố, phải giữ trong giới hạn frame.
            if len(payload) <= MAX_FRAME_SIZE - len(b"ACK:"):
                reply = b"ACK:" + payload
            else:
                reply = b"ERR:ECHO_TOO_LARGE"
            send_frame(conn, reply)
~~~

Ví dụ này không chạy server ở thời điểm soạn bài. Khi thực hành, mở một terminal chạy server và một terminal chạy client, bảo đảm firewall/quyền cổng phù hợp.

### 19.2. TCP client

~~~python
import socket

HOST = "127.0.0.1"
TCP_PORT = 50506


def tcp_roundtrip(payload: bytes) -> bytes:
    with socket.create_connection((HOST, TCP_PORT), timeout=10.0) as sock:
        sock.settimeout(10.0)
        send_frame(sock, payload)
        reply = receive_frame(sock)
        if reply is None:
            raise EOFError("Server đóng trước khi trả frame")
        return reply


if __name__ == "__main__":
    result = tcp_roundtrip(b"HELLO")
    assert result == b"ACK:HELLO"
    print(result)
~~~

### 19.3. Chọn test có giá trị

Trong cùng máy thử:

- Payload `b"HELLO"` → response `b"ACK:HELLO"`.
- Payload `b""` → response `b"ACK:"`, **không nhầm với EOF**.
- Payload chứa `b"\x00"` → transport vẫn xử lý byte 0, không coi là kết thúc chuỗi C.
- Frame có header length lớn hơn giới hạn → receiver từ chối.
- Chỉ gửi 2 byte header rồi đóng → `EOFError`.
- Chỉ gửi đủ header nhưng thiếu payload rồi đóng → `EOFError`.
- Gửi hai frame liên tiếp trên cùng kết nối, receiver gọi `receive_frame` hai lần → hai payload tách đúng dù `recv` chia thế nào.

Ví dụ `serve_once` chỉ đọc **một frame** nên để thực sự thử hai frame trên một kết nối cần viết **vòng đọc frame** ở server. Không được coi bản demo một request là máy chủ sản xuất với xử lý đa kết nối, authentication, backpressure và shutdown hoàn chỉnh.

### 19.4. Điều gì xảy ra nếu client không đọc phản hồi?

Nếu peer không đọc, kernel buffer có giới hạn và `send_frame` có thể chặn hoặc lỗi. Server thực tế phải có timeout, giới hạn connection, xử lý cancel và khả năng ghi một phần khi dùng nonblocking I/O.

## 20. Tại sao không dùng `recv(4096)` rồi `json.loads`?

Đây là mẫu **sai trên TCP**:

~~~python
# SAI: Một recv không tương ứng một JSON message.
# data = conn.recv(4096)
# request = json.loads(data.decode("utf-8"))
~~~

Nếu luồng chứa `{"x":1}{"x":2}`, `json.loads` trên cả hai JSON dính liền thường báo **extra data**. Nếu chỉ có `{"x":`, parser báo nội dung chưa đủ. Cả hai đều có thể xảy ra mà **TCP không làm sai thứ tự byte**.

Mẫu đúng theo length-prefix:

~~~python
import json


def send_json(sock, value) -> None:
    encoded = json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    send_frame(sock, encoded)


def receive_json(sock):
    frame = receive_frame(sock)
    if frame is None:
        return None
    # Giao thức này không quy ước JSON null là EOF:
    # hàm đang dùng None cho EOF; nếu JSON null được chấp nhận,
    # phải dùng kiểu kết quả có tag riêng thay vì trả cùng None.
    return json.loads(frame.decode("utf-8"))
~~~

**Lưu ý về giao diện của `receive_json`:** đoạn mã phù hợp khi protocol ứng dụng **không sử dụng JSON `null` ở top-level**, hoặc caller có quy tắc nhận diện EOF tách biệt. Nếu muốn cho phép mọi giá trị JSON (kể cả `null`), hãy trả một tuple kiểu `(has_frame, value)` để tránh nhập nhằng, ví dụ `(False, None)` ở EOF và `(True, None)` cho JSON null.

### 20.1. Tách transport, framing và validation

Pipeline xử lý:

~~~text
TCP socket bytes
    -> receive_frame: tìm ranh giới payload
    -> UTF-8 decode: byte -> ký tự
    -> JSON parser: ký tự -> giá trị JSON
    -> Schema validation: cấu trúc -> yêu cầu nghiệp vụ hợp lệ
    -> Authorization và xử lý
~~~

Mỗi bước có loại lỗi riêng. Không nên coi “JSON parse thành công” đồng nghĩa người dùng có quyền tạo đơn hàng.

### 20.2. Vì sao chỉ dùng dấu `}` để tìm hết JSON là sai?

Một JSON object có thể chứa object lồng nhau hoặc ký tự `}` trong string được escape. Parser tự chia theo byte đầu tiên là `}` không tuân thủ grammar. Hãy dùng **framing rõ** hoặc JSON streaming parser thực sự hiểu cú pháp.

## 21. UDP socket: gửi/nhận datagram bằng Python

Khác với TCP, UDP socket thường dùng `SOCK_DGRAM` và thao tác **`sendto`/`recvfrom`**:

~~~python
import socket

HOST = "127.0.0.1"
UDP_PORT = 50507


def udp_echo_once() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((HOST, UDP_PORT))
        sock.settimeout(10.0)

        data, peer = sock.recvfrom(2048)
        print("Datagram từ:", peer, "payload:", data)
        sock.sendto(data, peer)
~~~

Client:

~~~python
import socket

HOST = "127.0.0.1"
UDP_PORT = 50507


def udp_roundtrip(payload: bytes) -> bytes:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(3.0)
        sock.sendto(payload, (HOST, UDP_PORT))
        response, peer = sock.recvfrom(2048)
        if peer != (HOST, UDP_PORT):
            raise RuntimeError("Response từ endpoint không mong đợi")
        return response


if __name__ == "__main__":
    result = udp_roundtrip(b"HELLO")
    assert result == b"HELLO"
~~~

**Giới hạn demo:** không xác thực danh tính endpoint, không bảo đảm giao hàng, không phân biệt phản hồi cũ với phản hồi mới, không có retry, và `recvfrom(2048)` có thể **cắt cụt datagram lớn hơn buffer** theo API. Loopback không thể chứng minh kết quả trên Internet thực.

### 21.1. UDP server có cần gọi `accept` không?

Không theo cách TCP server hoạt động. Socket UDP có thể nhận nhiều datagram từ nhiều địa chỉ nguồn qua **cùng một socket**, và `recvfrom` trả **payload cùng thông tin peer**. Nó không tạo một stream socket mới cho mỗi datagram như TCP `accept`.

### 21.2. Datagram rỗng trong ví dụ

Nếu client gửi payload `b""`, receiver có thể nhận một **datagram không có payload**. Không dùng `if not data: break` trong UDP như quy tắc EOF TCP. Nếu protocol của bạn cần phân biệt heartbeat rỗng và payload không hợp lệ, phải định nghĩa rõ.

## 22. Truncation: datagram đến nhưng buffer không đủ

Với nhiều socket API, mỗi lần `recvfrom(n)` nhận **một datagram** với tối đa n byte payload. Nếu datagram dài hơn n, phần dư có thể **bị bỏ**, không xuất hiện như “nửa còn lại của cùng datagram” ở lần `recvfrom` tiếp theo.

~~~text
Sender gửi 1 datagram: ABCDEFGHIJ (10 byte)
Receiver dùng recvfrom(4):
    nhận ABCD
    phần còn lại không nhất thiết được trả qua recvfrom tiếp
~~~

Đó là khác biệt bản chất:

- **TCP:** đọc 4 byte của luồng 10 byte, sáu byte còn lại thuộc stream sẽ còn có thể đọc tiếp nếu kết nối hoạt động.
- **UDP:** nhận với buffer 4 byte quá nhỏ có thể làm **mất phần dư của datagram đó**; `recvfrom` tiếp theo là một datagram mới.

### 22.1. Một wire format UDP tự định nghĩa có kiểm tra độ dài

Vì UDP đã có ranh giới datagram, ta **không cần length-prefix để tìm ranh giới datagram**. Nhưng có thể thêm **header phiên bản và độ dài** để phát hiện payload bị cắt, sai định dạng hoặc không đúng schema ứng dụng.

Quy ước demo:

- Byte đầu: `version = 1`.
- Hai byte tiếp: độ dài payload **unsigned big-endian**.
- Payload tối đa **1000 byte** trong demo, một lựa chọn ứng dụng, **không phải MTU bảo đảm**.

~~~python
UDP_APP_MAX = 1000
UDP_HEADER = 3


def make_udp_packet(payload: bytes) -> bytes:
    if not isinstance(payload, bytes):
        raise TypeError("payload phải là bytes")
    if len(payload) > UDP_APP_MAX:
        raise ValueError("Payload ứng dụng quá lớn")
    return b"\x01" + len(payload).to_bytes(2, "big") + payload


def parse_udp_packet(packet: bytes) -> bytes:
    if len(packet) < UDP_HEADER:
        raise ValueError("Thiếu header")
    if len(packet) > UDP_HEADER + UDP_APP_MAX:
        raise ValueError("Datagram vượt giới hạn")
    if packet[0] != 1:
        raise ValueError("Sai phiên bản")
    expected = int.from_bytes(packet[1:3], "big")
    actual = len(packet) - UDP_HEADER
    if expected != actual or expected > UDP_APP_MAX:
        raise ValueError("Độ dài không khớp / datagram bị cắt")
    return packet[3:]


packet = make_udp_packet(b"HELLO")
assert parse_udp_packet(packet) == b"HELLO"
assert parse_udp_packet(make_udp_packet(b"")) == b""
~~~

### 22.2. Nhận thêm một byte để phát hiện oversize

~~~python
packet, peer = sock.recvfrom(UDP_HEADER + UDP_APP_MAX + 1)
data = parse_udp_packet(packet)
~~~

Khi datagram lớn hơn giới hạn ứng dụng, buffer `MAX + header + 1` giúp nhận **tối thiểu một byte ngoài giới hạn** trong nhiều tình huống để hàm parse bác bỏ. Nếu API hỗ trợ `recvmsg` và cờ **`MSG_TRUNC`**, có thể dùng cơ chế thích hợp để phát hiện truncation theo hệ điều hành.

**Giới hạn:** cơ chế phiên bản/length này **không xác thực** người gửi và **không bảo đảm** datagram đến. Đây là một ví dụ **kiểm tra định dạng**. Với ứng dụng thực còn cần authentication, replay protection và xử lý packet quá lớn theo OS.

### 22.3. Vì sao không tự tái dựng “phần dư” bằng lần nhận sau?

UDP không đưa phần dư của một datagram bị cắt thành message kế tiếp. Muốn truyền dữ liệu lớn, ứng dụng phải thiết kế **chunking có ID, index, tổng số byte, timeout và giới hạn bộ nhớ**, hoặc chọn transport/giao thức phù hợp đã cung cấp cơ chế cần thiết.

## 23. Lost, reordered, duplicated: ứng dụng UDP xử lý thế nào?

Giả sử client gửi vị trí người chơi:

~~~text
Datagram #100: x = 10
Datagram #101: x = 11
Datagram #102: x = 12
~~~

Receiver có thể thấy:

~~~text
#100 đến
#102 đến
#101 đến muộn
~~~

Nếu trạng thái cần **mới nhất**, áp dụng #101 sau #102 sẽ làm nhân vật **lùi về vị trí cũ**. Ứng dụng có thể dùng **sequence number hoặc timestamp có hợp đồng** để bỏ dữ liệu đã quá hạn.

### 23.1. Sequence number không tự cho biết packet đã mất vĩnh viễn

Nếu nhận #100 rồi #102, ứng dụng thấy khoảng trống #101. Nhưng #101 có thể **đến muộn** hoặc **không bao giờ đến**. Nếu công việc là cập nhật vị trí mới nhất, có thể bỏ qua #101; nếu là một lệnh chuyển tiền, không thể tùy ý bỏ mà không có giao thức tin cậy và idempotency.

### 23.2. Mốc thời gian và đồng hồ

Timestamp đến từ hai máy có thể bị **clock skew**, bị điều chỉnh hoặc dùng những mốc thời gian không đồng bộ. Nếu cần so thứ tự **trong một luồng phát**, sequence number do sender quản lý có thể đơn giản hơn. Tuy nhiên phải xử lý **wraparound**, restart và session ID.

### 23.3. Retry sinh ra duplicate ở đâu?

Ngay cả khi một datagram được mạng chuyển một lần, ứng dụng có thể gửi lại **cùng lệnh** vì không thấy ACK. Receiver có thể nhận lệnh lần đầu **và** lệnh retry. **Deduplication và idempotency** là trách nhiệm của giao thức ứng dụng khi cần tránh tác dụng trùng.

## 24. Thêm độ tin cậy cho UDP không chỉ là “gửi lại”

Một giao thức yêu cầu nhận đủ message trên UDP có thể cần:

1. **Message ID/sequence number** để nhận diện dữ liệu.
2. **ACK/NACK hoặc timeout** để phát hiện thiếu.
3. **Retransmission** của các message chưa xác nhận.
4. **Duplicate suppression** để không xử lý một yêu cầu nhiều lần.
5. **Buffer và sắp thứ tự** nếu giao thức cần in-order.
6. **Flow control** để không đẩy nhanh hơn khả năng receiver xử lý.
7. **Congestion control** để không gây tắc nghẽn mạng.
8. **Session management**, authentication, mã hóa khi cần.
9. **Giới hạn retry, deadline, backoff** để tránh gửi mãi.

### 24.1. Một ví dụ Stop-and-Wait ARQ ở mức khái niệm

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: DATA(seq=10, payload=X)
    Note over R: Nhận và ghi nhớ seq=10
    R--xS: ACK(seq=10) bị mất
    Note over S: Timeout, sender retry
    S->>R: DATA(seq=10, payload=X) lần nữa
    Note over R: Nhận duplicate, không áp dụng X lần hai
    R-->>S: ACK(seq=10)
~~~

**Đây chỉ là minh họa.** Một giao thức thực phải định nghĩa trạng thái session, thời gian timeout, chính sách resend, bộ đếm sequence, xử lý reset/restart và hệ thống nhận lưu kết quả tới khi nào.

### 24.2. ACK không đồng nghĩa thành công nghiệp vụ

ACK của giao thức tự thiết kế có thể mang nghĩa “datagram được nhận ở network handler” hoặc “đã commit yêu cầu vào DB”. Hai ý nghĩa rất khác. Phải đặt tên và tài liệu giao thức rõ ràng.

### 24.3. Khi nào không cần retransmit?

Với dữ liệu **hết hạn rất nhanh** (ví dụ trạng thái vị trí mới nhất), gửi lại bản cũ có thể kém giá trị hơn gửi snapshot mới. Nhưng với **lệnh đặt hàng**, dữ liệu không thể tự bỏ qua, nên phải có retry/idempotency hoặc dùng giao thức hỗ trợ độ tin cậy kết hợp giao dịch.

## 25. Độ trễ và thông lượng: TCP hay UDP nhanh hơn?

Không có đáp án phổ quát. Cần nhìn cấu trúc dữ liệu và yêu cầu:

- **Handshake/setup:** TCP thường có chi phí thiết lập ban đầu; UDP cơ bản không có TCP-style handshake.
- **Tính tin cậy:** TCP retransmit, có thể tăng latency khi mất dữ liệu; ứng dụng UDP có thể chọn bỏ bản cũ.
- **Giao thức chạy trên UDP:** QUIC lại có handshake, mã hóa, congestion và reliability riêng.
- **Network path:** router, NAT, firewall có thể đối xử với transport khác nhau.
- **Packet size:** UDP datagram quá lớn có thể chịu fragmentation; TCP segmentation được stack xử lý.
- **CPU/memory:** TLS, encryption, serialization, copies, socket buffers và scheduling đều có chi phí.
- **Load:** khi tắc nghẽn, việc không kiểm soát tốc độ gửi UDP có thể làm loss và chất lượng tổng thể tệ đi.

### 25.1. Phân rã thời gian theo yêu cầu

Một mô hình khái niệm:

\[
T_{\mathrm{response}}\approx
T_{\mathrm{setup}}+
T_{\mathrm{queue}}+
T_{\mathrm{network}}+
T_{\mathrm{processing}}+
T_{\mathrm{retry}}.
\]

Các thành phần có thể **chồng lấp** khi pipeline, streaming hoặc multiplex, nên dấu cộng ở đây là mô hình định tính, không phải công thức vật lý chính xác cho mọi giao thức.

### 25.2. Một packet ngắn không nhất thiết trả lời nhanh nhất

UDP có thể gửi datagram nhỏ ngay nhưng server thiếu dữ liệu để xử lý, hoặc response bị loss và client timeout. TCP có thể cần setup nhưng kết nối được **tái sử dụng**, và thư viện cấp cao xử lý framing/reliability tốt hơn. So sánh phải đo **toàn request**, không chỉ thời gian `sendto` của một đoạn mã.

### 25.3. Nagle, delayed ACK và `TCP_NODELAY`

Trên TCP, cơ chế như **Nagle algorithm** và **delayed ACK** có thể ảnh hưởng latency của những lần ghi nhỏ trong một số trường hợp. `TCP_NODELAY` thường liên quan vô hiệu hóa Nagle trong stack hỗ trợ.

Nhưng **không phải cứ bật `TCP_NODELAY` thì mọi ứng dụng nhanh hơn**: nó có thể tăng số segment nhỏ, overhead và tác động congestion. Hãy kiểm tra vấn đề cụ thể, framing, buffer và đo trong môi trường mục tiêu.

## 26. Head-of-line blocking ở những tầng khác nhau

**Head-of-line (HOL) blocking** mô tả việc dữ liệu/công việc phía sau phải chờ một thành phần phía trước.

### 26.1. TCP stream ordering

Nếu byte ở vị trí sớm trong một luồng TCP chưa được tái lập, byte tới sau có thể bị giữ lại trước khi giao cho ứng dụng, dù phần sau đã đến host.

### 26.2. Hàng đợi của ứng dụng

Một web server có thể xử lý yêu cầu theo một hàng đợi tuần tự, khiến một request chậm làm những request sau đợi, **ngay cả khi transport khác đi**. Đổi TCP sang UDP không tự sửa được queue thiết kế kém.

### 26.3. Nhiều luồng logic trên một kết nối

Một protocol có thể **multiplex** nhiều stream logic trên cùng connection. Nếu toàn bộ dựa trên một TCP stream bên dưới, một sự cố mất byte ở TCP có thể tạm ảnh hưởng việc giao dữ liệu thuộc nhiều luồng logic theo cơ chế tương ứng.

QUIC cung cấp **các stream có thứ tự riêng**, giảm một dạng HOL blocking giữa các stream tại tầng transport, nhưng vẫn có các giới hạn chung như congestion, flow control, đường mạng và HOL ở tầng ứng dụng.

### 26.4. “Không có HOL” tuyệt đối là tuyên bố sai

Bất kỳ hệ thống nào có phụ thuộc “phải xử lý A trước B” đều có thể phải chờ A. Thiết kế tốt cần phân biệt **HOL do transport** và **HOL do thứ tự nghiệp vụ thực sự bắt buộc**.

## 27. TLS, DTLS và mã hóa không thay đổi bản chất byte/datagram

Trên mạng không tin cậy, TCP/UDP cơ bản **không cung cấp sẵn xác thực danh tính và mã hóa toàn bộ dữ liệu ứng dụng**. Có những giao thức bảo mật phía trên hoặc tích hợp:

| Tình huống | Ví dụ cơ chế | Lưu ý |
| --- | --- | --- |
| Dữ liệu ứng dụng trên TCP | **TLS** (ví dụ HTTPS qua HTTP/1.1 hoặc HTTP/2) | Bảo vệ kênh theo phiên TLS, nhưng API ứng dụng vẫn cần framing |
| Bảo vệ giao thức kiểu datagram | **DTLS** | Được thiết kế cho transport datagram với những cơ chế khác TLS stream |
| HTTP/3 | **QUIC trên UDP**, tích hợp TLS 1.3 theo thiết kế QUIC | Có reliable streams và cơ chế transport riêng |
| UDP thuần | Có thể không có bảo vệ nội dung | Phải bổ sung authentication/encryption nếu dữ liệu nhạy cảm |

### 27.1. TLS record không phải thông điệp ứng dụng

TLS có cơ chế **record** bên trong để bảo vệ dữ liệu, nhưng khi ứng dụng đọc từ một **TLS stream API**, các lần đọc vẫn có thể nhận các phần byte không khớp từng `write` của peer. **Không được dùng ranh giới TLS record như message boundary của protocol ứng dụng**.

### 27.2. Mã hóa không tự ngăn gửi trùng thao tác

TLS có thể bảo vệ nội dung và peer authentication trong cấu hình đúng, nhưng nếu client **gửi lại** cùng lệnh sau timeout, phía server vẫn cần **idempotency** để tránh tạo tác dụng nghiệp vụ hai lần.

### 27.3. UDP có checksum nhưng không có authentication

Checksum TCP/UDP nhằm phát hiện một số lỗi dữ liệu ngẫu nhiên, **không chống được một đối thủ chủ động sửa/gửi packet**. Không dùng UDP checksum để thay MAC/AEAD hoặc xác thực tầng ứng dụng.

## 28. QUIC: UDP làm nền cho transport có stream đáng tin cậy

**QUIC** là ví dụ quan trọng bác bỏ lập luận “UDP chỉ dùng cho dữ liệu không quan trọng”. QUIC dùng **UDP làm lớp mang**, sau đó tự cung cấp những tính năng transport như:

- Kết nối và handshake có bảo mật tích hợp.
- Nhiều **stream logic**, mỗi stream có semantics đọc/ghi và thứ tự riêng theo QUIC.
- Retransmission, flow control và congestion control.
- Những cơ chế quản lý connection và migration theo giao thức.

~~~mermaid
flowchart TD
    H["HTTP/3"] --> QS["QUIC streams và control"]
    QS --> U["UDP datagrams"]
    U --> I["IP network"]
~~~

### 28.1. QUIC không đồng nghĩa TCP over UDP

QUIC có ngữ nghĩa và cơ chế khác TCP, dù có một số mục tiêu tương tự (ví dụ reliable ordered streams). Nó được thiết kế như **một transport riêng**, không phải bọc nguyên TCP segment vào UDP.

### 28.2. QUIC có mất dữ liệu không?

Các UDP datagram mang QUIC packet có thể bị mất như datagram khác. QUIC có cơ chế **phát hiện mất và tái truyền nội dung phù hợp** cho dữ liệu đáng tin cậy. Không nên suy rằng “vì dùng UDP nên HTTP/3 không đáng tin cậy”.

### 28.3. HTTP/3 không cung cấp quyền bỏ qua validation

HTTP/3 vẫn có tầng HTTP, headers, status, body, authentication và logic nghiệp vụ. Đổi HTTP/2/TCP sang HTTP/3/QUIC **không tự làm request tạo đơn hàng idempotent** và không miễn trừ giới hạn kích thước payload hoặc kiểm tra quyền.

## 29. DNS, media, trò chơi và tải file: những lựa chọn thực tế

| Trường hợp | Transport thường gặp | Vì sao / cảnh báo |
| --- | --- | --- |
| DNS truyền thống | Thường dùng UDP; cũng hỗ trợ TCP | Cần xử lý giới hạn payload, truncation và trường hợp cần TCP |
| Web HTTP/1.1, HTTP/2 phổ biến | Thường TCP kết hợp TLS khi HTTPS | HTTP đã định nghĩa framing và request/response ở tầng trên |
| HTTP/3 | QUIC trên UDP | Giao thức QUIC cung cấp stream/reliability/bảo mật |
| Tải file qua giao thức dựa TCP | TCP hoặc transport có độ tin cậy tương đương | Cần dữ liệu nguyên vẹn, kiểm tra integrity ở tầng ứng dụng khi cần |
| Gọi thoại/video tương tác | Thường dùng RTP/media trên UDP hoặc transport media phù hợp | Một số packet trễ có thể kém giá trị hơn dữ liệu mới |
| Trò chơi cập nhật vị trí | Có thể dùng UDP/QUIC/datagram chuyên dụng | Cần sequence, snapshot và chính sách bỏ dữ liệu cũ |
| Lệnh mua hàng/thanh toán | Thường dùng RPC/HTTP bảo mật; có thể trên các transport khác nhau | Tính đúng dựa vào transaction/idempotency, không chỉ transport |
| Thiết bị nhúng ít tài nguyên | Tùy mạng, giao thức, độ tin cậy và nguồn lực | Không chọn UDP chỉ vì code ngắn hơn trong demo |

### 29.1. DNS không phải “luôn UDP”

DNS hỗ trợ những tình huống sử dụng TCP và nhiều biến thể bảo mật/giao thức hiện đại. Khi một response DNS không thể được truyền đầy đủ theo giới hạn hoặc chính sách UDP, client có thể phải dùng cơ chế khác theo tiêu chuẩn và môi trường.

### 29.2. Media không đồng nghĩa chấp nhận mất mọi packet

Voice/video có thể dùng **jitter buffer**, forward error correction, packet loss concealment hoặc retransmission được giới hạn thời gian để cải thiện chất lượng. Việc ưu tiên dữ liệu mới **không có nghĩa bỏ qua toàn bộ loss, integrity hoặc thứ tự**.

### 29.3. Tải file lớn không có nghĩa một UDP datagram lớn

Một file 2 GiB không phù hợp để nhét thành một UDP datagram. Cần giao thức truyền file có **chunking, ordering/reassembly, xác nhận và kiểm tra integrity**; TCP hoặc QUIC reliable streams thường đã cung cấp một phần công việc vận chuyển để ứng dụng không phải tự phát minh lại.

## 30. Nonblocking socket, event loop và backpressure

Các ví dụ Python trước dùng **blocking socket** cho dễ nhìn. Server thực tế phục vụ nhiều kết nối có thể dùng nonblocking I/O, event loop hoặc thread/process pool.

### 30.1. Với nonblocking socket, `recv` có thể chưa có byte

Khi socket ở chế độ nonblocking, một thao tác đọc/ghi có thể báo **chưa thể thực hiện ngay** (ví dụ `BlockingIOError` tương ứng trạng thái `EAGAIN`/`EWOULDBLOCK` theo môi trường), chứ không chờ dữ liệu.

Điều đó khác với:

- `b""` từ một TCP `recv` kích thước dương khi có EOF.
- `socket.timeout` khi một thao tác blocking có timeout hết hạn.
- `ConnectionResetError` hoặc lỗi kết nối khác.

**Không được coi EAGAIN là EOF**, và không dùng vòng `while True: recv()` quay liên tục không có cơ chế chờ readiness.

### 30.2. Event loop xử lý dữ liệu theo trạng thái

Một parser TCP bất đồng bộ thường có:

~~~text
CONNECTED
  |
  v
NEED_HEADER: đã có 0..4 byte
  |
  | Header đủ, length được kiểm tra
  v
NEED_PAYLOAD: đã có 0..length byte
  |
  | Payload đủ
  v
FRAME_READY -> chuyển cho handler -> NEED_HEADER
~~~

Khi socket readable, ứng dụng chỉ **tiếp nhận thêm byte**; nó có thể vẫn thiếu header/payload. Khi đủ một frame, parser có thể xuất frame và tiếp tục đọc frame sau từ **byte còn dư**.

### 30.3. Backpressure

Giả sử client đẩy 100.000 request/giây nhưng server chỉ xử lý được 20.000:

- Nếu cứ nhận và xếp hàng vô hạn, RAM có thể tăng mãi.
- Nếu nhiều worker tranh nhau xử lý, thread contention và DB load có thể tăng.
- Nếu áp dụng quota, giới hạn queue, flow control và chính sách trả lỗi/quá tải, hệ thống có thể giữ độ trễ ổn định hơn.

TCP có flow control ở tầng transport, nhưng một hệ thống vẫn cần **backpressure ở ứng dụng**: giới hạn số frame chưa xử lý, số job, kết nối DB và byte đang giữ.

### 30.4. Không gọi `sendall` từ event loop nếu nó có thể block

Một lệnh blocking gửi payload lớn có thể khiến event loop không xử lý những connection khác. Với nonblocking socket, cần một **write buffer có giới hạn**, xử lý **partial write** và chờ socket writable khi cần.

Sử dụng thư viện async đã kiểm chứng thường an toàn hơn tự viết trình quản lý hàng nghìn socket từ đầu.

## 31. TCP connection timeout và phân biệt các lỗi

| Hiện tượng | Điều quan sát | Cách suy luận đúng |
| --- | --- | --- |
| `recv` trả ít hơn yêu cầu | Có một phần byte | Tiếp tục đọc theo framing, chưa phải EOF |
| `recv` trả `b""` trên TCP | Hết chiều byte theo cách quan sát của API | Không còn byte mới trên chiều đó; kiểm tra frame đang đọc dở |
| Timeout | Chưa hoàn tất trước thời hạn | Không suy chắc peer chưa xử lý |
| Connection reset | Kết nối bị reset | Có thể không biết trạng thái giao dịch bên kia |
| `send` trả số byte nhỏ | Chỉ một phần dữ liệu được chấp nhận | Caller phải xử lý phần chưa gửi |
| `sendall` ném lỗi | Không hoàn thành gửi theo API | Không được suy chắc bên kia chưa nhận gì |
| UDP `recvfrom` trả `b""` | Có thể là datagram không payload | Không phải EOF kiểu TCP |
| UDP timeout | Chưa nhận datagram phù hợp trong thời hạn | Có thể request hoặc response bị mất/trễ |

### 31.1. Read deadline và total deadline khác nhau

Một timeout trên mỗi lần `recv` có thể không bảo vệ khỏi **peer gửi rất chậm từng byte**: nếu peer cứ gửi trước khi mỗi timeout hết hạn, tổng thời gian nhận một frame có thể kéo dài.

Khi cần chống kiểu gửi chậm, đặt **deadline tổng để hoàn thành frame**, giới hạn header/payload và tốc độ tối thiểu theo chính sách.

### 31.2. Xử lý lỗi giữa frame

Nếu parser TCP đã đọc 10/100 byte payload rồi gặp timeout nhưng không giữ trạng thái, **không được coi 90 byte tiếp theo là header mới**. Nếu không có cách resume an toàn, cần **đóng socket hoặc hủy session** và để tầng ứng dụng xử lý retry theo request ID.

### 31.3. TCP keepalive không phải thời hạn phát hiện lỗi tức thời

TCP có thể có cơ chế **keepalive** được OS cấu hình, nhưng ngưỡng mặc định và thời gian phát hiện lỗi có thể dài hoặc khác theo hệ. Nhiều giao thức ứng dụng dùng heartbeat/deadline riêng khi cần phát hiện peer không còn hữu ích nhanh hơn.

Không coi một TCP connection “chưa báo lỗi” là chắc chắn peer đang hoạt động và có thể xử lý ngay.

## 32. Thiết kế an toàn: đầu vào mạng là dữ liệu không tin cậy

Một client có thể cố ý gửi:

- Header frame length rất lớn.
- Byte không hợp lệ với UTF-8 hoặc schema.
- Quá nhiều frame nhỏ.
- Một phần frame rồi dừng.
- Datagram có length sai hoặc sai version.
- Request có ID trùng lặp.
- Địa chỉ nguồn/peer giả mạo trong các tình huống mạng cho phép.

### 32.1. Các lớp bảo vệ

| Lớp | Kiểm tra gợi ý |
| --- | --- |
| Transport | Timeout, reset, connection limits, socket errors |
| Framing | Length hợp lệ, version, ranh giới, không quá tổng byte |
| Serialization | UTF-8, JSON/schema, số nguyên, byte order |
| Authentication | Danh tính peer, credential, chứng chỉ/token |
| Authorization | Peer có quyền thực hiện thao tác không? |
| Business logic | Bất biến dữ liệu, idempotency, transaction |
| Resource control | Rate limit, max inflight, memory budget, backpressure |
| Observability | Request ID, metrics, trace, logs không lộ dữ liệu nhạy cảm |

### 32.2. UDP spoofing và phản xạ khuếch đại

Trong một số mạng, UDP source IP có thể bị giả mạo; một dịch vụ nhận request nhỏ rồi trả response rất lớn tới địa chỉ khai báo có thể bị lợi dụng để **phản xạ/khuếch đại lưu lượng** tới nạn nhân.

Những biện pháp theo tình huống gồm **giới hạn kích thước phản hồi trước xác thực**, rate limit, xác minh khả năng nhận response của client, tránh mở rộng payload tùy ý và chính sách chống spoofing ở mạng.

**Không nên viết server UDP công khai trả nhiều KB dữ liệu cho mọi nguồn chỉ vì `recvfrom` có địa chỉ peer.**

### 32.3. TLS giúp nhưng không thay business validation

TLS/QUIC với bảo mật đúng cấu hình giúp bảo vệ kênh, nhưng peer đã xác thực vẫn có thể gửi input quá lớn hoặc yêu cầu không hợp lệ. Sau giải mã frame vẫn cần **schema validation, authorization và giới hạn tài nguyên**.

### 32.4. Đọc file qua path và gửi qua mạng

Nếu ứng dụng nhận tên file từ peer rồi mở tệp để gửi qua TCP/UDP, cần kiểm tra quyền và tránh **path traversal**. Vấn đề này độc lập với byte stream hay datagram; đổi transport không tự sửa lỗ hổng đọc file trái phép.

## 33. NAT, firewall và khả năng kết nối

**Network Address Translation (NAT)** có thể thay đổi thông tin địa chỉ/cổng nhìn thấy giữa các mạng. **Firewall** có thể cho phép hoặc chặn lưu lượng theo chính sách.

### 33.1. Vì sao UDP cần chú ý idle timeout?

Một số NAT/firewall quản lý trạng thái cho lưu lượng UDP theo **timeout khác TCP**. Sau thời gian không trao đổi, mapping có thể hết hạn; một datagram tới địa chỉ/cổng cũ có thể không đến đúng tiến trình đích.

Nếu thiết kế ứng dụng dùng UDP lâu dài qua Internet, cần xem xét **mapping lifetime, keepalive có kiểm soát, thay đổi địa chỉ và cơ chế kết nối phù hợp**.

### 33.2. TCP và kết nối qua NAT

TCP có trạng thái kết nối nên middlebox có thể theo dõi theo cách khác, nhưng connection vẫn có thể bị đứt khi mạng đổi, router thay trạng thái hoặc thiết bị timeout. TCP **không bảo đảm connection sống mãi**.

### 33.3. Multicast/broadcast không phải “sendto bất cứ IP nào cũng tới mọi máy”

UDP có thể được dùng với multicast/broadcast trong những mạng cho phép, nhưng delivery còn phụ thuộc:

- Địa chỉ group/broadcast hợp lệ.
- Cấu hình socket và membership.
- Router, TTL/hop limit và khả năng định tuyến.
- Firewall và chính sách mạng.

Trên Internet công cộng, **không thể mặc định multicast/broadcast UDP được chuyển tới mọi nơi**.

## 34. Quan sát và đo TCP/UDP trong thực tế

Khi một ứng dụng mạng chậm hoặc mất dữ liệu, cần tách triệu chứng ở:

- **Application layer**: thời gian parse, xử lý DB, chờ queue.
- **Socket/transport**: số byte pending, retransmissions, RTT, connection resets, buffer pressure.
- **IP/network path**: packet loss, MTU, latency, routing, NAT.
- **Host runtime**: CPU, scheduler delay, memory, GC, số connection.

### 34.1. Tìm lỗi framing TCP

Những câu hỏi nên đặt:

1. Đầu nhận có **đọc theo frame** hay gọi một lần `recv` rồi parse?
2. Độ dài trong header là byte hay ký tự?
3. Mỗi lần gửi có thể bị chia/gộp theo stream mà parser vẫn đúng không?
4. Có giới hạn max frame size và tổng buffer không?
5. EOF giữa header/payload được phân biệt với EOF đầu frame không?
6. Có timeout tổng cho frame không?
7. Có giữ byte dư sau frame không?

### 34.2. Tìm vấn đề datagram UDP

Những câu hỏi nên đặt:

1. Payload có vượt giới hạn buffer nhận không?
2. Có IP fragmentation/path MTU issue không?
3. Datagram có bị loss/reorder/duplicate theo quan sát không?
4. Có sequence number và quy tắc xử lý gói muộn không?
5. Sender có gửi quá nhanh gây drop ở receiver hoặc mạng không?
6. NAT/firewall có timeout/chặn UDP không?
7. Có authentication/replay control không?

### 34.3. Packet capture không tự cho thấy record ứng dụng

Packet capture có thể hiển thị TCP segment hoặc UDP datagram trên một điểm quan sát. Nhưng:

- **TLS/QUIC mã hóa** khiến payload ứng dụng không đọc được nếu không có quyền và thông tin giải mã hợp lệ.
- **TCP offload** có thể làm hình ảnh packet tại host khác với thực tế trên dây.
- Ranh giới TCP segment không nhất thiết tương ứng `send` hoặc frame ứng dụng.
- Capture từ một phía không tự chứng minh tất cả packet tới bên kia.

**Không kết luận “TCP đã gửi hai message” chỉ vì công cụ hiển thị hai TCP segment.** Hãy dựa vào framing ở tầng ứng dụng.

### 34.4. Các đại lượng đo

| Metric | Vai trò |
| --- | --- |
| RTT | Thời gian round-trip theo phép đo |
| Packet loss / retransmission | Gợi ý tình trạng mất dữ liệu hoặc cơ chế phục hồi |
| Goodput | Byte payload hữu ích tới ứng dụng mỗi giây |
| Throughput | Tổng dữ liệu theo tầng được đo mỗi giây |
| p95/p99 request latency | Quan sát độ trễ phần đuôi |
| Socket read/write wait | Phân biệt chờ transport với xử lý CPU |
| Connection count / inflight bytes | Giám sát tài nguyên |
| Frame parse failures | Phát hiện sai length, encoding, version |
| UDP sequence gaps | Gợi ý datagram thiếu/trễ trong luồng ID đã định |

Một khoảng trống sequence number **không tự chứng minh** packet bị mất mãi; nó có thể đến trễ. Với UDP, cần định nghĩa **cửa sổ quan sát và deadline** trước khi báo loss.

## 35. Băng thông, RTT và lượng dữ liệu đang truyền

Trên đường mạng có băng thông R bit/giây và RTT tính bằng giây, **Bandwidth–Delay Product (BDP)** xấp xỉ:

\[
\text{BDP} = R \times RTT.
\]

Ví dụ lý tưởng:

\[
R=100\,\text{Mbit/s},\qquad RTT=0{,}1\,\text{s}.
\]

\[
\text{BDP}=10\,\text{Mbit}\approx1{,}25\,\text{MB}.
\]

Ý nghĩa: để sử dụng hiệu quả đường có RTT như trên, hệ thống có thể cần đủ dữ liệu đang bay trên mạng (*in flight*) và đủ window/buffer theo điều kiện giao thức.

### 35.1. Vì sao không đồng nhất BDP với kích thước một message?

BDP mô tả **khối lượng dữ liệu cần đang truyền** để phủ độ trễ đường đi trong một mô hình. Nó **không yêu cầu** gửi một UDP datagram 1,25 MB hoặc một TCP `send` đúng 1,25 MB.

Nhiều packet/segment có thể cùng in flight; TCP congestion window, receive window và tốc độ ứng dụng cùng điều tiết.

### 35.2. Throughput khác goodput

- **Throughput** có thể tính cả overhead protocol hoặc retransmission tùy tầng đo.
- **Goodput** thường nhấn mạnh tốc độ **payload hữu ích** tới ứng dụng.

Nếu mạng retransmit nhiều byte, lượng byte đi trên dây có thể cao nhưng goodput thấp hơn. Không lấy một con số “Mb/s” không rõ tầng đo để so sánh các protocol.

## 36. Case study A — Gửi nhiều lệnh JSON trên một TCP connection

Một ứng dụng quản lý bài tập gửi:

~~~text
{"type":"submit","id":"A1"}
{"type":"submit","id":"A2"}
{"type":"status","id":"A1"}
~~~

Nếu backend viết:

~~~python
# SAI: giả sử mỗi recv tương ứng một JSON request.
# while True:
#     packet = conn.recv(4096)
#     if not packet:
#         break
#     handle_json(packet)
~~~

Chương trình có thể chỉ đúng ngẫu nhiên, nhất là lúc thử trên loopback.

### 36.1. Thiết kế đúng

1. Mã hóa mỗi request thành UTF-8 bytes.
2. Tạo **frame** có length-prefix 4 byte.
3. Server dùng `receive_frame` liên tục cho tới EOF hoặc lỗi.
4. Parse và validate từng payload.
5. Gắn **request ID** để phân biệt response trong trường hợp có pipelining/multiplex ở tầng ứng dụng.
6. Giới hạn frame và số request in flight.
7. Xử lý retry/idempotency của `submit` trong DB.

### 36.2. Kiểm tra bằng một số lịch byte

Hãy ép receiver được cung cấp dữ liệu theo các chunk:

~~~text
Chia A: [4-byte header] [payload]
Chia B: [1 byte header] [3 byte header + payload]
Chia C: [header + 2 byte payload] [payload còn lại]
Chia D: [frame1 + frame2 + một phần frame3] [frame3 còn lại]
~~~

Một parser stream đúng phải tạo **cùng chuỗi thông điệp** ở mọi cách chia byte, miễn tổng byte stream và điều kiện lỗi tương đương.

Đây là một **thuộc tính kiểm thử quan trọng**: *framing invariant under arbitrary chunking*.

## 37. Case study B — Trạng thái vị trí trò chơi qua UDP

Server cập nhật vị trí nhân vật 20 lần/giây. Mỗi datagram chứa:

~~~text
session_id
entity_id
sequence_number
timestamp hoặc tick logic
x, y, velocity
authentication/integrity data khi cần
~~~

### 37.1. Những quy tắc cần thiết

- **Sequence number** để nhận diện thứ tự trong một session.
- **Session ID** để phân biệt sau reconnect/restart.
- **Giới hạn tuổi thông tin:** vị trí cũ có thể bị bỏ thay vì retransmit.
- **Rate limit và size cap** để không gây quá tải.
- **Authentication** để không cho người khác giả cập nhật vị trí.
- **Validation** để không nhận tọa độ/velocity bất hợp lệ.

### 37.2. Khi datagram #105 đến trước #104

Nếu cập nhật cần trạng thái mới nhất, receiver có thể áp dụng #105 rồi bỏ #104 đến muộn. Nếu #104 là lệnh “mua vật phẩm” thì **không được** bỏ như một snapshot vị trí; loại thông điệp khác nhau cần **ngữ nghĩa vận chuyển khác nhau**.

### 37.3. Vì sao không gửi một datagram khổng lồ chứa tất cả người chơi?

Payload lớn tăng nguy cơ fragmentation, drop, chi phí parse và độ trễ. Có thể dùng **interest management**, chia nhóm thông tin và **cập nhật delta** trong phạm vi ứng dụng, nhưng cần đánh giá kỹ tradeoff và consistency.

## 38. Case study C — API đặt vé cần kết quả không trùng

Ứng dụng dùng HTTPS trên TCP hoặc HTTP/3 trên QUIC để gọi `POST /reservations`. Request có ID duy nhất:

~~~json
{
  "request_id": "req-2026-001",
  "event_id": "event-A",
  "seat_id": "A12"
}
~~~

### 38.1. Rủi ro không nằm riêng ở transport

Client có thể timeout sau khi server đã commit. Client retry request và, nếu không có bảo vệ, server có thể tạo hai bản ghi hoặc trả hai xác nhận.

### 38.2. Cơ chế ở tầng dữ liệu

- Unique constraint trên **`request_id`** theo phạm vi phù hợp.
- Constraint/transaction bảo vệ **một ghế không được bán hai lần**.
- Ghi trạng thái nghiệp vụ và kết quả request **trong cùng giao thức bền vững**.
- Khi retry cùng ID, trả **kết quả đã ghi** hoặc trạng thái idempotent được định nghĩa.
- Nếu phản hồi đi qua gateway hoặc queue, bảo toàn ID để truy vết.

Đổi TCP sang UDP hoặc ngược lại **không tự tạo transaction và không sửa race trong cơ sở dữ liệu**.

## 39. Case study D — Gửi tệp lớn

Một client cần gửi file 2 GiB. Bất kể transport, ứng dụng phải quan tâm:

1. **Số byte đã gửi/nhận** và cách phát hiện thiếu.
2. **Chunking/buffering**, tránh nạp toàn bộ file vào RAM.
3. **Integrity check** của file sau chuyển (hash/checksum đủ cho yêu cầu).
4. **Resume/restart** khi mạng ngắt.
5. **Authentication và phân quyền** người gửi/tệp đích.
6. **Giới hạn dung lượng**, đường dẫn và quota.

### 39.1. Nếu dùng TCP

Có thể stream file qua socket trong các chunk ứng dụng; TCP tái lập luồng byte trong một kết nối. Ứng dụng cần header metadata và quy tắc framing cho **file length** hoặc cách đánh dấu EOF/record.

Nếu kết nối ngắt giữa file, không được mặc định file đã đầy đủ. **Phải kiểm tra byte count/hash hoặc giao thức xác nhận**.

### 39.2. Nếu dùng UDP

Cần tự định nghĩa chunk ID, sequence, ACK/retry, sắp thứ tự, duplicate filtering, congestion và MTU, hoặc dùng **giao thức đã có** trên UDP như QUIC reliable streams để tránh viết lại nhiều phần khó.

### 39.3. Khi tối ưu throughput

Hãy đo **goodput**, RTT, retransmission, window, I/O disk, CPU và bộ nhớ. Một ứng dụng có thể bị giới hạn bởi tốc độ đọc ổ cứng hoặc mã hóa TLS chứ không phải throughput transport.

## 40. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Một `send` TCP ứng với một `recv`” | TCP không bảo tồn ranh giới gửi | Tự định nghĩa framing và đọc đủ byte |
| “`recv(4096)` luôn đợi đủ 4096 byte” | Tham số thường là số byte tối đa | Xử lý short reads |
| “`sendall` tạo một message TCP” | Nó chỉ cố ghi đủ byte của lần gọi | Header/delimiter thuộc application protocol |
| “TCP luôn giao dữ liệu thành một segment” | Stack có quyền segment, coalesce, retransmit | Tách ranh giới segment với ranh giới message |
| “TCP reliable nghĩa connection không bao giờ hỏng” | Mạng, host, timeout và reset vẫn xảy ra | Có error handling và chính sách retry |
| “TCP ACK nghĩa server đã commit DB” | ACK thuộc tầng transport | Cần acknowledgment nghiệp vụ |
| “TCP retransmission tự làm lệnh nghiệp vụ trùng” | Byte được tái lập theo vị trí stream | Phân biệt retransmission với app-level retry |
| “TCP đã bảo đảm đúng-một-lần đặt hàng” | Không biết client retry và DB transaction | Dùng idempotency key và constraint |
| “TCP `b""` là datagram rỗng” | TCP stream có ngữ nghĩa EOF | Phân biệt theo loại socket |
| “UDP `b""` là EOF” | UDP có thể có datagram 0 byte | Không suy mất kết nối từ payload rỗng |
| “UDP không có kiểm tra lỗi nào” | UDP có cơ chế checksum | Checksum không thay bảo mật/delivery |
| “UDP luôn nhanh hơn TCP” | Độ trễ phụ thuộc mạng/giao thức/workload | Đo end-to-end, không chỉ một `sendto` |
| “UDP giữ datagram nên đảm bảo mọi datagram tới” | Giữ ranh giới khác delivery | Cần xử lý loss/timeout |
| “UDP đảm bảo thứ tự gửi” | Datagram có thể đến lệch thứ tự | Dùng sequence và chính sách xử lý |
| “UDP không bao giờ bị duplicate” | Có thể có duplicate hoặc retry từ app | Dedup khi nghiệp vụ cần |
| “`recvfrom(n)` ngắn thì đọc tiếp phần dư” | Datagram dư có thể bị bỏ | Buffer đủ và kiểm tra truncation |
| “Một UDP datagram luôn một IP packet” | Có thể fragment | Tránh packet lớn, xét PMTU |
| “Dùng length-prefix là đã bảo mật” | Length có thể do attacker khai gian | Áp size cap, auth, timeout và validation |
| “JSON tự tạo message boundary trên TCP” | JSON có thể split/coalesce giữa `recv` | Cần framing/stream parser |
| “Số ký tự UTF-8 bằng số byte” | Unicode mã hóa độ dài biến thiên | Length tính từ `bytes` |
| “TLS record chính là application message” | TLS stream API vẫn là byte stream | Framing ở protocol ứng dụng |
| “HTTP/3 dùng UDP nên không reliable” | QUIC cung cấp reliable streams | Xác định lớp transport thực |
| “QUIC là TCP bọc UDP” | QUIC là transport khác | Hiểu ngữ nghĩa riêng |
| “UDP có thể broadcast tới mọi host Internet” | Phụ thuộc routing, network và quyền | Không suy tính phổ quát của broadcast |
| “Mỗi lần socket writable có thể gửi mọi byte ngay” | Buffer hữu hạn, nonblocking partial write | Có write queue và backpressure |
| “Timeout chắc chắn request chưa được thực hiện” | Response có thể mất sau commit | Idempotency + truy vấn trạng thái |
| “Tăng timeout sửa được lỗi framing” | Framing sai không phụ thuộc chỉ thời gian | Sửa parser theo ranh giới rõ |
| “Packet capture thấy 2 TCP segment nghĩa 2 message” | Segment không phải message | Parse protocol ứng dụng |
| “100% throughput nghĩa ứng dụng hoàn tất đủ yêu cầu” | Byte trên mạng khác giao dịch thành công | Đo goodput và kết quả nghiệp vụ |

## 41. Bài tập tự luyện

### Bài 1 — Luồng byte bị chia khác ranh giới gửi

Bên A gọi `sendall(b"AB")` rồi `sendall(b"CDE")`. Hãy nêu ba chuỗi kết quả `recv()` ở B có thể hợp lệ nếu tổng năm byte được chuyển đầy đủ. Có cách nào khiến TCP tự nhớ “AB là message đầu” không?

*Gợi ý:* `[b"A", b"BCDE"]`, `[b"ABCD", b"E"]`, `[b"ABCDE"]` đều có thể hợp lệ. Muốn ranh giới message phải định nghĩa ở ứng dụng.

### Bài 2 — Datagram có thể đến lệch thứ tự

Client gửi datagram #1 `b"A"`, rồi #2 `b"B"`. Server nhận #2 trước #1. Điều này có vi phạm UDP không? Có vi phạm TCP nếu đó là hai phần liên tiếp của cùng TCP byte stream được ứng dụng đọc theo thứ tự không?

### Bài 3 — Các tên gọi

Phân biệt: **application message**, **TCP segment**, **UDP datagram**, **IP packet**, **Ethernet frame**. Có phải một application message bắt buộc tương ứng đúng một trong các đơn vị ở tầng dưới?

### Bài 4 — Byte và ký tự

Một chuỗi có dấu tiếng Việt được encode thành UTF-8. Header length-prefix cần chứa `len(text)` hay `len(text.encode("utf-8"))`? Vì sao?

### Bài 5 — Mã hóa header

Giao thức có header unsigned 4 byte big-endian, length=258. Viết bốn byte hex và tính tổng số byte frame nếu payload thật dài 258 byte.

*Đáp án:* Header `00 00 01 02`; tổng frame là \(4+258=262\) byte.

### Bài 6 — Nhiều frame dính nhau

Payload frame 1 là `b"CAT"`, frame 2 là `b"OK"`. Viết byte hex của hai frame length-prefix nối liên tiếp. Nếu lần `recv` đầu trả 5 byte, parser phải làm gì tiếp?

*Đáp án:* Frame 1: `00 00 00 03 43 41 54`; frame 2: `00 00 00 02 4F 4B`. Parser phải đọc đủ payload frame 1 rồi mới xử lý frame 2; không được suy từ số byte của một lần `recv`.

### Bài 7 — EOF sạch và EOF giữa frame

Với `receive_frame`, phân biệt các tình huống: (a) EOF ngay trước header; (b) đã có 2/4 byte header rồi EOF; (c) header length=3, đã có 1/3 byte payload rồi EOF. Trường hợp nào trả `None`, trường hợp nào báo `EOFError`?

### Bài 8 — Frame rỗng

Header TCP `00 00 00 00` có nghĩa gì trong protocol của bài? Vì sao không thể dùng cùng `b""` để biểu diễn cả EOF và payload rỗng trong API wrapper?

### Bài 9 — Buffer bị vượt giới hạn

Client gửi header length = 100 MiB trong khi server chỉ chấp nhận tối đa 1 MiB. Server nên phát hiện ở bước nào? Nếu chỉ kiểm tra sau khi đọc toàn payload, rủi ro gì?

### Bài 10 — TCP client gửi thiếu

Một sender gọi `send(data)` với 10.000 byte nhưng trả 2.048. Caller phải làm gì? Vì sao `sendall` tiện hơn trong blocking code nhưng không đảm bảo peer đã parse?

### Bài 11 — TCP server nhiều kết nối

Một server có listening socket và hai accepted sockets từ hai client. Socket nào dùng để đọc payload của từng client? `accept` có ý nghĩa gì so với `recvfrom` UDP?

### Bài 12 — Half-close

Client gửi request rồi `shutdown(SHUT_WR)`, sau đó vẫn muốn nhận response. Điều đó hợp lệ theo mô hình TCP không? Server dùng EOF làm dấu hết request được trong kiểu protocol nào?

### Bài 13 — TCP loss và ứng dụng

TCP segment chứa các byte ở vị trí sớm bị mất, segment sau đến trước. Tại sao receiver có thể chưa cung cấp byte segment sau cho ứng dụng? Điều đó liên hệ thế nào với HOL blocking?

### Bài 14 — TCP ACK và DB commit

Client gửi yêu cầu, server commit DB nhưng response không tới client. Client biết chắc request đã thất bại không? Hãy đề xuất idempotency key và endpoint tra cứu trạng thái.

### Bài 15 — Datagram quá dài

Một UDP datagram chứa 1500 byte payload, `recvfrom(512)` trả 512 byte. Có được gọi `recvfrom(988)` tiếp để lấy phần còn lại của **cùng datagram** không? Cần giải pháp nào?

### Bài 16 — UDP payload 0

Server `recvfrom(2048)` trả `b""` và địa chỉ client. Có thể kết luận client đã đóng kết nối TCP không? Hãy nêu ý nghĩa đúng trong UDP.

### Bài 17 — MTU

Phân biệt TCP MSS và IP MTU. Vì sao một `sendto` UDP lớn có thể gặp vấn đề khi IP fragmentation, đặc biệt nếu mất một mảnh?

### Bài 18 — UDP sequence

Server nhận #100, #103, #101, #102 của một trò chơi. Nếu chỉ cần vị trí mới nhất, có nên áp #101 sau #103 không? Nếu thông điệp là lệnh chuyển tiền, xử lý khác ra sao?

### Bài 19 — Stop-and-Wait

Sender gửi DATA seq 10, receiver xử lý xong và gửi ACK, nhưng ACK bị mất. Sender retry seq 10. Receiver cần làm gì để không thực thi lại giao dịch?

### Bài 20 — Flow control và congestion control

Giải thích khác nhau giữa receiver đọc chậm và mạng đang congested. TCP có cơ chế tương ứng ở những phần nào? UDP cơ bản có cung cấp các bảo đảm tương đương không?

### Bài 21 — Nonblocking

Một socket nonblocking báo `EAGAIN`. Nó có giống EOF không? Chương trình event loop cần chờ sự kiện gì trước khi thử lại? Nếu `send` chỉ viết một phần thì byte còn lại cần được quản lý ra sao?

### Bài 22 — TLS và message framing

Vì sao dùng TLS trên TCP không làm một `recv` của ứng dụng tự tương ứng với một JSON? TLS record có phải application message không?

### Bài 23 — QUIC và HTTP/3

QUIC dùng giao thức transport nào ở dưới? Nó có cung cấp reliable streams không? Vì sao không nên gọi QUIC là “TCP nguyên dạng chạy trên UDP”?

### Bài 24 — BDP

Một đường truyền 100 Mbit/s có RTT 100 ms. Tính BDP xấp xỉ bằng megabit và megabyte thập phân. Có phải cần gửi một UDP datagram đúng kích thước BDP?

### Bài 25 — NAT và peer

Một ứng dụng UDP gửi heartbeat theo chu kỳ qua NAT. Nếu mapping hết hạn, ứng dụng có thể quan sát gì? Việc “UDP connect” có làm NAT chắc chắn giữ mapping mãi không?

### Bài 26 — Chống lạm dụng UDP

Một server nhận datagram 20 byte và gửi ngay response 5.000 byte tới địa chỉ nguồn không xác thực. Vì sao thiết kế này có rủi ro reflection/amplification? Hãy đề xuất giới hạn và bước xác minh.

### Bài 27 — Packet capture

Công cụ đo ở một host cho thấy 5 TCP segment cho một request. Có thể kết luận ứng dụng gửi đúng 5 message không? Cần đối chiếu dữ liệu nào để biết framing đúng?

### Bài 28 — Thiết kế upload file

Một client cần upload file lớn, có thể mất mạng giữa chừng. Nếu dùng TCP/QUIC stream, hãy thiết kế metadata, chunking, checksum/hash, resume token, giới hạn dung lượng và kết quả commit để không xem file bị cắt là đầy đủ.

### Bài 29 — Thiết kế trạng thái trò chơi

Chọn TCP hay UDP/QUIC cho: (a) cập nhật vị trí 20 lần/giây; (b) mua vật phẩm; (c) chat trong game. Với mỗi loại, hãy nói rõ những yêu cầu về thứ tự, độ trễ, idempotency, độ tin cậy và bảo mật.

### Bài 30 — Kiểm thử framing bằng cách chia byte bất kỳ

Thiết kế một hàm test cung cấp cùng một byte stream cho parser TCP theo nhiều cách chia chunk: mỗi lần một byte, toàn bộ frame, nhiều frame dính nhau, EOF giữa payload. Những bất biến của parser phải giống nhau ở trường hợp nào?

### Bài 31 — Lỗi UTF-8 và JSON

Frame đã nhận đúng số byte theo header nhưng payload không phải UTF-8 hợp lệ. Đây là lỗi transport, framing, encoding hay nghiệp vụ? Có nên xử lý payload như JSON thành công không?

### Bài 32 — Quan sát thực tế

Một API có p99 latency tăng và TCP retransmissions tăng. Có thể kết luận ngay nguyên nhân nằm ở TCP không? Hãy thiết kế phép đo phân tách network RTT/loss, socket wait, application queue, DB latency, CPU và quota.

## 42. Checklist thiết kế TCP/UDP và parser

1. **Dữ liệu của ứng dụng là stream hay record?** Đã phân định message chưa?
2. **Tầng transport là TCP, UDP hay QUIC/khác?** Không suy từ tên ứng dụng.
3. **TCP có framing không?** Không được giả một `recv` bằng một lần `send`.
4. **Nếu dùng length-prefix:** bao nhiêu byte header, signed/unsigned, byte order, length tính gì?
5. **Có giới hạn frame size không?** Có giới hạn tổng byte in-flight/tổng số connection?
6. **`recv` có thể trả ít hơn n không?** Có loop/state machine đọc đủ byte?
7. **Nếu `send` gửi một phần:** có xử lý phần còn lại không?
8. **EOF đầu frame và EOF giữa frame có phân biệt không?**
9. **Frame length=0 có hợp lệ không?** Có trộn với EOF hoặc null không?
10. **Timeout có bao gồm deadline toàn frame không?** Tránh peer gửi từng byte mãi.
11. **UTF-8/JSON/schema có validate riêng không?** Không đọc nhầm ký tự với byte.
12. **Có parse được nhiều frame dính nhau không?** Có giữ byte dư không?
13. **Giao thức UDP có giữ ranh giới datagram không?** Không tự nối nhiều datagram.
14. **UDP receive buffer đủ không?** Có phát hiện truncation/oversize?
15. **Có xem xét MTU/fragmentation không?** Tránh datagram quá lớn không cần thiết.
16. **Datagram rỗng có thể hợp lệ không?** Không suy là TCP EOF.
17. **Loss/reorder/duplicate có được xử lý không?** Theo nhu cầu từng loại message.
18. **Có sequence, session ID và policy cho packet muộn không?**
19. **Nếu cần retry, timeout và duplicate suppression:** ngữ nghĩa ACK là gì?
20. **Có điều khiển tốc độ gửi UDP/congestion phù hợp không?**
21. **Nếu dùng TLS/QUIC, còn cần framing và business validation không?**
22. **Có authentication, authorization và replay protection không?**
23. **Có idempotency key cho các lệnh có side effect không?**
24. **Có đo goodput, p99, RTT, retransmission và queueing không?**
25. **Tài nguyên có giới hạn không?** Socket buffer, RAM, CPU, DB connection, queue.
26. **Có backpressure khi consumer chậm không?** Không để queue vô hạn.
27. **Có phù hợp NAT/firewall và đường mạng mục tiêu không?**
28. **Có test split/coalesce của TCP stream không?** Không dựa vào loopback may mắn.
29. **Có test UDP loss/reorder/truncation/oversize không?**
30. **Có ghi rõ giả định về OS, runtime, IPv4/IPv6, security và workload không?**

## Ghi nhớ

- **TCP là luồng byte**, không phải giao thức message. Byte đọc theo thứ tự của stream; mỗi lần `recv` có thể nhận ít hoặc nhiều byte so với cách ứng dụng đã gửi.
- **UDP là datagram**, nghĩa là có đơn vị nhận riêng. Nhưng UDP cơ bản **không bảo đảm datagram đến, đúng thứ tự, không trùng hoặc được tự phát lại**.
- **TCP segment, IP packet và application message khác nhau.** Một lần `send` không phải một segment, và một segment không phải một record JSON.
- **Trên TCP, application phải framing** bằng length-prefix, delimiter, fixed-size hoặc grammar. Mọi parser phải xử lý short reads, frame dính nhau, frame cắt, EOF và giới hạn kích thước.
- **Trên UDP, mỗi lần nhận tương ứng một datagram**, nhưng buffer nhỏ có thể cắt datagram; phần dư không được đọc như phần còn lại của stream.
- **`b""` có nghĩa khác nhau**: trên TCP `recv` kích thước dương thường báo EOF; trên UDP `recvfrom` có thể là datagram payload rỗng hợp lệ.
- **TCP retransmission giúp vận chuyển byte**, không chứng minh server đã commit dữ liệu; client retry vẫn có thể gây tác dụng nghiệp vụ trùng.
- **QUIC chạy trên UDP** nhưng có transport semantics và reliable streams riêng; HTTP/3 không đồng nghĩa “gửi request không đáng tin cậy”.
- **Bảo mật, flow control, congestion, backpressure, deadline và idempotency** nằm ở những tầng khác nhau và cần được phối hợp.
- Chọn TCP/UDP theo **yêu cầu thực tế**: độ trễ, độ tin cậy, thứ tự, ranh giới thông điệp, khả năng chấp nhận dữ liệu cũ, mạng đích, vận hành và chi phí phát triển.

**Câu hỏi tự kiểm tra:** Một client gửi liên tiếp hai JSON dài 50 và 100 byte qua TCP; một client khác gửi hai UDP datagram mang chính những JSON đó. Hãy nêu mọi giả định cần tránh khi nhận dữ liệu, cách xác định **message boundary**, cách nhận diện **EOF/truncation**, cách xử lý **timeout/retry**, và vì sao phản hồi thành công ở tầng socket **không bảo đảm** giao dịch cơ sở dữ liệu đã hoàn tất đúng một lần.



