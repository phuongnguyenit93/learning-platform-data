# So sánh kết nối, thứ tự, độ tin cậy và ranh giới thông điệp

TCP và UDP đều là giao thức tầng vận chuyển dùng port để chuyển dữ liệu đến ứng dụng, nhưng chúng cung cấp hai mô hình giao tiếp khác nhau. **TCP** thiết lập kết nối, cung cấp luồng byte tin cậy và có thứ tự; **UDP** gửi từng datagram độc lập, giữ ranh giới thông điệp nhưng không tự bảo đảm giao nhận, thứ tự hay loại bỏ bản trùng.

Không thể chọn giao thức chỉ bằng câu “TCP đáng tin cậy, UDP nhanh hơn”. TCP có handshake, ACK, retransmission, flow control và congestion control tích hợp. UDP có phần đầu nhỏ và không bắt buộc các bước phục hồi ở tầng vận chuyển, nhưng ứng dụng phải tự xử lý những yêu cầu như xác nhận, retry, thứ tự, giới hạn tốc độ hoặc chấp nhận mất dữ liệu. Độ trễ thực tế còn phụ thuộc RTT, kích thước dữ liệu, mạng, hành vi ứng dụng và giao thức cấp cao hơn.

## 1. Hai mô hình giao tiếp khác nhau

### TCP: kết nối và luồng byte

TCP (Transmission Control Protocol) là giao thức hướng kết nối. Trước khi trao đổi dữ liệu thông thường, hai đầu thực hiện three-way handshake để đồng bộ trạng thái và sequence number ban đầu. Sau đó, mỗi đầu có thể gửi và nhận dữ liệu trên một kết nối song công toàn phần (full-duplex).

TCP trình bày dữ liệu cho ứng dụng dưới dạng **luồng byte liên tục**. Ứng dụng ghi 100 byte rồi ghi tiếp 200 byte không có nghĩa receiver sẽ đọc đúng hai lần tương ứng. TCP có thể chia hoặc gộp dữ liệu thành các segment tùy MSS, cửa sổ, thời điểm gửi và điều kiện mạng. Ranh giới của mỗi lần send() hoặc write() không được giữ lại ở phía nhận.

TCP đảm bảo dữ liệu được giao theo thứ tự byte nếu kết nối hoàn tất bình thường. Khi segment mất, TCP phát hiện qua ACK lặp, SACK/RACK hoặc timeout rồi truyền lại dữ liệu chưa được xác nhận. Receiver chỉ đưa byte liên tục đúng thứ tự lên luồng đọc của ứng dụng.

### UDP: datagram độc lập

UDP (User Datagram Protocol) là giao thức không hướng kết nối. Mỗi lần gửi tạo một **datagram** độc lập, mang payload và địa chỉ đích. Không có handshake vận chuyển trước khi gửi datagram đầu tiên.

UDP giữ **ranh giới thông điệp**: một lần gửi tương ứng với một datagram ở tầng UDP. Nếu receiver nhận được datagram và buffer đủ lớn, một lần nhận sẽ trả về thông điệp đó. UDP không biến các datagram thành một luồng byte liên tục.

UDP không có ACK, sequence number, retransmission, flow control hoặc congestion control tích hợp trong chính giao thức cơ bản. Datagrams có thể mất, trùng hoặc đến sai thứ tự. Ứng dụng có thể chấp nhận những đặc tính này hoặc tự xây dựng cơ chế bổ sung.

## 2. So sánh nhanh TCP và UDP

| Tiêu chí | TCP | UDP |
|---|---|---|
| Mô hình | Hướng kết nối | Không hướng kết nối |
| Thiết lập trước khi gửi | Three-way handshake thông thường | Không có handshake UDP |
| Đơn vị dữ liệu ứng dụng | Luồng byte | Datagram/message |
| Ranh giới lần gửi | Không được bảo toàn | Được bảo toàn theo từng datagram |
| Thứ tự | Giao byte theo thứ tự | Không bảo đảm thứ tự datagram |
| Mất dữ liệu | ACK, retransmission và timeout để phục hồi | Không tự truyền lại |
| Bản trùng | TCP loại trùng dữ liệu ở tầng vận chuyển | Ứng dụng có thể nhận datagram trùng |
| Flow control | Có receive window | Không có trong UDP cơ bản |
| Congestion control | Có congestion control trong TCP | Không có trong UDP cơ bản; ứng dụng/giao thức phía trên phải xử lý khi cần |
| Phần đầu tầng vận chuyển | Tối thiểu 20 byte, có thể dài hơn do options | Cố định 8 byte |
| Trạng thái ở endpoint | Duy trì trạng thái kết nối | Không cần trạng thái kết nối UDP ở tầng vận chuyển |
| Phù hợp thường gặp | Web, API, SSH, truyền file, database | DNS, thoại/video thời gian thực, telemetry, game, giao thức tùy biến |

Các đặc điểm trong bảng mô tả TCP và UDP cơ bản. Một giao thức cấp cao như QUIC có thể chạy trên UDP nhưng tự cung cấp độ tin cậy, kiểm soát tắc nghẽn và nhiều chức năng vận chuyển khác.

## 3. Kết nối: TCP handshake và UDP không bắt tay

### TCP three-way handshake

TCP dùng ba segment để thiết lập kết nối:

1. Client gửi SYN, đề xuất sequence number ban đầu và có thể quảng bá các TCP option như MSS, Window Scale, SACK Permitted và Timestamp.
2. Server phản hồi SYN-ACK, xác nhận SYN của client và quảng bá thông tin của server.
3. Client gửi ACK xác nhận SYN của server. Kết nối có thể bắt đầu trao đổi dữ liệu thông thường.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: Kết nối TCP đã thiết lập
    C->>S: Dữ liệu ứng dụng
    S-->>C: ACK
```

Handshake tạo trạng thái ở cả hai đầu và có chi phí ít nhất một lượt trao đổi mạng trước khi dữ liệu ứng dụng thông thường được gửi theo cách truyền thống. TCP Fast Open có thể cho phép dữ liệu đi cùng SYN trong các điều kiện được hỗ trợ, nhưng không làm thay đổi mô hình TCP có trạng thái.

### UDP gửi datagram ngay

UDP không có SYN, SYN-ACK hoặc ACK ở tầng vận chuyển. Ứng dụng có thể gọi sendto() để gửi datagram đầu tiên ngay khi socket và địa chỉ đích sẵn sàng. Việc không có handshake giúp tránh một lượt trao đổi thiết lập riêng, nhưng sender không nhận được xác nhận mặc định rằng datagram đã đến receiver.

```mermaid
sequenceDiagram
    participant C as UDP sender
    participant S as UDP receiver
    C->>S: Datagram đầu tiên
    Note over S: Nếu đến đúng socket, datagram được giao cho ứng dụng
    Note over C,S: UDP không tự gửi ACK xác nhận datagram
```

Không có handshake không đồng nghĩa UDP luôn nhanh hơn trong mọi tình huống. Nếu ứng dụng UDP cần xác nhận, thương lượng phiên, bảo mật hoặc retry, nó có thể phải trao đổi thêm nhiều thông điệp ở tầng ứng dụng. Một giao thức trên UDP có thể có chi phí thiết lập tương đương hoặc lớn hơn TCP.

## 4. Thứ tự dữ liệu và ranh giới thông điệp

Đây là khác biệt quan trọng khi thiết kế API và xử lý dữ liệu.

### TCP bảo toàn thứ tự byte nhưng không bảo toàn message boundary

Giả sử sender ghi:

```text
write("HELLO")
write("WORLD")
```

Receiver có thể đọc:

```text
read() -> "HELLOWORLD"
```

hoặc:

```text
read() -> "HEL"
read() -> "LOWOR"
read() -> "LD"
```

Các kết quả đều có thể hợp lệ vì TCP chỉ cung cấp luồng byte. Ứng dụng cần tự định nghĩa framing, chẳng hạn:

- **Length prefix:** đặt độ dài thông điệp trước payload.
- **Delimiter:** kết thúc thông điệp bằng dấu phân cách được escape đúng cách.
- **Fixed-size record:** mỗi bản ghi có độ dài cố định.
- **Application protocol framing:** dùng định dạng đã quy định như HTTP/2 frames hoặc giao thức nhị phân riêng.

Nếu không có framing, receiver không thể biết một lần read() tương ứng với một hay nhiều lần write() của sender.

### UDP bảo toàn ranh giới từng datagram

Giả sử sender gọi sendto() hai lần với payload HELLO và WORLD. Receiver nhận datagram sẽ đọc hai thông điệp riêng nếu cả hai đến nơi và buffer phù hợp. UDP không nối payload thành một luồng byte.

Tuy nhiên, datagram có thể đến theo thứ tự WORLD rồi HELLO. Nếu buffer nhận nhỏ hơn datagram, một số API có thể cắt phần dư và loại phần bị cắt; ứng dụng không thể đơn giản gọi recvfrom() lần nữa để đọc phần còn lại của cùng datagram. Cần cấp buffer phù hợp và kiểm tra cờ truncation theo API.

| Tình huống | TCP | UDP |
|---|---|---|
| Sender ghi/gửi A rồi B | Receiver đọc luồng byte AB theo thứ tự, ranh giới A/B không được giữ | Receiver nhận datagram A và B riêng nếu cả hai đến |
| B đến trước A ở mạng | TCP vẫn giao byte theo thứ tự, có thể phải chờ A | Ứng dụng có thể nhận B trước A |
| Một phần dữ liệu bị mất | TCP phục hồi byte thiếu trước khi giao tiếp luồng liên tục | Datagram bị mất không được UDP tự phục hồi |
| Một lần đọc nhỏ hơn thông điệp | Có thể chỉ đọc một phần luồng; gọi đọc tiếp để lấy byte còn lại | Datagram có thể bị truncation nếu buffer quá nhỏ |

## 5. Độ tin cậy: TCP phục hồi ở tầng vận chuyển, UDP để ứng dụng quyết định

### TCP ACK và retransmission

TCP đánh số byte bằng sequence number. Receiver gửi cumulative ACK để xác nhận byte tiếp theo đang chờ. Khi dữ liệu mất, sender có thể phát hiện qua Duplicate ACK, SACK/RACK hoặc Retransmission Timeout (RTO), rồi truyền lại phần chưa được xác nhận.

TCP loại dữ liệu trùng ở tầng vận chuyển và chỉ giao byte theo thứ tự cho ứng dụng. Điều này giúp ứng dụng xử lý luồng tin cậy mà không phải tự viết ACK và retry cho từng segment.

Độ tin cậy này có giới hạn: TCP bảo đảm luồng byte được truyền trong phạm vi kết nối còn hoạt động và lỗi được phục hồi theo giao thức. Nó không tự bảo đảm một giao dịch nghiệp vụ đã commit, một email đã được xử lý hay một lệnh đã được thực thi đúng một lần. Ứng dụng vẫn cần xác nhận ở cấp nghiệp vụ khi cần.

### UDP không tự xác nhận hoặc gửi lại

UDP checksum có thể phát hiện một số lỗi dữ liệu, nhưng không chứng minh datagram đã đến ứng dụng. UDP không có sequence number hoặc ACK chuẩn để phát hiện gap, và không tự truyền lại khi datagram mất.

Nếu cần độ tin cậy, ứng dụng có thể thêm:

1. Message ID hoặc sequence number để nhận diện và phát hiện gap.
2. ACK ở tầng ứng dụng với ý nghĩa xác nhận rõ ràng.
3. Timeout và retry có giới hạn.
4. Deduplication và idempotency để tránh thao tác lặp khi ACK bị mất.
5. Reorder buffer nếu cần xử lý theo thứ tự.
6. Deadline để loại dữ liệu không còn hữu ích.

Các cơ chế này tạo thêm trạng thái, độ phức tạp và lưu lượng. Nếu xây dựng trên UDP, ứng dụng phải xử lý cả retry storm, packet duplication, reordering, replay và các trường hợp peer khởi động lại.

## 6. Flow control và congestion control

Hai cơ chế có mục tiêu khác nhau:

- **Flow control** bảo vệ receiver khỏi bị gửi dữ liệu nhanh hơn khả năng tiêu thụ. TCP dùng receive window (rwnd) do receiver quảng bá.
- **Congestion control** điều chỉnh tốc độ gửi để tránh làm quá tải mạng. TCP dùng congestion window (cwnd) và thuật toán congestion control.

Trong TCP, lượng dữ liệu chưa được ACK đang bay thường bị giới hạn bởi giá trị nhỏ hơn giữa rwnd và cwnd. Khi receiver quảng bá zero window, sender tạm dừng dữ liệu mới và dùng Persist Timer/zero-window probe để kiểm tra khi cửa sổ mở lại. Khi phát hiện congestion hoặc loss, TCP điều chỉnh cwnd.

UDP cơ bản không có receive window hoặc congestion window. Một ứng dụng gửi UDP với tốc độ cao có thể làm đầy hàng đợi, gây loss cho chính nó và các luồng khác. Ứng dụng UDP chạy trên mạng công cộng cần có rate control hoặc congestion control phù hợp với giao thức và môi trường. Không nên coi việc không có congestion control là quyền gửi không giới hạn.

Các giao thức trên UDP như QUIC tự triển khai flow/congestion control và phục hồi mất dữ liệu ở tầng giao thức của chúng. Khi quan sát QUIC, cần phân biệt UDP là lớp vận chuyển bên dưới với các chức năng mà QUIC cung cấp bên trên.

## 7. Độ trễ và overhead: đánh đổi theo tình huống

UDP có header cố định 8 byte; TCP header cơ bản tối thiểu 20 byte và có thể dài hơn khi có options. UDP không cần handshake vận chuyển và không phải chờ retransmission ở tầng UDP. Những đặc điểm này có thể giảm overhead hoặc thời gian chờ trong ứng dụng phù hợp.

Tuy nhiên, không thể kết luận UDP luôn nhanh hơn:

- TCP có thể truyền dữ liệu liên tục, dùng congestion control và tối ưu cửa sổ; kết nối được giữ lâu có thể phân bổ chi phí handshake qua nhiều lần trao đổi.
- TCP retransmission và head-of-line blocking ở một luồng có thể làm dữ liệu phía sau phải chờ byte bị thiếu.
- UDP có thể giảm thời gian chờ nếu ứng dụng chấp nhận mất datagram hoặc bỏ dữ liệu đã quá hạn.
- Nếu ứng dụng UDP phải ACK, retry, sắp xếp lại, mã hóa và chống congestion, overhead bổ sung có thể đáng kể.
- Mạng, RTT, packet size, CPU, socket queue và thời gian xử lý ứng dụng thường ảnh hưởng nhiều hơn chênh lệch vài byte header.

| Yếu tố | TCP | UDP |
|---|---|---|
| Chi phí bắt đầu | Có handshake thông thường | Không có handshake UDP |
| Header cơ bản | 20 byte | 8 byte |
| Chờ dữ liệu thiếu | Luồng byte phía sau gap phải chờ phục hồi để giao đúng thứ tự | Ứng dụng quyết định chờ, bỏ hoặc xử lý datagram sau |
| Retry | Có sẵn trong TCP | Ứng dụng/giao thức phía trên tự triển khai nếu cần |
| Tối ưu cho deadline ngắn | Có thể chịu head-of-line và retransmission delay | Có thể bỏ datagram quá hạn, nếu nghiệp vụ cho phép |

## 8. Socket API và cách ứng dụng nhìn thấy hai giao thức

Trên hệ thống kiểu POSIX, TCP thường dùng SOCK_STREAM, UDP dùng SOCK_DGRAM:

```c
int tcp_fd = socket(AF_INET, SOCK_STREAM, 0);
int udp_fd = socket(AF_INET, SOCK_DGRAM, 0);
```

TCP server thường gọi bind(), listen() và accept(). Client gọi connect() để thiết lập kết nối. Sau đó hai bên dùng send()/recv() hoặc read()/write() để trao đổi luồng byte.

UDP server thường gọi bind() rồi dùng recvfrom() để nhận datagram và địa chỉ nguồn. Sender dùng sendto() để gửi datagram đến địa chỉ đích. UDP socket cũng có thể gọi connect() để gắn peer mặc định ở cấp API hệ điều hành, nhưng thao tác này **không tạo handshake UDP** và không chứng minh peer đang hoạt động.

Một khác biệt thực tế là TCP có socket kết nối riêng cho mỗi peer sau accept(), trong khi một UDP socket có thể nhận datagram từ nhiều peer trên cùng endpoint bind, tùy cách ứng dụng quản lý socket.

## 9. Ví dụ: cùng một yêu cầu có thể dùng TCP hoặc UDP

Giả sử ứng dụng cần gửi một yêu cầu nhỏ đến server và nhận phản hồi.

### Dùng TCP

1. Client thiết lập kết nối bằng handshake.
2. Client gửi yêu cầu theo luồng byte; giao thức ứng dụng phải có framing để server biết hết yêu cầu.
3. TCP xác nhận và phục hồi dữ liệu bị mất.
4. Server gửi phản hồi trên cùng kết nối.
5. Ứng dụng có thể giữ kết nối để gửi thêm yêu cầu, tránh lặp lại handshake.

### Dùng UDP

1. Client gửi một datagram chứa yêu cầu và địa chỉ đích.
2. Server nhận datagram nếu packet đến đúng socket và không bị loại bỏ.
3. Server gửi datagram phản hồi.
4. Client cần timeout nếu muốn phát hiện không có phản hồi.
5. Nếu retry, client nên giữ cùng Request ID; server cần deduplicate hoặc xử lý idempotent để tránh thực hiện yêu cầu hai lần.

UDP có thể tránh handshake ban đầu, nhưng độ tin cậy nghiệp vụ yêu cầu thêm logic. TCP có phục hồi vận chuyển tích hợp, nhưng vẫn cần protocol framing và ACK ở cấp nghiệp vụ nếu cần biết thao tác đã hoàn tất.

## 10. Chọn giao thức theo yêu cầu ứng dụng

Hãy bắt đầu từ ngữ nghĩa dữ liệu và hậu quả của mất gói, sau đó mới xét overhead hoặc độ trễ.

### TCP thường phù hợp khi

- Ứng dụng cần một luồng byte đầy đủ và đúng thứ tự.
- Mất một phần dữ liệu phải được phục hồi trước khi xử lý phần sau.
- Muốn dùng ACK, retransmission, flow control và congestion control tích hợp.
- Giao thức ứng dụng đã có framing phù hợp cho stream.
- Kết nối có thể được giữ và tái sử dụng cho nhiều lần trao đổi.

Ví dụ thường gặp: HTTP/1.1, HTTP/2, SSH, SMTP, truyền file, truy cập database và nhiều giao thức client/server.

### UDP thường phù hợp khi

- Mỗi thông điệp độc lập và ranh giới datagram có ý nghĩa.
- Ứng dụng có thể chấp nhận mất một số datagram hoặc tự xử lý loss.
- Dữ liệu mới có giá trị hơn dữ liệu cũ đã quá hạn.
- Cần gửi multicast/broadcast trong môi trường hỗ trợ.
- Giao thức phía trên tự cung cấp cơ chế cần thiết hoặc chỉ cần best-effort datagram.

Ví dụ thường gặp: DNS truyền thống, DHCP, NTP, RTP media, telemetry, game thời gian thực và một số giao thức khám phá dịch vụ. Các ví dụ này có thể dùng thêm cơ chế ứng dụng hoặc giao thức bảo mật riêng; không phải mọi luồng UDP đều chấp nhận mất dữ liệu như nhau.

### Đừng chọn chỉ dựa trên tên ứng dụng

Một ứng dụng có thể dùng cả TCP lẫn UDP cho những mục đích khác nhau. DNS thường dùng UDP cho truy vấn thông thường và có thể dùng TCP trong các trường hợp như phản hồi bị truncate hoặc zone transfer. HTTP/3 dùng QUIC trên UDP, trong khi HTTP/1.1 và HTTP/2 thường dùng TCP. Vì vậy, cần xác định giao thức cụ thể, phiên bản và yêu cầu vận hành thay vì suy ra từ tên sản phẩm.

## 11. Câu hỏi quyết định trước khi chọn

| Câu hỏi | Nếu câu trả lời là “có” | Hướng đánh giá |
|---|---|---|
| Mọi byte phải đến đủ và đúng thứ tự? | Có | TCP hoặc giao thức có reliability tương đương |
| Ranh giới từng thông điệp quan trọng? | Có | UDP tự nhiên giữ datagram boundary; TCP cần framing |
| Dữ liệu cũ hết hạn nhanh? | Có | UDP với deadline/loss policy có thể phù hợp |
| Ứng dụng có thể tự xử lý loss, retry, duplicate và reordering? | Không | Ưu tiên TCP hoặc transport đã cung cấp cơ chế này |
| Receiver cần được bảo vệ khỏi sender gửi quá nhanh? | Có | Dùng TCP flow control hoặc cơ chế tương đương ở giao thức phía trên UDP |
| Lưu lượng có thể gây congestion trên mạng chia sẻ? | Có | Cần congestion control phù hợp dù dùng TCP hay UDP |
| Có nhiều thông điệp nhỏ trên cùng một phiên? | Có | So sánh chi phí handshake, tái sử dụng kết nối và thiết kế transport |

Nếu chọn UDP cho dữ liệu quan trọng, hãy thiết kế trước hành vi khi mất, trùng, sai thứ tự, đến trễ, peer restart và retry. Nếu chọn TCP, hãy thiết kế framing, giới hạn message length, timeout ứng dụng và xử lý lỗi khi kết nối bị reset.

## 12. Độ tin cậy vận chuyển không đồng nghĩa với hoàn tất nghiệp vụ

TCP xác nhận byte đã được TCP stack ở đầu kia nhận theo luồng. Điều đó không chứng minh ứng dụng đã đọc byte, xác thực người dùng, ghi database hoặc commit giao dịch. Kết nối có thể bị đứt sau khi server nhận yêu cầu nhưng trước khi client nhận phản hồi.

UDP cũng có thể có độ tin cậy ở tầng ứng dụng nếu giao thức định nghĩa ACK, Request ID, retry, deduplication và trạng thái xử lý. Tuy nhiên, các cơ chế này cần được thiết kế và vận hành đúng; chỉ thêm ACK không tự giải quyết duplicate hoặc crash giữa lúc xử lý.

Ví dụ client gửi lệnh “tạo đơn hàng” qua TCP hoặc UDP rồi timeout. Trong cả hai trường hợp, client không thể kết luận server chưa tạo đơn. Client cần Request ID và API truy vấn kết quả hoặc cơ chế idempotency để retry an toàn. TCP giúp truyền byte tin cậy; nó không cung cấp exactly-once execution cho thao tác nghiệp vụ.

## 13. Bảo mật và xác thực

TCP không tự mã hóa payload hoặc xác thực ứng dụng. UDP cũng không tự cung cấp mã hóa hay xác thực. Các cơ chế như TLS thường chạy trên TCP; DTLS hoặc bảo mật của giao thức cấp cao có thể được dùng với UDP. QUIC tích hợp TLS 1.3 trong quá trình thiết lập kết nối của nó dù chạy trên UDP.

Khi dùng UDP, ứng dụng cần chú ý giả mạo địa chỉ nguồn, amplification/reflection, replay và việc kẻ tấn công gửi datagram làm tiêu tốn CPU/bộ nhớ. Khi dùng TCP, vẫn cần bảo vệ chống SYN flood, chiếm dụng kết nối, injection ở tầng ứng dụng và các rủi ro bảo mật khác. Chọn TCP hay UDP không thay thế thiết kế xác thực, phân quyền, mã hóa và giới hạn tài nguyên.

## 14. Quan sát TCP và UDP trong packet capture

Khi điều tra, hãy bắt đầu bằng địa chỉ IP, protocol number và port. Sau đó kiểm tra các trường đặc trưng:

| Dấu hiệu trong capture | TCP | UDP |
|---|---|---|
| Protocol ở IP | TCP (6) | UDP (17) |
| Header | Source/Destination Port, Sequence, ACK, flags, Window, Checksum, options | Source/Destination Port, Length, Checksum |
| Bắt đầu phiên | SYN, SYN-ACK, ACK | Không có handshake UDP |
| Phản hồi tầng vận chuyển | ACK và các cờ TCP | Không có ACK UDP chuẩn |
| Mất dữ liệu | Có thể thấy Duplicate ACK, retransmission, RTO | Cần sequence ID hoặc telemetry ứng dụng để phát hiện |
| Thứ tự | TCP sequence/ACK và luồng byte | Dựa vào sequence ID của ứng dụng nếu có |

Wireshark display filter hữu ích:

```text
tcp
udp
tcp.flags.syn == 1
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
udp.port == 53
```

Tên filter phân tích có thể thay đổi theo phiên bản Wireshark. Các nhãn tcp.analysis.* là kết quả suy luận của công cụ từ packet capture; UDP không có sequence number chuẩn để Wireshark tự phát hiện loss/reordering cho mọi ứng dụng.

Trên Linux, có thể bắt riêng từng giao thức:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-session.pcap 'tcp and host 192.0.2.10'
sudo tcpdump -nn -i any -s 0 -w udp-session.pcap 'udp and host 192.0.2.10'
```

Thay địa chỉ ví dụ bằng endpoint thực tế. Khi so sánh hai đầu, nên bắt gói ở sender và receiver nếu có thể. Capture tại một điểm chỉ cho thấy packet quan sát được tại điểm đó; nó không tự chứng minh ứng dụng đích đã xử lý dữ liệu.

## 15. Những hiểu lầm thường gặp

**“TCP giữ ranh giới mỗi lần send().”** Không đúng. TCP cung cấp byte stream; ứng dụng cần framing để khôi phục ranh giới thông điệp.

**“UDP luôn nhanh hơn TCP.”** Không đúng. UDP có ít overhead tầng vận chuyển hơn và không có handshake UDP, nhưng độ trễ thực tế phụ thuộc mạng, ứng dụng và cơ chế bổ sung. UDP retry hoặc xử lý reorder có thể tốn thời gian hơn TCP.

**“UDP không đáng tin cậy nên không dùng được cho ứng dụng quan trọng.”** Không nhất thiết. UDP có thể làm nền cho giao thức cấp cao có ACK, retry, congestion control và bảo mật; QUIC là ví dụ về transport hiện đại chạy trên UDP.

**“TCP đảm bảo server đã thực hiện xong yêu cầu.”** Không đúng. TCP xác nhận dữ liệu ở tầng vận chuyển, không xác nhận commit nghiệp vụ.

**“UDP không có trạng thái trong mọi trường hợp.”** UDP cơ bản không duy trì trạng thái kết nối như TCP, nhưng ứng dụng và hệ điều hành vẫn có thể giữ trạng thái socket, peer đã connect, session ID, retry window hoặc trạng thái giao thức cấp cao.

**“Không có congestion control là lợi thế miễn phí của UDP.”** Không đúng. Gửi quá nhanh có thể làm tăng loss và ảnh hưởng các luồng khác. Ứng dụng UDP cần kiểm soát tốc độ phù hợp.

## 16. Quy trình ra quyết định và kiểm chứng

Trước khi chọn transport cho một tính năng:

1. Xác định dữ liệu là luồng byte hay thông điệp độc lập.
2. Nêu rõ yêu cầu về delivery, ordering, duplicate và deadline.
3. Xác định ai chịu trách nhiệm retry, ACK, deduplication và phục hồi khi peer restart.
4. Đánh giá flow control, congestion control, giới hạn buffer và tốc độ gửi.
5. Đo RTT, throughput, loss, reordering và tail latency trên điều kiện mạng đại diện.
6. Kiểm tra framing nếu dùng TCP hoặc datagram size/MTU nếu dùng UDP.
7. Xác định bảo mật, xác thực và chống replay ở transport hay application layer.
8. Kiểm thử các tình huống mất packet, ACK bị mất, packet trùng, đảo thứ tự, timeout và receiver quá tải.

Không nên chọn giao thức chỉ dựa trên một benchmark ở mạng LAN sạch. Hành vi trong mạng Wi-Fi, mạng di động, VPN, đường truyền có RTT cao hoặc có loss có thể khác đáng kể. Hãy đo với workload và môi trường gần với triển khai thật.

TCP phù hợp khi ứng dụng cần luồng byte tin cậy, đúng thứ tự và muốn dùng các cơ chế phục hồi/điều khiển tích hợp. UDP phù hợp khi ứng dụng cần datagram độc lập, coi trọng ranh giới thông điệp hoặc muốn tự kiểm soát cách xử lý mất và dữ liệu quá hạn. Quyết định đúng dựa trên ngữ nghĩa dữ liệu, deadline và trách nhiệm phục hồi, không chỉ dựa trên giả định rằng một giao thức luôn nhanh hơn giao thức kia.
