# Biểu diễn chuẩn hóa trong lưu trữ và góc nhìn phục vụ đọc

## Mục tiêu bài học

Một hệ thống bán hàng cần lưu khách hàng, đơn hàng, các dòng sản phẩm và giá trị thanh toán. Để ghi dữ liệu chính xác, ta thường muốn tách các thực thể và quan hệ thành những bảng có trách nhiệm rõ ràng: thông tin khách hàng nằm ở bảng khách hàng, một đơn hàng có nhiều dòng hàng, mỗi dòng lưu giá và số lượng tại thời điểm giao dịch. Tuy nhiên, giao diện danh sách đơn hàng lại muốn hiển thị ngay **tên khách hàng, tổng tiền, số dòng và trạng thái** trên từng thẻ mà không phải tính lại những phép nối và tổng hợp phức tạp khi có hàng nghìn lượt đọc.

Hai nhu cầu này không cần dùng đúng một kiểu biểu diễn vật lý:

- **Mô hình lưu trữ chuẩn hóa** nhấn mạnh nguồn sự thật, các quan hệ và ràng buộc ghi đúng.
- **Góc nhìn phục vụ đọc** (*read model / read projection*) sắp dữ liệu theo truy vấn cụ thể, có thể chứa giá trị tổng hợp hoặc bản sao có chủ đích.
- Một phép biến đổi **tường minh và kiểm chứng được** nối hai mô hình.

Trong chương **Lưu trữ và truy vấn** của **Data Oriented Programming (DOP)**, thiết kế này minh họa tư duy **dữ liệu có hợp đồng**, **hàm biến đổi tách khỏi mô hình lưu trữ** và **trạng thái thay đổi được quản lý theo quyền sở hữu**. Nó cũng kết nối đến việc xử lý theo lô, bộ nhớ cục bộ, bố trí theo cột, ECS và SIMD: cấu trúc tối ưu cho một thao tác đọc/ghi không nhất thiết tối ưu cho mọi thao tác khác.

Sau bài học, bạn có thể:

1. Giải thích **chuẩn hóa** nhằm bảo vệ điều gì và vì sao mô hình đọc có thể **phi chuẩn hóa có chủ đích**.
2. Phân biệt **nguồn sự thật**, bảng quan hệ, phép JOIN, view thông thường, materialized view và bảng projection được duy trì riêng.
3. Thiết kế một mô hình đơn hàng với **giá lịch sử đúng**, khóa chính/ngoại, ràng buộc và truy vấn tổng hợp.
4. Xây một **read model theo nhu cầu** mà không nhân bản mọi trường một cách tùy tiện.
5. Giải thích đồng bộ projection **trong giao dịch** và **bất đồng bộ qua outbox**, kể cả độ trễ đọc và khả năng giao trùng.
6. Bảo vệ projection bằng **aggregate version**, khóa idempotency, điều kiện ghi cập nhật, tombstone và cơ chế rebuild.
7. Viết TypeScript thuần để chiếu bản ghi đơn hàng thành summary, kết hợp với góc nhìn khách hàng và giữ giá trị tiền chính xác.
8. Cân nhắc chỉ mục, phân trang, fan-out khi nguồn đổi, chi phí lưu thêm, độ trễ và tính nhất quán xuyên nhiều nguồn.
9. Biết khi nào truy vấn trực tiếp dữ liệu chuẩn hóa tốt hơn việc tạo projection, cũng như cách đo và kiểm thử quyết định đó.

> **Ví dụ:** SQL được trình bày theo cú pháp PostgreSQL để minh họa. Những cấu trúc như `NUMERIC`, `TIMESTAMPTZ`, `ON CONFLICT` hoặc hành vi materialized view có thể khác ở hệ quản trị khác. Ví dụ TypeScript dùng `bigint` cho tiền VND nhằm tránh mất độ chính xác nguyên, không hàm ý mọi hệ thống tài chính chỉ cần cộng số nguyên là đủ quy tắc nghiệp vụ.

## 1. Đặt bài toán theo hai loại truy cập

Giả sử hệ thống có các thao tác:

- **Ghi:** tạo khách hàng, thêm đơn, thêm các dòng, xác nhận đơn, đổi trạng thái.
- **Đọc chi tiết:** xem từng dòng hàng, giá tại thời điểm đặt hàng, SKU và thông tin liên quan.
- **Đọc danh sách:** lấy 50 đơn mới nhất đã xác nhận, mỗi đơn hiển thị tên khách, tổng tiền, số dòng, trạng thái.
- **Phân tích:** tính doanh thu theo ngày, số đơn theo trạng thái, giá trị trung bình, kiểm tra các nhóm khách hàng.

Mỗi loại truy cập có **mẫu dữ liệu và mức nhất quán** khác nhau.

| Truy cập | Trường chính cần dùng | Ưu tiên |
| --- | --- | --- |
| Xác nhận đơn hàng | `orderId`, `status`, `version`, các dòng | Ghi đúng, kiểm tra trạng thái |
| Xem một đơn | Các dòng, giá lịch sử, tên khách | Độ chính xác, truy vết |
| Trang danh sách | ID, tên khách, trạng thái, tổng, thời gian | Truy vấn nhanh, phân trang ổn định |
| Dashboard | Ngày, tổng, trạng thái | Tổng hợp nhiều dữ liệu, có thể dùng batch/columnar |
| Đổi tên khách hàng | Một bản ghi khách hàng | Không ghi sai hoặc nhân bản hàng loạt không cần thiết |

Nếu tối ưu **mô hình nguồn** theo trang danh sách bằng cách lưu tất cả thông tin vào mỗi đơn, ta phải giải quyết việc tên khách hàng được lặp ở hàng nghìn đơn. Nếu tối ưu **mọi truy vấn** bằng JOIN động, các truy vấn tổng hợp lớn có thể gây tải cao. Thiết kế tốt là chọn **một hợp đồng lưu trữ đúng**, sau đó tạo **những góc nhìn đọc cần thiết, có chi phí được công bố**.

## 2. Chuẩn hóa: dữ liệu nào là một sự thật độc lập?

Một mô hình quan hệ đơn giản:

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_LINES : contains
    PRODUCTS ||--o{ ORDER_LINES : referenced_by
    CUSTOMERS {
        bigint id PK
        text display_name
        bigint version
    }
    PRODUCTS {
        bigint id PK
        text sku
        text title
        bigint current_list_price_vnd
    }
    ORDERS {
        bigint id PK
        bigint customer_id FK
        text status
        bigint version
        timestamptz created_at
    }
    ORDER_LINES {
        bigint order_id FK
        int line_no PK
        bigint product_id FK
        int quantity
        bigint unit_price_vnd
    }
~~~

**Khách hàng** là một thực thể độc lập; tên khách hàng không phải thuộc tính do ID đơn hàng quyết định theo nghĩa một giá trị mới cần được lưu ở mỗi đơn. **Đơn hàng** mang thông tin trạng thái và quan hệ với khách. **Dòng hàng** mang số lượng và **giá đã chốt ở thời điểm lập đơn**.

### Phân biệt dữ liệu lặp với sự kiện lịch sử

Giả sử sản phẩm P-01 hiện niêm yết **150.000 VND**, nhưng một đơn hàng cũ đã chốt **120.000 VND** mỗi sản phẩm. Việc lưu `unit_price_vnd = 120000` trên `order_lines` không nhất thiết là “phi chuẩn hóa sai”; đó là **sự thật lịch sử của giao dịch**.

Nếu chỉ lưu `product_id` rồi lấy `products.current_list_price_vnd` mỗi khi tính tổng đơn cũ, khi giá sản phẩm đổi, tổng tiền của đơn đã xác nhận cũng có thể đổi theo — sai hợp đồng lịch sử.

Vì vậy:

- `products.current_list_price_vnd`: giá niêm yết hiện hành của sản phẩm.
- `order_lines.unit_price_vnd`: giá của **dòng hàng trong đơn cụ thể**.
- `order_summary.total_vnd`: giá trị **dẫn xuất** từ các dòng hàng theo định nghĩa tính tổng.

Ba khái niệm này khác nhau. Chuẩn hóa không có nghĩa cấm lưu mọi giá trị trông giống nhau, mà là **phân biệt nguồn sự thật và phụ thuộc dữ liệu**.

### Tư duy dependency thay vì chỉ đếm số bảng

Các quan hệ chức năng đơn giản:

~~~text
customer_id -> customer.display_name, customer.version
order_id -> customer_id, status, order.version, created_at
(order_id, line_no) -> product_id, quantity, unit_price_vnd
product_id -> sku, title, current_list_price_vnd
~~~

Một bảng chung chứa mọi trường sẽ lặp `display_name` ở từng dòng đơn. Điều này tạo ra *update anomaly*: đổi tên khách cần sửa nhiều dòng; sửa thiếu một dòng tạo nhiều tên cho cùng một khách. Chuẩn hóa giúp giảm những bất thường ấy bằng cách lưu sự thật ở **đúng chủ sở hữu**.

Chuẩn hóa quan hệ (ví dụ 1NF/2NF/3NF) là một hệ thống nguyên tắc riêng; **không nên suy rằng cứ tách nhiều bảng là đạt 3NF**, hay mọi giá trị dẫn xuất đều bị cấm lưu. Ta phải xem khóa, phụ thuộc hàm, ràng buộc miền và cách các phiên bản được quản lý.

## 3. Lược đồ lưu trữ chuẩn hóa: SQL và bất biến

Ví dụ DDL PostgreSQL:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0)
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    current_list_price_vnd BIGINT NOT NULL
        CHECK (current_list_price_vnd >= 0)
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    version BIGINT NOT NULL DEFAULT 1 CHECK (version > 0),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

**Những gì DB bảo vệ:**

- `PRIMARY KEY` đảm bảo một ID hoặc một cặp `(order_id, line_no)` không bị trùng.
- `FOREIGN KEY` ngăn dòng đơn trỏ tới đơn/sản phẩm không tồn tại theo quy tắc khóa ngoại.
- `CHECK` giới hạn miền giá trị và trạng thái.
- `NOT NULL` phân biệt trường bắt buộc với giá trị SQL NULL.

**Những gì DB chưa tự bảo vệ trong ví dụ:**

- `status` chỉ có thể chuyển từ `draft → confirmed` theo chính sách nào?
- Đơn `confirmed` có được sửa dòng sau khi xác nhận không?
- Tổng tiền của đơn có phải là tổng giá × số lượng không, có thuế/phí/giảm giá không?
- Quy tắc tăng `orders.version` có được thực thi mỗi khi dòng đơn đổi không?
- Một khách có được xem đơn của khách khác không? Cần kiểm tra phân quyền/tenant.
- Giá lịch sử và nguồn ngoại tệ có được lưu đủ đơn vị và điều kiện áp dụng không?

Những quy tắc này cần được hiện thực bằng **transaction/service policy, trigger hoặc ràng buộc bổ sung phù hợp**, không suy ra chỉ từ DDL.

### Dữ liệu minh họa

| Bảng | Dòng | Giá trị |
| --- | --- | --- |
| `customers` | 101 | Tên “Lan”, version 4 |
| `customers` | 102 | Tên “Minh”, version 2 |
| `products` | 201 | P-01, giá niêm yết hiện tại 150.000 VND |
| `products` | 202 | P-02, giá niêm yết 80.000 VND |
| `orders` | 9001 | Khách 101, confirmed, version 3 |
| `orders` | 9002 | Khách 102, confirmed, version 7 |
| `order_lines` | (9001, 1) | Sản phẩm 201, số lượng 2, **giá lịch sử 120.000** |
| `order_lines` | (9001, 2) | Sản phẩm 202, số lượng 1, giá lịch sử 80.000 |
| `order_lines` | (9002, 1) | Sản phẩm 201, số lượng 3, **giá lịch sử 50.000** |

Theo quy tắc ví dụ:

\[
\text{totalVnd}(o)
=
\sum_{\ell\in\text{lines}(o)}
\ell.\text{quantity}\times\ell.\text{unitPriceVnd}.
\]

Kết quả:

\[
\text{order 9001} = 2\times120{,}000+80{,}000=320{,}000.
\]

\[
\text{order 9002} = 3\times50{,}000=150{,}000.
\]

Tổng hai đơn xác nhận là **470.000 VND**, chưa xét thuế, chiết khấu, phí vận chuyển hay hoàn trả. Đừng tính theo giá niêm yết hiện tại thay cho `unit_price_vnd` của từng dòng.

## 4. Truy vấn trực tiếp dữ liệu nguồn bằng JOIN và aggregate

Một cách đọc danh sách là tính kết quả theo yêu cầu:

~~~sql
SELECT
    o.id AS order_id,
    o.customer_id,
    c.display_name AS customer_name,
    o.status,
    o.created_at,
    COUNT(ol.line_no) AS line_count,
    COALESCE(
        SUM(
            ol.quantity::NUMERIC * ol.unit_price_vnd::NUMERIC
        ),
        0
    ) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
LEFT JOIN order_lines AS ol ON ol.order_id = o.id
WHERE o.status = 'confirmed'
GROUP BY
    o.id, o.customer_id, c.display_name,
    o.status, o.created_at
ORDER BY o.created_at DESC, o.id DESC
LIMIT 50;
~~~

Điểm cần giải thích:

- `JOIN customers` lấy tên khách theo bản ghi nguồn hiện hành.
- `LEFT JOIN order_lines` cho phép đơn chưa có dòng vẫn xuất hiện, nếu miền chấp nhận điều đó.
- `COUNT(ol.line_no)` đếm **dòng**, không nhầm dòng không có dữ liệu do `LEFT JOIN` thành một dòng thật.
- `SUM(quantity::NUMERIC * unit_price_vnd::NUMERIC)` dùng kiểu `NUMERIC` để tránh dựa vào phép nhân `BIGINT` có thể tràn ở tổng rất lớn. Khi trả sang ứng dụng vẫn phải quyết định giới hạn miền và biểu diễn số.
- `COALESCE(..., 0)` là mặc định **hợp lệ cho tổng của tập dòng rỗng trong định nghĩa này**; không có nghĩa mọi `NULL` nghiệp vụ đều nên đổi thành số 0.
- `ORDER BY created_at DESC, id DESC` thêm khóa phụ để hai đơn trùng thời điểm có thứ tự ổn định phục vụ phân trang.

**Ưu điểm:** dữ liệu được đọc trực tiếp từ nguồn sự thật, ít rủi ro sai lệch do cache/projection không được cập nhật.

**Hạn chế có thể gặp:** truy vấn phải làm JOIN, nhóm và SUM nhiều dòng; khi lưu lượng tăng hoặc có nhiều filter, sort, aggregate, DB phải tiêu tốn CPU, I/O, memory và có thể cần index. Không phải mọi truy vấn trên dữ liệu chuẩn hóa đều chậm — hiệu quả phụ thuộc thống kê, chỉ mục, quy mô, query planner và tải hệ thống.

### Mức nhất quán phụ thuộc transaction

Một truy vấn đơn được thực thi theo mức isolation và snapshot của DB. Nếu một màn hình gọi **ba query riêng** tại ba thời điểm khác nhau, chúng có thể quan sát dữ liệu ở ba phiên bản khác nhau. Khi yêu cầu báo cáo chính xác về **cùng thời điểm**, cần xác định isolation/snapshot hoặc transaction thích hợp thay vì mặc định mọi lời gọi đọc đều nhất quán xuyên thời gian.

## 5. Read model: một góc nhìn khác được tạo từ cùng sự thật

Một trang danh sách đơn thường chỉ cần:

~~~ts
type OrderCard = Readonly<{
  orderId: string;
  customerName: string;
  status: "draft" | "confirmed" | "cancelled";
  createdAtMs: number;
  lineCount: number;
  totalVnd: string; // Chuỗi số nguyên thập phân ở JSON API.
}>;
~~~

Đây là một **hợp đồng đọc**, không bắt buộc là cấu trúc lưu trữ chính của đơn hàng. `totalVnd` có thể được tính sẵn để trang danh sách đọc nhanh. `customerName` có thể được nối vào lúc đọc từ một projection khách hàng hoặc chép sẵn vào mỗi thẻ, tùy mục tiêu.

Một kiến trúc:

~~~mermaid
flowchart LR
    A["Normalized write store"] --> B["Order summary projection"]
    A --> C["Customer card projection"]
    B --> D["Read-side JOIN / API"]
    C --> D
    D --> E["OrderCard DTO"]
    A --> F["Chi tiết đơn / kiểm toán"]
~~~

Trong ví dụ này, ta chọn **hai projection riêng**:

- `order_summary`: một hàng/đơn, chứa trạng thái, ID khách, ngày, tổng tiền, số dòng, `order_version`.
- `customer_card`: một hàng/khách, chứa tên hiển thị và `customer_version`.

Khi khách hàng đổi tên, chỉ phải cập nhật `customer_card` thay vì sửa hàng nghìn bản sao tên trong các đơn. Đổi lại, query danh sách vẫn cần một JOIN nhỏ giữa hai projection. **Tối ưu cho đọc không đồng nghĩa bắt buộc phải xóa mọi phép JOIN.**

### View, materialized view và bảng projection khác nhau

| Cơ chế | Cách có dữ liệu | Độ mới và chi phí |
| --- | --- | --- |
| **SQL view thông thường** | Lưu câu truy vấn logic; DB tính từ bảng nguồn khi đọc | Phản ánh dữ liệu theo snapshot truy vấn; vẫn có chi phí JOIN/aggregate |
| **Materialized view** | Lưu kết quả truy vấn đã tính | Nhanh cho một số query; cần refresh, có thể stale |
| **Bảng read projection** | Ứng dụng hoặc job cập nhật một bảng riêng | Có thể cập nhật incremental; phải quản lý đồng bộ, version, rebuild |
| **Cache** | Lưu kết quả để tái sử dụng, thường có TTL/invalidation | Có thể rất nhanh nhưng cần chính sách stale và miss |
| **Search index / hệ phân tích** | Dữ liệu được biến đổi để phục vụ filter, full-text, aggregation | Chi phí đẩy dữ liệu và độ trễ index, có thể eventual |

Mỗi cơ chế có semantics khác nhau. Ví dụ PostgreSQL materialized view không tự động cập nhật trên mỗi thay đổi của bảng nguồn; phải có chính sách refresh. Một bảng projection được duy trì bởi consumer cũng không tự đúng nếu consumer bỏ sót hoặc xử lý trùng event.

## 6. Thiết kế read projection không nhân bản quá mức

Một thiết kế PostgreSQL minh họa:

~~~sql
CREATE TABLE order_summary (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    order_version BIGINT NOT NULL CHECK (order_version > 0),
    status TEXT NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL,
    line_count INTEGER NOT NULL CHECK (line_count >= 0),
    total_vnd NUMERIC(24, 0) NOT NULL CHECK (total_vnd >= 0),
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE customer_card (
    customer_id BIGINT PRIMARY KEY,
    customer_version BIGINT NOT NULL CHECK (customer_version > 0),
    display_name TEXT NOT NULL CHECK (length(trim(display_name)) > 0),
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX order_summary_status_created_idx
    ON order_summary (status, created_at DESC, order_id DESC);
~~~

**Quan trọng:** đây là **lược đồ dẫn xuất**, không thay thế các ràng buộc của `orders`/`order_lines`/`customers`. Một read-side DB có thể không thiết lập khóa ngoại sang write store vì hai cơ sở dữ liệu có thể ở hai tiến trình/hệ thống khác nhau. Tính đúng của projection phải được đảm bảo bởi quy trình tạo/cập nhật, kiểm tra và đối soát.

### Query phục vụ danh sách

~~~sql
SELECT
    s.order_id,
    s.status,
    s.created_at,
    s.line_count,
    s.total_vnd,
    c.display_name AS customer_name
FROM order_summary AS s
JOIN customer_card AS c
    ON c.customer_id = s.customer_id
WHERE s.status = 'confirmed'
ORDER BY s.created_at DESC, s.order_id DESC
LIMIT 50;
~~~

So với truy vấn nguồn ở mục 4, đường đọc này **không cần SUM các dòng đơn** ở mỗi lần gọi. Nó chỉ đọc summary theo order và card theo customer. Tuy nhiên, phải trả chi phí xây/cập nhật projection, và phải có chính sách nếu `customer_card` còn thiếu hoặc chậm phiên bản.

### Khi nào lưu sẵn `customer_name` ngay trong `order_summary`?

Có thể hợp lý khi một read API có lưu lượng cực lớn và phép JOIN giữa hai projection được đo là nút thắt. Nhưng khi khách đổi tên:

- Nếu có 10.000 đơn, có thể cần cập nhật 10.000 bản sao tên.
- Phải xử lý update fan-out, retry, tiến độ cập nhật và trạng thái “một số đơn tên mới, một số đơn tên cũ”.
- Nếu giữ cả tên cũ với ý nghĩa **snapshot lúc đặt hàng**, đó lại là một trường nghiệp vụ khác, cần đặt tên rõ `customer_name_at_order_time`.

**Không đánh đồng “cần tên khách hiện tại” với “tên khách tại thời điểm giao dịch”.** Quy tắc lịch sử quyết định dữ liệu nào là nguồn sự thật và phải được giữ qua thay đổi tên.

## 7. Định nghĩa phiên bản và phạm vi thay đổi

Một projection cần biết **nó tương ứng với phiên bản nào của nguồn**.

Trong ví dụ:

- `orders.version` tăng mỗi khi **trạng thái hoặc bất kỳ dòng hàng nào ảnh hưởng summary** thay đổi. Đây là **hợp đồng nghiệp vụ phải hiện thực trong transaction ghi**; DDL ở mục 3 chưa làm điều đó tự động.
- `customers.version` tăng khi thông tin khách hàng mà `customer_card` sao chép thay đổi.
- `order_summary.order_version` lưu version của **aggregate đơn hàng** đã được project.
- `customer_card.customer_version` lưu version của khách đã được project.

Với cách tách này, **hai nguồn có version độc lập**. Không dùng một số version duy nhất để so sánh cập nhật tên khách với cập nhật tổng đơn.

~~~text
Order 9001:
  orders.version = 8
  order_summary.order_version = 7
  → Summary chậm một thay đổi của đơn.

Customer 101:
  customers.version = 5
  customer_card.customer_version = 5
  → Customer card bắt kịp nguồn khách.
~~~

Có thể có trang đọc được **tên khách mới** nhưng **tổng đơn cũ** trong thời gian projection của order bị trễ. Nếu endpoint chấp nhận eventual consistency, cần công bố điều đó. Nếu nghiệp vụ đòi cùng một snapshot xuyên hai aggregate, phải đọc theo một cơ chế nhất quán phù hợp: transaction/snapshot nguồn, watermark có kiểm soát hoặc quy tắc version/commit token được thiết kế riêng.

### Vì sao một số `eventId` không thay thế version?

`eventId` giúp nhận biết **cùng một event được giao lại**. `aggregateVersion` diễn đạt **thứ tự trạng thái nguồn**. Hai nhiệm vụ khác nhau:

- Deduplicate event: event E-1 có bị xử lý lặp không?
- Ngăn dữ liệu cũ ghi đè mới: snapshot order v7 có được ghi sau v8 không?

Một event có ID mới nhưng mang snapshot cũ vẫn có thể làm giảm dữ liệu nếu không kiểm tra version. Ngược lại, hai event khác ID nhưng cùng version có thể không phải hai thay đổi hợp lệ; cần xác định aggregate và chính sách nguồn.

## 8. Hai phương án cập nhật góc nhìn đọc

### 8.1. Đồng bộ trong cùng transaction

Nếu projection ở cùng DB và cần đọc ngay sau ghi với bảo đảm mạnh, một transaction có thể cập nhật nguồn và projection trước khi commit.

~~~text
BEGIN TRANSACTION
  - Kiểm tra version và trạng thái đơn.
  - Thay đổi dòng/trạng thái.
  - Tăng orders.version.
  - Tính lại total/lineCount theo snapshot của transaction.
  - Cập nhật order_summary trong cùng transaction.
COMMIT
~~~

**Ưu điểm:** một commit có thể bảo vệ nguồn và projection cùng phiên bản nếu dùng đúng isolation/locking và các ràng buộc. **Đổi lại:** transaction ghi tốn thêm việc, có thể giữ khóa lâu hơn, tăng contention và làm khó việc đưa read model sang cơ sở dữ liệu khác.

Đừng hiểu “cập nhật trong transaction” là tự động an toàn nếu hai giao dịch cùng sửa line khác nhau nhưng cùng tính summary từ snapshot không phù hợp. Cần chính sách khóa aggregate, isolation hoặc thao tác ghi có điều kiện theo version để giữ đúng thứ tự tổng hợp.

### 8.2. Bất đồng bộ: thay nguồn trước, projection theo sau

Một kiến trúc tách write/read:

~~~mermaid
flowchart TD
    C["Command xác nhận đơn"] --> T["Transaction write store"]
    T --> W["Ghi orders / order_lines"]
    T --> O["Ghi outbox event trong cùng transaction"]
    O --> P["Outbox publisher"]
    P --> Q["Broker / queue"]
    Q --> R["Projection worker"]
    R --> S["order_summary"]
    Q --> K["Retry / quarantine"]
    S --> A["Read API"]
~~~

**Outbox pattern:** trong cùng transaction ghi nguồn, ghi thêm **outbox record** mô tả thay đổi đã commit. Một worker xuất bản các record này sang broker. Cách làm giảm lỗi kiểu “DB đã commit nhưng process chết trước khi gửi message”, song **không tự tạo ra exactly-once delivery**. Publisher có thể gửi một record hai lần nếu chết sau khi publish nhưng trước khi đánh dấu đã gửi.

Projection consumer phải **idempotent**: cùng một snapshot order v8 được xử lý hai lần chỉ được khiến read model phản ánh v8 một lần về mặt hiệu ứng.

**Trade-off:** command ghi có thể nhanh hơn vì không phải tính read model trong transaction, nhưng reader có thể thấy projection **trễ**. Cần giám sát độ trễ, retry, dead-letter/quarantine, và phương án rebuild khi lệch.

## 9. Bảo vệ read projection bằng UPSERT theo version

Giả sử consumer nhận **snapshot đầy đủ** của summary order v8 (không phải delta “cộng thêm 10.000 VND”). Nó có thể ghi bằng điều kiện chỉ chấp nhận version mới hơn:

~~~sql
INSERT INTO order_summary (
    order_id,
    customer_id,
    order_version,
    status,
    created_at,
    line_count,
    total_vnd,
    updated_at
)
VALUES (
    :order_id,
    :customer_id,
    :order_version,
    :status,
    :created_at,
    :line_count,
    :total_vnd,
    CURRENT_TIMESTAMP
)
ON CONFLICT (order_id) DO UPDATE SET
    customer_id   = EXCLUDED.customer_id,
    order_version = EXCLUDED.order_version,
    status        = EXCLUDED.status,
    created_at    = EXCLUDED.created_at,
    line_count    = EXCLUDED.line_count,
    total_vnd     = EXCLUDED.total_vnd,
    updated_at    = EXCLUDED.updated_at
WHERE order_summary.order_version < EXCLUDED.order_version;
~~~

Nếu order_summary đã ở v9, một event v8 đến muộn sẽ **không làm lùi summary**. Nếu v8 được giao lại sau khi đã lưu v8, điều kiện `<` cũng ngăn ghi lại. Với câu lệnh ở trên, event cùng version nhưng khác nội dung không được phát hiện tự động; nên có hash/signature hoặc kiểm tra xung đột từ hệ nguồn/consumer khi cần đảm bảo integrity.

**Điều kiện then chốt:** mỗi event phải mang **snapshot đầy đủ, hợp lệ** cho `order_summary` của version ấy, hoặc consumer phải **đọc lại toàn bộ aggregate theo một snapshot nhất quán**. Nếu message chỉ chứa “thêm dòng giá 20.000” và consumer xử lý v10 trước v9, không thể áp dụng bất kỳ thứ tự nào mà vẫn chắc chắn có tổng đúng nếu không có quy tắc delta/version-gap riêng.

### Truy vấn lại từ nguồn để tạo full snapshot

Một phương án an toàn cho worker:

1. Nhận event `OrderChanged(orderId, version)`.
2. Đọc `orders` và `order_lines` trong một snapshot/transaction nhất quán.
3. Tính `OrderSummary` đầy đủ cho **version vừa đọc**, không giả vờ đó là version của event nếu nguồn đã tiến xa hơn.
4. `UPSERT` summary với điều kiện chỉ nhận version mới hơn.
5. ACK event theo chính sách sau khi việc cập nhật/đánh dấu đã commit.

Nếu nguồn đã ở v11 khi worker nhận event v9, worker có thể tính và lưu snapshot v11; những event v10/v11 đến sau không làm lùi projection. Nhưng phải kiểm tra transaction đọc các dòng thuộc cùng một phiên bản, không lấy status v11 và dòng v9 lẫn nhau.

### Customer projection có version riêng

~~~sql
INSERT INTO customer_card (
    customer_id, customer_version, display_name, updated_at
)
VALUES (
    :customer_id, :customer_version, :display_name,
    CURRENT_TIMESTAMP
)
ON CONFLICT (customer_id) DO UPDATE SET
    customer_version = EXCLUDED.customer_version,
    display_name     = EXCLUDED.display_name,
    updated_at       = EXCLUDED.updated_at
WHERE customer_card.customer_version < EXCLUDED.customer_version;
~~~

Khi khách đổi tên, chỉ cập nhật `customer_card`. Các bản ghi `order_summary` vẫn trỏ cùng `customer_id`. Đây là một lựa chọn **tránh fan-out**, không phải bảo đảm miễn phí về nhất quán xuyên customer/order.

## 10. Ví dụ TypeScript: lõi biến đổi dữ liệu thuần

Tách biệt **mô hình lưu trữ** và **read projection** giúp kiểm thử phép tổng hợp mà không cần database. Trong ví dụ này, mọi đơn vị tiền đều là **VND nguyên không âm**; ta dùng `bigint` để không mất độ chính xác do `number`.

### Kiểu dữ liệu nguồn

~~~ts
type OrderStatus = "draft" | "confirmed" | "cancelled";

type OrderRow = Readonly<{
  orderId: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  createdAtMs: number;
}>;

type OrderLineRow = Readonly<{
  orderId: string;
  lineNo: number;
  productId: string;
  quantity: number;
  unitPriceVnd: bigint;
}>;

type CustomerCard = Readonly<{
  customerId: string;
  customerVersion: number;
  displayName: string;
}>;

type OrderSummary = Readonly<{
  orderId: string;
  customerId: string;
  orderVersion: number;
  status: OrderStatus;
  createdAtMs: number;
  lineCount: number;
  totalVnd: bigint;
}>;

type OrderCardDto = Readonly<{
  orderId: string;
  customerName: string;
  status: OrderStatus;
  createdAtMs: number;
  lineCount: number;
  totalVnd: string;
}>;

function requirePositiveId(id: string, field: string): void {
  if (typeof id !== "string" || id.length === 0 ||
      id.trim().length === 0) {
    throw new Error(field + " không hợp lệ");
  }
}

function requirePositiveSafeInt(value: number, field: string): void {
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new Error(field + " phải là số nguyên dương an toàn");
  }
}
~~~

Hàm validate đầu vào ở đây là lớp phòng vệ nhỏ; trong sản phẩm thật, cần xác định độ dài chuỗi, tenant/authorization, đơn vị tiền, chuyển trạng thái và độ mới của snapshot. `bigint` không tự giải quyết quy tắc thuế, phí hay hoàn tiền.

### Tạo summary từ một đơn và các dòng của chính đơn đó

~~~ts
function buildOrderSummary(
  order: OrderRow,
  lines: readonly OrderLineRow[]
): OrderSummary {
  requirePositiveId(order.orderId, "orderId");
  requirePositiveId(order.customerId, "customerId");
  requirePositiveSafeInt(order.version, "orderVersion");

  if (!Number.isSafeInteger(order.createdAtMs) ||
      order.createdAtMs < 0) {
    throw new Error("createdAtMs không hợp lệ");
  }
  if (
    order.status !== "draft" &&
    order.status !== "confirmed" &&
    order.status !== "cancelled"
  ) {
    throw new Error("Trạng thái đơn không hợp lệ");
  }

  const lineNos = new Set<number>();
  let totalVnd = 0n;

  for (const line of lines) {
    if (line.orderId !== order.orderId) {
      throw new Error("Dòng không thuộc đơn đang tính");
    }
    requirePositiveSafeInt(line.lineNo, "lineNo");
    requirePositiveSafeInt(line.quantity, "quantity");
    requirePositiveId(line.productId, "productId");

    if (line.unitPriceVnd < 0n) {
      throw new Error("Đơn giá không được âm");
    }
    if (lineNos.has(line.lineNo)) {
      throw new Error("Trùng lineNo trong đơn");
    }

    lineNos.add(line.lineNo);
    totalVnd += BigInt(line.quantity) * line.unitPriceVnd;
  }

  return Object.freeze({
    orderId: order.orderId,
    customerId: order.customerId,
    orderVersion: order.version,
    status: order.status,
    createdAtMs: order.createdAtMs,
    lineCount: lines.length,
    totalVnd,
  });
}
~~~

Hàm `buildOrderSummary`:

- Đọc đầu vào, **không sửa** order hay các dòng.
- Từ chối dòng trỏ sai đơn, chỉ số dòng trùng, số lượng không hợp lệ, giá âm.
- Tính tổng theo đơn giá lịch sử trên dòng.
- Trả summary chỉ có những trường cần cho read model.
- Không biết về SQL, event bus, cache hay API.

**Đây là phép tổng hợp theo định nghĩa minh họa.** Nếu đơn đã xác nhận phải có ít nhất một dòng, hoặc cần tính thuế/giảm giá theo thời điểm chốt, phải bổ sung những quy tắc đó ở đúng hợp đồng nghiệp vụ, không lặng lẽ thay đổi công thức.

### Kiểm chứng trên dữ liệu mẫu

~~~ts
const firstOrder: OrderRow = {
  orderId: "9001",
  customerId: "101",
  status: "confirmed",
  version: 3,
  createdAtMs: 1_780_000_000_000,
};

const firstLines: readonly OrderLineRow[] = [
  {
    orderId: "9001", lineNo: 1, productId: "201",
    quantity: 2, unitPriceVnd: 120_000n,
  },
  {
    orderId: "9001", lineNo: 2, productId: "202",
    quantity: 1, unitPriceVnd: 80_000n,
  },
];

const secondOrder: OrderRow = {
  orderId: "9002",
  customerId: "102",
  status: "confirmed",
  version: 7,
  createdAtMs: 1_780_000_000_001,
};

const secondLines: readonly OrderLineRow[] = [
  {
    orderId: "9002", lineNo: 1, productId: "201",
    quantity: 3, unitPriceVnd: 50_000n,
  },
];

const s1 = buildOrderSummary(firstOrder, firstLines);
const s2 = buildOrderSummary(secondOrder, secondLines);

console.log(s1.totalVnd.toString()); // "320000"
console.log(s2.totalVnd.toString()); // "150000"
console.log((s1.totalVnd + s2.totalVnd).toString()); // "470000"
~~~

Lưu ý rằng một `productId` có thể xuất hiện ở nhiều dòng với đơn giá lịch sử khác nhau. Thay `unitPriceVnd` bằng giá hiện tại trong bảng `products` sẽ phá kết quả đúng.

## 11. Ghép read projection và DTO mà không kéo theo toàn bộ object graph

Một view đọc có thể ghép `OrderSummary` với `CustomerCard` dựa trên khóa. Logic này cũng có thể được viết thành hàm thuần để kiểm thử.

~~~ts
function makeOrderCard(
  order: OrderSummary,
  customer: CustomerCard
): OrderCardDto {
  if (order.customerId !== customer.customerId) {
    throw new Error("Order và customer không khớp khóa");
  }
  requirePositiveSafeInt(customer.customerVersion, "customerVersion");

  if (customer.displayName.trim().length === 0) {
    throw new Error("Tên khách không hợp lệ");
  }

  return Object.freeze({
    orderId: order.orderId,
    customerName: customer.displayName,
    status: order.status,
    createdAtMs: order.createdAtMs,
    lineCount: order.lineCount,
    totalVnd: order.totalVnd.toString(),
  });
}

const customer101: CustomerCard = {
  customerId: "101",
  customerVersion: 4,
  displayName: "Lan",
};

const card = makeOrderCard(s1, customer101);
console.log(card);
// {
//   orderId: "9001",
//   customerName: "Lan",
//   status: "confirmed",
//   createdAtMs: 1780000000000,
//   lineCount: 2,
//   totalVnd: "320000"
// }
~~~

DTO chuyển `bigint` thành **decimal string** vì `JSON.stringify` không hỗ trợ trực tiếp `bigint` theo mặc định. Bên nhận phải biết `totalVnd` là **chuỗi số nguyên đơn vị VND**, không phải chuỗi định dạng hiển thị chứa dấu phân nhóm.

Nếu `customer_card` của khách 101 chưa được project, không nên tự ghép tên rỗng mà trả kết quả như hoàn chỉnh. Tùy hợp đồng, API có thể:

- Đọc bổ sung từ nguồn khách với sự cho phép rõ;
- Trả lỗi/partial response và nêu trạng thái dữ liệu thiếu;
- Chờ projection bắt kịp một mốc version có timeout;
- Hoặc dùng một snapshot cache hợp lệ với metadata độ mới.

**Không dùng `customerName ?? "Unknown"` một cách mù quáng** nếu đó là dữ liệu khách bị thiếu do pipeline lỗi, không phải trường tên có giá trị rỗng hợp lệ.

## 12. Phiên bản, kết quả đến sai thứ tự và reducer idempotent

Một consumer của read model không nên giả định broker luôn giao event **đúng một lần và đúng thứ tự hoàn tất**. Ta có thể mô phỏng lớp nhận **full summary** theo version.

~~~ts
type ApplyStatus =
  | "applied"
  | "duplicate"
  | "stale";

class InMemoryOrderReadStore {
  private readonly summaries = new Map<string, OrderSummary>();

  apply(next: OrderSummary): ApplyStatus {
    requirePositiveId(next.orderId, "orderId");
    requirePositiveSafeInt(next.orderVersion, "orderVersion");

    const current = this.summaries.get(next.orderId);

    if (current !== undefined) {
      if (current.orderVersion > next.orderVersion) {
        return "stale";
      }
      if (current.orderVersion === next.orderVersion) {
        // Trùng version khác nội dung phải báo conflict,
        // không bỏ qua rồi che sự cố dữ liệu.
        if (
          current.customerId !== next.customerId ||
          current.status !== next.status ||
          current.createdAtMs !== next.createdAtMs ||
          current.lineCount !== next.lineCount ||
          current.totalVnd !== next.totalVnd
        ) {
          throw new Error("VERSION_PAYLOAD_CONFLICT");
        }
        return "duplicate";
      }
    }

    this.summaries.set(next.orderId, next);
    return "applied";
  }

  get(orderId: string): OrderSummary | undefined {
    return this.summaries.get(orderId);
  }
}

const readStore = new InMemoryOrderReadStore();

console.log(readStore.apply(s1)); // "applied"
console.log(readStore.apply(s1)); // "duplicate"

const older = Object.freeze({ ...s1, orderVersion: 2 });
console.log(readStore.apply(older)); // "stale"

const newer = Object.freeze({
  ...s1,
  orderVersion: 4,
  totalVnd: 340_000n,
});
console.log(readStore.apply(newer)); // "applied"
console.log(readStore.get("9001")?.totalVnd.toString()); // "340000"
~~~

Ví dụ này minh họa **tính chất phiên bản** chứ không chứng minh version 4 có nội dung nghiệp vụ hợp lệ. Consumer production phải nhận dữ liệu từ nguồn được tin cậy, kiểm tra schema và ghim phạm vi `(aggregateId, aggregateVersion)`. `Map` trong ví dụ chỉ hoạt động trong một process; khi khởi động lại, nó mất trạng thái. Một DB projection cần điều kiện ghi nguyên tử như `UPSERT` ở mục 9.

### Vì sao delta dễ sai hơn full snapshot?

Nếu event nói “cộng thêm 20.000 VND”:

- Xử lý lặp sẽ cộng hai lần nếu không có dedupe.
- Xử lý thiếu một event sẽ tính thiếu.
- Event đến sai thứ tự có thể làm sai nếu phép toán không giao hoán hoặc sự kiện phụ thuộc trạng thái trước đó.

Một **full snapshot** cho version mới giúp consumer **thay thế** bằng trạng thái hoàn chỉnh, dễ chống event cũ. Đổi lại payload lớn hơn và việc xây snapshot có thể đắt hơn. Nếu cần delta để giảm băng thông, phải có log offset/version gap, idempotency theo event và cơ chế replay/rebuild phù hợp.

### Quy tắc deletion/tombstone

Nếu đơn bị xóa hẳn khỏi read model tại version 10, sau đó event v9 đến muộn, một lệnh `INSERT` không có thông tin về version đã xóa có thể **làm đơn xuất hiện lại**. Với hệ có physical delete, cần giữ **tombstone** hoặc trạng thái version của thao tác delete:

~~~text
order_id = 9001
last_seen_version = 10
deleted = true

Nếu nhận snapshot v9 → bỏ qua.
Nếu nhận lặp delete v10 → không thay đổi.
Nếu có thao tác hợp lệ v11 → theo chính sách mới được tái tạo.
~~~

Không được xóa tombstone quá sớm khi hàng đợi có thể còn event cũ. Thời gian giữ tombstone cần gắn với retention/replay window và chính sách định danh; với dữ liệu cần xóa theo yêu cầu pháp lý, phải phân biệt metadata tối thiểu được phép giữ và nội dung cá nhân cần xóa.

## 13. Tính nhất quán: reader nhìn thấy gì khi projection chưa bắt kịp?

Read model thường có **độ trễ cập nhật**. Trong thời gian ấy, kết quả có thể là một phiên bản hợp lệ **nhưng chưa mới nhất**.

### Ba lựa chọn hợp đồng đọc

| Hợp đồng | Cách triển khai thường gặp | Chi phí/giới hạn |
| --- | --- | --- |
| **Strong/current read** | Đọc nguồn trong transaction/snapshot phù hợp, hoặc cập nhật projection đồng bộ | Thêm việc lên write/read store; yêu cầu hạ tầng và transaction phù hợp |
| **Eventual read** | Trả dữ liệu projection gần nhất đã commit | Có thể stale; cần giám sát và nói rõ kỳ vọng |
| **Read-your-writes** | Sau command, trả snapshot từ write path hoặc chờ projection đạt token/version | Cần correlation/version token, timeout và fallback |

Một API có thể trả metadata:

~~~json
{
  "orderId": "9001",
  "orderVersion": 4,
  "totalVnd": "340000",
  "projectionUpdatedAt": "2026-12-13T04:00:00Z"
}
~~~

Timestamp `projectionUpdatedAt` chỉ nói **thời điểm projection được cập nhật**; không đủ để chứng minh nó đã bắt kịp mọi thay đổi. Để đo lag đúng hơn, dùng `aggregateVersion` từ nguồn, sequence/commit offset hoặc watermark phù hợp, và định nghĩa khi nào dữ liệu được coi là “fresh”.

### Tránh kỳ vọng “một JOIN giữa hai projection là một snapshot nguồn”

`order_summary` và `customer_card` có thể được cập nhật bởi hai luồng sự kiện độc lập. Một JOIN có thể lấy order v8 và customer v5 trong khi nguồn đã ở order v9/customer v6. Đó là một **góc nhìn kết hợp** có phiên bản từng thành phần, không tự là snapshot đồng thời của write DB.

Nếu một báo cáo tài chính cần cutoff chính xác, có thể:

- Chạy query trên **snapshot transaction** của nguồn hoặc hệ phân tích có snapshot được chốt.
- Xây read model theo **batch/epoch** rồi công bố chỉ sau khi tất cả phần cần thiết đạt watermark.
- Lưu version/commit token theo tập dữ liệu và chỉ phục vụ những tuple đã có bảo đảm đồng bộ theo thiết kế.

Mỗi phương án tăng độ phức tạp; không cần triển khai nếu một trang danh sách chỉ yêu cầu eventual consistency có thể chấp nhận.

## 14. Query shape, chỉ mục và phân trang ổn định

Tạo projection chưa đủ. Read model còn cần **index theo filter và sort thật sự**.

Ví dụ trang danh sách đơn đã xác nhận:

~~~sql
SELECT
    s.order_id, s.status, s.created_at,
    s.line_count, s.total_vnd, c.display_name
FROM order_summary AS s
JOIN customer_card AS c
    ON c.customer_id = s.customer_id
WHERE s.status = 'confirmed'
  AND (
      :cursor_created_at IS NULL
      OR (s.created_at, s.order_id) <
         (:cursor_created_at, :cursor_order_id)
  )
ORDER BY s.created_at DESC, s.order_id DESC
LIMIT 50;
~~~

Với sắp xếp **giảm dần** theo cả hai khóa, cursor kế tiếp chọn cặp `(created_at, order_id)` **nhỏ hơn** cặp cuối trang trước. Đây là **keyset pagination**, thường tránh chi phí và hiện tượng nhảy offset lớn trong một số workload.

Điều kiện áp dụng: cursor phải chứa cả hai giá trị theo **cùng định dạng/precision**, filter phải giữ nguyên giữa các trang, và chính sách snapshot cần được công bố. Nếu đơn mới xuất hiện hoặc bị xóa giữa các lượt gọi, keyset vẫn không tự biến nhiều request thành một snapshot bất biến.

### Các yếu tố ảnh hưởng hiệu năng

- Chỉ mục theo `(status, created_at DESC, order_id DESC)` phù hợp với một loại filter+sort; nó không tự phục vụ mọi truy vấn khác.
- Index giúp đọc nhanh nhưng **tăng chi phí ghi và dung lượng lưu trữ**.
- Projection chỉ có vài cột có thể giảm lượng dữ liệu được đọc so với bảng nguồn nhiều trường, nhưng không chắc tiết kiệm tổng RAM nếu lưu thêm bản sao.
- Thống kê phân phối dữ liệu, độ chọn lọc status, kích thước kết quả và chiến lược JOIN ảnh hưởng query plan.
- Khi cần tên khách, JOIN trên `customer_id` vẫn có chi phí; đo trước khi quyết định chép tên vào từng order.

Dùng `EXPLAIN (ANALYZE, BUFFERS)` trên môi trường thử nghiệm thích hợp, cùng đo p50/p95/p99 dưới tải đại diện. Không chạy một query `EXPLAIN ANALYZE` nặng bừa bãi trên production vì nó **thực sự chạy truy vấn** và có thể tạo tải.

## 15. Rebuild, backfill và phát hiện projection sai

Projection là dữ liệu **dẫn xuất**; vì vậy lý tưởng nó phải có khả năng **xây lại** từ nguồn sự thật hoặc một event log đủ đầy.

Các nguyên nhân rebuild:

- Phát hiện lỗi công thức `totalVnd` trong phiên bản trước.
- Thêm một trường vào read model.
- Consumer bỏ sót event khi một thành phần bị lỗi.
- Mất dữ liệu projection hoặc cần chuyển sang storage mới.
- Thay đổi cách phân nhóm hoặc đơn vị đo mà vẫn bảo toàn lịch sử.

### Rebuild an toàn theo snapshot/epoch

~~~text
1. Định nghĩa projection schema v2 và công thức mới.
2. Chốt nguồn ở snapshot/offset S để quét backfill.
3. Tạo bảng projection_v2 riêng từ dữ liệu đến S.
4. Tiếp tục thu thay đổi sau S vào stream có version.
5. Đuổi kịp bằng replay idempotent; xử lý event trùng.
6. Kiểm tra count, total, sample rows, version, lag.
7. Chuyển read API sang projection_v2 bằng thao tác công bố có kiểm soát.
8. Theo dõi sau cutover; chỉ gỡ projection cũ khi rollback không còn cần.
~~~

Nếu quét nguồn trong lúc dữ liệu đang thay đổi mà không ghim snapshot/offset hoặc không có cách bắt các thay đổi trong quãng backfill, một số bản ghi có thể bị **bỏ sót hoặc ghi đè bởi phiên bản cũ**. Cần version guard trên mỗi aggregate và quy tắc replay sau mốc dữ liệu nguồn.

### Đối soát tính đúng

| Kiểm tra | Ý nghĩa |
| --- | --- |
| Số đơn nguồn vs số summary | Phát hiện missing/extra, điều chỉnh theo deletion |
| `order_version` nguồn vs projection | Phát hiện lag hoặc stale |
| Tổng từng đơn | So sánh `SUM(quantity×price)` từ nguồn với projection |
| Tổng theo ngày/trạng thái | Phát hiện lỗi quy mô lớn |
| Giá trị NULL/0 và đơn rỗng | Bảo vệ semantic defaults |
| Khóa khách tham chiếu | Phát hiện thiếu `customer_card` |
| Version của phép tính | Tránh trộn summary từ hai công thức |
| Tombstone/delete | Ngăn event cũ làm sống lại bản ghi |
| Số lỗi/DLQ/retry | Phát hiện pipeline không hoàn tất |
| Chi phí rebuild và độ trễ | Biết khả năng khôi phục khi sự cố |

Không so sánh số tiền bằng cách ép `NUMERIC` lớn thành JavaScript `number`; giữ decimal string/`bigint` hoặc kiểu số chính xác phù hợp. Khi khác nhau, phân biệt **lag** với **lỗi logic** trước khi ghi đè projection hàng loạt.

## 16. DOP, AoS/SoA, ECS và các hệ phân tích cột

Một **read model** có thể là bảng quan hệ đơn giản, JSON document, search index hoặc dữ liệu dạng cột. Điều này liên quan trực tiếp tới **mẫu truy cập**, không chỉ công nghệ lưu trữ.

### AoS: thuận tiện để đọc một bản ghi hoàn chỉnh

Một API trả `OrderCardDto[]` có cấu trúc theo bản ghi (*Array of Structures – AoS ở cấp logic*). UI thường cần tất cả thuộc tính của mỗi card, vì vậy dạng record dễ hiểu và dễ serialize.

### SoA: thuận tiện cho một số phép quét

Một báo cáo chỉ cần cộng tổng của những đơn có trạng thái `confirmed`. Sau khi lấy dữ liệu đã kiểm tra, có thể tạo:

~~~ts
type OrderColumns = Readonly<{
  totalsVnd: readonly bigint[];
  confirmed: Uint8Array;
}>;

function toOrderColumns(
  summaries: readonly OrderSummary[]
): OrderColumns {
  const totalsVnd: bigint[] = new Array(summaries.length);
  const confirmed = new Uint8Array(summaries.length);

  for (let i = 0; i < summaries.length; i++) {
    const summary = summaries[i]!;
    if (summary.totalVnd < 0n) {
      throw new Error("Tổng tiền không được âm");
    }

    totalsVnd[i] = summary.totalVnd;
    confirmed[i] = summary.status === "confirmed" ? 1 : 0;
  }

  return { totalsVnd: Object.freeze(totalsVnd), confirmed };
}

function sumConfirmed(columns: OrderColumns): bigint {
  if (columns.totalsVnd.length !== columns.confirmed.length) {
    throw new Error("Các cột không cùng chiều dài");
  }

  let result = 0n;

  for (let i = 0; i < columns.confirmed.length; i++) {
    const marker = columns.confirmed[i];
    if (marker !== 0 && marker !== 1) {
      throw new Error("Mã trạng thái không hợp lệ");
    }
    if (marker === 1) result += columns.totalsVnd[i]!;
  }

  return result;
}

const columns = toOrderColumns([s1, s2]);
console.log(sumConfirmed(columns).toString()); // "470000"
~~~

Đây là **biểu diễn dạng cột về mặt logic**, nhưng `bigint[]` của JavaScript vẫn là một array của runtime, **không phải dãy số 64 bit đóng gói cố định như `BigInt64Array`**. Dùng `BigInt64Array` chỉ khi hợp đồng bảo đảm tổng nằm trong miền **signed 64-bit**; `NUMERIC(24,0)` có thể vượt miền đó. Không âm thầm ép tiền lớn vào `Float64Array` vì có thể mất độ chính xác. Trong mã minh họa, `confirmed` vẫn là `Uint8Array` **mutable**: `Readonly<OrderColumns>` không làm vùng nhớ này bất biến. Hàm xử lý giả định một owner giữ projection không bị sửa trong lúc đọc; nếu công bố cho nhiều worker/reader, phải có snapshot, API chỉ đọc hoặc giao thức sở hữu/đồng bộ đúng.

**Sự đánh đổi:** chiếu từ summary sang cột cần cấp phát và một lượt quét. Nếu chỉ cộng một lần trên vài đơn, phép quét trực tiếp `OrderSummary[]` có thể đơn giản và nhanh hơn. Với nhiều lần phân tích hoặc dữ liệu đã có dạng cột, lợi ích có thể khác. Đo cả conversion, query, allocation và memory footprint.

### ECS: mỗi system đọc đúng component

Trong ECS, tương đương `order_summary` là một tập dữ liệu dẫn xuất dùng bởi hệ thống đọc cụ thể. Ví dụ `ReportSystem` chỉ cần `TotalVnd` và `Status`, không cần duyệt mọi trường khách hoặc dòng sản phẩm. Tuy vậy, quyền truy cập `reads/writes`, phiên bản component và sự thẳng hàng của các cột phải rõ; một system không được trộn status của phiên bản cũ với total của phiên bản mới.

### Batch, SIMD và lưu trữ phân tích

Xử lý theo lô giảm overhead I/O và có thể giúp gộp nhiều phép tính tương tự. Định dạng lưu trữ cột (ví dụ các hệ analytical column store hoặc Parquet cho dữ liệu tập tin) có thể giảm việc đọc trường không dùng và tận dụng compression. SIMD có thể có lợi với dãy số đồng nhất khi CPU/runtime và thuật toán cho phép. Nhưng **thiết kế một read model không tự tạo SIMD**, và tổng tiền `bigint` không nhất thiết có cùng khả năng vector hóa với phép cộng `Float32Array`.

Nên tách ba câu hỏi: **nguồn sự thật nằm đâu**, **query muốn đọc gì**, **biểu diễn bộ nhớ nào giúp xử lý trường đó hiệu quả**. Không chọn mọi lớp dựa trên một khẩu hiệu duy nhất.

## 17. Đo trade-off: chi phí đọc, ghi và đồng bộ

Một bảng projection tối ưu cho đọc bằng cách **trả trước công việc** khi cập nhật dữ liệu. Ta có thể phân tích sơ bộ:

\[
T_{\text{total}}
\approx N_r\,T_r + N_w\,T_w + T_{\text{projection}} + T_{\text{rebuild}},
\]

trong đó:

- `N_r`: số lượt đọc; `T_r`: chi phí một lượt đọc.
- `N_w`: số thao tác ghi; `T_w`: chi phí ghi nguồn.
- `T_projection`: chi phí cập nhật và đồng bộ góc nhìn.
- `T_rebuild`: chi phí khôi phục/đối soát theo khoảng quan sát.

Đây là mô hình **tổng công việc**, không phải phương trình wall-clock chính xác khi các luồng chạy song song. Có thể thêm chi phí lưu trữ, RAM, băng thông, tail latency và gánh vận hành vào phép cân nhắc.

| Tình huống | Mô hình đáng thử | Lý do cần kiểm chứng |
| --- | --- | --- |
| Tập nhỏ, ít query | JOIN/aggregate trực tiếp nguồn | Giảm state dẫn xuất và độ phức tạp |
| Nhiều trang danh sách tương tự | `order_summary` có index | Tránh SUM lặp lại trên các dòng đơn |
| Tên khách đổi thường xuyên | `customer_card` riêng rồi JOIN | Tránh fan-out cập nhật tên vào mỗi đơn |
| Báo cáo lớn theo ngày | Aggregate theo ngày hoặc analytic store | Tránh quét toàn bộ transaction mỗi request |
| Yêu cầu nhất quán tuyệt đối ở thanh toán | Query nguồn/transaction hoặc projection đồng bộ | Eventual consistency có thể không phù hợp |
| Dữ liệu gần real-time, chấp nhận lag nhỏ | Projection async qua outbox | Tách tải ghi/đọc, quản lý lag |
| Nhiều worker và xử lý số nặng | Batch/columnar theo miền dữ liệu | Tận dụng locality, cần đo transfer và sync |

**Không đo chỉ một truy vấn “sau khi cache đã nóng”.** Khi thử, cần đo:

1. Thời gian INSERT/UPDATE nguồn và contention.
2. Latency query nguồn có JOIN/aggregate khi database tải thật.
3. Latency query projection và index footprint.
4. Lag từ commit nguồn tới read model (`p50/p95/p99`).
5. Số event retry/trùng, backlog, lỗi consumer.
6. Chi phí rebuild, dung lượng nhân bản và GC/storage.
7. Độ chính xác từng đơn và tổng theo nhóm sau thay đổi.
8. Độ trễ đọc ngay sau ghi theo hợp đồng API.
9. Kết quả khi khách đổi tên, đơn đổi trạng thái, sửa dòng, xóa đơn.
10. Phân bố query theo tenant, status, thời gian và kích thước đơn.

## 18. Những lỗi thiết kế thường gặp

1. **Đặt mọi dữ liệu vào một bảng rộng rồi gọi là tối ưu đọc.** Có thể tạo bất thường khi sửa tên khách và nhiều bản sao không đồng nhất.
2. **Chuẩn hóa đến mức cấm mọi read projection.** Mỗi trang phải JOIN/SUM lại và dễ làm quá tải write store khi lưu lượng lớn.
3. **Nhầm giá hiện tại với giá đã chốt của giao dịch.** Đổi giá sản phẩm làm biến động đơn lịch sử.
4. **Xem read model là nguồn sự thật mới.** Một sự cố consumer có thể khiến projection chậm hoặc sai.
5. **Lưu tên khách hiện tại trong mọi đơn mà không tính fan-out.** Đổi tên gây nhiều cập nhật và khả năng thấy tên cũ/mới xen kẽ.
6. **Cho rằng chỉ có một version chung cho mọi thực thể.** Order và customer thay đổi độc lập; cần version theo phạm vi.
7. **Consumer cộng delta hai lần khi nhận duplicate.** Không có idempotency thì số liệu tăng sai.
8. **Event cũ ghi đè full snapshot mới.** Thiếu `aggregateVersion` hoặc điều kiện `UPSERT`.
9. **Physical delete mà không có tombstone/phiên bản xóa.** Event cũ có thể làm sống lại dữ liệu.
10. **Đọc nguồn ở nhiều query không có snapshot phù hợp.** Tổng, trạng thái và dòng đơn có thể khác phiên bản.
11. **Bỏ `NULL` hoặc đơn rỗng bằng cách điền 0 mù quáng.** Một default hợp lệ cho tổng tập rỗng không có nghĩa mọi missing đều bằng 0.
12. **Dùng `number` cho tiền vượt miền an toàn.** Sai giá trị dù phép tính trông hợp lệ.
13. **Backfill không ghim mốc dữ liệu nguồn.** Event mới/cũ đan xen làm overwrite hoặc bỏ sót.
14. **Chỉ đo độ nhanh của reader mà quên chi phí writer/outbox.** Tốc độ ở một phía che chi phí toàn hệ thống.
15. **Nhầm read projection với CQRS bắt buộc phải có hai database.** Tách hợp đồng read/write có thể bắt đầu trong một database và được triển khai ở mức cần thiết.
16. **Xem `readonly` là bảo đảm mọi buffer bất biến.** Alias từ môi trường khác vẫn có thể thay đổi array/TypedArray nếu không có owner rõ.

## 19. Bài tập vận dụng

**Bài 1 — Thiết kế nguồn chuẩn hóa.** Vẽ quan hệ `customers → orders → order_lines` và `products → order_lines`; nêu khóa và phụ thuộc dữ liệu. Tại sao `unit_price_vnd` trên dòng đơn phải tồn tại độc lập với giá niêm yết hiện tại?

**Bài 2 — Tính tổng theo hợp đồng.** Đơn 9001 có hai dòng: 2×120.000 và 1×80.000; đơn 9002 có một dòng 3×50.000. Tính tổng mỗi đơn và tổng hai đơn. Nếu sản phẩm đầu đổi giá niêm yết thành 200.000, điều gì được phép thay đổi trong giá trị đơn cũ?

**Bài 3 — JOIN trực tiếp.** Viết truy vấn SQL trả 50 đơn `confirmed` gần nhất gồm tên khách, số dòng, tổng tiền. Giải thích `LEFT JOIN`, `COUNT(ol.line_no)` và `COALESCE(SUM(...),0)`. Khi nào cách này nên được ưu tiên hơn projection?

**Bài 4 — Thiết kế hai read model.** Lập bảng `order_summary` và `customer_card` theo mục 6. Nếu khách 101 đổi tên từ “Lan” thành “Lan Anh”, những dòng nào cần cập nhật? So sánh với phương án chép tên vào mỗi đơn.

**Bài 5 — Phiên bản và event trùng.** Read store đã có order 9001 version 8, consumer nhận lần lượt event snapshot v7, v8 (trùng) và v9. Mô tả kết quả `UPSERT`. Nếu hai payload v8 khác nhau, hệ thống nên xử lý thế nào?

**Bài 6 — Full snapshot vs delta.** Một event “tăng tổng 10.000” được giao hai lần. Tính kết quả sai nếu consumer cộng hai lần. Đề xuất khóa idempotency và giải thích vì sao snapshot v9 đầy đủ có thể xử lý việc đến sai thứ tự dễ hơn.

**Bài 7 — Outbox và crash.** Source DB commit thay đổi đơn, rồi process chết trước khi publish. Nếu không có outbox, projection có thể sai ra sao? Nếu có outbox nhưng publisher gửi hai lần, consumer cần đảm bảo gì? Phân biệt at-least-once delivery với hiệu ứng ghi idempotent.

**Bài 8 — Read-your-writes.** Client vừa xác nhận đơn version 12 nhưng query projection vẫn trả version 11. Thiết kế một API có thể trả snapshot ngay từ command, hoặc chờ read model bắt kịp version 12 với timeout và fallback. Nêu các trường hợp không nên coi eventual read là đủ.

**Bài 9 — Rebuild không mất cập nhật.** Trong lúc backfill hàng triệu đơn đến source offset S, các đơn tiếp tục thay đổi. Vẽ chuỗi các bước snapshot, bắt sự kiện sau S, UPSERT theo version, đối soát và chuyển read API. Trường hợp nào khiến dữ liệu bị bỏ sót nếu không ghim offset?

**Bài 10 — SQL index và phân trang.** Với query lọc `status='confirmed'` rồi sort `created_at DESC, order_id DESC`, đề xuất index và cursor keyset. Nêu lý do không dùng chỉ `created_at` làm cursor khi nhiều đơn có cùng thời điểm.

**Bài 11 — Kiểu tiền và dữ liệu cột.** Dùng TypeScript `buildOrderSummary`/`toOrderColumns` tính tổng hai đơn là 470.000 VND. Vì sao `bigint` cần chuyển sang decimal string ở DTO JSON? Vì sao một `BigInt64Array` chưa chắc phù hợp với mọi tổng `NUMERIC(24,0)`?

**Bài 12 — Chọn kiến trúc theo tải.** Một service có 50 thao tác ghi/ngày và 100 lượt đọc/ngày. Service khác có 10.000 ghi/giây và 100.000 lượt đọc/giây. Đề xuất cách bắt đầu cho mỗi service, những metric cần đo và khi nào projection/analytic store có thể đáng chi phí vận hành.

**Bài 13 — Nhất quán xuyên nguồn.** Order summary đã ở v10 nhưng customer card còn ở v3. Một dashboard yêu cầu tổng theo đúng snapshot cuối ngày. Hãy chỉ ra vì sao JOIN hai projection chưa chắc đáp ứng và đề xuất watermark/batch snapshot hoặc truy vấn nguồn trong một snapshot thích hợp.

## Ghi nhớ

**Biểu diễn chuẩn hóa bảo vệ nguồn sự thật và sự đúng đắn của cập nhật; góc nhìn phục vụ đọc đưa dữ liệu vào hình dạng phù hợp với truy vấn.** Không nên ép mọi thao tác đọc và ghi dùng đúng một representation, nhưng cũng không nên nhân bản dữ liệu mà không ghi rõ ai là owner, phép biến đổi nào tạo nó, khi nào nó được cập nhật và làm sao xây lại khi sai.

Cách tiếp cận theo **Data Oriented Programming** là: **xác định hợp đồng nguồn → chọn truy vấn cần phục vụ → thiết kế projection tối thiểu → biến đổi dữ liệu rõ ràng → quản lý phiên bản và idempotency → đo độ mới, tốc độ và chi phí toàn pipeline**. Khi cần tối ưu thêm với SoA, ECS, batch hoặc SIMD, hãy bảo vệ tính nhất quán giữa các cột, đơn vị đo, giá lịch sử, quyền sở hữu và ranh giới công bố. **Một read model nhanh nhưng sai không phải là tối ưu.**
