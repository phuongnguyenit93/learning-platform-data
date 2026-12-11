# iperf3: đo TCP, UDP và chọn tham số thí nghiệm

`iperf3` là công cụ tạo lưu lượng kiểm thử giữa hai endpoint để đo thông lượng và quan sát một số đặc tính của TCP hoặc UDP. Một đầu chạy ở chế độ server, đầu còn lại chạy client và điều khiển bài đo. Với TCP, kết quả thường tập trung vào throughput, retransmission và cửa sổ tắc nghẽn; với UDP, receiver có thể báo bitrate nhận, datagram loss và jitter estimate.

Một phép đo có ý nghĩa cần kiểm soát giao thức, chiều truyền, số stream, thời lượng, kích thước dữ liệu, tốc độ mục tiêu và trạng thái endpoint. Kết quả `iperf3` phản ánh đường đi cùng năng lực của hai máy trong điều kiện thí nghiệm; nó không tự chứng minh một ứng dụng production sẽ đạt cùng hiệu năng.

Sau bài học, bạn có thể:

- Khởi chạy iperf3 server và client qua IPv4/IPv6.
- Đo TCP throughput một chiều, chiều ngược và nhiều stream.
- Đo UDP bitrate, packet loss và jitter bằng tốc độ gửi có kiểm soát.
- Chọn `-t`, `-i`, `-O`, `-P`, `-R`, `-u`, `-b`, `-l`, `-w` và các tham số liên quan.
- Hiểu ảnh hưởng của RTT, BDP, socket buffer, MSS, packet size và congestion control.
- Lưu kết quả dạng JSON và so sánh các lần chạy có cùng điều kiện.
- Phân biệt giới hạn mạng với giới hạn CPU, NIC, socket, firewall hoặc chính máy đo.
- Thiết kế ma trận thí nghiệm an toàn, lặp lại được và có thể giải thích.

## 1. Mô hình hoạt động của iperf3

### 1.1. Client và server

Một phép đo cơ bản cần hai máy hoặc hai endpoint có thể trao đổi dữ liệu:

```text
Máy A (iperf3 client)                         Máy B (iperf3 server)
        |                                               |
        |------ TCP control connection --------------->|
        |                                               |
        |====== TCP hoặc UDP test traffic =============|
        |                                               |
        |<----- kết quả và thống kê đo -----------------|
```

Server chờ yêu cầu kiểm thử; client kết nối đến server, truyền tham số và khởi động luồng dữ liệu. iperf3 dùng một kết nối điều khiển TCP để phối hợp phiên đo; luồng dữ liệu kiểm thử có thể là TCP hoặc UDP. Vì vậy, bài đo UDP vẫn cần kết nối điều khiển TCP hoạt động.

### 1.2. Khởi động server

Trên máy nhận hoặc máy được chọn làm server:

```bash
iperf3 -s
```

Mặc định iperf3 lắng nghe cổng điều khiển TCP 5201. Có thể chỉ định cổng khác:

```bash
iperf3 -s -p 5205
```

Đảm bảo firewall cho phép kết nối điều khiển TCP đến cổng server và lưu lượng dữ liệu theo giao thức/bài đo. Với UDP, ngoài kết nối điều khiển TCP còn có datagram test traffic; chính sách firewall/NAT cần cho phép đường dữ liệu mà iperf3 thương lượng.

### 1.3. Chạy client

Trên máy gửi, dùng địa chỉ của server:

```bash
iperf3 -c 192.0.2.10
```

`192.0.2.10` thuộc dải địa chỉ dành cho tài liệu. Thay bằng địa chỉ máy kiểm thử thật trong môi trường bạn được phép sử dụng.

Client mặc định đo TCP trong một khoảng thời gian mặc định của phiên bản. Đối với báo cáo có thể so sánh, hãy chỉ định rõ thời lượng, interval và các tham số cần thiết thay vì phụ thuộc mặc định.

### 1.4. Kiểm tra phiên bản

```bash
iperf3 --version
iperf3 --help
```

Các tùy chọn và định dạng kết quả có thể khác giữa phiên bản. Nếu một cờ không được nhận diện, kiểm tra `--help` của đúng binary ở cả client và server. Một số tính năng mới cần phiên bản tương thích ở hai đầu.

## 2. Đo TCP throughput cơ bản

### 2.1. Một TCP stream

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1
```

Các tham số:

- `-c`: chạy ở chế độ client và chỉ định server.
- `-t 30`: thời gian gửi dữ liệu là 30 giây.
- `-i 1`: in thống kê theo interval một giây.

Mặc định client gửi dữ liệu đến server. Kết quả thường có tốc độ theo từng interval và tổng kết cuối bài đo. Một stream giúp xem khả năng của một luồng TCP đơn, nhưng có thể bị giới hạn bởi RTT, congestion window, socket buffer, CPU hoặc một flow hash trên đường mạng.

### 2.2. Đọc throughput

Throughput thường được hiển thị theo bit/s, Mbit/s hoặc Gbit/s. Kết quả tổng kết ở phía receiver cho biết lượng dữ liệu mà đầu nhận quan sát được trong khoảng đo. Khi so sánh, dùng cùng phía báo cáo và cùng đơn vị.

Không đồng nhất throughput với tốc độ link. Ví dụ, Ethernet 1 Gbit/s không có nghĩa ứng dụng sẽ đạt đúng 1 Gbit/s payload; Ethernet/IP/TCP overhead, ACK, pacing, CPU và các luồng cạnh tranh đều ảnh hưởng kết quả.

### 2.3. Retransmission và congestion window

Ở chế độ TCP, output có thể hiển thị số retransmission và congestion window (cwnd) theo interval, tùy nền tảng/phiên bản và phía báo cáo. Retransmission tăng có thể là dấu hiệu loss hoặc vấn đề đường truyền; cwnd thay đổi phản ánh phản ứng congestion control.

Không kết luận nguyên nhân chỉ từ một cột `Retr`. Đối chiếu RTT, packet capture, socket metrics, CPU, NIC counters và kết quả ở cả hai đầu. Một số hệ điều hành hoặc phiên bản có thể không cung cấp cùng mức chi tiết.

## 3. Đo TCP theo chiều truyền

### 3.1. Chiều client đến server

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1
```

Client phát dữ liệu; server nhận và báo cáo. Đây là bài đo thường dùng để kiểm tra chiều A → B.

### 3.2. Chiều server đến client

```bash
iperf3 -c 192.0.2.10 -R -t 30 -i 1
```

`-R` (reverse) yêu cầu server gửi dữ liệu về client. Bài đo này giúp kiểm tra chiều B → A. Hai chiều có thể khác nhau do route bất đối xứng, shaping, firewall, Wi-Fi, tải NIC hoặc chính sách QoS.

### 3.3. Hai chiều đồng thời

Một số phiên bản iperf3 hỗ trợ `--bidir` để tạo lưu lượng hai chiều trong cùng bài đo:

```bash
iperf3 -c 192.0.2.10 --bidir -t 30 -i 1
```

Hãy kiểm tra `iperf3 --help` trên cả hai đầu trước khi dùng. Nếu phiên bản không hỗ trợ, chạy hai bài đo riêng hoặc dùng hai tiến trình có lịch phối hợp. Bài đo hai chiều đồng thời tạo tải tổng lớn hơn và có thể làm thay đổi kết quả so với hai lần đo một chiều.

### 3.4. Vì sao phải đo cả hai hướng?

Một đường truyền có thể có tốc độ tải xuống cao nhưng tải lên thấp. Ngoài ra, TCP ACK đi ngược chiều dữ liệu; nghẽn ở chiều ACK cũng có thể làm giảm throughput chiều chính. Đo riêng từng hướng và hai chiều đồng thời giúp nhận biết các giới hạn này.

## 4. Nhiều TCP stream với `-P`

### 4.1. Chạy nhiều stream song song

```bash
iperf3 -c 192.0.2.10 -P 4 -t 30 -i 1
```

`-P 4` tạo bốn stream song song. Tổng throughput có thể tăng nếu một stream đơn chưa tận dụng hết đường truyền do RTT, cửa sổ, CPU scheduling hoặc giới hạn theo flow.

### 4.2. Diễn giải kết quả cẩn thận

Nhiều stream có thể tăng tổng throughput nhưng không chứng minh một kết nối ứng dụng đơn lẻ sẽ nhanh hơn. Mỗi stream có trạng thái TCP và congestion control riêng; nhiều stream có thể cùng chiếm nhiều tài nguyên hoặc cạnh tranh với traffic khác.

So sánh `-P 1`, `-P 2`, `-P 4` và `-P 8` trong cùng điều kiện. Nếu tổng throughput tăng rồi bão hòa, hãy xem CPU, NIC queue, RTT, loss và mức sử dụng link. Nếu throughput tăng rất mạnh chỉ khi tăng stream, điều tra giới hạn per-flow hoặc cấu hình TCP trước khi kết luận link có vấn đề.

### 4.3. Parallel stream không phải lúc nào cũng phù hợp

Không dùng `-P` lớn chỉ để tạo con số throughput cao. Một ứng dụng có thể chỉ mở một TCP connection; khi đó phép đo nhiều stream sẽ không phản ánh trải nghiệm thực. Số stream lớn còn làm tăng CPU, socket và trạng thái connection.

## 5. Đo UDP: bitrate, loss và jitter

### 5.1. UDP với tốc độ mục tiêu

```bash
iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1
```

Các tham số chính:

- `-u`: dùng UDP cho luồng dữ liệu kiểm thử.
- `-b 20M`: đặt tốc độ gửi mục tiêu 20 Mbit/s.
- `-l 1200`: đặt độ dài buffer/datagram dùng cho dữ liệu kiểm thử.
- `-t 30`: chạy 30 giây.
- `-i 1`: báo cáo mỗi giây.

Với UDP, cần đặt bitrate rõ ràng. `-b` là tốc độ mục tiêu của sender; receiver có thể nhận thấp hơn do packet loss, giới hạn đường truyền hoặc khả năng xử lý của endpoint. Nếu dùng nhiều stream, giới hạn bitrate có thể áp dụng cho từng stream; kiểm tra tài liệu phiên bản để tính tổng tải dự kiến.

### 5.2. Vì sao UDP cần tăng tốc độ từng bước?

UDP không có congestion control tích hợp để tự giảm tốc độ khi mạng tắc nghẽn. Nếu sender phát nhanh hơn khả năng xử lý của mạng hoặc receiver, packet có thể bị drop và jitter tăng.

Thử các mức bitrate tăng dần, ví dụ 5 Mbit/s, 10 Mbit/s, 20 Mbit/s rồi 30 Mbit/s, và dừng khi loss/latency vượt ngưỡng an toàn. Đây chỉ là dãy minh họa; mức thử phải phù hợp với capacity và chính sách môi trường.

### 5.3. Đọc UDP receiver report

UDP summary thường có:

- Bitrate gửi và bitrate nhận.
- Số datagram tổng cộng.
- Số datagram bị mất và tỷ lệ loss.
- Jitter estimate.

Ưu tiên xem báo cáo phía receiver để hiểu lượng dữ liệu thực sự đến đầu nhận. Sender target không đồng nghĩa receiver goodput.

### 5.4. UDP reverse test

```bash
iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1 -R
```

`-R` yêu cầu server phát UDP về client. Kiểm tra output để biết phía nào đang gửi và phía nào báo loss/jitter. Không giả định chiều reverse dùng cùng QoS, route hoặc bitrate thực tế.

## 6. Chọn tham số thí nghiệm

### 6.1. Bảng tham số thường dùng

| Tham số | Tác dụng | Khi nào dùng |
|---|---|---|
| `-c host` | Chạy client đến server | Hầu hết bài đo client. |
| `-s` | Chạy server | Trên endpoint nhận/điều phối. |
| `-p port` | Chọn cổng điều khiển server | Khi cần tránh cổng mặc định hoặc có nhiều instance. |
| `-t seconds` | Thời lượng bài đo | Chọn đủ dài để qua giai đoạn khởi động và quan sát ổn định. |
| `-i seconds` | Khoảng báo cáo | Dùng 1 giây để xem biến động; dùng dài hơn để giảm nhiễu hiển thị. |
| `-O seconds` | Bỏ qua khoảng đầu khi tính thống kê | Loại giai đoạn TCP slow start/khởi động khỏi summary nếu mục tiêu là steady state. |
| `-P n` | Số stream song song | So sánh per-flow với tổng throughput nhiều flow. |
| `-R` | Đảo chiều dữ liệu | Đo hướng server → client. |
| `--bidir` | Đo hai chiều đồng thời nếu phiên bản hỗ trợ | Kiểm tra tải full-duplex và tương tác hai hướng. |
| `-u` | Dùng UDP | Đo bitrate, loss và jitter UDP. |
| `-b rate` | Tốc độ mục tiêu, đặc biệt quan trọng với UDP | Tạo tải theo mức kiểm soát. |
| `-l length` | Độ dài buffer dữ liệu đọc/ghi | Thử kích thước block/datagram khác nhau. |
| `-w size` | Socket buffer size | Điều tra ảnh hưởng socket buffer/BDP ở TCP. |
| `-M mss` | Đặt TCP MSS | Chỉ dùng khi cần kiểm tra MSS/segmentation cụ thể. |
| `-4` / `-6` | Chọn IPv4 hoặc IPv6 | So sánh hai họ địa chỉ. |
| `-B address` | Bind vào địa chỉ local | Chọn interface/địa chỉ nguồn khi máy có nhiều NIC. |
| `-J` | Xuất JSON | Lưu kết quả để xử lý tự động và so sánh. |
| `--get-server-output` | Lấy output phía server về client | Thu cả hai phía trong một lần chạy. |
| `-f format` | Chọn đơn vị hiển thị | Chuẩn hóa báo cáo, ví dụ `-f m` hoặc `-f g`. |

Không phải mọi phiên bản hỗ trợ mọi tùy chọn hoặc cùng cách hiển thị. Xem `iperf3 --help` và tài liệu của phiên bản cài đặt.

### 6.2. Thời lượng `-t`

Thời lượng quá ngắn có thể bị ảnh hưởng bởi TCP slow start, khởi tạo socket, cache, CPU frequency ramp-up hoặc timer granularity. Thời lượng quá dài làm tăng tải và ảnh hưởng các hệ thống khác.

Với baseline thông thường, 20–60 giây có thể là điểm bắt đầu trong môi trường lab; chọn thời lượng theo mục tiêu, không coi đây là quy tắc cố định. Với bài đo cần đánh giá ổn định dài hạn, dùng thời gian đủ để quan sát thay đổi nhiệt, throttling và queue buildup.

### 6.3. Interval `-i`

Interval một giây hữu ích để quan sát burst hoặc dao động ngắn. Nhưng mỗi interval cũng chịu ảnh hưởng cách công cụ lấy mẫu và làm tròn. Để đánh giá tổng hiệu năng, xem cả từng interval và summary cuối.

Không so sánh một bài đo có `-i 1` với bài đo chỉ có summary nếu câu hỏi cần xác định thời điểm loss hoặc throughput thay đổi.

### 6.4. Omit `-O`

```bash
iperf3 -c 192.0.2.10 -t 30 -O 3 -i 1
```

`-O 3` bỏ qua ba giây đầu trong thống kê bài đo. Điều này hữu ích khi muốn tập trung vào steady-state thay vì giai đoạn TCP khởi động. Tuy nhiên, nếu mục tiêu là đo thời gian thiết lập hoặc trải nghiệm từ lúc bắt đầu, không nên bỏ qua giai đoạn này.

### 6.5. Kích thước `-l`

`-l` điều chỉnh độ dài buffer dữ liệu kiểm thử. Với TCP, nó ảnh hưởng kích thước lần đọc/ghi của công cụ; TCP vẫn là byte stream và không bảo toàn ranh giới write. Với UDP, nó ảnh hưởng kích thước datagram kiểm thử theo cách triển khai iperf3.

Kích thước UDP cần phù hợp Path MTU. Datagram quá lớn có thể bị IP fragmentation hoặc drop nếu đường đi không hỗ trợ; datagram nhỏ làm PPS tăng và tăng chi phí xử lý. Hãy capture để xác minh kích thước thực tế trên dây, vì dữ liệu iperf3 có header riêng và các header UDP/IP/Ethernet làm wire size lớn hơn payload ứng dụng.

### 6.6. Socket buffer `-w`

```bash
iperf3 -c 192.0.2.10 -w 4M -t 30
```

`-w` đặt kích thước socket buffer được yêu cầu cho socket. Socket buffer quá nhỏ có thể hạn chế lượng dữ liệu đang bay, nhất là khi RTT lớn. Hệ điều hành có thể điều chỉnh hoặc áp dụng giới hạn khác; hãy kiểm tra giá trị thực tế thay vì giả định đúng tuyệt đối bằng tham số yêu cầu.

### 6.7. MSS `-M`

```bash
iperf3 -c 192.0.2.10 -M 1360 -t 30
```

`-M` yêu cầu TCP MSS. MSS ảnh hưởng kích thước segment TCP payload sau khi xét MTU và header IP/TCP. Không dùng nó như một cách tùy tiện để “tăng tốc”; MSS quá lớn có thể không phù hợp PMTU, còn MSS nhỏ làm tăng packet rate và overhead. Chỉ thay đổi khi đang kiểm tra giả thuyết cụ thể về MTU/MSS hoặc đường hầm.

## 7. RTT, BDP và socket buffer

### 7.1. Bandwidth-Delay Product

BDP ước lượng lượng dữ liệu cần đang bay trên đường truyền để tận dụng băng thông trong một RTT:

\[
BDP = Bandwidth \times RTT
\]

Ví dụ, link 1 Gbit/s với RTT 40 ms:

\[
BDP = 1.000.000.000 \times 0,04
= 40.000.000\ bits = 5.000.000\ bytes
\]

Tức khoảng 5 MB dữ liệu đang bay theo đơn vị thập phân. Nếu cửa sổ TCP hoặc buffer hiệu dụng nhỏ hơn nhiều mức cần thiết, throughput có thể bị giới hạn dù link còn dung lượng.

### 7.2. Vì sao một stream đơn có thể thấp?

Throughput TCP phụ thuộc nhiều yếu tố: RTT, cwnd, receive window, loss, congestion control, pacing, socket buffer, CPU và NIC. Một stream đơn có thể không đạt line rate trên đường RTT cao nếu cửa sổ không đủ lớn hoặc loss làm cwnd giảm.

Tăng `-P` có thể làm tổng throughput tăng vì nhiều stream có nhiều congestion window riêng. Nhưng điều đó không chứng minh một flow đơn có thể đạt cùng tốc độ.

### 7.3. Không tăng `-w` một cách máy móc

Buffer lớn hơn có thể giúp đường truyền BDP cao, nhưng cũng làm tăng memory use và có thể giữ nhiều dữ liệu trong queue, làm latency tăng nếu có bufferbloat. Hãy đo socket metrics, RTT, cwnd, throughput và queueing trước/sau.

## 8. Lưu kết quả và làm thí nghiệm lặp lại

### 8.1. JSON output

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1 -J > tcp-run-01.json
```

JSON giúp lưu cấu trúc kết quả để xử lý bằng script, tạo dashboard hoặc so sánh lần chạy. Giữ nguyên file gốc và ghi metadata thí nghiệm ở nơi quản lý kết quả của dự án.

### 8.2. Thu output phía server

```bash
iperf3 -c 192.0.2.10 -t 30 -i 1 --get-server-output
```

Tùy phiên bản, output phía server được đính kèm trong kết quả client. Thu cả hai phía giúp so sánh số liệu sender/receiver và tìm khác biệt do endpoint.

### 8.3. Chọn địa chỉ và interface

Máy có nhiều NIC hoặc nhiều route có thể chọn interface khác với dự kiến. Dùng `-B` để bind vào địa chỉ local cụ thể:

```bash
iperf3 -c 192.0.2.10 -B 192.0.2.20 -t 30
```

Đồng thời kiểm tra route của hệ điều hành để chắc chắn packet đi đúng interface. `-4` và `-6` có thể dùng để chọn rõ IPv4 hoặc IPv6 khi cần so sánh.

### 8.4. Lặp lại và thống kê

Một lần chạy có thể bị ảnh hưởng bởi background traffic, CPU scheduling hoặc biến động Wi-Fi. Chạy lặp nhiều lần trong điều kiện tương đương và báo cáo median cùng phạm vi/percentile nếu cần.

Ghi lại:

- Phiên bản iperf3 và hệ điều hành hai đầu.
- Client/server, địa chỉ nguồn/đích, interface và IPv4/IPv6.
- TCP/UDP, số stream, chiều truyền.
- `-t`, `-i`, `-O`, `-b`, `-l`, `-w`, `-M` và các cờ khác.
- Link speed, RTT, CPU, NIC/driver và trạng thái offload.
- Throughput, loss, jitter, retransmission và thời điểm đo.

Không so sánh kết quả nếu các điều kiện chính khác nhau mà không ghi rõ khác biệt.

## 9. Ma trận thí nghiệm mẫu

### 9.1. Ma trận TCP

| Mục tiêu | Lệnh gợi ý | Điều cần quan sát |
|---|---|---|
| Baseline một stream | `iperf3 -c 192.0.2.10 -t 30 -i 1` | Throughput, retransmission, cwnd nếu có. |
| Bỏ giai đoạn khởi động | `iperf3 -c 192.0.2.10 -t 30 -O 3 -i 1` | Steady-state throughput. |
| Nhiều stream | `iperf3 -c 192.0.2.10 -P 4 -t 30 -i 1` | Tổng throughput và CPU. |
| Chiều reverse | `iperf3 -c 192.0.2.10 -R -t 30 -i 1` | Hiệu năng chiều server → client. |
| Socket buffer | `iperf3 -c 192.0.2.10 -w 4M -t 30` | Thay đổi throughput/RTT và memory. |
| IPv6 | `iperf3 -6 -c 2001:db8::10 -t 30` | So sánh đường IPv6 với IPv4. |

Địa chỉ `2001:db8::/32` dành cho tài liệu. Thay bằng địa chỉ IPv6 trong lab.

### 9.2. Ma trận UDP

| Mục tiêu | Lệnh gợi ý | Điều cần quan sát |
|---|---|---|
| Baseline UDP | `iperf3 -c 192.0.2.10 -u -b 5M -l 1200 -t 30 -i 1` | Receiver bitrate, loss, jitter. |
| Tăng bitrate | `iperf3 -c 192.0.2.10 -u -b 20M -l 1200 -t 30 -i 1` | Điểm bắt đầu tăng loss/jitter. |
| Packet nhỏ hơn | `iperf3 -c 192.0.2.10 -u -b 5M -l 256 -t 30 -i 1` | PPS và CPU ở cùng bitrate mục tiêu. |
| Reverse | `iperf3 -c 192.0.2.10 -u -b 5M -l 1200 -R -t 30 -i 1` | Loss/jitter chiều server → client. |
| Nhiều luồng | `iperf3 -c 192.0.2.10 -u -P 2 -b 5M -l 1200 -t 30` | Tổng tải dự kiến và phân bố flow. |

Khi dùng nhiều UDP stream, xác minh cách phiên bản iperf3 áp dụng `-b` cho từng stream để không vô tình tạo tổng bitrate cao hơn dự định.

### 9.3. Thay một biến mỗi lần

Ví dụ muốn kiểm tra ảnh hưởng của kích thước datagram:

1. Giữ bitrate, thời gian, endpoint và số stream cố định.
2. Chạy với `-l 256`.
3. Chạy với `-l 512`.
4. Chạy với `-l 1200`.
5. So sánh PPS, receiver bitrate, loss, jitter và CPU.

Nếu cùng lúc thay bitrate, packet size và số stream, không thể biết yếu tố nào tạo ra khác biệt. Lặp lại mỗi cấu hình và dùng cùng điều kiện nền.

## 10. An toàn khi tạo tải kiểm thử

### 10.1. UDP có thể gây congestion

UDP không tự giảm tốc độ khi mạng tắc nghẽn. Một lệnh đặt bitrate quá cao có thể gây loss cho luồng kiểm thử và traffic khác cùng chia sẻ liên kết. Bắt đầu ở mức thấp, tăng từng bước và theo dõi counter ở cả hai đầu.

### 10.2. Không chạy bài đo lớn trên mạng không được phép

Chỉ kiểm thử trên endpoint và mạng bạn được phép sử dụng. Thống nhất thời gian, bitrate tối đa, số stream và thời điểm dừng với người quản trị mạng khi dùng môi trường dùng chung hoặc production.

### 10.3. Giới hạn tài nguyên

Nhiều stream có thể làm tăng socket, thread, CPU và memory. Test UDP PPS cao có thể làm tăng softirq, NIC drops hoặc capture drops. Theo dõi endpoint và dừng khi có dấu hiệu ảnh hưởng dịch vụ khác.

## 11. Kết hợp iperf3 với công cụ hệ điều hành

### 11.1. Linux

Trong khi chạy bài đo, quan sát:

```bash
ss -tinm
ss -u -a -m
ip -s link show dev eth0
ethtool -S eth0
mpstat -P ALL 1
nstat -az
```

Các lệnh giúp kiểm tra socket, RTT/cwnd/retransmission nếu được cung cấp, socket memory, interface/NIC drops, CPU theo core và TCP/UDP counters. Lấy counter trước/sau để tính delta; tên counter phụ thuộc kernel và driver.

### 11.2. Windows

PowerShell:

```powershell
Get-NetAdapterStatistics
Get-NetTCPConnection
Get-NetUDPEndpoint
netstat -s
```

Các lệnh cung cấp trạng thái adapter, TCP connection, UDP endpoint và thống kê giao thức. Dùng Performance Monitor để theo dõi CPU, NIC throughput, packet rate, interrupt và queue-related counters tùy driver.

### 11.3. Packet capture

Linux:

```bash
sudo tcpdump -ni eth0 -s 0 -w iperf3-run.pcap 'host 192.0.2.10'
```

Wireshark có thể giúp quan sát TCP handshake, retransmission, duplicate ACK, window, UDP datagram size và timing. Tuy nhiên, offload như TSO/GSO/GRO có thể làm packet capture trên host khác với frame thực tế trên dây. Capture process cũng có thể drop packet khi PPS cao; kiểm tra thống kê capture trước khi dùng pcap làm bằng chứng loss.

### 11.4. Không quy mọi kết quả thấp cho mạng

Nếu throughput thấp, kiểm tra CPU, memory, NIC driver, offload, socket buffer, process affinity và phiên bản iperf3. Nếu một endpoint là VM/container, kiểm tra vNIC, host contention, virtual switch và giới hạn CPU. Một endpoint yếu có thể làm kết quả thấp dù mạng vật lý còn dư băng thông.

## 12. Cách diễn giải một số kết quả thường gặp

### 12.1. TCP một stream thấp, bốn stream cao

Điều này có thể gợi ý giới hạn theo flow, cửa sổ TCP, RTT, loss hoặc CPU scheduling. Kiểm tra BDP, cwnd, receive window, congestion control và retransmission. Không kết luận rằng bốn stream là cấu hình tốt nhất cho ứng dụng nếu ứng dụng thực chỉ có một connection.

### 12.2. UDP sender đạt mục tiêu, receiver thấp hơn

Kiểm tra loss/jitter receiver report, NIC RX counters, `UdpRcvbufErrors`, socket queue và CPU. Nếu sender capture thấy packet đi ra nhưng receiver capture không thấy, khoanh vùng đường truyền. Nếu receiver capture thấy packet nhưng ứng dụng/counter thiếu, điều tra drop trong host hoặc capture point.

### 12.3. UDP loss tăng khi tăng `-b`

Đây là dấu hiệu tốc độ gửi vượt khả năng của một phần đường đi hoặc receiver. Xác định điểm bắt đầu loss, giảm về mức ổn định và kiểm tra queueing, shaping, NIC/CPU, firewall và packet size. Không dùng tốc độ gửi tối đa mà không có congestion adaptation cho traffic production.

### 12.4. UDP jitter cao nhưng loss thấp

Packet có thể đến đủ nhưng thời gian đến biến động do queueing, Wi-Fi contention, scheduling hoặc route variation. Kiểm tra interval, jitter buffer/deadline và percentile, không chỉ average jitter.

### 12.5. Kết quả TCP biến động giữa các lần chạy

Kiểm tra background traffic, CPU frequency, thermal throttling, route changes, congestion control, NIC offload, antivirus/firewall và số stream. Lặp lại nhiều lần, giữ nguyên điều kiện và ghi timestamp.

## 13. Lỗi thường gặp khi dùng iperf3

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `connection refused` | Server chưa chạy, sai port hoặc listener không bind đúng interface | Kiểm tra `iperf3 -s`, `ss -lnt` hoặc `Get-NetTCPConnection`. |
| Timeout | Firewall, route, NAT hoặc server không truy cập được | Kiểm tra TCP control path, route và firewall hai đầu. |
| UDP test không có receiver result | Data path UDP bị chặn hoặc server không xử lý được | Kiểm tra UDP firewall policy và server output. |
| Throughput TCP thấp | RTT/loss/window/CPU/NIC hoặc endpoint limit | Xem `-P`, `-w`, retransmission, cwnd, CPU và NIC counters. |
| Loss UDP cao | Bitrate mục tiêu quá cao, queue overflow hoặc receiver yếu | Giảm `-b`, kiểm tra packet size, PPS, socket/NIC drops. |
| Jitter tăng theo bitrate | Queueing hoặc receiver scheduling | Theo dõi jitter theo interval, CPU, queue và latency. |
| Kết quả hai chiều khác nhau | Route, QoS, shaping hoặc endpoint bất đối xứng | Chạy riêng normal và `-R`, kiểm tra cả hai phía. |
| JSON không có trường mong đợi | Khác phiên bản hoặc output khác theo mode | Kiểm tra `--version`, `--help` và schema JSON thực tế. |
| Nhiều stream không tăng throughput | Link/CPU đã bão hòa hoặc bottleneck chung | Theo dõi CPU, NIC, qdisc, RTT và queue. |

## 14. Quy trình thí nghiệm có thể lặp lại

Một quy trình cơ bản:

1. Xác nhận quyền sử dụng hai endpoint và thời gian kiểm thử.
2. Ghi phiên bản iperf3, OS, NIC, driver, link speed và route.
3. Khởi chạy server trên interface/port dự kiến.
4. Kiểm tra kết nối control TCP và firewall cho data traffic.
5. Chạy TCP baseline một stream trong 30 giây, interval 1 giây.
6. Chạy TCP reverse; sau đó thử số stream song song nếu mục tiêu yêu cầu.
7. Chạy UDP ở bitrate thấp với datagram size phù hợp PMTU.
8. Tăng UDP bitrate từng bước và theo dõi receiver loss/jitter.
9. Lặp lại chiều reverse và packet size khác nếu cần.
10. Thu JSON, server output, CPU/socket/NIC counters và packet capture phù hợp.
11. Lặp mỗi cấu hình ít nhất vài lần trong cùng điều kiện nền.
12. So sánh throughput, loss, jitter, retransmission, latency và CPU; ghi rõ giới hạn của phép đo.

## 15. Tự kiểm tra

**Tình huống 1:** Lệnh `iperf3 -c 192.0.2.10 -t 30 -i 1` đo điều gì?

**Gợi ý:** Đo TCP mặc định từ client đến server trong 30 giây và in thống kê mỗi giây.

**Tình huống 2:** Khi thêm `-P 4`, tổng throughput tăng gấp đôi. Có thể kết luận một TCP connection đơn sẽ tăng gấp đôi không?

**Gợi ý:** Không. Bài đo có bốn congestion window/flow riêng; ứng dụng đơn stream có thể vẫn bị giới hạn.

**Tình huống 3:** UDP test dùng `-b 50M` và receiver báo loss 8%. Điều chỉnh nào nên thử trước?

**Gợi ý:** Giảm bitrate mục tiêu từng bước, giữ các tham số khác cố định và quan sát điểm loss bắt đầu giảm. Đồng thời kiểm tra NIC/socket queue và CPU.

**Tình huống 4:** Tại sao `-l 9000` có thể gây vấn đề trên đường Ethernet MTU 1500?

**Gợi ý:** Datagram lớn có thể cần IP fragmentation hoặc bị drop nếu đường đi không hỗ trợ; kiểm tra PMTU và capture. Không giả định mọi đường hầm có MTU 1500.

**Tình huống 5:** `-O 3` có ý nghĩa gì và khi nào không nên dùng?

**Gợi ý:** Bỏ ba giây đầu khỏi thống kê; không dùng nếu muốn đo cả giai đoạn khởi động/thiết lập và trải nghiệm từ lúc bắt đầu.

**Tình huống 6:** TCP throughput thấp ở `-P 1` nhưng cao ở `-P 8`. Những nguyên nhân nào cần điều tra?

**Gợi ý:** BDP, RTT, cwnd, receive window, per-flow hashing, loss, CPU scheduling và congestion control. So sánh từng stream và tổng throughput.

**Tình huống 7:** UDP receiver báo jitter 5 ms. Có thể kết luận mọi ứng dụng realtime đều đạt chất lượng tốt không?

**Gợi ý:** Không. Cần biết cách tính jitter, packetization interval, latency, loss burst, late packet, codec và deadline ứng dụng.

## Kết luận

iperf3 giúp tạo tải có kiểm soát để đo TCP throughput và UDP bitrate/loss/jitter. Với TCP, bắt đầu bằng một stream rồi mới thử reverse hoặc parallel streams; xem retransmission, RTT, cửa sổ và giới hạn endpoint. Với UDP, đặt bitrate rõ ràng, tăng từng bước và đọc receiver report vì UDP không tự điều chỉnh congestion. Chọn thời lượng, interval, packet size, socket buffer và số stream theo câu hỏi cần trả lời. Lưu JSON cùng metadata, đo cả hai hướng và đối chiếu CPU, NIC, socket counters cùng packet capture. Một phép đo tốt thay đổi từng biến, lặp lại được và mô tả rõ điều kiện cũng như giới hạn của kết quả.
