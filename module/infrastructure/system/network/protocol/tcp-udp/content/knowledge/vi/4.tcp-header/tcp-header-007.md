# Window và ý nghĩa cửa sổ quảng bá

TCP không chỉ đánh số byte và xác nhận dữ liệu đã nhận. Trong mỗi segment, bên nhận còn có thể quảng bá lượng dữ liệu mà nó sẵn sàng tiếp nhận thêm. Thông tin này nằm trong trường **Window** của header TCP và là nền tảng của cơ chế điều khiển luồng (flow control).

Nếu ứng dụng nhận đọc dữ liệu chậm, bộ đệm nhận có thể gần đầy. Bằng cách quảng bá cửa sổ nhỏ hơn, bên nhận yêu cầu peer giảm lượng dữ liệu đang gửi. Khi ứng dụng đọc bớt dữ liệu và bộ đệm có chỗ trống, cửa sổ có thể tăng trở lại. Cơ chế này giúp bảo vệ bên nhận khỏi bị tràn bộ đệm.

Sau bài học, bạn có thể:

- Xác định trường Window trong TCP header và giải thích ý nghĩa của giá trị được quảng bá.
- Phân biệt receive window (`rwnd`) với congestion window (`cwnd`).
- Tính vị trí byte tiếp theo mà bên nhận cho phép gửi dựa trên ACK và cửa sổ quảng bá.
- Giải thích giới hạn 16 bit của trường Window và cách TCP Window Scale mở rộng giá trị.
- Nhận biết zero window, window update và cơ chế persist probe.
- Đọc thông tin cửa sổ trong Wireshark và dùng công cụ hệ điều hành để khoanh vùng vấn đề bên nhận đọc chậm.

## 1. Trường Window trong TCP header

Header TCP có trường Window dài 16 bit. Giá trị này được gửi trong segment theo chiều từ bên nhận dữ liệu đến bên gửi dữ liệu, cho biết số byte bổ sung mà bên nhận hiện có thể chấp nhận bắt đầu từ byte được xác định bởi ACK trong cùng segment.

Nói cách khác, trường Window là **cửa sổ nhận được quảng bá** (advertised receive window). Nó thường được gọi tắt là advertised window hoặc `rwnd` (receive window). Giá trị này thuộc về trạng thái nhận của phía phát segment đó; nó không phải thông số cho biết bộ đệm gửi của chính phía phát còn trống bao nhiêu.

Một phần header TCP được đơn giản hóa như sau:

```text
  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Sequence Number                             |
 +---------------------------------------------+
 | Acknowledgment Number                       |
 +----------------------+----------------------+
 | Data Offset | Flags | Window (16 bit)       |
 +----------------------+----------------------+
 | Checksum              | Urgent Pointer       |
 +---------------------------------------------+
 | Options (nếu có) và dữ liệu                  |
 +---------------------------------------------+
```

Trường Window có thể mang giá trị từ 0 đến 65.535 khi chưa áp dụng Window Scale. Vì vậy, nếu chỉ dùng trường 16 bit, cửa sổ nhận được quảng bá tối đa là 65.535 byte. Cơ chế Window Scale được thương lượng lúc bắt tay TCP để hỗ trợ cửa sổ lớn hơn.

## 2. ACK và cửa sổ quảng bá xác định vùng byte được phép gửi

TCP đánh số byte trong luồng. ACK cộng dồn cho biết byte tiếp theo mà bên nhận đang chờ. Cửa sổ quảng bá cho biết bên nhận có thể tiếp nhận thêm bao nhiêu byte kể từ vị trí đó.

Ví dụ, một segment từ bên nhận có:

- ACK = `10000`
- Window = `12000` byte

Điều này có nghĩa bên nhận đã nhận liên tục dữ liệu đến byte 9999 và đang chờ byte 10000. Nó quảng bá rằng có thể tiếp nhận vùng byte từ 10000 đến 21999, tức 12.000 byte. Ranh giới bên phải của cửa sổ là byte 22000, không nằm trong vùng hiện được quảng bá.

```text
Byte sequence:
  ... [đã nhận] | 10000 ------------------- 21999 | 22000 ...
                ^                             ^
              ACK=10000                  ACK + Window
                <------ 12000 byte ------>
```

Khi bên nhận xử lý dữ liệu và giải phóng bộ đệm, nó có thể quảng bá thêm không gian. Ví dụ, nếu ACK vẫn là 10000 nhưng Window tăng từ 12000 lên 18000, ranh giới bên phải dịch từ 22000 sang 28000. Bên gửi có thể đưa thêm byte vào mạng trong phạm vi cửa sổ được phép, nếu các giới hạn khác cũng cho phép.

Khi ACK tiến lên, cửa sổ cũng dịch chuyển theo. Ví dụ ACK tăng lên 16000 và Window là 12000 thì vùng được quảng bá trở thành 16000–27999. Cửa sổ TCP vì thế thường được hình dung như một khoảng byte có thể trượt dọc theo không gian số thứ tự.

## 3. Receive window và congestion window khác nhau thế nào?

Hai giới hạn thường cùng ảnh hưởng đến lượng dữ liệu TCP chưa được xác nhận mà bên gửi được phép giữ trên đường truyền:

**Receive window (`rwnd`)** do bên nhận quảng bá. Nó bảo vệ bộ đệm nhận và phản ánh khả năng tiếp nhận dữ liệu của peer.

**Congestion window (`cwnd`)** được bên gửi duy trì dựa trên thuật toán điều khiển tắc nghẽn. Nó giới hạn lượng dữ liệu đang lưu thông trên mạng để tránh làm đường truyền quá tải.

Trong mô hình đơn giản, lượng dữ liệu chưa được xác nhận mà bên gửi có thể đưa vào mạng bị giới hạn bởi giá trị nhỏ hơn giữa `rwnd` và `cwnd`:

\[
\text{Send window} \leq \min(\text{rwnd},\text{cwnd})
\]

Ví dụ:

| Tình huống | `rwnd` | `cwnd` | Giới hạn chi phối |
|---|---:|---:|---|
| Bên nhận còn ít bộ đệm | 8 KB | 64 KB | `rwnd` — điều khiển luồng |
| Mạng đang tắc nghẽn | 128 KB | 16 KB | `cwnd` — điều khiển tắc nghẽn |
| Cả hai đều rộng | 128 KB | 96 KB | `cwnd` — giới hạn nhỏ hơn |

Vì vậy, không nên kết luận rằng mọi trường hợp TCP gửi chậm đều do receive window. Nếu `rwnd` còn lớn nhưng `cwnd` nhỏ, nguyên nhân có thể nằm ở tình trạng mạng. Ngược lại, `rwnd` nhỏ hoặc bằng 0 cho thấy bên nhận đang hạn chế dữ liệu mới, dù mạng có thể còn khả năng truyền thêm.

## 4. Vì sao cửa sổ nhận thay đổi?

TCP nhận dữ liệu vào bộ đệm của socket. Ứng dụng đọc dữ liệu từ socket sẽ giải phóng không gian trong bộ đệm; nếu ứng dụng đọc chậm hoặc tạm ngừng đọc, dữ liệu tích lũy và không gian trống giảm.

Một mô hình đơn giản:

```text
Mạng ---> Bộ đệm nhận của TCP ---> Ứng dụng đọc socket
                   |
                   +-- còn nhiều chỗ trống: quảng bá window lớn
                   +-- gần đầy: quảng bá window nhỏ
                   +-- đầy: có thể quảng bá window bằng 0
```

Hệ điều hành tính toán cửa sổ dựa trên không gian nhận có thể sử dụng và trạng thái TCP. Giá trị quảng bá không nhất thiết bằng chính xác số byte trống vật lý tại mọi thời điểm; cách quản lý bộ đệm và cập nhật cửa sổ phụ thuộc ngăn xếp TCP. Tuy nhiên, ý nghĩa vận hành vẫn là bên nhận đang cho phép peer gửi thêm bao nhiêu dữ liệu trong phạm vi đã xác nhận.

Ví dụ, một máy chủ nhận các bản ghi từ client nhưng ứng dụng ghi chúng xuống đĩa chậm. Bộ đệm socket dần đầy, cửa sổ quảng bá giảm. Client phải giảm tốc độ gửi hoặc chờ. Khi tiến trình máy chủ ghi xong và tiếp tục đọc socket, bộ đệm có chỗ trống, cửa sổ có thể mở rộng.

Điều khiển luồng là cơ chế hợp tác giữa hai đầu TCP. Nó không tự làm ứng dụng đọc nhanh hơn và cũng không tăng năng lực xử lý của server. Nếu ứng dụng thường xuyên không đọc kịp, cần điều tra CPU, I/O, khóa, hàng đợi công việc, bộ nhớ và cách xử lý đồng thời.

## 5. Window Scale: mở rộng cửa sổ vượt quá 65.535 byte

Trường Window cơ bản chỉ có 16 bit nên không thể biểu diễn trực tiếp cửa sổ lớn hơn 65.535 byte. Trên đường truyền có băng thông cao và độ trễ lớn, giới hạn này có thể làm giảm thông lượng vì bên gửi phải chờ xác nhận trước khi đưa thêm dữ liệu vào mạng.

TCP giải quyết giới hạn đó bằng tùy chọn **Window Scale** (WS), được định nghĩa trong TCP. Hai đầu cuối thương lượng tùy chọn này trong các segment SYN của bắt tay. Mỗi phía thông báo hệ số dịch mà nó muốn dùng cho cửa sổ nhận của mình.

Sau khi thương lượng thành công, giá trị 16 bit trong trường Window của các segment thông thường được nhân với hệ số (2^s), trong đó (s) là số bit dịch đã thương lượng cho hướng quảng bá đó:

\[
\text{Effective Window} = \text{Window Field} \times 2^s
\]

Ví dụ, nếu trường Window là 30.000 và hệ số dịch là 4:

\[
30.000 \times 2^4 = 480.000\text{ byte}
\]

Giá trị cửa sổ hiệu dụng là 480.000 byte, lớn hơn giới hạn 65.535 byte của trường cơ bản.

### 5.1. Window Scale được thương lượng theo từng chiều

Mỗi đầu cuối quảng bá hệ số dịch áp dụng cho cửa sổ nhận mà chính nó sẽ gửi. Do đó, hệ số của client dùng để diễn giải cửa sổ client quảng bá cho server; hệ số server dùng cho cửa sổ server quảng bá cho client. Hai chiều có thể có hệ số khác nhau.

Tùy chọn Window Scale chỉ được trao đổi trong SYN. Nếu một đầu cuối không quảng bá tùy chọn này trong SYN của nó, kết nối không sử dụng window scaling theo cách thương lượng chuẩn. Trường Window trong các segment SYN cũng không được nhân hệ số; việc mở rộng áp dụng cho những segment sau khi bắt tay đã thương lượng tùy chọn.

Giá trị shift count được định nghĩa tối đa là 14. Về lý thuyết, kết hợp trường 16 bit và hệ số (2^{14}) có thể biểu diễn cửa sổ gần 1 GiB. Kích thước cửa sổ thực tế còn phụ thuộc hệ điều hành, bộ đệm, ứng dụng và cấu hình TCP; không phải kết nối nào cũng sử dụng giá trị tối đa.

### 5.2. Đọc Window Scale trong bắt tay

Khi phân tích capture, hãy kiểm tra các segment SYN và SYN-ACK để tìm tùy chọn Window Scale. Ví dụ minh họa:

```text
Client -> Server: SYN
  Window: 64240
  TCP Option: Window scale: 7 (multiply by 128)

Server -> Client: SYN, ACK
  Window: 65160
  TCP Option: Window scale: 8 (multiply by 256)
```

Sau bắt tay, nếu server gửi segment có Window field là 500, hệ số 8 mà server đã quảng bá được áp dụng cho hướng server-to-client:

```text
Advertised window = 500 x 256 = 128000 byte
```

Không dùng hệ số của client để tính cửa sổ do server quảng bá. Mỗi hướng có thông tin thương lượng riêng.

## 6. Zero window và cơ chế persist

Khi bộ đệm nhận không còn chỗ trống, TCP có thể quảng bá Window bằng 0. Đây là **zero window**. Nó yêu cầu peer tạm dừng gửi dữ liệu mới trong phạm vi luồng đó, vì bên nhận chưa thể tiếp nhận thêm byte.

Zero window không nhất thiết có nghĩa kết nối đã hỏng. Ứng dụng nhận có thể đang bận, tạm ngừng đọc hoặc bị chặn trong một thao tác I/O. Khi ứng dụng đọc dữ liệu và giải phóng bộ đệm, bên nhận có thể gửi một **window update** để thông báo rằng đã có không gian trở lại.

### 6.1. Vì sao cần zero-window probe?

Nếu bên nhận quảng bá cửa sổ bằng 0, bên gửi phải ngừng gửi dữ liệu mới. Tuy nhiên, một thông báo mở cửa sổ sau đó có thể bị mất. Nếu hai phía chỉ chờ nhau, kết nối có nguy cơ bị kẹt: bên nhận chờ dữ liệu, bên gửi chờ thông báo mở cửa sổ.

TCP sử dụng cơ chế persist để tránh trạng thái chờ vô hạn. Bên gửi định kỳ gửi một probe nhỏ (zero-window probe) để kiểm tra xem cửa sổ đã mở lại chưa. Peer phản hồi bằng ACK và giá trị cửa sổ hiện tại. Nếu cửa sổ vẫn bằng 0, bên gửi tiếp tục chờ theo cơ chế bộ định thời; khi cửa sổ mở, truyền dữ liệu bình thường có thể tiếp tục.

Probe không phải cách gửi dữ liệu ứng dụng bình thường để vượt qua giới hạn của bên nhận. Nó giúp hai đầu phát hiện cập nhật cửa sổ, kể cả khi một thông báo window update trước đó bị mất.

### 6.2. Window update

Một segment ACK có thể mang thông tin cửa sổ mới dù không mang dữ liệu ứng dụng. Khi ứng dụng nhận đọc bớt dữ liệu, TCP có thể gửi ACK quảng bá cửa sổ lớn hơn. Việc cập nhật cửa sổ không nhất thiết diễn ra ngay sau từng byte được đọc; ngăn xếp TCP có thể gom cập nhật để giảm số segment và chi phí xử lý.

Nếu cửa sổ tăng từ 0 lên 16.384 byte, bên gửi biết có thể tiếp tục truyền trong giới hạn mới. Nếu cửa sổ mở lại rồi lại nhanh chóng về 0, có thể ứng dụng nhận đang đọc theo từng đợt hoặc không theo kịp tốc độ gửi.

## 7. Window nhỏ và Silly Window Syndrome

Nếu bên nhận chỉ quảng bá những khoảng trống rất nhỏ, bên gửi có thể phát nhiều segment nhỏ. Điều này làm tăng tỷ lệ header trên dữ liệu hữu ích, số lần xử lý và chi phí ACK. Hiện tượng gửi các phần dữ liệu nhỏ không hiệu quả do cửa sổ nhỏ thường liên quan đến **Silly Window Syndrome (SWS)**.

Các thuật toán tránh SWS phối hợp giữa hai đầu:

- Phía nhận tránh quảng bá những cửa sổ tăng rất nhỏ liên tục; có thể chờ đến khi đủ không gian hoặc đạt một ngưỡng phù hợp.
- Phía gửi có thể gom dữ liệu nhỏ trước khi gửi, thay vì phát ngay từng phần rất nhỏ. Nagle's algorithm là một cơ chế thường được nhắc đến ở phía gửi.

Các cơ chế này cần cân bằng hiệu quả sử dụng mạng với độ trễ. Với ứng dụng tương tác nhạy cảm độ trễ, việc gom dữ liệu quá lâu có thể ảnh hưởng trải nghiệm. Vì thế cần hiểu đặc điểm ứng dụng trước khi thay đổi cấu hình như tắt Nagle hoặc chỉnh bộ đệm socket.

## 8. Quan sát cửa sổ trong Wireshark và công cụ hệ điều hành

### 8.1. Trong Wireshark

Chọn một segment TCP rồi mở phần Transmission Control Protocol trong Packet Details. Tùy phiên bản Wireshark, bạn có thể thấy:

- **Window:** giá trị 16 bit thô trong TCP header.
- **Calculated window size:** cửa sổ hiệu dụng sau khi áp dụng Window Scale đã thương lượng, nếu có đủ thông tin bắt tay.
- **Window size scaling factor:** hệ số được suy ra từ tùy chọn Window Scale.
- **Window update / zero window:** các dấu hiệu cho biết cửa sổ thay đổi hoặc về 0.

Một số display filter hữu ích:

```text
tcp.window_size == 0
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.options.wscale
tcp.window_size_value < 1024
```

Tên field có thể khác đôi chút theo phiên bản Wireshark. Có thể tra danh sách field trong bộ lọc hiển thị hoặc chọn trực tiếp trường trong Packet Details để tạo filter.

Khi thấy `tcp.window_size == 0`, hãy xác định gói đó được gửi bởi đầu nhận dữ liệu nào và xem những segment tiếp theo. Một zero window đơn lẻ có thể chỉ là trạng thái tạm thời. Nếu kéo dài, hãy kiểm tra ứng dụng nhận có tiếp tục đọc socket hay không và có window update sau đó không.

### 8.2. Trên Linux

`ss -tin` hiển thị thông tin TCP mở rộng cho các socket đang hoạt động, có thể bao gồm thông số cửa sổ và trạng thái TCP tùy phiên bản kernel/iproute2:

```bash
# Thông tin TCP mở rộng cho các socket
ss -tin

# Tìm socket theo cổng đích/cục bộ nếu cần
ss -tin '( sport = :8080 or dport = :8080 )'
```

Để kiểm tra bộ đệm socket mặc định và giới hạn hệ thống:

```bash
sysctl net.core.rmem_default
sysctl net.core.rmem_max
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_window_scaling
```

Các giá trị này giúp hiểu cấu hình bộ đệm và khả năng scaling. Chúng không trực tiếp cho biết cửa sổ đang quảng bá trong một segment cụ thể; để xác nhận giá trị trên dây, hãy dùng capture.

### 8.3. Trên Windows

Có thể xem trạng thái kết nối và tiến trình sở hữu socket bằng PowerShell:

```powershell
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Lệnh này giúp xác định kết nối và tiến trình liên quan, nhưng không hiển thị đầy đủ giá trị advertised window của từng segment. Để xem Window field, Window Scale và zero-window probe, hãy dùng Wireshark hoặc công cụ bắt gói tương đương.

## 9. Quy trình chẩn đoán khi cửa sổ nhận quá nhỏ

Khi thông lượng thấp và nghi ngờ receive window đang giới hạn kết nối, hãy thực hiện các bước sau:

1. **Xác định đúng chiều truyền:** cửa sổ được quảng bá bởi bên nhận dữ liệu. Nếu client gửi dữ liệu lên server, hãy kiểm tra window mà server quảng bá về client.
2. **Kiểm tra thương lượng Window Scale:** xem SYN và SYN-ACK có tùy chọn WS hay không, rồi xác định hệ số cho từng chiều.
3. **Quan sát advertised window theo thời gian:** xem cửa sổ có giảm dần, về 0, mở lại hay luôn nhỏ.
4. **Đối chiếu ACK và dữ liệu:** xác định bên gửi có bị giới hạn bởi `rwnd` hay bởi `cwnd`, và có retransmission hoặc RTT tăng hay không.
5. **Kiểm tra ứng dụng nhận:** xem tiến trình có đọc socket thường xuyên không, có bị chặn bởi CPU, I/O, khóa hoặc xử lý đồng bộ kéo dài không.
6. **Đo lại sau thay đổi:** nếu điều chỉnh bộ đệm hoặc mô hình đọc dữ liệu, capture lại và so sánh thông lượng, độ trễ cùng cửa sổ quảng bá.

Ví dụ: client tải dữ liệu từ server chậm. Capture cho thấy server gửi dữ liệu, client ACK nhưng quảng bá cửa sổ giảm liên tục rồi về 0. Server dừng gửi dữ liệu mới và định kỳ phát probe. Đây là dấu hiệu client đang không tiêu thụ dữ liệu đủ nhanh. Hãy kiểm tra ứng dụng client, tốc độ ghi xuống đĩa và việc đọc socket. Tăng `cwnd` hoặc thay đổi thuật toán congestion control không giải quyết được khi giới hạn đang nằm ở `rwnd` của client.

Nếu `rwnd` luôn lớn nhưng dữ liệu vẫn gửi chậm, hãy kiểm tra `cwnd`, RTT, mất gói, giới hạn tốc độ, CPU và đường truyền. Một cửa sổ nhận lớn chỉ cho biết bên nhận sẵn sàng nhận thêm; nó không chứng minh mạng đang có đủ khả năng chuyển dữ liệu.

## 10. Những nhầm lẫn thường gặp

- **“Window là số byte đã nhận.”** Đây là lượng byte bổ sung mà bên nhận quảng bá có thể tiếp nhận kể từ ACK, không phải tổng dữ liệu đã nhận.
- **“Window là bộ đệm gửi của phía phát segment.”** Trường Window mô tả khả năng nhận của chính phía quảng bá nó.
- **“Window 0 nghĩa là kết nối đã đóng.”** Nó thường có nghĩa bên nhận tạm thời không có chỗ trống; kết nối có thể tiếp tục khi cửa sổ mở lại.
- **“Window Scale nhân mọi giá trị Window, kể cả SYN.”** Window Scale chỉ áp dụng sau khi được thương lượng; giá trị Window trong SYN không được scale.
- **“Window Scale là một hệ số chung cho cả hai chiều.”** Mỗi đầu cuối quảng bá hệ số cho cửa sổ nhận của chính mình; hai hướng có thể khác nhau.
- **“Receive window và congestion window là một.”** `rwnd` bảo vệ bộ đệm bên nhận; `cwnd` điều chỉnh lượng dữ liệu để kiểm soát tắc nghẽn mạng.
- **“Cửa sổ lớn đảm bảo thông lượng cao.”** Thông lượng còn phụ thuộc RTT, `cwnd`, mất gói, băng thông, xử lý ứng dụng và tài nguyên hệ thống.

## 11. Ghi nhớ

Trường Window 16 bit trong TCP header quảng bá lượng dữ liệu mà phía gửi segment có thể nhận thêm. Kết hợp với ACK, nó xác định vùng byte bên kia có thể gửi tiếp. Cơ chế này là nền tảng của flow control và giúp tránh làm tràn bộ đệm nhận.

Window Scale mở rộng cửa sổ vượt giới hạn 65.535 byte bằng cách thương lượng hệ số dịch trong SYN. Zero window yêu cầu peer tạm dừng dữ liệu mới; persist probe giúp phát hiện khi cửa sổ mở lại. Khi phân tích hiệu năng, hãy xem cửa sổ theo đúng chiều truyền, phân biệt `rwnd` với `cwnd`, kiểm tra ứng dụng nhận và xác minh bằng capture thay vì chỉ dựa vào trạng thái socket.
