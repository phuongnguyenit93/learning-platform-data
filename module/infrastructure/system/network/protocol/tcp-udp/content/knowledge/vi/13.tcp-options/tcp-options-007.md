# Khả năng tương thích khi middlebox xử lý tùy chọn TCP

TCP options mở rộng khả năng của TCP mà không thay đổi định dạng luồng byte ở tầng ứng dụng. Chúng được mang trong TCP header, thường được thương lượng trong SYN/SYN-ACK và có thể xuất hiện trong các segment sau đó. Firewall, NAT, load balancer, proxy hoặc thiết bị kiểm tra gói tin (middlebox) có thể đọc, lọc, loại bỏ hoặc sửa các tùy chọn này. Nếu thiết bị xử lý không nhất quán, hai endpoint có thể hiểu khác nhau về khả năng đã thương lượng, gây giảm hiệu năng, retransmission hoặc lỗi kết nối.

Tương thích không chỉ có nghĩa là bắt tay TCP thành công. Một đường truyền tương thích còn phải giữ đúng ngữ nghĩa của các tùy chọn trong suốt phiên, hoặc chủ động kết thúc hai kết nối riêng nếu middlebox hoạt động như proxy. Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, giúp hiểu TCP options, handshake, retransmission và cách phân tích gói tin để tìm điểm gây lỗi.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vị trí của TCP options trong header và cách chúng được thương lượng.
- Nhận biết các tùy chọn MSS, Window Scale, SACK, Timestamp, TCP Fast Open và các tùy chọn xác thực.
- Phân biệt middlebox chuyển tiếp trong suốt với TCP proxy kết thúc hai kết nối riêng.
- Dự đoán ảnh hưởng khi middlebox loại bỏ hoặc sửa tùy chọn trong handshake hay giữa phiên.
- Nhận biết các triệu chứng như throughput thấp, retransmission, kết nối bị reset hoặc handshake thất bại.
- Dùng Wireshark, tcpdump và thống kê socket để so sánh hai phía của middlebox.
- Chọn biện pháp xử lý theo bằng chứng, tránh tắt tùy chọn TCP một cách tùy tiện.

## 1. TCP options nằm ở đâu?

TCP header cơ bản dài 20 byte. Phần options có thể mở rộng header đến tối đa 60 byte; do đó vùng options tối đa là 40 byte. Trường **Data Offset** trong TCP header cho biết độ dài header theo đơn vị 4 byte, giúp receiver xác định vị trí bắt đầu payload.

Mỗi TCP option có mã loại (Kind), độ dài (Length) và dữ liệu tùy chọn. Một số option đặc biệt như End of Option List và No-Operation có định dạng ngắn. Các option có thể được căn chỉnh bằng NOP để phù hợp ranh giới 32 bit.

~~~text
TCP header
+-------------------------------+
| Source Port | Destination Port|
+-------------------------------+
| Sequence Number               |
+-------------------------------+
| Acknowledgment Number          |
+-------------------------------+
| Data Offset | Flags | Window  |
+-------------------------------+
| Checksum     | Urgent Pointer  |
+-------------------------------+
| TCP Options (0 đến 40 byte)    |
+-------------------------------+
| Payload                       |
+-------------------------------+
~~~

Một middlebox muốn xóa hoặc thay đổi option phải xử lý đúng độ dài header, Data Offset và checksum TCP. Nếu chỉ xóa byte mà không cập nhật các trường liên quan, packet có thể trở thành malformed và bị endpoint hoặc thiết bị kế tiếp loại bỏ.

Vùng options chỉ có tối đa 40 byte. Khi nhiều tính năng cùng được thương lượng, không phải mọi option đều có thể xuất hiện trong mọi segment. Một số option chỉ xuất hiện trong SYN; một số khác được gửi trong ACK hoặc các segment dữ liệu sau khi handshake hoàn tất.

## 2. Các TCP options thường gặp

| Option | Mục đích | Thời điểm sử dụng chính |
|---|---|---|
| MSS (Kind 2) | Báo kích thước TCP payload tối đa mà endpoint sẵn sàng nhận | SYN |
| Window Scale (Kind 3) | Mở rộng receive window vượt giới hạn trường Window 16 bit | SYN và SYN/ACK để thương lượng |
| SACK Permitted (Kind 4) | Báo khả năng hỗ trợ Selective Acknowledgment | SYN |
| SACK (Kind 5) | Báo các dải byte đã nhận ngoài thứ tự | ACK sau khi thương lượng |
| Timestamp (Kind 8) | Mang TSval/TSecr, hỗ trợ đo RTT và PAWS | Thương lượng trong SYN, sau đó dùng trong phiên |
| TCP Fast Open (Kind 34) | Hỗ trợ gửi dữ liệu sớm trong SYN khi đáp ứng điều kiện | SYN và phản hồi liên quan |
| TCP MD5 Signature (Kind 19) | Xác thực segment TCP trong một số triển khai | Các segment của kết nối được bảo vệ |
| TCP-AO (Kind 29) | Xác thực TCP bằng Authentication Option | Các segment của kết nối được bảo vệ |

Không phải tất cả hệ điều hành hoặc thiết bị đều hỗ trợ mọi option. Khả năng hỗ trợ còn phụ thuộc phiên bản kernel, cấu hình, loại socket và thiết bị mạng trên đường truyền.

### MSS

MSS mà một endpoint gửi trong SYN là kích thước payload TCP tối đa mà endpoint đó sẵn sàng nhận từ peer. Đây là giá trị theo hướng nhận của endpoint quảng bá MSS.

MSS không phải MTU. MTU tính kích thước gói ở lớp mạng/liên kết; MSS chỉ tính dữ liệu TCP, không bao gồm IP header và TCP header. Khi tính payload thực tế vừa một MTU, cần tính cả các header và TCP options đang có.

### Window Scale

Trường Window trong TCP header dài 16 bit. Window Scale cho phép diễn giải giá trị Window với hệ số dịch bit đã thương lượng trong SYN. Điều này cần thiết trên đường truyền băng thông cao và RTT lớn, nơi cửa sổ 65.535 byte có thể không đủ để giữ đường truyền bận.

Mỗi endpoint quảng bá hệ số scale cho receive window mà chính nó sẽ gửi. Hai bên cần thương lượng tùy chọn trong handshake để sử dụng window scaling đúng cách.

### SACK

SACK cho phép receiver báo những dải byte đã nhận ngoài thứ tự, trong khi ACK tích lũy vẫn chỉ ra byte liên tục tiếp theo đang chờ. Sender có thể retransmit những dải còn thiếu thay vì gửi lại toàn bộ dữ liệu sau điểm ACK tích lũy.

SACK Permitted được trao đổi trong SYN. Sau khi được thương lượng, SACK blocks có thể xuất hiện trong các ACK.

### Timestamp

TCP Timestamp mang TSval từ sender và TSecr echo lại timestamp đã nhận. Nó hỗ trợ đo RTT và PAWS, giúp nhận biết segment cũ trong một số trường hợp sequence number có thể quay vòng.

Nếu Timestamp đã được thương lượng, việc một middlebox xóa option khỏi các segment giữa phiên có thể khiến endpoint xử lý packet không như mong đợi. Tác động cụ thể phụ thuộc cách endpoint kiểm tra timestamp và xử lý segment thiếu option.

### TCP Fast Open

TCP Fast Open (TFO) có thể cho phép client gửi dữ liệu cùng SYN khi đã có cookie phù hợp. Một middlebox không chấp nhận dữ liệu trong SYN hoặc không hiểu option TFO có thể chặn tính năng này, làm client phải fallback sang handshake thông thường hoặc gây lỗi nếu triển khai không xử lý fallback tốt.

## 3. Middlebox có thể xử lý TCP options theo cách nào?

Middlebox là thiết bị nằm giữa hai endpoint và tham gia chuyển tiếp hoặc xử lý lưu lượng. Một số loại phổ biến:

- **Firewall stateful:** theo dõi trạng thái kết nối, kiểm tra flags và có thể áp dụng chính sách cho option.
- **NAT:** thay đổi địa chỉ/cổng và cập nhật checksum; một số ALG còn chỉnh sửa nội dung hoặc sequence number.
- **Load balancer:** có thể chuyển tiếp TCP trong suốt hoặc kết thúc kết nối rồi tạo kết nối mới đến backend.
- **Proxy:** kết thúc một kết nối TCP từ client và mở một kết nối TCP khác đến server.
- **IDS/IPS hoặc thiết bị DPI:** phân tích header/options, chuẩn hóa packet, chặn mẫu bất thường hoặc option không được phép.

Các cách xử lý thường gặp:

1. **Chuyển tiếp nguyên vẹn:** giữ option và các trường liên quan như endpoint đã gửi.
2. **Loại bỏ option:** xóa một option, thường để tránh tương tác với thiết bị cũ hoặc theo chính sách bảo mật.
3. **Sửa giá trị:** ví dụ giảm MSS trong SYN để phù hợp MTU của đường hầm.
4. **Chuẩn hóa header:** sắp xếp hoặc chuẩn hóa cách biểu diễn option; phải giữ đúng độ dài và ngữ nghĩa.
5. **Chặn packet:** từ chối SYN hoặc segment có option không được thiết bị hỗ trợ.
6. **Kết thúc TCP:** proxy tạo hai kết nối độc lập và thương lượng options riêng trên mỗi kết nối.

Một middlebox có thể chỉ sửa packet theo một chiều. Vì vậy, SYN từ client đến server và SYN/ACK từ server về client có thể bị xử lý khác nhau.

## 4. Khác biệt giữa chuyển tiếp trong suốt và TCP proxy

Đây là khác biệt quan trọng khi phân tích compatibility.

**Middlebox chuyển tiếp trong suốt** giữ nguyên một kết nối TCP logic giữa hai endpoint. Nếu nó sửa hoặc loại bỏ option, hai endpoint có thể không còn thống nhất về tính năng đã thương lượng. Thiết bị phải xử lý đúng header và giữ ngữ nghĩa TCP.

**TCP proxy** kết thúc kết nối ở một phía rồi tạo một kết nối khác ở phía còn lại:

~~~text
Client             TCP proxy / Load balancer              Server
  |                         |                                |
  |---- TCP connection A -->|                                |
  |                         |---- TCP connection B -------->|
  |                         |                                |
  |  Options được thương    |  Options được thương           |
  |  lượng riêng với proxy  |  lượng riêng với server        |
~~~

Trong mô hình proxy, client thương lượng MSS, Window Scale, SACK và Timestamp với proxy. Proxy lại thương lượng một bộ options khác với server. Hai kết nối có sequence number, ACK, congestion control và trạng thái TCP riêng.

Vì vậy, capture ở hai phía proxy có thể cho thấy options khác nhau mà không phải lỗi. Cần xác định thiết bị có đang proxy TCP hay chỉ chuyển tiếp packet trước khi so sánh.

## 5. MSS clamping và vấn đề MTU

Một use case hợp lệ của middlebox là **MSS clamping**. Khi TCP chạy qua VPN, tunnel hoặc encapsulation, MTU hữu dụng có thể nhỏ hơn MTU của mạng bên ngoài. Nếu endpoint quảng bá MSS quá lớn, packet sau khi thêm header đường hầm có thể vượt MTU và cần phân mảnh hoặc bị drop.

Middlebox có thể giảm MSS trong SYN để báo cho peer rằng phía nhận chỉ muốn nhận payload TCP nhỏ hơn. Nó phải sửa đúng TCP checksum và xử lý cả hai chiều nếu cần.

Công thức ước lượng đơn giản:

~~~text
TCP payload tối đa
  <= Path MTU
     - IP header
     - TCP header (bao gồm options đang có)
~~~

Ví dụ, một tunnel làm giảm MTU hữu dụng. Nếu MSS không được điều chỉnh, các packet lớn có thể bị drop khi Path MTU Discovery không hoạt động đúng. Kết quả có thể là handshake thành công nhưng truyền dữ liệu lớn bị treo hoặc retransmit.

MSS clamping quá thấp cũng có hại: mỗi byte payload cần nhiều segment hơn, tăng overhead header, ACK và xử lý CPU. Vì vậy, chỉ nên clamp theo MTU thực tế của đường đi và kiểm tra cả hai chiều.

## 6. Khi Window Scale bị loại bỏ

Nếu middlebox xóa Window Scale trong SYN hoặc SYN/ACK, hai endpoint có thể không thương lượng được tính năng này. Khi đó, receive window bị giới hạn bởi cách diễn giải trường Window 16 bit chưa scale.

Trên đường truyền có BDP lớn, cửa sổ nhận nhỏ có thể làm throughput thấp dù packet loss ít và RTT ổn định. Dấu hiệu có thể là:

- Handshake hoàn tất bình thường.
- Receiver không quảng bá cửa sổ zero, nhưng cửa sổ tối đa thấp.
- Sender thường xuyên hết dữ liệu được phép gửi trước khi ACK quay về.
- Throughput thấp hơn nhiều so với băng thông đường truyền có thể cung cấp.
- Vấn đề rõ hơn khi RTT cao hoặc truyền file lớn.

Cần kiểm tra Window Scale trong cả SYN và SYN/ACK. Việc chỉ nhìn một packet không đủ để kết luận tùy chọn đã được thương lượng theo cả hai chiều.

Không nên mặc định tăng `SO_RCVBUF` sẽ sửa được vấn đề nếu Window Scale đã bị loại bỏ trên đường truyền. Kernel có thể cấp buffer lớn hơn nhưng peer vẫn không diễn giải được receive window mở rộng nếu handshake không thương lượng thành công.

## 7. Khi SACK bị loại bỏ

Nếu SACK Permitted bị loại bỏ trong handshake, hai endpoint có thể không dùng SACK. TCP vẫn hoạt động bằng ACK tích lũy và retransmission, nhưng phục hồi khi mất nhiều segment trong cùng cửa sổ có thể kém hiệu quả.

Nếu middlebox loại bỏ SACK blocks sau khi hai bên đã thương lượng, sender mất thông tin về các dải byte đã được nhận ngoài thứ tự. Sender có thể phải retransmit nhiều dữ liệu hơn hoặc phục hồi chậm hơn.

Dấu hiệu cần kiểm tra:

- Có packet loss hoặc duplicate ACK.
- Receiver có gửi SACK blocks ở capture gần receiver không.
- Sender có nhận được các SACK blocks đó ở capture gần sender không.
- Số lần retransmission và lượng dữ liệu gửi lại tăng sau khi đi qua middlebox.

Không có SACK không đồng nghĩa kết nối TCP không đáng tin cậy; ACK tích lũy và retransmission vẫn hoạt động. Vấn đề chủ yếu là hiệu quả phục hồi mất gói giảm.

## 8. Khi Timestamp bị thay đổi hoặc loại bỏ

Timestamp được thương lượng trong handshake. Khi đã sử dụng, các endpoint có thể dựa vào TSval/TSecr để đo RTT và PAWS. Nếu middlebox loại bỏ hoặc sửa Timestamp giữa phiên, có thể xảy ra:

- Endpoint bỏ segment thiếu Timestamp hoặc có timestamp không hợp lệ theo trạng thái PAWS.
- RTT measurement bị ảnh hưởng.
- Packet bị retransmit dù đường truyền vật lý không mất dữ liệu.
- Kết nối hoạt động một thời gian rồi gặp lỗi khi segment cũ hoặc timestamp bất thường xuất hiện.

Không nên khẳng định mọi lần xóa Timestamp đều làm kết nối thất bại. Hành vi phụ thuộc endpoint, trạng thái timestamp đã thương lượng và cách middlebox thay đổi packet. Cần capture ở hai phía để biết option bị thay đổi ở đâu.

## 9. TCP Fast Open và các option ít phổ biến

Một middlebox cũ có thể giả định SYN không mang payload hoặc từ chối TCP option chưa biết. Điều này có thể làm TFO không hoạt động hoặc khiến SYN bị drop.

Một số triển khai có thể fallback sang handshake ba bước thông thường nếu TFO không được hỗ trợ. Tuy nhiên, nếu middlebox hoặc endpoint xử lý không nhất quán, client có thể gặp timeout, retry hoặc lỗi kết nối.

Các tùy chọn xác thực như TCP MD5 Signature và TCP-AO cần được xem xét riêng. Chúng bảo vệ tính toàn vẹn/xác thực của segment. Nếu middlebox sửa trường được bảo vệ, thay đổi option hoặc điều chỉnh sequence number mà không tham gia cơ chế xác thực, kiểm tra MAC có thể thất bại. NAT hoặc proxy cần được thiết kế phù hợp với cơ chế bảo vệ này; không thể mặc định một thiết bị rewrite TCP sẽ tương thích.

### ECN không phải TCP option

ECN thường được nhắc cùng các tính năng TCP được thương lượng trong SYN, nhưng dấu hiệu ECN nằm ở các bit trong TCP flags và trường ECN của IP header, không phải một TCP option riêng. Middlebox xóa các cờ ECN hoặc xóa dấu CE trên IP packet có thể làm ECN không hoạt động đúng, dù các TCP options khác vẫn nguyên vẹn.

Khi chẩn đoán, hãy phân biệt TCP options với TCP flags và IP header fields. Đừng tìm ECN như một option Kind/Length/Value trong danh sách TCP options.

## 10. Bảng triệu chứng và giả thuyết

| Triệu chứng | Option hoặc hành vi cần kiểm tra | Hệ quả có thể có |
|---|---|---|
| Handshake thất bại khi bật tính năng mới | Option trong SYN/SYN-ACK, packet có bị drop không | Middlebox không chấp nhận option hoặc SYN payload |
| Handshake thành công nhưng throughput thấp trên RTT cao | Window Scale | Cửa sổ nhận không được mở rộng |
| Truyền file lớn bị treo, packet nhỏ vẫn chạy | MSS, PMTUD, ICMP cần thiết | Packet lớn vượt MTU hữu dụng hoặc bị blackhole |
| Phục hồi loss kém, retransmit nhiều dữ liệu | SACK Permitted/SACK blocks | Thông tin selective acknowledgment bị mất |
| Segment bị drop sau khi Timestamp đã thương lượng | Timestamp/PAWS | Option bị xóa hoặc sửa giữa phiên |
| TFO chậm hoặc fallback thường xuyên | TCP Fast Open | SYN option hoặc dữ liệu trong SYN bị chặn |
| Kết nối có TCP-AO/MD5 không qua NAT/proxy | Option xác thực và header rewrite | MAC không còn hợp lệ sau khi bị sửa |
| Options khác nhau ở hai phía thiết bị | TCP proxy termination | Hai TCP connection thương lượng độc lập |

Bảng này đưa ra giả thuyết để kiểm tra, không phải kết luận tự động. Một triệu chứng có thể do MTU, firewall, ứng dụng, congestion hoặc lỗi đường truyền mà không liên quan đến TCP options.

## 11. Quy trình chẩn đoán compatibility

### Bước 1: Xác định thiết bị và kiểu xử lý

Lập sơ đồ đường đi: client, firewall, NAT, VPN, load balancer, proxy và server. Xác định thiết bị nào chỉ chuyển tiếp packet và thiết bị nào kết thúc TCP.

Nếu có proxy, coi hai phía là hai TCP connection riêng. Đừng so sánh sequence number hoặc option negotiation như thể đó là một kết nối đầu cuối duy nhất.

### Bước 2: Capture hai phía

Thu thập packet capture gần client và gần server, cùng một thời điểm nếu có thể. Dùng cùng một luồng thử nghiệm và ghi lại địa chỉ/cổng, thời gian bắt đầu, phiên bản thiết bị và cấu hình liên quan.

Ví dụ trên Linux:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w tcp-options.pcap 'host 192.0.2.10 and tcp'
~~~

Địa chỉ `192.0.2.10` thuộc dải dành cho tài liệu; thay bằng địa chỉ máy thử nghiệm trong môi trường được phép. Chọn giao diện phù hợp và bảo đảm capture được cả hai chiều cần phân tích.

### Bước 3: So sánh SYN và SYN/ACK

Trong Wireshark, lọc SYN:

~~~text
tcp.flags.syn == 1
~~~

So sánh từng option và giá trị:

- MSS quảng bá từ mỗi endpoint.
- Window Scale trong SYN và SYN/ACK.
- SACK Permitted.
- Timestamp và các giá trị TSval/TSecr.
- TCP Fast Open nếu có.
- Các option xác thực nếu được triển khai.

Nếu option có trong capture trước middlebox nhưng biến mất sau middlebox, đã có bằng chứng thiết bị hoặc đường xử lý đã thay đổi packet. Nếu cả hai phía có option nhưng giá trị khác nhau, kiểm tra khả năng MSS clamping, proxy termination hoặc thiết bị rewrite.

### Bước 4: Theo dõi option trong suốt phiên

Không chỉ xem handshake. Kiểm tra các ACK và data segment sau đó:

- SACK blocks có đi qua được không?
- Timestamp có xuất hiện đều theo kỳ vọng của phiên đã thương lượng không?
- Có packet bị thay đổi Data Offset hoặc checksum bất thường không?
- Có RST hoặc retransmission bắt đầu ngay sau khi option biến mất không?

Một thiết bị có thể chuyển tiếp SYN đúng nhưng thay đổi các segment sau đó, hoặc ngược lại.

### Bước 5: Đối chiếu trạng thái TCP ở endpoint

Trên Linux:

~~~bash
ss -ti
~~~

Có thể xem RTT, retransmission, congestion window và các thông tin TCP khác tùy kernel. Trên Windows, `Get-NetTCPConnection` và `netstat -s` cung cấp trạng thái kết nối và thống kê TCP tổng quát.

Đối chiếu thời điểm bất thường trong capture với log ứng dụng, CPU, interface drops và trạng thái socket. Điều này giúp phân biệt lỗi option với receiver bottleneck hoặc network congestion.

### Bước 6: Thử nghiệm có kiểm soát

Thay đổi từng yếu tố trong môi trường thử nghiệm:

1. So sánh đường đi trực tiếp với đường đi qua middlebox nếu chính sách cho phép.
2. Bật/tắt từng tính năng TCP trên endpoint thử nghiệm, mỗi lần chỉ thay một yếu tố.
3. Giữ nguyên workload, kích thước dữ liệu và thời gian đo.
4. So sánh handshake, throughput, RTT, retransmission và lỗi ứng dụng.
5. Ghi lại cấu hình middlebox trước khi áp dụng thay đổi.

Không nên tắt hàng loạt TCP options trên hệ thống sản xuất để “thử cho hết lỗi”. Cách đó có thể che triệu chứng nhưng làm giảm hiệu năng, bảo mật hoặc khả năng phục hồi.

## 12. Display filter Wireshark hữu ích

Các filter sau giúp thu hẹp packet cần xem:

- `tcp.flags.syn == 1` — SYN và SYN/ACK.
- `tcp.flags.reset == 1` — segment có RST.
- `tcp.analysis.retransmission` — retransmission được Wireshark nhận diện.
- `tcp.options.mss_val` — giá trị MSS nếu phiên bản Wireshark hỗ trợ field này.
- `tcp.options.wscale.shift` — hệ số Window Scale.
- `tcp.options.sack_perm` — SACK Permitted.
- `tcp.options.timestamp.tsval` — TSval.
- `tcp.options.timestamp.tsecr` — TSecr.

Tên field cụ thể có thể thay đổi theo phiên bản Wireshark. Nếu filter không được nhận diện, mở TCP Options trong Packet Details hoặc dùng autocomplete để tìm tên trường đang được cài đặt hỗ trợ.

Khi so sánh hai capture, cần lưu ý checksum offload: capture trên host gửi có thể hiển thị TCP checksum chưa hoàn tất vì NIC sẽ tính checksum sau đó. Một checksum “bad” trong capture phía sender không tự chứng minh middlebox đã làm hỏng packet.

## 13. Cách khắc phục theo nguyên nhân

### Middlebox loại bỏ option không cần thiết

- Kiểm tra chính sách firewall/DPI và firmware.
- Cấu hình thiết bị cho phép các option cần dùng nếu chính sách bảo mật cho phép.
- Nếu thiết bị không hỗ trợ, cập nhật hoặc thay thế bằng thiết bị hiểu đúng option.
- Xác minh thay đổi bằng capture ở hai phía.

### MSS không phù hợp MTU

- Xác định MTU hữu dụng trên từng đoạn đường, bao gồm VPN/tunnel.
- Kiểm tra Path MTU Discovery và việc ICMP cần thiết có bị chặn không.
- Chỉ clamp MSS theo MTU thực tế.
- Đo lại truyền dữ liệu lớn và nhỏ ở cả hai chiều.

### Window Scale hoặc SACK không hoạt động

- Kiểm tra tùy chọn có được thương lượng trong SYN/SYN-ACK không.
- Xác định thiết bị nào loại bỏ option hoặc SACK blocks.
- Đánh giá throughput trên RTT cao và khả năng phục hồi sau loss.
- Khôi phục option nếu middlebox có thể chuyển tiếp an toàn.

### Timestamp hoặc option xác thực bị can thiệp

- Kiểm tra thiết bị có xóa/sửa option giữa phiên không.
- Với TCP-AO/MD5, thiết kế đường đi sao cho thiết bị trung gian không làm mất hiệu lực xác thực, hoặc dùng proxy được tích hợp theo kiến trúc bảo mật.
- Không bỏ xác thực chỉ để làm kết nối hoạt động nếu chưa đánh giá yêu cầu bảo mật.

### Proxy kết thúc TCP

- Xác nhận đây là hành vi thiết kế của load balancer/proxy.
- Đo và kiểm tra riêng kết nối client-facing và server-facing.
- Kiểm tra timeout, buffer, MSS, Window Scale và congestion control ở từng leg.
- Không yêu cầu hai leg phải có cùng bộ TCP options nếu proxy có chủ đích thương lượng riêng.

## 14. Những nhầm lẫn thường gặp

- **“TCP options chỉ xuất hiện trong SYN.”** Sai. Nhiều option được thương lượng trong SYN nhưng tiếp tục xuất hiện ở segment sau đó; SACK blocks thường nằm trong ACK.
- **“MSS chính là MTU.”** Sai. MSS là kích thước TCP payload tối đa mà endpoint sẵn sàng nhận; MTU tính kích thước gói ở lớp mạng/liên kết.
- **“Window Scale chỉ cần một bên gửi.”** Sai. Hai bên cần trao đổi option trong handshake để window scaling được sử dụng đúng.
- **“Không có SACK thì TCP không đáng tin cậy.”** Sai. ACK tích lũy và retransmission vẫn hoạt động; hiệu quả phục hồi mất gói có thể giảm.
- **“Mọi firewall đều xóa TCP options.”** Sai. Hành vi phụ thuộc thiết bị, firmware và chính sách.
- **“Proxy làm thay đổi options nghĩa là packet bị hỏng.”** Sai. Proxy kết thúc hai TCP connection riêng nên mỗi leg có thể thương lượng options khác nhau.
- **“Một packet checksum bad trong capture chứng minh middlebox sửa packet sai.”** Sai. Checksum offload có thể làm capture trên host hiển thị checksum chưa hoàn tất.
- **“ECN là một TCP option.”** Sai. ECN dùng các bit trong TCP flags và trường ECN của IP header.
- **“Tắt mọi option là cách khắc phục an toàn.”** Sai. Có thể giảm throughput, khả năng phục hồi và bảo vệ xác thực; cần tìm option cụ thể gây vấn đề.

## 15. Tự kiểm tra

**Câu 1:** Một TCP proxy có bắt buộc chuyển nguyên vẹn MSS và Window Scale từ client sang server không?

**Trả lời:** Không. Proxy kết thúc kết nối từ client rồi tạo kết nối riêng đến server. Mỗi leg có thể thương lượng MSS, Window Scale và các option khác độc lập.

**Câu 2:** Vì sao xóa Window Scale có thể làm throughput thấp trên đường RTT cao?

**Trả lời:** Nếu Window Scale không được thương lượng, receive window bị giới hạn bởi trường Window 16 bit chưa scale. Cửa sổ có thể nhỏ hơn nhiều so với BDP và không giữ đủ dữ liệu đang bay.

**Câu 3:** MSS clamping thường được dùng để giải quyết vấn đề gì?

**Trả lời:** Nó giảm MSS quảng bá trong SYN để payload TCP phù hợp MTU hữu dụng, đặc biệt khi lưu lượng đi qua VPN hoặc tunnel có thêm overhead.

**Câu 4:** Nếu SACK Permitted có trong SYN nhưng SACK blocks không đến sender, nên kiểm tra gì?

**Trả lời:** So sánh capture ở hai phía middlebox để xác định SACK blocks bị loại bỏ ở đâu; đồng thời kiểm tra retransmission và loss recovery.

**Câu 5:** Vì sao loại bỏ Timestamp giữa phiên có thể gây vấn đề dù handshake đã thành công?

**Trả lời:** Hai endpoint có thể đã thương lượng sử dụng Timestamp cho các segment sau handshake. Việc option biến mất hoặc bị sửa có thể ảnh hưởng kiểm tra timestamp, PAWS hoặc đo RTT tùy implementation.

**Câu 6:** Làm thế nào phân biệt option bị middlebox sửa với hai TCP leg được proxy thương lượng độc lập?

**Trả lời:** Xác định proxy có kết thúc TCP hay không, rồi capture cả hai phía. Proxy tạo hai handshake và hai trạng thái kết nối riêng; middlebox chuyển tiếp trong suốt vẫn giữ một kết nối logic đầu cuối.

## Ghi nhớ

TCP options được thương lượng và sử dụng theo quy tắc riêng; middlebox có thể chuyển tiếp, sửa, loại bỏ hoặc chấm dứt TCP bằng proxy. MSS clamping có thể giúp thích ứng MTU, nhưng loại bỏ Window Scale, SACK hoặc Timestamp có thể làm giảm hiệu năng hay gây lỗi. Proxy có hai TCP leg nên mỗi phía được phép thương lượng khác nhau. Khi chẩn đoán, hãy capture trước và sau thiết bị, so sánh SYN/SYN-ACK cùng các segment trong phiên, xác định thiết bị có proxy hay không và chỉ thay đổi option có bằng chứng liên quan.

