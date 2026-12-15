# Quan hệ giữa các bảng và cách biểu diễn sự kiện nghiệp vụ

## 1. Từ dữ liệu về đối tượng đến dữ liệu về sự việc

Một hệ thống bán hàng cần biết **ai là khách hàng**, **sản phẩm nào được bán**, **đơn hàng nào thuộc về ai** và **điều gì đã xảy ra với đơn hàng theo thời gian**. Bốn câu hỏi này dẫn đến hai nhóm dữ liệu quan trọng:

- **Dữ liệu về thực thể** (*entity*): khách hàng, sản phẩm, đơn hàng. Mỗi thực thể có định danh và thuộc tính.
- **Dữ liệu về sự kiện nghiệp vụ** (*business event*): đặt đơn, xác nhận thanh toán, hoàn tiền, gửi hàng. Một sự kiện ghi nhận một điều **đã xảy ra** tại một thời điểm, gắn với các thực thể liên quan.

Trong chương **Mô hình quan hệ** của học phần **DATABASE_FUNDAMENTALS**, người học sẽ kết nối hai nhóm dữ liệu đó bằng **bảng, khóa chính, khóa ngoại, ràng buộc toàn vẹn và giao dịch**. Đây là nền tảng để xây dựng SQL đúng, xử lý đồng thời, thiết kế chỉ mục và đưa dữ liệu sang hệ thống phân tích.

Mục tiêu sau bài học:

1. Diễn giải quan hệ giữa bảng theo **bội số** (1–1, 1–N, N–N) và **tính bắt buộc/tùy chọn**.
2. Chọn khóa chính, khóa ngoại và bảng liên kết phù hợp với quy tắc nghiệp vụ.
3. Phân biệt **trạng thái hiện tại**, **bản ghi giao dịch** và **sự kiện phát sinh theo thời gian**.
4. Thiết kế bảng sự kiện có định danh, thời điểm, thông tin liên kết và khả năng chống ghi trùng.
5. Viết truy vấn kết hợp bảng, tổng hợp sự kiện và hiểu các giới hạn mà FK hoặc SQL không tự giải quyết.

Ví dụ xuyên suốt là một cửa hàng có khách hàng, sản phẩm, đơn hàng và sự kiện thanh toán/hoàn tiền. Các câu lệnh sử dụng cú pháp **PostgreSQL**; DBMS khác có thể khác về kiểu dữ liệu, cột ID tự sinh và tính năng xử lý xung đột.

## 2. Quan hệ trong mô hình quan hệ là gì?

Trong lý thuyết, **relation** có ý nghĩa toán học là một tập bộ giá trị trên các thuộc tính. Trong ứng dụng SQL, một **bảng** là cách triển khai gần với khái niệm quan hệ; **hàng** biểu diễn một bản ghi, **cột** biểu diễn thuộc tính. Dưới đây, cụm “quan hệ giữa các bảng” chỉ cách **bản ghi của bảng này liên kết với bản ghi của bảng khác**.

Ví dụ:

**Bảng `customers`**

| customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

**Bảng `orders`**

| order_id | customer_id | status |
| ---: | ---: | --- |
| 1001 | 1 | PAID |
| 1002 | 1 | PAID |
| 1003 | 2 | PENDING |

Cột `orders.customer_id` cho biết đơn hàng thuộc khách nào. Không cần lặp lại tên khách trên từng đơn: từ `customer_id = 1`, hệ thống có thể tìm thông tin An trong bảng `customers`.

### 2.1. Khóa chính và khóa ngoại

- **Khóa chính (Primary Key — PK)**: định danh duy nhất mỗi hàng trong một bảng, không được `NULL`. Ví dụ `customers.customer_id` và `orders.order_id`.
- **Khóa ngoại (Foreign Key — FK)**: cột hoặc nhóm cột được ràng buộc để tham chiếu đến khóa hợp lệ ở bảng khác (thường là PK hoặc một khóa duy nhất phù hợp). Ví dụ `orders.customer_id` tham chiếu `customers.customer_id`.
- **Khóa ghép (Composite Key)**: khóa gồm nhiều cột; thường hữu ích trong bảng liên kết hoặc dòng chi tiết.
- **Khóa tự nhiên**: có sẵn ý nghĩa nghiệp vụ, ví dụ mã SKU nếu được quản trị ổn định.
- **Khóa thay thế** (*surrogate key*): định danh kỹ thuật, ví dụ số tự sinh. Nó thường ổn định hơn khi mã nghiệp vụ cần đổi.

FK không có nghĩa hai bảng bắt buộc phải dùng cùng **tên cột**; điều cần là khai báo tham chiếu đến cột đích hợp lệ, với kiểu dữ liệu tương thích.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    placed_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status      TEXT NOT NULL DEFAULT 'PENDING'
                CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

Với lược đồ trên, DBMS từ chối tạo một đơn có `customer_id` không tồn tại; ràng buộc `NOT NULL` yêu cầu mọi đơn đều gắn với một khách. Nhưng **một khách có thể chưa đặt đơn nào**: FK ở bảng `orders` không bắt buộc mỗi khách phải có ít nhất một đơn.

## 3. Ba kiểu quan hệ cơ bản và điều kiện tham gia

Khi đọc yêu cầu nghiệp vụ, cần hỏi hai việc tách biệt:

- **Bội số/cardinality:** Một bản ghi liên kết tối đa với bao nhiêu bản ghi phía kia?
- **Tính tùy chọn/optionality:** Một bản ghi có thể có **0** liên kết hay phải có **ít nhất 1**?

Có thể mô tả bằng khoảng như `0..1`, `1..1`, `0..N` và `1..N`. Số lượng tối thiểu và tối đa là **quy tắc nghiệp vụ**; không phải mọi giới hạn đều được FK kiểm tra tự động.

### 3.1. Một–một (1–1)

Ví dụ mỗi khách hàng có **tối đa một hồ sơ mở rộng**, và một hồ sơ thuộc **đúng một khách**:

```sql
CREATE TABLE customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES customers(customer_id),
    birth_date  DATE,
    bio         TEXT
);
```

Vì `customer_profiles.customer_id` đồng thời là **PK** và **FK**, không thể có hai hồ sơ với cùng một khách. Tuy nhiên, một khách có thể chưa có hồ sơ: từ phía khách là `0..1` hồ sơ; từ phía hồ sơ là `1..1` khách.

Nếu nghiệp vụ quy định **mọi khách bắt buộc có hồ sơ**, cấu trúc này chưa tự bảo đảm được quy tắc tối thiểu đó. Cần quy trình tạo khách và hồ sơ cùng một giao dịch hoặc một cơ chế ràng buộc bổ sung phù hợp.

1–1 hữu ích khi tách dữ liệu nhạy cảm, dữ liệu ít được đọc hoặc dữ liệu có vòng đời riêng. Không nên tách mọi nhóm cột chỉ vì có thể tách.

### 3.2. Một–nhiều (1–N)

Khách và đơn hàng là ví dụ:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        text status
    }
```

Một khách có `0..N` đơn; mỗi đơn có `1..1` khách. Biểu diễn bằng FK ở **phía nhiều**, tức `orders.customer_id`.

Nếu `orders.customer_id` được phép `NULL`, mô hình cho phép đơn không gắn khách, nhưng chỉ nên làm vậy nếu nghiệp vụ có khái niệm đơn khách vãng lai hoặc dữ liệu thiếu hợp lệ. Bỏ `NOT NULL` chỉ để tránh xử lý dữ liệu đầu vào thường làm giảm chất lượng dữ liệu.

### 3.3. Nhiều–nhiều (N–N)

Một đơn có nhiều sản phẩm; một sản phẩm có thể xuất hiện trong nhiều đơn. Trong mô hình quan hệ, cách biểu diễn thông dụng là **bảng liên kết** (*junction/associative table*):

```sql
CREATE TABLE products (
    product_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku               TEXT NOT NULL UNIQUE,
    product_name      TEXT NOT NULL,
    current_price_vnd BIGINT NOT NULL
                       CHECK (current_price_vnd >= 0)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "có"
    ORDERS ||--o{ ORDER_ITEMS : "chứa"
    PRODUCTS ||--o{ ORDER_ITEMS : "xuất hiện trong"
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz placed_at
        text status
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        bigint unit_price_vnd
    }
    PRODUCTS {
        bigint product_id PK
        text sku UK
        bigint current_price_vnd
    }
```

Bảng `order_items` không chỉ “nối hai bảng”. Nó mang **thuộc tính của chính mối quan hệ mua hàng**: số lượng và **đơn giá tại lúc đặt**. Hai thông tin này không thuộc riêng bảng `orders` hay `products`.

Ở đây PK là `(order_id, line_no)`, vì một đơn có thể có nhiều dòng. Thiết kế này **cho phép** cùng một `product_id` xuất hiện trên nhiều dòng của một đơn (chẳng hạn hai chương trình giảm giá khác nhau). Nếu nghiệp vụ yêu cầu mỗi sản phẩm chỉ có một dòng trong mỗi đơn, có thể thêm `UNIQUE(order_id, product_id)`.

**Lưu ý:** FK từ `order_items` sang `orders` bảo đảm “dòng hàng phải thuộc một đơn tồn tại”, **không** bảo đảm “mỗi đơn phải có ít nhất một dòng”. Ràng buộc `1..N` phía dòng hàng cần được thực thi thêm khi xác nhận đơn.

## 4. Từ yêu cầu nghiệp vụ đến quyết định tạo bảng

Giả sử cửa hàng đưa ra các phát biểu:

> “Khách đặt đơn; mỗi đơn có ít nhất một dòng hàng; cùng một sản phẩm có thể xuất hiện trong nhiều đơn; khi cổng thanh toán báo thành công hoặc hoàn tiền, hệ thống phải ghi lại sự kiện, kể cả khi trạng thái đơn đã đổi.”

Phân tích từng phát biểu:

| Phát biểu | Thực thể / sự kiện | Quan hệ cần biểu diễn | Dữ liệu phải giữ |
| --- | --- | --- | --- |
| Khách đặt đơn | `customers`, `orders` | 1 khách → nhiều đơn | `customer_id` ở đơn; thời điểm đặt |
| Đơn có dòng hàng | `orders`, `order_items` | 1 đơn → nhiều dòng | Số dòng, sản phẩm, số lượng, giá chốt |
| Một sản phẩm được mua nhiều lần | `products`, `order_items` | 1 sản phẩm → nhiều dòng | `product_id` ở dòng |
| Thanh toán thành công | `payment_events` | 1 đơn → có thể nhiều sự kiện | ID sự kiện, loại, số tiền, thời điểm |
| Hoàn tiền một phần | `payment_events` | Sự kiện hoàn tiền liên kết đơn và lần thu tiền | Số tiền hoàn, thời điểm hoàn, sự kiện gốc |

Một câu hỏi có thể làm thay đổi thiết kế: **“Đơn có thể thanh toán nhiều lần không?”** Nếu cho phép trả nhiều đợt hoặc thử lại qua các cổng, mô hình “một đơn có đúng một mã thanh toán” có thể không đủ. Thiết kế sự kiện riêng tạo nền tảng linh hoạt hơn.

### 4.1. Phân biệt trạng thái và sự kiện

- **Trạng thái** (*state*) trả lời **“Hiện tại đối tượng đang ở tình trạng gì?”**. Ví dụ `orders.status = 'PAID'`.
- **Sự kiện** (*event*) trả lời **“Điều gì đã xảy ra, khi nào, với đối tượng nào?”**. Ví dụ “Đơn O1001 được thu 285.000 VND lúc 10:00”.
- **Dữ liệu lịch sử/bản chụp** trả lời **“Thực tế tại thời điểm đó là gì?”**. Ví dụ đơn giá đã chốt là 120.000 VND, dù giá hiện tại thành 130.000 VND.

Giả sử đơn O1001 đã thanh toán và sau đó hoàn 45.000 VND. Nếu chỉ lưu `status = 'PAID'` và `total = 285000`, hệ thống không biết **hoàn bao nhiêu**, **hoàn khi nào** và **đã hoàn bao nhiêu lần**. Một bản ghi sự kiện hoàn tiền bổ sung các dữ kiện mà trạng thái cuối cùng không thể tự suy ra.

Một hệ thống có thể giữ **cả hai**: bảng đối tượng với trạng thái hiện tại để đọc nhanh và bảng sự kiện để truy vết. Việc lưu sự kiện nghiệp vụ riêng **không đồng nghĩa** toàn hệ thống bắt buộc theo kiến trúc *event sourcing*; event sourcing là một lựa chọn kiến trúc rộng hơn, trong đó trạng thái có thể được tái dựng từ chuỗi sự kiện theo quy tắc rõ ràng.

## 5. Thiết kế bảng sự kiện nghiệp vụ

Trong ví dụ này, một đơn có thể phát sinh nhiều sự kiện thanh toán hoặc hoàn tiền. Ta tạo bảng `payment_events`:

```sql
CREATE TABLE payment_events (
    payment_event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_event_key TEXT NOT NULL UNIQUE,
    order_id         BIGINT NOT NULL REFERENCES orders(order_id),
    event_type       TEXT NOT NULL
                     CHECK (event_type IN (
                         'PAYMENT_CAPTURED',
                         'PAYMENT_REFUNDED'
                     )),
    amount_vnd       BIGINT NOT NULL CHECK (amount_vnd > 0),
    occurred_at      TIMESTAMPTZ NOT NULL,
    recorded_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    original_payment_event_id BIGINT
        REFERENCES payment_events(payment_event_id),
    CONSTRAINT refund_requires_original_payment
        CHECK (
            (
                event_type = 'PAYMENT_CAPTURED'
                AND original_payment_event_id IS NULL
            )
            OR
            (
                event_type = 'PAYMENT_REFUNDED'
                AND original_payment_event_id IS NOT NULL
            )
        )
);
```

| Trường | Ý nghĩa | Tại sao cần? |
| --- | --- | --- |
| `payment_event_id` | ID nội bộ duy nhất của sự kiện | Phân biệt từng lần phát sinh, kể cả cùng loại |
| `source_event_key` | Mã sự kiện duy nhất từ nguồn tích hợp | Ngăn ghi trùng khi nhận lại cùng một thông báo |
| `order_id` | Đơn hàng chịu tác động | Liên kết sự kiện với thực thể |
| `event_type` | Loại việc đã xảy ra | Không nhầm thu tiền với hoàn tiền |
| `amount_vnd` | Giá trị dương của sự kiện | Lưu lượng tiền cụ thể thay vì chỉ một cờ trạng thái |
| `occurred_at` | Thời điểm sự kiện xảy ra theo nguồn nghiệp vụ | Báo cáo theo thời gian phát sinh |
| `recorded_at` | Thời điểm hệ thống ghi nhận | Phân tích độ trễ nhận sự kiện |
| `original_payment_event_id` | Liên kết sự kiện hoàn với lần thu gốc | Truy vết lý do/dòng tiền gốc |

**Phân biệt hai thời điểm:** một cổng thanh toán phát sinh hoàn tiền lúc 10:00 nhưng hệ thống nhận thông báo lúc 10:05. Khi đó `occurred_at` là 10:00, `recorded_at` là 10:05. Chọn trường nào cho báo cáo phải dựa vào định nghĩa nghiệp vụ; tuyệt đối không tự coi chúng luôn giống nhau.

**Giới hạn của ràng buộc mẫu:** FK tự tham chiếu kiểm tra rằng sự kiện gốc **tồn tại**; nó **chưa** bảo đảm sự kiện gốc thuộc cùng đơn, có loại `PAYMENT_CAPTURED` hoặc tổng tiền hoàn không vượt số tiền đã thu. Đó là các quy tắc liên hàng cần logic nghiệp vụ và thao tác giao dịch phù hợp, hoặc cơ chế kiểm soát bổ sung ở DBMS.

Ngoài ra, `source_event_key` cần có phạm vi duy nhất rõ ràng. Nếu nhiều nhà cung cấp có thể phát hành cùng mã, cần thêm tên nhà cung cấp vào khóa hoặc dùng `UNIQUE(provider, external_event_id)` để tránh xung đột sai.

### 5.1. Bản ghi sự kiện là một sự thật lịch sử

Với các sự kiện như “đã thu 285.000 VND” hay “đã hoàn 45.000 VND”, cách tiếp cận thường tốt là **giữ lịch sử ghi nhận**, sau đó thêm sự kiện điều chỉnh khi có sai sót, thay vì sửa mất dấu vết đã công bố. Điều này hỗ trợ đối soát, kiểm toán và truy cứu vấn đề.

Tuy nhiên, “bảng sự kiện chỉ thêm” là **quy tắc thiết kế và phân quyền**, không phải đặc tính tự sinh ra chỉ từ tên bảng. Nếu tài khoản ứng dụng có quyền `UPDATE`/`DELETE` tùy ý, dữ liệu vẫn có thể bị sửa/xóa. Khi có yêu cầu kiểm toán nghiêm ngặt, cần chính sách quyền, nhật ký, lưu trữ phù hợp và cơ chế xử lý dữ liệu nhạy cảm theo quy định.

## 6. Ví dụ dữ liệu hoàn chỉnh: từ đặt hàng đến hoàn tiền

Giả sử các bản ghi đã có như sau. ID và thời gian là **dữ liệu minh họa**, không phải giá trị tự sinh cố định của mọi lần chạy.

**Khách và sản phẩm:**

| customers.customer_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |

| products.product_id | product_name | current_price_vnd |
| ---: | --- | ---: |
| 10 | Bình giữ nhiệt | 130000 |
| 20 | Sổ tay | 45000 |

**Đơn hàng:**

| orders.order_id | customer_id | placed_at (giờ Việt Nam) | status |
| ---: | ---: | --- | --- |
| 1001 | 1 | 01/12/2026 09:30 | PAID |
| 1002 | 1 | 01/12/2026 11:30 | PAID |
| 1003 | 2 | 01/12/2026 13:00 | PENDING |

**Dòng hàng:**

| order_id | line_no | product_id | quantity | unit_price_vnd | Thành tiền |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 | 120000 | 240000 |
| 1001 | 2 | 20 | 1 | 45000 | 45000 |
| 1002 | 1 | 20 | 3 | 45000 | 135000 |
| 1003 | 1 | 10 | 1 | 130000 | 130000 |

**Sự kiện thanh toán/hoàn tiền:**

| ID sự kiện | Đơn | event_type | amount_vnd | occurred_at (giờ Việt Nam) | Sự kiện gốc |
| ---: | ---: | --- | ---: | --- | --- |
| 501 | 1001 | PAYMENT_CAPTURED | 285000 | 01/12/2026 10:00 | — |
| 502 | 1002 | PAYMENT_CAPTURED | 135000 | 01/12/2026 12:00 | — |
| 503 | 1001 | PAYMENT_REFUNDED | 45000 | 02/12/2026 11:00 | 501 |

Đây là mô hình tình huống **một lần thu tiền cho mỗi đơn** để tính toán dễ theo dõi; lược đồ sự kiện vẫn có thể biểu diễn nhiều lần thu/hoàn nếu nghiệp vụ cho phép và có kiểm tra phù hợp.

Từ các bảng có thể rút ra:

1. **Quan hệ 1–N:** khách An có hai đơn 1001 và 1002.
2. **Quan hệ N–N:** sản phẩm Sổ tay nằm trong hai đơn thông qua bảng `order_items`.
3. **Thông tin lịch sử:** đơn 1001 mua Bình giữ nhiệt giá 120.000 VND, dù `products.current_price_vnd` hiện là 130.000 VND.
4. **Sự kiện:** ngày 01/12 thu tổng 420.000 VND; ngày 02/12 hoàn 45.000 VND. Không nên xóa sự kiện thu ngày 01/12 để biểu diễn việc hoàn sau đó.
5. **Trạng thái:** đơn 1001 vẫn được hiểu là “đã thu tiền” theo trạng thái mẫu `PAID`, nhưng nếu cần phân biệt hoàn một phần/toàn phần, mô hình thật phải có thêm quy tắc và cách hiển thị phù hợp.

## 7. Truy vấn liên kết các bảng để trả lời câu hỏi nghiệp vụ

### 7.1. Lấy chi tiết đơn hàng và tên sản phẩm

```sql
SELECT
    o.order_id,
    c.full_name AS customer_name,
    oi.line_no,
    p.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_value_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE o.order_id = 1001
ORDER BY oi.line_no;
```

Kết quả về mặt ý nghĩa có **hai dòng** cho đơn 1001, mỗi dòng chứa thông tin khách và sản phẩm tương ứng. `JOIN` theo các khóa đã khai báo giúp truy vấn giữ đúng quan hệ; song **khai báo FK không bắt buộc SQL tự sinh `JOIN`** — người viết truy vấn phải chỉ rõ.

### 7.2. Đếm đơn sau `JOIN`: tránh đếm trùng

Một lỗi dễ gặp:

```sql
-- Sai cho mục tiêu "đếm số đơn": 1001 có hai dòng hàng.
SELECT COUNT(o.order_id)
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 1001;
-- Kết quả 2 là số dòng sau JOIN, không phải 2 đơn.
```

Nếu cần đếm số đơn có dòng hàng:

```sql
SELECT COUNT(DISTINCT o.order_id) AS order_count
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id;
```

Một cách khác là truy vấn trực tiếp từ `orders` khi không cần điều kiện trên dòng hàng. Cần hiểu **mức hạt (*grain*) của mỗi hàng kết quả**: một hàng đơn, một dòng hàng hay một sự kiện; nếu không, tổng hợp rất dễ phóng đại số liệu.

### 7.3. Tổng tiền hàng của từng đơn

```sql
SELECT
    o.order_id,
    o.customer_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_value_vnd
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.customer_id
ORDER BY o.order_id;
```

Trong ví dụ, đơn 1001 có giá trị hàng 285.000 VND, đơn 1002 là 135.000 VND, đơn 1003 là 130.000 VND. Đây là **giá trị theo dòng hàng**, không mặc nhiên là số tiền đã thu, vì đơn có thể đang chờ thanh toán, được chiết khấu hoặc chỉ thanh toán một phần.

### 7.4. Tổng hợp dòng tiền theo **ngày sự kiện**

```sql
SELECT
    DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS event_date,
    SUM(
        CASE
            WHEN event_type = 'PAYMENT_CAPTURED'
                THEN amount_vnd
            WHEN event_type = 'PAYMENT_REFUNDED'
                THEN -amount_vnd
        END
    ) AS net_captured_flow_vnd
FROM payment_events
GROUP BY DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY event_date;
```

Với dữ liệu mẫu:

| event_date | net_captured_flow_vnd |
| --- | ---: |
| 2026-12-01 | 420000 |
| 2026-12-02 | -45000 |

Ngày 02/12 có số âm vì ghi nhận **tiền đã hoàn ngày đó**. Đây là tổng hợp dòng tiền thu trừ tiền hoàn theo thời điểm sự kiện trong mô hình đơn giản; **không đồng nghĩa doanh thu thuần theo chuẩn kế toán**, vì chưa xét thuế, phí, chiết khấu, thời điểm ghi nhận doanh thu và các nghiệp vụ khác.

### 7.5. Có bao nhiêu đơn và khách đã thanh toán?

```sql
SELECT
    DATE(pe.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS payment_date,
    COUNT(DISTINCT pe.order_id) AS paid_order_count,
    COUNT(DISTINCT o.customer_id) AS paying_customer_count,
    SUM(pe.amount_vnd) AS captured_amount_vnd
FROM payment_events AS pe
JOIN orders AS o
    ON o.order_id = pe.order_id
WHERE pe.event_type = 'PAYMENT_CAPTURED'
GROUP BY DATE(pe.occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY payment_date;
```

Ngày 01/12 cho kết quả **2 đơn, 1 khách, 420.000 VND** vì cùng một khách An đặt hai đơn. `COUNT(DISTINCT pe.order_id)` đếm số **đơn khác nhau có ít nhất một sự kiện thu tiền trong ngày**, không đếm số lần thu tiền. Nếu nghiệp vụ có trả nhiều đợt và một đơn thanh toán ở nhiều ngày, cần làm rõ khi nào gọi là “đơn đã thanh toán đủ”; chỉ có một sự kiện thu tiền bất kỳ chưa đủ để kết luận.

**Bài học:** chọn phép đếm theo **thực thể** hay **sự kiện** là quyết định nghiệp vụ. SQL chỉ thực hiện quy tắc đã được đưa vào truy vấn.

## 8. Ghi một nhóm bản ghi trong giao dịch

Một đơn cần có thông tin đầu đơn và ít nhất một dòng hàng. Nếu ứng dụng ghi `orders` thành công nhưng thất bại khi ghi `order_items`, dữ liệu để lại có thể vi phạm quy tắc nghiệp vụ. Vì vậy phải coi cả nhóm thay đổi là **một giao dịch**:

```sql
BEGIN;

INSERT INTO orders (customer_id, status)
VALUES (1, 'PENDING')
RETURNING order_id;

-- Giả định PostgreSQL trả về order_id = 1004.
-- Ứng dụng phải dùng giá trị thực tế nhận từ RETURNING.
INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
)
VALUES
    (1004, 1, 10, 2, 120000),
    (1004, 2, 20, 1, 45000);

COMMIT;
```

Nếu phần ghi dòng hàng thất bại, ứng dụng phải thực hiện `ROLLBACK` thay vì `COMMIT`. Trong ứng dụng thực tế, dùng ID **thực tế** do `RETURNING` cung cấp, hoặc dùng biến/CTE tương ứng; không đoán ID là 1004. Ví dụ trên giả định khách và các sản phẩm đã tồn tại.

Ràng buộc PK/FK/`CHECK` giúp DBMS chặn số lượng âm, dòng trùng khóa, sản phẩm không tồn tại. Nhưng “đơn có **ít nhất một** dòng” là ràng buộc liên bảng mà mẫu lược đồ **chưa tự kiểm tra**; ứng dụng phải bảo đảm trước khi commit, hoặc thiết kế cơ chế ràng buộc bổ sung nếu cần.

### 8.1. Ghi sự kiện thanh toán và cập nhật trạng thái

Sau khi tạo đơn **1004** có tổng giá trị 285.000 VND và đang ở trạng thái `PENDING` trong ví dụ trước, hệ thống nhận sự kiện “thu 285.000 VND cho đơn 1004” từ cổng thanh toán. Ta cần:

- Xác thực thông báo và đối chiếu mã giao dịch, mã đơn, số tiền, trạng thái từ nguồn có thẩm quyền.
- Chống ghi **trùng một sự kiện** khi webhook được gửi lại.
- Ghi sự kiện và cập nhật trạng thái của đơn một cách nhất quán.
- Chỉ thông báo thành công cho bước xử lý khi các thao tác bắt buộc đã đạt cam kết ghi.

Ví dụ minh họa cú pháp PostgreSQL cho một lần thông báo **đã được xác minh**:

```sql
BEGIN;

WITH inserted_event AS (
    INSERT INTO payment_events (
        source_event_key,
        order_id,
        event_type,
        amount_vnd,
        occurred_at
    )
    VALUES (
        'provider-a/capture/txn-1004',
        1004,
        'PAYMENT_CAPTURED',
        285000,
        TIMESTAMPTZ '2026-12-03 03:00:00+00'
    )
    ON CONFLICT (source_event_key) DO NOTHING
    RETURNING order_id
)
UPDATE orders AS o
SET status = 'PAID'
FROM inserted_event AS e
WHERE o.order_id = e.order_id
  AND o.status = 'PENDING';

COMMIT;
```

`ON CONFLICT (source_event_key) DO NOTHING` giúp không chèn lại sự kiện có cùng khóa. `UPDATE` chỉ chạy khi CTE thực sự chèn sự kiện mới và đơn đang `PENDING`. Ví dụ này **minh họa nguyên tắc**, chưa đủ cho xử lý thanh toán sản xuất: ứng dụng còn phải kiểm tra kết quả cập nhật, việc một giao dịch đã có cùng khóa có **đúng cùng nội dung** hay không, những chuyển trạng thái hợp lệ, ghi nhận thu nhiều đợt, và xử lý sự kiện đến sai thứ tự. Trong trường hợp kiểm tra không đạt, giao dịch phải được xử lý theo chính sách, không mặc nhiên commit.

**Vì sao dùng giao dịch?** Nếu sự kiện được ghi nhưng đơn vẫn chờ thanh toán do lỗi giữa hai thao tác, các báo cáo và màn hình có thể mâu thuẫn. Tính nguyên tử của giao dịch giúp phối hợp nhiều bảng theo một đơn vị công việc; kiểm tra logic vẫn do ứng dụng hoặc các ràng buộc bổ sung đảm nhiệm.

### 8.2. Truy cập đồng thời và sự kiện đến lặp

Hai tiến trình có thể nhận cùng một webhook trong một thời điểm. Ràng buộc `UNIQUE(source_event_key)` giúp DBMS phân xử việc ghi trùng ngay cả khi cả hai tiến trình cùng kiểm tra “chưa tồn tại” trước đó.

Nhưng `UNIQUE` không tự giải quyết mọi vấn đề:

- Nếu hai sự kiện **khác khóa** cùng yêu cầu hoàn tiền, tổng tiền hoàn có thể vượt số tiền đã thu nếu không có kiểm soát đồng thời.
- Nếu sự kiện hoàn đến **trước** sự kiện thu do mạng, FK tham chiếu sự kiện gốc sẽ không cho ghi trực tiếp; cần hàng đợi xử lý lại hoặc cách lưu trạng thái chờ phù hợp.
- Nếu một thông báo có cùng khóa nhưng nội dung khác, `DO NOTHING` có thể che giấu mâu thuẫn; phải đối chiếu và báo lỗi.
- Nếu cần cập nhật hạn mức hoặc số dư giữa nhiều bảng, phải chọn khóa, câu lệnh cập nhật có điều kiện hoặc mức cô lập giao dịch thích hợp.

Đây là điểm giao giữa **mô hình quan hệ**, **toàn vẹn dữ liệu** và **giao dịch/truy cập đồng thời**.

## 9. Thiết kế quan hệ để lịch sử không bị viết lại

### 9.1. Giá hiện tại khác giá giao dịch

Giá hiện tại của sản phẩm 10 là **130.000 VND** nhưng dòng hàng của đơn 1001 lưu **120.000 VND**. Không nên cập nhật `order_items.unit_price_vnd` khi `products.current_price_vnd` đổi.

Tại thời điểm mua:

- `products.current_price_vnd` biểu diễn thông tin **đang có hiệu lực** tại bảng danh mục.
- `order_items.unit_price_vnd` biểu diễn một **sự thật giao dịch lịch sử**.
- Hai trường đều cần thiết dù giá trị có lúc trùng nhau.

Đây là ví dụ của **lưu bản chụp (*snapshot*) theo giao dịch**, khác với việc vô tình lặp dữ liệu. Tương tự, địa chỉ giao nhận có thể cần được lưu theo từng đơn thay vì chỉ liên kết đến địa chỉ mặc định hiện tại của khách.

### 9.2. Trạng thái cập nhật và sự kiện bổ sung

Giả sử đơn O1001 đã thanh toán, rồi hoàn 45.000 VND. Nếu chỉ đổi `orders.status` từ `PAID` sang `REFUNDED`, ta mất khả năng phân biệt **hoàn một phần hay toàn phần**, số lần hoàn và thời điểm mỗi lần hoàn. Nếu chỉ lưu bảng sự kiện mà thường xuyên cần trạng thái hiện tại, ứng dụng có thể phải tổng hợp nhiều bản ghi cho mỗi lần đọc.

Một thiết kế thường gặp:

- Bảng `orders` có trường trạng thái hiện tại phục vụ luồng vận hành.
- Bảng `payment_events` có bản ghi phát sinh thu/hoàn có thời gian cụ thể.
- Các quy tắc nghiệp vụ hoặc tiến trình đối soát bảo đảm hai nguồn **không mâu thuẫn**.
- Các trạng thái phức tạp hơn (ví dụ `PARTIALLY_REFUNDED`) được bổ sung khi nghiệp vụ yêu cầu và đã định nghĩa rõ.

Trạng thái thường **thay đổi**; lịch sử sự kiện thường được **bổ sung**. Hai mô hình phục vụ các câu hỏi khác nhau.

### 9.3. Sự kiện đến muộn và tính đúng của báo cáo

Lúc 08:00 ngày 03/12 hệ thống mới nhận được một sự kiện hoàn tiền xảy ra ngày 02/12. Nếu báo cáo nhóm theo `occurred_at`, kết quả ngày 02/12 sẽ thay đổi sau khi sự kiện đến muộn được ghi vào hệ thống.

Vì vậy cần phân biệt:

- **Thời điểm nghiệp vụ:** sự kiện thực tế phát sinh lúc nào.
- **Thời điểm ghi nhận:** hệ thống biết về sự kiện từ lúc nào.
- **Thời điểm chốt dữ liệu:** báo cáo đã được xác nhận đến mốc xử lý nào.

Không thể mặc định một báo cáo theo ngày luôn bất biến ngay sau nửa đêm. Hệ thống báo cáo lớn còn cần chính sách dữ liệu đến muộn, đối soát và chốt số theo định nghĩa đã công bố.

## 10. Khóa, ràng buộc và giới hạn thực thi

### 10.1. FK giúp gì và chưa giúp gì?

| Yêu cầu | FK/constraint thông thường có kiểm tra được? | Ghi chú |
| --- | --- | --- |
| Đơn phải tham chiếu khách đang tồn tại | **Có**, qua FK + `NOT NULL` | Đảm bảo khi ràng buộc được bật và dữ liệu hợp lệ |
| Dòng hàng phải tham chiếu sản phẩm | **Có**, qua FK | Chặn ID sản phẩm không tồn tại |
| Một cặp khóa ghép không được trùng | **Có**, qua PK hoặc `UNIQUE` | Ví dụ `(order_id, line_no)` |
| Một đơn phải có ít nhất một dòng | **Không chỉ bằng FK trên dòng hàng** | Cần quy trình giao dịch hoặc ràng buộc bổ sung |
| Tổng hoàn tiền không vượt tổng thu | **Không chỉ bằng `CHECK` một hàng** | Cần logic/tổng hợp liên hàng có kiểm soát đồng thời |
| Mã sự kiện ngoài hệ thống không được xử lý trùng | **Có thể hỗ trợ** qua `UNIQUE` | Còn phải đối chiếu nội dung và nguồn |
| Sự kiện hoàn luôn liên kết đúng lần thu thuộc cùng đơn | **Không chỉ bằng FK tự tham chiếu mẫu** | Cần kiểm tra loại sự kiện và khóa liên kết phù hợp |
| Khách chỉ xem đơn của mình | **Không phải nhiệm vụ FK** | Cần phân quyền, kiểm tra quyền hoặc cơ chế RLS |

Khi thiết kế, nên đặt những điều kiện đơn giản, độc lập vào `NOT NULL`, `UNIQUE`, `CHECK` và FK; các quy tắc nhiều hàng, nhiều trạng thái hoặc liên quan quy trình cần cơ chế bổ sung.

### 10.2. Hành vi khi xóa bản ghi cha

Một FK có thể có các chính sách như từ chối xóa khi còn bản ghi tham chiếu, xóa dây chuyền hoặc đặt FK về `NULL` (khi cột cho phép). Ví dụ:

```sql
-- Minh họa chính sách, không phải lệnh cần chạy thêm trên bảng đã tạo.
customer_id BIGINT NOT NULL
    REFERENCES customers(customer_id)
    ON DELETE RESTRICT
```

Không nên dùng `ON DELETE CASCADE` tùy tiện từ `customers` sang `orders`: xóa khách có thể làm mất lịch sử đơn và sự kiện tài chính. Tùy yêu cầu riêng tư và lưu trữ, có thể cần ẩn/vô hiệu hóa khách, tách hoặc ẩn danh thông tin cá nhân, nhưng vẫn giữ những bản ghi nghiệp vụ bắt buộc.

### 10.3. Chỉ mục cần đi cùng quan hệ và truy vấn

PK và `UNIQUE` thường có chỉ mục hỗ trợ. Tuy nhiên, nhiều DBMS (bao gồm PostgreSQL) **không tự tạo chỉ mục ở cột FK phía tham chiếu**. Với các truy vấn xem đơn của khách và sự kiện của một đơn, có thể cân nhắc:

```sql
CREATE INDEX idx_orders_customer_placed
    ON orders(customer_id, placed_at DESC);

CREATE INDEX idx_order_items_product
    ON order_items(product_id);

CREATE INDEX idx_payment_events_order_time
    ON payment_events(order_id, occurred_at);
```

Lợi ích tùy số lượng dữ liệu, tính chọn lọc và kế hoạch thực thi. Tạo nhiều chỉ mục làm tăng chi phí ghi; chọn chỉ mục dựa trên truy vấn thật và đánh giá bằng `EXPLAIN`/`EXPLAIN ANALYZE` trên môi trường thích hợp.

## 11. Những sai lầm phổ biến

| Sai sót | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Lưu `product_ids` thành chuỗi phân tách dấu phẩy trong `orders` | Khó lọc, liên kết, kiểm tra FK và lưu số lượng/giá theo dòng | Dùng bảng `order_items` có khóa và thuộc tính dòng |
| Tạo bảng N–N nhưng không có khóa duy nhất rõ ràng | Trùng dòng ngoài dự kiến | Chọn PK ghép hoặc ID riêng kèm ràng buộc duy nhất phù hợp |
| Cho rằng FK bắt buộc đơn phải có ít nhất một dòng | Đơn rỗng vẫn có thể được commit | Kiểm tra trong giao dịch hoặc bổ sung ràng buộc |
| Chỉ lưu `status` rồi ghi đè | Không còn biết lần thu/hoàn và thời điểm | Lưu sự kiện quan trọng với ID và thời gian |
| Dùng giá hiện tại để tính đơn đã mua | Số tiền lịch sử thay đổi khi cập nhật danh mục | Lưu đơn giá chốt trong `order_items` |
| Đếm `order_id` trực tiếp sau `JOIN` nhiều dòng | Báo cáo phóng đại số đơn | Xác định grain và dùng `DISTINCT` hoặc tổng hợp trước |
| Xem `source_event_key` là đủ để xử lý webhook | Trùng dữ liệu khác nội dung, đến muộn/sai thứ tự vẫn gây lỗi | Kiểm tra nguồn, dữ liệu, thứ tự và giao dịch |
| Gộp `occurred_at` với `recorded_at` | Khó đối soát thời điểm thực tế và thời gian hệ thống biết | Lưu cả hai khi có thể có độ trễ |
| Xóa dây chuyền mọi dữ liệu theo khách | Mất lịch sử nghiệp vụ, phá khả năng đối soát | Thiết kế chính sách xóa/ẩn/giữ lịch sử theo yêu cầu |
| Không kiểm soát đồng thời khi hoàn tiền | Có thể hoàn vượt số đã thu | Dùng giao dịch và cơ chế khóa/cập nhật có điều kiện phù hợp |

## 12. Bài tập vận dụng

### Bài 1 — Chọn quan hệ

Hệ thống lớp học có sinh viên, khóa học và lượt đăng ký. Mỗi sinh viên có thể đăng ký nhiều khóa; mỗi khóa có nhiều sinh viên. Mỗi lượt đăng ký còn có `registered_at`, `status` và `final_grade`.

**Yêu cầu:** Xác định các bảng, PK, FK và bảng cần chứa `final_grade`.

**Gợi ý:** Tạo `students`, `courses`, `enrollments`; bảng `enrollments` là bảng liên kết N–N và chứa thuộc tính của chính **lượt đăng ký**. Nếu một sinh viên có thể học lại cùng khóa trong nhiều kỳ, PK chỉ gồm `(student_id, course_id)` sẽ không đủ; phải bổ sung kỳ học/lần đăng ký hoặc ID riêng với ràng buộc tương ứng.

### Bài 2 — Trạng thái hay sự kiện?

Hệ thống giao hàng cần hiển thị trạng thái hiện tại `DELIVERED`, đồng thời trả lời “kiện hàng đã qua những kho nào, lúc nào, do nhân viên nào quét?”.

**Yêu cầu:** Nếu chỉ lưu `packages.status`, hệ thống thiếu thông tin gì? Nên tạo bảng nào?

**Gợi ý:** Cần thêm bảng các sự kiện quét/di chuyển như `package_events` với `event_id`, `package_id`, `event_type`, `location_id`, `operator_id` và các thời điểm. Trạng thái hiện tại chỉ trả lời câu hỏi hiện tại, không đủ làm lịch sử di chuyển.

### Bài 3 — Phát hiện lỗi đếm

Một đơn có 3 dòng hàng. Truy vấn `JOIN orders` với `order_items` rồi dùng `COUNT(orders.order_id)` trả ra 3.

**Yêu cầu:** Tại sao? Nếu muốn số đơn, cần sửa ra sao?

**Gợi ý:** Sau `JOIN`, grain là **dòng hàng**; đơn bị lặp trên ba dòng. Dùng `COUNT(DISTINCT orders.order_id)`, tổng hợp một dòng mỗi đơn hoặc đọc bảng `orders` trực tiếp nếu thích hợp.

### Bài 4 — Thiết kế tính toàn vẹn

Có một sự kiện thu 500.000 VND. Hệ thống nhận hai yêu cầu hoàn 300.000 VND gần như đồng thời.

**Yêu cầu:** Chỉ dùng `CHECK(amount_vnd > 0)` và FK đến sự kiện gốc có ngăn hoàn 600.000 VND không?

**Gợi ý:** Không. `CHECK` trên một hàng không biết tổng các sự kiện hoàn khác. Phải kiểm soát tổng hoàn chưa vượt mức thu trong một giao dịch có cơ chế đồng thời phù hợp, hoặc thiết kế số dư/hạn mức cập nhật nguyên tử.

### Bài 5 — Sự kiện đến muộn

Cổng thanh toán báo sự kiện hoàn lúc 23:50 ngày 31/12 nhưng ứng dụng ghi nhận lúc 00:10 ngày 01/01 (theo cùng múi giờ).

**Yêu cầu:** Sự kiện thuộc ngày nào trong báo cáo “ngày nghiệp vụ phát sinh” và trong báo cáo “ngày hệ thống nhận thông tin”?

**Gợi ý:** Báo cáo theo `occurred_at` đưa sự kiện vào 31/12; báo cáo theo `recorded_at` đưa vào 01/01. Cần công bố rõ múi giờ và cách xử lý sự kiện đến muộn, đặc biệt khi chốt số cuối kỳ.

## 13. Ghi nhớ

**Quan hệ giữa các bảng** cho phép tách thông tin theo thực thể và kết nối chúng một cách có kiểm soát. **Khóa chính** xác định từng bản ghi; **khóa ngoại** bảo đảm các liên kết hợp lệ; **bảng liên kết** biểu diễn N–N và lưu thuộc tính phát sinh từ chính mối quan hệ.

Khi nghiệp vụ thay đổi theo thời gian, chỉ có trạng thái hiện tại thường không đủ. **Bảng sự kiện** ghi nhận việc gì đã xảy ra, với ai, khi nào và giá trị bao nhiêu, giúp báo cáo lịch sử, đối soát và kiểm toán. Một mô hình vững cần phân biệt **thực thể – quan hệ – sự kiện – trạng thái**, đồng thời nêu rõ những quy tắc mà FK và `CHECK` chưa tự đảm bảo.

Trước khi thiết kế bảng, hãy tự hỏi: **Các đối tượng liên hệ theo bội số nào? Quan hệ có thuộc tính riêng không? Nghiệp vụ cần biết trạng thái hiện tại hay cả lịch sử? Sự kiện có thể lặp, đến muộn hoặc xảy ra đồng thời không?** Trả lời được những câu hỏi đó là cơ sở để viết SQL chính xác, thiết kế giao dịch an toàn và xây dựng hệ thống dữ liệu đáng tin cậy.
