# Thử nghiệm migration và backfill với dữ liệu có kích thước đại diện

## 1. Vì sao phải thử migration và backfill ở quy mô gần production?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển traffic, kiểm tra sức khỏe, quan sát release, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Migration thay đổi cấu trúc hoặc quy tắc lưu trữ dữ liệu. Backfill đọc dữ liệu đã tồn tại rồi tính toán, chuẩn hóa hoặc ghi thêm giá trị theo schema mới. Cả hai có thể ảnh hưởng trực tiếp tới thời gian phục vụ, tính đúng đắn của dữ liệu và khả năng quay lui.

Một migration chạy thành công trên vài nghìn dòng không chứng minh nó an toàn trên hàng trăm triệu dòng. Khi quy mô tăng, các vấn đề có thể xuất hiện mà dữ liệu nhỏ không thể bộc lộ:

- Thời gian chạy tăng do số dòng, index và quan hệ dữ liệu.
- Lock giữ lâu làm request production chờ hoặc timeout.
- Transaction lớn tạo nhiều WAL/redo log, replication lag và áp lực storage.
- Backfill cạnh tranh CPU, I/O và connection với workload thật.
- Dữ liệu lệch phân phối, tenant lớn hoặc hot key làm một số batch chậm hơn nhiều.
- Null, duplicate, giá trị legacy và dữ liệu bất thường làm logic chuyển đổi sai.
- Job bị dừng giữa chừng để lại trạng thái cập nhật một phần.
- Retry không idempotent có thể ghi đè dữ liệu mới hoặc tạo side effect trùng.
- Replica, cache, search index và event consumer có thể chưa theo kịp dữ liệu nguồn.

Thử nghiệm với dữ liệu có kích thước và phân phối đại diện giúp phát hiện các vấn đề này trước khi production chịu tác động. Mục tiêu không chỉ là chứng minh migration chạy xong, mà còn phải đo được thời gian, mức tiêu thụ tài nguyên, tác động tới workload, khả năng resume và tính đúng đắn sau khi chạy.

Sau bài học, người học có thể:

1. Xây dựng bộ dữ liệu thử nghiệm đại diện cho quy mô và phân phối production.
2. Chọn cách tạo, masking hoặc tổng hợp dữ liệu an toàn.
3. Thiết lập môi trường thử nghiệm tương đương production.
4. Phân biệt schema migration, data migration và backfill.
5. Thiết kế expand-contract để hỗ trợ phiên bản cũ và mới cùng tồn tại.
6. Chạy backfill theo batch có giới hạn, checkpoint và idempotency.
7. Đo thời gian, lock, I/O, WAL, replication lag và ảnh hưởng tới request.
8. Kiểm tra tính đúng đắn bằng count, aggregate, checksum và reconciliation.
9. Diễn tập pause, resume, retry, failure và rollback.
10. Đưa ra quyết định go/no-go dựa trên bằng chứng và RTO.

## 2. Phân biệt schema migration, data migration và backfill

Ba khái niệm này có liên quan nhưng không đồng nghĩa.

| Loại thay đổi | Mục tiêu | Ví dụ | Rủi ro chính |
|---|---|---|---|
| Schema migration | Thay đổi cấu trúc database | Thêm cột, index, constraint, bảng | Lock, table rewrite, thời gian DDL |
| Data migration | Chuyển dữ liệu sang cấu trúc hoặc semantics mới | Chuyển bảng cũ sang bảng mới, đổi mã trạng thái | Sai mapping, mất dữ liệu, consistency |
| Backfill | Tính và ghi giá trị mới cho dữ liệu đã tồn tại | Điền cột normalized_status cho các order cũ | Tải lớn, batch lỗi, ghi đè cập nhật mới |

Một release có thể cần cả ba. Ví dụ:

1. Thêm cột mới để lưu trạng thái chuẩn hóa.
2. Cập nhật ứng dụng để ghi đồng thời trường cũ và trường mới.
3. Backfill dữ liệu lịch sử theo batch.
4. Xác minh dữ liệu mới.
5. Chuyển read path sang trường mới.
6. Sau khi hết rollback window, xóa trường cũ trong một release riêng.

Không nên gom toàn bộ quy trình thành một câu lệnh migration dài nếu điều đó tạo transaction lớn, lock dài hoặc không thể resume.

## 3. Dữ liệu đại diện phải giống production ở những khía cạnh nào?

### 3.1. Kích thước tổng thể

Bộ dữ liệu cần phản ánh quy mô dự kiến trong thời gian vận hành:

- Số dòng của từng bảng.
- Kích thước trung bình và p95 của row.
- Số lượng index và kích thước index.
- Số lượng partition.
- Số foreign key và quan hệ giữa bảng.
- Số tenant hoặc customer.
- Tỷ lệ dữ liệu mới so với dữ liệu cũ.
- Tổng dung lượng database và tốc độ tăng trưởng.

Một bảng có 10 triệu dòng nhỏ với hai index không đại diện cho bảng 10 triệu dòng có JSON lớn, sáu index và nhiều foreign key.

### 3.2. Phân phối dữ liệu

Tổng số dòng giống production chưa đủ. Cần mô phỏng phân phối:

- Tỷ lệ NULL, empty string và default value.
- Tỷ lệ từng enum/status.
- Độ lệch phân phối giữa tenant.
- Tỷ lệ duplicate hoặc gần duplicate.
- Giá trị biên và dữ liệu legacy.
- Ngày tháng cũ/mới và timezone.
- Payload ngắn, trung bình và rất lớn.
- Dữ liệu thiếu quan hệ hoặc quan hệ nhiều cấp.
- Tỷ lệ record đã archived/deleted/soft-deleted.

Ví dụ, production có một tenant chiếm 45% số order. Nếu test chia đều 1.000 tenant, phép thử sẽ bỏ qua hot partition hoặc hot index page có thể xuất hiện trong production.

### 3.3. Temporal distribution và write pattern

Backfill thường chạy trong khi ứng dụng tiếp tục ghi dữ liệu. Cần phản ánh:

- Tỷ lệ insert/update/delete mới.
- Tần suất cập nhật record cũ.
- Số transaction đồng thời.
- Mẫu burst theo giờ.
- Batch job chạy trùng thời điểm.
- Retention và archive policy.
- Các luồng event phát sinh từ cập nhật dữ liệu.

Một test chỉ chạy backfill trên database đứng yên có thể bỏ sót race condition giữa backfill và request mới.

### 3.4. Index, constraint và physical layout

Migration có thể bị chi phối bởi cấu trúc vật lý:

- B-tree hoặc index loại khác.
- Partial index và composite index.
- Foreign key và unique constraint.
- Partitioning.
- Table bloat/dead tuples.
- Fragmentation hoặc clustering.
- Compression.
- Replication topology.

Không nên tạo dữ liệu thử nghiệm rồi bỏ index để migration chạy nhanh, nếu production có index đó và vẫn cần duy trì workload.

### 3.5. Dữ liệu bất thường và legacy

Bao gồm:

- Giá trị status không nằm trong enum mới.
- Timestamp sai hoặc thiếu timezone.
- Text chứa ký tự ngoài dự kiến.
- Decimal vượt precision.
- Record orphan.
- ID trùng do import cũ.
- Dữ liệu mã hóa theo format cũ.
- Row có payload lớn bất thường.

Migration phải có quy tắc xử lý rõ: chuyển đổi, đưa vào quarantine, đánh dấu cần review hoặc dừng. Không âm thầm gán mọi giá trị lạ về một default nếu điều đó che giấu lỗi dữ liệu.

## 4. Tạo dữ liệu thử nghiệm an toàn

### 4.1. Synthetic data

Synthetic data được tạo mới theo schema và phân phối đã mô tả. Ưu điểm:

- Không mang dữ liệu cá nhân thật.
- Có thể điều chỉnh volume, skew và edge cases.
- Có thể tái tạo bằng seed cố định.
- Dễ tạo trạng thái lỗi có kiểm soát.
- Có thể chia theo tenant, region và thời gian.

Hạn chế là dữ liệu tổng hợp có thể không mô phỏng chính xác độ phức tạp hoặc lịch sử thực tế. Cần xác định rõ những đặc điểm nào đã được mô phỏng và đặc điểm nào còn thiếu.

### 4.2. Masked production snapshot

Snapshot từ production có thể phản ánh chính xác distribution và physical layout hơn, nhưng cần:

- Phê duyệt quyền sử dụng.
- Mask hoặc tokenize thông tin cá nhân.
- Xóa credential, token, secret và dữ liệu nhạy cảm.
- Bảo vệ quan hệ tham chiếu sau masking.
- Kiểm tra dữ liệu trong log, backup và export.
- Giới hạn quyền truy cập và retention.
- Xóa snapshot theo policy khi hết nhu cầu.

Masking phải giữ đặc tính cần cho thử nghiệm. Ví dụ, thay email bằng chuỗi ngẫu nhiên nhưng giữ nguyên độ dài, tính duy nhất và quan hệ theo tenant nếu các yếu tố đó ảnh hưởng index hoặc query plan.

### 4.3. Giữ referential integrity

Nếu thay ID hoặc khóa tham chiếu, cần áp dụng mapping nhất quán trên mọi bảng liên quan. Nếu không, foreign key và join pattern sẽ khác production.

Dữ liệu tổng hợp cần giữ:

- Cardinality.
- Quan hệ một-nhiều/nhiều-nhiều.
- Tỷ lệ orphan nếu production có legacy orphan được chấp nhận.
- Tenant ownership.
- Phân bố parent/child.
- Tính duy nhất của key.

### 4.4. Tạo dữ liệu có thể tái lập

Lưu metadata của dataset:

- Dataset ID và seed.
- Thời điểm tạo.
- Generator version.
- Số dòng theo bảng.
- Phân phối chính.
- Index/partition layout.
- Masking version.
- Snapshot hoặc fixture reference.
- Những khác biệt có chủ ý so với production.

Không cần lưu dữ liệu nhạy cảm trong release record; chỉ lưu metadata và reference tới nơi lưu an toàn.

## 5. Mức độ đại diện và chiến lược tăng quy mô

### 5.1. Các mức test

| Mức | Dữ liệu | Mục tiêu |
|---|---|---|
| Unit/logic | Vài dòng edge case | Kiểm tra mapping và semantics |
| Component | Vài nghìn đến hàng trăm nghìn dòng | Kiểm tra transaction, retry, idempotency |
| Scale rehearsal | Tỷ lệ đáng kể của production | Đo throughput, lock, I/O và batch behavior |
| Full-size rehearsal | Gần bằng production hoặc snapshot đã mask | Ước lượng thời gian và tác động ở quy mô thật |
| Production canary | Dữ liệu thật trong phạm vi kiểm soát | Xác minh hành vi với traffic và workload thật |

Các mức số dòng chỉ là gợi ý. Một bảng nhỏ nhưng có index phức tạp có thể cần test scale sớm; một bảng lớn nhưng append-only và không có rewrite có thể có profile khác.

### 5.2. Không ngoại suy tuyến tính một cách máy móc

Nếu backfill 1 triệu dòng mất 2 phút, không thể mặc định 100 triệu dòng sẽ mất 200 phút. Khi quy mô tăng:

- Cache không còn chứa toàn bộ working set.
- I/O chuyển từ memory sang disk.
- Index lớn hơn và cache hit giảm.
- WAL/redo log tăng.
- Replica lag có thể làm chậm hoặc buộc pause.
- Vacuum/compaction cạnh tranh tài nguyên.
- Hot partition hoặc lock contention xuất hiện.
- Throughput có thể giảm theo thời gian.

Cần chạy ở nhiều scale point và quan sát đường cong throughput, không chỉ đo một điểm nhỏ.

### 5.3. Ước lượng thời gian

Một ước lượng sơ bộ:

~~~text
estimated_backfill_time =
  rows_remaining / effective_rows_per_second
  + validation_time
  + index_or_constraint_work
  + replication_catchup_time
  + operational_pause_budget
~~~

Effective throughput phải được đo trong điều kiện có workload đồng thời và giới hạn tài nguyên giống production. Nếu throughput thay đổi theo batch, có thể dùng tốc độ p50/p95 hoặc kịch bản bảo thủ để ước lượng.

### 5.4. Kiểm tra tăng trưởng trong rollback window

Không chỉ test số dòng hiện tại. Nếu migration sẽ chạy sau vài tháng nữa, cần dự báo volume tại thời điểm release. Thử nghiệm nên bao phủ:

- Dataset hiện tại.
- Dataset dự kiến khi release.
- Tốc độ insert trong lúc backfill.
- Tăng trưởng trong observation window.
- Retention hoặc archive đang diễn ra.

## 6. Môi trường thử nghiệm tương đương production

### 6.1. Database engine và version

Cần dùng cùng loại engine và version hoặc xác định rõ khác biệt:

- PostgreSQL/MySQL/SQL Server/Oracle hoặc engine tương ứng.
- Major/minor version.
- Extension.
- Collation và timezone.
- Isolation level.
- Replication mode.
- Parameter group.
- DDL behavior.

Một DDL có thể nhanh trên engine/version này nhưng gây table rewrite hoặc lock trên engine khác.

### 6.2. Tài nguyên và storage

So sánh:

- CPU và memory.
- Storage type và IOPS.
- Throughput.
- Network bandwidth.
- Cache size.
- Disk latency.
- WAL/redo log capacity.
- Replica count và replication topology.

Nếu test database nhỏ hơn production nhiều lần, throughput có thể cao giả tạo do toàn bộ index nằm trong memory.

### 6.3. Workload đồng thời

Chạy workload đại diện trong khi migration/backfill diễn ra:

- Read query thường xuyên.
- Insert/update/delete.
- Transaction dài.
- Batch job.
- Event consumer.
- Report/analytics query.
- Backup hoặc replication.

Mục tiêu là đo migration trong bối cảnh database vẫn phục vụ ứng dụng, không phải chỉ đo tốc độ tối đa trên database rảnh.

### 6.4. Kiểm tra environment drift

Ghi lại cấu hình test và production:

- Database parameters.
- Indexes/constraints.
- Connection pool.
- Network path.
- Replica topology.
- Migration tool version.
- Batch size và concurrency.
- Monitoring query.

Nếu môi trường test khác production, ghi rõ giới hạn khi diễn giải kết quả.

## 7. Thiết kế migration tương thích nhiều phiên bản

### 7.1. Expand-contract

Expand-contract chia thay đổi phá vỡ tương thích thành nhiều release:

1. **Expand:** thêm schema mới theo cách code cũ vẫn hoạt động.
2. **Compatibility release:** code mới có thể đọc/ghi cả format cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ sang format mới theo batch.
4. **Verify:** kiểm tra dữ liệu và đồng bộ.
5. **Switch read:** chuyển read path sang schema mới.
6. **Stop old writes:** dừng ghi trường cũ sau khi mọi writer cũ đã được thay.
7. **Contract:** xóa schema cũ trong release riêng sau rollback window.

Cách này hỗ trợ Rolling Update và Blue-Green vì phiên bản cũ và mới có thể cùng chạy trong một khoảng thời gian.

### 7.2. Thứ tự rollout ứng dụng và migration

Một trình tự phổ biến:

- Deploy schema mở rộng.
- Deploy code hỗ trợ cả schema cũ và mới.
- Bật dual-write hoặc cơ chế đồng bộ.
- Chạy backfill.
- Validate và reconcile.
- Chuyển đọc sang trường mới.
- Theo dõi trong rollback window.
- Dừng writer cũ.
- Contract schema sau khi không còn consumer cũ.

Thứ tự cụ thể phụ thuộc hướng tương thích. Không deploy code chỉ đọc trường mới trước khi dữ liệu đã được backfill và kiểm chứng.

### 7.3. Dual-write và race condition

Nếu ứng dụng tiếp tục cập nhật dữ liệu trong khi backfill chạy, cần tránh tình huống backfill ghi giá trị cũ đè lên dữ liệu mới.

Ví dụ:

- Request cập nhật status từ PENDING sang SHIPPED.
- Dual-write ghi status mới vào cột cũ và cột mới.
- Backfill đọc giá trị cũ trước đó rồi ghi lại cột mới.
- Nếu không có điều kiện bảo vệ, backfill có thể ghi đè SHIPPED bằng PENDING.

Giải pháp có thể gồm:

- Deploy dual-write trước khi backfill.
- Chỉ backfill các row chưa có giá trị mới.
- Dùng version/timestamp hoặc optimistic concurrency.
- Cập nhật trong transaction với điều kiện version không đổi.
- Dùng CDC hoặc change log để áp dụng các thay đổi phát sinh trong lúc backfill.
- Reconcile sau backfill để tìm chênh lệch.

### 7.4. Backfill không thay thế change capture

Backfill xử lý dữ liệu tồn tại tại thời điểm quét. Nó không tự động xử lý các thay đổi phát sinh sau khi cursor đã đi qua.

Nếu dữ liệu tiếp tục thay đổi, cần dual-write, CDC, event log hoặc một vòng reconciliation cuối để bảo đảm không bỏ sót.

## 8. Thử nghiệm DDL và tác động lock

### 8.1. Phân loại DDL

DDL có thể gồm:

- Thêm cột nullable.
- Thêm cột với default.
- Đổi kiểu dữ liệu.
- Thêm constraint.
- Tạo index.
- Đổi tên hoặc xóa cột.
- Tạo bảng hoặc partition.
- Rebuild index.
- Thay primary key.

Mỗi thao tác có đặc tính lock và thời gian khác nhau theo engine/version. Không kết luận một câu lệnh là online chỉ dựa vào tên hoặc syntax.

### 8.2. Lock duration và lock queue

Một migration có thể giữ lock ngắn nhưng vẫn gây tác động lớn nếu phải chờ lock hoặc làm các request khác xếp hàng.

Cần đo:

- Thời gian chờ lock.
- Thời gian giữ lock.
- Số transaction bị block.
- p95/p99 query latency.
- Timeout/deadlock.
- Lock queue và transaction age.

Đặt lock timeout phù hợp để migration fail nhanh khi không lấy được lock trong cửa sổ cho phép, thay vì chờ lâu rồi làm nghẽn service.

### 8.3. Tạo index online/concurrently

Một số database hỗ trợ cách tạo index giảm mức block đối với write workload. Ví dụ PostgreSQL:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_status_v2
ON orders (normalized_status);
~~~

Trong PostgreSQL, CREATE INDEX CONCURRENTLY không được chạy bên trong transaction block thông thường. Nó có thể chạy lâu hơn và vẫn có thể thất bại; cần kiểm tra index state và dọn index invalid nếu cần trước khi retry. Hành vi cụ thể phụ thuộc engine/version.

### 8.4. Test DDL ở quy mô đại diện

Đo:

- Tổng thời gian DDL.
- Lock acquisition và lock hold.
- Disk growth.
- CPU/I/O.
- WAL/redo log.
- Replica lag.
- Query latency trong lúc DDL.
- Khả năng cancel và phục hồi sau cancel.

Không chạy DDL nặng cùng lúc với backfill và index rebuild nếu chưa kiểm tra cạnh tranh tài nguyên.

## 9. Thiết kế backfill theo batch

### 9.1. Vì sao không cập nhật toàn bảng trong một transaction?

Một transaction khổng lồ có thể:

- Giữ row lock lâu.
- Tạo lượng WAL/redo log lớn.
- Tăng replication lag.
- Tăng rollback time nếu lỗi.
- Làm vacuum/cleanup khó khăn.
- Tăng disk usage.
- Gây lock contention với request thật.

Batch nhỏ tạo checkpoint tự nhiên và cho phép pause/resume. Nhưng batch quá nhỏ có overhead lớn; batch quá lớn gây lock và I/O spike. Cần đo để chọn kích thước phù hợp.

### 9.2. Chọn batch size

Bắt đầu với batch nhỏ, đo duration và tác động, sau đó tăng dần. Ghi:

- Rows per batch.
- Batch duration.
- Rows per second.
- Lock wait.
- CPU/I/O.
- WAL generation.
- Replica lag.
- Query p95/p99.
- Error/retry count.

Có thể điều chỉnh batch size hoặc pause giữa các batch dựa trên ngưỡng. Không chọn batch chỉ theo số dòng mà không xét row size và index update cost.

### 9.3. Keyset pagination

Đối với một worker tuần tự, có thể dùng keyset pagination theo primary key thay vì OFFSET lớn:

~~~sql
SELECT id
FROM orders
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
~~~

Sau khi xử lý thành công, lưu checkpoint last_id. OFFSET lớn có thể làm database phải quét và bỏ qua nhiều dòng; keyset thường phù hợp hơn khi khóa sắp xếp ổn định và có index.

Cần xác định cách xử lý record mới được chèn với ID thấp hơn checkpoint hoặc record bị bỏ qua do filter. Nếu dữ liệu có thể được thêm vào vùng đã quét, cần CDC hoặc reconciliation pass.

### 9.4. Nhiều worker và SKIP LOCKED

Với database hỗ trợ row locking phù hợp, có thể chia công việc cho nhiều worker bằng SKIP LOCKED. Ví dụ minh họa PostgreSQL:

~~~sql
WITH batch AS (
  SELECT id
  FROM orders
  WHERE normalized_status IS NULL
    AND old_status IN ('P', 'S', 'C')
  ORDER BY id
  LIMIT 1000
  FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET normalized_status = CASE o.old_status
  WHEN 'P' THEN 'pending'
  WHEN 'S' THEN 'shipped'
  WHEN 'C' THEN 'cancelled'
END
FROM batch
WHERE o.id = batch.id;
~~~

Đây là ví dụ cho một schema cụ thể, cần kiểm thử cú pháp và execution plan trên engine/version đang dùng.

Với nhiều worker, không được tăng một global checkpoint vượt qua các row đang bị worker khác lock mà chưa xử lý. Một worker có thể quét lại các row còn NULL hoặc dùng work queue/partition assignment có trạng thái rõ. SKIP LOCKED giúp worker không chờ cùng một row, nhưng cần giám sát row còn sót và xử lý poison row.

### 9.5. Idempotency

Một batch idempotent có thể chạy lại mà không làm sai kết quả. Các kỹ thuật:

- Chỉ cập nhật row chưa có giá trị mới.
- Dùng điều kiện version hoặc updated_at.
- Ghi migration marker.
- Lưu checkpoint sau khi transaction commit.
- Dùng deterministic transformation.
- Không phát side effect không kiểm soát trong mỗi lần retry.

Checkpoint phải được commit đồng bộ với batch hoặc có cơ chế reconcile. Nếu checkpoint được lưu trước khi dữ liệu commit, job có thể bỏ sót row khi resume.

### 9.6. Transaction per batch

Mỗi batch nên có ranh giới transaction rõ:

1. Chọn tập row.
2. Cập nhật các row.
3. Kiểm tra số row thay đổi và lỗi.
4. Commit.
5. Ghi checkpoint/evidence.
6. Chờ hoặc điều chỉnh tốc độ trước batch tiếp.

Nếu job chết sau commit nhưng trước khi ghi checkpoint, lần chạy sau có thể đọc lại batch. Idempotency giúp xử lý an toàn. Nếu checkpoint và data nằm ở hai hệ thống khác nhau, cần thiết kế giao thức để tránh lệch trạng thái.

## 10. Điều tiết backfill để bảo vệ workload production

### 10.1. Throttle theo tài nguyên

Backfill nên có giới hạn:

- Rows per second.
- Batch size.
- Concurrent workers.
- Sleep/interval giữa batch.
- Maximum database connections.
- Maximum transaction duration.
- CPU/I/O budget nếu nền tảng hỗ trợ.

Mục tiêu là hoàn thành trong cửa sổ vận hành mà không làm request thật vượt SLO.

### 10.2. Adaptive throttling

Có thể giảm hoặc tạm dừng backfill khi:

- Query p95/p99 vượt threshold.
- Lock wait tăng.
- Replica lag vượt ngưỡng.
- CPU/I/O gần saturation.
- WAL disk gần đầy.
- Connection pool cạn.
- Queue age tăng.
- Business error rate tăng.

Khi metric phục hồi, job có thể tăng tốc từng bước theo policy. Không dùng một metric đơn lẻ; ví dụ CPU thấp nhưng replica lag cao vẫn có thể cần pause.

### 10.3. Giới hạn concurrency

Tăng số worker không đảm bảo tăng throughput tuyến tính. Nhiều worker có thể tranh lock, index page, I/O và connection.

Đo throughput ở các mức concurrency khác nhau. Chọn điểm có throughput tốt nhưng vẫn giữ headroom và SLO cho workload ứng dụng.

### 10.4. Scheduling

Nếu backfill nặng, có thể chạy ngoài giờ peak hoặc theo partition/tenant. Tuy nhiên, không nên giả định ban đêm không có traffic. Hãy dùng metric thực tế và xác định cửa sổ có đủ headroom.

### 10.5. Không để backfill chạy trong startup của application

Không đặt backfill lớn trong startup hook của từng application instance. Rolling Update có thể tạo nhiều instance cùng lúc và khiến mỗi instance chạy cùng job, gây duplicate work và spike database.

Dùng migration job riêng có:

- Một owner/lease hoặc concurrency control.
- Job ID và version.
- Checkpoint.
- Retry/resume.
- Throttle.
- Metrics và alert.
- Quy trình cancel/pause.

## 11. Ví dụ expand-contract cho orders

Giả sử bảng orders có trường old_status với giá trị P, S, C. Phiên bản mới cần normalized_status với giá trị pending, shipped, cancelled.

### 11.1. Expand schema

Thêm cột mới nullable và chưa xóa trường cũ:

~~~sql
ALTER TABLE orders
ADD COLUMN normalized_status text;
~~~

DDL này là ví dụ. Lock và thời gian thực tế phụ thuộc database engine, version, table size và workload. Phải thử trước trên environment đại diện.

### 11.2. Deploy compatibility code

Ứng dụng phiên bản mới:

- Đọc trường mới nếu đã có giá trị hợp lệ.
- Có fallback về trường cũ trong giai đoạn chuyển tiếp.
- Ghi cả old_status và normalized_status trong cùng transaction hoặc cơ chế đảm bảo consistency.
- Gắn metric để biết còn bao nhiêu row chưa được chuyển.
- Không xóa logic đọc cũ cho tới khi backfill và rollout hoàn tất.

Phải bảo đảm tất cả writer, worker và batch job đều tuân theo quy tắc tương thích.

### 11.3. Backfill dữ liệu cũ

Backfill theo batch, chỉ xử lý row chưa có normalized_status và có old_status thuộc mapping đã biết.

Giá trị ngoài mapping phải được đếm và đưa vào quy trình xử lý riêng. Không mặc định gán thành pending vì có thể biến dữ liệu sai thành dữ liệu có vẻ hợp lệ.

### 11.4. Validate

Kiểm tra:

- Tổng số row đủ điều kiện.
- Số row đã backfill.
- Số row còn NULL.
- Số row có old_status không hợp lệ.
- Mapping cũ/mới có đúng không.
- Tỷ lệ dual-write mismatch.
- Các query nghiệp vụ đọc trường mới có kết quả đúng.
- Replica và cache đã đồng bộ.

### 11.5. Switch read và contract

Sau khi dữ liệu đạt gate:

1. Chuyển read path sang normalized_status.
2. Theo dõi business metric và mismatch.
3. Giữ old_status trong rollback window.
4. Dừng writer cũ sau khi mọi instance/worker cũ đã được thay.
5. Chỉ xóa old_status trong một release riêng sau khi xác nhận không còn consumer.

Không xóa cột cũ ngay sau khi backfill xong. Backfill hoàn tất không đồng nghĩa rollback window đã đóng.

## 12. Kiểm tra tính đúng đắn của dữ liệu

### 12.1. Row count

So sánh số row theo bảng, partition, tenant và trạng thái. Count tổng có thể giống nhau nhưng một tenant bị thiếu dữ liệu hoặc một nhóm record bị duplicate.

### 12.2. Aggregate

So sánh:

- Sum amount.
- Min/max timestamp.
- Count theo status.
- Count theo tenant/region.
- Count NULL.
- Count duplicate.
- Count orphan.
- Distribution theo ngày hoặc partition.

Aggregate nên được tính trên cùng snapshot hoặc cùng watermark. Nếu dữ liệu đang thay đổi, so sánh hai thời điểm khác nhau có thể tạo chênh lệch hợp lệ.

### 12.3. Checksum/hash

Checksum theo partition hoặc key range giúp tìm vùng dữ liệu khác biệt. Cần chuẩn hóa encoding, null representation, timestamp và column order trước khi hash.

Không nhất thiết hash toàn bộ bảng ở một lần nếu việc đó gây tải lớn. Có thể chia theo partition, tenant hoặc key range và giới hạn tốc độ.

### 12.4. Reconciliation theo business rule

Kiểm tra semantics, không chỉ cấu trúc:

- Order có trạng thái hợp lệ theo lifecycle không?
- Tổng tiền có giữ nguyên không?
- Payment reference còn liên kết đúng không?
- Event sequence có bị thiếu hoặc đảo thứ tự không?
- Tenant ownership có giữ đúng không?
- Một operation có bị áp dụng hai lần không?

### 12.5. Exception/quarantine

Các row không thể chuyển đổi nên có trạng thái rõ:

- Row ID/reference.
- Lý do không hợp lệ.
- Transformation version.
- Thời điểm phát hiện.
- Hướng xử lý.
- Owner hoặc ticket.

Không ghi PII vào log lỗi nếu không cần. Quarantine không nên âm thầm bỏ qua; nó phải có threshold và gate.

## 13. Đo hiệu năng và ảnh hưởng tới service

### 13.1. Backfill throughput

Theo dõi:

- Rows processed per second.
- Rows remaining.
- Batch duration.
- Batch success/failure.
- Retry count.
- Estimated time remaining.
- Progress theo partition/tenant.
- Tỷ lệ row bị quarantine.

Ước lượng remaining time nên cập nhật theo throughput thực tế, không dùng tốc độ của batch đầu nếu dữ liệu phía sau có phân phối khác.

### 13.2. Database health

Theo dõi:

- CPU, memory và disk I/O.
- Storage free space.
- IOPS và throughput.
- Active connections.
- Lock wait và deadlock.
- Transaction age.
- WAL/redo log generation.
- Replication lag.
- Vacuum/compaction progress.
- Buffer/cache hit ratio.

### 13.3. Application health

Trong lúc backfill, đo:

- Request rate.
- Error rate.
- p95/p99 latency.
- Timeout.
- Connection pool saturation.
- Queue lag.
- Business success rate.
- SLO burn rate.

Nếu database vẫn khỏe nhưng API p99 vượt SLO do connection pool bị chiếm, backfill vẫn đang gây tác động không chấp nhận được.

### 13.4. Replica và CDC lag

Backfill tạo write volume lớn có thể làm replica hoặc CDC consumer chậm lại. Cần kiểm tra:

- Replication lag theo thời gian.
- WAL/binlog retention.
- Replica disk usage.
- CDC offset/lag.
- Search index lag.
- Downstream consumer lag.

Nếu replica lag tăng, đọc từ replica có thể trả dữ liệu cũ. Có thể cần giảm backfill rate hoặc tạm dừng để replica bắt kịp.

### 13.5. Storage và log growth

Update hàng loạt có thể tăng WAL, undo/redo log, dead tuples và temporary storage. Cần có headroom trước khi bắt đầu và cảnh báo theo ngưỡng. Không chờ disk gần đầy mới dừng job.

## 14. Diễn tập lỗi và khả năng resume

### 14.1. Failure injection

Thử các trường hợp:

- Kill backfill worker giữa batch.
- Restart worker sau khi commit nhưng trước checkpoint.
- Timeout database connection.
- Deadlock hoặc lock timeout.
- Network partition.
- Replica lag vượt threshold.
- Disk gần đầy.
- Một batch có row dữ liệu lỗi.
- Hai worker cùng chạy.
- Application tiếp tục update cùng row.
- Deployment rollback giữa lúc backfill.

Mục tiêu là chứng minh job có thể pause/resume mà không mất row hoặc ghi sai dữ liệu.

### 14.2. Pause và resume

Một job tốt cần:

- Có trạng thái RUNNING/PAUSED/FAILED/COMPLETED.
- Lưu progress theo partition/key range.
- Có thể dừng an toàn sau batch hiện tại.
- Không giữ transaction mở khi pause.
- Resume từ checkpoint hợp lệ.
- Re-scan phần chưa hoàn thành.
- Ghi lại version của transformation logic.
- Phát metric và alert khi dừng lâu.

### 14.3. Retry và poison row

Nếu một row lỗi khiến batch liên tục thất bại:

- Tách row lỗi khỏi batch.
- Ghi exception có kiểm soát.
- Tiếp tục phần dữ liệu hợp lệ nếu policy cho phép.
- Đặt threshold tối đa cho exception.
- Không bỏ qua lỗi nếu nó có thể ảnh hưởng business correctness.

### 14.4. Job concurrency và lease

Nếu nhiều worker hoặc nhiều pipeline có thể khởi động migration:

- Dùng lock/lease hoặc orchestration singleton.
- Có lease expiration và owner identity.
- Tránh hai release chạy hai transformation version trên cùng tập row.
- Kiểm tra migration version trước khi chạy.
- Lưu audit cho acquire/release lock.

Không dựa vào tên Kubernetes Job để bảo đảm chỉ có một job nếu nhiều pipeline có thể tạo tên khác nhau.

## 15. Rollback, forward-fix và giới hạn của down migration

### 15.1. Rollback code không hoàn tác backfill

Khi backfill đã ghi dữ liệu mới, rollback ứng dụng về version cũ không đưa dữ liệu về trạng thái cũ. Code cũ có thể đọc schema mới nếu thiết kế backward compatible; nếu không, rollback có thể làm service lỗi.

### 15.2. Down migration có thể phá dữ liệu

Xóa cột mới hoặc đổi dữ liệu về format cũ có thể mất thông tin. Ví dụ, nhiều trạng thái cũ được hợp nhất thành một trạng thái mới thì không thể khôi phục chính xác giá trị ban đầu nếu không lưu mapping hoặc lịch sử.

Không chạy down migration tự động chỉ vì rollout ứng dụng thất bại.

### 15.3. Forward-fix thường an toàn hơn

Nếu migration đã chạy một phần hoặc toàn bộ và dữ liệu mới hợp lệ:

- Giữ schema mở rộng.
- Dừng hoặc giới hạn backfill nếu cần.
- Sửa transformation hoặc code reader/writer.
- Chạy migration/backfill sửa lỗi có kiểm soát.
- Reconcile dữ liệu.
- Promote bản sửa.
- Chỉ contract schema sau khi ổn định.

### 15.4. Backup và point-in-time recovery

Với thay đổi rủi ro cao, cần xác minh:

- Backup gần nhất.
- Point-in-time recovery window.
- Restore time thực tế.
- Backup có bao gồm schema/data cần thiết.
- Có thể restore vào môi trường riêng để xác minh.
- Ai có quyền thực hiện restore.
- RPO/RTO sau restore.

Backup tồn tại không đồng nghĩa phục hồi đã được chứng minh. Cần diễn tập restore ở quy mô đại diện.

### 15.5. Rollback window

Giữ schema cũ, code compatibility và dữ liệu cần thiết trong một cửa sổ được định nghĩa. Cửa sổ phải bao phủ:

- Traffic cycle.
- Background job.
- Queue/event delay.
- Business settlement.
- Data reconciliation.
- Canary/stability observation.
- Recovery objective.

Chỉ contract schema khi rollback window đã đóng có chủ đích.

## 16. Tích hợp với Recreate, Rolling Update, Blue-Green và Canary

### 16.1. Recreate

Recreate dừng phiên bản cũ trước khi phiên bản mới phục vụ. Migration có thể chạy trong maintenance window, nhưng cần:

- Backup và xác minh restore.
- Tính thời gian DDL/backfill.
- Đảm bảo app mới tương thích schema mới.
- Có phương án giữ service dừng nếu migration fail.
- Xác định liệu dữ liệu có thể quay về code cũ hay cần forward-fix.

Nếu backfill kéo dài, downtime có thể vượt kế hoạch. Nên cân nhắc chạy expand/backfill trước khi cutover nếu schema cho phép.

### 16.2. Rolling Update

Old và new application version cùng chạy trong một khoảng thời gian. Vì vậy migration phải backward/forward compatible:

- Schema expand trước.
- Code cũ không bị lỗi khi có cột mới.
- Code mới hỗ trợ dữ liệu chưa backfill.
- Dual-write hoặc CDC đồng bộ thay đổi.
- Backfill không ghi đè write mới.
- Contract chỉ sau khi không còn instance cũ.

### 16.3. Blue-Green

Hai pool app cùng dùng database chung thường gặp rủi ro khi Green ghi dữ liệu mới mà Blue không đọc được. Cần kiểm tra compatibility trước khi cutover.

Giữ Blue trong rollback window không đủ nếu Green đã ghi schema mà Blue không tương thích. Rollback route chỉ an toàn khi code Blue đọc được trạng thái database hiện tại.

### 16.4. Canary

Canary giới hạn traffic tới code candidate nhưng backfill thường tác động trên toàn bảng. Một canary 5% traffic không có nghĩa chỉ 5% dữ liệu bị migration.

Cần tách:

- Traffic exposure của candidate.
- Scope dữ liệu backfill.
- Tốc độ write amplification.
- Mức ảnh hưởng toàn database.
- Khả năng tương thích của stable với dữ liệu đã chuyển.

Có thể giới hạn backfill theo tenant hoặc partition để giảm blast radius, nhưng phải bảo đảm cách chia không tạo bias hoặc bỏ sót dữ liệu.

## 17. Quy trình rehearsal trước production

Một rehearsal hoàn chỉnh nên thực hiện theo các bước:

1. Chốt migration design và compatibility matrix.
2. Tạo dataset có size/distribution đại diện.
3. Restore hoặc dựng database với index/partition tương đương.
4. Chạy workload nền giống production.
5. Ghi baseline latency, throughput, resource và replication lag.
6. Chạy DDL riêng và đo lock.
7. Chạy backfill ở batch/concurrency thấp.
8. Tăng dần tốc độ và đo tác động.
9. Kiểm tra correctness và reconciliation.
10. Pause/resume job.
11. Inject failure giữa batch.
12. Kiểm tra retry/idempotency.
13. Chạy rollback hoặc forward-fix rehearsal.
14. Đo restore/scale/catch-up time.
15. Ghi thời gian tổng, peak resource và giới hạn an toàn.
16. Cập nhật runbook, threshold và go/no-go criteria.

### 17.1. Baseline trước migration

Ghi:

- Query p50/p95/p99.
- Request error/timeout.
- CPU/memory.
- Storage free.
- IOPS/throughput.
- Connection count.
- Lock wait.
- Replication lag.
- Queue age.
- Business success rate.

### 17.2. So sánh trong và sau migration

Đối chiếu cùng metric ở ba thời điểm:

- Trước migration.
- Trong DDL/backfill.
- Sau khi backfill và validation hoàn tất.

Đừng chỉ báo migration complete. Cần cho thấy workload production-like vẫn đạt SLO và dữ liệu mới đúng.

## 18. Go/no-go gate cho migration và backfill

### 18.1. Gate trước khi chạy

- Dataset có kích thước và phân phối đại diện.
- Backup/restore đã được diễn tập.
- Schema compatibility được xác nhận.
- DDL lock/time được đo.
- Batch size/concurrency được đo.
- Checkpoint/resume đã thử.
- Idempotency và dual-write/CDC đã xác minh.
- Disk/WAL/replica headroom đủ.
- Monitoring và owner sẵn sàng.
- Rollback/forward-fix plan rõ.

### 18.2. Gate trong khi chạy

Pause hoặc throttle khi:

- Query p95/p99 vượt ngưỡng.
- Lock wait/deadlock tăng.
- Replica lag vượt threshold.
- Disk/WAL headroom xuống thấp.
- Application error hoặc timeout tăng.
- Queue age tăng.
- Batch duration tăng bất thường.
- Exception rate vượt ngưỡng.

Abort nếu có corruption, mapping sai nghiêm trọng, duplicate side effect hoặc không thể đảm bảo tính đúng đắn.

### 18.3. Gate sau khi chạy

- Backfill scope hoàn tất hoặc exception được xử lý theo policy.
- Row count và aggregate khớp.
- Mapping và constraint đạt.
- Replica/CDC/search index đã bắt kịp.
- Business query chạy đúng.
- Error/latency trở về baseline.
- Không còn job chạy trùng hoặc checkpoint không rõ.
- Compatibility và rollback window được xác nhận.

## 19. Bài thực hành: thử migration/backfill cho orders

### Mục tiêu

Thêm trường normalized_status vào bảng orders, backfill dữ liệu lịch sử theo batch và chứng minh job có thể chạy an toàn trên dataset có quy mô đại diện, trong khi ứng dụng vẫn đọc/ghi dữ liệu.

### Chuẩn bị

- Database thử nghiệm cùng engine/version với production.
- Dataset synthetic hoặc masked có volume và distribution đại diện.
- Bảng orders có old_status, tenant_id, created_at và index tương ứng.
- Application V1 và compatibility version V2.
- Migration/backfill job riêng.
- Workload generator mô phỏng request thật.
- Dashboard database/application/replication.
- Backup/restore fixture.
- Dataset metadata và expected aggregate.

### Kịch bản A — Dữ liệu nhỏ và dữ liệu đại diện

1. Tạo dataset nhỏ để kiểm tra transformation logic.
2. Tạo dataset đại diện có skew theo tenant, row size, null và legacy status.
3. Chạy cùng migration trên hai dataset.
4. Ghi throughput, batch duration, lock và resource.
5. So sánh tốc độ theo quy mô.
6. Giải thích vì sao không ngoại suy tuyến tính từ dataset nhỏ.

### Kịch bản B — Backfill khi có write đồng thời

1. Thêm cột mới nullable.
2. Deploy compatibility code có dual-write.
3. Bắt đầu workload insert/update.
4. Chạy backfill theo batch.
5. Mô phỏng update một order khi backfill đang chạy.
6. Xác minh backfill không ghi đè giá trị mới.
7. Reconcile số row chưa được chuyển.
8. Kiểm tra mismatch giữa old_status và normalized_status.

### Kịch bản C — Throttle và replica lag

1. Chạy workload nền.
2. Tăng backfill concurrency từng bước.
3. Theo dõi query p95/p99, CPU, I/O và replica lag.
4. Khi vượt threshold, giảm batch hoặc pause.
5. Chờ hệ thống phục hồi.
6. Resume và xác minh checkpoint.
7. Ghi effective throughput và giới hạn an toàn.

### Kịch bản D — Failure và resume

1. Dừng worker giữa batch.
2. Restart worker sau khi batch commit.
3. Chạy lại batch để kiểm tra idempotency.
4. Tạo một row có status không nằm trong mapping.
5. Xác minh row được quarantine/exception và không làm job lặp vô hạn.
6. Kiểm tra checkpoint không bỏ sót row.
7. Chạy validation cuối.

### Kịch bản E — Rollback và forward-fix

1. Cho V2 đọc normalized_status.
2. Mô phỏng regression ở V2 sau khi một phần dữ liệu đã backfill.
3. Kiểm tra V1 có đọc được database hiện tại không.
4. Nếu tương thích, route về V1 và giữ schema mở rộng.
5. Nếu không tương thích, không rollback route mù quáng; lập forward-fix hoặc adapter.
6. Chỉ contract schema sau khi rollback window đóng.

### Bảng ghi kết quả

| Lần chạy | Dataset size | Batch size | Workers | Rows/sec | Query p95/p99 | Replica lag | Exception | Kết quả |
|---|---:|---:|---:|---:|---|---|---:|---|
| Logic test |  |  |  |  |  |  |  |  |
| Representative |  |  |  |  |  |  |  |  |
| Concurrent writes |  |  |  |  |  |  |  |  |
| Throttled |  |  |  |  |  |  |  |  |
| Resume |  |  |  |  |  |  |  |  |

### Câu hỏi phân tích

- Vì sao cùng số dòng nhưng phân phối dữ liệu khác có thể làm migration chậm hơn?
- Dữ liệu nào cần giữ nguyên đặc tính khi masking?
- Tại sao một transaction backfill lớn có thể làm replica lag tăng?
- Khi nào dùng keyset pagination và khi nào dùng SKIP LOCKED?
- Làm thế nào tránh backfill ghi đè dual-write?
- Checkpoint phải commit ở thời điểm nào?
- Làm thế nào xác định batch size tối ưu?
- Vì sao count bằng nhau chưa chứng minh data correctness?
- Khi nào cần CDC hoặc reconciliation pass?
- Nếu một row lỗi lặp lại, xử lý poison row thế nào?
- Vì sao Canary 5% traffic không có nghĩa chỉ 5% database bị tác động?
- Khi nào rollback code an toàn và khi nào cần forward-fix?
- Điều kiện nào cho phép contract schema cũ?

### Tiêu chí hoàn thành

- Dataset có metadata và phân phối đại diện.
- Môi trường thử nghiệm có cấu hình database phù hợp.
- Có baseline và workload đồng thời.
- DDL lock và backfill throughput được đo.
- Backfill chia batch và có checkpoint.
- Retry không gây duplicate hoặc ghi đè write mới.
- Có throttle theo SLO và replica lag.
- Data validation gồm count, aggregate và business rule.
- Pause/resume/failure injection chạy đạt.
- Có rollback/forward-fix decision và compatibility evidence.
- Có go/no-go report kèm số liệu.

## 20. Checklist trước khi chạy migration/backfill production

- [ ] Xác định rõ schema migration, data migration và backfill.
- [ ] Dataset thử nghiệm phản ánh volume dự kiến.
- [ ] Phân phối tenant, status, null, duplicate và row size đại diện.
- [ ] Index, partition, constraint và replication topology tương đương.
- [ ] Dữ liệu được synthetic hoặc masking theo policy.
- [ ] Referential integrity được giữ sau masking.
- [ ] Có metadata và seed để tái lập dataset.
- [ ] Môi trường test có CPU, memory, storage và I/O đủ tương đồng.
- [ ] Có workload đồng thời giống production.
- [ ] Baseline latency, resource và replica lag đã được ghi.
- [ ] DDL lock/time đã được rehearsal.
- [ ] Expand-contract và mixed-version compatibility được xác minh.
- [ ] Dual-write/CDC xử lý thay đổi đồng thời.
- [ ] Backfill dùng batch, transaction ngắn và checkpoint.
- [ ] Retry idempotent và không ghi đè update mới.
- [ ] Batch size/concurrency có throttle và owner.
- [ ] Có pause/resume và failure injection.
- [ ] Có xử lý poison row và exception threshold.
- [ ] Có count, aggregate, checksum và business reconciliation.
- [ ] Có WAL/disk/replica headroom.
- [ ] Có backup và restore rehearsal.
- [ ] Có rollback/forward-fix plan.
- [ ] Không chạy backfill lớn trong startup của từng application instance.
- [ ] Có monitoring, alert và go/no-go criteria.
- [ ] Contract schema chỉ sau khi rollback window đóng.

## 21. Tự đánh giá

Người học hoàn thành bài khi có thể chứng minh migration và backfill hoạt động trên dataset có kích thước, phân phối và workload đại diện. Báo cáo cần nêu thời gian chạy, batch size, throughput, lock, I/O, replica lag, tác động tới API, số row ngoại lệ và kết quả validation.

**Sai lầm cần tránh:** dùng vài nghìn dòng để dự đoán hàng trăm triệu dòng; tạo dữ liệu tổng hợp phân phối đều trong khi production lệch mạnh; chạy một transaction toàn bảng; tăng worker mà không đo lock/I/O; lưu checkpoint trước khi commit dữ liệu; để backfill ghi đè dual-write; coi count bằng nhau là đủ; chạy migration trong startup của mọi Pod; và rollback code mà không kiểm tra dữ liệu đã chuyển.

Kết quả cuối cùng là một kế hoạch migration/backfill có thể rehearsal và vận hành: dữ liệu thử nghiệm đại diện, môi trường tương đương, batch có kiểm soát, checkpoint idempotent, validation nhiều lớp, giới hạn tác động tới workload và quyết định rollback/forward-fix dựa trên compatibility cùng bằng chứng thực tế.

