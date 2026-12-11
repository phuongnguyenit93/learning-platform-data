# Receive Window bảo vệ bên nhận

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích Receive Window (rwnd) giới hạn lượng dữ liệu TCP chưa được xác nhận mà bên gửi có thể đưa vào mạng như thế nào.
- Đọc trường Window cùng Acknowledgment Number để xác định vùng sequence number bên nhận sẵn sàng tiếp nhận.
- Mô tả mối liên hệ giữa receive buffer, tốc độ ứng dụng đọc dữ liệu và kích thước cửa sổ được quảng bá.
- Phân biệt flow control với congestion control và hiểu vì sao bên gửi phải xét cả rwnd lẫn cwnd.
- Giải thích Window Scale, zero window, persist timer và zero-window probe.
- Dùng Wireshark và công cụ hệ điều hành để nhận biết khi bên nhận đang giới hạn tốc độ truyền.

## 1. Vì sao TCP cần Receive Window?

TCP cung cấp một luồng byte tin cậy, có thứ tự. Bên gửi có thể truyền dữ liệu nhanh hơn khả năng ứng dụng phía nhận đọc dữ liệu. Nếu TCP cứ tiếp tục nhận dữ liệu mà không giới hạn, vùng đệm nhận (receive buffer) có thể đầy, khiến dữ liệu mới không còn chỗ lưu.

TCP dùng **flow control (điều khiển luồng)** để bảo vệ bên nhận. Mỗi endpoint quảng bá lượng không gian nhận mà nó sẵn sàng dành cho dữ liệu từ peer. Thông tin này được gọi là **Receive Window**, thường viết tắt là `rwnd`.

Receive Window cho bên gửi biết có thể gửi thêm bao nhiêu byte mà chưa cần chờ ACK, tính từ byte tiếp theo mà bên nhận đang mong đợi. Khi buffer nhận gần đầy, bên nhận có thể quảng bá cửa sổ nhỏ hơn. Khi ứng dụng đọc dữ liệu và giải phóng buffer, TCP có thể quảng bá cửa sổ lớn hơn.

~~~mermaid
flowchart TD
    A[Ứng dụng phía nhận đọc dữ liệu chậm] --> B[Dữ liệu tích lũy trong receive buffer]
    B --> C[Không gian còn trống giảm]
    C --> D[Receive Window được quảng bá nhỏ lại]
    D --> E[Bên gửi giới hạn dữ liệu mới]
    E --> F[Buffer tránh bị tràn]
    G[Ứng dụng đọc dữ liệu] --> H[Buffer được giải phóng]
    H --> I[Receive Window có thể mở rộng]
    I --> J[Bên gửi có thể tiếp tục truyền nhiều hơn]
~~~

Flow control xử lý chênh lệch tốc độ giữa bên gửi và khả năng tiếp nhận của bên nhận. Nó không thay thế cơ chế điều khiển tắc nghẽn của TCP, vốn bảo vệ mạng trên đường truyền.

## 2. Trường Window trong header TCP

Header TCP có trường **Window** dài 16 bit. Trường này được gửi từ một endpoint đến peer để quảng bá receive window của chính endpoint gửi segment đó.

Khi cờ ACK được bật, Acknowledgment Number cho biết byte tiếp theo mà endpoint đang chờ. Window mô tả số byte tiếp theo mà endpoint sẵn sàng nhận tính từ vị trí đó. Có thể hình dung vùng nhận được quảng bá như khoảng nửa mở:

`[Acknowledgment Number, Acknowledgment Number + Receive Window)`

Ví dụ, một segment từ máy nhận quảng bá:

- `ACK = 5001`
- `Window = 2048`

Điều đó có nghĩa bên nhận đang chờ byte `5001` và quảng bá vùng nhận `[5001, 7049)`, tức các byte từ `5001` đến `7048`. Bên gửi cần giữ dữ liệu đang bay trong giới hạn mà cửa sổ này cho phép.

| Trường | Giá trị ví dụ | Ý nghĩa |
|---|---:|---|
| Acknowledgment Number | 5001 | Byte tiếp theo mà bên nhận đang chờ theo luồng liên tục. |
| Window | 2048 | Số byte trong cửa sổ nhận được quảng bá, trước khi áp dụng Window Scale nếu đã thương lượng. |
| Right edge | 7049 | Ranh giới ngay sau byte cuối cùng của vùng nhận được quảng bá. |

Trường Window luôn nằm trong header TCP, nhưng cách diễn giải cửa sổ nhận cần đặt cùng sequence number và acknowledgment number. Không nên chỉ nhìn giá trị Window riêng lẻ rồi kết luận bên gửi đang được phép truyền bao nhiêu byte trong mọi tình huống.

Giá trị Window là thông tin mà TCP quảng bá cho peer; nó không nhất thiết bằng toàn bộ kích thước receive buffer được cấu hình trên hệ điều hành. TCP có thể dành chỗ cho dữ liệu đã nhận, dữ liệu ngoài thứ tự hoặc các nhu cầu nội bộ khác. Cách quản lý buffer và cập nhật cửa sổ phụ thuộc triển khai.

## 3. Receive buffer và tốc độ đọc của ứng dụng

Khi segment đến, TCP kiểm tra sequence number và lưu dữ liệu vào receive buffer. Ứng dụng đọc byte từ socket thông qua API như `recv()` hoặc `read()`. Khi ứng dụng đọc dữ liệu, vùng buffer đã dùng được giải phóng và TCP có thêm không gian để nhận dữ liệu mới.

Ví dụ, giả sử receive buffer có dung lượng 8192 byte. Ứng dụng chưa đọc 6144 byte đã nhận, nên còn khoảng 2048 byte không gian trống có thể dùng cho dữ liệu mới. Nếu endpoint quảng bá ACK `5001` và Window `2048`, vùng nhận được quảng bá là `[5001, 7049)`.

Nếu ứng dụng tiếp tục đọc 4096 byte, buffer có thêm chỗ trống. TCP có thể cập nhật Window trong một ACK hoặc một segment window update để bên gửi biết vùng nhận đã mở rộng. Việc cập nhật không nhất thiết diễn ra ngay sau từng lần ứng dụng đọc một lượng nhỏ; TCP có thể điều chỉnh thời điểm và kích thước cập nhật để giảm overhead.

### Khi ứng dụng đọc chậm

Nếu ứng dụng phía nhận bị treo, xử lý dữ liệu chậm hoặc không đọc socket thường xuyên, receive buffer có thể dần đầy. Receive Window sẽ giảm. Khi cửa sổ nhỏ, bên gửi phải giảm lượng dữ liệu mới đang đưa vào, dù đường truyền vật lý vẫn còn khả năng chuyển thêm dữ liệu.

Đây là lý do một kết nối có thể chậm dù không có mất gói và không có tắc nghẽn trên mạng: bên nhận có thể là nút thắt do ứng dụng không tiêu thụ dữ liệu kịp.

## 4. Cửa sổ trượt và lượng dữ liệu đang bay

Receive Window hoạt động cùng ACK tích lũy để tạo cơ chế **sliding window (cửa sổ trượt)**. Bên gửi có thể truyền nhiều byte trước khi cần chờ ACK cho từng segment. Khi ACK tiến lên, vùng sequence number đã được xác nhận được dịch về phía trước. Khi bên nhận quảng bá thêm không gian, cạnh phải của cửa sổ cũng có thể tiến lên.

Ví dụ, bên nhận đang quảng bá:

`ACK = 1001, Window = 4000`

Vùng nhận là `[1001, 5001)`. Bên gửi có thể đưa dữ liệu trong vùng này vào mạng, tùy giới hạn congestion window và dữ liệu chưa được ACK. Khi bên nhận xác nhận đến `3001` và tiếp tục quảng bá Window `4000`, vùng nhận mới là `[3001, 7001)`. Cửa sổ đã trượt về phía trước, cho phép truyền tiếp các byte ở vùng mới.

~~~mermaid
flowchart LR
    A[ACK 1001<br/>Window 4000<br/>Vùng nhận 1001-5000] --> B[ACK 3001<br/>Window 4000<br/>Vùng nhận 3001-7000]
    B --> C[Cửa sổ trượt về phía trước]
~~~

Trong ví dụ, các vùng byte có thể chồng lấp vì dữ liệu đã được xác nhận ở phía trước được giải phóng khỏi phần đang chờ ACK, trong khi cửa sổ nhận tiếp tục bao phủ vùng sequence number mới.

## 5. Window Scale mở rộng cửa sổ lớn hơn 65.535 byte

Trường Window cơ bản chỉ có 16 bit, nên giá trị tối đa là 65.535 byte. Với mạng tốc độ cao hoặc độ trễ lớn, lượng dữ liệu cần đang bay để sử dụng hiệu quả đường truyền có thể lớn hơn giới hạn này.

TCP dùng tùy chọn **Window Scale** để mở rộng receive window. Hai đầu thương lượng tùy chọn này trong các segment SYN của quá trình bắt tay:

- Kind = 3.
- Length = 3 byte.
- Shift count nằm trong khoảng 0 đến 14.

Mỗi endpoint quảng bá shift count cho receive window mà chính nó sẽ gửi trong các segment về sau. Peer sử dụng shift count đã nhận để diễn giải trường Window trong các segment không phải SYN do endpoint đó gửi.

Khi đã thương lượng Window Scale, giá trị cửa sổ hiệu dụng được tính như sau:

`Receive Window hiệu dụng = Window trong header × 2^(shift count)`

Ví dụ, nếu một endpoint quảng bá Window bằng `16384` và shift count đã thương lượng cho chiều đó là `7`, cửa sổ hiệu dụng là:

`16384 × 2^7 = 2.097.152 byte`

Một số lưu ý quan trọng:

- Window Scale được thương lượng riêng theo từng chiều; hai endpoint có thể chọn shift count khác nhau.
- Trường Window trong chính các segment SYN không được nhân với shift count.
- Nếu không thương lượng Window Scale trong bắt tay, trường Window tiếp tục có giới hạn 16 bit.
- Không thể suy ra cửa sổ hiệu dụng chỉ từ một packet dữ liệu nếu không xem tùy chọn Window Scale trong SYN/SYN-ACK của cả kết nối.

## 6. Zero Window và cách TCP tạm dừng dữ liệu

Nếu receive buffer không còn chỗ trống để nhận dữ liệu mới, endpoint có thể quảng bá **Zero Window** (`Window = 0`). Điều này báo cho peer tạm thời ngừng gửi dữ liệu mới vượt quá vùng đã được chấp nhận. Bên nhận vẫn có thể gửi ACK và các segment điều khiển cần thiết.

Zero Window không đồng nghĩa kết nối đã đóng hoặc bị lỗi. Nó cho biết bên nhận tạm thời không thể tiếp nhận thêm dữ liệu. Khi ứng dụng đọc buffer và giải phóng chỗ, endpoint có thể gửi một **window update** với giá trị lớn hơn 0.

~~~mermaid
sequenceDiagram
    participant S as Bên gửi
    participant R as Bên nhận
    S->>R: Dữ liệu TCP
    R-->>S: ACK, Window = 0
    Note over S: Tạm dừng gửi dữ liệu mới
    Note over R: Ứng dụng đọc buffer, giải phóng chỗ
    R-->>S: Window Update, Window > 0
    S->>R: Tiếp tục gửi dữ liệu trong cửa sổ mới
~~~

Nếu bên nhận quảng bá cửa sổ bằng 0, bên gửi không thể chỉ chờ một window update vô thời hạn. Window update có thể bị mất trên đường truyền. TCP dùng cơ chế **persist timer** để định kỳ thăm dò bên nhận bằng **zero-window probe**. Bên nhận phản hồi bằng ACK và thông tin cửa sổ hiện tại, giúp bên gửi biết cửa sổ đã mở lại hay vẫn bằng 0.

Zero-window probe có mục đích kiểm tra trạng thái cửa sổ, không giống retransmission thông thường của một segment dữ liệu bị mất. Khi phân tích capture, hãy xem sequence number, kích thước probe, ACK phản hồi và các window update tiếp theo.

## 7. Flow control khác congestion control như thế nào?

TCP có hai giới hạn quan trọng ảnh hưởng đến lượng dữ liệu chưa được ACK đang bay trên mạng:

- **Receive Window (`rwnd`):** do bên nhận quảng bá, nhằm bảo vệ receive buffer và khả năng tiếp nhận của endpoint.
- **Congestion Window (`cwnd`):** do bên gửi duy trì, nhằm kiểm soát lượng dữ liệu đưa vào mạng theo tình trạng tắc nghẽn.

Trong cách nhìn đơn giản, lượng dữ liệu đang bay (flight size) bị giới hạn bởi giá trị nhỏ hơn giữa hai cửa sổ:

`Flight size ≤ min(rwnd, cwnd)`

Ví dụ:

| Receive Window (rwnd) | Congestion Window (cwnd) | Giới hạn chính trong ví dụ |
|---:|---:|---|
| 64 KB | 16 KB | Congestion control giới hạn còn 16 KB. |
| 16 KB | 64 KB | Flow control giới hạn còn 16 KB. |
| 32 KB | 32 KB | Cả hai cùng giới hạn ở 32 KB. |

Các con số trên minh họa nguyên tắc; lượng dữ liệu thực tế còn phụ thuộc dữ liệu đã bay, ACK, MSS, bộ định thời và trạng thái thuật toán TCP. Điều quan trọng là không được nhầm `rwnd` với `cwnd`: cửa sổ nhận bảo vệ máy nhận, còn cửa sổ tắc nghẽn bảo vệ mạng.

Nếu Wireshark cho thấy receive window nhỏ hoặc zero window, hãy điều tra ứng dụng và buffer ở phía nhận. Nếu receive window vẫn lớn nhưng congestion window hoặc tốc độ truyền bị giới hạn do mất gói/ECN, cần xem congestion control và chất lượng đường truyền.

## 8. Window Update và hiện tượng cửa sổ nhỏ

Khi ứng dụng đọc dữ liệu, TCP có thể quảng bá một cửa sổ mới. Segment mang thông tin cập nhật cửa sổ có thể đồng thời mang ACK hoặc dữ liệu; không nhất thiết phải là một packet chỉ chứa window update.

Nếu bên nhận quảng bá nhiều cập nhật rất nhỏ, bên gửi có thể chỉ nhận được từng khoảng trống nhỏ và phải phát nhiều segment nhỏ. Điều này có thể làm giảm hiệu quả truyền tải. TCP có các thuật toán và chính sách để hạn chế **Silly Window Syndrome (SWS)**, trong đó bên nhận tránh quảng bá các mức tăng quá nhỏ và bên gửi tránh tạo các segment quá nhỏ khi điều kiện cho phép.

Nagle's algorithm đôi khi cũng được nhắc đến khi phân tích các segment nhỏ, nhưng đây là cơ chế ở phía gửi nhằm giảm số lượng segment nhỏ khi còn dữ liệu chưa được ACK; nó không phải là Receive Window và không thay thế flow control. Tùy ứng dụng, độ trễ và cấu hình socket, thuật toán này có thể được bật hoặc tắt.

## 9. Ví dụ tính cửa sổ nhận

Giả sử một máy chủ nhận dữ liệu từ máy khách với các thông tin sau:

- ACK tích lũy hiện tại: `12001`.
- Trường Window trong header: `8192`.
- Window Scale shift count đã thương lượng cho chiều máy chủ gửi: `2`.

Cửa sổ hiệu dụng là:

`8192 × 2^2 = 32768 byte`

Vùng sequence number được quảng bá là:

`[12001, 44769)`

Như vậy, máy chủ đang chờ byte `12001` và cho biết có thể tiếp nhận tối đa 32.768 byte tiếp theo trong vùng cửa sổ này, theo cách diễn giải đơn giản. Nếu ứng dụng máy chủ đọc dữ liệu và giải phóng buffer, nó có thể quảng bá cửa sổ lớn hơn. Nếu buffer đầy, nó có thể giảm cửa sổ hoặc quảng bá Zero Window.

Lưu ý: shift count ở đây thuộc về cửa sổ do máy chủ quảng bá. Không dùng shift count của chiều máy khách để tính Window trong segment máy chủ gửi.

## 10. Quan sát Receive Window trong Wireshark

Trong Wireshark, chọn một TCP segment và mở phần **Transmission Control Protocol**. Các trường cần quan sát:

- **Window:** giá trị 16 bit xuất hiện trong header.
- **Calculated window size:** cửa sổ hiệu dụng sau khi áp dụng Window Scale đã thương lượng, nếu có.
- **Window size scaling factor:** hệ số mở rộng được suy ra từ tùy chọn trong SYN.
- **Acknowledgment Number:** byte tiếp theo mà bên nhận đang chờ; dùng cùng Window để xác định cạnh phải của cửa sổ.

Display filter hữu ích:

| Filter | Mục đích |
|---|---|
| `tcp.window_size_value == 0` | Tìm segment quảng bá Window bằng 0 ở trường header. |
| `tcp.analysis.zero_window` | Tìm các packet Wireshark nhận diện là zero window. |
| `tcp.analysis.zero_window_probe` | Tìm zero-window probe được nhận diện. |
| `tcp.analysis.window_update` | Tìm window update được nhận diện. |
| `tcp.analysis.window_full` | Tìm tình huống bên gửi bị giới hạn bởi cửa sổ nhận đã đầy. |
| `tcp.stream == 0` | Giới hạn phân tích trong một TCP stream. |

Quy trình chẩn đoán:

1. Tìm SYN và SYN-ACK để kiểm tra hai đầu có thương lượng Window Scale hay không.
2. Xác định chiều dữ liệu đang bị chậm. Receive Window trong segment đi từ bên nhận về bên gửi giới hạn chiều dữ liệu ngược lại.
3. Theo dõi ACK và Window theo thời gian; xem cửa sổ có giảm dần hay về 0 không.
4. Nếu có Zero Window, tìm window update tiếp theo và zero-window probe để xem cửa sổ có mở lại hay không.
5. Đối chiếu thời điểm với hoạt động đọc socket và tải CPU/bộ nhớ của ứng dụng phía nhận.
6. So sánh rwnd với dấu hiệu congestion control, retransmission và RTT để phân biệt nút thắt ở receiver với nút thắt trên mạng.

Wireshark có thể suy ra cửa sổ hiệu dụng từ các tùy chọn đã thấy trong capture. Nếu bản capture bắt đầu sau handshake, thông tin Window Scale có thể thiếu và cách diễn giải giá trị cửa sổ sẽ không đầy đủ. Các tên trường hoặc nhãn phân tích có thể thay đổi giữa các phiên bản Wireshark.

Trên Linux, có thể dùng:

    ss -tin

Lệnh này hiển thị thông tin TCP nội bộ bổ sung tùy kernel và phiên bản iproute2; các trường như receive space, bytes received, retransmission hoặc thông tin giới hạn cửa sổ có thể hữu ích. Trên Windows, `Get-NetTCPConnection` hữu ích để kiểm tra endpoint và trạng thái kết nối, nhưng không hiển thị đầy đủ receive window động; hãy dùng packet capture hoặc công cụ chẩn đoán TCP phù hợp để xem cửa sổ.

## 11. Những nhầm lẫn thường gặp

- **“Window là lượng dữ liệu bên gửi đã gửi.”** Window là lượng không gian nhận được endpoint quảng bá cho peer; dữ liệu đã gửi cần được theo dõi qua sequence number, ACK và lượng dữ liệu đang bay.
- **“Receive Window và Congestion Window là một.”** rwnd do bên nhận quảng bá để bảo vệ buffer; cwnd do bên gửi điều chỉnh để kiểm soát tắc nghẽn mạng.
- **“Window bằng 0 nghĩa là kết nối đã chết.”** Nó chỉ cho biết bên nhận tạm thời không thể nhận thêm dữ liệu mới; kết nối có thể tiếp tục sau khi window update mở lại.
- **“Window Scale áp dụng cho cả segment SYN.”** Trường Window trong SYN không được scale; shift count được thương lượng và áp dụng cho các segment tiếp theo.
- **“Ứng dụng đọc dữ liệu thì Window luôn tăng ngay lập tức.”** TCP có thể trì hoãn hoặc gộp cập nhật để giảm overhead.
- **“Zero-window probe là retransmission của dữ liệu ứng dụng bị mất.”** Probe kiểm tra cửa sổ đã mở lại chưa; mục đích khác với truyền lại segment bị mất.
- **“Cửa sổ lớn bảo đảm tốc độ cao.”** Tốc độ còn phụ thuộc congestion window, RTT, mất gói, khả năng xử lý của hai ứng dụng và giới hạn khác.

## Ghi nhớ

Receive Window là lượng không gian nhận mà một endpoint quảng bá cho peer, được đọc cùng Acknowledgment Number để xác định vùng sequence number có thể tiếp nhận. Nó bảo vệ receive buffer khi ứng dụng đọc chậm. Trường Window cơ bản dài 16 bit; Window Scale được thương lượng trong SYN để hỗ trợ cửa sổ lớn hơn. Khi buffer đầy, endpoint có thể quảng bá Zero Window; persist timer và zero-window probe giúp tránh bế tắc nếu window update bị mất. Bên gửi phải xét cả rwnd và cwnd: rwnd bảo vệ bên nhận, còn cwnd bảo vệ mạng khỏi tắc nghẽn.
