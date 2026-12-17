# Kiểm soát cập nhật đồng thời và tránh công bố dữ liệu chưa hoàn chỉnh

> **Chương:** Cập nhật báo cáo  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích rủi ro khi nhiều tiến trình cùng cập nhật một dataset hoặc công bố một báo cáo.
- Phân biệt nạp dữ liệu, kiểm tra dữ liệu và công bố dữ liệu cho người dùng.
- Thiết kế quy trình refresh có trạng thái và điều kiện chuyển bước rõ ràng.
- Dùng single-writer, lock, lease hoặc fencing token để ngăn job cũ ghi đè kết quả mới.
- Thiết kế staging, validation và publish theo cách nguyên tử.
- Làm cho retry an toàn bằng idempotency key, deduplication và upsert/partition replacement.
- Chỉ tiến watermark sau khi batch được kiểm tra và công bố thành công.
- Đồng bộ nhiều nguồn theo snapshot hoặc mốc dữ liệu đã thống nhất.
- Xử lý lỗi, rollback, dữ liệu đến muộn và refresh chồng lấn.
- Kiểm thử để chứng minh báo cáo không hiển thị dữ liệu một phần hoặc trộn nhiều phiên bản.

## 2. Vấn đề cần giải quyết: dữ liệu đang cập nhật nhưng báo cáo đã được đọc

Một báo cáo BI thường phụ thuộc vào nhiều bảng hoặc nguồn: giao dịch bán hàng, khách hàng, sản phẩm, tồn kho, ngân sách và tỷ giá. Các nguồn có thể được nạp ở những thời điểm khác nhau. Nếu báo cáo đọc đúng lúc một batch đang ghi dở, người dùng có thể nhìn thấy trạng thái không hoàn chỉnh.

Ví dụ, một job làm mới bảng doanh thu tháng đang ghi 12 phân vùng ngày. Sau khi ghi xong 7 phân vùng, dashboard bắt đầu truy vấn bảng đích. Báo cáo có thể hiển thị 7 ngày mới và 5 ngày cũ. Tổng số liệu vẫn có vẻ hợp lý nhưng thực tế là hỗn hợp của hai phiên bản.

Một rủi ro khác xuất hiện khi hai job chạy đồng thời:

- Job A bắt đầu trước, đọc snapshot nguồn cũ nhưng xử lý lâu.
- Job B bắt đầu sau, đọc dữ liệu mới hơn và công bố trước.
- Job A hoàn tất muộn và ghi đè kết quả mới bằng snapshot cũ.

Nếu không có điều phối, kết quả cuối cùng có thể lùi dữ liệu dù cả hai job đều báo thành công.

### 2.1. Bốn nguyên tắc cốt lõi

1. **Một writer tại một thời điểm cho cùng phạm vi dữ liệu:** điều phối để hai job không cùng sửa một dataset hoặc partition theo cách xung đột.
2. **Nạp vào vùng chưa công bố:** dữ liệu mới được ghi vào staging hoặc phiên bản riêng.
3. **Kiểm tra trước khi publish:** chỉ công bố khi batch đáp ứng điều kiện đầy đủ và đúng.
4. **Chuyển phiên bản nguyên tử:** người đọc thấy toàn bộ phiên bản cũ hoặc toàn bộ phiên bản mới, không thấy trạng thái ghi dở.

Các nguyên tắc này áp dụng cho full refresh, incremental refresh, extract và bảng tổng hợp phục vụ dashboard.

## 3. Phân biệt refresh, validation và publish

Không nên xem refresh là một thao tác duy nhất. Một quy trình có ít nhất ba giai đoạn:

| Giai đoạn | Mục đích | Người dùng báo cáo có được đọc dữ liệu mới? |
|---|---|---|
| **Refresh / Load** | Lấy dữ liệu từ nguồn và nạp vào staging | Chưa |
| **Validation** | Kiểm tra đầy đủ, khóa, số dòng, tổng kiểm soát và quy tắc nghiệp vụ | Chưa |
| **Publish** | Đưa phiên bản đã đạt kiểm tra thành phiên bản đang hoạt động | Có, sau khi publish hoàn tất |

Một batch đã nạp xong chưa chắc đã đủ dữ liệu. Một batch vượt qua kiểm tra kỹ thuật chưa chắc đã đạt quy tắc nghiệp vụ. Chỉ trạng thái `PUBLISHED` mới cho phép dashboard coi batch đó là phiên bản chính thức.

### 3.1. Trạng thái quy trình đề xuất

~~~text
QUEUED
  -> LOCKED
  -> EXTRACTING
  -> STAGED
  -> VALIDATING
  -> READY_TO_PUBLISH
  -> PUBLISHING
  -> PUBLISHED

Bất kỳ bước nào có lỗi:
  -> FAILED
  -> RETRY_PENDING (nếu lỗi có thể thử lại)
  -> QUEUED
~~~

Ý nghĩa:

- `QUEUED`: đã lên lịch, đang chờ tài nguyên hoặc lượt chạy.
- `LOCKED`: đã giành quyền cập nhật phạm vi dữ liệu.
- `EXTRACTING`: đang lấy dữ liệu nguồn.
- `STAGED`: dữ liệu đã nằm trong vùng tạm, chưa được báo cáo sử dụng.
- `VALIDATING`: đang chạy các kiểm tra.
- `READY_TO_PUBLISH`: mọi điều kiện bắt buộc đã đạt.
- `PUBLISHING`: đang chuyển phiên bản.
- `PUBLISHED`: phiên bản mới đã có hiệu lực.
- `FAILED`: lần chạy thất bại; không được coi là dữ liệu mới đã công bố.
- `RETRY_PENDING`: đang chờ thử lại theo chính sách.

Không chuyển thẳng từ `EXTRACTING` sang `PUBLISHED`. Phải có cổng kiểm tra và dấu mốc công bố rõ ràng.

## 4. Nhận diện các tình huống cập nhật đồng thời

### 4.1. Hai lịch refresh chồng lấn

Ví dụ lịch chạy mỗi giờ nhưng một lần refresh kéo dài 75 phút. Lần chạy lúc 10:00 vẫn chưa xong khi lịch 11:00 bắt đầu. Hai job có thể cùng ghi bảng, cùng xử lý partition hoặc cùng refresh một semantic model.

Cách xử lý:

- Không khởi chạy lượt mới nếu lượt trước cùng phạm vi vẫn đang hoạt động.
- Đưa lượt mới vào queue hoặc gộp nhiều yêu cầu thành một lượt chạy mới nhất.
- Đặt timeout và cảnh báo nếu job giữ lock quá lâu.
- Chỉ cho phép chạy song song khi phạm vi dữ liệu độc lập và đã chứng minh không ghi đè nhau.

### 4.2. Job cũ hoàn tất sau job mới

Giả sử:

| Job | Thời điểm bắt đầu | Snapshot nguồn | Thời điểm hoàn tất |
|---|---|---|---|
| A | 01:00 | Phiên bản 41 | 02:20 |
| B | 01:10 | Phiên bản 42 | 01:50 |

Nếu B publish lúc 01:50, sau đó A publish lúc 02:20, dữ liệu phiên bản 41 sẽ ghi đè phiên bản 42. Kiểm tra job thành công là chưa đủ; cần kiểm tra job có còn quyền công bố phiên bản hiện hành hay không.

Dùng số phiên bản tăng đơn điệu (generation/fencing token) hoặc so sánh source watermark trước khi publish. Job có token cũ hơn token đã được cấp sau đó phải bị từ chối công bố.

### 4.3. Hai batch cùng nạp một khoảng dữ liệu

Ví dụ cả hai job đều nạp ngày 15/02. Nếu dùng append mà không có khóa chống trùng, cùng một giao dịch có thể xuất hiện hai lần. Nếu dùng delete/insert không có transaction, người đọc có thể thấy partition rỗng giữa hai thao tác.

Giải pháp là xác định khóa nghiệp vụ, dùng idempotent merge hoặc thay thế partition theo transaction/atomic swap được database hỗ trợ.

### 4.4. Nhiều nguồn cập nhật không cùng thời điểm

Dashboard có thể kết hợp Sales cập nhật lúc 02:00, Inventory lúc 03:30 và Exchange Rate lúc 06:00. Nếu chỉ hiển thị một timestamp chung, người dùng có thể tưởng mọi nguồn cùng mới đến 06:00.

Cần lưu thời điểm dữ liệu của từng nguồn, xác định mốc `as_of` mà báo cáo được phép công bố và hiển thị freshness theo nguồn khi cần.

## 5. Thiết kế cơ chế single-writer và lock

Single-writer nghĩa là tại một thời điểm chỉ một tiến trình được quyền publish vào cùng dataset hoặc phạm vi partition. Các job khác phải chờ, bị từ chối hoặc chạy ở phạm vi độc lập.

### 5.1. Lock theo dataset hoặc partition

Có thể tạo bảng điều phối:

| dataset_key | owner_run_id | lease_until | fencing_token |
|---|---|---|---:|
| sales_mart | run-20250215-01 | 2025-02-15 02:30 | 42 |

- `dataset_key`: phạm vi cần khóa, ví dụ sales_mart hoặc sales_mart:2025-02.
- `owner_run_id`: job đang sở hữu lock.
- `lease_until`: thời điểm hết hạn quyền giữ lock.
- `fencing_token`: số tăng dần mỗi lần cấp quyền mới.

Nếu refresh Sales theo tháng và refresh Inventory độc lập, có thể dùng lock riêng cho từng dataset. Nếu hai job cùng sửa một bảng tổng hợp chung, phải khóa ở phạm vi chung hoặc điều phối dependency.

### 5.2. Lease và fencing token

Lock vĩnh viễn có thể bị kẹt nếu worker chết trước khi nhả lock. Lease cho phép quyền sở hữu hết hạn sau một khoảng thời gian; worker đang chạy phải heartbeat để gia hạn.

Tuy nhiên, chỉ dựa vào thời hạn lease chưa đủ. Một worker cũ có thể bị treo, lease hết hạn, worker mới nhận lock rồi worker cũ tỉnh lại và tiếp tục publish.

Fencing token giải quyết tình huống này:

1. Mỗi lần cấp lock mới, tăng token, ví dụ 42 rồi 43.
2. Job giữ token 42 không được publish nếu token hiện hành đã là 43.
3. Trước khi publish, hệ thống kiểm tra token của job vẫn là token được phép.
4. Database hoặc tầng publish phải thực thi điều kiện này; chỉ kiểm tra ở scheduler rồi bỏ qua khi ghi là chưa đủ.

### 5.3. Pseudocode cấp lock

Ví dụ logic ở mức khái niệm:

~~~sql
BEGIN;

UPDATE ops.refresh_lock
SET owner_run_id = :run_id,
    lease_until = :lease_deadline,
    fencing_token = fencing_token + 1
WHERE dataset_key = :dataset_key
  AND (owner_run_id IS NULL OR lease_until < CURRENT_TIMESTAMP);

-- Chỉ tiếp tục nếu đúng một dòng được cập nhật.
-- Đọc fencing_token mới trong cùng giao dịch.

COMMIT;
~~~

Cú pháp, cách khóa dòng và cách lấy token phụ thuộc database. Nếu số dòng cập nhật bằng 0, job không sở hữu lock và phải chờ hoặc kết thúc với trạng thái `SKIPPED/QUEUED`; không tự ghi dữ liệu đích.

### 5.4. Chọn phạm vi khóa

Khóa quá rộng làm giảm khả năng chạy song song; khóa quá hẹp có thể bỏ sót xung đột. Hãy xác định:

- Những bảng/partition nào job sẽ ghi.
- Các job nào đọc hoặc ghi cùng dữ liệu.
- Bảng tổng hợp hoặc semantic model nào phụ thuộc chúng.
- Hai job có thể ghi các partition khác nhau an toàn không.
- Việc publish có cần chuyển một con trỏ phiên bản dùng chung không.

## 6. Làm cho retry an toàn bằng idempotency

Retry cần thiết vì lỗi mạng, database tạm ngừng, API timeout hoặc worker bị gián đoạn. Nhưng retry một batch không idempotent có thể tạo dữ liệu trùng.

### 6.1. Idempotent nghĩa là gì?

Một thao tác idempotent có thể được thực hiện lại với cùng đầu vào mà kết quả cuối không bị nhân đôi hoặc sai lệch.

Ví dụ, append lại 1.000 dòng giao dịch hai lần sẽ tạo 2.000 dòng nếu không chống trùng. Merge theo khóa giao dịch có thể cập nhật bản ghi đã có và chỉ thêm bản ghi chưa có.

### 6.2. Dùng run_id và business key

Mỗi lần chạy cần có `run_id` duy nhất để theo dõi batch. Mỗi bản ghi cần khóa nghiệp vụ ổn định, ví dụ `transaction_id` hoặc `order_item_id`.

Staging nên lưu thêm metadata:

- `run_id`.
- `source_system`.
- `source_batch_id` hoặc file identifier.
- `ingested_at`.
- `source_sequence` hoặc source offset.
- `business_key`.
- Các cột dữ liệu nghiệp vụ.

Không dùng run_id thay cho business key. Một giao dịch có thể xuất hiện trong nhiều lần chạy nhưng vẫn là cùng một giao dịch.

### 6.3. MERGE theo khóa nghiệp vụ

Ví dụ minh họa:

~~~sql
MERGE INTO mart.fact_sales AS target
USING (
  SELECT *
  FROM staging.fact_sales
  WHERE run_id = :run_id
) AS source
ON target.order_item_id = source.order_item_id
WHEN MATCHED THEN UPDATE SET
  target.net_sales = source.net_sales,
  target.updated_at = CURRENT_TIMESTAMP
WHEN NOT MATCHED THEN INSERT (
  order_item_id, order_id, net_sales, updated_at
) VALUES (
  source.order_item_id, source.order_id,
  source.net_sales, CURRENT_TIMESTAMP
);
~~~

Đây là mẫu SQL khái niệm; cú pháp MERGE khác nhau theo database. Trước khi merge, phải kiểm tra staging không có nhiều dòng cùng order_item_id, vì khóa nguồn trùng có thể làm kết quả merge không xác định hoặc gây lỗi.

### 6.4. Chống xử lý lặp cả batch

Có thể lưu bảng `processed_batches` với khóa duy nhất `(source_system, source_batch_id)`. Trước khi xử lý, kiểm tra batch đã được công bố hay chưa.

- Nếu batch đã `PUBLISHED`, retry phải trả về kết quả đã xử lý hoặc bỏ qua an toàn.
- Nếu batch mới chỉ `STAGED`, có thể tiếp tục validation hoặc publish theo run hiện tại.
- Nếu batch `FAILED`, chỉ retry sau khi xác định bước có thể chạy lại an toàn.
- Không append lại toàn bộ batch chỉ vì client không nhận được phản hồi cuối cùng; publish có thể đã thành công dù client timeout.

## 7. Nạp dữ liệu vào staging trước khi công bố

Staging là vùng chứa dữ liệu mới trong lúc đang nạp và kiểm tra. Người dùng báo cáo không nên truy vấn staging như nguồn chính thức.

### 7.1. Tách vùng dữ liệu

~~~text
Nguồn giao dịch / file / API
          |
          v
     STAGING (run_id)
          |
          v
   VALIDATION GATES
          |
          v
  PUBLISH / ATOMIC SWITCH
          |
          v
   MART / REPORTING VIEW
          |
          v
      DASHBOARD
~~~

Mỗi run có thể dùng staging table riêng hoặc chung table có cột run_id. Dùng run_id giúp truy vết dữ liệu, chạy song song các bước chuẩn bị độc lập và dọn dẹp batch cũ.

### 7.2. Không xóa bảng đang phục vụ người đọc trước khi nạp xong

Một anti-pattern:

1. Xóa dữ liệu hiện hành.
2. Nạp dữ liệu mới từng phần.
3. Dashboard đọc trong lúc nạp.
4. Job lỗi giữa chừng.

Người dùng có thể thấy bảng rỗng hoặc thiếu dữ liệu. Hãy giữ phiên bản đang publish nguyên vẹn trong suốt quá trình staging và validation.

### 7.3. Hai cách công bố phổ biến

**Cách A — Transactional replace**

Trong một transaction được database hỗ trợ:

1. Xác nhận lock và token.
2. Thay dữ liệu của phạm vi cần refresh.
3. Cập nhật metadata/watermark công bố.
4. Commit.

Nếu transaction rollback, người đọc tiếp tục thấy phiên bản trước.

**Cách B — Versioned table và pointer switch**

1. Nạp dữ liệu vào bảng phiên bản mới, ví dụ `sales_v43`.
2. Kiểm tra đầy đủ.
3. Cập nhật metadata pointer `published_version` từ 42 sang 43 bằng thao tác nguyên tử.
4. Reporting view đọc phiên bản được pointer chỉ định.
5. Dọn phiên bản cũ sau thời gian lưu giữ.

Cách này hữu ích khi cần giữ snapshot cũ để rollback hoặc khi việc thay thế dữ liệu lớn không phù hợp một transaction dài. Cần bảo đảm pointer và bảng phiên bản được quản lý nhất quán.

## 8. Publish nguyên tử và giữ báo cáo nhất quán

Atomic publish nghĩa là người đọc chỉ nhìn thấy phiên bản hoàn chỉnh trước hoặc phiên bản hoàn chỉnh sau. Không có trạng thái ở giữa được coi là chính thức.

### 8.1. Transaction cho incremental partition

Ví dụ thay thế một partition ngày:

~~~sql
BEGIN;

-- Xác nhận fencing token của run vẫn còn hiệu lực.
-- Kiểm tra batch đã qua validation.

DELETE FROM mart.fact_sales
WHERE sales_date = :refresh_date;

INSERT INTO mart.fact_sales (
  order_item_id, order_id, sales_date, net_sales
)
SELECT
  order_item_id, order_id, sales_date, net_sales
FROM staging.fact_sales
WHERE run_id = :run_id
  AND sales_date = :refresh_date;

UPDATE ops.refresh_control
SET committed_watermark = :new_watermark,
    published_run_id = :run_id,
    published_at = CURRENT_TIMESTAMP
WHERE dataset_key = 'sales_mart'
  AND current_fencing_token = :fencing_token;

-- Nếu metadata không được cập nhật đúng một dòng, rollback.
COMMIT;
~~~

Đây là pseudocode; cần kiểm tra số dòng cập nhật metadata và rollback nếu token không còn hợp lệ. Không phải mọi database hoặc bảng ngoài hệ thống giao dịch đều hỗ trợ cùng mức atomicity.

### 8.2. Đổi pointer phiên bản

Nếu dùng versioned table, reporting view có thể đọc theo `published_version`. Chỉ cập nhật pointer sau khi bảng mới đã được kiểm tra.

Ví dụ metadata lịch sử:

| dataset_key | published_version | published_run_id | published_at |
|---|---:|---|---|
| sales_mart | 42 | run-042 | 2025-02-14 02:10 |
| sales_mart | 43 | run-043 | 2025-02-15 02:15 |

Trong thực tế chỉ có một dòng hiện hành cho dataset; bảng trên minh họa lịch sử thay đổi. Dashboard cần đọc một version nhất quán trong suốt truy vấn, không đọc pointer ở đầu rồi đọc bảng của version khác giữa chừng.

### 8.3. Thứ tự publish và cache

Thứ tự thường cần là:

1. Commit dữ liệu phiên bản mới.
2. Cập nhật published version và watermark.
3. Làm mới hoặc vô hiệu hóa cache liên quan theo chính sách nền tảng.
4. Xác nhận dashboard truy vấn được phiên bản mới.
5. Đánh dấu job `PUBLISHED` và gửi thông báo hoàn tất.

Nếu xóa cache trước khi dữ liệu commit, người dùng có thể kích hoạt truy vấn trong lúc dữ liệu chưa sẵn sàng. Nếu thông báo thành công trước khi pointer được cập nhật, trạng thái vận hành sẽ không phản ánh dữ liệu thực tế.

## 9. Incremental refresh, full refresh và watermark

### 9.1. Full refresh

Full refresh thay toàn bộ tập dữ liệu trong phạm vi đã định. Quy trình an toàn:

1. Chụp hoặc xác định snapshot nguồn.
2. Nạp toàn bộ dữ liệu vào staging/version mới.
3. Kiểm tra số dòng, khóa, tổng kiểm soát và độ bao phủ.
4. Publish bằng transaction hoặc pointer switch.
5. Chỉ dọn bản cũ sau khi phiên bản mới được xác nhận.

Full refresh đơn giản về logic nhưng có thể tốn tài nguyên và kéo dài thời gian. Không ghi đè trực tiếp bảng đang phục vụ báo cáo khi chưa có cơ chế atomic.

### 9.2. Incremental refresh

Incremental refresh chỉ xử lý phần dữ liệu mới hoặc thay đổi kể từ watermark. Phải xác định rõ:

- Khóa dùng để nhận diện bản ghi.
- Cột thời gian hay source offset dùng làm cursor.
- Cách xử lý update và delete.
- Khoảng lookback cho dữ liệu đến muộn.
- Phạm vi partition được thay thế.
- Điều kiện commit watermark.

### 9.3. Watermark chỉ tiến sau publish

Watermark là mốc nguồn đã được xử lý và công bố thành công. Không cập nhật watermark ngay khi extract xong.

Ví dụ:

- Watermark đã công bố: source sequence 880000.
- Batch mới chứa sequence 880001–889999.
- Extract và staging hoàn tất.
- Validation thất bại vì thiếu một file vùng South.
- Watermark phải giữ ở 880000.

Sau khi lấy đủ file, kiểm tra đạt và publish thành công, watermark mới được chuyển lên 889999. Nếu tăng watermark sớm, lần chạy sau có thể bỏ qua dữ liệu chưa từng được công bố.

### 9.4. Dữ liệu đến muộn

Không phải lúc nào `MAX(event_time)` cũng là watermark an toàn. Một giao dịch có event_time ngày hôm qua có thể đến nguồn hôm nay. Nếu chỉ đọc event_time lớn hơn mốc cũ, bản ghi đến muộn có thể bị bỏ sót.

Có thể dùng source ingestion sequence/CDC offset làm cursor và kết hợp:

- Lookback window để đọc lại một khoảng thời gian.
- Upsert theo business key.
- Reprocess partition còn có khả năng thay đổi.
- Lưu event_time riêng với ingested_at.
- Đặt chính sách chốt kỳ và quy trình điều chỉnh sau chốt.

Watermark phản ánh dữ liệu đã commit, không đơn giản là timestamp lớn nhất nhìn thấy trong một lần extract.

## 10. Đồng bộ nhiều nguồn và tránh snapshot hỗn hợp

Một dashboard có thể kết hợp Sales, Product, Customer, Budget và Exchange Rate. Nếu mỗi nguồn refresh riêng, báo cáo phải xác định điều kiện để coi tập dữ liệu là nhất quán.

### 10.1. Xác định mốc dữ liệu cho từng nguồn

| Nguồn | Mốc dữ liệu | Trạng thái |
|---|---|---|
| Sales | Đến 2025-02-15 01:45 | Đã nạp |
| Product | Phiên bản 2025-02-15-01 | Đã nạp |
| Customer | Đến 2025-02-15 01:30 | Đã nạp |
| Exchange Rate | Ngày 2025-02-14 | Đã nạp |
| Budget | Phiên bản kế hoạch FY2025 v3 | Đã nạp |

Không nhất thiết mọi nguồn có cùng timestamp. Cần xác định quy tắc as-of theo nghiệp vụ: tỷ giá ngày giao dịch, budget version đã phê duyệt và Sales đến mốc ingestion nào.

### 10.2. Dependency graph

~~~text
Refresh Sales ----\
Refresh Product ---+--> Validate Sales Mart --> Publish Sales Mart
Refresh Customer --/             |
                                  v
Refresh Budget ----------------> Validate Executive Dataset
Refresh FX --------------------> /           |
                                              v
                                      Publish Dashboard Data
~~~

Chỉ bắt đầu bước tổng hợp khi các nguồn bắt buộc đã đạt mốc dữ liệu yêu cầu. Nguồn không bắt buộc có thể dùng phiên bản gần nhất nhưng phải gắn freshness và thông báo rõ.

### 10.3. Chính sách khi một nguồn bị trễ

Chọn trước một trong các cách:

- **Block publish:** nguồn bắt buộc chưa đạt thì không công bố dataset kết hợp.
- **Publish degraded:** chỉ áp dụng khi nghiệp vụ cho phép, hiển thị rõ nguồn nào cũ và chỉ số nào bị ảnh hưởng.
- **Dùng snapshot đã phê duyệt gần nhất:** chỉ khi chính sách cho phép và có nhãn as-of rõ ràng.

Không âm thầm dùng dữ liệu cũ rồi gắn timestamp chung mới hơn.

## 11. Cổng kiểm tra trước khi publish

Validation gate là tập điều kiện bắt buộc để batch được phép công bố.

### 11.1. Kiểm tra tính đầy đủ

- Đã nhận đủ file, partition hoặc trang API theo manifest.
- Đã đọc hết phạm vi source offset dự kiến.
- Không còn trang phân trang API chưa lấy.
- Số dòng nằm trong ngưỡng hợp lý so với lịch sử.
- Tất cả nguồn bắt buộc đã đạt mốc freshness.

### 11.2. Kiểm tra tính duy nhất và hợp lệ

- Primary key không null.
- Không có duplicate business key ngoài quy tắc cho phép.
- Foreign key tham chiếu được dimension hợp lệ.
- Kiểu dữ liệu và schema đúng hợp đồng.
- Giá trị ngày, tiền tệ và mã trạng thái hợp lệ.
- Không có giá trị bất thường vượt ngưỡng nghiệp vụ mà chưa được giải thích.

### 11.3. Kiểm tra tổng kiểm soát

Có thể đối chiếu:

- Row count theo nguồn và partition.
- Tổng Sales, Quantity, Cost hoặc Amount.
- Số đơn duy nhất.
- Số khách hàng duy nhất.
- Min/max event time hoặc ingestion sequence.
- Số dòng insert/update/delete.
- Tổng theo Region hoặc Currency.
- Hash/checksum nếu hệ thống hỗ trợ và quy tắc tạo hash ổn định.

Không dùng một row count đơn lẻ làm bằng chứng đầy đủ. Số dòng có thể bằng nhau dù một số giao dịch bị thay bằng giao dịch khác.

### 11.4. Hard gate và warning

| Loại | Ví dụ | Hành động |
|---|---|---|
| Hard gate | Thiếu partition bắt buộc | Chặn publish |
| Hard gate | Duplicate primary key | Chặn publish hoặc quarantine theo quy tắc đã duyệt |
| Hard gate | Tổng kiểm soát lệch ngoài tolerance | Chặn publish |
| Hard gate | Schema breaking change | Chặn publish |
| Warning | Số dòng giảm nhẹ trong ngưỡng cảnh báo | Cho phép nếu owner/chính sách cho phép |
| Warning | Một nguồn tùy chọn chậm | Publish degraded nếu được phê duyệt và có nhãn |

Ngưỡng phải được định nghĩa trước, theo nguồn và loại dữ liệu. Không tự nới tolerance sau khi batch thất bại.

## 12. Xử lý lỗi, retry và rollback

### 12.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient | Timeout mạng, database tạm bận, API 503 | Retry có giới hạn và backoff |
| Data quality | Thiếu khóa, duplicate, tổng lệch | Dừng publish, cách ly và điều tra |
| Schema | Cột đổi tên hoặc kiểu không tương thích | Dừng, cập nhật schema có kiểm soát |
| Permission | Token hết hạn, quyền bị thu hồi | Dừng và sửa quyền/credential |
| Concurrency | Không lấy được lock hoặc token đã cũ | Chờ lượt hoặc bỏ lượt cũ |
| Capacity | Hết dung lượng hoặc vượt quota | Dừng an toàn, giải phóng tài nguyên hoặc điều chỉnh lịch |

### 12.2. Retry có giới hạn

Dùng exponential backoff và jitter cho lỗi tạm thời:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Ví dụ thời gian chờ cơ sở 10 giây, 20 giây, 40 giây, sau đó giới hạn ở 5 phút. Số lần retry tối đa phải được cấu hình theo SLA và loại lỗi.

Không retry vô hạn. Không retry lỗi dữ liệu hoặc schema như thể đó là lỗi mạng.

### 12.3. Retry từ checkpoint

Nếu bước extract hoàn tất và staging đã được xác nhận nguyên vẹn, có thể retry validation mà không cần extract lại. Nếu publish thành công nhưng client timeout trước khi nhận phản hồi, cần kiểm tra run_id/published version trước khi chạy lại.

Không giả định timeout đồng nghĩa transaction chưa commit.

### 12.4. Rollback và giữ bản publish trước

Nếu validation thất bại, staging bị lỗi hoặc publish không hoàn tất:

- Giữ nguyên published version trước.
- Không tăng watermark.
- Đánh dấu run là FAILED hoặc RETRY_PENDING.
- Lưu log, lỗi và metadata của run.
- Dọn staging sau thời hạn lưu giữ hoặc sau khi điều tra xong.
- Thông báo trạng thái freshness nếu dữ liệu cũ vượt SLA.

Nếu lỗi phát hiện sau publish, dùng quy trình rollback sang version đã biết tốt hoặc publish một bản sửa mới. Không sửa dữ liệu production thủ công mà không lưu dấu vết.

## 13. Điều phối lịch và tránh refresh chồng lấn

### 13.1. Lập lịch theo dependency và thời lượng

Không xếp mọi job vào cùng một phút nếu chúng cùng dùng database hoặc phụ thuộc nhau.

| Job | Lịch minh họa | Phụ thuộc |
|---|---|---|
| Extract Sales | 01:00 | Nguồn giao dịch |
| Extract Product/Customer | 01:15 | Nguồn master data |
| Validate staging | Sau khi extract bắt buộc xong | Sales, Product, Customer |
| Publish Sales Mart | Sau validation | Staging đã đạt |
| Refresh semantic model | Sau publish mart | Sales Mart |
| Refresh dashboard cache/extract | Sau semantic model nếu cần | Semantic model |
| Health check | Sau refresh cuối | Tất cả bước publish |

Thời gian thực tế dựa trên duration và SLA. Nếu job kéo dài hơn lịch, scheduler phải queue hoặc skip theo chính sách thay vì tự tạo nhiều bản chạy chồng lấn.

### 13.2. Queue, coalesce và skip

Khi có nhiều yêu cầu refresh:

- **Queue:** xếp từng yêu cầu theo thứ tự.
- **Coalesce:** gộp nhiều yêu cầu thành một lần chạy mới nhất nếu có thể hợp nhất.
- **Skip:** bỏ lượt mới nếu dữ liệu nguồn chưa thay đổi hoặc lượt trước đang chạy.
- **Parallel:** chỉ chạy song song nếu phạm vi ghi độc lập và không có publish conflict.

Chọn hành vi theo nghiệp vụ. Không dùng parallel chỉ để giảm thời gian chờ nếu hai job có thể ghi cùng dữ liệu.

### 13.3. Giới hạn đồng thời theo tài nguyên

Ngay cả dataset độc lập cũng có thể tranh chấp CPU, memory, connection pool hoặc quota API. Đặt giới hạn số job đồng thời và theo dõi thời gian chờ, lỗi và tải nguồn.

## 14. Theo dõi freshness và trạng thái công bố

Người dùng cần biết báo cáo đang hiển thị dữ liệu đến thời điểm nào và phiên bản nào.

Một bảng điều khiển vận hành có thể gồm:

| Trường | Ví dụ |
|---|---|
| Dataset | sales_mart |
| Published run | run-20250215-043 |
| Published version | 43 |
| Source watermark | 890000 |
| Source as-of | 2025-02-15 01:45 |
| Published at | 2025-02-15 02:15 |
| Validation | PASS |
| Row count | 10.000 |
| Control total Sales | 1.250.000 |
| Status | PUBLISHED |

Phân biệt các thời điểm:

- `event_time`: lúc sự kiện nghiệp vụ xảy ra.
- `ingested_at`: lúc hệ thống nhận dữ liệu.
- `validated_at`: lúc batch vượt qua kiểm tra.
- `published_at`: lúc dữ liệu trở thành phiên bản báo cáo chính thức.
- `refreshed_at`: lúc semantic model/extract/cache được làm mới.

Không dùng refreshed_at thay cho source_as_of. Dashboard vừa refresh cache vẫn có thể đang đọc dữ liệu nguồn cũ.

### 14.1. Trạng thái hiển thị cho người dùng

Có thể hiển thị:

- **Đã cập nhật:** dữ liệu đạt SLA.
- **Đang cập nhật:** vẫn dùng bản publish trước, ghi rõ thời điểm bản đó.
- **Cập nhật thất bại:** bản trước vẫn đang được sử dụng; nêu thời điểm và cảnh báo.
- **Dữ liệu cũ:** vượt SLA freshness.
- **Dữ liệu một phần:** chỉ hiển thị nếu chính sách cho phép, nêu rõ nguồn/phạm vi thiếu.

Không gắn nhãn mới nhất khi một nguồn bắt buộc chưa đạt watermark.

## 15. Áp dụng nguyên tắc trên các công cụ BI

Tên menu và khả năng điều phối phụ thuộc phiên bản, edition, connector và quyền triển khai. Các điểm dưới đây là nơi cần kiểm tra; không giả định mọi môi trường đều có cùng tính năng.

### 15.1. Power BI

- Phân biệt refresh nguồn/Power Query, refresh semantic model và cập nhật visual.
- Kiểm tra refresh history, trạng thái model và lịch chạy.
- Điều phối để không có hai pipeline cùng ghi hoặc publish một mô hình theo cách xung đột.
- Với incremental refresh, xác định partition, policy và xử lý dữ liệu đến muộn.
- Nếu dùng XMLA/partition processing hoặc pipeline triển khai, kiểm soát thứ tự xử lý và trạng thái hoàn tất trước khi người dùng dùng phiên bản mới.
- Chỉ thông báo thành công sau khi semantic model sẵn sàng và kiểm tra được.

### 15.2. Tableau

- Phân biệt cập nhật nguồn/extract với việc người dùng mở workbook/dashboard.
- Kiểm tra lịch extract refresh, refresh history và job đang chạy.
- Điều phối các extract có chung nguồn hoặc phụ thuộc để tránh tranh chấp.
- Chỉ công bố workbook/data source sau khi extract mới hoàn tất và kiểm tra được.
- Theo dõi freshness và cache theo cấu hình Tableau Server/Cloud của tổ chức.

### 15.3. Looker Studio

- Phân biệt độ mới dữ liệu của connector, Extract Data và thời điểm người dùng mở report.
- Kiểm tra data freshness, lịch cập nhật nguồn/extract và giới hạn connector.
- Không coi việc report tải lại giao diện là bằng chứng dữ liệu nguồn đã được nạp đầy đủ.
- Nếu nguồn là warehouse do tổ chức quản lý, publish mart sau validation rồi mới cho report đọc.
- Kiểm tra cache sau khi đổi phiên bản dữ liệu và hiển thị timestamp nguồn.

### 15.4. Looker

- Phân biệt nạp bảng warehouse, rebuild derived table/PDT và cache truy vấn.
- Kiểm tra lịch PDT, trạng thái build và dependency.
- Dùng cơ chế datagroup hoặc tín hiệu freshness phù hợp nếu mô hình triển khai hỗ trợ.
- Không chuyển dashboard sang nguồn mới trước khi bảng phụ thuộc đã sẵn sàng.
- Kiểm tra query history/System Activity nếu cần truy vết refresh hoặc query lỗi.

### 15.5. Excel và Power Query

- Tránh nhiều người cùng ghi một file nguồn hoặc cùng refresh rồi lưu đè workbook.
- Nếu workbook lấy dữ liệu từ nhiều nguồn, kiểm tra trạng thái từng query trong Refresh All.
- Không gửi workbook như bản chính thức khi query bắt buộc vẫn lỗi hoặc đang tải.
- Dùng vùng staging/bản sao, xác nhận refresh và kiểm tra PivotTable trước khi thay bản được chia sẻ.
- Với quy trình nhiều người, xác định một owner publish hoặc dùng nguồn dữ liệu trung tâm thay cho nhiều bản file.

## 16. Ví dụ thực hành: kiểm soát một batch Sales

Một batch Sales hàng ngày có manifest gồm 3 file theo Region. Hệ thống đã publish version 42, watermark 880000.

### 16.1. Batch mới

| Thuộc tính | Giá trị kỳ vọng |
|---|---|
| run_id | run-20250215-043 |
| Source sequence | 880001–890000 |
| Files | North, Central, South |
| Expected rows | 10.000 |
| Expected distinct order_item_id | 10.000 |
| Expected null order_item_id | 0 |
| Expected Sales control total | 1.250.000 |
| Previous published version | 42 |
| New version | 43 |

### 16.2. Trường hợp batch chưa hoàn chỉnh

Job chỉ nhận North và Central:

- Rows nhận được = 7.200.
- File South chưa đến.
- Manifest báo thiếu 1/3 file.
- Watermark nguồn cao nhất đã đọc không có nghĩa toàn batch đã đầy đủ.

Expected action:

1. Ghi staging với run_id.
2. Validation phát hiện thiếu file.
3. Chuyển run sang FAILED hoặc RETRY_PENDING.
4. Không publish version 43.
5. Giữ published version 42.
6. Giữ watermark ở 880000.
7. Cảnh báo owner nguồn South.

### 16.3. Trường hợp batch đầy đủ nhưng sai dữ liệu

Sau khi đủ ba file, batch có 10.000 dòng nhưng chỉ 9.998 khóa dòng duy nhất và có 2 khóa bị trùng.

Expected action:

- Hard gate duplicate key không đạt.
- Không publish.
- Không tăng watermark.
- Cách ly các dòng trùng và xác minh source batch.
- Chỉ chạy lại sau khi có dữ liệu đã sửa hoặc quy tắc dedup được phê duyệt.

Số dòng bằng expected không chứng minh dữ liệu đúng; hai dòng trùng có thể thay thế hai dòng bị thiếu mà tổng row count vẫn bằng 10.000.

### 16.4. Trường hợp đạt kiểm tra và publish

Batch đã được sửa và chạy lại với run_id mới:

| Kiểm tra | Actual | Expected | Kết quả |
|---|---:|---:|---|
| Files received | 3 | 3 | PASS |
| Row count | 10.000 | 10.000 | PASS |
| Distinct order_item_id | 10.000 | 10.000 | PASS |
| Null order_item_id | 0 | 0 | PASS |
| Duplicate keys | 0 | 0 | PASS |
| Sales control total | 1.250.000 | 1.250.000 | PASS |
| Watermark range | 880001–890000 | Đủ dải | PASS |
| Fencing token | Còn hiệu lực | Token hiện hành | PASS |

Sau đó mới publish version 43, cập nhật watermark 890000 và làm mới semantic model/cache phụ thuộc. Bản version 42 được giữ lại trong thời gian rollback theo chính sách.

## 17. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dữ liệu bị lùi sau refresh | Job cũ hoàn tất sau và ghi đè job mới | Single-writer, fencing token và kiểm tra version |
| Giao dịch bị nhân đôi | Retry append không idempotent | Business key, dedup và merge/partition replace |
| Dashboard thấy dữ liệu nửa cũ nửa mới | Ghi trực tiếp bảng đang phục vụ báo cáo | Staging và atomic publish |
| Dashboard hiển thị thành công dù thiếu file | Không có manifest/completeness gate | Kiểm tra đủ file/partition trước publish |
| Watermark nhảy qua dữ liệu chưa công bố | Cập nhật sau extract thay vì sau publish | Chỉ commit watermark cùng publish |
| Job cũ tỉnh lại sau khi lock hết hạn | Lease không có fencing token | Tăng token và từ chối writer mang token cũ |
| Hai job cùng chạy mãi | Scheduler không kiểm tra trạng thái hoặc lock bị kẹt | Queue, lease, heartbeat, timeout và cảnh báo |
| Retry tạo kết quả khác lần đầu | Nguồn thay đổi hoặc thao tác không idempotent | Ghi source snapshot/batch ID và dùng idempotency key |
| Sales và Budget lệch thời điểm | Không có quy tắc as-of/dependency | Đồng bộ snapshot hoặc công bố freshness riêng |
| Refresh cache trước khi publish | Thứ tự dependency sai | Commit data và pointer trước, invalidate cache sau |
| Job báo success nhưng dashboard vẫn cũ | Chỉ extract thành công, model/cache chưa refresh | Tách trạng thái từng tầng |
| Bảng đích rỗng khi refresh lỗi | Xóa dữ liệu cũ trước khi load mới | Giữ bản publish trước; dùng staging/version mới |
| Batch đúng row count nhưng sai dữ liệu | Chỉ kiểm tra số dòng | Kiểm tra khóa, control total, partition và quy tắc |
| Schema đổi làm report lỗi | Không có schema contract | Phát hiện schema drift và chặn breaking change |
| Nguồn đến muộn bị bỏ sót | Watermark dựa trên event_time đơn thuần | Ingestion cursor, lookback và upsert |
| Người dùng không biết dữ liệu cũ | Không hiển thị source_as_of/published_at | Hiển thị freshness và trạng thái publish |

## 18. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Khởi chạy refresh cho dataset đang rảnh | Job nhận lock và run_id |
| **AC-02** | Khởi chạy job thứ hai cùng dataset | Job thứ hai chờ/skip theo chính sách |
| **AC-03** | Hai job ghi partition độc lập | Chỉ chạy song song khi không xung đột |
| **AC-04** | Lease hết hạn | Job mới có thể nhận token mới |
| **AC-05** | Worker cũ tiếp tục sau khi token đổi | Publish bị từ chối |
| **AC-06** | Job timeout sau khi publish | Retry kiểm tra run/version trước khi chạy lại |
| **AC-07** | Retry cùng source_batch_id | Không tạo bản ghi/batch trùng |
| **AC-08** | Staging có duplicate business key | Validation fail hoặc quarantine theo chính sách |
| **AC-09** | Thiếu file/partition bắt buộc | Không publish |
| **AC-10** | Row count thấp hơn manifest | Không publish nếu vượt ngưỡng |
| **AC-11** | Control total lệch | Không publish |
| **AC-12** | Null ở primary key bắt buộc | Không publish |
| **AC-13** | Foreign key không hợp lệ | Không publish hoặc quarantine theo quy tắc |
| **AC-14** | Schema breaking change | Chặn publish |
| **AC-15** | Batch hợp lệ | Chuyển READY_TO_PUBLISH |
| **AC-16** | Publish transaction thất bại | Rollback, version cũ còn nguyên |
| **AC-17** | Version pointer switch | Người đọc chỉ thấy version cũ hoặc mới |
| **AC-18** | Watermark khi validation fail | Không tăng |
| **AC-19** | Watermark sau publish thành công | Tăng đúng source cursor đã commit |
| **AC-20** | Dữ liệu đến muộn | Được lấy lại qua lookback/CDC và upsert |
| **AC-21** | Nguồn bắt buộc chưa refresh | Chặn publish dataset phụ thuộc |
| **AC-22** | Nguồn tùy chọn bị trễ | Degraded chỉ khi chính sách cho phép và có nhãn |
| **AC-23** | Refresh cache | Chỉ sau khi dữ liệu publish |
| **AC-24** | Semantic model refresh lỗi | Không báo toàn pipeline hoàn tất |
| **AC-25** | Retry lỗi transient | Backoff có giới hạn |
| **AC-26** | Lỗi data quality | Không retry mù; lưu lỗi và cách ly |
| **AC-27** | Refresh chồng lịch | Queue/coalesce/skip theo chính sách |
| **AC-28** | Rollback version | Khôi phục bản đã biết tốt và giữ audit trail |
| **AC-29** | Dashboard freshness | Hiển thị đúng source_as_of và published_at |
| **AC-30** | Toàn bộ pipeline | Có run_id, trạng thái, log, expected/actual và bằng chứng |

Mỗi test cần lưu dataset, run_id, source batch, fencing token, watermark trước/sau, trạng thái từng bước, version đang publish, số dòng, control total, log lỗi và PASS/FAIL.

## 19. Checklist trước khi phát hành và ghi nhớ

### 19.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Ownership** | Có một writer cho phạm vi dữ liệu xung đột |
| **Lock** | Có lease/timeout và fencing token hoặc cơ chế tương đương |
| **Run identity** | Mỗi lần chạy có run_id và source batch ID |
| **Idempotency** | Retry không append trùng hoặc publish lặp |
| **Staging** | Dữ liệu mới nằm ngoài vùng đang phục vụ báo cáo |
| **Completeness** | Đủ file, partition, offset và nguồn bắt buộc |
| **Data quality** | Khóa, null, duplicate, schema và business rules đạt |
| **Control totals** | Row count và tổng kiểm soát nằm trong tolerance |
| **Publish** | Transaction hoặc version switch nguyên tử |
| **Watermark** | Chỉ tiến sau publish thành công |
| **Multi-source** | Có quy tắc dependency và as-of |
| **Failure handling** | Retry có giới hạn, rollback và alert |
| **Cache** | Chỉ refresh/invalidate sau publish |
| **Freshness** | Hiển thị source_as_of, published_at và trạng thái |
| **Audit** | Có log, run_id, version và tiến trình thực hiện |
| **Acceptance tests** | Các ca quan trọng đạt PASS |

### 19.2. Ghi nhớ

Một lần refresh hoàn tất không đồng nghĩa dữ liệu đã sẵn sàng cho người dùng. Hãy tách nạp, validation và publish thành các giai đoạn riêng. Với cùng dataset hoặc partition, điều phối single-writer; dùng lock có lease và fencing token để ngăn job cũ công bố sau job mới.

Nạp dữ liệu vào staging, kiểm tra manifest, khóa, số dòng, tổng kiểm soát và quy tắc nghiệp vụ rồi mới publish bằng transaction hoặc version switch nguyên tử. Thiết kế retry idempotent theo batch ID và business key. Chỉ tiến watermark sau khi phiên bản mới được công bố thành công; dữ liệu đến muộn cần lookback hoặc CDC.

Với nhiều nguồn, xác định dependency và mốc as-of. Nếu một nguồn bắt buộc chưa hoàn tất, giữ bản publish trước hoặc công bố trạng thái degraded theo chính sách có nhãn rõ ràng. Sau publish mới làm mới cache và các lớp báo cáo phụ thuộc.

**Chỉ đánh dấu refresh thành công khi dữ liệu đã vượt qua validation, phiên bản mới đã được publish nguyên tử và dashboard có thể đọc đúng phiên bản hoàn chỉnh.**
