# Chi phí thêm, sửa, xóa và dung lượng khi duy trì chỉ mục

Một bảng đơn hàng có hàng triệu bản ghi. Thêm chỉ mục giúp truy vấn tìm đơn theo khách hàng nhanh hơn, nhưng mỗi khi ứng dụng chèn đơn mới, đổi trạng thái hoặc xóa đơn, DBMS phải duy trì chỉ mục tương ứng. Nếu tạo quá nhiều chỉ mục, thao tác ghi có thể chậm hơn, WAL tăng, cache bị chiếm dụng và dung lượng lưu trữ phình lên.

**Chỉ mục (index) là một cấu trúc dữ liệu phụ trợ để tìm hàng hiệu quả hơn.** Nó giúp giảm lượng dữ liệu cần đọc cho một số truy vấn, đổi lại DBMS phải xây dựng, cập nhật, lưu trữ và bảo trì cấu trúc đó. Chi phí này xuất hiện trong suốt vòng đời dữ liệu, không chỉ lúc tạo index.

Bài học thuộc chương **Chỉ mục** của mô-đun **DATABASE_FUNDAMENTALS**, kết nối kiến thức bảng, khóa, SQL, truy vấn, giao dịch, lưu trữ và vận hành DBMS. Ví dụ dùng PostgreSQL; loại index, thuật toán bảo trì và chi tiết thống kê có thể khác giữa các hệ quản trị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao index tăng tốc một số truy vấn đọc nhưng làm tăng chi phí INSERT, UPDATE và DELETE.
2. Mô tả các thành phần chi phí: CPU, I/O, WAL, khóa, bộ nhớ đệm và dung lượng.
3. Giải thích B-tree page split, HOT update, MVCC và index bloat trong PostgreSQL.
4. So sánh chi phí duy trì B-tree, Hash, GIN, GiST và BRIN ở mức khái niệm.
5. Phân tích tác động của composite, partial, expression và covering index.
6. Đo dung lượng bảng/chỉ mục và đọc thống kê sử dụng index trong PostgreSQL.
7. Quyết định khi nào nên thêm, giữ, thay thế hoặc cân nhắc loại bỏ một index.
8. Lập kế hoạch kiểm thử hiệu năng đọc/ghi và bảo trì chỉ mục an toàn.

## 2. Index là cấu trúc phụ trợ, không phải dữ liệu miễn phí

Một bảng có thể lưu hàng theo cấu trúc heap (như PostgreSQL), còn index lưu các khóa và thông tin giúp tìm vị trí hàng. Ví dụ, index B-tree trên `customer_id` có thể giúp tìm các đơn của một khách mà không cần quét toàn bộ bảng.

```mermaid
flowchart LR
    Q["Truy vấn theo customer_id"] --> I["B-tree index"]
    I --> P["Vị trí tuple / heap page"]
    P --> H["Bảng heap: hàng đơn hàng"]
    W["INSERT / UPDATE / DELETE"] --> H
    W --> I
```

Khi đọc, DBMS có thể tận dụng index để tránh đọc những page không liên quan. Khi ghi, thay đổi ở bảng thường kéo theo cập nhật một hoặc nhiều index. Vì vậy, một index vừa là **tối ưu truy vấn**, vừa là **một cấu trúc cần duy trì**.

### 2.1. Một index có thể giúp gì?

- Tìm nhanh các hàng theo khóa hoặc điều kiện lọc.
- Hỗ trợ JOIN theo khóa.
- Hỗ trợ sắp xếp hoặc truy vấn theo khoảng giá trị với B-tree phù hợp.
- Bảo đảm tính duy nhất khi index gắn với constraint UNIQUE/PRIMARY KEY.
- Hỗ trợ các kiểu truy vấn đặc thù như tìm kiếm văn bản, dữ liệu không gian hoặc mảng.

### 2.2. Một index phải trả giá gì?

- Dung lượng lưu trữ riêng cho cấu trúc index.
- CPU để tạo và duy trì index entry.
- I/O và WAL khi các page của index thay đổi.
- Bộ nhớ cache bị chia sẻ giữa heap, index và các workload khác.
- Khóa/latch và đồng bộ khi nhiều phiên đồng thời cập nhật cùng vùng index.
- Chi phí VACUUM, REINDEX, backup, replication và phục hồi.

Không phải mỗi index tương ứng đúng một lần ghi vật lý cho mỗi hàng. DBMS có thể gom thay đổi trong buffer, group commit hoặc ghi nhiều page cùng lúc; chi phí thực phụ thuộc loại index, phân bố khóa, cache và workload.

## 3. Chi phí khi INSERT

Khi chèn một hàng mới, PostgreSQL thường cần:

1. Tạo tuple mới trong heap page.
2. Kiểm tra các ràng buộc liên quan như NOT NULL, CHECK, FOREIGN KEY và UNIQUE.
3. Tạo index entry trong **mọi index áp dụng cho hàng đó**.
4. Ghi WAL cần thiết để có thể phục hồi thay đổi.
5. Có thể cập nhật nhiều index page và phát sinh page split nếu page đích không còn đủ chỗ.

### 3.1. Nhiều index đồng nghĩa nhiều cấu trúc phải cập nhật

Giả sử bảng orders có:

- PRIMARY KEY trên order_id.
- Index trên customer_id.
- Index trên created_at.
- Index ghép trên (customer_id, created_at).
- Partial index cho các đơn đang mở.

Một INSERT đơn mới có thể phải tạo entry trong PK, index customer, index thời gian, index ghép và partial index nếu hàng thỏa điều kiện. Bảng chỉ có một hàng mới, nhưng nhiều cấu trúc phụ trợ đều phải được cập nhật.

Partial index chỉ chứa các hàng thỏa predicate; do đó một hàng không thỏa điều kiện không cần tạo entry trong index đó. Tuy nhiên, DBMS vẫn phải đánh giá predicate thích hợp để xác định hàng có thuộc index hay không.

### 3.2. Unique index cần kiểm tra trùng

Index UNIQUE không chỉ tìm kiếm nhanh mà còn bảo đảm không có hai khóa trùng nhau theo quy tắc của index. Khi INSERT, DBMS phải kiểm tra xem giá trị mới có xung đột với giá trị đã tồn tại hay với transaction đồng thời khác hay không.

Trong tình huống tranh chấp, một phiên có thể phải chờ phiên khác hoàn tất trước khi biết INSERT có vi phạm uniqueness hay không. Đây là chi phí cần thiết để bảo vệ tính toàn vẹn dữ liệu.

### 3.3. Page split trong B-tree

B-tree lưu khóa trong các page có thứ tự. Khi chèn một entry vào page đã gần đầy, DBMS có thể phải **split page**: phân chia nội dung sang page mới và cập nhật cấu trúc cây.

Page split có thể:

- Tạo thêm page và ghi WAL.
- Làm thay đổi page cha hoặc các cấp index liên quan.
- Tăng lượng I/O và làm giảm locality.
- Làm index cần nhiều page hơn theo thời gian.

Khóa tăng tuần tự thường tập trung INSERT ở vùng phải của B-tree; khóa phân bố ngẫu nhiên có thể chèn vào nhiều leaf page khác nhau. Mỗi kiểu có đặc tính tranh chấp và split riêng, không có một mẫu tối ưu cho mọi workload.

## 4. Chi phí khi UPDATE

UPDATE có thể rẻ hoặc đắt tùy **cột nào thay đổi** và cấu trúc index nào phụ thuộc vào cột đó.

### 4.1. Cập nhật cột không nằm trong index

Nếu UPDATE chỉ thay đổi cột không được dùng trong bất kỳ index key, INCLUDE column, expression hoặc predicate liên quan, PostgreSQL có thể dùng **HOT update (Heap-Only Tuple)** khi page heap hiện tại còn đủ chỗ.

HOT update cho phép tạo phiên bản tuple mới trong cùng heap page mà không cần tạo index entry mới cho mọi index. Điều kiện chính là không thay đổi các cột được index tham chiếu và tuple mới có thể nằm trên cùng page; vì thế HOT không được bảo đảm cho mọi UPDATE.

Ví dụ, nếu chỉ mục duy nhất là trên `customer_id`:

```sql
UPDATE orders
SET internal_note = 'Đã xác nhận qua điện thoại'
WHERE order_id = 1001;
```

Nếu `internal_note` không được index tham chiếu và còn chỗ trên heap page, PostgreSQL có thể thực hiện HOT update. Nếu page không đủ chỗ, hoặc cột thay đổi được index dùng tới, DBMS có thể phải cập nhật index.

### 4.2. Cập nhật cột đang được index

Nếu đổi `customer_id`, `created_at` hoặc một cột được lưu trong INCLUDE, index liên quan phải phản ánh giá trị mới. Về khái niệm, DBMS cần làm cho khóa cũ không còn đại diện cho phiên bản mới và tạo entry phù hợp với giá trị mới; chi tiết vật lý được quản lý theo MVCC và loại index.

Ví dụ:

```sql
UPDATE orders
SET customer_id = 205
WHERE order_id = 1001;
```

Nếu bảng có index trên `customer_id` và index ghép `(customer_id, created_at)`, cả hai cấu trúc có thể cần được duy trì. Index khác không phụ thuộc customer_id có thể không cần thay entry nếu điều kiện HOT và các điều kiện liên quan được đáp ứng.

### 4.3. Expression index và partial index cũng tạo phụ thuộc

Index có thể không chứa trực tiếp cột mà truy vấn UPDATE thay đổi, nhưng vẫn phụ thuộc cột đó thông qua biểu thức hoặc predicate.

Ví dụ:

```sql
CREATE INDEX users_lower_email_idx
ON users ((lower(email)));

CREATE INDEX orders_open_created_idx
ON orders (created_at)
WHERE status = 'OPEN';
```

Khi đổi `email`, khóa biểu thức `lower(email)` có thể đổi. Khi đổi `status` từ OPEN sang CLOSED hoặc ngược lại, hàng có thể đi vào hoặc ra khỏi partial index. DBMS phải duy trì đúng tập entry tương ứng.

### 4.4. HOT update và fillfactor

HOT update có lợi vì giảm lượng index maintenance. Để có cơ hội HOT, heap page cần còn chỗ cho phiên bản tuple mới. Table fillfactor thấp hơn 100 có thể để lại khoảng trống trong page khi tạo/ghi lại bảng, nhưng đổi lại bảng cần nhiều page hơn.

Không nên giảm fillfactor theo cảm tính. Hãy đo:

- Tỷ lệ HOT update trong thống kê bảng.
- Tần suất UPDATE và cột được thay đổi.
- Mức tăng kích thước heap.
- I/O và thời gian ghi trước/sau.

Fillfactor của **table** và fillfactor của **B-tree index** là hai cấu hình khác nhau, phục vụ mục tiêu khác nhau.

## 5. Chi phí khi DELETE và MVCC

Trong PostgreSQL, DELETE thường không lập tức xóa vật lý tuple khỏi heap và mọi index. Nó đánh dấu tuple là đã bị xóa bởi transaction; các transaction khác vẫn có thể cần nhìn thấy phiên bản cũ theo quy tắc MVCC.

Sau khi không còn transaction nào cần phiên bản cũ, VACUUM có thể dọn dead tuple và làm không gian được tái sử dụng. Với index, các entry không còn cần thiết cũng có thể được dọn trong quá trình bảo trì.

```mermaid
flowchart TD
    A["DELETE một hàng"] --> B["Tuple được đánh dấu dead theo MVCC"]
    B --> C["Các snapshot cũ có thể còn cần phiên bản"]
    C --> D["VACUUM khi phiên bản không còn cần"]
    D --> E["Không gian có thể tái sử dụng"]
    E --> F["Một số page vẫn thuộc relation, chưa chắc trả về OS"]
```

### 5.1. Vì sao DELETE không lập tức giảm dung lượng file?

DELETE làm hàng không còn hiển thị với snapshot mới, nhưng page và index entry có thể vẫn chiếm chỗ cho tới khi cleanup. Sau VACUUM thường, không gian trống được đánh dấu để tái sử dụng bên trong relation; kích thước file trên filesystem thường không giảm tương ứng ngay lập tức.

`VACUUM FULL` có thể viết lại bảng và trả bớt dung lượng về hệ điều hành, nhưng cần khóa mạnh và thêm không gian tạm. Đây là thao tác bảo trì có tác động lớn, không phải bước mặc định sau mỗi DELETE.

### 5.2. Delete nhiều hàng và index

Khi xóa một lượng lớn hàng:

- Heap page có nhiều dead tuple.
- Index có thể còn entry tham chiếu tới phiên bản tuple cũ.
- VACUUM cần làm việc trên heap và các index liên quan.
- Nếu xóa rồi nạp lại thường xuyên, bloat có thể tăng và cần đánh giá cách bảo trì.

Index không tự giảm dung lượng ngay khi số hàng giảm. Cần theo dõi kích thước, dead tuple, mức sử dụng và kế hoạch VACUUM/REINDEX phù hợp.

## 6. WAL và write amplification

Một lần INSERT/UPDATE/DELETE có thể làm thay đổi heap page và nhiều index page. PostgreSQL ghi WAL để bảo vệ khả năng phục hồi các thay đổi đó.

**Write amplification** mô tả việc một thay đổi logic nhỏ có thể gây ra lượng ghi vật lý/logical lớn hơn do nhiều tầng cấu trúc phải cập nhật. Ví dụ một UPDATE một hàng có thể:

- Tạo tuple version mới trong heap.
- Cập nhật một hoặc nhiều index.
- Ghi WAL cho thay đổi heap và index.
- Gây page split hoặc page cleanup.
- Tạo thêm công việc cho checkpoint, background writer và VACUUM.

Không có hệ số write amplification cố định cho mọi index. Nó phụ thuộc số index, loại index, số cột khóa, phân bố khóa, page split, fillfactor, mức cache và mẫu cập nhật.

### 6.1. Index làm tăng WAL

Mỗi index page thay đổi có thể tạo WAL record. Với nhiều index, lượng WAL sinh ra từ workload ghi thường tăng; điều này ảnh hưởng:

- Băng thông lưu WAL.
- Thời gian flush WAL khi commit.
- Dung lượng WAL archive và replication stream.
- Tốc độ replay trên standby.
- Khối lượng phục hồi sau crash hoặc PITR.

### 6.2. Ghi index có thể cạnh tranh với truy vấn đọc

Index page và heap page cùng chia sẻ buffer cache. Nhiều index lớn có thể làm working set vượt RAM, đẩy các page thường dùng ra khỏi cache. Khi đó truy vấn đọc vốn nhanh có thể phát sinh thêm cache miss và I/O.

Một index ít được dùng vẫn chiếm storage và có thể tạo cache pressure; nó không miễn phí chỉ vì ứng dụng không trực tiếp truy vấn index đó thường xuyên.

## 7. Dung lượng của chỉ mục

Dung lượng index phụ thuộc nhiều yếu tố:

- Số lượng entry.
- Độ rộng khóa (ví dụ UUID, text dài hoặc nhiều cột).
- Cột INCLUDE bổ sung.
- Cấu trúc index và các page nội bộ.
- Fillfactor và khoảng trống dự phòng.
- Page split, dead entry và bloat.
- Loại index: B-tree, GIN, GiST, BRIN, Hash có cấu trúc khác nhau.

### 7.1. Vì sao khóa rộng làm index lớn?

Một B-tree index cần lưu khóa để so sánh và định vị entry, cùng thông tin tham chiếu tới tuple. Khóa ghép nhiều cột hoặc cột text dài làm mỗi entry lớn hơn; page chứa được ít entry hơn, cây có thể cần nhiều page hơn.

Thêm INCLUDE column giúp có thể phục vụ truy vấn từ index, nhưng dữ liệu cột bổ sung cũng chiếm chỗ và làm tăng chi phí ghi. INCLUDE không tham gia thứ tự tìm kiếm như các cột key của B-tree, nhưng vẫn là dữ liệu được lưu trong leaf tuple và cần duy trì khi thay đổi.

### 7.2. Partial index giảm số entry

Partial index chỉ lưu các hàng thỏa predicate:

```sql
CREATE INDEX orders_open_created_idx
ON orders (created_at)
WHERE status = 'OPEN';
```

Nếu chỉ 5% đơn có status OPEN, index này có thể nhỏ hơn nhiều so với index trên toàn bộ created_at. Khi hàng chuyển sang trạng thái khác, entry có thể bị loại khỏi partial index; khi hàng chuyển thành OPEN, entry cần được thêm.

### 7.3. Composite index và thứ tự cột

Index ghép trên `(customer_id, created_at)` hỗ trợ tốt các truy vấn lọc theo customer_id và có thể lọc/sắp xếp tiếp theo created_at. Nó không nhất thiết thay thế index đơn trên created_at cho truy vấn chỉ lọc theo thời gian.

Không nên tạo index đơn, index ghép và nhiều biến thể gần giống nhau nếu chưa chứng minh mỗi cấu trúc phục vụ workload khác nhau. Các index trùng lặp hoặc dư thừa làm tăng storage và chi phí ghi mà ít đem lại lợi ích đọc.

## 8. Chi phí theo loại index trong PostgreSQL

Các loại index có cấu trúc và chi phí duy trì khác nhau. Chọn theo kiểu truy vấn thực tế, không chọn chỉ vì một loại “nhanh hơn”.

| Loại index | Truy vấn thường hỗ trợ | Chi phí/đặc điểm ghi và lưu trữ |
|---|---|---|
| **B-tree** | So sánh bằng, range, ORDER BY, prefix phù hợp | Mỗi hàng phù hợp thường có entry; page split, cân bằng cây, khóa ghép và entry rộng làm tăng chi phí |
| **Hash** | So sánh bằng | Cấu trúc dành cho equality; không hỗ trợ range/order như B-tree; vẫn cần entry và WAL |
| **GIN** | Mảng, JSONB, full-text và dữ liệu một hàng có nhiều thành phần tìm kiếm | Một hàng có thể sinh nhiều key entry; index có thể lớn và ghi tốn kém; có cơ chế pending list/fastupdate tùy cấu hình |
| **GiST** | Không gian, range, tìm kiếm theo toán tử chuyên biệt | Chi phí phụ thuộc operator class, cấu trúc cây và độ chồng lấn; không có một chi phí chung cho mọi kiểu dữ liệu |
| **BRIN** | Bảng lớn có tương quan vật lý theo vùng page, ví dụ thời gian tăng dần | Thường nhỏ và ít entry hơn; lưu summary theo block range, có thể phải recheck heap và kém chọn lọc nếu dữ liệu phân tán |

### 8.1. B-tree

B-tree là lựa chọn mặc định phổ biến cho khóa, so sánh bằng và range. Nó cần cập nhật leaf page khi khóa mới xuất hiện, và đôi khi phải split page. Index lớn hơn có thể cần thêm tầng cây, làm tăng số page cần truy cập.

### 8.2. GIN

GIN phù hợp khi một hàng chứa nhiều giá trị có thể tra cứu riêng, như token văn bản, phần tử mảng hoặc key/value trong JSONB. Một hàng có thể tạo nhiều posting/entry, vì vậy ghi và dung lượng có thể lớn hơn B-tree trên một giá trị đơn.

PostgreSQL GIN có cơ chế `fastupdate` và pending list để gom một số thay đổi trước khi hợp nhất vào cấu trúc chính. Cơ chế này có thể làm INSERT nhanh hơn trong một số workload nhưng pending list cần được cleanup; nếu cleanup xảy ra trong lúc truy vấn hoặc bảo trì, latency có thể tăng. Cần đánh giá theo pattern ghi và truy vấn.

### 8.3. BRIN

BRIN lưu summary cho các block range, nên thường rất gọn trên bảng lớn có dữ liệu tương quan với thứ tự vật lý. Ghi mới có thể làm summary của range thay đổi; dữ liệu cập nhật ngẫu nhiên làm giảm chất lượng summary và tăng số page phải recheck.

### 8.4. Partial và expression index

Partial index giảm số hàng được lưu bằng predicate. Expression index lưu kết quả biểu thức, ví dụ `lower(email)`. Cả hai có thể giảm dung lượng hoặc hỗ trợ truy vấn đặc thù, nhưng mọi INSERT/UPDATE liên quan phải đánh giá điều kiện/biểu thức và duy trì entry đúng.

## 9. Ví dụ PostgreSQL: thêm index và đo chi phí

Phần lab tạo bảng sự kiện và so sánh dung lượng trước/sau khi thêm index. Chỉ chạy trong database học tập. Không dùng schema hoặc dữ liệu production cho ví dụ.

### 9.1. Tạo bảng và dữ liệu

```sql
CREATE SCHEMA index_cost_lab;

CREATE TABLE index_cost_lab.events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO index_cost_lab.events
    (account_id, occurred_at, status, payload)
SELECT
    (g % 10000)::BIGINT,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + g::DOUBLE PRECISION * INTERVAL '1 second',
    CASE WHEN g % 5 = 0 THEN 'OPEN' ELSE 'CLOSED' END,
    repeat('x', 100)
FROM generate_series(1, 200000) AS gs(g);

ANALYZE index_cost_lab.events;
```

Bảng đã có PK trên event_id, nên đã có một index. Ghi nhận kích thước ban đầu:

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('index_cost_lab.events'::regclass)
    ) AS heap_size,
    pg_size_pretty(
        pg_indexes_size('index_cost_lab.events'::regclass)
    ) AS all_indexes_size,
    pg_size_pretty(
        pg_total_relation_size('index_cost_lab.events'::regclass)
    ) AS total_size;
```

### 9.2. Thêm index và đo lại

```sql
CREATE INDEX events_account_idx
ON index_cost_lab.events (account_id);

CREATE INDEX events_account_time_idx
ON index_cost_lab.events (account_id, occurred_at DESC);

CREATE INDEX events_open_time_idx
ON index_cost_lab.events (occurred_at)
WHERE status = 'OPEN';
```

Đo lại:

```sql
SELECT
    pg_size_pretty(
        pg_relation_size('index_cost_lab.events'::regclass)
    ) AS heap_size,
    pg_size_pretty(
        pg_indexes_size('index_cost_lab.events'::regclass)
    ) AS all_indexes_size,
    pg_size_pretty(
        pg_total_relation_size('index_cost_lab.events'::regclass)
    ) AS total_size;
```

Kích thước index tăng vì có thêm ba cấu trúc. `pg_relation_size` ở đây đo relation heap chính; `pg_indexes_size` đo tổng dung lượng index của bảng; `pg_total_relation_size` bao gồm bảng, index và các thành phần liên quan như TOAST nếu có.

### 9.3. Xem dung lượng từng index

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'index_cost_lab'
  AND relname = 'events'
ORDER BY pg_relation_size(indexrelid) DESC;
```

Các trường `idx_scan`, `idx_tup_read`, `idx_tup_fetch` là thống kê tích lũy từ thời điểm thống kê được reset/khởi tạo. `idx_tup_fetch` phản ánh heap fetch liên quan tới index scan và không phải phép đếm đơn giản mọi hàng ứng dụng đã nhận trong mọi kế hoạch. Index mới chưa được truy vấn có thể có `idx_scan = 0`; điều đó chưa đủ kết luận index vô dụng trong workload khác hoặc trong constraint.

### 9.4. Quan sát chi phí UPDATE

Thử cập nhật cột không nằm trong index:

```sql
UPDATE index_cost_lab.events
SET payload = repeat('y', 100)
WHERE event_id BETWEEN 1000 AND 5000;
```

Sau đó thử cập nhật cột được index dùng:

```sql
UPDATE index_cost_lab.events
SET account_id = account_id + 100000
WHERE event_id BETWEEN 1000 AND 5000;
```

Lần cập nhật thứ hai có thể cần duy trì các index chứa account_id, gồm cả index đơn và index ghép. Kết quả HOT update còn phụ thuộc page còn chỗ và các index khác; không thể suy ra chỉ từ tên cột.

### 9.5. Quan sát thống kê bảng

```sql
SELECT
    relname,
    n_tup_ins,
    n_tup_upd,
    n_tup_hot_upd,
    n_tup_del,
    n_dead_tup
FROM pg_stat_user_tables
WHERE schemaname = 'index_cost_lab'
  AND relname = 'events';
```

`n_tup_hot_upd` cho biết số HOT update được ghi nhận; so sánh với `n_tup_upd` để quan sát tỷ lệ cập nhật không cần tạo index entry mới. Thống kê có thể trễ và chịu ảnh hưởng bởi reset, autovacuum hoặc các thao tác khác.

### 9.6. Quan sát truy vấn đọc

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, account_id, occurred_at
FROM index_cost_lab.events
WHERE account_id = 123
ORDER BY occurred_at DESC
LIMIT 20;
```

Truy vấn có thể dùng index ghép `events_account_time_idx`. Hãy so sánh số hàng, buffers, thời gian và kế hoạch trước/sau khi tạo index. Đừng chỉ nhìn thấy `Index Scan` rồi kết luận đã tối ưu: index có thể tăng chi phí ghi và dung lượng nhiều hơn lợi ích đọc mà workload thực sự nhận được.

## 10. VACUUM, bloat và REINDEX

### 10.1. Bloat là gì?

**Bloat** là phần dung lượng dư hoặc kém hiệu quả trong heap/index do các phiên bản hàng cũ, page split, khoảng trống và lịch sử cập nhật/xóa. Bloat làm cấu trúc chiếm nhiều page hơn cần thiết, gây:

- Tăng dung lượng lưu trữ và backup.
- Tăng số page phải đọc cho cùng lượng dữ liệu hữu ích.
- Tăng cache pressure.
- Có thể làm chậm scan và maintenance.

Bloat không thể xác định chính xác chỉ bằng một tỷ lệ chung; cần xem kích thước, số dead tuple, mức sử dụng page và công cụ đo phù hợp.

### 10.2. VACUUM

VACUUM thường giúp:

- Thu hồi dead tuple không còn cần cho snapshot.
- Cho phép tái sử dụng không gian bên trong relation.
- Cập nhật visibility map, hỗ trợ Index Only Scan.
- Ngăn transaction ID wraparound theo cơ chế bảo trì của PostgreSQL.

VACUUM thường không thu nhỏ file relation về filesystem sau khi xóa nhiều dữ liệu. Nó chủ yếu giúp tái sử dụng không gian bên trong relation.

### 10.3. REINDEX

`REINDEX` xây dựng lại index, có thể hữu ích khi index bị bloat đáng kể hoặc cần tái tạo cấu trúc. Tuy nhiên, thao tác này tiêu tốn CPU, I/O và dung lượng tạm; cách khóa phụ thuộc biến thể và phiên bản.

`REINDEX CONCURRENTLY` giảm mức chặn thao tác ghi/đọc trong quá trình xây dựng lại so với cách thông thường, nhưng cần nhiều bước, thời gian và dung lượng hơn; không chạy bên trong transaction block. Nó vẫn tạo tải đáng kể và cần kế hoạch vận hành.

Không nên chạy REINDEX định kỳ theo lịch cứng mà không có bằng chứng bloat hoặc vấn đề hiệu năng.

## 11. Chi phí tạo index và vận hành DDL

Tạo index trên bảng lớn phải đọc dữ liệu, sắp xếp hoặc xây cấu trúc, ghi index page và WAL. Trong thời gian đó, nó có thể cạnh tranh CPU, memory và I/O với workload ứng dụng.

### 11.1. CREATE INDEX thông thường

```sql
CREATE INDEX events_status_idx
ON index_cost_lab.events (status);
```

Tạo index thông thường có thể chặn các thao tác ghi lên bảng trong quá trình build; đọc thường vẫn có thể tiếp tục. Cần xem loại lock và phiên bản PostgreSQL khi lên kế hoạch.

### 11.2. CREATE INDEX CONCURRENTLY

```sql
CREATE INDEX CONCURRENTLY events_status_concurrent_idx
ON index_cost_lab.events (status);
```

`CONCURRENTLY` cho phép INSERT/UPDATE/DELETE tiếp tục trong phần lớn quá trình build, nhưng thường cần nhiều lượt quét và chờ các transaction liên quan. Nó có thể tốn thời gian, I/O và CPU hơn; nếu thất bại có thể để lại index INVALID cần kiểm tra/dọn dẹp.

Lệnh `CREATE INDEX CONCURRENTLY` không được chạy trong transaction block. Đây là lựa chọn triển khai production cần theo dõi, không phải cách tạo index miễn phí.

### 11.3. DROP INDEX

Loại bỏ index có thể giảm chi phí ghi và giải phóng dung lượng, nhưng phải kiểm tra:

- Index có hỗ trợ PRIMARY KEY hoặc UNIQUE constraint không.
- Có truy vấn quan trọng đang phụ thuộc index không.
- Index có phục vụ workload theo mùa hoặc ít chạy nhưng quan trọng không.
- Thống kê sử dụng đã đủ dài và đại diện chưa.

`DROP INDEX CONCURRENTLY` có thể giảm chặn, nhưng có giới hạn và không áp dụng cho index gắn với constraint theo cách tùy ý. Không xóa index chỉ vì `idx_scan = 0` trong một khoảng quan sát ngắn.

## 12. Cân bằng chi phí đọc và ghi

Một index có lợi khi phần đọc tiết kiệm được lớn hơn chi phí duy trì mà nó tạo ra cho workload tổng thể.

| Đặc điểm workload | Khuynh hướng thiết kế |
|---|---|
| Nhiều SELECT chọn lọc, ít ghi | Có thể chấp nhận nhiều index phù hợp |
| Nhiều INSERT liên tục | Hạn chế index dư thừa, chọn index thật sự cần |
| UPDATE thường xuyên trên cột index | Cân nhắc chi phí index maintenance, HOT update và thiết kế lại query |
| DELETE/UPDATE lớn theo batch | Theo dõi dead tuple, vacuum, WAL và bloat |
| Truy vấn lọc theo nhiều cột | Cân nhắc composite/partial index đúng thứ tự và predicate |
| Truy vấn cần dữ liệu từ một vài cột | Cân nhắc INCLUDE/covering index, cân đối dung lượng ghi |
| Bảng lịch sử rất lớn, dữ liệu tương quan thời gian | Cân nhắc BRIN hoặc partitioning nếu workload phù hợp |

### 12.1. Đừng tạo index cho mọi cột

Tạo index cho mọi cột có thể:

- Làm INSERT chậm do phải duy trì nhiều cấu trúc.
- Làm UPDATE tốn kém nếu thay đổi các cột được index tham chiếu.
- Tăng storage, backup và replication traffic.
- Làm cache bị chia nhỏ.
- Tăng công việc VACUUM và bảo trì.

Chỉ mục nên xuất phát từ truy vấn thật, constraint và yêu cầu nghiệp vụ.

### 12.2. Composite index thay cho nhiều index đơn?

Một index ghép có thể hỗ trợ nhiều truy vấn dùng tiền tố cột phù hợp. Ví dụ `(customer_id, created_at)` có thể hỗ trợ lọc theo customer_id và khoảng thời gian của một khách. Nhưng nó không nhất thiết thay thế index trên created_at khi truy vấn chỉ lọc theo thời gian mà không có customer_id.

Hãy kiểm tra workload và kế hoạch thực tế; không tạo cả hai loại chỉ vì “có thể hữu ích”.

### 12.3. Covering index có đánh đổi

Index INCLUDE thêm cột để phục vụ truy vấn mà không cần lấy tất cả dữ liệu từ heap. Nó có thể giảm heap fetch và cải thiện đọc, nhưng:

- Tăng kích thước leaf entry.
- Tăng storage và cache footprint.
- Cột INCLUDE thay đổi có thể làm mất cơ hội HOT update và yêu cầu duy trì index.
- Dữ liệu lớn làm index nặng và tốn chi phí build/backup.

Chỉ thêm INCLUDE khi truy vấn quan trọng thực sự được hưởng lợi.

## 13. Quy trình quyết định giữ hay bỏ index

1. Xác định truy vấn và constraint mà index phục vụ.
2. Thu thập thống kê đủ dài qua các chu kỳ workload.
3. Đo `idx_scan`, số tuple đọc/fetch và dung lượng từng index.
4. Xem EXPLAIN cho các truy vấn quan trọng trước khi thay đổi.
5. Ước lượng tác động ghi bằng INSERT/UPDATE/DELETE đại diện.
6. Kiểm tra index trùng lặp hoặc có tiền tố tương tự, nhưng xác minh khác biệt về thứ tự cột, predicate, INCLUDE và uniqueness.
7. Kiểm tra dependency với constraint và các tác vụ quản trị.
8. Nếu cân nhắc xóa, thử trong môi trường staging hoặc dùng quy trình triển khai có thể rollback.
9. Theo dõi latency, throughput, WAL, lock wait, cache và lỗi ứng dụng sau thay đổi.

Index ít được sử dụng không mặc nhiên vô ích: có thể phục vụ truy vấn hiếm nhưng quan trọng, constraint uniqueness hoặc tác vụ quản trị. Quyết định phải dựa trên vai trò và rủi ro khi bỏ.

## 14. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Index chỉ làm tăng tốc SELECT, không ảnh hưởng ghi.” | INSERT/UPDATE/DELETE phải duy trì các index áp dụng cho hàng. |
| “Mỗi index làm INSERT chậm đúng một lần I/O.” | Chi phí gồm CPU, WAL, page update, cache và có thể page split; không có hệ số cố định. |
| “UPDATE cột không nằm trong key luôn là HOT.” | Còn phụ thuộc INCLUDE, expression, predicate và chỗ trống trên heap page. |
| “DELETE xong file index lập tức nhỏ lại.” | MVCC và VACUUM cần dọn entry; dung lượng relation thường có thể được tái sử dụng thay vì trả ngay về OS. |
| “Index lớn chỉ vì số hàng nhiều.” | Độ rộng khóa, INCLUDE, cấu trúc, fillfactor, page split và bloat đều ảnh hưởng. |
| “Partial index không tốn chi phí ghi.” | Chỉ giảm entry ngoài predicate; DBMS vẫn đánh giá predicate và duy trì hàng vào/ra tập index. |
| “Covering index chỉ thêm lợi ích đọc.” | Nó tăng kích thước và chi phí ghi; thay đổi INCLUDE column có thể ảnh hưởng HOT. |
| “REINDEX là thao tác bảo trì không rủi ro.” | Nó tiêu tốn I/O/CPU/dung lượng và có thể cần lock; phải lên kế hoạch. |
| “idx_scan bằng 0 nghĩa là xóa được.” | Cần xem thời gian thống kê, constraint, workload hiếm và vai trò vận hành. |
| “CREATE INDEX CONCURRENTLY không gây tải.” | Nó giảm chặn ghi nhưng có thể tốn thêm lượt quét, thời gian và tài nguyên. |

## 15. Bài tập vận dụng

### Bài 1. Chi phí INSERT

Một bảng có PRIMARY KEY và bốn index phụ. Một hàng mới thỏa predicate của ba index phụ. Hãy nêu các cấu trúc cần được duy trì và ít nhất ba loại chi phí có thể phát sinh.

### Bài 2. HOT update

Một bảng có B-tree index trên `account_id`. Một UPDATE chỉ thay đổi `description`. Vì sao PostgreSQL có thể dùng HOT update? Nêu hai điều kiện khiến HOT không xảy ra.

### Bài 3. Partial index

Một bảng có 10 triệu đơn, chỉ 4% đơn ở trạng thái OPEN. So sánh index toàn bảng trên `created_at` với partial index chỉ chứa đơn OPEN. Partial index giảm chi phí nào và vẫn phải trả chi phí gì khi trạng thái đơn thay đổi?

### Bài 4. DELETE và VACUUM

Sau khi xóa 50% hàng, `pg_total_relation_size` gần như không giảm ngay. Giải thích vì sao và phân biệt VACUUM thường với VACUUM FULL.

### Bài 5. Covering index

Một truy vấn lọc theo `customer_id`, lấy thêm `status` và `created_at`. Đề xuất B-tree index có INCLUDE. Nêu ít nhất hai đánh đổi.

### Bài 6. Quyết định bỏ index

Một index có `idx_scan = 0` trong 24 giờ. Có nên xóa ngay không? Liệt kê các kiểm tra cần làm trước khi quyết định.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** DBMS duy trì heap, PRIMARY KEY index và ba index phụ mà hàng thỏa predicate. Chi phí có thể gồm CPU tạo/so sánh entry, WAL cho heap/index page, I/O/page split, cache footprint và kiểm tra uniqueness/constraint.

**Bài 2.** Nếu `description` không được index tham chiếu và tuple mới có chỗ trên cùng heap page, PostgreSQL có thể tạo phiên bản mới trên page đó mà không cập nhật index. HOT không xảy ra nếu page không đủ chỗ hoặc UPDATE thay đổi cột được dùng trong key, INCLUDE, expression hay predicate của index.

**Bài 3.** Partial index chỉ chứa khoảng 4% hàng OPEN nên có thể nhỏ hơn, giảm page cần lưu/cache và chi phí duy trì đối với các hàng CLOSED không thuộc index. Khi status đổi CLOSED → OPEN phải thêm entry; OPEN → CLOSED phải loại entry. Predicate vẫn cần được đánh giá.

**Bài 4.** DELETE đánh dấu tuple dead theo MVCC; entry và page chỉ được dọn khi không còn snapshot cần phiên bản cũ và VACUUM thực hiện cleanup. VACUUM thường giúp tái sử dụng không gian trong relation, thường không trả file về OS; VACUUM FULL viết lại bảng và có thể thu nhỏ file nhưng cần khóa mạnh và dung lượng tạm.

**Bài 5.**

```sql
CREATE INDEX orders_customer_cover_idx
ON orders (customer_id)
INCLUDE (status, created_at);
```

Đánh đổi: index lớn hơn; INSERT/UPDATE phải duy trì các cột INCLUDE; thay đổi status/created_at có thể làm mất cơ hội HOT; thêm I/O, WAL và cache footprint. Index Only Scan còn phụ thuộc visibility map.

**Bài 6.** Không xóa ngay. Kiểm tra khoảng thống kê và thời điểm reset, workload theo mùa/định kỳ, constraint PRIMARY KEY/UNIQUE, truy vấn hiếm nhưng quan trọng, dependency, kế hoạch truy vấn và khả năng index khác thay thế. Thử trong staging hoặc quy trình có thể rollback rồi theo dõi sau thay đổi.

</details>

## 16. Tổng kết

- Index giúp giảm chi phí đọc cho truy vấn phù hợp nhưng là cấu trúc phụ trợ phải được duy trì trong suốt vòng đời dữ liệu.
- INSERT có thể tạo entry trong mọi index áp dụng; UPDATE cột được index tham chiếu có thể phải duy trì nhiều index; DELETE cần cleanup theo MVCC và VACUUM.
- B-tree có thể phát sinh page split; HOT update giúp giảm index maintenance khi không đổi cột liên quan và còn chỗ trên heap page.
- Index làm tăng WAL, I/O, cache footprint, dung lượng lưu trữ, backup và chi phí phục hồi.
- Partial index giảm số entry; composite, expression và covering index giải quyết workload cụ thể nhưng vẫn có chi phí ghi/bảo trì.
- GIN, GiST, BRIN, Hash và B-tree có đặc tính khác nhau; phải chọn theo toán tử truy vấn và mô hình dữ liệu.
- `pg_relation_size`, `pg_indexes_size`, `pg_total_relation_size`, `pg_stat_user_indexes` và `pg_stat_user_tables` giúp đo dung lượng và hành vi sử dụng.
- VACUUM, REINDEX và CREATE INDEX CONCURRENTLY đều tiêu tốn tài nguyên; cần lập kế hoạch theo tải và phiên bản PostgreSQL.
- Không tạo index theo cảm tính hoặc xóa chỉ vì một thống kê ngắn hạn cho thấy ít sử dụng. Hãy cân bằng lợi ích đọc với chi phí ghi, storage và vận hành.

Trước khi thêm một index, hãy hỏi: **“Truy vấn nào sẽ được cải thiện, bao nhiêu lần chạy, và mỗi lần ghi phải trả thêm những gì?”**. Đánh giá cả hai phía đọc và ghi giúp thiết kế index phù hợp với workload thay vì chỉ tối ưu một câu SELECT riêng lẻ.
