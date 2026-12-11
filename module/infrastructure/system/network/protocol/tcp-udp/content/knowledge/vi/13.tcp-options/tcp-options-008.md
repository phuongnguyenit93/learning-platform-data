# Quan sát tùy chọn được hỗ trợ và thực sự được thương lượng

TCP có thể mở rộng khả năng truyền dữ liệu bằng các **TCP option** trong header. Một hệ điều hành có thể hỗ trợ nhiều option, nhưng điều đó không có nghĩa mọi kết nối đều sử dụng tất cả. Với từng kết nối, endpoint quảng bá những option mà nó muốn dùng trong `SYN`; peer phản hồi trong `SYN-ACK`; một số option chỉ được bật khi cả hai phía cùng tham gia thương lượng. Sau handshake, cần tiếp tục quan sát các segment dữ liệu để xác định option nào thực sự được sử dụng.

Khi phân tích packet capture, hãy phân biệt bốn mức thông tin: **stack có khả năng hỗ trợ**, **option được quảng bá**, **option được thương lượng cho kết nối**, và **option được sử dụng trong lưu lượng thực tế**. Nhầm lẫn các mức này dễ dẫn đến kết luận sai, chẳng hạn thấy một endpoint gửi SACK Permitted rồi cho rằng SACK đang hoạt động theo cả hai chiều, hoặc thấy Window Scale trong SYN rồi áp dụng hệ số cho chính trường Window của SYN.

## 1. Bốn mức cần phân biệt

### Khả năng hỗ trợ của TCP stack

Hệ điều hành hoặc thư viện mạng có thể triển khai một option, nhưng ứng dụng, cấu hình hệ thống hoặc chính sách bảo mật có thể tắt option đó. Một thiết bị trung gian cũng có thể loại bỏ hoặc thay đổi option trước khi packet đến đầu kia. Vì vậy, chỉ biết hệ điều hành hỗ trợ một tính năng không chứng minh tính năng đó được quảng bá trên một kết nối cụ thể.

### Option được quảng bá trong SYN

Khi mở kết nối, mỗi đầu gửi một `SYN` có thể chứa các option mà nó muốn thông báo cho peer. Đây là bằng chứng trực tiếp trong packet capture về những gì endpoint đã quảng bá tại điểm bắt gói đó. Một option không xuất hiện có thể do stack không hỗ trợ, cấu hình tắt, kết nối đi qua proxy hoặc thiết bị trung gian đã chỉnh sửa packet; không thể chỉ từ sự vắng mặt mà kết luận chắc chắn hệ điều hành không hỗ trợ.

### Option được thương lượng cho kết nối

Một số option cần cả hai đầu cùng quảng bá hoặc chấp nhận trong handshake. Nếu điều kiện không được đáp ứng, TCP vẫn có thể thiết lập kết nối bằng chức năng cơ bản, nhưng option đó không được bật cho kết nối. Một số option khác, như MSS, được mỗi đầu quảng bá độc lập để giới hạn dữ liệu mà nó sẵn sàng nhận theo chiều tương ứng.

### Option thực sự được sử dụng

Sau handshake, kiểm tra các segment tiếp theo để xác nhận hành vi. Ví dụ, Timestamp option xuất hiện trong các segment sau handshake khi đã được thương lượng; SACK block chỉ xuất hiện khi receiver cần báo vùng dữ liệu đã nhận ngoài phần liên tục; Window Scale thay đổi cách diễn giải trường Window. Một option được thương lượng không nhất thiết phải tạo ra giá trị hoặc packet đặc biệt trong mọi thời điểm.

| Mức | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Hỗ trợ | TCP stack có triển khai tính năng không? | Tài liệu hệ điều hành, cấu hình hoặc API của stack |
| Quảng bá | Endpoint có đề xuất option trong handshake không? | Option trong SYN hoặc SYN-ACK |
| Thương lượng | Điều kiện bật option cho kết nối có được đáp ứng không? | Đối chiếu option ở cả hai chiều handshake theo quy tắc của option |
| Sử dụng | Lưu lượng sau handshake có dùng option không? | Segment dữ liệu, ACK, Window field và các option liên quan |

## 2. Quan sát handshake trước tiên

Để biết option nào được đề xuất và thương lượng, cần bắt gói từ trước khi kết nối bắt đầu. Ba bước handshake thường là:

1. Client gửi `SYN` và quảng bá các option của client.
2. Server gửi `SYN-ACK` và quảng bá các option của server, đồng thời cho biết những tính năng phù hợp mà server chấp nhận cho kết nối.
3. Client gửi `ACK` hoàn tất handshake. Sau đó hai đầu bắt đầu trao đổi dữ liệu theo trạng thái và option đã thiết lập.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN + option client quảng bá
    S->>C: SYN-ACK + option server quảng bá/chấp nhận
    C->>S: ACK hoàn tất handshake
    Note over C,S: Đọc tiếp các segment dữ liệu để xác nhận cách option được dùng
```

TCP option nằm trong TCP header. Header cơ bản dài 20 byte; trường `Data Offset` cho biết độ dài header theo đơn vị 4 byte. Header tối đa dài 60 byte, vì vậy tối đa có 40 byte cho option và padding. Option có cấu trúc Kind/Length/Data; `NOP` thường dùng để căn chỉnh và `EOL` đánh dấu kết thúc danh sách option.

Không nên giả định thứ tự option cố định. Khi đọc byte thô, hãy phân tích theo Kind và Length; khi dùng Wireshark, mở phần `Transmission Control Protocol` → `Options` để xem tên và giá trị đã giải mã.

## 3. MSS: mỗi đầu quảng bá giới hạn nhận riêng

**Maximum Segment Size (MSS)** option có Kind 2 và Length 4. Mỗi đầu gửi MSS trong SYN để thông báo lượng TCP payload tối đa mà nó sẵn sàng nhận trong một segment. MSS không phải kích thước toàn bộ IP packet và không phải một giá trị chung được hai đầu chọn bằng cách lấy số nhỏ hơn trong handshake.

Ví dụ:

| Packet | MSS được quảng bá | Ý nghĩa đối với chiều gửi |
|---|---:|---|
| Client SYN | 1460 byte | Server dùng làm giới hạn TCP payload khi gửi đến client |
| Server SYN-ACK | 1360 byte | Client dùng làm giới hạn TCP payload khi gửi đến server |

Do đó, theo MSS quảng bá trong ví dụ, client thường giới hạn payload segment gửi đến server ở 1360 byte; server thường giới hạn payload gửi đến client ở 1460 byte. Kích thước thực tế còn có thể nhỏ hơn do Path MTU, header IP/TCP, tunnel, congestion window, receive window hoặc lượng dữ liệu ứng dụng sẵn có.

Với MTU 1500 byte, IPv4/TCP header cơ bản 20 + 20 byte thường cho MSS 1460; IPv6/TCP header cơ bản 40 + 20 byte thường cho MSS 1440. TCP option làm header dài hơn, nên sender cần tính phần overhead khi đóng gói để tránh vượt Path MTU.

MSS được quảng bá trong SYN, không lặp lại như một trường riêng trong mỗi segment dữ liệu. Vì vậy, để xác định giá trị đã quảng bá, phải xem handshake. Kích thước payload quan sát sau đó chỉ cho biết sender đã gửi bao nhiêu byte trong các segment cụ thể; một segment nhỏ hơn MSS không chứng minh MSS thấp.

## 4. Window Scale: phải kiểm tra cả hai SYN và đúng chiều

**Window Scale** option có Kind 3 và Length 3. Nó cho phép mở rộng trường Window 16 bit để quảng bá receive window lớn hơn 65.535 byte. Mỗi đầu quảng bá hệ số shift của chính mình trong SYN.

Điều kiện quan trọng: cả SYN và SYN-ACK đều phải có Window Scale option thì scaling mới được bật cho kết nối. Hệ số do một đầu quảng bá được peer dùng để diễn giải trường Window mà chính đầu đó gửi trong các segment sau handshake.

Ví dụ:

```text
Client SYN:     Window Scale = 7
Server SYN-ACK: Window Scale = 8

Window do client quảng bá sau handshake: raw_window × 2^7
Window do server quảng bá sau handshake: raw_window × 2^8
```

Nếu chỉ SYN có Window Scale mà SYN-ACK không có, không được coi scaling đã được thương lượng. Trường Window trong chính SYN và SYN-ACK cũng không được scale; hệ số chỉ áp dụng cho các segment sau khi handshake hoàn tất.

Khi kiểm tra lưu lượng, đừng nhầm raw Window field với cửa sổ đã scale. Một công cụ có thể hiển thị cả hai; hãy ghi rõ giá trị đang đọc. Window Scale được thương lượng cũng không có nghĩa cửa sổ luôn lớn: receiver có thể quảng bá Window = 0 khi buffer đầy, hoặc một giá trị nhỏ theo tình trạng buffer.

## 5. SACK Permitted và SACK block: được phép không có nghĩa luôn xuất hiện

**SACK Permitted** có Kind 4, Length 2 và được quảng bá trong SYN. Nó cho biết endpoint sẵn sàng nhận SACK option từ peer. Để SACK có thể được dùng theo cả hai chiều, cả hai đầu cần quảng bá SACK Permitted trong SYN của mình.

Sau khi SACK được cho phép, receiver có thể gửi **SACK block** (Kind 5) trong ACK để báo các vùng byte đã nhận ngoài dải liên tục được cumulative ACK xác nhận. SACK đặc biệt hữu ích khi dữ liệu đến sai thứ tự hoặc có nhiều khoảng trống do mất segment.

Hai điểm cần phân biệt:

- SACK Permitted xuất hiện trong handshake cho biết khả năng nhận SACK đã được quảng bá.
- SACK block xuất hiện trong ACK sau đó cho biết receiver đang thực sự báo các vùng dữ liệu đã nhận.

Nếu SACK Permitted đã được thương lượng nhưng không có mất gói, không có dữ liệu đến sai thứ tự hoặc không có vùng byte cần báo bổ sung, capture có thể không chứa SACK block nào. Điều này không chứng minh SACK bị tắt.

Nếu chỉ một đầu quảng bá SACK Permitted, cần đọc theo chiều: đầu đã quảng bá cho phép peer gửi SACK block đến nó. Không nên kết luận rằng cả hai chiều đều có thể sử dụng SACK.

## 6. Timestamp: xác nhận thương lượng rồi mới diễn giải TSval/TSecr

TCP Timestamp option có Kind 8, Length 10 và chứa hai giá trị 32 bit: `TSval` (Timestamp Value) do bên gửi tạo, và `TSecr` (Timestamp Echo Reply) dùng để echo timestamp đã nhận từ peer.

Timestamp được thương lượng khi cả SYN và SYN-ACK đều chứa option này. Nếu chỉ một chiều gửi Timestamp trong handshake, không nên mặc định Timestamp đã được bật cho kết nối. Khi được thương lượng, timestamp thường xuất hiện trong các segment TCP tiếp theo (ngoại trừ RST theo quy tắc giao thức).

Timestamp hỗ trợ đo RTT và PAWS (Protection Against Wrapped Sequences). `TSval` là bộ đếm timestamp của TCP, không phải thời gian UTC hoặc giờ lịch. Khi đọc capture, hãy so sánh SYN/SYN-ACK trước, rồi mới diễn giải `TSval` và `TSecr` trong các segment sau.

## 7. Một số option khác có cơ chế riêng

Không phải mọi TCP option đều thương lượng theo cùng một quy tắc. Một số tính năng khác có thể xuất hiện tùy hệ điều hành và cấu hình:

- **TCP Fast Open (TFO):** dùng option trong SYN để trao đổi cookie và có thể cho phép dữ liệu ứng dụng đi cùng SYN trong những điều kiện nhất định. Cần phân biệt client đề xuất TFO, server chấp nhận cookie và việc dữ liệu trong SYN thực sự được chấp nhận/xử lý.
- **MPTCP:** dùng option riêng trong handshake để thiết lập khả năng Multipath TCP. Việc thấy option trong một SYN chưa đủ chứng minh kết nối MPTCP được thiết lập; phải kiểm tra phản hồi và các tín hiệu MPTCP tiếp theo.
- **SACK block:** không phải option thương lượng độc lập trong SYN; nó là thông tin được gửi sau khi SACK đã được cho phép.
- **TCP-AO hoặc TCP MD5:** phục vụ xác thực TCP trong các môi trường hỗ trợ. Sự hiện diện và khả năng sử dụng phụ thuộc cấu hình ở hai đầu và chính sách mạng.

Với option có quy trình đặc thù, hãy tra đúng đặc tả của option thay vì áp dụng máy móc quy tắc “phải có trong cả SYN và SYN-ACK”.

## 8. Ví dụ đọc một handshake hoàn chỉnh

Giả sử packet capture cho thấy:

```text
Client -> Server: SYN
  MSS = 1460
  Window Scale = 7
  SACK Permitted
  Timestamp

Server -> Client: SYN-ACK
  MSS = 1360
  Window Scale = 8
  SACK Permitted
  Timestamp

Client -> Server: ACK
```

Có thể kết luận:

| Option | Kết quả | Cách diễn giải |
|---|---|---|
| MSS | Mỗi đầu đã quảng bá giá trị riêng | Client gửi đến server theo MSS server quảng bá; server gửi đến client theo MSS client quảng bá |
| Window Scale | Có ở cả hai SYN | Scaling được bật; shift 7 áp dụng cho Window do client quảng bá, shift 8 áp dụng cho Window do server quảng bá |
| SACK Permitted | Có ở cả hai SYN | SACK có thể được dùng theo cả hai chiều |
| Timestamp | Có ở cả hai SYN | Timestamp được thương lượng; kiểm tra segment sau handshake để xác nhận việc sử dụng |

Nếu sau đó capture không có SACK block, chỉ có thể nói rằng chưa quan sát thấy SACK block trong khoảng capture đó. Không nên kết luận SACK không được thương lượng. Nếu các segment sau có Timestamp và Window field được diễn giải theo shift tương ứng, đó là bằng chứng về việc sử dụng các tính năng đã thương lượng.

## 9. Cách đọc khi option chỉ xuất hiện ở một phía

### Window Scale có trong SYN nhưng vắng trong SYN-ACK

Window Scale không được bật cho kết nối. Không áp dụng shift của client cho Window field sau handshake. Có thể một endpoint không hỗ trợ, bị tắt cấu hình hoặc option bị loại bỏ trên đường đi; cần thêm capture gần endpoint để xác định nguyên nhân.

### SACK Permitted chỉ có trong SYN-ACK

Server đã quảng bá rằng nó có thể nhận SACK block từ client; client không quảng bá khả năng nhận SACK trong SYN. Vì vậy, không được suy ra SACK hoạt động hai chiều. Hãy xem chiều gửi SACK block và điều kiện của từng đầu.

### Timestamp chỉ có trong SYN

Không có thương lượng Timestamp hai chiều theo quy tắc handshake thông thường. Đừng diễn giải các giá trị Timestamp sau đó như tính năng đã bật nếu SYN-ACK không chấp nhận option.

### MSS khác nhau giữa hai SYN

Đây là tình huống bình thường. MSS là giới hạn nhận được mỗi đầu quảng bá, nên không cần hai giá trị giống nhau. Hãy diễn giải theo chiều dữ liệu mà endpoint nhận.

## 10. Công cụ quan sát TCP option

### Wireshark

Bắt gói từ trước khi kết nối bắt đầu, rồi dùng các display filter sau để tìm handshake và option:

| Display filter | Mục đích |
|---|---|
| `tcp.flags.syn == 1` | Tìm SYN và SYN-ACK |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Chỉ tìm SYN đầu tiên |
| `tcp.options.mss_val` | Tìm packet có MSS option |
| `tcp.options.wscale.shift` | Tìm packet có Window Scale option |
| `tcp.options.sack_perm` | Tìm packet có SACK Permitted |
| `tcp.options.timestamp.tsval` | Tìm packet có Timestamp option |
| `tcp.options.sack_le` | Tìm packet có SACK block |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream cụ thể |

Tên field có thể thay đổi theo phiên bản Wireshark. Dùng bộ lọc gợi ý hoặc Packet Details để xác nhận tên trường. Khi so sánh, ghi rõ packet thuộc SYN hay SYN-ACK và chiều truyền.

### tcpdump trên Linux

Có thể yêu cầu tcpdump giải mã chi tiết TCP option trong các packet SYN:

```bash
sudo tcpdump -nn -vvv -i any 'tcp[tcpflags] & tcp-syn != 0'
```

Để lưu toàn bộ một kết nối cho Wireshark phân tích:

```bash
sudo tcpdump -nn -i any -s 0 -w tcp-options.pcap 'host 198.51.100.20 and tcp port 443'
```

Thay địa chỉ và cổng ví dụ bằng endpoint thực tế. Bắt gói từ trước SYN để không bỏ lỡ phần thương lượng. `-s 0` yêu cầu chụp đầy đủ packet; `-w` lưu capture vào file.

### Kiểm tra trạng thái socket

Trên Linux, `ss -tin` có thể hiển thị một số thông tin TCP nội bộ như RTT, retransmission, congestion window và trạng thái socket tùy kernel. Nó không thay thế packet capture khi cần xác nhận chính xác option trong handshake. Trên Windows, `Get-NetTCPConnection` giúp xem endpoint và trạng thái; để đọc TCP option, dùng packet capture phù hợp như Wireshark/Npcap.

## 11. Các yếu tố có thể làm capture khác với cấu hình endpoint

Một packet capture không phải lúc nào cũng phản ánh nguyên vẹn những gì ứng dụng hoặc TCP stack ở đầu kia đã tạo:

- **Middlebox sửa option:** firewall, NAT, load balancer hoặc thiết bị tối ưu WAN có thể loại bỏ, thay đổi MSS hoặc xử lý option.
- **SYN proxy:** thiết bị trung gian có thể kết thúc handshake từ client rồi tạo một kết nối TCP riêng đến server. Khi đó có hai kết nối và hai bộ option được thương lượng độc lập.
- **Bắt gói không đúng điểm:** capture giữa đường chỉ cho thấy packet tại điểm đó; để xác định endpoint quảng bá gì, cần so sánh capture gần cả hai đầu.
- **Capture bắt đầu muộn:** nếu SYN/SYN-ACK không có trong capture, không thể suy ra đầy đủ những option chỉ được quảng bá lúc handshake.
- **Packet capture bị mất hoặc bị cắt ngắn:** thiếu packet hoặc snap length quá nhỏ có thể khiến parser không thấy đủ header/option.
- **Offload ở NIC hoặc hệ điều hành:** TSO/GSO/GRO có thể làm kích thước hoặc cách hiển thị packet trên máy bắt khác với frame thực tế trên dây.

Nếu SYN ở client có Timestamp nhưng SYN đến server không có, hãy bắt gói ở cả hai phía để xác định option bị loại bỏ ở đoạn nào. Nếu có SYN proxy, hãy phân tích riêng handshake client–proxy và proxy–server; không gộp chúng thành một kết nối đầu cuối duy nhất.

## 12. Những hiểu lầm cần tránh

**“Hệ điều hành hỗ trợ option nghĩa là mọi kết nối đều bật option.”** Không đúng. Cấu hình, ứng dụng, peer và middlebox có thể ảnh hưởng đến việc quảng bá và thương lượng.

**“Option xuất hiện trong SYN là chắc chắn được sử dụng.”** Không đúng. Cần xem phản hồi SYN-ACK và quy tắc thương lượng của từng option.

**“Mọi option phải xuất hiện ở cả SYN và SYN-ACK.”** Không đúng. Một số option cần hai phía cùng quảng bá; một số khác, như MSS, được mỗi đầu gửi độc lập; các option khác có quy trình riêng.

**“SACK Permitted có nghĩa packet capture phải có SACK block.”** Không đúng. SACK block chỉ cần khi receiver có vùng dữ liệu ngoài phần liên tục cần báo.

**“Không thấy option trong capture chứng minh stack không hỗ trợ.”** Không đúng. Option có thể bị tắt, bị middlebox loại bỏ hoặc nằm ngoài điểm bắt gói.

**“MSS trong SYN là kích thước mọi segment dữ liệu.”** Không đúng. MSS là giới hạn tối đa TCP payload mà đầu quảng bá sẵn sàng nhận; segment thực tế thường nhỏ hơn.

## 13. Quy trình kết luận một option có thực sự được thương lượng

Khi đánh giá một TCP option, hãy thực hiện theo thứ tự:

1. Xác nhận capture có SYN và SYN-ACK của đúng một TCP connection.
2. Ghi lại option và giá trị ở từng chiều, không gộp hai endpoint.
3. Tra điều kiện thương lượng của option cụ thể: một phía quảng bá, hai phía cùng quảng bá hay một quy trình riêng.
4. Kết luận option đã được thương lượng hay chưa, nêu rõ chiều áp dụng nếu option có tính định hướng.
5. Đọc các segment sau handshake để xem option có thực sự được sử dụng hay không.
6. Nếu kết quả không nhất quán, kiểm tra middlebox, SYN proxy, capture point, packet loss và offload trước khi kết luận về khả năng của hệ điều hành.

Trong báo cáo, nên dùng cách diễn đạt có mức độ bằng chứng rõ ràng, ví dụ: “Client quảng bá Window Scale shift 7 trong SYN; server quảng bá shift 8 trong SYN-ACK; vì cả hai phía đều có option, Window Scale được thương lượng cho kết nối.” Hoặc: “SACK Permitted đã được quảng bá hai chiều nhưng capture chưa thấy SACK block; chưa có bằng chứng SACK block được sử dụng trong khoảng quan sát.”

TCP option không phải một danh sách tính năng bật giống nhau trên mọi kết nối. Mỗi kết nối có một kết quả riêng dựa trên những gì hai đầu quảng bá, quy tắc thương lượng của từng option và hành vi sau handshake. Phân biệt khả năng hỗ trợ, quảng bá, thương lượng và sử dụng giúp đọc packet capture chính xác, tìm được tác động của middlebox và giải thích đúng hiệu năng của TCP.
