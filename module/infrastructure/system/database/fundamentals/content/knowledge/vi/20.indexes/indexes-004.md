# Chỉ mục băm và kiểu tra cứu phù hợp

> **Chương:** Chỉ mục  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL. Các DBMS khác có thể triển khai hash index và giới hạn của nó khác nhau.

Khi một ứng dụng thường xuyên tìm một bản ghi bằng phép so sánh bằng, ví dụ tra người dùng theo mã định danh hoặc tìm một khóa tra cứu chính xác, **chỉ mục băm (hash index)** là một kiểu cấu trúc có thể cân nhắc. Nó dùng hàm băm để ánh xạ giá trị khóa sang một mã băm, từ đó tìm các mục có khả năng khớp mà không phải quét toàn bộ bảng.

Tuy nhiên, hash index **không phải chỉ mục dùng được cho mọi phép tìm kiếm**. Trong PostgreSQL, nó hỗ trợ phép so sánh bằng (`=`), không hỗ trợ truy vấn khoảng hoặc sắp xếp theo khóa, không thể tạo chỉ mục duy nhất và chỉ mục được tạo trên một cột. Vì vậy, nó chỉ phù hợp với một số workload equality-only đã được đo kiểm. Với phần lớn nhu cầu tra cứu thông thường, **B-tree vẫn là lựa chọn mặc định linh hoạt hơn**.

Bài học dùng PostgreSQL để giải thích nguyên lý, giới hạn, cách tạo chỉ mục băm, đọc kế hoạch thực thi và quyết định kiểu tra cứu phù hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích hàm băm, mã băm và cách hash index hỗ trợ tra cứu.
2. Mô tả vì sao hai giá trị khác nhau có thể tạo cùng mã băm (**hash collision**).
3. Giải thích vì sao PostgreSQL phải kiểm tra lại giá trị ở hàng gốc sau khi tìm qua hash index.
4. Nêu chính xác những phép toán mà hash index PostgreSQL hỗ trợ và không hỗ trợ.
5. Phân biệt hash index với B-tree, hash join, hash aggregate và hash partitioning.
6. Tạo hash index trên một cột và kiểm tra kế hoạch thực thi bằng `EXPLAIN`.
7. Đánh giá độ chọn lọc, tần suất tra cứu, chi phí ghi và kích thước chỉ mục.
8. Hiểu vì sao hash index không bảo đảm tính duy nhất và không thay thế UNIQUE constraint.
9. Chọn B-tree hoặc hash index dựa trên workload thực tế thay vì tên gọi hay giả định hiệu năng.
10. Theo dõi việc sử dụng, bảo trì và triển khai chỉ mục trong môi trường vận hành.

## 2. Hàm băm và chỉ mục băm là gì?

**Hàm băm (hash function)** nhận một giá trị đầu vào và tạo ra một giá trị băm có kích thước cố định. Ví dụ minh họa đơn giản:

```text
hash("C001") -> 0x3A91...
hash("C002") -> 0x7B20...
```

Đây chỉ là ký hiệu minh họa, không phải kết quả của hàm băm PostgreSQL thực tế.

Một **hash index** lưu thông tin băm của giá trị khóa cùng với địa chỉ hàng tương ứng. Khi truy vấn tìm `customer_code = 'C001'`, hệ quản trị tính mã băm cho giá trị cần tìm, dùng mã đó để định vị các mục ứng viên trong chỉ mục, rồi kiểm tra dữ liệu hàng để xác nhận điều kiện.

```mermaid
flowchart TD
    A["Giá trị cần tìm: C001"] --> B["Hàm băm"]
    B --> C["Mã băm"]
    C --> D["Tìm bucket / mục ứng viên"]
    D --> E["Đọc hàng trong bảng"]
    E --> F{"Giá trị thật có bằng C001?"}
    F -->|Có| G["Trả hàng phù hợp"]
    F -->|Không| H["Loại ứng viên do va chạm"]
```

Điểm cốt lõi: **hash index giúp tìm ứng viên bằng mã băm; điều kiện bằng vẫn phải được xác minh trên giá trị thật**.

### 2.1. Hash function không phải hash index

- **Hash function:** phép biến đổi giá trị thành mã băm.
- **Hash index:** cấu trúc chỉ mục được DBMS quản lý, sử dụng hàm băm và lưu tham chiếu tới hàng.
- **Hash join:** thuật toán thực hiện phép nối bằng cách xây cấu trúc băm trong quá trình truy vấn.
- **Hash aggregate:** thuật toán gom nhóm bằng cấu trúc băm.
- **Hash partitioning:** phân phối hàng vào các phân vùng dựa trên giá trị băm.

Các khái niệm cùng dùng kỹ thuật băm nhưng giải quyết bài toán khác nhau. Tạo hash index không có nghĩa mọi phép JOIN hoặc GROUP BY đều tự động dùng chỉ mục đó.

## 3. Hash collision: hai giá trị có thể cùng mã băm

Không gian giá trị đầu vào thường lớn hơn nhiều so với không gian mã băm. Do đó, có thể tồn tại hai giá trị khác nhau cùng tạo ra một mã:

```text
hash("C001") = H
hash("X999") = H
```

Đây là **va chạm băm (hash collision)**. Nó không có nghĩa dữ liệu bị nhập nhằng hoặc kết quả truy vấn sai. DBMS phải kiểm tra lại giá trị thật:

- Nếu giá trị trong hàng bằng giá trị cần tìm, hàng được trả về.
- Nếu chỉ có mã băm trùng nhưng giá trị khác, hàng bị loại.

### 3.1. PostgreSQL lưu gì trong hash index?

Hash index PostgreSQL lưu mã băm 32-bit của khóa cùng với thông tin định vị hàng (tuple identifier/TID). Nó không lưu toàn bộ giá trị gốc như một B-tree key thông thường.

Vì mã băm chỉ là dấu hiệu để tìm ứng viên, truy vấn cần đọc hàng từ heap để xác minh điều kiện equality. Hash index là một kiểu **lossy index**: nhiều giá trị có thể chia sẻ cùng mã băm, nên phải kiểm tra lại dữ liệu thật.

### 3.2. Va chạm ảnh hưởng điều gì?

Va chạm không làm kết quả equality sai, nhưng có thể khiến DBMS phải xem xét thêm hàng ứng viên. Khi nhiều giá trị cùng mã băm hoặc bucket có nhiều mục, số lần đọc và kiểm tra có thể tăng.

Không nên đánh giá hash index chỉ bằng câu “hàm băm tìm nhanh”. Hiệu năng còn phụ thuộc dữ liệu, độ chọn lọc, số hàng, cache, chi phí heap fetch, phân bố khóa và workload ghi.

### 3.3. Không dùng mã băm làm khóa định danh duy nhất

Một mã băm có thể trùng giữa các giá trị khác nhau. Vì thế không dùng một giá trị hash 32-bit làm bằng chứng duy nhất rằng hai khóa nghiệp vụ giống nhau. Nếu cần định danh, dùng khóa có ràng buộc duy nhất phù hợp; nếu cần phát hiện trùng, so sánh giá trị thật và dùng UNIQUE constraint.

## 4. Hash index trong PostgreSQL hỗ trợ kiểu tra cứu nào?

Hash index PostgreSQL hỗ trợ **phép so sánh bằng** trên cột được lập chỉ mục. Ví dụ:

```sql
SELECT customer_id, full_name
FROM customers
WHERE customer_code = 'C001';
```

Nếu cột `customer_code` có hash index phù hợp, planner có thể cân nhắc sử dụng nó cho điều kiện `=`.

Các truy vấn sau không được hash index hỗ trợ theo cách tra cứu B-tree:

```sql
-- So sánh lớn hơn/nhỏ hơn
SELECT * FROM customers
WHERE customer_code > 'C100';

-- Truy vấn khoảng
SELECT * FROM customers
WHERE customer_code BETWEEN 'C100' AND 'C200';

-- Sắp xếp theo khóa
SELECT * FROM customers
ORDER BY customer_code;

-- Tìm tiền tố
SELECT * FROM customers
WHERE customer_code LIKE 'CUS-%';
```

Hash index không lưu thứ tự tăng dần/giảm dần của giá trị khóa, nên không thể dùng để tìm một khoảng liên tục hoặc trả hàng theo thứ tự khóa.

### 4.1. Phép bằng là điều kiện quan trọng

Ví dụ phù hợp về mặt loại toán tử:

- `customer_id = 1001`
- `external_code = 'CUS-00042'`
- `device_key = 'device-abc'`
- `tenant_token = 'token-value'`

Đây là ví dụ về phép bằng; nó **không tự chứng minh** hash index là lựa chọn tốt. Cần xét độ chọn lọc, tần suất, chi phí cập nhật và so sánh với B-tree.

### 4.2. Không nhầm equality với mọi truy vấn có từ khóa WHERE

Một truy vấn có `WHERE` chưa chắc dùng được hash index. Các điều kiện `<`, `>`, `BETWEEN`, `LIKE`, biểu thức tính toán hoặc hàm trên cột cần toán tử/cấu trúc index tương ứng. Hãy xem operator mà planner phải xử lý, không chỉ nhìn việc câu SQL có `WHERE`.

## 5. Giới hạn của hash index PostgreSQL

Một hash index PostgreSQL có các giới hạn quan trọng:

| Đặc điểm | Hash index PostgreSQL |
|---|---|
| Equality bằng `=` | Có |
| Truy vấn khoảng `<`, `>`, `BETWEEN` | Không |
| Hỗ trợ thứ tự `ORDER BY` | Không |
| Prefix search dựa trên thứ tự khóa | Không |
| Unique index | Không |
| Chỉ mục nhiều cột | Không; hash index PostgreSQL là chỉ mục một cột |
| Index-only scan | Không hỗ trợ |
| Kiểm tra lại giá trị thật | Cần thiết do mã băm có thể va chạm |

**Không tạo hash index để thay UNIQUE constraint.** Hash index không thể đảm bảo mỗi giá trị khóa chỉ xuất hiện một lần.

### 5.1. Hash index không thay thế khóa chính

Ví dụ:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_code TEXT NOT NULL,
    full_name TEXT NOT NULL
);
```

Khóa chính `user_id` được PostgreSQL bảo vệ bằng unique B-tree index do ràng buộc PRIMARY KEY tạo ra. Nếu cần tìm `external_code` bằng equality, có thể thử hash index như một lựa chọn bổ sung; nếu nghiệp vụ yêu cầu không trùng mã, hãy tạo UNIQUE constraint/unique B-tree index phù hợp.

```sql
ALTER TABLE app_users
ADD CONSTRAINT uq_app_users_external_code
UNIQUE (external_code);
```

Ràng buộc này bảo vệ tính duy nhất ở database, kể cả khi nhiều transaction ghi đồng thời. Hash index không đảm nhận vai trò ấy.

## 6. Hash index và B-tree: so sánh theo kiểu tra cứu

B-tree là access method phổ biến nhất và thường là lựa chọn đầu tiên. Nó hỗ trợ equality, so sánh thứ tự, truy vấn khoảng và sắp xếp. Hash index chỉ hỗ trợ equality.

| Nhu cầu | Hash | B-tree |
|---|---:|---:|
| `column = value` | Có | Có |
| `column < value` / `> value` | Không | Có |
| `BETWEEN` | Không | Có |
| `ORDER BY column` | Không | Có |
| Tra cứu theo tiền tố với pattern/operator class phù hợp | Không | Có thể |
| Unique constraint/index | Không | Có |
| Nhiều cột trong một index | Không | Có |
| Index-only scan trong PostgreSQL | Không | Có thể, nếu điều kiện phù hợp |
| Lưu thứ tự khóa | Không | Có |

### 6.1. B-tree thường linh hoạt hơn

Một B-tree trên `customer_code` có thể phục vụ cả:

```sql
WHERE customer_code = 'C001'
```

và:

```sql
WHERE customer_code >= 'C100'
  AND customer_code < 'C200'
ORDER BY customer_code;
```

Hash index chỉ phù hợp với phép bằng. Nếu workload có thể phát triển thêm lọc khoảng, sort hoặc prefix search, B-tree thường giúp tránh phải duy trì thêm một loại index khác.

### 6.2. Hash index có luôn nhanh hơn B-tree cho equality không?

Không. Không có quy tắc rằng hash index luôn nhanh hơn hoặc nhỏ hơn B-tree cho mọi phép equality. Chi phí thực tế phụ thuộc:

- Số hàng và kích thước khóa.
- Mức độ chọn lọc của điều kiện.
- Phân bố giá trị và số ứng viên phải recheck.
- Số lần truy vấn đọc và số lần ghi/cập nhật.
- Cache, bộ nhớ, tốc độ lưu trữ và kế hoạch thực thi.
- Phiên bản PostgreSQL, operator class và kiểu dữ liệu.

Chỉ cân nhắc hash index khi workload chủ yếu là equality và phép đo trên dữ liệu đại diện chứng minh lợi ích đủ bù chi phí vận hành.

## 7. Tạo hash index trong PostgreSQL

Cú pháp:

```sql
CREATE INDEX index_name
ON table_name
USING HASH (column_name);
```

Ví dụ:

```sql
CREATE INDEX idx_app_users_external_code_hash
ON app_users
USING HASH (external_code);
```

Điều kiện cần nhớ:

1. Kiểu dữ liệu phải có hash operator class phù hợp.
2. Hash index PostgreSQL được tạo trên **một cột**.
3. Không thêm từ khóa `UNIQUE` cho hash index.
4. Hash index dùng cho phép bằng, không dùng để sắp xếp/range.
5. Tạo index không bảo đảm planner sẽ chọn index ở mọi truy vấn.

### 7.1. Xác nhận index đã tồn tại

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND tablename = 'app_users';
```

Cột `indexdef` cho biết access method, ví dụ `USING hash` hoặc `USING btree`.

### 7.2. Kiểm tra kiểu dữ liệu

PostgreSQL cần hàm băm tương thích với equality operator của kiểu dữ liệu. Các kiểu built-in thông dụng như integer, bigint và text có hỗ trợ phù hợp. Với kiểu dữ liệu tự định nghĩa, operator class/hash support function phải bảo đảm **nếu hai giá trị được xem là bằng nhau thì mã băm của chúng cũng phải bằng nhau**.

Nếu quy tắc equality và hash function không nhất quán, index có thể không trả đúng tập ứng viên. Không tự tạo operator class cho kiểu riêng nếu chưa hiểu đầy đủ hợp đồng của PostgreSQL.

## 8. Phòng thực nghiệm: tạo dữ liệu đủ lớn để xem kế hoạch

Mục tiêu là so sánh một bảng dùng hash index và một bảng dùng B-tree index với dữ liệu giống nhau. Thực hiện trong database học tập riêng.

### 8.1. Tạo hai bảng giống dữ liệu

```sql
DROP TABLE IF EXISTS hash_lab_hash;
DROP TABLE IF EXISTS hash_lab_btree;

CREATE TABLE hash_lab_hash (
    id BIGINT NOT NULL,
    lookup_key TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO hash_lab_hash(id, lookup_key, payload)
SELECT
    g,
    'USR-' || lpad(g::TEXT, 6, '0'),
    repeat('x', 40)
FROM generate_series(1, 100000) AS g;

CREATE TABLE hash_lab_btree (
    LIKE hash_lab_hash INCLUDING ALL
);

INSERT INTO hash_lab_btree
SELECT * FROM hash_lab_hash;
```

Mỗi bảng có 100.000 hàng. Cột `lookup_key` có giá trị phân biệt trong bộ dữ liệu này; cột `payload` mô phỏng một phần dữ liệu cần trả về.

### 8.2. Tạo hai kiểu chỉ mục

```sql
CREATE INDEX idx_hash_lab_hash_lookup
ON hash_lab_hash
USING HASH (lookup_key);

CREATE INDEX idx_hash_lab_btree_lookup
ON hash_lab_btree
USING BTREE (lookup_key);

ANALYZE hash_lab_hash;
ANALYZE hash_lab_btree;
```

Bây giờ mỗi bảng có cùng dữ liệu nhưng access method khác nhau.

### 8.3. Tra cứu equality bằng hash index

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, payload
FROM hash_lab_hash
WHERE lookup_key = 'USR-042000';
```

Planner có thể chọn một `Index Scan` sử dụng `idx_hash_lab_hash_lookup`. Kết quả dự kiến là một hàng có `id = 42000`. Nếu planner chọn Seq Scan, hãy đọc phần 9 trước khi kết luận index không hoạt động.

### 8.4. Tra cứu equality bằng B-tree

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, payload
FROM hash_lab_btree
WHERE lookup_key = 'USR-042000';
```

Planner có thể chọn `Index Scan` dùng `idx_hash_lab_btree_lookup`. Cả hai truy vấn đều tìm một giá trị bằng; sự khác nhau nằm ở cấu trúc chỉ mục và chi phí được planner ước lượng.

### 8.5. Đọc kế hoạch thực thi

Các trường nên quan sát:

- **Scan type:** `Index Scan`, `Bitmap Index Scan`, `Bitmap Heap Scan` hay `Seq Scan`.
- **Index Cond:** điều kiện được đưa vào index access.
- **Recheck Cond:** điều kiện cần kiểm tra lại ở heap trong một số dạng scan lossy, đặc biệt dễ thấy với bitmap scan.
- **Rows:** số hàng ước lượng và thực tế.
- **Buffers:** số block được hit/read.
- **Execution Time:** thời gian của lần chạy được đo.

Một hash index cần kiểm tra lại giá trị thật vì collision. Kế hoạch cụ thể có thể biểu diễn bước recheck khác nhau theo loại scan; không nên yêu cầu một dòng EXPLAIN cố định trên mọi phiên bản hoặc mọi dữ liệu.

### 8.6. Không có một kế hoạch cố định cho mọi máy

Planner quyết định dựa trên thống kê, chi phí và cấu hình. Với bảng nhỏ, cache nóng hoặc điều kiện trả về nhiều hàng, `Seq Scan` có thể rẻ hơn index scan. Đây không phải lỗi.

Có thể xem xét thử nghiệm ép planner tránh Seq Scan trong một phiên lab để quan sát index, nhưng không dùng `enable_seqscan = off` như cách tối ưu production. Hãy giữ lại kế hoạch mặc định để đánh giá quyết định thật của planner.

## 9. Vì sao planner có thể không chọn hash index?

Việc index tồn tại không có nghĩa mọi truy vấn equality đều dùng nó.

Planner có thể chọn Seq Scan khi:

- Bảng nhỏ, đọc tuần tự rẻ hơn.
- Điều kiện có độ chọn lọc thấp và trả về nhiều hàng.
- Thống kê chưa được cập nhật hoặc không phản ánh phân bố dữ liệu.
- Kiểu tham số/operator không khớp operator class của index.
- Hàm hoặc cast trên cột khiến biểu thức không khớp index.
- Chi phí heap fetch và recheck lớn hơn lợi ích truy cập qua index.

### 9.1. Cập nhật thống kê

Sau khi nạp nhiều dữ liệu hoặc thay đổi phân bố lớn, chạy:

```sql
ANALYZE hash_lab_hash;
ANALYZE hash_lab_btree;
```

Trong vận hành, autovacuum/analyze thường quản lý thống kê; DBA cần kiểm tra nếu planner ước lượng sai đáng kể.

### 9.2. Điều kiện phải khớp kiểu dữ liệu

Nếu `lookup_key` là TEXT nhưng ứng dụng ép cột thành một biểu thức khác, ví dụ:

```sql
WHERE lower(lookup_key) = 'usr-042000'
```

index trên `lookup_key` không nhất thiết dùng được cho biểu thức `lower(lookup_key)`. Có thể cần thiết kế biểu thức/kiểu index khác. Không cast cột tùy tiện rồi mong hash index gốc luôn được sử dụng.

### 9.3. Độ chọn lọc quan trọng

Nếu một cột có vài giá trị lặp lại trên phần lớn bảng, truy vấn equality có thể trả về rất nhiều hàng. Index không làm lượng dữ liệu phải đọc biến mất. Hãy xem số hàng thực tế và tính chọn lọc trước khi quyết định index.

## 10. Kiểm tra giới hạn: range và ORDER BY

Hash index chỉ hỗ trợ equality. Dùng bảng B-tree để quan sát một truy vấn khoảng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, lookup_key
FROM hash_lab_btree
WHERE lookup_key >= 'USR-042000'
  AND lookup_key < 'USR-042100'
ORDER BY lookup_key;
```

B-tree có thể sử dụng thứ tự khóa để tìm khoảng và trả dữ liệu theo thứ tự thích hợp.

Thử cùng điều kiện trên bảng hash:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, lookup_key
FROM hash_lab_hash
WHERE lookup_key >= 'USR-042000'
  AND lookup_key < 'USR-042100'
ORDER BY lookup_key;
```

Hash index không có toán tử range hoặc thứ tự để phục vụ điều kiện này; planner phải chọn đường truy cập khác, thường là Seq Scan kèm sort nếu cần.

### 10.1. Prefix search

```sql
SELECT id, lookup_key
FROM hash_lab_btree
WHERE lookup_key LIKE 'USR-042%';
```

Khả năng B-tree hỗ trợ pattern prefix phụ thuộc collation/operator class và cách viết truy vấn. Hash index không hỗ trợ tìm tiền tố vì không lưu thứ tự các giá trị khóa. Nếu ứng dụng cần tìm chuỗi con hoặc full-text, hãy xem các công cụ/index phù hợp khác, không cố dùng hash index.

## 11. Hash index không bảo đảm duy nhất

Một hàm băm có thể tạo cùng mã cho hai giá trị khác nhau. Bản thân hash index không thể thay thế cơ chế kiểm tra tính duy nhất trên giá trị thật.

Không hợp lệ về ý tưởng:

```sql
-- Hash index không phải unique index.
CREATE UNIQUE INDEX idx_unique_hash
ON app_users USING HASH (external_code);
```

PostgreSQL không hỗ trợ unique hash index. Nếu nghiệp vụ yêu cầu mã ngoài không được trùng:

```sql
ALTER TABLE app_users
ADD CONSTRAINT uq_app_users_external_code
UNIQUE (external_code);
```

Ràng buộc UNIQUE sẽ tạo cơ chế chỉ mục phù hợp (B-tree trong PostgreSQL) và bảo vệ cả các thao tác ghi đồng thời. Nếu chỉ cần tìm nhanh mà không yêu cầu duy nhất, có thể thử hash index, nhưng vẫn cần đo hiệu năng và cân nhắc B-tree.

### 11.1. Kiểm tra trùng trước bằng SELECT không đủ

Hai transaction có thể cùng chạy SELECT kiểm tra mã chưa tồn tại, cả hai đều nhận “không có”, rồi cùng INSERT. Chỉ ràng buộc UNIQUE ở database mới là lớp bảo vệ đồng bộ đáng tin cậy cho quy tắc duy nhất.

## 12. Hash index một cột và bài toán nhiều điều kiện

PostgreSQL hash index là chỉ mục **một cột**. Ví dụ:

```sql
SELECT *
FROM app_users
WHERE tenant_id = 10
  AND external_code = 'CUS-00042';
```

Nếu thường xuyên lọc đồng thời theo tenant và mã, hash index trên `external_code` riêng lẻ không phải composite index cho cả hai điều kiện. Có thể cân nhắc B-tree nhiều cột:

```sql
CREATE INDEX idx_app_users_tenant_external
ON app_users USING BTREE (tenant_id, external_code);
```

B-tree composite có thể hỗ trợ truy vấn equality theo cả hai cột và một số truy vấn theo cột dẫn đầu. Thứ tự cột cần căn cứ vào workload, điều kiện lọc và các truy vấn khác.

Không tạo một hash index riêng cho mỗi cột rồi giả định planner luôn kết hợp chúng tốt hơn một composite index. So sánh kế hoạch và số lần đọc thực tế.

## 13. Chọn hash index cho workload equality-only

Hash index có thể đáng thử khi phần lớn truy vấn:

- So sánh một cột với một giá trị bằng `=`.
- Dùng kiểu dữ liệu có hash operator class phù hợp.
- Không cần range, sort, prefix search hoặc unique enforcement trên index đó.
- Có độ chọn lọc đủ tốt để tránh đọc phần lớn bảng.
- Có tần suất đọc equality cao và chi phí index bổ sung được chấp nhận.
- Đã được đo bằng dữ liệu và tải gần với môi trường thật.

Ví dụ workload có thể khảo sát:

| Trường | Truy vấn | Câu hỏi cần trả lời |
|---|---|---|
| Mã thiết bị | `device_code = $1` | Có phải phần lớn truy vấn là equality? |
| Khóa ngoài hệ thống | `external_ref = $1` | Có cần UNIQUE không? |
| Token tra cứu | `lookup_token = $1` | Có cần sắp xếp/range không? |
| Mã phiên | `session_key = $1` | Tần suất insert/delete lớn tới đâu? |

Đây là các ứng viên để **đo thử**, không phải danh sách “nên dùng hash” mặc định. Nếu khóa phải duy nhất hoặc truy vấn có thêm điều kiện/range, B-tree có thể phù hợp hơn.

## 14. Những trường hợp nên chọn B-tree hoặc kiểu index khác

### 14.1. Chọn B-tree khi cần nhiều dạng so sánh

Dùng B-tree khi truy vấn cần equality cùng với:

- `<`, `<=`, `>`, `>=`.
- `BETWEEN` và truy vấn khoảng.
- `ORDER BY`.
- Unique constraint/index.
- Nhiều cột trong cùng index.
- Một số kiểu prefix search khi collation/operator class phù hợp.

### 14.2. Chọn kiểu index theo cấu trúc dữ liệu và toán tử

| Nhu cầu | Kiểu index có thể khảo sát |
|---|---|
| Equality, range, sort, unique | B-tree |
| Equality-only trên một cột | Hash hoặc B-tree; đo trước khi chọn |
| Tìm kiếm văn bản theo từ/token | GIN với full-text search |
| Truy vấn phần tử trong JSONB/array | GIN tùy operator class |
| Dữ liệu không gian và quan hệ hình học | GiST hoặc SP-GiST tùy loại truy vấn |
| Dữ liệu lớn, thứ tự vật lý tương quan | BRIN có thể phù hợp |

Không chọn index chỉ dựa vào kiểu dữ liệu. Hãy chọn theo **toán tử và dạng truy vấn** thực tế.

## 15. Hash index và phân vùng băm không giống nhau

Hai khái niệm dễ nhầm:

**Hash index** là cấu trúc index trên một cột để hỗ trợ phép equality. Nó không chia bảng thành các bảng con.

**Hash partitioning** phân phối hàng vào các partition theo hàm băm của khóa phân vùng. Nó là chiến lược tổ chức dữ liệu ở mức bảng, không tự tạo hash index trên từng partition.

Ví dụ cú pháp phân vùng băm PostgreSQL:

```sql
CREATE TABLE events (
    event_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    payload JSONB NOT NULL
) PARTITION BY HASH (tenant_id);

CREATE TABLE events_p0
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 0);

CREATE TABLE events_p1
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 1);

CREATE TABLE events_p2
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 2);

CREATE TABLE events_p3
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 3);
```

Partitioning giúp chia dữ liệu và có thể hỗ trợ partition pruning khi truy vấn có điều kiện phù hợp trên khóa phân vùng. Nó không thay thế index cho các truy vấn bên trong từng partition.

## 16. Hash index và hash join/hash aggregate

Khi xem `EXPLAIN`, bạn có thể gặp các node `Hash Join` hoặc `HashAggregate`. Chúng không chứng minh query đã dùng hash index.

- **Hash Join:** DBMS xây một hash table từ một đầu vào join rồi dò các hàng ở đầu vào kia.
- **HashAggregate:** DBMS dùng cấu trúc băm để gom nhóm.
- **Hash Index Scan:** truy cập bảng thông qua hash index đã được tạo trên cột.

Một truy vấn có thể sử dụng `Hash Join` mà không có hash index nào. Ngược lại, query có thể dùng hash index cho equality và không có hash join.

Hãy đọc đúng tên node trong plan và kiểm tra index name/condition.

## 17. Kích thước, chi phí ghi và tác động vận hành

Mỗi index đều có chi phí:

- Dùng thêm dung lượng lưu trữ.
- Tăng công việc khi INSERT/DELETE và khi cập nhật cột được index.
- Tạo thêm WAL và I/O tương ứng với hoạt động index.
- Cần được vacuum/bảo trì theo vòng đời bảng và phiên bản PostgreSQL.
- Có thể làm planner có thêm lựa chọn nhưng cũng tăng chi phí bảo trì schema.

Hash index không miễn phí chỉ vì nó lưu mã băm ngắn. Hash index còn phải quản lý bucket, overflow page, split và truy cập heap để recheck.

### 17.1. Đo kích thước index

```sql
SELECT
    'hash' AS index_type,
    pg_size_pretty(
        pg_relation_size('idx_hash_lab_hash_lookup')
    ) AS index_size
UNION ALL
SELECT
    'btree',
    pg_size_pretty(
        pg_relation_size('idx_hash_lab_btree_lookup')
    );
```

Kết quả phụ thuộc dữ liệu, phiên bản, page size và trạng thái index. Đừng kết luận hash luôn nhỏ hơn hoặc B-tree luôn lớn hơn chỉ từ tên access method.

### 17.2. Xem số lần index được sử dụng

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE indexrelname IN (
    'idx_hash_lab_hash_lookup',
    'idx_hash_lab_btree_lookup'
)
ORDER BY indexrelname;
```

- `idx_scan`: số lần index scan được ghi nhận.
- `idx_tup_read`: số mục index đã đọc.
- `idx_tup_fetch`: số hàng heap được lấy thông qua index scan.

Các bộ đếm phụ thuộc thời điểm thống kê được reset và cách truy vấn chạy. Một index ít được dùng không tự động là index thừa; cần xem cả thời gian quan sát, truy vấn hiếm nhưng quan trọng và workload ghi.

### 17.3. Cập nhật cột khóa

Nếu `lookup_key` thay đổi, PostgreSQL phải duy trì index tương ứng. Nếu bảng ghi nhiều, chi phí bảo trì index có thể lớn hơn lợi ích đọc. Cần đo cả throughput ghi, WAL, latency và dung lượng chứ không chỉ thời gian SELECT.

## 18. Triển khai và bảo trì hash index

### 18.1. Tạo index trên bảng đang hoạt động

Với bảng lớn, tạo index có thể ảnh hưởng tải đọc/ghi và tiêu thụ I/O. PostgreSQL hỗ trợ `CREATE INDEX CONCURRENTLY` để giảm việc chặn thao tác ghi trong nhiều giai đoạn xây dựng index:

```sql
CREATE INDEX CONCURRENTLY idx_app_users_external_code_hash
ON app_users USING HASH (external_code);
```

Lệnh `CREATE INDEX CONCURRENTLY` không được chạy bên trong transaction block thông thường. Nó có hành vi và thời gian triển khai khác `CREATE INDEX`; cần theo dõi trạng thái, lỗi và index invalid nếu thao tác thất bại. Không chạy đồng thời nhiều đợt build index lớn mà không đánh giá tải.

### 18.2. Hash index và WAL

Trong PostgreSQL, hash index đã được ghi WAL và an toàn hơn khi phục hồi sau crash kể từ PostgreSQL 10. Nếu vận hành hệ thống phiên bản cũ hơn, phải kiểm tra tài liệu đúng phiên bản trước khi dùng; không áp dụng giả định của bản mới cho mọi server.

### 18.3. Reindex và bảo trì

PostgreSQL cung cấp `REINDEX INDEX` để xây dựng lại một index khi có lý do vận hành rõ ràng:

```sql
REINDEX INDEX idx_hash_lab_hash_lookup;
```

Không chạy reindex định kỳ theo cảm tính. Trước hết kiểm tra dung lượng, thống kê, lỗi index, kế hoạch truy vấn và khuyến nghị theo phiên bản. Các chiến lược `REINDEX CONCURRENTLY` có điều kiện vận hành riêng; đọc tài liệu của phiên bản đang dùng.

### 18.4. Dọn dữ liệu lab

Sau khi hoàn thành thực nghiệm:

```sql
DROP TABLE IF EXISTS hash_lab_hash;
DROP TABLE IF EXISTS hash_lab_btree;
```

Chỉ chạy trong database thực hành. Không dùng tên bảng lab trùng với dữ liệu ứng dụng thật.

## 19. Hash function, kiểu dữ liệu và tính nhất quán của equality

Một hash index chỉ đáng tin nếu hàm băm tương thích với quy tắc so sánh của kiểu dữ liệu. Quy tắc quan trọng:

\[
a = b \Rightarrow hash(a) = hash(b)
\]

Chiều ngược lại **không bắt buộc**: hai giá trị có cùng hash vẫn có thể khác nhau. Đó chính là lý do cần recheck.

Với kiểu dữ liệu do ứng dụng tự định nghĩa hoặc extension cung cấp:

- Xác định equality operator mà truy vấn dùng.
- Kiểm tra operator class và hash support function.
- Đảm bảo hai giá trị được xem là bằng nhau luôn tạo hash tương thích.
- Kiểm thử dữ liệu biên và các quy tắc chuẩn hóa/collation liên quan.
- Không tự lưu mã hash như khóa nghiệp vụ bền vững nếu chưa có hợp đồng phiên bản và xử lý collision.

### 19.1. Không dùng hàm hash nội bộ làm mã định danh bên ngoài

Các hàm băm PostgreSQL như hàm dùng nội bộ cho kiểu dữ liệu không nên được coi là API sinh ID ổn định cho hệ thống ngoài. Giá trị hash có thể va chạm và không phải cam kết định danh duy nhất hoặc định dạng bền vững qua mọi phiên bản.

Nếu cần ID công khai, dùng UUID hoặc cơ chế định danh phù hợp. Nếu cần checksum/fingerprint, chọn thuật toán và hợp đồng riêng, đồng thời vẫn hiểu xác suất va chạm.

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách làm phù hợp |
|---|---|---|
| Cho rằng hash index dùng được cho mọi điều kiện WHERE | PostgreSQL hash index chỉ hỗ trợ equality | Chọn index theo toán tử |
| Dùng hash index cho BETWEEN hoặc ORDER BY | Không lưu thứ tự khóa | Dùng B-tree |
| Tạo hash index để bảo đảm UNIQUE | Hash collision và access method không hỗ trợ unique | PRIMARY KEY/UNIQUE B-tree |
| Nghĩ hash index luôn nhanh hơn B-tree | Hiệu năng phụ thuộc workload, heap recheck và planner | Đo trên dữ liệu đại diện |
| Nghĩ mã hash xác định duy nhất giá trị | Nhiều giá trị có thể va chạm | Recheck giá trị thật |
| Dùng hash index trên nhiều cột | PostgreSQL hash index là một cột | B-tree composite khi cần |
| Mong index-only scan từ hash index | Hash index không trả lại khóa gốc như index-only access cần | B-tree hoặc truy vấn/thiết kế khác |
| Thấy Seq Scan rồi kết luận index hỏng | Planner có thể thấy Seq Scan rẻ hơn | ANALYZE, đọc cost/rows/buffers |
| Dùng `hashtext()` để tạo business ID | Collision và không có cam kết ID bền vững | UUID/khóa nghiệp vụ và UNIQUE |
| Tạo index nhưng không đo workload ghi | Index tăng chi phí INSERT/UPDATE/DELETE | Đo đọc lẫn ghi |
| Nhầm Hash Join với Hash Index Scan | Hai cơ chế khác nhau | Đọc đúng node trong EXPLAIN |
| Nhầm Hash Partitioning với Hash Index | Một cái chia partition, một cái là access method | Thiết kế partition và index riêng |

## 21. Bài tập tự luyện có đáp án

### Bài 1 — Hash function và hash index

Hash function và hash index khác nhau thế nào?

**Đáp án:** Hash function biến đổi giá trị thành mã băm. Hash index là cấu trúc database sử dụng mã băm để định vị các hàng ứng viên và phục vụ truy vấn.

### Bài 2 — Va chạm băm

Hai chuỗi khác nhau có cùng mã băm có nghĩa chúng là cùng một khóa không?

**Đáp án:** Không. Hash collision chỉ cho biết mã băm giống nhau. DBMS phải kiểm tra giá trị thật trước khi trả kết quả equality.

### Bài 3 — Toán tử được hỗ trợ

Trong PostgreSQL, hash index phù hợp trực tiếp với phép so sánh nào?

**Đáp án:** Phép equality `=` trên cột được index, với operator class phù hợp.

### Bài 4 — Truy vấn khoảng

Một ứng dụng cần `created_at BETWEEN start AND end`. Có nên tạo hash index trên created_at không?

**Đáp án:** Không. Hash index không hỗ trợ range. B-tree thường phù hợp hơn cho truy vấn khoảng.

### Bài 5 — Sắp xếp

Một API cần `ORDER BY customer_code ASC`. Hash index có thể cung cấp thứ tự không?

**Đáp án:** Không. Hash index không lưu thứ tự khóa; B-tree có thể hỗ trợ sắp xếp theo khóa phù hợp.

### Bài 6 — Tính duy nhất

Có thể tạo UNIQUE hash index để đảm bảo external_code không trùng không?

**Đáp án:** Không. PostgreSQL không hỗ trợ unique hash index. Dùng UNIQUE constraint/unique B-tree index.

### Bài 7 — Một hay nhiều cột

Truy vấn thường lọc `tenant_id = ? AND external_code = ?`. Hash index một cột trên external_code có phải composite index không?

**Đáp án:** Không. PostgreSQL hash index chỉ có một cột. Có thể khảo sát B-tree composite `(tenant_id, external_code)` theo workload.

### Bài 8 — Vì sao phải recheck?

Hash index lưu mã băm 32-bit. Vì sao database cần đọc hàng thật?

**Đáp án:** Mã băm có thể trùng giữa các giá trị khác nhau. Recheck xác nhận giá trị thật thỏa equality.

### Bài 9 — Planner chọn Seq Scan

Bảng chỉ có 30 hàng và query trả 20 hàng. Planner chọn Seq Scan dù có hash index. Đây có phải lỗi?

**Đáp án:** Không. Quét bảng nhỏ có thể rẻ hơn đi qua index và đọc heap. Planner chọn theo chi phí ước lượng.

### Bài 10 — B-tree và hash equality

Cả B-tree và hash đều có thể phục vụ equality. Vì sao vẫn thường bắt đầu bằng B-tree?

**Đáp án:** B-tree linh hoạt hơn: equality, range, sort, unique và nhiều cột. Chỉ chọn hash nếu workload equality-only và benchmark cho thấy lợi ích.

### Bài 11 — Hash Join

EXPLAIN hiển thị `Hash Join`. Điều đó có nghĩa truy vấn dùng hash index không?

**Đáp án:** Không. Hash Join là thuật toán join dùng cấu trúc băm tạm thời; Hash Index Scan mới là truy cập qua hash index.

### Bài 12 — Hash partitioning

Một bảng được PARTITION BY HASH. Điều đó có nghĩa mỗi partition tự có hash index không?

**Đáp án:** Không. Hash partitioning phân phối hàng theo khóa phân vùng. Index là cấu trúc riêng cần tạo theo thiết kế.

### Bài 13 — Độ chọn lọc

Một trạng thái chỉ có hai giá trị active/inactive và 90% hàng là active. Hash index trên status có chắc tăng tốc truy vấn active không?

**Đáp án:** Không. Điều kiện trả phần lớn bảng có độ chọn lọc thấp; Seq Scan có thể rẻ hơn.

### Bài 14 — Chi phí ghi

Một bảng insert liên tục và rất ít truy vấn equality theo khóa. Có nên thêm hash index chỉ vì có thể tìm bằng dấu bằng không?

**Đáp án:** Chưa. Index tăng dung lượng và chi phí duy trì khi ghi. Chỉ thêm khi workload đọc chứng minh lợi ích đủ lớn.

### Bài 15 — Custom type

Với kiểu dữ liệu riêng, điều kiện quan trọng giữa equality operator và hash support function là gì?

**Đáp án:** Nếu hai giá trị được xem là bằng nhau thì chúng phải tạo cùng mã băm. Chiều ngược lại không bắt buộc do collision.

### Bài 16 — Thống kê

Sau khi nạp một lượng dữ liệu lớn, planner không dùng index và ước lượng hàng sai. Bước kiểm tra cơ bản nào nên làm?

**Đáp án:** Chạy `ANALYZE` phù hợp và kiểm tra lại plan, row estimates, buffers; đồng thời kiểm tra kiểu/operator của điều kiện.

### Bài 17 — Mã hash làm ID

Vì sao không dùng giá trị `hashtext(customer_code)` làm ID duy nhất cho API?

**Đáp án:** Hash có thể va chạm và hàm hash nội bộ không phải hợp đồng ID ổn định. Dùng UUID/khóa định danh thích hợp và ràng buộc UNIQUE.

### Bài 18 — Quyết định cuối

Một bảng cần equality, range, ORDER BY và UNIQUE trên cùng một cột. Chọn hash hay B-tree?

**Đáp án:** B-tree. Nó hỗ trợ tất cả các nhu cầu nêu trên trong khi hash index chỉ hỗ trợ equality và không enforce unique.

## 22. Checklist chọn và vận hành hash index

1. Truy vấn thực tế có chủ yếu dùng phép `=` trên một cột không?
2. Kiểu dữ liệu có hash operator class phù hợp không?
3. Có cần range, sort, prefix search hoặc unique constraint không?
4. Có cần composite index nhiều cột không?
5. Độ chọn lọc của equality có đủ tốt không?
6. Hash collision và heap recheck có ảnh hưởng đến số lần đọc không?
7. Planner thực sự chọn hash index trong workload đại diện không?
8. `EXPLAIN (ANALYZE, BUFFERS)` cho thấy rows/buffers/time thế nào?
9. Kết quả có ổn định khi cache nóng/lạnh và dữ liệu tăng không?
10. Hash index có giảm chi phí đủ để bù write overhead và dung lượng không?
11. Có so sánh công bằng với B-tree trên dữ liệu giống nhau không?
12. Có đo query latency cùng throughput INSERT/UPDATE/DELETE không?
13. Có cập nhật thống kê sau thay đổi dữ liệu lớn không?
14. Có theo dõi `pg_stat_user_indexes` và dung lượng index không?
15. Có kế hoạch tạo index online, xử lý lỗi build và bảo trì phù hợp phiên bản không?
16. Có tránh dùng mã hash làm business ID hoặc thay UNIQUE constraint không?

## 23. Ghi nhớ cốt lõi

**Hash index PostgreSQL là chỉ mục chuyên cho equality, không phải chỉ mục đa năng.** Nó dùng mã băm 32-bit để tìm các hàng ứng viên; vì mã băm có thể va chạm, DBMS phải kiểm tra lại giá trị thật. Hash index không hỗ trợ range, sắp xếp, unique enforcement, nhiều cột hoặc index-only scan.

B-tree thường là điểm bắt đầu hợp lý vì phục vụ equality, range, order, unique và composite key. Hash index chỉ nên được cân nhắc khi workload chủ yếu là phép bằng trên một cột, không cần các khả năng đó và benchmark thực tế cho thấy lợi ích.

Khi ra quyết định, hãy đi từ **toán tử truy vấn → kiểu dữ liệu/operator class → độ chọn lọc → EXPLAIN/BUFFERS → chi phí ghi và vận hành**. Phân biệt hash index với hash join, hash aggregate và hash partitioning để tránh chọn sai công cụ. Một index tốt là index phục vụ workload thật, giữ đúng ngữ nghĩa và có chi phí tổng thể hợp lý.
