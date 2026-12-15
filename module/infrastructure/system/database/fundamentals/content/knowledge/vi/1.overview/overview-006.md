# Từ yêu cầu nghiệp vụ đến dữ liệu được lưu và kết quả được khai thác

Một hệ thống cơ sở dữ liệu hữu ích phải trả lời được hai câu hỏi: **nghiệp vụ cần ghi nhớ điều gì?** và **sau khi ghi nhớ, hệ thống có thể đưa ra kết quả nào để vận hành hoặc ra quyết định?** Giữa hai đầu đó là một chuỗi lựa chọn về mô hình dữ liệu, ràng buộc, cách ghi, cách truy vấn và cách diễn giải kết quả.

Trong học phần **DATABASE_FUNDAMENTALS**, ta xem toàn bộ hành trình ấy từ góc độ hệ quản trị cơ sở dữ liệu (DBMS): chuyển ngôn ngữ nghiệp vụ thành thực thể, bảng, khóa và quan hệ; dùng SQL để lưu và đọc dữ liệu; duy trì tính nhất quán bằng giao dịch; sau cùng đưa dữ liệu đến ứng dụng, báo cáo hoặc kho dữ liệu phân tích. Ví dụ xuyên suốt là một hệ thống bán hàng trực tuyến đơn giản.

## 1. Từ một câu nói của nghiệp vụ đến yêu cầu có thể kiểm chứng

Giả sử cửa hàng đề nghị:

> “Khách có thể đặt nhiều sản phẩm. Hãy lưu lịch sử mua hàng và cho tôi biết mỗi ngày có bao nhiêu đơn đã thanh toán, bao nhiêu khách mua và tổng giá trị hàng hóa đã thanh toán.”

Đây là **mục tiêu**, chưa đủ để xây bảng hay viết truy vấn. Người phân tích phải biến nó thành các yêu cầu kiểm chứng được:

| Nhóm yêu cầu | Câu hỏi cần trả lời | Quyết định trong ví dụ |
| --- | --- | --- |
| Đối tượng | Cần theo dõi những gì? | Khách hàng, sản phẩm, đơn hàng, dòng hàng trong đơn. |
| Quan hệ | Các đối tượng liên kết ra sao? | Một khách có nhiều đơn; một đơn có nhiều dòng; một sản phẩm có thể xuất hiện ở nhiều đơn. |
| Quy tắc | Dữ liệu thế nào mới hợp lệ? | Số lượng lớn hơn 0; sản phẩm và khách phải tồn tại; đơn thanh toán phải có thời điểm thanh toán. |
| Diễn biến | Khi nào đơn được tính là đã thanh toán? | Khi trạng thái là `PAID` và có `paid_at`. Đơn `PENDING` hoặc `CANCELLED` không được tính. |
| Chỉ số | “Tổng giá trị” thực sự là gì? | Tổng `số lượng × đơn giá tại lúc đặt` của các đơn `PAID`, trước giảm giá, phí và hoàn tiền. |
| Thời gian | “Mỗi ngày” theo múi giờ nào? | Ngày thanh toán theo múi giờ `Asia/Ho_Chi_Minh`. |
| Phi chức năng | Ai được xem dữ liệu, tốc độ và độ tin cậy ra sao? | Bảo vệ thông tin khách, hỗ trợ ghi đơn đồng thời, có sao lưu và phục hồi. |

**Phân biệt chỉ số nghiệp vụ với khái niệm kế toán.** Chỉ số ở ví dụ này gần với *giá trị hàng hóa đã thanh toán* (một dạng GMV đơn giản), **không mặc nhiên là doanh thu thuần hay doanh thu ghi nhận kế toán**. Muốn tính doanh thu thuần phải bổ sung và thống nhất quy tắc về chiết khấu, thuế, phí, trả hàng và hoàn tiền. Định nghĩa chỉ số là một phần của yêu cầu dữ liệu, không phải chi tiết có thể tự đoán lúc làm báo cáo.

Một cách viết yêu cầu rõ ràng:

- **Kịch bản ghi:** Khi khách xác nhận đặt hàng, hệ thống lưu một đơn và ít nhất một dòng hàng; khi thanh toán thành công, hệ thống cập nhật trạng thái và thời điểm thanh toán.
- **Kịch bản đọc:** Khách xem lịch sử đơn của chính mình; nhân viên có quyền phù hợp xem chi tiết đơn.
- **Kịch bản phân tích:** Quản lý chọn khoảng ngày và xem số đơn `PAID`, số khách khác nhau đã thanh toán và tổng giá trị hàng hóa.
- **Tiêu chí chấp nhận:** Sửa giá hiện tại của một sản phẩm không làm đổi giá trị của các đơn đã lưu; một đơn hai dòng chỉ được đếm **một** lần trong số đơn; đơn hủy không làm tăng chỉ số thanh toán.

Quy trình này giúp xác định **dữ liệu tối thiểu cần lưu** và **ý nghĩa của dữ liệu** trước khi viết SQL.

## 2. Dòng chảy từ nghiệp vụ đến kết quả

```mermaid
flowchart LR
    A["Nhu cầu và quy tắc nghiệp vụ"] --> B["Thực thể, thuộc tính, quan hệ"]
    B --> C["Lược đồ bảng, khóa, ràng buộc"]
    C --> D["Ghi dữ liệu bằng giao dịch"]
    D --> E["Lưu trữ và quản lý bằng DBMS"]
    E --> F["Truy vấn và xử lý"]
    F --> G["API, màn hình, báo cáo"]
    G --> H["Vận hành và ra quyết định"]
    H -. "Yêu cầu mới / phản hồi" .-> A
```

Nhìn theo trách nhiệm:

1. **Nghiệp vụ** xác nhận khái niệm như “đơn đã thanh toán”, “khách mua”, “ngày báo cáo”.
2. **Thiết kế dữ liệu** quyết định bảng, khóa, quan hệ, kiểu dữ liệu và ràng buộc để biểu diễn khái niệm đó.
3. **Ứng dụng và DBMS** nhận thao tác, kiểm tra điều kiện, thực thi giao dịch, ghi bền vững và xử lý truy cập đồng thời.
4. **Lớp khai thác** truy vấn, kết hợp và tổng hợp dữ liệu thành kết quả dùng được; các chỉ số phải bám đúng định nghĩa từ bước 1.
5. **Vận hành** theo dõi chất lượng, hiệu năng, an toàn, sao lưu và sự thay đổi yêu cầu.

Đầu ra của mỗi bước trở thành đầu vào cho bước tiếp theo. Một báo cáo sai có thể bắt nguồn từ định nghĩa nghiệp vụ mơ hồ, từ bảng thiếu trường cần thiết, hoặc từ câu truy vấn gộp dữ liệu sai; không phải lỗi nào cũng nằm ở SQL.

## 3. Mô hình hóa: từ khái niệm đến các bảng có quan hệ

### 3.1. Nhận diện thực thể và thuộc tính

Với bài toán trên, mô hình quan hệ tối thiểu có bốn thực thể:

| Thực thể / bảng | Thuộc tính chính | Vai trò |
| --- | --- | --- |
| `customers` | `customer_id`, `full_name`, `email` | Định danh người mua. |
| `products` | `product_id`, `sku`, `product_name`, `current_price_vnd` | Danh mục sản phẩm và giá bán **hiện tại**. |
| `orders` | `order_id`, `customer_id`, `created_at`, `paid_at`, `status` | Một lần đặt hàng và trạng thái của đơn. |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price_vnd` | Từng sản phẩm trong đơn, gồm **đơn giá chốt tại thời điểm đặt**. |

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--|{ ORDER_ITEMS : "chứa (quy tắc nghiệp vụ)"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua trong"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
        text email UK
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        text product_name
        bigint current_price_vnd
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz created_at
        timestamptz paid_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
        bigint unit_price_vnd
    }
```

**Khóa chính (PK)** định danh một bản ghi. **Khóa ngoại (FK)** buộc dữ liệu liên kết đến bản ghi hợp lệ ở bảng khác. Trong mô hình đơn giản này, cặp `(order_id, product_id)` là khóa chính của `order_items`: một sản phẩm xuất hiện tối đa một dòng trong mỗi đơn; nếu nghiệp vụ cần tách cùng sản phẩm thành nhiều dòng, phải đổi cách định danh dòng hàng.

### 3.2. Vì sao không dồn mọi thứ vào một bảng?

Nếu mỗi dòng đơn lặp lại tên, email khách và tên sản phẩm, một đơn ba sản phẩm sẽ lặp nhiều giá trị. Điều này gây dư thừa và dễ dẫn đến bất nhất: cập nhật email ở một dòng nhưng quên dòng khác, xóa dòng cuối cùng làm mất thông tin khách, hoặc cần tạo đơn mới mới lưu được khách.

Tách `customers`, `products`, `orders` và `order_items` là bước cơ bản của **chuẩn hóa**: thông tin về một đối tượng được quản lý tại chỗ thích hợp, còn các bảng liên kết bằng khóa. Khi cần danh sách có tên khách và tên sản phẩm, dùng `JOIN`.

Tuy nhiên, **`unit_price_vnd` trong `order_items` phải được lưu như một sự kiện lịch sử**. Nó là đơn giá thực tế của lần mua, khác với `current_price_vnd` ở danh mục. Nếu chỉ tham chiếu giá hiện tại, thay đổi bảng giá hôm nay có thể làm sai kết quả của tháng trước. Việc lưu giá chốt không phải lặp dữ liệu tùy tiện; đây là hai sự thật nghiệp vụ khác nhau.

### 3.3. Thiết kế kiểu dữ liệu và điều kiện hợp lệ

- Số tiền VND dùng số nguyên `BIGINT`, tránh sai số do kiểu số thực; các hệ thống có phần lẻ tiền tệ có thể dùng `NUMERIC(p,s)` phù hợp.
- Thời điểm dùng `TIMESTAMPTZ` để lưu một thời điểm xác định; chuyển sang múi giờ nghiệp vụ khi hiển thị hoặc nhóm ngày.
- Trạng thái đơn có tập giá trị được phép, chẳng hạn `PENDING`, `PAID`, `CANCELLED`. Đây là mô hình minh họa; hệ thống thật có thể cần thêm trạng thái vận chuyển, trả hàng và hoàn tiền.
- Ràng buộc `NOT NULL`, `UNIQUE`, `CHECK` và `FOREIGN KEY` ngăn dữ liệu sai ở cấp DBMS, kể cả khi có nhiều đường ghi khác nhau.

**Lưu ý:** sơ đồ yêu cầu mỗi đơn có ít nhất một dòng. Chỉ dùng FK từ `order_items` sang `orders` **chưa đủ** để ngăn một đơn rỗng. Ứng dụng phải tạo đơn và dòng trong cùng giao dịch, đồng thời kiểm tra đủ điều kiện trước khi xác nhận; nếu cần bảo đảm hoàn toàn ở cơ sở dữ liệu, phải thiết kế thêm cơ chế kiểm soát phù hợp.

## 4. Hiện thực lược đồ bằng SQL

Ví dụ dưới đây dùng cú pháp **PostgreSQL**. Một DBMS khác có thể dùng cú pháp hơi khác cho cột tự sinh ID, thời gian hay ràng buộc.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    product_name      TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    paid_at     TIMESTAMPTZ,
    status      TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    CONSTRAINT paid_order_has_time
        CHECK (status <> 'PAID' OR paid_at IS NOT NULL)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Ở đây, `orders.customer_id` là quan hệ **nhiều đơn → một khách**; `order_items` lưu quan hệ **nhiều đơn ↔ nhiều sản phẩm** thông qua các dòng hàng. Với các khóa ngoại, DBMS từ chối một dòng đơn tham chiếu đến đơn hoặc sản phẩm không tồn tại. Với ràng buộc `CHECK`, số lượng âm hoặc trạng thái ngoài danh sách sẽ bị từ chối.

Các ID được DBMS cấp tự động; các ID số cụ thể trong phần dữ liệu minh họa tiếp theo chỉ là **giá trị giả định** để dễ đọc, không phải lệnh `INSERT` cần gõ theo đúng số đó.

## 5. Dữ liệu được ghi vào đâu và như thế nào?

Giả sử cửa hàng đã có hai khách và hai sản phẩm:

| ID khách | Tên |
| --- | --- |
| 101 | Lan |
| 102 | Minh |

| ID sản phẩm | Sản phẩm | Giá danh mục tại thời điểm ví dụ |
| --- | --- | ---: |
| 201 | Bình giữ nhiệt | 120.000 VND |
| 202 | Sổ tay | 45.000 VND |

Khi phát sinh đơn hàng, ứng dụng tạo một bản ghi ở `orders` và các dòng tương ứng ở `order_items`. Giả định trạng thái ghi nhận như sau:

| Đơn | Khách | Trạng thái | Thời điểm thanh toán (UTC+07) |
| --- | --- | --- | --- |
| 1001 | Lan (101) | `PAID` | 01/12/2026 09:00 |
| 1002 | Minh (102) | `PAID` | 01/12/2026 12:00 |
| 1003 | Lan (101) | `CANCELLED` | Không có |

| Đơn | Sản phẩm | Số lượng | Đơn giá chốt | Thành tiền dòng |
| --- | --- | ---: | ---: | ---: |
| 1001 | Bình giữ nhiệt (201) | 2 | 120.000 | 240.000 |
| 1001 | Sổ tay (202) | 1 | 45.000 | 45.000 |
| 1002 | Sổ tay (202) | 3 | 45.000 | 135.000 |
| 1003 | Bình giữ nhiệt (201) | 1 | 120.000 | 120.000 |

Đơn 1001 có giá trị hàng hóa 285.000 VND; đơn 1002 có giá trị 135.000 VND. Dòng của đơn 1003 vẫn có thể được giữ để phục vụ lịch sử, nhưng **không được tính** vào chỉ số của các đơn đã thanh toán.

### Ghi nhiều bảng trong một giao dịch

Thao tác tạo đơn và các dòng hàng là một **đơn vị nghiệp vụ**. Nếu ghi được đơn nhưng ghi dòng hàng thất bại, cơ sở dữ liệu sẽ chứa đơn rỗng, trái với yêu cầu. Giao dịch cho phép hệ thống hoặc ghi trọn nhóm thay đổi, hoặc hoàn tác.

```sql
BEGIN;

-- Giả sử khách 101 và sản phẩm 201 đã tồn tại.
INSERT INTO orders (customer_id, status)
VALUES (101, 'PENDING')
RETURNING order_id;

-- Giả sử lệnh trên trả về order_id = 1004.
-- Ứng dụng dùng chính ID nhận được cho lệnh tiếp theo.
INSERT INTO order_items (order_id, product_id, quantity, unit_price_vnd)
VALUES (1004, 201, 1, 120000);

COMMIT;
```

Trong ứng dụng thực tế, `order_id` phải lấy từ kết quả `RETURNING` và truyền tiếp dưới dạng tham số, không dự đoán trước là 1004. Nếu bất cứ bước nào thất bại, ứng dụng thực hiện `ROLLBACK` và xử lý lỗi; không `COMMIT` đơn chưa có dữ liệu hợp lệ.

Sau khi cổng thanh toán thông báo thanh toán thành công, ứng dụng có thể thực hiện cập nhật có điều kiện:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = NOW()
WHERE order_id = 1004
  AND status = 'PENDING'
RETURNING order_id, status, paid_at;
```

Chỉ cập nhật khi trạng thái hiện tại là `PENDING` giúp tránh một số cập nhật trùng hoặc sai thứ tự; ứng dụng vẫn cần kiểm tra số dòng trả về và xác minh sự kiện thanh toán từ nguồn đáng tin cậy. Trong hệ thống sản xuất, việc xử lý thông báo thanh toán lặp còn cần cơ chế **idempotency** (chống áp dụng sự kiện nhiều lần), nhất là nếu có tiền, tồn kho hoặc điểm thưởng.

### Vì sao giao dịch và đồng thời quan trọng?

DBMS thường đảm bảo các tính chất **ACID**:

- **Atomicity:** hoặc toàn bộ giao dịch được chấp nhận, hoặc các thay đổi của giao dịch bị hoàn tác.
- **Consistency:** giao dịch không được làm vi phạm các ràng buộc đã định nghĩa.
- **Isolation:** các giao dịch đồng thời được kiểm soát theo mức cô lập phù hợp.
- **Durability:** dữ liệu đã `COMMIT` được duy trì qua sự cố theo cam kết của hệ quản trị và cấu hình lưu trữ.

Ví dụ, nếu sau này bổ sung chức năng đặt hàng theo tồn kho, hai khách có thể đặt đồng thời một sản phẩm gần hết hàng. Cần thao tác cập nhật tồn kho có điều kiện, khóa hoặc mức cô lập thích hợp để tránh bán quá số lượng; chỉ kiểm tra tồn kho ở giao diện là không đủ. Đây là vấn đề **truy cập đồng thời**, tách biệt với việc bảng đã có khóa chính hay chưa.

## 6. Biến dữ liệu gốc thành kết quả có ý nghĩa

Bảng đơn hàng lưu *sự kiện*; báo cáo cần *chỉ số tổng hợp*. Với yêu cầu “mỗi ngày có bao nhiêu đơn đã thanh toán, bao nhiêu khách mua và tổng giá trị hàng hóa”, cần làm đúng bốn việc:

1. Lọc đơn có `status = 'PAID'` và thời điểm thanh toán hợp lệ.
2. Ghép đơn với các dòng hàng để tính giá trị từng đơn theo **giá chốt**.
3. Chuyển thời điểm thanh toán sang ngày theo múi giờ nghiệp vụ.
4. Gom theo ngày, đếm đơn, đếm khách khác nhau và cộng giá trị.

Câu truy vấn PostgreSQL:

```sql
WITH paid_order_totals AS (
    SELECT
        o.order_id,
        o.customer_id,
        DATE(o.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
            AS payment_date,
        SUM(oi.quantity * oi.unit_price_vnd) AS order_value_vnd
    FROM orders AS o
    JOIN order_items AS oi
      ON oi.order_id = o.order_id
    WHERE o.status = 'PAID'
      AND o.paid_at IS NOT NULL
    GROUP BY
        o.order_id,
        o.customer_id,
        DATE(o.paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
)
SELECT
    payment_date,
    COUNT(*) AS paid_order_count,
    COUNT(DISTINCT customer_id) AS paying_customer_count,
    SUM(order_value_vnd) AS paid_goods_value_vnd
FROM paid_order_totals
GROUP BY payment_date
ORDER BY payment_date;
```

Với bộ dữ liệu minh họa, kết quả là:

| payment_date | paid_order_count | paying_customer_count | paid_goods_value_vnd |
| --- | ---: | ---: | ---: |
| 2026-12-01 | 2 | 2 | 420000 |

**Tại sao phải có bước trung gian `paid_order_totals`?** Nếu đếm trực tiếp `COUNT(o.order_id)` sau khi `JOIN` với `order_items`, đơn 1001 sẽ xuất hiện hai dòng và có thể bị đếm thành hai đơn. Bước trung gian tạo **một dòng trên mỗi đơn** trước khi tổng hợp theo ngày. `COUNT(DISTINCT customer_id)` lại giải quyết bài toán khác: một người mua hai đơn trong cùng ngày chỉ là **một khách mua**.

Cũng cần phân biệt:

- `created_at` trả lời “khách đặt đơn khi nào?”.
- `paid_at` trả lời “đơn được thanh toán khi nào?”.
- `current_price_vnd` trả lời “giá danh mục hiện tại bao nhiêu?”.
- `unit_price_vnd` trả lời “khách đã được chốt giá bao nhiêu trên dòng đơn đó?”.

Chọn sai trường thời gian hoặc trường giá có thể tạo ra báo cáo chạy đúng SQL nhưng **sai nghiệp vụ**.

Các hệ thống lớn có thể tạo bảng tổng hợp theo ngày hoặc đưa dữ liệu sang kho dữ liệu để chạy báo cáo nhanh hơn. Khi đó vẫn phải giữ nguyên công thức, múi giờ, chính sách hoàn tiền và thời điểm cập nhật đã thống nhất.

## 7. Dữ liệu được khai thác qua những con đường nào?

Cùng một dữ liệu gốc có thể phục vụ nhiều kết quả:

| Nhu cầu | Đường khai thác | Đặc điểm |
| --- | --- | --- |
| Khách xem chi tiết đơn | Ứng dụng / API truy vấn theo `order_id` và kiểm tra quyền sở hữu | Cần kết quả gần như ngay, phạm vi hẹp. |
| Nhân viên tìm đơn theo trạng thái | Truy vấn lọc và phân trang | Thường dùng chỉ mục trên điều kiện tìm kiếm. |
| Quản lý xem báo cáo theo ngày | `JOIN`, `GROUP BY`, tổng hợp chỉ số | Đọc nhiều dòng; cần thống nhất định nghĩa chỉ số. |
| Phân tích xu hướng dài hạn | ETL/ELT đến kho dữ liệu và công cụ BI (khi cần) | Có thể chạy theo lô, có độ trễ và lịch sử biến đổi. |

Về tính chất tải:

- **OLTP (Online Transaction Processing):** ưu tiên giao dịch ngắn, ghi/đọc các bản ghi cụ thể, tính nhất quán và độ trễ thấp; ví dụ tạo đơn, xác nhận thanh toán.
- **OLAP (Online Analytical Processing):** ưu tiên phân tích, tổng hợp dữ liệu rộng, lịch sử và so sánh nhiều chiều; ví dụ xu hướng mua hàng theo tháng hoặc nhóm sản phẩm.

Không phải ứng dụng nhỏ nào cũng cần kho dữ liệu riêng. Có thể bắt đầu với truy vấn báo cáo trên cơ sở dữ liệu giao dịch, rồi tách workload khi khối lượng, độ phức tạp hoặc yêu cầu vận hành tăng. Nếu báo cáo đi qua ETL/ELT, phải cho người xem biết **dữ liệu được cập nhật đến thời điểm nào**, vì chỉ số có thể chậm hơn giao dịch mới nhất.

## 8. Những yếu tố quyết định kết quả có đáng tin không

### 8.1. Ràng buộc toàn vẹn và kiểm tra ở đúng tầng

Cần phối hợp nhiều lớp bảo vệ:

- **Giao diện/API:** kiểm tra định dạng nhập, quyền thao tác và trạng thái chuyển đổi hợp lệ.
- **Cơ sở dữ liệu:** thực thi khóa, `NOT NULL`, `UNIQUE`, `CHECK`, khóa ngoại và giao dịch; bảo vệ dữ liệu trước mọi nguồn ghi.
- **Kiểm tra nghiệp vụ:** đơn phải có dòng hàng, giá chốt phải phù hợp chính sách bán, trạng thái thanh toán phải khớp chứng từ và việc hoàn tiền phải theo quy trình đã định nghĩa.
- **Kiểm tra dữ liệu phân tích:** phát hiện bản ghi trùng, thiếu khóa tham chiếu, sự kiện thanh toán đến muộn hoặc khác công thức giữa các báo cáo.

Chẳng hạn, ràng buộc `UNIQUE(email)` trong thiết kế trên đảm bảo không có hai chuỗi email giống hệt nhau, nhưng **chưa tự xử lý** các quy tắc như chuẩn hóa chữ hoa/chữ thường hoặc việc một khách sử dụng nhiều email. Những quy tắc đó phải được nghiệp vụ xác nhận và hiện thực riêng.

### 8.2. Chỉ mục và hiệu năng

Khóa chính thường có chỉ mục để tra cứu nhanh theo ID. Các yêu cầu mới có thể cần chỉ mục bổ sung, ví dụ truy vấn nhiều đơn `PAID` theo khoảng thời gian:

```sql
CREATE INDEX idx_orders_paid_at
    ON orders (paid_at)
    WHERE status = 'PAID';
```

Đây là **chỉ mục có điều kiện** của PostgreSQL, phù hợp nếu phần lớn truy vấn cần đọc các đơn đã thanh toán theo `paid_at`. Nó không có nghĩa mọi truy vấn đều nhanh hơn: lợi ích tùy phân bố dữ liệu, điều kiện lọc và kế hoạch thực thi. Hệ thống nên dùng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường kiểm thử phù hợp để đánh giá; thêm chỉ mục còn làm tăng chi phí lưu trữ và ghi dữ liệu.

Khi lấy báo cáo một khoảng ngày, lọc bằng ranh giới thời gian cụ thể trên `paid_at` có thể tận dụng chỉ mục tốt hơn việc áp dụng hàm chuyển đổi ngày cho mọi dòng. Ranh giới phải được tính theo **múi giờ báo cáo** rồi đổi sang thời điểm tương ứng, tránh sai ngày ở gần nửa đêm.

### 8.3. Quyền, bảo vệ dữ liệu và phục hồi

Email và lịch sử giao dịch là dữ liệu cần giới hạn truy cập. Áp dụng nguyên tắc **quyền tối thiểu**, phân biệt vai trò khách, nhân viên và tiến trình báo cáo; kiểm tra quyền trước khi trả dữ liệu; dùng truy vấn tham số hóa để giảm nguy cơ SQL injection; bảo vệ kết nối và dữ liệu nhạy cảm khi lưu trữ. Không đưa thông tin khách không cần thiết vào nhật ký hoặc báo cáo tổng hợp.

Cần có sao lưu, thử khôi phục và giám sát lỗi, vì dữ liệu chỉ thực sự có giá trị khi có thể truy cập và phục hồi khi sự cố xảy ra. Sao lưu không thay thế ràng buộc toàn vẹn, và ràng buộc toàn vẹn cũng không thay thế sao lưu.

### 8.4. Nguồn gốc và định nghĩa chỉ số

Một chỉ số tốt nên có “hợp đồng” rõ ràng:

| Thành phần | Giá trị của ví dụ |
| --- | --- |
| Tên chỉ số | Giá trị hàng hóa của đơn đã thanh toán |
| Nguồn | `orders` kết hợp `order_items` |
| Điều kiện | `status = 'PAID'`, `paid_at` có giá trị |
| Đơn vị | VND |
| Công thức | `SUM(quantity × unit_price_vnd)`, tổng theo từng đơn rồi theo ngày |
| Trục thời gian | Ngày của `paid_at` tại `Asia/Ho_Chi_Minh` |
| Loại trừ | Đơn chờ, đơn hủy; chưa tính giảm giá, phí, hoàn tiền |
| Giới hạn | Chưa phù hợp để báo cáo doanh thu thuần kế toán |

Khi yêu cầu thay đổi, ví dụ phát sinh đơn hoàn tiền, cần điều chỉnh mô hình và chỉ số có chủ đích: bổ sung sự kiện hoàn tiền, trạng thái hoặc bảng thanh toán tùy nghiệp vụ; xác định hoàn tiền tác động lên **ngày mua** hay **ngày hoàn**; rồi kiểm tra lại báo cáo lịch sử. Không nên tự sửa công thức âm thầm.

## 9. Các lỗi phổ biến trong hành trình này

| Sai sót | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Xây bảng trước khi định nghĩa “đã thanh toán” | Các báo cáo dùng trạng thái hoặc thời điểm khác nhau | Chốt quy tắc và tiêu chí chấp nhận trước. |
| Lưu mọi thông tin vào một bảng rộng | Dư thừa, cập nhật lệch, khó bảo đảm toàn vẹn | Tách thực thể và liên kết bằng PK/FK. |
| Tính tiền từ giá sản phẩm hiện tại | Doanh số quá khứ thay đổi khi cập nhật giá | Lưu đơn giá giao dịch ở dòng đơn. |
| Ghi đơn và dòng hàng qua các thao tác độc lập | Có đơn rỗng hoặc dữ liệu dở dang khi lỗi | Dùng giao dịch và kiểm tra điều kiện trước khi `COMMIT`. |
| `COUNT(order_id)` sau `JOIN` nhiều dòng | Đếm trùng đơn | Tổng hợp một dòng mỗi đơn hoặc đếm phân biệt đúng mục tiêu. |
| Bỏ qua múi giờ ở báo cáo ngày | Đơn gần nửa đêm bị xếp sai ngày | Định nghĩa múi giờ, dùng thời điểm có múi giờ. |
| Trộn báo cáo phân tích nặng với giao dịch giờ cao điểm | Trễ truy vấn đặt hàng, tăng tải | Tối ưu truy vấn/chỉ mục hoặc tách tải phân tích khi cần. |
| Không theo dõi dữ liệu chậm/hoàn tiền | Người xem tưởng số là cuối cùng | Công bố độ trễ, chính sách điều chỉnh và thời điểm chốt số. |

## 10. Tự kiểm tra bằng một thay đổi nghiệp vụ

Giả sử cửa hàng bổ sung yêu cầu: “Quản lý muốn biết **doanh thu thuần sau khi hoàn tiền**, theo ngày phát sinh hoàn tiền.” Trước khi viết SQL mới, hãy tự trả lời:

1. Mô hình bốn bảng hiện tại có lưu **số tiền hoàn, thời điểm hoàn và đơn gốc** chưa?
2. Một đơn có thể được hoàn nhiều lần hay chỉ một lần? Hoàn từng phần có được phép không?
3. Doanh thu thuần của ngày có tính số tiền hoàn về **ngày hoàn** hay điều chỉnh ngược **ngày mua**?
4. Khi có hai yêu cầu báo cáo khác nhau, làm thế nào để người đọc biết đang xem công thức nào?

**Hướng giải:** mô hình hiện tại **chưa đủ** dữ liệu để tính hoàn tiền chính xác; cần làm rõ quy tắc trước, rồi cân nhắc bổ sung thực thể giao dịch thanh toán/hoàn tiền liên kết đến đơn. Sau đó mới thiết kế ràng buộc, giao dịch cập nhật và truy vấn tương ứng. Đây chính là vòng lặp từ **yêu cầu → dữ liệu → kết quả** khi hệ thống phát triển.

## 11. Ghi nhớ

**Một hệ quản trị cơ sở dữ liệu không tự hiểu ý nghĩa nghiệp vụ.** Người thiết kế phải chuyển ý nghĩa đó thành mô hình, khóa, ràng buộc, giao dịch và phép truy vấn có thể kiểm chứng. Dữ liệu được lưu đúng cấu trúc nhưng dùng sai công thức vẫn cho ra kết quả sai; ngược lại, công thức đúng cũng không thể bù cho dữ liệu nguồn thiếu hoặc không nhất quán.

Khi đi từ một yêu cầu mới đến giải pháp, hãy lần lượt xác định: **(1) ai cần kết quả gì, (2) kết quả được định nghĩa chính xác ra sao, (3) phải lưu các sự kiện và quan hệ nào, (4) dữ liệu được ghi an toàn thế nào, (5) truy vấn có tái tạo đúng kết quả không, (6) kết quả được bảo vệ, vận hành và kiểm chứng ra sao.** Chuỗi câu hỏi này là nền tảng để tiếp tục học mô hình quan hệ/phi quan hệ, chuẩn hóa, SQL, chỉ mục, giao dịch, truy cập đồng thời và kho dữ liệu.
