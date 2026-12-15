# Xác định nguồn dữ liệu chuẩn khi có nhiều bản biểu diễn

## 1. Vì sao phi chuẩn hóa làm xuất hiện câu hỏi “bản nào đúng”?

Một hệ thống thương mại điện tử cần hiển thị nhanh danh sách đơn hàng. Trong cơ sở dữ liệu, mỗi dòng mua hàng được lưu ở bảng `order_items`, nhưng màn hình danh sách lại cần ngay **tổng tiền hàng của mỗi đơn**. Để tránh cộng lại hàng chục dòng sản phẩm mỗi lần đọc, nhóm phát triển bổ sung cột `orders.items_total_vnd`.

Bây giờ cùng một con số có thể được biểu diễn hai cách:

- **Dữ liệu chi tiết:** `SUM(order_items.quantity * order_items.unit_price_vnd)`.
- **Giá trị tổng đã lưu:** `orders.items_total_vnd`.

Nếu chỉnh số lượng ở một dòng hàng mà quên cập nhật tổng, một đơn có thể đồng thời hiển thị **285.000 VND** ở trang danh sách và **405.000 VND** ở trang chi tiết. Cả hai truy vấn đều chạy thành công; vấn đề là **hai bản biểu diễn đã lệch nhau**.

Những trường hợp tương tự xảy ra khi:

- Tên sản phẩm được lưu trong bảng sản phẩm, bộ nhớ đệm, chỉ mục tìm kiếm và kho dữ liệu phân tích.
- Trạng thái đơn hàng được lưu ở bảng nghiệp vụ và bảng phục vụ báo cáo.
- Số lượng hàng tồn kho được tính từ các phát sinh nhập/xuất nhưng cũng được lưu thành số dư hiện tại.
- Thông tin khách hàng được đồng bộ giữa hệ thống bán hàng, CRM và dịch vụ gửi email.
- Giá sản phẩm hiện tại và giá đã chốt trên hóa đơn **cố ý khác nhau**.

Trong chương **Phi chuẩn hóa** của học phần **DATABASE_FUNDAMENTALS**, bài này trả lời câu hỏi:

> Khi cùng một thông tin xuất hiện ở nhiều nơi, làm thế nào xác định **nguồn dữ liệu chuẩn** (*source of truth*), phân biệt bản sao hợp lệ với sự thật lịch sử khác nhau, và giữ những bản biểu diễn nhất quán?

**Sau bài học, người học có thể:**

1. Phân biệt dữ liệu chuẩn, bản dẫn xuất, bản sao, cache, snapshot và bản tổng hợp.
2. Xác định nguồn chuẩn **theo từng sự thật nghiệp vụ**, không chọn một bảng làm chuẩn cho mọi tình huống.
3. Ghi rõ quy tắc cập nhật, tính lại, độ trễ và quyền sở hữu dữ liệu.
4. Chọn giữa tính khi đọc, đồng bộ trong giao dịch và đồng bộ bất đồng bộ.
5. Giải thích những lỗi như *dual write*, xử lý sự kiện trùng, đảo thứ tự và dữ liệu đọc cũ.
6. Thiết kế truy vấn SQL kiểm tra lệch tổng tiền, xử lý truy cập đồng thời, đối soát và tái dựng bản dẫn xuất.
7. Đánh giá chi phí phi chuẩn hóa so với lợi ích về tốc độ truy vấn và khả năng mở rộng.

Các ví dụ sử dụng **PostgreSQL**, kết nối với các khái niệm mô hình quan hệ, khóa, ràng buộc toàn vẹn, giao dịch, chỉ mục và vận hành kho dữ liệu của DATABASE_FUNDAMENTALS.

---

## 2. Khái niệm cốt lõi: một sự thật, nhiều cách biểu diễn

### 2.1. Nguồn dữ liệu chuẩn là gì?

**Nguồn dữ liệu chuẩn** (*source of truth*, hoặc *authoritative source*) là nơi hoặc cơ chế được công nhận có **quyền xác định một sự thật nghiệp vụ cụ thể**.

Ví dụ:

- Hồ sơ sản phẩm do bộ phận quản lý danh mục duy trì có thể là nguồn chuẩn của **tên sản phẩm hiện tại**.
- Dòng hàng đã chốt trong đơn là nguồn chuẩn của **đơn giá đã bán cho dòng đó**.
- Các giao dịch nhập/xuất kho đã được xác nhận có thể là nguồn chuẩn cho việc **đối soát tồn kho**, trong khi bảng số dư hiện tại là một trạng thái được kiểm soát giao dịch.
- Trong một kiến trúc khác, bảng tồn kho hiện tại lại là bản ghi có thẩm quyền khi đặt giữ hàng, còn các sự kiện phục vụ kiểm toán. Điều này phải được **quy định rõ theo thiết kế**, không mặc định một mô hình áp dụng cho mọi hệ thống.

**Nguồn chuẩn không đồng nghĩa với:**

- Bảng có nhiều cột nhất.
- CSDL nằm ở máy chủ “chính”.
- Nguồn cập nhật gần nhất theo thời gian hệ thống.
- Dữ liệu trả về nhanh nhất.
- Bản sao mà người dùng nhìn thấy nhiều nhất.
- Bảng được đặt tên `master` hay `source_of_truth`.

Một nguồn chỉ thật sự có thẩm quyền khi **quy tắc nghiệp vụ, luồng ghi, ràng buộc và trách nhiệm vận hành** cùng công nhận vai trò đó.

### 2.2. Bốn loại biểu diễn thường gặp

| Loại | Bản chất | Ví dụ | Được cập nhật độc lập? |
| --- | --- | --- | --- |
| **Nguồn chuẩn** | Bản ghi/cơ chế được công nhận quyết định một sự thật | `products.current_price_vnd` cho giá niêm yết hiện tại | Có, qua quy trình ghi hợp lệ của chủ sở hữu |
| **Bản dẫn xuất** (*derived value*) | Tính từ dữ liệu khác theo công thức | Tổng tiền hàng bằng tổng các dòng đã chốt | Không nên chỉnh tay nếu nguồn chuẩn là dòng hàng |
| **Bản sao/đọc tối ưu** (*replica, cache, read model*) | Phục vụ đọc, tìm kiếm hoặc phân phối nhanh | Redis cache, search index, materialized view | Thường phải theo cập nhật từ nguồn; không được tự tạo sự thật trái nguồn |
| **Bản chụp lịch sử** (*snapshot*) | Ghi lại giá trị đúng ở một mốc sự kiện | `order_items.unit_price_vnd` lúc đặt | Không nên bị ghi đè khi dữ liệu hiện tại thay đổi |

Bảng trên là cách phân vai **theo mục đích**, không phải quy định rằng mọi dữ liệu đều chỉ thuộc một trong bốn loại. Một bản trạng thái được cập nhật giao dịch có thể là nguồn chuẩn cho một phép ra quyết định trực tuyến và đồng thời được tái dựng/đối soát từ một nhật ký sự kiện.

### 2.3. Một sự thật khác với hai sự thật có vẻ giống nhau

Giả sử ngày 01/12, giá niêm yết sản phẩm là 120.000 VND và khách mua với đơn giá đó. Ngày 05/12, cửa hàng đổi giá niêm yết lên 130.000 VND.

Ta có:

```text
products.current_price_vnd             = 130000
order_items.unit_price_vnd (đơn 01/12) = 120000
```

**Không có mâu thuẫn.** Hai cột trả lời hai câu hỏi khác nhau:

- “Giá hiện tại trên danh mục là bao nhiêu?”
- “Khách đã chấp nhận đơn giá nào ở giao dịch cũ?”

Nếu ứng dụng sửa `order_items.unit_price_vnd` thành 130.000 chỉ để “đồng bộ” với danh mục, hệ thống đã **làm sai lịch sử**.

Nguyên tắc quan trọng nhất:

> Chỉ đối soát hoặc đồng bộ hai giá trị sau khi xác nhận chúng **cùng định nghĩa, cùng đối tượng, cùng mốc thời gian và cùng đơn vị đo**.

## 3. Tại sao lại có nhiều bản biểu diễn?

### 3.1. Tối ưu truy vấn đọc

Trong lược đồ chuẩn hóa, dữ liệu khách, đơn hàng và dòng hàng thường nằm ở các bảng khác nhau. Để hiển thị một danh sách đơn, ứng dụng có thể phải `JOIN`, `GROUP BY` và cộng tiền.

Nếu đây là truy vấn lặp lại với lưu lượng lớn, một cột tổng hoặc bảng read model có thể giảm chi phí tính lại. Đó là **phi chuẩn hóa có chủ đích**, không phải lý do để xóa các ràng buộc và khóa của mô hình gốc.

### 3.2. Tìm kiếm và phân phối

Một chỉ mục tìm kiếm có thể giữ bản sao tên sản phẩm, mô tả và nhãn để tìm kiếm văn bản nhanh. Redis cache có thể giữ thông tin sản phẩm phổ biến. CDN có thể giữ bản sao ảnh hoặc nội dung tĩnh.

Các bản này có thể **khác về cấu trúc** với dữ liệu trong DBMS, nhưng vẫn phải có một quy tắc để biết bản ghi nào là nguồn cập nhật và khi nào cache/index phải được xây dựng lại.

### 3.3. Báo cáo và phân tích

Kho dữ liệu phân tích có thể có bảng `daily_sales` chứa doanh thu mỗi ngày, trong khi hệ thống giao dịch giữ các đơn, thanh toán và hoàn tiền chi tiết.

Bảng tổng hợp tồn tại để **đọc nhanh theo ngày**, không nên trở thành một nơi độc lập cho phép người dùng sửa doanh thu mà không có dữ liệu nguồn.

### 3.4. Dữ liệu lịch sử và tuân thủ

Một hóa đơn có thể lưu tên người mua, địa chỉ và đơn giá tại **thời điểm phát hành**. Những giá trị này có chủ đích **không thay đổi** theo hồ sơ khách hiện tại. Đây thường là **snapshot của sự thật lịch sử**, không phải một cache cần làm mới.

### 3.5. Hệ thống nhiều dịch vụ

Một ứng dụng có thể có dịch vụ sản phẩm, dịch vụ đơn hàng, dịch vụ thanh toán và hệ phân tích. Mỗi dịch vụ có thể sở hữu một loại dữ liệu, rồi cung cấp sự kiện/API cho dịch vụ khác tạo bản sao phục vụ đọc.

**Không phải cứ dùng microservices mới cần nguồn chuẩn**; ngay trong một DBMS có hai cột biểu diễn cùng phép tính cũng có thể xuất hiện vấn đề lệch dữ liệu.

## 4. Chọn nguồn chuẩn theo từng sự thật nghiệp vụ

Thay vì hỏi “database nào là chuẩn?”, hãy bắt đầu từ **danh mục các sự thật nghiệp vụ**.

### 4.1. Bảng phân quyền sự thật

| Sự thật cần biết | Nguồn chuẩn gợi ý trong ví dụ | Bản biểu diễn khác | Quy tắc |
| --- | --- | --- | --- |
| Tên sản phẩm **hiện tại** | `products.display_name` | Cache, search index, trang danh sách | Sửa ở sản phẩm; phân phối cập nhật tới bản sao |
| Giá niêm yết **hiện tại** | `products.current_price_vnd` | Cache danh mục, tìm kiếm | Không suy ra từ giá trên đơn cũ |
| Đơn giá **đã chốt** | `order_items.unit_price_vnd` | Hóa đơn, báo cáo theo dòng | Không tự sửa khi bảng giá thay đổi |
| Tên sản phẩm **tại lúc đặt** | `order_items.product_name_at_order` | Bản in hóa đơn | Đây là snapshot lịch sử, không phải cache tên hiện tại |
| Số lượng đã đặt ở mỗi dòng | `order_items.quantity` | Tổng đơn, dashboard | Nếu nghiệp vụ cho phép sửa, cập nhật theo giao dịch |
| Tổng tiền hàng của đơn, không gồm thuế/phí/chiết khấu | Công thức từ `order_items` đã chốt | `orders.items_total_vnd` và read model | Cột tổng là bản dẫn xuất, phải tính lại/đối soát |
| Trạng thái đơn hiện tại | `orders.status` trong **thiết kế ví dụ** | Cache, dashboard | Mọi chuyển trạng thái phải theo luồng ghi có thẩm quyền |
| Ngày thu tiền thực tế | Giao dịch thu tiền đã được xác nhận và đối soát | Báo cáo dòng tiền | Không suy ra từ chỉ một cột trạng thái đơn |
| Lượt xem sản phẩm hôm qua | Các sự kiện đo lường đã nhận theo định nghĩa | `daily_product_views` | Tổng hợp có quy tắc loại trùng, múi giờ và dữ liệu đến trễ |

Bảng chỉ là **quyết định kiến trúc cho ví dụ**, không phải chân lý chung về thanh toán, tồn kho hay kế toán. Với hệ thống thanh toán ngoài, quyền quyết định giao dịch có thật hay không có thể thuộc nhà cung cấp; bản ghi trong CSDL nội bộ phải dựa vào kết quả đã được xác minh và đối soát. Với một hệ thống event-sourced, sự kiện có thể là nguồn chuẩn của trạng thái thay vì một cột hiện tại.

### 4.2. Bộ câu hỏi phải trả lời cho mỗi trường

Trước khi thêm một cột sao chép, hãy ghi lại:

1. **Định nghĩa:** Trường nói về điều gì? Ví dụ “giá hiện tại” hay “giá tại lúc đặt”?
2. **Đơn vị và mốc thời gian:** VND hay USD; ngày theo UTC hay giờ Việt Nam; trước hay sau hoàn tiền?
3. **Đối tượng và mức hạt:** Một sản phẩm, một dòng hàng, một đơn hay một ngày?
4. **Chủ sở hữu:** Dịch vụ/quy trình nào được phép thay đổi sự thật?
5. **Nguồn chuẩn:** Hàng/bảng/sự kiện/API nào quyết định giá trị?
6. **Công thức hoặc quy tắc đồng bộ:** Nếu là bản dẫn xuất, tính từ những trường nào?
7. **Cam kết độ mới:** Phải nhất quán ngay khi giao dịch commit hay được trễ vài giây/phút?
8. **Cách phục hồi:** Khi bản sao sai/mất, có thể xây dựng lại từ đâu?
9. **Kiểm soát và đối soát:** Cách phát hiện và sửa lệch là gì?

Nếu không trả lời được các câu trên, một bản sao mới rất dễ trở thành **nguồn chuẩn thứ hai ngoài ý muốn**.

## 5. Kiến trúc minh họa: đơn hàng có tổng tiền lưu sẵn

Ta thiết kế một mô hình quan hệ với:

- `customers`: hồ sơ khách hiện tại.
- `products`: danh mục sản phẩm hiện tại.
- `orders`: đơn hàng và tổng tiền hàng **được lưu để đọc nhanh**.
- `order_items`: từng dòng đã chốt, nguồn chuẩn cho phép tính tổng tiền hàng.

Sơ đồ:

```mermaid
flowchart TB
    A["customers<br/>thông tin khách hiện tại"] --> O["orders<br/>trạng thái + tổng tiền cache"]
    P["products<br/>tên & giá niêm yết hiện tại"] --> I["order_items<br/>số lượng + giá chốt"]
    O --> I
    I --> S["SUM(quantity × unit_price_vnd)<br/>nguồn tính toán tổng"]
    S -. "cập nhật/đối soát" .-> O
    P -. "ảnh chụp lúc đặt" .-> I
    O -. "đồng bộ" .-> R["read model / analytics<br/>bản sao để đọc"]
```

Trong sơ đồ, mũi tên “ảnh chụp lúc đặt” **không có nghĩa tự động đồng bộ giá** sau khi đặt. Nó biểu thị việc lấy thông tin tại thời điểm tạo giao dịch và lưu thành sự thật lịch sử riêng.

### 5.1. DDL PostgreSQL tự chứa

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL
);

CREATE TABLE products (
    product_id        BIGINT PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    display_name      TEXT NOT NULL,
    current_price_vnd NUMERIC(18, 0) NOT NULL
                      CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id        BIGINT PRIMARY KEY,
    customer_id     BIGINT NOT NULL
                    REFERENCES customers(customer_id),
    status          TEXT NOT NULL DEFAULT 'OPEN'
                    CHECK (status IN ('OPEN', 'CONFIRMED', 'CANCELLED')),
    items_total_vnd NUMERIC(20, 0) NOT NULL DEFAULT 0
                    CHECK (items_total_vnd >= 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE order_items (
    order_id               BIGINT NOT NULL
                           REFERENCES orders(order_id),
    line_no                INTEGER NOT NULL
                           CHECK (line_no > 0),
    product_id             BIGINT NOT NULL
                           REFERENCES products(product_id),
    product_name_at_order  TEXT NOT NULL,
    quantity               INTEGER NOT NULL
                           CHECK (quantity > 0),
    unit_price_vnd         NUMERIC(18, 0) NOT NULL
                           CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Ba đặc điểm cần phân biệt:**

1. `products.current_price_vnd` và `order_items.unit_price_vnd` không phải hai bản sao phải giống nhau: một giá hiện hành và một giá chốt.
2. `order_items.quantity` và `order_items.unit_price_vnd` là các giá trị đầu vào cho công thức tổng tiền hàng.
3. `orders.items_total_vnd` là **bản dẫn xuất** được lưu vì mục đích truy vấn. Ràng buộc `CHECK (items_total_vnd >= 0)` chỉ bảo đảm không âm, **không** tự bảo đảm bằng tổng các dòng hàng.

Theo định nghĩa của ví dụ:

\[
\operatorname{items\_total\_vnd}(o)
=
\sum_{i\in\operatorname{items}(o)}
\operatorname{quantity}(i)\times\operatorname{unit\_price\_vnd}(i)
\]

Quy ước đơn chưa có dòng cho tổng tiền hàng bằng 0. Đây **không** phải công thức số tiền thanh toán cuối cùng nếu còn thuế, phí vận chuyển, chiết khấu, hoàn tiền hoặc quy tắc làm tròn.

### 5.2. Thêm dữ liệu và chốt snapshot

```sql
INSERT INTO customers(customer_id, full_name)
VALUES (1, 'An');

INSERT INTO products(
    product_id, sku, display_name, current_price_vnd
) VALUES
    (10, 'BINH-01', 'Bình giữ nhiệt', 120000),
    (20, 'SO-01', 'Sổ tay', 45000);

BEGIN;

INSERT INTO orders(
    order_id, customer_id, status, items_total_vnd
) VALUES (1001, 1, 'OPEN', 0);

-- Quy ước: mọi thao tác sửa dòng hàng đều giữ khóa hàng orders
-- trước khi sửa, giúp tuần tự hóa các thay đổi trên cùng một đơn.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

-- Giá và tên được sao chụp tại thời điểm thêm dòng hàng.
INSERT INTO order_items(
    order_id, line_no, product_id,
    product_name_at_order, quantity, unit_price_vnd
)
SELECT 1001, 1, product_id, display_name, 2, current_price_vnd
FROM products
WHERE product_id = 10;

INSERT INTO order_items(
    order_id, line_no, product_id,
    product_name_at_order, quantity, unit_price_vnd
)
SELECT 1001, 2, product_id, display_name, 1, current_price_vnd
FROM products
WHERE product_id = 20;

-- Tính bản dẫn xuất ngay trong cùng giao dịch.
UPDATE orders AS o
SET items_total_vnd = (
    SELECT COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
    FROM order_items AS i
    WHERE i.order_id = o.order_id
)
WHERE o.order_id = 1001;

COMMIT;
```

Sau khi commit:

| order_id | line_no | product_id | quantity | unit_price_vnd | Thành tiền |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 120000 | 240000 |
| 1001 | 2 | 20 | 1 | 45000 | 45000 |

`orders.items_total_vnd = 285000`.

**Giới hạn cần hiểu:** `BEGIN ... COMMIT` bảo đảm các thao tác trong ví dụ là một giao dịch, nhưng bảo đảm tổng luôn đúng về sau còn phụ thuộc vào việc **mọi đường ghi** vào `order_items` tuân thủ quy trình tương tự. Nếu một script sửa dòng hàng trực tiếp mà không tính lại tổng, cột tổng vẫn có thể lệch.

Vì ví dụ tạo bảng với ID tường minh, không có cơ chế IDENTITY/sequence cần đồng bộ. Trong ứng dụng thật có thể thay bằng ID tự sinh, lấy qua `INSERT ... RETURNING`.

### 5.3. Thay đổi giá danh mục không được viết lại lịch sử

Giả sử ngày hôm sau giá niêm yết của sản phẩm 10 tăng:

```sql
UPDATE products
SET current_price_vnd = 130000,
    display_name = 'Bình giữ nhiệt cao cấp'
WHERE product_id = 10;
```

Khi đọc danh mục, sản phẩm 10 có **giá hiện hành 130000**. Nhưng dòng hàng 1001/1 vẫn có:

```text
product_name_at_order = "Bình giữ nhiệt"
unit_price_vnd        = 120000
quantity              = 2
```

Giữ nguyên như vậy là đúng: đây là **snapshot tại thời điểm đặt hàng**. Không chạy một tác vụ “đồng bộ tất cả `unit_price_vnd` từ `products.current_price_vnd`”, bởi tác vụ ấy sẽ làm sai giá giao dịch lịch sử.

Nếu cần lưu bảng giá theo thời điểm hiệu lực, nên mô hình hóa phiên bản giá hoặc các khoảng hiệu lực, và chỉ chốt giá khi nghiệp vụ xác nhận.

### 5.4. Truy vấn đối soát tổng tiền

Đây là phép kiểm tra cột tổng đã lưu so với công thức nguồn:

```sql
SELECT
    o.order_id,
    o.items_total_vnd AS stored_total_vnd,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.items_total_vnd
HAVING o.items_total_vnd
    <> COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
ORDER BY o.order_id;
```

- **Không có dòng kết quả**: trong ảnh chụp dữ liệu mà truy vấn nhìn thấy, chưa phát hiện đơn có tổng lệch.
- **Có dòng kết quả**: bản dẫn xuất và công thức từ dòng hàng khác nhau; phải tìm nguyên nhân trước khi sửa.
- `COALESCE` xử lý trường hợp đơn chưa có dòng: `SUM` trên tập rỗng là `NULL` nhưng tổng theo định nghĩa là 0.

Truy vấn này là một **công cụ đối soát**, không thay thế kiểm soát tại thời điểm ghi. Với cơ sở dữ liệu lớn, kiểm tra toàn bộ mỗi lần có thể tốn tài nguyên; cần thiết kế đối soát tăng dần hoặc theo lô.

## 6. Xác định bản nào được phép ghi và bản nào chỉ được đọc

Một nguyên nhân thường gặp gây lệch dữ liệu là **có nhiều nơi cùng được phép chỉnh một sự thật**.

### 6.1. Quy tắc “một nơi quyết định, nhiều nơi đọc”

Đối với một sự thật cụ thể, hãy xác định:

- **Owner:** dịch vụ/nghiệp vụ chịu trách nhiệm chấp nhận thay đổi.
- **Write API / transaction boundary:** con đường chính thức để thay đổi.
- **Authoritative fields:** cột, bảng hay chuỗi sự kiện được công nhận là chuẩn.
- **Read models:** cache, chỉ mục, tổng hợp, bảng phục vụ giao diện.
- **Propagation:** cách cập nhật bản dẫn xuất và thời gian tối đa có thể trễ.
- **Repair:** có thể tính lại hoặc sao chép lại từ nguồn nào.

Ví dụ:

```text
Thay giá niêm yết:
    Product Admin API -> products.current_price_vnd
    products -> event/outbox -> search index, cache danh mục

Thay số lượng dòng đơn:
    Order API -> order_items.quantity
    trong cùng transaction -> orders.items_total_vnd
    sau commit -> analytics/read model

In lại hóa đơn cũ:
    order_items.unit_price_vnd + product_name_at_order
    KHÔNG đọc giá/tên hiện tại từ products để ghi đè lịch sử
```

Nếu dịch vụ tìm kiếm, giao diện quản trị và dịch vụ đơn hàng đều tự cập nhật `products.current_price_vnd` theo nguồn riêng mà không có quy tắc ưu tiên, xung đột rất dễ phát sinh.

### 6.2. Nguồn chuẩn có thể thuộc những hệ thống khác nhau

Một doanh nghiệp có thể dùng:

- CRM làm hệ thống có thẩm quyền của **thông tin liên hệ đã được xác nhận**.
- ERP làm hệ thống có thẩm quyền của **mã vật tư và trạng thái hạch toán**.
- Nền tảng bán hàng làm hệ thống có thẩm quyền của **dòng đơn hàng đã được chấp nhận**.
- Bộ xử lý thanh toán làm nơi xác nhận **giao dịch thu tiền**, sau đó hệ thống nội bộ lưu chứng cứ và đối soát.

Không có yêu cầu tất cả sự thật phải đặt trong **một cơ sở dữ liệu vật lý**. “Single source of truth” nên được hiểu là **mỗi sự thật có nguồn có thẩm quyền rõ ràng**, không phải một bảng chứa mọi thông tin của công ty.

### 6.3. Bản chủ (*master*) không luôn là bản nhiều người xem nhất

Một dashboard được truy cập một triệu lần một ngày vẫn có thể chỉ là **bản dẫn xuất**. Một bảng sự kiện được đọc ít vẫn có thể là **nguồn có thẩm quyền** cho việc kiểm toán.

Độ phổ biến khi đọc, tốc độ truy vấn và tính thuận tiện không tự tạo ra quyền quyết định sự thật.

## 7. Ba chiến lược duy trì bản dẫn xuất

### 7.1. Chiến lược A — Không lưu bản sao: tính khi đọc

```sql
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS items_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id
ORDER BY o.order_id;
```

Đây là truy vấn **không phụ thuộc** vào giá trị `orders.items_total_vnd`; nó tính từ nguồn dòng hàng.

Có thể bọc trong `VIEW`:

```sql
CREATE VIEW order_item_totals_live AS
SELECT
    o.order_id,
    COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
        AS items_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.order_id;
```

`VIEW` thông thường trong PostgreSQL lưu **định nghĩa truy vấn**, không lưu cố định toàn bộ kết quả của biểu thức. Nó giảm việc viết lại logic nhưng **không mặc nhiên làm truy vấn nhanh hơn**; chi phí vẫn phụ thuộc kế hoạch thực thi và lượng dữ liệu.

**Ưu điểm:** không phát sinh một giá trị tổng lưu riêng có thể lỗi thời.

**Hạn chế:** truy vấn nặng nếu tính lặp lại trên tập lớn; cần kiểm tra `EXPLAIN`, chỉ mục và khả năng cache. Truy vấn vẫn chịu ngữ nghĩa snapshot của giao dịch đang đọc.

### 7.2. Chiến lược B — Đồng bộ trong cùng giao dịch DBMS

Thực hiện:

1. Khóa hoặc điều phối đúng bản ghi đơn theo quy tắc đồng thời.
2. Thay đổi `order_items`.
3. Tính lại `orders.items_total_vnd`.
4. `COMMIT` cả hai thay đổi.

Ví dụ sửa số lượng từ 2 lên 3:

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001
  AND line_no = 1;

UPDATE orders AS o
SET items_total_vnd = (
    SELECT COALESCE(SUM(i.quantity * i.unit_price_vnd), 0)
    FROM order_items AS i
    WHERE i.order_id = o.order_id
)
WHERE o.order_id = 1001;

COMMIT;
```

Khi áp dụng trên dữ liệu mục 5, tổng mới là:

\[
3\times 120000 + 1\times 45000 = 405000\ \text{VND}.
\]

**Ưu điểm:** khi tất cả đường ghi cùng tuân thủ giao thức và giao dịch thành công, bản dẫn xuất có thể được cập nhật **cùng thời điểm commit** với nguồn chi tiết.

**Rủi ro và điều kiện:**

- Nếu một đường ghi bỏ qua bước tính tổng, tổng vẫn lệch.
- Nếu nhiều request cùng sửa một đơn, cần phối hợp khóa hoặc cơ chế kiểm soát đồng thời; `SELECT ... FOR UPDATE` trên **cùng hàng đơn trước khi sửa dòng** là một cách tuần tự hóa các writer cùng tuân thủ quy ước.
- Nếu cần ngăn tổng âm, đơn bị sửa sau khi xác nhận hoặc vi phạm chính sách khác, phải thêm kiểm tra nghiệp vụ.
- Trong giao dịch dài, việc giữ khóa hàng làm tăng thời gian chờ và có thể gây deadlock nếu các giao dịch khóa nhiều đối tượng theo thứ tự khác nhau.

**Không nhầm:** Chỉ đặt `BEGIN` và `COMMIT` mà không kiểm tra điều kiện cập nhật/khóa đồng thời **không tự đảm bảo mọi bất biến**. Nếu ứng dụng đọc giá trị cũ rồi tính tổng bằng dữ liệu lỗi thời, có thể gặp lost update hoặc race; cần thiết kế thứ tự và cách tính toán phù hợp.

### 7.3. Chiến lược C — Đồng bộ bất đồng bộ sau commit

Sử dụng khi bản đọc có thể chậm một khoảng thời gian đã định.

```mermaid
flowchart LR
    A["API nghiệp vụ"] --> T["Giao dịch DBMS<br/>nguồn chuẩn + outbox"]
    T --> B["Đọc sự kiện đã commit"]
    B --> Q["Queue / CDC"]
    Q --> R["Worker xây read model"]
    R --> C["Cache"]
    R --> I["Search index"]
    R --> D["Kho dữ liệu / dashboard"]
    C -. "có thể trễ" .-> A
```

Ví dụ giá danh mục thay đổi lúc 10:00, nhưng cache được cập nhật lúc 10:00:02. Trong hai giây đó:

- DBMS nguồn chuẩn có giá mới.
- Cache có thể vẫn trả giá cũ.
- Độ trễ hai giây là **chấp nhận được** hoặc **không chấp nhận được**, tùy yêu cầu.

Với **giá hiển thị**, một mức trễ nhỏ có thể chấp nhận nếu quy trình chốt đơn luôn xác minh giá hợp lệ theo thời điểm chấp nhận. Với **trừ tồn kho, cấp quyền, thanh toán**, việc chấp nhận quyết định chỉ dựa trên một bản sao trễ có thể tạo hậu quả nghiêm trọng.

Không nên gọi dữ liệu bất đồng bộ là “luôn nhất quán ngay lập tức”. Mục tiêu là **nhất quán cuối cùng (*eventual consistency*)** dưới những giả định về việc cập nhật được truyền đạt, xử lý và khôi phục thành công.

### 7.4. Bảng so sánh

| Tiêu chí | Tính khi đọc | Đồng bộ trong giao dịch | Đồng bộ bất đồng bộ |
| --- | --- | --- | --- |
| Có lưu bản dẫn xuất riêng? | Không bắt buộc | Có | Có |
| Nguy cơ bản dẫn xuất lỗi thời | Thấp hơn nếu đọc trực tiếp nguồn | Thấp sau commit nếu mọi writer đúng quy trình | Có cửa sổ trễ |
| Tải lên truy vấn đọc | Cao hơn khi phải tính lại | Thường thấp khi chỉ đọc tổng | Thấp ở bản phục vụ đọc |
| Tải lên ghi | Ít việc duy trì tổng | Tăng thao tác và khóa trong transaction | Ghi nguồn + phát sự kiện; worker xử lý thêm |
| Phục hồi khi bản dẫn xuất sai | Tính lại truy vấn | Đối soát và sửa/tính lại | Replay hoặc rebuild từ nguồn |
| Độ phức tạp | Thường thấp nhất | Trung bình; cần quản lý đồng thời | Cao hơn; queue, idempotency, thứ tự, giám sát |
| Phù hợp | Dữ liệu vừa và yêu cầu đúng hiện tại | Chỉ số phải khớp nguồn ngay sau commit | Tìm kiếm, analytics, cache, read model trễ cho phép |

**Chọn theo bất biến nghiệp vụ**, không chọn chỉ vì đã có Redis hoặc message broker.

## 8. Tránh lỗi “ghi kép” khi nguồn và bản sao ở hai hệ thống

### 8.1. Dual write là gì?

Giả sử API làm:

```text
1. UPDATE products trong PostgreSQL.
2. Gửi UPDATE đến search index.
3. Trả thành công cho người dùng.
```

Nếu bước 1 thành công và bước 2 thất bại, chỉ mục vẫn giữ tên sản phẩm cũ. Nếu đảo thứ tự rồi DBMS thất bại, chỉ mục có thể hiển thị một thay đổi chưa được xác nhận.

Khi hai hệ thống **không cùng tham gia một giao dịch nguyên tử**, không nên giả định hai lời gọi sẽ luôn thành công hoặc thất bại cùng nhau.

### 8.2. Transactional outbox

Một cách tiếp cận phổ biến là ghi **dữ liệu nguồn** và một **bản ghi yêu cầu phát sự kiện** vào **cùng giao dịch DBMS**.

Ví dụ bảng:

```sql
CREATE TABLE outbox_events (
    event_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type    TEXT NOT NULL,
    aggregate_id  BIGINT NOT NULL,
    payload       JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at  TIMESTAMPTZ
);
```

Minh họa cập nhật tên sản phẩm:

```sql
BEGIN;

UPDATE products
SET display_name = 'Bình giữ nhiệt cao cấp'
WHERE product_id = 10;

INSERT INTO outbox_events(event_type, aggregate_id, payload)
VALUES (
    'ProductNameChanged',
    10,
    jsonb_build_object(
        'product_id', 10,
        'display_name', 'Bình giữ nhiệt cao cấp'
    )
);

COMMIT;
```

Nếu transaction không commit, cả thay đổi sản phẩm và hàng outbox cùng bị rollback. Khi đã commit, worker có thể đọc outbox để phát sự kiện, cập nhật cache/search.

**Hạn chế quan trọng:** outbox không tự tạo ra “exactly once” end-to-end. Worker có thể phát sự kiện xong rồi lỗi trước khi đánh dấu `published_at`; khi chạy lại có thể phát **trùng**. Bên nhận phải xử lý idempotent và việc phát lại an toàn.

Một ví dụ chặt hơn có thể dùng **khóa nghiệp vụ/idempotency key**, bản ghi sự kiện chứa phiên bản, và quy trình đánh dấu đã xử lý theo từng consumer. Payload ví dụ trên chỉ để hiểu cấu trúc, chưa mô tả đầy đủ cơ chế vận hành.

### 8.3. CDC (Change Data Capture) và các sự kiện miền nghiệp vụ

**CDC** đọc những thay đổi đã commit của cơ sở dữ liệu (ví dụ từ nhật ký thay đổi phù hợp), rồi chuyển chúng đến hệ downstream.

Cần phân biệt:

- **Thay đổi kỹ thuật:** “cột `display_name` của hàng 10 đổi giá trị”.
- **Sự kiện nghiệp vụ:** “tên sản phẩm đã được duyệt và công bố”.

Không phải mọi lần thay đổi cột đều nên phát dưới dạng sự kiện nghiệp vụ. Nếu hệ thống cần đảm bảo đúng ý nghĩa nghiệp vụ, outbox/event theo quy trình chấp nhận có thể rõ ràng hơn chỉ tái phát mọi thay đổi kỹ thuật.

CDC có thể chuyển dữ liệu hiệu quả nhưng vẫn cần xử lý **độ trễ, thứ tự, thay đổi schema, xóa, replay, checkpoint và khôi phục**.

## 9. Bản sao phải chống sự kiện trùng và đảo thứ tự

### 9.1. Xử lý trùng (idempotency)

Giả sử worker nhận hai lần sự kiện:

```text
event_id = evt-900
product_id = 10
display_name = "Bình giữ nhiệt cao cấp"
```

Nếu thao tác ở bản sao là **gán tên thành giá trị mới**, việc áp dụng hai lần có thể cho cùng kết quả, nhưng các tác động khác như tăng bộ đếm hay gửi thông báo có thể bị lặp. Vì vậy cần phân biệt:

- **Idempotent update:** lặp cùng một yêu cầu không làm thay đổi kết quả đã đạt.
- **Deduplication:** ghi nhận event ID đã xử lý để không thực hiện lại tác động không an toàn.
- **Delivery semantics:** queue có thể gửi ít nhất một lần; không nên mặc định mỗi sự kiện chỉ xuất hiện đúng một lần.

Trong mô hình lưu tổng theo sự kiện, không được thực hiện `total = total + amount` vô điều kiện mỗi lần nhận cùng event; sẽ cộng trùng.

### 9.2. Sự kiện mới đến trước sự kiện cũ

Ví dụ:

```text
version 11: tên = "Bình cao cấp"
version 12: tên = "Bình giữ nhiệt cao cấp"

Worker nhận version 12 trước, rồi nhận version 11 sau.
```

Nếu bản sao luôn áp dụng “sự kiện đến sau cùng” theo thời điểm nhận, nó sẽ **quay về tên cũ**.

Một cách phòng vệ là lưu **phiên bản theo đối tượng** và chỉ áp dụng khi phiên bản mới hơn:

```sql
CREATE TABLE product_read_models (
    product_id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL,
    source_version BIGINT NOT NULL CHECK (source_version >= 0)
);
```

Ví dụ khi worker đã xác minh sự kiện `version = 12`:

```sql
INSERT INTO product_read_models(
    product_id, display_name, source_version
)
VALUES (10, 'Bình giữ nhiệt cao cấp', 12)
ON CONFLICT (product_id) DO UPDATE
SET display_name = EXCLUDED.display_name,
    source_version = EXCLUDED.source_version
WHERE product_read_models.source_version
      < EXCLUDED.source_version;
```

Khi sự kiện phiên bản 11 đến sau, điều kiện `WHERE` ngăn ghi đè phiên bản 12.

**Điều kiện:** `source_version` phải được nguồn có thẩm quyền gán **theo thứ tự có ý nghĩa cho từng sản phẩm**, và dữ liệu payload đi kèm phiên bản tương ứng. Một số ID tự sinh hoặc timestamp không đủ để chứng minh thứ tự commit/nghiệp vụ khi có đồng thời. Bản read model trên chỉ biểu diễn cơ chế “giữ phiên bản lớn nhất”; nếu cần xử lý **đủ mọi sự kiện theo thứ tự không bỏ sót**, cần kiểm tra khoảng trống phiên bản, buffering/replay hoặc một luồng đồng bộ khác.

### 9.3. Dữ liệu đến muộn và tổng hợp theo ngày

Một đơn phát sinh lúc 23:50 ngày 01/12 nhưng hệ thống phân tích chỉ nhận lúc 00:05 ngày 02/12. Báo cáo “đơn phát sinh theo ngày” nên dựa vào **thời điểm nghiệp vụ** đã được xác định, không mặc định ngày nhận.

Dữ liệu đến muộn có thể làm thay đổi số liệu của **ngày quá khứ**. Nếu dashboard chỉ tăng bộ đếm của ngày hiện tại theo thời gian nhận, số liệu lịch sử sẽ sai.

Cần quy định:

- Múi giờ kinh doanh (ví dụ `Asia/Ho_Chi_Minh`).
- Thời điểm sự kiện xảy ra và thời điểm được ghi nhận.
- Khóa chống trùng.
- Chính sách chốt báo cáo và sửa hồi tố.
- Cách rebuild khi logic phân loại thay đổi.

## 10. Cache, read replica, materialized view và kho dữ liệu không giống nhau

### 10.1. Cache ứng dụng

Một cache như Redis có thể giữ:

```text
key:   product:10
value: {display_name: "...", current_price_vnd: 130000}
TTL:   300 giây
```

Cache được làm mới khi hết hạn, khi nhận sự kiện, hoặc khi ứng dụng chủ động xóa cache sau thay đổi.

**Không nên coi TTL là bảo đảm độ mới tuyệt đối.** TTL 300 giây chỉ là một cơ chế hết hạn; trong khoảng TTL, dữ liệu có thể cũ. Nếu thao tác nghiệp vụ đòi giá được chốt đúng, phải lấy/kiểm tra dữ liệu qua quy trình có thẩm quyền, không tin một bản cache có thể lỗi thời.

### 10.2. Read replica của DBMS

Một bản sao đọc có thể giữ bản sao vật lý/logic của các bảng nghiệp vụ. Nếu replication bất đồng bộ, replica có thể **trễ so với nơi nhận ghi**.

- Ứng dụng vừa cập nhật email nhưng truy vấn replica ngay có thể nhận email cũ.
- Một lệnh đọc nhất quán sau ghi (*read-your-writes*) có thể cần đọc từ primary hoặc cơ chế bảo đảm replica đã theo kịp.
- Replica không nên tự nhận ghi làm lệch nguồn nếu thiết kế xác định primary là nơi ghi.

Replica khác cache ở chỗ nó thường sao chép **dữ liệu và hoạt động của DBMS** theo cơ chế replication, không chỉ một vài đối tượng theo khóa. Tuy nhiên, cả hai đều có thể là **bản đọc không ở thời điểm mới nhất**.

### 10.3. Materialized view

PostgreSQL hỗ trợ `MATERIALIZED VIEW`, lưu kết quả truy vấn tại lần tạo/làm mới:

```sql
CREATE MATERIALIZED VIEW daily_order_items AS
SELECT
    DATE(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS business_date,
    SUM(i.quantity * i.unit_price_vnd) AS goods_total_vnd,
    COUNT(DISTINCT o.order_id) AS order_count
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY DATE(o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh');
```

Ví dụ đếm **đơn có ít nhất một dòng hàng**, vì dùng `JOIN` với `order_items`. Nếu muốn đếm cả đơn không có dòng, cần thay truy vấn và định nghĩa chỉ số. Cũng chưa lọc trạng thái đơn bị hủy; do đó **không được gọi đây là doanh thu kế toán** khi chưa định nghĩa nghiệp vụ thanh toán/hoàn tiền.

Giá trị trong materialized view có thể lỗi thời cho đến khi làm mới:

```sql
REFRESH MATERIALIZED VIEW daily_order_items;
```

Đối với PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` có điều kiện riêng, bao gồm yêu cầu chỉ mục `UNIQUE` phù hợp và không áp dụng cho một số trường hợp; ví dụ chỉ dùng lệnh refresh thông thường để không ngầm giả định các điều kiện đã có.

**`VIEW` thường** tính từ bảng nền khi truy vấn; **`MATERIALIZED VIEW`** giữ kết quả và cần cơ chế refresh. Chúng có thể biểu diễn cùng một công thức nhưng có đặc tính độ mới khác nhau.

### 10.4. Kho dữ liệu và mô hình phân tích

Bảng `daily_sales` trong một kho phân tích có thể đã:

- Lọc đơn bị hủy.
- Trừ các khoản hoàn tiền.
- Quy đổi tiền tệ.
- Áp dụng ngày hạch toán khác ngày đặt đơn.
- Tổng hợp theo cửa hàng và vùng.

Nếu định nghĩa khác với “tổng tiền hàng” từ `order_items`, hai con số không nhất thiết phải bằng nhau. Một mô hình phân tích phải ghi rõ **metric contract**: công thức, độ hạt, múi giờ, bộ lọc và nguồn.

Điều quan trọng là có **lineage** (dòng chảy nguồn gốc): từ chỉ số trên dashboard lần ngược được tới bộ dữ liệu, phép biến đổi và hệ thống có thẩm quyền.

## 11. Phát hiện bản biểu diễn bị lệch

Một số lỗi phi chuẩn hóa có thể âm thầm kéo dài nhiều tuần nếu không đối soát.

### 11.1. Ba loại sai lệch

1. **Sai lệch giá trị:** Tổng lưu ở `orders` khác tổng dòng hàng.
2. **Sai lệch độ mới:** Search index cập nhật trễ vài giây so với danh mục, dù cuối cùng khớp.
3. **Sai lệch định nghĩa:** Một báo cáo tính “doanh thu” từ đơn đã đặt, báo cáo khác từ thanh toán đã thu. Đây là lỗi **định nghĩa chỉ số**, không thể sửa bằng sao chép một giá trị sang nơi khác.

Cần phân biệt lỗi nào là **bất thường cần sửa ngay**, lỗi nào là **cửa sổ trễ được chấp nhận**, và lỗi nào là **hai sự thật/định nghĩa khác nhau**.

### 11.2. So sánh theo cùng snapshot

Ví dụ đối soát `orders.items_total_vnd` và tổng từ `order_items` dùng một truy vấn SQL ở mục 5.4. Truy vấn nhìn thấy các bảng theo ngữ nghĩa snapshot nhất quán của câu lệnh PostgreSQL.

Nếu so sánh một kết quả tính lúc 09:00 với một bản cache lúc 09:05 nhưng dữ liệu nguồn đã thay đổi giữa hai thời điểm, việc khác nhau chưa đủ chứng minh lỗi. Cần xác định **version hoặc watermark tương ứng**.

### 11.3. Các chỉ số giám sát hữu ích

| Chỉ số | Diễn giải |
| --- | --- |
| `mismatch_count` | Số đối tượng có bản dẫn xuất lệch công thức nguồn |
| `mismatch_amount_vnd` | Tổng độ lệch tuyệt đối của các giá trị tiền được kiểm tra |
| `replication_lag_seconds` | Độ trễ giữa nguồn và bản sao (theo cơ chế đo xác định) |
| `last_applied_version` | Phiên bản đã được consumer áp dụng |
| `consumer_backlog` | Số lượng sự kiện còn chờ xử lý |
| `dead_letter_count` | Sự kiện lỗi được đưa vào hàng đợi cần xử lý riêng |
| `rebuild_duration` | Thời gian tái dựng bản dẫn xuất |
| `reconciliation_coverage` | Phần dữ liệu đã được đối soát trong kỳ |
| `source_updated_at / read_model_updated_at` | Hỗ trợ quan sát độ mới; cần hiểu nghĩa và đồng hồ của từng trường |

Không nên chỉ đo “job chạy thành công”: job có thể chạy và bỏ qua một số bản ghi, xử lý trùng hoặc dùng sai công thức.

### 11.4. Đối soát định kỳ và xử lý chênh lệch

Một quy trình có thể là:

1. Chọn phạm vi: đơn đã xác nhận trong ngày, sản phẩm cập nhật gần đây, hoặc toàn bộ theo lô.
2. Lấy dữ liệu chuẩn và bản dẫn xuất trên một mốc nhất quán hoặc version tương ứng.
3. Tính lại theo **cùng định nghĩa**.
4. Phân loại lệch: độ trễ hợp lệ, thiếu event, xử lý trùng, sai thứ tự, lỗi công thức hay dữ liệu nguồn sai.
5. Nếu nguồn chuẩn xác định và bản dẫn xuất có thể tái tạo, cập nhật/tái dựng bản dẫn xuất theo quy trình có kiểm soát.
6. Ghi nhận kết quả, số lượng sửa, thời gian xử lý và nguyên nhân gốc.

**Không tự động sửa nguồn chuẩn theo giá trị cache** chỉ vì cache đang được người dùng xem. Phải xác định nguồn có thẩm quyền và độ mới trước khi sửa.

## 12. Khi nào cần tái dựng từ đầu?

Một trong những lợi ích quan trọng nhất của việc chỉ định nguồn chuẩn là biết **bản sao nào có thể xóa và xây lại** mà không làm mất sự thật.

### 12.1. Bản dẫn xuất có thể tái dựng

Ví dụ:

- `orders.items_total_vnd` có thể tính lại từ `order_items` **nếu** chi tiết hàng vẫn đầy đủ, đúng thời điểm và không có điều chỉnh không được mô hình hóa.
- Search index có thể dựng lại từ bảng sản phẩm hiện tại và các trường đã được xác định.
- Báo cáo doanh thu ngày có thể dựng lại từ giao dịch và quy tắc tổng hợp nếu giữ đủ dữ liệu gốc, phiên bản quy tắc và lịch sử cần thiết.

Nếu bản sao chứa thông tin được thêm bằng tay mà **không có ở nguồn**, nó không còn là một bản dẫn xuất thuần túy: đã xuất hiện một nguồn chuẩn khác hoặc một sự thật chưa được quản lý.

### 12.2. Quy trình rebuild an toàn

Giả sử cần xây lại search index:

1. Xác định phiên bản schema và phép biến đổi.
2. Chọn snapshot dữ liệu nguồn tại một mốc có thể theo dõi (ví dụ vị trí log/offset hoặc version).
3. Xây chỉ mục **mới** bên cạnh chỉ mục đang phục vụ truy vấn.
4. Áp dụng các thay đổi phát sinh sau snapshot, có idempotency và thứ tự thích hợp.
5. Kiểm tra số lượng, checksum/đối soát các khóa quan trọng và kết quả truy vấn mẫu.
6. Chuyển truy vấn sang chỉ mục mới theo cơ chế an toàn.
7. Giữ khả năng rollback và dọn chỉ mục cũ sau khi xác minh.

Nếu chỉ “xóa index rồi tải lại” trong khi dữ liệu nguồn tiếp tục đổi, có thể mất một số thay đổi ở khoảng giữa. Cần cơ chế **snapshot + catch-up** hoặc thời gian khóa ghi phù hợp.

### 12.3. Khôi phục sau sự cố

Trong phương án chỉ nguồn chuẩn là dữ liệu cốt lõi, bản dẫn xuất có thể được rebuild. Nhưng khả năng rebuild phụ thuộc:

- Nguồn vẫn còn và có backup/restore hoạt động.
- Các sự kiện lịch sử cần thiết chưa bị xóa.
- Công thức và version mô hình dữ liệu vẫn tái tạo được.
- Hệ thống có đủ tài nguyên và thời gian để chạy.
- Giới hạn RPO/RTO, bảo mật và retention cho phép.

Một bản sao đọc không nên được dùng làm **backup duy nhất** cho nguồn chuẩn chỉ vì nó chứa nhiều hàng giống nguồn. Thao tác xóa nhầm hoặc lỗi đồng bộ có thể lan sang bản sao.

## 13. Nguồn chuẩn, ràng buộc toàn vẹn và truy cập đồng thời

### 13.1. PK/FK/CHECK bảo vệ điều gì?

Trong ví dụ:

- `PRIMARY KEY(order_id,line_no)` ngăn hai dòng cùng ID trong một đơn.
- FK từ `order_items` đến `orders` và `products` ngăn tham chiếu không tồn tại.
- `CHECK(quantity > 0)` và `CHECK(unit_price_vnd >= 0)` bảo vệ miền giá trị.

Các ràng buộc đó **không tự đảm bảo**:

\[
\text{orders.items\_total\_vnd}
=
\sum \text{order\_items.quantity}\times\text{unit\_price\_vnd}
\]

vì đây là quy tắc **liên hàng, liên bảng**. PostgreSQL `CHECK` được thiết kế cho điều kiện trên một hàng; không nên đặt một subquery liên bảng trong `CHECK` rồi trông chờ nó tự theo dõi mọi thay đổi.

Các cách xử lý có thể gồm:

- Không lưu tổng riêng, tính qua `VIEW`.
- Tính lại trong giao dịch của mọi đường ghi.
- Dùng trigger được thiết kế/kiểm thử kỹ.
- Dùng bản dẫn xuất bất đồng bộ với cam kết độ trễ, đối soát và rebuild.

### 13.2. Vấn đề đồng thời

Giả sử hai request cùng sửa một đơn:

- Request A tăng số lượng dòng 1.
- Request B thêm dòng 3.

Nếu cả hai tự tính tổng dựa trên ảnh chụp dữ liệu cũ, kết quả có thể **ghi đè** hoặc bỏ sót phần thay đổi của request kia, tùy thứ tự và độ cô lập.

Quy ước `SELECT ... FOR UPDATE` trên hàng `orders` **trước** khi thay đổi các dòng trong cùng một giao dịch có thể giúp tuần tự hóa các writer **nếu tất cả đều tuân thủ**. Một giải pháp khác là dùng phép cập nhật số dư nguyên tử hoặc thiết kế ràng buộc/trigger phù hợp, với việc kiểm chứng bất biến dưới các mức isolation được sử dụng.

Không nên suy luận rằng **READ COMMITTED luôn giải quyết mọi race**, hay `SERIALIZABLE` tự chọn đúng quy tắc nghiệp vụ khi dữ liệu nguồn/công thức chưa được định nghĩa.

### 13.3. Thay đổi quy tắc tính tổng

Nếu hôm nay tổng tiền hàng chỉ là số lượng × đơn giá, nhưng ngày mai có chiết khấu cho từng dòng, công thức tổng phải được định nghĩa lại:

```text
goods_total = SUM(quantity * unit_price)
discount_total = SUM(line_discount)
payable_total = goods_total - discount_total + shipping_fee + tax
```

Mỗi chỉ số cần tên rõ và nguồn chuẩn cho các thành phần. Không nên đột ngột đổi ý nghĩa cột `items_total_vnd` từ “tổng tiền hàng” thành “tổng phải trả” mà không đổi giao ước dữ liệu và quy trình migration.

Khi công thức thay đổi, các bản dẫn xuất có thể cần **backfill/recompute** theo phiên bản; những dữ liệu lịch sử phải giữ đúng quy tắc tại thời điểm hợp lệ nếu báo cáo yêu cầu như vậy.

## 14. Quyền truy cập và dữ liệu nhạy cảm khi nhân bản

Mỗi bản sao là một nơi có thể **rò rỉ, tồn tại lâu hoặc bị đọc sai quyền**. Ví dụ:

- Tên và số điện thoại khách ở CRM được đồng bộ sang cache tìm kiếm.
- Đơn hàng có địa chỉ nhận được đưa vào kho phân tích.
- Dữ liệu đã bị xóa hoặc ẩn danh ở nguồn vẫn còn trong index hoặc file export.

Khi chỉ định nguồn chuẩn, đồng thời phải quản lý **vòng đời dữ liệu trên các bản sao**:

| Chủ đề | Câu hỏi kiểm soát |
| --- | --- |
| Quyền ghi | Chỉ hệ thống nào được cập nhật dữ liệu có thẩm quyền? |
| Quyền đọc | Bản sao có cấp quyền ít nghiêm ngặt hơn nguồn không? |
| Dữ liệu cá nhân | Cache/index/analytics có thực sự cần trường này không? |
| Xóa hoặc ẩn danh | Khi nguồn thay đổi/xóa, bản sao sẽ theo kịp ra sao? |
| Bản sao lưu | Dữ liệu cũ có còn trong backup, export, snapshot theo chính sách lưu giữ không? |
| Audit | Có biết ai thay đổi nguồn, ai rebuild, ai cấp quyền không? |
| Mã hóa | Có cơ chế bảo vệ khi truyền và lưu theo nhu cầu không? |
| Retention | Có thời hạn lưu cho từng loại biểu diễn không? |

**Xóa ở nguồn không tự đồng nghĩa đã xóa ở mọi bản sao.** Sự kiện xóa có thể đến trễ hoặc bị bỏ qua; cần theo dõi việc áp dụng, đối soát và đáp ứng các yêu cầu lưu giữ/xóa dữ liệu theo chính sách áp dụng.

Một bản snapshot lịch sử được giữ vì nghĩa vụ pháp lý và một cache phục vụ truy vấn có **chính sách retention khác nhau**; không nên áp dụng một quy tắc xóa máy móc mà không xem mục đích và nghĩa vụ.

## 15. Quy trình quyết định có nên phi chuẩn hóa

Trước khi tạo trường dư thừa hoặc read model, có thể đi qua sáu bước.

### Bước 1 — Xác định nhu cầu đo được

Ví dụ “màn hình danh sách đơn cần p95 dưới 200 ms” là mục tiêu có thể kiểm chứng. “Tách bảng làm chậm nên phải phi chuẩn hóa” là giả định cần đo.

Hãy thu thập tần suất truy vấn, độ lớn bảng, độ trễ `JOIN`/`GROUP BY`, chi phí I/O và việc ghi dữ liệu có thường xuyên không.

### Bước 2 — Ghi nhận định nghĩa sự thật và nguồn chuẩn

Ví dụ:

```text
Tên chỉ số: items_total_vnd
Đơn vị: VND, số nguyên
Mức hạt: 1 đơn hàng
Công thức: SUM(quantity * unit_price_vnd)
Nguồn: các dòng order_items của đơn
Quy ước đơn không dòng: 0
Không bao gồm: thuế, phí ship, chiết khấu, hoàn tiền
```

Nếu ngay cả công thức chưa thống nhất, chưa nên sao chép chỉ số sang ba nơi.

### Bước 3 — Kiểm tra tối ưu không cần sao chép

Trước khi lưu tổng riêng, thử:

- Chỉ mục phù hợp trên khóa nối và bộ lọc.
- Giảm số cột phải đọc.
- Truy vấn tổng hợp đúng mức hạt.
- Pagination thay vì tải quá nhiều hàng.
- Cache có TTL nếu độ trễ cho phép.
- Materialized view hoặc read replica khi phù hợp.

Mục đích là giải quyết **đúng điểm nghẽn** với chi phí và độ phức tạp thấp nhất.

### Bước 4 — Chọn chính sách nhất quán

Một trường dùng để **quyết định chốt thanh toán** có thể cần kiểm tra nguồn trong giao dịch; một trường phục vụ **dashboard ngày** có thể trễ vài phút.

Quyết định cụ thể:

- Cập nhật đồng bộ hay bất đồng bộ?
- Độ trễ có thể chấp nhận?
- Có cần read-your-writes?
- Có được phép trả dữ liệu cũ khi nguồn tạm lỗi?
- Bản sao sai phải bị ẩn hay vẫn dùng kèm cảnh báo?

### Bước 5 — Thiết kế cơ chế đồng bộ và phục hồi

Ghi rõ:

- Mọi đường ghi hợp lệ phải đi qua đâu?
- Có transaction, trigger, outbox hay CDC?
- Nếu consumer nhận trùng/đảo thứ tự phải làm gì?
- Dựa vào event ID/version nào để idempotent?
- Có thể rebuild từ nguồn chuẩn và dữ liệu lịch sử không?
- Quy trình schema migration sẽ cập nhật bản dẫn xuất thế nào?

### Bước 6 — Thêm kiểm tra và vận hành

Tạo truy vấn đối soát, dashboard độ trễ, cảnh báo backlog/mismatch, bài kiểm tra concurrency và diễn tập rebuild.

**Một cột tổng tiền được lưu thêm nhưng không có quy trình đồng bộ/đối soát không phải một tối ưu hóa đã hoàn chỉnh.** Nó là một khoản nợ toàn vẹn dữ liệu chưa được quản lý.

## 16. Ví dụ mở rộng: ba màn hình nhìn cùng một đơn

Giả sử đơn 1001 được tạo với:

```text
Dòng 1: 2 × 120.000 = 240.000 VND
Dòng 2: 1 ×  45.000 =  45.000 VND
Tổng tiền hàng         = 285.000 VND
```

Sau đó khách được cho phép đổi số lượng dòng 1 thành 3, nên tổng trở thành 405.000 VND.

### 16.1. Trang chi tiết đơn

Trang chi tiết đọc `order_items` và tính tổng bằng truy vấn nguồn. Nó sẽ trả **405.000 VND** sau commit.

### 16.2. Trang danh sách đơn

Trang danh sách dùng `orders.items_total_vnd`. Nếu mọi writer tuân thủ giao dịch cập nhật tổng, trang này cũng đọc **405.000 VND** từ nguồn ghi ngay sau commit. Nhưng nếu trang đọc từ **read replica bất đồng bộ**, vẫn có thể thấy **285.000 VND** trong cửa sổ trễ.

### 16.3. Dashboard doanh số

Kho phân tích đồng bộ theo lô mỗi 5 phút, nên có thể chưa nhận thay đổi mới. Ngoài ra, nếu dashboard chỉ tính **đơn đã xác nhận**, còn đơn 1001 đang `OPEN`, dashboard có thể **không cộng** đơn này vào doanh số.

Ở đây cần phân biệt ba loại khác nhau:

1. **Cùng định nghĩa, khác độ mới:** 285.000 và 405.000 ở hai bản cùng đo tổng tiền hàng.
2. **Cùng thời điểm, khác định nghĩa:** tổng tiền hàng của đơn và doanh thu đơn đã xác nhận.
3. **Cùng sản phẩm, khác mốc sự thật:** giá hiện tại trong danh mục và giá đã bán trên đơn.

Không thể xử lý cả ba bằng một thao tác “đồng bộ cho bằng nhau”.

## 17. Những lỗi phổ biến

| Lỗi | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Coi bảng được đọc nhanh nhất là nguồn chuẩn | Cache trở thành nguồn ghi trái nghiệp vụ | Chỉ định owner và write path theo từng sự thật |
| Chọn một database “chuẩn cho tất cả” | Các nghiệp vụ có thẩm quyền khác nhau bị trộn | Xác định nguồn chuẩn theo trường/khái niệm |
| Sao chép cột mà không ghi công thức và mốc thời gian | Hai nơi hiển thị khác nhau không biết vì sao | Data contract: công thức, grain, time, unit |
| “Đồng bộ” giá đơn cũ với giá sản phẩm hiện tại | Thay đổi sự thật lịch sử | Phân biệt snapshot và giá hiện hành |
| Sửa `orders.items_total_vnd` trực tiếp không sửa chi tiết | Tổng và dòng hàng lệch | Chỉ thay nguồn chi tiết hoặc thay đổi theo giao dịch có kiểm soát |
| Tin `CHECK(total >= 0)` bảo đảm total bằng SUM | Constraint hàng không kiểm chứng liên hàng | Transaction, trigger hoặc đối soát |
| Ghi PostgreSQL rồi ghi search index không có cơ chế phục hồi | Có thể hỏng giữa hai lời gọi | Outbox/CDC, retry và rebuild |
| Mặc định queue gửi đúng một lần | Đếm/nhân đôi tác động khi retry | Idempotency và dedup theo event |
| Dùng thời gian nhận để áp dụng “last write wins” | Sự kiện cũ đến muộn ghi đè mới | Version theo đối tượng, thứ tự hợp lệ |
| Dùng `SUM` từ dữ liệu cùng kỳ nhưng khác múi giờ | Dashboard ngày không khớp | Chuẩn hóa time zone và định nghĩa thời điểm |
| Dùng tổng đơn làm “doanh thu đã thu” | Bỏ qua thanh toán/hoàn tiền/thuế | Định nghĩa metric và nguồn theo nghiệp vụ |
| Chỉ kiểm tra status job “SUCCESS” | Job có thể bỏ sót hoặc tính sai | Đối soát mức dữ liệu và giám sát lag |
| Rebuild cache/index không bắt kịp ghi đồng thời | Mất thay đổi giữa snapshot và chuyển bản mới | Snapshot + change catch-up, kiểm tra và chuyển an toàn |
| Để dữ liệu cá nhân tồn tại trong cache sau khi nguồn xóa | Rò rỉ hoặc không tuân thủ retention | Cơ chế xóa xuyên bản sao và đối soát |
| Tạo cột tổng trước khi đo `JOIN` và index | Tăng độ phức tạp không cần thiết | Đo tải trước, tối ưu truy vấn rồi mới phi chuẩn hóa |

## 18. Bài tập vận dụng

### Bài 1 — Phân biệt nguồn chuẩn và snapshot

Ngày 01/12, khách mua sản phẩm 10 với giá 120.000 VND. Ngày 05/12, giá niêm yết là 130.000 VND.

**Câu hỏi:** Hai giá có mâu thuẫn không? Trường nào nên được đọc khi in lại hóa đơn cũ?

**Gợi ý:** Không. Đó là hai sự thật ở hai thời điểm. Hóa đơn cần `order_items.unit_price_vnd` hoặc snapshot giao dịch hợp lệ, không tự thay bằng `products.current_price_vnd`.

### Bài 2 — Tìm nguồn của tổng tiền

Một đơn có hai dòng:

```text
quantity=2, unit_price=100000
quantity=1, unit_price=50000
```

`orders.items_total_vnd` ghi 200.000.

**Câu hỏi:** Tổng đúng theo định nghĩa ví dụ là bao nhiêu? Nếu các dòng đã chốt là nguồn chuẩn, nên sửa nơi nào?

**Gợi ý:** Tổng đúng là **250.000 VND**. Phải tìm nguyên nhân vì sao tổng lưu lệch; sau khi xác nhận chi tiết đúng, tính lại bản dẫn xuất `orders.items_total_vnd`. Không tự sửa dòng hàng cho khớp tổng chỉ vì cột tổng tồn tại.

### Bài 3 — Chọn chiến lược đồng bộ

Hệ thống có hai chỉ số:

1. Số lượng tồn kho khả dụng được dùng để xác nhận có thể bán.
2. Số đơn đã đặt theo giờ để hiển thị dashboard.

**Câu hỏi:** Chỉ số nào cần cơ chế kiểm soát nhất quán chặt hơn khi ra quyết định? Chỉ số nào có thể cập nhật bất đồng bộ nếu đáp ứng SLA?

**Gợi ý:** Tồn kho khả dụng ảnh hưởng trực tiếp quyết định nhận đơn và cần cơ chế giao dịch/đặt giữ thích hợp. Dashboard thường có thể trễ theo cam kết được công bố. Không vì vậy mà mặc định một cột tồn kho hay event log là nguồn chuẩn; phải xác định theo kiến trúc.

### Bài 4 — Dual write thất bại

API cập nhật tên sản phẩm trong PostgreSQL thành công nhưng gửi cập nhật đến search index thất bại.

**Câu hỏi:** Có nên trả tên từ search index như sự thật mới nhất không? Đề xuất cơ chế để tự phục hồi.

**Gợi ý:** Search index có thể đang cũ. Nguồn chuẩn vẫn là bản cập nhật đã commit. Có thể dùng transactional outbox hoặc CDC, retry có idempotency, giám sát lag và rebuild index khi cần.

### Bài 5 — Xử lý sự kiện đảo thứ tự

Read model đang có `source_version = 12`. Worker nhận sự kiện `version = 11` với tên sản phẩm cũ.

**Câu hỏi:** Có được ghi đè bản hiện tại không? Cần điều kiện gì?

**Gợi ý:** Không nên nếu version được gán theo thứ tự có thẩm quyền. Chỉ áp dụng sự kiện mới hơn, và xác định thêm cách xử lý khoảng trống version khi cần đầy đủ mọi sự kiện.

### Bài 6 — Cache có TTL

Cache danh mục TTL 300 giây. Giá trong DBMS thay đổi lúc 10:00.

**Câu hỏi:** Người dùng có thể nhìn thấy giá cũ đến thời điểm nào? Có thể dùng giá cache để xác nhận thu tiền không?

**Gợi ý:** Nếu chỉ dựa TTL và cache chưa hết hạn, giá cũ có thể còn được đọc trong một phần của khoảng TTL (tùy thời điểm cache được tạo). TTL không bảo đảm giá giao dịch hợp lệ. Quy trình chốt đơn cần xác minh/chốt giá qua nguồn và quy tắc có thẩm quyền.

### Bài 7 — Xây truy vấn đối soát

Dựa vào `orders` và `order_items` trong bài, viết SQL tìm các đơn có `items_total_vnd` khác `SUM(quantity * unit_price_vnd)`, kể cả đơn không có dòng hàng.

**Gợi ý:** Dùng `LEFT JOIN`, `GROUP BY o.order_id, o.items_total_vnd`, `COALESCE(SUM(...),0)` và `HAVING` so sánh hai tổng. Tham khảo truy vấn ở mục 5.4.

### Bài 8 — Định nghĩa chỉ số theo ngày

Hai đội cùng báo cáo “doanh thu ngày 01/12”, nhưng đội A tính đơn đặt trong ngày, đội B tính tiền thu trong ngày và trừ hoàn tiền.

**Câu hỏi:** Có nên đồng bộ cho hai số bằng nhau không? Cần làm gì trước?

**Gợi ý:** Không. Hai chỉ số có **định nghĩa khác nhau**. Phải thống nhất tên metric, thời điểm nghiệp vụ, timezone, bộ lọc trạng thái, dòng tiền, thuế/phí và nguồn chuẩn. Sau đó mới đối soát các bản cùng định nghĩa.

### Bài 9 — Chọn khả năng rebuild

Search index và bảng `daily_product_views` đều bị mất dữ liệu; nguồn sản phẩm còn, nhưng log lượt xem chỉ giữ 7 ngày.

**Câu hỏi:** Có thể khôi phục đầy đủ cả hai bản không?

**Gợi ý:** Index danh mục hiện tại có thể xây lại nếu giữ đủ trường nguồn. Bảng lượt xem toàn lịch sử **không** thể tái dựng đầy đủ chỉ từ log 7 ngày nếu không có backup hoặc nguồn lịch sử khác. Khả năng rebuild phụ thuộc retention và dữ liệu đã giữ.

### Bài 10 — Đặt quy tắc cho một cột phi chuẩn hóa mới

Ứng dụng đề xuất `customers.last_order_at` để lọc nhanh khách mua gần đây.

**Yêu cầu:** Nêu nguồn chuẩn, cách cập nhật, xử lý xóa/hủy đơn, trường hợp không có đơn, kiểm tra nhất quán và chỉ mục cần cân nhắc.

**Gợi ý:** Trước hết phải định nghĩa “đơn cuối” theo thời điểm **đặt** hay **được xác nhận**, và đơn hủy có tính không. Nguồn có thể là `orders` sau bộ lọc nghiệp vụ; cột tổng hợp là bản dẫn xuất. Dùng logic cập nhật/đối soát và cần xử lý tình huống xóa/hủy đơn cuối bằng cách tính lại, không chỉ cập nhật `GREATEST` khi có đơn mới.

## 19. Bảng tự kiểm trước khi đưa bản biểu diễn mới vào sản xuất

| Câu hỏi kiểm tra | Trạng thái cần đạt |
| --- | --- |
| Có định nghĩa **chính xác** sự thật nghiệp vụ? | Đã xác định đối tượng, mức hạt, đơn vị và thời điểm |
| Có chỉ định **owner/source of truth**? | Một luồng ghi có quyền quyết định theo quy tắc |
| Có phân biệt **snapshot** với **cache**? | Không đồng bộ đè lên sự thật lịch sử |
| Có tài liệu **công thức và phiên bản** của bản dẫn xuất? | Có thể giải thích/tính lại kết quả |
| Đã chọn nhất quán **đồng bộ hay bất đồng bộ**? | Khớp rủi ro và SLA |
| Có cơ chế **idempotency và ordering** khi xử lý event? | Retry/trễ không làm hỏng read model |
| Có quy tắc **read-your-writes** nếu cần? | Người dùng không thấy dữ liệu cũ ngoài cam kết |
| Có chỉ mục/đo tải để biện minh phi chuẩn hóa? | Có bằng chứng lợi ích đủ bù độ phức tạp |
| Có truy vấn **đối soát sai lệch**? | Phát hiện mismatch, lag và thiếu dữ liệu |
| Có quy trình **rebuild/restore**? | Biết nguồn và mốc để tái dựng |
| Có kiểm soát **xóa và phân quyền bản sao**? | Dữ liệu nhạy cảm không tồn tại vô hạn ngoài chính sách |
| Có kế hoạch **schema evolution và backfill**? | Thay công thức không làm số liệu mới/cũ lẫn lộn |

## 20. Ghi nhớ

**Phi chuẩn hóa không có nghĩa được tự do có nhiều “sự thật” về cùng một sự việc.** Khi cùng dữ liệu có nhiều bản biểu diễn, phải xác định:

1. **Sự thật nào** đang được nói đến, bao gồm mốc thời gian, đơn vị và mức hạt.
2. **Ai/nơi nào có thẩm quyền ghi** sự thật ấy.
3. **Những nơi nào chỉ là bản dẫn xuất hoặc bản sao** và phải theo quy tắc đồng bộ.
4. **Độ trễ nào được phép**, những bất biến nào phải được giữ trong giao dịch.
5. **Cách phát hiện, đối soát và tái dựng** khi các bản lệch nhau.

Dữ liệu lịch sử như đơn giá đã chốt **không nhất thiết giống dữ liệu hiện tại**; đó có thể là hai sự thật độc lập hợp lệ. Ngược lại, một cột tổng tiền lưu thêm và phép tính tổng các dòng cùng đơn **phải tuân theo cùng định nghĩa**, nếu không báo cáo sẽ mâu thuẫn.

Tư duy **nguồn dữ liệu chuẩn theo từng sự thật nghiệp vụ** giúp kết hợp lợi ích của chuẩn hóa (giảm dư thừa, ràng buộc toàn vẹn rõ ràng) với lợi ích của phi chuẩn hóa (đọc nhanh, phục vụ tìm kiếm, phân tích và mở rộng). Nó nối trực tiếp với các chủ đề **DATABASE_FUNDAMENTALS**: mô hình quan hệ và phi quan hệ, SQL, giao dịch, truy cập đồng thời, chỉ mục, sao chép dữ liệu và vận hành kho dữ liệu đáng tin cậy.
