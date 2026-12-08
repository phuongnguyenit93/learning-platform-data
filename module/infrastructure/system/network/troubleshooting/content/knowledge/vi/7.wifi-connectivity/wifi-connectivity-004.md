# Kiểm tra băng tần, kênh, khoảng cách và vật cản

## Mục tiêu học tập

Trong chương **Kết nối Wi-Fi** của mô-đun **NETWORK_TROUBLESHOOTING**, lỗi mạng không dây thường thay đổi theo vị trí, thời điểm, thiết bị và mức tải. Một máy có thể thấy SSID, kết nối thành công và nhận IP, nhưng truy cập ứng dụng vẫn chậm do chất lượng tín hiệu vô tuyến, nhiễu kênh, roaming hoặc nghẽn đường truyền phía sau điểm truy cập (AP). Ngược lại, biểu tượng Wi-Fi “mạnh” không chứng minh DNS, routing, TCP, TLS hay HTTP đang hoạt động tốt.

Bài học tập trung vào việc **kiểm tra băng tần, kênh, khoảng cách và vật cản bằng phép đo có đối chứng**. Người học thu thập thông số kết nối, đo khả năng truyền dữ liệu ở nhiều vị trí, đối chiếu log AP và client rồi khoanh vùng nguyên nhân trước khi đổi kênh, tăng công suất phát hoặc lắp thêm AP.

Sau bài này, bạn có thể:

- Phân biệt đặc điểm thực tế của Wi-Fi **2,4 GHz, 5 GHz và 6 GHz**, cùng điều kiện để client dùng được từng băng tần.
- Đọc **SSID, BSSID, tần số/kênh, độ rộng kênh, RSSI, SNR, mức sử dụng airtime, retry, tốc độ liên kết** và hiểu giới hạn của mỗi chỉ số.
- Đánh giá ảnh hưởng của **khoảng cách, tường, kính phủ kim loại, sàn bê tông, người và vật cản** đến chất lượng vô tuyến.
- Nhận biết **đồng kênh, chồng lấn kênh, nhiễu ngoài Wi-Fi, DFS** và roaming, tránh kết luận từ một lần quét SSID.
- Thực hiện quy trình đo ít tác động, giữ bằng chứng và kiểm chứng một thay đổi có phạm vi.

> **Nguyên tắc cốt lõi:** xác định đúng **client – BSSID/AP – vị trí – thời điểm – băng tần/kênh** của lần lỗi trước khi thay đổi cấu hình. So sánh các phép đo trong điều kiện càng giống nhau càng tốt, đồng thời phân biệt lỗi Wi-Fi với lỗi DHCP, DNS, gateway và ứng dụng.

## 1. Nhìn đúng đường đi từ thiết bị tới ứng dụng

Một kết nối Wi-Fi thông thường có nhiều chặng:

~~~text
Máy khách (laptop/điện thoại)
       |
       |  Wi-Fi: 2,4 / 5 / 6 GHz
       |  RSSI, SNR, kênh, retry, airtime, roaming
       v
Access Point (AP) / mesh node
       |
       |  Uplink Ethernet hoặc mesh backhaul không dây
       v
Switch / VLAN / firewall / gateway
       |
       |  IP routing, DNS, TCP, TLS, HTTP
       v
Máy chủ hoặc dịch vụ đích
~~~

**Bắt được SSID** chỉ chứng minh client nhìn thấy khung quảng bá hoặc thông tin mạng ở thời điểm quét. **Association thành công** cho biết client đã tham gia kết nối 802.11 với AP; nó không tự chứng minh đã xác thực thành công ở mọi lớp, nhận địa chỉ IP hợp lệ hoặc truy cập dịch vụ. Một số mạng dùng 802.1X/EAP, captive portal, chính sách NAC hoặc cơ chế chặn trước khi cho truy cập nội bộ.

Một kết quả `ping gateway` thành công chỉ phản ánh phép thử đến gateway tại thời điểm đó. Một kết quả HTTP 200 từ máy chủ Internet có thể đi qua Wi-Fi, AP backhaul và nhiều tầng khác; nếu chậm phải đo thêm để biết **chặng nào** gây trễ.

### 1.1. Bốn nhóm triệu chứng cần tách biệt

| Triệu chứng được báo | Dữ kiện nên lấy ngay | Hướng kiểm tra |
| --- | --- | --- |
| “Không thấy Wi-Fi” | SSID, vị trí, băng tần hỗ trợ, trạng thái radio, kênh/AP đang quảng bá, lịch sử đổi kênh | Khả năng quét/nhìn thấy BSS, phủ sóng, regulatory, AP |
| “Thấy SSID nhưng không kết nối được” | BSSID, mã lỗi association/authentication, phương thức bảo mật, log client/AP | 802.11 association, WPA2/WPA3, 802.1X, chính sách truy cập |
| “Đã kết nối nhưng rất chậm/chập chờn” | RSSI/SNR, retry, tốc độ liên kết, channel utilization, roaming, thử tới gateway và dịch vụ | Chất lượng radio, nhiễu, airtime, backhaul, IP |
| “Wi-Fi mạnh nhưng không vào web” | IP/gateway/DNS, log DHCP, ping/giao tiếp gateway, TCP/TLS/HTTP | LAN/upstream hoặc ứng dụng, chưa đủ cơ sở đổ lỗi vô tuyến |

Các nhóm có thể chồng nhau. Hãy ghi **thông báo nguyên văn** ở client, timestamp UTC, hệ điều hành/driver, SSID/BSSID và cả thời điểm kết nối thành công gần nhất.

## 2. Chọn đúng băng tần: 2,4 GHz, 5 GHz và 6 GHz

Mỗi băng tần có đặc điểm quy hoạch kênh, suy hao và khả năng tương thích khác nhau. Mạng đời mới thường phát cùng một tên SSID ở nhiều băng tần; **SSID không xác định duy nhất băng tần**. Phải đọc kênh/tần số và BSSID mà client thực sự kết nối.

| Đặc điểm | 2,4 GHz | 5 GHz | 6 GHz |
| --- | --- | --- | --- |
| Khả năng xuyên/đi qua vật cản khi các điều kiện khác tương đương | Thường thuận lợi hơn về suy hao đường truyền | Thường suy hao lớn hơn 2,4 GHz | Thường suy hao lớn hơn 5 GHz một chút ở cùng điều kiện |
| Không gian kênh | Hạn chế, dễ chồng lấn trong khu đông AP | Nhiều kênh hơn, phụ thuộc vùng và DFS | Nhiều kênh rộng ở nơi cho phép, phụ thuộc quy định quốc gia |
| Thiết bị hỗ trợ | Rất phổ biến, kể cả IoT cũ | Phổ biến ở laptop/điện thoại hiện đại | Yêu cầu phần cứng, hệ điều hành và AP hỗ trợ Wi-Fi 6E/7 phù hợp |
| Rủi ro thường gặp | Nhiễu Bluetooth, thiết bị 2,4 GHz, AP đồng kênh/chồng kênh | DFS, roaming và suy hao qua nhiều tường | Vùng phủ giảm qua vật cản, thiết bị cũ không hỗ trợ, giới hạn quy định |
| Cách dùng điển hình | Thiết bị cũ/IoT và vị trí khó phủ sóng | Thiết bị cần hiệu năng và độ ổn định ở khu có phủ sóng phù hợp | Thiết bị tương thích trong vùng phủ được thiết kế đủ mật độ |

Băng tần cao hơn **không đồng nghĩa luôn nhanh hơn**. Tốc độ thực tế còn phụ thuộc chuẩn Wi-Fi, số luồng MIMO, độ rộng kênh, SNR, khả năng AP/client, mật độ thiết bị, scheduler, nhiễu, backhaul và tải của ứng dụng.

### 2.1. Các điều kiện để client dùng được 6 GHz

Một thiết bị “hỗ trợ Wi-Fi 6” (802.11ax) **không mặc định** hỗ trợ 6 GHz: Wi-Fi 6 có thể chỉ hoạt động ở 2,4/5 GHz. Cần kiểm tra thiết bị có Wi-Fi 6E hoặc Wi-Fi 7 với phần cứng radio 6 GHz tương ứng, hệ điều hành/driver, cấu hình AP và **quy định phổ tần tại quốc gia triển khai**.

Mạng 6 GHz có các yêu cầu và cách triển khai bảo mật khác với nhiều mạng 2,4/5 GHz cũ; thiết bị/SSID cần tương thích với phương thức bảo mật được triển khai, thường là WPA3 hoặc cơ chế phù hợp tiêu chuẩn hiện hành. Nếu máy không thấy BSSID 6 GHz, đừng tự kết luận AP không phát sóng trước khi xác nhận các điều kiện này.

### 2.2. Suy hao đường truyền và cách suy luận

Trong mô hình **không gian tự do**, khi giữ nguyên tần số và các điều kiện khác, **gấp đôi khoảng cách làm tăng suy hao xấp xỉ 6 dB**. Đây là công thức tham chiếu, **không phải** quy luật chính xác trong văn phòng nhiều tường, nơi có phản xạ, hấp thụ, nhiễu đa đường, công suất khác nhau và công nghệ beamforming.

Với cùng khoảng cách và các điều kiện lý tưởng, tần số cao hơn thường có suy hao không gian tự do lớn hơn. Nhưng không nên dựa vào con số suy hao để khẳng định 5 GHz luôn yếu hơn 2,4 GHz ở mọi vị trí: hai radio có thể dùng công suất phát, anten, công nghệ PHY và mật độ AP khác nhau.

**Không đổi hàng loạt thiết bị từ 5 GHz sang 2,4 GHz chỉ vì một góc phòng mất sóng.** Việc dồn nhiều client sang băng 2,4 GHz đang đông có thể làm hiệu năng tổng thể giảm dù chỉ số RSSI tăng.

## 3. Kênh Wi-Fi: trùng kênh, chồng lấn và bề rộng kênh

Kênh xác định phần phổ tần mà radio dùng. Hai AP phát cùng băng tần nhưng có thể cùng kênh, dùng các kênh chồng lấn hoặc tách nhau đủ để ít gây ảnh hưởng. Đánh giá cần dựa trên **băng tần, tâm kênh, bề rộng kênh, khoảng phủ sóng và mức sử dụng airtime**.

### 3.1. Kênh 2,4 GHz

Ở khu vực cho phép dùng các kênh 1–11, với độ rộng 20 MHz, cách bố trí **1/6/11** thường được dùng để hạn chế chồng lấn giữa các cell gần nhau. Đây **không phải danh sách hợp lệ toàn cầu**: số kênh được cấp phép phụ thuộc quốc gia và thiết bị. Những cấu hình dùng kênh khác hoặc 40 MHz tại 2,4 GHz cần đánh giá nhiễu và quy định riêng.

Ví dụ **sơ đồ minh họa**, ba AP có vùng phủ chồng nhau:

~~~text
AP-A: 2,4 GHz kênh 1      AP-B: 2,4 GHz kênh 6      AP-C: 2,4 GHz kênh 11
          ~~~~~                   ~~~~~                      ~~~~~
          Phủ sóng                Phủ sóng                   Phủ sóng

Nếu AP-A và AP-B cùng phát kênh 1 ở vùng phủ chồng nhau,
client phải chia sẻ thời gian truy cập môi trường vô tuyến.
~~~

**Cùng kênh (co-channel)** không nhất thiết là lỗi cấu hình: các thiết bị Wi-Fi thường chia sẻ môi trường theo cơ chế truy cập kênh. Khi nhiều thiết bị hoạt động trong vùng có thể nghe thấy nhau, airtime bị chia sẻ, làm giảm thông lượng khả dụng và tăng thời gian chờ. **Chồng lấn kênh (adjacent/overlapping-channel)** cũng có thể làm nhiễu mà các hệ thống không phối hợp truy cập tốt; thường khó hơn trong môi trường quá đông.

Đổi kênh sang một giá trị đang ít AP hơn **chưa chắc tốt hơn** nếu khu đó có tải airtime cao, tín hiệu từ hàng xóm mạnh hoặc nhiễu ngoài Wi-Fi. Cần khảo sát ở vị trí của client và nhiều thời điểm.

### 3.2. Độ rộng 20/40/80/160 MHz và hơn nữa

Độ rộng kênh lớn hơn có thể hỗ trợ tốc độ PHY cao hơn **khi SNR đủ tốt, thiết bị tương thích và phổ tần sạch**. Đổi lại, nó chiếm nhiều phổ hơn, giảm số kênh độc lập có thể quy hoạch, tăng nguy cơ gặp nhiễu hoặc chiếm kênh trong vùng AP dày đặc.

- **2,4 GHz:** thường ưu tiên **20 MHz** trong môi trường nhiều AP/thiết bị để hạn chế chồng lấn.
- **5 GHz:** cân nhắc 20/40/80/160 MHz theo mật độ cell, nhu cầu và phổ được phép. Không mặc định 80 MHz luôn tốt hơn 40 MHz.
- **6 GHz:** có thể triển khai kênh rộng hơn khi thiết bị và quy định cho phép; vẫn cần đo airtime, độ phủ và khả năng tương thích. Wi-Fi 7 có cơ chế và bề rộng kênh riêng trên phần cứng hỗ trợ.

**Tốc độ liên kết (link/PHY rate) không phải thông lượng ứng dụng.** Frame điều khiển, retransmission, tranh chấp môi trường, overhead bảo mật/protocol và các bên sử dụng cùng kênh làm thông lượng có ích thường thấp hơn nhiều.

### 3.3. DFS ở một số kênh 5 GHz

Một số kênh 5 GHz chịu quy định **Dynamic Frequency Selection (DFS)** để tránh gây nhiễu hệ thống radar. AP có thể phải quan sát kênh trước khi phát, hoặc **đổi kênh khi phát hiện radar** theo yêu cầu quy định. Khi đó client có thể thấy SSID/BSSID tạm biến mất, ngắt kết nối hoặc roaming.

Các dấu hiệu cần ghi:

- Log AP/controller có sự kiện DFS/radar, channel availability check hoặc chuyển kênh.
- Thời điểm đổi kênh có khớp với lúc client mất kết nối không.
- AP đang dùng kênh nào trước/sau, client có hỗ trợ các kênh đó và regulatory domain phù hợp không.

**Không tắt DFS hoặc phát trên kênh bị hạn chế để xử lý lỗi.** Nếu giả thuyết DFS được củng cố, chọn phương án kênh được phép và kiểm chứng vùng phủ/tải trong quy trình cấu hình của đơn vị.

## 4. Các số đo có giá trị: RSSI, SNR, nhiễu và airtime

### 4.1. RSSI và dBm

**RSSI** thể hiện mức tín hiệu nhận theo cách đo của phần cứng/driver. Công cụ có thể hiển thị công suất nhận **dBm**, RSSI dạng số hoặc **phần trăm signal quality** do hệ điều hành quy đổi. Không được lấy phần trăm rồi coi tương đương dBm trên mọi thiết bị.

Với dBm, số ít âm hơn thường là tín hiệu mạnh hơn:

~~~text
-45 dBm mạnh hơn -65 dBm
-65 dBm mạnh hơn -80 dBm
~~~

Giá trị dBm thường được hiển thị dưới dạng số âm vì công suất nhận thấp hơn 1 mW. Tuy nhiên, mức “đủ dùng” khác nhau theo ứng dụng thoại/video, độ rộng kênh, chuẩn PHY, noise floor, anten và môi trường.

Bảng sau là **gợi ý nhận diện xu hướng**, không phải ngưỡng SLA áp dụng cho mọi mạng:

| RSSI tham khảo | Diễn giải sơ bộ | Điều phải kiểm tra thêm |
| --- | --- | --- |
| Khoảng −50 đến −60 dBm | Thường khá mạnh ở nhiều môi trường | SNR, airtime, retry, uplink/AP backhaul |
| Khoảng −65 đến −70 dBm | Có thể phù hợp nhiều tác vụ nếu SNR và tải tốt | Lưu lượng thoại/video, roaming, packet loss |
| Khoảng −75 đến −80 dBm | Cần xem nguy cơ giảm tốc độ hoặc thiếu ổn định | SNR, modulation/rate, retry và vị trí |
| Thấp hơn khoảng −80 dBm | Có thể thiếu biên độ tín hiệu cho nhiều ứng dụng | Vật cản, khả năng client, AP thay thế gần hơn |

**Không tối ưu dựa trên RSSI đơn lẻ.** Một client ở −55 dBm có thể chậm vì kênh quá đông; một client ở −70 dBm vẫn hoạt động ổn nếu SNR tốt và môi trường ít tải.

### 4.2. SNR và noise floor

**Signal-to-Noise Ratio (SNR)** được biểu diễn bằng dB. Nếu có phép đo công suất tín hiệu và noise floor phù hợp tại cùng bộ thu/kênh, có thể hình dung gần đúng:

~~~text
SNR (dB) ≈ RSSI (dBm) − Noise floor (dBm)

Ví dụ A: RSSI −58 dBm; noise floor −92 dBm → SNR xấp xỉ 34 dB
Ví dụ B: RSSI −76 dBm; noise floor −89 dBm → SNR xấp xỉ 13 dB
~~~

Ví dụ A có biên độ lớn hơn để giải mã tín hiệu so với B, nhưng tốc độ thực còn phụ thuộc fading, retransmission, điều chế/mã hóa, interference theo thời gian và tải. **Noise floor do driver/AP báo có thể thiếu chính xác hoặc không cùng phương pháp đo**, nên không so tuyệt đối giữa hai thiết bị không tương đương.

Một số công cụ không cung cấp SNR hoặc công suất nhiễu. Khi đó có thể dựa vào chỉ số khác như retry rate, PHY rate biến động, airtime/channel utilization, log AP, throughput có giới hạn và packet loss.

### 4.3. Channel utilization, airtime và retry

| Chỉ số | Câu hỏi trả lời được | Giới hạn |
| --- | --- | --- |
| **Channel utilization / busy time** | Radio cảm nhận kênh bận trong tỷ lệ thời gian nào? | Có thể bao gồm Wi-Fi khác, nhiễu hoặc busy time; cách đo tùy AP |
| **Airtime theo client/SSID** | Ai đang dùng nhiều thời gian phát/nhận trên kênh? | Khác với số byte truyền; client tốc độ thấp có thể chiếm airtime lớn |
| **Retry / retransmission** | Có frame cần gửi lại thường xuyên không? | Có thể do tín hiệu yếu, tranh chấp, interference, hidden node hoặc driver |
| **MCS/PHY rate** | Radio chọn kiểu điều chế, mã hóa và tốc độ nào? | Không bằng throughput TCP/HTTP và có thể khác ở uplink/downlink |
| **Disassociation/roaming log** | Client rời AP hoặc chuyển BSSID lúc nào, vì lý do gì? | AP chỉ thấy một phía; cần log client để đối chiếu |
| **Latency/loss tới gateway** | Đường đến gateway đang trễ/loss đến đâu? | Gồm radio, AP và đường tới gateway; ICMP có thể bị giới hạn ưu tiên |

Ví dụ: một cuộc họp có 50 máy khách cùng băng 2,4 GHz, RSSI từng máy khá mạnh nhưng tải airtime gần bão hòa. Triệu chứng là chậm theo giờ họp. Đây là gợi ý **nghẽn môi trường chia sẻ**; chưa đủ chỉ định tăng công suất phát. Cần đọc phân bố client theo radio, retry, channel utilization, thời điểm và một phép đo mạng có kiểm soát.

## 5. Khoảng cách và vật cản: khảo sát thay vì ước lượng

### 5.1. Những vật cản thường ảnh hưởng

| Điều kiện thực tế | Ảnh hưởng có thể xảy ra | Cách kiểm chứng |
| --- | --- | --- |
| Tường gạch, vách thạch cao nhiều lớp | Làm suy giảm, phản xạ hoặc đổi đường truyền sóng | So RSSI/SNR/retry hai phía vách ở cùng BSSID/kênh |
| Bê tông cốt thép, sàn nhiều tầng | Suy hao đáng kể; nhiều tín hiệu phản xạ | Đo thực tại vị trí sử dụng, không chỉ xem sơ đồ tầng |
| Kính có lớp phủ kim loại, cửa chống cháy, tủ kim loại | Có thể chắn/phản xạ mạnh | Đo trước/sau vật cản; không ước lượng chỉ từ màu sắc vật liệu |
| Nước, bể cá, cơ thể người, đám đông | Có thể hấp thụ/làm thay đổi đường đi, nhất là khi che chắn trực tiếp | Đối chiếu khu vắng/khu đông theo cùng thời điểm tải |
| Nội thất, thang máy, trục kỹ thuật | Tạo vùng khuất sóng, phản xạ và multipath | Khảo sát nhiều điểm ở độ cao sử dụng thiết bị |
| Lò vi sóng, thiết bị 2,4 GHz, Bluetooth, thiết bị công nghiệp | Có thể tạo nhiễu cùng/tiếp giáp phổ sử dụng | Xem busy time/ảnh hưởng theo thời điểm; dùng spectrum analyzer nếu được phép |

**Không gán một số dB suy hao cố định cho mọi bức tường.** Cùng gọi là “tường bê tông”, nhưng độ dày, cốt thép, ẩm, góc tới và vị trí anten có thể tạo kết quả khác biệt lớn.

Wi-Fi còn chịu ảnh hưởng **đa đường (multipath)** và fading: di chuyển máy chỉ vài chục centimet, quay hướng laptop, đóng cửa kim loại hoặc thay số người trong phòng có thể đổi kết quả. Vì vậy cần đo tại **vị trí người dùng thực sự làm việc** và lặp lại một số lần nhỏ có kiểm soát.

### 5.2. Phương pháp khảo sát theo các điểm đo

Chọn tối thiểu ba vị trí dựa trên đường đi sử dụng thực tế:

~~~text
AP -- V1: gần AP, ít vật cản
       |
       +-- V2: phòng bên cạnh, qua một vách
       |
       +-- V3: góc làm việc xa, qua hai vách và khu có thiết bị điện
~~~

Tại mỗi vị trí ghi **tọa độ/khu vực tương đối và chiều cao sử dụng**, ví dụ “V3, bàn làm việc sát tủ kim loại, cách AP theo đường thẳng 12 m”. Không dựa vào khoảng cách nếu chưa tính tường/sàn/thiết bị.

Mẫu đo cùng client, cùng SSID, cùng phương thức thử:

| Vị trí | BSSID/kênh | RSSI | SNR nếu có | Retry/airtime | Ping gateway | Tải dịch vụ |
| --- | --- | ---: | ---: | --- | --- | --- |
| V1 gần AP | AP-A / kênh 36 | −52 dBm | 33 dB | Ít retry, kênh còn rảnh | Ổn định | Ổn định |
| V2 sau một vách | AP-A / kênh 36 | −67 dBm | 22 dB | Retry cao hơn | Có jitter | Có lúc chậm |
| V3 sau hai vách | AP-A / kênh 36 | −79 dBm | 11 dB | Retry tăng mạnh | Có packet loss | Thường timeout |

**Dữ liệu hoàn toàn minh họa**; không coi ba điểm là chuẩn thiết kế. Nếu V3 đã roaming sang **AP-B/kênh khác**, kết quả không còn là phép so chỉ riêng khoảng cách từ AP-A; ghi rõ thay đổi BSSID và kiểm tra roaming.

### 5.3. Nhìn cả chiều phát của client

AP có công suất/anten tốt và client thấy RSSI mạnh **không chứng minh uplink từ client tới AP mạnh tương đương**. Điện thoại, thiết bị IoT hoặc laptop ở chế độ tiết kiệm năng lượng có công suất phát, số anten và khả năng thu phát khác AP. Với kết nối chập chờn, nên so **RSSI của client do AP đo**, retry uplink/downlink và log AP khi có, tránh chỉ dùng cột sóng trên điện thoại.

## 6. Thu bằng chứng bằng công cụ trên client và AP

Các lệnh dưới đây ưu tiên **đọc trạng thái hiện có**. Chọn đúng tên interface, SSID/BSSID và quyền truy cập; đừng thay đổi cấu hình hoặc chạy quét liên tục khi mạng đang quá tải.

### 6.1. Windows

Mở Command Prompt hoặc PowerShell:

~~~powershell
# Đọc thông tin kết nối Wi-Fi hiện tại
netsh wlan show interfaces

# Liệt kê mạng/BSSID nhìn thấy tại thời điểm quét.
# Có thể phát sinh thao tác scan, nên dùng có giới hạn.
netsh wlan show networks mode=bssid

# Kiểm tra IP, gateway và DNS sau khi đã nối Wi-Fi
Get-NetIPConfiguration
~~~

Trong đầu ra `netsh wlan show interfaces`, tìm SSID, BSSID, radio type, channel, nhận định signal, tốc độ receive/transmit và trạng thái connected. Tên trường thay đổi theo bản Windows/driver. **Signal thường là phần trăm**; không chuyển tùy tiện thành dBm. BSSID là MAC nhận diện một BSS/radio, giúp nhận ra client có đang kết nối AP dự kiến hay không.

### 6.2. Linux

Trước tiên tìm tên giao diện Wi-Fi thực:

~~~bash
iw dev
ip -br link
~~~

Giả sử giao diện là `wlan0`:

~~~bash
# Kết nối hiện tại: BSSID, SSID, tần số, signal, tx bitrate nếu driver cung cấp.
iw dev wlan0 link

# Xem kết nối và IPv4 hiện có mà không đổi cấu hình.
ip -4 address show dev wlan0
ip -4 route

# Đọc regdomain đang áp dụng; không thay đổi quốc gia/regdomain.
iw reg get

# Nếu dùng NetworkManager, xem thông tin thiết bị.
nmcli device show wlan0
~~~

`iw dev wlan0 link` không chắc có noise floor hoặc retry; thông số khả dụng phụ thuộc chipset/driver. Nếu cần danh sách BSSID khác, `nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY device wifi list ifname wlan0` có thể dùng, nhưng scan/cached results tùy NetworkManager; ghi rõ thời điểm và hạn chế quét lặp.

Không dùng lệnh đổi regulatory domain, chỉnh Tx power hoặc chuyển card sang monitor mode trên máy đang phục vụ người dùng chỉ để lấy số liệu. Bật monitor mode có thể khiến kết nối bình thường gián đoạn ở một số thiết bị.

### 6.3. AP và bộ điều khiển Wi-Fi

Tùy hãng, tìm các thông tin tương đương:

- **Client association history:** SSID/BSSID, AP, kênh, băng tần, thời gian association, roaming, lần ngắt, reason code.
- **Radio statistics:** channel utilization, airtime, retry, PHY/MCS, noise floor, channel change, công suất và bandwidth đang dùng.
- **RF events:** DFS/radar, lỗi radio, tự động chọn kênh/công suất, mất backhaul hoặc AP reboot.
- **Security:** authentication/802.1X, policy, client isolation và DHCP snooping nếu thiết bị ghi nhận.
- **Uplink:** AP Ethernet interface và switch port, backhaul mesh, lỗi/CRC/uplink congestion.

Một BSSID trong log AP có thể không trùng BSSID người dùng đang nhìn sau khi roaming hoặc AP tự đổi radio; ghép theo **MAC/client ID phù hợp, thời điểm UTC và BSSID cụ thể**, đồng thời bảo vệ dữ liệu định danh theo chính sách tổ chức.

### 6.4. Đo chất lượng đường đi mà không làm quá tải

Sau khi có dữ liệu vô tuyến, thử một số lượng gói nhỏ tới gateway và một endpoint nội bộ đọc an toàn. Ví dụ:

~~~powershell
# Windows: không chạy vòng ping vô hạn
ping -n 5 -w 1000 192.168.10.1
~~~

~~~bash
# Linux: giới hạn 5 request và timeout từng request.
ping -c 5 -W 1 192.168.10.1
~~~

**Đọc đúng:** ICMP bị chặn hoặc rate-limit có thể tạo ping timeout dù TCP ứng dụng hoạt động. Nếu chỉ ping gateway, kết quả bao gồm wireless và AP→gateway; không cô lập hoàn toàn nhiễu vô tuyến. Thử thêm kết nối đến điểm nội bộ gần AP/gateway nếu được phép; so với Ethernet hoặc vị trí gần AP để nhận biết phần thay đổi.

**Không chạy speed test liên tiếp trên mạng sản xuất đang nghẽn**. Đo throughput chủ động tiêu thụ airtime và có thể ảnh hưởng cuộc gọi của người khác; khi cần phải xác định thời lượng, tải tối đa, điểm đo và giờ thực hiện.

## 7. Đọc kết quả theo từng loại nguyên nhân

| Nhóm nguyên nhân | Dấu hiệu thường thấy | Bằng chứng cần bổ sung trước kết luận |
| --- | --- | --- |
| **Khoảng cách / vật cản** | RSSI/SNR xấu đi khi đi xa hoặc qua vách, retry tăng, vùng lỗi cố định theo vị trí | Đo cùng client/BSSID, so gần-xa, ghi vật cản và client khác |
| **Kênh quá đông** | RSSI tương đối tốt nhưng channel utilization/airtime cao, latency tăng vào giờ cao điểm | AP radio stats theo thời điểm, client load, các BSSID xung quanh |
| **Nhiễu ngoài Wi-Fi** | Busy time tăng đột biến hoặc mất gói theo thời điểm, không tương ứng tải Wi-Fi đã biết | Log RF/spectrum analyzer đúng băng tần khi được phép; đối chiếu sự kiện |
| **DFS / tự đổi kênh** | Client mất BSSID hoặc roaming ngay lúc AP chuyển kênh | Log DFS/channel change, kênh trước/sau và thời gian |
| **Roaming / sticky client** | Client ở xa nhưng giữ BSSID cũ, hoặc đổi BSSID thường xuyên làm gián đoạn ứng dụng | Lịch sử association, RSSI của AP mới/cũ và log client |
| **Thiết bị không hỗ trợ băng tần** | Không thấy BSSID 5/6 GHz dù AP phát; máy khác nhìn thấy | Model radio/driver, khả năng band/channel và regulatory domain |
| **AP backhaul/uplink lỗi** | Nhiều client gần AP, RSSI tốt vẫn chậm; cùng AP có vấn đề | Link/counter uplink, switch, mesh backhaul, gateway, AP CPU |
| **DHCP/DNS/ứng dụng** | RSSI/retry bình thường, nhưng không lấy được IP hoặc tên miền không phân giải | DHCP lease/log, route, DNS response, TCP/TLS/HTTP, request ID |

Lưu ý **tương quan không tự chứng minh nguyên nhân**: nhiều client báo lỗi ở phòng cuối hành lang và RSSI thấp là một dấu hiệu mạnh, nhưng vẫn phải xét AP uplink, roaming, client driver, VPN và giờ tải cao.

## 8. Quy trình khoanh vùng theo thứ tự ít tác động

### Bước 1 — Khóa bối cảnh sự cố

Ghi người dùng/thiết bị, SSID, BSSID, vị trí, thời gian UTC, băng tần/kênh, AP/controller, ứng dụng gặp lỗi, độ thường xuyên, phiên bản driver và các vùng **không gặp lỗi**. Nếu thiết bị dùng VPN, captive portal hoặc proxy, ghi rõ.

### Bước 2 — Giữ hiện trạng

Trước khi đổi AP, band steering, kênh, công suất, độ rộng hoặc thêm mesh node, thu trạng thái radio/association, channel plan, log chuyển kênh, retry/airtime và cấu hình hiệu lực. Chụp ảnh sơ đồ AP/vật cản và lưu kết quả các lần đo được cho phép.

### Bước 3 — Kiểm tra client đã nối BSSID nào

Không chỉ ghi “SSID Office”. Một SSID có thể do nhiều AP phát trên nhiều băng tần. Ghi BSSID/frequency/channel và kiểm tra client có roaming giữa các AP tại thời điểm lỗi không. Nhãn SSID giống nhau không bảo đảm cùng VLAN hay chính sách.

### Bước 4 — Đo ở hai hoặc ba vị trí đối chứng

Cùng thiết bị, cùng hoạt động kiểm tra có tải thấp; ghi RSSI/SNR/retry, BSSID, band, channel, latency và ứng dụng. Đảm bảo so với vị trí gần AP hoặc máy khác không lỗi. Khi BSSID thay đổi, ghi đây là phép thử khác điều kiện và phân tích riêng roaming.

### Bước 5 — Tách radio với uplink và dịch vụ

Nếu V1 gần AP cũng chậm trong khi RSSI/SNR tốt, kiểm tra **airtime/kênh**, AP CPU, backhaul/uplink và DHCP/DNS/gateway. Nếu chỉ V3 xa AP chậm, mạnh dạn ưu tiên giả thuyết vùng phủ/vật cản nhưng vẫn dùng số đo radio và đối chứng để xác nhận.

### Bước 6 — Chọn một phép thử phân biệt giả thuyết

Ví dụ nghi nhiễu đồng kênh và nghi AP uplink chậm:

- Xem airtime/radio retry trong giờ lỗi và giờ bình thường.
- So vài máy ở cùng AP nhưng khác khoảng cách, hoặc một đường Ethernet được phép tới cùng mạng nội bộ.
- Nếu radio stats ổn nhưng AP uplink có lỗi/CRC, giả thuyết lỗi upstream được củng cố; đổi kênh không phải bước đầu phù hợp.

### Bước 7 — Đề xuất thay đổi có phạm vi và kiểm chứng

Các lựa chọn **có thể** gồm bố trí lại AP, bổ sung AP khi khảo sát phủ sóng, chọn kênh được phép ít bận, điều chỉnh channel width, thiết kế band steering, sửa mesh backhaul hoặc khắc phục uplink. **Không mặc định** tăng công suất phát hay bật kênh rộng là giải pháp: có thể tăng nhiễu đồng kênh và tạo kết nối uplink yếu.

Trước thay đổi ghi cấu hình cũ, lịch áp dụng, thiết bị chịu tác động, điều kiện dừng, cách khôi phục và metric so sánh. Thay **một yếu tố tại một thời điểm nếu có thể**, giữ điều kiện đối chứng.

## 9. Các tình huống thực hành

### Tình huống A — Khu vực cuối hành lang bị chậm

**Bối cảnh:** người dùng ở đầu hành lang làm việc ổn; ba bàn cuối hành lang thấy Wi-Fi “đủ vạch” nhưng video call giật.

Dữ liệu **minh họa**:

~~~text
V1, gần AP-A:     BSSID A, 5 GHz kênh 44, RSSI -53 dBm, SNR 31 dB,
                  retry thấp, ping gateway ổn định
V3, cuối hành lang: BSSID A, 5 GHz kênh 44, RSSI -79 dBm, SNR 12 dB,
                   retry cao, ping gateway có jitter/loss
~~~

**Quan sát:** trên cùng BSSID và thời điểm kiểm tra, tín hiệu giảm và retry tăng ở vị trí xa qua nhiều vách. **Giả thuyết ưu tiên:** phủ sóng hoặc vật cản làm chất lượng 5 GHz tại V3 kém. **Chưa kết luận:** AP hỏng hoặc kênh 44 luôn sai.

**Phép thử tiếp:** đo thêm ngay bên kia các vách, xem client khác ở V3, log radio uplink/downlink. Có thể cân nhắc bố trí AP gần người dùng nếu khảo sát xác nhận vùng phủ kém; không ép tất cả máy xuống 2,4 GHz mà chưa xem tải băng đó.

### Tình huống B — RSSI mạnh nhưng truy cập rất chậm giờ cao điểm

~~~text
12:00–13:00:
  RSSI client: -55 đến -62 dBm
  Channel utilization: cao trong phần lớn chu kỳ đo
  Retry tăng, thời gian chờ truy cập kênh tăng
  Nhiều AP và client cùng băng/kênh trong vùng gần nhau
22:00:
  RSSI tương tự, channel utilization giảm
  Tác vụ mạng ổn định
~~~

**Diễn giải:** tín hiệu không phải vấn đề duy nhất; chứng cứ phù hợp với thiếu airtime/kênh đông. **Chưa xác nhận:** thủ phạm là AP nào hoặc cứ đổi kênh là hết. Cần đối chiếu lưu lượng từng radio, BSSID lân cận, nhiễu ngoài Wi-Fi và số client đang hoạt động. Cân nhắc quy hoạch lại kênh và channel width theo thiết kế phủ sóng, đo lại cả giờ thấp điểm và cao điểm.

### Tình huống C — Laptop mất Wi-Fi định kỳ trên kênh DFS

AP báo:

~~~text
09:17:00  Radio 5 GHz: phát hiện sự kiện DFS, bắt đầu chuyển kênh
09:17:03  Client rời BSSID A; quét và kết nối lại BSSID khác
09:17:08  Client kết nối lại, ứng dụng được khôi phục
~~~

**Quan sát:** thời gian rớt của client trùng sự kiện DFS trên AP. **Giả thuyết:** chuyển kênh góp phần làm mất kết nối. Cần kiểm tra log AP/client, kênh cũ/mới, hỗ trợ client và quy định vùng. Việc di chuyển sang kênh không phải DFS **chỉ thực hiện nếu được phép theo quy hoạch và không vi phạm phổ tần**; sau đó theo dõi số lần gián đoạn và tải kênh mới.

### Tình huống D — Điện thoại thấy SSID nhưng máy IoT không thấy 5/6 GHz

Một điện thoại thấy mạng 5 GHz/6 GHz, nhưng cảm biến IoT chỉ có radio 2,4 GHz.

**Kết luận đúng:** cảm biến có thể không hỗ trợ băng tần của BSSID đó. Kiểm tra model, chuẩn bảo mật, kênh hợp lệ, SSID quảng bá trên 2,4 GHz và thiết kế VLAN/IoT. **Không kết luận AP hỏng** chỉ vì hai client nhìn thấy danh sách SSID khác nhau.

### Tình huống E — Tín hiệu tốt nhưng mesh backhaul yếu

Hai laptop kết nối cùng mesh node, RSSI khoảng −55 dBm và retry radio access thấp; cả hai truy cập Internet chậm. Mesh controller lại ghi backhaul tới node gốc có RSSI thấp, retransmission cao hoặc sử dụng cùng kênh quá tải.

**Hướng điều tra:** client-to-node có thể khỏe nhưng đường **node → root AP** đang giới hạn tốc độ. Kiểm tra vị trí node, các vật cản trên tuyến backhaul, radio backhaul, uplink Ethernet nếu có và kết quả một phép thử nội bộ có giới hạn. Việc thêm node phía sau một tuyến backhaul yếu có thể không giúp ích; cần xem thiết kế toàn tuyến.

### Tình huống F — Wi-Fi mạnh nhưng chỉ một dịch vụ HTTPS lỗi

Client ghi SSID/BSSID và radio ổn định; ping gateway/lưu lượng nội bộ bình thường; cURL đến dịch vụ có lỗi tên chứng chỉ TLS hoặc HTTP 503.

**Kết luận có giới hạn:** bằng chứng hiện tại ưu tiên kiểm tra TLS/HTTP, gateway, proxy hoặc backend; lỗi Wi-Fi không được chứng minh. Lưu exit code, HTTP status, thông điệp gốc, request ID và timestamp; tránh đổi kênh Wi-Fi để xử lý lỗi chứng chỉ hoặc HTTP 503.

## 10. Biên bản đo và cách trình bày kết luận

~~~text
Incident ID:
Thời gian UTC và khoảng thời gian ảnh hưởng:
Client: model, OS/driver, radio capability:
SSID và BSSID thực sự kết nối:
AP/controller, vị trí và mã radio:
Band, frequency/channel, channel width, DFS event:
Vị trí phép đo (V1/V2/V3), khoảng cách, vật cản:
RSSI (đơn vị), noise floor, SNR nếu có; cách công cụ báo:
Tx/Rx PHY rate, MCS, retries, airtime/channel utilization:
Client count, tải radio và thời điểm đo:
Roaming/association/disassociation, reason code:
IP/gateway/DNS/SSID VLAN:
Ping/latency/loss có giới hạn tới gateway/nội bộ:
Tình trạng AP uplink/mesh backhaul:
Thông báo lỗi gốc của ứng dụng, HTTP status/exit code:
Quan sát E1/E2/E3 và nguồn:
Giả thuyết H1/H2; điều ủng hộ và phản bác:
Phép thử đối chứng và giới hạn tác động:
Thay đổi (nếu có), cấu hình cũ, rollback:
Số đo trước/sau với cùng điều kiện:
Kết luận trong phạm vi chứng cứ / bước tiếp:
~~~

Ví dụ một kết luận có thể kiểm chứng:

> “Tại bàn V3 từ 02:10 đến 02:20 UTC, client kết nối BSSID A trên 5 GHz kênh 44, RSSI khoảng −79 dBm và retry tăng trong khi V1 gần AP đạt −53 dBm, retry thấp. Khi chuyển cùng client về V1, mất gói tới gateway giảm. Dữ kiện ủng hộ giả thuyết suy hao trên tuyến vô tuyến đến V3; cần đối chiếu radio utilization và các client khác trước khi quyết định thay vị trí AP.”

Tránh ghi “AP chắc chắn hỏng”, “kênh 5 GHz bị lỗi” hoặc “đổi tất cả sang 2,4 GHz là xong” khi chưa có đối chứng và kế hoạch đánh giá.

## 11. Bài tập tự đánh giá và đáp án

### Bài 1 — 5 GHz có luôn tốt hơn 2,4 GHz?

Một người dùng ở phòng sát AP có 5 GHz nhanh hơn; người khác ở phía sau hai tường thấy 5 GHz giảm tín hiệu, 2,4 GHz lại ổn hơn. Đâu là kết luận đúng?

**Đáp án:** hai kết quả có thể đồng thời đúng. 5 GHz có nhiều lựa chọn kênh và thường ít đông hơn 2,4 GHz, nhưng suy hao qua khoảng cách/vật cản thường cao hơn ở điều kiện tương đương. Cần đo RSSI/SNR, retry, airtime và mức sử dụng thực tế ở từng vị trí; không chọn băng tần chỉ dựa vào tên hoặc tốc độ lý thuyết.

### Bài 2 — RSSI −55 dBm nhưng chậm

RSSI khoảng −55 dBm, SNR cao, nhưng chậm vào 12:00–13:00 và radio thống kê channel busy gần như liên tục. Ưu tiên giả thuyết nào?

**Đáp án:** nghẽn airtime/kênh đông hoặc nhiễu theo thời điểm có cơ sở hơn “sóng yếu”. Thu radio utilization, client count, retry, tải backhaul và đối chứng vào giờ thấp điểm. RSSI mạnh không bảo đảm có airtime rảnh để truyền.

### Bài 3 — Tăng độ rộng từ 40 lên 80 MHz

Một AP 5 GHz ở tầng văn phòng đông AP. Nhân viên đề xuất đổi 40 MHz thành 80 MHz để “tăng gấp đôi tốc độ thực”. Có đúng không?

**Đáp án:** không có bảo đảm như vậy. Kênh rộng có thể tăng PHY rate trong môi trường sạch, nhưng chiếm nhiều phổ, giảm số kênh tái sử dụng và có thể tăng nhiễu/tranh chấp. Phải kiểm tra quy hoạch, mức bận kênh, SNR và năng lực client; thử canary có kiểm soát nếu được phép rồi so throughput/latency/airtime trước-sau.

### Bài 4 — Máy không thấy BSSID 6 GHz

Laptop hỗ trợ Wi-Fi 6 trên 2,4/5 GHz nhưng không thấy mạng 6 GHz; điện thoại đời mới thấy. Cần làm gì?

**Đáp án:** xác minh laptop có phần cứng **6 GHz** thực sự (Wi-Fi 6E/7 phù hợp), driver/OS, chính sách bảo mật, regulatory và kênh AP; Wi-Fi 6 thông thường không đảm bảo có 6 GHz. Không tự đổi quốc gia/regulatory domain để hiện kênh.

### Bài 5 — Hai laptop cùng SSID, một máy chậm

Laptop A ở −57 dBm trên BSSID A, laptop B ở −76 dBm trên BSSID B; cả hai hiện SSID “Office”. Được phép kết luận một AP hỏng không?

**Đáp án:** chưa. Cùng SSID nhưng khác BSSID, vị trí, băng tần và có thể khác channel/backhaul. Thu thời điểm, khoảng cách, channel utilization, retry, link speed và uplink từng AP; dùng phép thử đối chứng cùng vị trí hoặc một client ở nhiều vị trí nếu phù hợp.

### Bài 6 — Ping tốt nhưng HTTP 503

Laptop ở gần AP, radio ổn định, gateway trả lời tốt; API báo HTTP 503. Bước tiếp theo nên là gì?

**Đáp án:** đọc phản hồi HTTP, proxy/gateway và backend theo request ID, thời gian UTC, tình trạng dịch vụ. HTTP 503 là phản hồi ở tầng HTTP; không nên tự kết luận do kênh Wi-Fi. Wi-Fi vẫn có thể ảnh hưởng độ trễ chung, nhưng chưa có bằng chứng là nguyên nhân chính.

## 12. Danh sách kiểm khi khoanh vùng sự cố Wi-Fi

- [ ] Tôi ghi **đúng SSID, BSSID, AP, băng tần, kênh, độ rộng kênh và vị trí** tại thời điểm lỗi.
- [ ] Tôi phân biệt **mức sóng** (RSSI), **chất lượng** (SNR, retry) và **mức tranh chấp tải** (airtime/channel utilization).
- [ ] Tôi không coi phần trăm signal trên Windows tương đương dBm của thiết bị khác.
- [ ] Tôi kiểm tra khả năng client hỗ trợ 2,4/5/6 GHz, chuẩn bảo mật và kênh được phép.
- [ ] Tôi xem sự kiện DFS/chuyển kênh, roaming và log association/disassociation khi có mất kết nối.
- [ ] Tôi đo ở **nhiều vị trí** có mô tả vật cản và so với một điểm đối chứng, ghi khi BSSID thay đổi.
- [ ] Tôi xem cả **chiều uplink của client**, AP backhaul/uplink và tuyến tới gateway.
- [ ] Tôi tránh scan lặp, speed test liên tục hoặc thử tải lớn trong lúc hệ thống đang quá tải.
- [ ] Tôi không tắt DFS, chỉnh regulatory domain hoặc tăng công suất phát theo phỏng đoán.
- [ ] Tôi lưu trạng thái trước thay đổi, chỉ thay từng yếu tố khi có thể và đo lại theo cùng tiêu chí.
- [ ] Tôi tách vấn đề **radio** khỏi DHCP, VLAN, DNS, routing, TCP, TLS và HTTP trước khi kết luận.

**Kết luận bài học:** phân tích Wi-Fi hiệu quả đòi hỏi ghi đúng BSSID, băng tần/kênh, vị trí và chất lượng vô tuyến tại thời điểm lỗi. Bằng cách kết hợp RSSI/SNR, retry, airtime, vật cản, log chuyển kênh/roaming và phép thử mạng có giới hạn, bạn có thể xác định đâu là vấn đề phủ sóng hay nhiễu và đâu là sự cố của mạng hoặc dịch vụ phía sau AP, rồi đưa ra thay đổi có thể kiểm chứng.

