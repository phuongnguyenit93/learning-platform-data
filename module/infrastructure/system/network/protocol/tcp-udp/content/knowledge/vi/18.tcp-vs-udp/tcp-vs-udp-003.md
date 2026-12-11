# UDP không mặc nhiên nhanh hơn TCP

Trong module `NETWORK_PROTOCOL_TCP_UDP`, ta so sánh TCP truyền luồng byte có kết nối với UDP chuyển các datagram độc lập. TCP có handshake, ACK, truyền lại, điều khiển luồng và điều khiển tắc nghẽn; UDP có header gọn nhẹ và không tự thực hiện những cơ chế tin cậy đó. Vì vậy, UDP thường được mô tả là “nhanh hơn” TCP. Nhận định này chỉ đúng trong một số tình huống và không phải quy luật chung.

Tốc độ và độ trễ của ứng dụng phụ thuộc vào nhiều yếu tố: thời gian thiết lập kết nối, kích thước dữ liệu, RTT, mất gói, thuật toán congestion control, cách ứng dụng xử lý dữ liệu, năng lực CPU, thiết bị mạng và chất lượng đường truyền. UDP có thể giảm một số chi phí khi ứng dụng chấp nhận mất datagram hoặc tự quản lý độ tin cậy theo cách phù hợp. Nhưng khi cần truyền đủ dữ liệu, đúng thứ tự và an toàn trước tắc nghẽn, việc tự xây dựng ACK, retransmission, sắp xếp lại và điều khiển tốc độ có thể làm UDP phức tạp và chậm hơn TCP.

## 1. “Nhanh hơn” đang nói đến điều gì?

Trước khi so sánh, cần xác định đang đo đại lượng nào. Một giao thức có thể tốt hơn ở độ trễ của một thông điệp nhỏ nhưng kém hơn về thông lượng khi truyền tệp lớn. Các chỉ số thường dùng gồm:

| Chỉ số | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Thời gian thiết lập (setup time) | Thời gian từ lúc ứng dụng bắt đầu cho đến khi có thể trao đổi dữ liệu hữu ích. | Có phải chờ handshake hoặc xác thực trước khi gửi dữ liệu không? |
| Độ trễ (latency) | Thời gian dữ liệu đi từ nguồn đến đích hoặc thời gian khứ hồi. | Một thông điệp nhỏ đến đích sau bao lâu? |
| Thông lượng (throughput) | Lượng dữ liệu hữu ích truyền được trong một đơn vị thời gian. | Trong 1 giây truyền được bao nhiêu bit hoặc byte? |
| Tỷ lệ mất (loss rate) | Tỷ lệ datagram hoặc dữ liệu bị mất. | Bao nhiêu dữ liệu không đến được đích? |
| Jitter | Mức dao động của độ trễ giữa các đơn vị dữ liệu. | Thời gian đến có ổn định không? |
| CPU và bộ nhớ | Tài nguyên dùng để xử lý, sao chép, mã hóa, xác nhận và lưu buffer. | Giao thức nào tiêu tốn ít tài nguyên hơn trong tải thực tế? |

Không nên dùng một con số duy nhất như Mbps để kết luận giao thức nào nhanh hơn trong mọi ứng dụng. Trò chuyện thoại có thể ưu tiên độ trễ và jitter; truyền tệp thường ưu tiên dữ liệu đầy đủ và thông lượng ổn định; game trực tuyến có thể ưu tiên trạng thái mới nhất hơn việc truyền lại một cập nhật đã lỗi thời.

## 2. UDP có những lợi thế nào về chi phí vận chuyển?

UDP có header cố định 8 byte, gồm cổng nguồn, cổng đích, Length và Checksum. TCP có header cơ bản tối thiểu 20 byte, có thể dài hơn khi mang các tùy chọn như MSS, Window Scale, SACK và Timestamps. Với cùng kích thước payload, UDP có thể dùng ít byte header tầng vận chuyển hơn.

UDP cũng không yêu cầu thiết lập kết nối ở tầng vận chuyển trước khi gửi datagram. Ứng dụng có thể gửi ngay khi đã biết địa chỉ IP và cổng đích. UDP không tự chờ ACK, không tự truyền lại khi mất datagram và không giữ buffer để sắp xếp byte theo thứ tự như TCP. Với ứng dụng cần gửi các cập nhật độc lập, có thể bỏ qua dữ liệu cũ và chấp nhận mất một số datagram, các đặc điểm này giúp giảm công việc và độ trễ xử lý.

Ví dụ, một ứng dụng theo dõi vị trí có thể gửi tọa độ mới nhiều lần mỗi giây. Nếu một cập nhật bị mất nhưng cập nhật tiếp theo đã đến, việc truyền lại tọa độ cũ có thể không còn giá trị. UDP cho phép ứng dụng xử lý datagram mới ngay khi nhận được mà không phải chờ byte cũ được khôi phục theo thứ tự.

Tuy nhiên, phần header tiết kiệm được thường chỉ là một phần nhỏ của tổng gói IP. Với MTU 1500 byte, Ethernet, IP header và các chi phí tầng liên kết vẫn chiếm phần đáng kể. Nếu ứng dụng cần thêm message ID, ACK, checksum ứng dụng, mã hóa, retransmission và reorder buffer, phần overhead tự thêm có thể lớn hơn chênh lệch giữa header UDP và TCP.

## 3. TCP có chi phí, nhưng các cơ chế của nó cũng tạo hiệu quả

TCP cần handshake để thiết lập trạng thái kết nối và đồng bộ số thứ tự ban đầu. Nếu ứng dụng mở một kết nối mới cho từng thao tác ngắn, thời gian thiết lập có thể đáng kể so với thời gian truyền payload. Nhưng nhiều ứng dụng giữ kết nối lâu dài hoặc tái sử dụng kết nối cho nhiều yêu cầu. Khi đó, chi phí handshake được phân bổ trên nhiều lần trao đổi.

TCP cũng có ACK, retransmission và cơ chế giao byte theo thứ tự. Khi một đoạn dữ liệu bị mất, TCP có thể phải truyền lại; dữ liệu đến sau có thể được giữ trong buffer cho đến khi khoảng trống được lấp đầy. Điều này có thể làm tăng độ trễ của ứng dụng, đặc biệt khi RTT cao hoặc mất gói xảy ra thường xuyên.

Mặt khác, các cơ chế của TCP giúp ứng dụng không phải tự xây dựng giao thức tin cậy. TCP dùng cửa sổ nhận để tránh gửi vượt khả năng buffer của đối tác, và congestion control để điều chỉnh lượng dữ liệu đang truyền theo tình trạng mạng. Các TCP stack hiện đại được tối ưu trong hệ điều hành, card mạng và hạ tầng máy chủ; chúng có thể đạt thông lượng cao mà không cần ứng dụng tự triển khai những cơ chế phức tạp.

Với một luồng truyền tệp dài trên mạng ổn định, TCP thường tận dụng đường truyền hiệu quả và bảo đảm byte đến ứng dụng theo đúng thứ tự. Một ứng dụng UDP muốn có cùng mức bảo đảm phải tự thiết kế những chức năng tương đương, đồng thời kiểm thử chúng dưới các điều kiện mất gói và tắc nghẽn.

## 4. So sánh theo từng tình huống

| Tình huống | UDP có thể có lợi khi | TCP có thể có lợi khi |
|---|---|---|
| Thông điệp nhỏ, gửi một lần | Muốn gửi ngay mà không thiết lập kết nối vận chuyển; chấp nhận không có xác nhận giao hàng. | Cần biết dữ liệu đã được nhận theo ngữ nghĩa TCP hoặc cần gửi nhiều trao đổi trên kết nối đã mở. |
| Truyền tệp lớn | Ứng dụng đã có giao thức truyền tin cậy và điều khiển tắc nghẽn được thiết kế phù hợp. | Cần truyền đủ byte, đúng thứ tự và muốn dùng cơ chế tin cậy tích hợp. |
| Thoại hoặc video thời gian thực | Có thể bỏ qua gói quá trễ và ưu tiên dữ liệu mới; ứng dụng tự xử lý jitter và mất gói. | Dữ liệu cần đầy đủ và thứ tự quan trọng hơn độ trễ tức thời, chẳng hạn tải nội dung hoặc phân phối tệp. |
| Truy vấn DNS | Datagram truy vấn nhỏ, phản hồi thường ngắn và ứng dụng có thể thử lại khi timeout. | Cần xử lý các phản hồi lớn, truyền vùng DNS hoặc trường hợp DNS chuyển sang TCP. |
| Game trực tuyến | Trạng thái mới có thể thay thế trạng thái cũ; cần độ trễ thấp và ứng dụng tự xác định cách khôi phục. | Các thao tác cần giao nhận đáng tin cậy, chẳng hạn đăng nhập, giao dịch hoặc tải tài nguyên. |
| Nhiều luồng dữ liệu độc lập | Ứng dụng muốn tự định nghĩa thứ tự, deadline và chính sách mất gói cho từng luồng. | Một luồng byte liên tục phù hợp với mô hình ứng dụng và đơn giản hóa việc quản lý dữ liệu. |

Không có hàng nào trong bảng là quy tắc tuyệt đối. Cách triển khai, kích thước thông điệp, mạng thực tế và yêu cầu nghiệp vụ có thể làm thay đổi kết quả.

## 5. Vì sao UDP có thể chậm hơn trong thực tế?

### 5.1. Mất gói làm ứng dụng phải tự khôi phục

UDP không truyền lại datagram bị mất. Nếu dữ liệu bắt buộc phải đến, ứng dụng phải phát hiện mất gói bằng timeout, ACK hoặc NACK rồi gửi lại. Việc này có thể tạo thêm một vòng RTT hoặc nhiều vòng RTT. Nếu ứng dụng gửi dữ liệu trùng lặp mà không có cơ chế chống trùng, máy nhận có thể xử lý một yêu cầu nhiều lần.

TCP cũng phải truyền lại khi mất dữ liệu, nhưng cơ chế này được tích hợp với sequence number, ACK, bộ định thời và congestion control. Trong một giao thức UDP tự xây dựng, nếu các cơ chế đó được thiết kế kém, retransmission có thể quá sớm, quá muộn hoặc tạo ra nhiều lưu lượng dư thừa.

### 5.2. UDP không có congestion control tích hợp

UDP không tự điều chỉnh tốc độ gửi theo tắc nghẽn mạng. Một ứng dụng gửi liên tục ở tốc độ cao có thể làm đầy queue trên router, tăng độ trễ và khiến nhiều gói bị loại bỏ. Khi nhiều ứng dụng cùng làm như vậy, chúng có thể gây ảnh hưởng lẫn nhau và làm giảm hiệu suất toàn mạng.

TCP có congestion control để điều chỉnh tốc độ truyền khi phát hiện dấu hiệu tắc nghẽn. Ứng dụng UDP chạy trên Internet cũng cần có cơ chế kiểm soát tốc độ phù hợp, ví dụ pacing, giới hạn tốc độ, phản ứng theo loss/RTT và backoff. Gửi nhanh hơn khả năng của đường truyền không đồng nghĩa với truyền được nhiều dữ liệu hữu ích hơn.

### 5.3. Phân mảnh và datagram quá lớn

Một datagram UDP lớn có thể vượt MTU hoặc PMTU. Khi đó, IP có thể phân mảnh gói IPv4; IPv6 yêu cầu nguồn xử lý phân mảnh và router trung gian gửi thông báo Packet Too Big. Nếu một fragment bị mất, toàn bộ datagram có thể không được tái lắp ghép. Ứng dụng phải gửi lại toàn bộ datagram hoặc tự chia dữ liệu thành các đơn vị nhỏ hơn.

TCP thường điều chỉnh kích thước segment theo MSS và PMTU, giúp truyền luồng dữ liệu qua nhiều gói. UDP cần chọn kích thước datagram phù hợp với đường đi hoặc xây dựng phân mảnh ở tầng ứng dụng khi thực sự cần. Phân mảnh IP có thể làm giảm hiệu quả và tăng khả năng mất toàn bộ datagram.

### 5.4. Chi phí xử lý ở tầng ứng dụng

Khi ứng dụng tự thêm độ tin cậy, nó phải quản lý message ID, sequence number, timeout, ACK/NACK, duplicate cache, reorder buffer, session và trạng thái phục hồi. Những phần này tiêu tốn CPU, bộ nhớ và thời gian phát triển. Lỗi trong logic có thể tạo retransmission storm, xử lý lặp hoặc làm tăng độ trễ.

Trong khi đó, TCP stack đã có cơ chế được kiểm thử và tối ưu rộng rãi. Vì vậy, UDP có header nhỏ hơn nhưng tổng chi phí hệ thống của ứng dụng UDP vẫn có thể lớn hơn.

## 6. Độ trễ và hiện tượng head-of-line blocking

TCP giao dữ liệu cho ứng dụng theo thứ tự byte. Nếu byte ở đầu luồng bị mất, dữ liệu đến sau có thể phải chờ phần thiếu được truyền lại và lắp vào đúng vị trí. Hiện tượng chờ này thường được gọi là **head-of-line blocking** ở cấp luồng TCP.

Với UDP thuần, mỗi datagram độc lập. Nếu datagram số 10 bị mất nhưng datagram số 11 đến, ứng dụng vẫn có thể xử lý số 11 ngay, nếu giao thức ứng dụng cho phép. Đây là lợi thế cho dữ liệu thời gian thực, nơi dữ liệu mới có thể có giá trị hơn dữ liệu cũ.

Tuy nhiên, nếu ứng dụng UDP yêu cầu mọi datagram phải được nhận và xử lý theo thứ tự, nó sẽ phải tự buffer, phát hiện khoảng trống và chờ retransmission. Khi đó, ứng dụng tự tạo lại hiện tượng chờ tương tự. Lợi thế độ trễ chỉ tồn tại khi chính sách ứng dụng thực sự cho phép bỏ qua dữ liệu bị mất hoặc đến quá trễ.

### QUIC cho thấy UDP có thể mang giao thức tin cậy

QUIC là ví dụ quan trọng để tránh kết luận đơn giản rằng “UDP thì không tin cậy, TCP thì tin cậy”. QUIC chạy trên UDP nhưng tự triển khai truyền dữ liệu tin cậy, xác nhận, truyền lại, điều khiển tắc nghẽn, bảo mật và nhiều luồng dữ liệu độc lập. HTTP/3 dùng QUIC.

QUIC vẫn phải xử lý mất gói và tắc nghẽn; nó không được UDP cung cấp miễn phí. Thiết kế nhiều stream giúp dữ liệu của một stream không nhất thiết chặn việc giao dữ liệu của stream khác như nhiều luồng ứng dụng dùng chung một TCP stream. Nhưng các stream vẫn chia sẻ đường truyền và congestion control của kết nối QUIC.

Vì vậy, khi so sánh hiệu năng, cần nói rõ đang so sánh **UDP thuần**, **TCP**, hay một giao thức như **QUIC chạy trên UDP**. Không thể lấy kết quả của HTTP/3 rồi kết luận UDP thuần có độ tin cậy và tính năng tương tự.

## 7. Ví dụ kiểm thử bằng iperf3

`iperf3` có thể đo thông lượng TCP và gửi UDP ở tốc độ mục tiêu. Hãy chạy server trên máy nhận:

```bash
iperf3 -s
```

Trên máy gửi, đo TCP trong 30 giây:

```bash
iperf3 -c 192.0.2.20 -t 30
```

Sau đó đo UDP với tốc độ mục tiêu 20 Mbit/s và datagram payload 1200 byte:

```bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30
```

Thay `192.0.2.20` bằng địa chỉ máy chạy server. Trong kết quả UDP, chú ý bitrate thực nhận, jitter và số datagram bị mất/tổng số datagram. Tham số `-b` đặt tốc độ gửi mục tiêu cho bài đo UDP; nếu đặt quá cao so với khả năng đường truyền, tỷ lệ mất có thể tăng.

Hai lệnh trên là điểm bắt đầu để quan sát hành vi, chưa phải phép so sánh công bằng hoàn chỉnh. TCP cố gắng truyền dữ liệu tin cậy và điều chỉnh tốc độ; bài đo UDP cố gửi ở tốc độ mục tiêu. Muốn so sánh, hãy chạy nhiều mức tốc độ UDP, bao gồm mức mà tỷ lệ mất gần 0, rồi đối chiếu với thông lượng TCP trên cùng tuyến.

### Thiết kế phép đo có thể lặp lại

1. Dùng cùng hai máy, cùng tuyến mạng, cùng phiên bản công cụ và điều kiện tải nền tương đương.
2. Chạy riêng từng phép đo, tránh để các bài đo đồng thời cạnh tranh băng thông.
3. Dùng cùng khoảng thời gian và lặp lại nhiều lần; ghi lại thời điểm, hướng truyền và cấu hình.
4. Với UDP, thử nhiều tốc độ mục tiêu và kích thước datagram; ghi loss và jitter.
5. Với TCP, ghi thông lượng, retransmission, RTT nếu công cụ hoặc hệ thống cung cấp, và CPU ở hai đầu.
6. Nếu ứng dụng cần độ trễ, đo thời gian từ lúc gửi đến lúc ứng dụng nhận/xử lý; báo cáo median, p95 và p99 thay vì chỉ một giá trị trung bình.
7. Thử cả mạng ổn định và mạng có RTT/loss được kiểm soát trong môi trường thử nghiệm để xem hành vi khi điều kiện thay đổi.

Không so sánh một bài đo UDP cố gửi 100 Mbit/s với một bài đo TCP tự điều chỉnh rồi chỉ nhìn bitrate. Cần xét lượng dữ liệu hữu ích thực sự đến ứng dụng, tỷ lệ mất, độ trễ và mức độ tin cậy mà ứng dụng yêu cầu.

## 8. Cách chọn giao thức theo yêu cầu ứng dụng

Hãy bắt đầu từ yêu cầu dữ liệu thay vì giả định giao thức nào nhanh hơn:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xem xét |
|---|---|---|
| Mọi byte có bắt buộc đến đủ và đúng thứ tự không? | Có | TCP hoặc giao thức tin cậy trên UDP như QUIC. |
| Dữ liệu mới có thể thay thế dữ liệu cũ không? | Có | UDP có thể phù hợp nếu ứng dụng quản lý loss và deadline. |
| Ứng dụng cần gửi ngay mà không có handshake vận chuyển? | Có | UDP có thể giảm thời gian bắt đầu, nhưng cần tính cả handshake ở tầng ứng dụng nếu có. |
| Có nhiều luồng dữ liệu độc lập và một luồng bị mất không nên chặn luồng khác? | Có | Xem xét QUIC hoặc thiết kế datagram UDP với framing và chính sách riêng. |
| Ứng dụng không có nguồn lực xây dựng ACK, retransmission và congestion control? | Có | TCP thường là lựa chọn đơn giản và an toàn hơn cho dữ liệu cần tin cậy. |
| Mạng có thể mất gói hoặc tắc nghẽn? | Có | Dù chọn UDP hay TCP, phải hiểu cách ứng dụng phản ứng; UDP cần tự kiểm soát tốc độ nếu chạy trên mạng dùng chung. |

Ví dụ:

- **Truyền tệp hoặc đồng bộ dữ liệu:** TCP phù hợp vì ứng dụng cần dữ liệu đầy đủ và đúng thứ tự. Nếu chọn UDP, phải có giao thức truyền tin cậy hoàn chỉnh.
- **Âm thanh trực tiếp:** UDP thường phù hợp vì một mẫu âm thanh đến quá muộn có thể ít giá trị hơn mẫu mới. Ứng dụng vẫn cần jitter buffer, điều khiển tốc độ và chính sách che giấu mất gói.
- **Trạng thái game liên tục:** UDP có thể phù hợp cho cập nhật trạng thái thường xuyên; các thao tác quan trọng như giao dịch hoặc đăng nhập cần cơ chế xác nhận phù hợp.
- **API web:** TCP qua HTTPS hoặc HTTP/3 qua QUIC đều là lựa chọn thực tế. Cần đo toàn bộ đường đi và cách tái sử dụng kết nối, không chỉ so sánh header UDP/TCP.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| UDP luôn nhanh hơn TCP vì header nhỏ hơn. | Header chỉ là một phần nhỏ; loss, congestion, RTT, ứng dụng và xử lý bổ sung quyết định hiệu năng tổng thể. |
| UDP không có handshake nên ứng dụng luôn bắt đầu nhanh hơn. | UDP không có handshake vận chuyển, nhưng ứng dụng có thể cần xác thực, thương lượng hoặc bắt tay riêng. |
| UDP gửi nhanh hơn nên thông lượng hữu ích luôn cao hơn. | Gửi vượt khả năng mạng có thể làm tăng loss và giảm lượng dữ liệu hữu ích đến đích. |
| TCP luôn chậm vì phải truyền lại. | Trên mạng ổn định, TCP stack tối ưu có thể đạt thông lượng cao và tránh việc ứng dụng tự xây dựng độ tin cậy. |
| UDP không có retransmission nên không có độ trễ do mất gói. | Ứng dụng cần dữ liệu đầy đủ có thể tự truyền lại và phải chờ ACK hoặc timeout. |
| QUIC chứng minh UDP thuần có độ tin cậy. | QUIC tự triển khai reliability, security và congestion control trên UDP. |
| Chỉ cần so sánh Mbps là biết giao thức nào tốt hơn. | Cần xét loss, jitter, latency, deadline, CPU và lượng dữ liệu ứng dụng nhận được. |

## 10. Ghi nhớ

- UDP có header 8 byte và không cần handshake vận chuyển; điều đó có thể giảm một phần chi phí trong một số tình huống.
- TCP có header tối thiểu 20 byte, handshake và các cơ chế tin cậy; kết nối lâu dài có thể tái sử dụng nên không phải trả chi phí handshake cho mỗi thông điệp.
- UDP không tự xác nhận, truyền lại, sắp xếp thứ tự hay điều khiển tắc nghẽn; ứng dụng cần các chức năng này thì phải tự triển khai hoặc dùng giao thức cấp cao.
- Mất gói, RTT, PMTU, kích thước dữ liệu, CPU và buffering có thể ảnh hưởng hiệu năng nhiều hơn chênh lệch header.
- TCP có thể gặp head-of-line blocking trong một luồng; UDP cho phép xử lý datagram đến sau nếu ứng dụng không cần chờ dữ liệu cũ.
- QUIC chạy trên UDP nhưng tự cung cấp reliability, congestion control và bảo mật; không được nhầm QUIC với UDP thuần.
- Đo hiệu năng cần cùng tuyến, cùng tải, nhiều lần thử và các chỉ số throughput, loss, jitter, latency, CPU.
- Chọn giao thức theo yêu cầu về độ tin cậy, thứ tự, deadline và khả năng triển khai của ứng dụng.

UDP không mặc nhiên nhanh hơn TCP. UDP có lợi khi mô hình datagram và chính sách xử lý mất gói phù hợp với ứng dụng; TCP có lợi khi cần truyền dữ liệu đầy đủ, đúng thứ tự và muốn dựa vào cơ chế tin cậy đã được triển khai trong hệ điều hành. Hãy đo trên điều kiện thực tế và tính cả chi phí mà ứng dụng phải tự gánh trước khi quyết định.
