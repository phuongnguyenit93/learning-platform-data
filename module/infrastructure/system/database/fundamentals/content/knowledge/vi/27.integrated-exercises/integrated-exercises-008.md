# Thực hiện giao dịch tạo đơn, ghi chi tiết và điều chỉnh tồn kho

> **Chương:** Thực hành tổng hợp  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL.

Một đơn hàng không chỉ là một hàng được thêm vào bảng orders. Khi khách đặt nhiều sản phẩm, hệ thống phải tạo đơn, ghi từng dòng hàng, chốt giá tại thời điểm đặt, trừ tồn kho và ghi nhận biến động kho. Các thao tác này phụ thuộc lẫn nhau: nếu một sản phẩm không đủ hàng, hệ thống không được để lại đơn đã xác nhận nhưng kho chưa trừ đủ, hoặc kho đã trừ mà không có chi tiết đơn tương ứng.

Bài thực hành xây dựng một luồng đặt hàng hoàn chỉnh trong PostgreSQL. Bạn sẽ thiết kế schema, khai báo khóa và ràng buộc, nạp dữ liệu mẫu, viết hàm nghiệp vụ, gọi hàm trong transaction, kiểm tra kết quả, thử rollback, gửi lại request để kiểm tra idempotency và quan sát cách hai giao dịch cạnh tranh tồn kho.

Ví dụ dùng một schema lab riêng. Hãy thực hiện trong database thực hành được cấp, không chạy các lệnh mẫu trên database production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân tích yêu cầu tạo đơn hàng và xác định các bảng tham gia.
2. Thiết kế quan hệ giữa khách hàng, sản phẩm, tồn kho, đơn hàng và chi tiết đơn.
3. Dùng PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK và NOT NULL để bảo vệ dữ liệu.
4. Lưu giá sản phẩm tại thời điểm đặt hàng.
5. Nhóm thao tác tạo đơn, thêm chi tiết, trừ kho và ghi sổ biến động trong một transaction.
6. Dùng COMMIT và ROLLBACK để kiểm soát kết quả nghiệp vụ.
7. Khóa hàng tồn kho theo thứ tự nhất quán để xử lý truy cập đồng thời.
8. Ngăn số lượng tồn kho âm bằng kiểm tra và điều kiện UPDATE.
9. Dùng request key để xử lý retry mà không trừ kho hai lần.
10. Kiểm tra lỗi thiếu hàng và chứng minh transaction không để lại dữ liệu dở dang.
11. Đối soát đơn hàng, chi tiết, tồn kho và lịch sử biến động.
12. Hoàn thành kịch bản tích hợp từ dữ liệu đầu vào đến kết quả có thể kiểm chứng.

## 2. Đề bài nghiệp vụ

Một cửa hàng trực tuyến nhận yêu cầu đặt hàng gồm khách hàng và danh sách sản phẩm. Mỗi sản phẩm có mã SKU, tên, giá bán hiện tại và số lượng tồn kho.

Khi tiếp nhận yêu cầu, hệ thống phải:

1. Xác nhận khách hàng tồn tại.
2. Kiểm tra danh sách sản phẩm không rỗng, mã SKU hợp lệ và số lượng dương.
3. Không cho một SKU xuất hiện nhiều lần trong cùng request của bài lab.
4. Xác nhận sản phẩm tồn tại và đang được bán.
5. Xác nhận mỗi SKU có bản ghi tồn kho và đủ số lượng.
6. Tạo một đơn hàng với mã request duy nhất.
7. Ghi một hàng chi tiết cho mỗi sản phẩm, lưu số lượng và giá tại thời điểm đặt.
8. Tính tổng tiền từ các dòng chi tiết.
9. Trừ tồn kho cho tất cả sản phẩm.
10. Ghi một biến động kho cho từng SKU.
11. Chuyển đơn sang trạng thái đã xác nhận.
12. Nếu một bước thất bại, không để lại bất kỳ phần thay đổi nghiệp vụ nào của lần đặt hàng đó.

**Quy tắc quan trọng:** mọi thao tác ghi thuộc một lần đặt hàng phải cùng thành công hoặc cùng thất bại.

### 2.1. Giả định của bài lab

- Một đơn hàng có một khách hàng.
- Một SKU chỉ xuất hiện một lần trong request; nếu khách mua nhiều đơn vị, gửi quantity lớn hơn 1.
- Tồn kho được quản lý theo SKU trong một kho duy nhất.
- Giá sản phẩm và tồn kho được đọc từ database, không tin giá do client gửi lên.
- Đơn được xác nhận và trừ kho ngay trong transaction.
- Ví dụ dùng một loại tiền tệ chung, chưa tính thuế, phí giao hàng hoặc khuyến mãi.
- Hệ thống chạy ở mức cô lập mặc định READ COMMITTED của PostgreSQL.

Nếu nghiệp vụ có nhiều kho, nhiều loại tiền, đặt giữ hàng chờ thanh toán hoặc phân bổ lô, cần mở rộng mô hình trước khi triển khai.

## 3. Phân rã thành thực thể và quan hệ

| Thực thể | Trách nhiệm |
|---|---|
| customers | Lưu khách hàng đặt mua |
| products | Lưu mã SKU, tên và giá hiện tại |
| inventory | Lưu số lượng hiện có theo SKU |
| orders | Lưu thông tin chung của đơn |
| order_items | Lưu từng dòng sản phẩm của đơn |
| inventory_movements | Lưu lịch sử tăng/giảm tồn kho |

Quan hệ:

- Một khách hàng có nhiều đơn hàng: customers 1:N orders.
- Một đơn hàng có nhiều dòng chi tiết: orders 1:N order_items.
- Một sản phẩm có thể xuất hiện trong nhiều đơn hàng: products 1:N order_items.
- Mỗi SKU có một bản ghi tồn kho trong mô hình kho đơn giản: products 1:1 inventory.
- Một đơn hàng có nhiều biến động kho; mỗi biến động tham chiếu một SKU.

### 3.1. Sơ đồ quan hệ

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PRODUCTS ||--o| INVENTORY : stocked_as
    ORDERS ||--o{ INVENTORY_MOVEMENTS : causes
    PRODUCTS ||--o{ INVENTORY_MOVEMENTS : changes

    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    PRODUCTS {
        text sku PK
        text product_name
        numeric unit_price
        boolean is_active
    }
    INVENTORY {
        text sku PK, FK
        numeric quantity_on_hand
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        uuid request_key UK
        text status
        numeric total_amount
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        integer line_no PK
        text sku FK
        numeric quantity
        numeric unit_price
    }
    INVENTORY_MOVEMENTS {
        bigint movement_id PK
        bigint order_id FK
        text sku FK
        numeric quantity_change
    }
~~~

order_items trả lời “khách đã mua những gì?”. inventory_movements trả lời “tồn kho đã thay đổi vì nghiệp vụ nào?”. Một bảng chi tiết đơn không thay thế được sổ biến động kho, vì tồn kho còn có thể thay đổi do nhập hàng, kiểm kê, hư hỏng hoặc điều chuyển.

## 4. Ranh giới transaction và ACID

~~~mermaid
flowchart TD
    A["Nhận request đặt hàng"] --> B["Kiểm tra đầu vào và idempotency key"]
    B --> C["Tạo đơn hàng"]
    C --> D["Khóa các hàng tồn kho"]
    D --> E{"Tất cả SKU hợp lệ và đủ hàng?"}
    E -->|Không| R["ROLLBACK toàn bộ"]
    E -->|Có| F["Ghi order_items và giá snapshot"]
    F --> G["Trừ tồn kho"]
    G --> H["Ghi inventory_movements"]
    H --> I["Tính tổng và xác nhận đơn"]
    I --> J["COMMIT"]
~~~

| Thuộc tính | Áp dụng trong bài |
|---|---|
| Atomicity | Đơn, chi tiết, trừ kho và movement cùng commit hoặc rollback |
| Consistency | CHECK, FK, UNIQUE và logic hàm giữ các bất biến |
| Isolation | Khóa hàng kho giúp các đơn cạnh tranh không bán vượt tồn |
| Durability | Sau COMMIT, thay đổi được PostgreSQL ghi nhận bền vững theo cấu hình |

Transaction không tự làm cho logic ứng dụng đúng. Ta vẫn cần constraint, điều kiện cập nhật, khóa và xử lý lỗi phù hợp.

## 5. Chuẩn bị schema lab

Dùng schema riêng `integrated_lab`. Chạy trong database thực hành mà bạn có quyền tạo schema, table và function.

~~~sql
CREATE SCHEMA IF NOT EXISTS integrated_lab;
~~~

Các câu lệnh tạo bảng tiếp theo được thiết kế để chạy một lần trong schema lab mới. Nếu đã chạy trước đó, hãy kiểm tra cấu trúc hiện có thay vì xóa schema một cách tùy tiện.

## 6. Tạo bảng khách hàng và sản phẩm

~~~sql
CREATE TABLE integrated_lab.customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE integrated_lab.products (
    sku TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

- customer_id định danh khách hàng.
- sku là khóa chính sản phẩm; mỗi SKU là duy nhất.
- unit_price không được âm.
- is_active cho biết sản phẩm có được phép bán trong luồng này không.
- TIMESTAMPTZ lưu thời điểm tuyệt đối; PostgreSQL hiển thị theo timezone session.

Giá hiện tại nằm trong products. Khi tạo đơn, ta sao chép giá vào order_items.unit_price để giữ giá đã chốt.

## 7. Tạo bảng tồn kho

~~~sql
CREATE TABLE integrated_lab.inventory (
    sku TEXT PRIMARY KEY
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity_on_hand NUMERIC(12, 3) NOT NULL
        CHECK (quantity_on_hand >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Mỗi SKU có một hàng tồn kho. Khóa chính đồng thời là foreign key tới products, bảo đảm không có hàng tồn kho cho SKU không tồn tại.

CHECK quantity_on_hand >= 0 là lớp bảo vệ cuối cùng chống tồn kho âm. Logic đặt hàng vẫn cần kiểm tra đủ hàng và cập nhật có điều kiện; không nên chỉ trông chờ CHECK báo lỗi sau cùng.

## 8. Tạo bảng đơn hàng

~~~sql
CREATE TABLE integrated_lab.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES integrated_lab.customers(customer_id)
        ON DELETE RESTRICT,
    request_key UUID NOT NULL UNIQUE,
    request_payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'confirmed', 'cancelled')),
    total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    confirmed_at TIMESTAMPTZ
);

CREATE INDEX idx_orders_customer_created
ON integrated_lab.orders(customer_id, created_at DESC);
~~~

### 8.1. Vì sao request_key là UNIQUE?

Client có thể gửi request, server xử lý xong nhưng phản hồi bị mất trên đường truyền. Client không biết đơn đã được tạo hay chưa nên gửi lại. Nếu request thứ hai tạo một đơn mới và trừ kho lần nữa, khách bị đặt trùng.

request_key là idempotency key: một lần đặt hàng logic có một mã yêu cầu ổn định. UNIQUE bảo đảm cùng key không tạo nhiều hàng orders.

### 8.2. Vì sao lưu request_payload?

Bài lab lưu payload JSONB để so sánh khi client gửi lại cùng key. Nếu key giống nhưng customer hoặc danh sách sản phẩm khác, hệ thống từ chối thay vì âm thầm trả về một đơn không tương ứng.

Payload ở đây chỉ chứa SKU và quantity. Không lưu password, token hoặc dữ liệu bí mật vào request_payload.

## 9. Tạo bảng chi tiết đơn hàng

~~~sql
CREATE TABLE integrated_lab.order_items (
    order_id BIGINT NOT NULL
        REFERENCES integrated_lab.orders(order_id)
        ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    sku TEXT NOT NULL
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL
        CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    UNIQUE (order_id, sku)
);

CREATE INDEX idx_order_items_sku
ON integrated_lab.order_items(sku);
~~~

PRIMARY KEY (order_id, line_no) bảo đảm mỗi dòng có vị trí duy nhất trong đơn. UNIQUE (order_id, sku) thể hiện quy tắc của bài lab: một SKU chỉ có một dòng trong một đơn.

Nếu nghiệp vụ cho phép cùng SKU xuất hiện ở nhiều dòng vì khác lô, giá hoặc kho giao, bỏ UNIQUE này và bổ sung thuộc tính nhận diện dòng theo nghiệp vụ.

unit_price là giá snapshot. Không lấy giá hiện tại từ products mỗi khi hiển thị đơn cũ, vì giá có thể thay đổi sau ngày mua.

## 10. Tạo sổ biến động tồn kho

~~~sql
CREATE TABLE integrated_lab.inventory_movements (
    movement_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES integrated_lab.orders(order_id)
        ON DELETE RESTRICT,
    sku TEXT NOT NULL
        REFERENCES integrated_lab.products(sku)
        ON DELETE RESTRICT,
    quantity_change NUMERIC(12, 3) NOT NULL
        CHECK (quantity_change <> 0),
    movement_type TEXT NOT NULL
        CHECK (movement_type IN ('sale', 'restock', 'adjustment')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (order_id, sku, movement_type)
);

CREATE INDEX idx_inventory_movements_sku_created
ON integrated_lab.inventory_movements(sku, created_at DESC);
~~~

Với bán hàng, quantity_change là số âm. Ví dụ bán 2 sản phẩm thì movement ghi -2. Nhờ vậy có thể truy vết nguyên nhân tồn kho thay đổi và đối chiếu với đơn hàng.

UNIQUE (order_id, sku, movement_type) ngăn cùng một đơn tạo hai movement sale cho một SKU. Đây là lớp bảo vệ bổ sung; idempotency key và transaction vẫn là cơ chế chính của luồng đặt hàng.

## 11. Nạp dữ liệu mẫu

~~~sql
INSERT INTO integrated_lab.customers(customer_id, full_name)
VALUES (1, 'Nguyen An')
ON CONFLICT (customer_id) DO NOTHING;

INSERT INTO integrated_lab.products(sku, product_name, unit_price, is_active)
VALUES
    ('P-101', 'Mechanical Keyboard', 850000.00, TRUE),
    ('P-205', 'Wireless Mouse', 420000.00, TRUE),
    ('P-310', 'USB-C Hub', 690000.00, TRUE)
ON CONFLICT (sku) DO NOTHING;

INSERT INTO integrated_lab.inventory(sku, quantity_on_hand)
VALUES
    ('P-101', 10),
    ('P-205', 20),
    ('P-310', 5)
ON CONFLICT (sku) DO NOTHING;
~~~

Kiểm tra dữ liệu:

~~~sql
SELECT
    p.sku,
    p.product_name,
    p.unit_price,
    p.is_active,
    i.quantity_on_hand
FROM integrated_lab.products AS p
JOIN integrated_lab.inventory AS i USING (sku)
ORDER BY p.sku;
~~~

ON CONFLICT DO NOTHING giúp không thêm lại hàng trùng khi chạy lại phần seed, nhưng không sửa giá hoặc tồn kho của dữ liệu đã tồn tại. Hãy xem kết quả trước khi tiếp tục; bài lab giả định các giá trị ban đầu đúng như mong đợi.

## 12. Xây dựng hàm đặt hàng

Để các bước nghiệp vụ được thực thi nhất quán, bài lab đóng gói chúng trong hàm integrated_lab.place_order. Hàm nhận khách hàng, request key và danh sách mặt hàng dạng JSONB; dữ liệu chuẩn sau đó được lưu vào các bảng quan hệ.

JSONB ở đây chỉ là định dạng truyền đầu vào. Mỗi mặt hàng vẫn được ghi thành một hàng trong order_items, và từng SKU được kiểm tra với products/inventory.

~~~sql
CREATE OR REPLACE FUNCTION integrated_lab.place_order(
    p_customer_id BIGINT,
    p_request_key UUID,
    p_items JSONB
)
RETURNS BIGINT
LANGUAGE plpgsql
AS $$
DECLARE
    v_order_id BIGINT;
    v_existing_order_id BIGINT;
    v_existing_customer_id BIGINT;
    v_existing_payload JSONB;
    v_problem_sku TEXT;
    v_total NUMERIC(14, 2);
    v_updated_count BIGINT;
    v_item_count BIGINT;
BEGIN
    IF p_customer_id IS NULL THEN
        RAISE EXCEPTION 'customer_id is required'
            USING ERRCODE = '22023';
    END IF;

    IF p_request_key IS NULL THEN
        RAISE EXCEPTION 'request_key is required'
            USING ERRCODE = '22023';
    END IF;

    IF p_items IS NULL THEN
        RAISE EXCEPTION 'items payload is required'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_typeof(p_items) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION 'items must be a JSON array'
            USING ERRCODE = '22023';
    END IF;

    IF jsonb_array_length(p_items) = 0 THEN
        RAISE EXCEPTION 'order must contain at least one item'
            USING ERRCODE = '22023';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM jsonb_array_elements(p_items) AS e(value)
        WHERE jsonb_typeof(e.value) IS DISTINCT FROM 'object'
           OR jsonb_typeof(e.value -> 'sku') IS DISTINCT FROM 'string'
           OR NULLIF(btrim(e.value ->> 'sku'), '') IS NULL
           OR btrim(e.value ->> 'sku') <> (e.value ->> 'sku')
           OR jsonb_typeof(e.value -> 'quantity') IS DISTINCT FROM 'number'
    ) THEN
        RAISE EXCEPTION 'each item needs a non-empty SKU and numeric quantity'
            USING ERRCODE = '22023';
    END IF;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    WHERE x.quantity IS NULL
       OR x.quantity <= 0
       OR x.quantity <> round(x.quantity, 3)
       OR x.quantity >= 1000000000
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'invalid quantity for SKU %', v_problem_sku
            USING ERRCODE = '22023';
    END IF;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    GROUP BY x.sku
    HAVING count(*) > 1
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'duplicate SKU in request: %', v_problem_sku
            USING ERRCODE = '22023';
    END IF;

    INSERT INTO integrated_lab.orders (
        customer_id,
        request_key,
        request_payload,
        status
    )
    VALUES (
        p_customer_id,
        p_request_key,
        p_items,
        'pending'
    )
    ON CONFLICT (request_key) DO NOTHING
    RETURNING order_id INTO v_order_id;

    IF v_order_id IS NULL THEN
        SELECT order_id, customer_id, request_payload
        INTO v_existing_order_id, v_existing_customer_id, v_existing_payload
        FROM integrated_lab.orders
        WHERE request_key = p_request_key;

        IF NOT FOUND THEN
            RAISE EXCEPTION 'request key conflict; retry the transaction'
                USING ERRCODE = '40001';
        END IF;

        IF v_existing_customer_id <> p_customer_id
           OR v_existing_payload IS DISTINCT FROM p_items THEN
            RAISE EXCEPTION 'request key was already used with different input'
                USING ERRCODE = '22023';
        END IF;

        RETURN v_existing_order_id;
    END IF;

    PERFORM p.sku
    FROM integrated_lab.products AS p
    JOIN jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    ) ON x.sku = p.sku
    ORDER BY p.sku
    FOR SHARE OF p;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    LEFT JOIN integrated_lab.products AS p USING (sku)
    WHERE p.sku IS NULL
       OR NOT p.is_active
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'unknown or inactive product: %', v_problem_sku
            USING ERRCODE = 'P0001';
    END IF;

    PERFORM i.sku
    FROM integrated_lab.inventory AS i
    JOIN jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    ) ON x.sku = i.sku
    ORDER BY i.sku
    FOR UPDATE OF i;

    SELECT x.sku
    INTO v_problem_sku
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    LEFT JOIN integrated_lab.inventory AS i USING (sku)
    WHERE i.sku IS NULL
       OR i.quantity_on_hand < x.quantity
    ORDER BY x.sku
    LIMIT 1;

    IF FOUND THEN
        RAISE EXCEPTION 'missing or insufficient stock for SKU %', v_problem_sku
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO integrated_lab.order_items (
        order_id,
        line_no,
        sku,
        quantity,
        unit_price
    )
    SELECT
        v_order_id,
        row_number() OVER (ORDER BY x.sku)::INTEGER,
        x.sku,
        x.quantity,
        p.unit_price
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    JOIN integrated_lab.products AS p USING (sku)
    ORDER BY x.sku;

    SELECT round(COALESCE(sum(quantity * unit_price), 0), 2)
    INTO v_total
    FROM integrated_lab.order_items
    WHERE order_id = v_order_id;

    UPDATE integrated_lab.inventory AS i
    SET quantity_on_hand = i.quantity_on_hand - x.quantity,
        updated_at = clock_timestamp()
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    )
    WHERE i.sku = x.sku
      AND i.quantity_on_hand >= x.quantity;

    GET DIAGNOSTICS v_updated_count = ROW_COUNT;

    SELECT count(*)
    INTO v_item_count
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    );

    IF v_updated_count <> v_item_count THEN
        RAISE EXCEPTION 'stock changed while placing order; retry transaction'
            USING ERRCODE = '40001';
    END IF;

    INSERT INTO integrated_lab.inventory_movements (
        order_id,
        sku,
        quantity_change,
        movement_type
    )
    SELECT
        v_order_id,
        x.sku,
        -x.quantity,
        'sale'
    FROM jsonb_to_recordset(p_items) AS x(
        sku TEXT,
        quantity NUMERIC
    );

    UPDATE integrated_lab.orders
    SET total_amount = v_total,
        status = 'confirmed',
        confirmed_at = clock_timestamp()
    WHERE order_id = v_order_id;

    RETURN v_order_id;
END;
$$;
~~~

### 12.1. Các bước trong hàm

| Bước | Mục đích |
|---|---|
| Kiểm tra request key và JSON | Từ chối payload sai hoặc rỗng |
| Kiểm tra quantity và SKU trùng | Bảo vệ quy tắc đầu vào |
| INSERT orders với ON CONFLICT | Tạo đơn mới hoặc nhận diện retry |
| So sánh customer/payload khi retry | Không cho dùng lại key với nội dung khác |
| FOR SHARE trên products | Giữ trạng thái và giá sản phẩm ổn định trong lúc đặt |
| FOR UPDATE trên inventory | Khóa các hàng tồn kho cần trừ |
| Kiểm tra đủ hàng | Không chấp nhận SKU thiếu hoặc tồn không đủ |
| INSERT order_items | Ghi từng dòng và snapshot giá |
| UPDATE inventory | Trừ số lượng có điều kiện |
| INSERT inventory_movements | Ghi dấu vết mỗi lần trừ kho |
| UPDATE orders | Tính tổng và xác nhận đơn |

### 12.2. Vì sao khóa sản phẩm bằng FOR SHARE?

Hàm cần đọc is_active và unit_price. Khóa chia sẻ trên hàng products ngăn một transaction khác sửa hoặc xóa các hàng đó cho tới khi transaction đặt hàng kết thúc. Nhờ vậy, sản phẩm không bị vô hiệu hóa hoặc thay giá giữa lúc kiểm tra và lúc ghi snapshot.

### 12.3. Vì sao khóa tồn kho bằng FOR UPDATE?

Hai đơn hàng có thể cùng đọc một số lượng tồn. Nếu không khóa, cả hai có thể cùng thấy đủ hàng rồi cùng trừ, dẫn tới bán vượt tồn. FOR UPDATE khóa hàng tồn kho cho đến COMMIT/ROLLBACK.

Các SKU được khóa theo thứ tự tăng dần để giảm nguy cơ deadlock khi nhiều đơn cùng chứa một tập SKU nhưng đầu vào khác thứ tự.

### 12.4. Vì sao UPDATE còn có điều kiện quantity_on_hand >= quantity?

Đây là lớp bảo vệ bổ sung tại chính câu lệnh cập nhật. Dù đã kiểm tra và khóa trước đó, điều kiện này vẫn giúp phát hiện trường hợp số hàng được cập nhật ít hơn số mặt hàng yêu cầu. Hàm so sánh ROW_COUNT và báo lỗi để transaction rollback nếu bất biến không được giữ.

### 12.5. Idempotency và giao dịch

Nếu request key đã tồn tại:

- Cùng customer và cùng payload: trả lại order_id cũ, không trừ kho lần nữa.
- Khác customer hoặc payload: báo lỗi.
- Hai request cùng key đến đồng thời: UNIQUE trên request_key điều phối xung đột; request thứ hai chờ kết quả transaction đầu và sau đó đọc đơn đã tạo.

Ví dụ dùng mặc định READ COMMITTED. Với serialization failure hoặc deadlock, ứng dụng cần retry toàn bộ transaction bằng cùng request key.

Hàm là SECURITY INVOKER theo mặc định: role gọi hàm cần quyền thực hiện các thao tác trên những bảng lab. Hàm không tự COMMIT hoặc ROLLBACK; transaction thuộc quyền điều khiển của client gọi hàm. Trong production, nếu cần cấp quyền thực thi mà không cấp quyền ghi trực tiếp vào bảng, phải thiết kế SECURITY DEFINER với owner quyền tối thiểu và search_path cố định an toàn, sau khi review bảo mật.

Payload JSONB được so sánh theo cấu trúc, trong đó thứ tự phần tử của array có ý nghĩa. Bài lab yêu cầu retry gửi lại cùng payload theo cùng thứ tự. Nếu thứ tự mặt hàng không có ý nghĩa nghiệp vụ, ứng dụng nên chuẩn hóa/sắp xếp payload trước khi tạo request key và gửi request.

## 13. Gọi hàm trong transaction

Một request mẫu có hai mặt hàng:

- P-101: quantity 2.
- P-205: quantity 1.

Giá hiện tại trong seed là 850.000 và 420.000. Tổng dự kiến:

\[
2 \times 850.000 + 1 \times 420.000 = 2.120.000
\]

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    '11111111-1111-4111-8111-111111111111'::UUID,
    '[
        {"sku": "P-101", "quantity": 2},
        {"sku": "P-205", "quantity": 1}
    ]'::JSONB
) AS order_id;

COMMIT;
~~~

Nếu câu SELECT thành công, ghi lại order_id trả về. Nếu bất kỳ lỗi nào xuất hiện trong transaction, PostgreSQL đánh dấu transaction là aborted; chạy ROLLBACK trước khi thực hiện truy vấn tiếp theo trên session đó.

### 13.1. Dùng psql chạy file

Có thể lưu DDL, seed và lời gọi vào các file SQL riêng trong lab, sau đó chạy bằng:

~~~bash
psql -X -v ON_ERROR_STOP=1 -d database_lab -f place-order.sql
~~~

Tùy chọn -X không đọc cấu hình psql cá nhân; ON_ERROR_STOP yêu cầu dừng script khi có lỗi. Thay database_lab bằng database thực hành đã được cấp. Không ghi password vào dòng lệnh hoặc file script.

## 14. Kiểm tra đơn hàng và chi tiết

~~~sql
SELECT
    order_id,
    customer_id,
    request_key,
    status,
    total_amount,
    created_at,
    confirmed_at
FROM integrated_lab.orders
WHERE request_key = '11111111-1111-4111-8111-111111111111';
~~~

Xem các dòng chi tiết:

~~~sql
SELECT
    oi.order_id,
    oi.line_no,
    oi.sku,
    p.product_name,
    oi.quantity,
    oi.unit_price,
    round(oi.quantity * oi.unit_price, 2) AS line_amount
FROM integrated_lab.order_items AS oi
JOIN integrated_lab.products AS p USING (sku)
WHERE oi.order_id = (
    SELECT order_id
    FROM integrated_lab.orders
    WHERE request_key = '11111111-1111-4111-8111-111111111111'
)
ORDER BY oi.line_no;
~~~

Đối soát tổng:

~~~sql
SELECT
    o.order_id,
    o.total_amount,
    round(sum(oi.quantity * oi.unit_price), 2) AS calculated_total
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.request_key = '11111111-1111-4111-8111-111111111111'
GROUP BY o.order_id, o.total_amount;
~~~

Hai giá trị tổng phải bằng nhau. Nếu không, cần dừng triển khai và điều tra logic tính tiền, làm tròn hoặc dữ liệu chi tiết.

## 15. Kiểm tra tồn kho và movement

~~~sql
SELECT sku, quantity_on_hand, updated_at
FROM integrated_lab.inventory
ORDER BY sku;
~~~

Kết quả mong đợi sau lần đặt đầu tiên:

| SKU | Tồn ban đầu | Đã bán | Tồn còn lại |
|---|---:|---:|---:|
| P-101 | 10 | 2 | 8 |
| P-205 | 20 | 1 | 19 |
| P-310 | 5 | 0 | 5 |

Lịch sử biến động:

~~~sql
SELECT
    movement_id,
    order_id,
    sku,
    quantity_change,
    movement_type,
    created_at
FROM integrated_lab.inventory_movements
ORDER BY movement_id;
~~~

Mỗi SKU trong đơn có đúng một movement loại sale, với quantity_change âm. Nếu đơn rollback, các movement của đơn đó cũng rollback.

Trong một hệ thống đầy đủ, cần có số dư mở đầu hoặc sự kiện nhập kho ban đầu để tái dựng tồn từ movement. Bài lab khởi tạo tồn kho trực tiếp bằng seed, nên movement chỉ ghi các thay đổi phát sinh sau thời điểm khởi tạo.

## 16. Thử gửi lại cùng request: kiểm tra idempotency

Gọi lại đúng request key và đúng payload:

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    '11111111-1111-4111-8111-111111111111'::UUID,
    '[
        {"sku": "P-101", "quantity": 2},
        {"sku": "P-205", "quantity": 1}
    ]'::JSONB
) AS order_id;

COMMIT;
~~~

Kết quả phải trả cùng order_id như lần đầu. Kiểm tra:

~~~sql
SELECT count(*) AS order_count
FROM integrated_lab.orders
WHERE request_key = '11111111-1111-4111-8111-111111111111';

SELECT count(*) AS movement_count
FROM integrated_lab.inventory_movements
WHERE order_id = (
    SELECT order_id
    FROM integrated_lab.orders
    WHERE request_key = '11111111-1111-4111-8111-111111111111'
);
~~~

order_count phải bằng 1; số movement phải bằng số SKU trong đơn. Tồn kho không giảm thêm.

### 16.1. Dùng cùng key nhưng payload khác

Thử đổi quantity hoặc customer nhưng vẫn giữ request key cũ. Hàm phải báo lỗi và không tạo đơn mới, không trừ kho.

Một idempotency key đại diện cho một yêu cầu logic. Khi nội dung nghiệp vụ thay đổi, client phải tạo key mới.

## 17. Thử thiếu hàng và chứng minh rollback

P-310 có tồn kho ban đầu 5. Thử đặt quantity 99 bằng request key mới:

~~~sql
BEGIN;

SAVEPOINT before_insufficient_stock;

SELECT integrated_lab.place_order(
    1,
    '22222222-2222-4222-8222-222222222222'::UUID,
    '[
        {"sku": "P-310", "quantity": 99}
    ]'::JSONB
);

-- Hàm phải báo lỗi thiếu hàng.
-- Sau lỗi, transaction đang ở trạng thái aborted:
ROLLBACK TO SAVEPOINT before_insufficient_stock;

COMMIT;
~~~

Trong psql, lỗi được mong đợi sẽ xuất hiện tại SELECT. ROLLBACK TO SAVEPOINT đưa transaction về trạng thái trước lời gọi lỗi; sau đó COMMIT không có thay đổi của lần đặt thất bại.

Kiểm tra:

~~~sql
SELECT count(*) AS failed_order_count
FROM integrated_lab.orders
WHERE request_key = '22222222-2222-4222-8222-222222222222';

SELECT sku, quantity_on_hand
FROM integrated_lab.inventory
WHERE sku = 'P-310';
~~~

Kết quả mong đợi: failed_order_count = 0, tồn P-310 vẫn là 5 và không có inventory movement sale cho request thất bại.

### 17.1. Vì sao order không bị lưu dở dang?

Hàm đã INSERT orders trước khi kiểm tra đủ hàng, nhưng tất cả thao tác nằm trong cùng một câu gọi hàm và transaction. Khi hàm RAISE EXCEPTION, câu lệnh bị rollback; transaction bên ngoài được đánh dấu aborted cho tới khi rollback toàn bộ hoặc rollback về savepoint.

Không cần xóa thủ công hàng orders đã tạo dở; transaction bảo đảm nó không được commit.

## 18. Thử lỗi đầu vào và khóa ngoại

### 18.1. Quantity bằng 0

~~~sql
SELECT integrated_lab.place_order(
    1,
    '33333333-3333-4333-8333-333333333333'::UUID,
    '[{"sku": "P-101", "quantity": 0}]'::JSONB
);
~~~

Hàm phải từ chối trước khi tạo đơn.

### 18.2. SKU không tồn tại

~~~sql
SELECT integrated_lab.place_order(
    1,
    '44444444-4444-4444-8444-444444444444'::UUID,
    '[{"sku": "P-999", "quantity": 1}]'::JSONB
);
~~~

Hàm phải báo SKU không tồn tại hoặc không hoạt động; transaction không để lại đơn.

### 18.3. SKU lặp trong payload

~~~sql
SELECT integrated_lab.place_order(
    1,
    '55555555-5555-4555-8555-555555555555'::UUID,
    '[
        {"sku": "P-101", "quantity": 1},
        {"sku": "P-101", "quantity": 2}
    ]'::JSONB
);
~~~

Bài lab từ chối SKU trùng để quy tắc rõ ràng. Nếu nghiệp vụ cần hai dòng cùng SKU với giá/khuyến mãi khác nhau, hãy thay đổi mô hình và validation thay vì âm thầm gộp.

## 19. Mô phỏng hai giao dịch cạnh tranh tồn kho

Giả sử tồn kho P-101 còn 8 sau đơn đầu. Hai khách khác nhau cùng muốn mua 6 đơn vị. Mở hai session psql độc lập, cùng kết nối tới database lab.

### Session A

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'::UUID,
    '[{"sku": "P-101", "quantity": 6}]'::JSONB
);

-- Chưa COMMIT ngay; giữ transaction mở để quan sát Session B.
~~~

### Session B

~~~sql
BEGIN;

SELECT integrated_lab.place_order(
    1,
    'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'::UUID,
    '[{"sku": "P-101", "quantity": 6}]'::JSONB
);
~~~

Session B sẽ chờ khóa hàng inventory do Session A đang giữ.

Quay lại Session A:

~~~sql
COMMIT;
~~~

Session A xác nhận đơn và giảm tồn P-101 từ 8 xuống 2.

Sau khi A commit, Session B tiếp tục. Nó đọc số tồn mới và phát hiện chỉ còn 2, nên hàm báo thiếu hàng. Transaction B bị aborted; chạy:

~~~sql
ROLLBACK;
~~~

Kết quả cuối cùng: chỉ một đơn cạnh tranh được xác nhận, tồn kho còn 2, không có tồn kho âm.

### 19.1. Điều gì sẽ xảy ra nếu không khóa hàng?

Nếu cả hai transaction cùng đọc tồn 8, mỗi bên có thể cho rằng đủ hàng để bán 6. Nếu cập nhật không có điều kiện và không khóa phù hợp, hệ thống có thể ghi nhận tổng bán 12 trong khi chỉ có 8.

FOR UPDATE, kiểm tra tồn và UPDATE có điều kiện cùng phối hợp để bảo vệ bất biến. CHECK quantity_on_hand >= 0 là lớp phòng vệ bổ sung.

### 19.2. Vì sao khóa theo thứ tự SKU?

Giả sử giao dịch A đặt P-101 rồi P-205, còn B đặt P-205 rồi P-101. Nếu mỗi bên khóa theo thứ tự đầu vào, A có thể giữ P-101 chờ P-205 trong khi B giữ P-205 chờ P-101; đây là deadlock.

Hàm sắp xếp SKU trước khi khóa, giúp các transaction lấy khóa theo cùng thứ tự. Deadlock vẫn có thể xảy ra do các luồng khác hoặc các đối tượng khác, nên ứng dụng vẫn cần xử lý SQLSTATE 40P01 bằng cách retry toàn transaction khi phù hợp.

## 20. Quan sát transaction và session

Trong session thứ ba, xem các backend:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    xact_start,
    query_start,
    left(query, 180) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Khi Session B đang chờ khóa, có thể thấy wait event liên quan đến lock. Tên wait event cụ thể tùy phiên bản và tình huống.

Không kết thúc backend của người khác chỉ để làm bài lab. Hãy kết thúc transaction từ session đã mở nó bằng COMMIT hoặc ROLLBACK.

## 21. Kiểm tra các bất biến sau mỗi lần thử

### 21.1. Không có tồn kho âm

~~~sql
SELECT sku, quantity_on_hand
FROM integrated_lab.inventory
WHERE quantity_on_hand < 0;
~~~

Kết quả phải rỗng.

### 21.2. Không có đơn đã xác nhận thiếu chi tiết

~~~sql
SELECT o.order_id, o.status
FROM integrated_lab.orders AS o
LEFT JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.status = 'confirmed'
GROUP BY o.order_id, o.status
HAVING count(oi.line_no) = 0;
~~~

Kết quả phải rỗng.

### 21.3. Tổng tiền khớp chi tiết

~~~sql
SELECT
    o.order_id,
    o.total_amount,
    round(sum(oi.quantity * oi.unit_price), 2) AS detail_total
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE o.status = 'confirmed'
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> round(sum(oi.quantity * oi.unit_price), 2);
~~~

Kết quả phải rỗng.

### 21.4. Movement khớp với chi tiết đơn

~~~sql
SELECT
    oi.order_id,
    oi.sku,
    oi.quantity,
    im.quantity_change
FROM integrated_lab.order_items AS oi
LEFT JOIN integrated_lab.inventory_movements AS im
    ON im.order_id = oi.order_id
   AND im.sku = oi.sku
   AND im.movement_type = 'sale'
WHERE im.movement_id IS NULL
   OR im.quantity_change <> -oi.quantity;
~~~

Kết quả phải rỗng đối với các đơn được xử lý bởi hàm lab.

## 22. Chỉ mục và truy vấn vận hành

Các khóa chính và UNIQUE đã tạo index tương ứng. Bài lab bổ sung index cho các hướng truy vấn thường dùng:

| Index | Hỗ trợ |
|---|---|
| orders(customer_id, created_at DESC) | Lấy lịch sử đơn của khách |
| order_items(sku) | Tìm đơn chứa một SKU |
| inventory_movements(sku, created_at DESC) | Xem lịch sử biến động của SKU |
| UNIQUE orders(request_key) | Tìm request và ngăn đơn trùng |
| PRIMARY KEY inventory(sku) | Khóa và tra cứu tồn kho |

Ví dụ tìm các đơn có SKU:

~~~sql
SELECT DISTINCT o.order_id, o.created_at, o.status
FROM integrated_lab.orders AS o
JOIN integrated_lab.order_items AS oi USING (order_id)
WHERE oi.sku = 'P-101'
ORDER BY o.created_at DESC;
~~~

Xem kế hoạch:

~~~sql
EXPLAIN
SELECT order_id
FROM integrated_lab.order_items
WHERE sku = 'P-101';
~~~

Với bảng lab nhỏ, planner có thể chọn sequential scan vì chi phí thấp hơn. Điều đó không có nghĩa index sai; hãy đánh giá trên dữ liệu đủ lớn và workload thực tế. Không tạo index cho mọi cột một cách máy móc vì index làm tăng chi phí ghi và dung lượng lưu trữ.

## 23. Xử lý lỗi ở tầng ứng dụng

| SQLSTATE/loại lỗi | Cách xử lý gợi ý |
|---|---|
| 22023 — input không hợp lệ | Trả lỗi validation cho client |
| 23503 — foreign key violation | Kiểm tra tham chiếu/đồng bộ dữ liệu |
| 23505 — unique violation | Kiểm tra duplicate hoặc idempotency |
| 23514 — check violation | Kiểm tra bất biến dữ liệu |
| 40001 — serialization failure | Retry toàn transaction với cùng request key |
| 40P01 — deadlock detected | Retry toàn transaction có giới hạn và backoff |
| P0001 — lỗi nghiệp vụ trong ví dụ | Trả thông báo thiếu hàng/sản phẩm không bán |

Trong bài lab, hàm dùng P0001 cho SKU không tồn tại/không hoạt động hoặc thiếu tồn kho. Production nên định nghĩa quy ước lỗi nghiệp vụ ổn định ở tầng ứng dụng hoặc dùng mã lỗi riêng đã thống nhất.

### 23.1. Retry phải lặp lại toàn transaction

Khi gặp 40001 hoặc 40P01, không chỉ chạy lại câu UPDATE cuối. Cần rollback transaction lỗi và chạy lại toàn bộ thao tác nghiệp vụ bằng cùng request key. Idempotency key giúp request retry không tạo đơn hoặc trừ kho lặp khi lần trước đã commit nhưng phản hồi bị mất.

### 23.2. Không retry lỗi nghiệp vụ vô hạn

Thiếu hàng, SKU không hoạt động hoặc payload sai không tự hết khi gửi lại ngay. Trả kết quả phù hợp để người dùng điều chỉnh đơn hoặc chờ nhập kho.

## 24. Biến thể: giữ chỗ tồn kho trước khi thanh toán

Bài lab xác nhận đơn và trừ kho ngay. Một hệ thống thanh toán bất đồng bộ có thể cần trạng thái pending_payment và thời hạn giữ chỗ.

Khi đó, mô hình thường mở rộng:

1. Tạo đơn ở trạng thái chờ thanh toán.
2. Trừ số có thể bán hoặc tăng reserved_quantity trong cùng transaction.
3. Ghi movement loại reservation.
4. Khi thanh toán thành công, chuyển giữ chỗ thành xuất kho.
5. Khi thanh toán thất bại/hết hạn, giải phóng giữ chỗ trong transaction khác.
6. Dùng idempotency key cho callback thanh toán và sự kiện hết hạn.

Không dùng một cột quantity_on_hand duy nhất để lẫn lộn tồn thực tế, tồn đã giữ và tồn có thể bán. Một mô hình nhiều trạng thái cần định nghĩa bất biến rõ ràng, ví dụ:

\[
available = on\_hand - reserved
\]

Việc hủy đơn phải là một nghiệp vụ bù trừ có audit, không xóa lịch sử movement cũ.

## 25. Những lỗi thường gặp trong luồng tạo đơn và trừ kho

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Tạo orders rồi commit trước order_items | Đơn thiếu chi tiết | Một transaction cho toàn luồng |
| Trừ kho trước nhưng không ghi đơn | Mất tồn không truy vết | Cùng transaction |
| Chỉ SELECT kiểm tra tồn, không khóa | Hai đơn cùng bán một số hàng | FOR UPDATE và UPDATE có điều kiện |
| Không có CHECK tồn không âm | Dữ liệu kho có thể âm | CHECK quantity_on_hand >= 0 |
| Client gửi giá bán | Có thể sửa giá request | Lấy giá từ products và lưu snapshot |
| Retry tạo đơn mới | Trừ kho nhiều lần | request_key UNIQUE và idempotency |
| Cùng key nhưng payload khác | Trả nhầm đơn | So sánh customer và request_payload |
| SKU trùng trong request | Dòng hàng/quantity mơ hồ | Quy định rõ và validate |
| Không ghi inventory movement | Khó kiểm toán biến động | Sổ movement trong cùng transaction |
| Khóa hàng theo thứ tự đầu vào | Tăng nguy cơ deadlock | Khóa theo thứ tự SKU ổn định |
| Chỉ kiểm tra ở ứng dụng | Script/worker khác có thể ghi sai | Constraint tại database |
| Cập nhật giá sản phẩm sau khi đặt | Đơn cũ thay đổi tổng tiền khi JOIN | Lưu unit_price snapshot |
| Retry riêng câu UPDATE sau lỗi | Trạng thái transaction không nhất quán | Rollback và retry toàn transaction |
| Xóa đơn để hủy giao dịch | Mất dấu vết | Trạng thái hủy và movement bù trừ |

## 26. Bài tập thực hành mở rộng có đáp án

### Bài 1 — Xác định ranh giới transaction

Những thao tác nào phải thuộc cùng transaction khi đặt hàng trong bài lab?

**Đáp án:** Tạo orders, tạo order_items, trừ inventory, tạo inventory_movements và cập nhật trạng thái/tổng tiền của đơn. Tất cả phải cùng commit hoặc rollback.

### Bài 2 — Giá snapshot

Tại sao order_items lưu unit_price thay vì luôn JOIN products để lấy giá hiện tại?

**Đáp án:** Giá sản phẩm có thể thay đổi sau khi mua. Snapshot giữ giá đã chốt cho giao dịch lịch sử.

### Bài 3 — Khóa ngoại

Nếu customer_id không tồn tại, constraint nào ngăn tạo đơn không hợp lệ?

**Đáp án:** FOREIGN KEY từ orders.customer_id tới customers.customer_id.

### Bài 4 — Số lượng hợp lệ

Vì sao quantity cần NOT NULL và CHECK quantity > 0?

**Đáp án:** NOT NULL ngăn thiếu số lượng; CHECK ngăn số lượng bằng hoặc nhỏ hơn 0.

### Bài 5 — Tồn kho

Vì sao inventory.quantity_on_hand cần CHECK không âm dù hàm đã kiểm tra đủ hàng?

**Đáp án:** Constraint là lớp bảo vệ ở database cho mọi luồng ghi, kể cả script hoặc ứng dụng khác không gọi hàm đặt hàng.

### Bài 6 — FOR UPDATE

Hai đơn cùng muốn mua 6 sản phẩm khi tồn chỉ còn 8. FOR UPDATE giúp gì?

**Đáp án:** Một transaction khóa hàng tồn trước; transaction kia phải chờ và sau commit sẽ thấy số tồn đã giảm, nên không thể cùng bán vượt số lượng.

### Bài 7 — Khóa theo thứ tự

Vì sao hàm khóa các SKU theo thứ tự tăng dần?

**Đáp án:** Các transaction lấy nhiều khóa theo cùng thứ tự giúp giảm nguy cơ deadlock do thứ tự khóa ngược nhau.

### Bài 8 — Idempotency

Client gửi lại cùng request key và cùng payload sau timeout. Hệ thống phải làm gì?

**Đáp án:** Trả lại order_id đã tạo, không thêm order/items/movement mới và không trừ kho lần nữa.

### Bài 9 — Key bị tái sử dụng

Cùng request key nhưng quantity khác. Có nên trả đơn cũ không?

**Đáp án:** Không. Phải báo xung đột vì một idempotency key chỉ đại diện một payload logic.

### Bài 10 — Rollback

Hàm đã INSERT orders rồi phát hiện thiếu hàng. Vì sao đơn không còn trong bảng sau rollback?

**Đáp án:** INSERT và kiểm tra nằm trong cùng transaction; exception làm statement thất bại và transaction rollback, nên hàng chưa commit bị loại bỏ.

### Bài 11 — Inventory movement

Tại sao ghi quantity_change âm khi bán hàng?

**Đáp án:** Movement biểu diễn chiều thay đổi tồn. Giá trị âm thể hiện xuất kho; nhập kho có thể ghi số dương.

### Bài 12 — Đối soát

Cần so sánh tổng tiền orders với giá trị nào?

**Đáp án:** Tổng các quantity nhân unit_price của order_items, được làm tròn theo quy tắc tiền tệ đã chọn.

### Bài 13 — SQLSTATE 40001

Khi nhận serialization failure, có nên chỉ chạy lại câu UPDATE tồn kho không?

**Đáp án:** Không. Rollback và retry toàn bộ transaction để mọi bước được thực hiện trên một lần thử nhất quán.

### Bài 14 — Deadlock

Hai transaction khóa SKU theo thứ tự ngược nhau có thể gây ra lỗi gì?

**Đáp án:** Deadlock, PostgreSQL sẽ hủy một transaction. Ứng dụng cần xử lý lỗi và có thể retry toàn transaction.

### Bài 15 — JSONB request

Vì sao request_items có thể dùng JSONB nhưng order_items vẫn là bảng quan hệ?

**Đáp án:** JSONB thuận tiện làm định dạng payload đầu vào và so sánh idempotency; bảng quan hệ mới thực thi FK, UNIQUE, kiểu dữ liệu và truy vấn từng dòng.

### Bài 16 — ON DELETE

Có nên xóa sản phẩm đang được order_items tham chiếu không?

**Đáp án:** Trong bài lab, ON DELETE RESTRICT ngăn việc đó để bảo vệ lịch sử đơn hàng.

### Bài 17 — Giao dịch thất bại

Sau khi câu lệnh lỗi trong transaction tường minh, tại sao cần ROLLBACK hoặc ROLLBACK TO SAVEPOINT?

**Đáp án:** PostgreSQL đánh dấu transaction aborted; các câu lệnh tiếp theo không thể tiếp tục bình thường cho tới khi rollback.

### Bài 18 — Hủy đơn

Có nên xóa inventory_movements cũ khi khách hủy đơn không?

**Đáp án:** Không. Ghi movement bù trừ và chuyển trạng thái đơn theo nghiệp vụ để giữ audit trail.

### Bài 19 — Giữ chỗ hàng

Nếu thanh toán diễn ra bất đồng bộ, trừ tồn ngay có thể gây vấn đề gì?

**Đáp án:** Đơn có thể chưa thanh toán nhưng hàng đã bị xuất. Có thể cần mô hình reserved/available và luồng giải phóng giữ chỗ khi thanh toán thất bại hoặc hết hạn.

### Bài 20 — Kiểm tra cuối

Nêu bốn bất biến cần kiểm tra sau khi chạy bài lab.

**Đáp án:** Tồn kho không âm; mỗi đơn confirmed có chi tiết; tổng tiền khớp chi tiết; mỗi dòng đơn có movement sale tương ứng với số lượng âm.

## 27. Checklist hoàn thành bài thực hành

1. Đã tạo schema lab và các bảng đúng quan hệ chưa?
2. Các PK, FK, UNIQUE, CHECK và NOT NULL có hoạt động không?
3. Seed customer, product và inventory đã được xác minh chưa?
4. Request có key duy nhất và payload hợp lệ không?
5. Quantity có dương và SKU có tồn tại/đang hoạt động không?
6. Hàm có khóa product và inventory theo thứ tự ổn định không?
7. Giá được lấy từ database và snapshot vào order_items chưa?
8. Tất cả dòng order_items đã được ghi trong transaction chưa?
9. Tồn kho đã giảm đúng số lượng chưa?
10. Mỗi dòng bán có inventory movement tương ứng chưa?
11. Tổng tiền orders có khớp tổng chi tiết không?
12. Đơn chỉ chuyển confirmed sau khi mọi bước thành công không?
13. Retry cùng key có trả lại đơn cũ và không trừ kho lần nữa không?
14. Cùng key nhưng payload khác có bị từ chối không?
15. Thiếu hàng có rollback toàn bộ thay đổi không?
16. Hai session cạnh tranh có ngăn bán vượt tồn không?
17. Deadlock/serialization failure có quy trình retry không?
18. Query vận hành có index phù hợp và được kiểm tra bằng EXPLAIN không?
19. Có giữ lịch sử movement khi hủy hoặc điều chỉnh đơn không?
20. Đã phân biệt mô hình trừ kho ngay với giữ chỗ chờ thanh toán chưa?

## 28. Ghi nhớ cốt lõi

**Tạo đơn hàng, ghi chi tiết và điều chỉnh tồn kho là một nghiệp vụ thống nhất.** Hãy thiết kế để tất cả thay đổi liên quan được commit cùng nhau hoặc rollback cùng nhau.

Trong PostgreSQL, bài thực hành dùng:

- PK/FK/UNIQUE/CHECK để bảo vệ cấu trúc và bất biến dữ liệu.
- order_items để lưu từng dòng và giá snapshot.
- inventory_movements để truy vết thay đổi kho.
- BEGIN/COMMIT/ROLLBACK để quản lý ranh giới nghiệp vụ.
- FOR UPDATE và UPDATE có điều kiện để xử lý cạnh tranh tồn kho.
- Khóa theo thứ tự ổn định để giảm deadlock.
- request_key UNIQUE và payload comparison để xử lý retry an toàn.
- Truy vấn đối soát để chứng minh đơn, chi tiết, tổng tiền và tồn kho nhất quán.

Khi hoàn thành bài lab, bạn không chỉ tạo được một đơn hàng mẫu mà còn hiểu cách database phối hợp transaction, constraint và row lock để bảo vệ dữ liệu trước lỗi và nhiều request đồng thời.
