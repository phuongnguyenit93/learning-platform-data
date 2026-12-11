# Mất gói, trùng gói và đảo thứ tự trên đường truyền

Khi dữ liệu đi qua mạng, các gói tin có thể không đến đích, đến nhiều lần hoặc đến theo thứ tự khác với lúc gửi. Ba hiện tượng này ảnh hưởng trực tiếp đến chất lượng ứng dụng, nhưng TCP và UDP xử lý chúng theo những cách khác nhau.

Trong module NETWORK_PROTOCOL_TCP_UDP, ta xem TCP là giao thức truyền luồng byte có kết nối, còn UDP là giao thức chuyển các datagram độc lập. TCP dùng số thứ tự, ACK và truyền lại để cung cấp luồng byte tin cậy, đúng thứ tự cho ứng dụng. UDP giữ ranh giới từng datagram nhưng không tự bảo đảm datagram sẽ đến nơi, chỉ đến một lần hay đến đúng thứ tự. Hiểu rõ khác biệt này giúp chọn giao thức và chẩn đoán sự cố phù hợp.

## 1. Phân biệt gói tin ở các tầng

Trong giao tiếp mạng, từ “gói tin” thường được dùng chung, dù dữ liệu có tên cụ thể ở từng tầng:

- Ở tầng vận chuyển, TCP chia luồng byte thành các TCP segment; UDP gửi từng UDP datagram.
- Ở tầng mạng, IP đóng gói dữ liệu vận chuyển trong IP packet.
- Ở tầng liên kết, Ethernet hoặc Wi-Fi chuyển dữ liệu trong frame.

Một IP packet có thể bị mất, được sao chép hoặc đến muộn trên đường đi. Các hiện tượng đó có thể tác động đến TCP segment hoặc UDP datagram bên trong. Vì vậy, khi đọc log hay phân tích gói tin, cần xác định đang nói về frame, IP packet hay đơn vị dữ liệu của TCP/UDP.

IP cung cấp dịch vụ chuyển gói theo kiểu best effort: mạng cố gắng chuyển tiếp nhưng không cam kết giao hàng, thứ tự hay loại bỏ bản sao ở mọi tình huống. TCP bổ sung cơ chế để tạo ra một luồng byte đáng tin cậy trên nền dịch vụ này. UDP giữ mô hình datagram đơn giản và để ứng dụng quyết định có cần xử lý thêm hay không.

## 2. Mất gói (packet loss)

Mất gói xảy ra khi một gói được gửi đi nhưng không đến được điểm nhận. Một số nguyên nhân thường gặp:

- Hàng đợi trên router, switch hoặc thiết bị mạng bị đầy, khiến thiết bị phải loại bỏ gói.
- Đường truyền không dây bị nhiễu, tín hiệu yếu hoặc xảy ra lỗi bit.
- Cổng mạng, cáp, bộ đệm NIC hoặc thiết bị trung gian gặp lỗi.
- Chính sách QoS, policing hoặc bộ lọc tường lửa chủ động loại bỏ lưu lượng.
- Tuyến đường thay đổi hoặc MTU không phù hợp khiến một số gói không thể đi qua.
- Máy gửi hoặc máy nhận quá tải, không xử lý kịp lưu lượng hay làm rơi gói trong bộ đệm.

Mất gói không nhất thiết luôn do nghẽn mạng. Nhiễu vô tuyến, lỗi phần cứng, cấu hình MTU và quá tải ở máy đầu cuối cũng có thể gây ra hiện tượng tương tự.

### TCP phản ứng với mất gói

TCP đánh số byte trong luồng dữ liệu. ACK thường xác nhận theo kiểu cộng dồn: số ACK cho biết byte tiếp theo mà bên nhận đang chờ. Khi một đoạn dữ liệu bị thiếu, bên nhận không thể giao phần byte phía sau khoảng trống đó cho ứng dụng như một luồng liên tục đúng thứ tự.

Ví dụ, bên gửi truyền các đoạn dữ liệu A, B, C và D. Nếu B bị mất nhưng C và D đến nơi, bên nhận có thể giữ C và D trong bộ đệm, đồng thời tiếp tục ACK số byte đầu tiên còn thiếu. Khi bên gửi nhận đủ tín hiệu cho thấy có khoảng trống, TCP có thể truyền lại dữ liệu bị thiếu. Sau khi nhận được phần còn thiếu, bên nhận ghép luồng và giao dữ liệu theo đúng thứ tự cho ứng dụng.

TCP có nhiều cơ chế phát hiện và phục hồi mất dữ liệu:

- **Retransmission timeout (RTO):** nếu ACK không đến trong khoảng thời gian chờ được tính từ các ước lượng RTT và độ biến thiên RTT, bên gửi truyền lại dữ liệu chưa được xác nhận.
- **Fast retransmit:** nhiều ACK lặp lại cho cùng một số byte tiếp theo có thể cho thấy một đoạn trước đó bị mất. TCP có thể truyền lại sớm thay vì đợi RTO.
- **Selective Acknowledgment (SACK):** khi được hai đầu hỗ trợ và thương lượng sử dụng, SACK cho phép bên nhận báo các vùng dữ liệu đã nhận ngoài khoảng trống. Bên gửi nhờ đó xác định chính xác hơn phần cần truyền lại.

Khi mất gói là dấu hiệu của nghẽn, cơ chế điều khiển tắc nghẽn của TCP thường giảm tốc độ gửi hoặc cửa sổ tắc nghẽn rồi điều chỉnh lại theo thuật toán đang sử dụng. Điều này giúp hạn chế việc tiếp tục làm hàng đợi mạng quá tải. Tuy nhiên, mất gói do lỗi vô tuyến hoặc lỗi đường truyền cũng có thể kích hoạt phản ứng của TCP dù nguyên nhân không phải nghẽn.

### UDP phản ứng với mất gói

UDP không có ACK, bộ đếm thời gian truyền lại hay cơ chế phục hồi mất datagram ở tầng giao thức. Nếu datagram bị mất, ứng dụng nhận sẽ không tự động được UDP báo rằng datagram nào đã biến mất. Ứng dụng có thể phát hiện thiếu dữ liệu nếu tự gắn số thứ tự hoặc thông tin thời gian vào thông điệp.

Điều này phù hợp với ứng dụng thời gian thực như thoại, hội nghị video hoặc trò chơi trực tuyến. Một khung hình hay mẫu âm thanh đã quá hạn có thể không còn hữu ích; chờ truyền lại đôi khi làm trải nghiệm tệ hơn việc bỏ qua phần dữ liệu thiếu. Ngược lại, ứng dụng truyền tệp hoặc trao đổi lệnh quan trọng qua UDP thường phải tự xây dựng ACK, timeout, truyền lại và kiểm tra tính toàn vẹn ở tầng ứng dụng, hoặc chọn một giao thức khác có sẵn các bảo đảm cần thiết.

Lưu ý: UDP checksum có thể giúp phát hiện datagram bị hỏng, nhưng checksum không khôi phục dữ liệu và không yêu cầu gửi lại datagram.

## 3. Gói trùng lặp (duplicate packets)

Gói trùng lặp là trường hợp bên nhận quan sát thấy cùng một dữ liệu hoặc cùng một thông điệp nhiều hơn một lần. Cần phân biệt bản sao ở tầng mạng với việc ứng dụng chủ động gửi lại một yêu cầu.

Một số tình huống có thể tạo ra bản sao:

- Một thiết bị hoặc đường truyền chuyển tiếp cùng một datagram nhiều lần do lỗi hoặc hành vi bất thường.
- Ứng dụng không nhận được phản hồi đúng hạn nên gửi lại yêu cầu, trong khi yêu cầu đầu tiên thực tế đã được xử lý.
- Cơ chế retry ở tầng ứng dụng hoặc tầng trung gian gửi lại thao tác sau một lần timeout.
- Một lần truyền lại của TCP có thể xuất hiện trong capture như một segment lặp; cần đối chiếu số thứ tự byte để phân biệt với dữ liệu mới của ứng dụng.

### TCP loại bỏ dữ liệu đã nhận trùng như thế nào?

TCP dùng số thứ tự byte để xác định vị trí dữ liệu trong luồng. Nếu một segment chứa vùng byte mà bên nhận đã nhận trước đó, TCP nhận diện phần trùng và không giao các byte ấy lần thứ hai cho ứng dụng. ACK tiếp tục phản ánh vị trí byte tiếp theo đang được chờ. Vì vậy, ứng dụng TCP nhìn thấy một luồng byte theo thứ tự, không nhìn thấy các bản segment trùng như những thông điệp mới.

Điều này không có nghĩa một thao tác nghiệp vụ của ứng dụng luôn chỉ được thực hiện một lần. Ví dụ, máy khách gửi yêu cầu thanh toán qua TCP; máy chủ xử lý xong nhưng phản hồi bị mất do kết nối đứt. Máy khách có thể kết nối lại và gửi yêu cầu lần nữa. Đây là một yêu cầu ở cấp ứng dụng mới, nên TCP không thể tự biết rằng thao tác nghiệp vụ trước đó đã hoàn tất.

Với các thao tác có thể gây tác động lặp như thanh toán, tạo đơn hoặc ghi dữ liệu, ứng dụng cần thiết kế tính idempotent hoặc dùng mã định danh yêu cầu duy nhất (idempotency key) để máy chủ nhận ra lần thử lại và tránh thực hiện tác động hai lần.

### UDP và xử lý bản sao

UDP chuyển datagram đến ứng dụng theo từng đơn vị riêng biệt và không cung cấp cơ chế loại bỏ bản sao ở cấp thông điệp. Nếu ứng dụng nhận hai datagram giống nhau, nó cần tự quyết định đó là hai thông điệp hợp lệ hay một thông điệp bị lặp.

Một cách phổ biến là đưa mã phiên và số thứ tự hoặc mã thông điệp vào payload. Bên nhận lưu một cửa sổ nhỏ các mã đã xử lý; nếu gặp lại mã đã có trong cửa sổ, ứng dụng bỏ qua bản sao. Với thao tác ghi dữ liệu, cần kết hợp cơ chế này với lưu trạng thái xử lý đủ lâu và xử lý an toàn khi máy chủ khởi động lại.

Không nên chỉ so sánh toàn bộ payload để nhận diện bản sao: hai thông điệp hợp lệ có thể có nội dung giống nhau. Một mã định danh được tạo cho từng thao tác thường đáng tin cậy hơn.

## 4. Gói đến sai thứ tự (packet reordering)

Đảo thứ tự xảy ra khi các gói được gửi trước lại đến sau các gói gửi sau. Ví dụ, bên gửi phát A, B, C nhưng bên nhận quan sát thấy B, C, A.

Hiện tượng này có thể xuất hiện khi:

- Các gói đi qua những đường mạng khác nhau, chẳng hạn định tuyến nhiều đường hoặc cân bằng tải.
- Đường đi thay đổi trong lúc kết nối đang hoạt động.
- Các hàng đợi ở thiết bị trung gian có độ trễ khác nhau.
- Một gói bị chậm do truyền lại ở tầng liên kết, trong khi gói khác tiếp tục đi qua.
- Lưu lượng bị xử lý khác nhau do QoS hoặc mức ưu tiên.

### TCP giữ thứ tự cho ứng dụng

TCP đánh số byte và giao dữ liệu cho ứng dụng theo thứ tự byte. Nếu segment chứa byte phía sau đến trước segment chứa byte phía trước, TCP có thể giữ dữ liệu đến sớm trong bộ đệm ngoài thứ tự. Khi khoảng trống được lấp đầy, luồng byte được ghép lại và giao theo đúng thứ tự.

Đổi lại, dữ liệu phía sau có thể phải chờ dữ liệu bị thiếu. Hiện tượng chờ này thường được gọi là **head-of-line blocking** trong một luồng TCP: dù một số byte sau đã đến, ứng dụng vẫn không thể đọc vượt qua khoảng trống trước đó. Nếu mất gói kéo dài, độ trễ ứng dụng tăng lên do phải chờ phát hiện mất gói và truyền lại.

Các ACK lặp lại và SACK giúp bên gửi nhận biết dữ liệu đến ngoài thứ tự và xác định vùng đã có. Tuy nhiên, việc nhận ra gói đến sai thứ tự không tự động có nghĩa là gói đã mất; gói bị chậm có thể đến sau đó. TCP cần kết hợp thông tin ACK, SACK và bộ định thời để quyết định phục hồi.

### UDP để ứng dụng quyết định thứ tự

UDP không sắp xếp lại datagram trước khi giao cho ứng dụng. Nếu ứng dụng cần thứ tự, nó phải đưa số thứ tự hoặc timestamp vào payload, sau đó dùng bộ đệm sắp xếp lại trong một khoảng thời gian phù hợp. Khi datagram đến muộn hơn thời hạn phát, ứng dụng có thể bỏ qua nó để giữ độ trễ thấp.

Với thoại hoặc video trực tiếp, một bộ đệm sắp xếp lại ngắn có thể xử lý các gói chỉ đến chậm một chút. Nếu chờ quá lâu, độ trễ tăng và dữ liệu cũ mất giá trị. Với trò chơi trực tuyến, ứng dụng có thể dùng timestamp và trạng thái mới nhất để bỏ qua một cập nhật đã lỗi thời. Với truyền dữ liệu cần đầy đủ, ứng dụng phải kết hợp thứ tự với xác nhận và truyền lại.

## 5. So sánh cách TCP và UDP xử lý ba hiện tượng

| Hiện tượng | TCP | UDP |
|---|---|---|
| Mất gói | Phát hiện qua ACK, bộ định thời và các cơ chế phục hồi; có thể truyền lại. | Không tự phát hiện hoặc truyền lại ở tầng UDP; ứng dụng tự xử lý nếu cần. |
| Gói trùng | Dùng số thứ tự byte để loại bỏ dữ liệu đã nhận, không giao lặp byte cho ứng dụng. | Không có cơ chế loại bỏ bản sao ở cấp thông điệp; ứng dụng tự nhận diện nếu cần. |
| Đảo thứ tự | Đệm dữ liệu đến ngoài thứ tự và giao luồng byte đúng thứ tự. | Giao datagram theo thứ tự đến; ứng dụng tự sắp xếp nếu cần. |
| Tác động độ trễ | Truyền lại và chờ lấp khoảng trống có thể làm tăng độ trễ. | Có thể bỏ qua dữ liệu thiếu hoặc đến muộn để giảm thời gian chờ. |
| Đơn vị dữ liệu | Luồng byte; ranh giới lần gửi không được giữ nguyên. | Datagram độc lập; ranh giới datagram được giữ nguyên. |

Không nên kết luận rằng UDP luôn nhanh hơn TCP. UDP có ít cơ chế sẵn có hơn, nhưng độ trễ thực tế còn phụ thuộc kích thước và tần suất gửi, chất lượng mạng, xử lý ở ứng dụng, điều khiển tắc nghẽn và việc ứng dụng có phải tự truyền lại hay không. Một ứng dụng UDP tự xây dựng ACK và retry có thể trở nên phức tạp và có độ trễ cao. Ngược lại, TCP thường là lựa chọn phù hợp khi ứng dụng cần luồng dữ liệu đầy đủ và đúng thứ tự.

## 6. Quan sát và chẩn đoán

Khi điều tra mất gói, bản sao hoặc đảo thứ tự, cần xác định hiện tượng xuất hiện ở đâu và ảnh hưởng đến ứng dụng như thế nào. Một phép đo đơn lẻ hiếm khi đủ để kết luận nguyên nhân.

### Bắt gói ở hai đầu

Nếu có thể, hãy bắt gói đồng thời ở máy gửi và máy nhận. So sánh hai bản ghi giúp xác định gói đã rời máy gửi nhưng không xuất hiện ở máy nhận, hay gói đã đến nhưng ứng dụng xử lý chậm. Đồng bộ thời gian trên hai máy giúp việc đối chiếu dễ hơn.

Ví dụ trên Linux:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/transport.pcap 'tcp or udp'
~~~

Mở tệp PCAP bằng Wireshark để xem luồng TCP, số thứ tự, ACK, retransmission và thứ tự gói. Các bộ lọc hiển thị hữu ích gồm:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
udp
~~~

Các nhãn phân tích của Wireshark được suy ra từ những gì công cụ quan sát được. Chẳng hạn, “previous segment not captured” hoặc “lost segment” có thể xuất hiện khi điểm bắt gói bỏ lỡ một gói, chứ không nhất thiết gói đã mất trên mạng. Tải CPU cao, bộ đệm bắt gói quá nhỏ hoặc bắt ở một điểm không phù hợp đều có thể làm bản ghi thiếu gói. Khi cần kết luận, hãy đối chiếu bản ghi ở cả hai đầu và số liệu của hệ điều hành.

### Kiểm tra đường đi và chất lượng truyền

Ping và MTR có thể giúp khảo sát độ trễ và mất phản hồi trên đường đi:

~~~bash
ping example.com
mtr -rwzc 100 example.com
~~~

Tuy nhiên, router trung gian có thể giới hạn tốc độ hoặc bỏ qua gói ICMP dùng để trả lời phép đo trong khi vẫn chuyển tiếp lưu lượng ứng dụng bình thường. Mất phản hồi ở một hop nhưng các hop sau và đích vẫn phản hồi ổn định không đủ để kết luận dữ liệu chuyển tiếp bị mất tại hop đó. Hãy chú ý xem hiện tượng có tiếp tục đến đích hay không.

Có thể dùng iperf3 để tạo lưu lượng kiểm tra có kiểm soát. Chạy máy chủ trên máy nhận:

~~~bash
iperf3 -s
~~~

Từ máy gửi, kiểm tra UDP:

~~~bash
iperf3 -c 192.0.2.10 -u -b 5M -t 30
~~~

Thay địa chỉ ví dụ bằng địa chỉ máy chủ kiểm tra của bạn. Kết quả UDP của iperf3 cung cấp số liệu như tốc độ, jitter và tỷ lệ datagram mất trong bài đo. Có thể so sánh với bài đo TCP:

~~~bash
iperf3 -c 192.0.2.10 -t 30
~~~

Chỉ chạy thử nghiệm trong môi trường và mức tải được phép. Kết quả phụ thuộc thời gian đo, tốc độ gửi, kích thước datagram, thiết bị trung gian và tải nền; một bài đo ngắn không đại diện cho mọi thời điểm.

### Bảng dấu hiệu và cách diễn giải

| Dấu hiệu quan sát | Khả năng cần kiểm tra | Điều cần xác minh |
|---|---|---|
| TCP retransmission tăng | Mất dữ liệu, nghẽn, lỗi đường truyền hoặc gói ACK bị mất. | Đối chiếu capture hai đầu, RTT, tải giao diện và bộ đếm lỗi NIC. |
| Nhiều duplicate ACK hoặc SACK báo vùng phía sau | Có khoảng trống trong luồng hoặc gói đến ngoài thứ tự. | Kiểm tra gói bị thiếu có đến muộn không và có retransmission sau đó không. |
| TCP out-of-order | Gói đến khác thứ tự gửi hoặc bản capture ghi nhận khác thứ tự. | So sánh timestamp và capture ở hai đầu trước khi kết luận. |
| Ứng dụng UDP báo thiếu số thứ tự | Datagram bị mất, bị lọc hoặc ứng dụng bỏ qua dữ liệu. | So sánh số thứ tự tại bên gửi, bên nhận và bộ đếm socket/interface. |
| Ứng dụng UDP nhận cùng mã thông điệp nhiều lần | Bản sao ở mạng hoặc retry ở tầng ứng dụng. | Đối chiếu mã yêu cầu, thời điểm gửi và log xử lý phía máy chủ. |
| Ping mất phản hồi nhưng ứng dụng vẫn ổn định | ICMP bị lọc hoặc giới hạn tốc độ. | Kiểm tra bằng lưu lượng ứng dụng và phép đo tại đích. |

Một điểm bắt gói duy nhất cũng có thể gây hiểu nhầm. Ví dụ, nếu máy gửi ghi nhận đã truyền một segment nhưng máy nhận không ghi nhận segment đó, gói có thể đã mất trên đường đi. Nếu cả hai đầu đều ghi nhận gói đã đến nhưng ứng dụng vẫn thiếu dữ liệu, cần kiểm tra socket, hàng đợi nhận, bộ đệm ứng dụng và logic xử lý.

## 7. Chọn cách xử lý phù hợp ở tầng ứng dụng

Với TCP, ứng dụng thường nhận một luồng byte liên tục và để TCP xử lý mất gói, trùng dữ liệu ở tầng truyền tải và thứ tự. Ứng dụng vẫn cần xử lý lỗi kết nối, timeout nghiệp vụ và trường hợp không biết chắc máy chủ đã thực hiện thao tác hay chưa.

Với UDP, hãy quyết định rõ ứng dụng cần những bảo đảm nào:

- Nếu mất một datagram không gây hại, có thể bỏ qua và tiếp tục với dữ liệu mới nhất.
- Nếu cần thứ tự, gắn số thứ tự hoặc timestamp và dùng bộ đệm sắp xếp lại có giới hạn thời gian.
- Nếu cần loại bỏ bản sao, gắn mã thông điệp duy nhất và lưu dấu các mã đã xử lý trong một cửa sổ phù hợp.
- Nếu cần giao hàng tin cậy, thiết kế ACK, timeout, retry có giới hạn và cơ chế điều khiển tốc độ. Cân nhắc truyền lại có chọn lọc thay vì gửi lại toàn bộ dữ liệu.
- Nếu thông điệp có thời hạn, không truyền lại dữ liệu đã quá cũ chỉ để đạt tỷ lệ giao hàng cao hơn.
- Nếu ứng dụng gửi dữ liệu với tốc độ lớn, cần có pacing và điều khiển tắc nghẽn phù hợp để tránh tự làm nghẽn đường truyền.

Các cơ chế này làm ứng dụng UDP phức tạp hơn. Không nên tự thiết kế giao thức tin cậy nếu một giao thức hoặc thư viện đã được kiểm chứng đáp ứng yêu cầu. Chẳng hạn, QUIC chạy trên UDP nhưng tự triển khai các cơ chế truyền tin cậy, điều khiển tắc nghẽn và luồng dữ liệu ở tầng QUIC; điều đó không có nghĩa UDP cơ bản tự cung cấp các tính năng ấy.

## 8. Tình huống thực tế

**Tải tệp qua TCP chậm bất thường:** người dùng thấy tốc độ tải giảm và thời gian hoàn tất tăng. Capture cho thấy nhiều lần truyền lại cùng với RTT tăng. Hãy kiểm tra nghẽn và hàng đợi trên đường đi, lỗi cổng hoặc Wi-Fi, cũng như tải ở máy nhận. TCP đang cố khôi phục dữ liệu thiếu và có thể giảm tốc độ gửi khi nhận thấy dấu hiệu nghẽn.

**Cuộc gọi thoại qua UDP bị giật:** ứng dụng nhận thấy số thứ tự datagram bị nhảy và jitter tăng. Nếu chờ truyền lại quá lâu, âm thanh cũ đến sau không còn hữu ích. Ứng dụng có thể dùng bộ đệm jitter ngắn, che lấp phần âm thanh thiếu và ưu tiên mẫu mới hơn. Cần kiểm tra thêm chất lượng Wi-Fi, mức tải và chính sách QoS.

**Yêu cầu UDP được xử lý hai lần:** máy khách timeout rồi gửi lại yêu cầu, trong khi máy chủ đã hoàn tất yêu cầu đầu tiên nhưng phản hồi không đến được máy khách. Máy chủ cần nhận diện mã yêu cầu để trả lại kết quả cũ hoặc bỏ qua lần xử lý trùng, thay vì thực hiện thao tác lần nữa.

**TCP có nhiều gói out-of-order:** điều này có thể do định tuyến nhiều đường hoặc một gói bị chậm. Nếu gói đến muộn trước khi timeout, TCP có thể ghép luồng mà không cần truyền lại. Nếu khoảng trống không được lấp đầy, TCP sẽ phục hồi theo cơ chế truyền lại. Vì vậy, chỉ thấy out-of-order chưa đủ để kết luận mất gói.

## 9. Ghi nhớ

- Mất gói là dữ liệu không đến điểm nhận; nguyên nhân có thể nằm ở mạng hoặc ở máy đầu cuối.
- Gói trùng có thể đến từ hành vi của mạng hoặc từ retry của ứng dụng. TCP loại bỏ byte trùng theo số thứ tự, còn UDP để ứng dụng xử lý bản sao.
- Đảo thứ tự có nghĩa gói đến khác thứ tự gửi. TCP giữ thứ tự luồng byte cho ứng dụng; UDP giao datagram theo thứ tự đến.
- ACK, retransmission, RTO và SACK giúp TCP phục hồi dữ liệu, nhưng có thể làm tăng độ trễ. UDP không tự cung cấp các cơ chế này.
- Điều khiển tắc nghẽn và điều khiển luồng là hai việc khác nhau: điều khiển tắc nghẽn bảo vệ mạng, còn điều khiển luồng giúp bên gửi không làm tràn bộ đệm bên nhận.
- Khi chẩn đoán, kết hợp capture hai đầu, bộ đếm hệ thống, phép đo đường đi và số liệu của ứng dụng. Không suy ra mất gói đầu cuối chỉ từ một phép ping hoặc một nhãn phân tích của Wireshark.

Khi đã xác định được ứng dụng cần dữ liệu đầy đủ, đúng thứ tự hay cần phản hồi nhanh với dữ liệu mới nhất, bạn có thể chọn TCP, UDP hoặc một giao thức tầng ứng dụng phù hợp và đặt đúng cơ chế phục hồi cho từng loại dữ liệu.
