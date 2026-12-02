# Tối ưu chi phí NAT, load balancer, CDN và egress trên Alibaba Cloud

## 1. Mục tiêu học tập và bài toán thực tế

Khi ứng dụng chuyển lên Alibaba Cloud, hóa đơn mạng có thể tăng dù chi phí ECS/ACK và RDS không thay đổi đáng kể. Nguyên nhân có thể là một ứng dụng trong VPC gửi quá nhiều request ra Internet qua NAT Gateway, ALB tạo nhiều kết nối mới, ảnh lớn được tải trực tiếp từ OSS qua endpoint public, CDN liên tục phải lấy nội dung từ origin hoặc traffic giữa các region đi qua một đường truyền có tính phí. Nếu chỉ giảm số instance ECS mà không phân tích đường đi của bytes, nhóm có thể không giải quyết được phần chi phí lớn nhất.

**Tối ưu chi phí mạng** là thiết kế lại đường đi của dữ liệu, phương pháp tính phí, cache, kết nối và quyền truy cập sao cho **giảm tổng chi phí đã đo** nhưng vẫn đáp ứng độ trễ, thông lượng, độ tin cậy và yêu cầu bảo mật.

Bài thuộc chương **Quản lý chi phí** của module `CLOUD_PROVIDERS_ALIBABA`. Module bao quát tài khoản/RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, giám sát và kiểm soát chi phí. Trọng tâm bài này là bốn nhóm chi phí có tương tác chặt chẽ: **NAT Gateway, load balancer, CDN và lưu lượng egress**.

Sau bài học, người học có thể:

1. Vẽ sơ đồ đường dữ liệu và xác định chỗ phát sinh phí theo **sản phẩm, chiều truyền, region, thời gian và đơn vị đo**.
2. Phân biệt phí Internet NAT Gateway với phí EIP/Cloud Data Transfer (CDT), không nhầm **CU** với **LCU**.
3. Hiểu các thành phần phí của ALB và lý do tăng connection churn, bytes hoặc rule evaluations có thể đẩy chi phí.
4. Tính cache hit ratio, origin fetch ratio và ảnh hưởng của CDN tới OSS/ALB và tổng phí phân phối nội dung.
5. Lựa chọn đúng **OSS internal endpoint**, kết nối private, data transfer plan và mô hình băng thông theo tình huống.
6. Xây baseline từ Billing/Cost Analysis, CloudMonitor, SLS và telemetry ứng dụng; định lượng chi phí trước/sau tối ưu.
7. Đề xuất thay đổi có **ngưỡng SLO, bảo mật, rollback, hạn mức** và xác nhận tiết kiệm bằng số liệu thực tế.

**Tình huống xuyên suốt:** nền tảng `commerce-saas` chạy Spring Boot `order-api` trên ACK, ứng dụng truy cập OSS, RDS và dịch vụ thanh toán ngoài Internet. Khách hàng tải ảnh từ CDN, các API động qua ALB, pod private gọi đối tác qua Internet NAT Gateway. Bài toán là tìm cách giảm chi phí mà không làm lộ dữ liệu, tăng độ trễ hoặc ngừng phục vụ.

> **Lưu ý về giá:** các cách tính phí của Alibaba Cloud có thể thay đổi theo **ngày, region, edition, phương thức mua, resource plan và tính năng**. Các đơn giá USD trong phần bài tập chỉ là **giả định toán học**, không phải báo giá Alibaba Cloud. Khi áp dụng thực tế, đối chiếu thông tin Billing/Cost Analysis, trang Pricing chính thức và báo giá tại thời điểm triển khai.

## 2. Bản đồ đường truyền và nguồn phát sinh phí

```mermaid
flowchart TB
    U[Khách hàng Internet] -->|Ảnh, JS, CSS| CDN[Alibaba Cloud CDN]
    CDN -->|Origin fetch khi cache miss| OSS[(OSS bucket)]
    U -->|HTTPS API| ALB[Public ALB + EIP]
    ALB --> ACK[ACK: Spring Boot order-api]
    ACK --> RDS[(RDS private endpoint)]
    ACK -->|OSS internal endpoint cùng region| OSS
    ACK -->|HTTPS gọi payment API| NAT[Internet NAT Gateway]
    NAT --> EIP[EIP / CDT]
    EIP --> PAY[Payment API trên Internet]
    M[CloudMonitor / SLS / Billing] -.-> CDN
    M -.-> ALB
    M -.-> NAT
    M -.-> EIP
```

Sơ đồ trên thể hiện **các luồng khác nhau**, không có nghĩa mọi packet đều đi qua cả NAT, ALB và CDN. Ví dụ:

- Client gọi `https://api.example.com/orders`: qua **public ALB** tới pod ACK, không mặc nhiên qua Internet NAT Gateway.
- Pod ACK gọi API thanh toán ngoài Internet: đi qua **NAT + EIP** nếu route table/VPC được thiết kế như vậy.
- Pod đọc OSS cùng region bằng **internal endpoint**: không cần đi qua public EIP theo luồng truy cập nội bộ đã cấu hình.
- Client tải ảnh từ CDN: phía client dùng **CDN edge**, chỉ một phần request/cache miss tới OSS origin.

### 2.1. “Egress” nghĩa là ra khỏi ranh giới nào?

| Điểm nhìn | Egress là gì? | Có nhất thiết tính phí không? |
| --- | --- | --- |
| Pod/container | Bytes rời pod tới dependency hoặc client | Không. Có thể chỉ là traffic nội VPC/cluster |
| NAT Gateway | Traffic được NAT xử lý, cả chiều đi và về tùy meter | **CU** có thể dựa trên tổng traffic xử lý, không đồng nghĩa Internet outbound |
| EIP/CDT | Bytes từ EIP/cloud product đi ra Internet | Với mode pay-by-data-transfer, thường tính **outbound**; inbound theo quy tắc sản phẩm |
| ALB | Bytes/connection/rules được ALB xử lý | Có thể ảnh hưởng **LCU**; public ALB còn có EIP traffic |
| CDN | Traffic từ edge đến end user, thêm request/value-added | Phí theo phương thức CDN; không giống EIP trực tiếp |
| OSS | Bytes trả về client qua public, CDN origin hoặc internal endpoint | Mỗi đường có đơn giá/loại phí khác; internal cùng region tránh phí outbound Internet |
| Cross-region | Bytes đi giữa region/cloud networks | Có thể có phí riêng theo CEN/peering/CDT/GA tùy kiến trúc |

**Bài học quan trọng:** “network egress 2 TB” chưa đủ để ước tính tiền. Cần biết **ai gửi, ai nhận, region nào, loại endpoint, sản phẩm nào ghi meter và traffic direction nào bị tính phí**.

### 2.2. Giữ tách biệt các nhóm hóa đơn

| Nhóm | Ví dụ các khoản phí | Lỗi diễn giải phổ biến |
| --- | --- | --- |
| Internet NAT Gateway | Instance fee + CU theo dữ liệu xử lý; EIP gắn ngoài có bill riêng | Coi CU là phí Internet outbound và bỏ sót EIP |
| ALB | Instance fee + LCU + Internet data transfer của EIP đối với public ALB | Cộng 4 loại LCU như 4 khoản độc lập |
| CLB/NLB | Model phí riêng, tùy thế hệ và cách cấu hình | Sao chép bảng giá ALB sang NLB/CLB |
| CDN | Basic traffic/bandwidth + HTTPS requests và dịch vụ cộng thêm nếu bật | Chỉ nhìn traffic CDN mà bỏ origin fetch, requests/logs |
| OSS | Outbound Internet, origin traffic, request, storage, replication | Coi CDN cache hit làm OSS hoàn toàn miễn phí |
| Internet data transfer | EIP/ECS/CDT hoặc phương thức bandwidth | Nhầm outbound từ Internet vào cloud là traffic bị tính như outbound |
| Cross-region/CDN origin | Truyền dữ liệu liên vùng, chuyển vùng, fetch origin | Coi mọi đường private là miễn phí |

## 3. Bắt đầu từ hóa đơn, không bắt đầu từ phỏng đoán

Trước khi đổi route, thay NAT hoặc mua resource plan, hãy xác định **dữ liệu tài chính và dữ liệu kỹ thuật** trong cùng khoảng thời gian.

### 3.1. Những nguồn cần kết hợp

| Nguồn trên Alibaba Cloud | Dữ liệu nên lấy | Mục đích |
| --- | --- | --- |
| **Expenses and Costs → Cost Analysis** | Chi phí theo product, region, billing item, instance ID, account, tag, ngày/tháng | Tìm dịch vụ nào đang tăng tiền |
| **Bill Details / Cost Details** | Khoản phí thực tế, thời gian, usage, giá/giảm giá, loại thanh toán | Kiểm chứng meter và số tiền đã tính |
| **CloudMonitor** | NAT traffic, connections, EIP throughput, ALB metrics, ECS/ACK network | Tìm nguyên nhân kỹ thuật của mức sử dụng |
| **CDN Console/analytics** | Edge traffic, requests, byte/request hit ratio, back-to-origin traffic, bandwidth peak | Ước mức giảm origin và hiệu quả CDN |
| **OSS usage/billing** | Public egress, origin traffic, requests, storage và versioning | Phân biệt tải ảnh trực tiếp và qua CDN |
| **SLS và application logs** | URL, status code, object size, tenant/route, user-agent, request ID | Tìm endpoint hoặc client tạo traffic bất thường |
| **ActionTrail / IaC history** | Ai tạo NAT/EIP/ALB/CDN rule hoặc sửa routing | Giải thích hóa đơn tăng sau một change |

Cost Analysis có **độ trễ cập nhật**, không phải bộ đo chi phí real-time. Tài liệu Alibaba Cloud năm 2026 nêu dữ liệu Cost Analysis được tổng hợp từ bill đã chốt, có độ trễ khoảng một ngày; chi phí tháng hiện tại có thể cập nhật chậm thêm so với chi tiết hóa đơn. Vì vậy dùng CloudMonitor/CDN traffic metrics khi xử lý spike ngay lúc đang diễn ra, rồi **đối soát bằng bill sau khi dữ liệu được finalize**.

### 3.2. Mẫu phân tích theo resource

```text
Window:       2026-11-01 → 2026-11-07 (timezone được ghi rõ)
Account:      <Alibaba Cloud account / cost center>
Region:       <ap-southeast-1 hoặc vùng thực tế>
Environment:  production
Product:      NAT Gateway / ALB / CDN / EIP / OSS / CDT
Resource ID:  <instance hoặc bucket/domain liên quan>
Billing item: <instance-hour / CU / LCU / data-transfer / request>
Usage unit:   <GiB / GB / GiB-month / LCU-hour / requests>
Quantity:     <giá trị thực tế>
Unit price:   <theo hóa đơn, gồm điều chỉnh/chiết khấu nếu có>
Amount:       <USD/VND, thuế và loại tiền được tách>
Business KPI: <successful orders, API requests, CDN GB served>
Owner:        <team chịu trách nhiệm>
```

**Không cộng số liệu meter ở các tầng để ra tổng bytes thực của hệ thống.** Một request có thể được đo ở ALB, EIP và app network vì nó đi qua nhiều lớp. Khi tính **chi phí**, các billable items khác nhau có thể được cộng để ra tổng hóa đơn; nhưng khi tính “lưu lượng duy nhất” phải tránh đếm cùng bytes nhiều lần.

### 3.3. Phân bổ theo team/tenant

Khi tạo tài nguyên, dùng tag hoặc quy ước tên ổn định như `environment`, `team`, `service`, `cost-center`. Với dịch vụ hỗ trợ, bật **Cost Allocation Tags** để filter/allocate bill. CDN domain, NAT hoặc ALB dùng chung nhiều tenant cần một **quy tắc phân bổ phụ** từ số request/GB/traffic nghiệp vụ, vì tag của resource dùng chung không tự biết tenant nào tạo tải.

Ví dụ: ALB dùng chung bởi 3 team, không nên chia phí đều 1/3 nếu một team tạo 90% dữ liệu truyền; cũng không nên quy hết phí LCU theo RPS nếu dimension tính phí cao nhất trong giờ là concurrent connections của một workload khác.

## 4. Internet NAT Gateway: các khoản phí và cách tối ưu

**Internet NAT Gateway** cho phép những tài nguyên private trong VPC đi Internet qua **SNAT** và có thể công bố dịch vụ vào VPC qua **DNAT** theo cấu hình. NAT là **network translation**, không phải công cụ cache. Phần lớn request ra ngoài vẫn được chuyển tiếp tới Internet và có thể tạo phí ở cả gateway lẫn EIP.

### 4.1. Phân tách phí instance, CU và EIP

Theo tài liệu Alibaba Cloud NAT Gateway cập nhật **26/10/2026**:

1. Internet NAT Gateway và VPC NAT Gateway theo cơ chế hiện hành có **instance fee** tính theo thời gian tồn tại và **CU fee** theo năng lực xử lý/lưu lượng.
2. Từ **26/09/2025**, CU của NAT Gateway được tính theo **traffic xử lý trong giờ**, không còn lấy giá trị lớn nhất giữa số kết nối mới, kết nối đồng thời và dữ liệu như các tài liệu cũ. Luôn dùng tài liệu phù hợp thời điểm hóa đơn.
3. Traffic xử lý cho CU tính **hai chiều inbound và outbound trước xử lý NAT** theo quy tắc sản phẩm; đơn vị meter được tài liệu mô tả theo **GiB** (1 GiB = 2^30 bytes), dù đôi khi tài liệu dùng chữ “GB”.
4. EIP gắn Internet NAT có **cơ chế tính phí riêng**: public IP retention/configuration theo điều kiện và Internet outbound data transfer hoặc bandwidth.
5. Một số mô hình NAT có tài nguyên plan/kiểu dự phòng AZ khác nhau; kiểm tra điều kiện region, instance type và scope được khấu trừ.

Mô hình **khái niệm** cho một khoảng thời gian:

```text
C_NAT = instance_hours × P_NAT_instance_hour
      + processed_CU × P_NAT_CU

C_public_path = C_NAT
              + C_EIP_or_CDT_outbound
              + C_other_applicable_network_items
```

Trong công thức, `processed_CU` phải tính theo meter thực tế và đơn vị Alibaba Cloud quy định; không lấy `Internet outbound bytes` thay cho `NAT processed bytes`. Cùng một luồng có thể có cả **phí CU xử lý ở NAT** và **phí Internet outbound ở EIP**; đây là hai loại phí của hai dịch vụ, không phải hóa đơn tự tính trùng.

### 4.2. SNAT/DNAT và lỗi routing làm tăng tiền

Với `order-api` trong ACK:

- Nếu pod gọi `https://api.payment.example` và route đi qua NAT, NAT xử lý traffic, EIP phục vụ đường public.
- Nếu pod tải ảnh OSS **cùng region** nhưng dùng public endpoint rồi route qua NAT, có thể phát sinh khoản phí/traffic không cần thiết.
- Nếu khách gọi API qua public ALB, request không mặc nhiên đi qua Internet NAT dành cho outbound pod.
- Nếu có nhiều NAT gateways hoặc DNAT rules không dùng nữa, **instance fee vẫn có thể phát sinh khi resource còn tồn tại**, ngay cả lúc traffic thấp.

Nên lập bảng `source subnet → destination → route table → NAT/EIP → actual endpoint`. Với ACK, còn phải kiểm tra CNI, node/pod route và các đường egress từ sidecar, telemetry collector, image pull, worker.

### 4.3. Phương án tối ưu NAT

| Biện pháp | Phần phí có thể giảm | Điều kiện an toàn |
| --- | --- | --- |
| Dùng OSS internal endpoint khi nguồn và bucket cùng region | Traffic đi public EIP/NAT, OSS Internet egress trong luồng đó | Endpoint nội bộ thực sự được sử dụng, SDK/DNS/region đúng |
| Dùng internal/private endpoint tới RDS, Tair và cloud API khi được hỗ trợ | Public path và các kết nối Internet không cần thiết | Network policy, RAM và dịch vụ hỗ trợ |
| Gộp hoặc xóa NAT rỗi đúng lúc | Instance fee | Không có subnet/DR route/DNAT phụ thuộc, vẫn giữ HA |
| Giảm polling/outbound retries vô ích | NAT processed CU, EIP traffic, connection pressure | Có caching, backoff/jitter và SLO |
| Nén payload/giảm log upload ra ngoài | Bytes được NAT xử lý và Internet outbound | Không đổi tính đúng, kiểm tra CPU/latency |
| Phân biệt kết nối lâu và ngắn | Connection churn, overhead TCP/TLS | Không giữ socket vô hạn gây resource exhaustion |
| Mua NAT resource plan khi ổn định | Đơn giá hiệu dụng của mục được plan bao phủ | Region/scope, hết hạn và usage vượt plan |
| Tách môi trường/tenant chi phí lớn | Dễ chargeback và bảo vệ quota | Không nhân đôi NAT/route vô ích hoặc làm tăng chi phí tổng |

**Không tối ưu bằng cách cho pod private có public EIP riêng hàng loạt** mà chưa đánh giá phí IP/EIP, bảo mật, khả năng audit và operational complexity. Một cách bỏ NAT có thể làm hóa đơn NAT giảm nhưng phí EIP hoặc rủi ro an ninh tăng.

### 4.4. Ví dụ giả định về NAT CU

Trong một giờ, NAT xử lý **60 GiB outbound** và **40 GiB inbound** (theo meter xử lý):

```text
NAT processed traffic = 60 + 40 = 100 GiB
NAT CU in this simplified example ≈ 100 CUs
```

Phí CU ước bằng `100 × price_per_CU` ở giá và loại instance tương ứng. **Không** tính 60 CU chỉ vì doanh nghiệp quen gọi `egress` là outbound Internet. Ngược lại, hóa đơn EIP pay-by-data-transfer theo quy tắc outbound được đo độc lập, có thể không đúng 60 GiB vì packet/path/meter khác.

## 5. EIP, Internet Shared Bandwidth và Cloud Data Transfer

### 5.1. Phương thức tính phí EIP

Elastic IP Address (EIP) cung cấp public IPv4 gắn với ECS, NAT hoặc load balancer theo hỗ trợ. Các lựa chọn thường gặp:

- **Pay-by-data-transfer:** trả theo lượng **outbound Internet data transfer**; inbound Internet thường không tính theo meter outbound EIP. Ngoài traffic, có thể có **EIP configuration/public IP retention fee** tùy tình trạng liên kết/loại resource.
- **Pay-by-bandwidth:** trả theo cấu hình băng thông/điều kiện sản phẩm, có thể có phí giữ EIP, thích hợp với lưu lượng ổn định ở một số tình huống.
- **Internet Shared Bandwidth:** dùng chung tài nguyên băng thông công cộng theo nhóm EIP được hỗ trợ; cần so billing mode và bandwidth peak để xác định lợi ích.
- **Cloud Data Transfer (CDT):** dịch vụ hợp nhất một số bill data transfer của các sản phẩm được hỗ trợ, không phải công cụ tăng băng thông vật lý.

Các nguồn đều phải được kiểm tra bằng **instance/billing mode cụ thể**. Tài liệu CDT năm 2026 mô tả một số lượng lưu lượng miễn phí và đơn giá bậc thang theo region/sản phẩm đủ điều kiện, nhưng không được mặc định mọi tài khoản/instance có cùng miễn phí hoặc chuyển được giữa mode tính phí. Một số sản phẩm yêu cầu chuyển/upgrade sang CDT và **không thể đảo ngược** theo quy định hiện hành; cần review trước khi chuyển.

### 5.2. Chọn pay-by-data-transfer hay pay-by-bandwidth

| Mẫu traffic | Lựa chọn cần cân nhắc | Cách đánh giá |
| --- | --- | --- |
| Traffic thấp, biến động mạnh | Pay-by-data-transfer | Tổng GB, giá bậc và quota, không trả băng thông dư |
| Traffic liên tục gần một peak ổn định | Pay-by-bandwidth hoặc Shared Bandwidth | Chi phí băng thông cam kết vs GB thật, SLA và giới hạn |
| Nhiều EIP có đỉnh tải xen kẽ | Shared Bandwidth có thể hiệu quả | Đo tổng peak **đồng thời**, không chỉ cộng max từng EIP |
| Nhiều sản phẩm đủ điều kiện cùng region | CDT tiered pricing/resource plan có thể giảm phí | Kiểm tra hỗ trợ/meter, chuyển billing mode và quy tắc khấu trừ |
| Traffic chủ yếu nội bộ/VPC | Thiết kế private route trước khi chọn EIP | Không trả phí Internet cho luồng vốn có thể đi private |

### 5.3. Lưu lượng theo chiều: đừng nhầm

Ví dụ client tải 1 GiB dữ liệu **từ Internet vào ECS** qua EIP, sau đó ECS gửi 100 MiB kết quả ra Internet. Với EIP pay-by-data-transfer, meter tính outbound của EIP thường dựa trên **100 MiB gửi ra**, không cộng 1 GiB inbound thành Internet outbound. Tuy nhiên request có thể tạo traffic trên các dịch vụ khác và có chi phí khác (storage, NAT processed CU khi qua NAT...).

**Ngoại lệ:** một số dịch vụ/thành phần CDN, GA, cross-region có meter “dominant direction” hoặc dạng riêng, vì vậy không áp mệnh đề “chỉ outbound luôn tính phí” cho mọi network SKU của Alibaba Cloud.

### 5.4. CDT không phải một loại gateway

Cloud Data Transfer **ghi nhận và tính phí dữ liệu theo chính sách**, không tạo một “đường đi mới” thay Internet NAT hoặc ALB. Chuyển sang CDT chỉ thay cơ chế bill cho sản phẩm đủ điều kiện, không tự tối ưu số byte ứng dụng truyền hoặc sửa vấn đề bảo mật.

Tài liệu CDT cập nhật năm 2026 nêu:

- Internet transfers được tính theo vùng/nhóm dịch vụ đủ điều kiện, với các tier tùy quy định.
- Cross-region transfers có thể được tính riêng, không nhất thiết được hưởng tier Internet.
- Pay-by-bandwidth instances không tự động dùng quota Internet của mode pay-by-data-transfer.
- Sau khi service được bật/upgrade billing CDT, việc hoàn tác có thể bị hạn chế.

Vì vậy một dự án có nhiều NAT/EIP/ECS/CLB cần **đối chiếu Product → Billing item → Mode** thay vì chỉ nhìn tên CDT trên hóa đơn.

## 6. ALB: instance fee, LCU và Internet egress

**Application Load Balancer (ALB)** là bộ cân bằng tải Layer 7 cho HTTP/HTTPS, hỗ trợ rule/routing và nhiều tính năng ứng dụng. Phí ALB pay-as-you-go theo tài liệu cập nhật **20/08/2026** có ba nhóm chính:

1. **Instance fee** theo edition và số giờ tồn tại.
2. **Load Balancer Capacity Unit (LCU) fee** theo mức tài nguyên sử dụng trong giờ.
3. **Internet data transfer fee** qua EIP liên kết khi là **public ALB**. Private ALB không có phần Internet traffic này, nhưng vẫn có instance fee và LCU.

### 6.1. Cách tính LCU: lấy chiều lớn nhất, không cộng bốn chiều

ALB tính LCU theo bốn dimensions:

- **New connections**: số kết nối mới mỗi giây.
- **Concurrent connections**: số kết nối đang duy trì.
- **Processed data**: lượng dữ liệu được ALB xử lý.
- **Rule evaluations**: số lần/chi phí đánh giá các routing rules theo phương pháp sản phẩm.

Mô hình:

```text
LCUs_for_an_hour = max(
  normalized_new_connections,
  normalized_concurrent_connections,
  normalized_processed_bytes,
  normalized_rule_evaluations
)

C_ALB_hour = instance_fee_hour
           + LCUs_for_an_hour × LCU_price_per_hour
           + public_EIP_Internet_egress_fee_if_applicable
```

**Không tính** `LCU_new + LCU_concurrent + LCU_bytes + LCU_rules` như bốn phí cộng thêm. Một dimension có mức cao nhất là cơ sở tính LCU trong mô hình đã mô tả; khi tối ưu dimension không phải nút chi phối, phí LCU **có thể không giảm ngay**.

Ví dụ một giờ có `LCUs_new = 4`, `LCUs_concurrent = 6`, `LCUs_bytes = 3` và `LCUs_rules = 2`:

```text
Billable ALB LCUs for the hour = max(4, 6, 3, 2) = 6
```

Khi giảm new connections từ 4 xuống 2 nhưng concurrent connections vẫn 6, billable LCUs **vẫn 6**. Muốn giảm tiền phải biết dimension nào cao nhất tại từng giờ; **không suy từ một counter chung**.

### 6.2. Tối ưu theo dimension đang chi phối

| Dimension/chi phí | Nguyên nhân tăng | Phương án điều tra/tối ưu |
| --- | --- | --- |
| New connections | Client tạo TCP/TLS mới liên tục, keep-alive bị vô hiệu | Kiểm tra keep-alive/HTTP2, timeout, connection pooling, bot traffic |
| Concurrent connections | WebSocket, streaming, idle timeout, session lâu | Điều chỉnh thời gian giữ kết nối phù hợp SLO và nhu cầu |
| Processed bytes | Payload quá lớn, response chưa nén, ảnh đi qua API | Compression khi phù hợp, đưa static asset qua CDN/OSS |
| Rule evaluations | Quá nhiều listener/path/header rules và traffic match phức tạp | Gom rule hợp lý, bỏ rule rác, kiểm tra precedence và security |
| Instance fee | ALB rỗi còn tồn tại, preview/test ALB không dọn | Inventory ALB theo owner, lifecycle cleanup sau approval |
| Public Internet egress | API trả payload nặng, bot scraping, client tải file qua ALB | Giảm payload, cache nội dung hợp lệ, tách static asset qua CDN |

**Giảm kết nối không được phá SLO.** Timeout rất thấp có thể tăng new-connection churn; timeout quá dài có thể giữ quá nhiều concurrent connections. Thay đổi phải dựa trên meter chi phối, đo p95 và thất bại TLS/connection sau rollout.

### 6.3. ALB Resource Plans và reserved LCUs

Alibaba Cloud có **ALB resource plans** dùng để khấu trừ phần phí instance và LCU theo điều kiện sản phẩm; chúng **không khấu trừ Internet data transfer EIP**. Một số cấu hình ALB LCU reservation có quy tắc riêng: phần LCU đã đặt trước không được khấu trừ bởi resource plan, chỉ phần usage vượt reserved capacity mới có thể dùng plan theo hỗ trợ.

Không mua resource plan chỉ vì hóa đơn ALB cao: trước tiên kiểm tra tăng do **LCU/instance** hay do **Internet egress**. Nếu phần lớn phí nằm ở EIP, mua ALB resource plan sẽ không tự giải quyết phần phí đó.

### 6.4. ALB, NLB và CLB không dùng chung bảng tính

| Sản phẩm | Loại tải phổ biến | Lưu ý về bill và tối ưu |
| --- | --- | --- |
| **ALB** | HTTP/HTTPS L7, header/path routing | Instance + LCU + EIP egress; LCU theo bốn dimensions |
| **NLB** | TCP/UDP/TLS Layer 4 | Pricing/LCU và thuộc tính mạng riêng; cần tra tài liệu NLB |
| **CLB** | Legacy TCP/UDP/HTTP/HTTPS | Có thể có instance, LCU hoặc specification, public IP, bandwidth/data transfer theo mode và thời điểm |

Đổi CLB sang ALB hoặc NLB chỉ vì nghe “rẻ hơn” có thể làm mất tính năng, thay health checks, public IP/DNS, throughput hoặc gây downtime. Cần so **tổng chi phí và đặc tính nghiệp vụ**, chạy canary và kiểm thử đường về trước khi migration.

### 6.5. ALB trong ACK và tài nguyên rò rỉ

Kubernetes Service/Ingress và controller của ACK có thể tạo hoặc tham chiếu ALB/CLB tùy cấu hình. Khi xóa deployment/Ingress, phải xác minh load balancer, listener, server group, EIP và DNS/rule đã được giải phóng hoặc vẫn còn phục vụ workload khác. Không tự động xóa ALB vì “không có pod” nếu nhiều namespace đang dùng chung nó.

Nếu gom nhiều dịch vụ vào ALB dùng chung, tiết kiệm instance fee có thể đổi lấy **blast radius**, coupling của routing rules, giới hạn LCU chung và việc khó phân bổ chi phí. Cần cân bằng isolation và tổng chi phí.

## 7. CDN: tối ưu phân phối nội dung, không chỉ bật cache

**Content Delivery Network (CDN)** lưu bản sao nội dung phù hợp trên POP gần người dùng. Khi cache hit, edge phục vụ request mà không truy cập origin, giúp giảm độ trễ và origin load. Khi cache miss hoặc nội dung hết hạn, edge có thể fetch lại từ OSS/ALB/ECS origin.

### 7.1. Phí CDN bao gồm những gì?

Tài liệu Alibaba Cloud CDN cập nhật **19/10/2026** mô tả:

- **Basic service:** có thể tính theo outbound edge data transfer hoặc peak bandwidth tùy billing method/region và hình thức mua.
- **Value-added services:** HTTPS requests, QUIC, real-time log delivery và các tính năng được bật phù hợp. Không mặc định “CDN chỉ tính theo GB”.
- **Resource plans:** chỉ bù trừ các loại usage đủ điều kiện, khi vượt plan/hết hạn có thể chuyển pay-as-you-go.
- **DCDN/Edge Security Acceleration:** cách tính phí riêng cho dynamic acceleration; không lấy bảng phí CDN static áp cho DCDN.

**Origin traffic:** nếu origin là OSS, các request CDN lấy nội dung từ OSS có thể tạo **OSS origin traffic fee** cùng phí CDN edge. Nếu origin là ALB/ECS, cần xác định đường truyền và meter outbound tương ứng. Cache hit giúp giảm origin load nhưng không làm CDN edge delivery miễn phí.

### 7.2. Hai loại cache hit ratio

```text
request_hit_ratio = cache_hit_requests / total_CDN_requests

byte_hit_ratio ≈ (edge_bytes - origin_fetch_bytes) / edge_bytes
```

Theo Alibaba Cloud, **byte hit ratio** rất quan trọng để đánh giá phần tải origin được giảm. Công thức giản lược thứ hai cần dùng đúng meter, cùng khoảng thời gian và điều chỉnh khi có prefetch, byte-range, compression, tiered cache hoặc phương pháp thống kê đặc thù. Request hit ratio và byte hit ratio **không giống nhau**: 9 trên 10 request nhỏ hit cache vẫn có thể có 1 video lớn miss, khiến phần lớn bytes đi về origin.

Ví dụ: CDN phục vụ 2.000 GB cho khách, origin fetch 400 GB; byte hit ratio xấp xỉ `(2.000 - 400)/2.000 = 80%`. Nếu cải thiện lên 95% dưới cùng traffic distribution, origin fetch lý thuyết còn `2.000 × 5% = 100 GB`, giảm khoảng **300 GB**. Phí CDN delivery 2.000 GB **không tự giảm** nếu số byte khách tải không đổi; khoản giảm chủ yếu có thể đến từ origin fee, backend work và đường mạng fetch.

### 7.3. Những nguyên nhân cache hit thấp

| Nguyên nhân | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| TTL quá ngắn, mọi file nhanh hết hạn | Origin fetch nhiều | Chọn Cache-Control/TTL theo vòng đời dữ liệu |
| Ảnh được tạo với query string ngẫu nhiên | Cache key phân mảnh, cùng nội dung có nhiều key | Chuẩn hóa cache key nếu an toàn và nội dung tương đương |
| URL version không bất biến, purge liên tục | Miss tăng, chi phí origin tăng | Dùng content-hash filenames cho static assets |
| Response có `no-store` hoặc header cấm cache | POP không lưu theo chính sách | Chỉ bỏ cấm cache với tài nguyên công khai phù hợp |
| Vary theo Cookie/User-Agent quá nhiều | Cache phân mảnh | Giảm biến thể chỉ khi không rò rỉ nội dung cá nhân |
| Nội dung có signed URL/token riêng từng user | Cache khó dùng chung | Thiết kế authorization tại edge/origin và cache key an toàn |
| Request malware/bot/scraping | CDN requests/bytes tăng không tạo giá trị | WAF/rate limit/anti-bot theo chính sách |
| Nội dung vốn động/personalized | Cache sai có nguy cơ lộ dữ liệu | Để origin xử lý hoặc dùng edge rules riêng được kiểm thử |

**Không tăng TTL mù quáng.** Hóa đơn origin giảm nhưng khách có thể nhận giá tồn kho cũ, ảnh đã xóa, dữ liệu tenant khác hoặc thông tin nhạy cảm. Phân loại cache **public static** và **private/user-specific** là bước bắt buộc.

### 7.4. Gợi ý cache policy theo loại tài nguyên

| Tài nguyên | Cách cache thường phù hợp | Điều phải bảo vệ |
| --- | --- | --- |
| JS/CSS có hash trong filename | TTL dài, version bất biến | Build thay file mới khi phát hành |
| Logo/ảnh sản phẩm công khai | TTL tương đối dài + purge/version khi cập nhật | Quyền publish và độ tươi nội dung |
| API catalog không nhạy cảm | TTL ngắn có kiểm soát, có thể cache theo key | Stale pricing/inventory |
| Giỏ hàng/đơn hàng user | Không shared-cache theo user một cách vô thức | Authentication, authorization và tenant isolation |
| Signed file download | Theo policy ký URL và cache key đã xét bảo mật | Không để edge trả file cho người chưa được phép |
| Live/real-time dữ liệu thường xuyên đổi | Cân nhắc DCDN hoặc không cache | Độ trễ và chi phí dịch vụ tương ứng |

### 7.5. CDN không luôn rẻ hơn direct serving

Với file nhỏ, ít người dùng và tỷ lệ cache miss cao, CDN có thể bổ sung phí edge/request trong khi origin vẫn trả hầu hết nội dung. Với nội dung static phổ biến, CDN thường giảm origin bytes và tải ứng dụng. Quyết định phải dựa vào **tổng chi phí**:

```text
C_static_with_CDN =
  C_CDN_edge_delivery
  + C_CDN_value_added
  + C_origin_fetch
  + C_origin_requests_and_storage
  + C_other_applicable_network_charges

C_static_direct =
  C_origin_public_egress
  + C_origin_requests_and_storage
  + C_other_direct_path_charges
```

Không cộng lại origin bytes vào CDN edge bytes như thể đó là cùng một usage. Đây là hai chặng được sản phẩm khác nhau đo và có thể có hai khoản phí; giữ tách biệt để tính tiền và đánh giá tiết kiệm.

## 8. Egress tối ưu từ kiến trúc: private endpoints và region placement

### 8.1. OSS internal endpoint cùng region

Alibaba Cloud có endpoint OSS nội bộ dạng:

```text
oss-<region-id>-internal.aliyuncs.com
<bucket-name>.oss-<region-id>-internal.aliyuncs.com
```

Ví dụ một app ECS/ACK ở `cn-hangzhou` truy cập bucket OSS cùng region qua `oss-cn-hangzhou-internal.aliyuncs.com`; theo tài liệu OSS, đường internal **không phát sinh phí outbound Internet traffic cho phần truy cập đó**, nhưng các phí request/storage và thao tác OSS vẫn có thể áp dụng.

Với `order-api` và OSS cùng `ap-southeast-1`, cấu hình SDK endpoint nội bộ tương ứng **nếu endpoint được hỗ trợ cho đường mạng đó**. Không chỉ sửa domain string rồi tin là đã tối ưu: cần kiểm tra DNS, route table, security policies, SDK request signing, bucket region và traffic metric thực tế.

**Không dùng internal endpoint của một region từ client ngoài region rồi mong đây là đường miễn phí.** Theo tài liệu OSS, internal endpoint chủ yếu phù hợp cloud resources trong cùng region; cross-region/public traffic có quy tắc khác và có thể thất bại kết nối.

### 8.2. Kiểm tra SDK và kết nối

Một ví dụ cấu hình **mang tính khái niệm** cho Spring Boot, không phải auto-configuration chuẩn của mọi OSS SDK:

```yaml
app:
  oss:
    region: ap-southeast-1
    # Dùng endpoint nội bộ đúng region trên workload Alibaba Cloud cùng region.
    endpoint: https://oss-ap-southeast-1-internal.aliyuncs.com
    bucket: commerce-static-private
```

Ứng dụng phải sử dụng các giá trị này khi khởi tạo OSS client theo phiên bản SDK đang dùng. Ưu tiên **RAM role/STS** cho pod/ECS thay vì hardcode AccessKey; dùng bucket private và quyền đọc/ghi theo resource prefix. Không bật public-read bucket chỉ để bớt dùng NAT.

Sau khi thay, kiểm tra:

1. API đọc/ghi OSS thành công bằng quyền đúng, không có AccessDenied.
2. Endpoint thực tế được DNS giải thành internal route phù hợp, không bị proxy chuyển ra public.
3. Traffic qua NAT/EIP giảm theo đúng luồng OSS, CloudMonitor không báo lỗi mạng.
4. Latency và tỷ lệ lỗi không tăng; đã xác minh với object đủ lớn để nhận biết khác biệt.
5. Khi fallback sang public endpoint do sự cố, có alert để biết **chi phí lẫn đường bảo mật** đã thay đổi.

### 8.3. Cross-region và đa AZ

Traffic trong **cùng region** qua private endpoint thường khác Internet egress; nhưng cross-region replication, VPC peering/CEN hoặc Global Accelerator có thể có phí riêng. Không xem private address là “free” trong mọi kiến trúc.

Không đặt app và dữ liệu ở hai region khác nhau chỉ vì một bên có ECS rẻ hơn. Tổng chi phí phải gồm:

- App compute và managed database/storage tại mỗi region;
- cross-region transfer và backup/replication;
- latency request và throughput nghiệp vụ;
- egress Internet và CDN origin fetch;
- availability/DR, tuân thủ nơi lưu dữ liệu và vận hành.

**Điểm cân bằng:** co-location trong cùng region có thể giảm latency/egress, nhưng đừng đánh đổi yêu cầu DR, data residency hay HA để tiết kiệm vài phần trăm chi phí mạng.

## 9. Bảng kiểm đường dữ liệu theo use case

| Luồng | Đường phù hợp để đánh giá | Phí cần kiểm chứng | Rủi ro thường gặp |
| --- | --- | --- | --- |
| Client → `order-api` công khai | HTTPS qua ALB/WAF, ACK private backend | ALB instance/LCU + public EIP/CDT, WAF | Mở trực tiếp pod/ECS để “tránh ALB” |
| Pod ACK → RDS cùng region | RDS private endpoint, SG/RAM/DB auth | RDS/network theo SKU; tránh public egress | Dùng public RDS endpoint hoặc zone placement không phù hợp |
| Pod ACK → OSS cùng region | OSS internal endpoint, private IAM | OSS requests/storage; tránh public outbound | SDK mặc định dùng public endpoint |
| Pod ACK → payment API ngoài Internet | NAT + EIP hoặc kiến trúc approved | NAT instance/CU, EIP outbound/CDT | Retry storm, tốn bandwidth, thiếu allowlist |
| Client → static files | CDN → OSS origin | CDN edge + request + OSS origin traffic | Hit ratio thấp, cache nhầm file private |
| Tải file động theo user | Backend authorization/signed URL phù hợp | ALB/EIP hoặc OSS/CDN theo policy | CDN cache leak, signed URL quá dài hạn |
| Cross-region DR replication | Kết nối được dịch vụ hỗ trợ, chọn region | Cross-region traffic, replication/storage | Coi traffic private là free |
| Logs/telemetry export | SLS/ARMS/private endpoint khi hỗ trợ | Ingest/index/storage/network tương ứng | Export log debug lớn qua NAT tới bên ngoài |

## 10. Mô hình định lượng tổng hóa đơn mạng

Để so sánh các phương án, định nghĩa chi phí trên **một kỳ** (ví dụ một tháng) theo billable items không bị cộng sai:

```text
C_total_network =
  C_NAT_instance + C_NAT_processed_CU
  + C_NAT_EIP_or_CDT
  + C_ALB_instance + C_ALB_LCU
  + C_ALB_public_EIP_or_CDT
  + C_CDN_basic + C_CDN_value_added
  + C_OSS_origin_or_public_egress
  + C_cross_region_and_other_network
```

Đây là **khung phân rã**, không phải công thức giá chính thức. Nếu một loại usage đã được bill dưới CDT thì không cộng lại một dòng EIP “giả định” cho **cùng một meter**. Ngược lại, NAT CU và EIP outbound là **hai billable items khác nhau** khi cùng một luồng đi qua cả hai sản phẩm.

### 10.1. Ví dụ tháng giả định

Giả sử tổ chức có các billable items sau. Đơn giá được đặt chỉ để thực hành cách tính, không đại diện region hay ngày nào:

| Khoản | Usage giả định | Đơn giá giả định | Chi phí giả định |
| --- | ---: | ---: | ---: |
| NAT instance | 730 giờ | 0,04 USD/giờ | 29,20 USD |
| NAT processed CU | 1.500 CU | 0,03 USD/CU | 45,00 USD |
| EIP outbound của NAT | 500 GB | 0,09 USD/GB | 45,00 USD |
| ALB instance | 730 giờ | 0,02 USD/giờ | 14,60 USD |
| ALB LCU | 1.200 LCU-giờ | 0,008 USD/LCU-giờ | 9,60 USD |
| Public EIP egress của ALB | 700 GB | 0,09 USD/GB | 63,00 USD |
| CDN edge outbound | 2.400 GB | 0,04 USD/GB | 96,00 USD |
| CDN HTTPS requests | 10.000.000 request | 0,005 USD/10.000 request | 5,00 USD |
| OSS origin fetch | 400 GB | 0,02 USD/GB | 8,00 USD |
| **Tổng giả định** | | | **315,40 USD** |

Trong bảng, **NAT CU** được lấy từ traffic xử lý của NAT (bao gồm các chiều theo meter), trong khi EIP outbound là một meter khác. Số 730 giờ chỉ là ước lượng tháng. Không áp dụng hệ số giá này lên hóa đơn thật; nhiều tài nguyên có billing cycle/rounding và unit GB/GiB khác nhau, chưa kể thuế, chiết khấu, reservation hoặc resource plan.

### 10.2. Vì sao chọn đúng biện pháp quan trọng?

Giả sử mục tiêu giảm `C_total` từ 315,40 USD/tháng xuống thấp hơn. Có ít nhất ba chiến lược khác nhau:

1. **Giảm NAT path:** chuyển lưu lượng OSS private đi đúng internal endpoint, giảm processed CU và có thể giảm EIP outbound; phải đo số bytes thực tế của luồng này.
2. **Giảm ALB LCU:** chỉ hiệu quả nếu tối ưu đúng dimension đang chi phối, chẳng hạn byte hoặc new connections.
3. **Tăng CDN hit ratio:** có thể giảm phí origin và tải backend nhưng **không chắc** làm giảm edge outbound fee nếu khách vẫn tải cùng lượng file.

Không được cộng “tiết kiệm 20% NAT + 20% CDN + 20% EIP” như ba tỷ lệ trên cùng một nền chi phí. Hãy tính **mỗi dòng bill** thay đổi bao nhiêu khi hành vi traffic thay đổi, rồi đối soát tổng mới.

### 10.3. Ví dụ cải thiện CDN

Giả sử CDN vẫn phục vụ **2.000 GB/tháng**, chỉ có origin traffic thay đổi:

```text
Origin traffic ban đầu:      2,000 × 20% = 400 GB
Origin traffic sau tối ưu:   2,000 ×  5% = 100 GB
Giảm origin traffic:         400 - 100 = 300 GB

Giả định giá origin:         0.02 USD/GB
Tiết kiệm origin ước tính:   300 × 0.02 = 6 USD
```

Nếu cache tối ưu còn giảm số lần CPU/DB query của origin thì có thể có khoản tiết kiệm khác, nhưng chỉ được ghi nhận khi **đo resource usage hoặc hóa đơn thật**. Nếu nội dung có tỉ lệ không cache được cao hoặc cache phải invalidation thường xuyên, tính toán có thể không đúng.

### 10.4. Chọn KPI đúng: chi phí trên một kết quả nghiệp vụ

Tổng phí mạng có thể tăng khi doanh nghiệp tăng trưởng. Mục tiêu thường nên là giảm:

```text
Network cost per 1,000 successful orders
  = C_network_allocated_to_orders / successful_orders × 1,000

NAT processed GiB / 1,000 external API calls
ALB LCU-hours / 1,000,000 HTTP requests
CDN origin GiB / CDN edge GiB
OSS public egress GiB / downloaded content GiB
```

Phân bổ phí dùng chung (ALB/CDN/NAT) cho đơn hàng phải có quy tắc rõ; không chia toàn bộ CDN marketing images cho API tạo đơn hàng nếu KPI đó không thực sự tạo những bytes ấy.

## 11. Tối ưu bằng thay đổi ứng dụng và giao thức

Không phải mọi cải tiến đều cần thay resource cloud. Với Spring Boot và frontend:

### 11.1. Giảm kích thước payload đúng chỗ

- Phân trang, projection và bỏ field không dùng của JSON API để giảm outbound ALB/EIP.
- Dùng compression phù hợp cho JSON/HTML/text; tránh nén lại hình ảnh JPEG/AVIF đã nén hoặc payload nhỏ đến mức CPU overhead cao hơn lợi ích.
- Chọn ảnh đúng kích thước/format, responsive images và lazy-loading; giảm edge delivery CDN và origin fetch khi khách không tải ảnh không cần thiết.
- Dùng cache headers phù hợp cho static assets; version filenames theo content hash để tránh purge ồ ạt.
- Tránh tự động gửi full debug logs/traces đến dịch vụ ngoài Internet qua NAT; thay bằng pipeline quan sát nội vùng nếu hợp lệ.

### 11.2. Connection reuse và timeout

- HTTP client backend nên dùng connection pooling và keep-alive với giới hạn **max connections**/idle timeout phù hợp.
- Phối hợp HTTP/2 với ALB/edge khi được hỗ trợ, nhưng không giả định nó luôn giảm bill: metrics LCU và CPU phụ thuộc traffic cụ thể.
- Tránh retry không giới hạn và retry đồng bộ. Dùng exponential backoff/jitter và timeout budget.
- Theo dõi `newConnections`, `activeConnections`, request latency và lỗi theo bước rollout; giảm dimension này có thể tăng dimension kia.

### 11.3. Cache đúng ở đúng tầng

| Tầng cache | Phù hợp | Tránh |
| --- | --- | --- |
| Browser cache | Asset versioned, nội dung public ổn định | Dữ liệu nhạy cảm hoặc cần revoke tức thời |
| CDN edge cache | Ảnh/JS/CSS và API public có policy đúng | Nội dung theo user/tenant không được partition an toàn |
| App cache/Tair | Metadata/cấu hình và query đọc nhiều | Lưu kết quả private dưới key không chứa tenant |
| Database query optimization | Giảm số truy vấn và kích thước response | Cache che stale business state hoặc bỏ index/constraint |

Giảm egress phải song hành với **security review**. Một cache key bỏ query parameter để tăng hit ratio có thể làm hai user nhận cùng file dù token/tenant khác nhau.

## 12. Quy trình tối ưu có kiểm chứng trong production

### Bước 1 — Lập baseline ít nhất một chu kỳ tải phù hợp

Thu bill theo ngày/giờ, metrics cùng timezone và business traffic. Ghi số đỉnh weekday, weekend, peak campaign. Tách môi trường prod, staging, sandbox; kiểm tra ALB/EIP/NAT/CDN test còn sống không.

### Bước 2 — Vẽ network/data flow

Cho mỗi luồng `source → destination`, ghi:

- VPC/subnet, DNS endpoint, route table, egress NAT/EIP/ALB/CDN.
- Region/AZ và số bytes theo chiều.
- SSL/TLS, IAM và dữ liệu có nhạy cảm không.
- Billing product/item và owner.

Nếu thiếu lưu lượng kỹ thuật, dùng CloudMonitor/SLS/VPC logs khi dịch vụ hỗ trợ và phù hợp quyền; không bật log toàn traffic vô thời hạn vì bản thân ingestion/index/storage có thể tăng hóa đơn.

### Bước 3 — Tìm 3 khoản chi phí lớn nhất

Ví dụ: `public EIP outbound`, `NAT processed CU` và `CDN back-to-origin`. Xếp theo:

```text
Expected monthly savings
÷ implementation effort + operational risk
```

Đây là tư duy ưu tiên, không phải công thức cộng số vô hướng chuẩn. Ghi cả giả định, mức chắc chắn, owner và yếu tố bảo mật/SLO.

### Bước 4 — Thiết kế một thay đổi nhỏ

Ví dụ đổi `order-api` từ OSS public endpoint sang internal endpoint trong cùng region cho một namespace staging trước; thiết lập guardrail về 5xx, latency, DNS, permission và traffic NAT. Đảm bảo có rollback config.

### Bước 5 — Canary và quan sát

Chỉ tăng phạm vi sau khi: API hoạt động, không phát sinh AccessDenied, latency không tăng, bytes NAT/EIP và OSS meter biến động theo kỳ vọng. Với cache CDN, đo request/byte hit ratio ở cùng nhóm content và so sánh backend origin errors.

### Bước 6 — Đối soát hóa đơn và cập nhật kế hoạch

Chờ billing finalized theo độ trễ sản phẩm. So cùng traffic mix hoặc chuẩn hóa `cost/GB`, `cost/request` và `cost/business event`. Nếu phát hiện chi phí “giảm” chỉ do traffic giảm, không được ghi nhận như kết quả tối ưu kỹ thuật. Tạo action item cho thay đổi tiếp theo.

## 13. Giám sát, budget và chống tăng chi phí bất thường

### 13.1. Những cảnh báo có hành động cụ thể

| Cảnh báo | Nguyên nhân khả dĩ | Hành động đầu tiên |
| --- | --- | --- |
| NAT processed bytes tăng gấp 3 trong 1 giờ | Retry storm, tải từ OSS public, log export | Xác định source subnet và destination, kiểm tra deploy gần nhất |
| EIP/CDT outbound tăng đột biến | API trả file lớn, bot, dữ liệu export | Đối chiếu ALB/OSS/CDN và sự kiện truy cập |
| ALB LCUs tăng dù RPS không tăng | Concurrent keep-alive/websocket, new connection churn, rule changes | Phân tích LCU dimension lớn nhất |
| CDN hit ratio tụt mạnh | TTL, purge, file URL đổi, query string phân mảnh | Kiểm tra rules/origin cache headers và gần thời điểm deploy |
| CDN requests/HTTPS fee tăng | Bot, client polling, cache revalidation | Theo user-agent/IP/rate và chính sách WAF |
| OSS Internet outbound tăng | Client bỏ CDN hoặc backend dùng public endpoint | Kiểm tra Referer/access logs và SDK endpoint |
| Chi phí tăng nhưng metrics không thấy thay đổi | Bill lag, resource plan hết hạn, resource rỗi, đổi billing mode | Đọc Bill Details và ActionTrail |

Nên kết hợp **budget alerts** từ Expenses and Costs với **traffic/usage alerts** gần real-time. Bill không phải công cụ điều phối sự cố tức thời; CloudMonitor có thể thấy throughput spike trước khi tiền xuất hiện trên Cost Analysis.

### 13.2. Tagging và hygiene

Các quy tắc nên được đưa vào IaC/CI:

1. Tài nguyên NAT, EIP, ALB, CDN domain có owner, environment và cost center rõ.
2. Sau test/preview phải dọn ALB, EIP, rule, NAT và các dependency không còn dùng.
3. Có lịch review **unbound EIP** hoặc EIP retention/configuration fee, nhưng không xóa tài nguyên thuộc DR mà chưa phê duyệt.
4. Có quota/cảnh báo usage để phát hiện key bị lộ hoặc traffic bất thường.
5. Tách production và non-production bill để không che khuất resource test.
6. Review resource plan trước hạn, ghi rõ nhóm meter được bao phủ và usage còn lại.

### 13.3. Rủi ro bảo mật khi tối ưu sai

**Không chấp nhận** những biện pháp như:

- Mở bucket OSS public-read chứa hóa đơn riêng tư chỉ để CDN cache dễ hơn.
- Bỏ WAF/ALB auth/SSL hoặc để API public trên ECS vì muốn giảm instance fee.
- Chuyển RDS private sang public endpoint không có kiểm soát.
- Gộp mọi tenant vào một cache key hoặc bỏ authorization headers khỏi cache key khi nội dung thay đổi theo user.
- Tắt log/audit bảo mật bắt buộc để tiết kiệm SLS ingestion.
- Loại redundancy NAT/ALB hoặc đặt mọi backend vào một AZ khi SLO yêu cầu HA.

Tối ưu có chất lượng là giảm **chi phí không tạo giá trị** nhưng vẫn giữ mức độ tin cậy, bảo mật và khả năng truy vết.

## 14. Thực hành: xác định đường network đắt nhất

**Bối cảnh lab:** `order-api` chạy ACK private, file công khai phân phối qua CDN/OSS, public API qua ALB, payment API qua NAT/EIP. Không tạo traffic có chủ đích trên hệ thống thật nếu chưa có quyền và hạn mức kiểm thử.

### Phần A — Chuẩn bị nguồn dữ liệu

1. Chọn account/region và time window 7 ngày có traffic đại diện; có thể dùng số liệu giả lập nếu không có quyền billing thật.
2. Lấy NAT instance-hour, CU processed GiB, EIP outbound GiB, ALB instance-hour/LCU/egress, CDN edge GB/HTTPS requests, OSS origin GB.
3. Ghi riêng traffic `order-api` gọi payment API, OSS internal/public, khách tải ảnh và API JSON.
4. Đối chiếu số tiền trong Bill Details hoặc Cost Analysis, lưu link/bản xuất không có credential.

### Phần B — Xây sơ đồ và ma trận phí

Vẽ đúng các luồng:

```text
Client ──HTTPS API──> Public ALB ──> ACK order-api ──> RDS private
                                     │
                                     ├──> OSS internal (same region)
                                     └──> NAT + EIP ──> Payment API Internet

Client ──static files──> CDN edge ──origin miss──> OSS
```

Đánh dấu sản phẩm tính phí cho **từng mũi tên**, tránh đưa client → ALB vào “NAT processed CU” khi route không qua NAT.

### Phần C — Bài toán số liệu

Từ bảng Mục 10.1, xác định:

- Phần phí đến từ NAT, EIP, ALB, CDN và OSS origin.
- Một thay đổi tăng byte hit ratio từ 80% lên 95% với CDN delivery 2.000 GB làm giảm origin bao nhiêu GB?
- Nếu một dimension LCU giảm còn 2 trong khi dimension lớn nhất vẫn là 6, ALB LCU trong giờ có giảm không?
- Nếu bỏ NAT nhưng chuyển toàn bộ app sang public EIP, khoản nào biến mất và khoản nào vẫn phải tính?
- Nếu OSS bucket đặt khác region với ứng dụng, vì sao nội dung không thể dùng internal endpoint cùng region như ví dụ?

### Phần D — Thử thay đổi có kiểm soát

1. Với bucket test cùng region, cấu hình `order-api` dùng OSS internal endpoint; thử GET/PUT với role được phép, đo request latency.
2. So NAT/EIP traffic trước/sau trong các cửa sổ có cùng tải, xác nhận không có thay đổi route ngoài ý muốn.
3. Với file công khai không nhạy cảm trên CDN lab, tăng TTL hoặc dùng filename theo content hash, đo byte/request hit ratio và origin traffic.
4. Thử thay đổi payload response hoặc connection reuse trên API test, quan sát kích thước response và ALB LCU dimension.
5. Không triển khai bất kỳ thay đổi nào lên production nếu không có review/rollback và giới hạn traffic.

### Phần E — Mẫu báo cáo nghiệm thu

```text
SERVICE_NAME:                    CLOUD_PROVIDERS_ALIBABA
Lesson:                          Tối ưu NAT, load balancer, CDN và egress
Region/account:                  <...>
Analysis period/timezone:        <...>
Traffic use case:                <API / static / payment / OSS>
NAT instance hours / processed:  <... / ... CU>
NAT EIP outbound:                <... GiB>
ALB instance / LCU / EIP:        <... / ... / ...>
CDN edge bytes / requests:       <... / ...>
CDN byte hit / request hit:      <... / ...>
Origin fetch bytes:              <...>
OSS public / internal:           <endpoint, measured usage>
CDT/EIP billing mode:            <...>
Baseline cost:                   <...>
Change + rollback:               <...>
Before/after technical metrics:  <...>
Before/after finalized bill:     <...>
Latency / 5xx / security:        <PASS/FAIL + evidence>
Cost per business event:         <...>
Residual risk and owner:         <...>
```

**Tiêu chí đạt:** phân biệt đúng các meter, có bảng nguồn bill, không đếm nhầm NAT/EIP, nêu một thay đổi giảm bytes hoặc LCU tại dimension liên quan, tính được ví dụ tiết kiệm, chứng minh không gây lỗi ứng dụng/bảo mật và có báo cáo đối soát sau thay đổi.

## 15. Checklist tối ưu chi phí mạng

- [ ] Có inventory NAT, EIP, ALB/NLB/CLB, CDN domain, OSS buckets theo owner/region.
- [ ] Có sơ đồ source-destination và đường public/private cho những luồng chính.
- [ ] Phân biệt NAT processed CU với Internet outbound EIP/CDT.
- [ ] Dùng đúng model LCU của ALB và tìm dimension chi phối trước tối ưu.
- [ ] CDN byte hit ratio và origin traffic được đo trên cùng cửa sổ.
- [ ] Nội dung public static được cache hợp lý, nội dung private không shared-cache sai.
- [ ] OSS internal endpoint chỉ dùng khi nguồn/bucket hỗ trợ cùng region; network/DNS đã kiểm chứng.
- [ ] Các resource plan và billing mode có scope/quota/expiry được kiểm tra.
- [ ] Cross-region replication và transit không bị coi là miễn phí.
- [ ] Có tags và cost center hoặc phương pháp chargeback resource dùng chung.
- [ ] Có cảnh báo traffic spike và budget/cost anomaly.
- [ ] Mọi tối ưu có SLO, bảo mật, rollback và đối soát finalized bill.
- [ ] Preview ALB/EIP/NAT/CDN rules không còn dùng đã được review để dọn.

## 16. Sai lầm thường gặp

1. **Cộng NAT CU vào Internet outbound GiB như hai lượng traffic độc lập:** đây là hai **meter** có thể đo cùng đường đi, nhưng theo quy tắc khác.
2. **Giả định NAT CU vẫn bằng max(new connections, active connections, bytes):** tài liệu NAT hiện hành đã thay đổi cách tính từ 26/09/2025.
3. **Chỉ đọc phí NAT instance, bỏ qua EIP/CDT và processed traffic:** kết luận sai về giá thực của đường outbound.
4. **Cộng bốn LCU dimension của ALB:** mô hình ALB sử dụng giá trị lớn nhất trong giờ, không phải tổng bốn giá trị.
5. **Mua ALB resource plan với hy vọng giảm EIP data transfer:** plan không bao phủ loại phí Internet data transfer đó.
6. **Dùng bảng ALB cho CLB/NLB:** sản phẩm và billing mode khác nhau.
7. **Cho CDN cache dữ liệu riêng tư:** có nguy cơ lộ nội dung user/tenant khác.
8. **Tăng cache hit rồi cho rằng edge GB giảm:** bytes khách hàng tải có thể giữ nguyên; khoản tiết kiệm ở origin.
9. **Dùng ETag làm checksum bảo mật chung:** ETag không nhất thiết là MD5 trong mọi upload; cần checksum phù hợp nếu kiểm tra integrity.
10. **Chuyển OSS public URL thành domain “internal” cho client Internet:** internal endpoint không dành cho client ngoài mạng/region tương ứng.
11. **Coi mọi kết nối private/cross-region đều miễn phí:** giá còn phụ thuộc network product và region.
12. **Lấy số Cost Analysis chưa cập nhật để đánh giá tác động trong 5 phút:** bill có độ trễ; dùng traffic metrics ngay và đối soát sau.
13. **Chọn pay-by-bandwidth theo peak duy nhất:** phải tính tỷ lệ thời gian duy trì và traffic tổng, không chỉ một phút spike.
14. **Gom hết ALB/NAT để giảm instance fee:** có thể tăng blast radius, coupling và điểm nghẽn.
15. **Tắt logs/audit hoặc bỏ WAF để giảm tiền:** rủi ro bảo mật/tuân thủ có thể lớn hơn tiết kiệm.
16. **Không dọn tài nguyên test:** EIP retention và ALB/NAT instance fee có thể tiếp tục phát sinh.

## 17. Câu hỏi tự kiểm tra

1. Tại sao nhìn tổng `2 TB network egress` chưa đủ để ước tính hóa đơn?
2. NAT Gateway có những khoản phí nào ngoài lưu lượng Internet qua EIP?
3. Từ 26/09/2025, NAT CU được tính dựa trên yếu tố nào trong tài liệu hiện hành?
4. NAT xử lý 60 GiB outbound và 40 GiB inbound, bạn dự kiến bao nhiêu processed CU theo mô hình giản lược?
5. EIP pay-by-data-transfer khác pay-by-bandwidth thế nào khi traffic nhiều spike ngắn?
6. CDT là gateway mạng hay dịch vụ tính phí? Có nên mặc định mọi sản phẩm đều được áp quota của CDT không?
7. Một giờ ALB có 4, 6, 3 và 2 LCUs theo bốn dimensions. Số billable LCUs của giờ đó là bao nhiêu?
8. Vì sao giảm new connections không chắc giúp giảm tiền nếu concurrent connections đang là dimension lớn nhất?
9. Với CDN phục vụ 2.000 GB và origin fetch 400 GB, byte hit ratio xấp xỉ bao nhiêu?
10. Khi byte hit ratio tăng 80% lên 95% với cùng edge traffic, những khoản phí nào có thể giảm, khoản nào không tự giảm?
11. Tại sao dữ liệu OSS cùng region nên dùng internal endpoint khi được hỗ trợ? Những khoản phí OSS nào vẫn còn?
12. Một ứng dụng ở `ap-southeast-1` truy cập OSS bucket ở region khác, liệu có mặc nhiên dùng internal endpoint cùng region để miễn phí không?
13. Vì sao không được dùng cùng cache key cho hai request mang dữ liệu riêng của hai tenant?
14. Cost Analysis và CloudMonitor khác nhau như thế nào khi theo dõi đột biến phí trong một giờ?
15. Khi tối ưu làm bill giảm 15% nhưng HTTP 5xx tăng từ 0,1% lên 3%, bạn kết luận gì?
16. Hãy đề xuất ba thay đổi cho hệ thống có ảnh public qua ALB, pod thường xuyên tải OSS bằng endpoint public và CDN hit ratio thấp.

## 18. Tài liệu chính thức để đối chiếu

Các tài liệu dưới đây là cơ sở kiểm tra cơ chế, phạm vi billing và khả năng hỗ trợ ở **thời điểm/region triển khai**. Không coi ví dụ đơn giá trong bài là giá hiện hành:

- [Alibaba Cloud — NAT Gateway billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing): instance fee, CU processed traffic và EIP tính riêng.
- [Alibaba Cloud — ALB billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): instance fee, LCU theo bốn dimensions và Internet egress.
- [Alibaba Cloud — ALB billing overview](https://www.alibabacloud.com/help/en/slb/application-load-balancer/billing-overview): billing modes và resource plan.
- [Alibaba Cloud — ALB resource plans](https://www.alibabacloud.com/help/en/slb/application-load-balancer/introduction-to-alb-resource-plans): scope khấu trừ, không bao gồm Internet data transfer.
- [Alibaba Cloud — CDN billing overview](https://www.alibabacloud.com/help/en/cdn/product-overview/billing-overview): basic và value-added billing.
- [Alibaba Cloud — Improve CDN cache hit ratios](https://www.alibabacloud.com/help/en/cdn/use-cases/increase-the-cache-hit-ratios-of-alibaba-cloud-cdn): byte/request hit ratio, cache và origin.
- [Alibaba Cloud — OSS traffic fees](https://www.alibabacloud.com/help/en/oss/traffic-fees): Internet outbound, CDN origin traffic và internal endpoint.
- [Alibaba Cloud — OSS access domains and network](https://www.alibabacloud.com/help/en/oss/user-guide/access-and-network-overview): private/internal endpoint cùng region.
- [Alibaba Cloud — EIP billing FAQ](https://www.alibabacloud.com/help/en/eip/billing-faq): Internet inbound/outbound và IP retention fee.
- [Alibaba Cloud — CDT billing](https://www.alibabacloud.com/help/en/cdt/billing-1): sản phẩm đủ điều kiện, Internet và cross-region transfer.
- [Alibaba Cloud — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/): phân tích theo resource/billing item và độ trễ dữ liệu hóa đơn.
- [Alibaba Cloud — Cost allocation tags](https://www.alibabacloud.com/help/en/user-center/cost-label): gắn tag và phân bổ chi phí.

**Điểm cần ghi nhớ:** tối ưu chi phí NAT, load balancer, CDN và egress bắt đầu từ **đường đi của byte và meter được ghi vào bill**. NAT có **instance + processed CU**, EIP/CDT đo **Internet traffic** theo mode, ALB có **instance + LCU + public EIP**, CDN có **edge delivery + dịch vụ bổ sung** và có thể phát sinh **origin traffic** ở OSS/ALB. Sử dụng endpoint nội bộ đúng vùng, cache an toàn, connection reuse và phương thức tính phí phù hợp có thể giảm chi phí; kết quả chỉ được công nhận khi có **baseline, SLO/bảo mật đạt và đối soát hóa đơn sau thay đổi**.
