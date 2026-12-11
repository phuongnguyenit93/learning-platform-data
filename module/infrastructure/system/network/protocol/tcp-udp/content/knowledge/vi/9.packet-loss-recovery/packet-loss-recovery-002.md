# Truyền lại khi hết thời gian chờ

TCP cung cấp luồng byte tin cậy bằng cách theo dõi dữ liệu đã gửi và chờ xác nhận từ đầu bên kia. Nếu dữ liệu chưa được xác nhận trong khoảng thời gian dự kiến, TCP có thể kết luận rằng segment hoặc ACK đã bị mất và **truyền lại** dữ liệu. Cơ chế này được điều khiển bởi **Retransmission Timeout (RTO)**.

RTO giúp TCP tiếp tục hoạt động khi packet mất mà không cần ứng dụng tự gửi lại từng byte. Tuy nhiên, timeout quá ngắn có thể gây retransmission không cần thiết khi mạng chỉ đang chậm; timeout quá dài làm tăng thời gian phục hồi khi packet thực sự bị mất. TCP vì vậy ước lượng thời gian khứ hồi (RTT), điều chỉnh RTO theo lịch sử đo được và tăng thời gian chờ theo cấp số nhân sau mỗi lần timeout liên tiếp.

## 1. Vì sao TCP cần retransmission timeout?

Khi sender gửi dữ liệu, TCP lưu thông tin về các byte chưa được xác nhận. Receiver dùng ACK để cho biết byte tiếp theo mà nó mong đợi. Nếu ACK tiến lên, sender biết một dải byte đã được nhận liên tục và có thể giải phóng dữ liệu tương ứng khỏi hàng đợi gửi.

Packet có thể mất ở nhiều vị trí:

- Segment dữ liệu bị mất trên đường từ sender đến receiver.
- ACK phản hồi bị mất trên đường về sender.
- Router hoặc firewall loại bỏ packet do tắc nghẽn, lỗi hoặc chính sách lọc.
- Đường truyền bị gián đoạn tạm thời hoặc thiết bị mạng quá tải.

Sender không thể biết trực tiếp packet đã mất hay chỉ đang đi chậm. TCP dùng timer để giới hạn thời gian chờ ACK. Khi timer hết hạn mà dữ liệu cũ nhất chưa được xác nhận, TCP truyền lại dữ liệu đó.

```mermaid
sequenceDiagram
    participant A as TCP sender
    participant B as TCP receiver
    A->>B: Segment Seq=1001, Len=500
    Note over A: Chờ ACK; RTO timer chạy
    B-xA: ACK=1501 bị mất
    Note over A: RTO hết hạn
    A->>B: Retransmission Seq=1001, Len=500
    B->>A: ACK=1501
    Note over A: Dữ liệu được xác nhận
```

Trong ví dụ, receiver đã nhận segment đầu tiên và gửi ACK, nhưng ACK bị mất. Sender không biết điều đó nên truyền lại cùng dải byte. Receiver nhận ra các byte này đã có, không giao trùng dữ liệu cho ứng dụng và gửi ACK hiện tại một lần nữa.

## 2. RTO theo dõi dữ liệu chưa được xác nhận như thế nào?

TCP thường quản lý retransmission timer cho dữ liệu đang chờ xác nhận. Về khái niệm:

1. Khi có dữ liệu mới cần truyền và chưa có retransmission timer phù hợp đang chạy, TCP khởi động timer.
2. Khi ACK xác nhận tiến lên, TCP cập nhật trạng thái dữ liệu chưa được xác nhận. Nếu vẫn còn dữ liệu đang chờ, timer tiếp tục theo dõi dữ liệu cũ nhất; nếu không còn dữ liệu outstanding, timer được dừng.
3. Nếu RTO hết hạn trong khi vẫn còn dữ liệu chưa được xác nhận, TCP truyền lại segment chứa dữ liệu cũ nhất chưa được ACK.
4. TCP tăng RTO cho lần thử tiếp theo theo cơ chế exponential backoff và tiếp tục chờ.

Không nên hình dung TCP nhất thiết khởi động một timer độc lập cho từng packet đang bay trên mạng. Mô hình retransmission timer truyền thống theo dõi dữ liệu cũ nhất chưa được xác nhận; cách triển khai chi tiết có thể khác nhau giữa các ngăn xếp TCP.

ACK thường là cumulative. Ví dụ sender đã gửi các byte từ `1001` đến `2500`; nếu nhận `ACK=1801`, sender biết receiver đã nhận liên tục đến byte `1800`. Các byte bắt đầu từ `1801` trở đi vẫn cần được theo dõi. Nếu ACK không tiến lên, sender chưa thể coi phần dữ liệu mới là đã được xác nhận.

## 3. Đo RTT và ước lượng thời gian chờ

**Round-Trip Time (RTT)** là thời gian từ lúc một packet được gửi đến khi nhận được phản hồi tương ứng. RTT thay đổi theo độ trễ đường truyền, hàng đợi router, tải mạng và đường đi thực tế.

TCP không nên dùng một RTT đo duy nhất làm timeout cố định. Nó duy trì các ước lượng được làm mượt:

- **SRTT (Smoothed RTT):** ước lượng RTT trung bình đã làm mượt.
- **RTTVAR (RTT Variation):** ước lượng độ biến thiên của RTT.
- **RTO:** thời gian chờ retransmission được tính từ SRTT và RTTVAR.

Theo thuật toán được mô tả trong RFC 6298, sau khi có mẫu RTT đầu tiên (R), có thể khởi tạo:

\[
SRTT = R
\]

\[
RTTVAR = R/2
\]

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Trong đó (G) là độ phân giải của đồng hồ dùng cho timer. Với các mẫu RTT tiếp theo (R'), các giá trị được cập nhật theo hệ số làm mượt:

\[
RTTVAR = (1-\beta)RTTVAR + \beta |SRTT-R'|
\]

\[
SRTT = (1-\alpha)SRTT + \alpha R'
\]

Sau đó tính lại:

\[
RTO = SRTT + \max(G, 4 \times RTTVAR)
\]

Giá trị thường dùng trong thuật toán RFC là \(\alpha=1/8\) và \(\beta=1/4\). Khi cập nhật RTTVAR, phải dùng SRTT cũ trước khi cập nhật SRTT. Đây là bộ ước lượng giúp RTO tăng khi RTT biến động và giảm dần khi mạng ổn định.

RFC 6298 khuyến nghị RTO ban đầu là 1 giây và đặt ngưỡng tối thiểu 1 giây cho thuật toán chuẩn được mô tả trong RFC. Các hệ điều hành và phiên bản có thể dùng thuật toán hoặc giới hạn thực tế khác; khi chẩn đoán một máy cụ thể, hãy quan sát timer và packet capture thay vì giả định mọi hệ thống có cùng giá trị.

### Ví dụ tính RTO

Giả sử hệ thống đã có các ước lượng:

- `SRTT = 100 ms`
- `RTTVAR = 20 ms`
- `G = 1 ms`

Khi đó:

\[
RTO = 100 + \max(1,4\times20)=180\text{ ms}
\]

Đây là ví dụ minh họa phép tính từ các giá trị đã có. Một ngăn xếp tuân theo ngưỡng RTO tối thiểu có thể áp dụng mức sàn cao hơn kết quả tính toán.

## 4. Khi RTO hết hạn, TCP làm gì?

Khi timer hết hạn, sender coi dữ liệu cũ nhất chưa được xác nhận là cần truyền lại. TCP gửi lại segment tương ứng và áp dụng backoff cho RTO tiếp theo.

```mermaid
flowchart TD
    A[Sender có dữ liệu chưa được ACK] --> B[Theo dõi retransmission timer]
    B --> C{ACK tiến lên trước khi timeout?}
    C -->|Có| D[Cập nhật dữ liệu outstanding và RTT nếu đo hợp lệ]
    D --> E{Còn dữ liệu chưa ACK?}
    E -->|Có| B
    E -->|Không| F[Dừng retransmission timer]
    C -->|Không| G[RTO hết hạn]
    G --> H[Truyền lại dữ liệu cũ nhất chưa được xác nhận]
    H --> I[Tăng RTO theo exponential backoff]
    I --> B
```

Ví dụ sender gửi segment `Seq=1001, Len=500`. Nếu không nhận được ACK `1501` trước RTO, nó truyền lại cùng dải byte `1001–1500`. Nếu vẫn không có ACK, lần timeout tiếp theo thường chờ lâu hơn trước khi truyền lại lần nữa.

TCP không tạo thêm byte mới khi retransmit. Nó gửi lại cùng dữ liệu thuộc cùng sequence space. Receiver dùng sequence number để nhận diện byte trùng và chỉ giao luồng byte đúng thứ tự cho ứng dụng một lần.

## 5. Exponential backoff: tăng thời gian chờ sau timeout

Nếu mạng đang tắc nghẽn hoặc đường truyền bị gián đoạn, việc gửi lại liên tục với cùng một RTO ngắn có thể làm tình hình xấu hơn. TCP vì vậy tăng thời gian chờ theo cấp số nhân sau mỗi lần retransmission do timeout.

Mô hình đơn giản:

\[
RTO_{n+1}=2\times RTO_n
\]

Ví dụ với RTO ban đầu là 1 giây:

| Lần chờ | RTO minh họa |
| ---: | ---: |
| Trước timeout đầu | 1 giây |
| Sau timeout thứ nhất | 2 giây |
| Sau timeout thứ hai | 4 giây |
| Sau timeout thứ ba | 8 giây |
| Sau timeout thứ tư | 16 giây |

Đây là ví dụ về backoff, không phải lịch cố định cho mọi hệ điều hành. RTO thực tế còn chịu giới hạn tối đa, giới hạn retry và chính sách của ngăn xếp TCP. Khi ACK hợp lệ trở lại, TCP cập nhật trạng thái và các mẫu RTT mới có thể giúp tính RTO cho dữ liệu tiếp theo.

## 6. Karn's algorithm và mẫu RTT không rõ ràng

Một vấn đề phát sinh khi segment được truyền lại: nếu sau đó nhận ACK, sender không biết ACK đó xác nhận bản gửi đầu tiên hay bản retransmission. Do đó, không thể tính chính xác RTT từ thời điểm gửi nào.

**Karn's algorithm** giải quyết sự mơ hồ này bằng cách không lấy mẫu RTT từ segment đã được truyền lại, trừ khi có cơ chế khác giúp xác định chính xác bản gửi được ACK. TCP timestamps có thể hỗ trợ đo RTT chính xác hơn trong các trường hợp phù hợp.

Ví dụ:

1. Sender gửi segment lúc `t=0`.
2. Không nhận ACK, nên retransmit lúc `t=1`.
3. ACK đến lúc `t=1.2`.

ACK có thể là phản hồi của bản gửi lúc `t=0` bị chậm, hoặc của bản gửi lại lúc `t=1`. Không thể biết chắc RTT là `1.2` giây hay `0.2` giây. Nếu lấy mẫu không đúng, SRTT và RTO sẽ bị sai lệch. Karn's algorithm tránh dùng mẫu mơ hồ này và áp dụng backoff cho RTO.

## 7. Timeout retransmission khác fast retransmit

TCP có thể phát hiện mất dữ liệu trước khi RTO hết hạn. Cần phân biệt hai cơ chế:

| Cơ chế | Tín hiệu kích hoạt | Thời điểm thường gặp | Hành động |
| --- | --- | --- | --- |
| RTO retransmission | Không nhận được ACK tiến lên trong thời gian RTO | Khi timer hết hạn | Truyền lại dữ liệu cũ nhất chưa được xác nhận; áp dụng backoff |
| Fast retransmit | Nhận đủ duplicate ACK cho cùng một điểm thiếu; thuật toán thường dùng ngưỡng ba duplicate ACK | Có thể trước RTO | Truyền lại segment bị nghi mất mà không chờ timeout |

Fast retransmit giúp phục hồi nhanh khi sender vẫn nhận được ACK lặp từ các segment đến sau. Nếu toàn bộ đường truyền im lặng hoặc ACK không quay về, sender có thể không nhận đủ duplicate ACK và phải chờ RTO.

Sau khi phát hiện mất packet, congestion control cũng điều chỉnh tốc độ gửi. Mất dữ liệu được phát hiện bằng RTO thường là tín hiệu nghiêm trọng hơn so với duplicate ACK đơn thuần; TCP thường giảm congestion window mạnh và quay lại giai đoạn gửi thận trọng. Chi tiết phụ thuộc thuật toán congestion control đang sử dụng.

## 8. Mất ACK và retransmission không nhất thiết làm ứng dụng nhận dữ liệu trùng

Giả sử receiver nhận segment ban đầu đầy đủ, nhưng ACK bị mất. Sender retransmit cùng sequence range. Receiver thấy các byte này đã nằm trong luồng nhận và không giao chúng lần thứ hai cho ứng dụng. Receiver chỉ gửi ACK hiện tại để báo byte tiếp theo cần nhận.

Đây là lý do retransmission ở tầng TCP không đồng nghĩa ứng dụng nhận dữ liệu trùng. Tuy nhiên, nếu kết nối bị reset và ứng dụng tự gửi lại toàn bộ request trên một kết nối mới, tầng ứng dụng có thể xử lý request hai lần nếu không có cơ chế chống lặp. Các giao dịch quan trọng nên dùng request ID, idempotency key hoặc cơ chế xác nhận nghiệp vụ phù hợp.

## 9. Phân tích timeout retransmission bằng Wireshark

Khi mở capture, chọn đúng TCP stream và theo dõi sequence number, ACK cùng khoảng thời gian giữa các packet.

Display filter hữu ích:

```text
# Các retransmission Wireshark nhận diện
tcp.analysis.retransmission

# Fast retransmission
tcp.analysis.fast_retransmission

# Duplicate ACK
tcp.analysis.duplicate_ack

# Một TCP stream cụ thể
tcp.stream eq 0
```

Trong packet details, chú ý:

- Hai packet có cùng sequence range và payload length có thể là bản truyền lại.
- Khoảng trống thời gian trước packet lặp có thể cho thấy sender đã chờ timeout.
- ACK có tiến lên sau retransmission không?
- Receiver có gửi duplicate ACK trước khi retransmission xảy ra không?
- Có SACK block nào cho thấy receiver đã nhận các đoạn phía sau khoảng byte bị thiếu không?
- Sau timeout, có thay đổi về nhịp gửi hoặc kích thước cửa sổ quan sát được không?

Wireshark có thể gắn nhãn `TCP Retransmission`, `TCP Fast Retransmission`, `TCP Spurious Retransmission` hoặc các cảnh báo phân tích khác. Đây là phân tích dựa trên packet capture mà công cụ nhìn thấy; nếu capture thiếu chiều hoặc bắt đầu giữa phiên, nhãn có thể không phản ánh đầy đủ sự kiện trên mạng.

## 10. Bắt packet và kiểm tra trạng thái bằng công cụ hệ thống

Trên Linux, dùng tcpdump để ghi lưu lượng của một luồng hoặc cổng cụ thể:

```bash
# Bắt TCP đến hoặc đi qua cổng 443
sudo tcpdump -nn -i any 'tcp port 443' -w tcp-443.pcap

# Xem kết nối TCP và timer nếu kernel cung cấp
ss -tino
```

Mở file `tcp-443.pcap` trong Wireshark và lọc retransmission. Khi so sánh với `ss`, hãy đối chiếu đúng địa chỉ/cổng local và remote, vì một máy có thể có nhiều kết nối đến cùng dịch vụ.

Trên Windows, có thể dùng Wireshark để capture trực tiếp hoặc `netstat -ano` để xem endpoint và PID. Công cụ capture nên được chạy ở cả hai đầu nếu cần xác định packet mất trước khi đến receiver hay ACK mất trên đường về.

## 11. Các nguyên nhân thường gặp và hướng kiểm tra

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Retransmission sau khoảng chờ dài | Segment hoặc ACK bị mất; đường truyền bị gián đoạn | Capture hai đầu, route, interface error, firewall và trạng thái link |
| Nhiều retransmission liên tiếp với thời gian chờ tăng dần | Mạng mất packet kéo dài hoặc peer không phản hồi | RTO/backoff, RTT, trạng thái máy đích và congestion |
| Sender retransmit nhưng receiver đã nhận dữ liệu | ACK chiều về bị mất hoặc capture không thấy ACK | Capture ở receiver, kiểm tra đường về và ACL |
| Có duplicate ACK trước khi retransmit | Có thể là mất segment hoặc dữ liệu đến sai thứ tự | Sequence range, SACK và fast retransmit |
| Wireshark báo spurious retransmission | ACK đến trễ, packet bị reorder hoặc capture thiếu packet | So sánh timestamp, capture hai đầu và ACK thực tế |
| Ứng dụng timeout trước khi TCP hết RTO | Timeout tầng ứng dụng ngắn hơn thời gian phục hồi TCP | So sánh deadline ứng dụng với thời điểm retransmission và socket error |

Quy trình chẩn đoán:

1. Xác định luồng bằng cặp IP/cổng và `tcp.stream`.
2. Tìm segment đầu tiên có sequence range chưa được ACK.
3. Xác định có duplicate ACK/SACK trước timeout hay không.
4. Đo khoảng thời gian từ lần gửi đến lần retransmission; đối chiếu với RTO quan sát được.
5. Kiểm tra ACK có đến receiver hoặc sender ở điểm capture còn lại không.
6. Xem các lần timeout sau có backoff và congestion response hay không.
7. Đối chiếu với log ứng dụng để biết ứng dụng timeout, retry hoặc đóng socket vào thời điểm nào.

## 12. Những điểm cần nhớ

- TCP retransmit dữ liệu khi chưa nhận được ACK phù hợp trước khi RTO hết hạn.
- RTO được tính từ SRTT và RTTVAR, phản ánh RTT cùng độ biến thiên của đường truyền.
- Sau timeout, TCP truyền lại dữ liệu cũ nhất chưa được xác nhận và thường tăng RTO theo exponential backoff.
- Karn's algorithm tránh lấy mẫu RTT mơ hồ từ segment đã retransmit.
- Fast retransmit dựa trên duplicate ACK và có thể phục hồi trước RTO; timeout retransmission dùng khi ACK không đến kịp.
- Mất ACK có thể khiến sender gửi lại dữ liệu receiver đã nhận; TCP loại bỏ byte trùng trước khi giao cho ứng dụng.
- RTO retransmission ảnh hưởng congestion control và thường khiến TCP giảm tốc độ gửi.
- Khi chẩn đoán, kết hợp sequence/ACK, RTT, khoảng cách retransmission, duplicate ACK, SACK, capture hai đầu và log ứng dụng.
