# Cấu hình cập nhật tăng dần và xử lý dữ liệu thay đổi trong quá khứ

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt full refresh, append-only incremental refresh, upsert và change data capture (CDC).
2. Phân biệt ngày nghiệp vụ, thời điểm tạo bản ghi, thời điểm cập nhật và thời điểm dữ liệu được nạp.
3. Chọn watermark, overlap window và lookback period phù hợp với độ trễ dữ liệu.
4. Xử lý bản ghi đến muộn, đơn hàng đổi trạng thái, số liệu được điều chỉnh và bản ghi bị xóa.
5. Thiết kế quy trình incremental load có tính lặp an toàn (idempotent) và có checkpoint.
6. Dùng MERGE hoặc thay thế partition trong BigQuery để cập nhật dữ liệu hiện tại và dữ liệu lịch sử.
7. Cấu hình incremental refresh trong Power BI, incremental extract trong Tableau và incremental PDT trong Looker.
8. Phân biệt cập nhật dữ liệu nguồn với refresh cache/report trong Excel và Looker Studio.
9. Kiểm thử số liệu trước/sau cập nhật, phát hiện trùng lặp và xác nhận lịch sử được sửa đúng.

## 1. Vì sao cập nhật tăng dần cần xử lý lịch sử?

Một báo cáo giao dịch có thể nhận dữ liệu mới mỗi ngày, nhưng dữ liệu cũ cũng có thể thay đổi:

- Một đơn hàng tháng trước được đồng bộ đến hệ thống báo cáo muộn.
- Đơn hàng đang Pending chuyển sang Complete sau khi thanh toán.
- Kế toán điều chỉnh doanh thu hoặc chi phí của kỳ đã khóa.
- Một giao dịch bị hủy hoặc hoàn tiền.
- Một bản ghi sai bị xóa hoặc được đánh dấu xóa.
- Một dòng hàng đổi ngày nghiệp vụ hoặc được chuyển sang đơn khác.

Nếu mỗi lần refresh chỉ lấy các dòng có ngày nghiệp vụ lớn hơn ngày cuối cùng đã nạp, báo cáo sẽ bỏ lỡ những thay đổi này. Nếu cứ tải lại toàn bộ lịch sử, thời gian xử lý và chi phí có thể tăng theo quy mô dữ liệu.

**Incremental refresh** giảm lượng dữ liệu cần xử lý bằng cách chỉ đọc hoặc xây dựng lại một phần dữ liệu. Nhưng cách cập nhật phải phù hợp với loại thay đổi. Append-only chỉ thêm dòng mới; upsert cập nhật bản ghi đã có hoặc thêm bản ghi chưa có; CDC ghi nhận các sự kiện insert, update và delete. Với dữ liệu lịch sử, thường cần kết hợp cửa sổ đọc lại, khóa định danh, cơ chế merge và quy trình backfill.

Module **BUSINESS_INTELLIGENCE** hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Vì vậy, refresh phải giữ được tính đúng của chỉ số, kể cả khi nguồn sửa dữ liệu của kỳ trước.

## 2. Phân biệt các kiểu cập nhật

| Cách cập nhật | Hành vi | Phù hợp khi | Rủi ro chính |
|---|---|---|---|
| Full refresh | Đọc lại toàn bộ phạm vi và thay dữ liệu đích | Dữ liệu nhỏ, cần đối soát toàn bộ hoặc sửa schema | Tốn thời gian, tài nguyên và chi phí |
| Append-only | Chỉ thêm dòng mới sau watermark | Nguồn chỉ thêm dữ liệu, không sửa/xóa dòng cũ | Bỏ lỡ update, delete và late-arriving records có ngày cũ |
| Incremental window | Đọc lại một khoảng gần đây và thay thế dữ liệu trong khoảng đó | Dữ liệu thường được sửa trong một thời hạn xác định | Bỏ lỡ thay đổi cũ hơn cửa sổ |
| Upsert / MERGE | Ghép theo khóa; update nếu đã có, insert nếu chưa có | Nguồn có khóa ổn định và cung cấp thay đổi | Trùng khóa nguồn, sai khóa hoặc thiếu delete event |
| CDC | Nhận sự kiện insert/update/delete từ nguồn | Cần biết chính xác bản ghi nào thay đổi | Phải quản lý thứ tự sự kiện, checkpoint và sự kiện đến muộn |
| Partition replacement | Tính lại đầy đủ các partition bị ảnh hưởng rồi thay thế | Dữ liệu tổng hợp theo ngày/tháng và có thể xác định partition thay đổi | Nếu staging không đầy đủ, partition bị thiếu hoặc tổng bị sai |

Incremental refresh không đồng nghĩa với append-only. Một quy trình có thể chỉ đọc một phần nguồn nhưng vẫn phải update hoặc xóa bản ghi ở đích.

### 2.1. Luồng dữ liệu đề xuất

~~~mermaid
flowchart TD
    A[Nguồn giao dịch / CDC] --> B[Staging: batch thay đổi]
    B --> C[Chuẩn hóa và loại bản ghi trùng]
    C --> D{Loại thay đổi}
    D -->|Insert / Update| E[Upsert theo khóa]
    D -->|Delete| F[Tombstone / đánh dấu xóa]
    E --> G[Fact hoặc bảng hiện trạng]
    F --> G
    G --> H[Aggregate / semantic model]
    H --> I[Power BI / Tableau / Looker / Excel]
    C --> J[Đối soát và checkpoint]
    G --> J
~~~

Tách staging khỏi bảng báo cáo giúp kiểm tra batch trước khi cập nhật dữ liệu phục vụ người dùng. Không nên ghi trực tiếp từng dòng vào bảng báo cáo khi chưa loại trùng và chưa xác nhận thứ tự thay đổi.

## 3. Phân biệt bốn loại thời gian

Đây là nền tảng để không bỏ sót dữ liệu lịch sử:

| Trường thời gian | Ý nghĩa | Ví dụ | Dùng cho |
|---|---|---|---|
| Event date / business date | Ngày nghiệp vụ xảy ra | Ngày đặt hàng, ngày ghi nhận doanh thu | Báo cáo theo ngày/tháng kinh doanh và partition fact |
| Created at | Thời điểm bản ghi được tạo ở nguồn | Đơn được tạo lúc 09:15 | Theo dõi thời điểm phát sinh bản ghi |
| Updated at / modified at | Thời điểm bản ghi được sửa gần nhất ở nguồn | Đơn chuyển Pending sang Complete | Phát hiện update và xác định bản ghi cần đọc lại |
| Ingested at | Thời điểm bản ghi/sự kiện đến staging hoặc warehouse | CDC event được nạp lúc 02:05 hôm sau | Watermark nạp dữ liệu, đo độ trễ và retry |

Không dùng một trường thời gian cho tất cả mục đích:

- Event date có thể nằm trong quá khứ dù dữ liệu mới đến hôm nay.
- Created at không đổi khi bản ghi được cập nhật.
- Updated at có thể thay đổi nhiều lần và không phải ngày nghiệp vụ.
- Ingested at phản ánh lúc warehouse nhận dữ liệu, không nhất thiết là lúc giao dịch xảy ra.

Một thiết kế phổ biến là partition fact theo event date để phục vụ truy vấn nghiệp vụ, nhưng đọc delta theo ingested_at hoặc CDC sequence. Khi nhận update, quy trình dùng khóa để tìm bản ghi cũ và cập nhật partition tương ứng.

## 4. Golden dataset: late-arriving và thay đổi lịch sử

Giả sử bảng Sales Lines có một dòng cho mỗi dòng hàng. Revenue và Cost tính bằng nghìn VND; Profit = Revenue − Cost.

### 4.1. Trạng thái ban đầu đã nạp đến ngày 01/02/2026

| Order Line ID | Order ID | Order Date | Region | Status | Revenue | Cost |
|---|---|---|---|---|---:|---:|
| L001 | O100 | 2026-01-03 | North | Complete | 100 | 60 |
| L002 | O101 | 2026-01-05 | North | Pending | 200 | 120 |
| L003 | O102 | 2026-01-08 | South | Complete | 150 | 90 |
| L004 | O103 | 2026-01-28 | South | Complete | 80 | 40 |
| **Tổng** | | | | | **530** | **310** |

Profit ban đầu = 530 − 310 = **220 nghìn VND**.

### 4.2. Các thay đổi được nguồn gửi trong tháng 2

| Ngày nhận thay đổi | Order Line ID | Loại thay đổi | Nội dung |
|---|---|---|---|
| 05/02/2026 | L005 | Insert đến muộn | Đơn O104 có Order Date = 30/01, North, Complete, Revenue 120, Cost 70 |
| 06/02/2026 | L003 | Update | Revenue được điều chỉnh từ 150 lên 170; Cost giữ 90 |
| 07/02/2026 | L002 | Update | Status chuyển từ Pending sang Complete |
| 08/02/2026 | L004 | Soft delete | Nguồn đánh dấu dòng L004 không còn hợp lệ |

L005 đến ngày 05/02 nhưng có Order Date 30/01. L003 và L002 có ngày nghiệp vụ tháng 1 nhưng được sửa trong tháng 2. L004 không còn được tính vào báo cáo sau khi nhận tombstone.

### 4.3. Kết quả đúng sau khi áp dụng toàn bộ thay đổi

Các dòng còn hiệu lực:

| Order Line ID | Order ID | Order Date | Status | Revenue | Cost | Profit |
|---|---|---|---|---:|---:|---:|
| L001 | O100 | 2026-01-03 | Complete | 100 | 60 | 40 |
| L002 | O101 | 2026-01-05 | Complete | 200 | 120 | 80 |
| L003 | O102 | 2026-01-08 | Complete | 170 | 90 | 80 |
| L005 | O104 | 2026-01-30 | Complete | 120 | 70 | 50 |
| **Tổng** | | | | **590** | **340** | **250** |

Kết quả kỳ vọng:

- Revenue = **590 nghìn VND**.
- Cost = **340 nghìn VND**.
- Profit = **250 nghìn VND**.
- Số Order ID duy nhất = **4**.
- Completed Revenue = **590 nghìn VND**.
- Completed Order Count = **4**.

Nếu chỉ append L005 vào dữ liệu cũ, tổng Revenue thành 650; L003 vẫn là 150, L002 vẫn Pending và L004 vẫn được tính. Kết quả sai dù incremental job có chạy thành công.

Nếu chỉ đọc các dòng có Order Date từ 01/02 trở đi, L005, L002, L003 và L004 đều bị bỏ sót vì chúng mang ngày nghiệp vụ tháng 1. Đây là lý do phải tách ngày nghiệp vụ khỏi watermark cập nhật.

## 5. Thiết kế watermark và overlap window

Watermark là mốc cho biết batch đã đọc dữ liệu đến đâu. Watermark có thể là:

- CDC sequence hoặc log position do nguồn cấp.
- Ingested at tăng đơn điệu.
- Updated at nếu nguồn bảo đảm timestamp đáng tin cậy và không ghi lùi.
- Một cặp giá trị thời gian và khóa để xử lý các bản ghi có timestamp trùng nhau.

### 5.1. Không dùng MAX(Event Date) làm watermark duy nhất

Giả sử ngày cuối đã nạp là 31/01. Ngày 05/02 nguồn gửi đơn có Event Date 30/01. Nếu truy vấn chỉ lấy Event Date > 31/01, đơn đến muộn không bao giờ được đọc.

Hãy dùng thời điểm nhận hoặc CDC sequence để tìm thay đổi mới; sau đó dùng Event Date để đặt bản ghi vào kỳ nghiệp vụ đúng.

### 5.2. Đọc lại một khoảng chồng lấn

Một batch có thể đọc:

~~~text
window_start = previous_watermark - overlap_period
window_end   = current_batch_cutoff

Read changes where:
    ingested_at >= window_start
    and ingested_at < window_end
~~~

Ví dụ overlap_period = 2 ngày. Mỗi lần chạy sẽ đọc lại hai ngày cuối của batch trước. Điều này giúp chống bỏ sót khi nguồn ghi dữ liệu trễ, batch bị retry hoặc thời điểm cập nhật sát ranh giới.

Đọc lặp chỉ an toàn khi đích có cơ chế deduplicate/upsert. Nếu chỉ append, overlap sẽ tạo dòng trùng.

### 5.3. Chọn overlap theo dữ liệu thực tế

Không chọn 2 ngày hoặc 7 ngày theo cảm tính. Hãy đo phân phối độ trễ:

- Tính chênh lệch giữa Event Date/Source Updated At và Ingested At.
- Xem percentile p95/p99 và các trường hợp trễ dài nhất.
- Chọn overlap đáp ứng SLA nghiệp vụ và chi phí xử lý.
- Quy định cách xử lý ngoại lệ vượt quá overlap: backfill theo ngày/partition, CDC replay hoặc full reconciliation.

Overlap window xử lý các thay đổi gần đây; nó không thay thế quy trình sửa dữ liệu lịch sử nhiều tháng hoặc nhiều năm trước.

### 5.4. Checkpoint chỉ cập nhật sau khi batch thành công

Một batch nên có trạng thái:

1. Lấy previous watermark.
2. Chốt batch cutoff.
3. Đọc delta vào staging.
4. Deduplicate và kiểm tra schema.
5. Merge/replace dữ liệu đích.
6. Đối soát số dòng và chỉ số.
7. Ghi batch thành công và cập nhật watermark.

Nếu bước merge hoặc đối soát thất bại, không tăng watermark. Lần chạy sau cần đọc lại batch chưa hoàn tất. Nếu watermark đã được tăng trước khi ghi đích, dữ liệu có thể bị bỏ qua vĩnh viễn khi job lỗi.

## 6. Xử lý insert, update và delete

### 6.1. Insert

Thêm bản ghi khi khóa chưa có trong bảng đích. Trước khi insert:

- Kiểm tra khóa nghiệp vụ không null.
- Kiểm tra khóa có duy nhất trong batch sau deduplicate.
- Xác nhận ngày nghiệp vụ và múi giờ.
- Kiểm tra các trường bắt buộc và kiểu dữ liệu.

### 6.2. Update

Nếu khóa đã có, cập nhật giá trị theo phiên bản mới nhất của nguồn. Không dùng append-only cho bảng trạng thái hiện tại.

Nếu một bản ghi có nhiều thay đổi trong cùng batch, chỉ chọn phiên bản mới nhất theo source_updated_at hoặc CDC sequence. Không dựa vào thứ tự file hoặc thứ tự hàng trong staging.

### 6.3. Soft delete và hard delete

- **Soft delete:** nguồn giữ bản ghi nhưng đặt is_deleted = true hoặc status = deleted. Delta có thể mang theo thay đổi này.
- **Hard delete:** nguồn xóa hẳn bản ghi; nếu không có CDC tombstone hoặc log xóa, truy vấn các hàng còn tồn tại không thể tự biết khóa nào đã bị xóa.

Với soft delete, có thể cập nhật cờ is_deleted trong bảng đích và loại khỏi view báo cáo. Với hard delete, cần một trong các cách:

- CDC phát sự kiện DELETE chứa khóa.
- Audit log hoặc bảng tombstone.
- Đối chiếu snapshot đầy đủ giữa nguồn và đích.
- Rebuild partition bị ảnh hưởng.

Không dùng NOT MATCHED BY SOURCE trong MERGE nếu source chỉ chứa delta nhỏ. Khi đó mọi dòng không xuất hiện trong batch delta có thể bị hiểu nhầm là đã bị xóa.

### 6.4. Thay đổi khóa hoặc ngày nghiệp vụ

Nếu Order Line ID giữ nguyên nhưng Order Date đổi từ 31/01 sang 02/02:

- Phải tìm được bản ghi cũ theo khóa.
- Cập nhật ngày nghiệp vụ và các thuộc tính liên quan.
- Nếu bảng đích partition theo Order Date, cần xử lý cả partition cũ và partition mới.
- Nếu chỉ lọc partition mới, bản ghi cũ có thể còn sót lại và bản ghi mới có thể bị nhân đôi.

## 7. Mẫu upsert bằng BigQuery MERGE

Giả sử staging chứa CDC events với các trường:

- order_line_id: khóa duy nhất của dòng hàng.
- order_id, order_date, region, status, revenue, cost.
- source_updated_at: thời điểm nguồn cập nhật.
- ingested_at: thời điểm warehouse nhận event.
- change_sequence: thứ tự sự kiện từ nguồn.
- is_deleted: cờ tombstone.

Trước MERGE, chọn event mới nhất cho từng khóa trong batch:

~~~sql
MERGE bi_prod.mart.sales_lines AS T
USING (
  SELECT * EXCEPT(row_num)
  FROM (
    SELECT
      *,
      ROW_NUMBER() OVER (
        PARTITION BY order_line_id
        ORDER BY source_updated_at DESC,
                 change_sequence DESC,
                 ingested_at DESC
      ) AS row_num
    FROM bi_prod.staging.sales_cdc
    WHERE ingested_at >= @window_start
      AND ingested_at < @batch_end
  )
  WHERE row_num = 1
) AS S
ON T.order_line_id = S.order_line_id
WHEN MATCHED AND S.is_deleted THEN
  UPDATE SET
    is_deleted = TRUE,
    source_updated_at = S.source_updated_at,
    ingested_at = S.ingested_at
WHEN MATCHED THEN
  UPDATE SET
    order_id = S.order_id,
    order_date = S.order_date,
    region = S.region,
    status = S.status,
    revenue = S.revenue,
    cost = S.cost,
    source_updated_at = S.source_updated_at,
    ingested_at = S.ingested_at,
    is_deleted = S.is_deleted
WHEN NOT MATCHED AND NOT S.is_deleted THEN
  INSERT (
    order_line_id,
    order_id,
    order_date,
    region,
    status,
    revenue,
    cost,
    source_updated_at,
    ingested_at,
    is_deleted
  )
  VALUES (
    S.order_line_id,
    S.order_id,
    S.order_date,
    S.region,
    S.status,
    S.revenue,
    S.cost,
    S.source_updated_at,
    S.ingested_at,
    S.is_deleted
  );
~~~

Trong mô hình này, tombstone được giữ lại dưới dạng is_deleted = true để có audit trail. Nhánh delete chỉ cập nhật cờ và metadata nên vẫn an toàn nếu tombstone chỉ mang khóa cùng thông tin sự kiện, không mang đầy đủ các cột nghiệp vụ. Nhánh insert/update ở ví dụ giả định CDC event chứa full after-image của bản ghi; nếu nguồn chỉ gửi partial update, cần dựng lại after-image từ snapshot hiện trạng trước khi MERGE. View phục vụ báo cáo lọc is_deleted = false. Nếu chính sách yêu cầu xóa vật lý, có thể đổi nhánh WHEN MATCHED AND S.is_deleted thành DELETE; cần lưu ý yêu cầu lưu vết và kiểm soát pháp lý trước khi xóa.

Các nguyên tắc quan trọng:

- Batch nguồn phải có tối đa một dòng mới nhất cho mỗi order_line_id.
- MERGE theo khóa ổn định, không ghép theo Revenue hoặc Event Date.
- Batch có thể chạy lại mà không tạo bản ghi trùng.
- Không nâng watermark trước khi MERGE và kiểm tra thành công.
- Nếu bảng đích partition theo order_date, hãy giới hạn partition scan dựa trên danh sách partition thực sự bị ảnh hưởng. Với bản ghi đổi ngày, danh sách phải bao gồm cả ngày cũ và ngày mới.
- Kiểm tra bytes processed và partition pruning; MERGE có UPDATE/DELETE có thể tốn tài nguyên hơn thao tác chỉ INSERT.

### 7.1. Khi nào thay thế toàn bộ partition?

Với bảng aggregate theo ngày, đôi khi an toàn hơn khi tính lại đầy đủ partition bị ảnh hưởng:

~~~sql
BEGIN TRANSACTION;

DELETE FROM bi_prod.mart.sales_daily
WHERE business_date IN (
  SELECT business_date
  FROM bi_prod.staging.affected_partitions
);

INSERT INTO bi_prod.mart.sales_daily (
  business_date,
  region,
  revenue,
  cost,
  profit,
  order_count
)
SELECT
  business_date,
  region,
  revenue,
  cost,
  profit,
  order_count
FROM bi_prod.staging.rebuilt_sales_daily;

COMMIT TRANSACTION;
~~~

Chỉ dùng cách này khi rebuilt_sales_daily chứa **toàn bộ kết quả đúng của các partition bị ảnh hưởng**, không phải chỉ các dòng delta. Bảng affected_partitions cần liệt kê cả partition nay không còn dòng nào; nếu không, dữ liệu aggregate cũ của partition rỗng có thể còn sót lại.

BigQuery hỗ trợ MERGE kết hợp INSERT/UPDATE/DELETE nguyên tử và có thể pruning partition nếu điều kiện partition được đặt đúng. Khi thiết kế điều kiện, không giới hạn nhầm chỉ partition mới nếu bản ghi cũ cũng cần cập nhật.

## 8. Cấu hình incremental refresh trong Power BI

Power BI incremental refresh tạo và quản lý partition cho bảng trong semantic model. Cơ chế này phù hợp với fact table lớn, có cột ngày/giờ để lọc và nguồn hỗ trợ query folding.

### 8.1. Tạo RangeStart và RangeEnd

Trong Power BI Desktop:

1. Chọn Transform data để mở Power Query Editor.
2. Mở Manage Parameters và tạo parameter RangeStart.
3. Tạo parameter RangeEnd.
4. Cả hai phải có kiểu Date/Time và tên đúng chữ hoa/thường.
5. Thêm filter vào cột ngày của bảng fact.

Ví dụ Power Query M:

~~~powerquery
let
    Source = Sql.Database("dw-server", "sales_dw"),
    SalesLines = Source{[Schema="mart", Item="sales_lines"]}[Data],
    FilteredRows =
    Table.SelectRows(
        SalesLines,
        each [OrderDate] >= RangeStart
          and [OrderDate] < RangeEnd
    )
in
    FilteredRows
~~~

Dùng khoảng nửa mở [RangeStart, RangeEnd): đầu khoảng được lấy, cuối khoảng không được lấy. Cách này tránh một bản ghi đúng thời điểm ranh giới bị nạp vào hai partition liền kề.

### 8.2. Query folding

Filter RangeStart/RangeEnd nên được đẩy xuống nguồn dữ liệu. Nếu query không fold, Power Query có thể phải đọc nhiều dữ liệu rồi mới lọc ở máy xử lý, làm mất lợi ích incremental refresh.

Kiểm tra:

- Kiểu RangeStart/RangeEnd tương thích với kiểu cột ngày nguồn.
- Filter được đặt sớm trong chuỗi biến đổi.
- Kiểm tra View Native Query nếu connector hỗ trợ.
- Dùng Query Diagnostics hoặc công cụ trace của database khi cần.
- Không giả định query folding vẫn hoạt động sau khi thêm custom function hoặc bước biến đổi phức tạp.

### 8.3. Định nghĩa policy

Trong Table view, chọn bảng fact → Incremental refresh:

- Archive data starting before refresh date: khoảng lịch sử cần lưu.
- Incrementally refresh data starting before refresh date: khoảng gần đây được đọc lại mỗi lần refresh.
- Detect data changes: cột thời gian cập nhật để phát hiện partition có thay đổi.
- Only refresh complete days: chỉ làm mới các ngày đã hoàn tất nếu nghiệp vụ cần số liệu ngày đầy đủ.
- Get the latest data in real time with DirectQuery: tùy chọn nâng cao, phụ thuộc năng lực/capacity được hỗ trợ.

Lần refresh đầu sau khi publish có thể phải tải toàn bộ khoảng lịch sử và tạo partition. Các lần sau chỉ làm mới partition nằm trong refresh window hoặc được nhận diện có thay đổi theo policy.

### 8.4. Dùng Detect data changes để nhận biết sửa lịch sử

Giả sử bảng fact được partition theo OrderDate, còn LastModifiedAt là cột audit. Chọn LastModifiedAt làm cột Detect data changes:

- Partition theo OrderDate giữ dữ liệu trong đúng kỳ nghiệp vụ.
- LastModifiedAt cho biết partition nào có bản ghi vừa thay đổi.
- Khi giá trị lớn nhất của LastModifiedAt trong partition thay đổi, Power BI có thể refresh partition đó trong incremental range.

Không chọn cùng một cột cho partition date và Detect data changes. Cột audit phải được lưu ở nguồn và thay đổi mỗi khi bản ghi được sửa.

Detect data changes không thay thế CDC. Cơ chế này dựa vào giá trị audit trong các partition được xét và không phát hiện bản ghi bị xóa vật lý nếu nguồn không để lại dấu vết. Nếu cần phát hiện xóa, dùng soft delete/tombstone hoặc quy trình đối chiếu/backfill riêng.

### 8.5. Giới hạn lịch sử

Nếu policy chỉ refresh 7 ngày gần nhất, một điều chỉnh của tháng trước có thể nằm ngoài refresh window. Detect data changes không nên được hiểu là tự động rà soát vô hạn mọi partition lịch sử.

Chọn một trong các chiến lược:

- Tăng refresh window để bao phủ thời hạn điều chỉnh thông thường.
- Dùng quy trình backfill có mục tiêu cho các kỳ cũ.
- Với môi trường/capacity hỗ trợ, quản lý refresh partition lịch sử qua XMLA/TMSL/TOM.
- Định kỳ full reconciliation nếu quy mô cho phép.

Đối với dữ liệu tài chính, có thể đặt lịch refresh lại tháng đã khóa vào ngày phê duyệt điều chỉnh. Ghi rõ ai có quyền mở lại kỳ và cách lưu vết thay đổi.

## 9. Cập nhật extract tăng dần trong Tableau

Tableau extract hỗ trợ full refresh và incremental refresh. Incremental refresh thông thường lấy các dòng mới dựa trên cột nhận diện dòng mới; nếu dữ liệu cũ được sửa, chỉ append dòng mới là chưa đủ.

### 9.1. Append-only incremental

Trong cấu hình extract:

1. Chọn Data Source → Extract Data.
2. Chọn All rows.
3. Mở Incremental Refresh.
4. Chọn cột nhận diện dòng mới, ví dụ ID tăng dần hoặc thời điểm tạo.
5. Lưu cấu hình và refresh extract.

Cách này phù hợp với nguồn gần như bất biến: giao dịch đã ghi không sửa và không xóa. Nếu nguồn có update lịch sử, cần thêm subrange refresh hoặc full refresh định kỳ.

### 9.2. Subrange refresh

Ở Tableau 2024.2 trở lên, có thể cấu hình Minimum date range to refresh cho incremental extract. Tableau sẽ lấy các dòng mới và làm mới lại một subrange thời gian đã chọn, giúp nhận các thay đổi trong khoảng gần đây.

Ví dụ: đặt 90 ngày để mỗi lần refresh lấy dữ liệu mới và đọc lại các kỳ trong cửa sổ 90 ngày theo cách Tableau diễn giải thời gian. Chọn đơn vị nhỏ nhất phù hợp với nhịp cập nhật, ví dụ Day nếu cần kiểm soát theo ngày.

Subrange không tự giải quyết thay đổi ở mọi thời điểm trong lịch sử. Nếu nguồn sửa dữ liệu của năm trước nhưng cửa sổ chỉ có 90 ngày, cần full refresh hoặc một quy trình tái tạo extract/partition có mục tiêu.

### 9.3. Những giới hạn cần kiểm tra

- Incremental refresh không dùng được với sample extract.
- Cấu hình incremental extract có các giới hạn khi dùng aggregation hoặc filters.
- Thay đổi cấu trúc nguồn như thêm cột có thể cần full extract refresh trước khi tiếp tục incremental.
- Timestamp có độ chính xác cao hơn độ chính xác mà extract lưu giữ có thể gây trùng lặp nếu dùng timestamp làm khóa nhận diện dòng mới.
- Xem Extract History để kiểm tra lần refresh, loại refresh và số dòng được thêm.

Nếu cần nhận biết update/delete lịch sử vượt ngoài subrange, nên xử lý ở warehouse trước khi Tableau đọc extract. Không coi lịch refresh thành công là bằng chứng dữ liệu lịch sử đã được đồng bộ hoàn toàn.

## 10. Incremental PDT trong Looker

Looker có thể xây dựng Persistent Derived Table (PDT) tăng dần nếu database dialect hỗ trợ.

Ba tham số quan trọng:

- increment_key: bắt buộc, xác định grain thời gian của mỗi increment.
- increment_offset: tùy chọn, số kỳ trước được dựng lại cùng lần cập nhật.
- {% incrementcondition %}: bắt buộc với SQL-based PDT để liên kết increment key với cột thời gian trong SQL; không áp dụng cho LookML-based PDT.

Ví dụ SQL-based PDT:

~~~lookml
view: sales_incremental {
  derived_table: {
    sql:
      SELECT
        order_date,
        region,
        SUM(revenue) AS revenue,
        SUM(cost) AS cost
      FROM bi_prod.mart.sales_lines
      WHERE {% incrementcondition %} order_date {% endincrementcondition %}
        AND is_deleted = FALSE
      GROUP BY order_date, region ;;

    increment_key: "order_date"
    increment_offset: 3
    datagroup_trigger: sales_data_updated
  }

  dimension_group: order {
    type: time
    timeframes: [date, week, month, year]
    sql: ${TABLE}.order_date ;;
  }
}
~~~

Trong ví dụ, PDT được xây dựng theo increment key ngày và dựng lại thêm ba kỳ ngày trước đó. Nếu một đơn tháng trước được sửa nhưng đã cũ hơn ba ngày, nó sẽ không tự được đưa vào lần increment này.

### 10.1. Persistence strategy và increment key là hai việc khác nhau

- Persistence strategy quyết định khi nào PDT được kích hoạt build.
- increment_key quyết định kỳ dữ liệu được đọc/thay thế.
- increment_offset mở rộng số kỳ trước cần dựng lại.

Incremental PDT chỉ hỗ trợ các persistence strategy dạng trigger như datagroup_trigger, sql_trigger_value hoặc interval_trigger; không dùng persist_for cho incremental PDT. SQL-based PDT cần định nghĩa bằng tham số sql, không phải sql_create hoặc create_process. Hỗ trợ còn phụ thuộc database dialect.

Lần build đầu tiên vẫn tạo toàn bộ PDT. Các lần tiếp theo mới incremental. Cột thời gian dùng làm increment key nên được partition, index, sort hoặc tối ưu tương ứng ở nguồn để truy vấn kỳ mới và kỳ trước hiệu quả.

### 10.2. Late-arriving và sửa lịch sử

Đặt increment_offset theo độ trễ thực tế:

- Dữ liệu thường đến trễ tối đa 2 ngày: offset 2 hoặc lớn hơn theo quy ước kỳ.
- Có thể sửa lại 1 tuần gần nhất: offset phải bao phủ khoảng đó.
- Có điều chỉnh của tháng/quý đã đóng: cần trigger rebuild/backfill kỳ liên quan hoặc full rebuild.

Offset lớn làm mỗi lần build phải dựng lại nhiều dữ liệu hơn. Không đặt offset dài tùy tiện nếu persistence trigger chạy thường xuyên; hãy cân bằng giữa độ đúng và chi phí.

## 11. Excel, Power Query và Looker Studio

### 11.1. Excel Desktop và Power Query

Power Query trong Excel có thể refresh query, connection, PivotTable và Data Model. Tuy nhiên, không nên mặc định rằng workbook Excel có cùng cơ chế quản lý partition incremental refresh như Power BI semantic model.

Với nguồn lớn hoặc có cập nhật lịch sử:

- Đưa logic CDC/upsert vào database hoặc warehouse.
- Cho Excel đọc view hoặc bảng reporting đã được đồng bộ.
- Nếu dữ liệu nhỏ, có thể nạp lại toàn bộ bảng đầu ra sau khi staging đã chuẩn hóa.
- Không tự append kết quả refresh vào worksheet nếu chưa có khóa chống trùng và quy tắc update/delete.
- Ghi thời điểm refresh, batch ID và trạng thái đối soát trong quy trình vận hành.

### 11.2. Looker Studio

Looker Studio chủ yếu truy vấn data source và áp dụng data freshness/cache. Làm mới cache không phải là CDC, không tự tìm bản ghi bị sửa trong warehouse và không sửa lịch sử ở nguồn.

Nếu báo cáo đọc BigQuery, hãy xử lý insert/update/delete và backfill trong BigQuery trước. Sau đó kiểm tra data freshness hoặc refresh report để người dùng nhận kết quả mới. Nếu cache chưa hết hạn, người dùng có thể chưa thấy thay đổi dù warehouse đã cập nhật.

### 11.3. Không nhầm refresh report với refresh dữ liệu

| Thao tác | Thay đổi điều gì? | Có tự sửa bản ghi lịch sử ở nguồn không? |
|---|---|---|
| Refresh query/warehouse pipeline | Bảng đích và dữ liệu đã xử lý | Có, nếu pipeline có upsert/backfill đúng |
| Power BI incremental refresh | Các partition theo policy | Chỉ trong phạm vi và cơ chế policy |
| Tableau extract refresh | Extract đã lưu | Chỉ các dòng/subrange được cấu hình |
| Looker incremental PDT build | Các increment của PDT | Chỉ kỳ mới và offset được cấu hình |
| Excel refresh | Kết quả query/connection trong workbook | Không tự đồng bộ lịch sử ở nguồn |
| Looker Studio refresh/cache expiry | Kết quả truy vấn report/data source | Không tự sửa lịch sử ở nguồn |

## 12. Quy định backfill và reconciliation

Incremental refresh thường có cửa sổ giới hạn. Cần một quy trình riêng cho thay đổi ngoài cửa sổ.

### 12.1. Backfill theo phạm vi

Khi phát hiện sai số ở tháng 1:

1. Xác định ngày/partition bị ảnh hưởng.
2. Lấy lại dữ liệu đầy đủ từ nguồn cho khoảng ngày đó.
3. Chuẩn hóa và kiểm tra khóa.
4. Tính lại bảng chi tiết hoặc aggregate trong phạm vi.
5. Thay thế partition cũ trong transaction hoặc refresh partition theo công cụ.
6. Đối soát tổng trước/sau và ghi batch ID.

Không chỉ append các dòng sửa vào bảng aggregate nếu chúng cần thay thế số liệu cũ. Ví dụ doanh thu một ngày giảm từ 10.000 xuống 9.500; append thêm -500 có thể cho ra tổng đúng ở một metric, nhưng dễ làm sai count, status, distinct customer và các chiều phân tích khác.

### 12.2. Reconciliation định kỳ

Chọn tần suất đối soát dựa trên rủi ro:

- Hàng ngày: kiểm tra batch mới, số dòng, tổng tiền và lỗi khóa.
- Hàng tuần: so sánh các partition gần đây với nguồn.
- Hàng tháng: kiểm tra kỳ đã khóa, hoàn tiền và điều chỉnh.
- Theo sự kiện: chạy backfill khi hệ thống nguồn phát thông báo sửa dữ liệu lịch sử.

Reconciliation không nhất thiết phải full scan toàn bộ kho dữ liệu. Có thể chọn mẫu hoặc phạm vi partition có rủi ro cao, miễn là quy tắc và coverage được ghi rõ.

### 12.3. Quản lý kỳ đã khóa

Với báo cáo tài chính:

- Xác định thời điểm kỳ được khóa.
- Quy định ai được mở lại kỳ.
- Lưu lý do và bằng chứng điều chỉnh.
- Chạy lại các aggregate và KPI liên quan.
- Ghi nhận phiên bản số liệu trước/sau nếu cần audit.
- Thông báo cho người dùng báo cáo khi số liệu lịch sử thay đổi.

## 13. Kiểm thử tính lặp an toàn và dữ liệu lịch sử

Một incremental job đạt yêu cầu không chỉ chạy thành công. Nó phải chạy lại được, không tạo trùng và giữ kết quả đúng.

### 13.1. Test bắt buộc

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| Initial load | Nạp toàn bộ dữ liệu ban đầu | Đích khớp nguồn |
| New row | Thêm dòng mới có ngày hiện tại | Đích có thêm đúng một dòng |
| Late-arriving row | Thêm dòng mới có ngày nghiệp vụ cũ | Dòng được đặt vào đúng kỳ cũ |
| Update | Sửa Revenue hoặc Status của khóa đã có | Dòng đích được cập nhật, không nhân đôi |
| Soft delete | Gửi tombstone/is_deleted | Dòng bị loại khỏi báo cáo theo quy tắc |
| Hard delete | Xóa nguồn có CDC tombstone | Đích được xóa/đánh dấu theo chính sách |
| Duplicate event | Gửi lại cùng một CDC event | Không tạo thêm bản ghi |
| Out-of-order event | Gửi event cũ sau event mới | Đích giữ phiên bản mới nhất |
| Batch retry | Chạy lại cùng batch | Kết quả không thay đổi |
| Failure before checkpoint | Job lỗi trước khi commit watermark | Lần sau đọc lại batch chưa hoàn tất |
| Historical backfill | Sửa kỳ ngoài lookback | Partition/kỳ cũ được tính lại |
| Partition move | Sửa Event Date của một khóa | Dữ liệu cũ biến mất và dữ liệu mới xuất hiện đúng kỳ |

### 13.2. Đối soát golden dataset

Với dữ liệu ở phần 4, sau khi nhận L005, sửa L003, đổi trạng thái L002 và soft delete L004, kết quả phải là:

| Chỉ số | Expected |
|---|---:|
| Số dòng còn hiệu lực | 4 |
| Order ID duy nhất | 4 |
| Revenue | 590 nghìn VND |
| Cost | 340 nghìn VND |
| Profit | 250 nghìn VND |
| Completed Revenue | 590 nghìn VND |
| Completed Orders | 4 |

Chạy batch lần thứ hai không được thay đổi bất kỳ giá trị nào trong bảng kết quả.

### 13.3. Invariants

Các quan hệ sau giúp phát hiện lỗi:

- Mỗi order_line_id chỉ có một dòng hiện trạng trong bảng current-state.
- Không có bản ghi is_deleted = true trong view báo cáo hoạt động.
- Profit = Revenue − Cost.
- Tổng theo Region bằng tổng toàn bộ nếu Region bao phủ mọi dòng.
- Số đơn duy nhất không lớn hơn số dòng hàng khi mỗi đơn có ít nhất một dòng.
- Không có hai phiên bản source_updated_at cũ hơn ghi đè phiên bản mới hơn.
- Watermark không vượt qua batch chưa commit.

Không yêu cầu tổng theo từng nhóm distinct count phải cộng ra Grand Total nếu một đối tượng có thể xuất hiện ở nhiều nhóm.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Thiếu đơn đến muộn | Incremental filter theo Event Date sau watermark | Đọc delta theo ingestion/CDC time và upsert vào Event Date cũ |
| Doanh thu lịch sử không đổi sau khi nguồn sửa | Chỉ append dòng mới hoặc refresh window quá ngắn | Dùng CDC, overlap, detect changes hoặc backfill |
| Bản ghi bị nhân đôi sau retry | Append-only hoặc thiếu khóa deduplicate | MERGE theo khóa và chọn phiên bản mới nhất |
| Trạng thái Pending không chuyển Complete | Chỉ đọc created_at, không đọc updated_at | Dùng CDC/updated_at và update bản ghi hiện trạng |
| Bản ghi đã xóa vẫn còn trong báo cáo | Không có tombstone hoặc reconciliation | Soft delete, CDC delete event hoặc so sánh snapshot |
| Power BI refresh chạy lâu như full load | Query folding không hoạt động | Kiểm tra RangeStart/RangeEnd, kiểu DateTime và query folding |
| Power BI không thấy sửa kỳ cũ | Partition nằm ngoài refresh range | Tăng window hoặc backfill/refresh partition lịch sử |
| Tableau extract không thấy update cũ | Chỉ append các dòng mới | Cấu hình subrange refresh hoặc full refresh |
| Tableau xuất hiện duplicate timestamp | Độ chính xác nguồn cao hơn precision extract | Dùng khóa ổn định hoặc trường thời gian có precision phù hợp |
| Looker PDT không nhận dữ liệu trễ | increment_offset quá nhỏ | Tăng offset hoặc rebuild kỳ cũ |
| Looker PDT build lại toàn bộ | Increment key/persistence strategy không phù hợp | Kiểm tra increment_key, trigger và dialect |
| Watermark nhảy qua batch lỗi | Cập nhật checkpoint trước khi commit đích | Chỉ commit watermark sau merge và reconciliation |
| Tổng aggregate sai sau backfill | Staging chỉ chứa delta nhưng quy trình lại thay partition | Tính lại toàn bộ partition trước khi thay |

## 15. Bài thực hành: thiết kế incremental refresh có sửa lịch sử

Một nhóm BI nhận dữ liệu Sales Lines theo batch hằng ngày. Bảng có grain một dòng hàng và khóa Order Line ID. Dữ liệu gồm Order Date, Region, Status, Revenue và Cost. Nguồn gửi CDC event với Source Updated At, Ingested At, Change Sequence và Is Deleted.

Trạng thái ban đầu đã nạp:

| Order Line ID | Order ID | Order Date | Region | Status | Revenue | Cost |
|---|---|---|---|---|---:|---:|
| L001 | O100 | 2026-01-03 | North | Complete | 100 | 60 |
| L002 | O101 | 2026-01-05 | North | Pending | 200 | 120 |
| L003 | O102 | 2026-01-08 | South | Complete | 150 | 90 |
| L004 | O103 | 2026-01-28 | South | Complete | 80 | 40 |

Sau đó nguồn gửi:

- 05/02: insert L005 có Order Date 30/01, Revenue 120, Cost 70.
- 06/02: update L003 Revenue từ 150 thành 170.
- 07/02: update L002 Status từ Pending thành Complete.
- 08/02: soft delete L004.

Yêu cầu:

1. Chỉ ra vì sao lọc theo Order Date > 31/01 sẽ bỏ sót dữ liệu.
2. Đề xuất watermark và overlap window.
3. Xác định khóa deduplicate và cách chọn event mới nhất.
4. Viết logic MERGE hoặc pseudocode xử lý insert/update/tombstone.
5. Nêu cách xử lý nếu bảng fact partition theo Order Date.
6. Đề xuất policy Power BI với partition date và cột Detect data changes.
7. Đề xuất cách dùng subrange refresh trong Tableau hoặc increment_offset trong Looker.
8. Tính expected result sau khi xử lý mọi thay đổi.
9. Đề xuất test cho batch retry, event đến sai thứ tự và sửa dữ liệu ngoài lookback.
10. Quy định khi nào cần backfill hoặc full reconciliation.

### Gợi ý tự đối chiếu

- Watermark nên dựa trên Ingested At hoặc CDC sequence; Order Date vẫn dùng cho báo cáo theo kỳ.
- MERGE theo Order Line ID; nếu có nhiều event cùng khóa trong batch, chọn phiên bản mới nhất theo Source Updated At/Change Sequence.
- Nếu partition theo Order Date, thay đổi một dòng phải cập nhật partition cũ; nếu ngày nghiệp vụ thay đổi, cần xử lý cả partition cũ và mới.
- Expected active rows = **4**.
- Revenue = **590 nghìn VND**.
- Cost = **340 nghìn VND**.
- Profit = **250 nghìn VND**.
- Completed Orders = **4**.
- Chạy lại cùng batch phải giữ nguyên kết quả.
- Thay đổi ngoài lookback cần backfill/refresh partition hoặc reconciliation theo phạm vi.

## 16. Checklist trước khi phát hành

### Thiết kế incremental

- [ ] Grain và khóa duy nhất được xác định.
- [ ] Event date, created at, updated at và ingested at được phân biệt.
- [ ] Watermark không dựa duy nhất vào ngày nghiệp vụ.
- [ ] Overlap/lookback được chọn từ dữ liệu độ trễ thực tế.
- [ ] Có deduplicate và quy tắc chọn phiên bản mới nhất.
- [ ] Có checkpoint chỉ cập nhật sau khi batch thành công.
- [ ] Retry không tạo dòng trùng.

### Lịch sử và xóa dữ liệu

- [ ] Có cách xử lý late-arriving rows.
- [ ] Có cách xử lý update bản ghi đã nạp.
- [ ] Có tombstone/CDC hoặc quy trình nhận diện delete.
- [ ] Có chính sách thay đổi khóa và ngày nghiệp vụ.
- [ ] Có backfill cho thay đổi ngoài lookback.
- [ ] Có reconciliation định kỳ.

### Công cụ và vận hành

- [ ] Power BI RangeStart/RangeEnd và query folding đã được kiểm tra nếu sử dụng.
- [ ] Power BI Detect data changes dùng cột audit phù hợp; không giả định phát hiện hard delete.
- [ ] Tableau incremental extract có subrange phù hợp hoặc lịch full refresh.
- [ ] Looker incremental PDT có dialect/persistence strategy hỗ trợ và offset hợp lý.
- [ ] Excel/Looker Studio không bị nhầm refresh/cache với CDC.
- [ ] Có kiểm thử initial load, insert, update, delete, retry, out-of-order và backfill.
- [ ] Tổng doanh thu, chi phí, lợi nhuận, số đơn và số dòng khớp expected result.
- [ ] Có người sở hữu watermark, lịch refresh và quy trình mở lại kỳ.

## Ghi nhớ

**Incremental refresh chỉ an toàn khi biết dữ liệu nào mới, dữ liệu nào đã sửa và dữ liệu nào bị xóa.** Phân biệt ngày nghiệp vụ với thời điểm cập nhật/ingest; dùng watermark, overlap và khóa ổn định; merge theo phiên bản mới nhất; lưu tombstone cho delete; backfill những kỳ nằm ngoài cửa sổ. Power BI, Tableau và Looker có cơ chế incremental riêng với giới hạn riêng. Hãy kiểm thử insert, update, delete, late-arriving, retry và lịch sử trước khi phát hành quy trình cập nhật báo cáo BUSINESS_INTELLIGENCE.

## Tài liệu tham khảo

- [Microsoft Learn — Incremental refresh and real-time data in Power BI](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-overview)
- [Microsoft Learn — Configure incremental refresh for semantic models](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-configure)
- [Microsoft Learn — Troubleshoot incremental refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-troubleshoot)
- [Tableau Help — Refresh Extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm)
- [Google Cloud — Incremental PDTs in Looker](https://docs.cloud.google.com/looker/docs/incremental-pdts)
- [Google Cloud — Update partitioned table data using DML](https://docs.cloud.google.com/bigquery/docs/using-dml-with-partitioned-tables)
- [Google Cloud — BigQuery DML syntax and MERGE](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/dml-syntax)
- [Google Cloud — Introduction to partitioned tables](https://docs.cloud.google.com/bigquery/docs/partitioned-tables)
