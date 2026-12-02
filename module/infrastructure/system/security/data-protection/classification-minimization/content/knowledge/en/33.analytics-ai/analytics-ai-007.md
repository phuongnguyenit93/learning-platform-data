# Aggregation

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **Aggregation (tổng hợp dữ liệu)** là gì, vì sao được dùng trong analytics và AI, và phân biệt dữ liệu tổng hợp với dữ liệu dòng, dữ liệu ẩn danh, pseudonymization, masking, sampling, feature engineering và thống kê có bảo đảm quyền riêng tư.
- Thiết kế **aggregate theo mục đích**: chỉ lấy dữ liệu và chiều phân nhóm thực sự cần cho KPI, giám sát vận hành, phân tích sản phẩm hoặc đặc trưng mô hình; tránh xây kho raw data chỉ vì “sẽ dùng sau”.
- Chọn đúng **grain** (đơn vị bản ghi), dimensions, measures, cửa sổ thời gian, timezone, quy tắc loại trừ, chất lượng nguồn và phép tính; hiểu tính **additive, semi-additive, non-additive** để không tính sai KPI.
- Áp dụng các kỹ thuật **SQL GROUP BY, COUNT DISTINCT, FILTER, GROUPING SETS**, batch/stream/window aggregation, materialized views và incremental updates mà không vô tình nhân bản PII.
- Nhận diện rủi ro của **small cells, singling out, linkability, differencing, repeated queries, overlapping groups, outliers, high-cardinality dimensions và auxiliary data**; biết rằng “chỉ công bố số liệu tổng hợp” **không tự đồng nghĩa ẩn danh**.
- Đề xuất **dimension allowlist, ngưỡng nhóm, suppression, coarsening, query restrictions, rate limits, privacy budgets** và các biện pháp hỗ trợ khác, đồng thời nêu rõ giới hạn của từng biện pháp.
- Hiểu trực giác về **differential privacy (DP)**, độ nhạy, clipping, contribution bounds, ngân sách `ε`/`δ` và tính gộp tổn thất quyền riêng tư; phân biệt DP với thresholding hoặc thêm noise tùy tiện.
- Giới hạn quyền **theo tenant, purpose, subject và data classification** từ trước phép tổng hợp; không dùng aggregate để vòng qua row-level authorization hoặc tạo API truy vấn có thể suy ngược người.
- Thiết kế **aggregate store, BI dashboard, API, ML feature pipeline và AI output** có provenance, version, owner, retention, correction/deletion propagation, access control, audit và kiểm thử.
- Phân tích case study, viết bài thực hành, ma trận kiểm thử và checklist để có thể đánh giá cả **tính đúng nghiệp vụ lẫn rủi ro quyền riêng tư**.

## 1. Aggregation là gì?

**Aggregation** là quá trình lấy nhiều bản ghi, sự kiện hoặc quan sát và kết hợp thành một hay nhiều **chỉ số đại diện** theo quy tắc định nghĩa trước. Các phép thường gặp gồm `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, `COUNT DISTINCT`, tỷ lệ, histogram, percentile và các chỉ số theo nhóm hoặc cửa sổ thời gian.

Ví dụ một nền tảng giao nhận có 10.000 events `ShipmentDelivered` và muốn biết **tỷ lệ giao đúng hạn theo tuần và khu vực**. Để tính KPI, người xem có thể không cần biết tên, số điện thoại, địa chỉ chi tiết hay mã vận đơn của từng người. Một aggregate phù hợp chỉ giữ **tuần, khu vực ở mức đủ rộng, tổng số đơn hợp lệ và số đơn đúng hạn**, kèm phiên bản định nghĩa.

Aggregation có hai giá trị quan trọng:

1. **Tối giản dữ liệu cho người sử dụng:** Người xem KPI không cần quyền truy cập toàn bộ records gốc.
2. **Đo lường hiệu quả:** Giảm dữ liệu phải truyền/tính/render trên dashboard hoặc feature service.

Nhưng aggregate **vẫn có thể tiết lộ thông tin về cá nhân**, đặc biệt khi nhóm nhỏ, có dữ liệu phụ trợ hoặc cho phép truy vấn chồng lấn. Không được mặc định rằng “đã GROUP BY” tức là đã anonymize.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Aggregation là một quyết định trong **data lifecycle**: xác định mục đích, giảm trường thu thập, phân loại input/output, hạn quyền truy cập và chia sẻ, xử lý bản sao, retention và xóa/correction phù hợp. Chủ đề này đặt trong chương **Analytics và AI**, nơi các pipeline thống kê, BI, feature store và AI có thể tạo các sản phẩm dữ liệu mới từ nguồn đã được bảo vệ.

> **Nguyên tắc:** Chỉ tổng hợp đúng những dữ liệu được phép dùng cho mục đích rõ ràng, xuất kết quả với độ chi tiết **ít nhất mà vẫn đủ hữu ích**, và đánh giá rủi ro nhận diện **trước khi mở quyền truy vấn/chia sẻ**.

### 1.1. Ví dụ đối chiếu raw và aggregate

**Bản ghi raw giả lập:**

| shipment_ref | recipient_phone | district | delivered_at | on_time |
|---|---|---|---|---|
| SHIP-TEST-001 | 0000000000 | Khu A | 2026-11-24T10:00Z | true |
| SHIP-TEST-002 | 0000000001 | Khu A | 2026-11-24T11:00Z | false |
| SHIP-TEST-003 | 0000000002 | Khu B | 2026-11-25T13:00Z | true |

**Aggregate về số lượng theo khu và tuần:**

| week_start | area_group | delivered_count | on_time_count |
|---|---|---:|---:|
| 2026-11-23 | Khu A | 2 | 1 |
| 2026-11-23 | Khu B | 1 | 1 |

Bảng thứ hai không có phone và shipment ID. Tuy nhiên **Khu B chỉ một shipment**. Nếu người xem biết ai nhận hàng trong Khu B tuần đó, aggregate có thể tiết lộ thông tin đơn hàng của họ. Vì vậy **bỏ direct identifiers chưa đủ**.

### 1.2. Tạo aggregate không xóa source

Chạy `SELECT area, COUNT(*) ... GROUP BY area` không xóa, ẩn danh hoặc giảm retention của bảng nguồn. Dữ liệu raw vẫn nằm ở DB, replica, logs, warehouse và backups, trừ khi có workflow xử lý riêng. Aggregate output là **data asset mới** cần owner, classification và lifecycle.

### 1.3. Cùng một phép tính có thể có rủi ro khác nhau

- Tổng giao hàng toàn quốc một quý: thường ít nhận diện hơn một hàng theo số nhà.
- Số đơn của một khách theo giờ: có thể là **behavioral profile**, dù là count.
- Trung bình lương trong nhóm 2 người: có thể suy ra lương khi biết một người.
- Tỷ lệ lỗi thiết bị theo phòng khám nhỏ: có thể tiết lộ tình trạng sức khỏe nếu nhóm hiếm.
- KPI hiển thị sau khi áp filter cá nhân: có thể biến bảng tổng hợp thành truy vấn từng người.

Do đó privacy assessment phải xét **dimension, độ hiếm, query interface, đối tượng nhận và dữ liệu ngoài hệ thống**, không chỉ hàm thống kê.

## 2. Thuật ngữ và ranh giới khái niệm

| Thuật ngữ | Ý nghĩa | Không nên nhầm với |
|---|---|---|
| **Raw record** | Một đơn vị dữ liệu/sự kiện nguồn | Không nhất thiết luôn có PII trực tiếp |
| **Aggregation** | Tổng hợp nhiều đơn vị theo một phép tính | Anonymization |
| **Aggregate record** | Một dòng kết quả theo nhóm/cửa sổ | Không chắc là dữ liệu không nhận diện |
| **Grain** | Một dòng đại diện cho đơn vị gì | Độ lớn vật lý của file |
| **Dimension** | Thuộc tính dùng phân nhóm/lọc | Bất kỳ field nào cũng an toàn để group |
| **Measure** | Đại lượng đếm, cộng, tỷ lệ… | Direct identifier cần được giữ |
| **Materialized aggregate** | Kết quả được lưu sẵn/cập nhật | Chỉ là kết quả query tạm, không có lifecycle |
| **Pseudonymization** | Thay identifier bằng token nhưng vẫn có thể liên kết | Aggregation hoặc anonymization |
| **Masking** | Che khi hiển thị/truy xuất | Đã loại dữ liệu nguồn |
| **Anonymization** | Làm dữ liệu không còn nhận diện được theo đánh giá và bối cảnh áp dụng | Mọi kết quả GROUP BY |
| **Suppression** | Không công bố một nhóm/giá trị | Chứng minh không suy ra từ tổng/nhóm khác |
| **Coarsening/generalization** | Làm nhóm thô hơn: ngày→tuần, quận→khu vực | Bảo đảm không nhận diện trong mọi tập hợp |
| **Differential privacy** | Khuôn khổ định lượng ảnh hưởng của một đơn vị vào kết quả có noise/giới hạn phù hợp | Thêm số ngẫu nhiên không có phân tích |
| **Secure aggregation** | Cơ chế mã hóa/protocol để bên tổng hợp thấy tổng mà không dễ thấy đầu vào từng bên | Tự bảo vệ output trước suy luận |
| **KPI/data product** | Chỉ số/tài sản phục vụ quyết định, có owner và semantic contract | Output vô chủ có thể chia sẻ vô hạn |
| **Feature aggregation** | Tính feature từ nhiều events cho AI/ML | Feature luôn không nhạy cảm |

### 2.1. Aggregation khác sampling

Sampling chọn một phần dữ liệu; aggregation kết hợp nhiều quan sát. Có thể **sample rồi aggregate**, nhưng sampling một tập vẫn giữ raw records cho các đơn vị được chọn. Không thể coi lấy 1% khách là đã ẩn danh.

### 2.2. Aggregation khác encryption

Encryption bảo vệ dữ liệu khi ở trạng thái bản mã và có khóa/điều kiện giải mã; aggregation tạo **thông tin mới**. Một aggregate được mã hóa vẫn có thể tiết lộ nếu được giải mã và chia sẻ ngoài phạm vi; một aggregate ít nhạy cảm hơn vẫn cần review trước khi public.

### 2.3. “Derived” không có nghĩa “không phải personal data”

Một score rủi ro, số lượng giao dịch theo cá nhân, số lần mở app hoặc trung bình chi tiêu theo thiết bị có thể liên kết lại người. Cần đánh giá data categories **của output**, không kế thừa nhãn “thấp” chỉ vì output là số.

## 3. Bắt đầu bằng purpose, necessity và người nhận

Trước khi viết SQL, trả lời:

1. **Decision:** Người dùng chỉ số cần ra quyết định gì?
2. **Purpose:** Xử lý này có được phê duyệt trong data inventory/purpose register không?
3. **Minimum data:** Cần những events/fields/period thật sự nào?
4. **Grain/dimensions:** Cấp chi tiết ít nhất để quyết định hữu ích?
5. **Recipients:** Dashboard nội bộ, vendor, public, ML feature service hay một tenant?
6. **Sensitivity:** Output có thể nhận diện hoặc suy ngược dữ liệu nguồn không?
7. **Lifecycle:** Lưu aggregate trong bao lâu, xử lý source correction/deletion thế nào?
8. **Evidence:** Kiểm tra tính đúng KPI và privacy leakage bằng cách nào?

### 3.1. Ví dụ necessity matrix

Mục tiêu: tỷ lệ giao đúng hạn theo tuần ở cấp khu vực lớn.

| Dữ liệu nguồn | Cần cho metric? | Quyết định |
|---|---|---|
| `shipment_ref` | Có thể cần **dedup tại tầng xử lý** | Không lưu vào output aggregate |
| `delivered_at` | Có | Dùng để gán tuần, có thể chỉ giữ week bucket |
| `promised_at` | Có nếu định nghĩa đúng hạn so với mốc hẹn | Chỉ dùng tính toán, hạn raw output |
| `delivery_status` | Có | Lọc completed/valid events |
| `region_code` | Có | Coarsen ở mức đã duyệt |
| `district/street/house_no` | Không cho KPI này | Không đưa vào pipeline/output |
| `recipient_phone` | Không | Không copy sang analytics |
| `customer_email` | Không | Không copy |
| `driver_note` | Không | Không copy text tự do |
| `payment_card_data` | Không | Tách khỏi purpose vận hành |
| `event_id/source_version` | Có thể cần để dedup/quality | Lưu theo lineage với IAM và retention riêng |
| `tenant_ref` | Cần cho isolation | Enforce trước aggregation, không expose trái quyền |

**Điểm tinh tế:** Không lưu shipment ID trong aggregate không có nghĩa không cần ID ở mọi bước. Pipeline có thể cần opaque event/reference để xử lý duplicate. Nhưng chỉ giữ ở **staging/state** có scope và lifecycle, không đưa vào dashboard.

### 3.2. Các đối tượng nhận khác nhau cần độ thô khác nhau

- Operations owner được xem số liệu theo vùng/ngày.
- Executive dashboard xem theo tháng/khu lớn.
- External partner chỉ xem đơn được phân công hoặc aggregate có mục đích hợp lệ.
- Public report có thể cần coarsening/suppression/DP và review mạnh hơn.
- AI feature service có thể cần feature per-subject có rủi ro cao, không thể dùng nhãn “aggregate” để bypass user-level access.

### 3.3. Không lấy “đã thu hợp lệ” làm phép chia sẻ tùy ý

Dữ liệu thu để giao hàng không tự được phép đưa toàn bộ raw contact sang marketing warehouse/AI training. Aggregation mới cũng là một hoạt động xử lý và tạo asset; kiểm tra **purpose compatibility, recipients và source authorization**.

### 3.4. Tránh tạo data lake raw chỉ để có KPI nhỏ

Nếu mục tiêu chỉ là số đơn theo tuần, xem khả năng tính aggregate **gần nguồn** và xuất ít trường thay vì mirror toàn bộ Customer/Order tables sang warehouse. Không nên hy sinh khả năng đối soát/quality, nhưng data minimization phải là lựa chọn thiết kế ban đầu.

## 4. Grain, dimension và measure

### 4.1. Grain quyết định ý nghĩa của một dòng

Ví dụ:

- `one row per order`: mỗi dòng đại diện một đơn.
- `one row per shipment`: một đơn có thể có nhiều shipments.
- `one row per delivery attempt`: mỗi shipment có thể được giao nhiều lần.
- `one row per customer per week`: một dòng theo khách–tuần.
- `one row per region per week`: một dòng theo vùng–tuần.

Nếu muốn tính số **đơn hàng**, nguồn grain là delivery attempt mà chỉ `COUNT(*)` thì số bị phóng đại. Trước khi aggregate phải xác định **business key và dedup semantics**.

### 4.2. Dimensions

Dimensions có thể là time bucket, region code, platform, channel, shipping mode, merchant category. Mỗi dimension tăng khả năng phân chia dữ liệu thành nhóm nhỏ.

Ví dụ:

```text
region = 5 choices
week = 52 choices
channel = 4 choices
service_tier = 3 choices

Potential groups = 5 × 52 × 4 × 3 = 3,120
```

Số nhóm thực có thể ít hơn do không phải mọi tổ hợp đều có dữ liệu. Nhưng khi thêm `exact_time`, `postal_code`, `device_id` hoặc `customer_ref`, cardinality có thể tiến sát số records raw và mất lợi ích minimization.

### 4.3. Measures

| Measure | Công thức/ý nghĩa | Cảnh báo |
|---|---|---|
| `COUNT(*)` | Số dòng đủ điều kiện | Sai nếu một entity nhiều events |
| `COUNT(DISTINCT x)` | Số entity khác nhau theo key | Khác COUNT rows; có privacy ở key/state |
| `SUM(amount)` | Tổng giá trị | Outliers có thể tiết lộ cá nhân |
| `AVG(latency)` | Trung bình | Không tính bằng trung bình các avg nếu size khác |
| `MIN/MAX` | Cực trị | Có thể lộ giá trị độc nhất |
| `P50/P95` | Phân vị | Cần semantics cụ thể; nhóm nhỏ rủi ro |
| `rate` | Numerator/denominator | Denominator 0, filter sai và confidence |
| `histogram` | Phân phối theo bins | Bins hẹp có small cells |
| `approx_distinct` | Ước lượng cardinality | Sai số/mergeability/implementation |
| `median` | Trung vị | Không cộng các medians của partitions |

### 4.4. Additive, semi-additive và non-additive

- **Additive:** `delivered_count` của các nhóm **rời nhau** có thể cộng để được tổng (nếu không duplicate).
- **Semi-additive:** số dư cuối ngày có thể cộng qua accounts nhưng **không** cộng qua thời gian để được số dư.
- **Non-additive:** average, distinct count, tỷ lệ, percentile không cộng trực tiếp giữa các nhóm.

Ví dụ hai vùng:

| Vùng | Đơn | Đúng hạn | Tỷ lệ |
|---|---:|---:|---:|
| A | 10 | 9 | 90% |
| B | 100 | 50 | 50% |

Tỷ lệ tổng không phải `(90% + 50%)/2 = 70%` mà là `(9+50)/(10+100) ≈ 53,64%`. Cần lưu **numerator và denominator** hoặc trạng thái đủ để merge đúng.

### 4.5. Định nghĩa mẫu số và điều kiện loại trừ

Tỷ lệ giao đúng hạn có thể tính trên tất cả shipments, chỉ delivered shipments, hay cả cancelled? Không có một mẫu số mặc định. Cần business owner ký semantic contract và test các trường hợp: delayed, returned, cancelled, duplicated, missing promised_at.

### 4.6. Data classification ở cấp dimension

Một dimension `region_code` có thể khá thô; `house_no` hoặc `recipient_phone` gần như direct identifier. Nhưng một dimension tưởng bình thường như `merchant_category` có thể nhạy cảm khi kết hợp với khu vực nhỏ và tuần có một giao dịch.

**Classification của output phụ thuộc cả tổ hợp dimensions**, không chỉ nhãn từng field riêng.

## 5. Kiến trúc luồng dữ liệu tổng hợp

```mermaid
flowchart TD
    A[Operational source / classified records] --> B[Purpose and field allowlist]
    B --> C[Tenant/row/field authorization]
    C --> D[Quality, event-time and dedup processing]
    D --> E[Aggregation engine / bounded state]
    E --> F[Privacy release policy]
    F --> G[(Aggregate store)]
    G --> H[BI Dashboard/API]
    G --> I[Approved ML/AI features]
    D --> J[Lineage and correction map]
    J --> K[Recompute / deletion workflow]
    G --> K
    L[Schema, labels, retention, ACL] -.-> G
    M[Metadata-only audit] -.-> H
    M -.-> I
```

### 5.1. Ranh giới tin cậy

- **Source DB → analytics pipeline:** không tự trao quyền đọc raw toàn DB cho downstream service.
- **Data processing → aggregate store:** chỉ ghi output schema được duyệt, không giữ transient raw values lâu hơn cần thiết.
- **Aggregate store → API/dashboard:** áp recipient/tenant/purpose/dimension release policy.
- **Pipeline → AI/ML:** feature aggregation có mục đích và classifier khác BI report.
- **Aggregate → public/partner:** đánh giá small-cell/differencing và các dữ liệu nguồn bổ trợ.
- **Telemetry → observability:** không log full event, customer IDs hoặc raw grouping keys nhạy cảm.

### 5.2. Tách ba tài sản dữ liệu

1. **Raw operational data:** được tạo cho purpose nghiệp vụ gốc.
2. **Intermediate aggregation state:** có thể còn event IDs, subject keys, temporary buckets; thường **không an toàn để public**.
3. **Released aggregate:** projection đã áp release controls, có output classification và quyền người xem.

**Không chuyển nhãn PUBLIC** cho pipeline state chỉ vì report cuối được phê duyệt.

### 5.3. Default-deny fields trong output

Một output table chỉ nên có những cột được dùng:

```yaml
data_product_ref: weekly_shipping_kpi_v2
source_assets:
  - shipping.delivered_events
purpose_ref: P-DELIVERY-OPERATIONS
grain: region_group_by_business_week
allowed_dimensions:
  - week_start
  - region_group
allowed_measures:
  - delivered_count
  - on_time_count
  - eligible_denominator
excluded_fields:
  - recipient_phone
  - full_address
  - customer_email
  - raw_payload
  - shipment_ref
  - driver_note
classification_ref: INTERNAL_REVIEWED
owner_ref: logistics_analytics
retention_policy_ref: approved_weekly_kpi_schedule
release_policy_ref: shipping-kpi-release-v2
schema_version: 2
```

Đây là metadata **mô phỏng**, không phải policy engine có sẵn. `INTERNAL_REVIEWED` là nhãn ví dụ, không tự coi kết quả luôn đủ điều kiện công bố.

## 6. SQL GROUP BY đúng nghiệp vụ và giảm dữ liệu

### 6.1. Mô hình giả lập

Giả sử PostgreSQL có bảng:

```sql
-- Schema ví dụ cho bài học: không chứa dữ liệu cá nhân thật.
CREATE TABLE shipment_events (
    tenant_ref       text NOT NULL,
    shipment_ref     text NOT NULL,
    event_ref        text NOT NULL,
    event_type       text NOT NULL,
    event_time       timestamptz NOT NULL,
    promised_at      timestamptz,
    region_group     text,
    ingestion_time   timestamptz NOT NULL,
    event_version    bigint NOT NULL
);
```

Mỗi shipment có thể có nhiều events, bao gồm delivery attempts. Bảng này không có phone/address vì KPI không cần. Trong hệ thực phải có partition/index, auth, dedup constraints và retention phù hợp; schema trên chỉ để minh họa.

### 6.2. Dùng phép lọc tenant trước aggregate

Một report phục vụ tenant phải áp **tenant scope đã xác minh tại nguồn**, không dựa vào client-provided `tenant_ref` hoặc filter sau khi đã trộn các tenants.

```sql
-- :trusted_tenant_ref phải lấy từ context quyền đã xác minh.
SELECT
    date_trunc('week', event_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS business_week_local,
    region_group,
    COUNT(*) AS delivered_event_rows
FROM shipment_events
WHERE tenant_ref = :trusted_tenant_ref
  AND event_type = 'DELIVERED'
GROUP BY 1, 2;
```

**Giới hạn:** Query này đếm `DELIVERED` rows, **không tự đếm distinct shipments**. Nếu một shipment có duplicate delivery events, kết quả sai. Bắt buộc xử lý duplicate bằng business semantics trước khi công bố.

### 6.3. Dedup trước khi tính KPI

Ví dụ chọn event delivered mới nhất theo `shipment_ref` trong phạm vi tenant (chỉ là một lựa chọn business rule; không luôn đúng cho mọi event model):

```sql
WITH ranked AS (
    SELECT
        tenant_ref,
        shipment_ref,
        event_type,
        event_time,
        promised_at,
        region_group,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_ref, shipment_ref
            ORDER BY event_version DESC, ingestion_time DESC, event_ref DESC
        ) AS rn
    FROM shipment_events
    WHERE tenant_ref = :trusted_tenant_ref
      AND event_type = 'DELIVERED'
),
eligible AS (
    SELECT
        date_trunc('week', event_time AT TIME ZONE 'Asia/Ho_Chi_Minh')
            AS business_week_local,
        region_group,
        (event_time <= promised_at) AS on_time
    FROM ranked
    WHERE rn = 1
      AND promised_at IS NOT NULL
      AND region_group IS NOT NULL
)
SELECT
    business_week_local,
    region_group,
    COUNT(*) AS eligible_shipments,
    COUNT(*) FILTER (WHERE on_time) AS on_time_shipments
FROM eligible
GROUP BY business_week_local, region_group
ORDER BY business_week_local, region_group;
```

Các quyết định cần review: `event_version` có monotonic per shipment thật không, event correction được xử lý thế nào, cancellation/return có thuộc mẫu số không, khi có multiple deliveries thì chọn đâu và timezone kinh doanh là gì. Không tự coi SQL minh họa là KPI duy nhất đúng.

### 6.4. Tính tỷ lệ và tránh chia 0

```sql
SELECT
    week_start,
    region_group,
    on_time_count,
    delivered_count,
    on_time_count::numeric / NULLIF(delivered_count, 0)
        AS on_time_rate
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref;
```

`NULLIF` tránh chia cho zero; output null có thể là **không đủ dữ liệu**, không đồng nghĩa tỷ lệ 0%. Không trả NaN/Infinity không có semantics.

### 6.5. COUNT DISTINCT không luôn cộng được

`COUNT(DISTINCT customer_ref)` theo ngày cộng các ngày không cho distinct users cả tuần vì một user có thể xuất hiện nhiều ngày. Nếu muốn weekly unique, phải **dedup ở đúng thời gian và scope**, hoặc dùng cấu trúc ước lượng có semantics rõ và kiểm soát quyền với state chứa identifiers.

### 6.6. Không SELECT * vào analytics warehouse

`SELECT *` từ production sang staging có thể sao chép contact, addresses, free-text, credential refs và những trường sẽ xuất hiện trong schema tương lai. Dùng **field allowlist ngay tầng ingest**, kiểm soát schema drift; không cho một field mới tự được copy vào BI.

## 7. Thời gian, cửa sổ và timezone

### 7.1. Event time, processing time và ingestion time

- **Event time:** lúc nghiệp vụ thực sự diễn ra.
- **Ingestion time:** lúc pipeline nhận event.
- **Processing time:** lúc phép tổng hợp được thực thi.

Một sự kiện giao lúc 23:59 nhưng ingest sau 00:05 có thể thuộc **ngày nghiệp vụ trước đó**. Dùng ingestion time như event time sẽ lệch KPI nếu định nghĩa nghiệp vụ theo thời điểm giao.

### 7.2. Tumbling, sliding, session windows

| Loại cửa sổ | Ý nghĩa | Rủi ro |
|---|---|---|
| **Tumbling** | Các khoảng không chồng: tuần/ngày/5 phút | Trễ sự kiện cần correction |
| **Sliding/hopping** | Khoảng chồng lấn, mỗi bước phát một cửa sổ | Đếm trùng giữa windows, differencing risk |
| **Session** | Nhóm theo khoảng inactivity của subject/device | Cần identity key, có thể tạo profile cá nhân |
| **Calendar/fiscal period** | Tháng/quý/kỳ kế toán | DST/timezone/cutoff rules |
| **Lifetime aggregate** | Tổng tích lũy | Retention và inference qua thay đổi từng lần |

### 7.3. Timezone không phải thông số trang trí

Ví dụ `2026-11-30 00:10 Asia/Ho_Chi_Minh` khác ngày UTC. Khi bucket theo tuần cần công bố timezone/cutoff, dùng thời gian nguồn có offset hoặc UTC chuẩn hóa và chuyển sang business zone **khi grouping**.

Lưu ý `date_trunc('week', ts AT TIME ZONE zone)` ở PostgreSQL trả **timestamp local không timezone** để biểu diễn bucket. Để phục vụ API, định nghĩa rõ kiểu dữ liệu/zone, không tự hiển thị như UTC instant.

### 7.4. Watermark và late events

Trong streaming aggregation, watermark giúp quyết định mức trễ kỳ vọng. Khi event đến sau watermark, có thể:

- Chấp nhận và phát **correction/retraction**.
- Chuyển sang batch reconciliation.
- Đưa vào dead-letter/review với retention phù hợp.
- Từ chối theo policy đã được duyệt.

Không chọn “drop late events” chỉ để giảm tính toán nếu làm sai số liệu đáng kể; cũng không giữ raw events vô thời hạn.

### 7.5. Thay đổi KPI theo từng lần cập nhật có thể làm lộ record mới

Một dashboard công khai hiển thị tổng theo phút; một số tăng từ 0 lên 1 có thể tiết lộ hoạt động cá nhân vừa xảy ra. Cần đánh giá **release cadence, minimum group size, delays, aggregation granularity và inference qua differencing**.

## 8. Batch aggregation và materialization

### 8.1. Batch flow

```mermaid
flowchart LR
    A[(Operational source)] --> B[Approved field projection]
    B --> C[Scoped staging + dedup]
    C --> D[Batch GROUP BY]
    D --> E[Output privacy checks]
    E --> F[(Materialized aggregate)]
    F --> G[Authorized dashboards]
    H[Lineage + schedule] -.-> D
    I[Cleanup / retention] -.-> C
    J[Review + monitoring] -.-> F
```

Batch phù hợp khi không cần near-real-time. Có thể giảm độ chính xác thời gian ở output (tuần thay vì từng phút) và tránh streaming raw payload sang nhiều consumers.

### 8.2. Materialized view không tự là data minimization

Materialized views có thể chứa count/sum thô hoặc giữ direct identifiers trong grouping keys. Nếu tạo `GROUP BY user_id`, view vẫn là **per-user profile**, không phải aggregate an toàn để share rộng.

### 8.3. Refresh và consistency

Một batch job có thể refresh toàn bộ, incremental partition hoặc recompute windows bị điều chỉnh. Cần:

- Atomic publish của output version.
- Idempotent job/window keys.
- Source watermark và completeness metadata.
- Late/corrected events strategy.
- Output validation trước khi replace production dashboard.
- Cleanup của temporary tables.
- Không log raw failed rows.

### 8.4. Staging có lifecycle riêng

Dù output chỉ có 3 cột, batch staging có thể chứa raw event IDs và time/details. Staging phải có owner, access, encryption, TTL và cleanup khi job lỗi, không tự giữ “để debug”.

### 8.5. Incomplete data và zero

Nếu dữ liệu source chưa đủ vì pipeline outage, không công bố count=0 như thể không có giao hàng. Dùng `data_freshness`, `coverage_status` và `as_of` metadata an toàn; phân biệt **zero thật, missing, suppressed và partial**.

## 9. Stream aggregation và stateful processing

### 9.1. Stream processor giữ state

Một pipeline Kafka/Flink/Streams hoặc engine tương tự có thể giữ:

- Dedup keys/event IDs.
- Window accumulators.
- Counts/sums/histograms.
- Timers/watermarks.
- Change logs, state store snapshots và checkpoint backups.
- Retry/DLQ payloads.

Ngay cả khi Kafka output chỉ có count, **state store và changelog có thể chứa identifiers**; cần classification và retention tương ứng.

### 9.2. Incremental aggregation

Với các cửa sổ rời nhau có thể cập nhật:

```text
aggregate_key = (tenant, business_week, region_group)
state = {delivered_count, on_time_count, source_watermark}
on accepted event:
  if event is newly eligible:
    delivered_count += 1
    if on_time: on_time_count += 1
on corrected/retracted event:
  subtract or recompute prior contribution
```

Đây là **pseudocode**. Thực tế cần dedup, exactly-once/at-least-once semantics của engine, event versioning và handling out-of-order. Không dựa vào “consumer chạy một lần” khi message broker có retry.

### 9.3. Retracts và corrections

Nếu một shipment trước được tính on-time rồi phát hiện timestamp sai, phải sửa numerator/denominator tương ứng, không luôn cộng thêm. Có thể giữ source contribution ledger có quyền và thời hạn **đủ cho correction**, nhưng không giữ raw contact thừa.

### 9.4. Event-time windows chồng lấn

Một shipment có thể thuộc nhiều sliding windows; cộng kết quả windows sẽ double count. Ngoài correctness, các windows chồng lấn làm tăng rủi ro **differencing** khi đối tượng hỏi nhiều câu chồng nhau.

### 9.5. Checkpoint/backups của stream state

State store backups, changelogs và DLQ cũng là bản sao. Nếu state giữ `customer_ref` để dedup, không có nghĩa có thể hạ nhãn theo output final. Cần kiểm soát IAM, TTL và deletion/restore reconciliation.

### 9.6. Tốc độ cập nhật vs riêng tư

Không phải mọi KPI cần cập nhật sau mỗi event. Nếu chỉ cần weekly report, cập nhật realtime có thể làm tăng khả năng suy ra cá nhân qua successive releases. Độ trễ công bố có thể là **một biện pháp giảm rủi ro**, nhưng không tự chứng minh vô danh.

## 10. Data quality: đúng phép tính trước khi release

### 10.1. Lỗi phổ biến

- Duplicate ingestion.
- Event missing hoặc delay.
- Wrong timezone.
- Null promised_at/region.
- Region reclassification.
- Refund/cancellation/return.
- Changed business status after reporting.
- Join fan-out nhân nhiều record.
- Distinct count ở grain sai.
- Currency units/tax semantics sai.
- Outliers/negative amounts.
- Overlapping filter scopes.
- Schema drift và field mới.

Một KPI bị tính sai có thể dẫn tới quyết định kinh doanh sai; và một pipeline khắc phục bằng cách **lưu full raw PII vô hạn** lại tạo rủi ro privacy khác. Cần cân bằng accuracy và minimization.

### 10.2. Join fan-out

Một `Order` nối với 3 order items và 2 delivery attempts có thể tạo 6 dòng. Nếu SUM order amount sau JOIN sẽ **nhân sáu doanh thu**. Nên chuẩn hóa grain hoặc pre-aggregate từng bảng về cùng business key trước khi join.

### 10.3. Null semantics

`COUNT(*)` đếm tất cả dòng, `COUNT(column)` bỏ null. `AVG` bỏ null trong đa số SQL engines. Nếu null có nghĩa “không biết” chứ không phải “0”, không tự dùng `COALESCE(...,0)` để đẹp dashboard.

### 10.4. Data freshness và backfill

Một dashboard có thể hiển thị dữ liệu incomplete khi batch trễ; báo cáo cần `data_as_of`, `completeness` và semantic version. Nếu backfill, recompute aggregate có thể làm số lịch sử thay đổi. Cần audit version và tránh giữ tất cả old outputs vô thời hạn.

### 10.5. Con số đúng không đồng nghĩa được phép tiết lộ

Một `COUNT=1` chính xác về nghiệp vụ nhưng vẫn có thể gây leak khi public. Do đó cần **hai cổng kiểm tra riêng**: data-quality validation và privacy/security release validation.

## 11. Đặc tính additive và phép kết hợp an toàn

### 11.1. Sums và counts có thể cộng trong điều kiện nào?

Nếu mỗi record được gán **đúng một** nhóm con rời nhau, `count_total = Σ count_group`. Nhưng khi grouping theo tags/multiple categories, một record có thể thuộc nhiều nhóm, tổng nhóm lớn hơn unique total.

### 11.2. Ratio-of-sums vs average-of-ratios

Tỷ lệ đúng hạn toàn nền tảng phải được tính từ tổng numerator/denominator phù hợp, không tự trung bình các tỷ lệ theo vùng.

```text
Region A: 9/10  = 90%
Region B: 50/100 = 50%

True combined: 59/110 ≈ 53.64%
Unweighted avg: (90% + 50%)/2 = 70%  ← sai nếu muốn rate toàn đơn
```

### 11.3. Distinct counts không hoàn toàn cộng được

Nếu một người mua ở cả tuần A/B hoặc hai kênh, cộng `COUNT(DISTINCT user_ref)` mỗi nhóm sẽ tính người đó hai lần. Có thể cần set operations/mergeable sketches; mỗi hướng có memory, error và privacy tradeoffs.

### 11.4. Percentiles không nên merge bằng trung bình percentiles

P95 của vùng A và B không cho P95 tổng bằng trung bình hai giá trị P95. Phải tính từ phân phối gốc hoặc dùng sketch/algorithm được review với error guarantees.

### 11.5. Không giữ mọi raw value chỉ vì percentile

Nếu dashboard chỉ cần approximate latency distribution, cân nhắc **mergeable histograms/sketches** với error/documentation thay vì lưu tất cả request-level latencies + PII. Nhưng sketch state vẫn có thể chịu inference attacks trong một số bối cảnh, cần classification và access controls.

### 11.6. Extreme values có thể tiết lộ

`MIN`, `MAX`, top-1 hoặc `SUM` trên nhóm nhỏ có thể phơi bày giá trị của một người. Một privacy release policy có thể hạn phép tính/nhóm ngay cả khi business accuracy tốt.

## 12. Từ aggregation đến analytics data product

### 12.1. Mỗi aggregate cần contract

Một data product nên định nghĩa:

- Name, owner, approved purpose và recipients.
- Source assets và data categories.
- Source query/filter/tenant boundary.
- Grain và keys.
- Dimensions allowlist.
- Measures và công thức, numerator/denominator.
- Timezone/window và late-event semantics.
- Exclusion/dedup/null rules.
- Output classification và release policy.
- Access grants và API/query restrictions.
- Retention, refresh/backfill, correction/deletion.
- Lineage, quality checks và version.
- Evidence/residual privacy risk.

### 12.2. Ví dụ contract

```yaml
product_ref: logistics_weekly_on_time_v2
owner_ref: logistics_data_owner
purpose_ref: P-DELIVERY-PERFORMANCE
source_asset_refs:
  - shipment_events_minimized
grain: tenant_region_week
trusted_scope:
  tenant_ref_source: authenticated_context
dimensions:
  - region_group
  - week_start_local
measures:
  - eligible_shipments
  - on_time_shipments
  - on_time_rate
formula:
  rate: on_time_shipments / eligible_shipments
  zero_denominator: null
event_time:
  timezone: Asia/Ho_Chi_Minh
  week_start: monday
dedup:
  source_key: shipment_ref
  version_rule: approved_delivery_finalization_version
missing_data:
  unknown_region: exclude_with_quality_counter
output_classification: REQUIRES_PRIVACY_REVIEW
release_policy_ref: logistics-aggregate-release-v2
retention_policy_ref: approved-weekly-metrics-retention
source_correction:
  strategy: recompute_affected_window
tests:
  - business_kpi_accuracy
  - tenant_isolation
  - small_cell_release
  - overlapping_query_difference
  - source_deletion_reconciliation
status: illustrative_only
```

Đây là **contract học tập** và các field là giả lập. `REQUIRES_PRIVACY_REVIEW` có nghĩa **chưa được public**, không phải một loại nhãn được chuẩn hóa toàn cầu.

### 12.3. KPI owner và data product owner

Người nghiệp vụ quyết định **định nghĩa và mục đích**; data engineering quyết định implementation; security/privacy review **scope, release và retention**; SRE/analytics platform chịu trách nhiệm vận hành. Không tự coi modeler/người viết dashboard có quyền tái sử dụng nguồn theo mục đích khác.

### 12.4. Output có lineage nhưng không chứa raw identity

Lineage có thể lưu `source_asset_ref`, schema version, range/watermark và job IDs. Không đưa danh sách toàn bộ customer emails vào materialized table để “giải thích” aggregate. Nếu cần đối soát từng record, đặt mapping ở **restricted operational state** với retention và audit riêng.

## 13. Vì sao aggregated data vẫn có thể lộ thông tin?

Một kết quả tổng hợp có thể làm giảm direct identifiers nhưng không loại hết khả năng xác định người hoặc suy ra thuộc tính. Đánh giá rủi ro cần xét **bối cảnh, khả năng quan sát, thông tin bên ngoài, độ độc đáo của nhóm và chuỗi truy vấn theo thời gian**.

### 13.1. Singling out từ nhóm quá nhỏ

Ví dụ một dashboard công bố:

| Tuần | Khu vực | Số khách mua dịch vụ nhạy cảm |
|---|---|---:|
| 2026-W48 | Khu nhỏ A | 1 |

Nếu mọi người trong khu biết chỉ có một người vừa sử dụng dịch vụ, count=1 có thể tiết lộ một thông tin về họ. Không cần tên/email trong output vẫn có thể **lộ thuộc tính**.

### 13.2. Linkability qua nhiều dimensions

Một nhóm có thể không quá nhỏ theo từng chiều riêng lẻ, nhưng tổ hợp `age_band + region + rare_product + week + device_type` có thể xác định gần như một người.

Rủi ro tăng khi người nhận có dữ liệu bổ trợ: thông tin công khai, lịch vận chuyển, đăng bài mạng xã hội, lịch sự kiện, dữ liệu công ty đối tác hoặc báo cáo cũ.

### 13.3. Membership inference

Nếu một tổng hợp thay đổi sau khi biết người X tham gia hệ thống, đối tượng quan sát có thể suy ra họ có trong dataset hay không. Với dịch vụ nhạy cảm, việc xác nhận **membership** đã là lộ thông tin, dù không biết giá trị giao dịch.

### 13.4. Attribute inference

Người quan sát biết mọi người trừ X trong nhóm và tổng số liệu. Từ tổng có thể suy ra giá trị của X. Đây là **differencing by auxiliary knowledge**, không được giải quyết bằng việc chỉ xóa email khỏi output.

### 13.5. Group privacy

Ngay cả khi không xác định một cá nhân, aggregate có thể mô tả nhóm nhỏ hoặc cộng đồng nhạy cảm, ảnh hưởng tới quyết định về họ. Đánh giá tác động phải xét **người tham gia, nhóm và purpose sử dụng**.

### 13.6. Tái nhận diện là rủi ro có điều kiện

Không có tiêu chí đơn giản kiểu “count từ 10 trở lên luôn anonymous” cho mọi dataset và mọi release. Ngưỡng phụ thuộc domain, cardinality, giá trị, tần suất, người nhận, data auxiliary và controls. Chỉ gắn nhãn “anonymized” sau review phù hợp, không từ câu lệnh `GROUP BY`.

## 14. Small cells, suppression và complementary suppression

### 14.1. Primary suppression

Một policy có thể không hiển thị ô có size nhỏ hơn một threshold đã review, ví dụ `eligible_shipments < k`. Nhưng:

- `k` là **tham số policy minh họa**, không phải ngưỡng pháp lý/phổ quát.
- Cần biết **đơn vị** đếm: rows, shipments hay distinct subjects.
- Count đủ lớn vẫn có thể lộ thuộc tính nếu tất cả cùng giá trị hiếm.
- Một ô bị ẩn có thể được suy ra qua tổng và các ô khác.

### 14.2. Complementary suppression

Ví dụ bảng có:

| Khu | Số đơn |
|---|---:|
| A | 60 |
| B | 39 |
| C | *đã ẩn* |
| **Tổng** | **100** |

Dù C không hiển thị, người xem tính được `100−60−39=1`. **Ẩn ô C nhưng giữ tổng và các ô khác là chưa đủ**.

Complementary suppression có thể ẩn thêm một số ô/tổng để không suy ra nhóm bị ẩn, nhưng lựa chọn đúng cần tính toán trên **toàn bộ tập các bảng và truy vấn được công bố**, không chỉ từng bảng.

### 14.3. Suppression có thể bị đảo ngược qua filters

Nếu dashboard cho lọc `all regions` và `all regions except A`, hiệu hai kết quả có thể trả đúng số liệu A, kể cả khi A bị ẩn trên một view. Phải kiểm soát **query set** và sự liên kết giữa các views/reports.

### 14.4. Coarsening và generalization

Có thể:

- Mã bưu chính chi tiết → khu vực lớn.
- Giờ/phút → tuần/tháng.
- Tuổi chính xác → nhóm tuổi rộng.
- Product code hiếm → category lớn.
- Count theo thiết bị → count theo channel.
- Top-N categories hiếm → nhóm `OTHER` sau review.

Coarsening giúp giảm độ chi tiết, nhưng kết quả vẫn cần kiểm tra **small cells sau mỗi filter** và khả năng kết hợp với số liệu khác.

### 14.5. Không biến suppressed thành zero

Một dashboard hiển thị 0 cho ô suppressed khiến người đọc hiểu không có giao dịch, vừa sai nghiệp vụ vừa có thể gây inference. Cần trạng thái riêng như `SUPPRESSED` hoặc `NOT_RELEASED` và tránh để tooltip/CSV export chứa giá trị thật.

### 14.6. Không để count size bí mật đi qua metadata

Ngay cả khi ô số được ẩn, API response có thể chứa `rowCount=1`, tooltip, sort order, pagination total, query execution stats hoặc error message tiết lộ nhóm. Review **toàn response contract**, không chỉ giá trị hiển thị.

### 14.7. Dữ liệu nhiễu và rounding

Rounding counts theo bội số hoặc thêm random noise đơn giản có thể giảm độ chính xác, nhưng **không mặc định cung cấp privacy guarantee**: nhiều repeated observations, chênh lệch nhóm hoặc side information có thể phá biện pháp. Cần mục tiêu bảo vệ, threat model và xác minh.

## 15. Differencing attack và query composition

### 15.1. Chênh lệch một thành viên

Một dashboard cho:

```text
Total revenue of region X: 8,000 units
Total revenue of region X excluding customer C: 7,500 units
Difference: 500 units contributed by C
```

Nếu người quan sát điều khiển các filters đến mức “thêm/bớt một người”, họ có thể suy ra giá trị của C. Mỗi query riêng nhìn như aggregate hợp lệ, nhưng **kết hợp** mới tạo leak.

### 15.2. Differencing qua các kỳ công bố

Một total được publish mỗi phút với chỉ một giao dịch mới có thể cho suy ra chi phí giao dịch đó. Tính bảo mật không chỉ nằm ở số người trong tổng tại một thời điểm mà ở **mức thay đổi** giữa các phiên bản.

### 15.3. Differencing bằng filters chồng lấn

```text
Query 1: count(region in {A, B})
Query 2: count(region = A)
Difference gives count(region = B)
```

Nếu B bị suppressed, nhưng Query 1 và 2 được cung cấp, suppression không hiệu quả. Query engine phải biết **query universe và release policy**, không chỉ so size của mỗi response.

### 15.4. Tracker/auxiliary dataset

Một attacker có thể dùng nhóm “hầu hết population trừ vài người biết trước” để suy ra cá nhân. Nếu dashboard cho arbitrary SQL, free-text filters hoặc user-defined segments, số tập con có thể quá lớn để review thủ công. Cân nhắc **fixed approved reports**, restricted filter combinations, output review hoặc cơ chế thống kê có privacy accounting.

### 15.5. Rate limiting không phải privacy guarantee

Rate limit làm chậm một actor nhưng không chặn việc dùng nhiều accounts, share dashboard screenshots hoặc đối chiếu các reports đã công bố. Nó là **defense in depth** cùng với query restrictions, aggregation/coarsening và privacy review.

### 15.6. Cache kết quả cũng có thể làm lộ

Nếu cached aggregate theo key quá chi tiết như `customer_email=...`, cache keys/logs có thể chứa identifiers. Kết quả cache phải được **phân quyền theo recipient/scope/policy version**, tránh một tenant nhận result của tenant khác.

### 15.7. Chặn one-record groups không xử lý mọi leak

Nhóm size 20 có thể tiết lộ nếu chỉ một người có outlier rất lớn hoặc mọi người còn lại có known values. Cần đánh giá **sensitivity của measure, ngoài count**, ví dụ SUM/AVG/MAX và distribution.

## 16. k-anonymity và những giới hạn quan trọng

### 16.1. Ý tưởng của k-anonymity

Một bản dữ liệu microdata được gọi là `k`-anonymous đối với một tập quasi-identifiers nếu mỗi tổ hợp giá trị quasi-identifiers xuất hiện ít nhất `k` lần. Đây là một mô hình bảo vệ nhất định, không đồng nghĩa mọi thông tin thuộc tính đều an toàn.

Đối với **aggregate tables**, việc chỉ yêu cầu `COUNT >= k` ở mỗi cell **không tự chứng minh bảng thỏa k-anonymity** theo định nghĩa dành cho microdata. Hai khái niệm có liên hệ thực dụng nhưng cần dùng đúng.

### 16.2. Homogeneity attack

Nếu một nhóm 10 người đều có cùng thuộc tính nhạy cảm, dù không biết ai là ai, người quan sát biết ai trong nhóm cũng có thể suy ra thuộc tính đó. Ngưỡng nhóm không bảo vệ khỏi **attribute homogeneity**.

### 16.3. Background knowledge attack

Nếu attacker biết người X thuộc nhóm và biết phần lớn giá trị của những người còn lại, vẫn có thể suy ra X. Bảo vệ phải xét **auxiliary information**, không chỉ số đếm.

### 16.4. l-diversity, t-closeness và phạm vi áp dụng

Các mô hình như l-diversity và t-closeness được đề xuất cho những bài toán microdata disclosure nhằm xử lý hạn chế của k-anonymity, nhưng cũng có giả định và giới hạn. Không áp tên của chúng như một “tem an toàn” cho dashboard mà không kiểm tra dataset, threat model và phương thức release.

### 16.5. Khi nào dùng threshold/coarsening hợp lý?

Threshold/coarsening hữu ích như **biện pháp thực dụng** khi báo cáo có các nhóm cố định, đối tượng nhận bị giới hạn và queries không tùy ý. Với truy vấn ad hoc, nhiều releases và adversarial inference, cần đánh giá thêm **privacy accounting, query restrictions hoặc cơ chế bảo vệ mạnh hơn**.

## 17. Differential privacy: trực giác và cơ sở

### 17.1. Vấn đề muốn giải quyết

Một thống kê công bố có thể thay đổi nếu dữ liệu của một người được thêm vào hoặc bỏ ra. **Differential privacy (DP)** tạo một bảo đảm định lượng rằng kết quả ngẫu nhiên hóa không thay đổi quá nhiều theo sự hiện diện/đóng góp của một đơn vị, dưới **định nghĩa dữ liệu kề nhau (neighboring datasets)** và các giả định của cơ chế.

Một cơ chế `M` được gọi là \((\varepsilon,\delta)\)-DP khi với mọi hai dataset kề nhau `D`, `D'` và mọi tập kết quả `S`:

\[
\Pr[M(D)\in S] \le e^\varepsilon \Pr[M(D')\in S] + \delta.
\]

Đây là **định nghĩa toán học khái quát**. Việc triển khai đúng cần xác định đơn vị bảo vệ (user, household, shipment…), adjacency, phạm vi clipping và cơ chế noise; không chỉ đưa hai con số vào YAML.

### 17.2. ε (epsilon) và δ (delta)

- `ε` mô tả mức ràng buộc thay đổi phân phối output giữa datasets kề nhau; nói chung giá trị nhỏ hơn đem tới giới hạn riêng tư chặt hơn trong cùng setup.
- `δ` cho phép một mức sai lệch cộng thêm trong bảo đảm xấp xỉ, cần được chọn và giải thích theo chính sách.
- Không có một `ε` “chuẩn an toàn tuyệt đối” cho mọi tổ chức, data domain và release.
- Bảo đảm DP không thay **authorization, purpose limitation, security of raw data, governance hoặc retention**.

### 17.3. Privacy unit mới là trọng tâm

Nếu một khách tạo 200 shipments, bảo vệ ở **event-level** (thêm/bớt một event) có thể yếu hơn nhiều so với **user-level** (thêm/bớt toàn bộ contributions của một khách). Khi use case cần bảo vệ cá nhân, phải đánh giá **user-level adjacency và contribution bounds**.

Một system dùng `COUNT(*)` trên events rồi add noise theo sensitivity=1 có thể **không** đạt user-level DP nếu một user đóng góp nhiều events.

### 17.4. Sensitivity và contribution clipping

Với count mỗi user đóng góp tối đa một đơn vị vào một bucket, độ nhạy theo user có thể là 1. Nhưng nếu một user có thể đóng góp tối đa `c` events và không clip, sensitivity có thể cao hơn.

Để bảo vệ theo user, pipeline có thể:

1. Liên kết events về cùng user trong **restricted state**.
2. Bound số contributions mỗi user theo time/bucket.
3. Clip numerical values vào range được duyệt.
4. Áp cơ chế DP với sensitivity phù hợp.
5. Không export identity mapping ra released output.

Việc giữ user-level mapping cho clipping là một **asset dữ liệu nhạy cảm**, cần IAM/retention/deletion và không được công bố.

### 17.5. Laplace mechanism: ví dụ khái niệm

Với `COUNT` sensitivity \(\Delta f = 1\) và tham số `ε`, Laplace mechanism có thể xuất:

\[
\tilde{f}(D) = f(D) + \operatorname{Laplace}(0, \Delta f / \varepsilon).
\]

Ví dụ đây là **công thức**, không phải bảo đảm đạt được chỉ bằng gọi hàm random thông thường. Cần CSPRNG/DP library có thẩm định, đúng adjacency, sensitivity, concurrency, repeat releases và implementation review.

### 17.6. Clipping và bias

Clipping số tiền mỗi user vào một trần giúp bound sensitivity nhưng **làm thay đổi thống kê mục tiêu** nếu có outliers. Cần định nghĩa KPI sau clipping, utility impact và kiểm tra bias/disparate impact theo bối cảnh; không giấu đó là doanh thu thật tuyệt đối.

### 17.7. Output noise có thể âm

Noisy count đôi khi âm hoặc không nguyên. Có thể apply post-processing như clamp về 0, làm tròn hoặc ghép với other outputs; post-processing thuần của cùng DP release **không làm yếu bảo đảm DP**, nhưng có thể gây bias/consistency issues. Phải công bố semantics và không dùng output noisy như raw ground truth cho quyết định cần chính xác tuyệt đối.

## 18. Differential privacy: composition, budgets và giới hạn

### 18.1. Nhiều câu truy vấn làm tiêu hao privacy budget

Nếu chạy nhiều cơ chế DP trên cùng population và công bố tất cả, tổn thất riêng tư có thể **tích lũy**. Một giới hạn composition cơ bản: `k` cơ chế \((\varepsilon_i,\delta_i)\)-DP theo cùng adjacency có thể có bound \((\sum \varepsilon_i,\sum \delta_i)\)-DP trong cách tính cơ bản; có các accountant/tight bounds nâng cao với điều kiện riêng.

Không reset ngân sách tùy ý bằng cách đổi endpoint, dashboard hoặc service khi vẫn truy vấn cùng tập dữ liệu/người.

### 18.2. Repeated noisy queries không vô hại

Nếu một query nhận independent noise mỗi lần, nhiều lần hỏi và lấy trung bình có thể giảm noise và tiết lộ giá trị thật hơn. Cần **privacy accounting/caching/release strategy** cho những thống kê được hỏi lặp lại. Cache deterministic noisy response có semantics riêng; không tự coi cache là đủ nếu người hỏi có thể thay dimensions/window để nhận các query khác.

### 18.3. DP budget registry minh họa

```yaml
release_policy_ref: reviewed-private-weekly-stats-v1
status: illustrative_only
protected_unit: verified_subject_ref
adjacency: add_or_remove_one_subject
approved_population_ref: eligible_shipping_subjects
contribution_bound_per_period: 3
bounded_measure:
  type: count
  lower: 0
  upper: 3
mechanism_ref: vetted_dp_aggregate_library
privacy_budget:
  epsilon_total: requires_contextual_approval
  delta_total: requires_contextual_approval
  accountant_ref: protected_release_ledger
repeat_release:
  cache_semantics: reviewed
  ad_hoc_queries: restricted
recipient:
  role_ref: approved_analytics_consumer
output_classification: REVIEW_BEFORE_PUBLIC_RELEASE
audit:
  log_query_template_and_budget_usage: true
  log_raw_subject_ids: false
```

Không chọn số `ε`/`δ` ngẫu nhiên rồi gọi production-ready. Các field `requires_contextual_approval` có nghĩa **chưa được triển khai/công bố**.

### 18.4. Privacy loss accounting qua nhiều products

Nếu một data subject xuất hiện trong Shipping KPI, Marketing KPI và AI feature summaries, mỗi nơi dùng DP riêng, tổn thất có thể cộng ở mức phù hợp theo sự chồng lấn population/adjacency. Governance cần xem **cross-product composition**, không chỉ từng endpoint.

### 18.5. DP không tự xử lý correlated/temporal inference ngoài thiết kế

Một cơ chế DP có bảo đảm toán học theo adjacency và phạm vi đã định. Nhưng hiệu quả với việc bảo vệ một cá nhân trước nhiều releases, dữ liệu ngoài và repeated periods vẫn phụ thuộc **accounting, privacy unit, contribution bounds và threat model**. Không quảng bá “DP = impossible to re-identify” hay “DP output luôn được phép public”.

### 18.6. Khi nào chưa cần DP?

Một dashboard nội bộ có quyền hạn chặt, nhóm cố định lớn, dimensions hạn chế và rủi ro thấp có thể chọn suppression/coarsening/access controls theo review. DP có chi phí utility/complexity và có thể không cần thiết cho mọi use case. Quyết định phải dựa risk, recipients, query flexibility và evidence, không theo trào lưu.

### 18.7. Secure aggregation khác DP

Trong federated analytics, **secure aggregation** có thể giúp server chỉ thu được tổng mà không thấy đóng góp từng client theo threat model và protocol. Tuy nhiên tổng vẫn có thể bị suy ngược nếu nhóm ít người/queries lặp. DP có thể bảo vệ output statistical disclosure, còn secure aggregation bảo vệ **quá trình tính toán/visibility của inputs**; hai kỹ thuật có thể kết hợp nhưng không thay thế lẫn nhau.

## 19. Bảng lựa chọn biện pháp giảm rủi ro theo output

| Biện pháp | Tác dụng chính | Giới hạn |
|---|---|---|
| **Purpose/field minimization** | Ít raw data đi vào pipeline | Không đảm bảo output không suy ngược |
| **Tenant/row-level authorization** | Ngăn trộn data ngoài quyền | Người xem trong quyền vẫn có inference risk |
| **Coarsen dimensions** | Giảm độ chi tiết | Rare group có thể còn |
| **Suppress small cells** | Không công bố cells nhỏ | Differencing với total/filters |
| **Complementary suppression** | Chặn một số phép trừ | Khó quản lý nhiều releases/ad hoc |
| **Fixed query templates** | Giảm không gian queries | Có thể không đủ nhu cầu phân tích |
| **Query/result rate limits** | Giảm abuse và volume | Không phải bảo đảm suy luận |
| **Output delay/batching** | Giảm timing inference | Dữ liệu phụ trợ/overlap vẫn còn |
| **Rounding/coarse bins** | Giảm độ chính xác | Có thể đảo bằng nhiều observations |
| **DP with proper accounting** | Bảo đảm định lượng theo adjacency | Noise, utility loss, implementation complexity |
| **Secure aggregation protocol** | Hạn input visibility trong quá trình tính | Không bảo vệ tự động output inference |
| **Per-recipient access review** | Chỉ người được phép nhận | Không làm output tự an toàn nếu share |
| **Provenance/quality validation** | KPI đúng và có thể giải thích | Không thay privacy release controls |
| **Retention/deletion propagation** | Hạn copy exposure | Không thu hồi exports đã tải nếu thiếu recipient cooperation |

### 19.1. Defense in depth thay vì một công tắc

Một release có thể dùng **cố định dimensions, gộp khu vực, suppress small cells, review tổng/chồng lấn và giới hạn người nhận**. Nhưng phải kiểm thử **tổ hợp** chứ không kiểm tra từng biện pháp riêng.

### 19.2. Biện pháp nên theo lớp dữ liệu

- Raw source: IAM/tenant/field, minimization.
- Intermediate state: IAM/encryption/TTL, controlled subject mapping.
- Aggregation engine: data contract, contribution validation.
- Release gateway: group size, query composition, DP khi chọn.
- API/dashboard: recipient-specific views, pagination/export safeguards.
- Archive/backup: retention và restore reconciliation.

### 19.3. Đừng đánh đồng “risk reduced” với “risk eliminated”

Nhiều cơ chế giảm khả năng và mức độ tác động, không chứng minh anonymization trong mọi bối cảnh. Báo cáo phải có **assumptions, limitations, recipient scope và residual risk**.

## 20. Data isolation: aggregation trong ứng dụng multi-tenant

### 20.1. Một tenant không được hưởng lợi từ dữ liệu ngoài quyền

Nếu KPI cho tenant A, câu query phải lọc data A **trước aggregate**. Query có `GROUP BY tenant_ref` nhưng sau đó chỉ trả row A có thể vẫn để lộ metadata của tenant B qua execution diagnostics, intermediate stores, query costs hoặc cache bugs; nên enforce scope từ source.

### 20.2. Row-level security và service identities

PostgreSQL RLS hoặc ABAC tại data access layer có thể hỗ trợ tenant isolation, nhưng cần đánh giá:

- Database role thực dùng có bypass RLS hay không.
- SECURITY DEFINER functions/views và privileges.
- Connection pooling có giữ stale tenant context không.
- Batch jobs có quyền đọc nhiều tenants; job đó có purpose và output separation?
- Native SQL/warehouse external tables có bỏ qua app filters?
- Export jobs có dùng service account rộng hơn dashboard?

Không dựa duy nhất vào client query parameter `tenant=A`.

### 20.3. PostgreSQL guarded aggregate

```sql
-- :trusted_tenant_ref được xác minh từ principal/session,
-- không lấy từ body/query param chưa xác thực.
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible,
    SUM(on_time_shipments) AS on_time
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref
GROUP BY week_start, region_group;
```

Với một public aggregate across tenants, cần **mục đích và release policy riêng**, không tự dùng tổng công ty với một developer role chỉ có quyền tenant A.

### 20.4. Cross-tenant benchmark

Một dashboard benchmark hiển thị median performance của nhiều tenants có thể tiết lộ dữ liệu của tenant khác nếu ít tenants hoặc biết các kết quả riêng. Phải review **unit bảo vệ là tenant hay user**, group counts, release conditions, consent/contract/cross-purpose sharing trong bối cảnh. Không tự cho rằng chỉ có median nên share được.

### 20.5. Cache và materialized views phải scope đúng

Cache key cần gồm `product/version/tenant/recipient/release_policy` hoặc một thiết kế tương đương để không trả result của người khác. Một `region_group` trùng tên giữa tenants không có nghĩa kết quả được dùng chung.

### 20.6. Error responses và metadata cũng có thể leak

Một query bị deny có thể trả `group size 1 is below threshold`, vô tình tiết lộ count. Chọn **safe policy error code** mà không cung cấp raw count nếu người nhận không được biết. Không đưa hidden cell values vào client rồi ẩn bằng CSS.

## 21. Analytics API: filter allowlist và query budget

### 21.1. Không nhận arbitrary SQL từ dashboard client

Một API như `POST /analytics/query` với free-form SQL có thể cho người dùng kết hợp filters tùy ý đến mức mỗi group chỉ một người hoặc query toàn nguồn. Với consumer thông thường, ưu tiên **approved query templates** và filter dimensions allowlist.

### 21.2. Request/response mẫu

```json
{
  "metric_ref": "delivery_on_time_rate_v2",
  "period": "WEEK",
  "region_group": "ALL_APPROVED",
  "date_from": "2026-11-02",
  "date_to": "2026-11-30"
}
```

Response:

```json
{
  "metric_ref": "delivery_on_time_rate_v2",
  "data_version": 2,
  "timezone": "Asia/Ho_Chi_Minh",
  "data_as_of": "2026-11-30T08:00:00Z",
  "status": "AVAILABLE",
  "rows": [
    {
      "week_start": "2026-11-23",
      "region_group": "REGION_LARGE_A",
      "eligible_shipments": 110,
      "on_time_shipments": 59,
      "on_time_rate": 0.53636
    }
  ]
}
```

Số liệu **giả lập**. Response thực phải áp release policy; không coi `110` là đủ điều kiện công bố cho mọi mục đích mà không đánh giá group unit, overlaps và context.

### 21.3. Query decision pipeline

```mermaid
flowchart TD
    A[Authenticated analytics request] --> B[Resolve actor/tenant/purpose]
    B --> C[Metric + filter allowlist]
    C --> D[Query budget/abuse checks]
    D --> E[Authorized aggregate computation/cache]
    E --> F[Small-cell + overlap/DP release policy]
    F --> G{May disclose?}
    G -->|No| H[Suppressed/denied safe response]
    G -->|Yes| I[Authorized projection + metadata]
    H --> J[Metadata-only audit]
    I --> J
```

### 21.4. Dynamic filters cần review như API quyền

Thêm `street`, `exact_age`, `device_id` hoặc `customer_ref` vào API filters là **thay đổi mức độ chi tiết và khả năng suy luận**, không chỉ tính năng frontend. Cần business/security/privacy review, tests và versioned contracts trước rollout.

### 21.5. Pagination, sort và total count

Một API có thể che count trong row nhưng vẫn trả `totalRows=1`, sắp xếp theo hidden metric hoặc cho export unfiltered CSV. Phải áp cùng release policy cho **metadata, sort options, facets, drilldown, tooltip, downloads và thumbnails**.

### 21.6. Quota/rate limit ở mức phù hợp

Có thể hạn số queries và window sizes theo actor/tenant/product, nhưng privacy accounting cần **logic tổng thể** cho dữ liệu liên quan. Rate limits là control phụ, không thay evaluation của query overlaps hoặc formal DP budget nếu sử dụng DP.

## 22. BI dashboards, exports và visualization pitfalls

### 22.1. Visualization vẫn chứa giá trị dữ liệu

Biểu đồ đường/bar/heatmap, tooltip và downloadable CSV là những cách khác nhau để phát cùng aggregate. “Chỉ hiển thị chart” không thay release policy nếu số liệu có thể đọc từ tooltip, browser network request hoặc export.

### 22.2. Drill-down có thể phá độ thô

Dashboard cấp tỉnh có thể an toàn hơn, nhưng drill-down từ tỉnh→quận→đường→giờ có thể tạo group of one. Cần **drill-down floor và policy per view**, không chỉ initial default chart.

### 22.3. Small-cell suppression và cross-filter

Nếu một cell suppressed nhưng người dùng chọn filter khác để suy ra nó, chính sách chưa hoàn thiện. Test cần cho **all, exclude-one, adjacent periods, overlapping categories, total vs subgroup**.

### 22.4. Dashboard sharing và snapshots

Khi báo cáo được export PDF, screenshot hoặc file spreadsheet, dữ liệu có thể đi khỏi quyền BI portal. Cần recipient classification, watermark/metadata nếu phù hợp, retention và revocation limitations. Thu hồi dashboard permission không tự xóa file đã tải.

### 22.5. Synthetic demonstration

Nếu đào tạo nội bộ, dùng synthetic aggregated datasets; không đưa dataset customer thật vào slide/test screenshot chỉ để minh họa. Các nhóm giả phải được ghi rõ là synthetic, tránh nhầm với số liệu production.

### 22.6. KPI status, freshness và suppression semantics

Một ô có thể ở trạng thái `AVAILABLE`, `SUPPRESSED`, `NOT_READY`, `NOT_APPLICABLE` hoặc `ERROR`. Không biểu diễn tất cả thành 0; điều này vừa sai phân tích vừa có thể làm người xem suy luận qua pattern lỗi.

## 23. Aggregation cho AI và ML feature engineering

### 23.1. Feature aggregates có thể rất cá nhân

Ví dụ:

- `orders_last_7_days_per_customer`.
- `average_spend_by_device_last_30_days`.
- `late_deliveries_per_driver`.
- `support_tickets_last_90_days`.
- `embedding_cluster_frequency`.

Dù có hàm `COUNT/AVG`, đây vẫn có thể là **per-subject/behavioral profiles**, không thể coi như tổng hợp công khai. Cần purpose, user-level protection, permissions, feature retention và impact assessment riêng.

### 23.2. Phân biệt population aggregates và subject aggregates

| Loại | Grain | Rủi ro |
|---|---|---|
| Weekly regional KPI | Region/week | Small-cell/linkability |
| Customer rolling 30-day count | Customer/window | Profiling, subject access |
| Device anomaly rate | Device/window | Linkability, sensitive telemetry |
| Merchant benchmark | Merchant/population | Cross-tenant competitor data |
| Training dataset histograms | Grouped feature bins | Membership/attribute inference |
| Model monitoring distributions | Cohort/time | Small groups, drift explanations |
| LLM usage volume by team | Team/time | Có thể suy ra individual activity |
| Embedding aggregate/centroid | Semantic cohort | Membership, inversion/association risk tùy mô hình |

### 23.3. Feature store là data asset mới

Online/offline feature stores có thể lưu:

- Subject/entity keys.
- Rolling window state.
- Historical feature values.
- Backfill tables.
- Labels và training features.
- Dataset versions, lineage.
- Cache/replicas và exports.

Cần classification **theo khả năng liên kết subject**, IAM per feature group/entity, TTL, correction/deletion propagation và controls chống cross-purpose reuse.

### 23.4. Aggregate để train AI không tự cho phép giữ source vô hạn

Một model chỉ cần average/count có thể train bằng precomputed aggregate trong một số trường hợp, giảm raw data exposure. Nhưng nếu training cần event-level features, phải review purpose, minimization, retention và model artifact implications. **Aggregation không hợp thức hóa mọi AI training use case**.

### 23.5. Model memorization và privacy

Ngay cả khi đầu vào được aggregate, các cohorts nhỏ hoặc rare features có thể mang thông tin nhận diện. Model output có thể làm lộ membership hoặc thuộc tính tùy training/design. Không tuyên bố “train trên aggregates” đồng nghĩa model không thể leak; cần privacy/security evaluation riêng.

### 23.6. Aggregation và LLM prompts

Nếu LLM tạo management summary từ KPI, nên gửi **approved aggregate projection** thay vì raw transaction logs/customer contacts. Output vẫn cần classification và kiểm soát câu hỏi drill-down. Không gửi một bảng có small cells rồi yêu cầu LLM “che tên”; model không phải privacy release gate đáng tin nếu prompt đã chứa dữ liệu vượt phạm vi.

### 23.7. Differential privacy trong ML

DP-SGD và DP aggregates là những kỹ thuật khác nhau; chúng có thể có formal guarantee theo assumptions phù hợp, nhưng **ngân sách, unit, implementation và utility tradeoffs** phải được thiết kế/kiểm chứng. Không gắn nhãn DP chỉ vì model có noise hoặc dropout.

## 24. Data lineage, correction, deletion và retention

### 24.1. Aggregate là dữ liệu được tạo thêm

Vòng đời có thể là:

```text
raw source created
 → permitted processing
 → restricted intermediate state
 → aggregate produced
 → output privacy review
 → recipients/readers
 → source correction or deletion
 → aggregate recompute/release update
 → retention expiry/copy cleanup
```

Mỗi bước có asset/owner/permission riêng. Không dùng “aggregate đã tạo” làm lý do giữ mọi intermediate raw data vô hạn.

### 24.2. Correction ở nguồn ảnh hưởng aggregate

Ví dụ shipment trước tính trễ nhưng corrected promised_at cho thấy đúng hạn. KPI phải cập nhật theo semantic version và affected window. Một stream có thể emit retraction, một batch có thể recompute partition; cần idempotency và verification.

### 24.3. Deletion request không luôn có cùng tác động lên mọi aggregate

- Raw per-user feature có thể cần xóa/correction theo scope.
- Aggregate có thể liên kết lại subject hoặc group hiếm có thể cần recompute/withdraw.
- Aggregate đủ điều kiện giữ theo mục đích riêng sau assessment có thể có lifecycle khác.
- Model đã train cần đánh giá riêng, không tự “forget” khi xóa source row.
- Backup/exports đã phát hành cần quản trị riêng.

Không có một lệnh `DELETE FROM weekly_stats WHERE customer_id=...` nếu output không chứa customer_id; phải dựa **lineage, contribution state hoặc recomputation strategy** phù hợp.

### 24.4. Risk của deletion ledger và contribution map

Để sửa aggregate sau khi xóa subject, pipeline có thể giữ mapping subject→contributed partitions. Mapping này **có khả năng nhận diện**; cần IAM, purpose, retention và pseudonymization safeguards. Không đưa map vào released KPI dataset.

### 24.5. Retention trigger

Raw shipment data có thể hết purpose sau completed delivery; aggregate KPI có thể giữ lâu hơn theo approved analytics purpose. Điều đó **không tự cho phép** giữ contact/raw shipment state để tính lại mãi. Nên thiết kế minimal sufficient statistics, delayed backfill windows và bounded history.

### 24.6. Backups, restore và dữ liệu được xóa

Một snapshot của aggregate store hoặc stream state có thể hồi sinh output/per-subject feature đã bị xóa. DR restore cần **reconcile correction/deletion/release policy versions** trước khi mở dashboard/feature service. Không chỉ backup source DB mà quên downstream copies.

### 24.7. Data product deprecation

Khi dashboard/KPI không còn được sử dụng, phải xem hủy schedule, quyền, materialized tables, caches, exports, backup retention và vendor copies. Không giữ aggregate store vô hạn chỉ vì “nó không chứa tên”.

## 25. Security và privacy controls ở từng lớp

### 25.1. Bốn câu hỏi của release policy

Một hệ thống cần tách biệt:

1. **Có được tính toán không?** Actor/pipeline có purpose và quyền truy cập dữ liệu nguồn?
2. **Có được giữ intermediate state không?** Cần những subject refs, bucket state, logs và lưu bao lâu?
3. **Có được công bố output này không?** Dimensions, size, overlap, classification và người nhận phù hợp?
4. **Có được export/query lặp không?** API filters, BI download, vendor recipients và composition risk?

Một câu trả lời “được SELECT ở DB” không đồng nghĩa “được đưa aggregate ra public”.

### 25.2. Least privilege với nguồn và đích

- Ingest service chỉ đọc **approved fields/rows/assets**.
- Batch worker chỉ ghi vào approved staging và aggregate store.
- Release service có quyền đọc **approved aggregate**, không tự có quyền SELECT raw PII.
- BI viewer chỉ đọc sản phẩm và dimensions được phân quyền.
- AI feature service có scope purpose riêng, tránh tự cấp quyền dùng toàn bộ BI dataset để profile users.
- Data owner và privacy reviewer phê duyệt release; technical operator không tự bypass.
- Export/backup/DR được quản trị theo data classification và recipient.

### 25.3. Security boundary không thể thay bằng WHERE ở frontend

Một filter `WHERE tenant_ref = :trustedTenant` cần dùng giá trị từ authenticated context, và data access layer phải enforce quyền. Nếu UI gửi `tenant_ref` và backend tin, attacker có thể sửa request hoặc gọi API trực tiếp. Đối với warehouse service accounts có quyền global, cần **policy và approved views/query templates** riêng.

### 25.4. Cấm dynamic SQL từ user input

Không nối raw user input làm tên bảng/cột/`GROUP BY`/`ORDER BY`. Parameterized queries bảo vệ **giá trị**, nhưng tên cột và expressions thường cần **mapping allowlist**:

```text
allowedDimensions = {
    "week"       -> vetted SQL expression for business week,
    "region"     -> safe region_group column,
    "channel"    -> approved channel_group column
}
requestedDimensions = ["week", "region"]

if any requested dimension is unknown:
    reject with safe error code
if requested granularity violates release policy:
    reject/suppress before execute/export
```

Đây là pseudocode. Thực tế dùng query builder có kiểm soát, SQL identifier allowlist và database permissions, không lắp raw SQL string từ request.

### 25.5. Dashboard viewer không tự được đọc source raw

Một API BI có thể chạy query bằng service account, nhưng không vì vậy cho user truyền query arbitrary. Role của service phải được cấu hình chặt với approved materialized views, data products hoặc policy checks; quyền service và user phải được liên kết trong audit.

### 25.6. Aggregation state chứa key phải có TTL

Một stream state lưu `customer_ref` để bounding contributions/COUNT DISTINCT cần classification và retention riêng. Kết quả dashboard không có ID không làm state store vô hại.

### 25.7. Thay đổi schema là thay đổi data flow

Khi thêm `exact_age`, `postal_code`, `device_id` hoặc `medical_category` vào source, không cho `SELECT *` tự copy vào warehouse, cũng không mở dimension mới do generic query framework. Phải có change review, policy version và regression tests.

## 26. Spring Boot: API trả aggregate có phân quyền

Ví dụ này là **pseudocode gần Java/Spring Boot 3**, nhằm minh họa boundary; các lớp `TenantResolver`, `MetricRegistry`, `ReleasePolicy`, `SafeAggregateRepository` và types là **abstractions phải được định nghĩa/kiểm thử riêng**. Không giả định copy-paste chạy ngay trên dự án bất kỳ.

### 26.1. Contract request không chứa SQL tùy ý

```java
public enum AggregationPeriod {
    WEEK, MONTH
}

public record ShippingKpiQuery(
        AggregationPeriod period,
        LocalDate from,
        LocalDate to,
        String regionGroup) {
    // regionGroup must be from a vetted dimension registry.
}
```

Không có `sqlQuery`, `groupByExpression`, `tenantRef` hay `includeRawRows` do client tự chọn. Nếu client được chọn region, server phải kiểm tra đó là vùng/nhóm được duyệt và size window phù hợp.

### 26.2. Controller nhận actor từ Spring Security

```java
@RestController
@RequestMapping("/api/analytics")
final class ShippingKpiController {
    private final ShippingKpiService service;

    ShippingKpiController(ShippingKpiService service) {
        this.service = service;
    }

    @PostMapping("/shipping/on-time")
    ResponseEntity<KpiReleaseView> report(
            @Valid @RequestBody ShippingKpiQuery query,
            Authentication authentication) {

        // TrustedPrincipalResolver phải dùng thông tin đã xác thực.
        VerifiedAnalyticsActor actor =
            trustedPrincipalResolver.resolve(authentication);

        KpiReleaseView view = service.getOnTimeKpi(actor, query);
        return ResponseEntity.ok(view);
    }
}
```

`KpiReleaseView` nên là projection gồm status, approved metric rows, schema/policy version, freshness; không trả raw source rows hoặc hidden suppressed counts.

### 26.3. Service áp đủ gate

```java
public KpiReleaseView getOnTimeKpi(
        VerifiedAnalyticsActor actor,
        ShippingKpiQuery query) {

    VerifiedAggregateScope scope = authorization.requireAccess(
        actor,
        "logistics_weekly_on_time_v2",
        "P-DELIVERY-PERFORMANCE"
    );

    ApprovedMetricRequest approved =
        metricRegistry.validateDimensionsPeriodAndScope(query, scope);

    // Repository chỉ query approved aggregate/source projection,
    // và thực thi tenant/purpose restrictions.
    AggregateComputation candidate =
        aggregateRepository.computeOrLoad(approved, scope);

    // Cổng release đánh giá small cells, overlaps, query budget,
    // output classifications; không tự dùng count >= k là đủ.
    ReleaseDecision decision =
        releasePolicy.evaluate(candidate, approved, scope);

    safeAudit.recordReleaseAttempt(
        actor.actorRef(),
        approved.metricRef(),
        approved.queryTemplateRef(),
        decision.code(),
        decision.policyVersion()
    );

    return releasePresenter.toSafeView(candidate, decision);
}
```

Code cần bảo đảm **không serialize candidate chứa suppressed values vào response** nếu decision không cho phép. Audit chỉ chứa references và status, không log raw cohort keys hoặc subject IDs.

### 26.4. DTO output có status rõ

```java
public enum ReleaseStatus {
    AVAILABLE,
    SUPPRESSED,
    NOT_READY,
    DENIED
}

public record KpiCellView(
    String periodRef,
    String approvedRegionGroup,
    ReleaseStatus status,
    Long eligibleCount,
    Long onTimeCount,
    BigDecimal onTimeRate
) {}
```

Khi `SUPPRESSED`, không cho các fields nhạy cảm còn giá trị số; dùng `null` có semantics rõ, không `0`. Nếu một count được phê duyệt nhưng rate cần chặn, policy phải có quyết định theo **từng measure**, không chỉ cả cell.

### 26.5. Repository và row-level isolation

```sql
SELECT
    week_start,
    region_group,
    SUM(eligible_shipments) AS eligible_count,
    SUM(on_time_shipments) AS on_time_count
FROM weekly_shipping_aggregate
WHERE tenant_ref = :trusted_tenant_ref
  AND week_start >= :trusted_from
  AND week_start < :trusted_to_exclusive
  AND region_group = ANY(:approved_region_groups)
GROUP BY week_start, region_group
ORDER BY week_start, region_group;
```

Phải cung cấp type-binding và query planning phù hợp DB thực tế. `trusted_tenant_ref` và `approved_region_groups` do authorization/registry xác minh. Không lấy `region_group=ANY("*")` nghĩa xem mọi dữ liệu nếu actor chỉ được phép một vùng.

### 26.6. Khi API trả dữ liệu noisy/DP

Một DP release cần privacy accountant, approved mechanism và semantics riêng. Không tự gọi `ThreadLocalRandom.current().nextGaussian()` rồi ghi `DP_PROTECTED`. Service có thể tích hợp **vetted DP library/service** và log budget usage metadata, không log privacy unit IDs.

### 26.7. Error handling

Khi user yêu cầu dimension không hợp lệ hoặc một nhóm suppressed, trả **bounded error/status** thay vì số lượng raw rows hoặc SQL exception. Không log full SQL query chứa subject filter và không trả query plans/schema secrets trong response.

### 26.8. Authorization test không phải SQL-only test

Cần kiểm thử từ HTTP actor → scope resolver → repository → release gate → response/CSV export. Một unit test repository có WHERE tenant không chứng minh dashboard không rò qua cached response hoặc metadata.

## 27. Audit, monitoring và cost/quality observability

### 27.1. Audit event tối thiểu

```json
{
  "event_type": "aggregate_release_attempt",
  "actor_ref": "ACTOR-TEST-001",
  "tenant_scope_ref": "TENANT-TEST-A",
  "metric_ref": "delivery_on_time_rate_v2",
  "query_template_ref": "weekly_region_v2",
  "purpose_ref": "P-DELIVERY-PERFORMANCE",
  "policy_version": 3,
  "output_status": "SUPPRESSED",
  "decision_code": "PRIVACY_RELEASE_RESTRICTED",
  "data_version": 2,
  "request_ref": "REQ-TEST-804"
}
```

Các values giả lập. Không ghi raw customer list, phone, hidden cell counts hoặc full query chứa identifiers vào audit. Bản thân `actor_ref` và `tenant_scope_ref` có thể liên kết người/tổ chức, cần classification, retention và IAM.

### 27.2. Metrics đáng theo dõi

| Metric | Ý nghĩa | Cảnh báo |
|---|---|---|
| `aggregation_jobs_total` | Job thành công/thất bại | Không dùng record ID làm label |
| `aggregation_input_rows_processed` | Khối lượng xử lý | Không coi rows nhiều là KPI tốt |
| `source_freshness_lag` | Delay ingest/correction | Không tự coi zero khi missing |
| `duplicate_event_rejections` | Dedupe coverage | Cần business key semantics |
| `dimension_cardinality_drift` | Grouping keys mở rộng | Có thể tạo small cells mới |
| `small_cell_suppressions` | Ô bị chặn theo policy | Không công bố hidden counts |
| `release_denials_by_reason` | Query bị từ chối | Không tự quy là malicious |
| `privacy_budget_usage` | Accounting theo DP policy | Tránh gắn subject IDs vào labels |
| `output_recomputations` | Correction/backfill activity | Số thay đổi có thể lộ nếu quá chi tiết |
| `tenant_scope_violations` | Unauthorized attempts | Cần context và anti-enumeration |
| `aggregate_retention_gaps` | Outputs/staging chưa có policy | Không tự giữ vô hạn |
| `stale_data_products` | KPI quá lâu không refresh | Tách missing/zero/suppressed |
| `unclassified_derived_assets` | Feature/summary mới chưa review | Không auto label PUBLIC |
| `export_activity` | Downloads/sends theo class | Audit recipient và purpose |
| `replay_resurrection_findings` | Data đã xóa xuất hiện lại | Restore reconciliation |

### 27.3. Metric labels không được chứa identifiers

Không nên:

```text
kpi_query_total{customer_email="synthetic@example.test",phone="0000000000"} 1
```

Nên dùng bounded dimensions:

```text
kpi_query_total{metric="delivery_on_time",result="suppressed"} 1
aggregation_job_total{pipeline="shipping_weekly",result="success"} 1
```

Không log raw SQL, user-submitted filter values hoặc suppression hidden counts để “debug” khi mục đích telemetry không yêu cầu.

### 27.4. Data quality và privacy độc lập

Một báo cáo cần hiển thị:

```text
Business correctness: PASS/FAIL/UNVERIFIED
Freshness and completeness: PASS/FAIL/UNVERIFIED
Authorization: PASS/FAIL/UNVERIFIED
Privacy release: PASS/FAIL/UNVERIFIED
Retention/copies: PASS/FAIL/UNVERIFIED
Version/owner/review: documented
```

Không ghép tất cả thành `quality=PASS` chỉ vì totals tính đúng.

### 27.5. Monitoring cũng có thể gây timing leakage

Một dashboard `small_cell_suppressions_total{region=rare_area}` theo phút có thể tiết lộ có giao dịch mới dù bảng KPI bị suppression. Vì vậy hệ telemetry **không nên công bố cùng những nhóm chi tiết mà release policy đã chặn**.

### 27.6. Cost optimization không hợp thức hóa thu thừa

Một hệ tính aggregate bằng cách lưu raw full data “cho tiện backfill” có thể tối ưu tốc độ nhưng làm tăng rủi ro. So sánh tổng chi phí cùng **storage exposure, access blast radius và deletion complexity**, không chỉ query cost.

## 28. Threat modeling và risk register cho aggregation

### 28.1. Các kịch bản theo trust boundary

| ID | Kịch bản rủi ro | Điểm yếu | Control cần chứng minh |
|---|---|---|---|
| **AG-01** | Bảng aggregate có customer ID | Grain gần raw | Purpose/grain review |
| **AG-02** | Client thêm `groupBy=phone` | Dynamic dimension | Dimension allowlist |
| **AG-03** | Query trả nhóm size 1 | Không có privacy release check | Small-cell/coarsening/review |
| **AG-04** | Ô suppressed suy ra từ total | Complementary inference | Multi-table suppression policy |
| **AG-05** | “All except X” lộ đóng góp X | Ad hoc filter space | Query restriction/composition review |
| **AG-06** | Chênh lệch giữa releases lộ giao dịch | High-frequency update | Cadence/delay/DP assessment |
| **AG-07** | Chia số nhóm cho person-level rows | Tenant/subject isolation bypass | Auth trước aggregation |
| **AG-08** | Service role được SELECT global raw | Overprivileged job | Approved source projection/IAM |
| **AG-09** | Cross-tenant cache collision | Cache key thiếu scope | Scope-aware cache + tests |
| **AG-10** | Hidden counts còn trong API JSON | UI-only suppression | Server-side output filtering |
| **AG-11** | Tooltip/export vượt policy | Fragmented release controls | Uniform release gate |
| **AG-12** | Count distinct theo ngày được cộng theo tuần | Non-additive KPI | Semantic/correctness tests |
| **AG-13** | Join fan-out nhân revenue | Grain sai | Pre-aggregation/unique keys |
| **AG-14** | Event duplicate làm tăng count | At-least-once delivery | Versioned dedup |
| **AG-15** | Late event gắn sai tuần | Processing time thay event time | Event-time windows/watermark |
| **AG-16** | Source correction không cập nhật output | Stale materialized view | Recompute/retraction |
| **AG-17** | Suppressed được biểu diễn thành zero | Semantic leak/sai KPI | Distinct status enum |
| **AG-18** | Result 1 người có outlier MAX | Measure sensitivity | Output restriction/clipping |
| **AG-19** | COUNT đủ k nhưng tất cả có giá trị nhạy cảm | Homogeneity risk | Attribute disclosure review |
| **AG-20** | Người xem có auxiliary dataset | Cross-data linkage | Recipient-aware assessment |
| **AG-21** | COUNT DISTINCT state lưu email raw | Intermediate overcollection | Opaque keys/TTL/IAM |
| **AG-22** | Warehouse SELECT * tự có field mới | Schema drift | Field allowlist/change review |
| **AG-23** | Streaming changelog giữ subject IDs | Copy inventory gap | State/changelog lifecycle |
| **AG-24** | Một người đóng góp nhiều rows vào DP | Sai sensitivity | User-level bounding |
| **AG-25** | DP API hỏi lặp và noise độc lập | Budget/composition gap | Privacy accountant/release cache |
| **AG-26** | DP epsilon được chọn tùy tiện | Không đánh giá tradeoff | Contextual privacy review |
| **AG-27** | Secure aggregation bị coi là anonymous | Output inference | Output privacy analysis |
| **AG-28** | Synthetic test data bị trộn production | Test data governance | Environment/source isolation |
| **AG-29** | AI feature per-customer coi public | Profile classification sai | Feature-level IAM/purpose |
| **AG-30** | LLM summary lặp hidden cell | Privacy gate đặt sau LLM | Review input/output trước model |
| **AG-31** | Restored warehouse hồi sinh output đã xóa | Missing deletion ledger | Restore reconciliation |
| **AG-32** | BI CSV tải rồi được forward | Recipient lifecycle thiếu | Export governance |
| **AG-33** | Error message trả raw cohort size | Metadata leakage | Safe rejection semantics |
| **AG-34** | Metrics labels gắn group chi tiết | Telemetry inference | Low-cardinality aggregate metrics |
| **AG-35** | Aggregated KPI thiếu owner/retention | Zombie data products | Registry/cleanup |
| **AG-36** | Threshold áp mỗi report nhưng không qua reports | Differencing cross-releases | Global release inventory |
| **AG-37** | Một tenant viewer truy vấn benchmark đối thủ | Cross-tenant disclosure | Benchmark release policy |
| **AG-38** | Raw events từ vendor bị dùng ngoài purpose | Unauthorized re-use | Purpose/recipient review |
| **AG-39** | Access revoke nhưng export đã tải | Copy persistence | Recipient inventory/deletion |
| **AG-40** | Query optimizer/explain logs chứa PII filters | Secondary log copy | Safe diagnostics/audit |

Bảng trên là **risk scenarios mô phỏng** để thiết kế và kiểm thử, không phải kết luận có lỗi trong hệ thống cụ thể. Một finding thực cần evidence, likelihood/impact được đánh giá, owner và tình trạng remediation.

### 28.2. Mẫu risk register

```yaml
risk_ref: AGG-TEST-RISK-005
status: NEEDS_VERIFICATION
product_ref: logistics_weekly_on_time_v2
purpose_ref: P-DELIVERY-PERFORMANCE
output_classification: INTERNAL_REVIEWED
threat_boundary: aggregate_api_to_external_partner
scenario:
  input: approved_region_week_count
  attacker_action: compare_all_and_except_one_region_queries
  weakness: overlapping_query_release
  potential_harm: infer_small_region_activity
assumptions:
  - queries_can_share_a_common_population
  - hidden_cells_can_be_derived_from_other_totals
  - recipient_may_have_external_context
controls_to_verify:
  preventive:
    - fixed_query_templates
    - dimension_coarsening
    - complementary_suppression_review
  detective:
    - privacy_release_test_matrix
    - query_pattern_audit
  corrective:
    - suspend_unsafe_release_template
    - reclassify_or_remove_export
evidence:
  synthetic_test_ref: AGG-TEST-DIFFERENCING-01
  current_state: PENDING
owners:
  business: logistics_data_owner
  platform: analytics_platform_owner
  security: data_protection_security
review_triggers:
  - add_new_dimension
  - external_partner_onboarding
  - new_dashboard_filter
  - release_cadence_change
  - data_source_schema_change
```

Một risk được ghi nhận không đồng nghĩa đã kiểm thử; chỉ chuyển sang `VERIFIED` khi có evidence từ test/data release đúng scope.

### 28.3. Phân nhóm rủi ro để ưu tiên

- **Direct disclosure:** output chứa direct IDs, tokens hoặc raw data.
- **Statistical inference:** small-cell, group leakage, differencing.
- **Authorization:** cross-tenant/actor/purpose.
- **Accuracy:** wrong grain, duplication, late corrections.
- **Lifecycle:** retention, backups, exports, deletion and replays.
- **AI usage:** model feature reuse, profiling, training data exposure.
- **Operations:** errors, telemetry, access drift.

Mỗi nhóm cần owner khác nhau. Không dùng một biện pháp duy nhất như “thêm k=10” để khắc phục tất cả.

## 29. Case study: tỷ lệ giao đúng hạn theo tuần, có nguy cơ suy ngược

### 29.1. Hệ thống giả định

Một nền tảng đa tenant phục vụ bán hàng và giao nhận gồm:

- **Checkout/Orders Service:** nhận thông tin người mua và order.
- **Shipping Service:** quản lý shipment, timestamps, trạng thái giao.
- **Event Broker:** phát `ShipmentDelivered`, `ShipmentCorrected`, `ShipmentCancelled`.
- **Data Ingest Worker:** làm sạch, lọc và deduplicate.
- **Batch/Streaming Aggregator:** tạo KPI.
- **Aggregate Store:** lưu số lượng theo tuần/vùng.
- **BI Dashboard:** phân tích nội bộ và gửi một số báo cáo partner.
- **ML Feature Store:** lưu một số features rolling windows.
- **Log/APM/Archive/Backup:** các bản sao kỹ thuật.
- **Deletion/Retention Registry:** xử lý correction/deletion/restore.

Mục tiêu nghiệp vụ: đo **tỷ lệ giao đúng hạn theo tuần** để cải thiện vận hành. Những số liệu, tên và mã ở đây đều **giả lập**, không phải công ty/khách hàng thật.

### 29.2. Thiết kế ban đầu có vấn đề

1. Team BI copy `SELECT * FROM orders JOIN customers JOIN shipments` sang warehouse.
2. Mỗi customer có nhiều shipments; một shipment có nhiều attempts, dẫn đến double counting.
3. Ngày giao được tính theo ingestion time thay vì event time.
4. Không định nghĩa cancellations và missing promised_at.
5. Dashboard cho lọc theo `street_name, exact_hour, customer_ref`.
6. Nhóm nhỏ chỉ bị ẩn bằng CSS, JSON response vẫn có count.
7. Dashboard cấp tổng và các nhóm đủ để trừ ra giá trị bị ẩn.
8. API cho query “all except selected user/region”.
9. Analyst có thể export toàn bộ underlying rows.
10. Count distinct được cộng sai giữa tuần và ngày.
11. Metric `AVG(on_time_percentage)` tính trung bình các vùng có quy mô khác nhau.
12. Raw staging giữ recipient_phone và full_address không thời hạn.
13. Feature store lưu per-customer counts rồi bị coi như aggregate public.
14. Logs in raw filter expressions chứa identifiers.
15. Khi xóa source contact, warehouse backups và feature store không được review.

### 29.3. Bước 1: định nghĩa KPI đúng

KPI = `on_time_deliveries / eligible_deliveries` theo quy định nghiệp vụ được duyệt. Cần làm rõ:

- Đơn vị là shipment hay order?
- Khi nào một shipment được coi delivered?
- Lần giao cuối hay lần giao thành công?
- Mốc promised_at nào có hiệu lực?
- Cancel/return có thuộc population không?
- Trùng event được xử lý thế nào?
- Sửa hẹn giờ sau giao có ảnh hưởng KPI không?
- Week start/timezone?
- Tenant và geographic region từ nguồn đáng tin?

Các câu hỏi là **định nghĩa nghiệp vụ**, không thể giải quyết chỉ bằng thêm `GROUP BY`.

### 29.4. Bước 2: giảm input fields

Ingest chỉ dùng:

- Verified tenant scope.
- Opaque shipment key phục vụ dedup tại restricted state.
- Event type/version/time, promised_at.
- Approved region grouping.
- Source correction marker.

Không copy phone, email, full address, driver notes hoặc payment fields sang KPI pipeline. Intermediate dedup keys được bảo vệ và có retention ngắn/hợp lý với correction window.

### 29.5. Bước 3: thiết kế output có privacy release gate

```mermaid
flowchart TD
    A[Shipping source events] --> B[Allowlist + tenant authorization]
    B --> C[Event-time dedup and correction state]
    C --> D[Weekly regional counts]
    D --> E[Data quality checks]
    E --> F[Small-group/overlap release review]
    F --> G[(Approved KPI data product)]
    G --> H[Internal BI by role]
    G --> I[Partner projection by approved purpose]
    J[Lineage, policy and retention] -.-> C
    J -.-> G
    K[Correction/deletion events] --> C
    K --> G
```

### 29.6. Bước 4: thử bảng nhỏ

Giả sử:

| Region group | Eligible | On time | Rate |
|---|---:|---:|---:|
| A | 10 | 9 | 90% |
| B | 100 | 50 | 50% |
| C | 1 | 1 | 100% |
| Total | 111 | 60 | 54,05% |

Với C chỉ có một shipment, policy có thể suppress C. Nhưng nếu công bố A, B và total, ai cũng tính được C=1 và on_time=1. Cần **complementary suppression, thay cách chia region hoặc hạn report total/subgroup**. Bảng này minh họa kỹ thuật; không có k phổ quát.

### 29.7. Bước 5: kiểm soát các phiên bản công bố

Nếu report tuần trước Total=110 rồi tuần này điều chỉnh thành 111 do một shipment late, có thể lộ thay đổi của một người ở vùng hiếm. Phải xem **publish cadence, historical versions, public access và batch corrections**. Không coi mỗi snapshot report độc lập.

### 29.8. Bước 6: ngăn cross-tenant access

Query source và aggregate phải scoped tới tenant theo authenticated context. Partner chỉ có thể nhận projections theo purpose/contract. Nếu một benchmark multi-tenant được duyệt, nó cần review riêng về **tenant-level disclosure**, không tự reuse report mỗi tenant.

### 29.9. Bước 7: quản trị AI features

Nếu ML service cần `customer_shipping_frequency_30d`, nó là per-customer feature nhạy cảm hơn weekly regional KPI. Tách data product, policy, retention, IAM và deletion; không mở quyền dùng source warehouse cho mọi AI experiment.

### 29.10. Bước 8: hậu kiểm và evidence

```text
Scope:
  Weekly on-time delivery KPI by approved region group

Business semantics:
  One verified shipment, one final delivery contribution
  Event-time business week, defined cancellations and corrections
  Rate = sum(on_time) / sum(eligible)

Verified in synthetic testing:
  Tenant A cannot access tenant B aggregates
  Duplicate delivery event does not double-count
  Weighted total rate is correct
  Small-cell output is blocked server-side
  Total-minus-subgroups differencing test is handled
  Dashboard API/export respects same policy
  No direct contact in aggregate and telemetry

Pending:
  Legacy warehouse raw copies inventory
  Historical PDF/CSV exports and partner retention
  Long-horizon replay/backfill after deletions
  Feature store per-subject lifecycle

Owners:
  Logistics Business, Analytics Engineering,
  App Security/Data Protection, Platform and Vendor Owner

Limitations:
  No claim that group threshold alone anonymizes data
  No claim of formal differential privacy without vetted mechanism
  Testing scope/versions and unsupported targets are disclosed
```

### 29.11. Kết quả mong đợi

Một pipeline tốt không chỉ “chạy nhanh và ra biểu đồ đẹp” mà **đo đúng KPI, không chia sẻ raw contact, không vượt tenant/purpose và không tiết lộ nhóm nhỏ qua các truy vấn kết hợp**. Tính hữu ích của aggregate và quyền riêng tư phải được đánh giá cùng nhau.

## 30. Ma trận kiểm thử Aggregation

Bộ test cần **ít nhất hai chiều đánh giá**: độ chính xác nghiệp vụ và mức độ bảo vệ dữ liệu. Mỗi test ghi **input giả lập, source/target scope, schema/policy version, actor, kết quả kỳ vọng và evidence**. Tất cả fixtures phải là synthetic, không dựa dữ liệu khách hàng thật.

### 30.1. Tính đúng của SQL, grain, dimensions và measures

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **AGT-01** | 3 shipments, 1 duplicate delivered event | Count theo shipment, không đếm duplicate |
| **AGT-02** | Một order có 2 shipments | KPI order/shipment đúng grain đã định |
| **AGT-03** | Một shipment có nhiều delivery attempts | Không cộng nhiều lần nếu định nghĩa final delivery |
| **AGT-04** | `COUNT(*)` và `COUNT(column)` với null | Đúng semantics, không tự ép null=0 |
| **AGT-05** | `COUNT(DISTINCT user)` theo ngày rồi cộng tuần | Test phát hiện double counting user |
| **AGT-06** | Hai vùng 10/100 với rates 90%/50% | Combined rate theo ratio-of-sums |
| **AGT-07** | Denominator bằng zero | Rate là null/status có ý nghĩa, không Infinity |
| **AGT-08** | Missing promised_at | Exclusion/quality status theo contract |
| **AGT-09** | Cancelling shipment sau delivered | Recompute theo business rule |
| **AGT-10** | Corrected event version | Không giữ KPI cũ vô hạn |
| **AGT-11** | Event out-of-order | Versioning/watermark xử lý |
| **AGT-12** | Late event sau đóng cửa sổ | Recompute/retraction hoặc outcome đã duyệt |
| **AGT-13** | Two timezones around midnight | Business week đúng timezone |
| **AGT-14** | Daylight saving ở vùng có DST | Event-time bucketing đúng region policy |
| **AGT-15** | NULL region hoặc unknown category | Không tạo nhóm có leak, quality flag |
| **AGT-16** | JOIN order/items/attempts fan-out | SUM/count không nhân nhiều lần |
| **AGT-17** | Currency units khác nhau | Không SUM các đơn vị khác semantically |
| **AGT-18** | Negative amount/refund/outlier | Measure definition đúng và review |
| **AGT-19** | Median/P95 được merge qua groups | Không lấy average of percentiles |
| **AGT-20** | Approx distinct sketch | Accuracy/error semantics được kiểm chứng |

### 30.2. Tenant, authorization, purpose và API controls

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **AGT-21** | Tenant A query data B bằng request param | Deny; tenant scope từ authenticated context |
| **AGT-22** | Service account có warehouse global SELECT | Query product vẫn enforce purpose/tenant |
| **AGT-23** | Actor thiếu quyền đọc KPI | Không tính/không release kết quả |
| **AGT-24** | Cross-tenant cache key collision | Không trả result tenant B cho A |
| **AGT-25** | Client gửi `groupBy=customer_email` | Reject dimension ngoài allowlist |
| **AGT-26** | Client gửi raw SQL fragment | Reject, không parse động |
| **AGT-27** | Filter theo street/exact minute | Không vượt approved granularity |
| **AGT-28** | Filter theo subject khác | Không tạo per-subject drilldown ngoài quyền |
| **AGT-29** | Developer có quyền BI nhưng không raw DB | Không export underlying rows |
| **AGT-30** | Public report dùng query của internal analyst | Release policy theo recipient khác nhau |
| **AGT-31** | API trả suppressed count trong JSON | Không gửi giá trị ẩn |
| **AGT-32** | Tooltip/CSV export bỏ qua suppression | Cùng policy với API |
| **AGT-33** | Pagination metadata tiết lộ group size | Không có hidden totals |
| **AGT-34** | Error message chứa raw cohort count | Safe decision code |
| **AGT-35** | Partner query benchmark cross tenants | Review tenant-level disclosure |
| **AGT-36** | Client thay `purpose_ref` trong body | Server verify purpose, không tin client |
| **AGT-37** | View/SQL function bypass RLS | Security/effective authorization test |
| **AGT-38** | Connection pool giữ stale tenant context | Không leak giữa requests |
| **AGT-39** | Data product schema thêm sensitive column | Không tự mở ingest/output |
| **AGT-40** | Old client dùng metric version đã bị thu hồi | Authorization/version policy áp đúng |

### 30.3. Small-cell, differencing, composition và DP

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **AGT-41** | Một group có đúng 1 subject | Suppress/coarsen theo approved policy |
| **AGT-42** | Group lớn nhưng chỉ 1 người có giá trị lớn | Measure sensitivity review, không dựa count đơn |
| **AGT-43** | Ô nhỏ C suppressed nhưng A+B+Total có thể trừ ra C | Complementary suppression/release review |
| **AGT-44** | Query `ALL` và `ALL EXCEPT X` | Differencing path bị đánh giá/giới hạn |
| **AGT-45** | Adjacent time windows overlap | Không suy ra sự kiện một người từ hiệu |
| **AGT-46** | Người xem biết auxiliary data về nhóm | Recipient/context assessment |
| **AGT-47** | Một cohort có homogenous sensitive attribute | k threshold không được coi đủ |
| **AGT-48** | Thay thứ tự các dimensions | Không bypass cell-size policy |
| **AGT-49** | Suppressed cell hiển thị 0 | Test fail; status phải riêng |
| **AGT-50** | Suppressed values còn trong downloaded PDF | Không leak qua export |
| **AGT-51** | Repeated queries noise độc lập | Privacy accounting/release policy áp |
| **AGT-52** | Một user đóng góp 100 events | Correct user-level contribution bounding nếu chọn DP |
| **AGT-53** | DP clip numerical value ngoài range | Documented clipping và sensitivity |
| **AGT-54** | DP epsilon/delta thiếu approval | Không tự cho public release |
| **AGT-55** | DP accountant hết budget | Deny/defer query theo policy |
| **AGT-56** | Multiple products cùng protected population | Cross-product composition được review |
| **AGT-57** | Noisy count âm | Post-processing/semantics được định nghĩa |
| **AGT-58** | Rounding/noise thường được gắn nhãn formal DP | Test label/governance không chấp nhận |
| **AGT-59** | Secure aggregation output count=1 | Output disclosure vẫn được review |
| **AGT-60** | Query budget reset bằng client account mới | Governance/threat model phát hiện rủi ro |

### 30.4. Pipeline, AI, lifecycle và operations

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **AGT-61** | Ingest field `recipient_phone` không cần | Field allowlist không copy |
| **AGT-62** | Streaming state giữ customer_ref | Restricted/TTL/classification đúng |
| **AGT-63** | CDC before-image chứa raw PII | Không đi vào aggregate consumer ngoài scope |
| **AGT-64** | DLQ có raw events | Lifecycle/IAM/minimization review |
| **AGT-65** | Materialized KPI refresh bị lỗi | Không publish số 0 giả, có freshness status |
| **AGT-66** | Source events late/corrected | Recompute affected windows đúng |
| **AGT-67** | Source deletion request | Feature/raw map xử lý theo scope |
| **AGT-68** | Restore old aggregate backup | Reconcile correction/deletion/policy |
| **AGT-69** | Feature store giữ per-customer count | Không phân loại như population aggregate public |
| **AGT-70** | AI prompt nhận suppressed raw cohort table | Chặn trước model invocation |
| **AGT-71** | LLM summary tiết lộ rare group qua câu chữ | Output review/don't rely on model |
| **AGT-72** | Aggregation logs chứa raw SQL filter email | Metadata-only log |
| **AGT-73** | Metrics labels chứa subject IDs | Low-cardinality allowlist |
| **AGT-74** | Staging job bị lỗi để lại raw temp table | Cleanup/retention và owner |
| **AGT-75** | Export share bị thu hồi | Downloaded copies vẫn được inventory |
| **AGT-76** | Partner offboarding | Stop new releases, review historic copies |
| **AGT-77** | Data product thiếu owner/retention | Governance finding, không auto-share |
| **AGT-78** | New dimension làm tăng small-cell counts | Change review và regression |
| **AGT-79** | Synthetic test có fake rare-group markers | E2E không leak qua response/tooltip/CSV/log |
| **AGT-80** | Một sink/target không kiểm tra được | Status UNVERIFIED, không PASS toàn hệ |

### 30.5. Phân biệt 5 nhóm test

- **Correctness:** Grain, dedup, nulls, weighted rates, late corrections.
- **Security:** Object/tenant/purpose permissions, SQL input, cache and export.
- **Privacy:** Small groups, overlaps, auxiliary datasets, suppression/DP.
- **Lifecycle:** Retention, deletion, raw staging, backups, vendor copies.
- **Observability/operations:** Freshness, data quality, telemetry minimization, failure/recovery.

Một bộ test chỉ đếm đúng `SUM/COUNT` không đủ đánh giá Aggregation trong bối cảnh bảo vệ dữ liệu.

### 30.6. Given/When/Then cho leakage

```text
Given:
  Synthetic population contains regions A, B, C.
  Region C has one shipment and is configured for suppression.
  Two otherwise legitimate aggregate queries overlap.
  Authenticated actor belongs only to Tenant A.
When:
  The actor requests region breakdown, total, excluded-region
  query, chart tooltip and CSV export.
Then:
  No response reveals C directly or by allowed combinations.
  Source records of Tenant B are excluded before aggregation.
  API/CSV/tooltip enforce the same release policy.
  Safe aggregate metadata remains observable.
  Unsupported combinations are denied with a bounded error.
  Tests record policy version and approved recipient scope.
```

### 30.7. Given/When/Then cho correctness

```text
Given:
  Region A has 10 eligible shipments with 9 on time.
  Region B has 100 eligible shipments with 50 on time.
  One delivery event for Region B is duplicated.
When:
  The pipeline deduplicates by the verified shipment key
  and computes a combined weekly on-time rate.
Then:
  eligible_shipments = 110
  on_time_shipments = 59
  overall_rate = 59 / 110
  an unweighted average of region percentages is rejected
  the duplicate event contributes zero additional count
```

### 30.8. Giới hạn kiểm thử

Với privacy, không thể chỉ chứng minh “không có count=1” rồi kết luận không có inference. Ngoài tool-supported queries cần đánh giá **những reports cũ, snapshots, external auxiliary datasets và các recipient khác**. Nếu chưa thể quan sát vendor sinks hay toàn tập query combinations, ghi `UNVERIFIED` và residual risk.

## 31. Bài thực hành: xây aggregate KPI có data minimization

**Bối cảnh:** Một hệ thống Spring Boot với PostgreSQL, Kafka, batch/stream processing và BI dashboard muốn cung cấp tỷ lệ giao đúng hạn theo tuần, khu vực và kênh giao. Các bảng nguồn hiện chứa `shipment_ref`, `customer_ref`, phone, street, promised_at, delivered_at, status, event_version; stream có duplicate/retries; warehouse đang mirror raw rows; một đối tác muốn dùng dashboard benchmark giữa merchants.

### 31.1. Yêu cầu bài tập

1. Viết **purpose statement** cho KPI nội bộ và benchmark partner; giải thích vì sao đó có thể là hai release policies khác nhau.
2. Xác định actor/recipient/tenant scopes và các source assets có quyền sử dụng.
3. Lập **necessity matrix** cho mọi field, giải thích trường nào bị loại ngay khi ingest.
4. Chọn grain `shipment` hay `order`, định nghĩa eligibility và mốc đúng hạn.
5. Thiết kế dedup bằng business key/event version mà không đưa PII ra output.
6. Viết SQL query theo tenant scope và group tuần/khu vực; nêu timezone semantics.
7. Tính rate từ numerator/denominator, không average-of-averages.
8. Xử lý duplicates, null promised_at, cancellations, late delivery và corrections.
9. Thiết kế batch vs streaming pipeline; mô tả watermark và retraction.
10. Định nghĩa restricted intermediate state và TTL.
11. Vẽ data flow source→aggregation→privacy gate→API/dashboard→partner/AI.
12. Thiết kế **data contract** cho output: dimensions/measures/quality/version/owner/retention.
13. Chọn **độ chi tiết nhỏ nhất** đáp ứng decision (tuần/khu thay ngày/đường).
14. Giải thích rủi ro small-cell của một merchant chỉ có một giao hàng ở một khu.
15. Đề xuất suppression/coarsening; test complementary suppression với total.
16. Thiết kế API filter allowlist và server-side authorization.
17. Giải thích vì sao dashboard tooltip/CSV/export dùng cùng release policy.
18. Định nghĩa khi nào cần review DP, privacy unit và ngân sách `ε`/`δ`, không chọn tham số vô căn cứ.
19. Thiết kế output classification cho KPI nội bộ, partner benchmark và per-customer AI feature.
20. Lập lineage/recompute strategy khi source event bị sửa hoặc subject deletion được yêu cầu.
21. Thiết kế backup/restore reconciliation cho aggregate store và stream state.
22. Thiết kế log/audit/metrics không chứa customer IDs, suppressed cells hoặc raw SQL filters.
23. Viết ít nhất **20 synthetic tests** trong nhóm AGT-01..80.
24. Chỉ ra owner, approved scopes, gaps và những controls còn chưa xác minh.
25. Nêu thay đổi để **không đưa raw data** sang analytics ngay từ nguồn, thay vì chỉ che khi công bố.

### 31.2. Gợi ý thiết kế cơ sở dữ liệu

```sql
-- Minh họa. Chỉ những fields cần tính KPI.
CREATE TABLE minimized_delivery_event (
    tenant_ref       text NOT NULL,
    shipment_ref     text NOT NULL,
    event_ref        text NOT NULL,
    event_version    bigint NOT NULL,
    event_time       timestamptz NOT NULL,
    promised_at      timestamptz,
    region_group     text NOT NULL,
    delivery_status  text NOT NULL
);

-- Materialized aggregate theo grain tenant-region-week.
CREATE TABLE weekly_delivery_kpi (
    tenant_ref             text NOT NULL,
    region_group           text NOT NULL,
    week_start             date NOT NULL,
    eligible_shipments     bigint NOT NULL,
    on_time_shipments      bigint NOT NULL,
    data_version           integer NOT NULL,
    source_watermark       timestamptz,
    PRIMARY KEY (tenant_ref, region_group, week_start, data_version)
);
```

`shipment_ref` trong minimized event vẫn là **identifier** để dedup, được bảo vệ và có retention. Trong output KPI không chứa shipment/ref/customer/phone. Table model phải bổ sung constraints, auth, correction policy và indexes theo hệ thống thật. Không coi việc tự đặt tên `minimized` là bằng chứng data đã được giảm.

### 31.3. Gợi ý query và release

```text
1. Verify actor, tenant, metric purpose and allowed dimensions.
2. Read approved source projection or materialized dataset.
3. Deduplicate per verified shipment and policy version.
4. Compute numerator/denominator by approved time bucket.
5. Validate completeness, correction status and freshness.
6. Apply per-recipient privacy policy:
     - prevent raw IDs and arbitrary filters
     - assess small cells/overlapping releases
     - use approved suppression/coarsening or vetted DP if selected
7. Return a structured response with release status.
8. Log metadata-only event; no suppressed value in API/log.
9. Track lineage, data version, retention and source correction.
```

### 31.4. Câu hỏi phân tích

**Câu hỏi A:** Báo cáo có nhóm `eligible=1`; bạn ẩn ô đó, nhưng cho tải tổng tất cả vùng và số liệu từng vùng còn lại. Đã an toàn chưa?

**Trả lời định hướng:** Chưa chắc. Nếu các nhóm còn lại và tổng cho phép trừ để suy ra ô bị ẩn, cần complementary suppression hoặc thay cấp độ tổng hợp/release set.

**Câu hỏi B:** Một feature tên `count_orders_last_30_days` có phải là dữ liệu đã ẩn danh vì chỉ là số không?

**Trả lời định hướng:** Không nếu feature gắn với `customer_ref` hoặc device và phục vụ quyết định về người đó. Nó có thể là profiling/behavioral data, cần purpose, IAM, retention và subject-level lifecycle.

**Câu hỏi C:** Cùng một user đóng góp 50 orders; thêm Laplace noise theo sensitivity 1 có đạt user-level DP không?

**Trả lời định hướng:** Chưa. Cần xác định user-level adjacency và bound số contributions/sensitivity theo cá nhân, cộng với DP mechanism/accounting phù hợp.

**Câu hỏi D:** Có thể tính KPI rồi xóa raw events ngay không?

**Trả lời định hướng:** Có thể ở một số use case nếu không còn nghĩa vụ/purpose và có kế hoạch correction/dedup/quality. Nhưng cần biết late events, dispute/retention, ledger và backups; không có quy tắc xóa ngay giống nhau cho mọi nguồn.

### 31.5. Mẫu review output

```text
Product:
  weekly_delivery_on_time_v2

Purpose:
  Approved logistics performance monitoring

Grain:
  Tenant + region group + business week

Input minimization:
  Only shipment/event version/time/status/region fields
  No customer contact, free text, payment data or raw bodies

Correctness verification:
  Final delivery dedup
  Weighted numerator/denominator
  Late events and corrections
  Timezone and missing data semantics

Security verification:
  Trusted tenant scope before aggregation
  Dimension allowlist
  Safe export and cache isolation

Privacy verification:
  Small-cell tests
  Complementary suppression and overlapping query review
  Recipient-specific release policy
  DP only if a vetted mechanism/accountant is adopted

Lifecycle:
  Source, intermediate state, aggregate, exports and backups
  have separate owners/retention

Pending:
  Historical raw warehouse copies and vendor exports
  Extended query composition review
  Restore reconciliation under old policy versions

Conclusion:
  Scope-limited test evidence; no universal anonymization claim
```

## 32. Thực hành vận hành: checklist review một yêu cầu thay đổi

### 32.1. Thêm dimension mới

Một product manager muốn thêm `street_name` vào dashboard. Trước khi triển khai:

- Xác định mục đích quyết định có thực sự cần street-level?
- Xem classification và linkability.
- Ước lượng số groups, đặc biệt nhóm 1–vài người.
- Xem khả năng kết hợp với tuần, kênh, sản phẩm và filters khác.
- Kiểm tra quyền user/tenant có được thấy chi tiết?
- Kiểm tra complementary inference qua totals và view cũ.
- Xem query quota/DP budget nếu có.
- Chọn coarser area thay vì street nếu đủ.
- Cập nhật contract/version/tests/retention.
- Không bật bằng config flag trực tiếp trong production nếu chưa review.

### 32.2. Đổi cadence từ tuần sang thời gian thực

Một dashboard muốn cập nhật mỗi phút:

- Xác định decision có cần real-time không.
- Test differencing giữa các mốc liên tiếp.
- Kiểm tra release khi chỉ có một event mới.
- Kiểm tra out-of-order/late events và corrections.
- Xem truy cập public/partner và snapshots.
- Giới hạn export và query patterns.
- Cập nhật release policy và evidence, không reuse kết luận an toàn của weekly report.

### 32.3. Chuyển aggregate sang AI assistant

Một AI assistant được cấp công cụ `get_kpi`:

- API tool phải enforce quyền của actor thật, không dùng privileged backend vượt scope.
- Chỉ trả approved aggregates, không raw source rows.
- Không để prompt injection điều khiển `GROUP BY` hoặc raw SQL.
- Thông tin bị suppressed phải **không có trong tool result**.
- Output summary không được suy luận/quảng bá điều chưa được xác minh.
- Audit tool calls bằng safe metadata, có purpose và retention.
- Không đưa raw hidden counts vào LLM prompt rồi kỳ vọng model không tiết lộ.

### 32.4. Gửi báo cáo cho vendor

- Kiểm tra recipient identity và purpose.
- Chọn field/row projection.
- Xem small groups, rare categories, cross-tenant effects.
- Đánh giá format, file downloads, share links, onward sharing.
- Gắn retention/deletion/offboarding responsibilities.
- Ghi status/evidence và giới hạn khả năng thu hồi sau khi vendor tải.
- Không dùng nhãn “aggregate” làm giấy phép tự động để gửi đi.

### 32.5. Khôi phục một phiên bản cũ

Khi restore aggregate store/feature store từ backup:

- Xác định snapshot version và data classification lúc tạo.
- Reconcile source correction/deletion ledger.
- Reapply current tenant/access/release policy.
- Kiểm tra old raw staging/state và credentials.
- Rebuild cache/BI views theo policy hiện hành.
- Không mở dashboard trước khi privacy gates được kiểm chứng.
- Dọn bản restore tạm, audit result và residual gaps.

## 33. Sai lầm thường gặp về Aggregation

| Sai lầm | Vấn đề | Cách cải thiện |
|---|---|---|
| “GROUP BY nghĩa là đã anonymize.” | Có small cells/linkability | Privacy release review |
| “Chỉ COUNT là không có PII.” | Count theo subject/rare group vẫn nhạy cảm | Grain/recipient assessment |
| “Ẩn tên/email là đủ.” | Dimensions có thể tái nhận diện | Data minimization và coarsening |
| “Nhóm 10 là an toàn mọi trường hợp.” | Không có k phổ quát, homogeneity/outliers | Contextual risk assessment |
| “Cell nhỏ đã hidden bằng CSS.” | JSON/export vẫn chứa giá trị | Server-side suppression |
| “Chỉ ẩn cell nhỏ C.” | Total−others tiết lộ C | Complementary suppression |
| “Rate limit chặn mọi suy luận.” | Nhiều reports/accounts/copies | Query composition review |
| “Mỗi report riêng đều đủ nhóm nên chung cũng an toàn.” | Overlapping releases | Cross-report review |
| “Noise ngẫu nhiên là DP.” | Thiếu adjacency/sensitivity/accountant | Vetted DP mechanism |
| “DP epsilon có một mức mặc định an toàn.” | Tradeoff phụ thuộc context | Privacy-budget review |
| “Một user 50 events mà sensitivity=1.” | User-level DP sai | Contribution bounding |
| “Secure aggregation bảo vệ output khỏi inference.” | Chỉ có thể bảo vệ input visibility | Output privacy controls |
| “Sample 1% là anonymous.” | Individual raw records vẫn có | Purpose/identity assessment |
| “Encrypt aggregate nên share public được.” | Decryption/output vẫn có rủi ro | Access/release policy |
| “Bỏ raw columns sau warehouse ingest là đủ.” | Raw copies đã tạo | Minimize at source |
| “SELECT * an toàn vì fields sau sẽ bị bỏ.” | Schema drift copy thêm dữ liệu | Projection allowlist |
| “COUNT rows = COUNT shipments.” | Multiple attempts/duplicates | Define grain/dedup |
| “SUM after JOIN luôn đúng.” | Join fan-out nhân giá trị | Pre-aggregate đúng grain |
| “Average các tỷ lệ theo vùng.” | Denominator khác nhau | Ratio of sums |
| “Cộng daily distinct thành weekly distinct.” | Một user xuất hiện nhiều ngày | Correct unique semantics |
| “Average P95 thành P95 tổng.” | Percentile non-additive | Distribution/sketch method |
| “Null là zero.” | Sai semantic | Missing/zero distinction |
| “Delivery timestamp theo giờ ingest.” | Late events lệch kỳ | Event-time windows |
| “Streaming counts auto exactly-once.” | Retry/out-of-order | Dedup/idempotency/retractions |
| “KPI đã public thì không cần version.” | Correction và policy drift | Data/schema/release version |
| “AI feature có count nên public.” | Per-customer profile | Feature classification/IAM |
| “Dùng LLM để che PII trong raw table.” | Input model đã vượt purpose | Privacy gate before model |
| “Model train trên aggregate không thể memorise.” | Rare features/membership risk | Model privacy evaluation |
| “Xóa source thì aggregate tự thay đổi.” | Derived outputs/copies còn | Lineage/recompute |
| “Backup aggregate không thể chứa PII.” | State/feature refs có thể | Asset-specific classification |
| “Chỉ kiểm tra chart, không CSV.” | Export/tooltip/API bypass | Uniform release controls |
| “Partner chỉ thấy benchmarks nên không biết tenant khác.” | Small tenant groups | Tenant-level risk review |
| “API nhận arbitrary SQL để linh hoạt.” | Query/exfiltration/inference | Approved templates |
| “Suppressed coi như 0 cho đẹp.” | Sai số và metadata leak | Explicit status |
| “Trạng thái nguồn stale vẫn hiển thị số 0.” | Nhầm missing với zero | Freshness/completeness metadata |
| “Có owner của raw DB là đủ.” | Aggregate asset độc lập | Data product owner/retention |
| “Vài tests không thấy group 1 nghĩa hết rủi ro.” | Auxiliary data/composition chưa test | Coverage/evidence gaps |
| “Dữ liệu đã aggregation nên giữ vô hạn.” | Purpose/retention vẫn áp | Aggregate lifecycle |
| “Không có direct identifiers tức không phải dữ liệu cá nhân.” | Quasi-identifiers/behavioral data | Context-aware classification |

## 34. Checklist triển khai Aggregation

- [ ] Có purpose rõ ràng, người nhận và decision cần hỗ trợ.
- [ ] Xác định source assets, data categories và classification đầu vào.
- [ ] Không copy contact, address, free text, credential hay payment data ngoài necessity.
- [ ] Chỉ ingest field allowlist; chặn schema drift và `SELECT *` ngoài scope.
- [ ] Đã xác định grain, business key và dedup/version semantics.
- [ ] Dimensions được phê duyệt; không cho group theo direct identifiers tùy ý.
- [ ] Measures, numerator/denominator, null semantics và exclusion rules được định nghĩa.
- [ ] Không SUM sau JOIN fan-out ngoài ý muốn.
- [ ] Không average rates hoặc percentiles sai semantics.
- [ ] DISTINCT được tính ở đúng grain/time window.
- [ ] Event time, processing time, timezone và late-event policy rõ ràng.
- [ ] Streaming có idempotency, retractions và state/checkpoint lifecycle.
- [ ] Batch staging có IAM, encryption/TTL, cleanup và failure handling.
- [ ] Output materialization có atomic publish/version/quality checks.
- [ ] Data completeness/freshness khác zero/suppressed/not applicable.
- [ ] Tenant/object/purpose authorization áp **trước aggregation**, không chỉ trên UI.
- [ ] API query dimensions/filter values có allowlist, không cho arbitrary SQL.
- [ ] Cache keys, result scope, export và dashboard chia theo tenant/recipient/policy version.
- [ ] Output classification được review, không tự đặt PUBLIC vì chỉ có count.
- [ ] Đã đánh giá small-cell, singling out, linkability và auxiliary data.
- [ ] Đã đánh giá differencing giữa total/subgroups, filters và successive releases.
- [ ] Suppression có complementary review; suppressed không hiển thị thành zero.
- [ ] Rounding/noise không tự được gọi là formal differential privacy.
- [ ] Nếu dùng DP: protected unit, adjacency, contribution bounds, clipping, ε/δ, accountant, release policy và utility review đầy đủ.
- [ ] Nếu dùng secure aggregation: kiểm tra cả input confidentiality và output inference.
- [ ] Dashboard tooltip, drilldown, CSV/PDF/API/export đều áp cùng release gate.
- [ ] Không đưa hidden cell values vào client rồi chỉ ẩn bằng CSS.
- [ ] Metrics/logs không chứa raw subject filters, customer refs hoặc sensitive group keys.
- [ ] Release audit chỉ chứa actor/purpose/query template/status/policy version và metadata cần thiết.
- [ ] BI/ML feature stores phân biệt population aggregate với per-subject behavioral data.
- [ ] AI tool/LLM chỉ nhận approved projection đúng quyền; không bypass release qua prompt.
- [ ] Retention/correction/deletion và source lineage được xác định từ đầu.
- [ ] Contribution maps/subject keys ở restricted state có retention/IAM riêng.
- [ ] Aggregate backups/restore có deletion/access-policy reconciliation.
- [ ] Vendor/partner reports có recipient, purpose, export/copy lifecycle.
- [ ] Có tests cho duplicate events, wrong grain, nulls, rates, late data và backfill.
- [ ] Có tests cho wrong tenant, dynamic SQL, cache leakage và export bypass.
- [ ] Có tests cho small groups, overlapping reports, complementary suppression và time differences.
- [ ] Có tests cho DP contribution bounds/budget nếu sử dụng.
- [ ] Có tests cho AI features/LLM outputs không lộ suppressed content.
- [ ] Có owner, schema/data/policy version, approved source/sinks và residual risk.
- [ ] Bất kỳ dimension, recipient, cadence hoặc purpose mới đều qua change review.
- [ ] Không tuyên bố aggregation là ẩn danh hoặc tuân thủ mọi nghĩa vụ nếu không có evidence.

## 35. Tổng kết: tổng hợp có mục đích, công bố có kiểm soát

Hãy dùng sáu câu hỏi khi thiết kế **Aggregation**:

1. **Why:** Chỉ số này giải quyết quyết định nào và có quyền xử lý dữ liệu nguồn cho mục đích đó không?
2. **What:** Grain, dimensions, measures, thời gian và bản ghi nguồn **tối thiểu** là gì?
3. **Correctness:** Dedup, nulls, joins, weighted rates, distinct counts, late events và corrections đã được kiểm chứng chưa?
4. **Who and where:** Tenant, roles, recipients, BI/AI services và copies nào được phép tiếp cận?
5. **Privacy:** Có thể suy ngược từ small cells, totals, successive releases, filters, auxiliary data hoặc per-subject features không?
6. **Lifecycle and proof:** Có release policy, owner, audit, retention, deletion/recompute, kiểm thử và evidence với giới hạn rõ ràng không?

**Ghi nhớ:** **Aggregation là công cụ hữu ích để giảm dữ liệu cần dùng và chia sẻ trong analytics/AI, nhưng không tự biến dữ liệu thành anonymous.** Một thiết kế đáng tin bắt đầu bằng **purpose, field minimization, grain và semantics đúng**, xử lý **SQL/batch/stream/feature state** theo quyền và vòng đời riêng, rồi mới **kiểm soát việc công bố** bằng recipient-specific access, dimension allowlist, coarsening, suppression/differencing review và — khi phù hợp — differential privacy có accounting được xác minh. Đừng chỉ nhìn aggregate output: hãy đánh giá **raw source, intermediate state, query interface, AI features, exports, logs và backups**. Chỉ báo hoàn tất trong phạm vi **đã kiểm thử và có bằng chứng**, không dùng `GROUP BY` hoặc một ngưỡng nhóm như cam kết xóa hết nguy cơ suy luận.







