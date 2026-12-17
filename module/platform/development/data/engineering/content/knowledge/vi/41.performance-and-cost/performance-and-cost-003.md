# Tối ưu partition, clustering và thống kê theo kiểu truy vấn

Hai bảng cùng có một tỷ bản ghi không nhất thiết có hiệu năng giống nhau. Nếu dashboard hằng ngày chỉ đọc bảy ngày gần nhất nhưng dữ liệu nằm trong một tập file lớn không tổ chức theo ngày, engine có thể phải quét phần lớn lịch sử. Ngược lại, chia bảng thành hàng triệu partition theo `customer_id` có thể tạo ra quá nhiều file và metadata, khiến truy vấn còn chậm hơn. **Partition, clustering và thống kê** chỉ có giá trị khi được lựa chọn dựa trên **kiểu truy vấn thực tế**, phân phối dữ liệu, cơ chế của engine và chi phí duy trì.

Bài học thuộc chương **Hiệu năng và chi phí** trong module **DATA_ENGINEERING**. Nội dung áp dụng cho kho dữ liệu và lakehouse, dữ liệu batch/streaming, xử lý bằng Spark, mô hình dbt, orchestration và các hoạt động DataOps như đo hiệu năng, kiểm tra chất lượng, lineage và quản trị chi phí. Tên hệ thống, cấu hình và số liệu ví dụ dưới đây phục vụ học tập; chức năng vật lý cụ thể khác nhau giữa Spark SQL, các table format lakehouse, BigQuery, Snowflake và những warehouse khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **partitioning dữ liệu trên storage**, **phân vùng thực thi Spark**, **clustering/sorting**, **data skipping** và **thống kê cho optimizer**.
2. Phân tích workload từ bộ lọc, phép join, nhóm dữ liệu, độ chọn lọc, lịch cập nhật, tần suất truy vấn và cam kết thời gian.
3. Chọn partition key, độ hạt, clustering key và chiến lược cập nhật thống kê phù hợp với kiểu truy vấn.
4. Đọc `EXPLAIN`/query profile để kiểm chứng partition pruning, bytes scanned, shuffle, skew và tính hiệu quả của query plan.
5. Tính lợi ích lý thuyết của việc giảm dữ liệu quét, đồng thời ước lượng chi phí tổ chức lại file, maintenance và rủi ro do file nhỏ.
6. Đề xuất quy trình benchmark, rollout, rollback và kiểm soát chất lượng khi thay đổi bố trí dữ liệu.

## 2. Bắt đầu bằng workload, không bắt đầu bằng lệnh tối ưu

Một bảng có thể phục vụ hàng trăm truy vấn khác nhau. Khi thiết kế bố trí vật lý, phải xác định **truy vấn có giá trị và tần suất cao nhất**, không tối ưu theo một ví dụ thuận tiện.

### 2.1. Hồ sơ một nhóm truy vấn

| Thuộc tính workload | Câu hỏi cần thu thập | Vì sao quan trọng? |
|---|---|---|
| Bộ lọc (predicate) | Thường lọc theo ngày, khu vực, khách hàng, trạng thái hay kết hợp? | Gợi ý khả năng partition pruning và data skipping |
| Độ chọn lọc | Một bộ lọc giữ lại khoảng bao nhiêu phần trăm dòng/file? | Quyết định liệu việc bố trí theo cột đó có giảm quét đủ lớn |
| Khoảng truy vấn | Bảy ngày gần nhất, cả năm hay dữ liệu toàn lịch sử? | Chọn độ hạt thời gian và retention |
| Join và group by | Join theo `order_id` hay `customer_id`, aggregate theo ngày/khu vực? | Gợi ý shuffle, skew, layout và thống kê optimizer |
| Kiểu truy cập | Scan phân tích lớn, point lookup hay dashboard tổng hợp? | Một bố trí không nhất thiết tối ưu cho mọi kiểu |
| Tần suất và cạnh tranh | Truy vấn chạy 5 lần/ngày hay 500 lần/giờ? | Đánh giá lợi ích tích lũy và chi phí cơ hội |
| Thay đổi dữ liệu | Append hằng giờ, upsert, delete, late events, backfill? | Quyết định chi phí ghi và bảo trì layout |
| SLO/chi phí | P95 thời gian chạy, deadline, giới hạn compute hoặc ngân sách? | Chọn mục tiêu cần đạt thay vì tối ưu vô hạn |

Một khảo sát thực tế cần dựa trên query history, các mô hình dbt downstream, dashboard, lịch orchestration và dữ liệu giám sát. Tránh dùng một truy vấn thử nghiệm đơn lẻ để thay đổi cả bảng production.

Ví dụ ba mẫu truy vấn đối với dữ liệu đơn hàng:

```sql
-- A. Dashboard doanh thu 7 ngày, theo vùng.
SELECT order_date, region, SUM(net_amount) AS revenue
FROM gold.orders
WHERE order_date >= DATE '2026-12-01'
  AND order_date <  DATE '2026-12-08'
  AND region = 'south'
GROUP BY order_date, region;

-- B. Phân tích hành vi của một khách hàng trong 90 ngày.
SELECT order_id, order_date, net_amount, order_status
FROM gold.orders
WHERE customer_id = 'C-1001'
  AND order_date >= DATE '2026-09-02'
  AND order_date <  DATE '2026-12-01';

-- C. Tổng hợp toàn bộ lịch sử để tính chỉ tiêu năm.
SELECT EXTRACT(YEAR FROM order_date) AS year, SUM(net_amount)
FROM gold.orders
GROUP BY EXTRACT(YEAR FROM order_date);
```

Truy vấn **A** hưởng lợi khi giảm các partition ngày ngoài khoảng cần đọc; bố trí dữ liệu theo `region` có thể giúp skip thêm file. Truy vấn **B** cần tra cứu theo `customer_id`, nên clustering theo khách hàng có thể đáng xem xét nếu chạy thường xuyên. Truy vấn **C** không có điều kiện lọc thời gian; partition theo ngày gần như không giảm phạm vi lịch sử cần đọc, dù vẫn có ích cho bảo trì và incremental processing.

### 2.2. Tránh dùng trung bình che workload quan trọng

Nếu 90% truy vấn nhanh trong 1 giây nhưng các job Gold quan trọng mất 25 phút vào giờ cao điểm, cải thiện thời gian trung bình có thể không giúp đáp ứng SLO. Hãy xem **p50, p95/p99, bytes scanned, queue time, chi phí mỗi lần chạy và tần suất** theo nhóm truy vấn. Phân biệt thời gian đợi compute với thời gian thực thi query; partition/clustering không sửa trực tiếp vấn đề warehouse bị xếp hàng lâu vì thiếu capacity.

## 3. Bốn cơ chế khác nhau thường bị gọi chung là “partition”

| Cơ chế | Tác động | Ví dụ | Điều không nên nhầm |
|---|---|---|---|
| **Storage partitioning** | Phân nhóm dữ liệu vật lý/logic theo giá trị partition, thường giúp bỏ qua phân vùng không liên quan | `order_date=2026-12-01` trong lakehouse; time partition của warehouse | Không tự bảo đảm mỗi partition chỉ có một file, cũng không đồng nghĩa dữ liệu đã sort |
| **Clustering / sort / layout** | Đặt các hàng có giá trị cột gần nhau trong các file/block để tăng khả năng skip hoặc locality | Gom các `customer_id` gần nhau trong một số file | Cơ chế và cách duy trì khác nhau theo engine; không mặc định là chỉ mục B-tree |
| **Execution partitions trong Spark** | Chia dữ liệu thành các task để xử lý song song, có thể phát sinh shuffle | `repartition(96, "order_date")` | Không đồng nghĩa bảng đích có đúng 96 storage partition |
| **Statistics / optimizer metadata** | Cung cấp kích thước, số dòng, phân phối hoặc đặc trưng cột giúp optimizer chọn plan | Số hàng, NDV, min/max, histogram nếu được hỗ trợ | Thống kê sai không làm dữ liệu sai, nhưng có thể khiến optimizer chọn plan tệ |

**Data skipping** là cơ chế tránh đọc file, block, micro-partition hoặc row group nhờ metadata về giá trị; có thể dựa trên clustering/sort và thống kê min/max ở mức file. **Partition pruning** loại bỏ các partition dựa trên điều kiện lọc. Hai cơ chế thường phối hợp nhưng không đồng nghĩa. **Predicate pushdown** đẩy điều kiện xuống reader/storage, giúp giảm dữ liệu phải chuyển tới engine, cũng là một khái niệm riêng.

```mermaid
flowchart TD
    Q["SQL với bộ lọc và join"] --> O["Optimizer + catalog/table statistics"]
    O --> P["Partition pruning: bỏ kỳ/vùng không cần"]
    P --> S["File/block skipping nhờ layout + metadata"]
    S --> R["Reader: predicate/column pushdown nếu hỗ trợ"]
    R --> E["Spark/warehouse execution: task, shuffle, aggregation"]
    E --> V["Kết quả + query profile + chi phí"]
    V -. "feedback benchmark" .-> O
```

Không phải engine nào cũng có mọi giai đoạn hoặc cùng thứ tự vật lý. Sơ đồ mô tả ý tưởng tối ưu hóa: muốn hiểu đã bỏ qua dữ liệu ở đâu, phải xem **plan và số liệu thực thi** của engine đang dùng.

## 4. Thiết kế storage partition theo kiểu truy vấn

### 4.1. Khi nào partition theo ngày phù hợp?

Giả sử bảng giao dịch có khoảng 18 tháng lịch sử, được nạp hằng ngày và phần lớn dashboard chỉ đọc 7–30 ngày gần nhất. `order_date` là ứng viên partition key tốt vì:

- Nhiều truy vấn có điều kiện ngày rõ ràng, nên các partition ngoài khoảng thời gian có thể bị loại bỏ.
- Tác vụ ingest và backfill thường xử lý theo kỳ/ngày; có thể thay thế hoặc đối soát các ngày cụ thể.
- Retention và maintenance thường có ranh giới theo thời gian.

Nhưng nếu một ngày chỉ có vài trăm dòng hoặc tổng dữ liệu vài MB, tạo 365 partition/năm là quá nhỏ. Khi đó partition theo **tháng** hoặc để bảng không partition rồi dựa vào clustering có thể hợp lý hơn. Tương tự, bảng lớn đến mức một ngày chứa hàng trăm GB và truy vấn thường chỉ lấy một giờ có thể cần độ hạt khác nếu engine hỗ trợ và chi phí metadata cho phép.

### 4.2. Độ hạt: cân bằng dữ liệu quét và metadata

| Độ hạt | Ưu điểm | Rủi ro |
|---|---|---|
| Theo **năm** | Ít partition, metadata thấp | Truy vấn theo ngày vẫn quét nhiều dữ liệu dư |
| Theo **tháng** | Cân bằng cho bảng vừa/nhỏ | Bộ lọc vài ngày có thể vẫn đọc cả tháng |
| Theo **ngày** | Hợp với nạp dữ liệu và dashboard ngày | Dễ tạo partition nhỏ nếu lượng dữ liệu thấp hoặc quá nhiều vùng |
| Theo **giờ** | Tốt khi dữ liệu cực lớn, có truy vấn theo giờ | Số partition tăng nhanh, late events và maintenance phức tạp |
| Theo nhiều cột như ngày + vùng | Có thể giảm quét khi thường lọc cả hai | Nhân số partition, gây nhiều thư mục/file nhỏ |

Không có “kích thước partition chuẩn” cho mọi engine. Cần xem phân phối kích thước thực, số file/partition, thời gian lập kế hoạch, khả năng pruning và thời gian thực thi. Một khóa có cardinality cực cao như `order_id` thường **không thích hợp làm directory partition** cho bảng phân tích lớn vì dễ tạo nhiều partition một hoặc vài dòng, dù lại là ứng viên cho clustering/lookup trong một số hệ thống.

### 4.3. Pruning phụ thuộc cách viết bộ lọc

Ví dụ bảng đã partition theo cột `order_date` kiểu `DATE`:

```sql
-- Thường thuận lợi cho partition pruning.
SELECT SUM(net_amount)
FROM gold.orders
WHERE order_date >= DATE '2026-12-01'
  AND order_date <  DATE '2026-12-08';

-- Có nguy cơ khó tận dụng partition key hơn.
SELECT SUM(net_amount)
FROM gold.orders
WHERE EXTRACT(YEAR FROM order_date) = 2026;
```

Một số optimizer **có thể** biến đổi hoặc suy luận predicate để vẫn prune; một số thì không. Vì vậy, ưu tiên bộ lọc trên partition key phù hợp với engine và **xác nhận bằng `EXPLAIN`/bytes scanned** thay vì cho rằng cứ dùng hàm trên cột là chắc chắn không prune.

Với timestamp, cần định nghĩa rõ timezone và ranh giới ngày:

- Nếu sự kiện chứa `event_time_utc`, `order_date` phải được suy ra theo **ngày UTC** hoặc **ngày kinh doanh địa phương** đúng data contract.
- Chuyển timezone khi dựng partition nhưng dùng mốc UTC trong truy vấn có thể làm bỏ sót sự kiện gần nửa đêm.
- Late-arriving events có thể ghi vào partition cũ; pipeline maintenance và kiểm tra chất lượng phải tính đến việc cập nhật lại kỳ lịch sử.

### 4.4. Partition theo thời gian không phải lúc nào cũng là ngày sự kiện

`ingestion_date` và `event_date` giải quyết những câu hỏi khác nhau:

| Key | Phù hợp | Rủi ro |
|---|---|---|
| `event_date` | Truy vấn báo cáo theo ngày xảy ra sự kiện | Sự kiện đến muộn khiến dữ liệu ghi vào partition cũ; cần hỗ trợ update/rewrite |
| `ingestion_date` | Giám sát, replay, kiểm toán dữ liệu theo ngày nạp | Báo cáo theo event time có thể quét nhiều ngày ingest |
| `business_date` | Ngày kế toán/kinh doanh được định nghĩa bởi domain | Phải xử lý timezone, kỳ khóa sổ, thay đổi quy tắc nghiệp vụ |

Chọn key theo **consumer và phép đối soát bắt buộc**. Khi cần truy vết cả hai trục, có thể lưu nhiều cột nhưng chỉ partition theo một trục có lợi ích tổng thể tốt nhất, hoặc thiết kế các sản phẩm dữ liệu khác nhau nếu có lý do rõ ràng.

## 5. Clustering, sorting và data skipping

**Clustering** cố gắng làm các giá trị gần nhau xuất hiện ở những vùng lưu trữ gần nhau, để một truy vấn có điều kiện lọc chỉ phải đọc một phần file/block/micro-partition. Ví dụ dữ liệu đã partition theo ngày nhưng mỗi ngày chứa đơn của hàng triệu khách hàng. Nếu truy vấn thường lọc `customer_id`, bố trí các hàng cùng khách hàng gần nhau **trong phạm vi ngày** có thể giảm số file cần đọc.

### 5.1. Chọn clustering key theo tính chất truy vấn

| Mẫu truy vấn chính | Key cần cân nhắc | Phải kiểm tra |
|---|---|---|
| Lọc chính xác `customer_id` trong khoảng ngày | `customer_id` sau partition theo ngày | Giá trị phân tán ra bao nhiêu file? Có quá nhiều cập nhật? |
| Lọc `region` và tổng hợp theo ngày | `region`, đôi khi kèm khóa thứ hai | Region có quá ít giá trị? Một vài region có bị lệch dữ liệu? |
| Lọc khoảng `order_amount` | Clustering/sort theo `order_amount` nếu thường dùng | Truy vấn thường giữ tỷ lệ dòng bao nhiêu? Chi phí duy trì thứ tự? |
| Lọc theo nhiều chiều khác nhau | Layout đa chiều hoặc tối ưu riêng theo nhóm truy vấn nếu engine hỗ trợ | Chi phí tối ưu và lợi ích thực trên toàn workload |
| Scan cả bảng không có predicate | Clustering thường ít giúp giảm bytes quét | Column pruning, materialized aggregates, compute, query design có thể quan trọng hơn |

**Cardinality cao không tự khiến một cột phù hợp hoặc không phù hợp để clustering.** Với directory partition, cardinality cao thường làm số partition bùng nổ. Nhưng với clustering/file skipping, cột có độ chọn lọc cao và được lọc thường xuyên có thể tạo lợi ích lớn nếu engine tận dụng metadata và layout.

### 5.2. Số lượng và thứ tự clustering key

Thêm nhiều key không phải lúc nào cũng tốt hơn. Khi sort theo cặp `(customer_id, order_date)`, thứ tự ưu tiên có thể ảnh hưởng locality cho các truy vấn chỉ lọc key đầu. Một số engine dùng layout đa chiều nên tính chất khác sort đơn giản. Cần đánh giá:

1. Tần suất của **bộ lọc đơn** và **bộ lọc kết hợp**.
2. Độ chọn lọc, độ lệch (*skew*), tỷ lệ `NULL` và giá trị tập trung.
3. Khả năng skipping trên mức file/block mà engine thực sự dùng.
4. Chi phí viết lại dữ liệu sau append/upsert/backfill và khi cột clustering thay đổi.
5. Lợi ích với những query quan trọng so với tác động tới ingest SLA.

Ví dụ cột `order_status` chỉ có hai giá trị và 99% bản ghi là `completed`. Clustering theo riêng cột này có thể không mang lại nhiều lợi ích cho truy vấn lọc `completed`; hiệu quả còn phụ thuộc kích thước file, cách tổ chức và các điều kiện khác. Độ chọn lọc thực tế phải đo, không suy từ số giá trị khác nhau.

### 5.3. Phân biệt cơ chế theo nền tảng

- **Parquet/ORC và lakehouse:** metadata ở mức file/row group cùng bố trí vật lý có thể cho phép bỏ qua vùng dữ liệu không phù hợp. Các table format như Delta Lake/Iceberg/Hudi có công cụ tổ chức và metadata riêng; hỗ trợ clustering, sort, rewrite hay data skipping phụ thuộc engine và phiên bản.
- **Warehouse dạng micro-partition:** một số nền tảng tự quản lý đơn vị lưu trữ và metadata; người dùng chọn clustering key hoặc cơ chế tương đương thay vì tạo thư mục `key=value` thủ công.
- **Warehouse có partition + clustering:** có thể dùng partition theo ngày rồi cluster theo một số cột trong mỗi partition, nhưng giới hạn key, cú pháp, cơ chế bảo trì và cách tính chi phí tùy sản phẩm.
- **Spark `sortWithinPartitions`, `repartition`:** đây là thao tác thực thi/DataFrame; không tự chứng minh table format đích đã có layout ổn định hoặc feature clustering tự động. Phải xét writer, chế độ ghi và file sinh ra.

Các từ như **Z-order**, **liquid clustering**, **sort order**, **automatic clustering** hay **clustered table** không phải những chức năng thay thế trực tiếp nhau trên mọi hệ thống. Chỉ dùng lệnh cấu hình và maintenance đã được hỗ trợ bởi engine, table format và runtime của dự án.

## 6. Thống kê dữ liệu giúp optimizer quyết định gì?

Optimizer chọn thứ tự join, join strategy, ước tính lượng dữ liệu, phân bổ tài nguyên và đôi khi quyết định các phương án thực thi dựa trên **thống kê**. Khi dữ liệu tăng nhanh hoặc thay đổi phân phối, thống kê cũ có thể khiến plan không còn phù hợp.

| Loại thống kê | Ví dụ | Quyết định có thể hưởng lợi |
|---|---|---|
| **Table statistics** | Số dòng, số byte, kích thước trung bình | Ước lượng chi phí scan/join |
| **Column statistics** | Min/max, số `NULL`, số giá trị khác nhau (NDV), độ dài | Ước lượng selectivity, filter và join cardinality |
| **Histogram/distribution** | Phân bố giá trị theo bucket nếu được hỗ trợ | Xử lý cột lệch phân phối, ước lượng range predicate |
| **Partition statistics** | Kích thước/số dòng từng partition | Chọn phạm vi scan và ước lượng sau pruning |
| **File/block metadata** | Min/max và số dòng ở file hoặc row group | Data skipping ở storage layer |
| **Runtime statistics** | Shuffle bytes, partition sizes, observed cardinality | Adaptive query execution hoặc tối ưu sau khi đã thấy dữ liệu |

**Phân biệt:** catalog/column statistics dành cho cost-based optimizer có thể được thu thập bằng lệnh riêng; file min/max phục vụ skipping có thể được ghi tự động trong quá trình tạo file. Cập nhật thống kê bảng chưa chắc tự sắp xếp lại file; compaction/sort cũng chưa chắc tự cập nhật mọi histogram catalog.

### 6.1. Ví dụ thống kê cũ dẫn tới join plan kém

Giả sử optimizer tin bảng `dim_customers` chỉ có **50.000** dòng nên chọn broadcast join; thực tế bảng tăng lên **50 triệu** dòng sau backfill. Khi đó broadcast có thể quá lớn, tạo áp lực bộ nhớ. Sau khi cập nhật statistics và phân tích query plan, engine có thể chọn chiến lược join khác phù hợp hơn.

Ngược lại, kích thước thống kê lớn không phải lý do tuyệt đối để cấm broadcast: cột được chọn, filter predicate, ngưỡng, tài nguyên cluster và khả năng runtime AQE đều ảnh hưởng. Không nên tối ưu join bằng cách ép một hint cố định cho mọi lần chạy khi dữ liệu biến động mạnh.

### 6.2. Thu thập statistics trong Spark SQL

Ví dụ cú pháp thường gặp ở Spark SQL đối với các loại bảng/catalog hỗ trợ:

```sql
-- Thu thập thống kê cấp bảng.
ANALYZE TABLE analytics.orders COMPUTE STATISTICS;

-- Thu thập thống kê cho cột dùng trong lọc và join.
ANALYZE TABLE analytics.orders
COMPUTE STATISTICS FOR COLUMNS customer_id, region, order_status;

-- Kiểm tra kế hoạch truy vấn; biểu diễn phụ thuộc phiên bản.
EXPLAIN FORMATTED
SELECT SUM(net_amount)
FROM analytics.orders
WHERE order_date >= DATE '2026-12-01'
  AND order_date <  DATE '2026-12-08';
```

**Điều kiện áp dụng:** hỗ trợ `ANALYZE TABLE`, `FOR COLUMNS`, nguồn statistics và cách cập nhật có thể khác theo catalog, table format, quyền, runtime và phiên bản. Có bảng hoặc nguồn external không hỗ trợ đầy đủ. Những lệnh trên là ví dụ Spark SQL, không phải cú pháp chung cho BigQuery/Snowflake; trước khi dùng production phải kiểm tra tài liệu/capability đúng phiên bản. Thu thập column stats có thể đọc nhiều dữ liệu và phát sinh chi phí đáng kể; lên lịch theo biến động thực tế và thời điểm thấp tải.

### 6.3. Khi nào statistics cần làm mới?

- Sau backfill hoặc ingest làm **quy mô bảng tăng mạnh**.
- Sau thay đổi lớn về **phân phối key**, tỷ lệ `NULL`, số giá trị phân biệt hoặc dữ liệu mới tập trung vào một vùng.
- Sau chuyển bố trí file, compaction, đổi table format/materialization khi engine yêu cầu cập nhật.
- Khi query plan bất ngờ thay đổi hoặc ước lượng cardinality chênh xa thực tế.
- Theo lịch phù hợp với biến động dữ liệu và chi phí thống kê, đặc biệt cho bảng lớn.

Không bắt buộc phải chạy thống kê đầy đủ **sau mọi micro-batch**. Một số engine có stats tự động hoặc incremental, nhưng phạm vi và độ chính xác cần kiểm tra. Định nghĩa tín hiệu kiểm soát *stats staleness*: lượng dữ liệu thay đổi kể từ lần phân tích, thời gian kể từ lần cập nhật và chênh lệch estimate–actual ở các query trọng yếu.

## 7. Spark: storage partition khác shuffle partition

Đây là lỗi tối ưu phổ biến. Một bảng được lưu theo `order_date` không có nghĩa Spark sẽ thực thi đúng một task cho mỗi ngày. Khi truy vấn có join/aggregation, Spark có thể trao đổi dữ liệu qua shuffle, tạo tập execution partition mới.

```python
from pyspark.sql import functions as F

orders = (
    raw_orders
    .withColumn("order_date", F.to_date(F.col("event_time_utc")))
)

# Chỉ minh họa hành vi layout cho batch đã kiểm soát.
(orders
    .repartition(48, "order_date")
    .write
    .mode("append")
    .format("parquet")
    .partitionBy("order_date")
    .save("s3://example-lake/silver/orders/"))
```

Ví dụ này cho thấy:

- `repartition(48, "order_date")` tạo **48 execution partitions** bằng shuffle theo ngày ở lần thực thi đó; nó không tạo đúng 48 giá trị `order_date` trên storage.
- `partitionBy("order_date")` tạo layout đầu ra phân nhóm theo giá trị ngày khi ghi bằng writer hỗ trợ; số thư mục/partition logic tùy số ngày có trong dữ liệu.
- `mode("append")` **không tự idempotent**: chạy lại cùng batch có thể thêm file trùng. Pipeline production cần chiến lược merge/overwrite partition có kiểm soát hoặc commit và dedupe phù hợp với table format.
- Hàm `to_date` trên timestamp sử dụng ngữ nghĩa timezone theo session/runtime; ở ví dụ này phải xác nhận timestamp đã được diễn giải đúng UTC, hoặc chuẩn hóa ngày kinh doanh trước khi ghi.
- Đường dẫn `s3://example-lake/...` chỉ là ví dụ; không trỏ tới tài nguyên thật và chưa khai báo schema, IAM, encryption, transaction hay data quality.

### 7.1. Skew và số execution partitions

Nếu 70% dòng thuộc một ngày vì lỗi dữ liệu hoặc backfill lệch, `repartition(48, "order_date")` có thể dồn hầu hết dữ liệu vào một shuffle partition do băm cùng khóa, làm một task lâu bất thường. Tăng từ 48 lên 200 **không giải quyết** skew khi một giá trị key vẫn nằm trong một partition.

Đo phân phối `task duration`, input/shuffle bytes, spill và số dòng theo key; cân nhắc dùng khóa phân bố tốt hơn ở giai đoạn shuffle, salting có kiểm soát hoặc thay cách write. Với bảng partition theo ngày, có thể xử lý từng ngày/batch riêng hoặc cân đối task theo tiêu chí khác trước khi writer tạo file; phải benchmark vì nhiều writer thay đổi thứ tự và số lượng file.

### 7.2. Adaptive Query Execution (AQE) và hiệu năng join

Spark AQE có thể dựa vào dữ liệu quan sát lúc runtime để điều chỉnh một số quyết định thực thi như gộp shuffle partitions, chọn join strategy hoặc xử lý skew nếu phiên bản/cấu hình hỗ trợ. Tuy nhiên, AQE:

- Không thay thế data contract hoặc dữ liệu đầu vào đúng.
- Không tự bảo đảm tối ưu nếu thống kê thiếu, nguồn skew cực đoan hoặc sink bị quá tải.
- Không biến một partition key storage yếu thành tối ưu cho mọi truy vấn.
- Cần kiểm tra plan **sau khi thực thi**, không chỉ plan ban đầu, để biết optimizer đã thay đổi gì.

**Cột join** và **cột partition lưu trữ** có thể khác nhau. Chọn `order_date` làm partition key để prune theo ngày không có nghĩa mọi join phải thực hiện theo ngày. Đối với join theo `customer_id`, plan có thể vẫn cần shuffle lớn nếu hai bảng không có bố trí và kỹ thuật thực thi phù hợp.

## 8. File size, compaction và chi phí bảo trì

Trong lakehouse, việc ghi các micro-batch nhỏ liên tục có thể tạo nhiều file nhỏ trên cùng một partition. Điều này làm tăng:

- Số thao tác metadata/listing và số file cần lập kế hoạch.
- Overhead mở file/request, đặc biệt trên object storage.
- Chi phí scheduling task và khả năng kiểm soát file min/max kém hữu ích.
- Chi phí compaction và số phiên bản file cần duy trì cho snapshot/time travel.

Ngược lại, file **quá lớn** có thể giảm song song đọc, tăng ảnh hưởng khi retry, và làm skipping ít chính xác nếu mỗi file chứa rất nhiều dải giá trị. Kích thước file tối ưu phụ thuộc định dạng, engine, chiến lược đọc, compression, network và yêu cầu cập nhật; không có một con số MB dùng cho tất cả dự án.

### 8.1. Compaction và clustering không giống nhau

| Hoạt động | Mục tiêu chính | Rủi ro/cần kiểm tra |
|---|---|---|
| **Compaction** | Gộp file nhỏ để giảm overhead | Viết lại dữ liệu, I/O và ảnh hưởng snapshot/reader |
| **Sorting/clustering** | Tổ chức lại phân bố theo cột có ích cho skipping | Chi phí shuffle/rewrite, có thể giảm hiệu quả khi append mới |
| **Repartition dữ liệu lịch sử** | Đổi partition key hoặc độ hạt | Có thể yêu cầu rewrite lớn, migration, kiểm soát truy cập |
| **Refresh statistics** | Cập nhật metadata cho optimizer | Chi phí scan/statistics; không tự đổi thứ tự file |
| **Vacuum/expire snapshots** | Dọn dữ liệu/file hết thời hạn theo table format | Có thể làm mất khả năng rollback/time travel nếu cấu hình sai |

Không xóa thủ công file underlying table để tối ưu. Với Delta/Iceberg/Hudi, thao tác compaction, optimize, rewrite, snapshot expiration và retention phải theo API/công cụ được table format và engine hỗ trợ; người chạy phải hiểu các reader, checkpoint và thời gian phục hồi cần bảo vệ.

### 8.2. Quy hoạch maintenance

Một chiến lược thực dụng:

1. Theo dõi **số file, phân phối kích thước, số partition đang active** và chi phí query theo từng data product.
2. Chỉ chạy compaction trên những partition “nóng” phát sinh nhiều file hoặc các partition lịch sử vừa backfill, thay vì viết lại mọi ngày.
3. Gộp maintenance theo cửa sổ thấp tải để không tranh compute với pipeline Gold có SLO chặt.
4. Kiểm tra ảnh hưởng lên reader đang chạy, snapshot retention và quyền storage.
5. Sau maintenance, xác nhận query latency, bytes read, freshness và data quality; nếu không cải thiện, xem lại chi phí duy trì.

## 9. dbt và incremental models: tối ưu theo hạt dữ liệu

Trong dbt, một model thường khai báo cách tạo bảng/view và logic SQL; engine/adapter mới quyết định khả năng partition/clustering và chi phí. Điều cần làm trước khi đặt `partition_by` hay `cluster_by` là định nghĩa:

- **Grain:** một hàng tương ứng với một đơn, một dòng hàng, một sự kiện hay một khách hàng-ngày?
- **Unique key** của output có thực sự duy nhất, nhất là khi incremental upsert?
- **Data interval** và cửa sổ cập nhật muộn: 1, 3 hay 7 ngày lịch sử có thể được viết lại?
- **Consumer predicates:** dashboard lọc ngày và khu vực hay tra cứu khách hàng?
- **Phương thức incremental:** append, merge, insert overwrite hoặc microbatch theo khả năng của adapter.

Mẫu giả lập mô tả ý tưởng, **không phải cấu hình dbt chạy nguyên xi trên mọi warehouse**:

```yaml
model: fct_orders
materialization: incremental
grain: one_row_per_order
unique_key: order_id
physical_layout:
  partition_key: order_date
  partition_granularity: day
  clustering_candidates:
    - customer_id
    - region
incremental_policy:
  late_data_lookback_days: 7
  replay_strategy: idempotent_merge_or_partition_replace
quality_gates:
  - order_id_unique
  - order_date_not_null
  - net_amount_nonnegative
```

Cần dịch cấu hình này sang cú pháp **dbt adapter và engine** đang sử dụng, kiểm tra khả năng partition/cluster, và quyết định có dùng một hay nhiều clustering key dựa trên benchmark. `late_data_lookback_days: 7` không bảo đảm đủ nếu nguồn có sự kiện đến muộn quá bảy ngày; đây là giả định phải đối chiếu dữ liệu và contract. Với dữ liệu thuộc grain event, đặt `unique_key: order_id` sẽ sai nếu một đơn có nhiều sự kiện.

### 9.1. Incremental scan và dữ liệu cũ

Việc chỉ lọc dữ liệu nguồn mới **không bảo đảm** merge nhanh nếu engine vẫn phải scan toàn bảng đích để tìm `unique_key`. Đôi khi cần predicate phù hợp lên **target** theo ngày/partition, nhưng phải chứng minh tất cả key có thể cập nhật nằm trong phạm vi đó; nếu một bản ghi cũ được sửa ngoài cửa sổ, giới hạn target scan có thể tạo duplicate hoặc bỏ sót update.

Trước khi thêm filter tăng tốc incremental:

1. Xác định business key và phạm vi thời gian key có thể thay đổi.
2. Đối chiếu late events, corrections, refunds và trường hợp backfill.
3. Kiểm tra `EXPLAIN` hoặc query history để biết source và target có được prune không.
4. Đối soát kết quả sau merge với full recomputation/snapshot chuẩn trên một tập dữ liệu đại diện.

Tối ưu vật lý không được làm sai **ngữ nghĩa nghiệp vụ**.

## 10. Đọc query plan và benchmark đúng cách

### 10.1. Các dấu hiệu cần tìm trong plan

| Tín hiệu trong `EXPLAIN` / profile | Cách diễn giải |
|---|---|
| Partition filters được nhận diện | Engine có điều kiện để loại partition không cần thiết; kiểm chứng số partition thực quét |
| Pushed filters / column pruning | Reader có thể giảm dòng/cột đọc; không đồng nghĩa đã bỏ qua mọi file không liên quan |
| File count / bytes read / bytes scanned | Đo mức giảm I/O vật lý hoặc logical billing tùy công cụ |
| Estimated rows vs actual rows | Chênh lệch lớn có thể cho thấy statistics cũ hoặc khó ước lượng |
| Shuffle exchange / shuffle bytes | Cần trao đổi dữ liệu giữa task; xem key skew và join strategy |
| Sort, aggregate, join operator | Biết nơi tốn CPU, RAM hoặc phát sinh spill |
| Query queue/wait time | Có thể do thiếu slot/warehouse capacity chứ không do layout |
| Task duration p95/p99 và skew | Một số partition/task lớn kéo dài thời gian kết thúc |

Trong Spark, có thể dùng `EXPLAIN FORMATTED` kết hợp Spark UI/event log. Trong warehouse, dùng query history/profiler của dịch vụ để tìm partitions scanned, bytes billed/read, queue và credit/slot usage nếu được cung cấp. Tên chỉ số, cách ước lượng và mức chính xác khác nhau, cần ghi đơn vị và nguồn telemetry.

### 10.2. Phép đo A/B có đối chứng

```mermaid
flowchart LR
    A["Chốt query suite + data snapshot"] --> B["Baseline layout và statistics"]
    B --> C["Chạy warm-up và benchmark nhiều lần"]
    C --> D["Thay một biến: partition hoặc clustering hoặc stats"]
    D --> E["Chạy lại cùng query suite, tải và snapshot"]
    E --> F["So sánh p50/p95, bytes, compute và maintenance"]
    F --> G{"Đạt SLO, chất lượng và chi phí ròng?"}
    G -- "Có" --> H["Rollout có giám sát"]
    G -- "Không" --> I["Điều chỉnh hoặc giữ thiết kế cũ"]
```

Để so sánh công bằng:

- Dùng **cùng snapshot và phân phối dữ liệu**, cùng logic SQL, cùng quyền, cùng nhóm query quan trọng.
- Kiểm soát **caching**, warehouse warm-up, autoscaling, cạnh tranh workload và network. Có thể đo **cold** và **warm** riêng, không trộn kết quả.
- Chạy nhiều lần và báo cả **độ biến thiên**; đừng chỉ chọn một lần nhanh nhất.
- Ghi code commit, query version, table snapshot, cấu hình layout, statistics timestamp, cluster/warehouse size và mức concurrency.
- Kiểm tra **output equivalence**: số dòng, khóa, checksum/tổng KPI, chất lượng dữ liệu, timezone và thời gian đến hạn.
- Đo cả **chi phí viết, compaction, clustering, ANALYZE** và ảnh hưởng tới streaming/ingest SLO, không chỉ thời gian một câu `SELECT`.

### 10.3. Ưu tiên tối ưu theo lợi ích ròng

Một mô hình tổng quát:

```text
net_benefit
  = saved_query_compute_and_scan_cost
  - added_write_rewrite_compaction_cost
  - added_statistics_and_storage_cost
  - operational_cost_and_risk
```

Công thức chỉ là khung quyết định. Một số warehouse tính chi phí theo bytes processed, một số theo thời gian compute/credits/slots; storage và maintenance có cách tính khác nhau. Giảm bytes scanned **không nhất thiết** giảm hóa đơn cùng tỷ lệ nếu tài nguyên được cấp cố định, bị giới hạn mức thanh toán tối thiểu hoặc chi phí chủ yếu ở dịch vụ khác.

## 11. Ví dụ định lượng: tối ưu dashboard 7 ngày

Một bảng `gold.orders` giả định chứa **1,8 TB** dữ liệu trải đều trên **360 ngày** (sử dụng TB/GB hệ thập phân, `1 TB = 1.000 GB`). Dashboard chạy **600 truy vấn/tháng**, mỗi truy vấn chỉ cần **7 ngày**. Giả định baseline chưa có bố trí giúp skipping nên mỗi truy vấn quét toàn bộ 1,8 TB; bỏ qua cache, compression thay đổi, thay đổi dữ liệu và overhead để tập trung vào phép tính lý thuyết.

**Bước 1 – Không tối ưu:**

```text
baseline_scanned_per_query = 1,8 TB
baseline_monthly_scan      = 1,8 * 600
                           = 1.080 TB
```

**Bước 2 – Partition theo ngày và pruning lý tưởng:**

```text
average_daily_size         = 1.800 GB / 360
                           = 5 GB/ngày
seven_day_data             = 5 * 7 = 35 GB
seven_day_data_tb          = 0,035 TB
monthly_scan_after_pruning = 0,035 * 600
                           = 21 TB
scan_reduction             = (1 - 21 / 1.080) * 100
                           ≈ 98,06%
```

**Bước 3 – Clustering theo một bộ lọc bổ sung:** giả sử truy vấn còn lọc `region` và đo thực tế cho thấy layout mới giảm **50%** bytes đọc trong bảy ngày so với chỉ partition:

```text
scan_per_query_after_both = 35 * 0,5 = 17,5 GB
monthly_scan_after_both   = 17,5 * 600
                          = 10.500 GB = 10,5 TB
```

Giảm 50% ở bước 3 là **giả định kết quả đo**, không phải tính chất bảo đảm của clustering. Nếu truy vấn đọc mọi region, không có điều kiện đủ chọn lọc hoặc file không được sắp hợp lý, lợi ích có thể rất nhỏ. Thực tế còn có metadata, minimum scan, cache, query shape, file layout và cách tính billing.

Để so sánh chi phí, nếu giả định **đơn giá mô phỏng 2 đơn vị tiền/1 TB scan** và chỉ tính scan:

| Bố trí | Dung lượng quét/tháng (lý thuyết) | Chi phí scan mô phỏng |
|---|---:|---:|
| Không pruning | 1.080 TB | 2.160 đơn vị |
| Partition ngày | 21 TB | 42 đơn vị |
| Partition ngày + clustering | 10,5 TB | 21 đơn vị |

Đây **không phải báo giá của nhà cung cấp**. Đánh giá sản xuất cần thêm phí tính toán/warehouse, ingestion, rewrite/compaction, statistics, storage, duy trì hệ thống và thời gian vận hành. Ví dụ nếu clustering phải viết lại một lượng dữ liệu lớn mỗi ngày, lợi ích query chỉ đáng giữ khi **chi phí duy trì và rủi ro bổ sung** nhỏ hơn lợi ích tổng thể.

### 11.1. Nếu dữ liệu phân bố không đều?

Giả sử 80% doanh thu và số sự kiện tập trung vào 30 ngày cuối. Khi ấy lấy `1.800/360` làm kích thước ngày là sai với truy vấn gần đây. Phải đo bytes thực của **những ngày được truy vấn**, tần suất truy cập và phân phối theo vùng/khách hàng. Query profile và thống kê partition thực tế có giá trị hơn mô hình trung bình đơn giản.

## 12. Lựa chọn theo kiểu truy vấn: ba bài toán điển hình

### 12.1. Dashboard theo ngày và vùng

**Đặc điểm:** 70% query lọc 7–14 ngày và `region`; 20% query lọc một tháng; 10% scan cả năm. Dữ liệu append hằng giờ, một phần cập nhật các ngày cũ.

**Thiết kế thử nghiệm:** partition theo `business_date` (nếu data contract xác định rõ), clustering/sort theo `region` khi profile chứng minh có skipping. Chạy compaction có giới hạn trên ngày gần đây và ngày được backfill. Thử nghiệm phải xem cả 10% full scan, vì chúng có thể trở thành nút thắt chi phí sau khi tối ưu nhóm query ngày.

### 12.2. Tra cứu lịch sử khách hàng

**Đặc điểm:** nhiều truy vấn lọc chính xác `customer_id` và một khoảng ngày, nhưng mỗi ngày có hàng triệu khách hàng.

**Thiết kế thử nghiệm:** giữ partition ngày cho lifecycle/retention, cân nhắc clustering theo `customer_id` trong từng partition hoặc cơ chế index/search optimization phù hợp với engine. Không tạo directory partition theo từng khách hàng. Nếu truy vấn chủ yếu là point lookup phục vụ API với latency cực thấp, một hệ thống tra cứu chuyên dụng có thể phù hợp hơn warehouse/lakehouse phân tích.

### 12.3. Join lớn giữa Orders và Payments

**Đặc điểm:** `orders` và `payments` join theo `order_id` để đối soát mỗi ngày; một số khóa xuất hiện bất thường nhiều lần.

**Thiết kế thử nghiệm:** trước hết kiểm tra grain và tính duy nhất, số bản ghi mỗi khóa, khả năng prune theo kỳ và chiến lược incremental. Sau đó xem thống kê cardinality, Spark join plan, shuffle bytes và skew. Clustering cả hai bảng theo `order_id` có thể cải thiện locality ở vài engine nhưng **không mặc nhiên loại bỏ shuffle** hoặc bảo đảm sort-merge join nhanh hơn. Nếu lỗi là dữ liệu Payments duplicate theo `order_id`, sửa layout không thay thế việc giải quyết tính đúng đắn.

## 13. Quy trình thay đổi layout an toàn trong DataOps

Thay partition key, clustering và statistics có thể làm thay đổi file, bảng, chi phí, quyền và hiệu năng. Một quy trình nên gồm:

1. **Định nghĩa mục tiêu:** ví dụ giảm P95 của query Gold từ 90 xuống dưới 45 giây mà không tăng chi phí ròng hoặc vi phạm ingestion SLO. Ghi baseline cụ thể.
2. **Đo workload:** lấy query suite, tần suất, độ chọn lọc, kích thước từng partition, số file, query profile và data contract.
3. **Chọn một giả thuyết:** partition theo ngày, clustering theo khách hàng, compaction file nhỏ hay refresh stats; không thay tất cả cùng lúc nếu cần xác định nguyên nhân cải thiện.
4. **Thử trên snapshot/copy có kiểm soát:** tránh viết lại bảng production trước khi chứng minh output tương đương và đo được tác động.
5. **Kiểm thử semantics:** đếm bản ghi, khóa, khoảng ngày, late data, giá trị tổng, schema, quyền và dữ liệu nhạy cảm. Dữ liệu có thể thay layout nhưng **không đổi nghĩa**.
6. **Plan migration:** nếu phải rewrite dữ liệu lịch sử, xác định thời gian, compute, quota, chi phí, retention và khả năng rollback/snapshot của table format.
7. **Promote có kiểm soát:** sử dụng view/table name mapping, canary/dual read nếu cần, cập nhật metadata và lineage; không để consumer vô tình thấy hai phiên bản bảng lẫn nhau.
8. **Theo dõi sau triển khai:** so sánh P95, bytes scanned/read, file count, write latency, compaction cost, query errors và data SLO trong đủ cửa sổ đại diện.
9. **Duy trì hay hoàn tác:** giữ layout nếu đạt mục tiêu tổng thể, hoặc quay lại snapshot/đường cũ theo runbook đã kiểm thử; không xóa file lịch sử trước khi hết thời hạn rollback.

### 13.1. Cảnh báo và quyền sở hữu

| Tín hiệu | Vì sao cần theo dõi | Đầu mối xử lý |
|---|---|---|
| P95 query latency tăng sau deploy | Layout, stats hoặc plan có thể kém đi | Analytics Engineering / Warehouse owner |
| Số file nhỏ tăng nhanh | Writer micro-batch sinh file quá nhiều | Data Engineering / Lakehouse owner |
| Scanned/total bytes ratio xấu đi | Partition pruning hoặc skipping không hiệu quả | Query/model owner |
| Statistics cũ sau backfill | Optimizer ước lượng sai và chọn plan xấu | Data Platform / Data product owner |
| Spark shuffle spill/skew tăng | Execution partition hoặc join không cân đối | Spark workload owner |
| Phí maintenance vượt lợi ích query | Tối ưu không hiệu quả về chi phí tổng thể | Platform/FinOps + Data owner |
| Gold đến muộn hoặc quality test fail | Tối ưu đã ảnh hưởng pipeline/data SLO | Data Engineering on-call + Data product owner |

## 14. Bài thực hành: chọn partition, clustering và statistics

Một lakehouse có bảng `silver.order_events` với các cột:

| Cột | Ý nghĩa |
|---|---|
| `event_id` | Định danh duy nhất của sự kiện |
| `order_id` | Đơn hàng; có thể xuất hiện nhiều sự kiện |
| `customer_id` | Định danh khách hàng |
| `region` | Một trong 5 khu vực kinh doanh |
| `event_time_utc` | Timestamp UTC khi sự kiện diễn ra |
| `event_date` | Ngày UTC tương ứng với timestamp nguồn |
| `amount` | Giá trị tiền tệ của sự kiện, decimal |
| `event_type` | Một trong 8 loại sự kiện |

**Các giả định của bài tập:**

- Dữ liệu có **900 GB** trải đều trên **180 ngày**, mỗi ngày khoảng **5 GB**.
- 65% số lượt truy vấn lọc **7 ngày gần nhất** kèm `region`; 25% tra cứu một `customer_id` trong **30 ngày**; 10% tổng hợp **toàn lịch sử**.
- Có **300 lượt truy vấn/tháng** thuộc nhóm 65% và cũng là nhóm cần tối ưu được đo riêng; **giả định** mỗi lượt baseline quét toàn bộ 900 GB.
- Pipeline streaming append liên tục, đôi khi dữ liệu đến muộn 3 ngày. Một ngày có thể phát sinh hàng nghìn file vài MB từ các micro-batch.
- Bảng phục vụ Gold phải sẵn sàng đúng hạn; việc tổ chức lại không được thay đổi `event_id`, số dòng, timestamp, số tiền và quy tắc loại trùng.
- Engine hỗ trợ phân nhóm storage theo ngày và có một cơ chế clustering/file skipping, nhưng hiệu quả cần được đo; không giả định có index B-tree.

**Yêu cầu:**

1. Xếp hạng ít nhất **ba phương án**: không partition, partition theo `event_date`, partition theo `customer_id`. Giải thích tác động tới metadata và query patterns.
2. Chọn clustering key cần thử cho nhóm query theo vùng và nhóm query theo khách hàng. Giải thích vì sao không nên khẳng định một key duy nhất tối ưu cả hai nhóm.
3. Tính dung lượng quét lý thuyết mỗi query của **nhóm 65%** nếu partition theo ngày và chỉ đọc 7/180 ngày (dữ liệu phân bố đều), cùng tỷ lệ giảm so với baseline 900 GB. Tính lượng quét lý thuyết/tháng cho 300 query đó trước và sau tối ưu.
4. Đề xuất thống kê cần thu thập/refresh để optimizer quyết định filter và join, bao gồm NDV, độ lệch vùng, min/max và số hàng.
5. Nêu những dấu hiệu trong `EXPLAIN`/query profile giúp chứng minh pruning, skipping và phát hiện skew/small files.
6. Thiết kế kế hoạch compaction cho ba ngày mới nhất và ba ngày có backfill, tránh tranh tài nguyên với Gold deadline.
7. Chọn **năm phép kiểm thử** giữ nguyên tính đúng đắn trước/sau thay layout; đề xuất điều kiện rollback và người phê duyệt.

### Gợi ý tự đối chiếu

Nếu chọn `event_date`, số ngày logic là 180, có thể prune cho nhóm query 7 hoặc 30 ngày. Partition `customer_id` có cardinality rất cao và có nguy cơ tạo số partition/file lớn, nên không phải lựa chọn tốt cho directory partition của bảng phân tích này. Clustering thử theo `region` hay `customer_id` phụ thuộc khả năng skipping, độ chọn lọc và tần suất; đánh giá cả nhóm query còn lại.

Theo giả định phân bố đều và pruning lý tưởng:

```text
average_per_day          = 900 GB / 180 = 5 GB
seven_day_scan           = 5 * 7 = 35 GB/query
scan_reduction           = (1 - 35 / 900) * 100
                         ≈ 96,11%
monthly_baseline_group   = 300 * 900 GB
                         = 270.000 GB = 270 TB
monthly_pruned_group     = 300 * 35 GB
                         = 10.500 GB = 10,5 TB
```

Đây là mức giảm dữ liệu quét **lý thuyết**, không phải lời hứa giảm cùng tỷ lệ hóa đơn hoặc thời gian chạy. Nếu dữ liệu ngày gần đây lớn hơn mức trung bình, hoặc truy vấn không thật sự prune, kết quả sẽ khác. Đồng thời, yêu cầu **một hàng mỗi `event_id`** không đồng nghĩa một hàng mỗi `order_id`; test unique phải gắn đúng grain.

## 15. Checklist đánh giá trước khi áp dụng

- [ ] Đã phân loại query patterns theo predicate, selectivity, join, frequency, SLO và chi phí.
- [ ] Đã phân biệt storage partition, Spark execution partitions, clustering, data skipping và optimizer statistics.
- [ ] Partition key và độ hạt dựa trên bộ lọc thực, kích thước partition, lịch cập nhật và số file, không dựa vào tên cột “quan trọng”.
- [ ] Bộ lọc SQL có khả năng giúp prune, timezone và định nghĩa ngày/late events được thống nhất với contract.
- [ ] Clustering key được lựa chọn bằng benchmark, có tính maintenance cost và ảnh hưởng tới những truy vấn không được tối ưu.
- [ ] Statistics bảng/cột/partition được cập nhật phù hợp với biến động dữ liệu; biết cơ chế hỗ trợ của engine/catalog.
- [ ] `EXPLAIN`/profile xác nhận thực tế partition pruning, file skipping, bytes read, shuffle và query plan.
- [ ] Đã kiểm soát small files, compaction, snapshot retention và tính nhất quán của table format.
- [ ] Incremental dbt/Spark không bỏ sót late corrections, không nhân đôi record khi replay và giữ nguyên grain.
- [ ] Benchmark có cùng snapshot, query suite, concurrency, cấu hình compute; ghi P50/P95, I/O, chi phí và mức biến động.
- [ ] Kiểm tra đầu ra trước/sau tối ưu đạt các test chất lượng bắt buộc; có phương án migration và rollback.
- [ ] Giám sát chi phí ròng gồm truy vấn, ghi dữ liệu, rewrite, thống kê, lưu trữ và tác động tới Data SLO.

**Điểm cần nhớ:** Partition quyết định **những phân vùng nào có thể bỏ qua**, clustering giúp **những file/block nào có thể bỏ qua**, còn statistics giúp optimizer **chọn cách thực thi phù hợp**. Cả ba phải bắt đầu từ mẫu truy vấn thực tế và được kiểm chứng bằng query plan, dữ liệu đo, chất lượng đầu ra và chi phí ròng. Tối ưu Data Engineering là giảm tổng chi phí phục vụ **dữ liệu đúng, đủ và đúng hạn**, không đơn thuần là làm một truy vấn chạy nhanh nhất.
