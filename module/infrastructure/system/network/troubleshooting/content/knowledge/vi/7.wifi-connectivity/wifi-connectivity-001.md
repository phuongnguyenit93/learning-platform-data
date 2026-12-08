# Đánh giá cường độ tín hiệu, tỷ lệ tín hiệu trên nhiễu và chất lượng liên kết

Wi-Fi “đầy vạch” vẫn có thể chậm, rớt kết nối hoặc không mở được ứng dụng. Ngược lại, một máy báo tín hiệu trung bình vẫn có thể chạy ổn định khi môi trường vô tuyến ít nhiễu và nhu cầu băng thông thấp. Muốn chẩn đoán đúng, cần phân biệt **mức tín hiệu thu được**, **tín hiệu so với nhiễu**, **mức tranh chấp kênh**, **lỗi truyền lại** và **chất lượng dịch vụ thật**. Mỗi phép đo trả lời một câu hỏi khác nhau.

Bài này thuộc chương **Kết nối Wi-Fi** của module `NETWORK_TROUBLESHOOTING`. Mục tiêu là rèn quy trình xác định triệu chứng, phạm vi ảnh hưởng rồi kiểm tra lớp vô tuyến, IP, DNS, TCP, TLS và HTTP để khoanh vùng nguyên nhân bằng bằng chứng, thay vì thay đổi kênh hoặc tăng công suất phát theo phỏng đoán.

Sau bài học, bạn có thể:

- Diễn giải RSSI/mức công suất thu, noise floor, SNR, channel utilization, PHY rate, packet retry và roaming.
- Tính SNR đúng đơn vị dB và hiểu tại sao chỉ nhìn RSSI hoặc số vạch sóng không đủ.
- Thu cùng một nhóm số liệu từ máy khách, điểm truy cập (AP) và điểm đối chứng theo thời gian.
- Phân biệt tín hiệu yếu với nhiễu, nghẽn airtime, vấn đề uplink, roaming và sự cố IP/DNS/TCP/TLS/HTTP.
- Thiết kế phép thử có thể tái hiện, ghi kết luận có giới hạn và kiểm chứng hiệu quả sau khi khắc phục.

> **Nguyên tắc:** Một giá trị RSSI hoặc SNR là bằng chứng về điều kiện thu sóng tại **một thời điểm, ở một hướng và trên một thiết bị**. Chẩn đoán chất lượng Wi-Fi phải gắn giá trị đó với kết quả truyền gói và trải nghiệm dịch vụ trong cùng khoảng thời gian.

## 1. Mô hình đường đi và phạm vi lỗi Wi-Fi

Một yêu cầu HTTPS qua Wi-Fi thường đi qua các ranh giới sau:

```text
Ứng dụng trên laptop
    │  DNS, TCP/TLS, HTTP
    ▼
Bộ điều hợp Wi-Fi máy khách
    │  Vô tuyến: RSSI, SNR, MCS, retransmission, airtime, roaming
    ▼
Access Point (AP) / radio
    │  Ethernet uplink hoặc wireless backhaul (tùy kiến trúc)
    ▼
Switch / gateway / DHCP / DNS / firewall / VPN
    │
    ▼
Dịch vụ nội bộ hoặc Internet
```

Một triệu chứng “mất Wi-Fi” có thể thuộc các giai đoạn khác nhau:

| Triệu chứng | Vùng cần bắt đầu kiểm tra | Ví dụ giả thuyết |
|---|---|---|
| Máy không thấy SSID mong đợi | Sóng vô tuyến, scan, band/channel, thiết bị phát | Client không hỗ trợ band/kênh; AP tạm ngừng phát hoặc ngoài vùng phủ |
| Thấy SSID nhưng không kết nối được | Association, xác thực, bảo mật | Sai credential, 802.1X/RADIUS, yêu cầu WPA/PMF không tương thích |
| Đã kết nối Wi-Fi nhưng không có IP hợp lệ | DHCP, VLAN, địa chỉ và gateway | DHCP hết pool, relay lỗi, VLAN gán không đúng |
| Có IP/gateway, ping gateway lúc được lúc mất | Liên kết vô tuyến, airtime, AP/uplink | RSSI yếu, nhiễu, retry cao, AP đang quá tải hoặc uplink lỗi |
| Wi-Fi và truy cập gateway tốt nhưng DNS lỗi | DNS resolver và đường tới resolver | DNS timeout hoặc split DNS qua VPN |
| TCP kết nối được nhưng HTTPS báo lỗi | TLS/HTTP/ứng dụng | Chứng chỉ, proxy, xác thực hoặc upstream lỗi |

**Không gán lỗi cho Wi-Fi chỉ vì máy đang dùng Wi-Fi.** Đầu tiên xác định phạm vi: một máy hay nhiều máy, một SSID hay mọi SSID, một AP/BSSID hay nhiều AP, một band hay tất cả, di chuyển hay đứng yên, lỗi giờ cao điểm hay liên tục. Dùng máy nối Ethernet cùng mạng làm đối chứng nếu điều kiện triển khai cho phép.

## 2. Hiểu đúng RSSI, dBm, noise floor và SNR

### 2.1. Công suất tín hiệu thu và RSSI

`RSSI` (*Received Signal Strength Indicator*) là chỉ báo mức tín hiệu thu của thiết bị vô tuyến. Trong thực tế, nhiều công cụ hiển thị `signal: -65 dBm` để biểu diễn công suất nhận; một số API lại trả **RSSI dạng thang điểm riêng của driver** hoặc phần trăm “Signal” không chuẩn hóa. Vì vậy phải ghi tên công cụ và đơn vị trước khi so sánh.

`dBm` là đơn vị logarit của công suất so với 1 mW:

```text
P(dBm) = 10 × log10(P(mW) / 1 mW)
P(mW)  = 10^(P(dBm)/10)
```

Với tín hiệu Wi-Fi thông thường, giá trị thường là số âm:

- `-50 dBm` mạnh hơn `-60 dBm`.
- `-60 dBm` mạnh hơn `-70 dBm`.
- Chênh lệch **10 dB** tương ứng tỉ số công suất **10 lần**, nhưng **không** đồng nghĩa tốc độ Wi-Fi tăng gấp 10.
- Khi thiết bị hiển thị “75% signal”, không thể đổi trực tiếp sang `-65 dBm` bằng một công thức chung cho mọi hãng.

Một cách nhớ đơn giản: với các số âm, **giá trị càng gần 0 dBm thì công suất tín hiệu nhận càng lớn**. Tuy nhiên mạnh hơn chưa chắc tốt hơn nếu kênh bị nghẽn hoặc nhiều frame phải truyền lại.

### 2.2. Noise floor là gì?

**Noise floor** là mức công suất nền mà radio/driver ước lượng trong băng tần/kênh đang quan sát. Nó chịu ảnh hưởng nhiễu nhiệt, thiết bị vô tuyến khác và cơ chế đo của chipset. Ví dụ driver báo `noise: -92 dBm` hoặc `-88 dBm`.

- `-92 dBm` là mức nền thấp hơn (yên tĩnh hơn) so với `-82 dBm` nếu hai phép đo tương đương.
- Không phải mọi máy khách/driver đều báo noise floor, và các thiết bị có thể tính khác nhau.
- **Nhiễu gây tranh chấp không luôn làm tăng noise floor**: một mạng Wi-Fi lân cận phát frame hợp lệ có thể làm kênh bận qua cơ chế CSMA/CA, dù giá trị noise ít thay đổi.

Vì thế cần đo cả **channel utilization/airtime busy** và **retries**, đặc biệt khi RSSI/SNR vẫn có vẻ tốt.

### 2.3. SNR: tỉ số tín hiệu trên nhiễu

`SNR` (*Signal-to-Noise Ratio*) là tỉ số công suất tín hiệu mong muốn và công suất nhiễu. Khi **cả hai cùng biểu diễn bằng dBm** và cùng cách đo, hiệu là giá trị dB:

```text
SNR (dB) = công suất tín hiệu (dBm) - công suất nhiễu (dBm)
```

**Ví dụ 1:**

```text
Signal = -62 dBm
Noise  = -92 dBm
SNR    = -62 - (-92) = 30 dB
```

**Ví dụ 2:**

```text
Signal = -67 dBm
Noise  = -83 dBm
SNR    = -67 - (-83) = 16 dB
```

Hai máy có RSSI khá gần nhau nhưng máy thứ hai có nền nhiễu cao hơn nhiều, nên SNR thấp hơn. Với các điều kiện và radio tương đương, SNR thấp làm khả năng duy trì điều chế bậc cao thấp hơn, dễ giảm PHY rate hoặc tăng retry.

**Lưu ý kỹ thuật:**

1. `dBm` đo công suất tuyệt đối tương đối 1 mW; `dB` diễn tả tỉ số. Đừng viết “SNR = 30 dBm”.
2. Công thức hiệu hai số dBm chỉ hợp lệ khi dữ liệu signal/noise là đại lượng công suất tương thích. Không trừ “80% signal” với “-92 dBm noise”.
3. Một số bảng điều khiển AP hiển thị `SNR` đã được driver tính; hãy ưu tiên số đó khi rõ định nghĩa, không tự trừ một RSSI từ client với noise đo ở AP khác.
4. `SINR` là tỉ số tín hiệu trên tổng nhiễu **và can nhiễu**; không hoàn toàn đồng nghĩa SNR. Thiết bị có thể dùng tên hiển thị khác nhau, nên cần xem tài liệu giải thích metric của hệ thống đang dùng.

### 2.4. Ngưỡng tham khảo: dùng để sàng lọc, không dùng làm chuẩn tuyệt đối

Những mốc dưới đây là **quy ước kinh nghiệm để ưu tiên kiểm tra**, không phải ngưỡng bảo đảm cho mọi chuẩn Wi-Fi, client, AP, băng tần, loại traffic và môi trường.

| Chỉ số | Giá trị tham khảo | Cách hiểu thận trọng |
|---|---|---|
| RSSI khoảng `-50` đến `-60 dBm` | Tín hiệu nhận tương đối mạnh | Vẫn có thể nghẽn kênh, mất gói, lỗi uplink |
| RSSI khoảng `-65 dBm` | Thường là mục tiêu thiết kế ở nhiều môi trường cần thoại/ứng dụng nhạy trễ | Phải đo SNR, retries, throughput và nhu cầu thực |
| RSSI khoảng `-70` đến `-75 dBm` | Bắt đầu cần chú ý khi ứng dụng yêu cầu ổn định cao | Một số ứng dụng lưu lượng thấp vẫn hoạt động tốt |
| RSSI yếu hơn khoảng `-80 dBm` | Có nguy cơ PHY rate giảm, roaming/chập chờn tùy thiết bị | Không khẳng định chắc chắn mất kết nối |
| SNR khoảng `25–30 dB` hoặc hơn | Thường tạo dư địa tốt cho nhiều kiểu truyền | Không bảo đảm tốc độ tối đa hoặc airtime rảnh |
| SNR khoảng `15–20 dB` | Có thể đủ cho một số mức điều chế và ứng dụng | Cần đo MCS, PER/retries, latency thực |
| SNR dưới khoảng `10 dB` | Nguy cơ chất lượng kết nối thấp hơn, tùy radio/chuẩn | Không dùng ngưỡng này làm tiêu chí cố định cho mọi thiết bị |

Một nhà vận hành tốt dựa vào **baseline và yêu cầu dịch vụ tại địa điểm thực**, ví dụ thoại cần jitter/loss thấp trong lúc di chuyển, còn cảm biến gửi vài byte mỗi phút chịu điều kiện vô tuyến khác. Mục tiêu vùng phủ phải được thiết kế và đo tại vị trí, chiều cao, hướng đặt thiết bị tương ứng với người dùng thật.

## 3. Chất lượng liên kết không chỉ là RSSI/SNR

### 3.1. PHY rate, MCS và thông lượng ứng dụng

**PHY rate** hoặc link rate là tốc độ truyền danh nghĩa được thương lượng ở lớp vật lý. Nó phụ thuộc chuẩn Wi-Fi, độ rộng kênh, số spatial streams, MCS (điều chế và mã hóa), guard interval, thiết bị và điều kiện vô tuyến.

**Throughput thực** thấp hơn PHY rate vì cần airtime cho preamble, MAC framing, ACK, contention, retransmission, traffic quản lý và những thành phần khác. Ngoài ra, AP chia sẻ môi trường vô tuyến với nhiều client.

Ví dụ, máy hiển thị `tx bitrate: 866.7 Mbit/s` **không** có nghĩa ứng dụng có thể truyền 866.7 Mb/s tới Internet. Đường đi còn phụ thuộc AP uplink, router, máy chủ đo, protocol, TCP congestion control và tải chung.

### 3.2. Retries, packet errors và frame loss

Wi-Fi sử dụng cơ chế ACK và truyền lại ở lớp MAC trong nhiều kiểu frame unicast. Nếu receiver không nhận/không ACK được, transmitter có thể thử lại theo giới hạn của chuẩn/driver.

**Tỷ lệ retry cao** có thể chỉ ra frame khó truyền thành công ngay lần đầu, do RSSI/SNR yếu, nhiễu, hidden node, contention hoặc cấu hình/driver. Nhưng phải xem:

- Bộ đếm là **số lần retry**, **số frame có retry** hay **tỷ lệ phần trăm**? Hai định nghĩa không tương đương.
- Bộ đếm ở **phía phát nào**: client TX hay AP TX?
- Đây là số liệu tích lũy từ khi radio hoạt động hay tốc độ tăng trong khoảng đo?
- Trong cùng khoảng đó có bao nhiêu frame, byte, lỗi và lưu lượng ứng dụng?

Một tỷ lệ 30% retry trong 60 giây có ý nghĩa khác 30 lần retry tích lũy sau một tuần. Đo delta cùng mốc thời gian.

### 3.3. Channel utilization, airtime và can nhiễu

Kênh Wi-Fi chia sẻ thời gian sử dụng môi trường vô tuyến. **Channel utilization** là phần thời gian kênh được xem là bận theo cách đo của radio/AP; giá trị cao làm tăng chờ đợi trước khi phát, kể cả khi RSSI tốt.

Ba tình huống cần phân biệt:

| Quan sát | Giải thích hợp lý cần kiểm chứng |
|---|---|
| RSSI mạnh, SNR tốt, channel utilization cao và latency tăng giờ cao điểm | Nghẽn airtime do nhiều trạm/AP/traffic hoặc nguồn tín hiệu làm CCA busy |
| RSSI vừa phải, noise floor cao, MCS thấp và retry cao | Nhiễu nền/can nhiễu làm giảm chất lượng giải mã |
| RSSI tốt và channel utilization thấp nhưng ứng dụng chậm | Có thể lỗi uplink, DHCP/DNS/TLS/HTTP, server, proxy hoặc chính sách; kiểm tra tiếp lớp trên |

**Co-channel interference (CCI)**, khi nhiều mạng cùng kênh phải chia airtime, không hẳn là nhiễu RF phá hỏng tín hiệu; trong nhiều trường hợp là tranh chấp thời gian phát. **Adjacent-channel interference (ACI)** hoặc nguồn không phải Wi-Fi có thể làm giải mã khó hơn. Điều chỉnh kênh/băng thông phải dựa trên khảo sát thật và quy định dải tần địa phương.

### 3.4. Chất lượng hai chiều và hiện tượng bất đối xứng

RSSI mà **client** báo thường là mức tín hiệu nhận từ AP; RSSI mà **AP** báo cho một station phản ánh tín hiệu AP nhận từ client. Hai hướng có thể khác nhau do công suất phát, antenna, đường truyền, vị trí, radio và phương pháp đo.

Một AP phát công suất lớn có thể khiến laptop nhìn thấy tín hiệu rất mạnh, trong khi AP khó nghe được gói tin laptop gửi lên. Khi triệu chứng là **upload chậm hơn download** hoặc client không xác thực được dù “đầy sóng”, hãy so số liệu ở cả phía client và AP.

### 3.5. BSSID, SSID, band, channel và roaming

- **SSID** là tên mạng người dùng thấy; nhiều AP có thể phát cùng SSID.
- **BSSID** thường định danh một radio/BSS cụ thể; các công nghệ hiện đại có thể có thêm cấu trúc multi-BSSID hoặc multi-link, vì vậy kiểm tra theo dữ liệu thiết bị.
- **Band/kênh** xác định môi trường vô tuyến đang sử dụng: 2.4, 5 hoặc 6 GHz nếu thiết bị và quy định cho phép.
- **Roaming** là việc client chuyển liên kết sang AP/BSSID khác, có thể xuất hiện khoảng gián đoạn xác thực/trao đổi dữ liệu.

Di chuyển trong tòa nhà và nhìn thấy cùng tên SSID **không** chứng minh máy vẫn gắn cùng AP. Một client bám AP xa (*sticky client*) có thể giữ RSSI thấp và retry cao dù AP gần hơn; ngược lại, roaming quá thường xuyên cũng gây chập chờn.

## 4. Ma trận triệu chứng → giả thuyết → phép thử

| Triệu chứng | Giả thuyết ưu tiên | Phép thử có sức phân biệt | Điều chưa thể kết luận |
|---|---|---|---|
| RSSI giảm từ -58 xuống -78 dBm khi đi tới phòng họp | Suy hao vùng phủ, vật cản, hướng antenna | Đo lặp tại cùng vị trí, ghi BSSID/band; so AP gần và AP hiện tại | Chắc chắn AP thiếu công suất |
| RSSI -55 dBm nhưng thoại giật, channel busy cao | Nghẽn airtime/contending stations | Đo channel utilization, retries, jitter tại cùng khung giờ, so ngoài giờ cao điểm | Tăng Tx power sẽ sửa được |
| Client RSSI -60 dBm, AP thấy client -82 dBm | Uplink yếu/bất đối xứng | So AP RX RSSI, client TX retries, công suất, vị trí và adapter | Client bị lỗi phần cứng ngay |
| Chỉ Wi-Fi lỗi, Ethernet cùng dịch vụ tốt | Tập trung vùng radio/AP/uplink Wi-Fi/VLAN/SSID | Thử cùng DNS, gateway, HTTPS từ hai đường; đối chiếu DHCP/VLAN | 100% lỗi thuộc sóng RF |
| Wi-Fi link tốt, DHCP lấy địa chỉ `169.254.x.x` | DHCP không cấp được lease hoặc đường DHCP bị lỗi | Xem DHCP exchange, VLAN, relay, log AP/gateway | Phải tăng công suất AP |
| Kết nối rớt khi di chuyển giữa hai AP | Roaming/auth/coverage gap | Timeline BSSID + RSSI + roam events + ping/TCP | Lỗi duy nhất do khoảng cách |
| Chỉ download chậm, upload tốt | Có thể downlink airtime/retries, AP queue hoặc server/path | So retries hai chiều, AP radio busy, test nội bộ/wired | RSSI client là nguyên nhân duy nhất |
| Gateway latency thấp, Internet chậm cả Wi-Fi và Ethernet | WAN, DNS, proxy hoặc dịch vụ đích | So route, DNS, TCP/TLS/HTTP ngoài gateway | Sóng Wi-Fi yếu |
| Link rate cao nhưng throughput thấp | Overhead, contention, retries, CPU, uplink hoặc server | Kiểm tra channel busy/retries và iperf3 nội bộ có giới hạn | Link rate quảng cáo là hiệu năng thực |

Phép thử tốt phải có kết quả dự kiến theo từng giả thuyết. Nếu mọi giả thuyết đều dự đoán “ping chậm”, hãy bổ sung phép đo phù hợp để phân biệt nơi gây chậm.

## 5. Chuẩn bị một phép đo có thể đối chiếu

### 5.1. Ghi bối cảnh trước khi nhìn số

Mẫu tối thiểu cho một lượt đo:

1. **Thời gian và vị trí:** timestamp có múi giờ, tầng/phòng, vị trí tương đối với AP; máy đứng yên hay di chuyển.
2. **Thiết bị:** loại client, driver/OS, adapter và chế độ tiết kiệm năng lượng nếu liên quan.
3. **Mạng:** SSID, BSSID, band, channel, channel width, chuẩn/PHY, bảo mật và AP đang phục vụ.
4. **RF:** RSSI/mức tín hiệu và đơn vị, noise/SNR nếu có, PHY TX/RX, retries, utilization; ghi rõ nguồn mỗi chỉ số.
5. **Kết quả dịch vụ:** mất gói/RTT/jitter ở chặng local, tốc độ nội bộ, DNS, TCP, TLS/HTTP và số lần thử.
6. **Đối chứng:** cùng client tại vị trí tốt, client khác tại cùng vị trí hoặc kết nối Ethernet tương đương.

Đặt AP label/BSSID dưới dạng dữ liệu vận hành có kiểm soát, tránh chia sẻ danh sách SSID hoặc địa chỉ MAC riêng của người dùng ra ngoài nơi được phép. Không dùng một ảnh chụp “vạch sóng” thiếu thời gian và vị trí làm bằng chứng duy nhất.

### 5.2. Tránh thay nhiều biến cùng lúc

Để biết vị trí ảnh hưởng ra sao, giữ cùng client, SSID, cấu hình, AP/BSSID nếu có thể và chỉ thay **vị trí**. Để biết roaming có ảnh hưởng ra sao, giữ hành trình và ứng dụng thử nhất quán rồi ghi BSSID theo thời gian. Nếu vừa đổi client, band, AP và địa chỉ DNS, khó kết luận yếu tố nào gây ra khác biệt.

Một số client tự chuyển band/roam theo thuật toán riêng; không cố giả vờ rằng BSSID luôn cố định. Hãy ghi chuyển đổi đó như một biến quan sát, hoặc dùng kiểm thử có kiểm soát với quyền quản trị.

## 6. Linux: đo RSSI, BSSID, tốc độ và hoạt động radio

Tên giao diện `wlan0` bên dưới là ví dụ; nhiều hệ thống dùng `wlp2s0` hoặc tên khác.

### 6.1. Xác định interface và liên kết hiện tại

```bash
# Giao diện mạng hiện có
ip -br link

# Danh sách radio / giao diện Wi-Fi khi có công cụ iw
iw dev

# Liên kết mà wlan0 hiện đang sử dụng
iw dev wlan0 link
```

Ví dụ kết quả **minh họa**:

```text
Connected to 02:11:22:33:44:55 (on wlan0)
        SSID: Office-WiFi
        freq: 5180
        RX: 492018 bytes (1550 packets)
        TX: 176344 bytes (880 packets)
        signal: -64 dBm
        rx bitrate: 433.3 MBit/s
        tx bitrate: 390.0 MBit/s
```

Diễn giải:

- `signal: -64 dBm` là mức tín hiệu mà công cụ báo cho liên kết hiện tại; không có trường `noise` trong output này nên **chưa thể tính SNR** từ nó.
- `freq: 5180` là tần số MHz thuộc băng 5 GHz.
- `rx bitrate` và `tx bitrate` là tốc độ PHY của đường nhận/gửi theo thông tin kernel/driver, **không phải throughput ứng dụng**.
- BSSID là điểm mà client đang gắn, hữu ích để ghi lại chuyển AP trong khi đi lại.

Nếu `Not connected.`, ưu tiên xem sự kiện association/authentication, cấu hình SSID và môi trường scan, đừng suy rằng RSSI bằng 0 dBm.

### 6.2. Đọc kết quả từ NetworkManager nếu có

```bash
# Thông tin adapter quản lý bởi NetworkManager
nmcli device status
nmcli device show wlan0

# Các mạng đang được quan sát theo cách nmcli hiển thị
nmcli -f IN-USE,SSID,BSSID,CHAN,FREQ,SIGNAL,SECURITY \
  device wifi list ifname wlan0
```

Trường `SIGNAL` trong danh sách `nmcli` là giá trị phần trăm/điểm hiển thị theo NetworkManager, **không được coi là dBm** và không trừ với noise floor để tính SNR. Danh sách scan có thể cũ, thiếu BSSID hoặc bị hạn chế tùy driver/quyền. Nếu buộc làm mới scan, cân nhắc tác động đến kết nối đang hoạt động và dùng cơ chế quản lý phù hợp.

### 6.3. Thống kê station, channel survey và counters

Trong môi trường có driver hỗ trợ:

```bash
# Thông tin station/peer và thống kê liên quan
sudo iw dev wlan0 station dump

# Kết quả khảo sát kênh (availability phụ thuộc driver và mode)
sudo iw dev wlan0 survey dump

# Bộ đếm trên giao diện do kernel công bố
ip -s link show dev wlan0
```

Trong `station dump`, các trường có thể bao gồm `signal`, `signal avg`, `tx bitrate`, `rx bitrate`, `tx retries` và `tx failed` tùy driver, loại interface và phiên bản. Phải biết **station là peer nào và hướng TX/RX nào**. Không phải mọi thiết bị ở mode client đều công bố đầy đủ dữ liệu tương tự AP.

`survey dump` có thể đưa `noise`, `channel active time`, `channel busy time`, `channel receive time` và `channel transmit time` ở các kênh. Không phải driver nào cũng có giá trị hợp lệ. Nếu muốn tính mức bận trong một khoảng, lấy **hiệu hai snapshot** tại cùng kênh thay vì chia giá trị tích lũy khác thời kỳ:

```text
utilization ≈ 100% × Δchannel_busy_time / Δchannel_active_time
```

Chỉ tính khi cả hai counter tăng hợp lệ và dùng cùng đơn vị; giá trị busy có thể bao gồm thời gian TX/RX hoặc các điều kiện CCA theo định nghĩa driver. Không cộng chồng các counter như các thành phần độc lập nếu chúng có phần trùng nhau.

### 6.4. Tìm sự kiện disconnect và roaming

```bash
# Log NetworkManager trong cửa sổ đang điều tra (nếu service được dùng)
journalctl -u NetworkManager --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager

# Log kernel của radio/driver trong cùng cửa sổ
journalctl -k --since '2026-12-08 09:00:00' \
  --until '2026-12-08 09:30:00' --no-pager
```

Ngày giờ trong ví dụ chỉ minh họa. Nếu hệ thống dùng `wpa_supplicant`, `iwd` hoặc manager khác, log tương ứng có thể cần được đối chiếu. Tìm các mốc mất liên kết, deauth/disassoc, thay BSSID, authentication retry và driver reset. Một lý do deauthentication trong log **không tự chứng minh** AP chủ động “đuổi” client; cần hiểu nguồn, lý do, phạm vi và log ở AP.

## 7. Windows, macOS và bảng điều khiển AP

### 7.1. Windows: kiểm tra mạng hiện tại

Chạy từ Command Prompt hoặc PowerShell:

```powershell
# SSID, BSSID, radio type, channel, Signal (%) nếu hệ thống hỗ trợ
netsh wlan show interfaces

# Danh sách mạng/BSSID có thể quan sát
netsh wlan show networks mode=bssid

# Thông tin adapter và counter ở mức hệ điều hành
Get-NetAdapter -Name "Wi-Fi"
Get-NetAdapterStatistics -Name "Wi-Fi"
```

Tên adapter có thể không phải `Wi-Fi` trên mọi máy. `Signal : 78%` của Windows là chỉ số chuẩn hóa cho giao diện người dùng, **không** có công thức đổi dBm/SNR chính xác dùng chung cho các chipset. `Receive rate`/`Transmit rate` là link rate/PHY theo thông tin driver. Một số bản Windows yêu cầu dịch vụ vị trí/quyền phù hợp để hiện đầy đủ thông tin scan/SSID; ghi rõ giới hạn dữ liệu nếu có.

### 7.2. macOS: chọn công cụ theo phiên bản

Trên các bản macOS có công cụ tương ứng:

```bash
# Công cụ chẩn đoán Wi-Fi trên một số phiên bản macOS
sudo wdutil info

# Thông tin Wi-Fi hệ thống, đầu ra có thể rất dài
system_profiler SPAirPortDataType

# Xem interface Wi-Fi tương ứng nếu được xác định là en0
networksetup -getairportnetwork en0
```

`wdutil` và mức thông tin hiển thị phụ thuộc phiên bản macOS/quyền; lệnh `networksetup` cho biết SSID chứ không bảo đảm RSSI/SNR. Trên một số bản cũ, tiện ích `airport -I` từng được dùng nhưng có thể đã bị loại bỏ hoặc thay thế, nên không dựa vào đường dẫn cũ như cách duy nhất. Khi macOS không công bố noise floor, ghi “không có số liệu SNR đáng tin cậy” thay vì tự điền một giá trị giả định.

### 7.3. Bảng điều khiển AP/controller

Khi có quyền quản trị, nhiều AP/controller cho biết:

- Client RSSI/SNR nhìn **từ AP**, client band/channel, BSSID/radio, association duration.
- Retry rate, MCS, PHY TX/RX, channel utilization, noise/interference, airtime consumption.
- Lịch sử roam và sự kiện authentication/deauthentication; load per-radio và số client.
- Uplink port status, PoE, mesh backhaul và lỗi Ethernet nếu triển khai có những thành phần này.

Cần ghi **tên nguồn đo**, hướng RX/TX và khoảng thời gian gom số liệu. Controller có thể chỉ hiển thị trung bình nhiều phút, nên snapshot trên laptop tại 09:10:30 không nhất thiết khớp ngay với biểu đồ tổng hợp AP ở 09:10.

## 8. Quy trình thí nghiệm tại hiện trường

### Bước 1 — Chọn vị trí và mẫu đối chứng

Chọn ít nhất ba điểm có ý nghĩa: gần AP trong điều kiện tốt, điểm người dùng báo lỗi và điểm chuyển tiếp/hành lang nếu nghi roaming. Ghi sơ đồ vị trí, vật cản, cửa đóng/mở, giờ đo, hướng cầm thiết bị. Đo ở cùng độ cao/hướng với tình huống sử dụng thật, tránh cầm laptop sát người rồi so với máy đặt bàn ở vị trí khác mà không ghi.

### Bước 2 — Thu RF và thông số liên kết

Ở mỗi điểm, lấy vài mẫu cách nhau hợp lý:

```text
time | location | SSID | BSSID | band/channel | RSSI dBm | noise dBm | SNR dB
TX/RX PHY | retries delta | channel busy delta | roam event | source/tool
```

Nếu noise không có, để trống SNR hoặc dùng **SNR do thiết bị có thể đo đáng tin cậy công bố**, ghi rõ phía đo. Không dùng noise đo từ AP A trừ RSSI của client đang gắn AP B để suy ra SNR client.

### Bước 3 — Kiểm tra kết nối nội bộ trước

Nếu có gateway nội bộ và điểm test có quyền:

```bash
# Linux: quan sát ICMP tới gateway đang dùng; đổi IP theo mạng thực
ping -c 30 -i 1 10.20.0.1

# Thử TCP dịch vụ nội bộ, có timeout
nc -vz -w 3 10.20.0.50 443
```

Trên Windows:

```powershell
ping -n 30 10.20.0.1
Test-NetConnection 10.20.0.50 -Port 443 -InformationLevel Detailed
```

`ping` có ích để theo dõi RTT/loss nếu ICMP được phép, nhưng ICMP bị lọc hoặc ưu tiên xử lý khác TCP, nên **không đủ để kết luận** tình trạng HTTPS. Nếu gateway loss cao chỉ ở vị trí xa, tiếp tục kiểm tra RF/AP; nếu gateway tốt nhưng server nội bộ loss, xem uplink, switch, firewall và server.

### Bước 4 — Đo tầng ứng dụng có kiểm soát

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.net/health
```

Các thời gian `curl` là mốc **tích lũy** tính từ đầu yêu cầu, không phải từng thời lượng độc lập. Ghi lỗi stderr nếu `code=000`; không tắt xác minh TLS để “làm phép thử thành công”. Nếu đang dùng proxy/VPN, cần xác minh đúng điểm kết nối và điều kiện so sánh.

Khi cần đo throughput nội bộ, có thể dùng `iperf3` **chỉ với server được phép**, thời lượng ngắn và giới hạn tải:

```bash
# Ví dụ tới máy test nội bộ; chỉ chạy khi được đội vận hành cho phép
iperf3 -c 10.20.0.50 -t 10 -P 1
```

Một luồng TCP không đo được tổng năng lực vô tuyến, và thử tải mạnh có thể gây ảnh hưởng người dùng khác. Đối chiếu luôn kết quả với Ethernet cùng server để loại ảnh hưởng server/uplink.

### Bước 5 — Tìm tương quan, không nhầm tương quan với nguyên nhân

Vẽ hoặc lập bảng cùng khoảng thời gian: RSSI/SNR, retries, channel busy, BSSID và ping/TCP/HTTP. Ví dụ:

| Thời điểm | RSSI | SNR | Channel busy | Retry TX | RTT gateway | Ghi chú |
|---|---:|---:|---:|---:|---:|---|
| 09:00, gần AP | -53 dBm | 36 dB | 18% | 4% | 3–8 ms | Không lỗi |
| 09:05, phòng họp | -77 dBm | 12 dB | 22% | 36% | 15–250 ms | Có timeout |
| 09:10, gần AP, giờ cao điểm | -54 dBm | 35 dB | 86% | 25% | 9–180 ms | Có jitter |

*Số liệu trong bảng hoàn toàn giả định và chỉ để luyện đọc.* Dòng 09:05 ưu tiên giả thuyết vùng phủ/SNR kém; dòng 09:10 ưu tiên kiểm tra contention hoặc nguồn làm kênh bận dù tín hiệu mạnh. Cả hai vẫn cần đo từ AP và đối chứng.

## 9. Tình huống thực hành A: tín hiệu yếu ở cuối hành lang

**Bối cảnh giả định:** Một AP 5 GHz phát SSID `Office-WiFi`. Người dùng cuối hành lang báo cuộc gọi thoại thỉnh thoảng rớt; gần AP thì ổn định.

Bộ dữ liệu tại đúng máy khách, trong hai khoảng 3 phút:

| Vị trí | RSSI | Noise | SNR | TX PHY trung bình quan sát | Retry TX tăng trong khoảng | Tỷ lệ ping gateway |
|---|---:|---:|---:|---:|---:|---|
| Gần AP | -55 dBm | -92 dBm | 37 dB | 650 Mb/s | 5% | 60/60 nhận |
| Cuối hành lang | -79 dBm | -90 dBm | 11 dB | 65 Mb/s | 39% | 52/60 nhận |

Đây là kết quả minh họa; các trị số PHY và retries không phải ngưỡng chuẩn chung.

### 9.1. Lập giả thuyết và phép thử

**H1:** Suy hao ở vị trí xa làm SNR thấp, khiến radio dùng PHY rate thấp và retransmission nhiều. **Dự đoán:** khi mang cùng laptop về gần AP, RSSI/SNR và retries cải thiện; ở cuối hành lang, một máy khách khác có thể gặp mẫu tương tự.

**H2:** AP uplink hoặc server lỗi. **Dự đoán:** người dùng gần AP và/hoặc máy Ethernet qua cùng dịch vụ cũng bị ảnh hưởng, không phụ thuộc RSSI.

**H3:** Roaming gây gián đoạn. **Dự đoán:** BSSID thay đổi gần thời điểm mất cuộc gọi, kèm log authentication/association/roam.

### 9.2. Bằng chứng và kết luận

Nếu cùng laptop ở gần AP phục hồi và máy khác tại hành lang cũng có SNR thấp/retry cao, H1 được ủng hộ. Nếu BSSID giữ nguyên, chưa thấy roam event, H3 giảm ưu tiên trong cửa sổ thử. Nếu Ethernet và client gần AP cùng dịch vụ tốt, H2 giảm ưu tiên.

**Kết luận đúng phạm vi:** tại điểm cuối hành lang, chất lượng liên kết vô tuyến suy giảm tương ứng với RSSI/SNR thấp, retry tăng và loss tới gateway; cần đánh giá vùng phủ tại vị trí đó. Chưa đủ để nói chỉ cần “tăng công suất AP”: có thể cần bố trí AP, điều chỉnh cell size, band/channel, vật cản hoặc thay đổi thiết kế phủ sóng theo khảo sát có kiểm soát. Tăng công suất một phía có thể làm bất đối xứng uplink/downlink và tăng CCI.

### 9.3. Kiểm tra sau khắc phục

Lặp lại cùng điểm, thời điểm/tải tương đương, cùng kiểu client và ứng dụng. Ghi RSSI/SNR, retries, RTT/loss, roaming và tỷ lệ cuộc gọi lỗi trong khoảng đủ dài. Không đóng sự cố chỉ vì số vạch sóng tăng mà thoại vẫn giật.

## 10. Tình huống thực hành B: tín hiệu mạnh nhưng mạng rất chậm

**Bối cảnh giả định:** Trong khu làm việc đông người, client báo `RSSI=-53 dBm`, AP đo `SNR=36 dB`, PHY rate cao nhưng video họp chập chờn từ 10:00 đến 11:00. Trước 08:00 và sau 18:00 không có lỗi.

Từ AP/controller, cùng giờ cao điểm:

```text
Radio: 5 GHz, channel 36, width 80 MHz
Client RSSI: -53 dBm
Client SNR (AP-side): 36 dB
Channel utilization: 88% (AP metric)
TX retry rate: tăng mạnh so baseline
App: RTT/jitter tăng, đôi khi retransmission TCP
```

### 10.1. Điều nào được chứng minh?

Đã có **tín hiệu nhận mạnh**, **SNR AP-side tốt** và **kênh bận cao** cùng thời điểm ứng dụng chậm. Điều này không chỉ ra một cáp hoặc thiết bị gây lỗi; nó làm tăng ưu tiên giả thuyết airtime contention, load và nhiễu so với “sóng yếu”.

### 10.2. Phép thử tiếp theo

1. So số client/traffic/airtime của radio theo giờ và so với các AP lân cận; tìm xu hướng cùng giờ lỗi.
2. Quan sát kênh khác của AP lân cận và nguồn gây busy/interference theo công cụ khảo sát phù hợp. Kiểm tra quy định kênh/DFS và thiết kế tổng thể.
3. Đo đồng thời từ một máy Ethernet đi cùng server dịch vụ để phân biệt nghẽn RF với WAN/uplink.
4. Kiểm tra uplink AP: speed/duplex, errors, PoE, switch port, mesh backhaul nếu dùng; không coi channel busy là nguyên nhân duy nhất.
5. Nếu có phê duyệt điều chỉnh, thử thay đổi một yếu tố (ví dụ channel width phù hợp, channel plan, công suất thiết kế) và ghi lại cùng một bộ metric.

**Kết luận tạm thời:** tải/khả năng sử dụng airtime của radio phù hợp với hiện tượng chậm giờ cao điểm. Không tăng Tx power hàng loạt hoặc mở rộng channel width để “tăng tốc” khi chưa đo mật độ kênh; băng rộng hơn có thể tăng tranh chấp trong môi trường đông AP.

## 11. Tình huống thực hành C: rớt cuộc gọi khi di chuyển giữa hai AP

**Bối cảnh giả định:** Cùng SSID `Office-WiFi` trên hai AP ở hai đầu hành lang. Khi đi qua cửa kính, cuộc gọi VoIP mất tiếng khoảng 1 giây, đôi khi 3 giây.

Timeline minh họa:

```text
09:31:10  BSSID=A, RSSI=-67 dBm, RTT gateway 6 ms
09:31:12  BSSID=A, RSSI=-76 dBm, retries tăng
09:31:13  client log: roaming / authentication event
09:31:14  BSSID=B, RSSI=-61 dBm, RTT gateway trở về bình thường
09:31:15  ứng dụng nhận đủ dữ liệu trở lại
```

**Giả thuyết ưu tiên:** vùng chuyển AP hoặc quá trình roaming/authentication gây gián đoạn trong lúc RSSI AP cũ xuống thấp.

**Cách xác minh:** so timeline BSSID của client với AP/controller event, thời điểm association/reassociation, 802.1X/RADIUS nếu dùng, mất gói/tốc độ ứng dụng, IP/gateway trước và sau roam. Kiểm tra AP A/B có cùng chính sách bảo mật, VLAN và vùng phủ chồng lấn phù hợp không; 802.11k/v/r có được hỗ trợ và cấu hình tương thích giữa client/AP không.

**Không suy diễn:** thấy BSSID đổi không chứng minh roam là *nguyên nhân duy nhất*. Lỗi sau roam có thể do DHCP, chuyển VLAN, ACL, gateway khác hoặc ứng dụng phục hồi phiên chậm. Phép thử phải chứng minh ranh giới nơi dữ liệu ngừng và nối lại.

## 12. Những bẫy thường gặp

| Nhận định vội | Sai ở đâu? | Cách kiểm tra hợp lý |
|---|---|---|
| “Sóng 100% nên Wi-Fi chắc tốt” | Phần trăm/bar không chuẩn hóa, không có channel busy/retries | Đo RSSI dBm, SNR nếu có, tải kênh và ứng dụng |
| “RSSI -80 dBm nghĩa là thiết bị chắc chắn không kết nối được” | Ngưỡng phụ thuộc radio, MCS, nhu cầu và can nhiễu | Thử dữ liệu thực, xem retries/PHY và baseline |
| “SNR 25 dBm” | SNR là tỉ số đơn vị dB | Ghi signal/noise dBm và phép trừ đúng |
| “RSSI client và noise AP trừ ra sẽ được SNR client” | Khác điểm/hướng/định nghĩa đo | Dùng hai đại lượng tương thích từ cùng phép đo |
| “Link rate 1.2 Gb/s thì speed test phải được 1.2 Gb/s” | PHY rate có overhead, shared airtime và giới hạn đường còn lại | Đo throughput nội bộ, so wired, theo dõi retries/utilization |
| “Tăng công suất AP sẽ sửa vùng phủ yếu” | Client uplink có thể không theo kịp, gây sticky client/CCI | So RSSI hai phía, khảo sát cell layout |
| “Một ping mất chứng minh nhiễu Wi-Fi” | ICMP có thể bị lọc/ưu tiên khác, lỗi ở gateway/uplink | Dùng mẫu lặp, log/capture và đối chứng Ethernet |
| “Channel busy cao chắc do hàng xóm phát quá mạnh” | Còn có client của mình, non-Wi-Fi CCA và đo khác nhau | Phân tích airtime, client load, khảo sát RF |
| “BSSID đổi nghĩa là mạng bị rớt” | Roaming bình thường có thể không gây ảnh hưởng rõ | Ghép timestamp roam với gói/lỗi ứng dụng |
| “Có IP nên Wi-Fi hoàn toàn ổn” | DHCP thành công không chứng minh link ổn định hoặc DNS/HTTPS tốt | Kiểm tra theo tầng và theo thời gian |
| “Khởi động lại AP hết lỗi nên chắc chắn lỗi AP” | Restart thay trạng thái, kênh, tải và thời gian quan sát | Giữ log trước/sau, tìm nguyên nhân và kiểm chứng tái hiện |

## 13. Nhật ký chẩn đoán mẫu

Mẫu báo cáo nên giúp đội RF, mạng LAN và ứng dụng đối chiếu cùng một sự kiện:

```text
Incident: intermittent video-call jitter
Time: 2026-12-08T10:05:30+07:00
Location: meeting-room-3, client stationary
Client: laptop-17 | adapter: Wi-Fi | driver/OS: [ghi bản thực]
SSID: Office-WiFi | BSSID: [đã ẩn] | band: 5 GHz | channel: 36
Client RSSI: -54 dBm (iw link)
Client noise: unavailable -> do not calculate client SNR
AP-side RSSI/SNR: -56 dBm / 35 dB (controller)
AP channel utilization: 87% (sample interval 10:00-10:10)
AP TX retry rate: 27% (definition: retransmitted frames / sent frames)
Gateway ICMP: 27/30 replies, RTT 5-170 ms
HTTPS: 2/10 requests exceeded 5 s; request IDs recorded securely
Wired control: 10/10 HTTPS under 200 ms in same period
Assessment: strong signal, contention/retries correlate with Wi-Fi delay
Not confirmed: specific interferer or final root cause
Next: compare busy-time and airtime on nearby radios, uplink and clients
```

Toàn bộ số liệu là **giả định**. Khi báo cáo thực tế, ghi rõ định nghĩa retry do thiết bị cung cấp, khoảng đo, phương pháp xác định AP-side RSSI/SNR và điều kiện đối chứng. Nếu AP không báo noise hoặc không có quyền đo, để trống trường đó thay vì “điền theo kinh nghiệm”. Không đưa mật khẩu Wi-Fi, token, packet payload cá nhân hoặc danh sách thiết bị khách hàng vào báo cáo chia sẻ không kiểm soát.

## 14. Bài tập tự kiểm tra có đáp án

### Bài 1 — Tính SNR

Máy A báo signal `-68 dBm`, noise `-91 dBm`. Máy B báo signal `-60 dBm`, noise `-75 dBm`. Các giá trị đo theo cùng cách trên từng máy.

**Hỏi:** SNR mỗi máy là bao nhiêu? Có thể nói B tốt hơn vì RSSI mạnh hơn không?

**Đáp án:** A có `SNR = -68 - (-91) = 23 dB`; B có `SNR = -60 - (-75) = 15 dB`. B có tín hiệu thu mạnh hơn nhưng nền nhiễu cao hơn; SNR của B thấp hơn. Chưa thể kết luận hiệu năng ứng dụng chỉ từ hai chỉ số vì còn airtime, retries, MCS, band và đường uplink.

### Bài 2 — Nhận diện lỗi không thuộc RF

Một laptop có RSSI `-52 dBm`, SNR do AP báo `34 dB`, retry thấp; ping gateway 30/30 nhận trong 3–5 ms. `curl https://intranet.example.net` trả lỗi chứng chỉ TLS hết hạn.

**Hỏi:** Có nên đổi kênh Wi-Fi?

**Đáp án:** Không. Bằng chứng hiện tại cho thấy RF và đường tới gateway không phải nguồn trực tiếp của lỗi **xác minh chứng chỉ TLS** trong lượt thử. Cần kiểm tra hostname, SNI, ngày hệ thống, cert chain và điểm TLS termination; không dùng `curl -k` làm giải pháp.

### Bài 3 — Cùng SSID, chất lượng khác nhau

Hai máy đứng cùng phòng cùng SSID. Máy 1 gắn BSSID A ở 2.4 GHz, RSSI -55 dBm, channel busy cao; máy 2 gắn BSSID B ở 5 GHz, RSSI -65 dBm, ứng dụng nhanh hơn.

**Hỏi:** Vì sao không thể nói máy 1 “phải nhanh hơn” từ RSSI?

**Đáp án:** Hai máy dùng radio/band/kênh/AP khác nhau. RSSI không đo mức tranh chấp kênh, PHY capability và tải đường upstream. Cần ghi BSSID/band/width, retries, utilization và thử cùng ứng dụng để so điều kiện tương đương.

### Bài 4 — Roaming hay DHCP?

Trong lúc di chuyển, client đổi BSSID lúc 09:00:02; ngay sau đó mất IP cũ và chờ cấp lại IP mới trong 8 giây, rồi HTTPS hoạt động.

**Hỏi:** Kết luận nào có bằng chứng mạnh hơn?

**Đáp án:** Có sự kiện roam đồng thời với thay đổi IP và thời gian chờ DHCP. Khoanh vùng tiếp vào sự liên tục L2/L3 khi roaming, VLAN gán theo AP, DHCP/relay, lease và policy. Chưa thể khẳng định riêng RSSI/SNR yếu gây ra 8 giây gián đoạn.

### Bài 5 — Channel utilization từ survey counters

Cùng một kênh, `channel active time` tăng từ 100.000 lên 120.000 ms; `channel busy time` tăng từ 32.000 lên 47.000 ms.

**Hỏi:** Mức busy trong **khoảng đo** là bao nhiêu, nếu counter có định nghĩa hợp lệ?

**Đáp án:**

```text
Δactive = 120.000 - 100.000 = 20.000 ms
Δbusy   = 47.000 - 32.000 = 15.000 ms
Utilization ≈ 15.000 / 20.000 × 100% = 75%
```

Không chia 47.000 cho 120.000 để mô tả đúng khoảng đo mới. Giá trị này cho biết kênh bận theo định nghĩa driver, không tự chỉ ra thiết bị gây busy.

### Bài 6 — Tín hiệu AP→client và client→AP

Client báo nhận tín hiệu AP `-51 dBm`. AP báo tín hiệu nhận từ client `-80 dBm` và nhiều retry ở hướng uplink.

**Hỏi:** Kết quả nào nên xác minh trước khi tăng Tx power AP?

**Đáp án:** Cần kiểm tra uplink RSSI/SNR tại AP, năng lực Tx client, antenna, vị trí, vật cản, client driver và channel contention. Tăng Tx power AP chỉ có thể cải thiện một phía, thậm chí khiến client tiếp tục bám AP xa hơn. So kết quả của cùng client khi đến gần AP và log radio của AP trước khi thay đổi thiết kế.

## 15. Checklist tại hiện trường

- [ ] Ghi đúng triệu chứng, phạm vi ảnh hưởng, vị trí, khoảng thời gian và thiết bị/mạng đối chứng.
- [ ] Xác định SSID **và** BSSID, band, channel, width, AP hiện tại; theo dõi khi di chuyển.
- [ ] Ghi RSSI với **đơn vị và nguồn**; không coi % signal là dBm.
- [ ] Tính SNR chỉ khi signal và noise tương thích; ghi rõ kết quả bằng dB.
- [ ] Kiểm tra dữ liệu từ cả client và AP nếu nghi vấn uplink/downlink bất đối xứng.
- [ ] Có channel utilization, retries, TX/RX PHY và counter delta nếu thiết bị hỗ trợ.
- [ ] Phân biệt vùng phủ yếu, nhiễu nền, kênh bận, roaming và lỗi AP uplink.
- [ ] Thử đúng dịch vụ: gateway, DNS, TCP, TLS/HTTP; có đối chứng Ethernet/cùng AP khi hợp lý.
- [ ] Lưu timestamp, cửa sổ đo, số mẫu, lỗi và request ID; nêu rõ kết luận có thể/không thể chứng minh.
- [ ] Không thay nhiều cấu hình cùng lúc; mọi khảo sát tải/capture hoặc thay đổi radio trên production phải được cho phép.
- [ ] Sau xử lý, đo lại **cùng điểm và ứng dụng thật**, so RSSI/SNR/retries/airtime và tỷ lệ lỗi với baseline.

Giá trị của phép đo Wi-Fi không nằm ở việc tìm được một con số RSSI “đẹp” mà ở khả năng giải thích **vì sao luồng dữ liệu thành công hoặc thất bại trong một điều kiện cụ thể**. Khi ghép mức tín hiệu, SNR, channel busy, retransmission và roaming với TCP/TLS/HTTP và đối chứng, ta có thể khoanh vùng chính xác hơn, can thiệp có cơ sở và xác minh phục hồi bằng dữ liệu.
