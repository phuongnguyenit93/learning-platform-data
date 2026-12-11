# SYN-SENT và SYN-RECEIVED

Khi TCP bắt đầu một kết nối, hai đầu chưa lập tức ở trạng thái `ESTABLISHED`. Mỗi đầu đi qua các trạng thái trung gian để gửi SYN, xác nhận số thứ tự ban đầu và chờ phản hồi. Hai trạng thái quan trọng trong giai đoạn này là **`SYN-SENT`** và **`SYN-RECEIVED`**.

`SYN-SENT` thường xuất hiện ở máy chủ động mở kết nối sau khi gửi SYN và đang chờ phản hồi. `SYN-RECEIVED` thường xuất hiện ở máy nhận SYN, đã gửi SYN-ACK và đang chờ ACK cuối. Hiểu trạng thái nào xuất hiện ở đầu nào giúp đọc kết quả `ss`, `Get-NetTCPConnection` và bản capture Wireshark để xác định kết nối đang dừng ở bước nào.

## 1. Vị trí của hai trạng thái trong bắt tay TCP

TCP dùng bắt tay ba bước để hai đầu xác nhận khả năng trao đổi dữ liệu và đồng bộ số thứ tự ban đầu (*Initial Sequence Number*, ISN). Giả sử máy khách chọn ISN là `x`, máy chủ chọn ISN là `y`:

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN, Seq = x
    Note over C: SYN-SENT
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    Note over S: SYN-RECEIVED
    C->>S: ACK, Seq = x + 1, Ack = y + 1
    Note over C,S: ESTABLISHED
```

Ba bước có ý nghĩa:

1. Máy khách gửi `SYN` với `Sequence Number = x`. Sau khi gửi SYN, máy khách chuyển sang `SYN-SENT`.
2. Máy chủ nhận SYN, phản hồi bằng `SYN-ACK` với `Sequence Number = y` và `Acknowledgment Number = x + 1`. Máy chủ chuyển sang `SYN-RECEIVED` để chờ ACK cuối.
3. Máy khách nhận SYN-ACK hợp lệ và gửi ACK với `Acknowledgment Number = y + 1`. Khi máy chủ nhận ACK hợp lệ, kết nối hoàn tất bắt tay và đi vào `ESTABLISHED`.

SYN tiêu thụ một vị trí trong không gian số thứ tự, dù segment SYN không chứa byte dữ liệu ứng dụng. Vì vậy, ACK xác nhận SYN dùng ISN cộng một. Sau khi kết nối được thiết lập, TCP tiếp tục đánh số theo byte trong luồng dữ liệu.

## 2. `SYN-SENT`: đã gửi SYN và đang chờ phản hồi

Một TCP endpoint thường vào `SYN-SENT` khi ứng dụng thực hiện **active open**, chẳng hạn gọi `connect()` đến địa chỉ IP và cổng của máy chủ. TCP tạo trạng thái kết nối, chọn cổng nguồn nếu ứng dụng chưa chỉ định, chọn ISN và gửi SYN.

Trong `SYN-SENT`, TCP đang chờ một phản hồi phù hợp để hoàn tất bước đồng bộ. Các phản hồi thường gặp gồm:

- **SYN-ACK hợp lệ:** xác nhận SYN của máy khách và cung cấp ISN của máy chủ. Máy khách gửi ACK cuối và chuyển sang `ESTABLISHED`.
- **RST hợp lệ:** từ chối hoặc hủy yêu cầu kết nối. Ứng dụng thường nhận lỗi kết nối bị từ chối hoặc lỗi tương ứng.
- **Không có phản hồi:** TCP chờ retransmission timeout (RTO), sau đó có thể truyền lại SYN theo chính sách của hệ điều hành. Nếu hết số lần thử hoặc thời gian cho phép, thao tác kết nối thất bại.

```mermaid
stateDiagram-v2
    [*] --> SYN_SENT: Active open / gửi SYN
    SYN_SENT --> ESTABLISHED: Nhận SYN-ACK / gửi ACK
    SYN_SENT --> CLOSED: Nhận RST hợp lệ hoặc hết thời gian thử
    SYN_SENT --> SYN_SENT: Timeout / truyền lại SYN
    SYN_SENT --> SYN_RECEIVED: Nhận SYN đồng thời
```

Trạng thái `SYN-SENT` cho biết máy cục bộ đã bắt đầu một yêu cầu kết nối và chưa hoàn tất bắt tay. Nó **không chứng minh** SYN đã đến được máy chủ. Gói có thể bị mất ở chiều đi, bị firewall loại bỏ, hoặc máy chủ có thể chưa phản hồi vì một nguyên nhân khác.

### Ví dụ với `connect()`

Với socket kiểu POSIX, lời gọi `connect()` trên socket blocking thường chờ đến khi kết nối thành công hoặc thất bại. Với socket non-blocking, lời gọi có thể trả về `EINPROGRESS` trong khi TCP tiếp tục bắt tay ở nền. Ứng dụng cần đợi socket sẵn sàng ghi rồi kiểm tra `SO_ERROR` để biết kết quả cuối cùng; việc socket báo writable tự nó chưa đủ để khẳng định kết nối thành công.

Ví dụ lệnh kiểm tra trạng thái ở Linux:

```bash
# Liệt kê các kết nối TCP đang ở SYN-SENT
ss -tn state syn-sent

# Hiển thị thêm tiến trình và thông tin TCP nếu có quyền
ss -tnp
```

Nếu một máy khách có nhiều kết nối ở `SYN-SENT`, hãy đối chiếu địa chỉ/cổng đích, thời gian tồn tại và kết quả bắt gói. Một số kết nối ngắn có thể rời trạng thái này trước khi kịp chạy lệnh kiểm tra.

## 3. `SYN-RECEIVED`: đã nhận SYN và đang chờ ACK cuối

Một máy chủ thường vào `SYN-RECEIVED` khi ứng dụng đã gọi `listen()` và TCP nhận được SYN cho một cổng đang lắng nghe. TCP ghi nhận thông tin của yêu cầu, chọn ISN phía máy chủ, gửi SYN-ACK và chờ ACK cuối từ máy khách.

Khi ACK cuối xác nhận đúng số thứ tự mà máy chủ mong đợi, TCP chuyển kết nối sang `ESTABLISHED`. Nếu ACK chưa đến, máy chủ có thể giữ trạng thái `SYN-RECEIVED` và truyền lại SYN-ACK theo timer. Nếu yêu cầu bị hủy, hết thời gian chờ hoặc nhận segment đặt lại hợp lệ, trạng thái chờ có thể được giải phóng.

```mermaid
stateDiagram-v2
    [*] --> LISTEN: Passive open / listen()
    LISTEN --> SYN_RECEIVED: Nhận SYN / gửi SYN-ACK
    SYN_RECEIVED --> ESTABLISHED: Nhận ACK cuối hợp lệ
    SYN_RECEIVED --> SYN_RECEIVED: Timeout hoặc SYN lặp / gửi lại SYN-ACK
    SYN_RECEIVED --> CLOSED: RST hợp lệ hoặc hết thời gian chờ
```

Một điểm dễ nhầm: socket lắng nghe của máy chủ thường vẫn ở `LISTEN` để tiếp nhận các kết nối mới. Yêu cầu kết nối đang bắt tay có trạng thái riêng là `SYN-RECEIVED`. Khi hoàn tất, kết nối con có thể được đưa vào hàng đợi để ứng dụng nhận bằng `accept()`; listener tiếp tục lắng nghe.

### Vai trò của `listen()` và `accept()`

- `socket()` tạo socket.
- `bind()` gắn socket với địa chỉ và cổng cục bộ.
- `listen()` đánh dấu socket TCP là socket chờ kết nối.
- Khi SYN đến, TCP xử lý bắt tay và duy trì trạng thái cho yêu cầu đang chờ.
- Sau khi bắt tay hoàn tất, kết nối sẵn sàng được ứng dụng lấy ra bằng `accept()`.

Trong các triển khai phổ biến, ứng dụng không cần gọi `accept()` để TCP mới bắt đầu phản hồi SYN. TCP có thể xử lý bắt tay ở kernel trước khi ứng dụng nhận socket kết nối đã thiết lập. Vì vậy, `SYN-RECEIVED` không có nghĩa ứng dụng đã gọi hoặc đang chờ bên trong `accept()` theo cách đồng bộ.

## 4. Phân biệt trạng thái ở máy khách và máy chủ

Trong một lần kết nối chủ động thông thường, hai đầu thường có trạng thái như sau:

| Thời điểm | Máy khách | Máy chủ |
|---|---|---|
| Trước kết nối | `CLOSED` | `LISTEN` |
| Máy khách gửi SYN | `SYN-SENT` | `LISTEN` nếu SYN chưa đến |
| Máy chủ nhận SYN và gửi SYN-ACK | `SYN-SENT` cho đến khi nhận SYN-ACK | `SYN-RECEIVED` |
| Máy khách gửi ACK cuối | Thường chuyển `ESTABLISHED` | Có thể vẫn `SYN-RECEIVED` cho đến khi ACK đến |
| Máy chủ nhận ACK cuối | `ESTABLISHED` | `ESTABLISHED` |

Hai đầu không nhất thiết chuyển trạng thái cùng một thời điểm. Ví dụ, máy khách có thể đã gửi ACK cuối và chuyển sang `ESTABLISHED`, nhưng ACK bị mất trên đường đến máy chủ. Khi đó máy chủ vẫn ở `SYN-RECEIVED` và có thể truyền lại SYN-ACK.

## 5. Truyền lại khi bắt tay chưa hoàn tất

SYN hoặc SYN-ACK có thể bị mất trên đường truyền. TCP dùng bộ định thời để thử lại, đồng thời áp dụng exponential backoff để tránh gửi liên tục khi mạng không phản hồi.

### SYN bị mất

Nếu SYN bị mất, máy chủ không thấy yêu cầu và vẫn ở `LISTEN`. Máy khách ở `SYN-SENT`, chờ phản hồi rồi gửi lại SYN khi hết RTO. Nếu một lần thử sau đến máy chủ, quá trình bắt tay có thể tiếp tục.

### SYN-ACK bị mất

Nếu SYN đến máy chủ nhưng SYN-ACK bị mất, máy chủ ở `SYN-RECEIVED`, còn máy khách vẫn ở `SYN-SENT`. Máy chủ có thể truyền lại SYN-ACK khi ACK cuối không đến. Máy khách cũng có thể truyền lại SYN; máy chủ nhận SYN trùng lặp của yêu cầu đang chờ có thể gửi lại SYN-ACK.

### ACK cuối bị mất

Nếu máy khách gửi ACK cuối nhưng ACK bị mất, máy khách thường đã ở `ESTABLISHED` còn máy chủ vẫn ở `SYN-RECEIVED`. Máy chủ truyền lại SYN-ACK; máy khách nhận ra SYN-ACK trùng lặp và gửi lại ACK. Khi ACK đến, máy chủ chuyển sang `ESTABLISHED`.

| Sự cố | Trạng thái thường thấy ở máy khách | Trạng thái thường thấy ở máy chủ |
|---|---|---|
| SYN mất | `SYN-SENT` | `LISTEN` |
| SYN-ACK mất | `SYN-SENT` | `SYN-RECEIVED` |
| ACK cuối mất | `ESTABLISHED` sau khi gửi ACK | `SYN-RECEIVED` |

Các trạng thái trong bảng là tình huống điển hình. Thời điểm bắt gói, retransmission đến muộn, RST, NAT và chính sách firewall có thể làm kết quả quan sát khác đi.

## 6. Simultaneous open: hai đầu cùng gửi SYN

Không phải lúc nào một đầu cũng là máy khách chủ động và đầu kia là máy chủ thụ động. Trong trường hợp **simultaneous open**, hai TCP endpoint cùng thực hiện active open và gửi SYN đến nhau gần như đồng thời.

Khi một endpoint đang ở `SYN-SENT` nhận được SYN phù hợp từ đầu kia, nó có thể gửi SYN-ACK và chuyển sang `SYN-RECEIVED`. Sau khi nhận SYN-ACK và hoàn tất trao đổi ACK, cả hai đầu chuyển sang `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant A as Endpoint A
    participant B as Endpoint B
    A->>B: SYN, Seq = x
    B->>A: SYN, Seq = y
    Note over A,B: Cả hai đã nhận SYN khi đang SYN-SENT
    A->>B: SYN-ACK, Seq = x, Ack = y + 1
    B->>A: SYN-ACK, Seq = y, Ack = x + 1
    A->>B: ACK, Ack = y + 1
    B->>A: ACK, Ack = x + 1
    Note over A,B: ESTABLISHED
```

Simultaneous open ít gặp trong ứng dụng client-server thông thường, nhưng nó cho thấy `SYN-SENT` không chỉ có thể chuyển sang `ESTABLISHED` sau khi nhận SYN-ACK; nó còn có thể nhận SYN và tiến sang `SYN-RECEIVED`.

## 7. Đọc trạng thái bằng công cụ hệ thống

### Linux

```bash
# Kết nối đang chờ SYN-ACK
ss -tn state syn-sent

# Kết nối đã nhận SYN và đang chờ ACK cuối
ss -tn state syn-recv

# Xem listener và tiến trình sở hữu socket
ss -ltnp

# Xem thông tin TCP mở rộng của socket
ss -ti
```

`ss` hiển thị trạng thái tại thời điểm truy vấn. Trên máy chủ có nhiều kết nối đến, `SYN-RECV` có thể xuất hiện trong thời gian ngắn như một phần bình thường của lưu lượng. Chỉ khi số lượng tăng cao, tồn tại lâu hoặc đi kèm lỗi kết nối mới nên xem đó là dấu hiệu cần điều tra.

### Windows

```powershell
# Máy đang chờ phản hồi SYN
Get-NetTCPConnection -State SynSent

# Máy đã nhận SYN và đang chờ ACK cuối
Get-NetTCPConnection -State SynReceived

# Các socket đang lắng nghe
Get-NetTCPConnection -State Listen
```

Để tìm tiến trình sở hữu kết nối, xem trường `OwningProcess` trong kết quả rồi tra PID bằng `Get-Process -Id <PID>`. Có thể cần quyền phù hợp để xem đầy đủ thông tin socket của tiến trình khác.

## 8. Phân tích bắt tay trong Wireshark

Các bộ lọc hiển thị sau giúp tìm từng bước của bắt tay:

```text
# SYN không có ACK: yêu cầu mở kết nối
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK: phản hồi cho SYN
tcp.flags.syn == 1 && tcp.flags.ack == 1

# ACK không kèm SYN: thường là bước xác nhận cuối
tcp.flags.ack == 1 && tcp.flags.syn == 0

# SYN hoặc SYN-ACK bị Wireshark nhận diện là truyền lại
tcp.analysis.retransmission

# RST: kết nối bị đặt lại
tcp.flags.reset == 1
```

Khi phân tích một kết nối, hãy đối chiếu:

- Địa chỉ IP và cổng nguồn/đích để chắc chắn các packet thuộc cùng kết nối.
- `Sequence Number` và `Acknowledgment Number` để xác định SYN nào đang được xác nhận.
- Cờ SYN, ACK và RST để nhận biết bước bắt tay hoặc phản hồi từ chối.
- Timestamp để xem khoảng chờ giữa các lần retransmission.
- Packet ở cả hai chiều nếu có thể, vì một bản capture tại máy khách không cho biết chắc máy chủ đã nhận SYN hay chưa.

Một chuỗi SYN lặp lại mà không có SYN-ACK ở máy khách có thể do SYN mất, SYN-ACK mất, firewall loại bỏ gói hoặc máy chủ không phản hồi. Capture tại máy chủ giúp phân biệt: nếu máy chủ không thấy SYN thì điều tra chiều đi; nếu máy chủ phát SYN-ACK nhưng máy khách không thấy thì điều tra chiều về.

## 9. Phân biệt lỗi mạng và dịch vụ không lắng nghe

Hai trạng thái này thường được dùng để khoanh vùng vấn đề, nhưng không tự chỉ ra nguyên nhân duy nhất:

| Quan sát | Diễn giải có thể có | Kiểm tra tiếp theo |
|---|---|---|
| Máy khách ở `SYN-SENT`, chỉ thấy SYN truyền lại | Chưa nhận được phản hồi; SYN hoặc SYN-ACK có thể bị mất hay bị lọc | Bắt gói ở máy chủ và kiểm tra firewall, định tuyến hai chiều |
| Máy khách nhận RST sau SYN | Cổng có thể không có listener hoặc hệ thống chủ động từ chối | Kiểm tra listener, địa chỉ bind và chính sách firewall |
| Máy chủ có nhiều `SYN-RECV` | Có nhiều bắt tay chưa hoàn tất; có thể là tải kết nối bình thường hoặc backlog chịu áp lực | Kiểm tra tốc độ SYN, ACK cuối, tài nguyên máy chủ và thống kê TCP |
| Máy chủ thấy SYN nhưng không phát SYN-ACK | Có thể do chính sách lọc, tài nguyên hoặc trạng thái listener | Kiểm tra socket listen, firewall cục bộ, backlog và log hệ thống |
| Máy chủ phát SYN-ACK nhưng không nhận ACK cuối | ACK có thể bị mất hoặc bị lọc trên đường về | So sánh capture hai phía và kiểm tra NAT/ACL/firewall |

Một máy chủ ở `SYN-RECEIVED` chưa có nghĩa ứng dụng đã chấp nhận kết nối bằng `accept()`. TCP có thể đang hoàn tất bắt tay trong kernel. Nếu backlog chịu áp lực, hệ điều hành có thể giới hạn hoặc xử lý khác các yêu cầu mới; một số hệ thống còn hỗ trợ SYN cookies để giảm lượng trạng thái phải giữ cho các yêu cầu chưa hoàn tất.

## 10. Tình huống chẩn đoán

Một máy khách không thể kết nối đến dịch vụ TCP tại `198.51.100.20:443`. Lệnh kiểm tra trên máy khách cho thấy kết nối nằm ở `SYN-SENT`.

1. Bắt gói ở máy khách và xác nhận SYN được gửi đến đúng địa chỉ/cổng.
2. Bắt gói trên máy chủ. Nếu không thấy SYN, kiểm tra route, ACL, security group và firewall trên đường đi.
3. Nếu máy chủ thấy SYN nhưng không gửi SYN-ACK, kiểm tra listener trên đúng địa chỉ và cổng, chính sách lọc cục bộ và tình trạng tài nguyên.
4. Nếu máy chủ gửi SYN-ACK nhưng máy khách không nhận được, kiểm tra đường về, NAT và firewall trạng thái.
5. Nếu máy khách nhận RST, xác minh dịch vụ có thực sự lắng nghe trên đúng địa chỉ/cổng TCP hay không.

Ví dụ, `ss -ltnp` trên máy chủ cho thấy dịch vụ chỉ bind vào `127.0.0.1:443`, trong khi máy khách kết nối qua địa chỉ mạng `198.51.100.20`. Listener chỉ nhận trên loopback nên không phục vụ kết nối từ giao diện mạng. Đây là lỗi địa chỉ bind của dịch vụ, không phải bằng chứng TCP bắt tay hoặc mạng bị hỏng.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `SYN-SENT` nghĩa là máy chủ đã nhận SYN | Nó chỉ cho biết máy cục bộ đã gửi SYN và đang chờ phản hồi. |
| `SYN-RECEIVED` nghĩa là ứng dụng đã gọi `accept()` | Đây là trạng thái TCP trong quá trình bắt tay; kernel có thể xử lý trước khi ứng dụng lấy socket. |
| Listener rời `LISTEN` khi nhận một SYN | Socket lắng nghe thường tiếp tục ở `LISTEN`; yêu cầu kết nối có trạng thái riêng. |
| Nhận SYN-ACK là đã hoàn tất bắt tay ở cả hai đầu | Máy khách có thể gửi ACK cuối, nhưng máy chủ chỉ hoàn tất khi ACK đến hợp lệ. |
| Nhiều `SYN-RECV` luôn là tấn công | Chúng có thể là lưu lượng bình thường; cần xem số lượng, thời gian tồn tại và tải thực tế. |
| Không có SYN-ACK ở máy khách chứng minh máy chủ không phản hồi | SYN-ACK có thể đã rời máy chủ nhưng bị mất hoặc bị lọc trên đường về. |

## 12. Tự kiểm tra

1. **Ứng dụng gọi `connect()` và TCP gửi SYN.** Socket thường ở `SYN-SENT` trong khi chờ phản hồi.
2. **Máy chủ nhận SYN và gửi SYN-ACK.** Yêu cầu kết nối chuyển sang `SYN-RECEIVED` để chờ ACK cuối.
3. **Máy khách nhận SYN-ACK có `Seq = y`.** ACK cuối cần xác nhận byte tiếp theo bằng `Ack = y + 1`.
4. **Máy chủ ở `SYN-RECEIVED` lâu và liên tục gửi SYN-ACK.** Hãy kiểm tra ACK cuối có đến máy chủ không và đường phản hồi có bị lọc không.
5. **Hai endpoint cùng gửi SYN khi đang `SYN-SENT`.** Đây có thể là simultaneous open; mỗi bên có thể chuyển sang `SYN-RECEIVED` sau khi nhận SYN từ bên kia.
6. **Máy khách nhận RST thay vì SYN-ACK.** Kiểm tra listener và chính sách từ chối kết nối; đây khác với trường hợp im lặng mất gói.

Khi đọc trạng thái TCP, hãy xác định ai chủ động mở kết nối, segment cuối cùng mỗi đầu đã gửi hoặc nhận, và ACK đang xác nhận số thứ tự nào. `SYN-SENT` chỉ ra đầu đang chờ phản hồi cho SYN; `SYN-RECEIVED` chỉ ra đầu đã nhận SYN và đang chờ xác nhận cuối. Kết hợp trạng thái với capture ở hai phía sẽ giúp khoanh vùng chính xác hơn thay vì suy đoán từ một dấu hiệu đơn lẻ.
