# Đánh giá độ trễ, băng thông và yêu cầu kết nối xuyên khu vực trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Một ứng dụng trên Alibaba Cloud có thể hoạt động tốt khi tất cả thành phần nằm trong một VPC và một region, nhưng chậm hoặc mất ổn định khi phải truy cập cơ sở dữ liệu, API hay trung tâm dữ liệu ở xa. Lúc này, câu hỏi quan trọng không chỉ là **“hai mạng đã kết nối được chưa?”** mà còn là **“kết nối có đáp ứng được thời gian phản hồi, thông lượng, độ ổn định, phục hồi và chi phí của nghiệp vụ không?”**.

Trong chương **Kết nối lai và liên vùng** của module **CLOUD_PROVIDERS_ALIBABA**, chúng ta đánh giá kết nối giữa:

- **Hai VPC ở các Alibaba Cloud region khác nhau**, thường qua Cloud Enterprise Network (CEN) và Transit Router.
- **Trung tâm dữ liệu tại chỗ và một hoặc nhiều region trên Alibaba Cloud**, qua VPN Gateway hoặc Express Connect kết hợp định tuyến cloud.
- **Người dùng ở khu vực địa lý xa với dịch vụ Alibaba Cloud**, có thể cần chọn region gần người dùng, CDN hoặc Global Accelerator tùy loại lưu lượng.
- **Các hệ thống trao đổi dữ liệu liên vùng**, chẳng hạn API Spring Boot, dịch vụ sự kiện, đồng bộ dữ liệu, lưu object trên OSS và khôi phục sau thảm họa.

Sau bài học, người học có thể định nghĩa yêu cầu hiệu năng bằng số đo; lập ngân sách độ trễ và băng thông; chọn mô hình kết nối phù hợp; đo thông lượng thực tế thay vì nhìn vào băng thông cấu hình; phát hiện nghẽn, mất gói và bất đối xứng đường truyền; và đề xuất cải tiến an toàn, có khả năng mở rộng, quan sát được và kiểm soát chi phí.

## 2. Ba lớp của bài toán kết nối xuyên khu vực

Đánh giá hiệu năng cần tách **kết nối vật lý/mạng**, **giao thức truyền tải** và **ứng dụng**. Mỗi lớp gây ra kiểu chậm khác nhau.

| Lớp | Câu hỏi cần trả lời | Ví dụ vấn đề |
| --- | --- | --- |
| Kết nối và định tuyến | Gói đi qua tuyến nào? Có giới hạn băng thông, mất gói, đường dự phòng không? | Thiếu route CEN, đường VPN bị nghẽn, cổng Express Connect quá tải |
| Truyền tải | TCP/UDP hoạt động ra sao dưới RTT, jitter, loss và MTU? | TCP single-stream không lấp đầy đường truyền, retransmission, fragmentation |
| Ứng dụng và dữ liệu | Một request tạo bao nhiêu lượt trao đổi? Dữ liệu được đặt ở đâu? | API gọi đồng bộ 20 lần xuyên region, transaction DB chờ round trip |

Một phép thử ping tốt chưa chứng minh ứng dụng nhanh. Một đường truyền được cấu hình **500 Mbps** cũng không chứng minh tiến trình Java có thể đọc dữ liệu ở **500 Mbps**. Băng thông dịch vụ, kết quả truyền tải thực tế và thời gian phản hồi nghiệp vụ phải được đo riêng.

### 2.1. Region, zone và địa lý

- **Zone** là miền khả dụng trong một region. Thiết kế đa zone có thể cải thiện khả dụng khi một zone gặp sự cố.
- **Region** là vị trí triển khai tài nguyên ở một khu vực địa lý. Hai region có khoảng cách vật lý, tuyến truyền dẫn và dịch vụ hỗ trợ khác nhau.
- **Hybrid connectivity** nối mạng on-premises với cloud. Một ứng dụng hybrid có thể đồng thời có thêm đường liên vùng giữa các VPC.
- **Cross-region** mô tả luồng giữa hai region; không đồng nghĩa với cross-border. Một kết nối cross-border còn cần xem yêu cầu pháp lý, vận hành và hỗ trợ sản phẩm.

Không có con số RTT cố định đại diện cho tất cả cặp region. Khoảng cách, tuyến thực tế, loại đường kết nối, thời điểm và điểm nguồn/đích đều ảnh hưởng kết quả.

### 2.2. Minh họa đường dữ liệu

~~~mermaid
flowchart LR
    subgraph DC["Trung tâm dữ liệu tại chỗ"]
      LEGACY["Hệ thống nghiệp vụ / DB"]
      CPE["Router / Firewall CPE"]
      LEGACY --> CPE
    end
    CPE -->|"VPN hoặc Express Connect"| EDGE["IPsec VPN / VBR"]
    subgraph A["Alibaba Cloud Region A"]
      TRA["CEN Transit Router A"]
      VPCA["VPC A: Spring Boot / ECS / ACK"]
      EDGE --> TRA
      TRA --> VPCA
    end
    subgraph B["Alibaba Cloud Region B"]
      TRB["CEN Transit Router B"]
      VPCB["VPC B: API / Dịch vụ dữ liệu"]
      TRB --> VPCB
    end
    TRA <-->|"CEN inter-region connection"| TRB
    USER["Người dùng khu vực xa"] -->|"Internet / CDN / GA tùy use case"| VPCA
~~~

Sơ đồ là mô hình logic: giao diện sản phẩm và đối tượng kết nối cụ thể thay đổi theo phiên bản Transit Router và cách gắn VBR, VPN hoặc VPC. Nếu chọn đường mạng khác, cần thiết kế lại định tuyến, quyền và chính sách bảo mật. Một đường Express Connect tới cloud **không tự động** cấp quyền truy cập mọi region.

## 3. Hiểu đúng độ trễ (latency)

### 3.1. RTT và one-way latency

**Round-trip time (RTT)** là thời gian từ khi một thông điệp rời nguồn, đến đích và phản hồi quay lại nguồn. Ping có thể cung cấp một ước lượng RTT của ICMP nếu hạ tầng đích cho phép.

**One-way latency** là thời gian theo một chiều. Không thể lấy RTT chia đôi và coi đó là thời gian một chiều chính xác trong mọi trường hợp: đường đi và tải hai chiều có thể khác nhau. Muốn đo one-way latency đáng tin cậy cần đồng bộ đồng hồ và công cụ đo thích hợp ở hai đầu.

Một request HTTPS có thể tiêu tốn nhiều lượt RTT:

1. Phân giải DNS nếu cache chưa có.
2. Thiết lập TCP hoặc các handshake truyền tải.
3. TLS handshake nếu chưa tái sử dụng phiên/kết nối.
4. Gửi request, xử lý tại backend và nhận response.
5. Gọi thêm API/DB ở region xa, làm tăng số lượt trao đổi.

**Tổng thời gian trả lời** không đơn giản bằng RTT: còn có xếp hàng, CPU, I/O, database, kích thước payload và timeout/retry.

~~~text
T_response ~= T_DNS + T_connect + T_TLS + T_network_request_response
              + T_queue + T_application + T_database + T_other_dependencies
~~~

Đây là mô hình phân rã để tìm nút thắt. Một số thành phần chồng lấn hoặc bằng 0 khi dùng cache/keep-alive; hãy đo trace thực tế thay vì cộng các hằng số giả định.

### 3.2. Percentile và đuôi phân phối

| Chỉ số | Cách diễn giải | Dùng để |
| --- | --- | --- |
| Trung bình | Tổng độ trễ chia số mẫu | Quan sát xu hướng tổng quát, dễ che các request rất chậm |
| p50 | 50% mẫu không vượt giá trị này | Độ trễ trải nghiệm điển hình |
| p95 | 95% mẫu không vượt giá trị này | Xác định phần request chậm đáng chú ý |
| p99 | 99% mẫu không vượt giá trị này | Bắt rủi ro đuôi chậm ảnh hưởng đến một số người dùng |
| Max | Giá trị lớn nhất trong tập đo | Phát hiện sự kiện bất thường; rất nhạy với ngoại lệ |

Ví dụ **số đo giả lập**: RTT p50 = 75 ms, p95 = 115 ms, p99 = 240 ms. Không nên tuyên bố “độ trễ liên vùng là 75 ms” rồi bỏ qua p99. Một nghiệp vụ thanh toán hay đồng bộ giao dịch có thể rất nhạy với các yêu cầu nằm ở đuôi phân phối.

Khi tính percentile, cần cùng đơn vị, khoảng thời gian, loại request, cỡ mẫu và cách gộp dữ liệu. **p99 của cả ngày không thể lấy bằng trung bình cộng các p99 từng phút**; nên tính trên dữ liệu gốc hoặc histogram phù hợp.

### 3.3. Jitter, packet loss và retransmission

**Jitter** phản ánh mức biến thiên độ trễ giữa các lần truyền hoặc gói tin. Ứng dụng thoại/video tương tác thường nhạy với jitter hơn một tác vụ tải file không yêu cầu thời gian thực.

**Packet loss** là tỷ lệ gói không đến được đích (hoặc bị loại bỏ theo phép đo). Mất gói có thể do nghẽn, policing/shaping, lỗi đường truyền hoặc vấn đề thiết bị. Với TCP, mất gói thường dẫn tới **retransmission** và giảm thông lượng. Với UDP, ứng dụng có thể phải tự xử lý mất gói, sắp xếp lại hoặc sửa lỗi.

**Không mặc định packet loss = 0%** chỉ vì đường chạy trên private network. Cần phân biệt:

- Mất gói do hạ tầng mạng.
- Gói bị chặn bởi security group, ACL hoặc firewall.
- Gói bị drop do **vượt bandwidth limit** của liên kết.
- ICMP bị giới hạn phản hồi trong khi lưu lượng TCP/HTTPS vẫn bình thường.
- Lỗi cấp ứng dụng (HTTP 500, timeout DB) không phải lúc nào cũng là lỗi mạng.

## 4. Hiểu đúng băng thông, thông lượng và thời gian truyền

### 4.1. Bandwidth và throughput

**Bandwidth (băng thông cấu hình hoặc năng lực đường truyền)** thường tính bằng bit/s, ví dụ Mbps hoặc Gbps. **Throughput (thông lượng quan sát được)** là lượng dữ liệu thực tế truyền thành công trên một khoảng thời gian. **Goodput** là dữ liệu hữu ích của ứng dụng, không tính phần overhead và retransmission.

~~~text
Throughput (Mbps) = dữ liệu truyền thành công (bytes) × 8
                    / thời gian đo (giây) / 1.000.000

Utilization (%) = throughput quan sát / bandwidth giới hạn × 100

Transfer time tối thiểu (s) ≈ kích thước payload (bytes) × 8
                           / tốc độ dữ liệu hữu ích (bit/s)
~~~

Đừng nhầm **MB/s** với **Mb/s**: 100 Mb/s lý tưởng tương đương **12,5 MB/s** trước overhead.

### 4.2. Ví dụ xác định thời gian truyền

Giả sử cần truyền **10 GB thập phân** dữ liệu qua một liên kết có giới hạn 100 Mbps. Nếu không có overhead, không chia sẻ lưu lượng và sử dụng hết 100 Mbps:

~~~text
10 GB = 10.000.000.000 bytes
10 GB × 8 / (100.000.000 bit/s) = 800 giây ≈ 13 phút 20 giây
~~~

Đó chỉ là **cận dưới lý tưởng**, không phải cam kết. Với effective goodput còn 60 Mbps, thời gian ước tính:

~~~text
10.000.000.000 × 8 / 60.000.000 ≈ 1.333 giây ≈ 22 phút 13 giây
~~~

Tùy hệ thống, còn thời gian khởi tạo kết nối, kiểm tra toàn vẹn, đọc/ghi đĩa, nén, mã hóa và xử lý phía đích. Một tác vụ chuyển dữ liệu hàng trăm GB nên có cơ chế resume/checkpoint và kiểm chứng checksum, đặc biệt khi đi qua nhiều region.

### 4.3. Bandwidth-delay product (BDP)

**BDP** ước lượng lượng dữ liệu phải đang “trên đường truyền” để tận dụng hết băng thông trong một RTT.

~~~text
BDP (bits) = bandwidth (bit/s) × RTT (s)

Ví dụ: 100 Mb/s × 0,08 s = 8 Mb ≈ 1 MB thập phân
~~~

Với RTT 80 ms và đường 100 Mbps, nếu cơ chế truyền tải chỉ cho phép có lượng dữ liệu chưa được xác nhận nhỏ hơn BDP, **một luồng TCP** có thể không khai thác hết đường truyền. TCP window scaling, congestion control, CPU, socket buffer, lỗi gói và cơ chế tối ưu của hệ điều hành ảnh hưởng kết quả.

Từ đó, khi đo cần so sánh **một luồng** với **nhiều luồng hợp lệ**, trong giới hạn an toàn. Không tự ý tăng nhiều luồng hoặc tắt congestion control trên production nhằm đạt số liệu đẹp.

### 4.4. Tính chiều lưu lượng và dự phòng công suất

Một đường liên vùng cần xem **A → B** và **B → A** riêng. Ví dụ:

| Luồng | Peak theo hướng | Đặc điểm |
| --- | --- | --- |
| User/API tại A gọi dữ liệu từ B | A → B: request nhỏ; B → A: response lớn | Băng thông chiều B → A có thể là nút thắt |
| Đồng bộ database một chiều | A → B: dữ liệu thay đổi; B → A: ACK và điều khiển | Nhạy với lag, độ trễ và cơ chế replication |
| Sao lưu full snapshot | A → B: dung lượng rất lớn theo lịch | Có thể gây tranh chấp với giao dịch trực tuyến |
| Webhook/event | Hai chiều, burst không đều | Cần đo peak, queue backlog và retry |
| Truy cập người dùng xa | Client ↔ region ứng dụng | Đo từ ISP/khu vực người dùng, không chỉ giữa hai VPC |

Khi dự toán, thêm **headroom** cho burst, dự phòng và tăng trưởng. Ví dụ workload cần 70 Mbps peak đo được trên liên kết 100 Mbps thì còn khoảng 30% dung lượng lý thuyết; đây là biên dư, không có nghĩa luôn bảo đảm 30 Mbps cho lỗi đột biến. Cần theo dõi **peak theo khoảng lấy mẫu**, packet drop do giới hạn và p95/p99 ứng dụng.

## 5. Dịch vụ Alibaba Cloud liên quan đến kết nối xuyên khu vực

### 5.1. Cloud Enterprise Network và Transit Router

**Cloud Enterprise Network (CEN)** sử dụng **Transit Router (TR)** trong từng region để kết nối VPC và các mạng được hỗ trợ. Một kết nối **inter-region** nối các TR của hai region và cần cấu hình băng thông/kiểu tính phí phù hợp. Traffic giữa các mạng vẫn phải đáp ứng bảng định tuyến, quảng bá/nhận route và security policy. Đây là giải pháp kết nối mạng riêng giữa các tài nguyên, **không phải tính năng rút ngắn khoảng cách vật lý**.

Theo tài liệu CEN cập nhật năm 2026, nhóm lựa chọn băng thông chính gồm:

- **Bandwidth plan:** mua gói băng thông và phân bổ cho kết nối liên vùng theo điều kiện sản phẩm.
- **Pay-By-Data-Transfer:** tính phí theo dữ liệu truyền, có giới hạn băng thông cấu hình và hạn mức.
- **Line type Gold/Platinum:** chất lượng/kịch bản sử dụng khác nhau; khả năng chọn line type phụ thuộc edition của TR và chế độ phân bổ băng thông.

Tài liệu còn mô tả **testing bandwidth 1 Kbps** cho một số trường hợp Basic Edition: chỉ phục vụ kiểm tra kết nối, không phù hợp đo thông lượng ứng dụng. Tránh suy ra mạng đang hoạt động ở hiệu năng bình thường nếu chưa cấp băng thông thực tế.

Có thể theo dõi lưu lượng, utilization, packet drop do limit và latency qua CloudMonitor/NIS. **Bandwidth limit là giới hạn**, không phải cam kết một luồng TCP sẽ đạt đúng tốc độ đó.

### 5.2. Express Connect cho hybrid cloud

**Express Connect** là phương án kết nối từ trung tâm dữ liệu đến điểm truy cập Alibaba Cloud bằng đường chuyên dụng hoặc kết nối qua đối tác. Một kiến trúc thường gồm thiết bị mạng doanh nghiệp (**CPE**), đường truyền, **Virtual Border Router (VBR)** và thành phần kết nối tới VPC/CEN theo thiết kế.

Phù hợp khi tổ chức cần năng lực đường truyền ổn định, lưu lượng lớn, yêu cầu kiểm soát kết nối rõ ràng hoặc giảm phụ thuộc Internet. Cần đánh giá thêm:

- Nhà mạng, điểm đấu nối, thời gian cấp đường và điều khoản hỗ trợ.
- Băng thông vật lý, giới hạn VBR/cổng, chính sách QoS, MTU và hiệu năng router/firewall.
- Định tuyến BGP hoặc static, đường trả về, route propagation và thay đổi khi failover.
- Hai đường dự phòng có thật sự tách **carrier, thiết bị, nguồn điện và điểm đấu nối** không?
- Bảo vệ dữ liệu bằng TLS/IPsec hoặc cơ chế mã hóa tương ứng khi cần: đường riêng **không tự đồng nghĩa với mã hóa đầu cuối**.

Nếu on-premises gọi API ở region B qua điểm kết nối tại region A, còn phải tính thêm đường **A ↔ B** bên trong CEN; băng thông của Express Connect chỉ là một phần trong chuỗi.

### 5.3. VPN Gateway và kết nối qua Internet

**IPsec-VPN** hữu ích cho thử nghiệm, kết nối doanh nghiệp quy mô vừa hoặc làm đường dự phòng theo kiến trúc được hỗ trợ. Lưu lượng phụ thuộc đường Internet/ISP, năng lực mã hóa, tunnel, thiết bị biên và giới hạn thông lượng của sản phẩm.

Khi đo cần xem: thời gian thiết lập/tái thiết lập tunnel, đường dự phòng, lưu lượng thực tế dưới mã hóa, jitter, loss, MTU/MSS, NAT và chính sách định tuyến. Không dùng chỉ số băng thông công bố của cổng VPN như dự báo chính xác goodput ứng dụng.

### 5.4. Global Accelerator, CDN và lựa chọn region

**Global Accelerator (GA)** chủ yếu phục vụ việc **tối ưu đường truy cập từ client/người dùng ở xa đến endpoint dịch vụ**, dựa trên mạng truy nhập và truyền dẫn của Alibaba Cloud. Nó phù hợp với mục tiêu giảm biến thiên độ trễ, mất gói hoặc cải thiện đường đến backend cho người dùng phân bố nhiều khu vực. **GA không thay thế CEN** khi bài toán là định tuyến tổng quát giữa hai VPC.

**CDN/DCDN** có thể phù hợp cho nội dung tĩnh, media hoặc caching tại biên; **đặt ứng dụng gần người dùng** giúp giảm khoảng cách. Với dữ liệu trạng thái, phải đánh giá nguồn dữ liệu chính, tính nhất quán, quyền truy cập và chính sách lưu trú dữ liệu.

### 5.5. Bảng chọn nhanh

| Yêu cầu | Lựa chọn thường xem xét | Cần đánh giá trước khi chọn |
| --- | --- | --- |
| VPC A ↔ VPC B khác region | CEN + TR + inter-region connection | Route, quota, bandwidth, loại đường, giá, vùng hỗ trợ |
| Trung tâm dữ liệu ↔ VPC, tải ổn định/lớn | Express Connect + VBR/ECR/TR theo kiến trúc | Carrier, điểm lỗi, thời gian cấp, BGP/MTU, chi phí cố định |
| Trung tâm dữ liệu ↔ VPC, linh hoạt hoặc dự phòng | IPsec-VPN/VPN Gateway | QoS Internet, thông lượng encryption, tunnel/ISP |
| Người dùng toàn cầu ↔ ứng dụng | Region placement, GA, CDN | Đường truy cập thật, cache, DNS, endpoint, chi phí |
| API giữa các VPC cần chia sẻ đúng một dịch vụ | PrivateLink nếu đáp ứng điều kiện hỗ trợ | Phạm vi kết nối dịch vụ, DNS, security group, region |
| Replication/sao lưu dữ liệu lớn | CEN/Express Connect và cơ chế đồng bộ phù hợp | Goodput, lịch batch, lưu lượng hai chiều, chi phí egress |

## 6. Lập yêu cầu trước khi chọn đường truyền

### 6.1. Những dữ kiện phải thu thập

Một bản thiết kế có thể kiểm tra được nên ghi:

| Nhóm thông tin | Câu hỏi | Ví dụ giá trị giả định |
| --- | --- | --- |
| Nguồn và đích | VPC, region, vSwitch, on-premises, ISP, tài khoản nào? | ECS region A → RDS region B |
| Giao thức | TCP, UDP, HTTPS, gRPC, replication? | HTTPS/TCP 443 |
| Hướng lưu lượng | Một chiều hay hai chiều? Có bất đối xứng? | Đọc dữ liệu lớn B → A |
| Request size | Request/response trung bình, p95, lớn nhất? | 5 KiB/200 KiB |
| RPS / concurrency | Trung bình, peak, đột biến? | 100 RPS; peak 300 RPS |
| Mục tiêu trễ | p50, p95, p99 của API hoặc round trip mạng? | API p95 < 300 ms |
| Khối lượng dữ liệu | GB/ngày, TB/tháng, chu kỳ batch? | 120 GB/ngày |
| Độ tin cậy | Loss/jitter chấp nhận, availability, đường dự phòng? | Failover theo runbook |
| Khôi phục | RPO, RTO, có chấp nhận eventual consistency? | RPO 15 phút |
| Bảo mật/pháp lý | Dữ liệu nào được phép đi qua ranh giới địa lý? | Thông tin học viên có hạn chế |
| Ngân sách | Phí link, transfer, tunnel, giám sát? | Mức trần nội bộ của dự án |

Các con số trong cột ví dụ là **giả định để luyện tập**, không phải mức đảm bảo hay khả năng mặc định của Alibaba Cloud.

### 6.2. Chuyển yêu cầu nghiệp vụ thành network SLO

Ví dụ: “95% yêu cầu tải danh sách khóa học của người dùng ở khu vực A phải trả lời trong 300 ms”. Hãy phân bổ ngân sách một cách giả định:

~~~text
API p95 budget:                       300 ms
  Client -> API ingress                40 ms
  API processing + cache              50 ms
  Cross-region downstream call        140 ms
  DB / serialization / other          50 ms
  Dự phòng cho biến động               20 ms
~~~

Đây là **bảng ngân sách thiết kế**, không có nghĩa p95 của tổng luôn bằng tổng p95 các thành phần. Muốn kiểm chứng SLO phải đo từng request end-to-end, dùng trace để phân tích các span và xác định request chậm tương ứng.

Nếu chỉ **một RTT mạng đã 150 ms**, thiết kế gọi tuần tự ba API xuyên region có thể khiến ngân sách 300 ms gần như bất khả thi. Thay đổi vị trí dữ liệu, tạo batch API, cache hoặc xử lý bất đồng bộ thường có tác động lớn hơn việc chỉ tăng băng thông.

### 6.3. Phân biệt mục tiêu mạng và mục tiêu ứng dụng

- **Network SLI:** RTT, loss, jitter, băng thông sử dụng, tỷ lệ drop do limit.
- **Transport SLI:** TCP retransmission, connection establishment time, goodput.
- **Application SLI:** p95/p99 response, error rate, queue lag, batch completion time.
- **Business SLI:** tỷ lệ học viên tải bài thành công, thời gian xử lý ghi danh, tỷ lệ hoàn tất giao dịch.

Network latency thấp không bù được DB lock; bandwidth lớn không bù được lỗi xác thực. Cần xác định **bottleneck chính** bằng dữ liệu theo cả bốn tầng.

## 7. Phép đo thực địa: lập baseline và tạo bài thử

### 7.1. Xây dựng quy trình đo

1. Chọn **đúng nguồn và đích sản xuất** hoặc môi trường thử tương đương: ECS ở region A, ECS/DB/API ở region B và máy on-premises tại cùng điểm mạng của người dùng.
2. Ghi loại đường: CEN inter-region, VPN, Express Connect, Internet/GA; ghi region, zone, instance class, MTU, số luồng và giới hạn băng thông.
3. Đo **ngoài giờ tải cao** và **trong giờ cao điểm**; chạy ít nhất vài chu kỳ có ý nghĩa với nghiệp vụ, không dựa vào một lần thử.
4. Thu RTT p50/p95/p99, loss/jitter, peak rate theo cả hai chiều, goodput và p95/p99 API.
5. Dùng metric CEN/NIS để đối chiếu, nhưng không thay thế phép đo từ ứng dụng thật.
6. Tạo thay đổi **từng yếu tố**: loại đường, phiên bản app, số luồng, payload, vùng đặt dữ liệu.
7. Đánh giá tổng chi phí, độ ổn định, tính bảo mật và cách rollback trước khi phê duyệt.

**Network Intelligence Service (NIS)** của Alibaba Cloud cung cấp dữ liệu tham khảo về latency giữa các region và các đường TR theo mẫu đo P10/P50/P90 của probe cluster. Dữ liệu này đến từ hạ tầng đo riêng, **không phải latency p95/p99 của máy hoặc ứng dụng của bạn**. Nên dùng NIS để chọn ứng viên, sau đó đo thực tế.

### 7.2. Đo RTT

Trên Linux, khi ICMP được cho phép:

~~~bash
# Chạy từ máy kiểm thử ở region A tới một máy kiểm thử ở region B.
ping -c 50 -i 0.2 10.40.1.10
~~~

Giá trị IP là ví dụ. Ping có thể bị rate limit hoặc chặn bởi mạng/host; nếu không có phản hồi ICMP, cần thử một giao thức **thực sự được phép** như TCP hoặc HTTPS và đối chiếu với security group/NACL. Tránh gây tải lớn lên dịch vụ production bằng ping liên tục.

Đo nhiều thời điểm và lưu dữ liệu thô để tính percentile. Công cụ ping thường chỉ cung cấp min/avg/max và một số thống kê RTT, **không tự tính p95/p99** nếu không có xử lý bổ sung.

### 7.3. Đo throughput trong môi trường kiểm soát

**iperf3** là công cụ phổ biến để đo thông lượng TCP/UDP giữa hai host do bạn quản lý. Cần cài đặt, cho phép đúng cổng và chạy phép thử có giới hạn thời gian.

Trên host đích do nhóm kiểm soát:

~~~bash
# Máy đo ở region B, chỉ mở cổng từ host nguồn được phép.
iperf3 -s -p 5201
~~~

Trên host nguồn:

~~~bash
# Một luồng TCP trong 20 giây.
iperf3 -c 10.40.1.10 -p 5201 -t 20

# Bốn luồng TCP để so sánh (chỉ khi được phép tạo tải).
iperf3 -c 10.40.1.10 -p 5201 -t 20 -P 4

# Đảo chiều kiểm thử để phát hiện bất đối xứng.
iperf3 -c 10.40.1.10 -p 5201 -t 20 -R
~~~

Chạy thử trong **cửa sổ và phạm vi được phép**, vì iperf3 có thể tiêu thụ băng thông đáng kể, ảnh hưởng lưu lượng khác. Giới hạn kết nối trên security group và ghi lại kết quả theo số luồng, thời gian, chiều lưu lượng, CPU và phiên bản công cụ. Với UDP, cần đặt tốc độ thử rõ ràng, quan sát loss và jitter thay vì gửi tải không giới hạn.

**Một kết quả iperf3 cao không bảo đảm ứng dụng thực tế đạt cùng tốc độ**: OSS SDK, TLS, cache, disk, payload size và hạn mức dịch vụ có thể giới hạn thêm.

### 7.4. Đo HTTP end-to-end

Với API Spring Boot thử nghiệm có HTTPS hợp lệ:

~~~bash
# Các cột: time_namelookup, time_connect, time_appconnect, time_starttransfer, time_total.
curl --fail --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
~~~

Các thời gian được curl báo tính từ đầu request, **không phải từng đoạn độc lập để cộng lại**. Ví dụ, time_appconnect bao gồm thời gian trước khi TLS xong. Muốn đo p95/p99 API, cần nhiều request với phân bố tải thực tế và công cụ như k6/JMeter/Gatling hoặc telemetry của ứng dụng.

**Không đưa Authorization token, AccessKey hay payload nhạy cảm vào command history/log.** Nếu API health cần xác thực, dùng cơ chế được phê duyệt với bí mật được quản lý an toàn.

### 7.5. NIS Reachability Analyzer là gì và không làm gì?

**Reachability Analyzer** của NIS phân tích **cấu hình đường đi** (route, security group, ACL và trạng thái tài nguyên) để xác định có thể kết nối và đâu là thành phần chặn. Công cụ **không phát gói trên data plane**, nên không dùng kết quả “reachable” làm bằng chứng đo RTT, jitter hay throughput. Với sự cố, dùng cả kết quả phân tích cấu hình **và** bài đo thực tế.

## 8. Quan sát đường CEN và kết nối hybrid

### 8.1. Các nhóm metric nên theo dõi

| Lớp đo | Metric và cảnh báo | Công cụ có thể dùng |
| --- | --- | --- |
| CEN inter-region connection | Peak/average bandwidth rate theo chiều, utilization, drop do rate limit, latency | CEN monitoring, CloudMonitor |
| Hiệu năng tham khảo giữa region | NIS latency theo cặp region, line type và phân vị hỗ trợ | Network Intelligence Service |
| Express Connect/VBR | Trạng thái cổng, lưu lượng, lỗi, trạng thái route và BGP theo khả năng tích hợp | Express Connect console, thiết bị mạng, CloudMonitor |
| VPN | Tunnel health, trạng thái IKE/IPsec, retransmission, throughput, failover | VPN console, thiết bị CPE và log |
| ECS/host | NIC bytes/s, CPU, TCP retransmission, socket errors, drop | CloudMonitor, OS telemetry |
| Spring Boot/API | p50/p95/p99, lỗi 4xx/5xx, timeout, connection pool, tracing | Micrometer/Actuator, OpenTelemetry, Simple Log Service |
| Database/data pipeline | Query p95, replication lag, retry/backlog, đồng bộ lỗi | DB metrics, application instrumentation |
| Ngân sách | GB truyền theo region, băng thông thuê, phí dữ liệu và dịch vụ | Billing/Cost Center, cảnh báo ngân sách |

Trong báo cáo, thống nhất **đơn vị**: Mbps và MB/s, ms, %, packets/s, GiB/GB; đánh dấu rõ thời gian đo theo múi giờ.

### 8.2. Chỉ số cảnh báo có ý nghĩa

Nên đặt ngưỡng dựa trên **baseline thật** và **error budget**. Một ví dụ quy tắc do nhóm tự đề xuất, không phải cấu hình mặc định của Alibaba Cloud:

- Cảnh báo sớm khi peak rate của đường liên vùng vượt **80% giới hạn** trong nhiều cửa sổ liên tiếp.
- Cảnh báo khi có **packet drop do rate limiting**, kể cả utilization trung bình còn thấp.
- Cảnh báo khi API p95 vượt SLO hoặc tỷ lệ timeout tăng trong khung thời gian có đủ mẫu.
- Cảnh báo replication lag vượt ngưỡng RPO, queue backlog tăng và không được tiêu thụ kịp.
- Cảnh báo nếu trạng thái BGP/tunnel hoặc kết nối TR đổi ngoài kế hoạch.

Tỷ lệ trung bình 40% vẫn có thể che **burst vài giây đạt 100%**, nên cần metric peak, phân vị và khoảng lấy mẫu đủ ngắn. Những cảnh báo dồn dập cần được lọc, nhóm sự kiện và gắn người phụ trách để không làm mất tín hiệu quan trọng.

### 8.3. Nguyên tắc đọc số liệu NIS

Alibaba Cloud có dữ liệu **network inter-access performance** để so sánh khu vực và lựa chọn Gold/Platinum theo các phân vị được công bố. Các giá trị là **tham khảo** của hệ thống probe; không thể dùng trực tiếp làm SLA của ứng dụng. Nếu NIS cho thấy một hướng có RTT thấp nhưng trace Spring Boot chậm, hãy kiểm tra call graph, queue, DB, kích thước response và giới hạn băng thông ở đường thật.

## 9. Đặc điểm ứng dụng Spring Boot khi đi qua nhiều region

### 9.1. Tránh thiết kế “chatty”

Giả sử API GET /dashboard cần gọi **10 endpoint tuần tự** ở region B, mỗi lần phải chờ một RTT và xử lý. Nếu RTT thực đo cỡ 80 ms, chỉ riêng các lượt đi-về có thể tích lũy **khoảng 800 ms**, chưa kể xử lý backend.

Có thể cải tiến bằng:

1. **Aggregate/batch API** để lấy nhiều trường dữ liệu trong ít request hơn.
2. Đặt bản sao dữ liệu đọc/caching phù hợp gần nơi xử lý; định nghĩa TTL và chính sách invalidation.
3. Đẩy tác vụ không cần kết quả tức thời sang **message queue/event**; dùng idempotency và retry có giới hạn.
4. Gộp nhiều lệnh SQL hoặc chuyển tác vụ xử lý đến gần cơ sở dữ liệu, hạn chế round trip.
5. Nếu có thể thực hiện độc lập, dùng **parallel calls có giới hạn concurrency** thay vì gọi tuần tự.
6. Đo lại API p95/p99 sau thay đổi, vì tối ưu số lượt gọi có thể giảm độ trễ nhiều hơn tăng link bandwidth.

### 9.2. Kết nối, timeout và retry

- Dùng **connection pooling/keep-alive** để giảm lần bắt tay TCP/TLS lặp lại.
- Chọn connect timeout và read/response timeout dựa trên SLO và p99 thực tế; không đặt timeout vài chục giây cho endpoint có ngân sách phản hồi vài trăm mili giây nếu không có lý do.
- Dùng retry có **backoff + jitter**, giới hạn số lần và tổng thời gian; tránh retry storm khi một region có sự cố.
- Chỉ retry thao tác an toàn hoặc đã thiết kế **idempotent**; cần idempotency key cho lệnh ghi có thể bị gửi lại.
- Dùng circuit breaker, bulkhead và giới hạn concurrent connection để tránh một dependency liên vùng kéo sập toàn bộ ứng dụng.
- Phân biệt retry vì HTTP 429/503, timeout mạng và lỗi nghiệp vụ không nên retry.
- Nếu dùng DNS failover, kiểm tra TTL, cache của JVM/client và xử lý những kết nối đang mở; chuyển bản ghi DNS không làm phiên TCP cũ tự chuyển tức thì.

### 9.3. Dữ liệu giữa các region

**Đọc đa vùng:** có thể dùng read replica, cache, index hoặc dữ liệu đã materialize. Phải quy định độ mới chấp nhận, cơ chế làm mới và hành vi khi replica chậm.

**Ghi đa vùng:** cần xác định **nguồn ghi chính**; thiết kế active-active nhiều writer chỉ phù hợp khi đã xử lý xung đột, thứ tự sự kiện, transaction và nhất quán dữ liệu. Không có phép tối ưu mạng nào loại bỏ các vấn đề này.

**Đồng bộ đồng bộ (synchronous):** ghi có thể chờ xác nhận từ vùng xa, làm tăng latency. **Đồng bộ bất đồng bộ (asynchronous):** ghi phía chính nhanh hơn nhưng có replication lag và nguy cơ mất dữ liệu khi failover. Quyết định dựa trên RPO/RTO và yêu cầu nghiệp vụ.

**Object storage:** cân nhắc region đặt OSS, cơ chế sao chép xuyên vùng được hỗ trợ, quyền và chi phí dữ liệu; không chuyển dữ liệu nhạy cảm qua biên giới khi chưa được phê duyệt.

## 10. Thực hành thiết kế: hệ thống học trực tuyến qua hai region

### 10.1. Yêu cầu giả định

Một nền tảng Java/Spring Boot có:

- **Region A:** dịch vụ web, API, ECS hoặc ACK phục vụ học viên.
- **Region B:** dịch vụ phân tích tiến độ học tập và bản sao dữ liệu dùng cho báo cáo.
- **On-premises:** hệ thống đào tạo cũ, có thể cần đồng bộ thông tin đăng ký.
- **SLO:** GET /courses p95 không quá **300 ms**; dữ liệu báo cáo có thể trễ tối đa **15 phút**.
- **Khối lượng:** peak **200 RPS** cho API; tải đồng bộ ước tính **50 GB/ngày** từ A sang B.
- **Bảo mật:** không mở RDS ra Internet, dùng RAM role, TLS, security group có phạm vi tối thiểu và audit.

Đây là bộ số liệu **mô phỏng cho bài tập**, không phải số liệu đo của Alibaba Cloud.

### 10.2. Ước lượng tải và đánh đổi

Giả sử mỗi request API có payload phản hồi khoảng 100 KiB và peak 200 RPS:

~~~text
200 requests/s × 100 KiB/response ≈ 19,5 MiB/s
19,5 MiB/s × 8 ≈ 164 Mb/s (dùng đơn vị nhị phân/thập phân tương ứng)
~~~

Nếu toàn bộ response phải truyền từ region B sang A theo thời gian thực, một liên kết chỉ **100 Mbps** không thể đáp ứng mức payload đã giả định, kể cả trước overhead. Cần **đổi kiến trúc dữ liệu** để GET /courses được phục vụ tại A hoặc tăng băng thông và kiểm chứng throughput, thay vì mặc định đường 100 Mbps đủ.

Nếu chỉ cần đồng bộ **50 GB/ngày** phân bổ đều trong 24 giờ:

~~~text
50 GB × 8 / 86.400 giây ≈ 4,63 Mb/s trung bình lý tưởng
~~~

Nhưng nếu đồng bộ toàn bộ trong **1 giờ**, mức tối thiểu khoảng **111 Mb/s**, chưa tính overhead và dữ liệu biến động. **Cùng một GB/ngày có thể dẫn đến yêu cầu băng thông rất khác nhau** do lịch batch.

### 10.3. Kiến trúc khuyến nghị cho tình huống

~~~mermaid
flowchart LR
    USER["Học viên"] --> API["Region A: Spring Boot API"]
    API --> LOCAL["Region A: Cache / dữ liệu đọc"]
    API --> QUEUE["Hàng đợi sự kiện"]
    QUEUE -->|"Bất đồng bộ, có retry"| TRA["CEN TR A"]
    TRA <-->|"Inter-region link, quota và bandwidth"| TRB["CEN TR B"]
    TRB --> WORKER["Region B: Analytics Worker"]
    WORKER --> DBB["Region B: Báo cáo / dữ liệu đọc"]
    DC["On-premises: hệ thống cũ"] -->|"VPN/Express Connect"| TRA
    API -. "Metrics + trace" .-> OBS["Quan sát"]
    WORKER -. "Metrics + lag" .-> OBS
~~~

Trong kiến trúc này, đường request học viên **không cần đợi** phân tích tiến độ từ region B. Sự kiện được gửi qua cơ chế bền vững phù hợp để worker xử lý sau. Sơ đồ mô tả logic, không có nghĩa message queue tự động vận chuyển sự kiện xuyên vùng nếu chưa cấu hình đúng replication, routing, consumer và quyền.

### 10.4. Quy trình thử nghiệm

**Bước 1 — Thu thập số liệu ban đầu.** Ghi RTT giữa các ECS kiểm thử ở A/B, đo API /courses trên workload thực tế, xác nhận throughput và số GB/ngày. Tách traffic báo cáo khỏi traffic trực tuyến khi có thể.

**Bước 2 — Thiết lập CEN/TR.** Tạo Transit Router tương ứng ở A và B, gắn VPC; tạo inter-region connection với băng thông được cấp và cấu hình route phù hợp. Ghi rõ chiều A → B/B → A, hạn mức và cách tính phí.

**Bước 3 — Kiểm tra reachability.** Xác nhận route propagation, SG/NACL, đường phản hồi và DNS. Dùng Reachability Analyzer để kiểm tra cấu hình; dùng TCP/HTTPS/iperf3 để xác minh data plane.

**Bước 4 — Thử tải.** Chạy tải API và đồng bộ ở mức mô phỏng tải sản xuất; đo p50/p95/p99, error rate, packet drop, link utilization và replication lag trong cả giờ cao điểm.

**Bước 5 — Đề xuất cải tiến.** So sánh gửi request trực tiếp sang B với sử dụng cache/batch/queue ở A; đánh giá mức giảm p95/p99 và tỷ lệ đồng bộ trong RPO 15 phút.

**Bước 6 — Thử lỗi.** Trong môi trường kiểm thử, giới hạn băng thông hoặc ngắt một đường dự phòng theo quy trình; xác nhận ứng dụng giảm cấp hợp lý, backlog được xử lý và không tạo dữ liệu trùng lặp.

**Bước 7 — Báo cáo.** Ghi kết quả bằng cùng thời điểm, công cụ, payload, instance class, link configuration và độ tin cậy thống kê. Đề xuất kiến trúc cuối dựa trên cả SLO, RPO/RTO, bảo mật và ngân sách.

### 10.5. Mẫu bảng kết quả

| Phép đo | Baseline minh họa | Mục tiêu | Kết luận |
| --- | ---: | ---: | --- |
| RTT p50 A ↔ B | 78 ms | Tham khảo, không có SLO riêng | Đánh giá theo trace thực tế |
| RTT p99 A ↔ B | 210 ms | Theo ngưỡng nội bộ | Cần tìm burst/loss tại giờ cao điểm |
| GET /courses p95 | 520 ms | ≤ 300 ms | Chưa đạt; giảm call đồng bộ xuyên vùng |
| Goodput TCP một luồng | 55 Mbps | Theo nhu cầu | Kiểm tra BDP, retransmission, CPU |
| Goodput TCP nhiều luồng | 93 Mbps | Theo giới hạn link | Không suy ra API đã đạt SLO |
| Replication lag p95 | 9 phút | ≤ 15 phút | Đạt ở tập dữ liệu thử |
| Inter-region peak utilization | 96% | Dư địa theo chính sách | Cần xem drop và headroom |

**Tất cả số liệu trong bảng là giả lập.** Học viên cần thay bằng kết quả đo thật, không đưa vào quyết định production như số liệu nhà cung cấp cam kết.

## 11. Xử lý sự cố độ trễ hoặc thông lượng thấp

### 11.1. Trình tự khoanh vùng

1. **Xác nhận phạm vi:** chỉ một request, một ứng dụng, một region pair hay toàn bộ đường hybrid?
2. **Kiểm tra thay đổi mới:** route CEN, bandwidth plan, QoS, SG, VPN tunnel, BGP, DNS, rollout ứng dụng.
3. **Kiểm tra đường logic:** route A → B và B → A, NAT/firewall, MTU, tình trạng kết nối VBR/VPN/TR.
4. **Kiểm tra hạ tầng:** utilization, drop do limit, packet loss, port errors, CPU router/host.
5. **Kiểm tra TCP:** retransmission, congestion, window, số connection, TLS handshake.
6. **Kiểm tra ứng dụng:** trace, latency downstream, DB, thread pool, GC, queue backlog, retry.
7. **So sánh baseline:** cùng giờ, cùng cặp source/destination, payload và công cụ.
8. **Đánh giá thay đổi một biến:** tăng băng thông, đổi route/line type, cache/batch, tăng khả năng backend; đo lại trước khi kết luận.

### 11.2. Bảng nguyên nhân và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Ping RTT ổn nhưng API p99 cao | DB query, thread pool, nhiều gọi tuần tự, retry | Distributed trace, DB metrics, xác định đoạn chậm |
| Throughput một luồng thấp nhưng nhiều luồng cao | BDP/TCP window, congestion, CPU xử lý một flow | Kiểm tra TCP, socket buffer, công cụ và luồng tải |
| Throughput mọi luồng thấp và drop rate tăng | Link cap, shaping, lỗi kết nối | Xem CloudMonitor rate limit, link bandwidth, QoS |
| Chỉ chiều A → B chậm | Bất đối xứng route, policing hoặc tải hướng đó | Đo hai chiều, đối chiếu route và port |
| CEN có route nhưng TCP timeout | SG/NACL/firewall chặn hoặc route phản hồi thiếu | NIS Reachability Analyzer và data-plane test |
| VPN jitter cao vào giờ cao điểm | ISP congestion, tunnel quá tải, MTU/MSS | Đo cùng thời điểm, kiểm tra ISP và phương án dự phòng |
| Express Connect vẫn chậm | Điểm nghẽn ở CPE, VBR, TR hoặc backend | Đo từng segment, BGP, port utilization, MTU |
| Batch lâu hoàn thành | Link đang chia sẻ với API, window truyền ngắn, disk chậm | Lập lịch, rate limiting, chunk/resume, phân tách lưu lượng |
| Failover thành công nhưng p95 tăng | Đường dự phòng dài hơn hoặc có bandwidth thấp hơn | Kiểm tra đường dự phòng dưới tải gần thực tế |
| SLO API không đạt sau khi tăng băng thông | Chi phí RTT/call chain hoặc backend còn là nút thắt | Di chuyển cache/data, batch, async, profiling |
| DNS chỉ lỗi sau chuyển region | TTL/cache, record, private DNS, split-horizon | Kiểm tra resolver từng mạng và cơ chế refresh client |

### 11.3. Những sai lầm thường gặp

**Lấy băng thông mua làm throughput cam kết.** Link cap không bảo đảm một luồng TCP hay một ứng dụng đạt giá trị đó.

**Dùng một kết quả ping làm “độ trễ của cloud”.** Chỉ số cần có cặp nguồn/đích, thời điểm, công cụ, kiểu lưu lượng và thống kê phân vị.

**Tăng băng thông để sửa tất cả lỗi p99.** Nếu thời gian chờ chủ yếu đến từ RTT nối tiếp hoặc DB, tăng bandwidth ít hiệu quả.

**Cho rằng private network là zero-loss và đã mã hóa.** Phải đo packet loss, bảo vệ dữ liệu, quyền và thiết kế tuyến dự phòng.

**Đồng bộ giao dịch chặt qua các region xa mà không ngân sách latency.** Transaction có thể chịu nhiều round trip và tăng tail latency.

**Chỉ thử đường chính.** Dự phòng phải được kiểm tra dưới tải và trong điều kiện failover thật sự, không chỉ quan sát trạng thái “connected”.

**Dùng dữ liệu NIS tham khảo làm số đo ứng dụng.** NIS probe và chính ứng dụng có thể dùng nguồn/đích, tải và phân phối khác nhau.

**Bỏ qua giới hạn pháp lý khi dữ liệu qua biên giới.** Quy định lưu trú/chuyển dữ liệu và điều kiện sử dụng tuyến cần được kiểm chứng trước khi triển khai.

## 12. Bảo mật, tuân thủ và khả năng chịu lỗi xuyên vùng

### 12.1. Bảo mật khi thiết kế tuyến

- Tách **VPC và CIDR** hợp lý; tránh dải IP chồng lấn làm route mơ hồ. Nếu buộc chồng lấn, cần thiết kế NAT hoặc cơ chế truy cập dịch vụ riêng được hỗ trợ.
- Chỉ quảng bá/nhập **route cần thiết** trên TR/VBR/BGP; rà soát đường đi và đường trả về.
- Dùng security group, ACL và firewall theo nguyên tắc quyền tối thiểu; không mở toàn bộ mạng chỉ để làm phép đo.
- Áp dụng TLS/mTLS hoặc mã hóa phù hợp cho dữ liệu nhạy cảm, bất kể lưu lượng đi qua CEN hay Express Connect.
- Với ECS/ACK/OSS và dịch vụ khác, dùng RAM role và policy đúng phạm vi, quản lý bí mật, audit log.
- Tránh đặt DB, message broker hoặc admin endpoint trực tiếp lên Internet khi có lựa chọn truy cập riêng phù hợp.
- Khi vận chuyển dữ liệu ra khỏi vùng địa lý, xem lại chính sách bảo vệ dữ liệu, hợp đồng và yêu cầu pháp lý áp dụng. Không tự giả định mọi cặp region đều được phép.

### 12.2. RPO, RTO và thiết kế failover

**RPO (Recovery Point Objective)** là mức dữ liệu có thể mất tối đa, còn **RTO (Recovery Time Objective)** là thời gian khôi phục dịch vụ mục tiêu. Chúng liên quan nhưng không thể suy ra chỉ từ RTT hoặc link availability.

Để khôi phục qua region, cần xem:

1. Đường kết nối chính và dự phòng, route/BGP convergence, DNS/cache và thời gian chuyển lưu lượng.
2. Khả năng replica/backup đáp ứng RPO sau khi mạng bị nghẽn hoặc mất kết nối.
3. Backend, database, role, secret, chứng chỉ, DNS và CI/CD ở region đích đã sẵn sàng chưa.
4. Xử lý dữ liệu đang ghi, transaction, idempotency, webhook và replay queue.
5. Diễn tập failover/failback bằng số đo thực tế, tránh tuyên bố RTO dựa vào tài liệu cấu hình.

Một ứng dụng có kết nối CEN đa region vẫn có thể ngừng phục vụ nếu phụ thuộc một cơ sở dữ liệu duy nhất tại region bị lỗi. **Mạng kết nối được là điều kiện cần, chưa đủ cho disaster recovery.**

## 13. Tính chi phí kết nối xuyên khu vực

### 13.1. Các thành phần chi phí

Một ước lượng nên bao gồm:

~~~text
TCO kết nối trong kỳ
  = CEN/TR attachment và xử lý lưu lượng nội vùng (nếu áp dụng)
  + phí kết nối liên vùng / bandwidth plan / data transfer
  + VPN Gateway, Express Connect, carrier, VBR/ECR và thiết bị tại chỗ
  + NAT/GA/CDN/endpoint phụ trợ (nếu có)
  + phí data transfer của dịch vụ nguồn/đích được tính riêng (nếu có)
  + log, metric, lưu trữ telemetry, sao lưu/replication
  + vận hành, hỗ trợ, diễn tập phục hồi
~~~

Điều kiện tính phí phụ thuộc region, phương thức billing, loại kết nối và các dịch vụ có liên quan. Ví dụ, hai phương án có cùng **100 GB/ngày** nhưng một dùng bandwidth plan và một dùng pay-by-data-transfer sẽ có cấu trúc chi phí khác nhau. Không nên so sánh chỉ một dòng đơn giá.

### 13.2. Công thức dung lượng tháng

Nếu luồng thực tế truyền bình quân 50 GB/ngày:

~~~text
50 GB/ngày × 30 ngày = 1.500 GB/tháng (~1,5 TB thập phân)
~~~

Cần đếm thêm **chiều ngược lại, retransmission nếu cách tính phí liên quan, đồng bộ lại sau lỗi, backup/snapshot và peak bandwidth**. Nếu di chuyển dữ liệu sang region khác cho toàn bộ bản sao, có thể có phí truyền dữ liệu, phí lưu trữ và chi phí compute để xử lý bản sao.

### 13.3. Khi nào phương án đắt hơn lại hợp lý?

Đường chuyên dụng hoặc gói băng thông cao có thể hợp lý khi giá trị từ giảm lỗi, ổn định throughput và đáp ứng SLO vượt chi phí tăng thêm. Ngược lại, với công việc không gấp có thể dùng **batch vào giờ thấp điểm, nén dữ liệu, incremental sync, deduplication và queue** để giảm nhu cầu cấp băng thông lớn.

Trong quyết định cuối, trình bày ít nhất **ba phương án** cùng giả định về peak throughput, p95/p99, RPO/RTO, bảo mật và TCO, sau đó thử nghiệm phương án khả thi nhất.

## 14. Checklist kiến trúc và câu hỏi ôn tập

### 14.1. Checklist trước khi triển khai production

- [ ] Đã xác định đúng nguồn/đích, region, zone, tài khoản, mạng on-premises và ISP.
- [ ] Đã thu thập RPS, payload size, GB/ngày, burst, hướng lưu lượng và lịch batch.
- [ ] Đã xác định SLO ứng dụng theo p95/p99, chỉ số mạng và RPO/RTO.
- [ ] Đã có số đo baseline từ đúng host/ứng dụng và nhiều thời điểm, không chỉ NIS tham khảo.
- [ ] Đã tính BDP, throughput tối thiểu, thời gian truyền và headroom theo nhu cầu.
- [ ] Đã chọn CEN/TR, VPN, Express Connect, GA hoặc phương án khác theo **đúng loại luồng**.
- [ ] Đã kiểm chứng định tuyến hai chiều, CIDR, BGP, DNS, security group, NACL và MTU.
- [ ] Đã thử một và nhiều luồng TCP với phạm vi được phép, thử tải HTTP thực tế.
- [ ] Đã kiểm chứng cả chiều A → B và B → A, đặc biệt khi request/response bất đối xứng.
- [ ] Đã kiểm tra queue/replication lag và số lượt gọi đồng bộ xuyên region.
- [ ] Đã cấu hình CloudMonitor/NIS, telemetry host, application traces và cảnh báo có owner.
- [ ] Đã có kiểm thử failover đường dự phòng/region và bằng chứng đáp ứng RPO/RTO.
- [ ] Dữ liệu xuyên biên giới được đánh giá quyền, mã hóa và yêu cầu pháp lý.
- [ ] Có dự toán bandwidth plan/data transfer, kết nối hybrid, log và chi phí vận hành.
- [ ] Có runbook xử lý nghẽn, thay đổi route/bandwidth, rollback và người trực.

### 14.2. Câu hỏi tự đánh giá

1. Bandwidth khác throughput và goodput như thế nào?
2. Tại sao **RTT p50** thấp không đủ để bảo đảm **API p99** đạt yêu cầu?
3. Giải thích BDP với đường 100 Mbps, RTT 80 ms. Vì sao một luồng TCP có thể không lấp đầy đường?
4. Khi số liệu liên vùng NIS tốt nhưng Spring Boot phản hồi chậm, cần kiểm tra những tầng nào?
5. Vì sao CEN không thể loại bỏ hoàn toàn độ trễ do khoảng cách vật lý?
6. Express Connect và VPN khác nhau ở tính chất đường truyền và trách nhiệm đo đạc như thế nào?
7. Khi nhận 50 GB/ngày, sự khác nhau giữa đồng bộ đều trong 24 giờ và chạy batch một giờ ảnh hưởng bandwidth ra sao?
8. Nếu API gọi tuần tự nhiều dịch vụ ở region xa, cách cải thiện nào có thể hiệu quả hơn tăng bandwidth?
9. Khi failover sang đường dự phòng, tại sao phải đo lại p95/p99 và khả năng đáp ứng RPO?
10. Vì sao “Reachability Analyzer báo reachable” không chứng minh throughput hoặc độ trễ đạt mục tiêu?
11. Trong trường hợp response lớn B → A, cần giám sát những chỉ số nào của **chiều B → A**?
12. Những thành phần chi phí nào thường bị bỏ sót khi so sánh CEN/Express Connect/VPN?

**Gợi ý trả lời:** (1) Bandwidth là năng lực/giới hạn đường truyền, throughput là tốc độ thực tế, goodput là dữ liệu hữu ích. (2) Tail latency còn chịu jitter, loss, timeout, backend và chuỗi API. (3) BDP bằng 1 MB thập phân, có thể cần lượng dữ liệu “in flight” tương ứng để sử dụng hết đường. (4) TCP, TLS, trace, queue, DB, CPU và cấu hình. (5) Tín hiệu vẫn phải đi qua khoảng cách thực; CEN không phải phép tăng tốc WAN vượt ràng buộc vật lý. (6) Express Connect dùng kết nối riêng qua nhà mạng, VPN đi qua mạng nền như Internet và mã hóa tunnel; cả hai cần kiểm thử từ đầu đến cuối. (7) Trung bình khoảng 4,63 Mbps, nhưng một giờ cần tối thiểu khoảng 111 Mbps lý tưởng. (8) Cache, batch, aggregate, bất đồng bộ hoặc đặt dữ liệu gần app. (9) Đường dự phòng có thể có latency, bandwidth và giới hạn khác, dẫn tới lag và SLO mới. (10) Công cụ kiểm tra cấu hình, không gửi gói đo data plane. (11) Peak bandwidth, drop, retransmission, RTT, throughput/goodput và response latency. (12) TR attachment, xử lý nội vùng, phí liên vùng, carrier, VBR, backup/replication, observability và vận hành.

## 15. Tài liệu Alibaba Cloud tham khảo

Khi thiết kế hệ thống thật, đối chiếu tài liệu và khả năng sản phẩm mới nhất tại đúng region:

- [Cloud Enterprise Network: What is CEN?](https://www.alibabacloud.com/help/en/cen/product-overview/what-is-cen/) — phạm vi mạng riêng, Transit Router và độ trễ chịu giới hạn khoảng cách.
- [CEN: Inter-region connections](https://www.alibabacloud.com/help/en/cen/user-guide/manage-inter-region-connections) — tạo kết nối, bandwidth plan/pay-by-data-transfer, line type và điều kiện hỗ trợ.
- [CEN: Transit routers](https://www.alibabacloud.com/help/en/cen/user-guide/transit-routers) — cách kết nối VPC/VBR/VPN và điều phối định tuyến.
- [CEN: Billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules) — đối chiếu chính sách phí hiện hành.
- [NIS: Cloud Network Inter-Access Performance Monitoring](https://www.alibabacloud.com/help/en/nis/user-guide/cloud-network-mutual-access-performance-observation) — số đo latency tham khảo giữa zone/region và Gold/Platinum.
- [NIS: Reachability Analyzer](https://www.alibabacloud.com/help/en/nis/work-with-reachability-analyzer) — phân tích cấu hình đường đi, khác phép đo data plane.
- [Express Connect: What is Express Connect?](https://www.alibabacloud.com/help/en/express-connect/product-overview/what-is-express-connect/) — kết nối trung tâm dữ liệu và mạng riêng Alibaba Cloud.
- [Global Accelerator: What is GA?](https://www.alibabacloud.com/help/en/ga/product-overview/what-is-global-accelerator/) — tối ưu truy cập người dùng tới dịch vụ ở khu vực khác.
- [CEN: Monitoring and logging](https://www.alibabacloud.com/help/en/cen/security-and-compliance/monitoring-and-logging) — theo dõi CEN, NIS, CloudMonitor và cảnh báo.

**Đánh giá kết nối xuyên khu vực** phải dựa trên phép đo từ đúng luồng nghiệp vụ, trong cả điều kiện bình thường và cao điểm. Việc kết hợp thiết kế CEN/Express Connect/VPN phù hợp, tối ưu cách Spring Boot trao đổi dữ liệu, bảo vệ quyền truy cập và quan sát hệ thống giúp đạt mục tiêu độ trễ, băng thông, khả dụng và chi phí trên Alibaba Cloud.
