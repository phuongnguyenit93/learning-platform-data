# Materialized view và yêu cầu làm mới dữ liệu

> **Chương:** Đối tượng lược đồ  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nền tảng bán hàng có hàng triệu đơn và cần mở báo cáo **doanh thu theo ngày, theo khách hàng** nhiều lần mỗi phút. Nếu mỗi lượt mở màn hình đều nối `orders` với `customers`, lọc đơn đã thanh toán và tính `SUM`, cơ sở dữ liệu có thể phải lặp lại công việc khá tốn kém. Một lựa chọn là **materialized view**: lưu sẵn *kết quả của một truy vấn* như một đối tượng có dữ liệu vật lý, để truy vấn báo cáo đọc lại kết quả đã tính.

Tuy nhiên, có một câu hỏi quan trọng: **Nếu một đơn được thanh toán sau khi materialized view được tạo, báo cáo có tự thay đổi không?** Với **materialized view tích hợp của PostgreSQL**, câu trả lời là **không**. Phải **làm mới (refresh)** mới đưa những thay đổi nguồn vào kết quả lưu trữ. Vì vậy, thiết kế materialized view không chỉ là viết `CREATE MATERIALIZED VIEW`; nó còn phải xác định **độ mới cần đạt, lịch làm mới, quyền, khóa, chi phí và cách xử lý lỗi**.

Bài học thuộc mô-đun `DATABASE_FUNDAMENTALS`, kết nối với mô hình quan hệ, lược đồ, SQL, khóa và ràng buộc, chuẩn hóa/phi chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục và tổ chức kho dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **view thông thường**, **materialized view**, **bảng dữ liệu nguồn** và **bảng tổng hợp do ứng dụng tự quản lý**.
2. Giải thích ý nghĩa của `CREATE MATERIALIZED VIEW ... WITH DATA` và `WITH NO DATA`.
3. Tạo, truy vấn và làm mới materialized view trong PostgreSQL bằng `REFRESH MATERIALIZED VIEW`.
4. Nêu điều kiện và đánh đổi của `REFRESH MATERIALIZED VIEW CONCURRENTLY`.
5. Xác định **độ mới dữ liệu (freshness)**, lịch refresh, tiêu chí chấp nhận dữ liệu trễ và phương pháp giám sát.
6. Phân tích ảnh hưởng của refresh đến tính nhất quán, truy cập đồng thời, chỉ mục, dung lượng và tải nguồn.
7. Biết khi nào nên chọn materialized view, khi nào nên dùng truy vấn trực tiếp, view, cache hay mô hình dữ liệu dẫn xuất khác.
8. Nhận diện khác biệt về tính năng giữa PostgreSQL và các hệ quản trị cơ sở dữ liệu khác.

## 1. Materialized view là gì?

**Materialized view (MV)** là một đối tượng lược đồ lưu **kết quả của một câu truy vấn** tại thời điểm được nạp hoặc làm mới. Đối tượng này có thể được đọc bằng `SELECT`, tương tự bảng hoặc view, nhưng dữ liệu là **dẫn xuất** từ những bảng hay đối tượng nguồn theo truy vấn định nghĩa.

Ví dụ, câu truy vấn:

```sql
SELECT
    order_date,
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_vnd) AS total_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY order_date, customer_id;
```

có thể được dùng để định nghĩa một materialized view doanh thu. Thay vì tính từ các đơn hàng gốc mỗi lần mở báo cáo, ứng dụng đọc những hàng tổng hợp đã được nạp sẵn.

### 1.1. Khác biệt với view thông thường

**View thông thường** lưu *định nghĩa truy vấn*. Khi đọc, DBMS dùng định nghĩa đó để lấy dữ liệu phù hợp theo ngữ cảnh và kế hoạch thực thi. Trong PostgreSQL, view thông thường **không lưu sẵn các hàng kết quả** như materialized view.

**Materialized view** lưu *cả định nghĩa và kết quả truy vấn đã được vật chất hóa*. Nó có thể có chỉ mục riêng; đổi lại, kết quả **không tự động theo kịp thay đổi nguồn** nếu chưa refresh.

| Tiêu chí | Bảng nguồn | VIEW thông thường | MATERIALIZED VIEW PostgreSQL |
|---|---|---|---|
| Dữ liệu lưu tại đối tượng | Dữ liệu nghiệp vụ gốc | Không lưu tập kết quả của view | **Có**, kết quả của truy vấn tại lần nạp/refresh |
| Truy vấn đọc | Đọc dữ liệu thực | Tính theo định nghĩa và dữ liệu có thể nhìn thấy | Đọc kết quả đã lưu |
| Nguồn thay đổi | Bảng nguồn thay đổi theo DML | Lần đọc tiếp theo có thể phản ánh thay đổi đã commit | **Vẫn giữ kết quả cũ** cho đến khi refresh |
| Chỉ mục riêng trên đối tượng | Có | Không có chỉ mục vật lý riêng của view thông thường | **Có thể tạo** |
| Công việc duy trì | Ghi và bảo vệ ràng buộc nghiệp vụ | Quản lý truy vấn/phụ thuộc | **Lên lịch refresh, giám sát độ trễ, quản lý chỉ mục/dung lượng** |
| Đọc dữ liệu mới nhất | Theo snapshot giao dịch và mức cô lập | Theo snapshot giao dịch và dữ liệu nguồn | Chỉ mới đến **lần refresh đã hoàn tất** |

Độ trễ đọc của materialized view *có thể* thấp hơn truy vấn gốc, nhưng **không được bảo đảm**. Nếu truy vấn nguồn đơn giản, dữ liệu nhỏ hoặc chỉ mục đã tốt, việc tạo MV có thể mang lại ít lợi ích hơn chi phí làm mới.

### 1.2. Sơ đồ luồng dữ liệu

```mermaid
flowchart LR
    A["customers\nbảng nguồn"] --> Q["Truy vấn JOIN / GROUP BY"]
    B["orders\nbảng nguồn"] --> Q
    Q -->|"CREATE WITH DATA\nhoặc REFRESH"| M["Materialized view\nkết quả đã lưu"]
    M --> R["Báo cáo / API\nSELECT"]
    B -.->|"UPDATE/INSERT mới\nkhông tự cập nhật MV"| M
```

Đường nét đứt nhấn mạnh điểm cần nhớ: **ghi vào bảng nguồn không tự động cập nhật MV PostgreSQL**.

### 1.3. MV có phải là bảng nghiệp vụ mới không?

Thông thường, **không**. Trong ví dụ, `orders` là nguồn sự thật về đơn hàng, còn MV chỉ là cách **tổ chức kết quả đọc đã tính**. Nếu một tổng trong MV sai, không nên sửa trực tiếp bằng `UPDATE` như một bảng nghiệp vụ; hãy kiểm tra dữ liệu nguồn, công thức và làm mới kết quả.

Ở PostgreSQL, materialized view **không phải đích ghi DML thông thường** như bảng. Nó được nạp qua `CREATE ... WITH DATA` hoặc `REFRESH`, không được coi là nơi cập nhật từng hàng thủ công.

## 2. Các tình huống phù hợp với materialized view

Một số trường hợp thường được cân nhắc:

- Dashboard phải tính **doanh thu theo ngày**, số đơn, số khách hàng hoặc tỷ lệ hoàn thành từ hàng triệu bản ghi.
- Báo cáo định kỳ có nhiều `JOIN` và `GROUP BY` ổn định.
- Truy vấn phân tích ít thay đổi định nghĩa nhưng được đọc lặp lại thường xuyên.
- Ứng dụng có thể chấp nhận dữ liệu mới chậm hơn bảng nguồn, ví dụ vài phút.
- Muốn tạo chỉ mục trên **tập kết quả đã tổng hợp**, thay vì lập lại phép tổng hợp mỗi lần.

Ngược lại, một số trường hợp **không phù hợp**:

- Kiểm tra **tồn kho hiện tại trước khi bán**, **số dư dùng để duyệt thanh toán** hoặc quyết định cần dữ liệu mới ngay.
- Truy vấn nguồn đã nhanh và ít được gọi.
- Dữ liệu thay đổi liên tục trong khi MV phải phản ánh gần như tức thời; chi phí refresh có thể vượt lợi ích.
- Kết quả quá lớn, gần bằng toàn bộ bảng nguồn, nhưng không tiết kiệm được công việc đọc.
- Chưa có người chịu trách nhiệm lịch refresh, giám sát, sửa lỗi hoặc rebuild.

**Nguyên tắc:** MV phù hợp khi **đọc lặp lại một kết quả tốn chi phí** và có **ngân sách độ trễ dữ liệu** rõ ràng.

## 3. Ví dụ PostgreSQL tự chứa: doanh thu theo ngày và khách hàng

Để dễ kiểm chứng, ta dùng một cơ sở dữ liệu thử nghiệm và tạo các đối tượng dưới schema `mv_demo`. Không chạy những lệnh này trên môi trường sản xuất nếu đã có đối tượng cùng tên. Trong ví dụ, khóa chính được cấp tường minh để kết quả dự đoán được; thực tế có thể dùng khóa tự sinh.

### 3.1. Lược đồ và dữ liệu nguồn

```sql
CREATE SCHEMA mv_demo;

CREATE TABLE mv_demo.customers (
    customer_id BIGINT PRIMARY KEY,
    customer_code VARCHAR(24) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE mv_demo.orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES mv_demo.customers(customer_id),
    order_date DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('DRAFT', 'PAID', 'CANCELLED')),
    total_vnd NUMERIC(18,0) NOT NULL
        CHECK (total_vnd >= 0)
);

INSERT INTO mv_demo.customers
    (customer_id, customer_code, display_name)
VALUES
    (101, 'KH001', 'An'),
    (102, 'KH002', 'Bình');

INSERT INTO mv_demo.orders
    (order_id, customer_id, order_date, status, total_vnd)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID', 270000),
    (1002, 101, DATE '2026-12-01', 'DRAFT', 50000),
    (1003, 102, DATE '2026-12-01', 'PAID', 90000);
```

Bảng dữ liệu ban đầu:

| order_id | customer_id | order_date | status | total_vnd |
|---:|---:|---|---|---:|
| 1001 | 101 | 2026-12-01 | PAID | 270.000 |
| 1002 | 101 | 2026-12-01 | DRAFT | 50.000 |
| 1003 | 102 | 2026-12-01 | PAID | 90.000 |

Chỉ các đơn `PAID` được tính vào doanh thu trong **quy ước của ví dụ**. Ở hệ thực tế, phải quyết định rõ cách xử lý hoàn tiền, hủy sau thanh toán, thuế, chiết khấu, đơn vị tiền tệ và thời điểm ghi nhận doanh thu. MV chỉ tính theo **công thức được viết**, không tự hiểu các quy tắc tài chính chưa được định nghĩa.

### 3.2. Truy vấn tổng hợp trực tiếp

```sql
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    c.display_name AS customer_name,
    COUNT(*) AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
JOIN mv_demo.customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id, c.display_name
ORDER BY o.order_date, o.customer_id;
```

Với dữ liệu mẫu, kết quả là:

| sales_date | customer_id | customer_name | paid_order_count | total_vnd |
|---|---:|---|---:|---:|
| 2026-12-01 | 101 | An | 1 | 270.000 |
| 2026-12-01 | 102 | Bình | 1 | 90.000 |

Bảng `customers` được nối để lấy tên hiện tại. Phép `GROUP BY` tạo một hàng cho mỗi cặp **ngày–khách hàng** và tên tương ứng.

### 3.3. Tạo materialized view và nạp dữ liệu ngay

```sql
CREATE MATERIALIZED VIEW mv_demo.mv_paid_sales_daily AS
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    c.display_name AS customer_name_at_refresh,
    COUNT(*)::BIGINT AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
JOIN mv_demo.customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id, c.display_name
WITH DATA;
```

Giải thích:

- `CREATE MATERIALIZED VIEW` tạo đối tượng MV trong schema `mv_demo`.
- `AS SELECT ...` là **định nghĩa truy vấn nguồn**.
- `WITH DATA` yêu cầu **thực hiện truy vấn và nạp kết quả ban đầu**.
- `customer_name_at_refresh` có nghĩa là tên tại **lần refresh/nạp gần nhất**, **không phải tên tại thời điểm bán**.
- Một hàng trong MV tương ứng một cặp `(sales_date, customer_id)` vì mỗi khách hàng có một tên hiện tại và mỗi đơn có một khách hàng.

Giờ có thể đọc dữ liệu đã lưu:

```sql
SELECT
    sales_date,
    customer_id,
    customer_name_at_refresh,
    paid_order_count,
    total_vnd
FROM mv_demo.mv_paid_sales_daily
ORDER BY sales_date, customer_id;
```

Kết quả ban đầu vẫn có đúng **hai hàng** như bảng ở mục 3.2. MV chỉ lưu những dòng thỏa `status = 'PAID'`, không lưu riêng dòng đơn `1002` đang ở `DRAFT`.

### 3.4. Khác biệt quan trọng: dữ liệu nguồn thay đổi, MV chưa đổi

Chuyển đơn `1002` từ `DRAFT` sang `PAID` và đổi tên khách hàng:

```sql
UPDATE mv_demo.orders
SET status = 'PAID'
WHERE order_id = 1002;

UPDATE mv_demo.customers
SET display_name = 'An Nguyễn'
WHERE customer_id = 101;
```

Nếu chạy lại **truy vấn nguồn** ở mục 3.2, kết quả của khách hàng 101 đã thay đổi:

| sales_date | customer_id | customer_name | paid_order_count | total_vnd |
|---|---:|---|---:|---:|
| 2026-12-01 | 101 | An Nguyễn | 2 | 320.000 |
| 2026-12-01 | 102 | Bình | 1 | 90.000 |

Vì đơn `1002` có giá trị 50.000 VND nên:

\[
270{,}000 + 50{,}000 = 320{,}000\ \text{VND}.
\]

Nhưng nếu **chưa refresh MV**, câu truy vấn:

```sql
SELECT *
FROM mv_demo.mv_paid_sales_daily
ORDER BY sales_date, customer_id;
```

vẫn thấy khách 101 có tên **An**, `paid_order_count = 1` và `total_vnd = 270000`. Đây là hành vi **đúng với thiết kế materialized view của PostgreSQL**, không phải lỗi của `UPDATE`.

## 4. REFRESH MATERIALIZED VIEW: đưa thay đổi nguồn vào kết quả đã lưu

Trên PostgreSQL, để cập nhật nội dung MV theo định nghĩa truy vấn hiện hành, sử dụng:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_daily;
```

Lệnh này **chạy lại truy vấn định nghĩa** và thay nội dung đã lưu của MV bằng kết quả phù hợp với snapshot được sử dụng cho lần refresh đó.

Sau khi refresh hoàn tất:

```sql
SELECT
    customer_id,
    customer_name_at_refresh,
    paid_order_count,
    total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE sales_date = DATE '2026-12-01'
ORDER BY customer_id;
```

Kết quả:

| customer_id | customer_name_at_refresh | paid_order_count | total_vnd |
|---:|---|---:|---:|
| 101 | An Nguyễn | 2 | 320.000 |
| 102 | Bình | 1 | 90.000 |

### 4.1. Refresh không phải lệnh sửa một hàng nguồn

Một lần `REFRESH` tích hợp của PostgreSQL **tính lại tập kết quả theo truy vấn**, không tự động chỉ cập nhật “đơn vừa đổi”. Đừng suy từ việc có chỉ mục hoặc câu `WHERE` rằng PostgreSQL sẽ làm refresh gia tăng từng hàng.

Một số hệ quản trị hoặc phần mở rộng hỗ trợ **incremental materialized view maintenance** với điều kiện cụ thể; đây **không phải hành vi mặc định** của `REFRESH MATERIALIZED VIEW` trong PostgreSQL.

### 4.2. Refresh là việc của ai?

Có thể tổ chức refresh theo:

- **Lịch định kỳ:** mỗi 5, 15 hoặc 60 phút theo SLA dữ liệu.
- **Sau một đợt nhập dữ liệu:** refresh khi ETL/ELT đã nạp xong các bảng nguồn.
- **Sau sự kiện nghiệp vụ quan trọng:** kích hoạt công việc refresh theo hàng đợi khi có thay đổi đủ lớn.
- **Thủ công có kiểm soát:** phục hồi sau khi sửa lỗi, di chuyển lược đồ hoặc đối soát.

PostgreSQL lõi cung cấp lệnh `REFRESH MATERIALIZED VIEW`, nhưng **không tự tạo lịch chạy** chỉ vì đối tượng MV tồn tại. Lịch và cảnh báo phải được triển khai qua công cụ phù hợp, ví dụ job scheduler bên ngoài, hệ điều phối dữ liệu hoặc extension được cài và quản trị rõ ràng.

### 4.3. Refresh không bảo đảm dữ liệu “mới ngay đến hiện tại”

Ngay cả khi refresh vừa hoàn tất, một giao dịch khác có thể commit đơn mới **trong lúc refresh đang chạy** hoặc ngay sau đó. Kết quả MV phản ánh dữ liệu nhìn thấy theo **snapshot truy vấn refresh**, không phải cam kết chứa mọi thay đổi đến đúng thời điểm người dùng mở báo cáo.

Vì vậy, câu hỏi đúng không phải “đã refresh chưa?” mà là “**độ trễ thực tế so với yêu cầu nghiệp vụ có chấp nhận được không?**”.

## 5. WITH DATA, WITH NO DATA và trạng thái có thể truy vấn

Có thể tạo MV nhưng **chưa nạp kết quả ngay**:

```sql
-- Ví dụ độc lập: tạo một MV khác với cùng định nghĩa tổng hợp.
CREATE MATERIALIZED VIEW mv_demo.mv_paid_sales_lazy AS
SELECT
    o.order_date AS sales_date,
    o.customer_id,
    COUNT(*)::BIGINT AS paid_order_count,
    SUM(o.total_vnd) AS total_vnd
FROM mv_demo.orders AS o
WHERE o.status = 'PAID'
GROUP BY o.order_date, o.customer_id
WITH NO DATA;
```

`WITH NO DATA` có nghĩa:

- Đối tượng MV và định nghĩa truy vấn đã tồn tại.
- **Chưa thực hiện nạp dữ liệu** cho MV.
- MV ở trạng thái **chưa được populated**; trong PostgreSQL, truy vấn đọc nội dung MV này **không được phép** cho đến khi nó được nạp.

Để nạp:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_lazy;
```

Sau đó có thể `SELECT` từ `mv_demo.mv_paid_sales_lazy`. Với MV đã được nạp, `REFRESH MATERIALIZED VIEW ... WITH NO DATA` sẽ **bỏ nội dung đã lưu và đánh dấu chưa populated**; không nên dùng nó để “dọn cache” trong khi báo cáo vẫn phải hoạt động.

### So sánh hai lựa chọn lúc tạo

| Cú pháp | Hành vi | Nên dùng khi |
|---|---|---|
| `CREATE MATERIALIZED VIEW ... WITH DATA` | Tạo và nạp kết quả ngay | Muốn MV sẵn sàng cho truy vấn sau khi tạo |
| `CREATE MATERIALIZED VIEW ... WITH NO DATA` | Tạo cấu trúc, chưa nạp | Muốn chủ động chọn thời điểm nạp sau |
| `REFRESH MATERIALIZED VIEW mv_name` | Nạp/làm mới kết quả | Cần bắt kịp nguồn theo lịch |
| `REFRESH MATERIALIZED VIEW mv_name WITH NO DATA` | Bỏ dữ liệu đang lưu, đánh dấu chưa populated | Quy trình quản trị đặc biệt, không dùng khi vẫn cần đọc MV |

Nếu tạo `WITH NO DATA`, **không thể dùng `REFRESH ... CONCURRENTLY` cho lần nạp đầu**; trước tiên phải nạp theo lệnh refresh thông thường.

## 6. Làm mới thông thường và CONCURRENTLY

Với MV PostgreSQL, hai cách thường gặp là:

```sql
REFRESH MATERIALIZED VIEW mv_demo.mv_paid_sales_daily;

REFRESH MATERIALIZED VIEW CONCURRENTLY
    mv_demo.mv_paid_sales_daily;
```

Mục đích cả hai đều là tạo lại nội dung MV từ truy vấn nguồn. Khác biệt đáng chú ý là **khả năng các phiên khác tiếp tục đọc MV trong lúc refresh**.

### 6.1. Refresh thông thường

Lệnh không có `CONCURRENTLY` có thể lấy khóa ngăn các truy vấn đọc MV trong khi quá trình làm mới đang diễn ra. Nếu refresh lâu, các màn hình báo cáo đọc MV có thể **phải chờ**.

Ưu điểm: cách dùng đơn giản, không đòi chỉ mục duy nhất phục vụ chế độ `CONCURRENTLY`. Với MV nhỏ hoặc có thời gian bảo trì riêng, nó có thể là lựa chọn phù hợp.

### 6.2. CONCURRENTLY cho phép đọc trong khi làm mới

`REFRESH MATERIALIZED VIEW CONCURRENTLY` giúp hạn chế việc chặn `SELECT` trên MV trong quá trình làm mới. Các phiên đọc có thể tiếp tục thấy **phiên bản kết quả đã hoàn tất trước đó**, trong khi refresh xây dựng kết quả mới.

Điều này phù hợp với dashboard cần duy trì khả năng đọc. Nhưng cần nhớ:

- `CONCURRENTLY` **không làm MV tự động mới theo từng giao dịch nguồn**.
- Nó không có nghĩa refresh **không dùng khóa hoặc tài nguyên**.
- Nó có thể tốn thêm công việc, I/O, CPU và dung lượng tạm.
- PostgreSQL **chỉ cho phép một lần refresh tại một thời điểm trên cùng MV**; không thể tăng tốc bằng cách chạy nhiều refresh cạnh tranh cùng một đối tượng.
- Nó **không dùng được** khi MV chưa được populated.
- Nó yêu cầu **chỉ mục duy nhất phù hợp** trên MV.

### 6.3. Điều kiện chỉ mục duy nhất

Với `mv_demo.mv_paid_sales_daily`, mỗi hàng được xác định theo **ngày và khách hàng**. Ta có thể tạo:

```sql
CREATE UNIQUE INDEX uq_mv_paid_sales_daily
ON mv_demo.mv_paid_sales_daily (sales_date, customer_id);
```

Sau khi MV đã được nạp và chỉ mục tồn tại:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
    mv_demo.mv_paid_sales_daily;
```

Trong PostgreSQL, để dùng `CONCURRENTLY`, MV cần ít nhất một chỉ mục `UNIQUE` **chỉ dựa trên tên cột** và **bao phủ tất cả hàng**. Vì vậy, chỉ mục duy nhất trên **biểu thức** hoặc một **partial unique index** có điều kiện `WHERE` không đáp ứng yêu cầu này.

Cũng cần đảm bảo tập cột chọn làm khóa **thực sự duy nhất trong kết quả**. Nếu kết quả MV chứa nhiều hàng cho cùng cặp `(sales_date, customer_id)`, `CREATE UNIQUE INDEX` hoặc lần refresh tương ứng có thể thất bại do trùng khóa.

**Ví dụ lỗi thiết kế:** tạo unique index chỉ trên `sales_date` sẽ không đúng, vì có hai khách hàng cùng ngày 2026-12-01.

### 6.4. Bảng so sánh hai chế độ

| Tiêu chí | REFRESH thường | REFRESH CONCURRENTLY |
|---|---|---|
| Tính lại kết quả từ nguồn | Có | Có |
| Cần MV populated trước | Không; có thể nạp lần đầu | **Có** |
| Cần unique index phù hợp | Không | **Có** |
| Cho `SELECT` tiếp tục trong lúc refresh | Có thể bị chặn | Được thiết kế để cho phép đọc tiếp |
| Chi phí thực thi | Phụ thuộc dữ liệu/truy vấn | Có thể cao hơn do cơ chế phối hợp |
| MV tự động cập nhật khi nguồn đổi | Không | Không |
| Dùng cho lịch refresh tự động | Cần scheduler bên ngoài | Cũng cần scheduler bên ngoài |

Trong hệ thống thực tế, hãy thử trên dữ liệu đại diện; không giả định chế độ `CONCURRENTLY` luôn nhanh hơn chế độ thường. Nó chủ yếu giải quyết **tính sẵn sàng đọc trong thời gian refresh**.

## 7. Làm mới bao lâu một lần? Định nghĩa freshness và SLA

Một báo cáo có thể chấp nhận kết quả chậm **15 phút** so với nguồn, trong khi màn hình duyệt thanh toán đòi hỏi dữ liệu gần như **tức thời**. Cả hai đều đọc dữ liệu, nhưng **ngân sách độ trễ** khác nhau.

### 7.1. Ba thời điểm quan trọng

| Ký hiệu | Ý nghĩa |
|---|---|
| `T_commit` | Thời điểm thay đổi nguồn được commit |
| `T_snapshot` | Thời điểm/snapshot dữ liệu nguồn được lần refresh sử dụng |
| `T_visible` | Thời điểm kết quả refresh hoàn tất và có thể đọc trong MV |

Độ trễ một thay đổi được nhìn thấy trong MV có thể hiểu là:

\[
L_{\text{change}} = T_{\text{visible}} - T_{\text{commit}}.
\]

Không thể chỉ nhìn **thời điểm refresh kết thúc** để biết chính xác mọi thay đổi nguồn đã được phản ánh: một thay đổi commit **sau snapshot refresh** có thể chưa được đưa vào dù refresh hoàn tất sau đó.

### 7.2. Ví dụ lịch mỗi 15 phút

Giả sử job chạy mỗi 15 phút. Một thay đổi nguồn xảy ra ngay sau khi job vừa lấy snapshot có thể phải đợi **đợt sau** mới xuất hiện. Nếu mỗi lần refresh mất 2 phút và job bị trì hoãn bởi tải hệ thống, độ trễ có thể **lớn hơn 15 phút**.

Vì vậy:

- **Chu kỳ refresh** không đồng nghĩa **giới hạn tối đa độ trễ**.
- Cần tính cả **thời gian chạy**, **đợi khóa**, **trễ lịch**, **retry** và thay đổi nguồn xảy ra đúng lúc refresh.
- Nếu SLA là “99% thay đổi hiển thị trong tối đa 10 phút”, lịch 15 phút **không thể tự đáp ứng** mục tiêu ấy.
- Cần đo từ dữ liệu thực, không chỉ xem job có kết thúc thành công hay không.

### 7.3. Mẫu yêu cầu thiết kế

Một yêu cầu rõ ràng có thể là:

> “Dashboard doanh thu được phép trễ tối đa 10 phút ở điều kiện vận hành bình thường; cảnh báo nếu refresh thất bại hoặc độ trễ quan sát vượt ngưỡng, đồng thời phải hiển thị rõ ‘cập nhật dữ liệu đến ...’.”

Để thực hiện, đội phát triển cần thêm:

1. Định nghĩa **độ mới** được đo theo thay đổi nguồn, thời điểm snapshot hay thời điểm refresh hoàn tất.
2. Chọn lịch phù hợp và dự trù thời gian chạy thực tế.
3. Ghi nhận kết quả các lần refresh và số hàng của MV.
4. Đặt cảnh báo và quy trình xử lý khi vượt SLA.
5. Xác định báo cáo sẽ **hiển thị dữ liệu cũ kèm cảnh báo**, tạm ẩn hay dùng truy vấn nguồn làm phương án dự phòng.

### 7.4. Tránh nhầm hai cách hiển thị thời gian

- `last_refresh_finished_at`: thời điểm job refresh **kết thúc**.
- `data_as_of`: thời điểm giới hạn dữ liệu nguồn mà MV được biết là đã bao phủ theo một quy tắc đo cụ thể.

Hai thời điểm này **không tự động bằng nhau**. Nếu nguồn có dữ liệu đến muộn hoặc sửa bản ghi cũ, một trường ngày bán lớn nhất trong MV cũng **không** chứng minh báo cáo đã nhận mọi cập nhật gần đây.

## 8. Lịch làm mới, phụ thuộc dữ liệu và công việc ETL/ELT

MV thường nằm trong một chuỗi xử lý:

```mermaid
flowchart TD
    I["Nạp / cập nhật bảng nguồn"]
    V{"Kiểm tra dữ liệu nguồn hợp lệ?"}
    F["REFRESH materialized view"]
    A["Ghi nhận kết quả / thời điểm"]
    D["Báo cáo đọc MV"]
    E["Báo lỗi, retry hoặc dừng xuất bản"]
    I --> V
    V -->|"Đạt"| F
    V -->|"Không đạt"| E
    F -->|"Thành công"| A
    F -->|"Thất bại"| E
    A --> D
```

**Thứ tự rất quan trọng:** nếu refresh chạy trước khi tải dữ liệu nguồn hoàn tất, MV có thể chứa một ảnh chụp thiếu một phần đợt nạp.

### 8.1. Những chiến lược làm mới

| Chiến lược | Ví dụ | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Định kỳ** | Mỗi 10 phút | Dễ lập lịch và đo | Dữ liệu có thể cũ giữa hai đợt |
| **Sau batch nhập liệu** | Sau khi pipeline chốt dữ liệu ngày | Khớp chu kỳ ETL | Phụ thuộc pipeline và thông báo hoàn tất |
| **Kích hoạt bởi sự kiện** | Có đơn mới thì đặt yêu cầu refresh | Có thể giảm trễ khi ít thay đổi | Cần gom sự kiện, tránh refresh dồn dập |
| **Thủ công có kiểm soát** | Sau khi sửa dữ liệu nguồn | Chủ động và dễ kiểm chứng | Không phù hợp nếu nguồn thay đổi liên tục |
| **Cơ chế duy trì gia tăng đặc thù** | Extension/DBMS hỗ trợ | Có thể giảm việc tính lại toàn bộ | Điều kiện hỗ trợ, vận hành và tính đúng đắn phức tạp |

Nếu có hàng nghìn thay đổi mỗi giây, **không nên refresh toàn bộ MV sau từng `INSERT`**. Cần gom sự kiện, dùng cửa sổ lịch, hoặc cân nhắc phương án đọc khác.

### 8.2. Phụ thuộc giữa nhiều MV

Giả sử MV A tổng hợp chi tiết đơn; MV B lại tổng hợp theo tháng từ A. Khi bảng nguồn thay đổi:

```text
orders / order_lines
      ↓
MV_A: doanh thu theo ngày
      ↓
MV_B: doanh thu theo tháng
```

Phải làm mới **A trước B** nếu B phụ thuộc vào A. Nếu refresh B trước, B có thể tính từ A **chưa bắt kịp nguồn**.

Cũng cần xét thời điểm người dùng đọc: nếu A đã mới nhưng B chưa mới, hai báo cáo có thể tạm thời khác nhau. Khi yêu cầu nhất quán giữa nhiều báo cáo, có thể cần **phiên bản xuất bản (publication version)** hoặc quy trình chuyển đổi kết quả đồng bộ, thay vì chỉ dựa vào việc mỗi MV đã từng refresh thành công.

## 9. Giao dịch, nhất quán và truy cập đồng thời

### 9.1. Bản thân refresh là một thao tác được quản lý bởi DBMS

Trong PostgreSQL, lần refresh thành công cung cấp một phiên bản kết quả MV được cập nhật theo cơ chế giao dịch. Các phiên đọc không nên nhìn thấy những hàng “cập nhật dở dang từng phần” như một kết quả đã hoàn tất.

Tuy vậy, **MV và nguồn không tự trở thành một giao dịch được cập nhật đồng thời sau mỗi thay đổi nguồn**. Giữa hai lần refresh, MV có thể khác nguồn và khác biệt đó là một phần của thiết kế.

### 9.2. Tại sao CONCURRENTLY quan trọng với màn hình báo cáo?

Nếu refresh thường mất 40 giây và dashboard được truy cập liên tục, việc chặn `SELECT` trong thời gian đó có thể làm tăng độ trễ đọc. Chế độ `CONCURRENTLY` được thiết kế để giảm vấn đề này, với điều kiện đã có unique index và MV populated.

Tuy nhiên, refresh vẫn có thể tranh chấp **CPU, I/O, bộ nhớ, tài nguyên lưu trữ** với những truy vấn khác. “Không chặn đọc MV” không tương đương “không ảnh hưởng hiệu năng”.

### 9.3. Nguồn thay đổi khi refresh đang chạy

Giả sử giao dịch A cập nhật đơn `1002` và commit, còn refresh B vừa bắt đầu đọc dữ liệu theo một snapshot cũ. Kết quả B tạo có thể chưa chứa cập nhật của A. Đợt refresh tiếp theo mới phản ánh nó.

Đây là lý do cần **SLA độ mới**, không chỉ dùng thông điệp “refresh thành công” làm bằng chứng đã đồng bộ tất cả thay đổi.

### 9.4. Nhiều job refresh cùng một đối tượng

PostgreSQL không cho hai lần refresh cùng một MV **thực thi đồng thời**. Nếu scheduler tạo job mới khi job cũ chưa hoàn tất, các job có thể bị xếp chờ hoặc gây ùn tắc không cần thiết.

Nên thiết kế:

- Không tạo hàng đợi refresh vô hạn khi nguồn thay đổi dồn dập.
- Theo dõi thời lượng thực thi và các lần chờ.
- Gom nhiều yêu cầu refresh thành một công việc khi phù hợp.
- Giới hạn retry có kiểm soát và cảnh báo khi MV liên tục không bắt kịp.

Đối với những hệ thống cần bảo đảm phản hồi thời gian thực, một bảng tổng hợp được duy trì trong cùng giao dịch nguồn hoặc một kiến trúc stream processing có thể phù hợp hơn MV refresh toàn bộ.

## 10. Giám sát trạng thái và kết quả làm mới

Một MV cần được giám sát như một thành phần dữ liệu dẫn xuất. Kiểm tra không chỉ là “SELECT chạy được”, mà còn là “dữ liệu có mới và đúng không?”.

### 10.1. Xem metadata của MV trong PostgreSQL

```sql
SELECT
    schemaname,
    matviewname,
    matviewowner,
    hasindexes,
    ispopulated
FROM pg_catalog.pg_matviews
WHERE schemaname = 'mv_demo'
ORDER BY matviewname;
```

Những trường cần chú ý:

- `schemaname`, `matviewname`: MV nằm ở schema nào, tên gì.
- `matviewowner`: chủ sở hữu MV.
- `hasindexes`: có chỉ mục trên MV hay chưa; **không đồng nghĩa có unique index phù hợp cho CONCURRENTLY**.
- `ispopulated`: MV đã được nạp dữ liệu hay còn ở trạng thái chưa populated.

`pg_matviews` **không tự cho biết lần refresh thành công cuối cùng** hoặc số lượng thay đổi nguồn chưa phản ánh. Muốn biết những điều đó, phải thiết kế **audit/monitoring** riêng.

### 10.2. Ghi nhận lần refresh

Một bảng nhật ký vận hành tối giản có thể có:

```sql
CREATE TABLE mv_demo.mv_refresh_audit (
    refresh_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mv_name TEXT NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    outcome VARCHAR(12) NOT NULL
        CHECK (outcome IN ('RUNNING', 'SUCCESS', 'FAILED')),
    row_count BIGINT,
    error_summary TEXT
);
```

Một job refresh có thể:

1. Ghi nhận thời điểm bắt đầu.
2. Chạy `REFRESH MATERIALIZED VIEW` theo chế độ đã chọn.
3. Khi thành công, ghi thời điểm kết thúc, số hàng và trạng thái `SUCCESS`.
4. Khi thất bại, lưu mã lỗi/tóm tắt lỗi vào kênh ghi nhận **còn hoạt động sau rollback**, cập nhật trạng thái giám sát và cảnh báo.

**Đánh đổi cần hiểu:** nếu ghi audit và refresh trong cùng giao dịch rồi rollback vì lỗi, bản ghi audit cũng có thể bị rollback. Vì vậy, việc ghi nhận **lỗi refresh** thường cần được xử lý bởi scheduler, kết nối ghi log khác hoặc hạ tầng theo dõi ngoài giao dịch thất bại. Không thể chỉ thêm bảng audit là bảo đảm mọi lỗi đều được lưu lại.

### 10.3. Những chỉ số nên theo dõi

| Chỉ số | Câu hỏi |
|---|---|
| **last_successful_refresh** | Lần refresh thành công gần nhất là khi nào? |
| **refresh_duration** | Mỗi đợt chạy mất bao lâu? Có tăng bất thường không? |
| **refresh_failures** | Có bao nhiêu lỗi, nguyên nhân là gì? |
| **schedule_delay** | Job thực tế bắt đầu muộn bao lâu so với lịch? |
| **source_to_mv_lag** | Thay đổi nguồn mất bao lâu mới xuất hiện ở MV? |
| **row_count / row_delta** | Số hàng MV tăng giảm có hợp lý không? |
| **reconciliation_difference** | Kết quả MV có khớp với truy vấn nguồn tại một mốc kiểm chứng không? |
| **refresh resource usage** | CPU, I/O, dung lượng tạm, khóa chờ có ảnh hưởng dịch vụ không? |

Không dùng chỉ số `MAX(sales_date)` trong MV để thay thế `last_successful_refresh`: một báo cáo doanh thu ngày cũ có thể vừa được refresh thành công dù ngày bán lớn nhất không đổi.

## 11. Đối soát: kết quả MV có khớp nguồn không?

Một bước kiểm thử sau refresh là **so sánh với truy vấn nguồn được tính bằng cùng quy tắc**.

Với bộ dữ liệu mẫu, tổng doanh thu đơn đã thanh toán từ nguồn:

```sql
SELECT
    COUNT(*) AS paid_order_count,
    COALESCE(SUM(total_vnd), 0) AS total_vnd
FROM mv_demo.orders
WHERE status = 'PAID';
```

Sau các thay đổi ở mục 3.4 và refresh thành công, kết quả nguồn là:

| paid_order_count | total_vnd |
|---:|---:|
| 3 | 410.000 |

Từ MV:

```sql
SELECT
    COALESCE(SUM(paid_order_count), 0) AS paid_order_count,
    COALESCE(SUM(total_vnd), 0) AS total_vnd
FROM mv_demo.mv_paid_sales_daily;
```

Nếu nguồn và MV phản ánh **cùng một trạng thái dữ liệu** và định nghĩa chưa đổi, hai kết quả kỳ vọng là **3** và **410.000**.

### 11.1. Bẫy khi đối soát trong hệ thống đang ghi liên tục

Nếu chạy truy vấn nguồn lúc 10:00:05 và truy vấn MV lúc 10:00:10, dữ liệu nguồn có thể đã thay đổi giữa hai lần. Chênh lệch khi đó **không tự chứng minh MV tính sai**; có thể chỉ là độ trễ refresh hoặc hai snapshot khác nhau.

Để đối soát đáng tin cậy:

- Chọn mốc dữ liệu nguồn ổn định hoặc có high-water mark.
- Kiểm soát phiên bản/batch được dùng để refresh.
- Dùng công thức giống nhau ở nguồn và MV.
- Kiểm tra cả **nhóm dữ liệu**, không chỉ tổng toàn bảng (hai sai lệch trái dấu có thể triệt tiêu).
- Xác định trường hợp dữ liệu đến muộn, hoàn tiền, sửa ngày và thay đổi trạng thái.
- Ghi nhận sai lệch kèm thời điểm và trạng thái job, không tự sửa MV bằng DML.

### 11.2. Dữ liệu đến muộn làm thay đổi cả ngày cũ

Giả sử hôm nay hệ thống nhận được một giao dịch `PAID` có `order_date` của **tháng trước**, hoặc một đơn đã thanh toán bị hoàn tiền và đổi trạng thái. Lần refresh đầy đủ tiếp theo có thể **làm thay đổi kết quả của ngày cũ**.

Do đó, không thể suy rằng “hôm qua đã refresh nên báo cáo hôm qua không còn thay đổi”. Nếu doanh nghiệp chốt sổ theo kỳ, cần định nghĩa quy tắc **đóng kỳ, điều chỉnh số liệu, phiên bản báo cáo** riêng. MV không tự thực thi chính sách chốt sổ.

## 12. Chỉ mục, hiệu năng và chi phí lưu trữ

Materialized view có dữ liệu vật lý, nên có thể tạo chỉ mục phục vụ truy vấn đọc:

```sql
CREATE INDEX idx_mv_paid_sales_customer_date
ON mv_demo.mv_paid_sales_daily (customer_id, sales_date DESC);
```

Chỉ mục thứ hai này có thể hữu ích khi thường truy vấn doanh thu theo một khách hàng qua nhiều ngày. Nó phục vụ **hiệu năng đọc**, khác với chỉ mục duy nhất ở mục 6.3 được dùng để hỗ trợ `CONCURRENTLY`.

### 12.1. Lợi ích đọc phải đo được

Giả sử dashboard chỉ cần:

```sql
SELECT sales_date, total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE customer_id = 101
ORDER BY sales_date DESC
LIMIT 30;
```

Truy vấn này có thể đọc ít hàng hơn so với tổng hợp trực tiếp hàng triệu đơn. Nhưng mức lợi ích thực phụ thuộc **số hàng của MV, chỉ mục, kích thước nguồn và kế hoạch truy vấn**.

Có thể so sánh bằng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT sales_date, total_vnd
FROM mv_demo.mv_paid_sales_daily
WHERE customer_id = 101
ORDER BY sales_date DESC
LIMIT 30;
```

`EXPLAIN ANALYZE` thực sự thực thi truy vấn; với `SELECT` thuần này thường phù hợp để đo trong môi trường kiểm thử, nhưng cần cẩn trọng nếu áp dụng cho SQL có tác dụng phụ hoặc tải sản xuất.

### 12.2. Refresh cũng tiêu thụ tài nguyên

Chi phí có thể gồm:

- Chạy lại truy vấn nguồn, bao gồm JOIN, lọc, tổng hợp và sắp xếp cần thiết.
- Ghi dữ liệu kết quả đã nạp.
- Duy trì chỉ mục trên MV.
- I/O, CPU, bộ nhớ và dung lượng tạm.
- Khóa và chờ khi có truy vấn hoặc refresh khác.
- Ảnh hưởng đến sao lưu, phục hồi và các kế hoạch bảo trì.

Một MV có thể giúp 1.000 truy vấn báo cáo nhanh hơn nhưng lại refresh quá tốn kém nếu làm mới mỗi vài giây. Cần cân bằng **lợi ích trên lượt đọc** với **tổng chi phí của các lần refresh**.

### 12.3. Materialized view có tự thay thế chỉ mục ở bảng nguồn?

Không. Truy vấn định nghĩa MV vẫn cần đọc **bảng nguồn** khi refresh. Chỉ mục ở nguồn có thể vẫn hữu ích; chỉ mục ở MV phục vụ truy vấn trên **kết quả đã lưu** và cơ chế refresh.

Đôi khi tối ưu truy vấn nguồn, tăng chọn lọc hoặc tạo chỉ mục hợp lý giúp không cần MV. Chỉ thêm MV sau khi xác định rõ nút thắt hiệu năng.

### 12.4. Không dựa vào thứ tự khi đọc

Ngay cả khi truy vấn định nghĩa MV có `ORDER BY`, PostgreSQL **không bảo đảm** kết quả sau những lần refresh giữ thứ tự đó. Muốn thứ tự khi hiển thị, luôn viết `ORDER BY` trong câu `SELECT` đọc MV.

## 13. Quyền, sở hữu, phụ thuộc và thay đổi lược đồ

### 13.1. Quyền đọc MV khác quyền đọc bảng nguồn

Trong PostgreSQL, MV là một đối tượng có chủ sở hữu và quyền truy cập riêng. Tùy chính sách, có thể cho vai trò báo cáo đọc **chỉ MV** mà không cấp trực tiếp `SELECT` toàn bộ bảng nguồn.

Ví dụ minh họa (tài khoản quản trị có quyền phù hợp):

```sql
CREATE ROLE sales_report_reader NOLOGIN;

GRANT USAGE ON SCHEMA mv_demo
TO sales_report_reader;

GRANT SELECT ON mv_demo.mv_paid_sales_daily
TO sales_report_reader;
```

Cấp quyền `SELECT` trên MV **không đồng nghĩa** vai trò được quyền tự refresh hoặc thay đổi định nghĩa MV. Quyền chạy refresh phụ thuộc **chủ sở hữu/quyền bảo trì và phiên bản PostgreSQL**, cần kiểm tra trên hệ thống sử dụng. Không cấp quyền quản trị rộng cho tài khoản báo cáo chỉ để nó đọc MV.

### 13.2. MV có phụ thuộc đối tượng nguồn

Truy vấn định nghĩa MV tham chiếu bảng/cột nguồn. Khi muốn đổi tên, xóa hoặc thay đổi kiểu cột nguồn, các phụ thuộc có thể ảnh hưởng đến thao tác DDL. Có thể cần thay đổi hoặc tạo lại MV theo trình tự phù hợp.

**Không dùng `DROP ... CASCADE` tùy tiện** chỉ để vượt qua lỗi phụ thuộc; nó có thể xóa cả đối tượng báo cáo đang được dịch vụ khác sử dụng.

### 13.3. Khi đổi công thức báo cáo

Ví dụ chuyển từ “tổng đơn PAID” sang “doanh thu sau hoàn tiền”. Công thức mới có thể cần bảng hoàn tiền và quy tắc ngày ghi nhận. Không nên thay định nghĩa mà vẫn giữ tên chỉ số cũ nếu người dùng sẽ hiểu nhầm dữ liệu.

Quy trình thường cần:

1. Chốt định nghĩa chỉ số và quy tắc dữ liệu lịch sử.
2. Thử truy vấn nguồn mới trên dữ liệu thật/đại diện.
3. Chuẩn bị migration của MV, chỉ mục, quyền và ứng dụng đọc.
4. Nạp lại/refresh theo lịch bảo trì hoặc tạo song song phiên bản mới.
5. Đối soát, chuyển ứng dụng sang kết quả mới rồi dọn đối tượng cũ có kiểm soát.

Với PostgreSQL, chỉnh định nghĩa truy vấn của materialized view thường cần **tái tạo đối tượng** hoặc dùng quy trình dựng đối tượng thay thế, chứ không giả định có thể thay `SELECT` bằng mọi lệnh hỗ trợ cho view thông thường.

## 14. Khác biệt giữa các hệ quản trị

**Materialized view** là khái niệm chung, nhưng **cơ chế làm mới** không giống nhau trên mọi sản phẩm.

| Hệ quản trị | Cách tiếp cận phổ biến | Điểm cần lưu ý |
|---|---|---|
| **PostgreSQL** | `CREATE MATERIALIZED VIEW` và `REFRESH MATERIALIZED VIEW`; có `CONCURRENTLY` khi đủ điều kiện | Refresh tích hợp tính lại kết quả; không tự làm mới theo từng DML nguồn |
| **Oracle Database** | Materialized view có các chế độ làm mới như COMPLETE hoặc FAST tùy khả năng, có thể thiết lập theo yêu cầu/commit trong trường hợp phù hợp | FAST refresh có điều kiện về truy vấn, log và cấu hình; không mặc định mọi MV đều dùng được |
| **SQL Server** | Thường dùng **indexed view** với yêu cầu `SCHEMABINDING` và chỉ mục duy nhất phù hợp | Duy trì kết quả theo cơ chế của indexed view, khác lịch `REFRESH` toàn bộ của PostgreSQL |
| **MySQL** | Không có materialized view tổng quát tích hợp theo cùng cú pháp PostgreSQL trong các phiên bản thông dụng | Thường tự duy trì bảng tổng hợp hoặc dùng hệ thống bên ngoài; kiểm tra phiên bản/sản phẩm cụ thể |
| **SQLite** | Không có đối tượng MV tích hợp kiểu PostgreSQL | Có thể dùng bảng dẫn xuất, trigger hoặc quy trình refresh do ứng dụng quản lý |

Không sao chép nguyên `REFRESH MATERIALIZED VIEW CONCURRENTLY` sang SQL Server hoặc MySQL và kỳ vọng hoạt động. Khi thiết kế hệ thống đa DBMS, cần xác định **ngữ nghĩa làm mới, mức hỗ trợ gia tăng, giao dịch, chỉ mục và chi phí** của từng nền tảng.

## 15. Quy trình ra quyết định trước khi tạo MV

Một quy trình thực dụng:

1. **Xác định truy vấn cần tối ưu:** báo cáo nào, tần suất bao nhiêu, có JOIN/GROUP BY tốn kém ở đâu?
2. **Đo trên dữ liệu đại diện:** thời gian truy vấn nguồn, chỉ mục hiện có, kế hoạch `EXPLAIN`, tải giờ cao điểm.
3. **Định nghĩa kết quả:** một hàng MV đại diện cho gì? Khóa logic là tổ hợp cột nào?
4. **Định nghĩa độ mới:** nguồn commit thì cần thấy kết quả trong bao lâu? SLA áp dụng cho phần trăm yêu cầu nào?
5. **Chọn refresh mode:** thông thường hay `CONCURRENTLY`; unique index có hợp lệ không?
6. **Chọn lịch và phụ thuộc:** refresh sau batch, theo phút hay sự kiện; có MV khác phụ thuộc không?
7. **Thiết kế vận hành:** ai chạy, quyền nào, job timeout, retry, báo lỗi, theo dõi khóa và dung lượng?
8. **Thiết kế đối soát:** so nguồn và MV theo cùng mốc, xem xét sửa dữ liệu cũ và dữ liệu đến muộn.
9. **Kiểm thử lỗi:** nguồn không sẵn sàng, refresh thất bại, hai job chồng lịch, index trùng, MV chưa populated.
10. **Đánh giá lại:** nếu lợi ích đọc nhỏ hoặc độ trễ không đạt, cân nhắc view thường, chỉ mục nguồn, bảng tổng hợp khác hoặc kiến trúc cập nhật gia tăng.

### Ma trận lựa chọn nhanh

| Yêu cầu | Hướng có thể hợp lý | Vì sao |
|---|---|---|
| Truy vấn nguồn đã nhanh, cần dữ liệu mới theo giao dịch | `SELECT`/VIEW thông thường | Tránh lưu và refresh dữ liệu trùng |
| Dashboard tổng hợp nặng, chấp nhận chậm vài phút | MATERIALIZED VIEW + lịch refresh | Đọc kết quả đã tính |
| Dashboard phải tiếp tục đọc khi refresh | MV populated + unique index + `CONCURRENTLY` | Giảm chặn đọc trong lúc làm mới |
| Đọc phải phản ánh từng giao dịch mới lập tức | Truy vấn nguồn hoặc bảng dẫn xuất duy trì đồng bộ có kiểm soát | Refresh toàn bộ theo lịch có thể không đủ mới |
| Dòng sự kiện cập nhật liên tục ở quy mô lớn | Thiết kế gia tăng/stream processing phù hợp | Tránh refresh toàn bộ quá thường xuyên |
| Cần khóa sổ và tái dựng báo cáo lịch sử | Bảng snapshot/chốt kỳ có phiên bản hoặc mô hình kho dữ liệu | MV tự nó không đóng băng kỳ báo cáo |

## 16. Các lỗi thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “MV là view nhưng tự luôn luôn mới.” | PostgreSQL MV lưu kết quả ở lần nạp/refresh gần nhất, không tự theo kịp DML nguồn. |
| “Đổi bảng nguồn thì MV đổi cùng lúc.” | Không, cần refresh theo chính sách. |
| “WITH NO DATA tạo MV rỗng và có thể SELECT bình thường.” | Trong PostgreSQL, MV chưa populated không được đọc như MV đã nạp. |
| “CONCURRENTLY nghĩa là cập nhật gia tăng từng hàng.” | Không; nó ưu tiên khả năng đọc song song khi refresh, không đồng nghĩa incremental refresh. |
| “Chỉ cần có một index bất kỳ là CONCURRENTLY chạy.” | Cần **unique index phù hợp**, trên cột, bao phủ mọi hàng. |
| “Unique index trên ngày là đủ.” | Nếu có nhiều khách cùng ngày, ngày không duy nhất; cần khóa đúng mức hạt dữ liệu. |
| “REFRESH CONCURRENTLY nhanh hơn REFRESH thường trong mọi trường hợp.” | Không chắc; cần đo thời gian, tải và độ chặn đọc. |
| “Lịch 15 phút bảo đảm dữ liệu không trễ hơn 15 phút.” | Không; còn thời gian thực thi, đợi lịch, retry và thời điểm snapshot. |
| “Refresh thành công chứng minh mọi thay đổi đến lúc hoàn tất đã có trong MV.” | Không; giao dịch commit sau snapshot của lần refresh có thể bị lỡ. |
| “MAX(ngày dữ liệu) là thời điểm refresh.” | Không; ngày nghiệp vụ và thời gian làm mới là hai khái niệm khác nhau. |
| “MV có index nên bảng nguồn không cần index.” | Refresh vẫn đọc nguồn; chỉ mục của hai phía phục vụ mục đích khác nhau. |
| “Đọc qua MV luôn phải nhanh hơn đọc trực tiếp.” | Không; truy vấn nguồn có thể đã tối ưu tốt, MV có thêm chi phí. |
| “MV là nguồn sự thật để sửa báo cáo bằng UPDATE.” | MV PostgreSQL là kết quả dẫn xuất; sửa nguồn/công thức rồi refresh. |
| “Cùng tên materialized view thì mọi DBMS có cùng cách refresh.” | Oracle, PostgreSQL, SQL Server và các hệ khác có hành vi và giới hạn riêng. |

## 17. Bài tập tự kiểm tra

**Câu 1.** View thông thường và materialized view PostgreSQL khác nhau thế nào về việc lưu dữ liệu kết quả?

**Câu 2.** Với dữ liệu mẫu ở phần 3, vì sao đơn `1002` không xuất hiện trong doanh thu ban đầu?

**Câu 3.** MV ban đầu cho khách 101 có tổng 270.000 VND. Sau khi đơn `1002` được thanh toán và tên đổi thành “An Nguyễn”, MV chưa refresh hiển thị gì?

**Câu 4.** Sau khi refresh thành công, khách hàng 101 có bao nhiêu đơn PAID và tổng doanh thu bao nhiêu?

**Câu 5.** `CREATE MATERIALIZED VIEW ... WITH NO DATA` có nghĩa gì? Có thể dùng ngay `REFRESH ... CONCURRENTLY` để nạp lần đầu không?

**Câu 6.** Hai lệnh `REFRESH MATERIALIZED VIEW` và `REFRESH MATERIALIZED VIEW CONCURRENTLY` khác nhau chủ yếu ở đâu?

**Câu 7.** Vì sao unique index trên `(sales_date, customer_id)` hợp lý cho MV minh họa, còn unique index chỉ trên `sales_date` lại không?

**Câu 8.** Một MV đã có index thường trên `customer_id` nhưng không có unique index bao phủ mọi hàng. Nó đủ điều kiện dùng `CONCURRENTLY` chưa?

**Câu 9.** Vì sao lịch refresh mỗi 15 phút không tự bảo đảm báo cáo trễ tối đa 15 phút?

**Câu 10.** `pg_catalog.pg_matviews` cho biết `ispopulated`, nhưng có tự cho biết lần refresh gần nhất thành công vào lúc nào không?

**Câu 11.** Hai MV, B phụ thuộc vào A. Nếu nguồn thay đổi, nên refresh theo thứ tự nào và vì sao?

**Câu 12.** Một báo cáo giao dịch cần dữ liệu mới ngay để quyết định cho phép thanh toán. Có nên đọc MV refresh mỗi 30 phút không?

**Câu 13.** Tại sao đối soát nguồn với MV trong hai thời điểm khác nhau có thể cho kết quả lệch dù công thức đúng?

**Câu 14.** Phân biệt ngày nghiệp vụ lớn nhất trong MV với thời điểm refresh hoàn tất.

**Câu 15.** Nếu refresh quá tốn tài nguyên và dữ liệu nguồn được sửa liên tục, có những hướng thay thế nào?

**Câu 16.** Vì sao không được xem một MV báo cáo kỳ trước là số liệu “đã khóa sổ” chỉ vì nó có dữ liệu lịch sử?

### Đáp án gợi ý

1. VIEW thường lưu định nghĩa truy vấn, kết quả được tính khi đọc; MV lưu **kết quả đã được vật chất hóa** để đọc lại.
2. `1002` có trạng thái `DRAFT`, trong khi truy vấn chỉ tính `status = 'PAID'`.
3. MV vẫn hiện tên **An**, số đơn **1**, tổng **270.000 VND** cho khách 101.
4. **2 đơn**, tổng **320.000 VND**.
5. Tạo định nghĩa và đối tượng nhưng **chưa nạp dữ liệu**; phải refresh thông thường để populated trước, không dùng `CONCURRENTLY` cho lần nạp đầu.
6. `CONCURRENTLY` cho phép tiếp tục đọc MV khi làm mới và cần unique index thích hợp; refresh thường có thể chặn đọc trong lúc thực hiện.
7. Một ngày có thể có **nhiều khách hàng**, nên `sales_date` không duy nhất; cặp ngày–khách hàng xác định một hàng trong kết quả.
8. **Chưa.** PostgreSQL cần unique index chỉ gồm cột và bao phủ tất cả hàng.
9. Vì thời gian thực thi, thời điểm snapshot, chậm lịch và retry có thể làm thay đổi thời điểm dữ liệu thật sự xuất hiện.
10. **Không.** Cần audit/scheduler/monitoring riêng cho lần refresh và độ trễ.
11. **A trước B**, để B tổng hợp từ phiên bản A vừa làm mới.
12. **Không nên**, nếu dữ liệu trễ có thể làm quyết định tài chính sai; dùng nguồn hoặc mô hình cập nhật đáp ứng độ mới yêu cầu.
13. Nguồn có thể thay đổi giữa hai lần truy vấn; hai phép đo không cùng snapshot/batch.
14. Ngày nghiệp vụ lớn nhất nói về **dữ liệu được ghi nhận**, còn thời điểm refresh nói về **công việc làm mới**; chúng không tương đương.
15. Tối ưu truy vấn/chỉ mục nguồn, dùng view thường, bảng tổng hợp duy trì đồng bộ hoặc bất đồng bộ, incremental maintenance/stream processing phù hợp.
16. MV có thể được refresh lại và làm thay đổi số liệu ngày cũ; chốt sổ cần quy tắc đóng kỳ, phiên bản và kiểm soát điều chỉnh riêng.

## Ghi nhớ

- **Materialized view** lưu **kết quả truy vấn** để giảm công việc đọc lặp lại; nó là dữ liệu dẫn xuất, không phải nguồn nghiệp vụ gốc.
- Trong **PostgreSQL**, MV không tự cập nhật khi bảng nguồn đổi; dùng `REFRESH MATERIALIZED VIEW` theo lịch/quy trình được kiểm soát.
- `WITH DATA` nạp ngay, `WITH NO DATA` chưa nạp; `CONCURRENTLY` chỉ phù hợp với MV populated có **unique index hợp lệ**.
- **CONCURRENTLY** giúp khả năng đọc trong khi refresh, nhưng không đồng nghĩa incremental refresh hoặc dữ liệu tức thời.
- Thiết kế MV phải có **SLA độ mới**, lịch refresh, quyền, chỉ mục, giám sát lỗi và đối soát với nguồn.
- Chọn MV sau khi đo hiệu năng và đánh giá chi phí refresh, tính nhất quán, nhu cầu lịch sử và đặc tính của DBMS đang dùng.
