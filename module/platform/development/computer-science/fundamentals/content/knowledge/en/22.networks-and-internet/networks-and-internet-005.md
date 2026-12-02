# Băng thông, thông lượng, độ trễ, mất gói và jitter

Một học viên có thể tải tệp bài giảng rất nhanh nhưng vẫn thấy hình ảnh giật khi tham gia lớp học trực tuyến. Một người khác có thể đo được đường truyền “300 Mbps” nhưng mất vài giây mới mở xong một trang web. Một ứng dụng chấm bài trực tuyến có thể gửi mỗi yêu cầu chỉ vài kilobyte nhưng vẫn thường xuyên timeout. Các hiện tượng ấy cho thấy **tốc độ mạng không phải một đại lượng duy nhất**.

Năm khái niệm quan trọng cần hiểu riêng là:

- **Băng thông (bandwidth):** năng lực truyền dữ liệu của kênh hoặc đường truyền, khi dùng từ theo nghĩa phổ biến trong mạng máy tính.
- **Thông lượng (throughput):** lượng dữ liệu thực sự được truyền thành công tại điểm đo trong một khoảng thời gian.
- **Độ trễ (latency):** thời gian cần để dữ liệu hoặc một tương tác đi từ điểm này đến điểm khác theo một định nghĩa đo cụ thể.
- **Mất gói (packet loss):** gói tin dự kiến được truyền nhưng không tới được điểm quan sát hoặc không được nhận hợp lệ theo tiêu chí phép đo.
- **Jitter:** độ biến thiên thời gian truyền/đến của các gói hay biến thiên độ trễ, phải xác định công thức và phạm vi đo.

Bài **“Băng thông, thông lượng, độ trễ, mất gói và jitter”**, thuộc chương **Mạng và Internet** của mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, giúp xây dựng tư duy đo lường, mô hình hóa hiệu năng mạng và kết nối với cách chương trình vận hành trên hệ điều hành, cấu trúc dữ liệu hàng đợi, thuật toán điều khiển tắc nghẽn và các hệ thống thực tế như video học trực tuyến, API, cơ sở dữ liệu và hệ thống chấm bài.

**Thông điệp xuyên suốt:** Mỗi con số hiệu năng chỉ có ý nghĩa khi biết **đang đo cái gì, ở đâu, trong khoảng thời gian nào, bằng công cụ nào và dưới điều kiện tải ra sao**. Một kết nối có băng thông cao vẫn có thể có độ trễ cao, mất gói hoặc jitter lớn.

## 1. Bức tranh tổng thể: năm đại lượng, năm câu hỏi khác nhau

Hãy tưởng tượng một đường giao thông từ thư viện tới trường học:

- **Băng thông:** đường có khả năng cho bao nhiêu xe đi qua mỗi giây trong điều kiện thiết kế?
- **Thông lượng:** thực tế có bao nhiêu xe đi qua trong mỗi giây?
- **Độ trễ:** một chiếc xe cần bao lâu để tới trường?
- **Mất gói:** có bao nhiêu chuyến xe dự kiến không đến được đích?
- **Jitter:** thời gian đến của các chuyến xe có đều đặn không?

Phép so sánh giúp hình dung nhưng không phải tương đương vật lý hoàn toàn: gói tin không phải xe có kích thước bất biến, mạng có cơ chế retransmission, định tuyến và giới hạn thông tin khác đường bộ.

| Đại lượng | Câu hỏi | Đơn vị thường dùng | Cần phân biệt |
| --- | --- | --- | --- |
| Băng thông/khả năng truyền | Tuyến có thể mang dữ liệu nhanh tới đâu? | bit/s, Mbps, Gbps | Capacity lý thuyết, tốc độ link quảng cáo, khả dụng thực |
| Thông lượng | Thực sự chuyển được bao nhiêu dữ liệu mỗi giây? | bit/s, MB/s | Payload hay tổng bytes trên dây; một chiều hay hai chiều |
| Độ trễ | Một dữ liệu/yêu cầu mất bao lâu để đi và nhận đáp ứng? | ms, µs, s | One-way delay, RTT, application response time |
| Mất gói | Bao nhiêu gói không nhận được theo tiêu chí đo? | Số gói, % | Mất trong mạng, gói bị loại ở ứng dụng, timeout, reorder |
| Jitter | Các độ trễ hoặc khoảng đến biến động ra sao? | ms hoặc độ đo thống kê | Không có một công thức duy nhất cho mọi công cụ |

Một đường truyền có thể đồng thời đạt throughput cao và latency cao khi hàng đợi đầy; hoặc latency thấp nhưng throughput thấp do chỉ truyền một ít dữ liệu. Vì thế không có một phép đo đơn lẻ gọi chung là “mạng nhanh”.

### 1.1. Sơ đồ đường đi của một request

~~~text
Thiết bị học viên
    |
    | Wi-Fi / Ethernet
    v
Router/AP tại nhà hoặc trường
    |
    | Đường truy cập của ISP
    v
Mạng của nhà cung cấp
    |
    | Các router trung gian / peering
    v
Mạng của trung tâm dữ liệu
    |
    | Load balancer / firewall
    v
Máy chủ API / video / bài học
~~~

Ở mỗi hop có thể có **giới hạn tốc độ truyền**, **thời gian lan truyền**, **xử lý**, **hàng đợi** và **rủi ro mất gói**. Phản hồi còn phải quay lại theo một tuyến có thể khác.

Đường mạng thực tế không nhất thiết cố định: điều kiện Wi-Fi, định tuyến, chính sách ISP, VPN, số người dùng chia sẻ đường truyền, máy chủ và thời điểm đo đều ảnh hưởng kết quả.

### 1.2. Không nhầm đại lượng mạng với thời gian ứng dụng

Một trang web tải trong 4 giây có thể gồm:

- Phân giải DNS.
- Kết nối TCP và thiết lập TLS.
- Chờ máy chủ xác thực hoặc truy vấn DB.
- Truyền HTML, JavaScript, ảnh, video.
- Trình duyệt xử lý, tải dependency và render.

**Thời gian tải trang** là kết quả của nhiều thành phần, không phải chỉ “latency mạng = 4 giây”. Muốn tìm nguyên nhân, phải tách các đoạn và định nghĩa thời gian đang đo.

## 2. Đơn vị: bit, byte, giây và những phép đổi cần chính xác

### 2.1. Bit/s khác byte/s

Một **bit (b)** là đơn vị nhị phân; một **byte (B)** thông dụng gồm 8 bit:

\[
1\text{ B}=8\text{ b}.
\]

Vì vậy:

\[
1\text{ MB/s}=8\text{ Mb/s}
\]

khi dùng MB và Mb theo tiền tố thập phân tương ứng.

| Ký hiệu | Nghĩa theo thập phân | Số bit nếu biểu diễn bằng bit |
| --- | ---: | ---: |
| 1 kb/s | 1.000 bit/s | 1.000 |
| 1 Mb/s | 1.000.000 bit/s | 1.000.000 |
| 1 Gb/s | 1.000.000.000 bit/s | 1.000.000.000 |
| 1 kB/s | 1.000 byte/s | 8.000 |
| 1 MB/s | 1.000.000 byte/s | 8.000.000 |
| 1 GB/s | 1.000.000.000 byte/s | 8.000.000.000 |

**Mbps** là megabit mỗi giây; **MB/s** là megabyte mỗi giây. Một đường truyền 100 Mbps không có nghĩa ứng dụng tải 100 MB mỗi giây. Trong giả định lý tưởng, 100 Mbps tương ứng **12,5 MB/s**, trước overhead và giới hạn khác.

### 2.2. MB và MiB không giống nhau

Tiền tố nhị phân:

\[
1\text{ MiB}=2^{20}\text{ B}=1.048.576\text{ B}.
\]

Tiền tố thập phân:

\[
1\text{ MB}=10^6\text{ B}.
\]

Khi tính dung lượng tệp tải xuống, nên nêu rõ đang dùng MB hay MiB. Nếu tệp là 100 MiB, số bytes là 104.857.600, **không phải** 100.000.000.

### 2.3. Millisecond và microsecond

\[
1\text{ s}=1.000\text{ ms}=1.000.000\text{ µs}.
\]

Ví dụ: 50 ms = 0,05 s. Khi dùng công thức băng thông nhân độ trễ, phải chuyển độ trễ sang giây nếu băng thông đang là bit/s.

### 2.4. Mỗi giây là một tốc độ, không phải kích thước

Một phép nhân đúng về thứ nguyên:

\[
\text{Dung lượng (bit)}
=
\text{Tốc độ (bit/s)}
\times
\text{Thời gian (s)}.
\]

Ví dụ, nếu thực sự đạt goodput 40 Mb/s trong 5 giây:

\[
40\times5=200\text{ Mb}=25\text{ MB}.
\]

Con số 25 MB chỉ đúng khi throughput đã được định nghĩa là **payload hữu ích** và duy trì ổn định trong suốt 5 giây; nếu là tốc độ link, dung lượng file hoàn tất có thể thấp hơn vì overhead, nghẽn và startup.

### 2.5. Cẩn trọng với “Mbps” ghi trên thiết bị

Tốc độ Wi-Fi quảng cáo có thể là **PHY link rate**, không phải thông lượng ứng dụng. Ethernet 1 Gbps là tốc độ nominal của link theo giao thức, vẫn có overhead khung và các tầng trên.

Khi đọc một kết quả speed test, cần hỏi: tốc độ download hay upload? Đo TCP hay UDP? Bao nhiêu kết nối song song? Số được báo là application payload, transport payload hay tổng lưu lượng tại interface?

## 3. Băng thông: khả năng của kênh và điểm nghẽn

### 3.1. Các nghĩa khác nhau của từ bandwidth

Trong điện tử và thông tin, **bandwidth** có thể chỉ **độ rộng dải tần** (Hz). Trong giao tiếp mạng thông thường, “băng thông 100 Mbps” thường chỉ **tốc độ truyền danh định hoặc năng lực truyền dữ liệu của một link**, đơn vị bit/s.

Hai nghĩa liên quan đến lý thuyết truyền tin nhưng **không đồng nhất**. Bài này nói về bandwidth theo nghĩa **bit/s**, trừ khi có ghi rõ Hz.

### 3.2. Link capacity và available bandwidth

- **Link capacity:** Giới hạn kỹ thuật mà một link có thể truyền theo mô hình hoặc tiêu chuẩn của nó.
- **Available bandwidth:** Phần năng lực có thể dùng thêm tại thời điểm quan sát, sau lưu lượng cạnh tranh và các ràng buộc khác.
- **Achievable throughput:** Lượng dữ liệu ứng dụng đo được với giao thức, thiết bị và điều kiện thử cụ thể.

Một link 1 Gbps có thể chỉ cho ứng dụng đạt vài trăm Mbps do Wi-Fi ở đầu khác, CPU, server, congestion control hoặc các link phía sau chậm hơn.

### 3.3. Bottleneck của một đường đi nối tiếp

Nếu đường truyền đi qua các link nối tiếp có khả năng:

~~~text
Client --[100 Mbps]-- R1 --[40 Mbps]-- R2 --[1 Gbps]-- Server
~~~

Trong mô hình đơn giản, năng lực truyền lâu dài dọc đường đi bị giới hạn bởi **link chậm nhất**:

\[
C_{\text{path}}\leq\min(C_1,C_2,\ldots,C_n).
\]

Với 100, 40 và 1000 Mbps, bottleneck nominal là **40 Mbps**. Thông lượng hữu ích có thể thấp hơn 40 Mbps do header, cạnh tranh, mất gói hoặc giới hạn của điểm cuối.

Đây là mô hình một tuyến nối tiếp đơn giản; load balancing, multipath, wireless shared media và rate limiting có thể làm giới hạn thực tế phức tạp hơn.

### 3.4. Shared medium và tranh chấp

Wi-Fi thường là một môi trường truyền **chia sẻ** trong phạm vi radio và kênh. Nhiều thiết bị cạnh tranh airtime; tốc độ PHY cao của một thiết bị không nghĩa mỗi thiết bị được toàn bộ capacity.

Ví dụ hai thiết bị cùng nhận dữ liệu với cùng tốc độ link không nhất thiết chia đều đúng 50/50. Kết quả phụ thuộc chất lượng tín hiệu, điều kiện interference, airtime scheduling, kích thước frame và traffic pattern.

### 3.5. Tăng băng thông không tự giảm mọi độ trễ

Nếu một tuyến cáp quang dài gây **propagation delay** lớn, nâng link từ 100 Mbps lên 1 Gbps không làm tín hiệu ánh sáng truyền qua quãng đường nhanh hơn đáng kể. Nó giúp giảm **transmission/serialization delay** cho cùng lượng dữ liệu và có thể giảm queueing khi link trước đây là bottleneck.

Ngược lại, nếu độ trễ chính do server mất 800 ms xử lý DB, nâng băng thông Internet không tự giảm 800 ms đó.

### 3.6. Uplink và downlink có thể khác nhau

Một gói cước truy cập có thể 300 Mbps download nhưng 30 Mbps upload. Người học tải video rất nhanh nhưng **gửi video camera, tải bài nộp hoặc chia sẻ màn hình** bị giới hạn bởi uplink.

Ngay cả request nhỏ cũng cần upload để gửi đi; một đường uplink bị bão hòa có thể làm tăng độ trễ của ACK, DNS request hoặc điều khiển ứng dụng khác.

## 4. Thông lượng: tốc độ thực đạt được

**Throughput** là lượng dữ liệu đã được chuyển hoặc xử lý thành công tại **một điểm đo** trong **một khoảng thời gian**. Cần ghi rõ “thành công” ở mức nào: byte đi qua interface, byte TCP được xác nhận, byte nhận tại ứng dụng hay byte dữ liệu có ý nghĩa đối với người dùng.

### 4.1. Công thức cơ bản

Trong khoảng \(\Delta t\):

\[
Throughput=\frac{D}{\Delta t},
\]

với D là lượng dữ liệu được tính theo tiêu chí đã chọn. Nếu D tính bằng bit và thời gian tính bằng giây, throughput có đơn vị bit/s.

Ví dụ một ứng dụng nhận đủ 60 MB dữ liệu trong 12 giây:

\[
T=\frac{60\times8}{12}=40\text{ Mb/s}.
\]

Giá trị này có thể gọi là **application throughput hoặc goodput** nếu 60 MB là payload hữu ích duy nhất, không tính dữ liệu truyền lại. Không được suy rằng link vật lý chỉ có capacity 40 Mbps.

### 4.2. Thông lượng trung bình và tức thời

Nếu truyền 100 MB trong 20 giây, tốc độ trung bình có thể là 40 Mbps. Tuy nhiên tốc độ theo từng giây có thể thay đổi:

~~~text
Tốc độ (Mb/s)
80 |          ████
60 |      ████    ████
40 |  ████            ████
20 |                      ████
 0 +----------------------------> thời gian
~~~

Một công cụ đo throughput theo cửa sổ 1 giây cho hình dạng biến động khác công cụ đo trung bình 20 giây. Khi so sánh, phải dùng **cùng cửa sổ, cùng đơn vị, cùng hướng truyền và cùng tiêu chí byte**.

### 4.3. Thông lượng giới hạn bởi nhiều điều kiện

Một mô hình trực giác:

\[
T_{\text{achievable}}
\leq\min(
C_{\text{path}},
C_{\text{sender}},
C_{\text{receiver}},
C_{\text{protocol}},
C_{\text{application}}
),
\]

trong đó mỗi đại lượng cùng đơn vị bit/s và được hiểu là một ràng buộc cho workload đang xét. Đây là **mô hình hóa giới hạn**, không phải công thức tính throughput chính xác của TCP.

Ví dụ:
- Máy chủ chỉ đọc đĩa 25 MB/s.
- Đường mạng có khả năng 1 Gbps = 125 MB/s theo đổi đơn vị thập phân.
- Client chỉ giải nén và ghi file 15 MB/s.

End-to-end rate hữu ích có thể bị giới hạn gần **15 MB/s** bởi client, ngay cả khi mạng không nghẽn.

### 4.4. Một kết nối và nhiều kết nối song song

Một TCP connection có thể chưa khai thác hết đường truyền nếu bị giới hạn bởi congestion window, receive window, RTT hoặc behavior của server. Một speed test chạy nhiều kết nối song song có thể báo aggregate throughput cao hơn một connection.

Điều đó **không nhất thiết chứng minh** rằng một lần tải tệp đơn lẻ đạt cùng tốc độ. Muốn đánh giá ứng dụng thực tế, phải đo theo **mẫu kết nối tương tự workload**.

### 4.5. Throughput của link và throughput end-to-end

Một router có thể chuyển 900 Mbps trên interface nhưng endpoint chỉ nhận 850 Mbps dữ liệu ứng dụng. Hai con số không mâu thuẫn:

- Interface đo khung và các byte theo tầng.
- Endpoint có thể loại header, padding, retransmission và dữ liệu không thuộc payload.
- Một phép đo tổng mọi flow khác phép đo một flow cụ thể.

Trước khi so sánh, phải thống nhất **điểm đo và tầng của giao thức**.

### 4.6. Throughput và số request mỗi giây

Đối với API, throughput đôi khi được đo bằng **requests/second (RPS)** hoặc **jobs/second** thay vì bit/s. Đó là thông lượng công việc, không phải cùng đơn vị với network throughput.

Nếu 100 request/giây, mỗi response hữu ích 10 kB, tốc độ payload response trung bình là:

\[
100\times10\,000\times8
=8\,000\,000\text{ bit/s}
=8\text{ Mb/s}.
\]

Chưa kể request header, response header, retransmission, TLS hoặc metadata của mạng.

**Hai API cùng 100 RPS có thể dùng băng thông rất khác nhau** nếu response size khác nhau.

## 5. Goodput, overhead và efficiency

**Goodput** thường chỉ tốc độ **dữ liệu ứng dụng hữu ích mới được nhận thành công**, loại bỏ overhead giao thức và dữ liệu retransmit. Vì thế goodput có thể thấp hơn throughput đo ở một tầng thấp hơn.

### 5.1. Các lớp dữ liệu được đóng gói

Một ứng dụng gửi nội dung qua HTTP/TLS/TCP/IP/Ethernet có thể có cấu trúc khái niệm:

~~~text
Ethernet frame
  ├─ Ethernet header / trailer
  └─ IP packet
       ├─ IP header
       └─ TCP segment
            ├─ TCP header
            └─ TLS records / application bytes
                 ├─ TLS metadata nếu có
                 └─ HTTP content
~~~

Đây là mô hình khái niệm; vị trí và chi phí header phụ thuộc phiên bản IP, VLAN, TCP options, TLS version, framing và các tầng link khác. Với HTTP/3, dữ liệu dùng QUIC trên UDP, **không phải TCP** như sơ đồ trên.

### 5.2. Hiệu suất dùng link

Trong một cửa sổ đo:

\[
Efficiency=\frac{UsefulPayloadBits}{TotalTransmittedBits}
\]

nếu tử và mẫu dùng **cùng thời gian, hướng và điểm đo có thể đối chiếu**.

Giả sử một phép truyền gửi 1.000.000 bit trên link; ứng dụng nhận đúng 800.000 bit payload hữu ích mới. Efficiency theo định nghĩa này là:

\[
\frac{800\,000}{1\,000\,000}=0{,}8=80\%.
\]

Số 20% còn lại có thể gồm header, retransmission, control traffic, padding hoặc lưu lượng khác nếu phép đo gộp chung. Không thể chỉ từ tỷ lệ 80% kết luận **packet loss = 20%**.

### 5.3. Ví dụ overhead đơn giản, có giới hạn

Giả sử một gói IPv4/TCP **không có options**, không có TLS và chỉ xét phần IP+TCP:

- IPv4 header thường 20 byte.
- TCP header tối thiểu 20 byte.
- TCP payload 1460 byte.

Số bytes trong IP packet:

\[
20+20+1460=1500\text{ B}.
\]

Tỷ lệ payload TCP trong IP packet:

\[
\frac{1460}{1500}\approx97{,}33\%.
\]

Đây chỉ là **tỷ lệ trong IP packet**, không bao gồm Ethernet preamble, inter-frame gap, header/trailer Ethernet, VLAN, TLS, retransmission hoặc các gói điều khiển. Nếu tính tổng bits trên dây theo chuẩn Ethernet cụ thể, tỷ lệ sẽ thấp hơn.

### 5.4. Header overhead đặc biệt đáng kể với gói nhỏ

Giả sử vẫn có 40 byte header IPv4+TCP như ví dụ, nhưng payload chỉ 40 byte:

\[
\eta=\frac{40}{40+40}=50\%.
\]

Trong mô hình giản lược này, một nửa bytes trong IP packet là header. Một gói payload lớn hơn có thể đạt tỷ lệ payload cao hơn.

Nhưng **không vì vậy mà gom mọi thông điệp thành gói cực lớn**: MTU, latency, lỗi khi truyền, giới hạn buffer, fairness và nhu cầu tương tác nhỏ cũng quan trọng. Các giao thức và stack mạng đã có cơ chế segmentation, buffering và congestion control phù hợp.

### 5.5. Retransmission làm mất hiệu quả, không đồng nghĩa mất dữ liệu ứng dụng

Với TCP, khi gói chứa dữ liệu không được xác nhận và cơ chế phát hiện loss hoạt động, dữ liệu có thể được gửi lại. Ứng dụng có thể cuối cùng nhận đúng toàn bộ byte stream nhưng mạng đã dùng **nhiều bytes hơn** vì retransmission.

Vì thế:
- **Packet loss ở mạng** có thể xảy ra.
- **Application data loss** có thể bằng 0 trong một truyền TCP hoàn tất.
- **Goodput** vẫn giảm do thời gian và bits lãng phí cho truyền lại, kiểm soát tắc nghẽn hoặc giới hạn tốc độ.

Không dùng một số goodput thấp để suy ngược trực tiếp “mất bao nhiêu phần trăm gói” nếu không có thêm phép đo.

### 5.6. Compression và dedup thay đổi cách đếm

Một file 100 MB có thể được nén xuống 20 MB để truyền. Nếu đo bytes **trên mạng**, chỉ có khoảng 20 MB payload nén cộng overhead. Nếu đo bytes **nội dung đã giải nén**, có 100 MB dữ liệu hữu ích ở đích.

Cả hai phép đo đều có mục đích, nhưng không được tính “goodput trên mạng 5 lần capacity” mà không nói rõ **đang đo output sau giải nén**, không phải bits truyền vật lý.

## 6. Độ trễ: thời gian truyền dữ liệu và thời gian đáp ứng

**Latency** là một đại lượng thời gian. Trong mạng, nó có thể nói về **one-way delay** của gói hoặc **round-trip time (RTT)**. Ở tầng ứng dụng, còn có **response time** gồm cả xử lý máy chủ và các bước khác.

### 6.1. Bốn thành phần trễ trong mô hình mạng

Một cách phân rã kinh điển:

\[
d_{\text{nodal}}=
d_{\text{processing}}+
d_{\text{queueing}}+
d_{\text{transmission}}+
d_{\text{propagation}}.
\]

- **Processing delay:** Thiết bị xử lý header, bảng định tuyến, kiểm tra tính hợp lệ và các công việc khác.
- **Queueing delay:** Gói chờ trong buffer trước khi được chuyển tiếp.
- **Transmission/serialization delay:** Thời gian đưa các bit của gói lên link.
- **Propagation delay:** Thời gian tín hiệu di chuyển qua môi trường vật lý.

Công thức này là **mô hình cho một nút/link**, không bao gồm sẵn toàn bộ thời gian DNS, kết nối TCP/TLS hay xử lý logic của ứng dụng.

### 6.2. Transmission delay

Với gói dài L bit và tốc độ truyền R bit/s:

\[
d_{\text{transmission}}=\frac{L}{R}.
\]

Ví dụ một gói có kích thước 1500 byte:

\[
L=1500\times8=12\,000\text{ bit}.
\]

Trên link 10 Mb/s:

\[
d=\frac{12\,000}{10\,000\,000}=0{,}0012\text{ s}=1{,}2\text{ ms}.
\]

Trên link 100 Mb/s, cùng gói:

\[
d=0{,}12\text{ ms}.
\]

Đây là thời gian **serialize một gói tại link**, không phải thời gian toàn bộ gói đi qua Internet từ đầu tới cuối. Tùy loại frame/tầng đo, L trên dây có thể lớn hơn 1500 byte.

### 6.3. Propagation delay

Với khoảng cách d và tốc độ lan truyền v trong môi trường:

\[
d_{\text{propagation}}=\frac{d}{v}.
\]

Ví dụ tuyến vật lý dài 2000 km, giả sử tín hiệu lan truyền với \(v=2\times10^8\) m/s:

\[
d_{\text{propagation}}
=\frac{2\,000\,000}{200\,000\,000}
=0{,}01\text{ s}=10\text{ ms}.
\]

Đây là **một chiều** và chỉ tính thời gian lan truyền theo độ dài tuyến giả định. RTT tối thiểu do riêng đường đi thuận và về cùng chiều dài có thể xấp xỉ 20 ms; thực tế còn thêm tuyến vòng, thiết bị, hàng đợi và bất đối xứng.

### 6.4. Serialization delay khác propagation delay

Một ví dụ trực giác:

- **Serialization**: mất bao lâu để đẩy tất cả các bit của gói lên dây.
- **Propagation**: một bit đã được gửi mất bao lâu để tới đích dọc dây.

Tăng R giảm serialization time. R không làm thay đổi đáng kể tốc độ truyền tín hiệu v trong sợi quang đang dùng. Điều này giải thích vì sao đường truyền có capacity rất cao vẫn có một **giới hạn trễ do khoảng cách vật lý**.

### 6.5. Queueing delay

Khi nhiều flow gửi qua cùng một link, gói có thể phải đợi những gói khác đang được phục vụ. Nếu link đang bận, queueing delay có thể tăng mạnh.

Một mô hình đơn giản với Q bit đang xếp trước gói và link truyền R bit/s:

\[
d_{\text{queue,approx}}\approx\frac{Q}{R}.
\]

Nếu có 1.000.000 bit đứng trước một gói trên link 10 Mb/s, chỉ tính việc serialize backlog đó mất khoảng:

\[
\frac{1\,000\,000}{10\,000\,000}
=0{,}1\text{ s}=100\text{ ms}.
\]

Mô hình bỏ qua scheduling, gói đến thêm, ưu tiên lưu lượng và cơ chế hàng đợi. Nhưng nó cho thấy **buffer lớn không tự làm mạng tốt hơn**.

### 6.6. RTT và one-way delay

**One-way delay** là thời gian từ điểm A đến B. **RTT (round-trip time)** là thời gian cho một trao đổi từ A tới B rồi có phản hồi về A, theo định nghĩa phép đo.

\[
RTT\not\equiv2\times\text{one-way delay}
\]

trong trường hợp tổng quát. Tuyến đi và về có thể khác, có queue khác hoặc thời gian xử lý phản hồi khác.

Một phép đo ping ICMP thường báo thời gian giữa gửi echo request và nhận echo reply. Nó **không đơn thuần đo độ trễ một chiều**, cũng không bao gồm toàn bộ chi phí HTTP/TLS/DB của ứng dụng.

### 6.7. Response time của ứng dụng

Giả sử một request API có:

- 20 ms cho các bước mạng chiều đi.
- 80 ms xử lý backend/DB.
- 25 ms cho mạng chiều về.

Thời gian từ gửi request đến nhận response theo giả định là:

\[
20+80+25=125\text{ ms}.
\]

Không nên gọi tất cả 125 ms là **network latency**, vì 80 ms là xử lý máy chủ. Khi phân tích hiệu năng, cần tách thời gian client, network và server bằng instrumentation phù hợp.

### 6.8. Tail latency

Một hệ có độ trễ trung bình 40 ms nhưng 1% request mất 2 giây có thể vẫn gây trải nghiệm rất tệ. Vì vậy nhiều dịch vụ quan tâm:

- P50 (median).
- P90, P95, P99.
- Maximum hoặc những outlier có nguyên nhân.
- Phân phối theo vùng địa lý, endpoint và thời điểm.

Ví dụ P99 = 400 ms nghĩa theo phương pháp percentile được chọn, khoảng 99% quan sát không lớn hơn ngưỡng ấy. **Không được lấy giá trị trung bình làm đại diện duy nhất** khi có đuôi dài.


## 7. Mất gói (packet loss): gói đi đâu và vì sao không tới?

Trong mạng gói, một packet có thể bị **drop** trên đường truyền, không được chuyển tới đích hoặc không được chấp nhận theo điều kiện đo. “Mất gói” thường được báo bằng tỷ lệ phần trăm nhưng phải biết **loại gói**, **điểm quan sát** và **cửa sổ thời gian**.

### 7.1. Tỷ lệ mất gói cơ bản

Nếu gửi N gói được đánh số và trong phạm vi phép đo chỉ nhận đúng R gói duy nhất hợp lệ:

\[
LossRate=\frac{N-R}{N}\times100\%.
\]

Ví dụ gửi 10.000 gói UDP có số thứ tự ứng dụng, nhận 9.900 số thứ tự duy nhất trong thời hạn đã định:

\[
LossRate=\frac{10\,000-9\,900}{10\,000}\times100\%=1\%.
\]

Công thức cần điều kiện: không tính gói nhận trùng làm tăng R; phải xác định cách xử lý gói đến muộn, reorder, gói bị lỗi và kết thúc phiên. Nếu đích nhận sau **deadline đo**, phép đo thời gian thực có thể xem là mất hữu ích dù gói chưa bị drop vật lý.

### 7.2. Các nguyên nhân thường gặp

**Tắc nghẽn (congestion):** Router hoặc thiết bị trung gian không đủ buffer/khả năng xử lý cho lượng gói đến, nên một số gói bị drop.

**Lỗi link/tín hiệu:** Wi-Fi nhiễu, suy hao, lỗi truyền hoặc điều kiện radio làm khung không được nhận đúng; tầng link có thể truyền lại một số lần trước khi tầng IP thấy mất.

**Chính sách quản lý:** Firewall, ACL, rate limit hoặc QoS có thể chủ động loại gói theo quy tắc.

**Thiết bị/quy trình:** NIC, driver, hệ điều hành hoặc ứng dụng có buffer nhận đầy, xử lý không kịp, dẫn đến drop ở những tầng khác nhau.

**Định tuyến và sự cố:** Link down, thay tuyến, lỗi cấu hình, TTL/hop-limit hết hoặc mất kết nối tạm thời.

**Không đủ MTU/đường truyền phù hợp:** Một gói quá lớn có thể bị drop nếu không được xử lý theo cơ chế fragmentation/Path MTU Discovery và chính sách tương ứng.

Không có một nguyên nhân duy nhất cho mọi packet loss. Cần phân biệt loss trên **wireless link**, **IP path**, **transport** và **application stream**.

### 7.3. Có thể mất ở những vị trí khác nhau

~~~text
Ứng dụng gửi
  |
  | buffer ứng dụng
  v
Transport / socket send buffer
  |
  | NIC / Wi-Fi driver
  v
Router 1 ----> Router 2 ----> Router 3
       drop?       drop?
  |
  v
Receiver NIC / OS receive buffer
  |
  | ứng dụng đọc không kịp?
  v
Ứng dụng nhận và xử lý
~~~

Nếu ứng dụng đọc UDP chậm và kernel receive buffer đầy, một datagram có thể bị loại **ngay tại thiết bị nhận**, không phải trong mạng Internet trung gian. Vì vậy đo chỉ ở router chưa đủ hiểu mất ở ứng dụng.

### 7.4. Loss không luôn phân bố độc lập

Trong một số bài toán lý tưởng, ta giả sử mỗi gói mất độc lập với xác suất p. Nhưng mạng thực tế có thể bị **burst loss**, tức nhiều gói liên tiếp mất do một giai đoạn nhiễu, queue tràn hoặc chuyển tuyến.

Đối với âm thanh/video, mất năm gói liên tiếp có thể gây gián đoạn nặng hơn năm gói rải rác tùy codec và cơ chế khôi phục. Chỉ báo loss rate trung bình 1% **không mô tả đầy đủ độ dài và vị trí của các cụm loss**.

### 7.5. Mất gói và packet reordering

Các gói có thể tới theo thứ tự khác thứ tự gửi vì đường truyền, xử lý song song hoặc các thay đổi trong mạng. Một hệ quan sát thứ tự 1, 2, 4, 3, 5 **không được kết luận gói 3 đã mất** chỉ vì nó chưa tới khi gói 4 xuất hiện.

Nếu cần phân biệt mất và đến trễ, ứng dụng có thể:
- Gắn sequence number.
- Đặt deadline hoặc cửa sổ nhận.
- Ghi nhận packet đến muộn, duplicate, reorder.
- So sánh cuối phiên sau một khoảng chờ nhất định.

Một gói đến sau deadline có thể **không hữu ích** cho cuộc gọi thời gian thực dù vẫn được tính là “đã đến” theo phép đo mạng thuần.

### 7.6. Packet loss và bit error rate

**Bit Error Rate (BER)** là tỷ lệ bit sai theo định nghĩa đo ở tầng vật lý; **Packet Loss Rate (PLR)** là tỷ lệ gói không được nhận theo tiêu chí. Hai đại lượng không đồng nhất.

Một lỗi bit trong frame có thể bị cơ chế kiểm lỗi phát hiện và loại frame, dẫn tới một lần truyền lại ở link hoặc mất gói ở tầng trên. Ngược lại, một packet có thể mất do queue tràn dù tín hiệu vật lý không có bit lỗi.

### 7.7. TCP có thể che loss khỏi ứng dụng nhưng không xóa hậu quả

TCP cung cấp một **dòng byte tin cậy, có thứ tự** theo hợp đồng giao thức. Khi một segment dữ liệu bị mất, bên gửi có thể retransmit. Ứng dụng có thể nhận đủ byte stream cuối cùng, nhưng phải trả giá:

- Tốn thời gian phục hồi.
- Tiêu thụ thêm bytes truyền.
- Có thể giảm congestion window.
- Tăng tail latency hoặc giảm goodput.
- Có thể block dữ liệu sau nếu cần giữ thứ tự byte stream.

Nếu kết nối hỏng trước khi hoàn thành, TCP không bảo đảm ứng dụng đã nhận đủ dữ liệu. “TCP tin cậy” không có nghĩa vô thời hạn và không có failure.

### 7.8. UDP không tự phát lại nhưng ứng dụng có thể tự thêm cơ chế

UDP datagram thường không có retransmission tin cậy, ordering hay congestion control được định nghĩa giống TCP. Vì vậy một ứng dụng dùng UDP có thể cần:

- Sequence number và deadline.
- Forward Error Correction (FEC) nếu phù hợp.
- Retransmission ở tầng ứng dụng khi còn đủ thời gian.
- Jitter buffer và kỹ thuật concealment.
- Rate adaptation và kiểm soát congestion.

**QUIC dùng UDP làm nền nhưng bổ sung cơ chế tin cậy, điều khiển tắc nghẽn và stream ở tầng giao thức riêng.** Không nên suy rằng “dùng UDP” đồng nghĩa mọi ứng dụng đều gửi dữ liệu không tin cậy.

### 7.9. Packet loss 1% không đồng nghĩa throughput giảm đúng 1%

Nếu mất 1% packet, goodput TCP có thể giảm nhiều hơn 1% do retransmission, congestion response, timeout và RTT, hoặc ít bị ảnh hưởng hơn trong một số điều kiện/thuật toán. Với một ứng dụng UDP thời gian thực, chất lượng cảm nhận có thể giảm đột ngột tùy cụm mất và codec.

Vì vậy không dùng công thức:

~~~text
goodput = bandwidth * (1 - loss_rate)
~~~

làm quy tắc chung cho mọi mạng và giao thức. Nó chỉ là **một mô hình cực kỳ đơn giản** trong những điều kiện giả định cụ thể, không phản ánh kiểm soát tắc nghẽn hay thông tin phản hồi.

## 8. Jitter: sự biến thiên của thời gian đến hoặc độ trễ

**Jitter** thường được nói tới khi những gói không tới với nhịp đều như mong đợi. Đây là vấn đề quan trọng cho cuộc gọi thoại, lớp học trực tuyến, livestream và game thời gian thực.

### 8.1. Ví dụ cùng độ trễ trung bình, trải nghiệm khác

Giả sử bốn gói audio liên tiếp được gửi đều mỗi 20 ms.

Mạng A có độ trễ một chiều:

~~~text
Gói 1: 50 ms
Gói 2: 50 ms
Gói 3: 50 ms
Gói 4: 50 ms
~~~

Mạng B có độ trễ:

~~~text
Gói 1: 20 ms
Gói 2: 80 ms
Gói 3: 30 ms
Gói 4: 70 ms
~~~

Cả hai có cùng trung bình:

\[
\overline{d}=50\text{ ms}.
\]

Nhưng độ trễ của mạng A ổn định hơn; mạng B biến động lớn. Một bộ phát audio phải xử lý việc gói đến sớm/muộn khác nhau. **Độ trễ trung bình không đủ mô tả jitter**.

### 8.2. Jitter không có một định nghĩa số duy nhất

Từ “jitter” có thể được công cụ dùng để chỉ:
- Biến thiên one-way delay giữa các packet liên tiếp.
- Giá trị trung bình của độ lệch tuyệt đối giữa các packet.
- Độ lệch chuẩn của delay.
- Interarrival jitter theo công thức của RTP/RTCP.
- Dao động RTT qua thời gian.

Hai công cụ cùng báo “jitter = 12 ms” có thể dùng **phương pháp đo khác nhau**, nên không nhất thiết so sánh trực tiếp được.

Trong báo cáo kỹ thuật, nên ghi rõ **công thức, hướng đo, kích thước cửa sổ và cách xử lý packet loss/reorder**.

### 8.3. Packet delay variation (PDV)

Nếu \(d_i\) là one-way delay của packet i, một phép đo biến thiên đơn giản giữa hai packet liên tiếp:

\[
PDV_i=d_i-d_{i-1}.
\]

Ví dụ:
- \(d_1=40\) ms.
- \(d_2=55\) ms.
- \(d_3=45\) ms.

Khi đó:

\[
PDV_2=15\text{ ms},\qquad PDV_3=-10\text{ ms}.
\]

Nếu muốn một số không âm tổng hợp, có thể tính trung bình \(|PDV_i|\), nhưng đó là **một cách tổng hợp được chọn**, không phải định nghĩa duy nhất của jitter.

### 8.4. Jitter và đồng hồ đo

Đo one-way delay chuẩn xác thường cần hai đầu có đồng hồ được đồng bộ đủ tốt, biết timestamp gửi/nhận và sai số của thiết bị đo. Nếu đồng hồ A chạy nhanh hơn đồng hồ B, một số delay có thể sai đáng kể.

Một số phương pháp đo variation dựa trên **hiệu thời gian** giúp giảm nhu cầu biết offset đồng hồ tuyệt đối, nhưng drift, timestamping và đường đi vẫn ảnh hưởng kết quả.

RTT variation dễ đo hơn vì dùng đồng hồ của một bên, nhưng **jitter dựa trên RTT không luôn đại diện chính xác cho one-way variation** của audio.

### 8.5. Jitter buffer

Một **jitter buffer** giữ gói một khoảng ngắn trước khi phát theo nhịp:

~~~text
Gói nhận đến không đều:
A ->    B ------> C -> D -----> E

Jitter buffer lưu gói trong một khoảng phù hợp
                |
                v
Phát theo nhịp đều:
A --- B --- C --- D --- E
~~~

Buffer giúp hấp thụ một phần biến thiên arrival time. Đánh đổi:

- Buffer lớn: chịu jitter tốt hơn, nhưng **tăng playout latency**.
- Buffer nhỏ: tương tác nhanh hơn, nhưng gói muộn dễ trở thành **late loss**, gây đứt tiếng/hình.

Một hệ video call tương tác thường không thể chờ vài giây như một video xem lại. Chính sách buffer phải theo loại ứng dụng.

### 8.6. Jitter không tự đồng nghĩa packet loss

Một gói có thể đến chậm nhưng vẫn tới. Nếu tới trước deadline ứng dụng, không nhất thiết mất dữ liệu. Nhưng nếu tới sau khi khung âm thanh đã phát, gói đó **không còn hữu ích** cho thời điểm phát, dù không mất ở tầng IP.

Vì vậy một ứng dụng realtime nên đo cả:
- Network packet loss.
- Late/expired packets.
- Jitter hoặc delay variation.
- Buffer underrun/overrun.
- User-perceived freezes và audio gaps.

### 8.7. Vì sao jitter xảy ra?

Các nguyên nhân:
- Queueing delay thay đổi ở các router.
- Wi-Fi contention/retry và chuyển tốc độ truyền.
- Tải không đều trong link chia sẻ.
- CPU/OS scheduling ở thiết bị gửi/nhận.
- Packet batching/offload.
- Chuyển tuyến hoặc nhiều đường truyền.
- Transcoding/processing delay biến động ở endpoint.

**Không được quy tất cả jitter cho ISP.** Phần biến thiên có thể nằm ở máy học viên, router gia đình, Wi-Fi, ứng dụng hoặc server.

## 9. Hàng đợi: nơi throughput, latency, loss và jitter gặp nhau

### 9.1. Một router là hệ thống phục vụ hàng đợi

Mô hình đơn giản:

~~~text
Packet arrivals  ---> [ BUFFER / QUEUE ] ---> Link transmission
                          capacity Qmax         rate R
                              |
                              v
                        Drop khi quá tải
~~~

Nếu gói đến nhanh hơn tốc độ phục vụ link trong một khoảng thời gian, queue tăng. Khi queue đầy, packet mới hoặc packet cũ có thể bị loại theo chính sách.

### 9.2. Mô hình tốc độ đến và phục vụ

Cho:
- \(\lambda\): tốc độ dữ liệu đến trung bình (bit/s).
- \(\mu\): tốc độ phục vụ trung bình của link (bit/s).

Nếu \(\lambda<\mu\) trong điều kiện thích hợp, hệ **có thể** ổn định, nhưng burst vẫn gây queue. Nếu \(\lambda>\mu\) kéo dài và không có cơ chế backpressure, queue tăng cho tới giới hạn, rồi loss/throttling.

Mô hình:
\[
\Delta Q\approx(\lambda-\mu)\Delta t
\]
trong khoảng mà queue chưa chạm 0 hay Qmax và các giả định tuyến tính được thỏa.

Ví dụ đến 80 Mb/s, phục vụ 50 Mb/s trong 0,2 giây:

\[
\Delta Q\approx(80-50)\times0{,}2=6\text{ Mb}.
\]

Bộ đệm tăng khoảng 6 megabit, tương đương 0,75 MB theo quy ước thập phân, nếu ban đầu và chính sách cho phép.

### 9.3. Bufferbloat

**Bufferbloat** là hiện tượng bộ đệm mạng quá lớn hoặc được quản lý không phù hợp khiến các gói phải **xếp hàng lâu**, làm tăng latency/jitter dưới tải. Đường truyền vẫn có thể đạt throughput gần capacity, nhưng tương tác như gọi thoại hoặc chơi game trở nên chậm.

Ví dụ:
- Khi rảnh, RTT tới một máy chủ là 20 ms.
- Khi có tác vụ upload bão hòa link, RTT tăng lên 300 ms.
- File upload có thể vẫn chạy ở tốc độ gần giới hạn uplink.

Đây là dấu hiệu đáng kiểm tra về **queueing delay dưới tải**, không chứng minh duy nhất một nguyên nhân; cần đo thêm tuyến, Wi-Fi, máy chủ và cơ chế QoS.

### 9.4. Buffer càng lớn có luôn tốt?

Không. Buffer có thể hấp thụ burst và giảm drop ngắn hạn, nhưng quá lớn có thể tăng thời gian chờ rất nhiều. Buffer quá nhỏ có thể gây drop do burst. Thiết kế hàng đợi là đánh đổi giữa **throughput, latency, jitter, loss và fairness**.

Một số giải pháp điều khiển hàng đợi chủ động (AQM) như CoDel hoặc PIE được dùng trong những môi trường thích hợp để hạn chế queue delay; chính sách ECN có thể báo tắc nghẽn mà không phải luôn drop gói theo cơ chế hỗ trợ.

### 9.5. QoS và traffic prioritization

**Quality of Service (QoS)** gồm nhiều cơ chế phân loại, xếp hàng, shaping, policing hoặc ưu tiên lưu lượng. Trong một mạng quản lý được, gói voice/video tương tác có thể được đối xử khác lưu lượng tải file lớn.

Tuy nhiên:
- Một mạng chỉ có thể ưu tiên trong phạm vi thiết bị/chính sách kiểm soát.
- Không thể tự yêu cầu toàn Internet tôn trọng mọi nhãn ưu tiên.
- Ưu tiên không tạo capacity mới.
- Nếu cấu hình sai, ưu tiên cao có thể gây starvation cho lớp khác.

Một chính sách QoS hợp lý cần đo cả hiệu quả và tính công bằng cho những lớp traffic.

### 9.6. Định luật Little và hàng đợi

Trong một hệ ổn định theo các giả định tương ứng:

\[
L=\lambda W.
\]

- L là số công việc/gói trung bình trong hệ đang xét.
- \(\lambda\) là tốc độ hoàn tất/đến tương ứng ở trạng thái ổn định.
- W là thời gian trung bình ở trong hệ.

Nếu có trung bình 100 packet trong queue và tốc độ qua queue ở trạng thái ổn định là 1000 packet/s, thời gian chờ trung bình ước lượng:

\[
W=\frac{L}{\lambda}=\frac{100}{1000}=0{,}1\text{ s}.
\]

Cần thống nhất phạm vi L và W (chỉ queue hay toàn hệ) và dùng cùng định nghĩa. Không thể suy P99 delay từ chỉ một giá trị trung bình L.


## 10. Băng thông–độ trễ: bandwidth-delay product (BDP)

Một link có thể truyền rất nhiều bits mỗi giây nhưng **cần một thời gian đáng kể để nhận phản hồi**. Muốn tận dụng link, bên gửi phải có khả năng duy trì đủ dữ liệu “đang trên đường” (in flight). Khái niệm quan trọng ở đây là **bandwidth-delay product**.

### 10.1. Công thức BDP

Với năng lực đường truyền C (bit/s) và RTT (s):

\[
BDP=C\times RTT.
\]

Kết quả có đơn vị **bit**. BDP là một đại lượng tham khảo cho lượng dữ liệu có thể ở trong mạng khi duy trì tốc độ C trong thời gian RTT.

Ví dụ:
- Path capacity = 100 Mb/s.
- RTT = 80 ms = 0,08 s.

\[
BDP=100\,000\,000\times0{,}08
=8\,000\,000\text{ bit}
=1\,000\,000\text{ B}=1\text{ MB}.
\]

Trong mô hình đơn giản, để duy trì gần 100 Mb/s với một cơ chế truyền dựa trên phản hồi theo RTT, có thể cần khoảng **1 MB dữ liệu in flight**. Đây không phải quy định chính xác về buffer size cho mọi hệ thống.

### 10.2. Thông lượng giới hạn bởi window

Một mô hình gần đúng khi một connection chỉ có tối đa W bytes chưa được xác nhận và mỗi RTT cho phép tái sử dụng window:

\[
Throughput_{\text{window}}
\lesssim \frac{8W}{RTT}.
\]

Nếu W=64.000 byte và RTT=80 ms:

\[
\frac{8\times64\,000}{0{,}08}
=6\,400\,000\text{ bit/s}
=6{,}4\text{ Mb/s}.
\]

Vậy một link nominal 100 Mbps có thể chưa được khai thác bởi một connection có lượng dữ liệu in flight quá nhỏ. Công thức chỉ là **giới hạn theo cửa sổ trong mô hình lý tưởng**, không tính đầy đủ delayed ACK, TCP pacing, congestion, flow control, handshake và nhiều yếu tố khác.

### 10.3. Hai cửa sổ TCP cần phân biệt

TCP có ít nhất hai giới hạn liên quan:

- **Congestion window (cwnd):** giới hạn do thuật toán điều khiển tắc nghẽn ở bên gửi.
- **Receive window (rwnd):** phản ánh khả năng nhận/buffer của bên nhận theo flow control.

Một mô hình khái niệm về giới hạn dữ liệu chưa được ACK:

\[
FlightSize\lesssim\min(cwnd,rwnd)
\]

trong những điều kiện áp dụng, bỏ qua các giới hạn/tham số khác. Một receive buffer lớn không giúp đạt throughput cao nếu cwnd đang rất nhỏ vì loss hoặc startup; ngược lại cwnd lớn không giúp nếu receiver đang công bố window hẹp.

### 10.4. RTT cao làm một connection khó lấp đầy link hơn

So sánh cùng link 100 Mbps:

| RTT | BDP |
| ---: | ---: |
| 5 ms | 0,5 Mb = 62,5 kB |
| 20 ms | 2 Mb = 250 kB |
| 80 ms | 8 Mb = 1 MB |
| 200 ms | 20 Mb = 2,5 MB |

Các giá trị đều dùng tiền tố thập phân và giả định capacity 100 Mb/s. Với RTT cao, để đạt cùng tốc độ, lượng dữ liệu in flight tương ứng lớn hơn.

Đây là lý do **độ trễ và thông lượng có thể tương tác**: không thể chỉ nhìn thông số bandwidth rồi suy tốc độ của một TCP connection dài khoảng cách.

### 10.5. BDP không phải độ lớn của queue nên tạo

Một ngộ nhận nguy hiểm: “BDP=1 MB nên mọi router trên đường phải chứa 1 MB buffer”. BDP mô tả lượng dữ liệu in flight ứng với capacity và RTT, **không yêu cầu tất cả bits ấy xếp hàng trong một router**.

Nếu tạo queue lớn mà không kiểm soát, có thể gây bufferbloat. Việc chọn buffer cho một thiết bị phải xét workload, scheduling, RTT phân bố, điều khiển tắc nghẽn, tốc độ link và chính sách AQM.

### 10.6. BDP thay đổi theo điểm đo

RTT không chỉ là thời gian vật lý: queueing delay có thể làm RTT tăng khi tải lớn. Capacity cũng có thể thay đổi, đặc biệt trên Wi-Fi hoặc mạng di động. Do đó BDP ước tính từ một phép đo RTT lúc rảnh có thể khác dưới tải.

Nếu muốn mô hình hóa sâu, cần phân biệt **base RTT** (khi queue ít) với RTT đang quan sát; không nên tăng lượng in-flight chỉ vì queueing làm RTT tăng, nếu điều đó tiếp tục làm queue đầy hơn.

## 11. TCP: điều khiển tắc nghẽn và ảnh hưởng tới thông lượng

### 11.1. TCP không gửi vô hạn chỉ vì link rất rộng

TCP có cơ chế phát hiện/điều khiển tắc nghẽn và flow control. Bên gửi không nên bơm dữ liệu không giới hạn vào mạng để chiếm mọi buffer.

Một thuật toán TCP có thể điều chỉnh cwnd theo ACK, loss, delay hoặc những tín hiệu phù hợp với thuật toán ấy. Các thuật toán cụ thể như Reno, CUBIC hoặc BBR có **cơ chế và hành vi khác nhau**, nên không được cho rằng mọi TCP luôn phản ứng loss theo đúng một công thức đơn.

### 11.2. Slow start và connection ngắn

Ở đầu một kết nối hoặc sau một số tình huống khôi phục, TCP có thể bắt đầu với lượng dữ liệu in flight giới hạn và tăng dần. Với một file cực nhỏ, kết nối có thể hoàn tất **trước khi đạt tốc độ truyền lâu dài**.

Do đó, nếu đo:
- Tệp 10 kB.
- Tệp 10 MB.
- Tệp 1 GB.

thì tốc độ trung bình có thể rất khác ngay trên cùng đường mạng. Chi phí DNS/TCP/TLS, slow start, caching và thời gian server phản hồi tác động mạnh hơn tới giao dịch nhỏ.

### 11.3. Retransmission và điều khiển tắc nghẽn

Khi một segment bị mất, TCP có thể:
- Nhận biết qua ACK/SACK hoặc cơ chế phát hiện khác.
- Retransmit dữ liệu thiếu.
- Điều chỉnh state congestion control.
- Có thể cần timeout nếu không đủ tín hiệu phục hồi.

Tổng ảnh hưởng gồm **thời gian phục hồi, giảm tốc tạm thời và tăng RTT quan sát** trong một số trường hợp. Packet loss nhỏ nhưng diễn ra thường xuyên có thể làm throughput giảm đáng kể, nhất là với RTT lớn.

### 11.4. Head-of-line blocking ở byte stream

Một ứng dụng TCP nhận byte stream có thứ tự. Nếu một phần dữ liệu chưa đến, ứng dụng thường không thể đọc **các bytes sau như một chuỗi đã bỏ qua lỗ hổng** theo giao diện dòng byte thông thường.

Điều đó có thể làm một tương tác ứng dụng chờ segment thiếu được retransmit, ngay cả khi một số dữ liệu phía sau đã tới mạng.

Cần phân biệt hiện tượng này với **HTTP/2 stream multiplexing**, nơi nhiều stream đi qua một TCP connection và có thể bị ảnh hưởng bởi loss ở transport; HTTP/3 dùng QUIC với cơ chế stream độc lập hơn ở tầng transport để giảm một dạng head-of-line blocking giữa các stream, dù congestion và bandwidth vẫn chia sẻ.

### 11.5. Flow control khác congestion control

**Flow control** bảo vệ phía nhận khỏi việc sender gửi nhanh hơn khả năng nhận/buffer của receiver. **Congestion control** bảo vệ đường mạng khỏi lượng dữ liệu in flight gây tắc nghẽn quá mức theo thuật toán.

Nếu server đọc socket chậm, receiver window có thể trở thành giới hạn. Nếu router nghẽn, congestion controller có thể giảm tốc. **Hai nguyên nhân đều làm throughput thấp** nhưng hướng sửa rất khác nhau.

### 11.6. Nhiều flow cạnh tranh và fairness

Một đường truyền bottleneck 100 Mbps được ba kết nối chia sẻ không có bảo đảm mỗi flow nhận chính xác 33,33 Mbps. Kết quả phụ thuộc:
- Thuật toán congestion control.
- RTT của từng flow.
- ACK/loss và thời điểm bắt đầu.
- Scheduler/queue ở bottleneck.
- QoS và rate limit.
- Số flow/connection song song của mỗi ứng dụng.

Do vậy nhiều kết nối song song trong một phép speed test có thể đạt aggregate tốt nhưng làm **các flow ứng dụng khác** có độ trễ hoặc throughput kém hơn nếu thiếu cơ chế quản lý hàng đợi.

### 11.7. Tối ưu TCP không chỉ là chỉnh buffer

Nếu một ứng dụng thấy throughput thấp:
1. Kiểm tra link capacity và bottleneck.
2. Kiểm tra RTT/base RTT và RTT dưới tải.
3. Kiểm tra congestion/loss/retransmission.
4. Kiểm tra sender/receiver window, CPU và socket buffers.
5. Kiểm tra ứng dụng có tạo đủ dữ liệu để gửi không.
6. Kiểm tra TLS/HTTP/server behavior và dữ liệu có được nén/cached không.
7. Đo theo một workload đại diện trước và sau thay đổi.

Điều chỉnh buffer có thể hữu ích trong một số tình huống nhưng không tự khắc phục Wi-Fi nhiễu, server chậm hoặc một policy rate limit.

## 12. Những ứng dụng nào nhạy với đại lượng nào?

### 12.1. Tải tệp lớn

**Mục tiêu thường gặp:** hoàn thành tải nhanh. Quan tâm:
- Goodput end-to-end.
- Băng thông khả dụng của bottleneck.
- RTT và window nếu có giới hạn.
- Packet loss/retransmission.
- Hiệu năng ổ đĩa, CPU, compression và server.

Jitter riêng lẻ thường ít quan trọng hơn với tải file so với cuộc gọi thoại, vì ứng dụng có thể buffer và chờ truyền đủ dữ liệu.

### 12.2. Gọi thoại và học trực tuyến realtime

**Mục tiêu:** lời nói/hình ảnh đến đủ nhanh và đều để tương tác.

Quan tâm:
- One-way latency và tổng end-to-end latency.
- Jitter và kích thước playout buffer.
- Packet loss, đặc biệt burst loss.
- Uplink/downlink capacity tối thiểu theo bitrate.
- CPU codec, âm thanh, camera và scheduling.
- Hệ thống có thích ứng bitrate/framerate hay không.

Một gói audio đến quá muộn có thể không còn hữu ích cho khung phát hiện tại; retry không phải lúc nào hợp lý. Vì vậy một đường truyền 1 Gbps nhưng jitter/loss xấu có thể cho trải nghiệm **thấp hơn đường truyền 50 Mbps ổn định** nếu cả hai đều đủ bitrate cho cuộc gọi.

### 12.3. Game tương tác

Các trò chơi thời gian thực có thể nhạy với:
- RTT hoặc one-way latency trong vòng tương tác.
- Biến thiên delay và mất gói cập nhật trạng thái.
- Tính đều đặn của frame và tick ở client/server.
- Độ trễ thiết bị đầu vào và màn hình.

Một tốc độ tải xuống rất cao không tự giảm “ping” do khoảng cách vật lý; cũng không chữa lag nếu GPU hoặc server tick bị nghẽn.

### 12.4. API và dịch vụ cơ sở dữ liệu

Request nhỏ thường nhạy với:
- Số round-trip của giao thức.
- RTT và DNS/TLS handshake.
- Thời gian xử lý backend/DB.
- Queueing ở load balancer/worker pool.
- Retry/timeout và tail latency.

Một API trả 2 kB không cần link gigabit để truyền payload trong điều kiện bình thường; nhưng nếu mỗi request cần nhiều round-trip và RTT cao, thời gian phản hồi vẫn đáng kể.

### 12.5. Video theo yêu cầu (VOD)

Video xem lại có thể:
- Buffer trước một đoạn.
- Dùng adaptive bitrate streaming (ABR).
- Giảm chất lượng khi throughput khả dụng giảm.
- Chịu được biến thiên ngắn hạn tốt hơn realtime call nếu buffer đủ.

Tuy nhiên throughput thấp kéo dài hoặc mất kết nối vẫn làm **buffer cạn và phát đứng**. Video 1080p không có một bitrate bắt buộc duy nhất; codec, chất lượng, frame rate và nội dung ảnh hưởng lớn.

### 12.6. IoT và telemetry

Sensor gửi gói nhỏ định kỳ có thể quan tâm:
- Packet delivery success.
- Pin, năng lượng trên mỗi lần truyền.
- Deadline nhận thông tin.
- Giới hạn mạng/đường truyền vô tuyến.
- Khả năng retry và duplicate handling.
- Thứ tự và tính mới của dữ liệu.

Tốc độ Mbps cao không nhất thiết là tiêu chí quan trọng nhất. Một thiết bị báo nhiệt độ mỗi phút thường cần **độ tin cậy và quản lý pin** hơn là throughput nhiều Gbps.

### 12.7. Bảng lựa chọn trọng tâm

| Workload | Bandwidth/goodput | Latency | Loss | Jitter |
| --- | --- | --- | --- | --- |
| Tải file lớn | Rất quan trọng | Có ảnh hưởng tới startup/window | Có thể làm giảm tốc | Thường ít nhạy trực tiếp |
| Web/API tương tác nhỏ | Đủ là được, trừ khi payload lớn | Rất quan trọng | Gây retry/tail latency | Có thể ảnh hưởng trải nghiệm |
| Voice/video call | Cần đủ bitrate ổn định | Rất quan trọng | Rất quan trọng | Rất quan trọng |
| Video xem lại có buffer | Quan trọng để tránh rebuffer | Quan trọng lúc khởi động | Có thể làm throughput thấp | Buffer có thể hấp thụ |
| Game realtime | Thường bitrate không quá cao | Rất quan trọng | Quan trọng | Quan trọng |
| Sao lưu dữ liệu | Rất quan trọng | Có thể ảnh hưởng độ khai thác | Ảnh hưởng retry/goodput | Thường ít nhạy trực tiếp |
| Sensor sự kiện | Tùy payload | Quan trọng nếu có deadline | Quan trọng theo loại cảnh báo | Tùy mục tiêu thời gian |

Các đánh giá trong bảng mang tính **định hướng**, không phải SLA hoặc ngưỡng kỹ thuật chung cho mọi ứng dụng.

## 13. Chất lượng cảm nhận và các chỉ số end-to-end

### 13.1. QoS và QoE khác nhau

**QoS (Quality of Service)** thường nói về các thuộc tính/biện pháp dịch vụ mạng như loss, latency, jitter, throughput, ưu tiên hoặc cam kết tài nguyên.

**QoE (Quality of Experience)** nói về chất lượng người dùng cảm nhận, ví dụ:
- Video học có mượt không?
- Có nghe rõ giáo viên không?
- Bấm “Nộp bài” có phản hồi ngay không?
- Video có thường phải đổi độ phân giải không?
- Người dùng có bị rớt khỏi buổi học không?

Một thay đổi QoS không nhất thiết chuyển thành thay đổi QoE tỷ lệ tuyến tính. Codec, ứng dụng, thiết bị, kỳ vọng người dùng và nội dung đều có vai trò.

### 13.2. End-to-end latency của một cuộc gọi

Từ lúc một người nói đến khi người khác nghe được có thể gồm:

~~~text
Microphone capture
      |
      v
Audio encode / packetize
      |
      v
Network uplink + routing
      |
      v
Network downlink
      |
      v
Jitter buffer / decode
      |
      v
Speaker playout
~~~

Không thể chỉ lấy ping RTT rồi coi là toàn bộ end-to-end audio latency. Cần đo hoặc ước lượng từng tầng theo mục đích.

### 13.3. Một số triệu chứng và chỉ số cần xem

| Người dùng báo | Chỉ số cần xem trước | Các yếu tố ngoài mạng |
| --- | --- | --- |
| “Tải bài học chậm” | Goodput, RTT, retransmission, bottleneck | Server read tốc độ thấp, file nén/giải nén |
| “Video call giật” | Jitter, late loss, packet loss, bitrate | CPU codec, camera, browser |
| “Bấm nút lâu mới phản hồi” | RTT, request waterfall, P95/P99 | DB query, queue xử lý backend |
| “Gửi bài nộp hay lỗi” | Uplink, timeout, loss, HTTP status | Giới hạn kích thước, lỗi ghi DB |
| “Mạng nhanh nhưng ping cao khi tải file” | RTT idle và loaded, queue depth | Router QoS, Wi-Fi contention |
| “Một số người học bị kém” | Per-region/per-ISP/per-device metrics | Device, phiên bản trình duyệt |
| “Tải lúc nhanh lúc chậm” | Throughput per interval, loss bursts | Thay đổi CPU, CDN cache, server load |

**Không quy chụp từ một biểu hiện đến một nguyên nhân.** Phép đo tốt cần đủ thông tin để loại trừ các giả thuyết cạnh tranh.

## 14. Đo độ trễ và mất gói: ping, traceroute và giới hạn phép đo

Một phép đo mạng chỉ đáng tin khi ta biết **đích, giao thức, phương pháp, thời điểm và mức tải**. Các công cụ thường được sử dụng là ping, traceroute/tracert và những phương án đo ứng dụng.

### 14.1. Ping thường đo RTT bằng ICMP Echo

Một công cụ ping thông dụng gửi **ICMP Echo Request** tới đích và chờ **Echo Reply**. Nó có thể báo các thời gian RTT và tỷ lệ không nhận được reply trong khoảng timeout.

Ví dụ trace minh họa, không phải kết quả chạy thật:

~~~text
Reply 1: time=18 ms
Reply 2: time=22 ms
Reply 3: time=20 ms
Reply 4: timeout
Reply 5: time=40 ms
~~~

Nếu gửi 5 probe và có 4 reply hợp lệ trước thời hạn, phép đo báo **1/5 = 20% probe không nhận reply**, nhưng không nên ngay lập tức kết luận **mọi lưu lượng TCP đến máy chủ bị mất 20%**.

Nguyên nhân có thể:
- ICMP bị rate-limit hoặc lọc.
- Host không ưu tiên trả Echo.
- Trạng thái mạng thay đổi trong cửa sổ đo rất ngắn.
- Probe timeout nhưng gói/phản hồi vẫn xuất hiện muộn.
- Một số probe mất thật sự trên đường đi.

Năm mẫu là quá ít để ước lượng ổn định tỷ lệ mất gói thấp.

### 14.2. Ping RTT không phải độ trễ truy cập trang web

Ping có thể cho kết quả 15 ms nhưng trang web cần 1 giây vì:
- DNS cache chưa có hoặc phải tra cứu.
- TCP/TLS handshake.
- Server chậm chạy logic/DB.
- Browser tải nhiều tài nguyên phụ thuộc.
- Response payload lớn.
- Proxy, CDN, VPN hoặc định tuyến tới một host khác.

Muốn biết latency của **một endpoint cụ thể**, cần đo chính request/response theo giao thức ứng dụng và tách những thành phần.

### 14.3. Traceroute/tracert và hop

Traceroute dùng các kỹ thuật thay đổi TTL/hop limit hoặc probe tương tự để tìm hiểu các hop trên đường tới đích. Kết quả có thể chứa thời gian phản hồi của các router hoặc điểm trung gian.

**Không đọc mỗi dòng traceroute như latency cộng dồn đơn giản**:
- Router có thể rate-limit phản hồi control-plane.
- Đường đi và về của response có thể khác.
- Một số hop không phản hồi nhưng vẫn forward data bình thường.
- Load balancing làm các probe tới các đường khác nhau.
- RTT tới một hop không bằng propagation delay của một link duy nhất.

Một hop báo 200 ms rồi các hop sau 20 ms **không tự chứng minh** có bottleneck gây 200 ms ở hop đó; có thể router ưu tiên thấp cho phản hồi ICMP.

### 14.4. Loss trên từng hop cũng cần diễn giải cẩn thận

Nếu một hop không trả lời phần lớn probe nhưng các hop sau và đích đều nhận đủ, có thể chỉ **ICMP control-plane bị giới hạn**, không có mất gói forwarding tương ứng.

Để xác định nơi mất gói ảnh hưởng lưu lượng thật, cần nhìn **loss ở đích**, nhiều phép đo và giao thức sát ứng dụng. Không quy trách nhiệm cho một router chỉ vì một cột traceroute có nhiều dấu sao.

### 14.5. RTT theo phân phối

Giả sử có các RTT: 10, 10, 11, 12, 12, 13, 14, 15, 70, 90 ms.

- Độ trễ **trung bình** có thể bị tăng bởi hai lần rất chậm.
- Median thấp phản ánh nhóm bình thường.
- Tail/percentile cao giúp thấy đột biến.

Khi đo độ trễ phục vụ API hoặc video call, hãy ghi **số mẫu và phân phối**, không chỉ một ping nhỏ nhất hoặc trung bình.

### 14.6. Phép đo one-way delay

Để đo một chiều từ A sang B, cần timestamp gửi ở A và timestamp nhận ở B cùng một cơ sở thời gian đủ tin cậy hoặc hiệu chỉnh sai số. Đồng hồ NTP/PTP và cơ chế timestamping có thể được dùng tùy yêu cầu, nhưng mỗi cơ chế có giới hạn sai số.

Nếu hai đồng hồ lệch 10 ms, một phép đo one-way delay thực 15 ms có thể bị báo 5 hoặc 25 ms tùy hướng lệch. Cần công bố **độ bất định phép đo**, không chỉ số kết quả.

### 14.7. Chọn cỡ mẫu và khoảng đo

Một phép đo ngắn với 10 packet không thể khẳng định mạng có loss rất thấp trong mọi giờ. Nên xét:
- Đủ số probe theo mức tỷ lệ muốn phát hiện.
- Nhiều khoảng giờ và tải.
- Gói nhỏ/lớn khác nhau nếu liên quan.
- Phép đo có vô tình tự gây congestion không.
- Chính sách rate limiting của hệ được đo.
- Quyền cho phép đo và tránh flood tài nguyên.

**Đo mạng nên có trách nhiệm:** không bắn lưu lượng mạnh vào hệ thống không thuộc quyền quản lý, và không thu thập metadata người dùng trái phép.

## 15. Đo throughput/goodput: iperf3, speed test và ứng dụng thật

### 15.1. Một công cụ đo không trả lời mọi câu hỏi

Các phương án thường gặp:
- **iperf3:** Đo lưu lượng TCP hoặc UDP giữa hai endpoint được kiểm soát, với chế độ/đối số phù hợp.
- **Speed test qua web/app:** Đo throughput tới máy chủ của dịch vụ đo, thường có nhiều kết nối và phương pháp riêng.
- **Tải file lớn:** Đo goodput ứng dụng từ một server cụ thể.
- **Metrics trên router/OS:** Đo bytes qua interface, không nhất thiết chỉ một ứng dụng.
- **Tracing/profiling:** Đo I/O, retransmission, RTT và thời gian ở các tầng.

Mỗi phép đo có ưu điểm và hạn chế. Một server speed test nằm gần ISP có thể cho thông lượng cao nhưng API đặt ở châu lục khác vẫn có RTT cao.

### 15.2. Ví dụ lệnh đo với iperf3 trong môi trường được phép

Một cặp máy do người thử nghiệm kiểm soát có thể dùng:

~~~bash
# Trên máy làm server, được phép lắng nghe cổng thử nghiệm:
iperf3 -s

# Trên máy client, địa chỉ minh họa 192.0.2.10:
iperf3 -c 192.0.2.10 -t 10

# Đo hướng ngược theo hỗ trợ của phiên bản:
iperf3 -c 192.0.2.10 -R -t 10
~~~

Địa chỉ **192.0.2.10** thuộc dải địa chỉ dành cho tài liệu minh họa, không phải endpoint công khai sẽ hoạt động. Đây là lệnh học tập, **không phải kết quả đã chạy**.

Cần lưu ý:
- Có quyền với cả hai máy và mạng.
- Server ở vị trí nào, giới hạn CPU/NIC ra sao.
- Đang đo download hay upload từ góc nhìn nào.
- Có bao nhiêu parallel streams.
- Dữ liệu là TCP hay UDP và report hiển thị loại rate nào.
- Gói test có ảnh hưởng các ứng dụng khác không.

### 15.3. UDP test cần hiểu offered load và received rate

Với một phép thử UDP có tốc độ phát mục tiêu R, cần phân biệt:
- **Offered load/sender bitrate:** tốc độ máy gửi cố phát.
- **Received bitrate:** tốc độ máy nhận báo thực nhận.
- **Loss count/rate:** gói không tới theo cơ chế đo.
- **Jitter:** theo công thức công cụ áp dụng.

Nếu sender đặt 100 Mbps nhưng receiver nhận 70 Mbps, **không thể chỉ từ hai con số** xác định 30 Mbps còn lại hoàn toàn do packet loss: có thể khác cỡ mẫu, shaping, ứng dụng gửi không đủ, giới hạn CPU hoặc cách đếm bytes.

### 15.4. Đo một file bằng Python theo thời gian đơn điệu

Một đoạn code có thể tính tốc độ đọc **file cục bộ**, không phải tốc độ mạng:

~~~python
import time


def measure_file_read(path: str) -> float:
    start = time.monotonic()
    size = 0

    with open(path, "rb") as file:
        while True:
            chunk = file.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)

    elapsed = time.monotonic() - start
    if elapsed <= 0:
        raise RuntimeError("Khoảng đo không hợp lệ")

    return (size * 8) / elapsed
~~~

Hàm trả bit/s cho **tốc độ đọc từ file vào ứng dụng**, có thể chịu ảnh hưởng page cache và ổ đĩa. Không được gọi giá trị trả là **Internet throughput**.

Muốn đo network goodput, phải đếm bytes payload ứng dụng **nhận qua socket/HTTP** trong khoảng thời gian xác định. Mỗi tầng có thể đếm khác nhau.

### 15.5. Đo download từ URL có nhiều nguồn biến thiên

Một phép tải file từ Internet chịu:
- DNS, connection establishment và TLS.
- CDN cache hit/miss.
- Server-side rate limit.
- Redirect, compression và HTTP cache.
- Concurrency và congestion.
- Chất lượng local Wi-Fi.
- Client CPU/đĩa.

Nếu mục tiêu là **steady-state transfer rate**, có thể đo riêng thời gian truyền payload sau setup hoặc dùng file đủ lớn. Nếu mục tiêu là **user experience**, phải tính cả thời gian setup và phản hồi đầu tiên. Hai câu hỏi cần phép đo khác nhau.

### 15.6. Warm-up và caching

Lần tải đầu có thể chậm vì cache chưa được làm ấm. Lần sau có thể nhanh hơn dù mạng không đổi. Nếu browser dùng cache cục bộ, một resource có thể không được tải lại từ mạng.

Khi benchmark:
1. Nêu cache được bật/tắt.
2. Nêu thời điểm bắt đầu và kết thúc đo.
3. Nêu số vòng và cách lấy thống kê.
4. Nêu máy chủ đích và điều kiện tải.
5. Đối chiếu CPU/đĩa client và server.

### 15.7. Throughput đơn hướng và tổng hai hướng

Một link full-duplex có thể hỗ trợ gửi và nhận đồng thời theo năng lực mỗi hướng. “Tổng throughput hai chiều” có thể cộng cả upload lẫn download; nếu không nói rõ, dễ so sánh nhầm với capacity một chiều.

Ví dụ full-duplex 1 Gbps mỗi hướng không nghĩa một file truyền **một chiều** đạt 2 Gbps chỉ nhờ cộng hai hướng.

## 16. Đo jitter và phát hiện burst loss trong ứng dụng

### 16.1. Gắn sequence và timestamp ở tầng ứng dụng

Một nguồn dữ liệu realtime có thể gắn:

~~~text
packet:
  sequence_id
  sent_timestamp
  payload
~~~

Ở phía nhận, ghi arrival timestamp tương ứng. Từ đó có thể tính:
- Bao nhiêu sequence nhận đủ.
- Gói trùng hoặc đảo thứ tự.
- Khoảng đến giữa các packet.
- Trễ một chiều nếu đồng hồ phù hợp.
- Biến thiên delay.
- Tỷ lệ gói đến trước/sau deadline.

**Cẩn trọng:** Không được coi sent_timestamp lấy từ đồng hồ của hai máy khác nhau là cùng mốc nếu chưa đồng bộ.

### 16.2. Mã Python tính một phép đo variation đơn giản

~~~python
def mean_abs_delay_variation(delays_ms: list[float]) -> float:
    if len(delays_ms) < 2:
        raise ValueError("Cần ít nhất hai quan sát")

    variations = [
        abs(cur - prev)
        for prev, cur in zip(delays_ms, delays_ms[1:])
    ]
    return sum(variations) / len(variations)


a = [50.0, 50.0, 50.0, 50.0]
b = [20.0, 80.0, 30.0, 70.0]

assert mean_abs_delay_variation(a) == 0.0
assert mean_abs_delay_variation(b) == 50.0
~~~

Đây là **một metric tự định nghĩa**, lấy trung bình độ lệch tuyệt đối giữa các delay liên tiếp. Nó **không phải** giá trị jitter RFC của RTP/RTCP hay chỉ số báo trong mọi công cụ.

Với mạng B, các độ lệch lần lượt là 60, 50, 40 ms; trung bình đúng 50 ms.

### 16.3. Mất gói liên tiếp và phân bố burst length

Giả sử các gói có sequence 1..15, phía nhận thấy:

~~~text
Received: 1, 2, 3, 7, 8, 9, 11, 12, 13, 14, 15
Missing:  4, 5, 6, 10
~~~

Nếu hết deadline và các gói thiếu không tới:
- Tổng số packet thiếu = 4.
- Loss rate = 4/15 ≈ 26,67%.
- Có **một burst 3 gói** (4,5,6), một burst 1 gói (10).
- Burst length tối đa = 3.

Một loss rate đơn lẻ không nói được có 4 gói rải rác hay 3 gói liền nhau.

### 16.4. Không đếm mất quá sớm

Nếu gói số 12 tới trước gói 11, không được ngay khi thấy số 12 đã kết luận 11 mất vĩnh viễn. Có thể dùng reorder window, watermark hoặc deadline rồi mới chốt thống kê. Với realtime, late packet có thể không hữu ích; nên báo **late loss** riêng.

### 16.5. Cân bằng chất lượng đo và overhead

Thêm timestamp/sequence tăng header, CPU và I/O ghi log. Với luồng video khối lượng cao, ghi log mọi packet vào đĩa có thể tạo bottleneck và làm thay đổi chính hệ đang đo.

Có thể:
- Lấy mẫu phù hợp.
- Tổng hợp metric theo cửa sổ.
- Giữ histogram thay vì log đầy đủ.
- Chỉ bật packet tracing khi điều tra có kiểm soát.
- Tránh ghi nội dung riêng tư của media.

### 16.6. Phân phối có thể quan trọng hơn một giá trị jitter

Một luồng có jitter trung bình 5 ms nhưng đôi khi tăng 200 ms có thể gây giật. Nên quan sát:
- Percentile của one-way delay/PDV.
- Maximum burst of delay.
- Buffer underrun và late loss.
- Những đợt tăng RTT dưới tải.
- Mối tương quan với việc chuyển Wi-Fi, CPU spike hoặc thay CDN.

**Jitter chỉ hữu ích khi được nối với deadline phát và trạng thái buffer của ứng dụng.**


## 17. Tình huống xuyên suốt: lớp học trực tuyến và bài nộp

Xét một nền tảng có ba hoạt động:
1. Học viên xem video bài giảng theo yêu cầu.
2. Học viên tham gia lớp học trực tuyến có âm thanh và camera.
3. Học viên nộp bài lập trình; hệ thống nhận file và phản hồi trạng thái.

Ba hoạt động dùng chung Internet nhưng có **mục tiêu hiệu năng rất khác nhau**.

### 17.1. Video xem lại

Giả sử một luồng video nén trung bình 4 Mb/s ở mức chất lượng đã chọn. Nếu kết nối đạt goodput ổn định 12 Mb/s khi tải segment video và ứng dụng có đủ thời gian buffer, tốc độ tải nhanh hơn bitrate trung bình.

Trong mô hình rất đơn giản, mỗi giây thực tế tải được lượng bytes tương đương khoảng:

\[
\frac{12}{4}=3\text{ giây nội dung video}.
\]

Điều này giúp xây buffer cho playback. Tuy nhiên bitrate video có thể thay đổi theo nội dung, throughput có thể dao động và player còn thực hiện HTTP request, giải mã và điều khiển buffer.

Nếu goodput giảm xuống 2 Mb/s kéo dài trong khi video tiêu thụ 4 Mb/s, buffer sẽ cạn trừ khi player **giảm bitrate, dừng phát để chờ hoặc dùng dữ liệu đã buffer**.

### 17.2. Video call

Cùng một kết nối có thể đạt 12 Mb/s tải xuống, đủ bitrate cho một cuộc gọi, nhưng cuộc gọi vẫn kém vì:
- Uplink chỉ còn 0,5 Mb/s.
- RTT tải cao và có nhiều đợt tăng bất thường.
- Packet loss xảy ra thành burst.
- Jitter buffer thường xuyên phải chờ gói muộn.
- CPU máy yếu, codec không kịp encode.
- WebRTC/network adaptation giảm chất lượng theo tín hiệu.

**Thông lượng download đo một lần không đại diện cho toàn bộ chất lượng cuộc gọi hai chiều.**

### 17.3. Nộp bài lập trình

Một bài nộp 5 MB gửi qua đường uplink goodput 10 Mb/s có thời gian truyền payload lý tưởng:

\[
5\text{ MB}\times8=40\text{ Mb}.
\]

\[
t_{\text{payload}}\approx\frac{40}{10}=4\text{ s}.
\]

Thời gian người dùng chờ thực tế còn có:
- DNS/TCP/TLS nếu kết nối mới.
- Authorization/session check.
- Server kiểm tra file.
- Ghi object storage.
- DB transaction ghi metadata.
- Phản hồi HTTP.
- Khả năng retry nếu upload thất bại.

Nếu API báo thành công ngay khi mới nhận request nhưng chưa lưu bền được file, vấn đề thuộc **hợp đồng ứng dụng** chứ không chỉ thông lượng mạng.

### 17.4. Tải file lớn có thể làm video call giật

Khi cùng một gia đình vừa upload file 5 GB vừa học trực tuyến, upload có thể làm **đầy queue ở router/ISP**. Dù voice chỉ dùng bitrate nhỏ, gói voice bị kẹt phía sau các gói upload và có delay/jitter cao.

Một số biện pháp có thể cân nhắc:
- Traffic shaping hợp lý dưới capacity thực.
- AQM phù hợp để giới hạn queueing delay.
- Ưu tiên một số traffic realtime trong phạm vi được quản lý.
- Giới hạn số tác vụ upload đồng thời.
- Đo RTT khi idle và khi upload để kiểm chứng.

**Không có một ngưỡng shaping phổ quát** cho mọi đường truyền; phải xét băng thông upload khả dụng, mạng chia sẻ và chính sách của thiết bị.

### 17.5. CDN có thể thay đổi độ trễ và goodput

Nếu nội dung video được đặt tại một CDN edge gần học viên, đường đến nội dung có thể ngắn hơn, RTT thấp hơn hoặc link tốt hơn so với truy cập trực tiếp máy chủ gốc.

Tuy nhiên:
- Cache miss có thể làm CDN phải lấy từ origin.
- Các ISP có peering khác nhau.
- HTTP redirect và DNS định tuyến tới edge khác.
- Một CDN edge gần địa lý chưa chắc gần **theo topology mạng**.

Đánh giá CDN cần đo theo **vùng địa lý, ISP, trạng thái cache và loại tài nguyên**, không chỉ vị trí thành phố.

### 17.6. Đo đúng hành trình người học

Có thể chia các metric:

| Hoạt động | Metric mạng | Metric ứng dụng |
| --- | --- | --- |
| Mở trang khóa học | RTT, DNS/TLS, transfer rate | Time to first byte, tải tài nguyên, render |
| Xem video | Goodput, loss, RTT | Startup delay, rebuffer ratio, bitrate, playback errors |
| Họp trực tuyến | One-way/RTT, jitter, late loss | Audio gaps, video freezes, encode/decode delay |
| Nộp bài | Uplink goodput, retransmission, timeout | Upload success rate, server validation, persist confirmation |
| Chạy code từ xa | RTT/tail latency, loss, API response | Queue time, compile time, execution time |
| Xem điểm | Request waterfall, RTT | DB query time, cache freshness, authorization |

Khi vận hành, cần nối metric network với **request ID/session ID** hoặc các nhãn có kiểm soát để tìm tương quan, đồng thời hạn chế thu thập dữ liệu cá nhân không cần thiết.

## 18. Tình huống API: RTT nhỏ nhưng response vẫn chậm

### 18.1. Đường đi của một request API

~~~text
Client application
      |
      | DNS / TCP / TLS nếu cần
      v
Network (request direction)
      |
      v
Load balancer
      |
      v
Application worker / queue
      |
      v
Database query
      |
      v
Application serialization
      |
      v
Network (response direction)
      |
      v
Client rendering / interpretation
~~~

Nếu request chậm 2 giây, chỉ nhìn ping 30 ms không tìm được nguyên nhân. Một phần lớn thời gian có thể nằm ở **DB query hoặc hàng đợi worker**.

### 18.2. Phân tách thời gian bằng tracing

Giả sử thống kê một giao dịch:

| Thành phần | Thời gian giả định |
| --- | ---: |
| DNS và thiết lập kết nối | 40 ms |
| Mạng chiều đi | 15 ms |
| Chờ worker | 250 ms |
| Truy vấn DB | 900 ms |
| Logic/serialization | 70 ms |
| Mạng chiều về | 25 ms |
| Hiển thị client | 100 ms |

Tổng:

\[
40+15+250+900+70+25+100=1400\text{ ms}.
\]

Nếu chỉ tối ưu một đoạn mạng chiều đi 15 ms xuống 10 ms, cải thiện tổng rất nhỏ. Đo traces cho thấy **900 ms DB** và **250 ms queue** đáng điều tra trước, nếu an toàn và phù hợp chi phí.

### 18.3. Retry có thể gây thác tải

Khi server chậm, client có thể timeout và retry. Nếu mọi client retry ngay lập tức, số yêu cầu thực tế tới server tăng, queue dài hơn, latency lớn hơn và lại gây retry.

~~~text
Server chậm
   |
   v
Client timeout và retry
   |
   v
Tải tăng
   |
   v
Queue tăng, server chậm hơn
   |
   +----> Vòng phản hồi xấu
~~~

Giải pháp có thể gồm:
- Deadline tổng phù hợp.
- Exponential backoff và jitter khi retry.
- Giới hạn số lần, retry budget.
- Circuit breaker và bulkhead.
- Request idempotency cho thao tác có tác dụng phụ.
- Giám sát error rate, queue depth và saturation.

**Jitter trong retry backoff** là việc ngẫu nhiên hóa thời gian retry để tránh đồng bộ tải; khác với **network jitter** là biến thiên delay/arrival của packet. Cùng từ “jitter” nhưng ngữ cảnh khác nhau.

### 18.4. Connection pooling và quá nhiều handshake

Một ứng dụng mở mới TCP/TLS cho mọi API request có thể trả thêm chi phí kết nối, nhất là RTT cao. Connection reuse, HTTP keep-alive và multiplexing có thể giảm phần overhead này theo giao thức phù hợp.

Nhưng connection pool cũng có giới hạn:
- Pool quá nhỏ tạo queue chờ connection.
- Pool quá lớn có thể quá tải server.
- Kết nối idle phải được quản lý và health-check phù hợp.
- Một số kết nối không được reuse sau lỗi hoặc thay đổi giao thức.

Không mặc định “càng nhiều connection càng nhanh”.

### 18.5. Time to first byte khác thời gian tải toàn bộ

**TTFB (time to first byte)** có thể phản ánh thời gian đến byte phản hồi đầu tiên, thường gồm nhiều thành phần từ network đến server processing tùy cách đo.

**Total download time** còn bao gồm thời gian nhận toàn bộ response. Một API gửi header nhanh nhưng body rất lớn có thể TTFB tốt nhưng tổng thời gian dài. Ngược lại một response nhỏ chậm do DB có thể TTFB cao dù bandwidth thừa.

### 18.6. Tách network latency và queueing của server

Hàng đợi không chỉ có ở router. Server có thể có:
- Queue request trước worker.
- Queue chờ DB connection.
- Queue I/O.
- Hàng đợi tác vụ nền.
- Lock contention ở chương trình.

Tất cả đều làm response time tăng nhưng không nên được báo nhầm thành **packet network latency**. Thuật ngữ queueing delay cần nêu rõ queue nằm ở tầng nào.

## 19. Các đánh đổi khi cải thiện hiệu năng mạng

### 19.1. Tăng capacity vs giảm queue delay

Nếu link bottleneck bị bão hòa liên tục, tăng capacity có thể giúp giảm load ratio và queue trong điều kiện phù hợp. Nhưng khi traffic tăng theo capacity, queueing delay có thể trở lại.

Một cơ chế AQM hoặc shaping phù hợp có thể làm latency dưới tải tốt hơn **ngay cả khi throughput gần capacity không tăng**. Vì vậy mục tiêu là **hiệu năng theo workload**, không phải chỉ đạt Mbps lớn nhất.

### 19.2. Giảm RTT và thêm cache

- Đưa tài nguyên đến CDN/edge gần hơn có thể giảm RTT và tải origin.
- Cache dữ liệu ứng dụng có thể giảm số round-trip và thời gian server.
- Prefetch có thể giảm chờ với những nội dung dự đoán đúng.

Nhưng cache tạo vấn đề **freshness/invalidation** và có thể tiêu tốn băng thông cho nội dung không được dùng. Không được cache dữ liệu nhạy cảm sai quyền.

### 19.3. Gộp request vs giảm độ trễ phản hồi đầu tiên

Gộp nhiều request nhỏ thành một batch có thể giảm overhead và RTT. Tuy nhiên chờ đủ batch làm tăng latency cho request đầu tiên, và một batch thất bại có thể ảnh hưởng nhiều item.

Khi user bấm nút chờ phản hồi tức thì, một pipeline streaming hoặc gửi từng phần có thể tốt hơn batch lớn, dù số packet nhiều hơn. Quyết định dựa trên **deadline và lưu lượng thực tế**.

### 19.4. Thêm retransmission vs deadline realtime

Retransmission cải thiện cơ hội nhận đủ dữ liệu, nhưng cần thời gian. Với tải file, retry rất hữu ích. Với gói âm thanh đến sau khung phát, retry có thể không còn giúp ích.

Các hệ realtime có thể chọn:
- Retransmission khi còn đủ thời gian.
- Forward Error Correction.
- Packet loss concealment.
- Adaptive jitter buffer.
- Bitrate/frame rate adaptation.

Tất cả có chi phí bandwidth, CPU hoặc latency. **Không có chiến lược tối ưu duy nhất**.

### 19.5. Buffer nhiều vs tương tác nhanh

Buffer lớn giúp hấp thụ jitter nhưng tăng latency hoặc RAM. Buffer nhỏ giảm thời gian chờ nhưng nhạy loss/jitter. Một thuật toán adaptive buffer có thể thay đổi mức buffer dựa trên thống kê arrival và deadline phát.

Nhưng bộ thích ứng cũng có thể dao động nếu đo sai hoặc thay đổi quá nhanh. Cần kiểm thử dưới tải, Wi-Fi không ổn định và loss bursts.

### 19.6. TCP vs UDP vs QUIC

Không thể nói “UDP nhanh hơn TCP” theo nghĩa luôn đúng. UDP ít tính năng transport ở giao diện cơ bản, nhưng một ứng dụng dùng UDP có thể tự thêm reliability và congestion control.

- **TCP:** byte stream đáng tin, đúng thứ tự, với congestion/flow control.
- **UDP:** datagram service không cam kết reliability/ordering như TCP.
- **QUIC:** transport trên UDP, có encryption, streams, congestion/flow control và các cơ chế phục hồi theo giao thức.

Lựa chọn phụ thuộc workload, thư viện, mạng trung gian, chi phí phát triển và yêu cầu end-to-end. Không nên dựa vào một phép benchmark nhỏ để kết luận giao thức nào tốt hơn mọi trường hợp.

### 19.7. Định nghĩa SLA/SLO theo người dùng

Thay vì chỉ đặt “bandwidth tối thiểu 100 Mbps”, một dịch vụ có thể cần những mục tiêu như:
- Tỷ lệ tải bài thành công.
- P95 thời gian mở bài.
- Tỷ lệ rebuffer của video.
- Phần trăm phiên gọi không có audio gap kéo dài.
- P99 latency của API chấm bài.
- Tỷ lệ job bị timeout/retry.

Các ngưỡng cụ thể phải được chọn dựa trên **yêu cầu sản phẩm và dữ liệu người dùng**, không bịa ra một con số chuẩn chung cho mọi dịch vụ.


## 20. Quy trình chẩn đoán: từ triệu chứng đến nguyên nhân

Một phép đo có ích khi nó giúp **phân biệt giả thuyết**. Ví dụ “mạng chậm” có thể do bandwidth bị giới hạn, queueing, packet loss, DNS, máy chủ, Wi-Fi, đĩa hoặc CPU. Quy trình dưới đây tập trung vào kiểm chứng thay vì đoán.

### 20.1. Bước 1 — Mô tả chính xác hiện tượng

Không chỉ nói “video giật”, mà ghi:
- Ứng dụng và hoạt động nào: video call hay video xem lại?
- Bắt đầu lúc nào, kéo dài bao lâu?
- Một hay nhiều người dùng bị ảnh hưởng?
- Cùng Wi-Fi hay cả Ethernet?
- Upload, download hay cả hai?
- Có trùng với thời điểm backup, sync ảnh hoặc tải file?
- Thiết bị và khu vực nào?
- Có thay đổi phần mềm, VPN hoặc mạng gần đây?

Thông tin bối cảnh giúp chọn phép đo đúng, tránh chạy một speed test lớn làm thay đổi trạng thái hệ thống khi đang chẩn đoán.

### 20.2. Bước 2 — Kiểm tra kết nối cơ bản

Theo phạm vi được phép:
1. Link/Wi-Fi đang kết nối và tín hiệu ổn không?
2. Có mất kết nối DNS hoặc gateway không?
3. Có lỗi interface hoặc driver không?
4. Đường đến server đích có được định tuyến không?
5. Các dịch vụ khác cùng lúc có vấn đề tương tự không?

Một giao diện mạng có tốc độ PHY cao nhưng tín hiệu nhiễu vẫn có thể retransmit ở link layer và throughput ứng dụng kém.

### 20.3. Bước 3 — Đo ở mức tải thấp

Khi không cố ý làm bão hòa mạng, có thể đo:
- RTT tới một vài endpoint đại diện.
- Phân phối RTT và tỷ lệ probe timeout.
- Throughput nhẹ hoặc request latency điển hình.
- TTFB/tổng thời gian endpoint.
- Phân phối theo thời điểm.

Mục đích là có một **baseline** để so sánh khi phát sinh tải.

### 20.4. Bước 4 — Đo khi có tải đại diện

Khi có quyền và môi trường an toàn, tạo workload giống tình huống lỗi:
- Upload một tệp có kích thước phù hợp.
- Truyền video/voice trong khi mạng có upload.
- Tăng số request API có giới hạn.
- Chạy transfer test với thời gian và cường độ được kiểm soát.

Quan sát:
- Throughput/goodput thực.
- Loaded RTT tăng bao nhiêu so với idle RTT.
- Packet loss/late loss.
- Jitter và độ dài burst.
- Queue/cpu/memory ở thiết bị đang quản lý.

Nếu RTT dưới tải tăng mạnh nhưng throughput vẫn gần capacity, hãy kiểm tra bufferbloat/queueing. Nếu RTT ổn nhưng throughput thấp, kiểm tra window, rate limit, CPU, đĩa và ứng dụng.

### 20.5. Bước 5 — Khoanh vùng theo đường đi

Đo nếu có thể tại:
- Client→router/AP cục bộ.
- Client→dịch vụ ngoài.
- Server→client hoặc chiều ngược.
- Từng ISP/vùng địa lý.
- CDN edge/region.
- Ứng dụng vs network interface.

Nếu chỉ Wi-Fi bị lỗi và Ethernet ổn trong điều kiện gần tương tự, có lý do điều tra Wi-Fi. Nhưng khác biệt còn có thể do thiết bị, vị trí vật lý hoặc driver; cần tránh kết luận vội.

### 20.6. Bước 6 — Đối chiếu theo tầng

~~~text
Triệu chứng: tải file chậm
      |
      v
Link capacity / PHY rate có đủ?
      |
      v
Throughput TCP/UDP thử nghiệm có thấp?
      |
      v
Loss, RTT, retransmission, queueing ra sao?
      |
      v
Server CPU/đĩa/connection limits ra sao?
      |
      v
Ứng dụng có cache, compression, throttling?
      |
      v
Xác định bottleneck bằng phép đo đối chiếu
~~~

Một lần đo không đủ để quy kết; ưu tiên **thay đổi có kiểm soát một yếu tố** rồi đo lại.

### 20.7. Bước 7 — Chọn biện pháp theo nguyên nhân

| Bằng chứng | Giả thuyết đáng kiểm tra | Cách xử lý có thể phù hợp |
| --- | --- | --- |
| Goodput gần capacity nhưng loaded RTT tăng lớn | Queue ở bottleneck | Shaping/AQM/QoS đúng phạm vi |
| Wi-Fi PHY rate thay đổi, retransmit ở link cao | Nhiễu/tín hiệu yếu | Vị trí AP, kênh, băng tần, thiết bị |
| RTT base cao tới server xa | Khoảng cách/định tuyến | CDN/edge/vùng triển khai gần hơn |
| Rất nhiều TCP retransmission | Loss/tắc nghẽn | Xem link, congestion, packet drop |
| Throughput một flow thấp, nhiều flow cao | Window/RTT/đặc tính flow | Xem cwnd, rwnd, server, connection |
| P99 API cao, RTT mạng ổn | Backend/DB/queue xử lý | Tracing, index, worker pool, caching |
| Voice giật dù đủ bitrate | Jitter, late loss, CPU codec | Jitter buffer, mạng local, bitrate adaptation |
| Upload lỗi khi payload lớn | Uplink, timeout, giới hạn server | Streaming, quota, resumable upload |
| Packet loss gần như chỉ với ICMP probe | Có thể rate-limit ICMP | Đo theo protocol ứng dụng/đích |
| Throughput thấp cùng CPU 100% ở client | Bottleneck CPU | Profile ứng dụng/codec/encryption |

Bảng chỉ đưa ra **hướng điều tra**, không phải chẩn đoán đã chắc chắn. Mỗi biện pháp còn cần kiểm thử và quyền thay đổi hệ thống tương ứng.

### 20.8. Bước 8 — Xác minh sau thay đổi

Sau mỗi biện pháp, đo lại:
- Cùng endpoint và workload.
- Cùng phương pháp/cửa sổ thống kê.
- Cùng hướng upload/download.
- Cùng mức tải cạnh tranh nếu có thể.
- Chất lượng người dùng cảm nhận và lỗi nghiệp vụ.

Một cấu hình có thể cải thiện speed test nhưng làm p99 latency hoặc fairness xấu đi. Chỉ kết luận cải thiện khi **metric gắn với mục tiêu** tốt hơn, không phải một con số bất kỳ lớn hơn.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai hoặc thiếu | Cách hiểu chính xác hơn |
| --- | --- | --- |
| “Băng thông 100 Mbps nghĩa tải 100 MB mỗi giây” | Mb khác MB, 8 bit/byte | 100 Mbps ≈ 12,5 MB/s trước overhead |
| “Bandwidth là tốc độ luôn đạt được” | Cạnh tranh và bottleneck làm giảm tốc thực | Capacity khác throughput |
| “Thông lượng và goodput luôn bằng nhau” | Header/retransmission làm khác tầng đo | Ghi rõ bytes được đếm |
| “Một speed test đo toàn bộ Internet” | Chỉ đo đường đến server và phương pháp cụ thể | Đo endpoint/workload thực |
| “Nhiều kết nối đo cao thì một kết nối cũng cao” | cwnd/rwnd/RTT và server behavior khác | Đo đúng số flow |
| “Upload và download luôn bằng nhau” | Đường truy cập có thể bất đối xứng | Đo riêng hai hướng |
| “Mỗi link 1 Gbps thì mọi đường đều 1 Gbps” | Đường có bottleneck và cạnh tranh | Xem end-to-end path |
| “Thêm bandwidth tự xóa latency khoảng cách” | Propagation delay phụ thuộc quãng đường/vận tốc | Phân biệt transmission và propagation |
| “Ping 20 ms nghĩa video tới tai sau 20 ms” | Ping là RTT của probe, không gồm codec/playout | Đo end-to-end media latency |
| “RTT luôn bằng hai lần one-way delay” | Tuyến và xử lý hai hướng khác nhau | RTT là phép đo riêng |
| “Không có packet loss thì không có jitter” | Queue delay có thể biến thiên dù gói đều tới | Jitter là biến thiên delay |
| “Jitter chính là latency cao” | Delay cố định cao có thể jitter thấp | Đo cả mức delay và biến thiên |
| “Mọi công cụ đo jitter cùng công thức” | Metric khác nhau theo giao thức/công cụ | Công bố định nghĩa và cửa sổ |
| “Packet đến chậm nghĩa đã mất vật lý” | Có thể late, reordered hoặc chưa hết deadline | Phân biệt late/lost/reordered |
| “Packet loss 1% làm throughput giảm đúng 1%” | TCP recovery/congestion có tác động phi tuyến | Đo goodput, loss, RTT cùng nhau |
| “ICMP ping loss bằng TCP data loss” | ICMP có thể bị lọc/rate-limit riêng | Đo ứng dụng và protocol liên quan |
| “Hop traceroute có RTT cao là luôn gây nghẽn” | Router control-plane có thể trả lời chậm | Xem tới đích và đối chiếu nhiều hop |
| “Wi-Fi PHY rate = tốc độ tải file” | Airtime, retries, shared medium, overhead | Đo goodput ứng dụng |
| “Buffer càng lớn thì mạng càng mượt” | Bufferbloat tăng queue delay | Cân bằng buffer, AQM, QoS |
| “RTT dưới tải cao chứng minh đường cáp quá dài” | Queue delay có thể là nguyên nhân lớn | So idle và loaded RTT |
| “TCP không bao giờ mất gói” | Có loss, TCP cố phục hồi bằng retransmission | Tin cậy byte stream không xóa loss mạng |
| “UDP luôn nhanh hơn TCP” | Ứng dụng UDP có thể thêm reliability/control | So workload và giao thức cụ thể |
| “QUIC là TCP trên UDP” | QUIC có thiết kế transport riêng | Xem streams và cơ chế phục hồi |
| “Một recv phải nhận đúng một message” | TCP là byte stream | Cần framing/loop |
| “RTT 100 ms khiến link 1 Gbps chỉ truyền 1 kB” | Cần xét window và in-flight dữ liệu | Dùng BDP và mô hình window |
| “BDP bằng kích thước buffer router tối ưu” | In-flight không phải toàn bộ nằm trong queue | Không đồng nhất BDP với buffer |
| “CPU máy chủ không ảnh hưởng throughput mạng” | Sender/receiver/app có thể là bottleneck | Đo cả CPU/đĩa/codec |
| “Trang tải 3 giây thì network latency=3 giây” | Có DNS/TLS/server/render | Dùng waterfall/tracing |
| “Gói đến đúng hạn nghĩa ứng dụng chắc chắn xử lý” | Có thể bị lỗi ở backend/DB | Tách network delivery và commit |
| “Timeout chứng minh request chưa được xử lý” | Response có thể mất sau commit | Idempotency và đối soát |
| “Mean RTT tốt nghĩa P99 tốt” | Outlier và tail có thể lớn | Theo dõi phân phối |
| “Queue rỗng nghĩa không có công việc đang làm” | In-flight khác queued | Theo dõi cả in-flight và kết quả |
| “QoS tạo thêm bandwidth vật lý” | Chủ yếu phân phối/kiểm soát | Chọn ưu tiên có kiểm chứng |
| “CDN gần về địa lý luôn nhanh nhất” | Routing và peering không trùng khoảng cách | Đo topology và tải thực |
| “Không cần ghi điều kiện đo khi báo kết quả” | Không thể so số từ phương pháp khác | Ghi timestamp, protocol, hướng, điểm đo |

## 22. Quy trình thiết kế phép đo và báo cáo hiệu năng

Để một kỹ sư khác có thể kiểm chứng phép đo, hãy ghi đủ thông tin đầu vào và kết quả.

### 22.1. Mẫu kế hoạch đo

~~~text
Mục tiêu:
  Muốn tìm bottleneck, đánh giá video call hay đo goodput?

Endpoint:
  Máy gửi, máy nhận, vị trí/vùng, kết nối Wi-Fi/Ethernet/VPN

Hướng:
  Client -> server, server -> client, hoặc cả hai

Protocol:
  TCP/UDP/QUIC, HTTP version, số kết nối

Đơn vị:
  Mb/s, MB/s, ms, packet %, định nghĩa payload/total bytes

Thời gian:
  Ngày giờ, độ dài test, số lần lặp, khoảng đo/percentile

Trạng thái tải:
  Idle, upload saturated, background traffic, số người dùng

Phép đo:
  Throughput/goodput, RTT, one-way delay khi khả thi
  loss/reorder/late loss, jitter theo công thức đã chọn

Giới hạn:
  Clock accuracy, ICMP rate limit, caching, CPU/đĩa

Kết quả:
  Trung bình/median/P95/P99, cỡ mẫu, so trước–sau

Kết luận:
  Bottleneck giả định, bằng chứng hỗ trợ, điều chưa xác định
~~~

### 22.2. Lập mục tiêu theo hoạt động

**Video call:** Không chỉ đặt mục tiêu throughput. Cần xem bitrate tối thiểu, uplink, media end-to-end delay, jitter/late loss, audio gaps và tính ổn định.

**Download bài giảng:** Xem startup latency, goodput, buffer/rebuffer và error rate theo thiết bị/vùng.

**API chấm bài:** Xem request latency P95/P99, timeout rate, queue processing, DB transaction time và network RTT.

**Nộp file:** Xem upload completion time, uplink, retries, phần trăm upload thành công và trạng thái lưu trữ được xác nhận.

### 22.3. Lỗi thống kê cần tránh

- Dùng **năm probe** để khẳng định tỷ lệ loss lâu dài dưới 0,1%.
- So P99 của tập 10 request với P99 của tập 10.000 request mà không ghi cỡ mẫu.
- So mạng Wi-Fi lúc đông người với Ethernet lúc rảnh rồi kết luận chỉ do ISP.
- So 10 Mb/s **payload** với 10 MB/s **tốc độ ổ đĩa**.
- Dùng trung bình bỏ qua những đợt latency rất lớn.
- Bỏ qua retransmission và packet duplication trong phép đếm bytes.
- Đo qua VPN rồi quy mọi delay cho ISP.
- Dùng ping tới một địa chỉ khác hẳn API cần chẩn đoán.
- Đo download rồi đưa ra kết luận về uplink.
- Quên đánh giá tác động của phép đo lên mạng đang hoạt động.

### 22.4. Kiểm chứng bằng phép tính đơn vị

Một kết quả tốt phải qua phép kiểm thứ nguyên:
- Mbps = megabit mỗi giây.
- MB/s = megabyte mỗi giây.
- \(L/R\) có đơn vị giây khi L là bit và R là bit/s.
- \(d/v\) có đơn vị giây khi d là m và v là m/s.
- \(C\times RTT\) có đơn vị bit khi C là bit/s và RTT là giây.
- \(N_{\text{lost}}/N_{\text{sent}}\) không có đơn vị, có thể biểu diễn %.
- Packet delay variation \(d_i-d_{i-1}\) có đơn vị thời gian.

Nếu một công thức cho kết quả BDP mang đơn vị ms/bit hoặc propagation delay mang đơn vị Mbps, đã có lỗi đổi đơn vị hoặc hiểu mô hình.

### 22.5. Các câu hỏi trước khi đề xuất giải pháp

1. Đường chậm ở một chiều hay cả hai?
2. Thông lượng thấp vì capacity, loss/congestion, window hay endpoint?
3. RTT khi rảnh khác RTT dưới tải thế nào?
4. Loss của ICMP có phản ánh data traffic không?
5. Jitter được tính theo công thức nào?
6. Có burst/reorder và late loss không?
7. Giao dịch có bao nhiêu round-trip?
8. Queue lớn nằm ở router, server hay ứng dụng?
9. Có phải kết nối mới liên tục tạo handshake?
10. Các luồng có chia sẻ link/pool/worker quota nào?
11. Tăng throughput có làm tail latency xấu đi không?
12. Phép đo có phản ánh trải nghiệm thực của người học không?

**Đừng triển khai một biện pháp chỉ vì nó tăng Mbps trong một phép test.** Hãy xem nó có cải thiện mục tiêu ứng dụng mà không làm xấu những đại lượng quan trọng khác hay không.


## 23. Bài tập thực hành và hướng giải

### Bài tập 1 — Mbps và MB/s

Một đường truyền có nominal bandwidth 240 Mbps. Theo mô hình không overhead, tốc độ theo MB/s là bao nhiêu? Tải 120 MB cần ít nhất bao lâu nếu đạt trọn 240 Mbps?

**Đáp án:**

\[
240\text{ Mb/s}\div8=30\text{ MB/s}.
\]

\[
t=120/30=4\text{ s}.
\]

Đây là **giới hạn lý tưởng theo tốc độ truyền**, không phải cam kết tốc độ ứng dụng: header, tắc nghẽn, server hoặc TCP startup có thể làm thực tế lâu hơn.

### Bài tập 2 — MB khác MiB

Một file có kích thước 200 MiB. Đường truyền đạt goodput ổn định 20 Mb/s. Bỏ qua setup, thời gian truyền nội dung là bao nhiêu?

**Đáp án:** Kích thước chính xác:

\[
200\times2^{20}=209\,715\,200\text{ B}.
\]

Số bit:

\[
209\,715\,200\times8=1\,677\,721\,600\text{ bit}.
\]

Thời gian:

\[
t=\frac{1\,677\,721\,600}{20\,000\,000}
\approx83{,}88608\text{ s}.
\]

Khoảng **83,89 giây**. Nếu bài cho 200 MB thay vì MiB, đáp án sẽ khác.

### Bài tập 3 — Đo application goodput

Một chương trình tải được 75 MB payload hữu ích trong 15 giây, không kể overhead mạng. Goodput trung bình là bao nhiêu?

**Đáp án:**

\[
G=\frac{75\times8}{15}=40\text{ Mb/s}.
\]

Giá trị này không xác định link nominal capacity; có thể link 100 Mbps hoặc cao hơn.

### Bài tập 4 — Bottleneck nhiều link

Tuyến gồm ba link nối tiếp có capacity danh định 300 Mbps, 80 Mbps và 1 Gbps. Nếu không có đa đường và bỏ qua overhead, giới hạn throughput trên tuyến là bao nhiêu?

**Đáp án:**

\[
C_{\text{path}}\leq\min(300,80,1000)=80\text{ Mbps}.
\]

Giới hạn trên là **80 Mbps**, còn throughput thực tế có thể thấp hơn do cạnh tranh hoặc giới hạn ở endpoint.

### Bài tập 5 — Tỷ lệ payload trong IP packet

Một IP packet gồm 20 byte IPv4 header, 20 byte TCP header và 1460 byte TCP data, không có options. Tỷ lệ payload trong IP packet là bao nhiêu?

**Đáp án:**

\[
\eta=\frac{1460}{1460+20+20}
=\frac{1460}{1500}
\approx97{,}33\%.
\]

Không gọi đây là hiệu suất **trên dây Ethernet**, vì chưa tính overhead ở link, retransmission, TLS và các control packet.

### Bài tập 6 — Serialization delay

Một gói có kích thước giả định 1500 byte cần được serialize trên link 12 Mbps. Thời gian truyền riêng gói ấy là bao nhiêu?

**Đáp án:**

\[
L=1500\times8=12\,000\text{ bit}.
\]

\[
d_{\text{trans}}=\frac{12\,000}{12\,000\,000}
=0{,}001\text{ s}=1\text{ ms}.
\]

Đây chưa tính propagation, queueing hay processing. Nếu kích thước trên dây lớn hơn, serialization delay tương ứng cũng lớn hơn.

### Bài tập 7 — Propagation delay

Một tuyến quang có độ dài thực 3000 km, tốc độ lan truyền ước tính \(2\times10^8\) m/s. Propagation delay một chiều là bao nhiêu?

**Đáp án:**

\[
d=\frac{3\,000\,000}{200\,000\,000}
=0{,}015\text{ s}=15\text{ ms}.
\]

Nếu đường quay về có độ dài và tốc độ tương tự, propagation delay thuần cho round trip xấp xỉ **30 ms**, chưa gồm xử lý và queue. Tuyến vật lý thực có thể dài hơn khoảng cách trên bản đồ.

### Bài tập 8 — Queue delay

Một gói tới một router, trước nó có 500.000 bit đang chờ phục vụ trên link 10 Mb/s. Bỏ qua sự thay đổi của queue và các ưu tiên, gói phải chờ khoảng bao lâu để backlog được serialize?

**Đáp án:**

\[
d_q=\frac{500\,000}{10\,000\,000}
=0{,}05\text{ s}=50\text{ ms}.
\]

Gói còn cần thời gian serialize riêng và propagation. Đây là mô hình đơn giản về backlog đứng trước nó.

### Bài tập 9 — Queue tăng theo tải

Traffic đến 60 Mb/s, link xử lý 40 Mb/s trong 0,5 giây. Giả sử queue chưa đầy và không có cơ chế drop/shaping. Queue tăng bao nhiêu bit?

**Đáp án:**

\[
\Delta Q=(60-40)\times0{,}5=10\text{ Mb}.
\]

Đổi sang MB:

\[
10\text{ Mb}\div8=1{,}25\text{ MB}.
\]

Đây là lượng backlog tăng **trong nửa giây**, không phải throughput của ứng dụng.

### Bài tập 10 — Packet loss rate

Ứng dụng UDP gửi 500 gói có số thứ tự và nhận đúng 485 số thứ tự duy nhất trong cửa sổ đo. Giả sử 15 gói còn lại không nhận trước deadline. Loss rate là bao nhiêu?

**Đáp án:**

\[
LossRate=\frac{500-485}{500}\times100\%=3\%.
\]

Nếu một số gói còn tới muộn, cần phân biệt **late loss theo deadline** và **mất gói vĩnh viễn trong đường truyền**.

### Bài tập 11 — Burst loss

Tổng 100 gói có 5 gói không đến. Trường hợp A mất các gói số 5, 25, 45, 65, 85; trường hợp B mất 30,31,32,33,34. Hai trường hợp có cùng loss rate không? Có cùng tác động audio không?

**Đáp án:** Cùng loss rate **5%**. Nhưng A có các gói mất rải rác, B có một burst liên tiếp dài **5 gói**. Tác động audio/video phụ thuộc codec, FEC, concealment, packetization và deadline; không thể chỉ từ một tỷ lệ trung bình kết luận chất lượng giống nhau.

### Bài tập 12 — Phân biệt reorder với loss

Gói đến theo thứ tự 1,2,4,3,5. Có thể kết luận gói 3 bị mất khi vừa nhận gói 4 không?

**Đáp án:** Không. Gói 3 đến muộn hơn gói 4 nhưng vẫn có mặt. Đó là **out-of-order arrival**. Cần cửa sổ quan sát hoặc deadline thích hợp trước khi chốt missing sequence.

### Bài tập 13 — Tính một metric jitter tự định nghĩa

One-way delays của bốn gói là 30, 40, 35, 50 ms. Tính trung bình trị tuyệt đối hiệu delay liên tiếp:

\[
J=\frac{\sum_{i=2}^n|d_i-d_{i-1}|}{n-1}.
\]

**Đáp án:**

\[
|40-30|=10,\quad|35-40|=5,\quad|50-35|=15.
\]

\[
J=(10+5+15)/3=10\text{ ms}.
\]

Đây là metric **mean absolute consecutive delay variation** được bài định nghĩa, không mặc định bằng con số jitter của một công cụ RTP.

### Bài tập 14 — Cùng mean, jitter khác nhau

Hai đường có delay [40,40,40,40] ms và [10,70,10,70] ms. Mean delay mỗi đường là bao nhiêu? Đường nào ổn định hơn?

**Đáp án:** Cả hai mean bằng **40 ms**. Đường thứ nhất không biến thiên theo mẫu; đường thứ hai có dao động 60 ms giữa mỗi cặp liên tiếp. Đường thứ nhất **ổn định hơn** theo các phép đo variation tương ứng, mặc dù mean bằng nhau.

### Bài tập 15 — BDP

Path capacity 200 Mbps và RTT 75 ms. BDP là bao nhiêu megabit và megabyte theo thập phân?

**Đáp án:**

\[
BDP=200\times0{,}075=15\text{ Mb}.
\]

\[
15\text{ Mb}\div8=1{,}875\text{ MB}.
\]

BDP biểu thị lượng bits in flight tương ứng với rate và RTT, không phải bắt buộc router có buffer 1,875 MB.

### Bài tập 16 — Window giới hạn throughput

Một connection có cửa sổ hiệu dụng tối đa 250.000 byte dữ liệu chưa ACK và RTT 100 ms. Trong mô hình lý tưởng, giới hạn throughput theo window là bao nhiêu?

**Đáp án:**

\[
T\lesssim\frac{250\,000\times8}{0{,}1}
=20\,000\,000\text{ bit/s}=20\text{ Mb/s}.
\]

Nếu link capacity 100 Mbps, connection có thể bị window giới hạn ở xấp xỉ 20 Mbps, chưa xét yếu tố khác.

### Bài tập 17 — Goodput video và tốc độ nạp buffer

Một luồng video có bitrate trung bình 6 Mb/s; mạng tải segment video với goodput ổn định 15 Mb/s. Trong mô hình không overhead khác, mỗi giây tải tải được bao nhiêu giây nội dung?

**Đáp án:**

\[
15/6=2{,}5.
\]

Tức **khoảng 2,5 giây nội dung trên mỗi giây tải**. Nếu player đồng thời đang phát, tốc độ tăng buffer ròng có thể khoảng 1,5 giây nội dung/giây trong mô hình rất đơn giản. Bitrate biến thiên và cơ chế ABR làm thực tế khác.

### Bài tập 18 — Upload file

Một bài nộp 25 MB cần upload qua uplink goodput 5 Mb/s, ổn định. Bỏ qua handshake, server processing và những chi phí khác. Thời gian upload payload là bao nhiêu?

**Đáp án:**

\[
25\times8=200\text{ Mb}.
\]

\[
t=200/5=40\text{ s}.
\]

Tăng download speed trong khi uplink vẫn 5 Mb/s **không làm giảm giới hạn này**.

### Bài tập 19 — API response time

Một giao dịch có:
- Mạng đi 20 ms.
- Chờ worker 30 ms.
- Query DB 200 ms.
- Mạng về 25 ms.
- Client render 50 ms.

Tổng thời gian là bao nhiêu? Có thể gọi toàn bộ là network latency không?

**Đáp án:**

\[
20+30+200+25+50=325\text{ ms}.
\]

Không. Chỉ có 20+25 = **45 ms** trong các thành phần được ghi là mạng; 280 ms còn lại là queue, DB và client render. Cần đo thật để xác nhận phân chia trong ứng dụng.

### Bài tập 20 — Loaded RTT và bufferbloat

Khi mạng rảnh, RTT là 18 ms; khi một upload chiếm gần hết uplink, RTT thường tăng lên 280 ms. Điều gì đáng điều tra?

**Đáp án:** **Queueing delay dưới tải**, bufferbloat, Wi-Fi contention hoặc những nguồn nghẽn tương ứng. Chênh lệch 262 ms là dấu hiệu RTT tăng mạnh, nhưng không chứng minh duy nhất router nào có lỗi. Cần đo cùng endpoint, phân phối, cả uplink và CPU thiết bị, rồi thử shaping/AQM nếu có quyền quản lý.

### Bài tập 21 — ICMP không phản hồi

Trong traceroute, hop 5 không trả ICMP nhưng hop 6 và đích đều phản hồi nhanh. Có thể khẳng định hop 5 làm mất mọi gói dữ liệu không?

**Đáp án:** Không. Hop 5 có thể lọc/rate-limit phản hồi ICMP control-plane nhưng vẫn chuyển tiếp data-plane bình thường. Cần đo tới đích và theo protocol ứng dụng, không quy lỗi từ một hop không phản hồi.

### Bài tập 22 — Một flow và nhiều flow

Speed test bốn kết nối song song đạt 400 Mbps tổng, nhưng tải file một connection chỉ đạt 80 Mbps. Có mâu thuẫn không?

**Đáp án:** Không nhất thiết. Các flow có thể có giới hạn congestion/receive window, server throttling, CPU, RTT hoặc policy; nhiều kết nối cộng tổng throughput lớn hơn một flow. Cần đo đúng workload và xem metrics trước khi kết luận link bị quảng cáo sai.

### Bài tập 23 — Realtime và retry

Một gói audio được gửi lúc t=0 để phát lúc t=100 ms, nhưng tới đích lúc t=180 ms. Gói có thể đã tới mạng thành công; có còn hữu ích cho playout tại 100 ms không?

**Đáp án:** Trong mô hình deadline cứng của bài, **không**. Đây là **late packet/late loss đối với ứng dụng**, dù gói không bị drop vật lý. Phát lại sau 100 ms có thể không giúp khung âm thanh đã qua; cần jitter buffer, FEC hoặc concealment theo chính sách.

### Bài tập 24 — Video call có đủ throughput nhưng kém

Người học có download goodput 150 Mb/s, upload 50 Mb/s, nhưng nói chuyện qua camera vẫn bị đứt tiếng. Nêu ít nhất bốn giả thuyết cần kiểm tra.

**Hướng giải:** Jitter/PDV cao; burst packet loss; Wi-Fi interference và link-level retry; bufferbloat khi tải; CPU encode/decode chậm; audio device scheduling; route tới media server kém; phần mềm/VPN. Tốc độ Mbps cao không loại trừ những nguyên nhân ấy.

### Bài tập 25 — Tại sao loss không suy ra throughput tuyến tính?

Một kết nối TCP đo loss 1% và goodput giảm từ 50 Mbps xuống 15 Mbps. Có thể kết luận công cụ đo sai vì goodput không giảm đúng 1% không?

**Đáp án:** Không. TCP có retransmission, congestion control, RTT và timeout; loss có thể làm tốc độ thay đổi không tuyến tính. Cần xem loại loss (burst hay rải rác), cwnd/rwnd, retransmissions, RTT, server và thời điểm đo.

### Bài tập 26 — Capacity và chia sẻ link

Một đường bottleneck nominal 60 Mbps được chia bởi tải file, video call và cập nhật phần mềm. Nếu file download chỉ còn 25 Mbps, có thể nói 35 Mbps còn lại chắc chắn đều do video call không?

**Đáp án:** Không. Capacity có thể bị chia giữa nhiều flow, protocol overhead, policy shaping hoặc thiết bị khác; video call thường không cần phần còn lại toàn bộ. Phải đo traffic theo flow/lớp và kiểm tra bottleneck thật trước khi quy lượng sử dụng.

### Bài tập 27 — Chọn metric cho ứng dụng

Hãy chọn các metric chính cho: (a) sao lưu file lớn, (b) video call, (c) API xác nhận nộp bài, (d) video bài học có buffer.

**Hướng giải:**

| Hoạt động | Các metric quan trọng |
| --- | --- |
| Sao lưu file | Goodput, completion time, retransmission, transfer error rate |
| Video call | One-way/end-to-end latency, jitter, late loss, packet loss, audio gaps |
| API nộp bài | P95/P99 request latency, upload time, success rate, server processing, commit confirmation |
| Video xem lại | Startup delay, goodput, rebuffer ratio, bitrate adaptation, playback failure |

Không chỉ chọn **bandwidth** cho cả bốn bài toán.

### Bài tập 28 — Chẩn đoán tổng hợp

Một hệ thống học trực tuyến có các phép đo giả định:
- Download speed test: 200 Mbps.
- Upload speed test: 12 Mbps.
- RTT idle tới media server: 30 ms.
- RTT khi upload bài nộp: 350 ms.
- Jitter của video call: tăng mạnh trong thời gian upload.
- Packet loss của media cũng tăng trong cùng cửa sổ.

Hãy nêu giả thuyết chính, cách kiểm tra và hướng giảm tác động.

**Hướng giải:** Có dấu hiệu **uplink bị bão hòa và queueing delay/loss tăng khi tải**, có thể liên quan bufferbloat hoặc tranh airtime Wi-Fi. Kiểm tra thêm:
1. Đo upload traffic thực và tốc độ đạt được của link.
2. So RTT/jitter/loss giữa idle và lúc upload trên cùng endpoint.
3. Thử Ethernet hoặc môi trường Wi-Fi ít nhiễu để tách nguyên nhân.
4. Kiểm tra queue, shaping/QoS/AQM ở thiết bị có quyền quản lý.
5. Thử giới hạn tốc độ upload hoặc số phiên upload đồng thời ở mức phù hợp, rồi đo lại media QoE.

Không kết luận chắc chắn một thiết bị cụ thể bị lỗi chỉ từ các số đo. **Mục tiêu kiểm chứng** là latency/jitter/loss của cuộc gọi giảm mà việc nộp bài vẫn có tiến triển, chứ không phải chỉ tối đa hóa tổng Mbps.

## 24. Tổng kết

**Băng thông** mô tả năng lực truyền, **thông lượng** là tốc độ thực quan sát, còn **goodput** nhấn mạnh lượng nội dung hữu ích mới đến được ứng dụng. Một đường truyền nominal 1 Gbps không bảo đảm mọi file được tải với 1 Gbps; link bottleneck, RTT, congestion window, receive window, overhead và endpoint đều có thể giới hạn hiệu quả.

**Độ trễ** cần phân tách processing, queueing, serialization và propagation. Cùng một đường link có thể có RTT thấp khi rảnh nhưng RTT cao khi bão hòa vì buffer. Mode tương tác và lượng dữ liệu khác nhau làm **những thành phần latency quan trọng khác nhau**.

**Mất gói** có thể xuất hiện bởi congestion, lỗi vô tuyến, policy hoặc overflow ở endpoint. TCP có thể retransmit để khôi phục byte stream nhưng phải trả giá thời gian và goodput. Với audio/video realtime, gói đến sau deadline đôi khi không còn hữu ích. **Jitter** mô tả sự biến thiên thời gian; không phải đồng nghĩa với latency cao, và cần ghi công thức đo thay vì xem đó là một con số phổ quát.

Những công thức nền tảng đáng ghi nhớ:

\[
Throughput=\frac{BitsCountedAtMeasurementPoint}{Time},
\]

\[
d_{\text{transmission}}=\frac{PacketBits}{LinkBitrate},
\]

\[
d_{\text{propagation}}=\frac{Distance}{PropagationSpeed},
\]

\[
BDP=PathCapacity\times RTT,
\]

\[
LossRate=\frac{Sent-ReceivedUnique}{Sent}
\]

với **mỗi phép tính đều cần hiểu giới hạn mô hình** và dùng đơn vị nhất quán. Trong thực tế, phép đo phải định nghĩa điểm đo, hướng, giao thức, tải, cửa sổ, percentile, trạng thái cache và tiêu chí thành công.

Khi chẩn đoán mạng, hãy hỏi: **“Đang thiếu capacity hay throughput?”, “RTT cao do đường dài hay hàng đợi?”, “Loss xảy ra ở đâu?”, “Gói đến muộn có còn hữu ích không?”, “Jitter tính thế nào?”, “Application/server có giới hạn gì?”, “Metric nào phản ánh đúng trải nghiệm người học?”**.

Kết hợp các câu hỏi đó với đo đạc có kiểm soát giúp thiết kế và vận hành hệ thống mạng **nhanh khi cần truyền dữ liệu lớn, phản hồi tốt khi tương tác, ổn định khi phát media và đáng tin cậy khi xử lý nghiệp vụ**.
