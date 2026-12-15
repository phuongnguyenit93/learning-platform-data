# Lặp có kiểm soát dữ liệu mô tả để giảm công việc khi đọc

> **Chương:** Phi chuẩn hóa  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nhân viên mở màn hình danh sách đơn hàng và cần xem mã đơn, tên khách hàng, số dòng hàng, tổng tiền cùng tên sản phẩm. Trong mô hình quan hệ đã chuẩn hóa, những thông tin này thường nằm ở nhiều bảng khác nhau: `orders`, `customers`, `order_lines` và `products`. Truy vấn phải nối các bảng, tổng hợp dòng hàng và có thể cần nhiều bước xử lý.

Khi dữ liệu lớn hoặc màn hình được đọc rất thường xuyên, nhóm phát triển có thể cân nhắc **lặp có kiểm soát một phần dữ liệu mô tả** ở nơi đọc để giảm số phép nối hoặc phép tổng hợp. Cách thiết kế này thuộc **phi chuẩn hóa (denormalization)**. Nó có thể làm truy vấn đọc đơn giản và nhanh hơn trong một số tình huống, nhưng tạo thêm trách nhiệm giữ dữ liệu nhất quán.

Điểm quan trọng là phải xác định **vì sao dữ liệu được lặp**. Tên sản phẩm được chụp lại trên hóa đơn để giữ đúng nội dung tại thời điểm bán có ý nghĩa khác với tên sản phẩm được sao chép vào một bảng đọc để tăng tốc. Cả hai đều có dữ liệu trùng lặp, nhưng **nguồn sự thật, chính sách cập nhật và mức chấp nhận dữ liệu cũ khác nhau**.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, liên hệ với mô hình quan hệ, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, chỉ mục và cách tổ chức dữ liệu phục vụ ứng dụng hoặc kho dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích phi chuẩn hóa và phân biệt nó với thiết kế chuẩn hóa.
2. Nhận biết những loại dữ liệu mô tả thường được lặp để giảm JOIN, phép tổng hợp hoặc truy cập nhiều nguồn.
3. Phân biệt **ảnh chụp lịch sử theo nghiệp vụ** với **bản sao tối ưu đọc**.
4. Chọn nguồn dữ liệu có thẩm quyền và xác định bản sao được cập nhật đồng bộ hay bất đồng bộ.
5. Thiết kế ví dụ SQL với dữ liệu mô tả lặp có chủ đích, khóa ngoại và ràng buộc phù hợp.
6. Đánh giá lợi ích đọc cùng chi phí ghi, dung lượng, độ trễ cập nhật và khả năng khôi phục.
7. Xác định khi nào nên dùng JOIN, view, materialized view, bảng tổng hợp hoặc bản sao trong mô hình đọc.

## 1. Chuẩn hóa và phi chuẩn hóa giải quyết những vấn đề khác nhau

### 1.1. Mô hình chuẩn hóa lưu mỗi sự thật ở nơi phù hợp

Giả sử hệ thống bán hàng có:

- `customers`: hồ sơ khách hàng và tên hiện tại.
- `products`: mã và tên sản phẩm hiện tại.
- `orders`: đơn hàng và khách hàng đặt đơn.
- `order_lines`: sản phẩm, số lượng và giá bán của từng dòng.

Một mô hình quan hệ rút gọn:

```text
customers(
  customer_id PK,
  customer_code UNIQUE,
  display_name
)

products(
  product_id PK,
  product_code UNIQUE,
  product_name
)

orders(
  order_id PK,
  order_code UNIQUE,
  customer_id FK,
  created_at
)

order_lines(
  order_line_id PK,
  order_id FK,
  product_id FK,
  quantity,
  unit_price
)
```

Tên khách hàng được quản lý ở `customers`; tên sản phẩm được quản lý ở `products`. Một sản phẩm xuất hiện trong hàng nghìn dòng đơn vẫn chỉ có **một tên hiện hành** trong bảng sản phẩm. Khi tên thay đổi, hệ thống cập nhật tại một nơi.

Đây là một lợi ích của chuẩn hóa: giảm dư thừa không cần thiết và hạn chế bất thường cập nhật. Các bảng có khóa chính, khóa ngoại và ràng buộc giúp thể hiện mối quan hệ dữ liệu rõ ràng.

### 1.2. Truy vấn đọc có thể cần nhiều phép JOIN

Để hiển thị danh sách đơn cùng tên khách hàng và tổng tiền, ta có thể truy vấn:

```sql
SELECT
    o.order_id,
    o.order_code,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.quantity * ol.unit_price), 0) AS total_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    c.customer_code,
    c.display_name
ORDER BY o.created_at DESC;
```

Truy vấn này có thể phù hợp. Tuy nhiên, với màn hình được tải liên tục, bảng đơn hàng và chi tiết lớn, hoặc nhiều báo cáo cùng cần những phép tổng hợp tương tự, chi phí JOIN và tính tổng có thể trở thành một phần đáng kể của tải đọc.

**Có JOIN không đồng nghĩa truy vấn chậm.** Chỉ mục phù hợp, bộ tối ưu hóa, kích thước bảng, bộ nhớ đệm và phân bố dữ liệu đều ảnh hưởng hiệu năng. Cần đo trước khi quyết định phi chuẩn hóa.

### 1.3. Phi chuẩn hóa là lặp dữ liệu có chủ đích

Ví dụ có thể lưu thêm `customer_name_for_list` trong một mô hình đọc của đơn hàng, hoặc lưu `product_name_at_sale` ngay trên dòng đơn để giữ tên đã in trên chứng từ.

Dữ liệu lặp có thể giúp:

- Giảm số bảng phải nối khi đọc.
- Tránh tính lại tổng hoặc số lượng cho mỗi yêu cầu.
- Trả dữ liệu theo hình dạng gần với màn hình/API.
- Giữ lại nội dung mô tả tại thời điểm nghiệp vụ xảy ra.
- Phục vụ truy vấn phân tích bằng bảng tổng hợp hoặc ảnh chụp theo kỳ.

Nhưng nó cũng tạo ra câu hỏi mới: **nếu dữ liệu nguồn thay đổi, bản sao phải thay đổi theo, giữ nguyên hay tạo phiên bản mới?**

Phi chuẩn hóa tốt không phải là sao chép càng nhiều càng tốt. Nó là quyết định có mục đích, có chủ sở hữu dữ liệu và có cách kiểm tra tính nhất quán.

## 2. Trước khi lặp dữ liệu, xác định ý nghĩa của bản sao

Hai thiết kế nhìn giống nhau trên sơ đồ nhưng có thể mang ý nghĩa hoàn toàn khác.

### 2.1. Ảnh chụp lịch sử theo nghiệp vụ

Khi khách mua sản phẩm, hóa đơn thường cần lưu **tên, mã, đơn giá và mô tả được áp dụng tại thời điểm bán**. Nếu sản phẩm đổi tên vào tháng sau, hóa đơn cũ vẫn phải thể hiện thông tin đã dùng khi giao dịch được chốt.

Ví dụ dòng đơn có:

```text
product_id          = 7
product_code_at_sale = "GAO-001"
product_name_at_sale = "Gạo thơm 5 kg"
unit_price_at_sale   = 95000
```

`product_name_at_sale` là bản chụp có ý nghĩa lịch sử. Nó **không phải bản sao lỗi thời cần đồng bộ thành tên hiện tại**. Nếu cập nhật tên cũ trên mọi hóa đơn mỗi khi danh mục đổi, hệ thống sẽ làm sai nội dung lịch sử.

Nguồn sự thật cho câu hỏi “sản phẩm hiện nay tên gì?” là `products.product_name`. Nguồn sự thật cho câu hỏi “dòng hóa đơn đã ghi tên gì khi bán?” là `order_lines.product_name_at_sale`.

### 2.2. Bản sao tối ưu đọc

Một màn hình danh sách đơn có thể cần tên khách hàng hiện tại. Để giảm JOIN, hệ thống có thể lưu `customer_name_cache` trong bảng đọc hoặc bản ghi chiếu (projection).

Trong trường hợp này, nguồn sự thật vẫn là `customers.display_name`. Bản sao chỉ nhằm tăng tốc đọc và phải có chính sách đồng bộ:

- Cập nhật cùng giao dịch khi nguồn thay đổi; hoặc
- Cập nhật bất đồng bộ bằng sự kiện, tác vụ nền hay quy trình làm mới; hoặc
- Tái tạo từ dữ liệu chuẩn khi cần.

Bản sao tối ưu đọc có thể **tạm thời cũ** nếu thiết kế chấp nhận độ trễ. Nó không nên bị hiểu nhầm là tên lịch sử đã được chốt.

### 2.3. Bảng phân biệt hai mục đích

| Tiêu chí | Ảnh chụp lịch sử | Bản sao tối ưu đọc |
|---|---|---|
| **Mục đích** | Giữ sự thật tại thời điểm giao dịch | Giảm công việc đọc |
| **Nguồn sự thật** | Chính giá trị đã chốt trong giao dịch | Bảng/dịch vụ dữ liệu nguồn |
| **Khi nguồn hiện tại đổi** | Thường giữ nguyên | Cần cập nhật hoặc chấp nhận độ trễ |
| **Có được cũ không?** | Cũ là đúng với lịch sử | Cũ có thể là lỗi hoặc độ trễ được chấp nhận |
| **Cách kiểm tra** | Đối chiếu với chứng từ/chính sách tại thời điểm phát sinh | So sánh với nguồn và độ trễ đồng bộ |
| **Tên ví dụ** | `product_name_at_sale` | `customer_name_cache` |

**Đặt tên cột có ý nghĩa là một phần của thiết kế.** Hậu tố như `_at_sale`, `_at_issue`, `_snapshot` hoặc `_cache` giúp người đọc hiểu lý do tồn tại của dữ liệu lặp. Tuy vậy, tên cột không thay thế tài liệu và quy tắc cập nhật.

## 3. Ví dụ thực hành: lưu mô tả sản phẩm tại thời điểm bán

Ta xây dựng một mô hình rút gọn trên PostgreSQL. Sản phẩm giữ tên và mã hiện hành; đơn hàng tham chiếu khách hàng; dòng đơn giữ khóa ngoại tới sản phẩm và ảnh chụp mô tả/giá đã áp dụng.

### 3.1. Tạo các bảng nguồn

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(24) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(32) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price_vnd NUMERIC(18,2) NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đây là dữ liệu chủ và giao dịch cơ bản. `products.current_price_vnd` là giá hiện hành trong danh mục; nó không nhất thiết là giá được dùng cho một giao dịch đã chốt.

### 3.2. Tạo bảng dòng đơn với ảnh chụp mô tả

```sql
CREATE TABLE order_lines (
    order_line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),

    product_code_at_sale VARCHAR(32) NOT NULL,
    product_name_at_sale VARCHAR(200) NOT NULL,

    quantity NUMERIC(18,3) NOT NULL CHECK (quantity > 0),
    unit_price_at_sale_vnd NUMERIC(18,2) NOT NULL
                            CHECK (unit_price_at_sale_vnd >= 0),
    line_total_vnd NUMERIC(18,0) NOT NULL
                   CHECK (line_total_vnd >= 0),

    CONSTRAINT ck_line_total_matches_price
        CHECK (
            line_total_vnd =
            ROUND(quantity * unit_price_at_sale_vnd, 0)
        )
);
```

Một số quyết định quan trọng:

- `product_id` vẫn là khóa ngoại để truy về sản phẩm chuẩn khi cần.
- `product_code_at_sale` và `product_name_at_sale` là ảnh chụp của dữ liệu mô tả tại thời điểm bán.
- `unit_price_at_sale_vnd` là giá đã áp dụng cho dòng giao dịch, không phải giá hiện hành có thể đổi trong danh mục.
- `line_total_vnd` được chốt theo quy tắc làm tròn VND nguyên trong ví dụ.
- `CHECK` xác nhận tổng dòng khớp với số lượng và đơn giá đã lưu. Nếu nghiệp vụ có thuế, chiết khấu, phụ phí hoặc nhiều bước làm tròn, công thức phải được mở rộng theo hợp đồng tính tiền thực tế.

**Tại sao vẫn giữ `product_id`?** Ảnh chụp tên/mã phục vụ chứng từ, còn khóa ngoại phục vụ liên kết và phân tích. Chỉ lưu tên sản phẩm sẽ khiến hệ thống khó xác định chắc chắn dòng đơn liên quan tới sản phẩm chuẩn nào, nhất là khi hai sản phẩm có tên giống nhau.

### 3.3. Chụp thông tin sản phẩm khi tạo dòng đơn

Giả sử đơn `DH-DEMO-001` đã tồn tại và sản phẩm `GAO-001` có giá hiện hành `20000 VND/kg`. Ta lấy thông tin từ bảng nguồn để ghi dòng đơn:

```sql
WITH requested_line AS (
    SELECT
        1::BIGINT AS order_id,
        'GAO-001'::VARCHAR(32) AS product_code,
        1.250::NUMERIC AS quantity,
        20000.00::NUMERIC AS agreed_unit_price_vnd
)
INSERT INTO order_lines (
    order_id,
    product_id,
    product_code_at_sale,
    product_name_at_sale,
    quantity,
    unit_price_at_sale_vnd,
    line_total_vnd
)
SELECT
    r.order_id,
    p.product_id,
    p.product_code,
    p.product_name,
    r.quantity,
    r.agreed_unit_price_vnd,
    ROUND(r.quantity * r.agreed_unit_price_vnd, 0)
FROM requested_line AS r
JOIN products AS p
    ON p.product_code = r.product_code
RETURNING
    order_line_id,
    product_code_at_sale,
    product_name_at_sale,
    line_total_vnd;
```

Trong ví dụ:

- Mã và tên được đọc từ sản phẩm hiện hành.
- Đơn giá được lấy từ `agreed_unit_price_vnd` để nhấn mạnh rằng giá đã thỏa thuận có thể khác giá hiện hành.
- Tổng dòng được tính và làm tròn theo quy tắc đã nêu.
- Nếu mã sản phẩm không tồn tại, phép JOIN không tạo dòng nào; ứng dụng cần kiểm tra số hàng được chèn và trả lỗi nghiệp vụ thích hợp.

Trong hệ thống thực tế, cần bảo đảm việc đọc giá và tạo dòng đơn tuân theo chính sách giá, quyền, khuyến mại và giao dịch. Ví dụ này minh họa cách chụp dữ liệu mô tả, không thay thế quy trình chốt đơn hoàn chỉnh.

### 3.4. Đọc hóa đơn mà không cần JOIN bảng sản phẩm

```sql
SELECT
    order_id,
    product_code_at_sale,
    product_name_at_sale,
    quantity,
    unit_price_at_sale_vnd,
    line_total_vnd
FROM order_lines
WHERE order_id = 1
ORDER BY order_line_id;
```

Truy vấn chỉ đọc `order_lines` nhưng vẫn hiển thị được tên và mã đã chốt. Đây là lợi ích rõ ràng của việc lưu ảnh chụp mô tả tại dòng giao dịch.

Khi cần xem thông tin sản phẩm **hiện tại**, ta vẫn JOIN:

```sql
SELECT
    ol.product_name_at_sale,
    p.product_name AS current_product_name,
    ol.product_code_at_sale,
    p.product_code AS current_product_code
FROM order_lines AS ol
JOIN products AS p
    ON p.product_id = ol.product_id
WHERE ol.order_id = 1;
```

Nếu tên sản phẩm đã đổi, hai cột tên có thể khác nhau và đó là điều đúng: một cột mô tả **giao dịch lịch sử**, cột còn lại mô tả **danh mục hiện tại**.

### 3.5. Khi sản phẩm đổi tên

```sql
UPDATE products
SET product_name = 'Gạo thơm đặc sản 5 kg'
WHERE product_code = 'GAO-001';
```

Sau cập nhật:

- `products.product_name` có tên mới.
- `order_lines.product_name_at_sale` giữ nguyên tên cũ.
- `order_lines.product_id` vẫn tham chiếu sản phẩm tương ứng.
- Hóa đơn lịch sử không bị viết lại chỉ vì danh mục hiện tại đổi tên.

Đây không phải bất thường cập nhật cần sửa; nó là **chủ ý giữ lại sự thật tại thời điểm bán**. Nếu sản phẩm bị ngừng kinh doanh, thường vẫn cần giữ bản ghi hoặc chính sách lưu trữ phù hợp để tham chiếu lịch sử. Không nên xóa sản phẩm chỉ để dọn danh mục nếu khóa ngoại và yêu cầu lưu trữ còn phụ thuộc.

## 4. Bản sao tối ưu đọc: giảm JOIN bằng read model

Ảnh chụp lịch sử giải quyết câu hỏi “đã bán gì khi đó?”. Một nhu cầu khác là “đơn này hiện đang thuộc khách hàng nào và có bao nhiêu dòng?”. Nếu màn hình danh sách đơn đọc dữ liệu liên tục, ta có thể tạo **mô hình đọc (read model)** chứa thông tin được tổng hợp từ nhiều bảng.

### 4.1. Dùng view trước khi lưu bản sao

Một `VIEW` gom các bảng thành hình dạng dữ liệu mà ứng dụng cần:

```sql
CREATE VIEW order_list_view AS
SELECT
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.line_total_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name;
```

View giúp tái sử dụng logic truy vấn và đơn giản hóa cách đọc ở ứng dụng. Nhưng **view thông thường không lưu sẵn kết quả** trong PostgreSQL; truy vấn view vẫn phải thực hiện phép nối/tổng hợp theo kế hoạch của DBMS.

Vì vậy, view chủ yếu giảm **độ phức tạp trong mã gọi**, không nhất thiết giảm công việc tính toán ở DBMS.

### 4.2. Dùng materialized view để lưu kết quả đọc

Nếu chấp nhận dữ liệu được làm mới theo lịch hoặc theo quy trình, PostgreSQL có thể lưu kết quả dưới dạng **materialized view**:

```sql
CREATE MATERIALIZED VIEW order_list_snapshot AS
SELECT
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name AS customer_name,
    COUNT(ol.order_line_id) AS line_count,
    COALESCE(SUM(ol.line_total_vnd), 0) AS total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol
    ON ol.order_id = o.order_id
GROUP BY
    o.order_id,
    o.order_code,
    o.created_at,
    c.customer_code,
    c.display_name;
```

Tạo chỉ mục duy nhất để hỗ trợ làm mới đồng thời:

```sql
CREATE UNIQUE INDEX uq_order_list_snapshot_order
ON order_list_snapshot(order_id);
```

Khi cần làm mới mà giảm thời gian khóa đọc, PostgreSQL hỗ trợ:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY order_list_snapshot;
```

Lệnh `CONCURRENTLY` yêu cầu materialized view đã được nạp dữ liệu và có ít nhất một chỉ mục `UNIQUE` phù hợp chỉ bao gồm tên cột, áp dụng cho tất cả hàng; chỉ mục ví dụ trên đáp ứng yêu cầu nếu `order_id` là duy nhất trong kết quả.

**Materialized view có thể cũ** giữa hai lần làm mới. Nếu khách hàng đổi tên hoặc đơn mới được tạo sau lần refresh, kết quả có thể chưa phản ánh thay đổi mới nhất. Phải xác định:

- Tần suất làm mới.
- Độ trễ tối đa được chấp nhận.
- Ai chịu trách nhiệm chạy refresh.
- Cách phát hiện refresh thất bại.
- Cách phục hồi và làm mới lại khi cần.

Không dùng materialized view cho màn hình yêu cầu dữ liệu mới nhất tức thời nếu độ trễ làm mới không đáp ứng yêu cầu.

### 4.3. So sánh JOIN, view và materialized view

| Cách đọc | Dữ liệu có lưu bản sao kết quả? | Công việc khi đọc | Tính mới |
|---|---|---|---|
| JOIN trực tiếp | Không | Thực hiện nối/tổng hợp theo truy vấn | Đọc trạng thái mà giao dịch nhìn thấy |
| VIEW thông thường | Không | Vẫn thực hiện truy vấn định nghĩa view | Phản ánh bảng nguồn theo snapshot truy vấn |
| MATERIALIZED VIEW | Có | Đọc kết quả đã lưu, thường ít phép tính hơn | Có thể trễ đến lần refresh tiếp theo |

Materialized view là một dạng lưu kết quả dẫn xuất để đọc. Nó **không tự đồng bộ liên tục** với bảng nguồn.

## 5. Bảng đọc phi chuẩn hóa do ứng dụng quản lý

Nếu cần cập nhật linh hoạt hơn materialized view hoặc cần hình dạng dữ liệu riêng cho API, hệ thống có thể tạo một **bảng đọc (read table/projection table)**.

Ví dụ bảng đơn giản:

```sql
CREATE TABLE order_list_read (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL,
    customer_name VARCHAR(150) NOT NULL,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    total_vnd NUMERIC(18,0) NOT NULL CHECK (total_vnd >= 0),
    refreshed_at TIMESTAMPTZ NOT NULL
);
```

Bảng này lặp `customer_name`, `line_count` và `total_vnd` để màn hình đọc một hàng cho mỗi đơn. Nó là **mô hình đọc dẫn xuất**, không phải nguồn sự thật độc lập cho khách hàng hay chi tiết đơn.

### 5.1. Cập nhật đồng bộ trong cùng cơ sở dữ liệu

Nếu thay đổi nguồn và bản sao nằm trong cùng DBMS, có thể cập nhật cả hai trong **một giao dịch**. Ví dụ đổi tên hiển thị của khách hàng rồi làm mới dòng đọc cho một đơn liên quan:

```sql
BEGIN;

UPDATE customers
SET display_name = 'An Nguyễn'
WHERE customer_id = 1;

INSERT INTO order_list_read (
    order_id,
    order_code,
    customer_name,
    line_count,
    total_vnd,
    refreshed_at
)
SELECT
    o.order_id,
    o.order_code,
    c.display_name,
    COUNT(ol.order_line_id),
    COALESCE(SUM(ol.line_total_vnd), 0),
    CURRENT_TIMESTAMP
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
LEFT JOIN order_lines AS ol ON ol.order_id = o.order_id
WHERE o.order_id = 1
GROUP BY o.order_id, o.order_code, c.display_name
ON CONFLICT (order_id) DO UPDATE
SET
    order_code = EXCLUDED.order_code,
    customer_name = EXCLUDED.customer_name,
    line_count = EXCLUDED.line_count,
    total_vnd = EXCLUDED.total_vnd,
    refreshed_at = EXCLUDED.refreshed_at;

COMMIT;
```

Đây là **mẫu minh họa cấu trúc** và chỉ làm mới dòng đọc cho `order_id = 1`. Trong hệ thống thực tế, nếu một khách hàng có nhiều đơn, đổi tên khách hàng có thể ảnh hưởng đến nhiều dòng đọc; phải làm mới tất cả dòng phụ thuộc hoặc chọn mô hình đọc khác để tránh những đơn vẫn giữ tên cache cũ. Nếu xử lý bất đồng bộ, dùng phiên bản nguồn thực tế để nhận diện sự kiện cũ, không gán một hằng số chung cho mọi cập nhật.

Lợi ích của cập nhật đồng bộ là bản sao và nguồn có thể cùng commit hoặc cùng rollback. Đổi lại, giao dịch dài hơn, thêm khóa và công việc ghi; nếu cập nhật nhiều bảng nguồn thì phải kiểm soát thứ tự khóa để tránh deadlock.

### 5.2. Cập nhật bất đồng bộ qua sự kiện

Trong hệ phân tán, dịch vụ nguồn có thể phát sự kiện như:

```json
{
  "event_id": "evt-1001",
  "event_type": "OrderConfirmed",
  "order_id": 1,
  "source_version": 7,
  "occurred_at": "2026-12-15T09:30:00Z"
}
```

Dịch vụ đọc nhận sự kiện và cập nhật `order_list_read` sau. Cách này giúp tách tải đọc/ghi, nhưng tạo **độ trễ nhất quán**: đơn đã xác nhận ở nguồn nhưng màn hình đọc có thể chưa đổi ngay.

Cần có các biện pháp:

- **Outbox pattern:** ghi thay đổi nguồn và sự kiện cần phát trong cùng giao dịch để tránh commit dữ liệu nhưng mất sự kiện.
- **Idempotency:** xử lý lại một sự kiện không làm nhân đôi hoặc cộng tổng hai lần.
- **Phiên bản nguồn:** từ chối hoặc xử lý có chủ đích sự kiện đến muộn có phiên bản cũ.
- **Retry và dead-letter:** có cách xử lý sự kiện lỗi, không bỏ qua âm thầm.
- **Rebuild/reconciliation:** có thể tái tạo mô hình đọc từ dữ liệu nguồn hoặc lịch sử sự kiện.
- **Giám sát độ trễ:** đo thời gian từ khi nguồn commit đến khi bản sao được cập nhật.

Không nên chỉ gửi thông điệp từ ứng dụng **sau khi** commit rồi hy vọng gửi luôn thành công. Nếu tiến trình dừng giữa commit và gửi, bản sao sẽ không nhận được thay đổi. Outbox là một cách xử lý khoảng trống đó.

## 6. Quy tắc cập nhật bản sao và nguồn sự thật

Một bảng phi chuẩn hóa cần trả lời rõ ba câu hỏi:

1. **Nguồn sự thật ở đâu?** Bảng nào hoặc dịch vụ nào có quyền quyết định giá trị đúng?
2. **Khi nào bản sao đổi?** Cùng giao dịch, ngay sau sự kiện hay theo lịch?
3. **Làm thế nào phát hiện và sửa lệch?** Có phiên bản, timestamp, đối soát hoặc quy trình tái tạo không?

### 6.1. Ma trận chính sách cập nhật

| Dữ liệu được lặp | Mục đích | Chính sách phù hợp |
|---|---|---|
| `product_name_at_sale` | Giữ nội dung hóa đơn lịch sử | Không đồng bộ khi tên sản phẩm hiện tại đổi |
| `unit_price_at_sale` | Giữ giá đã áp dụng khi giao dịch | Không thay bằng giá niêm yết hiện tại |
| `customer_name_cache` trong bảng đọc | Hiển thị nhanh tên hiện tại | Cập nhật theo nguồn hoặc chấp nhận độ trễ có giám sát |
| `line_count`, `total_vnd` trong read model | Tránh tổng hợp lại khi đọc | Cập nhật theo giao dịch/sự kiện hoặc làm mới theo lịch |
| `daily_sales_total` | Báo cáo theo ngày | Xác định thời điểm chốt, dữ liệu đến muộn và cách điều chỉnh kỳ đã đóng |

Không có một chính sách duy nhất cho tất cả các cột. Nếu `customer_name_cache` được cập nhật như dữ liệu lịch sử, nó sẽ không phản ánh tên hiện tại. Nếu `product_name_at_sale` bị cập nhật theo danh mục hiện tại, nó sẽ phá lịch sử.

### 6.2. Đặt tên và tài liệu hóa nguồn

Nên thể hiện mục đích trong tên:

- `product_name_at_sale`: ảnh chụp tên tại thời điểm bán.
- `customer_name_cache`: bản sao tên hiện tại phục vụ đọc.
- `total_vnd_cached`: tổng dẫn xuất được duy trì để đọc nhanh.
- `daily_sales_snapshot`: tổng hợp theo kỳ đã chốt.

Tên cần đi kèm tài liệu ngắn hoặc metadata trong thiết kế, ghi rõ **nguồn**, **quy tắc cập nhật**, **độ trễ** và **cách tái tạo**. Đừng để người phát triển sau phải đoán một cột lặp là lịch sử hay cache.

## 7. Các bất thường và rủi ro do lặp dữ liệu

Phi chuẩn hóa có thể giảm công việc đọc nhưng làm tăng chi phí duy trì tính đúng đắn.

### 7.1. Bất thường cập nhật

Nếu `customer_name` được sao chép vào 100.000 đơn và hệ thống muốn hiển thị tên hiện tại, đổi tên khách hàng có thể yêu cầu cập nhật nhiều dòng. Nếu chỉ cập nhật một phần, cùng khách hàng xuất hiện với nhiều tên cache.

Nếu cột được đặt tên `customer_name_at_order` và có nghĩa là tên tại thời điểm đặt, các giá trị khác nhau **có thể hoàn toàn hợp lệ**. Vấn đề chỉ xuất hiện khi ý nghĩa bản sao không được định nghĩa rõ.

### 7.2. Bất thường chèn và xóa

- **Chèn:** muốn tạo bản ghi đơn đọc nhưng chưa có đơn nguồn có thể làm xuất hiện dữ liệu mồ côi.
- **Xóa:** xóa khách hàng khỏi bảng nguồn có thể khiến bản sao vẫn chứa tên cũ; đây có thể là yêu cầu lưu lịch sử hoặc lỗi tùy ngữ nghĩa.
- **Cập nhật:** một luồng ghi quên cập nhật bản sao khiến dữ liệu nguồn và dữ liệu đọc khác nhau.

Bản sao không nên bị xem là nguồn độc lập nếu nó chỉ được tạo để tăng tốc.

### 7.3. Dữ liệu cũ (stale data) và độ trễ

Trong mô hình bất đồng bộ, một sự kiện cũ có thể đến sau sự kiện mới. Nếu không kiểm tra phiên bản, bản sao có thể bị **ghi lùi** về trạng thái cũ.

Ví dụ:

| Sự kiện | Phiên bản | Nội dung |
|---|---:|---|
| `CustomerRenamed` đầu tiên | 8 | Tên = An Nguyễn |
| `CustomerRenamed` mới hơn | 9 | Tên = An Trần |
| Sự kiện phiên bản 8 đến muộn | 8 | Có nguy cơ ghi đè tên phiên bản 9 |

Cách xử lý là giữ `source_version` hoặc thứ tự phiên bản đáng tin cậy và chỉ áp dụng thay đổi phù hợp. Timestamp đơn thuần có thể không đủ nếu đồng hồ giữa các hệ thống lệch hoặc hai sự kiện cùng thời điểm.

### 7.4. Dung lượng và chi phí ghi

Lặp tên, mã và tổng hợp có thể tăng dung lượng. Nếu một thuộc tính dài được sao chép vào hàng triệu dòng, phần lưu trữ và chỉ mục có thể tăng đáng kể. Mỗi lần đổi nguồn có thể tạo thêm nhiều thao tác cập nhật, WAL, khóa và tải sao lưu.

Cần cân nhắc cả:

- Số bản ghi bị ảnh hưởng mỗi lần cập nhật.
- Kích thước giá trị lặp và số chỉ mục có chứa cột đó.
- Tần suất đọc so với tần suất ghi.
- Tốc độ tăng dữ liệu và thời hạn lưu.
- Chi phí rebuild hoặc refresh.

## 8. Phi chuẩn hóa không thay thế khóa và ràng buộc toàn vẹn

Giả sử `order_list_read` lặp `customer_name`. Một khóa ngoại từ `order_list_read.order_id` tới `orders.order_id` có thể bảo vệ rằng đơn nguồn tồn tại. Nhưng nó **không chứng minh `customer_name` đang khớp với `customers.display_name`**.

Tương tự, `product_name_at_sale` có thể khác `products.product_name` một cách hợp lệ. Không nên tạo ràng buộc so sánh hai giá trị đó nếu mục đích là giữ ảnh chụp lịch sử.

Các lớp bảo vệ cần được phân biệt:

| Cơ chế | Bảo vệ điều gì? | Không tự bảo vệ điều gì? |
|---|---|---|
| `PRIMARY KEY` | Định danh hàng trong bảng | Bản sao có phản ánh đúng nguồn không |
| `FOREIGN KEY` | Tham chiếu đến hàng nguồn tồn tại | Giá trị mô tả lặp có cùng nghĩa/cùng phiên bản |
| `UNIQUE` | Không trùng khóa theo phạm vi khai báo | Tính mới của dữ liệu cache |
| `CHECK` | Điều kiện trên giá trị/cùng hàng | Tổng hợp qua nhiều hàng, nhiều bảng |
| **Giao dịch** | Các thao tác trong phạm vi giao dịch cùng commit/rollback | Đồng bộ tự động với hệ thống ngoài giao dịch |
| **Phiên bản/sự kiện** | Có thể phát hiện sự kiện cũ hoặc trùng theo thiết kế | Tính đúng đắn nếu nguồn phát sự kiện sai |
| **Đối soát** | Phát hiện sai lệch giữa bản sao và nguồn | Ngăn mọi sai lệch ngay khi phát sinh |

Nếu lặp dữ liệu giữa hai bảng trong cùng DBMS, có thể duy trì trong một giao dịch. Nếu bản sao ở dịch vụ hoặc kho khác, cần thiết kế nhất quán phân tán và chấp nhận các trạng thái trung gian theo hợp đồng.

## 9. Khi nào nên phi chuẩn hóa?

### Dấu hiệu có thể cân nhắc

- Một truy vấn đọc phổ biến phải nối nhiều bảng hoặc tổng hợp nhiều hàng.
- Cùng một phép tính được lặp lại ở nhiều màn hình/API.
- Độ trễ đọc đã được đo và là vấn đề thực tế.
- Dữ liệu được đọc nhiều hơn cập nhật, hoặc chấp nhận được độ trễ cập nhật có giới hạn.
- Có nguồn sự thật rõ ràng và quy trình tái tạo bản sao.
- Mô hình đọc có hình dạng khác đáng kể so với mô hình ghi.

### Khi chưa nên làm

- Chưa đo hiệu năng và chưa biết truy vấn nào gây chậm.
- Chỉ có một vài bảng nhỏ, truy vấn JOIN đã đáp ứng yêu cầu.
- Dữ liệu mô tả thay đổi rất thường xuyên và cần đọc tức thời.
- Không xác định được nguồn sự thật hoặc quyền cập nhật.
- Không có cách xử lý sự kiện lỗi, bản sao cũ hay rebuild.
- Giá trị lặp nhạy cảm hoặc tạo thêm rủi ro bảo mật/tuân thủ mà lợi ích không bù được.
- Bản sao sẽ làm mờ ý nghĩa lịch sử và hiện hành.

### Quy trình ra quyết định

1. Đo truy vấn hiện tại: thời gian, số lần gọi, số hàng đọc, kế hoạch thực thi và độ trễ ở tải đại diện.
2. Xác định phần công việc cần giảm: JOIN, GROUP BY, tổng hợp, truy cập qua dịch vụ hay truyền dữ liệu.
3. Chọn **loại lặp**: ảnh chụp lịch sử, materialized view, read model hay cột cache.
4. Định nghĩa nguồn sự thật, chính sách cập nhật, độ trễ tối đa và quyền ghi.
5. Xây dựng cơ chế phát hiện sai lệch, retry, tái tạo và đối soát.
6. Thử nghiệm với dữ liệu gần thực tế; so sánh cả đọc, ghi, dung lượng và khả năng vận hành.
7. Chỉ triển khai khi lợi ích đo được lớn hơn chi phí và rủi ro bổ sung.

## 10. Đo hiệu quả trước và sau phi chuẩn hóa

Không nên kết luận “ít JOIN hơn nên chắc chắn nhanh hơn”. DBMS có thể tối ưu JOIN tốt; bản sao có thể làm tăng chi phí ghi và chỉ mục.

Nên đo tối thiểu:

| Nhóm đo | Chỉ số hoặc câu hỏi |
|---|---|
| **Đọc** | p50/p95/p99 latency, thông lượng, số hàng/khối đọc, CPU |
| **Ghi** | thời gian INSERT/UPDATE, khóa chờ, WAL, deadlock, throughput |
| **Tính mới** | độ trễ từ nguồn tới bản sao, số sự kiện tồn đọng |
| **Nhất quán** | số bản ghi lệch trong đối soát, thời gian khắc phục |
| **Lưu trữ** | kích thước bảng, chỉ mục, bản sao và backup |
| **Vận hành** | thời gian refresh/rebuild, tỷ lệ lỗi, khả năng phục hồi |

Trong PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` có thể giúp đánh giá kế hoạch và lượng truy cập bộ đệm/đĩa của truy vấn thực tế. `EXPLAIN ANALYZE` **thực thi câu truy vấn**; cần cẩn trọng với truy vấn ghi và tải sản xuất. Có thể thử trên bản sao dữ liệu hoặc môi trường kiểm thử phù hợp.

Nếu truy vấn ban đầu chậm do thiếu chỉ mục hoặc điều kiện lọc không chọn lọc, thêm một chỉ mục thích hợp có thể giải quyết vấn đề với ít rủi ro hơn việc duy trì bản sao. Phi chuẩn hóa là **một lựa chọn kiến trúc**, không phải bước tối ưu mặc định.

## 11. Lặp dữ liệu trong API và kho dữ liệu

### 11.1. API có thể trả cấu trúc đọc đã tổng hợp

Một API danh sách đơn có thể trả:

```json
{
  "order_code": "DH-DEMO-001",
  "customer": {
    "customer_code": "KH-001",
    "display_name": "An Nguyễn"
  },
  "line_count": 2,
  "total_vnd": 145000
}
```

Đối tượng JSON trên là **hình dạng dữ liệu trả về**, không nhất thiết phản ánh cấu trúc bảng lưu trữ. API có thể tổng hợp từ nhiều bảng, đọc từ materialized view hoặc dùng read model. Việc lặp `display_name` trong phản hồi JSON không có nghĩa phải lưu trùng nó trong mọi bảng giao dịch.

### 11.2. Kho dữ liệu thường lưu dữ liệu dẫn xuất có chủ đích

Trong kho dữ liệu, bảng tổng hợp theo ngày hoặc theo sản phẩm có thể chứa:

- `sales_date`.
- `product_key` hoặc mã sản phẩm tại thời điểm bán.
- `quantity_base` theo đơn vị chuẩn.
- `sales_amount_vnd`.
- `order_count`.

Các tổng hợp này lặp lại kết quả có thể tính từ bảng sự kiện chi tiết. Chúng giúp báo cáo nhanh nhưng phải ghi rõ **định nghĩa chỉ số, thời điểm chốt, quy tắc quy đổi và cách xử lý dữ liệu đến muộn**.

Ví dụ, tổng khối lượng gạo theo kg có thể cộng `1.250 kg` và `500 g` sau khi chuẩn hóa thành `1.750 kg`. Không được cộng thêm `2 L` vào cùng chỉ số khối lượng. Tương tự, doanh thu USD và VND cần được phân nhóm theo mã tiền hoặc quy đổi theo tỷ giá có nguồn/thời điểm rõ ràng.

### 11.3. Không làm mất khả năng truy vết

Một bảng tổng hợp nên cho phép biết:

- Nó được tạo từ nguồn và khoảng thời gian nào?
- Quy tắc tính nào đã áp dụng?
- Đã xử lý dữ liệu cập nhật muộn hay chưa?
- Có thể tái tạo từ dữ liệu chi tiết không?
- Nếu định nghĩa chỉ số đổi, dữ liệu cũ được giữ, tính lại hay đánh phiên bản?

Phi chuẩn hóa trong kho dữ liệu có thể là một phần bình thường của thiết kế phân tích. Nhưng **mỗi bản sao vẫn cần ngữ nghĩa, nguồn gốc và quy trình làm mới rõ ràng**.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
|---|---|
| “Phi chuẩn hóa là thiết kế sai chuẩn.” | Đây là lựa chọn có chủ đích khi có lý do và kiểm soát phù hợp; không phải lỗi tự động. |
| “Ít JOIN hơn luôn nhanh hơn.” | Cần đo; chỉ mục, kế hoạch truy vấn và bộ nhớ đệm có thể khiến JOIN rất hiệu quả. |
| “View đã lưu dữ liệu để đọc nhanh.” | View thông thường không lưu kết quả; materialized view mới lưu kết quả đã làm mới. |
| “Mọi dữ liệu mô tả lặp đều phải đồng bộ với nguồn hiện tại.” | Ảnh chụp lịch sử phải giữ nguyên theo thời điểm; cache mới cần chính sách đồng bộ. |
| “Giữ tên sản phẩm trên hóa đơn là cache.” | Đó là dữ liệu lịch sử nếu tên phải phản ánh chứng từ tại thời điểm bán. |
| “Có khóa ngoại là bản sao mô tả luôn đúng.” | FK bảo vệ liên kết, không tự xác minh giá trị mô tả lặp có mới/đúng theo nguồn hay không. |
| “Cập nhật nguồn xong rồi gửi sự kiện là đủ.” | Tiến trình có thể dừng giữa hai bước; cần outbox hoặc cơ chế tin cậy tương đương. |
| “Sự kiện đến sau luôn là sự kiện mới hơn.” | Sự kiện có thể đến sai thứ tự; cần phiên bản hoặc quy tắc sắp thứ tự đáng tin cậy. |
| “Bảng tổng hợp có thể thay thế hoàn toàn dữ liệu chi tiết.” | Tổng hợp thường không đủ để truy vết hoặc tính lại theo định nghĩa mới. |
| “Lưu cả số lượng gốc và số lượng chuẩn hóa không có rủi ro.” | Hai bản sao có thể lệch; phải lưu quy tắc/phiên bản và có kiểm tra đối soát. |
| “Chỉ cần refresh materialized view theo giờ là phù hợp.” | Tần suất phải dựa vào yêu cầu độ mới và khả năng chấp nhận dữ liệu cũ. |
| “Phi chuẩn hóa chỉ tăng dung lượng.” | Nó còn tăng chi phí ghi, khóa, WAL, sao lưu, đồng bộ, kiểm thử và xử lý sự cố. |

## 13. Bài tập tự kiểm tra

**Câu 1.** Trong mô hình chuẩn hóa, tên khách hàng hiện tại được lưu ở `customers`. Vì sao không cần sao chép tên vào mọi đơn hàng nếu màn hình có thể JOIN?

**Câu 2.** Một hóa đơn phải giữ đúng tên sản phẩm tại ngày bán. Nếu sản phẩm đổi tên sau đó, `product_name_at_sale` nên được cập nhật không? Vì sao?

**Câu 3.** Phân biệt `product_name_at_sale` với `customer_name_cache` trong một bảng đọc.

**Câu 4.** Một `VIEW` trong PostgreSQL có tự lưu kết quả JOIN và GROUP BY không? Cơ chế nào có thể lưu kết quả?

**Câu 5.** Vì sao materialized view có thể trả dữ liệu cũ? Điều kiện nào cần xem xét khi dùng `REFRESH MATERIALIZED VIEW CONCURRENTLY`?

**Câu 6.** Một bảng `order_list_read` lặp tên khách hàng để đọc nhanh. Nguồn sự thật vẫn là `customers`. Nêu hai cách duy trì bản sao và một rủi ro của mỗi cách.

**Câu 7.** Vì sao không nên gửi sự kiện cập nhật read model sau khi commit nguồn mà không có outbox hoặc cơ chế tin cậy khác?

**Câu 8.** Sự kiện phiên bản 8 đến sau sự kiện phiên bản 9. Cần dùng thông tin nào để tránh ghi lùi bản sao?

**Câu 9.** Một bảng dòng đơn giữ `product_id` và `product_name_at_sale`. Vì sao giữ cả hai có thể hợp lý?

**Câu 10.** Phi chuẩn hóa giúp giảm JOIN nhưng làm tăng công việc ở bước nào? Hãy nêu ít nhất ba chi phí.

**Câu 11.** Truy vấn hiện tại chậm vì thiếu chỉ mục. Có nên tạo bản sao dữ liệu ngay không? Cần làm gì trước?

**Câu 12.** Khi tổng hợp số lượng `1.250 kg`, `500 g` và `2 L`, giá trị nào có thể cộng chung và cần làm gì trước?

### Đáp án gợi ý

1. Vì tên hiện tại có một nguồn quản lý ở `customers`; sao chép vào mọi đơn tạo dư thừa và làm phát sinh cập nhật nhiều nơi khi tên đổi.
2. **Không**, nếu đó là ảnh chụp lịch sử. Tên trên hóa đơn phải phản ánh dữ liệu tại thời điểm bán.
3. `product_name_at_sale` là sự thật lịch sử đã chốt; `customer_name_cache` là bản sao dẫn xuất để đọc nhanh và phải được đồng bộ hoặc chấp nhận độ trễ.
4. **Không.** View thông thường lưu định nghĩa truy vấn; `MATERIALIZED VIEW` lưu kết quả tại thời điểm làm mới.
5. Vì bảng nguồn đã thay đổi sau lần refresh. `CONCURRENTLY` cần materialized view đã được nạp và có chỉ mục `UNIQUE` phù hợp trên tất cả hàng, không phải chỉ mục biểu thức/partial.
6. Cập nhật đồng bộ trong cùng giao dịch: giữ nguồn và bản sao cùng commit nhưng tăng công việc ghi/khóa. Cập nhật bất đồng bộ qua sự kiện: giảm phụ thuộc đồng bộ nhưng có độ trễ, retry và nguy cơ sự kiện đến sai thứ tự.
7. Tiến trình có thể dừng sau commit nhưng trước khi gửi, khiến nguồn đã đổi còn read model không nhận sự kiện. Outbox ghi sự kiện trong cùng giao dịch nguồn.
8. Dùng `source_version` hoặc thứ tự phiên bản đáng tin cậy; chỉ áp dụng sự kiện mới hơn theo chính sách.
9. `product_id` liên kết tới thực thể sản phẩm chuẩn; `product_name_at_sale` giữ nội dung mô tả lịch sử của dòng giao dịch.
10. Tăng chi phí INSERT/UPDATE, dung lượng và chỉ mục, đồng bộ, khóa/giao dịch, đối soát, rebuild và xử lý sự kiện lỗi.
11. Chưa nên. Đo và kiểm tra `EXPLAIN`/`EXPLAIN ANALYZE`, chỉ mục, điều kiện lọc và dữ liệu trước; chỉ phi chuẩn hóa nếu phần đọc vẫn là nút thắt đáng kể.
12. Có thể đổi `500 g = 0,5 kg` rồi cộng với `1,250 kg` thành `1,750 kg`. `2 L` thuộc thể tích, phải tổng hợp riêng.

## Ghi nhớ

- **Phi chuẩn hóa** là lặp dữ liệu có chủ đích để giảm công việc đọc, nhưng phải đánh đổi với chi phí ghi, dung lượng và trách nhiệm nhất quán.
- Phân biệt **ảnh chụp lịch sử** với **bản sao tối ưu đọc**: một loại giữ nguyên sự thật tại thời điểm giao dịch, loại kia phải có chính sách cập nhật hoặc độ trễ rõ ràng.
- **View thông thường** không lưu kết quả; **materialized view** và **read model** có thể lưu dữ liệu dẫn xuất nhưng cần refresh, đồng bộ hoặc rebuild.
- Giữ **khóa tham chiếu tới thực thể nguồn** khi cần truy vết; dữ liệu mô tả lặp cần tên và ngữ nghĩa thể hiện rõ mục đích.
- Nếu cập nhật bất đồng bộ, cần phiên bản, idempotency, retry, outbox và đối soát để xử lý sự kiện lỗi hoặc đến sai thứ tự.
- Chỉ phi chuẩn hóa sau khi đo truy vấn, xác định nguồn sự thật, độ mới yêu cầu và khả năng vận hành; tối ưu đọc phải được đánh giá cùng toàn bộ vòng đời dữ liệu.
