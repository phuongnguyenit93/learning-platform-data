# Lập TCO và kiểm chứng chi phí trước khi mở rộng hệ thống trên Alibaba Cloud

## 1. Bối cảnh, mục tiêu và cách học

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học triển khai và vận hành ứng dụng trên **Alibaba Cloud**: tài khoản và phân quyền **RAM**, mạng **VPC**, máy chủ **ECS**, lưu trữ **OSS**, cơ sở dữ liệu **RDS**, container **ACK**, serverless và các luồng tích hợp sự kiện. Khi hệ thống tăng từ vài nghìn lên hàng triệu giao dịch, việc bổ sung ECS hoặc tăng replicas chỉ là một phần của chi phí. Các hóa đơn còn có thể phát sinh từ truyền dữ liệu ra Internet, ALB, NAT, backup, snapshots, log, hoạt động bảo mật, thời gian kỹ sư, cam kết mua tài nguyên và cả chi phí vận hành sự cố.

**Total Cost of Ownership (TCO)** là tổng chi phí sở hữu, triển khai, vận hành, bảo vệ và kết thúc vòng đời một hệ thống **trong một khoảng thời gian rõ ràng**. TCO trả lời câu hỏi rộng hơn hóa đơn cloud: liệu tăng quy mô có hợp lý với tăng trưởng doanh thu/giá trị nghiệp vụ và các yêu cầu độ tin cậy hay không?

Bài học thuộc chương **Quản lý chi phí**, tập trung vào **“Lập TCO và kiểm chứng chi phí trước khi mở rộng hệ thống”**. Sau bài học, người học có thể:

1. Xác định **phạm vi, kỳ tính, đơn vị tiền tệ, giả định tải và quyền sở hữu chi phí** để không bỏ sót tài nguyên liên quan.
2. Xây bảng TCO gồm **compute, database, storage, network, backup/DR, security, observability, nhân công, migration và commitments**, phân biệt CapEx/OpEx theo cách hạch toán tổ chức.
3. Quy đổi RPS, số giao dịch, kích thước payload, retention và autoscaling thành **driver sử dụng (node-hours, GB-month, requests, LCU/CU, GB egress)**.
4. Lập các kịch bản **baseline, tăng trưởng và đỉnh tải**, tách chi phí cố định, biến đổi và chi phí theo bậc năng lực.
5. Kiểm chứng dự toán bằng **Alibaba Cloud Expenses and Costs, Bill Details, Cost Analysis, Cost Allocation Tags/Financial Units**, số liệu vận hành thực tế và báo giá theo region.
6. Tính **unit economics** như USD/1.000 đơn hàng hợp lệ, USD/1 triệu request và chi phí tăng thêm cho mỗi 1.000 giao dịch.
7. Đặt **budget, cảnh báo, điều kiện go/no-go, cách thu hồi tài nguyên thử nghiệm** và kiểm tra sau mở rộng để tránh chi phí bất ngờ.

**Tình huống xuyên suốt:** hệ thống Spring Boot `order-platform` phục vụ API trên **ACK**, worker trên ECS, dữ liệu giao dịch tại **ApsaraDB RDS MySQL**, object tại **OSS**, lưu cache ở Redis/Tair, dùng ALB và NAT, log/trace bằng SLS/ARMS và lưu bản backup phục hồi. Nhóm muốn tăng thông lượng từ 30 triệu request/tháng lên 90 triệu request/tháng và cần đề xuất ngân sách, kiểm thử tải, đánh giá SLO và kiểm chứng hóa đơn trước khi mở rộng production.

> **Quan trọng:** tất cả **đơn giá bằng USD** và các con số TCO trong bài là **số giả lập để dạy cách tính**, không phải giá niêm yết, báo giá hay cam kết từ Alibaba Cloud. Giá thật thay đổi theo region, thời điểm, phiên bản sản phẩm, hình thức thanh toán, thuế, ngoại tệ, coupon và hợp đồng. Không mua gói cam kết hoặc mở rộng production chỉ dựa trên bảng mô phỏng.

## 2. Phân biệt giá niêm yết, hóa đơn, dự toán và TCO

| Khái niệm | Định nghĩa | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **List price** | Giá tham chiếu sản phẩm theo region/edition | Đơn giá ECS theo giờ | Có thể khác giá thanh toán thực tế |
| **Quotation / pricing estimate** | Giá ước tính cho cấu hình/tải giả định | Cấu hình 8 ECS + RDS + ALB | Không đo chính xác usage chưa biết |
| **Actual billed cost** | Giá trị đã được lập hóa đơn theo kỳ và loại phí | Bill Details của resource thật | Dữ liệu trong kỳ chưa chắc đã final |
| **Amortized cost** | Phân bổ khoản trả trước/cam kết cho thời gian hoặc tài nguyên sử dụng | Subscription chia 12 tháng để tính unit cost | Khác dòng tiền trả ngay; phương pháp tùy báo cáo |
| **Marginal cost** | Chi phí phát sinh khi thêm một đơn vị tải/khách hàng | Thêm 1 triệu request/tháng | Không nhất thiết tuyến tính do autoscaling theo bậc |
| **TCO** | Tổng sở hữu toàn vòng đời gồm cloud và chi phí khác | Cloud + kỹ sư + DR + kiểm thử + migration | Phải công bố phạm vi, tránh vừa tính thật vừa tính giả |

Một **hóa đơn ECS rẻ hơn** chưa đủ chứng minh TCO thấp hơn. Ví dụ giảm một ECS có thể làm p99 tăng, tăng lỗi đặt hàng, gây mất doanh thu hoặc vi phạm RTO; chi phí sự cố và vận hành cao hơn mức tiết kiệm. TCO là một **mô hình ra quyết định có giả định**, không phải con số “đúng tuyệt đối”.

### 2.1. Ba góc nhìn tài chính không được trộn

- **Cash flow:** tiền thực trả vào ngày mua subscription, savings plan hoặc resource plan.
- **Economic cost:** phân bổ chi phí theo kỳ sử dụng, kể cả khoản trả trước/cam kết không dùng hết.
- **Invoice payable:** số tiền phải thanh toán trên hóa đơn với discount/credit/tax tùy quy định.

Một tài nguyên được Savings Plan bù trừ có thể có **pay-as-you-go list cost** dương nhưng khoản phải trả thêm gần bằng 0 ở billing item; **đừng coi tài nguyên đó miễn phí trong TCO** vì commitment đã có chi phí cơ hội hoặc đã được thanh toán.

## 3. Chốt phạm vi và kỳ phân tích trước khi lấy giá

### 3.1. Mẫu phạm vi TCO

```yaml
# Schema lập kế hoạch nội bộ, KHÔNG phải API Alibaba Cloud.
study_id: tco-order-platform-2026
owner: platform-finops
business_owner: order-commerce
target_region: ap-southeast-1
currency: USD
horizon_months: 36
days_per_model_month: 30
hours_per_model_month: 720
environment_scope: [production, staging, disaster-recovery]
architecture:
  application: spring-boot
  runtime: ACK-managed
  database: RDS-MySQL
  storage: OSS
  networking: [ALB, NAT, EIP]
  observability: [SLS, ARMS, CloudMonitor]
  backup: [RDS-backup, ECS-snapshot, OSS-versioning]
scenarios: [baseline, growth, burst]
pricing_basis: "Synthetic for learning, replace with verified quote"
tax_policy: "Exclude taxes, calculate separately"
exclusion_register:
  - "Legacy datacenter sunk cost, unless migration comparison needs it"
approval_roles: [engineering-owner, SRE, security, finance]
```

**Kỳ phân tích 36 tháng** phù hợp để đánh giá kiến trúc lâu dài, nhưng phải có bảng **dòng tiền từng tháng** nếu dùng commitment trả trước. Với sản phẩm có mức sử dụng theo giờ, chọn 720 giờ cho **tháng mô phỏng 30 ngày**; khi đối chiếu hóa đơn thật dùng số giờ lịch, múi giờ của billing và billing cycles đúng thực tế.

### 3.2. Chốt ranh giới hệ thống

Gồm các thành phần **trực tiếp** phục vụ order-platform và **phần phân bổ** của tài nguyên dùng chung:

- **Production:** ECS/ACK worker nodes, RDS, OSS, ALB/NAT/EIP, network, log/monitoring, bảo mật.
- **Non-production:** staging, QA, test, CI builders, dữ liệu thử, environment dùng cho kiểm thử tải.
- **Resilience:** HA multi-zone, backup, DR region, snapshot, retention và diễn tập.
- **Dịch vụ chung:** VPC shared NAT, DNS, SLS Project, ARMS, KMS, WAF/Cloud Firewall, cache, queue khi dùng.
- **People and operations:** kỹ sư on-call, incident response, patching, migration, audit/compliance.
- **Lifecycle:** triển khai ban đầu, đào tạo, thay đổi kiến trúc, decommission/exit hoặc chi phí chuyển dữ liệu.

Không cộng “toàn bộ NAT của tài khoản công ty” vào dự án nếu nhiều hệ thống dùng chung; cần phương pháp **allocate shared cost** theo lưu lượng, node-hours, request hoặc tỉ lệ được phê duyệt. Ngược lại, không bỏ qua toàn bộ shared cost vì “một nhóm khác thanh toán”.

### 3.3. Inventory có thể kiểm toán

| Cột | Ví dụ | Nguồn xác minh |
| --- | --- | --- |
| `account_id / region` | Tài khoản prod, Singapore | Resource Directory, console |
| `resource_id / type` | ECS `i-...`, OSS bucket, RDS ID | Asset inventory/API |
| `environment` | production/staging/DR | Tags, account/CMDB |
| `service_owner` | order-platform | Tag `service`/Cost Center |
| `billing_owner` | finance-unit-commerce | Financial Units/Cost Allocation |
| `configuration` | CPU/RAM, disk GiB, class, AZ | ECS/RDS/OSS/ACK details |
| `billing_method` | Subscription, PAYG, Spot, Savings Plan | Bill Details, Orders |
| `usage_driver` | instance-hours, GB-month, requests | Billing item + monitoring |
| `monthly_billed / amortized` | Giá trị được xuất thực tế | Cost Analysis/Cost Details |
| `shared_allocation_method` | 30% theo egress | Quy tắc cost allocation |
| `pricing_timestamp` | UTC + region + source | Báo giá/bảng giá tại thời điểm tính |

Dùng **physical resource ID** để map bill và actual assets. Chỉ nhìn nhãn display name không đủ, vì resource có thể được đổi tên hoặc tái tạo.

## 4. Dự báo tải: từ nghiệp vụ sang đơn vị đo tính phí

### 4.1. Workload profile phải có nhiều chiều

Chỉ biết “90 triệu request/tháng” không đủ để sizing. Cần tối thiểu:

1. **Request mix:** GET read, POST write, upload/download, sync/async.
2. **Traffic shape:** average RPS, P95/P99 1 phút, hệ số peak, weekend/seasonal campaigns.
3. **Payload size:** trung bình và p95 request/response, tỉ lệ gzip/CDN/cache.
4. **Service time:** CPU-ms/request, DB queries/request, external calls/request.
5. **Storage growth:** GB mới/ngày, tỉ lệ versioning, số ngày giữ object/log/backup.
6. **Concurrency:** arrival rate × latency, connection pools và HTTP keep-alive.
7. **Resilience:** yêu cầu multi-zone, RTO/RPO, replica tối thiểu và capacity dự phòng.
8. **Business volume:** số đơn hợp lệ, tỉ lệ chuyển đổi, chi phí/đơn thay vì chỉ API requests.

### 4.2. Các công thức cơ sở

```text
request_per_month = avg_rps × seconds_per_day × days_per_month

avg_rps = request_per_month / (30 × 86,400)

peak_rps = avg_rps × peak_factor
# Không đồng nghĩa peak CPU = avg CPU × peak_factor;
# còn phụ thuộc request mix và xử lý bất đồng bộ.

internet_egress_GiB =
    total_response_bytes_to_internet / 2^30

monthly_node_hours =
    SUM(nodes_in_each_time_bucket × hours_in_that_bucket)

monthly_storage_GiB_month =
    SUM(stored_GiB × hours_stored) / hours_in_month

monthly_request_cost =
    billable_requests × verified_price_per_request

total_BOM_cost =
    SUM(resource_usage_quantity × unit_price_in_matching_units)
```

Cần phân biệt **GB (10^9 bytes)** và **GiB (2^30 bytes)**; tài liệu sản phẩm có thể dùng các hệ đơn vị khác nhau. Dùng **đơn vị ghi trên billing item** thay vì tự nhân đôi. Ví dụ thành phần network có thể tính byte egress, LCU/CU theo công thức riêng và phí EIP; việc cùng lưu lượng tham gia nhiều **phí khác loại** không phải lập hóa đơn trùng, nhưng không tự tính **hai lần cùng một phí egress**.

### 4.3. Ví dụ quy đổi tải

Giả định có **30.000.000 API requests/tháng**, 30 ngày:

```text
average RPS = 30,000,000 / 2,592,000 ≈ 11.57 RPS

peak_factor = 12  =>  peak RPS giả định ≈ 139 RPS

response trung bình = 20 KiB / request
uncompressed outbound ≈
  30,000,000 × 20 × 1,024 / 1,073,741,824
  ≈ 572.2 GiB/tháng

Nếu CDN cache 40% payload và gzip giảm thêm 30%
trên phần còn lại, egress tại origin chỉ là một ước lượng
cần đo với distribution/headers thực tế, không nhân hệ số
một cách máy móc cho mọi request.
```

Khi tăng lên 90 triệu request/tháng, **không được** mặc định số node, lượng data egress hoặc số DB queries tăng chính xác 3 lần: cache hit, batch processing, HPA thresholds, SQL plans và connection pooling có thể làm đường chi phí **phi tuyến**.

## 5. Bản đồ các mục tính phí Alibaba Cloud cần đưa vào TCO

### 5.1. Compute: ECS và ACK

| Thành phần | Driver tính phí | Chi phí thường quên |
| --- | --- | --- |
| **ECS compute** | Instance family/type, region, usage duration, billing method | CPU/RAM idle vẫn có phí khi instance đang tồn tại và billable |
| **ECS system/data disk** | ESSD/disk type, capacity, performance tier, snapshots | Storage có thể còn tính phí khi compute đã stop tùy cấu hình |
| **EIP/public traffic** | Bandwidth hoặc traffic tùy loại thanh toán | Cross-zone/Internet egress, phí EIP không biến mất vì có NAT |
| **ACK managed cluster** | Cluster management fee với loại cluster tính phí | Managed Pro cluster fee **ngoài** ECS worker nodes |
| **ACK node pools** | ECS nodes/node-hours, disk/storage | Overprovisioning, cluster autoscaler maxNodes, daemonsets |
| **ACK dedicated cluster** | Master/control-plane ECS do người dùng quản lý và worker ECS | Managed Pro và dedicated có cấu trúc chi phí khác |
| **Container images** | ACR edition, image storage/pull và tính năng bổ sung | Scan/replication/traffic cross-region |
| **Elastic Container Instance/ECI** nếu dùng | Pod/container resource và usage | Khác bài toán pricing với ECS node pool |

Theo tài liệu ACK 2026, **ACK managed Pro** có **cluster management fee** bên cạnh cloud resources; managed Basic và dedicated có cách tính khác. Đừng đưa cùng một phí cluster management vào tất cả editions. Với ACK dedicated, compute control plane có thể là ECS của khách hàng. Phải đọc bill đúng **cluster type** đang chạy.

### 5.2. Cơ sở dữ liệu và cache

| Thành phần | Driver | Lưu ý về TCO |
| --- | --- | --- |
| **RDS MySQL** | Instance compute/storage, billing method, HA/replicas | Read-only instances và database proxy có thể tính phí riêng |
| **RDS backup** | Backup storage vượt quota, log retention, cross-region backup | RPO nhỏ thường kéo theo log/retention dài và nhu cầu DR |
| **SQL Audit/Explorer/monitoring** | Tính năng/tần suất theo edition | Bật audit không miễn phí trong mọi lựa chọn |
| **Tair/Redis** | Instance tier/capacity/traffic theo sản phẩm | Cache rẻ hơn DB chưa chắc nếu cache quá lớn hoặc thấp hit ratio |
| **Queue/Event service** | Publish/consume requests, messages, storage, throughput/edition | Retry/DLQ và retention khi lỗi kéo dài |

**Không cắt backup hoặc HA chỉ để đạt ngân sách** khi RPO/RTO và chính sách bảo vệ dữ liệu yêu cầu. Phải báo rõ sự đánh đổi về độ tin cậy và rủi ro doanh thu.

### 5.3. OSS và vòng đời dữ liệu

OSS có nhiều thành phần phí: **storage duration**, requests (PUT/GET/LIST theo quy tắc), **Internet outbound traffic**, retrieval/early deletion của một số storage classes, transfer acceleration, image processing, replication và tính năng gia tăng. Ghi theo:

```text
OSS_monthly_cost =
  SUM(storage_by_class_GiB_month × rate_per_class)
  + SUM(request_count_by_type × rate_per_request_type)
  + internet_outbound_GB × applicable_egress_rate
  + retrieval_or_early_deletion_when_applicable
  + replication_and_value_added_services
```

Object Versioning tăng lượng dữ liệu của **noncurrent versions**; lifecycle policy cần kiểm tra minimum storage duration của các class lưu trữ lạnh. Tính chi phí **truy xuất và thời gian khôi phục** trước khi chuyển toàn bộ hóa đơn đang cần đọc nhanh sang class rẻ hơn.

### 5.4. ALB, NAT Gateway, mạng

- **ALB:** gồm **instance fee**, **Load Balancer Capacity Unit (LCU) fee** và phí Internet data transfer cho ALB public thông qua EIP theo cấu hình. LCU theo các chiều **new connections, concurrent connections, processed bytes, rule evaluations**; không suy LCU chỉ từ request count.
- **NAT Gateway:** có **instance fee + Capacity Unit (CU) fee**, Internet NAT Gateway còn dùng EIP với billing riêng. Công thức CU và mức tính có thể thay đổi theo thời điểm; kiểm tra tài liệu NAT chính thức mới nhất.
- **EIP và Internet traffic:** giá phụ thuộc vùng, billed bandwidth/traffic, kết nối và network path.
- **Inter-region/cross-zone:** chi phí network/replication/transfer có thể tăng khi dùng DR, đa vùng hoặc gửi data giữa các sản phẩm.
- **CDN/WAF/Cloud Firewall/DDoS:** là chi phí bảo mật, truyền dữ liệu và license riêng theo thiết kế.

**Không cộng dồn “GB traffic × 3 đơn giá” mà chưa xem đường đi gói tin.** Vẽ tuyến `Client → ALB → ACK → NAT/OSS/RDS` và đánh dấu **phần nào tạo phí nào**, sản phẩm nào lập hóa đơn.

### 5.5. Observability, security, DR và vận hành

- **SLS:** ingestion, index, storage, log retention, query/transfer theo edition/chế độ; volume log tăng theo request.
- **ARMS/CloudMonitor:** tracing, APM, alerts, dashboards/paid features nếu kích hoạt; sampling giảm data không có nghĩa giảm nhu cầu quan sát quan trọng.
- **Security Center/KMS/WAF:** protection edition, keys/API requests, audit và tính năng bảo vệ dữ liệu.
- **Snapshots/Cloud Backup/DR:** backup storage, cross-region replication, restore drills và warm standby.
- **CI/CD:** build minutes, test/staging clusters, image registry, runners, artifacts.
- **Human operations:** trực SRE, cập nhật Kubernetes/OS, điều tra sự cố, audit, đào tạo, chuyển đổi kiến trúc.

Nếu nhiều sản phẩm có phí đặc thù theo quota/edition, ghi **hạng mục kiểm chứng** thay vì tự đoán đơn giá.

## 6. Công thức TCO toàn vòng đời

### 6.1. Tách chi phí một lần và chi phí định kỳ

```text
TCO(horizon_months) =
    initial_migration_and_setup
  + SUM_over_months(
        cloud_compute
      + database_and_cache
      + object_and_block_storage
      + networking_and_public_egress
      + security_observability_backup_DR
      + licenses_support
      + operations_people_allocation
      + other_verified_items
    )
  + end_of_life_decommission_and_exit
  + risk_contingency_if_in_scope

cloud_component_monthly =
    fixed_or_committed_component
  + usage_driven_component
  + burst_and_overage_component
  + attributable_shared_cost
```

**Không nhân đôi khoản trả trước:** nếu bảng tháng đã có amortized commitment, đừng cộng thêm toàn bộ subscription upfront vào TCO kinh tế. Dòng tiền cần một bảng riêng ghi **khi nào chi ra tiền**. Cũng không cộng đồng thời chi phí “ECS PAYG list price” và “giá được Savings Plan bù” cho cùng node-hours.

### 6.2. CapEx/OpEx và nhân công

Trong báo cáo quản trị:

- Chi phí cloud vận hành định kỳ thường được theo dõi như **OpEx**, nhưng cách phân loại kế toán phải theo chuẩn và chính sách tổ chức.
- Chi phí migration/thiết lập, license trả trước, nhân công xây dựng ban đầu có thể được hạch toán khác nhau.
- Đối với TCO ra quyết định, **giá trị thời gian kỹ sư** cần được tính kể cả khi không có hóa đơn nhà cung cấp riêng.

Ví dụ: 0,25 FTE platform/SRE × cost fully loaded USD 4.000/FTE/tháng = **USD 1.000/tháng** chi phí nhân công phân bổ, *chỉ là ví dụ*. Không cộng toàn bộ lương team cho mọi ứng dụng nếu người đó vận hành nhiều dịch vụ.

### 6.3. Chi phí dự phòng và rủi ro

Một **contingency reserve** có thể được đặt, ví dụ 10–15% phần chi phí chưa chắc chắn, nhưng phải ghi rõ khoản nào được áp dụng. Không dùng phần trăm tùy tiện như “giá Alibaba Cloud”. Phần dự phòng **không thay** kế hoạch DR, SLO, security control hoặc đàm phán hợp đồng.

Tách hai biến khác nhau:

1. **Expected service cost:** dự toán vận hành theo giá và driver.
2. **Expected loss/risk exposure:** xác suất × hậu quả của sự cố, với bất định lớn, phục vụ so sánh phương án.

Không “bù” việc thiếu backup/HA bằng một dòng contingency rồi cho rằng hai kiến trúc có cùng mức độ an toàn.

## 7. Ví dụ tính TCO theo ba kịch bản

### 7.1. Giả định duy nhất cho bài tập

**Tất cả giá dưới đây là giả định, không phải giá Alibaba Cloud:**

- Một node ECS được quy đổi **USD 80/720 node-hours** trong tháng mô phỏng (giả lập gồm compute, chưa tách hết disk).
- **Baseline:** 4 nodes chạy 720 giờ; **30 triệu requests/tháng**.
- **Growth:** 8 nodes chạy 720 giờ; **90 triệu requests/tháng**.
- **Burst:** 4 nodes chạy cả tháng + **8 nodes bổ sung chạy 6 giờ/ngày × 30 ngày**; **60 triệu requests/tháng**.
- Các khoản RDS, OSS, ALB/NAT, Internet egress, monitoring, backup và people là **định mức giả lập từng kịch bản**, không phải hàm giá chính thức.
- Một ACK managed Pro cluster giả lập có khoản cluster management **USD 70/tháng**. Mục đích chỉ để thể hiện đây là **dòng phí riêng**, không ám chỉ mức niêm yết.
- Đơn giá đã quy đổi theo cùng tiền tệ USD, **chưa tính thuế, không có voucher/commitment** trong bảng mô phỏng.

```text
Compute baseline = 4 × 720 × (80/720) = USD 320

Compute growth   = 8 × 720 × (80/720) = USD 640

Compute burst    = (4×720 + 8×6×30) × (80/720)
                 = 4,320 node-hours × (80/720)
                 = USD 480
```

### 7.2. Bảng chi phí tháng giả lập

| Hạng mục (USD/tháng, **giả định**) | Baseline 30M req | Growth 90M req | Burst 60M req |
| --- | ---: | ---: | ---: |
| ECS/ACK nodes theo node-hours | 320 | 640 | 480 |
| ACK cluster management | 70 | 70 | 70 |
| RDS/cache | 300 | 450 | 300 |
| OSS + storage/requests | 100 | 150 | 130 |
| Internet egress | 120 | 360 | 260 |
| ALB/NAT/EIP & network | 90 | 150 | 180 |
| SLS/ARMS/CloudMonitor | 60 | 130 | 110 |
| Backup/DR/security allocation | 80 | 120 | 90 |
| Operations/engineering allocation | 350 | 500 | 400 |
| **Tổng chi phí/tháng** | **1.490** | **2.570** | **2.020** |
| **USD/1 triệu request** | **49,67** | **28,56** | **33,67** |

**Kiểm tra tổng:** baseline = `320+70+300+100+120+90+60+80+350=1.490`; growth = `640+70+450+150+360+150+130+120+500=2.570`; burst = `480+70+300+130+260+180+110+90+400=2.020`.

Đây là mô hình **minh họa phép tính**, không suy ra cloud thật sẽ có unit cost giảm theo mức này. Chú ý **growth** có cost/request thấp hơn vì phần chi phí cố định phân bổ trên nhiều request; đồng thời **total bill vẫn tăng**.

### 7.3. TCO 36 tháng cho một kịch bản không đổi

Nếu chi phí baseline 1.490 USD/tháng giữ nguyên 36 tháng, migration/setup một lần là USD 3.000 và decommission/exit là USD 1.000 (đều giả định):

```text
36-month TCO before contingency =
    36 × 1,490 + 3,000 + 1,000
  = USD 57,640

Nếu đặt contingency 15% trên toàn bộ số này để minh họa:
  contingency = 0.15 × 57,640 = USD 8,646
  planning total = USD 66,286
```

Đây **không phải forecast thực tế**: traffic, đơn giá, chi phí nhân công, chiết khấu và exchange rate sẽ thay đổi. Khi tính dự toán thật, lập **cash flow từng tháng** theo growth curve và discount contract, không chỉ nhân một monthly snapshot với 36.

### 7.4. Marginal cost và hiệu quả mở rộng

Với hai kịch bản baseline và growth giả định:

```text
Delta total monthly cost = 2,570 - 1,490 = USD 1,080
Delta requests           = 90M - 30M = 60M

Marginal cost trên 1 triệu requests bổ sung =
  1,080 / 60 = USD 18 / 1 triệu requests
```

Không suy từ ví dụ rằng mỗi 1 triệu request thực tế chỉ tốn USD 18. Nếu phải nâng RDS tier, mở thêm AZ, tăng quota hoặc trả phí network theo bậc, **marginal cost tăng vọt tại ngưỡng**. Sử dụng **load testing** để tìm breakpoint.

## 8. Kiểm chứng đơn giá trên Alibaba Cloud trước khi chốt mô hình

### 8.1. Quy trình báo giá

1. Chọn **region và zone**, billing currency, sản phẩm/edition, loại tài nguyên.
2. Trong Alibaba Cloud **Pricing Calculator / trang mua sản phẩm / bảng giá chính thức**, ghi cấu hình và quantity ở đúng đơn vị.
3. Kiểm tra **PAYG, subscription, spot, savings plans, resource plans và reserved instances** khi thật sự áp dụng.
4. Với mỗi hạng mục, ghi **giá theo giờ/tháng, đơn vị (GB/GiB/LCU/CU/requests), thời điểm, đường dẫn nguồn và hạn sử dụng**.
5. Thêm network routes, egress, log, backup, load balancer và charge của dịch vụ đi kèm.
6. Đánh dấu **chưa có giá** nếu chưa xác định; không “làm tròn bằng 0”.
7. Dùng **bảng chi phí sau discount/tax** riêng, tránh trộn giá niêm yết với giá payable.

Ví dụ record báo giá nội bộ:

```yaml
# Chỉ là mẫu thu thập báo giá, không có API key hay giá thật.
item: ACK_ECS_worker
region: ap-southeast-1
sku: "<actual-instance-family-and-size>"
billing_method: pay-as-you-go
usage_unit: node-hour
unit_price_usd: null
quote_url: "<actual-official-product-page>"
verified_at_utc: null
quantity_driver: "nodes * runtime_hours"
discount_assumption: "none until contract verified"
owner: platform-finops
confidence: pending
```

### 8.2. Cần tách rõ hình thức mua tài nguyên

| Phương thức | Thích hợp | Điều kiểm chứng trước khi dùng |
| --- | --- | --- |
| **PAYG** | Tải mới, cần linh hoạt hoặc thử nghiệm | Phí thực mỗi giờ, storage/network liên quan, stop/release |
| **Subscription** | Tải tương đối ổn định, có kế hoạch dài hạn | Trả trước, gia hạn, refund/upgrade conditions, unused capacity |
| **Savings Plans** | Cam kết mức chi tiêu giờ cho ECS/ECI PAYG được hỗ trợ | Thời hạn 1/3 năm, coverage, utilization, không áp dụng Spot |
| **Reserved Instances** | Discount cho ECS PAYG matching theo thông số | Scope/region/instance matching, quyền lợi và thời hạn |
| **Spot** | Jobs có checkpoint, có thể gián đoạn | Giá dao động, interruption/reclamation, thời gian hoàn thành |
| **Resource plans** | OSS/ALB/NAT hoặc item được hỗ trợ có usage ổn định | **Đúng loại fee** được offset, expiry và phần overage |

**Savings Plan không phải capacity reservation.** Không mua commitment để “bảo đảm ECS có sẵn” khi bạn thực sự cần capacity/reservation; xem khả năng bảo đảm của sản phẩm tương ứng. Cũng không mua gói 1–3 năm trước khi đo traffic đủ để phân biệt baseline ổn định với peak.

### 8.3. Nguyên tắc về giá 2026

Theo tài liệu ECS 2026, **Savings Plans** có phạm vi ECS/ECI PAYG được hỗ trợ và **không bù trừ Spot**. Spot có khả năng bị reclaim; sử dụng cho job không trạng thái hoặc có checkpoint. ACK managed Pro có phí quản lý cluster riêng, trong khi các nodes và nhiều sản phẩm kèm theo tính phí khác. ALB LCU và NAT CU phải lấy đúng công thức và billable dimensions của ngày ước tính.

**Không cố định mức USD/giờ vào tài liệu kiến thức:** nếu cần số tiền chính xác, tính trực tiếp từ giá trong tài khoản mua, hợp đồng và region tại thời điểm dự án quyết định.

## 9. So sánh kiến trúc trước khi scale

### 9.1. Giữ nguyên ECS, mở rộng ACK hay dùng serverless?

| Kiến trúc | Lợi thế có thể có | Chi phí/rủi ro cần đo |
| --- | --- | --- |
| **ECS thuần + SLB** | Đơn giản hơn với ít service, ổn định 24/7 | Quản lý OS/patching/HA, scaling và capacity dự phòng |
| **ACK managed Pro + ECS nodes** | Rolling update, HPA, cluster autoscaler, multi-service | Cluster fee, worker capacity, overprovisioning, DaemonSet, node/network |
| **ACK + ECI/virtual nodes** | Burst theo container không phải giữ tất cả ECS node 24/7 | Unit cost/limits theo profile; init/pull image, networking |
| **Function Compute (FC)** nếu workload phù hợp | Charge theo mức dùng cho event-driven/nhàn rỗi | Cold start, execution duration, concurrency, request cost, limits |
| **Hybrid fixed + burst/Spot** | Giảm chi phí ở phần tải chịu được gián đoạn | Workload placement, reclaim, fallback capacity và độ tin cậy |
| **Managed RDS vs self-hosted DB** | RDS giảm nhiều công vận hành và có HA/backup | Giá compute/storage/add-ons; giới hạn tùy engine |

Không phải ứng dụng Java nhiều traffic luôn nên dùng serverless; cold starts, request duration, memory requirements và concurrency có thể tăng chi phí/latency. Đặt **cùng input workload và cùng SLO/RTO/RPO** khi so sánh, nếu không kết luận TCO không công bằng.

### 9.2. So sánh chi phí không được đánh đổi độ tin cậy một cách âm thầm

Ví dụ phương án A dùng 1 node, phương án B dùng 3 nodes multi-AZ. Phương án A rẻ hơn về compute nhưng thiếu khả năng chịu lỗi node/AZ theo yêu cầu. Trước khi so:

- Cùng **availability/error budget** và thời gian khôi phục.
- Cùng **security posture** (WAF/KMS/backup/audit).
- Cùng nhu cầu về **data retention/residency**.
- Cùng thời gian on-call, bảo trì, nâng cấp và incident response.
- Cùng mức hỗ trợ và nhu cầu vận hành tài nguyên trên nhiều account/region.

Nếu một phương án không đáp ứng điều kiện bắt buộc, **loại khỏi vòng chọn**, không lấy điểm giá rẻ bù cho thiếu yêu cầu pháp lý hoặc dữ liệu.

## 10. Rightsizing và chi phí scale theo bậc

### 10.1. Từ load test đến node count

Một mô hình thô để quyết định capacity:

```text
observed_sustainable_rps_per_node =
  RPS giữ SLO, CPU, memory, DB pool trong ngưỡng trên node test

required_nodes_for_peak =
  ceil(projected_peak_rps / sustainable_rps_per_node)

target_nodes =
  max(min_replicas_for_HA,
      required_nodes_for_peak + redundancy_or_headroom)

estimated_node_hours =
  SUM(nodes(t) × duration_hours(t))
```

**Không biến công thức này thành guarantee.** Node không chỉ chạy một workload, HPA scaling có độ trễ, pod placement không cân đối và một zone failure có thể giảm năng lực. Dùng **headroom measured by failure drills**, không chỉ cộng 20% theo cảm tính.

### 10.2. Những giới hạn có thể khiến chi phí phi tuyến

- **RDS:** connection pool quá tải, IOPS/CPU bão hòa hoặc phải nâng instance tier/add read replicas.
- **ALB:** new connection peaks, concurrent connections, rule evaluation và LCU theo giờ.
- **NAT:** tổng bytes xử lý/CU và phí EIP/egress.
- **OSS:** requests, small-object overhead, lifecycle class/retrieval và traffic.
- **ACK:** min nodes/PDB, pod bin-packing, daemonset overhead, node bootstrap, scale-down delay.
- **SLS/ARMS:** mỗi request sinh nhiều log spans; nếu sampling không có policy, ingest tăng nhanh.
- **Security/DR:** footprint region thứ hai, backup/replication tăng theo dữ liệu.
- **People:** khi vượt khả năng on-call hoặc compliance requirements, cần thêm nhân lực/quy trình.

Dự toán cần có **capacity thresholds** và **trigger để mua thêm bậc mới**, không kéo thẳng đường đơn giá từ 30 lên 90 triệu requests.

### 10.3. Autoscaling giảm hoặc tăng TCO?

Tăng replicas theo tải giúp tận dụng capacity, nhưng HPA/Cluster Autoscaler có thể **scale-up nhanh, scale-down chậm**, giữ node dư nhiều giờ. Một job chỉ chạy 6 giờ/ngày không chắc chỉ trả 6 giờ compute nếu giữ volume/IP, warm nodes và extra reservations.

Đo thực tế:

```text
compute_utilization_efficiency =
  billed_node_hours_that_are_attributable_to_useful_work
  / total_billed_node_hours

provisioned_headroom_ratio =
  (available_capacity - used_capacity) / available_capacity

cost_per_successful_order =
  allocated_total_cost / number_of_valid_completed_orders
```

**Hiệu suất sử dụng** không nên tối đa 100%: hệ thống production cần headroom để chịu spike và lỗi zone/node. Mục tiêu là **điểm cân bằng hiệu quả – SLO – resilience**, không chỉ CPU cao.

## 11. Kiểm chứng chi phí thực tế: Expenses and Costs

### 11.1. Ba báo cáo phải dùng đúng vai trò

**Expenses and Costs → Bills / Bill Details** cung cấp các khoản tính phí thực theo resource và billing item; dùng để **đối chiếu hóa đơn**. **Cost Analysis** hỗ trợ nhìn xu hướng/forecast theo account, region, product, billing item, tags và financial unit. **Cost Details** trong giao diện mới hỗ trợ phân bổ/amortize cost theo các cơ chế thanh toán khi tài khoản có chức năng tương ứng.

Không dùng Cost Analysis như nguồn real-time duy nhất. Theo tài liệu 2026, dữ liệu phân tích **có độ trễ** sau khi phát sinh; tổng tháng chỉ chính thức sau bước chốt bill. Đối chiếu **billing period, time zone UTC+8**, loại số tiền (list/discount/payable/amortized/tax) và trạng thái finalized.

| Nguồn | Trả lời | Mục đích |
| --- | --- | --- |
| **Bill Overview/Monthly Bill** | Tháng này phải trả bao nhiêu? | Tài chính và đối soát tổng |
| **Bill Details / billing item details** | Khoản nào, resource ID nào, usage bao nhiêu? | Kiểm chứng từng dòng TCO |
| **Split Bill** | Phân bổ chi phí dịch vụ/tài nguyên dùng chung ra sao? | Chargeback/showback |
| **Cost Analysis** | Trend, forecast, sản phẩm/region/owner nào tăng? | Phân tích và optimization |
| **Cost Details** | Subscription/plan được amortize vào resource ra sao? | Unit economics theo thời gian |
| **Budgets/Cost Alerts** | Có vượt ngưỡng thực tế hoặc dự báo không? | Cảnh báo quản trị sớm |
| **CloudMonitor/ARMS/SLS** | Tài nguyên có thực sự cần mức capacity đó không? | Nối cost với usage và SLO |

### 11.2. Quy trình đối chiếu từng billable item

1. Chọn **cùng account, region, ngày và currency** như bảng TCO.
2. Xuất **Bill Details CSV**, đúng kỳ finalized nếu so sánh tổng tháng.
3. Nhóm theo **product, billing item, resource ID, billing method**; đối chiếu mapping với inventory.
4. Gán allocation tags/Financial Units và phần shared costs đã có policy.
5. Lấy **usage actual** (instance-hours, GB-month, requests, LCU/CU...) và **unit rate thực tế** nếu báo cáo có.
6. So sánh với model driver ở cùng đơn vị; phân biệt **usage variance**, **price variance**, **discount variance** và **scope variance**.
7. Kiểm tra thuế, credits, refund, savings plan/resource plan usage và trùng dòng amortized.
8. Đánh dấu line items **unallocated** hoặc không map được: đây là finding để điều tra, không mặc định bằng 0.

Các sản phẩm dùng chung có thể xuất trên split bill theo bucket/item chứ không gắn trực tiếp một ECS resource ID. Cần xử lý data mapping riêng thay vì bỏ qua.

### 11.3. Ví dụ phương trình variance

```text
Actual cost - Planned cost =
  Usage variance
  + Effective price/discount variance
  + New/unplanned resources
  + Shared allocation differences
  + Tax/FX/timing differences

Example:
  Planned monthly production = USD 2,570
  Actual allocated cost      = USD 2,910
  Variance                   = +USD 340
  Variance rate              = 340 / 2,570 × 100 ≈ 13.23%

Không kết luận "ECS quá đắt" nếu +340 xuất phát từ
OSS Internet egress, SLS ingestion và staging bị quên tắt.
```

### 11.4. Lưu ý độ trễ báo cáo

Một số sản phẩm ghi bill theo giờ, một số bảng phân tích cập nhật T+1/T+2 hoặc chậm hơn khi split billing. Với cảnh báo ngay lúc load test, dùng **CloudMonitor usage + giới hạn duration/budget** bên cạnh bill; **Budget Management là cơ chế cảnh báo, không tự chặn resource hoặc bảo đảm hard spending cap**.

## 12. Gắn cost với owner: tags, Financial Units và shared cost

### 12.1. Taxonomy tag

Gợi ý:

```text
service       = order-platform
team          = commerce-platform
environment   = production
cost-center   = cc-commerce
owner         = platform-sre
managed-by    = terraform
data-tier     = confidential
lifecycle     = long-lived
```

Không dùng tag chứa user PII, AccessKey hoặc nội dung bí mật. Tags cần được gắn từ IaC/creation policy, vì tài nguyên tạo bởi Auto Scaling/ACK có thể đổi ID liên tục. Kiểm tra sản phẩm nào hỗ trợ cost allocation tags và thời điểm tag bắt đầu hiện trong báo cáo.

### 12.2. Cost Allocation Tags vs Financial Units

- **Cost Allocation Tags:** phù hợp phân loại theo một chiều tag; bật tag làm dimension trên bill/cost analysis nếu sản phẩm hỗ trợ.
- **Financial Units/Cost Center:** quy tắc theo account, resource group, tags, products, region và phân bổ shared resource; thích hợp đa nhóm/đa dự án.
- **Shared resource allocation:** có thể theo CPU/node-hours, traffic bytes, request count, bộ nhớ, dung lượng hoặc tỉ lệ chi phí theo policy. Phải đủ ổn định để audit.

Ví dụ giả định NAT dùng chung có phí USD 500/tháng, `order-platform` sử dụng 30% lưu lượng được chứng minh:

```text
Allocated NAT cost to order-platform =
  USD 500 × 30% = USD 150/month
```

Không dùng một tỉ lệ 30% cố định sau khi traffic tăng gấp 3 nếu shared resource contribution thay đổi. Với các sản phẩm shared như NAT/OSS/SLS, phải ghi phương pháp đo và người duyệt.

### 12.3. Không tính double counting

Kiểm tra:

- Cost Center aggregate đã phân bổ shared cost hay bảng TCO vẫn cộng nguyên tổng NAT?
- Savings Plan đã được phân bổ cho ECS bill chưa hay vẫn cộng PAYG list price?
- SLS Project chung có được tính cho từng service cùng lúc?
- Cloud Backup và ECS snapshot có cùng backup data nhưng bị gộp 2 lần khi report?
- Nhân công engineering FTE có nằm trong support contract/managed service hay chưa?

Quy tắc đơn giản: **mỗi khoản billable/human allocation xuất hiện đúng một lần trong tổng TCO**, nhưng một traffic event có thể phát sinh **nhiều loại phí hợp lệ**.

## 13. Unit economics: quyết định scale theo giá trị nghiệp vụ

### 13.1. Tại sao không chỉ dùng cost/request?

API health check, bot traffic, cache hits và batch requests có cost khác nhau. Một request thành công cũng chưa phải một đơn hàng đã thanh toán.

Nên theo dõi song song:

```text
cost_per_1m_requests =
  allocated_TCO_month / (requests_month / 1,000,000)

cost_per_valid_order =
  allocated_order_platform_TCO_month / valid_completed_orders

gross_margin_after_platform_cost_per_order =
  contribution_margin_before_platform_cost_per_order
  - cost_per_valid_order

incremental_cost_per_1000_orders =
  (TCO_scaled - TCO_baseline)
  / (orders_scaled - orders_baseline)
  × 1,000
```

**Contribution margin** phải có nguồn từ dữ liệu kinh doanh; cloud cost không thay tổng chi phí bán hàng, thanh toán, marketing và chăm sóc khách hàng. Nếu đơn hàng trả tiền là “valid order” thì không cộng canceled/failed đơn vào mẫu số.

### 13.2. Ví dụ

Giả định baseline có 60.000 đơn hoàn tất/tháng, chi phí đã phân bổ đúng **USD 1.490**:

```text
cost/order = 1,490 / 60,000 ≈ USD 0.0248

Nếu mở rộng đạt 150,000 đơn/tháng và chi phí TCO tháng
là USD 2,570 (giả định):
cost/order = 2,570 / 150,000 ≈ USD 0.0171

TCO tổng tăng nhưng cost/order giảm.
```

Nhưng nếu hệ thống tăng requests do retry storm, chỉ số cost/request có thể **giảm giả tạo** hoặc tăng khó hiểu, trong khi không có đơn hàng mới. Cần **business denominator** và metrics retry/failed requests.

## 14. Kiểm thử tải để hiệu chỉnh mô hình trước mở rộng

### 14.1. Không lấy kết quả từ một bài benchmark duy nhất

Một kế hoạch xác minh đáng tin:

1. **Baseline production read-only:** lấy 2–4 tuần request mix, peak RPS, p95/p99, node CPU/memory, DB pool, ALB LCU, NAT traffic, OSS GET/PUT, SLS ingest. Không cần sao chép dữ liệu nhạy cảm.
2. **Canary/clone staging:** cùng family ECS, cấu hình RDS/OSS tương đương khi có thể, network path và image digest; dùng test data.
3. **Step load:** 1× → 1,5× → 2× → 3× hoặc đến capacity trigger, giữ mỗi cấp đủ lâu để ổn định.
4. **Spike/soak:** kiểm tra autoscale-up/down, memory leak, connection pool, database IO và lưu lượng Internet.
5. **Dependency fault:** kiểm tra khi RDS/OSS chậm, circuit breaker/retry có làm bão request và cost không.
6. **Cost collection:** đo **node-hours theo thời gian, throughput, payload, bytes egress, LCU/CU và log volume**, gắn với workload ID.
7. **Reconcile:** so sánh projection từ telemetry với các billable items khi chi phí đủ thời gian xuất hiện.
8. **Gate:** chỉ nâng scale nếu SLO, data integrity, quota, budget và unit economics đạt.

### 14.2. Bảng test results mẫu

| Cấp tải | RPS đạt khi giữ SLO | App CPU p95 | DB connections peak | SLS GB/ngày | Kết luận |
| --- | ---: | ---: | ---: | ---: | --- |
| 1× | 120 | 43% | 80 | 8 | Baseline |
| 1,5× | 180 | 57% | 120 | 12 | PASS |
| 2× | 240 | 71% | 175 | 17 | PASS có headroom |
| 3× | 360 | 93% | 290 | 27 | FAIL: p99 hoặc DB pool vượt ngưỡng |

**Bảng hoàn toàn mô phỏng.** Không khuyến nghị tăng ECS lên 3× chỉ vì không lỗi HTTP: có thể phải tối ưu SQL, cache, connection pooling, batching, ALB ingress trước. Kiểm tra **thời gian scale-out, startup Pod, image pull và zone failure headroom** bên cạnh RPS.

### 14.3. Tách measured usage khỏi dự báo billing

- **Observed:** CPU time, load, node up/down time, bytes network, requests, latencies.
- **Derived:** node-hours ước tính, GiB egress, LCU/CU estimator, GB-month storage.
- **Billed:** số tiền và usage được provider charge theo item.
- **Amortized:** chi phí kinh tế sau phân bổ commitments/subscriptions.

Không gọi “ước tính node-hours × list price” là **actual bill**. Chạy pilot đủ dài để bắt các chi phí theo giờ, snapshot/log retention, resource plans và ảnh hưởng cuối chu kỳ billing.

## 15. Sensitivity analysis và điểm gãy kinh tế

### 15.1. Những biến có ảnh hưởng lớn

| Driver thay đổi | Kịch bản cần kiểm tra | Mức ảnh hưởng |
| --- | --- | --- |
| Peak factor | 6× / 12× / 20× average RPS | Cần thêm replicas/nodes, ALB LCU |
| Avg response size | 10 / 20 / 50 KiB | Internet egress, NAT/ALB data processed |
| DB queries/request | 1 / 3 / 8 | DB CPU/IOPS và thời điểm phải scale tier |
| Cache hit ratio | 60 / 85 / 95% | RDS read load, Redis cost |
| Log/traces per request | 0,5 / 2 / 10 KiB | SLS/ARMS storage/ingest |
| Retention | 7 / 30 / 180 ngày | OSS/SLS/snapshots/backup |
| Paid commitment coverage | 40 / 70 / 90% | Savings Plan utilization, unused commitment |
| Production SLO | 99,9 / 99,95 / 99,99% | Replica/AZ/DR/support footprint |

**Sensitivity** cần có bảng hoặc đồ thị `cost(driver)` và đánh dấu các **step function**: nâng RDS tier, thêm cluster/node pool, mua dedicated security product hoặc mở DR region. Đây là những điểm mà “marginal cost” thay đổi mạnh.

### 15.2. Rủi ro của dự báo một con số

Khuyến nghị trình bày ít nhất ba kịch bản:

- **Base:** forecast trung tâm, tải dự kiến và giá được xác minh.
- **High demand:** peak/kích thước payload/DB IOPS tăng, có headroom.
- **Adverse cost:** giá effective cao hơn, giảm savings-plan utilization, egress lớn, log volume cao.

Thêm **confidence** theo dữ liệu: High nếu có actual bills và load tests tương đương; Medium nếu có telemetry nhưng chưa có quote; Low nếu dựa trên giả định hoặc dịch vụ chưa từng dùng. Đừng che sự bất định bằng số thập phân chính xác tới cent.

## 16. Governance: budget, anomaly detection và guardrails

### 16.1. Budget không phải giới hạn cứng

Alibaba Cloud **Budget Management** có thể đặt budget theo tài khoản, sản phẩm, thời gian và cảnh báo khi chi phí actual hoặc forecasted vượt threshold. **Budget alerts thường có độ trễ**; chúng **không tự dừng ECS/ACK/OSS** khi chạm trần.

Các mức cảnh báo **ví dụ nội bộ**:

| Mốc | Điều kiện | Hành động |
| --- | --- | --- |
| 50% budget | Đầu kỳ đã dùng nhanh hơn kế hoạch | Review run rate |
| 80% budget | Dự báo có thể vượt ngân sách | Báo owner/FinOps, khóa mở rộng tùy quy trình |
| 100% budget | Vượt ngân sách | Escalation finance + SRE, xem nguyên nhân |
| +20% daily run rate | Phát sinh đột ngột ngoài forecast | Điều tra inventory/usage; không đợi bill cuối tháng |

Không gán các mức này thành policy có sẵn của Alibaba Cloud. Thiết lập người nhận, tiếng chuông đúng kênh, alert on actual và forecast, đồng thời xây **ứng phó chi phí bất thường**.

### 16.2. Guardrails trước khi cấp quyền scale

- **Resource quotas:** hạn chế số ECS/ACK nodes, EIP, RDS instance và sản phẩm theo region.
- **IaC plan approval:** mọi tăng node max, thay instance family, tạo RDS replica/ALB/NAT mới phải review chi phí.
- **Tags và owner:** tài nguyên thiếu `service`/`environment`/`cost-center` phải được gắn owner hoặc chặn create theo policy đã duyệt.
- **Auto Scaling limits:** min/max nodes, cooldown, scale-down validation, max Pod replicas và resource requests hợp lý.
- **Billing alarms:** Budget/Cost Anomaly Detection và thêm monitor usage real-time trong giai đoạn test.
- **Resource cleanup TTL:** staging/test ECS/RDS snapshots, temporary ALB/NAT/EIP/image copies có thời hạn; yêu cầu xác nhận ID trước khi xóa.
- **Exceptions:** có chủ sở hữu và ngày hết hạn nếu cần giữ tài nguyên thử lâu hơn.

**Không tạo script tự động xóa mọi tài nguyên có tag `test`:** sai tag có thể xóa dữ liệu thật. Dùng allowlist ID, đánh giá dependency, backup/restore policy và approval cho destructive action.

## 17. Quy trình phê duyệt scale: checklist go/no-go

### 17.1. Cổng quyết định

```mermaid
flowchart TD
    A["Nhu cầu tăng trưởng / mùa cao điểm"] --> B["Lập workload profile + inventory"]
    B --> C["Báo giá/driver theo region và billing model"]
    C --> D["TCO base/growth/burst + sensitivity"]
    D --> E["Load test, fault/DR assumptions, SLO"]
    E --> F["Actual bill reconciliation + unit economics"]
    F --> G{"Gate đầy đủ?"}
    G -->|Không| H["Tối ưu/giảm scope, đo lại"]
    H --> C
    G -->|Có| I["PR IaC, finance/security/SRE approval"]
    I --> J["Canary scale → quan sát → rollout"]
    J --> K["Bill + SLI variance trong 7–30 ngày"]
    K --> L["Ổn định hoặc rollback; cập nhật forecast"]
```

**Go** khi:

1. Business demand có forecast hợp lệ và nguồn số liệu.
2. Region, product/edition, quotas và giá đã xác minh.
3. TCO 12/36 tháng, cash flow, unit cost và commitment exposure đã được review.
4. Load test đạt throughput/p95/p99, có HA headroom và không làm RDS/OSS/ALB/NAT cạn quota.
5. Security, backup, retention, compliance và RTO/RPO không bị cắt giảm trái policy.
6. Có ngân sách được duyệt, monitoring và phương án rollback.
7. Có owner, finance approver và thời điểm đánh giá sau rollout.

**No-go** khi dự toán thiếu các hạng mục lớn, không đủ dữ liệu để tính egress/DB throughput, chưa biết chính sách mua resource plan hoặc kết quả thử tải không đạt SLO. Có thể **go có điều kiện** với canary nhỏ, maxNodes thấp và checkpoint đánh giá rõ ràng.

### 17.2. Cách mở rộng theo đợt

- Thay đổi **IaC/GitOps** qua PR; pin image digest, lưu config revision.
- Mở canary pool hoặc chỉ tăng max autoscaling theo bậc nhỏ, không mở cả 3 vùng/cụm cùng lúc.
- Quan sát 24 giờ với traffic thực sau rollout (hoặc đến khi đủ dữ liệu đại diện), sau đó đánh giá tiếp trong các chu kỳ hóa đơn.
- So sánh SLO, hiệu năng, cost/request và cost/valid order.
- Nếu scale không tạo thêm throughput hữu ích hoặc phí tăng quá ngưỡng, rollback hoặc tối ưu theo change process.
- Cập nhật **TCO model bằng actual usage**, không giữ nguyên forecast cũ cho vòng scale tiếp.

## 18. Runbook khi chi phí tăng bất thường sau mở rộng

### 18.1. Tình huống: hóa đơn tăng 35% không rõ nguyên nhân

**Bước 1 – Chặn suy đoán:** xác minh đây là **bill thực, cost analysis delayed hay metric usage**; chọn cùng billing month, account/currency.

**Bước 2 – Diff inventory:** liệt kê tài nguyên phát sinh/tăng size (ECS, node pools, ALB, NAT, EIP, RDS read replicas, OSS buckets, backup vaults).

**Bước 3 – Phân loại item:** compute node-hours, storage GB-month, Internet egress, ALB LCU, NAT CU, OSS request fees, SLS ingest, ARMS, backups, discount coverage.

**Bước 4 – Tìm thay đổi:** so PR Terraform/ROS/GitOps, ASG/ACK HPA events, CI jobs và ActionTrail, chú ý scale-down không xảy ra.

**Bước 5 – Đối chiếu kỹ thuật:** CloudMonitor/ARMS/RDS QPS, network bytes, payload size, retry amplification và log sampling.

**Bước 6 – Hành động:** giảm resource lãng phí có kiểm soát, sửa retry storm, giải quyết query chậm, chỉnh TTL/log volume, tắt staging không cần thiết. **Không xóa backup hoặc giảm security** trong lúc chưa được duyệt.

**Bước 7 – Verify:** theo dõi billed usage và invoice khi đã finalized, cập nhật unit cost và dự báo, đóng ticket với cause/owner.

### 18.2. Những nguyên nhân rất dễ bỏ sót

| Dấu hiệu | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| ECS billed node-hours cao dù RPS không đổi | HPA/Cluster Autoscaler không scale-down, min nodes tăng | Node-hours, requests/resource, ASG policies |
| ALB/NAT tăng nhưng CPU ít đổi | Payload lớn, keepalive/connections, traffic bot | LCU/CU, EIP egress, ALB metrics |
| RDS tăng mạnh | Read-only instance/proxy/SQL Audit, backup vượt quota | Bill Details item và RDS usage |
| OSS tăng nhưng bucket size ít đổi | GET/PUT requests, Internet egress, retrieval, object versions | Requests/traffic by bucket |
| SLS tăng sau rollout | Debug logging hoặc trace sampling thay đổi | SLS ingest/index/retention |
| Chi phí không giảm sau tắt ECS | Disk/EIP/snapshot vẫn tồn tại, billing method khác | Resource inventory và stop billing rule |
| Invoice cao hơn Cost Analysis | Data lag, invoice timing, discounts/taxes | Bill Details, Currency/timezone, final month |
| Savings Plan đã mua nhưng vẫn thấy PAYG | Không match/coverage thiếu, commitment dùng hết | Plan coverage/utilization và eligible resources |
| CPU giảm nhưng cost/order tăng | Nhiều requests lỗi/retry; đơn thành công giảm | Business denominator + retry metrics |

## 19. Bài thực hành tổng hợp

### Phần A – Inventory và cost drivers

1. Vẽ sơ đồ Alibaba Cloud của `order-platform` gồm ACK/ECS, RDS, OSS, ALB, NAT, SLS, KMS, backup và staging.
2. Tạo bảng tài sản có owner, region, billing method, unit price source, unit và thời điểm báo giá.
3. Đánh dấu phần tài nguyên shared, cách allocate và từng item cần xuất từ bill.

### Phần B – Mô hình TCO giả lập

1. Dùng kịch bản 30M/90M/60M requests/tháng ở mục 7, tính `node-hours` và tổng cost.
2. Kiểm tra bảng tổng **1.490 / 2.570 / 2.020 USD/tháng** theo các khoản giả định.
3. Tính cost/request, marginal cost, TCO 36 tháng, xác định phần cash flow khác amortized cost.
4. Thay đổi peak factor, payload và retention để tạo adverse cost scenario.
5. Ghi rõ biến nào còn confidence thấp và không kết luận bằng giá thật.

### Phần C – Kiểm chứng trên Alibaba Cloud (nếu có quyền)

1. Vào **Expenses and Costs → Bill Details / Cost Analysis**, xem 1–3 tháng chi phí **đã finalized**.
2. Bật **cost allocation tags** của vài resource staging có quyền, kiểm tra cost dimensions sau khi dữ liệu được đồng bộ.
3. Xuất bill CSV về kho nội bộ được bảo vệ và đối chiếu resource IDs, billing items, usage và effective cost.
4. Đo 1 ngày node-hours/pod-hours, RDS QPS, OSS requests, Internet egress, ALB LCU/NAT CU, SLS GB ingestion.
5. Viết variance report `planned vs actual`, nêu rõ data lag và khoản không được phân bổ.

### Phần D – Sizing và kiểm thử

1. Thiết kế tải đại diện (read/write mix, peak, payload), tạo test data.
2. Chạy load test trên **staging có quota/budget**; không stress production đột ngột.
3. Ghi p95/p99, RDS connections, ALB/NAT, node-hours và autoscaling behavior.
4. Xác định breakpoint làm phải tăng RDS tier hoặc node pool.
5. Đề xuất ít nhất hai cách giảm TCO mà **không vi phạm SLO/RPO/RTO**.

### Phần E – Governance

1. Tạo đề xuất budget theo cost-center, 80% warning/forecast và người nhận.
2. Định nghĩa maxNodes, resource TTL, nhãn ownership và chính sách approval.
3. Chuẩn bị một **go/no-go memo** có monthly TCO, 36-month TCO, sensitivity, risks, SLO và kế hoạch rollback.
4. Nếu không có tài khoản cloud hoặc chưa có giá, chỉ đánh dấu **mô phỏng**; không báo là đã đối chiếu hóa đơn thật.

**Tiêu chí nghiệm thu:** có phạm vi TCO đầy đủ; nguồn và thời điểm giá được ghi; dự báo tải quy đổi đúng đơn vị; không bỏ sót managed cluster/database/network/observability/backup/people; mô hình không tính trùng chi phí; có ít nhất ba kịch bản, unit economics và sensitivity; có bằng chứng load test/bill reconciliation nếu làm thực tế; có budget guardrails và quyết định go/no-go có owner.

## 20. Câu hỏi ôn tập

1. TCO khác hóa đơn cloud tháng gần nhất ở những khoản nào?
2. Tại sao monthly bill, amortized cost và cash flow trả trước cần bảng riêng?
3. Vì sao một ACK managed Pro cluster vẫn có bill ECS, ALB, NAT và SLS riêng?
4. Những yếu tố nào khiến tổng NAT/ALB tăng khi CPU của ứng dụng không tăng nhiều?
5. Tại sao lưu lượng 90 triệu requests không nhất thiết tiêu thụ gấp 3 số ECS của 30 triệu?
6. Savings Plan có áp dụng cho ECS Spot không? Commitment có bảo đảm capacity không?
7. Với một ứng dụng có 3 triệu requests lỗi lặp lại, vì sao cost/request không đủ đo unit economics?
8. Khi scaling làm node-hours tăng nhưng doanh thu không đổi, những metric nào cần kiểm tra?
9. Vì sao Cost Analysis không thể dùng để kết luận ngay “chi phí hôm nay bằng 0”?
10. Tại sao bỏ khoản shared NAT vào TCO có thể vừa thiếu, vừa double count?
11. Nếu một cấu hình mới có cost thấp nhưng vi phạm RTO, có nên chọn không?
12. Điều gì cần được phê duyệt trước khi mua Savings Plan 3 năm?
13. Làm thế nào xác định chi phí tăng là do usage variance hay price/discount variance?
14. Một budget alert 100% có tự khóa tài nguyên hoặc chặn thanh toán không?
15. Những điều kiện nào khiến quyết định scale là **No-go** dù projected monthly cost nằm trong ngân sách?

## 21. Tài liệu tham khảo chính thức

- [Alibaba Cloud Expenses and Costs — Product overview](https://www.alibabacloud.com/help/en/user-center/product-overview/billings-and-costs-product-introduction/): theo dõi, phân bổ, tối ưu và dự báo chi phí.
- [Expenses and Costs — Cost Analysis](https://www.alibabacloud.com/help/en/user-center/cost-analysis/): xu hướng, dimension, cost forecasting và độ trễ cập nhật.
- [Expenses and Costs — Bill Overview](https://www.alibabacloud.com/help/en/user-center/bill-overview): đọc monthly bill và thời điểm chốt.
- [Expenses and Costs — View bills and details](https://www.alibabacloud.com/help/en/user-center/bill-view): billing items, cost allocation và đối soát.
- [Expenses and Costs — Cost Details](https://www.alibabacloud.com/help/en/user-center/cost-breakdown): amortization, payments và phạm vi hỗ trợ theo billing version.
- [Expenses and Costs — Cost Allocation Tags](https://www.alibabacloud.com/help/en/user-center/cost-label): tag dimensions và cách kích hoạt.
- [Expenses and Costs — Financial Units/Cost Center](https://www.alibabacloud.com/help/en/user-center/cost-center-1): quy tắc phân bổ và tài nguyên dùng chung.
- [Expenses and Costs — Budget Management](https://www.alibabacloud.com/help/en/user-center/how-to-manage-a-budget): budget theo cost/usage và alerts.
- [Expenses and Costs — Cost Alerts](https://www.alibabacloud.com/help/en/user-center/cost-alert): ngưỡng và kênh thông báo chi phí bất thường.
- [Expenses and Costs — Export and subscribe bills](https://www.alibabacloud.com/help/en/user-center/export-and-subscribe-bills/): CSV/bill export và subscribe qua OSS hoặc MaxCompute.
- [ECS — Billing methods](https://www.alibabacloud.com/help/en/ecs/overview-of-billing-methods): PAYG, subscription, Spot và charge components.
- [ECS — Savings Plans](https://www.alibabacloud.com/help/en/ecs/savings-plans): commitment và eligibility.
- [ECS — Reserved Instances](https://www.alibabacloud.com/help/en/ecs/reserved-instances): matching và discount.
- [ACK — Managed/Dedicated cluster billing](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/ack-pro-cluster-billing): cluster management và compute resources.
- [ACK — Cloud resource costs](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/product-overview/billing-of-cloud-services): ECS/SLB/NAT và các resource đi kèm.
- [ALB — Billing rules](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-billing-rules): instance fee, LCU và Internet traffic.
- [NAT Gateway — Billing](https://www.alibabacloud.com/help/en/nat-gateway/nat-gateway-billing): instance fee, CU và EIP.
- [OSS — Billing overview](https://www.alibabacloud.com/help/en/oss/billing-overview): storage, requests, outbound traffic và tính năng bổ sung.
- [ApsaraDB RDS — Billing FAQ](https://www.alibabacloud.com/help/en/rds/product-overview/billing-faq): backup storage, database proxy, SQL audit và read replicas.

*Tài liệu biên soạn dựa trên tài liệu Alibaba Cloud được kiểm tra đến ngày **29/11/2026**. Trước khi cam kết ngân sách, kiểm tra báo giá, region, edition, billing method, currency, FX, tax và điều khoản khách hàng thực tế. Ví dụ số ở đây chỉ nhằm học cách xây mô hình, không phải dự toán cho tài khoản nào. Bước này hoàn thành phần viết knowledge; vòng đánh giá Content QA học thuật sẽ được thực hiện riêng theo quy trình.*

