# Thiết kế phép đo iperf3 theo chiều truyền, số luồng và thời gian chạy

## Mục tiêu học tập

Trong chương **Hiệu năng mạng** của mô-đun **NETWORK_TROUBLESHOOTING**, phép đo băng thông chỉ có giá trị khi trả lời một câu hỏi cụ thể: **chiều nào chậm, một kết nối hay nhiều kết nối bị ảnh hưởng, và hiện tượng kéo dài trong bao lâu?** Nếu chạy iperf3 một lần với tham số mặc định rồi kết luận “mạng đạt 800 Mbps” hoặc “mạng chỉ đạt 20 Mbps”, kết quả có thể gây hiểu lầm. Một phép đo một chiều không chứng minh chiều ngược; bốn luồng TCP không chứng minh một luồng ứng dụng đạt tốc độ tương tự; 3 giây đầu của TCP khác giai đoạn ổn định.

Bài này hướng dẫn **thiết kế phép đo iperf3 theo chiều truyền, số luồng và thời gian chạy**, kết hợp quan sát TCP/UDP, CPU, route, MTU, log, packet capture và ứng dụng để khoanh vùng nguyên nhân thay vì thay đổi cấu hình theo phỏng đoán. Mục đích là làm phép đo **có thể lặp lại, đủ an toàn, ghi rõ điều kiện và kết luận đúng phạm vi**.

Sau bài học, bạn có thể:

1. Phân biệt **client → server**, **server → client với `-R`** và **hai chiều đồng thời với `--bidir`** khi phiên bản hỗ trợ.
2. Giải thích vì sao `-P 1` và `-P 4` đo các hành vi khác nhau; biết nguy cơ kết luận sai từ tổng throughput nhiều luồng.
3. Chọn `-t` (duration), `-O` (omit giai đoạn đầu), `-i` (interval) và số lần lặp sao cho kết quả đại diện cho vấn đề thật.
4. Phân biệt **TCP throughput**, **UDP offered load, received rate, packet loss, jitter**, và **application throughput**.
5. Thiết kế **baseline → thay một biến → đo → đối chiếu → xác nhận**, với ma trận chiều × luồng × thời gian.
6. Đọc kết quả phía **sender** và **receiver**, TCP retransmissions, CPU/utilization, kết nối control và dữ liệu.
7. Dùng lệnh mẫu có **giới hạn thời gian, số luồng, tốc độ và phạm vi được phép** trên Linux, Windows và macOS.
8. Viết báo cáo chỉ rõ những gì iperf3 kiểm tra được và những gì vẫn cần DNS/TLS/HTTP, thiết bị mạng hoặc log ứng dụng để xác minh.

> **Lưu ý vận hành:** iperf3 **tạo lưu lượng thật**, có thể làm đầy link, chiếm CPU, queue và ảnh hưởng người dùng. Không chạy phép thử tối đa băng thông, số luồng lớn, UDP rate cao hoặc hai chiều đồng thời trên đường sản xuất nếu chưa có quyền, giới hạn tác động và cửa sổ đo phù hợp.

## 1. Một phép đo cần có câu hỏi chẩn đoán

Ví dụ người dùng báo: “Tải file từ trung tâm dữ liệu về chi nhánh chậm nhưng upload lại nhanh.”

Ba câu hỏi cơ bản:

- **Chiều:** lưu lượng nào thực sự chậm, từ chi nhánh → trung tâm hay trung tâm → chi nhánh?
- **Số luồng:** một TCP connection bị giới hạn, hay ngay cả tổng nhiều kết nối cũng chậm?
- **Thời gian:** chậm liên tục, chậm vài giây đầu, hay suy giảm sau 30–60 giây dưới tải?

Đối chiếu các câu hỏi này với iperf3:

| Câu hỏi | Biến cần thay | Thông tin nhận được |
| --- | --- | --- |
| Chỉ chậm lúc tải về? | Mặc định và `-R` từ **cùng vị trí client** | So chiều truyền |
| Một file lớn chậm, nhiều request song song nhanh? | `-P 1` và `-P 4` | So hiệu năng một luồng và tổng nhiều luồng |
| 3 giây đầu nhanh, sau đó tụt? | `-t`, interval `-i` | Quan sát biến động theo thời gian |
| Khác biệt xuất hiện sau khi kết nối đã ổn định? | `-O` và so interval | Giảm ảnh hưởng giai đoạn khởi động |
| VoIP/QUIC lỗi nhưng TCP iperf3 tốt? | Một phép UDP giới hạn `-u -b` | Phân biệt đặc tính UDP với TCP |
| Server vẫn trả HTTP 503 dù mạng nhanh? | Giữ iperf3 như bằng chứng tầng transport, xem log app | Không quy lỗi ứng dụng cho băng thông |

**iperf3 không phải HTTP benchmark** và không thực hiện DNS → TLS → HTTP giống một request web thực. Kết quả iperf3 chỉ phản ánh flow giữa **hai endpoint iperf3**, tại thời điểm và cấu hình đã dùng.

### 1.1. Định nghĩa “chiều” theo điểm quan sát

~~~text
Chi nhánh (client iperf3)                   Trung tâm (server iperf3)
192.0.2.20                                  198.51.100.20

Mặc định:
Client ---------------- data -------------> Server

Reverse -R:
Client <---------------- data ------------- Server

Bidirectional --bidir:
Client --------------- data --------------> Server
Client <-------------- data --------------- Server
                 cùng một phép đo
~~~

Các địa chỉ trong sơ đồ thuộc dải **dành cho tài liệu**. Thực hành phải thay bằng địa chỉ máy kiểm thử do tổ chức cấp quyền, không quét/đo ngẫu nhiên máy ngoài mạng.

## 2. Hiểu đúng iperf3 gồm server, client và control connection

Thông thường iperf3 dùng:

- Một tiến trình **server** lắng nghe ở port được cấu hình (mặc định **TCP/5201**).
- Client tạo **control connection TCP** để thỏa thuận/điều khiển phép đo.
- Sau đó các **data streams** của phép thử dùng TCP hoặc UDP theo chế độ đã chọn.
- Server/client báo thống kê theo interval và summary, có thể gồm sender/receiver.

~~~text
Client iperf3                           Server iperf3
   |------- TCP control channel ------------>|
   |<------ control negotiation ------------>|
   |                                         |
   |===== TCP data stream(s) / UDP ========>|  [mặc định]
   |                                         |
   |<----------- test results -------------->|
~~~

**TCP/5201 mở** không chứng minh tất cả data flows thành công. Với UDP, vẫn cần **đường truyền UDP đến port được dùng**, và stateful firewall/NAT/ACL hai chiều. Một kết quả “unable to connect to server” trước khi bắt đầu data có thể do IP, TCP control port, route, firewall hoặc server không chạy; nó **không phải phép đo băng thông bằng 0**.

### 2.1. Khác biệt iperf2 và iperf3

iperf3 là công cụ riêng, **không tương thích trực tiếp** giao thức điều khiển iperf2. Không trộn `iperf` server với `iperf3` client rồi coi lỗi handshake là network loss. Dùng `iperf3 --version` tại cả hai đầu, đối chiếu các tùy chọn bằng `iperf3 --help`.

Các tính năng `--bidir`, JSON fields, CPU/utilization hoặc pacing có thể khác theo phiên bản/build. Không giả định mọi package Windows/macOS/Linux hỗ trợ cùng lựa chọn hay cùng cấu trúc output.

### 2.2. Endpoint iperf3 không nhất thiết nằm cùng đường với ứng dụng

Một server iperf3 trong datacenter có thể không đi qua reverse proxy, CDN, WAF, service mesh hay TLS termination mà ứng dụng dùng. Cũng có thể iperf3 server có NIC, CPU, TCP stack, MTU và zone khác backend production.

**Mọi kết luận phải gắn với source IP, destination IP, port, direction, route, thời gian và endpoint cụ thể**. Không suy “mọi service qua VPN đều đạt tốc độ này” từ một IP phụ trợ.

## 3. Trước khi chạy: quyền, phạm vi, tải và điều kiện hủy

### 3.1. Điều kiện cho phép phép đo

Cần xác nhận:

1. **Owner hai endpoint**, quyền chạy `iperf3`, thời gian được phép và dữ liệu/sự cố đang kiểm tra.
2. **Giới hạn tải:** số luồng, TCP/UDP rate, thời lượng, số lần thử, khoảng nghỉ và việc có được chạy hai chiều đồng thời không.
3. **Đường mạng thực:** interface, VRF, VPN, NAT, firewall, QoS, source IP, destination IP, MTU.
4. **Rủi ro vận hành:** congestion có thể ảnh hưởng call/VoIP, replication, backup, DB, client thường.
5. **Điều kiện hủy:** latency/packet loss hoặc CPU tăng bất thường; chủ sở hữu yêu cầu dừng; dung lượng/log vượt mức.
6. **Telemetry:** interface counters, CPU sender/receiver, TCP retransmissions, link utilization và timestamps UTC.

Nếu không có quyền tạo traffic, hãy **chỉ quan sát dữ liệu và log sẵn có**. Không mở server iperf3 ra Internet không kiểm soát hoặc tắt firewall để dùng công cụ.

### 3.2. Phân biệt đo thăm dò và đo cực đại

**Đo thăm dò ít tác động:** dùng một flow, thời gian ngắn, có thể **giới hạn tốc độ bằng `-b`** khi cần (lưu ý trên TCP cần kiểm tra phiên bản hỗ trợ và hiệu lực pacing). Mục tiêu là xác định kết nối/chiều có hoạt động, không cố saturate link.

**Đo khả năng cực đại:** chủ đích tạo traffic tới giới hạn link hoặc endpoint. Đây là **load test**, có rủi ro cạnh tranh băng thông, queueing, loss và chính phép đo gây ảnh hưởng. Chỉ dùng lab hoặc change window được phê duyệt, không chạy như bước chẩn đoán mặc định.

### 3.3. Server một phiên có kiểm soát

Trên host được cấp quyền và iperf3 đã được cài:

~~~bash
# Chỉ trong lab/cửa sổ phê duyệt.
# -s chạy server; -1 (one-off) kết thúc sau một phiên client.
# -B bind đúng IP của interface test đã xác minh.
iperf3 -s -1 -B 198.51.100.20 -p 5201
~~~

Điều kiện: `198.51.100.20` ở đây **chỉ minh họa**, cần thay bằng IP thật thuộc máy server. `-1` ngăn server phục vụ nhiều phiên liên tiếp nhưng **không giới hạn thời gian chờ client**; phải có owner dừng dịch vụ nếu không có phiên thử. Không dùng `0.0.0.0` để bind rộng hơn yêu cầu khi chính sách chỉ cho phép interface test.

**Cần khởi chạy server lại** cho mỗi phép thử khi dùng one-off. Nếu phép thử gồm nhiều lượt, có thể dùng server quản lý trong lab với ACL/giám sát thay vì tự ý mở port lâu dài.

## 4. Chiều mặc định: client gửi tới server

Lệnh nền tảng có giới hạn:

~~~bash
# Client → server, TCP, 1 stream, 12 giây.
iperf3 -c 198.51.100.20 -p 5201 \
  -t 12 -O 2 -i 1 -P 1
~~~

Ý nghĩa:

- `-c`: chạy client tới iperf3 server đã chỉ định.
- `-p 5201`: port dịch vụ; là kết nối test, **không kiểm tra port ứng dụng HTTPS/443**.
- `-t 12`: giai đoạn test được yêu cầu khoảng 12 giây theo semantics tool.
- `-O 2`: bỏ qua giai đoạn khởi động đầu trong thống kê phục vụ tính toán theo implementation.
- `-i 1`: in interval khoảng 1 giây giúp quan sát biến động.
- `-P 1`: một TCP data stream, phù hợp để so với một connection ứng dụng.

**Mặc định throughput data đi client → server.** Ghi rõ điểm nào là client và server trong báo cáo; nếu chuyển hai vai trò, chiều địa lý cũng thay đổi.

### 4.1. Đừng gọi iperf3 TCP throughput là tốc độ tải HTTP

TCP iperf3 chủ động đưa data và đo TCP flow. Một HTTP download còn chịu file server, disk/cache, TLS, HTTP/2 multiplexing, proxy, application logic, CDN và client consumption. Kết quả `iperf3 = 500 Mbps` chỉ nói về iperf3 path/flow, không chứng minh ứng dụng sẽ tải file ở 500 Mbps.

### 4.2. Nguồn và đích iperf3 khác “người dùng” và “máy chủ”

Khi chạy `iperf3 -c` tại một branch host, chiều mặc định là **branch → datacenter** dù ứng dụng thật đang **download datacenter → branch**. Nếu chỉ chạy mặc định, người điều tra có thể đo đúng đường upload rồi kết luận sai về download.

## 5. Chiều ngược với -R: server truyền dữ liệu về client

Lệnh:

~~~bash
# Server → client data, vẫn kết nối control từ client tới server.
iperf3 -c 198.51.100.20 -p 5201 \
  -R -t 12 -O 2 -i 1 -P 1
~~~

`-R` đổi **vai trò gửi dữ liệu**: server iperf3 gửi xuống client, giúp mô phỏng **download** của chi nhánh. Nó không có nghĩa client tự biến thành iperf3 server mới hoặc server tự kết nối control trở lại như một phép đo hoàn toàn độc lập.

### 5.1. Cần kiểm tra policy hai hướng

Thành công mặc định nhưng `-R` chậm/lỗi có thể liên quan:

- Đường truyền **server → client** có link capacity, queue hoặc congestion khác.
- QoS/shaping theo ingress/egress và theo source/destination.
- Firewall/ACL hoặc NAT state và cổng/flow dữ liệu.
- Return route bất đối xứng và WAN tunnel path.
- CPU sender khi server phát data hoặc CPU receiver khi client nhận.
- NIC/driver RX drops, offload, MTU/MSS hoặc TCP loss theo hướng đó.

**Không tự gán cho “ISP download lỗi”**. Kiểm tra packet counters và route/flow đúng hướng, CPU và cùng thời điểm. Hai phía có thể không đi trên đường đối xứng.

### 5.2. So hai chiều nên chạy tách lần trước

Trong chẩn đoán ban đầu:

~~~text
Lượt 1: client → server, P=1, t=12, O=2
Lượt 2: server → client, P=1, t=12, O=2, -R
Lượt 3: lặp từng chiều nếu điều kiện tải biến động
~~~

Tránh thay đổi `-P`, `-t`, địa chỉ đích hoặc Wi-Fi/VPN giữa hai lượt. Chạy liên tục sát nhau vẫn có thể gặp thay đổi congestion, nên ghi **UTC, CPU, background traffic, link utilization và idle interval**.

## 6. Hai chiều đồng thời với --bidir: phép đo khác hẳn hai lượt tuần tự

Một số phiên bản iperf3 hỗ trợ `--bidir` để gửi/nhận dữ liệu **đồng thời**:

~~~bash
# CHỈ LAB/change window có quyền, kiểm tra version hỗ trợ --bidir.
iperf3 -c 198.51.100.20 -p 5201 \
  --bidir -t 10 -O 2 -i 1 -P 1
~~~

**Khác biệt:**

- Chạy `iperf3` mặc định rồi `-R` **tuần tự** đo hai trạng thái ít cạnh tranh lẫn nhau hơn.
- `--bidir` tạo traffic cả hai chiều **cùng thời điểm**, có thể gây tranh chấp link, CPU, queue và tác động lên ACK/control traffic.
- Trên đường truy cập chia sẻ tài nguyên (Wi-Fi, DOCSIS, tunnel CPU, half-duplex link hoặc thiết bị queue chung), hai chiều đồng thời có thể chậm hơn mỗi chiều chạy riêng.
- Một link full-duplex 1 Gbps về lý thuyết có khả năng ở mỗi chiều, nhưng **thực tế vẫn bị giới hạn bởi host, switch, firewall, NIC, congestion và policy**.

**Không lấy tổng của hai chiều --bidir rồi gọi là tốc độ download một chiều.** Báo riêng thông lượng của **mỗi hướng** và điều kiện đồng thời. Nếu tool không nhận `--bidir`, ghi **unsupported version**, không xem là lỗi mạng.

### 6.1. Khi nào đáng chạy --bidir?

Chỉ khi vấn đề thật liên quan traffic hai chiều, chẳng hạn replication đồng thời upload/download, hoặc cần kiểm chứng tranh chấp đường/queue. Nếu đang điều tra “download chậm”, ưu tiên `-R` riêng trước để tránh chính bài test làm nghẽn uplink ACK/control.

## 7. Số luồng TCP: P=1, P=4 và P=8 đo điều gì?

Tùy chọn `-P N` yêu cầu **N parallel data streams** trong phép thử TCP phổ biến. Mỗi TCP flow có congestion control/window/RTT và trạng thái riêng, nhưng vẫn dùng chung NIC, route, bottleneck và tài nguyên server.

~~~text
P=1:
  1 TCP data connection =====================>

P=4:
  TCP stream 1 ==============================>
  TCP stream 2 ==============================>
  TCP stream 3 ==============================>
  TCP stream 4 ==============================>
                 Tổng = sum throughput streams
~~~

Nhiều luồng có thể tăng tổng throughput khi một luồng đơn bị giới hạn bởi RTT, congestion window, flow-specific shaping hoặc CPU processing per stream. Nhưng nhiều luồng cũng **cạnh tranh băng thông với nhau và với ứng dụng thật**, và có thể che các lỗi single-flow.

### 7.1. Ví dụ kết quả minh họa

| Bài thử | Client→server tổng TCP throughput | Giả thuyết cần phân biệt |
| --- | ---: | --- |
| P=1, 12s | 90 Mbps | Single flow có thể bị giới hạn |
| P=4, 12s | 320 Mbps | Nhiều flow tận dụng tổng capacity tốt hơn |
| P=8, 12s | 335 Mbps | Lợi ích thêm ít; có thể gần một bottleneck |
| P=1, reverse | 70 Mbps | Chiều ngược có khác biệt |
| P=4, reverse | 280 Mbps | So concurrency theo chiều ngược |

Đây là **số liệu giả định**, không phải ngưỡng chẩn đoán chuẩn. Tăng từ P=1 lên P=4 **không chứng minh** “TCP window sai” hoặc “ISP bóp một kết nối”: còn CPU, sender/receiver processing, pacing, congestion control, VPN offload, per-flow policy và packet loss.

### 7.2. Đừng biến P=4 thành mặc định đo mọi ứng dụng

Một ứng dụng tải một file qua **một TCP connection** có thể chỉ đạt 90 Mbps trong khi iperf3 P=4 đạt 320 Mbps. Từ đó, đúng nhất là: **nhiều luồng đồng thời có tổng throughput cao hơn một luồng trong điều kiện đo**. Không được hứa ứng dụng sẽ đạt 320 Mbps nếu nó chỉ dùng một flow hoặc qua TLS/proxy khác.

Ngược lại, ứng dụng HTTP/2 hoặc gRPC multiplex nhiều streams **trên một TCP connection** không tương đương `iperf3 -P 4`, vì TCP congestion control vẫn áp cho **một TCP connection**.

### 7.3. Những nguy cơ khi tăng P quá cao

- Tạo nhiều flow cạnh tranh queue, gây latency và loss cho người khác.
- Che nghẽn của single flow bằng tổng nhiều congestion windows.
- Đánh vào per-flow ECMP paths khác nhau, làm kết quả phản ánh **nhiều đường**, không phải một đường.
- Khi mở quá nhiều connection, client/server CPU, memory/socket descriptors hoặc firewall conntrack có thể thành bottleneck.
- Thay đổi traffic classification do QoS/ECMP/NAT per-flow hashing.

**Chọn P=1 làm baseline**; chỉ tăng P nếu có câu hỏi rõ ràng và được phép. Không mặc định thử P=32/64/128 trên mạng sản xuất.

## 8. Thời gian chạy -t: quá ngắn và quá dài đều dễ sai

Tùy chọn `-t SECONDS` quyết định thời lượng bài test theo tool. Thời gian cần đủ để nhìn giai đoạn **startup**, **ổn định tương đối** và có thể phát hiện **burst/congestion** nhưng không kéo dài không cần thiết.

### 8.1. Ba khoảng thường gặp

~~~text
Throughput
  ^
  |            ________ plateau giả định ______
  |           /                                  \___ congestion
  |          /
  |         /
  |________/__________________________________________> time
      startup      steady-ish             later events
~~~

- **Startup:** TCP bắt đầu, window/cwnd còn nhỏ hoặc liên quan slow start và initial scheduling.
- **Giữa phép thử:** có thể tiệm cận mức throughput ổn định theo RTT, congestion và capacity.
- **Sau một khoảng:** có thể xuất hiện shaping, token bucket hết burst credit, CPU nhiệt/throttling, queue buildups hoặc traffic nền đổi.

Một test 2 giây trên đường RTT cao có thể chủ yếu đo khởi động. Một test 5 phút có thể gây ảnh hưởng, trong khi sự cố chỉ cần phép đo 12 giây để tách hai hướng.

### 8.2. Chọn thời gian theo mục tiêu

| Mục tiêu | Cấu hình minh họa có giới hạn | Giới hạn kết luận |
| --- | --- | --- |
| Kiểm tra server/flow hoạt động | `-t 5 -P 1` và giới hạn rate nếu phù hợp | Chưa đại diện throughput ổn định |
| So cơ bản hai chiều | `-t 12 -O 2 -i 1 -P 1` | Chỉ trong cửa sổ 12 giây |
| So P=1 và P=4 | Giữ cùng `-t 12 -O 2` | Cần kiểm soát CPU/traffic nền |
| Xác nhận shaping sau thời gian | Phép dài hơn **khi được phê duyệt**, theo dõi interval | Test có thể tác động mạng |
| So UDP jitter/loss | `-u -b 1M -t 10 -i 1` | Rate đặt là offered load, không phải link capacity |

Các thời gian này là **minh họa phương pháp**, không phải quy chuẩn áp dụng mọi mạng. Trên WAN RTT cao hoặc mạng biến động nhiều, cửa sổ 12 giây có thể chưa đủ ổn định; cần giải thích lý do chọn và quyền thực hiện.

## 9. Omit -O và interval -i: tránh trộn startup vào steady state

### 9.1. `-O` dùng để làm gì?

`-O N` yêu cầu **bỏ qua N giây đầu của bài test khi tính thống kê theo cách công cụ hỗ trợ**, nhằm giảm ảnh hưởng startup/TCP slow start. Với `-t 12 -O 2`, báo cáo tổng sau omit tập trung vào giai đoạn được tính, còn interval output có thể vẫn thể hiện giai đoạn đầu tùy phiên bản.

**Không viết “test chạy 10 giây” khi thực tế `-t 12` với 2 giây omit**: cần ghi cả tổng thời gian và phần bị loại. Nếu `-O` lớn gần bằng `-t`, kết quả có thể không đủ mẫu đại diện.

### 9.2. `-i 1` để xem xu hướng, không chỉ lấy một số cuối

Ví dụ giả định:

~~~text
Interval           TCP throughput
0-1 sec             30 Mbits/s
1-2 sec             85 Mbits/s
2-3 sec            210 Mbits/s
3-4 sec            320 Mbits/s
4-5 sec            310 Mbits/s
5-6 sec            120 Mbits/s
6-7 sec             95 Mbits/s
...
~~~

Nếu chỉ lấy một số cuối, bạn có thể bỏ lỡ thời điểm **bắt đầu tụt tốc độ**. Nhưng mỗi interval 1 giây vẫn có nhiễu do scheduling, RTT, buffering, TCP cwnd, reporting granularity; không gọi một interval đơn là một “thời điểm mạng chắc chắn bị lỗi”.

### 9.3. Dùng cùng O và i khi so các lượt

Để phép so công bằng:

- Giữ cùng `-t`, `-O`, `-i`.
- Giữ cùng đích, port, IP family, route/source, host CPU/network conditions.
- Lặp ít nhất một vài lượt có giới hạn để thấy biến thiên, ghi thứ tự và khoảng nghỉ.
- Nếu thay **chỉ một biến** (chiều, P hoặc thời lượng), ghi các biến còn lại bất biến.

**Không kết luận từ hai kết quả khác nhau** nếu lượt đầu P=1 trong 5 giây và lượt sau P=8 trong 60 giây: đã thay ít nhất hai tham số quan trọng.

## 10. Thiết kế ma trận đo theo chiều, số luồng và thời gian

Một ma trận dễ phân tích bắt đầu bằng baseline rồi thay **một chiều**:

| ID | Dữ liệu | Số luồng | Thời gian | Omit | Câu hỏi |
| --- | --- | ---: | ---: | ---: | --- |
| A1 | Client → server | 1 | 12s | 2s | Single-flow upload baseline |
| A2 | Server → client `-R` | 1 | 12s | 2s | Single-flow download |
| B1 | Client → server | 4 | 12s | 2s | Tổng 4 flow upload |
| B2 | Server → client `-R` | 4 | 12s | 2s | Tổng 4 flow download |
| C1 | Client → server | 1 | 20s | 2s | Có giảm tốc theo thời gian? |
| C2 | Server → client | 1 | 20s | 2s | Chiều ngược có giảm tốc? |
| D1 | Bidirectional | 1 mỗi chiều theo tool | 10s | 2s | Có tranh chấp khi đồng thời? |

**Không nhất thiết chạy hết**. Trong production, nhiều bài test có thể không được phép. Chọn các phép phân biệt giả thuyết quan trọng nhất với tổng traffic tối thiểu.

### 10.1. Thứ tự chạy để tránh nhiễu

- Luôn ghi **UTC, host load, traffic nền, interface counters** ngay trước mỗi lượt.
- Chạy A1, A2 riêng (có khoảng nghỉ và đồng bộ điều kiện).
- Chỉ thêm B1/B2 nếu cần biết multi-flow và được phê duyệt.
- Chỉ thêm C1/C2 nếu triệu chứng là giới hạn theo thời gian.
- Chỉ thêm D1 khi cần simultaneous bidirectional test và đủ quyền/tài nguyên.

Thứ tự A1 rồi A2 có thể bị ảnh hưởng bởi tải nền đổi theo thời gian. Có thể đối chiếu **A1 → A2 → A1** trong cửa sổ cho phép để thấy drift, không giả định network luôn ổn định.

### 10.2. Phương pháp một biến tại một thời điểm

~~~text
A1: -P 1 -t 12 -O 2
B1: -P 4 -t 12 -O 2
=> Biến đổi: chỉ P.

A1: default, -P 1 -t 12 -O 2
A2: -R, -P 1 -t 12 -O 2
=> Biến đổi: chỉ chiều data.

A1: -t 12 -P 1 -O 2
C1: -t 20 -P 1 -O 2
=> Biến đổi: thời gian test.
~~~

Khi cần đổi cả ba biến vì đặc điểm ứng dụng, ghi rõ đó là **kịch bản tải ứng dụng** chứ không còn thí nghiệm cô lập một nguyên nhân.

## 11. Các lệnh TCP mẫu trên Linux/macOS

**Yêu cầu:** server `iperf3` đang chạy có quyền trên địa chỉ thật; `198.51.100.20` chỉ minh họa. Câu lệnh không được phép dùng với server lạ trên Internet.

~~~bash
# Mốc UTC và version trước khi test.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
iperf3 --version

# Baseline một luồng, client -> server.
iperf3 -c 198.51.100.20 -p 5201 -P 1 -t 12 -O 2 -i 1

# Reverse một luồng, server -> client.
iperf3 -c 198.51.100.20 -p 5201 -P 1 -R -t 12 -O 2 -i 1

# Chỉ khi được phép tạo tải bốn luồng.
iperf3 -c 198.51.100.20 -p 5201 -P 4 -t 12 -O 2 -i 1

# Chỉ khi --bidir hỗ trợ và có quyền chạy đồng thời.
iperf3 -c 198.51.100.20 -p 5201 --bidir -P 1 -t 10 -O 2 -i 1
~~~

Nếu macOS không có GNU `date -u` định dạng này theo shell đã dùng, xem manual; iperf3 flags phải được kiểm tra theo `iperf3 --help` của package đang cài. Không đổi interface/route/MTU để ép chạy test.

### 11.1. Buộc family hoặc source IP khi cần kiểm soát

~~~bash
# Ép IPv4 nếu server hostname có A và AAAA và version hỗ trợ.
iperf3 -4 -c iperf-test.example.test -P 1 -t 10 -O 2

# Ép IPv6, chỉ khi mạng/service test thực hỗ trợ.
iperf3 -6 -c iperf-test.example.test -P 1 -t 10 -O 2

# Bind local source IP hợp lệ khi cần xác định rõ egress:
# iperf3 -B 192.0.2.20 -c 198.51.100.20 -P 1 -t 10
~~~

`-4`/`-6` có thể làm traffic qua **đường khác** do dual-stack, VPN, proxy hoặc routing policy. Nếu cần đo cùng một dịch vụ ứng dụng dual-stack, luôn ghi family và source address thực. `-B` có thể không đủ để ép một VRF/interface có policy routing phức tạp, và sẽ lỗi nếu source IP không có trên host.

## 12. Windows PowerShell: phép thử tương đương nhưng không giả định shell giống Linux

Nếu iperf3 binary được tổ chức cài/cho phép và nằm trong PATH, PowerShell có thể gọi `iperf3.exe`. Tránh download executable từ nguồn không được phê duyệt trong lúc sự cố.

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

iperf3.exe --version

# Client -> server, một TCP stream.
iperf3.exe -c 198.51.100.20 -p 5201 -P 1 -t 12 -O 2 -i 1

# Reverse download về client.
iperf3.exe -c 198.51.100.20 -p 5201 -P 1 -R -t 12 -O 2 -i 1

# Bốn TCP streams chỉ khi được phê duyệt.
iperf3.exe -c 198.51.100.20 -p 5201 -P 4 -t 12 -O 2 -i 1
~~~

Trước/sau phép đo có thể **chỉ đọc**:

~~~powershell
Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed, InterfaceDescription

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedPacketErrors, ReceivedDiscardedPackets

Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, InterfaceMetric, NlMtu
~~~

Các adapter thống kê tùy driver, counters có thể không đủ trên VPN/virtual NIC. Nếu PowerShell `iperf3.exe` báo không tìm thấy chương trình, đó là lỗi cài đặt/PATH, **không phải băng thông 0**. Nếu client gọi server bằng hostname, DNS A/AAAA selection có thể ảnh hưởng hướng đi; ghi IP thực.

## 13. Đọc output TCP: interval, sender, receiver và retransmissions

Một output iperf3 có thể có:

~~~text
[ ID] Interval           Transfer      Bitrate          Retr
[  5]   2.00-3.00 sec      37.0 MBytes   310 Mbits/sec      3
[  5]   3.00-4.00 sec      39.0 MBytes   327 Mbits/sec      1
...
[  5]  0.00-12.00 sec      ...           ...              sender
[  5]  0.00-12.00 sec      ...           ...              receiver
~~~

Đây là **định dạng minh họa**; bản iperf3, OS, lựa chọn omit và nhiều streams có thể đổi format. Phải xem **khối summary thật**, interval được tính và role sender/receiver.

### 13.1. Throughput và đơn vị

- `Transfer` biểu thị lượng dữ liệu chuyển theo thống kê của tool.
- `Bitrate` thường là **bit/giây**, không phải byte/giây.
- 1 Mbps theo đơn vị thập phân thường là **1.000.000 bit/s**, khoảng **0,125 MB/s** nếu MB là 1.000.000 byte.
- Network throughput iperf3 không bằng **goodput của HTTP body** sau TLS/proxy và lưu trữ.

Ví dụ **400 Mbits/s** tương ứng khoảng **50 MBytes/s** về đơn vị decimal, nhưng không được hứa download file thực 50 MB/s vì ứng dụng và overhead khác.

### 13.2. Sender khác receiver

Nếu sender report 340 Mbps và receiver 310 Mbps, cần phân biệt:

- Khoảng thời gian báo cáo có khớp không?
- TCP send-side statistics và receive-side bytes có độ trễ do in-flight buffers/termination không?
- Kết quả là single stream hay sum của P streams?
- Có retransmissions, loss hay đo chưa ổn định không?
- Tool/version có áp `-O` giống nhau vào summary không?

**Không lấy sender−receiver làm tỉ lệ packet loss một cách tự động**, đặc biệt với TCP, vì số này không phải phép đo trực tiếp dropped IP packets. TCP retransmissions cũng không tương đương 1:1 với số packet bị mất trên router.

### 13.3. Retransmissions là tín hiệu, không phải nguyên nhân

TCP Retr trong iperf3 có thể phản ánh retransmission events theo thống kê TCP stack nhưng:

- Không chỉ ra hop nào gây loss.
- Có thể liên quan congestion, reordering, MTU/PMTU, NIC offload hoặc policy.
- Không tự đồng nghĩa “ISP packet loss X%”.
- Mỗi stream có thể có retransmissions khác nhau; tổng cần đọc theo tool.

Muốn xác định nguyên nhân, xem `ss -ti`, NIC/drop counters, RTT/cwnd và packet capture giới hạn tại đúng flow, so sender/receiver theo thời gian.

## 14. TCP single flow bị giới hạn: RTT, congestion window và BDP

Một TCP connection cần đủ **in-flight data** để tận dụng link có RTT cao. Khái niệm **Bandwidth–Delay Product (BDP)**:

\[
\mathrm{BDP\ (bits)} = \mathrm{bandwidth\ (bit/s)}\times \mathrm{RTT\ (s)}
\]

Giả sử đường có khả năng truyền lý thuyết **500 Mbits/s** và RTT **80 ms**:

\[
500\,000\,000 \times 0.08 = 40\,000\,000\ \mathrm{bits}
\]

Tương đương khoảng **5.000.000 byte** dữ liệu in-flight để duy trì tốc độ đó trong điều kiện lý tưởng. Nếu actual congestion/receive window hoặc sender application không cho đủ dữ liệu in-flight, một TCP flow có thể không sử dụng hết link.

**Đây là ví dụ tính toán**, không phải chỉ dẫn chỉnh TCP buffer lên 5 MB trên mọi host. TCP autotuning, congestion control, PMTU/MSS, loss, queue và application behavior đều ảnh hưởng; nhiều flow với P=4 có thể làm tổng tăng nhưng **không chứng minh BDP là nguyên nhân**.

### 14.1. Cần xét hai loại cửa sổ

- **Congestion window (cwnd):** giới hạn số data in-flight theo thuật toán TCP/congestion và phản hồi mạng.
- **Receive window (rwnd):** giới hạn theo khả năng nhận/buffer của đích; TCP window scaling có thể quan trọng.

Nếu performance chậm dù link nhàn, cần xem RTT, cwnd, rwnd/window scaling và retransmissions trên flow thật. **Không chỉnh `sysctl`, `iperf3 -w` hay congestion algorithm theo phỏng đoán**: đó là thay đổi biến của thí nghiệm và có thể làm kết quả khó so.

### 14.2. -P cao không đảm bảo link đã “đạt chuẩn”

Nhiều TCP flows có thể dùng các ECMP routes khác nhau hoặc bị QoS per flow; tổng cao chỉ nói về nhiều flows. Nếu mục tiêu là một ứng dụng TCP connection duy nhất, P=1 có ý nghĩa hơn. Nếu mục tiêu là tổng khả năng server phục vụ nhiều clients, nhiều luồng có ý nghĩa hơn nhưng chưa giống nhiều **machines** hoặc TLS sessions thực.

## 15. UDP iperf3: -u, -b, -l và khác biệt với TCP

UDP không có cơ chế TCP congestion/retransmission giống TCP và không có “tối đa tự động” tương đương TCP. Với iperf3, `-u` chọn UDP test, `-b` đặt **target sending bitrate**, và `-l` xác định application datagram/buffer length theo tool.

~~~bash
# CHỈ LAB/được cấp quyền: UDP client -> server.
# 1 Mbit/s, 10 giây, datagram size 1200 bytes, 1 stream.
iperf3 -c 198.51.100.20 -p 5201 \
  -u -b 1M -l 1200 -P 1 -t 10 -i 1

# Nếu cần so chiều reverse, version cho phép -R với UDP:
iperf3 -c 198.51.100.20 -p 5201 \
  -u -R -b 1M -l 1200 -P 1 -t 10 -i 1
~~~

**Không mặc định chạy UDP `-b 0` hay `-b 1G` để thử “tốc độ tối đa”**: có thể saturate link, gây packet loss và ảnh hưởng dịch vụ. Hãy chọn offered load thấp, có quyền và tăng từng mức có kế hoạch trong lab nếu mục tiêu đòi hỏi.

### 15.1. Offered load, received rate, loss và jitter

| Chỉ số UDP | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Target bitrate `-b` | Tốc độ client/server cố gắng phát | Không bảo đảm rate thực đạt mục tiêu |
| Sender rate | Tốc độ app/host phát theo tool | Không chứng minh receiver đã nhận |
| Receiver rate | Dữ liệu UDP mà endpoint iperf3 nhận/đếm | Không tương đương app real-time decoder |
| Packet loss % | Datagrams bị thiếu trong sequence space của test | Không định vị hop gây loss |
| Jitter | Biến thiên thời gian đến theo thuật toán tool | Không phải latency trung bình, không phải RTT |
| Out-of-order | Gói tới ngoài thứ tự khi backend báo | Không nhất thiết là loss |

Một UDP test ở **1 Mbit/s** có loss ≈0 không chứng minh link đạt 500 Mbps, mà chỉ cho thấy **đường UDP thử nghiệm ở tốc độ, datagram size, chiều và thời gian đó**.

### 15.2. Datagram length và MTU

Datagram UDP lớn có thể vượt PMTU, tạo fragmentation hoặc bị drop tùy IPv4/IPv6/DF/policy. Ví dụ UDP payload 1200 bytes thường phù hợp với nhiều đường nhưng **không phải bảo đảm qua mọi tunnel**, vì còn IP, UDP và encapsulation headers.

Nếu thay `-l` đồng thời với `-b`, số datagrams/s và khả năng fragmentation đều đổi. Muốn xác định yếu tố size, giữ **rate và direction** tương đương rồi thay **chỉ datagram length** trong lab.

### 15.3. UDP/QUIC thực không hoàn toàn giống UDP iperf3

QUIC có ACK, congestion control, PMTU discovery, stream scheduling và encryption riêng. UDP iperf3 đơn giản không mô phỏng đầy đủ QUIC/HTTP3 hoặc VoIP codec/jitter buffer. Không kết luận “QUIC sẽ ổn” chỉ vì UDP iperf3 loss 0 ở 1 Mbit/s.

## 16. JSON và log: lưu bằng chứng có thể tái lập

Một số phiên bản iperf3 hỗ trợ `-J` để xuất JSON, thuận tiện xử lý nhiều phép thử. Ví dụ **chỉ minh họa câu lệnh trong tài liệu**, không tự ghi file ở môi trường người dùng:

~~~bash
# Đọc output JSON ra stdout, một lượt có giới hạn.
iperf3 -c 198.51.100.20 -p 5201 \
  -P 1 -t 12 -O 2 -i 1 -J
~~~

Ghi rõ:

- Cả **client/server version** và command line.
- UTC trước/sau đo, IP thực, interface, port, direction, TCP/UDP, P/t/O/i.
- Rate limit, `-l` với UDP, `-w` hoặc extra flags nếu có.
- Lỗi/tool exit status, sender/receiver, sum/per-stream interval.
- CPU utilization, NIC counters, firewall/QoS telemetry và background traffic.

**JSON không làm phép đo tự nhiên trở nên đúng hơn.** Nếu endpoint sai, server CPU saturate hoặc packet capture thiếu, JSON chỉ lưu một số liệu có điều kiện.

### 16.1. Giải thích sai thường gặp khi so JSON

Tránh so `sum_sent` từ một lượt với `sum_received` từ lượt khác hoặc chỉ lấy giá trị `end` mà không xem duration. Với P>1, iperf3 có thể in mỗi stream và aggregate sum; không cộng tổng aggregate **một lần nữa** vào tổng từng streams.

Output field names/schema khác phiên bản; khi cần automation, xác minh fields thật của đúng binary, không sao chép code parser chưa được kiểm thử.

## 17. Đọc CPU, NIC và packet capture để tách bottleneck

Một kết quả throughput thấp có thể do **endpoint**, không phải mạng. Thu dữ liệu cùng cửa sổ:

### 17.1. Linux: các lệnh chỉ đọc

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Route/interface thực tới server.
ip route get 198.51.100.20
ip -br link
ip -s link show dev eth0

# TCP socket/RTT/cwnd nếu có quyền và đúng thời điểm.
ss -ti

# Driver stats (phụ thuộc NIC).
sudo ethtool -S eth0

# CPU và load baseline.
uptime
~~~

Lưu ý `ss -ti` có thể in nhiều connections; cần xác định socket thuộc iperf3 qua local/remote IP:port thay vì suy từ một record bất kỳ. `ip route get` ở namespace mặc định không thay cho route container/VRF đặc biệt.

### 17.2. Windows: chỉ đọc resource counters

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedDiscardedPackets, ReceivedPacketErrors

Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

### 17.3. Packet capture chỉ khi thật sự cần

Một capture ngắn có thể giúp quan sát TCP SYN/MSS, ACK, retransmission và ICMP errors trên đúng flow; nhưng capture trên interface tốc độ cao có **rủi ro dropped packets ngay tại công cụ**. Cần ghi chính xác filter, snaplen, actual start/end và dropped-by-kernel/NIC nếu có.

~~~bash
# CHỈ tại endpoint được phép, trong 12 giây hoặc 200 packets.
sudo timeout -s INT 12 tcpdump -ni eth0 -c 200 -s 128 \
  'tcp and host 198.51.100.20 and port 5201'
~~~

Ghi chú: với `-P 4`, cần xem tất cả data stream tuples và control flow; filter theo một port cụ thể có thể bỏ traffic cần thiết tùy implementation/port mapping. Không xem pcap thiếu packet như bằng chứng mạng làm mất gói khi capture drops chưa được kiểm tra.

### 17.4. Máy thử có thể là bottleneck

- Một core CPU cao do VPN encryption/TLS? iperf3 không dùng TLS nhưng VPN có thể mã hóa outer packets.
- Client/Server NIC speed giới hạn hoặc driver RX drops.
- Virtualization, vCPU scheduling, shared cloud instance bandwidth.
- MTU/MSS hoặc PMTU black hole làm retransmissions tăng.
- Wi-Fi contention/interference làm RTT/loss tăng theo load.
- Firewall/NAT/conntrack hoặc QoS shaping khác giữa hai chiều.
- Storage không phải bottleneck chính của iperf3 vốn **không benchmark disk**, nhưng log/file output có thể tạo overhead.

Không nâng TCP buffer hoặc đổi congestion control trước khi phân biệt **host CPU/NIC**, mạng và ứng dụng.

## 18. Những bẫy phổ biến khi thiết kế phép đo

### 18.1. Đổi hai biến cùng lúc

Lượt đầu P=1/t=5, lượt sau P=8/t=30 đạt throughput khác. Không biết do **số luồng, thời gian warm-up hay traffic nền**. Chạy ma trận thay từng biến.

### 18.2. Dùng chiều mặc định để giải thích download chậm

Client ở chi nhánh gửi data tới datacenter; HTTP download thật là chiều ngược. Phải dùng `-R` hoặc đặt đúng vai trò theo topology.

### 18.3. Gộp --bidir với tổng hai lượt riêng

Hai chiều đồng thời tạo congestion/queue/CPU competition. Phải báo riêng direction và thời điểm; không so trực tiếp như cùng điều kiện nếu một bên là sequential.

### 18.4. Dùng P=8 để tuyên bố một flow đạt line rate

P=8 dùng nhiều TCP congestion windows có thể qua ECMP/queues khác nhau. Chỉ chứng minh aggregate của tám flows, không chứng minh một flow đạt tổng đó.

### 18.5. UDP -b lớn rồi gọi loss là lỗi tự nhiên của mạng

Tự tạo traffic vượt link/queue sẽ gây loss; đó có thể là hệ quả của **offered load**, không phải lỗi khi traffic thật ở mức thấp. Cần đo ở mức rate có quyền và ghi rõ target.

### 18.6. Chỉ đọc một số aggregate cuối

Có thể bỏ lỡ startup, 5 giây cuối tụt vì shaping hoặc CPU. Đọc interval `-i`, sender/receiver và CPU/link metrics.

### 18.7. Bỏ quên server-side CPU và network interface

Client thấy 80 Mbps, nhưng server chỉ có NIC 100 Mbps hoặc vCPU bị throttle. Điều tra endpoint trước khi đổ lỗi WAN.

### 18.8. Lấy TCP Retr làm “packet loss percent”

Retr là thống kê retransmissions của TCP, không trực tiếp quy thành % dropped packets ở router. So capture/ACK, NIC counters và time alignment.

### 18.9. Kết luận app tốt vì iperf3 tốt

iperf3 không đo DNS, TLS certificate, HTTP 502, gRPC deadline hoặc disk I/O của app. Một ứng dụng chậm có thể do lớp khác hoặc đi qua proxy path khác.

### 18.10. Bỏ qua chính iperf3 version/compatibility

Một flag `--bidir` không hỗ trợ hoặc iperf2-server/iperf3-client mismatch gây lỗi công cụ; đây không phải “mạng 0 Mbps”.

### 18.11. Không ghi traffic nền

Backup/replication hoặc sự kiện QoS cùng thời gian có thể làm A1/A2 khác, dù route không đổi. Ghi UTC và background utilization; không dùng hai phép đo cách nhau nhiều giờ để kết luận chiều WAN asymmetry.

### 18.12. Không giới hạn tải thử

Test nhiều TCP streams hoặc UDP bitrate cao có thể làm ảnh hưởng dịch vụ mạng và khiến chính phép thử sinh congestion. Có quyền, kế hoạch và điều kiện dừng trước khi chạy.

## 19. Mười tình huống chẩn đoán có lời giải

### Tình huống A — Download chậm, phép đo mặc định lại nhanh

**Dữ liệu:** client branch chạy `iperf3 -c server -P 1` được 600 Mbps, nhưng HTTP download từ datacenter về branch chỉ 90 Mbps. `-R -P 1` cũng khoảng 100 Mbps.

**Diễn giải:** phép đo mặc định thử **branch→datacenter**, không đúng chiều download; reverse test ủng hộ bất đối xứng về khả năng vận chuyển giữa hai hướng. Cần kiểm tra QoS/shaping, route, receiver NIC, CPU, TCP loss chiều server→client. Không tự kết luận ISP lỗi.

### Tình huống B — P=1 thấp, P=4 cao

**Dữ liệu:** P=1/t=12 đạt 80 Mbps; P=4/t=12 đạt 310 Mbps, cùng chiều. RTT 90 ms, một connection ứng dụng đơn chậm.

**Diễn giải:** multi-flow aggregate cao hơn, có thể liên quan cwnd/BDP, per-flow policy hoặc ECMP. Không tự khẳng định cần `tcp_rmem` lớn hơn. Xem TCP RTT/cwnd/rwnd, retransmissions, CPU và đường đi từng flow.

### Tình huống C — P=4 chỉ cải thiện rất ít

**Dữ liệu:** P=1 đạt 92 Mbps, P=4 đạt 95 Mbps, NIC host test là 100 Mbps.

**Diễn giải:** có khả năng một bottleneck ~100 Mbps tại NIC/link hoặc policy; xem negotiated link speed, switch/QoS, CPU. Không cần tăng P=64; nó có thể chỉ tạo thêm congestion.

### Tình huống D — 2 giây đầu nhanh rồi giảm

**Dữ liệu:** interval 0–2s đạt 500 Mbps, các giây sau khoảng 100 Mbps; lặp lại cùng pattern.

**Diễn giải:** có thể traffic shaping token bucket burst, queue/drop, CPU throttling hoặc workload nền. Giữ P=1, test duration đủ để thấy pattern theo cửa sổ được phép; ghép policy/device counters và CPU. Không tuyên bố shaper tồn tại chỉ từ một interval.

### Tình huống E — Bidirectional chậm hơn hai lượt tuần tự

**Dữ liệu:** mặc định đạt 300 Mbps, `-R` đạt 280 Mbps khi chạy riêng; `--bidir` mỗi chiều chỉ còn 170 Mbps.

**Diễn giải:** simultaneous traffic có thể tranh chấp CPU, Wi-Fi airtime, queues, VPN encryption hoặc shared link resource. Không cộng 170+170 rồi gọi “mạng chỉ 340 Mbps tổng” nếu hai phép đo có điều kiện khác; cần kiểm tra hướng, RTT và queue under load.

### Tình huống F — UDP loss cao ở mức offered load vượt link

**Dữ liệu:** UDP `-b 200M` trên access link 100 Mbps cho receiver 90 Mbps, packet loss cao; UDP `-b 10M` gần như không loss.

**Diễn giải:** mức gửi 200 Mbps vượt khả năng link, nên loss không chứng minh mạng có vấn đề khi tải 10 Mbps. Hạn chế tải trong môi trường được phép, tăng dần nếu cần xác định điểm bắt đầu congestion, ghi sender/receiver và jitter.

### Tình huống G — iperf3 TCP thành công nhưng HTTPS lỗi TLS

**Dữ liệu:** TCP iperf3 giữa hai host đạt 500 Mbps; HTTPS tới public URL bị lỗi certificate verify. 

**Diễn giải:** iperf3 không thực hiện handshake TLS/HTTP của URL và có thể dùng endpoint/path khác. Điều tra SNI/certificate chain/trust store, proxy/CDN, không tăng P hay băng thông.

### Tình huống H — Sender/receiver chênh lệch

**Dữ liệu:** sender báo khoảng 350 Mbps, receiver khoảng 315 Mbps trong một lượt. Reporter chỉ đọc sender và tuyên bố “băng thông chắc chắn 350 Mbps”.

**Diễn giải:** phải kiểm tra duration/omit alignment, TCP in-flight/counters, retransmissions, stream aggregation và tool version. Báo cả hai, không tự gọi 35 Mbps chênh lệch là packet loss trực tiếp.

### Tình huống I — Wi-Fi có throughput biến động theo từng interval

**Dữ liệu:** cùng P=1/t=12, tốc độ dao động 50–300 Mbps theo giây; NIC Wi-Fi báo rate thay đổi và RSSI yếu. 

**Diễn giải:** Wi-Fi airtime/interference, rate adaptation, retries hoặc roaming có thể tác động. Lặp trong cùng điều kiện vị trí/kênh, đối chiếu Wi-Fi telemetry; không chỉ thay TCP window. Một phép P=4 có thể thay cách khai thác airtime nhưng không sửa sóng yếu.

### Tình huống J — Route IPv6 khác IPv4

**Dữ liệu:** cùng hostname, iperf3 `-4` đạt 250 Mbps; `-6` chỉ 50 Mbps, IP family đi qua tunnel/ISP khác.

**Diễn giải:** đây là hai network paths có thể khác routing, PMTU, firewall, source IP và QoS. Không kết luận IPv6 protocol “chậm hơn bản chất” từ một cặp phép thử. Ghi địa chỉ, route, source và metrics ở hai hướng.

## 20. Mẫu nhật ký phép đo iperf3

~~~text
Incident ID, người đo và phê duyệt:
UTC test window, vị trí client/server:
Triệu chứng ứng dụng gốc và phạm vi ảnh hưởng:
Câu hỏi/thuyết cần kiểm tra:
iperf3 client version/build:
iperf3 server version/build:
Server IP/port; client local source IP:
IPv4/IPv6, route/VRF/VPN/interface:
Control TCP connectivity có thành công không:
Protocol TCP hoặc UDP:
Direction client->server, -R, hay --bidir:
Số luồng -P:
Thời gian -t, omit -O, interval -i:
UDP offered bitrate -b, datagram length -l:
Rate limit/pacing flags nếu có:
Số lượt và thứ tự, khoảng nghỉ:
Command line đầy đủ và tool exit code:
Sender transfer, bitrate, retransmissions:
Receiver transfer, bitrate:
Mỗi stream và aggregate sum, interval graph/summary:
UDP packet loss %, jitter, sender/receiver:
Client/server CPU, NIC speed, RX/TX error/drops:
Background traffic, QoS/shaper/queue, RTT:
Data capture/log và giới hạn độ tin cậy:
Baseline và so sánh lượt chỉ thay một biến:
Quan sát E1/E2/E3 có nguồn, UTC:
Giả thuyết H1/H2, bằng chứng ủng hộ/phản bác:
Phép kiểm bổ sung ít tác động:
Change owner/rollback nếu cần thay cấu hình:
Kết luận trong phạm vi test, điều chưa biết:
~~~

### 20.1. Ví dụ kết luận có căn cứ

> Trong cửa sổ 02:10–02:18 UTC, client kiểm thử tại chi nhánh và server tại trung tâm sử dụng iperf3 cùng phiên bản, đường IPv4 qua VPN. Với TCP `-P 1 -t 12 -O 2`, client→server đạt khoảng 280 Mbps, server→client qua `-R` đạt khoảng 85 Mbps. Hai phép đo có cùng endpoint, port và thời lượng, CPU không báo quá tải trong các lần đo. Dữ kiện cho thấy **thông lượng một TCP flow theo chiều server→client thấp hơn chiều ngược trong cửa sổ thử**. Chưa đủ xác định nguyên nhân là QoS, link asymmetry, route, TCP retransmission hay NIC; cần đối chiếu queue/drop counters và TCP RTT/retransmissions theo chiều server→client trước khi sửa cấu hình.

Không ghi “ISP download chỉ có 85 Mbps trong mọi thời điểm” từ một lần iperf3.

## 21. Bài tập tự đánh giá có đáp án

### Bài 1 — Chiều truyền mặc định

Client iperf3 ở chi nhánh kết nối server ở trung tâm bằng `iperf3 -c SERVER`. Data đi chiều nào?

**Đáp án:** **client → server**, tức chi nhánh → trung tâm trong topology này.

### Bài 2 — Đo download về client

Cần kiểm tra server gửi data về client. Tham số nào phù hợp?

**Đáp án:** `-R`. Client vẫn khởi tạo control session, nhưng server là data sender trong reverse test.

### Bài 3 — Hai chiều đồng thời khác chạy hai lần không?

Chạy mặc định rồi `-R` lần lượt có giống `--bidir` không?

**Đáp án:** không. `--bidir` tạo traffic cùng thời điểm, có thể tranh chấp queues, CPU và link resources; hai phép tuần tự là các cửa sổ khác nhau.

### Bài 4 — P=4 đo gì?

P=1 được 100 Mbps, P=4 được 350 Mbps. Có thể nói ứng dụng dùng một TCP connection sẽ đạt 350 Mbps không?

**Đáp án:** không. 350 Mbps là tổng của nhiều TCP streams; một connection ứng dụng có congestion control/RTT và path khác.

### Bài 5 — Vì sao thay P và t cùng lúc là sai?

Lượt A `-P 1 -t 5`, lượt B `-P 8 -t 30`. Thấy B nhanh hơn. Đã xác định nguyên nhân nào?

**Đáp án:** chưa. Đã thay **hai biến**, khiến không biết tăng throughput do nhiều flows hay giai đoạn startup/thời gian khác, chưa kể traffic nền.

### Bài 6 — Omit -O để làm gì?

Ý nghĩa của `-t 12 -O 2`?

**Đáp án:** test duration yêu cầu 12s và omit 2s đầu khỏi thống kê phù hợp theo tool để giảm ảnh hưởng startup. Không nên báo phép thử chỉ kéo dài 10s.

### Bài 7 — Interval tiết lộ gì?

Kết quả 0–2s ~500 Mbps, về sau ~100 Mbps. Chỉ đọc summary có đủ không?

**Đáp án:** không. Interval cho thấy throughput giảm theo thời gian, cần kiểm tra shaping/token bucket, queue, CPU, background traffic và phép lặp.

### Bài 8 — UDP -b có phải kết quả đo capacity không?

Chạy `-u -b 1M` và thấy receiver 1 Mbps, loss 0. Có thể kết luận WAN tối đa 1 Mbps?

**Đáp án:** không. Đây là **offered load mục tiêu 1 Mbps**; test không cố đo capacity lớn nhất.

### Bài 9 — UDP loss khi gửi quá mạnh

Link 100 Mbps, iperf3 UDP `-b 200M` bị mất gói. Có chứng minh mạng lỗi ở tải 20 Mbps không?

**Đáp án:** không. Test 200 Mbps chủ động vượt capacity, có thể tạo congestion. Cần đo rate phù hợp với tải thật và quyền.

### Bài 10 — TCP retransmissions có nghĩa gì?

iperf3 hiển thị Retr=25. Có chắc router bỏ đúng 25 packets không?

**Đáp án:** không. Retr là retransmission-related statistic của TCP stack/tool, không định danh hop gây loss hoặc tỷ lệ packet loss mạng.

### Bài 11 — Sender và receiver khác nhau

Sender 350 Mbps, receiver 315 Mbps. Có nên lấy 350 Mbps làm thông lượng chắc chắn của đường không?

**Đáp án:** không. Cần kiểm tra reporting interval, tool/version, stream aggregate, TCP in-flight/retrans và đọc cả hai chiều thống kê.

### Bài 12 — Kết quả iperf3 đẹp nhưng HTTP 503

iperf3 tới một máy đạt 600 Mbps, API qua reverse proxy trả HTTP 503. Cần tăng `-P` để sửa không?

**Đáp án:** không. iperf3 không đo LB, TLS, upstream backend hay HTTP status. Điều tra proxy/backend logs và đúng request path.

### Bài 13 — BDP trên link RTT cao

Bandwidth dự kiến 500 Mbps, RTT 80ms. BDP lý thuyết xấp xỉ bao nhiêu?

**Đáp án:** `500,000,000 bit/s × 0.08 s = 40,000,000 bit`, tương đương **5,000,000 byte**. Không có nghĩa mọi host phải cấu hình TCP buffer đúng số đó.

### Bài 14 — Version mismatch

Server `iperf` (iperf2), client `iperf3` không bắt tay. Có thể viết “network throughput 0 Mbps” không?

**Đáp án:** không. Đây có thể là **hai giao thức công cụ không tương thích**, cần kiểm tra iperf3 version ở cả hai đầu và port.

### Bài 15 — Chọn phép thử ít tác động

Người dùng báo download chậm, chưa có phép thử. Chọn giữa (a) UDP 1 Gbps trong 5 phút; (b) TCP một luồng reverse 10–12s với giới hạn và được phê duyệt.

**Đáp án:** (b) phù hợp hơn để kiểm tra đúng chiều với tác động nhỏ hơn. Vẫn cần biết link capacity và chính sách, vì một TCP test có thể tạo tải đáng kể; nếu không được phép, chỉ thu telemetry sẵn có.

## 22. Checklist trước khi kết luận từ iperf3

- [ ] Đã ghi **câu hỏi chẩn đoán**, triệu chứng ứng dụng và topology cụ thể.
- [ ] Cả hai endpoint iperf3 đều được cấp quyền, có kế hoạch tác động và điều kiện dừng.
- [ ] Đã xác định **client IP, server IP, port, source interface, IPv4/IPv6, VPN/route**.
- [ ] Đã kiểm tra tool **iperf3**, không trộn với iperf2, và phiên bản hỗ trợ flags.
- [ ] Đã xác định chiều data thực: mặc định, `-R` hay `--bidir`.
- [ ] Không dùng phép client→server để tự kết luận về server→client.
- [ ] Không so chiều đồng thời với hai chiều tuần tự như các điều kiện giống nhau.
- [ ] Đã dùng P=1 làm baseline hoặc giải thích rõ lý do dùng nhiều streams.
- [ ] Không gọi tổng P=4/P=8 là throughput một TCP connection.
- [ ] Đã ghi `-t`, `-O`, `-i` và actual interval theo output.
- [ ] Đã xem biến động theo giây, không chỉ aggregate cuối.
- [ ] Mỗi cặp so sánh đã cố giữ biến không thử nghiệm bất biến.
- [ ] Khi dùng UDP, đã đặt target `-b` và `-l` an toàn, không chủ động saturate production.
- [ ] Đã đọc **sender và receiver**, per-stream và sum, loss/jitter/retrans đúng ngữ nghĩa.
- [ ] Đã kiểm tra CPU, NIC speed/drops, Wi-Fi/VPN, RTT, background traffic và QoS policy.
- [ ] Không tự biến retransmission count thành packet loss của router.
- [ ] Đã cân nhắc giới hạn endpoint/OS/VM/offload và đường iperf3 khác ứng dụng.
- [ ] Đã phân biệt iperf3 transport throughput với DNS/TLS/HTTP/gRPC application outcome.
- [ ] Chỉ dùng packet capture khi cần, có filter, giới hạn và kiểm tra capture drops.
- [ ] Kết luận gắn **đường, chiều, số luồng, thời gian, địa chỉ và phạm vi quyền đo**.
- [ ] Nếu cần đổi QoS, TCP windows, MTU hoặc route, đã có owner, baseline, canary và rollback.

**Kết luận bài học:** thiết kế phép đo iperf3 có giá trị không phải là tìm con số Mbps lớn nhất mà là **đặt đúng câu hỏi và kiểm soát biến đo**. `-R` kiểm tra chiều data ngược, `--bidir` kiểm tra tranh chấp khi hai chiều cùng chạy, `-P` quyết định một hay nhiều TCP streams, còn `-t`, `-O` và `-i` quyết định cửa sổ quan sát và cách đọc giai đoạn startup/ổn định. Kết hợp sender/receiver, retransmissions, UDP jitter/loss, CPU, route, NIC và log ứng dụng giúp khoanh vùng nguyên nhân một cách có thể kiểm chứng, tránh tối ưu hoặc thay cấu hình mạng theo phỏng đoán.

