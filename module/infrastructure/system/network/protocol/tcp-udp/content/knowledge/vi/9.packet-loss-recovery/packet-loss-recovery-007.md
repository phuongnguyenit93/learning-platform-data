# Tail Loss Probe và mất gói ở cuối đợt truyền

Khi TCP đang gửi một loạt segment liên tiếp, mất một segment ở giữa thường để lại các segment phía sau đến receiver. Những segment đến sau tạo ra khoảng trống dữ liệu và có thể khiến receiver gửi nhiều **Duplicate ACK**. Sender dùng tín hiệu này để phát hiện mất gói sớm. Nhưng nếu segment bị mất là segment cuối cùng của đợt truyền, không còn dữ liệu phía sau để tạo Duplicate ACK. Sender có thể phải chờ **Retransmission Timeout (RTO)** mới biết rằng dữ liệu cuối chưa đến nơi.

**Tail Loss Probe (TLP)** giải quyết tình huống đó bằng cách chủ động gửi một packet thăm dò khi dữ liệu chưa được xác nhận quá thời gian dự kiến. Probe tạo thêm phản hồi từ receiver, giúp sender phát hiện mất dữ liệu sớm hơn RTO. Trong các TCP stack hiện đại, TLP thường được kết hợp với **RACK (Recent ACKnowledgment)** để nhận diện segment bị mất dựa trên thời điểm gửi và phản hồi nhận được. TLP không thay thế ACK tích lũy, SACK hay RTO; nó bổ sung một cách khơi gợi phản hồi khi đợt truyền kết thúc bằng một khoảng mất gói.

## 1. Vì sao mất gói ở cuối đợt truyền khó phát hiện?

TCP đánh số byte trong luồng dữ liệu. Receiver gửi cumulative ACK để báo byte tiếp theo mà nó đang chờ. Nếu segment ở giữa bị mất nhưng những segment có sequence number cao hơn vẫn đến, receiver giữ dữ liệu đến sai thứ tự và lặp lại ACK number tại byte còn thiếu. Sender có thể nhận đủ số Duplicate ACK cần thiết để kích hoạt Fast Retransmit.

Mất gói ở cuối đợt truyền khác ở chỗ không có segment mới phía sau để đến receiver. Nếu segment cuối bị mất, receiver không nhận được gì mới để tạo Duplicate ACK. Sender chỉ biết rằng dữ liệu vẫn chưa được xác nhận; nếu không có tín hiệu khác, nó phải đợi bộ định thời RTO.

Ví dụ sender gửi ba segment:

| Segment | Dải byte | Kết quả |
|---|---|---|
| 1 | `[1000, 1500)` | Đến receiver |
| 2 | `[1500, 2000)` | Đến receiver |
| 3 | `[2000, 2500)` | Bị mất |

Receiver đã nhận liên tục đến byte 2499, nên ACK number là `2500`. Vì segment 3 là dữ liệu cuối cùng trong đợt truyền, không có segment sau nó đến để tạo thêm ACK lặp. Sender không thể dùng chuỗi Duplicate ACK như khi segment 2 bị mất và segment 3 vẫn đến nơi.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment 1 [1000,1500)
    R-->>S: ACK 1500
    S->>R: Segment 2 [1500,2000)
    R-->>S: ACK 2000
    S-xR: Segment 3 [2000,2500) bị mất
    Note over S,R: Không có segment phía sau đến receiver để tạo Duplicate ACK
    Note over S: Nếu không có probe, sender có thể phải đợi RTO
```

Đây là **tail loss**: một hoặc nhiều packet cuối cùng của một đợt truyền bị mất. Nó có thể xảy ra ở cuối một phản hồi HTTP, một lần ghi dữ liệu vào socket, một đợt truyền tệp hoặc bất kỳ lúc nào ứng dụng tạm ngừng gửi sau khi đã đưa dữ liệu vào mạng.

## 2. RTO và giới hạn của việc chỉ chờ timeout

RTO là bộ định thời để TCP truyền lại dữ liệu chưa được xác nhận khi không nhận được ACK trong khoảng thời gian ước lượng. RTO cần đủ dài để tránh truyền lại quá sớm khi mạng chỉ đang có độ trễ cao. Vì vậy, nó là cơ chế dự phòng cần thiết, nhưng có thể làm phục hồi tail loss chậm hơn thời gian RTT thông thường.

Khi segment cuối bị mất và không còn packet sau nó, sender có thể ở trạng thái chờ ACK cho đến khi RTO hết hạn. Sau đó sender truyền lại dữ liệu chưa được xác nhận. Nếu ACK cho lần truyền lại đến, luồng TCP tiếp tục bình thường.

RTO vẫn cần thiết vì probe cũng có thể bị mất, receiver có thể không phản hồi hoặc đường truyền có thể đang gián đoạn. TLP giúp sender thử khơi gợi phản hồi sớm; nếu probe không tạo được phản hồi hữu ích, RTO vẫn là cơ chế phục hồi cuối cùng.

## 3. Tail Loss Probe hoạt động như thế nào?

TLP đặt một bộ định thời thăm dò cho kết nối có dữ liệu đang chờ ACK. Nếu ACK không đến trước khi bộ định thời này hết hạn, sender gửi một **probe packet** để tạo thêm cơ hội nhận phản hồi từ receiver. Tùy tình trạng dữ liệu, probe có thể là:

- **Truyền lại segment dữ liệu cuối cùng chưa được xác nhận:** dùng khi sender không có dữ liệu mới phù hợp để gửi. Nếu segment cuối thực sự bị mất, lần truyền lại có thể đến receiver và làm cumulative ACK tiến lên.
- **Gửi một segment dữ liệu mới:** dùng khi ứng dụng còn dữ liệu mới sẵn sàng gửi và các giới hạn truyền cho phép. Nếu dữ liệu trước đó bị mất, segment mới có thể đến sau khoảng trống và khiến receiver phản hồi bằng ACK lặp hoặc SACK block.

Probe không phải một thông điệp điều khiển TCP riêng với cờ mới. Nó là một packet TCP mang dữ liệu được gửi với mục tiêu tạo phản hồi ACK. Việc lựa chọn retransmission hay dữ liệu mới phụ thuộc trạng thái gửi, dữ liệu ứng dụng đang có và cách triển khai TCP.

```mermaid
flowchart TD
    A[Sender còn dữ liệu chưa được ACK] --> B[Chờ ACK trong khoảng thời gian TLP]
    B --> C{ACK đến trước khi timer hết?}
    C -->|Có| D[Tiếp tục truyền bình thường]
    C -->|Không| E[Phát một probe packet]
    E --> F{Receiver phản hồi thế nào?}
    F -->|ACK tiến lên| G[Dữ liệu đã được xác nhận]
    F -->|ACK lặp hoặc SACK báo gap| H[Phát hiện vùng dữ liệu có thể bị mất]
    H --> I[RACK hoặc cơ chế phục hồi chọn dữ liệu cần truyền lại]
    F -->|Không có ACK hữu ích| J[Tiếp tục chờ RTO]
    J --> K[RTO retransmission nếu vẫn chưa được xác nhận]
```

TLP thường được thiết kế để gửi probe trước khi RTO hết hạn. Bộ định thời được tính dựa trên ước lượng RTT và các giới hạn của thuật toán, nhưng giá trị cụ thể phụ thuộc triển khai và cấu hình. Không nên áp dụng một con số timeout cố định cho mọi hệ điều hành hoặc mọi kết nối.

## 4. Hai ví dụ về phản hồi sau probe

### Trường hợp A: segment cuối bị mất, probe truyền lại segment đó

Sender đã gửi segment `[2000, 2500)` nhưng không nhận ACK. Khi TLP timer hết hạn, sender retransmit segment cuối. Receiver nhận được dữ liệu còn thiếu, ghép nó vào luồng liên tục và gửi ACK number `2500`. Sender biết dữ liệu đã được xác nhận mà không phải đợi hết RTO.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment [1000,1500)
    R-->>S: ACK 1500
    S->>R: Segment [1500,2000)
    R-->>S: ACK 2000
    S-xR: Segment [2000,2500) bị mất
    Note over S: TLP timer hết hạn trước RTO
    S->>R: TLP probe: retransmit [2000,2500)
    R-->>S: ACK 2500
```

Trong trường hợp này, probe trực tiếp phục hồi tail segment bị mất. ACK tiến lên vì receiver đã nhận đủ các byte liên tục đến hết vùng dữ liệu đó.

### Trường hợp B: probe là dữ liệu mới và tạo phản hồi về gap

Giả sử sender còn dữ liệu mới `[2500, 3000)` sau khi segment `[2000, 2500)` bị mất. Probe có thể mang dữ liệu mới này. Receiver nhận dữ liệu mới nhưng vẫn thiếu `[2000, 2500)`, nên cumulative ACK giữ ở `2000`. Nếu SACK đã được thương lượng, receiver có thể báo vùng `[2500, 3000)` đã đến. Sender có thêm thông tin để nhận diện và phục hồi vùng thiếu.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S-xR: Segment [2000,2500) bị mất
    Note over S: TLP timer hết hạn; còn dữ liệu mới
    S->>R: TLP probe: dữ liệu [2500,3000)
    R-->>S: ACK 2000 (có thể kèm SACK [2500,3000))
    Note over S: Có phản hồi cho biết dữ liệu probe đã đến nhưng gap vẫn còn
    Note over S: RACK có thể xác định segment cũ đã mất sau khi xét reordering window
    S->>R: Retransmit vùng [2000,2500)
    R-->>S: ACK 3000
```

Nếu không có SACK, receiver vẫn có thể gửi ACK lặp tại `2000`, nhưng sender có ít thông tin hơn về vùng dữ liệu mới đã đến. Khi có SACK, sender phân biệt rõ hơn giữa vùng đã nhận và vùng còn thiếu.

## 5. TLP và RACK phối hợp ra sao?

**RACK (Recent ACKnowledgment)** là cơ chế phát hiện mất dữ liệu dựa trên thời điểm gửi packet và phản hồi cho biết một packet gửi sau đã được nhận. Thay vì chỉ đếm Duplicate ACK, RACK so sánh thời điểm truyền các packet chưa được xác nhận với packet mới hơn đã được xác nhận, đồng thời xét một khoảng dung sai cho packet reordering.

TLP và RACK có vai trò bổ sung:

- **TLP tạo phản hồi:** khi không có packet phía sau để tạo ACK lặp, TLP gửi probe để receiver có cơ hội phản hồi.
- **RACK đánh giá mất dữ liệu:** nếu probe hoặc packet mới hơn được xác nhận nhưng một packet cũ hơn vẫn chưa được xác nhận sau khoảng reordering phù hợp, RACK có thể đánh dấu packet cũ là mất và yêu cầu truyền lại.
- **SACK cung cấp vùng đã nhận:** khi được thương lượng, SACK giúp sender biết receiver đã có những byte nào ngoài vùng liên tục được ACK tích lũy xác nhận.

RACK tránh coi mọi packet đến sai thứ tự là mất ngay lập tức. Nếu packet cũ chỉ đến trễ trong giới hạn reordering, sender có thể chờ thêm thay vì retransmit không cần thiết. Khi bằng chứng thời gian đủ mạnh, RACK đánh dấu mất và TCP truyền lại dữ liệu.

TLP không tự xác định chính xác packet nào đã mất trong mọi trường hợp. Mục tiêu đầu tiên của nó là tạo một phản hồi mới. RACK, SACK và các quy tắc phục hồi TCP dùng phản hồi đó để quyết định bước tiếp theo. Cách phối hợp chi tiết phụ thuộc TCP stack; RFC 8985 mô tả RACK-TLP.

## 6. Khi nào TLP giúp ích và khi nào không?

TLP hữu ích nhất khi kết nối có dữ liệu đang chờ ACK nhưng không có thêm packet phía sau để tạo phản hồi mất gói. Các ví dụ gồm:

- Packet cuối của một phản hồi máy chủ bị mất ngay trước khi máy chủ ngừng gửi.
- Đợt ghi cuối cùng của một lần truyền tệp bị mất trong khi ứng dụng tạm thời không có dữ liệu mới.
- Một hoặc vài segment cuối của burst bị mất, khiến cumulative ACK dừng lại và không có segment sau gap.
- Kết nối có RTT tương đối ổn định, cho phép bộ định thời thăm dò tạo phản hồi trước RTO mà không quá nhạy với reordering.

TLP không bảo đảm mọi mất gói được phục hồi ngay. Một số tình huống hạn chế:

- **Probe cũng bị mất:** sender không nhận được phản hồi hữu ích và cuối cùng phải dựa vào RTO.
- **Không có dữ liệu đang chờ ACK:** không có tail data để thăm dò; TCP không cần gửi probe chỉ để kiểm tra kết nối đang rảnh.
- **Ứng dụng không có dữ liệu mới:** sender có thể phải retransmit dữ liệu cuối cùng chưa được xác nhận thay vì gửi probe mới.
- **Packet chỉ bị đảo thứ tự:** probe có thể làm lộ gap, nhưng RACK cần xét reordering window để tránh retransmission sớm không cần thiết.
- **Đường truyền đang mất kết nối hoặc ACK bị lọc:** probe không thể tạo phản hồi nếu receiver hoặc đường về không hoạt động.

TLP không thay thế TCP keepalive. Keepalive kiểm tra một kết nối nhàn rỗi theo chính sách riêng; TLP xử lý dữ liệu đang chờ ACK ở cuối một đợt truyền. Nó cũng không phải zero-window probe: persist/zero-window probing xử lý tình huống receiver quảng bá cửa sổ nhận bằng 0 và sender cần kiểm tra khi nào cửa sổ mở lại.

## 7. So sánh TLP, Fast Retransmit và RTO

| Cơ chế | Tín hiệu kích hoạt | Hành động chính | Trường hợp điển hình |
|---|---|---|---|
| Fast Retransmit | Đủ Duplicate ACK theo thuật toán, thường là 3 trong TCP cổ điển | Truyền lại dữ liệu chưa được xác nhận sớm | Segment ở giữa bị mất, có dữ liệu phía sau đến receiver |
| Tail Loss Probe | TLP timer hết hạn khi còn dữ liệu chưa được ACK | Gửi probe bằng retransmission hoặc dữ liệu mới để tạo ACK | Segment cuối hoặc phần đuôi của burst bị mất |
| RACK | Có bằng chứng thời gian từ packet mới hơn đã được xác nhận, vượt reordering window | Đánh dấu packet cũ là mất để phục hồi | Phát hiện mất gói theo thời gian, thường phối hợp SACK/TLP |
| RTO | Bộ định thời retransmission hết hạn khi dữ liệu vẫn chưa được ACK | Truyền lại dữ liệu chưa xác nhận và điều chỉnh trạng thái tắc nghẽn theo thuật toán | Cơ chế dự phòng khi không có phản hồi đủ sớm |

Fast Retransmit dựa trên ACK lặp. TLP chủ động tạo thêm cơ hội nhận ACK. RACK dùng thời điểm gửi và phản hồi mới để phát hiện mất dữ liệu. RTO là cơ chế dự phòng khi các tín hiệu phục hồi sớm không đủ.

## 8. Quan sát tail loss và TLP trong packet capture

Khi điều tra độ trễ phục hồi, cần bắt gói từ trước lúc burst bắt đầu và giữ lại cả chiều dữ liệu lẫn ACK. Một bản capture chỉ bắt đầu sau khi RTO đã xảy ra có thể bỏ lỡ nguyên nhân ban đầu.

Trong Wireshark, các display filter sau có thể giúp tìm dấu hiệu liên quan:

| Display filter | Mục đích |
|---|---|
| `tcp.analysis.retransmission` | Tìm segment được Wireshark nhận diện là truyền lại |
| `tcp.analysis.fast_retransmission` | Tìm retransmission được nhận diện là fast retransmission |
| `tcp.analysis.duplicate_ack` | Tìm ACK lặp trước hoặc trong quá trình phục hồi |
| `tcp.stream eq 0` | Giới hạn vào một TCP stream cụ thể |

Không phải phiên bản Wireshark nào cũng phân tích các sự kiện retransmission giống nhau. Có thể tra cứu danh sách display filter trong phiên bản đang dùng hoặc tìm trực tiếp `tcp.analysis` trong bộ lọc gợi ý. TLP không có cờ riêng trong TCP header, nên không thể chỉ lọc một cờ `TLP` để nhận diện chắc chắn probe. Cần suy luận từ thời điểm gửi, sequence number, ACK/SACK phản hồi và hành vi retransmission; một retransmission sau khoảng chờ dài có thể liên quan RTO nhưng cần đối chiếu timestamp và socket metrics để xác nhận.

### Quy trình phân tích

1. Xác định burst dữ liệu và segment cuối chưa được ACK.
2. Ghi lại sequence number, payload length và ACK number cuối cùng mà sender nhận được.
3. Kiểm tra có segment mới hơn đến receiver tạo Duplicate ACK/SACK hay không. Nếu không có, đây có thể là tail loss.
4. Quan sát khoảng thời gian từ packet cuối đến packet probe hoặc retransmission tiếp theo.
5. Xác định probe là retransmission của segment cuối hay dữ liệu mới bằng sequence number và payload.
6. Kiểm tra phản hồi ACK: ACK tiến lên, ACK lặp hay ACK có SACK block.
7. Xem sender có retransmit vùng thiếu theo RACK hoặc cuối cùng chờ RTO hay không.

Trên Linux, có thể bắt TCP stream bằng tcpdump:

```bash
sudo tcpdump -nn -i any -s 0 -w tail-loss.pcap 'host 198.51.100.20 and tcp port 443'
```

Thay endpoint ví dụ bằng địa chỉ và cổng thực tế. Trong lúc kiểm tra trên Linux, `ss -ti` có thể hiển thị thông tin TCP nội bộ như RTT, RTO, retransmission và congestion window tùy kernel. Một số kernel cung cấp bộ đếm thống kê liên quan loss probe/RACK qua `nstat`; tên bộ đếm và khả năng hiện diện thay đổi theo phiên bản.

Ví dụ xem một số bộ đếm nếu kernel hỗ trợ:

```bash
nstat -az | grep -E 'TcpExtTCPLossProbes|TcpExtTCPTimeouts|TcpExtTCPFastRetrans'
```

Các bộ đếm tổng thể chỉ giúp nhận biết xu hướng trên máy, không xác định probe của một kết nối cụ thể. Cần đối chiếu với packet capture, socket metrics và log ứng dụng.

## 9. Ví dụ đọc một tail loss trong thực tế

Giả sử một máy chủ gửi phản hồi gồm bốn segment. Receiver ACK ba segment đầu nhưng không thấy segment cuối. Sau đó máy chủ tạm ngừng gửi vì đã ghi xong phản hồi.

| Thời điểm tương đối | Sự kiện | Diễn giải |
|---|---|---|
| T0 | Segment 1, 2, 3 được gửi và nhận | Receiver ACK tiến theo luồng byte |
| T1 | Segment 4 bị mất | ACK vẫn đứng tại byte đầu segment 4 |
| T2 | Không có segment sau đến receiver | Không có chuỗi Duplicate ACK từ dữ liệu phía sau |
| T3 | TLP timer hết hạn | Sender gửi probe |
| T4 | Probe đến receiver | Receiver phản hồi ACK tiến lên hoặc ACK/SACK cho biết còn gap |
| T5 | Sender nhận phản hồi | TCP xác nhận dữ liệu hoặc phục hồi vùng mất theo cơ chế đang dùng |

Nếu probe là retransmission segment 4 và nó đến nơi, ACK có thể tiến qua toàn bộ phản hồi. Nếu probe là dữ liệu mới phía sau segment 4, receiver có thể gửi ACK lặp tại byte đầu segment 4 và SACK vùng probe. RACK có thể dùng bằng chứng đó để xác định segment 4 đã mất sau khi xét khả năng reordering.

Nếu probe không đến nơi hoặc phản hồi không quay về sender, sender vẫn cần RTO. Khi đó, capture có thể cho thấy một khoảng chờ dài hơn giữa lần gửi dữ liệu cuối và lần retransmission tiếp theo.

## 10. Những hiểu lầm cần tránh

**“TLP là một cờ TCP riêng.”** Không đúng. TLP là chiến lược gửi probe packet ở tầng TCP; packet probe vẫn là segment TCP bình thường mang dữ liệu.

**“TLP luôn retransmit segment cuối.”** Không đúng. Tùy trạng thái, probe có thể retransmit dữ liệu cuối chưa được xác nhận hoặc gửi dữ liệu mới nếu ứng dụng có dữ liệu sẵn sàng.

**“TLP thay thế RTO.”** Không đúng. TLP nhằm khơi gợi ACK sớm hơn; RTO vẫn là cơ chế dự phòng nếu probe không tạo phản hồi hữu ích.

**“TLP tự xác định chính xác packet nào bị mất.”** Không đúng. Probe tạo phản hồi. RACK, SACK và cơ chế phục hồi TCP dùng thông tin đó để đánh giá vùng dữ liệu còn thiếu và quyết định retransmission.

**“Không thấy Duplicate ACK nghĩa là không mất packet.”** Không đúng. Mất segment cuối của burst thường không có dữ liệu phía sau để tạo Duplicate ACK. Đây chính là trường hợp TLP hướng tới.

**“TLP, keepalive và zero-window probe là cùng một loại probe.”** Không đúng. TLP xử lý dữ liệu đang chờ ACK; keepalive kiểm tra kết nối nhàn rỗi; zero-window probing xử lý cửa sổ nhận bằng 0.

## 11. Cách kết luận khi chẩn đoán

Khi thấy một khoảng dừng dài sau segment cuối của burst, trước hết xác định sender còn dữ liệu chưa được ACK hay không. Nếu có, kiểm tra receiver đã nhận được segment phía sau gap để tạo Duplicate ACK/SACK chưa. Nếu không có packet phía sau, tail loss là một khả năng cần xem xét.

Tiếp theo, tìm probe được gửi trước RTO, xác định nó mang dữ liệu mới hay retransmission, rồi đọc ACK/SACK phản hồi. Nếu phản hồi cung cấp bằng chứng về gap, xem RACK hoặc cơ chế phục hồi có retransmit vùng thiếu hay không. Nếu không có phản hồi hữu ích, kiểm tra thời điểm RTO và retransmission dự phòng. So sánh capture ở hai đầu để phân biệt probe bị mất, ACK bị mất và packet chỉ đến trễ.

Tail Loss Probe cải thiện khả năng phục hồi khi packet cuối của một đợt truyền bị mất và không có dữ liệu sau nó để tạo Duplicate ACK. Nó chủ động tạo thêm phản hồi trước khi phải chờ RTO, còn RACK/SACK giúp diễn giải phản hồi và xác định vùng dữ liệu cần phục hồi. Phân biệt đúng vai trò của từng cơ chế sẽ giúp giải thích các khoảng dừng bất thường trong TCP mà không nhầm tail loss với mất gói giữa burst, reordering hay kết nối đang nhàn rỗi.
