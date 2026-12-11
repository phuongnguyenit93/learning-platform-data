# Slow Start và ngưỡng ssthresh

TCP cần tăng lượng dữ liệu đang truyền trên mạng đủ nhanh để khai thác băng thông, nhưng cũng phải tránh gửi quá nhiều khi đường truyền chưa có khả năng tiếp nhận. Cơ chế **Slow Start** bắt đầu từ một congestion window (`cwnd`) tương đối nhỏ rồi tăng nhanh theo các ACK mới. Khi `cwnd` chạm ngưỡng **slow start threshold** (`ssthresh`), TCP chuyển sang **Congestion Avoidance**, nơi cửa sổ tăng thận trọng hơn.

Slow Start là một phần của congestion control ở phía gửi. Nó khác với flow control: `cwnd` phản ánh giới hạn do sender đặt ra để tránh tắc nghẽn mạng, còn receive window (`rwnd`) do receiver quảng bá để bảo vệ bộ đệm nhận. Lượng dữ liệu chưa được xác nhận mà sender có thể giữ trên đường truyền thường bị giới hạn bởi giá trị nhỏ hơn giữa hai cửa sổ.

Sau bài học, bạn có thể:

- Giải thích vai trò của `cwnd`, `ssthresh` và FlightSize.
- Mô tả cách Slow Start tăng `cwnd` theo ACK và vì sao tốc độ tăng xấp xỉ gấp đôi mỗi RTT trong điều kiện lý tưởng.
- Xác định thời điểm TCP chuyển từ Slow Start sang Congestion Avoidance.
- Giải thích cách mất gói làm thay đổi `ssthresh` và `cwnd` trong mô hình TCP Reno cổ điển.
- Phân biệt phản ứng khi phát hiện mất gói bằng duplicate ACK với khi RTO hết hạn.
- Đọc dấu hiệu congestion window, retransmission và RTT bằng công cụ hệ điều hành và Wireshark.

## 1. Vì sao TCP cần Slow Start?

Khi một kết nối TCP mới bắt đầu, sender chưa biết băng thông khả dụng, mức độ tắc nghẽn hay dung lượng hàng đợi trên toàn tuyến. Nếu gửi ngay một lượng dữ liệu rất lớn, các router hoặc liên kết trung gian có thể bị quá tải, gây mất gói và tăng độ trễ.

Slow Start giải quyết vấn đề khởi đầu bằng cách bắt đầu với `cwnd` nhỏ rồi tăng lượng dữ liệu được phép lưu thông khi ACK xác nhận dữ liệu mới. ACK tạo nhịp phản hồi từ receiver; sender dùng nhịp đó để mở rộng cửa sổ. Khi đạt `ssthresh`, TCP chuyển sang Congestion Avoidance để tăng chậm hơn.

Tên gọi “Slow Start” dễ gây hiểu nhầm. Cửa sổ thực tế tăng khá nhanh, thường gần gấp đôi sau mỗi RTT nếu receiver ACK đều và sender có đủ dữ liệu để gửi. “Slow” ở đây nhấn mạnh việc khởi động từ một cửa sổ nhỏ, thay vì phát ngay một lượng dữ liệu lớn.

## 2. Ba khái niệm cần phân biệt

**Congestion window (`cwnd`)** là giới hạn lượng dữ liệu chưa được xác nhận mà sender cho phép đưa vào mạng vì lý do congestion control. Nó là trạng thái nội bộ của TCP sender, không phải một trường được quảng bá trực tiếp trong TCP header.

**Slow start threshold (`ssthresh`)** là ngưỡng phân chia hai giai đoạn tăng cửa sổ. Khi `cwnd` thấp hơn ngưỡng, sender dùng Slow Start. Khi cửa sổ đạt ngưỡng, sender chuyển sang Congestion Avoidance. `ssthresh` không phải giới hạn tối đa của `cwnd`; sau khi vượt qua ngưỡng, cửa sổ vẫn có thể tiếp tục tăng theo thuật toán congestion avoidance.

**FlightSize** là lượng dữ liệu đã gửi nhưng chưa được xác nhận tại một thời điểm. FlightSize có thể nhỏ hơn `cwnd` nếu ứng dụng chưa có đủ dữ liệu để gửi hoặc bị giới hạn bởi `rwnd`.

Trong mô hình đơn giản:

\[
\text{FlightSize} \leq \min(cwnd, rwnd)
\]

Ví dụ, nếu `cwnd` là 64 KB nhưng receiver chỉ quảng bá `rwnd` 16 KB, sender không thể có 64 KB dữ liệu chưa được xác nhận trên đường truyền. `rwnd` đang là giới hạn nhỏ hơn. Ngược lại, nếu `rwnd` lớn nhưng `cwnd` chỉ 8 KB, congestion control giới hạn lượng dữ liệu đang lưu thông ở mức thấp hơn.

## 3. Slow Start tăng cwnd như thế nào?

Trong Slow Start, sender tăng `cwnd` khi nhận ACK xác nhận dữ liệu mới. Theo mô hình TCP chuẩn, mức tăng gắn với lượng dữ liệu mới được xác nhận, thường tối đa khoảng một SMSS cho mỗi ACK. SMSS (Sender Maximum Segment Size) là kích thước dữ liệu TCP tối đa mà sender dùng cho một segment, không bao gồm header IP/TCP.

Khi mỗi segment cỡ một SMSS được ACK riêng và sender luôn có dữ liệu để gửi, `cwnd` tăng xấp xỉ một SMSS cho mỗi ACK. Một RTT thường mang về số ACK tương ứng với lượng dữ liệu trong cửa sổ, nên tổng cửa sổ có thể gần gấp đôi sau một RTT.

Ví dụ lý tưởng với `cwnd` ban đầu là 1 MSS:

| Thời điểm | cwnd xấp xỉ | Ý nghĩa |
|---|---:|---|
| Bắt đầu | 1 MSS | Cửa sổ ban đầu |
| Sau 1 RTT | 2 MSS | ACK của dữ liệu đầu tiên cho phép tăng cửa sổ |
| Sau 2 RTT | 4 MSS | Cửa sổ tiếp tục tăng theo ACK |
| Sau 3 RTT | 8 MSS | Lượng dữ liệu có thể lưu thông tăng nhanh |
| Sau 4 RTT | 16 MSS | Có thể chạm `ssthresh` nếu ngưỡng là 16 MSS |

```mermaid
xychart-beta
    x-axis [Start, RTT1, RTT2, RTT3, RTT4]
    y-axis "cwnd (MSS)" 0 --> 16
    line [1, 2, 4, 8, 16]
```

Đây là mô hình lý tưởng để hiểu xu hướng, không phải lịch trình cố định cho mọi kết nối. ACK có thể bị delayed, gộp hoặc nén; ứng dụng có thể không gửi đủ dữ liệu; receiver có thể giới hạn bằng `rwnd`; và các TCP stack có quy tắc khởi tạo hoặc tăng cửa sổ khác nhau trong phạm vi tiêu chuẩn.

### 3.1. ACK clocking

ACK clocking là ý tưởng dùng ACK đến từ receiver làm nhịp để sender gửi thêm dữ liệu. Khi ACK xác nhận một phần dữ liệu, chỗ tương ứng trong cửa sổ được giải phóng và sender có thể đưa dữ liệu mới vào mạng, miễn là không vượt quá `cwnd` và `rwnd`.

ACK clocking giúp sender điều chỉnh nhịp truyền theo khả năng mà đường đi đang thể hiện. Nếu ACK đến chậm hoặc ngừng đến, sender không thể tiếp tục tăng lượng dữ liệu đang lưu thông vô hạn. Tuy nhiên, ACK timing cũng có thể bị ảnh hưởng bởi delayed ACK, ACK compression, đường về bất đối xứng và xử lý tại receiver.

## 4. Vai trò của ssthresh

`ssthresh` cho sender biết khi nào nên ngừng tăng theo kiểu Slow Start. Khi `cwnd` thấp hơn ngưỡng, sender dùng Slow Start. Khi `cwnd` đạt hoặc vượt ngưỡng, sender chuyển sang Congestion Avoidance theo thuật toán đang dùng.

Ví dụ, giả sử `cwnd` bắt đầu ở 1 MSS và `ssthresh` là 8 MSS:

```text
Slow Start:          1 -> 2 -> 4 -> 8 MSS
                                      |
                                      +-- chạm ssthresh
                                          chuyển giai đoạn
Congestion Avoidance: 8 -> 9 -> 10 -> 11 MSS (xấp xỉ)
```

Trong Slow Start, cửa sổ tăng nhanh theo ACK. Trong Congestion Avoidance, mức tăng lý tưởng gần một MSS mỗi RTT, tức tăng tuyến tính thay vì nhân đôi. Cách tăng cụ thể phụ thuộc thuật toán congestion control như Reno, CUBIC hoặc BBR; không phải mọi thuật toán hiện đại đều dùng cùng một mô hình `cwnd`/`ssthresh` theo cách Reno cổ điển.

Ngưỡng `ssthresh` được điều chỉnh khi sender phát hiện tắc nghẽn. Nó không phải một giá trị cố định cho toàn bộ vòng đời kết nối. Sau sự kiện mất gói, sender có thể đặt ngưỡng mới dựa trên lượng dữ liệu đang lưu thông và điều chỉnh `cwnd` theo mức độ nghiêm trọng của tín hiệu.

## 5. Mất gói làm thay đổi cwnd và ssthresh ra sao?

Mất gói là một tín hiệu congestion quan trọng trong TCP truyền thống. Sender có thể phát hiện mất gói qua duplicate ACK/SACK hoặc khi retransmission timeout (RTO) hết hạn. Hai tình huống thường dẫn đến mức phản ứng khác nhau.

### 5.1. Phát hiện mất gói qua duplicate ACK

Trong TCP Reno cổ điển, khi nhận đủ ba duplicate ACK, sender thực hiện fast retransmit để gửi lại segment được cho là mất mà không chờ RTO. Sau đó fast recovery điều chỉnh cửa sổ và tiếp tục truyền.

Quy tắc điển hình trong mô hình Reno:

1. Tính `ssthresh` mới xấp xỉ một nửa FlightSize, nhưng không thấp hơn 2 SMSS.
2. Retransmit segment bị thiếu.
3. Đặt `cwnd` tạm thời theo quy tắc fast recovery, thường là `ssthresh + 3 * SMSS` khi vào fast recovery sau ba duplicate ACK.
4. Khi ACK mới xác nhận dữ liệu bị mất, đưa `cwnd` về `ssthresh` và tiếp tục Congestion Avoidance.

Ba duplicate ACK không phải quy tắc duy nhất của các TCP stack hiện đại. SACK, RACK và thuật toán phục hồi khác có thể phát hiện nhiều mẫu mất gói mà không dựa hoàn toàn vào ngưỡng ba ACK.

### 5.2. Phát hiện mất gói qua RTO

Nếu không có đủ ACK để kích hoạt fast retransmit, sender có thể phải chờ RTO. Timeout cho thấy sender không nhận được xác nhận trong thời gian dự kiến và thường được xem là tín hiệu congestion mạnh hơn.

Trong mô hình TCP Reno cổ điển, khi RTO hết hạn, sender:

1. Đặt `ssthresh` mới dựa trên khoảng một nửa FlightSize, với mức tối thiểu theo quy tắc chuẩn.
2. Retransmit segment chưa được xác nhận.
3. Đưa `cwnd` về cửa sổ khởi đầu nhỏ theo quy tắc phục hồi timeout.
4. Bắt đầu Slow Start lại khi ACK tiếp tục đến.

RTO cũng kích hoạt backoff bộ định thời để tránh retransmit quá dày khi đường truyền chưa phục hồi. Cách tính chính xác và cửa sổ sau timeout phụ thuộc phiên bản TCP và thuật toán congestion control.

### 5.3. Ví dụ tính ssthresh mới

Giả sử tại thời điểm phát hiện mất gói, FlightSize là 40 MSS. Theo quy tắc Reno cổ điển, ngưỡng mới được tính xấp xỉ:

\[
ssthresh = \max(FlightSize / 2, 2 \times SMSS)
\]

\[
ssthresh = \max(20\ MSS, 2\ MSS) = 20\ MSS
\]

Sender sẽ dùng ngưỡng mới này trong quá trình phục hồi. Nếu mất gói được phát hiện bằng timeout, `cwnd` thường bị giảm mạnh hơn so với fast recovery; nếu được phát hiện bằng duplicate ACK, Reno có thể duy trì lượng dữ liệu đang lưu thông trong giai đoạn fast recovery.

Các con số minh họa thuật toán Reno truyền thống. CUBIC, BBR và các thuật toán khác có quy tắc điều chỉnh riêng; không nên dùng công thức này để dự đoán chính xác mọi hệ điều hành.

## 6. Slow Start, Congestion Avoidance và phục hồi

Ba giai đoạn thường được dùng để giải thích hành vi TCP cổ điển:

| Giai đoạn | Hành vi chính | Mục tiêu |
|---|---|---|
| Slow Start | Tăng `cwnd` nhanh theo ACK | Dò khả năng truyền ban đầu |
| Congestion Avoidance | Tăng `cwnd` thận trọng, thường gần tuyến tính ở Reno | Tiếp tục tăng mà giảm nguy cơ quá tải |
| Loss recovery | Retransmit dữ liệu mất và điều chỉnh cửa sổ | Khôi phục luồng byte, phản ứng với dấu hiệu tắc nghẽn |

```mermaid
flowchart TD
    A[Khởi tạo kết nối: cwnd nhỏ] --> B[Slow Start]
    B --> C{cwnd đạt ssthresh?}
    C -->|Chưa| B
    C -->|Rồi| D[Congestion Avoidance]
    D --> E{Phát hiện mất gói?}
    E -->|Không| D
    E -->|Có| F[Fast Recovery hoặc timeout recovery]
    F --> G[Cập nhật ssthresh và cwnd]
    G --> B
```

Sơ đồ là mô hình tổng quát. Một TCP stack hiện đại có thể dùng các thuật toán phát hiện mất gói và congestion control phức tạp hơn, nhưng việc theo dõi `cwnd`, tín hiệu ACK, RTT và retransmission vẫn hữu ích để hiểu hành vi.

## 7. Initial cwnd và khác biệt giữa các triển khai

TCP cần một `cwnd` ban đầu để bắt đầu truyền dữ liệu. Giá trị này được gọi là Initial Window (IW). Nó không nhất thiết bằng một MSS và có thể được lựa chọn theo các tiêu chuẩn, phiên bản hệ điều hành, cấu hình hoặc thuật toán đang sử dụng.

Vì vậy, khi đọc capture hoặc số liệu vận hành:

- Không giả định mọi hệ điều hành đều bắt đầu với cùng số segment.
- Không suy ra chính xác `cwnd` chỉ từ một burst đầu tiên nếu chưa biết ứng dụng có đủ dữ liệu hay receiver có giới hạn `rwnd` hay không.
- Kiểm tra tài liệu và thông số của TCP stack đang chạy.
- Phân biệt `cwnd` với advertised receive window trong TCP header.

Trong một số triển khai Linux, `ss -ti` có thể hiển thị thông tin `cwnd` của kết nối. Tuy nhiên, cách hiển thị và thuật toán congestion control phụ thuộc kernel.

## 8. Slow Start và flow control không thay thế nhau

Flow control bảo vệ receiver khỏi bị tràn bộ đệm. Congestion control bảo vệ mạng khỏi bị quá tải. Cả hai cùng hoạt động và giới hạn lượng dữ liệu sender có thể đưa vào mạng.

Ví dụ:

| Tình huống | `rwnd` | `cwnd` | Điều đang giới hạn |
|---|---:|---:|---|
| Ứng dụng nhận đọc chậm | 8 KB | 64 KB | Flow control: receiver chỉ còn ít chỗ trống |
| Mạng có mất gói | 128 KB | 16 KB | Congestion control: sender thu hẹp cửa sổ |
| Cả hai đều đủ lớn | 256 KB | 128 KB | `cwnd` vẫn là giới hạn nhỏ hơn |

Nếu receiver quảng bá zero window, Slow Start không thể ép receiver nhận thêm dữ liệu. Nếu `rwnd` lớn nhưng `cwnd` nhỏ, tăng bộ đệm nhận cũng không xử lý nguyên nhân congestion. Cần xác định đúng cửa sổ đang chi phối trước khi thay đổi cấu hình.

## 9. Quan sát cwnd và Slow Start trên Linux

Trên Linux, `ss` có thể hiển thị thông tin TCP nội bộ của kết nối:

```bash
# Hiển thị TCP socket cùng thông tin timer và congestion
ss -ti

# Lọc kết nối có cổng cục bộ hoặc từ xa là 443
ss -ti '( sport = :443 or dport = :443 )'
```

Tùy phiên bản kernel/iproute2, đầu ra có thể chứa:

- `cwnd`: congestion window, thường hiển thị theo số segment.
- `ssthresh`: slow start threshold nếu kernel cung cấp trường này.
- `rtt` và `rttvar`: ước lượng độ trễ khứ hồi và biến động.
- `retrans`: thông tin retransmission.
- `bytes_acked`, `bytes_sent` hoặc các bộ đếm liên quan tùy phiên bản.

Ví dụ đầu ra rút gọn:

```text
ESTAB 0 0 192.0.2.10:443 198.51.100.25:53000
 cubic wscale:8,7 rto:204 rtt:12/2.5 ato:40
 cwnd:10 ssthresh:20 bytes_acked:120000 bytes_sent:140000
```

Các giá trị trên chỉ minh họa định dạng, không phải kết quả đo thực tế. `cwnd:10` thường được biểu diễn theo segment/MSS trong đầu ra này; hãy kiểm tra tài liệu `ss` tương ứng với hệ thống đang dùng trước khi diễn giải đơn vị.

Có thể xem thuật toán congestion control mặc định và danh sách thuật toán khả dụng trên Linux:

```bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
```

Không thay đổi thuật toán hoặc sysctl chỉ để thử một giả thuyết chưa được xác minh. Ghi lại giá trị ban đầu, thay đổi trong môi trường thử nghiệm và đo tác động trước khi triển khai.

## 10. Quan sát trong Wireshark và tcpdump

`cwnd` và `ssthresh` là trạng thái nội bộ ở sender, không nằm trực tiếp trong TCP header. Capture chỉ cho thấy các tín hiệu giúp suy luận, như ACK, sequence number, RTT, retransmission, SACK và tốc độ gửi. Một số công cụ có thể ước lượng hoặc hiển thị thông tin congestion window nếu có dữ liệu bổ sung từ hệ điều hành.

Các display filter hữu ích trong Wireshark:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.rto
tcp.options.sack
```

Trong TCP stream graph hoặc I/O graph, quan sát:

- Khoảng cách thời gian giữa các segment và ACK.
- Số lượng dữ liệu gửi trong mỗi RTT.
- Các đợt duplicate ACK và retransmission.
- Thay đổi thông lượng sau một sự kiện mất gói.
- Khoảng thời gian sender ngừng gửi hoặc giảm burst.

Trên Linux, có thể lưu capture bằng tcpdump:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.40 and tcp port 443' -s 0 -w congestion-window.pcap
```

Thay địa chỉ và cổng ví dụ bằng kết nối cần điều tra. Nếu muốn xác định chính xác `cwnd` theo thời gian, kết hợp capture với `ss -ti`, telemetry kernel hoặc số liệu của ứng dụng. Không thể đọc trực tiếp `ssthresh` từ một trường TCP header.

## 11. Ví dụ điều tra thông lượng tăng rồi giảm

Một client tải dữ liệu lớn từ server. Ban đầu thông lượng tăng nhanh, sau đó giảm đột ngột và tăng lại chậm hơn.

Một cách diễn giải có thể là:

1. Kết nối bắt đầu với `cwnd` nhỏ.
2. Trong Slow Start, ACK đến đều khiến `cwnd` tăng nhanh.
3. `cwnd` đạt `ssthresh`, sender chuyển sang Congestion Avoidance.
4. Một số segment bị mất hoặc bị đánh dấu mất; sender retransmit và điều chỉnh cửa sổ.
5. Nếu mất gói được phát hiện bằng RTO, `cwnd` có thể giảm mạnh và Slow Start được khởi động lại.
6. Nếu mất gói được phát hiện bằng duplicate ACK, fast recovery có thể giữ lại nhiều dữ liệu đang lưu thông hơn so với timeout recovery.

Để xác minh, hãy xem capture có retransmission, duplicate ACK hoặc RTO không; đối chiếu RTT và số liệu `cwnd` từ sender. Cũng cần loại trừ `rwnd` nhỏ, ứng dụng gửi không liên tục, CPU giới hạn hoặc shaping ở mạng.

## 12. Quy trình khoanh vùng khi TCP tăng tốc chậm

1. **Xác định thuật toán congestion control:** kiểm tra hệ điều hành và cấu hình của sender.
2. **Lấy trạng thái socket:** quan sát `cwnd`, `ssthresh`, RTT, retransmission và bytes in flight nếu công cụ cung cấp.
3. **Kiểm tra receive window:** xác định `rwnd` có đang nhỏ hơn `cwnd` không.
4. **Bắt gói theo TCP stream:** xem ACK clocking, duplicate ACK, SACK, retransmission và RTO.
5. **Xác định giai đoạn:** so sánh xu hướng tăng cửa sổ nhanh của Slow Start với tăng thận trọng trong Congestion Avoidance.
6. **Xác định sự kiện tắc nghẽn:** tìm mất gói, ECN nếu có, RTT spike và retransmission timeout.
7. **Đối chiếu ứng dụng:** xác nhận sender có đủ dữ liệu để gửi và receiver có đọc kịp không.
8. **Thử thay đổi có kiểm soát:** chỉ điều chỉnh thuật toán hoặc tham số khi đã có số liệu chứng minh nguyên nhân.

| Dấu hiệu | Khả năng | Bước kiểm tra |
|---|---|---|
| `cwnd` tăng nhanh theo ACK rồi tăng chậm hơn | Chuyển từ Slow Start sang Congestion Avoidance | So sánh `cwnd` với `ssthresh` |
| `cwnd` giảm mạnh sau RTO | Sender phản ứng với timeout | Kiểm tra ACK bị mất, RTT và packet loss |
| `cwnd` giảm sau duplicate ACK | Fast retransmit/recovery hoặc thuật toán tương ứng | Xem sequence range, SACK và retransmission |
| `rwnd` nhỏ hơn `cwnd` | Receiver đang giới hạn sender | Kiểm tra tốc độ đọc socket và zero window |
| `cwnd` thấp nhưng không có retransmission rõ | Có thể bị giới hạn bởi thuật toán, ứng dụng hoặc quan sát thiếu | Xem trạng thái kernel, pacing, dữ liệu ứng dụng và capture hai phía |

## 13. Những nhầm lẫn thường gặp

- **“Slow Start làm cửa sổ tăng chậm tuyến tính.”** Trong mô hình lý tưởng, `cwnd` tăng gần gấp đôi mỗi RTT; tăng tuyến tính thường mô tả Congestion Avoidance của Reno.
- **“ssthresh là giới hạn tối đa của cwnd.”** Nó là ngưỡng chuyển giai đoạn, không phải trần cố định.
- **“cwnd được gửi trong TCP header.”** `cwnd` là trạng thái nội bộ của sender; trường Window trong header là advertised receive window.
- **“rwnd và cwnd có cùng mục đích.”** `rwnd` bảo vệ bộ đệm receiver; `cwnd` kiểm soát tắc nghẽn mạng.
- **“Mọi TCP stack đều dùng cùng một quy tắc Reno.”** CUBIC, BBR và các thuật toán khác có cách điều chỉnh riêng.
- **“Mất gói qua duplicate ACK và RTO có cùng phản ứng.”** Timeout thường dẫn đến phản ứng thận trọng hơn; fast recovery có thể duy trì nhiều dữ liệu đang lưu thông hơn.
- **“Một capture đủ để đọc chính xác ssthresh.”** Capture cho thấy hành vi trên dây; cần trạng thái kernel hoặc telemetry để xem biến nội bộ.

## 14. Ghi nhớ

Slow Start tăng `cwnd` theo ACK để dò khả năng của đường truyền từ một cửa sổ khởi đầu nhỏ. Trong điều kiện lý tưởng, cửa sổ tăng gần gấp đôi mỗi RTT. Khi đạt `ssthresh`, TCP chuyển sang Congestion Avoidance và tăng thận trọng hơn. `ssthresh` là ngưỡng chuyển giai đoạn, không phải giới hạn tối đa của cửa sổ.

Khi phát hiện mất gói, TCP điều chỉnh `ssthresh` và `cwnd`. Fast retransmit/fast recovery sau duplicate ACK thường khác với phản ứng mạnh hơn khi RTO hết hạn. Hãy phân biệt `cwnd` với `rwnd`, xem số liệu từ sender và kết hợp capture ACK/retransmission để hiểu vì sao thông lượng thay đổi. Các công thức Reno cổ điển giúp xây dựng trực giác; thuật toán thực tế còn phụ thuộc TCP stack và congestion control đang dùng.
