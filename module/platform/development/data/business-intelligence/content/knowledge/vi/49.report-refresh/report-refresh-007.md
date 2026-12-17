# Phát hiện cập nhật lỗi, thử lại và thực hiện nạp bù

## 1. Vì sao cần quy trình xử lý refresh lỗi?

Một báo cáo có thể ngừng cập nhật mà giao diện vẫn mở bình thường. Người xem tiếp tục nhìn thấy số liệu của ngày hôm trước và tưởng đó là dữ liệu mới. Một lần refresh khác có thể chỉ nạp được một phần bảng, hoặc nạp lặp dữ liệu khi người vận hành bấm chạy lại. Những tình huống này làm báo cáo thiếu, trùng hoặc không đồng nhất giữa các biểu đồ.

Quy trình vận hành báo cáo cần trả lời được bốn câu hỏi:

- Dữ liệu mới nhất đã được lấy và xử lý đến thời điểm nào?
- Bước nào thất bại, lỗi thuộc loại gì và ảnh hưởng đến báo cáo nào?
- Có thể thử lại an toàn hay cần sửa dữ liệu/cấu hình trước?
- Khi dữ liệu lịch sử bị thiếu hoặc đến trễ, nạp bù thế nào để không nhân đôi bản ghi?

Trong module **BUSINESS_INTELLIGENCE**, cập nhật báo cáo là chuỗi công việc từ nguồn dữ liệu, vùng staging, biến đổi, mô hình đến semantic layer và dashboard. Cần theo dõi trạng thái từng partition/batch và lưu bằng chứng để có thể khôi phục đúng phạm vi.

Sau bài học, bạn có thể:

- Phân biệt refresh thành công, thất bại, một phần và dữ liệu chưa sẵn sàng.
- Phát hiện partition bị thiếu và watermark không liên tục.
- Phân loại lỗi tạm thời, lỗi cấu hình, lỗi dữ liệu và lỗi nghiệp vụ.
- Thiết kế retry có giới hạn, backoff và idempotency.
- Nạp bù một khoảng ngày hoặc batch lịch sử có kiểm soát.
- Đối soát số dòng, khóa, tổng tiền và freshness sau khi chạy lại.
- Đồng bộ refresh warehouse với dataset, extract hoặc dashboard.
- Lưu nhật ký, bằng chứng và thông báo trạng thái cho người dùng.

## 2. Phân biệt refresh, retry và backfill

Ba thuật ngữ này có liên quan nhưng có mục đích khác nhau:

| Hoạt động | Ý nghĩa | Ví dụ |
|---|---|---|
| Refresh | Chạy quy trình cập nhật theo lịch hoặc theo yêu cầu | Nạp dữ liệu đơn hàng ngày 03/03 |
| Retry | Thử lại một lần chạy hoặc partition đã thất bại | Kết nối nguồn bị timeout, chạy lại partition 02/03 |
| Backfill | Nạp lại dữ liệu của khoảng lịch sử đã xác định | Nạp bù 02/03 sau khi nguồn gửi file trễ |

Retry thường xử lý một lần chạy lỗi có thể phục hồi. Backfill xử lý một phạm vi lịch sử cần được tính lại hoặc bổ sung. Một backfill có thể gồm nhiều lần retry, nhưng không phải mọi retry đều là backfill.

Refresh cũng không chỉ là nút Refresh trên công cụ BI. Nếu warehouse chưa cập nhật đúng, việc refresh Power BI dataset, Tableau extract hoặc Looker Studio report có thể chỉ tải lại dữ liệu cũ. Thứ tự phụ thuộc dữ liệu phải được bảo đảm từ nguồn đến lớp báo cáo.

## 3. Mô hình theo dõi một lần cập nhật

Không nên chỉ lưu một cờ chung như Last Refresh = Success. Cần ghi trạng thái theo pipeline, partition hoặc batch, bởi một ngày có thể thành công trong khi ngày khác thất bại.

### 3.1. Các trạng thái thường dùng

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| PENDING | Đang chờ đến lượt | Chờ scheduler |
| RUNNING | Đang xử lý | Theo dõi heartbeat và thời gian |
| SUCCEEDED | Hoàn thành và qua kiểm tra | Cho phép bước phụ thuộc chạy |
| FAILED | Bước xử lý thất bại | Phân loại lỗi |
| PARTIAL | Chỉ một phần dữ liệu/bảng hoàn thành | Chặn công bố nếu phần thiếu ảnh hưởng KPI |
| RETRYING | Đang thử lại lỗi có thể phục hồi | Theo dõi số lần thử và giới hạn |
| BLOCKED | Chờ nguồn, quyền hoặc quyết định xử lý | Giao đúng owner |
| SKIPPED | Được bỏ qua có chủ đích | Lưu lý do và người phê duyệt |

Không đánh dấu SUCCEEDED chỉ vì tiến trình kết thúc với exit code 0. Cần xác nhận dữ liệu đã ghi, kiểm tra chất lượng đạt và metadata lần chạy được cập nhật.

### 3.2. Nhật ký partition

Một bảng theo dõi có thể lưu các trường:

| Trường | Mục đích |
|---|---|
| pipeline_name | Tên pipeline |
| partition_key | Ngày, tháng hoặc batch cần xử lý |
| run_id | Mã duy nhất của lần chạy |
| attempt_no | Số lần thử |
| status | Trạng thái lần chạy |
| source_watermark | Mốc dữ liệu nguồn đã đọc |
| row_count | Số bản ghi đọc/ghi |
| control_total | Tổng tiền hoặc tổng kiểm soát |
| started_at / completed_at | Thời điểm bắt đầu/kết thúc |
| code_version | Phiên bản logic xử lý |
| error_class / error_message | Loại lỗi và thông tin chẩn đoán |
| output_version | Phiên bản hoặc snapshot đầu ra |

Nhật ký phải cho biết lần chạy nào tạo ra dữ liệu hiện hành. Nếu một partition được nạp lại, giữ lịch sử các lần chạy để có thể giải thích tại sao số liệu thay đổi.

## 4. Ví dụ dữ liệu theo ngày

Giả sử pipeline nạp đơn hàng vào mart doanh thu theo ngày. Mỗi dòng nguồn đại diện cho một đơn hàng.

| order_id | business_date | status | gross | discount | return |
|---|---|---|---:|---:|---:|
| O101 | 2026-03-01 | PAID | 1.000.000 | 100.000 | 0 |
| O102 | 2026-03-01 | PAID | 500.000 | 50.000 | 0 |
| O103 | 2026-03-01 | CANCELLED | 700.000 | 0 | 0 |
| O104 | 2026-03-02 | PAID | 800.000 | 80.000 | 20.000 |
| O105 | 2026-03-02 | PAID | 1.200.000 | 120.000 | 0 |
| O106 | 2026-03-03 | PAID | 400.000 | 40.000 | 0 |

Quy tắc nghiệp vụ:

- Chỉ tính đơn PAID.
- Net Revenue = Gross - Discount - Return.
- Đơn vị tiền là VND.
- business_date là ngày dùng để phân vùng và báo cáo.
- order_id là khóa duy nhất.

Kết quả kỳ vọng:

| Ngày | Đơn PAID | Net Revenue |
|---|---:|---:|
| 2026-03-01 | 2 | 1.350.000 |
| 2026-03-02 | 2 | 1.780.000 |
| 2026-03-03 | 1 | 360.000 |
| **Tổng** | **5** | **3.490.000** |

Ngày 01/03 có đơn O103 bị hủy nên không tính vào KPI. Các số liệu này là fixture minh họa để kiểm tra retry và backfill.

## 5. Phát hiện partition thiếu và watermark không liên tục

Giả sử pipeline đã nạp thành công 01/03, bị lỗi 02/03, nhưng 03/03 vẫn được xử lý bởi một nhánh chạy độc lập. Nhật ký:

| Partition | Status | Orders đã nạp | Net Revenue |
|---|---|---:|---:|
| 2026-03-01 | SUCCEEDED | 2 | 1.350.000 |
| 2026-03-02 | FAILED | 0 | 0 |
| 2026-03-03 | SUCCEEDED | 1 | 360.000 |

Nếu chỉ lấy ngày lớn nhất có status SUCCEEDED, hệ thống có thể báo dữ liệu đã đến 03/03. Nhưng 02/03 vẫn thiếu. Vì vậy cần phân biệt:

- **Latest successful partition:** ngày mới nhất có một lần chạy thành công.
- **Contiguous watermark:** mốc mới nhất mà tất cả partition bắt buộc từ mốc bắt đầu đến đó đều đã hoàn tất.

Trong ví dụ, latest successful partition là 03/03, nhưng contiguous watermark chỉ là 01/03.

### 5.1. Vì sao MAX(date) chưa đủ?

Giả sử truy vấn:

~~~sql
SELECT MAX(partition_date) AS latest_success_date
FROM ops.partition_runs
WHERE pipeline_name = 'daily_sales'
  AND status = 'SUCCEEDED';
~~~

Kết quả 03/03 không chứng minh 02/03 đã có dữ liệu. Nếu pipeline dùng MAX(date) làm watermark duy nhất, ngày bị thiếu có thể bị bỏ qua vĩnh viễn.

### 5.2. Kiểm tra khoảng trống

Có thể đối chiếu lịch partition dự kiến với các partition đã hoàn tất:

~~~sql
SELECT
  c.business_date
FROM ops.calendar_partitions c
LEFT JOIN ops.partition_status p
  ON p.pipeline_name = 'daily_sales'
 AND p.partition_date = c.business_date
 AND p.status = 'SUCCEEDED'
WHERE c.business_date >= DATE '2026-03-01'
  AND c.business_date < DATE '2026-03-04'
  AND p.partition_date IS NULL
ORDER BY c.business_date;
~~~

Expected result trong ví dụ là 2026-03-02. Cần dùng một bản ghi trạng thái hiệu lực cho mỗi pipeline/partition; nếu bảng nhật ký lưu nhiều lần thử, hãy chọn lần chạy hiện hành hoặc tổng hợp theo quy tắc đã định nghĩa trước khi join để không nhân dòng.

### 5.3. Cách cập nhật watermark

Chỉ tiến contiguous watermark khi partition kế tiếp đã:

1. Đọc đủ dữ liệu đến source watermark yêu cầu.
2. Ghi thành công vào vùng đích.
3. Qua các kiểm tra chất lượng và đối soát.
4. Được đánh dấu SUCCEEDED.

Nếu partition 02/03 chưa hoàn tất, watermark liên tục giữ ở 01/03 dù 03/03 đã chạy xong.

## 6. Phát hiện lỗi refresh

Một quy trình giám sát nên kết hợp trạng thái job, độ mới dữ liệu và các chỉ số kiểm soát.

### 6.1. Các tín hiệu cảnh báo

- Job kết thúc FAILED hoặc vượt thời gian SLA.
- Không có run mới trong cửa sổ lịch dự kiến.
- Source watermark không tiến triển.
- Partition bị thiếu hoặc có khoảng trống.
- Số dòng giảm/tăng đột ngột so với lịch sử.
- Control total lệch nguồn đối soát.
- Khóa chính bị trùng hoặc NULL tăng bất thường.
- Một bảng thành công nhưng bảng phụ thuộc vẫn đang chạy hoặc thất bại.
- Dataset/extract/dashboard chưa được refresh sau khi warehouse hoàn tất.

Không dùng row count làm tín hiệu duy nhất. Một ngày ít giao dịch có thể hợp lệ; một lần nạp trùng có thể làm row count tăng nhưng tổng tiền cũng tăng sai.

### 6.2. Phân biệt nguồn chưa sẵn sàng với pipeline lỗi

Ví dụ nguồn giao file mỗi sáng lúc 06:00 nhưng đến 06:15 vẫn chưa có file:

- Đây có thể là source delay, không phải lỗi SQL.
- Ghi nhận trạng thái BLOCKED hoặc WAITING_FOR_SOURCE.
- Chờ đến ngưỡng SLA đã thống nhất.
- Khi nguồn xuất hiện, tiếp tục xử lý đúng partition.
- Nếu vượt SLA, cảnh báo owner nguồn và owner báo cáo.

Không retry liên tục khi điều kiện đầu vào chưa xuất hiện. Retry không thể tạo ra file chưa được gửi.

## 7. Phân loại lỗi trước khi retry

Retry chỉ hữu ích khi lỗi có khả năng tự phục hồi. Phân loại sai có thể gây tải lớn hơn, lặp dữ liệu hoặc che khuất lỗi cấu hình.

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transient | Timeout mạng, HTTP 429/503, deadlock tạm thời | Retry có giới hạn và backoff |
| Source unavailable | API/file chưa sẵn sàng | Chờ nguồn, kiểm tra SLA rồi thử lại |
| Authentication/permission | Token hết hạn, thiếu quyền đọc | Sửa credential/quyền rồi chạy lại |
| Schema/configuration | Cột bị đổi tên, kiểu dữ liệu thay đổi | Sửa mapping/contract, validate rồi chạy |
| Data quality | Duplicate key, amount NULL, mã trạng thái lạ | Cách ly dữ liệu, xử lý nguyên nhân, không retry mù |
| Business rule | Dữ liệu không thỏa quy tắc nghiệp vụ | Owner quyết định loại, sửa hoặc chấp nhận |
| Capacity/quota | Hết quota, giới hạn concurrency | Điều chỉnh lịch/tài nguyên theo chính sách |
| Unknown | Không xác định được nguyên nhân | Dừng retry tự động sau ngưỡng, chuyển điều tra |

### 7.1. Retry lỗi tạm thời

Ví dụ timeout ngắn hoặc dịch vụ nguồn trả lỗi 503. Sau khi xác nhận thao tác ghi có thể lặp an toàn, có thể thử lại cùng partition.

### 7.2. Không retry lỗi xác định

Các lỗi như thiếu cột, sai SQL, credential không hợp lệ hoặc vi phạm khóa duy nhất thường không tự biến mất. Cần sửa nguyên nhân trước. Retry lặp lại chỉ tạo log nhiễu và có thể làm cạn quota.

### 7.3. Lỗi không rõ trạng thái commit

Một job có thể timeout sau khi warehouse đã commit dữ liệu nhưng trước khi orchestration nhận được phản hồi. Không được mặc định lần chạy thất bại đồng nghĩa dữ liệu chưa ghi. Trước khi retry, kiểm tra run_id, partition, row count và dấu vết commit để tránh nạp trùng.

## 8. Thiết kế retry có giới hạn

Retry cần có chính sách rõ ràng:

- Số lần thử tối đa.
- Khoảng chờ giữa các lần thử.
- Thời gian tối đa cho toàn bộ retry window.
- Nhóm lỗi được retry.
- Điều kiện dừng ngay.
- Người nhận cảnh báo khi hết retry.

### 8.1. Exponential backoff

Một chiến lược phổ biến là tăng thời gian chờ theo cấp số nhân:

\[
\text{Delay}_n = \min(\text{BaseDelay} \times 2^{n-1}, \text{MaxDelay})
\]

Ví dụ BaseDelay = 30 giây, MaxDelay = 8 phút:

| Lần thử tiếp theo | Thời gian chờ cơ sở |
|---|---:|
| 1 | 30 giây |
| 2 | 60 giây |
| 3 | 120 giây |
| 4 | 240 giây |
| 5 | 480 giây |

Có thể thêm jitter ngẫu nhiên để nhiều job không đồng loạt gọi lại dịch vụ cùng lúc. Nếu API trả Retry-After, tuân thủ giá trị đó trong giới hạn chính sách của hệ thống.

Ví dụ chính sách: tối đa 5 lần thử cho lỗi transient, tổng thời gian retry không vượt 30 phút. Đây chỉ là cấu hình minh họa; SLA và giới hạn nguồn quyết định con số thực tế.

### 8.2. Điều kiện retry

Trước mỗi lần thử:

1. Xác nhận lỗi thuộc nhóm được retry.
2. Kiểm tra partition chưa được đánh dấu thành công.
3. Kiểm tra trạng thái commit của lần chạy trước.
4. Dùng cùng partition key và cùng idempotency key.
5. Xác nhận nguồn vẫn cung cấp cùng snapshot hoặc watermark hợp lệ.
6. Ghi attempt_no và thời điểm thử mới.

Sau số lần tối đa:

- Dừng retry tự động.
- Đánh dấu FAILED hoặc BLOCKED theo nguyên nhân.
- Gửi cảnh báo kèm run_id, partition và error class.
- Chuyển cho owner xử lý.

### 8.3. Không retry vô hạn

Retry vô hạn có thể gây:

- Tăng chi phí và tiêu thụ quota.
- Gửi quá nhiều request đến nguồn đang lỗi.
- Tạo nhiều bản ghi trùng nếu ghi không idempotent.
- Làm chậm các pipeline khác.
- Khiến lỗi dữ liệu bị phát hiện muộn.

Một lần retry thành công vẫn phải qua kiểm tra chất lượng trước khi đánh dấu partition hoàn tất.

## 9. Idempotency: chạy lại mà không nhân dữ liệu

Idempotency là tính chất mà việc thực hiện lại cùng một thao tác với cùng phạm vi không làm thay đổi kết quả cuối ngoài dự kiến. Đây là điều kiện quan trọng cho retry và backfill.

### 9.1. Vì sao append mù nguy hiểm?

Nếu lần đầu đã ghi 5 đơn nhưng job timeout trước khi cập nhật trạng thái, lần retry dùng INSERT append có thể ghi lại 5 đơn đó lần thứ hai. Tổng doanh thu và số dòng tăng gấp đôi.

### 9.2. Các cách ghi an toàn

| Chiến lược | Cách làm | Phù hợp khi |
|---|---|---|
| Replace partition | Xóa/thay toàn bộ partition rồi nạp lại | Dữ liệu theo ngày có thể dựng lại đầy đủ |
| MERGE/upsert | Ghép theo khóa duy nhất, cập nhật bản ghi đã có | Nguồn có khóa ổn định và bản ghi thay đổi |
| Staging + atomic swap | Nạp vào bảng tạm, kiểm tra rồi thay thế đầu ra | Cần tránh trạng thái nửa cũ nửa mới |
| Append với deduplication | Append rồi loại trùng theo khóa và quy tắc phiên bản | Event stream hoặc nguồn append-only có thiết kế dedup |

### 9.3. Ví dụ replace một partition

Ví dụ SQL minh họa:

~~~sql
BEGIN;

DELETE FROM mart.daily_sales
WHERE business_date = DATE '2026-03-02';

INSERT INTO mart.daily_sales (
  business_date,
  order_count,
  net_revenue
)
SELECT
  business_date,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(gross_amount - discount_amount - return_amount) AS net_revenue
FROM staging.orders
WHERE business_date = DATE '2026-03-02'
  AND status = 'PAID'
GROUP BY business_date;

COMMIT;
~~~

Đây là mẫu khái niệm. Cú pháp transaction, partition overwrite và khả năng atomic phụ thuộc warehouse. Nếu warehouse không hỗ trợ thao tác này theo cách an toàn, hãy nạp vào bảng staging riêng, kiểm tra xong rồi dùng cơ chế swap/replace được nền tảng hỗ trợ. Không để dashboard đọc vùng đích trong lúc partition đang bị xóa và nạp dở.

### 9.4. Ví dụ MERGE theo khóa

~~~sql
MERGE INTO mart.fact_orders AS target
USING staging.orders AS source
  ON target.order_id = source.order_id
WHEN MATCHED THEN UPDATE SET
  business_date = source.business_date,
  status = source.status,
  gross_amount = source.gross_amount,
  discount_amount = source.discount_amount,
  return_amount = source.return_amount
WHEN NOT MATCHED THEN INSERT (
  order_id,
  business_date,
  status,
  gross_amount,
  discount_amount,
  return_amount
)
VALUES (
  source.order_id,
  source.business_date,
  source.status,
  source.gross_amount,
  source.discount_amount,
  source.return_amount
);
~~~

MERGE cần nguồn không có nhiều dòng trùng cùng khóa trong một batch; nếu không, hành vi có thể lỗi hoặc không xác định tùy hệ quản trị. Hãy deduplicate staging theo quy tắc nghiệp vụ và kiểm tra khóa trước khi MERGE.

Nếu business_date có thể thay đổi, cần xử lý cả partition cũ và mới hoặc dùng change data capture để xác định vị trí cũ của bản ghi. Chỉ MERGE batch ngày mới có thể để lại bản sao ở partition cũ nếu nguồn đổi ngày của cùng order_id.

## 10. Thực hiện retry cho partition bị lỗi

Quay lại ví dụ ở mục 5: partition 02/03 thất bại do timeout kết nối, còn nguồn vẫn giữ dữ liệu ổn định.

Quy trình:

1. Mở run log và xác định run_id, partition_date = 2026-03-02.
2. Xác nhận lỗi thuộc nhóm transient.
3. Kiểm tra lần chạy trước có ghi dữ liệu một phần hay đã commit.
4. Kiểm tra dữ liệu staging của 02/03 và source watermark.
5. Retry đúng partition 02/03 với cùng logic và idempotency key.
6. Ghi lại attempt_no mới, thời gian và kết quả.
7. Kiểm tra row count, order_id duy nhất và Net Revenue.
8. Chỉ đánh dấu SUCCEEDED khi mọi kiểm tra đạt.
9. Tính lại contiguous watermark; lúc này mới có thể tiến từ 01/03 đến 03/03.
10. Cho phép các bước downstream tiếp tục.

Kết quả sau retry:

| Partition | Orders | Net Revenue | Status |
|---|---:|---:|---|
| 2026-03-01 | 2 | 1.350.000 | SUCCEEDED |
| 2026-03-02 | 2 | 1.780.000 | SUCCEEDED |
| 2026-03-03 | 1 | 360.000 | SUCCEEDED |
| **Tổng** | **5** | **3.490.000** | **Hoàn tất liên tục** |

Nếu retry vẫn thất bại do lỗi schema hoặc dữ liệu, dừng tự động và chuyển sang sửa nguyên nhân hoặc backfill sau khi có phê duyệt phù hợp.

## 11. Khi nào cần backfill?

Backfill là xử lý lại một khoảng dữ liệu lịch sử có chủ đích. Các lý do thường gặp:

- File hoặc API của ngày cũ đến trễ.
- Một partition đã bị bỏ sót.
- Nguồn sửa lại giao dịch hoặc trạng thái.
- Logic ETL/KPI trước đó có lỗi và cần tính lại.
- Mapping đơn vị, sản phẩm hoặc kênh được sửa.
- Cần dựng lại bảng sau sự cố hoặc thay đổi schema.

Không backfill chỉ vì dashboard hiển thị một số khác mong đợi. Trước tiên cần xác định lỗi nằm ở nguồn, transform, model, filter hay lớp hiển thị.

### 11.1. Retry hay backfill?

| Tình huống | Hành động phù hợp |
|---|---|
| Job 02/03 timeout, chưa hoàn tất | Retry partition 02/03 |
| Nguồn bổ sung đơn hàng của 02/03 sau hai ngày | Backfill 02/03 |
| Công thức Net Revenue sai trong cả tháng | Backfill các partition bị ảnh hưởng sau khi sửa logic |
| Dashboard chưa refresh nhưng mart đúng | Refresh lớp BI; không cần backfill warehouse |
| Credential hết hạn | Sửa credential rồi retry job bị chặn |
| Bảng nguồn đổi schema | Sửa mapping, validate rồi chạy lại phạm vi bị ảnh hưởng |

### 11.2. Xác định phạm vi backfill

Trước khi chạy, ghi rõ:

- Ngày bắt đầu và ngày kết thúc; xác định rõ inclusive/exclusive.
- Bảng/partition/model bị ảnh hưởng.
- Nguồn dữ liệu và source snapshot.
- Phiên bản logic sẽ dùng.
- Số dòng và control total kỳ vọng.
- Nội dung báo cáo downstream cần refresh.
- Người phê duyệt và thời điểm thực hiện.

Tránh lệnh backfill toàn bộ lịch sử khi chỉ một ngày bị lỗi. Phạm vi càng rõ thì chi phí, rủi ro và việc đối soát càng dễ kiểm soát.

## 12. Quy trình backfill có kiểm soát

### Bước 1 — Điều tra và phê duyệt

Xác định nguyên nhân, khoảng ngày, KPI và báo cáo chịu ảnh hưởng. Data owner hoặc chủ sở hữu nghiệp vụ phê duyệt nếu kết quả lịch sử sẽ thay đổi.

### Bước 2 — Kiểm tra nguồn và snapshot

Xác nhận dữ liệu nguồn đã đầy đủ, có watermark hoặc batch ID rõ ràng. Nếu nguồn tiếp tục thay đổi trong lúc backfill, xác định snapshot hoặc thời điểm chốt để kết quả có thể tái lập.

### Bước 3 — Chạy thử

Chạy một partition nhỏ hoặc dry run nếu nền tảng hỗ trợ. Kiểm tra số dòng đọc, số dòng hợp lệ, số khóa trùng và control total trước khi thay dữ liệu chính thức.

### Bước 4 — Nạp vào vùng staging

Giữ đầu ra mới tách biệt với dữ liệu đang được dashboard sử dụng. Gắn run_id, code_version, source snapshot và khoảng ngày.

### Bước 5 — Đối soát

So sánh:

- Số bản ghi nguồn và số bản ghi sau lọc.
- Số order_id distinct.
- Tổng Gross, Discount, Return và Net Revenue.
- Phân bố theo ngày, đơn vị và trạng thái.
- Các khóa thiếu, trùng hoặc không khớp.

### Bước 6 — Thay thế có kiểm soát

Chỉ sau khi kiểm tra đạt, thay partition hoặc MERGE vào bảng đích theo cơ chế idempotent. Nếu có lỗi, giữ nguyên đầu ra cũ và dừng công bố.

### Bước 7 — Chạy lại downstream

Chạy lại các model phụ thuộc, aggregate, semantic layer và lớp BI cần thiết. Không refresh dashboard trước khi bảng nguồn của nó hoàn tất.

### Bước 8 — Xác nhận và thông báo

Đối soát số liệu sau khi nạp, cập nhật watermark, lưu bằng chứng và thông báo phạm vi lịch sử đã được điều chỉnh.

## 13. Ví dụ backfill một ngày

Giả sử ngày 02/03 được nạp bù sau khi nguồn xác nhận đủ dữ liệu. Expected:

| Chỉ tiêu ngày 02/03 | Giá trị |
|---|---:|
| Đơn PAID | 2 |
| Gross | 2.000.000 |
| Discount | 200.000 |
| Return | 20.000 |
| Net Revenue | 1.780.000 |

Nếu bảng mart đã có một phần dữ liệu 02/03, không append thêm hai đơn mà không kiểm tra khóa. Chọn một trong hai cách:

- Replace toàn bộ partition 02/03 từ nguồn đã chốt.
- MERGE theo order_id sau khi staging đã loại trùng.

Sau backfill, kiểm tra:

| Phạm vi | Orders | Net Revenue |
|---|---:|---:|
| 01/03 | 2 | 1.350.000 |
| 02/03 | 2 | 1.780.000 |
| 03/03 | 1 | 360.000 |
| **01–03/03** | **5** | **3.490.000** |

Nếu kết quả tổng cao hơn 3.490.000, kiểm tra khả năng nạp trùng, đơn CANCELLED bị tính, hoặc logic tiền bị thay đổi ngoài dự kiến.

## 14. Dữ liệu đến trễ và cửa sổ nạp lại

Một số nguồn cho phép cập nhật giao dịch của các ngày trước. Ví dụ đơn được tạo ngày 02/03 nhưng hệ thống chỉ xác nhận thanh toán ngày 04/03. Nếu pipeline chỉ nạp partition ngày hiện tại, báo cáo ngày 02/03 có thể thiếu doanh thu.

### 14.1. Lookback window

Lookback window là khoảng thời gian lịch sử được quét lại trong mỗi lần chạy định kỳ, ví dụ 3 hoặc 7 ngày gần nhất. Mục tiêu là bắt các bản ghi đến trễ hoặc được sửa.

Không có một số ngày đúng cho mọi hệ thống. Chọn lookback dựa trên:

- Độ trễ thực tế của nguồn.
- Thời gian hoàn tiền/hủy/điều chỉnh.
- SLA báo cáo.
- Chi phí truy vấn và xử lý.
- Quy tắc chốt sổ của nghiệp vụ.

Nếu dữ liệu có thể sửa sau 30 ngày, lookback 3 ngày không đủ; cần cơ chế change data capture, lịch backfill định kỳ hoặc quy trình điều chỉnh riêng.

### 14.2. Watermark và lookback phối hợp

Watermark cho biết pipeline đã xử lý đến đâu; lookback chủ động đọc lại một vùng trước watermark. Hai cơ chế không thay thế nhau:

- Watermark giúp không bỏ qua partition chưa hoàn tất.
- Lookback giúp phát hiện thay đổi đến muộn trong các partition đã xử lý.
- Idempotency giúp ghi lại dữ liệu mà không nhân bản.

Lưu source_updated_at hoặc version để nhận diện bản ghi thay đổi. Nếu cùng order_id có nhiều phiên bản, chọn bản mới nhất theo quy tắc được xác nhận; không đơn giản lấy dòng cuối nếu thứ tự sự kiện không đáng tin.

## 15. Đồng bộ refresh giữa warehouse và công cụ BI

Sau khi warehouse đã hoàn tất, mới kích hoạt lớp BI phụ thuộc:

~~~mermaid
flowchart TD
    A["Nguồn dữ liệu sẵn sàng"] --> B["Extract / staging"]
    B --> C["Transform và kiểm tra"]
    C --> D{"Partition đạt?"}
    D -->|"Không"| E["Retry hoặc backfill có kiểm soát"]
    E --> C
    D -->|"Có"| F["Cập nhật mart / semantic model"]
    F --> G["Refresh dataset / extract"]
    G --> H["Kiểm tra dashboard và KPI"]
    H --> I["Công bố thời điểm dữ liệu mới"]
~~~

### 15.1. Power BI

Với Power BI, cần phân biệt refresh dữ liệu trong semantic model/dataset với refresh giao diện hoặc mở lại report. Theo cấu hình Import, DirectQuery, gateway và incremental refresh, cách cập nhật khác nhau. Chỉ kích hoạt refresh phụ thuộc sau khi nguồn và model đã hoàn tất; theo dõi refresh history và lỗi gateway/credential.

### 15.2. Tableau

Với Tableau extract, theo dõi lịch refresh extract, trạng thái job và nguồn kết nối. Nếu dùng live connection, dữ liệu hiển thị phụ thuộc trạng thái warehouse và cache; không mặc định rằng live connection đồng nghĩa nguồn đã được cập nhật.

### 15.3. Looker và Looker Studio

Với Looker, kiểm tra query/cache và các PDT hoặc derived table nếu mô hình sử dụng chúng. Với Looker Studio, theo dõi freshness/cache và lịch cập nhật của connector hoặc extract nếu có. Hành vi và giới hạn phụ thuộc loại connector, cấu hình và phiên bản dịch vụ.

### 15.4. Excel và Google Sheets

Với workbook hoặc spreadsheet, xác nhận query/connection đã refresh xong, các công thức và pivot đã tính lại, sau đó mới lưu hoặc phân phối bản báo cáo. Một workbook mở được không có nghĩa dữ liệu bên trong đã được cập nhật.

## 16. Thông báo trạng thái và bảo vệ người dùng báo cáo

Khi refresh lỗi hoặc dữ liệu chưa hoàn tất, người xem cần biết số liệu đang xem có đáng tin để ra quyết định hay không.

Nên hiển thị:

- Last successful refresh.
- Data as of / source watermark.
- Partition hoặc khoảng ngày đang thiếu.
- Trạng thái: Complete, Delayed, Partial hoặc Failed.
- Owner/kênh liên hệ khi cần điều tra.

Không ghi “Updated just now” nếu chỉ có dashboard vừa tải lại nhưng warehouse chưa thay đổi. Phân biệt thời điểm mở report, thời điểm refresh lớp BI và thời điểm dữ liệu nguồn được chốt.

Nếu một partition quan trọng bị thiếu, có thể giữ bản dữ liệu thành công gần nhất nhưng phải gắn cảnh báo rõ. Nếu dữ liệu partial có thể làm sai KPI tổng, chặn công bố hoặc ẩn chỉ tiêu liên quan cho đến khi hoàn tất.

## 17. Lưu bằng chứng và nhật ký vận hành

Mỗi lần retry hoặc backfill cần có hồ sơ đủ để điều tra và tái lập:

| Trường | Ví dụ |
|---|---|
| Incident ID | REFRESH-2026-0302-01 |
| Pipeline | daily_sales |
| Partition/range | 2026-03-02 |
| Run ID | run-20260302-retry-02 |
| Lý do | Source connection timeout |
| Error class | TRANSIENT |
| Attempts | 2 |
| Source watermark | 2026-03-03T01:00:00Z |
| Code version | commit hoặc release ID |
| Write strategy | Replace partition |
| Expected | 2 orders; 1.780.000 VND |
| Actual | 2 orders; 1.780.000 VND |
| Validation | PASS |
| Downstream refresh | mart + BI dataset/extract |
| Owner/reviewer | Data Operations / Data Owner |
| Decision | SUCCEEDED |

Bằng chứng nên gồm run log, lỗi nguồn, truy vấn đối soát, số dòng trước/sau, control total, ảnh dashboard nếu cần và phê duyệt backfill. Không lưu credential, token hoặc dữ liệu cá nhân không cần thiết vào log.

### 17.1. Mẫu thông báo sự cố

~~~text
Sự cố: daily_sales partition 2026-03-02
Trạng thái: FAILED - chờ retry
Nguyên nhân: timeout khi đọc nguồn
Ảnh hưởng: báo cáo doanh thu chưa có dữ liệu ngày 02/03
Dữ liệu thành công gần nhất: 01/03
Hành động: retry partition 02/03 sau khi kiểm tra trạng thái commit
Owner: Data Operations
Thời điểm cập nhật tiếp theo: theo SLA vận hành
~~~

Thông báo sau khi xử lý cần nêu partition đã hoàn tất, số liệu đối soát, downstream đã refresh và thời điểm dữ liệu có hiệu lực.

## 18. Ma trận kiểm thử retry và backfill

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 — Success | Nạp partition đủ dữ liệu | SUCCEEDED, row count/control total khớp |
| T02 — Transient retry | Timeout một lần rồi nguồn phục hồi | Retry có backoff, kết quả cuối đúng |
| T03 — Permanent error | Thiếu cột nguồn | Dừng retry tự động, báo owner |
| T04 — Partial commit | Job timeout sau khi ghi | Kiểm tra commit trước retry, không nhân dữ liệu |
| T05 — Missing partition | 01 và 03 thành công, 02 lỗi | Contiguous watermark dừng ở 01 |
| T06 — Retry idempotency | Chạy lại cùng partition hai lần | Kết quả cuối không tăng bản ghi/tổng |
| T07 — Backfill one day | Nạp lại 02/03 | Chỉ partition đích thay đổi |
| T08 — Late arriving row | Nguồn bổ sung đơn của ngày cũ | Lookback/backfill cập nhật đúng |
| T09 — Duplicate source key | Batch có order_id trùng | Dừng hoặc deduplicate theo quy tắc |
| T10 — Quality gate | Tổng tiền không khớp expected | Không đánh dấu partition hoàn tất |
| T11 — Downstream order | Mart chưa xong nhưng BI refresh được kích hoạt | Bị chặn bởi dependency |
| T12 — BI refresh fail | Warehouse đúng, dataset refresh lỗi | Retry lớp BI; không backfill warehouse |
| T13 — Watermark advance | Partition bị thiếu được xử lý xong | Contiguous watermark tiến đúng |
| T14 — Audit evidence | Retry/backfill hoàn tất | Có run ID, code version, snapshot, expected/actual và owner |

## 19. Bài tập thực hành

Một pipeline doanh thu theo ngày có trạng thái:

| Ngày | Trạng thái | Orders | Net Revenue |
|---|---|---:|---:|
| 2026-03-01 | SUCCEEDED | 2 | 1.350.000 |
| 2026-03-02 | FAILED | 0 | 0 |
| 2026-03-03 | SUCCEEDED | 1 | 360.000 |

Nguồn xác nhận ngày 02/03 có hai đơn PAID:

| order_id | gross | discount | return |
|---|---:|---:|---:|
| O104 | 800.000 | 80.000 | 20.000 |
| O105 | 1.200.000 | 120.000 | 0 |

Yêu cầu:

1. Tính Net Revenue và Order Count kỳ vọng cho 02/03.
2. Giải thích vì sao MAX(partition_date) thành công là 03/03 nhưng contiguous watermark vẫn là 01/03.
3. Phân loại lỗi timeout nguồn và nêu điều kiện trước khi retry.
4. Đề xuất chiến lược idempotent cho lần chạy lại.
5. Tính tổng Orders và Net Revenue từ 01–03/03 sau khi xử lý xong.
6. Nêu cách xử lý nếu job timeout sau khi đã commit.
7. Mô tả quy trình backfill nếu O105 chỉ đến nguồn vào ngày 05/03.
8. Nêu điều kiện để refresh Power BI/Tableau/Looker sau khi mart hoàn tất.
9. Liệt kê bằng chứng phải lưu.
10. Xác định thông tin cần hiển thị cho người dùng trong thời gian partition 02/03 còn thiếu.

### Đáp án tự đối chiếu

| Phạm vi | Orders | Net Revenue |
|---|---:|---:|
| 02/03 | 2 | 1.780.000 |
| 01–03/03 | 5 | 3.490.000 |

Nếu O105 đến muộn, backfill partition 02/03 hoặc dùng lookback window phù hợp; thay partition hoặc MERGE theo order_id để tránh append trùng. Nếu job timeout sau commit, kiểm tra run log, trạng thái đích và khóa trước khi retry. Chỉ refresh lớp BI sau khi mart đã qua quality gate; cập nhật watermark và lưu bằng chứng trước khi công bố.

## 20. Checklist và ghi nhớ

- [ ] Theo dõi trạng thái theo pipeline và partition/batch.
- [ ] Lưu run_id, attempt_no, source watermark và code version.
- [ ] Phân biệt latest successful partition với contiguous watermark.
- [ ] Có cảnh báo khi thiếu partition hoặc vượt SLA.
- [ ] Phân loại lỗi trước khi retry.
- [ ] Retry có giới hạn, backoff và điều kiện dừng.
- [ ] Kiểm tra commit trước khi thử lại job có trạng thái không rõ.
- [ ] Dùng replace partition, MERGE hoặc staging/atomic swap để bảo đảm idempotency.
- [ ] Backfill có phạm vi ngày, snapshot, owner và phê duyệt.
- [ ] Đối soát row count, distinct key, control total và phân khúc.
- [ ] Xử lý late-arriving data bằng lookback hoặc backfill phù hợp.
- [ ] Chỉ refresh lớp BI sau khi warehouse/model hoàn tất.
- [ ] Hiển thị Last successful refresh và trạng thái dữ liệu rõ ràng.
- [ ] Lưu log, query, expected/actual, bằng chứng và sign-off.
- [ ] Không công bố dữ liệu partial nếu có thể làm sai quyết định.

Khi refresh lỗi, trước tiên xác định partition và phân loại nguyên nhân. Retry chỉ dành cho lỗi có khả năng phục hồi và phải có giới hạn, backoff cùng cơ chế ghi idempotent. Backfill dùng cho dữ liệu lịch sử bị thiếu, đến trễ hoặc cần tính lại; phải xác định rõ phạm vi, snapshot, phiên bản logic và kiểm tra trước khi thay dữ liệu. Chỉ cập nhật semantic layer và dashboard sau khi dữ liệu đã qua quality gate, watermark liên tục và bằng chứng đối soát được lưu.
