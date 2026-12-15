# Mối quan hệ một–một, một–nhiều và nhiều–nhiều

> **Chương:** Mô hình thực thể · **Module:** `DATABASE_FUNDAMENTALS`  
> **Phạm vi:** Xác định quan hệ giữa thực thể và ánh xạ sang bảng, khóa chính, khóa ngoại, ràng buộc toàn vẹn, SQL, giao dịch và chỉ mục.  
> **Bài toán xuyên suốt:** Một cửa hàng trực tuyến quản lý khách hàng, hồ sơ tùy chọn, đơn hàng, sản phẩm và các dòng đơn hàng. Các đoạn SQL sử dụng **PostgreSQL**; nguyên lý về lực lượng quan hệ áp dụng rộng hơn một hệ quản trị cụ thể.

Một khách hàng có thể đặt nhiều đơn, nhưng mỗi đơn thuộc về một khách hàng. Một khách hàng có thể có tối đa một hồ sơ tùy chọn. Một đơn có thể chứa nhiều sản phẩm và một sản phẩm xuất hiện trong nhiều đơn. Ba nhận định tưởng đơn giản này quyết định cấu trúc bảng, vị trí khóa ngoại, cách đặt ràng buộc, câu lệnh `JOIN` và cả khả năng giữ đúng dữ liệu khi hai giao dịch cập nhật đồng thời.

Ba dạng quan hệ cơ bản là:

- **Một–một (one-to-one, 1:1):** một bản ghi phía A gắn với tối đa một bản ghi phía B, và ngược lại.
- **Một–nhiều (one-to-many, 1:N):** một bản ghi A có thể gắn với nhiều bản ghi B; mỗi B gắn với tối đa một A trong quan hệ đó.
- **Nhiều–nhiều (many-to-many, N:M):** nhiều A có thể liên hệ với nhiều B; quan hệ thường cần một **bảng liên kết** khi triển khai bằng mô hình quan hệ.

Tuy nhiên, chỉ nói “1:1” hoặc “1:N” vẫn **chưa đủ**: cần xác định một thực thể **có được phép không tham gia quan hệ hay không**, còn gọi là **tính tùy chọn / tham gia tối thiểu**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thực thể**, **thuộc tính**, **mối quan hệ**, **khóa chính**, **khóa ngoại** và **lực lượng quan hệ (cardinality)**.
2. Đọc và mô tả cả **số liên kết tối thiểu và tối đa**: `0..1`, `1..1`, `0..N`, `1..N`.
3. Vẽ sơ đồ ERD (Entity–Relationship Diagram) cho ba kiểu 1:1, 1:N và N:M.
4. Ánh xạ từng quan hệ sang bảng và ràng buộc SQL thích hợp, đặc biệt `FOREIGN KEY`, `UNIQUE` và khóa ghép.
5. Thiết kế **bảng liên kết có thuộc tính nghiệp vụ**, ví dụ số lượng và giá đã chốt trong dòng đơn hàng.
6. Viết `JOIN`, `LEFT JOIN`, `EXISTS` và phép tổng hợp mà không làm mất bản ghi không có quan hệ hoặc nhân đôi số liệu.
7. Giải thích những ràng buộc **không được bảo đảm tự động** chỉ bằng PK, FK và UNIQUE.
8. Nhận biết rủi ro của xóa dây chuyền, ghi đồng thời, quan hệ có hiệu lực theo thời gian và mô hình đa tenant.

## 2. Thực thể và quan hệ là hai câu hỏi khác nhau

Một **thực thể** (entity) là đối tượng có ý nghĩa với nghiệp vụ, ví dụ `Customer`, `Order` và `Product`. **Thuộc tính** mô tả một thực thể: `Customer.full_name`, `Product.sku`, `Order.placed_at`.

Một **mối quan hệ** (relationship) là liên kết có ý nghĩa giữa các thực thể:

| Phát biểu nghiệp vụ | Hai phía | Kiểu quan hệ dự kiến |
|---|---|---|
| Khách hàng có hồ sơ tùy chọn | `Customer ↔ CustomerProfile` | 1:1 |
| Khách hàng đặt đơn hàng | `Customer ↔ Order` | 1:N |
| Đơn hàng chứa sản phẩm | `Order ↔ Product` | N:M |
| Một dòng hàng nằm trong đúng một đơn | `Order ↔ OrderItem` | 1:N |
| Một dòng hàng tham chiếu đúng một sản phẩm | `Product ↔ OrderItem` | 1:N |

Cùng một cặp thực thể có thể có **nhiều loại quan hệ khác nhau**. Ví dụ `Customer` có thể **đặt đơn** nhưng cũng có thể **nhận chuyển giao đơn** trong một mô hình khác. Tên quan hệ phải mô tả đúng sự kiện nghiệp vụ, không chỉ là đường kẻ nối các hộp.

### 2.1. Đừng chọn quan hệ từ một bản ghi mẫu

Nếu bộ dữ liệu thử nghiệm chỉ có một khách và một đơn, không thể kết luận `Customer–Order` là 1:1. Cần hỏi:

- **Về mặt nghiệp vụ, một khách có được đặt thêm đơn không?** Có.
- **Một đơn có thể thuộc đồng thời nhiều khách trong mô hình này không?** Không.
- **Khách chưa đặt đơn có được lưu trong hệ thống không?** Có.
- **Đơn chưa có khách có được tồn tại hợp lệ không?** Không, theo giả định bài học.

Từ đó mới xác định được **mỗi Order thuộc đúng một Customer**, còn **mỗi Customer có 0 đến nhiều Order**.

### 2.2. Quan hệ có thể mang dữ liệu của chính nó

Trong một đơn, quan hệ “đơn chứa sản phẩm” còn có `quantity`, `unit_price_vnd` và `line_no`. Các giá trị này **không thuộc riêng sản phẩm**, vì cùng sản phẩm có thể được bán với số lượng/giá khác nhau ở các đơn.

Đó là dấu hiệu nên dùng một thực thể liên kết như `OrderItem` khi chuyển mô hình N:M sang bảng quan hệ.

## 3. Hai chiều cần đọc: số liên kết tối thiểu và tối đa

**Cardinality tối đa** trả lời “tối đa một hay nhiều?”. **Participation tối thiểu** trả lời “có bắt buộc ít nhất một quan hệ không?”.

| Ký hiệu khoảng | Ý nghĩa |
|---|---|
| `0..1` | Không có hoặc có đúng một liên kết |
| `1..1` | Bắt buộc đúng một liên kết |
| `0..N` | Không có hoặc có nhiều liên kết |
| `1..N` | Bắt buộc ít nhất một liên kết; có thể nhiều |

Đọc cả hai phía là điều bắt buộc. Ví dụ:

**Customer – Order:**

- Với **mỗi Customer**: có thể có `0..N` Order.
- Với **mỗi Order**: có đúng `1..1` Customer.

Đây là quan hệ **1:N** nếu nhìn từ Customer sang Order. Khi trình bày ngược từ Order sang Customer, người ta có thể gọi **N:1**, nhưng hai cách gọi mô tả **cùng một quan hệ**.

### 3.1. Ký hiệu chân quạ (crow's foot)

Trong sơ đồ ERD thường gặp:

| Ký hiệu ở một đầu liên kết | Cách hiểu |
|---|---|
| Vòng tròn `o` | Không bắt buộc, tối thiểu bằng 0 |
| Vạch `|` | Một, tối thiểu hoặc tối đa tùy vị trí |
| Chân quạ | Nhiều, tối đa N |

Sơ đồ Mermaid dưới đây mô tả ba nhóm liên kết trong bài học:

```mermaid
erDiagram
    CUSTOMERS ||--o| CUSTOMER_PROFILES : "has optional profile"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--o{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears in"

    CUSTOMERS {
        bigint customer_id PK
        text customer_code UK
        text full_name
    }
    CUSTOMER_PROFILES {
        bigint customer_id PK,FK
        text preferred_language
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text order_code UK
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
    }
```

Cách đọc theo **mỗi bản ghi**:

- Mỗi `CustomerProfile` thuộc **đúng một Customer**; mỗi `Customer` có **0 hoặc 1 Profile**.
- Mỗi `Order` thuộc **đúng một Customer**; mỗi `Customer` có **0 hoặc nhiều Order**.
- Mỗi `OrderItem` thuộc **đúng một Order** và tham chiếu **đúng một Product**.
- Mỗi `Order` có **0 hoặc nhiều OrderItem** theo những ràng buộc SQL cơ bản được minh họa; nghiệp vụ có thể yêu cầu ít nhất một dòng trước khi xác nhận đơn.
- Mỗi `Product` có thể được tham chiếu bởi **0 hoặc nhiều OrderItem**.

**Chú ý:** các ký hiệu ở phía `ORDER_ITEMS` nói `o{` (0..N) chứ không tự cam kết “mỗi đơn đã xác nhận phải có ít nhất một dòng”. Yêu cầu tối thiểu 1 ở phía **cha có con** khó được bảo đảm chỉ bằng một FK trên bảng con; phần sau sẽ phân biệt rõ.

## 4. Quan hệ một–một (1:1): một khách, tối đa một hồ sơ

Giả sử thông tin khách hàng cơ bản luôn được lưu tại `customers`, nhưng hồ sơ tùy chọn chỉ xuất hiện khi khách hoàn thành phần sở thích ngôn ngữ.

Quy tắc:

- Một hồ sơ phải thuộc **đúng một khách hàng**.
- Một khách hàng có **tối đa một hồ sơ**.
- Khách mới có thể **chưa có hồ sơ**.

### 4.1. Cách triển khai bằng khóa chính dùng chung

Một thiết kế gọn là dùng `customer_id` của bảng hồ sơ làm **vừa khóa chính vừa khóa ngoại**:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL
);

CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    profile_updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Vì `customer_profiles.customer_id` là `PRIMARY KEY` nên **không thể có hai hồ sơ cho cùng một khách**. Vì nó cũng là `FOREIGN KEY` nên **không thể có hồ sơ tham chiếu khách không tồn tại**. Vì bảng con không bắt buộc phải có dòng cho mọi khách, một khách **có thể không có hồ sơ**.

Ví dụ:

```text
customers                  customer_profiles
customer_id | full_name    customer_id | preferred_language
------------+----------    ------------+-------------------
1           | Lan          1           | vi
2           | Minh         (không có hàng cho customer_id = 2)
```

**Cực kỳ quan trọng:** `PRIMARY KEY` ở bảng con cộng `FOREIGN KEY` chỉ bảo đảm **mỗi hồ sơ gắn đúng một khách, mỗi khách tối đa một hồ sơ**. Nó **không tự bảo đảm mỗi khách phải có hồ sơ**. Để buộc khách phải có hồ sơ trước một trạng thái nghiệp vụ, cần quy trình giao dịch/ràng buộc nâng cao hoặc cân nhắc gộp hai cấu trúc thành một.

### 4.2. Cách khác: FK cộng UNIQUE ở bảng con

Nếu hồ sơ cần ID riêng, có thể dùng:

```sql
CREATE TABLE customer_profiles_with_id (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL UNIQUE
        REFERENCES customers(customer_id),
    preferred_language TEXT NOT NULL DEFAULT 'vi'
);
```

`UNIQUE(customer_id)` ngăn hai hồ sơ gắn với một khách; `NOT NULL` yêu cầu mỗi hồ sơ có khách; `FOREIGN KEY` kiểm tra khách tồn tại. Đây vẫn là quan hệ **Customer 0..1 Profile / Profile 1..1 Customer**.

Nếu bỏ `UNIQUE` khỏi `customer_id`, ràng buộc FK chỉ ngăn tham chiếu không tồn tại và sẽ cho **nhiều hồ sơ của một khách**, biến quan hệ từ 1:1 thành 1:N theo dữ liệu được phép lưu.

### 4.3. Có phải quan hệ 1:1 luôn cần tách hai bảng?

Không. Nếu các thuộc tính luôn được tạo và thay đổi cùng nhau, có cùng vòng đời và cùng chính sách truy cập, nhiều trường hợp chỉ cần **một bảng**.

Tách 1:1 có thể hợp lý khi:

- Nhóm trường thực sự **tùy chọn**, thưa dữ liệu hoặc có vòng đời riêng.
- Thông tin thuộc nhóm quyền truy cập khác, cần giới hạn ai được đọc.
- Có khối dữ liệu lớn/ít dùng hoặc một bộ phận được quản trị độc lập.
- Một quan hệ mở rộng 1:1 giúp mô hình rõ hơn và hỗ trợ phân quyền/triển khai.

Không nên thêm bảng 1:1 chỉ vì có một trường mang tên “profile”. Tách bảng làm tăng số phép nối và độ phức tạp khi đồng bộ ghi. Hãy dựa vào **ngữ nghĩa, vòng đời, quyền truy cập và truy vấn thực tế**.

## 5. Quan hệ một–nhiều (1:N): một khách có nhiều đơn

Giả sử:

- Một khách có thể chưa đặt đơn hoặc đặt nhiều đơn.
- Mỗi đơn phải thuộc **một khách xác định**.
- Đơn lịch sử cần giữ liên hệ với người đã đặt.

Trong mô hình quan hệ, cách thông dụng là đặt **khóa ngoại ở phía N** — tức bảng `orders`.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);
```

Ở đây:

- `orders.customer_id` là `FOREIGN KEY` trỏ tới `customers.customer_id`.
- `NOT NULL` yêu cầu mỗi đơn có một khách.
- Không đặt `UNIQUE` trên `orders.customer_id`, nên nhiều đơn có thể cùng tham chiếu một khách.
- `ON DELETE RESTRICT` ngăn xóa khách khi còn đơn tham chiếu trong ví dụ. Đây là lựa chọn để bảo vệ lịch sử đơn; chính sách xóa/ẩn danh thực tế cần được thiết kế riêng.

### 5.1. Vì sao đặt FK ở phía nhiều?

Mỗi đơn chỉ cần lưu **một `customer_id`**, còn một khách có thể được **nhiều hàng đơn** cùng tham chiếu. Không cần lưu danh sách `order_ids` kiểu chuỗi trong một ô `customers`.

Thiết kế sau nên tránh:

```text
customers
customer_id | order_ids
1           | "101,102,103"
```

Một danh sách ID nằm trong chuỗi làm khó:

- Kiểm tra **khóa ngoại** cho từng phần tử.
- Thêm/xóa đúng một quan hệ mà không sửa toàn bộ chuỗi.
- Tìm đơn theo khách, thống kê, nối dữ liệu.
- Kiểm soát cập nhật đồng thời.
- Chuẩn hóa và tính nhất quán khi đơn bị đổi trạng thái.

Trong mô hình bảng, nhiều hàng `orders` cùng mang `customer_id` là biểu diễn trực tiếp và dễ ràng buộc hơn.

### 5.2. Sự khác nhau giữa `0..N` và `1..N`

`NOT NULL` trên `orders.customer_id` chỉ bảo vệ rằng **mỗi Order có một Customer**. Nó **không buộc mọi Customer phải có ít nhất một Order**. Người vừa đăng ký có thể chưa mua hàng, đó là `Customer → Order = 0..N`.

Nếu bài toán yêu cầu “mỗi hợp đồng đã kích hoạt phải có ít nhất một dòng phụ lục”, đó là ràng buộc **tối thiểu ở phía cha**; cần quy trình tạo hoặc chốt giao dịch, kiểm tra ràng buộc khi đổi trạng thái, hoặc cơ chế nâng cao tùy DBMS. Chỉ thêm `NOT NULL` ở FK phía con **không giải quyết được** quy tắc này.

## 6. Quan hệ nhiều–nhiều (N:M): đơn hàng và sản phẩm

Giả sử `Order O101` chứa cả bàn phím và chuột; cùng sản phẩm chuột cũng xuất hiện trong `Order O102`. Vì vậy:

- Một đơn có thể có **nhiều sản phẩm**.
- Một sản phẩm có thể xuất hiện trong **nhiều đơn**.

Không thể biểu diễn đúng bằng cách chỉ thêm `product_id` vào bảng `orders` nếu mỗi đơn được phép có nhiều sản phẩm. Tương tự, thêm `order_id` vào bảng `products` sẽ chỉ cho sản phẩm tham gia một đơn trong cách hiểu đơn giản.

### 6.1. Phân rã N:M thành hai quan hệ 1:N

Trong cơ sở dữ liệu quan hệ, sử dụng **bảng liên kết** `order_items`:

```mermaid
flowchart LR
    O["Order O101"] --> L1["OrderItem<br/>O101, dòng 1<br/>quantity=1"]
    O --> L2["OrderItem<br/>O101, dòng 2<br/>quantity=2"]
    L1 --> P1["Product P001<br/>Bàn phím"]
    L2 --> P2["Product P002<br/>Chuột"]
    O2["Order O102"] --> L3["OrderItem<br/>O102, dòng 1<br/>quantity=1"]
    L3 --> P2
```

Ta có hai quan hệ:

- `Order (1) → OrderItem (N)`.
- `Product (1) → OrderItem (N)`.

Ghép hai quan hệ này, `Order ↔ Product` là **N:M** về mặt khái niệm.

### 6.2. Bảng liên kết chứa khóa và thuộc tính của quan hệ

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ở đây:

- `PRIMARY KEY(order_id, line_no)` định danh **mỗi dòng trong một đơn**.
- `FOREIGN KEY order_id` và `product_id` bảo đảm các đối tượng được tham chiếu tồn tại.
- `quantity` và `unit_price_vnd` là **thuộc tính của lần sản phẩm xuất hiện trong đơn**, không phải thuộc tính cố định của sản phẩm.
- Một sản phẩm có thể có nhiều dòng ở nhiều đơn khác nhau.
- Cùng sản phẩm có thể xuất hiện ở **nhiều dòng của cùng một đơn** nếu nghiệp vụ cho phép phân tách theo chương trình khuyến mãi, cấu hình, lô hàng hoặc lý do khác.

Nếu quy tắc nghiệp vụ là **mỗi cặp đơn–sản phẩm chỉ được có một dòng**, có thể dùng khóa chính `(order_id, product_id)` hoặc thêm:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_order_product
UNIQUE (order_id, product_id);
```

**Không thêm ràng buộc này nếu cùng sản phẩm được phép xuất hiện nhiều dòng trong một đơn.** Chọn khóa phải bắt đầu từ **“một dòng đơn hàng có nghĩa là gì?”**, không chỉ từ cách viết N:M.

### 6.3. Khi bảng liên kết chỉ chứa hai FK

Một hệ thống khóa học có `students` và `courses`; quan hệ ghi danh có thể dùng bảng:

```sql
CREATE TABLE course_enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

**Đây là ví dụ DDL cấu trúc** giả định đã tồn tại hai bảng `students` và `courses`. Khóa ghép ngăn một học viên được ghi danh lặp trong **cùng một khóa học**. Nhưng nếu một học viên có thể đăng ký lại khóa đó qua nhiều kỳ học, khóa phải xem xét thêm `term_id` hoặc một định danh `enrollment_id`, tùy định nghĩa sự kiện ghi danh.

Một bảng liên kết có thể trưởng thành thành **thực thể kết hợp** (associative entity) có trạng thái, thời gian, số lượng hoặc quy trình riêng. Đó là lý do `OrderItem` đáng được coi là một thực thể thực sự, không chỉ là “bảng phụ kỹ thuật”.

## 7. Bảng quyết định 1:1, 1:N và N:M

| Tiêu chí | 1:1 | 1:N | N:M |
|---|---|---|---|
| Phát biểu ví dụ | Một khách tối đa một profile | Một khách nhiều đơn | Nhiều đơn chứa nhiều sản phẩm |
| Bảng triển khai phổ biến | Bảng con dùng PK đồng thời là FK, hoặc FK `UNIQUE` | FK nằm ở bảng phía N | Bảng liên kết có hai FK |
| Bảo vệ số liên kết tối đa | `PRIMARY KEY` hoặc `UNIQUE` trên FK ở phía con | Mỗi hàng con có một FK đơn trị | Mỗi hàng liên kết trỏ tới một thực thể mỗi phía |
| Bảo vệ đối tượng đích tồn tại | `FOREIGN KEY` | `FOREIGN KEY` | Hai hoặc nhiều `FOREIGN KEY` |
| Tính tùy chọn | Cần xem mỗi phía có 0 hay 1 | Cha có thể không có con; con có thể có/không có cha tùy `NULL` | Một phía có thể chưa có liên kết nào |
| Thuộc tính của quan hệ | Có thể đặt trong bảng con | Thường đặt ở bảng phía N | Đặt trong bảng liên kết |
| Truy vấn SQL điển hình | `LEFT JOIN` | `JOIN`/`LEFT JOIN` | `JOIN` qua bảng liên kết |

**Công thức ghi nhớ:** một phía **tối đa một** thì có thể bảo vệ bằng một khóa/unique tương ứng; một phía **nhiều** thường biểu diễn bằng nhiều hàng mang FK; nếu **cả hai phía đều nhiều**, cần một quan hệ liên kết riêng trong mô hình bảng.

## 8. Lược đồ PostgreSQL hoàn chỉnh cho ví dụ cửa hàng

Các đoạn DDL trên minh họa riêng từng ý. **Để thực hành trọn bộ trên một database thử nghiệm rỗng**, dùng bộ lược đồ dưới đây thay vì chạy lặp lại các đoạn `CREATE TABLE` ở các phần trước.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT
);

CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ở đây:

- `customers → customer_profiles` là 1:1 tùy chọn.
- `customers → orders` là 1:N.
- `orders → products` là N:M thông qua `order_items`.
- `order_items` chứa giá đã chốt, độc lập với `products.current_price_vnd`.
- Dòng đơn chỉ được tạo khi tồn tại đơn và sản phẩm tương ứng.

### 8.1. Tạo dữ liệu mẫu có mã ổn định

```sql
INSERT INTO customers (customer_code, full_name, email)
VALUES
    ('C001', 'Lan', 'lan@example.test'),
    ('C002', 'Minh', 'minh@example.test'),
    ('C003', 'Hoa', NULL);

INSERT INTO customer_profiles (customer_id, preferred_language)
SELECT customer_id, 'vi'
FROM customers
WHERE customer_code = 'C001';

INSERT INTO products (sku, product_name, current_price_vnd)
VALUES
    ('P001', 'Bàn phím', 450000),
    ('P002', 'Chuột', 250000),
    ('P003', 'Lót chuột', 150000),
    ('P004', 'Màn hình', 3000000);

INSERT INTO orders (order_code, customer_id, status)
SELECT v.order_code, c.customer_id, v.status
FROM (
    VALUES
        ('O101', 'C001', 'confirmed'),
        ('O102', 'C001', 'confirmed'),
        ('O103', 'C002', 'created')
) AS v(order_code, customer_code, status)
JOIN customers AS c
    ON c.customer_code = v.customer_code;

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price_vnd)
SELECT
    o.order_id,
    v.line_no,
    p.product_id,
    v.quantity,
    v.unit_price_vnd
FROM (
    VALUES
        ('O101', 1, 'P001', 1, 450000::NUMERIC),
        ('O101', 2, 'P002', 2, 250000::NUMERIC),
        ('O102', 1, 'P003', 1, 150000::NUMERIC),
        ('O103', 1, 'P002', 1, 250000::NUMERIC)
) AS v(order_code, line_no, sku, quantity, unit_price_vnd)
JOIN orders AS o ON o.order_code = v.order_code
JOIN products AS p ON p.sku = v.sku;
```

Bộ mẫu tạo:

- **3 khách hàng**: Lan, Minh và Hoa.
- **1 hồ sơ** cho Lan; Minh và Hoa chưa có hồ sơ.
- **3 đơn**: Lan có 2 đơn, Minh có 1 đơn, Hoa chưa có đơn.
- **4 sản phẩm**, trong đó `P004` chưa xuất hiện ở đơn nào.
- **4 dòng đơn**: `O101` có 2 dòng, `O102` và `O103` mỗi đơn có 1 dòng.

Sơ đồ kết nối cụ thể:

```text
Lan (C001) ---- Profile (có)
    |
    +-- Order O101 --+-- (dòng 1: 1) --> Bàn phím P001
    |                +-- (dòng 2: 2) --> Chuột P002
    |
    +-- Order O102 ----- (dòng 1: 1) --> Lót chuột P003

Minh (C002) -- Order O103 -- (dòng 1: 1) --> Chuột P002
Hoa  (C003) -- (chưa có đơn)
Màn hình P004 -- (chưa có dòng đơn tham chiếu)
```

Dòng `Lan – Profile` chỉ minh họa việc Lan đã có một hồ sơ; nó **không có nghĩa mọi khách bắt buộc phải có profile**. Theo luật dữ liệu, đây là quan hệ **0..1 profile cho mỗi khách**.

## 9. Truy vấn quan hệ 1:1: hiển thị cả khách chưa có hồ sơ

Muốn liệt kê **mọi khách**, kèm ngôn ngữ ưu tiên nếu có:

```sql
SELECT
    c.customer_code,
    c.full_name,
    cp.preferred_language
FROM customers AS c
LEFT JOIN customer_profiles AS cp
    ON cp.customer_id = c.customer_id
ORDER BY c.customer_code;
```

Kết quả:

| customer_code | full_name | preferred_language |
|---|---|---|
| `C001` | Lan | `vi` |
| `C002` | Minh | `NULL` |
| `C003` | Hoa | `NULL` |

`LEFT JOIN` giữ mọi hàng phía `customers`; nếu không có `customer_profiles` tương ứng, các cột từ bảng phải là `NULL`.

Nếu đổi thành `INNER JOIN`, Minh và Hoa **không xuất hiện**. Đó không phải lỗi của SQL mà là **sự khác nhau về ý định truy vấn**: “mọi khách” so với “những khách đã có hồ sơ”.

### 9.1. Tìm khách chưa có hồ sơ

```sql
SELECT c.customer_code, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_profiles AS cp
    WHERE cp.customer_id = c.customer_id
)
ORDER BY c.customer_code;
```

Kết quả: `C002` (Minh) và `C003` (Hoa). Dùng `NOT EXISTS` diễn đạt rõ **không có quan hệ**; không cần gán một hồ sơ giả cho khách chưa hoàn thành.

## 10. Truy vấn quan hệ 1:N: khách hàng và danh sách đơn

### 10.1. Lấy các đơn của một khách

```sql
SELECT
    c.customer_code,
    o.order_code,
    o.status
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_code = 'C001'
ORDER BY o.order_code;
```

Kết quả:

| customer_code | order_code | status |
|---|---|---|
| `C001` | `O101` | confirmed |
| `C001` | `O102` | confirmed |

Có **hai hàng kết quả** vì một khách có hai đơn. `JOIN` không “tạo trùng khách” theo nghĩa làm hỏng bảng `customers`; nó trả mỗi **cặp liên kết** thỏa điều kiện.

### 10.2. Đếm đơn mà không làm mất khách chưa mua

```sql
SELECT
    c.customer_code,
    c.full_name,
    COUNT(o.order_id) AS number_of_orders
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_code, c.full_name
ORDER BY c.customer_code;
```

Kết quả:

| customer_code | full_name | number_of_orders |
|---|---|---:|
| `C001` | Lan | 2 |
| `C002` | Minh | 1 |
| `C003` | Hoa | 0 |

**Bẫy thường gặp:** Dùng `COUNT(*)` sau `LEFT JOIN` sẽ trả về **1** cho khách Hoa vì SQL vẫn sinh ra một hàng kết quả có phần bảng phải `NULL`. Muốn đếm số **đơn thật**, dùng `COUNT(o.order_id)` vì khóa chính của đơn chỉ không `NULL` khi tìm thấy hàng tương ứng.

### 10.3. Mỗi đơn có đúng một khách không?

`orders.customer_id BIGINT NOT NULL REFERENCES customers(customer_id)` bảo đảm mỗi đơn tham chiếu một khách tồn tại (giả định ràng buộc đang được thực thi và dữ liệu hợp lệ). Mỗi hàng `orders` chỉ có **một giá trị** `customer_id` nên mỗi đơn không thể tham chiếu đồng thời hai khách qua chính cột đó.

Nếu hệ thống cần **đồng chủ đơn**, **người thanh toán**, **người nhận**, đó là các vai trò nghiệp vụ khác nhau. Không tự biến `orders.customer_id` thành chuỗi nhiều ID; hãy xác định quan hệ riêng, hoặc dùng bảng liên kết mang vai trò khi yêu cầu thực sự là nhiều khách cùng tham gia một đơn.

## 11. Truy vấn N:M: đi từ đơn sang sản phẩm và ngược lại

### 11.1. Sản phẩm của một đơn

```sql
SELECT
    o.order_code,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.order_code = 'O101'
ORDER BY oi.line_no;
```

| order_code | line_no | sku | product_name | quantity | unit_price_vnd | line_total_vnd |
|---|---:|---|---|---:|---:|---:|
| `O101` | 1 | `P001` | Bàn phím | 1 | 450000 | 450000 |
| `O101` | 2 | `P002` | Chuột | 2 | 250000 | 500000 |

Tổng các dòng của `O101` là `950000` VND. `current_price_vnd` của `products` không nên dùng để tính lại một đơn lịch sử nếu giá bán đã được chốt ở `order_items.unit_price_vnd`.

### 11.2. Các đơn từng có sản phẩm P002

```sql
SELECT
    p.sku,
    o.order_code,
    oi.quantity
FROM products AS p
JOIN order_items AS oi ON oi.product_id = p.product_id
JOIN orders AS o ON o.order_id = oi.order_id
WHERE p.sku = 'P002'
ORDER BY o.order_code;
```

Kết quả có `O101` (2 chuột) và `O103` (1 chuột). Đó chính là mặt “nhiều đơn” của một sản phẩm trong quan hệ N:M.

### 11.3. Các sản phẩm mà khách Lan từng mua

```sql
SELECT DISTINCT
    p.sku,
    p.product_name
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE c.customer_code = 'C001'
ORDER BY p.sku;
```

Kết quả: `P001`, `P002`, `P003`. `DISTINCT` trả **mỗi sản phẩm một lần**, kể cả nếu về sau Lan mua lại cùng sản phẩm qua nhiều đơn. Nếu câu hỏi là **số lần mua hoặc số lượng**, không được vô tình dùng `DISTINCT` làm mất thông tin giao dịch.

### 11.4. Tổng tiền đơn mà không nhân đôi khi JOIN

```sql
SELECT
    o.order_code,
    COALESCE(SUM(oi.quantity * oi.unit_price_vnd), 0) AS item_total_vnd
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.order_code
ORDER BY o.order_code;
```

Kết quả theo dữ liệu mẫu: `O101 = 950000`, `O102 = 150000`, `O103 = 250000`.

**Bẫy quan trọng:** Khi nối cùng lúc hai quan hệ 1:N (ví dụ `orders → order_items` và `orders → payment_attempts`), mỗi dòng hàng có thể bị **nhân** với nhiều lần thanh toán. Lúc đó `SUM(quantity * unit_price)` có thể lớn sai. Cần **tổng hợp riêng theo `order_id`** ở từng bảng con rồi mới nối về bảng `orders`, hoặc dùng chiến lược truy vấn khác không nhân bản các hàng đầu vào của phép tổng hợp.

## 12. Optionality và tính toàn vẹn: cơ chế nào thực thi được?

Hãy đọc bảng sau bằng câu hỏi “cơ sở dữ liệu **thực sự** bảo đảm được điều gì?”.

| Quy tắc nghiệp vụ | Ràng buộc thường dùng | Điều bảo đảm |
|---|---|---|
| Mỗi hồ sơ thuộc đúng một khách | `customer_profiles.customer_id NOT NULL` + FK | Không có hồ sơ mồ côi |
| Mỗi khách tối đa một hồ sơ | `PRIMARY KEY` hoặc `UNIQUE` trên `customer_profiles.customer_id` | Không thể tạo hai hồ sơ cùng khách |
| Mỗi đơn thuộc đúng một khách | `orders.customer_id NOT NULL REFERENCES customers` | Không có đơn không thuộc khách hợp lệ |
| Mỗi khách có thể có nhiều đơn | **Không** `UNIQUE` trên `orders.customer_id` | Không cấm nhiều đơn dùng chung khách |
| Mỗi dòng thuộc một đơn và một sản phẩm | Hai FK `NOT NULL` | Không có dòng tham chiếu đối tượng không tồn tại |
| Mỗi đơn không trùng số dòng | `PRIMARY KEY(order_id, line_no)` | Không có hai dòng cùng `line_no` trong một đơn |
| Mỗi đơn **đã xác nhận** phải có ≥1 dòng | **Không đủ** nếu chỉ dùng FK/PK/UNIQUE đơn giản | Cần quy trình/ràng buộc bổ sung khi chuyển trạng thái |

### 12.1. Vì sao tối thiểu một con khó hơn tối đa một con?

Ràng buộc FK trên bảng con trả lời: “Nếu **có** một OrderItem, nó có trỏ tới một Order thật không?”. Nhưng nó không buộc **mỗi Order phải có OrderItem**. Bảng `orders` có thể chứa đơn mới tạo với 0 dòng mà không vi phạm FK ở bảng `order_items`.

Muốn buộc “đơn **đã xác nhận** có ít nhất một dòng”, một quy trình thường là:

1. Tạo đơn ở trạng thái `created`.
2. Thêm các dòng hàng trong cùng giao dịch hoặc trước thời điểm xác nhận, theo thiết kế.
3. Khi xác nhận, kiểm tra có ít nhất một dòng hợp lệ và những quy tắc giá/tồn kho bắt buộc.
4. Chuyển trạng thái sang `confirmed` trong giao dịch với cách khóa/mức cô lập thích hợp để tránh xung đột đồng thời.

Có thể dùng trigger/ràng buộc trì hoãn hoặc thiết kế schema khác để enforce ở DB; cách làm phụ thuộc DBMS và phạm vi giao dịch. **Một lệnh `CHECK` trên dòng của bảng `orders` thông thường không thể kiểm tra tùy ý số hàng trong `order_items`**.

### 12.2. Tùy chọn ở phía con khác tùy chọn ở phía cha

Nếu `orders.customer_id` cho phép `NULL`, đó là **Order có thể không gắn Customer** (0..1 ở phía khách đối với từng đơn). Còn nếu một Customer không có Order, đó là **phía Customer có 0 con**. Hai tình huống độc lập:

- `orders.customer_id NOT NULL` đảm bảo không có đơn thiếu khách.
- Không có cách đơn giản nào để buộc ngay khi tạo `Customer` rằng đã có đơn, và trong cửa hàng thường cũng **không nên yêu cầu** như vậy.

## 13. Khóa, tính duy nhất và danh tính quan hệ

### 13.1. Khóa chính định danh bản ghi, khóa ngoại biểu diễn liên kết

`PRIMARY KEY` trả lời “hàng này là hàng nào?”. `FOREIGN KEY` trả lời “hàng này liên quan tới hàng nào?”. `UNIQUE` bổ sung ràng buộc “không được có hai hàng với cùng bộ thuộc tính này”, giúp giới hạn quan hệ từ N thành tối đa 1 khi đặt trên FK phù hợp.

Ví dụ `customer_profiles.customer_id` vừa là FK vừa có `UNIQUE`, nên mỗi khách có tối đa một profile. `orders.customer_id` là FK nhưng **không có UNIQUE**, nên mỗi khách có thể có nhiều đơn.

### 13.2. Khóa ghép có cần thiết cho bảng liên kết?

Nếu bảng liên kết **chỉ biểu diễn một lần kết nối** giữa hai đối tượng, `PRIMARY KEY(left_id, right_id)` thường dễ hiểu.

Nếu quan hệ có **nhiều sự kiện giữa cùng hai đối tượng** thì một cặp FK có thể không đủ. Ví dụ khách có thể đặt lại cùng một sản phẩm qua nhiều đơn; `UNIQUE(customer_id, product_id)` trên lịch sử mua sẽ sai. Ngay trong một đơn, nếu nhiều dòng cùng sản phẩm hợp lệ thì khóa cần `line_no` hoặc `order_item_id`.

Một surrogate key (ví dụ `order_item_id BIGINT`) có thể hỗ trợ tham chiếu dòng hàng từ bảng giao nhận/trả hàng. Khi đó vẫn nên có **ràng buộc nghiệp vụ riêng**, ví dụ `UNIQUE(order_id, line_no)` để ngăn hai dòng trùng số trong một đơn. Có surrogate ID **không làm cho các bất biến nghiệp vụ tự xuất hiện**.

### 13.3. Nên lưu ID hay mã nghiệp vụ ở FK?

Một sản phẩm có `product_id` bất biến và `sku` có thể thay đổi theo chính sách. Dùng FK `product_id` thường an toàn hơn đối với lịch sử đơn. Nếu FK tham chiếu SKU và SKU được tái sử dụng hoặc đổi, quá trình thay đổi có thể làm ảnh hưởng nhiều bản ghi lịch sử.

Khóa nghiệp vụ vẫn có thể dùng `UNIQUE` để tra cứu và kiểm tra trùng, trong khi các liên kết tồn tại lâu dài dùng ID ổn định.

## 14. Xóa và cập nhật: `CASCADE`, `RESTRICT`, `SET NULL`

Quan hệ không chỉ quyết định cách truy vấn mà còn quyết định điều gì xảy ra khi một đối tượng bị xóa.

| Hành vi FK | Ý nghĩa khi xóa hàng cha | Khi nào cân nhắc |
|---|---|---|
| `ON DELETE RESTRICT` / `NO ACTION` | Ngăn xóa cha nếu còn tham chiếu, với khác biệt thời điểm kiểm tra tùy khai báo | Đơn hàng và giao dịch cần giữ lịch sử |
| `ON DELETE CASCADE` | Tự xóa các hàng con tham chiếu | Hồ sơ phụ thuộc hoàn toàn vào cha và được phép xóa cùng cha |
| `ON DELETE SET NULL` | Đặt FK ở hàng con thành `NULL` | Quan hệ thật sự có thể thiếu và cột FK cho phép `NULL` |
| `ON DELETE SET DEFAULT` | Đặt FK về giá trị mặc định | Chỉ phù hợp khi default có nghĩa và vẫn thỏa FK |

Trong bài:

- `customer_profiles.customer_id ON DELETE CASCADE` vì profile tùy chọn không có vòng đời độc lập với khách trong mô hình minh họa.
- `orders.customer_id ON DELETE RESTRICT` để tránh mất lịch sử đặt hàng do xóa khách.
- `order_items.order_id ON DELETE RESTRICT` và `order_items.product_id ON DELETE RESTRICT` nhằm giữ tính toàn vẹn dòng đơn.

**Không có quy tắc “1:N thì luôn CASCADE”.** Chính sách xóa phụ thuộc dữ liệu có phải lịch sử giao dịch, chứng từ, dữ liệu cá nhân hay có thời hạn lưu giữ không. Trong vận hành thực, nhiều hệ thống dùng trạng thái ngừng hoạt động hoặc ẩn danh thay vì xóa vật lý tùy tiện.

`SET NULL` sẽ mâu thuẫn với `NOT NULL` nếu không điều chỉnh schema; chọn hành vi FK phải nhất quán với lực lượng tối thiểu của quan hệ.

## 15. Giao dịch và truy cập đồng thời có thể làm quan hệ sai như thế nào?

### 15.1. Hai yêu cầu cùng tạo hồ sơ 1:1

Hai request cùng nhìn thấy Lan chưa có profile. Nếu cả hai chạy `SELECT` rồi `INSERT`, việc kiểm tra trước tại ứng dụng không bảo đảm chỉ một request thành công.

Với `customer_profiles.customer_id PRIMARY KEY`, cơ sở dữ liệu sẽ ngăn hai profile cùng khách được commit. Một request có thể nhận lỗi trùng khóa, ứng dụng cần xử lý phù hợp.

```sql
INSERT INTO customer_profiles
    (customer_id, preferred_language)
SELECT customer_id, 'vi'
FROM customers
WHERE customer_code = 'C001'
ON CONFLICT (customer_id) DO NOTHING;
```

Trong ví dụ này, `DO NOTHING` chỉ hợp lý nếu thao tác “tạo nếu chưa có” đúng với nghiệp vụ. Nếu hai request gửi **hai profile khác nhau**, cần quy định rõ nên báo xung đột, cập nhật có điều kiện hay chọn một giá trị — không âm thầm bỏ qua dữ liệu quan trọng.

### 15.2. Hai người cùng thêm dòng với `line_no = MAX(line_no)+1`

Nếu ứng dụng tự chọn `line_no` tiếp theo bằng `SELECT MAX(line_no)+1`, hai giao dịch có thể tính cùng một số dòng. Khóa chính ghép bảo đảm **không có hai dòng trùng được commit**, nhưng một request có thể thất bại và cần retry.

Tùy thiết kế, có thể:

- Khóa hàng `orders` trong transaction khi phân bổ `line_no`.
- Dùng định danh dòng sinh từ sequence/surrogate key và một thứ tự được kiểm soát riêng.
- Dùng cơ chế retry có giới hạn trên lỗi tranh chấp phù hợp.
- Thiết kế thao tác thêm dòng idempotent nếu client có thể gửi lại.

**Ràng buộc bảo vệ dữ liệu; giao dịch và logic ứng dụng điều phối quy trình** để các thao tác thành công/thất bại đúng ý nghĩa.

### 15.3. Chốt đơn với ít nhất một dòng

Nếu một transaction đang xác nhận đơn trong khi transaction khác có thể xóa dòng cuối cùng, một truy vấn `EXISTS` riêng lẻ trước khi cập nhật trạng thái chưa đủ trong mọi mức cô lập. Cần quy ước khóa/mức cô lập và kiểm tra trong transaction để giữ bất biến “đơn confirmed có ít nhất một dòng”.

Trình tự kiểm soát thường gắn cả **giá, tồn kho, thanh toán và trạng thái đơn** trong các giao dịch phù hợp, không thể giải quyết chỉ bằng định nghĩa 1:N.

## 16. Chỉ mục và hiệu năng truy vấn theo quan hệ

PK và `UNIQUE` trong PostgreSQL tạo chỉ mục để thực thi tính duy nhất. `FOREIGN KEY` trên bảng con **không tự tạo chỉ mục riêng** ở phía tham chiếu trong PostgreSQL. Nếu ứng dụng thường truy vấn theo FK, có thể cần chỉ mục:

```sql
CREATE INDEX idx_orders_customer_id
ON orders(customer_id);

CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
```

Đối với `order_items`, PK `(order_id, line_no)` đã có chỉ mục với `order_id` ở đầu, nên truy vấn danh sách dòng theo `order_id` thường có thể tận dụng chỉ mục đó. Tạo thêm `INDEX(order_id)` riêng có thể thừa tùy kế hoạch truy vấn.

| Dạng truy vấn | Đường đi | Chỉ mục cần cân nhắc |
|---|---|---|
| Lấy mọi đơn của khách | Customer → Orders | `orders(customer_id)` |
| Lấy dòng theo đơn | Orders → OrderItems | PK `(order_id, line_no)` |
| Tìm các đơn chứa một sản phẩm | Product → OrderItems → Orders | `order_items(product_id)` |
| Tìm hồ sơ theo khách | Customer → Profile | PK của `customer_profiles(customer_id)` |
| Tìm đơn theo mã | `orders.order_code` | `UNIQUE(order_code)` đã hỗ trợ chỉ mục |

Không phải có FK là DBMS sẽ tự biết mọi đường truy cập đều nhanh. Hãy dùng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường và dữ liệu phù hợp để đánh giá kế hoạch, số bản ghi trung gian và chi phí cập nhật chỉ mục.

### 16.1. Vì sao `JOIN` sai có thể nhân hàng?

Nếu một đơn có 3 dòng và 2 lần thử thanh toán, nối đồng thời cả hai bảng con theo đơn có thể tạo **3 × 2 = 6 hàng** cho đơn đó. Đây là hệ quả của hai quan hệ 1:N, không phải lỗi bản thân `JOIN`.

Để tính tổng dòng đơn và tổng thanh toán, thường **tổng hợp từng bảng con theo `order_id` trước**, sau đó nối các kết quả đã tổng hợp về bảng cha.

## 17. Trường hợp đặc biệt: tự tham chiếu, đa tenant và quan hệ theo thời gian

### 17.1. Quan hệ tự tham chiếu

Một nhân viên có thể có **một quản lý trực tiếp**, còn một người quản lý có **nhiều nhân viên**. Đây là quan hệ 1:N nhưng cả hai đầu đều là `employees`.

```sql
CREATE TABLE employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id),
    CHECK (manager_id IS DISTINCT FROM employee_id)
);
```

`manager_id` cho phép `NULL` đối với người không có quản lý trực tiếp. `CHECK` trên ngăn nhân viên làm quản lý **của chính mình**, nhưng **không ngăn chu trình dài** kiểu A quản lý B, B quản lý C, C quản lý A. Nếu tổ chức yêu cầu cây phân cấp không chu trình, cần kiểm soát bổ sung bằng thuật toán, transaction hoặc cơ chế phù hợp.

### 17.2. Quan hệ đa tenant

Trong hệ thống nhiều doanh nghiệp, một `product_id` có thể duy nhất toàn hệ thống nhưng mỗi liên kết đơn–sản phẩm phải thuộc **đúng tenant**. Chỉ có FK `order_items.product_id → products.product_id` không tự bảo đảm rằng sản phẩm và đơn cùng tenant.

Có thể cân nhắc:

- Cột `tenant_id` trên các bảng liên quan.
- Các ràng buộc `UNIQUE(tenant_id, product_id)`, `UNIQUE(tenant_id, order_id)` để tạo mục tiêu tham chiếu ghép khi phù hợp.
- Khóa ngoại ghép `(tenant_id, product_id)` và `(tenant_id, order_id)` trên bảng dòng hàng.
- Phân quyền theo tenant ở các đường đọc/ghi.

Đây là bài toán **toàn vẹn phạm vi quan hệ và bảo mật**, không chỉ là tính duy nhất của một ID.

### 17.3. Quan hệ theo thời gian và vai trò

Một khách có thể có một địa chỉ giao hàng **mặc định tại thời điểm hiện tại**, nhưng nhiều địa chỉ đã dùng trong quá khứ. Nếu mô hình chỉ viết “Customer 1:1 DefaultAddress” mà bỏ yếu tố thời gian, sẽ khó giải thích dữ liệu lịch sử.

Cần đặt câu hỏi:

- Mỗi khách có tối đa một địa chỉ mặc định **đang có hiệu lực**?
- Hay mỗi khách chỉ có một địa chỉ **trong cả đời tài khoản**?
- Một đơn phải giữ **địa chỉ tại thời điểm đặt** dù khách sửa địa chỉ mặc định sau đó?

Với quan hệ lịch sử, có thể lưu **phiên bản/snapshot**, khoảng hiệu lực và chỉ mục duy nhất có điều kiện cho bản ghi active. Quy tắc “khoảng thời gian không được chồng lấn” phức tạp hơn `UNIQUE` đơn thuần.

## 18. Mô hình ERD và lựa chọn công nghệ lưu trữ

Mối quan hệ 1:1, 1:N, N:M là **quy tắc nghiệp vụ** có thể được thể hiện ở nhiều mô hình lưu trữ:

- **Cơ sở dữ liệu quan hệ:** bảng, PK, FK, `UNIQUE`, bảng liên kết; mạnh về kiểm tra toàn vẹn và SQL `JOIN`.
- **Cơ sở dữ liệu tài liệu:** có thể nhúng một profile vào document khách hoặc nhúng danh sách dòng đơn vào document đơn; cần cân nhắc kích thước document, vòng đời cập nhật và tham chiếu tới sản phẩm độc lập.
- **Cơ sở dữ liệu đồ thị:** thực thể là đỉnh, mối quan hệ là cạnh; một cạnh có thể biểu diễn trực tiếp kết nối, nhưng quy tắc “mỗi khách có tối đa một profile” vẫn cần được enforce theo khả năng engine và logic ứng dụng.
- **Kho dữ liệu phân tích:** có thể lưu quan hệ khóa ngoại ở các bảng chiều/sự kiện hoặc dùng mô hình sao; tính toàn vẹn và lịch sử phụ thuộc quy trình ETL/ELT và cách quản trị warehouse.

Việc N:M được biểu diễn bằng bảng liên kết trong SQL **không có nghĩa phải chọn graph database** cho mọi bài toán liên quan nhiều đối tượng. Quyết định chọn DBMS phải xét dạng truy vấn, khối lượng, mô hình nhất quán, khả năng ràng buộc, chỉ mục và chi phí vận hành.

## 19. Những lỗi mô hình hóa thường gặp

| Thiết kế hoặc nhận định sai | Hệ quả | Cách sửa |
|---|---|---|
| Xác định 1:1 chỉ vì dữ liệu hiện có mỗi khách một đơn | Cấm khách đặt thêm đơn sau này | Xác định cardinality từ **quy tắc nghiệp vụ**, không từ mẫu dữ liệu |
| Đặt `UNIQUE(orders.customer_id)` cho quan hệ khách–đơn | Một khách chỉ tạo được một đơn | Bỏ `UNIQUE`, dùng FK ở bảng phía N |
| 1:1 chỉ có FK mà không có PK/UNIQUE trên FK con | Có thể tạo nhiều profile cho một khách | Shared PK hoặc `UNIQUE` trên FK |
| Gắn `product_id` trực tiếp vào `orders` rồi giả định đơn có nhiều sản phẩm | Mỗi hàng đơn chỉ chứa được một sản phẩm | Dùng bảng `order_items` |
| Lưu danh sách ID dạng `"1,2,3"` trong một cột | Khó kiểm tra FK, truy vấn và cập nhật | Bảng liên kết có FK và khóa rõ ràng |
| Dùng `UNIQUE(order_id, product_id)` khi cho cùng sản phẩm nhiều dòng | Từ chối dữ liệu nghiệp vụ hợp lệ | Chọn khóa theo định nghĩa dòng thực tế |
| Dùng `INNER JOIN` để liệt kê tất cả khách | Mất khách chưa đặt đơn/chưa có profile | `LEFT JOIN` hoặc `NOT EXISTS` theo mục tiêu |
| Dùng `COUNT(*)` sau `LEFT JOIN` để đếm con | Cha không có con vẫn bị đếm 1 | `COUNT(child.primary_key)` |
| Nối hai bảng con 1:N rồi `SUM` trực tiếp | Tổng bị nhân bản | Tổng hợp từng phía trước khi nối |
| Cho rằng `NOT NULL` trên FK con bắt buộc cha có con | Bản ghi cha vẫn có thể không có con | Thiết kế kiểm tra tối thiểu/transaction khi cần |
| Dùng `ON DELETE CASCADE` cho mọi quan hệ | Mất lịch sử đơn hoặc dữ liệu quan trọng | Chính sách xóa theo vòng đời và ràng buộc |
| Tạo FK nhưng bỏ qua tenant | Tham chiếu chéo tenant, rủi ro dữ liệu | FK ghép / xác thực phạm vi / phân quyền |

## 20. Bài tập tự luyện kèm đáp án

### Bài 1 — Phân biệt ba quan hệ

Cho ba yêu cầu: (A) mỗi khách có tối đa một hồ sơ tùy chọn; (B) mỗi khách có thể đặt nhiều đơn; (C) nhiều học viên học nhiều khóa học. Xác định 1:1, 1:N và N:M.

**Đáp án:** A là **1:1**; B là **1:N** từ khách sang đơn; C là **N:M**, thường triển khai qua bảng `enrollments`.

### Bài 2 — Xác định tham gia tối thiểu

Một đơn bắt buộc thuộc một khách, nhưng một khách có thể chưa từng đặt đơn. Viết min..max ở hai phía.

**Đáp án:** Mỗi `Order` có `1..1 Customer`; mỗi `Customer` có `0..N Order`.

### Bài 3 — Chọn vị trí FK

Với `Customer 1:N Order`, nên đặt `customer_id` ở bảng nào? Có nên `UNIQUE` cột ấy không?

**Đáp án:** Đặt `customer_id` ở `orders`; dùng `NOT NULL` + `FOREIGN KEY` nếu mỗi đơn phải có khách; **không** dùng `UNIQUE` vì một khách có thể đặt nhiều đơn.

### Bài 4 — Một–một và dữ liệu chưa có hồ sơ

Bảng `customer_profiles` có `customer_id BIGINT PRIMARY KEY REFERENCES customers(customer_id)`. Nếu khách `C003` chưa có hồ sơ, có vi phạm ràng buộc không?

**Đáp án:** Không. Đó là `0..1` profile cho mỗi khách. Ràng buộc chỉ kiểm soát profile **khi profile tồn tại**.

### Bài 5 — Khóa ghép cho dòng đơn

Một đơn `O101` có các dòng `1` và `2`. Đơn `O102` cũng có dòng `1`. Khóa `(order_id, line_no)` có cho phép dữ liệu đó không?

**Đáp án:** Có. Chỉ không được lặp **cùng cặp** `(order_id, line_no)`. `line_no` được tái sử dụng giữa các đơn.

### Bài 6 — N:M có thuộc tính

Sản phẩm P002 được mua số lượng 2 ở đơn O101 và số lượng 1 ở O103. `quantity` nên nằm ở `products` hay `order_items`?

**Đáp án:** `order_items`, vì đó là lượng của **lần sản phẩm xuất hiện trong một đơn**, không phải thuộc tính cố định của sản phẩm.

### Bài 7 — Vì sao `COUNT(*)` sai?

Sau `LEFT JOIN` khách–đơn, Hoa chưa có đơn nhưng `COUNT(*)` có thể là 1. Tại sao và sửa thế nào?

**Đáp án:** `LEFT JOIN` sinh một hàng với cột đơn là `NULL` để giữ Hoa. Dùng `COUNT(o.order_id)` để chỉ đếm những đơn có thật.

### Bài 8 — Mỗi đơn bắt buộc có dòng hàng

Nếu bảng `order_items` có FK `order_id NOT NULL REFERENCES orders`, một đơn `created` chưa có dòng hàng có được lưu không? Nếu không được xác nhận đơn rỗng, nên kiểm tra ở đâu?

**Đáp án:** Vẫn lưu được; FK trên bảng con không bắt buộc cha phải có con. Khi chuyển đơn sang `confirmed` cần kiểm tra có ít nhất một dòng hợp lệ trong quy trình giao dịch nhất quán hoặc ràng buộc bổ sung.

### Bài 9 — Xóa sản phẩm đang có lịch sử mua

Nếu `order_items.product_id` tham chiếu `products.product_id` và có `ON DELETE CASCADE`, chuyện gì có thể xảy ra khi xóa sản phẩm?

**Đáp án:** Những dòng đơn tham chiếu sản phẩm có thể bị xóa theo, làm mất lịch sử bán. Cần chính sách phù hợp, ví dụ `RESTRICT` và ngừng bán/ẩn sản phẩm thay vì xóa bản ghi giao dịch.

### Bài 10 — Hai quan hệ 1:N cùng được JOIN

Một đơn có 4 dòng hàng và 3 lần thử thanh toán. Nếu JOIN đồng thời `order_items` và `payment_attempts` theo `order_id`, có bao nhiêu hàng kết quả liên quan đơn này trước khi lọc/gom nhóm?

**Đáp án:** Thông thường **12 hàng** (4 × 3) nếu mỗi dòng kết hợp với mỗi lần thanh toán. Khi tổng hợp tiền cần nhóm riêng ở từng bảng con để tránh nhân số liệu.

### Bài 11 — Thêm thuộc tính theo thời gian

Khách có thể có nhiều địa chỉ từng dùng, nhưng chỉ một địa chỉ giao mặc định **đang hoạt động**. Đây có phải 1:1 cố định toàn bộ lịch sử không?

**Đáp án:** Không. Quan hệ cần mô tả **thời gian/trạng thái có hiệu lực**. Có thể lưu nhiều địa chỉ lịch sử và ràng buộc tối đa một địa chỉ active theo khách; đơn hàng nên giữ snapshot địa chỉ đã chốt.

### Bài 12 — Đọc truy vấn N:M

Vì sao truy vấn khách mua sản phẩm cần `customers JOIN orders JOIN order_items JOIN products` thay vì chỉ `customers JOIN products`?

**Đáp án:** Dữ liệu quan hệ đi qua **đơn hàng và dòng hàng**; đó là đường liên kết có ý nghĩa “khách đã đặt sản phẩm”. Hai bảng khách và sản phẩm không có FK trực tiếp trong mô hình minh họa.

## 21. Checklist thiết kế quan hệ trước khi tạo bảng

Với mỗi cặp thực thể, hãy xác nhận:

1. **Tên quan hệ có rõ nghĩa nghiệp vụ không?** Ví dụ “đặt”, “chứa”, “được gán”, “theo dõi”.
2. **Mỗi A liên kết tối thiểu/tối đa bao nhiêu B?** Chốt `0..1`, `1..1`, `0..N` hoặc `1..N`.
3. **Mỗi B liên kết tối thiểu/tối đa bao nhiêu A?** Đừng chỉ ghi một chiều.
4. **Quan hệ có thuộc tính riêng không?** Nếu có, cân nhắc thực thể liên kết.
5. **FK đặt ở đâu?** Với 1:N, thường ở phía N; với N:M cần bảng liên kết.
6. **PK/UNIQUE nào thực thi giới hạn tối đa?** Một khách tối đa một profile, một dòng duy nhất theo số thứ tự, v.v.
7. **`NULL` được phép không?** Nó thay đổi việc một bản ghi con có thể không có cha.
8. **Có quy tắc bắt buộc cha phải có ít nhất một con không?** Cần cơ chế bổ sung, không chỉ FK.
9. **Hành vi xóa/cập nhật có bảo vệ lịch sử không?** Chọn `RESTRICT`/`CASCADE`/`SET NULL` phù hợp.
10. **Quan hệ có phụ thuộc trạng thái, tenant hoặc thời gian không?** Tránh áp một quy tắc duy nhất lên mọi giai đoạn.
11. **Ứng dụng có truy vấn từ phía nào nhiều nhất?** Chọn chỉ mục cho FK và đường JOIN.
12. **Có tình huống ghi đồng thời không?** PK/UNIQUE/FK và transaction có phối hợp để giữ bất biến không?
13. **Nếu tích hợp với NoSQL hoặc kho phân tích, ngữ nghĩa và khóa có được giữ không?**
14. **Có dữ liệu thử bao gồm trường hợp không liên kết không?** Ví dụ khách chưa mua, sản phẩm chưa bán, đơn nhiều dòng.

## 22. Ghi nhớ cốt lõi

**1:1, 1:N và N:M** nói về **số liên kết tối đa** giữa các thực thể. Thiết kế tốt còn phải mô tả **số liên kết tối thiểu**: được phép không có hay bắt buộc ít nhất một.

Trong mô hình quan hệ:

- **1:1:** thường dùng khóa ngoại có `UNIQUE` hoặc một khóa chính đồng thời là khóa ngoại; điều này bảo vệ **tối đa một** ở phía liên quan.
- **1:N:** thường đặt khóa ngoại ở **phía N**, không đặt `UNIQUE` lên FK nếu thật sự cho phép nhiều con cùng cha.
- **N:M:** sử dụng **bảng liên kết** có hai FK; bảng này có thể mang thuộc tính riêng của mối liên hệ, ví dụ `quantity` và `unit_price_vnd` của dòng đơn.

`NOT NULL`, `PRIMARY KEY`, `UNIQUE` và `FOREIGN KEY` bảo vệ nhiều bất biến quan trọng, nhưng **không tự đảm bảo mọi quy tắc tối thiểu, lịch sử và giao dịch liên bảng**. Trước khi viết SQL, hãy diễn đạt mối quan hệ bằng câu nghiệp vụ cụ thể và kiểm tra cả hai phía.

Đó là nền tảng để học sâu hơn trong **DATABASE_FUNDAMENTALS** về mô hình quan hệ và phi quan hệ, chuẩn hóa, `JOIN`, ràng buộc toàn vẹn, truy cập đồng thời, chỉ mục và vận hành cơ sở dữ liệu.
