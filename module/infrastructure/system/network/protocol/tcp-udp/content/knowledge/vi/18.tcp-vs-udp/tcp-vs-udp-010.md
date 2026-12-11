# Tiêu chí chọn giao thức theo mạng, tải và cách xử lý lỗi

TCP và UDP đều truyền dữ liệu qua IP, nhưng cung cấp cách xử lý dữ liệu khác nhau. TCP tạo luồng byte có kết nối, xác nhận dữ liệu, truyền lại khi cần, giữ thứ tự và điều chỉnh tốc độ theo khả năng của receiver cũng như tình trạng mạng. UDP gửi từng datagram độc lập, giữ ranh giới datagram nhưng không tự bảo đảm giao hàng, thứ tự, loại bỏ bản sao hay điều khiển tắc nghẽn.

Không có giao thức nào luôn tốt hơn. Lựa chọn phụ thuộc vào ý nghĩa dữ liệu, thời hạn xử lý, mức độ chấp nhận mất gói, tải dự kiến, chất lượng đường truyền và khả năng mà ứng dụng sẵn sàng tự triển khai. Bài học này đưa ra quy trình chọn TCP hoặc UDP theo điều kiện thực tế, đồng thời chỉ ra khi nào nên dùng một giao thức tầng ứng dụng như QUIC thay vì tự xây cơ chế tin cậy trên UDP.

Bài học thuộc module **NETWORK_PROTOCOL_TCP_UDP**, bao quát khác biệt giữa TCP truyền luồng byte có kết nối và UDP chuyển datagram gọn nhẹ, cùng các đánh đổi về thứ tự, độ tin cậy và độ trễ. Trọng tâm là quyết định giao thức dựa trên yêu cầu dịch vụ và bằng chứng đo được từ mạng.

## Mục tiêu

Sau bài học, bạn có thể:

- Chọn TCP hoặc UDP theo yêu cầu giao hàng, thứ tự và ranh giới thông điệp.
- Đánh giá ảnh hưởng của RTT, packet loss, jitter, băng thông và congestion.
- Phân biệt độ trễ thấp với khả năng giao hàng tin cậy.
- Xác định phần xử lý lỗi mà ứng dụng phải gánh khi dùng UDP.
- Nhận biết tác động của NAT, firewall, MTU, multicast và thay đổi mạng.
- Chọn TCP, UDP hoặc QUIC cho các tình huống dịch vụ khác nhau.
- Xây dựng ma trận quyết định và quy trình thử nghiệm trước khi triển khai.
- Dùng packet capture và số liệu ứng dụng để kiểm chứng lựa chọn.

## 1. Bắt đầu từ ý nghĩa dữ liệu

Trước khi xem băng thông hoặc benchmark, hãy hỏi điều gì phải đúng khi dữ liệu đến nơi.

Một số dữ liệu yêu cầu mọi byte đến đúng thứ tự. Ví dụ, file, bản sao lưu, gói cập nhật phần mềm và nội dung giao dịch thường không thể chấp nhận thiếu một đoạn rồi tiếp tục sử dụng phần sau như thể dữ liệu đầy đủ.

Một số dữ liệu có thời hạn sử dụng ngắn. Ví dụ, vị trí mới nhất của người chơi, trạng thái cảm biến thời gian thực hoặc một frame video có thể trở nên vô ích khi đã quá cũ. Trong trường hợp này, chờ truyền lại một mẫu cũ có thể làm ứng dụng chậm hơn; ứng dụng có thể ưu tiên dữ liệu mới nhất.

Một số dữ liệu cần giữ ranh giới thông điệp. UDP giữ ranh giới datagram: mỗi lần gửi tương ứng một datagram nhận được nếu datagram đến nơi và buffer đủ. TCP là luồng byte: ứng dụng phải tự đóng khung thông điệp bằng trường độ dài, delimiter hoặc định dạng framing khác.

### Câu hỏi đầu tiên

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cân nhắc |
|---|---|---|
| Mọi byte đều phải đến? | Không thể bỏ dữ liệu | TCP hoặc giao thức tin cậy như QUIC |
| Thông điệp phải đến đúng thứ tự? | Dữ liệu sau không thể dùng trước dữ liệu trước | TCP stream hoặc ordered stream của giao thức tầng trên |
| Dữ liệu hết hạn nhanh? | Dữ liệu cũ có thể bỏ | UDP với deadline và xử lý loss phù hợp |
| Cần giữ ranh giới datagram? | Mỗi message là một đơn vị độc lập | UDP có thể phù hợp |
| Cần multicast hoặc broadcast ở IP? | Một nguồn gửi đến nhiều receiver | UDP thường phù hợp hơn |
| Ứng dụng không muốn tự quản lý ACK/retry/congestion? | Muốn cơ chế vận chuyển được triển khai sẵn | TCP hoặc QUIC |

Không nên chọn UDP chỉ vì ứng dụng gửi những message nhỏ. Message nhỏ vẫn có thể cần giao hàng tin cậy, chống lặp và đúng thứ tự. Ngược lại, dữ liệu lớn không bắt buộc phải dùng TCP nếu một giao thức tầng trên đã cung cấp cơ chế tin cậy và congestion control phù hợp.

## 2. Khác biệt về ngữ nghĩa truyền tải

| Thuộc tính | TCP | UDP |
|---|---|---|
| Mô hình | Luồng byte có kết nối | Datagram không kết nối |
| Ranh giới message | Không giữ ranh giới ghi/đọc | Giữ ranh giới datagram |
| Xác nhận | ACK ở tầng TCP | Không có ACK tích hợp |
| Truyền lại | TCP retransmit dữ liệu chưa được xác nhận | Ứng dụng tự quyết định nếu cần |
| Thứ tự | Cung cấp byte theo thứ tự cho ứng dụng | Datagram có thể mất hoặc đến sai thứ tự |
| Duplicate | TCP loại bỏ bản sao truyền lại ở tầng giao vận | Ứng dụng có thể phải phát hiện duplicate |
| Flow control | Có receive window | Không có cơ chế flow control tích hợp |
| Congestion control | Có congestion control trong TCP stack | UDP tự thân không điều khiển congestion |
| Thiết lập | Bắt tay TCP trước khi trao đổi dữ liệu thông thường | Không cần handshake ở tầng UDP |
| Multicast | TCP thông thường là kết nối điểm-điểm | UDP có thể dùng multicast/broadcast tùy mạng |

### TCP bảo đảm điều gì?

TCP cung cấp luồng byte tin cậy, có thứ tự trong phạm vi kết nối. Nó dùng sequence number, ACK, retransmission, receive window và congestion control để vận chuyển dữ liệu.

ACK TCP xác nhận dữ liệu đã được TCP stack phía nhận tiếp nhận theo quy tắc giao thức. ACK không chứng minh ứng dụng đã xử lý message, ghi database hoặc hoàn tất giao dịch. Nếu cần xác nhận nghiệp vụ, ứng dụng vẫn phải có response hoặc commit acknowledgment ở tầng ứng dụng.

### UDP bảo đảm điều gì?

UDP cung cấp datagram với port nguồn/đích và checksum theo quy tắc IP version. UDP không hứa rằng datagram sẽ đến, chỉ đến một lần hoặc đến theo thứ tự gửi. Hàm gửi thành công thường chỉ cho biết kernel cục bộ đã chấp nhận datagram để xử lý tiếp.

Nếu ứng dụng cần reliability, nó phải định nghĩa ACK, retry, timeout, duplicate suppression, ordering, flow control và congestion control. Mỗi cơ chế bổ sung làm giao thức phức tạp hơn và cần được kiểm thử.

## 3. Chọn theo độ trễ và thời hạn dữ liệu

Độ trễ không chỉ là thời gian một packet đi qua mạng. Ứng dụng còn chịu ảnh hưởng của handshake, hàng đợi, xử lý CPU, retransmission, buffering và việc chờ dữ liệu đến đủ thứ tự.

### Khi độ trễ thấp là ưu tiên

UDP có thể phù hợp khi:

- Dữ liệu có deadline ngắn và quá hạn thì bỏ.
- Ứng dụng có thể nội suy, che lỗi hoặc dùng mẫu mới thay mẫu cũ.
- Mất một datagram không làm hỏng toàn bộ trạng thái.
- Ứng dụng có cơ chế điều chỉnh bitrate theo loss, RTT và congestion.
- Không cần chờ retransmission để tiếp tục xử lý dữ liệu mới.

Ví dụ: thoại thời gian thực có thể ưu tiên frame âm thanh mới hơn một frame cũ đã trễ. Việc retransmit dữ liệu quá hạn có thể tăng độ trễ mà không cải thiện trải nghiệm.

### Khi độ trễ ổn định và giao hàng đầy đủ quan trọng

TCP thường phù hợp khi ứng dụng cần:

- Đọc dữ liệu theo thứ tự.
- Không phải tự viết retransmission.
- Đưa dữ liệu lớn qua mạng có loss.
- Dùng thư viện, proxy và hạ tầng phổ biến hỗ trợ TCP.
- Đơn giản hóa logic xử lý lỗi ở tầng ứng dụng.

TCP có thể làm ứng dụng chờ khi một đoạn byte bị mất vì các byte phía sau chưa thể được giao cho ứng dụng theo thứ tự. Đây là head-of-line blocking trong một TCP stream. Retransmission có thể kéo dài thời gian hoàn thành dữ liệu, nhưng giúp ứng dụng nhận một luồng byte đầy đủ và đúng thứ tự.

### Đừng suy luận “UDP luôn nhanh hơn TCP”

UDP bỏ qua một số cơ chế vận chuyển của TCP, nhưng ứng dụng có thể phải tự xây ACK, retry, mã hóa, chống replay, congestion control và reassembly. Những chức năng này cũng tiêu tốn thời gian và tài nguyên.

TCP cũng có thể truyền rất nhanh khi kết nối đã thiết lập, cửa sổ phù hợp và đường truyền ổn định. So sánh đúng phải đo thời gian hoàn thành tác vụ đầu-cuối, không chỉ đo thời gian gọi send hoặc số packet trên giây.

## 4. Chọn theo packet loss, jitter và reordering

Mạng Wi-Fi, di động, WAN, VPN và Internet có thể có loss, jitter hoặc thay đổi đường đi. Chọn giao thức cần tính đến cách ứng dụng phản ứng với các hiện tượng đó.

### Mất gói

Với TCP, mất segment thường dẫn đến duplicate ACK/SACK, fast retransmit hoặc retransmission timeout. TCP điều chỉnh congestion window khi có tín hiệu congestion. Ứng dụng nhận dữ liệu đầy đủ theo thứ tự nếu kết nối tiếp tục thành công, nhưng phải chờ dữ liệu thiếu được khôi phục.

Với UDP, datagram mất sẽ không tự được gửi lại. Ứng dụng có thể bỏ qua, yêu cầu gửi lại, dùng dữ liệu dự phòng hoặc tái tạo trạng thái từ message tiếp theo. Cách xử lý phụ thuộc ý nghĩa dữ liệu.

### Jitter

Jitter là biến động độ trễ giữa các packet. UDP không tự sắp xếp datagram theo thời gian gửi. Ứng dụng thời gian thực thường cần jitter buffer để giữ datagram trong một khoảng ngắn và phát theo lịch. Buffer quá nhỏ có thể gây giật khi packet đến muộn; buffer quá lớn làm tăng độ trễ.

TCP che giấu một phần reordering bằng cách giao byte theo thứ tự, nhưng khi segment mất, dữ liệu sau nó có thể bị giữ lại. Vì vậy, ứng dụng có thể thấy dữ liệu đến đều trong điều kiện tốt nhưng bị khựng khi có loss.

### Reordering và duplicate

UDP receiver có thể nhận datagram số 12 trước số 11, hoặc nhận lại một datagram do sender retry. Nếu thứ tự quan trọng, application protocol cần sequence number, receive window và chính sách xử lý datagram đến muộn.

TCP tự xử lý sequence và duplicate ở tầng giao vận. Ứng dụng vẫn cần request ID hoặc idempotency key để tránh thực hiện một thao tác nghiệp vụ hai lần khi client retry request sau timeout.

## 5. Chọn theo tải và congestion control

Giao thức phải hoạt động tốt khi nhiều client cùng gửi, không chỉ trong một thử nghiệm một luồng.

### TCP

TCP có congestion control để điều chỉnh lượng dữ liệu đang bay dựa trên trạng thái mạng. Congestion window (cwnd) giới hạn dữ liệu chưa được ACK; receive window (rwnd) phản ánh khả năng tiếp nhận của peer. Lượng dữ liệu đang bay bị giới hạn bởi cửa sổ hiệu dụng và các điều kiện khác.

TCP cũng có flow control để tránh làm tràn receive buffer của bên nhận. Điều này không giống congestion control: flow control bảo vệ receiver, còn congestion control bảo vệ mạng.

### UDP

UDP không có congestion control tích hợp. Nếu ứng dụng gửi tốc độ cao mà không điều chỉnh theo mạng, nó có thể làm tăng queueing delay, packet loss và ảnh hưởng các luồng khác.

Một ứng dụng UDP gửi unicast qua Internet cần có cơ chế congestion control phù hợp với loại traffic. Có thể giảm bitrate, giới hạn tốc độ, dùng pacing, điều chỉnh số packet đang bay hoặc áp dụng thuật toán ở tầng ứng dụng. Chỉ đặt một rate limit cố định không phải lúc nào cũng đủ để phản ứng với congestion thay đổi.

RFC 8085 đưa ra hướng dẫn cho ứng dụng dùng UDP trên Internet, trong đó nhấn mạnh việc kiểm soát congestion, giới hạn datagram và xử lý fragmentation.

### Bandwidth-delay product

Một đường truyền có băng thông cao nhưng RTT lớn cần đủ dữ liệu đang bay để tận dụng liên kết. Ước lượng đơn giản:

\[
BDP = \text{bandwidth} \times RTT
\]

Ví dụ, đường truyền 100 Mbit/s với RTT 80 ms có BDP:

\[
100\,000\,000 \times 0.08 / 8 = 1\,000\,000 \text{ byte}
\]

Tức khoảng 1 MB dữ liệu đang bay để lấp đầy đường truyền trong mô hình lý tưởng. TCP cần receive window và congestion window đủ lớn để tận dụng BDP. Một ứng dụng UDP tự điều khiển tốc độ cũng cần tính đến RTT, loss và năng lực receiver.

BDP không phải mục tiêu gửi vô điều kiện. Gửi vượt năng lực bottleneck có thể tạo queue và congestion.

## 6. Chọn theo kích thước dữ liệu và MTU

Một UDP datagram phải vừa với PMTU nếu muốn tránh IP fragmentation. UDP header dài 8 byte; payload ứng dụng còn phải trừ IP header và các extension/tunnel headers.

Với PMTU 1500 byte và header cơ bản:

- IPv4: payload UDP tối đa 1500 - 20 - 8 = 1472 byte.
- IPv6: payload UDP tối đa 1500 - 40 - 8 = 1452 byte.

Đây là phép tính cho header cơ bản, chưa tính encapsulation hoặc extension headers.

Nếu UDP datagram bị IP fragmentation, mất một fragment có thể làm mất toàn bộ datagram sau reassembly. Router IPv6 không phân mảnh packet; nguồn cần xử lý thông báo Packet Too Big và PMTU.

TCP thường chia luồng byte thành segment theo MSS và có thể thích ứng với PMTU. Ứng dụng không cần tự chia một file thành datagram theo MTU, dù vẫn phải thiết kế framing cho luồng byte.

Nếu dùng UDP cho message lớn, nên chia message ở tầng ứng dụng thành datagram có kích thước phù hợp và định nghĩa reassembly, timeout, giới hạn bộ nhớ, duplicate và loss handling. Khi cần truyền dữ liệu lớn tin cậy, TCP hoặc QUIC thường giảm đáng kể công việc tự xây dựng.

## 7. Môi trường mạng và khả năng triển khai

Một giao thức tốt về lý thuyết có thể gặp khó khi đi qua mạng thực tế.

| Điều kiện môi trường | TCP | UDP |
|---|---|---|
| Firewall doanh nghiệp | Thường được hỗ trợ rộng; chính sách có thể giới hạn port | Có thể bị chặn hoặc timeout nhanh hơn tùy chính sách |
| NAT | Mapping TCP có trạng thái | Mapping UDP có thể hết hạn khi idle; cần keepalive nếu phiên yêu cầu |
| Mạng di động/roaming | Địa chỉ thay đổi có thể làm kết nối TCP cũ đứt | Datagram có thể đi từ endpoint mới; ứng dụng phải xác thực và xử lý rebinding |
| Multicast | TCP thông thường không cung cấp IP multicast | Có thể dùng UDP multicast trong mạng hỗ trợ |
| VPN/tunnel | Cần kiểm tra MSS/PMTU | Cần kiểm tra PMTU và tránh datagram phân mảnh |
| Proxy/load balancer | Hỗ trợ TCP proxy phổ biến | Cần thiết bị hỗ trợ UDP proxy/L4 forwarding phù hợp |
| Mạng bị lọc chặt | TCP port được cho phép có thể hoạt động tốt | UDP port có thể bị chặn theo chính sách |

Không nên giả định UDP luôn vượt qua firewall dễ hơn TCP. Nhiều mạng cho phép một số port UDP cụ thể, nhưng chặn UDP tùy ý. Hãy thử từ đúng mạng, thiết bị và đường đi sẽ dùng trong production.

### NAT và vòng đời phiên UDP

NAT thường duy trì mapping UDP theo timeout. Nếu một ứng dụng gửi datagram quá thưa, mapping có thể hết hạn. Khi đó, packet tiếp theo có thể không đến server hoặc server không thể gửi phản hồi theo mapping cũ.

Nếu phiên UDP cần tồn tại lâu, ứng dụng có thể dùng heartbeat/keepalive với tần suất phù hợp và có cơ chế xác thực. Keepalive làm tăng traffic và năng lượng trên thiết bị di động, vì vậy không nên gửi quá thường xuyên.

## 8. Bảo mật và quản lý trạng thái

TCP không tự cung cấp mã hóa hoặc xác thực ứng dụng. TCP handshake xác lập trạng thái kết nối nhưng không thay thế TLS hoặc cơ chế xác thực người dùng.

UDP cũng không tự cung cấp mã hóa, xác thực, chống replay hay kiểm soát amplification. Một server UDP có thể nhận datagram từ địa chỉ giả mạo trong một số môi trường, vì vậy không nên cấp nhiều tài nguyên hoặc gửi phản hồi lớn trước khi xác minh nguồn theo thiết kế phù hợp.

Các lựa chọn thường gặp:

- TCP kết hợp TLS cho dịch vụ cần luồng byte tin cậy và bảo vệ kênh.
- UDP kết hợp DTLS hoặc cơ chế AEAD phù hợp cho datagram có xác thực/mã hóa.
- QUIC cung cấp bảo mật và transport features trên UDP theo một giao thức chuẩn, thay vì để ứng dụng tự ghép mọi cơ chế.

Khi thiết kế giao thức UDP riêng, cần session ID đủ khó đoán nếu dùng để tham chiếu trạng thái, xác thực header/payload, chống replay, giới hạn số phiên chưa xác thực, rate limit và giới hạn bộ nhớ reorder/reassembly. Session ID không phải bằng chứng xác thực.

## 9. Khi nào nên chọn TCP?

TCP là lựa chọn hợp lý khi phần lớn các điều kiện sau đúng:

- Ứng dụng cần tất cả byte và cần đúng thứ tự.
- Mất dữ liệu phải được phục hồi tự động.
- Dữ liệu có thể chờ retransmission thay vì bỏ qua.
- Ứng dụng không muốn tự triển khai congestion control và retransmission.
- Mạng có thể có loss nhưng cần kết quả truyền đầy đủ.
- Hạ tầng, proxy, firewall và thư viện hiện tại hỗ trợ TCP tốt.

Ví dụ thường gặp:

- Truyền file, backup và đồng bộ dữ liệu.
- HTTP/1.1 và HTTP/2 truyền trên TCP.
- Truy vấn cơ sở dữ liệu qua kết nối mạng.
- SSH và các phiên terminal tương tác.
- API hoặc RPC cần byte stream tin cậy.

TCP không tự bảo đảm một request nghiệp vụ chỉ chạy một lần. Nếu client không nhận response và gửi lại request, server có thể đã xử lý request đầu tiên. Ứng dụng vẫn cần idempotency hoặc request ID cho thao tác có tác động trạng thái.

## 10. Khi nào nên chọn UDP?

UDP có thể phù hợp khi phần lớn các điều kiện sau đúng:

- Mỗi datagram là một đơn vị dữ liệu độc lập.
- Dữ liệu cũ có thể bỏ khi đã quá hạn.
- Ứng dụng có thể chịu loss hoặc tự xử lý loss theo cách riêng.
- Độ trễ và khả năng gửi dữ liệu mới quan trọng hơn việc chờ dữ liệu cũ.
- Cần multicast/broadcast trong môi trường hỗ trợ.
- Ứng dụng đã có hoặc sẵn sàng xây congestion control, pacing và giới hạn tốc độ phù hợp.

Ví dụ thường gặp:

- DNS query/response trong các trường hợp dùng UDP.
- RTP media thời gian thực như thoại hoặc video.
- Telemetry định kỳ mà mẫu mới có thể thay mẫu cũ.
- Game state hoặc vị trí nhân vật cần cập nhật liên tục.
- Multicast discovery hoặc phân phối dữ liệu trong LAN.

UDP không có nghĩa là “không cần reliability”. Một số giao thức UDP có ACK, retransmission hoặc ordering ở tầng trên. Điểm quan trọng là các chức năng đó được thiết kế theo yêu cầu ứng dụng thay vì được UDP cung cấp sẵn.

## 11. Khi nào nên cân nhắc QUIC?

Nếu cần bảo mật, multiplexing, phục hồi loss và truyền tin cậy nhưng muốn tránh một số giới hạn của TCP, hãy xem xét QUIC.

QUIC chạy trên UDP nhưng là một giao thức vận chuyển hoàn chỉnh ở tầng trên. Nó có:

- Thiết lập kết nối và bảo mật tích hợp.
- Congestion control và loss recovery.
- Luồng dữ liệu tin cậy với thứ tự trong từng stream.
- Multiplex nhiều stream trên một kết nối.
- Connection ID và khả năng hỗ trợ migration khi địa chỉ mạng thay đổi, theo quy tắc giao thức.
- Cơ chế packetization và PMTU discovery riêng.

QUIC không phải “UDP thuần nhanh hơn TCP”. Nó triển khai nhiều chức năng vận chuyển trên UDP. Trong một stream QUIC, dữ liệu vẫn có thứ tự; loss ảnh hưởng đến stream chứa dữ liệu thiếu, còn các stream độc lập có thể tiếp tục tiến triển tùy tình huống. Tầng ứng dụng vẫn cần thiết kế message và xử lý lỗi nghiệp vụ.

Hãy cân nhắc QUIC khi cần nhiều stream độc lập, kết nối bảo mật, migration hoặc triển khai transport hiện đại. Cần kiểm tra hỗ trợ thư viện, proxy, firewall, observability và yêu cầu vận hành của môi trường.

## 12. Ma trận quyết định nhanh

| Yêu cầu chính | Lựa chọn thường phù hợp | Lý do và điều kiện |
|---|---|---|
| Truyền file đầy đủ, đúng thứ tự | TCP hoặc QUIC stream | Có reliability và ordering |
| RPC cần request-response tin cậy | TCP/TLS hoặc QUIC | Ứng dụng dễ xử lý timeout và response; vẫn cần idempotency |
| Thoại/video tương tác có deadline | UDP với RTP/kiến trúc media phù hợp | Có thể bỏ packet quá hạn, dùng jitter buffer và thích ứng bitrate |
| Game state cập nhật liên tục | UDP hoặc QUIC datagram tùy yêu cầu | Có thể ưu tiên state mới, nhưng cần congestion control |
| Telemetry có thể mất một vài mẫu | UDP | Sequence/loss metrics có thể đủ; cần giới hạn tốc độ |
| Telemetry mà mọi bản ghi phải được lưu | TCP hoặc giao thức tin cậy | Không thể âm thầm bỏ record |
| Multicast trong LAN | UDP multicast | IP multicast thường dùng datagram |
| Nhiều luồng dữ liệu tin cậy, độc lập | QUIC hoặc nhiều TCP stream/connection | Cân nhắc head-of-line và triển khai |
| Mạng không tin cậy, cần tự điều khiển deadline | UDP với protocol tầng trên đã thiết kế kỹ | Cần ACK/retry có chọn lọc và congestion control |
| Ứng dụng đơn giản, cần thư viện/hạ tầng phổ biến | TCP | Ít cơ chế reliability phải tự viết |

Bảng là điểm bắt đầu. Yêu cầu pháp lý, bảo mật, giới hạn nền tảng và hành vi mạng thực tế có thể làm thay đổi lựa chọn.

## 13. Tình huống thực tế

### Tình huống A: tải file qua WAN

Một dịch vụ chuyển file 2 GB qua đường WAN có RTT 90 ms và packet loss không thường xuyên. File phải khớp checksum ở đích.

TCP hoặc QUIC stream thường phù hợp vì cần giao đầy đủ và theo thứ tự. Ứng dụng nên theo dõi throughput, retransmission, RTT và tiến độ, sau đó xác minh checksum cuối cùng. Dùng UDP thuần sẽ buộc ứng dụng xây retransmission, congestion control, thứ tự, flow control và xác minh dữ liệu; phần việc này thường không đem lại lợi ích nếu không có yêu cầu đặc biệt.

### Tình huống B: thoại thời gian thực trên mạng di động

Một cuộc gọi cần phát âm thanh đúng thời điểm. Packet âm thanh đến muộn có thể không còn hữu ích. RTP trên UDP thường phù hợp với cách xử lý deadline: receiver dùng sequence number và timestamp để phát hiện loss/reordering, jitter buffer để điều chỉnh phát, và codec có thể che một số mất mát.

Hệ thống vẫn cần congestion control hoặc cơ chế thích ứng bitrate, kiểm soát băng thông và bảo vệ media. Gửi UDP ở tốc độ cố định khi mạng đang nghẽn có thể làm chất lượng cuộc gọi xấu hơn và ảnh hưởng các luồng khác.

### Tình huống C: cập nhật trạng thái game

Client gửi vị trí định kỳ. Nếu packet vị trí cũ bị mất, packet tiếp theo có thể chứa trạng thái mới hơn. UDP có thể phù hợp nếu server kiểm tra sequence/timestamp và bỏ update đã lỗi thời.

Các hành động quan trọng như mua vật phẩm, chuyển tiền trong game hoặc xác nhận kết quả trận đấu không nên dựa vào một datagram không xác nhận. Chúng cần request ID, xác thực, idempotency và phản hồi nghiệp vụ rõ ràng.

### Tình huống D: telemetry bắt buộc không mất bản ghi

Một thiết bị gửi số liệu kế toán hoặc sự kiện kiểm toán. Mỗi record phải được lưu và đối soát. TCP hoặc một giao thức tin cậy có xác nhận bền vững phù hợp hơn UDP best-effort. Nếu dùng UDP, ứng dụng phải có durable queue, sequence, ACK, retry, deduplication, kiểm soát congestion và cơ chế phát hiện lỗ hổng dữ liệu sau khi thiết bị khởi động lại.

### Tình huống E: dịch vụ web hiện đại

Nếu cần HTTP/3, QUIC là transport chạy trên UDP và cung cấp stream tin cậy, bảo mật, loss recovery và congestion control. Nếu môi trường chưa hỗ trợ hoặc yêu cầu tương thích cũ, HTTP/1.1 hoặc HTTP/2 trên TCP vẫn là lựa chọn phổ biến. Hãy đo trên đúng mạng người dùng và kiểm tra khả năng fallback.

## 14. Quy trình ra quyết định và kiểm chứng

Có thể dùng quy trình sau cho một dịch vụ mới:

1. **Xác định ngữ nghĩa:** dữ liệu có được phép mất, trùng, sai thứ tự hoặc hết hạn không?
2. **Đặt deadline:** thời gian tối đa từ lúc tạo dữ liệu đến lúc nó còn có giá trị là bao lâu?
3. **Xác định tải:** số client, message/giây, kích thước datagram, throughput và burst dự kiến.
4. **Đo đường mạng:** RTT, jitter, loss, băng thông, PMTU và thay đổi khi roaming.
5. **Kiểm tra môi trường:** NAT, firewall, proxy, multicast, VPN và chính sách port.
6. **Tính phần việc ứng dụng:** framing, ACK, retry, deduplication, ordering, flow/congestion control, authentication.
7. **Chọn transport:** TCP, UDP với giao thức tầng trên, hoặc QUIC.
8. **Thử nghiệm lỗi:** drop, delay, reorder, duplicate, MTU nhỏ, NAT timeout và server quá tải.
9. **Đo đầu-cuối:** latency p50/p95/p99, throughput, loss, retry, queue depth, CPU và tỷ lệ request hoàn tất.
10. **Kiểm tra hành vi khi suy giảm:** hệ thống có giảm bitrate, bỏ dữ liệu cũ, backoff hoặc báo lỗi rõ ràng không?

### Bộ số liệu nên thu thập

| Chỉ số | Vì sao cần |
|---|---|
| RTT p50/p95/p99 | Đánh giá độ trễ và biến động |
| Packet loss | Biết mức mất trên đường truyền |
| Jitter | Quan trọng với media và dữ liệu thời gian thực |
| Throughput goodput | Đo dữ liệu hữu ích đến ứng dụng |
| Retransmission | Phản ánh phục hồi loss của TCP/giao thức tầng trên |
| Datagram sequence gaps | Đo loss/reordering ở ứng dụng UDP |
| Duplicate rate | Phát hiện retry hoặc packet lặp |
| Queue depth | Nhận biết ứng dụng hoặc mạng đang dồn dữ liệu |
| CPU và memory | Đo chi phí protocol/application |
| PMTU/fragmentation | Phát hiện packet quá lớn và fragment loss |
| Request completion rate | Đánh giá kết quả thực tế, không chỉ tốc độ gửi |

Đừng chỉ đo throughput trung bình. Một hệ thống có throughput cao nhưng p99 latency quá lớn vẫn có thể không đáp ứng deadline.

## 15. Thử nghiệm bằng công cụ mạng

### Kiểm tra TCP và UDP bằng iperf3

Trong môi trường thử nghiệm được kiểm soát, iperf3 có thể tạo tải TCP hoặc UDP để quan sát throughput và loss.

Server:

~~~bash
iperf3 -s
~~~

Client TCP:

~~~bash
iperf3 -c 192.0.2.20 -t 30
~~~

Client UDP với tốc độ mục tiêu được giới hạn:

~~~bash
iperf3 -c 192.0.2.20 -u -b 5M -t 30
~~~

Địa chỉ 192.0.2.20 thuộc dải dành cho tài liệu; thay bằng máy thử nghiệm. Với UDP, đặt bitrate thử nghiệm phù hợp năng lực đường truyền. Không chạy tải lớn trên mạng dùng chung khi chưa được phép.

Kết quả iperf3 là phép đo của luồng thử nghiệm, không tự đại diện cho hành vi ứng dụng thật. Cần lặp lại với kích thước message, số client và mô hình burst gần với workload production.

### Quan sát packet capture

Capture TCP và UDP:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w transport-test.pcap 'tcp or udp or icmp or icmp6'
~~~

Trong Wireshark, xem:

- TCP handshake, ACK, retransmission, window và RTT.
- UDP datagram length, packet rate, gap trong sequence ứng dụng nếu có.
- ICMP Fragmentation Needed hoặc ICMPv6 Packet Too Big.
- RST, timeout và thay đổi địa chỉ/cổng do NAT.
- Thời điểm packet đến so với log ứng dụng.

Capture một phía không chứng minh packet đã đến đích. Khi cần xác định điểm mất, capture ở sender và receiver hoặc tại các điểm mạng phù hợp.

### Kiểm tra trạng thái socket

Trên Linux:

~~~bash
ss -ti
ss -u -a -m
~~~

Các lệnh này giúp xem TCP state, RTT, retransmission và bộ nhớ socket tùy kernel. Với UDP, thống kê socket/buffer giúp tìm queue đầy hoặc datagram bị drop ở host; không có một trạng thái kết nối UDP tương đương TCP.

## 16. Những lỗi lựa chọn thường gặp

- **Chọn UDP vì nghĩ nó luôn nhanh hơn:** bỏ qua chi phí ACK/retry/congestion control mà ứng dụng có thể phải tự xây.
- **Chọn TCP cho mọi dữ liệu thời gian thực:** retransmission và ordering có thể làm dữ liệu cũ chặn dữ liệu mới.
- **Dùng UDP best-effort cho giao dịch không được mất:** không có ACK/commit và deduplication nên record có thể biến mất hoặc bị xử lý lặp.
- **Tự xây reliable UDP mà thiếu congestion control:** có thể gây congestion collapse hoặc ảnh hưởng các luồng khác.
- **Cho rằng TCP ACK nghĩa nghiệp vụ đã hoàn tất:** ACK chỉ xác nhận ở tầng TCP, không xác nhận transaction.
- **Không framing khi dùng TCP:** một lần write có thể được đọc thành nhiều lần recv hoặc nhiều write có thể được đọc chung; ứng dụng cần framing.
- **Gửi UDP datagram quá lớn:** gây fragmentation, PMTU black hole hoặc mất toàn bộ datagram.
- **Retry vô hạn:** làm tăng tải và tạo vòng lặp lỗi khi mạng hoặc server đã quá tải.
- **Chỉ đo throughput trung bình:** bỏ qua p95/p99 latency, jitter, loss và tỷ lệ hoàn tất.
- **Dùng session ID thay cho authentication:** ID không chống giả mạo hay replay nếu không được xác thực.

## 17. Tự kiểm tra

**Câu 1:** Dịch vụ truyền file cần mọi byte đến đúng thứ tự. Lựa chọn nào thường phù hợp?

**Trả lời:** TCP hoặc QUIC stream. Cả hai cung cấp truyền dữ liệu tin cậy và theo thứ tự; ứng dụng vẫn cần xác minh tính toàn vẹn cuối cùng.

**Câu 2:** Vì sao UDP có thể phù hợp với thoại thời gian thực?

**Trả lời:** Packet quá hạn có thể bỏ thay vì chờ retransmission. Receiver có thể dùng sequence, timestamp và jitter buffer để xử lý loss/reordering theo deadline. Hệ thống vẫn cần kiểm soát congestion và bitrate.

**Câu 3:** TCP ACK có chứng minh server đã ghi dữ liệu vào database không?

**Trả lời:** Không. ACK xác nhận dữ liệu ở TCP stack phía nhận. Muốn xác nhận nghiệp vụ đã commit, ứng dụng phải trả acknowledgment ở tầng nghiệp vụ.

**Câu 4:** Vì sao ứng dụng UDP unicast qua Internet vẫn cần congestion control?

**Trả lời:** UDP không tự giảm tốc độ khi mạng nghẽn. Nếu gửi quá nhanh, ứng dụng có thể làm queue và loss tăng, ảnh hưởng cả traffic khác.

**Câu 5:** Khi nào nên cân nhắc QUIC thay vì tự xây reliability trên UDP?

**Trả lời:** Khi cần stream tin cậy, bảo mật, congestion control, multiplexing hoặc migration và có thư viện/hạ tầng QUIC phù hợp. QUIC là transport hoàn chỉnh trên UDP, không phải UDP best-effort đơn thuần.

**Câu 6:** Chỉ số nào cần xem ngoài throughput trung bình khi đánh giá dịch vụ thời gian thực?

**Trả lời:** RTT p95/p99, jitter, packet loss, deadline miss, queue depth và tỷ lệ dữ liệu đến còn hữu ích.

## Ghi nhớ

Chọn TCP khi cần luồng byte đầy đủ, đúng thứ tự và muốn TCP stack quản lý ACK, retransmission, flow control và congestion control. Chọn UDP khi datagram độc lập, dữ liệu có deadline hoặc ứng dụng cần tự quyết định cách xử lý loss/reordering; khi gửi unicast qua Internet, vẫn phải kiểm soát congestion và kích thước packet. Xem xét QUIC khi cần reliability, bảo mật và nhiều stream trên nền UDP. Quyết định cuối cùng phải dựa trên ngữ nghĩa dữ liệu, chất lượng mạng, tải, môi trường NAT/firewall và số liệu đo đầu-cuối, không dựa vào nhận định rằng một giao thức luôn nhanh hơn giao thức kia.

