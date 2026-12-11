# Truyền lại giả do đảo thứ tự hoặc độ trễ biến động

TCP truyền lại dữ liệu khi cho rằng một segment đã bị mất. Tuy nhiên, không phải mọi segment được đánh dấu retransmission đều thực sự bị mất. Một segment có thể chỉ đến trễ hơn các segment phía sau, hoặc ACK phản hồi có thể bị trì hoãn hay thất lạc. Khi sender retransmit trong lúc bản gốc vẫn đang trên đường đến hoặc đã được receiver nhận, sự kiện đó được gọi là **spurious retransmission** (truyền lại giả).

Truyền lại giả làm tiêu tốn băng thông và có thể khiến TCP giảm tốc độ gửi như thể mạng đang mất gói. Nếu hiện tượng xảy ra thường xuyên, thông lượng giảm và độ trễ tăng dù đường truyền không thực sự mất nhiều dữ liệu. Muốn chẩn đoán đúng, cần phân biệt mất gói thật với đảo thứ tự, biến động RTT, ACK trễ và giới hạn của điểm bắt gói.

Sau bài học, bạn có thể:

- Giải thích vì sao segment đến sai thứ tự có thể kích hoạt retransmission dù bản gốc không bị mất.
- Phân biệt spurious fast retransmit, spurious retransmission timeout (RTO) và mất gói thật.
- Mô tả ảnh hưởng của RTT biến động, ACK delay và packet reordering đến cơ chế phát hiện mất gói.
- Nhận biết DSACK, TCP timestamps/Eifel, F-RTO và RACK trong việc phát hiện hoặc giảm retransmission không cần thiết.
- Đọc capture để xác định bản gốc và bản retransmit có cùng sequence range hay không.
- Điều tra bằng Wireshark, tcpdump và số liệu TCP của hệ điều hành mà không kết luận chỉ dựa vào một nhãn phân tích.

## 1. Retransmission không đồng nghĩa với mất gói đã được xác nhận

TCP không nhìn thấy trực tiếp gói tin đang ở đâu trên mạng. Sender suy luận mất gói từ các tín hiệu như duplicate ACK, SACK, bộ định thời retransmission hết hạn hoặc tín hiệu phát hiện mất gói theo thời gian. Những tín hiệu này có thể xuất hiện cả khi dữ liệu chỉ bị trễ hoặc đảo thứ tự.

**Retransmission thật** xảy ra khi dữ liệu gốc không đến được receiver (hoặc không thể được sử dụng) và sender phải gửi lại để lấp khoảng trống trong luồng byte.

**Spurious retransmission** xảy ra khi sender retransmit nhưng dữ liệu gốc thực ra đã đến receiver hoặc vẫn đang trên đường đến. Sender đưa ra quyết định hợp lý dựa trên thông tin chưa đầy đủ, nhưng quyết định đó không cần thiết khi nhìn lại toàn bộ sự kiện.

Ví dụ, sender phát segment mang byte 1000–1999. Segment này đi qua một hàng đợi mạng lâu hơn dự kiến. Các segment tiếp theo đến receiver trước, làm receiver gửi nhiều ACK lặp cho byte 1000. Sender diễn giải các ACK đó là dấu hiệu mất gói và retransmit byte 1000–1999. Ngay sau đó, bản gốc cũng đến. Receiver loại bỏ byte trùng, nhưng băng thông đã bị dùng thêm cho lần gửi lại.

## 2. Packet reordering có thể giống mất gói

Packet reordering (đảo thứ tự gói) xảy ra khi các gói được phát theo một thứ tự nhưng đến receiver theo thứ tự khác. Nguyên nhân có thể là:

- Các gói đi qua những đường hoặc hàng đợi khác nhau.
- Load balancing phân phối các luồng hoặc gói qua các đường có độ trễ khác nhau.
- Wireless retransmission hoặc thay đổi chất lượng liên kết làm một gói bị chậm hơn gói kế tiếp.
- Tunnel, multipath hoặc thiết bị trung gian xử lý từng gói với thời gian khác nhau.
- CPU scheduling, interrupt moderation hoặc packet batching làm thay đổi thời điểm quan sát ở endpoint.

### 2.1. Ví dụ: segment đầu đến muộn

Giả sử sender gửi ba segment liên tiếp:

| Segment | Sequence range | Thứ tự gửi |
|---|---|---:|
| A | 1000–1999 | 1 |
| B | 2000–2999 | 2 |
| C | 3000–3999 | 3 |

Do đường truyền có độ trễ khác nhau, receiver nhận B và C trước A:

```text
Sender phát:       A --------> B --------> C -------->
Receiver nhận:                 B --------> C --------> A

ACK cộng dồn:                  1000       1000       4000
                              (lặp)      (lặp)      (tiến lên)
```

Receiver đã nhận B và C nhưng còn thiếu byte bắt đầu từ 1000, nên ACK cộng dồn vẫn là 1000. Những ACK lặp có thể khiến sender fast retransmit A. Nếu A đến ngay sau đó, lần retransmit là không cần thiết.

TCP không thể biết ngay rằng A chỉ bị chậm. Nó phải quyết định dựa trên số ACK, SACK, thời gian và thuật toán phát hiện mất gói. Ngưỡng phát hiện càng nhạy với mất gói thì càng có nguy cơ phản ứng nhầm khi mạng thường xuyên đảo thứ tự.

### 2.2. Vì sao duplicate ACK không phải bằng chứng tuyệt đối?

Duplicate ACK cho biết receiver vẫn đang chờ cùng một byte đầu tiên, trong khi có thêm dữ liệu phía sau đến. Điều đó phù hợp với mất segment, nhưng cũng phù hợp với đảo thứ tự. Ba duplicate ACK là ngưỡng cổ điển để kích hoạt fast retransmit trong TCP Reno; các triển khai hiện đại có thể điều chỉnh ngưỡng hoặc dùng SACK và thuật toán khác.

Nếu đường truyền thường xuyên đảo thứ tự, sender có thể retransmit trước khi bản gốc đến. Một receiver có SACK có thể báo các khối đã nhận ngoài thứ tự, giúp sender hiểu rõ hơn vùng nào đã đến, nhưng SACK không tự loại bỏ mọi trường hợp phát hiện mất gói nhầm.

## 3. Độ trễ biến động và retransmission timeout

TCP dùng retransmission timeout (RTO) để xử lý trường hợp không nhận được ACK trong thời gian dự kiến. RTO cần đủ dài để bao phủ độ trễ thực tế của đường đi, nhưng cũng cần đủ ngắn để phục hồi khi gói thực sự mất.

RTT (Round-Trip Time) là thời gian khứ hồi của dữ liệu và ACK. RTT có thể thay đổi theo tải mạng, hàng đợi, wireless retry, đường định tuyến và thời gian xử lý tại endpoint. Nếu RTT tăng đột ngột hoặc biến động mạnh, bộ định thời có thể hết hạn trong khi segment gốc hoặc ACK vẫn đang trên đường đến.

### 3.1. SRTT và RTTVAR

TCP ước lượng RTT đã làm mượt (Smoothed RTT, `SRTT`) và độ biến động RTT (`RTTVAR`). Công thức RTO cơ bản theo thuật toán chuẩn có dạng:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Trong đó `G` là độ phân giải đồng hồ/bộ định thời. TCP áp dụng các giới hạn RTO tối thiểu và tối đa theo đặc tả và triển khai. Khi timeout xảy ra, RTO thường được back off theo cấp số nhân cho những lần thử tiếp theo.

Ý nghĩa của công thức:

- `SRTT` ước lượng độ trễ khứ hồi điển hình.
- `RTTVAR` phản ánh mức dao động, giúp RTO có thêm khoảng đệm khi đường truyền không ổn định.
- Nếu RTT biến động mạnh nhưng ước lượng chưa kịp thích nghi, RTO có thể ngắn hơn độ trễ thực tế của một lần truyền.

Không nên dùng một giá trị RTT duy nhất để kết luận timeout là đúng hay sai. Cần xem chuỗi RTT, retransmission, ACK và tải ở cả hai đầu.

### 3.2. Ví dụ: ACK đến sau RTO

Giả sử sender phát segment A. Receiver nhận A và gửi ACK, nhưng ACK bị giữ trong hàng đợi trên đường về. RTO ở sender hết hạn trước khi ACK đến, nên sender retransmit A. Sau đó ACK của bản gốc mới đến.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Segment A (SEQ 1000)
    R->>S: ACK 2000 (bị trễ trên đường về)
    Note over S: RTO hết hạn trước khi ACK đến
    S->>R: Retransmit A (SEQ 1000)
    Note over R: A đã được nhận; bản retransmit là dữ liệu trùng
    R->>S: ACK 2000
```

Đây là spurious RTO. Nó khác với trường hợp segment bị mất thật: trong trường hợp mất thật, receiver chưa có dữ liệu và retransmission mới lấp được khoảng trống.

## 4. Hậu quả của retransmission giả

Retransmission giả có thể gây nhiều tác động hơn lượng băng thông dùng thêm:

1. **Tốn băng thông:** sender gửi lại byte receiver đã có hoặc sắp nhận được.
2. **Tăng tải endpoint:** cả hai phía phải xử lý thêm segment, ACK và bookkeeping.
3. **Giảm congestion window:** thuật toán congestion control có thể hiểu retransmission là mất gói và giảm `cwnd`, dù nguyên nhân thực tế là reordering hoặc ACK trễ.
4. **Thông lượng giảm:** cửa sổ gửi nhỏ hơn làm giảm lượng dữ liệu đang lưu thông trên mạng.
5. **Độ trễ tăng:** quá trình phục hồi và truyền lại có thể làm luồng byte bị chờ, đặc biệt khi dữ liệu cần thiết cho ứng dụng nằm sau một khoảng trống.

Phản ứng cụ thể phụ thuộc vào cách TCP phát hiện mất gói và thuật toán congestion control. Fast retransmit/fast recovery, RTO và các cơ chế hiện đại không nhất thiết giảm cửa sổ theo cùng một cách. Tuy nhiên, retransmission giả lặp đi lặp lại có thể khiến sender phản ứng quá thận trọng so với mức mất gói thực tế.

## 5. Phân biệt các loại sự kiện

| Sự kiện | Điều gì kích hoạt? | Bản gốc đã đến chưa? | Cách nhận biết |
|---|---|---|---|
| Retransmission do mất gói thật | Segment bị mất hoặc không đến được receiver | Chưa đến hoặc chưa thể lấp khoảng trống | Capture phía nhận không thấy bản gốc; retransmission lấp khoảng trống và ACK tiến lên |
| Spurious fast retransmit | Duplicate ACK/SACK gợi ý mất gói do dữ liệu sau đến trước | Có thể vẫn đang trên đường đến | Bản gốc đến sau bản retransmit hoặc DSACK báo dữ liệu trùng |
| Spurious RTO | Bộ định thời hết hạn trước ACK | Thường đã đến receiver hoặc ACK đang bị trễ | ACK cho dữ liệu gốc đến sau khi sender retransmit; timestamp/DSACK có thể xác nhận |
| ACK bị mất | ACK không đến sender | Dữ liệu có thể đã đến receiver | Sender retransmit; receiver phản hồi ACK hiện tại và loại byte trùng |
| Reordering không gây retransmission | Segment đến sai thứ tự nhưng không vượt ngưỡng phát hiện mất | Có | ACK/SACK cho thấy dữ liệu ngoài thứ tự, sau đó khoảng trống tự được lấp |

Một capture tại sender có thể không cho biết bản gốc đã đến receiver hay chưa. Muốn phân biệt chắc chắn hơn, hãy bắt gói ở cả hai đầu hoặc dùng tín hiệu như DSACK và TCP timestamps.

## 6. DSACK: nhận biết dữ liệu trùng đã đến

Duplicate SACK (DSACK) là phần mở rộng của SACK cho phép receiver báo rằng nó đã nhận một đoạn dữ liệu trùng lặp. DSACK có thể cho biết:

- Một segment được gửi lại đã đến receiver trong khi bản gốc cũng đã đến.
- Hai bản sao của cùng một vùng sequence number đã được nhận.
- Có thể đã xảy ra retransmission không cần thiết hoặc duplicate delivery trên đường truyền.

Ví dụ, sender retransmit byte 1000–1999. Receiver đã có byte này từ lần gửi đầu, nên khi nhận bản gửi lại, nó có thể đưa một SACK block mô tả vùng trùng lặp vào ACK DSACK. Sender nhận DSACK và có thêm bằng chứng rằng retransmission có thể là spurious.

DSACK không tự giải thích nguyên nhân. Dữ liệu trùng có thể do reordering, ACK bị mất, timeout quá ngắn hoặc một đường truyền có hành vi nhân bản gói. Cần kết hợp với thời điểm gửi, RTT, retransmission và capture hai phía.

## 7. TCP timestamps và Eifel Detection

TCP Timestamp option có thể giúp đo RTT và hỗ trợ phát hiện retransmission giả. Eifel Detection Algorithm dùng thông tin timestamp được echo trong ACK để xác định ACK đang xác nhận bản truyền gốc hay bản retransmit.

Ý tưởng ở mức khái niệm:

1. Sender gửi segment gốc với timestamp T1.
2. Do sender chưa nhận ACK, nó retransmit cùng dữ liệu với timestamp T2.
3. Receiver phản hồi ACK và echo timestamp của segment mà nó nhận theo quy tắc timestamp.
4. Nếu ACK sau đó cho thấy dữ liệu đã được nhận từ bản gốc T1, sender có thể nhận diện rằng retransmission T2 là không cần thiết.

Eifel có thể giúp phát hiện spurious retransmission và hạn chế phản ứng congestion control không phù hợp. Việc sử dụng cần hỗ trợ TCP timestamps và phụ thuộc triển khai. Timestamp không phải đồng hồ đồng bộ giữa hai máy; giá trị được dùng để đối chiếu trong kết nối.

## 8. F-RTO: phát hiện timeout giả

Forward RTO-Recovery (F-RTO) là thuật toán giúp sender phát hiện một số trường hợp retransmission timeout (RTO) là spurious. Sau khi RTO xảy ra và sender đã retransmit, F-RTO quan sát các ACK tiếp theo để xem chúng có xác nhận dữ liệu mới mà trước đó chưa cần retransmit hay không.

Nếu các ACK cho thấy dữ liệu mới đã đến receiver, điều đó gợi ý segment trước đó có thể không bị mất; timeout có thể do ACK bị trễ. Sender có thể tránh tiếp tục retransmit dữ liệu không cần thiết và hạn chế giảm congestion window quá mức theo cách phục hồi timeout thông thường.

F-RTO không thể xác định mọi trường hợp timeout giả và không loại bỏ nhu cầu retransmission khi mất gói thật. Nó là một cơ chế phát hiện/phục hồi bổ sung, phụ thuộc hỗ trợ trong TCP stack.

## 9. RACK và TLP giảm phụ thuộc vào duplicate ACK

RACK (Recent ACKnowledgment) là phương pháp phát hiện mất gói dựa trên thời gian. Thay vì chỉ đếm duplicate ACK, sender so sánh thời điểm truyền các segment với thời điểm nhận ACK cho những dữ liệu được gửi sau. Nếu một segment cũ chưa được xác nhận trong khi dữ liệu mới hơn đã được xác nhận và vượt qua khoảng thời gian cho phép reordering, sender có thể đánh dấu segment cũ là mất.

RACK có thể xử lý tốt hơn những tình huống mất gói ở cuối một burst, nơi không có đủ segment phía sau để tạo ba duplicate ACK. Cơ chế này sử dụng một reordering window để tránh kết luận mất gói quá sớm khi có đảo thứ tự.

Tail Loss Probe (TLP) thường được kết hợp với RACK. Nếu sender đã gửi dữ liệu nhưng chưa nhận ACK ở cuối luồng, TLP có thể gửi một probe để khơi gợi ACK và giúp phát hiện mất gói sớm hơn RTO dài. Probe có thể là retransmission hoặc dữ liệu mới tùy trạng thái và triển khai.

RACK/TLP giúp phục hồi nhanh và thích nghi hơn với nhiều mẫu mất gói, nhưng không biến mạng thành không mất gói. Reordering lớn hơn khoảng cho phép hoặc RTT biến động vẫn có thể khiến một segment bị coi là mất trước khi bản gốc đến.

## 10. Quan sát retransmission giả trong Wireshark

Các display filter hữu ích:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.options.timestamp
tcp.options.sack
```

Tên một số trường có thể khác theo phiên bản Wireshark. Nếu filter không được nhận diện, chọn gói trong Packet List rồi mở TCP Analysis hoặc TCP Options để xem các trường tương ứng.

Khi kiểm tra một retransmission:

1. Xác định TCP stream và chiều truyền.
2. Ghi lại `SEQ`, payload length, thời gian và flags của bản gửi đầu.
3. Tìm segment có cùng sequence range được gửi lại.
4. Xem bản gốc có xuất hiện ở capture phía nhận trước retransmission hay không.
5. Kiểm tra duplicate ACK, SACK block, DSACK và ACK tiến lên lúc nào.
6. Đo khoảng thời gian giữa lần gửi đầu, retransmission và ACK.
7. Xem có reordering hoặc RTT spike ngay trước sự kiện không.

Wireshark có thể đánh dấu một segment là spurious retransmission khi capture chứa bằng chứng cho thấy dữ liệu gốc đã đến. Nếu capture thiếu gói, bắt đầu giữa phiên hoặc chịu ảnh hưởng của GRO/LRO/TSO, nhãn phân tích có thể không đầy đủ. Không nên kết luận chỉ dựa vào màu hoặc nhãn trong Packet List.

## 11. Bắt gói bằng tcpdump và xem số liệu hệ điều hành

Trên Linux, có thể lưu capture của một kết nối để phân tích:

```bash
# Lưu toàn bộ TCP traffic của máy đích và cổng ví dụ 443
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 443' -s 0 -w spurious-retransmit.pcap

# Xem nhanh sequence, ACK, timestamp và TCP options
sudo tcpdump -nn -S -vvv 'host 198.51.100.20 and tcp port 443'
```

Một số thống kê TCP trên Linux có thể giúp xác định retransmission ở mức hệ thống:

```bash
nstat -az | grep -E 'TcpRetransSegs|TcpExtTCPTimeouts|TcpExtTCPSackRecovery'
```

Các bộ đếm là số liệu tổng hợp theo namespace/kernel và có thể bao gồm nhiều kết nối. Chúng không tự xác định một retransmission cụ thể là spurious. Hãy so sánh chênh lệch bộ đếm trong cùng khoảng thời gian với capture và số liệu ứng dụng.

Trên Windows, có thể xem thống kê TCP tổng quan:

```powershell
netstat -s -p tcp
```

Để phân tích sequence, ACK, timestamps, SACK và thời điểm từng segment, dùng Wireshark hoặc công cụ bắt gói tương đương. Số liệu tổng hợp của hệ điều hành không thay thế capture theo kết nối.

## 12. Ví dụ điều tra một retransmission giả

Một dịch vụ truyền tệp qua VPN có thông lượng thấp. Wireshark ở máy client hiển thị nhiều fast retransmission. Nhóm vận hành ban đầu nghi ngờ mất gói nghiêm trọng.

Điều tra kỹ hơn:

1. Capture phía server cho thấy segment gốc đã được phát.
2. Capture phía client cho thấy một số segment sau đến trước segment có sequence number thấp hơn.
3. Client gửi duplicate ACK và SACK cho các khối đã nhận ngoài thứ tự.
4. Server phát retransmission trước khi segment gốc đến client.
5. Segment gốc đến sau và receiver loại bỏ byte trùng; ACK/DSACK xác nhận vùng dữ liệu đã được nhận.

Kết quả cho thấy ít nhất một phần retransmission là do reordering, không phải mất gói thật. Bước tiếp theo là kiểm tra multipath, load balancing, tunnel, wireless retry hoặc hàng đợi thiết bị. Cũng cần xem congestion control có giảm cửa sổ sau các sự kiện đó hay không.

Không nên chỉ tăng ngưỡng duplicate ACK hoặc kéo dài RTO để che triệu chứng. Điều chỉnh có thể làm phát hiện mất gói thật chậm hơn. Hãy xác định nguồn gây reordering và đánh giá thuật toán TCP hiện tại trước khi thay đổi tham số.

## 13. Quy trình khoanh vùng

Khi thấy retransmission tăng nhưng chưa rõ có mất gói thật hay không:

1. **Xác nhận phạm vi:** chọn đúng TCP stream, chiều truyền và khoảng thời gian.
2. **Tìm bản gốc và bản gửi lại:** so sánh sequence range và payload.
3. **Kiểm tra thứ tự đến:** tìm segment phía sau đến trước, duplicate ACK và SACK.
4. **Kiểm tra thời gian:** so sánh RTT/SRTT, thời điểm ACK, RTO và thời gian giữa hai lần gửi.
5. **Tìm bằng chứng trùng:** xem DSACK hoặc dấu hiệu Eifel/timestamp nếu stack hỗ trợ.
6. **So sánh hai đầu:** xác định bản gốc có đến receiver trước retransmission hay chỉ capture ở sender bị thiếu gói.
7. **Đánh giá tác động:** kiểm tra `cwnd`, throughput, RTO backoff và độ trễ ứng dụng.
8. **Xác định nguyên nhân mạng:** kiểm tra reordering, multipath, wireless retry, queueing, tunnel và load balancer.
9. **Xác minh sau thay đổi:** đo retransmission thật/giả, RTT, thông lượng và lỗi ứng dụng dưới cùng điều kiện tải.

| Dấu hiệu | Giả thuyết | Bằng chứng cần tìm |
|---|---|---|
| Duplicate ACK tăng, bản gốc xuất hiện sau retransmission | Reordering gây fast retransmit giả | Capture ở receiver, SACK/DSACK và thứ tự thời gian |
| Retransmission xảy ra ngay sau RTT spike | RTO quá ngắn so với độ trễ thực tế tại thời điểm đó | RTT trace, ACK đến muộn, timestamp hoặc DSACK |
| DSACK báo vùng dữ liệu trùng | Receiver đã nhận nhiều bản của cùng sequence range | ACK DSACK và capture hai phía |
| Chỉ capture tại sender thấy retransmission, receiver không có bản gốc trước đó | Có thể là mất gói thật | Capture receiver và ACK/SACK sau retransmission |
| Retransmission tăng khi dùng multipath hoặc VPN | Reordering hoặc biến động hàng đợi trên đường truyền | So sánh từng đường, tunnel và điểm bắt gói |

## 14. Biện pháp giảm retransmission giả

Các biện pháp nên bắt đầu từ nguyên nhân:

- **Giảm reordering trên mạng:** xem lại load balancing theo gói, multipath, đường hầm và hàng đợi có độ trễ khác nhau. Khi có thể, giữ thứ tự gói trong cùng một luồng.
- **Đảm bảo RTT được đo đúng:** kiểm tra queueing delay, wireless retry và các đợt tải làm RTT tăng đột ngột.
- **Dùng TCP stack hiện đại:** các thuật toán như RACK/TLP, DSACK và cơ chế phát hiện spurious recovery có thể cải thiện khả năng phân biệt mất gói và reordering.
- **Không chỉnh RTO tùy tiện:** RTO quá ngắn gây retransmission giả; RTO quá dài làm phục hồi mất gói thật chậm.
- **Đánh giá congestion control:** kiểm tra phản ứng của `cwnd` sau retransmission và chọn thuật toán phù hợp với môi trường, theo chính sách vận hành.
- **Cải thiện quan sát:** capture ở hai đầu, đồng bộ mốc thời gian đủ tốt và đối chiếu với bộ đếm TCP của hệ điều hành.

Không có một ngưỡng reordering hay RTO tối ưu cho mọi mạng. Điều chỉnh cần dựa trên phân phối RTT, mức reordering, loại đường truyền và mục tiêu độ trễ/thông lượng.

## 15. Những nhầm lẫn thường gặp

- **“Wireshark ghi retransmission nghĩa là gói trước đã mất.”** Bản gốc có thể chỉ đến trễ hoặc ACK bị trễ/mất.
- **“Ba duplicate ACK luôn chứng minh packet loss.”** Reordering cũng có thể tạo duplicate ACK và kích hoạt fast retransmit.
- **“RTO hết hạn nghĩa là receiver chưa nhận dữ liệu.”** Receiver có thể đã nhận segment nhưng ACK chưa về kịp.
- **“DSACK sửa lỗi truyền lại.”** DSACK cung cấp bằng chứng về dữ liệu trùng; nó không tự sửa nguyên nhân reordering hoặc ACK delay.
- **“Tăng RTO luôn tốt.”** RTO quá dài làm phục hồi mất gói thật chậm và kéo dài thời gian chờ.
- **“Tắt retransmission sẽ tránh gửi trùng.”** Retransmission là cơ chế cần thiết để TCP cung cấp luồng byte tin cậy; tắt nó sẽ phá vỡ độ tin cậy.
- **“Bộ đếm retransmission của máy là số gói mất chính xác.”** Bộ đếm thường tổng hợp nhiều loại sự kiện và không phân biệt đầy đủ spurious với loss thật.

## 16. Ghi nhớ

Spurious retransmission xảy ra khi TCP gửi lại dữ liệu dù bản gốc đã đến hoặc chỉ đang bị trễ. Packet reordering có thể tạo duplicate ACK và kích hoạt fast retransmit; RTT biến động hoặc ACK bị trễ có thể làm RTO hết hạn quá sớm. Các lần gửi lại này tốn băng thông và có thể khiến congestion control giảm tốc độ không cần thiết.

DSACK, TCP timestamps/Eifel và F-RTO giúp nhận diện một số trường hợp retransmission giả; RACK/TLP cải thiện phát hiện mất gói dựa trên thời gian và probe. Khi điều tra, hãy so sánh sequence range, thời điểm gửi/nhận, ACK/SACK và capture ở cả hai đầu. Chỉ sau khi phân biệt reordering, ACK delay và mất gói thật mới nên thay đổi cấu hình hoặc thuật toán TCP.
