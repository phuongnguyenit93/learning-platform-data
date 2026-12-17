# Thiết kế lịch cập nhật theo phụ thuộc giữa nguồn, mô hình và báo cáo

## 1. Vì sao không nên chỉ đặt giờ refresh cho từng báo cáo?

Một hệ thống BI thường có nhiều lớp dữ liệu: nguồn nghiệp vụ, vùng tiếp nhận dữ liệu, bảng đã làm sạch, data mart, semantic model, extract hoặc dataset và dashboard. Nếu mỗi lớp được đặt lịch độc lập theo một giờ cố định, báo cáo có thể chạy trước khi dữ liệu nguồn hoàn tất, đọc nhầm phiên bản mô hình hoặc hiển thị số liệu của những thời điểm khác nhau.

Ví dụ, dashboard bán hàng chạy lúc 06:00 nhưng bảng đơn hàng mới nhất chỉ tải xong lúc 06:10. Dashboard vẫn có thể báo refresh thành công, nhưng dữ liệu chưa đủ. Đây là lỗi điều phối phụ thuộc, không phải lỗi công thức của dashboard.

Một lịch cập nhật tốt phải trả lời được:

- Dữ liệu nào cần có trước khi một tác vụ bắt đầu?
- Tác vụ nào có thể chạy song song?
- Khi nào một nguồn được xem là hoàn tất và đạt kiểm tra?
- Nếu nguồn đến trễ hoặc bước xử lý thất bại, các bước phía sau sẽ làm gì?
- Báo cáo phải mới đến thời điểm nào và ai nhận thông báo khi trễ?

Trong **BUSINESS_INTELLIGENCE**, báo cáo cần được cập nhật đúng nhịp để hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Cập nhật báo cáo**, tập trung thiết kế lịch theo phụ thuộc giữa nguồn, mô hình và báo cáo, kết hợp SLA độ mới dữ liệu, kiểm tra chất lượng, retry và giám sát.

Sau bài học, người học có thể:

1. Vẽ đồ thị phụ thuộc dữ liệu từ nguồn tới dashboard.
2. Phân biệt lịch theo giờ với kích hoạt theo sự kiện hoàn tất.
3. Xác định tác vụ có thể chạy song song và điểm cần chờ nhiều nhánh.
4. Thiết kế lịch hằng ngày và lịch cập nhật tăng dần.
5. Đặt SLA freshness và thời hạn hoàn thành báo cáo.
6. Xử lý retry, timeout, chạy lại và dữ liệu đến muộn.
7. Ngăn báo cáo phát hành từ mô hình chưa hoàn tất hoặc chưa đạt kiểm tra.
8. Theo dõi trạng thái, thời điểm dữ liệu và lịch sử chạy.

## 2. Phân lớp luồng cập nhật

Một luồng BI điển hình có thể gồm:

| Lớp | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| Nguồn nghiệp vụ | Ghi nhận sự kiện và giao dịch | ERP, CRM, hệ thống quảng cáo |
| Raw / landing | Tiếp nhận bản sao dữ liệu, giữ dấu thời gian tải | `raw.orders`, `raw.customers` |
| Staging | Chuẩn hóa kiểu dữ liệu, khóa và trạng thái | `stg_orders`, `stg_customers` |
| Data mart | Kết hợp và tổng hợp theo grain nghiệp vụ | `mart_sales_daily` |
| Semantic model | Định nghĩa dimension, measure và quan hệ | Power BI semantic model, LookML model |
| Dataset / extract / cache | Chuẩn bị dữ liệu phục vụ truy vấn và hiển thị | Power BI import dataset, Tableau extract, PDT |
| Báo cáo / dashboard | Trình bày chỉ số cho người dùng | Dashboard doanh thu ngày |

Không phải nền tảng nào cũng có đủ mọi lớp hoặc dùng cùng tên. Một số báo cáo truy vấn trực tiếp semantic model; một số dùng extract, import dataset hoặc cache. Khi thiết kế lịch, hãy mô tả đúng các tác vụ thực tế của hệ thống.

## 3. Mô hình phụ thuộc: tác vụ sau phải chờ dữ liệu trước

### 3.1. Đồ thị phụ thuộc (DAG)

Đồ thị phụ thuộc có hướng (DAG) biểu diễn tác vụ nào cần hoàn tất trước tác vụ nào. Mũi tên có nghĩa là tác vụ phía sau chỉ đủ điều kiện bắt đầu khi tác vụ đầu vào đã hoàn thành và vượt qua các điều kiện cần thiết.

Ví dụ báo cáo điều hành bán hàng hằng ngày:

```mermaid
flowchart TD
    A[ERP orders] --> E[Stage orders]
    B[CRM customers] --> F[Stage customers]
    C[Ads spend] --> G[Stage ads]
    D[Inventory] --> H[Stage inventory]
    E --> I[Sales mart]
    F --> I
    G --> I
    H --> I
    I --> J[Semantic model]
    J --> K[Dataset or extract]
    K --> L[Dashboard ready]
```

Bốn nhánh nguồn có thể được tiếp nhận và làm sạch song song. `Sales mart` là điểm hội tụ (fan-in): chỉ chạy sau khi cả bốn bảng staging đã hoàn tất, kiểm tra đạt và cùng thuộc một kỳ dữ liệu nhất quán.

### 3.2. Phụ thuộc dữ liệu khác phụ thuộc thời gian

Không nên hiểu “chạy lúc 05:00” đồng nghĩa “dữ liệu đã sẵn sàng”. Có hai loại điều kiện:

- **Điều kiện thời gian:** tác vụ không chạy trước giờ dự kiến, ví dụ sau 04:30.
- **Điều kiện dữ liệu:** tệp hoặc partition của kỳ cần xử lý đã đến, watermark đã vượt mốc yêu cầu, số dòng không bất thường và kiểm tra chất lượng đạt.

Một tác vụ có thể dùng cả hai điều kiện. Ví dụ, `Sales mart` chỉ được chạy sau 04:30 **và** khi orders, customers, ads, inventory của ngày D-1 đều có trạng thái `READY`.

### 3.3. Phân loại quan hệ phụ thuộc

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Sequential | Tác vụ B cần kết quả của A | Stage orders cần raw orders |
| Parallel | Các tác vụ độc lập có thể chạy đồng thời | Stage customers và stage ads |
| Fan-in | Một tác vụ chờ nhiều nhánh | Sales mart chờ bốn staging |
| Fan-out | Một kết quả phục vụ nhiều nhánh | Semantic model cấp dữ liệu cho nhiều dashboard |
| Conditional | Chỉ chạy khi điều kiện đúng | Chỉ refresh dashboard nếu mart có phiên bản mới |

Phụ thuộc nên dựa trên dữ liệu và trạng thái thực thi, không dựa vào việc một tác vụ “thường chạy xong trước” tác vụ khác.

## 4. Xác định SLA freshness và thời hạn hoàn thành

### 4.1. Phân biệt freshness và thời gian chạy

- **Freshness** cho biết dữ liệu mới nhất trong báo cáo phản ánh thời điểm nghiệp vụ nào.
- **Run duration** là thời gian tác vụ cần để hoàn tất.
- **Completion deadline** là hạn cuối báo cáo phải sẵn sàng.

Một dashboard refresh trong hai phút vẫn có thể stale nếu nguồn chưa cập nhật. Ngược lại, một tác vụ chạy 20 phút vẫn đáp ứng SLA nếu dữ liệu đã sẵn sàng trước thời hạn.

### 4.2. Ví dụ SLA

Giả sử báo cáo điều hành phải sẵn sàng trước 06:30 giờ `Asia/Ho_Chi_Minh` mỗi ngày:

| Thành phần | Cam kết |
| --- | --- |
| Orders ngày D-1 | Có dữ liệu cuối ngày trước 02:00 |
| Customers snapshot | Có trước 02:30 |
| Ads spend | Có trước 03:00 |
| Inventory snapshot | Có trước 03:30 |
| Data mart | Hoàn tất trước 04:45 |
| Semantic model | Hoàn tất trước 05:15 |
| Dataset / extract | Hoàn tất trước 05:50 |
| Dashboard | Sẵn sàng trước 06:30 |

Các mốc trên là ví dụ để thiết kế lịch, không phải cam kết của một nền tảng cụ thể. Khi áp dụng, cần đo thời gian chạy thực tế và thêm khoảng đệm cho biến động nguồn.

### 4.3. Chọn freshness theo nhu cầu quyết định

| Báo cáo | Nhịp cập nhật gợi ý | Câu hỏi nghiệp vụ |
| --- | --- | --- |
| Theo dõi đơn hàng trong ngày | 15–30 phút | Có đơn mới hoặc trạng thái thay đổi không? |
| Dashboard vận hành | Mỗi giờ | Tình hình trong ca hiện tại ra sao? |
| Báo cáo điều hành | Hằng ngày sau đóng sổ | Kết quả ngày trước là bao nhiêu? |
| Báo cáo tài chính | Theo kỳ đã đối soát | Số liệu kỳ đã khóa có thay đổi không? |

Không chọn nhịp nhanh nhất cho mọi báo cáo. Cập nhật quá thường xuyên có thể tăng tải nguồn, chi phí compute và cạnh tranh tài nguyên với tác vụ nghiệp vụ.

## 5. Thiết kế lịch cập nhật hằng ngày

### 5.1. Bảng lịch mẫu

Ví dụ lịch báo cáo ngày D-1, theo giờ `Asia/Ho_Chi_Minh`:

| Giờ dự kiến | Tác vụ | Phụ thuộc | Điều kiện hoàn tất |
| --- | --- | --- | --- |
| 02:00 | Nhận orders ngày D-1 | ERP close batch | File/partition đủ, watermark đạt |
| 02:30 | Nhận customers | CRM snapshot | Snapshot có ngày dữ liệu D-1 |
| 03:00 | Nhận ads spend | Ads export | Đủ tài khoản và ngày dữ liệu |
| 03:30 | Nhận inventory | Inventory snapshot | Có snapshot cuối ngày |
| Theo từng nguồn, deadline 03:45 | Stage orders/customers/ads/inventory | Từng nguồn tương ứng | Bắt đầu khi raw tương ứng sẵn sàng; kiểu dữ liệu, khóa và số dòng đạt |
| 04:30 | Build sales mart | Cả bốn staging | Grain và tổng kiểm soát đạt |
| 05:00 | Refresh semantic model | Sales mart | Model trỏ đúng phiên bản mart |
| 05:30 | Refresh dataset / extract | Semantic model | Refresh thành công và freshness đạt |
| 06:00 | Kiểm tra dashboard | Dataset / extract | KPI và timestamp được xác nhận |
| 06:30 | Công bố báo cáo | Các kiểm tra trước đó | Đạt SLA và trạng thái READY |

Giờ trong bảng là mốc mục tiêu. Trong orchestrator, nên dùng phụ thuộc hoàn tất để kích hoạt bước tiếp theo; giờ dự kiến dùng làm deadline và cảnh báo. Nếu staging ads xong lúc 03:10, không cần chờ tới 03:45 mới chạy chỉ vì đó là giờ trên bảng, miễn các điều kiện khác đã đạt.

### 5.2. Không cho tác vụ hội tụ đọc dữ liệu lệch kỳ

Sales mart không nên kết hợp orders ngày D-1 với customers snapshot ngày D-3 mà không có quy tắc cho phép. Mỗi nhánh cần mang metadata kỳ dữ liệu hoặc `business_date` / `snapshot_date`. Trước khi hội tụ, kiểm tra:

- Các partition thuộc đúng ngày hoặc kỳ báo cáo.
- Múi giờ và ranh giới ngày giống định nghĩa nghiệp vụ.
- Snapshot dimension phù hợp chính sách (snapshot cuối ngày hay phiên bản hiện tại).
- Watermark nguồn đã vượt mốc yêu cầu.

Nếu một nhánh chưa sẵn sàng, chờ, cảnh báo hoặc chuyển sang trạng thái degraded theo chính sách đã phê duyệt; không âm thầm trộn dữ liệu khác kỳ.

## 6. Lịch tăng dần cho báo cáo trong ngày

Không phải mọi cập nhật đều cần chạy full refresh. Với dữ liệu giao dịch lớn, có thể dùng incremental load theo watermark hoặc CDC.

### 6.1. Ví dụ luồng đơn hàng mỗi 15 phút

| Bước | Nhịp | Công việc |
| --- | --- | --- |
| Ingest | Mỗi 15 phút | Lấy sự kiện mới/thay đổi từ ERP |
| Stage | Khi ingest hoàn tất | Chuẩn hóa và kiểm tra khóa |
| Merge fact | Sau stage | Upsert theo order_id hoặc event key |
| Refresh model/cache | Sau merge | Làm mới phần dữ liệu bị ảnh hưởng |
| Dashboard | Theo SLA 30 phút | Đọc phiên bản mới nhất đã sẵn sàng |

Nếu nền tảng chỉ hỗ trợ refresh toàn bộ dataset, lịch phải tính đến thời gian và tài nguyên của full refresh. Không giả định mọi công cụ đều có cùng khả năng incremental refresh.

### 6.2. Watermark và cửa sổ dữ liệu

Watermark ghi nhận mốc dữ liệu đã xử lý thành công, ví dụ `last_successful_event_time`. Lần chạy tiếp theo đọc phần sau watermark và có thể lùi lại một khoảng an toàn để bắt các bản ghi đến muộn.

Ví dụ:

- Watermark thành công: 10:00.
- Cửa sổ overlap: 30 phút.
- Lần chạy mới đọc từ 09:30 tới thời điểm hiện tại.
- Dữ liệu được merge theo khóa ổn định để bản ghi overlap không bị nhân đôi.

Khoảng overlap cần phù hợp độ trễ thực tế. Nếu nguồn cho phép cập nhật bản ghi cũ sau nhiều ngày, cần chiến lược backfill hoặc quét lại partition; overlap 30 phút sẽ không đủ.

### 6.3. Idempotency

Một tác vụ idempotent có thể chạy lại cùng đầu vào mà không tạo bản ghi trùng hoặc cộng doanh thu hai lần. Có thể đạt được bằng:

- Upsert theo khóa nghiệp vụ ổn định.
- Thay thế partition của kỳ thay vì append mù quáng.
- Ghi run_id, source_batch_id và watermark để nhận diện đầu vào.
- Kiểm tra uniqueness và tổng kiểm soát sau merge.

Không dùng thao tác append lặp lại cho cùng một batch nếu không có cơ chế khử trùng.

## 7. Retry, timeout và dữ liệu đến trễ

### 7.1. Phân loại lỗi trước khi retry

| Loại lỗi | Ví dụ | Hành động |
| --- | --- | --- |
| Tạm thời | Mất kết nối ngắn, API rate limit | Retry có backoff |
| Nguồn chưa sẵn sàng | File chưa đến, partition chưa đóng | Chờ trong cửa sổ SLA rồi kiểm tra lại |
| Dữ liệu không hợp lệ | Khóa trùng, schema thay đổi ngoài dự kiến | Dừng nhánh, cảnh báo và xử lý dữ liệu |
| Lỗi cấu hình | Sai credential, sai tên bảng | Dừng retry tự động kéo dài, chuyển người phụ trách |
| Hết tài nguyên | Query timeout, hết quota | Điều chỉnh tài nguyên hoặc lịch, sau đó chạy lại có kiểm soát |

### 7.2. Chính sách retry

Ví dụ chính sách:

- Timeout tác vụ ingest: 15 phút.
- Tối đa 3 lần retry với backoff tăng dần.
- Sau lần cuối vẫn lỗi: đánh dấu `FAILED`, gửi cảnh báo và giữ các bước phụ thuộc ở trạng thái chờ.
- Không tạo một run mới song song cho cùng partition khi run cũ vẫn đang hoạt động.

Con số phải được điều chỉnh theo SLA, giới hạn API và thời gian chạy thực tế. Retry chỉ phù hợp với lỗi có khả năng tạm thời; dữ liệu sai hoặc schema không tương thích cần xử lý nguyên nhân.

### 7.3. Khi một nguồn đến trễ

Giả sử ads spend chưa có lúc 03:00:

1. Các nhánh orders, customers và inventory vẫn có thể hoàn tất.
2. Sales mart chờ ads vì ads là dependency bắt buộc trong định nghĩa báo cáo.
3. Orchestrator kiểm tra lại nguồn trong cửa sổ chờ đã quy định.
4. Nếu ads đến trước deadline, tiếp tục build mart và các bước sau.
5. Nếu quá deadline, đánh dấu báo cáo `DELAYED` hoặc phát hành bản `DEGRADED` chỉ khi chính sách nghiệp vụ cho phép và dashboard hiển thị rõ dữ liệu thiếu.
6. Khi ads đến, chạy bù partition và cập nhật lại báo cáo theo chính sách restatement.

Không được hiển thị dashboard như thể đã hoàn chỉnh nếu một nguồn bắt buộc bị thiếu.

## 8. Full refresh, incremental refresh và backfill

| Phương thức | Khi phù hợp | Điểm cần kiểm soát |
| --- | --- | --- |
| Full refresh | Bảng nhỏ, snapshot dimension, dữ liệu cần tái tính toàn bộ | Thời gian chạy, tải nguồn, tính nhất quán snapshot |
| Incremental refresh | Fact lớn, dữ liệu tăng theo thời gian | Partition, watermark, cập nhật bản ghi cũ |
| Backfill | Sửa dữ liệu lịch sử hoặc nạp bù kỳ lỗi | Phạm vi kỳ, tính idempotent, báo cáo phụ thuộc |

Backfill có thể làm thay đổi số liệu các kỳ đã phát hành. Cần xác định có phải phát hành lại dashboard, thông báo người dùng và ghi phiên bản dữ liệu hay không.

## 9. Ví dụ cấu hình dependency dạng khai báo

Đoạn dưới đây là **pseudo-YAML minh họa**, không phải cấu hình chạy trực tiếp cho một orchestrator cụ thể. Tên tác vụ, điều kiện và lịch cần chuyển sang cú pháp của nền tảng đang dùng.

```yaml
timezone: Asia/Ho_Chi_Minh

jobs:
  - id: ingest_orders
    schedule: "daily 02:00"
    output: raw.orders

  - id: ingest_customers
    schedule: "daily 02:30"
    output: raw.customers

  - id: ingest_ads
    schedule: "daily 03:00"
    output: raw.ads_spend

  - id: ingest_inventory
    schedule: "daily 03:30"
    output: raw.inventory

  - id: stage_orders
    depends_on: [ingest_orders]
    checks: [schema_valid, order_id_unique, watermark_ready]

  - id: stage_customers
    depends_on: [ingest_customers]
    checks: [schema_valid, customer_id_unique]

  - id: stage_ads
    depends_on: [ingest_ads]
    checks: [schema_valid, account_coverage]

  - id: stage_inventory
    depends_on: [ingest_inventory]
    checks: [schema_valid, snapshot_date_valid]

  - id: build_sales_mart
    depends_on:
      - stage_orders
      - stage_customers
      - stage_ads
      - stage_inventory
    checks: [period_aligned, row_count_in_range, totals_reconciled]

  - id: refresh_semantic_model
    depends_on: [build_sales_mart]

  - id: refresh_bi_dataset
    depends_on: [refresh_semantic_model]

  - id: validate_dashboard
    depends_on: [refresh_bi_dataset]
    checks: [freshness_ok, kpi_controls_pass]
```

Điểm quan trọng của cấu hình là `build_sales_mart` khai báo đủ bốn dependency. Nếu thiếu một nhánh, orchestrator vẫn có thể chạy mart quá sớm. `checks` là điều kiện chất lượng trước khi đánh dấu tác vụ thành công.

## 10. Giám sát trạng thái và độ mới dữ liệu

### 10.1. Trạng thái tác vụ

Nên thống nhất các trạng thái:

| Trạng thái | Ý nghĩa |
| --- | --- |
| PENDING | Đang chờ dependency hoặc lịch |
| RUNNING | Đang thực thi |
| SUCCEEDED | Hoàn tất và kiểm tra đạt |
| FAILED | Thất bại, cần xử lý |
| DELAYED | Chưa xong nhưng còn trong cửa sổ chờ |
| SKIPPED | Bị bỏ qua theo điều kiện đã định nghĩa |
| DEGRADED | Chạy với dữ liệu thiếu theo chính sách được phê duyệt |

Không đánh dấu `SUCCEEDED` chỉ vì câu lệnh SQL đã chạy xong. Tác vụ chỉ thành công khi output được ghi, kỳ dữ liệu đúng và các kiểm tra bắt buộc đạt.

### 10.2. Metadata cần lưu cho mỗi lần chạy

- `run_id` và tên tác vụ.
- Thời điểm bắt đầu, kết thúc và thời lượng.
- `business_date` hoặc partition được xử lý.
- Thời điểm dữ liệu nguồn mới nhất (`source_max_event_time`).
- Thời điểm tải mới nhất (`loaded_at`).
- Watermark trước và sau lần chạy.
- Số dòng đọc, thêm, cập nhật, loại bỏ.
- Kết quả kiểm tra chất lượng.
- Trạng thái, số lần retry và thông tin lỗi.

### 10.3. Cảnh báo theo SLA

Nên có cảnh báo khi:

- Nguồn chưa đến sau thời điểm dự kiến.
- Tác vụ vượt thời gian chạy bình thường hoặc gần deadline.
- Một dependency thất bại khiến nhiều báo cáo bị chặn.
- Freshness của dashboard vượt ngưỡng.
- Số dòng hoặc tổng KPI lệch khỏi khoảng kiểm soát.

Thông báo cần nêu tác vụ, kỳ dữ liệu, thời điểm lỗi, báo cáo bị ảnh hưởng và người phụ trách. Tránh gửi nhiều cảnh báo giống nhau cho cùng một sự cố dây chuyền; gom theo nguyên nhân gốc nếu có thể.

## 11. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Dashboard refresh thành công nhưng dữ liệu cũ | Báo cáo chạy trước khi nguồn hoặc mart hoàn tất | So source timestamp, watermark và dependency status |
| Mart có số liệu thiếu một nguồn | Fan-in chưa khai báo đủ dependency | Kiểm tra DAG và partition của từng nhánh |
| Báo cáo hôm nay có dữ liệu của hai ngày khác nhau | Các nhánh dùng snapshot hoặc business_date khác nhau | Đối chiếu metadata kỳ trên từng input |
| Một batch bị cộng hai lần sau retry | Tác vụ append không idempotent | Kiểm tra batch_id, khóa và logic merge |
| Refresh liên tục bị timeout | Tác vụ quá lớn hoặc nhiều job chạy đồng thời | Xem duration, query plan và concurrency |
| Dashboard trễ dù mart đã sẵn sàng | Semantic model, extract hoặc cache chưa refresh | Kiểm tra dependency sau mart |
| Số liệu tháng trước thay đổi | Backfill hoặc dữ liệu đến muộn | Xem run_id, snapshot và lịch sử restatement |
| Cảnh báo đến quá nhiều | Một lỗi gốc kích hoạt nhiều lỗi downstream | Gom cảnh báo theo root cause |
| Retry làm tăng tải hệ thống | Retry quá dày hoặc chạy trùng job | Dùng backoff, giới hạn retry và khóa theo partition |

## 12. Quy trình thiết kế và vận hành lịch cập nhật

1. Liệt kê báo cáo, người dùng và thời điểm cần có dữ liệu.
2. Xác định nguồn, trường thời gian, partition và tần suất cập nhật của từng nguồn.
3. Vẽ DAG từ ingest tới staging, mart, semantic model và dashboard.
4. Ghi rõ dependency bắt buộc, dependency tùy chọn và điều kiện quality gate.
5. Xác định nhánh có thể chạy song song và điểm hội tụ.
6. Chọn lịch theo giờ hoặc trigger theo sự kiện hoàn tất; dùng deadline để giám sát.
7. Đặt SLA freshness, completion deadline và khoảng đệm.
8. Thiết kế incremental load, watermark và idempotency nếu phù hợp.
9. Định nghĩa timeout, retry, backfill và chính sách dữ liệu degraded.
10. Lưu metadata lần chạy, thiết lập cảnh báo và người nhận.
11. Kiểm thử tình huống nguồn đến trễ, lỗi giữa luồng và chạy lại cùng partition.
12. Rà soát thời gian thực tế định kỳ để điều chỉnh lịch và tài nguyên.

## 13. Bài thực hành: thiết kế lịch cập nhật dashboard điều hành

**Tình huống:** dashboard bán hàng cần dữ liệu ngày D-1 và phải sẵn sàng trước 06:30 giờ `Asia/Ho_Chi_Minh`. Bốn nguồn là ERP orders, CRM customers, ads spend và inventory snapshot. Báo cáo chỉ được công bố khi cả bốn nhánh đã hoàn tất và kiểm tra đạt. Sau đó dữ liệu đi qua staging, sales mart, semantic model và dataset/extract.

**Yêu cầu:**

1. Vẽ DAG thể hiện bốn nhánh nguồn và các bước hội tụ.
2. Chỉ ra các tác vụ có thể chạy song song.
3. Đề xuất giờ nhận dữ liệu, giờ hoàn tất staging, mart, semantic model và dataset.
4. Xác định điều kiện dữ liệu sẵn sàng cho từng nguồn.
5. Đặt freshness SLA và completion deadline.
6. Mô tả hành động nếu ads spend đến trễ 30 phút.
7. Thiết kế retry và timeout cho lỗi kết nối tạm thời.
8. Giải thích cách chạy lại partition mà không cộng trùng doanh thu.
9. Xác định metadata và cảnh báo cần có khi dashboard chưa sẵn sàng.
10. Kiểm tra trường hợp một nhánh có business_date khác với ba nhánh còn lại.

### 13.1. Phần tự đối chiếu

- Bốn nhánh nguồn có thể ingest và stage song song nếu không phụ thuộc lẫn nhau.
- Sales mart phải chờ đủ orders, customers, ads và inventory đúng kỳ.
- Semantic model chỉ refresh sau khi mart hoàn tất và kiểm tra đạt.
- Dataset/extract chỉ refresh sau semantic model.
- Dashboard chỉ được công bố sau khi refresh và KPI/freshness checks đạt.
- Nếu ads đến trễ, các nhánh độc lập vẫn có thể hoàn tất; mart chờ trong cửa sổ SLA.
- Retry phải giới hạn số lần và có backoff; không chạy trùng partition.
- Upsert hoặc replace partition giúp chạy lại idempotent.
- Nếu một nhánh khác business_date, dừng hội tụ hoặc xử lý theo chính sách được phê duyệt; không âm thầm trộn kỳ.

**Ghi nhớ:** Lịch cập nhật phải phản ánh đồ thị phụ thuộc thật của dữ liệu. Tác vụ phía sau chỉ chạy khi đầu vào đúng kỳ, hoàn tất và đạt quality gate. Kết hợp lịch với trigger, SLA, watermark, idempotency, retry và giám sát để báo cáo vừa mới vừa đáng tin cậy.
