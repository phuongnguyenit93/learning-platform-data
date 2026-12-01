# Thực hiện thay đổi schema theo expand-migrate-contract

Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, thay đổi database schema thường diễn ra cùng lúc với thay đổi ứng dụng. Nếu deploy binary mới trước khi schema sẵn sàng, ứng dụng có thể lỗi; nếu đổi schema trước khi mọi binary cũ ngừng sử dụng schema cũ, phiên bản đang phục vụ có thể lỗi hoặc ghi sai dữ liệu. Một lần đổi tên/xóa column đơn giản trên migration file vì vậy có thể biến thành downtime hoặc incident production.

Mô hình **expand-migrate-contract** chia thay đổi thành các bước tương thích có thể triển khai độc lập. Trước tiên mở rộng schema để old và new code cùng tồn tại; tiếp theo chuyển đổi/backfill dữ liệu và chuyển ứng dụng sang cấu trúc mới; cuối cùng chỉ loại bỏ cấu trúc cũ khi không còn binary, worker, consumer, job hay quy trình rollback nào cần nó. Mục tiêu là tạo một khoảng thời gian mà các phiên bản có thể chạy đồng thời, từ đó dùng Rolling Update, Blue-Green hoặc Canary với rủi ro thấp hơn.

Bài capstone này xây dựng một release end-to-end cho Orders API: đổi tên cột `orders.total_cents` thành `orders.amount_minor` nhưng giữ nguyên ý nghĩa “đơn vị tiền nhỏ nhất”. Người học thiết kế compatibility matrix, thêm schema mới, phát hành bridge version dual-write, backfill theo batch, xác minh dữ liệu, chuyển read path, ngừng ghi cột cũ, contract schema, theo dõi rollout trên Kubernetes và chuẩn bị rollback ở từng checkpoint.

## 1. Bài toán và mục tiêu capstone

### 1.1. Trạng thái ban đầu

Orders API hiện có schema:

```sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_cents  BIGINT NOT NULL,
    currency     CHAR(3) NOT NULL,
    status       VARCHAR(24) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Phiên bản `orders-api:v1` đọc và ghi `total_cents`. Phiên bản mới cần dùng tên `amount_minor` để diễn đạt rằng giá trị là đơn vị tiền nhỏ nhất của currency, không nhất thiết là cent đối với mọi loại tiền. Trong capstone này, giá trị số và semantics không đổi; chỉ đổi tên column và tên field trong code/API nội bộ.

Giả định vận hành:

- API và background worker có thể chạy nhiều replica.
- Kubernetes Deployment dùng Rolling Update.
- Database là PostgreSQL hoặc hệ quản trị có transaction/DDL semantics tương đương; câu lệnh cụ thể phải điều chỉnh theo engine.
- Bảng orders có thể lớn, vì vậy backfill cần chia batch và có thể resume.
- Có một khoảng thời gian old và new application version cùng chạy trong quá trình rollout.
- Không được làm mất hoặc thay đổi giá trị tiền.

### 1.2. Kết quả cần đạt

Sau capstone, người học có thể:

1. Giải thích vì sao rename/drop column trực tiếp không tương thích với rolling deployment.
2. Thiết kế schema mở rộng để old/new code cùng hoạt động.
3. Viết bridge version đọc cấu trúc cũ và dual-write hai column.
4. Chạy backfill idempotent theo batch, có checkpoint và rate limit.
5. Đo và xác minh dữ liệu cũ/mới nhất quán trước khi đổi read path.
6. Chuyển read path sang column mới mà vẫn giữ khả năng rollback ứng dụng.
7. Chỉ contract khi mọi consumer cũ đã ngừng sử dụng column cũ.
8. Kết hợp health check, observability, traffic rollout và rollback trên Kubernetes/cloud.

## 2. Vì sao đổi schema trực tiếp nguy hiểm?

Giả sử chạy ngay:

```sql
ALTER TABLE orders RENAME COLUMN total_cents TO amount_minor;
```

Sau câu lệnh này, `orders-api:v1` vẫn truy vấn `total_cents` và sẽ lỗi. Nếu rollout còn Pod v1, một phần traffic có thể thất bại. Nếu đổi binary v2 trước, v2 lại lỗi khi column mới chưa tồn tại. Với Rolling Update, cả hai thứ tự đều tạo ra một thời điểm có một phiên bản không tương thích với schema.

Một migration destructive tương tự là:

```sql
ALTER TABLE orders DROP COLUMN total_cents;
```

Khi column bị xóa, rollback binary về v1 không khôi phục column hay dữ liệu đã xóa. `kubectl rollout undo` chỉ phục hồi Pod template, không hoàn tác database migration.

### 2.1. Compatibility matrix

Trước khi triển khai, lập ma trận giữa application version và schema version:

| Application | Schema cũ chỉ có `total_cents` | Schema mở rộng có cả hai | Schema contract chỉ có `amount_minor` |
|---|---:|---:|---:|
| v1: chỉ đọc/ghi `total_cents` | Pass | Pass | Fail |
| v2: bridge dual-write, đọc `total_cents` | Fail vì column mới chưa tồn tại để ghi | Pass | Fail vì vẫn ghi cột cũ |
| v3: đọc `amount_minor`, vẫn dual-write cột cũ | Fail vì column mới chưa tồn tại | Pass | Fail vì vẫn ghi cột cũ |
| v4: chỉ đọc/ghi `amount_minor` | Fail vì column mới chưa tồn tại | Pass | Pass |

Ma trận là hợp đồng triển khai. Mỗi lần đổi schema hoặc binary phải xác định rõ tổ hợp nào được phép tồn tại đồng thời. Nếu không có giai đoạn schema tương thích, không được giả định Rolling Update/Canary sẽ an toàn.

## 3. Ba pha expand-migrate-contract

```mermaid
flowchart TD
    A[Schema cũ: total_cents] --> B[EXPAND: thêm amount_minor nullable]
    B --> C[Deploy bridge: dual-write, đọc tương thích]
    C --> D[MIGRATE: backfill theo batch]
    D --> E[Validate: null, mismatch, aggregate, sample]
    E --> F[Switch read path sang amount_minor]
    F --> G[Stop old writers, theo dõi rollback window]
    G --> H[CONTRACT: bỏ code cũ và drop total_cents]
    H --> I[Schema mới: amount_minor]
```

| Pha | Schema | Ứng dụng | Điều kiện kết thúc |
|---|---|---|---|
| Expand | Thêm cấu trúc mới, giữ nguyên cấu trúc cũ | Deploy code tương thích old/new | Old và bridge version cùng chạy không lỗi |
| Migrate | Hai cấu trúc cùng tồn tại | Dual-write, backfill, validate, chuyển read path | Dữ liệu mới đầy đủ và không còn consumer phụ thuộc cũ sau cutover |
| Contract | Loại cấu trúc cũ sau khi hết phụ thuộc | Chỉ code mới còn hoạt động | Không còn binary/query/job cần schema cũ; rollback plan đã chuyển sang forward recovery |

Ba pha có thể trải qua nhiều release. Không nhất thiết phải thêm column, backfill, switch read và drop column trong cùng một deployment. Tách chúng giúp mỗi bước có thể quan sát, dừng và phục hồi độc lập.

## 4. Pha Expand: mở rộng schema nhưng giữ tương thích

### 4.1. Thêm column mới trước khi deploy code mới

Với PostgreSQL, thêm nullable column không có default thường là thao tác metadata nhanh trên các phiên bản hiện đại, nhưng vẫn cần lock để cập nhật catalog và có thể chờ transaction dài. Luôn kiểm tra phiên bản database, lock timeout và hành vi của managed service.

```sql
-- Migration E001: expand
SET lock_timeout = '3s';

ALTER TABLE orders
    ADD COLUMN amount_minor BIGINT NULL;
```

Không xóa hoặc rename `total_cents` ở pha này. Old version vẫn đọc/ghi column cũ. Column mới nullable để row cũ chưa backfill vẫn hợp lệ.

Nếu cần index cho query mới, tạo index theo khả năng online của database. Với PostgreSQL, `CREATE INDEX CONCURRENTLY` không được chạy bên trong transaction block thông thường; migration tool phải hỗ trợ cách chạy riêng và xử lý trạng thái index invalid khi thất bại.

```sql
CREATE INDEX CONCURRENTLY IF NOT EXISTS
    idx_orders_amount_minor
ON orders (amount_minor);
```

Không thêm `NOT NULL` ngay khi column mới còn trống. Ràng buộc này chỉ được áp dụng sau backfill và validation.

### 4.2. Kiểm tra schema sau Expand

```sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_name = 'orders'
  AND column_name IN ('total_cents', 'amount_minor')
ORDER BY column_name;
```

Gate Expand chỉ pass khi:

- Cả hai column tồn tại với kiểu dữ liệu dự kiến.
- `total_cents` và constraint cũ chưa bị thay đổi.
- Old application version vẫn chạy được.
- DDL không gây lock kéo dài hoặc latency spike ngoài ngưỡng.
- Backup/restore và migration record được lưu.

### 4.3. Không để schema mới xuất hiện trước code có thể xử lý nó?

Schema additive thường an toàn với old code nếu old code không dùng `SELECT *` để deserialize vào cấu trúc cứng, không phụ thuộc số cột cố định và không có trigger/view gây thay đổi semantics. Kiểm tra ORM mapping, stored procedure, view, ETL, report, admin tool và query raw trước khi coi việc thêm column là tương thích.

## 5. Deploy bridge version: tương thích hai schema

Bridge version là phiên bản trung gian cho phép chuyển đổi an toàn. Nó phải chạy được khi column mới chưa có dữ liệu và duy trì tính nhất quán giữa hai column.

### 5.1. Quy tắc read/write của bridge

Trong giai đoạn đầu:

- Read path vẫn lấy `total_cents` làm nguồn chính.
- Mỗi write transaction cập nhật đồng thời `total_cents` và `amount_minor`.
- Nếu đọc `amount_minor` để so sánh, không được coi giá trị NULL là 0.
- Không để hai giá trị được tính độc lập từ hai nguồn khác nhau.
- Dual-write phải nằm trong cùng transaction database nếu cả hai column cùng database.

Ví dụ SQL:

```sql
INSERT INTO orders (
    id, customer_id, total_cents, amount_minor, currency, status
)
VALUES (
    :id, :customer_id, :amount_minor, :amount_minor, :currency, :status
);

UPDATE orders
SET total_cents = :amount_minor,
    amount_minor = :amount_minor,
    updated_at = now()
WHERE id = :id;
```

Không triển khai dual-write bằng hai transaction độc lập hoặc hai lời gọi service không có atomicity. Nếu ghi column cũ thành công nhưng ghi column mới thất bại, dữ liệu sẽ lệch. Với hai database khác nhau, cần outbox/CDC hoặc một quy trình đồng bộ có khả năng retry và reconciliation; không giả định distributed transaction tự tồn tại.

### 5.2. Pseudocode bridge application

```typescript
type OrderRow = {
  total_cents: bigint;
  amount_minor: bigint | null;
};

async function createOrder(input: CreateOrderInput) {
  const amountMinor = input.amountMinor;

  return db.transaction(async (tx) => {
    return tx.orders.insert({
      id: input.id,
      customer_id: input.customerId,
      total_cents: amountMinor,
      amount_minor: amountMinor,
      currency: input.currency,
      status: "pending"
    });
  });
}

function readAmount(row: OrderRow): bigint {
  // Trong bridge release, column cũ vẫn là nguồn authoritative.
  return row.total_cents;
}
```

Đoạn code minh họa semantics. Cần dùng transaction API, bigint serialization và error handling đúng với ngôn ngữ/framework của dịch vụ. Tránh chuyển số tiền qua JavaScript `number` nếu giá trị có thể vượt giới hạn integer chính xác; dùng integer/bigint hoặc decimal type phù hợp.

### 5.3. Rolling Update bridge version

Trong lúc v1 và bridge v2 cùng tồn tại, v1 chỉ ghi `total_cents`, bridge v2 ghi cả hai. Vì vậy **chưa được chạy backfill cuối cùng** trong khi còn v1 writer hoạt động: v1 có thể cập nhật `total_cents` sau khi row đã được backfill, làm `amount_minor` cũ hơn.

Trình tự an toàn:

1. Expand schema.
2. Deploy bridge v2 bằng Rolling Update.
3. Chờ tất cả API Pod v1 biến mất và v2 Available.
4. Kiểm tra worker, CronJob, admin tool và consumer cũng đã chuyển sang code dual-write.
5. Xác minh không còn writer chỉ ghi column cũ.
6. Sau đó mới bắt đầu backfill.

Nếu không thể loại bỏ old writer ngay, cần cơ chế đồng bộ trong database như trigger/CDC hoặc một reconciliation liên tục được thiết kế rõ ràng. Không chạy backfill một lần rồi giả định dữ liệu sẽ không bị ghi lệch.

## 6. Pha Migrate: backfill dữ liệu an toàn theo batch

### 6.1. Nguyên tắc backfill

Backfill phải:

- Idempotent: chạy lại không làm thay đổi kết quả đúng.
- Có batch size giới hạn để tránh transaction/lock quá lớn.
- Có checkpoint để resume sau restart.
- Có rate limit/throttle để không làm cạn I/O hoặc ảnh hưởng traffic.
- Có metric tiến độ, số row xử lý, số row lỗi và thời gian mỗi batch.
- Không ghi đè dữ liệu mới hơn do application dual-write tạo ra.
- Có thể pause/resume mà không cần reset toàn bộ migration.

Với capstone, `amount_minor` là bản sao cùng giá trị của `total_cents`. Câu lệnh backfill chỉ cập nhật row mới chưa có giá trị:

```sql
-- Ví dụ một batch theo khoảng primary key
UPDATE orders
SET amount_minor = total_cents
WHERE id > :last_id
  AND id <= :batch_end_id
  AND amount_minor IS NULL;
```

Điều kiện `amount_minor IS NULL` giúp không ghi đè giá trị đã được bridge application dual-write. Mỗi batch commit riêng. Checkpoint `last_id` chỉ được cập nhật sau khi batch commit thành công.

### 6.2. Tránh OFFSET cho bảng lớn

Phân trang bằng `OFFSET` có thể ngày càng tốn kém khi offset tăng và dễ bỏ sót/đếm lặp nếu tập dữ liệu thay đổi. Ưu tiên keyset/range theo primary key ổn định hoặc chiến lược partition phù hợp.

Ví dụ chọn batch tiếp theo:

```sql
SELECT id
FROM orders
WHERE id > :last_id
ORDER BY id
LIMIT :batch_size;
```

Sau khi lấy được `batch_end_id`, chạy update trong transaction riêng. Nếu có nhiều migration worker, cần lock/lease để tránh cùng xử lý một range; hoặc chia range tường minh cho từng worker.

### 6.3. Pseudocode backfill worker

```python
while True:
    rows = db.fetch_all(
        """
        SELECT id
        FROM orders
        WHERE id > :last_id
        ORDER BY id
        LIMIT :batch_size
        """,
        last_id=checkpoint.last_id,
        batch_size=1000,
    )

    if not rows:
        break

    batch_end_id = rows[-1].id

    with db.transaction() as tx:
        updated = tx.execute(
            """
            UPDATE orders
            SET amount_minor = total_cents
            WHERE id > :last_id
              AND id <= :batch_end_id
              AND amount_minor IS NULL
            """,
            last_id=checkpoint.last_id,
            batch_end_id=batch_end_id,
        )
        tx.save_checkpoint("orders-amount-minor-v1", batch_end_id)

    metrics.backfill_rows.add(updated.rowcount)
    checkpoint.last_id = batch_end_id
    rate_limiter.wait_if_needed()
```

Đây là pseudocode; truy vấn `SELECT` cần trả về `MAX(id)` của batch thực tế, không chỉ một row đầu tiên. Checkpoint và update phải commit atomically hoặc có cơ chế resume an toàn. Nếu process chết sau update nhưng trước checkpoint, chạy lại batch phải an toàn nhờ điều kiện idempotent. Nếu checkpoint commit trước update, có thể bỏ sót dữ liệu; không được sắp thứ tự như vậy.

Một cách SQL đầy đủ hơn để lấy biên batch:

```sql
SELECT MAX(id) AS batch_end_id
FROM (
    SELECT id
    FROM orders
    WHERE id > :last_id
    ORDER BY id
    LIMIT :batch_size
) AS next_batch;
```

Nếu `batch_end_id` là NULL, không còn row trong phạm vi scan. Worker cần ghi trạng thái `BACKFILL_COMPLETE` nhưng vẫn phải chạy validation và reconciliation trước khi coi pha Migrate hoàn tất.

### 6.4. Kiểm soát tải trong backfill

Theo dõi:

- Batch duration và rows/second.
- Database CPU, IOPS, buffer/cache hit và replication lag.
- Lock wait, deadlock, long-running transaction.
- API p95/p99 latency và error rate.
- Connection pool usage và queue depth.
- WAL generation/replica apply lag nếu dùng replication.

Giảm batch size hoặc tốc độ khi database saturation hoặc API latency vượt ngưỡng. Pause backfill khi replication lag, lock wait hoặc error budget chạm hard threshold. Không tăng worker song song chỉ để hoàn tất nhanh nếu database đã bão hòa.

## 7. Validation: chứng minh dữ liệu mới đúng

Không chuyển read path chỉ vì backfill job báo hoàn tất. Cần kiểm tra tính đầy đủ và tính đúng.

### 7.1. Kiểm tra NULL và mismatch

```sql
SELECT
    COUNT(*) FILTER (WHERE amount_minor IS NULL) AS missing_new_value,
    COUNT(*) FILTER (
        WHERE amount_minor IS DISTINCT FROM total_cents
    ) AS mismatched_values,
    COUNT(*) AS total_rows
FROM orders;
```

Kết quả kỳ vọng: `missing_new_value = 0`, `mismatched_values = 0`. Với bảng rất lớn, truy vấn full scan có thể nặng; chạy trên replica phù hợp, theo partition hoặc theo range, đồng thời đo tác động. Có thể dùng sampled validation trong lúc chạy nhưng cần phép kiểm tra đầy đủ hoặc bằng chứng tương đương trước contract.

### 7.2. Kiểm tra aggregate và business invariant

```sql
SELECT
    currency,
    COUNT(*) AS order_count,
    SUM(total_cents) AS old_total,
    SUM(amount_minor) AS new_total
FROM orders
GROUP BY currency
ORDER BY currency;
```

So sánh aggregate theo currency, trạng thái, ngày hoặc partition. Kiểm tra các invariant như tổng đơn hàng, số lượng đơn, giá trị âm/ngoài miền, null và duplicate. Vì capstone giữ nguyên đơn vị tiền nhỏ nhất, `old_total` và `new_total` phải bằng nhau theo từng currency.

### 7.3. Shadow read và mismatch telemetry

Trước khi đổi read path, bridge version có thể đọc cả hai column và tiếp tục trả kết quả từ column cũ, đồng thời ghi metric khi hai giá trị khác nhau:

```typescript
const legacyValue = row.total_cents;
const newValue = row.amount_minor;

if (newValue === null || newValue !== legacyValue) {
  metrics.schemaValueMismatch.increment({
    table: "orders",
    field: "amount_minor"
  });
}

return legacyValue; // Chưa switch source of truth ở bước này.
```

Không log toàn bộ record hoặc thông tin khách hàng khi mismatch. Ghi order ID đã hash/tokenize hoặc partition/range và trace ID theo chính sách dữ liệu để điều tra. Đặt alert khi mismatch count lớn hơn 0 sau khi backfill được đánh dấu hoàn tất.

### 7.4. Gate validation

Chỉ chuyển sang read path mới khi:

- Backfill đã quét toàn bộ phạm vi dữ liệu mục tiêu.
- Không còn row thiếu `amount_minor`.
- Không có mismatch chưa được giải thích.
- Aggregate và business invariant khớp.
- Replication lag ở mức cho phép.
- Shadow read chạy đủ thời gian và đủ mẫu.
- Không còn old writer chỉ ghi `total_cents`.

## 8. Chuyển read path sang schema mới

Sau validation, phát hành version v3 đọc `amount_minor` làm nguồn chính. Trong giai đoạn giữ khả năng rollback ứng dụng, v3 vẫn dual-write cả hai column:

```typescript
function readAmount(row: OrderRow): bigint {
  if (row.amount_minor === null) {
    throw new Error("amount_minor missing after migration gate");
  }
  return row.amount_minor;
}

async function updateOrderAmount(id: bigint, amountMinor: bigint) {
  await db.transaction(async (tx) => {
    await tx.orders.update(id, {
      amount_minor: amountMinor,
      total_cents: amountMinor,
      updated_at: new Date()
    });
  });
}
```

Ở đây column mới trở thành read source of truth, nhưng old column vẫn được cập nhật để binary cũ có thể chạy lại trong rollback window. Giữ dual-write thêm một thời gian có chủ đích; đừng bỏ old column ngay sau khi lần đầu switch read.

### 8.1. Canary hoặc Rolling Update cho read switch

Vì schema đã mở rộng và cả hai column cùng tồn tại, có thể dùng Canary để mở dần v3 hoặc Rolling Update nếu các điều kiện tương thích đã được chứng minh. Theo dõi:

- Error rate/timeout theo executed version.
- p95/p99 latency và database query plan.
- Mismatch giữa read result mới và shadow result cũ.
- Tỷ lệ row thiếu giá trị mới.
- Transaction rollback, deadlock và connection pool.
- Business outcome: order total, invoice, refund và reconciliation.

Không dùng một metric toàn service để promote nếu một route hoặc caller group quan trọng đang có mismatch. Khi Canary gặp lỗi, giảm weight/rollback binary về bridge v2; schema mở rộng vẫn được giữ nên không cần drop column hay restore database chỉ để quay lại ứng dụng bridge.

## 9. Pha Contract: loại bỏ cấu trúc cũ đúng thời điểm

Contract là bước phá vỡ tương thích có chủ đích. Chỉ thực hiện khi không còn thành phần nào cần `total_cents`.

### 9.1. Điều kiện trước Contract

- Mọi API Pod, worker, CronJob, consumer và admin tool đã dùng `amount_minor`.
- Không còn query, view, stored procedure, report, ETL hoặc dashboard tham chiếu `total_cents`.
- Không còn binary cần rollback về version chỉ đọc/ghi `total_cents`.
- Dual-write đã được tắt theo release riêng và đã quan sát ổn định.
- Database audit/query telemetry không còn truy cập column cũ trong cửa sổ quan sát đủ dài.
- Backup/PITR và restore plan được xác nhận.
- Consumer/event schema đã được chuyển nếu tên field được phát ra ngoài database.
- Owner chấp nhận rằng rollback sau contract cần forward migration/restore, không chỉ đổi image.

### 9.2. Ngừng dual-write trước khi drop column

Phát hành v4 chỉ đọc/ghi `amount_minor`. Trong giai đoạn này, `total_cents` vẫn tồn tại nhưng không còn được ứng dụng cập nhật. Quan sát thêm một rollback window. Nếu v4 có lỗi, có thể quay về v3 vì v3 đọc `amount_minor`; không quay trực tiếp về bridge v2/v1 đọc `total_cents` sau khi v4 đã ghi dữ liệu mới, trừ khi đã chạy và xác minh reverse-sync từ `amount_minor` sang `total_cents`.

Khi đã hết rollback window và xác nhận không còn phụ thuộc, chạy migration Contract:

```sql
-- Migration C001: contract
SET lock_timeout = '3s';

ALTER TABLE orders
    DROP COLUMN total_cents;
```

DDL có thể cần lock và tác động đến table phụ thuộc; kiểm tra view, trigger, generated column, index, stored procedure và query trước khi chạy. Với PostgreSQL, `DROP COLUMN` thường thay đổi metadata nhưng có thể chờ lock; không coi là luôn tức thời trong mọi tình huống.

Nếu cần đặt `amount_minor NOT NULL`, làm sau khi đã xác minh không còn NULL và theo cách phù hợp engine. Với PostgreSQL có thể dùng constraint `CHECK (amount_minor IS NOT NULL) NOT VALID`, validate constraint rồi set `NOT NULL` tùy phiên bản và kế hoạch lock; phải rehearsal trên schema gần production.

### 9.3. Contract là ranh giới rollback

Sau khi drop `total_cents`, v1/v2/v3 không còn tương thích. Không dùng `kubectl rollout undo` về các image cũ. Rollback lúc này cần một trong các phương án:

- Roll-forward hotfix tương thích schema mới.
- Khôi phục column cũ và backfill ngược từ `amount_minor` nếu semantics còn tương đương.
- Restore snapshot/PITR nếu dữ liệu/schema bị hỏng và RPO cho phép.

Với thay đổi chỉ đổi tên và giữ nguyên semantics như capstone, có thể tái tạo `total_cents` từ `amount_minor`; nhưng nếu migration thực tế thay đổi precision, currency semantics hoặc làm mất thông tin, phép chuyển ngược có thể không an toàn.

## 10. API và event schema cũng cần expand-migrate-contract

Database không phải ranh giới duy nhất. Nếu API response hoặc event message đổi `totalCents` thành `amountMinor`, consumer cũ có thể lỗi dù database migration đúng.

### 10.1. API response

Một cách tương thích là thêm field mới trong khi giữ field cũ:

```json
{
  "orderId": "ord-123",
  "totalCents": 12500,
  "amountMinor": 12500,
  "currency": "USD"
}
```

Trong giai đoạn migrate, consumer mới đọc `amountMinor` nhưng server vẫn phát cả hai field. Theo dõi consumer version/usage nếu gateway hoặc client telemetry hỗ trợ. Contract field cũ sau khi client đã chuyển và hết deprecation window.

### 10.2. Event/message

Với event, thêm field mới và giữ field cũ trong schema version tương thích. Nếu consumer cũ không bỏ qua unknown field hoặc producer mới đổi semantics, dùng versioned topic/schema hoặc consumer-first rollout. Có thể cần:

1. Deploy consumer hiểu cả schema cũ và mới.
2. Bật producer phát cả field cũ/mới hoặc publish schema version mới.
3. Migrate consumer group và replay test.
4. Xác nhận không còn consumer cũ.
5. Ngừng field/topic cũ trong contract release.

Không xóa message cũ khỏi queue chỉ để hoàn tất migration. Message tồn đọng có thể được replay sau cutover; consumer mới phải xử lý được hoặc có kế hoạch transform.

## 11. Kubernetes rollout và migration orchestration

### 11.1. Deployment bridge version

Ví dụ Rolling Update cho bridge v2:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
        version: bridge-v2
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:v2.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

`maxUnavailable: 0` yêu cầu giữ đủ số Pod Available trong rollout; `maxSurge: 1` cho phép thêm một Pod tạm thời. Cần capacity headroom cho surge và kiểm tra scheduler/quota. Readiness phải đại diện khả năng phục vụ request; startup probe bảo vệ ứng dụng khởi động chậm. Không dùng liveness để kiểm tra mọi dependency bên ngoài.

### 11.2. Backfill chạy bằng Job riêng

Không chạy backfill lớn trong init container của mọi API Pod. Tạo Job hoặc workflow riêng để kiểm soát concurrency, checkpoint, retry, resource limit và quyền database. Ví dụ khái niệm:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-amount-minor-backfill
  namespace: production
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 21600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: backfill
          image: registry.example.com/orders-migrator:v1.2.0
          args:
            - backfill
            - --table=orders
            - --source=total_cents
            - --target=amount_minor
            - --batch-size=1000
            - --checkpoint=orders-amount-minor-v1
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

Job minh họa cần bổ sung Secret/Workload Identity, database lock, structured logging, metric, retry policy và quyền chỉ trên database/schema cần thiết. Job phải idempotent và có thể resume từ checkpoint; `backoffLimit` không thay thế logic retry an toàn.

### 11.3. Thứ tự trong pipeline/GitOps

Một release pipeline có thể chia stage:

| Stage | Artifact/action | Gate |
|---|---|---|
| E1 Expand | Apply additive DDL | Cả hai column tồn tại; old app smoke pass |
| E2 Bridge | Deploy bridge v2 | Không còn old writer; v2 dual-write thành công |
| M1 Backfill | Start migration Job | Batch progress, DB load và error trong ngưỡng |
| M2 Validate | Run reconciliation queries | Null/mismatch = 0; aggregate/invariant pass |
| M3 Switch read | Canary/rollout v3 đọc column mới | Error/latency/mismatch/business gates pass |
| M4 Stop old write | Deploy v4 chỉ ghi column mới | Rollback window được chấp nhận; không còn consumer cũ |
| C1 Contract | Drop old column | Owner approval, dependency scan và backup gate pass |

Không để GitOps tự động apply C1 ngay sau M2. Contract phải là release có approval riêng vì đây là bước phá vỡ khả năng chạy binary cũ.

## 12. Observability và quality gates

### 12.1. Metric theo từng pha

| Nhóm | Metric/tín hiệu | Mục đích |
|---|---|---|
| Schema | Current schema version, migration state, DDL duration | Biết database đang ở pha nào |
| Backfill | Rows scanned/updated, rows/sec, checkpoint, remaining rows | Theo dõi tiến độ và resume |
| Correctness | Null count, mismatch count, checksum/aggregate delta | Chứng minh dữ liệu mới đúng |
| Database health | CPU, IOPS, lock wait, deadlock, replication lag | Bảo vệ database trong backfill |
| Application | Error rate, timeout, p95/p99 theo version | Phát hiện regression khi rollout |
| Dual-write | Write failure, transaction rollback, old/new mismatch | Phát hiện dữ liệu lệch |
| Business | Order total, invoice, refund, reconciliation | Bảo đảm semantics nghiệp vụ |
| Compatibility | Query/consumer usage của field cũ | Xác định thời điểm contract |

### 12.2. Query mẫu kiểm tra mismatch

```sql
SELECT COUNT(*) AS mismatch_count
FROM orders
WHERE amount_minor IS NULL
   OR amount_minor IS DISTINCT FROM total_cents;
```

Nếu bảng quá lớn, chia theo primary key hoặc partition và ghi tiến độ từng range. Không chạy query scan liên tục mỗi vài giây trên production nếu nó gây tải đáng kể.

### 12.3. Gate cho mỗi pha

| Pha | GO | HOLD | ABORT |
|---|---|---|---|
| Expand | DDL hoàn tất, lock trong budget, old app vẫn khỏe | Lock wait hoặc schema propagation chưa xác minh | DDL gây ảnh hưởng vượt ngưỡng hoặc schema sai |
| Bridge | Tất cả writer dual-write; old/new cùng chạy ổn | Còn old writer hoặc mismatch tăng | Dual-write làm lỗi transaction/data corruption |
| Migrate | Backfill tiến triển, DB health ổn | Lag/lock/latency vượt soft threshold | Mismatch bất thường, data corruption hoặc DB saturation nghiêm trọng |
| Switch read | Null/mismatch = 0, shadow-read và business checks pass | Sample chưa đủ hoặc telemetry thiếu | Candidate tạo sai giá trị/transaction lỗi vượt hard gate |
| Contract | Không còn dependency cũ; owner approve | Còn query/consumer cũ hoặc rollback window chưa hết | Không thể chứng minh an toàn khi drop column |

`No data` hoặc metric stale không phải Pass. Nếu không biết còn consumer cũ hay không, chưa được contract.

## 13. Rollback và recovery theo checkpoint

Rollback của expand-migrate-contract thay đổi theo pha. Không có một lệnh undo chung cho cả application và database.

| Điểm đang ở | Có thể làm gì? | Điều cần tránh |
|---|---|---|
| Sau Expand | Dừng release; giữ column mới nullable; chạy old app tiếp | Drop column ngay nếu chưa đánh giá dependency |
| Bridge rollout chưa hoàn tất | Rollback app về v1 nếu schema additive và không có code phụ thuộc column mới | Chạy backfill trong lúc old writer vẫn hoạt động mà không có sync mechanism |
| Bridge đã dual-write, trước backfill | Rollback về bridge/old theo compatibility matrix; giữ schema mở rộng | Xóa dữ liệu mới hoặc drop column vội vàng |
| Backfill đang chạy | Pause Job; checkpoint và kiểm tra batch; resume hoặc giữ schema | Reset checkpoint hoặc chạy migration không idempotent |
| Backfill xong, trước switch read | Giữ read path cũ; điều tra mismatch và chạy reconciliation | Chuyển read path chỉ vì Job exit 0 |
| Switch read v3, vẫn dual-write | Canary rollback về bridge v2 nếu schema mới/cũ còn đồng bộ | Rollback về v1 sau khi đã ngừng đảm bảo old writer compatibility mà chưa kiểm tra |
| v4 chỉ ghi mới, old column còn tồn tại | Có thể rollback về v3 vì v3 đọc column mới; rollback về v2/v1 chỉ sau khi đồng bộ ngược `amount_minor` sang `total_cents` | Giả định old column vẫn nhất quán dù v4 đã ngừng dual-write |
| Sau Contract/drop old column | Roll-forward, recreate/backfill column cũ nếu semantics cho phép hoặc restore backup/PITR | `kubectl rollout undo` về binary tham chiếu column đã drop |

### 13.1. Vì sao dual-write giữ rollback window?

Trong thời gian v3 đọc `amount_minor` nhưng vẫn ghi cả `amount_minor` và `total_cents`, old schema tiếp tục được cập nhật. Nếu v3 gặp regression trong giai đoạn này, có thể quay về bridge version hoặc version đọc cột cũ mà không phải khôi phục snapshot. Sau khi v4 ngừng dual-write, old column trở nên stale: v3 vẫn có thể đọc `amount_minor`, nhưng bridge v2/v1 đọc `total_cents` không còn an toàn cho đến khi dữ liệu được đồng bộ ngược và xác minh lại.

### 13.2. Rollback database cần quyết định riêng

Trước mỗi destructive contract, ghi rõ:

- Schema/data checkpoint và backup ID.
- Binary version cuối cùng còn tương thích.
- Migration ngược có thể chạy hay không.
- Dữ liệu phát sinh sau cutover có thể chuyển ngược không.
- RPO/RTO nếu phải restore.
- Người có quyền quyết định restore hoặc roll-forward.

Nếu migration thay đổi semantics hoặc mất thông tin, roll-forward thường an toàn hơn migration ngược. Không tuyên bố rollback thành công chỉ vì Pod cũ đã Ready.

## 14. Thực hành capstone theo từng bước

### Bước 0 — Chuẩn bị và baseline

1. Chọn staging database có cấu trúc gần production và dữ liệu synthetic/masked.
2. Ghi current schema version, row count, aggregate theo currency và baseline API latency/error rate.
3. Liệt kê mọi reader/writer: API, worker, CronJob, admin, ETL và consumer.
4. Ghi artifact digest của v1, v2, v3 và v4; không dùng tag mutable làm bằng chứng binary.
5. Xác định owner, approver, maintenance/rollback policy và thời gian quan sát.

**Gate 0:** Có baseline, compatibility matrix, backup/restore evidence và dependency inventory.

### Bước 1 — Expand schema

1. Thêm `amount_minor BIGINT NULL`.
2. Xác minh `total_cents` không đổi.
3. Kiểm tra old v1 vẫn chạy query/read/write.
4. Quan sát DDL lock và database latency.

**Gate 1:** Old version hoạt động với schema mở rộng; chưa có dữ liệu nào bị drop/rename.

### Bước 2 — Deploy bridge v2

1. Deploy bridge v2 với Rolling Update, `maxUnavailable: 0` và `maxSurge` phù hợp capacity.
2. Bridge đọc `total_cents`, ghi đồng thời hai column trong cùng transaction.
3. Chờ API, worker và mọi writer hoàn tất rollout.
4. Kiểm tra không còn old writer; xác minh dual-write bằng metric và query.

**Gate 2:** Mọi writer đang hoạt động đều dual-write; error/latency trong SLO; không có transaction mismatch.

### Bước 3 — Backfill

1. Chạy Job theo batch 1.000 row (điều chỉnh theo database).
2. Ghi checkpoint sau mỗi batch commit.
3. Theo dõi rows/sec, DB CPU/IOPS, lock wait và replication lag.
4. Pause khi chạm soft/hard threshold; resume từ checkpoint sau khi database ổn định.
5. Chạy lại range đã xử lý để chứng minh idempotency.

**Gate 3:** Toàn bộ range đã scan; không còn row NULL; mismatch query và aggregate pass.

### Bước 4 — Shadow read và switch read

1. Bridge đọc cột cũ nhưng so sánh cột mới.
2. Theo dõi mismatch theo route/version và đủ thời gian để quan sát traffic thực tế.
3. Deploy v3 đọc `amount_minor`, vẫn dual-write hai column.
4. Canary theo bước nhỏ hoặc Rolling Update theo release policy.
5. Theo dõi order totals, invoice, refund và reconciliation.

**Gate 4:** Read path mới ổn định; mismatch = 0; business invariant pass; có thể rollback về bridge.

### Bước 5 — Stop old write và quan sát rollback window

1. Xác nhận không còn binary/consumer cần `total_cents`.
2. Deploy v4 chỉ đọc/ghi `amount_minor`.
3. Giữ `total_cents` trong database trong rollback window đã định.
4. Theo dõi query/audit và xác minh không có truy cập column cũ.

**Gate 5:** Không còn old writer/reader; rollback window kết thúc; backup/restore và owner approval đạt.

### Bước 6 — Contract

1. Chạy dependency scan lần cuối trên code, SQL, view, report, job và consumer.
2. Tạo backup/checkpoint.
3. Chạy migration drop `total_cents` trong maintenance/DDL window phù hợp.
4. Xác minh schema mới, application v4, query plan và business outcome.
5. Thu hồi migration-only permission và cập nhật schema catalog/runbook.

**Gate 6:** Chỉ schema mới còn tồn tại; v4 hoạt động; không có lỗi truy cập column cũ; recovery path sau contract được ghi rõ.

## 15. Lệnh quan sát và chẩn đoán

### 15.1. Kubernetes rollout

```bash
kubectl rollout status deployment/orders-api -n production --timeout=10m
kubectl get deployment orders-api -n production -o wide
kubectl describe deployment orders-api -n production
kubectl get rs -n production -l app=orders-api -o wide
kubectl get pods -n production -l app=orders-api -o wide
kubectl get events -n production --sort-by=.lastTimestamp
```

### 15.2. Backfill Job

```bash
kubectl get job orders-amount-minor-backfill -n production
kubectl describe job orders-amount-minor-backfill -n production
kubectl logs job/orders-amount-minor-backfill -n production --all-containers=true
kubectl get pods -n production -l job-name=orders-amount-minor-backfill
```

`kubectl rollout undo` chỉ phục hồi Pod template. Nó không dừng/hoàn tác backfill Job hoặc schema migration. Khi incident xảy ra, pause Job theo cơ chế được thiết kế (ví dụ suspend Job/CronJob hoặc stop worker qua signal/control flag), lưu checkpoint và đánh giá trạng thái dữ liệu trước khi rollback application.

## 16. Bàn giao và tiêu chí nghiệm thu capstone

Người học cần nộp một release packet gồm:

1. Compatibility matrix cho v1/v2/v3/v4 với schema ở từng pha.
2. Migration scripts E001 (Expand), M001 (Backfill/validation) và C001 (Contract).
3. Bridge application pseudocode hoặc implementation thể hiện atomic dual-write.
4. Backfill worker có batch, checkpoint, idempotency, rate limit và resume.
5. Kubernetes manifests cho Deployment và Job, có probes/resource policy.
6. Dashboard/metric evidence cho backfill progress, mismatch, error, latency và business invariant.
7. Rollback matrix và recovery decision cho từng checkpoint.
8. Timeline diễn tập với downtime, database load, queue lag và thời gian phục hồi.
9. Approval record trước Contract và xác nhận không còn dependency cũ.

### Tiêu chí đạt

| Hạng mục | Tiêu chí nghiệm thu |
|---|---|
| Compatibility | Old và bridge/new version chạy được trong schema mở rộng theo ma trận |
| Expand | Thêm cấu trúc mới mà không phá code cũ; DDL lock nằm trong budget |
| Dual-write | Hai giá trị được ghi atomically; lỗi một phần không tạo trạng thái lệch |
| Backfill | Idempotent, có checkpoint/resume, không ghi đè dữ liệu mới hơn |
| Validation | NULL/mismatch bằng 0; aggregate và business invariant khớp |
| Read switch | Candidate/new version đọc field mới ổn định; có telemetry theo version |
| Contract | Chỉ drop field cũ khi không còn reader/writer/rollback dependency |
| Recovery | Phân biệt rollback binary, rollback schema, restore và roll-forward |
| Operations | Có dashboard, gate, runbook, owner và approval evidence |

Không đạt nếu chỉ có migration SQL mà không chứng minh compatibility của ứng dụng, không có cách resume backfill, không xác minh dữ liệu hoặc drop column khi còn binary cũ có thể được rollback.

## 17. Những sai lầm thường gặp

- **Rename column trực tiếp:** old Pod vẫn truy cập tên cũ trong Rolling Update.
- **Thêm column `NOT NULL` ngay:** row cũ chưa được backfill nên DDL hoặc write mới thất bại.
- **Backfill khi old writer còn chạy:** old code có thể cập nhật column cũ sau khi row đã được copy.
- **Dual-write không atomic:** một column thành công, column còn lại thất bại.
- **Backfill một transaction toàn bảng:** tạo lock, WAL, replication lag và rollback quá lớn.
- **Checkpoint sai thứ tự:** lưu cursor trước commit update khiến row bị bỏ sót.
- **Dùng OFFSET trên bảng lớn:** scan ngày càng chậm và khó ổn định khi dữ liệu thay đổi.
- **Coi Job exit 0 là validation:** process hoàn tất không chứng minh dữ liệu đúng.
- **Switch read ngay sau backfill:** chưa có shadow comparison và business check.
- **Ngừng dual-write quá sớm:** old column stale, binary rollback không còn an toàn.
- **Contract cùng release với read switch:** không có rollback window để phát hiện lỗi.
- **Chỉ rollback image:** database schema, queue message và side effect vẫn ở trạng thái mới.
- **Không rà soát consumer ngoài API:** report, ETL, worker hoặc admin tool còn truy cập field cũ.
- **Không có owner cho Contract:** một thao tác destructive bị tự động hóa mà không có approval.

## 18. Checklist tổng hợp

### Expand

- [ ] Có compatibility matrix và danh sách toàn bộ reader/writer.
- [ ] Thêm column/field mới theo cách additive, giữ nguyên cấu trúc cũ.
- [ ] Kiểm tra DDL lock, index và database version.
- [ ] Xác minh old application vẫn hoạt động.

### Migrate

- [ ] Bridge version đọc/ghi tương thích và dual-write atomic.
- [ ] Không còn old writer trước khi backfill, hoặc có sync mechanism đã kiểm thử.
- [ ] Backfill theo batch, idempotent, checkpoint và rate limit.
- [ ] Có pause/resume, progress metric và error handling.
- [ ] NULL/mismatch/aggregate/business invariant được xác minh.
- [ ] Shadow read đủ thời gian và sample.
- [ ] Read switch có canary/rolling gate và telemetry theo version.

### Contract

- [ ] Không còn binary, worker, consumer, job, report hoặc query phụ thuộc field cũ.
- [ ] New-only writer đã ổn định qua rollback window.
- [ ] Backup/PITR và recovery path đã được kiểm tra.
- [ ] Contract migration có approval và maintenance/lock plan.
- [ ] Không dùng rollout undo làm giả định rollback database.
- [ ] Schema catalog, API/event contract và runbook được cập nhật.

### Release operations

- [ ] Artifact digest và config revision được ghi nhận.
- [ ] HPA/GitOps/migration Job ownership không xung đột.
- [ ] Health probe và capacity đủ cho Rolling Update/Canary.
- [ ] Dashboard theo dõi schema state, backfill, mismatch, latency và business outcome.
- [ ] Có Go/Hold/Abort criteria, owner, approver và incident path.

Expand-migrate-contract biến một thay đổi schema có nguy cơ downtime thành chuỗi release nhỏ, tương thích và có thể kiểm chứng. Mở rộng schema trước, deploy bridge version để duy trì dữ liệu cũ/mới, backfill theo batch có checkpoint, xác minh bằng mismatch và business invariant, rồi chuyển read/write path. Chỉ contract khi mọi reader/writer cũ đã được loại bỏ và rollback window đã kết thúc. Cách làm này cho phép Rolling Update, Blue-Green hoặc Canary hoạt động an toàn hơn; nếu không thể tạo giai đoạn tương thích, phải lập kế hoạch Recreate/downtime thay vì giả định rollout nhiều phiên bản sẽ tự an toàn.
