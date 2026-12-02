# Ước lượng băng thông và chi phí truyền dữ liệu trong VPC trên Alibaba Cloud

Khi triển khai ứng dụng trên Alibaba Cloud, một hệ thống hoạt động tốt trong môi trường thử nghiệm vẫn có thể nghẽn mạng hoặc tạo hóa đơn lớn khi có người dùng thực. Hai câu hỏi phải được trả lời trước khi đưa dịch vụ vào production là: **cần bao nhiêu băng thông ở thời điểm cao điểm?** và **lưu lượng sẽ đi qua sản phẩm nào, được tính phí ở đâu?**

Bài học thuộc chương **Nền tảng mạng VPC** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Kiến thức áp dụng cho ứng dụng chạy trên ECS, ACK/container, Function Compute, kết nối RDS và OSS, phân phối lưu lượng qua load balancer, truy cập Internet bằng NAT Gateway hoặc EIP, kết nối nhiều VPC/region qua VPC peering hoặc Cloud Enterprise Network (CEN). Một phương án hợp lý phải đồng thời đáp ứng hiệu năng, khả năng mở rộng, giám sát, phân quyền mạng và kiểm soát chi phí.

> **Phạm vi:** bài tập trung vào dự toán kỹ thuật và các **thành phần tính phí**, không coi mức giá giả định là bảng giá Alibaba Cloud. Giá, giới hạn, chính sách miễn phí, loại dịch vụ và region có thể thay đổi; luôn xác minh tại trang billing/pricing và trang tạo sản phẩm của đúng tài khoản, region trước khi phê duyệt ngân sách.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **băng thông (Mbps/Gbps)**, **lưu lượng dữ liệu (GB/TB)**, **PPS**, độ trễ và số kết nối đồng thời; chuyển đổi đúng đơn vị.
2. Lập sơ đồ các luồng dữ liệu và xác định lưu lượng **nội bộ cùng region**, **qua VPC**, **liên region** và **ra/vào Internet**.
3. Ước lượng băng thông trung bình, băng thông đỉnh, hệ số an toàn, dữ liệu truyền mỗi tháng từ dự báo tải hoặc số liệu đo.
4. Liệt kê các lớp phí của **EIP, Internet NAT Gateway, ALB, CEN, VPC peering, OSS và VPC Flow Logs** mà không cộng trùng cùng một khoản.
5. Biến dự báo thành bảng dự toán có công thức, giả định và ngưỡng cảnh báo; kiểm chứng lại bằng CloudMonitor, flow logs và hóa đơn thực tế.

## 2. VPC là mạng riêng; phí không chỉ phát sinh từ VPC

**Virtual Private Cloud (VPC)** là mạng logic cô lập trong một region. VPC chứa các **vSwitch** theo zone, route table, security group, network ACL và tài nguyên sử dụng private IP. Việc tạo VPC, vSwitch và nhiều thành phần mạng nền tảng có thể miễn phí, nhưng **dịch vụ chạy bên trong VPC** vẫn có bảng giá riêng.

~~~mermaid
flowchart TB
    subgraph Region["Region: ap-southeast-1 (Singapore)"]
      subgraph VPC["VPC orders-prod"]
        LB["ALB public"]
        APP["ECS / ACK API"]
        DB["RDS private"]
        NAT["Internet NAT Gateway + EIP"]
        APP -->|"private traffic"| DB
        LB -->|"private traffic"| APP
        APP -->|"SNAT outbound"| NAT
      end
      OSS["OSS: internal endpoint"]
      APP -->|"same-region internal"| OSS
    end
    USER["Người dùng Internet"] -->|"HTTPS"| LB
    NAT -->|"Internet outbound"| EXT["API bên thứ ba"]
    APP -.->|"VPC peering / CEN"| REM["VPC ở region khác"]
~~~

Trong mô hình này, một request có thể:

- Đi qua **public ALB**: ALB có phí instance/LCU; lưu lượng ra Internet có thể tạo phí EIP đi kèm.
- Đi từ **API đến RDS** qua private IP: truyền dữ liệu nội vùng qua mạng nội bộ thường không có phí truyền dữ liệu riêng, nhưng **ECS, RDS** vẫn có phí tính toán, lưu trữ và I/O theo dịch vụ.
- Đi từ **ECS đến OSS** bằng **internal endpoint cùng region**: không có phí lưu lượng OSS ra Internet, nhưng vẫn có thể có phí lưu trữ và request OSS.
- Đi qua **NAT Gateway đến API bên ngoài**: có phí NAT Gateway và phí Internet outbound của EIP gắn với NAT.
- Đi đến **VPC khác region**: có thể phát sinh phí CDT/liên vùng cùng các phí kết nối, xử lý lưu lượng tùy tuyến VPC peering hay CEN.

**Không có một quy tắc duy nhất kiểu “mọi byte đi trong VPC đều miễn phí”**. Phí phụ thuộc **đường đi thực tế** và **sản phẩm xử lý lưu lượng**.

## 3. Phân biệt dung lượng truyền và tốc độ truyền

| Đại lượng | Đơn vị | Phản ánh điều gì? | Dùng để |
| --- | --- | --- | --- |
| **Bandwidth / Throughput** | Mbps, Gbps | Số bit truyền trong một giây | Chọn giới hạn EIP, instance ECS, cổng và kết nối liên vùng |
| **Data transfer volume** | GB, TB/tháng | Tổng số byte truyền trong kỳ | Dự toán pay-by-data-transfer, lưu lượng CEN, OSS |
| **Packet rate** | PPS (packets/second) | Số gói/giây | Xác định nghẽn khi gói tin nhỏ, nhiều kết nối |
| **New connections** | Kết nối/giây | Số phiên mới phát sinh | Ước lượng NAT/ALB và thiết bị trung gian |
| **Concurrent connections** | Số kết nối đồng thời | Phiên đang mở tại một thời điểm | Đánh giá bảng trạng thái kết nối, LCU |
| **Latency** | ms | Thời gian di chuyển và xử lý | Đánh giá trải nghiệm, timeout, kiến trúc liên zone/region |

**Bit khác Byte:** 1 Byte = 8 bit; 100 Mbps là **100 megabit/giây**, không phải 100 megabyte/giây. Nếu truyền liên tục ở 100 Mbps trong điều kiện lý tưởng, tối đa khoảng 12,5 MB/giây hoặc **45 GB/giờ** theo đơn vị thập phân, trước khi trừ overhead và giới hạn của hệ thống.

**GB khác GiB:**

- 1 GB (decimal) = 1.000.000.000 Byte; 1 MB = 1.000.000 Byte.
- 1 GiB (binary) = 1.073.741.824 Byte; 1 MiB = 1.048.576 Byte.
- Một số dịch vụ ghi GB nhưng định nghĩa theo 2^30 Byte. Chẳng hạn tài liệu NAT Gateway mô tả 1 GB lưu lượng xử lý tương đương 2^30 Byte khi tính CU. **Dùng đúng quy ước do từng trang billing công bố**; tránh trộn GB và GiB trong phép tính đối chiếu hóa đơn.

### 3.1 Công thức quy đổi cơ bản

Với quy ước thập phân, sử dụng:

~~~text
Dung_lượng_GB = Tổng_byte / 1_000_000_000

Mbps_trung_bình = Tổng_GB × 8_000 / Tổng_giây

Tổng_GB = Mbps_trung_bình × Tổng_giây / 8_000

GB_một_ngày nếu truyền liên tục ở B Mbps = B × 86_400 / 8_000
~~~

Ví dụ **200 GB dữ liệu gửi ra ngoài trong 24 giờ**:

~~~text
200 GB/ngày × 8_000 / 86_400 giây
≈ 18,52 Mbps trung bình
~~~

Tốc độ **trung bình 18,52 Mbps không có nghĩa cổng 20 Mbps là đủ**: traffic có thể tập trung mạnh vào một giờ, một phút hoặc vài giây. Băng thông đỉnh và mức độ chịu nghẽn mới quyết định cấu hình thực tế.

### 3.2 Ứng dụng payload khác lưu lượng trên đường truyền

Số byte trong business payload có thể khác số byte mà network interface đo được do HTTP/TLS/TCP/IP headers, handshake, keep-alive, retry, retransmission, health checks và log/metadata. Với video, ảnh, tệp nén hoặc gói tin rất nhỏ, tỷ lệ overhead khác nhau. Vì vậy:

1. Dự toán sơ bộ từ **business volume** (số request, kích thước request/response, lượng đồng bộ).
2. Bổ sung hệ số cho **overhead và retry** dựa trên số liệu thật hoặc giả định có ghi rõ.
3. Đối chiếu với **metrics của chính tài nguyên bị tính phí**, chẳng hạn EIP InternetOut, NAT processed traffic, ALB LCU hoặc CEN transit router traffic, vì mỗi sản phẩm có quy tắc metering riêng.

## 4. Phân loại đường đi để xác định phí

| Luồng dữ liệu | Ví dụ | Phí truyền dữ liệu cần xem | Phí khác có thể phát sinh |
| --- | --- | --- | --- |
| Cùng VPC, cùng region qua private network | ECS ↔ ECS, ECS → RDS | Thường **không thu phí truyền nội vùng riêng** | ECS/RDS, hạn mức và hiệu năng instance |
| Khác zone, cùng region, qua mạng nội bộ | ECS zone A → ECS zone B | ECS nội vùng thường không tính riêng phí data transfer | Giới hạn băng thông cross-zone theo instance; các dịch vụ trung gian |
| ECS → OSS cùng region, internal endpoint | ECS đọc object OSS | Không có phí **OSS outbound Internet** | OSS request, lưu trữ, xử lý dữ liệu |
| ECS → OSS qua public endpoint | ECS tải object qua Internet | Kiểm tra phí **OSS outbound Internet** và tuyến mạng | OSS request, egress của các dịch vụ khác nếu có |
| VPC peering **cùng region** | VPC A ↔ VPC B | Tạo và dùng peering cùng region **miễn phí** theo chính sách VPC hiện hành | Phí dịch vụ nguồn/đích |
| VPC peering **khác region** | Singapore ↔ Tokyo | **CDT** tính theo lưu lượng **outbound** mỗi region | Phí dịch vụ nguồn/đích |
| CEN Enterprise Edition Transit Router | Nhiều VPC/region | Phí connection theo thời gian, phí data processing theo GB, và liên region theo traffic/bandwidth | Các tài nguyên kết nối riêng |
| EIP pay-by-data-transfer | ECS trả kết quả cho người dùng Internet | Tính **Internet outbound GB**; inbound thường miễn phí | EIP configuration/public IP retention fee nếu áp dụng |
| EIP pay-by-bandwidth | Cổng có bandwidth đặt trước | Tính theo **băng thông đặt cấu hình** và thời gian thay vì GB thực tế | Phí EIP có thể có theo hợp đồng/chế độ |
| Internet NAT Gateway + EIP | Workload private gọi API bên ngoài | NAT instance + **NAT CU cho lưu lượng xử lý** + **EIP outbound** | Các phí sản phẩm khác trên tuyến |
| Public ALB | Client Internet → ALB → ECS | ALB instance + LCU + EIP/public Internet outbound | ECS, CDN/WAF nếu sử dụng |
| VPC Flow Logs / Traffic Mirroring | Quan sát lưu lượng ENI | Phí tạo log, lưu trữ/phân tích log hoặc mirror session/traffic | Simple Log Service, công cụ phân tích |

**Ba điểm dễ nhầm:**

1. **VPC peering cùng region** và **CEN Enterprise Edition** là **hai sản phẩm khác nhau**. Peering cùng region miễn phí, còn CEN Enterprise Edition transit router có thể thu phí connection và xử lý lưu lượng ngay cả khi các VPC ở cùng region.
2. **Internet inbound** miễn phí trong chế độ EIP trả theo lưu lượng không đồng nghĩa **mọi byte đi vào NAT** đều miễn phí: NAT tính trên lưu lượng xử lý theo cơ chế CU, gồm cả chiều vào và ra.
3. **Private IP/internal endpoint** giúp tránh một số khoản Internet traffic, nhưng luồng đi qua ALB, NAT, CEN hoặc sản phẩm khác vẫn có thể tạo phí theo cơ chế riêng.

## 5. Quy trình ước lượng băng thông từ tải ứng dụng

Một phép tính đáng tin cậy bắt đầu từ **danh sách luồng** thay vì lấy một con số Mbps chung cho toàn VPC.

### Bước 1 — Lập ma trận traffic

Ghi các trường sau cho từng luồng:

| Trường | Mục đích |
| --- | --- |
| Source / destination | Dịch vụ gửi và nhận, VPC, account, region, zone |
| Endpoint / path | Private IP, internal endpoint, public EIP, NAT, ALB, peering, CEN |
| Hướng dữ liệu | Outbound và inbound tách biệt, đặc biệt khi billing chỉ thu một chiều |
| Workload driver | Request/giây, số object, kích thước tệp, số lần replication |
| Average payload | Kích thước request và response, nén hoặc cache hit |
| Peak shape | Hệ số đỉnh/average, giờ cao điểm, burst ngắn |
| Growth | Tốc độ tăng trưởng người dùng, request, dữ liệu |
| Billing meter | GB outbound, Mbps đặt cấu hình, NAT CU, ALB LCU, giờ kết nối |
| Evidence | CloudMonitor metric, traffic log, bill item, số liệu ứng dụng |

Không nhân đôi toàn bộ traffic theo số node: cân nhắc **load balancing** chia tải, **fan-out** có thể nhân traffic, **replication** có thể tạo thêm luồng.

### Bước 2 — Tính volume theo tác vụ

Giả sử API có **1.000.000 request/ngày**, kích thước response trả về người dùng trung bình **200 KB** (quy ước KB = 1.000 Byte), response chưa kể protocol overhead.

~~~text
Internet outbound mỗi ngày
 = 1_000_000 request/ngày × 200 KB/request
 = 200_000_000 KB/ngày
 = 200 GB/ngày

Internet outbound 30 ngày
 = 200 × 30 = 6_000 GB ≈ 6 TB (decimal)
~~~

Nếu mỗi request upload trung bình 1 KB thì inbound ứng dụng là **1 GB/ngày**; con số đó không tự bù trừ vào outbound 200 GB khi tính phí EIP theo lưu lượng ra Internet. Nếu CDN cache 70% response, chỉ 30% request phải đi về origin, **nhưng cần tính thêm phí CDN và origin theo sản phẩm thực tế**.

### Bước 3 — Từ volume suy ra bandwidth

~~~text
Average Mbps = 200 × 8_000 / 86_400 ≈ 18,52 Mbps

Peak Mbps giả định = Average Mbps × 8
                   ≈ 148,15 Mbps

Mbps cần dự phòng = Peak Mbps × 1,25
                  ≈ 185,19 Mbps
~~~

Trong ví dụ này, có thể **đánh giá cấu hình khoảng 200 Mbps như một điểm khởi đầu** cho đường outbound, nếu tài nguyên và chế độ billing cho phép. **Hệ số đỉnh 8** và **headroom 25%** chỉ là **giả định bài tập**, cần hiệu chỉnh theo số liệu P95/P99, đỉnh thực tế và khả năng chịu gián đoạn. Không thể bảo đảm throughput 200 Mbps chỉ bằng việc nhập con số 200: phải kiểm tra giới hạn instance ECS, EIP, NAT, ALB, route và đối tác nhận dữ liệu.

### Bước 4 — Đối chiếu các nút nghẽn của cả tuyến

**Thông lượng ứng dụng bị giới hạn bởi điểm yếu nhất trên đường truyền**:

~~~text
Throughput thực tế ≤ min(
    giới hạn phía gửi,
    ECS network baseline/burst,
    PPS và số kết nối,
    NAT / ALB / EIP / route,
    liên vùng nếu có,
    giới hạn phía nhận,
    điều kiện mạng thực tế
)
~~~

- ECS có giới hạn **network baseline/burst bandwidth** và PPS tùy instance type; tổng nhiều ENI vẫn chịu giới hạn của instance.
- Một gói tin nhỏ tạo nhiều PPS hơn so với cùng dung lượng gửi bằng gói lớn. Dịch vụ có nhiều request nhỏ có thể bị giới hạn bởi PPS/kết nối **trước khi** đạt trần Mbps.
- Cross-zone có thể có đặc tính băng thông khác với cùng zone; cross-region tăng latency và chịu thêm hạn mức kết nối.
- Độ trễ lớn, TCP window, số stream, giới hạn kết nối, retry và xử lý ở ứng dụng có thể làm throughput thực tế thấp hơn dự toán danh nghĩa.

### Bước 5 — Dự báo tăng trưởng và tình huống xấu

Tối thiểu lập ba kịch bản:

| Kịch bản | Mức tải | Việc cần tính |
| --- | --- | --- |
| **Base** | Lượng traffic bình quân hiện tại | Phí hằng tháng và băng thông giờ thông thường |
| **Peak** | Giờ cao điểm, chiến dịch, batch/sync | Mbps/PPS/connection đỉnh và rủi ro throttle |
| **Growth** | Lưu lượng 1,5× hoặc 2× trong tương lai | Mức phí mới, giới hạn, thời điểm cần scale |

Khi đặt tỷ lệ tăng trưởng, nêu rõ đây là giả định của doanh nghiệp. **Không dùng trung bình tháng để thay thế phép đo peak một phút hoặc vài giây.**

## 6. Mô hình chi phí: từ luồng dữ liệu đến dòng hóa đơn

### 6.1 EIP và đường ra Internet

Với **EIP pay-by-data-transfer**, phí lưu lượng cơ bản thường dựa trên **GB outbound**, còn inbound miễn phí. Giá có thể phụ thuộc region, tuyến, CDT, cấp đường truyền và gói ưu đãi. EIP còn có thể có **phí giữ/cấu hình địa chỉ** tùy trạng thái sử dụng và chế độ mua.

~~~text
EIP_pay_by_traffic
  = Internet_outbound_GB × Giá_EIP_outbound_USD_per_GB
  + Phí_EIP_khác_nếu_có

EIP_pay_by_bandwidth
  = Bandwidth_đã_đặt × Đơn_giá_bandwidth × Thời_gian_tính_phí
  + Phí_EIP_khác_nếu_có
~~~

**Pay-by-data-transfer:** hợp lý để xem xét khi traffic dao động mạnh; mức peak bandwidth đặt trên EIP là **giới hạn**, không phải cam kết luôn đạt được throughput đó. **Pay-by-bandwidth:** phù hợp khi nhu cầu ổn định hoặc yêu cầu bandwidth được bảo đảm theo quy tắc sản phẩm; chi phí có thể tiếp tục phát sinh khi lưu lượng thực tế thấp.

Ví dụ **giả định hoàn toàn để luyện tính**, không phải báo giá:

~~~text
Internet outbound = 6_000 GB/tháng
Giá minh họa    = 0,05 USD/GB

Chi phí volume minh họa = 6_000 × 0,05 = 300 USD/tháng
                         (chưa gồm phí EIP, ALB, NAT, tax, discount)
~~~

Không áp trực tiếp mức 0,05 USD/GB vào báo giá thật. Với pay-by-bandwidth, cần lấy **giá theo Mbps và kỳ thanh toán** của region rồi tính độc lập để so sánh; việc so sánh cũng phải xét khả năng bảo đảm băng thông.

### 6.2 Internet NAT Gateway: ba lớp phí có thể xuất hiện

Internet NAT Gateway làm SNAT/DNAT cho workload cần kết nối qua public network. Mô hình mới của NAT Gateway tính **instance fee theo giờ** và **capacity unit (CU) fee theo lưu lượng xử lý**, trong khi **EIP gắn NAT được thanh toán riêng**.

~~~text
NAT_total
  = NAT_instance_hours × NAT_instance_rate_USD_per_hour
  + Tổng_NAT_processed_GB × NAT_CU_rate_USD_per_CU
  + EIP_Internet_outbound_GB × EIP_rate_USD_per_GB
  + Phí_EIP_khác_nếu_có
~~~

Theo chính sách hiện hành, thành phần CU được xác định theo **lưu lượng vào + ra xử lý qua NAT**, quy đổi GB theo tài liệu; không lấy duy nhất outbound Internet để ước lượng CU. Ví dụ một NAT xử lý **300 GB outbound** và **150 GB inbound** trong tháng thì lưu lượng xử lý dùng để ước lượng là **450 GB**, trong khi chiều outbound qua EIP chỉ là **300 GB**. Hai khoản tính phí khác nhau này **không phải lỗi “bị tính phí hai lần”**: NAT xử lý kết nối còn EIP cung cấp đường Internet. Cần bảo đảm loại NAT và chính sách DR lựa chọn đúng với bảng giá đang áp dụng.

Lưu ý: nếu ECS đã có EIP riêng hoặc public IP và route thực tế đi trực tiếp, lưu lượng có thể **không đi qua** SNAT của NAT Gateway. Chỉ đưa vào dự toán NAT các luồng thực sự đi qua NAT.

### 6.3 Application Load Balancer (ALB)

ALB public tính các thành phần phổ biến: **instance fee**, **load balancer capacity unit (LCU)** và **Internet outbound qua EIP**. ALB private vẫn có thể có instance + LCU dù không thu Internet transfer như ALB public.

~~~text
ALB_total
  = Σ(phí_instance_theo_giờ)
  + Σ(LCU_từng_giờ × Giá_LCU)
  + Internet_outbound_via_EIP × Giá_EIP
~~~

Một LCU của ALB được tính theo **giá trị lớn nhất** trong bốn chiều của giờ billing: kết nối mới/giây, kết nối đồng thời, lưu lượng xử lý và rule evaluations. Không đơn giản lấy GB Internet chia cho dung lượng và cũng không cộng bốn chiều LCU với nhau. Tải nhiều connection nhỏ hoặc nhiều rule có thể tốn LCU dù throughput không cao.

### 6.4 VPC peering và CEN

**VPC peering cùng region:** theo billing hiện hành, tạo và sử dụng peering được miễn phí ngay cả khác account, nhưng các tài nguyên hai đầu vẫn có phí riêng.

**VPC peering khác region:** lưu lượng outbound qua peering bị tính phí theo **Cloud Data Transfer (CDT)**, phân theo region/service level. Khi traffic hai chiều, cần dự toán **outbound phát sinh tại từng phía**.

**CEN Enterprise Edition Transit Router:** phí gồm:

- **Connection fee:** số attachment/connection × giờ tồn tại.
- **Data processing fee:** GB đi vào transit router theo chính sách tính phí; nếu nhiều transit router tham gia đường đi, xem metering ở mỗi router.
- **Inter-region fee:** chọn **pay-by-data-transfer** qua CDT hoặc **bandwidth package** với Mbps đã phân bổ và thời hạn mua, tùy chế độ được hỗ trợ.

~~~text
CEN_connection = Σ(attachment_count × billable_hours × rate_per_hour)

CEN_processing = Σ(processed_inbound_GB_at_TR × rate_per_GB)

CEN_inter_region_data
  = Σ(outbound_GB_per_region × CDT_rate_by_region_and_service_level)

Hoặc: CEN_inter_region_bandwidth
  = Bandwidth_package / allocated_bandwidth_cost (theo hợp đồng)
~~~

Không cộng **cả phí pay-by-traffic và phí bandwidth package** cho cùng một kết nối ở cùng lựa chọn billing. Lấy cấu hình kết nối thực tế để xác định cách tính. CEN và VPC peering đáp ứng các nhu cầu mạng khác nhau; **so sánh chức năng, độ phức tạp vận hành và chi phí tổng**, không chỉ đơn giá GB.

### 6.5 OSS, logs và các dịch vụ liên quan

- **OSS:** cùng region qua internal endpoint không bị tính **OSS outbound Internet traffic**; vẫn tính storage, requests và các chức năng được bật. Download qua public endpoint, CDN origin hoặc cross-region replication có các dòng phí riêng.
- **VPC Flow Logs:** có thể phát sinh phí tạo log, Simple Log Service (SLS) và NIS Traffic Analyzer tùy đích lưu/giám sát. Dữ liệu log được tạo tăng theo traffic và số interface nên cần ngân sách log.
- **Traffic Mirroring:** có thể tính theo số mirror source/giờ và dung lượng traffic xử lý, tùy chính sách miễn phí ở thời điểm sử dụng.
- **VPN Gateway, Express Connect, Cloud Firewall, CDN, WAF và các dịch vụ tích hợp:** nếu thực sự nằm trên tuyến lưu lượng, phải thêm mục phí tương ứng; không suy từ giá VPC hoặc EIP.

## 7. Ví dụ tổng hợp: ngân sách mạng cho ứng dụng orders

Một hệ thống **orders** chạy tại **Singapore (ap-southeast-1)** với 1 ALB public, 3 ECS API, 1 RDS private, 1 OSS bucket cùng region, 1 Internet NAT Gateway phục vụ outbound đến API bên thứ ba, và VPC peering từ Singapore tới một VPC tại Tokyo. Các volume dưới đây là **giả định một tháng 30 ngày**, không phản ánh công suất hoặc giá mặc định của Alibaba Cloud.

| Mã luồng | Source → Destination | Volume tháng | Đường đi | Nhóm phí cần đưa vào bảng |
| --- | --- | ---: | --- | --- |
| F1 | API → Người dùng Internet | **6.000 GB outbound** | Public ALB → EIP | ALB instance, LCU, EIP Internet outbound |
| F2 | ECS API ↔ RDS | **3.600 GB tổng hai chiều** | Private IP cùng region | Không thêm phí ECS internal transfer riêng; ECS/RDS có phí riêng |
| F3 | ECS → OSS | **3.000 GB đọc object** | Internal OSS endpoint cùng region | Không có OSS Internet outbound; kiểm tra OSS request/storage |
| F4 | ECS → Internet API đối tác | **300 GB outbound + 150 GB inbound** | Internet NAT → EIP | NAT hours + **450 GB processed CU** + **300 GB EIP outbound** |
| F5 | VPC Singapore → VPC Tokyo | **300 GB outbound** | Inter-region VPC peering | CDT inter-region outbound; không cộng CEN vì không đi qua CEN |
| F6 | Các ECS/ENI → SLS | **20 GB log/tháng** | VPC Flow Logs | Phí tạo log, ingestion/storage SLS theo gói và chính sách |

### 7.1 Bảng tính theo biến đơn giá

Đặt các đơn giá được tra tại trang billing của đúng tài khoản:

| Biến | Đơn vị và nghĩa |
| --- | --- |
| P_eip_alb | USD/GB outbound của EIP gắn ALB |
| P_eip_nat | USD/GB outbound của EIP gắn NAT |
| P_nat_hour | USD/giờ NAT instance |
| P_nat_cu | USD/CU xử lý NAT |
| P_alb_hour | USD/giờ ALB instance |
| P_alb_lcu | USD/LCU/giờ |
| P_cdt_sg_jp | USD/GB outbound CDT Singapore → Tokyo, service level đã chọn |
| P_flowlog, P_sls | Đơn giá log phù hợp sau các khoản miễn trừ/gói |

~~~text
Chi_phí_EIP_ALB = 6_000 × P_eip_alb + EIP_misc_ALB

Chi_phí_ALB    = 720 × P_alb_hour
                + Σ_t(LCU_t × P_alb_lcu)

Chi_phí_NAT    = 720 × P_nat_hour
                + 450 × P_nat_cu
                + 300 × P_eip_nat
                + EIP_misc_NAT

Chi_phí_peering_liên_vùng = 300 × P_cdt_sg_jp

Chi_phí_log    = Billable_flowlog_GB × P_flowlog
                + Billable_SLS_units × P_sls

Tổng_ước_lượng = Chi_phí_EIP_ALB + Chi_phí_ALB
                + Chi_phí_NAT + Chi_phí_peering_liên_vùng
                + Chi_phí_log
                + Phí_OSS_request/storage_và_dịch_vụ_khác
~~~

**Quan trọng:** 720 giờ ở đây chỉ đúng với 30 ngày vận hành liên tục, mỗi ngày 24 giờ. Nếu tài nguyên dừng/tạo giữa giờ, hãy làm tròn theo **billing cycle cụ thể** của sản phẩm. Trường LCU cần tính **từng giờ** từ metrics, không thể suy chính xác chỉ từ 6.000 GB outbound. Nếu CDN, WAF hay bandwidth plan được bật, phải thay đổi bảng dự toán phù hợp để không bỏ sót hoặc tính trùng.

### 7.2 Kiểm tra double counting

Với F1, **6.000 GB là một nguồn egress qua EIP gắn ALB**; không cộng thêm 6.000 GB vào một EIP ECS không tham gia đường đi. Với F4, **450 GB** là traffic NAT xử lý (cả hai chiều) còn **300 GB** là outbound Internet qua EIP; đây là **hai đơn vị billing khác nhau** cần đi vào hai hàng chi phí. Với F5, vì dùng **VPC peering**, không thêm **CEN attachment/processing fee**. Với F3, nếu SDK truy cập đúng **internal OSS endpoint cùng region**, không lập một hàng OSS Internet egress 3.000 GB.

## 8. Đo lưu lượng thực và đối chiếu dự toán

Việc ước lượng bằng số request chỉ là khởi điểm. Trước production, cần đo theo **cùng lớp mạng và cùng kỳ billing** đang định thanh toán.

| Nguồn dữ liệu | Quan sát | Công dụng |
| --- | --- | --- |
| **CloudMonitor ECS** | Network in/out rate, packets/s, CPU, connection hoặc metric hỗ trợ theo instance | Tìm nút nghẽn ở máy chủ, đỉnh tải trong giờ |
| **CloudMonitor EIP** | Internet inbound/outbound bandwidth và transfer volume | So sánh volume tính phí Internet |
| **NAT Gateway metrics/CU** | Lưu lượng xử lý, số kết nối, CU theo thời gian | Dự toán instance/CU và phân biệt với EIP |
| **ALB metrics / LCU** | New connections, concurrent, throughput, rule evaluations | Xác định chiều nào quyết định LCU |
| **CEN / CDT metrics** | Traffic trên attachment, transit router, liên vùng | Kiểm tra region nguồn và hướng outbound |
| **VPC Flow Logs** | Dòng IP, port, action, bytes/packets được ghi nhận | Xác định “ai nói chuyện với ai”, tìm lưu lượng bất thường |
| **Billing/Cost Management** | Usage quantity, product, billable item, region, ngày/giờ | So khớp phí dự báo và hóa đơn thực |
| **Logs ứng dụng** | RPS, kích thước response, retry, cache hit, replication | Giải thích vì sao traffic cao hoặc thấp hơn dự kiến |

**Quy trình đối chiếu khuyến nghị:**

1. Thu thập tối thiểu một chu kỳ tải đủ đại diện, bao gồm giờ cao điểm và job nền; với hệ thống theo mùa vụ, cần nhiều kỳ đo hơn.
2. Tách **inbound / outbound**, **public / private**, **same-region / inter-region**, **từng account / region / sản phẩm**.
3. Xem xu hướng 1 phút, 5 phút, giờ và tháng; tính median, P95/P99 và peak, cùng thời điểm tăng đột biến.
4. Kiểm tra sự kiện gây khác biệt: retry loop, cache miss, batch export, đồng bộ lặp, health check, truyền giữa hai public EIP dù tài nguyên trong cùng vùng.
5. Đối chiếu usage quantity trong bill với các metric; làm rõ chênh lệch đơn vị GB/GiB, phí fixed-hour, miễn phí, discount và thời gian ghi nhận.
6. Ghi lại giả định đã đổi và cập nhật forecast; tạo cảnh báo khi traffic hoặc cost tăng vượt ngưỡng có lý do.

**Flow Logs không phải công cụ đo miễn phí vô hạn.** Chỉ bật phạm vi, lưu trữ, thời hạn giữ và đích phân tích cần thiết để tránh chi phí telemetry tăng cùng traffic.

## 9. Tối ưu băng thông và chi phí một cách an toàn

### 9.1 Giữ traffic nội vùng khi hợp lý

- Đặt những dịch vụ cần giao tiếp thường xuyên trong **cùng region**, sử dụng **private IP và internal endpoint** khi sản phẩm hỗ trợ.
- Với OSS, ứng dụng ECS/ACK/Function Compute cùng region nên dùng **OSS internal endpoint** phù hợp thay cho public endpoint, qua đó tránh phí OSS Internet outbound.
- Khi các VPC cùng region cần kết nối đơn giản, đánh giá **VPC peering**; nếu cần nhiều mạng, quản trị tuyến tập trung và chính sách phức tạp, đánh giá CEN cùng chi phí attachment/processing.
- **Không tập trung mọi thành phần vào một zone chỉ để tiết kiệm mạng** nếu yêu cầu HA cần nhiều zone. Dự toán cả hiệu năng cross-zone, availability và chi phí khi có sự cố.

### 9.2 Giảm byte phải truyền

- Gzip/Brotli hoặc định dạng nhị phân phù hợp với dữ liệu dạng văn bản; kiểm tra mức nén, CPU và độ trễ.
- Dùng cache ở app/CDN khi phù hợp với chính sách dữ liệu; **tính cả CDN egress/origin fees**.
- Phân trang và trường dữ liệu chọn lọc trong API; tránh trả response lớn khi client chỉ dùng một phần.
- Gom batch nhỏ hợp lý và giảm replication trùng lặp; dùng incremental sync thay vì full export hằng giờ.
- Tối ưu upload/download OSS theo kích thước object, retry và traffic; tránh để job liên vùng liên tục truyền lại dữ liệu không đổi.

### 9.3 Chọn billing method theo hình dạng traffic

| Đặc điểm workload | Phương án nên đánh giá | Điều phải xác minh |
| --- | --- | --- |
| Traffic Internet tăng giảm mạnh | EIP pay-by-data-transfer | GB outbound thực, peak cap, rủi ro throughput không bảo đảm |
| Peak cần được bảo đảm, kéo dài và ổn định | EIP pay-by-bandwidth hoặc gói phù hợp | Chi phí fixed theo giờ/tháng, cam kết và khả năng scale |
| Nhiều workload private cùng gọi Internet | NAT Gateway + EIP | NAT processed CU hai chiều, số giờ hoạt động, EIP outbound |
| Nhiều người dùng tải file tĩnh | CDN + OSS origin theo chiến lược cache | Cache hit, phí CDN, phí OSS origin, bảo mật nội dung |
| Liên vùng thường xuyên | VPC peering hoặc CEN theo topology | CDT outbound, connection/processing, bandwidth package, region |
| Quan sát sự cố mạng | Flow Logs chọn lọc | Dung lượng log, SLS storage, retention và sampling |

Giảm chi phí bằng cách tắt sản phẩm trung gian có thể làm mất NAT egress, phân phối tải hoặc khả năng giám sát. Chỉ điều chỉnh khi đã có **sơ đồ đường đi, đánh giá bảo mật, kiểm thử lỗi và kế hoạch rollback**.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Lấy GB/tháng chia đều để chọn Mbps | Thiếu băng thông giờ cao điểm | Dùng peak/P95/P99 trong khoảng ngắn + headroom |
| Nhầm 100 Mbps với 100 MB/s | Ước lượng sai tới 8 lần | Quy đổi bit/byte bằng công thức thống nhất |
| Coi mọi traffic trong VPC miễn phí | Bỏ sót NAT, ALB, CEN, logs | Lập ma trận theo **sản phẩm thực sự xử lý** |
| Coi VPC peering và CEN có cùng giá | Dự toán sai phí attachment/processing | Tách topology và billing model |
| Coi inbound Internet luôn tính phí | Dự toán quá cao cho EIP pay-by-traffic | Đối chiếu outbound/inbound metering của từng sản phẩm |
| Chỉ tính outbound khi dự toán NAT CU | Thiếu phí xử lý traffic hai chiều | Tính processed traffic qua NAT theo tài liệu CU |
| Cộng cùng một luồng outbound vào nhiều EIP | Dự toán thừa | Vẽ route, xác định đúng EIP tại điểm ra |
| Dùng OSS public endpoint từ ECS cùng region | Có thể tạo OSS Internet outbound không cần thiết | Kiểm tra DNS và internal OSS endpoint |
| Dùng peak bandwidth của EIP trả theo traffic như cam kết | Rủi ro throttle hoặc giảm throughput | Xem khác biệt cap và guaranteed bandwidth |
| Không tính request, LCU, số giờ tồn tại, log | Hóa đơn cao hơn dự đoán | Dự toán từng billable item và billing cycle |
| Chỉ xem giờ trung bình | Bỏ lỡ burst làm nghẽn mạng | Theo dõi cả peak một phút/giây và số kết nối |

## 11. Bài thực hành

**Bối cảnh:** nhóm triển khai dịch vụ đặt hàng trên Alibaba Cloud Singapore. API đáp ứng 1.000.000 request/ngày, mỗi response ra Internet trung bình 200 KB. Peak traffic gấp 8 lần trung bình, headroom mong muốn 25%. Backend đọc thêm 60 GB/ngày từ OSS cùng region; có 100 GB/ngày traffic nội bộ tới RDS. Một job private gọi đối tác qua Internet NAT Gateway với 10 GB/ngày outbound và 5 GB/ngày inbound. Cuối tháng, một job đồng bộ 300 GB từ Singapore sang Tokyo bằng VPC peering.

**Nhiệm vụ:**

1. Tính tổng **GB Internet outbound** của API trong tháng 30 ngày; tính **Mbps trung bình, peak và băng thông mục tiêu** theo giả định.
2. Cho biết lưu lượng nào nên dùng **internal endpoint/private IP**, lưu lượng nào đi qua **public ALB/EIP**, NAT và VPC peering.
3. Tính **NAT processed GB** và **EIP outbound GB** của job gọi API đối tác trong tháng. Giải thích vì sao hai số khác nhau.
4. Lập bảng phí có biến đơn giá cho ALB, EIP, NAT, VPC peering liên vùng. Không gán giá giả định thành giá chính thức.
5. Giả sử metrics giờ cao điểm cho thấy peak thực tế bằng **12 lần average** thay vì 8 lần; tính lại Mbps mục tiêu nếu vẫn giữ 25% headroom.
6. Nêu ít nhất ba metrics và một nguồn billing cần thu thập để kiểm chứng dự toán; dự kiến biện pháp giảm chi phí mà không làm giảm mức HA yêu cầu.

### Gợi ý kết quả để tự kiểm tra

~~~text
API Internet outbound 30 ngày = 1_000_000 × 200 KB × 30 = 6_000 GB

Average rate = 200 × 8_000 / 86_400 ≈ 18,52 Mbps

Peak 8× = 18,52 × 8 ≈ 148,15 Mbps
Target 25% headroom = 148,15 × 1,25 ≈ 185,19 Mbps

NAT processed 30 ngày = (10 + 5) × 30 = 450 GB
EIP NAT outbound 30 ngày = 10 × 30 = 300 GB

Peak 12× = 18,52 × 12 ≈ 222,22 Mbps
Target 25% headroom = 222,22 × 1,25 ≈ 277,78 Mbps
~~~

**Kết luận vận hành cần tự rút ra:** volume quyết định một số dòng phí theo GB; peak quyết định năng lực mạng cần có; độ trễ, PPS, số kết nối và giới hạn sản phẩm có thể là nút nghẽn khác. Hóa đơn thực tế phụ thuộc nhiều sản phẩm trên tuyến, region và chính sách billing.

## 12. Tài liệu tham khảo Alibaba Cloud

Các trang sau là điểm tra cứu **quy tắc billing**, **giới hạn network** và **nguồn đo**; cần đọc ngày cập nhật và giá áp dụng trước khi lập ngân sách thực:

- [VPC billing](https://www.alibabacloud.com/help/en/vpc/vpc-product-billing) — thành phần miễn phí, phí VPC peering, Flow Logs và Traffic Mirroring.
- [ECS network bandwidth](https://www.alibabacloud.com/help/en/ecs/user-guide/network-bandwidth) — giới hạn baseline/burst, băng thông nội bộ, khả năng truyền cross-zone.
- [ECS: Regions and zones](https://www.alibabacloud.com/help/en/ecs/user-guide/regions-and-zones) — tác động của region/zone tới kết nối private.
- [EIP billing overview](https://www.alibabacloud.com/help/en/eip/billing-overview) và [Pay-as-you-go EIP](https://www.alibabacloud.com/help/en/eip/pay-as-you-go/) — các chế độ trả theo lưu lượng và băng thông.
- [Internet NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing) — instance fee, CU và EIP phí riêng.
- [ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules) — instance, LCU, Internet transfer.
- [CEN billing overview](https://www.alibabacloud.com/help/en/cen/product-overview/billing-rules) — connection, processing, cross-region.
- [CDT inter-region data transfer](https://www.alibabacloud.com/help/en/cdt/inter-region-data-transfers) — outbound traffic theo region và service level.
- [OSS traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees) — Internet/internal egress, CDN origin, cross-region replication.
- [VPC Flow Logs](https://www.alibabacloud.com/help/en/vpc/vpc-flow-logs) — sử dụng flow logs phân tích traffic và tìm nguồn tăng chi phí.
- [ECS network performance tests](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-testing-network-performance) — đo network bandwidth, PPS và latency.
