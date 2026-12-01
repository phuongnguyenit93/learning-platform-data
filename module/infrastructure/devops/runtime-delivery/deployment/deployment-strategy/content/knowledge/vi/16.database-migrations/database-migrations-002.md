# Áp dụng expand-migrate-contract để hỗ trợ hai phiên bản đồng thời

**Chương: Di chuyển cơ sở dữ liệu**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Khi triển khai Rolling Update, Blue-Green, Canary hoặc Ring Deployment, phiên bản ứng dụng cũ và mới thường cùng tồn tại trong một khoảng thời gian. Nếu phiên bản mới yêu cầu schema khác ngay lập tức, request từ Pod cũ có thể lỗi, worker cũ có thể không đọc được event mới hoặc rollback ứng dụng có thể không còn an toàn.

Mẫu **Expand–Migrate–Contract** chia thay đổi database thành các bước nhỏ có khả năng tương thích. Trước tiên mở rộng schema để code cũ và mới cùng hoạt động; sau đó triển khai code tương thích, chuyển đổi dữ liệu theo từng đợt và xác minh; cuối cùng mới loại bỏ cấu trúc cũ khi không còn consumer phụ thuộc. Cách làm này giảm downtime và tạo cửa sổ rollback rõ ràng.

## 1. Vì sao hai phiên bản ứng dụng cần schema tương thích?

Trong một lần Rolling Update với 10 replica, Kubernetes có thể thay Pod lần lượt. Trong lúc đó, một số Pod vẫn chạy version 1, các Pod mới đã chạy version 2. Request được load balancer phân phối đến cả hai nhóm.

Nếu version 2 đổi tên cột `customer_name` thành `display_name` và xóa cột cũ ngay khi deploy, Pod version 1 vẫn truy vấn `customer_name` sẽ lỗi. Tình huống tương tự xảy ra với:

- Blue và Green cùng kết nối một database trong cửa sổ cutover.
- Canary chỉ nhận một phần traffic trong khi Stable vẫn xử lý phần còn lại.
- Worker cũ tiêu thụ message do producer mới phát.
- Mobile app hoặc agent cũ tiếp tục gọi API sau khi backend đã nâng cấp.
- Một region cập nhật schema sớm hơn các region khác.
- Rollback ứng dụng về version cũ sau khi version mới đã ghi dữ liệu theo format mới.

Schema cần tương thích với mọi phiên bản còn có thể chạy hoặc mọi consumer còn có thể gửi dữ liệu trong cửa sổ triển khai.

Ví dụ sơ đồ:

~~~mermaid
flowchart TD
    A["Database schema cũ"] --> B["EXPAND: thêm cấu trúc mới, giữ cấu trúc cũ"]
    B --> C["Version 1 và version 2 cùng hoạt động"]
    C --> D["MIGRATE: dual-write/backfill/validate"]
    D --> E["Chuyển đọc sang cấu trúc mới"]
    E --> F["Chờ hết rollback và compatibility window"]
    F --> G["CONTRACT: bỏ cấu trúc cũ"]
    G --> H["Schema mới là cấu trúc chuẩn"]
~~~

Điểm cốt lõi là mỗi bước phải an toàn khi code cũ và mới cùng chạy. Không được xem việc Pod mới Ready là bằng chứng schema đã tương thích.

## 2. Ba giai đoạn Expand, Migrate và Contract

| Giai đoạn | Mục tiêu | Thay đổi điển hình | Điều kiện chuyển bước |
|---|---|---|---|
| Expand | Mở rộng schema theo hướng tương thích ngược | Thêm cột nullable, bảng mới, index, API field hoặc event field mới | Code cũ vẫn hoạt động; migration đã hoàn tất |
| Migrate | Chuyển code và dữ liệu sang cấu trúc mới | Deploy bridge version, dual-write, backfill, validate, chuyển read path | Dữ liệu mới đầy đủ và nhất quán; không còn writer cũ |
| Contract | Loại bỏ cấu trúc cũ | Ngừng dual-write, xóa cột/bảng/index cũ, bỏ compatibility code | Không còn reader/writer cũ; rollback window và support window đã kết thúc |

Ba giai đoạn có thể kéo dài qua nhiều release. Không nhất thiết phải hoàn tất trong cùng một lần deploy.

Một nguyên tắc hữu ích: **mỗi migration nên mở rộng khả năng tương thích trước, chuyển hành vi sau, rồi mới xóa phần cũ**.

## 3. Xác định compatibility matrix trước khi sửa schema

Trước khi viết migration, liệt kê những version có thể cùng tồn tại và schema mà chúng cần.

Ví dụ:

| Ứng dụng | Schema cũ | Schema đã expand | Schema sau contract |
|---|---|---|---|
| Version 1 | Được hỗ trợ | Phải tiếp tục hoạt động | Không được hỗ trợ |
| Bridge version | Không nhất thiết | Được hỗ trợ | Không còn cần |
| Version 2 | Có thể không hỗ trợ | Được hỗ trợ | Được hỗ trợ |
| Worker cũ | Đọc/ghi format cũ | Phải tương thích | Không được hỗ trợ |
| Worker mới | Theo compatibility contract | Được hỗ trợ | Được hỗ trợ |

Trong giai đoạn Expand, schema mới phải cho phép code cũ tiếp tục chạy. Trong giai đoạn Migrate, bridge version phải biết cách đọc/ghi an toàn khi dữ liệu chưa chuyển hết. Sau Contract, chỉ những version đã được xác nhận tương thích với schema mới mới được phép hoạt động.

Hãy xác định riêng:

- API request/response schema.
- Database tables, columns, indexes và constraints.
- Event/message format và consumer versions.
- Cache keys và serialized values.
- Session/token format.
- Batch jobs, scheduled jobs và reporting queries.
- Data warehouse, CDC pipeline và công cụ vận hành.

Một cột không còn được API sử dụng vẫn có thể đang được báo cáo, ETL hoặc worker đọc. Chỉ tìm trong code của service chính là chưa đủ để quyết định xóa.

## 4. EXPAND: thêm cấu trúc mới mà không phá code cũ

Expand là bước thay đổi database theo hướng additive. Code cũ tiếp tục dùng cấu trúc cũ; cấu trúc mới được thêm vào để version mới có thể chuyển dần.

Các thao tác thường phù hợp:

- Thêm cột nullable.
- Thêm bảng mới.
- Thêm index theo cách giảm lock.
- Thêm field optional vào API hoặc event.
- Thêm constraint ở chế độ chưa validate, sau đó validate riêng.
- Tạo view hoặc compatibility layer nếu cần.

Các thao tác cần tránh trong Expand:

- Xóa hoặc rename cột đang được code cũ sử dụng.
- Thay đổi kiểu dữ liệu khiến query cũ lỗi.
- Thêm NOT NULL không có default/chiến lược backfill phù hợp.
- Thay đổi ý nghĩa của field hiện tại.
- Đổi event format mà consumer cũ không đọc được.
- Chạy một migration lớn giữ lock lâu trên bảng có traffic cao.

### 4.1. Ví dụ: thêm cột mới

Giả sử bảng `customers` đang có cột `full_name`. Phiên bản mới muốn lưu tên hiển thị trong `display_name`.

~~~sql
ALTER TABLE customers
ADD COLUMN display_name text;
~~~

Cột mới nullable nên code cũ vẫn có thể đọc và ghi `full_name`. Không xóa cột cũ trong bước này.

Cần kiểm tra đặc tính database cụ thể. Dù một thao tác có vẻ additive, lệnh ALTER vẫn có thể cần metadata lock hoặc gây ảnh hưởng nếu có transaction dài. Với bảng lớn, hãy thử trong môi trường tương tự production và đặt giới hạn lock/time phù hợp.

### 4.2. Tạo index giảm ảnh hưởng ghi

Với PostgreSQL, có thể tạo index concurrently:

~~~sql
CREATE INDEX CONCURRENTLY idx_customers_display_name
ON customers (display_name);
~~~

`CREATE INDEX CONCURRENTLY` giảm thời gian chặn thao tác ghi so với cách tạo index thông thường, nhưng tốn tài nguyên và có thể thất bại nếu có lỗi. Lệnh này không được chạy bên trong transaction block. Sau khi thất bại, cần kiểm tra và xử lý index invalid trước khi chạy lại.

Không tạo index cho mọi cột chỉ vì có thể. Dựa vào query plan, workload và mục tiêu truy vấn.

### 4.3. Thêm constraint theo từng bước

Với PostgreSQL, có thể thêm foreign key ở trạng thái chưa validate rồi kiểm tra dữ liệu hiện có riêng:

~~~sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(id)
NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT fk_orders_customer;
~~~

Cách này giúp tách việc thiết lập constraint khỏi việc kiểm tra toàn bộ dữ liệu cũ. Tuy nhiên, constraint vẫn áp dụng cho các thao tác mới theo semantics của PostgreSQL; hãy đọc tài liệu phiên bản database đang dùng và đánh giá lock/capacity trước khi chạy.

## 5. Triển khai bridge version để hỗ trợ hai schema

Sau Expand, có thể triển khai một phiên bản trung gian (bridge version) hiểu cả cấu trúc cũ và mới.

Ví dụ chiến lược:

1. Code cũ chỉ đọc/ghi `full_name`.
2. Bridge version tiếp tục đọc `full_name`, đồng thời ghi cả `full_name` và `display_name`.
3. Trong thời gian rollout, version cũ vẫn có thể ghi `full_name`; bridge version vẫn đọc field cũ nên không bị lệch dữ liệu.
4. Khi mọi writer cũ đã được thay thế, backfill phần dữ liệu còn thiếu và xác minh hai cột nhất quán.
5. Deploy version đọc `display_name` làm nguồn chính, nhưng vẫn giữ khả năng fallback/dual-write trong rollback window.
6. Chỉ contract sau khi không còn version hoặc consumer cần `full_name`.

Đây là một cách triển khai an toàn khi cột cũ vẫn là nguồn dữ liệu chuẩn trong giai đoạn overlap.

Nếu cần version mới đọc field mới ngay trong lúc code cũ vẫn ghi field cũ, phải có cơ chế đồng bộ các lần ghi từ code cũ. Có thể dùng database trigger, compatibility view hoặc CDC tùy hệ thống. Không chỉ backfill một lần rồi giả định dữ liệu sẽ luôn đồng bộ: code cũ có thể tiếp tục ghi sau khi backfill hoàn tất.

### 5.1. Ví dụ dual-write trong cùng transaction

Một bridge version có thể ghi cả hai cột trong cùng một transaction:

~~~sql
BEGIN;

UPDATE customers
SET
  full_name = :legacy_name,
  display_name = :new_name
WHERE id = :customer_id;

COMMIT;
~~~

Nếu hai giá trị biểu diễn cùng một thông tin, cần quy định rõ cách chuẩn hóa để chúng không khác nhau về dấu cách, Unicode, định dạng hoặc ý nghĩa nghiệp vụ.

Dual-write vào hai cột trong cùng một database transaction giúp hai cập nhật cùng commit hoặc cùng rollback. Nếu ghi vào hai database hoặc hai dịch vụ độc lập, không thể mặc định chúng là atomic; cần outbox, CDC, retry và reconciliation.

### 5.2. Trigger để hỗ trợ writer cũ

Nếu version cũ chưa thể thay thế ngay nhưng version mới cần đọc cột mới, database trigger có thể đồng bộ dữ liệu khi writer cũ cập nhật cột cũ.

Ví dụ minh họa PostgreSQL:

~~~sql
CREATE OR REPLACE FUNCTION sync_customer_display_name()
RETURNS trigger AS $$
BEGIN
  IF NEW.full_name IS DISTINCT FROM OLD.full_name THEN
    NEW.display_name := NEW.full_name;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_sync_customer_display_name
BEFORE UPDATE ON customers
FOR EACH ROW
EXECUTE FUNCTION sync_customer_display_name();
~~~

Trigger thực tế cần xử lý cả INSERT, giá trị NULL, thứ tự ưu tiên khi hai cột cùng được cập nhật và các trường hợp application ghi chủ động vào cột mới. Đoạn code trên chỉ minh họa hướng đồng bộ old-to-new khi field cũ thay đổi; không phải trigger hoàn chỉnh cho mọi schema.

Trigger cũng làm tăng logic ẩn trong database và chi phí mỗi lần ghi. Cần có owner, metrics, test và kế hoạch gỡ trigger sau khi writer cũ không còn.

## 6. MIGRATE: backfill dữ liệu theo batch

Sau khi cấu trúc mới đã tồn tại và các writer được kiểm soát, dữ liệu cũ cần được chuyển sang format mới.

Backfill trên bảng lớn không nên mặc định chạy một UPDATE duy nhất. Một transaction quá lớn có thể:

- Giữ row lock lâu.
- Tạo nhiều WAL/transaction log.
- Tăng replication lag.
- Tăng bloat và áp lực vacuum.
- Làm cạn connection hoặc I/O.
- Ảnh hưởng latency của request production.
- Khó retry khi tiến trình thất bại giữa chừng.

Nên chia dữ liệu thành batch nhỏ, có checkpoint và giới hạn tốc độ.

### 6.1. Backfill idempotent theo khóa chính

Ví dụ PostgreSQL, chuyển dữ liệu từ `full_name` sang `display_name` theo batch:

~~~sql
WITH batch AS (
  SELECT id
  FROM customers
  WHERE display_name IS NULL
    AND full_name IS NOT NULL
  ORDER BY id
  LIMIT 1000
  FOR UPDATE SKIP LOCKED
)
UPDATE customers AS c
SET display_name = c.full_name
FROM batch
WHERE c.id = batch.id;
~~~

Điều kiện `display_name IS NULL` giúp job có thể chạy lại mà không ghi đè dữ liệu mới đã được ứng dụng cập nhật. Tuy nhiên, cách chọn batch và điều kiện cập nhật phải phù hợp với quy tắc nguồn dữ liệu.

Nếu dùng `SKIP LOCKED`, một batch có thể bỏ qua row đang bị khóa. Vì vậy, không được chỉ tăng checkpoint đến ID lớn nhất rồi kết luận mọi row phía trước đã xử lý xong. Hãy tiếp tục quét các row còn thỏa điều kiện hoặc dùng một chiến lược partition/checkpoint có thể chứng minh không bỏ sót dữ liệu.

### 6.2. Checkpoint và khả năng tiếp tục

Một migration job nên lưu:

- Migration ID và schema version.
- Partition hoặc range khóa chính đang xử lý.
- Batch cuối đã commit.
- Số row đọc, cập nhật, bỏ qua và lỗi.
- Thời điểm bắt đầu/kết thúc.
- Checksum hoặc kết quả validation theo partition.
- Trạng thái Paused, Running, Completed hoặc Failed.

Ví dụ checkpoint minh họa:

~~~yaml
migration:
  id: customers-display-name-v2
  source: customers.full_name
  target: customers.display_name
  state: Running
  strategy: primary-key-batches
  batchSize: 1000
  lastCompletedPartition: "id:500000-510000"
  updatedRows: 487213
  startedAt: "2026-11-30T10:00:00Z"
~~~

Checkpoint phải được cập nhật sau khi batch commit thành công. Nếu job crash sau khi commit nhưng trước khi ghi checkpoint, lần chạy lại phải nhận diện dữ liệu đã được chuyển và không tạo sai lệch. Đây là lý do predicate idempotent và kiểm tra dữ liệu thực tế quan trọng hơn việc chỉ dựa vào con trỏ tiến trình.

### 6.3. Điều tiết tốc độ backfill

Theo dõi các chỉ số trước và trong khi chạy:

- Database CPU, IOPS và storage throughput.
- Query latency và lock wait.
- Replication lag.
- WAL generation và disk growth.
- Connection pool utilization.
- Deadlock, timeout và retry.
- Tỷ lệ batch thành công và thời gian mỗi batch.

Có thể giảm batch size, thêm khoảng nghỉ, giới hạn concurrency hoặc tạm dừng job khi vượt ngưỡng. Không chạy nhiều backfill song song trên cùng bảng nếu chưa đánh giá contention.

## 7. Xác minh dữ liệu sau backfill

Không chuyển read path chỉ vì migration job báo Completed. Cần xác minh dữ liệu theo các quy tắc nghiệp vụ.

Ví dụ đếm số row chưa được backfill:

~~~sql
SELECT count(*) AS missing_display_name
FROM customers
WHERE full_name IS NOT NULL
  AND display_name IS NULL;
~~~

So sánh hai cột khi chúng cần biểu diễn cùng một giá trị:

~~~sql
SELECT count(*) AS mismatched_rows
FROM customers
WHERE display_name IS DISTINCT FROM full_name;
~~~

Nếu có quy tắc chuẩn hóa khác nhau, không so sánh trực tiếp hai cột. Hãy dùng biểu thức chuyển đổi đúng:

~~~sql
SELECT count(*) AS mismatched_rows
FROM customers
WHERE display_name IS DISTINCT FROM normalize_name(full_name);
~~~

Ngoài row count, nên kiểm tra:

- NULL count và tỷ lệ dữ liệu thiếu.
- Giá trị ngoài miền hợp lệ.
- Độ dài hoặc encoding.
- Duplicate key và uniqueness.
- Referential integrity.
- Tổng hợp theo partition/tenant/region.
- Các record mới được ghi trong lúc backfill.
- Kết quả đọc từ ứng dụng trên dữ liệu mới.

Có thể dùng sampling để kiểm tra sâu, nhưng sampling không thay thế các invariant cần được xác minh đầy đủ. Với dữ liệu tài chính hoặc quyền truy cập, nên kiểm tra toàn bộ các điều kiện quan trọng.

## 8. Chuyển read path theo từng bước

Sau khi dữ liệu mới đầy đủ và writer cũ đã được kiểm soát, có thể chuyển ứng dụng sang đọc cấu trúc mới.

Một trình tự phổ biến:

1. Bridge version đọc field cũ, dual-write old và new.
2. Backfill dữ liệu lịch sử.
3. Kiểm tra mismatch và dữ liệu mới phát sinh.
4. Chuyển read path sang field mới trong một cohort nhỏ.
5. So sánh kết quả đọc cũ và mới (shadow read) trong thời gian giới hạn.
6. Mở rộng cohort khi kết quả khớp.
7. Giữ fallback hoặc dual-read trong rollback window nếu còn cần.
8. Sau khi ổn định, ngừng đọc field cũ.

Shadow read cần tránh nhân đôi side effect. Chỉ chạy hai truy vấn đọc hoặc tính kết quả so sánh; không thực hiện hai giao dịch ghi.

Nếu fallback từ field mới sang field cũ, cần metric để biết fallback xảy ra bao nhiêu lần. Tỷ lệ fallback khác 0 kéo dài có thể cho thấy backfill thiếu, writer chưa dual-write hoặc dữ liệu không hợp lệ.

## 9. CONTRACT: loại bỏ cấu trúc cũ khi đã an toàn

Contract là giai đoạn xóa những thành phần cũ không còn được sử dụng.

Chỉ thực hiện khi:

- Không còn Pod/worker/client được hỗ trợ đọc hoặc ghi field cũ.
- Không còn query, report, ETL, CDC hoặc job phụ thuộc.
- Backfill và validation đã đạt.
- Read path mới ổn định qua cửa sổ quan sát.
- Rollback window đã kết thúc hoặc có kế hoạch phục hồi dữ liệu rõ ràng.
- Các region đã đạt schema compatibility target.
- Owner và kế hoạch cleanup đã được phê duyệt.

Ví dụ bỏ cột cũ:

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

Đây là thao tác có thể phá vỡ rollback về version còn đọc `full_name`. Không chạy chỉ vì version mới đã nhận 100% traffic; cần tính đến worker, client cũ, reporting và các region chưa hội tụ.

Sau Contract, nếu cần quay lại version cũ, việc khôi phục có thể đòi hỏi restore backup, tái tạo cột và backfill ngược. Thường an toàn hơn là roll-forward để sửa lỗi nếu schema cũ đã bị loại bỏ và dữ liệu đã thay đổi.

## 10. Ví dụ timeline triển khai hai version cùng tồn tại

Giả sử version 1 dùng `full_name`, version 2 muốn dùng `display_name`.

| Thời điểm | Database | Ứng dụng | Điều kiện |
|---|---|---|---|
| T0 | Chỉ có `full_name` | V1 | Baseline |
| T1 – Expand | Thêm nullable `display_name` | V1 | V1 vẫn chạy bình thường |
| T2 – Bridge | Cả hai cột tồn tại | V1 và bridge V1.5 | Bridge đọc cũ, ghi cả hai |
| T3 – Backfill | Dữ liệu cũ được sao chép sang cột mới | V1 và V1.5 | Old column vẫn là nguồn chuẩn khi V1 còn ghi |
| T4 – Migrate | Dữ liệu được kiểm tra nhất quán | V1.5 và V2 | Không còn writer V1; chuyển đọc sang cột mới |
| T5 – Observe | Cả hai cột vẫn tồn tại | V2 | Read path mới ổn định, rollback window |
| T6 – Contract | Bỏ cột cũ | V2 | Không còn consumer cũ, contract được duyệt |

Timeline này minh họa cách giữ tương thích trong lúc Rolling Update thay Pod. Nếu có nhiều writer như API, worker và batch job, tất cả phải được đưa vào compatibility matrix; không thể chỉ xác nhận Deployment chính đã cập nhật.

## 11. Ví dụ migration version hóa trong Kubernetes

Không nên để mọi Pod ứng dụng tự chạy migration khi khởi động. Trong Rolling Update, nhiều Pod có thể khởi động cùng lúc và cùng thực hiện DDL/backfill, gây tranh chấp hoặc chạy migration lặp.

Một cách tổ chức là dùng migration Job riêng:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: catalog-expand-2026-042
  namespace: production
spec:
  backoffLimit: 3
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/catalog-migrations:2026.042
          command:
            - /app/migrate
            - expand
            - --migration-id
            - customers-display-name-v2
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: catalog-db
                  key: url
~~~

Ví dụ trên chỉ minh họa Job chạy một bước migration. Trong production cần bổ sung service account tối thiểu, network policy, resource limits, secret handling, timeout, logging, metrics và cơ chế lock migration.

### 11.1. Đảm bảo migration chỉ có một runner

Nếu có nhiều pipeline hoặc cluster cùng tác động một database, cần khóa ở tầng database hoặc migration tool để tránh hai runner thực hiện cùng migration đồng thời.

Các lựa chọn:

- Migration framework có bảng version và lock được hỗ trợ.
- PostgreSQL advisory lock với một khóa ổn định theo database/schema.
- Orchestrator chỉ định một runner duy nhất, kèm kiểm tra idempotency và trạng thái migration.
- Leader/lease ở tầng điều phối, kết hợp xác minh trạng thái ở database.

Không chỉ dựa vào tên Job hoặc số replica bằng 1; Job có thể được tạo lại, pipeline có thể retry hoặc hai cluster có thể khởi chạy cùng lúc.

### 11.2. Tách DDL và backfill

DDL nhỏ và backfill dữ liệu lớn có đặc tính vận hành khác nhau. Nên tách thành các bước có thể quan sát:

- Job Expand: thêm cột, index hoặc constraint.
- Application rollout: deploy bridge version.
- Backfill Job: chạy batch có checkpoint.
- Validation Job: kiểm tra invariant.
- Read-switch rollout: bật đọc field mới theo cohort.
- Contract Job: xóa cấu trúc cũ sau khi được duyệt.

Điều này giúp dừng hoặc retry từng phần mà không phải chạy lại toàn bộ migration.

## 12. Xử lý migration ở nhiều region

Với hệ thống đa vùng, xác định database là shared global, primary/replica hay mỗi region có database riêng.

**Một database dùng chung:** migration DDL thường chỉ chạy một lần ở database owner/primary. Ứng dụng ở mọi region cần tương thích với schema mới sau khi thay đổi được replicate hoặc hiển thị theo kiến trúc database.

**Database độc lập theo region:** mỗi region cần migration state riêng. Release orchestrator phải theo dõi schema version và migration result theo region, giống như theo dõi application version.

**Primary/replica hoặc multi-primary:** kiểm tra DDL replication semantics, replication lag và conflict behavior. Không giả định migration ở primary đồng nghĩa tất cả replica đã áp dụng và sẵn sàng đọc ngay lập tức.

Một bảng theo dõi:

| Region | App version | Schema version | Backfill | Replication lag | Gate |
|---|---|---|---|---|---|
| ap-southeast-1 | 2.4.0 | v18 | 100% | 0,4 giây | Pass |
| ap-northeast-1 | 2.3.5 | v18 | 100% | 0,8 giây | App đang rollout |
| eu-west-1 | 2.3.5 | v17 | Chưa chạy | 1,2 giây | Chưa mở wave |

Không mở ứng dụng mới ở region có schema chưa đạt compatibility target. Đồng thời, không contract schema toàn cục nếu còn region hoặc consumer cần cấu trúc cũ.

## 13. Rollback trong từng giai đoạn

Rollback ứng dụng và rollback database là hai việc khác nhau.

| Giai đoạn | Có thể rollback app? | Xử lý schema |
|---|---|---|
| Trước Expand | Có | Schema chưa đổi |
| Sau Expand | Thường có | Giữ cấu trúc additive; version cũ vẫn hoạt động |
| Bridge rollout | Có nếu bridge tương thích | Giữ cả cột cũ và mới |
| Trong Backfill | Thường có nếu old schema vẫn được giữ và old column còn canonical | Dừng job, kiểm tra checkpoint; dữ liệu đã backfill có thể giữ lại |
| Sau chuyển read path | Có điều kiện | Giữ dual-write/fallback trong rollback window |
| Sau ngừng dual-write | Rủi ro tăng | Phải xác minh version cũ không cần dữ liệu mới |
| Sau Contract | Thường không thể chỉ rollback app | Cần restore/recreate schema hoặc roll-forward |

### 13.1. Vì sao database rollback khó hơn application rollback?

Một image cũ có thể được triển khai lại, nhưng dữ liệu đã ghi theo format mới không tự quay về format cũ. Ví dụ version 2 ghi `display_name` với quy tắc mới; nếu version 1 chỉ đọc `full_name`, rollback có thể hiển thị dữ liệu cũ hoặc mất cập nhật.

Trước khi chuyển read path hoặc dừng dual-write, hãy trả lời:

- Version cũ có đọc được mọi dữ liệu mà version mới đã ghi không?
- Có thể chuyển dữ liệu mới về format cũ mà không mất thông tin không?
- Có record nào chỉ tồn tại ở cột/bảng mới không?
- Worker, CDC, report hoặc client cũ có thể đọc schema hiện tại không?
- Cần giữ compatibility window bao lâu?

Không chạy migration down tự động chỉ vì Deployment rollback. Migration down có thể xóa dữ liệu hoặc làm mất thông tin không thể khôi phục.

## 14. Các lỗi migration thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Rename/drop cột ngay trong release | Pod cũ lỗi khi truy vấn | Additive expand, giữ cột cũ qua overlap |
| Backfill một transaction rất lớn | Lock, WAL, replication lag và latency tăng | Batch nhỏ, throttle và checkpoint |
| Backfill trước khi kiểm soát old writers | Dữ liệu mới bị stale do version cũ tiếp tục ghi | Deploy bridge hoặc trigger/CDC trước |
| Dual-write nhưng không có consistency rule | Hai cột lệch giá trị | Quy định nguồn chuẩn, transaction và validation |
| Để mọi Pod chạy migration startup | Nhiều runner cạnh tranh | Job riêng và migration lock |
| Chuyển read path khi chưa validate | Dữ liệu thiếu hoặc sai | Kiểm tra invariant và shadow read |
| Contract ngay sau khi traffic đạt 100% | Worker/client cũ hoặc rollback không còn tương thích | Đợi support/rollback window và inventory consumer |
| Rollback app mà không kiểm tra schema | Version cũ không đọc được dữ liệu mới | Compatibility matrix và rollback rehearsal |
| Chạy DDL không đánh giá lock | Request bị chậm hoặc timeout | Thử nghiệm, lock timeout và kế hoạch vận hành |
| Không theo dõi replication | Region khác chưa nhận schema/data | Gate theo schema version và replication lag |

## 15. Runbook triển khai Expand–Migrate–Contract

**Bước 1 – Khảo sát dependency**

- Liệt kê mọi service, worker, job, report và client đọc/ghi schema.
- Xác định version cũ nhất còn được hỗ trợ.
- Ghi schema version hiện tại và target.
- Định nghĩa compatibility matrix và rollback window.

**Bước 2 – Expand**

- Tạo migration additive.
- Đánh giá lock, thời gian DDL, index và replication.
- Chạy migration bằng runner duy nhất.
- Xác minh code cũ vẫn hoạt động với schema đã expand.

**Bước 3 – Deploy bridge**

- Triển khai code đọc/ghi theo chiến lược tương thích.
- Dùng rollout từng bước.
- Xác minh old/new writer và worker cùng hoạt động.
- Theo dõi lỗi query, constraint và metrics.

**Bước 4 – Migrate dữ liệu**

- Chạy backfill theo batch.
- Lưu checkpoint sau commit.
- Điều tiết tốc độ theo DB load và replication lag.
- Có thể pause/resume job an toàn.
- Kiểm tra dữ liệu phát sinh đồng thời.

**Bước 5 – Validate và chuyển read path**

- Kiểm tra NULL, mismatch, constraint và business invariants.
- Chạy shadow read hoặc so sánh kết quả.
- Mở read path mới theo cohort.
- Theo dõi fallback và lỗi trong cửa sổ quan sát.

**Bước 6 – Contract**

- Xác minh không còn reader/writer cũ.
- Xác minh worker, report, CDC và region đã hội tụ.
- Hết rollback/support window liên quan.
- Dừng dual-write và gỡ compatibility layer.
- Xóa cột/bảng/index cũ bằng migration riêng có kế hoạch.
- Lưu artifact, backup và migration history theo policy.

**Bước 7 – Đóng migration**

- Xác minh ứng dụng và dữ liệu sau contract.
- Cập nhật schema inventory.
- Đóng migration ID và lưu kết quả.
- Ghi lại mọi exception còn hiệu lực.

## 16. Bài thực hành: đổi tên cột mà không downtime

Thực hiện trong lab hoặc staging với PostgreSQL và một ứng dụng có hai version.

**Bước 1 – Chuẩn bị**

- Tạo bảng `customers` có `full_name`.
- Deploy version 1 chỉ đọc/ghi cột cũ.
- Tạo dữ liệu mẫu gồm NULL, Unicode và chuỗi dài.
- Ghi baseline query latency và row count.

**Bước 2 – Expand**

- Thêm `display_name` nullable.
- Tạo index nếu có query cần dùng.
- Xác minh version 1 vẫn hoạt động.
- Ghi schema migration ID.

**Bước 3 – Deploy bridge**

- Deploy bridge version hỗ trợ hai cột.
- Trong thời gian version 1 còn chạy, giữ `full_name` là nguồn chuẩn để đọc.
- Bridge ghi cả hai cột trong transaction.
- Xác minh request từ cả hai version không lỗi.

**Bước 4 – Backfill**

- Chạy batch 1.000 row hoặc kích thước phù hợp lab.
- Lưu checkpoint sau mỗi batch.
- Dừng job giữa chừng rồi chạy lại để kiểm tra idempotency.
- Theo dõi lock, latency và số row còn thiếu.

**Bước 5 – Validate và chuyển đọc**

- So sánh `display_name` với kết quả chuẩn hóa từ `full_name`.
- Xác nhận không còn writer version 1.
- Bật read path mới cho một cohort.
- Chạy shadow read và so sánh kết quả.
- Mở rộng khi guardrail đạt.

**Bước 6 – Rollback rehearsal**

- Trong khi cả hai cột còn tồn tại, rollback ứng dụng về bridge hoặc version 1.
- Kiểm tra version cũ đọc được dữ liệu đã ghi.
- Xác nhận không mất cập nhật.
- Không chạy contract migration trong bài thử rollback.

**Bước 7 – Contract**

- Chỉ sau khi hoàn tất cửa sổ hỗ trợ/rollback, dừng dual-write.
- Xác nhận không còn query phụ thuộc `full_name`.
- Xóa cột cũ trong một migration riêng.
- Kiểm tra ứng dụng, worker và report sau contract.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Schema | Version trước/sau Expand và Contract |
| Compatibility | Version app/worker có thể chạy đồng thời |
| Expand | DDL, lock time và kết quả |
| Bridge | Read source, write behavior và version |
| Backfill | Batch size, checkpoint, số row và tốc độ |
| Validation | Missing, mismatch, constraint và business checks |
| Read switch | Cohort, thời gian, fallback và metrics |
| Rollback | Version đích, schema compatibility và dữ liệu |
| Contract | Consumer cũ đã được loại bỏ và thời điểm |
| Kết luận | Pass / Fail / Inconclusive và rủi ro còn lại |

## 17. Tiêu chí hoàn thành

Một migration hỗ trợ hai phiên bản đồng thời được xem là có kiểm soát khi nhóm vận hành chứng minh được:

- Đã lập compatibility matrix cho ứng dụng, worker, client, event và schema.
- Expand chỉ thêm cấu trúc tương thích; code cũ vẫn hoạt động.
- Migration được chạy có kiểm soát, không bị nhiều Pod/pipeline thực hiện đồng thời.
- Bridge version có quy tắc read/write rõ ràng và không làm lệch dữ liệu.
- Backfill theo batch, idempotent, có checkpoint và có thể pause/resume.
- Replication lag, lock, WAL, database load và lỗi được theo dõi.
- Dữ liệu được validate bằng invariant trước khi chuyển read path.
- Rollback window vẫn giữ đủ schema và dữ liệu cho version cũ.
- Contract chỉ diễn ra khi không còn consumer cũ và đã hết cửa sổ hỗ trợ phù hợp.
- Có báo cáo migration, release ID, schema version và bằng chứng sau triển khai.

Expand–Migrate–Contract cho phép code và schema thay đổi theo các bước tương thích. Trong thời gian version cũ và mới cùng chạy, cấu trúc cũ cần được giữ đủ lâu, dữ liệu cần được chuyển có checkpoint và mọi lần chuyển read/write phải có bằng chứng. Chỉ loại bỏ schema cũ sau khi các consumer đã rời đi và rollback không còn phụ thuộc vào nó.
