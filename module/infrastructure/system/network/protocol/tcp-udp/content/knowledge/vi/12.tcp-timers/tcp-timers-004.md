# Exponential Backoff khi liên tiếp hết thời gian chờ

TCP dùng retransmission timeout (RTO) để xử lý dữ liệu chưa được xác nhận trong thời gian dự kiến. Khi RTO hết hạn, sender truyền lại dữ liệu chưa được ACK và kéo dài thời gian chờ cho lần tiếp theo. Nếu các lần timeout tiếp tục xảy ra, TCP thường tăng gấp đôi RTO sau mỗi lần hết hạn. Cơ chế này gọi là **exponential backoff**.

Backoff giúp giảm tốc độ retransmission khi đường truyền đang gặp sự cố, tránh việc sender liên tục phát thêm gói vào một mạng có thể đang tắc nghẽn hoặc không phản hồi. Đổi lại, thời gian chờ có thể tăng nhanh, khiến ứng dụng phải đợi lâu trước khi TCP phục hồi hoặc báo lỗi. Vì vậy, cần phân biệt RTO của TCP với timeout của ứng dụng và chính sách retry ở tầng nghiệp vụ.

Sau bài học, bạn có thể:

- Giải thích vai trò của RTO và vì sao TCP dùng exponential backoff.
- Mô tả cách RTO được ước lượng từ SRTT và RTTVAR.
- Tính chuỗi thời gian chờ khi liên tiếp xảy ra retransmission timeout.
- Phân biệt timeout-based retransmission với fast retransmit do duplicate ACK.
- Giải thích Karn's algorithm và cách timestamp hỗ trợ đo RTT khi có retransmission.
- Phân biệt TCP RTO với application timeout, keepalive và persist timer.
- Điều tra timeout lặp lại bằng Wireshark, tcpdump, `ss`, `nstat` và công cụ hệ điều hành.

## 1. RTO giải quyết tình huống nào?

TCP đánh số byte và dùng ACK để xác nhận dữ liệu đã đến liên tục ở đầu nhận. Khi sender gửi dữ liệu nhưng chưa nhận được ACK, nó cần một bộ định thời để tránh chờ vô hạn. RTO là khoảng thời gian sender chờ trước khi xem dữ liệu chưa được xác nhận là có thể đã mất và thực hiện retransmission.

RTO cần cân bằng hai mục tiêu:

- Nếu RTO quá ngắn, sender có thể retransmit khi gói hoặc ACK chỉ đang bị trễ. Điều này tạo retransmission không cần thiết và có thể khiến congestion control giảm tốc độ.
- Nếu RTO quá dài, sender phục hồi chậm khi segment thực sự bị mất.

TCP ước lượng RTT từ các lần gửi và ACK trước đó để chọn RTO thích hợp. Vì độ trễ mạng thay đổi, RTO không phải một hằng số cố định cho mọi kết nối hoặc mọi thời điểm.

## 2. RTO được tính từ SRTT và RTTVAR

Hai đại lượng quan trọng trong ước lượng RTO:

- **SRTT (Smoothed Round-Trip Time):** ước lượng RTT đã được làm mượt qua nhiều mẫu.
- **RTTVAR (RTT Variation):** ước lượng mức biến động của RTT.

Theo thuật toán RTO kinh điển trong RFC 6298, sau khi có mẫu RTT đầu tiên `R`:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Trong đó `G` là độ phân giải của đồng hồ/bộ định thời. Với các mẫu tiếp theo, thuật toán cập nhật RTTVAR bằng sai khác giữa mẫu RTT mới và SRTT cũ, rồi cập nhật SRTT:

\[
RTTVAR = (1-\beta)RTTVAR + \beta |SRTT - R|
\]

\[
SRTT = (1-\alpha)SRTT + \alpha R
\]

Giá trị thường dùng trong thuật toán là \(\alpha=1/8\) và \(\beta=1/4\). Sau đó RTO được tính lại từ SRTT và RTTVAR, có áp dụng giới hạn tối thiểu/tối đa theo đặc tả và triển khai.

RTTVAR giúp RTO có thêm khoảng đệm khi RTT dao động. Nếu RTT thay đổi đột ngột, SRTT không thể lập tức phản ánh toàn bộ mức tăng; thành phần biến động giúp giảm khả năng timeout quá sớm.

## 3. Exponential backoff khi RTO liên tiếp hết hạn

Khi RTO hết hạn, TCP retransmit segment sớm nhất còn chưa được xác nhận và tăng gấp đôi RTO cho lần chờ tiếp theo. Nếu tiếp tục timeout, RTO lại được nhân đôi, thường đến một giới hạn trên do TCP stack quy định.

Ví dụ minh họa nếu RTO ban đầu là 1 giây:

| Lần chờ | Khoảng chờ trước lần retransmission tiếp theo | Tổng thời gian đã chờ xấp xỉ |
|---|---:|---:|
| Ban đầu | 1 giây | 1 giây |
| Timeout thứ nhất | 2 giây | 3 giây |
| Timeout thứ hai | 4 giây | 7 giây |
| Timeout thứ ba | 8 giây | 15 giây |
| Timeout thứ tư | 16 giây | 31 giây |

```text
RTO:       1s      2s          4s                  8s
           |-------|-----------|-------------------|
Sự kiện:  gửi    timeout     timeout             timeout
                  retransmit  retransmit          retransmit
```

Các con số chỉ minh họa quy luật nhân đôi. RTO khởi đầu, giá trị tối thiểu, giới hạn tối đa, số lần retransmission và thời điểm ứng dụng nhận lỗi phụ thuộc hệ điều hành, loại kết nối và cấu hình. Không nên giả định mọi hệ thống luôn bắt đầu ở đúng 1 giây hoặc luôn dừng sau cùng một số lần thử.

### 3.1. Vì sao nhân đôi thay vì chờ cùng một khoảng?

Nếu sender cứ retransmit mỗi 1 giây trong lúc peer hoặc đường mạng không phản hồi, nó có thể tiếp tục tạo tải trong một tình huống đã có dấu hiệu bất thường. Exponential backoff làm các lần thử thưa dần:

- Giảm lượng retransmission khi đường truyền không thể phản hồi.
- Cho router, peer và đường mạng thêm thời gian phục hồi.
- Hạn chế nhiều sender cùng retransmit dồn dập khi có sự cố diện rộng.
- Giảm nguy cơ làm tình trạng tắc nghẽn nặng hơn.

Backoff không khắc phục nguyên nhân mất kết nối. Nó chỉ điều chỉnh nhịp thử lại để TCP không tiếp tục phát quá dày khi chưa nhận được phản hồi.

## 4. Một chuỗi timeout diễn ra như thế nào?

Giả sử client gửi một segment đến server nhưng không nhận được ACK. Có thể segment bị mất, ACK bị mất hoặc đường truyền đang bị gián đoạn.

```mermaid
sequenceDiagram
    participant C as TCP sender
    participant N as Mạng
    participant S as TCP receiver
    C->>N: Segment dữ liệu
    Note over N: Segment hoặc ACK có thể bị mất
    N--xS: Segment không đến receiver
    Note over C: RTO hết hạn
    C->>N: Retransmit segment (RTO x 2 cho lần chờ kế)
    N--xS: Vẫn không có phản hồi
    Note over C: RTO tiếp tục hết hạn và backoff
    C->>N: Retransmit lại
    S-->>C: ACK khi đường truyền phục hồi
    Note over C,S: Sender tiếp tục truyền theo trạng thái TCP mới
```

Khi ACK cuối cùng đến, sender cập nhật trạng thái xác nhận và tiếp tục truyền dữ liệu. Nếu các lần thử vượt quá chính sách retry của TCP hoặc thời hạn chờ của ứng dụng, kết nối có thể bị báo lỗi. Chính sách dừng thử không giống nhau trên mọi hệ điều hành.

TCP thường retransmit dữ liệu chưa được xác nhận theo sequence number. Nếu một segment lớn đã bị chia thành nhiều phần hoặc có SACK, sender có thể chọn cách retransmit phù hợp với trạng thái nhận; không nên giả định mọi stack luôn gửi lại đúng nguyên gói ban đầu.

## 5. Karn's algorithm và mẫu RTT sau retransmission

Khi một segment bị retransmit, sender có thể nhận ACK nhưng không biết ACK đó xác nhận bản gửi đầu hay bản retransmit. Vì thế, nếu không có cách phân biệt, mẫu RTT đo được là mơ hồ.

**Karn's algorithm** tránh lấy mẫu RTT từ segment đã retransmit. Sender chỉ cập nhật ước lượng RTT từ những lần truyền mà có thể xác định rõ ACK tương ứng với lần gửi nào. Điều này tránh đưa một mẫu thời gian không đáng tin vào SRTT và RTTVAR.

TCP Timestamp option có thể giúp phân biệt trong một số trường hợp bằng cách echo timestamp của dữ liệu nhận được. Khi cơ chế timestamp phù hợp được sử dụng, sender có thêm thông tin để đo RTT dù đã retransmit. Cách xử lý chi tiết phụ thuộc TCP stack và thuật toán RTT.

Karn's algorithm liên quan đến độ chính xác của RTT estimation; nó không thay thế exponential backoff. Hai cơ chế phối hợp: backoff điều chỉnh khoảng chờ sau timeout, còn Karn tránh cập nhật RTT bằng mẫu mơ hồ.

## 6. RTO timeout khác fast retransmit

TCP có thể phát hiện mất dữ liệu trước khi RTO hết hạn nếu receiver gửi duplicate ACK hoặc SACK cho biết các đoạn phía sau đã đến nhưng còn khoảng trống.

| Cơ chế | Tín hiệu | Hành vi điển hình |
|---|---|---|
| Fast retransmit | Đủ duplicate ACK hoặc bằng chứng mất gói theo SACK/thuật toán hiện đại | Retransmit sớm mà không cần chờ RTO |
| RTO retransmission | Không có ACK phù hợp trong thời gian RTO | Retransmit dữ liệu chưa xác nhận và backoff RTO |

Fast retransmit thường phục hồi nhanh hơn khi có đủ dữ liệu phía sau tạo duplicate ACK. Nếu segment cuối của một burst bị mất và không có segment mới đến để tạo ACK lặp, sender có thể phải chờ RTO hoặc dùng cơ chế probe/phát hiện mất gói khác.

Khi RTO hết hạn, TCP thường xem đây là tín hiệu mạnh rằng đường truyền có vấn đề và có thể giảm congestion window mạnh hơn so với fast recovery. Vì vậy, RTO kéo dài có thể ảnh hưởng rõ đến throughput.

## 7. Phân biệt RTO với các bộ định thời TCP khác

TCP có nhiều bộ định thời phục vụ các mục đích khác nhau. Không phải mọi lần chờ đều dùng exponential RTO backoff.

| Bộ định thời/cơ chế | Mục đích | Có phải RTO backoff cho dữ liệu chưa ACK? |
|---|---|---|
| Retransmission timer (RTO) | Phát hiện dữ liệu chưa được xác nhận có thể đã mất | Có |
| Persist timer | Kiểm tra cửa sổ nhận bằng 0 đã mở lại chưa | Không; dùng zero-window probe theo cơ chế persist riêng |
| Keepalive timer | Kiểm tra peer trên kết nối nhàn rỗi còn phản hồi không | Không; cấu hình và nhịp probe riêng |
| Delayed ACK timer | Cho receiver một khoảng ngắn để gom ACK | Không |
| TIME-WAIT timer | Giữ trạng thái sau đóng kết nối để xử lý segment cũ và FIN retransmission | Không phải RTO dữ liệu thông thường |

Ví dụ, nếu receiver quảng bá zero window, sender có thể dừng dữ liệu mới và dùng persist probe. Đây không phải tình huống sender đang chờ ACK cho một segment dữ liệu bình thường bị mất. Không nên diễn giải mọi probe định kỳ là retransmission timeout.

## 8. TCP RTO và timeout của ứng dụng

Ứng dụng thường đặt timeout cho thao tác kết nối, đọc, ghi hoặc toàn bộ yêu cầu. Những timeout này hoạt động ở tầng ứng dụng hoặc API socket, trong khi RTO được quản lý bên trong TCP stack.

Ví dụ:

- TCP có thể đang backoff và vẫn tiếp tục retransmit ở nền.
- Timeout đọc của ứng dụng có thể hết hạn trước khi TCP kết thúc việc retransmit.
- Ứng dụng có thể hủy socket khi deadline hết, khiến kết nối đóng trong khi TCP vẫn còn dữ liệu chưa được xác nhận.
- Một thư viện HTTP có thể retry request trên kết nối mới, dù TCP của kết nối cũ vẫn đang xử lý timeout.

Do đó, cần thiết kế timeout theo tầng:

1. **Connect timeout:** giới hạn thời gian thiết lập kết nối TCP hoặc kết nối ở tầng cao hơn.
2. **Read/write timeout:** giới hạn thời gian một thao tác I/O chờ dữ liệu hoặc khả năng ghi.
3. **Request deadline:** giới hạn tổng thời gian xử lý một yêu cầu nghiệp vụ, bao gồm retry và các bước nội bộ.
4. **TCP retry policy:** do hệ điều hành điều khiển, quyết định thời gian tiếp tục retransmit trước khi báo lỗi.

Không nên đặt application timeout dài hơn vô hạn chỉ vì TCP đang tiếp tục thử. Cũng không nên đặt timeout quá ngắn khiến ứng dụng liên tục hủy kết nối trong khi mạng chỉ đang có RTT cao tạm thời.

## 9. Retry ở tầng ứng dụng có thể khuếch đại backoff

Nếu ứng dụng retry request mỗi khi timeout, trong khi TCP của kết nối cũ cũng đang retransmit, hệ thống có thể tạo nhiều hoạt động trùng lặp. Khi nhiều client cùng timeout và retry đồng thời, tải có thể tăng đột ngột đúng lúc server hoặc mạng đang suy giảm.

Ví dụ, một API client đặt deadline 2 giây rồi retry ngay ba lần. Nếu server đang quá tải, các request mới có thể đến dồn dập, trong khi các kết nối cũ vẫn còn trạng thái và dữ liệu chưa được xác nhận.

Các nguyên tắc giảm retry storm:

- Dùng deadline tổng thể thay vì retry vô hạn.
- Dùng exponential backoff ở tầng ứng dụng nếu giao thức cho phép, thường kết hợp jitter ngẫu nhiên để các client không retry đồng thời.
- Giới hạn số lần retry và tổng thời gian retry.
- Chỉ retry lỗi có khả năng tạm thời; không retry lỗi xác thực hoặc yêu cầu sai định dạng.
- Dùng idempotency key hoặc request ID cho thao tác có tác động để tránh xử lý trùng.
- Giới hạn concurrency và áp dụng circuit breaker khi dịch vụ đích liên tục không đáp ứng.

Backoff ở ứng dụng và backoff trong TCP là hai lớp độc lập. Nếu cả hai cùng hoạt động, tổng thời gian chờ có thể dài hơn dự tính. Hãy log thời gian của từng lần retry và nguyên nhân để tránh nhầm một lần retry ứng dụng với TCP retransmission.

## 10. Ví dụ tính tổng thời gian chờ

Giả sử một TCP sender bắt đầu với RTO 1 giây và liên tiếp timeout bốn lần. Nếu không xét giới hạn trên, các khoảng chờ là 1, 2, 4 và 8 giây. Tổng thời gian từ lần gửi đầu đến sau bốn khoảng chờ là:

\[
T = 1 + 2 + 4 + 8 = 15\text{ giây}
\]

Nếu có giới hạn RTO tối đa, các khoảng chờ sau khi đạt giới hạn sẽ không tiếp tục tăng gấp đôi. Ngoài ra, TCP có thể dừng retransmission trước hoặc sau mốc này tùy chính sách của hệ điều hành và loại kết nối.

Nếu application deadline chỉ là 5 giây, ứng dụng có thể timeout và đóng socket trước khi TCP hoàn tất bốn lần chờ. Điều này không có nghĩa TCP đã thử đủ bốn lần; cần xem log ứng dụng và trạng thái kernel để biết thao tác nào kết thúc trước.

## 11. Quan sát retransmission timeout trong Wireshark

Các display filter hữu ích:

```text
tcp.analysis.retransmission
tcp.analysis.rto
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
tcp.flags.reset == 1
```

Khi phân tích:

1. Chọn đúng TCP stream và chiều truyền.
2. Tìm segment có sequence range chưa được xác nhận.
3. Đo khoảng thời gian từ lần gửi đến retransmission tiếp theo.
4. So sánh các khoảng chờ liên tiếp xem có xu hướng tăng theo cấp số nhân hay không.
5. Kiểm tra duplicate ACK/SACK để xem có fast retransmit trước RTO hay không.
6. Xem ACK có đến ngay sau retransmission không; bản gốc có thể chỉ bị trễ hoặc ACK bị mất.
7. Kiểm tra FIN/RST hoặc việc ứng dụng đóng socket để xác định kết nối kết thúc vì lý do nào.

Wireshark suy luận RTO từ capture và có thể không biết chính xác bộ định thời nội bộ của kernel. Capture thiếu gói, offload, điểm bắt không phù hợp hoặc ACK bất đối xứng có thể làm nhãn phân tích không đầy đủ. Hãy đối chiếu capture ở cả sender và receiver khi có thể.

## 12. Bắt gói bằng tcpdump

Trên Linux, lưu lưu lượng của kết nối để phân tích thời điểm retransmission:

```bash
# Thay địa chỉ và cổng bằng kết nối cần điều tra
sudo tcpdump -nn -i any 'host 198.51.100.60 and tcp port 443' -s 0 -w tcp-rto-backoff.pcap

# Xem nhanh sequence number, ACK, flags và timestamp
sudo tcpdump -nn -S -tttt -vvv 'host 198.51.100.60 and tcp port 443'
```

`-tttt` hiển thị timestamp dễ đối chiếu giữa các gói; `-S` hiển thị sequence number tuyệt đối. Mở pcap bằng Wireshark để so sánh sequence range và thời gian retransmission.

Nếu có thể, bắt đồng thời ở client và server. Nếu sender retransmit nhưng receiver đã nhận bản gốc trước đó, capture phía nhận sẽ giúp xác nhận retransmission giả hoặc ACK bị mất trên đường về.

## 13. Kiểm tra số liệu TCP trên Linux và Windows

### 13.1. Linux

`ss -ti` hiển thị thông tin TCP mở rộng của socket:

```bash
# Xem trạng thái TCP và thông tin retransmission/RTT
ss -ti

# Lọc các kết nối đến hoặc đi qua cổng 443
ss -ti '( sport = :443 or dport = :443 )'
```

Tùy kernel và iproute2, đầu ra có thể có `rto`, `rtt`, `rttvar`, `retrans`, `cwnd` và các bộ đếm khác. Đây là thông tin hữu ích để xem RTO hiện tại và trạng thái kết nối; không phải mọi phiên bản đều hiển thị cùng trường.

Có thể xem bộ đếm TCP tổng hợp:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpActiveOpens|TcpAttemptFails'
```

Các bộ đếm thường là tổng của network namespace hoặc hệ thống, không xác định riêng một kết nối. Hãy ghi giá trị trước và sau khoảng đo để so sánh mức tăng.

### 13.2. Windows

```powershell
# Thống kê TCP tổng hợp
netstat -s -p tcp

# Xem các kết nối TCP và PID
Get-NetTCPConnection |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

`netstat -s` cung cấp thống kê tổng hợp, còn `Get-NetTCPConnection` cho biết trạng thái socket. Để phân tích thời điểm từng retransmission và khoảng cách giữa các lần gửi, dùng Wireshark hoặc công cụ bắt gói tương đương.

## 14. Những tình huống dễ nhầm

| Quan sát | Có thể là | Cần kiểm tra |
|---|---|---|
| Các lần retransmission cách nhau ngày càng xa | Exponential RTO backoff | Timestamp, sequence range và RTO của socket |
| Retransmission sau một nhóm duplicate ACK | Fast retransmit, không phải RTO | ACK/SACK và thời điểm retransmission |
| SYN được gửi lại với khoảng cách tăng dần | Timeout khi thiết lập kết nối | SYN/SYN-ACK, listener, firewall và connect timeout |
| Probe định kỳ khi Window bằng 0 | Persist timer | Advertised window và window update |
| Ứng dụng báo timeout nhưng TCP còn kết nối | Application deadline ngắn hơn retry policy TCP | Log ứng dụng, socket state và capture |
| Nhiều request mới xuất hiện sau một đợt timeout | Retry ở tầng ứng dụng | Request ID, idempotency và lịch retry |

Một sự cố có thể gồm nhiều cơ chế cùng lúc. Ví dụ, RTO backoff làm kết nối cũ chờ lâu, trong khi thư viện ứng dụng mở kết nối mới và retry. Khi đó, chỉ nhìn số retransmission không đủ để giải thích tải tăng; cần ghép log request với TCP stream tương ứng.

## 15. Quy trình khoanh vùng khi liên tiếp hết RTO

1. **Xác định kết nối:** lấy bộ bốn IP/cổng, PID và chiều truyền bị ảnh hưởng.
2. **Kiểm tra trạng thái socket:** xem `rto`, `rtt`, `rttvar`, retransmission và trạng thái TCP nếu công cụ hỗ trợ.
3. **Bắt gói hai phía:** xác định segment hoặc ACK bị mất, bị trễ hay bị chặn.
4. **Tính khoảng chờ:** so sánh thời điểm retransmission để xác nhận backoff và giới hạn RTO.
5. **Phân biệt fast retransmit:** kiểm tra duplicate ACK/SACK có kích hoạt retransmission trước khi RTO hết hạn không.
6. **Kiểm tra đường mạng:** route, firewall, NAT, packet loss, queueing, MTU và khả năng phản hồi của peer.
7. **Đối chiếu tầng ứng dụng:** connect/read/write timeout, deadline, retry, request ID và log server.
8. **Đánh giá tác động:** xem congestion window, throughput và số kết nối mới có tăng bất thường không.
9. **Khắc phục theo nguyên nhân:** sửa đường truyền, listener hoặc quá tải; điều chỉnh timeout chỉ khi số liệu chứng minh cấu hình không phù hợp.

## 16. Những nhầm lẫn thường gặp

- **“TCP luôn retransmit mỗi giây.”** RTO được ước lượng theo RTT/RTTVAR và được backoff khi timeout liên tiếp.
- **“Exponential backoff tăng vô hạn.”** TCP stack thường có giới hạn RTO và chính sách dừng retransmission; giá trị phụ thuộc triển khai.
- **“Mọi retransmission đều do RTO.”** Fast retransmit hoặc thuật toán phát hiện mất gói khác có thể retransmit trước khi timer hết hạn.
- **“RTO và application timeout là một.”** RTO thuộc TCP stack; application timeout do ứng dụng hoặc thư viện đặt.
- **“Karn's algorithm là cách nhân đôi RTO.”** Karn tránh lấy mẫu RTT mơ hồ từ segment đã retransmit; backoff là cơ chế điều chỉnh timer riêng.
- **“Zero-window probe là retransmission dữ liệu bị mất.”** Persist probe kiểm tra cửa sổ nhận bằng 0, không phải RTO thông thường.
- **“Tăng timeout luôn sửa được kết nối.”** Nó có thể chỉ kéo dài thời gian chờ và che nguyên nhân như firewall chặn hoặc server không lắng nghe.
- **“Retry request ở ứng dụng tương đương TCP retransmission.”** Retry ứng dụng thường là yêu cầu mới, có thể tạo tác động nghiệp vụ trùng nếu không có idempotency.

## 17. Ghi nhớ

RTO cho TCP biết khi nào cần retransmit dữ liệu chưa được xác nhận. Khi timeout liên tiếp, sender thường nhân đôi RTO sau mỗi lần retransmission, có giới hạn theo TCP stack. Cơ chế này giảm nhịp gửi khi mạng không phản hồi nhưng làm thời gian phục hồi kéo dài. RTO được ước lượng từ SRTT và RTTVAR; Karn's algorithm tránh lấy mẫu RTT mơ hồ sau retransmission.

Hãy phân biệt RTO với fast retransmit, persist timer, keepalive và timeout của ứng dụng. Khi điều tra, đo khoảng cách giữa các lần gửi lại, kiểm tra ACK/SACK, capture ở hai đầu và đối chiếu trạng thái socket với log retry. Exponential backoff bảo vệ mạng khỏi retransmission quá dày; nó không thay thế deadline, idempotency hay việc sửa nguyên nhân mất kết nối.
