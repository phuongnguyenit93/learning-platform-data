# Thiết lập TCP, bắt tay ba bước và trạng thái kết nối

Trong module **Computer Science System Foundations**, mạng máy tính giúp các tiến trình trao đổi dữ liệu qua nhiều máy và nhiều mạng trung gian. TCP (*Transmission Control Protocol*) cung cấp một luồng byte tin cậy, có thứ tự giữa hai đầu giao tiếp. Trước khi trao đổi dữ liệu thông thường, hai đầu cần thiết lập trạng thái kết nối và đồng bộ số thứ tự ban đầu. Quá trình này được gọi là **bắt tay ba bước** (*three-way handshake*).

Bắt tay TCP không chỉ là ba gói tin theo một mẫu cố định. Nó là một phần của máy trạng thái giao thức: client chủ động mở kết nối, server lắng nghe và chấp nhận yêu cầu, hai bên trao đổi số thứ tự và xác nhận rằng cả hai chiều có thể giao tiếp. Hiểu các cờ SYN/ACK, số thứ tự, trạng thái `SYN-SENT`, `SYN-RECEIVED`, `ESTABLISHED`, cùng cách xử lý mất gói giúp đọc packet capture và chẩn đoán lỗi kết nối.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao TCP cần thiết lập kết nối trước khi trao đổi dữ liệu thông thường.
- Phân biệt active open ở client và passive open ở server.
- Mô tả ba bước SYN, SYN-ACK và ACK cùng ý nghĩa của từng gói.
- Tính số ACK dựa trên Initial Sequence Number (ISN) và giải thích vì sao SYN tiêu thụ một số thứ tự.
- Đọc các trạng thái TCP cơ bản trong quá trình thiết lập kết nối.
- Giải thích vai trò của MSS, window scaling, SACK và timestamp trong quá trình thương lượng tùy chọn.
- Mô tả cách TCP xử lý SYN hoặc SYN-ACK bị mất và cách server hạn chế SYN flood.
- Phân biệt TCP handshake với TLS handshake và với việc ứng dụng chấp nhận yêu cầu.
- Dùng `ss` và `tcpdump` để quan sát trạng thái và gói tin thiết lập TCP.

## 1. TCP connection là gì?

TCP là giao thức tầng vận chuyển hướng kết nối (*connection-oriented*). Nó cung cấp cho ứng dụng một **luồng byte** (*byte stream*) hai chiều: dữ liệu gửi ở một đầu được chuyển đến đầu kia theo thứ tự, không để ứng dụng phải tự xử lý việc phân mảnh, sắp xếp lại và truyền lại từng đoạn như khi dùng UDP.

TCP duy trì trạng thái ở cả hai đầu kết nối. Trạng thái đó bao gồm thông tin về số thứ tự, dữ liệu đã xác nhận, cửa sổ nhận, các bộ đếm thời gian, tùy chọn đã thương lượng và trạng thái đóng/mở. Vì vậy, trước khi gửi dữ liệu thông thường, hai bên phải tạo ra trạng thái tương thích.

Một kết nối TCP thường được nhận diện bằng bộ bốn (*four-tuple*):

- Địa chỉ IP nguồn.
- Cổng TCP nguồn.
- Địa chỉ IP đích.
- Cổng TCP đích.

Ví dụ, một client `192.0.2.10:53000` kết nối đến server `198.51.100.20:443`. Một kết nối khác từ cùng client đến cùng server nhưng dùng cổng nguồn khác sẽ là kết nối TCP khác. NAT có thể thay đổi địa chỉ hoặc cổng được nhìn thấy trên từng đoạn đường truyền.

### Kết nối là hai chiều

TCP là full-duplex: sau khi thiết lập, hai đầu có thể gửi dữ liệu đồng thời theo hai chiều. Mỗi chiều có không gian số thứ tự và xác nhận riêng. Bắt tay ba bước giúp hai đầu đồng bộ số thứ tự ban đầu của cả hai chiều trước khi luồng dữ liệu tiếp tục.

TCP cung cấp luồng byte, không bảo toàn ranh giới thông điệp của ứng dụng. Nếu ứng dụng gửi hai lần `send()`, phía nhận có thể đọc dữ liệu thành một lần hoặc nhiều lần; framing vẫn là trách nhiệm của giao thức ứng dụng.

## 2. Vai trò của client và server

Quá trình mở kết nối có hai vai trò:

- **Active open:** một đầu chủ động gửi yêu cầu kết nối. Trong mô hình client-server thông thường, client gọi `connect()` và bắt đầu bắt tay.
- **Passive open:** một đầu ở trạng thái lắng nghe, chờ yêu cầu đến. Server tạo socket, gắn địa chỉ/cổng, gọi `listen()` rồi chờ kết nối.

Server thường có một socket lắng nghe (*listening socket*) gắn với cổng dịch vụ, ví dụ TCP port 443. Khi handshake hoàn tất, hệ điều hành tạo hoặc đưa một socket kết nối đã thiết lập vào hàng đợi để ứng dụng lấy bằng `accept()`. Socket lắng nghe tiếp tục phục vụ các kết nối mới; socket trả về từ `accept()` đại diện cho một kết nối cụ thể.

`listen()` không có nghĩa server đã thiết lập một kết nối TCP với một client cụ thể. Nó đưa socket vào trạng thái chờ kết nối đến. `accept()` cũng không tự gửi SYN; nó lấy một kết nối đã được kernel thiết lập và đang chờ ứng dụng xử lý.

## 3. Các trường header TCP liên quan đến handshake

Header TCP chứa nhiều trường; các trường sau đặc biệt quan trọng khi thiết lập kết nối:

| Trường | Vai trò |
|---|---|
| Source Port | Cổng của tiến trình gửi ở đầu hiện tại |
| Destination Port | Cổng dịch vụ hoặc ứng dụng đích |
| Sequence Number | Số thứ tự của byte đầu tiên trong phần dữ liệu segment; khi có SYN, trường này mang ISN |
| Acknowledgment Number | Số thứ tự byte tiếp theo mà bên gửi ACK mong nhận |
| Data Offset | Độ dài header TCP, dùng để xác định vị trí payload |
| Flags | Các cờ điều khiển như SYN, ACK, FIN, RST, PSH, URG, ECE và CWR |
| Window | Cửa sổ nhận được quảng bá trong header |
| Options | Các tùy chọn như MSS, window scale, SACK permitted và timestamp |

### SYN và ACK

- **SYN (Synchronize):** yêu cầu đồng bộ số thứ tự ban đầu; SYN thường xuất hiện trong segment đầu tiên của một lần mở kết nối.
- **ACK (Acknowledgment):** cho biết trường Acknowledgment Number có hiệu lực và xác nhận dữ liệu hoặc số thứ tự đã nhận.

Một segment có thể đồng thời mang nhiều cờ. Segment thứ hai của handshake thường có cả SYN và ACK vì server vừa gửi ISN của mình vừa xác nhận SYN từ client.

### Sequence number đếm byte

TCP dùng số thứ tự theo byte trong luồng, không phải số thứ tự theo từng gói. Trường Sequence Number trong một segment thông thường chỉ vị trí byte đầu tiên của payload. SYN và FIN mỗi cờ tiêu thụ một vị trí trong không gian số thứ tự dù không mang byte dữ liệu ứng dụng.

Do SYN tiêu thụ một vị trí, nếu client gửi SYN với ISN là `x`, server xác nhận bằng `ACK = x + 1`. Nếu server gửi SYN với ISN là `y`, client xác nhận bằng `ACK = y + 1`. Số thứ tự là số nguyên 32 bit và quay vòng theo modulo \(2^{32}\); ví dụ dưới đây dùng số nhỏ để dễ theo dõi. ISN được chọn theo cơ chế có tính ngẫu nhiên để giảm khả năng một segment cũ hoặc giả mạo được chấp nhận như dữ liệu thuộc kết nối mới.

## 4. Bắt tay TCP ba bước

Bắt tay tiêu chuẩn gồm ba segment. Giả sử client chọn ISN `1000` và server chọn ISN `7000`.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    Note over C: CLOSED
    Note over S: LISTEN
    C->>S: SYN, Seq=1000
    Note over C: SYN-SENT
    Note over S: SYN-RECEIVED
    S-->>C: SYN-ACK, Seq=7000, Ack=1001
    C->>S: ACK, Seq=1001, Ack=7001
    Note over C,S: ESTABLISHED
```

### Bước 1: client gửi SYN

Client chọn một ISN, ví dụ `1000`, rồi gửi segment có:

```text
Flags: SYN
Sequence Number: 1000
Acknowledgment Number: không có hiệu lực vì cờ ACK=0
```

Client chuyển từ `CLOSED` sang `SYN-SENT`. Segment SYN thông báo rằng client muốn mở kết nối và đề xuất số thứ tự ban đầu cho chiều client gửi sang server.

SYN cũng có thể mang các TCP options mà client muốn thương lượng, chẳng hạn MSS, window scaling, SACK permitted và timestamp.

### Bước 2: server trả SYN-ACK

Nếu server đang lắng nghe trên cổng đích và chấp nhận yêu cầu ở tầng TCP, nó chọn ISN riêng, ví dụ `7000`, rồi gửi:

```text
Flags: SYN, ACK
Sequence Number: 7000
Acknowledgment Number: 1001
```

`ACK = 1001` xác nhận SYN của client có `Seq = 1000`; vì SYN chiếm một số thứ tự, byte/số thứ tự tiếp theo được mong đợi là `1001`. Đồng thời, `SYN = 1` và `Seq = 7000` khởi tạo số thứ tự cho chiều server gửi sang client.

Server chuyển từ `LISTEN` sang `SYN-RECEIVED` và chờ ACK cuối cùng. Segment SYN-ACK có thể mang các tùy chọn mà server chấp nhận hoặc quảng bá theo quy tắc thương lượng. Nếu không có socket lắng nghe trên cổng đích và gói không bị firewall loại bỏ, máy đích thường phản hồi bằng RST (thường là RST-ACK) thay vì SYN-ACK.

### Bước 3: client gửi ACK

Client nhận SYN-ACK, kiểm tra ACK của server và gửi segment cuối:

```text
Flags: ACK
Sequence Number: 1001
Acknowledgment Number: 7001
```

`ACK = 7001` xác nhận SYN của server có `Seq = 7000`. Client chuyển sang `ESTABLISHED` sau khi gửi ACK cuối. Khi server nhận ACK hợp lệ, nó cũng chuyển từ `SYN-RECEIVED` sang `ESTABLISHED`.

Sau bước này, TCP connection được thiết lập ở cả hai đầu. Ứng dụng có thể gửi dữ liệu trên luồng byte. Trong một số triển khai, ACK cuối có thể được gộp với dữ liệu ứng dụng đầu tiên, nhưng ý nghĩa xác nhận SYN của server vẫn được giữ.

### Tóm tắt số thứ tự

| Segment | Sequence Number | Acknowledgment Number | Ý nghĩa |
|---|---:|---:|---|
| Client → Server: SYN | 1000 | — | Client đề xuất ISN 1000 |
| Server → Client: SYN-ACK | 7000 | 1001 | Server đề xuất ISN 7000 và xác nhận SYN của client |
| Client → Server: ACK | 1001 | 7001 | Client xác nhận SYN của server |

Sau handshake, byte dữ liệu đầu tiên của client có thể mang sequence number `1001`; byte dữ liệu đầu tiên của server có thể mang sequence number `7001`, nếu chưa có dữ liệu nào khác tiêu thụ số thứ tự.

## 5. Vì sao cần ba bước?

Hai bước chỉ cho phép client gửi SYN và server trả SYN-ACK. Sau hai bước, server biết client đã gửi SYN và client biết server đã nhận được SYN, nhưng server chưa biết chắc client đã nhận được SYN-ACK của nó.

ACK thứ ba hoàn tất xác nhận hai chiều:

- Client chứng minh nó nhận được SYN-ACK và xác nhận ISN của server.
- Server nhận ACK cuối và biết client đã nhận được phản hồi của server.
- Hai bên có cơ hội xác nhận số thứ tự ban đầu của chiều gửi và chiều nhận.

Việc xác nhận này giúp TCP tránh xem một SYN cũ hoặc bị trì hoãn như một kết nối mới hợp lệ trong những tình huống mạng phức tạp. Handshake không chứng minh ứng dụng ở phía server đã xử lý một yêu cầu nghiệp vụ; nó chỉ thiết lập trạng thái TCP tại kernel.

## 6. Máy trạng thái TCP trong quá trình thiết lập

TCP định nghĩa một máy trạng thái để quản lý kết nối. Các trạng thái quan trọng khi thiết lập gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| `CLOSED` | Không có kết nối TCP đang hoạt động |
| `LISTEN` | Server chờ yêu cầu kết nối đến trên socket lắng nghe |
| `SYN-SENT` | Client đã gửi SYN và đang chờ phản hồi |
| `SYN-RECEIVED` | Server đã nhận SYN, gửi SYN-ACK và đang chờ ACK cuối |
| `ESTABLISHED` | Kết nối đã thiết lập; hai đầu có thể trao đổi luồng dữ liệu |

Luồng trạng thái thông thường:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> SYN_SENT: Active open / gửi SYN
    CLOSED --> LISTEN: Passive open / listen()
    LISTEN --> SYN_RECEIVED: Nhận SYN, gửi SYN-ACK
    SYN_SENT --> ESTABLISHED: Nhận SYN-ACK, gửi ACK
    SYN_RECEIVED --> ESTABLISHED: Nhận ACK hợp lệ
    LISTEN --> CLOSED: Đóng socket lắng nghe
```

Sơ đồ tập trung vào đường thiết lập thông thường. TCP còn có các trạng thái đóng kết nối như `FIN-WAIT-1`, `FIN-WAIT-2`, `CLOSE-WAIT`, `LAST-ACK`, `CLOSING` và `TIME-WAIT`. Các trạng thái đó thuộc quá trình kết thúc kết nối và được phân tích riêng khi cần.

### Client và server không chuyển trạng thái cùng thời điểm

Sau khi client gửi ACK cuối, client có thể vào `ESTABLISHED` trước khi server nhận được ACK đó. Trong khoảng ngắn này, client nghĩ kết nối đã thiết lập, còn server có thể vẫn ở `SYN-RECEIVED`. Nếu ACK cuối bị mất, server có thể gửi lại SYN-ACK; client đã ở `ESTABLISHED` sẽ phản hồi lại ACK phù hợp.

Vì vậy, trạng thái ở hai đầu không nhất thiết thay đổi đồng thời. Mạng có độ trễ, mất gói và truyền lại khiến các chuyển trạng thái diễn ra ở các thời điểm khác nhau.

## 7. Các TCP options được thương lượng trong handshake

SYN và SYN-ACK có thể mang TCP options để hai đầu thống nhất cách truyền dữ liệu. Các tùy chọn phổ biến gồm:

### Maximum Segment Size (MSS)

MSS cho biết lượng dữ liệu TCP tối đa mà bên quảng bá sẵn sàng nhận trong một segment, không tính header TCP và IP. MSS thường được tính dựa trên MTU và kích thước header cơ bản. Ví dụ với Ethernet MTU 1500 byte, IPv4 header 20 byte và TCP header cơ bản 20 byte, MSS phổ biến là 1460 byte.

MSS quảng bá không bao gồm header TCP/IP; khi một segment thực tế mang TCP options, phần dữ liệu trong segment đó có thể nhỏ hơn để tổng kích thước vẫn phù hợp với MTU.

MSS là thông tin theo chiều nhận: client quảng bá MSS cho dữ liệu server gửi đến client; server quảng bá MSS cho dữ liệu client gửi đến server. MSS không phải kích thước gói IP tối đa của mọi đường truyền; PMTU và các tunnel có thể yêu cầu giới hạn segment nhỏ hơn.

### Window Scale

Trường Window cơ bản trong TCP header có 16 bit. **Window Scale** cho phép hai đầu mở rộng cửa sổ nhận hiệu dụng để hỗ trợ băng thông cao và độ trễ lớn. Hệ số scale được trao đổi trong SYN; mỗi đầu quảng bá hệ số áp dụng cho cửa sổ nhận của chính mình.

Tùy chọn này chỉ được thương lượng khi bắt tay. Nó giúp TCP quảng bá lượng dữ liệu có thể nhận lớn hơn 65.535 byte, nhưng không tự quyết định tốc độ gửi; congestion control và cửa sổ nhận cùng tham gia giới hạn dữ liệu đang bay.

### Selective Acknowledgment (SACK Permitted)

SACK cho phép bên nhận báo các khối byte đã nhận ngoài phần liên tục đầu tiên. Trong handshake, hai đầu có thể quảng bá `SACK Permitted` để cho biết hỗ trợ tùy chọn này. Khi có mất gói, SACK giúp bên gửi truyền lại những đoạn còn thiếu mà không cần gửi lại toàn bộ dữ liệu sau điểm mất.

### Timestamp

TCP timestamp có thể hỗ trợ tính RTT và cơ chế chống nhầm lẫn segment cũ trong một số tình huống. Nếu được sử dụng, tùy chọn này được thương lượng trong handshake và xuất hiện trong các segment tiếp theo theo quy tắc TCP.

### Các tùy chọn không được thương lượng luôn giống nhau

Mỗi chiều có thể quảng bá giá trị riêng. MSS, window scale và các tùy chọn khác có quy tắc trao đổi khác nhau; không nên giả định hai bên luôn chọn cùng một con số. Một số tùy chọn cũng có thể không được hỗ trợ hoặc bị thiết bị trung gian loại bỏ.

## 8. Điều gì xảy ra nếu một gói handshake bị mất?

TCP dùng bộ đếm thời gian và truyền lại để xử lý segment thiết lập bị mất. Cách hoạt động chi tiết phụ thuộc trạng thái, bộ đếm thời gian, chính sách kernel và tình trạng mạng.

### SYN đầu tiên bị mất

Nếu SYN của client bị mất trên đường đến server, server không nhận được yêu cầu và không gửi SYN-ACK. Client vẫn ở `SYN-SENT`, chờ đến khi hết thời gian retransmission timeout (RTO), rồi gửi lại SYN. Nếu hết số lần thử hoặc vượt thời hạn kết nối, `connect()` có thể thất bại.

### SYN-ACK bị mất

Nếu server nhận SYN và gửi SYN-ACK nhưng segment này bị mất, client không nhận được phản hồi và tiếp tục ở `SYN-SENT`. Server ở `SYN-RECEIVED` có thể truyền lại SYN-ACK sau timeout. Khi client nhận được SYN-ACK, nó gửi ACK cuối và quá trình có thể hoàn tất.

### ACK cuối bị mất

Client đã gửi ACK cuối và có thể đã vào `ESTABLISHED`, nhưng server chưa nhận ACK nên vẫn ở `SYN-RECEIVED`. Server có thể truyền lại SYN-ACK. Client nhận SYN-ACK lặp sẽ gửi lại ACK, giúp server hoàn tất trạng thái.

### Bảng tình huống

| Segment bị mất | Trạng thái thường thấy | Cơ chế phục hồi |
|---|---|---|
| SYN | Client ở `SYN-SENT`; server chưa thấy yêu cầu | Client retransmit SYN |
| SYN-ACK | Client chưa nhận phản hồi; server chờ ACK | Server retransmit SYN-ACK; client gửi ACK khi nhận được |
| ACK cuối | Client có thể `ESTABLISHED`; server vẫn `SYN-RECEIVED` | Server retransmit SYN-ACK; client gửi lại ACK |

TCP không retransmit theo một khoảng thời gian cố định duy nhất trong mọi trường hợp. RTO được điều chỉnh theo quan sát RTT và thuật toán của hệ thống; retransmission thường dùng backoff để tránh tạo thêm tải khi mạng đang có vấn đề.

## 9. SYN backlog, accept queue và SYN flood

Server phải giữ trạng thái cho các yêu cầu kết nối đang được thiết lập. Ở mức khái niệm, cần phân biệt:

- **Hàng đợi yêu cầu đang bắt tay:** giữ các kết nối đã nhận SYN nhưng chưa hoàn tất handshake.
- **Hàng đợi kết nối đã hoàn tất:** giữ các kết nối đã thiết lập để ứng dụng lấy qua `accept()`.

Tên gọi và chi tiết hàng đợi phụ thuộc hệ điều hành. Trên Linux, các khái niệm thường được liên hệ với SYN backlog và accept queue; cách giới hạn và xử lý chịu ảnh hưởng của `listen()` backlog, cấu hình kernel và runtime.

### SYN flood

Trong tấn công **SYN flood**, kẻ tấn công gửi nhiều SYN nhưng không hoàn tất ACK cuối. Server phải giữ trạng thái cho nhiều yêu cầu `SYN-RECEIVED`, làm cạn tài nguyên hoặc hàng đợi và khiến client hợp lệ khó thiết lập kết nối.

Một số biện pháp phòng vệ:

- **SYN cookies:** server tạo thông tin xác thực trong giá trị sequence number của SYN-ACK, giảm nhu cầu lưu trạng thái cho từng SYN trước khi nhận ACK cuối hợp lệ.
- Điều chỉnh backlog và giới hạn tài nguyên phù hợp với tải dự kiến.
- Lọc, rate-limit hoặc hấp thụ lưu lượng bất thường ở firewall/load balancer.
- Giám sát số kết nối `SYN-RECV`, tốc độ SYN đến và tỷ lệ handshake hoàn tất.
- Dùng hạ tầng chống DDoS khi dịch vụ công khai cần khả năng hấp thụ lưu lượng lớn.

SYN cookies có đánh đổi và hành vi cụ thể tùy kernel. Chúng có thể hạn chế một số thông tin tùy chọn hoặc trạng thái được lưu trong quá trình bắt tay; triển khai hiện đại có thể hỗ trợ nhiều tùy chọn hơn so với thiết kế ban đầu. Đây là cơ chế giảm áp lực trạng thái, không thay thế toàn bộ biện pháp chống DDoS.

## 10. Simultaneous open

Trong mô hình client-server thường gặp, một bên ở `LISTEN` và bên kia chủ động gửi SYN. TCP cũng cho phép **simultaneous open**: cả hai đầu chủ động gửi SYN gần như đồng thời thay vì một đầu chờ trong `LISTEN`.

Khi một đầu đang ở `SYN-SENT` nhận được SYN từ peer, nó có thể gửi SYN-ACK và chuyển sang `SYN-RECEIVED`. Hai đầu sau đó trao đổi ACK để hoàn tất. Trường hợp này ít phổ biến trong ứng dụng web thông thường nhưng cho thấy TCP handshake là máy trạng thái hai đầu, không chỉ là kịch bản client gọi server.

## 11. TCP handshake và các lớp giao thức khác

TCP handshake chỉ thiết lập kết nối tầng vận chuyển. Nó không tự xác thực người dùng, không mã hóa dữ liệu ứng dụng và không thương lượng đầy đủ giao thức ứng dụng.

Ví dụ khi truy cập HTTPS:

1. DNS có thể phân giải tên miền thành địa chỉ IP.
2. TCP thực hiện bắt tay ba bước để thiết lập kết nối đến cổng dịch vụ.
3. TLS thực hiện handshake riêng để thương lượng phiên bản, thuật toán mã hóa và xác thực chứng chỉ theo cấu hình.
4. Sau đó HTTP trao đổi yêu cầu và phản hồi trên kênh TLS/TCP.

Trong HTTP/3, QUIC dùng UDP làm lớp vận chuyển bên dưới và thực hiện cơ chế thiết lập, mã hóa, stream và kiểm soát tắc nghẽn riêng. Vì vậy, không phải mọi kết nối web đều dùng TCP handshake.

## 12. Ví dụ sử dụng socket TCP

API socket che giấu chi tiết segment và trạng thái giao thức. Khi ứng dụng gọi `connect()`, kernel thực hiện quá trình TCP handshake. Ở server, `listen()` đưa socket vào trạng thái chờ, còn `accept()` nhận một kết nối đã hoàn tất.

Ví dụ server bằng Python:

```python
import socket

HOST = "0.0.0.0"
PORT = 8080

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((HOST, PORT))
    listener.listen(128)
    print(f"Listening on {HOST}:{PORT}")

    conn, peer = listener.accept()
    with conn:
        print("Accepted:", peer)
        data = conn.recv(1024)
        if data:
            conn.sendall(b"ACK: " + data)
```

Ví dụ client:

```python
import socket

SERVER = ("127.0.0.1", 8080)

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(SERVER)
    client.sendall(b"Hello TCP")
    reply = client.recv(1024)
    print(reply.decode("utf-8", errors="replace"))
```

`SOCK_STREAM` chọn socket luồng. `connect()` thực hiện active open và thường chỉ trả về khi handshake hoàn tất hoặc kết nối thất bại. `accept()` thường chờ một kết nối hoàn tất được đưa vào hàng đợi. Một lần `recv()` có thể trả về ít byte hơn dữ liệu đã gửi; ví dụ này dùng thông điệp nhỏ để minh họa, còn giao thức thực tế cần định nghĩa framing và vòng lặp đọc/ghi.

## 13. Quan sát handshake bằng công cụ Linux

### Xem trạng thái socket

`ss` hiển thị socket và trạng thái TCP:

```bash
ss -ltn
ss -tan state syn-sent
ss -tan state syn-recv
ss -tan state established
```

- `ss -ltn`: liệt kê socket TCP đang lắng nghe.
- `SYN-SENT`: client đã gửi SYN và đang chờ phản hồi.
- `SYN-RECV`: server đã nhận SYN và đang chờ ACK cuối.
- `ESTABLISHED`: kết nối đã thiết lập.

Tùy quyền và namespace mạng, kết quả có thể chỉ hiển thị socket trong phạm vi người dùng có thể quan sát. Container có network namespace riêng nên cần chạy công cụ trong đúng namespace hoặc dùng quyền phù hợp.

### Bắt gói handshake

`tcpdump` có thể quan sát các segment SYN và ACK:

```bash
sudo tcpdump -nn -i any 'tcp port 8080'
```

Trong output, có thể thấy cờ `[S]` cho SYN, `[S.]` cho SYN-ACK và `[.]` cho ACK. Các con số như `seq`, `ack`, `win` và `options` giúp kiểm tra số thứ tự, xác nhận và tùy chọn được thương lượng. Thay `8080` bằng cổng dịch vụ đang điều tra; bộ lọc này giữ lại cả ba bước và các segment khác của kết nối đó.

Packet capture ở một điểm trên đường truyền có thể không nhìn thấy đủ ba segment do NAT, firewall, offload phần cứng hoặc vị trí capture. Khi chẩn đoán, nên so sánh capture ở client và server nếu có thể.

## 14. Chẩn đoán lỗi thiết lập kết nối

Quan sát trạng thái và segment cuối cùng xuất hiện giúp thu hẹp nguyên nhân:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Client không gửi SYN | Ứng dụng chưa gọi `connect()`, lỗi cấu hình socket hoặc DNS chưa phân giải |
| Client gửi SYN nhưng không thấy SYN-ACK | Server không lắng nghe, route/firewall/NAT chặn, server quá tải hoặc gói phản hồi bị mất |
| Server nhận SYN nhưng không gửi SYN-ACK | Chính sách firewall, backlog/tài nguyên, kernel hoặc cấu hình dịch vụ |
| Client nhận SYN-ACK nhưng server không thấy ACK cuối | ACK bị mất, đường về bị chặn, NAT/firewall hoặc client đóng kết nối |
| Handshake hoàn tất nhưng ứng dụng không phản hồi | Vấn đề có thể nằm ở accept loop, xử lý ứng dụng, TLS hoặc giao thức tầng trên |
| Nhiều kết nối ở `SYN-RECV` | Có thể là tải kết nối cao, mất ACK hoặc dấu hiệu SYN flood; cần đối chiếu nguồn và tỷ lệ hoàn tất |

Không nên kết luận firewall là nguyên nhân chỉ từ việc client timeout. Hãy kiểm tra DNS, route, cổng đích, listener, packet capture hai phía và log server.

### Phân biệt handshake chậm với ứng dụng chậm

Thời gian `connect()` bao gồm thời gian thiết lập TCP và các độ trễ liên quan trên đường truyền. Sau khi `connect()` thành công, ứng dụng còn có thể cần TLS handshake, xác thực, truy vấn cơ sở dữ liệu hoặc xử lý nghiệp vụ. Nếu chỉ đo thời gian từ lúc bắt đầu request đến khi nhận response, không thể biết độ trễ nằm ở bước TCP hay ở tầng ứng dụng.

Nên ghi riêng thời gian DNS, TCP connect, TLS handshake và thời gian chờ phản hồi đầu tiên khi cần tìm bottleneck.

## 15. Những nhầm lẫn thường gặp

**Cho rằng SYN-ACK nghĩa là kết nối đã hoàn tất ở cả hai đầu.** Sau SYN-ACK, server vẫn chờ ACK cuối và thường ở `SYN-RECEIVED`.

**Cho rằng ACK xác nhận một gói tin thay vì một vị trí trong luồng byte.** Acknowledgment Number cho biết số thứ tự tiếp theo mà bên nhận mong đợi; nó xác nhận một dải số thứ tự liên tục.

**Quên rằng SYN tiêu thụ một số thứ tự.** Nếu SYN có `Seq=x`, ACK tương ứng là `x+1` dù SYN không mang byte dữ liệu ứng dụng.

**Cho rằng TCP handshake xác thực ứng dụng hoặc mã hóa dữ liệu.** Handshake chỉ thiết lập TCP state; TLS hoặc giao thức tầng ứng dụng đảm nhiệm xác thực và mã hóa nếu cần.

**Cho rằng `listen()` đã tạo một kết nối với client.** `listen()` đặt socket vào trạng thái chờ; mỗi kết nối cụ thể chỉ được tạo sau handshake.

**Cho rằng `accept()` thực hiện handshake.** Kernel xử lý handshake; `accept()` lấy một kết nối đã hoàn tất từ hàng đợi.

**Cho rằng mọi kết nối TCP đều đi qua đúng kịch bản client-server.** TCP còn có simultaneous open và các tình huống xử lý đặc biệt khác.

**Cho rằng TCP handshake luôn mất đúng một RTT.** Trong điều kiện không mất gói, quá trình thường cần một vòng trao đổi khứ hồi trước khi kết nối được thiết lập ở client; retransmission, đường truyền và xử lý kernel có thể làm thời gian dài hơn.

## 16. Quy trình đọc một TCP handshake

Khi xem packet capture hoặc điều tra kết nối, hãy lần theo các bước:

1. **Xác định four-tuple:** địa chỉ IP và cổng của hai đầu để phân biệt kết nối.
2. **Tìm SYN đầu tiên:** ghi lại ISN, cờ và các TCP options client quảng bá.
3. **Tìm SYN-ACK:** kiểm tra ACK có bằng ISN client cộng một hay không; ghi ISN và options phía server.
4. **Tìm ACK cuối:** kiểm tra ACK có xác nhận ISN server cộng một hay không.
5. **Đối chiếu trạng thái:** client/server có chuyển sang `ESTABLISHED` hay còn ở `SYN-SENT`/`SYN-RECEIVED`?
6. **Kiểm tra retransmission:** segment nào bị gửi lại, khoảng thời gian giữa các lần và có nhận được phản hồi không?
7. **Đánh giá hàng đợi server:** nếu nhiều `SYN-RECV`, kiểm tra backlog, tài nguyên và dấu hiệu SYN flood.
8. **Tách các tầng:** xác định TCP đã hoàn tất chưa trước khi điều tra TLS hoặc ứng dụng.

Một handshake bình thường chỉ là bước đầu của phiên giao tiếp. Sau khi kết nối được thiết lập, TCP còn tiếp tục quản lý sequence number, ACK, cửa sổ nhận, congestion control, retransmission và quá trình đóng kết nối trong suốt vòng đời luồng dữ liệu.

## Ghi nhớ

TCP thiết lập kết nối bằng bắt tay ba bước: client gửi SYN với ISN của mình; server trả SYN-ACK để xác nhận ISN client và quảng bá ISN server; client gửi ACK cuối để xác nhận ISN server. SYN tiêu thụ một vị trí trong không gian sequence number, vì vậy ACK thường bằng ISN cộng một. Client đi qua `SYN-SENT`, server đi qua `SYN-RECEIVED`, rồi cả hai vào `ESTABLISHED`. Handshake còn là nơi thương lượng các TCP options như MSS, window scale, SACK và timestamp. Mất SYN, SYN-ACK hoặc ACK cuối có thể kích hoạt retransmission; server có thể dùng SYN cookies và các biện pháp quản lý backlog để giảm tác động SYN flood. TCP handshake chỉ thiết lập trạng thái tầng vận chuyển; TLS và ứng dụng thực hiện các bước riêng sau đó.
