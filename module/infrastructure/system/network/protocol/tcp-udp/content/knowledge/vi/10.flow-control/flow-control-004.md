# Ứng dụng đọc chậm tác động tới luồng TCP

TCP có cơ chế điều khiển luồng để bảo vệ bộ đệm nhận của máy đích. Khi ứng dụng nhận đọc dữ liệu chậm, dữ liệu đến từ mạng tích lũy trong bộ đệm socket. Khi bộ đệm còn ít chỗ trống, TCP quảng bá receive window (`rwnd`) nhỏ hơn cho peer; nếu bộ đệm đầy, nó có thể quảng bá cửa sổ bằng 0 để yêu cầu peer tạm dừng gửi dữ liệu mới.

Vì vậy, một kết nối TCP có thể vẫn hoạt động, không có mất gói đáng kể, nhưng thông lượng thấp do ứng dụng nhận không tiêu thụ dữ liệu đủ nhanh. Hiểu mối quan hệ giữa tốc độ đọc của ứng dụng, bộ đệm socket và cửa sổ nhận giúp phân biệt vấn đề ở ứng dụng với tắc nghẽn mạng.

Sau bài học, bạn có thể:

- Mô tả đường đi của dữ liệu từ card mạng đến bộ đệm TCP và ứng dụng.
- Giải thích vì sao ứng dụng đọc chậm làm receive window giảm.
- Nhận biết advertised window, zero window và window update trong capture.
- Phân biệt flow control (`rwnd`) với congestion control (`cwnd`).
- Thiết kế backpressure bằng hàng đợi có giới hạn hoặc tạm dừng đọc socket.
- Phân tích trường hợp ứng dụng đọc nhanh vào hàng đợi không giới hạn nhưng xử lý phía sau chậm.
- Dùng Wireshark, `ss`, tcpdump và công cụ hệ điều hành để tìm nguyên nhân thông lượng thấp.
- Phân biệt hành vi TCP với UDP khi bộ đệm nhận bị đầy.

## 1. Đường đi của dữ liệu nhận

Khi một segment TCP đến máy đích, ngăn xếp TCP kiểm tra header, checksum, số thứ tự và trạng thái kết nối. Dữ liệu hợp lệ được đưa vào bộ đệm nhận của socket. Ứng dụng gọi `recv()` hoặc API tương đương để lấy byte ra khỏi bộ đệm đó.

```text
Mạng
  |
  v
TCP trong kernel
  |
  v
Bộ đệm nhận của socket  ---->  recv()  ---->  Ứng dụng xử lý dữ liệu
        |
        +-- nhiều chỗ trống: có thể quảng bá rwnd lớn
        +-- ít chỗ trống: quảng bá rwnd nhỏ
        +-- hết chỗ trống: có thể quảng bá zero window
```

TCP không biết ứng dụng đang làm gì với dữ liệu sau khi `recv()` trả về. Ở tầng vận chuyển, điều quan trọng là ứng dụng có lấy byte ra khỏi bộ đệm nhận hay không. Nếu ứng dụng ngừng đọc, bộ đệm dần đầy và TCP phải giảm lượng dữ liệu cho phép peer gửi thêm.

Trong một kết nối hai chiều, mỗi hướng có bộ đệm nhận và receive window riêng. Nếu client gửi dữ liệu lên server, cửa sổ nhận do server quảng bá sẽ điều chỉnh lượng dữ liệu client có thể gửi theo hướng đó. Việc server đọc chậm dữ liệu từ client không trực tiếp làm cửa sổ nhận của client giảm; chiều ngược lại có trạng thái riêng.

## 2. Vì sao ứng dụng đọc chậm làm rwnd giảm?

Receive window (`rwnd`) là lượng dữ liệu bổ sung mà bên nhận quảng bá có thể tiếp nhận, tính từ byte tiếp theo mà nó đang chờ. TCP đặt thông tin này trong trường Window của các segment gửi về peer, thường là ACK.

Giả sử bộ đệm nhận có dung lượng sử dụng được 64 KB:

1. Ứng dụng đọc đều đặn nên dữ liệu đến được lấy ra khỏi bộ đệm. TCP có thể tiếp tục quảng bá cửa sổ tương đối lớn.
2. Ứng dụng bắt đầu xử lý một tác vụ lâu và không gọi `recv()` trong một khoảng thời gian.
3. Các segment tiếp tục đến, dữ liệu tích lũy trong bộ đệm nhận.
4. Không gian còn trống giảm, nên advertised window có thể thu nhỏ.
5. Nếu bộ đệm đầy, TCP quảng bá Window bằng 0.

```mermaid
flowchart TD
    A[Ứng dụng đọc đều] --> B[Bộ đệm còn chỗ trống]
    B --> C[rwnd đủ lớn]
    C --> D[Ứng dụng xử lý lâu, ngừng recv]
    D --> E[Dữ liệu đến tích lũy trong bộ đệm]
    E --> F{Còn chỗ trống?}
    F -->|Có, nhưng ít| G[rwnd giảm]
    F -->|Không| H[Quảng bá zero window]
    G --> I[Peer giảm lượng dữ liệu đang gửi]
    H --> J[Peer tạm dừng dữ liệu mới]
    J --> K[Ứng dụng đọc và giải phóng bộ đệm]
    I --> K
    K --> L[Window update mở cửa sổ]
```

Khi ứng dụng tiếp tục đọc, bộ đệm có thêm chỗ trống. TCP có thể quảng bá cửa sổ lớn hơn qua một window update. Peer nhận thông tin mới và tiếp tục gửi dữ liệu trong giới hạn được phép.

Việc quảng bá cửa sổ không nhất thiết thay đổi sau từng byte ứng dụng đọc. TCP có thể gom cập nhật để giảm số ACK và chi phí xử lý. Vì vậy, một khoảng ngắn mà window chưa tăng không nhất thiết là lỗi.

## 3. Zero window và cách truyền tiếp tục

Khi bộ đệm nhận không còn chỗ trống, bên nhận có thể quảng bá `Window = 0`. Đây là zero window. Nó yêu cầu peer không gửi thêm dữ liệu mới cho đến khi bên nhận thông báo có chỗ trống trở lại.

Zero window không có nghĩa kết nối TCP đã đóng hoặc bị reset. Hai phía vẫn giữ trạng thái kết nối. Peer có dữ liệu cần gửi sẽ chờ; TCP có thể dùng cơ chế persist và gửi zero-window probe định kỳ để kiểm tra xem cửa sổ đã mở lại chưa. Bên nhận trả lời probe với ACK và giá trị cửa sổ hiện tại.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver / ứng dụng
    S->>R: Các segment dữ liệu
    Note over R: Ứng dụng đọc chậm, bộ đệm gần đầy
    R->>S: ACK, Window nhỏ dần
    R->>S: ACK, Window = 0
    Note over S: Dừng gửi dữ liệu mới
    S->>R: Zero-window probe theo persist timer
    R->>S: ACK, Window = 0
    Note over R: Ứng dụng đọc dữ liệu, bộ đệm có chỗ trống
    R->>S: Window update, Window > 0
    S->>R: Tiếp tục gửi dữ liệu
```

Persist probe giúp tránh tình huống bên gửi và bên nhận chờ nhau vô hạn nếu một window update bị mất. Probe không phải cách vượt qua giới hạn của bên nhận; nó chỉ kiểm tra xem trạng thái cửa sổ đã thay đổi hay chưa.

Nếu zero window chỉ xuất hiện ngắn rồi mở lại, đó có thể là backpressure bình thường. Nếu kéo dài, lặp lại thường xuyên hoặc gây timeout ở ứng dụng, cần kiểm tra tốc độ đọc, xử lý và hàng đợi ở phía nhận.

## 4. Ví dụ định lượng: tốc độ nhận lớn hơn tốc độ đọc

Giả sử một client gửi dữ liệu với tốc độ 100 Mbit/s. Tốc độ đó tương đương khoảng 12,5 MB/s theo đơn vị thập phân. Ứng dụng server chỉ xử lý và đọc socket ở mức 5 MB/s.

Chênh lệch tốc độ là:

\[
12{,}5 - 5 = 7{,}5\text{ MB/s}
\]

Nếu bộ đệm nhận còn 1 MB chỗ trống và không gian trống giảm gần tuyến tính, thời gian để lấp đầy xấp xỉ:

\[
t = \frac{1\text{ MB}}{7{,}5\text{ MB/s}} \approx 0{,}133\text{ s}
\]

Chỉ sau khoảng 133 ms, bộ đệm có thể đầy và TCP bắt đầu quảng bá cửa sổ rất nhỏ hoặc bằng 0. Các con số là ví dụ lý tưởng hóa; thực tế còn phụ thuộc tốc độ gửi thích nghi, RTT, bộ đệm, ACK, xử lý kernel và lượng dữ liệu đang lưu thông.

Điểm cần rút ra là tăng dung lượng bộ đệm chỉ trì hoãn thời điểm đầy. Nếu ứng dụng liên tục đọc chậm hơn tốc độ dữ liệu đến, bộ đệm lớn hơn cuối cùng cũng đầy. Cách xử lý bền vững là cải thiện tốc độ tiêu thụ, điều tiết tốc độ nguồn hoặc tạo backpressure phù hợp.

## 5. Phân biệt rwnd với cwnd

TCP có hai giới hạn độc lập thường cùng chi phối lượng dữ liệu chưa được xác nhận mà sender có thể giữ trên đường truyền:

- **Receive window (`rwnd`):** do receiver quảng bá để bảo vệ bộ đệm nhận. Ứng dụng đọc chậm có thể làm `rwnd` giảm.
- **Congestion window (`cwnd`):** do sender duy trì để kiểm soát tắc nghẽn mạng. Mất gói, RTT và tín hiệu tắc nghẽn có thể khiến `cwnd` thay đổi.

Trong mô hình cơ bản, lượng dữ liệu đang lưu thông không vượt quá giới hạn nhỏ hơn giữa hai cửa sổ:

\[
\text{Flight Size} \leq \min(rwnd, cwnd)
\]

Ví dụ:

| Tình huống | `rwnd` | `cwnd` | Giới hạn chi phối |
|---|---:|---:|---|
| Ứng dụng nhận đọc chậm | 8 KB | 128 KB | `rwnd` |
| Mạng có dấu hiệu tắc nghẽn | 256 KB | 16 KB | `cwnd` |
| Cả receiver và mạng đều có khả năng tốt | 256 KB | 128 KB | `cwnd` |

Nếu capture cho thấy zero window, tăng congestion window không giải quyết được vấn đề vì receiver đang yêu cầu dừng gửi. Nếu `rwnd` còn lớn nhưng thông lượng thấp, hãy xem mất gói, RTT, `cwnd`, băng thông và khả năng xử lý của sender/receiver.

## 6. Ứng dụng đọc chậm và ứng dụng xử lý chậm là hai tình huống khác nhau

Đây là khác biệt quan trọng khi thiết kế server.

### 6.1. Đọc socket chậm

Ứng dụng gọi `recv()` ít hoặc bị chặn lâu giữa các lần đọc. Bộ đệm nhận kernel tích lũy dữ liệu, advertised window giảm và backpressure truyền ngược đến sender qua TCP.

Ví dụ, một worker vừa đọc socket vừa ghi đồng bộ từng khối dữ liệu xuống đĩa. Nếu thao tác ghi mất nhiều thời gian, worker không quay lại `recv()` đủ nhanh. Bộ đệm socket có thể đầy dù mạng vẫn hoạt động tốt.

### 6.2. Đọc nhanh nhưng xử lý phía sau chậm

Ứng dụng có thể đọc socket nhanh rồi đẩy dữ liệu vào hàng đợi nội bộ. Nếu hàng đợi không giới hạn, TCP receive buffer luôn được giải phóng và `rwnd` có thể duy trì lớn, dù worker xử lý dữ liệu phía sau chậm.

Khi đó, backpressure ở tầng TCP không bảo vệ được bộ nhớ của tiến trình. Hàng đợi ứng dụng có thể tăng vô hạn, dẫn đến dùng nhiều RAM, độ trễ xử lý tăng và cuối cùng tiến trình bị quá tải.

Ví dụ:

```text
Socket receive buffer --đọc nhanh--> Queue nội bộ không giới hạn --> Worker chậm
       (luôn trống)                       (tăng liên tục)
       rwnd vẫn lớn                       nguy cơ cạn RAM
```

Giải pháp là dùng hàng đợi có giới hạn và quy định rõ hành vi khi hàng đợi đầy. Nếu queue đầy, luồng đọc có thể chờ, hoặc event loop tạm ngừng theo dõi sự kiện đọc. Khi worker xử lý bớt dữ liệu, ứng dụng tiếp tục đọc. Như vậy backpressure được truyền từ tầng xử lý về socket và cuối cùng đến TCP sender.

## 7. Thiết kế backpressure bằng hàng đợi có giới hạn

Backpressure là cách điều tiết đầu vào khi thành phần phía sau không thể xử lý nhanh bằng tốc độ dữ liệu đến. Với TCP, cơ chế flow control có thể truyền áp lực ngược qua receive window, nhưng ứng dụng vẫn cần quản lý hàng đợi nội bộ.

Một mô hình thường dùng:

1. Một luồng hoặc task chuyên đọc socket.
2. Dữ liệu được đưa vào queue có giới hạn dung lượng.
3. Worker lấy dữ liệu khỏi queue và xử lý.
4. Khi queue đầy, thao tác đưa vào queue chờ; luồng đọc ngừng lấy thêm dữ liệu từ socket.
5. Bộ đệm socket dần đầy, `rwnd` giảm và TCP sender tự điều tiết.
6. Khi worker xử lý xong và queue có chỗ trống, luồng đọc tiếp tục.

Ví dụ Python dùng `queue.Queue` có giới hạn:

```python
import queue
import socket
import threading

work_queue = queue.Queue(maxsize=8)


def reader(conn):
    try:
        while True:
            chunk = conn.recv(64 * 1024)
            if not chunk:
                break
            # put() sẽ chờ nếu queue đã đầy.
            # Trong thời gian chờ, reader không gọi recv() tiếp.
            work_queue.put(chunk)
    finally:
        conn.close()


def worker():
    while True:
        chunk = work_queue.get()
        try:
            process_chunk(chunk)
        finally:
            work_queue.task_done()
```

Đây là ví dụ cấu trúc, cần bổ sung xử lý lỗi, dừng worker, thông báo EOF và quyền sở hữu socket cho ứng dụng thực tế. `recv()` trả về một phần luồng byte, không đảm bảo trùng với một thông điệp ứng dụng; nếu dữ liệu có framing, worker hoặc parser cần ghép byte theo giao thức.

Trong event loop, thay vì block luồng chính ở `queue.put()`, ứng dụng có thể ngừng đăng ký sự kiện đọc khi queue đạt ngưỡng cao (high-water mark), rồi bật đọc lại khi queue giảm xuống ngưỡng thấp (low-water mark). Cách này tránh một kết nối chậm làm chặn event loop xử lý các kết nối khác.

## 8. Khi nào nên điều chỉnh socket receive buffer?

Hệ điều hành cấp bộ đệm nhận cho socket và có thể tự điều chỉnh kích thước theo tải, cấu hình và đặc điểm đường truyền. Ứng dụng cũng có thể yêu cầu kích thước qua `SO_RCVBUF`, nhưng ý nghĩa và giới hạn thực tế khác nhau giữa các hệ điều hành.

Tăng receive buffer có thể hữu ích khi:

- Ứng dụng đọc đều nhưng có những đợt burst ngắn.
- Đường truyền có băng thông cao và RTT lớn, cần đủ dữ liệu được lưu trong khi chờ ACK/đọc.
- Bộ đệm hiện tại quá nhỏ so với nhu cầu và số liệu đo cho thấy receive window thường xuyên giới hạn thông lượng dù ứng dụng có khả năng đọc.

Tăng buffer không phải cách sửa tốt khi ứng dụng xử lý chậm kéo dài. Nó chỉ tăng lượng dữ liệu có thể tích lũy trước khi backpressure xuất hiện, đồng thời tăng mức bộ nhớ có thể bị chiếm bởi nhiều kết nối đồng thời.

### 8.1. Bandwidth-delay product

Bandwidth-delay product (BDP) là lượng dữ liệu tương ứng với băng thông nhân RTT. Đây là một tham chiếu hữu ích để ước lượng lượng dữ liệu cần có trên đường truyền nhằm giữ liên kết bận liên tục:

\[
BDP = Bandwidth \times RTT
\]

Ví dụ, với đường truyền 100 Mbit/s và RTT 40 ms:

\[
BDP = 100\text{ Mbit/s} \times 0{,}04\text{ s}
     = 4\text{ Mbit} \approx 0{,}5\text{ MB}
\]

Để khai thác đường truyền trong điều kiện lý tưởng, cửa sổ hiệu dụng cần đủ lớn để bao phủ BDP, đồng thời sender còn bị giới hạn bởi `cwnd`. Nhưng BDP không thay đổi thực tế rằng ứng dụng nhận phải tiêu thụ dữ liệu. Nếu tốc độ đọc thấp hơn tốc độ đến trong thời gian dài, mọi bộ đệm hữu hạn cuối cùng cũng đầy.

### 8.2. Đọc cấu hình trên Linux

Một số thông số liên quan:

```bash
# Bộ đệm nhận mặc định và giới hạn chung
sysctl net.core.rmem_default
sysctl net.core.rmem_max

# Dải tự điều chỉnh bộ đệm TCP nhận
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_moderate_rcvbuf
```

Các giá trị và hành vi phụ thuộc kernel. Không nên thay đổi sysctl chỉ dựa trên một kết nối; cần đo số lượng socket đồng thời, bộ nhớ, receive window và tốc độ ứng dụng.

## 9. TCP và UDP khi ứng dụng nhận chậm

TCP và UDP phản ứng khác nhau khi ứng dụng không đọc dữ liệu kịp.

| Tình huống | TCP | UDP |
|---|---|---|
| Bộ đệm nhận gần đầy | Quảng bá `rwnd` nhỏ hơn | Không có receive window ở tầng UDP để báo peer |
| Bộ đệm nhận đầy | Có thể quảng bá zero window; sender dừng dữ liệu mới và kiểm tra lại bằng persist | Datagram mới có thể bị loại bỏ khi hàng đợi nhận không còn chỗ |
| Thứ tự và truyền lại | TCP giữ luồng byte đúng thứ tự, retransmit khi cần | UDP không tự sắp xếp hoặc retransmit datagram |
| Điều tiết nguồn | Flow control TCP truyền áp lực ngược đến sender | Ứng dụng hoặc giao thức phía trên phải tự điều tiết |

Với UDP, ứng dụng cần cân nhắc tốc độ gửi, kích thước datagram, khả năng mất dữ liệu và giới hạn bộ đệm. Giao thức ứng dụng có thể gửi feedback, sequence number, giới hạn tốc độ hoặc bỏ dữ liệu cũ. Ví dụ, ứng dụng thoại thời gian thực có thể ưu tiên datagram mới hơn thay vì retransmit dữ liệu đã quá hạn.

UDP socket cũng có receive buffer. Nếu ứng dụng không đọc kịp, datagram có thể bị drop khi hàng đợi đầy. Khác với TCP, UDP không gửi advertised window để yêu cầu peer giảm tốc độ. Nếu cần độ tin cậy hoặc flow control, ứng dụng phải triển khai hoặc dùng một giao thức phía trên có cơ chế đó.

## 10. Quan sát receive window và zero window trong Wireshark

Khi nghi ngờ ứng dụng đọc chậm, bắt lưu lượng ở phía nhận hoặc gần phía nhận để quan sát các ACK do receiver gửi về sender. Các display filter hữu ích:

```text
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.window_full
tcp.window_size == 0
tcp.options.wscale
```

Tên một số trường phân tích có thể khác theo phiên bản Wireshark. Có thể chọn ACK trong Packet Details và mở phần TCP để xem:

- Window field thô trong TCP header.
- Calculated window size sau khi áp dụng Window Scale đã thương lượng.
- Các gói zero-window và window update.
- Các zero-window probe từ sender.

Để hiểu đúng hướng, xác định ai là receiver của dữ liệu đang bị chậm. Nếu server gửi dữ liệu xuống client, cửa sổ cần quan sát là window do client quảng bá. Nếu client gửi lên server, hãy xem window do server quảng bá.

Một ACK có Window bằng 0 là bằng chứng receiver đang không quảng bá thêm dung lượng nhận tại thời điểm đó. Nó chưa giải thích vì sao ứng dụng đọc chậm; cần đối chiếu CPU, I/O, worker và hàng đợi ở máy nhận.

## 11. Bắt gói bằng tcpdump

Trên Linux, lưu lưu lượng của dịch vụ để mở bằng Wireshark:

```bash
# Thay địa chỉ và cổng bằng kết nối cần điều tra
sudo tcpdump -nn -i any 'host 198.51.100.30 and tcp port 8080' -s 0 -w slow-reader.pcap

# Xem nhanh TCP flags và trường window
sudo tcpdump -nn -vvv 'host 198.51.100.30 and tcp port 8080'
```

Trong đầu ra tcpdump, trường `win` là giá trị cửa sổ TCP được quảng bá trong header; để diễn giải cửa sổ hiệu dụng, cần xét tùy chọn Window Scale đã thương lượng. Tệp pcap cho phép so sánh window theo thời gian và nhận diện zero-window probe.

Capture tại sender và receiver có thể khác nhau do vị trí bắt gói, NAT, offload hoặc packet batching. Nếu cần biết segment thực sự đến máy nhận khi nào, hãy bắt ở phía nhận hoặc một điểm mạng gần đó.

## 12. Kiểm tra socket và ứng dụng trên hệ điều hành

### 12.1. Linux

`ss` có thể hiển thị thông tin TCP mở rộng và bộ nhớ socket:

```bash
# Thông tin TCP chi tiết và bộ nhớ socket
sudo ss -tinm

# Lọc các kết nối có cổng cục bộ hoặc từ xa là 8080
sudo ss -tinm '( sport = :8080 or dport = :8080 )'
```

Tùy phiên bản kernel và iproute2, đầu ra có thể chứa thông tin như `skmem`, `rcv_space`, `rcv_ssthresh`, RTT, `cwnd` và số byte chưa được xác nhận. Các trường này giúp đánh giá socket và TCP state, nhưng không thay thế capture để xem advertised window thực tế trong từng ACK.

Đối chiếu với ứng dụng:

- Thời gian xử lý giữa hai lần gọi `recv()`.
- Số byte đọc mỗi giây và số byte xử lý xong mỗi giây.
- Độ dài hàng đợi nội bộ và thời gian chờ của worker.
- CPU, disk I/O, lock contention và số worker đang bận.

### 12.2. Windows

PowerShell có thể xác định kết nối và tiến trình sở hữu:

```powershell
Get-NetTCPConnection -LocalPort 8080 |
    Format-Table LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
```

Tra PID để xác định tiến trình:

```powershell
Get-Process -Id 4240
```

`Get-NetTCPConnection` không hiển thị đầy đủ advertised window của từng segment. Dùng Wireshark hoặc công cụ bắt gói tương đương để xem Window, Window Scale, zero window và window update. Performance Monitor và log ứng dụng có thể giúp đối chiếu CPU, bộ nhớ, I/O và độ dài queue.

## 13. Quy trình khoanh vùng khi thông lượng thấp

Khi một kết nối TCP chậm và nghi ngờ receiver đọc không kịp, hãy làm theo thứ tự:

1. **Xác định chiều dữ liệu:** client gửi lên server hay server gửi xuống client? Window do bên nhận của chiều đó quảng bá mới là giá trị cần xem.
2. **Bắt gói tại phía nhận:** kiểm tra advertised window có giảm dần, về 0 rồi mở lại hay không.
3. **Kiểm tra `rwnd` và `cwnd`:** nếu `rwnd` nhỏ/zero, tập trung vào receiver; nếu `rwnd` còn lớn nhưng `cwnd` nhỏ, điều tra congestion control và đường mạng.
4. **Đo tốc độ đọc socket:** xem ứng dụng gọi `recv()` thường xuyên đến mức nào và mất bao lâu để xử lý mỗi chunk.
5. **Kiểm tra queue nội bộ:** nếu queue tăng trong khi `rwnd` vẫn lớn, ứng dụng có thể đang đọc nhanh nhưng xử lý phía sau chậm.
6. **Kiểm tra tài nguyên:** CPU, disk I/O, lock, worker pool, bộ nhớ và số kết nối đồng thời.
7. **Thử backpressure có giới hạn:** dùng bounded queue hoặc tạm dừng đọc khi queue đạt ngưỡng cao.
8. **Đo lại dưới cùng điều kiện:** so sánh throughput, latency, window update, queue depth và lỗi ứng dụng.

| Dấu hiệu | Khả năng | Bước kiểm tra tiếp theo |
|---|---|---|
| Advertised window giảm rồi về 0 | Ứng dụng hoặc bộ đệm nhận không theo kịp | Kiểm tra tốc độ `recv()`, worker, CPU và I/O |
| Zero window kéo dài, sender gửi probe | Receiver chưa giải phóng bộ đệm | Kiểm tra luồng xử lý bị kẹt hoặc ứng dụng không đọc |
| Window mở lại theo từng đợt | Ứng dụng đọc theo batch hoặc xử lý theo đợt | Đo thời gian giữa các lần đọc và kích thước batch |
| `rwnd` lớn nhưng throughput thấp | Có thể bị giới hạn bởi `cwnd`, RTT, loss hoặc sender | Kiểm tra retransmission, RTT và congestion window |
| `rwnd` lớn nhưng queue ứng dụng tăng | Socket được đọc nhanh, consumer phía sau chậm | Giới hạn queue và áp dụng backpressure ở ứng dụng |
| UDP datagram bị drop khi tải tăng | Receive queue đầy hoặc ứng dụng đọc chậm | Kiểm tra buffer, tốc độ đọc và cơ chế điều tiết UDP |

## 14. Những nhầm lẫn thường gặp

- **“TCP chậm chắc chắn do mạng.”** Ứng dụng nhận đọc chậm có thể làm `rwnd` thu hẹp dù đường truyền không mất gói.
- **“Zero window nghĩa là kết nối đã chết.”** Nó cho biết receiver tạm thời không quảng bá chỗ trống; kết nối vẫn có thể tiếp tục khi window mở lại.
- **“Tăng socket buffer luôn giải quyết được.”** Buffer lớn chỉ trì hoãn backpressure nếu tốc độ đọc lâu dài vẫn thấp hơn tốc độ dữ liệu đến.
- **“Đọc socket nhanh nghĩa là xử lý dữ liệu nhanh.”** Ứng dụng có thể đẩy dữ liệu vào queue không giới hạn và làm bộ nhớ tăng dù TCP window vẫn lớn.
- **“rwnd và cwnd là một.”** `rwnd` bảo vệ receiver; `cwnd` điều tiết lượng dữ liệu theo tình trạng mạng.
- **“UDP cũng tự giảm tốc độ khi buffer đầy.”** UDP không có receive window hay flow control tích hợp; datagram có thể bị drop.
- **“Window update xuất hiện ngay sau từng lần recv.”** TCP có thể gom cập nhật cửa sổ để giảm overhead.

## 15. Ghi nhớ

Ứng dụng đọc chậm làm dữ liệu tích lũy trong receive buffer. Khi chỗ trống giảm, TCP quảng bá `rwnd` nhỏ hơn; khi bộ đệm đầy, nó có thể gửi zero window. Sender tạm dừng dữ liệu mới và dùng persist probe để kiểm tra khi nào cửa sổ mở lại. Khi ứng dụng đọc tiếp, window update cho phép luồng dữ liệu tiếp tục.

Hãy phân biệt `rwnd` với `cwnd` và phân biệt đọc socket chậm với xử lý phía sau chậm. Bounded queue hoặc tạm dừng đọc trong event loop giúp truyền backpressure về TCP sender và bảo vệ bộ nhớ ứng dụng. Với UDP, không có flow control ở tầng vận chuyển nên ứng dụng phải tự điều tiết hoặc chấp nhận datagram bị mất khi receive buffer đầy. Khi chẩn đoán, kết hợp capture window, số liệu socket và tốc độ xử lý thực tế ở máy nhận.
