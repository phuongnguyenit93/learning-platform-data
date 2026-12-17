# Phân tích tác động bằng lineage và số liệu sử dụng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích cách kết hợp **data lineage** và **số liệu sử dụng (usage telemetry)** để đánh giá tác động của một thay đổi trong **hợp đồng dữ liệu (data contract)**.
2. Xác định **phạm vi ảnh hưởng (blast radius)** ở cấp dataset, cột, pipeline và sản phẩm dữ liệu, kể cả những người dùng không truy cập trực tiếp dataset nguồn.
3. Phân biệt “có quan hệ phụ thuộc” với “đã được sử dụng trong một khoảng thời gian quan sát”, đồng thời nhận ra giới hạn của cả hai tín hiệu.
4. Lập bảng ưu tiên thay đổi dựa trên mức độ tương thích, độ quan trọng nghiệp vụ, tần suất sử dụng, chủ sở hữu và mức tin cậy của bằng chứng.
5. Đề xuất kế hoạch phối hợp giữa bên cung cấp và bên tiêu thụ: thử nghiệm hợp đồng, thông báo, chuyển đổi, đo lường và ngừng hỗ trợ phiên bản cũ.

Bài học thuộc chương **Hợp đồng dữ liệu** của module **DATA_ENGINEERING**. Trong bối cảnh thiết kế kho dữ liệu/lakehouse và xây dựng pipeline batch hoặc streaming bằng dbt, Spark cùng các công cụ DataOps, hợp đồng dữ liệu xác định điều mà bên cung cấp cam kết. Lineage và telemetry giúp kiểm tra **ai có khả năng bị ảnh hưởng** và **ai đang thực sự tiêu thụ dữ liệu** trước khi thay đổi cam kết đó.

## 1. Hai loại tín hiệu bổ sung cho nhau

Giả sử đội nguồn chuẩn bị xóa hoặc đổi tên một cột đã công bố. Chỉ kiểm tra schema mới sẽ không trả lời được các câu hỏi:

- Những bảng, mô hình dbt, job Spark, dashboard, tác vụ xuất dữ liệu hoặc dịch vụ API nào phụ thuộc vào cột?
- Đường phụ thuộc nào chỉ tồn tại trong mã, đường nào đã thực sự xuất hiện trong lần chạy gần đây?
- Tài sản bị ảnh hưởng có được sử dụng hay không, tần suất thế nào, bởi ai và phục vụ quy trình quan trọng nào?
- Làm thế nào phát hiện người tiêu thụ không được ghi nhận trong lineage hoặc không phát telemetry?

Hai nguồn tín hiệu có vai trò khác nhau:

| Góc nhìn | Câu hỏi trả lời tốt | Nguồn thông tin thường gặp | Giới hạn |
| --- | --- | --- | --- |
| **Dataset lineage** | Tập dữ liệu nào phụ thuộc trực tiếp/gián tiếp vào dataset thay đổi? | DAG, catalog, mô hình dbt, lịch sử truy vấn | Có thể dư cạnh; chưa xác định cột bị ảnh hưởng |
| **Column lineage** | Cột đích hoặc logic lọc/ghép nào dùng cột sắp thay đổi? | SQL/compiled SQL, query plan, lineage extractor | SQL động, UDF, thao tác ngoài hệ thống dễ thiếu cạnh |
| **Run lineage** | Lần chạy nào đã đọc/ghi các dataset hoặc phân vùng liên quan? | Sự kiện job/run, OpenLineage integration, scheduler, log | Chỉ đầy đủ nếu run được instrument và nhận diện được bản dữ liệu |
| **Số liệu sử dụng** | Dataset/sản phẩm được đọc hoặc phục vụ người dùng bao nhiêu lần, gần đây nhất khi nào? | Query/audit log, BI analytics, API metrics, lịch chạy/job logs | Không nhìn thấy nguồn nằm ngoài phạm vi thu thập, truy cập qua cache hoặc tải bản sao |
| **Danh bạ consumer/owner** | Ai chịu trách nhiệm và mức quan trọng của mỗi phụ thuộc? | Catalog, ownership registry, SLA, hợp đồng giữa nhóm | Có thể thiếu hoặc đã cũ, cần xác nhận với chủ sở hữu |

**Lineage cho biết đường tác động tiềm năng; usage cho biết mức sử dụng đã quan sát được.** Không thể suy ra “không có ảnh hưởng” chỉ vì một trong hai nguồn thiếu dữ liệu. Ví dụ một job khóa sổ cuối năm có thể không chạy trong 30 ngày gần đây, nhưng vẫn là consumer quan trọng.

## 2. Tình huống: thay đổi cột của hợp đồng dữ liệu đơn hàng

Giả sử producer **Commerce Data** xuất bản dataset `prod.sales.orders` cho hệ thống downstream. Một hợp đồng giản lược, **chỉ để minh họa ý tưởng, không phải một chuẩn YAML bắt buộc**, như sau:

~~~yaml
dataset: prod.sales.orders
contract_version: "1.2"
owner: commerce-data
primary_key: [order_id]
fields:
  - name: order_id
    type: string
    nullable: false
  - name: completed_at
    type: timestamp
    timezone: UTC
    nullable: true
  - name: status
    type: string
    nullable: false
    allowed_values: [COMPLETED, CANCELLED, PENDING]
  - name: total_amount_vnd
    type: decimal(18, 2)
    nullable: false
    meaning: "Tổng giá trị đơn hàng tính bằng VND theo quy tắc v1.2"
quality:
  order_id_unique: true
  freshness_minutes: 30
compatibility:
  removal_requires_major_version: true
~~~

Hợp đồng thể hiện tên cột, kiểu, khả năng null, khóa, một số ràng buộc chất lượng và kỳ vọng độ mới dữ liệu. Trong hệ thống thật, cần bổ sung cách đo freshness, phạm vi dữ liệu được bảo đảm, ngữ nghĩa các trạng thái và quyền truy cập.

**Đề xuất thay đổi:** producer muốn đổi tên `total_amount_vnd` thành `order_amount_vnd`, giữ nguyên công thức tính và kiểu `DECIMAL(18,2)`. Ban đầu, nhóm kỹ thuật dự kiến xóa tên cũ ngay trong lần triển khai.

Về ngữ nghĩa, phép đổi tên có thể đơn giản; nhưng về **tương thích giao diện**, một consumer dùng `SELECT total_amount_vnd` sẽ lỗi khi cột cũ biến mất. Ngay cả consumer dùng `SELECT *` cũng có thể hỏng nếu dựa trên schema cố định, vị trí cột hoặc tên trường khi deserialize.

Trong ví dụ, đường phụ thuộc là:

~~~mermaid
flowchart LR
    S["source.order_events"] --> O["prod.sales.orders<br/>hợp đồng nguồn"]
    O --> ST["stg.orders<br/>dbt"]
    ST --> F["core.fct_orders<br/>dbt/Spark"]
    F --> M["mart.daily_revenue"]
    M --> BI["bi.revenue_dashboard"]
    F --> FIN["job.finance_export"]
    F --> ML["features.customer_ltv"]
    ST --> OPS["mart.order_status_metrics"]
    O -. "consumer cũ chưa xác minh" .-> LEG["bi.legacy_gmv"]
~~~

Ở cấp dataset, cả bốn nhánh báo cáo/tác vụ đều có khả năng phụ thuộc. Tuy nhiên, cần truy tiếp cấp cột:

| Tài sản downstream | Cột/logic thực sự sử dụng | Ảnh hưởng từ việc bỏ `total_amount_vnd` |
| --- | --- | --- |
| `core.fct_orders.order_amount_vnd` | Giá trị trực tiếp từ `stg.orders.total_amount_vnd` | **Có**: cần cập nhật biểu thức và kiểm thử |
| `mart.daily_revenue.revenue_vnd` | `SUM(core.fct_orders.order_amount_vnd)`; lọc `status` | **Có, gián tiếp**: qua cột trung gian |
| `job.finance_export` | Cột tiền từ `core.fct_orders` | **Có**: có thể lỗi export hoặc lệch schema file |
| `features.customer_ltv` | Tổng tiền theo khách hàng từ fact | **Có**: có thể lỗi tính feature hoặc trì hoãn pipeline |
| `mart.order_status_metrics` | Chỉ dùng `order_id`, `status` và thời gian | **Chưa thấy phụ thuộc cột tiền**: vẫn kiểm tra vì cùng schema nguồn |
| `bi.legacy_gmv` | Chưa thu thập được SQL | **Chưa biết**: phải xác minh thủ công |

Bảng trên là kết quả **giả định** của việc kiểm tra metadata, chưa đại diện cho một hệ thống sản xuất nào. Một cạnh dataset chỉ cho thấy phụ thuộc ở mức dataset; không chứng minh consumer sử dụng chính cột đang đổi. Ngược lại, việc chưa tìm thấy cạnh cột không đủ để loại trừ tác động nếu độ phủ lineage chưa đầy đủ.

## 3. Tìm phạm vi ảnh hưởng theo đúng độ chi tiết

### 3.1. Định nghĩa thay đổi trước khi truy lineage

Phân tích tác động phải mô tả chính xác **điều gì thay đổi**:

| Thay đổi hợp đồng | Rủi ro chính | Ví dụ |
| --- | --- | --- |
| Đổi tên/xóa trường | Consumer không tìm thấy cột/field | `total_amount_vnd` bị xóa |
| Đổi kiểu hoặc precision/scale | Parse lỗi, mất chính xác, overflow, thay đổi so sánh | `DECIMAL(18,2) → STRING` |
| Đổi ngữ nghĩa dù giữ schema | Pipeline vẫn chạy nhưng chỉ tiêu sai | Tổng tiền trước giảm giá thành sau giảm giá |
| Thay đổi nullability/ràng buộc | Giả định `NOT NULL`, uniqueness hoặc validation bị vi phạm | `order_id` có thể null |
| Đổi khóa, phân vùng hoặc định dạng | `JOIN`, upsert, dedup, incremental và đường đọc hỏng | Đổi khóa từ `order_id` sang cặp khóa |
| Đổi tần suất/freshness/SLA | Consumer trễ dữ liệu dù schema không đổi | Hạn 30 phút thành 4 giờ |
| Đổi quyền truy cập hoặc nơi công bố | Job/API không đọc được dataset | Thay namespace/ACL |

Một thay đổi có vẻ **không làm vỡ schema** vẫn có thể gây hại. Thêm cột nullable thường tương thích với consumer chọn cột tường minh, nhưng có thể ảnh hưởng `SELECT *`, schema strict hoặc hệ thống tiêu thụ positional fields. Do đó tương thích là thuộc tính của **cặp producer–consumer và cách dùng**, không chỉ là nhãn chung của thay đổi.

### 3.2. Duyệt đồ thị từ điểm thay đổi

Quy trình xác định blast radius:

1. Xác định dataset/field tại **điểm thay đổi**, tên/phiên bản hợp đồng hiện tại và phiên bản dự kiến.
2. Truy tất cả **downstream descendants** trong đồ thị dataset lineage, gồm nhiều chặng: `orders → fact → mart → dashboard`.
3. Chuyển sang column lineage để tìm đường **dẫn xuất giá trị** hoặc **phụ thuộc điều kiện** từ trường thay đổi; ghi rõ loại quan hệ.
4. Kết hợp run lineage hoặc query history để kiểm tra những cạnh nào đã xuất hiện khi thực thi, với run/commit nào.
5. Gắn consumer owner, SLA, telemetry và độ tin cậy metadata lên mỗi đầu ra.
6. Tạo danh sách **đã xác nhận bị ảnh hưởng**, **có thể bị ảnh hưởng** và **cần xác minh**.

Có thể mô hình hóa một cạnh lineage ở dạng:

~~~text
source_asset | source_column   | target_asset       | target_column  | relation
-------------|-----------------|--------------------|----------------|-----------
prod.sales.orders | total_amount_vnd | stg.orders       | total_amount_vnd | VALUE
stg.orders  | total_amount_vnd | core.fct_orders    | order_amount_vnd  | VALUE
core.fct_orders | order_amount_vnd | mart.daily_revenue | revenue_vnd   | AGGREGATE
core.fct_orders | status       | mart.daily_revenue | revenue_vnd    | FILTER
~~~

Cột `relation` giúp không nhầm `FILTER` với phép dẫn xuất trực tiếp. Với thay đổi schema, cả mã dùng cột trong `SELECT` lẫn `WHERE`, `JOIN`, `GROUP BY` hoặc macro đều có thể hỏng; phân tích không nên giới hạn vào biểu thức tạo cột đầu ra.

**Rủi ro quan trọng:** extractor có thể không đọc được SQL động, UDF trong Spark, code đọc bảng qua JDBC, truy vấn BI được sinh lúc chạy hoặc một file CSV đã được sao chép sang hệ thống ngoài. Trước khi xóa cột, cần đối chiếu catalog với các nguồn ngoài đồ thị: query log, API/file export, registry consumer và chủ sở hữu sản phẩm.

### 3.3. Phân biệt phụ thuộc thiết kế và phụ thuộc đã quan sát

- **Lineage tĩnh:** được suy từ DAG/dbt manifest/SQL, mô tả đường dữ liệu được khai báo hoặc có thể chạy. Có thể bao gồm job lâu không chạy.
- **Lineage khi chạy:** được quan sát trong job/run cụ thể, cho biết nguồn/đích đã sử dụng, đôi khi có phiên bản hoặc partition. Có thể bỏ sót job chưa chạy trong cửa sổ quan sát.
- **Telemetry tiêu thụ:** ghi nhận các lượt đọc, lần chạy job, dashboard view, API calls hoặc truy cập file. Đây là **sự kiện sử dụng**, không nhất thiết nói được toàn bộ logic phụ thuộc.

Vì vậy không nên chọn một nguồn làm chân lý duy nhất. Cạnh chỉ xuất hiện trong DAG vẫn phải được xem xét nếu consumer có lịch chạy dài; một lượt đọc thực tế không có lineage lại là tín hiệu cần điều tra độ phủ metadata.

## 4. Đo mức sử dụng để ưu tiên thay đổi

### 4.1. Những chỉ số cần thu thập

Đối với từng asset/consumer downstream, cân nhắc các chỉ số:

| Chỉ số | Diễn giải | Lưu ý |
| --- | --- | --- |
| `successful_reads_30d` | Số sự kiện đọc thành công trong 30 ngày | Một query có thể tạo nhiều lần đọc; cần thống nhất định nghĩa sự kiện |
| `distinct_consumers_30d` | Số consumer/service được nhận diện duy nhất | Service account chia sẻ có thể gộp nhiều người dùng |
| `last_observed_use` | Thời điểm quan sát được sự kiện sử dụng gần nhất | “Chưa quan sát” khác “chưa bao giờ sử dụng” |
| `scheduled_executions_30d` | Số lần chạy scheduler/job thực tế | Một job chạy ít nhưng có thể rất quan trọng |
| `dashboard_views_30d` | Lượt xem báo cáo trong BI | View có cache, không tương đương query warehouse |
| `api_requests_30d` | Lượt gọi API dữ liệu | Có thể không đọc warehouse ở mỗi request |
| `freshness/error/SLA` | Mức cam kết và tín hiệu vận hành | Độ quan trọng không thể suy duy nhất từ tần suất |
| `owner / business_criticality` | Đầu mối chịu trách nhiệm và hậu quả nếu sai | Cần xác nhận từ bên tiêu thụ |

Ví dụ, bảng dưới đây mô tả **số liệu giả định** trong cửa sổ 30 ngày `[2026-11-01, 2026-12-01)` (theo UTC, gồm 01/11 tới hết 30/11):

| Consumer | Loại sự kiện | Số sự kiện thành công | Lần dùng cuối trong tháng | Mức độ quan trọng đã khai báo | Quan hệ cột |
| --- | --- | ---: | --- | --- | --- |
| `bi.revenue_dashboard` | Dashboard views | 260 | 2026-11-30 | Cao: họp doanh thu hằng ngày | Có |
| `job.finance_export` | Job executions | 30 | 2026-11-30 | Rất cao: xuất số liệu tài chính | Có |
| `features.customer_ltv` | Feature build runs | 4 | 2026-11-24 | Cao: phục vụ phân tích khách hàng | Có |
| `mart.order_status_metrics` | Warehouse query events | 120 | 2026-11-30 | Trung bình: theo dõi vận hành | Không thấy phụ thuộc cột tiền |
| `bi.legacy_gmv` | Chưa có telemetry đáng tin cậy | Không xác định | Không xác định | Chưa xác minh owner | Không rõ |

**Không cộng 260 + 30 + 4 + 120 thành “414 người dùng” hoặc “414 lượt đọc dataset”**: các đơn vị đo khác nhau. Cũng không coi `bi.legacy_gmv` là 0 lượt sử dụng; ở đây nghĩa là chưa thu thập được nguồn đo đáng tin cậy.

Cửa sổ sử dụng cần đủ dài cho chu kỳ thực tế: dashboard hằng ngày có thể phù hợp 30 ngày, nhưng hệ thống quyết toán quý/năm cần tối thiểu qua một chu kỳ nghiệp vụ, cộng với xác minh owner. Một pipeline bị tạm dừng trong tháng vừa qua vẫn có thể là dependency hợp lệ.

### 4.2. Ví dụ truy vấn telemetry theo dataset

Giả sử nền tảng có bảng sự kiện chuẩn hóa `telemetry.asset_reads` với `asset_name`, `consumer_id`, `principal_id`, `event_time`, `result` và mỗi dòng biểu diễn **một sự kiện đọc** đã được định nghĩa nhất quán. Truy vấn SQL sau chỉ đếm các sự kiện mà **nguồn telemetry này quan sát được**:

~~~sql
SELECT
    consumer_id,
    COUNT(*) AS successful_reads_30d,
    COUNT(DISTINCT principal_id) AS distinct_principals_30d,
    MAX(event_time) AS last_observed_read
FROM telemetry.asset_reads
WHERE asset_name = 'mart.daily_revenue'
  AND event_time >= TIMESTAMP '2026-11-01 00:00:00'
  AND event_time <  TIMESTAMP '2026-12-01 00:00:00'
  AND result = 'SUCCESS'
GROUP BY consumer_id
ORDER BY successful_reads_30d DESC;
~~~

Đây là SQL minh họa trên một schema telemetry **giả định**, không phải câu lệnh áp dụng trực tiếp cho mọi warehouse. Một số nền tảng chỉ lưu audit query ở mức câu SQL, không có sự kiện đọc riêng; cần chuyển đổi query log thành sự kiện theo định nghĩa rõ ràng. Các truy vấn chạy qua cache, file export, workload ngoài cluster hoặc công cụ không bật logging có thể không xuất hiện.

Truy vấn trên chỉ trả về consumer **có sự kiện**. Để đánh giá consumer “0 lượt”, phải **LEFT JOIN với danh sách consumer đã đăng ký** và xác minh nguồn quan sát có bao phủ consumer đó. Không tìm thấy dòng trong bảng event không đủ chứng minh consumer không còn tồn tại.

### 4.3. Độ phủ là một chỉ số riêng

Ví dụ trong năm consumer đã đăng ký ở bảng trên, có bốn consumer có một nguồn telemetry được kiểm chứng, một consumer chưa có nguồn đáng tin cậy. Có thể báo **độ phủ telemetry = 4/5 = 80% trong phạm vi năm consumer đã đăng ký**.

Không được gọi con số 80% là “80% toàn bộ consumer của hệ thống”, vì những consumer chưa được đăng ký có thể nằm ngoài mẫu số. Để lượng hóa tin cậy, nên theo dõi thêm: tỷ lệ dataset có owner, tỷ lệ run phát lineage event, tỷ lệ job có liên kết input/output và thời gian trễ của log.

## 5. Kết hợp hai nguồn tín hiệu thành danh sách tác động

Bảng phân loại giúp nhóm tránh quyết định chỉ theo lượt dùng:

| Kết quả lineage | Tín hiệu sử dụng | Cách xử lý |
| --- | --- | --- |
| Xác nhận phụ thuộc cột | Có sử dụng gần đây | Ưu tiên phối hợp, sửa và kiểm thử consumer |
| Xác nhận phụ thuộc cột | Chưa thấy sử dụng trong cửa sổ | Hỏi owner, kiểm tra lịch theo tháng/quý/năm và phạm vi telemetry |
| Chỉ có phụ thuộc dataset | Có sử dụng | Kiểm tra SQL/schema cụ thể, xác định có đọc cột bị đổi không |
| Không thấy cạnh lineage | Có sự kiện đọc/consumer đã khai báo | Điều tra lineage thiếu, truy vấn động, cache hoặc bản sao |
| Không có cạnh và không có sự kiện | Chưa rõ độ phủ | **Chưa thể kết luận an toàn**; xác minh nguồn dữ liệu và owner |
| Đã chứng minh không phụ thuộc cột | Có sử dụng dataset | Xem xét ảnh hưởng từ `SELECT *`, schema strict, ACL/SLA; nếu đều không liên quan thì đánh dấu không bị tác động |

Trong tình huống ví dụ, ba consumer có quan hệ cột rõ ràng và hoạt động thật (`bi.revenue_dashboard`, `job.finance_export`, `features.customer_ltv`) cần kế hoạch chuyển đổi. `mart.order_status_metrics` không có quan hệ với cột tiền nhưng vẫn cần xác minh schema binding. `bi.legacy_gmv` phải nằm trong **danh sách chưa xác minh**, không tự biến mất khỏi phạm vi vì thiếu usage.

### 5.1. Đánh giá tác động theo hậu quả và bằng chứng

Một bản ghi đánh giá nên có các trường:

~~~text
consumer_id
owner
impacted_asset / impacted_column
dependency_path
dependency_type (VALUE / FILTER / JOIN / SCHEMA / UNKNOWN)
lineage_source_and_confidence
usage_metric / unit / observation_window / telemetry_coverage
last_observed_use
business_criticality / SLA
expected_failure_mode
mitigation
owner_acknowledgment
validation_status
planned_cutover_date
~~~

Đừng áp một công thức “số lượt sử dụng × số cạnh lineage” rồi coi điểm số là rủi ro thực. Một job xuất báo cáo pháp lý chỉ chạy một lần mỗi năm có thể nghiêm trọng hơn dashboard thử nghiệm có hàng nghìn lượt xem.

Một thứ tự ưu tiên thực dụng cho ví dụ:

1. **Rất cao:** `job.finance_export` vì tác động tới quy trình tài chính và có đường phụ thuộc cột đã xác nhận; cần owner phê duyệt kế hoạch.
2. **Cao:** `bi.revenue_dashboard` vì sử dụng thường xuyên, hiển thị số liệu cho nhiều người; cần regression test kết quả và hiển thị.
3. **Cao hoặc trung bình tùy SLA:** `features.customer_ltv` dù chỉ có 4 lần chạy; xác minh lịch build tiếp theo và tác động tới dữ liệu/ML hạ nguồn.
4. **Cần xác minh:** `bi.legacy_gmv` vì không rõ code/owner và không có telemetry.
5. **Có khả năng không bị ảnh hưởng:** `mart.order_status_metrics` sau khi xác nhận không dùng trường đổi tên và không bị ràng buộc schema nghiêm ngặt.

Mức ưu tiên phải được điều chỉnh khi có thông tin mới từ chủ sở hữu, không chỉ từ số liệu tự động.

## 6. Từ phân tích tác động đến kế hoạch thay đổi hợp đồng

Trong đa số hệ thống có consumer độc lập, xóa cột cũ tức thì là **breaking change**. Cách triển khai an toàn hơn là **mở rộng → chuyển đổi → ngừng hỗ trợ**.

### Giai đoạn A — Mở rộng tương thích

Producer bổ sung cột `order_amount_vnd` trong khi vẫn cung cấp `total_amount_vnd`, đảm bảo hai cột cùng giá trị và cùng ngữ nghĩa trong giai đoạn chuyển tiếp. Nếu dùng bảng vật lý, cần quyết định cách sinh cột mới (view, biểu thức, ghi song song) sao cho không làm sai dữ liệu. Không âm thầm đổi ý nghĩa tổng tiền.

Ví dụ định nghĩa tương thích bằng một view logic:

~~~sql
SELECT
    order_id,
    completed_at,
    status,
    total_amount_vnd,
    total_amount_vnd AS order_amount_vnd
FROM prod.sales.orders_storage;
~~~

Đây là **logic SELECT minh họa** cho một view phiên bản chuyển tiếp; không phải câu lệnh thay thế bất kỳ hợp đồng đã công bố nào. Nếu muốn giữ song song hai tên trong cùng dataset `prod.sales.orders`, view/bảng công bố thực tế phải ánh xạ về dữ liệu nguồn và có quy trình triển khai riêng.

Kiểm tra tính tương đương:

~~~sql
SELECT COUNT(*) AS mismatched_rows
FROM prod.sales.orders
WHERE
       total_amount_vnd <> order_amount_vnd
    OR (total_amount_vnd IS NULL AND order_amount_vnd IS NOT NULL)
    OR (total_amount_vnd IS NOT NULL AND order_amount_vnd IS NULL);
~~~

Trong ví dụ hợp đồng, hai cột đều không nullable; điều kiện null ở trên vẫn hữu ích để phát hiện vi phạm trong giai đoạn chuyển tiếp. Kỳ vọng `mismatched_rows = 0` với cùng tập bản ghi. Đồng thời kiểm tra uniqueness, precision, freshness và tổng tiền theo ngày.

### Giai đoạn B — Chuyển đổi consumer

Với mỗi consumer đã xác nhận hoặc nghi ngờ bị ảnh hưởng:

- Gửi **change proposal** nêu field cũ/mới, lý do, ngữ nghĩa, phiên bản hợp đồng, thời hạn chuyển đổi và hướng rollback.
- Giao người phụ trách, tạo việc sửa SQL/model/dbt source, code Spark, schema deserializer, dashboard hoặc API mapping.
- Chạy **contract tests** và **consumer-driven contract tests** với schema mới; chạy regression test trên dữ liệu mẫu và dữ liệu đã chuẩn hóa để đối chiếu kết quả nghiệp vụ.
- Theo dõi usage của **cả tên cũ lẫn tên mới** khi có thể; kiểm tra event/run thật sau khi cập nhật, tránh chỉ dựa vào việc merge code.
- Lấy xác nhận từ owner của consumer quan trọng; với consumer chưa rõ owner, xử lý như rủi ro mở cho đến khi xác minh hoặc có quyết định rủi ro được ghi nhận.

Nếu dùng versioning, có thể công bố contract `v2.0` chứa trường mới và giữ `v1.2` trong thời gian chuyển đổi. Cách version thực tế phụ thuộc cơ chế publish: hai view, hai schema, hai topic hoặc adapter. Không coi việc tăng version trong YAML là đủ để mọi consumer tự động chuyển đổi.

### Giai đoạn C — Ngừng tên cũ có kiểm soát

Chỉ lên lịch xóa `total_amount_vnd` khi:

1. Consumer quan trọng đã vượt qua kiểm thử với phiên bản mới và xác nhận cutover.
2. Telemetry quan sát đủ cửa sổ liên quan cho thấy tên cũ không còn được đọc **trong phạm vi giám sát xác định**.
3. Những consumer dùng theo chu kỳ dài đã được xác minh bằng owner, lịch và thử nghiệm; telemetry không ghi nhận chưa phải bằng chứng an toàn.
4. Có phương án rollback hoặc khôi phục khả dụng và tiêu chí dừng triển khai nếu phát hiện consumer lỗi.
5. Kết quả thử nghiệm môi trường tương đương và kế hoạch thông báo phù hợp quy trình quản trị thay đổi.

Sau cutover, dùng run lineage, chất lượng dữ liệu và giám sát lỗi để nhận diện job lỗi schema, dashboard rỗng, độ mới dữ liệu giảm hoặc tổng số liệu lệch. Nếu cần rollback, phải biết giới hạn tương thích và liệu consumer đã viết theo schema mới có hoạt động lại với phiên bản cũ không.

## 7. Ứng dụng với dbt, Spark và DataOps

### dbt

- Dùng dependency giữa `source()`, `ref()` và mô hình trong manifest để xây đồ thị dataset/model.
- Kết hợp compiled SQL hoặc công cụ lineage cấp cột để tìm chỗ dùng `total_amount_vnd` (gồm macro, điều kiện lọc/ghép).
- Dùng test cho schema, nullability, uniqueness, accepted values, độ mới và phép đối chiếu số liệu; chỉ dựa vào `ref()` không xác nhận mọi cột sẽ tương thích.
- Xem artifact của đúng lần chạy và query history để biết mô hình nào đã chạy sau thay đổi.

### Spark và lakehouse

- Kiểm tra code DataFrame/SQL, UDF, bảng đọc/ghi, schema enforcement/evolution và các thao tác streaming/incremental.
- Kết hợp job event với table snapshot/commit, partition và checkpoint để phân biệt dependency trên giấy với job thực sự đọc/ghi dữ liệu.
- Với stream, chú ý consumer schema registry, khả năng đọc thông điệp cũ, compatibility mode và dữ liệu còn tồn trong topic; không giả định tăng schema version bảo đảm tương thích với mọi consumer.
- Với bảng Delta/Iceberg/Hudi, phiên bản/snapshot giúp thử nghiệm và rollback theo khả năng của nền tảng, nhưng retention và migration schema phải được kiểm tra riêng.

### DataOps và giám sát

Một luồng kiểm tra tự động có thể vận hành như sau:

~~~mermaid
flowchart TD
    P["Đề xuất đổi data contract"] --> DIFF["So sánh schema + semantics + SLO"]
    DIFF --> LIN["Truy downstream lineage"]
    LIN --> USE["Ghép usage + owner + độ phủ"]
    USE --> R["Đánh giá rủi ro từng consumer"]
    R --> T["Contract tests + thử nghiệm tương thích"]
    T --> D{"Đạt tiêu chí cutover?"}
    D -- "Chưa" --> M["Giữ phiên bản cũ, bổ sung bằng chứng"]
    M --> USE
    D -- "Đạt" --> C["Triển khai, theo dõi run/usage/errors"]
    C --> E["Đánh giá hậu triển khai và deprecation"]
~~~

Các chỉ số DataOps đáng theo dõi gồm số consumer được xác minh/tổng consumer đã đăng ký, số owner đã xác nhận, số run lỗi do schema, số truy vấn tên cũ còn quan sát được, tỷ lệ contract tests đạt, độ mới và chất lượng đầu ra hạ nguồn.

Cần hạn chế quyền xem telemetry theo nguyên tắc cần biết; các log có thể chứa định danh người dùng và câu SQL có dữ liệu nhạy cảm. Hạn chế lưu nguyên văn query có bí mật, kiểm soát retention và truy cập theo chính sách hệ thống.

## 8. Bài tập tình huống

**Đề bài:** Producer muốn xóa `total_amount_vnd` sau khi đã phát hành `order_amount_vnd` trong 14 ngày. Nhóm vận hành có báo cáo rằng `job.finance_export` đã chạy thành công 14 lần bằng schema mới, `bi.revenue_dashboard` có 120 views trong 14 ngày, `features.customer_ltv` chưa chạy vì lịch đầu tháng, `mart.order_status_metrics` đang chạy bình thường, còn `bi.legacy_gmv` chưa rõ owner. Lineage xác nhận ba consumer đầu tiên có đường phụ thuộc tới cột tiền; không tìm được SQL của `bi.legacy_gmv`.

Hãy giải quyết:

1. Consumer nào cần kiểm tra trước khi xóa cột? Vì sao số lượt dùng không đủ để xếp hạng rủi ro?
2. Có thể kết luận `features.customer_ltv` đã tương thích chỉ vì không phát hiện lỗi trong 14 ngày không?
3. Đề xuất ít nhất bốn bằng chứng cần có để quyết định xóa tên cũ.
4. Nếu telemetry không ghi nhận `bi.legacy_gmv`, nên đánh dấu “không sử dụng”, “chưa xác minh” hay “an toàn để xóa”?
5. Kể tên một chỉ số hậu triển khai giúp phát hiện lỗi mà dashboard views không phát hiện được.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Ưu tiên `job.finance_export` vì nghiệp vụ tài chính, `bi.revenue_dashboard` vì dữ liệu công bố thường xuyên, `features.customer_ltv` vì chu kỳ tháng có thể chưa được kiểm tra, và `bi.legacy_gmv` vì thiếu thông tin. Không kết luận dựa vào số lượt dùng từ các loại telemetry không cùng đơn vị.
2. **Không.** Cần chạy thử hoặc chờ đúng chu kỳ, xác nhận code/schema mới và kiểm tra kết quả.
3. Ví dụ: báo cáo lineage xuống từng consumer; kết quả contract/regression tests; run/usage sau cutover và độ phủ nguồn đo; owner acknowledgment; kế hoạch rollback; xác nhận consumer theo lịch dài; chất lượng và freshness hạ nguồn.
4. **Chưa xác minh** vì thiếu owner và thiếu nguồn quan sát đáng tin cậy.
5. Số job thất bại do lỗi schema, số lần xuất file tài chính thất bại, SLA freshness, số trường null bất thường hoặc sai lệch doanh thu trước/sau thay đổi.

</details>

## 9. Checklist hoàn tất phân tích tác động

| Câu hỏi cần trả lời | Trạng thái đạt yêu cầu |
| --- | --- |
| Đã mô tả rõ field, schema/semantics, SLA và phiên bản trước–sau? | Có tài liệu thay đổi |
| Đã duyệt đầy đủ downstream qua nhiều chặng? | Có đồ thị và danh sách consumer |
| Đã kiểm tra cấp cột cùng điều kiện `JOIN`, `WHERE`, `GROUP BY`, schema binding? | Có hoặc nêu giới hạn |
| Có phân biệt lineage tĩnh và các run thực sự quan sát? | Có |
| Đã thống nhất cửa sổ, định nghĩa và đơn vị đo usage? | Có |
| Có danh sách consumer không có telemetry/không có owner? | Có, đánh dấu UNKNOWN |
| Đã đánh giá criticality, lịch chạy dài, độ phủ và mức chắc chắn? | Có |
| Producer và consumer quan trọng có contract tests/regression tests? | Có |
| Đã ghi nhận kế hoạch phiên bản, chuyển đổi, thông báo, rollback? | Có |
| Đã định nghĩa điều kiện cắt tên cũ và giám sát sau triển khai? | Có |

**Ghi nhớ:** Phân tích tác động một thay đổi data contract cần **lineage để tìm đường phụ thuộc**, **usage telemetry để hiểu hành vi quan sát được** và **thông tin sở hữu/nghiệp vụ để đánh giá hậu quả**. Không có sự kiện dùng không đồng nghĩa không có consumer; không thấy cạnh lineage không chứng minh không phụ thuộc. Quyết định an toàn dựa trên bằng chứng rõ nguồn, kiểm thử tương thích và sự xác nhận của những bên chịu ảnh hưởng.

