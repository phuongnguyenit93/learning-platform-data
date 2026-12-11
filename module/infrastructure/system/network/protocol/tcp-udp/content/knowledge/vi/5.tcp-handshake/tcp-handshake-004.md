# Thương lượng MSS, Window Scale, SACK và Timestamp

TCP three-way handshake không chỉ xác lập trạng thái kết nối và đồng bộ số thứ tự ban đầu. Hai đầu còn dùng các TCP option trong gói `SYN` và `SYN-ACK` để thông báo khả năng mà mình hỗ trợ, từ đó cải thiện hiệu quả truyền dữ liệu. Bốn option thường gặp là **MSS**, **Window Scale**, **SACK Permitted** và **Timestamp**.

Các option này giải quyết những vấn đề khác nhau. MSS giới hạn lượng dữ liệu TCP mà một đầu sẵn sàng nhận trong một segment; Window Scale mở rộng cách biểu diễn receive window; SACK giúp báo những vùng dữ liệu đã nhận ngoài phần liên tục; Timestamp hỗ trợ đo RTT và phát hiện segment cũ. Hiểu rõ hướng quảng bá và điều kiện thương lượng của từng option giúp đọc packet capture và chẩn đoán hiệu năng TCP chính xác.

## 1. TCP option được trao đổi khi nào?

TCP header cơ bản dài 20 byte. Trường `Data Offset` cho biết độ dài TCP header tính theo đơn vị 4 byte. Nếu có option, header có thể dài tối đa 60 byte, tức có tối đa 40 byte dành cho option và phần đệm.

Các option có cấu trúc gồm loại (Kind), độ dài (Length) và dữ liệu tùy loại. Một số option có độ dài cố định; một số option như SACK có độ dài thay đổi. `NOP` (No-Operation) thường được dùng để căn chỉnh option theo ranh giới 32 bit; `EOL` (End of Option List) đánh dấu phần kết thúc danh sách option.

Các option thương lượng khả năng thường xuất hiện trong `SYN` và `SYN-ACK`, vì đây là lúc hai đầu trao đổi thông tin trước khi truyền dữ liệu thông thường. Không phải option nào cũng được gửi lại trong mọi segment:

| TCP option | Kind | Độ dài thường gặp | Vai trò |
|---|---:|---:|---|
| MSS | 2 | 4 byte | Quảng bá lượng dữ liệu TCP tối đa mà bên gửi option sẵn sàng nhận trong một segment |
| Window Scale | 3 | 3 byte | Quảng bá hệ số mở rộng trường Window cho chiều nhận của bên gửi option |
| SACK Permitted | 4 | 2 byte | Cho biết bên gửi hỗ trợ nhận thông tin Selective Acknowledgment |
| SACK | 5 | Thay đổi | Báo các khối dữ liệu đã nhận ngoài phần liên tục được ACK tích lũy xác nhận |
| Timestamp | 8 | 10 byte | Trao đổi timestamp để hỗ trợ RTT measurement và PAWS |

MSS, Window Scale và SACK Permitted chỉ được quảng bá trong các segment có cờ `SYN`. Timestamp được thương lượng trong handshake và, nếu được bật cho kết nối, thường xuất hiện trong các segment TCP tiếp theo (ngoại trừ RST). SACK block được gửi trong các segment ACK khi cần báo những vùng dữ liệu đã nhận không liên tục.

## 2. Trao đổi option trong three-way handshake

Giả sử máy khách và máy chủ đều hỗ trợ cả bốn tính năng. Ví dụ dưới đây dùng các giá trị minh họa để cho thấy mỗi đầu quảng bá khả năng nhận của chính mình:

```mermaid
sequenceDiagram
    participant C as Máy khách
    participant S as Máy chủ
    C->>S: SYN: MSS=1460, WS=7, SACK-Permitted, TSval=100000
    S->>C: SYN-ACK: MSS=1440, WS=8, SACK-Permitted, TSval=700000, TSecr=100000
    C->>S: ACK: TSval=100001, TSecr=700000
    C->>S: Dữ liệu TCP (các option đã thương lượng được sử dụng)
    S-->>C: ACK / dữ liệu TCP
```

Mỗi giá trị MSS hoặc Window Scale trong SYN mô tả khả năng của bên gửi option. Máy khách gửi MSS 1460 nghĩa là nó quảng bá khả năng nhận TCP payload tối đa 1460 byte trong một segment theo giới hạn MSS của nó; máy chủ dùng thông tin đó khi gửi dữ liệu về máy khách. Tương tự, MSS 1440 trong SYN-ACK là giới hạn mà máy chủ quảng bá cho chiều dữ liệu máy khách gửi đến máy chủ.

Window Scale cũng có tính định hướng. Máy khách gửi shift 7 để máy chủ biết cách diễn giải trường Window mà máy khách quảng bá sau handshake. Máy chủ gửi shift 8 để máy khách diễn giải trường Window do máy chủ quảng bá. SACK Permitted và Timestamp chỉ được dùng theo cơ chế đã thống nhất khi hai đầu cùng quảng bá hỗ trợ phù hợp.

Nếu một option không xuất hiện hoặc không được hai đầu hỗ trợ theo yêu cầu của nó, TCP vẫn có thể thiết lập kết nối bằng các cơ chế cơ bản. Kết nối có thể hoạt động nhưng bị giới hạn hơn, chẳng hạn receive window không mở rộng được hoặc việc phục hồi mất gói kém hiệu quả hơn.

## 3. MSS: quảng bá kích thước segment có thể nhận

**MSS (Maximum Segment Size)** là lượng dữ liệu TCP tối đa mà một đầu sẵn sàng nhận trong một segment, không tính header TCP và header IP. MSS option được gửi trong SYN. Mỗi đầu quảng bá MSS của mình; giá trị này điều khiển kích thước dữ liệu mà đầu kia nên gửi theo chiều đến bên quảng bá.

Ví dụ, máy khách quảng bá MSS 1460 và máy chủ quảng bá MSS 1360:

- Khi máy chủ gửi dữ liệu đến máy khách, máy chủ phải tôn trọng MSS 1460 mà máy khách quảng bá.
- Khi máy khách gửi dữ liệu đến máy chủ, máy khách phải tôn trọng MSS 1360 mà máy chủ quảng bá.

Hai đầu không trao đổi một con số MSS chung duy nhất. Mỗi chiều có giới hạn nhận riêng. Khi chọn kích thước segment thực tế, bên gửi còn phải xét Path MTU, header IP/TCP option, cửa sổ nhận, cửa sổ tắc nghẽn và lượng dữ liệu đang có để gửi.

### MSS liên quan gì đến MTU?

Với MTU 1500 byte, không có IP option và TCP header cơ bản 20 byte, giá trị MSS thường dùng là:

| IP version | Phép tính | MSS minh họa |
|---|---|---:|
| IPv4 | 1500 − 20 byte IPv4 header − 20 byte TCP header | 1460 byte |
| IPv6 | 1500 − 40 byte IPv6 header − 20 byte TCP header | 1440 byte |

MSS không phải MTU. MTU giới hạn toàn bộ IP packet trên một liên kết; MSS giới hạn dữ liệu TCP trong segment. TCP option như Timestamp làm TCP header dài hơn header cơ bản, nên sender cần tính phần overhead này khi tạo packet để tránh vượt Path MTU. Các tunnel VPN hoặc encapsulation cũng có thể làm Path MTU nhỏ hơn MTU của giao diện cục bộ.

MSS option không tự dò được MTU nhỏ nhất trên toàn tuyến. Path MTU Discovery (PMTUD) và các kỹ thuật điều chỉnh MSS ở thiết bị trung gian có thể được dùng để xử lý đường truyền có MTU nhỏ hơn. Nếu MSS quảng bá quá lớn hoặc thông báo ICMP cần thiết bị chặn, kết nối có thể gặp hiện tượng truyền được dữ liệu nhỏ nhưng thất bại với packet lớn.

## 4. Window Scale: mở rộng receive window

TCP dùng trường `Window` 16 bit để quảng bá **receive window (rwnd)**, tức lượng dữ liệu chưa được xác nhận mà bên nhận còn có thể tiếp nhận. Không có Window Scale, giá trị trường này tối đa là 65.535 byte. Trên đường truyền có băng thông cao và RTT lớn, 65 KB có thể quá nhỏ để giữ đủ dữ liệu đang bay trên mạng và tận dụng băng thông.

**Window Scale option** cho phép diễn giải trường Window sau handshake theo một hệ số lũy thừa của 2. Option có giá trị shift từ 0 đến 14; hệ số là `2^shift`. Nếu một đầu quảng bá shift 7, trường Window mà đầu đó gửi sau handshake được nhân với 128 để tính receive window thực tế.

Ví dụ:

```text
Window field trong segment = 20.000
Window Scale đã quảng bá bởi bên gửi segment = 7
Receive window được quảng bá = 20.000 x 2^7
                              = 2.560.000 byte
```

Điểm quan trọng là mỗi đầu quảng bá hệ số cho cửa sổ nhận của chính nó. Máy khách và máy chủ có thể dùng shift khác nhau. Hai đầu phải cùng gửi Window Scale option trong SYN của mình thì scaling mới được sử dụng cho kết nối. Giá trị Window trong chính SYN và SYN-ACK không được scale; việc áp dụng hệ số bắt đầu sau khi handshake hoàn tất.

Window Scale mở rộng **receive window**, không phải congestion window. `rwnd` bảo vệ bộ đệm bên nhận; `cwnd` do sender quản lý để kiểm soát lượng dữ liệu đưa vào mạng theo thuật toán congestion control. Lượng dữ liệu chưa được ACK mà sender có thể duy trì thường bị giới hạn bởi giá trị nhỏ hơn giữa `rwnd` và `cwnd`.

Nếu Window Scale không được thương lượng, TCP vẫn hoạt động nhưng trường Window chỉ biểu diễn tối đa 65.535 byte. Với kết nối có RTT cao, điều này có thể giới hạn throughput dù đường truyền còn băng thông.

## 5. SACK Permitted và Selective Acknowledgment

ACK tích lũy thông thường xác nhận byte kế tiếp mà bên nhận đang chờ. Cách này cho biết phần dữ liệu liên tục đã nhận, nhưng không mô tả đầy đủ các vùng dữ liệu phía sau một khoảng bị mất.

Ví dụ, máy nhận nhận được các byte `[1000, 2000)`, bị thiếu `[2000, 3000)`, nhưng vẫn nhận được `[3000, 4000)` và `[4000, 5000)`. ACK tích lũy vẫn là `2000`, vì byte 2000 là byte đầu tiên còn thiếu. Nếu SACK đã được thương lượng, máy nhận có thể báo thêm các khối `[3000, 5000)` để cho sender biết phần dữ liệu phía sau khoảng trống đã đến nơi.

**SACK Permitted** là option Kind 4, Length 2, được gửi trong SYN để thông báo rằng bên gửi sẵn sàng nhận SACK option từ đầu kia. Khi một đầu quảng bá SACK Permitted, đầu kia có thể gửi **SACK option** (Kind 5) trong các ACK gửi đến đầu đó để liệt kê một hoặc nhiều khối byte đã nhận ngoài phần liên tục được xác nhận bởi ACK tích lũy. Để SACK có thể được sử dụng theo cả hai chiều, cả hai đầu đều phải quảng bá SACK Permitted trong SYN của mình.

SACK giúp sender xác định chính xác hơn vùng nào bị thiếu và chỉ truyền lại dữ liệu cần thiết, thay vì phải suy đoán từ các ACK trùng lặp. Nó đặc biệt hữu ích khi nhiều segment bị mất trong cùng một cửa sổ truyền. Tuy nhiên:

- ACK tích lũy vẫn tiếp tục được sử dụng; SACK bổ sung thông tin về các vùng đã nhận.
- SACK không có nghĩa ứng dụng đã đọc hoặc xử lý dữ liệu.
- SACK block bị giới hạn bởi không gian TCP option còn lại trong segment ACK.
- Nếu SACK Permitted không được hai đầu thương lượng, kết nối vẫn có thể dùng ACK tích lũy và các cơ chế phục hồi TCP khác.

SACK không thay thế retransmission. Nó cung cấp thêm thông tin để sender quyết định dữ liệu nào cần truyền lại, qua đó cải thiện hiệu quả phục hồi khi mất gói.

## 6. Timestamp: RTT measurement và bảo vệ số thứ tự

**Timestamp option** (Kind 8, Length 10) mang hai giá trị 32 bit:

- `TSval` (Timestamp Value): giá trị timestamp do bên gửi tạo ra, thường tăng theo đồng hồ timestamp nội bộ của TCP.
- `TSecr` (Timestamp Echo Reply): echo lại giá trị TSval gần nhất mà bên gửi nhận được từ đầu kia.

Trong handshake, máy khách gửi TSval trong SYN. Máy chủ đưa TSval của mình vào SYN-ACK và đặt TSecr bằng giá trị nhận từ máy khách. Máy khách phản hồi bằng ACK với TSecr echo lại timestamp của máy chủ. Nếu Timestamp được thương lượng, option này thường tiếp tục xuất hiện trong các segment TCP sau đó.

Timestamp hỗ trợ hai mục đích chính:

1. **Đo RTT:** khi sender nhận được phản hồi echo timestamp, nó có thể tính mẫu thời gian khứ hồi mà không phải chỉ dựa vào việc ghép ACK với segment đã gửi. TCP vẫn sử dụng các thuật toán ước lượng RTT và RTO riêng.
2. **PAWS (Protection Against Wrapped Sequences):** trên kết nối tốc độ cao, không gian số thứ tự 32 bit có thể quay vòng trong thời gian tương đối ngắn. Timestamp giúp receiver nhận biết segment cũ có TSval lạc hậu và tránh nhầm nó với dữ liệu mới khi sequence number đã quay vòng.

TSval không phải thời gian lịch (wall-clock) hay thời điểm UTC. Nó là bộ đếm timestamp của TCP; đơn vị và tần suất tăng phụ thuộc cách triển khai. Không nên dùng TSval để suy ra thời gian thực tuyệt đối giữa hai máy.

Timestamp chỉ được sử dụng khi hai đầu thương lượng hỗ trợ trong handshake. Nếu option bị loại bỏ hoặc không được cả hai đầu chấp nhận, TCP vẫn có thể hoạt động nhưng mất các lợi ích liên quan đến timestamp và PAWS.

## 7. So sánh bốn option và điều kiện thương lượng

| Option | Được gửi khi nào? | Cần hai đầu cùng hỗ trợ? | Lợi ích chính |
|---|---|---|---|
| MSS | SYN và SYN-ACK | Mỗi đầu quảng bá MSS nhận của mình | Giới hạn kích thước TCP payload theo khả năng nhận |
| Window Scale | SYN và SYN-ACK | Có; cả hai SYN phải có option | Cho phép receive window lớn hơn 65.535 byte |
| SACK Permitted | SYN và SYN-ACK | Có; cả hai đầu phải cho phép SACK | Bật khả năng báo các khối dữ liệu đã nhận |
| Timestamp | SYN và SYN-ACK, sau đó trên segment theo thỏa thuận | Có; trao đổi timestamp hai chiều | Hỗ trợ RTT measurement và PAWS |

Các option có thể xuất hiện theo thứ tự khác nhau trong TCP header. Không nên dựa vào vị trí cố định của MSS, Window Scale hay Timestamp khi đọc byte thô; hãy dùng parser của Wireshark hoặc kiểm tra trường Kind/Length để xác định chính xác.

Tổng độ dài TCP option bị giới hạn bởi kích thước header tối đa 60 byte. Vì header cơ bản đã chiếm 20 byte, chỉ còn tối đa 40 byte cho option và padding. Timestamp, MSS, Window Scale và SACK Permitted có thể cùng xuất hiện, nhưng option SACK block trong ACK sau này còn phải chia sẻ không gian giới hạn đó với các option khác.

## 8. Quan sát các option trong Wireshark và tcpdump

Khi kiểm tra khả năng thương lượng, hãy bắt gói từ đầu kết nối để thấy cả SYN và SYN-ACK. Nếu chỉ bắt đầu sau khi kết nối đã thiết lập, bạn có thể bỏ lỡ những option chỉ xuất hiện trong handshake như MSS, Window Scale và SACK Permitted.

Trong Wireshark, dùng các display filter sau để tìm gói và trường liên quan:

| Display filter | Nội dung |
|---|---|
| `tcp.flags.syn == 1` | Tìm SYN và SYN-ACK |
| `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Chỉ tìm SYN mở đầu |
| `tcp.options.mss_val` | Segment có MSS option |
| `tcp.options.wscale.shift` | Segment có Window Scale option |
| `tcp.options.sack_perm` | Segment có SACK Permitted |
| `tcp.options.timestamp.tsval` | Segment có Timestamp option |
| `tcp.options.sack_le` | Segment có SACK block |

Trong packet details, mở `Transmission Control Protocol` → `Options` để xem Kind, Length và giá trị của từng option. So sánh SYN với SYN-ACK để xác định mỗi đầu đã quảng bá khả năng nào. Với Window Scale, ghi nhận shift riêng của từng đầu và áp dụng nó cho trường Window mà chính đầu đó gửi sau handshake.

Trên Linux, có thể yêu cầu tcpdump giải mã chi tiết TCP option trong các segment SYN:

```bash
sudo tcpdump -nn -vvv -i any 'tcp[tcpflags] & tcp-syn != 0'
```

Tùy chọn `-vvv` yêu cầu mức giải mã chi tiết hơn; cú pháp và các trường hiển thị phụ thuộc phiên bản tcpdump. Wireshark thường thuận tiện hơn khi cần so sánh các option và theo dõi SACK block trong toàn bộ luồng.

### Các dấu hiệu cần chú ý

- **MSS khác nhau giữa SYN và SYN-ACK:** điều này bình thường vì mỗi đầu quảng bá giới hạn nhận của chính nó. Hãy kiểm tra MSS theo đúng chiều dữ liệu.
- **Không thấy Window Scale trong một SYN:** scaling có thể không được thương lượng cho kết nối. Kiểm tra cả hai SYN; nếu một đầu không gửi option thì không dùng scaling.
- **SACK Permitted chỉ xuất hiện ở một đầu:** chỉ chiều gửi SACK đến đầu đã quảng bá option mới được cho phép; không có khả năng SACK đầy đủ theo cả hai chiều.
- **SYN có Timestamp nhưng SYN-ACK không có:** Timestamp có thể không được thương lượng hoặc option bị thay đổi trên đường đi. So sánh bản bắt gói ở hai đầu để tìm thiết bị trung gian can thiệp.
- **Có ACK lặp lại nhưng không có SACK block:** có thể SACK chưa được thương lượng, hoặc điều kiện nhận dữ liệu không liên tục chưa phát sinh SACK block.
- **Window field nhỏ dù Window Scale đã bật:** kiểm tra giá trị raw, shift của đúng bên gửi và receive buffer. Đừng nhầm receive window với congestion window.

## 9. Những hiểu lầm thường gặp

**“MSS trong SYN cho biết segment mà chính người gửi SYN sẽ gửi.”** Không đúng. MSS là giới hạn TCP payload mà người gửi SYN quảng bá là sẵn sàng nhận. Đầu kia dùng giá trị đó khi gửi dữ liệu về.

**“Hai đầu chọn một MSS chung bằng giá trị nhỏ hơn.”** Không chính xác. Mỗi đầu quảng bá MSS nhận của mình; giới hạn gửi theo mỗi chiều được xác định từ MSS mà đầu nhận quảng bá, đồng thời còn bị giới hạn bởi PMTU và các điều kiện gửi khác.

**“Window Scale nhân mọi trường Window, kể cả trong SYN.”** Không đúng. Trường Window trong SYN và SYN-ACK không được scale. Hệ số chỉ áp dụng cho trường Window trong các segment sau khi handshake hoàn tất và chỉ khi cả hai đầu đã gửi Window Scale option.

**“SACK thay thế ACK tích lũy.”** Không đúng. ACK tích lũy vẫn xác nhận phần byte liên tục; SACK bổ sung các vùng đã nhận phía sau khoảng trống.

**“Timestamp là thời gian thực của máy gửi.”** Không đúng. TSval là bộ đếm timestamp của TCP, không phải giờ lịch. Nó phục vụ các cơ chế vận chuyển như RTT measurement và PAWS.

**“Thiếu một TCP option thì kết nối chắc chắn thất bại.”** Không đúng. Các option này nâng cao hiệu quả hoặc mở rộng khả năng. TCP vẫn có thể thiết lập kết nối với bộ tính năng cơ bản nếu một số option không được hỗ trợ hoặc không được thương lượng.

## 10. Cách phân tích một handshake thực tế

Khi đọc một bản bắt gói, hãy tìm SYN đầu tiên và ghi lại MSS, Window Scale, SACK Permitted, Timestamp cùng Window field. Tiếp theo kiểm tra SYN-ACK để biết máy chủ quảng bá giá trị nào. Cuối cùng xem ACK hoàn tất handshake và các segment dữ liệu đầu tiên để xác nhận Timestamp, Window scaling và SACK có được sử dụng đúng cách hay không.

Đừng diễn giải một option chỉ từ tên của nó. MSS mô tả khả năng nhận theo chiều ngược lại; Window Scale mô tả cách diễn giải receive window do bên quảng bá gửi; SACK Permitted mở khả năng báo khối dữ liệu; Timestamp hỗ trợ đo RTT và nhận diện segment cũ. Đặt mỗi giá trị vào đúng chiều truyền sẽ giúp xác định chính xác vì sao một kết nối có throughput thấp, phục hồi mất gói kém hoặc biểu hiện khác nhau giữa các máy.
