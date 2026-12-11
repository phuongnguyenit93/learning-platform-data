# BBR và cách tiếp cận dựa trên mô hình đường truyền

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vì sao BBR dùng ước lượng băng thông nút thắt và RTT tối thiểu để điều khiển tốc độ gửi.
- Tính Bandwidth-Delay Product (BDP) từ băng thông và độ trễ.
- Phân biệt pacing rate với congestion window và hiểu vai trò của từng đại lượng.
- Mô tả các pha chính trong chu trình điều khiển của BBR.
- So sánh cách tiếp cận dựa trên mô hình của BBR với thuật toán điều khiển tắc nghẽn dựa nhiều vào mất gói.
- Đọc các dấu hiệu liên quan đến BBR bằng công cụ Linux, Wireshark và phép đo throughput/RTT.

## 1. Bài toán điều khiển tắc nghẽn

TCP cần quyết định có thể đưa bao nhiêu dữ liệu vào mạng mà không làm đường truyền quá tải. Nếu gửi quá ít, băng thông sẵn có bị lãng phí. Nếu gửi quá nhiều, dữ liệu có thể xếp hàng tại router hoặc switch, làm RTT tăng; khi hàng đợi đầy, packet bị loại bỏ và TCP phải truyền lại.

Các thuật toán truyền thống như Reno và CUBIC chủ yếu điều chỉnh congestion window dựa trên phản hồi về ACK và mất gói. Chúng thường tăng lượng dữ liệu đang bay khi truyền thành công và giảm tốc khi phát hiện dấu hiệu tắc nghẽn. Cách này hoạt động tốt trên nhiều mạng, nhưng mất gói không phải lúc nào cũng phản ánh chính xác dung lượng đường truyền: packet có thể mất vì lỗi vô tuyến, policer hoặc sự cố khác; ngược lại, hàng đợi có thể tăng đáng kể trước khi packet bị loại bỏ.

**BBR (Bottleneck Bandwidth and Round-trip time)** tiếp cận vấn đề bằng cách xây dựng mô hình của đường truyền. Thay vì chỉ xem mất gói là tín hiệu chính để giảm tốc, BBR ước lượng tốc độ dữ liệu thực sự được giao tới đầu nhận và RTT tối thiểu của đường đi. Từ hai ước lượng này, thuật toán tính lượng dữ liệu cần có trên đường truyền để sử dụng hiệu quả nút thắt.

BBR vẫn là thuật toán điều khiển tắc nghẽn cho TCP. Nó vẫn dùng ACK, sequence number, retransmission và các cơ chế TCP khác; điểm khác biệt nằm ở cách ước lượng khả năng của đường truyền và điều khiển tốc độ gửi.

## 2. Hai đại lượng trong mô hình BBR

BBR xây dựng mô hình dựa trên hai ước lượng quan trọng:

- **Bottleneck Bandwidth (`BtlBw`):** tốc độ dữ liệu cao nhất mà luồng có thể giao thành công qua nút thắt trong khoảng quan sát gần đây. Đây là ước lượng từ dữ liệu đã được xác nhận/giao tới đầu nhận, không đơn giản là tốc độ danh nghĩa ghi trên card mạng.
- **Round-trip propagation time (`RTprop`):** ước lượng RTT tối thiểu quan sát được trong một cửa sổ thời gian. Giá trị này gần với độ trễ nền của đường đi khi hàng đợi không đáng kể, nhưng vẫn có thể bao gồm thời gian xử lý cố định ở các endpoint và thiết bị trung gian.

`BtlBw` có thể thay đổi khi lưu lượng khác xuất hiện, tuyến đường thay đổi hoặc nhà mạng điều chỉnh tài nguyên. `RTprop` cũng có thể thay đổi khi tuyến đường thay đổi. BBR liên tục cập nhật mô hình thay vì giả định đường truyền có một tốc độ cố định.

### Đo tốc độ giao dữ liệu

TCP sender có thể ước lượng delivery rate bằng cách so sánh lượng byte được ACK trong một khoảng thời gian với thời gian tương ứng. Nhiều mẫu được thu thập khi ACK quay về. Thuật toán giữ các mẫu phù hợp để ước lượng tốc độ nút thắt.

Phép đo cần được diễn giải cẩn thận:

- Nếu ứng dụng không có dữ liệu để gửi, tốc độ quan sát được có thể thấp hơn khả năng thật của đường truyền. Đây là trạng thái *application-limited*.
- ACK có thể đến thành cụm (ACK compression), khiến một mẫu ngắn trông nhanh hơn tốc độ giao dữ liệu thực tế.
- Cross traffic và thay đổi hàng đợi làm delivery rate biến động theo thời gian.

Do đó, BBR dùng nhiều mẫu và cơ chế lọc/ước lượng của từng phiên bản để theo dõi khả năng đường truyền, thay vì lấy một packet hoặc một ACK riêng lẻ làm kết luận.

## 3. Bandwidth-Delay Product (BDP)

**BDP (Bandwidth-Delay Product)** là lượng dữ liệu cần có trên đường truyền để duy trì tốc độ bằng băng thông nút thắt trong khoảng thời gian RTT nền.

`BDP = BtlBw × RTprop`

Đơn vị phải nhất quán. Nếu băng thông tính bằng bit/giây và RTT tính bằng giây, kết quả là bit; chia 8 để đổi sang byte.

Ví dụ, giả sử:

- `BtlBw = 80 Mbit/s`
- `RTprop = 25 ms = 0,025 s`

Khi đó:

`BDP = 80.000.000 × 0,025 = 2.000.000 bit`

`2.000.000 / 8 = 250.000 byte ≈ 250 kB`

Đường truyền trong ví dụ cần khoảng 250 kB dữ liệu đang bay để sử dụng nút thắt ở mức 80 Mbit/s trong điều kiện RTT nền. Nếu lượng dữ liệu đang bay thấp hơn nhiều, nút thắt có thể không được cấp đủ dữ liệu. Nếu lượng dữ liệu cao hơn nhiều, phần dư có thể tạo hàng đợi và làm RTT tăng.

~~~mermaid
flowchart LR
    A[BtlBw: tốc độ nút thắt] --> C[BDP = BtlBw × RTprop]
    B[RTprop: RTT nền] --> C
    C --> D[Lượng dữ liệu cần đang bay để lấp đầy đường truyền]
~~~

BDP không phải dung lượng buffer của router và cũng không phải tổng kích thước dữ liệu của một kết nối. Đây là ước lượng lượng dữ liệu cần có trên đường đi để đạt tốc độ nút thắt trong một RTT nền.

## 4. BBR điều khiển pacing rate và congestion window

BBR điều khiển ít nhất hai khía cạnh liên quan nhưng khác nhau:

- **Pacing rate:** tốc độ mà sender đưa packet ra mạng theo thời gian. Pacing giúp dàn đều việc gửi, tránh phát thành một burst lớn chỉ vì nhiều byte đã sẵn sàng trong socket.
- **Congestion window (`cwnd`):** giới hạn lượng dữ liệu chưa được ACK có thể đang bay. Cửa sổ này giới hạn tổng dữ liệu outstanding, kể cả khi pacing rate cho phép gửi nhanh.

Ở mức khái niệm, các mục tiêu được xây dựng từ mô hình có dạng:

`Pacing rate ≈ pacing_gain × BtlBw`

`cwnd ≈ cwnd_gain × BDP`

Các hệ số gain thay đổi theo pha và phiên bản BBR. Vì vậy, đây là cách hiểu về nguyên tắc điều khiển, không phải công thức cấu hình cố định cho mọi kernel hoặc mọi phiên bản.

Pacing rate quyết định nhịp phát packet; congestion window quyết định lượng dữ liệu tối đa có thể nằm trên đường truyền mà chưa được xác nhận. Cả hai cùng hoạt động với receive window (`rwnd`) của bên nhận. Trong cách nhìn đơn giản, lượng dữ liệu đang bay còn bị giới hạn bởi cửa sổ nhận và congestion window; pacing quyết định cách lượng dữ liệu đó được phát ra theo thời gian.

## 5. Các pha hoạt động chính của BBR

BBR điều chỉnh mô hình qua các pha. Tên pha quen thuộc trong BBRv1 giúp hình dung chu trình; chi tiết điều khiển và xử lý tín hiệu có thể thay đổi giữa các thế hệ BBR và cách triển khai.

### Startup

Khi mới bắt đầu, BBR chưa biết chính xác `BtlBw`. Pha Startup tăng tốc độ gửi mạnh để nhanh chóng tìm ra tốc độ mà đường truyền có thể giao dữ liệu. Delivery rate tăng dần cho đến khi thuật toán nhận thấy tốc độ không còn cải thiện tương ứng.

Startup giúp khám phá băng thông nhanh, nhưng trong quá trình này lượng dữ liệu đang bay có thể vượt BDP và tạo hàng đợi tạm thời.

### Drain

Sau khi tìm được ước lượng băng thông, BBR giảm tốc độ gửi để xả phần hàng đợi đã tích lũy trong Startup. Mục tiêu là đưa lượng dữ liệu đang bay về gần mức cần thiết theo mô hình, thay vì tiếp tục giữ lượng dữ liệu dư trong mạng.

### ProbeBW

Trong pha ProbeBW, BBR duy trì tốc độ quanh `BtlBw` và định kỳ tăng/giảm pacing để thăm dò xem nút thắt có thêm dung lượng hay không. Nếu delivery rate tăng bền vững, mô hình có thể cập nhật `BtlBw`. Nếu tốc độ giảm, thuật toán điều chỉnh lại theo các mẫu mới.

Việc thăm dò cần được cân bằng: gửi quá thấp sẽ không sử dụng hết băng thông, còn gửi quá cao có thể tạo hàng đợi hoặc mất packet.

### ProbeRTT

Ước lượng RTT tối thiểu có thể bị cũ nếu trong thời gian dài không có mẫu phản ánh đường đi ít hàng đợi. ProbeRTT tạm thời giảm lượng dữ liệu đang bay để hàng đợi có cơ hội xả xuống, sau đó đo lại RTT nền. Pha này thường ngắn nhưng có thể làm throughput giảm tạm thời.

~~~mermaid
flowchart TD
    S[Startup<br/>Khám phá BtlBw] --> D[Drain<br/>Xả hàng đợi dư]
    D --> P[ProbeBW<br/>Duy trì và thăm dò băng thông]
    P -->|Tiếp tục truyền| P
    P -->|Đến lúc làm mới RTT nền| R[ProbeRTT<br/>Giảm inflight, đo RTT]
    R --> P
~~~

Không nên hiểu các pha là bốn trạng thái ứng dụng mà người dùng có thể điều khiển trực tiếp. Đây là các chế độ nội bộ của thuật toán congestion control.

## 6. BBR khác thuật toán dựa trên mất gói ra sao?

| Khía cạnh | Reno/CUBIC (loss-based) | BBR (model-based) |
|---|---|---|
| Tín hiệu trọng tâm | ACK và mất gói để tăng/giảm congestion window | Delivery rate và RTT để ước lượng băng thông nút thắt, RTT nền |
| Mục tiêu điều khiển | Tăng cửa sổ cho đến khi xuất hiện tín hiệu tắc nghẽn rồi giảm theo thuật toán | Giữ tốc độ gần khả năng nút thắt và lượng dữ liệu đang bay gần mục tiêu theo BDP |
| Cách phát packet | Chủ yếu được điều tiết qua cửa sổ và ACK clock; triển khai có thể thêm pacing | Dùng pacing rate như một phần cốt lõi của mô hình |
| Phản ứng với mất gói | Mất gói thường là tín hiệu chính để giảm tốc độ | Mất gói vẫn được xử lý, nhưng không phải tín hiệu duy nhất để ước lượng khả năng đường truyền |
| Điểm cần chú ý | Có thể tạo hàng đợi khi tăng cửa sổ đến khi mất gói | Có thể hoạt động tốt trên đường có buffer lớn hoặc loss không phản ánh chính xác dung lượng, nhưng vẫn có thể gặp vấn đề fairness hoặc hàng đợi tùy phiên bản và mạng |

Không có thuật toán nào luôn nhanh nhất trên mọi đường truyền. Kết quả phụ thuộc RTT, dung lượng nút thắt, cross traffic, loại mất gói, policer, buffer, ACK path, phiên bản thuật toán và cách triển khai ở hai đầu.

## 7. Các thế hệ BBR và giới hạn khi đánh giá

BBRv1 là phiên bản đầu tiên được triển khai rộng rãi trong một số hệ thống. Các thế hệ tiếp theo, thường được gọi là BBRv2 và BBRv3, thay đổi cách xử lý mất gói, ECN, lượng dữ liệu đang bay và khả năng cùng tồn tại với các luồng dùng thuật toán khác.

Ở mức khái niệm:

- BBRv1 tập trung mạnh vào ước lượng `BtlBw` và `RTprop`; cách phản ứng với loss và chia sẻ công bằng với một số thuật toán loss-based đã nhận được nhiều thảo luận.
- BBRv2 bổ sung cách dùng tín hiệu loss/ECN và giới hạn lượng dữ liệu đang bay để cải thiện kiểm soát hàng đợi và khả năng coexistence.
- BBRv3 tiếp tục điều chỉnh mô hình và phản ứng với tín hiệu mạng; hành vi thực tế phụ thuộc mã nguồn, kernel và cấu hình đang chạy.

Tên phiên bản không đủ để kết luận một máy đang dùng đúng thuật toán hoặc cùng bộ tham số. Các bản phân phối hệ điều hành có thể backport thay đổi, dùng module riêng hoặc chỉ cung cấp một số phiên bản. Khi so sánh kết quả, hãy ghi lại kernel, thuật toán đang hoạt động, qdisc, cấu hình và điều kiện thử nghiệm.

Một số giới hạn thực tế:

- **Fairness:** một luồng BBR và một luồng CUBIC có thể chia sẻ bottleneck không hoàn toàn cân bằng trong một số môi trường. Cần kiểm tra tổng throughput và mức chia sẻ giữa các luồng, không chỉ tốc độ của một kết nối.
- **Policing:** thiết bị mạng giới hạn tốc độ theo chính sách có thể loại bỏ packet khi sender vượt mức cho phép. Mô hình băng thông có thể cần thời gian để thích nghi.
- **Cross traffic:** lưu lượng khác làm thay đổi dung lượng còn lại tại bottleneck. Một phép đo đơn lẻ không đại diện cho mọi thời điểm.
- **Đường truyền không ổn định:** Wi-Fi, mạng di động và đường VPN có thể thay đổi RTT hoặc delivery rate nhanh hơn cửa sổ đo.
- **Ứng dụng không phát đủ dữ liệu:** luồng application-limited không thể tự bộc lộ toàn bộ khả năng của đường truyền.

BBR không loại bỏ retransmission, không bảo đảm không có packet loss và không bảo đảm RTT luôn bằng RTT tối thiểu. Nó là một thuật toán điều khiển tắc nghẽn, không phải cơ chế sửa lỗi hay bảo đảm chất lượng dịch vụ.

## 8. Ví dụ mô hình BBR bằng số

Giả sử một kết nối có các ước lượng ổn định:

- `BtlBw = 200 Mbit/s`
- `RTprop = 40 ms = 0,04 s`

BDP là:

`200.000.000 × 0,04 = 8.000.000 bit = 1.000.000 byte ≈ 1 MB`

Điều đó cho thấy khoảng 1 MB dữ liệu đang bay tương ứng với một BDP trong điều kiện ước lượng này. Nếu lượng dữ liệu outstanding chỉ khoảng 100 kB, luồng có thể chưa đủ dữ liệu để lấp đầy đường truyền. Nếu outstanding lên đến nhiều MB, phần dư có thể nằm trong hàng đợi và làm RTT tăng.

Trong một pha ổn định, nếu pacing gain xấp xỉ 1, pacing rate sẽ gần 200 Mbit/s. Nếu thuật toán tạm thời dùng gain lớn hơn 1 để thăm dò, pacing rate có thể cao hơn mức ước lượng trong một khoảng ngắn; khi gain thấp hơn 1, tốc độ phát giảm để xả hàng đợi hoặc điều chỉnh mô hình.

Đây là mô hình minh họa. Giá trị cwnd, pacing gain và quy tắc chuyển pha cụ thể phụ thuộc phiên bản BBR; không suy ra một cấu hình kernel chính xác chỉ từ phép tính BDP.

## 9. Quan sát thuật toán và hiệu năng trên Linux

Trên Linux, có thể kiểm tra thuật toán congestion control mặc định và các thuật toán đang được kernel cung cấp bằng các lệnh đọc sau:

~~~bash
sysctl net.ipv4.tcp_congestion_control
sysctl net.ipv4.tcp_available_congestion_control
~~~

Lệnh đầu cho biết thuật toán mặc định hiện tại cho kết nối TCP mới trong namespace tương ứng. Lệnh thứ hai liệt kê các thuật toán mà kernel công bố là có sẵn. Việc một thuật toán xuất hiện trong danh sách không chứng minh mọi kết nối đang dùng thuật toán đó.

Để xem thông tin một số kết nối:

~~~bash
ss -tin
~~~

Đầu ra chi tiết có thể hiển thị tên congestion control, RTT, retransmission, pacing rate, delivery rate hoặc thông tin TCP khác tùy kernel và phiên bản iproute2. Một số trường chỉ xuất hiện khi hệ điều hành cung cấp thông tin tương ứng và người dùng có đủ quyền.

Trên Linux, qdisc `fq` thường được khuyến nghị khi dùng BBR để hỗ trợ pacing ở tầng xếp hàng packet. Có thể kiểm tra qdisc bằng:

~~~bash
tc -s qdisc show dev eth0
~~~

Thay `eth0` bằng giao diện thực tế. Cấu hình qdisc và thuật toán có thể do quản trị viên hoặc hệ thống mạng quản lý; không nên thay đổi trên máy production chỉ để thử nghiệm khi chưa đánh giá ảnh hưởng đến các kết nối khác.

## 10. Đo throughput, RTT và dấu hiệu tắc nghẽn

`iperf3` có thể tạo một luồng TCP kiểm soát để đo throughput giữa hai endpoint. Ví dụ trên máy khách:

~~~bash
iperf3 -c <dia-chi-may-chu> -t 30
iperf3 -c <dia-chi-may-chu> -t 30 -R
~~~

Lệnh thứ hai đảo chiều dữ liệu để kiểm tra hướng ngược lại. Thay placeholder bằng địa chỉ máy chủ đang chạy iperf3. Phép đo cần được thực hiện trong môi trường có quyền kiểm soát và không gây tải ngoài dự kiến lên mạng dùng chung.

Khi so sánh thuật toán, giữ các điều kiện càng giống nhau càng tốt:

1. Dùng cùng cặp endpoint, tuyến đường và thời lượng thử nghiệm.
2. Ghi nhận RTT khi đường rảnh và RTT khi đang tải để nhận biết queueing delay.
3. Đo throughput theo từng hướng và theo nhiều lần thử, không chỉ một kết quả.
4. Ghi lại packet loss, retransmission, ECN nếu có, và lưu lượng cạnh tranh trên đường đi.
5. Xác nhận thuật toán congestion control thực sự đang được dùng bởi kết nối thử nghiệm.
6. So sánh độ công bằng khi có nhiều luồng đồng thời, đặc biệt khi các luồng dùng thuật toán khác nhau.

Wireshark có thể giúp quan sát ACK, RTT ước lượng, retransmission, packet timing và ECN flags. Tuy nhiên, packet capture thông thường không trực tiếp hiển thị toàn bộ mô hình nội bộ như `BtlBw`, `RTprop`, pacing gain hoặc congestion window của BBR. Cần kết hợp capture với `ss`, kernel metrics và log phép đo.

Các display filter có thể hữu ích khi kiểm tra tín hiệu liên quan:

| Filter | Mục đích |
|---|---|
| `tcp.analysis.retransmission` | Tìm các segment được Wireshark nhận diện là retransmission. |
| `tcp.analysis.duplicate_ack` | Tìm duplicate ACK. |
| `tcp.flags.ece == 1` | Tìm segment có ECN-Echo flag. |
| `tcp.flags.cwr == 1` | Tìm segment có Congestion Window Reduced flag. |
| `tcp.stream == 0` | Giới hạn phân tích trong một TCP stream. |

Không thể kết luận BBR đang hoạt động tốt hay kém chỉ từ một retransmission hoặc một RTT cao. Hãy xem xu hướng qua thời gian, tải của đường truyền và trạng thái thuật toán ở sender.

## 11. Quy trình đọc một trường hợp thực tế

Giả sử người dùng phản ánh tải tệp qua TCP chậm dù giao diện mạng có tốc độ danh nghĩa cao. Có thể điều tra theo trình tự:

1. Xác định ứng dụng, hai endpoint, chiều truyền và thời điểm xảy ra vấn đề.
2. Kiểm tra thuật toán congestion control đang gắn với kết nối; không chỉ dựa vào giá trị mặc định của hệ thống.
3. Thu thập RTT nền, RTT khi tải, delivery rate, pacing rate, retransmission và trạng thái receive window.
4. Nếu delivery rate thấp nhưng RTT nền thấp, kiểm tra sender có đủ dữ liệu để gửi không, ứng dụng có bị giới hạn CPU/đọc đĩa không và có bị rwnd giới hạn không.
5. Nếu RTT tăng mạnh khi tải, kiểm tra hàng đợi tại bottleneck, qdisc, buffer và lưu lượng cạnh tranh.
6. Nếu có nhiều retransmission hoặc ECN, kiểm tra loss/marking trên đường đi và cách thuật toán phản ứng.
7. Nếu nhiều luồng chia sẻ đường truyền, so sánh throughput của từng luồng và mức độ công bằng.
8. Lặp lại phép đo trong điều kiện kiểm soát sau khi xác định nguyên nhân; không thay đổi thuật toán chỉ dựa trên một kết quả ngắn.

## 12. Những nhầm lẫn thường gặp

- **“BBR không quan tâm packet loss.”** BBR không dùng loss làm tín hiệu duy nhất để ước lượng băng thông; loss vẫn được TCP xử lý và các thế hệ BBR mới hơn còn sử dụng loss/ECN theo cách riêng.
- **“BtlBw là tốc độ ghi trên card mạng.”** BtlBw là ước lượng tốc độ dữ liệu được giao qua bottleneck của đường đi, có thể thấp hơn nhiều tốc độ danh nghĩa của giao diện.
- **“BDP là dung lượng buffer router.”** BDP là tích của băng thông nút thắt và RTT nền, biểu diễn lượng dữ liệu cần đang bay để lấp đầy đường truyền.
- **“Pacing rate và cwnd là một.”** Pacing rate quyết định nhịp phát; cwnd giới hạn tổng dữ liệu chưa được ACK đang bay.
- **“Dùng BBR luôn làm RTT thấp và throughput cao hơn.”** Kết quả phụ thuộc phiên bản, mạng, cross traffic, policer, ứng dụng và thuật toán của các luồng cạnh tranh.
- **“Wireshark có thể đọc trực tiếp toàn bộ mô hình BBR.”** Capture cho thấy packet và timing; các ước lượng nội bộ cần công cụ kernel hoặc telemetry phù hợp.
- **“Tên BBR đồng nghĩa với cùng một thuật toán ở mọi máy.”** BBRv1, v2, v3 và các bản triển khai có thể khác nhau; cần xác định phiên bản và kernel thực tế.

## Ghi nhớ

BBR điều khiển TCP dựa trên mô hình gồm băng thông nút thắt (`BtlBw`) và RTT nền (`RTprop`). Tích của chúng là BDP, ước lượng lượng dữ liệu cần đang bay để sử dụng hiệu quả đường truyền. BBR điều khiển pacing rate để dàn đều packet và congestion window để giới hạn dữ liệu outstanding; các pha Startup, Drain, ProbeBW và ProbeRTT giúp khám phá, xả hàng đợi, thăm dò băng thông và làm mới RTT nền. Khi đánh giá BBR, cần xét phiên bản, fairness, loss/ECN, RTT, delivery rate, receive window và tải cạnh tranh; không có thuật toán nào tối ưu cho mọi đường truyền.
