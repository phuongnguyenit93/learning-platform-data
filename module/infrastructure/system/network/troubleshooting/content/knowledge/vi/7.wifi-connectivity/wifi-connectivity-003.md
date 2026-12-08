# Nhận diện nhiễu kênh, tranh chấp môi trường và số lượng thiết bị quá lớn

Khi Wi-Fi “đầy vạch sóng” nhưng truy cập mạng chậm, các nguyên nhân thường bị quy chung thành **nhiễu Wi-Fi** hoặc **quá nhiều thiết bị**. Hai cách mô tả này chưa đủ để xác định lỗi. Trong môi trường dùng chung sóng vô tuyến, thiết bị có thể phải chờ vì những mạng khác đang sử dụng kênh; tín hiệu có thể bị ảnh hưởng bởi thiết bị không dùng Wi-Fi; một số client có thể truyền ở tốc độ PHY rất thấp, chiếm nhiều *airtime*; hoặc lỗi thực tế nằm sau access point (AP), như DHCP, DNS, uplink, routing, TLS hay ứng dụng.

Bài học thuộc chương **Kết nối Wi-Fi** của mô-đun **NETWORK_TROUBLESHOOTING**. Trọng tâm là **nhận diện và phân biệt ba nhóm vấn đề**: nhiễu kênh, tranh chấp môi trường truyền và số thiết bị hoạt động vượt khả năng phục vụ thực tế. Phương pháp là đo lường có mốc thời gian, so sánh nhóm bị ảnh hưởng với nhóm đối chứng, phân tích log và gói tin, rồi mới thử thay đổi một yếu tố có kiểm soát.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **nhiễu đồng kênh (co-channel contention)**, **nhiễu kênh lân cận/chồng lấn (adjacent-channel interference)** và **nhiễu không phải Wi-Fi**, đồng thời hiểu chúng không luôn có dấu hiệu giống nhau.
2. Giải thích cơ chế 802.11 cùng chia sẻ **airtime** theo CSMA/CA, ảnh hưởng của retransmission, tín hiệu yếu, tốc độ PHY thấp và hidden node.
3. Phân tích số lượng client **đã kết nối**, client **đang hoạt động**, lưu lượng, airtime, retries, channel utilization và tỷ lệ lỗi theo từng AP/radio/band.
4. Thu thập bằng chứng trên Linux, Windows, bộ điều khiển Wi-Fi, spectrum analyzer hoặc monitor-mode capture khi được phép.
5. Phân loại vấn đề phát sinh ở **liên kết vô tuyến** so với lỗi DHCP/DNS/IP/TCP/TLS/HTTP hoặc nghẽn uplink phía sau AP.
6. Thiết kế phép thay đổi có kiểm soát (kênh, độ rộng kênh, vị trí, băng tần hoặc phân phối client), đánh giá trước/sau và nêu giới hạn của kết luận.

## 2. Hiểu đúng môi trường truyền Wi-Fi

### 2.1. Wi-Fi dùng chung tài nguyên vô tuyến

Ethernet chuyển mạch full-duplex và Wi-Fi hoạt động khác nhau. Trên một radio/kênh Wi-Fi, các thiết bị chia sẻ thời gian phát; tại một thời điểm, những lần truyền chồng lấn có thể gây va chạm hoặc không giải mã được khung. 802.11 dùng cơ chế phát hiện môi trường bận, chờ và backoff để nhiều thiết bị cùng sử dụng kênh.

Một chu kỳ truyền đơn giản:

~~~mermaid
flowchart TD
    A["Có frame cần gửi"] --> B{"Kênh được cảm nhận rảnh?"}
    B -- "Không" --> C["Chờ kênh rảnh, backoff theo quy tắc MAC"]
    C --> B
    B -- "Có" --> D["Phát frame / TXOP theo khả năng"]
    D --> E{"Có ACK hoặc Block ACK hợp lệ?"}
    E -- "Có" --> F["Hoàn thành ở tầng MAC"]
    E -- "Không" --> G["Có thể retry, điều chỉnh tốc độ hoặc báo lỗi"]
    G --> A
~~~

Sơ đồ đã giản lược nhiều chi tiết về interframe spaces, contention window, QoS access category, aggregation, Block ACK, OFDMA và MU-MIMO. Điều quan trọng là: **băng thông danh nghĩa của radio không được cấp riêng cho mỗi client**. Mỗi lần chờ, backoff, gửi beacon/management frame, retry hoặc gửi khung ở tốc độ thấp đều tiêu tốn một phần thời gian của kênh.

### 2.2. “Nhiều thiết bị” khác “nhiều thiết bị đang tiêu thụ airtime”

Số **associated clients** chỉ cho biết bao nhiêu thiết bị đang liên kết với AP/BSS, không nói bao nhiêu thiết bị đang truyền tải đáng kể.

Ví dụ:

- 80 cảm biến kết nối nhưng phần lớn chỉ gửi một bản tin nhỏ vài phút một lần có thể dùng ít airtime.
- 15 máy tính liên tục truyền hình ảnh, video hoặc backup ở PHY rate thấp có thể dùng gần hết airtime.
- Một thiết bị ở rìa vùng phủ có nhiều retry và tốc độ truyền thấp có thể tiêu tốn nhiều airtime trên mỗi MB dữ liệu.
- Một số SSID với nhiều beacon/management overhead cũng tiêu thụ airtime dù lưu lượng ứng dụng không lớn.

Vì vậy, không dùng một ngưỡng “30 thiết bị/AP” hay “100 thiết bị/AP” làm kết luận phổ quát. Khả năng thực tế phụ thuộc chuẩn Wi-Fi, radio, băng tần, độ rộng kênh, MCS, số spatial streams, phân phối client, QoS, kiểu ứng dụng, nhiễu, roaming và uplink/AP processing.

### 2.3. Airtime có thể quan trọng hơn Mbps

Giả sử chỉ xét 1.500 byte payload, chưa tính overhead MAC/PHY:

~~~text
Thời gian phát payload ≈ số bit / tốc độ PHY
1.500 byte × 8 = 12.000 bit

Ở 6 Mbit/s:   12.000 / 6.000.000 ≈ 2,00 ms
Ở 150 Mbit/s: 12.000 / 150.000.000 ≈ 0,08 ms
~~~

Đây **chỉ là minh họa tốc độ truyền bit**, không phải thời gian thực tế của frame Wi-Fi. Trong thực tế còn có preamble, interframe spaces, ACK, contention, aggregation và cơ chế radio khác. Tuy nhiên, ví dụ cho thấy cùng lượng dữ liệu, client truyền chậm có thể chiếm nhiều thời gian hơn. Không suy ra throughput ứng dụng bằng PHY rate hiển thị.

## 3. Ba nhóm nguyên nhân cần tách biệt

| Nhóm hiện tượng | Cơ chế | Dấu hiệu thường gặp | Bằng chứng phân biệt |
| --- | --- | --- | --- |
| **Đồng kênh / cùng chia sẻ airtime** | Các AP/client trên cùng kênh cảm nhận nhau và phải chờ; có thể có va chạm nếu không nghe được nhau. | Channel busy cao, throughput thấp khi nhiều BSS dùng cùng kênh, độ trễ tăng theo thời điểm tải. | Neighbor BSSID/kênh, CCA busy, phân bố airtime, số client hoạt động, retry, lịch sử tải. |
| **Kênh chồng lấn / lân cận** | Tín hiệu của hai cấu hình kênh có phổ chồng lấn một phần; thiết bị có thể gây nhiễu mà không giải mã được nhau thuận lợi như đồng kênh. | Retries/FCS/PHY errors hoặc suy giảm SNR tại một số vị trí, nhất là 2,4 GHz khi chọn kênh không phù hợp. | Khảo sát kênh và channel width, phổ tín hiệu, phép đo trước/sau có đối chứng. |
| **Nhiễu không phải Wi-Fi** | Nguồn RF khác sử dụng phổ trong băng, ví dụ một số thiết bị Bluetooth, thiết bị công nghiệp hoặc thiết bị gia dụng phát xung. | Channel busy/CCA tăng nhưng không giải thích được bằng traffic 802.11 đã giải mã; lỗi theo khu vực hoặc thời điểm. | Spectrum analysis, RF waterfall, log sự kiện, đồng thời đo CCA, retry và tín hiệu. |
| **Client/AP quá tải thực tế** | Quá nhiều lưu lượng, nhiều khung tốc độ thấp, hàng đợi hoặc giới hạn AP/CPU/uplink. | Airtime cao, queue/latency tăng, một nhóm client bị chậm, uplink hoặc AP resources có thể bão hòa. | Airtime theo radio/client, client active, throughput, queue drops, CPU, uplink utilization và trace ứng dụng. |

Bảng là **giả thuyết quan sát**, không phải công thức suy ngược nguyên nhân từ một chỉ số. Ví dụ **CCA busy cao** có thể bao gồm phát của chính AP, các BSS lân cận và tín hiệu RF khác; không tự xác định nguồn nào. **Retry cao** có thể do SNR kém, nhiễu, hidden node, mobility hoặc driver/rate adaptation; cần đối chứng.

### 3.1. Đồng kênh: cùng nghe thấy nhau có thể là hành vi bình thường

Nhiều BSS trên cùng kênh không nhất thiết “đánh hỏng sóng”. Nếu các thiết bị phát hiện được nhau, chúng phải **nhường airtime**. Đó là tranh chấp môi trường hợp lệ theo 802.11, làm giảm thời gian truyền hữu ích khi mật độ hoặc tải tăng. Nó chỉ trở thành vấn đề dịch vụ khi tổng nhu cầu airtime, độ trễ hoặc jitter vượt yêu cầu ứng dụng.

Đồng kênh còn dễ phát sinh **hidden node**: hai client không nghe được nhau vì khoảng cách/vách chắn nhưng cả hai đều tới được AP. Chúng có thể phát trùng thời điểm tại AP, gây retry. Khi ấy, số neighbor trên bản scan không đủ xác định mức va chạm; cần quan sát retry theo station/vị trí và radio capture phù hợp.

### 3.2. Kênh lân cận: tránh chồng lấn phổ thiếu kiểm soát

Ở 2,4 GHz, nhiều kênh có trung tâm chỉ cách nhau 5 MHz trong khi tín hiệu thường chiếm băng rộng hơn nhiều. Trong những miền quản lý tần số cho phép, kế hoạch **20 MHz với các kênh 1/6/11** là cấu hình phổ biến nhằm giảm chồng lấn giữa các AP. Tuy nhiên, kênh và giới hạn công suất phải theo **quy định khu vực**, thiết bị và khảo sát thực tế; không mặc định chỉ ba kênh này là lựa chọn duy nhất ở mọi quốc gia.

Dùng 40 MHz trên 2,4 GHz trong môi trường đông mạng thường làm tăng khả năng chồng lấn và tranh chấp, đồng thời giảm số cấu hình kênh có thể tái sử dụng. Trên 5 GHz và 6 GHz, kênh rộng 80/160 MHz có thể tăng tốc độ tối đa cho một số client nhưng cũng chiếm phổ lớn hơn; trong môi trường đông người, **20 hoặc 40 MHz** đôi khi cho độ ổn định và khả năng tái sử dụng kênh tốt hơn. Không có một độ rộng tối ưu dùng chung cho mọi site.

### 3.3. Nhiễu không phải Wi-Fi: công cụ scan SSID thường không nhìn thấy nguồn

`iw scan`, `nmcli device wifi list` hoặc `netsh wlan show networks` chỉ liệt kê những BSS Wi-Fi mà adapter giải mã/nhìn thấy theo điều kiện scan. Chúng không phải **spectrum analyzer**. Nếu có nguồn phát không phải 802.11, ứng dụng scan SSID có thể không hiển thị nó, trong khi CCA busy, retry hoặc lỗi vật lý tăng.

Ví dụ có thể gặp: nhiễu theo chu kỳ gần thiết bị điện, thiết bị vô tuyến công nghiệp hoặc các giao thức khác trong cùng dải tần. **Đừng gán tên nguồn cụ thể** (như lò vi sóng) chỉ từ hiện tượng timeout lúc trưa; cần bằng chứng phổ và tương quan thời gian/vị trí.

## 4. Những chỉ số nên quan sát cùng lúc

### 4.1. Chỉ số radio và môi trường

| Chỉ số | Ý nghĩa sử dụng | Bẫy cần tránh |
| --- | --- | --- |
| **Band, channel, channel width** | Xác định radio dùng 2,4/5/6 GHz, vị trí trong phổ và độ rộng chiếm dụng. | Cùng SSID có thể có nhiều BSSID trên các kênh khác nhau. |
| **RSSI / signal (dBm)** | Công suất tín hiệu client nhận từ AP hoặc AP nhận từ client, theo điểm đo. | Một giá trị RSSI “tốt” không chứng minh kênh rảnh hoặc không có nhiễu. |
| **Noise floor (dBm)** | Ước lượng nền nhiễu của chipset/spectrum tool. | Nhiều card không báo hoặc chỉ báo ước tính; so khác hãng cần thận trọng. |
| **SNR (dB)** | Chênh lệch mức tín hiệu và mức nhiễu theo phương pháp đo tương ứng. | Không lấy hai chỉ số từ hai thiết bị/phương pháp khác nhau rồi coi là phép đo chuẩn xác. |
| **Channel utilization / CCA busy** | Tỷ lệ thời gian radio coi kênh bận trong cửa sổ đo. | Có thể gồm traffic của AP/client mình, BSS khác và tín hiệu không Wi-Fi. |
| **Airtime theo BSS/client** | Ai đang sử dụng thời gian phát/nhận trên radio. | Tổng/định nghĩa airtime thay đổi theo hãng; có thể khác CCA busy. |
| **Neighbor BSSID, kênh, RSSI** | Các mạng Wi-Fi có thể tranh chấp/chồng lấn ở vị trí đo. | Nhiều BSSID nhìn thấy không đồng nghĩa tất cả gây ảnh hưởng đáng kể. |
| **PHY/MCS, NSS, channel width** | Tốc độ và chế độ truyền được chọn cho station. | PHY rate không phải throughput ứng dụng; thay đổi theo từng frame. |
| **Retry, failed frames, FCS/PHY errors** | Dấu hiệu phải gửi lại hoặc không giải mã thành công. | Driver có cách đếm khác nhau, gói mất có thể không có trong capture. |
| **Roaming/association/auth events** | Phát hiện client rời/chuyển AP hoặc lỗi xác thực. | Roam không phải lúc nào do nhiễu; còn chính sách client và thiết kế coverage. |

### 4.2. Chỉ số tải và trải nghiệm

Bên cạnh RF metrics, cần ghi **active clients**, số client theo radio/BSSID/băng tần, transmit/receive bitrate, throughput thực tế, ứng dụng có yêu cầu độ trễ thấp, queue drops, CPU/AP memory, uplink Ethernet errors, DHCP/DNS timeout, TCP retransmission, RTT/p95, lỗi TLS và HTTP.

Chia nhóm thời gian: khi bình thường, khi bắt đầu chậm và khi hồi phục. Nếu chỉ có số liệu “AP có 80 clients” mà thiếu **số thiết bị active, airtime, retry, channel utilization và throughput**, chưa thể nói AP quá tải do số client.

### 4.3. RSSI và SNR cần gắn với ứng dụng

RSSI thường âm, ví dụ `-50 dBm` là tín hiệu mạnh hơn `-75 dBm`. Tuy nhiên, ngưỡng thích hợp phụ thuộc thiết bị, băng tần, điều chế, nhiễu, môi trường và ứng dụng. Một số hướng dẫn triển khai thoại dùng khoảng `-67 dBm` như **mục tiêu thiết kế minh họa**, không phải ngưỡng bảo đảm thoại/Internet sẽ hoạt động. Độ trễ và retry quan trọng không kém.

Nếu thiết bị báo noise floor `-92 dBm` và signal `-62 dBm` **tại cùng điểm đo và cùng định nghĩa**, SNR xấp xỉ `30 dB`. Điều này gợi ý biên độ tín hiệu hợp lý, nhưng nếu môi trường bận 90% hoặc bị nhiễu xung, trải nghiệm vẫn có thể kém.

## 5. Tính channel busy và tỉ lệ retry có đúng mẫu số

### 5.1. Channel busy theo cửa sổ đo

Một số card Linux trả về các bộ đếm:

- `channel active time`: thời gian card theo dõi/hoạt động trên kênh đó (đơn vị thường ms).
- `channel busy time`: thời gian card đánh giá kênh bận qua CCA.
- `channel receive time`, `channel transmit time`: thời gian RX/TX được driver hỗ trợ, nếu có.

Khi các counter **tăng đơn điệu**, cùng radio và cùng kênh trong một khoảng đo:

`channel_busy_percent = (busy_t1 - busy_t0) / (active_t1 - active_t0) × 100%`

Ví dụ giả định:

| Thời điểm | Active time (ms) | Busy time (ms) |
| --- | ---: | ---: |
| 09:00:00 | 180.000 | 60.000 |
| 09:01:00 | 240.000 | 110.000 |

Trong 60 giây: `delta_active = 60.000 ms`, `delta_busy = 50.000 ms`. Tỷ lệ busy trong cửa sổ là `50.000 / 60.000 × 100 ≈ 83,3%`.

**Không lấy** `110.000 / 240.000` rồi gán là “busy trong phút vừa qua”: đó là tỉ lệ tích lũy trong giai đoạn trước nữa. Nếu counter reset khi chuyển kênh/khởi động, nếu radio quét nhiều kênh hoặc driver không hỗ trợ thống kê đáng tin cậy, phép trừ có thể không hợp lệ. Ghi channel, radio, timestamp, thời lượng, counter discontinuity và độ phân giải polling.

`83,3%` là **nhiều thời gian kênh được đánh giá bận**, nhưng không tự chứng minh nhiễu ngoài Wi-Fi hay AP quá tải. Cần ghép traffic tự phát, neighbor BSS, airtime và phổ.

### 5.2. Retry khác packet loss và khác TCP retransmission

Retry ở tầng MAC thường xảy ra khi người gửi không nhận được ACK/Block ACK hợp lệ hoặc cơ chế truyền quyết định gửi lại. Nó có thể ẩn khỏi ứng dụng nếu frame được chuyển thành công sau vài lần thử. TCP retransmission xảy ra ở tầng vận chuyển, có thể vì nhiều nguyên nhân ngoài Wi-Fi.

Tỷ lệ `retry` cũng cần biết **mẫu số** của nhà sản xuất:

- Có thiết bị báo `retries / transmitted frames`;
- Có thiết bị báo `retry attempts / total transmission attempts`;
- Có thiết bị đếm số frame có retry hoặc số lần thử lại, đôi khi riêng unicast và queue.

Hai cách định nghĩa cho tỷ lệ khác nhau. Không tự chia `tx retries` cho `tx packets` rồi tuyên bố một tỷ lệ chuẩn khi chưa đọc tài liệu driver/controller. Tốt hơn là lưu **chênh lệch của từng counter** và định nghĩa rõ trước khi so các AP; với thiết bị cùng loại, có thể dùng metric retry rate đã được hãng định nghĩa nhất quán.

### 5.3. Tải theo số thiết bị cũng cần chuẩn hóa

So giữa giờ ít và giờ đông:

| Chỉ số | 09:00 ít tải | 14:00 đông tải | Ý nghĩa |
| --- | ---: | ---: | --- |
| Associated clients | 60 | 88 | Tăng số liên kết, chưa nói airtime. |
| Active clients trong 1 phút | 12 | 54 | Số phát/nhận dữ liệu đáng kể tăng. |
| Channel busy | 24% | 87% | Tài nguyên radio bị chiếm nhiều hơn. |
| Radio throughput tổng | 32 Mbit/s | 46 Mbit/s | Thông lượng tăng ít so với mức tăng active clients. |
| p95 RTT tới gateway | 12 ms | 140 ms | Độ trễ trên đường tới gateway tăng. |
| Retry rate của controller | 6% | 22% | Có nhiều truyền lại hơn theo cách đo của controller. |
| Uplink utilization | 18% | 26% | Uplink chưa có dấu hiệu chạm giới hạn theo các mốc này. |

Đây là số liệu **minh họa**. Mẫu hình ủng hộ giả thuyết nghẽn airtime/contending clients vào giờ đông, nhưng cần loại trừ nguồn nhiễu khác xuất hiện cùng giờ và kiểm tra cấu hình AP/queue. Không được khẳng định “88 thiết bị là quá số cho phép” từ bảng.

## 6. Quy trình khoanh vùng theo từng lớp

### Bước 1 — Xác định triệu chứng và phạm vi

Ghi:

- Một hay nhiều người dùng bị ảnh hưởng? Chỉ một tầng/tòa nhà, một khu vực, một SSID, một radio hoặc một băng tần?
- Client đã **thấy SSID, association/authentication thành công** hay chưa? Có IP đúng từ DHCP, gateway và DNS đúng không?
- Lỗi xảy ra lúc nào, dưới tải hay định kỳ? Có liên quan giờ học, họp đông người, thiết bị phát RF hoạt động, chuyển kênh DFS hay roaming không?
- Chỉ vài client đời cũ bị lỗi hay mọi client? Có thiết bị IPv6-only, VPN hoặc chính sách captive portal liên quan không?
- Người dùng mô tả “yếu sóng”, “chậm” hay thực sự có timestamp của timeout HTTP/TCP?

Một lỗi DHCP, DNS hoặc captive portal có thể xảy ra dù RSSI rất mạnh. Ngược lại, packet loss ở Wi-Fi có thể kéo theo DNS timeout/TLS handshake failure. Phải xác định **pha đầu tiên thất bại** thay vì quy triệu chứng ứng dụng trực tiếp cho nhiễu kênh.

### Bước 2 — Ghi danh tính và điều kiện kết nối

Trên client và AP, lưu **SSID, BSSID, band, channel, width, channel plan, PHY mode, RSSI/SNR, noise floor (nếu có), MCS, active clients và AP radio**. Một SSID phát bởi nhiều AP không đồng nghĩa mọi client nói chuyện với cùng BSSID. Khi client roam, đánh dấu BSSID trước/sau để tránh so sai radio.

Lập bản đồ tối thiểu:

~~~text
Client C1 -----\
Client C2 ------> AP-1 radio 5 GHz / BSSID X ----- Ethernet uplink ----- Gateway
Client C3 -----/             |
                         SSID: Office
                            |
             AP-2 radio 5 GHz / BSSID Y (kênh có thể khác)
                            |
             Neighbor AP / BSS của tổ chức khác
~~~

Ghi vị trí/điểm đo, không công bố dữ liệu cá nhân hoặc MAC khách hàng trong tài liệu dùng chung.

### Bước 3 — Tạo baseline cùng khung thời gian

Thu thập số liệu trên mỗi radio trong cửa sổ đủ dài để bắt sự cố, ví dụ **3–5 phút** với spike ngắn và **15–30 phút** với khung đông người, tùy môi trường. Lấy các nhóm:

- Chất lượng liên kết: RSSI/SNR, noise, MCS, retry, failed frames, PHY errors, roaming/disassociation.
- Môi trường: channel, width, CCA busy, airtime usage, neighbor BSS, non-Wi-Fi spectrum events.
- Tải: associated/active client count, traffic up/down, pps, airtime theo station, queue/CPU, uplink.
- Trải nghiệm: p95 DNS, TCP connect, TLS handshake, HTTP response, RTT gateway và đến ứng dụng, packet loss theo các điểm kiểm tra.

Nếu thiết bị không cung cấp một metric, ghi **không hỗ trợ/không thu được**, không gán bằng 0.

### Bước 4 — Có đối chứng

Giữ cùng ứng dụng, nguồn kiểm tra và cửa sổ thời gian khi khả thi; thay từng yếu tố:

1. Client ở gần AP so client ở xa AP, cùng BSSID và cùng ứng dụng.
2. Một radio/băng tần khác (2,4 so 5 GHz) với cùng client có hỗ trợ, lưu ý có thể đồng thời thay đường truyền/số client.
3. AP-1 so AP-2 ở khu vực tương tự với loại radio/kênh và tải đã ghi.
4. Giờ ít tải so giờ nhiều tải, giữ nguyên thiết bị và điểm đo.
5. Một IP/TCP endpoint nội bộ đã biết so endpoint Internet, giúp tách RF khỏi uplink/ISP/server.
6. Số active clients, retries, busy và log khi sự kiện RF nghi ngờ bắt đầu/kết thúc.

Không dùng một lần “speedtest đạt cao” để bác bỏ lỗi thoại/jitter hoặc packet loss ngắn. Phép kiểm tra phải phù hợp yêu cầu dịch vụ.

### Bước 5 — Xác định giả thuyết có thể kiểm chứng

Một cây quyết định ngắn:

~~~mermaid
flowchart TD
    A["Xác nhận association, DHCP/IP và lỗi đầu tiên"] --> B{"Client chưa liên kết/xác thực được?"}
    B -- "Có" --> C["Kiểm tra RSSI, auth, 802.1X/PSK, roaming và AP logs"]
    B -- "Không" --> D{"Channel busy tăng đồng thời lỗi?"}
    D -- "Có" --> E{"Airtime của BSS/clients mình giải thích phần lớn busy?"}
    E -- "Có" --> F["Xem active clients, MCS, retries, queue, tải ứng dụng"]
    E -- "Chưa rõ/Không" --> G["Xem neighbor BSS và spectrum RF"]
    G --> H{"Có Wi-Fi cùng kênh/chồng lấn?"}
    H -- "Có" --> I["Kiểm tra contention, kế hoạch kênh và width"]
    H -- "Không thấy" --> J["Xem non-Wi-Fi interference, monitor/spectrum"]
    D -- "Không" --> K["Kiểm tra RSSI/SNR, roaming, uplink, DHCP/DNS/TCP/TLS/HTTP"]
~~~

Dòng “không thấy Wi-Fi” **không có nghĩa chắc chắn nhiễu không phải Wi-Fi**: adapter có thể không giải mã được neighbor hoặc số liệu chưa đủ. Cần nhiều điểm quan sát và đo phổ phù hợp trước khi kết luận.

### Bước 6 — Thay đổi có kiểm soát và đo lại

Khi dữ liệu ủng hộ giả thuyết, chọn thay **một yếu tố mỗi lượt**: kênh radio, channel width, vị trí client/AP, band steering, giới hạn ứng dụng, thiết kế mật độ AP... Ghi thay đổi, các radio/clients bị tác động, kế hoạch hoàn nguyên và mốc bắt đầu/ổn định. Đo lại cùng chỉ số trên **cửa sổ tương đương**, ở mức tải đủ so sánh.

Không chuyển kênh hoặc tăng công suất phát bừa bãi trên nhiều AP cùng lúc; việc đổi kênh có thể làm client rớt kết nối, đổi route RF và ảnh hưởng các kênh lân cận. Đối với kênh 5 GHz có DFS, tuân thủ yêu cầu phát hiện radar và quy định vùng; một sự kiện DFS chuyển kênh có thể tạo gián đoạn hợp lệ về mặt quy định, cần đối chiếu log trước khi coi là “AP lỗi”.

## 7. Dùng công cụ đo trên Linux

Các ví dụ dành cho Linux có `iw` và/hoặc NetworkManager; tên interface `wlan0` chỉ minh họa. Chạy trên thiết bị và môi trường được phép kiểm thử. Một vài thao tác scan có thể làm gián đoạn truyền dữ liệu ngắn hoặc phơi bày thông tin SSID/BSSID lân cận; hãy giới hạn phạm vi, không quét lặp quá dày.

### 7.1. Xem kết nối hiện tại: BSSID, tần số, RSSI, PHY rate

~~~bash
# Tìm tên interface Wi-Fi trên máy.
iw dev

# Xem BSSID, tần số, signal, TX bitrate của kết nối hiện tại (nếu hỗ trợ).
iw dev wlan0 link

# Xem địa chỉ IP và link state, không thay thế đo RF.
ip -br address show dev wlan0
~~~

Từ `iw dev wlan0 link`, chú ý:

- `Connected to <BSSID>`: MAC của AP radio mà client đang nối.
- `freq`: tần số kênh đang dùng, giúp phân biệt 2,4/5/6 GHz.
- `signal`: mức RSSI theo cách adapter báo; là chỉ số phía client, không nhất thiết giống RSSI phía AP.
- `tx bitrate`: tốc độ PHY được driver báo ở một thời điểm; nó có thể thay đổi và không phải throughput.

Nếu client liên tục chuyển BSSID cùng lúc mất kết nối, điều tra roaming, vùng phủ, mức công suất và chính sách client/AP; không gọi ngay là “nhiễu”.

### 7.2. Khảo sát BSS lân cận

~~~bash
# NetworkManager: xem các BSS/SSID mà máy nhìn thấy.
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY \
  device wifi list ifname wlan0

# Trên Linux với iw, lệnh quét có thể tác động ngắn tới kết nối.
sudo iw dev wlan0 scan
~~~

`nmcli` và `iw scan` dùng để xem **neighbor Wi-Fi** có thể giải mã, kênh và tín hiệu tại **vị trí client**. Không có BSSID trong kết quả **không chứng minh** vùng đó không có tín hiệu cùng kênh, và danh sách không thể đo chính xác airtime của mọi radio. Kết quả còn phụ thuộc quyền quét, band adapter hỗ trợ, cache, điều kiện RF tức thời và hệ điều hành.

Đừng đánh giá tranh chấp chỉ bằng số BSSID. Một AP neighbor yếu, phát ít thường ảnh hưởng khác với một neighbor mạnh đang truyền liên tục.

### 7.3. Đọc thống kê kênh và station

~~~bash
# Thống kê survey nếu driver hỗ trợ (active/busy/RX/TX time...).
sudo iw dev wlan0 survey dump

# Station stats theo client/AP mode mà driver cung cấp.
sudo iw dev wlan0 station dump
~~~

Để tính `channel busy%`, đọc kết quả hai lần cách nhau một khoảng có timestamp, cùng kênh rồi tính delta như mục 5. Driver có thể không xuất `channel busy time` hay `noise`, hoặc trả giá trị khác nhau theo phần cứng; **không tự coi là số 0**.

Trên máy client, `station dump` có thể chỉ hiển thị peer AP; trên Linux AP mode có thể liệt kê nhiều client. Các counter như `tx retries`, `tx failed`, `tx packets`, `rx bitrate`, `tx bitrate` và `signal avg` tùy driver. `station dump` trên laptop không thay cho toàn bộ dữ liệu client của AP controller.

### 7.4. Xác định lỗi mạng phía sau association

~~~bash
# Kiểm tra địa chỉ IP/gateway và route dự kiến.
ip address show dev wlan0
ip route

# DNS: phép thử có giới hạn (tùy máy có dig hay không).
dig +time=2 +tries=1 app.example.com A

# HTTP: ghi TCP, TLS và tổng thời gian.
curl --retry 0 -sS --connect-timeout 3 --max-time 15 \
  -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Với `curl`, các mốc thời gian là **tích lũy** từ đầu request, không cộng trực tiếp để tạo total; HTTP 4xx/5xx cũng có thể kết thúc cURL với exit code 0 nếu không bật chế độ fail tương ứng. Phải tách timeout DNS/TCP/TLS khỏi HTTP response và log ứng dụng, không tự quy lỗi Wi-Fi khi có HTTP 503.

## 8. Dùng công cụ trên Windows và bộ điều khiển Wi-Fi

### 8.1. Windows client

Chạy Command Prompt/PowerShell phù hợp:

~~~powershell
# Thông tin WLAN interface đang kết nối: SSID/BSSID/radio/channel/signal...
netsh wlan show interfaces

# Danh sách Wi-Fi nhìn thấy, theo BSSID và kênh.
netsh wlan show networks mode=bssid

# Trạng thái IP/DNS hiện có.
ipconfig /all

# Thử TCP 443 tới dịch vụ, không kiểm tra đầy đủ TLS/HTTP.
Test-NetConnection app.example.com -Port 443
~~~

Thông tin `Signal` trong `netsh` thường được biểu diễn thành phần trăm/nhãn của Windows, **không tương đương trực tiếp** RSSI dBm của mọi chipset. `Test-NetConnection` chỉ cho biết kết nối TCP thành công hoặc thất bại trong điều kiện đo; kết quả thành công chưa chứng minh server TLS/HTTP hoạt động. Để phân tích TLS/HTTP, bổ sung `curl.exe` hoặc công cụ ứng dụng và kiểm tra đúng hostname/SNI nếu cần.

### 8.2. AP/controller: thông tin thường có giá trị nhất

Tùy hãng, tìm dashboard/CLI có dữ liệu:

| Nhóm | Metric cần ghi | Câu hỏi được trả lời |
| --- | --- | --- |
| Radio | Channel, width, transmit power, channel utilization, noise/airtime | Kênh bận ở đâu, lúc nào, cấu hình nào? |
| Client | Associated/active clients theo radio, RSSI/SNR, PHY rate/MCS, TX/RX traffic | Có nhiều client hoạt động và có client chậm chiếm airtime không? |
| Chất lượng MAC | Retry %, failed TX/RX, CRC/PHY errors, disassociations, roaming | Có bất ổn vô tuyến theo client/vùng/thời gian không? |
| Hàng đợi/tài nguyên | Airtime fairness, queue drops, AP CPU/memory, uplink status | Radio bão hòa hay AP/uplink có nút thắt? |
| Sự kiện | Channel change, DFS radar event, AP reboot, RRM change, auth/DHCP failures | Có thay đổi nào trùng thời điểm người dùng lỗi? |
| RF visibility | Neighbor APs, rogue AP alerts, spectrum/non-Wi-Fi detections | Nhiễu/đồng kênh đến từ đâu theo bằng chứng thiết bị? |

Số liệu “interference %”, “channel health” và “Wi-Fi experience score” của hãng có thể là **chỉ số tổng hợp**, công thức không công khai hoặc khác giữa phiên bản. Không so chúng như đơn vị vật lý chuẩn nếu không hiểu định nghĩa; ưu tiên lưu nguyên metric và cách tính.

Chú ý **kênh, băng tần và chiều đo**: RSSI AP nhận từ client khác với RSSI client nhận từ AP. Một AP có tín hiệu phát mạnh không chứng minh AP nghe được uplink của client dùng công suất thấp; đường lên và đường xuống có thể không cân xứng.

## 9. Khi cần packet capture hoặc spectrum analyzer

### 9.1. Monitor-mode capture cho 802.11

Capture thực sự ở tầng 802.11 cần card/driver hỗ trợ monitor mode và đặt đúng channel/width; dùng interface monitor độc lập hoặc thiết bị đo riêng khi khả thi. **Không tùy tiện chuyển radio sản xuất đang phục vụ client sang monitor mode**, vì có thể làm mất kết nối.

Trong Wireshark, một số bộ lọc hiển thị hữu ích:

~~~text
wlan.fc.retry == 1
wlan.bssid == aa:bb:cc:dd:ee:ff
wlan.fc.type == 0
~~~

- `wlan.fc.retry == 1`: khung 802.11 có retry bit; kết quả phụ thuộc loại frame/khả năng capture.
- `wlan.bssid`: thu hẹp theo BSSID khi header có trường phù hợp.
- `wlan.fc.type == 0`: lọc management frames; cần xem thêm beacon/probe/auth/association/disassociation theo mục tiêu.

Capture phải mang được **802.11 headers/radiotap** phù hợp. TCP/IP capture trên interface Wi-Fi ở chế độ managed thường đã được driver giải đóng gói, có thể **không còn** các khung 802.11, retry hoặc thời gian backoff. Cần nhận biết điểm capture đang nhìn thấy tầng nào.

Một số chipset không đưa frame CRC lỗi, control frames hoặc non-Wi-Fi energy tới host; không nhìn thấy một loại frame **không chứng minh** nó không tồn tại. Nếu dùng capture để so trước/sau, ghi channel, bandwidth, radio, timestamp, khả năng drop packets của công cụ và mẫu thu.

### 9.2. Spectrum analyzer cho nhiễu ngoài Wi-Fi

Spectrum analyzer hoặc khả năng spectrum telemetry của AP có thể hiển thị:

- Công suất theo tần số và thời gian (*spectrum waterfall*);
- Dải tín hiệu rộng/hẹp, tín hiệu xung/chu kỳ, mức chiếm dụng;
- Dấu hiệu RF không giải mã được dưới dạng khung Wi-Fi thông thường.

Một spike phổ đúng lúc CCA busy và retry tăng là **bằng chứng ủng hộ** nhiễu RF, nhưng vẫn cần xác nhận nguồn bằng vị trí/điều kiện vận hành. Chỉ thử tắt/di chuyển thiết bị nghi vấn khi được phép và phù hợp an toàn; tránh thử gây nhiễu hoặc can thiệp thiết bị của bên khác.

### 9.3. Lưu ý an toàn và bảo vệ dữ liệu

BSSID, MAC, SSID, PCAP và log association có thể chứa dữ liệu định danh hoặc mô tả môi trường mạng nội bộ. Lấy mẫu đúng khoảng thời gian/điểm đo cần thiết, giới hạn quyền truy cập và thời gian lưu theo chính sách. Không thu payload, khóa hoặc thông tin người dùng không cần thiết; không công bố danh sách mạng lân cận hay PCAP ngoài phạm vi được cho phép.

## 10. Chẩn đoán hidden node, client yếu và roaming

### 10.1. Hidden node không đồng nghĩa vùng sóng yếu

Giả sử client A và B đều nghe AP rõ nhưng bị vách ngăn khiến **không nghe tín hiệu của nhau**:

~~~text
Client A ---------> AP <--------- Client B
     \                              /
      \-- không phát hiện được nhau--/
~~~

Cả hai có thể nghĩ kênh rảnh rồi cùng phát đến AP, gây xung đột ở nơi nhận. Dấu hiệu có thể là retry/failed TX cao theo chiều uplink, độ trễ bất thường hoặc chất lượng phụ thuộc vị trí trong lúc hai client cùng hoạt động.

Để phân biệt:

1. So retry và PHY rate của từng client từ phía AP, cùng RSSI uplink và downlink nếu có.
2. Quan sát khi client A hoặc B tạm giảm traffic trong điều kiện thử nghiệm cho phép; xem lỗi của client kia có thay đổi không.
3. Dùng capture ở vị trí AP và client hoặc khả năng phân tích RF để xác định điều kiện gửi khung và khoảng chồng lấn. Một capture duy nhất không nhìn thấy khung của cả hai client có thể bỏ sót.
4. Kiểm tra thiết kế phủ sóng, vị trí AP, airtime và cơ chế bảo vệ phù hợp, không tùy ý bật RTS/CTS trên toàn mạng mà chưa biết overhead và thiết bị hỗ trợ.

Không có một counter “hidden node detected” chung được chuẩn hóa cho mọi thiết bị. Đây thường là **giả thuyết suy từ nhiều phép đo**, không chỉ từ một chỉ số retry.

### 10.2. Client ở rìa phủ sóng và sticky client

Một client giữ kết nối với AP xa (*sticky client*) thay vì chuyển sang AP gần hơn có thể có RSSI thấp, MCS thấp, retry cao và dùng nhiều airtime. Nhưng nguyên nhân còn có thể là chính sách roaming của client, thiết kế công suất AP, thiếu vùng phủ hoặc mức roaming threshold không phù hợp.

Không ép mọi client roam bằng cách tăng **minimum RSSI** hoặc giảm công suất vô điều kiện; chính sách đó có thể tạo vùng không phủ sóng, đặc biệt cho thiết bị IoT công suất yếu. Trước hết khảo sát RSSI/SNR ở các vị trí làm việc, BSSID mà client chọn và log roaming. Kiểm chứng bằng một nhóm client đại diện và theo dõi tính liên tục của ứng dụng (như VoIP).

### 10.3. Wi-Fi 6/6E/7 không loại bỏ tranh chấp

OFDMA, MU-MIMO, BSS coloring và cơ chế thế hệ mới có thể cải thiện sử dụng radio trong điều kiện tương thích, nhưng không tạo thêm phổ vô hạn hoặc làm biến mất nguồn nhiễu mạnh. Tác dụng còn phụ thuộc AP, client, firmware, cấu hình, băng tần và loại traffic. Nhiều thiết bị đời cũ kết nối cùng radio vẫn cần được xét trong phân tích airtime và roaming.

## 11. Nhận diện quá nhiều thiết bị theo năng lực thực tế

Một AP được quảng cáo hỗ trợ số lượng client lớn không có nghĩa mọi client có thể đồng thời xem video hoặc gọi thoại chất lượng cao. Nên xem “quá nhiều” như **vượt mục tiêu dịch vụ dưới tải hiện tại**, không chỉ vượt một con số sản phẩm.

### 11.1. Mô hình nguyên nhân

~~~mermaid
flowchart LR
    A["Nhiều client hoạt động"] --> D["Tăng nhu cầu airtime"]
    B["PHY rate/MCS thấp"] --> D
    C["Retry và management overhead"] --> D
    D --> E["CCA busy / queue / delay tăng"]
    E --> F["RTT, jitter, timeout ứng dụng tăng"]
    G["Uplink/AP CPU hoặc chính sách"] --> F
~~~

Từ sơ đồ, khi thấy RTT tăng cần xác định liệu **airtime bão hòa** hay **uplink/AP/ứng dụng** tạo độ trễ. Hai nhóm có thể đồng thời tồn tại. Nếu airtime thấp nhưng p95 HTTP cao và WAN/uplink đầy, ưu tiên điều tra đường phía sau AP.

### 11.2. Chỉ dấu đáng tin cậy hơn số associated clients

- **Số client active theo radio** trong cửa sổ đo, không chỉ số client đã kết nối.
- **Airtime per station** và tổng radio airtime: thiết bị nào chiếm nhiều thời gian phát/nhận?
- **Traffic class:** thoại/video nhạy jitter khác lưu lượng bulk; quan sát queue/QoS và delay.
- **Retry và PHY rate theo station:** một nhóm client yếu làm tăng airtime trên mỗi byte hay không?
- **CCA busy và neighboring BSS usage:** có phải busy từ thiết bị của mình hay từ môi trường chung?
- **AP CPU/memory và wired uplink:** có giới hạn ngoài radio đang xuất hiện cùng thời điểm không?
- **Experience metrics:** RTT tới gateway, DNS/TCP/TLS/HTTP, packet loss và tính liên tục ứng dụng.

Một radio có 90 clients và busy 25% vẫn có thể phục vụ tốt workload hiện tại; radio khác có 20 clients và busy 95% có thể quá tải. Cần nhìn **mức sử dụng thực**, không chỉ tổng số.

### 11.3. Giải pháp phải phù hợp nguyên nhân

Khi thực sự nghẽn airtime, có thể cân nhắc:

- Phân phối client hỗ trợ sang 5/6 GHz khi thiết kế và chính sách cho phép; xem lại band steering và client capability.
- Tối ưu kênh, độ rộng kênh và vị trí AP theo RF survey để giảm contention và cải thiện reuse.
- Tăng năng lực phủ sóng bằng AP bổ sung hoặc thay đổi bố trí, **đồng thời lập lại channel plan/công suất**, vì thêm AP cùng kênh cũng có thể tăng tranh chấp.
- Giảm lưu lượng nền không cần thiết, tối ưu ứng dụng, multicast/broadcast và số SSID nếu management overhead thực sự đáng kể.
- Xem xét độ phủ và client tốc độ thấp; xử lý nguồn retry/hidden node thay vì dùng load balancing để che sự cố tín hiệu.
- Kiểm tra QoS/airtime fairness có đáp ứng yêu cầu ứng dụng, nhưng không coi mọi tính năng controller là thuốc chữa chung.

Mỗi thay đổi đều cần quan sát trước/sau và điều kiện rollback. Không đặt ngưỡng bắt buộc loại thiết bị dựa trên RSSI hoặc cấm băng 2,4 GHz khi chưa kiểm tra thiết bị IoT, voice, an toàn và phạm vi phủ.

## 12. Ba tình huống chẩn đoán thực tế

### Tình huống A — Đồng kênh 2,4 GHz trong văn phòng đông người

**Triệu chứng giả định:** người dùng ở một tầng có Internet chậm vào giờ họp. Các máy trên 5 GHz ít ảnh hưởng hơn, thiết bị cố định trên 2,4 GHz chậm rõ. Ba AP cùng một tầng phát 2,4 GHz, đều chọn kênh 1 và nhiều BSS lân cận cũng mạnh trên kênh 1.

**Quan sát trong 10 phút:**

| Chỉ số radio 2,4 GHz | Giờ ít tải | Giờ họp |
| --- | ---: | ---: |
| CCA busy | 28% | 88% |
| Active clients | 8 | 34 |
| Retry theo controller | 7% | 19% |
| p95 RTT tới gateway | 14 ms | 155 ms |
| Uplink Ethernet utilization | 12% | 21% |

**Phân tích:** tải active và busy tăng đồng thời, uplink chưa bão hòa theo số liệu trên. Kế hoạch đồng kênh có thể tạo tranh chấp lớn, nhưng cần xem channel width, airtime do neighbor BSS, client MCS và nguồn RF khác; không kết luận từ “ba AP cùng kênh” riêng lẻ.

**Thử nghiệm có kiểm soát:** khảo sát kế hoạch kênh trên cả tầng, thay kênh **một radio** trong maintenance window theo kênh/độ rộng hợp lệ, lưu lịch thay đổi, đo lại CCA busy, retries và RTT ở điểm đo cũ. Phối hợp tránh khiến AP lân cận chồng lấn mới. Nếu hỗ trợ, thử một nhóm client ở 5 GHz để tạo đối chứng, ghi khác biệt về coverage và số client.

**Kết quả giả định:** tại khu vực kiểm thử, busy giảm từ 88% xuống 49%, retry và p95 RTT giảm ở mức tải tương đương; các khu vực lân cận không tăng lỗi. Kết luận được hỗ trợ là **điều chỉnh phân bổ kênh làm giảm tranh chấp airtime** trong điều kiện đo, cần theo dõi thêm giờ cao điểm.

### Tình huống B — Channel busy cao nhưng không có nhiều Wi-Fi traffic được giải mã

**Triệu chứng giả định:** gần một phòng thiết bị, Wi-Fi 2,4 GHz chập chờn theo khung giờ cố định. Controller ghi CCA busy tăng đột ngột từ 20% lên 85%; traffic BSS của tổ chức vẫn thấp và số client không thay đổi đáng kể.

**Thu thập bằng chứng:**

1. Đo CCA busy, retry và SNR/RSSI theo cùng timeline.
2. Chụp spectrum waterfall tại khu vực ảnh hưởng; xem công suất và dạng tín hiệu bất thường trùng thời điểm.
3. Khảo sát BSSID và hoạt động Wi-Fi lân cận để tránh nhầm với neighbor đang phát nhiều frame.
4. So một thiết bị ở xa khu vực với một thiết bị gần nguồn nghi vấn.
5. Nếu có cơ sở, phối hợp nhân sự quản lý thiết bị liên quan làm phép thử bật/tắt hoặc chuyển vị trí **được phép và an toàn**; không tự can thiệp thiết bị bên thứ ba.

**Bằng chứng giả định:** spectrum cho thấy tín hiệu phát xung không giải mã được là Wi-Fi tại đúng dải tần, trùng thời điểm retry tăng; khi thiết bị thử nghiệm được ngắt theo quy trình, tín hiệu và CCA busy giảm.

**Kết luận:** có bằng chứng ủng hộ **nhiễu RF ngoài traffic Wi-Fi đã giải mã**. Tên và nguồn chính xác chỉ được ghi khi phép thử, vị trí và thiết bị phù hợp xác nhận. Giải pháp có thể gồm xử lý nguồn phát, đổi băng/kênh hợp lệ hoặc bố trí lại thiết bị sau khảo sát.

### Tình huống C — Số client lớn nhưng cổ chai là airtime của nhóm client chậm

**Triệu chứng giả định:** AP phục vụ 95 thiết bị kết nối, trong đó 70 máy tính bảng hoạt động đồng thời trong giờ đào tạo. Mạng bị jitter cao dù wired uplink còn nhiều dung lượng.

**Số liệu minh họa:**

| Chỉ số | Trước tối ưu |
| --- | ---: |
| Associated clients | 95 |
| Active clients | 72 |
| Radio channel busy | 91% |
| Tổng radio throughput | 52 Mbit/s |
| Nhóm 12 client xa AP | Khoảng 48% airtime của BSS |
| Retry rate nhóm client xa | Cao hơn rõ so với nhóm gần |
| Wired uplink | Khoảng 24% khả năng đường truyền |

**Phân tích:** không thể nói “95 client là quá giới hạn phần cứng” chỉ từ số lượng. Bằng chứng hướng tới nhu cầu airtime cao và một nhóm ở rìa vùng phủ cần nhiều thời gian truyền/retry, trong khi uplink chưa nghẽn.

**Thử nghiệm:** khảo sát vùng phủ, log MCS/RSSI và airtime; bố trí thử nhóm 12 client gần AP hơn **mà không đổi cùng lúc cấu hình AP**, hoặc phân phối client tương thích sang radio khác theo thiết kế đã xác minh. So ở lượt học với cùng cỡ workload và số active clients.

**Kết quả giả định:** nhóm client chuyển vị trí có MCS tốt hơn, retry/airtime giảm, p95 RTT và jitter cải thiện dù số associated không giảm nhiều. Đây là bằng chứng **phân phối vị trí/chất lượng link và airtime** quan trọng hơn con số 95 đơn lẻ.

## 13. Những lỗi suy luận thường gặp

| Kết luận vội | Vấn đề | Cách kiểm chứng đúng |
| --- | --- | --- |
| “Sóng mạnh nên Wi-Fi không thể là nguyên nhân.” | RSSI không phản ánh thời gian kênh bận, retry, noise burst, roaming. | Đo CCA busy, SNR, retries, active airtime theo radio/client. |
| “Thấy 20 SSID tức chắc chắn nhiễu nặng.” | Scan chỉ đếm mạng giải mã được, thiếu airtime, tín hiệu và tải. | Đo BSSID/kênh/RSSI, utilization, airtime và phổ nếu cần. |
| “Nhiều AP cùng kênh đều sai.” | Đồng kênh có thể là kế hoạch tái sử dụng hợp lệ; vấn đề là tải và cạnh tranh. | Kiểm tra CCA busy, phân bố BSS, tỷ lệ lỗi và coverage. |
| “Client count cao là quá tải.” | Associated khác active; workload và PHY rate quyết định airtime. | Ghi active count, per-client airtime, queue, uplink và trải nghiệm. |
| “Retry cao nên thiết bị phát sóng hỏng.” | Retry còn do SNR, hidden node, interference, congestion, roaming. | Phân nhóm theo client/vị trí, đo RF, đối chiếu log/capture. |
| “Channel busy 90% là nhiễu ngoài Wi-Fi.” | Busy gồm cả phát của mình và các BSS Wi-Fi khác. | Ghép airtime own/neighbor, spectrum và throughput. |
| “Chuyển 5 GHz thành công nên 2,4 GHz bị nhiễu.” | Chuyển band cũng đổi radio, độ phủ, client count, channel width. | Ghi các yếu tố thay đổi và kiểm tra nguyên nhân bằng số liệu 2,4 GHz. |
| “Thêm AP sẽ hết nghẽn.” | Thêm AP thiếu quy hoạch có thể tăng co-channel contention và beacon overhead. | RF survey, channel reuse, công suất, mật độ active clients. |
| “Tăng TX power tối đa sẽ cải thiện.” | Downlink mạnh hơn có thể làm cell quá lớn; uplink client yếu vẫn lỗi, roaming kém. | Đo hai chiều RSSI/SNR, vùng phủ và per-client retries. |
| “Ping hoặc speedtest một lần tốt nghĩa là đã hết.” | Lỗi tải cao/gián đoạn có thể không xuất hiện trong mẫu. | Lấy mẫu qua giờ cao điểm, cùng ứng dụng và điều kiện trước lỗi. |
| “CURL timeout chứng minh Wi-Fi lỗi.” | Timeout còn do DNS, WAN, TCP, TLS, upstream, HTTP/app. | Ghi pha đầu tiên thất bại, đo gateway/uplink và log. |
| “Đổi ba kênh cùng lúc rồi thấy tốt là biết nguyên nhân.” | Không tách được biến nào tạo cải thiện hoặc tác động neighbor. | Từng thay đổi có baseline, đối chứng, rollback và post-change. |

## 14. Biên bản chẩn đoán mẫu

Mẫu này giúp đồng nghiệp ở ca sau kiểm chứng được điều đã đo thay vì chỉ đọc “Wi-Fi yếu”:

~~~text
INCIDENT / MỤC TIÊU:
Thời gian bắt đầu, thời gian đo và múi giờ:
Nhóm người dùng, khu vực, ứng dụng, mức ảnh hưởng:
Triệu chứng có timestamp (auth, DHCP, DNS, TCP, TLS, HTTP, jitter...):
Điểm đo / thiết bị / OS / driver:

ĐỊNH DANH KẾT NỐI:
SSID, BSSID, AP/radio, band, channel, channel width:
Client interface và vị trí, roaming/association events:
RSSI phía client, RSSI phía AP, noise/SNR (nếu có):
PHY rate/MCS, NSS, client capability nếu có:

CỬA SỔ BASELINE:
t0, t1 và thời lượng:
Channel active time delta, busy time delta, busy %:
Airtime AP/neighbor/client (định nghĩa metric):
Associated clients / active clients:
Throughput up/down, radio/AP CPU, wired uplink:
TX retries/failed frames và định nghĩa mẫu số:
RTT/p95, packet loss, app timeout và log liên quan:
Danh sách neighbor BSSID/kênh; phổ non-Wi-Fi nếu có:
Counters reset/missing/driver limitations:

GIẢ THUYẾT VÀ ĐỐI CHỨNG:
Nhiễu đồng kênh / chồng lấn / non-Wi-Fi / airtime / uplink:
Dấu hiệu ủng hộ và dấu hiệu chưa phù hợp:
Biến kiểm tra duy nhất và dự đoán nếu giả thuyết đúng:
Nhóm đối chứng, phương pháp đo, rủi ro thay đổi:

POST-CHANGE:
Thay đổi, người thực hiện, thời điểm, rollback:
t2, t3, busy/airtime/retry/client/throughput:
Mức tải và điều kiện có tương đương trước thay đổi?
Các nhóm người dùng và AP lân cận có bị ảnh hưởng?
DNS/TCP/TLS/HTTP và ứng dụng đã kiểm tra thành công?
Thời gian theo dõi qua giờ cao điểm hoặc chu kỳ lỗi:

KẾT LUẬN:
Nguyên nhân đã chứng minh / còn giả thuyết:
Dữ liệu thiếu, giới hạn phép đo:
Kế hoạch tiếp tục giám sát và tiêu chí đóng:
~~~

Câu kết luận tốt: **“Trong khoảng 14:00–14:10, radio 2,4 GHz của AP-1 có CCA busy 87%, 54 active clients và retry theo controller tăng lên 22%; wired uplink chỉ sử dụng 26%. Số liệu ủng hộ giả thuyết tranh chấp airtime, nhưng cần phân tách đóng góp của BSS lân cận và nhóm client tốc độ thấp trước khi thay kênh.”**

## 15. Bài tập tự kiểm tra

### Bài 1 — Tính channel busy đúng cửa sổ

Một radio có `active=100.000 ms, busy=25.000 ms` ở `t0`, và `active=160.000 ms, busy=73.000 ms` ở `t1`. Hãy tính busy% trong cửa sổ và nêu ý nghĩa.

**Đáp án gợi ý:**

~~~text
Delta active = 60.000 ms
Delta busy   = 48.000 ms
Channel busy = 48.000 / 60.000 × 100% = 80%
~~~

Nghĩa là radio ghi nhận kênh bận 80% thời gian quan sát. Chưa thể biết busy do BSS của mình, Wi-Fi hàng xóm hay thiết bị RF khác nếu không có số liệu bổ sung.

### Bài 2 — Đếm SSID hay đếm airtime?

Hai AP đều báo 50 clients. AP A có 8 active, busy 22%; AP B có 43 active, busy 89% và retry tăng. AP nào có dấu hiệu tải RF đáng lo hơn?

**Đáp án gợi ý:** AP B. Nhưng cần kiểm tra các nguồn busy, PHY/MCS, airtime per station, neighbor BSS, uplink và trải nghiệm trước khi kết luận chính xác AP quá tải hay nhiễu.

### Bài 3 — Co-channel khác adjacent-channel thế nào?

Hai BSS phát cùng kênh nhưng nghe được nhau; hai BSS khác có phổ chồng lấn một phần và khó giải mã tín hiệu của nhau. Sự khác biệt về ảnh hưởng thường là gì?

**Đáp án gợi ý:** Trong đồng kênh và nghe được nhau, cơ chế CCA/backoff giúp chia sẻ airtime, làm tăng chờ và giảm năng lực hữu ích khi tải cao. Với phổ chồng lấn, tín hiệu có thể gây nhiễu trong khi cơ chế phối hợp không hiệu quả, dẫn tới retries/lỗi nhiều hơn tùy vị trí/công suất. Cần đo vì cả hai có thể cùng xuất hiện.

### Bài 4 — “Không nhìn thấy SSID nào nhưng channel busy cao”

Một kỹ sư dùng app quét SSID thấy ít mạng nhưng AP báo CCA busy 85%. Có thể xác nhận nguồn là thiết bị không phải Wi-Fi chưa?

**Đáp án gợi ý:** Chưa. Scan có thể bỏ sót BSS, mức CCA còn gồm phát của AP/clients và Wi-Fi neighbor. Cần đọc airtime và traffic BSS, spectrum analyzer hoặc RF telemetry, thử đối chứng theo thời gian/vị trí.

### Bài 5 — Vì sao RSSI đẹp mà VoIP giật?

Client báo RSSI `-54 dBm`, nhưng p95 RTT và jitter tăng cao lúc lớp học bắt đầu; busy từ 20% lên 93%, retry cũng tăng. Kết luận hợp lý?

**Đáp án gợi ý:** Tín hiệu mạnh không loại trừ tranh chấp kênh, nhiễu, hidden node hay tải lớn. Dữ liệu ủng hộ vấn đề airtime vào giờ đông; tiếp tục xem active clients, MCS/airtime, queue và uplink, so VoIP trước/sau trong tải tương đương.

### Bài 6 — Retry rate của hai hãng

Controller X hiển thị “20% retries”; thiết bị Y cung cấp `tx retries=3.000` và `tx packets=20.000`. Có thể tuyên bố Y tốt hơn X vì “15% < 20%” không?

**Đáp án gợi ý:** Không. Mẫu số và định nghĩa retry của X/Y chưa rõ và có thể khác nhau (frame retry, attempts, aggregated data, unicast...). Cần tài liệu định nghĩa, cửa sổ quan sát, điều kiện tải và PHY/MCS tương đương trước khi so.

### Bài 7 — Đổi channel width có đồng thời thay điều gì?

Một đội giảm width 2,4 GHz từ 40 xuống 20 MHz và chuyển nhiều client sang 5 GHz cùng lúc. Ứng dụng nhanh hơn. Có thể nói chắc chỉ nhờ giảm width?

**Đáp án gợi ý:** Không. Đã thay ít nhất hai yếu tố (width và phân phối client), có thể còn thay CCA/coverage. Ghi cải thiện sau thay đổi tổng hợp; nếu cần biết tác dụng từng yếu tố, thử theo từng bước có kiểm soát và đo cùng chỉ số.

### Bài 8 — Uplink hay vô tuyến?

AP radio busy chỉ 18%, RSSI/retry tương đối ổn, nhưng tất cả client chậm khi wired uplink đạt 98% và output drops tăng. Ưu tiên kiểm tra đâu?

**Đáp án gợi ý:** Ưu tiên uplink Ethernet, queue/QoS, gateway và traffic liên quan; radio chưa có bằng chứng bão hòa. Chẩn đoán đầy đủ vẫn cần kiểm tra IP/TCP/ứng dụng và không giả định nguyên nhân chỉ từ một counter.

## 16. Checklist xác minh sau xử lý

- [ ] Đã ghi đúng SSID/BSSID, radio, band, kênh, channel width và nhóm client tại điểm đo.
- [ ] Có baseline cùng timestamp: active client count, CCA busy, airtime, retries/failed frames, RSSI/SNR, throughput, queue/uplink và ứng dụng.
- [ ] Hiểu định nghĩa từng metric theo thiết bị; không nhầm channel busy với non-Wi-Fi interference, không nhầm associated với active clients.
- [ ] Chỉ thay đổi yếu tố đã xác định hoặc ghi rõ khi bắt buộc thay nhiều yếu tố; có quyền thay đổi và phương án rollback.
- [ ] Đã quan sát lại trong cửa sổ **tương đương về thời gian, vị trí, số active clients và tải**, kiểm tra counter reset/kênh mới và giới hạn phép đo.
- [ ] Đã kiểm tra không tạo vấn đề mới trên radio/AP lân cận, đặc biệt khi đổi kênh, công suất, thêm AP hoặc chuyển band.
- [ ] Đã xác minh trải nghiệm thật: association/auth, DHCP/DNS, IP/TCP, TLS/HTTP, độ trễ/jitter/packet loss của nhóm người dùng từng bị ảnh hưởng.
- [ ] Nếu lỗi theo chu kỳ hoặc chỉ dưới tải, đã theo dõi qua đúng chu kỳ/tải từng gây lỗi trước khi đóng ticket.
- [ ] Báo cáo nói rõ điều đã chứng minh, giả thuyết còn lại, dữ liệu thiếu và kế hoạch giám sát tiếp.

**Nguyên tắc cuối cùng:** “Nhiều mạng”, “nhiều client” và “vạch sóng đầy” chỉ là **mô tả**. Kết luận chẩn đoán phải dựa trên **ai đang sử dụng airtime, kênh bận vì điều gì, mức tín hiệu/chất lượng link ra sao, lỗi tăng vào lúc nào và ứng dụng bị ảnh hưởng ở tầng nào**. Khi mỗi giả thuyết đi kèm một phép đo có đối chứng, bạn có thể cải thiện Wi-Fi mà không phải thay kênh, tăng công suất hay bổ sung AP theo phỏng đoán.

