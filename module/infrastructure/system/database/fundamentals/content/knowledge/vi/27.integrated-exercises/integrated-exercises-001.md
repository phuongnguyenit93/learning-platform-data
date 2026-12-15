# Phân tích yêu cầu và bất biến của hệ thống quản lý đơn hàng

> **Chương:** Thực hành tổng hợp  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một hệ thống quản lý đơn hàng có vẻ chỉ cần vài bảng: khách hàng, sản phẩm, đơn hàng và chi tiết đơn hàng. Nhưng khi hệ thống nhận nhiều yêu cầu cùng lúc, xử lý thanh toán qua dịch vụ bên ngoài, giữ hàng trong kho và cho phép hủy đơn, các câu hỏi quan trọng xuất hiện: hai khách hàng có thể cùng mua đơn vị hàng cuối cùng không? Một webhook thanh toán gửi lặp có làm đơn hàng bị xác nhận hai lần không? Hủy đơn hai lần có giải phóng tồn kho hai lần không? Tổng tiền có còn đúng nếu giá sản phẩm thay đổi sau khi đặt hàng?

Để trả lời, nhóm phát triển phải chuyển yêu cầu nghiệp vụ thành mô hình dữ liệu, quy tắc và **bất biến (invariant)** có thể kiểm tra. Bất biến là điều kiện phải luôn đúng ở mọi trạng thái đã commit của hệ thống. Một số bất biến có thể được bảo vệ bằng khóa chính, khóa ngoại, ràng buộc duy nhất và CHECK; một số cần transaction, khóa, điều kiện cập nhật hoặc logic nghiệp vụ; một số cần kiểm tra đối soát định kỳ.

Bài học dùng một cửa hàng trực tuyến giả định để thực hành trọn quy trình: xác định phạm vi, phân tích yêu cầu, mô hình hóa thực thể, viết bất biến, thiết kế schema quan hệ, tổ chức transaction, xử lý đồng thời, tạo chỉ mục, truy vấn và xây dựng kiểm thử. Mục tiêu là học cách suy luận từ nghiệp vụ tới database, không chỉ viết các câu SQL rời rạc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt yêu cầu chức năng, yêu cầu phi chức năng, quy tắc nghiệp vụ và bất biến dữ liệu.
2. Xác định tác nhân, use case, thực thể, quan hệ và vòng đời đơn hàng.
3. Viết bất biến dưới dạng điều kiện rõ ràng có thể kiểm tra.
4. Chọn cơ chế thực thi bất biến ở schema, transaction, ứng dụng hoặc quy trình đối soát.
5. Thiết kế schema quan hệ cho khách hàng, sản phẩm, tồn kho, đơn hàng, chi tiết và thanh toán.
6. Lưu snapshot giá tại thời điểm đặt hàng và tính tổng tiền nhất quán.
7. Dùng transaction và cập nhật có điều kiện để giữ tồn kho khi nhiều đơn được tạo đồng thời.
8. Thiết kế thao tác idempotent cho request lặp, hủy đơn và webhook thanh toán.
9. Chọn index theo truy vấn thực tế và đọc kế hoạch thực thi ở mức cơ bản.
10. Xây dựng bộ kiểm thử chức năng, ràng buộc, concurrency, lỗi và đối soát.

## 1. Bối cảnh và phạm vi bài toán

### 1.1. Hệ thống giả định

Một cửa hàng bán các khóa học và thiết bị học tập. Khách hàng có thể đặt nhiều sản phẩm trong một đơn. Mỗi sản phẩm có một giá bán và một lượng hàng trong kho. Khi khách đặt hàng, hệ thống giữ hàng để tránh bán vượt tồn. Dịch vụ thanh toán bên ngoài xử lý việc thu tiền. Nhân viên kho chỉ giao hàng sau khi đơn đã được thanh toán và xác nhận.

Để bài học tập trung vào các nguyên tắc database, ta đặt các giả định:

- Hệ thống dùng một kho hàng duy nhất.
- Mỗi đơn chỉ dùng một loại tiền tệ.
- Một sản phẩm chỉ xuất hiện tối đa một dòng trong một đơn; số lượng được ghi trong dòng đó.
- Giá và tên sản phẩm được chụp lại tại thời điểm đặt hàng.
- Đơn hàng được tạo trong trạng thái chờ thanh toán.
- Hàng được giữ trong kho khi đơn được tạo thành công.
- Thanh toán được xử lý qua dịch vụ bên ngoài và có thể gửi thông báo lặp.
- Hủy đơn chỉ được phép trước khi đơn chuyển sang trạng thái đã giao.
- Bài học không xử lý thuế, phí vận chuyển, hoàn tiền một phần, nhiều kho hoặc nhiều lần giao.

Các giả định này là một phần của mô hình. Nếu nghiệp vụ thay đổi, ví dụ có nhiều kho hoặc một đơn được giao nhiều đợt, schema và bất biến phải được xem xét lại.

### 1.2. Tác nhân

| Tác nhân | Mục tiêu | Hành động chính |
|---|---|---|
| Khách hàng | Mua sản phẩm và theo dõi đơn | Tạo đơn, xem đơn, yêu cầu hủy |
| Dịch vụ đơn hàng | Điều phối nghiệp vụ | Kiểm tra yêu cầu, tạo đơn, giữ hàng |
| Dịch vụ thanh toán | Thu tiền và báo kết quả | Tạo payment intent, gửi webhook |
| Nhân viên kho | Giao sản phẩm | Xác nhận xuất kho, hoàn tất giao |
| Nhân viên hỗ trợ | Xử lý yêu cầu khách hàng | Tra cứu, hỗ trợ hủy theo quyền |
| Quản trị viên | Quản lý danh mục và vận hành | Cập nhật sản phẩm, kiểm kê, đối soát |

Không nên dùng một tài khoản database siêu quyền cho tất cả tác nhân. Các dịch vụ và vai trò cần quyền phù hợp với công việc của mình.

### 1.3. Các use case trong phạm vi

1. Khách hàng gửi yêu cầu tạo đơn với một hoặc nhiều sản phẩm.
2. Hệ thống xác minh khách hàng, sản phẩm đang bán và số lượng hợp lệ.
3. Hệ thống kiểm tra và giữ đủ hàng cho toàn bộ đơn.
4. Hệ thống ghi đơn và các dòng chi tiết trong cùng transaction.
5. Hệ thống khởi tạo quy trình thanh toán.
6. Hệ thống nhận kết quả thanh toán và xác nhận đơn.
7. Nhân viên kho hoàn tất giao hàng.
8. Khách hàng hủy đơn trước khi giao; hệ thống giải phóng phần hàng đã giữ.
9. Nhân viên hỗ trợ tra cứu lịch sử và trạng thái đơn.

### 1.4. Ngoài phạm vi

Các chức năng như tìm kiếm sản phẩm, khuyến mãi phức tạp, thuế theo vùng, đổi trả, hoàn tiền một phần, chia đơn qua nhiều kho và kế toán tổng hợp có thể được bổ sung sau. Không nên âm thầm đưa các quy tắc này vào schema khi chưa có yêu cầu và quyết định nghiệp vụ.

## 2. Phân tích yêu cầu

### 2.1. Yêu cầu chức năng

| ID | Yêu cầu | Kết quả cần quan sát |
|---|---|---|
| FR-01 | Khách hàng tạo đơn có ít nhất một sản phẩm | Đơn và các dòng chi tiết được lưu cùng transaction |
| FR-02 | Số lượng mỗi dòng phải là số nguyên dương | Yêu cầu sai bị từ chối |
| FR-03 | Chỉ bán sản phẩm đang hoạt động | Sản phẩm ngừng bán không thể thêm vào đơn mới |
| FR-04 | Không giữ nhiều hàng hơn số lượng còn có thể bán | Tồn kho không âm và không bị over-reserve |
| FR-05 | Giá đơn là giá tại thời điểm đặt | Giá sản phẩm thay đổi sau đó không sửa lịch sử đơn |
| FR-06 | Khách có thể tra cứu đơn của mình | Kết quả chỉ thuộc đúng khách hàng được xác thực |
| FR-07 | Đơn được xác nhận sau khi thanh toán thành công | Trạng thái chỉ chuyển theo luồng được phép |
| FR-08 | Đơn có thể hủy trước khi giao | Hàng đã giữ được giải phóng đúng một lần |
| FR-09 | Webhook lặp không tạo tác động lặp | Cùng một sự kiện thanh toán chỉ được áp dụng một lần |
| FR-10 | Hệ thống có thể đối soát đơn, tiền và tồn kho | Có truy vấn và log phục vụ điều tra |

### 2.2. Yêu cầu phi chức năng

- **Tính toàn vẹn:** các khóa và quy tắc dữ liệu phải ngăn trạng thái không hợp lệ.
- **Tính nhất quán:** một đơn không được ghi một nửa; giữ hàng và ghi chi tiết phải thành công cùng nhau.
- **Tính sẵn sàng:** lỗi dịch vụ thanh toán không được làm mất đơn đã ghi.
- **Hiệu năng:** tra cứu đơn theo khách và thời gian phải có độ trễ phù hợp với tải dự kiến.
- **Bảo mật:** khách chỉ xem đơn của mình; thông tin thanh toán nhạy cảm không lưu tùy tiện.
- **Khả năng kiểm toán:** có thể tìm ai đã tạo, hủy hoặc xác nhận đơn.
- **Khả năng phục hồi:** backup có thể restore và dữ liệu có thể đối soát sau sự cố.
- **Khả năng mở rộng:** tăng số request đồng thời mà không bán vượt tồn kho.

### 2.3. Quy tắc nghiệp vụ và bất biến khác nhau thế nào?

Quy tắc nghiệp vụ mô tả cách hệ thống phải hành xử. Bất biến là điều kiện phải luôn đúng trong trạng thái dữ liệu đã commit.

Ví dụ:

- Quy tắc: khách được hủy đơn khi đơn chưa giao.
- Bất biến: một đơn ở trạng thái FULFILLED không thể chuyển về CANCELLED.
- Quy tắc: hệ thống giữ hàng khi tạo đơn.
- Bất biến: 0 <= reserved_qty <= on_hand_qty cho mỗi sản phẩm.
- Quy tắc: giá tại thời điểm đặt được giữ nguyên.
- Bất biến: giá trong dòng đơn không tự thay đổi khi giá catalog thay đổi.

Một quy tắc có thể cần nhiều bất biến để bảo vệ. Ngược lại, một bất biến có thể được nhiều use case cùng dựa vào.

## 3. Mô hình hóa thực thể và quan hệ

### 3.1. Thực thể chính

| Thực thể | Vai trò | Thuộc tính tiêu biểu |
|---|---|---|
| Customer | Chủ sở hữu đơn | customer_id, email |
| Product | Danh mục sản phẩm | product_id, sku, name, price, currency, is_active |
| Inventory | Số lượng trong kho | product_id, on_hand_qty, reserved_qty |
| Order | Đơn của khách | order_id, customer_id, status, currency, created_at |
| OrderItem | Sản phẩm và số lượng trong đơn | order_id, product_id, quantity, unit_price |
| Payment | Lần xử lý thanh toán | payment_id, order_id, provider, status, amount |
| OutboxEvent | Sự kiện cần gửi ra hệ thống khác | event_id, aggregate_id, event_type, payload |

OrderItem là thực thể kết hợp giữa Order và Product. Nó lưu thêm số lượng, giá chụp tại thời điểm mua và tên sản phẩm tại thời điểm mua.

### 3.2. Quan hệ

- Một Customer có nhiều Order; mỗi Order thuộc một Customer.
- Một Order có một hoặc nhiều OrderItem.
- Một Product có thể xuất hiện trong nhiều OrderItem.
- Một Product có một bản ghi Inventory trong mô hình một kho.
- Một Order có thể có nhiều Payment attempt.
- Một Order có thể phát sinh nhiều OutboxEvent.

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : places
    ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    PRODUCT ||--|| INVENTORY : has
    ORDER ||--o{ PAYMENT : attempts
    PAYMENT ||--o{ PAYMENT_WEBHOOK_EVENT : receives
    ORDER ||--o{ OUTBOX_EVENT : emits

    CUSTOMER {
        bigint customer_id PK
        text email UK
    }
    PRODUCT {
        bigint product_id PK
        text sku UK
        text product_name
        numeric unit_price
        char currency
        boolean is_active
    }
    INVENTORY {
        bigint product_id PK,FK
        integer on_hand_qty
        integer reserved_qty
    }
    ORDER {
        bigint order_id PK
        bigint customer_id FK
        text status
        char currency
        text idempotency_key
    }
    ORDER_ITEM {
        bigint order_id PK,FK
        bigint product_id PK,FK
        integer quantity
        numeric unit_price
    }
    PAYMENT {
        bigint payment_id PK
        bigint order_id FK
        text provider
        text status
        numeric amount
    }
    PAYMENT_WEBHOOK_EVENT {
        text provider PK
        text provider_event_id PK
        bigint payment_id FK
        text event_type
    }
    OUTBOX_EVENT {
        bigint event_id PK
        bigint aggregate_id
        text event_type
    }
```

Sơ đồ cho thấy quan hệ logic. Một số điều kiện như “đơn phải có ít nhất một dòng” không được bảo đảm chỉ bằng đường nối trong ERD hoặc một CHECK đơn giản; cần thiết kế transaction và kiểm tra ở mức phù hợp.

### 3.3. Vòng đời đơn hàng

Trong mô hình cơ bản:

```mermaid
stateDiagram-v2
    [*] --> PENDING_PAYMENT
    PENDING_PAYMENT --> CONFIRMED: payment captured
    PENDING_PAYMENT --> CANCELLED: cancel or payment failed
    CONFIRMED --> FULFILLED: shipment completed
    CONFIRMED --> CANCELLED: approved cancellation before shipment
    CANCELLED --> [*]
    FULFILLED --> [*]
```

Trạng thái thanh toán là một vòng đời riêng. Ví dụ payment có thể là PENDING, AUTHORIZED, CAPTURED, FAILED hoặc REFUNDED. Không nên gộp mọi trạng thái thanh toán vào cột trạng thái đơn vì một đơn có thể có nhiều lần thử thanh toán.

## 4. Viết bất biến trước khi viết schema

Bất biến nên được viết thành câu có thể kiểm chứng. Tránh những câu mơ hồ như “đơn hàng phải hợp lệ” hoặc “tồn kho phải đúng”.

### 4.1. Danh sách bất biến

| ID | Bất biến | Ví dụ sai cần ngăn |
|---|---|---|
| INV-01 | Mỗi đơn tham chiếu một khách hàng tồn tại | Order trỏ tới customer không có |
| INV-02 | Mỗi đơn đã commit có ít nhất một dòng | Order rỗng |
| INV-03 | Số lượng dòng đơn là số nguyên lớn hơn 0 | Quantity bằng 0 hoặc âm |
| INV-04 | Giá chụp tại thời điểm mua không âm và không đổi theo giá catalog | Giá lịch sử bị sửa theo catalog |
| INV-05 | Tổng tiền đơn bằng tổng line total theo quy tắc làm tròn | Tổng đơn khác tổng chi tiết |
| INV-06 | Tồn kho đã giữ không âm và không vượt số lượng thực có | Reserved lớn hơn on-hand |
| INV-07 | Không bán vượt lượng hàng còn khả dụng | Hai đơn cùng lấy đơn vị cuối |
| INV-08 | Mỗi khách và idempotency key chỉ tạo một đơn cho cùng request | Retry tạo đơn trùng |
| INV-09 | Đơn chỉ xác nhận sau thanh toán được xác thực là thành công | Webhook giả hoặc sai số tiền xác nhận đơn |
| INV-10 | Một payment provider reference chỉ được ghi nhận một lần | Webhook lặp tạo payment trùng |
| INV-11 | Hủy đơn chỉ giải phóng hàng đã giữ một lần | Hủy lặp làm reserved âm |
| INV-12 | Đơn đã giao không thể quay về trạng thái chờ hoặc hủy | Lịch sử trạng thái lùi |
| INV-13 | Tiền tệ của các dòng, đơn và payment phải tương thích | Cộng USD với VND |
| INV-14 | Đơn đã commit có lịch sử thao tác quan trọng | Không thể điều tra ai hủy đơn |

### 4.2. Chuyển bất biến thành cơ chế bảo vệ

Không phải bất biến nào cũng đặt được trong một CHECK.

| Bất biến | Cơ chế ưu tiên | Lý do |
|---|---|---|
| Khóa đơn/khách hợp lệ | FOREIGN KEY | Kiểm tra tham chiếu ngay trong DBMS |
| Quantity dương | CHECK | Điều kiện trên một hàng |
| SKU/email không trùng | UNIQUE | DBMS xử lý cạnh tranh chính xác |
| Reserved trong giới hạn | CHECK | Điều kiện trên cùng hàng inventory |
| Đơn có ít nhất một item | Transaction/service hoặc deferred constraint trigger | Cần kiểm tra sự tồn tại ở bảng khác khi commit |
| Tổng tiền bằng tổng dòng | Tính trong transaction và đối soát | Là điều kiện tổng hợp qua nhiều hàng |
| Không over-reserve | UPDATE có điều kiện trong transaction | Cần đồng bộ khi nhiều request cạnh tranh |
| Request không tạo đơn trùng | UNIQUE idempotency key | Bảo vệ cả khi nhiều request đến đồng thời |
| Trạng thái chỉ đi theo cạnh hợp lệ | UPDATE có điều kiện hoặc transition table | Cần kiểm tra trạng thái trước và sau |
| Webhook không áp dụng lặp | UNIQUE event/provider reference và xử lý idempotent | Nhà cung cấp có thể retry |
| Actor và lịch sử | Audit/outbox và quyền append-only | Cần ngữ cảnh và dấu vết |

Nguyên tắc: dùng ràng buộc database cho điều kiện dữ liệu có thể biểu diễn tại DBMS; dùng transaction và điều kiện cập nhật cho quy tắc nhiều bước; dùng đối soát cho các invariant tổng hợp hoặc kiểm tra xuyên hệ thống.

## 5. Thiết kế schema quan hệ

Ví dụ dưới đây dùng PostgreSQL. Đây là schema học tập có chủ đích đơn giản hóa; hệ thống thật cần bổ sung địa chỉ giao hàng, thuế, phí, hoàn tiền, nhiều kho và chính sách lưu trữ nếu nghiệp vụ yêu cầu.

### 5.1. Bảng khách hàng và sản phẩm

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (product_id, currency)
);
```

NUMERIC phù hợp với giá tiền vì biểu diễn decimal chính xác theo precision/scale. Không dùng FLOAT cho phép tính tiền cần chính xác thập phân.

### 5.2. Bảng tồn kho

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id) ON DELETE RESTRICT,
    on_hand_qty INTEGER NOT NULL CHECK (on_hand_qty >= 0),
    reserved_qty INTEGER NOT NULL DEFAULT 0
        CHECK (reserved_qty >= 0),
    CHECK (reserved_qty <= on_hand_qty)
);
```

Số lượng có thể bán được là:

```text
available_qty = on_hand_qty - reserved_qty
```

CHECK bảo vệ điều kiện trên cùng hàng. Nó không tự giải quyết race condition nếu ứng dụng đọc số lượng khả dụng rồi cập nhật bằng một câu lệnh khác. Phần transaction sẽ xử lý điều đó.

### 5.3. Bảng đơn hàng

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING_PAYMENT',
            'CONFIRMED',
            'CANCELLED',
            'FULFILLED'
        )),
    currency CHAR(3) NOT NULL
        CHECK (currency ~ '^[A-Z]{3}$'),
    idempotency_key TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, idempotency_key),
    UNIQUE (order_id, currency)
);
```

Khóa duy nhất theo khách hàng và idempotency key giúp nhận diện request retry. Ứng dụng cần lưu hoặc tính request fingerprint để phát hiện trường hợp cùng key nhưng payload khác; không được trả lại đơn cũ cho một yêu cầu có nội dung khác mà không kiểm tra.

### 5.4. Bảng chi tiết đơn hàng

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    product_name_at_order TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id, currency)
        REFERENCES orders(order_id, currency) ON DELETE RESTRICT,
    FOREIGN KEY (product_id, currency)
        REFERENCES products(product_id, currency) ON DELETE RESTRICT
);
```

Hai khóa ngoại ghép bảo đảm tiền tệ của dòng khớp với đơn và sản phẩm. Cặp product_id/currency có UNIQUE ở bảng products để làm đích tham chiếu của khóa ngoại ghép; product_id vẫn là khóa chính. product_name_at_order và unit_price là snapshot lịch sử; nếu tên hoặc giá catalog thay đổi, dòng đơn cũ vẫn giữ nội dung đã bán.

Khóa chính (order_id, product_id) thể hiện giả định một sản phẩm chỉ có một dòng trong một đơn. Nếu nghiệp vụ cho phép nhiều dòng cùng sản phẩm với giá/khuyến mãi khác nhau, cần một order_item_id riêng và quy tắc tổng hợp tương ứng.

### 5.5. Bảng thanh toán

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    provider TEXT NOT NULL,
    provider_reference TEXT,
    idempotency_key TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN (
            'PENDING',
            'AUTHORIZED',
            'CAPTURED',
            'FAILED',
            'REFUNDED'
        )),
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (order_id, currency)
        REFERENCES orders(order_id, currency) ON DELETE RESTRICT,
    UNIQUE (provider, provider_reference),
    UNIQUE (provider, idempotency_key)
);
```

Không lưu số thẻ đầy đủ, CVV hoặc thông tin xác thực thanh toán trong bảng này. Thường chỉ lưu tham chiếu do nhà cung cấp thanh toán trả về, số tiền, tiền tệ và trạng thái cần cho đối soát.

UNIQUE(provider, provider_reference) ngăn một tham chiếu thanh toán của nhà cung cấp được gắn vào nhiều hàng. Nếu provider_reference còn NULL trước khi provider trả kết quả, PostgreSQL cho phép nhiều NULL trong unique constraint mặc định; khi có reference, giá trị phải duy nhất.

### 5.6. Bảng nhận webhook thanh toán

Mỗi webhook đã xác thực cần được nhận diện duy nhất theo nhà cung cấp và event ID. Bảng riêng giúp xử lý retry mà không áp dụng cùng một sự kiện nhiều lần:

```sql
CREATE TABLE payment_webhook_events (
    provider TEXT NOT NULL,
    provider_event_id TEXT NOT NULL,
    payment_id BIGINT NOT NULL
        REFERENCES payments(payment_id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMPTZ,
    PRIMARY KEY (provider, provider_event_id)
);
```

Chỉ ghi event vào bảng xử lý sau khi xác minh chữ ký và ánh xạ được tới payment hợp lệ. Event không xác minh được cần được ghi vào security log hoặc luồng từ chối riêng, không coi là sự kiện thanh toán đáng tin.

### 5.7. Bảng outbox cho tích hợp

```sql
CREATE TABLE outbox_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMPTZ
);
```

Outbox ghi sự kiện cần gửi sang dịch vụ khác trong cùng transaction với đơn hàng. Worker đọc các event chưa publish và gửi sau commit. Cơ chế này tránh tình trạng transaction DB commit nhưng việc gửi message thất bại trước khi được ghi nhận. Worker vẫn cần retry và idempotency vì publish có thể thành công nhưng cập nhật published_at thất bại.

### 5.8. Vì sao không lưu mọi thứ trong một bảng?

Nếu gộp khách hàng, đơn, sản phẩm, chi tiết, thanh toán và tồn kho vào một bảng rộng, thông tin khách/sản phẩm sẽ lặp lại, cập nhật dễ không nhất quán và các quan hệ khó bảo vệ. Tách bảng theo thực thể giúp chuẩn hóa, đặt khóa và ràng buộc rõ hơn.

Một số snapshot như tên sản phẩm và giá tại thời điểm mua được giữ có chủ đích vì chúng mô tả sự kiện lịch sử, không phải bản sao vô tình của catalog hiện tại.

## 6. Tính tổng tiền và bảo toàn snapshot giá

### 6.1. Tổng đơn được tính từ dòng chi tiết

Với schema trên, tổng đơn là tổng line_total:

```sql
SELECT
    order_id,
    SUM(line_total) AS order_total,
    MIN(currency) AS currency
FROM order_items
WHERE order_id = $1
GROUP BY order_id;
```

Không dùng giá hiện tại trong products để tính lại đơn cũ. Nếu giá catalog đổi từ 100.00 lên 120.00, đơn được tạo khi giá 100.00 vẫn phải hiển thị giá 100.00 theo snapshot.

### 6.2. Nếu cần lưu order total

Một số hệ thống lưu thêm orders.total_amount để truy vấn nhanh hoặc giữ tổng đã chốt. Khi đó, tổng phải được tính và ghi trong cùng transaction với các dòng đơn. Không cho client tự gửi tổng tiền để database tin tưởng.

Nếu chọn lưu tổng, bổ sung cột trước khi dùng truy vấn đối soát:

```sql
ALTER TABLE orders
ADD COLUMN total_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
    CHECK (total_amount >= 0);
```

Sau khi tạo toàn bộ order_items, cập nhật tổng từ các dòng trong chính transaction đó:

```sql
UPDATE orders
SET total_amount = (
    SELECT COALESCE(SUM(line_total), 0)
    FROM order_items
    WHERE order_id = $1
)
WHERE order_id = $1;
```

Cần có đối soát:

```sql
SELECT
    o.order_id,
    o.total_amount,
    COALESCE(SUM(oi.line_total), 0) AS calculated_total
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY o.order_id, o.total_amount
HAVING o.total_amount <> COALESCE(SUM(oi.line_total), 0);
```

Truy vấn đối soát chỉ dùng khi đã chọn phương án lưu total_amount và áp dụng phần ALTER TABLE cùng logic cập nhật ở trên. Nếu không cần lưu tổng, bỏ truy vấn đối soát này và tính tổng từ order_items khi đọc.

### 6.3. Làm tròn và tiền tệ

Quy tắc làm tròn phải được xác định ở cấp nghiệp vụ. Ví dụ, làm tròn từng dòng rồi cộng có thể khác cộng số chính xác rồi làm tròn cuối cùng. Với nhiều loại tiền tệ, số chữ số thập phân có thể khác nhau. Bài học giả định một loại tiền và precision hai chữ số để đơn giản hóa; hệ thống thực tế cần currency metadata và quy tắc làm tròn rõ.

## 7. Transaction tạo đơn và giữ hàng

### 7.1. Vì sao phải cùng transaction?

Khi tạo đơn, hệ thống phải thực hiện nhiều thay đổi liên quan:

1. Tạo order.
2. Giữ hàng trong inventory.
3. Tạo order items với snapshot giá.
4. Ghi outbox event để khởi tạo thanh toán.
5. Commit tất cả như một đơn vị.

Nếu giữ hàng thành công nhưng insert order thất bại, số lượng reserved sẽ bị kẹt. Nếu tạo order thành công nhưng giữ hàng thất bại, khách có đơn mà không có hàng. Transaction giúp tất cả cùng commit hoặc cùng rollback.

### 7.2. Cập nhật tồn kho theo điều kiện nguyên tử

Không nên làm theo kiểu:

1. SELECT available_qty.
2. Ứng dụng thấy còn 1.
3. Hai request cùng đọc giá trị 1.
4. Cả hai cùng UPDATE reserved thêm 1.

Cách này có race condition. Thay vào đó, dùng một câu UPDATE có điều kiện:

```sql
UPDATE inventory
SET reserved_qty = reserved_qty + $2
WHERE product_id = $1
  AND $2 > 0
  AND on_hand_qty - reserved_qty >= $2
RETURNING product_id, on_hand_qty, reserved_qty;
```

DBMS khóa hàng cần cập nhật và đánh giá điều kiện trong quá trình thực thi. Nếu không có hàng được trả về, sản phẩm không tồn tại hoặc lượng hàng khả dụng không đủ; ứng dụng phải xử lý như một thất bại nghiệp vụ và rollback toàn đơn.

### 7.3. Trình tự tạo đơn nhiều sản phẩm

Một transaction ở tầng ứng dụng có thể thực hiện:

1. Xác thực customer từ danh tính đã đăng nhập.
2. Kiểm tra idempotency key và fingerprint request.
3. Tạo order ở trạng thái PENDING_PAYMENT.
4. Sắp xếp các product ID theo thứ tự tăng dần để giảm khả năng deadlock.
5. Với mỗi sản phẩm theo thứ tự ID, đọc tên/giá hiện tại bằng SELECT ... FOR SHARE và kiểm tra sản phẩm đang hoạt động; khóa hàng sản phẩm giữ giá ổn định trong transaction.
6. Giữ hàng bằng UPDATE có điều kiện.
7. Ghi order item với giá và tên snapshot.
8. Ghi outbox event yêu cầu khởi tạo thanh toán.
9. Commit.

Nếu bất kỳ dòng nào không đủ hàng hoặc sản phẩm không còn hoạt động, rollback toàn bộ transaction. Không để một đơn chỉ giữ được một phần sản phẩm trừ khi nghiệp vụ hỗ trợ backorder hoặc partial fulfillment một cách rõ ràng.

### 7.4. Ví dụ pseudo-code

```text
BEGIN;

INSERT INTO orders (
    customer_id, status, currency, idempotency_key, request_fingerprint
)
VALUES (
    authenticated_customer_id,
    'PENDING_PAYMENT',
    'VND',
    request_idempotency_key,
    server_calculated_request_fingerprint
)
RETURNING order_id;

FOR EACH requested line, ordered by product_id:
    Read active product name and price using SELECT ... FOR SHARE.
    If product is not active: ROLLBACK.

    Reserve requested quantity with conditional UPDATE.
    If no inventory row is returned: ROLLBACK.

    INSERT order_items with snapshot name, price and currency.

INSERT outbox_events for payment initiation.

COMMIT;
```

Đây là pseudo-code mô tả trình tự, không phải một thủ tục SQL có thể chạy nguyên văn. Trong code thật, phải dùng parameterized query, xử lý unique violation/idempotency và bảo đảm rollback trong mọi nhánh lỗi.

### 7.5. Idempotency khi client retry

Client có thể gửi lại request vì timeout dù server đã commit thành công. Unique (customer_id, idempotency_key) giúp không tạo đơn thứ hai.

Quy trình:

- Nếu key chưa tồn tại, tạo đơn và lưu fingerprint của payload theo thiết kế.
- Nếu key đã tồn tại và fingerprint giống nhau, trả lại kết quả của đơn cũ.
- Nếu key đã tồn tại nhưng payload khác, trả lỗi conflict.
- Không tạo đơn mới chỉ vì client không nhận được response lần đầu.

Unique constraint là hàng rào cuối cùng khi hai request cùng key tới đồng thời. Ứng dụng phải xử lý conflict bằng cách đọc lại đơn đã tạo.

## 8. Xử lý thanh toán và sự kiện ngoài database

### 8.1. Không giữ transaction mở khi gọi payment provider

Gọi API thanh toán có thể mất vài giây hoặc timeout. Không nên mở transaction DB, giữ khóa và connection trong lúc chờ mạng.

Luồng phù hợp:

1. Transaction tạo order, giữ hàng và ghi outbox event.
2. Commit.
3. Worker đọc outbox và gọi payment provider.
4. Worker lưu payment reference/trạng thái theo idempotency key.
5. Webhook được xác thực và xử lý trong transaction riêng.
6. Khi payment đã capture đúng số tiền/tiền tệ, chuyển order sang CONFIRMED.

### 8.2. Webhook có thể gửi lặp hoặc sai thứ tự

Nhà cung cấp có thể retry webhook khi không nhận được phản hồi. Có thể cùng một event đến nhiều lần hoặc event cũ đến sau event mới.

Thiết kế cần:

- Xác thực chữ ký webhook theo tài liệu provider.
- Lưu provider event ID với unique constraint.
- Chỉ áp dụng chuyển trạng thái hợp lệ.
- Xác minh payment reference, order, amount và currency.
- Ghi nhận event đã xử lý trong cùng transaction với thay đổi nội bộ.
- Có quy trình đối soát nếu event đến sai thứ tự hoặc bị thiếu.

Trong transaction xử lý một webhook đã xác thực, có thể thử ghi event bằng INSERT ... ON CONFLICT DO NOTHING RETURNING. Nếu không có hàng trả về, event ID đã được xử lý và handler có thể acknowledge duplicate mà không áp dụng lại nghiệp vụ. Nếu có hàng mới, tiếp tục kiểm tra payment, amount, currency và trạng thái; cập nhật payment, order cùng processed_at trong transaction đó. Nếu xử lý thất bại, rollback để không đánh dấu event đã hoàn tất khi thay đổi nghiệp vụ chưa commit.

Không tin một webhook chỉ vì request đến đúng endpoint. Không xác nhận đơn chỉ dựa vào order_id do client gửi.

### 8.3. Bảo vệ bất biến thanh toán

Trước khi xác nhận đơn, cần kiểm tra:

- Payment thuộc đúng order.
- Payment đã ở trạng thái capture thành công theo provider.
- Amount bằng tổng đơn theo quy tắc tiền tệ.
- Currency khớp.
- Event/provider reference chưa được áp dụng trước đó.
- Order hiện vẫn ở trạng thái cho phép xác nhận.

Nếu payment capture thành công sau khi đơn đã bị hủy, đây là tình huống cần quy trình xử lý/refund rõ ràng, không tự chuyển đơn đã hủy thành đơn bình thường.

## 9. Chuyển trạng thái và hủy đơn an toàn

### 9.1. Chuyển trạng thái bằng điều kiện

Không cho client gửi trực tiếp một giá trị status tùy ý. Ứng dụng nên yêu cầu chuyển từ trạng thái cụ thể sang trạng thái đích, và DB chỉ cập nhật nếu trạng thái hiện tại cho phép.

Ví dụ xác nhận đơn sau khi đã xác thực payment:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE order_id = $1
  AND status = 'PENDING_PAYMENT'
RETURNING order_id;
```

Nếu không có hàng được trả về, đơn không tồn tại hoặc đã chuyển trạng thái. Ứng dụng cần đọc trạng thái hiện tại và xử lý theo chính sách, không ghi đè mù.

### 9.2. Hủy đơn và giải phóng hàng đúng một lần

Hủy đơn cần cập nhật trạng thái và giải phóng reserved quantity trong cùng transaction:

```sql
BEGIN;

WITH cancelled AS (
    UPDATE orders
    SET status = 'CANCELLED',
        updated_at = CURRENT_TIMESTAMP,
        version = version + 1
    WHERE order_id = $1
      AND status IN ('PENDING_PAYMENT', 'CONFIRMED')
    RETURNING order_id
)
UPDATE inventory i
SET reserved_qty = i.reserved_qty - oi.quantity
FROM order_items oi
JOIN cancelled c ON c.order_id = oi.order_id
WHERE i.product_id = oi.product_id;

COMMIT;
```

CTE cancelled chỉ trả về order_id nếu trạng thái thực sự chuyển sang CANCELLED; vì vậy câu UPDATE inventory chỉ chạy cho đơn vừa được chuyển trạng thái. Nếu không có hàng được trả về, phần cập nhật inventory tác động zero rows. Nếu một phần thao tác thất bại, rollback cả transaction.

Điều kiện trạng thái khiến hai yêu cầu hủy đồng thời không cùng giải phóng hàng: chỉ một yêu cầu chuyển trạng thái thành công. Yêu cầu lặp sau đó thấy đơn đã CANCELLED và không làm thay đổi inventory.

### 9.3. Hoàn tất giao hàng

Khi kho xác nhận giao xong, transaction có thể:

1. Chuyển order từ CONFIRMED sang FULFILLED theo điều kiện và tăng version.
2. Giảm on_hand_qty và reserved_qty theo từng order item.
3. Ghi sự kiện audit/outbox.
4. Commit.

Điều kiện trên hàng inventory bảo đảm số lượng không âm. Nếu cập nhật bất kỳ sản phẩm nào thất bại, rollback toàn bộ bước hoàn tất. Với nhiều kho hoặc giao từng phần, cần mô hình shipment và reservation riêng.

## 10. Truy cập đồng thời và các race condition

### 10.1. Hai khách cùng mua đơn vị cuối

Giả sử on_hand_qty = 5, reserved_qty = 4; chỉ còn một sản phẩm khả dụng. Hai request cùng muốn giữ một sản phẩm.

Với câu UPDATE có điều kiện, một transaction cập nhật reserved từ 4 lên 5. Transaction còn lại sau khi chờ khóa sẽ đánh giá điều kiện on_hand_qty - reserved_qty >= 1 trên trạng thái mới và không cập nhật được.

Bất biến reserved_qty <= on_hand_qty được bảo vệ bởi cả điều kiện cập nhật lẫn CHECK constraint.

### 10.2. Deadlock khi đơn có nhiều sản phẩm

Hai transaction có thể khóa sản phẩm theo thứ tự ngược nhau:

- Transaction A khóa product 10 rồi chờ product 20.
- Transaction B khóa product 20 rồi chờ product 10.

Sắp xếp product ID và khóa theo cùng thứ tự làm giảm khả năng deadlock. Deadlock vẫn có thể xảy ra do các luồng khác; ứng dụng cần retry toàn transaction khi DBMS xác định transaction bị chọn làm deadlock victim, với giới hạn và backoff.

### 10.3. Optimistic concurrency cho chỉnh sửa dữ liệu

Với các thao tác chỉnh sửa đơn chưa thanh toán, có thể thêm version hoặc updated_at làm concurrency token:

```sql
UPDATE orders
SET updated_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE order_id = $1
  AND status = 'PENDING_PAYMENT'
  AND version = $2
RETURNING order_id, version;
```

Schema orders ở phần 5 đã có cột version. Nếu không có hàng được trả về, dữ liệu đã thay đổi hoặc trạng thái không còn cho phép sửa; ứng dụng yêu cầu tải lại và xử lý conflict.

### 10.4. Không dùng cache làm nguồn chân lý cho tồn kho

Cache có thể giúp hiển thị số lượng gần đúng, nhưng quyết định giữ hàng phải dựa trên thao tác nguyên tử tại database hoặc hệ thống inventory có cơ chế đồng bộ được thiết kế. Cache cũ không thể bảo đảm không over-sell.

## 11. Chỉ mục và truy vấn theo workload

Index cần xuất phát từ truy vấn mà hệ thống thường chạy. Mỗi index làm tăng dung lượng và chi phí ghi, vì vậy không tạo index tùy tiện cho mọi cột.

### 11.1. Các index gợi ý

```sql
CREATE INDEX idx_orders_customer_created
    ON orders (customer_id, created_at DESC);

CREATE INDEX idx_orders_pending_created
    ON orders (created_at)
    WHERE status = 'PENDING_PAYMENT';

CREATE INDEX idx_order_items_product
    ON order_items (product_id);

CREATE INDEX idx_payments_order_created
    ON payments (order_id, created_at DESC);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

Primary key và unique constraint đã tạo index tương ứng trong PostgreSQL; không cần tạo index trùng lặp trên cùng cột chỉ vì thấy cột đó quan trọng.

### 11.2. Truy vấn lịch sử đơn của khách

```sql
SELECT
    order_id,
    status,
    currency,
    created_at
FROM orders
WHERE customer_id = $1
ORDER BY created_at DESC
LIMIT 20;
```

Index (customer_id, created_at DESC) hỗ trợ lọc theo khách rồi sắp xếp theo thời gian.

### 11.3. Xem chi tiết đơn

```sql
SELECT
    o.order_id,
    o.status,
    o.currency,
    oi.product_id,
    oi.product_name_at_order,
    oi.quantity,
    oi.unit_price,
    oi.line_total
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.order_id = $1
  AND o.customer_id = $2
ORDER BY oi.product_id;
```

Điều kiện customer_id phải lấy từ danh tính đã xác thực ở server. Không chỉ tin customer ID do client gửi để tránh truy cập đơn của người khác.

### 11.4. Tìm đơn chờ thanh toán quá lâu

```sql
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PENDING_PAYMENT'
  AND created_at < CURRENT_TIMESTAMP - INTERVAL '15 minutes'
ORDER BY created_at;
```

Đây có thể là đầu vào cho job kiểm tra timeout. Trước khi tự hủy, job phải xác minh payment state để tránh hủy một đơn đã được provider capture nhưng webhook đến chậm.

### 11.5. Đọc query plan

Dùng EXPLAIN để xem DBMS dự định thực hiện truy vấn bằng cách nào; dùng EXPLAIN ANALYZE chỉ khi chấp nhận truy vấn thực sự chạy trên dữ liệu và môi trường phù hợp. Kiểm tra số hàng ước lượng, loại scan, join strategy, sort và thời gian. Index không bảo đảm luôn được dùng; optimizer chọn kế hoạch dựa trên statistics và chi phí ước tính.

## 12. Chuẩn hóa, snapshot và dữ liệu dẫn xuất

### 12.1. Chuẩn hóa dữ liệu danh mục

Thông tin khách hàng lưu một lần trong customers; thông tin sản phẩm hiện tại lưu trong products; quan hệ giữa đơn và sản phẩm nằm trong order_items. Điều này giảm cập nhật lặp và giúp ràng buộc dữ liệu.

### 12.2. Snapshot là chủ ý nghiệp vụ

Tên và giá trong order item là snapshot, không phải bản sao sai chuẩn hóa. Nó trả lời câu hỏi “khách đã mua mặt hàng nào với tên và giá nào tại thời điểm đặt?”.

Nếu chỉ lưu product_id rồi JOIN giá hiện tại, lịch sử hóa đơn có thể thay đổi khi catalog được cập nhật. Snapshot cần được bảo vệ để không bị sửa tùy tiện sau khi đơn được xác nhận.

### 12.3. Tổng tiền là dữ liệu dẫn xuất

Tổng đơn có thể tính từ SUM(line_total). Nếu lưu thêm tổng để tối ưu đọc, phải có một nguồn tính chuẩn, cập nhật trong transaction và job đối soát. Không để hai nơi tự cập nhật độc lập.

## 13. Bảo mật, quyền và audit

### 13.1. Phân quyền theo vai trò

| Vai trò | Quyền nghiệp vụ | Giới hạn |
|---|---|---|
| Order service | Tạo đơn, dòng đơn, giữ hàng | Không quản trị role hoặc schema |
| Payment worker | Đọc outbox, ghi payment event/trạng thái theo API | Không đọc thông tin không cần thiết |
| Warehouse service | Đọc đơn đã xác nhận, hoàn tất giao | Không tự sửa giá đã chốt |
| Customer API | Đọc đơn thuộc khách đã xác thực | Không truy cập đơn khách khác |
| Migration role | Thay đổi schema theo quy trình | Không dùng trong runtime |
| Auditor | Đọc lịch sử theo phạm vi | Không sửa/xóa audit |

### 13.2. Audit event

Các hành động như tạo đơn, hủy đơn, xác nhận thanh toán, điều chỉnh tồn kho và hoàn tất giao nên có audit event với actor, action, entity, timestamp, request ID và reason khi phù hợp.

Audit của thay đổi database quan trọng nên được ghi cùng transaction khi cần bảo đảm sự kiện và dữ liệu cùng commit. Event gửi sang hệ thống log ngoài có thể được chuyển qua outbox. Runtime thông thường không nên có quyền UPDATE/DELETE audit record.

### 13.3. Dữ liệu thanh toán và thông tin cá nhân

Chỉ lưu thông tin cần cho nghiệp vụ và đối soát. Không lưu CVV, mật khẩu thanh toán, token bí mật hoặc số thẻ đầy đủ trong bảng đơn hàng. Dùng payment reference do provider cấp và bảo vệ credential qua secret manager.

## 14. Kiểm thử bất biến và tình huống lỗi

### 14.1. Bộ test chức năng

| Test | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Tạo đơn hợp lệ | Khách tồn tại, sản phẩm active, đủ hàng | Order và items được commit |
| Đơn rỗng | Không có dòng sản phẩm | Bị từ chối |
| Quantity bằng 0 | Một dòng có quantity 0 | Bị CHECK/service từ chối |
| Sản phẩm không tồn tại | Product ID không hợp lệ | FK hoặc kiểm tra nghiệp vụ từ chối |
| Hết hàng | Số lượng yêu cầu lớn hơn available | Transaction rollback |
| Giá thay đổi | Catalog đổi giá sau khi đặt | Giá snapshot không đổi |
| Request retry | Cùng customer/key/payload | Trả lại cùng order |
| Idempotency conflict | Cùng key, payload khác | Trả conflict |
| Payment sai amount | Webhook amount khác order total | Không xác nhận đơn |
| Webhook lặp | Cùng provider event ID hai lần | Chỉ áp dụng một lần |
| Hủy lặp | Hủy cùng order nhiều lần | Reserved chỉ giảm một lần |
| Hủy đơn đã giao | Order ở FULFILLED | Bị từ chối |
| Truy cập chéo khách | Customer A yêu cầu order của B | Không trả dữ liệu |

### 14.2. Kiểm thử concurrency

Tạo tình huống tồn kho có một đơn vị khả dụng và gửi hai transaction cùng giữ một đơn vị. Kết quả hợp lệ là một transaction thành công, một transaction thất bại; reserved_qty không vượt on_hand_qty.

Kiểm thử thêm:

- Hai request cùng idempotency key.
- Hai đơn nhiều sản phẩm với thứ tự đầu vào khác nhau.
- Hủy và hoàn tất giao xảy ra đồng thời.
- Webhook capture tới cùng lúc với yêu cầu hủy.
- Retry sau deadlock hoặc serialization failure.

### 14.3. Kiểm thử fault injection

Mô phỏng lỗi tại các điểm:

- Sau khi tạo order nhưng trước khi giữ hàng.
- Sau khi giữ một sản phẩm nhưng sản phẩm tiếp theo hết hàng.
- Sau khi commit nhưng trước khi client nhận response.
- Sau khi publish event nhưng trước khi đánh dấu outbox đã publish.
- Webhook hợp lệ đến lặp lại.
- DB connection bị ngắt trong quá trình xử lý.

Kiểm tra transaction rollback, idempotency, retry và khả năng đối soát. Không giả định lỗi mạng đồng nghĩa transaction chưa commit.

## 15. Đối soát và giám sát sau triển khai

### 15.1. Đối soát tồn kho

Từ inventory, tính lượng khả dụng:

```sql
SELECT
    product_id,
    on_hand_qty,
    reserved_qty,
    on_hand_qty - reserved_qty AS available_qty
FROM inventory
ORDER BY product_id;
```

Cần đối chiếu reserved với các order item còn ở trạng thái giữ hàng. Nếu có sai lệch, không tự sửa số liệu bằng một UPDATE tùy tiện; hãy tìm nguyên nhân từ lịch sử reservation, hủy, giao hàng và sự kiện lỗi.

### 15.2. Tìm order thiếu dòng chi tiết

Nếu hệ thống đã commit order rỗng, bất biến INV-02 bị vi phạm:

```sql
SELECT o.order_id
FROM orders o
LEFT JOIN order_items oi ON oi.order_id = o.order_id
GROUP BY o.order_id
HAVING COUNT(oi.product_id) = 0;
```

Truy vấn này là kiểm tra đối soát; nó không thay thế việc ngăn order rỗng trong transaction tạo đơn.

### 15.3. Giám sát vận hành

Theo dõi:

- Số order tạo thành công/thất bại.
- Tỷ lệ hết hàng và lỗi reservation.
- Số payment pending quá lâu.
- Webhook duplicate, invalid signature và sai amount.
- Outbox backlog và thời gian publish.
- Deadlock, lock wait và transaction timeout.
- Query latency p95/p99.
- Số lần idempotency conflict.
- Sai lệch inventory/order/payment khi đối soát.

Các metric phải có nhãn phù hợp nhưng tránh đưa email, địa chỉ hoặc dữ liệu cá nhân vào label có cardinality cao.

## 16. Tình huống thực hành tổng hợp

### 16.1. Đề bài

Kho còn 5 chiếc sản phẩm P-100. Đã có 4 chiếc được giữ cho các đơn chưa giao. Hai khách hàng A và B gần như đồng thời đặt mỗi người một chiếc. Trong lúc đó, giá catalog tăng từ 100.000 lên 120.000 đồng. Một khách hàng gửi lại request do timeout. Sau đó payment provider gửi cùng webhook capture hai lần. Khách hàng A yêu cầu hủy đơn hai lần trước khi giao.

Hãy phân tích yêu cầu, xác định bất biến, đề xuất transaction và mô tả kết quả đúng.

### 16.2. Các câu hỏi cần giải quyết

1. Còn bao nhiêu sản phẩm khả dụng trước hai request?
2. Có thể cho cả A và B đặt thành công không?
3. Giá nào được lưu trong đơn nếu request được chấp nhận trước/sau khi catalog đổi giá?
4. Request retry của cùng khách có tạo order thứ hai không?
5. Webhook capture lặp có xác nhận đơn hai lần không?
6. Hủy đơn A hai lần có giải phóng hai đơn vị hàng không?
7. Những truy vấn hoặc metric nào giúp phát hiện sai lệch?

### 16.3. Kết quả mong đợi

- Ban đầu available = 5 - 4 = 1.
- Chỉ một trong hai request có thể giữ thành công chiếc cuối cùng; request còn lại bị từ chối hoặc được yêu cầu thử lại theo chính sách.
- Giá được chụp tại thời điểm transaction đọc/khóa giá sản phẩm theo quy tắc đã định; giá catalog thay đổi sau đó không sửa snapshot của đơn đã tạo.
- Cùng idempotency key và cùng payload trả về cùng order.
- Webhook được deduplicate bằng provider event ID/reference; trạng thái chỉ chuyển hợp lệ một lần.
- Chỉ lần hủy đầu tiên chuyển trạng thái và giải phóng reservation; lần thứ hai không thay đổi inventory.
- Đối soát inventory với các order còn giữ hàng và kiểm tra audit/outbox.

### 16.4. Tiêu chí chấm

| Tiêu chí | Điểm |
|---|---:|
| Xác định đúng tác nhân, yêu cầu và giả định | 10 |
| Viết bất biến rõ ràng, kiểm chứng được | 20 |
| Mô hình thực thể và quan hệ hợp lý | 15 |
| Chọn đúng constraint và kiểu dữ liệu | 15 |
| Transaction giữ hàng và idempotency đúng | 20 |
| Phân tích concurrency, webhook và hủy đơn | 10 |
| Đề xuất test, index và đối soát | 10 |
| **Tổng** | **100** |

## 17. Bài tập tự kiểm tra

**Câu 1.** Phân biệt yêu cầu chức năng, yêu cầu phi chức năng, quy tắc nghiệp vụ và bất biến.

**Câu 2.** Vì sao cần ghi rõ giả định một kho hàng và một loại tiền trong mô hình?

**Câu 3.** Xác định các thực thể chính và quan hệ giữa Order, OrderItem, Product và Inventory.

**Câu 4.** Viết một bất biến có thể bảo vệ bằng CHECK và một bất biến cần transaction.

**Câu 5.** Vì sao CHECK không thể đơn giản bảo đảm mỗi order có ít nhất một order item?

**Câu 6.** Vì sao OrderItem nên lưu snapshot tên và giá sản phẩm?

**Câu 7.** Vì sao dùng NUMERIC cho giá tiền thay vì FLOAT?

**Câu 8.** UNIQUE (customer_id, idempotency_key) giải quyết vấn đề nào? Cần kiểm tra thêm điều gì?

**Câu 9.** Vì sao không nên SELECT available quantity rồi UPDATE reserved trong hai bước độc lập?

**Câu 10.** Câu UPDATE tồn kho có điều kiện bảo vệ bất biến nào?

**Câu 11.** Vì sao nên khóa các product ID theo thứ tự ổn định khi tạo đơn nhiều sản phẩm?

**Câu 12.** Vì sao không nên gọi payment provider trong khi transaction DB đang mở?

**Câu 13.** Outbox pattern giải quyết vấn đề nào? Nó vẫn cần idempotency vì sao?

**Câu 14.** Vì sao webhook cần xác thực chữ ký, kiểm tra amount/currency và deduplicate event ID?

**Câu 15.** Làm thế nào để hủy đơn hai lần mà không giải phóng hàng hai lần?

**Câu 16.** Vì sao trạng thái payment nên tách khỏi trạng thái order?

**Câu 17.** Chọn index nào để hỗ trợ truy vấn lịch sử đơn của một khách theo thời gian?

**Câu 18.** Row count bằng nhau có đủ chứng minh dữ liệu sau migration đúng không?

**Câu 19.** Nêu ít nhất năm tình huống concurrency hoặc fault injection cần kiểm thử.

**Câu 20.** Với tồn kho 5 và reserved 4, hai khách cùng yêu cầu giữ một sản phẩm, kết quả đúng phải là gì? Giải thích.

### Đáp án gợi ý

1. Yêu cầu chức năng mô tả hành động; phi chức năng mô tả chất lượng/giới hạn; quy tắc nghiệp vụ mô tả cách xử lý; bất biến là điều kiện luôn đúng trong trạng thái đã commit.
2. Vì chúng giới hạn cardinality, tiền tệ và cách giữ hàng; nếu thay đổi, cần bổ sung mô hình nhiều kho hoặc quy tắc quy đổi.
3. Order có nhiều OrderItem; mỗi OrderItem tham chiếu một Product; Product có Inventory trong mô hình một kho.
4. CHECK: quantity > 0 hoặc reserved_qty <= on_hand_qty. Transaction: giữ đủ tồn kho và tạo toàn bộ order items cùng order.
5. CHECK chỉ kiểm tra biểu thức trên hàng hiện tại, không truy vấn bảng khác để đếm các dòng con khi commit.
6. Để lịch sử đơn giữ đúng tên và giá tại thời điểm mua dù catalog thay đổi.
7. NUMERIC lưu decimal theo precision/scale; FLOAT dùng số dấu phẩy động gần đúng và có thể gây sai số tiền.
8. Ngăn tạo nhiều order cho cùng request retry; cần so sánh fingerprint để cùng key nhưng payload khác bị conflict.
9. Hai transaction có thể cùng đọc một số lượng khả dụng rồi cùng giữ vượt tồn; phải dùng UPDATE nguyên tử có điều kiện hoặc cơ chế khóa phù hợp.
10. Ngăn reserved tăng vượt lượng available tại thời điểm cập nhật; CHECK còn bảo vệ reserved không vượt on_hand.
11. Để giảm nguy cơ hai transaction khóa cùng tập hàng theo thứ tự ngược và deadlock.
12. Vì gọi mạng có thể chậm hoặc timeout, giữ connection/lock lâu và không thể rollback tác động provider cùng transaction DB.
13. Outbox ghi ý định gửi cùng transaction dữ liệu; worker retry sau commit. Publish có thể thành công nhưng đánh dấu đã gửi thất bại, nên event có thể được gửi lại.
14. Để xác nhận nguồn gửi hợp lệ, số tiền/tiền tệ thuộc đúng đơn và event retry không áp dụng tác động nhiều lần.
15. Chỉ giải phóng hàng nếu UPDATE trạng thái từ trạng thái cho phép sang CANCELLED trả về một hàng; lần sau không thỏa điều kiện nên không trừ tiếp.
16. Một đơn có thể có nhiều payment attempt, authorization, capture, failure hoặc refund; hai vòng đời có quan hệ nhưng không đồng nhất.
17. (customer_id, created_at DESC) trên orders.
18. Không. Cần checksum, kiểm tra constraint/quan hệ, business invariant, sequence, truy vấn và hiệu năng.
19. Hai request mua đơn vị cuối, cùng idempotency key, deadlock nhiều sản phẩm, hủy và giao đồng thời, webhook lặp, lỗi sau commit trước response, publish outbox rồi lỗi cập nhật.
20. Chỉ một request được giữ chiếc cuối; request còn lại thất bại do điều kiện available không còn đúng. reserved_qty không vượt on_hand_qty.

## Ghi nhớ

- Bắt đầu từ tác nhân, yêu cầu, giả định và vòng đời nghiệp vụ trước khi thiết kế bảng.
- Viết bất biến thành điều kiện cụ thể; phân loại điều kiện nào dùng PK/FK/UNIQUE/CHECK, điều kiện nào cần transaction, concurrency control hoặc đối soát.
- OrderItem lưu snapshot giá/tên để bảo toàn lịch sử; tổng tiền phải có một nguồn tính chuẩn.
- Giữ hàng bằng UPDATE có điều kiện trong transaction; không dùng chuỗi SELECT rồi UPDATE tách rời để quyết định tồn kho.
- Idempotency key, webhook deduplication và chuyển trạng thái có điều kiện giúp request lặp không tạo tác động lặp.
- Không giữ transaction mở khi gọi dịch vụ thanh toán; dùng outbox để chuyển công việc sau commit.
- Kiểm thử race condition, rollback, retry, hủy lặp, webhook lặp và đối soát trước khi tin rằng bất biến được bảo vệ.
