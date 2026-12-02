# Lập kế hoạch thay đổi lược đồ theo expand-contract

## 1. Bối cảnh và mục tiêu capstone

Trong bài thực hành này, bạn đóng vai trò release engineer phối hợp với service owner, database owner và nhóm vận hành để thay đổi cách lưu địa chỉ giao hàng của orders-api. Mục tiêu là chuyển địa chỉ đang nằm trực tiếp trong bảng orders sang bảng delivery_addresses riêng, đồng thời duy trì dịch vụ trong khi nhiều phiên bản ứng dụng cùng tồn tại.

Bài toán có ba ràng buộc:

1. Phiên bản cũ vẫn phải đọc và ghi dữ liệu trong giai đoạn chuyển tiếp.
2. Phiên bản mới chuyển dần sang cấu trúc mới mà không làm mất hoặc sai dữ liệu.
3. Khi phát hiện lỗi, nhóm có thể quay lại phiên bản tương thích trong rollback window mà không phải đảo ngược migration phá hủy.

Bạn sẽ lập change plan, thiết kế schema, triển khai migration additive, cập nhật ứng dụng theo từng bước, backfill dữ liệu, xác minh invariant, chuyển nguồn đọc, duy trì rollback compatibility và chỉ contract cấu trúc cũ khi đủ điều kiện.

Sau capstone, bạn có thể phân tích writer/consumer, thiết kế expand-contract, duy trì tương thích giữa các version, xây dựng backfill idempotent, kiểm tra data invariant, đặt rollout gates, lựa chọn rollback hoặc forward-fix và chuẩn bị evidence bàn giao.

## 2. Tình huống và trạng thái ban đầu

orders-api hiện lưu địa chỉ giao hàng trong cột orders.delivery_address kiểu text. Cột này được dùng bởi API, worker tạo hóa đơn, export job và truy vấn báo cáo. Bảng orders có lượng dữ liệu lớn và tiếp tục nhận ghi liên tục.

Schema hiện tại được đơn giản hóa:

~~~sql
CREATE TABLE orders (
    id                  BIGINT PRIMARY KEY,
    customer_id         BIGINT NOT NULL,
    delivery_address    TEXT NOT NULL,
    status              VARCHAR(30) NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL,
    updated_at          TIMESTAMPTZ NOT NULL
);
~~~

Phiên bản hiện tại là 4.7.0. Nó đọc và ghi trực tiếp delivery_address. Trong rolling deployment, 4.7.0 và 4.8.0 có thể cùng chạy; worker và job định kỳ có thể tồn tại lâu hơn thời gian rollout.

Schema đích có bảng delivery_addresses, mỗi order có một bản ghi địa chỉ hiện hành được tham chiếu từ orders. Cột cũ được giữ trong giai đoạn tương thích và chỉ xóa sau khi mọi consumer cũ đã chuyển đổi.

~~~sql
CREATE TABLE delivery_addresses (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id            BIGINT NOT NULL UNIQUE,
    address_text        TEXT NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

ALTER TABLE orders
    ADD COLUMN delivery_address_id BIGINT NULL;
~~~

Bài thực hành giả định mỗi order có một địa chỉ hiện hành. Nếu nghiệp vụ cần lịch sử địa chỉ hoặc nhiều địa chỉ trên một order, phải thiết kế lại mô hình và invariant trước khi triển khai.

SQL minh họa theo phong cách PostgreSQL. Cần điều chỉnh cú pháp, lock behavior và online DDL theo database thực tế. Không chạy lệnh trong bài trực tiếp trên production nếu chưa review và thử nghiệm.

## 3. Inventory consumer và writer

Không chỉ tìm nơi ứng dụng chính đọc cột cũ. Dữ liệu có thể được dùng bởi API, worker, cron job, báo cáo, data pipeline, export, support tool hoặc consumer bên ngoài.

| Consumer/writer | Cách dùng hiện tại | Rủi ro cần kiểm tra |
|---|---|---|
| orders-api 4.7 | Đọc/ghi delivery_address | Còn instance trong rolling update |
| orders-api 4.8 | Code tương thích | Read/write behavior theo version |
| Invoice worker | Đọc địa chỉ từ orders | Worker có thể chạy lâu |
| Export job | Đọc cột text cũ | Job chạy theo lịch |
| Reporting query | Select hoặc join cột cũ | Có thể ngoài release pipeline |
| Data warehouse | Đồng bộ cột cũ | Pipeline có độ trễ |
| Support/admin tool | Có thể truy vấn trực tiếp | Khó phát hiện nếu thiếu owner |

Lập danh sách mọi writer: API, worker fulfillment, import/bulk update, admin tool, scheduled job, data repair script và integration ghi trực tiếp vào database.

Với từng consumer, ghi owner, tần suất, version, thời gian chạy tối đa, cách đọc/ghi và kế hoạch chuyển đổi. Một job chạy mỗi ngày có thể không xuất hiện trong cửa sổ quan sát 30 phút. Không kết luận “không còn consumer” chỉ từ việc metric truy cập cột cũ bằng 0 trong thời gian ngắn.

Nếu còn writer chưa được kiểm soát, dual-write trong application có thể không đủ. Cần drain writer, dùng database trigger/CDC hoặc thiết kế write freeze có kiểm soát cho cutover cuối. Phạm vi chưa xác minh phải được ghi là unknown và làm tăng risk.

## 4. Định nghĩa data invariant

Data invariant là điều kiện phải đúng trước, trong và sau migration. Với tình huống này:

1. Mỗi order cần địa chỉ có một địa chỉ hợp lệ theo quy tắc nghiệp vụ.
2. Trong giai đoạn tương thích, giá trị legacy và bản ghi mới phải tương ứng.
3. Mỗi delivery_addresses.order_id chỉ liên kết với một order.
4. orders.delivery_address_id nếu khác NULL phải trỏ đến đúng địa chỉ của order đó.
5. Backfill không ghi đè dữ liệu mới hơn bằng snapshot cũ.
6. Một thao tác cập nhật địa chỉ phải commit nguyên tử theo transaction đã thiết kế.
7. Không có order mất địa chỉ khi chuyển nguồn đọc.
8. Consumer cũ vẫn đọc được dữ liệu trong rollback window.

### Định nghĩa “tương ứng”

Không mặc định hai chuỗi giống nhau theo byte nếu hệ thống chuẩn hóa khoảng trắng, Unicode hoặc định dạng. Cần thống nhất canonicalization rule và dùng cùng logic ở application và migration. Nếu quy tắc phức tạp, version hóa nó để tránh hai tầng tạo kết quả khác nhau.

### NULL và dữ liệu lỗi

Trước khi thêm NOT NULL hoặc constraint, kiểm tra địa chỉ rỗng, chỉ chứa khoảng trắng, quá dài, encoding bất thường, dữ liệu đã ẩn danh và trạng thái order được phép không có địa chỉ. Không tự thay dữ liệu lỗi bằng chuỗi “Unknown” nếu làm sai nghĩa nghiệp vụ. Ghi exception set có owner và quyết định xử lý.

## 5. Compatibility matrix và nguyên tắc phiên bản

| Phiên bản | Đọc | Ghi | Mục đích |
|---|---|---|---|
| 4.7.0 | Cột legacy | Cột legacy | Phiên bản hiện hành |
| 4.8.0 compatibility | Cột legacy; code sẵn sàng cho schema mới | Cột legacy | Triển khai code tương thích |
| 4.9.0 dual-write | New-first/fallback theo policy | Cả hai cấu trúc trong một transaction | Chuyển dữ liệu, giữ rollback |
| 4.10.0 new-read | Cấu trúc mới | New và legacy projection trong rollback window | Chuyển nguồn đọc |
| 4.11.0 contract-ready | Cấu trúc mới | Cấu trúc mới | Không còn legacy dependency |
| 4.12.0 post-contract | Cấu trúc mới | Cấu trúc mới | Không phụ thuộc cột cũ |

Tên version chỉ minh họa. Có thể gộp hoặc tách release nhưng không bỏ qua trạng thái tương thích.

Nguyên tắc:

- Mở rộng schema trước khi code mới phụ thuộc vào nó.
- Không xóa cột khi còn version hoặc consumer cần cột đó.
- Không chuyển read path trước khi backfill và validation đạt.
- Không dừng dual-write trước khi rollback target không còn phụ thuộc dữ liệu cũ.
- Sau contract, chỉ version hiểu schema mới mới được làm rollback target.

## 6. Giai đoạn 0 — Change plan và baseline

Tạo change record gồm mục tiêu, phạm vi, owner, dependency, risk, acceptance criteria, rollout plan và rollback plan.

Baseline cần thu thập:

- Tổng số orders và số order có địa chỉ hợp lệ.
- Số địa chỉ NULL, rỗng hoặc không chuẩn hóa.
- Tốc độ tạo và cập nhật order.
- Query rate/latency của truy vấn dùng địa chỉ.
- Database CPU, memory, I/O, lock wait và connection usage.
- Kích thước bảng/index và tốc độ tăng trưởng.
- Error rate của API/worker.
- Consumer lag và thời gian chạy export/report jobs.
- Backup freshness, restore readiness, RPO/RTO.

Thay đổi được xếp mức High trong ví dụ vì bảng lớn, có nhiều consumer/writer, backfill tạo tải đáng kể, dữ liệu địa chỉ quan trọng với fulfillment và rollback phụ thuộc compatibility. Biện pháp giảm thiểu gồm migration additive, batch backfill, dual-write transactional, invariant validation, canary và rollback rehearsal. Chỉ giảm residual risk khi có evidence chứng minh các biện pháp hoạt động.

## 7. Giai đoạn 1 — Expand schema

Expand bổ sung cấu trúc mới mà phiên bản cũ có thể bỏ qua. Ví dụ:

~~~sql
CREATE TABLE delivery_addresses (
    id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id            BIGINT NOT NULL UNIQUE,
    address_text        TEXT NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

ALTER TABLE orders
    ADD COLUMN delivery_address_id BIGINT NULL;
~~~

Sau đó tạo index và foreign key theo khả năng online DDL của database. Với PostgreSQL, ví dụ:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_delivery_address_id
    ON orders (delivery_address_id);

ALTER TABLE orders
    ADD CONSTRAINT fk_orders_delivery_address
    FOREIGN KEY (delivery_address_id)
    REFERENCES delivery_addresses(id)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT fk_orders_delivery_address;
~~~

Index concurrently có ràng buộc transaction riêng. NOT VALID/VALIDATE CONSTRAINT là cú pháp PostgreSQL; database khác có chiến lược online constraint khác. Review lock mode, thời gian giữ lock và replica behavior trước khi áp dụng.

### Acceptance sau expand

- Bảng/cột mới tồn tại đúng schema.
- Cột mới nullable để app cũ không bị buộc ghi.
- Index và constraint được tạo đúng kế hoạch.
- DDL không giữ lock quá ngưỡng.
- Query cũ vẫn chạy.
- App 4.7.0 không đổi behavior.
- Database latency, lock wait và replication lag ổn định.

Nếu expand tạo lock kéo dài hoặc ảnh hưởng request path, dừng và xử lý trước khi triển khai app mới.

## 8. Giai đoạn 2 — Deploy compatibility release và drain writer cũ

Triển khai 4.8.0 có thể chạy khi schema mới đã tồn tại nhưng chưa yêu cầu dữ liệu mới đầy đủ. Phiên bản này đọc legacy, giữ hành vi ghi legacy, có feature flag cho giai đoạn sau và ghi metric về fallback/missing reference. Trong rolling update, 4.7.0 và 4.8.0 cùng tồn tại; nguồn ghi vẫn là cột cũ.

Trước khi bật dual-write, xác minh:

- Không còn instance 4.7.0 nhận traffic.
- Không còn worker 4.7.0 xử lý job.
- Scheduled job và consumer dài hạn đã chuyển.
- Không có integration ghi trực tiếp vào cột cũ chưa được inventory.
- Không còn transaction/session dài giữ code path cũ.
- Deployment inventory và telemetry xác nhận version thực tế.

Nếu không thể chứng minh đã drain mọi writer, giữ nguyên giai đoạn tương thích hoặc bổ sung đồng bộ database/CDC. Không bật new-write chỉ vì controller báo rollout hoàn tất.

## 9. Giai đoạn 3 — Dual-write có kiểm soát

Sau khi writer cũ được drain, triển khai phiên bản 4.9.0. Phiên bản này ghi địa chỉ vào cột legacy và bảng mới trong cùng một database transaction.

~~~sql
BEGIN;

UPDATE orders
SET delivery_address = :address_text,
    updated_at = :updated_at
WHERE id = :order_id;

INSERT INTO delivery_addresses (
    order_id,
    address_text,
    source_updated_at
)
VALUES (
    :order_id,
    :address_text,
    :updated_at
)
ON CONFLICT (order_id)
DO UPDATE SET
    address_text = EXCLUDED.address_text,
    source_updated_at = EXCLUDED.source_updated_at
WHERE delivery_addresses.source_updated_at
    <= EXCLUDED.source_updated_at;

UPDATE orders
SET delivery_address_id = (
    SELECT id
    FROM delivery_addresses
    WHERE order_id = :order_id
)
WHERE id = :order_id;

COMMIT;
~~~

Đây là minh họa logic, không phải migration script production hoàn chỉnh. Cần xử lý order không tồn tại, transaction retry, timestamp tie, optimistic locking và update đồng thời. Có thể dùng row version hoặc sequence tăng đơn điệu nếu timestamp không đủ để phân định thứ tự.

Nếu application ghi legacy thành công nhưng ghi bảng mới thất bại, hai cấu trúc sẽ lệch. Transaction giúp commit hoặc rollback toàn bộ thao tác trong một database. Nếu hai hệ thống nằm ở database khác nhau, cần outbox/CDC, retry idempotent và reconciliation; hai lệnh HTTP không tạo ra atomic transaction.

Theo dõi dual-write success/failure, transaction rollback, missing reference, mismatch, conflict/retry, write latency, lock wait và số request còn qua code path cũ. Không ghi địa chỉ đầy đủ vào metric labels hoặc log không cần thiết vì đây có thể là dữ liệu cá nhân.

## 10. Giai đoạn 4 — Backfill theo batch

Backfill chuyển dữ liệu lịch sử từ cột legacy sang bảng mới. Với bảng lớn, không chạy một transaction duy nhất. Chia batch, lưu checkpoint và cho phép resume.

Quy tắc:

- Dùng khóa ổn định như orders.id.
- Chọn batch size theo lock, I/O và replication lag.
- Commit từng batch.
- Ghi high-water mark/cursor.
- Dùng upsert idempotent.
- Không ghi đè dữ liệu mới hơn bằng snapshot cũ.
- Có throttle/pause và retry.
- Theo dõi lỗi và exception từng batch.
- Lưu migration run ID, tool version và timestamp.

Ví dụ một khoảng ID:

~~~sql
INSERT INTO delivery_addresses (
    order_id,
    address_text,
    source_updated_at
)
SELECT
    o.id,
    o.delivery_address,
    o.updated_at
FROM orders AS o
WHERE o.id > :last_id
  AND o.id <= :batch_end_id
  AND o.delivery_address IS NOT NULL
ON CONFLICT (order_id)
DO UPDATE SET
    address_text = EXCLUDED.address_text,
    source_updated_at = EXCLUDED.source_updated_at
WHERE delivery_addresses.source_updated_at
    < EXCLUDED.source_updated_at;
~~~

Cập nhật reference sau upsert:

~~~sql
UPDATE orders AS o
SET delivery_address_id = da.id
FROM delivery_addresses AS da
WHERE da.order_id = o.id
  AND o.id > :last_id
  AND o.id <= :batch_end_id
  AND o.delivery_address_id IS NULL;
~~~

SQL cần được review query plan, batch boundary, concurrency và điều kiện cập nhật reference. Nếu app đã dual-write, backfill không được ghi đè reference hợp lệ hoặc gắn nhầm địa chỉ.

Keyset pagination theo primary key thường dễ kiểm soát hơn OFFSET lớn. Xác định cách xử lý order được tạo trong lúc backfill chạy; nếu mọi writer đã dual-write, bản ghi mới được tạo đồng thời sẽ có representation mới.

## 11. Catch-up và race condition

Backfill có thể đọc dữ liệu tại T1, ứng dụng cập nhật tại T2, rồi backfill ghi snapshot cũ tại T3. Nếu upsert không có điều kiện version, dữ liệu mới có thể bị ghi đè.

Chiến lược:

1. Chuyển tất cả writer sang dual-write.
2. Xác minh không còn writer chỉ ghi legacy.
3. Backfill theo batch với điều kiện không ghi đè source version mới hơn.
4. Chạy catch-up pass tìm order thiếu reference hoặc mismatch.
5. Theo dõi dual-write error/retry.
6. Chỉ chuyển read path sau khi validation đạt.

Nếu còn writer cũ, chọn một trong ba hướng: drain writer trước dual-write; dùng database trigger/CDC đồng bộ mọi thay đổi legacy; hoặc dùng write freeze ngắn có kiểm soát cho cutover cuối. Phải ghi rõ failure mode, monitoring và cách tắt cơ chế.

Không dùng timestamp đơn lẻ để xác định thứ tự nếu độ phân giải thấp hoặc clock không đồng nhất. Row version, sequence hoặc locking strategy có thể phù hợp hơn.

## 12. Giai đoạn 5 — Validate dữ liệu và invariant

Validation cần gồm coverage, reference, orphan, content và business behavior.

### Coverage

~~~sql
SELECT COUNT(*) AS orders_with_address
FROM orders
WHERE delivery_address IS NOT NULL
  AND length(trim(delivery_address)) > 0;

SELECT COUNT(*) AS orders_with_reference
FROM orders
WHERE delivery_address_id IS NOT NULL;

SELECT COUNT(*) AS address_rows
FROM delivery_addresses;
~~~

Các số lượng phải cùng scope và thời điểm. Chênh lệch chỉ được chấp nhận nếu invariant có trạng thái nghiệp vụ ngoại lệ rõ ràng.

### Reference và orphan

~~~sql
SELECT COUNT(*) AS missing_address_reference
FROM orders
WHERE delivery_address IS NOT NULL
  AND delivery_address_id IS NULL;

SELECT COUNT(*) AS orphan_address_rows
FROM delivery_addresses AS da
LEFT JOIN orders AS o ON o.id = da.order_id
WHERE o.id IS NULL;

SELECT COUNT(*) AS mismatched_reference
FROM orders AS o
JOIN delivery_addresses AS da
  ON da.id = o.delivery_address_id
WHERE da.order_id <> o.id;
~~~

Kết quả mong đợi là 0 nếu invariant yêu cầu mỗi order có địa chỉ phải có reference hợp lệ. Chạy truy vấn trong snapshot hoặc khoảng dữ liệu được kiểm soát.

### Nội dung

~~~sql
SELECT COUNT(*) AS address_mismatch
FROM orders AS o
JOIN delivery_addresses AS da
  ON da.id = o.delivery_address_id
WHERE normalize_address(o.delivery_address)
   <> normalize_address(da.address_text);
~~~

normalize_address là hàm minh họa, không phải hàm SQL mặc định. Định nghĩa và kiểm thử cùng canonicalization rule trước khi dùng. Nếu dữ liệu có PII, giới hạn quyền xem kết quả chi tiết và chỉ lưu số lượng mismatch khi đủ.

### Business checks

- Tạo order mới và xác minh địa chỉ ở cả hai cấu trúc.
- Cập nhật địa chỉ và xác minh backfill không ghi đè giá trị mới.
- Đọc order qua API, worker, invoice và export.
- Kiểm tra order cũ, order mới và dữ liệu biên.
- Kiểm tra retry, transaction rollback và lỗi giữa các bước.
- Xác minh format và semantics không đổi.

Đủ số dòng không chứng minh đúng dữ liệu nếu order_id bị ghép sai.

## 13. Giai đoạn 6 — Chuyển nguồn đọc

Sau khi backfill và validation đạt, bật read path mới theo cohort/canary. Feature flag có thể có các trạng thái:

- address_read_source=legacy: chỉ đọc cột cũ.
- address_read_source=prefer_new: đọc mới, fallback legacy và đếm fallback.
- address_read_source=new_only: chỉ đọc mới; chỉ dùng sau khi đủ điều kiện contract.

Xác định default an toàn, propagation, cache và behavior khi flag service không truy cập được.

Rollout:

1. Bật prefer_new cho internal/synthetic cohort.
2. Xác minh response và business behavior.
3. Mở 1-5% traffic nếu có thể phân cohort.
4. Theo dõi mismatch, fallback, error rate và latency.
5. Tăng traffic theo checkpoint.
6. Giữ dual-write trong rollback window.
7. Chỉ chuyển new_only khi mọi consumer đã được xác nhận.

Metric cần có: new-read success, legacy fallback rate, missing reference, data mismatch, read latency theo source, error rate theo version/cohort, business success và consumer errors. Nếu fallback hoặc mismatch tăng, dừng mở rộng.

## 14. Giai đoạn 7 — Rollback window

Trong rollback window, cột cũ vẫn tồn tại và phiên bản mới duy trì legacy projection nếu rollback target cần nó. Giữ artifact tương thích, schema cũ/mới, dual-write, config/flag có thể khôi phục, database permission, dashboard, runbook, backup evidence và compatibility test.

Nếu 4.9.0 có lỗi ở read path mới:

1. Dừng tăng traffic và ghi checkpoint.
2. Tắt feature flag để đọc legacy nếu phiên bản hỗ trợ.
3. Xác minh dual-write vẫn duy trì cột cũ.
4. Nếu cần, deploy lại 4.8.0 hoặc 4.7.0 khi schema cũ còn tồn tại.
5. Xác minh API, worker và business flow.
6. Kiểm tra dữ liệu ghi trong thời gian canary.
7. Ghi rollback result, residual risk và follow-up.

Không drop cột legacy trong rollback window. Không rollback về version chỉ đọc legacy nếu version mới đã ngừng ghi legacy.

Rollback ứng dụng thường không cần reverse migration additive. Giữ schema mở rộng giúp giảm rủi ro. Nếu dữ liệu đã thay đổi theo cách không tương thích, chọn forward-fix hoặc compensation thay vì reverse DDL.

## 15. Giai đoạn 8 — Contract schema cũ

Contract loại bỏ cột, code path và compatibility logic cũ. Đây là bước phá hủy và thường không tương thích với phiên bản ứng dụng cũ.

Chỉ bắt đầu khi:

- Mọi instance, worker, cron job và consumer dùng schema mới.
- Không còn query/writer dùng delivery_address cũ.
- Consumer ngoài service đã chuyển và owner xác nhận.
- Backfill/catch-up hoàn tất và invariant đạt.
- New-read ổn định qua observation window.
- Rollback window cho version phụ thuộc cột cũ đã kết thúc.
- Rollback target hiện tại hiểu schema mới.
- Recovery plan và backup/restore evidence sẵn sàng.
- Approval cho destructive change được ghi.

Contract theo nhiều bước:

1. Ngừng fallback legacy nhưng giữ cột.
2. Ngừng legacy writes sau khi rollback target được cập nhật.
3. Theo dõi không còn read/write cột cũ.
4. Phát hành contract-ready version.
5. Xóa cột legacy trong migration riêng.
6. Xóa index/trigger/compatibility object không còn dùng.
7. Xác minh query plan, schema và consumer sau contract.

Sau khi drop cột, 4.7.0/4.8.0 không còn là rollback target hợp lệ. Chỉ version đã được kiểm chứng dùng schema mới mới có thể được deploy lại. Cập nhật release policy và deployment metadata để không chọn nhầm artifact cũ.

## 16. SQL và migration safety review

Database owner cần review:

- Lock mode và thời gian giữ lock.
- Online/concurrent index strategy.
- Transaction size và WAL/redo volume.
- Replication lag và replica apply capacity.
- Query plan của backfill/validation.
- Batch size, pause/resume và retry.
- Constraint validation.
- Deadlock và lock timeout.
- Disk headroom cho table/index growth.
- Backup/PITR và restore procedure.
- Cách tiếp tục hoặc phục hồi khi job dừng giữa chừng.

Migration idempotent có thể chạy lại sau interruption nhờ unique constraint, upsert, checkpoint và điều kiện update có version. Idempotent không có nghĩa không có side effect; cần hiểu chính xác dữ liệu nào được sửa.

Thứ tự tổng quát: expand schema; deploy compatibility code; drain legacy writers; enable dual-write; backfill/catch-up; validate; switch reads; observe rollback window; stop legacy compatibility; contract schema. Không drop cột trước khi consumer chuyển.

## 17. Capacity và operational monitoring

Backfill và dual-write tạo tải. Lập budget cho batch rows/second, transaction duration, database CPU/I/O, lock wait, deadlock, WAL/replication lag, table/index growth, application write latency, error rate, connection pool wait và consumer lag.

Pause/throttle backfill khi database CPU vượt ngưỡng, query latency ảnh hưởng request path, replication lag vượt giới hạn, lock/deadlock tăng, disk headroom thấp hoặc error budget bị tiêu thụ nhanh. Tốc độ phù hợp là tốc độ giữ service trong SLO và hoàn thành trong change window.

Dashboard migration:

| Nhóm | Panel |
|---|---|
| Progress | Last processed ID, rows processed, remaining estimate |
| Data quality | Missing reference, mismatch, orphan, invalid address |
| Database | CPU, I/O, lock wait, deadlock, replication lag |
| Application | Write latency, error rate, dual-write failure |
| Read path | New-read rate, legacy fallback, read latency |
| Consumers | Worker/export/report errors and lag |
| Rollout | Version distribution, traffic weight, feature flag state |

Metric phải có timestamp và run ID. Nếu metric không cập nhật, trạng thái là UNKNOWN; không dùng số liệu cũ để kết luận migration vẫn chạy tốt.

## 18. Acceptance criteria và go/no-go gates

| Gate | Required criteria | Evidence |
|---|---|---|
| G0 — Plan | Inventory writer/consumer, invariant, owner, risk và rollback plan đã review | Change record, dependency map |
| G1 — Expand | Schema mới tồn tại; app cũ chạy; DDL impact trong ngưỡng | Migration report, compatibility test |
| G2 — Compatibility | Không còn legacy writer chưa quản lý; rollout ổn định | Deployment inventory, version metrics |
| G3 — Dual-write | Transactional dual-write hoạt động; mismatch trong ngưỡng | Integration test, dual-write metrics |
| G4 — Backfill | Batch hoàn tất hoặc exception được xử lý; catch-up đạt | Backfill report, checkpoint |
| G5 — Validate | Coverage, reference, content và business invariant đạt | SQL validation report, sample review |
| G6 — Read switch | New-read đạt; fallback/mismatch trong ngưỡng | Canary report, dashboard snapshot |
| G7 — Contract approval | Không còn consumer cũ; rollback window kết thúc | Usage evidence, owner sign-off |
| G8 — Contract | Cột cũ được loại bỏ; app/consumer dùng schema mới | DDL report, smoke/contract tests |

Trạng thái gate:

- PASS: tất cả required criteria đạt.
- PASS WITH CONDITIONS: policy cho phép ngoại lệ cụ thể, có scope, owner, mitigation và expiry.
- BLOCKED: thiếu prerequisite hoặc approval.
- FAIL: kiểm tra chạy và phát hiện vi phạm.
- UNKNOWN: thiếu telemetry hoặc dữ liệu để kết luận.

Không chuyển gate khi gate hiện tại BLOCKED, FAIL hoặc UNKNOWN nếu policy yêu cầu PASS. Không diễn giải thiếu dữ liệu thành thành công.

## 19. Stop conditions và quyết định rollback/forward-fix

Stop conditions cần được đặt trước migration:

- Error rate/business failure vượt ngưỡng.
- p95/p99 latency vượt SLO.
- Database lock wait, deadlock hoặc replication lag tăng kéo dài.
- Dual-write failure hoặc mismatch vượt ngưỡng.
- Backfill làm database quá tải.
- Missing reference/orphan ngoài exception đã duyệt.
- Consumer cũ vẫn ghi sau khi bật read-new.
- Secret, permission hoặc config không tương thích.
- Dashboard/telemetry stale khiến không thể xác minh.
- Backup/restore hoặc rollback prerequisite không đạt.

| Phát hiện | Hành động |
|---|---|
| Expand tạo lock vượt ngưỡng | Dừng DDL, đánh giá online strategy |
| Dual-write lỗi | Giữ read legacy, dừng mở rộng, sửa transaction |
| Backfill gây tải cao | Pause/throttle, điều chỉnh batch |
| Data mismatch | Dừng read switch, reconciliation |
| New-read lỗi, legacy còn đúng | Tắt flag hoặc rollback application |
| Consumer cũ còn dùng cột | Hoãn contract |
| Schema mới đã được ghi, app cũ không đọc được | Forward-fix hoặc adapter |
| Contract đã drop cột | Chỉ rollback tới artifact tương thích schema mới |

Rollback phù hợp khi version trước tương thích với schema và dữ liệu hiện tại. Forward-fix phù hợp khi schema mới đã thành trạng thái bắt buộc, dữ liệu đã thay đổi hoặc security/permission không cho phép phục hồi trạng thái cũ. Không reverse backfill hoặc xóa bảng mới chỉ để làm schema giống ban đầu.

## 20. Kiểm thử migration và rollback

Dùng dataset có kích thước/phân bố đại diện. Database nhỏ với vài dòng không chứng minh backfill trên bảng lớn sẽ không tạo lock hoặc replication lag.

| Test | Mục tiêu | Kết quả cần xác minh |
|---|---|---|
| Expand compatibility | App cũ chạy sau DDL | Không lỗi query/insert/update |
| Mixed-version rollout | 4.7 và 4.8 coexist | Request và worker hoàn tất |
| Dual-write atomicity | Một nhánh ghi thất bại | Transaction rollback, không lệch dữ liệu |
| Backfill restart | Job dừng giữa batch rồi chạy lại | Không duplicate/overwrite dữ liệu mới |
| Concurrent update | Người dùng sửa địa chỉ khi backfill chạy | Giá trị mới nhất được giữ |
| Data validation | Coverage/reference/content | Invariant đạt hoặc exception được quản lý |
| Read switch | Bật new-read theo cohort | Không tăng error/mismatch |
| Rollback | Quay về version tương thích | App cũ đọc đúng legacy projection |
| Contract rehearsal | Mô phỏng loại cột cũ | Không còn consumer phụ thuộc |
| Recovery | Restore hoặc forward-fix | RPO/RTO và data correctness đạt |

Fault injection trong môi trường thử nghiệm: database timeout giữa dual-write, worker restart giữa batch, replication lag cao, batch có dữ liệu lỗi, flag propagation chậm, consumer cũ xuất hiện muộn, rollback khi có record chỉ ở schema mới và contract job dừng giữa chừng. Mục tiêu là kiểm tra recovery behavior.

## 21. Runbook theo checkpoint

### A — Trước expand

- Xác nhận Change ID, owner và approval.
- Xác minh backup/PITR và restore evidence.
- Lưu baseline metrics.
- Kiểm tra DDL trên dataset đại diện.
- Xác minh consumer/writer inventory.
- Xác nhận rollback target và artifact.

Go khi tất cả prerequisite đạt.

### B — Sau expand

- Xác minh table, column, index và constraint.
- Chạy smoke test phiên bản cũ.
- Theo dõi lock wait, latency và replication lag.
- Ghi schema revision.

Go khi app cũ không bị ảnh hưởng và database ổn định.

### C — Sau compatibility rollout

- Kiểm tra version distribution.
- Drain instance, worker và job cũ.
- Xác nhận không còn writer chưa quản lý.
- Xác minh flag ở trạng thái an toàn.

Go khi writer inventory được xác nhận.

### D — Dual-write và backfill

- Bật dual-write theo cohort đã duyệt.
- Kiểm tra transaction failure và mismatch.
- Chạy backfill theo batch có throttle.
- Ghi checkpoint và xử lý exception.
- Chạy catch-up.

Go khi invariant đạt và tải database trong ngưỡng.

### E — Read switch

- Bật new-read cho synthetic/internal cohort.
- Kiểm tra fallback và mismatch.
- Tăng traffic từng bước.
- Giữ dual-write trong rollback window.
- Theo dõi business metrics.

Go khi new-read ổn định qua observation window.

### F — Contract

- Xác nhận không còn consumer cũ.
- Xác nhận rollback window đã kết thúc.
- Xác minh rollback version hợp lệ sau contract.
- Review backup/recovery và destructive DDL.
- Nhận approval riêng.
- Chạy drop-column migration theo runbook.

Go khi contract preconditions đạt và recovery owner trực.

## 22. Evidence và handoff

Recovery/evidence package cần có:

- Change ID và risk assessment.
- Schema diagram trước/sau.
- Consumer/writer inventory và owner.
- Compatibility matrix.
- Migration scripts và checksum/version.
- Backfill run ID, batch size, cursor và số dòng xử lý.
- Exception set và kết quả remediation.
- Validation query/version và kết quả.
- Dashboard link hoặc metric snapshot.
- Deployment version distribution và feature flag state.
- Rollback/forward-fix decision tree.
- Approval, go/no-go và owner acknowledgement.
- Contract date và artifact không còn được phép rollback.

Không đưa địa chỉ cá nhân, secret, token hoặc dữ liệu production nhạy cảm vào báo cáo. Dùng số liệu tổng hợp, ID được bảo vệ và link tới hệ thống có kiểm soát quyền truy cập.

## 23. Deliverables của capstone

Người học cần nộp bộ deliverable có thể review:

1. Change plan: mục tiêu, phạm vi, owner, risk classification và timeline.
2. Dependency inventory: writer, reader, worker, job, report và external consumer.
3. Schema design: schema cũ/mới, constraints, index và migration order.
4. Compatibility matrix: version nào đọc/ghi được cấu trúc nào.
5. Data invariant document: quy tắc dữ liệu, NULL/exception và canonicalization.
6. Migration scripts: expand DDL, batch backfill, catch-up và contract DDL.
7. Application rollout plan: compatibility release, dual-write, read switch và flag.
8. Validation plan: coverage, reference, mismatch, orphan và business checks.
9. Operational dashboard: progress, database health, dual-write, read path và consumer health.
10. Rollback/recovery plan: preconditions, stop conditions, rollback target và forward-fix.
11. Acceptance report: kết quả từng gate và evidence.
12. Handoff package: residual risks, owner, follow-up và contract eligibility.

Mỗi deliverable có version/revision, owner và liên kết Change ID. SQL chỉ sẵn sàng khi đã review theo database engine và thử trên môi trường đại diện.

## 24. Rubric đánh giá

| Tiêu chí | Trọng số | Đạt yêu cầu |
|---|---:|---|
| Impact/dependency inventory | 15% | Nhận diện writer, reader, job và consumer có owner |
| Expand-contract design | 15% | Thứ tự migration giữ tương thích giữa version |
| Data invariant/backfill | 20% | Idempotent, batchable, concurrency-safe và có validation |
| Rollout/read switch | 15% | Có cohort, flag, observation window và stop condition |
| Rollback/recovery | 15% | Xác định precondition, compatibility và forward-fix |
| Operational evidence | 10% | Dashboard, report, gate và handoff có thể kiểm tra |
| Security/data handling | 10% | Bảo vệ dữ liệu, quyền và audit phù hợp |

Bài thực hành không đạt nếu drop cột legacy trước khi chuyển consumer; chuyển read path trước khi backfill/invariant đạt; dual-write thiếu transaction hoặc consistency mechanism; backfill có thể ghi đè dữ liệu mới; không inventory writer ngoài service; không có rollback/forward-fix; không phát hiện mismatch/telemetry stale; hoặc xóa dữ liệu cần cho recovery mà chưa xác minh. Điểm tổng không bù được lỗi data integrity hay destructive sequencing nghiêm trọng.

## 25. Câu hỏi tự đánh giá

1. Vì sao không drop delivery_address ngay sau khi tạo delivery_addresses?
2. Nếu 4.7.0 vẫn ghi legacy, điều gì xảy ra khi 4.9.0 đọc hoàn toàn từ bảng mới?
3. Vì sao dual-write nên ở cùng transaction khi hai cấu trúc nằm trong một database?
4. Backfill chạy lại cần đặc tính gì để tránh duplicate và overwrite dữ liệu mới?
5. Làm thế nào phát hiện writer ngoài service vẫn cập nhật cột cũ?
6. Vì sao phải theo dõi consumer chạy theo lịch ngày trước contract?
7. Nếu new-read sai nhưng legacy projection đúng, hành động đầu tiên là gì?
8. Khi nào rollback application không an toàn và cần forward-fix?
9. Bằng chứng nào cần có trước khi drop cột cũ?
10. Sau contract, version nào còn được phép làm rollback target?

### Gợi ý đáp án

1. Vì version cũ, worker, report hoặc integration có thể vẫn đọc/ghi cột đó.
2. Ghi mới từ 4.7.0 không xuất hiện ở bảng mới, dẫn đến dữ liệu thiếu hoặc stale.
3. Để hai representation commit/rollback cùng nhau, tránh trạng thái lệch.
4. Upsert idempotent, unique key, checkpoint và điều kiện version.
5. Inventory query/writer, database audit, query telemetry, CDC hoặc trigger.
6. Cửa sổ ngắn không bao phủ consumer ít hoạt động.
7. Hold rollout, tắt new-read flag hoặc fallback legacy theo kế hoạch, rồi điều tra mismatch.
8. Khi schema/dữ liệu mới không tương thích version cũ hoặc credential/permission cũ bị thu hồi.
9. Không còn consumer cũ, invariant đạt, rollback window kết thúc, recovery plan được duyệt và contract approval có evidence.
10. Chỉ version đã được kiểm chứng tương thích schema mới.

## 26. Nguyên tắc cần ghi nhớ

Expand-contract là chuỗi thay đổi có thứ tự. Expand tạo cấu trúc mới mà phiên bản cũ bỏ qua. Compatibility release chuẩn bị code. Dual-write và backfill đưa dữ liệu sang cấu trúc mới trong khi duy trì khả năng quay lại. Validation chứng minh invariant. Read switch chuyển traffic theo checkpoint. Contract chỉ diễn ra sau khi consumer cũ và rollback dependency được loại bỏ có kiểm chứng.

Điểm quyết định không phải chỉ là viết được ALTER TABLE hay chạy xong một batch. Cần chứng minh mọi writer/reader đã được quản lý, dữ liệu mới nhất được giữ, phiên bản cùng tồn tại không xung đột, tải migration nằm trong ngưỡng và mỗi gate có evidence.

Giữ schema cũ trong rollback window giúp khôi phục ứng dụng mà không đảo migration. Khi đã contract và xóa cột cũ, rollback target cũng phải thay đổi: chỉ artifact tương thích schema mới mới được dùng; version cũ cần forward-fix hoặc recovery riêng.

Migration an toàn kết thúc khi cấu trúc mới được xác minh, consumer cũ đã chuyển, dữ liệu và vận hành ổn định, evidence được bàn giao và release owner chấp nhận trạng thái cuối.
