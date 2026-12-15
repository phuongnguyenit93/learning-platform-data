# Xóa vật lý, đánh dấu xóa và những ảnh hưởng đến truy vấn

Một khách hàng yêu cầu đóng tài khoản. Ứng dụng có thể xóa hàng khỏi bảng ngay, hoặc đánh dấu tài khoản đã xóa để ẩn khỏi các màn hình thông thường và giữ lại trong một khoảng thời gian. Hai lựa chọn này tạo ra hành vi rất khác nhau đối với truy vấn, chỉ mục, khóa ngoại, khôi phục, dung lượng và chính sách lưu trữ.

Trong cơ sở dữ liệu, cần phân biệt ba việc:

- **Đánh dấu xóa (soft delete):** cập nhật một thuộc tính như **deleted_at** hoặc **is_deleted**; hàng vẫn tồn tại và có thể được truy vấn nếu không lọc.
- **Xóa hàng bằng SQL (hard delete):** dùng lệnh **DELETE** để loại hàng khỏi kết quả logic của các transaction mới. DBMS có thể vẫn giữ phiên bản cũ hoặc không gian của hàng để phục vụ MVCC và tái sử dụng.
- **Xóa vật lý trên phương tiện lưu trữ (physical erasure):** làm cho dữ liệu không còn có thể khôi phục từ thiết bị, bản sao hoặc khóa mã hóa. Một câu lệnh **DELETE** không tự bảo đảm việc này.

Bài học thuộc chương **Vòng đời dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức bảng, SQL, chỉ mục, khóa và ràng buộc, giao dịch, lưu trữ và vận hành DBMS. Ví dụ dùng PostgreSQL; cơ chế thu hồi dữ liệu vật lý khác nhau giữa các hệ quản trị và hệ lưu trữ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt soft delete, hard delete bằng SQL và xóa dữ liệu khỏi phương tiện lưu trữ.
2. Thiết kế cột đánh dấu xóa và viết truy vấn chỉ lấy hàng đang hoạt động.
3. Phân tích tác động của soft delete lên chỉ mục, khóa duy nhất, khóa ngoại và truy vấn tổng hợp.
4. Giải thích vì sao DELETE trong DBMS có thể chưa giải phóng byte ngay lập tức.
5. Mô tả vai trò của MVCC, dead tuple, VACUUM và tombstone.
6. Lựa chọn thời điểm xóa, khôi phục hoặc purge dữ liệu theo yêu cầu nghiệp vụ và retention.
7. Thực hiện purge theo lô để kiểm soát lock, WAL, tải replica và thời gian transaction.
8. Nhận diện các bản sao dữ liệu cần tính tới khi có yêu cầu xóa hoàn toàn.

## 2. Ba khái niệm thường bị gọi chung là “xóa”

| Khái niệm | Hành động điển hình | Hàng có còn trong DBMS không? | Byte có bị xóa khỏi thiết bị ngay không? |
|---|---|---|---|
| Soft delete | UPDATE ... SET deleted_at = ... | Có | Không |
| Hard delete ở mức SQL | DELETE FROM ... | Không còn hiển thị với transaction mới sau khi commit | Không nhất thiết |
| Physical erasure | Quy trình xóa/thu hồi storage hoặc khóa mã hóa | Không thể truy cập theo mục tiêu xóa | Phải xác minh theo nền tảng và bản sao |

Trong nhiều tài liệu ứng dụng, “hard delete” chỉ có nghĩa là xóa hàng bằng câu SQL DELETE. Tên gọi này **không đồng nghĩa** với việc ghi đè mọi byte trên SSD, WAL, backup và replica.

### 2.1. Vòng đời khái quát

```mermaid
flowchart TD
    A["Hàng đang hoạt động"] --> B{"Chính sách xóa"}
    B -->|"Giữ khả năng khôi phục"| C["Soft delete: cập nhật deleted_at"]
    B -->|"Hết hạn lưu trữ"| D["DELETE trong DBMS"]
    C --> E["Ẩn khỏi truy vấn mặc định"]
    E --> F{"Khôi phục hay hết retention?"}
    F -->|"Khôi phục"| G["Đặt deleted_at = NULL"]
    F -->|"Purge"| D
    D --> H["DBMS cleanup / VACUUM / compaction"]
    H --> I["Không gian có thể tái sử dụng"]
    I --> J["Quản lý backup, replica và storage lifecycle"]
```

Soft delete thường là trạng thái nghiệp vụ có thể đảo ngược. Hard delete loại hàng khỏi dữ liệu logic đang hoạt động. Physical erasure là quy trình rộng hơn, phải xem cả các bản sao và cơ chế lưu trữ.

## 3. Đánh dấu xóa (Soft Delete)

### 3.1. Mô hình dữ liệu

Một cách phổ biến là thêm cột thời điểm xóa:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    deleted_at TIMESTAMPTZ,
    deleted_by BIGINT
);
```

- **deleted_at IS NULL:** hàng đang hoạt động.
- **deleted_at IS NOT NULL:** hàng đã được đánh dấu xóa.
- **deleted_by** có thể lưu định danh người thực hiện nếu nghiệp vụ cần audit; cần giới hạn quyền truy cập trường này.

Dùng TIMESTAMPTZ giúp lưu thời điểm có múi giờ rõ ràng. So với cột boolean is_deleted, timestamp còn cho biết thời điểm đánh dấu xóa và hỗ trợ chính sách retention. Một hệ thống đơn giản có thể chỉ cần boolean; lựa chọn phụ thuộc nhu cầu audit và truy vấn.

### 3.2. Đánh dấu xóa

```sql
UPDATE app_users
SET deleted_at = CURRENT_TIMESTAMP,
    deleted_by = 9001
WHERE user_id = 42
  AND deleted_at IS NULL
RETURNING user_id, deleted_at;
```

Điều kiện deleted_at IS NULL làm thao tác có tính điều kiện: chỉ chuyển trạng thái hàng đang hoạt động. RETURNING giúp ứng dụng biết có hàng nào thực sự được cập nhật.

Nếu không có hàng trả về, có thể hàng không tồn tại hoặc đã bị đánh dấu xóa trước đó. Ứng dụng cần quyết định cách phản hồi theo hợp đồng API.

### 3.3. Khôi phục

Soft delete có thể được đảo ngược bằng cách xóa dấu thời gian:

```sql
UPDATE app_users
SET deleted_at = NULL,
    deleted_by = NULL
WHERE user_id = 42
  AND deleted_at IS NOT NULL
RETURNING user_id;
```

Khôi phục không phải lúc nào cũng thành công. Trong thời gian hàng bị đánh dấu xóa, một người dùng khác có thể đã đăng ký lại cùng email hoặc khóa nghiệp vụ. Nếu có unique constraint chỉ áp dụng cho hàng đang hoạt động, thao tác restore có thể vi phạm uniqueness. Ứng dụng phải xử lý xung đột thay vì tự ghi đè dữ liệu mới.

### 3.4. Truy vấn mặc định phải lọc hàng đã xóa

```sql
SELECT user_id, email, display_name
FROM app_users
WHERE deleted_at IS NULL;
```

Mọi truy vấn nghiệp vụ cần xác định rõ có bao gồm hàng đã xóa hay không. Nếu quên predicate, hàng đã soft delete vẫn xuất hiện trong:

- Danh sách và trang tìm kiếm.
- JOIN với bảng khác.
- COUNT, SUM và báo cáo.
- API export hoặc đồng bộ dữ liệu.
- Tác vụ nền và dashboard.

Một cách giảm lỗi lặp lại là tạo view cho tập hàng đang hoạt động:

```sql
CREATE VIEW active_users AS
SELECT user_id, email, display_name, created_at
FROM app_users
WHERE deleted_at IS NULL;
```

View giúp thống nhất truy vấn mặc định, nhưng không thay thế quyền truy cập và kiểm thử. Các truy vấn cần lịch sử vẫn phải truy cập bảng gốc với điều kiện rõ ràng.

## 4. Ảnh hưởng của soft delete đến chỉ mục và truy vấn

Soft delete giữ hàng trong bảng. Vì vậy, dù truy vấn mặc định không trả hàng đã xóa, dữ liệu cũ vẫn chiếm page heap và có thể ảnh hưởng tới cache, thống kê và dung lượng.

### 4.1. Partial index cho hàng đang hoạt động

Nếu phần lớn truy vấn chỉ làm việc với hàng chưa xóa, PostgreSQL có thể dùng partial index:

```sql
CREATE INDEX app_users_active_email_idx
ON app_users (lower(email))
WHERE deleted_at IS NULL;
```

Truy vấn cần có điều kiện phù hợp:

```sql
SELECT user_id, email
FROM app_users
WHERE deleted_at IS NULL
  AND lower(email) = lower($1);
```

Partial index chỉ lưu entry của các hàng thỏa predicate, có thể nhỏ hơn index trên toàn bộ bảng. Planner chỉ dùng được index khi có thể xác định điều kiện truy vấn bao hàm predicate của index. Hãy kiểm tra bằng EXPLAIN (ANALYZE, BUFFERS) thay vì giả định index chắc chắn được chọn.

### 4.2. Soft delete vẫn là một UPDATE

Khi cập nhật deleted_at, PostgreSQL tạo phiên bản tuple mới theo cơ chế MVCC. Nếu index có predicate WHERE deleted_at IS NULL, hàng sẽ rời khỏi tập entry của partial index. DBMS phải duy trì membership của index.

Thay đổi cột deleted_at cũng có thể ảnh hưởng khả năng HOT update nếu cột đó được index tham chiếu qua key, INCLUDE hoặc predicate. Vì vậy, soft delete không phải thao tác miễn phí đối với index.

### 4.3. Index toàn bảng và partial index

| Cách tạo index | Lợi ích | Đánh đổi |
|---|---|---|
| Index trên toàn bộ hàng | Hỗ trợ truy vấn cả hàng đang hoạt động và đã xóa | Lưu entry cho cả hàng không còn xuất hiện trong truy vấn mặc định |
| Partial index WHERE deleted_at IS NULL | Nhỏ hơn nếu chỉ một phần hàng đang hoạt động; tập trung workload chính | Truy vấn lịch sử không được index này phục vụ; khi soft delete/restore phải thêm hoặc bỏ entry |

Không nên tạo cả hai index nếu workload không cần. Hãy đo tỷ lệ hàng active, loại truy vấn, dung lượng và chi phí ghi.

### 4.4. Unique constraint và email được dùng lại

Một unique constraint thông thường trên email vẫn tính cả hàng đã soft delete:

```sql
ALTER TABLE app_users
ADD CONSTRAINT app_users_email_uq UNIQUE (email);
```

Nếu người dùng bị soft delete, email đó vẫn nằm trong unique index; tài khoản mới không thể dùng lại email.

Nếu nghiệp vụ cho phép email được dùng lại sau khi xóa, có thể thay bằng partial unique index:

```sql
CREATE UNIQUE INDEX app_users_active_email_uq
ON app_users (lower(email))
WHERE deleted_at IS NULL;
```

Partial unique index chỉ bảo đảm duy nhất trong tập hàng active. Khi restore một tài khoản cũ, nếu một tài khoản active khác đang dùng cùng email, restore sẽ thất bại. Cần xác định quy tắc nghiệp vụ: đổi email, từ chối restore, hay xử lý hợp nhất tài khoản.

Một partial unique index không thay thế được mọi yêu cầu khóa ngoại; khóa được tham chiếu bởi foreign key thường phải là PRIMARY KEY hoặc UNIQUE phù hợp trên tập khóa đầy đủ.

## 5. Khóa ngoại và thao tác xóa dây chuyền

Soft delete là UPDATE, do đó không kích hoạt hành vi ON DELETE CASCADE của foreign key. Hàng cha vẫn tồn tại trong DBMS; các hàng con vẫn có thể tham chiếu tới nó.

Ví dụ:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES app_users(user_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Khi đánh dấu app_users.user_id = 42 là đã xóa:

- Foreign key vẫn hợp lệ vì hàng cha vẫn còn.
- Đơn hàng cũ vẫn tham chiếu tới user đó.
- Truy vấn JOIN có thể không hiện đơn nếu truy vấn lọc app_users.deleted_at IS NULL.
- ON DELETE CASCADE không tự chạy vì không có câu lệnh DELETE hàng cha.

Nếu nghiệp vụ yêu cầu ẩn cả dữ liệu con, cần định nghĩa rõ:

1. Chỉ ẩn thực thể cha và để lịch sử đơn hàng còn xem được?
2. Đánh dấu xóa cả các hàng con trong cùng transaction?
3. Giữ đơn hàng nhưng ẩn thông tin định danh của người dùng?
4. Khi purge cha, có xóa con hay giữ lại theo chính sách lưu trữ?

Không nên tự động soft delete toàn bộ bảng con mà chưa xác định ý nghĩa nghiệp vụ và yêu cầu audit.

## 6. Xóa hàng bằng DELETE (Hard Delete ở mức SQL)

### 6.1. Câu lệnh DELETE

```sql
DELETE FROM app_users
WHERE user_id = 42
RETURNING user_id;
```

Sau khi transaction commit, hàng không còn xuất hiện trong truy vấn thông thường của các transaction mới. DBMS cũng phải xử lý các ràng buộc, trigger, index và foreign key liên quan.

DELETE có thể:

- Bị từ chối nếu hàng đang được tham chiếu bởi foreign key không cho phép xóa.
- Xóa các hàng con nếu foreign key khai báo ON DELETE CASCADE.
- Kích hoạt trigger BEFORE DELETE hoặc AFTER DELETE.
- Ghi WAL và tạo công việc cleanup.
- Chờ khóa hoặc bị chặn bởi transaction khác.

### 6.2. DELETE không có nghĩa byte bị ghi đè ngay

Trong PostgreSQL, MVCC cho phép transaction đang chạy nhìn thấy snapshot cũ. Khi DELETE, tuple được đánh dấu là đã bị xóa bởi transaction; snapshot cũ có thể vẫn cần phiên bản trước đó.

Sau khi không còn snapshot cần phiên bản cũ, VACUUM mới có thể dọn dead tuple và các index entry tương ứng. Không gian được giải phóng thường có thể tái sử dụng bên trong relation; kích thước file trên filesystem không nhất thiết giảm ngay.

Các DBMS khác có cơ chế lưu trữ và thu hồi khác nhau, nhưng cần tránh đồng nhất “DELETE trả về thành công” với “mọi bản sao byte đã bị xóa khỏi mọi nơi”.

### 6.3. DELETE, TRUNCATE và DROP

| Lệnh | Phạm vi | Ý nghĩa |
|---|---|---|
| DELETE | Hàng thỏa điều kiện | Xóa hàng theo predicate; có thể xóa một phần hoặc toàn bộ hàng |
| TRUNCATE | Toàn bộ hàng trong bảng | Loại bỏ nhanh toàn bộ nội dung bảng theo cơ chế riêng của DBMS; có giới hạn về khóa, foreign key và trigger |
| DROP TABLE | Cả đối tượng bảng | Loại bỏ định nghĩa bảng và dữ liệu thuộc đối tượng |

Không dùng TRUNCATE thay DELETE nếu cần điều kiện theo hàng, trigger xóa từng hàng hoặc hành vi cascade cụ thể. DROP TABLE còn loại bỏ schema object và có thể phá vỡ ứng dụng phụ thuộc.

## 7. MVCC, dead tuple và VACUUM trong PostgreSQL

### 7.1. Vì sao cần giữ phiên bản cũ?

PostgreSQL dùng MVCC (Multi-Version Concurrency Control). Mỗi transaction nhìn thấy các phiên bản hàng phù hợp với snapshot của nó. Khi một transaction xóa hoặc cập nhật hàng, phiên bản cũ có thể vẫn cần thiết cho transaction khác đã bắt đầu trước đó.

```mermaid
sequenceDiagram
    participant T1 as Transaction A (REPEATABLE READ)
    participant T2 as Transaction B
    participant DB as PostgreSQL
    T1->>DB: BEGIN ISOLATION LEVEL REPEATABLE READ
    T2->>DB: DELETE hàng X
    T2->>DB: COMMIT
    T1->>DB: SELECT hàng X theo snapshot cũ
    DB-->>T1: Có thể vẫn thấy phiên bản cũ
    T1->>DB: COMMIT
    Note over DB: VACUUM có thể dọn phiên bản không còn cần
```

Trong sơ đồ, transaction A dùng REPEATABLE READ nên giữ snapshot của transaction. Ở READ COMMITTED, PostgreSQL lấy snapshot mới cho mỗi statement; một SELECT chạy sau khi B commit thường không còn thấy hàng đã bị xóa.

### 7.2. Dead tuple

Phiên bản hàng không còn cần cho bất kỳ snapshot nào có thể trở thành dead tuple. Nó vẫn chiếm không gian trong heap page cho tới khi được dọn.

Dead tuple có thể làm:

- Heap cần nhiều page hơn để quét.
- Index entry cũ còn tồn tại cho tới khi cleanup.
- Buffer cache phải chứa nhiều page hơn.
- Dung lượng relation tăng nếu workload cập nhật/xóa liên tục.

### 7.3. VACUUM thường

VACUUM thường dọn các phiên bản không còn cần và cho phép tái sử dụng không gian bên trong relation. Nó cũng hỗ trợ cập nhật visibility map và duy trì an toàn transaction ID.

```sql
VACUUM (ANALYZE) app_users;
```

VACUUM thường không viết lại toàn bộ bảng để trả phần lớn không gian về filesystem. Nó thường giúp DBMS tái sử dụng page trống cho dữ liệu mới.

VACUUM là lệnh bảo trì độc lập và không được chạy bên trong transaction block thông thường.

### 7.4. VACUUM FULL

VACUUM FULL viết lại bảng để thu gọn relation và có thể trả dung lượng về hệ điều hành. Nó cần khóa mạnh (trong PostgreSQL là ACCESS EXCLUSIVE) và dung lượng tạm đủ cho quá trình viết lại.

Không chạy VACUUM FULL theo phản xạ sau mỗi đợt DELETE. Cần đánh giá mức bloat, thời gian khóa, dung lượng trống, backup và tác động lên dịch vụ.

### 7.5. Transaction mở lâu có thể trì hoãn cleanup

Transaction giữ snapshot cũ có thể khiến VACUUM chưa được phép loại bỏ một số phiên bản. Vì vậy, cần theo dõi xact_start, trạng thái idle in transaction, replication slot và các yếu tố giữ xmin khi điều tra dead tuple tăng kéo dài.

## 8. Tombstone trong hệ lưu trữ phân tán

Một số hệ NoSQL hoặc storage engine dựa trên LSM-tree không xóa ngay mọi bản ghi cũ khỏi các file dữ liệu. Thay vào đó, hệ thống ghi một **tombstone** (dấu xóa) để biểu thị khóa đó đã bị xóa.

Tombstone có vai trò:

- Che khuất giá trị cũ khi đọc nhiều tầng dữ liệu.
- Giúp hệ thống biết phiên bản cũ không còn hợp lệ.
- Ngăn dữ liệu cũ xuất hiện trở lại khi merge/compaction hoặc đồng bộ replica.

Trong quá trình compaction, tombstone và các phiên bản cũ có thể được loại bỏ khi hệ thống xác định không còn replica hoặc tầng dữ liệu nào cần chúng. Nếu xóa tombstone quá sớm, một bản sao cũ có thể làm dữ liệu “sống lại” khi đồng bộ.

Tombstone không đồng nghĩa với soft delete có cột deleted_at trong bảng quan hệ. Đây là cơ chế nội bộ của một số engine để duy trì tính đúng đắn khi dữ liệu được phân tán qua nhiều file, tầng lưu trữ hoặc replica.

## 9. Truy vấn, chỉ mục và thống kê sau khi xóa

### 9.1. Soft delete làm thay đổi định nghĩa “tổng số hàng”

Hai truy vấn sau trả lời hai câu hỏi khác nhau:

```sql
-- Tổng số hàng đang hoạt động
SELECT COUNT(*)
FROM app_users
WHERE deleted_at IS NULL;

-- Tổng số hàng còn lưu, gồm cả hàng đã đánh dấu xóa
SELECT COUNT(*)
FROM app_users;
```

Nếu dashboard, báo cáo và API dùng các định nghĩa khác nhau, số liệu có thể không khớp. Cần quy định rõ metric nào đếm hàng active, hàng đã xóa và tổng lịch sử.

### 9.2. Chỉ mục cho truy vấn active

Ví dụ bảng đơn hàng có soft delete:

```sql
CREATE INDEX orders_active_user_created_idx
ON orders (user_id, created_at DESC)
WHERE deleted_at IS NULL;
```

Truy vấn cần predicate tương ứng:

```sql
SELECT order_id, created_at
FROM orders
WHERE user_id = $1
  AND deleted_at IS NULL
ORDER BY created_at DESC
LIMIT 50;
```

Index giúp tìm đơn đang hoạt động theo user và thời gian. Nếu phần lớn dữ liệu vẫn active, partial index có thể không nhỏ hơn nhiều; nếu hàng đã xóa chiếm đa số, index active có thể tiết kiệm đáng kể dung lượng index và cache.

### 9.3. Thống kê sau purge

Sau khi xóa lượng lớn hàng, planner có thể cần thống kê mới để ước lượng selectivity và chọn kế hoạch phù hợp:

```sql
ANALYZE app_users;
```

VACUUM và ANALYZE có mục đích khác nhau: VACUUM xử lý phiên bản không còn cần và khả năng tái sử dụng không gian; ANALYZE thu thập thống kê cho query planner. Có thể chạy kết hợp VACUUM (ANALYZE) khi phù hợp.

### 9.4. Kiểm tra kế hoạch

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT user_id, email
FROM app_users
WHERE deleted_at IS NULL
  AND lower(email) = lower('an@example.test');
```

Quan sát loại scan, số hàng ước lượng/thực tế, buffer hit/read và thời gian. Kết quả phụ thuộc thống kê, cache, tỷ lệ hàng active và kích thước bảng; không có một loại scan luôn tối ưu.

## 10. Purge dữ liệu theo lô

Khi retention hết hạn, xóa hàng loạt trong một transaction lớn có thể tạo nhiều WAL, giữ khóa lâu, làm replica chậm và gây áp lực VACUUM. Chia thành batch nhỏ thường dễ kiểm soát hơn.

### 10.1. Chọn batch bằng khóa chính

Ví dụ PostgreSQL xóa tối đa 1.000 sự kiện cũ trong một lần:

```sql
WITH batch AS (
    SELECT event_id
    FROM audit_events
    WHERE created_at < $1
    ORDER BY created_at, event_id
    LIMIT 1000
)
DELETE FROM audit_events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

Ứng dụng có thể lặp câu lệnh trong các transaction riêng, commit sau mỗi batch và dừng khi không còn hàng được trả về. Dùng khóa chính ổn định để xác định batch; không giữ một transaction duy nhất xuyên suốt toàn bộ đợt purge.

Một index phù hợp trên cột lọc/sắp xếp, ví dụ (created_at, event_id), có thể hỗ trợ chọn batch. Hãy cân nhắc chi phí duy trì index đó và xác nhận bằng EXPLAIN.

### 10.2. Điều khiển tốc độ purge

Theo dõi trong khi chạy:

- Thời gian mỗi batch và số hàng bị xóa.
- WAL sinh ra và replication lag.
- Lock wait, deadlock và thời gian truy vấn ứng dụng.
- Dead tuple và hoạt động autovacuum.
- Dung lượng trống và I/O của storage.

Nếu hệ thống đang tải cao, giảm batch size hoặc tạm dừng giữa các batch. Không mặc định batch càng lớn càng nhanh; batch lớn có thể tăng thời gian khóa và lượng WAL trong một transaction.

### 10.3. Purge theo partition

Với bảng lịch sử rất lớn được partition theo thời gian, hết hạn một khoảng dữ liệu có thể được xử lý bằng detach/drop partition thay vì DELETE từng hàng. Cách này có thể nhanh hơn vì loại bỏ cả relation/partition, nhưng cần kiểm tra:

- Partition có đúng ranh giới retention không.
- Foreign key, dependency, trigger và query có bị ảnh hưởng không.
- Có cần lưu archive trước khi drop không.
- Backup và replica có chính sách lưu giữ riêng không.

Partition drop là thao tác cấu trúc dữ liệu, không tự xóa mọi bản backup hoặc snapshot đã tạo trước đó.

## 11. Xóa trong hệ thống có backup và replica

Xóa trên primary không có nghĩa dữ liệu lập tức biến mất khỏi mọi bản sao:

- Replica có thể chưa replay thay đổi do replication lag.
- WAL archive có thể còn giữ thông tin phục hồi trước thời điểm xóa.
- Backup vật lý hoặc logical dump cũ vẫn chứa hàng.
- Snapshot volume có thể lưu trạng thái trước purge.
- Cache ứng dụng, search index, data warehouse hoặc object storage có thể còn bản sao.
- Log và audit có thể chứa giá trị đã xóa.

Một quy trình xóa cần xác định **phạm vi xóa**: chỉ ẩn trong ứng dụng, xóa khỏi primary, xóa khỏi replica, hết hạn backup theo retention, hay yêu cầu xóa không thể khôi phục theo chính sách tổ chức.

Không nên xóa backup/WAL tùy tiện vì chúng có thể cần cho PITR, khôi phục sự cố và yêu cầu lưu trữ. Cần phối hợp chính sách retention, lịch backup, archive và khả năng phục hồi.

## 12. Xóa dữ liệu và yêu cầu bảo vệ thông tin

Soft delete hữu ích cho khôi phục nhầm, audit hoặc quy trình chờ purge. Tuy nhiên, đánh dấu xóa **không đồng nghĩa dữ liệu cá nhân đã bị xóa khỏi hệ thống**. Hàng vẫn còn trong bảng, index, backup và có thể cả các hệ thống tích hợp.

Khi cần xóa dữ liệu nhạy cảm, cần:

1. Xác định dữ liệu nào cần xóa hoặc ẩn, và căn cứ retention nào áp dụng.
2. Tìm các bản sao trong bảng, bảng con, index, cache, log, export, replica và kho phân tích.
3. Xác định có cần giữ một phần dữ liệu cho kế toán, audit hoặc yêu cầu hợp đồng/pháp lý hay không.
4. Nếu cần giữ lịch sử, cân nhắc giảm định danh hoặc pseudonymize theo thiết kế phù hợp.
5. Purge bản chính theo transaction/batch an toàn.
6. Để backup cũ hết hạn theo chính sách hoặc dùng cơ chế xóa khóa mã hóa nếu kiến trúc cho phép.
7. Kiểm tra khả năng khôi phục và ngăn dữ liệu đã xóa được nạp lại từ bản sao cũ.

Ghi audit không có nghĩa phải giữ lại toàn bộ nội dung nhạy cảm. Có thể chỉ lưu định danh sự kiện, thời điểm, người thực hiện và kết quả theo nguyên tắc tối thiểu.

### 12.1. Physical erasure trên SSD và storage cloud

SQL DELETE, VACUUM hoặc ghi đè file không bảo đảm mọi bản sao vật lý đã bị xóa. SSD có wear leveling, over-provisioning và cơ chế quản lý flash; storage cloud có thể có snapshot, replica hoặc tầng sao lưu do nhà cung cấp quản lý.

Tùy nền tảng, quy trình thu hồi an toàn có thể dựa trên secure erase do nhà cung cấp hỗ trợ, hủy khóa mã hóa (crypto-erasure) khi mọi bản sao đều được mã hóa bằng khóa đó, hoặc chính sách vòng đời storage đã được xác minh. Cần dựa vào tài liệu nền tảng và bằng chứng kiểm soát, không tự suy ra từ việc câu DELETE thành công.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Quên deleted_at IS NULL | Hàng đã xóa vẫn xuất hiện trong kết quả | View active, repository helper và kiểm thử truy vấn |
| Dùng unique toàn bảng dù muốn tái sử dụng email | Không tạo được tài khoản mới sau soft delete | Xác định quy tắc và cân nhắc partial unique index |
| Restore mà không xử lý trùng khóa | Khôi phục thất bại hoặc gây xung đột nghiệp vụ | Kiểm tra uniqueness và định nghĩa quy trình restore |
| Nghĩ soft delete kích hoạt ON DELETE CASCADE | Hàng con vẫn tồn tại | Xác định quy tắc cascade logic riêng |
| Nghĩ DELETE xóa byte ngay | Đánh giá sai retention và khả năng khôi phục | Phân biệt SQL delete, vacuum, backup và physical erasure |
| Xóa hàng triệu hàng trong một transaction | WAL lớn, lock lâu, replica lag, bloat | Purge theo batch hoặc partition |
| Không tính backup và replica | Dữ liệu vẫn tồn tại ở bản sao cũ | Lập inventory và retention cho mọi bản sao |
| Dùng soft delete vĩnh viễn | Bảng và index tăng không giới hạn | Có chính sách purge/archive và theo dõi dung lượng |
| Xóa tombstone quá sớm trong hệ phân tán | Giá trị cũ có thể xuất hiện trở lại | Tuân thủ cơ chế compaction/replica của storage engine |

## 14. Bài tập vận dụng

### Bài 1. Chọn cách xóa

Một ứng dụng cho phép người dùng hủy tài khoản trong 30 ngày đầu có thể khôi phục, sau đó dữ liệu nghiệp vụ cần được purge theo chính sách.

Hãy đề xuất vòng đời gồm soft delete, thời gian khôi phục và hard delete. Nêu các bản sao cần kiểm tra.

### Bài 2. Unique email

Bảng users có unique constraint trên email. Một tài khoản bị soft delete, sau đó người khác muốn đăng ký cùng email.

Vì sao INSERT vẫn có thể bị từ chối? Viết partial unique index cho email của hàng active và nêu rủi ro khi restore tài khoản cũ.

### Bài 3. Foreign key

Một user bị soft delete nhưng các order vẫn tham chiếu tới user đó.

Vì sao ON DELETE CASCADE không chạy? Nêu hai chính sách hợp lệ để xử lý order và user trong truy vấn.

### Bài 4. MVCC và VACUUM

Sau khi DELETE 40% số hàng, kích thước file bảng gần như không đổi.

Giải thích vai trò của dead tuple, snapshot cũ và VACUUM thường. Khi nào VACUUM FULL có thể được cân nhắc?

### Bài 5. Purge theo lô

Một bảng audit có 20 triệu hàng quá hạn. Vì sao nên chia batch? Viết truy vấn PostgreSQL xóa tối đa 1.000 hàng theo khóa chính và giải thích vì sao mỗi batch nên commit riêng.

### Bài 6. Tombstone và bản sao cũ

Một hệ lưu trữ phân tán ghi tombstone khi xóa khóa. Vì sao không nên xóa tombstone ngay khi một node đã nhận được nó? Điều gì có thể xảy ra nếu replica cũ đồng bộ lại?

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Đánh dấu deleted_at khi người dùng yêu cầu; truy vấn mặc định chỉ lấy hàng active. Trong 30 ngày có thể restore sau khi kiểm tra uniqueness và trạng thái liên quan. Sau thời hạn, purge hàng theo batch hoặc partition, đồng thời xử lý bảng con, index, replica, backup, cache, export và search/data warehouse theo chính sách.

**Bài 2.** Unique constraint thông thường vẫn nhìn thấy email của hàng soft delete nên INSERT bị từ chối. Có thể dùng:

```sql
CREATE UNIQUE INDEX users_active_email_uq
ON users (lower(email))
WHERE deleted_at IS NULL;
```

Nếu một tài khoản mới đã dùng email đó, restore tài khoản cũ sẽ vi phạm partial unique index. Ứng dụng cần từ chối restore, đổi email hoặc xử lý hợp nhất theo nghiệp vụ.

**Bài 3.** Soft delete là UPDATE nên không kích hoạt hành vi ON DELETE CASCADE. Có thể giữ order lịch sử và hiển thị chúng với nhãn user đã xóa; hoặc đánh dấu xóa order theo quy tắc nghiệp vụ trong cùng transaction. Truy vấn JOIN cần xác định có lọc user active hay không.

**Bài 4.** PostgreSQL đánh dấu phiên bản tuple đã xóa; snapshot cũ có thể còn cần phiên bản đó. Sau khi không còn snapshot cần, VACUUM dọn dead tuple và cho phép tái sử dụng không gian trong relation, nhưng thường không thu nhỏ file về filesystem. VACUUM FULL có thể được cân nhắc khi cần rewrite/thu hồi dung lượng đáng kể và có thể chấp nhận khóa mạnh cùng dung lượng tạm.

**Bài 5.**

```sql
WITH batch AS (
    SELECT event_id
    FROM audit_events
    WHERE created_at < $1
    ORDER BY created_at, event_id
    LIMIT 1000
)
DELETE FROM audit_events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

Batch nhỏ giới hạn thời gian transaction, lượng WAL và lock. Commit từng batch giúp replica và VACUUM tiến triển, đồng thời cho phép tạm dừng khi hệ thống tải cao.

**Bài 6.** Tombstone giúp che khuất phiên bản cũ trên các node/tầng dữ liệu. Nếu xóa quá sớm, replica cũ có thể gửi lại giá trị cũ trong quá trình đồng bộ và làm dữ liệu xuất hiện trở lại. Chỉ compaction/purge tombstone khi storage engine xác định mọi replica và bản dữ liệu liên quan đã qua ngưỡng an toàn.

</details>

## 15. Tổng kết

- Soft delete là thay đổi trạng thái nghiệp vụ; hàng vẫn tồn tại, chiếm dung lượng và phải được lọc khỏi truy vấn mặc định.
- Hard delete bằng SQL loại hàng khỏi dữ liệu logic nhưng không đồng nghĩa byte đã bị ghi đè hoặc mọi bản sao đã biến mất.
- Soft delete ảnh hưởng tới partial index, uniqueness, restore, JOIN và báo cáo; ON DELETE CASCADE không chạy khi chỉ UPDATE cột trạng thái.
- Trong PostgreSQL, MVCC giữ phiên bản cũ cho snapshot cần thiết; VACUUM dọn dead tuple và cho phép tái sử dụng page. VACUUM thường không thu nhỏ file như VACUUM FULL.
- Một số hệ phân tán dùng tombstone và compaction để ngăn dữ liệu cũ sống lại khi đồng bộ replica.
- Purge theo batch hoặc partition giúp kiểm soát WAL, lock, replication lag và tải hệ thống.
- Xóa hoàn toàn cần tính tới backup, WAL archive, replica, snapshot, cache, log và hệ thống tích hợp.
- Physical erasure là quy trình của storage/key management, không thể suy ra chỉ từ kết quả SQL DELETE.

Khi thiết kế tính năng xóa, hãy xác định rõ **hàng cần được ẩn, loại khỏi DBMS, hay không thể khôi phục từ bất kỳ bản sao nào**. Mỗi mục tiêu cần cách triển khai, thời hạn và bằng chứng kiểm tra khác nhau.
