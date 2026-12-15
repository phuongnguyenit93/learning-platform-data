# Phi chuẩn hóa là gì và khi nào nên cân nhắc

Một hệ thống thương mại điện tử ban đầu lưu **khách hàng**, **đơn hàng** và **dòng sản phẩm** trong các bảng riêng. Cấu trúc này giúp mỗi thông tin có một nơi quản lý rõ ràng, nhưng trang thống kê có thể phải `JOIN` nhiều bảng, tính `SUM` trên hàng triệu dòng rồi trả kết quả mỗi lần người dùng mở trang. Nếu một bảng tổng hợp đã lưu sẵn doanh thu theo khách hàng, thao tác đọc có thể đơn giản hơn — đổi lại, hệ thống phải bảo đảm bảng tổng hợp không bị sai khi có đơn mới, hủy đơn, sửa số lượng hoặc hoàn tiền.

Đó là lý do **phi chuẩn hóa (denormalization)** được cân nhắc trong thiết kế dữ liệu. Phi chuẩn hóa không phải là bỏ qua chất lượng lược đồ; đó là **chủ động đưa vào dữ liệu dư thừa hoặc dữ liệu tính sẵn để phục vụ một cách truy cập cụ thể**, đồng thời chấp nhận và quản lý chi phí đồng bộ.

Bài thuộc chương **Phi chuẩn hóa** của module **DATABASE_FUNDAMENTALS**. Nội dung liên hệ trực tiếp tới mô hình quan hệ và phi quan hệ, chuẩn hóa, SQL, khóa, ràng buộc, giao dịch, truy cập đồng thời, chỉ mục và vận hành kho dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa phi chuẩn hóa và phân biệt nó với thiết kế quan hệ chuẩn hóa.
2. Nêu được những kỹ thuật thông dụng: **sao chép thuộc tính**, **lưu kết quả tính toán**, **bảng tổng hợp**, **materialized view** và **mô hình đọc chuyên biệt**.
3. Phân tích đánh đổi giữa tốc độ đọc, chi phí ghi, dung lượng lưu trữ, mức nhất quán và vận hành.
4. Nhận diện sự khác nhau giữa **bản sao của thông tin hiện tại** và **giá trị lịch sử có ngữ nghĩa riêng**.
5. Xây dựng ví dụ PostgreSQL từ bảng chuẩn hóa tới bảng tổng hợp và giá trị được lưu sẵn.
6. Đề xuất cách cập nhật, kiểm thử đối soát và theo dõi độ trễ dữ liệu.
7. Quyết định **khi nào nên**, **khi nào chưa nên** phi chuẩn hóa dựa trên truy vấn và số liệu thực tế.

## 2. Phi chuẩn hóa là gì?

**Chuẩn hóa (normalization)** là quá trình tổ chức dữ liệu dựa trên khóa, quan hệ và phụ thuộc hàm để giảm dư thừa không cần thiết, hạn chế bất thường khi thêm, sửa hoặc xóa. Ví dụ, tên phòng ban được lưu ở bảng `departments`; bảng `employees` chỉ giữ `department_id` làm khóa ngoại.

**Phi chuẩn hóa (denormalization)** là việc **cố ý duy trì một biểu diễn dữ liệu đã được sao chép, kết hợp hoặc tính sẵn từ thông tin khác**, thường để một số truy vấn không phải kết hợp hay tính toán lại toàn bộ nguồn dữ liệu.

Ví dụ với các bảng chuẩn hóa:

```text
CUSTOMERS(customer_id, full_name)
ORDERS(order_id, customer_id, status)
ORDER_ITEMS(order_id, line_no, quantity, unit_price)
```

Có thể tạo thêm:

```text
CUSTOMER_PAID_METRICS(
    customer_id,
    paid_order_count,
    paid_amount,
    refreshed_at
)
```

Dữ liệu của `CUSTOMER_PAID_METRICS` **có thể tính ra** từ `ORDERS` và `ORDER_ITEMS`. Vì vậy, nó tạo ra một **bản sao dẫn xuất** cần làm mới. Nếu không quản lý quá trình cập nhật, bảng thống kê có thể nói khách hàng đã thanh toán 2 đơn trong khi các bảng nguồn chỉ còn 1 đơn hợp lệ.

> **Ý chính:** Phi chuẩn hóa là một **đánh đổi có chủ đích** để tối ưu truy cập; nó không tự làm dữ liệu đúng hơn, cũng không bảo đảm truy vấn nhanh hơn trong mọi tình huống.

### Phi chuẩn hóa không đồng nghĩa với “bỏ khóa ngoại”

Việc tạo một cột tính sẵn hoặc bảng tổng hợp **không bắt buộc** phải xóa `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE` hay các ràng buộc đang bảo vệ dữ liệu nguồn. Trong nhiều hệ thống, các bảng ghi giao dịch vẫn được chuẩn hóa và giữ đầy đủ ràng buộc; chỉ **mô hình đọc** mới phi chuẩn hóa.

Ngược lại, một lược đồ có nhiều cột nhưng thiếu khóa ngoại không tự trở thành “thiết kế phi chuẩn hóa tốt”. Thiếu ràng buộc có thể chỉ là **thiết kế chưa chặt chẽ**.

## 3. Ba khái niệm dễ bị nhầm lẫn

| Khái niệm | Ví dụ | Có cần đồng bộ khi giá trị nguồn thay đổi? |
|---|---|---|
| **Nguồn dữ liệu chuẩn (*source of truth*)** | `customers.full_name` là tên hồ sơ hiện tại | Đây chính là nơi cập nhật chính thức |
| **Bản sao hiện tại được duy trì (*derived copy*)** | `orders.cached_customer_name` phải luôn phản ánh tên hiện tại | **Có**, nếu cam kết luôn phản ánh tên mới |
| **Giá trị lịch sử/snapshot có ngữ nghĩa riêng** | `orders.recipient_name_at_purchase` là tên người nhận lúc đặt hàng | **Không tự động sửa** khi khách hàng đổi tên hồ sơ |

Cả hai cột sao chép và snapshot có thể trông giống nhau trong dữ liệu ban đầu, nhưng **quy tắc cập nhật khác hẳn**.

Ví dụ: khách hàng An đổi tên hồ sơ thành An Nguyễn.

- Nếu giao diện đơn cũ phải hiển thị **tên hồ sơ hiện tại**, bản sao `cached_customer_name` cần được cập nhật theo.
- Nếu đơn cũ phải giữ **tên người nhận đã ghi tại thời điểm đặt hàng** để đối soát giao hàng hoặc pháp lý, `recipient_name_at_purchase` **không nên bị cập nhật** chỉ vì hồ sơ khách thay đổi.

Vì vậy, không thể khẳng định mọi cột có nội dung giống nhau giữa các bảng đều là “dữ liệu dư thừa sai”. Phải xác định **ngữ nghĩa và thời điểm áp dụng** trước khi quyết định chuẩn hóa hoặc phi chuẩn hóa.

## 4. Vì sao phi chuẩn hóa có thể cải thiện truy vấn?

Trong một lược đồ chuẩn hóa, truy vấn có thể cần:

- Nối nhiều bảng bằng `JOIN` để lấy thuộc tính từ các thực thể liên quan.
- Tổng hợp số lượng lớn hàng bằng `COUNT`, `SUM`, `AVG` hoặc `GROUP BY`.
- Thực hiện các phép tính lặp lại cho cùng một tập dữ liệu ít thay đổi.
- Đọc qua nhiều phân vùng, hệ thống hoặc dịch vụ trước khi trả kết quả.
- Truy vấn cùng một cấu trúc báo cáo lặp lại nhiều lần với yêu cầu độ trễ thấp.

Phi chuẩn hóa có thể biến một truy vấn phức tạp thành **tra một hàng hoặc một tập nhỏ các hàng đã tính sẵn**. Nhưng để tạo và duy trì các hàng ấy, hệ thống phải **làm thêm việc khi dữ liệu thay đổi**, hoặc chấp nhận một khoảng thời gian kết quả bị cũ.

### Minh họa đường đi của dữ liệu

```mermaid
flowchart TD
    W["Lệnh ghi đơn hàng"] --> S["Bảng giao dịch chuẩn hóa"]
    S --> Q["Truy vấn trực tiếp: JOIN + GROUP BY"]
    S --> U["Cập nhật/đồng bộ biểu diễn đọc"]
    U --> D["Bảng tổng hợp hoặc materialized view"]
    D --> R["Truy vấn đọc ngắn và có mục tiêu"]
    Q --> C["Kết quả người dùng"]
    R --> C
```

Hai đường truy vấn có thể cùng tồn tại. Ví dụ, báo cáo giao dịch tài chính cần số liệu chính xác tại thời điểm chốt sẽ đọc từ dữ liệu nguồn hoặc một bản tổng hợp được bảo đảm nhất quán theo thiết kế; bảng điều khiển cập nhật theo phút có thể chấp nhận độ trễ nhỏ được công bố rõ.

## 5. Những kiểu phi chuẩn hóa thường gặp

### 5.1. Sao chép thuộc tính để tránh đọc thêm bảng

Ví dụ bảng `orders` có thêm `customer_display_name_cached` để danh sách đơn không phải nối `customers` chỉ nhằm lấy tên hiển thị.

**Lợi ích có thể có:** giảm một số lần tra cứu hoặc truy vấn kết hợp theo mẫu truy cập xác định.

**Chi phí:** khi đổi tên khách hàng, phải cập nhật bản sao trong nhiều đơn hoặc chấp nhận tên hiển thị chậm cập nhật. Nếu một khách có hàng triệu đơn, việc cập nhật hàng loạt có thể rất tốn kém.

Đừng mặc định rằng một `JOIN` đơn giản theo khóa chính là nút thắt. Hãy kiểm tra chỉ mục, kế hoạch truy vấn và số liệu trước.

### 5.2. Lưu kết quả tính toán ở cùng hàng

Ví dụ đơn hàng lưu `cached_total` bên cạnh các dòng `quantity * unit_price`. Trang danh sách đơn có thể đọc tổng tiền mà không tính lại từ `order_items`.

**Rủi ro:** thêm, sửa, xóa dòng, thay giá, áp dụng giảm giá hoặc hoàn tiền đều có thể ảnh hưởng tổng; cần định nghĩa rõ **công thức tổng tiền** và các sự kiện khiến cache phải được cập nhật.

### 5.3. Bảng tổng hợp (*summary/aggregate table*)

Ví dụ:

```text
DAILY_SALES(sale_date, store_id, order_count, paid_amount)
```

Mỗi hàng là tổng hợp theo một ngày và một cửa hàng. Hữu ích cho dashboard, nhưng phải định nghĩa:

- Ngày theo múi giờ nào?
- Tính theo thời điểm đặt, thanh toán hay giao hàng?
- Đơn hủy, hoàn tiền, thanh toán một phần được tính thế nào?
- Dữ liệu đến muộn có được sửa lại tổng của ngày cũ không?

Một bảng tổng hợp chỉ đáng tin cậy khi **định nghĩa chỉ số và logic cập nhật** được ghi rõ, không phải chỉ vì có tên cột `paid_amount`.

### 5.4. Materialized view

**Materialized view** lưu kết quả của truy vấn thay vì tính lại trên mỗi lần đọc. Đây là một dạng biểu diễn dẫn xuất.

Khác với **view thông thường**, materialized view có dữ liệu vật lý và yêu cầu chiến lược **refresh** phù hợp. Không thể suy ra rằng mọi RDBMS tự cập nhật materialized view sau từng thao tác ghi. Một số sản phẩm có hỗ trợ cập nhật gia tăng hoặc cơ chế tự động trong những điều kiện riêng, nhưng cần kiểm chứng theo sản phẩm và phiên bản.

### 5.5. Mô hình đọc chuyên biệt, search index và cache

Một hệ thống có thể duy trì:

- **Read model/CQRS projection:** một biểu diễn riêng cho truy vấn đọc, nhận thay đổi từ nguồn giao dịch.
- **Search index:** dữ liệu được lập chỉ mục tìm kiếm toàn văn từ các bản ghi nguồn.
- **Cache:** bản sao có thể mất hiệu lực hoặc hết hạn, giúp giảm tải truy vấn lặp.
- **Document embedding:** tài liệu chứa các phần dữ liệu liên quan thường được đọc cùng nhau.

Không phải tất cả các giải pháp này đều là “một bảng SQL phi chuẩn hóa” theo nghĩa hẹp, nhưng chúng chia sẻ vấn đề nền tảng: **dữ liệu dẫn xuất có thể lệch so với nguồn và cần có chiến lược cập nhật**.

### 5.6. Mô hình phân tích: lược đồ sao

Trong kho dữ liệu, **star schema** gồm bảng sự kiện (*fact*) và các bảng chiều (*dimension*) phục vụ tổng hợp theo sản phẩm, thời gian, vùng hoặc khách hàng. Một số thuộc tính trong dimension được giữ cùng nhau để truy vấn đơn giản và giảm số lần `JOIN`, dù mô hình đó không nhất thiết đạt cùng mức chuẩn hóa như hệ OLTP.

Không nên nhầm **mô hình sao** với việc gộp tất cả dữ liệu giao dịch vào một bảng cực rộng. Kho dữ liệu còn cần quản lý lịch sử, định nghĩa chỉ số, dữ liệu đến muộn và chất lượng đồng bộ.

## 6. Ví dụ xuyên suốt: bán hàng với bảng chuẩn hóa

Bắt đầu từ lược đồ dùng cho các giao dịch đơn hàng. Các câu lệnh dưới đây dùng **PostgreSQL**, chạy trong một cơ sở dữ liệu thực hành trống để tránh trùng tên bảng.

### 6.1. Tạo bảng nguồn

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ở mô hình này:

- `customers` lưu tên hồ sơ khách hàng một lần.
- `orders` lưu thông tin đơn và trạng thái thanh toán.
- `order_items` lưu các dòng và **đơn giá tại thời điểm giao dịch**.
- Tổng tiền dòng được suy ra bằng `quantity * unit_price`; chưa lưu bản sao tổng trên hàng đơn.

Trong hệ thực tế, nghiệp vụ có thể thêm thuế, chiết khấu, phí vận chuyển, hoàn tiền và giá có nhiều loại tiền tệ. Ví dụ chọn công thức đơn giản để tập trung vào **phi chuẩn hóa**, không xem `SUM(quantity * unit_price)` là công thức đúng cho mọi sản phẩm.

### 6.2. Dữ liệu mẫu

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID'),
    (1002, 101, DATE '2026-12-02', 'NEW'),
    (1003, 102, DATE '2026-12-03', 'PAID');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price)
VALUES
    (1001, 1, 2, 100),
    (1001, 2, 1,  50),
    (1002, 1, 1,  80),
    (1003, 1, 1, 120);
```

Tổng tiền theo dòng:

| order_id | Tính toán | Tổng theo dòng |
|---:|---|---:|
| 1001 | `2 × 100 + 1 × 50` | 250 |
| 1002 | `1 × 80` | 80 |
| 1003 | `1 × 120` | 120 |

Vì `1002` có trạng thái `NEW`, tổng doanh thu **đã thanh toán** của An hiện là **250**, không phải 330.

### 6.3. Truy vấn tổng hợp trực tiếp từ bảng nguồn

Mục tiêu: đếm số đơn đã thanh toán và tổng giá trị các dòng của từng khách, **kể cả khách chưa có đơn đã thanh toán**.

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_amount
    FROM orders AS o
    JOIN order_items AS i
      ON i.order_id = o.order_id
    WHERE o.status = 'PAID'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(p.order_id) AS paid_order_count,
    COALESCE(SUM(p.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN paid_order_totals AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Kết quả:

| customer_id | full_name | paid_order_count | paid_amount |
|---:|---|---:|---:|
| 101 | An | 1 | 250.00 |
| 102 | Bình | 1 | 120.00 |
| 103 | Chi | 0 | 0.00 |

**Vì sao phải tổng hợp theo đơn trước?** Nếu `JOIN` thẳng `orders` với `order_items` rồi `COUNT(o.order_id)`, một đơn có nhiều dòng sẽ xuất hiện nhiều lần và dễ bị **đếm trùng**. Ở ví dụ, đơn 1001 có hai dòng, nhưng vẫn chỉ là **một đơn**.

Truy vấn minh họa giả định đơn ở trạng thái `PAID` có ít nhất một dòng sản phẩm. Nếu nghiệp vụ cho phép đơn `PAID` không có dòng, cần chỉnh cách tạo tập đơn tổng hợp, ví dụ dùng `LEFT JOIN` ở tầng đơn để đếm đúng cả đơn rỗng.

### 6.4. Trước khi phi chuẩn hóa, hãy thử tối ưu nguồn

Lược đồ chuẩn hóa chưa chắc chậm. Hãy đo với dữ liệu gần thực tế, kiểm tra truy vấn và chỉ mục có liên quan. Ví dụ:

```sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
```

Chỉ mục này **có thể** hữu ích cho mẫu truy vấn lọc theo khách hàng và trạng thái, nhưng không bảo đảm cải thiện truy vấn tổng hợp trên **toàn bộ khách hàng**; bộ tối ưu có thể chọn cách quét khác. Trong môi trường đo thử, có thể dùng `EXPLAIN (ANALYZE, BUFFERS)` để xem kế hoạch và chi phí thực thi, nhưng đừng chạy tùy tiện các truy vấn nặng trên hệ sản xuất.

Các hướng cần cân nhắc **trước khi sao chép dữ liệu** gồm: sửa câu SQL bị đếm trùng, giảm số hàng quét, thêm chỉ mục hợp lý, phân trang, giới hạn khoảng thời gian, cache kết quả đọc và điều chỉnh cấu trúc truy vấn. Chỉ phi chuẩn hóa khi biết **nút thắt cụ thể** cần giải quyết.

## 7. Phi chuẩn hóa bằng materialized view trong PostgreSQL

Giả sử dashboard cần đọc tổng doanh thu đã thanh toán theo khách hàng nhiều lần, nhưng không yêu cầu số liệu thay đổi ngay sau **mỗi** lần cập nhật. Có thể lưu kết quả của truy vấn tổng hợp ở **materialized view**.

### 7.1. Tạo biểu diễn đọc đã tính sẵn

```sql
CREATE MATERIALIZED VIEW customer_paid_metrics AS
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        SUM(i.quantity * i.unit_price) AS order_amount
    FROM orders AS o
    JOIN order_items AS i
      ON i.order_id = o.order_id
    WHERE o.status = 'PAID'
    GROUP BY o.order_id, o.customer_id
)
SELECT
    c.customer_id,
    c.full_name,
    COUNT(p.order_id) AS paid_order_count,
    COALESCE(SUM(p.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN paid_order_totals AS p
  ON p.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name;
```

Sau khi tạo, dữ liệu được lưu vật lý trong `customer_paid_metrics`. Có thể tra cứu nhanh theo khách hàng:

```sql
CREATE UNIQUE INDEX customer_paid_metrics_customer_pk
ON customer_paid_metrics (customer_id);

SELECT customer_id, full_name, paid_order_count, paid_amount
FROM customer_paid_metrics
WHERE customer_id = 101;
```

Kết quả hiện tại của An là `paid_order_count = 1` và `paid_amount = 250.00`.

**Lưu ý:** biểu diễn này lặp cả `full_name` từ bảng khách hàng. Đổi tên khách sau lần làm mới gần nhất cũng có thể khiến tên trong view **chưa cập nhật**.

### 7.2. Quan sát dữ liệu cũ

Thực hiện:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1002;
```

Từ bảng nguồn, An nay có hai đơn đã thanh toán, với tổng `250 + 80 = 330`. Tuy nhiên, **materialized view PostgreSQL không tự làm mới sau lệnh UPDATE**. Đọc ngay:

```sql
SELECT customer_id, paid_order_count, paid_amount
FROM customer_paid_metrics
WHERE customer_id = 101;
```

vẫn có thể thấy **1 đơn và 250.00** — giá trị tại lần làm mới trước.

### 7.3. Làm mới dữ liệu

```sql
REFRESH MATERIALIZED VIEW customer_paid_metrics;
```

Sau khi refresh hoàn tất, đọc lại sẽ thấy **2 đơn và 330.00** cho khách 101.

PostgreSQL cũng có tùy chọn:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY customer_paid_metrics;
```

Tùy chọn `CONCURRENTLY` có những điều kiện riêng, trong đó cần **một chỉ mục `UNIQUE` đáp ứng yêu cầu** trên materialized view đã có dữ liệu. Ví dụ đã tạo chỉ mục duy nhất theo `customer_id` ở bước trước. Cơ chế này giúp tránh chặn một số thao tác đọc theo cách làm mới thông thường, nhưng **không miễn phí** và không đồng nghĩa có thể cập nhật vô hạn số lần đồng thời.

### 7.4. Thiết kế quy trình làm mới

Để vận hành được, cần xác định:

- **Tần suất refresh:** sau sự kiện, mỗi vài phút, hàng giờ hay theo chu kỳ báo cáo?
- **Ngưỡng dữ liệu cũ chấp nhận được:** dashboard được trễ tối đa bao lâu?
- **Chi phí refresh:** truy vấn tính lại toàn bộ có phù hợp với quy mô dữ liệu không?
- **Giám sát:** lần refresh gần nhất thành công hay thất bại? Dữ liệu báo cáo có lệch nguồn quá mức không?
- **Độ tin cậy:** nếu refresh thất bại hoặc bị trễ, giao diện hiển thị thời điểm làm mới cuối và xử lý số liệu cũ như thế nào?

Ví dụ phía trên dùng **refresh toàn bộ** để minh họa. Với tập dữ liệu lớn, có thể đánh giá cập nhật gia tăng bằng bảng tổng hợp riêng hoặc công cụ phù hợp, nhưng đổi lại logic duy trì phức tạp hơn.

## 8. Phi chuẩn hóa bằng cột tổng tiền lưu sẵn

Materialized view phù hợp khi chấp nhận dữ liệu cập nhật theo đợt. Một nhu cầu khác là **danh sách đơn hàng** thường xuyên phải hiển thị tổng tiền, và tổng này cần được cập nhật **cùng giao dịch** sửa dòng hàng.

Ta có thể thêm `cached_total` vào `orders`. Đây là **giá trị dẫn xuất** từ `order_items`, không thay thế các dòng giao dịch làm nguồn chính.

### 8.1. Thêm cột và nạp giá trị ban đầu

Tiếp tục sử dụng bảng nguồn ở phần 6:

```sql
ALTER TABLE orders
ADD COLUMN cached_total NUMERIC(14, 2) NOT NULL DEFAULT 0
    CHECK (cached_total >= 0);

UPDATE orders AS o
SET cached_total = COALESCE(
    (
        SELECT SUM(i.quantity * i.unit_price)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    0
);
```

Dùng `COALESCE` để đơn chưa có dòng nhận tổng 0. Các đơn 1001, 1002, 1003 lần lượt có `cached_total` là **250, 80, 120**.

Trong hệ đang vận hành, quá trình **backfill** cần được thiết kế để không bỏ sót thay đổi đang xảy ra. Không nên mặc định rằng một lệnh cập nhật lớn chạy đồng thời với ứng dụng sản xuất sẽ luôn để lại dữ liệu nhất quán; cần xem xét thời điểm triển khai, khóa, khối lượng cập nhật và cách chuyển các đường ghi sang cơ chế mới.

### 8.2. Thay đổi dòng hàng và cập nhật bản sao trong một giao dịch

Ví dụ tăng số lượng của dòng 1 thuộc đơn 1001 từ 2 lên 3. Nếu **mọi luồng sửa dòng hàng đều tuân thủ cùng một quy ước khóa theo đơn**, có thể thực hiện:

```sql
BEGIN;

-- Tuần tự hóa các thao tác sửa các dòng của cùng một đơn.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

-- Thay đổi dữ liệu nguồn.
UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

-- Tính lại giá trị dẫn xuất trong cùng giao dịch.
UPDATE orders AS o
SET cached_total = COALESCE(
    (
        SELECT SUM(i.quantity * i.unit_price)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    0
)
WHERE o.order_id = 1001;

COMMIT;
```

Tổng mới của đơn 1001 là **350**: `3 × 100 + 1 × 50`.

**Vì sao khóa hàng đơn trước?** Nếu hai giao dịch cùng sửa các dòng khác nhau và cùng tính lại tổng, việc đọc các thay đổi chưa chốt của phiên kia có thể dẫn tới **bản sao bị ghi đè bằng tổng chưa đầy đủ**. Khóa hàng `orders` theo một **giao thức thống nhất** giúp các thao tác cùng đơn được thực hiện tuần tự khi những luồng ghi đều tuân thủ nó.

Đây là **mẫu minh họa**, không phải giải pháp tự bảo vệ trước mọi đường ghi:

- Phải yêu cầu tất cả thao tác `INSERT`, `UPDATE`, `DELETE` dòng hàng liên quan cùng tuân thủ quy ước.
- Các luồng cập nhật đơn giá, thay đổi cấu trúc tiền, xử lý thuế/giảm giá cũng phải cập nhật tổng theo định nghĩa mới.
- Nếu có giao dịch ở mức cô lập khác hoặc truy cập từ hệ khác, cần kiểm tra hành vi khóa và thứ tự thao tác.
- Cần xử lý lỗi chốt giao dịch, rollback và retry.

Khi tính đúng đắn yêu cầu cao, có thể đóng gói thao tác trong một **dịch vụ ghi duy nhất**, stored procedure được kiểm soát hoặc trigger đã được thiết kế và kiểm thử về tính đồng thời. Dù chọn cách nào, cần chứng minh rằng không có đường ghi “đi tắt” làm cache sai.

### 8.3. Cập nhật cộng dồn và nguy cơ xử lý lại

Một cách khác là cập nhật tổng trực tiếp:

```sql
-- Ví dụ ý tưởng tăng thêm 100 vào tổng của một đơn.
UPDATE orders
SET cached_total = cached_total + 100
WHERE order_id = 1001;
```

Phép cộng bên trong một câu `UPDATE` có thể thực thi nguyên tử trên hàng tương ứng trong RDBMS. Tuy nhiên, nếu một sự kiện “cộng 100” bị gửi **hai lần** do retry, tổng có thể tăng **200**. Nếu sửa hay xóa dòng cũ, hệ thống phải tính **delta** chính xác, không thể lúc nào cũng cộng một lượng dương.

Do đó, khi xử lý sự kiện hay hàng đợi, cần có chiến lược **idempotency** (xử lý lại không làm thay đổi kết quả ngoài ý muốn), nhận diện sự kiện đã xử lý, và đối soát với nguồn.

## 9. Sự đánh đổi giữa đọc, ghi và dung lượng

Phi chuẩn hóa thường **di chuyển công việc** từ đường đọc sang đường ghi hoặc tác vụ làm mới.

| Khía cạnh | Giữ nguồn chuẩn hóa, tính lúc đọc | Có bản sao/tổng hợp phi chuẩn hóa |
|---|---|---|
| **Đọc truy vấn mục tiêu** | Có thể cần `JOIN`, nhóm, tổng hợp | Có thể đọc ít hàng hơn, tính toán ít hơn |
| **Ghi dữ liệu nguồn** | Thường cập nhật các bảng có trách nhiệm rõ | Có thể phải cập nhật thêm bản sao hoặc phát sự kiện |
| **Dung lượng** | Ít giá trị lặp hoặc dẫn xuất hơn | Tốn thêm dung lượng, chỉ mục, log và backup |
| **Nhất quán** | Một nguồn giá trị có thể dễ kiểm tra hơn | Cần quy định khi nào bản sao đồng bộ với nguồn |
| **Độ phức tạp ứng dụng** | Truy vấn đọc có thể phức tạp | Logic ghi, refresh, retry, khôi phục có thể phức tạp |
| **Thay đổi schema/quy tắc** | Sửa cấu trúc nguồn và truy vấn liên quan | Còn phải sửa và backfill các biểu diễn đọc |
| **Khả năng phục hồi** | Có thể phục hồi từ dữ liệu gốc và log | Cần tái tạo/đối soát bản sao sau sự cố |
| **Bảo mật và quyền riêng tư** | Ít bản sao dữ liệu nhạy cảm hơn | Cần quản trị quyền, lưu giữ và xóa ở nhiều nơi |

### Ví dụ định lượng chỉ để minh họa

Giả sử một báo cáo được đọc **2.000 lần/phút**, còn dữ liệu nguồn ảnh hưởng tới báo cáo chỉ thay đổi **5 lần/phút**. Nếu báo cáo nặng và có yêu cầu độ trễ thấp, tính sẵn có thể giảm công việc lặp lại đáng kể.

Nhưng nếu dữ liệu thay đổi **hàng nghìn lần/giây** và ít ai đọc bản tổng hợp, chi phí cập nhật bản sao có thể vượt lợi ích đọc. **Không tồn tại một tỷ lệ đọc/ghi phổ quát** làm ngưỡng bắt buộc để phi chuẩn hóa; kết luận phải dựa trên tải thật, loại truy vấn, yêu cầu nhất quán và cách duy trì dữ liệu.

Một cách lập luận đơn giản:

```text
Lợi ích dự kiến
≈ chi phí truy vấn đọc được tránh
  - chi phí bổ sung khi ghi/refresh
  - chi phí lưu trữ và vận hành
  - chi phí kiểm soát sai lệch dữ liệu
```

Công thức trên là **khung suy nghĩ**, không phải phép đo hiệu năng chính xác. Khi thực hiện đánh giá, cần gắn giá trị đo cụ thể từ hệ thống.

## 10. Nhất quán dữ liệu: cần xác định cam kết trước

Cùng một bảng phi chuẩn hóa có thể được duy trì theo nhiều cách.

### 10.1. Cập nhật đồng bộ trong một giao dịch

Nếu bảng nguồn và bản sao nằm trong cùng RDBMS và cùng phạm vi giao dịch, có thể thay đổi cả hai rồi `COMMIT` cùng nhau.

**Ưu điểm:** khi thiết kế đúng, các thay đổi có thể chốt hoặc rollback như một nhóm theo bảo đảm của hệ quản trị.

**Nhược điểm:** giao dịch ghi nhiều dữ liệu hơn, có thể tăng độ trễ, khóa và nguy cơ xung đột; mọi đường ghi phải cập nhật đủ nơi. Những bất biến nhiều hàng có thể còn cần khóa và mức cô lập phù hợp.

Ví dụ `cached_total` ở phần 8 minh họa cách tiếp cận này.

### 10.2. Cập nhật bất đồng bộ bằng sự kiện

Ứng dụng ghi nguồn trước, sau đó hệ thống đọc nhận sự kiện và cập nhật bản sao.

```mermaid
sequenceDiagram
    participant A as Ứng dụng ghi
    participant DB as CSDL giao dịch
    participant E as Hàng đợi / CDC
    participant P as Bộ cập nhật projection
    participant R as Mô hình đọc
    A->>DB: Ghi đơn hàng
    DB-->>A: Xác nhận giao dịch
    DB->>E: Phát thay đổi đã chốt
    E->>P: Giao sự kiện
    P->>R: Tạo / cập nhật dữ liệu đọc
```

Mô hình này có thể giảm sự phụ thuộc của phản hồi ghi vào hệ thống đọc, nhưng **mô hình đọc sẽ có độ trễ** và cần quản lý lỗi truyền sự kiện.

Các rủi ro vận hành gồm:

- **Mất sự kiện:** nguồn đã thay đổi nhưng projection không biết.
- **Sự kiện trùng:** một sự kiện đến nhiều lần do gửi lại; đếm/cộng dồn có thể bị nhân đôi.
- **Sai thứ tự:** sự kiện cũ đến sau sự kiện mới, ghi đè trạng thái đúng.
- **Lỗi xử lý:** một bản ghi độc hại hoặc sai cấu trúc khiến bộ cập nhật ngừng.
- **Làm lại từ đầu:** khi đổi quy tắc tổng hợp, phải có khả năng xây lại dữ liệu dẫn xuất từ nguồn.

**Transactional outbox** là một mẫu giúp ghi sự kiện cần phát vào bảng outbox **cùng giao dịch** với cập nhật nghiệp vụ, sau đó có bộ phát sự kiện riêng. Nó giải quyết rủi ro “đã ghi DB nhưng chưa phát được sự kiện” tốt hơn so với cố ghi DB và gửi hàng đợi như hai bước độc lập, nhưng **không tự bảo đảm xử lý đúng một lần** ở phía nhận. Consumer vẫn cần idempotency, xác định thứ tự/phiên bản và cơ chế retry.

**CDC (Change Data Capture)** có thể theo dõi thay đổi từ log cơ sở dữ liệu; cơ chế này cũng cần vận hành, kiểm tra schema, độ trễ và logic ánh xạ phù hợp.

### 10.3. Làm mới định kỳ

Materialized view hoặc bảng báo cáo được cập nhật theo lịch là lựa chọn khi báo cáo **được phép chậm**.

Cần nêu rõ trên giao diện hoặc hợp đồng dữ liệu: “Số liệu cập nhật tới 10:00” thay vì trình bày như thể đó là trạng thái tức thời. Một báo cáo được cập nhật mỗi 15 phút vẫn có thể chậm hơn 15 phút nếu tác vụ refresh thất bại; vì thế phải đo **thời điểm dữ liệu nguồn gần nhất đã được phản ánh**, không chỉ đo khoảng cách giữa các lần chạy tác vụ.

### 10.4. Nhất quán cho tiền và dữ liệu quan trọng

Các số liệu như **số dư tài khoản**, **hạn mức tín dụng**, **lượng tồn kho được phép bán** hoặc **trạng thái thanh toán chốt sổ** có thể cần bảo đảm mạnh hơn dashboard. Không nên dùng một bản sao cập nhật chậm để ra quyết định bất khả đảo ngược nếu nghiệp vụ yêu cầu dữ liệu hiện hành.

Ngay cả khi có `cached_total`, nên xác định đâu là **giá trị có thẩm quyền** và quy trình chốt tính đúng tổng. Đối với sổ cái và kế toán, một thiết kế ghi nhận giao dịch bất biến, đối soát và kiểm soát chốt sổ có thể phù hợp hơn việc tùy tiện sửa một số tổng.

## 11. Dữ liệu lệch nhau có thể xuất hiện thế nào?

### 11.1. Sao chép tên khách hàng

Giả sử bảng `orders` giữ `customer_name_cached` nhằm giảm `JOIN`. Khách hàng đổi tên trong `customers`; nếu chỉ sửa bảng nguồn, đơn cũ vẫn hiển thị tên trước khi đổi. Điều này **chỉ là lỗi** nếu bản sao được định nghĩa phải phản ánh **tên hiện tại**. Nếu là tên người nhận tại thời điểm đặt thì cần giữ nguyên lịch sử.

### 11.2. Tổng theo đơn bị thiếu cập nhật

Đơn 1001 có hai dòng, tổng ban đầu 250. Ứng dụng xóa một dòng 50 nhưng quên cập nhật `cached_total`. Từ lúc đó:

```text
Tổng tính từ order_items = 200
orders.cached_total     = 250
Sai lệch                = 50
```

Khóa chính và khóa ngoại vẫn có thể hợp lệ; `CHECK (cached_total >= 0)` cũng vẫn đúng. **Ràng buộc từng hàng không tự kiểm chứng đẳng thức tổng hợp giữa nhiều hàng.**

### 11.3. Refresh sau thay đổi trạng thái

`customer_paid_metrics` tính số đơn `PAID`. Nếu đơn 1002 chuyển từ `NEW` sang `PAID` nhưng view chưa refresh, dashboard vẫn hiển thị **1 đơn** trong khi nguồn có **2 đơn** cho An.

Đây là **độ trễ có chủ đích** nếu hệ đã công bố “refresh theo chu kỳ”; nó là **lỗi cam kết dữ liệu** nếu người dùng được hứa số liệu tức thời.

### 11.4. Sự kiện đến trùng hoặc sai thứ tự

Hệ nhận hai bản sao của sự kiện `OrderPaid(1002)`. Nếu mỗi lần đều tăng `paid_order_count` lên 1 mà không nhận diện sự kiện đã xử lý, số đếm sẽ tăng sai. Nếu `OrderCancelled` đến trước `OrderPaid` cũ, bản sao có thể hiển thị trạng thái trả ngược về `PAID`.

Vì vậy, “đồng bộ qua sự kiện” cần định nghĩa **đơn vị idempotency, phiên bản trạng thái, thứ tự trên một thực thể và khả năng dựng lại**.

## 12. Đối soát, kiểm tra và giám sát

Một mô hình phi chuẩn hóa đáng tin cậy nên có **cơ chế phát hiện sai lệch** thay vì chỉ kỳ vọng mọi cập nhật đều thành công.

### 12.1. Đối soát tổng trên từng đơn

Với cột `orders.cached_total` đã tạo ở phần 8, truy vấn PostgreSQL sau tìm các đơn có tổng lưu sẵn **khác** tổng tính từ dòng nguồn:

```sql
WITH computed AS (
    SELECT
        o.order_id,
        COALESCE(SUM(i.quantity * i.unit_price), 0)::NUMERIC(14, 2)
            AS computed_total
    FROM orders AS o
    LEFT JOIN order_items AS i
      ON i.order_id = o.order_id
    GROUP BY o.order_id
)
SELECT
    o.order_id,
    o.cached_total,
    c.computed_total,
    o.cached_total - c.computed_total AS difference
FROM orders AS o
JOIN computed AS c ON c.order_id = o.order_id
WHERE o.cached_total IS DISTINCT FROM c.computed_total
ORDER BY o.order_id;
```

`IS DISTINCT FROM` trong PostgreSQL so sánh an toàn cả khi có `NULL`; trong ví dụ hai tổng đều `NOT NULL` nhưng cách viết vẫn rõ ràng. Kết quả không có hàng nghĩa là **tại ảnh chụp nhất quán của truy vấn**, không phát hiện lệch theo công thức hiện tại. Điều này không chứng minh mọi bất biến nghiệp vụ khác đều đúng.

### 12.2. Các chỉ số nên theo dõi

| Chỉ số | Điều cần hiểu |
|---|---|
| **Độ trễ truy vấn đọc p95/p99** | Phi chuẩn hóa có cải thiện mục tiêu độ trễ quan trọng không? |
| **Thời gian và thông lượng ghi** | Mỗi lần sửa nguồn có thêm chi phí bao nhiêu? |
| **Projection lag / refresh age** | Bản sao chậm nguồn bao lâu? |
| **Số bản ghi sai lệch** | Có bao nhiêu khóa có giá trị dẫn xuất khác nguồn? |
| **Tỷ lệ lỗi và retry đồng bộ** | Pipeline có xử lý lại quá nhiều hoặc bị kẹt không? |
| **Chi phí lưu trữ/backup** | Bản sao, chỉ mục và log tiêu tốn thêm bao nhiêu? |
| **Độ dài tác vụ backfill/rebuild** | Có thể khôi phục bản sao sau sự cố hoặc đổi quy tắc không? |

Cần thiết lập cảnh báo phù hợp mức chấp nhận của nghiệp vụ. Ví dụ dashboard có thể chấp nhận trễ vài phút, trong khi bộ kiểm tra số dư phục vụ giao dịch có thể không được phép dựa trên bản sao chậm.

### 12.3. Khôi phục khi xảy ra sai lệch

Một chiến lược tốt trả lời được:

1. **Nguồn sự thật** là bảng hoặc nhật ký nào?
2. Có thể **xây lại toàn bộ** bản sao từ nguồn không?
3. Trong lúc xây lại, ứng dụng đọc **dữ liệu cũ có đánh dấu**, đọc từ nguồn hay tạm dừng chức năng?
4. Làm thế nào để không bỏ sót các thay đổi xảy ra trong lúc rebuild?
5. Có cơ chế kiểm tra kết quả và chỉ chuyển lưu lượng đọc khi đã đủ tin cậy không?

Nếu không thể dựng lại bản sao từ nguồn hoặc khẳng định dữ liệu sau rebuild là đúng, giải pháp phi chuẩn hóa đó có thể đã trở thành **một nguồn dữ liệu chính độc lập**, đòi hỏi chính sách bảo vệ và sao lưu riêng.

## 13. Khi nào nên cân nhắc phi chuẩn hóa?

Phi chuẩn hóa thường đáng được đánh giá khi **đồng thời** có những dấu hiệu sau:

1. **Truy vấn đọc quan trọng đã được xác định rõ:** ví dụ dashboard tổng hợp doanh thu theo khách được gọi nhiều và có yêu cầu độ trễ cụ thể.
2. **Có số liệu cho thấy nút thắt thật:** đo kế hoạch truy vấn, số hàng quét, thời gian `JOIN`/`GROUP BY`, CPU, I/O và thời gian chờ.
3. **Các tối ưu đơn giản hơn chưa đáp ứng mục tiêu:** ví dụ cải thiện chỉ mục, viết lại truy vấn, phân trang, cache hoặc thay đổi cách truy cập.
4. **Tải đọc có lợi từ kết quả tính sẵn:** cùng một phép tổng hợp được gọi lặp lại, còn nguồn ít đổi hoặc có cách cập nhật gia tăng hiệu quả.
5. **Mức nhất quán được định nghĩa:** người dùng chấp nhận kết quả cũ đến mức nào, hoặc có phương án cập nhật đồng bộ đủ tin cậy.
6. **Có thể bảo vệ và tái tạo bản sao:** biết nguồn chuẩn, cách refresh, retry, đối soát, backfill và xử lý sự cố.
7. **Chi phí vận hành tương xứng lợi ích:** có đủ công cụ giám sát và năng lực đội ngũ để quản lý thêm một biểu diễn dữ liệu.

Một số tình huống cụ thể:

| Tình huống | Hướng phi chuẩn hóa nên đánh giá | Điều cần xác minh |
|---|---|---|
| Trang danh sách đơn liên tục hiển thị tổng theo dòng | `cached_total` duy trì khi sửa đơn | Cập nhật đồng thời, hoàn tiền, điều chỉnh dòng |
| Dashboard doanh thu mỗi vài phút | Materialized view hoặc summary table | Refresh lag, đơn đến muộn, hoàn/hủy |
| Danh mục sản phẩm truy cập rất nhiều, ít thay đổi | Cache hoặc biểu diễn đọc gộp | Invalidation, TTL, bản sao cũ |
| Tìm kiếm văn bản trên nhiều thực thể | Search index chuyên dụng | Đồng bộ chỉ mục, sửa/xóa thông tin |
| Hệ lưu tài liệu đọc hồ sơ và các thành phần nhỏ cùng lúc | Embedding có chủ đích | Kích thước tài liệu, cập nhật riêng lẻ, dữ liệu tăng không giới hạn |
| Phân tích theo thời gian, địa lý, danh mục | Fact/dimension, pre-aggregation, warehouse | Lịch sử chiều, độ trễ ETL, độ đúng chỉ số |

Bảng trên là **hướng đánh giá**, không phải bằng chứng rằng phi chuẩn hóa chắc chắn là lựa chọn tối ưu.

## 14. Khi nào chưa nên phi chuẩn hóa?

**Chưa nên vội** phi chuẩn hóa trong các trường hợp:

- Hệ còn nhỏ, truy vấn hiện tại đạt mục tiêu và chưa có bằng chứng về điểm nghẽn.
- Mới thấy một `JOIN` trong câu SQL đã kết luận “phải bỏ JOIN”.
- Dữ liệu thay đổi thường xuyên trên nhiều đường ghi và chưa có cơ chế đồng bộ đáng tin cậy.
- Quy tắc nghiệp vụ liên quan tiền, tồn kho hoặc quyền truy cập yêu cầu nhất quán mạnh mà bản sao không thể đáp ứng.
- Đội ngũ chưa xác định nguồn sự thật, chưa có kế hoạch rebuild/đối soát và không có công cụ giám sát độ trễ.
- Sao chép thông tin nhạy cảm sang nhiều nơi làm tăng rủi ro bảo mật, lưu giữ sai thời hạn hoặc khó thực hiện yêu cầu xóa/sửa dữ liệu.
- Cách tính chỉ số chưa ổn định; mọi thay đổi quy tắc lại cần backfill lượng lớn dữ liệu dẫn xuất.

Trong nhiều ứng dụng, một lược đồ 3NF được lập chỉ mục phù hợp và truy vấn đúng cách đã đủ tốt. Phi chuẩn hóa chỉ nên được thêm khi có **lợi ích cụ thể, đo được và vượt chi phí duy trì**.

## 15. Các phương án thay thế hoặc bổ trợ

Trước khi tạo bảng dư thừa, hãy xem những cách giảm độ trễ khác:

| Giải pháp | Có phải luôn phi chuẩn hóa dữ liệu quan hệ? | Khi nào hữu ích |
|---|---|---|
| **Chỉ mục phù hợp** | Không | Truy vấn lọc, nối hoặc sắp xếp chưa được hỗ trợ tốt |
| **Sửa truy vấn SQL** | Không | Đếm trùng vì `JOIN`, truy vấn lặp N+1, quét thừa dữ liệu |
| **Phân trang và giới hạn dữ liệu** | Không | Danh sách trả quá nhiều hàng |
| **Read replica** | Không nhất thiết | Giảm tải đọc trên máy chủ ghi; cần xét độ trễ đồng bộ |
| **Cache kết quả** | Là một dạng bản sao phục vụ đọc, khác với sửa lược đồ nguồn | Cùng kết quả được truy cập nhiều lần |
| **Materialized view** | Có dữ liệu dẫn xuất được lưu | Tổng hợp lặp nhiều, chấp nhận làm mới |
| **Bảng tổng hợp tự duy trì** | Có | Cần một bộ chỉ số truy vấn rất thường xuyên và kiểm soát được cập nhật |
| **Kho dữ liệu/OLAP** | Có thể tổ chức theo mô hình phục vụ phân tích | Truy vấn tổng hợp trên lịch sử lớn, tách khỏi OLTP |

Các cách này có thể kết hợp. Ví dụ: dữ liệu OLTP vẫn chuẩn hóa, dashboard đọc từ warehouse hoặc materialized view, còn danh sách đơn sử dụng chỉ mục và truy vấn trực tiếp.

## 16. Quy trình ra quyết định thực tế

### Bước 1. Chốt truy vấn mục tiêu và cam kết

Ví dụ: “Trang báo cáo theo khách hàng cần có p95 dưới một ngưỡng đo được ở tải mục tiêu; số liệu được phép trễ tối đa 5 phút”. Ngưỡng ở đây phải do **sản phẩm và người vận hành xác định**, không lấy tùy tiện từ một bài học.

### Bước 2. Đo hiện trạng và kiểm tra truy vấn gốc

Thu thập độ trễ p50/p95/p99, số truy vấn/giây, CPU, I/O, lượng dữ liệu, index và kế hoạch thực thi. Xác định thời điểm chậm và điều kiện tái hiện được. Phân biệt vấn đề **SQL kém**, **thiếu chỉ mục** và **tổng hợp vốn quá đắt nếu tính lặp lại**.

### Bước 3. Thử phương án ít phức tạp nhất

Ví dụ thêm chỉ mục, sửa `JOIN`, dùng keyset pagination, cache ngắn hạn hoặc giới hạn khoảng thời gian báo cáo. Đo lại để xem còn cần phi chuẩn hóa không.

### Bước 4. Thiết kế bản sao dẫn xuất rõ ràng

Ghi vào tài liệu thiết kế:

- Dữ liệu nguồn có thẩm quyền.
- Công thức/logic tạo từng cột dẫn xuất.
- Khóa định danh bản sao, phạm vi duy nhất và ràng buộc thích hợp.
- Mọi **sự kiện làm thay đổi kết quả**: thêm, sửa, xóa, chuyển trạng thái, hoàn tiền, sửa dữ liệu muộn.
- Cam kết về **độ mới dữ liệu** và trường hợp được phép trễ.
- Cách khôi phục/rebuild và xử lý trùng sự kiện.

### Bước 5. Chọn chiến lược nhất quán

- **Đồng bộ trong một giao dịch** nếu cần chốt cùng nhau và có thể kiểm soát mọi đường ghi.
- **Bất đồng bộ qua sự kiện/CDC/outbox** nếu chấp nhận trễ và cần tách tải.
- **Refresh định kỳ** nếu sử dụng chủ yếu cho báo cáo.

Không đặt `REFRESH MATERIALIZED VIEW` vào mọi thao tác ghi nếu việc đó tạo ra nút thắt mới; cũng không chấp nhận bất đồng bộ nếu quyết định nghiệp vụ cần thông tin tức thời.

### Bước 6. Kiểm thử tình huống biên

Ít nhất cần thử: chèn hai sự kiện đồng thời, sửa dòng cũ, xóa/hủy, retry, sự kiện đến trùng hoặc sai thứ tự, phục hồi sau lỗi, nguồn và bản sao bị lệch, thay đổi công thức tổng hợp.

### Bước 7. Triển khai và đo lại

Triển khai có kế hoạch backfill, xác minh bằng đối soát và chuyển dần truy vấn đọc. Theo dõi cải thiện độ trễ **cùng** chi phí ghi, độ trễ đồng bộ, lưu trữ và sự cố vận hành. Nếu không đạt lợi ích đo được, cân nhắc **loại bỏ bản sao** để giảm độ phức tạp.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Phi chuẩn hóa là thiết kế sai chuẩn.” | Phi chuẩn hóa có chủ đích là lựa chọn kiến trúc khi hiểu và quản lý được đánh đổi. |
| “Chuẩn hóa luôn chậm, phi chuẩn hóa luôn nhanh.” | Hiệu năng phụ thuộc mẫu truy vấn, chỉ mục, khối lượng, cập nhật và hạ tầng. |
| “Có JOIN nghĩa là nên sao chép cột.” | `JOIN` theo PK/FK được RDBMS tối ưu tốt trong nhiều trường hợp; phải đo. |
| “Phi chuẩn hóa chỉ dành cho NoSQL.” | RDBMS có thể dùng cột dẫn xuất, bảng tổng hợp, materialized view; hệ NoSQL cũng có mô hình khác nhau. |
| “Bản sao cập nhật tự động ngay khi nguồn thay đổi.” | Điều này chỉ đúng nếu có cơ chế duy trì cụ thể đáp ứng cam kết. |
| “Thêm `UNIQUE` hoặc `CHECK` là tự bảo đảm tổng hợp đúng.” | Ràng buộc từng hàng không tự so sánh tổng với mọi dòng khác. |
| “Có sự kiện là không bao giờ mất đồng bộ.” | Cần xử lý mất/trùng/sai thứ tự, retry, idempotency và đối soát. |
| “Mọi giá trị trùng nhau đều phải xóa khỏi lược đồ.” | Snapshot lịch sử có thể có ý nghĩa riêng; không phải mọi trùng giá trị đều là dư thừa. |
| “Materialized view trong PostgreSQL luôn tự refresh.” | Cần gọi refresh hoặc có quy trình làm mới phù hợp; không mặc định tự cập nhật. |
| “Đã phi chuẩn hóa thì không cần bảng nguồn.” | Bản sao dẫn xuất thường cần nguồn có thẩm quyền để kiểm tra, sửa sai và dựng lại. |

## 18. Bài tập tự kiểm tra

### Bài 1. Nhận diện dữ liệu nguồn và dữ liệu dẫn xuất

Một đơn hàng lưu `customer_id`, `recipient_name_at_purchase` và `customer_name_cached`; bảng `customers` lưu `full_name` hiện tại.

**Hỏi:** Khi khách hàng đổi tên hồ sơ, cột nào cần thay đổi?

**Gợi ý đáp án:** `customers.full_name` là nguồn hiện tại. Nếu `customer_name_cached` được định nghĩa là bản sao tên **hiện tại**, cần cập nhật theo quy trình đồng bộ. `recipient_name_at_purchase` là snapshot lịch sử thì **không tự thay đổi**.

### Bài 2. Quan sát materialized view bị cũ

Theo dữ liệu ở phần 6 và 7, An ban đầu có đơn `1001` đã thanh toán trị giá 250 và đơn `1002` đang `NEW` trị giá 80. Sau khi tạo `customer_paid_metrics`, chuyển `1002` thành `PAID` nhưng chưa refresh.

**Hỏi:** (a) Nguồn hiện có tổng bao nhiêu? (b) View hiện có thể hiển thị bao nhiêu? (c) Thao tác nào cần thực hiện?

**Gợi ý đáp án:** (a) **330**, gồm hai đơn. (b) Có thể vẫn **250**, một đơn. (c) Chạy `REFRESH MATERIALIZED VIEW customer_paid_metrics` theo cơ chế vận hành đã thiết kế và xác minh kết quả.

### Bài 3. Chọn phương án trước khi phi chuẩn hóa

Một trang liệt kê 20 đơn theo khách hàng phản hồi chậm. Truy vấn hiện không có chỉ mục trên cột lọc, và ứng dụng gọi thêm một câu SQL cho từng đơn để lấy tên khách.

**Hỏi:** Có nên lập tức thêm `customer_name_cached` vào mọi đơn không?

**Gợi ý đáp án:** **Chưa nên.** Trước tiên kiểm tra chỉ mục, sửa mẫu truy vấn N+1 bằng `JOIN`/batch, đo lại. Chỉ sao chép tên nếu vẫn có điểm nghẽn và đã xác định cách đồng bộ khi tên đổi.

### Bài 4. Phát hiện sai lệch tổng

`orders.cached_total` của đơn 2001 là **700**. Bảng `order_items` đang có hai dòng: `(quantity = 2, unit_price = 200)` và `(quantity = 1, unit_price = 250)`.

**Hỏi:** Giá trị đúng theo công thức `SUM(quantity * unit_price)` là bao nhiêu? Nên làm gì?

**Gợi ý đáp án:** **650**. Sai lệch **50**. Cần xác định vì sao giá trị dẫn xuất bị lệch, đối soát dữ liệu nguồn, sửa cache theo quy trình an toàn và khắc phục đường ghi/đồng bộ gây lỗi.

### Bài 5. Tránh đếm trùng do JOIN

Một đơn có ba dòng hàng. Truy vấn nối `orders` với `order_items` rồi tính `COUNT(orders.order_id)` có thể cho kết quả bao nhiêu nếu chỉ có một đơn?

**Đáp án:** Có thể đếm thành **3** vì đơn xuất hiện ba lần sau `JOIN`. Có thể `COUNT(DISTINCT o.order_id)` nếu đúng ngữ nghĩa hoặc tổng hợp theo từng đơn trước rồi mới đếm theo khách như truy vấn ở phần 6.

### Bài 6. Xử lý sự kiện trùng

Hệ thống bảng tổng hợp tăng `paid_order_count` khi nhận sự kiện `OrderPaid`. Hàng đợi gửi lại cùng sự kiện hai lần vì một lần xác nhận xử lý bị mất.

**Hỏi:** Vì sao số đếm có thể sai và cần cơ chế gì?

**Gợi ý đáp án:** Nếu tăng trực tiếp mỗi lần nhận, cùng đơn sẽ bị đếm hai lần. Cần bảo đảm **idempotency**, ví dụ ghi nhận ID sự kiện/đơn đã được xử lý trong cùng giao dịch cập nhật bản tổng hợp, hoặc tính lại từ trạng thái nguồn theo thiết kế phù hợp.

### Bài 7. Tự đánh giá quyết định

Một dashboard được đọc liên tục nhưng cho phép dữ liệu trễ 10 phút. Một báo cáo tài chính chốt sổ chỉ chạy mỗi đêm và cần dữ liệu chính xác theo một thời điểm chốt được kiểm soát.

**Hỏi:** Có nên dùng cùng một bản tổng hợp cập nhật chậm cho cả hai?

**Gợi ý đáp án:** Không tự động. Dashboard có thể phù hợp với dữ liệu tổng hợp làm mới định kỳ. Báo cáo chốt sổ cần nguồn và quy trình xác định **tập dữ liệu có thẩm quyền, thời điểm chốt, giao dịch, đối soát và tính đầy đủ**, không chỉ dựa vào bản cache cập nhật theo lịch.

### Bài 8. Trắc nghiệm

Phát biểu nào đúng nhất?

A. Phi chuẩn hóa luôn làm tăng tốc ghi dữ liệu.

B. Một bảng đã chuẩn hóa 3NF không thể có biểu diễn đọc phi chuẩn hóa đi kèm.

C. Phi chuẩn hóa có thể giảm chi phí truy vấn đọc nhưng tạo thêm trách nhiệm duy trì dữ liệu dẫn xuất.

D. Dùng materialized view thì không cần kiểm tra độ mới dữ liệu.

**Đáp án:** **C**. Phi chuẩn hóa thường chuyển một phần chi phí sang ghi/làm mới; nguồn chuẩn hóa và biểu diễn đọc có thể cùng tồn tại; độ mới phải được định nghĩa, theo dõi.

## 19. Tổng kết

**Phi chuẩn hóa** là việc **cố ý lưu thêm bản sao, giá trị tính sẵn hoặc mô hình tổng hợp** để đáp ứng một tập truy vấn xác định. Nó có thể giảm `JOIN`, `GROUP BY`, tính toán lặp và chi phí đọc, nhưng đổi lại là **ghi phức tạp hơn, tăng dung lượng, nguy cơ dữ liệu lệch và trách nhiệm vận hành**.

**Nên cân nhắc phi chuẩn hóa khi đã đo được nút thắt truy vấn, các tối ưu đơn giản hơn không đủ, có lợi ích rõ ràng và có thể định nghĩa cách duy trì dữ liệu.** Không nên sao chép dữ liệu chỉ vì nhìn thấy `JOIN` hoặc vì nghĩ rằng dữ liệu càng ít chuẩn hóa thì càng nhanh.

Thiết kế bền vững thường bắt đầu bằng **nguồn dữ liệu có thẩm quyền và ràng buộc rõ**, rồi thêm biểu diễn đọc có mục tiêu khi cần. Muốn sử dụng lâu dài, phải kiểm soát **giao dịch hoặc cơ chế đồng bộ, độ trễ, idempotency, đối soát, khả năng rebuild và thay đổi nghiệp vụ**. Chỉ khi cả hiệu năng lẫn tính đúng đắn được kiểm chứng, phi chuẩn hóa mới thực sự là tối ưu có lợi.

