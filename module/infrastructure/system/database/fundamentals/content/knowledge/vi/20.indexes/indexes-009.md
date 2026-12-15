# Độ chọn lọc, thống kê và vì sao có chỉ mục vẫn có thể quét bảng

Một bảng `orders` có một triệu đơn hàng và đã có chỉ mục trên `status`. Khi chạy:

```sql
SELECT order_id, customer_id, ordered_at
FROM orders
WHERE status = 'confirmed';
```

Bạn có thể mong DBMS luôn dùng chỉ mục vì cột `status` đã được đánh chỉ mục. Nhưng optimizer đôi khi vẫn chọn **quét toàn bảng (sequential/table scan)**. Đó có phải là lỗi không? Chưa chắc. Nếu phần lớn đơn hàng đều ở trạng thái `confirmed`, đọc lần lượt các trang của bảng có thể rẻ hơn việc tra chỉ mục rồi nhảy đến rất nhiều trang dữ liệu rải rác.

Để hiểu quyết định ấy, cần kết nối ba khái niệm:

- **Độ chọn lọc (selectivity):** điều kiện truy vấn giữ lại bao nhiêu phần dữ liệu.
- **Thống kê (statistics):** thông tin DBMS dùng để ước lượng số hàng và số trang cần đọc.
- **Mô hình chi phí (cost model):** cách optimizer so sánh các kế hoạch thực thi có thể có.

Bài thuộc chương **Chỉ mục** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung giúp người học hiểu cấu trúc bảng và chỉ mục, truy vấn SQL, thống kê, tối ưu truy vấn và vận hành dữ liệu. Sau bài này, người học có thể giải thích vì sao có index nhưng không dùng, đọc các ước lượng cơ bản trong `EXPLAIN`, nhận diện thống kê cũ và đề xuất cách đo/điều tra có căn cứ.

Các ví dụ chuyên sâu dùng **PostgreSQL**. Phần so sánh sẽ nêu những điểm khác biệt ở MySQL/InnoDB, SQL Server và SQLite; không giả định mọi DBMS có cùng thuật toán, tên bộ đếm hoặc cú pháp.

## 1. Độ chọn lọc là gì?

Độ chọn lọc mô tả mức độ một điều kiện lọc thu hẹp tập hàng. Với một bảng có \(N\) hàng, nếu điều kiện `WHERE` trả về \(R\) hàng thì có thể định nghĩa:

\[
\text{selectivity} = \frac{R}{N}
\]

Ví dụ bảng có 100.000 đơn:

| Điều kiện | Số hàng khớp \(R\) | Selectivity \(R/N\) | Ý nghĩa |
| --- | ---: | ---: | --- |
| `order_id = 50001` (PK) | 1 | 0,001% | Rất ít hàng được giữ lại. |
| `customer_id = 42` | 80 | 0,08% | Chọn lọc cao theo nghĩa chỉ giữ phần nhỏ. |
| `status = 'cancelled'` | 5.000 | 5% | Giữ một phần nhỏ hơn. |
| `status = 'confirmed'` | 88.000 | 88% | Giữ phần lớn bảng. |
| Không có điều kiện lọc | 100.000 | 100% | Toàn bộ hàng. |

**Quy ước trong bài:** selectivity là *tỷ lệ hàng khớp*, nên giá trị càng nhỏ thì điều kiện càng chọn lọc mạnh. Trong một số tài liệu, thuật ngữ *highly selective* được dùng để nói một điều kiện giữ lại rất ít hàng; điều đó có thể gây nhầm nếu hiểu “selectivity cao” là tỷ lệ phần trăm cao. Hãy xem công thức và ngữ cảnh, không chỉ nhìn tên.

### 1.1. Cardinality khác selectivity

Hai khái niệm thường xuất hiện cạnh nhau:

- **Cardinality của kết quả:** số hàng mà truy vấn/điều kiện trả về.
- **Số giá trị phân biệt (NDV — number of distinct values):** số giá trị khác nhau trong một cột hoặc nhóm cột.

Ví dụ `status` chỉ có bốn giá trị phân biệt dù bảng có một triệu hàng. Cột `order_id` có thể có gần một triệu giá trị phân biệt. Cột có NDV cao thường có tiềm năng lọc tốt với điều kiện bằng một giá trị, nhưng điều đó còn phụ thuộc phân bố dữ liệu.

### 1.2. NDV cao không bảo đảm mọi điều kiện đều chọn lọc

Giả sử `customer_id` có 50.000 giá trị khác nhau. Nếu một khách lớn tạo 30% tổng số đơn, điều kiện `customer_id = 42` có thể vẫn trả về rất nhiều hàng. Ngược lại, cột `status` chỉ có ba giá trị nhưng một trạng thái hiếm như `cancelled` có thể lọc được phần rất nhỏ.

Do đó, **số lượng giá trị phân biệt không đủ để dự đoán số hàng khớp**. Cần biết phân bố tần suất, độ lệch (skew), giá trị NULL và tương quan với các cột khác.

## 2. Bộ dữ liệu thực hành

Ta dùng bảng đơn hàng để minh họa trường hợp một cột có index nhưng điều kiện có thể khớp một hàng, một nhóm nhỏ hoặc phần lớn bảng.

**Ví dụ DDL và hàm tạo dữ liệu dưới đây dành cho PostgreSQL**, chạy trong database thử nghiệm:

```sql
CREATE TABLE orders_demo (
    order_id BIGINT PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    region VARCHAR(20) NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO orders_demo (
    order_id, customer_id, status, region, ordered_at, total_amount
)
SELECT
    g,
    CASE
        WHEN g <= 30000 THEN 42
        ELSE 100 + (g % 49900)
    END::INTEGER,
    CASE
        WHEN g % 100 < 88 THEN 'confirmed'
        WHEN g % 100 < 95 THEN 'shipped'
        WHEN g % 100 < 99 THEN 'cancelled'
        ELSE 'draft'
    END,
    CASE
        WHEN g % 10 < 6 THEN 'south'
        WHEN g % 10 < 9 THEN 'north'
        ELSE 'central'
    END,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + (g % 365) * INTERVAL '1 day',
    (100 + (g % 50000))::NUMERIC(12, 2)
FROM generate_series(1, 100000) AS g;
```

Dữ liệu có 100.000 hàng. `status` được tạo với phân bố xấp xỉ:

| status | Tỷ lệ thiết kế | Số hàng xấp xỉ |
| --- | ---: | ---: |
| `confirmed` | 88% | 88.000 |
| `shipped` | 7% | 7.000 |
| `cancelled` | 4% | 4.000 |
| `draft` | 1% | 1.000 |

Ngoài ra, `customer_id = 42` được gán cho 30.000 hàng đầu tiên, tạo một khách có tần suất vượt trội. Các khách còn lại chia sẻ phần dữ liệu còn lại. Cấu trúc này giúp thấy rõ vì sao giả định “mọi giá trị trong cột xuất hiện đồng đều” có thể sai.

### 2.1. Kiểm tra dữ liệu thật

```sql
SELECT status, COUNT(*) AS order_count
FROM orders_demo
GROUP BY status
ORDER BY order_count DESC;

SELECT customer_id, COUNT(*) AS order_count
FROM orders_demo
GROUP BY customer_id
ORDER BY order_count DESC
LIMIT 10;
```

Truy vấn `GROUP BY` đo phân bố thực tế tại thời điểm chạy. Đây là dữ liệu quan sát, khác với thống kê ước lượng mà optimizer có thể đang dùng.

### 2.2. Tạo chỉ mục

```sql
CREATE INDEX idx_orders_demo_status
ON orders_demo(status);

CREATE INDEX idx_orders_demo_customer
ON orders_demo(customer_id);

CREATE INDEX idx_orders_demo_region_date
ON orders_demo(region, ordered_at);

ANALYZE orders_demo;
```

Lệnh `ANALYZE` yêu cầu PostgreSQL thu thập/cập nhật thống kê cho optimizer. Sau khi nạp dữ liệu lớn hoặc thay đổi phân bố đáng kể, thống kê phù hợp giúp ước lượng cardinality tốt hơn.

**Lưu ý:** các truy vấn trong bài được phân tích độc lập. Không chạy `CREATE INDEX` nhiều lần trên cùng tên trong một database nếu chỉ mục đã tồn tại; hãy dùng database thực hành mới hoặc kiểm tra đối tượng trước.

## 3. Vì sao có index nhưng optimizer vẫn quét bảng?

Chỉ mục thường hữu ích khi điều kiện lọc được ít hàng và đường truy cập qua index rẻ hơn. Nhưng index không miễn phí: DBMS phải đọc trang chỉ mục, tìm vị trí bản ghi, rồi có thể đọc các trang dữ liệu tương ứng.

Với bảng heap, các hàng khớp có thể nằm trên nhiều trang khác nhau. Nếu truy vấn cần phần lớn hàng, đọc từng trang của bảng tuần tự đôi khi ít tốn I/O hơn nhiều lần nhảy đến các trang rải rác.

### 3.1. So sánh hai đường đọc

```mermaid
flowchart TD
    A["SELECT ... WHERE status = ..."] --> B{"Optimizer ước lượng số hàng khớp"}
    B -->|"Ít hàng"| C["Index scan"]
    B -->|"Nhiều hàng"| D["Sequential scan"]
    C --> E["Đọc trang index"]
    E --> F["Theo TID tới trang dữ liệu"]
    F --> G["Trả các hàng khớp"]
    D --> H["Đọc các trang bảng tuần tự"]
    H --> G
```

Đây là mô hình đơn giản. DBMS còn có thể chọn bitmap scan, index-only scan, parallel scan hoặc kết hợp nhiều chiến lược.

### 3.2. Index scan có thể cần nhiều lần truy cập heap

Ví dụ:

```sql
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'confirmed';
```

Nếu khoảng 88% hàng khớp, index trên `status` sẽ tìm được rất nhiều TID (tuple identifiers). Để trả các cột không có trong index, DBMS phải truy cập trang dữ liệu tương ứng. Các hàng có thể phân tán trên hầu hết trang của bảng.

Một kế hoạch index scan có thể phải:

1. Đọc nhiều trang index.
2. Lấy danh sách vị trí hàng.
3. Đọc rất nhiều trang heap, có thể theo thứ tự không tuần tự.
4. Ghép các giá trị cần trả về.

Trong khi đó, sequential scan đọc các trang bảng theo thứ tự lưu trữ, bỏ qua chi phí tra index và giảm việc nhảy ngẫu nhiên. Nếu phải xem gần như mọi trang, đây thường là lựa chọn hợp lý.

### 3.3. Điều kiện khớp ít hàng thường có lợi cho index

```sql
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE order_id = 50001;

SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'draft';
```

Điều kiện thứ nhất dùng khóa chính nên có tối đa một hàng. Điều kiện thứ hai chỉ chọn khoảng 1% dữ liệu theo thiết kế. Hai truy vấn này có cơ hội hưởng lợi từ index cao hơn truy vấn lấy 88% đơn `confirmed`, nhưng optimizer vẫn dựa vào chi phí và thống kê thực tế.

### 3.4. Bảng nhỏ có thể được quét nhanh hơn

Nếu bảng chỉ có vài trang, sequential scan có chi phí rất thấp. Dù index tồn tại, việc đọc index rồi quay lại bảng có thể tốn công hơn đọc toàn bộ vài trang một lần.

Đây là lý do **không nên đánh giá một kế hoạch chỉ bằng việc nó có dùng index hay không**. Mục tiêu là giảm tổng chi phí và thời gian thực thi, không phải ép mọi truy vấn đi qua chỉ mục.

## 4. Mô hình chi phí: optimizer đang so sánh điều gì?

Optimizer không chỉ đếm số hàng. Nó ước lượng chi phí của từng phương án, bao gồm các yếu tố như:

- Số trang dữ liệu và trang index cần đọc.
- Khả năng trang đã có trong cache.
- Chi phí đọc tuần tự so với đọc ngẫu nhiên.
- Số hàng dự kiến phải lọc, sắp xếp, nối hoặc tổng hợp.
- CPU cần để so sánh điều kiện, giải mã dữ liệu và xử lý kết quả.
- Chi phí song song hóa và đồng bộ giữa các worker.
- Các giới hạn do `LIMIT`, `ORDER BY`, join strategy và phân bố dữ liệu.

### 4.1. Chi phí đọc trang quan trọng hơn số hàng đơn lẻ

Giả sử một điều kiện khớp 1.000 hàng. Nếu cả 1.000 hàng nằm trên 10 trang, index có thể rất hiệu quả. Nếu chúng nằm rải rác trên 900 trang trong bảng 1.000 trang, sequential scan có thể cạnh tranh hoặc tốt hơn.

Vì vậy, cùng một số hàng khớp có thể dẫn đến lựa chọn kế hoạch khác nhau tùy **mức phân tán vật lý**, kích thước hàng, thứ tự dữ liệu và cache.

### 4.2. Đọc ngẫu nhiên và tuần tự

Đọc index thường dẫn tới việc tìm các trang dữ liệu theo vị trí hàng. Nếu vị trí phân tán, chi phí truy cập ngẫu nhiên tăng. Sequential scan tận dụng đọc trang liên tiếp và read-ahead.

Trên SSD, chi phí random I/O thấp hơn HDD trong nhiều trường hợp, nhưng không bằng 0. Trên RAM cache, một số lần đọc có thể không cần storage; tuy nhiên CPU, memory bandwidth và truy cập bộ nhớ vẫn có chi phí.

### 4.3. Cost trong EXPLAIN không phải mili giây

Trong PostgreSQL, `cost` là đơn vị chi phí tương đối do optimizer ước lượng, không phải thời gian thực thi tính bằng milliseconds. Nó dùng để so sánh các kế hoạch trong cùng mô hình cấu hình.

Đừng nói “cost 100 nghĩa là 100 ms”. Để biết thời gian thực tế, cần đo truy vấn và hiểu điều kiện đo.

Một số tham số PostgreSQL có ảnh hưởng tới mô hình chi phí:

- `seq_page_cost`: chi phí tương đối của đọc trang tuần tự.
- `random_page_cost`: chi phí tương đối của đọc trang ngẫu nhiên.
- `effective_cache_size`: ước lượng lượng cache khả dụng cho một truy vấn, giúp planner đánh giá khả năng trang đã nằm trong cache; đây **không phải** vùng RAM được cấp phát.

Không chỉnh các tham số này chỉ để làm một truy vấn chọn index. Thay đổi cost constant có thể làm nhiều kế hoạch khác đổi theo; cần đo workload đại diện và hiểu tác động toàn hệ thống.

## 5. Thống kê giúp optimizer ước lượng cardinality

Optimizer cần dự đoán số hàng thỏa điều kiện trước khi chọn kế hoạch. Nó thường không chạy toàn bộ truy vấn để đếm chính xác mỗi lần; thay vào đó dùng **thống kê** được thu thập trước.

Các loại thông tin thường gặp:

| Thống kê | Ý nghĩa | Hữu ích cho |
| --- | --- | --- |
| `n_distinct` / NDV | Số giá trị khác nhau hoặc ước lượng của nó. | Ước lượng điều kiện bằng, group by, join. |
| `null_frac` | Tỷ lệ giá trị NULL. | Ước lượng `IS NULL`/`IS NOT NULL`. |
| Most common values (MCV) | Các giá trị phổ biến nhất và tần suất. | Xử lý cột có phân bố lệch/skew. |
| Histogram | Chia miền giá trị thành các khoảng với tần suất ước lượng. | Ước lượng điều kiện range như `>`, `<`, `BETWEEN`. |
| Correlation | Mức liên hệ giữa thứ tự giá trị logic và thứ tự vật lý (theo định nghĩa DBMS). | Ước lượng chi phí truy cập heap theo index trong PostgreSQL. |
| Extended statistics | Thống kê phối hợp nhiều cột hoặc biểu thức trong PostgreSQL. | Điều kiện có tương quan giữa nhiều thuộc tính. |

### 5.1. MCV: giá trị phổ biến nhất

Trong bảng thực hành, `customer_id = 42` xuất hiện 30.000 lần, trong khi nhiều khách khác xuất hiện ít hơn. Nếu optimizer giả định mọi customer có tần suất giống nhau, nó sẽ ước lượng sai đáng kể cho khách 42.

MCV giúp lưu một số giá trị có tần suất cao cùng tần suất tương ứng, nhờ đó optimizer có thể nhận ra `42` là giá trị đặc biệt phổ biến.

### 5.2. Histogram: điều kiện theo khoảng

Với truy vấn:

```sql
SELECT order_id
FROM orders_demo
WHERE total_amount BETWEEN 1000 AND 5000;
```

optimizer cần ước lượng có bao nhiêu giá trị `total_amount` nằm trong khoảng. Histogram giúp mô tả phân bố trong miền giá trị thay vì giả định mọi khoảng có cùng mật độ.

Histogram là mô hình lấy mẫu/tóm tắt; không nhất thiết lưu mọi giá trị. Ước lượng vẫn có thể sai khi phân bố phức tạp hoặc dữ liệu thay đổi nhanh.

### 5.3. Correlation: thứ tự vật lý ảnh hưởng chi phí

Trong PostgreSQL, thống kê correlation mô tả mức tương quan giữa thứ tự giá trị cột và thứ tự vật lý của hàng trong bảng. Nếu các hàng có giá trị gần nhau nằm gần nhau trên storage, index scan có thể truy cập heap ít phân tán hơn.

Nếu correlation gần 0, các giá trị index có thể trỏ tới vị trí heap rải rác. Khi phải lấy nhiều hàng, index scan có thể tốn nhiều I/O ngẫu nhiên.

**Correlation không phải hệ số tương quan giữa hai cột nghiệp vụ**. Nó là thống kê liên quan đến thứ tự giá trị và vị trí lưu trữ trong PostgreSQL.

## 6. ANALYZE và thống kê cũ

Thống kê chỉ hữu ích nếu còn đại diện cho dữ liệu hiện tại. Sau khi nạp dữ liệu lớn, xóa nhiều hàng hoặc thay đổi mạnh phân bố, thống kê cũ có thể làm optimizer ước lượng sai.

Trong PostgreSQL:

```sql
ANALYZE orders_demo;
```

`ANALYZE` thu thập thống kê mẫu cho bảng/cột được chỉ định. Có thể yêu cầu cụ thể:

```sql
ANALYZE orders_demo(status, customer_id, total_amount);
```

### 6.1. Autovacuum và autoanalyze

PostgreSQL có autovacuum daemon để tự động thực hiện vacuum/analyze theo ngưỡng và cấu hình. Autoanalyze giúp cập nhật thống kê sau đủ thay đổi, nhưng không bảo đảm mọi thay đổi tức thời đều kích hoạt thu thập thống kê.

Với bảng nạp dữ liệu theo batch lớn hoặc có phân bố biến động nhanh, có thể cần chạy `ANALYZE` chủ động sau khi nạp hoặc điều chỉnh ngưỡng phù hợp.

### 6.2. Thống kê cũ dẫn đến kế hoạch không phù hợp

Ví dụ:

1. Ban đầu 90% đơn là `draft`.
2. Sau chiến dịch, 95% đơn chuyển thành `confirmed`.
3. Thống kê vẫn mô tả phân bố cũ.
4. Optimizer ước lượng sai số hàng của `status = 'confirmed'`.
5. Nó có thể chọn index scan hoặc join strategy không phù hợp.

Đây là lý do khi một truy vấn đột nhiên chậm sau đợt cập nhật lớn, cần xem **thống kê và kế hoạch thực thi**, không vội tạo thêm index.

### 6.3. Statistics target

Trong PostgreSQL, `default_statistics_target` và target riêng cho cột ảnh hưởng mức chi tiết thống kê thu thập. Target cao hơn có thể giữ nhiều MCV/histogram bucket hơn, hữu ích với cột có phân bố phức tạp, nhưng làm tăng chi phí thu thập/lưu trữ thống kê.

Ví dụ:

```sql
ALTER TABLE orders_demo
ALTER COLUMN customer_id SET STATISTICS 500;

ANALYZE orders_demo(customer_id);
```

Không tăng target cho mọi cột theo mặc định. Hãy xác định cột có ước lượng sai, thử thay đổi có kiểm soát và đo lại.

### 6.4. Xem thống kê PostgreSQL qua pg_stats

```sql
SELECT
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds,
    correlation
FROM pg_stats
WHERE schemaname = current_schema()
  AND tablename = 'orders_demo'
  AND attname IN ('status', 'customer_id', 'total_amount')
ORDER BY attname;
```

`pg_stats` là view thuận tiện để xem một phần thống kê cột mà PostgreSQL đã thu thập. `most_common_vals` và `most_common_freqs` cho biết các giá trị phổ biến cùng tần suất; `histogram_bounds` mô tả các ranh giới histogram; `null_frac` và `n_distinct` tóm tắt NULL/giá trị phân biệt; `correlation` liên quan thứ tự giá trị với thứ tự vật lý. Quyền hiển thị thống kê có thể giới hạn một số thông tin, đặc biệt với dữ liệu nhạy cảm.

## 7. Tương quan giữa nhiều cột và extended statistics

Optimizer có thể giả định các điều kiện độc lập nếu không có thông tin tương quan đủ tốt. Điều đó dễ sai khi dữ liệu có quan hệ nghiệp vụ.

Ví dụ, `region = 'south'` và `status = 'confirmed'` có thể xuất hiện cùng nhau nhiều hơn mức giả định độc lập. Nếu ước lượng từng điều kiện rồi nhân xác suất mà không biết tương quan, cardinality kết hợp có thể sai.

### 7.1. Truy vấn có nhiều điều kiện

```sql
SELECT order_id, customer_id
FROM orders_demo
WHERE region = 'south'
  AND status = 'confirmed';
```

PostgreSQL hỗ trợ **extended statistics** cho một số dạng tương quan giữa các cột:

```sql
CREATE STATISTICS st_orders_region_status
    (dependencies, mcv)
ON region, status
FROM orders_demo;

ANALYZE orders_demo;
```

- `dependencies` mô tả một số phụ thuộc thống kê giữa các cột.
- `mcv` lưu các tổ hợp giá trị phổ biến nhất.
- PostgreSQL còn có loại thống kê `ndistinct` cho số tổ hợp phân biệt.

Extended statistics có giới hạn và không giải quyết mọi dạng tương quan, mọi biểu thức hoặc mọi join. Cần xem tài liệu đúng phiên bản và kiểm tra ước lượng trước/sau bằng `EXPLAIN`.

### 7.2. Composite index không thay thế thống kê

Một chỉ mục ghép có thể hỗ trợ truy vấn lọc nhiều cột:

```sql
CREATE INDEX idx_orders_region_status
ON orders_demo(region, status);
```

Nhưng index không tự cung cấp đầy đủ mọi thống kê tương quan mà optimizer cần. **Index và statistics giải quyết hai vấn đề liên quan nhưng khác nhau**:

- Index cung cấp cấu trúc truy cập.
- Statistics giúp ước lượng phân bố và cardinality.

## 8. Đọc EXPLAIN: ước lượng và kế hoạch

Trong PostgreSQL, bắt đầu bằng:

```sql
EXPLAIN
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE status = 'draft';
```

`EXPLAIN` hiển thị kế hoạch và các ước lượng mà optimizer dùng. Ví dụ một kế hoạch có thể chứa:

```text
Index Scan using idx_orders_demo_status on orders_demo
  (cost=0.29..125.00 rows=1000 width=...)
  Index Cond: ((status)::text = 'draft'::text)
```

Hoặc:

```text
Seq Scan on orders_demo
  (cost=0.00..2100.00 rows=88000 width=...)
  Filter: ((status)::text = 'confirmed'::text)
```

Đây là **ví dụ minh họa hình dạng output**, không cam kết PostgreSQL trên mọi máy sẽ sinh đúng cost, số hàng hoặc kế hoạch ấy.

### 8.1. Các trường cần đọc

| Trường | Ý nghĩa |
| --- | --- |
| Node type | Phương thức truy cập/xử lý, ví dụ `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`. |
| `cost=startup..total` | Chi phí ước lượng tương đối từ lúc bắt đầu đến khi hoàn tất node. |
| `rows` | Số hàng optimizer ước lượng node sẽ trả ra. |
| `width` | Độ rộng hàng trung bình ước lượng (byte) trong kế hoạch. |
| `Filter` | Điều kiện được áp dụng sau khi lấy hàng từ node. |
| `Index Cond` | Điều kiện được dùng để định vị hàng qua index. |
| `Buffers` | Với `EXPLAIN ... BUFFERS`, thống kê buffer liên quan đến thực thi. |

`rows` là ước lượng, không phải số hàng thật. Muốn so sánh cần xem thêm `actual rows` từ `EXPLAIN ANALYZE`.

### 8.2. So sánh estimated rows và actual rows

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, ordered_at
FROM orders_demo
WHERE customer_id = 12345;
```

Ví dụ output rút gọn:

```text
Index Scan using idx_orders_demo_customer on orders_demo
  (cost=... rows=... width=...)
  (actual time=... rows=2 loops=1)
  Index Cond: (customer_id = 12345)
  Buffers: shared hit=... read=...
```

Đây chỉ là **mẫu minh họa**, không phải kết quả chạy thật. Nếu estimated rows khác xa actual rows, hãy điều tra thống kê, skew, tương quan cột, điều kiện biểu thức và tính đại diện của dữ liệu.

**Cảnh báo:** `EXPLAIN ANALYZE` thực thi truy vấn. Với `SELECT`, nó vẫn tiêu thụ tài nguyên và có thể gọi hàm có side effect. Với `INSERT`, `UPDATE`, `DELETE` hoặc câu lệnh thay đổi dữ liệu, hãy chỉ chạy trên dữ liệu thử nghiệm hoặc bọc trong transaction rồi rollback khi phù hợp; trigger và tác động ngoài DB vẫn cần xem xét.

### 8.3. BUFFERS và I/O

Với PostgreSQL:

- `shared hit`: trang được tìm thấy trong shared buffers.
- `shared read`: trang được nạp vào shared buffers trong lần thực thi; không nhất thiết là đọc vật lý từ thiết bị vì OS page cache có thể phục vụ.
- `dirtied`/`written`: thông tin trang bị làm bẩn hoặc được ghi theo ngữ nghĩa của `EXPLAIN BUFFERS`.

Không nhầm `shared read` với số I/O vật lý trực tiếp từ SSD. Kết hợp với thống kê hệ điều hành, latency storage và các công cụ giám sát phù hợp.

## 9. Index Scan, Index Only Scan, Bitmap Scan và Seq Scan

PostgreSQL có nhiều node truy cập dữ liệu. Chọn node nào tùy số hàng, trang, cột cần lấy, visibility, cache và cost model.

### 9.1. Sequential Scan

`Seq Scan` đọc các trang của bảng theo thứ tự quét. Nó thường hợp lý khi:

- Bảng nhỏ.
- Truy vấn cần phần lớn hàng.
- Không có index phù hợp.
- Đọc tuần tự rẻ hơn truy cập nhiều trang heap ngẫu nhiên.
- Kế hoạch song song có thể tận dụng nhiều worker.

Seq scan không đồng nghĩa truy vấn kém. Nó có thể là kế hoạch tối ưu.

### 9.2. Index Scan

`Index Scan` dùng index để tìm vị trí hàng, rồi truy cập trang dữ liệu khi cần cột không có sẵn trong index. Nó thường hữu ích khi số hàng khớp nhỏ và heap access tương đối ít tốn kém.

Nếu nhiều hàng khớp và rải rác, chi phí truy cập heap có thể cao.

### 9.3. Bitmap Index Scan + Bitmap Heap Scan

PostgreSQL có thể dùng bitmap scan khi cần nhiều hàng nhưng muốn gom vị trí trang trước khi đọc heap:

1. Đọc index để xác định các tuple/page phù hợp.
2. Tạo bitmap các vị trí/trang.
3. Đọc heap theo nhóm trang, thường giảm việc nhảy qua lại.
4. Kiểm tra lại điều kiện nếu cần.

Bitmap scan là lựa chọn trung gian giữa index scan từng hàng và quét toàn bảng. Nó vẫn có thể không được chọn nếu phần lớn bảng cần đọc.

### 9.4. Index Only Scan

Nếu index chứa tất cả cột cần truy vấn, PostgreSQL có thể cân nhắc `Index Only Scan`:

```sql
CREATE INDEX idx_orders_customer_cover
ON orders_demo(customer_id)
INCLUDE (order_id, ordered_at);

EXPLAIN
SELECT order_id, ordered_at
FROM orders_demo
WHERE customer_id = 42;
```

`INCLUDE` thêm cột payload vào index để hỗ trợ truy vấn bao phủ (covering). Tuy nhiên, trong PostgreSQL, Index Only Scan còn phụ thuộc **visibility map**: DBMS phải xác định trang heap có thể bỏ qua kiểm tra visibility hay không. Nếu trang chưa được đánh dấu all-visible, nó vẫn có thể cần heap fetch.

Vì vậy, index chứa đủ cột **không bảo đảm tuyệt đối** rằng truy vấn sẽ không đọc heap hoặc index-only scan luôn nhanh hơn.

## 10. Vì sao optimizer không dùng index: các nguyên nhân phổ biến

| Nguyên nhân | Ví dụ | Hướng kiểm tra |
| --- | --- | --- |
| Điều kiện trả về phần lớn bảng | `status = 'confirmed'` chiếm 88%. | Đếm hàng, xem estimated/actual rows và số trang. |
| Bảng nhỏ | Bảng vài trang. | Seq scan có thể rẻ hơn index + heap. |
| Heap access phân tán | Hàng khớp rải trên nhiều trang. | Xem correlation, buffers và bitmap plan. |
| Thống kê cũ/sai | Phân bố status đổi mạnh sau bulk load. | `ANALYZE`, so estimated với actual rows. |
| Skew không được mô tả đủ | Một customer có 30% đơn. | Kiểm tra MCV và statistics target. |
| Điều kiện không khớp index | Index trên `email`, truy vấn `LOWER(email)`. | Xem biểu thức và index expression. |
| Ép kiểu/hàm trên cột | `CAST(customer_id AS text) = '42'`. | Kiểm tra `Index Cond` và kiểu tham số. |
| Cột đầu index ghép không được lọc | Index `(region, status)`, chỉ lọc `status`. | Xem leftmost prefix và thứ tự cột. |
| Truy vấn cần nhiều cột ngoài index | Index chỉ có `status`, cần nhiều cột heap. | Cân nhắc covering index nhưng tính chi phí ghi. |
| Cache/cost settings | Trang thường nằm trong cache hoặc random I/O được ước lượng đắt. | Đọc cost model, không ép kế hoạch theo cảm tính. |
| Điều kiện phức tạp hoặc OR | Nhiều nhánh `OR`. | Optimizer có thể chọn bitmap, union hoặc seq scan. |
| Parameterized plan | Giá trị tham số có phân bố khác nhau. | Kiểm tra custom/generic plan và cơ chế DBMS. |

### 10.1. Hàm trên cột có thể khiến index thường không phù hợp

Nếu có index B-tree trên `email`:

```sql
CREATE INDEX idx_users_email ON users(email);

SELECT *
FROM users
WHERE LOWER(email) = 'lan@example.test';
```

Index trên giá trị gốc `email` không nhất thiết hỗ trợ hiệu quả biểu thức `LOWER(email)`. Với PostgreSQL, có thể tạo expression index:

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));
```

Tên bảng `users` là ví dụ riêng; cần tạo bảng/cột tương ứng trước khi chạy. Ngoài ra, collation, hàm và kiểu so sánh ảnh hưởng khả năng sử dụng index.

### 10.2. Ép kiểu ngầm và kiểu tham số

Truy vấn:

```sql
SELECT *
FROM orders_demo
WHERE customer_id = '42';
```

có thể được DBMS ép kiểu literal sang kiểu số. Nhưng nếu ứng dụng ép **cột** thành text hoặc dùng hàm không tương thích với index, đường truy cập có thể thay đổi. Dùng kiểu tham số phù hợp với kiểu cột và đọc kế hoạch thực thi thay vì suy đoán từ câu SQL.

### 10.3. OR và nhiều index

PostgreSQL có thể kết hợp nhiều index qua bitmap operations:

```sql
SELECT order_id
FROM orders_demo
WHERE customer_id = 42
   OR status = 'draft';
```

Nhưng nếu hợp của hai tập rất lớn, hoặc chi phí tạo bitmap và đọc heap cao, sequential scan vẫn có thể rẻ hơn. Không phải cứ có index trên cả hai cột là optimizer phải dùng cả hai.

## 11. Chỉ mục ghép và thứ tự cột

Index ghép `(region, ordered_at)` đã được tạo ở phần 2.2; đoạn dưới nhắc lại định nghĩa để tiện đọc, **không chạy lặp** nếu chỉ mục đã tồn tại:

```sql
CREATE INDEX idx_orders_demo_region_date
ON orders_demo(region, ordered_at);
```

Nó thường hỗ trợ tốt truy vấn lọc theo `region`, hoặc theo `region` rồi theo khoảng/thứ tự `ordered_at`:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE region = 'south'
  AND ordered_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00';
```

Nhưng truy vấn chỉ lọc `ordered_at` không nhất thiết tận dụng hiệu quả index ghép trên theo cách tương tự:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE ordered_at >= TIMESTAMPTZ '2026-06-01 00:00:00+00';
```

### 11.1. Leftmost prefix

Với B-tree ghép `(a, b, c)`, index thường hỗ trợ điều kiện bắt đầu từ cột bên trái như:

- `a = ...`
- `a = ... AND b = ...`
- `a = ... AND b = ... AND c = ...`
- `a = ...` kèm một số điều kiện range trên cột tiếp theo.

Chỉ lọc `b` hoặc `c` mà không ràng buộc cột bên trái có thể không tận dụng được đường tìm kiếm hiệu quả như mong đợi. Chi tiết tối ưu phụ thuộc DBMS, phiên bản và loại index.

### 11.2. Thứ tự cột phải dựa trên workload

Không có quy tắc đơn giản “cột có selectivity cao nhất luôn đứng đầu”. Cần xét:

- Các tổ hợp điều kiện thường xuất hiện.
- Điều kiện bằng hay range.
- `ORDER BY`/`GROUP BY` cần hỗ trợ.
- Số hàng và phân bố dữ liệu.
- Khả năng index-only/covering.
- Chi phí ghi và dung lượng index.

Index ghép được thiết kế cho truy vấn cụ thể, không phải chỉ sắp cột theo một con số NDV.

## 12. Partial index và điều kiện chọn lọc

Nếu ứng dụng thường truy vấn một tập con nhỏ, có thể cân nhắc **partial index** trong PostgreSQL:

```sql
CREATE INDEX idx_orders_demo_open
ON orders_demo(ordered_at)
WHERE status = 'draft';
```

Index này chỉ chứa các hàng thỏa `status = 'draft'`, nhỏ hơn index trên toàn bộ bảng nếu draft hiếm. Truy vấn phù hợp:

```sql
SELECT order_id, ordered_at
FROM orders_demo
WHERE status = 'draft'
  AND ordered_at >= TIMESTAMPTZ '2026-10-01 00:00:00+00';
```

Optimizer chỉ dùng partial index khi có thể chứng minh điều kiện truy vấn thỏa predicate của index. Nếu ứng dụng dùng tham số tổng quát hoặc biểu thức khác cách viết, việc chứng minh có thể bị hạn chế.

**Partial index không phải giải pháp cho mọi điều kiện.** Nếu hầu hết hàng thỏa predicate, index vẫn lớn; nếu điều kiện truy vấn không tương thích, index có thể không được dùng.

## 13. Đọc kế hoạch một cách khoa học

Một quy trình điều tra có thể làm theo các bước:

1. Xác định truy vấn thực tế và tham số thường gặp.
2. Kiểm tra số hàng, phân bố và NULL bằng truy vấn tổng hợp.
3. Xem index hiện có và cột/thứ tự/predicate của chúng.
4. Chạy `EXPLAIN` để đọc kế hoạch ước lượng.
5. Trên môi trường an toàn, chạy `EXPLAIN (ANALYZE, BUFFERS)` để so ước lượng với thực tế.
6. Tìm node có estimated rows lệch nhiều, số buffer đọc cao hoặc thời gian lớn.
7. Kiểm tra statistics, biểu thức điều kiện, join order và index phù hợp.
8. Chỉ thay đổi một yếu tố, chạy lại cùng workload và so sánh.

### 13.1. Estimated rows và actual rows lệch nhau

Ví dụ:

```text
Index Scan ... (rows=10)
             (actual rows=30000 loops=1)
```

Nếu estimated rows là 10 nhưng actual rows là 30.000, optimizer đã đánh giá thấp số hàng tới 3.000 lần trong ví dụ minh họa. Điều này có thể khiến nó chọn index scan dù một chiến lược khác có thể tốt hơn.

Hãy kiểm tra:

- Thống kê đã được cập nhật chưa?
- Cột có phân bố lệch hay giá trị MCV không?
- Có tương quan giữa các điều kiện không?
- Điều kiện có hàm, ép kiểu hoặc collation đặc biệt không?
- Có parameterized query với giá trị rất khác nhau không?

### 13.2. So sánh kế hoạch trước/sau khi ANALYZE

```sql
EXPLAIN
SELECT *
FROM orders_demo
WHERE customer_id = 42;

ANALYZE orders_demo;

EXPLAIN
SELECT *
FROM orders_demo
WHERE customer_id = 42;
```

Nếu ước lượng thay đổi đáng kể, thống kê có ảnh hưởng tới quyết định. Nhưng kế hoạch thay đổi không tự chứng minh hiệu năng thực tế tốt hơn; cần đo execution time và buffer/I/O trong điều kiện so sánh công bằng.

### 13.3. Không ép index scan để “chứng minh” index hữu ích

Trong PostgreSQL có các thiết lập planner như `enable_seqscan`, nhưng tắt sequential scan không phải giải pháp tối ưu thường trực. Nó chỉ hữu ích trong một số thí nghiệm chẩn đoán có kiểm soát để hiểu kế hoạch thay thế.

Nếu ép optimizer dùng index, bạn có thể khiến truy vấn chậm hơn trên dữ liệu thực. Sửa thống kê, điều kiện, index hoặc mô hình dữ liệu thường là hướng bền vững hơn.

## 14. So sánh nhanh giữa các DBMS

| DBMS | Thống kê/ước lượng | Công cụ đọc kế hoạch | Ghi chú |
| --- | --- | --- | --- |
| PostgreSQL | `pg_statistic`, `pg_stats`, `ANALYZE`, extended statistics | `EXPLAIN`, `EXPLAIN ANALYZE`, `BUFFERS` | Có MCV, histogram, correlation và extended statistics theo phiên bản. |
| MySQL/InnoDB | Persistent optimizer statistics, histograms, `ANALYZE TABLE` | `EXPLAIN`, `EXPLAIN ANALYZE` ở phiên bản hỗ trợ | InnoDB persistent stats và histograms có quy tắc riêng. |
| SQL Server | Statistics objects, histogram, density information, auto statistics | Actual/estimated execution plan, `SET STATISTICS IO/TIME` | Histogram chủ yếu mô tả cột đầu của statistics object; có cơ chế auto update và sampling. |
| SQLite | Thống kê planner trong `sqlite_stat1`, và `sqlite_stat4` nếu được build/cấu hình hỗ trợ | `EXPLAIN QUERY PLAN` | `ANALYZE` thu thập thông tin planner; lựa chọn plan chịu ảnh hưởng phiên bản và compile options. |

### 14.1. MySQL/InnoDB

MySQL có thể dùng:

```sql
ANALYZE TABLE orders;
EXPLAIN SELECT * FROM orders WHERE status = 'draft';
```

Tên bảng ở đây là ví dụ riêng cho một schema MySQL có bảng `orders`. MySQL hỗ trợ histogram cho một số loại thống kê/cột, với cú pháp quản lý histogram theo phiên bản. InnoDB có persistent statistics và cơ chế ước lượng riêng; không suy ra mọi quyết định từ PostgreSQL `pg_stats`.

### 14.2. SQL Server

SQL Server quản lý statistics objects; có thể xem thông tin bằng các view/hàm như `sys.stats`, `sys.stats_columns`, `DBCC SHOW_STATISTICS` (cần quyền phù hợp). Histogram thường mô tả phân bố của cột đầu trong statistics object, vì vậy thứ tự cột và thống kê bổ sung có ý nghĩa.

Actual execution plan giúp so sánh số hàng ước lượng với thực tế. `SET STATISTICS IO, TIME ON` cung cấp số liệu đọc và thời gian theo cách của SQL Server.

### 14.3. SQLite

SQLite có thể dùng:

```sql
ANALYZE;
EXPLAIN QUERY PLAN
SELECT order_id
FROM orders
WHERE status = 'draft';
```

SQLite không có optimizer statistics và execution plan giống PostgreSQL. `EXPLAIN QUERY PLAN` thường cho biết scan/search và index được chọn, nhưng không phải một báo cáo runtime actual rows/cost tương đương `EXPLAIN ANALYZE` của PostgreSQL.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có index thì DBMS luôn phải dùng index.” | Optimizer chọn kế hoạch có chi phí ước lượng thấp hơn; Seq Scan có thể tốt hơn. |
| “Selectivity càng lớn thì càng tốt cho index.” | Trong bài, selectivity là tỷ lệ hàng khớp; tỷ lệ nhỏ thường lọc mạnh. |
| “NDV cao bảo đảm điều kiện bằng chỉ trả ít hàng.” | Phân bố có thể lệch; một giá trị vẫn có thể rất phổ biến. |
| “Index scan luôn ít I/O hơn sequential scan.” | Index scan có thể đọc rất nhiều trang heap rải rác. |
| “Bảng lớn thì luôn phải dùng index.” | Nếu truy vấn lấy phần lớn bảng, sequential scan có thể hiệu quả hơn. |
| “Estimated rows là số hàng thật.” | Đây là ước lượng từ statistics; actual rows chỉ có khi thực thi/đo. |
| “ANALYZE tạo index.” | ANALYZE thu thập thống kê; CREATE INDEX tạo cấu trúc chỉ mục. |
| “Statistics chính xác tuyệt đối.” | Thường là mẫu/tóm tắt; skew và tương quan phức tạp vẫn có thể gây sai số. |
| “Index ghép `(a,b)` tối ưu mọi truy vấn dùng b.” | Leftmost prefix có ý nghĩa; chỉ lọc b có thể không tận dụng index như mong đợi. |
| “Index covering luôn loại bỏ heap access.” | PostgreSQL Index Only Scan còn phụ thuộc visibility map. |
| “Tăng statistics target luôn tốt.” | Có chi phí thu thập/lưu trữ; chỉ tăng có mục tiêu cho cột cần thiết. |
| “Hit ratio cao nghĩa mọi truy vấn đều nhanh.” | Một truy vấn quan trọng vẫn có thể miss nhiều hoặc bị CPU/lock/network giới hạn. |
| “Ép planner dùng index là tối ưu.” | Ép kế hoạch có thể làm hiệu năng kém hơn; cần sửa nguyên nhân ước lượng/thiết kế. |
| “EXPLAIN ANALYZE chỉ đọc, không tác động dữ liệu.” | Nó thực thi truy vấn; DML và hàm có side effect cần được xử lý an toàn. |

## 16. Bài tập vận dụng có lời giải

Các bài tập dùng mô hình `orders_demo` ở phần 2 và cú pháp PostgreSQL, trừ khi nêu khác.

### Bài 1 — Tính selectivity

Một bảng có 200.000 hàng. Điều kiện `status = 'draft'` trả 2.000 hàng. Tính selectivity theo quy ước của bài.

**Đáp án:**

\[
\frac{2.000}{200.000}=0,01=1\%
\]

Điều kiện giữ lại 1% số hàng, nên lọc tương đối mạnh.

### Bài 2 — NDV và phân bố lệch

`customer_id` có 50.000 giá trị phân biệt, nhưng khách 42 có 30.000 đơn trong tổng 100.000. Vì sao không thể ước lượng mọi `customer_id = x` như nhau?

**Đáp án:** Phân bố bị lệch (skew). Một giá trị chiếm 30% dữ liệu; NDV trung bình không mô tả được tần suất riêng của giá trị phổ biến. MCV có thể giúp optimizer ước lượng tốt hơn.

### Bài 3 — Có index nhưng Seq Scan

Index tồn tại trên `status`; truy vấn lọc `status = 'confirmed'` và 88% hàng khớp. Vì sao Seq Scan có thể hợp lý?

**Đáp án:** Index scan phải đọc index rồi truy cập nhiều trang heap, có thể rải rác. Sequential scan đọc các trang bảng tuần tự, có thể ít tốn chi phí hơn khi phần lớn bảng cần trả về.

### Bài 4 — Điều kiện lọc mạnh

Trong bảng 100.000 đơn, truy vấn theo khóa chính `order_id = 50001` thường có cơ hội dùng index tốt hơn truy vấn `status = 'confirmed'` vì sao?

**Đáp án:** Khóa chính xác định tối đa một hàng; cardinality rất nhỏ, nên index có thể định vị hàng mà không phải đọc phần lớn bảng.

### Bài 5 — Statistics cũ

Sau một đợt cập nhật, 95% đơn chuyển sang `confirmed`, nhưng thống kê vẫn mô tả phân bố cũ. Nên kiểm tra/thực hiện gì trước khi tạo index mới?

**Đáp án:** Kiểm tra phân bố thực tế và kế hoạch; chạy `ANALYZE` thích hợp, so sánh estimated với actual rows. Chỉ xem xét index sau khi xác định truy vấn vẫn cần đường truy cập khác.

### Bài 6 — Histogram

Optimizer cần ước lượng `total_amount BETWEEN 1000 AND 5000`. Loại thống kê nào có thể giúp mô tả phân bố trong miền số?

**Đáp án:** Histogram. Nó tóm tắt tần suất theo các khoảng, giúp ước lượng điều kiện range.

### Bài 7 — MCV

Vì sao MCV có ích với `customer_id = 42` trong bộ dữ liệu thực hành?

**Đáp án:** Khách 42 xuất hiện vượt trội so với các khách khác. MCV lưu giá trị phổ biến và tần suất, giúp tránh giả định phân bố đồng đều.

### Bài 8 — Đọc estimated và actual

`EXPLAIN ANALYZE` cho `rows=10` nhưng `actual rows=30000`. Điều này gợi ý điều gì?

**Đáp án:** Optimizer ước lượng thấp cardinality đáng kể. Cần kiểm tra statistics, skew, tương quan, điều kiện và tham số; sai số có thể dẫn đến lựa chọn kế hoạch kém.

### Bài 9 — Index ghép

Index `(region, ordered_at)` có hỗ trợ truy vấn lọc `region = 'south'` và `ordered_at >= ...` không?

**Đáp án:** Có thể hỗ trợ vì truy vấn dùng cột đầu và điều kiện range trên cột tiếp theo. Quyết định cuối cùng vẫn tùy cost và statistics.

### Bài 10 — Leftmost prefix

Index `(region, ordered_at)` có nhất thiết tối ưu truy vấn chỉ lọc `ordered_at` không?

**Đáp án:** Không. B-tree ghép thường có lợi thế khi điều kiện bắt đầu từ cột bên trái. Chỉ lọc cột thứ hai không tận dụng đường tìm kiếm tương đương.

### Bài 11 — Index-only scan

Index chứa mọi cột được SELECT trong PostgreSQL. Có chắc không cần đọc heap không?

**Đáp án:** Không. Index Only Scan còn phụ thuộc visibility map và trạng thái all-visible của trang; có thể vẫn cần heap fetch.

### Bài 12 — Hàm trên cột

Có index thường trên `email`, nhưng truy vấn dùng `LOWER(email) = ...`. Cách nào có thể hỗ trợ?

**Đáp án:** Với PostgreSQL, cân nhắc expression index `CREATE INDEX ... ON users (LOWER(email))`, sau khi xác minh collation, biểu thức và workload.

### Bài 13 — Partial index

Chỉ 1% hàng có `status = 'draft'` và ứng dụng thường tìm draft theo ngày. Partial index nào có thể phù hợp?

**Đáp án:**

```sql
CREATE INDEX idx_orders_draft_date
ON orders_demo(ordered_at)
WHERE status = 'draft';
```

Truy vấn phải có điều kiện tương thích để optimizer chứng minh có thể dùng partial index.

### Bài 14 — EXPLAIN ANALYZE với DML

Có thể chạy `EXPLAIN ANALYZE UPDATE ...` trên production chỉ để xem thời gian rồi bỏ kết quả không?

**Đáp án:** Không nên. `EXPLAIN ANALYZE` thực thi câu lệnh; UPDATE có thể sửa dữ liệu, kích hoạt trigger và side effect. Chỉ thử trong môi trường an toàn hoặc transaction có rollback phù hợp, sau khi đánh giá tác động.

### Bài 15 — Chẩn đoán có index nhưng truy vấn chậm

Một truy vấn lọc `customer_id = 42` có index nhưng chậm. Hãy nêu ít nhất năm điều cần kiểm tra.

**Đáp án gợi ý:** (1) Số hàng thật và selectivity của khách 42; (2) estimated rows so với actual rows; (3) thống kê/MCV và thời điểm ANALYZE; (4) kế hoạch Index/Bitmap/Seq Scan và buffers; (5) heap pages phân tán/correlation; (6) cột cần trả có làm heap fetch nhiều không; (7) cache/I/O latency; (8) điều kiện có ép kiểu/hàm không; (9) concurrency/lock/CPU/network; (10) index ghép/covering có phù hợp workload và chi phí ghi không.

## 17. Checklist khi xem xét index và kế hoạch thực thi

Trước khi kết luận “thiếu index”:

1. **Xác định truy vấn và workload thật:** tham số phổ biến, tần suất, độ trễ và số hàng trả.
2. **Đo phân bố:** selectivity, cardinality, NDV, NULL, MCV và skew.
3. **Kiểm tra thống kê:** thời điểm ANALYZE, autoanalyze, statistics target và extended statistics.
4. **Đọc kế hoạch:** node type, estimated rows, actual rows, buffers, filter/index condition.
5. **Xem cấu trúc index:** loại index, thứ tự cột, predicate, expression, INCLUDE và tính tương thích với điều kiện.
6. **Ước lượng trang cần đọc:** heap/index pages, mức phân tán và khả năng cache.
7. **Xem toàn bộ chi phí:** CPU, sort, join, lock, I/O, network và bộ nhớ.
8. **Thử nghiệm có kiểm soát:** thay một yếu tố, chạy workload đại diện và so sánh latency/buffers.
9. **Đánh giá chi phí ghi:** dung lượng index, write amplification và công việc bảo trì.
10. **Không ép kế hoạch chỉ vì tên node:** Seq Scan có thể là lựa chọn đúng.

## Ghi nhớ

**Index là một phương án truy cập, không phải mệnh lệnh optimizer phải tuân theo.** Nếu điều kiện lọc chỉ trả một vài hàng, index thường có lợi. Nếu điều kiện giữ lại phần lớn bảng, bảng nhỏ hoặc các hàng khớp rải trên nhiều trang, sequential scan có thể rẻ hơn.

Optimizer dựa vào **thống kê và mô hình chi phí** để ước lượng cardinality, số trang cần đọc và chi phí CPU/I/O. MCV, histogram, NDV, NULL fraction, correlation và extended statistics giúp mô tả dữ liệu; `ANALYZE` giữ các thống kê phù hợp với trạng thái thực tế. Khi ước lượng sai, kế hoạch có thể không phù hợp dù index đã tồn tại.

Muốn điều tra đúng, hãy so sánh **estimated rows với actual rows**, xem buffers/I/O và hiểu truy vấn cần những cột nào. Chỉ tạo hoặc đổi index khi số liệu chứng minh đường truy cập hiện tại chưa phù hợp với workload; một kế hoạch quét bảng đôi khi chính là kế hoạch tốt nhất.
