# CHECK và giới hạn của điều kiện kiểm tra trên dữ liệu

Một đơn hàng có tổng tiền âm, một mức giảm giá vượt 100%, hoặc một khoảng thời gian có ngày kết thúc sớm hơn ngày bắt đầu đều là những dữ liệu không hợp lệ. Nếu chỉ kiểm tra trong giao diện ứng dụng, dữ liệu sai vẫn có thể lọt vào cơ sở dữ liệu qua chương trình nhập liệu, dịch vụ khác hoặc thao tác SQL trực tiếp. **Ràng buộc `CHECK`** giúp đặt một phần quy tắc hợp lệ ngay ở nơi dữ liệu được lưu.

Tuy nhiên, `CHECK` có phạm vi rõ ràng. Nó không tự bảo đảm bản ghi có đủ giá trị bắt buộc, không thay thế khóa ngoại hay ràng buộc duy nhất, và không thể một mình kiểm tra các quy tắc phụ thuộc dữ liệu từ nhiều hàng hoặc nhiều bảng. Hiểu đúng **điều kiện nào dùng được**, **điều kiện nào chưa đủ** và **cách kiểm chứng kết quả** là mục tiêu của bài học này.

Bài thuộc chương **Ràng buộc toàn vẹn** của module **DATABASE_FUNDAMENTALS**, nối kiến thức về kiểu dữ liệu, bảng, khóa, SQL, giao dịch, truy cập đồng thời và vận hành cơ sở dữ liệu. Phần thực hành sử dụng **PostgreSQL**; các RDBMS khác có thể khác về cú pháp, giới hạn và cách quản lý ràng buộc.

## 1. CHECK là gì?

`CHECK` là một **ràng buộc toàn vẹn** khai báo rằng mỗi hàng dữ liệu phải thỏa mãn một **biểu thức điều kiện**. Hệ quản trị cơ sở dữ liệu quan hệ (RDBMS) kiểm tra điều kiện khi thao tác ghi dữ liệu tác động tới hàng liên quan.

Ví dụ:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT products_unit_price_nonnegative
        CHECK (unit_price >= 0)
);
```

Quy tắc ở đây là giá bán đơn vị phải **không âm**:

- `unit_price = 50000`: hợp lệ.
- `unit_price = 0`: hợp lệ theo quy tắc `>= 0`.
- `unit_price = -100`: không hợp lệ; RDBMS từ chối thao tác tạo ra hàng đó.
- `unit_price = NULL`: bị từ chối bởi **`NOT NULL`**, không phải bởi `CHECK`.

Điều quan trọng là `CHECK` bảo vệ **tính hợp lệ của giá trị đang lưu** theo điều kiện đã khai báo. Nó **không tự biết** rằng giá bán phải lớn hơn 0, hay 0 là hợp lệ cho một sản phẩm miễn phí: những ý nghĩa đó phải do người thiết kế xác định.

### CHECK đứng ở đâu trong nhóm ràng buộc?

| Ràng buộc | Quy tắc chính | Ví dụ |
|---|---|---|
| `NOT NULL` | Cột bắt buộc có giá trị, không được `NULL` | Mã sản phẩm không được thiếu |
| `PRIMARY KEY` | Định danh duy nhất một hàng, không `NULL` | `product_id` |
| `UNIQUE` | Không trùng một giá trị hoặc tổ hợp giá trị theo quy tắc của RDBMS | `sku` của sản phẩm |
| `FOREIGN KEY` | Bảo đảm giá trị tham chiếu hợp lệ | Đơn hàng phải trỏ tới khách hàng tồn tại |
| **`CHECK`** | Kiểm tra một điều kiện logic đối với hàng | Giá không âm, chiết khấu trong khoảng 0–100 |
| `DEFAULT` | Cung cấp giá trị mặc định khi không chỉ định | `status` mặc định `'NEW'` |

`DEFAULT` không phải cơ chế từ chối dữ liệu sai. Nó chỉ điền giá trị khi áp dụng; nếu ứng dụng cố tình gửi một giá trị không hợp lệ, **ràng buộc** như `CHECK` hoặc `NOT NULL` mới là lớp kiểm soát cần thiết.

## 2. Biểu thức CHECK được đánh giá như thế nào?

Trong SQL, các điều kiện có thể cho ba kết quả: **`TRUE`, `FALSE` và `UNKNOWN`**. Kết quả `UNKNOWN` thường phát sinh khi một biểu thức so sánh có chứa `NULL`.

**Ràng buộc `CHECK` đạt yêu cầu khi biểu thức cho kết quả `TRUE` hoặc `UNKNOWN`; nó từ chối khi biểu thức là `FALSE`.**

| Kết quả của biểu thức `CHECK` | Hàng được chấp nhận? | Ý nghĩa |
|---|---|---|
| `TRUE` | Có | Điều kiện được thỏa mãn |
| `FALSE` | **Không** | Vi phạm ràng buộc |
| `UNKNOWN` | **Có** | Điều kiện không được chứng minh là sai; thường do `NULL` |

Quy tắc này khác với `WHERE` khi truy vấn: `WHERE` chỉ giữ hàng có điều kiện là `TRUE`, còn `FALSE` và `UNKNOWN` đều bị loại khỏi kết quả.

### Vì sao CHECK không thay thế NOT NULL?

Xem bảng sau:

```sql
CREATE TABLE payments_demo (
    payment_id BIGINT PRIMARY KEY,
    amount NUMERIC(12, 2),
    CONSTRAINT payments_amount_positive CHECK (amount > 0)
);
```

Thử ba giá trị:

| `amount` | `amount > 0` | Kết quả chèn |
|---:|---|---|
| `100.00` | `TRUE` | Chấp nhận |
| `-10.00` | `FALSE` | Từ chối |
| `NULL` | `UNKNOWN` | **Chấp nhận** |

Nếu tiền thanh toán **bắt buộc phải tồn tại và lớn hơn 0**, khai báo đúng hơn là:

```sql
CREATE TABLE payments_strict (
    payment_id BIGINT PRIMARY KEY,
    amount NUMERIC(12, 2) NOT NULL,
    CONSTRAINT payments_strict_amount_positive CHECK (amount > 0)
);
```

- `NOT NULL` đảm bảo dữ liệu **có mặt**.
- `CHECK (amount > 0)` đảm bảo giá trị có mặt là **dương**.

Vẫn có thể viết `CHECK (amount IS NOT NULL AND amount > 0)` để yêu cầu cả hai, nhưng `NOT NULL` diễn đạt ý định rõ ràng hơn và thường thuận lợi hơn cho công cụ quản trị lược đồ.

### Cẩn thận với điều kiện nhiều cột có NULL

```sql
CREATE TABLE price_ranges_demo (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2),
    max_price NUMERIC(12, 2),
    CHECK (min_price <= max_price)
);
```

Hàng `(min_price = NULL, max_price = 500)` **không bị `CHECK` này từ chối**, vì `NULL <= 500` có kết quả `UNKNOWN`.

Có hai cách thiết kế hợp lý, tùy nghiệp vụ:

**Cách A: Bắt buộc cả hai giá trị.**

```sql
CREATE TABLE price_ranges_required (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2) NOT NULL,
    max_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT price_ranges_ordered CHECK (min_price <= max_price)
);
```

**Cách B: Cho phép bỏ trống đầu hoặc cuối khoảng giá.**

```sql
CREATE TABLE price_ranges_optional (
    range_id BIGINT PRIMARY KEY,
    min_price NUMERIC(12, 2),
    max_price NUMERIC(12, 2),
    CONSTRAINT price_ranges_ordered_optional
      CHECK (
          min_price IS NULL
          OR max_price IS NULL
          OR min_price <= max_price
      )
);
```

Ở cách B, `NULL` có **ý nghĩa được định nghĩa trước** là “đầu khoảng hoặc cuối khoảng chưa được xác định”. Điều kiện viết tường minh giúp người đọc hiểu chủ đích, dù phép so sánh đơn giản cũng có thể cho `UNKNOWN` và được `CHECK` chấp nhận.

**Nguyên tắc:** Trước khi viết `CHECK`, hãy xác định chính xác **cột nào bắt buộc**, **cột nào tùy chọn** và **`NULL` có ý nghĩa gì** trong nghiệp vụ.

## 3. Hai vị trí khai báo: ràng buộc cột và ràng buộc bảng

Với SQL, có thể khai báo `CHECK` tại vị trí của **cột** hoặc của **bảng**.

### Ràng buộc đặt cạnh cột

```sql
CREATE TABLE stock_items (
    item_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL
        CHECK (discount_percent BETWEEN 0 AND 100)
);
```

Cách này dễ đọc cho quy tắc của một cột. `BETWEEN 0 AND 100` bao gồm cả hai đầu mút, tương đương `>= 0 AND <= 100` đối với giá trị khác `NULL`.

### Ràng buộc đặt ở cấp bảng

```sql
CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    starts_at TIMESTAMP NOT NULL,
    ends_at TIMESTAMP NOT NULL,
    CONSTRAINT reservations_valid_interval CHECK (starts_at < ends_at)
);
```

Điều kiện `starts_at < ends_at` liên quan **hai cột trong cùng hàng**, nên dễ biểu đạt dưới dạng ràng buộc cấp bảng. Trong PostgreSQL, ràng buộc `CHECK` đặt ở vị trí cột cũng có thể tham chiếu cột khác; việc chọn vị trí thường nhằm tăng tính dễ đọc. Ở các hệ SQL khác, quy tắc cú pháp cụ thể có thể khác.

**Tên ràng buộc** như `reservations_valid_interval` giúp thông báo lỗi và các thao tác quản lý lược đồ rõ ràng hơn. Nếu không tự đặt tên, RDBMS có thể sinh tên tự động theo quy tắc riêng.

## 4. Ví dụ xuyên suốt: giới hạn dữ liệu đơn hàng

Giả sử một hệ bán hàng có các quy tắc:

1. Mã đơn không được thiếu hoặc trùng.
2. Đơn phải thuộc về một khách hàng đã tồn tại.
3. Tổng tiền không âm.
4. Mức giảm giá từ 0% đến 100%.
5. Trạng thái chỉ là `'NEW'`, `'PAID'` hoặc `'CANCELLED'`.
6. Nếu có ngày giao dự kiến, ngày đó không được trước ngày đặt hàng.

Các quy tắc trên **không nên dùng toàn bộ bằng `CHECK`**. Hãy chọn công cụ đúng cho từng loại:

| Quy tắc | Cơ chế phù hợp |
|---|---|
| Mã đơn bắt buộc | `PRIMARY KEY` (đã bao hàm không `NULL`) |
| Mã đơn không trùng | `PRIMARY KEY` |
| Khách hàng tồn tại | `FOREIGN KEY` cùng `NOT NULL` |
| Tổng tiền không âm | `CHECK` và `NOT NULL` |
| Giảm giá trong khoảng | `CHECK` và `NOT NULL` |
| Trạng thái thuộc tập giá trị | `CHECK`, hoặc bảng tra cứu + `FOREIGN KEY` nếu danh mục hay thay đổi |
| Ngày giao không trước ngày đặt | `CHECK` trên hai cột; quy định rõ `NULL` có được phép hay không |

### Bước 1: Tạo cấu trúc (PostgreSQL)

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    expected_delivery_on DATE,
    total_amount NUMERIC(12, 2) NOT NULL,
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0,
    status VARCHAR(12) NOT NULL DEFAULT 'NEW',

    CONSTRAINT orders_total_nonnegative
        CHECK (total_amount >= 0),

    CONSTRAINT orders_discount_range
        CHECK (discount_percent BETWEEN 0 AND 100),

    CONSTRAINT orders_status_allowed
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),

    CONSTRAINT orders_delivery_after_order
        CHECK (
            expected_delivery_on IS NULL
            OR expected_delivery_on >= ordered_on
        )
);
```

Định nghĩa này thể hiện các ràng buộc liên quan tới một hàng đơn hàng. Nó **chưa** thực hiện mọi quy tắc nghiệp vụ bán hàng, chẳng hạn kiểm tra kết quả thanh toán với cổng thanh toán, giữ chỗ tồn kho hay tính tổng từ dòng sản phẩm.

### Bước 2: Chèn dữ liệu hợp lệ

```sql
INSERT INTO customers (customer_id, full_name)
VALUES (101, 'An'), (102, 'Bình');

INSERT INTO orders
    (order_id, customer_id, ordered_on,
     expected_delivery_on, total_amount, discount_percent, status)
VALUES
    (1001, 101, DATE '2026-12-01',
     DATE '2026-12-03', 500000, 10, 'NEW'),
    (1002, 102, DATE '2026-12-02',
     NULL, 0, 0, 'PAID');
```

Hai hàng hợp lệ: đơn 1002 chưa có ngày giao dự kiến nên `expected_delivery_on` được phép `NULL`. `total_amount = 0` cũng hợp lệ vì điều kiện là **không âm**, chứ không phải **phải dương**.

### Bước 3: Chủ động thử các trường hợp sai

Các câu lệnh dưới đây **minh họa lỗi**, hãy chạy **riêng từng lệnh** với chế độ tự chốt mỗi câu lệnh; đừng chạy tất cả trong cùng một giao dịch rồi mong các lệnh sau tiếp tục bình thường. Trong PostgreSQL, khi một câu lệnh lỗi bên trong giao dịch tường minh, giao dịch chuyển sang trạng thái lỗi và thường phải `ROLLBACK` trước khi tiếp tục.

```sql
-- Vi phạm CHECK orders_total_nonnegative.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1003, 101, DATE '2026-12-04', -500);

-- Vi phạm CHECK orders_discount_range.
INSERT INTO orders
    (order_id, customer_id, ordered_on, total_amount, discount_percent)
VALUES (1004, 101, DATE '2026-12-04', 100000, 120);

-- Vi phạm CHECK orders_status_allowed.
INSERT INTO orders
    (order_id, customer_id, ordered_on, total_amount, status)
VALUES (1005, 101, DATE '2026-12-04', 100000, 'UNKNOWN');

-- Vi phạm CHECK orders_delivery_after_order.
INSERT INTO orders
    (order_id, customer_id, ordered_on, expected_delivery_on, total_amount)
VALUES (1006, 101, DATE '2026-12-04', DATE '2026-12-03', 100000);
```

Phân biệt với hai lỗi dưới đây:

```sql
-- Bị từ chối bởi NOT NULL, không phải CHECK.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1007, 101, DATE '2026-12-04', NULL);

-- Bị từ chối bởi FOREIGN KEY, không phải CHECK.
INSERT INTO orders (order_id, customer_id, ordered_on, total_amount)
VALUES (1008, 999999, DATE '2026-12-04', 100000);
```

### Bước 4: CHECK được kiểm tra cả khi cập nhật

```sql
-- Hợp lệ: trạng thái là một giá trị được cho phép.
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001;

-- Không hợp lệ: sẽ bị từ chối vì tổng tiền âm.
UPDATE orders
SET total_amount = -1
WHERE order_id = 1001;
```

Ràng buộc bảo vệ trạng thái dữ liệu được ghi trong bảng, không chỉ dữ liệu tại lúc `INSERT`. Sau câu `UPDATE` thất bại trong môi trường thực hành với autocommit, giá trị `total_amount` của đơn 1001 vẫn là giá trị trước đó.

## 5. Giới hạn thứ nhất: CHECK chủ yếu kiểm tra dữ liệu của một hàng

Ràng buộc `CHECK` phù hợp với điều kiện có thể quyết định từ **các cột trong hàng đang được ghi** và các phép toán ổn định. Nó **không phải công cụ tổng quát để hỏi các hàng khác hoặc bảng khác**.

Các yêu cầu sau **không thể giải quyết đáng tin cậy chỉ bằng CHECK thông thường**:

| Quy tắc | Vì sao CHECK không đủ? | Cách thiết kế phù hợp hơn |
|---|---|---|
| `sku` không trùng giữa hai sản phẩm | Cần so sánh giữa nhiều hàng | `UNIQUE` hoặc `PRIMARY KEY` |
| Khách hàng của đơn phải tồn tại | Cần tra bảng khác | `FOREIGN KEY` |
| Một tài khoản không được có quá 5 phiên hoạt động | Cần đếm nhiều hàng | Giao dịch có khóa/phối hợp đồng thời, bộ đếm được bảo vệ, hoặc thiết kế khác |
| Hai lượt đặt cùng phòng không được chồng thời gian | Cần so các khoảng thời gian giữa nhiều hàng | Ràng buộc loại trừ (*exclusion constraint*) ở PostgreSQL khi phù hợp, hoặc giao dịch/khóa |
| Tổng tiền đơn phải bằng tổng tiền các dòng hàng | Cần tổng hợp bảng con | Logic giao dịch, trigger phù hợp, hoặc mô hình dữ liệu được kiểm soát |
| Số lượng giao dịch mỗi ngày không vượt một ngưỡng | Cần tổng hợp theo nhiều bản ghi | Bộ đếm/kiểm soát có tính nguyên tử, quy trình giao dịch phù hợp |

### Ví dụ sai: kiểm tra tổng qua bảng khác bằng CHECK

Ý tưởng “tổng tiền đơn phải bằng tổng các dòng hàng” dẫn tới một biểu thức tưởng như hợp lý:

```sql
-- KHÔNG PHẢI cách viết CHECK hợp lệ trong PostgreSQL.
-- Chỉ để minh họa ý tưởng sai, không chạy.
CHECK (
    total_amount = (
        SELECT SUM(quantity * unit_price)
        FROM order_items
        WHERE order_items.order_id = orders.order_id
    )
)
```

PostgreSQL **không cho dùng truy vấn con như vậy trong `CHECK`**. Quan trọng hơn, nếu một điều kiện phụ thuộc hàng khác hoặc bảng khác, dữ liệu có thể thay đổi ở những nơi đó mà **không cập nhật hàng chứa CHECK**, khiến điều kiện không được đánh giá lại đúng thời điểm.

Giải pháp có thể là tính và cập nhật tổng tiền trong **cùng giao dịch** với các dòng đơn hàng; dùng trigger được thiết kế cẩn thận; hoặc tránh lưu giá trị dẫn xuất nếu có thể tính khi đọc. Trong mọi trường hợp, cần xử lý **ghi đồng thời** và điều kiện lỗi, không chỉ viết một phép tính.

### CHECK và khóa ngoại cũng không thay thế nhau

Không nên viết `CHECK (customer_id > 0)` rồi kết luận khách hàng tồn tại. Điều kiện đó chỉ cho biết mã dương, không cho biết hàng có mã tương ứng nằm trong bảng `customers` hay không. `FOREIGN KEY` mới biểu đạt **toàn vẹn tham chiếu**.

## 6. Giới hạn thứ hai: CHECK không tự bảo vệ quy tắc có yếu tố thời gian

Một quy tắc như “phiếu khuyến mãi chỉ hợp lệ cho đến hết hạn” **thay đổi ý nghĩa khi thời gian trôi qua** ngay cả khi bản ghi không được cập nhật.

Ví dụ không nên dùng:

```sql
-- Ý TƯỞNG KHÔNG NÊN DÙNG làm CHECK duy trì hiệu lực mãi mãi.
-- Không chạy ví dụ này.
CHECK (expires_at >= CURRENT_TIMESTAMP)
```

Giả sử khi thêm bản ghi, `expires_at` là ngày mai. Ngày mai qua đi, biểu thức trở thành sai, nhưng bản ghi **không hề được cập nhật**, nên một `CHECK` kiểm tra lúc ghi không tự động “báo lỗi” hay thay trạng thái dữ liệu theo đồng hồ.

Trong PostgreSQL, các biểu thức `CHECK` còn được giả định có kết quả ổn định đối với cùng dữ liệu hàng. Dùng hàm có kết quả thay đổi theo thời gian, ngẫu nhiên, trạng thái bên ngoài hoặc bảng khác có thể gây hành vi không đáng tin cậy và vấn đề khi sao lưu/phục hồi.

**Cách làm phù hợp hơn:** dùng truy vấn xác định hiệu lực tại thời điểm sử dụng, ví dụ:

```sql
-- Giả định đã có bảng coupons(code, expires_at, is_active).
SELECT code
FROM coupons
WHERE code = 'SAVE10'
  AND is_active = TRUE
  AND expires_at > CURRENT_TIMESTAMP;
```

Đây là **truy vấn đọc điều kiện hiệu lực hiện tại**, không phải ràng buộc bảo đảm phiếu luôn còn hạn. Nếu cần đổi trạng thái chủ động, có thể dùng quy trình nghiệp vụ hoặc tác vụ định kỳ. Thao tác sử dụng phiếu còn phải được bảo vệ đồng thời nếu có giới hạn lượt sử dụng.

## 7. Giới hạn thứ ba: CHECK không giải quyết cạnh tranh giao dịch

Giả sử bảng hàng tồn kho có ràng buộc:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    CONSTRAINT inventory_quantity_nonnegative
        CHECK (quantity >= 0)
);
```

`CHECK (quantity >= 0)` giúp **ngăn lưu số âm**. Tuy nhiên, nghiệp vụ bán hàng còn cần bảo đảm một yêu cầu khác: **hai người không được cùng nhận xác nhận mua một đơn vị hàng cuối cùng**.

Nếu ứng dụng làm theo trình tự “đọc số lượng → quyết định bán → ghi giá trị mới” mà thiếu điều khiển đồng thời, hai giao dịch có thể đọc cùng trạng thái cũ và đưa ra hai quyết định bán. Tùy cách ghi, dữ liệu cuối cùng có thể vẫn không âm nhưng nghiệp vụ đã xác nhận nhiều đơn hơn số hàng thật.

Một cách cập nhật trực tiếp, có điều kiện, trong RDBMS hỗ trợ giao dịch là:

```sql
-- Ví dụ: trừ đúng 1 đơn vị nếu còn tồn.
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1;
```

Ứng dụng cần kiểm tra **số hàng thực sự được cập nhật**: 1 hàng nghĩa là thao tác giữ hàng thành công theo điều kiện; 0 hàng nghĩa là không đủ tồn hoặc không tìm thấy sản phẩm. Trong quy trình đặt hàng đầy đủ, cập nhật kho và ghi đơn phải được điều phối trong cùng giao dịch thích hợp; cân nhắc cả retry, lỗi kết nối và mức cô lập.

Điểm cốt lõi: **CHECK bảo vệ giá trị hợp lệ trong hàng, còn tính đúng đắn của quy trình cạnh tranh đòi hỏi giao dịch và thao tác nguyên tử phù hợp**.

### CHECK không thể diễn đạt mọi bất biến nhiều hàng

Một ví dụ khác là “mỗi tài khoản có tối đa ba thiết bị đang đăng nhập”. Điều kiện này đòi hỏi **đếm hàng** trong bảng phiên; hai giao dịch cùng thêm phiên có thể xung đột. Cần cơ chế quản lý giới hạn phiên an toàn trước ghi đồng thời; `CHECK (device_count <= 3)` trên một hàng đếm phụ chỉ hữu ích nếu cách **duy trì `device_count`** cũng đúng.

## 8. Giới hạn thứ tư: độ ổn định của hàm và phụ thuộc dữ liệu ngoài

Trong PostgreSQL, `CHECK` cho phép nhiều biểu thức SQL hợp lệ, nhưng giả định rằng kết quả của biểu thức **không đổi khi cùng một hàng có cùng giá trị**. Ràng buộc không được thiết kế để tự chạy lại bất cứ khi nào nội dung của một hàm do người dùng tự định nghĩa bị sửa.

Ví dụ ý tưởng rủi ro:

```sql
-- Giả định có hàm do ứng dụng quản lý.
-- KHÔNG khuyến nghị đặt quy tắc có thể thay đổi như sau:
CHECK (is_valid_business_code(code))
```

Nếu hàm `is_valid_business_code` đọc cấu hình ngoài bảng, phụ thuộc thời gian, hoặc được thay đổi logic qua triển khai mới, các hàng cũ có thể trở nên “sai” theo quy tắc mới mà không có thao tác cập nhật để RDBMS kiểm tra lại. Thay đổi định nghĩa hàm còn có thể làm các thao tác khôi phục dữ liệu gặp vấn đề.

Nên ưu tiên điều kiện **rõ ràng, phụ thuộc vào cột cùng hàng và có ý nghĩa ổn định**. Với tập giá trị nghiệp vụ thay đổi thường xuyên, cân nhắc **bảng danh mục và khóa ngoại**. Khi cần thay đổi quy tắc, quản lý bằng migration có kiểm tra dữ liệu hiện tại.

### Chú ý với hàm định dạng chuỗi và số

Ví dụ `CHECK (char_length(trim(title)) > 0)` hợp lý để cấm chuỗi chỉ chứa khoảng trắng thông thường, nhưng chưa chắc xử lý được mọi ký tự khoảng trắng Unicode hoặc quy tắc chuẩn hóa tên. Tương tự, ràng buộc khoảng số như `CHECK (price > 0)` không thay thế lựa chọn **kiểu dữ liệu phù hợp**; cho tiền tệ cần giá trị thập phân chính xác, `NUMERIC` thường thích hợp hơn kiểu số thực dấu phẩy động trong các trường hợp đơn giản.

**Quy tắc càng quan trọng, càng cần định nghĩa được chính xác giá trị nào là hợp lệ và thử với dữ liệu biên.**

## 9. CHECK không đồng nghĩa mọi quy tắc nhập liệu ở ứng dụng

RDBMS chịu trách nhiệm bảo vệ các **bất biến dữ liệu cốt lõi**, nhưng logic trải nghiệm và quy trình nghiệp vụ vẫn cần nằm ở các tầng thích hợp.

| Trách nhiệm | Nơi thường thực hiện | Ví dụ |
|---|---|---|
| Phản hồi ngay khi người dùng nhập | Giao diện/ứng dụng | Báo “Giảm giá phải từ 0 đến 100” trước khi gửi |
| Bất biến giá trị một hàng | `CHECK`, `NOT NULL` và kiểu dữ liệu | Không lưu số tiền âm, không lưu trạng thái lạ |
| Định danh và tham chiếu | `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` | Không trùng mã đơn, không tham chiếu khách hàng mất tích |
| Quy tắc nhiều bước/nhiều hàng | Giao dịch, thao tác điều kiện, trigger khi phù hợp | Trừ tồn kho và tạo đơn đồng bộ |
| Quy tắc thay đổi theo thời gian hoặc bên ngoài | Quy trình nghiệp vụ, truy vấn thời điểm sử dụng, tác vụ kiểm tra | Phiếu hết hạn, kiểm tra trạng thái thanh toán ngoài hệ |
| Bảo mật và quyền truy cập | Phân quyền, xác thực, giới hạn quyền, kiểm soát truy cập | Nhân viên chỉ được sửa đơn thuộc phạm vi cho phép |

Ví dụ, thông báo người dùng rằng mã giảm giá không hợp lệ nên được hiển thị dễ hiểu ở ứng dụng. Nhưng hệ quản trị vẫn cần lớp ràng buộc thích hợp để ngăn dữ liệu sai khi có đường ghi dữ liệu khác. Nếu hai tầng kiểm tra cùng một quy tắc, quy tắc ở ứng dụng phải đồng bộ về ý nghĩa với quy tắc được cưỡng chế trong cơ sở dữ liệu.

## 10. Thêm hoặc thay đổi CHECK trên bảng đã có dữ liệu

Đưa ràng buộc mới vào bảng đang vận hành khó hơn tạo bảng trống, vì có thể đã tồn tại dữ liệu không phù hợp.

### Bước 1: Kiểm tra dữ liệu trước khi thêm

Giả sử bảng `orders` trước đây cho phép `total_amount` âm. Để tìm hàng vi phạm điều kiện không âm:

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount < 0;
```

Nếu cột cho phép `NULL` và nghiệp vụ yêu cầu không thiếu, cần kiểm tra riêng:

```sql
SELECT order_id, total_amount
FROM orders
WHERE total_amount IS NULL;
```

Hoặc với biểu thức phức tạp, trong PostgreSQL có thể tìm chính xác những hàng sẽ bị `CHECK` từ chối bằng `IS FALSE`:

```sql
SELECT order_id, total_amount
FROM orders
WHERE (total_amount >= 0) IS FALSE;
```

Ở biểu thức trên, `NULL` tạo `UNKNOWN` nên **không xuất hiện trong tập vi phạm CHECK**; nó chỉ vi phạm nếu có thêm `NOT NULL` hoặc ràng buộc khác yêu cầu không thiếu.

### Bước 2: Thêm CHECK bằng ALTER TABLE

Ví dụ bổ sung giới hạn số tiền tối đa vào bảng `orders` đã tạo ở phần 4:

```sql
ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 1000000000);
```

Trong PostgreSQL, việc thêm ràng buộc theo cách thông thường sẽ kiểm tra dữ liệu đang có; nếu một hàng vi phạm, thao tác thêm ràng buộc sẽ thất bại. Với bảng lớn, việc kiểm tra có thể tốn thời gian và cần cân nhắc tác động khóa trong quá trình migration.

### Bước 3: Khi cần triển khai theo giai đoạn ở PostgreSQL

PostgreSQL có cơ chế `NOT VALID` cho `CHECK` để thêm một ràng buộc mà **chưa quét xác thực tất cả hàng hiện có tại thời điểm thêm**:

```sql
-- Chỉ chạy cách này nếu chưa thêm cùng tên constraint ở Bước 2.
ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 1000000000) NOT VALID;
```

Trong trạng thái này, các hàng mới và hàng được cập nhật vẫn phải thỏa mãn ràng buộc, còn hàng cũ có thể chưa được kiểm tra. Sau khi xử lý dữ liệu cũ, chạy:

```sql
ALTER TABLE orders
VALIDATE CONSTRAINT orders_total_reasonable;
```

Nếu vẫn còn hàng vi phạm, bước xác thực thất bại và phải xử lý trước khi thử lại. **`NOT VALID` không có nghĩa là tắt ràng buộc cho toàn bộ ghi mới.**

Hai lựa chọn ở bước 2 và bước 3 là **hai phương án thay thế nhau**. Không chạy cả hai nguyên trạng với cùng tên ràng buộc trên một bảng.

### Khi cần thay đổi một CHECK hiện có

Không nên âm thầm thay đổi quy tắc nghiệp vụ mà bỏ qua dữ liệu cũ. Trong PostgreSQL, thường có thể **xóa rồi tạo lại** ràng buộc bằng migration có kế hoạch:

```sql
-- Ví dụ cách thay đổi ngưỡng, chỉ khi đã được phê duyệt quy tắc mới.
ALTER TABLE orders
DROP CONSTRAINT orders_total_reasonable;

ALTER TABLE orders
ADD CONSTRAINT orders_total_reasonable
CHECK (total_amount <= 2000000000);
```

Hai lệnh chỉ là minh họa cú pháp. Trước khi triển khai thật, cần cân nhắc giao dịch DDL, khóa bảng, dữ liệu hiện có, ứng dụng phụ thuộc và phương án quay lui. Không tự ý nới lỏng quy tắc chỉ để ghi dữ liệu đang bị từ chối.

## 11. Khác biệt giữa các RDBMS và giới hạn vận hành

SQL có chuẩn chung, nhưng khả năng triển khai `CHECK` có thể khác nhau giữa hệ quản trị và phiên bản:

- **PostgreSQL:** hỗ trợ `CHECK`, đặt tên ràng buộc, `ALTER TABLE ... ADD CONSTRAINT` và `NOT VALID`/`VALIDATE CONSTRAINT`; không cho dùng truy vấn con trong `CHECK` và giả định biểu thức có kết quả ổn định.
- **MySQL:** hành vi thực thi `CHECK` phụ thuộc phiên bản; cần xác minh hệ đang dùng thực sự **cưỡng chế** ràng buộc thay vì chỉ chấp nhận cú pháp.
- **SQLite:** hỗ trợ `CHECK` nhưng khả năng thay đổi cấu trúc để bổ sung ràng buộc vào bảng đã tồn tại có giới hạn riêng.
- **SQL Server, Oracle và các hệ khác:** có cách định nghĩa, bật/tắt, xác thực dữ liệu cũ và thông báo lỗi khác nhau; cần xem tài liệu của hệ cụ thể.

Do đó, với một cơ sở dữ liệu thực tế, đừng chỉ kiểm tra rằng câu lệnh `CREATE TABLE` chạy được. Hãy thử **chèn một hàng cố ý vi phạm**, **cập nhật một hàng thành dữ liệu sai** và kiểm tra phản hồi. Nếu xây dựng chương trình di trú giữa các hệ, cần kiểm tra lại toàn bộ ràng buộc và hành vi `NULL`.

### Tên và thông báo lỗi có ích ra sao?

Một thông báo PostgreSQL đại diện khi vi phạm `CHECK` có thể chứa tên ràng buộc, chẳng hạn:

```text
ERROR: new row for relation "orders" violates check constraint "orders_discount_range"
```

Tên rõ ràng giúp xác định vấn đề, ghi log và ánh xạ lỗi kỹ thuật sang thông báo dễ hiểu cho người dùng. Không nên hiển thị trực tiếp toàn bộ chi tiết nội bộ của lỗi cơ sở dữ liệu cho người dùng cuối; lớp ứng dụng cần chuyển thành thông báo thích hợp mà vẫn giữ log phục vụ vận hành.

## 12. Các lỗi thiết kế CHECK thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| `CHECK (price > 0)` nhưng không có `NOT NULL` | `NULL` vẫn được chấp nhận | Thêm `NOT NULL` nếu giá bắt buộc |
| `CHECK (a <= b)` với `a`, `b` nullable mà không xét ý nghĩa | Hàng thiếu một đầu khoảng có thể lọt qua | Xác định ý nghĩa `NULL` và ghi rõ điều kiện |
| Chỉ dùng `CHECK (customer_id > 0)` | Không chứng minh khách hàng tồn tại | Dùng `FOREIGN KEY` |
| Dùng `CHECK` cho mã duy nhất | Không kiểm soát trùng giữa nhiều hàng | Dùng `UNIQUE` hoặc `PRIMARY KEY` |
| Cố viết truy vấn con vào `CHECK` | Không phù hợp cú pháp hoặc tính chất kiểm tra của RDBMS | Đổi thiết kế, giao dịch, trigger, ràng buộc phù hợp |
| Dùng `CURRENT_TIMESTAMP` cho quy tắc “luôn chưa hết hạn” | Hàng không tự được đánh giá lại khi thời gian trôi | Kiểm tra tại thời điểm sử dụng |
| Dùng hàm đọc dữ liệu ngoài hoặc thay đổi theo thời gian | Giá trị hàng cũ có thể không còn hợp lệ nhưng không bị kiểm tra lại | Giữ biểu thức ổn định; quản lý thay đổi qua migration |
| Giả định `CHECK (quantity >= 0)` đã giải quyết bán quá tồn | Có thể có quyết định nghiệp vụ sai khi giao dịch cạnh tranh | Cập nhật có điều kiện và phối hợp giao dịch |
| Thêm ràng buộc lên bảng lớn mà không kiểm tra dữ liệu | Migration có thể thất bại hoặc gây ảnh hưởng vận hành | Kiểm tra trước, triển khai từng giai đoạn khi cần |
| Không thử dữ liệu biên | Không phát hiện sai khác ở 0, 100, `NULL`, ngày bằng nhau | Thử giá trị ranh giới và thao tác cập nhật |

## 13. Bài tập vận dụng

### Bài 1. Kết quả của CHECK với NULL

Cho định nghĩa:

```sql
CREATE TABLE scores (
    student_id BIGINT PRIMARY KEY,
    score NUMERIC(4, 2),
    CHECK (score BETWEEN 0 AND 10)
);
```

Dự đoán kết quả của ba thao tác riêng biệt:

```sql
INSERT INTO scores VALUES (1, 8.5);
INSERT INTO scores VALUES (2, 15);
INSERT INTO scores VALUES (3, NULL);
```

**Đáp án:** Điểm 8.5 được chấp nhận; 15 bị từ chối; `NULL` được chấp nhận vì biểu thức là `UNKNOWN`. Nếu mọi sinh viên trong bảng phải có điểm, thêm `NOT NULL`. Nếu “chưa được chấm” là trạng thái hợp lệ, có thể giữ cột nullable.

### Bài 2. Điều kiện kiểm tra khoảng ngày

Bảng `events` có `starts_at` bắt buộc và `ends_at` tùy chọn. Quy tắc: sự kiện chưa kết thúc được phép không có ngày kết thúc; nếu có, thời điểm kết thúc phải **sau** thời điểm bắt đầu.

Viết ràng buộc `CHECK`.

**Gợi ý đáp án:**

```sql
CONSTRAINT events_valid_interval
CHECK (ends_at IS NULL OR ends_at > starts_at)
```

Cùng với `starts_at TIMESTAMP NOT NULL`. Nếu có thêm yêu cầu lưu thời điểm theo múi giờ, cân nhắc kiểu `TIMESTAMP WITH TIME ZONE` ở PostgreSQL và quy ước múi giờ của ứng dụng.

### Bài 3. Chọn ràng buộc phù hợp

Xác định dùng `CHECK`, `NOT NULL`, `UNIQUE`, `FOREIGN KEY` hay quy trình giao dịch:

1. Email của người dùng không được trùng trong cùng một tổ chức.
2. Điểm số phải nằm từ 0 đến 100.
3. Mỗi hóa đơn phải thuộc về một khách hàng đã tồn tại.
4. Tổng số lượt sử dụng một voucher không vượt 100 khi nhiều người mua cùng lúc.
5. Mã đơn hàng là bắt buộc.

**Gợi ý đáp án:** (1) `UNIQUE (organization_id, email)` với các cột bắt buộc `NOT NULL` nếu nghiệp vụ yêu cầu; (2) `CHECK` kết hợp `NOT NULL` nếu điểm bắt buộc; (3) `FOREIGN KEY` cùng `NOT NULL`; (4) cơ chế ghi nguyên tử/giao dịch với giới hạn sử dụng, không đủ chỉ bằng `CHECK` trên từng lượt; (5) `PRIMARY KEY` hoặc `NOT NULL` kết hợp ràng buộc duy nhất theo thiết kế.

### Bài 4. Nhận diện lỗi trong migration

Lược đồ có:

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    total_amount NUMERIC(12, 2)
);
```

Bảng đã chứa ba giá trị `100`, `-50` và `NULL`. Nhóm phát triển muốn thêm `CHECK (total_amount >= 0)`.

**Hỏi:** (a) Bản ghi nào cản trở việc xác thực CHECK? (b) Làm cách nào đồng thời bảo đảm `total_amount` không được thiếu?

**Gợi ý đáp án:** (a) `-50`, vì biểu thức là `FALSE`. `NULL` cho `UNKNOWN` nên không tự vi phạm `CHECK`. (b) Bổ sung `NOT NULL` sau khi xử lý các bản ghi thiếu giá trị và rà soát nghiệp vụ; chỉ bổ sung `CHECK` chưa đủ.

### Bài 5. Trắc nghiệm nhận thức

Phát biểu nào đúng?

A. `CHECK` luôn từ chối mọi giá trị `NULL`.

B. `CHECK` thay thế được `UNIQUE` nếu biểu thức đủ dài.

C. Trong SQL, `CHECK` thường từ chối hàng khi biểu thức cho kết quả `FALSE`; `UNKNOWN` được chấp nhận.

D. `CHECK (expires_at > CURRENT_TIMESTAMP)` bảo đảm mọi hàng đang lưu luôn còn hạn qua thời gian.

**Đáp án:** **C**. Ba phát biểu còn lại sai vì không đúng với logic ba giá trị, phạm vi kiểm tra hoặc đặc tính kiểm tra khi ghi của `CHECK`.

## 14. Ghi nhớ

`CHECK` phù hợp để **cưỡng chế điều kiện hợp lệ trên các cột của một hàng**, như số không âm, tỷ lệ phần trăm trong khoảng hoặc thứ tự thời gian giữa hai cột. Nó giúp duy trì một phần tính toàn vẹn dữ liệu dù thao tác ghi đến từ nhiều chương trình khác nhau.

Khi thiết kế `CHECK`, cần ghi nhớ bốn giới hạn chính:

1. **`NULL`:** biểu thức `UNKNOWN` vẫn được chấp nhận; dùng `NOT NULL` nếu giá trị bắt buộc.
2. **Phạm vi hàng:** các quy tắc liên quan trùng lặp, tham chiếu, tổng hợp hoặc chồng lấn giữa nhiều hàng cần ràng buộc/cơ chế khác.
3. **Thời gian và phụ thuộc ngoài:** `CHECK` không tự đánh giá lại khi đồng hồ chạy hoặc dữ liệu nằm ngoài hàng thay đổi.
4. **Cạnh tranh và giao dịch:** `CHECK` không thay thế thao tác nguyên tử, kiểm soát đồng thời và quy tắc nghiệp vụ.

Hiểu đúng vai trò `CHECK` là nền tảng để phối hợp **kiểu dữ liệu, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, giao dịch và logic ứng dụng** thành một thiết kế cơ sở dữ liệu đáng tin cậy.

