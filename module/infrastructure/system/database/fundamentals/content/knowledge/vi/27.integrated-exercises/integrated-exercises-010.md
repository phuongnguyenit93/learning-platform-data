# Quan sát kế hoạch thực thi và đề xuất chỉ mục có căn cứ

## 1. Mục tiêu bài thực hành

Một hệ thống bán hàng phục vụ nhiều cửa hàng (tenant) đang chậm ở màn hình xem các đơn đã thanh toán gần đây. Nhóm phát triển đề xuất tạo thêm chỉ mục ghép trên bảng đơn hàng. Trước khi thay đổi schema, người phụ trách database cần chứng minh truy vấn nào đang chậm, kế hoạch thực thi đang làm gì, index mới sẽ giúp ở bước nào và chi phí ghi/lưu trữ có chấp nhận được không.

Bài thực hành này đưa người học đi qua một quy trình hoàn chỉnh:

1. Tạo database thử nghiệm với dữ liệu tổng hợp có quy mô và phân bố xác định.
2. Chạy truy vấn đại diện cho workload.
3. Đọc kế hoạch bằng `EXPLAIN` và `EXPLAIN (ANALYZE, BUFFERS)`.
4. Nêu giả thuyết về nút thắt dựa trên actual rows, filter, sort và buffer.
5. Đề xuất index theo điều kiện lọc, thứ tự kết quả và các tiền tố truy vấn.
6. Đo lại sau khi tạo index và so sánh bằng chứng.
7. Kiểm tra các truy vấn khác, dung lượng và chi phí duy trì.
8. Viết quyết định có căn cứ: tạo, giữ, sửa hoặc không tạo index.

Bài này thuộc chương **Thực hành tổng hợp** của **DATABASE_FUNDAMENTALS**. Chương trình xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu. Bài thực hành kết nối các nội dung đó: mô hình dữ liệu quyết định quan hệ và khóa; SQL thể hiện workload; index ảnh hưởng truy cập; thống kê và optimizer quyết định kế hoạch; giao dịch và ghi dữ liệu chịu chi phí duy trì index; dữ liệu tổng hợp giúp kiểm tra có thể tái lập.

Sau khi hoàn thành, người học có thể:

- Phân biệt estimated plan với actual execution plan.
- Giải thích các node Seq Scan, Index Scan, Index Only Scan, Bitmap Scan, Sort, Limit và Join.
- Đọc estimated rows, actual rows, loops, Rows Removed by Filter và BUFFERS.
- Xác định điều kiện equality, range, tiền tố trái và thứ tự ORDER BY.
- Đề xuất index ghép hoặc partial index dựa trên truy vấn cụ thể.
- Nhận biết khi một index không phục vụ được truy vấn thiếu cột dẫn đầu.
- Đánh giá index qua tốc độ đọc, dung lượng và chi phí ghi.
- Trình bày quyết định kỹ thuật có số liệu, giả định và giới hạn.

Các câu lệnh sử dụng **PostgreSQL**. Kết quả thời gian và node cụ thể phụ thuộc phiên bản PostgreSQL, phần cứng, cấu hình, cache, thống kê và dữ liệu; các kế hoạch trong bài là kết quả cần quan sát, không phải output cố định phải giống từng dòng.

---

## 2. Tình huống và workload cần giải quyết

Một nền tảng bán hàng đa tenant có các bảng khách hàng, sản phẩm, đơn hàng và chi tiết đơn hàng. Hệ thống có ba nhu cầu truy vấn:

| Mã | Nhu cầu | Điều kiện và thứ tự |
| --- | --- | --- |
| Q1 | Màn hình đơn đã thanh toán mới nhất của một tenant | tenant equality, status equality, thời gian từ một mốc, ORDER BY thời gian giảm dần, LIMIT |
| Q2 | Lịch sử đơn mới nhất của một khách trong tenant | tenant equality, customer equality, ORDER BY thời gian giảm dần, LIMIT |
| Q3 | Báo cáo toàn hệ thống về đơn theo trạng thái và thời gian | status equality, range thời gian, không có tenant_id |

Q1 là truy vấn đang bị phản ánh chậm. Q2 và Q3 là workload liên quan cần kiểm tra để tránh tạo index chỉ tối ưu một màn hình nhưng làm tăng dung lượng mà không giúp các truy vấn còn lại.

### 2.1. Giả thuyết ban đầu

Trước khi xem plan, ghi lại giả thuyết có thể kiểm chứng:

- Bảng orders có nhiều hàng.
- Truy vấn Q1 lọc theo tenant, trạng thái và thời gian.
- Nếu đang quét tuần tự rồi sort nhiều hàng, index có tiền tố phù hợp và thứ tự thời gian có thể giảm số hàng phải đọc và bỏ bước sort.
- Nếu truy vấn Q3 không có tenant_id, index bắt đầu bằng tenant_id có thể không phải lựa chọn phù hợp.
- Mỗi index bổ sung sẽ làm tăng chi phí INSERT/UPDATE/DELETE và dung lượng.

Đây chỉ là giả thuyết. Không tạo index ngay ở bước này. Trước tiên cần quan sát kế hoạch và số liệu baseline.

---

## 3. Chuẩn bị môi trường PostgreSQL thử nghiệm

### 3.1. Điều kiện và phạm vi

Cần có PostgreSQL và quyền tạo schema, bảng, dữ liệu, index trong database thử nghiệm. Bài dùng các tính năng phổ biến của PostgreSQL; phần `INCLUDE` yêu cầu PostgreSQL 11 trở lên.

Chỉ chạy phần tạo/xóa schema trong database thử nghiệm được chỉ định. Lệnh `DROP SCHEMA ... CASCADE` ở dưới xóa toàn bộ đối tượng bên trong schema đó.

### 3.2. Tạo schema và bảng

Mở `psql` tới database thử nghiệm rồi tạo schema:

~~~sql
DROP SCHEMA IF EXISTS lab_index CASCADE;
CREATE SCHEMA lab_index;
~~~

Tạo bảng khách hàng:

~~~sql
CREATE TABLE lab_index.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_customer_no BIGINT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    UNIQUE (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);
~~~

Tạo bảng sản phẩm:

~~~sql
CREATE TABLE lab_index.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_product_no INTEGER NOT NULL UNIQUE,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);
~~~

Tạo bảng đơn hàng:

~~~sql
CREATE TABLE lab_index.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_order_no BIGINT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES lab_index.customers(tenant_id, customer_id)
);
~~~

Tạo bảng chi tiết đơn hàng:

~~~sql
CREATE TABLE lab_index.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES lab_index.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES lab_index.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);
~~~

Mô hình có các ràng buộc:

- Primary key định danh hàng.
- Unique key ổn định cho dữ liệu fixture.
- Composite foreign key bảo đảm đơn tham chiếu khách hàng trong đúng tenant.
- Foreign key trên order_items bảo đảm đơn và sản phẩm tồn tại.
- Check constraint giới hạn trạng thái, số lượng và giá trị tiền.

Primary key và unique constraint tạo index tương ứng. Ở baseline, chưa tạo index phụ trên các cột lọc của orders; nhờ vậy có thể quan sát tác động của các index ứng viên sau này.

### 3.3. Nạp 20.000 khách hàng

Mỗi tenant có 200 khách. Dữ liệu dùng email giả thuộc miền `example.test`:

~~~sql
INSERT INTO lab_index.customers
    (fixture_customer_no, tenant_id, email, full_name)
SELECT
    n,
    ((n - 1) / 200) + 1,
    format('customer-%s@example.test', n),
    format('Customer %s', n)
FROM generate_series(1, 20000) AS gs(n);
~~~

### 3.4. Nạp 500 sản phẩm

~~~sql
INSERT INTO lab_index.products
    (fixture_product_no, sku, product_name, current_price)
SELECT
    n,
    format('SKU-%s', n),
    format('Product %s', n),
    (10000 + (n * 137))::NUMERIC(12, 2)
FROM generate_series(1, 500) AS gs(n);
~~~

### 3.5. Nạp 500.000 đơn hàng

Dữ liệu được tạo xác định để có thể tái lập:

- Khoảng 60% đơn thuộc tenant 1; phần còn lại phân bố trên các tenant khác.
- Trạng thái PAID chiếm khoảng 70%, PENDING khoảng 20%, CANCELLED khoảng 10%.
- Thời gian tạo trải trên 365 ngày tính từ mốc cố định.
- Mỗi đơn có một khách hàng thuộc cùng tenant.

~~~sql
INSERT INTO lab_index.orders
    (fixture_order_no, tenant_id, customer_id, status, created_at, total_amount)
SELECT
    n,
    x.tenant_id,
    c.customer_id,
    CASE
        WHEN ((((n - 1) / 10) * 7) % 10) < 7 THEN 'PAID'
        WHEN ((((n - 1) / 10) * 7) % 10) < 9 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    TIMESTAMPTZ '2026-12-15 00:00:00+00'
        - (n % 365) * INTERVAL '1 day'
        - (n % 86400) * INTERVAL '1 second',
    (10000 + (n % 500000))::NUMERIC(14, 2)
FROM generate_series(1, 500000) AS gs(n)
CROSS JOIN LATERAL (
    SELECT CASE
        WHEN (n % 10) < 6 THEN 1
        ELSE ((n % 99) + 2)
    END AS tenant_id
) AS x
JOIN lab_index.customers AS c
  ON c.fixture_customer_no =
      ((x.tenant_id - 1) * 200) + ((n - 1) % 200) + 1;
~~~

Dùng mốc thời gian cố định để kết quả có thể lặp lại giữa các lần chạy. Nếu thay mốc bằng NOW(), tập hàng thuộc cửa sổ 30 ngày sẽ thay đổi theo thời điểm thực hiện.

### 3.6. Nạp hai dòng chi tiết cho mỗi đơn

~~~sql
INSERT INTO lab_index.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    1 + ((o.fixture_order_no + g.line_no) % 5)::INTEGER,
    p.current_price
FROM lab_index.orders AS o
CROSS JOIN generate_series(1, 2) AS g(line_no)
JOIN lab_index.products AS p
  ON p.fixture_product_no =
      ((o.fixture_order_no + g.line_no - 1) % 500) + 1;
~~~

Bộ dữ liệu hiện có khoảng 20.000 khách, 500 sản phẩm, 500.000 đơn và 1.000.000 dòng chi tiết. Quy mô này đủ để quan sát các lựa chọn scan khác nhau trên nhiều máy thử nghiệm, nhưng không đại diện cho mọi production workload.

### 3.7. Kiểm tra số lượng và cập nhật thống kê

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM lab_index.customers
UNION ALL
SELECT 'products', COUNT(*) FROM lab_index.products
UNION ALL
SELECT 'orders', COUNT(*) FROM lab_index.orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM lab_index.order_items
ORDER BY table_name;
~~~

Kiểm tra phân bố tenant và trạng thái để xác nhận dữ liệu có đủ các nhóm cần đo:

~~~sql
SELECT tenant_id, status, COUNT(*) AS order_count
FROM lab_index.orders
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

Cập nhật thống kê cho optimizer:

~~~sql
ANALYZE lab_index.customers;
ANALYZE lab_index.products;
ANALYZE lab_index.orders;
ANALYZE lab_index.order_items;
~~~

Có thể chạy `VACUUM (ANALYZE)` trên bảng sau khi nạp xong để cập nhật visibility map và thống kê. `VACUUM` phải được chạy ngoài transaction block thông thường:

~~~sql
VACUUM (ANALYZE) lab_index.orders;
~~~

---

## 4. Xác định truy vấn cần đo

### 4.1. Q1 — đơn đã thanh toán mới nhất của tenant

Đây là truy vấn trọng tâm:

~~~sql
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Đọc cấu trúc truy vấn:

- Equality: `tenant_id = 1` và `status = 'PAID'`.
- Range: `created_at >= ...`.
- Thứ tự: `created_at DESC, order_id DESC`.
- Giới hạn: chỉ lấy 50 hàng.

Index ứng viên ban đầu có thể là:

~~~sql
(tenant_id, status, created_at DESC, order_id DESC)
~~~

Hai cột equality tạo tiền tố; cột thời gian giới hạn khoảng và cung cấp thứ tự; order_id là khóa phá hòa để thứ tự ổn định khi nhiều đơn có cùng timestamp.

### 4.2. Q2 — lịch sử đơn của một khách

~~~sql
SELECT
    order_id,
    status,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND customer_id = (
      SELECT customer_id
      FROM lab_index.customers
      WHERE fixture_customer_no = 101
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

Truy vấn có tiền tố equality là tenant và customer, sau đó sắp xếp theo thời gian. Index ứng viên có thể là:

~~~sql
(tenant_id, customer_id, created_at DESC, order_id DESC)
~~~

Index của Q1 không nhất thiết phục vụ Q2 tốt, vì cột thứ hai của Q1 là status còn Q2 cần customer_id.

### 4.3. Q3 — báo cáo trạng thái toàn hệ thống

~~~sql
SELECT
    order_id,
    tenant_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

Q3 không có điều kiện tenant_id. Vì vậy, index bắt đầu bằng tenant_id của Q1 không có tiền tố dẫn đầu phù hợp cho truy vấn này.

Có thể thử một index bắt đầu bằng status hoặc một partial index, nhưng phải đo số hàng được chọn và chi phí lưu trữ. PAID chiếm tỷ lệ lớn trong bộ dữ liệu, nên index riêng cho PAID có thể không tiết kiệm nhiều dung lượng. Không tạo index chỉ vì thấy một cột trong WHERE.

### 4.4. Ghi lại workload trước khi tối ưu

| Truy vấn | Tần suất dự kiến | Độ trễ mục tiêu | Mức quan trọng |
| --- | --- | --- | --- |
| Q1 | Mỗi lần mở danh sách đơn | Ví dụ dưới 100 ms | Cao |
| Q2 | Mỗi lần mở lịch sử khách | Ví dụ dưới 100 ms | Cao |
| Q3 | Báo cáo định kỳ | Theo SLA báo cáo | Trung bình |

Các con số là giả định cho bài tập. Trong hệ thống thật, lấy tần suất và độ trễ từ log/monitoring thay vì tự ước lượng.

## 5. Đọc estimated plan bằng EXPLAIN

### 5.1. Chạy EXPLAIN

~~~sql
EXPLAIN
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

`EXPLAIN` hiển thị kế hoạch optimizer ước lượng sẽ dùng. Nó không thực thi SELECT để đo thời gian thực tế.

### 5.2. Các node có thể xuất hiện

| Node | Ý nghĩa |
| --- | --- |
| Seq Scan | Đọc tuần tự các page của bảng và kiểm tra điều kiện |
| Index Scan | Dò index rồi đọc các tuple tương ứng trong heap |
| Index Only Scan | Có thể lấy cột từ index; visibility map quyết định có cần heap fetch hay không |
| Bitmap Index Scan | Thu thập vị trí tuple từ index vào bitmap |
| Bitmap Heap Scan | Đọc heap theo bitmap, có thể giảm đọc ngẫu nhiên khi nhiều hàng phù hợp |
| Sort | Sắp xếp kết quả theo ORDER BY |
| Incremental Sort | Sắp xếp bổ sung khi đầu vào đã có thứ tự một phần |
| Limit | Dừng sau khi đủ số hàng cần trả |
| Nested Loop | Với mỗi hàng phía ngoài, tìm hàng tương ứng phía trong |
| Hash Join | Tạo hash table từ một đầu vào rồi dò đầu vào còn lại |
| Merge Join | Kết hợp hai đầu vào đã có thứ tự theo khóa join |

Một plan có nhiều node không đồng nghĩa chậm. Cần đọc node nào xử lý nhiều hàng, tốn buffer hoặc chiếm phần lớn thời gian.

### 5.3. Đọc cost và estimated rows

Ví dụ dạng output:

~~~text
Limit  (cost=... rows=50 width=...)
  ->  Sort  (cost=... rows=... width=...)
        Sort Key: created_at DESC, order_id DESC
        ->  Seq Scan on orders
              (cost=... rows=... width=...)
              Filter: (...)
~~~

Các trường:

- `cost=startup..total`: chi phí tương đối optimizer dùng để so sánh phương án, không phải mili giây.
- `rows`: số hàng ước lượng node sẽ phát ra.
- `width`: độ rộng hàng trung bình ước lượng theo byte.
- `Filter`: điều kiện lọc sau khi node đọc candidate tuple.

Không chuyển trực tiếp cost thành thời gian. Cost chỉ có ý nghĩa trong mô hình ước lượng của PostgreSQL và cấu hình hiện tại.

---

## 6. Đo actual execution bằng EXPLAIN ANALYZE

### 6.1. Chạy với BUFFERS

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

`ANALYZE` thực thi truy vấn và ghi nhận thời gian, số hàng thực tế. `BUFFERS` cung cấp thông tin về page được lấy từ shared buffers hoặc phải đọc. `VERBOSE` bổ sung thông tin chi tiết về node và cột.

Với SELECT trong môi trường thử nghiệm, đây là cách quan sát trực tiếp. Không chạy `EXPLAIN ANALYZE` một câu lệnh ghi trên production chỉ để xem plan: nó thực thi câu lệnh thật. Nếu đo DML trong môi trường test, phải hiểu tác động của trigger, sequence, external side effect và transaction trước khi dùng rollback.

### 6.2. Các số liệu quan trọng

| Thành phần | Cách đọc | Câu hỏi |
| --- | --- | --- |
| Planning Time | Thời gian lập kế hoạch | Optimizer mất bao lâu để chọn plan? |
| Execution Time | Thời gian thực thi | Truy vấn thực tế mất bao lâu trong lần đo? |
| actual rows | Số hàng node thực sự phát ra | Có gần estimated rows không? |
| loops | Số lần node được chạy | Node phía trong join có bị lặp nhiều lần không? |
| Rows Removed by Filter | Số hàng bị loại bởi filter | Có đọc nhiều candidate rồi bỏ đi không? |
| Buffers: shared hit | Page đã có trong shared buffers | Có nhiều lần truy cập cache không? |
| Buffers: shared read | Page phải đọc vào shared buffers | Có áp lực đọc storage không? |
| Sort Method | Cách sort và có spill ra disk không | Sort có tốn bộ nhớ hoặc I/O tạm không? |
| Heap Fetches | Số lần Index Only Scan vẫn phải đọc heap | Visibility map có đủ page all-visible không? |

Thời gian một lần chạy chịu ảnh hưởng của cache nóng/lạnh, tải máy, concurrent sessions và I/O. Chạy nhiều lần trong điều kiện tương đương, ghi lại median hoặc percentile phù hợp; không chọn một lần nhanh nhất làm kết luận.

`shared read` có nghĩa PostgreSQL phải nạp block vào shared buffers; block đó có thể vẫn được phục vụ từ OS page cache, nên không tự động đồng nghĩa với một lần đọc vật lý từ thiết bị lưu trữ. `Execution Time` cũng không bao gồm thời gian truyền toàn bộ kết quả qua mạng tới client.

### 6.3. Estimated rows khác actual rows

Nếu estimated rows rất khác actual rows, optimizer có thể chọn sai phương án. Ví dụ, nó nghĩ chỉ có vài hàng nhưng thực tế hàng chục nghìn; hoặc nghĩ phần lớn bảng sẽ khớp trong khi chỉ có vài hàng.

Kiểm tra thống kê:

~~~sql
ANALYZE lab_index.orders;
~~~

Nếu phân bố lệch hoặc nhiều cột có tương quan, có thể cần tăng statistics target hoặc extended statistics sau khi xác định vấn đề. Không vội tạo index khi gốc rễ là thống kê không phản ánh dữ liệu.

### 6.4. Phân biệt Index Cond và Filter

Ví dụ:

~~~text
Index Scan using idx_orders_tenant_status on orders
  Index Cond: (tenant_id = 1)
  Filter: (status = 'PAID')
  Rows Removed by Filter: ...
~~~

- `Index Cond` là điều kiện được dùng trong bước truy cập index.
- `Filter` là điều kiện được kiểm tra trên các hàng candidate.
- Số hàng bị loại bởi filter giúp đánh giá có phải index đang đưa về quá nhiều hàng không.

Với index nhiều cột, điều kiện trên cột phía sau có thể được kiểm tra từ index entry mà không phải heap; không nên suy luận chỉ từ tên node hoặc một dòng output. Đọc toàn bộ plan và đối chiếu buffers, rows, heap fetches.

---

## 7. Baseline: lưu bằng chứng trước khi tạo index

Chạy Q1, Q2 và Q3 với `EXPLAIN (ANALYZE, BUFFERS, VERBOSE)`. Ghi lại:

| Chỉ số | Q1 | Q2 | Q3 |
| --- | --- | --- | --- |
| Node truy cập bảng orders | Ghi từ plan | Ghi từ plan | Ghi từ plan |
| Estimated rows | Ghi số | Ghi số | Ghi số |
| Actual rows | Ghi số | Ghi số | Ghi số |
| Rows Removed by Filter | Ghi số | Ghi số | Ghi số |
| Sort node/method | Có/không và loại | Có/không và loại | Có/không và loại |
| Shared hit/read | Ghi số | Ghi số | Ghi số |
| Execution Time | Ghi ms | Ghi ms | Ghi ms |

### 7.1. Câu hỏi phân tích baseline

1. Q1 có Seq Scan trên orders không?
2. Có bao nhiêu hàng được kiểm tra và bao nhiêu hàng được trả ra?
3. Sort có xử lý nhiều hàng hơn 50 không?
4. Q2 có phải quét nhiều đơn trước khi tìm được customer không?
5. Q3 có thể dùng index nào hiện có? Có tiền tố nào phù hợp?
6. Estimated rows có gần actual rows không?
7. Nút thắt chính là đọc bảng, filter, sort hay join?

Không cần phải có Seq Scan trong mọi môi trường. Nếu optimizer đã chọn plan khác do thống kê/cấu hình, hãy giải thích plan quan sát được thay vì ép kết quả phải giống ví dụ.

---

## 8. Đề xuất index cho Q1

### 8.1. Suy luận từ điều kiện truy vấn

Q1 có hai điều kiện equality ở đầu, một range theo created_at và thứ tự giảm dần theo created_at/order_id. Index ứng viên:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

Thứ tự cột thể hiện mục tiêu:

1. tenant_id: thu hẹp theo tenant.
2. status: thu hẹp nhóm trạng thái trong tenant.
3. created_at: giới hạn thời gian và cung cấp thứ tự mới nhất.
4. order_id: phá hòa để thứ tự kết quả ổn định khi nhiều đơn có cùng timestamp.

Đây là index ứng viên theo Q1, không phải quy tắc dùng cho mọi truy vấn trên orders.

### 8.2. INCLUDE các cột chỉ cần trả về

Q1 còn trả về customer_id và total_amount. Có thể cân nhắc:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);
~~~

Không tạo cả index ở 8.1 và 8.2 cùng lúc trong cùng bài đo. Chọn một định nghĩa để thử; nếu đã tạo index đầu, hãy xóa index đó trong môi trường lab trước khi thử biến thể INCLUDE, hoặc dùng schema lab mới.

Các cột INCLUDE được lưu kèm trong leaf entry nhưng không tham gia thứ tự khóa và không giúp định vị range như key columns. INCLUDE có thể giúp Index Only Scan nếu tất cả cột cần thiết đã có trong index và visibility map cho phép bỏ heap fetch.

Không đưa cột lớn vào INCLUDE chỉ để bao phủ mọi SELECT. Index lớn làm tốn storage, cache và chi phí ghi.

### 8.3. Tạo index và cập nhật thống kê

Trong môi trường lab:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);

ANALYZE lab_index.orders;
~~~

Trong production, với bảng lớn cần giảm tác động khóa ghi, PostgreSQL có `CREATE INDEX CONCURRENTLY`. Lệnh này không được chạy bên trong transaction block thông thường và có đặc điểm vận hành riêng. Ví dụ triển khai:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);
~~~

Đây là lệnh triển khai minh họa, không chạy cả hai lệnh CREATE INDEX cho cùng một index name. Nếu tạo concurrent thất bại, cần kiểm tra index invalid và xử lý trước lần thử tiếp theo.

### 8.4. Đo lại Q1

Chạy lại đúng truy vấn Q1 và cùng cách đo:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Quan sát:

- Plan có dùng index vừa tạo không?
- Có Index Scan hoặc Index Only Scan không?
- `Index Cond` có dùng tenant, status và khoảng thời gian không?
- Sort có biến mất không?
- Actual rows, buffers và execution time thay đổi thế nào?
- Nếu Index Only Scan xuất hiện, Heap Fetches là bao nhiêu?

Một kết quả tốt thường giảm số page phải đọc hoặc số hàng phải sort. Nhưng nếu optimizer vẫn chọn Seq Scan, hãy kiểm tra selectivity, thống kê, chi phí index, kích thước bảng và điều kiện chạy trước khi kết luận index vô dụng.

### 8.5. Vì sao LIMIT quan trọng?

Index có thứ tự phù hợp cho phép PostgreSQL đọc từ đầu vùng cần tìm rồi dừng khi đủ 50 hàng. Nếu phải Seq Scan toàn bộ candidate rồi sort, DBMS có thể phải đọc nhiều hàng hơn đáng kể trước khi trả kết quả.

Tuy vậy, LIMIT không bảo đảm index luôn nhanh. Khi điều kiện lọc rất rộng, bảng nhỏ hoặc phần lớn dữ liệu nằm trong cache, Seq Scan vẫn có thể rẻ hơn.

## 9. Đề xuất index cho Q2

Q2 lọc theo tenant và customer, rồi lấy đơn mới nhất. Index Q1 có thứ tự key là tenant, status, created_at; nó thiếu customer_id ở vị trí thứ hai. Index ứng viên cho Q2:

~~~sql
CREATE INDEX idx_orders_tenant_customer_recent
ON lab_index.orders (
    tenant_id,
    customer_id,
    created_at DESC,
    order_id DESC
)
INCLUDE (status, total_amount);

ANALYZE lab_index.orders;
~~~

Đo lại Q2 bằng `EXPLAIN (ANALYZE, BUFFERS)`. Kiểm tra index có thu hẹp đúng tenant/customer và cung cấp thứ tự kết quả không.

### 9.1. Vì sao không đổi index Q1 thành một index chứa tất cả cột?

Một index rất rộng như:

~~~sql
(tenant_id, status, customer_id, created_at, order_id)
~~~

không tự động giải quyết Q1 và Q2. Q2 không có điều kiện status, nên customer_id bị đứng sau một cột chưa được cố định. Thứ tự B-tree vẫn là lexicographic; cột ở sau không thay thế được tiền tố bị bỏ qua.

Không ghép mọi cột của mọi truy vấn vào một index dài. Hãy nhóm workload theo tiền tố, thứ tự và mức độ quan trọng.

### 9.2. Đánh giá khả năng dùng chung

Index Q1 và Q2 đều bắt đầu bằng tenant_id, nhưng cột thứ hai khác nhau. Cả hai có thể cần tồn tại nếu workload đủ quan trọng. Nếu một truy vấn rất hiếm, có thể không đáng duy trì index riêng.

Quyết định phải tính tổng chi phí ghi và storage, không chỉ latency đọc.

---

## 10. Kiểm tra truy vấn thiếu tiền tố trái

Q3 lọc status và thời gian nhưng không lọc tenant. Index Q1 bắt đầu bằng tenant_id, vì vậy Q3 thường không thể dùng nó như một khoảng tìm kiếm liên tục hiệu quả theo status.

### 10.1. Đọc plan Q3 sau khi có index Q1

Chạy lại:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    tenant_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

Ghi lại plan. Nếu Seq Scan vẫn được chọn, điều đó có thể hợp lý vì query thiếu tenant_id và PAID chiếm phần lớn dữ liệu.

### 10.2. Có nên tạo index bắt đầu bằng status?

Index ứng viên có thể là:

~~~sql
CREATE INDEX idx_orders_status_recent
ON lab_index.orders (
    status,
    created_at DESC,
    order_id DESC
);
~~~

Index này có thể phục vụ Q3 tốt hơn do status là cột dẫn đầu và created_at đứng sau. Nhưng cần so sánh lợi ích với kích thước index, chi phí ghi và selectivity thực tế.

Nếu status='PAID' chiếm 70% bảng, index này có thể khá lớn và optimizer vẫn chọn Seq Scan trong một số điều kiện. Không tạo chỉ vì index condition trông khớp với WHERE.

### 10.3. Partial index khi workload tập trung vào một trạng thái ít phổ biến

Nếu một hàng đợi vận hành thường xuyên xem đơn CANCELLED gần đây của tenant, có thể thử partial index:

~~~sql
CREATE INDEX idx_orders_cancelled_tenant_recent
ON lab_index.orders (
    tenant_id,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount)
WHERE status = 'CANCELLED';
~~~

Truy vấn tương ứng:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'CANCELLED'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '90 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

Partial index chỉ chứa các hàng thỏa predicate. PostgreSQL chỉ dùng index khi optimizer chứng minh điều kiện truy vấn phù hợp với predicate của index. Query cần thể hiện rõ status='CANCELLED'.

### 10.4. Không dùng partial index để thay thế mọi truy vấn

Partial index CANCELLED không trả lời truy vấn PAID. Nó cũng không thể đại diện cho truy vấn không lọc trạng thái, vì kết quả sẽ thiếu các hàng ngoài predicate.

Nếu nhiều trạng thái đều có workload quan trọng, hãy so sánh index ghép tổng quát với các partial index chuyên biệt. Mỗi partial index là một đối tượng cần build, backup, vacuum và duy trì khi dữ liệu thay đổi.

---

## 11. So sánh trước và sau một cách công bằng

### 11.1. Giữ nguyên truy vấn và dữ liệu

Để so sánh có ý nghĩa:

- Giữ nguyên câu SQL, tham số, thứ tự và LIMIT.
- Dùng cùng bộ dữ liệu và cùng phiên bản schema.
- Chạy ANALYZE sau khi nạp hoặc thay đổi dữ liệu đáng kể.
- Chạy nhiều lần, ghi riêng lần đầu và các lần cache nóng.
- Không chạy benchmark đồng thời với tác vụ tải nặng khác.
- Không ép optimizer dùng index trong kết luận cuối cùng.
- Ghi cấu hình và phiên bản PostgreSQL khi cần tái lập.

### 11.2. Không dùng enable_seqscan=off làm bằng chứng hiệu năng

Có thể có lúc cần thử nghiệm chẩn đoán để xem một index path có tồn tại hay không. Nhưng tắt Seq Scan làm thay đổi lựa chọn optimizer, không chứng minh index path đó nhanh hơn trong vận hành.

Quyết định production cần dựa trên plan optimizer tự chọn trong cấu hình thực tế và đo trên workload đại diện.

### 11.3. Ghi kết quả đo

| Chỉ số | Trước index | Sau index | Nhận xét |
| --- | --- | --- | --- |
| Plan node chính | Điền từ output | Điền từ output | Scan nào được chọn? |
| Execution Time | ... ms | ... ms | So sánh nhiều lần đo |
| Shared hit | ... | ... | Page từ cache |
| Shared read | ... | ... | Page đọc vào |
| Actual rows | ... | ... | Số hàng thực tế |
| Rows Removed by Filter | ... | ... | Hàng bị loại |
| Sort | Có/không | Có/không | Có bỏ sort được không? |
| Heap Fetches | ... | ... | Nếu có Index Only Scan |
| Planning Time | ... ms | ... ms | Plan có phức tạp hơn không? |

Không điền số liệu giả định. Dùng output của môi trường thực hành và nêu điều kiện đo.

### 11.4. Tính mức thay đổi

Có thể tính tỷ lệ giảm thời gian:

~~~text
Mức giảm (%) = (Thời gian trước - Thời gian sau)
               / Thời gian trước * 100
~~~

Nếu thời gian trước là 120 ms và sau là 30 ms, mức giảm là 75%. Đây chỉ là cách tính minh họa; kết luận phải dựa trên số đo thực tế, độ ổn định giữa các lần chạy và độ trễ ở percentile phù hợp.

Nếu một lần đo nhanh hơn nhưng buffers tăng hoặc biến thiên lớn, cần kiểm tra cache, concurrency và tính đại diện trước khi kết luận.

---

## 12. Đánh giá dung lượng và chi phí ghi

### 12.1. Xem kích thước index

~~~sql
SELECT
    indexrelname AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'lab_index'
  AND relname = 'orders'
ORDER BY pg_relation_size(indexrelid) DESC;
~~~

Các cột thống kê là số liệu tích lũy và có thể reset. Một index ít scan trong một khoảng quan sát ngắn chưa chắc vô ích; có thể nó phục vụ báo cáo theo tháng hoặc một luồng hiếm nhưng quan trọng.

### 12.2. Đếm số index và tổng dung lượng

~~~sql
SELECT
    COUNT(*) AS index_count,
    pg_size_pretty(SUM(pg_relation_size(indexrelid))) AS total_index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'lab_index'
  AND relname = 'orders';
~~~

Kích thước lớn làm tăng nhu cầu storage và có thể giảm phần cache dành cho các page hữu ích khác.

### 12.3. Index làm tăng chi phí ghi

Mỗi INSERT vào orders có thể phải cập nhật mọi index liên quan. UPDATE các cột khóa index có thể làm thay đổi entry; DELETE cũng phải duy trì cấu trúc index. Các tác động gồm:

- Thêm I/O và CPU khi ghi.
- Tăng WAL.
- Tăng dung lượng lưu trữ.
- Tăng thời gian build, vacuum và maintenance.
- Có thể ảnh hưởng HOT update nếu sửa cột được index.
- Nhiều index tương tự có thể làm tăng chi phí mà không tăng nhiều lợi ích.

Không kết luận index tốt chỉ vì một SELECT nhanh hơn. Đánh giá cả workload đọc và ghi.

### 12.4. Kiểm tra index trùng lặp hoặc chồng lấn

So sánh các index đã tạo:

- Có cùng danh sách key columns và thứ tự không?
- Có khác hướng ASC/DESC, predicate, collation, operator class hoặc INCLUDE không?
- Một index có tiền tố bao phủ index khác không?
- Index nào cần cho constraint?
- Truy vấn nào thực sự sử dụng từng index?

Index (tenant_id,status,created_at) và (tenant_id,customer_id,created_at) không thay thế nhau vì tiền tố thứ hai khác nhau. Index (tenant_id) có thể được bao phủ bởi index ghép trong một số workload, nhưng vẫn phải đo kích thước và truy vấn thực tế trước khi xóa.

### 12.5. Không drop index chỉ vì idx_scan thấp

Trước khi xóa index, kiểm tra:

- Đã quan sát đủ chu kỳ nghiệp vụ chưa?
- Có truy vấn cuối tháng/cuối quý không?
- Index có bảo vệ PRIMARY KEY/UNIQUE/constraint không?
- Có migration hoặc job nào phụ thuộc không?
- Có thể tạo lại trong thời gian cho phép không?
- Đã kiểm tra plan trên workload tương ứng chưa?

Xóa index là một thay đổi cần có bằng chứng và kế hoạch rollback.

---

## 13. Chẩn đoán khi kết quả không như dự đoán

| Hiện tượng | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| Index đã tạo nhưng Seq Scan vẫn được chọn | Bảng nhỏ, query chọn nhiều hàng, cache, cost ước lượng | Selectivity, actual rows, buffers, thống kê |
| Index Scan nhanh ở lần đầu nhưng chậm ở lần sau | Cache/I/O/concurrency khác nhau | Lặp nhiều lần, kiểm tra tải và buffer |
| Index Cond chỉ dùng một cột | Cột kế tiếp thiếu điều kiện hoặc nằm sau range | Thứ tự key, equality/range, plan đầy đủ |
| Có Sort sau Index Scan | Index không cung cấp đúng thứ tự hoặc prefix chưa cố định | ORDER BY, hướng sort, cột ở giữa |
| Index Only Scan có nhiều Heap Fetches | Visibility map chưa đánh dấu page all-visible | VACUUM, tần suất update và heap fetch |
| Estimated rows khác xa actual rows | Thống kê cũ, skew, tương quan cột | ANALYZE, statistics target, extended statistics |
| Q1 nhanh nhưng Q2 không cải thiện | Q2 cần customer_id ở tiền tố | Xem index bắt đầu bằng tenant/customer |
| Q3 không dùng index Q1 | Thiếu leading tenant_id | Index có prefix khác hoặc chấp nhận Seq Scan |
| Nhiều index nhưng ghi chậm | Write amplification và storage | Đo INSERT/UPDATE latency, WAL, index overlap |
| Partial index không được chọn | Query không chứng minh predicate hoặc chi phí không có lợi | Predicate, plan và selectivity |

### 13.1. Kiểm tra thống kê và phân bố dữ liệu

~~~sql
SELECT
    attname,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds
FROM pg_stats
WHERE schemaname = 'lab_index'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status', 'created_at');
~~~

`pg_stats` cho biết một phần thống kê optimizer thu thập. Nếu một tenant chiếm tỷ trọng lớn, giả định phân bố đồng đều có thể sai. Khi nhiều cột có tương quan, extended statistics có thể giúp optimizer ước lượng tốt hơn; chỉ cấu hình sau khi thấy sai lệch estimate cụ thể.

### 13.2. Kiểm tra số liệu table/index usage

~~~sql
SELECT
    relname,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_live_tup,
    n_dead_tup
FROM pg_stat_user_tables
WHERE schemaname = 'lab_index'
ORDER BY relname;
~~~

Các thống kê không phải phép đo latency của từng câu truy vấn. Chúng giúp quan sát xu hướng sử dụng ở cấp bảng và cần được diễn giải theo thời gian từ lần reset gần nhất.

## 14. Bài tập tích hợp

### Bài 1 — Đọc plan baseline

Chạy Q1 với EXPLAIN và EXPLAIN ANALYZE.

**Yêu cầu:**

- Chỉ ra node truy cập orders.
- Ghi estimated rows và actual rows.
- Xác định có Sort hay không.
- Ghi shared hit/read và Execution Time.
- Giải thích node nào chiếm nhiều công việc nhất.

**Sản phẩm:** Một bảng baseline có số đo thật và 3–5 câu nhận xét.

### Bài 2 — Viết giả thuyết index

Từ Q1, đề xuất danh sách key columns và giải thích thứ tự.

**Yêu cầu:** Phân loại từng điều kiện thành equality, range hoặc ordering. Giải thích vì sao order_id nằm sau created_at.

**Gợi ý:** tenant_id, status là equality; created_at là range và sort; order_id là tie-breaker.

### Bài 3 — Đo index ghép

Tạo index ứng viên Q1, ANALYZE rồi đo lại.

**Yêu cầu:** So sánh plan, rows, buffers, sort và thời gian trước/sau. Nêu rõ optimizer có chọn index không.

### Bài 4 — Thử INCLUDE

Tạo biến thể có INCLUDE customer_id và total_amount trong schema thử nghiệm sạch hoặc sau khi loại index ứng viên trước đó.

**Yêu cầu:** So sánh index size, Index Only Scan và Heap Fetches. Giải thích vì sao INCLUDE không giúp định vị theo customer_id.

### Bài 5 — Truy vấn thiếu tiền tố

Chạy Q3 khi chỉ có index bắt đầu bằng tenant_id.

**Câu hỏi:** Vì sao index Q1 có thể không hỗ trợ hiệu quả? Hãy chỉ ra tiền tố bị thiếu.

### Bài 6 — Đề xuất index cho Q2

Tạo index bắt đầu bằng tenant_id và customer_id, sau đó đo Q2.

**Yêu cầu:** So sánh plan trước/sau và giải thích tại sao index Q1 không thay thế được index Q2.

### Bài 7 — Partial index

Tạo partial index cho trạng thái CANCELLED và đo truy vấn hàng đợi gần đây của tenant.

**Yêu cầu:** Nêu predicate, tỷ lệ hàng được lưu trong index, kích thước và plan. Thử bỏ điều kiện status trong query và quan sát optimizer.

### Bài 8 — Ước lượng sai

Tìm node có estimated rows chênh lệch lớn với actual rows.

**Yêu cầu:** Chạy ANALYZE, so sánh lại. Nếu vẫn lệch, nêu khả năng skew hoặc tương quan cột và đề xuất cách kiểm tra thống kê.

### Bài 9 — Đánh giá chi phí ghi

Ghi lại số index và tổng dung lượng trên orders.

**Yêu cầu:** Giải thích vì sao thêm index có thể làm chậm INSERT/UPDATE/DELETE. Nêu các chỉ số cần theo dõi khi triển khai thật.

### Bài 10 — Viết quyết định kỹ thuật

Giả sử Q1 giảm độ trễ rõ rệt, Q2 cũng cần index riêng, còn Q3 vẫn chạy Seq Scan nhưng nằm trong báo cáo ít quan trọng.

**Yêu cầu:** Viết quyết định tối đa một trang gồm:

- Index nào được giữ và workload được phục vụ.
- Index nào chưa tạo và lý do.
- Số liệu baseline/after hỗ trợ quyết định.
- Chi phí storage và ghi.
- Rủi ro, giới hạn và cách theo dõi sau triển khai.

Không có đáp án mặc định rằng phải tạo index cho mọi truy vấn. Một quyết định hợp lý có thể là giữ Seq Scan cho Q3 nếu chi phí thấp và SLA vẫn đạt.

---

## 15. Mẫu báo cáo đề xuất index

Sử dụng mẫu sau khi trình bày kết quả:

| Trường | Nội dung cần ghi |
| --- | --- |
| Workload | Mã truy vấn, tần suất, SLA |
| Query shape | Equality, range, JOIN, ORDER BY, LIMIT |
| Baseline | Plan node, actual rows, buffers, sort, latency |
| Vấn đề quan sát | Quét quá nhiều hàng, filter nhiều, sort lớn, estimate sai |
| Index đề xuất | Key columns, thứ tự, INCLUDE hoặc predicate |
| Lý do thứ tự | Leftmost prefix, equality/range, ordering |
| Kết quả sau thay đổi | Plan, actual rows, buffers, latency |
| Chi phí | Index size, write amplification, WAL, maintenance |
| Phạm vi ảnh hưởng | Truy vấn khác, migration, constraint |
| Quyết định | Create, keep, revise hoặc reject |
| Theo dõi | Chỉ số, khoảng quan sát và ngưỡng cảnh báo |

### 15.1. Tiêu chí đánh giá bài thực hành

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu query | Xác định đúng điều kiện lọc và thứ tự |
| Đọc plan | Phân biệt estimated/actual, scan, sort và buffers |
| Giả thuyết | Nêu được nút thắt có bằng chứng |
| Thiết kế index | Thứ tự key phù hợp tiền tố và workload |
| Đo sau thay đổi | Giữ nguyên query/dữ liệu và so sánh công bằng |
| Đánh giá trade-off | Có xét storage, ghi và các truy vấn khác |
| Quyết định | Có lý do, số liệu và giới hạn rõ ràng |

---

## 16. Ghi nhớ

- `EXPLAIN` cho biết kế hoạch ước lượng; `EXPLAIN ANALYZE` thực thi truy vấn và cung cấp số liệu thực tế.
- `BUFFERS`, actual rows, loops, Rows Removed by Filter, Sort Method và Heap Fetches giúp tìm đúng phần tốn chi phí.
- Index ghép phải được thiết kế từ workload. Equality trên tiền tố, range và ORDER BY là điểm xuất phát; leftmost prefix quyết định truy vấn nào có thể khai thác cấu trúc B-tree.
- Index có chứa cột ORDER BY chưa chắc cung cấp thứ tự mong muốn nếu cột đứng trước chưa được cố định.
- INCLUDE có thể giúp index-only scan nhưng làm index lớn hơn và không tham gia thứ tự khóa.
- Partial index hữu ích khi predicate rõ và tập hàng phù hợp; query phải chứng minh điều kiện của predicate.
- Optimizer có thể chọn Seq Scan dù index tồn tại. Không ép dùng index để chứng minh hiệu quả.
- Đo nhiều lần trong điều kiện tương đương; không bịa số liệu hoặc so sánh hai lần chạy khác môi trường.
- Mỗi index tăng chi phí ghi, WAL, storage và maintenance. Chỉ giữ index có lợi ích được workload chứng minh.
- Quyết định tốt phải nêu rõ truy vấn được phục vụ, số liệu trước/sau, chi phí và cách theo dõi sau triển khai.

Bằng cách quan sát kế hoạch thực thi và đề xuất chỉ mục có căn cứ, người học kết nối được mô hình quan hệ, SQL, thống kê, tối ưu truy vấn, truy cập đồng thời và vận hành dữ liệu. Đây là năng lực tổng hợp cần thiết để lựa chọn và duy trì index phù hợp trong **DATABASE_FUNDAMENTALS**.


