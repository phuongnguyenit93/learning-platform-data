# Phân biệt triển khai ứng dụng với migration schema và chuyển đổi dữ liệu

> **Chương:** Di chuyển cơ sở dữ liệu  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một release ứng dụng thường gồm nhiều thay đổi có vòng đời khác nhau: thay binary/container image, thay cấu trúc database và chuyển đổi dữ liệu đang tồn tại. Ba thay đổi này có liên quan nhưng không nên được xem là một thao tác duy nhất.

**Triển khai ứng dụng** đưa phiên bản code mới lên các Pod/instance và chuyển traffic sang phiên bản đó. **Schema migration** thay đổi cấu trúc database như bảng, cột, index, constraint hoặc kiểu dữ liệu. **Data migration** chuyển đổi các bản ghi hiện có sang cách biểu diễn hoặc quy tắc mới. Một release an toàn phải sắp xếp chúng sao cho phiên bản ứng dụng cũ và mới có thể cùng hoạt động trong thời gian Rolling Update, Canary hoặc Blue-Green.

Nếu deploy code mới trước khi schema sẵn sàng, ứng dụng có thể lỗi khi truy vấn cột chưa tồn tại. Nếu xóa cột trước khi mọi instance cũ ngừng sử dụng, Rolling Update có thể làm một phần request thất bại. Nếu backfill dữ liệu lớn chạy cùng lúc với traffic cao mà không giới hạn tải, migration có thể làm database quá tải dù deployment ứng dụng hoàn toàn khỏe.

Sau bài học, người học có thể:

- Phân biệt release ứng dụng, schema migration và data migration.
- Thiết kế thứ tự triển khai tương thích với nhiều phiên bản ứng dụng cùng chạy.
- Áp dụng mô hình Expand–Migrate–Contract để thay đổi schema ít downtime.
- Chạy backfill theo batch, có checkpoint, retry và khả năng tiếp tục sau sự cố.
- Quản lý lock, index, constraint, transaction và tải database trong migration.
- Chọn thời điểm migration phù hợp với Rolling Update, Blue-Green và Canary.
- Định nghĩa rollback ứng dụng, rollback schema và roll-forward dữ liệu.
- Kiểm chứng dữ liệu trước khi kết thúc rollback window và xóa cấu trúc cũ.

## 1. Ba loại thay đổi trong một release

### 1.1. Triển khai ứng dụng (application deployment)

Application deployment thay đổi code hoặc artifact được chạy, ví dụ container image từ `orders-api:v1` sang `orders-api:v2`. Pipeline có thể tạo Pod mới, chờ readiness, thay endpoint và giảm dần Pod cũ.

Đặc điểm:

- Artifact có version hoặc digest để xác định chính xác.
- Có thể dùng Rolling Update, Recreate, Blue-Green hoặc Canary.
- Có thể rollback binary nếu phiên bản trước vẫn tương thích với schema, config và dữ liệu hiện tại.
- Thay đổi code không tự động chuyển đổi mọi bản ghi đã lưu trong database.

### 1.2. Schema migration

Schema migration thay đổi cấu trúc hoặc quy tắc database. Ví dụ:

- Thêm hoặc xóa cột, bảng, view, sequence.
- Tạo index, constraint, foreign key hoặc partition.
- Thay kiểu dữ liệu, chuẩn hóa tên cột hoặc thay quan hệ.
- Thêm enum value, thay stored procedure hoặc trigger.

Schema migration có thể tác động đến lock, metadata, query plan, replication và mọi phiên bản ứng dụng dùng chung database. Một câu lệnh DDL ngắn vẫn có thể chờ lock hoặc chặn truy vấn nếu database cần khóa mạnh.

### 1.3. Data migration

Data migration thay đổi nội dung bản ghi hiện có theo schema hoặc quy tắc mới. Ví dụ:

- Copy dữ liệu từ `full_name` sang `display_name`.
- Chuyển tiền tệ từ số thực sang số nguyên theo đơn vị nhỏ nhất.
- Chuẩn hóa timezone, trạng thái hoặc mã phân loại.
- Tách một cột JSON thành nhiều cột có cấu trúc.
- Re-encrypt dữ liệu hoặc thay format của object trong storage.

Data migration thường dài hơn DDL vì phải đọc/ghi nhiều bản ghi, có thể cần xử lý dữ liệu lỗi, cập nhật cache/index/search và đối soát kết quả. Nó phải được thiết kế để có thể tiếp tục sau khi process bị restart.

### 1.4. So sánh trách nhiệm

| Hạng mục | Application deployment | Schema migration | Data migration |
|---|---|---|---|
| Thay đổi chính | Binary, image, config, code | Cấu trúc và constraint | Giá trị của bản ghi hiện có |
| Đơn vị thực thi | Pod, instance, service | Database/schema/object | Batch bản ghi hoặc partition |
| Tốc độ | Thường nhanh theo rollout | Có thể nhanh hoặc chờ lock lâu | Có thể kéo dài nhiều giờ/ngày |
| Rủi ro chính | Regression, startup/readiness, routing | Lock, downtime, tương thích phiên bản | Sai dữ liệu, mất cập nhật, quá tải |
| Rollback | Deploy lại artifact cũ nếu tương thích | Có thể cần DDL ngược, không phải lúc nào cũng an toàn | Thường cần migration bù hoặc roll-forward |
| Kiểm chứng | Health, SLO, smoke test | Schema/version, lock, query compatibility | Count, checksum, invariant và nghiệp vụ |

Một release có thể cần cả ba loại thay đổi, nhưng nên tách bước, log, owner và tiêu chí hoàn tất. Điều này giúp biết chính xác phần nào đã commit khi cần dừng hoặc rollback.

## 2. Vì sao không nên gộp migration vào lúc ứng dụng khởi động?

Một anti-pattern phổ biến là mọi Pod chạy lệnh migration khi process khởi động. Cách này có thể gây:

- Nhiều Pod cùng chạy một migration khi autoscaling hoặc Rolling Update tạo replica mới.
- Pod mới chưa Ready nhưng đã giữ lock database hoặc chạy backfill dài.
- Startup timeout và liveness probe liên tục restart trong khi migration vẫn tiếp tục.
- Một region/cluster deploy trước làm schema thay đổi trong khi region khác vẫn chạy code cũ.
- Rollback Pod không hoàn tác migration đã commit.
- Quyền DDL phải cấp cho mọi runtime application thay vì chỉ migration job.

Thông thường, nên chạy migration bằng một job/step riêng có quyền phù hợp, lock chống chạy đồng thời, log riêng và trạng thái có thể quan sát. Ứng dụng chỉ bắt đầu sử dụng schema mới khi migration đã đạt điều kiện cần thiết.

Có thể có migration rất nhỏ, an toàn và được framework quản lý trong startup ở hệ thống đơn giản; tuy nhiên, với production nhiều replica, nhiều region hoặc yêu cầu downtime thấp, migration riêng thường dễ kiểm soát hơn.

## 3. Tương thích schema giữa phiên bản ứng dụng cũ và mới

Trong Rolling Update, old Pod và new Pod có thể cùng nhận traffic trong một khoảng thời gian. Canary và Blue-Green cũng có thể chạy hai phiên bản đồng thời. Do đó, schema phải hỗ trợ mọi phiên bản ứng dụng có thể truy cập database trong giai đoạn chuyển đổi.

### 3.1. Ma trận tương thích

Ví dụ thay đổi từ cột `full_name` sang `display_name`:

| Phiên bản ứng dụng | Schema cũ chỉ có `full_name` | Schema mở rộng có cả hai cột | Schema mới chỉ có `display_name` |
|---|---|---|---|
| App v1 đọc/ghi `full_name` | Đạt | Đạt | Không tương thích |
| App v2 đọc/ghi `display_name` | Không tương thích | Đạt nếu đã backfill/dual-write đúng | Đạt |
| App v2 dual-write cả hai | Không tương thích | Đạt | Không tương thích nếu còn ghi `full_name` |

Mục tiêu là tạo khoảng tương thích nơi cả v1 và v2 cùng hoạt động. Chỉ loại bỏ cột cũ sau khi không còn instance, job, report hoặc consumer nào dùng nó và rollback window đã kết thúc.

### 3.2. Backward và forward compatibility

- **Backward compatibility:** code mới có thể hoạt động với schema hoặc dữ liệu cũ trong phạm vi đã định.
- **Forward compatibility:** code cũ có thể tiếp tục hoạt động khi schema đã được mở rộng theo cách tương thích.

Không phải mọi migration đều đạt cả hai chiều. Ví dụ thêm cột nullable thường dễ tương thích hơn xóa cột hoặc đổi kiểu dữ liệu. Cần xác định phiên bản nào đọc/ghi được cấu trúc nào và kiểm tra bằng contract/integration test.

### 3.3. Các thay đổi thường tương thích và rủi ro cao

| Thay đổi | Mức độ tương thích thường gặp | Điều kiện |
|---|---|---|
| Thêm cột nullable | Thường dễ tương thích | App cũ không yêu cầu cột mới; không thêm default/constraint gây lock ngoài dự kiến |
| Thêm bảng mới | Thường dễ tương thích | Không đổi semantics của bảng hiện tại; quyền và migration được kiểm tra |
| Thêm index | Có thể tương thích | Chọn cách tạo index phù hợp để tránh chặn ghi; theo dõi I/O và replication |
| Thêm NOT NULL constraint | Có thể gây rủi ro | Dữ liệu cũ phải được backfill; cách validate/lock tùy database |
| Đổi tên hoặc xóa cột | Phá vỡ code cũ | Chỉ thực hiện sau khi tất cả reader/writer cũ đã ngừng |
| Đổi kiểu dữ liệu | Có thể phá vỡ query và writer | Cần đánh giá conversion, precision, index và tương thích driver |
| Thay semantics của enum/status | Rủi ro cao | Consumer cũ có thể không hiểu giá trị mới |
| Chia bảng hoặc thay khóa | Rủi ro cao | Cần migration nhiều giai đoạn và đối soát quan hệ |

## 4. Mô hình Expand–Migrate–Contract

Expand–Migrate–Contract chia một thay đổi phá vỡ tương thích thành các giai đoạn nhỏ. Đây là mẫu hữu ích khi cần deploy không downtime hoặc có nhiều phiên bản ứng dụng chạy song song.

```mermaid
flowchart TD
    A[Schema cũ + App v1] --> B[EXPAND: thêm cấu trúc mới, giữ cấu trúc cũ]
    B --> C[Deploy App tương thích v1/v2]
    C --> D[MIGRATE: backfill và đồng bộ dữ liệu]
    D --> E[Verify: đối soát dữ liệu và metric]
    E --> F[Deploy App chỉ dùng cấu trúc mới]
    F --> G[CONTRACT: ngừng ghi/đọc cũ, hết rollback window]
    G --> H[Xóa cấu trúc cũ]
```

### 4.1. Giai đoạn Expand

Mở rộng schema theo cách code hiện tại vẫn hoạt động:

- Thêm cột mới nullable hoặc có default an toàn.
- Tạo bảng mới hoặc index cần thiết.
- Thêm constraint ở chế độ chưa validate nếu database hỗ trợ.
- Giữ nguyên cột, bảng và API cũ.
- Kiểm tra quyền, replication và tác động lock.

Sau Expand, App v1 vẫn phải hoạt động. Không xóa hoặc đổi tên cấu trúc cũ trong bước này.

### 4.2. Triển khai code cầu nối

Deploy một phiên bản trung gian có thể đọc dữ liệu cũ và mới theo policy, đồng thời ghi theo cách bảo đảm hai cấu trúc nhất quán.

Các lựa chọn:

- Đọc cột cũ, ghi cả cột cũ và cột mới (dual-write) trong một transaction khi cùng database.
- Đọc cột mới nếu đã có giá trị, fallback sang cột cũ trong giai đoạn backfill.
- Ghi qua một service/repository duy nhất để tránh các đường ghi không được đồng bộ.
- Phát event/outbox để cập nhật hệ thống phụ thuộc nếu dữ liệu nằm ở nhiều store.

Dual-write cần idempotency và xử lý lỗi một phần. Nếu hai cột được cập nhật ở hai transaction khác nhau, có thể xuất hiện trạng thái lệch. Không dùng dual-write tùy tiện qua hai database độc lập mà không có outbox, retry và reconciliation.

Trong Rolling Update, lưu ý App v1 có thể vẫn ghi riêng `full_name` trong lúc App bridge v2 đã bắt đầu dual-write. Nếu backfill một bản ghi xong rồi App v1 cập nhật `full_name`, `display_name` có thể trở nên cũ. Trước khi chuyển read path, hãy chờ mọi writer v1 ngừng hoạt động, hoặc dùng trigger/CDC để bắt thay đổi từ writer cũ, rồi chạy reconciliation cuối. Chỉ có dual-write trong v2 không tự đồng bộ các write phát sinh từ v1.

### 4.3. Giai đoạn Migrate

Backfill dữ liệu cũ sang cấu trúc mới theo batch. Job cần checkpoint, giới hạn tốc độ, retry và metric. Trong thời gian backfill, code cầu nối phải xử lý bản ghi mới được tạo hoặc sửa.

### 4.4. Verify trước khi Contract

Xác minh:

- Số bản ghi đủ điều kiện đã được chuyển.
- Không có giá trị null hoặc sai format ngoài dự kiến.
- Các invariant nghiệp vụ vẫn đúng.
- Tổng số, checksum hoặc aggregate khớp trong phạm vi có thể so sánh.
- Không còn request/job/consumer ghi vào cấu trúc cũ.
- Read path mới đạt latency và error budget.
- Rollback về code cũ vẫn còn khả thi nếu đang trong rollback window.

### 4.5. Giai đoạn Contract

Chỉ khi đã có bằng chứng và hết điều kiện rollback cần giữ mới:

1. Deploy code ngừng đọc/ghi cấu trúc cũ.
2. Theo dõi thêm để xác nhận không còn dependency cũ.
3. Xóa cột/bảng/index cũ theo migration riêng.
4. Cập nhật schema contract, tài liệu và compatibility matrix.

Contract thường là bước khó đảo ngược nhất. Không gộp Contract vào cùng release đầu tiên nếu hệ thống cần rollback nhanh.

## 5. Ví dụ thực tế: đổi tên cột không downtime

Giả sử bảng `customers` có cột `full_name`; phiên bản mới muốn dùng `display_name`.

### 5.1. Expand schema

```sql
ALTER TABLE customers
ADD COLUMN display_name TEXT;
```

Ví dụ này minh họa thêm cột. Cú pháp và mức độ lock phụ thuộc database/phiên bản; cần thử trên bản sao dữ liệu tương đương và xem tài liệu của hệ quản trị trước production.

### 5.2. Deploy code cầu nối

Code trung gian có thể:

- Khi đọc: ưu tiên `display_name` nếu đã có; nếu chưa, dùng `full_name`.
- Khi ghi: cập nhật cả hai cột trong cùng transaction database.
- Khi log: đếm số lần fallback sang cột cũ để biết backfill còn thiếu.

Pseudocode:

```text
read_name(customer):
    return customer.display_name ?? customer.full_name

write_name(customer_id, value):
    begin transaction
      update customers
         set full_name = value,
             display_name = value
       where id = customer_id
    commit
```

Nếu một trong hai cột có rule chuẩn hóa khác nhau, cần xác định nguồn sự thật và cách xử lý conflict. Không để hai field có thể được sửa độc lập từ nhiều đường ghi.

### 5.3. Backfill theo batch

Ví dụ SQL khái niệm cho batch theo khóa chính:

```sql
UPDATE customers
   SET display_name = full_name
 WHERE id > :last_id
   AND id <= :batch_end_id
   AND display_name IS NULL;
```

Worker đọc dải ID kế tiếp trong một phạm vi đã xác định, cập nhật một batch nhỏ, commit, rồi lưu `last_id` đã hoàn tất. Có thể chụp một high-water mark (ID lớn nhất tại thời điểm bắt đầu) để giới hạn lượt quét đầu; sau đó phải có cơ chế bắt bản ghi mới và cập nhật phát sinh trong lúc chạy. Điều kiện `display_name IS NULL` giúp retry không ghi đè giá trị mới đã được ứng dụng cập nhật. Với dữ liệu có thể thay đổi đồng thời, phải xác định quy tắc conflict và thời điểm chốt nguồn sự thật.

Không dùng một transaction khổng lồ cho toàn bảng nếu bảng lớn. Batch nhỏ giúp giảm thời gian giữ lock, WAL/transaction log, replication lag và khả năng rollback tốn kém. Kích thước batch cần điều chỉnh từ số liệu thực tế.

### 5.4. Verify và chuyển read path

Sau backfill:

```sql
SELECT COUNT(*) AS missing_display_name
FROM customers
WHERE display_name IS NULL;

SELECT COUNT(*) AS mismatched_names
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
```

Các truy vấn trên dùng cú pháp PostgreSQL (`IS DISTINCT FROM`) và chỉ phù hợp nếu quy tắc nghiệp vụ yêu cầu hai cột bằng nhau ở thời điểm kiểm tra, không có ngoại lệ. Nếu hai field có semantics khác nhau, so sánh bằng invariant đúng thay vì so sánh bằng tuyệt đối; điều chỉnh cú pháp theo database engine đang dùng.

Sau khi dữ liệu đạt, deploy code đọc `display_name`. Giữ dual-write hoặc giữ khả năng fallback trong rollback window. Chỉ xóa `full_name` sau khi xác nhận không còn App v1, report, ETL, worker hoặc integration nào đọc/ghi nó.

## 6. Thiết kế data migration an toàn

### 6.1. Backfill phải có checkpoint

Một job backfill nên lưu:

- Migration ID và version của logic chuyển đổi.
- Range/partition đang xử lý.
- Checkpoint cuối cùng đã commit.
- Số bản ghi đọc, cập nhật, bỏ qua và lỗi.
- Thời gian bắt đầu/kết thúc mỗi batch.
- Tốc độ xử lý và thời gian nghỉ giữa các batch.
- Trạng thái `pending`, `running`, `paused`, `completed`, `failed`.

Checkpoint chỉ được cập nhật sau khi batch đã commit thành công. Nếu lưu checkpoint trước commit, process crash có thể làm bỏ sót dữ liệu. Nếu commit trước rồi crash trước khi lưu checkpoint, batch có thể chạy lại; do đó thao tác chuyển đổi phải idempotent.

### 6.2. Chọn thứ tự và kích thước batch

Ưu tiên keyset pagination theo primary key hoặc partition key ổn định. `OFFSET` lớn thường tốn chi phí và có thể bỏ qua/đọc trùng khi tập dữ liệu thay đổi trong lúc chạy. Với ID được cấp trước khi transaction commit, một transaction cũ có thể commit muộn với ID nhỏ hơn checkpoint; vì vậy không coi high-water mark/checkpoint đơn lẻ là bằng chứng mọi row đã được xử lý. Dùng snapshot/CDC hoặc một lượt reconciliation cuối để bắt các commit muộn và thay đổi đồng thời.

Kích thước batch cần cân bằng:

- Batch quá lớn giữ transaction/lock lâu và tạo burst I/O.
- Batch quá nhỏ tăng overhead và kéo dài tổng thời gian.
- Nghỉ giữa batch giúp database xử lý traffic bình thường.
- Tăng/giảm tốc độ theo CPU, I/O, lock wait, replication lag và latency ứng dụng.

Không có batch size chung cho mọi database. Bắt đầu thấp trong staging, đo thời gian và tải, rồi điều chỉnh theo capacity production.

### 6.3. Idempotency và retry

Một migration idempotent có thể chạy lại mà không làm dữ liệu sai hoặc nhân đôi side effect. Ví dụ:

- Chỉ update khi giá trị đích chưa được đặt hoặc chưa đạt version cần thiết.
- Dùng unique key/upsert cho bản ghi đích.
- Lưu migration version trên từng record nếu cần chuyển nhiều bước.
- Dùng idempotency key cho event/outbox và side effect bên ngoài.
- Ghi lỗi vào bảng dead-letter để xử lý riêng thay vì bỏ qua âm thầm.

Không retry mù quáng các thao tác không idempotent như cộng số dư, tạo payment hoặc gửi notification. Với những nghiệp vụ đó, cần transaction, deduplication hoặc compensating action.

### 6.4. Xử lý dữ liệu thay đổi trong lúc backfill

Trong production, ứng dụng vẫn ghi dữ liệu trong lúc backfill. Có một số cách:

1. **Dual-write:** phiên bản cầu nối ghi cả cấu trúc cũ và mới.
2. **Change Data Capture (CDC):** backfill snapshot rồi phát lại thay đổi từ log/stream theo checkpoint.
3. **Write freeze ngắn:** tạm dừng một luồng ghi cụ thể nếu nghiệp vụ cho phép và thời gian rất ngắn.
4. **Reconciliation pass:** chạy lại quét các bản ghi thay đổi trong cửa sổ để sửa chênh lệch.

Chọn một nguồn sự thật rõ ràng và xác định cách xử lý cập nhật đồng thời. Nếu writer cũ vẫn chỉ ghi schema cũ, dual-write của phiên bản mới không đủ để giữ hai cấu trúc đồng bộ; cần drain writer cũ, dùng trigger/CDC hoặc reconciliation sau khi chúng dừng. Với CDC, phải hiểu ordering, duplicate delivery, transaction boundary và cách xác nhận đã bắt kịp log position trước cutover.

### 6.5. Giới hạn tác động tới database

Theo dõi:

- CPU, memory, IOPS, storage throughput và connection count.
- Lock wait, deadlock, long-running transaction và vacuum/compaction.
- WAL/binlog/transaction log growth.
- Replication lag và queue backlog.
- p95/p99 query latency, timeout và error rate của ứng dụng.
- Chi phí cloud hoặc quota của database.

Job cần có rate limit và khả năng pause khi guardrail vượt ngưỡng. Đừng để backfill chiếm hết connection pool hoặc I/O khiến traffic người dùng bị ảnh hưởng.

## 7. Schema migration và các chiến lược deployment

### 7.1. Rolling Update

Rolling Update tạo Pod mới và giảm Pod cũ theo từng bước. Trong thời gian rollout, cả app v1 và v2 có thể cùng truy cập database.

Quy tắc:

- Expand schema trước khi deploy code cần cấu trúc mới.
- Giữ schema cũ cho đến khi toàn bộ v1 và background worker cũ ngừng hoạt động.
- Nếu cần backfill, bảo đảm v1/v2 đều đọc/ghi an toàn trong thời gian chạy đồng thời.
- Contract chỉ thực hiện sau khi rollback window và version skew kết thúc.

### 7.2. Blue-Green

Blue-Green chạy hai môi trường ứng dụng song song rồi chuyển traffic. Green có thể được tạo trước khi migration dữ liệu hoàn tất.

Quy tắc:

- Green phải tương thích với schema đang tồn tại trước khi nhận traffic.
- Nếu blue và green cùng dùng database, schema phải hỗ trợ cả hai trong rollback window.
- Không drop cột hoặc đổi semantics trước cutover chỉ vì green đã deploy xong.
- Nếu dùng database riêng cho từng màu, cần xác định replication, write ownership, consistency và cutover data; không chỉ chuyển load balancer.

### 7.3. Canary

Canary chuyển một phần request sang app mới. Một lỗi migration có thể chỉ ảnh hưởng các request đi vào candidate hoặc chỉ xuất hiện với dữ liệu đã chuyển một phần.

Quy tắc:

- Candidate phải xử lý được cả bản ghi đã migrate và chưa migrate trong giai đoạn chuyển tiếp.
- Metric cần tách theo app version và schema/migration state.
- Không promotion chỉ dựa trên health của Pod; kiểm tra metric dữ liệu và nghiệp vụ.
- Nếu rollback traffic về stable, schema và dữ liệu vẫn phải tương thích với stable.

### 7.4. Recreate

Recreate dừng phiên bản cũ trước khi tạo phiên bản mới, có thể có downtime. Dù không có hai phiên bản chạy đồng thời ở lớp ứng dụng, schema migration vẫn cần được chuẩn bị.

Recreate không làm cho migration phá vỡ tương thích tự động an toàn. Nếu migration thất bại sau khi app cũ đã dừng hoặc schema đã thay đổi, cần có backup/restore hoặc roll-forward plan. Khi có thể, chạy Expand trước cửa sổ Recreate để giảm số thay đổi phải thực hiện trong downtime.

### 7.5. Bảng tổng hợp thứ tự

| Chiến lược | Schema trước app mới? | Giữ schema cũ? | Điểm cần chú ý |
|---|---|---|---|
| Rolling Update | Có, nếu code mới cần schema mới | Có, đến khi Pod/job cũ ngừng và rollback window kết thúc | App cũ và mới chạy đồng thời |
| Blue-Green | Có, trước khi green nhận traffic | Có nếu blue cần rollback | Hai môi trường có thể cùng truy cập một database |
| Canary | Có, trước khi candidate dùng schema | Có trong toàn giai đoạn canary/rollback | Dữ liệu có thể ở trạng thái migrate một phần |
| Recreate | Chuẩn bị trước hoặc trong maintenance window theo runbook | Tùy khả năng rollback | Downtime không thay thế backup và compatibility |

## 8. Quản lý DDL, lock và index

### 8.1. DDL không phải lúc nào cũng tức thời

Một câu lệnh `ALTER TABLE` có thể cần lock hoặc quét bảng. Hành vi phụ thuộc database engine, phiên bản, kích thước bảng, loại thay đổi và workload đang chạy.

Trước production:

- Đọc tài liệu chính thức của database và phiên bản đang dùng.
- Chạy thử trên snapshot có kích thước và phân bố dữ liệu gần production.
- Đặt lock timeout/statement timeout phù hợp nếu database hỗ trợ.
- Kiểm tra transaction đang mở và long-running query.
- Lập kế hoạch hủy an toàn nếu DDL chờ lock quá lâu.

### 8.2. Tạo index trên hệ thống đang phục vụ

Một số database hỗ trợ tạo index theo cách giảm chặn ghi, ví dụ PostgreSQL có `CREATE INDEX CONCURRENTLY`. Câu lệnh này có giới hạn riêng và không chạy trong transaction block thông thường; cần xử lý trạng thái index invalid nếu thao tác thất bại.

Ví dụ PostgreSQL:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_created
ON orders (customer_id, created_at);
```

Đây là cú pháp PostgreSQL, không dùng nguyên xi cho MySQL, SQL Server hoặc engine khác. Tạo index đồng thời vẫn tiêu thụ I/O/CPU và có thể kéo dài; theo dõi replication lag và query latency.

### 8.3. Thêm constraint an toàn

Với database hỗ trợ validate constraint riêng, có thể tách thao tác tạo constraint khỏi quét/validate toàn bộ dữ liệu. Ví dụ PostgreSQL:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_nonnegative;
```

Phải kiểm tra cú pháp, loại constraint và lock behavior theo phiên bản PostgreSQL thực tế. Constraint mới cần được kiểm tra với dữ liệu hiện tại trước khi bật enforcement đầy đủ.

### 8.4. Không ghép DDL dài vào transaction release không kiểm soát

Một transaction giữ lock lâu có thể làm request người dùng chờ và gây deadlock. Tách migration thành các bước nhỏ có checkpoint nếu engine và nghiệp vụ cho phép. Với DDL không thể chia nhỏ, đặt maintenance window, timeout, quan sát lock và có người chịu trách nhiệm.

## 9. Quản lý migration version và thực thi một lần

### 9.1. Migration ledger

Framework migration thường dùng bảng ledger để ghi migration nào đã chạy. Một record nên chứa:

- Migration ID/version và checksum nội dung.
- Thời điểm bắt đầu/kết thúc.
- Trạng thái thành công/thất bại nếu framework hỗ trợ.
- Database/schema/tenant target.
- Runner/build ID và artifact version.
- Thời gian thực thi và lỗi có thể tra cứu.

Không sửa migration cũ đã chạy ở production rồi giả định mọi database sẽ tự cập nhật lại. Tạo migration mới để thay đổi tiếp; checksum giúp phát hiện file migration đã bị chỉnh sau khi áp dụng.

### 9.2. Chống chạy đồng thời

Nếu nhiều pipeline hoặc cluster cùng nhắm một database, cần lock/lease ở cấp database hoặc migration orchestrator. Lock phải có timeout, owner và cách giải phóng khi process crash.

Một số framework có migration lock tích hợp. Nếu tự triển khai, không dùng một file flag hoặc biến môi trường cục bộ làm cơ chế khóa phân tán.

### 9.3. Migration theo tenant

Với database riêng cho từng tenant, migration có thể chạy theo wave. Cần lưu trạng thái từng tenant và giới hạn concurrency. Nếu tenant dùng chung database/schema, không chạy migration độc lập đồng thời lên cùng object trừ khi framework/DB lock bảo đảm.

Với schema-per-tenant, kiểm tra migration đã chạy trên đúng schema và search path. Không dựa vào default schema ngầm có thể khác giữa connection pool.

## 10. Chạy migration trên Kubernetes hoặc cloud

### 10.1. Dùng Kubernetes Job riêng

Ví dụ minh họa một Job chạy migration trước khi triển khai application mới:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-2026-11
  namespace: prod
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/orders-api@sha256:REPLACE_WITH_VERIFIED_DIGEST
          command: ["./bin/migrate", "up"]
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db-migration
                  key: url
```

Job chỉ là ví dụ cấu trúc. Cần thay image digest và Secret reference theo môi trường; không đưa mật khẩu trực tiếp vào manifest hoặc Git. Migration runner phải có lock chống chạy đồng thời, log, timeout và exit code đáng tin cậy. Job thành công không thay thế việc verify schema/data trước khi rollout app.

### 10.2. Thứ tự pipeline gợi ý

```mermaid
flowchart TD
    A[Build và test artifact] --> B[Schema compatibility tests]
    B --> C[Preflight DB, backup, lock và capacity]
    C --> D[Run Expand migration Job]
    D --> E[Verify schema]
    E --> F[Deploy bridge application]
    F --> G[Backfill data in bounded batches]
    G --> H[Verify data invariants]
    H --> I[Deploy app đọc schema mới]
    I --> J[Observe và giữ rollback window]
    J --> K[Contract migration sau khi đủ điều kiện]
```

Thứ tự có thể khác tùy thay đổi. Một số backfill có thể chạy trước khi code mới được deploy; một số cần dual-write hoặc CDC. Điểm bắt buộc là mọi bước phải tương thích với phiên bản đang chạy và có điều kiện dừng rõ ràng.

### 10.3. Phân quyền

- Application runtime chỉ cần quyền đọc/ghi dữ liệu nghiệp vụ cần thiết.
- Migration Job dùng identity riêng, quyền DDL/DML tối thiểu cho migration đó.
- Backfill worker chỉ nhận quyền đọc/ghi các bảng/cột cần thiết.
- Secret/credential được cấp theo namespace/identity và rotation policy.
- Audit log ghi ai/automation chạy migration, target database và artifact digest.

## 11. Rollback ứng dụng khác rollback schema và dữ liệu

### 11.1. Rollback application

Deploy lại artifact cũ có thể nhanh, nhưng chỉ an toàn nếu schema và dữ liệu hiện tại vẫn tương thích với code cũ. Đây là lý do giữ schema cũ trong Expand–Migrate–Contract.

### 11.2. Rollback schema

DDL ngược có thể thất bại hoặc làm mất dữ liệu. Ví dụ, sau khi gộp hai field vào một cột mới, xóa cột mới có thể làm mất thông tin không còn trong cột cũ. Không tự động chạy migration down chỉ vì deployment app rollback.

Trước khi viết down migration, xác định:

- Có thể đảo ngược chính xác không?
- Dữ liệu mới có thể biểu diễn trong schema cũ không?
- Có consumer hoặc app version nào đang dùng schema mới không?
- Có cần backup/snapshot hoặc mapping để chuyển ngược không?
- Thời gian và lock khi rollback có chấp nhận được không?

### 11.3. Rollback data migration

Với chuyển đổi dữ liệu, có ba chiến lược:

1. **Reversible transformation:** lưu đủ thông tin để chuyển ngược không mất dữ liệu.
2. **Compensating migration:** tạo một migration mới khôi phục trạng thái nghiệp vụ tương đương, không nhất thiết đảo từng byte.
3. **Roll-forward:** sửa dữ liệu hoặc code theo hướng tiến lên khi quay lại trạng thái cũ không an toàn.

Ví dụ đổi số tiền từ decimal sang integer minor units cần xác định rounding, currency precision và lưu giá trị gốc nếu có thể phải khôi phục chính xác. Một phép làm tròn không thể đảo ngược nếu đã bỏ phần thập phân.

### 11.4. Backup và restore

Backup là lớp bảo vệ quan trọng nhưng không phải rollback tức thì. Restore có thể mất thời gian, gây downtime và cần replay transaction sau thời điểm backup. Kiểm tra:

- Backup có thể restore và đã diễn tập chưa?
- RPO/RTO có phù hợp không?
- Backup có bao gồm schema, dữ liệu, sequence và object phụ thuộc không?
- Có thể restore riêng tenant/table hay phải phục hồi cả database?
- Sau restore, làm sao đồng bộ lại các write phát sinh?

## 12. Quan sát và kiểm chứng migration

### 12.1. Metric cho migration

| Metric | Ý nghĩa |
|---|---|
| `migration_state{migration_id}` | Trạng thái migration |
| `migration_duration_seconds` | Thời gian chạy mỗi bước |
| `migration_rows_scanned_total` | Số bản ghi đã đọc |
| `migration_rows_updated_total` | Số bản ghi đã chuyển |
| `migration_rows_failed_total` | Số bản ghi lỗi |
| `migration_checkpoint_id` | Checkpoint gần nhất đã commit |
| `migration_batch_duration_seconds` | Thời gian mỗi batch |
| `database_lock_wait_seconds` | Thời gian chờ lock |
| `database_replication_lag_seconds` | Độ trễ replication |
| `application_query_error_rate` | Lỗi query của app trong khi migration |

Tên metric tùy hệ thống. Không đưa raw customer ID hoặc row ID làm label có cardinality cao; dùng log hoặc bảng migration status để tra cứu chi tiết.

### 12.2. Kiểm tra dữ liệu

Tùy migration, dùng:

- Count bản ghi nguồn/đích trong cùng phạm vi snapshot hoặc checkpoint.
- Null count và duplicate key count.
- Checksum/hash theo partition hoặc batch.
- Sum/min/max và aggregate nghiệp vụ.
- Referential integrity và constraint validation.
- Sample kiểm tra thủ công có đại diện.
- So sánh query output cũ/mới trong shadow hoặc read-only mode.

Count bằng nhau không chứng minh dữ liệu đúng. Ví dụ, một bản ghi bị nhân đôi và một bản ghi bị thiếu vẫn có thể cho tổng count giống nhau. Kết hợp checksum, unique constraint và invariant nghiệp vụ.

### 12.3. Gate trước khi chuyển read path

Chỉ chuyển app sang đọc schema mới khi:

- Backfill đạt phạm vi dữ liệu yêu cầu.
- Không còn lỗi chưa xử lý vượt ngưỡng.
- Các write mới được đồng bộ vào cấu trúc mới.
- Replication lag và dependency trong ngưỡng.
- Query mới đạt latency và correctness test.
- Có phương án quay lại code cũ hoặc roll-forward nếu phát hiện lỗi.

### 12.4. Gate trước khi Contract

Trước khi xóa schema cũ:

- Không còn old Pod, worker, cron, ETL, report hoặc client đọc/ghi cấu trúc cũ.
- Log/metric xác nhận không có truy cập trong cửa sổ quan sát đại diện.
- Rollback window đã kết thúc hoặc đã có phê duyệt đóng.
- Data migration đã được đối soát và backup/restore plan sẵn sàng.
- Các region/tenant đã đạt schema version cần thiết.
- Có release record và phê duyệt cho bước phá vỡ tương thích.

## 13. Ví dụ release hoàn chỉnh

Một dịch vụ `orders-api` muốn thay `orders.customer_name` bằng `orders.customer_display_name` trong lúc hệ thống phải phục vụ liên tục.

### 13.1. Kế hoạch

| Bước | Thay đổi | Phiên bản app có thể chạy | Điều kiện đi tiếp |
|---|---|---|---|
| 1. Expand | Thêm cột mới nullable | v1 | DDL hoàn tất, lock/replication ổn định |
| 2. Bridge deploy | v2 đọc fallback, dual-write | v1 + v2 | Rolling Update đạt health gate |
| 3. Backfill | Copy dữ liệu cũ theo batch | v1 + v2 | Job checkpoint tiến triển, DB còn headroom |
| 4. Verify | Đối soát null, count, checksum và nghiệp vụ | v1 + v2 | Invariant đạt và không còn lỗi chưa xử lý |
| 5. Read switch | v3 đọc cột mới, vẫn giữ ghi tương thích | v3, có thể còn worker cũ theo kế hoạch | Canary/rollout đạt SLO |
| 6. Stop old path | Ngừng đọc/ghi cột cũ | v3 | Không còn consumer cũ và hết rollback window |
| 7. Contract | Xóa cột cũ bằng migration riêng | v3 | Phê duyệt và kiểm tra lock/backup đạt |

### 13.2. Nếu lỗi xuất hiện ở bước 5

Nếu v3 đọc sai dữ liệu:

1. Dừng promotion và chuyển traffic về v2.
2. Giữ cả hai cột và dual-write để v2 tiếp tục hoạt động.
3. Kiểm tra backfill, dữ liệu cập nhật đồng thời và quy tắc fallback.
4. Không chạy migration drop cột cũ.
5. Sửa code hoặc chạy data repair có checkpoint.
6. Chỉ thử lại sau khi query mới và invariant đạt.

Nếu lỗi xuất hiện sau bước 7 khi cột cũ đã bị xóa, deploy lại v2 có thể không hoạt động. Cần roll-forward hoặc restore dữ liệu theo kế hoạch. Đây là lý do Contract phải tách khỏi release đầu và thực hiện sau rollback window.

## 14. Bài thực hành: tách application deployment và database migration

Thực hành trong staging hoặc database sandbox với dữ liệu giả lập. Không chạy migration phá vỡ tương thích trên production.

1. **Khảo sát schema.** Chọn một bảng và mô tả reader/writer hiện tại, index, constraint, job và report phụ thuộc.
2. **Thiết kế version matrix.** Ghi app v1/v2/v3 có thể đọc/ghi schema version nào.
3. **Viết Expand migration.** Thêm cấu trúc mới theo cách app cũ vẫn hoạt động; đo lock và thời gian.
4. **Tạo bridge app.** Triển khai code có fallback/dual-write và metric đếm fallback.
5. **Chạy backfill.** Xử lý theo batch có checkpoint; chủ động dừng process giữa chừng rồi chạy tiếp.
6. **Kiểm tra retry.** Chạy lại một batch đã commit và xác minh không tạo duplicate hoặc ghi đè dữ liệu mới.
7. **Mô phỏng traffic đồng thời.** Vừa ghi dữ liệu mới vừa backfill; xác minh không mất cập nhật.
8. **Verify.** So sánh count, checksum, null, duplicate và invariant nghiệp vụ.
9. **Triển khai read path mới.** Dùng Rolling Update hoặc Canary; theo dõi lỗi query, latency và metric nghiệp vụ.
10. **Diễn tập rollback app.** Quay về phiên bản cũ khi schema vẫn ở trạng thái expanded; xác minh app cũ tiếp tục hoạt động.
11. **Contract có kiểm soát.** Sau khi loại bỏ consumer cũ và kết thúc rollback window, chạy migration xóa cấu trúc cũ trong sandbox.
12. **Báo cáo.** Ghi thời gian, lock, batch rate, checkpoint, dữ liệu lỗi, thời gian rollback và điều kiện hoàn tất.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Database engine/version | … |
| Schema trước/sau | … |
| App version và compatibility matrix | … |
| Expand DDL duration/lock wait | … |
| Backfill batch size/rate | … |
| Checkpoint trước và sau restart | … |
| Rows scanned/updated/skipped/failed | … |
| Replication lag và DB saturation | … |
| Null/duplicate/checksum/invariant result | … |
| App error rate và p95 latency | … |
| Thời gian rollback app | … |
| Cấu trúc cũ còn consumer nào sử dụng | … |
| Điều kiện và thời điểm Contract | … |

**Tiêu chí hoàn thành:** người học giải thích được ba loại thay đổi; chứng minh app cũ và mới cùng hoạt động trên schema mở rộng; chạy được backfill có checkpoint/idempotency; phát hiện và xử lý sai lệch dữ liệu; rollback app mà không xóa schema cần thiết; và chỉ Contract khi có bằng chứng không còn consumer cũ.

## 15. Checklist trước khi release có database migration

- [ ] Application deployment, schema migration và data migration có bước/owner riêng.
- [ ] Compatibility matrix bao phủ mọi phiên bản app/worker có thể chạy đồng thời.
- [ ] Migration Expand không phá vỡ phiên bản đang chạy.
- [ ] DDL đã được thử trên dữ liệu có quy mô tương đương và hiểu lock behavior.
- [ ] Migration runner có lock, timeout, audit và quyền tối thiểu.
- [ ] Backfill có batch, checkpoint, idempotency, retry và rate limit.
- [ ] Có chính sách xử lý write đồng thời: dual-write, CDC hoặc reconciliation.
- [ ] Metric theo dõi DB saturation, lock, replication lag và app latency.
- [ ] Data validation gồm count cùng invariant/checksum phù hợp.
- [ ] Rollback app tương thích với schema hiện tại.
- [ ] Không giả định rollback binary sẽ tự đảo ngược schema/data.
- [ ] Có backup/restore hoặc roll-forward/compensation plan đã diễn tập.
- [ ] Contract chỉ chạy khi không còn consumer cũ và rollback window đã kết thúc.
- [ ] Migration được kiểm soát theo region/tenant nếu database phân tán hoặc tách riêng.
- [ ] Release record lưu artifact, migration version, checksum, checkpoint và kết quả verify.

**Nguyên tắc vận hành:** deploy ứng dụng thay đổi code đang chạy; schema migration thay đổi cấu trúc database; data migration chuyển đổi dữ liệu đã tồn tại. Hãy tách ba vòng đời này, giữ tương thích trong thời gian phiên bản cũ và mới cùng tồn tại, chuyển dữ liệu có checkpoint và chỉ xóa cấu trúc cũ sau khi đã xác minh mọi consumer cùng rollback window đều không còn phụ thuộc.
