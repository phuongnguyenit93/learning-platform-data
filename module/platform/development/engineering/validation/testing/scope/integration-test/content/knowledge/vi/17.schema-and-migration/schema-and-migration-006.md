# Kiểm tra ứng dụng tương thích trong giai đoạn chuyển đổi schema

## 1. Vấn đề: migration chạy thành công nhưng triển khai vẫn lỗi

Một hệ thống Spring Boot có thể chạy tốt trên máy phát triển, Flyway báo migration thành công và toàn bộ integration test của **phiên bản ứng dụng mới nhất** đều xanh. Thế nhưng khi triển khai lên Kubernetes theo rolling update, một số pod phiên bản cũ vẫn đang nhận request. Chúng đọc hoặc ghi một cột vừa bị đổi tên và bắt đầu trả lỗi SQL. Một consumer Kafka cũ tiếp tục xử lý sự kiện từ backlog; job backfill cập nhật dữ liệu mới nhưng chưa xử lý những thay đổi mà bản cũ vừa ghi. Sau vài phút, người dùng nhìn thấy tên khách hàng cũ dù HTTP API đã trả thành công.

Đây không phải lỗi cú pháp migration. Đó là lỗi **tương thích giữa phiên bản ứng dụng, trạng thái schema và dữ liệu trong khoảng thời gian chuyển đổi**.

Trong chương **Schema và migration**, bài này trình bày cách thiết kế integration test cho yêu cầu:

> Khi triển khai một thay đổi cơ sở dữ liệu, các phiên bản ứng dụng đang thực sự chạy, các worker nền và các consumer có liên quan phải đọc/ghi đúng dữ liệu ở những trạng thái schema mà chúng có thể gặp.

Nội dung thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, nơi người học xây dựng kiểm thử tích hợp với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài trên CI.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt migration **đúng cú pháp** với migration **tương thích khi triển khai nhiều phiên bản**.
2. Xây dựng ma trận ứng dụng cũ/mới × schema trước/đang/sau chuyển đổi.
3. Thiết kế chuỗi `expand → coexist → backfill → cutover → contract` mà không làm hỏng bản cũ.
4. Kiểm tra cách đọc/ghi hai cột trong giai đoạn dual-write và xử lý dữ liệu bị lệch.
5. Viết integration test trên PostgreSQL Testcontainers và Flyway với các mốc migration rõ ràng.
6. Phát hiện lỗi do constraint, transaction, lock, backfill, Kafka consumer hoặc cache dữ liệu khi triển khai.
7. Thiết kế rollback ứng dụng mà không cần rollback schema phá hủy dữ liệu.
8. Đưa các phép kiểm tra trên vào CI dưới dạng quality gate có thể lặp lại.

## 2. Ba loại tương thích phải kiểm tra

Một schema migration có thể làm thay đổi tên cột, kiểu dữ liệu, constraint, index hoặc quan hệ bảng. Ta cần tách ba câu hỏi:

**Tương thích của schema:** các câu SQL/ORM mapping được ứng dụng đang chạy sử dụng có còn hợp lệ hay không?

**Tương thích của dữ liệu:** các giá trị mà một phiên bản ghi có được phiên bản còn lại hiểu đúng, đủ và không bị stale hay không?

**Tương thích trong vận hành:** rolling deployment, backfill, lock, retry, rollback, scheduler và message consumer có thể đồng thời hoạt động mà không gây mất dữ liệu hoặc thời gian ngừng dịch vụ không chấp nhận được hay không?

Ví dụ chuyển `orders.customer_name` thành `orders.customer_display_name`:

- Thêm cột mới và giữ cột cũ có thể đáp ứng *schema compatibility*.
- Nếu bản cũ vẫn cập nhật `customer_name` nhưng bản mới luôn đọc `customer_display_name` đã backfill, dữ liệu có thể stale: *data compatibility* thất bại.
- Nếu thêm `NOT NULL` vào cột mới khi bản cũ còn insert mà không cung cấp giá trị, request bản cũ sẽ lỗi: *operational compatibility* thất bại.

### 2.1. Các lớp bằng chứng

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Flyway `migrate()` không lỗi | Migration chạy được trên database thử nghiệm | Bản cũ vẫn hoạt động, dữ liệu vẫn đúng |
| Hibernate `ddl-auto=validate` xanh | Entity mapping hiện tại khớp schema đủ để validate | Mapping của release cũ khớp schema này |
| Repository test của bản mới xanh | Query của bản mới hoạt động trong phạm vi test | Mixed-version deployment tương thích |
| Old SQL + new SQL cùng chạy trên Postgres | Hai mẫu SQL được test còn hợp lệ | Binary bản cũ và tất cả code paths thật đã được kiểm tra |
| Bản cũ và bản mới cùng xử lý request trên một DB | Một phần coexistence hoạt động | Backfill/race/consumer/rollback đều an toàn |
| CI chạy đủ ma trận phiên bản và failure paths | Có bằng chứng tốt về khả năng triển khai | Không thay thế theo dõi metrics trên production |

Không chọn một test rồi suy luận nó chứng minh toàn bộ ma trận.

## 3. Thay đổi "breaking" trong schema nhìn từ ứng dụng

Những thay đổi dưới đây thường cần thận trọng khi có nhiều phiên bản cùng tồn tại:

| Thay đổi | Rủi ro với code cũ | Rủi ro với code mới |
| --- | --- | --- |
| Đổi tên `customer_name` thành `customer_display_name` ngay | SQL của bản cũ không tìm thấy cột | Bản mới có thể hoạt động riêng, nhưng deploy không an toàn |
| Xóa cột cũ | Entity mapping/repository của bản cũ lỗi | Rollback ứng dụng trở nên khó |
| Thêm cột `NOT NULL` không có default | Bản cũ insert thiếu cột sẽ lỗi | Fixture mới có thể phải viết đủ field |
| Thu hẹp `VARCHAR(500)` còn `VARCHAR(100)` | Giá trị cũ hoặc payload mới bị từ chối/cắt | Dữ liệu có thể không tương thích |
| Chuyển `TEXT` sang `INTEGER` | Câu SQL/serialization cũ lệch kiểu | Chuyển đổi dữ liệu có thể không xác định |
| Đổi unique key | Bản cũ có thể insert giá trị từng được phép | Bản mới cần idempotency/validation mới |
| Xóa enum value | Consumer cũ có thể ghi value đó | Reader mới có thể không parse được dữ liệu cũ |
| Tách một bảng thành hai bảng | Bản cũ vẫn ghi mô hình cũ | Bản mới có thể đọc bản copy chưa đồng bộ |
| Tạo trigger chuyển đổi hai chiều | Có thể giữ compatibility | Rủi ro vòng lặp, thứ tự ghi, giám sát |
| Thêm index | SQL thường vẫn chạy | Lock/resource usage có thể tác động production |

Mức độ rủi ro thực phụ thuộc PostgreSQL version, kích thước bảng, JDBC driver, ORM mapping, transaction mode và topology triển khai. Không khái quát "ADD COLUMN luôn zero-downtime".

### 3.1. Một câu hỏi trước mỗi migration

> Trong lúc cột mới đã tồn tại nhưng các pod cũ vẫn chạy, **mỗi statement SQL thật** từ bản cũ có còn hợp lệ và giữ cùng business semantics không?

Nếu câu trả lời là “không biết”, chưa nên triển khai chỉ dựa vào test bản mới.

## 4. Mô hình thời gian: schema không đổi cùng lúc với mọi ứng dụng

Trong thực tế:

- Flyway migration thường được áp dụng **một lần** tới database được các instance chia sẻ.
- Rolling deployment thay từng instance, không thay mọi instance cùng lúc.
- Consumer, cron job hoặc batch worker có thể sử dụng binary từ release trước.
- Message backlog có thể chứa payload cũ, kể cả sau khi tất cả HTTP pods đều mới.
- Data backfill có thể chạy nhiều phút/giờ; vài rows đã chuyển, vài rows chưa.
- Rollback ứng dụng có thể được kích hoạt khi schema đã được mở rộng.

~~~mermaid
flowchart LR
    A[Schema S0: chỉ cột cũ] --> B[S1: thêm cột mới, nullable]
    B --> C[Coexist: App A và App B]
    C --> D[Backfill + reconcile]
    D --> E[S2: dữ liệu mới đầy đủ, constraint]
    E --> F[Cutover readers]
    F --> G[S3: nới ràng buộc cột cũ]
    G --> H[App D chỉ đọc ghi cột mới]
    H --> I[S4: xóa cột cũ sau khi an toàn]
~~~

Mỗi mũi tên là một **ranh giới cần kiểm thử**, không phải một nút "Run migration" duy nhất.

## 5. Kịch bản xuyên suốt: đổi tên trường khách hàng

Giả sử schema ban đầu:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_name TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

Ứng dụng **A (legacy)**:

~~~sql
INSERT INTO orders (id, customer_name, status)
VALUES (?, ?, ?);

SELECT customer_name
FROM orders
WHERE id = ?;

UPDATE orders
SET customer_name = ?
WHERE id = ?;
~~~

Yêu cầu nghiệp vụ: chuyển tên hiển thị sang cột `customer_display_name` để dần hỗ trợ mô hình dữ liệu mới. Không được mất đơn hàng, không được trả tên cũ/stale, và cần rollback application version nếu phát hiện lỗi sau rolling deployment.

### 5.1. Những điều giả định

- Dùng PostgreSQL, Spring Boot + JDBC/JPA và Flyway.
- Bản A chỉ hiểu cột `customer_name`.
- Các bản mới có thể được thiết kế để làm việc với cả hai cột trong một giai đoạn.
- `customer_name` hiện `NOT NULL`.
- Migration không sửa hoặc xóa dữ liệu khách hàng ngoài yêu cầu chuyển đổi.
- Database là nguồn dữ liệu chung cho các pod/worker; không có downtime bảo trì bắt buộc.

Đây là kịch bản có chủ đích để học **tương thích nhiều bước**; một dự án thực có thể cần hàng rào tenant, audit trail, trigger, CDC hoặc chiến lược khác.

## 6. Expand: thêm khả năng mà không lấy đi contract cũ

### 6.1. Schema S1

Migration Flyway `V2__expand_customer_display_name.sql`:

~~~sql
ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

Cột mới **nullable** và không làm thay đổi cột cũ. Bản A vẫn có thể:

- Insert chỉ `id, customer_name, status`.
- Query/Update `customer_name`.
- Thực thi join/constraint dựa vào cột cũ theo như trước.

Điểm quan trọng: **không** thêm `NOT NULL` cho cột mới ngay khi bản A vẫn có thể insert. Một bản A ghi thiếu `customer_display_name` phải tiếp tục thành công trong S1.

### 6.2. Vì sao rename ngay là breaking?

Không nên bắt đầu bằng:

~~~sql
ALTER TABLE orders
    RENAME COLUMN customer_name TO customer_display_name;
~~~

Nếu pod A tiếp tục chạy SQL `SELECT customer_name ...`, PostgreSQL sẽ báo lỗi không có cột đó. Việc bản mới B đã deploy thành công ở một pod không giải quyết được các pod A còn sống.

**Nguyên tắc expand:** thêm bảng/cột/index/khả năng mới theo cách **bản đang chạy không bị buộc thay đổi ngay**.

### 6.3. Cột nullable mới không có nghĩa dữ liệu mới đầy đủ

Ngay sau `ALTER TABLE`, các row lịch sử thường có:

~~~text
id       customer_name       customer_display_name
O-001    Nguyễn An          NULL
O-002    Trần Bình          NULL
~~~

Vì vậy, B không được phép đọc thẳng `customer_display_name` mà giả định non-null trong S1.

## 7. Thiết kế các phiên bản ứng dụng và trách nhiệm của từng bản

Ta phân biệt bốn “hợp đồng ứng dụng” để tránh rối rắm khi nới constraint:

| Bản | Đọc tên | Ghi tên | Có thể chạy trên |
| --- | --- | --- | --- |
| **A — legacy** | `customer_name` | Chỉ `customer_name` | S0, S1; không phù hợp sau constraint mới |
| **B — compatibility** | `customer_name` là nguồn chính | **Cả hai** cột, cùng transaction | S1, S2, S3; không phù hợp S0/S4 |
| **C — cutover reader** | `customer_display_name` | **Cả hai** cột, cùng transaction | S2, S3; không phù hợp S0/S4 |
| **D — new-only** | `customer_display_name` | Chỉ `customer_display_name` | S3, S4; không phù hợp S0/S1 |

B và C ghi cả hai vì cột cũ vẫn có `NOT NULL` cho tới bước S3. D chỉ ghi mới **sau khi** `customer_name` đã được phép NULL ở S3; nếu triển khai D sớm hơn, `INSERT` có thể bị PostgreSQL từ chối bởi constraint cũ.

Đây là một **ví dụ ma trận có điều kiện**. Nếu ứng dụng có trigger duy trì cột cũ hoặc một cách tương đương, ma trận thay đổi, nhưng phải test logic trigger tương ứng.

### 7.1. Vì sao B đọc tên từ cột cũ trong giai đoạn coexist?

Giả sử backfill đã chép:

~~~text
customer_name = "Nguyễn An"
customer_display_name = "Nguyễn An"
~~~

Sau đó A đổi tên:

~~~sql
UPDATE orders
SET customer_name = 'Nguyễn Anh'
WHERE id = ?;
~~~

Lúc này:

~~~text
customer_name = "Nguyễn Anh"
customer_display_name = "Nguyễn An"  -- stale
~~~

Nếu B đọc ưu tiên cột mới, client nhìn thấy tên cũ. B đọc `customer_name` trong giai đoạn A còn writer, và **dual-write** khi chính B chỉnh sửa. Sau khi không còn A, ta reconcile và mới chuyển sang C đọc cột mới.

**Điểm cốt lõi:** `COALESCE(customer_display_name, customer_name)` chỉ giải quyết giá trị NULL; **không giải quyết** trường hợp cả hai đều non-null nhưng dữ liệu lệch.

### 7.2. Cần tính cả background jobs và consumers

Không được tuyên bố “không còn bản A” chỉ vì mọi HTTP pods mới:

- Kafka consumer A có thể vẫn xử lý retry topic.
- Scheduled worker A có thể khởi động từ CronJob chưa cập nhật image.
- Batch import A có thể viết cột cũ.
- Một deployment phụ hoặc service khác cùng dùng schema có thể chưa được nâng cấp.
- Một rollback tự động có thể đưa A trở lại.

Chỉ khi kiểm kê đầy đủ writer còn hoạt động và khả năng rollback, mới chuyển quyền đọc sang cột mới.

## 8. Dual-write: cả hai giá trị phải nhất quán trong một transaction

### 8.1. Ví dụ cập nhật

Với B/C, câu SQL nên cập nhật cả hai field:

~~~sql
UPDATE orders
SET customer_name = :displayName,
    customer_display_name = :displayName
WHERE id = :orderId;
~~~

Với insert:

~~~sql
INSERT INTO orders(
    id, customer_name, customer_display_name, status
)
VALUES (
    :id, :displayName, :displayName, :status
);
~~~

Nếu cùng database, cùng transaction và một statement, hai cột có tính nguyên tử của **cùng statement**. Nếu service tách hai câu UPDATE, chúng phải tham gia cùng transaction và được kiểm tra rollback khi câu thứ hai lỗi.

### 8.2. Ví dụ Spring service bằng JdbcTemplate

~~~java
@Service
public class CompatibleOrderWriter {

    private final NamedParameterJdbcTemplate jdbc;

    public CompatibleOrderWriter(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void rename(UUID orderId, String newName) {
        int count = jdbc.update("""
                UPDATE orders
                SET customer_name = :name,
                    customer_display_name = :name
                WHERE id = :id
                """,
                Map.of("name", newName, "id", orderId));

        if (count != 1) {
            throw new OrderNotFoundException(orderId);
        }
    }
}
~~~

Ví dụ cần imports tương ứng từ Spring, Java và exception nghiệp vụ của ứng dụng. Với cùng một `UPDATE`, sự nhất quán hai cột được PostgreSQL bảo đảm tại statement boundary; `@Transactional` vẫn hữu ích khi method còn nhiều DB writes khác.

### 8.3. Dual-write giữa hai hệ thống khác với dual-write trong một database

Nếu chuyển sang **bảng khác, database khác hoặc Kafka topic**, hai writes không còn nhất thiết thuộc cùng local database transaction. Gọi:

~~~java
repository.save(order);
kafkaTemplate.send("order-updated", event);
~~~

không tạo atomic commit giữa PostgreSQL và Kafka chỉ vì có `@Transactional` JDBC. Khi cần consistency giữa hệ thống, hãy thiết kế transactional outbox, CDC hoặc idempotent reconciliation có kiểm soát.

### 8.4. Test một writer lỗi ở giữa

Với mô hình hai statements:

~~~text
BEGIN
  UPDATE orders SET customer_name = 'Mới'
  INSERT INTO display_name_history ...  -- cố ý gây constraint error
ROLLBACK
~~~

Integration test phải xác nhận **cả thay đổi cột cũ lẫn bảng phụ đều rollback**. Nhưng nếu test method cũng được Spring TestContext bao bằng `@Transactional`, nó có thể vô tình che transaction boundary của service. Khi mục tiêu là commit/rollback thực, test nên gọi service qua Spring proxy và quan sát từ transaction độc lập sau operation.

## 9. Backfill: chuyển dữ liệu lịch sử trong lúc writer vẫn chạy

### 9.1. Mục tiêu

Backfill sao chép tên cũ sang cột mới cho những rows chưa có hoặc bị lệch:

~~~sql
UPDATE orders
SET customer_display_name = customer_name
WHERE customer_display_name IS DISTINCT FROM customer_name;
~~~

`IS DISTINCT FROM` của PostgreSQL là so sánh **null-safe**:

- Nếu mới `NULL` và cũ non-null → row được cập nhật.
- Nếu hai giá trị bằng nhau → không cập nhật vô ích.
- Nếu cả hai NULL → không coi là khác nhau.

Câu SQL này hợp về semantics khi `customer_name` là **nguồn chuẩn** trong giai đoạn coexist. Không tiếp tục chạy nó sau khi C/D chuyển nguồn chuẩn sang cột mới và có thể bắt đầu ghi giá trị mới khác biệt có chủ đích.

### 9.2. Không chạy một UPDATE khổng lồ không kiểm soát

Trên bảng hàng triệu rows, một transaction cập nhật toàn bộ có thể:

- Giữ row locks kéo dài và cạnh tranh với request.
- Tạo WAL, replication lag và autovacuum pressure.
- Tăng connection pool pressure.
- Gây timeout cho API, consumer hoặc backup.
- Khó pause/resume khi triển khai gặp sự cố.

Một cách batch hóa ở PostgreSQL:

~~~sql
WITH batch AS (
    SELECT id
    FROM orders
    WHERE customer_display_name IS DISTINCT FROM customer_name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET customer_display_name = o.customer_name
FROM batch
WHERE o.id = batch.id
RETURNING o.id;
~~~

Chạy mỗi batch trong một transaction riêng, ghi metric số rows và thời gian xử lý, dừng khi không còn rows cần sync hoặc theo policy. `SKIP LOCKED` giúp không chờ rows đang bị transaction khác khóa, nhưng một lần chạy trả 0 rows **không chứng minh mọi row đã đồng bộ** nếu vẫn có locks/writers đang hoạt động. Cần vòng reconcile và kiểm tra sau khi old writers đã dừng.

### 9.3. Backfill không được phụ thuộc vào thứ tự tình cờ

Một số chiến lược dùng cursor `id > lastId`. Điều này tốt cho quét dữ liệu lịch sử nhưng **không tự bảo vệ** rows có ID thấp bị old writer cập nhật sau khi cursor đã vượt qua.

Cách sửa: sau khi tất cả old writers đã ngừng, chạy **reconciliation scan** trên toàn tập và kiểm tra:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_display_name IS DISTINCT FROM customer_name;
~~~

Chỉ được cutover nếu metric drift bằng 0 theo thời điểm/điều kiện ổn định đã xác định. Nếu vẫn có writer cũ, count=0 tại một khoảnh khắc không phải bằng chứng đủ cho tương lai.

### 9.4. Resume và retry

Backfill job nên:

- Có thể chạy lại mà không ghi dữ liệu sai.
- Có batch size và retry/backoff có giới hạn.
- Ghi dấu tiến độ và số rows đã xử lý.
- Không giữ một transaction xuyên cả triệu rows.
- Có cơ chế pause/resume và cleanup.
- Dùng key và predicate rõ ràng; tránh ghi đè dữ liệu thuộc nguồn chuẩn mới sau cutover.
- Có metric replication lag, deadlocks, lock wait và thời gian query.

**Idempotent backfill** không có nghĩa chạy một lần là đủ khi old writers tiếp tục ghi. Nó nghĩa là chạy lại không làm tình trạng xấu hơn và có thể reconcile dần về trạng thái đúng.

## 10. Cutover: chuyển nguồn đọc sau khi không còn writer cũ

### 10.1. Điều kiện vào giai đoạn C

Trước khi triển khai C đọc `customer_display_name`:

1. Schema S1 đã tồn tại trên database thật.
2. Tất cả writer A đã được thay thế bằng B, bao gồm HTTP pods, jobs và consumers.
3. Khả năng rollback về A đã được vô hiệu hóa theo quy trình, hoặc có chiến lược rollback giữ tương thích.
4. Backfill/reconciliation đã hoàn tất.
5. Query drift cho thấy hai cột trùng nhau ở mốc ổn định.
6. B đã dual-write đúng và có integration test được chạy trên PostgreSQL.
7. Dashboard đang theo dõi lỗi, drift, latency và queue backlog.

Sau đó, C có thể đọc `customer_display_name` nhưng vẫn **dual-write** để cột cũ `NOT NULL` không gây lỗi.

### 10.2. Không đẩy cutover chỉ bằng feature flag nếu schema chưa sẵn sàng

Một flag `read_new_customer_name=true` có thể giúp bật/tắt logic đọc trong code đã deploy, nhưng:

- Flag không tự tạo cột.
- Flag không giải quyết data drift.
- Flag không làm writer A biến mất.
- Flag không đảm bảo giá trị mới đã được backfill.
- Flag khác nhau giữa pods có thể làm khách hàng thấy dữ liệu khác nhau.

Feature flag là công cụ điều khiển chuyển pha, không phải chứng nhận compatibility.

### 10.3. Test read consistency

Một bài test cần dữ liệu lịch sử, mới và dữ liệu vừa cập nhật:

~~~text
Given:
  Row A tồn tại từ trước S1, customer_display_name ban đầu NULL.
  Row B được tạo bởi B: cả hai cột bằng nhau.
  Row C từng được A cập nhật sau một batch backfill.
When:
  Dừng toàn bộ old writers.
  Chạy reconcile đến khi drift=0.
  Triển khai/bật C đọc cột mới.
Then:
  API trả đúng tên của A, B, C.
  Các rows đều có tên mới non-null.
  Updates mới qua C giữ hai cột đồng bộ.
~~~

Không chỉ assert các rows được B tạo; dữ liệu lịch sử và rows do A cập nhật là nơi dễ xuất hiện lỗi.

## 11. Contract: siết constraint và xóa cột cũ theo nhiều giai đoạn

### 11.1. S2 — đảm bảo cột mới non-null

Sau khi không còn A và backfill xong, có thể thêm constraint:

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT orders_display_name_nn
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT orders_display_name_nn;
~~~

Trong PostgreSQL, `NOT VALID` cho phép hoãn việc kiểm tra **rows lịch sử**, nhưng constraint CHECK vẫn có thể được áp dụng cho những rows mới/được cập nhật. Vì vậy **không** thêm constraint này khi A vẫn insert mà chỉ điền cột cũ!

Nếu muốn biến cột thành `NOT NULL` chính thức, có thể:

~~~sql
ALTER TABLE orders
    ALTER COLUMN customer_display_name SET NOT NULL;
~~~

Khả năng PostgreSQL tận dụng CHECK đã validate để tránh kiểm tra lại toàn bảng phụ thuộc phiên bản/kế hoạch thực thi; dù vậy thao tác DDL vẫn có thể cần lock. Cần thử trên schema và dữ liệu đại diện, đặt giới hạn lock/statement timeout phù hợp và kiểm tra replication impact.

Một migration V3 chỉ nên chạy **sau khi** batch backfill và precondition monitoring đạt yêu cầu; không nối V2 với V3 rồi mặc định chạy cả hai trong cùng lần deploy khi table chứa dữ liệu lịch sử chưa chuyển.

### 11.2. S3 — nới constraint của cột cũ

Đến lúc chuẩn bị D chỉ ghi cột mới:

~~~sql
ALTER TABLE orders
    ALTER COLUMN customer_name DROP NOT NULL;
~~~

Tại sao? Nếu `customer_name` vẫn `NOT NULL` mà D chạy:

~~~sql
INSERT INTO orders(id, customer_display_name, status)
VALUES (?, ?, ?);
~~~

PostgreSQL sẽ từ chối vì D không cung cấp `customer_name`. Đây là rủi ro chuyển đổi schema rất dễ bị bỏ sót trong unit test.

Khi schema S3 có cột cũ nullable và cột mới NOT NULL, cả C (dual-write) và D (new-only) có thể chạy trong quá trình rolling update.

### 11.3. S4 — chỉ xóa cột cũ khi mọi code không còn phụ thuộc

Khi mọi C và B đã biến mất, rollback sẽ chỉ quay về release tương thích với S3/S4, và đã xác nhận không còn query cũ:

~~~sql
ALTER TABLE orders
    DROP COLUMN customer_name;
~~~

**Không** drop sớm trong lúc C vẫn dual-write cột cũ: C sẽ lỗi ngay cả khi đọc mới đã đúng.

Ngoài ứng dụng, phải kiểm tra SQL của dashboard, BI, ETL, stored procedures, cron, database views, data export và downstream CDC connector. Một số hệ thống không phải Spring app vẫn dùng tên cột cũ.

### 11.4. Trạng thái schema và release hợp lệ

| Giai đoạn | Schema | Release có thể phục vụ request | Điều cấm |
| --- | --- | --- | --- |
| P0 | S0: chỉ cột cũ NOT NULL | A | Đẩy B/C/D trước khi expand |
| P1 | S1: cột mới nullable | A và B | B đọc cột mới như nguồn chuẩn khi A còn ghi |
| P2 | S1, backfill đang chạy | A và B | Thêm NOT NULL mới khi A chưa ngừng |
| P3 | S2: cột mới NOT NULL | B và C | Rollback về A |
| P4 | S3: cột cũ nullable, cột mới NOT NULL | C và D | Drop cột cũ khi C còn dual-write |
| P5 | S4: chỉ cột mới | D | Rollback về B/C/A |

Một bản release có thể được triển khai nhiều mốc, nhưng nguyên tắc là **chỉ rollout code tương thích với schema hiện có và trạng thái dữ liệu tại thời điểm đó**.

## 12. Ma trận kiểm thử không chỉ là hai ô “old/new”

### 12.1. Đơn vị của ma trận

Nên biểu diễn:

~~~text
(app release,
 schema state,
 data state,
 background writer version,
 traffic / request type)
    → expected behavior
~~~

Hai test có cùng app và schema nhưng khác data state có thể cho kết quả trái ngược. Ví dụ B hoạt động khi `customer_display_name=NULL`, nhưng C chỉ an toàn sau reconcile.

### 12.2. Ma trận tối thiểu

| App / Schema | S0 cũ | S1 expanded | S2 dữ liệu/constraint mới | S3 old nullable | S4 old dropped |
| --- | --- | --- | --- | --- | --- |
| A legacy | PASS | PASS | FAIL/không cho chạy | FAIL/không cho chạy | FAIL |
| B compat, đọc cũ/dual-write | FAIL | PASS | PASS | PASS | FAIL |
| C đọc mới/dual-write | FAIL | Chưa cutover | PASS | PASS | FAIL |
| D chỉ cột mới | FAIL | Chưa deploy | FAIL vì old NOT NULL | PASS | PASS |

Ô **PASS** là yêu cầu cần test, không phải kết quả mặc định. Ô “không cho chạy” chỉ giai đoạn bị cấm bởi rollout contract. Không cần tìm cách ép mọi bản chạy trên mọi schema nếu chiến lược deploy không hứa hỗ trợ tổ hợp đó; nhưng phải xác minh rằng orchestrator **không đưa phiên bản sai vào giai đoạn sai**.

### 12.3. Test input data đa dạng

Cần ít nhất:

- Row lịch sử chưa backfill (new column NULL).
- Row đã backfill (cả hai bằng nhau).
- Row do B dual-write tạo.
- Row do A sửa sau backfill (có drift).
- Row có Unicode/diacritics như `Nguyễn Thị Ánh`.
- Row có chuỗi rỗng, khoảng trắng hoặc chiều dài giới hạn theo business rules.
- Row có dấu nháy hoặc ký tự đặc biệt để xác minh parameter binding.
- Row có concurrent update hoặc race trong lúc backfill.
- Row được soft-delete hoặc thuộc tenant khác nếu ứng dụng dùng multi-tenancy.

Đừng dùng fixture có đúng một row chuẩn, vì nó thường không phát hiện drift và constraint compatibility.

## 13. Testcontainers + Flyway: tái tạo các mốc migration thật

### 13.1. Vì sao dùng PostgreSQL thật?

Một migration có thể khác biệt đáng kể giữa PostgreSQL và H2 về:

- `ALTER TABLE`, `NOT VALID`, `VALIDATE CONSTRAINT`.
- Locking và `FOR UPDATE SKIP LOCKED`.
- `CREATE INDEX CONCURRENTLY`.
- JSONB, UUID, collation, generated columns.
- Transaction và constraint behavior.
- Row count, query plan và replication-related effects.

Vì vậy, **migration compatibility test cho PostgreSQL production nên chạy PostgreSQL Testcontainers**. H2 có thể phù hợp cho một số unit/fast tests nhưng không phải oracle cho DDL PostgreSQL.

### 13.2. Dependencies gợi ý

Dưới đây là fragment Maven mang tính minh họa cho dự án Spring Boot quản lý versions:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-core</artifactId>
  </dependency>
  <dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-database-postgresql</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Ở các hệ Flyway mới hơn, database-specific module cho PostgreSQL có thể cần thiết; hãy quản lý versions theo BOM và cấu hình dependency chính thức đang dùng. Tên lớp `org.flywaydb.core.Flyway`, `org.testcontainers.containers.PostgreSQLContainer` và `JdbcTemplate` trong ví dụ áp dụng khi dependencies tương thích.

### 13.3. Các migration version minh họa

~~~text
db/migration/
  V1__create_orders.sql
  V2__expand_customer_display_name.sql
  V3__enforce_display_name_not_null.sql
  V4__make_legacy_name_nullable.sql
  V5__drop_customer_name.sql
~~~

**Không chạy V3/V4/V5 tự động chỉ vì V2 đã triển khai.** Trong hệ thống thật, các migration này phải nằm trong release artifacts theo từng đợt và/hoặc được kiểm soát bởi deployment gate. Đặt các script chưa được phép chạy vào cùng classpath mà startup Flyway mặc định migrate tới latest là một rủi ro lớn.

Backfill thường là **job riêng** giữa V2 và V3, có metrics và retry, chứ không nên giả định một migration SQL lớn luôn hoàn tất nhanh trong startup của một pod.

### 13.4. Migration V1: schema legacy

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_name TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

### 13.5. Migration V2: expand

~~~sql
ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

### 13.6. Migration V3: chỉ sau reconciliation

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT orders_display_name_nn
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT orders_display_name_nn;

ALTER TABLE orders
    ALTER COLUMN customer_display_name SET NOT NULL;
~~~

### 13.7. Migration V4 và V5: sau những release tương ứng

~~~sql
-- V4__make_legacy_name_nullable.sql
ALTER TABLE orders
    ALTER COLUMN customer_name DROP NOT NULL;
~~~

~~~sql
-- V5__drop_customer_name.sql
ALTER TABLE orders
    DROP COLUMN customer_name;
~~~

**Cảnh báo thực hành:** ví dụ có năm migrations để thể hiện mốc. Trong test một migration chạy trên **database mới hoàn toàn**, V1→V5 đều có thể thành công dù không có traffic; điều đó không chứng minh V3 an toàn khi còn A. Test compatibility cần dừng ở từng target version, chèn data và mô phỏng writer tương ứng.

## 14. JUnit kiểm tra SQL cũ và mới trên expanded schema

### 14.1. Mục tiêu của test

Với S1 (Flyway target 2), chạy các câu SQL tiêu biểu cho A và B trên **cùng PostgreSQL**:

1. A insert thiếu cột mới vẫn thành công.
2. A select/update cột cũ vẫn thành công.
3. B insert và update cả hai cột.
4. Dữ liệu của B có hai giá trị nhất quán.
5. Hàng do A tạo có `customer_display_name=NULL` như kỳ vọng, không làm test crash.

### 14.2. Code JUnit Jupiter + Testcontainers

~~~java
package com.example.shop.migration;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ExpandSchemaCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void oldAndCompatibilityWritersWorkOnExpandedSchema() {
        var dataSource = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());

        Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .target("2")
                .load()
                .migrate();

        JdbcTemplate jdbc = new JdbcTemplate(dataSource);

        UUID oldId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO orders(id, customer_name, status)
                VALUES (?, ?, ?)
                """,
                oldId, "Nguyễn An", "CREATED");

        String oldName = jdbc.queryForObject(
                "SELECT customer_name FROM orders WHERE id = ?",
                String.class, oldId);

        assertThat(oldName).isEqualTo("Nguyễn An");

        String newColumnForOldRow = jdbc.queryForObject(
                """
                SELECT customer_display_name
                FROM orders WHERE id = ?
                """,
                String.class, oldId);

        assertThat(newColumnForOldRow).isNull();

        UUID compatibleId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO orders(
                    id, customer_name, customer_display_name, status
                ) VALUES (?, ?, ?, ?)
                """,
                compatibleId, "Trần Bình", "Trần Bình", "CREATED");

        String[] both = jdbc.queryForObject(
                """
                SELECT customer_name, customer_display_name
                FROM orders WHERE id = ?
                """,
                (rs, rowNum) -> new String[] {
                    rs.getString(1), rs.getString(2)
                },
                compatibleId);

        assertThat(both).containsExactly("Trần Bình", "Trần Bình");
    }
}
~~~

**Điều kiện:** có đúng các migration `V1`/`V2` trên test classpath, các versions cao hơn không bị áp dụng do Flyway target, và dependency JDBC/Testcontainers đã sẵn sàng. Đây là một bài test SQL compatibility ở **database boundary**, không chạy bản A/B dưới dạng binary thật. Do đó không được xem nó là thay thế cho test release image.

### 14.3. Nếu cả ứng dụng dùng Spring TestContext thì sao?

Có thể dùng `@SpringBootTest` hoặc `@JdbcTest` + `@AutoConfigureTestDatabase(replace=NONE)` và cấu hình PostgreSQL Testcontainers. Tuy nhiên, khi cần một test lần lượt migrate từ S0→S1→S2 trên **cùng database**, quản lý Flyway tường minh trong một test class như ví dụ trên thường dễ hiểu hơn là để Spring Boot tự migrate tới latest khi context khởi động.

Nếu test dùng `@SpringBootTest`, phải bảo đảm:

- Application không tự kích hoạt migrations V3/V4/V5 ngoài kịch bản.
- Spring context không giữ connection pool tới container đã dừng.
- Không có scheduler/consumer nền ghi vào bảng trước khi test fixture sẵn sàng.
- Test setup có database ownership rõ ràng.

## 15. Test bắt lỗi stale data sau backfill

### 15.1. Sự cố cần tái hiện

Trình tự:

~~~text
1. Schema S1, A và B cùng chạy.
2. Backfill copy customer_name → customer_display_name.
3. A cập nhật customer_name cho một order.
4. Cột mới trở nên stale.
5. B phải tiếp tục đọc old field hoặc chờ reconcile trước cutover.
~~~

### 15.2. Test hồi quy SQL có chủ đích

~~~java
@Test
void oldWriterAfterBackfillCreatesDriftUntilReconciled() {
    UUID id = UUID.randomUUID();

    jdbc.update("""
            INSERT INTO orders(
                id, customer_name, customer_display_name, status
            ) VALUES (?, ?, ?, ?)
            """,
            id, "Tên cũ", "Tên cũ", "CREATED");

    // Giả lập SQL của release A chạy sau backfill.
    jdbc.update("""
            UPDATE orders SET customer_name = ?
            WHERE id = ?
            """,
            "Tên đã sửa", id);

    Integer driftBefore = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            Integer.class, id);

    assertThat(driftBefore).isEqualTo(1);

    // Reconciliation khi old field vẫn là nguồn chuẩn.
    jdbc.update("""
            UPDATE orders
            SET customer_display_name = customer_name
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            id);

    Integer driftAfter = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            Integer.class, id);

    assertThat(driftAfter).isZero();
}
~~~

Đây là **method minh họa bổ sung** vào class có `JdbcTemplate jdbc` và S1 đã chuẩn bị (ví dụ setup trong `@BeforeEach` hoặc fixture wrapper). Nó không phải method chạy độc lập nếu thiếu setup schema. Mục đích là xác minh logic drift/reconcile, **không** khẳng định một lần reconcile là đủ khi A vẫn tiếp tục ghi.

### 15.3. Chạy backfill nhiều lần

Test cần assert:

- Lần đầu thay đúng rows khác biệt.
- Lần hai không đổi những rows đã đồng bộ.
- Nếu A ghi mới, lần reconcile kế tiếp phát hiện drift.
- Trong trường hợp concurrent updates, cuối cùng không có rows stale **sau khi đã dừng A** và chạy reconcile tới trạng thái ổn định.
- Job không ghi sang tenant khác hoặc rows đã chuyển sang nguồn chuẩn mới sau cutover.

Không ép hai giá trị giống nhau sau khi business requirements đã thay đổi và cột mới được phép khác cột cũ có chủ đích.

## 16. Test contract: constraint mới phải được bật đúng thời điểm

### 16.1. Test âm: A không thể ghi khi new NOT NULL đã có

Sau V3, thử câu SQL của A:

~~~java
assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO orders(id, customer_name, status)
        VALUES (?, ?, ?)
        """,
        UUID.randomUUID(), "Tên từ bản cũ", "CREATED"))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

Nếu SQL schema S2 có `customer_display_name NOT NULL`, test này cho thấy **vì sao A bị cấm** tại S2. Đây là kiểm thử guardrail, không phải test được mong đợi PASS cho tổ hợp A/S2.

Với PostgreSQL, sau statement vi phạm constraint trong một transaction, transaction có thể ở trạng thái aborted. Không tiếp tục các assertion DB trong cùng transaction đã lỗi; tách test/transaction hoặc để rollback xong trước khi query.

### 16.2. Test âm: D chưa thể insert trước V4

Ở S2, cột cũ `customer_name` vẫn `NOT NULL`:

~~~java
assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO orders(id, customer_display_name, status)
        VALUES (?, ?, ?)
        """,
        UUID.randomUUID(), "Tên mới", "CREATED"))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

Sau V4, cùng câu insert này phải thành công. Đó là test xác nhận **rào cản chuyển pha** D/S2 → D/S3.

### 16.3. Test không nên dùng cùng một database đã chạy tới V5

Để so sánh các mốc, dùng:

- Database/schema riêng cho mỗi phase.
- Hoặc một test workflow lần lượt áp dụng migration và ghi nhận assertions trước/sau.
- Không reset schema production-like bằng `flyway.clean()` nếu connection có thể trỏ vào dữ liệu dùng chung.
- Trong Testcontainers disposable database, clean có thể được cho phép trong test rõ ràng, nhưng nên ưu tiên container/schema mới để tránh nhầm phạm vi.

Dựa vào `flyway_schema_history` để biết version đã thực sự được áp dụng, không suy ra trạng thái schema từ tên image của ứng dụng.

## 17. Kiểm thử binary thật: không chỉ test SQL được viết lại

### 17.1. Vì sao phải giữ một artifact release cũ?

Một test JUnit trong repository của bản B có thể viết lại SQL của A theo trí nhớ. Nhưng bản A thực sự có thể sử dụng:

- Hibernate entity mapping yêu cầu cột cũ ở nhiều query.
- Native SQL trong reporting.
- Startup `ddl-auto=validate`.
- Scheduler cập nhật bảng khác.
- Một SQL projection hoặc stored procedure không được test mô phỏng.

Vì vậy, đối với thay đổi có rủi ro cao, CI nên lấy **artifact/image A đã phát hành thật**, không recompile source A từ branch hiện tại.

### 17.2. Sơ đồ coexistence test qua HTTP

~~~mermaid
flowchart TD
    T[JUnit orchestrator] --> M[Flyway migrator đến S1]
    M --> PG[(PostgreSQL Testcontainer)]
    T --> OLD[Container App A release image]
    T --> NEW[Container App B candidate image]
    OLD --> PG
    NEW --> PG
    T --> OA[HTTP API A: create/update/read]
    T --> NA[HTTP API B: create/update/read]
    OA --> OLD
    NA --> NEW
    T --> V[SQL probe + drift assertions]
    V --> PG
~~~

Hai app containers phải cùng dùng một Postgres instance (qua Testcontainers network alias hoặc kết nối Docker hợp lệ) và cùng schema S1. Chúng không được tự chạy migration latest khi startup; migration test orchestrator phải kiểm soát version.

### 17.3. Phương pháp chạy hai phiên bản

Một quy trình test thực tế:

1. Start PostgreSQL Testcontainer và đợi readiness.
2. Chạy Flyway tới S1 (V2) bằng migrator riêng.
3. Start app A image với DB URL trỏ vào container và **disable startup migration** cho A nếu không nằm trong quyền sở hữu của nó.
4. Start app B image với cùng DB, cấu hình dual-write/read-old.
5. Chờ HTTP readiness của cả A và B.
6. Tạo order qua A, đọc qua B.
7. Tạo order qua B, đọc qua A.
8. Update qua A sau một vòng backfill, xác nhận drift và behavior đọc của B còn đúng.
9. Reconcile, dừng A, bật test C đọc mới.
10. Assert DB rows, transaction invariants và error logs.
11. Teardown apps, DB, mạng test.

Mỗi app cần **readiness probe** thực, không chỉ xác nhận container process đã khởi động. SQL compatibility test bổ sung rất hữu ích, nhưng không thay bước này khi yêu cầu là deployment compatibility.

### 17.4. Một giới hạn của Testcontainers image matrix

Để test với binary A thật, CI phải có quyền kéo artifact/image A, cấu hình secrets an toàn và quản lý version pinning rõ. Nếu artifact không khả dụng, nên ghi **coverage gap** thay vì tuyên bố old/new compatibility đã được chứng minh.

Không đưa production credentials/PII vào test containers; dùng secrets giả/fixture synthetic và database cô lập.

## 18. Mixed-version tests cần xác minh hành vi nghiệp vụ

### 18.1. Test chéo hai chiều

Một kịch bản mạnh:

~~~text
Given:
  PostgreSQL S1, A và B sẵn sàng.
When:
  A tạo order X.
Then:
  B đọc X đúng customer_name từ old source.
When:
  B đổi tên order X.
Then:
  A đọc được tên mới.
When:
  A đổi tên order X lần nữa.
Then:
  B vẫn đọc đúng tên do A cập nhật.
Finally:
  Kiểm tra drift được quan sát/reconcile theo policy.
~~~

Điểm khó là **A không cập nhật cột mới**, vì thế B phải đọc cột cũ cho tới khi old writers biến mất. Nếu chỉ test B tạo rồi B đọc, sẽ bỏ sót rủi ro cơ bản nhất.

### 18.2. Test old consumer với dữ liệu của new writer

Nếu Kafka event handler A vẫn chạy:

- Một B API request có thể tạo row có cả hai cột.
- Consumer A nhận event và update riêng cột cũ.
- B tiếp tục phải nhìn thấy dữ liệu theo nguồn chuẩn cũ.
- Sau khi consumer A được nâng cấp và backlog/processing được ổn định, mới reconcile và cutover.

Consumer phải tạo fixture đã commit trước khi xử lý ở transaction khác; dùng eventId/orderId riêng và polling có deadline để chờ business state, không dựa vào `Thread.sleep`.

### 18.3. DTO/API contract khác schema contract

Một schema column rename không nhất thiết phải đổi JSON field. Nếu API cũ trả:

~~~json
{
  "customerName": "Nguyễn An"
}
~~~

schema mới có thể vẫn phục vụ JSON `customerName` để giữ API compatibility. Đổi schema và đổi public HTTP contract cùng lúc sẽ nhân rủi ro và cần versioning ở cả hai tầng. Integration test nên phân biệt:

- SQL/ORM mapping compatibility.
- HTTP JSON contract compatibility.
- Kafka event schema compatibility.
- Database migration compatibility.

Đừng dùng tên cột mới làm lý do tự động đổi mọi field của external API.

## 19. Schema migration và JPA/Hibernate

### 19.1. Một mapping JPA mới có thể không chạy trên schema cũ

Bản B:

~~~java
@Entity
@Table(name = "orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_name")
    private String customerName;

    @Column(name = "customer_display_name")
    private String customerDisplayName;
}
~~~

Nếu deploy B lên S0, Hibernate có thể báo lỗi khi `ddl-auto=validate` hoặc khi truy vấn entity vì cột mới chưa tồn tại. Vì vậy **schema expand trước, code B sau**.

### 19.2. `ddl-auto=update` không phải deployment plan

Không dùng Hibernate auto-update làm phương án kiểm soát production migration khi cần rolling compatibility:

- Auto-update không thay thế versioned migration audit.
- Không bảo đảm xử lý dữ liệu/backfill/rolling coexistence.
- Dễ phát sinh khác biệt giữa các môi trường.
- Có thể thiếu quy trình lock/timeout/rollback rõ ràng.

Trong integration test migration, nên dùng **chính Flyway/Liquibase migrations được triển khai**; có thể dùng `ddl-auto=validate` để phát hiện mapping/schema mismatch, không để Hibernate tự sửa schema rồi che lỗi migration.

### 19.3. JPA persistence context che thay đổi từ old writer

Một test trong cùng transaction:

~~~java
OrderEntity order = entityManager.find(OrderEntity.class, id);

// Một connection khác cập nhật customer_name.
String name = order.getCustomerName();
~~~

Có thể vẫn đọc giá trị cũ trong persistence context, bởi Hibernate quản lý entity và identity map. Để kiểm tra **cross-version writes**, dùng transaction/connection độc lập rồi `refresh` hoặc `clear`/query lại đúng thời điểm. Hiểu isolation level: PostgreSQL `READ COMMITTED` và `REPEATABLE READ` có snapshot semantics khác nhau.

Một API test chạy qua hai HTTP app containers tự nhiên có các persistence contexts khác nhau, nhưng vẫn phải tránh cache/application-level stale data.

## 20. DDL locks và online migration cũng phải được test

### 20.1. Metadata change không có nghĩa không lock

Các thao tác `ALTER TABLE` trên PostgreSQL có thể yêu cầu table locks. Dù thay đổi metadata nhỏ, một transaction dài đang giữ lock cũng có thể làm migration chờ; trong thời gian đó các request khác có thể bị ảnh hưởng do lock queue.

Đo trên PostgreSQL thật với dữ liệu representative:

- Thời gian lấy lock.
- Thời gian statement thực thi.
- Số request bị chặn/chậm.
- WAL/replication lag.
- Deadlock và `lock_timeout`.
- Tác động lên connection pool.

Không chạy stress test destructive trên production database để “xác minh trực tiếp”; dùng môi trường kiểm thử có tải và dữ liệu phù hợp.

### 20.2. Giới hạn lock và statement time

Trong môi trường kiểm thử hoặc migration được thiết kế có kiểm soát:

~~~sql
SET lock_timeout = '3s';
SET statement_timeout = '30s';

ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

Đây là **ngưỡng minh họa**, không phải giá trị khuyến nghị chung. Cần hiểu phạm vi session/transaction và loại DDL trước khi chọn số. Nếu migration fail vì lock timeout, pipeline phải báo lỗi rõ, không chạy tiếp startup với schema nửa chừng như thể đã hoàn tất.

### 20.3. Tạo index concurrent

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_display_name
    ON orders(customer_display_name);
~~~

Trong PostgreSQL, `CREATE INDEX CONCURRENTLY` không được chạy bên trong một transaction block thông thường. Công cụ migration như Flyway có cách cấu hình script không chạy trong transaction (ví dụ metadata/config tương thích tùy bản), hoặc chạy theo một operation riêng có kiểm soát.

Test migration phải chạy đúng mode: nếu test tự chạy câu SQL trực tiếp bên ngoài transaction còn production Flyway gom script vào transaction, test xanh có thể không phản ánh deployment thật.

### 20.4. Constraint validation có thể tốn tài nguyên

`VALIDATE CONSTRAINT` cần kiểm tra dữ liệu lịch sử. `SET NOT NULL` cũng có yêu cầu lock/scan tùy trạng thái và phiên bản PostgreSQL. Do đó:

- Backfill và kiểm tra drift trước.
- Không bật constraint mới khi old writers còn tồn tại.
- Thử migration trên table representative.
- Có metrics/dừng có kiểm soát khi replication lag hoặc latency vượt ngưỡng.
- Không tạo thêm index/constraint “cho chắc” trong cùng release mà không đánh giá.

## 21. Phối hợp với Kafka, outbox và CDC

### 21.1. Consumer cũng là một phiên bản ứng dụng

Một Kafka consumer phiên bản A có thể tiếp tục đọc những message đã publish từ trước. Khi nó cập nhật database:

~~~sql
UPDATE orders SET customer_name = ? WHERE id = ?;
~~~

thì nó vẫn thuộc nhóm old writers. Hãy kiểm kê cả message handlers, không chỉ REST pods.

### 21.2. Transactional outbox giúp bảo vệ event khi đổi schema

Nếu service B ghi order và outbox cùng transaction PostgreSQL:

~~~text
BEGIN
  UPDATE orders SET old_col=?, new_col=?
  INSERT INTO outbox_events(event_id, payload_version, ...)
COMMIT
~~~

thì test có thể xác minh order và outbox hoặc cùng commit hoặc cùng rollback. Nhưng outbox publisher và Kafka là các transaction/lifecycle riêng; cần kiểm tra serialization/event schema backward compatibility nếu consumer cũ vẫn hoạt động.

### 21.3. CDC connector có thể phụ thuộc tên cột cũ

Nếu Debezium/CDC pipeline đọc `customer_name`, việc drop column có thể phá downstream sink ngay cả khi toàn bộ Spring Boot pods đã nâng cấp. Trước S4, phải có test hoặc xác nhận thích hợp về:

- Schema evolution của CDC record.
- Consumer compatibility khi field bị xóa/đổi tên.
- Replay historical messages.
- Mapping transformations/sink schema.
- Order of operations khi connector restart.

Một đơn vị CI chỉ biết Maven tests trong một service không thể tự khẳng định toàn bộ CDC consumers đã tương thích nếu không có dữ liệu/artifact kiểm chứng.

### 21.4. Version hóa event contract độc lập

Không buộc event consumer cũ hiểu trường mới bằng suy đoán. Nếu thêm một field optional, kiểm tra consumer cũ bỏ qua/đọc đúng theo serializer/schema registry contract. Nếu xóa field required, dùng event version mới hoặc adapter thích hợp. Mức độ tương thích event schema là bài toán **khác** với tương thích SQL schema, dù chúng có thể cần triển khai đồng thời.

## 22. Rollback ứng dụng không giống rollback schema

### 22.1. Đừng tự động hoàn tác migration phá hủy dữ liệu

Giả sử B phát hiện bug, S1 đã thêm cột mới. Rollback B→A thường an toàn vì A vẫn dùng `customer_name`.

Nhưng sau S2, cột mới `NOT NULL`, A không thể insert; sau S4, cột cũ đã bị drop, A không thể đọc. Rollback về A ở những mốc này **không hợp lệ** nếu không có một chiến lược phục hồi riêng và bằng chứng tương thích.

### 22.2. Rollback horizon

Trước từng phase, xác định:

- Các release nào được phép rollback tới.
- Schema minimum/maximum của những release đó.
- Cột/index/constraint nào phải được giữ.
- Data transformations có đảo ngược được không.
- Khi nào rollback chuyển thành **roll-forward** thay vì downgrade schema.
- Cần snapshot/backup và restore plan nào nếu xảy ra sự cố nghiêm trọng.

Giữ cột cũ lâu hơn một đợt deploy đôi khi là chi phí nhỏ so với nguy cơ mất khả năng rollback.

### 22.3. Migration versioned không mặc nhiên có down migration

Flyway versioned migrations thường được thiết kế tiến về phía trước; `flyway_schema_history` ghi lịch sử áp dụng. Không giả định có thể đơn giản “undo V5” và khôi phục toàn bộ tên khách hàng nếu cột đã drop rồi data mới liên tục được ghi.

Nếu cần phục hồi dữ liệu, phải có backup/snapshot và **diễn tập restore** theo yêu cầu vận hành. Một `ALTER TABLE ADD COLUMN customer_name` sau khi drop chỉ khôi phục tên cột, không khôi phục các giá trị bị mất.

## 23. CI pipeline cho compatibility matrix

### 23.1. Tách các phép kiểm tra

Một pipeline có thể gồm:

~~~mermaid
flowchart TD
    A[Build candidate artifact] --> B[Migration syntax/history check]
    B --> C[S0 → S1 schema compatibility]
    C --> D[Old SQL + compat SQL trên S1]
    D --> E[Backfill + drift + reconciliation]
    E --> F[Constraint timing và invalid phase tests]
    F --> G[Old release image + new release image coexist]
    G --> H[API/consumer DB integrity checks]
    H --> I[Lock/performance smoke tests]
    I --> J[Publish artifacts + deployment gate]
~~~

Không nhất thiết chạy mọi phép kiểm tra nặng cho mỗi commit. Các test nhỏ chạy trong PR; matrix container đầy đủ trong merge/pre-release pipeline; load/lock tests ở môi trường hợp lý. Nhưng **trước release làm thay đổi schema có rủi ro**, cần có bằng chứng đủ cho những mốc transition liên quan.

### 23.2. Hai chiều kiểm tra tương thích

- **Old app + new expanded schema:** A chạy trên S1; bắt lỗi từ các DDL làm hỏng code đang tồn tại.
- **New app + expanded/current schema:** B chạy S1; bắt mapping/SQL của code mới trước khi cutover.
- **Old writer → new reader:** kiểm tra B tiếp tục đọc đúng khi A cập nhật.
- **New writer → old reader:** A đọc được row do B tạo.
- **During backfill:** A tiếp tục ghi, backfill không mất update.
- **After old writer removal:** reconcile và C đọc new field đúng.
- **Before contract:** C/D coexist trên S3.
- **After contract:** D hoạt động trên S4, rollback về release cũ bị chặn.

### 23.3. Không quên test discovery

Nếu dự án dùng Maven Surefire/Failsafe:

- Naming conventions `*Test` và `*IT` cần khớp plugin execution.
- Migration/compatibility IT cần chạy trong stage `verify` phù hợp.
- CI nên phát hiện trường hợp **0 integration tests** do pattern sai.
- Testcontainers cần Docker runtime/quyền networking.
- JUnit report phải lưu lại SQL errors, Flyway logs, app container logs và schema history.

Một pipeline báo `BUILD SUCCESS` nhưng không chạy test matrix không phải bằng chứng compatibility.

## 24. Khuyến nghị cô lập test dữ liệu và môi trường

### 24.1. Mỗi scenario phải có dữ liệu riêng

Dùng `UUID.randomUUID()` cho `orderId`, một `clientOrderId` riêng và correlation ID riêng. Query theo các khóa đó, không khẳng định correctness bằng `SELECT COUNT(*) FROM orders` khi DB có thể chứa rows của test khác.

### 24.2. Không dùng chung một schema giữa các phase chạy song song

Một test đang chạy V2 và test khác đang DROP cột ở V5 **không thể** chia sẻ cùng schema nếu chúng cần isolation. Cấp:

- PostgreSQL container riêng theo test class/phase.
- Hoặc database/schema riêng trong một container khi tooling/schema history được tách đúng.
- Không trông cậy vào `@Transactional` để rollback PostgreSQL DDL/contract migration trong mọi tình huống, nhất là với operations non-transactional.

### 24.3. Context cache và Testcontainers lifecycle

Spring TestContext cache có thể giữ ApplicationContext/DataSource qua nhiều lớp. Một `static @Container` do JUnit extension stop sau class A có thể khiến class B reuse datasource tới container đã dừng. Hãy đồng bộ lifecycle: dùng context-managed container, singleton per-JVM hoặc context riêng có chủ đích.

Mỗi phase migration nếu dùng Spring Boot context khác nhau cần tránh cache key “giống nhau” trỏ vào database đang ở trạng thái khác. Nếu test cần thay schema dưới context đang mở, kiểm tra invalidation và bean startup assumptions.

### 24.4. Fixture phải giữ business invariants

Đừng tạo dữ liệu test trái schema production rồi cho rằng backfill đã được chứng minh. Chuẩn bị cả:

- Rows lịch sử.
- Rows mới.
- Rows thay đổi sau backfill.
- Rows có NULL ở cột mới.
- Rows trên ranh giới varchar/check constraint.
- Rows thuộc các tenant/partition khác nếu ứng dụng dùng.
- Rows từ consumer/cron, không chỉ API.

### 24.5. Không sửa dữ liệu production trong compatibility tests

Testcontainers disposable database là môi trường hợp lý cho migration destructive/negative tests. Không chạy `flyway.clean()` hoặc `DROP COLUMN` trên kết nối thật chỉ để kiểm chứng; đảm bảo CI secrets/network không vô tình cho phép test truy cập production.

## 25. Những phản mẫu hay gặp

| Phản mẫu | Vì sao sai | Hướng thay thế |
| --- | --- | --- |
| Rename/drop cột trong cùng release với code mới | Pod A còn chạy sẽ lỗi | Expand trước, contract sau nhiều đợt |
| Chỉ test Spring Boot bản mới nhất | Không thấy legacy SQL còn hoạt động không | Ma trận A/B/C/D theo phase |
| Thêm new column NOT NULL khi A còn insert | A ghi thiếu cột mới | Nullable trong coexist, constraint sau backfill |
| B ưu tiên đọc cột mới trong lúc A còn ghi cột cũ | Giá trị mới có thể stale | Read-old tới lúc old writers hết, reconcile rồi cutover |
| Dual-write bằng hai calls không chung transaction | Một bên cập nhật, bên kia fail | Một SQL statement hoặc transaction thống nhất |
| Một UPDATE backfill hàng triệu row | Lock/WAL/replication pressure lớn | Batch/retry/metrics |
| Backfill xong một lần rồi coi mãi là xong | A có thể ghi sau lần backfill | Reconcile sau khi mọi A writers đã dừng |
| Thêm NOT VALID CHECK rồi nghĩ old writers vẫn an toàn | New/updated rows vẫn chịu constraint | Chỉ thêm khi A đã ngừng |
| Chạy mọi migration trên startup cùng một lúc | V3/V5 có thể chạy trước gate | Tách release artifacts và migration ownership |
| Test bằng H2 cho PostgreSQL-specific DDL | Khác lock/SQL/constraints | Testcontainers PostgreSQL |
| Đo SQL cũ bằng code mới tự viết lại rồi tuyên bố binary A pass | Không kiểm tra startup/mapping/job thật | Kéo release A image vào integration test |
| Không kiểm tra consumer/ETL/CDC | Old writer/reader vẫn còn | Kiểm kê và test dependency ngoài HTTP pods |
| Rollback A sau V5 | Cột cũ đã mất | Rollback horizon, roll-forward/restore strategy |
| Assert row trên cùng persistence context | Dữ liệu stale được cache | Connection/transaction độc lập hoặc refresh/clear |
| `@Transactional` trên test che commit | Test có thể rollback thay service | Assert sau service boundary thực |
| Truncate bảng chung khi test chạy song song | Test khác mất fixture | UUID scoped cleanup/database riêng |
| `Thread.sleep` chờ backfill/consumer | Flaky, khó debug | Poll điều kiện readiness/state với deadline |
| Drop cột khi C vẫn dual-write | C lỗi SQL | Đợi D trên tất cả instances, gồm background jobs |

## 26. Chẩn đoán lỗi từ các dấu hiệu CI

### 26.1. `column ... does not exist`

Hỏi:

1. SQL này đến từ binary A, B, C hay D?
2. Database đang ở Flyway version nào?
3. ORM startup validate hay runtime query đã tạo SQL?
4. Có view/trigger/function/reporting SQL dùng tên cũ không?
5. Request bị route tới pod nào?

Nếu S4 mà còn C, lỗi là **sai rollout order**, không phải query timeout.

### 26.2. `null value in column ... violates not-null constraint`

Hỏi:

- Constraint mới đã bật trước khi writer cũ dừng?
- D được triển khai trước khi bỏ `NOT NULL` của cột cũ?
- Backfill đã xử lý toàn bộ rows?
- Có batch/consumer cũ insert thiếu cột mới?
- Có trigger/default hay app mapping nào được kỳ vọng nhưng chưa được bật?

### 26.3. API hiển thị tên cũ sau backfill

Hỏi:

- A có còn update `customer_name` không?
- B/C đang đọc từ cột nào?
- Backfill chạy lúc nào so với old update?
- Reconcile drift sau cùng đã diễn ra sau old writers dừng chưa?
- Có cache application/Redis/HTTP stale không?
- Kết quả test có query từ một connection độc lập không?

### 26.4. Migration treo hoặc timeout

Kiểm tra PostgreSQL lock waits và sessions lâu, transaction đang giữ lock, replication lag, kích thước bảng và giới hạn resource. Không chỉ tăng CI timeout mà chưa biết migration đang chờ DDL lock hay đang xử lý backfill.

### 26.5. Migration test riêng xanh nhưng full suite đỏ

Kiểm tra:

- Spring context cache reuse nhầm database state.
- Container đã stop khi context còn giữ connection.
- Test phase đang dùng chung schema với test khác.
- Migration target được lấy từ config của test khác.
- Test fixture chưa cleanup hoặc background consumer còn chạy.
- Không có rollback-safe data ownership.

## 27. Bài tập thực hành

### Bài 1 — Tìm thay đổi phá backward compatibility

Ứng dụng A vẫn dùng SQL:

~~~sql
INSERT INTO orders(id, customer_name, status)
VALUES (?, ?, ?);
~~~

Migration:

~~~sql
ALTER TABLE orders
    RENAME COLUMN customer_name TO customer_display_name;
~~~

**Yêu cầu:** giải thích vì sao rolling deployment fail và thiết kế một migration đầu tiên an toàn hơn.

**Gợi ý:** rename làm mất cột A cần. Expand bằng `ADD COLUMN customer_display_name TEXT` nullable, giữ cột cũ.

### Bài 2 — Vì sao COALESCE chưa đủ?

A sửa `customer_name` sau khi backfill, B đọc:

~~~sql
SELECT COALESCE(customer_display_name, customer_name)
FROM orders WHERE id = ?;
~~~

**Yêu cầu:** chứng minh tình huống B trả dữ liệu stale. Đề xuất read policy cho giai đoạn A còn writer.

**Gợi ý:** new column non-null chứa giá trị cũ nên COALESCE ưu tiên stale. B tiếp tục đọc old field, dual-write cả hai; cutover sau khi dừng mọi A và reconcile.

### Bài 3 — Kiểm tra dual-write nguyên tử

B thực hiện hai statements:

~~~sql
UPDATE orders SET customer_name = ? WHERE id = ?;
UPDATE orders SET customer_display_name = ? WHERE id = ?;
~~~

Giả lập statement thứ hai lỗi vì constraint.

**Yêu cầu:** viết Given–When–Then xác minh rollback. Khi nào cần `@Transactional`?

**Gợi ý:** gọi service qua Spring proxy, một transaction bao cả hai updates, sau khi lỗi kết thúc query bằng connection/transaction độc lập xác minh cả hai giá trị vẫn cũ. Đừng bọc test trong transaction làm che boundary cần chứng minh.

### Bài 4 — Backfill race

Job backfill quét từng batch từ ID thấp đến cao. Sau khi job đi qua row `O-001`, A cập nhật `customer_name` của `O-001`.

**Yêu cầu:** vì sao một pass theo cursor không đủ, và cách xác nhận sẵn sàng cutover?

**Gợi ý:** old writer có thể tạo drift sau cursor. Dừng tất cả old writers, chạy reconcile, kiểm tra count drift bằng 0 và giữ điều kiện ổn định.

### Bài 5 — NOT VALID có cứu được writer cũ?

Migration:

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT display_name_required
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;
~~~

A vẫn insert hàng mới thiếu `customer_display_name`.

**Yêu cầu:** dự đoán kết quả, giải thích ý nghĩa `NOT VALID`.

**Gợi ý:** PostgreSQL không kiểm tra rows lịch sử ngay nhưng constraint vẫn được enforce cho rows insert/update sau đó. A có thể lỗi; không thêm khi A còn chạy.

### Bài 6 — New-only writer cần gì?

B/C đang ghi cả `customer_name` và `customer_display_name`. D chỉ ghi cột mới. Schema hiện có `customer_name TEXT NOT NULL`.

**Yêu cầu:** chỉ ra migration phải chạy trước D và thứ tự deploy.

**Gợi ý:** sau khi có cột mới NOT NULL, bỏ NOT NULL của cột cũ (S3). Rolling C→D trên S3; chỉ drop cột cũ sau khi C ngừng.

### Bài 7 — Test matrix tối thiểu

Có A legacy, B compatible, C read-new+dual-write, D new-only; schema S0 tới S4.

**Yêu cầu:** lập ma trận PASS/FAIL/not allowed và giải thích một edge case từ mỗi pha.

**Gợi ý:** A chạy S1, B chạy S1/S2, C chạy S2/S3, D chạy S3/S4; phải giải thích tại sao B không chạy S0 và D không chạy S2.

### Bài 8 — Consumer Kafka cũ còn tồn tại

HTTP deployments đã toàn B, nhưng một consumer A còn xử lý retry topic với SQL update `customer_name`.

**Yêu cầu:** có được cutover C chưa? Cần những điều kiện readiness nào?

**Gợi ý:** chưa; đó vẫn là old writer. Nâng cấp/đóng consumer A, bảo đảm backlog/assignment ổn định, reconcile và xác minh drift.

### Bài 9 — Migration index concurrent trong Flyway

Một Flyway SQL migration dùng `CREATE INDEX CONCURRENTLY` và fail với thông báo không thể chạy trong transaction block.

**Yêu cầu:** vì sao test SQL riêng có thể pass nhưng Flyway fail? Cách sửa?

**Gợi ý:** Flyway có thể chạy migration trong transaction mặc định; PostgreSQL cấm concurrent index trong transaction block. Cần tách operation/migration và cấu hình non-transactional theo phiên bản Flyway phù hợp, rồi test đúng cơ chế deploy.

### Bài 10 — Rollback sau contract

Đã drop `customer_name` ở S4; bản D lỗi HTTP serialization, operator muốn rollback về B.

**Yêu cầu:** vì sao không thể rollback trực tiếp? Phương án giảm thiểu trước release là gì?

**Gợi ý:** B vẫn dùng cột cũ. Cần rollback horizon, trì hoãn drop, chỉ rollback về release tương thích S4 hoặc roll-forward. Đừng giả định add cột lại khôi phục dữ liệu đã mất.

### Bài 11 — Testcontainers không đủ bằng chứng về binary cũ

Một `ExpandSchemaCompatibilityIT` dùng JdbcTemplate viết lại vài câu SQL của A, mọi assert đều pass.

**Yêu cầu:** bằng chứng còn thiếu là gì?

**Gợi ý:** cần chạy release image A thật với schema S1, kiểm tra startup/ORM validations, HTTP endpoints, schedulers và consumers liên quan. SQL test là smoke boundary, không phải toàn bộ binary compatibility.

### Bài 12 — Phát hiện pass giả khi chạy song song

Test T1 migrate schema của container chung đến V2; T2 đồng thời migrate tới V5. T1 bắt đầu lỗi `column ... does not exist`.

**Yêu cầu:** root cause và thay đổi test infrastructure nào phù hợp?

**Gợi ý:** dùng database/schema/container riêng cho mỗi phase; không cho migration tests destructive cùng thao tác trên một schema đang chạy song song.

## 28. Checklist trước khi chấp nhận một schema transition

- [ ] Đã kiểm kê mọi ứng dụng, HTTP pod, consumer, cron, ETL, reporting và CDC sử dụng schema.
- [ ] Biết chính xác bản nào đọc/ghi cột cũ, cột mới hoặc cả hai.
- [ ] Có ma trận app version × schema state × data state được review.
- [ ] Expand migration không xóa hoặc rename field mà old binaries còn dùng.
- [ ] New fields ở trạng thái nullable/compatibility phù hợp cho old inserts.
- [ ] Không đưa code mới đòi cột mới trước khi expand được áp dụng.
- [ ] Có dữ liệu lịch sử, row nullable, row dual-written và row old-updated-after-backfill trong fixtures.
- [ ] Dual-write cùng DB được thực hiện nguyên tử; side effect khác hệ thống có outbox/idempotency khi cần.
- [ ] Read policy trong coexist không chọn nhầm giá trị mới bị stale.
- [ ] Backfill có thể resume, chạy batch, có metrics và giới hạn tài nguyên.
- [ ] Có reconciliation cuối sau khi không còn old writers, không chỉ một pass theo cursor.
- [ ] Đã kiểm tra old consumer và scheduled job chứ không chỉ HTTP deployment.
- [ ] Không thêm NOT NULL/constraint làm old inserts lỗi trước khi old writers ngừng.
- [ ] Không chuyển D new-only trước khi nới `NOT NULL` của cột cũ.
- [ ] Không drop cột cũ khi bất kỳ binary còn đọc hoặc dual-write nó.
- [ ] Flyway scripts không chạy tới contract version ngoài deployment gate.
- [ ] Test chạy trên PostgreSQL thật với DDL/lock semantics tương đương production.
- [ ] Có test old SQL trên expanded schema và new SQL trên expanded schema.
- [ ] Với thay đổi rủi ro cao, có test release image cũ và image mới cùng sử dụng DB.
- [ ] Dữ liệu được assert qua connection/transaction độc lập khi cần kiểm chứng commit.
- [ ] Không nhầm ORM validation hiện tại với backward compatibility cho binary cũ.
- [ ] CI phát hiện integration tests không được thực thi do naming/plugin config sai.
- [ ] Test containers/migration phases được cô lập, không dùng schema chung cho các phase destructive chạy song song.
- [ ] Database locks, query latency, WAL và replication lag được đánh giá khi áp dụng DDL/backfill lớn.
- [ ] Có rollback horizon và biết release nào còn chạy trên từng schema state.
- [ ] Không dùng rollback destructive schema như cách khôi phục dữ liệu mặc định.
- [ ] Có logs: Flyway schema history, migration target, app image version, query errors và correlation IDs.
- [ ] Có điều kiện rõ ràng để dừng/tiếp tục từng pha deployment trên CI và production.

## 29. Tổng kết

**Kiểm tra ứng dụng tương thích trong giai đoạn chuyển đổi schema không chỉ là kiểm tra file migration có chạy được.** Điều phải chứng minh là các release đang hoạt động có thể cùng đọc/ghi dữ liệu đúng trên những mốc schema mà rolling deployment thực sự tạo ra.

Chiến lược `expand → coexist → backfill/reconcile → cutover → contract` cho phép thay đổi từ cột cũ sang cột mới mà không buộc mọi pod cập nhật đồng thời. Trong thời gian old writer còn sống, giữ cột cũ như nguồn chuẩn và để code tương thích dual-write. Sau khi đã loại hết old writers và backfill/reconcile, mới chuyển readers; tiếp tục nới constraint cột cũ trước khi code new-only xuất hiện, và chỉ xóa cột cũ sau khi mọi consumer/worker/rollback artifact đã tương thích.

Với JUnit, Flyway, Spring TestContext và PostgreSQL Testcontainers, hãy xây dựng **ma trận schema–application–data**, chạy SQL compatibility tests lẫn **release binaries thật** khi rủi ro đòi hỏi, kiểm tra failure paths và transaction commits, cô lập dữ liệu qua các phase, và gắn deployment gate với bằng chứng rõ ràng. Cách làm này biến một migration “chạy được trên máy tôi” thành một chuyển đổi schema có thể triển khai, quan sát, rollback hợp lý và ổn định trên CI.
