# Chỉ mục đơn cột và nhiều cột

> **Chương:** Chỉ mục  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao cần chỉ mục?

Một bảng đơn hàng có thể chứa vài triệu hoặc vài trăm triệu hàng. Ứng dụng thường cần tìm một đơn theo mã, liệt kê đơn của một khách hàng, lọc đơn theo trạng thái và ngày tạo, hoặc hiển thị các đơn mới nhất. Nếu DBMS phải đọc tuần tự toàn bộ bảng cho mọi truy vấn, chi phí I/O và CPU có thể tăng theo kích thước dữ liệu.

**Chỉ mục (index)** là một cấu trúc dữ liệu bổ sung giúp DBMS tìm hoặc sắp xếp các hàng hiệu quả hơn cho những mẫu truy cập nhất định. Có thể hình dung chỉ mục giống mục lục của một cuốn sách: thay vì đọc mọi trang để tìm một chủ đề, ta tra mục lục để biết nơi cần mở.

Một chỉ mục thường lưu:
- Giá trị của một hoặc nhiều cột (hoặc biểu thức).
- Thông tin định vị hàng tương ứng, hay dữ liệu cần thiết để truy cập hàng.
- Cấu trúc tổ chức giúp tìm kiếm, sắp xếp hoặc lọc nhanh hơn.

Chỉ mục **không phải bản sao đầy đủ của bảng** trong mọi trường hợp, cũng không tự động làm mọi truy vấn nhanh hơn. Nó tiêu tốn dung lượng và làm tăng chi phí ghi vì DBMS phải duy trì chỉ mục khi dữ liệu thay đổi.

Bài học tập trung vào hai dạng cơ bản:

1. **Chỉ mục đơn cột (single-column index):** chỉ mục xây trên một cột.
2. **Chỉ mục nhiều cột (multicolumn/composite index):** chỉ mục xây trên hai hoặc nhiều cột theo một thứ tự xác định.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò và chi phí của chỉ mục.
2. Tạo và đọc chỉ mục đơn cột trong PostgreSQL.
3. Giải thích chỉ mục hợp thành và vì sao thứ tự cột quan trọng.
4. Áp dụng quy tắc tiền tố trái cho các truy vấn phổ biến.
5. Phân tích điều kiện bằng, điều kiện khoảng, lọc và sắp xếp trong cùng truy vấn.
6. Phân biệt chỉ mục thường, chỉ mục duy nhất, chỉ mục bao phủ, chỉ mục một phần và chỉ mục biểu thức.
7. Hiểu vì sao DBMS đôi khi chọn quét toàn bảng dù đã có index.
8. Đánh giá hiệu quả bằng `EXPLAIN`, `EXPLAIN ANALYZE` và workload thực tế.
9. Chọn số lượng, thứ tự và loại chỉ mục dựa trên truy vấn thường gặp.
10. Tránh tạo chỉ mục trùng lặp hoặc làm chậm hệ thống ghi.

## 2. Bộ dữ liệu mẫu

Các ví dụ dùng PostgreSQL. Cú pháp tạo index cơ bản cũng tồn tại ở nhiều DBMS, nhưng tùy chọn như `INCLUDE`, partial index, expression index và cách xem kế hoạch thực thi có thể khác nhau.

Tạo bảng đơn hàng:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(16) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    shipping_region VARCHAR(30) NOT NULL
);
```

Một số dữ liệu minh họa:

```sql
INSERT INTO sales_orders
    (customer_id, status, created_at, total_amount, shipping_region)
VALUES
    (10, 'PAID',     TIMESTAMPTZ '2026-12-01 09:00:00+07', 350000, 'HCM'),
    (10, 'PENDING',  TIMESTAMPTZ '2026-12-02 10:00:00+07', 120000, 'HCM'),
    (20, 'PAID',     TIMESTAMPTZ '2026-12-03 11:00:00+07',  80000, 'HN'),
    (30, 'CANCELED', TIMESTAMPTZ '2026-12-04 12:00:00+07', 220000, 'DN'),
    (10, 'PAID',     TIMESTAMPTZ '2026-12-05 13:00:00+07', 510000, 'HCM');
```

Trong hệ thống thực tế, bảng có thể lớn hơn rất nhiều. Chúng ta quan tâm đến những truy vấn như:

```sql
-- Tìm một đơn theo khóa chính.
SELECT *
FROM sales_orders
WHERE order_id = 1001;

-- Lấy tất cả đơn của một khách.
SELECT *
FROM sales_orders
WHERE customer_id = 10;

-- Lấy đơn PAID của khách trong một khoảng thời gian.
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at DESC;
```

Trước khi tạo index, hãy xác định **truy vấn nào thực sự quan trọng**, số hàng cần trả về, tần suất chạy và yêu cầu độ trễ. Không nên tạo chỉ mục chỉ vì một cột “có vẻ quan trọng”.

## 3. Cách DBMS tìm dữ liệu khi chưa có chỉ mục

Nếu truy vấn không có chỉ mục phù hợp, DBMS có thể dùng **quét tuần tự (sequential scan/table scan)**: đọc các page của bảng, kiểm tra từng hàng với điều kiện lọc và giữ những hàng phù hợp.

Ví dụ:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

Nếu bảng có 10 triệu hàng, một sequential scan có thể phải xem xét rất nhiều hàng để tìm các đơn của khách 10. Chi phí phụ thuộc kích thước bảng, cache, tốc độ storage, độ chọn lọc và kế hoạch thực thi.

### 3.1. Quét toàn bảng không phải lúc nào cũng xấu

Nếu truy vấn cần 70% số hàng hoặc đọc hầu hết các cột, đọc tuần tự các page có thể rẻ hơn:
- Đọc index để tìm nhiều vị trí rời rạc.
- Sau đó truy cập nhiều heap page.
- Trả chi phí random I/O và xử lý index.

Vì vậy, sequential scan là một lựa chọn hợp lệ của optimizer, không phải dấu hiệu DBMS “không biết dùng index”.

### 3.2. Chỉ mục tạo đường truy cập khác

Với B-tree index trên `customer_id`, DBMS có thể:
1. Tìm giá trị 10 trong cấu trúc B-tree.
2. Xác định các mục index khớp.
3. Lấy vị trí hàng tương ứng.
4. Đọc các hàng cần trả về từ heap, trừ khi có thể dùng index-only scan.

Nếu khách 10 chỉ có một tỷ lệ nhỏ trong bảng, đường truy cập này thường có lợi.

## 4. Chỉ mục B-tree đơn cột

B-tree là loại index phổ biến cho các điều kiện so sánh và sắp xếp. Trong PostgreSQL, khi tạo index thông thường mà không chỉ định loại, mặc định là B-tree.

Tạo index trên `customer_id`:

```sql
CREATE INDEX idx_sales_orders_customer_id
ON sales_orders (customer_id);
```

Sau đó truy vấn:

```sql
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

Optimizer có thể cân nhắc index scan hoặc bitmap scan thay cho sequential scan.

### 4.1. Những điều kiện B-tree thường hỗ trợ

B-tree có thể hỗ trợ:
- Bằng: `=`.
- So sánh nhỏ hơn/lớn hơn: `<`, `<=`, `>`, `>=`.
- Điều kiện khoảng: `BETWEEN` hoặc hai cận.
- Một số mẫu tìm tiền tố văn bản tùy collation/operator class.
- Sắp xếp theo thứ tự của khóa index.
- Tìm giá trị đầu/cuối như `MIN`/`MAX` trong một số kế hoạch.

Ví dụ:

```sql
SELECT *
FROM sales_orders
WHERE customer_id >= 10
  AND customer_id < 30;
```

hoặc:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE customer_id = 10
ORDER BY customer_id;
```

Khả năng sử dụng index còn phụ thuộc kiểu dữ liệu, toán tử, collation, biểu thức truy vấn và thống kê.

### 4.2. Chỉ mục không tự động bao gồm mọi cột của bảng

Index trên `customer_id` không lưu tất cả cột `status`, `created_at`, `total_amount`, ... như một bản sao đầy đủ của hàng.

Vì vậy, với:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

DBMS có thể dùng index để tìm vị trí, rồi đọc heap để lấy các cột còn lại. Nếu cần nhiều cột và nhiều hàng, số lần truy cập heap có thể khiến sequential scan rẻ hơn.

### 4.3. Tạo chỉ mục đơn cho ngày tạo

```sql
CREATE INDEX idx_sales_orders_created_at
ON sales_orders (created_at);
```

Chỉ mục này có thể hỗ trợ truy vấn lọc theo khoảng thời gian:

```sql
SELECT order_id, customer_id, total_amount
FROM sales_orders
WHERE created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07';
```

Dùng khoảng nửa mở `[đầu, cuối)` thường giúp biểu đạt rõ ranh giới tháng và tránh sai sót phần mili giây ở cuối ngày/tháng.

## 5. Chỉ mục nhiều cột là gì?

**Chỉ mục nhiều cột** được xây trên hai hoặc nhiều cột theo một thứ tự cụ thể.

Ví dụ:

```sql
CREATE INDEX idx_orders_customer_status
ON sales_orders (customer_id, status);
```

Index này có khóa hợp thành theo thứ tự:
1. `customer_id`.
2. `status`.

Có thể hình dung các mục index được sắp xếp trước theo `customer_id`; trong mỗi nhóm khách hàng, chúng tiếp tục được sắp xếp theo `status`.

```text
(customer_id, status)
(10, PAID)
(10, PENDING)
(20, PAID)
(30, CANCELED)
...
```

Đây là minh họa thứ tự logic, không phải bản in cấu trúc page vật lý.

### 5.1. Truy vấn khớp cả hai cột

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

Index `(customer_id, status)` phù hợp vì truy vấn có điều kiện trên cả hai cột. DBMS có thể tìm vùng index tương ứng với cặp `(10, 'PAID')`.

### 5.2. Truy vấn chỉ lọc cột đầu

```sql
SELECT order_id, status
FROM sales_orders
WHERE customer_id = 10;
```

Index hợp thành trên `(customer_id, status)` cũng có thể hỗ trợ truy vấn này vì `customer_id` là cột đứng đầu.

### 5.3. Truy vấn chỉ lọc cột thứ hai

```sql
SELECT order_id, customer_id
FROM sales_orders
WHERE status = 'PAID';
```

Trong B-tree thông thường, index `(customer_id, status)` thường **không phải lựa chọn hiệu quả** cho truy vấn chỉ lọc `status`, vì các giá trị `status` không tạo thành một vùng liên tục toàn cục khi được nhóm sau `customer_id`.

Có thể cần index đơn trên `status`, một index khác có `status` đứng đầu, hoặc một chiến lược khác. Tuy nhiên, quyết định phụ thuộc phân bố dữ liệu và kế hoạch thực thi; không phải cứ thiếu tiền tố là DBMS tuyệt đối không thể dùng index dưới mọi hoàn cảnh.

## 6. Quy tắc tiền tố trái (leftmost prefix)

Với B-tree index:

```sql
CREATE INDEX idx_orders_customer_status_date
ON sales_orders (customer_id, status, created_at);
```

thứ tự khóa là:
1. `customer_id`
2. `status`
3. `created_at`

Các truy vấn có thể khai thác những tiền tố bắt đầu từ cột đầu:

| Điều kiện truy vấn | Khả năng khai thác index |
|---|---|
| `customer_id = ?` | Có, dùng tiền tố cột 1 |
| `customer_id = ? AND status = ?` | Có, dùng tiền tố cột 1–2 |
| `customer_id = ? AND status = ? AND created_at >= ?` | Có, dùng cả ba cột |
| `customer_id = ? AND created_at >= ?` | Có thể dùng cột 1; cột 3 có thể không giới hạn vùng tìm kiếm hiệu quả do bỏ cột 2 |
| `status = ?` | Thường không hiệu quả với index này |
| `created_at >= ?` | Thường không hiệu quả với index này |

**Tiền tố trái** nghĩa là cột đầu tiên phải tham gia để xác định vùng khóa liên tục; có thể tiếp tục sử dụng cột tiếp theo khi các cột trước đã được xác định thích hợp.

Một số phiên bản DBMS có thêm tối ưu như skip scan hoặc chiến lược đặc thù. Không nên lấy một bảng quy tắc đơn giản rồi suy ra optimizer của mọi phiên bản có hành vi giống nhau. Với thiết kế cơ bản, hãy ưu tiên tạo thứ tự index phù hợp các điều kiện truy vấn thường gặp.

### 6.1. Bỏ qua một cột giữa

Với index `(customer_id, status, created_at)`, truy vấn:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07';
```

DBMS có thể tìm theo tiền tố `customer_id = 10`, nhưng do không có điều kiện `status`, giá trị `created_at` không tạo một đoạn liên tục duy nhất trong thứ tự index cho mọi trạng thái. Nó có thể phải kiểm tra thêm nhiều mục index.

Nếu mẫu truy vấn này phổ biến, index `(customer_id, created_at)` có thể phù hợp hơn.

### 6.2. Một index ba cột không tương đương mọi index đơn

Index `(customer_id, status, created_at)` không tự thay thế hoàn hảo cho:
- `(status)`
- `(created_at)\)
- `(status, created_at)\)

Nó có thể hỗ trợ một số truy vấn tiền tố, nhưng không có cùng thứ tự toàn cục hoặc khả năng truy cập cho các mẫu khác.

Không nên tạo nhiều index ngay lập tức; hãy lập danh sách truy vấn và xác định index nào thực sự cần thiết.

## 7. Chọn thứ tự cột trong chỉ mục nhiều cột

Thứ tự cột quyết định:
- Những truy vấn nào có thể dùng tiền tố index.
- Cách các giá trị được sắp xếp.
- Khả năng đáp ứng `ORDER BY`.
- Phần nào của điều kiện có thể thu hẹp phạm vi tìm kiếm.
- Khả năng tái sử dụng index cho nhiều mẫu truy vấn.

Giả sử workload chính có hai truy vấn:

```sql
-- Truy vấn A: đơn của một khách theo trạng thái.
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';

-- Truy vấn B: mọi đơn PAID trên toàn hệ thống.
SELECT *
FROM sales_orders
WHERE status = 'PAID';
```

Có hai lựa chọn:

```sql
CREATE INDEX idx_customer_status
ON sales_orders (customer_id, status);

CREATE INDEX idx_status_customer
ON sales_orders (status, customer_id);
```

- `(customer_id, status)` phù hợp với truy vấn A và các truy vấn bắt đầu từ khách hàng.
- `(status, customer_id)` phù hợp với truy vấn B và các truy vấn bắt đầu từ trạng thái.

### 7.1. Cột có độ chọn lọc cao

**Độ chọn lọc (selectivity)** mô tả mức độ một điều kiện thu hẹp tập dữ liệu. Một cột có nhiều giá trị phân biệt và điều kiện lọc thường trả ít hàng có thể có độ chọn lọc cao.

Ví dụ:
- `order_id` gần như duy nhất.
- `customer_id` có thể có hàng nghìn hoặc hàng triệu giá trị.
- `status` có thể chỉ có vài giá trị.

Một quy tắc kinh nghiệm là cân nhắc cột chọn lọc cao đứng trước. Nhưng **không phải luật tuyệt đối**. Với B-tree composite, nếu các điều kiện đều là equality, cả hai cột có thể được dùng để định vị cặp khóa; thứ tự nên dựa trên các mẫu truy vấn tiền tố, sort order, range và tái sử dụng.

### 7.2. Equality thường đứng trước range

Một mẫu phổ biến:

```sql
WHERE customer_id = 10
  AND status = 'PAID'
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
```

Index phù hợp thường là:

```sql
CREATE INDEX idx_orders_customer_status_created
ON sales_orders (customer_id, status, created_at);
```

Hai cột đầu dùng điều kiện bằng; cột ngày dùng điều kiện khoảng. Với B-tree, các điều kiện bằng trên tiền tố giúp xác định nhóm khóa, sau đó range trên cột kế tiếp thu hẹp đoạn cần quét.

Nếu range xuất hiện ở cột giữa, các cột sau thường ít giúp thu hẹp phạm vi scan theo cùng cách, dù vẫn có thể được kiểm tra trong index hoặc dùng cho sắp xếp/đọc dữ liệu tùy kế hoạch.

### 7.3. Không chọn thứ tự chỉ dựa trên một truy vấn

Một index tối ưu cho truy vấn A có thể không giúp truy vấn B. Hãy thu thập workload:
- Truy vấn phổ biến nhất.
- Truy vấn chậm nhất.
- Truy vấn có yêu cầu latency nghiêm ngặt.
- Truy vấn lọc theo tiền tố nào.
- Truy vấn có ORDER BY/GROUP BY nào.
- Tỷ lệ đọc và ghi.

Mục tiêu là tập index nhỏ, hỗ trợ workload quan trọng với tổng chi phí chấp nhận được.

## 8. Chỉ mục nhiều cột kết hợp ORDER BY

B-tree index lưu khóa theo thứ tự, nên có thể hỗ trợ sắp xếp nếu thứ tự cột và chiều sắp xếp phù hợp.

Ví dụ truy vấn lấy các đơn mới nhất của một khách:

```sql
SELECT order_id, created_at, status
FROM sales_orders
WHERE customer_id = 10
ORDER BY created_at DESC
LIMIT 20;
```

Một index phù hợp:

```sql
CREATE INDEX idx_orders_customer_created_desc
ON sales_orders (customer_id, created_at DESC);
```

DBMS có thể:
1. Tìm nhóm `customer_id = 10`.
2. Duyệt các mục theo `created_at DESC`.
3. Dừng khi đủ 20 hàng nếu kế hoạch phù hợp.

### 8.1. ASC và DESC

B-tree PostgreSQL có thể được quét theo cả hai hướng. Index tăng dần có thể đáp ứng một số truy vấn sắp xếp giảm dần bằng cách quét ngược. Nhưng với nhiều cột, hướng sort hỗn hợp, NULLS FIRST/LAST và collation, thứ tự index cần được xem xét kỹ.

Ví dụ:

```sql
CREATE INDEX idx_orders_customer_date_amount
ON sales_orders (customer_id ASC, created_at DESC, total_amount ASC);
```

Có thể hỗ trợ thứ tự tương ứng hoặc thứ tự ngược toàn bộ trong các điều kiện phù hợp. Không phải mọi tổ hợp hướng sort đều được đáp ứng chỉ bằng cách quét ngược; cần đối chiếu ORDER BY với thứ tự index.

### 8.2. LIMIT và top-N query

Chỉ mục phù hợp cho `WHERE + ORDER BY + LIMIT` có thể giúp DBMS tìm 20 hàng đầu mà không phải sắp xếp toàn bộ các hàng phù hợp.

Nhưng nếu điều kiện lọc không chọn lọc hoặc cột sắp xếp không khớp index, engine có thể vẫn phải scan/sort nhiều dữ liệu. Kiểm tra kế hoạch thực tế.

## 9. Range scan và điều kiện lọc nhiều cột

Chỉ mục hợp thành thường hữu ích khi truy vấn kết hợp equality và range.

Ví dụ:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
ORDER BY created_at DESC;
```

Index:

```sql
CREATE INDEX idx_orders_customer_created
ON sales_orders (customer_id, created_at DESC);
```

DBMS có thể tìm vùng khóa bắt đầu bằng `customer_id = 10`, sau đó quét phần ngày trong khoảng phù hợp.

### 9.1. BETWEEN và khoảng thời gian

`BETWEEN` bao gồm cả hai đầu trong SQL. Với timestamp, điều kiện:

```sql
WHERE created_at BETWEEN
      TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND TIMESTAMPTZ '2026-12-31 23:59:59+07'
```

có thể bỏ sót các giá trị có phần giây nhỏ hơn nhưng lớn hơn 23:59:59. Tùy độ chính xác timestamp, khoảng nửa mở thường an toàn hơn:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2027-01-01 00:00:00+07'
```

Cách viết này cũng thuận lợi để kết hợp index trên `created_at`.

### 9.2. Tránh biến đổi cột index nếu không có expression index

Ví dụ:

```sql
-- Có thể khó tận dụng B-tree index thường trên created_at:
WHERE DATE(created_at) = DATE '2026-12-15'
```

Một cách viết giữ cột nguyên trạng trong điều kiện khoảng:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07'
```

Hoặc cân nhắc expression index nếu mẫu lọc theo biểu thức đó phổ biến và semantics timezone/cast đã rõ.

## 10. Chỉ mục đơn hay nhiều cột: chọn theo truy vấn

Giả sử có các truy vấn:

```sql
-- Q1
WHERE customer_id = 10

-- Q2
WHERE status = 'PAID'

-- Q3
WHERE customer_id = 10 AND status = 'PAID'

-- Q4
WHERE customer_id = 10 ORDER BY created_at DESC LIMIT 20
```

Một thiết kế có thể gồm:
- Index `(customer_id, status)` cho Q1 và Q3.
- Index `(status)` hoặc `(status, ...)` nếu Q2 quan trọng và có selectivity phù hợp.
- Index `(customer_id, created_at DESC)` cho Q4.

Không nhất thiết tạo tất cả. Nếu Q2 trả phần lớn bảng, sequential scan có thể rẻ hơn. Nếu Q1 hiếm hoặc đã được hỗ trợ bởi index khác, index bổ sung có thể không đáng chi phí.

### 10.1. Hai index đơn có thay được một index composite không?

Có thể tạo:

```sql
CREATE INDEX idx_orders_customer ON sales_orders(customer_id);
CREATE INDEX idx_orders_status ON sales_orders(status);
```

PostgreSQL có thể kết hợp nhiều index thông qua bitmap scan trong một số truy vấn:

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

Tuy nhiên:
- Kết hợp bitmap có chi phí riêng.
- Bitmap heap scan thường phải truy cập heap.
- Hai index đơn không cung cấp cùng thứ tự khóa với composite index.
- Chúng không nhất thiết hỗ trợ ORDER BY/limit theo cách composite index hỗ trợ.
- Cần duy trì hai index riêng thay vì một.

### 10.2. Composite index không luôn thay thế các index đơn

Index `(customer_id, status)` có thể hỗ trợ truy vấn bắt đầu từ `customer_id`, nhưng thường không thay index `status` cho truy vấn chỉ lọc theo status. Nếu ứng dụng cần nhiều mẫu truy vấn độc lập, có thể cần hơn một index.

Đánh đổi là dung lượng và chi phí ghi. Hãy quyết định dựa trên workload, không theo quy tắc “luôn tạo một index cho mỗi cột” hoặc “một composite index là đủ cho tất cả”.

## 11. Chỉ mục UNIQUE và ràng buộc duy nhất

Chỉ mục duy nhất (*unique index*) không chỉ giúp tìm kiếm mà còn bảo vệ không cho phép các khóa index trùng theo semantics của DBMS.

Ví dụ:

```sql
CREATE UNIQUE INDEX uq_customer_external_code
ON customers (external_code);
```

Nếu nghiệp vụ yêu cầu mỗi mã ngoài chỉ thuộc về một khách hàng, unique index giúp DBMS từ chối các giá trị trùng ngay cả khi hai transaction đồng thời cùng cố ghi.

Trong thiết kế quan hệ, có thể khai báo constraint:

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_external_code
UNIQUE (external_code);
```

PostgreSQL thường triển khai unique constraint bằng một unique index hỗ trợ nó. Constraint diễn đạt quy tắc toàn vẹn; index là cấu trúc thực thi tương ứng.

### 11.1. UNIQUE nhiều cột

Ví dụ một khách chỉ có một đăng ký cho mỗi khóa học trong một kỳ:

```sql
CREATE UNIQUE INDEX uq_enrollment_learner_course_term
ON enrollments (learner_id, course_id, term_code);
```

Cặp/tổ hợp ba giá trị phải duy nhất theo semantics của index. Đây là ví dụ composite unique index; nó vừa hỗ trợ truy vấn phù hợp vừa bảo vệ bất biến dữ liệu.

### 11.2. NULL và unique trong PostgreSQL

Theo mặc định, PostgreSQL cho phép nhiều hàng có NULL trong cột unique vì NULL không được xem là bằng một NULL khác trong semantics mặc định của unique constraint/index. PostgreSQL 15+ hỗ trợ tùy chọn `NULLS NOT DISTINCT` để coi các NULL là không phân biệt trong kiểm tra duy nhất.

Ví dụ:

```sql
CREATE UNIQUE INDEX uq_customer_optional_code
ON customers (optional_code)
NULLS NOT DISTINCT;
```

Chỉ dùng khi quy tắc nghiệp vụ thực sự muốn tối đa một hàng có NULL. Kiểm tra phiên bản DBMS trước khi sử dụng.

### 11.3. Unique constraint khác index tìm kiếm thông thường

Không nên tạo unique index chỉ vì nghĩ nó “nhanh hơn”. Nó áp đặt một quy tắc dữ liệu. Nếu dữ liệu được phép trùng, không được chọn unique. Nếu nghiệp vụ yêu cầu duy nhất, khai báo constraint giúp ý định schema rõ ràng hơn.

## 12. Chỉ mục bao phủ và INCLUDE trong PostgreSQL

Một truy vấn có thể lọc bằng một cột nhưng trả về một số cột khác. Index thông thường chỉ lưu khóa index và thông tin định vị hàng; DBMS có thể phải truy cập heap để lấy dữ liệu còn lại.

**Covering index** là index chứa đủ các cột cần cho một truy vấn, bao gồm cột khóa và các cột được lưu bổ sung.

PostgreSQL hỗ trợ `INCLUDE`:

```sql
CREATE INDEX idx_orders_customer_status_cover
ON sales_orders (customer_id, status)
INCLUDE (order_id, created_at, total_amount);
```

Truy vấn:

```sql
SELECT order_id, created_at, total_amount
FROM sales_orders
WHERE customer_id = 10
  AND status = 'PAID';
```

Các cột trong `INCLUDE` không tham gia thứ tự khóa tìm kiếm như các cột trước ngoặc. Chúng được lưu trong index để có thể cung cấp dữ liệu đầu ra.

### 12.1. Index-only scan

Nếu index chứa đủ cột truy vấn và điều kiện visibility cho phép, PostgreSQL có thể dùng **Index Only Scan**. Tuy nhiên, do MVCC, DBMS vẫn cần xác định tuple có hiển thị với snapshot hay không. Visibility map giúp bỏ qua truy cập heap đối với page đã được xác nhận all-visible.

Vì vậy, có covering index không bảo đảm 100% truy vấn sẽ không truy cập heap. Hãy kiểm tra `Heap Fetches` trong kế hoạch `EXPLAIN ANALYZE`.

### 12.2. INCLUDE không phải cột khóa

Với:

```sql
CREATE INDEX idx_orders_customer_created
ON sales_orders (customer_id, created_at)
INCLUDE (status, total_amount);
```

- `customer_id` và `created_at` quyết định thứ tự B-tree.
- `status` và `total_amount` được lưu để trả dữ liệu hoặc kiểm tra trong một số trường hợp.
- Không thể dùng `status` như một cột tiền tố tìm kiếm tương đương index `(customer_id, created_at, status)`.

Không đưa quá nhiều cột vào INCLUDE: index lớn hơn, tốn cache/storage và làm tăng chi phí cập nhật.

## 13. Partial index: chỉ mục trên một phần dữ liệu

**Partial index** chỉ lưu các hàng thỏa một predicate. Nó hữu ích khi một phần nhỏ của bảng thường xuyên được truy vấn.

Ví dụ hệ thống có rất nhiều đơn đã hoàn tất nhưng chỉ một tỷ lệ nhỏ đang chờ xử lý:

```sql
CREATE INDEX idx_orders_pending_created
ON sales_orders (created_at)
WHERE status = 'PENDING';
```

Truy vấn:

```sql
SELECT order_id, customer_id, created_at
FROM sales_orders
WHERE status = 'PENDING'
ORDER BY created_at;
```

Có thể khai thác partial index vì điều kiện truy vấn bao hàm predicate `status = 'PENDING'`.

### 13.1. Partial index nhỏ hơn nhưng có điều kiện sử dụng

Index chỉ chứa một phần hàng nên có thể:
- Nhỏ hơn index toàn bảng.
- Giảm chi phí bảo trì cho các hàng không thuộc predicate.
- Phù hợp queue công việc hoặc trạng thái hiếm.
- Hỗ trợ lọc/sắp xếp cho nhóm dữ liệu cụ thể.

Nhưng optimizer phải chứng minh điều kiện truy vấn phù hợp predicate. Một truy vấn không giới hạn trạng thái hoặc dùng biểu thức mà DBMS không chứng minh được tương đương có thể không dùng index.

### 13.2. Ví dụ partial unique index

Một người dùng chỉ được có một phiên đang hoạt động:

```sql
CREATE UNIQUE INDEX uq_one_active_session_per_user
ON user_sessions (user_id)
WHERE revoked_at IS NULL;
```

Đây vừa là partial index vừa là unique index. Nó áp dụng tính duy nhất cho tập phiên đang hoạt động theo predicate. Các phiên đã thu hồi không bị ràng buộc duy nhất bởi index này.

### 13.3. Predicate phải phản ánh đúng nghiệp vụ

Nếu trạng thái pending thay đổi thường xuyên, partial index vẫn phải thêm/xóa mục index khi hàng đi vào hoặc ra khỏi predicate. Partial index không làm việc chuyển trạng thái miễn phí; nó chỉ giảm tập mục được lưu.

## 14. Expression index: chỉ mục trên biểu thức

Nếu truy vấn thường xuyên tìm theo một biểu thức, index có thể được xây trên chính biểu thức đó.

Ví dụ tìm email không phân biệt chữ hoa/chữ thường:

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));
```

Truy vấn cần dùng biểu thức phù hợp:

```sql
SELECT user_id, email
FROM users
WHERE LOWER(email) = LOWER('User@example.com');
```

DBMS có thể dùng expression index để tìm kết quả theo giá trị đã tính.

### 14.1. Biểu thức và tính ổn định

PostgreSQL yêu cầu biểu thức index dùng các hàm/toán tử đáp ứng điều kiện volatility phù hợp (thường là IMMUTABLE). Không thể tùy tiện tạo index trên một biểu thức phụ thuộc thời gian hiện tại hoặc trạng thái thay đổi bên ngoài.

### 14.2. Expression index có chi phí bảo trì

Khi cột đầu vào thay đổi, DBMS phải tính lại giá trị biểu thức và cập nhật index. Vì vậy, chỉ nên tạo khi mẫu truy vấn có ích đủ lớn và biểu thức ổn định.

### 14.3. Không phải lúc nào cũng cần expression index

Có thể thay đổi cách truy vấn hoặc chuẩn hóa dữ liệu tùy ngữ nghĩa. Nhưng đừng tự lưu một bản sao giá trị đã biến đổi nếu không có quy tắc đồng bộ rõ. Expression index giúp DBMS quản lý giá trị dẫn xuất trong cấu trúc index.

## 15. Chỉ mục và JOIN

Index trên cột khóa ngoại thường có thể giúp truy vấn nối, nhưng khai báo FOREIGN KEY không có nghĩa mọi DBMS tự động tạo index phía tham chiếu.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
```

Truy vấn:

```sql
SELECT c.customer_name, o.order_id, o.created_at
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 10;
```

Index `orders(customer_id)` có thể hỗ trợ tìm đơn của khách 10. Index PK trên `customers.customer_id` hỗ trợ tra khách.

### 15.1. Có nên index mọi khóa ngoại?

Không có câu trả lời tuyệt đối. Cân nhắc:
- Có thường truy vấn từ bảng cha sang bảng con không?
- Có thường xóa/cập nhật hàng cha và cần kiểm tra hàng tham chiếu không?
- Bảng con lớn đến mức quét toàn bảng tốn kém không?
- Cột FK có selectivity phù hợp không?
- Chi phí ghi và storage của index là bao nhiêu?

Index trên FK thường hữu ích, nhưng cần đánh giá workload và DBMS. Với bảng con rất nhỏ, quét tuần tự có thể đủ nhanh.

## 16. Chỉ mục và ORDER BY / GROUP BY

Index có thể giúp truy vấn trả hàng theo thứ tự khóa hoặc giảm chi phí sắp xếp trong một số trường hợp.

Ví dụ:

```sql
CREATE INDEX idx_orders_customer_date
ON sales_orders (customer_id, created_at DESC);
```

Truy vấn:

```sql
SELECT order_id, created_at
FROM sales_orders
WHERE customer_id = 10
ORDER BY created_at DESC
LIMIT 20;
```

Index có thứ tự phù hợp với điều kiện và sort, nên có thể tránh sort riêng.

Với GROUP BY:

```sql
SELECT customer_id, COUNT(*)
FROM sales_orders
GROUP BY customer_id;
```

Index theo `customer_id` có thể hỗ trợ một số kế hoạch (chẳng hạn ordered/group aggregation) nhưng không bảo đảm optimizer sẽ chọn index. Sequential scan kết hợp hash aggregate đôi khi rẻ hơn.

**Index có thể hỗ trợ ORDER BY/GROUP BY, nhưng không phải mọi GROUP BY đều cần index.**

## 17. Selectivity, cardinality và thống kê

Optimizer cần ước tính có bao nhiêu hàng thỏa điều kiện để so sánh chi phí các kế hoạch.

### 17.1. Cardinality và selectivity

- **Cardinality của cột** thường được dùng để nói số lượng giá trị phân biệt hoặc số hàng tùy ngữ cảnh; cần nói rõ đang dùng nghĩa nào.
- **Selectivity** là tỷ lệ hàng thỏa điều kiện so với tổng số hàng.
- Điều kiện trả 1 hàng trong bảng 1 triệu hàng có selectivity rất thấp.
- Điều kiện trả 900.000 hàng trong bảng 1 triệu hàng có selectivity cao theo tỷ lệ hàng được chọn, tức bộ lọc ít chọn lọc hơn.

Một cột có nhiều giá trị phân biệt không tự động bảo đảm mọi điều kiện trên nó đều chọn lọc cao. Phân bố dữ liệu có thể lệch.

### 17.2. Thống kê ảnh hưởng quyết định dùng index

PostgreSQL lưu thống kê về phân bố dữ liệu. Sau khi nạp hoặc thay đổi nhiều dữ liệu, có thể cần:

```sql
ANALYZE sales_orders;
```

`ANALYZE` cập nhật thống kê để planner ước tính số hàng phù hợp hơn. Nếu thống kê cũ hoặc phân bố lệch mạnh, optimizer có thể chọn kế hoạch không phù hợp.

### 17.3. Không phải cột có cardinality thấp là vô dụng

Cột `status` chỉ có vài giá trị. Nếu `PAID` chiếm 95% bảng, index đơn `status` có thể không giúp truy vấn lấy hầu hết dữ liệu. Nhưng partial index cho trạng thái hiếm `PENDING` có thể rất hữu ích.

Tác dụng của index phụ thuộc **điều kiện cụ thể và phân bố hàng**, không chỉ số lượng giá trị phân biệt.

## 18. Chi phí của chỉ mục

Index giúp đọc nhanh hơn cho một số truy vấn nhưng không miễn phí.

### 18.1. Chi phí lưu trữ

Mỗi index chiếm page và metadata. Composite index hoặc index INCLUDE nhiều cột thường lớn hơn index đơn. Nhiều index có thể làm:
- Tăng dung lượng database.
- Giảm hiệu quả cache vì working set lớn hơn.
- Tăng thời gian backup/restore.
- Tăng chi phí replication và storage.

### 18.2. Chi phí ghi

Khi INSERT, DBMS có thể phải thêm mục vào mọi index liên quan. Khi UPDATE cột được index hóa, DBMS có thể phải cập nhật index hoặc tạo tuple/index entry mới theo cơ chế MVCC. DELETE cũng tạo công việc bảo trì và cleanup.

Một bảng có 15 index không nhất thiết tốt hơn bảng có 4 index phù hợp. Ghi nhiều hơn và cập nhật thường xuyên hơn có thể làm throughput giảm.

### 18.3. HOT update trong PostgreSQL

PostgreSQL có cơ chế Heap-Only Tuple (HOT) update trong một số điều kiện, giúp tránh cập nhật index khi thay đổi không ảnh hưởng cột được index và còn chỗ trong page. Tạo index trên quá nhiều cột có thể làm giảm cơ hội HOT update.

Đây là một ví dụ cho thấy index tác động tới workload ghi ngay cả khi ứng dụng không trực tiếp truy vấn index đó.

### 18.4. Index dư thừa và gần trùng

Nếu đã có index `(customer_id, status)`, một index riêng `(customer_id)` có thể là dư thừa trong một số workload vì composite index có thể hỗ trợ tiền tố customer_id. Nhưng index đơn nhỏ hơn và có thể hiệu quả hơn cho một số thao tác; quyết định cần đo.

Không xóa index chỉ dựa vào tên hoặc cảm giác trùng. Kiểm tra constraint, query plans, usage statistics, thời gian quan sát đủ dài và yêu cầu vận hành trước.

## 19. Đọc kế hoạch với EXPLAIN

Trong PostgreSQL, dùng:

```sql
EXPLAIN
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

`EXPLAIN` cho biết kế hoạch ước tính mà planner chọn. Các node thường gặp:
- `Seq Scan`: quét tuần tự.
- `Index Scan`: đi qua index rồi truy cập heap.
- `Index Only Scan`: lấy dữ liệu từ index khi điều kiện visibility cho phép.
- `Bitmap Index Scan` và `Bitmap Heap Scan`: xây bitmap vị trí rồi truy cập heap theo nhóm.
- `Sort`: sắp xếp kết quả.
- `Nested Loop`, `Hash Join`, `Merge Join`: thuật toán join.

### 19.1. EXPLAIN ANALYZE

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, total_amount
FROM sales_orders
WHERE customer_id = 10;
```

`ANALYZE` thực thi truy vấn thật và cung cấp thời gian/số hàng thực tế; `BUFFERS` giúp quan sát hoạt động buffer.

Cần so sánh:
- Estimated rows và actual rows.
- Execution time.
- Shared hit/read blocks.
- Số heap fetches nếu index-only scan.
- Có sort/hash spill ra disk không.
- Index scan có thực sự giảm I/O không.

**Cẩn trọng:** `EXPLAIN ANALYZE` chạy câu lệnh. Với SELECT, nó đọc dữ liệu thật; với INSERT/UPDATE/DELETE, nó thực hiện ghi thật trừ khi được bọc trong transaction và rollback theo cách phù hợp. Không chạy benchmark nặng trên production khi chưa đánh giá ảnh hưởng.

### 19.2. Vì sao có index mà planner vẫn chọn Seq Scan?

Các lý do thường gặp:
- Bảng nhỏ, quét toàn bộ rẻ hơn.
- Điều kiện trả tỷ lệ lớn hàng.
- Index không phù hợp thứ tự cột hoặc biểu thức.
- Thống kê không chính xác.
- Dữ liệu nằm trong cache nên chi phí tuần tự thấp.
- Truy vấn cần nhiều cột và heap access qua index đắt hơn.
- Điều kiện có cast/hàm khiến index thường khó dùng.

Đừng ép planner dùng index trước khi hiểu nguyên nhân. Index scan không mặc định luôn nhanh hơn sequential scan.

## 20. Quy trình thiết kế chỉ mục đơn và nhiều cột

Một quy trình thực tế:

1. **Thu thập truy vấn:** xem query log, endpoint, dashboard và báo cáo.
2. **Xác định mục tiêu:** giảm latency, tăng throughput đọc, hỗ trợ sort hay bảo vệ uniqueness.
3. **Xác định điều kiện:** cột equality, range, JOIN, ORDER BY, LIMIT.
4. **Xác định tần suất và selectivity:** truy vấn chạy bao nhiêu lần, trả bao nhiêu hàng.
5. **Chọn index tối thiểu:** đơn cột, composite, unique, partial, expression hoặc INCLUDE.
6. **Chọn thứ tự cột:** ưu tiên tiền tố truy vấn, equality trước range trong nhiều mẫu phổ biến, xét ORDER BY.
7. **Tạo index trong môi trường thử:** dùng dữ liệu gần với production.
8. **So sánh kế hoạch:** EXPLAIN trước/sau, estimated/actual rows, buffers, latency.
9. **Đo tác động ghi:** INSERT/UPDATE/DELETE throughput, dung lượng và cache.
10. **Theo dõi production:** index usage, query latency, write latency, bloat và lỗi migration.
11. **Loại bỏ index dư thừa có kiểm soát:** xác minh constraint và workload trước khi drop.

### 20.1. Ví dụ từ workload

Giả sử API chính:
- Tra đơn theo PK.
- Lấy đơn theo customer và ngày mới nhất.
- Báo cáo PAID theo status và thời gian toàn hệ thống.

Có thể cân nhắc:
- PK index tự có trên `order_id`.
- `(customer_id, created_at DESC)` cho trang đơn theo khách.
- `(status, created_at)` hoặc partial index cho nhóm trạng thái được báo cáo, tùy selectivity.
- Không cần index trên mọi cột đầu ra như `shipping_region` nếu không lọc/sắp xếp bằng cột đó.

Đây là điểm xuất phát, không phải bộ index mặc định. Phải đo bằng dữ liệu thật và truy vấn thật.

## 21. Các lỗi thường gặp

**“Mỗi cột phải có một index riêng.”** Không. Index làm tăng chi phí ghi và dung lượng; chỉ tạo cho mẫu truy vấn hoặc constraint cần thiết.

**“Một composite index luôn thay được các index đơn.”** Không. Composite index chủ yếu hỗ trợ các tiền tố từ cột đầu; truy vấn chỉ lọc cột phía sau có thể không được hỗ trợ hiệu quả.

**“Cột có cardinality cao luôn phải đứng đầu.”** Không. Thứ tự còn phụ thuộc tiền tố truy vấn, equality/range, ORDER BY, phân bố dữ liệu và các mẫu truy vấn khác.

**“Nếu truy vấn có tất cả cột trong composite index thì chắc chắn index được dùng.”** Không. Optimizer vẫn so sánh chi phí và có thể chọn scan khác.

**“Index trên customer_id sẽ làm SELECT * chỉ đọc index.”** Không. Nếu index không chứa các cột đầu ra hoặc visibility không cho phép, DBMS cần truy cập heap.

**“INCLUDE giống cột khóa index.”** Không. INCLUDE lưu payload để trả dữ liệu; không tham gia thứ tự tìm kiếm như key columns.

**“Index UNIQUE chỉ để tăng tốc.”** Không. Nó áp đặt quy tắc duy nhất; không dùng khi nghiệp vụ cho phép trùng.

**“Partial index dùng được cho mọi truy vấn trên bảng.”** Không. Điều kiện truy vấn phải phù hợp predicate của index.

**“Index biểu thức có thể dùng cho mọi biểu thức tương đương.”** Không nhất thiết. Biểu thức, kiểu, collation và semantics phải phù hợp; optimizer cần nhận diện điều kiện tương ứng.

**“Có index thì không cần ANALYZE.”** Không. Planner cần thống kê phù hợp để ước tính cardinality và chọn kế hoạch.

**“Sequential scan nghĩa là index bị lỗi.”** Không. Quét toàn bảng có thể rẻ hơn khi bảng nhỏ hoặc điều kiện trả nhiều hàng.

**“Tạo thêm index chỉ ảnh hưởng dung lượng.”** Không. Nó làm tăng công việc INSERT/UPDATE/DELETE, WAL, cache pressure, backup và replication.

**“EXPLAIN ANALYZE chỉ xem kế hoạch, không chạy truy vấn.”** Sai. Nó thực thi truy vấn thật. Cẩn trọng với DML và tải production.

## 22. Bài tập thực hành

Dùng bảng `sales_orders` ở mục 2. Dự đoán index nào có thể hỗ trợ truy vấn trước khi xem lời giải.

### Bài 1. Index đơn cột

Tạo index trên `customer_id`. Truy vấn nào có thể tận dụng?

```sql
SELECT *
FROM sales_orders
WHERE customer_id = 10;
```

*Đáp án:* B-tree index đơn trên `customer_id` có thể hỗ trợ tìm các đơn của khách 10 nếu selectivity/cost phù hợp.

### Bài 2. Composite index

Tạo index `(customer_id, status)`. Truy vấn chỉ lọc `customer_id = 10` có thể dùng index không?

*Đáp án:* Có thể, vì customer_id là cột đầu (tiền tố trái).

### Bài 3. Bỏ cột đầu

Với index `(customer_id, status)`, truy vấn chỉ lọc `status = 'PAID'` có được hỗ trợ hiệu quả không?

*Đáp án:* Thường không hiệu quả với B-tree thông thường vì bỏ qua cột tiền tố customer_id. Cân nhắc index bắt đầu bằng status hoặc partial index nếu workload phù hợp.

### Bài 4. Chọn thứ tự

Hai truy vấn phổ biến: (A) `customer_id = ? AND status = ?`; (B) `status = ?` toàn bảng. Index nào hỗ trợ cả hai tiền tố tốt hơn?

*Đáp án:* `(status, customer_id)` hỗ trợ B và truy vấn có cả hai cột; `(customer_id, status)` hỗ trợ A nhưng thường không hỗ trợ B tốt. Cần cân nhắc thêm các truy vấn chỉ theo customer.

### Bài 5. Equality và range

Truy vấn lọc `customer_id = ?`, `status = ?`, `created_at` trong khoảng. Đề xuất index.

*Đáp án tham khảo:* `(customer_id, status, created_at)`: hai điều kiện bằng làm tiền tố, cột ngày dùng range.

### Bài 6. ORDER BY và LIMIT

Truy vấn lấy 20 đơn mới nhất của khách 10. Index nào phù hợp?

*Đáp án tham khảo:* `(customer_id, created_at DESC)`, có thể cho phép tìm nhóm khách và đọc theo thứ tự ngày giảm dần.

### Bài 7. Hai index đơn hay một composite?

Có `(customer_id)` và `(status)`. PostgreSQL có thể kết hợp chúng cho truy vấn AND không?

*Đáp án:* Có thể dùng bitmap index scans kết hợp trong một số trường hợp, nhưng hai index đơn không cung cấp cùng thứ tự composite hoặc lợi ích ORDER BY như một index hợp thành.

### Bài 8. Unique composite

Mỗi học viên chỉ được đăng ký một lần cho một khóa học trong một kỳ. Hãy chọn unique index.

*Đáp án tham khảo:*

```sql
CREATE UNIQUE INDEX uq_enrollment_once
ON enrollments (learner_id, course_id, term_code);
```

### Bài 9. Partial index

Chỉ 2% đơn ở trạng thái PENDING và worker thường lấy các đơn PENDING cũ nhất. Đề xuất index.

*Đáp án tham khảo:*

```sql
CREATE INDEX idx_pending_orders_created
ON sales_orders (created_at)
WHERE status = 'PENDING';
```

Truy vấn phải có predicate phù hợp để optimizer dùng partial index.

### Bài 10. INCLUDE

Truy vấn lọc theo `customer_id, status` nhưng trả `order_id, created_at, total_amount`. Hãy đề xuất covering index PostgreSQL.

*Đáp án tham khảo:*

```sql
CREATE INDEX idx_orders_customer_status_cover
ON sales_orders (customer_id, status)
INCLUDE (order_id, created_at, total_amount);
```

Index-only scan còn phụ thuộc visibility map và kế hoạch.

### Bài 11. Expression index

Ứng dụng tìm email không phân biệt hoa thường. Hãy viết index và điều kiện truy vấn.

*Đáp án:*

```sql
CREATE INDEX idx_users_lower_email
ON users (LOWER(email));

SELECT *
FROM users
WHERE LOWER(email) = LOWER('a@example.com');
```

### Bài 12. Seq Scan có phải vấn đề?

Bảng chỉ có 20 hàng và truy vấn trả 18 hàng. Planner chọn Seq Scan dù có index. Có phải lỗi?

*Đáp án:* Không nhất thiết. Quét 20 hàng có thể rẻ hơn đi qua index và truy cập heap cho 18 hàng.

### Bài 13. Index và ghi

Một bảng có 12 index, insert chậm hơn sau khi thêm index thứ 13. Vì sao?

*Đáp án:* Mỗi lần insert phải duy trì các index liên quan, ghi thêm page/WAL và dùng cache/storage. Cần đo lợi ích đọc so với chi phí ghi.

### Bài 14. Phân biệt INCLUDE và key

Với index `(customer_id, created_at) INCLUDE (status)`, truy vấn chỉ lọc `status = 'PAID'` có thể dùng status như cột đầu để tìm vùng B-tree không?

*Đáp án:* Không. INCLUDE là payload, không tham gia thứ tự khóa như key column.

### Bài 15. Đọc EXPLAIN

Sau khi tạo index, EXPLAIN vẫn cho thấy Seq Scan. Hãy nêu ba nguyên nhân có thể.

*Đáp án:* Bảng nhỏ hoặc truy vấn trả nhiều hàng; index không phù hợp biểu thức/thứ tự cột; thống kê chưa chính xác; heap fetch tốn kém; dữ liệu cache; planner ước tính scan rẻ hơn. Cần kiểm tra actual rows và buffers.

### Bài 16. Index khóa ngoại

Bảng `orders.customer_id` tham chiếu PK `customers.customer_id`. Có cần cân nhắc index phía orders không?

*Đáp án:* Có, nếu thường truy vấn từ khách sang đơn hoặc xóa/cập nhật hàng cha cần tìm hàng con. FK không tự động đồng nghĩa mọi DBMS tạo index phía tham chiếu.

### Bài 17. Chỉ mục cho khoảng thời gian

Truy vấn lấy đơn theo ngày nhưng viết `WHERE DATE(created_at) = DATE '2026-12-15'`. Vì sao index thường trên created_at có thể không được dùng hiệu quả? Nêu cách sửa.

*Đáp án:* Hàm áp dụng lên cột có thể làm điều kiện không khớp trực tiếp với index thường. Dùng khoảng `created_at >= start AND created_at < next_day`, hoặc expression index phù hợp.

### Bài 18. Index dư thừa

Đã có `(customer_id, status)`. Có nên tự động xóa index `(customer_id)` không?

*Đáp án:* Không tự động. Composite index hỗ trợ tiền tố customer_id, nhưng index đơn nhỏ hơn và có thể hữu ích hơn cho một số truy vấn/ghi. Kiểm tra usage, constraint, kế hoạch và workload đủ dài trước khi drop.

## 23. Checklist thiết kế chỉ mục

- [ ] Đã xác định truy vấn thực tế cần tối ưu và tần suất chạy.
- [ ] Đã xác định điều kiện WHERE, JOIN, ORDER BY, LIMIT và GROUP BY.
- [ ] Đã xem số hàng cần trả về và selectivity của từng điều kiện.
- [ ] Chọn single-column index khi mẫu truy vấn đơn cột phù hợp.
- [ ] Chọn composite index theo thứ tự tiền tố trái và mẫu truy vấn.
- [ ] Với B-tree, đã xem xét equality trước range trong truy vấn phù hợp.
- [ ] Đã xét thứ tự sort ASC/DESC và yêu cầu LIMIT.
- [ ] Đã phân biệt key columns với INCLUDE payload.
- [ ] Unique index/constraint chỉ được dùng khi đúng quy tắc nghiệp vụ.
- [ ] Partial index có predicate phù hợp với truy vấn.
- [ ] Expression index dùng biểu thức và semantics ổn định.
- [ ] Không tạo index trùng hoặc dư thừa mà chưa đo.
- [ ] Đã tính chi phí storage, cache, INSERT/UPDATE/DELETE, WAL và backup.
- [ ] Đã cập nhật thống kê khi cần bằng ANALYZE.
- [ ] Đã kiểm tra EXPLAIN và actual execution trên dữ liệu đại diện.
- [ ] Đã theo dõi tác động tới workload ghi sau khi triển khai.
- [ ] Đã xem constraint và dependency trước khi thay đổi/xóa index.

## 24. Ghi nhớ

- **Chỉ mục** là cấu trúc bổ sung giúp tìm, lọc hoặc sắp xếp dữ liệu; nó tăng tốc một số truy vấn nhưng tốn storage và chi phí bảo trì khi ghi.
- **Chỉ mục đơn cột** xây trên một cột; **chỉ mục nhiều cột** xây trên nhiều cột theo một thứ tự cụ thể.
- Với B-tree composite, **tiền tố trái** rất quan trọng: index `(A, B, C)` thường hỗ trợ tốt truy vấn bắt đầu từ A, rồi A+B, rồi A+B+C.
- **Thứ tự cột** phải dựa trên tiền tố truy vấn, equality/range, ORDER BY, selectivity và workload; không chỉ theo cardinality.
- Điều kiện **equality trên tiền tố rồi range trên cột kế tiếp** là mẫu thường phù hợp với B-tree.
- Composite index không tự thay thế mọi index đơn; hai index đơn cũng không cung cấp cùng thứ tự với composite index.
- **UNIQUE index** bảo vệ tính duy nhất; **INCLUDE** lưu payload cho covering/index-only scan; **partial index** chỉ chứa hàng thỏa predicate; **expression index** xây trên biểu thức.
- Có index không buộc optimizer sử dụng nó. Sequential scan có thể rẻ hơn khi bảng nhỏ hoặc truy vấn trả nhiều hàng.
- **EXPLAIN/EXPLAIN ANALYZE** giúp đánh giá kế hoạch và số liệu thực tế; EXPLAIN ANALYZE thực thi truy vấn.
- **Index làm tăng chi phí INSERT/UPDATE/DELETE**, dung lượng, WAL và áp lực cache; chỉ tạo những index có lợi ích đo được cho workload.

Thiết kế chỉ mục tốt bắt đầu từ câu hỏi ứng dụng thực sự chạy, sau đó chọn cột và thứ tự phù hợp, kiểm tra kế hoạch, đo cả đọc lẫn ghi và loại bỏ cấu trúc không còn cần thiết. Mục tiêu là cải thiện hiệu năng tổng thể mà vẫn giữ tính toàn vẹn và chi phí vận hành trong giới hạn chấp nhận được.
