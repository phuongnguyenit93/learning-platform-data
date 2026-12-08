# Độ trễ, mất gói, dao động độ trễ và thông lượng trong mô tả sự cố

## 1. Vì sao cần mô tả sự cố bằng số đo?

Khi người dùng nói “mạng chậm”, “họp video bị giật” hoặc “tải tệp lúc nhanh lúc chậm”, ta mới biết **triệu chứng**, chưa biết nguyên nhân. Bốn đại lượng thường giúp biến mô tả mơ hồ thành bằng chứng có thể kiểm chứng là:

- **Độ trễ (latency):** mất bao lâu để dữ liệu đi từ một điểm đến điểm khác; trong phép thử ping thường dùng thời gian khứ hồi (RTT).
- **Mất gói (packet loss):** tỷ lệ gói được gửi nhưng không nhận được ở điểm đo theo điều kiện kiểm thử.
- **Dao động độ trễ (jitter):** mức thay đổi độ trễ giữa các gói theo thời gian, đặc biệt quan trọng với âm thanh và video thời gian thực.
- **Thông lượng (throughput):** lượng dữ liệu truyền thành công trong một đơn vị thời gian.

Các đại lượng này **bổ sung**, không thay thế nhau. Đường truyền có RTT trung bình thấp vẫn có thể bị những đợt mất gói ngắn; đường truyền có băng thông lớn vẫn có thể khiến cuộc gọi méo tiếng do jitter; một API phản hồi chậm có thể do xử lý ở máy chủ dù mạng vận chuyển bình thường.

**Mục tiêu học tập:** sau bài này, bạn có thể định nghĩa và phân biệt bốn chỉ số, chọn phép đo phù hợp với triệu chứng, đọc kết quả có giới hạn, và viết một mô tả sự cố gồm thời điểm, phạm vi, số liệu, giả thuyết cùng bước kiểm chứng kế tiếp.

## 2. Bốn đại lượng đo điều gì?

| Đại lượng | Cách biểu diễn thường gặp | Câu hỏi nó giúp trả lời | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| Độ trễ | ms, RTT trung bình, p50, p95, p99 | Một lần trao đổi nhanh hay chậm? Có các lần tăng đột biến không? | Ping đo phản hồi ICMP, không đo trực tiếp toàn bộ thời gian xử lý ứng dụng. |
| Mất gói | số gói mất / số gói gửi × 100% | Gói có tới đích theo phép đo hay không? Lỗi xảy ra liên tục hay thành đợt? | Thiết bị mạng có thể hạn chế trả lời ICMP dù vẫn chuyển tiếp lưu lượng tốt. |
| Jitter | ms, biến thiên độ trễ theo định nghĩa của công cụ | Các gói đến có đều không? Buffer phát âm thanh/video có dễ bị thiếu dữ liệu không? | Các công cụ có thể dùng công thức jitter khác nhau; không so sánh số đo khác phương pháp một cách máy móc. |
| Thông lượng | bit/s, kbit/s, Mbit/s, Gbit/s | Tốc độ dữ liệu thực sự đạt được qua đường đi này là bao nhiêu? | Không đồng nghĩa với tốc độ đường truyền niêm yết hoặc tốc độ hữu ích của ứng dụng. |

### 2.1. Độ trễ: RTT, thời gian một chiều và phân vị

**RTT (Round-Trip Time)** là thời gian từ khi nguồn gửi gói thăm dò đến khi nhận được phản hồi. Ví dụ, ping báo RTT 40 ms nghĩa là một lượt hỏi và đáp của phép thử đó tốn 40 ms; **không thể tự động kết luận độ trễ một chiều là 20 ms**, vì đường đi hai chiều có thể khác nhau.

Độ trễ một chiều chỉ đo đáng tin cậy khi đồng hồ hai đầu được đồng bộ đủ chính xác và công cụ xác định rõ điểm ghi thời gian. Trong vận hành thông thường, RTT là số đo thực dụng hơn.

Trung bình che khuất đợt giật. Giả sử 100 lần đo cho kết quả đa số 25–35 ms, nhưng vài lần vượt 500 ms. Trung bình vẫn có thể trông chấp nhận được, trong khi người dùng cảm thấy khựng. Vì vậy hãy xem cả:

- **p50:** 50% quan sát không vượt mức này (trung vị).
- **p95:** khoảng 95% quan sát không vượt mức này; phần đuôi chậm vẫn đáng chú ý.
- **p99 và giá trị lớn nhất:** giúp quan sát lần chậm hiếm gặp, nhưng rất nhạy với cỡ mẫu và thời gian đo.

Ví dụ ghi nhận p50 = 31 ms, p95 = 120 ms, p99 = 480 ms rõ nghĩa hơn chỉ ghi “ping trung bình 45 ms”. Với ít mẫu, p99 không ổn định; luôn nêu số mẫu và thời gian quan sát. **RTT tới cổng mạng mặc định, DNS resolver, máy chủ ứng dụng là ba phép đo khác nhau**, không gộp thành một kết luận về “mạng”.

Đối với HTTP, thời gian người dùng cảm nhận thường gồm tra DNS, kết nối TCP, bắt tay TLS, thời gian chờ phản hồi đầu tiên (TTFB), truyền nội dung, xử lý và hiển thị trên trình duyệt. Chỉ số RTT thấp không đảm bảo toàn bộ chuỗi này nhanh.

### 2.2. Mất gói: tỷ lệ và kiểu phân bố

Tỷ lệ mất gói đo được trong một phép thử:

**Packet loss (%) = (số gói gửi − số gói nhận) / số gói gửi × 100%.**

Nếu gửi 200 gói, nhận 196 gói thì mất **4/200 = 2%** trong khoảng quan sát. Chỉ số này phải đi kèm điểm nguồn, đích, giao thức, hướng và thời điểm. Mất 2% rải đều không nhất thiết gây tác động giống mất liên tiếp 4 gói trong một cuộc gọi thoại: **mất gói theo cụm (burst loss)** có thể gây tiếng đứt đoạn rõ hơn.

Phân biệt ba hiện tượng:

1. **Mất gói của phép thăm dò:** không nhận phản hồi ICMP trong thời hạn chờ; có thể do ICMP bị chặn, giảm ưu tiên hoặc giới hạn tốc độ.
2. **Mất dữ liệu trên đường truyền:** gói của luồng ứng dụng không tới đích; cần bằng chứng thích hợp, ví dụ bộ đếm giao diện, luồng UDP có số thứ tự hoặc gói bắt ở hai đầu.
3. **Truyền lại TCP (TCP retransmission):** bên gửi phải truyền lại phân đoạn khi nghi ngờ mất; đây là dấu hiệu cần điều tra, nhưng cũng có thể liên quan đến đổi thứ tự gói, timeout hoặc cách thu thập trace.

TCP thường che bớt mất gói khỏi ứng dụng bằng cơ chế truyền lại, đổi lại là tăng thời gian hoàn thành hoặc giảm tốc độ. UDP không tự đảm bảo truyền lại; ứng dụng như thoại, video, trò chơi có thể xử lý mất gói bằng bộ đệm, sửa lỗi hoặc bỏ khung hình.

**Không mặc định “ping mất 0%” nghĩa là ứng dụng không mất gói.** Giao thức, cổng, kích thước gói, ưu tiên QoS và đường đi có thể khác nhau.

### 2.3. Jitter: sự thất thường của độ trễ

Jitter mô tả **mức biến thiên về thời gian nhận gói**, nhưng không có một công thức duy nhất áp dụng cho mọi công cụ. Một số phép đo dùng chênh lệch độ trễ của hai gói liên tiếp; phép đo RTP/RTCP dùng cách ước lượng biến thiên tương đối của khoảng thời gian truyền giữa gói. Khi báo số jitter, cần kèm công cụ và phương pháp.

Ví dụ, một luồng thoại gửi gói mỗi 20 ms:

- Nếu các gói đến đều sau khoảng 40 ms, ta có độ trễ tương đối ổn định; bộ đệm phát có thể hoạt động dự đoán được.
- Nếu thời gian đến lúc 20 ms, lúc 90 ms, lúc 150 ms, các gói đến không đều. Bộ đệm phát có thể phải tăng kích thước (làm tăng độ trễ nghe được), hoặc bỏ qua gói đến quá muộn.

**Jitter cao không nhất thiết đồng nghĩa với packet loss ở lớp IP.** Gói vẫn có thể đến đầy đủ nhưng đến sau hạn phát của ứng dụng và trở nên vô ích đối với thời gian thực. Ngược lại, việc báo một con số jitter “tốt” không chứng minh không có burst loss.

### 2.4. Thông lượng, băng thông và goodput

- **Băng thông/dung lượng đường truyền (capacity):** mức dữ liệu tối đa liên kết có thể vận chuyển theo điều kiện xác định, ví dụ cổng Ethernet 1 Gbit/s hay đường truy cập 100 Mbit/s.
- **Thông lượng (throughput):** tốc độ dữ liệu đo được trong một bài kiểm thử hoặc luồng thực tế, ví dụ 65 Mbit/s.
- **Goodput:** lượng **dữ liệu hữu ích của ứng dụng** nhận thành công mỗi giây, sau khi loại overhead giao thức và phần dữ liệu phải truyền lại.

Thông lượng chịu tác động của thiết bị, đường đi, mất gói, RTT, điều khiển tắc nghẽn, cửa sổ nhận TCP, CPU, tốc độ đọc/ghi đĩa, số luồng và các giới hạn phía dịch vụ. Vì vậy “đường truyền 100 Mbit/s” **không phải** cam kết một lượt tải từ mọi máy chủ đều đạt 100 Mbit/s.

**Đơn vị phải ghi rõ:**

- 1 MB/s (megabyte mỗi giây) tương đương 8 Mbit/s về mặt đơn vị.
- Một tệp 100 MB chứa khoảng 800 Mbit dữ liệu (theo MB thập phân). Ở mức goodput ổn định 20 Mbit/s, thời gian truyền lý tưởng phần dữ liệu này khoảng 40 giây; thực tế còn thời gian khởi tạo, biến thiên tốc độ và xử lý ứng dụng.
- Mbit/s và MiB/s khác cả hệ số bit/byte lẫn cách dùng tiền tố thập phân/nhị phân.

## 3. Quan hệ giữa các chỉ số: từ dấu hiệu đến cơ chế

Bốn chỉ số thường thay đổi cùng nhau nhưng **không thể suy nguyên nhân chỉ từ một chỉ số**.

| Mẫu quan sát | Cơ chế có thể xảy ra | Kiểm chứng hợp lý |
| --- | --- | --- |
| RTT tăng mạnh khi tải lên/tải xuống, khi rảnh ổn định | Hàng đợi tích tụ, nghẽn hoặc bufferbloat | Đo RTT đồng thời với lưu lượng tải; so với baseline khi rảnh; xác định đoạn đường đang bị bão hòa. |
| RTT trung bình bình thường, có đỉnh p99 cao; video đứt đoạn | Hàng đợi tăng đột ngột, Wi-Fi nhiễu, roaming hoặc tải nền | Đo liên tục theo thời gian và tại gateway; đối chiếu log Wi-Fi, tải giao diện và RTCP nếu có. |
| Ping qua router trung gian báo mất gói, đích cuối không mất | Thiết bị trung gian giới hạn hoặc ưu tiên thấp việc trả lời ICMP | So mất gói ở các hop sau và **đích cuối**, kiểm tra bằng lưu lượng ứng dụng. |
| Mất gói đích tăng, TCP truyền lại nhiều, tải tệp chậm | Nghẽn, lỗi vật lý hoặc đường đi không ổn định | Xem bộ đếm lỗi/discard, tải giao diện, capture và kiểm thử cả hai hướng. |
| RTT và loss thấp nhưng HTTP TTFB cao | Ứng dụng, backend, database hoặc hàng đợi xử lý chậm | Tách thời gian DNS, TCP, TLS, TTFB, tải nội dung; đối chiếu log máy chủ. |
| Tốc độ một chiều thấp, chiều ngược lại bình thường | Đường đi không đối xứng, chính sách giới hạn hoặc năng lực thiết bị hai đầu | Thử có kiểm soát từng hướng, theo cùng thời điểm; kiểm tra CPU, interface và route. |

Đối với TCP, **RTT lớn** khiến thời gian phản hồi theo lượt cao hơn và yêu cầu đủ lượng dữ liệu đang bay trên đường để khai thác đường truyền nhanh. Một ước lượng hữu ích là **bandwidth-delay product (BDP)**:

**BDP (byte) = băng thông (bit/s) × RTT (giây) / 8.**

Ví dụ đường 100 Mbit/s với RTT 80 ms có BDP khoảng 1.000.000 byte, xấp xỉ 1 MB. Để giữ đường truyền bận liên tục, bên gửi/nhận và cơ chế điều khiển tắc nghẽn cần cho phép lượng dữ liệu đang truyền phù hợp. Đây là mô hình giải thích, **không phải chỉ dẫn tự ý tăng TCP window** khi chưa có bằng chứng.

Một gói bị rơi có thể dẫn đến truyền lại, giảm cửa sổ tắc nghẽn và giảm thông lượng TCP; mức ảnh hưởng tùy phiên bản TCP, thuật toán điều khiển tắc nghẽn, lưu lượng cạnh tranh và cách mất gói xảy ra. Trên Wi-Fi, truyền lại ở lớp liên kết cũng có thể làm tăng RTT/jitter ngay cả khi phép đo lớp IP không ghi nhận mất gói.

## 4. Mô tả sự cố có cấu trúc trước khi đo

Trước khi chạy công cụ, hãy ghi lại **ai gặp lỗi, lỗi gì, ở đâu, khi nào và tần suất ra sao**. Bản ghi tối thiểu nên gồm:

1. **Triệu chứng và tác động:** ví dụ “âm thanh họp video ngắt quãng 2–5 giây mỗi vài phút”, số người dùng bị ảnh hưởng, thao tác bị lỗi.
2. **Nguồn và đích:** thiết bị, Wi-Fi/Ethernet/VPN, mạng/VLAN, dịch vụ, tên miền hoặc IP, IPv4 hay IPv6; hạn chế ghi dữ liệu cá nhân không cần thiết.
3. **Thời điểm:** mốc bắt đầu/kết thúc có múi giờ, sự kiện liên quan (giờ cao điểm, triển khai dịch vụ, đổi mạng), tính liên tục hay ngẫu nhiên.
4. **Phạm vi và đối chứng:** một người hay cả nhóm; chỉ một ứng dụng hay mọi ứng dụng; Wi-Fi so với Ethernet; VPN bật so với tắt; mạng khác có tái hiện không.
5. **Số đo:** RTT p50/p95/p99 hoặc min/avg/max; loss kèm số mẫu; jitter và tên công cụ; throughput kèm hướng, thời lượng, giao thức; đường cơ sở trước sự cố.
6. **Mức chắc chắn:** số liệu quan sát trực tiếp là gì, giả thuyết nào đang được kiểm tra, bằng chứng nào còn thiếu.

Ví dụ câu mô tả hữu ích:

> Từ 09:10 đến 09:25 (UTC+7), 6/8 người dùng tầng 3 báo giọng nói đứt đoạn trên Wi-Fi; Ethernet tại cùng vị trí chưa tái hiện. Từ máy A tới gateway 192.0.2.1, 300 gói ICMP trong 5 phút mất 9 gói (3%), RTT p50 = 4 ms, p95 = 110 ms. Kiểm thử tiếp theo: đối chiếu bộ đếm retransmission và mức sử dụng kênh của access point, rồi thử cùng máy qua Ethernet. Chưa kết luận do Internet hoặc dịch vụ họp.

**Lưu ý:** 192.0.2.0/24 là dải IP dùng trong tài liệu; số liệu ở ví dụ này là giả định để luyện tập.

Câu “Internet lag do router yếu” không hữu ích bằng câu ghi rõ phép đo, thời điểm và đối chứng. Nó trộn kết luận chưa được chứng minh vào triệu chứng.

## 5. Quy trình đo theo giả thuyết

~~~mermaid
flowchart TD
    A["Xác định triệu chứng, thời điểm, nguồn và đích"] --> B["Chọn phép đo sát với dịch vụ bị ảnh hưởng"]
    B --> C["Đo liên tục, ghi cả thời điểm và tải hệ thống"]
    C --> D{"Lỗi xuất hiện ở đoạn gần nguồn?"}
    D -->|Có| E["Kiểm tra Wi-Fi, NIC, gateway, interface counters"]
    D -->|Chưa thấy| F["So hai hướng, các hop và đích dịch vụ"]
    E --> G["Đối chiếu log, capture hoặc đo kiểm độc lập"]
    F --> G
    G --> H["Viết giả thuyết có bằng chứng và phép thử xác nhận"]
    H --> I["Đánh giá lại sau thay đổi có kiểm soát"]
~~~

### Bước 1 — Chọn điểm đo đại diện

Nếu nhân viên báo ứng dụng SaaS chậm, hãy đo **từ mạng và thiết bị bị ảnh hưởng** đến điểm đích mà ứng dụng thực sự kết nối. Ping một máy chủ công cộng bất kỳ chỉ cung cấp thông tin tham chiếu, không đại diện hoàn toàn cho tuyến tới dịch vụ.

So sánh ít nhất một cặp có ý nghĩa: máy bị lỗi với máy không bị lỗi cùng mạng; Wi-Fi với Ethernet; khi rảnh với lúc chạy tải; IPv4 với IPv6 nếu dịch vụ dùng cả hai. Tránh thay nhiều yếu tố cùng lúc.

### Bước 2 — Đo RTT và loss theo chuỗi thời gian

Trên Linux/macOS:

~~~bash
# Gửi 50 lượt ICMP, ghi lại số nhận/mất và phân bố RTT
ping -c 50 192.0.2.1
ping -c 50 app.example.com
~~~

Trên Windows PowerShell hoặc Command Prompt:

~~~powershell
ping -n 50 192.0.2.1
ping -n 50 app.example.com
~~~

**Cách đọc:** báo số gói gửi/nhận, tỷ lệ mất, RTT min/avg/max và nếu có thống kê mdev/độ phân tán. Lưu ý cờ lệnh, cách tính và quyền chạy có thể khác theo hệ điều hành. Một lượt ping 50 gói chỉ mô tả khoảng thời gian đó. Nếu lỗi xảy ra 5 phút mỗi giờ, hãy đo trong đúng cửa sổ xảy ra lỗi và ghi dấu thời gian; không suy rộng từ kết quả đo khi hệ thống bình thường.

Nếu ping không trả lời, xác minh đích có cho phép ICMP không. Không coi timeout ICMP đơn lẻ là bằng chứng dịch vụ TCP/443 đã hỏng.

### Bước 3 — Xem đường đi nhưng tránh hiểu sai hop

Khi được phép dùng công cụ, trên Linux:

~~~bash
mtr -r -w -c 100 app.example.com
~~~

**mtr** kết hợp ý tưởng traceroute và ping: liệt kê các hop và số đo thăm dò qua thời gian. Các router có thể phản hồi ICMP khác với cách chúng chuyển tiếp gói. Ví dụ, hop 4 hiển thị 35% loss nhưng hop 5, 6 và đích cuối đều 0%: điều đó **không chứng minh hop 4 làm rơi 35% lưu lượng chuyển tiếp**. Đáng quan tâm hơn là loss/RTT bất thường **tiếp tục xuất hiện ở các hop sau và đích**, được phép thử ứng dụng xác nhận.

Một số mạng chặn hoặc không trả lời TTL-expired; dấu sao trong traceroute/mtr không tự động đồng nghĩa với đường truyền đứt. Route đi và về có thể bất đối xứng; ECMP/load balancing có thể làm các gói thăm dò đi qua nhánh khác nhau.

### Bước 4 — Tách thời gian mạng và thời gian xử lý HTTP

Dùng curl để quan sát một yêu cầu HTTPS cụ thể (Linux/macOS; thay URL bằng endpoint bạn có quyền kiểm thử):

~~~bash
curl -sS -o /dev/null \
  -w 'http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  https://app.example.com/health
~~~

Trên Windows, dùng **curl.exe** (tránh alias PowerShell cũ) và đầu ra **NUL**:

~~~powershell
curl.exe -sS -o NUL -w "http=%{http_code} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" https://app.example.com/health
~~~

Các mốc thời gian của curl thường **tính cộng dồn từ lúc bắt đầu yêu cầu**, không phải từng phần độc lập. Chẳng hạn:

| Chỉ số curl | Giá trị ví dụ | Đọc đúng |
| --- | ---: | --- |
| time_namelookup | 0,012 s | Tra tên xong sau 12 ms |
| time_connect | 0,040 s | Kết nối TCP xong sau 40 ms tính từ đầu |
| time_appconnect | 0,095 s | Bắt tay TLS xong sau 95 ms tính từ đầu |
| time_starttransfer | 1,280 s | Nhận byte phản hồi đầu tiên sau 1,28 s |
| time_total | 1,310 s | Hoàn tất tải phản hồi sau 1,31 s |

Khoảng từ TLS xong đến byte đầu tiên khoảng **1,185 s** trong ví dụ, có thể liên quan xử lý phía ứng dụng, upstream hoặc chờ truyền yêu cầu/đáp ứng. Cần đối chiếu log, tracing phía server trước khi quy trách nhiệm cho backend. Nếu DNS nhanh, TCP/TLS nhanh mà TTFB cao, chỉ chạy ping tiếp thường không đủ để tìm nguyên nhân.

Lưu ý kết quả phụ thuộc kết nối mới/tái sử dụng, proxy, cache, redirect, kích thước phản hồi và HTTP version. Hãy đo cùng endpoint, với điều kiện nhất quán. Lệnh trên hiển thị mã HTTP nhưng **không tự biến mọi mã 4xx/5xx thành lỗi curl**; cần xem cả http_code và nội dung/log tương ứng.

### Bước 5 — Đo thông lượng theo đúng hướng và tải

Với **iperf3**, cần máy chủ thử nghiệm do bạn hoặc đội vận hành kiểm soát và đồng ý cho tạo lưu lượng. Trên máy chủ thử nghiệm:

~~~bash
iperf3 -s
~~~

Tại máy khách (thay địa chỉ bằng máy chủ thử nghiệm đã thống nhất):

~~~bash
# TCP: máy khách gửi tới máy chủ trong 20 giây
iperf3 -c 192.0.2.10 -t 20

# TCP chiều ngược: máy chủ gửi tới máy khách trong 20 giây
iperf3 -c 192.0.2.10 -R -t 20

# UDP: phát theo mức đích 10 Mbit/s, đo jitter và loss phía nhận
iperf3 -c 192.0.2.10 -u -b 10M -t 20
~~~

Đọc **sender/receiver**, hướng lưu lượng, khoảng thời gian, retransmits nếu có, bitrate và UDP loss/jitter. Với UDP, tùy phiên bản iperf3, số jitter/lost datagrams từ phía nhận là điều đáng xem; tốc độ mục tiêu 10 Mbit/s chỉ là mức gửi yêu cầu, không đảm bảo đường đi đạt mức đó. TCP và UDP có cơ chế khác nhau nên không so “loss” hai phép thử như cùng một định nghĩa.

**Chú ý vận hành:** kiểm thử thông lượng có thể tạo tải đáng kể và làm ảnh hưởng dịch vụ khác. Chọn giới hạn lưu lượng/thời gian, lịch thử và đường đi an toàn; không tự mở iperf3 server ra Internet công cộng. Kết quả chỉ đại diện cho **đường tới iperf3 server** tại thời điểm thử, không trực tiếp chứng minh mọi ứng dụng đều đạt tốc độ đó.

### Bước 6 — Đối chiếu số đo với bằng chứng tầng thấp và log

Khi có quyền truy cập thiết bị, xem bộ đếm của NIC/switch/router (errors, discards, drops), tải cổng, trạng thái link và log thay đổi tuyến; với Wi-Fi xem tín hiệu, retry, roaming và kênh bị dùng nhiều. Với TCP có thể xem retransmissions, RTT ước lượng của socket và cửa sổ nghẽn; với thoại/video xem báo cáo chất lượng phiên (ví dụ loss, jitter, round-trip từ ứng dụng).

Nếu cần bắt gói bằng tcpdump/Wireshark, chỉ bắt lượng tối thiểu phục vụ điều tra, bảo vệ dữ liệu có thể chứa thông tin nhạy cảm. **Capture ở một đầu cho biết điều đầu đó quan sát được**, chưa đủ xác định chính xác router nào gây mất gói; capture đồng bộ ở hai đầu hoặc bộ đếm mạng giúp củng cố kết luận.

## 6. Ba tình huống chẩn đoán minh họa

### Tình huống A — Cuộc gọi họp chập chờn trên Wi-Fi

**Triệu chứng:** 5 người tại khu vực A nghe tiếng đứt quãng, trong khi người dùng Ethernet cùng văn phòng không báo lỗi.

**Dữ liệu ví dụ:** trong giờ xảy ra sự cố, máy Wi-Fi ping tới gateway 300 lần, mất 9 gói (3%), p50 = 5 ms, p95 = 95 ms; máy Ethernet cũng tới gateway mất 0/300 gói, p95 = 2 ms. Kiểm tra cuộc gọi cho thấy có đợt jitter tăng đúng thời điểm mất tiếng.

**Suy luận tạm thời:** dấu hiệu phát sinh ngay trên chặng tới gateway của nhóm Wi-Fi; ưu tiên kiểm tra mạng vô tuyến, roaming, tải kênh, retry hoặc thiết bị đầu cuối. Chưa đủ bằng chứng để kết luận chỉ riêng access point có lỗi.

**Bước tiếp:** kiểm tra retry và channel utilization của AP, đặt một máy thử tại vị trí tương tự nhưng dùng Ethernet, so sánh dữ liệu cùng cửa sổ thời gian. Không thay cấu hình kênh hoặc QoS hàng loạt theo suy đoán.

### Tình huống B — API chậm nhưng ping “đẹp”

**Triệu chứng:** API tra cứu mất hơn 1 giây cho một số yêu cầu.

**Dữ liệu ví dụ:** ping đến endpoint RTT 28–34 ms, không mất gói trong 200 mẫu. Curl đo DNS = 0,01 s, TCP = 0,04 s, TLS = 0,09 s, TTFB = 1,25 s, total = 1,29 s. Log ứng dụng cùng request ID ghi nhận truy vấn dữ liệu kéo dài gần 1 giây.

**Suy luận tạm thời:** phép thăm dò không chỉ ra bất thường rõ rệt ở giai đoạn kết nối; thời gian xử lý sau TLS và log truy vấn là hướng điều tra mạnh hơn. “Ping tốt” chỉ là một phần bằng chứng, không chứng minh mọi tầng mạng hoàn hảo.

**Bước tiếp:** đối chiếu p95/p99 thời gian xử lý và thời gian DB theo request ID, lượng request đồng thời, cache và phụ thuộc upstream. Sau cải thiện, đo lại đúng endpoint và mẫu tải tương đương.

### Tình huống C — Tải tệp chậm theo một chiều

**Triệu chứng:** tải dữ liệu từ chi nhánh về trung tâm chậm, nhưng đẩy dữ liệu chiều ngược lại khá nhanh.

**Dữ liệu ví dụ:** iperf3 TCP từ chi nhánh tới trung tâm đạt 72 Mbit/s; tùy chọn -R theo chiều trung tâm tới chi nhánh chỉ đạt 12 Mbit/s trong cùng thời gian thử; RTT nền khoảng 65 ms. Khi kiểm tra luồng chiều chậm có retransmissions và bộ đếm discard tăng tại một giao diện phía nhận.

**Suy luận tạm thời:** có bất thường theo hướng, nhưng chưa định vị chắc chắn điểm nghẽn. Không thể từ hai phép thử đơn lẻ kết luận “ISP giới hạn download”.

**Bước tiếp:** kiểm tra tải, shaping, errors/discards tại các thiết bị hai chiều, thử ở thời điểm ít tải, ghi interface và route thực tế; chỉ triển khai thay đổi sau khi xác minh phép thử đối chứng.

## 7. Những bẫy diễn giải thường gặp

| Kết luận vội | Vì sao sai hoặc thiếu | Cách làm đúng |
| --- | --- | --- |
| “Ping được là ứng dụng khỏe.” | ICMP thành công không kiểm tra cổng, TLS, HTTP hay backend. | Đo đúng giao thức dịch vụ và kết quả nghiệp vụ. |
| “Một hop mtr mất gói nên hop đó hỏng.” | Router có thể giới hạn phản hồi thăm dò. | Xem mất gói ở hop sau/đích và xác nhận bằng giao thức ứng dụng. |
| “0% loss trong 10 ping nghĩa là không có mất gói.” | Cỡ mẫu nhỏ và có thể không trùng lúc xảy ra lỗi. | Đo đủ lâu trong cửa sổ lỗi, báo rõ số mẫu. |
| “RTT trung bình 30 ms là không có giật.” | Giá trị lớn hiếm gặp và burst loss có thể bị che khuất. | Xem p95/p99, chuỗi thời gian và các lần timeout. |
| “Wi-Fi 866 Mbit/s thì tải phải đạt 866 Mbit/s.” | Tốc độ liên kết Wi-Fi là tốc độ danh nghĩa lớp vật lý, có overhead và cạnh tranh kênh. | Đo goodput thực tế, chất lượng tín hiệu, retry và tải kênh. |
| “UDP jitter 15 ms là tốt/xấu trong mọi dịch vụ.” | Cần xét codec, playout buffer, mục tiêu chất lượng và cách công cụ tính jitter. | Đối chiếu ngưỡng của ứng dụng, baseline và ảnh hưởng người dùng. |
| “Thông lượng thấp luôn do mạng.” | Có thể do CPU, disk, giới hạn máy chủ, TCP window hoặc giới hạn ứng dụng. | Kiểm tra cả hai đầu, đo so sánh và xem log hệ thống. |
| “Đổi DNS/QoS/MTU có thể thử ngay.” | Thay cấu hình khi chưa khoanh vùng làm nhiễu bằng chứng và có thể tăng tác động. | Xác định giả thuyết, chọn một phép kiểm chứng, ghi kết quả trước/sau. |

Các ngưỡng “tốt” hay “xấu” phụ thuộc ứng dụng, SLA/SLO, khoảng cách địa lý và đường cơ sở. Ví dụ RTT 100 ms có thể chấp nhận cho tải tệp nhưng gây khó chịu với điều khiển từ xa cần phản hồi nhanh. Không áp một ngưỡng duy nhất cho mọi hệ thống.

## 8. Bài thực hành: đo và viết báo cáo ngắn

**Bối cảnh giả định:** nhóm dùng web nội bộ tại chi nhánh B phản ánh thao tác chậm vào khoảng 14:00–14:20; ngoài khoảng đó bình thường. Bạn được cấp quyền đo từ một máy bị ảnh hưởng và một máy đối chứng.

**Yêu cầu thực hiện:**

1. Ghi endpoint được kiểm thử, IP phiên bản 4/6, đường kết nối (VPN/Wi-Fi/Ethernet), thời gian và múi giờ. Đưa ra ít nhất **hai giả thuyết cạnh tranh**, chẳng hạn mạng tại chi nhánh bị bão hòa hoặc backend xử lý tăng.
2. Trong cửa sổ lỗi, đo ping có đủ số mẫu tới gateway và endpoint; báo số mất trên tổng số gửi, min/avg/max hoặc phân vị nếu công cụ cung cấp. Ghi rõ khi endpoint không phản hồi ICMP.
3. Dùng curl đo DNS/TCP/TLS/TTFB/total của **cùng URL**, lặp lại đủ lần để thấy phân bố; so với máy đối chứng, đồng thời kiểm tra mã HTTP.
4. Chỉ khi cần thử sức tải của đường truyền và có máy chủ thử nghiệm phù hợp, chạy iperf3 hai hướng với giới hạn đã thống nhất; quan sát throughput, retransmits, jitter/loss nếu sử dụng UDP.
5. Viết kết luận theo mẫu bên dưới và đề xuất **một phép thử tiếp theo có khả năng phân biệt các giả thuyết**. Không thay cấu hình trong giai đoạn thu thập bằng chứng.

**Mẫu báo cáo có thể dùng trực tiếp:**

~~~text
Triệu chứng và tác động:
Nguồn/đích, giao thức, đường kết nối:
Khung thời gian (múi giờ), số lượng người dùng ảnh hưởng:
Đối chứng và baseline:
RTT (số mẫu, p50/p95/max hoặc min/avg/max):
Loss (gói mất/gói gửi, phương pháp):
Jitter (giá trị, công cụ và cách đo):
Throughput/goodput (hướng, giao thức, thời lượng):
HTTP (DNS/TCP/TLS/TTFB/total, mã trạng thái):
Quan sát trực tiếp:
Giả thuyết và mức chắc chắn:
Bằng chứng còn thiếu / phép thử phân biệt tiếp theo:
Kết quả sau kiểm chứng:
~~~

**Tự kiểm tra kết luận:** nếu hai máy cùng gateway đều ping ổn định nhưng chỉ một URL có TTFB cao, hướng điều tra ưu tiên là thành phần xử lý/đường tới URL đó. Nếu RTT tới gateway tăng vọt khi tải lên và mất gói xảy ra đồng thời trên nhiều dịch vụ, hướng điều tra ưu tiên là đường truy cập cục bộ, tải hàng đợi và thiết bị liên quan. Đây là định hướng điều tra, không phải kết luận nguyên nhân cuối cùng.

## 9. Ghi nhớ để sử dụng trong trực sự cố

Một mô tả sự cố tốt phải trả lời được: **đo cái gì, từ đâu đến đâu, lúc nào, bao nhiêu mẫu, theo hướng nào, trong điều kiện tải ra sao và ảnh hưởng tới ứng dụng nào**. Độ trễ đo tốc độ phản hồi; mất gói đo tính đầy đủ của truyền gói trong phạm vi phép đo; jitter đo độ đều đặn; thông lượng đo lượng dữ liệu truyền thành công. So sánh chúng với nhau, với baseline và với thời gian xảy ra triệu chứng giúp khoanh vùng hợp lý.

Khi chưa có dữ liệu xác nhận, hãy ghi “nghi ngờ” và nêu phép thử tiếp theo. Chẩn đoán mạng đáng tin cậy là một chuỗi **quan sát → giả thuyết → phép đo phân biệt → đối chiếu → xác nhận**, chứ không phải đổi cấu hình cho đến khi triệu chứng tạm biến mất.
