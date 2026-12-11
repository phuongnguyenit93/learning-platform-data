# Bắt tay ba bước SYN, SYN-ACK và ACK

Trước khi hai ứng dụng trao đổi dữ liệu qua TCP, hai đầu cuối cần thiết lập trạng thái kết nối và đồng bộ số thứ tự ban đầu. TCP thực hiện việc này bằng quy trình bắt tay ba bước (three-way handshake): client gửi `SYN`, server trả `SYN-ACK`, rồi client xác nhận bằng `ACK`.

Bắt tay giúp hai phía xác nhận rằng đường truyền hai chiều có thể trao đổi segment TCP, thống nhất số thứ tự ban đầu và thương lượng một số tùy chọn như MSS, Window Scale và SACK Permitted. Sau khi hoàn tất, hai đầu cuối chuyển sang trạng thái `ESTABLISHED` và có thể truyền dữ liệu theo luồng byte TCP.

Sau bài học, bạn có thể:

- Trình bày ba thông điệp SYN, SYN-ACK và ACK theo đúng thứ tự.
- Giải thích số thứ tự ban đầu (ISN) và vì sao ACK xác nhận bằng ISN cộng một.
- Mô tả trạng thái TCP ở client và server trong quá trình bắt tay.
- Nhận biết các tùy chọn thường được thương lượng trong SYN.
- Phân biệt bắt tay TCP với TLS handshake và xác thực ở tầng ứng dụng.
- Đọc capture để phân biệt kết nối thành công, timeout, từ chối và SYN flood.

## 1. Vì sao TCP cần bắt tay?

TCP là giao thức hướng kết nối. Mỗi đầu cuối duy trì trạng thái về số thứ tự, dữ liệu đã xác nhận, cửa sổ nhận và các tham số của kết nối. Trước khi truyền dữ liệu thông thường, hai phía cần thống nhất trạng thái khởi đầu để có thể diễn giải đúng các byte và ACK nhận được.

Bắt tay ba bước giải quyết ba việc:

1. Client thông báo muốn mở kết nối và cung cấp số thứ tự ban đầu của mình.
2. Server xác nhận yêu cầu đó, đồng thời cung cấp số thứ tự ban đầu của server.
3. Client xác nhận số thứ tự của server để cả hai phía biết thông tin khởi tạo đã được trao đổi theo cả hai chiều.

Quy trình này cũng giúp phát hiện một số trường hợp gói cũ hoặc yêu cầu kết nối lặp lại. Nó không xác thực danh tính người dùng, không mã hóa dữ liệu và không chứng minh ứng dụng phía server có thể xử lý nghiệp vụ.

## 2. Ba bước SYN, SYN-ACK và ACK

Giả sử client có địa chỉ `192.0.2.25:51000` và muốn kết nối đến server `198.51.100.10:443`. Các địa chỉ thuộc dải dành cho tài liệu minh họa.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq = x
    Note over C: SYN-SENT
    S->>C: SYN + ACK, Seq = y, Ack = x + 1
    Note over S: SYN-RECEIVED
    C->>S: ACK, Seq = x + 1, Ack = y + 1
    Note over C,S: ESTABLISHED
```

### Bước 1: Client gửi SYN

Client tạo socket TCP và gọi `connect()` đến địa chỉ, cổng server. Ngăn xếp TCP của client phát một segment có cờ `SYN` được bật. Segment này chứa:

- Số thứ tự ban đầu của client, ký hiệu là `x` (Initial Sequence Number — ISN).
- Địa chỉ IP và cổng nguồn của client.
- Địa chỉ IP và cổng đích của server.
- Các tùy chọn TCP mà client muốn thương lượng, nếu có.

Sau khi gửi SYN, client chuyển sang trạng thái `SYN-SENT` và chờ phản hồi. SYN tiêu thụ một vị trí trong không gian số thứ tự, vì vậy số thứ tự kế tiếp của client là `x + 1` dù segment SYN không mang dữ liệu ứng dụng.

### Bước 2: Server trả SYN-ACK

Nếu server đang lắng nghe trên địa chỉ và cổng đích, TCP nhận SYN và tạo trạng thái cho kết nối đang mở. Server trả một segment có cả hai cờ `SYN` và `ACK`:

- `Seq = y`: số thứ tự ban đầu của server.
- `Ack = x + 1`: xác nhận SYN của client và cho biết server đang chờ byte có số thứ tự tiếp theo từ client.
- Các tùy chọn TCP do server quảng bá cho chiều truyền tương ứng.

Server chuyển sang trạng thái `SYN-RECEIVED` và chờ ACK cuối cùng. SYN của server cũng tiêu thụ một vị trí số thứ tự, vì vậy client cần xác nhận `y + 1`.

### Bước 3: Client gửi ACK

Khi nhận SYN-ACK hợp lệ, client kiểm tra ACK có xác nhận SYN của mình hay không. Sau đó client gửi segment `ACK` với:

- `Seq = x + 1`.
- `Ack = y + 1`.

Client chuyển sang `ESTABLISHED`. Khi server nhận ACK cuối cùng hợp lệ, server cũng chuyển sang `ESTABLISHED`. Kết nối TCP đã được thiết lập và hai phía có thể trao đổi dữ liệu ứng dụng.

## 3. ISN và quy tắc ACK cộng một

TCP đánh số từng byte trong luồng, không đánh số từng thông điệp ứng dụng. Mỗi chiều truyền có không gian số thứ tự riêng. ISN là điểm bắt đầu được chọn cho mỗi chiều khi mở kết nối.

SYN và FIN mỗi cờ tiêu thụ một vị trí trong không gian số thứ tự. Vì thế, dù SYN không mang byte dữ liệu ứng dụng, ACK vẫn tăng thêm một để xác nhận SYN. Đây là lý do trong bắt tay, client xác nhận `x + 1` và server xác nhận `y + 1`.

Ví dụ với các số thứ tự minh họa:

| Segment | Sequence Number | Acknowledgment Number | Ý nghĩa |
|---|---:|---:|---|
| Client → Server: SYN | 1000 | — | Client bắt đầu tại ISN 1000 |
| Server → Client: SYN-ACK | 7000 | 1001 | Server xác nhận SYN client; server bắt đầu tại ISN 7000 |
| Client → Server: ACK | 1001 | 7001 | Client xác nhận SYN server |
| Client → Server: dữ liệu 200 byte | 1001 | 7001 | Byte dữ liệu đầu tiên bắt đầu tại 1001 |

Các giá trị trên chỉ để minh họa. Trong thực tế, ISN không nhất thiết bắt đầu từ 0 hoặc một con số cố định. Việc chọn ISN cần tránh dự đoán dễ dàng và giảm nguy cơ nhầm segment cũ với dữ liệu của kết nối mới.

ACK là xác nhận cộng dồn: giá trị ACK N thường cho biết bên nhận đang chờ byte N tiếp theo. Khi bắt tay, ACK xác nhận SYN; sau đó ACK xác nhận tiến độ nhận byte dữ liệu trong luồng.

## 4. Trạng thái TCP ở hai đầu cuối

TCP duy trì máy trạng thái để kiểm soát việc mở, truyền dữ liệu và đóng kết nối. Các trạng thái quan trọng trong bắt tay chủ động và thụ động gồm:

| Trạng thái | Ý nghĩa trong quá trình kết nối |
|---|---|
| `CLOSED` | Không có kết nối TCP tương ứng đang hoạt động |
| `LISTEN` | Server chờ SYN đến trên socket lắng nghe |
| `SYN-SENT` | Client đã gửi SYN và đang chờ phản hồi |
| `SYN-RECEIVED` | Server đã nhận SYN, gửi SYN-ACK và chờ ACK cuối |
| `ESTABLISHED` | Bắt tay hoàn tất; hai phía có thể trao đổi dữ liệu |

Luồng trạng thái cơ bản:

```mermaid
flowchart TD
    A[Client: CLOSED] -->|connect / gửi SYN| B[Client: SYN-SENT]
    B -->|nhận SYN-ACK / gửi ACK| C[Client: ESTABLISHED]
    D[Server: LISTEN] -->|nhận SYN / gửi SYN-ACK| E[Server: SYN-RECEIVED]
    E -->|nhận ACK cuối| F[Server: ESTABLISHED]
```

Socket lắng nghe ở server vẫn giữ trạng thái `LISTEN` để tiếp nhận kết nối mới. Một kết nối đã được chấp nhận có trạng thái riêng, chẳng hạn `ESTABLISHED`. Vì vậy, trạng thái của socket lắng nghe không chuyển thành `ESTABLISHED` chỉ vì một client kết nối thành công.

## 5. Các tùy chọn TCP được thương lượng trong SYN

SYN và SYN-ACK có thể mang các TCP options để hai đầu thống nhất cách truyền dữ liệu hiệu quả hơn. Một số tùy chọn phổ biến:

| Tùy chọn | Mục đích |
|---|---|
| MSS (Maximum Segment Size) | Cho biết kích thước dữ liệu TCP tối đa mà đầu cuối sẵn sàng nhận trong một segment, không tính header IP/TCP cơ bản |
| Window Scale | Mở rộng cửa sổ nhận vượt giới hạn 16 bit của trường Window cơ bản |
| SACK Permitted | Cho biết đầu cuối hỗ trợ Selective Acknowledgment để báo các khối dữ liệu đã nhận ngoài phần liên tục |
| Timestamps | Cung cấp timestamp để hỗ trợ đo RTT và một số cơ chế bảo vệ số thứ tự |

Các tùy chọn được trao đổi trong SYN có quy tắc riêng. Ví dụ, Window Scale được thương lượng trong SYN và SYN-ACK; mỗi đầu cuối quảng bá hệ số áp dụng cho cửa sổ nhận do chính nó gửi sau bắt tay. MSS được quảng bá theo chiều nhận dữ liệu. Không phải kết nối nào cũng có đủ mọi tùy chọn; điều đó phụ thuộc khả năng của hệ điều hành và chính sách cấu hình.

SYN cũng có giới hạn kích thước header và không gian tùy chọn TCP. Nếu hai phía không hỗ trợ một tùy chọn, kết nối vẫn có thể thiết lập bằng các chức năng cơ bản tương thích.

## 6. Bắt tay TCP không phải TLS handshake

TCP hoạt động ở tầng vận chuyển và thiết lập một luồng byte giữa hai đầu cuối. TLS thường chạy phía trên TCP trong các phiên bản HTTP truyền thống để xác thực máy chủ, thương lượng thuật toán mã hóa và thiết lập khóa phiên.

Với HTTPS chạy trên TCP, trình tự khái quát thường là:

```text
Client                         Server
   |                              |
   |------ TCP SYN -------------->|
   |<----- TCP SYN-ACK -----------|
   |------ TCP ACK -------------->|
   |                              |
   |<==== TLS handshake =========>|
   |                              |
   |<==== HTTP application data ==>|
```

TCP handshake hoàn tất chỉ cho biết kết nối vận chuyển đã được thiết lập. TLS handshake có thể thất bại sau đó do chứng chỉ, tên máy chủ, phiên bản TLS, cipher suite hoặc cấu hình bảo mật. Tương tự, TLS thành công vẫn chưa bảo đảm yêu cầu HTTP hoặc nghiệp vụ phía server xử lý thành công.

Với HTTP/3, QUIC chạy trên UDP và tích hợp quá trình thiết lập bảo mật/kết nối của QUIC. Vì vậy, không nên áp dụng sơ đồ TCP handshake ở trên cho HTTP/3.

## 7. Khi bắt tay không hoàn tất

Không phải mọi SYN đều nhận được SYN-ACK. Quan sát phản hồi giúp khoanh vùng nguyên nhân.

### 7.1. Không có phản hồi SYN

Client gửi SYN nhưng không thấy SYN-ACK hoặc RST. Client có thể tiếp tục truyền lại SYN sau các khoảng chờ tăng dần. Những nguyên nhân có thể gồm:

- Server hoặc địa chỉ đích không thể truy cập.
- Firewall hoặc ACL âm thầm loại bỏ SYN hay SYN-ACK.
- Định tuyến sai hoặc đường về bị lỗi.
- Server quá tải hoặc tài nguyên xử lý kết nối bị cạn.
- Gói phản hồi bị mất trên đường truyền.

Nếu không có phản hồi, client thường ở `SYN-SENT` cho đến khi kết nối thành công hoặc hết thời gian chờ. Một lần timeout không xác định được chính xác vị trí gói bị mất; cần capture ở cả client và server hoặc các điểm mạng trung gian.

### 7.2. Server trả RST

Nếu server nhận SYN đến một cổng TCP không có socket lắng nghe phù hợp, hệ điều hành thường trả RST để từ chối kết nối. Client nhận RST thường báo lỗi kết nối bị từ chối (connection refused) thay vì chờ timeout.

RST cũng có thể xuất hiện khi kết nối bị đặt lại do trạng thái không hợp lệ hoặc một thiết bị trung gian chủ động từ chối. Vì vậy, cần kiểm tra địa chỉ nguồn của RST và capture gần server để xác định thiết bị nào phát gói.

### 7.3. SYN-ACK được gửi nhưng ACK cuối không đến

Server nhận SYN, gửi SYN-ACK và chuyển sang `SYN-RECEIVED`, nhưng không nhận ACK cuối cùng. Có thể SYN-ACK bị mất trên đường về, client không nhận được, ACK cuối bị lọc hoặc client đã bỏ kết nối. Server có thể truyền lại SYN-ACK theo bộ định thời.

Nếu hiện tượng xảy ra với số lượng lớn, cần kiểm tra đường về, firewall/NAT, tải server và khả năng bị tấn công làm cạn tài nguyên trạng thái kết nối.

## 8. SYN flood và SYN cookies

Trong bắt tay TCP thông thường, server phải duy trì trạng thái cho kết nối đang ở `SYN-RECEIVED` trong khi chờ ACK cuối. Kẻ tấn công có thể gửi rất nhiều SYN nhưng không hoàn tất bắt tay, làm tăng số kết nối bán mở và tiêu thụ tài nguyên hàng đợi. Kiểu tấn công này được gọi là **SYN flood**.

Một biện pháp giảm tác động là **SYN cookies**. Khi áp lực hàng đợi tăng, server có thể mã hóa một phần thông tin cần thiết vào giá trị sequence number trong SYN-ACK thay vì cấp phát đầy đủ trạng thái cho mỗi SYN ngay lập tức. Khi ACK cuối quay lại với giá trị hợp lệ, server kiểm tra cookie và tạo trạng thái kết nối.

SYN cookies giúp giảm nhu cầu giữ trạng thái cho các yêu cầu chưa hoàn tất, nhưng không phải giải pháp duy nhất và không loại bỏ mọi chi phí của lưu lượng tấn công. Vận hành thực tế còn có thể cần lọc lưu lượng, giới hạn tốc độ, tăng năng lực mạng và giám sát hàng đợi.

## 9. Trường hợp đặc biệt: simultaneous open

Mô hình phổ biến là client chủ động gửi SYN và server đang `LISTEN`. TCP cũng hỗ trợ tình huống hiếm hơn gọi là **simultaneous open**, khi hai đầu cuối cùng chủ động gửi SYN đến nhau gần như đồng thời. Mỗi phía có thể nhận SYN khi đang ở `SYN-SENT`, gửi SYN-ACK và tiếp tục hoàn tất bắt tay.

Trường hợp này không thay đổi ý nghĩa của việc trao đổi số thứ tự và xác nhận SYN ở cả hai chiều, nhưng chuỗi trạng thái khác mô hình client/server thông thường. Hầu hết ứng dụng web không cần triển khai simultaneous open trực tiếp; biết đến nó giúp hiểu vì sao một capture có thể chứa SYN từ cả hai phía.

## 10. Phân tích bắt tay bằng công cụ

### 10.1. Dùng Wireshark

Mở capture và lọc các segment có cờ SYN:

```text
tcp.flags.syn == 1
```

Một số filter khác:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.stream == 0
```

Ý nghĩa:

- `SYN=1, ACK=0`: thường là SYN mở đầu từ phía chủ động.
- `SYN=1, ACK=1`: thường là SYN-ACK phản hồi.
- `RST=1`: segment đặt lại hoặc từ chối kết nối.
- `tcp.analysis.retransmission`: Wireshark đánh dấu segment có dấu hiệu được truyền lại.
- `tcp.stream == 0`: giới hạn hiển thị vào một luồng TCP cụ thể; số stream tùy capture.

Trong Packet Details, mở Transmission Control Protocol để xem Sequence Number, Acknowledgment Number, flags và TCP options. Nếu bật relative sequence numbers, Wireshark có thể hiển thị số tương đối thay cho ISN tuyệt đối; điều này thuận tiện khi đọc luồng nhưng cần lưu ý khi đối chiếu log hoặc công cụ khác.

### 10.2. Dùng tcpdump

Trên Linux, có thể bắt handshake theo địa chỉ và cổng:

```bash
# Quan sát bắt tay đến TCP port 443
sudo tcpdump -nn -i any 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-ack) != 0)'

# Lưu toàn bộ lưu lượng của một máy đích để phân tích sau
sudo tcpdump -nn -i any 'host 198.51.100.10 and tcp port 443' -w tcp-handshake.pcap
```

Trong capture, ghép các segment theo bộ bốn địa chỉ/cổng và thời gian. Đừng chỉ nhìn một gói SYN riêng lẻ: cần tìm SYN-ACK và ACK cuối để xác định handshake đã hoàn tất hay chưa.

### 10.3. Kiểm tra socket trên hệ điều hành

Trên Linux:

```bash
# Xem các socket TCP và trạng thái
ss -tan

# Xem socket đang lắng nghe
ss -ltnp

# Lọc các kết nối đang ở SYN-SENT hoặc SYN-RECV
ss -tan state syn-sent
ss -tan state syn-recv
```

Trên Windows:

```powershell
# Xem kết nối TCP hiện tại và PID
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess

# Hoặc dùng netstat
netstat -ano -p tcp
```

`SYN-SENT` ở client cho thấy yêu cầu mở kết nối chưa được hoàn tất. `SYN-RECV` ở server cho thấy server đã nhận SYN và đang chờ bước tiếp theo. Các trạng thái này chỉ là ảnh chụp tại thời điểm quan sát; hãy đối chiếu với capture và log để biết chúng tồn tại trong bao lâu.

## 11. Quy trình khoanh vùng lỗi kết nối

Khi client không kết nối được đến dịch vụ TCP, thực hiện theo thứ tự:

1. **Xác nhận đích:** kiểm tra hostname, IP đã phân giải, cổng và giao thức TCP.
2. **Kiểm tra listener:** trên server, xác nhận tiến trình đang `LISTEN` đúng địa chỉ và cổng.
3. **Thử kết nối từ client:** ghi lại lỗi là timeout, connection refused hay kết nối thành công nhưng ứng dụng không phản hồi.
4. **Bắt gói ở client:** xác định SYN có được gửi đi, có SYN-ACK quay về hay không.
5. **Bắt gói ở server:** xác định SYN có đến server, server có phát SYN-ACK và có nhận ACK cuối hay không.
6. **Kiểm tra đường đi và chính sách:** đối chiếu firewall, NAT, ACL, route và tải hệ thống.
7. **Kiểm tra tầng phía trên:** nếu handshake hoàn tất, tiếp tục xem TLS handshake, giao thức ứng dụng và log dịch vụ.

| Dấu hiệu | Hướng điều tra đầu tiên |
|---|---|
| SYN lặp lại, không thấy SYN-ACK ở client | Kiểm tra listener, firewall, route và capture phía server |
| Server phát RST ngay sau SYN | Kiểm tra dịch vụ có lắng nghe đúng IP/cổng không; xác minh nơi phát RST |
| Server phát SYN-ACK nhưng không thấy ACK cuối | Kiểm tra chiều về, NAT/firewall và capture ở client |
| Bắt tay hoàn tất nhưng ứng dụng không trả lời | Kiểm tra TLS, giao thức ứng dụng, timeout và log |
| Nhiều SYN-RECV kéo dài | Kiểm tra tải, backlog, đường về và dấu hiệu SYN flood |

## 12. Những nhầm lẫn thường gặp

- **“SYN là yêu cầu gửi dữ liệu ứng dụng.”** SYN khởi tạo trạng thái TCP và đồng bộ số thứ tự; nó không phải thông điệp đăng nhập hay yêu cầu HTTP.
- **“SYN không mang dữ liệu nên không tiêu thụ sequence number.”** SYN tiêu thụ một vị trí trong không gian số thứ tự, vì vậy ACK xác nhận ISN cộng một.
- **“Server đã gửi SYN-ACK nghĩa là client đã kết nối.”** Server vẫn chờ ACK cuối; bắt tay chỉ hoàn tất khi bước này được nhận hợp lệ.
- **“TCP handshake cũng là TLS handshake.”** TCP tạo kết nối vận chuyển; TLS thực hiện xác thực và mã hóa ở tầng trên.
- **“Connection refused và timeout là cùng một lỗi.”** RST thường dẫn đến từ chối nhanh; timeout thường cho biết không nhận được phản hồi phù hợp trong thời gian chờ.
- **“Bắt tay thành công nghĩa là ứng dụng hoạt động tốt.”** Nó chỉ xác nhận TCP đã thiết lập; dịch vụ vẫn có thể lỗi sau đó.
- **“Ba bước luôn phải đến từ một client và một server cố định.”** TCP còn hỗ trợ simultaneous open, dù ít gặp trong ứng dụng thông thường.

## 13. Ghi nhớ

Bắt tay TCP ba bước gồm SYN từ client, SYN-ACK từ server và ACK cuối từ client. Hai phía trao đổi ISN riêng; SYN tiêu thụ một số thứ tự nên ACK xác nhận bằng ISN cộng một. Client đi qua `SYN-SENT`, server đi qua `SYN-RECEIVED`, rồi cả hai đạt `ESTABLISHED` khi bắt tay hoàn tất.

Trong SYN có thể thương lượng MSS, Window Scale, SACK Permitted và Timestamps. Nếu bắt tay thất bại, hãy phân biệt không phản hồi, RST và SYN-ACK không được xác nhận. Dùng capture cùng trạng thái socket để xác định gói bị mất ở đâu; nếu TCP đã `ESTABLISHED`, tiếp tục kiểm tra TLS và tầng ứng dụng.
