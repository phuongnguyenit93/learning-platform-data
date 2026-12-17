# Phân bổ chi phí giấy phép, tài nguyên và trách nhiệm vận hành

## 1. Vì sao cần phân bổ chi phí BI?

Một nền tảng BI có thể phục vụ nhiều phòng ban cùng lúc. Sales dùng dashboard theo dõi doanh thu, Finance đối soát số liệu, Marketing phân tích chiến dịch và Ban điều hành xem KPI tổng hợp. Các nhóm có thể dùng chung giấy phép, capacity, warehouse, gateway, connector và đội vận hành.

Nếu toàn bộ chi phí được ghi vào một ngân sách chung, tổ chức khó trả lời:

- Phòng ban nào đang sử dụng bao nhiêu giấy phép?
- Nhóm nào tạo ra phần lớn tải truy vấn, refresh hoặc lưu trữ?
- Chi phí nào có thể gán trực tiếp và chi phí nào phải chia sẻ?
- Ai chịu trách nhiệm khi license không được sử dụng hoặc capacity vượt ngân sách?
- Ai vận hành, phê duyệt quyền, xử lý sự cố và xác nhận chi phí?

Phân bổ chi phí BI giúp minh bạch mức tiêu thụ, lập ngân sách, lựa chọn phương án triển khai và khuyến khích sử dụng tài nguyên hợp lý. Mục tiêu không phải chỉ chia hóa đơn cho các phòng ban; cần liên kết chi phí với giá trị nghiệp vụ, mức dịch vụ và trách nhiệm vận hành.

Trong chương **Quản trị BI** của module **BUSINESS_INTELLIGENCE**, việc phân bổ cần bao quát giấy phép người dùng, capacity dùng chung, lưu trữ, truy vấn, refresh, connector, hỗ trợ và quản trị. Quy tắc phải có owner, cost driver, kỳ đối soát và quy trình xử lý tranh chấp.

Sau bài học, bạn có thể:

- Phân loại chi phí trực tiếp và chi phí dùng chung.
- Chọn cost driver phù hợp cho license, compute, storage và support.
- Xây dựng mô hình showback/chargeback có thể kiểm tra.
- Tính chi phí theo phòng ban, workspace, report hoặc sản phẩm dữ liệu.
- Theo dõi utilization và phát hiện license/capacity lãng phí.
- Lập ngân sách và forecast cho nền tảng BI.
- Phân công trách nhiệm quản trị, vận hành và phê duyệt.
- Thiết lập dashboard chi phí và quy trình rà soát định kỳ.

## 2. Phạm vi chi phí trong một dịch vụ BI

Không nên chỉ nhìn giá license hiển thị trên hợp đồng. Tổng chi phí vận hành có thể gồm:

| Nhóm chi phí | Ví dụ | Cost driver thường gặp |
|---|---|---|
| User license | Creator, analyst, viewer hoặc user seat | Số seat theo loại license |
| Shared capacity | Compute/capacity của BI platform | Capacity unit, workload hoặc mức sử dụng |
| Data warehouse | Query, compute, storage | Credits, bytes scanned, compute hours |
| Storage | Dataset, extract, snapshot, backup | GB-month hoặc dung lượng lưu |
| Refresh/ingestion | Pipeline, extract refresh, gateway | Số lần chạy, thời gian, dữ liệu xử lý |
| Connector/integration | Connector trả phí, API gateway | Số kết nối, account hoặc volume |
| Network/egress | Truyền dữ liệu giữa vùng/hệ thống | GB truyền hoặc request |
| Support/operations | Admin, BI engineer, data engineer | Giờ hỗ trợ, ticket hoặc mức dịch vụ |
| Security/governance | Audit, access review, catalog | Số asset, workload hoặc effort |
| Training/adoption | Đào tạo và onboarding | Số người hoặc chương trình |

Tùy hợp đồng, một số khoản đã nằm trong giá capacity hoặc subscription. Phải kiểm tra hóa đơn và cấu trúc hợp đồng trước khi cộng thêm chi phí để tránh tính trùng.

### 2.1. Tổng chi phí sở hữu

Có thể mô tả tổng chi phí theo kỳ:

\[
\text{Total BI Cost} =
\text{Direct License} +
\text{Shared Platform} +
\text{Data/Storage} +
\text{Integration} +
\text{Operations}
\]

Nếu cần phân tích đầu tư dài hạn, bổ sung chi phí triển khai ban đầu, migration, đào tạo và chi phí thay đổi. Phân biệt chi phí một lần với chi phí định kỳ để không làm sai forecast.

## 3. Phân biệt chi phí trực tiếp và chi phí dùng chung

### 3.1. Chi phí trực tiếp

Chi phí trực tiếp có thể gắn với một người dùng, phòng ban, workspace hoặc dự án cụ thể:

- License được cấp cho một user có department rõ.
- Connector chỉ phục vụ một nhóm.
- Dung lượng lưu trữ của một workspace riêng.
- Hỗ trợ triển khai một dashboard theo yêu cầu riêng.

Nếu có bằng chứng rõ, gán trực tiếp cho cost center tương ứng. Không cần phân bổ qua một tỷ lệ ước tính.

### 3.2. Chi phí dùng chung

Chi phí dùng chung phục vụ nhiều nhóm:

- Capacity của BI platform.
- Warehouse dùng chung.
- Gateway, network và dịch vụ bảo mật.
- Nền tảng catalog, monitoring và logging.
- Đội vận hành nền tảng.

Các khoản này cần cost driver được thống nhất. Ví dụ, compute có thể phân bổ theo workload; storage theo GB-month; support theo giờ ghi nhận; license viewer theo số seat thực tế.

### 3.3. Chi phí chưa thể quy thuộc

Nếu chưa có telemetry hoặc metadata đủ tin cậy, không giả vờ rằng phân bổ đã chính xác. Ghi thành Shared/Unallocated, nêu lý do, owner và thời hạn cải thiện đo lường. Có thể dùng quy tắc tạm thời đã được phê duyệt, sau đó điều chỉnh khi có dữ liệu tốt hơn.

## 4. Showback và chargeback

Hai cách tiếp cận thường dùng:

| Cách tiếp cận | Ý nghĩa | Tác động ngân sách |
|---|---|---|
| Showback | Hiển thị mức tiêu thụ và chi phí quy thuộc cho từng nhóm | Chủ yếu minh bạch và hỗ trợ điều chỉnh |
| Chargeback | Ghi nhận chi phí phân bổ vào ngân sách/cost center của nhóm | Có ảnh hưởng đến ngân sách hoặc hạch toán nội bộ |

Nên bắt đầu bằng showback khi cost driver và dữ liệu usage chưa đủ tin cậy. Chuyển sang chargeback khi Finance, BI governance và các domain đã thống nhất phương pháp, quy trình đối soát và xử lý tranh chấp.

Chargeback là quy tắc phân bổ nội bộ; không nhất thiết là hóa đơn pháp lý giữa các đơn vị. Cách hạch toán cần theo chính sách Finance của tổ chức.

## 5. Chọn cost driver theo bản chất chi phí

Cost driver cần phản ánh nguyên nhân tạo ra chi phí. Không dùng cùng một driver cho mọi khoản chỉ vì dễ lấy dữ liệu.

| Khoản chi | Driver phù hợp | Driver dễ gây sai lệch |
|---|---|---|
| Named-user license | Số seat theo loại và đơn vị sở hữu | Lượt xem dashboard |
| Capacity compute | Compute unit, query time hoặc workload đã chuẩn hóa | Số người dùng đơn thuần |
| Storage | GB-month theo workspace/project | Số dashboard |
| Refresh | Số lần chạy và thời gian/compute tiêu thụ | Số người nhận email |
| Connector | Connector/account hoặc mức sử dụng | Tổng doanh thu phòng ban |
| Support | Giờ xử lý/ticket theo service category | Số lượt xem |
| Shared governance | Phần nền tảng cố định hoặc tỷ lệ đã phê duyệt | Một metric usage không liên quan |

### 5.1. Tiêu chí chọn driver

- Có thể đo hoặc ước tính nhất quán.
- Có quan hệ hợp lý với khoản chi.
- Có thể kiểm tra và giải thích cho phòng ban.
- Không tạo động cơ xấu như né refresh cần thiết hoặc hạn chế chia sẻ dữ liệu hữu ích.
- Có thể áp dụng cùng quy tắc qua nhiều kỳ.
- Có owner chịu trách nhiệm dữ liệu driver.

Nếu cost driver thay đổi, lưu ngày hiệu lực và tính lại baseline khi cần. Không thay driver giữa kỳ mà không thông báo.

## 6. Mô hình phân bổ kết hợp

Một mô hình thực tế thường kết hợp ba phương pháp:

1. **Direct allocation:** gán chi phí trực tiếp cho đơn vị sở hữu.
2. **Usage-based allocation:** chia chi phí pool theo mức sử dụng đo được.
3. **Fixed/shared allocation:** chia phần chi phí nền tảng cố định theo quy tắc đã duyệt.

Công thức chung cho một cost pool:

\[
\text{Allocated Cost}_i =
\text{Pool Cost} \times
\frac{\text{Driver}_i}{\sum_j \text{Driver}_j}
\]

Tổng phần phân bổ phải bằng tổng pool, trừ phần rounding được xử lý theo quy tắc rõ ràng.

### 6.1. Ví dụ

Giả sử chi phí tháng của một dịch vụ BI là:

| Cost pool | Tổng chi phí |
|---|---:|
| Named-user licenses | 24.000.000 VND |
| Shared capacity | 60.000.000 VND |
| Operations support | 12.000.000 VND |
| **Tổng** | **96.000.000 VND** |

Có ba phòng ban:

- Sales: 12 seat.
- Finance: 8 seat.
- Marketing: 4 seat.

Giả định chi phí license bình quân theo seat trong ví dụ là 1.000.000 VND/tháng. Shared capacity được phân bổ theo tỷ trọng workload đã chuẩn hóa; support theo giờ hỗ trợ ghi nhận.

| Phòng ban | Seat | Tỷ trọng capacity | Giờ support |
|---|---:|---:|---:|
| Sales | 12 | 50% | 40 |
| Finance | 8 | 30% | 20 |
| Marketing | 4 | 20% | 20 |
| **Tổng** | **24** | **100%** | **80** |

### 6.2. Tính phần license

\[
\text{License Cost}_i = \text{Seats}_i \times 1.000.000
\]

- Sales: 12.000.000 VND.
- Finance: 8.000.000 VND.
- Marketing: 4.000.000 VND.

### 6.3. Tính phần capacity

\[
\text{Capacity Cost}_i = 60.000.000 \times
\text{Usage Share}_i
\]

- Sales: 30.000.000 VND.
- Finance: 18.000.000 VND.
- Marketing: 12.000.000 VND.

### 6.4. Tính phần support

Đơn giá support minh họa:

\[
12.000.000 / 80 = 150.000
\text{ VND/giờ}
\]

- Sales: 40 × 150.000 = 6.000.000 VND.
- Finance: 20 × 150.000 = 3.000.000 VND.
- Marketing: 20 × 150.000 = 3.000.000 VND.

### 6.5. Tổng phân bổ

| Phòng ban | License | Capacity | Support | Tổng |
|---|---:|---:|---:|---:|
| Sales | 12.000.000 | 30.000.000 | 6.000.000 | 48.000.000 |
| Finance | 8.000.000 | 18.000.000 | 3.000.000 | 29.000.000 |
| Marketing | 4.000.000 | 12.000.000 | 3.000.000 | 19.000.000 |
| **Tổng** | **24.000.000** | **60.000.000** | **12.000.000** | **96.000.000** |

Đối soát: 48 + 29 + 19 = 96 triệu VND, bằng tổng chi phí ba pool. Ví dụ giả định mỗi seat có cùng đơn giá; trong thực tế phải tách license theo loại, giá hợp đồng, thời điểm cấp và chính sách phân bổ.

## 7. Phân bổ license theo người dùng và vai trò

License thường được gán cho user hoặc role có khả năng khác nhau. Không nên chỉ đếm tổng seat mà bỏ qua loại license và trạng thái sử dụng.

### 7.1. Metadata cần theo dõi

- User hoặc service account ID.
- License/SKU hoặc role.
- Department/cost center.
- Ngày cấp và ngày thu hồi.
- Business owner hoặc manager phê duyệt.
- Last meaningful activity.
- Có phải tài khoản dùng chung, embedded hoặc automation không.
- Chi phí theo hợp đồng và kỳ tính.

Không lưu mật khẩu, token hoặc thông tin bí mật vào bảng phân bổ license.

### 7.2. Phân biệt người dùng và tài khoản dịch vụ

Service account, refresh identity, gateway identity và automation account có thể tiêu thụ license hoặc quyền riêng. Không gán chúng như user thông thường nếu hợp đồng hoặc nền tảng tính phí khác.

Một user có thể được cấp nhiều role hoặc license ở nhiều workspace; cần quy tắc tránh đếm trùng. Chi phí seat nên gắn theo account được tính phí thực tế và cost center chịu trách nhiệm.

### 7.3. Seat không hoạt động

Lượt đăng nhập thấp là tín hiệu rà soát, không phải điều kiện duy nhất để thu hồi:

- Người dùng có thể chỉ xem báo cáo vào kỳ tháng/quý.
- Vai trò dự phòng hoặc kiểm toán có thể cần quyền hiếm khi dùng.
- Usage log có thể không ghi nhận đầy đủ export, email hoặc embedded access.
- License có thể được cấp theo hợp đồng tối thiểu.

Quy trình thu hồi cần owner xác nhận, thông báo người dùng, kiểm tra dependency và giữ khả năng cấp lại theo chính sách.

## 8. Phân bổ capacity và compute

Capacity dùng chung có thể được tiêu thụ bởi nhiều workspace, dataset, semantic model, report hoặc workload. Phân bổ theo số report hoặc số người xem có thể không phản ánh tải thực.

### 8.1. Các driver có thể sử dụng

- Compute unit hoặc capacity unit.
- Query duration có trọng số.
- Số lần query/refresh sau khi loại tác vụ hệ thống không quy thuộc.
- Bytes scanned hoặc data processed.
- Peak usage hoặc mức vượt ngưỡng.
- Tỷ lệ workload theo workspace/project.

Nên dùng telemetry chính thức của nền tảng khi có. Nếu không có đơn vị đo chung, chuẩn hóa thành usage point và công bố công thức. Không cộng trực tiếp query seconds, GB scanned và refresh count như thể chúng cùng đơn vị.

### 8.2. Phân biệt baseline và overage

Có thể tách:

- Base capacity: phần tài nguyên cần để nền tảng sẵn sàng phục vụ.
- Variable consumption: phần tăng theo workload.
- Overage/burst: phần vượt ngưỡng hoặc phát sinh ngoài kế hoạch.

Base capacity có thể chia theo tỷ lệ cố định đã duyệt; variable consumption theo telemetry; overage theo nguyên nhân và owner đã xác định. Tránh quy toàn bộ chi phí tăng đột biến cho một phòng ban nếu có nhiều workload cùng góp phần.

### 8.3. Shared workload và tác vụ nền

Refresh, indexing, cache warming, monitoring và governance có thể phục vụ nhiều nhóm. Cần phân loại:

- Workload có thể gán trực tiếp.
- Workload dùng chung cần phân bổ.
- Workload nền tảng do central IT/BI chịu.
- Workload thử nghiệm hoặc phát sinh do lỗi cần theo dõi riêng.

Nếu job chạy lại do lỗi nền tảng, không nhất thiết chargeback toàn bộ phần retry cho business owner. Quy tắc ngoại lệ phải được phê duyệt.

## 9. Phân bổ storage, refresh và connector

### 9.1. Storage

Đo dung lượng theo workspace, project hoặc data product:

\[
\text{Storage Cost}_i =
\text{GB-Month}_i \times \text{Unit Rate}
\]

GB-month phản ánh dung lượng theo thời gian. Một snapshot 100 GB tồn tại nửa tháng không nên tự động bị tính như 100 GB cả tháng nếu nhà cung cấp tính theo thời gian thực tế.

Phân biệt dữ liệu active, archive, backup và retention. Nếu hợp đồng có tier giá khác nhau, áp dụng đúng tier.

### 9.2. Refresh và ingestion

Refresh cost có thể gồm số lần chạy, compute time và dung lượng dữ liệu đọc. Một refresh lỗi lặp lại nhiều lần có thể tạo chi phí mà không tạo thêm giá trị. Theo dõi:

- Số lần refresh thành công/thất bại.
- Thời gian chạy.
- Dữ liệu đọc/ghi.
- Số lần retry.
- Owner của lịch refresh.

Không giảm tần suất refresh một cách máy móc. Cần so sánh freshness SLA với giá trị quyết định; dashboard điều hành realtime và báo cáo chốt sổ có yêu cầu khác nhau.

### 9.3. Connector và integration

Connector có thể tính theo account, nguồn, request hoặc subscription. Gán trực tiếp khi chỉ phục vụ một domain; nếu dùng chung, phân bổ theo usage hoặc quy tắc cố định đã duyệt. Theo dõi cả chi phí connector lẫn chi phí warehouse phát sinh từ truy vấn qua connector để tránh bỏ sót hoặc đếm trùng.

## 10. Phân bổ chi phí vận hành và hỗ trợ

Đội vận hành BI thường hỗ trợ nhiều loại công việc:

- Quản lý workspace, user và permission.
- Sửa pipeline, refresh, gateway và connector.
- Điều tra số liệu lệch.
- Xây metric, model và dashboard.
- Hỗ trợ người dùng, đào tạo và onboarding.
- Audit, security review và catalog.

Có thể phân bổ effort theo giờ hoặc ticket đã phân loại. Nhưng không nên khuyến khích phòng ban tạo nhiều ticket để nhận được nhiều hỗ trợ; cần phân biệt support phát sinh do nhu cầu riêng với công việc nền tảng chung.

### 10.1. Phân loại effort

| Loại effort | Cách xử lý gợi ý |
|---|---|
| Platform maintenance | Chi phí nền tảng dùng chung |
| Incident do nền tảng | Central operations theo dõi |
| Yêu cầu riêng một domain | Gán trực tiếp nếu được duyệt |
| Data quality issue từ source owner | Phân trách nhiệm theo hợp đồng dữ liệu |
| Governance/security | Chia sẻ hoặc central budget theo chính sách |
| Training/adoption | Chương trình chung hoặc dự án domain |

Ghi timesheet/ticket ở mức đủ để phân tích chi phí, không thu thập nội dung cá nhân không cần thiết.

## 11. Mô hình dữ liệu cho cost allocation

Một mô hình đơn giản có thể gồm các bảng:

~~~text
dim_cost_center
  cost_center_id
  department_name
  business_owner
  finance_owner
  effective_from
  effective_to

dim_bi_asset
  asset_id
  asset_type
  workspace_id
  domain
  technical_owner

fact_license_assignment
  billing_period
  user_or_service_id
  license_type
  cost_center_id
  seat_cost
  active_from
  active_to

fact_resource_usage
  usage_date
  asset_id
  workspace_id
  cost_center_id
  usage_metric
  usage_quantity

fact_cost_pool
  billing_period
  cost_pool_id
  total_cost
  allocation_driver
  source_invoice_id

fact_cost_allocation
  billing_period
  cost_pool_id
  cost_center_id
  driver_quantity
  driver_share
  allocated_cost
  allocation_version
~~~

Đây là mô hình khái niệm. Khi triển khai, cần bổ sung currency, tax treatment nếu liên quan, exchange rate, vendor, contract, cost category, adjustment, invoice line và effective dating.

### 11.1. Grain phải rõ

- License assignment: một dòng cho một account/license/cost center trong một khoảng hiệu lực hoặc kỳ billing.
- Resource usage: một dòng cho một asset/workspace/cost center/usage period/metric.
- Cost pool: một dòng cho một pool chi phí trong kỳ.
- Cost allocation: một dòng cho một pool, cost center và phiên bản quy tắc phân bổ.

Nếu một user chuyển phòng ban giữa tháng, cần quy tắc prorate theo ngày hiệu lực hoặc theo owner tại thời điểm billing. Không gán toàn bộ tháng cho phòng ban mới nếu license đã được sử dụng bởi phòng ban cũ trong một phần kỳ.

## 12. Công thức phân bổ và đối soát

### 12.1. Chi phí trực tiếp

\[
\text{Direct Cost}_{d} =
\sum \text{Invoice Line thuộc cost center } d
\]

Ví dụ license gán cho Sales được tính trực tiếp cho Sales nếu danh tính và cost center đã được xác nhận.

### 12.2. Chi phí dùng chung

\[
\text{Share}_{d} =
\frac{\text{Driver Quantity}_{d}}
{\sum \text{Driver Quantity}}
\]

\[
\text{Allocated Shared Cost}_{d} =
\text{Pool Cost} \times \text{Share}_{d}
\]

### 12.3. Tổng chi phí phòng ban

\[
\text{Department BI Cost}_{d} =
\text{Direct Cost}_{d} +
\text{Allocated Shared Cost}_{d} +
\text{Adjustments}_{d}
\]

### 12.4. Các kiểm tra đối soát

- Tổng allocation theo cost pool bằng tổng pool.
- Tổng chi phí phòng ban cộng unallocated bằng tổng chi phí ledger trong phạm vi.
- Không có seat hoặc usage được gán cho nhiều cost center trong cùng thời điểm nếu quy tắc không cho phép.
- Driver quantity không âm và có nguồn gốc.
- Tỷ trọng driver cộng bằng 100% trong pool được phân bổ toàn bộ.
- Currency và billing period thống nhất.
- Adjustment có lý do, owner và phê duyệt.

Nếu có phần chưa phân bổ, giữ riêng thành unallocated và giải thích. Không tự chia đều phần dư để làm cho báo cáo trông cân bằng.

## 13. Ví dụ SQL phân bổ shared capacity

Giả sử bảng ops.monthly_capacity_usage đã tổng hợp usage point theo phòng ban; bảng finance.cost_pools có một dòng cho pool CAPACITY trong kỳ.

~~~sql
WITH usage_by_cost_center AS (
  SELECT
    billing_period,
    cost_center_id,
    SUM(usage_points) AS driver_quantity
  FROM ops.monthly_capacity_usage
  WHERE billing_period = DATE '2026-11-01'
  GROUP BY billing_period, cost_center_id
),
pool AS (
  SELECT
    billing_period,
    total_cost
  FROM finance.cost_pools
  WHERE billing_period = DATE '2026-11-01'
    AND cost_pool_id = 'CAPACITY'
),
total_driver AS (
  SELECT SUM(driver_quantity) AS total_quantity
  FROM usage_by_cost_center
)
SELECT
  u.cost_center_id,
  u.driver_quantity,
  u.driver_quantity / NULLIF(t.total_quantity, 0) AS driver_share,
  p.total_cost *
    u.driver_quantity / NULLIF(t.total_quantity, 0) AS allocated_cost
FROM usage_by_cost_center u
CROSS JOIN pool p
CROSS JOIN total_driver t;
~~~

Expected properties:

- Mỗi cost center xuất hiện một lần trong kỳ/pool.
- Tổng driver_share bằng 1 nếu total_quantity lớn hơn 0.
- Tổng allocated_cost bằng total_cost, sai khác chỉ do rounding.
- Nếu total_quantity bằng 0, truy vấn không tự tạo tỷ trọng; pool phải chuyển sang unallocated hoặc dùng quy tắc fallback đã phê duyệt.

Đây là SQL minh họa. Cần xử lý trường hợp pool có nhiều dòng, currency khác nhau, cost center không có usage và rounding residual theo dialect warehouse.

## 14. Đo hiệu quả chi phí

Không chỉ nhìn tổng chi phí. Kết hợp cost với mức sử dụng và giá trị phục vụ:

| Chỉ số | Cách tính | Cách diễn giải |
|---|---|---|
| Cost per assigned seat | License cost / số seat | Chi phí bình quân mỗi seat |
| Cost per active user | Tổng chi phí quy thuộc / active users | Chỉ báo mức đầu tư trên người dùng hoạt động |
| Cost per report | Chi phí model/refresh/report / report được hỗ trợ | So sánh hiệu quả vận hành |
| Cost per refresh | Refresh cost / số lần refresh | Nhận diện job đắt hoặc chạy quá thường xuyên |
| Cost per query workload | Compute cost / workload unit | Theo dõi hiệu quả truy vấn |
| Cost per GB-month | Storage cost / GB-month | Hiệu quả lưu trữ |
| Support hours per domain | Giờ hỗ trợ / domain | Phân tích effort vận hành |
| Unused seat rate | Seat không hoạt động theo tiêu chí / tổng seat | Tìm license cần rà soát |

Cost per active user có thể tăng khi một báo cáo điều hành có ít người xem nhưng giá trị rất cao. Không dùng unit cost đơn lẻ làm tiêu chí ngừng dịch vụ.

### 14.1. Ví dụ fully-loaded cost per assigned user

Trong ví dụ ở mục 6, tổng chi phí đã phân bổ:

- Sales: 48.000.000 VND cho 12 seat → 4.000.000 VND/seat.
- Finance: 29.000.000 VND cho 8 seat → 3.625.000 VND/seat.
- Marketing: 19.000.000 VND cho 4 seat → 4.750.000 VND/seat.

Đây là chi phí BI fully-loaded trên seat được phân bổ, không phải giá license. Chênh lệch phản ánh mức tiêu thụ capacity và support khác nhau; cần xem workload và giá trị nghiệp vụ trước khi kết luận nhóm nào kém hiệu quả.

## 15. Quản lý ngân sách và forecast

Ngân sách BI cần dự báo cả số lượng người dùng và nhu cầu tài nguyên:

- Số seat theo loại license và kế hoạch tuyển dụng/chuyển vai trò.
- Tăng trưởng dữ liệu, storage và retention.
- Số dashboard, semantic model, pipeline và lịch refresh.
- Mức tăng query/workload theo mùa vụ.
- Connector, API và integration mới.
- Nhu cầu support, training và governance.
- Gia hạn hợp đồng, thay đổi đơn giá và tỷ giá nếu có.

### 15.1. Forecast theo driver

Ví dụ:

\[
\text{Forecast License Cost} =
\sum_{\text{license type}}
\text{Forecast Seats} \times \text{Contract Rate}
\]

\[
\text{Forecast Storage Cost} =
\text{Forecast GB-Month} \times \text{Unit Rate}
\]

\[
\text{Forecast Capacity Cost} =
\text{Base Capacity} + \text{Expected Variable Usage}
\]

Không forecast chỉ bằng cách nhân tổng chi phí tháng trước với một tỷ lệ tăng cố định nếu số seat, workload hoặc hợp đồng đang thay đổi.

### 15.2. Kịch bản

Lập ít nhất ba kịch bản:

- Base: mức tăng trưởng dự kiến.
- High: nhiều user, query hoặc refresh hơn dự kiến.
- Low: tối ưu license, giảm workload hoặc chuyển dữ liệu sang tier rẻ hơn.

Ghi rõ giả định và trigger để cập nhật forecast, ví dụ usage vượt 80% capacity trong nhiều tuần hoặc số seat tăng theo kế hoạch nhân sự.

## 16. Tối ưu hóa chi phí mà không làm giảm giá trị BI

Các biện pháp thường gặp:

- Thu hồi hoặc chuyển license không còn cần thiết sau owner review.
- Dùng role/license phù hợp với nhiệm vụ thực tế.
- Gộp report trùng lặp và loại bỏ refresh không cần thiết.
- Tối ưu model, query, extract và incremental refresh.
- Điều chỉnh lịch refresh theo freshness SLA.
- Archive dữ liệu ít truy cập theo retention policy.
- Giảm duplicate data và snapshot không cần thiết.
- Phân tích workload gây peak và phân bổ capacity phù hợp.
- Chuẩn hóa connector và loại bỏ kết nối không còn sử dụng.

Trước khi tối ưu, xác định baseline và đo lại sau thay đổi. Không giảm refresh hoặc thu hẹp quyền chỉ để tiết kiệm chi phí nếu làm sai KPI, ảnh hưởng SLA hoặc vi phạm kiểm soát.

## 17. Trách nhiệm vận hành và quản trị chi phí

Chi phí chỉ được quản lý tốt khi trách nhiệm được phân định:

| Vai trò | Trách nhiệm |
|---|---|
| BI service owner | Chịu trách nhiệm dịch vụ, SLA và roadmap |
| Platform admin | Quản lý tenant/workspace, license và capacity |
| Data platform owner | Quản lý warehouse, storage, pipeline và usage telemetry |
| Business owner | Xác nhận nhu cầu và ngân sách domain |
| Cost center owner | Xác nhận khoản phân bổ của đơn vị |
| Finance/FinOps | Đối soát invoice, phương pháp phân bổ và forecast |
| Report owner | Quản lý audience, refresh và vòng đời report |
| Security/Compliance | Rà soát quyền, audit và retention |
| Support/Operations | Theo dõi sự cố, ticket và effort vận hành |

### 17.1. RACI rút gọn

| Hoạt động | BI service owner | Platform/Data ops | Business owner | Finance |
|---|---|---|---|---|
| Quy tắc phân bổ | A | R | C | R |
| Gán license | A | R | C | I |
| Xác nhận cost center | C | I | A/R | C |
| Đối soát invoice | C | C | I | A/R |
| Tối ưu capacity | A | R | C | C |
| Phê duyệt chargeback | C | I | A | R |
| Xử lý incident nền tảng | A | R | I | I |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Mỗi quy trình cần một vai trò Accountable duy nhất hoặc cơ chế đồng phê duyệt được ghi rõ.

## 18. Quy trình đối soát chi phí hằng tháng

Một chu kỳ vận hành có thể gồm:

1. Thu thập invoice, subscription và cloud usage.
2. Chuẩn hóa billing period, currency, vendor và cost category.
3. Gắn license với account và cost center có hiệu lực.
4. Tổng hợp usage driver theo workspace, asset hoặc domain.
5. Tính direct cost và shared allocation theo version rule.
6. Đối soát tổng pool với invoice/ledger.
7. Kiểm tra unallocated, duplicate và adjustment.
8. Gửi showback cho owner xem xét.
9. Nhận phản hồi và xử lý tranh chấp.
10. Finance phê duyệt chargeback nếu áp dụng.
11. Lưu snapshot, công thức, source và approval.
12. Cập nhật forecast và kế hoạch tối ưu.

### 18.1. Cửa sổ phản hồi

Thiết lập thời hạn để domain kiểm tra phân bổ, ví dụ 5 ngày làm việc sau khi nhận showback. Nếu có tranh chấp, ghi rõ cost pool, driver, bằng chứng và owner xử lý. Không sửa số liệu phân bổ trực tiếp mà không lưu adjustment và lý do.

## 19. Dashboard quản trị chi phí BI

Một dashboard cost governance nên có:

| Thành phần | Chỉ số |
|---|---|
| Executive summary | Tổng BI cost, budget variance, forecast |
| License | Assigned seats, active seats, unused seat rate, cost by type |
| Capacity | Usage share, peak, overage, cost by workspace/domain |
| Storage | GB-month, growth, archive vs active |
| Refresh | Success/failure, duration, retry count, cost |
| Support | Ticket, support hours, effort by domain |
| Allocation | Direct/shared/unallocated, driver share, adjustment |
| Governance | Owner coverage, review status, unresolved disputes |

Bộ lọc nên gồm billing period, department/cost center, platform, cost pool và environment. Dashboard cần hiển thị đơn vị tiền, kỳ billing, thời điểm cập nhật và phiên bản quy tắc phân bổ.

Không hiển thị thông tin cá nhân hoặc chi tiết license của người khác cho người xem không có thẩm quyền. Báo cáo quản trị chi phí vẫn phải tuân thủ access policy.

## 20. Ma trận kiểm thử mô hình phân bổ

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 — Invoice total | Tổng các cost pool | Khớp invoice/ledger trong phạm vi |
| T02 — Direct assignment | License gán theo cost center | Mỗi seat được tính đúng một lần |
| T03 — Shared allocation | Phân bổ capacity theo usage share | Tổng allocation bằng pool |
| T04 — Zero driver | Pool có chi phí nhưng tổng driver = 0 | Chuyển unallocated/fallback đã duyệt |
| T05 — Missing owner | Account không có cost center | Đưa vào exception queue |
| T06 — Department transfer | User đổi đơn vị giữa kỳ | Prorate theo effective date hoặc rule đã duyệt |
| T07 — Duplicate usage | Telemetry trùng record | Deduplicate theo run/event key |
| T08 — Currency | Nhiều currency | Quy đổi theo rate/date được phê duyệt |
| T09 — Rounding | Phân bổ có số lẻ | Residual được xử lý, tổng vẫn khớp |
| T10 — Unallocated | Có khoản chưa quy thuộc | Hiển thị riêng, không tự chia đều |
| T11 — Contract change | Đơn giá/seat thay đổi | Áp dụng đúng effective date |
| T12 — Refresh retry | Job chạy lại do lỗi | Không nhân chi phí usage |
| T13 — Budget variance | Actual vượt forecast | Có cảnh báo và owner điều tra |
| T14 — Access | Người xem theo domain | Chỉ xem chi phí trong phạm vi quyền |

## 21. Bài tập thực hành

Một tháng có ba cost pool:

| Cost pool | Tổng |
|---|---:|
| License | 18.000.000 VND |
| Shared capacity | 30.000.000 VND |
| Operations support | 6.000.000 VND |

Ba phòng ban có dữ liệu:

| Phòng ban | Seats | Capacity usage share | Support hours |
|---|---:|---:|---:|
| Sales | 10 | 50% | 20 |
| Finance | 5 | 30% | 10 |
| Marketing | 3 | 20% | 10 |

Giả định license cost bình quân 1.000.000 VND/seat; capacity chia theo usage share; support chia theo giờ với cùng đơn giá; không có khoản chưa phân bổ.

Yêu cầu:

1. Tính license cost của từng phòng ban.
2. Tính capacity allocation.
3. Tính support rate theo giờ và chi phí support từng nhóm.
4. Tính tổng chi phí từng phòng ban.
5. Đối soát tổng phân bổ với 54.000.000 VND.
6. Tính fully-loaded cost per assigned seat.
7. Nêu cách xử lý nếu một user chuyển từ Sales sang Finance giữa tháng.
8. Nêu cách xử lý nếu tổng usage driver bằng 0.
9. Đề xuất ba biện pháp tối ưu chi phí mà không vi phạm SLA.
10. Xác định ai phê duyệt showback và chargeback.

### Đáp án tự đối chiếu

| Phòng ban | License | Capacity | Support | Tổng |
|---|---:|---:|---:|---:|
| Sales | 10.000.000 | 15.000.000 | 3.000.000 | 28.000.000 |
| Finance | 5.000.000 | 9.000.000 | 1.500.000 | 15.500.000 |
| Marketing | 3.000.000 | 6.000.000 | 1.500.000 | 10.500.000 |
| **Tổng** | **18.000.000** | **30.000.000** | **6.000.000** | **54.000.000** |

Support rate = 6.000.000 / 40 = 150.000 VND/giờ. Fully-loaded cost per seat: Sales 2.800.000; Finance 3.100.000; Marketing 3.500.000 VND/seat. Tổng allocation khớp ba cost pool. Khi user chuyển đơn vị, áp dụng effective date và prorate theo quy tắc billing; khi driver bằng 0, giữ pool ở trạng thái unallocated hoặc dùng fallback đã được phê duyệt.

## 22. Checklist và ghi nhớ

- [ ] Đã kiểm kê license, capacity, storage, refresh, connector và support.
- [ ] Đã phân biệt direct cost, shared cost và unallocated cost.
- [ ] Cost driver phù hợp với bản chất từng cost pool.
- [ ] License được gắn với account, loại license và cost center.
- [ ] Shared capacity có telemetry hoặc quy tắc phân bổ được duyệt.
- [ ] Storage dùng đơn vị theo thời gian như GB-month khi phù hợp.
- [ ] Support effort có phân loại và owner.
- [ ] Không tính trùng chi phí đã nằm trong subscription/capacity.
- [ ] Có effective date cho user transfer và thay đổi đơn giá.
- [ ] Tổng allocation đối soát với invoice/ledger.
- [ ] Rounding residual và unallocated được hiển thị rõ.
- [ ] Showback được review trước chargeback.
- [ ] Có forecast, budget variance và người chịu trách nhiệm.
- [ ] Dashboard chi phí có kỳ billing, currency và version rule.
- [ ] Có quy trình tranh chấp, điều chỉnh và lưu bằng chứng.

Phân bổ chi phí BI cần kết hợp dữ liệu hợp đồng, license assignment, usage telemetry và effort vận hành. Gán trực tiếp những khoản có thể quy thuộc rõ; chia sẻ phần còn lại theo cost driver phù hợp; giữ riêng khoản chưa phân bổ và đối soát tổng với invoice. Showback giúp minh bạch trước khi chargeback tác động ngân sách. Mỗi cost pool cần owner, quy tắc hiệu lực, bằng chứng và quy trình rà soát để kiểm soát chi phí mà vẫn bảo đảm giá trị, chất lượng và SLA của dịch vụ BI.
