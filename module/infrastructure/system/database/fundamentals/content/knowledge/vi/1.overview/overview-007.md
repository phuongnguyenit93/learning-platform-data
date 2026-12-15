# Phạm vi kiến thức nền và thứ tự học từ mô hình đến vận hành

Một hệ thống phần mềm thường cần lưu dữ liệu lâu dài, truy vấn được, bảo vệ tính đúng đắn khi nhiều người cùng thao tác và phục hồi khi có sự cố. Để làm được điều đó, biết viết vài câu `SELECT` là chưa đủ: người phát triển cần hiểu **dữ liệu được mô hình hóa ra sao**, **hệ quản trị cơ sở dữ liệu (DBMS) giữ các quy tắc nào**, và **hệ thống được truy cập, tối ưu, vận hành như thế nào**.

Bài này là bản đồ học tập của **DATABASE_FUNDAMENTALS**. Phạm vi đi từ hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa và SQL cơ bản đến giao dịch, truy cập đồng thời, chỉ mục, lựa chọn công nghệ, kết nối và vận hành kho dữ liệu. Mỗi phần giải quyết một nhóm câu hỏi riêng, nhưng các phần liên hệ chặt chẽ với nhau. Ta sẽ dùng một ví dụ cửa hàng bán sách để đi từ yêu cầu nghiệp vụ đến các quyết định kỹ thuật.

## 1. Bức tranh tổng thể: từ yêu cầu đến dữ liệu đáng tin cậy

**Dữ liệu** là các giá trị được lưu hoặc xử lý (khách hàng, sản phẩm, đơn hàng). **Cơ sở dữ liệu (database)** là tập dữ liệu được tổ chức để quản lý và khai thác. **DBMS** là phần mềm quản lý cơ sở dữ liệu: cung cấp cách định nghĩa cấu trúc, đọc/ghi, kiểm soát quyền, điều phối truy cập đồng thời và hỗ trợ phục hồi. Ứng dụng gửi yêu cầu tới DBMS; ứng dụng không nên mặc định tự quản lý mọi chi tiết lưu trữ và đồng bộ trên đĩa.

Một quyết định về dữ liệu có thể được nhìn ở nhiều tầng:

| Tầng | Câu hỏi cần trả lời | Ví dụ cửa hàng sách |
| --- | --- | --- |
| Nghiệp vụ | Cần ghi nhớ sự kiện và quy tắc nào? | Một khách đặt nhiều sản phẩm; không được bán quá số lượng còn lại. |
| Mô hình khái niệm | Có thực thể và quan hệ nào? | Khách hàng, sản phẩm, đơn hàng, dòng hàng. |
| Mô hình logic | Biểu diễn thực thể bằng cấu trúc nào? | Các bảng liên kết bằng khóa chính và khóa ngoại, hoặc tài liệu JSON theo từng đơn. |
| Ràng buộc dữ liệu | Giá trị và tham chiếu nào phải hợp lệ? | Số lượng mua dương; mỗi dòng hàng tham chiếu một đơn tồn tại. |
| Truy cập | Cần ghi và đọc dữ liệu như thế nào? | Tạo đơn; xem lịch sử mua; tính doanh thu theo khách hàng. |
| Thực thi và đồng thời | Khi nhiều yêu cầu xảy ra cùng lúc, kết quả có đúng không? | Hai người cùng mua sản phẩm chỉ còn một quyển. |
| Hiệu năng và vận hành | Hệ thống phản hồi, phục hồi và mở rộng ra sao? | Chỉ mục cho lịch sử đơn; sao lưu, giám sát, quản lý kết nối. |
| Phân tích | Làm sao tổng hợp dữ liệu theo thời gian? | Doanh thu theo tháng, danh mục, khu vực trong kho dữ liệu. |

Hai nhóm nhu cầu thường xuất hiện:

- **OLTP (Online Transaction Processing):** xử lý các giao dịch nghiệp vụ hằng ngày, nhiều thao tác nhỏ, yêu cầu nhất quán và phản hồi nhanh; ví dụ đặt hàng, cập nhật tồn kho.
- **OLAP (Online Analytical Processing):** phân tích lượng dữ liệu lớn theo nhiều chiều, tổng hợp lịch sử; ví dụ so sánh doanh thu các quý. Một **data warehouse** thường tối ưu cho nhóm nhu cầu này, với cách tổ chức và cập nhật có thể khác cơ sở dữ liệu nghiệp vụ.

Không phải ứng dụng nào cũng cần một kho dữ liệu riêng ngay từ đầu. Phân biệt OLTP và OLAP giúp nhận ra khi nào một cơ sở dữ liệu giao dịch là đủ và khi nào cần tách khối lượng phân tích.

## 2. Vì sao nên học theo thứ tự từ mô hình đến vận hành?

```mermaid
flowchart TD
    A["Yêu cầu nghiệp vụ và cách dùng dữ liệu"] --> B["Mô hình quan hệ / phi quan hệ"]
    B --> C["Bảng, khóa và ràng buộc toàn vẹn"]
    C --> D["Chuẩn hóa và thiết kế lược đồ"]
    D --> E["SQL và truy cập dữ liệu"]
    E --> F["Giao dịch và truy cập đồng thời"]
    F --> G["Chỉ mục và kế hoạch truy vấn"]
    G --> H["Kết nối, bảo mật, sao lưu, vận hành"]
    H --> I["Kho dữ liệu và phân tích"]
    I -. "Yêu cầu mới, đo đạc thực tế" .-> A
```

Thứ tự này thể hiện **mối quan hệ phụ thuộc kiến thức**, không phải quy trình làm phần mềm chỉ đi một chiều. Nếu chưa hiểu một đơn hàng gồm những thực thể gì thì khó chọn khóa phù hợp; nếu chưa biết truy vấn nào được dùng thường xuyên thì khó chọn chỉ mục; nếu chưa hiểu transaction thì khó đánh giá lỗi mất cập nhật khi nhiều yêu cầu cùng chạy. Ngược lại, kết quả đo hiệu năng hay thay đổi nghiệp vụ có thể buộc ta quay lại điều chỉnh lược đồ.

Mỗi chặng nên có một sản phẩm nhỏ kiểm chứng được: sơ đồ thực thể, lược đồ bảng, câu truy vấn đúng, thí nghiệm giao dịch, kế hoạch truy vấn, hoặc phương án phục hồi. Không cần chọn công nghệ phức tạp trước khi biết mình cần lưu và đọc dữ liệu gì.

## 3. Đi qua một ví dụ: hệ thống đặt sách trực tuyến

### 3.1. Bắt đầu từ sự kiện và bất biến nghiệp vụ

Giả sử cửa hàng có các yêu cầu:

1. Mỗi khách hàng có một email dùng để định danh tài khoản trong hệ thống.
2. Mỗi sản phẩm có mã SKU duy nhất, giá bán hiện hành và số lượng tồn không âm.
3. Một đơn thuộc về một khách hàng và có thể chứa nhiều sản phẩm; một sản phẩm có thể nằm trong nhiều đơn.
4. Giá đã ghi nhận cho từng dòng hàng phải phản ánh thời điểm đặt, kể cả khi giá niêm yết đổi về sau.
5. Khi xác nhận mua, không được trừ tồn kho nhiều hơn số hiện có; thao tác tạo đơn và trừ tồn cần được phối hợp nhất quán.

Ở đây, **bất biến (invariant)** là điều kiện phải được giữ đúng qua các thao tác, chẳng hạn `stock_qty >= 0`. Một số bất biến chỉ phụ thuộc một cột và có thể dùng `CHECK`; một số liên quan nhiều bản ghi hoặc nhiều bước xử lý, cần thiết kế giao dịch và kiểm soát đồng thời.

Trước khi chọn cấu trúc, hãy viết cả **truy vấn dự kiến**: xem đơn của một khách theo thời gian, tra sản phẩm theo SKU, tổng hợp doanh thu. Chúng là đầu vào cho thiết kế lược đồ và chỉ mục ở các bước sau.

### 3.2. Nhận diện mô hình dữ liệu và lựa chọn cách lưu

**Mô hình quan hệ** tổ chức dữ liệu trong các quan hệ thường được thể hiện thành bảng; mỗi hàng đại diện một bản ghi, cột diễn tả thuộc tính. Khóa và ràng buộc biểu diễn định danh, liên kết và điều kiện hợp lệ. Đây là điểm khởi đầu thuận lợi cho bài toán đơn hàng vì các quan hệ khách hàng–đơn hàng–sản phẩm rõ ràng, dữ liệu cần nhất quán và thường cần truy vấn kết hợp nhiều bảng.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "có dòng hàng"
    PRODUCTS ||--o{ ORDER_ITEMS : "được mua trong"
    CUSTOMERS {
        bigint customer_id PK
        text email UK
        text full_name
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        numeric price
        int stock_qty
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamp created_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        bigint product_id PK,FK
        int quantity
        numeric unit_price
    }
```

`ORDERS` và `PRODUCTS` có quan hệ nhiều–nhiều được triển khai qua `ORDER_ITEMS`: mỗi dòng hàng thuộc một đơn và một sản phẩm. Sơ đồ thể hiện cấu trúc liên kết; các quy tắc như “đơn đã xác nhận phải có ít nhất một dòng hàng” còn cần logic nghiệp vụ/giao dịch thích hợp, vì khóa ngoại một mình không bảo đảm số dòng tối thiểu.

**Mô hình phi quan hệ (NoSQL)** gồm nhiều họ công nghệ với cách tổ chức khác nhau:

| Loại phổ biến | Cách nhìn dữ liệu | Khi nào đáng cân nhắc |
| --- | --- | --- |
| Key–value | Lấy giá trị thông qua khóa | Tra cứu trạng thái đơn giản, phiên làm việc, dữ liệu truy cập theo khóa. |
| Document | Mỗi đối tượng là một tài liệu, thường dạng JSON | Dữ liệu có cấu trúc lồng nhau, tập thuộc tính linh hoạt, chủ yếu đọc/ghi theo tài liệu. |
| Wide-column | Dữ liệu theo khóa phân vùng và các nhóm cột | Quy mô ghi lớn và mẫu truy vấn được thiết kế trước. |
| Graph | Đỉnh và cạnh biểu diễn thực thể, quan hệ | Duyệt mạng quan hệ nhiều bước, chẳng hạn tìm các kết nối gián tiếp. |

Ví dụ một đơn hàng trong hệ tài liệu có thể được gom thành:

```json
{
  "order_id": "o-1001",
  "customer_id": "c-17",
  "status": "pending",
  "items": [
    { "sku": "BK-01", "quantity": 2, "unit_price": 120000 }
  ]
}
```

Cách gom này thuận tiện nếu thường đọc toàn bộ đơn. Đổi lại, dữ liệu dùng chung như tên sản phẩm hay thông tin khách hàng có thể bị sao chép hoặc cần truy vấn bổ sung, và quy tắc nhất quán giữa nhiều tài liệu cần được đánh giá theo khả năng cụ thể của DBMS. **Không nên đồng nhất “NoSQL” với “không có giao dịch” hoặc “luôn nhanh hơn SQL”**: nhiều hệ phi quan hệ có giao dịch, chỉ mục và ngôn ngữ truy vấn riêng. Quyết định cần dựa vào mẫu truy cập, quan hệ dữ liệu, tính nhất quán, quy mô và năng lực vận hành.

### 3.3. Chuyển mô hình thành bảng, khóa và ràng buộc

Trong mô hình quan hệ, một số khái niệm cần nắm trước khi viết truy vấn:

- **Khóa chính (primary key, PK):** định danh duy nhất mỗi hàng và không nhận `NULL`; ví dụ `orders.order_id`.
- **Khóa ngoại (foreign key, FK):** tham chiếu khóa phù hợp ở bảng khác, bảo vệ tính toàn vẹn tham chiếu; ví dụ `orders.customer_id` tham chiếu `customers.customer_id`.
- **Khóa duy nhất (unique key/constraint):** ngăn trùng giá trị theo quy tắc khai báo; ví dụ `products.sku`. Cần xét riêng cách `NULL` được xử lý; ở đây khai báo cả `NOT NULL`.
- **Ràng buộc miền giá trị:** `NOT NULL`, `CHECK`, kiểu dữ liệu, giá trị mặc định; ví dụ lượng mua lớn hơn 0. Các ràng buộc nên diễn đạt điều kiện thực sự thuộc về dữ liệu, không chỉ dựa vào giao diện ứng dụng.

Ví dụ DDL dưới đây sử dụng **PostgreSQL**; một số cú pháp như `GENERATED ... AS IDENTITY`, `TIMESTAMPTZ` và cách xem kế hoạch truy vấn có thể khác ở DBMS khác.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku          TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    price        NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock_qty    INTEGER NOT NULL CHECK (stock_qty >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      TEXT NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
    order_id   BIGINT NOT NULL REFERENCES orders(order_id),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id)
);
```

Khóa chính ghép `(order_id, product_id)` ở `order_items` quy định một sản phẩm chỉ xuất hiện một lần trong mỗi đơn; số lượng của sản phẩm nằm ở cột `quantity`. Nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm vì chương trình khuyến mãi hoặc lần giao khác nhau, cần thiết kế lại khóa và mô hình dòng hàng.

`NUMERIC(12,2)` được dùng cho giá tiền minh họa để tránh sai số nhị phân của số thực dấu phẩy động trong tính tiền. Ứng dụng thực tế còn phải thống nhất **đơn vị tiền tệ**, quy tắc làm tròn, thuế, chiết khấu và cách tính tổng. Khóa ngoại giúp chống tham chiếu tới bản ghi không tồn tại, nhưng không tự bảo đảm mọi quy tắc liên bảng (chẳng hạn tổng tiền đúng bằng tổng dòng hàng).

### 3.4. Chuẩn hóa: đặt mỗi thông tin vào đúng vị trí

Nếu lưu mọi thứ trong một bảng `sales` có `order_id`, `customer_name`, `customer_email`, `product_name`, `product_price`, `quantity`, thông tin khách hàng và sản phẩm bị lặp trên nhiều dòng. Khi đổi email hoặc tên sản phẩm, phải sửa nhiều hàng; nếu quên một hàng, dữ liệu mâu thuẫn. Đó là ví dụ **bất thường cập nhật**. Việc chỉ có thể thêm sản phẩm khi đã phát sinh đơn và mất thông tin sản phẩm khi xóa đơn là những **bất thường thêm/xóa** có thể xảy ra ở thiết kế gộp không phù hợp.

Chuẩn hóa giúp giảm các phụ thuộc không cần thiết:

| Mức thường học | Ý tưởng thực hành | Áp dụng vào ví dụ |
| --- | --- | --- |
| **1NF** | Mỗi ô chứa một giá trị theo miền được thiết kế; không dùng các cột lặp như `product_1`, `product_2`. | Tách danh sách hàng trong đơn thành các hàng `order_items`. |
| **2NF** | Đạt 1NF và thuộc tính không khóa không phụ thuộc vào **một phần** của khóa ghép. | Với khóa `(order_id, product_id)`, tên khách hàng không thuộc dòng hàng; nó phụ thuộc vào khách/đơn. |
| **3NF** | Đạt 2NF và tránh phụ thuộc bắc cầu của thuộc tính không khóa vào khóa. | Không lưu `customer_email` lặp trong `orders` nếu đã có `customer_id` dẫn tới `customers`. |

Chuẩn hóa là một **công cụ lập luận về phụ thuộc dữ liệu**, không phải luật “càng nhiều bảng càng tốt”. Cột `order_items.unit_price` vẫn cần lưu mặc dù `products.price` đã có: một bên là **giá chốt tại thời điểm mua**, một bên là **giá niêm yết hiện tại**. Chúng mang ý nghĩa nghiệp vụ khác nhau. Sau khi hệ thống hoạt động, việc phi chuẩn hóa để tăng tốc đọc phải có mục tiêu đo được và kế hoạch giữ dữ liệu nhất quán.

### 3.5. SQL: biến câu hỏi thành phép đọc và ghi có kiểm soát

SQL có các nhóm thao tác cơ bản: **DDL** định nghĩa lược đồ (`CREATE`, `ALTER`), **DML** làm việc với dữ liệu (`SELECT`, `INSERT`, `UPDATE`, `DELETE`), và các lệnh quản lý giao dịch/quyền theo DBMS. Người mới nên nắm trước điều kiện lọc, phép nối bảng, nhóm, tổng hợp và thứ tự kết quả.

Ví dụ tìm các đơn đã thanh toán của một khách và tổng giá trị từng đơn:

```sql
SELECT
    o.order_id,
    o.created_at,
    SUM(oi.quantity * oi.unit_price) AS total_amount
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.customer_id = 1
  AND o.status = 'paid'
GROUP BY o.order_id, o.created_at
ORDER BY o.created_at DESC;
```

Ở đây `JOIN` nối dòng hàng với đơn qua khóa ngoại; `WHERE` giới hạn các đơn cần xem; `GROUP BY` gom các dòng cùng đơn để `SUM` tính tổng; `ORDER BY` xác định thứ tự kết quả. Truy vấn này trả về những đơn có dòng hàng; với yêu cầu hiển thị cả đơn chưa có dòng, cần xem xét `LEFT JOIN` và cách xử lý giá trị `NULL`.

Một vài quy tắc nên học ngay khi thực hành:

- SQL mang tính **tập hợp**: một câu `UPDATE`/`DELETE` có thể tác động nhiều hàng; luôn kiểm tra điều kiện `WHERE` và số hàng ảnh hưởng.
- **Không có `ORDER BY` thì không được giả định thứ tự trả về**, kể cả khi dữ liệu nhìn giống thứ tự khóa chính.
- `NULL` biểu thị thiếu/không biết giá trị theo ngữ cảnh; phép so sánh thông thường với `NULL` không cho kết quả `TRUE`. Dùng `IS NULL`/`IS NOT NULL` khi cần.
- Ứng dụng phải dùng **tham số truy vấn/prepared statement** khi đưa giá trị người dùng vào SQL; không ghép chuỗi đầu vào thành câu lệnh, vì có nguy cơ SQL injection.

### 3.6. Giao dịch và truy cập đồng thời: giữ đúng khi có nhiều yêu cầu

Một đơn hàng thường gồm nhiều thay đổi liên quan: kiểm tra tồn, trừ tồn, tạo đơn, ghi dòng hàng. Nếu tạo đơn thành công nhưng trừ tồn thất bại, dữ liệu rơi vào trạng thái khó xử lý. **Transaction** nhóm các thao tác thành một đơn vị công việc có thể `COMMIT` khi thành công hoặc `ROLLBACK` khi thất bại.

ACID mô tả các tính chất quan trọng của giao dịch:

| Tính chất | Ý nghĩa trong ví dụ |
| --- | --- |
| **Atomicity – nguyên tử** | Các thay đổi trong giao dịch được xác nhận cùng nhau; khi rollback, các thay đổi chưa commit bị hủy. |
| **Consistency – nhất quán** | Giao dịch hợp lệ đưa cơ sở dữ liệu từ trạng thái thỏa các ràng buộc sang trạng thái thỏa các ràng buộc; các quy tắc nghiệp vụ phải được thiết kế và thực thi rõ ràng. |
| **Isolation – cô lập** | Giao dịch đồng thời được điều phối theo mức cô lập đã chọn; mức thấp hơn có thể cho phép một số hiện tượng đọc/ghi bất thường. |
| **Durability – bền vững** | Sau khi commit thành công, DBMS phải bảo toàn kết quả theo bảo đảm độ bền được cấu hình, kể cả khi có sự cố phù hợp với mô hình lỗi của hệ thống. |

Giả sử sản phẩm `101` còn hai quyển và có khách hàng `1`. Ví dụ PostgreSQL sau minh họa **trừ tồn có điều kiện** rồi chỉ tạo đơn khi đã giữ được hàng. Phần `WITH` nâng cao giúp liên kết kết quả giữa các bước trong một câu SQL; chưa cần thuộc cú pháp ở lượt học đầu tiên:

```sql
BEGIN;

WITH reserved AS (
    UPDATE products
    SET stock_qty = stock_qty - 2
    WHERE product_id = 101 AND stock_qty >= 2
    RETURNING product_id, price
), new_order AS (
    INSERT INTO orders (customer_id)
    SELECT 1 FROM reserved
    RETURNING order_id
)
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT o.order_id, p.product_id, 2, p.price
FROM new_order AS o CROSS JOIN reserved AS p
RETURNING order_id;

-- Tầng ứng dụng kiểm tra câu INSERT cuối trả về đúng 1 dòng.
-- Nếu không có dòng hoặc xảy ra lỗi: ROLLBACK.
-- Chỉ khi thành công: COMMIT.
COMMIT;
```

Đoạn mã giả định các bản ghi khách và sản phẩm nêu trên đã tồn tại. Trong triển khai thật, **không thực thi dòng `COMMIT` một cách vô điều kiện**: ứng dụng phải kiểm tra kết quả câu `INSERT`, xử lý lỗi và quyết định `COMMIT` hoặc `ROLLBACK`, trên **cùng kết nối** đang giữ transaction. Điều kiện `stock_qty >= 2` trong lệnh `UPDATE` giúp tránh trừ thành tồn kho âm khi các giao dịch cạnh tranh cập nhật cùng hàng; khóa và cơ chế kiểm tra lại điều kiện do DBMS xử lý. Đây chỉ là quy tắc mẫu; bài toán thanh toán và hủy đơn còn cần quy trình nghiệp vụ rõ ràng.

Cần phân biệt **tính nguyên tử** với **tính cô lập**: transaction không đồng nghĩa mọi lần đọc đều thấy một ảnh chụp giống nhau. Hãy học các tình huống mất cập nhật, đọc không lặp lại, phantom read, khóa hàng, deadlock, timeout và các mức cô lập (ví dụ `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`). Mức cô lập mạnh hơn có thể tăng chi phí chờ hoặc yêu cầu thử lại giao dịch khi có xung đột; đặc tính chính xác tùy DBMS.

### 3.7. Chỉ mục và kế hoạch truy vấn: tối ưu theo nhu cầu thực

Nếu bảng `orders` lớn và ứng dụng thường hiển thị 20 đơn mới nhất của một khách, truy vấn thường gặp là:

```sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 1
ORDER BY created_at DESC
LIMIT 20;
```

Một chỉ mục có thể phù hợp với mẫu lọc và sắp xếp này:

```sql
CREATE INDEX idx_orders_customer_created_at
    ON orders (customer_id, created_at DESC);

EXPLAIN
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 1
ORDER BY created_at DESC
LIMIT 20;
```

`EXPLAIN` cho biết kế hoạch mà PostgreSQL **dự định** dùng. Để đo thời gian thực thi và số hàng thực tế, có thể học thêm `EXPLAIN ANALYZE` trên truy vấn đọc trong môi trường phù hợp. DBMS có thể chọn quét bảng tuần tự khi dữ liệu ít hoặc khi ước lượng thấy chỉ mục không có lợi; tạo chỉ mục **không bảo đảm** mọi truy vấn sẽ nhanh hơn.

Chỉ mục là cấu trúc bổ sung giúp truy tìm dữ liệu theo những điều kiện nhất định, nhưng tiêu tốn dung lượng và tạo công việc khi `INSERT`/`UPDATE`/`DELETE`. Thứ tự cột trong chỉ mục ghép, mức chọn lọc, lọc/sắp xếp, số hàng và thống kê dữ liệu đều ảnh hưởng đến hiệu quả. Khóa chính và ràng buộc `UNIQUE` thường được DBMS triển khai với chỉ mục phù hợp; cần kiểm tra chỉ mục có sẵn trước khi thêm chỉ mục trùng lặp.

Vì vậy nên học **mô hình truy vấn → kế hoạch thực thi → đo đạc → quyết định chỉ mục** sau khi đã biết SQL, cấu trúc bảng và mẫu sử dụng thực tế. Không bắt đầu bằng việc thêm chỉ mục vào tất cả các cột.

### 3.8. Kết nối, bảo vệ dữ liệu và vận hành DBMS

Một ứng dụng có thể có lược đồ tốt nhưng vẫn gặp sự cố vì giữ quá nhiều kết nối, mất bản sao lưu hoặc triển khai thay đổi bảng không tương thích. Các chủ đề vận hành nền tảng gồm:

| Chủ đề | Điều cần hiểu | Thực hành tối thiểu |
| --- | --- | --- |
| **Kết nối và pool** | Kết nối là tài nguyên hữu hạn; transaction phải dùng cùng kết nối cho đến khi kết thúc. | Dùng pool có giới hạn, trả kết nối về pool, cấu hình timeout và xử lý lỗi mất kết nối. |
| **Quyền và bí mật** | Tài khoản ứng dụng chỉ cần quyền phù hợp chức năng; thông tin xác thực cần được bảo vệ. | Phân quyền tối thiểu, lưu bí mật trong cơ chế quản lý an toàn, dùng kết nối mã hóa khi cần. |
| **Migration lược đồ** | Thay đổi cột/khóa có thể ảnh hưởng chương trình đang chạy và dữ liệu cũ. | Quản lý phiên bản migration, thử trên môi trường kiểm thử, thiết kế chuyển đổi tương thích. |
| **Sao lưu và phục hồi** | Sao lưu chỉ hữu ích khi có thể khôi phục đúng và đủ. | Lên lịch backup, thực hành restore, nêu mục tiêu RPO/RTO. |
| **Giám sát** | Độ trễ, lỗi, bế tắc, tranh chấp khóa, dung lượng và kết nối ảnh hưởng trải nghiệm. | Theo dõi truy vấn chậm, mức sử dụng tài nguyên, cảnh báo và nhật ký thích hợp. |
| **Khả năng mở rộng** | Dữ liệu, lượng ghi/đọc và yêu cầu sẵn sàng thay đổi theo thời gian. | Đo tải thực, hiểu tác dụng/giới hạn của replica, phân vùng, cache và khả năng mở rộng. |

**RPO (Recovery Point Objective)** là mức mất dữ liệu có thể chấp nhận xét theo thời gian; **RTO (Recovery Time Objective)** là thời gian mục tiêu để khôi phục dịch vụ. Sao chép dữ liệu sang replica hỗ trợ một số nhu cầu sẵn sàng hoặc đọc mở rộng nhưng **không thay thế backup**: thao tác xóa nhầm hoặc dữ liệu hỏng có thể bị sao chép theo.

Hiểu vận hành không đồng nghĩa người học phải trở thành chuyên gia quản trị ngay. Mục tiêu ban đầu là biết đặt câu hỏi đúng khi chọn DBMS, cấu hình kết nối và phát hành ứng dụng: dữ liệu nào quan trọng, có thể mất tối đa bao nhiêu, sẽ khôi phục bằng gì, hệ thống sẽ biểu hiện ra sao khi có lỗi, và bằng chứng nào cho thấy truy vấn đang chậm.

### 3.9. Từ dữ liệu giao dịch đến kho dữ liệu

Sau một thời gian, cửa hàng muốn báo cáo doanh thu theo ngày, sản phẩm, danh mục và khu vực. Nếu chạy các truy vấn tổng hợp nặng thường xuyên trên hệ OLTP, chúng có thể tranh tài nguyên với thao tác mua hàng. Khi quy mô và nhu cầu đủ lớn, có thể tổ chức một luồng **ETL/ELT** để lấy, chuyển đổi hoặc chuẩn bị dữ liệu cho một **data warehouse**.

Ví dụ mô hình phân tích dạng sao gồm **bảng fact** `fact_order_item` chứa các phép đo như `quantity`, `net_amount`, và các **bảng dimension** như `dim_date`, `dim_product`, `dim_customer`. Bảng fact có thể dùng khóa liên kết các dimension để tổng hợp số tiền theo tháng hoặc nhóm sản phẩm. Thiết kế này phục vụ truy vấn phân tích nên có thể **phi chuẩn hóa có chủ đích**, khác ưu tiên hạn chế trùng lặp ở hệ giao dịch.

Một đường đi khái quát:

```text
Ứng dụng bán hàng
    → cơ sở dữ liệu OLTP (đơn, sản phẩm, khách hàng)
    → thu thập / chuyển đổi / kiểm tra chất lượng dữ liệu
    → kho dữ liệu OLAP (fact, dimension, lịch sử)
    → dashboard, báo cáo, phân tích
```

Khi triển khai cần xác định tần suất đồng bộ, cách xử lý bản ghi cập nhật/hủy, dữ liệu đến trễ, trùng lặp, quyền truy cập và mức độ mới của số liệu. Báo cáo trong kho có thể **chậm hơn giao dịch nguồn**; không lấy số liệu phân tích đồng bộ chậm làm căn cứ duy nhất để quyết định tồn kho còn lại tại thời điểm thanh toán.

## 4. Lộ trình thực hành theo năng lực đầu ra

Các chặng dưới đây có thể học liên tiếp trên cùng ví dụ đơn hàng. Chỉ chuyển sang chặng sau khi giải thích được quyết định ở chặng trước và có một kết quả thực hành nhỏ.

| Thứ tự | Trọng tâm | Sản phẩm thực hành để tự kiểm chứng |
| --- | --- | --- |
| **1. Nền tảng DBMS** | Dữ liệu, database, DBMS, OLTP/OLAP; yêu cầu chức năng và phi chức năng. | Viết 5 quy tắc nghiệp vụ và 3 truy vấn dự kiến cho một hệ thống nhỏ. |
| **2. Mô hình dữ liệu** | Thực thể, thuộc tính, quan hệ, quan hệ so với document/key–value/graph. | Vẽ sơ đồ khách–đơn–sản phẩm; giải thích vì sao chọn mô hình lưu. |
| **3. Khóa và chuẩn hóa** | PK, FK, `UNIQUE`, `NOT NULL`, `CHECK`; phụ thuộc dữ liệu, 1NF–3NF. | Thiết kế bảng không lặp dữ liệu vô lý và nêu được bất biến DBMS giữ. |
| **4. SQL cơ bản** | DDL, CRUD, lọc, join, aggregate, `GROUP BY`, `ORDER BY`, `NULL`. | Tạo bảng và viết truy vấn xem lịch sử đơn, tính tổng mỗi đơn. |
| **5. Giao dịch** | ACID, `COMMIT`/`ROLLBACK`, race condition, khóa và isolation. | Mô tả và thử tình huống hai phiên cùng đặt hàng tồn kho thấp. |
| **6. Hiệu năng** | Chỉ mục, kế hoạch truy vấn, thống kê và chi phí ghi. | So sánh kế hoạch truy vấn trước/sau một chỉ mục với dữ liệu đủ lớn. |
| **7. Truy cập và vận hành** | Connection pool, phân quyền, migration, backup/restore, giám sát. | Phác họa cách ứng dụng kết nối; viết quy trình restore thử và các chỉ số cần theo dõi. |
| **8. Phân tích và lựa chọn công nghệ** | OLTP/OLAP, ETL/ELT, data warehouse, đánh đổi quan hệ/phi quan hệ. | Đề xuất một báo cáo doanh thu, nguồn dữ liệu và giới hạn độ trễ cập nhật. |

Có thể thực hành ngay trên một DBMS quan hệ phổ biến để tập trung vào nguyên lý; khi đã nắm lược đồ, giao dịch và truy vấn, hãy đối chiếu tính năng cụ thể của các DBMS khác. Chọn PostgreSQL cho ví dụ SQL ở bài này là **lựa chọn minh họa cú pháp**, không phải kết luận rằng mọi bài toán bắt buộc phải dùng PostgreSQL.

## 5. Những nhầm lẫn thường làm lệch lộ trình

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Biết SQL tức là biết thiết kế cơ sở dữ liệu.” | SQL diễn đạt thao tác; chất lượng dữ liệu còn phụ thuộc mô hình, khóa, ràng buộc và quy tắc nghiệp vụ. |
| “Đã có khóa ngoại thì mọi dữ liệu đều hợp lệ.” | FK chỉ bảo đảm một kiểu tham chiếu; tồn kho, tổng tiền, quy trình thanh toán và các điều kiện liên bước cần cơ chế khác. |
| “Chuẩn hóa nghĩa là không được lặp dữ liệu ở bất kỳ đâu.” | Dữ liệu lịch sử có ý nghĩa khác dữ liệu hiện tại; phi chuẩn hóa đôi khi có lý do hiệu năng hoặc phân tích, nhưng phải quản lý nhất quán. |
| “Transaction tự tránh mọi lỗi đồng thời.” | Phải hiểu mức isolation, điều kiện cập nhật, khóa, xử lý xung đột và cơ chế thử lại. |
| “Có chỉ mục là truy vấn sẽ nhanh.” | DBMS chọn kế hoạch theo chi phí; chỉ mục tăng chi phí ghi và cần phù hợp truy vấn, phân bố dữ liệu. |
| “NoSQL luôn không có schema hoặc không bảo đảm nhất quán.” | Mức kiểm tra cấu trúc và tính nhất quán phụ thuộc sản phẩm, cấu hình và mô hình sử dụng. |
| “Có replica là đã có backup.” | Replica có thể sao chép cả lỗi logic; cần bản sao lưu, kiểm tra khôi phục và mục tiêu phục hồi. |
| “Kho dữ liệu là nơi ứng dụng nên đọc tồn kho lúc thanh toán.” | Kho tối ưu phân tích và có thể nhận dữ liệu trễ; xác nhận giao dịch cần nguồn dữ liệu phù hợp với yêu cầu nhất quán. |

## 6. Mốc tự đánh giá sau bài tổng quan

Sau bài này, người học nên có thể **giải thích bằng lời và bằng một ví dụ nhỏ**, chưa cần thuộc chi tiết cú pháp nâng cao:

1. Xác định thực thể, quan hệ và ít nhất ba bất biến của một hệ thống dữ liệu đơn giản.
2. Nói rõ tại sao `orders` và `order_items` nên tách bảng, và khóa chính/khóa ngoại bảo vệ điều gì.
3. Mô tả đường đi từ mô hình dữ liệu sang lược đồ, truy vấn SQL và kiểm soát giao dịch.
4. Giải thích trường hợp hai khách tranh mua món hàng cuối cùng và vai trò của cập nhật có điều kiện, transaction và khóa.
5. Nêu một tình huống nên đo kế hoạch truy vấn trước khi thêm chỉ mục.
6. Phân biệt cơ sở dữ liệu phục vụ giao dịch với kho dữ liệu phục vụ phân tích; hiểu tại sao cần backup/restore, quản lý kết nối và giám sát.

Điểm mấu chốt của lộ trình là **đi từ ý nghĩa dữ liệu sang cách bảo đảm dữ liệu đúng, rồi mới tối ưu và vận hành**. Mỗi quyết định thiết kế cần trả lời được ba câu: dữ liệu phải đúng theo quy tắc nào, thao tác nào sẽ truy cập dữ liệu đó, và cần bằng chứng hoặc cơ chế gì để hệ thống duy trì điều ấy trong thực tế.
