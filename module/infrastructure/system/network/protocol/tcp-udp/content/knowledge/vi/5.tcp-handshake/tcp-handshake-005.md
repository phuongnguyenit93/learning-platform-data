# SYN bị mất, SYN-ACK bị mất và truyền lại khi bắt tay

TCP dùng bắt tay ba bước (*three-way handshake*) để hai đầu đồng bộ số thứ tự ban đầu và xác nhận rằng cả hai chiều truyền đều có thể trao đổi dữ liệu. Trên mạng thực tế, một trong các segment bắt tay có thể bị mất do hàng đợi đầy, đường truyền lỗi, firewall lọc gói hoặc thiết bị trung gian gặp sự cố. TCP phải truyền lại để tiếp tục thiết lập kết nối.

Hiểu cách xử lý khi **SYN**, **SYN-ACK** hoặc ACK cuối cùng bị mất giúp phân tích trạng thái `SYN-SENT`, `SYN-RECEIVED`, nhận biết retransmission trong Wireshark và khoanh vùng lỗi theo từng chiều mạng.

## 1. Ôn lại bắt tay ba bước

Giả sử máy khách chủ động mở kết nối đến máy chủ. Máy khách chọn số thứ tự ban đầu `x`; máy chủ chọn số thứ tự ban đầu `y`.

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

Ba bước có ý nghĩa như sau:

1. **SYN:** máy khách đề nghị mở kết nối và gửi Initial Sequence Number (ISN) `x`.
2. **SYN-ACK:** máy chủ xác nhận SYN của máy khách bằng `Ack = x + 1`, đồng thời gửi ISN của mình là `y`.
3. **ACK:** máy khách xác nhận SYN của máy chủ bằng `Ack = y + 1`. Khi máy chủ nhận được ACK hợp lệ, cả hai phía hoàn tất bắt tay.

SYN và FIN mỗi cờ tiêu thụ một vị trí trong không gian số thứ tự, ngay cả khi segment không mang byte dữ liệu ứng dụng. Vì vậy, ACK cho một SYN có số xác nhận bằng ISN cộng một. Các lần truyền lại SYN hoặc SYN-ACK trong cùng một lần bắt tay thường giữ nguyên số thứ tự ban đầu tương ứng.

Trạng thái TCP thường thấy trong quá trình này:

| Đầu kết nối | Sau khi gửi/nhận segment | Trạng thái |
|---|---|---|
| Máy khách | Gửi SYN và chờ phản hồi | `SYN-SENT` |
| Máy chủ | Nhận SYN, gửi SYN-ACK và chờ ACK cuối | `SYN-RECEIVED` |
| Máy khách | Nhận SYN-ACK, gửi ACK cuối | `ESTABLISHED` |
| Máy chủ | Nhận ACK cuối hợp lệ | `ESTABLISHED` |

Máy khách có thể chuyển sang `ESTABLISHED` sau khi gửi ACK cuối; máy chủ chỉ chuyển sang trạng thái đó khi nhận được ACK. Vì thế, trong một khoảng ngắn, hai đầu có thể quan sát trạng thái khác nhau.

## 2. Khi SYN đầu tiên bị mất

SYN đầu tiên là segment mở đầu do máy khách gửi. Nếu nó bị loại bỏ trên đường đi, máy chủ không biết có yêu cầu kết nối mới và không gửi SYN-ACK. Máy khách vẫn ở `SYN-SENT` vì chưa nhận được phản hồi.

TCP sử dụng bộ định thời truyền lại (*retransmission timer*). Nếu không nhận được phản hồi trước khi hết thời gian chờ, máy khách gửi lại SYN. Segment truyền lại thường dùng cùng ISN và cùng thông tin kết nối ban đầu.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant N as Mạng
    participant S as Máy chủ
    C->>N: SYN, Seq = x
    Note over N: SYN bị mất
    Note over C: Chờ trong SYN-SENT
    C->>N: SYN truyền lại, Seq = x
    N->>S: SYN, Seq = x
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    C->>S: ACK, Ack = y + 1
```

Nếu lần SYN truyền lại đến được máy chủ và máy chủ đang lắng nghe, máy chủ xử lý yêu cầu như một kết nối mới, gửi SYN-ACK và tiếp tục bắt tay. Nếu mọi lần thử đều không nhận được phản hồi, lần gọi kết nối ở ứng dụng cuối cùng sẽ thất bại theo chính sách timeout và giới hạn retry của hệ điều hành.

**Dấu hiệu ở máy khách:** có thể thấy nhiều SYN cùng bộ địa chỉ/cổng và cùng số thứ tự ban đầu, cách nhau bởi các khoảng chờ tăng dần. Không có SYN-ACK tương ứng trong bản capture tại máy khách.

Tuy nhiên, chỉ thấy SYN lặp lại ở máy khách chưa chứng minh SYN đầu tiên bị mất. Máy chủ có thể không nhận được SYN, máy chủ không có dịch vụ lắng nghe, SYN-ACK phản hồi có thể bị mất trên đường về, hoặc firewall có thể âm thầm loại bỏ một trong hai chiều. Cần kiểm tra cả hai phía để xác định điểm mất.

## 3. Khi SYN-ACK bị mất

Nếu SYN đến máy chủ nhưng SYN-ACK bị mất trên đường về, hai đầu ở trạng thái chờ khác nhau:

- Máy chủ đã nhận SYN và gửi SYN-ACK, nên đi vào `SYN-RECEIVED`.
- Máy khách chưa nhận SYN-ACK, nên vẫn ở `SYN-SENT`.

Máy chủ có bộ định thời truyền lại SYN-ACK nếu ACK cuối không đến. Máy khách cũng có thể truyền lại SYN vì nó vẫn chưa nhận được phản hồi cho lần mở kết nối. Khi máy chủ nhận một SYN trùng lặp thuộc yêu cầu đang chờ, TCP có thể gửi lại SYN-ACK tương ứng.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant N as Mạng
    participant S as Máy chủ
    C->>S: SYN, Seq = x
    S-->>N: SYN-ACK, Seq = y, Ack = x + 1
    Note over N: SYN-ACK bị mất
    Note over C: Vẫn ở SYN-SENT
    Note over S: SYN-RECEIVED, chờ ACK
    S-->>C: SYN-ACK truyền lại
    C->>S: ACK, Ack = y + 1
    Note over C,S: Kết nối được thiết lập
```

Nếu SYN-ACK truyền lại đến máy khách, máy khách xác nhận bằng ACK. Máy chủ nhận ACK và chuyển sang `ESTABLISHED`. Nếu máy khách truyền lại SYN trước khi nhận được SYN-ACK, máy chủ có thể phản hồi bằng cách truyền lại SYN-ACK; việc này giúp bắt tay tiếp tục dù một trong các segment phản hồi trước đó bị mất.

**Dấu hiệu trong capture:**

- Ở phía máy chủ có SYN đến và SYN-ACK đi ra, nhưng phía máy khách không thấy SYN-ACK tương ứng.
- Có thể thấy SYN-ACK được gửi lại theo timer hoặc sau khi máy chủ nhận SYN lặp lại.
- Máy khách có thể gửi lại SYN vì vẫn ở `SYN-SENT`.

Để xác định SYN-ACK mất trên đường về, cần so sánh capture ở máy chủ và máy khách. Nếu máy chủ không hề phát SYN-ACK, hãy kiểm tra dịch vụ lắng nghe, backlog, firewall cục bộ và trạng thái TCP thay vì kết luận segment phản hồi đã bị mất giữa mạng.

## 4. Khi ACK cuối cùng bị mất

Một trường hợp khác là máy khách đã nhận SYN-ACK và gửi ACK cuối, nhưng ACK đó bị mất trước khi đến máy chủ. Lúc này:

- Máy khách đã gửi ACK và thường chuyển sang `ESTABLISHED`.
- Máy chủ vẫn ở `SYN-RECEIVED` vì chưa nhận được ACK xác nhận SYN của mình.

Máy chủ sẽ truyền lại SYN-ACK khi hết thời gian chờ. Máy khách đã ở `ESTABLISHED` có thể nhận ra đây là SYN-ACK trùng lặp của lần bắt tay đang tồn tại và gửi lại ACK cuối. Khi ACK đến máy chủ, máy chủ chuyển sang `ESTABLISHED`.

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant N as Mạng
    participant S as Máy chủ
    C->>S: SYN, Seq = x
    S-->>C: SYN-ACK, Seq = y, Ack = x + 1
    C->>N: ACK, Seq = x + 1, Ack = y + 1
    Note over N: ACK cuối bị mất
    Note over C: ESTABLISHED
    Note over S: Vẫn SYN-RECEIVED
    S-->>C: SYN-ACK truyền lại
    C->>S: ACK truyền lại
    Note over C,S: Máy chủ nhận ACK và chuyển ESTABLISHED
```

Đây là lý do có thể thấy máy khách bắt đầu gửi dữ liệu trong khi phía máy chủ vẫn đang chờ hoàn tất bắt tay. TCP xử lý các segment lặp lại theo số thứ tự và trạng thái kết nối; ứng dụng không nên tự suy luận trạng thái ở đầu kia chỉ từ việc đã gửi ACK.

## 5. Bộ định thời và cơ chế backoff

TCP không truyền lại một segment theo nhịp cố định vô hạn. Bộ định thời retransmission dựa trên ước lượng thời gian khứ hồi (RTT) và quy tắc của giao thức. Khi timeout xảy ra, TCP thường tăng khoảng chờ cho lần thử tiếp theo bằng **exponential backoff** để tránh tiếp tục tạo tải lớn lên một đường truyền đang gặp sự cố.

Một cách hình dung đơn giản:

```text
Gửi SYN lần đầu
    |
    +-- Hết RTO --> Gửi lại SYN
                      |
                      +-- Hết RTO đã backoff --> Gửi lại SYN
                                                   |
                                                   +-- ...
```

Các điểm cần nhớ:

- RTO là thời gian chờ trước khi retransmission timeout kích hoạt; nó được tính từ ước lượng RTT và các quy tắc TCP.
- Sau timeout, khoảng chờ thường được nhân lên theo backoff, có giới hạn theo triển khai.
- Số lần thử và tổng thời gian chờ phụ thuộc hệ điều hành, cấu hình và loại kết nối.
- Không nên dựa vào một giá trị thời gian cố định để kết luận mọi hệ điều hành sẽ truyền lại SYN đúng cùng một lịch.

Truyền lại trong giai đoạn bắt tay chủ yếu dựa trên timeout hoặc việc nhận segment mở đầu trùng lặp. Cơ chế fast retransmit thường được nhắc đến trong phục hồi mất dữ liệu khi kết nối đã hoạt động, không nên nhầm với cách xử lý SYN mất trong bắt tay.

## 6. Phân biệt ba loại segment bị mất

| Segment bị mất | Máy khách thường ở trạng thái | Máy chủ thường ở trạng thái | Hành vi có thể quan sát |
|---|---|---|---|
| SYN | `SYN-SENT` | Chưa biết yêu cầu kết nối | Máy khách truyền lại SYN; máy chủ không có phản hồi nếu chưa nhận SYN |
| SYN-ACK | `SYN-SENT` | `SYN-RECEIVED` | Máy chủ truyền lại SYN-ACK; máy khách có thể truyền lại SYN |
| ACK cuối | `ESTABLISHED` sau khi gửi ACK | `SYN-RECEIVED` | Máy chủ truyền lại SYN-ACK; máy khách phản hồi ACK lần nữa |

Các trạng thái trong bảng mô tả trường hợp điển hình của một lần bắt tay chủ động. Capture có thể khác do retransmission đến chồng lấn, gói tin đến muộn, firewall hoặc thiết bị NAT thay đổi cách quan sát. Luôn xem chuỗi packet cùng sequence number, acknowledgment number, địa chỉ/cổng và timestamp.

## 7. Phân biệt mất gói với cổng đóng và firewall lọc

Không phải mọi kết nối không thành công đều do mất SYN hoặc SYN-ACK:

- **Không có tiến trình lắng nghe trên cổng TCP:** máy đích thường phản hồi bằng RST, tùy trạng thái và chính sách hệ thống. Máy khách thường nhận lỗi kết nối bị từ chối thay vì chờ timeout dài.
- **Firewall loại bỏ gói im lặng:** máy khách có thể chỉ thấy SYN truyền lại vì không nhận được phản hồi. Gói có thể bị chặn ở chiều đi hoặc chiều về.
- **Firewall từ chối chủ động:** thiết bị có thể gửi RST hoặc ICMP tùy chính sách, khiến ứng dụng nhận lỗi nhanh hơn.
- **Đường về lỗi:** SYN đến máy chủ và máy chủ phát SYN-ACK, nhưng gói phản hồi không đến máy khách. Capture một phía có thể khiến tình huống này trông giống SYN bị mất.
- **Máy chủ quá tải:** tài nguyên xử lý kết nối hoặc hàng đợi bắt tay có thể bị áp lực, làm phản hồi chậm hoặc bị loại bỏ.

Vì vậy, thông báo timeout chỉ cho biết ứng dụng không nhận được phản hồi mong đợi trong khoảng thời gian cho phép. Nó không tự chỉ ra segment nào bị mất hay thiết bị nào đã loại bỏ gói.

## 8. Backlog và SYN cookies

Khi máy chủ nhận SYN, nó cần lưu trạng thái kết nối đang chờ ACK cuối trong hàng đợi bắt tay (*SYN backlog* hoặc cấu trúc tương đương theo hệ điều hành). Nếu quá nhiều yêu cầu chưa hoàn tất cùng lúc, tài nguyên chờ có thể bị áp lực. Một dạng tấn công phổ biến là SYN flood, trong đó kẻ tấn công tạo nhiều SYN nhưng không hoàn tất bắt tay.

Một số hệ điều hành hỗ trợ **SYN cookies**. Thay vì cấp phát đầy đủ trạng thái cho từng yêu cầu ngay khi nhận SYN, máy chủ mã hóa thông tin cần thiết vào giá trị sequence number trong SYN-ACK. Khi ACK hợp lệ quay lại, máy chủ có thể xác minh cookie và tạo trạng thái kết nối. Cơ chế này giúp giảm áp lực từ các yêu cầu bắt tay không hoàn tất.

SYN cookies là biện pháp giảm tác động lên backlog, không thay thế mọi cơ chế bảo vệ mạng và không loại bỏ được mọi dạng tấn công hoặc quá tải. Việc sử dụng và hành vi cụ thể phụ thuộc hệ điều hành, cấu hình và các tùy chọn TCP được hỗ trợ.

## 9. Phân tích bằng Wireshark và công cụ hệ thống

### Bộ lọc Wireshark

Các bộ lọc sau giúp tìm các packet liên quan đến bắt tay và truyền lại:

```text
# Các SYN ban đầu hoặc SYN truyền lại
tcp.flags.syn == 1 && tcp.flags.ack == 0

# SYN-ACK
tcp.flags.syn == 1 && tcp.flags.ack == 1

# ACK không kèm SYN
tcp.flags.ack == 1 && tcp.flags.syn == 0

# Các packet Wireshark phân loại là retransmission
tcp.analysis.retransmission

# RST để tìm trường hợp cổng đóng hoặc kết nối bị đặt lại
tcp.flags.reset == 1
```

Sau khi lọc, chọn một packet và kiểm tra `Time`, `Source`, `Destination`, `Source Port`, `Destination Port`, `Sequence Number`, `Acknowledgment Number` và `Flags`. Có thể dùng **Follow TCP Stream** để xem chuỗi trao đổi trong cùng kết nối, nhưng cần trở lại packet list để so sánh các lần truyền lại và thời điểm xuất hiện.

### Quan sát trạng thái socket trên Linux

```bash
# Các kết nối đang ở SYN-SENT
ss -tn state syn-sent

# Các yêu cầu máy chủ đang chờ ACK cuối
ss -tn state syn-recv

# Xem listener TCP
ss -ltnp
```

`SYN-SENT` thường cho biết máy cục bộ đã gửi SYN và đang chờ phản hồi. `SYN-RECV` thường cho biết máy đã nhận SYN, gửi SYN-ACK và đang chờ bước xác nhận cuối. Đây là ảnh chụp trạng thái tại thời điểm chạy lệnh; một kết nối ngắn có thể biến mất trước khi kịp quan sát.

### Quan sát trên Windows

```powershell
# Các kết nối đang chờ phản hồi SYN
Get-NetTCPConnection -State SynSent

# Các kết nối đã nhận SYN và đang chờ ACK cuối
Get-NetTCPConnection -State SynReceived

# Các cổng TCP đang lắng nghe
Get-NetTCPConnection -State Listen
```

Nếu cần PID để xác định tiến trình, xem trường `OwningProcess` trong kết quả và tra bằng `Get-Process -Id <PID>`. Tên trạng thái và khả năng truy vấn phụ thuộc phiên bản Windows và quyền của tài khoản.

## 10. Quy trình khoanh vùng sự cố bắt tay

Khi máy khách báo timeout khi kết nối TCP, hãy thực hiện theo thứ tự:

1. **Ghi nhận bộ định danh kết nối:** IP và cổng nguồn, IP và cổng đích, giao thức, thời điểm thử kết nối.
2. **Bắt gói ở máy khách:** xác định máy khách gửi SYN hay không, có SYN-ACK, RST hoặc ICMP phản hồi hay không.
3. **Bắt gói ở máy chủ:** kiểm tra SYN có đến máy chủ không và máy chủ có phát SYN-ACK không.
4. **So sánh hai phía:** nếu máy chủ không thấy SYN, kiểm tra đường đi từ máy khách đến máy chủ; nếu máy chủ phát SYN-ACK nhưng máy khách không thấy, kiểm tra đường về.
5. **Kiểm tra trạng thái socket:** tìm `SYN-SENT`, `SYN-RECV` và listener để biết đầu nào đang chờ bước nào.
6. **Kiểm tra chính sách trung gian:** firewall, NAT, security group, ACL, load balancer và định tuyến bất đối xứng.
7. **Đối chiếu thời gian truyền lại:** so sánh timestamp của các SYN/SYN-ACK trùng lặp để nhận biết timeout và backoff.

Ví dụ: máy khách gửi SYN đến `198.51.100.20:443` nhiều lần. Capture tại máy chủ cho thấy SYN đến ngay sau mỗi lần thử và máy chủ phát SYN-ACK, nhưng capture tại máy khách không có SYN-ACK. Bằng chứng này hướng việc điều tra vào đường phản hồi hoặc bộ lọc giữa hai điểm. Nếu máy chủ không hề thấy SYN, cần tập trung vào chiều đi hoặc vị trí capture.

Không nên chỉ tăng timeout ở ứng dụng trước khi tìm hiểu nguyên nhân. Tăng timeout có thể làm ứng dụng chờ lâu hơn nhưng không sửa được firewall chặn gói, sai định tuyến hoặc máy chủ không lắng nghe.

## 11. Tự kiểm tra

1. **SYN đầu tiên bị mất.** Máy khách ở `SYN-SENT` và truyền lại SYN sau khi timeout; máy chủ chưa tạo trạng thái bắt tay cho yêu cầu đó.
2. **SYN đến máy chủ nhưng SYN-ACK bị mất.** Máy chủ ở `SYN-RECEIVED`; máy khách vẫn `SYN-SENT`. Máy chủ có thể truyền lại SYN-ACK và máy khách có thể truyền lại SYN.
3. **ACK cuối bị mất.** Máy khách thường đã `ESTABLISHED`, trong khi máy chủ vẫn `SYN-RECEIVED`. Máy chủ truyền lại SYN-ACK và máy khách có thể gửi lại ACK.
4. **Máy khách nhận RST ngay sau SYN.** Hãy kiểm tra cổng đích có listener hay không và chính sách firewall; đây không giống trường hợp im lặng mất gói.
5. **Máy chủ thấy SYN-ACK đi ra nhưng máy khách không thấy.** Kiểm tra đường về, NAT, ACL và firewall giữa hai điểm bắt gói.

Khi đọc một lần bắt tay TCP bị lỗi, hãy theo dõi cùng bộ địa chỉ/cổng và các số thứ tự qua từng packet. Xác định segment cuối cùng xuất hiện ở mỗi phía, trạng thái TCP đang chờ và thời điểm retransmission. Những bằng chứng này giúp phân biệt SYN mất, SYN-ACK mất, ACK cuối mất và trường hợp cổng hoặc chính sách mạng từ chối kết nối.
