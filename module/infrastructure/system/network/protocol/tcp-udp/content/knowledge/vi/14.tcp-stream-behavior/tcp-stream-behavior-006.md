# Tương tác giữa Nagle, gói nhỏ và Delayed ACK

TCP cung cấp một luồng byte liên tục, không giữ ranh giới giữa các lần `write()` của ứng dụng. Khi ứng dụng ghi nhiều mẩu dữ liệu nhỏ, TCP có thể gom chúng trước khi phát để giảm số segment và chi phí header. **Nagle's algorithm** là một cơ chế phổ biến nhằm hạn chế việc gửi liên tiếp các segment TCP quá nhỏ khi vẫn còn dữ liệu chưa được xác nhận.

Ở phía nhận, **Delayed ACK** cho phép TCP trì hoãn một ACK trong thời gian ngắn để có cơ hội xác nhận nhiều dữ liệu bằng một ACK hoặc ghép ACK vào segment dữ liệu gửi ngược chiều. Hai cơ chế đều nhằm giảm overhead, nhưng khi kết hợp với một ứng dụng gửi các mẩu dữ liệu nhỏ theo từng bước, chúng có thể tạo ra khoảng chờ đáng kể.

Hiện tượng này thường gặp trong giao thức tương tác kiểu gửi một phần lệnh, chờ xử lý rồi gửi tiếp, hoặc ứng dụng gửi header và payload bằng nhiều lần ghi nhỏ. Hiểu đúng tương tác giúp xác định khi nào cần gom dữ liệu ở ứng dụng, khi nào cân nhắc `TCP_NODELAY`, và cách xác minh bằng packet capture.

Sau bài học, bạn có thể:

- Giải thích Nagle's algorithm và điều kiện TCP giữ lại dữ liệu nhỏ.
- Mô tả Delayed ACK và lý do receiver không phải lúc nào cũng ACK ngay từng segment.
- Phân tích chuỗi sự kiện khiến Nagle kết hợp Delayed ACK làm tăng độ trễ.
- Phân biệt tối ưu hóa gói nhỏ với việc TCP giữ nguyên ranh giới message.
- Chọn giữa batching, `TCP_NODELAY` và các cơ chế gom dữ liệu phù hợp.
- Quan sát delayed ACK, segment nhỏ và khoảng dừng trong Wireshark/tcpdump.
- Tránh các thay đổi cấu hình làm tăng số packet hoặc gây tác động phụ cho ứng dụng khác.

## 1. Vì sao ứng dụng tạo nhiều segment nhỏ?

Một ứng dụng có thể gọi `send()` hoặc `write()` nhiều lần với dữ liệu rất nhỏ. Ví dụ, một client gửi từng phần của một lệnh tương tác:

```python
sock.sendall(b"GET ")
sock.sendall(b"/status ")
sock.sendall(b"HTTP/1.1\r\n")
```

Ba lần ghi này không nhất thiết tạo ra ba segment TCP. TCP là byte stream; kernel có thể gom byte trong send buffer, chia dữ liệu theo MSS, pacing và trạng thái kết nối. Tuy nhiên, nếu dữ liệu được gửi thành nhiều segment nhỏ, tỷ lệ header so với payload tăng và receiver phải xử lý nhiều packet hơn.

Một segment TCP thường mang header TCP và header IP bên cạnh payload. Với payload chỉ vài byte, phần overhead có thể lớn hơn dữ liệu ứng dụng. Nhiều packet nhỏ cũng làm tăng số lần xử lý interrupt, protocol stack, ACK và bookkeeping, tùy phần cứng và offload.

Nagle và Delayed ACK là hai cơ chế giảm overhead ở hai đầu khác nhau:

- Nagle điều tiết việc sender phát thêm segment nhỏ khi còn dữ liệu chưa được ACK.
- Delayed ACK giúp receiver tránh phát ACK ngay lập tức cho mọi segment, nếu có thể xác nhận thêm dữ liệu hoặc ghép ACK vào dữ liệu gửi ngược.

## 2. Nagle's algorithm hoạt động thế nào?

Nagle được thiết kế để hạn chế các segment nhỏ liên tiếp. Cách diễn giải thực dụng:

1. Nếu không còn dữ liệu chưa được ACK, sender có thể phát một mẩu dữ liệu nhỏ đầu tiên.
2. Nếu vẫn còn dữ liệu chưa được ACK và ứng dụng tiếp tục ghi một mẩu nhỏ, TCP thường giữ mẩu đó trong send buffer.
3. Khi ACK xác nhận dữ liệu đang chờ, sender có thể phát phần dữ liệu đã gom.
4. Nếu lượng dữ liệu tích lũy đủ để tạo một segment cỡ MSS, TCP có thể phát segment đầy đủ mà không cần chờ ACK cho mẩu nhỏ trước đó.

MSS (Maximum Segment Size) là lượng dữ liệu TCP tối đa trong một segment theo thông số đã thương lượng, không tính header IP/TCP cơ bản. Điều kiện gửi thực tế còn chịu ảnh hưởng của congestion window, receive window, pacing và trạng thái socket.

Nagle không có nghĩa TCP luôn chờ đủ MSS. Nó chủ yếu hạn chế việc phát một segment nhỏ mới khi còn dữ liệu đã gửi nhưng chưa được xác nhận. Nếu đường truyền rảnh và không có dữ liệu outstanding, segment nhỏ đầu tiên vẫn có thể được gửi ngay.

### 2.1. Ví dụ đơn giản

Giả sử ứng dụng gửi 20 byte, sau đó nhanh chóng gửi thêm 30 byte. MSS của kết nối lớn hơn nhiều so với 50 byte:

- Lần ghi đầu có thể được gửi thành segment nhỏ vì chưa có dữ liệu outstanding.
- Lần ghi thứ hai đến khi segment đầu chưa được ACK có thể được giữ lại.
- Khi ACK của segment đầu đến, TCP phát phần 30 byte đang chờ.

Nếu ACK đến nhanh, thời gian chờ nhỏ. Nếu receiver dùng Delayed ACK và chưa có lý do gửi ACK ngay, lần ghi thứ hai có thể phải chờ timer ACK hoặc một sự kiện khác.

## 3. Delayed ACK hoạt động thế nào?

ACK cộng dồn của TCP cho biết byte tiếp theo mà receiver đang chờ. Receiver không nhất thiết phải gửi một ACK riêng ngay sau từng segment. Delayed ACK cho phép trì hoãn ACK trong thời gian ngắn để:

- Có thể xác nhận nhiều segment bằng một ACK.
- Ghép ACK vào một segment dữ liệu gửi ngược chiều (piggyback ACK).
- Giảm số packet chỉ mang ACK và giảm chi phí xử lý.

Một triển khai TCP thường có thể gửi ACK sớm khi nhận đủ dữ liệu theo ngưỡng, khi nhận segment ngoài thứ tự hoặc khi cần báo khoảng trống. Nếu chưa có dữ liệu ngược chiều và chưa có lý do ACK ngay, nó có thể đợi một khoảng ngắn. Các ngưỡng và timer cụ thể thay đổi theo hệ điều hành, phiên bản TCP stack và điều kiện kết nối.

Delayed ACK không có nghĩa receiver bỏ xác nhận dữ liệu. ACK vẫn phải được gửi trong giới hạn hợp lý theo đặc tả TCP và chính sách của stack. Receiver cũng có thể ACK ngay thay vì chờ, chẳng hạn khi nhận dữ liệu ngoài thứ tự hoặc khi có dữ liệu cần gửi ngược lại.

## 4. Khi Nagle kết hợp Delayed ACK gây thêm độ trễ

Vấn đề xuất hiện khi sender có dữ liệu nhỏ đang chờ Nagle, còn receiver trì hoãn ACK cho segment trước đó. Sender cần ACK để phát phần dữ liệu nhỏ tiếp theo; receiver lại đang đợi thêm dữ liệu hoặc hết delayed-ACK timer mới gửi ACK.

Ví dụ ứng dụng tương tác gửi một thông điệp thành hai lần ghi:

1. Client ghi phần đầu 20 byte. TCP phát segment đầu tiên.
2. Client ghi phần tiếp theo 20 byte khi segment đầu chưa được ACK.
3. Nagle giữ phần 20 byte thứ hai trong send buffer.
4. Server nhận segment đầu. Delayed ACK chờ thêm dữ liệu hoặc dữ liệu gửi ngược chiều để ghép ACK.
5. Không có dữ liệu tiếp theo đến server vì client đang chờ ACK để phát phần thứ hai.
6. Khi delayed-ACK timer hết hạn, server gửi ACK; client nhận ACK và phát dữ liệu đang chờ.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Segment nhỏ A (20 byte)
    Note over C: A chưa được ACK
    C->>C: Ứng dụng ghi thêm 20 byte B
    Note over C: Nagle giữ B trong send buffer
    Note over S: Delayed ACK chờ thêm dữ liệu hoặc timer
    S->>C: ACK cho A sau một khoảng chờ
    C->>S: Segment nhỏ B
```

Đây là một dạng tương tác gây trễ, đôi khi được gọi là Nagle/Delayed ACK interaction. Nó không phải deadlock thực sự: delayed ACK timer cuối cùng sẽ kích hoạt ACK hoặc một sự kiện khác khiến ACK được gửi. Nhưng với giao thức cần phản hồi nhanh, một khoảng chờ vài chục đến vài trăm mili giây có thể dễ nhận thấy.

Không phải mọi kết nối đều gặp hiện tượng này. Kết quả phụ thuộc kích thước và thời điểm ghi, trạng thái dữ liệu outstanding, cách receiver ACK, RTT, delayed-ACK timer, piggyback ACK và các tối ưu hóa trong TCP stack.

## 5. Tình huống minh họa theo thời gian

Giả sử RTT mạng là 30 ms và delayed-ACK timer của receiver trong tình huống minh họa là 100 ms. Đây là con số ví dụ, không phải giá trị mặc định chung.

| Thời điểm | Client | Server |
|---:|---|---|
| 0 ms | Gửi segment A, 20 byte | — |
| 2 ms | Ghi thêm segment B, 20 byte; Nagle giữ lại | — |
| 15 ms | — | Nhận A, bắt đầu chờ delayed ACK |
| 30 ms | Chưa nhận ACK; B vẫn đang chờ | Chưa có dữ liệu khác để ghép ACK |
| 115 ms | — | Timer hết hạn, gửi ACK cho A |
| 130 ms | Nhận ACK, phát B | — |

Trong ví dụ này, dữ liệu B bị chờ lâu hơn nhiều so với RTT. Nếu tắt Nagle, B có thể được phát ngay sau lần ghi thứ hai, dù ACK cho A chưa về. Nếu ứng dụng gom A và B trước khi ghi, có thể gửi một segment chứa 40 byte ngay từ đầu và không tạo khoảng chờ tương tác.

Khi điều tra thực tế, không nên suy ra delayed-ACK timer chỉ từ một khoảng trống trong capture. Hãy kiểm tra segment trước đó, ACK tiếp theo, dữ liệu ngược chiều và capture ở hai đầu để xác định nơi phát sinh thời gian chờ.

## 6. Vì sao TCP_NODELAY có thể giúp?

`TCP_NODELAY` là tùy chọn socket để tắt thuật toán Nagle trên một kết nối TCP. Khi bật, TCP không giữ các lần ghi nhỏ chỉ vì còn dữ liệu chưa được ACK theo quy tắc Nagle; dữ liệu có thể được đưa ra mạng sớm hơn, miễn là các giới hạn khác như congestion window và receive window cho phép.

Ví dụ Python:

```python
import socket

sock = socket.create_connection(("198.51.100.80", 9000), timeout=3)
sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

try:
    sock.sendall(b"PING ")
    sock.sendall(b"node-7\n")
finally:
    sock.close()
```

Trên nhiều hệ điều hành, `TCP_NODELAY=1` tắt Nagle cho socket đó. Tên API và hành vi chi tiết có thể khác giữa nền tảng, nhưng ý nghĩa phổ biến là ưu tiên gửi dữ liệu nhỏ sớm hơn.

### 6.1. Đánh đổi khi tắt Nagle

Ưu điểm:

- Giảm thời gian chờ do Nagle giữ các mẩu dữ liệu nhỏ.
- Hữu ích cho giao thức tương tác nhạy cảm với độ trễ.
- Có thể tránh tương tác Nagle/Delayed ACK trong một số mẫu trao đổi request/response.

Đánh đổi:

- Có thể tạo nhiều segment nhỏ hơn và tăng packet rate.
- Tăng overhead header, ACK, interrupt và xử lý kernel/thiết bị.
- Khi nhiều client cùng gửi các mẩu nhỏ, tổng tải packet processing có thể tăng đáng kể.
- Không giải quyết độ trễ do server xử lý chậm, congestion, zero window hoặc application buffering.

Vì vậy, chỉ bật `TCP_NODELAY` cho kết nối hoặc workload cần độ trễ thấp và đã được đo. Không nên bật toàn cục mà không kiểm tra tác động đến packet rate và CPU.

## 7. Batching ở tầng ứng dụng thường là lựa chọn tốt

Nếu ứng dụng có thể gom các phần dữ liệu nhỏ trước khi ghi, batching thường giảm overhead mà không cần thay đổi hành vi TCP.

Thay vì:

```python
sock.sendall(header)
sock.sendall(metadata)
sock.sendall(payload_prefix)
```

có thể ghép dữ liệu:

```python
message = header + metadata + payload_prefix
sock.sendall(message)
```

Một lần ghi không bảo đảm tạo đúng một segment TCP, nhưng việc gom byte trước khi gọi API giúp ứng dụng giảm số lần gọi và tạo cơ hội cho TCP phát dữ liệu hiệu quả hơn.

Batching phù hợp khi:

- Các phần dữ liệu đã sẵn sàng gần như cùng lúc.
- Giao thức có thể chờ đến khi đủ một frame hoặc một nhóm trường.
- Throughput và hiệu quả CPU quan trọng hơn việc phát từng phần ngay lập tức.

Batching không phù hợp nếu ứng dụng cần gửi một tín hiệu nhỏ ngay lập tức rồi mới bắt đầu chờ phản hồi. Với loại giao thức đó, hãy đo latency và cân nhắc `TCP_NODELAY` cho socket tương ứng.

## 8. TCP_CORK và cơ chế gom dữ liệu

Trên Linux, `TCP_CORK` cho phép ứng dụng yêu cầu TCP giữ lại dữ liệu chưa đủ lớn để tạo segment hiệu quả, thường dùng khi gửi header rồi payload. Ứng dụng có thể bật cork trước khi ghi nhiều phần và bỏ cork sau khi hoàn tất nhóm dữ liệu.

Ví dụ C trên Linux:

```c
int enabled = 1;
setsockopt(fd, IPPROTO_TCP, TCP_CORK, &enabled, sizeof(enabled));

send(fd, header, header_len, 0);
send(fd, body, body_len, 0);

enabled = 0;
setsockopt(fd, IPPROTO_TCP, TCP_CORK, &enabled, sizeof(enabled));
```

`TCP_CORK` là tùy chọn đặc thù Linux, không phải API portable cho mọi hệ điều hành. Ứng dụng phải bỏ cork đúng lúc; giữ cork quá lâu có thể trì hoãn dữ liệu. Nó hữu ích cho batching có chủ đích, không phải cách sửa mặc định cho mọi độ trễ TCP.

## 9. Nagle, Delayed ACK và ranh giới message

Một lỗi thiết kế phổ biến là giả định một lần `send()` tương ứng với một segment, hoặc một lần `recv()` tương ứng với một message. TCP không bảo đảm điều đó.

Ví dụ, ứng dụng gọi:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
```

Receiver có thể đọc `HELLOWORLD` trong một lần `recv()`, hoặc nhận thành nhiều lần đọc như `HEL`, `LOWO`, `RLD`. TCP chỉ bảo đảm thứ tự byte trong luồng, không bảo đảm ranh giới lần ghi.

Ứng dụng cần framing rõ ràng, chẳng hạn:

- Prefix độ dài: gửi số byte của message trước payload.
- Delimiter: dùng ký tự kết thúc nếu payload không chứa delimiter hoặc có cơ chế escape.
- Fixed-size frame: mọi message có độ dài cố định.

Nagle và Delayed ACK có thể thay đổi thời điểm và cách dữ liệu được phân đoạn, nhưng không thay đổi thứ tự byte hay tạo ranh giới message cho ứng dụng.

## 10. Khi nào nên bật TCP_NODELAY?

Có thể cân nhắc `TCP_NODELAY` khi:

- Ứng dụng tương tác gửi các mẩu nhỏ và cần phản hồi ngay.
- Capture cho thấy segment nhỏ thứ hai bị giữ trong lúc chờ ACK của segment đầu.
- Khoảng chờ có tương quan với delayed ACK và gây ảnh hưởng latency đo được.
- Batching không phù hợp vì dữ liệu chỉ có sẵn theo từng bước phụ thuộc phản hồi.

Không nên bật chỉ vì:

- Thấy nhiều packet nhỏ trong capture nhưng chưa xác định chúng gây vấn đề.
- Server xử lý chậm hoặc không gửi response.
- Receiver quảng bá zero window.
- Mạng có packet loss hoặc RTT cao do congestion.
- Ứng dụng tự giữ dữ liệu trong buffer trước khi gọi `send()`.

Trong những trường hợp đó, nguyên nhân nằm ở tầng khác. Tắt Nagle không làm ứng dụng gọi `send()` sớm hơn nếu dữ liệu vẫn còn nằm trong buffer của thư viện hoặc framework.

## 11. Quan sát bằng Wireshark

Bắt một TCP stream trong lúc tái hiện thao tác gửi dữ liệu nhỏ. Các display filter hữu ích:

```text
tcp.stream == 0
tcp.len > 0
tcp.len < 100
tcp.analysis.duplicate_ack
tcp.analysis.ack_rtt
```

Tên trường và cách Wireshark phân tích ACK RTT có thể thay đổi theo phiên bản. Có thể chọn segment trong Packet Details để xem:

- Sequence Number và Acknowledgment Number.
- TCP payload length (`tcp.len`).
- Thời điểm segment nhỏ được phát và ACK tương ứng đến.
- Khoảng thời gian giữa segment đầu, lần ghi tiếp theo và ACK.
- Có dữ liệu ngược chiều để piggyback ACK hay không.

Một dấu hiệu phù hợp với Nagle/Delayed ACK interaction là:

1. Segment nhỏ đầu tiên được gửi.
2. Ứng dụng có dữ liệu tiếp theo nhưng không thấy segment tương ứng trên dây ngay.
3. Receiver gửi ACK sau một khoảng chờ.
4. Ngay sau ACK, sender phát segment nhỏ tiếp theo.

Capture chỉ cho thấy thời điểm packet xuất hiện trên điểm bắt. Nó không trực tiếp chứng minh ứng dụng đã gọi `send()` ở thời điểm nào hoặc kernel giữ dữ liệu do Nagle. Muốn kết luận, cần ghép packet capture với log hoặc trace system call ở sender.

## 12. Bắt gói bằng tcpdump

Trên Linux, lưu lưu lượng của kết nối để phân tích:

```bash
# Bắt TCP traffic đến dịch vụ ví dụ trên cổng 9000
sudo tcpdump -nn -i any 'host 198.51.100.80 and tcp port 9000' -s 0 -w nagle-delay-ack.pcap

# Hiển thị timestamp, sequence, ACK và TCP options
sudo tcpdump -nn -tttt -S -vvv 'host 198.51.100.80 and tcp port 9000'
```

Để thấy rõ thời gian chờ, cần timestamp đủ chính xác và lọc đúng một TCP stream. Nếu có thể, bắt đồng thời ở cả client và server để phân biệt segment bị giữ ở sender với ACK bị trễ trên đường về.

Offload như TSO/GSO ở sender hoặc GRO/LRO ở receiver có thể làm hình dạng packet trong capture khác với packet thực sự trên đường truyền. Khi cần phân tích segment nhỏ, hãy hiểu điểm capture và trạng thái offload của giao diện.

## 13. Kiểm tra tùy chọn socket trên hệ điều hành

### 13.1. Linux

Ứng dụng có thể đặt `TCP_NODELAY` qua `setsockopt()`. Có thể xem tài liệu API:

```bash
man 7 tcp
man 2 setsockopt
```

`TCP_NODELAY` áp dụng cho socket cụ thể. `TCP_CORK` cũng là tùy chọn Linux và cần được dùng có chủ đích. Tránh thay đổi sysctl toàn hệ thống khi vấn đề chỉ xuất hiện ở một ứng dụng.

### 13.2. Windows

Winsock hỗ trợ tùy chọn `TCP_NODELAY` qua `setsockopt()` với `IPPROTO_TCP`. Ví dụ C:

```c
BOOL noDelay = TRUE;
setsockopt(sock, IPPROTO_TCP, TCP_NODELAY,
           (const char *)&noDelay, sizeof(noDelay));
```

Thay đổi này ảnh hưởng socket được chỉ định. Hãy kiểm tra mã khởi tạo socket và cấu hình của thư viện networking nếu ứng dụng không gọi Winsock trực tiếp.

## 14. Quy trình chẩn đoán độ trễ do Nagle/Delayed ACK

Khi request nhỏ có độ trễ bất thường:

1. **Xác định TCP stream:** lọc đúng địa chỉ, cổng và chiều truyền.
2. **Tái hiện với timestamp:** ghi lại thời điểm ứng dụng gọi write/send và thời điểm response đến.
3. **Quan sát segment nhỏ:** xác định payload length, sequence range và ACK tương ứng.
4. **Tìm khoảng chờ:** kiểm tra sender có phát segment tiếp theo ngay hay chỉ phát sau ACK.
5. **Kiểm tra chiều nhận:** xem receiver có delayed ACK, có dữ liệu ngược chiều để piggyback hoặc có segment khác đến không.
6. **Loại trừ nguyên nhân khác:** congestion, retransmission, zero window, server processing, TLS buffering và application buffering.
7. **Thử batching:** gom các phần dữ liệu đã sẵn sàng rồi đo lại.
8. **Thử TCP_NODELAY có kiểm soát:** so sánh latency, packet rate, CPU và throughput trên đúng workload.
9. **Xác minh ở cả hai đầu:** dùng capture hai phía hoặc system-call tracing nếu cần xác định dữ liệu bị giữ ở đâu.

| Dấu hiệu | Khả năng | Kiểm tra tiếp |
|---|---|---|
| Segment nhỏ đầu tiên đi ngay, segment kế tiếp chỉ đi sau ACK | Nagle đang giữ dữ liệu nhỏ | Kiểm tra có dữ liệu outstanding và socket có bật Nagle không |
| ACK đến sau một khoảng chờ, không có dữ liệu ngược chiều | Delayed ACK có thể góp phần | Đối chiếu timer ACK, capture receiver và hành vi OS |
| Tắt Nagle làm latency giảm nhưng packet rate tăng | Nagle/Delayed ACK interaction có thể là nguyên nhân | Đo CPU, packet rate và tải khi nhiều client |
| Tắt Nagle không thay đổi độ trễ | Dữ liệu có thể bị giữ ở ứng dụng, TLS, proxy hoặc server | Trace write/send và kiểm tra buffer tầng trên |
| Có retransmission hoặc zero window | Vấn đề có thể nằm ở loss hoặc flow control | Kiểm tra ACK, rwnd, RTO và ứng dụng nhận |

## 15. Những nhầm lẫn thường gặp

- **“Mỗi lần send tạo một packet.”** TCP có thể gom hoặc chia dữ liệu; ranh giới lần ghi không được giữ.
- **“Nagle luôn chờ đủ MSS.”** Nagle chủ yếu giữ dữ liệu nhỏ khi còn dữ liệu outstanding; segment nhỏ đầu tiên có thể được gửi ngay.
- **“Delayed ACK nghĩa là receiver không xác nhận.”** Receiver vẫn ACK trong thời gian phù hợp; nó chỉ trì hoãn để có thể xác nhận nhiều dữ liệu hoặc piggyback.
- **“Nagle và Delayed ACK là cùng một thuật toán.”** Nagle điều tiết gửi ở sender; Delayed ACK điều tiết xác nhận ở receiver.
- **“TCP_NODELAY tăng tốc mọi kết nối.”** Nó có thể giảm latency cho workload nhỏ nhưng tăng packet rate và overhead.
- **“Tắt Nagle sửa được server xử lý chậm.”** Nếu độ trễ nằm trong ứng dụng, TLS, proxy hoặc queue, TCP_NODELAY không giải quyết nguyên nhân.
- **“Một ACK trễ chứng minh delayed ACK.”** ACK có thể bị trễ trên đường về hoặc capture thiếu; cần quan sát hai phía.
- **“TCP giữ ranh giới message.”** Ứng dụng phải tự định nghĩa framing cho byte stream.

## 16. Ghi nhớ

Nagle hạn chế gửi liên tiếp các segment nhỏ khi còn dữ liệu chưa được ACK. Delayed ACK cho receiver một khoảng ngắn để xác nhận nhiều dữ liệu hoặc ghép ACK với dữ liệu gửi ngược chiều. Khi sender giữ mẩu dữ liệu tiếp theo theo Nagle còn receiver chờ delayed ACK, ứng dụng có thể gặp khoảng trễ rõ rệt dù không có mất gói.

Hãy xác minh bằng sequence number, payload length, thời điểm ACK và capture ở hai đầu. Nếu ứng dụng cần gửi từng mẩu nhỏ ngay lập tức, có thể cân nhắc `TCP_NODELAY` trên socket phù hợp; nếu các phần dữ liệu đã sẵn sàng cùng lúc, batching thường giảm overhead hiệu quả hơn. Mọi thay đổi cần được đo cả latency, packet rate, CPU và throughput, vì TCP vẫn là byte stream và không bảo đảm ranh giới message theo từng lần ghi.
