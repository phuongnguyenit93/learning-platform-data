# Tổ chức backfill có giới hạn tải, checkpoint và khả năng tiếp tục

> **Chương:** Di chuyển cơ sở dữ liệu  
> **Mô-đun:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Phạm vi:** lập kế hoạch backfill dữ liệu theo lô có giới hạn tải; chọn cursor và checkpoint an toàn; xử lý retry, lỗi từng bản ghi và resume; giữ nhất quán khi dữ liệu production tiếp tục thay đổi; quan sát tiến độ, đối soát và hoàn tất migration trên hệ thống Kubernetes hoặc cloud.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao backfill cần chia lô và giới hạn tải thay vì chạy một truy vấn cập nhật khổng lồ.
2. Chọn cách quét dữ liệu theo keyset/range phù hợp với khóa chính và quy mô bảng.
3. Thiết kế checkpoint chỉ tiến sau khi dữ liệu của lô đã commit.
4. Làm cho thao tác backfill idempotent để có thể chạy lại an toàn sau timeout hoặc crash.
5. Điều tiết batch size, concurrency và tốc độ theo headroom của database.
6. Xử lý dữ liệu thay đổi đồng thời bằng snapshot, watermark và change capture.
7. Phân loại lỗi, retry có giới hạn, cách ly bản ghi lỗi và tiếp tục từ checkpoint.
8. Đối soát kết quả, cutover và dọn dẹp migration theo quy trình có thể kiểm toán.

## 2. Backfill là gì và vì sao cần kiểm soát?

**Backfill** là quá trình đọc dữ liệu đã tồn tại và bổ sung, chuyển đổi hoặc tính toán lại dữ liệu theo schema/logic mới. Ví dụ:

- Điền cột `normalized_email` cho các user cũ.
- Tạo `customer_id` chuẩn hóa từ dữ liệu legacy.
- Chuyển giá trị tiền từ đơn vị cũ sang cấu trúc mới.
- Tạo bản ghi projection/read model cho hệ thống mới.
- Bổ sung trường version hoặc trạng thái cần thiết cho release mới.

Backfill thường chạy trên dữ liệu production trong khi ứng dụng vẫn tiếp tục nhận request. Nếu quét và cập nhật hàng triệu dòng bằng một transaction dài, nó có thể gây lock, tăng WAL/redo log, làm replication lag, tăng I/O, chiếm connection pool và ảnh hưởng trực tiếp tới request người dùng.

Một quy trình backfill có kiểm soát phải cân bằng ba mục tiêu:

- **Tính đúng:** dữ liệu đích được tạo đúng, không bỏ sót hoặc ghi đè dữ liệu mới hơn.
- **Tính phục hồi:** có thể dừng, khởi động lại và tiếp tục mà không phải làm lại toàn bộ.
- **Tác động vận hành:** tải đọc/ghi nằm trong giới hạn, không làm vi phạm SLO của ứng dụng.

```text
Chuẩn bị schema và kế hoạch dữ liệu
              |
              v
Xác định snapshot/watermark
              |
              v
Chia dữ liệu thành partition/chunk
              |
              v
Đọc một batch có giới hạn
              |
              v
Transform + ghi idempotent
              |
              v
Commit dữ liệu + checkpoint
              |
              v
Đo tải và kiểm tra kết quả
          /             \
       Đạt               Quá tải/lỗi
        |                    |
        v                    v
 Batch tiếp theo       Pause / giảm tải
        |                    |
        +------ Resume ------+
              |
              v
Đối soát toàn bộ
              |
              v
Cutover / kết thúc migration
```

Backfill không đồng nghĩa với migration schema. Migration schema tạo hoặc thay đổi cấu trúc; backfill chuyển dữ liệu hiện có vào cấu trúc đó. Hai việc thường liên quan nhưng nên được triển khai thành các giai đoạn có thể kiểm soát riêng.

## 3. Thiết kế trước khi chạy

### 3.1. Xác định mục tiêu và phạm vi dữ liệu

Trước tiên cần ghi rõ:

- Bảng, partition, tenant hoặc loại bản ghi nào được backfill.
- Điều kiện chọn bản ghi cần xử lý.
- Giá trị nguồn và quy tắc transform.
- Bảng/cột đích và constraint liên quan.
- Cách xử lý NULL, dữ liệu lỗi, bản ghi đã bị xóa hoặc không còn hợp lệ.
- Có cần chạy lại khi logic transform thay đổi không.
- Điều kiện xác nhận hoàn tất.

Ví dụ, mục tiêu là điền `normalized_email` cho user cũ. Phải quyết định email nào hợp lệ, xử lý khoảng trắng và chữ hoa ra sao, có giữ nguyên email gốc không, và điều gì xảy ra nếu user đổi email trong lúc backfill.

### 3.2. Ước lượng quy mô và thời gian

Thu thập số liệu trước khi chạy:

- Tổng số hàng đủ điều kiện.
- Kích thước trung bình của hàng và index.
- Tỷ lệ hàng cần ghi thực tế.
- Throughput đọc/ghi an toàn trong giờ chạy.
- Thời gian transform mỗi hàng.
- Replication lag và dung lượng log dự kiến.
- Tốc độ phát sinh bản ghi mới.
- Cửa sổ bảo trì hoặc giờ tải thấp nếu có.

Ước tính sơ bộ:

```text
T_backfill ≈ N_rows / effective_rows_per_second

effective_rows_per_second =
  min(read_capacity, transform_capacity, write_capacity)
```

Ví dụ có 12 triệu hàng cần xử lý và throughput đo được an toàn là 4.000 hàng/giây:

```text
T ≈ 12.000.000 / 4.000
  = 3.000 giây
  ≈ 50 phút
```

Đây chỉ là ước lượng lý tưởng. Cần cộng thời gian pause, retry, throttling, checkpoint, đối soát và các thời điểm workload production tăng tải. Không lấy tốc độ tối đa của staging làm throughput an toàn production.

### 3.3. Xác định điều kiện dừng trước khi chạy

Viết trước các ngưỡng:

- DB CPU hoặc I/O vượt ngưỡng trong một khoảng liên tục.
- Query latency/p95/p99 của ứng dụng tăng vượt SLO.
- Connection pool hoặc lock wait tăng bất thường.
- Replica lag vượt giới hạn cho phép.
- WAL/binlog/transaction log tăng nhanh hoặc storage còn ít.
- Error rate của ứng dụng tăng.
- Backfill gặp tỷ lệ lỗi dữ liệu vượt ngưỡng.

Mỗi ngưỡng phải có hành động: giảm batch, giảm concurrency, pause hoặc abort. Nếu chỉ có dashboard mà không có người trực và quy tắc hành động, giới hạn tải chưa thực sự được vận hành.

## 4. Chia dữ liệu thành chunk an toàn

Không xử lý toàn bộ bảng trong một transaction. Chia thành các chunk nhỏ để mỗi batch có thời gian thực thi, lượng lock và lượng log giới hạn.

### 4.1. Keyset pagination thay cho OFFSET

Với bảng có khóa chính tăng dần, cách đơn giản là đọc các hàng có ID lớn hơn cursor gần nhất:

```sql
SELECT id, legacy_value
FROM source_table
WHERE id > :last_committed_id
  AND id <= :high_watermark
ORDER BY id
LIMIT :batch_size;
```

Sau mỗi chunk thành công, cursor tiến tới ID cuối cùng đã commit. Cách này tránh chi phí tăng dần của OFFSET trên bảng lớn và ít bị dịch chuyển vị trí khi hàng mới được thêm.

Không dùng `OFFSET 5000000 LIMIT 1000` cho vòng lặp dài nếu có thể dùng keyset. Database có thể phải đọc/bỏ qua nhiều hàng trước khi tới offset lớn.

### 4.2. Cursor phải có thứ tự ổn định và duy nhất

Nếu bảng không có khóa tăng dần, có thể dùng khóa ghép, ví dụ `(created_at, id)`:

```sql
SELECT id, created_at, legacy_value
FROM source_table
WHERE (created_at, id) > (:last_created_at, :last_id)
  AND (created_at, id) <= (:high_created_at, :high_id)
ORDER BY created_at, id
LIMIT :batch_size;
```

Khóa cuối cùng phải làm thứ tự duy nhất. Chỉ dùng `created_at` có thể bỏ sót hoặc lặp hàng khi nhiều bản ghi cùng timestamp. Cursor cần có index phù hợp để query không biến thành full scan.

Với UUID ngẫu nhiên, không giả định UUID phản ánh thứ tự tạo. Có thể dùng khóa ghép ổn định, phân vùng theo range/hash hoặc danh sách partition được lập trước. Cần xác định cách phát hiện bản ghi được thêm sau khi đã quét qua vị trí cursor.

### 4.3. Chọn high-watermark

Khi bắt đầu, ghi lại ranh giới dữ liệu cần quét, gọi là high-watermark. Ví dụ với ID tăng dần, lấy ID lớn nhất tại thời điểm bắt đầu:

```sql
SELECT MAX(id) AS high_watermark
FROM source_table;
```

Worker chỉ quét đến watermark đó trong lượt backfill lịch sử. Điều này giúp phạm vi không mở rộng vô hạn khi ứng dụng liên tục tạo bản ghi mới.

Tuy nhiên, high-watermark đơn thuần chỉ an toàn nếu khóa và quy tắc insert phù hợp. Với ID được cấp trước rồi commit trễ, một hàng có ID nhỏ hơn watermark có thể xuất hiện sau khi cursor đã đi qua. Với dữ liệu thay đổi hoặc xóa đồng thời, cần snapshot nhất quán hoặc change data capture (CDC) để bắt các thay đổi phát sinh trong lúc quét.

### 4.4. Partition hóa công việc

Với bảng rất lớn, chia thành partition/range để nhiều worker có thể chạy có kiểm soát:

- Theo dải ID: 1–1 triệu, 1–2 triệu, ...
- Theo tenant/account nếu dữ liệu có phân vùng tự nhiên.
- Theo partition vật lý hoặc shard.
- Theo bucket hash nếu khóa không có thứ tự phù hợp.

Mỗi partition cần checkpoint riêng. Không cho hai worker cùng sở hữu một partition tại cùng thời điểm trừ khi cơ chế chia subrange đã được định nghĩa rõ. Tránh tạo quá nhiều worker khiến database bị quá tải vì tổng concurrency mới là tải thực tế.

### 4.5. Chunk size không nên chỉ chọn theo số hàng

Một batch 1.000 hàng nhỏ có thể nhẹ với bảng hẹp, nhưng nặng với hàng chứa JSON lớn hoặc transform tốn CPU. Theo dõi cả:

- Số hàng mỗi batch.
- Byte đọc/ghi ước tính.
- Thời gian query và transaction.
- Số index bị cập nhật.
- Số row lock và thời gian lock.
- Log volume/WAL phát sinh.

Có thể bắt đầu với 100–500 hàng, đo thời gian và tải, sau đó tăng dần. Đây là điểm khởi đầu minh họa; batch size production cần dựa trên thử nghiệm và headroom thực tế.

## 5. Checkpoint: ghi nhớ chính xác nơi có thể tiếp tục

Checkpoint lưu tiến độ đã hoàn tất để worker có thể tiếp tục sau crash, deploy, timeout hoặc pause.

### 5.1. Những trường nên có trong checkpoint

Một checkpoint record có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| job_id | Định danh duy nhất của lần backfill |
| partition_id | Partition/range mà worker đang xử lý |
| cursor_value | Cursor cuối cùng đã commit thành công |
| high_watermark | Giới hạn dữ liệu lịch sử của lượt chạy |
| snapshot/CDC position | Mốc snapshot hoặc offset/LSN cần đối chiếu |
| transform_version | Phiên bản logic transform |
| schema_version | Phiên bản schema đích |
| status | pending, running, paused, completed, failed |
| rows_scanned | Tổng số hàng đã đọc |
| rows_written | Tổng số hàng đã ghi |
| rows_skipped | Số hàng được bỏ qua có lý do |
| rows_failed | Số hàng lỗi |
| updated_at | Thời điểm checkpoint được cập nhật |
| lease_owner/epoch | Worker đang sở hữu partition và fencing token |

Không chỉ lưu một biến `last_id` trong bộ nhớ process. Khi process mất, biến đó mất theo; khi chạy lại, worker không biết nên tiếp tục từ đâu.

### 5.2. Quy tắc quan trọng: checkpoint không được đi trước dữ liệu

Checkpoint chỉ được tiến sau khi toàn bộ thay đổi dữ liệu của batch đã commit thành công.

Nếu dữ liệu và checkpoint nằm trong cùng database, có thể cập nhật trong cùng transaction:

```text
BEGIN

  đọc batch sau cursor
  transform batch
  ghi dữ liệu đích idempotent
  cập nhật checkpoint tới cursor cuối batch

COMMIT
```

Nếu checkpoint nằm ở hệ thống khác, không thể giả định một transaction nguyên tử bao phủ cả hai. Khi đó cần thứ tự an toàn:

1. Ghi dữ liệu đích theo cách idempotent.
2. Xác nhận commit dữ liệu.
3. Ghi checkpoint.
4. Nếu crash giữa bước 2 và 3, batch sẽ được chạy lại; idempotency phải bảo đảm không tạo tác dụng phụ trùng.

Không ghi checkpoint trước rồi mới ghi dữ liệu. Nếu crash ở giữa, worker sẽ bỏ qua phần dữ liệu chưa được xử lý.

### 5.3. Checkpoint theo batch, không theo từng hàng nếu không cần

Checkpoint từng hàng có thể tạo nhiều write overhead và làm chậm job. Checkpoint cuối mỗi batch thường là cân bằng hợp lý. Nếu batch quá lớn, crash có thể khiến phải chạy lại nhiều công việc; giảm batch size để giới hạn lượng replay.

Một checkpoint chỉ nên phản ánh cursor cuối cùng của batch đã commit đầy đủ. Nếu có một hàng lỗi được cách ly, phải ghi nhận trạng thái lỗi và quy tắc xử lý trước khi tiến cursor qua hàng đó.

### 5.4. Checkpoint phải gắn với phiên bản transform

Nếu logic chuyển đổi thay đổi giữa chừng, không nên tiếp tục cùng checkpoint như thể dữ liệu đã được xử lý bằng cùng một quy tắc. Ghi transform_version và schema_version để:

- Từ chối resume nếu phiên bản không tương thích.
- Chạy job mới với ID/version mới nếu cần tính lại.
- Xác định các hàng nào đã được xử lý bởi logic cũ.
- Lập kế hoạch reprocess có kiểm soát.

Nếu cần chạy lại toàn bộ với logic mới, tạo một job/version mới hoặc có cơ chế đánh dấu version trên từng hàng đích. Không xóa checkpoint cũ khi chưa lưu audit.

## 6. Idempotency: chạy lại mà không tạo kết quả trùng

Một backfill tốt phải chịu được việc một batch được thực hiện nhiều lần. Đây là đặc tính **idempotent**: chạy lại cùng đầu vào không tạo thêm tác động ngoài ý muốn.

### 6.1. Dùng upsert theo khóa tự nhiên/khóa duy nhất

Ví dụ tạo projection theo `source_id`:

```sql
INSERT INTO target_table (source_id, normalized_value, transform_version)
VALUES (:source_id, :normalized_value, :transform_version)
ON CONFLICT (source_id)
DO UPDATE SET
  normalized_value = EXCLUDED.normalized_value,
  transform_version = EXCLUDED.transform_version;
```

Đây là cú pháp PostgreSQL minh họa. Với hệ quản trị khác, dùng MERGE hoặc cơ chế upsert tương ứng. Khóa duy nhất cần thể hiện đúng quan hệ một nguồn – một đích.

### 6.2. Tránh ghi đè dữ liệu mới hơn

Một upsert đơn giản có thể làm mất dữ liệu nếu ứng dụng đang ghi giá trị mới vào bảng đích trong lúc backfill. Nên dùng version, source timestamp hoặc điều kiện cập nhật:

```sql
-- Pseudocode: chỉ cập nhật nếu source version mới hơn target version
UPDATE target_table
SET normalized_value = :value,
    source_version = :source_version
WHERE source_id = :source_id
  AND source_version <= :source_version;
```

Cần xác định quy tắc so sánh version/timestamp và xử lý hai update đồng thời. Timestamp do nhiều service sinh ra có thể lệch clock; sequence/version do nguồn dữ liệu quản lý thường đáng tin hơn. Nếu không có version, có thể cần khóa hàng hoặc cơ chế compare-and-set.

### 6.3. Không phát side effect không idempotent từ backfill

Backfill thường không nên gửi email, charge payment, tạo webhook hoặc phát event nghiệp vụ như thể user vừa thực hiện hành động. Nếu cần cập nhật projection hoặc publish event cho hệ thống downstream, dùng event riêng có ID ổn định, outbox/idempotency key và consumer deduplication.

Không gọi lại endpoint production chỉ để tái tạo một tác động đã xảy ra. Tách transform dữ liệu khỏi side effect nghiệp vụ.

### 6.4. Idempotency key cho từng bản ghi

Một key có thể được tạo từ job, transform version và source ID:

```text
idempotency_key =
  job_id + ":" + transform_version + ":" + source_id
```

Key này giúp xác định một lần xử lý logic. Nếu transform version thay đổi, cần quyết định đó là lần tính lại mới hay bản ghi đã hoàn thành không cần cập nhật.

## 7. Giữ nhất quán khi dữ liệu production tiếp tục thay đổi

Đây là phần khó nhất của online backfill. Trong lúc worker quét lịch sử, ứng dụng vẫn có thể insert, update hoặc delete dữ liệu. Nếu không có chiến lược đồng bộ, dữ liệu đích có thể vừa thiếu vừa cũ.

### 7.1. Chiến lược snapshot + CDC

Một mô hình phổ biến:

1. Chọn một snapshot/watermark nhất quán tại thời điểm T0.
2. Bắt đầu ghi nhận change log/CDC từ vị trí tương ứng.
3. Backfill dữ liệu tồn tại trong snapshot.
4. Áp dụng các thay đổi phát sinh sau T0 theo thứ tự/version.
5. Đối soát và xác nhận CDC đã bắt kịp.
6. Chuyển ứng dụng đọc/ghi sang cấu trúc mới khi đủ điều kiện.

```text
T0: Snapshot + CDC position
 |
 +--> Backfill lịch sử theo chunk -------------------+
 |                                                   |
 +--> Capture insert/update/delete sau T0            |
                 |                                   |
                 +--> CDC buffer/apply ---------------+
                                                     |
                                                     v
                                          Reconcile / catch up
                                                     |
                                                     v
                                              Cutover read path
```

Snapshot phải có quan hệ rõ với vị trí CDC. Nếu lấy snapshot trước rồi mới bắt CDC, có thể bỏ sót thay đổi xảy ra giữa hai bước. Dùng cơ chế snapshot/CDC được database hỗ trợ hoặc quy trình đã kiểm chứng để tạo ranh giới nhất quán.

### 7.2. Dual-write trong giai đoạn chuyển tiếp

Một cách khác là ứng dụng ghi cả schema cũ và mới trong một khoảng thời gian. Cách này cần cẩn thận:

- Hai lần ghi phải có transaction boundary hoặc outbox đáng tin.
- Retry không tạo bản ghi trùng.
- Một write thành công và write còn lại thất bại phải có cơ chế repair.
- Các service đọc dữ liệu phải biết nguồn nào authoritative.
- Không duy trì dual-write lâu hơn cần thiết.

Dual-write trực tiếp từ application có thể tạo trạng thái một phía đã cập nhật, phía kia chưa. Nếu chọn cách này, phải có reconciliation và metric phát hiện drift. Với hệ thống phức tạp, CDC hoặc outbox thường dễ kiểm soát thứ tự hơn.

### 7.3. Xử lý update và delete trong lúc backfill

Ví dụ worker đọc hàng user với email cũ, trong lúc đó user đổi email. Nếu backfill ghi giá trị tính từ snapshot cũ sau khi application đã ghi giá trị mới, kết quả có thể bị ghi lùi.

Giải pháp:

- Dùng source version hoặc updated_at/sequence để chỉ áp dụng dữ liệu mới hơn.
- Áp dụng CDC sau snapshot để ghi đè theo thứ tự.
- Dùng điều kiện compare-and-set.
- Xử lý tombstone cho hàng đã bị xóa, tránh CDC cũ tái tạo hàng.
- Không giả định chỉ cần quét ID một lần là đủ cho mọi loại thay đổi.

### 7.4. Không dùng updated_at làm cursor duy nhất nếu nó có thể đổi

Nếu cursor là updated_at, một hàng đã xử lý có thể được cập nhật và chuyển sang vị trí sau cursor; hàng khác có timestamp trùng nhau cũng có thể bị bỏ sót nếu không có tie-breaker. Với backfill lịch sử, thường chọn khóa bất biến để quét và dùng CDC/version để bắt thay đổi. Nếu bắt buộc dùng timestamp, cần cursor ghép duy nhất và snapshot boundary rõ.

## 8. Giới hạn tải: batch size, concurrency và throttling

Mục tiêu là backfill sử dụng phần headroom còn lại, không tranh hết tài nguyên với workload trực tuyến.

### 8.1. Ba núm điều khiển chính

- **Batch size:** số hàng/byte xử lý trong một batch.
- **Concurrency:** số batch/worker chạy đồng thời.
- **Rate limit:** tốc độ bắt đầu batch hoặc số hàng ghi mỗi giây.

Tổng tải không chỉ là số worker. Ví dụ 8 worker, mỗi worker 500 row/batch, có thể tạo 4.000 hàng cùng lúc cộng với nhiều query/connection. Phải giới hạn tổng tải ở cấp job hoặc database, không chỉ cấu hình riêng từng Pod.

### 8.2. Điều tiết theo tín hiệu database

| Tín hiệu | Ý nghĩa | Hành động khi tăng bất thường |
|---|---|---|
| DB CPU | Mức sử dụng CPU của DB | Giảm concurrency hoặc batch size |
| Read/write IOPS | Tải storage | Giảm tốc độ, chuyển giờ chạy |
| Query p95/p99 | Ảnh hưởng tới truy vấn ứng dụng | Pause hoặc throttle |
| Lock wait/deadlock | Tranh chấp khóa | Giảm batch, rút ngắn transaction |
| Connection pool | Khả năng kết nối còn lại | Giảm worker/concurrency |
| WAL/binlog/redo | Lượng log phát sinh | Hạn chế write rate |
| Replica lag | Độ trễ sao chép | Giảm ghi hoặc pause |
| App error rate | Tác động người dùng | Dừng backfill và điều tra |

Đặt ngưỡng dựa trên baseline production. Ví dụ nếu p95 ứng dụng đã gần SLO hoặc replica lag đang tăng, không tăng tốc backfill chỉ vì job đang chậm.

### 8.3. Adaptive throttling

Có thể điều chỉnh tốc độ theo vòng phản hồi:

```text
Nếu DB CPU, app latency, lock wait hoặc replica lag vượt ngưỡng:
    giảm concurrency / giảm batch rate
    nếu vượt hard limit:
        pause job

Nếu các chỉ số ổn định dưới ngưỡng thấp hơn trong một khoảng:
    tăng tốc nhẹ theo từng bước

Luôn giữ max_batch_size, max_workers và max_rows_per_second.
```

Dùng hysteresis: ngưỡng giảm tải và ngưỡng tăng tải không nên giống nhau hoàn toàn, tránh job liên tục bật/tắt do metric dao động quanh một điểm. Tăng tốc từ từ, giảm nhanh khi có dấu hiệu quá tải.

### 8.4. Throttling theo thời gian và theo tải

Có thể kết hợp:

- Lịch chạy ưu tiên giờ thấp điểm.
- Rate limit cứng để không vượt QPS tối đa.
- Adaptive throttle theo DB health.
- Pause tự động trong peak window.
- Giới hạn concurrency theo partition/shard.

Lịch giờ thấp điểm chỉ là lớp hỗ trợ. Nếu một ngày có traffic đột biến, adaptive throttle vẫn phải giảm tốc.

### 8.5. Tránh transaction dài và lock rộng

- Mỗi batch dùng transaction ngắn.
- Không giữ transaction mở trong lúc gọi API hoặc transform tốn thời gian.
- Không khóa toàn bảng nếu chỉ cần khóa các hàng trong batch.
- Tạo index theo quy trình phù hợp DB, tránh build index đồng thời với tải nặng nếu không được hỗ trợ.
- Kiểm tra execution plan trước khi chạy trên bảng lớn.
- Cân nhắc SKIP LOCKED hoặc claim row chỉ khi semantics và DB hỗ trợ, tránh bỏ sót vĩnh viễn.

Không đặt sleep trong khi giữ transaction/row lock. Commit xong mới chờ giữa các batch.

## 9. Retry, lỗi từng bản ghi và khả năng tiếp tục

Một backfill dài chắc chắn có thể gặp timeout, deadlock, lỗi mạng, constraint hoặc dữ liệu bất thường. Cần phân biệt lỗi tạm thời với lỗi vĩnh viễn.

### 9.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| Transient | Timeout, connection reset, deadlock | Retry có exponential backoff và jitter |
| Throttling | DB busy, rate limit | Giảm tốc độ, retry sau thời gian chờ |
| Data validation | Giá trị không hợp lệ, thiếu field bắt buộc | Cách ly bản ghi và ghi lý do |
| Constraint/business | Vi phạm unique hoặc invariant | Điều tra, không retry vô hạn |
| Schema/config | Cột chưa tồn tại, sai quyền | Pause job, sửa cấu hình rồi resume |
| Programming | Lỗi transform lặp lại | Dừng hoặc quarantine, sửa code/version |
| Resource exhaustion | OOM, disk full, connection pool cạn | Pause, giảm tài nguyên và xử lý nguyên nhân |

### 9.2. Exponential backoff có giới hạn

Một chiến lược minh họa:

```text
delay = min(base_delay × 2^attempt, max_delay)
actual_delay = random(delay × 0.5, delay × 1.5)
retry only while attempt < max_attempts
```

Jitter giúp nhiều worker không retry cùng lúc sau một sự cố. Cần đặt tổng thời gian retry và số lần thử tối đa; không retry vô hạn một lỗi dữ liệu vĩnh viễn.

### 9.3. Dead-letter/quarantine cho bản ghi lỗi

Nếu một số hàng lỗi nhưng phần còn lại của batch hợp lệ, có thể ghi lỗi vào bảng quarantine:

- job_id và partition_id.
- source primary key.
- transform_version.
- error_code và error_message đã làm sạch.
- số lần retry.
- thời điểm phát hiện.
- trạng thái xử lý thủ công.

Không ghi toàn bộ payload nhạy cảm vào error log. Chính sách phải nói rõ batch có được tiến cursor qua hàng lỗi sau khi quarantine thành công hay phải dừng. Nếu tiến qua, hàng lỗi phải được theo dõi như một phần chưa hoàn tất của migration và có quy trình reprocess.

### 9.4. Resume sau crash

Khi worker khởi động lại:

1. Đọc job metadata và checkpoint.
2. Kiểm tra transform/schema version tương thích.
3. Xác nhận partition lease chưa thuộc worker khác.
4. Đọc lại batch sau cursor đã commit.
5. Chạy lại batch nếu commit/checkpoint lần trước chưa hoàn tất.
6. Ghi metric resume và số hàng replay.
7. Tiếp tục cho tới high-watermark hoặc trạng thái hoàn tất.

Không lấy cursor từ log console hoặc biến môi trường được cập nhật thủ công. Checkpoint trong storage có thẩm quyền là nguồn tiến độ chính.

### 9.5. Lease và fencing khi có nhiều worker

Một worker có thể bị treo nhưng chưa chết; hệ thống điều phối có thể cấp partition cho worker mới. Nếu worker cũ tiếp tục chạy, hai worker có thể ghi đồng thời.

Dùng lease có thời hạn và epoch/fencing token:

- Worker claim partition và nhận epoch.
- Mỗi lần ghi/checkpoint phải xác nhận epoch còn hợp lệ.
- Worker hết lease không được phép commit tiếp.
- Worker mới lấy lease với epoch lớn hơn.
- Unique constraint/idempotency vẫn là lớp bảo vệ cuối.

Chỉ dùng lock trong bộ nhớ của process không bảo vệ được nhiều Pod hoặc nhiều region.

## 10. Mô hình trạng thái và điều khiển job

Một job backfill nên có trạng thái rõ ràng:

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
|---|---|---|
| CREATED | Đã khai báo job | VALIDATING |
| VALIDATING | Kiểm tra schema, quyền và phạm vi | READY hoặc FAILED |
| READY | Có thể bắt đầu | RUNNING |
| RUNNING | Đang xử lý batch | PAUSED, COMPLETED hoặc FAILED |
| PAUSED | Tạm dừng có chủ đích/throttling | RUNNING |
| COMPLETED | Đã quét và đối soát đạt | CLOSED |
| FAILED | Lỗi không thể tự tiếp tục | Sau sửa có thể resume theo policy |
| CANCELLED | Bị hủy theo quyết định | Cần quy trình tiếp tục hoặc job mới |

Pause khác cancel. Pause giữ checkpoint và có thể resume. Cancel dừng job; dữ liệu đã commit vẫn còn và cần đánh giá trước khi chạy lại.

Các thao tác pause/resume/cancel cần được audit: ai thực hiện, thời điểm, lý do, job version và checkpoint tại thời điểm thao tác.

## 11. Ví dụ pseudocode cho worker backfill

Ví dụ dưới đây minh họa keyset pagination, batch transaction, idempotent upsert và checkpoint. Cần thay các hàm DB bằng API thực tế của hệ quản trị đang dùng.

```javascript
async function runBackfill(jobId, partitionId) {
  const job = await loadJob(jobId);
  assertCompatibleTransform(job.transformVersion);
  const lease = await acquirePartitionLease(partitionId);

  try {
    let checkpoint = await loadCheckpoint(jobId, partitionId);

    while (checkpoint.cursor < checkpoint.highWatermark) {
      await assertLeaseValid(lease);

      const batch = await readNextBatch({
        partitionId,
        after: checkpoint.cursor,
        through: checkpoint.highWatermark,
        limit: job.batchSize
      });

      if (batch.length === 0) {
        break;
      }

      const transformed = batch.map(transformRecord);
      const nextCursor = batch[batch.length - 1].id;

      await db.transaction(async (tx) => {
        await upsertIdempotently(tx, transformed);
        await saveCheckpoint(tx, {
          jobId,
          partitionId,
          cursor: nextCursor,
          transformVersion: job.transformVersion,
          leaseEpoch: lease.epoch
        });
      });

      checkpoint.cursor = nextCursor;
      await publishProgressMetrics(jobId, batch.length);
      await throttleAccordingToDatabaseHealth();
    }

    await markPartitionScanned(jobId, partitionId);
  } finally {
    await releaseLease(lease);
  }
}
```

Đây là pseudocode, chưa xử lý mọi lỗi và concurrency. Trong triển khai thật:

- readNextBatch cần query có index và cursor duy nhất.
- transformRecord phải xác định rõ input version và xử lý dữ liệu lỗi.
- upsertIdempotently phải tránh ghi đè dữ liệu mới hơn.
- saveCheckpoint phải nằm cùng transaction với write nếu cùng DB.
- Nếu checkpoint storage khác DB, thiết kế replay an toàn theo thứ tự commit dữ liệu trước checkpoint.
- assertLeaseValid phải được enforce ở nơi commit/checkpoint, không chỉ kiểm tra một lần đầu vòng.
- throttleAccordingToDatabaseHealth cần có giới hạn cứng và khả năng pause.
- Job phải có high-watermark hoặc snapshot/CDC boundary rõ ràng.

### 11.1. Ví dụ cấu hình giới hạn tải

```yaml
backfill:
  jobId: normalize-customer-v3
  batchSize: 300
  maxWorkers: 2
  maxRowsPerSecond: 600
  maxBatchDurationSeconds: 5
  retry:
    maxAttempts: 5
    baseDelayMilliseconds: 250
    maxDelaySeconds: 30
  throttle:
    maxDatabaseCpuPercent: 65
    maxReplicaLagSeconds: 20
    maxApplicationP95Milliseconds: 250
  checkpoint:
    everyBatch: true
    store: database
```

Các con số chỉ là ví dụ. Cần chọn theo baseline, SLO, replication topology và tải thật. Không sao chép nguyên cấu hình vào production mà chưa đo headroom. Ngưỡng replica lag phải phù hợp RPO và hệ thống downstream; ngưỡng CPU không thay thế việc theo dõi lock, I/O và latency.

## 12. Chạy backfill trên Kubernetes hoặc cloud

Backfill có thể chạy như Job, CronJob, worker Deployment hoặc workflow orchestration. Chọn cách chạy dựa trên thời gian thực thi, khả năng resume và cách điều phối.

### 12.1. Kubernetes Job

Một Job có thể chạy worker tới khi hoàn thành:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: normalize-customer-backfill
  namespace: data-migrations
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 14400
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: backfill-worker
      containers:
        - name: worker
          image: registry.example.com/data-backfill@sha256:REPLACE_WITH_DIGEST
          args:
            - run
            - --job-id=normalize-customer-v3
            - --partition=0
          env:
            - name: BACKFILL_CONFIG
              value: /etc/backfill/config.yaml
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Manifest chỉ minh họa cách đóng gói worker. Cần bổ sung volume/config, secret qua secret manager, network policy, security context, observability và cách tạo partition. backoffLimit bằng 0 tránh Kubernetes tự restart task một cách mù quáng; ứng dụng vẫn có thể resume từ checkpoint khi Job mới được tạo. Có thể chọn policy khác nếu worker xử lý SIGTERM, checkpoint và retry đúng.

### 12.2. Không dùng restart policy thay cho checkpoint

Kubernetes có thể restart Pod, nhưng không biết batch nào đã commit. Worker phải lưu checkpoint độc lập với filesystem container. Không ghi cursor duy nhất vào file trong container ephemeral rồi kỳ vọng nó còn sau khi Pod bị thay thế.

Khi nhận SIGTERM hoặc preemption:

1. Ngừng lấy batch mới.
2. Hoàn tất hoặc rollback transaction hiện tại trong thời hạn grace.
3. Commit checkpoint nếu batch đã thành công.
4. Nhả lease nếu có thể.
5. Thoát trước khi Pod bị kill.

Nếu Pod bị kill đột ngột, lần chạy sau vẫn phải replay an toàn.

### 12.3. Cloud batch/orchestration

Trên cloud có thể dùng container job, workflow engine hoặc batch service. Dù công cụ khác nhau, các nguyên tắc không đổi:

- Job ID và partition ID ổn định.
- Checkpoint lưu trong database/storage bền vững.
- Secret lấy từ secret manager/workload identity.
- Throttling theo DB health.
- Retry có giới hạn và quarantine.
- Metric, log và audit theo job.
- Có pause/resume/cancel và owner chịu trách nhiệm.

Nếu orchestration retry toàn bộ task, worker phải idempotent. Không dựa vào việc nền tảng chỉ chạy task đúng một lần.

## 13. Đối soát và xác nhận hoàn tất

Backfill không hoàn tất chỉ vì cursor đã tới high-watermark. Cần chứng minh dữ liệu đích đúng và các thay đổi đồng thời đã được áp dụng.

### 13.1. Kiểm tra số lượng

So sánh:

- Số hàng đủ điều kiện trong snapshot.
- Số hàng đã scan.
- Số hàng ghi thành công.
- Số hàng được bỏ qua có lý do.
- Số hàng lỗi/quarantine.
- Số hàng còn thiếu hoặc trùng ở bảng đích.

Số lượng bằng nhau chưa chứng minh nội dung đúng, nhưng chênh lệch phải được giải thích.

### 13.2. Kiểm tra nội dung và invariant

Có thể dùng:

- Count theo partition/tenant.
- Checksum/hash theo range hoặc nhóm dữ liệu.
- So sánh giá trị transform giữa nguồn và đích trên mẫu đại diện.
- Kiểm tra unique constraint và foreign key.
- Kiểm tra NULL, format, enum và business invariant.
- Reconciliation theo CDC offset/watermark.
- Kiểm tra không còn hàng pending/quarantine ngoài chính sách.

Checksum cần chuẩn hóa thứ tự, encoding và giá trị NULL. Không hash toàn bảng bằng một truy vấn nặng vào giờ cao điểm nếu có thể chia range và giới hạn tải.

### 13.3. Đối soát sau CDC

Nếu dùng CDC, xác nhận:

- Consumer đã áp dụng tới offset/LSN mục tiêu.
- Không còn backlog vượt ngưỡng.
- Event không bị bỏ sót hoặc xử lý sai thứ tự.
- Delete/tombstone được phản ánh.
- Không có update cũ ghi đè update mới.
- Số liệu nguồn và đích khớp theo watermark đã xác định.

### 13.4. Chỉ cutover khi có bằng chứng

Trước khi chuyển read path hoặc ngừng ghi schema cũ:

1. Backfill lịch sử đã hoàn tất.
2. CDC/dual-write đã bắt kịp.
3. Đối soát count và nội dung đạt.
4. Ứng dụng mới đọc dữ liệu đích đúng.
5. Phiên bản cũ và mới tương thích trong giai đoạn mixed-version.
6. Có phương án rollback/forward-fix nếu cutover lỗi.
7. Owner dữ liệu và service owner phê duyệt.

Không xóa cột/bảng cũ ngay khi backfill vừa xong. Dùng giai đoạn expand-migrate-contract: thêm cấu trúc mới, backfill, chuyển đọc, ngừng ghi cấu trúc cũ sau thời gian xác nhận, rồi mới contract/drop trong release riêng.

## 14. Runbook xử lý sự cố backfill

### Tình huống A — Database quá tải

Dấu hiệu: DB CPU/IOPS tăng, query latency và app p95 tăng, lock wait nhiều.

1. Pause worker hoặc giảm rate/concurrency.
2. Xác định query/partition tạo tải lớn.
3. Kiểm tra transaction đang mở và lock.
4. Đợi chỉ số trở lại vùng an toàn.
5. Resume từ checkpoint đã commit.
6. Giảm batch size hoặc đổi lịch chạy.
7. Theo dõi SLO ứng dụng sau khi resume.

Không tăng batch size để “chạy cho xong” khi DB đang quá tải.

### Tình huống B — Worker crash sau khi ghi dữ liệu nhưng trước checkpoint

1. Xác định batch cuối cùng đã commit.
2. Resume từ checkpoint cũ.
3. Batch có thể được chạy lại.
4. Upsert/idempotency ngăn tạo dữ liệu trùng.
5. Kiểm tra số hàng và transform version sau replay.

Đây là lý do dữ liệu phải được ghi trước checkpoint nếu hai nơi không có transaction chung.

### Tình huống C — Một hàng vi phạm constraint

1. Xác định source key và error code.
2. Kiểm tra lỗi có thể retry hay là dữ liệu không hợp lệ.
3. Nếu permanent, ghi quarantine với lý do.
4. Tiến cursor chỉ khi chính sách cho phép và lỗi đã được theo dõi.
5. Tạo quy trình sửa/reprocess.
6. Không đánh dấu job hoàn tất nếu còn quarantine chưa được chấp nhận theo tiêu chí.

### Tình huống D — Logic transform thay đổi giữa job

1. Pause job.
2. So sánh transform version trong code và checkpoint.
3. Không tiếp tục bằng version mới nếu semantics không tương thích.
4. Xác định dữ liệu đã ghi theo version cũ.
5. Tạo job reprocess/version mới hoặc migration bù.
6. Đối soát và lưu quan hệ giữa hai lần chạy.

### Tình huống E — Replication lag vượt ngưỡng

1. Giảm write rate hoặc pause backfill.
2. Kiểm tra WAL/binlog throughput và replica health.
3. Không promotion/failover dựa trên replica chưa đáp ứng RPO.
4. Resume khi lag giảm và có đủ headroom.
5. Đối chiếu CDC position để bảo đảm không bỏ sót thay đổi.

## 15. Bài thực hành: backfill cột chuẩn hóa cho bảng customer

**Bối cảnh:** Bảng `customer` có 20 triệu hàng. Release mới cần cột `normalized_email` để phục vụ tìm kiếm. Ứng dụng vẫn cho phép user đổi email trong lúc backfill. Database có một primary và hai read replica; replication lag mục tiêu dưới 15 giây. Đội vận hành muốn chạy worker trên Kubernetes trong giờ thấp điểm.

### Nhiệm vụ

1. Thiết kế expand migration để thêm cột và index mà chưa phá vỡ ứng dụng cũ.
2. Chọn cursor ổn định, high-watermark và cách xử lý ID được cấp trước nhưng commit trễ.
3. Quyết định có dùng snapshot + CDC, dual-write hay version guard để bắt email thay đổi đồng thời.
4. Định nghĩa checkpoint theo partition: job ID, cursor, watermark, transform version, schema version và lease epoch.
5. Chọn batch size ban đầu, max worker và max rows/second dựa trên headroom.
6. Đặt ngưỡng pause khi DB CPU, app p95, lock wait hoặc replica lag vượt giới hạn.
7. Viết upsert idempotent không ghi đè email mới hơn.
8. Mô phỏng crash sau khi commit dữ liệu nhưng trước khi ghi checkpoint.
9. Mô phỏng deadlock, timeout và một hàng email lỗi; xác định retry/quarantine.
10. Đối soát count, NULL, checksum theo partition và CDC watermark.
11. Xác nhận ứng dụng mới đọc dữ liệu đích đúng trước khi cutover.
12. Viết kế hoạch rollback/forward-fix và điều kiện contract/drop cột cũ.

### Bảng cấu hình thử nghiệm

| Tham số | Giá trị thử nghiệm | Cách xác nhận |
|---|---:|---|
| Tổng hàng đủ điều kiện | 20.000.000 | Snapshot count |
| Batch size ban đầu | 300 | Đo thời gian/lock mỗi batch |
| Max workers | 2 | Theo DB headroom |
| Max rows/second | 600 | Theo dõi DB và app SLO |
| Replica lag pause | 15 giây | Replication metric |
| Transform version | v1 | Lưu trong job/checkpoint |
| Checkpoint | Mỗi batch | Xác minh transaction |
| Retry | 5 lần có backoff | Error classification |
| Quarantine | Có | Theo dõi và reprocess |
| Cutover | Sau reconciliation | Approval của data owner |

Các con số là điểm khởi đầu cho bài thực hành, không phải khuyến nghị production phổ quát. Cần điều chỉnh bằng kết quả đo trên môi trường tương đồng và headroom thực tế.

### Ma trận thử nghiệm resume

| Điểm dừng | Dữ liệu đã commit? | Checkpoint đã tiến? | Kết quả khi resume |
|---|---|---|---|
| Trước khi đọc batch | Không | Không | Đọc batch bình thường |
| Trong khi transform | Không | Không | Chạy lại batch |
| Trong transaction trước commit | Chưa | Chưa | Transaction rollback, chạy lại |
| Sau commit cùng checkpoint | Có | Có | Bắt đầu batch tiếp theo |
| Dữ liệu commit, checkpoint ở store khác chưa ghi | Có | Chưa | Replay batch, upsert idempotent |
| Sau khi checkpoint ghi | Có | Có | Bắt đầu từ cursor mới |

### Câu hỏi tự kiểm tra

1. **Vì sao keyset pagination phù hợp hơn OFFSET cho bảng lớn?**  
   *Keyset dùng cursor/index để tiếp tục sau khóa đã xử lý, tránh phải bỏ qua số lượng hàng ngày càng lớn.*

2. **Checkpoint nên được ghi trước hay sau dữ liệu?**  
   *Chỉ tiến checkpoint sau khi dữ liệu batch đã commit; nếu cùng database, cập nhật trong cùng transaction.*

3. **Tại sao backfill cần idempotent?**  
   *Worker có thể replay batch sau crash hoặc timeout; idempotency ngăn tạo kết quả trùng và cho phép resume an toàn.*

4. **High-watermark có tự bắt được mọi insert/update trong lúc chạy không?**  
   *Không. Cần snapshot/CDC, version guard hoặc cơ chế khác để bắt thay đổi đồng thời và insert commit trễ.*

5. **Khi replica lag vượt ngưỡng nên tăng hay giảm tốc độ?**  
   *Giảm tốc hoặc pause để bảo vệ replication và RPO.*

6. **Job đã quét tới high-watermark có đồng nghĩa migration hoàn tất không?**  
   *Không. Còn phải xử lý CDC, quarantine và đối soát count, nội dung, invariant trước cutover.*

## 16. Checklist vận hành backfill

**Trước khi chạy**

- [ ] Phạm vi, transform rule, schema version và high-watermark được xác định.
- [ ] Có snapshot/CDC hoặc cơ chế bắt thay đổi đồng thời.
- [ ] Cursor có thứ tự duy nhất và index phù hợp.
- [ ] Batch size, concurrency, rate limit và ngưỡng pause được đặt.
- [ ] Transform idempotent và không tạo side effect nghiệp vụ ngoài ý muốn.
- [ ] Checkpoint, partition lease và fencing được thiết kế.
- [ ] Có backup/restore hoặc phương án phục hồi dữ liệu phù hợp.
- [ ] Đã thử dry-run trên dữ liệu đại diện.

**Trong khi chạy**

- [ ] Theo dõi rows scanned/written/skipped/failed.
- [ ] Theo dõi DB CPU, IOPS, query latency, lock wait và connection pool.
- [ ] Theo dõi WAL/binlog, replication lag và storage.
- [ ] Adaptive throttle giảm tải khi vượt ngưỡng.
- [ ] Checkpoint chỉ tiến sau commit.
- [ ] Retry có giới hạn; lỗi vĩnh viễn được quarantine.
- [ ] Lease ngăn hai worker cùng sở hữu partition.
- [ ] Pause/resume/cancel có audit.

**Trước cutover**

- [ ] Đã tới high-watermark và CDC đã bắt kịp.
- [ ] Không còn lỗi/quarantine chưa được xử lý hoặc chấp nhận rõ ràng.
- [ ] Count, checksum và business invariant đạt.
- [ ] Ứng dụng mới đọc dữ liệu đích đúng.
- [ ] Phiên bản cũ/mới tương thích trong giai đoạn chuyển tiếp.
- [ ] Rollback/forward-fix và data owner approval đã sẵn sàng.

**Sau cutover**

- [ ] Theo dõi lỗi đọc/ghi và metric nghiệp vụ.
- [ ] Giữ cấu trúc cũ trong thời gian xác nhận.
- [ ] Không drop cột/bảng cũ trong cùng bước backfill.
- [ ] Lưu checkpoint, audit, transform version và kết quả reconciliation.
- [ ] Xóa tài nguyên worker và secret tạm theo quy trình.

**Kết luận:** backfill production cần được tổ chức như một job có giới hạn tải và có khả năng phục hồi. Chia dữ liệu theo cursor/partition ổn định, chỉ tiến checkpoint sau commit, làm cho mỗi batch idempotent và điều tiết tốc độ theo headroom database. Khi dữ liệu vẫn thay đổi, kết hợp snapshot với CDC hoặc cơ chế version/dual-write đã kiểm chứng. Chỉ cutover sau khi đã bắt kịp thay đổi, xử lý lỗi và đối soát dữ liệu; việc cursor chạm high-watermark tự nó chưa chứng minh migration hoàn tất.
