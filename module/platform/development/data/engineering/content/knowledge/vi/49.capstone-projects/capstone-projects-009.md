# Tích hợp catalog, lineage và contract cho sản phẩm dữ liệu

## 1. Mục tiêu của bài thực hành tổng hợp

Một bảng có dữ liệu đúng ở lần chạy hôm nay chưa đủ để trở thành sản phẩm dữ liệu đáng tin cậy. Người sử dụng còn cần biết bảng dùng cho việc gì, ai chịu trách nhiệm, dữ liệu đến từ đâu, phiên bản nào đang được phục vụ và điều gì được bảo đảm khi cấu trúc hoặc cách tính thay đổi.

Trong phạm vi DATA_ENGINEERING, bài này kết hợp thiết kế kho dữ liệu hoặc lakehouse với thu thập, biến đổi, điều phối và vận hành theo tư duy DataOps. Người học xây dựng một lát cắt hoàn chỉnh: nguồn sự kiện đơn hàng → mô hình hiện trạng đơn hàng → bảng tổng hợp → điểm truy cập dành cho người dùng. Catalog, lineage và contract phải cùng tham chiếu đến đúng lần phát hành của lát cắt đó.

Sau khi hoàn thành, người học có thể:

- Thiết kế định danh thống nhất cho sản phẩm, dataset, job, lần chạy và bản phát hành.
- Viết contract có cả cấu trúc, ngữ nghĩa, chất lượng, thời gian phục vụ và chính sách thay đổi.
- Kết nối metadata mô tả trong catalog với lineage thiết kế và bằng chứng thực thi.
- Tạo cổng kiểm soát trước khi công bố dữ liệu, xử lý chạy lại và dữ liệu đến muộn.
- Chứng minh hệ thống giữ được bản tốt gần nhất khi dữ liệu hoặc metadata của bản mới bị lỗi.

Toàn bộ tình huống dưới đây là bài tập giả lập. Có thể thực hiện bằng tệp cục bộ, SQL và bộ kiểm thử; không cần tạo tài nguyên cloud, cấp quyền thật hay gửi thông báo ra bên ngoài.

## 2. Ba thành phần giải quyết ba câu hỏi khác nhau

| Thành phần | Câu hỏi chính | Nội dung tối thiểu | Không thay thế được |
|---|---|---|---|
| Catalog | Có dữ liệu gì, có nên dùng và liên hệ ai? | Mô tả nghiệp vụ, chủ sở hữu, phân loại, điểm truy cập, phiên bản, trạng thái phục vụ | Cơ chế cấp quyền và bằng chứng job đã chạy |
| Lineage | Dữ liệu này hình thành từ đâu, qua bước nào? | Dataset đầu vào/đầu ra, phép biến đổi, job, run, snapshot, thời gian và trạng thái | Kiểm chứng ngữ nghĩa chỉ tiêu |
| Data contract | Bên cung cấp cam kết điều gì với bên sử dụng? | Schema, grain, đơn vị, quy tắc chất lượng, lịch phục vụ, chính sách tương thích | Kết quả kiểm thử thực tế của từng lần chạy |

Ví dụ, catalog có thể mô tả một bảng là “tổng tiền đơn hàng đã thanh toán theo ngày”. Contract phải làm rõ ngày theo múi giờ nào, tiền tính bằng đơn vị nào và đơn hủy được xử lý ra sao. Lineage phải chỉ ra bảng được tạo từ snapshot nguồn nào, bởi mã biến đổi nào. Kết quả kiểm thử lại cho biết bản phát hành cụ thể có tuân thủ các cam kết đó hay không.

Không suy luận rằng có sơ đồ lineage nghĩa là mọi số liệu đều đúng. Cũng không coi một tệp contract trong Git là contract đã được thực thi.

## 3. Đề bài và ranh giới nghiệp vụ

### 3.1. Sản phẩm cần xây dựng

Sản phẩm có tên `orders_paid_daily_v1`, phục vụ phân tích tổng tiền đơn hàng ở trạng thái đã thanh toán. Đầu ra có một hàng cho mỗi cặp `(paid_date, currency)` xuất hiện trong dữ liệu đóng góp:

| Cột | Ý nghĩa |
|---|---|
| `paid_date` | Ngày của `paid_at` sau khi chuẩn hóa về UTC |
| `currency` | Mã tiền tệ của đơn hàng |
| `paid_order_count` | Số đơn có trạng thái hiện hành là `PAID` |
| `gross_paid_minor` | Tổng `amount_minor` của các đơn đó, theo đơn vị nhỏ nhất của từng tiền tệ |

Grain của bảng là ngày thanh toán và tiền tệ, không phải ngày nạp dữ liệu, đơn hàng hay khách hàng. Khóa `(paid_date, currency)` phải duy nhất và không null. Nếu một ngày không có đơn đóng góp thì không sinh hàng cho ngày đó; đây là bảng tổng hợp thưa, không phải lịch có sẵn các hàng bằng 0.

`gross_paid_minor` là chỉ tiêu của bài tập, không phải định nghĩa doanh thu kế toán. Bài này không tính hoàn tiền, thuế, tỷ giá hay phân bổ doanh thu. `2500 USD minor units` tương ứng 25,00 USD; `320000 VND minor units` tương ứng 320.000 VND. Không cộng các giá trị khác tiền tệ vào cùng một tổng và không chia tất cả tiền tệ cho 100.

### 3.2. Nguồn và quy tắc chọn bản ghi

Nguồn `raw.order_events_v1` là tập sự kiện bất biến, có các trường:

- `event_id`: định danh sự kiện, không null.
- `order_id`: định danh đơn hàng, không null.
- `event_version`: số nguyên dương, tăng khi hệ thống nguồn sửa trạng thái hoặc số tiền của một đơn.
- `event_time`: thời điểm nghiệp vụ phát sinh phiên bản sự kiện, UTC.
- `ingested_at`: thời điểm nền tảng nhận sự kiện, UTC.
- `paid_at`: thời điểm thanh toán, UTC; được phép null nếu đơn chưa thanh toán.
- `status`: một trong `CREATED`, `PAID`, `CANCELED`.
- `amount_minor`: số nguyên không âm; không dùng số thực dấu phẩy động cho tiền.
- `currency`: trong bài tập chỉ chấp nhận `VND` hoặc `USD`.

Mỗi sự kiện là ảnh đầy đủ của một phiên bản đơn hàng, không phải bản vá chỉ chứa vài cột thay đổi. `event_version` lớn nhất trong phạm vi snapshot được coi là hiện trạng có thẩm quyền của đơn. Không dùng sự kiện đến sau cùng để thay thế quy tắc này.

Quy tắc xử lý theo thứ tự:

1. Chọn snapshot đầu vào bất biến và chỉ nhận các bản ghi có `ingested_at < cutoff`.
2. Loại bản giao lại giống hệt nhau. Trong fixture, bản giao lại có tất cả các trường giống nhau. Nếu cùng `event_id` nhưng nội dung khác nhau thì đây là xung đột, phải chặn bản phát hành.
3. Kiểm tra mỗi cặp `(order_id, event_version)` chỉ còn một sự kiện có thẩm quyền. Nếu có nhiều sự kiện khác nhau cho cùng cặp, chặn và yêu cầu xử lý tại nguồn, không tự chọn theo thời điểm nhận.
4. Lấy phiên bản cao nhất của mỗi đơn trong toàn bộ dữ liệu đã chọn.
5. Chỉ giữ các đơn có trạng thái hiện hành `PAID`, sau đó mới lọc `paid_at` vào khoảng ngày cần tính và tổng hợp.

Không lọc ngày thanh toán trước bước chọn phiên bản hiện hành. Một phiên bản mới hơn có thể hủy đơn hoặc sửa ngày thanh toán; lọc sớm có thể giữ nhầm phiên bản cũ.

### 3.3. Thời gian phục vụ và dữ liệu đến muộn

Đợt đầu tính ngày 2026-05-01 theo khoảng nửa mở `[2026-05-01 00:00:00Z, 2026-05-02 00:00:00Z)`, với `cutoff = 2026-05-02 00:00:00Z`. Mục tiêu của bài tập là công bố kết quả chậm nhất 30 phút sau cutoff.

Kết quả đầu tiên là `PROVISIONAL`, vì còn có thể nhận dữ liệu đến muộn. Trong 72 giờ kể từ cuối ngày nghiệp vụ, các sự kiện đến muộn làm phát sinh bản sửa đổi của phân vùng liên quan. Hết cửa sổ đó, đánh dấu phân vùng `FINAL` theo chính sách bài tập. Nếu vẫn phát hiện sai sót sau thời hạn, cần quy trình điều chỉnh có phê duyệt, không lặng lẽ sửa bản đã tuyên bố cuối cùng.

Trạng thái provisional/final là metadata của phân vùng, không suy ra chỉ từ ngày chạy. Cửa sổ 72 giờ là giả định vận hành được đặt cho bài tập, không phải bảo đảm rằng ngoài đời mọi nguồn đều hoàn tất sau 72 giờ.

## 4. Thiết kế định danh và kiến trúc tích hợp

### 4.1. Bộ định danh chung

| Thực thể | Định danh dùng trong bài |
|---|---|
| Sản phẩm | `urn:de:product:training:orders_paid_daily:v1` |
| Dataset nguồn | `urn:de:dataset:training:raw:order_events:v1` |
| Dataset phục vụ | `urn:de:dataset:training:mart:orders_paid_daily:v1` |
| Job tổng hợp | `urn:de:job:training:build_orders_paid_daily:v1` |
| Lần thực thi đầu | `run-20260502-0000-a1` |
| Bản phát hành đầu | `rel-20260501-r1` |
| Bản sửa đổi có dữ liệu đến muộn | `rel-20260501-r2` |

Đây là quy ước định danh nội bộ của bài tập. Không giả định mọi catalog hoặc công cụ lineage hiểu trực tiếp định dạng này; adapter phải ánh xạ sang namespace và định danh của công cụ được chọn.

Dataset ID là định danh logic ổn định; đường dẫn vật lý và snapshot ID có thể thay đổi. `run_id` phân biệt lần thực thi, còn `release_id` phân biệt bản kết quả được quản lý để phục vụ. Một release có thể trải qua nhiều lần thử, nhưng mỗi lần thử phải có run ID riêng. Phải tách môi trường training, development và production để tránh nối nhầm lineage hoặc quyền truy cập.

### 4.2. Dòng dữ liệu và dòng metadata

```mermaid
flowchart LR
    A[Raw snapshot bất biến] --> B[Chuẩn hóa và khử giao lại]
    B --> C[Hiện trạng từng đơn]
    C --> D[Candidate tổng hợp theo ngày và tiền tệ]
    D --> Q[Cổng kiểm tra contract và chất lượng]
    Q --> R[Release registry và con trỏ phục vụ]
    R --> U[Người dùng được cấp quyền]
    K[Contract có phiên bản] --> Q
    B -. metadata .-> L[Lineage và bằng chứng chạy]
    C -. metadata .-> L
    D -. metadata .-> L
    R -. metadata .-> G[Catalog]
    K -. metadata .-> G
    L -. liên kết .-> G
```

Candidate được ghi ở vùng chưa phục vụ. Người sử dụng chỉ đọc qua điểm truy cập đã được quản lý, không đọc thư mục candidate hoặc bảng tạm theo mẫu tên “mới nhất”. Nếu không kiểm soát lối đọc này thì cổng chất lượng có thể bị bỏ qua.

Các nút chuẩn hóa và hiện trạng có thể là bảng, view hoặc mô hình logic trong một job. Sơ đồ phải ghi rõ loại nút. Không tạo ra các run giả cho từng CTE chỉ để sơ đồ có đủ ô.

## 5. Viết contract có thể kiểm chứng

### 5.1. Ví dụ contract nội bộ

Ví dụ sau là định dạng minh họa của dự án, không phải tệp bảo đảm tương thích với một chuẩn hay công cụ cụ thể. Khi triển khai, cần parser và ánh xạ rõ từng quy tắc sang phép kiểm tra có thể chạy.

```yaml
contract_format: training-contract/1
contract_id: orders-paid-daily
contract_version: 1.0.0
product_id: urn:de:product:training:orders_paid_daily:v1
dataset_id: urn:de:dataset:training:mart:orders_paid_daily:v1
owner_role: commerce-data-team
steward_role: commerce-analytics
grain: [paid_date, currency]
semantics:
  timezone: UTC
  contributing_status: PAID
  current_order_rule: highest_event_version_before_cutoff
  amount_unit: minor_unit_per_currency
  allowed_currencies: [VND, USD]
  missing_group: no_row
  exclusions: [refunds, tax_allocation, fx_conversion]
fields:
  paid_date:
    logical_type: date
    nullable: false
  currency:
    logical_type: string
    nullable: false
  paid_order_count:
    logical_type: int64
    nullable: false
    minimum: 1
  gross_paid_minor:
    logical_type: decimal
    precision: 38
    scale: 0
    nullable: false
    minimum: 0
quality_rules:
  - id: DQ-KEY
    check: unique
    columns: [paid_date, currency]
    severity: block
  - id: DQ-CURRENCY
    check: accepted_values
    column: currency
    values: [VND, USD]
    severity: block
  - id: DQ-RECONCILE
    check: reconcile_with_contributing_orders
    metrics: [paid_order_count, gross_paid_minor]
    group_by: [paid_date, currency]
    tolerance: 0
    severity: block
service_objectives:
  publication_deadline_minutes_after_cutoff: 30
  lineage_delivery_lag_minutes: 15
late_data:
  mutable_hours_after_business_day_end: 72
  update_mode: replace_affected_partition
classification: internal_aggregated
access_policy_ref: training-commerce-analytics-read
change_policy:
  breaking_change: new_major_dataset_and_consumer_migration
  retention_of_previous_release: until_replacement_verified
```

`decimal(38,0)` giữ tổng dưới dạng số nguyên chính xác trong phạm vi hỗ trợ, không biến tổng tiền thành số thực. Khi ánh xạ sang engine, phải kiểm tra tràn số cho cả số tiền nguồn, tổng tiền và số lượng; độ chính xác hữu hạn không đồng nghĩa không thể tràn.

Contract đầu ra cần được bổ sung bởi contract đầu vào cho sự kiện: trường bắt buộc, kiểu dữ liệu, tập trạng thái, quy tắc phiên bản, chống xung đột định danh và điều kiện `PAID` thì `paid_at` không null. Contract đầu ra không tự bảo vệ được pipeline trước nguồn thay đổi âm thầm.

### 5.2. Tách ba lớp kiểm tra

| Lớp | Ví dụ | Thời điểm |
|---|---|---|
| Kiểm tra định nghĩa | Contract parse được, rule ID duy nhất, mọi rule có bộ thực thi, có owner và đơn vị | Trước khi chạy pipeline |
| Kiểm tra dữ liệu | Không xung đột event ID, khóa đầu ra duy nhất, số tiền hợp lệ, đối soát bằng 0 | Sau khi có snapshot/candidate, trước khi phục vụ |
| Kiểm tra vận hành | Đúng cutoff, đủ manifest, có bản ghi lineage bền vững, đáp ứng hạn phục vụ | Trong lần chạy và lúc phát hành |

Bộ thực thi phải báo lỗi khi gặp `check` không được hỗ trợ. Nếu parser chấp nhận YAML nhưng bỏ qua quy tắc `DQ-RECONCILE`, hệ thống chỉ tạo cảm giác an toàn giả.

Mỗi kết quả kiểm tra cần lưu `rule_id`, contract version và digest, run ID, release ID, thời điểm, số bản ghi kiểm tra, số vi phạm và kết quả. Không đưa dữ liệu cá nhân hoặc toàn bộ hàng nguồn vào log lỗi để tiện gỡ lỗi.

## 6. Fixture để thực hành và tự kiểm chứng

### 6.1. Dữ liệu đầu vào

Tất cả thời điểm trong bảng đều là UTC. Để bảng ngắn gọn, các giá trị giờ chỉ thuộc ngày 2026-05-01, trừ những ô ghi đầy đủ ngày khác. Hai dòng `e02` là bản giao lại giống hệt, kể cả `event_time` và `ingested_at`.

| event_id | order_id | version | status | amount_minor | currency | paid_at | event_time | ingested_at |
|---|---|---:|---|---:|---|---|---|---|
| e01 | O1 | 1 | PAID | 100000 | VND | 08:00:00 | 08:00:00 | 08:01:00 |
| e02 | O2 | 1 | PAID | 200000 | VND | 09:00:00 | 09:00:00 | 09:01:00 |
| e02 | O2 | 1 | PAID | 200000 | VND | 09:00:00 | 09:00:00 | 09:01:00 |
| e03 | O1 | 2 | PAID | 120000 | VND | 08:00:00 | 09:30:00 | 09:31:00 |
| e04 | O3 | 1 | CANCELED | 80000 | VND | 10:00:00 | 11:00:00 | 11:01:00 |
| e05 | O4 | 1 | PAID | 50000 | VND | 23:50:00 | 23:50:00 | 2026-05-02 00:10:00 |
| e06 | O5 | 1 | PAID | 2500 | USD | 12:00:00 | 12:00:00 | 12:01:00 |

Cột `version` trong bảng tương ứng `event_version` trong schema. Không cần suy ra một sự kiện thanh toán cũ cho O3: nguồn ở đây là ảnh đầy đủ hiện trạng được cung cấp. Dù có `paid_at`, O3 không đóng góp vì trạng thái hiện hành là `CANCELED`.

Để tái lập chính xác, khi nhập fixture phải lưu đủ ngày và ký hiệu UTC cho mọi timestamp. Snapshot nguồn cần có định danh bất biến hoặc digest của tập dữ liệu; chỉ lưu cutoff không đủ nếu dữ liệu lịch sử có thể bị sửa.

### 6.2. Phần việc người học phải làm

1. Viết contract đầu vào và đầu ra, nêu rõ cách ánh xạ các kiểu logic vào engine.
2. Tạo bảng tổng hợp cho ngày 2026-05-01 từ snapshot có cutoff đầu tiên.
3. Tạo catalog entry và lineage nối được với cùng run, release, contract và snapshot.
4. Chạy lại cùng đầu vào, chứng minh điểm truy cập không xuất hiện hàng trùng hoặc release hiển thị trùng.
5. Tạo bản sửa đổi với cutoff `2026-05-02 01:00:00Z`, chứng minh dữ liệu đến muộn được tính đúng.
6. Tiêm các lỗi ở mục 11 vào từng lần thử độc lập và ghi lại hành vi của cổng phát hành.

Không sửa fixture gốc để làm cho kiểm thử vượt qua. Mỗi thử nghiệm lỗi dùng bản sao dữ liệu giả lập riêng.

### 6.3. SQL biến đổi minh họa

SQL dưới đây mô tả thuật toán sau khi kiểm tra nguồn đã đạt. Giả định timestamp đầu vào đã được chuẩn hóa UTC và session SQL dùng UTC; cách biểu diễn timestamp có múi giờ cần được điều chỉnh theo engine. Không sao chép trực tiếp sang một engine khác mà bỏ qua kiểu dữ liệu.

```sql
WITH before_cutoff AS (
    SELECT DISTINCT
        event_id, order_id, event_version, event_time, ingested_at,
        paid_at, status, amount_minor, currency
    FROM raw_order_events_v1
    WHERE ingested_at < TIMESTAMP '2026-05-02 00:00:00'
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY event_version DESC
           ) AS current_rank
    FROM before_cutoff
),
contributing_orders AS (
    SELECT order_id, paid_at, amount_minor, currency
    FROM ranked
    WHERE current_rank = 1
      AND status = 'PAID'
      AND paid_at >= TIMESTAMP '2026-05-01 00:00:00'
      AND paid_at <  TIMESTAMP '2026-05-02 00:00:00'
)
SELECT CAST(paid_at AS DATE) AS paid_date,
       currency,
       COUNT(*) AS paid_order_count,
       SUM(CAST(amount_minor AS DECIMAL(38, 0))) AS gross_paid_minor
FROM contributing_orders
GROUP BY CAST(paid_at AS DATE), currency;
```

`ROW_NUMBER` không giải quyết xung đột hai bản ghi có cùng phiên bản. Trước khi chạy truy vấn này, trên tập sau `DISTINCT`, phải xác minh cả hai phép kiểm tra sau trả về rỗng:

```sql
-- dedup_events là tập đã lọc cutoff và loại bản giao lại giống hệt.
SELECT event_id, COUNT(*) AS conflicting_rows
FROM dedup_events
GROUP BY event_id
HAVING COUNT(*) > 1;

SELECT order_id, event_version, COUNT(*) AS conflicting_versions
FROM dedup_events
GROUP BY order_id, event_version
HAVING COUNT(*) > 1;
```

Các kiểm tra null, kiểu, trạng thái, tiền tệ và tiền không âm cũng là điều kiện bắt buộc. Với dữ liệu thực tế, cần định nghĩa payload nghiệp vụ chuẩn hóa để nhận biết giao lại cùng sự kiện nhưng có metadata vận chuyển khác nhau. Không được mở rộng `DISTINCT` tùy tiện rồi làm mất bằng chứng xung đột.

Trong dự án dbt, có thể tách logic thành các model staging, hiện trạng và mart; dùng kiểm thử schema cùng truy vấn kiểm thử nghiệp vụ. Với Spark, cùng quy tắc có thể được thực hiện bằng phép khử trùng, cửa sổ theo đơn và tổng hợp. Dù dùng công cụ nào, kết quả contract phải được đưa về cùng bộ rule ID, không tạo hai định nghĩa nghiệp vụ riêng.

### 6.4. Phần tự đối chiếu

Chỉ xem phần này sau khi đã tự tính kết quả.

Với cutoff đầu tiên, có 6 dòng nguồn được nhận, gồm một bản giao lại của `e02`. Sau khử giao lại còn 5 sự kiện. Chọn hiện trạng còn 4 đơn: O1, O2, O3 và O5. O1 dùng phiên bản 2; O3 bị loại do hủy. Có 3 đơn đóng góp và 2 hàng tổng hợp:

| paid_date | currency | paid_order_count | gross_paid_minor |
|---|---|---:|---:|
| 2026-05-01 | VND | 2 | 320000 |
| 2026-05-01 | USD | 1 | 2500 |

Với cutoff thứ hai, nhận cả 7 dòng, còn 6 sự kiện sau khử giao lại, 5 đơn hiện trạng và 4 đơn đóng góp. Chỉ nhóm VND thay đổi thành số lượng 3, tổng 370000; nhóm USD vẫn là số lượng 1, tổng 2500. Bản `r2` thay thế kết quả phân vùng của `r1`, không nối thêm hai hàng vào điểm truy cập hiện hành.

Đối soát cần kiểm cả số lượng và tổng tiền theo từng nhóm, đồng thời kiểm nhóm thiếu hoặc thừa. Không chỉ so tổng toàn bảng, vì thiếu một nhóm và thừa một nhóm có thể triệt tiêu về số học. Ngoài kiểm tra chạy thường kỳ, cần fixture có kết quả độc lập như trên để tránh dùng chính cùng một lỗi SQL ở cả phép tính và phép đối soát.

## 7. Catalog như trang giới thiệu có thể truy vết

### 7.1. Metadata tối thiểu

```yaml
product_id: urn:de:product:training:orders_paid_daily:v1
dataset_id: urn:de:dataset:training:mart:orders_paid_daily:v1
display_name: Tổng tiền đơn đã thanh toán theo ngày và tiền tệ
description: >
  Dùng hiện trạng phiên bản cao nhất trước cutoff.
  Chỉ tính đơn PAID, không gồm hoàn tiền hoặc quy đổi tỷ giá.
owner_role: commerce-data-team
steward_role: commerce-analytics
consumer_group: commerce-analytics
grain: [paid_date, currency]
contract_ref: orders-paid-daily@1.0.0
access_policy_ref: training-commerce-analytics-read
classification: internal_aggregated
serving_entrypoint: mart.orders_paid_daily_v1
current_release_id: rel-20260501-r1
partition:
  paid_date: 2026-05-01
  state: PROVISIONAL
  cutoff_utc: '2026-05-02T00:00:00Z'
limitations:
  - Không sử dụng như số liệu doanh thu kế toán đã chốt.
  - Không cộng tiền giữa các currency khi chưa có mô hình tỷ giá.
```

Catalog entry cần liên kết đến schema, mô tả từng cột, contract gốc, lần kiểm thử gần nhất, lineage và hướng dẫn báo sự cố. Khi `r2` được phục vụ, `current_release_id` chuyển sang `r2`; lịch sử `r1` vẫn được giữ theo chính sách để kiểm toán và tái lập.

Không đưa toàn bộ lịch sử run vào một trường mô tả dài. Lưu các lần chạy trong kho metadata phù hợp, rồi liên kết từ catalog đến bộ lọc theo dataset hoặc release.

### 7.2. Quyền truy cập và phân loại

Catalog mô tả chính sách, còn hệ thống truy vấn hoặc lưu trữ phải thực thi quyền. Một nhãn `internal_aggregated` không tự ngăn truy cập vào nguồn chi tiết. Người chỉ được xem mart không mặc nhiên được đọc raw thông qua liên kết lineage.

Catalog và lineage có thể tiết lộ tên nguồn nhạy cảm, query text, cấu trúc tổ chức hoặc vị trí lưu trữ. Phải kiểm soát quyền xem metadata, lược bỏ thông tin bí mật và không nhúng token, chuỗi kết nối hay dữ liệu khách hàng vào các ví dụ hàng mẫu.

## 8. Lineage có bằng chứng thực thi

### 8.1. Phân biệt lineage thiết kế và lineage quan sát được

- Lineage thiết kế đến từ mô hình, cấu hình hoặc phân tích mã. Nó cho biết đường phụ thuộc dự kiến và hỗ trợ đánh giá tác động thay đổi.
- Lineage thực thi ghi lại job và run đã thực sự đọc/ghi dataset hoặc snapshot nào. Nó hỗ trợ điều tra một bản kết quả cụ thể.
- Lineage mức cột mô tả phép tạo trường đầu ra từ trường đầu vào. Việc suy ra tự động có thể không đầy đủ khi có SQL động, UDF hoặc logic ngoài engine.

Cần lưu nguồn bằng chứng của mỗi cạnh, chẳng hạn `declared`, `compiled` hoặc `runtime`. Không trộn các loại rồi công bố toàn bộ là lineage đã quan sát.

Ví dụ ánh xạ cột ở đầu ra:

| Cột đầu ra | Trường nguồn và phép tính |
|---|---|
| `paid_date` | `paid_at`, lấy ngày UTC sau khi chọn hiện trạng |
| `currency` | `currency` của hiện trạng đơn đóng góp |
| `paid_order_count` | Đếm `order_id` sau khử giao lại, chọn phiên bản và lọc `status` |
| `gross_paid_minor` | Tổng `amount_minor`, phụ thuộc cả bộ lọc trạng thái, ngày và quy tắc phiên bản |

Chỉ nối `gross_paid_minor` với `amount_minor` sẽ bỏ mất các phụ thuộc điều kiện. Việc sửa `status` hoặc `event_version` cũng có thể làm chỉ tiêu thay đổi.

### 8.2. Bản ghi lineage chuẩn hóa của dự án

Ví dụ JSON sau là mô hình sự kiện nội bộ, không phải payload có thể gửi nguyên trạng đến một API lineage tiêu chuẩn:

```json
{
  "event_type": "CANDIDATE_VALIDATED",
  "event_id": "lineage-run-20260502-0000-a1-validated",
  "job_id": "urn:de:job:training:build_orders_paid_daily:v1",
  "run_id": "run-20260502-0000-a1",
  "release_id": "rel-20260501-r1",
  "contract_ref": "orders-paid-daily@1.0.0",
  "inputs": [
    {
      "dataset_id": "urn:de:dataset:training:raw:order_events:v1",
      "snapshot_id": "fixture-snapshot-01",
      "cutoff_utc": "2026-05-02T00:00:00Z"
    }
  ],
  "outputs": [
    {
      "dataset_id": "urn:de:dataset:training:mart:orders_paid_daily:v1",
      "snapshot_id": "candidate-rel-20260501-r1",
      "row_count": 2
    }
  ],
  "quality_summary": {"blocking_failed": 0},
  "publication_state": "NOT_YET_PUBLISHED"
}
```

Manifest của release còn phải chứa revision mã nguồn, phiên bản runtime cần thiết, cấu hình biến đổi và digest của contract thực dùng. Digest được tính từ nội dung contract đã chốt trong repository theo một quy tắc byte/canonicalization công bố rõ; không điền một hash giả để đủ trường.

Nếu tích hợp OpenLineage hoặc một collector cụ thể, adapter chịu trách nhiệm chuyển job, run, input/output và metadata bổ sung sang đúng schema của giao thức được triển khai. Phải kiểm thử adapter với collector; JSON nội bộ phía trên chỉ giúp thống nhất mô hình trong bài tập.

Sự kiện `CANDIDATE_VALIDATED` không chứng minh người dùng đã đọc được dữ liệu. Chỉ ghi `PUBLISHED` sau khi con trỏ phục vụ chuyển thành công. Một run thất bại vẫn cần sự kiện kết thúc cùng nguyên nhân và các đầu ra đã tạo, nhưng đầu ra chưa công bố phải được gắn đúng trạng thái.

### 8.3. Độ phủ lineage cần có mẫu số

Giả sử thiết kế có ba cạnh bắt buộc: raw → dedup, dedup → current và current → mart. Nếu chỉ có bằng chứng runtime cho hai cạnh thì độ phủ cạnh của lần chạy là `2 / 3`, không phải “100% vì job cuối thành công”.

Nếu triển khai cả ba bước trong một job và chỉ quan sát được cạnh raw → mart, phải báo độ phủ theo mô hình runtime đã định nghĩa, đồng thời công khai rằng các bước nội bộ mới là lineage khai báo. Không tự đổi mẫu số sau lần chạy để làm tỷ lệ đẹp hơn. Độ phủ cột, độ phủ job và độ phủ dataset là các chỉ số khác nhau.

## 9. Phát hành an toàn và chịu được lỗi metadata

### 9.1. Manifest là điểm nối

Mỗi release có manifest bất biến gồm tối thiểu:

- Product/dataset ID, release ID, run ID và phân vùng chịu tác động.
- Snapshot nguồn, cutoff, snapshot candidate và revision mã nguồn.
- Contract version, digest và kết quả toàn bộ quy tắc chặn.
- Catalog metadata đã kiểm tra: owner, phân loại, chính sách truy cập, ngữ nghĩa.
- Lineage event ID, trạng thái giao nhận metadata và thời gian.
- Trạng thái phân vùng provisional/final và release trước bị thay thế.

Catalog, lineage và quality report cùng tham chiếu manifest này. Nếu contract ghi `1.0.0` nhưng run đã nạp nội dung khác với digest trong manifest, không được phát hành dù schema trông giống nhau.

### 9.2. Trình tự điều phối

```text
1. Giữ khóa phát hành theo dataset và phân vùng hoặc lấy phiên bản con trỏ hiện tại.
2. Chốt đầu vào: snapshot, cutoff, code revision, contract version/digest.
3. Kiểm tra định nghĩa contract và metadata bắt buộc.
4. Kiểm tra nguồn, xây candidate bất biến, chạy kiểm tra đầu ra.
5. Đọc lại candidate, hoàn tất manifest và lưu bằng chứng bền vững.
6. Trong giao dịch của registry:
   - ghi release cùng manifest;
   - ghi các sự kiện cần đồng bộ vào outbox;
   - đổi con trỏ phục vụ bằng compare-and-swap với phiên bản ở bước 1.
7. Sau commit, worker outbox đồng bộ catalog và lineage collector.
8. Kiểm tra lại điểm truy cập và trạng thái đồng bộ; ghi kết quả.
```

Đây là giả mã kiến trúc, không phải lệnh có thể chạy trực tiếp. Muốn bước 6 nguyên tử, release registry, outbox và con trỏ phải nằm trong cùng ranh giới giao dịch hoặc dùng cơ chế commit tương đương được hệ thống lưu trữ hỗ trợ. Không giả định một giao dịch SQL bao trùm được kho dữ liệu, catalog và collector độc lập.

Nếu điểm phục vụ là một view được thay bằng DDL ở hệ thống khác, cần thiết kế cơ chế commit/phục hồi riêng và chứng minh tính nhất quán. Chỉ ghi con trỏ trong registry nhưng người dùng vẫn đọc bảng cũ không tạo ra một bản phát hành đúng.

### 9.3. Chính sách lỗi

| Sự cố | Hành vi yêu cầu |
|---|---|
| Contract hoặc quality rule chặn thất bại | Không đổi con trỏ, giữ bản tốt gần nhất, lưu bằng chứng lỗi |
| Thiếu owner, đơn vị hoặc phân loại bắt buộc | Chặn trước publish, không để catalog tự bổ sung sau |
| Không lưu được manifest/outbox bền vững | Chặn publish vì mất liên kết kiểm toán |
| Collector tạm ngừng nhưng outbox đã lưu | Cho phép phục vụ theo chính sách bài tập, đánh dấu metadata pending và retry |
| Độ trễ giao lineage vượt 15 phút | Cảnh báo và chặn release tiếp theo cho đến khi khôi phục; không tự rút dữ liệu tốt đang phục vụ |
| Hai run cùng sửa một phân vùng | Chỉ run có compare-and-swap hợp lệ được chuyển con trỏ; run còn lại phải đọc lại trạng thái và quyết định lại |
| Đồng bộ catalog bị gửi trùng | Upsert theo dataset/release; không sinh nhiều sản phẩm logic |

Catalog search index có thể cập nhật chậm hơn dữ liệu. Trang sản phẩm phải hiển thị thời điểm đồng bộ và release mà metadata đang nói tới. Chính sách quyền truy cập quan trọng phải được thực thi tại hệ thống có thẩm quyền, không phụ thuộc việc một nhãn vừa được index hay chưa.

### 9.4. Chạy lại và backfill

Khóa idempotency cho phát hành có thể được tạo từ dataset ID, phân vùng, snapshot đầu vào, code revision và contract digest. Chạy lại cùng khóa không tạo một bản phục vụ trùng; vẫn có thể tạo run ID mới để lưu lần thử. Nếu khóa giống nhưng candidate khác digest thì phải điều tra tính không xác định, không âm thầm coi là cùng kết quả.

Với `r2`, dựng lại kết quả của phân vùng bị tác động rồi thay nguyên tử, không append vào `r1`. Nếu một phiên bản mới sửa `paid_at` từ ngày A sang B, cả phân vùng A và B đều bị ảnh hưởng; nếu đơn chuyển sang `CANCELED`, cần xóa đóng góp cũ ở ngày A. Việc tìm phân vùng tác động phải dựa trên trạng thái cũ và mới hoặc xây lại phạm vi phù hợp.

Rollback cũng là một hành động phát hành có kiểm soát: xác minh snapshot cũ còn tồn tại, contract và điểm truy cập còn tương thích, chuyển con trỏ và ghi sự kiện rollback. Đổi nhãn trong catalog mà không đổi dữ liệu phục vụ không phải rollback.

## 10. Kiểm soát thay đổi contract trong DataOps

### 10.1. Thay đổi nào có thể phá vỡ người dùng?

| Đề xuất | Đánh giá | Cách xử lý |
|---|---|---|
| Sửa mô tả chính tả, không đổi nghĩa | Thường không phá vỡ hành vi | Kiểm tra metadata, phát hành revision theo quy ước dự án |
| Thêm cột nullable | Có thể tương thích với bên chỉ chọn cột cụ thể | Kiểm thử cả consumer dùng `SELECT *`, serializer và mô hình ánh xạ vị trí |
| Đổi `gross_paid_minor` sang tiền theo đơn vị chính | Đổi ngữ nghĩa, dù vẫn là kiểu số | Tạo major version mới, không thay âm thầm |
| Đổi UTC sang ngày theo múi giờ khác | Đổi khóa nhóm và ranh giới ngày | Dataset/contract mới và kế hoạch di chuyển |
| Đổi grain từ ngày-tiền tệ sang ngày-cửa hàng-tiền tệ | Thay đổi khóa và số hàng | Major version mới hoặc sản phẩm riêng |
| Nới thời hạn công bố từ 30 lên 120 phút | Có thể phá vỡ lịch chạy downstream | Thỏa thuận lại với consumer trước áp dụng |

Số phiên bản tự nó không chứng minh tương thích. CI phải so sánh cả schema và các trường ngữ nghĩa quan trọng, rồi chạy kiểm thử consumer đại diện. Thay đổi mô tả chứa định nghĩa mới cũng có thể là thay đổi phá vỡ.

### 10.2. Luồng thay đổi đề xuất

1. Mở yêu cầu thay đổi gồm lý do, contract diff, nhóm người dùng và phân vùng bị ảnh hưởng.
2. Dùng lineage và danh sách consumer đăng ký để xác định downstream cần kiểm thử. Với UDF hoặc lineage thiếu, ghi rõ phần chưa biết và bổ sung xác minh.
3. CI kiểm tra parser, compatibility, unit fixture, quality rules và metadata bắt buộc.
4. Chạy candidate song song; so sánh số hàng, nhóm khóa và chênh lệch chỉ tiêu có giải thích.
5. Owner và consumer xác nhận kế hoạch chuyển đổi; công bố thời hạn giữ phiên bản cũ.
6. Phát hành, theo dõi, rồi mới ngừng phiên bản cũ khi đạt điều kiện đã thống nhất.

Trong dự án dùng dbt, các artifact của mô hình và kết quả chạy có thể là đầu vào cho adapter catalog/lineage. Với Spark, adapter cần thu thập rõ input/output thực tế cùng thông tin lần chạy. Không coi việc có artifact trong thư mục là metadata đã được collector nhận và liên kết đúng.

Với nguồn thời gian thực, áp dụng kiểm tra contract ngay khi nạp sự kiện và lưu sự kiện lỗi vào vùng cách ly có kiểm soát. Tuy nhiên, watermark là chính sách xử lý dữ liệu đến muộn của engine, không phải bằng chứng dữ liệu nghiệp vụ đã đầy đủ. Bản tổng hợp phục vụ vẫn cần snapshot/checkpoint, quy tắc cập nhật và lineage đủ tái lập.

## 11. Ma trận thử lỗi bắt buộc

Mỗi hàng dưới đây là một thử nghiệm độc lập từ trạng thái tốt, không cộng dồn các lỗi.

| Mã | Thay đổi hoặc lỗi giả lập | Điều cần chứng minh |
|---|---|---|
| T01 | Fixture gốc, cutoff đầu tiên | Có 2 hàng đúng, contract đạt, catalog/lineage cùng release `r1` |
| T02 | Chạy lại đúng snapshot, code và contract | Không tăng tổng và không tạo bản phục vụ trùng |
| T03 | Cutoff thứ hai nhận `e05` đến muộn | `r2` có VND 370000, số lượng 3; USD không đổi |
| T04 | Thêm sự kiện `e02` nhưng đổi số tiền thành 210000 | Phát hiện xung đột event ID, không chuyển con trỏ |
| T05 | Thêm event ID mới nhưng trùng `(O1, 2)` với payload khác | Phát hiện xung đột phiên bản, không chọn tùy ý |
| T06 | Một đơn PAID có `paid_at` null | Chặn theo contract nguồn, không bỏ hàng rồi công bố tổng thấp hơn |
| T07 | Bỏ trường đơn vị tiền hoặc owner khỏi metadata bắt buộc | Kiểm tra định nghĩa thất bại trước publish |
| T08 | Collector ngừng nhận, outbox vẫn ghi được | Release hợp lệ có trạng thái pending; gửi lại không sinh lineage trùng |
| T09 | Ghi outbox thất bại | Registry không chuyển con trỏ, bản cũ còn đọc được |
| T10 | Đổi số tiền sang đơn vị chính nhưng giữ tên cột | Compatibility gate hoặc kiểm thử ngữ nghĩa chặn thay đổi |
| T11 | Hai lần chạy cạnh tranh cho cùng phân vùng | Chỉ một compare-and-swap thành công, không ghi đè kết quả mới bằng bản cũ |
| T12 | Run tạo candidate xong rồi lỗi trước commit | Candidate không trở thành dữ liệu phục vụ; run có trạng thái kết thúc lỗi |

Cần kiểm tra cả trường hợp process dừng sau commit nhưng trước khi nhận xác nhận thành công. Khi khởi động lại, tra registry bằng khóa idempotency trước khi thử publish lại. Timeout phía client không chứng minh giao dịch phía server chưa commit.

## 12. Bộ bàn giao và tiêu chí đánh giá

### 12.1. Bộ bàn giao của người học

Bộ bàn giao nên gồm các nhóm artifact sau. Đây là danh sách yêu cầu cho dự án thực hành, không phải yêu cầu chạy hệ thống cloud thật:

- Contract đầu vào, contract đầu ra và bảng ánh xạ rule sang phép kiểm tra.
- Fixture, SQL hoặc mã biến đổi, kết quả kỳ vọng và báo cáo kiểm thử.
- Catalog entry, data dictionary, chính sách quyền và hạn chế sử dụng.
- Lineage khai báo, lineage runtime hoặc bằng chứng mô phỏng được gắn nhãn rõ.
- Manifest cho `r1`, `r2`, sơ đồ trạng thái publish và thiết kế idempotency/outbox.
- Báo cáo thử lỗi T01–T12, chỉ rõ release phục vụ trước và sau mỗi lần thử.
- Runbook ngắn: ai xử lý lỗi, cách cách ly, cách chạy lại, cách xác minh và rollback.

### 12.2. Thang tự đánh giá

| Hạng mục | Điểm | Dấu hiệu đạt |
|---|---:|---|
| Contract và ngữ nghĩa | 20 | Grain, đơn vị, cutoff, trạng thái và chính sách thay đổi rõ ràng |
| Biến đổi và đối soát | 20 | Đúng fixture, loại giao lại, chọn hiện trạng đúng, xử lý late data |
| Catalog và quản trị | 15 | Có owner, giới hạn, điểm truy cập, quyền và release chính xác |
| Lineage và tái lập | 20 | Liên kết đúng snapshot/run/code/contract, phân biệt bằng chứng với khai báo |
| Phát hành và phục hồi | 15 | Không lộ candidate, idempotent, xử lý được lỗi một phần |
| Thử lỗi và runbook | 10 | Có bằng chứng trước/sau, không chỉ chụp màn hình trạng thái thành công |

Bài chưa đạt yêu cầu nếu công bố dữ liệu khi một rule chặn thất bại, dù tổng điểm các mục khác cao. Cũng chưa đạt nếu các liên kết catalog và lineage không truy được về cùng release mà người sử dụng đang đọc.

## 13. Những lỗi thiết kế cần tránh

- **Đồng bộ tên thay vì định danh:** hai bảng trùng tên ở hai môi trường bị ghép thành một nút lineage. Dùng ID có namespace và môi trường.
- **Để tài liệu và runtime trôi lệch:** catalog ghi số tiền theo đồng nhưng pipeline trả đơn vị nhỏ nhất. Gắn metadata với contract digest và release.
- **Bỏ qua lỗi nguồn để giữ pipeline xanh:** loại sự kiện PAID thiếu thời điểm mà không công khai làm tổng bị thiếu. Áp dụng chính sách chặn hoặc cách ly đã thỏa thuận, không tự giảm chất lượng.
- **Dùng latest path làm bằng chứng:** không biết mã và snapshot đã tạo số liệu cũ. Lưu manifest và snapshot có thể truy hồi.
- **Coi collector thành công là dữ liệu đã publish:** metadata đã gửi nhưng con trỏ chưa chuyển. Ghi rõ trạng thái candidate, validated và published.
- **Ghi quyền trong catalog nhưng không thực thi:** người dùng vẫn đọc được raw hoặc candidate. Kiểm tra quyền tại điểm truy cập thực tế.
- **Chỉ kiểm schema:** cột không đổi nhưng công thức, múi giờ hoặc đơn vị đã đổi. Bổ sung kiểm thử ngữ nghĩa và consumer.

## 14. Kết luận

Tích hợp catalog, lineage và contract thành công khi người dùng có thể đi từ một hàng kết quả đang phục vụ đến định nghĩa nghiệp vụ, cam kết chất lượng, phiên bản mã, snapshot nguồn và người chịu trách nhiệm mà không phải đoán.

Trong bài capstone này, hợp đồng xác định điều phải đúng; pipeline tạo và kiểm chứng candidate; lineage lưu bằng chứng hình thành; catalog giúp khám phá và sử dụng đúng; cơ chế phát hành bảo đảm tất cả cùng nói về một release. Thiết kế đó hữu ích cho cả kho dữ liệu theo lô và lakehouse có đầu vào thời gian thực, miễn là ranh giới thời gian, cập nhật và mức bảo đảm được công bố rõ.

