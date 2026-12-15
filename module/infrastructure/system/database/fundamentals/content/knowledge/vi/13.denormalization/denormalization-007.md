# Nguy cơ sai lệch, cách đồng bộ và chi phí cập nhật

Trong một hệ thống bán hàng, tổng tiền của một đơn có thể được tính bằng cách cộng các dòng hàng. Nếu mỗi lần mở đơn đều chạy phép tổng hợp, ứng dụng phải đọc nhiều bản ghi. Để trang danh sách đơn hàng tải nhanh hơn, nhóm phát triển quyết định lưu thêm cột `cached_total_vnd` ngay trong bảng `orders`.

Việc đọc bây giờ có thể đơn giản hơn. Nhưng một câu hỏi mới xuất hiện: **nếu thêm, sửa hoặc xóa một dòng hàng mà quên cập nhật tổng tiền, giá trị nào mới đúng?**

Đó là đánh đổi trung tâm của **phi chuẩn hóa (denormalization)**: chủ động lưu lặp, lưu sẵn hoặc tổ chức dữ liệu phục vụ truy vấn để giảm chi phí đọc, đổi lại phải kiểm soát **nguy cơ sai lệch**, **cơ chế đồng bộ** và **chi phí ghi/cập nhật**.

Bài thuộc chương **Phi chuẩn hóa** của **DATABASE_FUNDAMENTALS**. Người học sẽ liên hệ kiến thức về bảng quan hệ, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời và chỉ mục để quyết định khi nào nên phi chuẩn hóa, chọn mức nhất quán nào, và vận hành dữ liệu dẫn xuất ra sao. Ví dụ thực hành dùng **PostgreSQL**; những khái niệm kiến trúc là tổng quát, nhưng cú pháp, hành vi khóa và tính năng materialized view thay đổi theo DBMS.

## 1. Phi chuẩn hóa là gì và vì sao lại dùng?

**Chuẩn hóa (normalization)** tìm cách phân chia dữ liệu theo thực thể và phụ thuộc của nó để hạn chế dư thừa cùng các bất thường khi chèn, cập nhật, xóa. Ví dụ tên khách hàng thuộc bảng `customers`; các dòng hàng thuộc `order_items`; tổng đơn có thể tính từ các dòng hàng.

**Phi chuẩn hóa (denormalization)** là việc **có chủ đích** đưa một số thông tin dư thừa, dữ liệu tính sẵn, dữ liệu được gom nhóm hoặc cấu trúc tối ưu đọc vào mô hình lưu trữ. Mục tiêu có thể là giảm số phép `JOIN`, giảm truy vấn tổng hợp, rút ngắn đường đọc, đáp ứng báo cáo hoặc hỗ trợ bộ nhớ đệm/read model.

Một số ví dụ:

- Lưu `orders.cached_total_vnd` thay vì tính `SUM(order_items.line_total_vnd)` trong mọi truy vấn danh sách.
- Lưu `products.category_name_cache` cùng mã danh mục để một màn hình không phải nối sang `categories`.
- Duy trì bảng `daily_sales` tổng hợp doanh thu theo ngày từ dữ liệu đơn đã xác nhận.
- Tạo **materialized view** chứa kết quả `GROUP BY`.
- Đồng bộ thông tin từ bảng giao dịch sang chỉ mục tìm kiếm hoặc mô hình đọc chuyên biệt.

**Phi chuẩn hóa không phải “bỏ ràng buộc” hoặc “thiết kế sai” theo mặc định.** Nó có thể là lựa chọn hợp lý khi được đo đạc và có kế hoạch duy trì. Nhưng “ít JOIN hơn” **không bảo đảm** nhanh hơn trên mọi DBMS hoặc mọi truy vấn: JOIN theo khóa có chỉ mục có thể rất hiệu quả, còn dữ liệu dư thừa làm ghi và duy trì chỉ mục tốn hơn.

### 1.1. Những dạng dữ liệu dễ bị nhầm lẫn

| Dạng dữ liệu | Ví dụ | Vai trò | Có cần luôn bằng giá trị hiện tại ở nguồn? |
| --- | --- | --- | --- |
| **Dữ liệu gốc (source of truth)** | `order_items.quantity` và `unit_price_at_purchase` | Nơi xác nhận sự thật nghiệp vụ | Là nguồn tham chiếu theo quy tắc đã chọn |
| **Bản sao phi chuẩn hóa** | Tên khách hàng hiện tại chép vào mỗi đơn | Tối ưu đọc, nhưng lặp sự thật ở `customers` | **Có**, nếu được định nghĩa là “tên hiện tại” |
| **Dữ liệu dẫn xuất lưu sẵn** | `orders.cached_total_vnd` | Kết quả tính từ dòng đơn | **Có**, nếu yêu cầu tổng phải phản ánh dòng đơn hiện hành |
| **Snapshot lịch sử có chủ đích** | `unit_price_at_purchase` | Ghi nhận đơn giá đã thỏa thuận lúc mua | **Không** cần khớp giá sản phẩm hiện tại |
| **Read model/projection** | Bản ghi tổng hợp để hiển thị dashboard | Phục vụ một mẫu truy vấn | Tùy hợp đồng làm mới và độ trễ được chấp nhận |
| **Cache** | JSON danh sách đơn trong Redis | Bản sao tạm phục vụ truy cập nhanh | Có thể cho phép cũ trong khoảng xác định |
| **Materialized view** | Tổng tiền theo đơn được refresh định kỳ | Kết quả truy vấn được lưu vật lý | Đúng với trạng thái ở lần làm mới, không nhất thiết tức thời |

Phân biệt **snapshot lịch sử** với **bản sao dữ liệu hiện tại** cực kỳ quan trọng. Nếu giá niêm yết sản phẩm hôm nay là 150.000 đồng nhưng đơn đã xác nhận tuần trước mua với giá 125.000 đồng, `unit_price_at_purchase = 125000` **không phải lỗi sai lệch**. Đó là sự thật tại thời điểm mua. Ngược lại, nếu `cached_total_vnd` được định nghĩa là tổng tiền các dòng đơn hiện hành mà không bằng tổng đó, ta có **sai lệch giữa dữ liệu dẫn xuất và dữ liệu nguồn**.

## 2. Sơ đồ nguồn sự thật và bản sao

Ta dùng mô hình thương mại điện tử nhỏ:

```mermaid
flowchart TD
    P["products<br/>Giá niêm yết hiện tại"] -->|"Chọn giá lúc tạo dòng hàng"| I["order_items<br/>Số lượng + đơn giá lúc mua"]
    C["customers<br/>Thông tin khách hiện tại"] --> O["orders<br/>Khóa đơn, khách hàng, trạng thái"]
    I -->|"SUM(line_total_vnd)"| T["orders.cached_total_vnd<br/>Tổng tiền lưu sẵn"]
    I -->|"Báo cáo / phép tổng hợp"| R["Materialized view / bảng báo cáo"]
    O -->|"Sự kiện thay đổi"| E["Outbox / CDC"]
    E -->|"Đồng bộ bất đồng bộ"| X["Read model / cache / chỉ mục tìm kiếm"]
    T --> Q["Trang danh sách đơn đọc nhanh"]
    R --> D["Dashboard phân tích"]
    X --> S["API tìm kiếm"]
```

Trong sơ đồ:

1. `order_items` chứa **số lượng** và **đơn giá áp dụng cho giao dịch**.
2. Tổng đơn được **tính** từ các dòng hàng. Nếu lưu thêm ở `orders`, phải định nghĩa ai có quyền cập nhật và khi nào tổng được xem là đúng.
3. Bảng báo cáo và hệ tìm kiếm có thể được cập nhật theo lịch hoặc sự kiện, nhưng có thể **trễ hơn nguồn**.
4. Dữ liệu sản phẩm hiện tại không được dùng để tùy tiện tính lại giá của đơn lịch sử.

Một thiết kế nên ghi rõ bằng văn bản **mỗi giá trị đến từ đâu**, **được ai ghi**, **làm mới lúc nào**, và **được phép cũ tối đa tới mức nào**.

## 3. Nguy cơ sai lệch xuất hiện như thế nào?

**Sai lệch (data inconsistency/drift)** trong ngữ cảnh bài này là tình trạng hai bản biểu diễn của **cùng một sự thật đã được yêu cầu đồng bộ** không còn thỏa quy tắc tương ứng.

Ví dụ nguồn:

```text
order_items của đơn 1001:
    dòng 1: 2 × 125.000 = 250.000
    dòng 2: 1 ×  45.000 =  45.000

Tổng đúng theo dòng hàng = 295.000 VND
orders.cached_total_vnd = 295.000 VND
```

Nếu dòng 1 đổi số lượng từ 2 thành 3, tổng theo dòng hàng phải là:

```text
3 × 125.000 + 1 × 45.000 = 420.000 VND
```

Nếu `cached_total_vnd` vẫn là 295.000, dữ liệu đã lệch **125.000 VND** theo quy tắc tổng đang xét.

### 3.1. Bốn bất thường cơ bản

| Tình huống | Dữ liệu nguồn thay đổi | Bản sao bị sai ra sao? |
| --- | --- | --- |
| **Chèn (insert anomaly)** | Thêm một dòng hàng 45.000 | Tổng lưu sẵn không tăng |
| **Cập nhật (update anomaly)** | Đổi số lượng 2 → 3 | Tổng lưu sẵn còn giá trị cũ |
| **Xóa (delete anomaly)** | Bỏ một dòng hàng | Tổng lưu sẵn vẫn tính tiền dòng đã xóa |
| **Thay đổi quy tắc (rule/version drift)** | Tổng mới phải bao gồm thuế hoặc loại trừ đơn đã hủy | Bản sao cũ vẫn dùng công thức không phù hợp |

Một bản sao cũng có thể sai do:

- Script nhập dữ liệu hoặc tác vụ backfill **bỏ qua luồng đồng bộ thông thường**.
- Người dùng cập nhật qua nhiều API/worker không áp dụng cùng quy tắc.
- Giao dịch chỉ ghi dữ liệu nguồn rồi **crash** trước khi cập nhật bảng tổng.
- Consumer sự kiện xử lý **lặp**, **thiếu** hoặc **sai thứ tự** thông điệp.
- Lịch làm mới bị dừng, gây độ trễ kéo dài.
- Hai giao dịch cùng đọc một giá trị cũ rồi ghi đè kết quả của nhau.
- Hệ thống đọc từ replica có độ trễ, khiến dữ liệu nhìn thấy khác nút chính.
- Cache hết hạn muộn hoặc cơ chế invalidation bỏ sót khóa.
- Điều kiện lọc giữa nguồn và bản sao không đồng nhất, chẳng hạn một bên tính cả đơn `cancelled`, bên kia không.

### 3.2. Hậu quả không chỉ là giao diện sai

Tùy loại thông tin, sai lệch có thể gây:

- **Trải nghiệm người dùng:** số lượng đơn, ảnh, tên danh mục hiển thị cũ.
- **Vận hành:** dashboard doanh thu và đối soát không trùng.
- **Tài chính:** số tiền yêu cầu thanh toán khác dữ liệu đơn hợp lệ.
- **Phân quyền:** vai trò/quyền mới đã thu hồi nhưng cache quyền vẫn cũ.
- **Tồn kho:** số lượng khả dụng được đọc từ bản sao không kịp cập nhật, dẫn tới quyết định bán vượt.
- **Pháp lý/audit:** không thể giải thích nguồn gốc một số tiền hoặc thay đổi trạng thái.

Cùng là bản sao phi chuẩn hóa, nhưng **sức chịu đựng sai lệch khác nhau**. Cache số lượt xem có thể chấp nhận độ trễ ngắn; số dư, tồn kho dùng để xác nhận giao dịch hoặc quyền truy cập nhạy cảm thường cần bảo đảm chặt hơn.

## 4. Ba mức đồng bộ cần phân biệt

Khi nói “đồng bộ”, phải chỉ rõ *khi nào* bản sao nhất quán với nguồn.

| Mô hình | Cơ chế phổ biến | Khi nào người đọc thấy giá trị mới? | Đánh đổi |
| --- | --- | --- | --- |
| **Đồng bộ cùng giao dịch (transactional)** | Ghi nguồn và bản sao trong cùng DB transaction | Sau khi transaction commit, các thay đổi cùng có hiệu lực trong phạm vi bảo đảm DBMS | Ghi chậm hơn, giữ khóa lâu hơn, logic ghi phức tạp |
| **Đồng bộ bất đồng bộ theo sự kiện (eventual consistency)** | Outbox/CDC/queue → consumer cập nhật projection | Sau khi sự kiện được chuyển và xử lý | Đường ghi nhẹ hơn nhưng có độ trễ, retry, xử lý lặp/sai thứ tự |
| **Làm mới định kỳ hoặc theo yêu cầu** | Job batch, `REFRESH MATERIALIZED VIEW`, rebuild cache | Khi lần làm mới hoàn tất | Tính toán theo lô, có thể stale trong khoảng dài và gây tải đột biến |

**Đồng bộ mạnh không đồng nghĩa mọi bản sao bên ngoài sẽ lập tức giống nhau.** Transaction của một DBMS có phạm vi ranh giới riêng; cache, dịch vụ tìm kiếm và kho dữ liệu ở hệ khác thường không tham gia cùng commit.

### 4.1. Chọn mức nhất quán bằng câu hỏi nghiệp vụ

Hãy hỏi:

1. **Giá trị có được dùng để quyết định/ghi tiền, hàng tồn, quyền hay một bất biến quan trọng không?**
2. **Nếu người dùng vừa ghi rồi đọc lại, có bắt buộc thấy kết quả mới ngay không?**
3. **Cho phép trễ bao lâu: không trễ theo cam kết giao dịch, vài giây hay đến lượt refresh kế tiếp?**
4. **Nếu bản sao sai/cũ, có đường đọc lại từ nguồn hoặc cách từ chối thao tác an toàn không?**
5. **Ai chịu trách nhiệm xử lý lỗi đồng bộ và đối soát?**

Không trả lời bằng khẩu hiệu “eventual consistency là nhanh hơn” hoặc “transaction luôn tốt hơn”. Một bản tổng hợp chạy mỗi giờ có thể rất tốt cho báo cáo xu hướng, nhưng không phù hợp làm điều kiện duy nhất để chấp thuận một khoản thanh toán.

## 5. Bộ dữ liệu PostgreSQL: mô hình chuẩn hóa và tổng tiền lưu sẵn

Bây giờ ta tạo một ví dụ có thể chạy từ đầu trong schema thực hành trống. Tên `cached_total_vnd` được cố ý đặt rõ để nhắc đây là **kết quả dẫn xuất**, không phải nguồn độc lập.

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (btrim(customer_name) <> '')
);

CREATE TABLE products (
    product_id       BIGINT PRIMARY KEY,
    product_name     TEXT NOT NULL,
    current_price_vnd NUMERIC(14, 2) NOT NULL
                     CHECK (current_price_vnd >= 0)
);

CREATE TABLE orders (
    order_id       BIGINT PRIMARY KEY,
    customer_id    BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status         TEXT NOT NULL DEFAULT 'draft'
                   CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    cached_total_vnd NUMERIC(18, 2) NOT NULL DEFAULT 0
                     CHECK (cached_total_vnd >= 0),
    version        BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14, 2) NOT NULL CHECK (unit_price_vnd >= 0),
    line_total_vnd NUMERIC(18, 2)
                   GENERATED ALWAYS AS (quantity * unit_price_vnd) STORED,
    PRIMARY KEY (order_id, line_no)
);
```

### 5.1. Những quy tắc dữ liệu đã được khai báo

- `orders.order_id`, `products.product_id` và `customers.customer_id` là khóa chính.
- `order_items` có khóa chính ghép `(order_id, line_no)` và khóa ngoại tới đơn, sản phẩm.
- Số lượng phải dương; giá không âm.
- `line_total_vnd` là **cột sinh từ hai cột cùng hàng**; ứng dụng không cần ghi nó độc lập.
- `cached_total_vnd` là **bản tổng hợp trên nhiều hàng**. `CHECK (cached_total_vnd >= 0)` chỉ cấm số âm; **không chứng minh tổng này bằng tổng `order_items`**.
- `version` là phiên bản tăng của đơn được dùng khi cần phát sự kiện/đồng bộ bản chiếu. Nó chỉ hữu ích nếu các đường ghi tuân thủ quy tắc tăng phiên bản.

**Không dùng giá niêm yết hiện hành để tính lại mọi đơn lịch sử.** `products.current_price_vnd` có thể thay đổi; `order_items.unit_price_vnd` ghi giá đã áp dụng cho dòng đơn khi giao dịch được xác lập. Đó là **snapshot giá có chủ đích**. Trong ứng dụng thật, quyền sửa giá khi đơn đã xác nhận cũng cần được quy định.

### 5.2. Tạo khách, sản phẩm và một đơn rỗng

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (10, 'An');

INSERT INTO products (
    product_id, product_name, current_price_vnd
) VALUES
    (101, 'Sách SQL cơ bản', 125000.00),
    (102, 'Sổ tay học tập',   45000.00);

INSERT INTO orders (order_id, customer_id)
VALUES (1001, 10);
```

Đơn vừa tạo chưa có dòng, nên tổng 0 theo quy ước của mô hình này là hợp lệ. Tuy nhiên, một đơn ở trạng thái `confirmed` có thể cần thêm kiểm tra “có ít nhất một dòng” hoặc chính sách xác nhận riêng.

### 5.3. Thêm dòng và cập nhật bản sao trong cùng transaction

```sql
BEGIN;

-- Giao thức ví dụ: mọi luồng thay đổi dòng đơn
-- phải khóa hàng orders trước khi thay đổi order_items.
SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1001, 1, 101, 2, 125000.00),
    (1001, 2, 102, 1,  45000.00);

-- Sau khi dữ liệu nguồn đã đổi, tính lại bản sao.
UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

COMMIT;
```

Kết quả sau commit: `cached_total_vnd = 295000.00`, `version = 1`.

**Vì sao phải cùng transaction?** Hoặc **cả việc chèn dòng và cập nhật tổng** được commit, hoặc cả hai cùng rollback nếu xảy ra lỗi, theo bảo đảm transaction của PostgreSQL. Đây là cơ chế bảo vệ tính nguyên tử cho hai dạng dữ liệu trong **cùng DB**.

**Vì sao khóa hàng `orders` trước?** Nếu mọi đường sửa cùng một đơn đều tuân theo giao thức khóa hàng cha trước khi ghi dòng và tính tổng, các lần cập nhật cho **cùng đơn** có thể được tuần tự hóa theo khóa đó. Điều này giảm nguy cơ một giao dịch tính tổng trong khi giao dịch khác đang thay đổi tập dòng. Quy tắc này chỉ đáng tin nếu **mọi luồng ghi** liên quan đều tuân thủ; transaction isolation và lỗi retry phải được xử lý theo sản phẩm.

### 5.4. Kiểm chứng tổng sau khi ghi

```sql
SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0) AS computed_total_vnd,
    o.version
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, o.cached_total_vnd, o.version;
```

| order_id | cached_total_vnd | computed_total_vnd | version |
| ---: | ---: | ---: | ---: |
| 1001 | 295000.00 | 295000.00 | 1 |

Ở ví dụ này, một phép đọc `cached_total_vnd` trên `orders` không cần tổng hợp `order_items`, nhưng để **bảo đảm** tổng luôn đúng cần chi phí ghi thêm và giao thức cập nhật rõ ràng.

## 6. Tái hiện lỗi sai lệch mà không làm hỏng dữ liệu mẫu

Hãy thử một thao tác sai **chỉ sửa nguồn** mà quên tổng lưu sẵn, trong một transaction sẽ được rollback:

```sql
BEGIN;

UPDATE order_items
SET quantity = 3
WHERE order_id = 1001 AND line_no = 1;

SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0) AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, o.cached_total_vnd;

ROLLBACK;
```

Trong transaction, kết quả sẽ là:

| cached_total_vnd | computed_total_vnd |
| ---: | ---: |
| 295000.00 | 420000.00 |

Sai lệch bằng **−125000.00** nếu lấy `cached_total_vnd − computed_total_vnd`. Sau `ROLLBACK`, thay đổi số lượng không được giữ lại và mẫu trở về 295.000.

**Người dùng không cần chạy SQL “lỗi” để hệ bị lệch:** trong hệ nhiều luồng, chỉ cần một API bỏ quên cập nhật cache là đủ. Nếu câu `UPDATE order_items` ở trên được **commit** mà không cập nhật tổng, sai lệch sẽ tồn tại cho đến khi có bước sửa chữa.

### 6.1. Đọc qua hai đường có thể cho hai kết quả

```sql
-- Đường đọc nhanh, chỉ xem giá trị lưu sẵn.
SELECT order_id, cached_total_vnd
FROM orders
WHERE order_id = 1001;

-- Đường nguồn, tính từ dòng đơn.
SELECT COALESCE(SUM(line_total_vnd), 0) AS total_vnd
FROM order_items
WHERE order_id = 1001;
```

Khi không có sai lệch, cả hai trả `295000.00`. Khi một luồng ghi bỏ sót đồng bộ, hai truy vấn có thể trả khác nhau. Cần định nghĩa **đường nào quyết định giao dịch** trong hệ thống. Với mô hình này, **nguồn tính từ `order_items`** là nơi kiểm chứng công thức tổng; `orders.cached_total_vnd` chỉ là bản sao dẫn xuất.

## 7. Đồng bộ mạnh: cập nhật trong cùng transaction

Phương án trực tiếp nhất là **mọi thay đổi nguồn kéo theo thay đổi bản sao** trong cùng transaction PostgreSQL.

### 7.1. Quy trình sửa số lượng an toàn theo giao thức đã chọn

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
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

-- ROLLBACK dùng để giữ nguyên ví dụ cho bài tập tiếp theo.
ROLLBACK;
```

**Trong ứng dụng thật, dùng `COMMIT` khi toàn bộ kiểm tra nghiệp vụ đạt.** Đoạn minh họa dùng `ROLLBACK` để không làm thay đổi dữ liệu bài học. Nếu commit, `cached_total_vnd` sau cập nhật sẽ là 420.000.

Khi thay đổi một dòng đơn, **chính sách cùng transaction** nên bao phủ:

1. Chèn dòng.
2. Tăng/giảm số lượng.
3. Thay đơn giá áp dụng khi còn được phép.
4. Xóa dòng.
5. Chuyển dòng từ đơn này sang đơn khác nếu mô hình cho phép.
6. Thay quy tắc tính tổng (thuế, chiết khấu) qua migration có kiểm chứng.

Chỉ xử lý `INSERT` mà bỏ `UPDATE`/`DELETE` sẽ tạo một cơ chế đồng bộ **không đầy đủ**.

### 7.2. Tính lại toàn bộ hay cập nhật theo chênh lệch?

Có hai chiến lược:

**Tính lại (recompute):**

```text
cached_total = SUM(line_total của tất cả dòng hiện có)
```

Ưu điểm là dễ hiểu và có thể **sửa chữa lệch** nếu công thức đúng. Đánh đổi là mỗi lần sửa một dòng có thể phải đọc nhiều dòng của cùng đơn; độ lớn đơn ảnh hưởng chi phí.

**Cập nhật theo chênh lệch (delta):**

```text
cached_total_new = cached_total_old + delta

INSERT dòng mới: delta = +line_total_new
DELETE dòng cũ: delta = -line_total_old
UPDATE dòng:    delta = line_total_new - line_total_old
```

Ưu điểm là thường không cần đọc lại toàn bộ dòng để tính tổng. Nhưng phải xác định đúng **giá trị trước/sau**, xử lý đổi khóa đơn, tránh áp dụng chênh lệch hai lần, giữ transaction và cơ chế khóa phù hợp.

Ví dụ **chỉ minh họa khi thêm một dòng mới trong một transaction**:

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES (1001, 3, 102, 2, 45000.00);

UPDATE orders
SET cached_total_vnd = cached_total_vnd + 90000.00,
    version = version + 1
WHERE order_id = 1001;

SELECT cached_total_vnd
FROM orders
WHERE order_id = 1001;

ROLLBACK;
```

Trong transaction này tổng tăng từ 295.000 lên **385.000**; rollback đưa dữ liệu trở về trạng thái mẫu. Dùng lệnh `UPDATE ... SET cached_total_vnd = cached_total_vnd + delta` tại DBMS giúp tránh lỗi ứng dụng **đọc số cũ ra ngoài rồi ghi đè một số tuyệt đối** khi có cạnh tranh, nhưng vẫn phải bảo vệ **tính nguyên tử của việc thêm dòng + áp dụng delta**, và có chính sách xử lý thử lại.

### 7.3. Vì sao `SELECT` trước rồi `UPDATE` sau không đủ?

Xét hai giao dịch đồng thời, cả hai đọc tổng 100.000:

```text
T1 đọc cached_total = 100.000
T2 đọc cached_total = 100.000

T1 tính +20.000 rồi ghi 120.000
T2 tính +30.000 rồi ghi 130.000

Giá trị mong muốn sau cả hai là 150.000,
nhưng tổng cuối có thể là 130.000 nếu T2 ghi đè T1.
```

Đây là dạng **lost update** ở tầng read–modify–write. Một số giải pháp:

- Dùng **cập nhật tương đối trong SQL**: `SET cached_total = cached_total + :delta` cùng transaction nguồn.
- Khóa hàng cần sửa bằng `SELECT ... FOR UPDATE` trước khi đọc/tính.
- Dùng **optimistic concurrency control**, chẳng hạn kiểm tra `version` trong điều kiện `UPDATE` và thử lại nếu số hàng cập nhật bằng 0.
- Đặt mức cô lập transaction phù hợp và có cơ chế retry khi DBMS báo xung đột/serialization failure.

Không được suy rằng chỉ mở `BEGIN ... COMMIT` mà không có giao thức đồng thời sẽ tự ngăn mọi kiểu ghi đè. **Tính nguyên tử** và **tính cô lập** là những khía cạnh khác nhau của transaction.

### 7.4. Một quy tắc chỉ được duy trì bởi một cơ chế chủ đạo

Nếu ứng dụng đã tự cộng `delta`, đồng thời DBMS có trigger **cũng cộng `delta`** sau mỗi lần chèn dòng, tổng sẽ bị cộng **hai lần**.

Ví dụ:

```text
Thêm dòng 50.000
Trigger +50.000
Ứng dụng tiếp tục +50.000
=> Tổng tăng sai 100.000
```

Vì vậy phải chỉ rõ **ai sở hữu việc cập nhật bản sao**: tầng ứng dụng/transaction được quy chuẩn, trigger DBMS hay consumer sự kiện. Nhiều lớp có thể hỗ trợ nhau (ví dụ đối soát), nhưng không được cùng áp dụng một phép biến đổi không idempotent mà không phối hợp.

## 8. Trigger trong DBMS: giảm bỏ sót nhưng tăng độ phức tạp

**Trigger** có thể tự chạy khi `INSERT`, `UPDATE` hoặc `DELETE` trên bảng nguồn để cập nhật bản tổng hợp trong cùng transaction DBMS. Khi mọi thao tác ghi đi qua DBMS và trigger được cấu hình đúng, nó giúp tránh việc mỗi API phải nhớ cập nhật cache.

Tuy nhiên, trigger không phải “phép màu” bảo đảm mọi thứ:

- Phải xử lý **đủ cả chèn, sửa, xóa** và mọi trường hợp đặc biệt.
- Với `UPDATE` thay `order_id`, phải giảm tổng đơn cũ và tăng tổng đơn mới.
- Trigger cần tránh vòng lặp hoặc tính lại dư thừa.
- Thêm ghi ở bên trong có thể kéo dài transaction và gây tranh chấp.
- Đường lỗi ở trigger làm cả thao tác nguồn thất bại, điều này đúng với một số bất biến nhưng cần được ứng dụng xử lý.
- Thứ tự khóa khi cập nhật nhiều đơn cần được thống nhất để giảm nguy cơ **deadlock**.
- Các tác vụ nạp dữ liệu/replication/maintenance có cơ chế riêng có thể ảnh hưởng việc trigger có chạy hay không; phải xác minh đúng cấu hình.

### 8.1. Phác thảo thuật toán trigger delta

```text
AFTER INSERT order_items:
    tăng cached_total của order_id mới bằng NEW.line_total

AFTER DELETE order_items:
    giảm cached_total của order_id cũ bằng OLD.line_total

AFTER UPDATE order_items:
    nếu order_id không đổi:
        delta = NEW.line_total - OLD.line_total
        cộng delta vào tổng của cùng đơn
    nếu order_id đổi:
        trừ OLD.line_total khỏi đơn cũ
        cộng NEW.line_total vào đơn mới

Trong mọi trường hợp:
    cập nhật trong cùng transaction,
    xử lý phiên bản và thứ tự khóa,
    xác nhận giới hạn nghiệp vụ.
```

Đây là **giả mã thiết kế**, không phải trigger PostgreSQL có thể chạy trực tiếp. Mục tiêu của bài là hiểu **nguy cơ sai lệch và chi phí cập nhật**, không phải trình bày mọi nhánh thực thi đặc thù của một trigger sản xuất.

### 8.2. Khi nào nên chọn trigger?

Có thể cân nhắc trigger khi:

- Nhiều ứng dụng hoặc job ghi cùng bảng nguồn và khó bảo đảm tất cả đều gọi một hàm ứng dụng.
- Bất biến giữa nguồn và bản tổng hợp phải đúng **trong cùng transaction DBMS**.
- Độ phức tạp trigger còn quản lý được và có bộ kiểm thử chèn/sửa/xóa/rollback/đồng thời.

Nếu phép tổng hợp lớn, nguồn nằm ở nhiều dịch vụ độc lập hoặc độ trễ được chấp nhận, một **read model bất đồng bộ** có thể phù hợp hơn. Nhưng phải chấp nhận và quản trị **độ cũ** của bản sao.

## 9. Đồng bộ bất đồng bộ qua sự kiện và transactional outbox

Một hệ thống có thể lưu dữ liệu giao dịch trong PostgreSQL, đồng thời muốn cập nhật dashboard, bộ nhớ đệm hoặc chỉ mục tìm kiếm ở hệ khác. Nếu cố gửi HTTP/message đến hệ ngoài **trong cùng luồng nghiệp vụ**, ta gặp vấn đề **dual write**:

```text
1. COMMIT thay đổi đơn hàng vào database thành công.
2. Gửi sự kiện sang hệ tìm kiếm thất bại.
3. Database đúng, hệ tìm kiếm vẫn cũ.
```

Đảo thứ tự cũng không giải quyết triệt để: nếu gửi sự kiện thành công rồi **transaction database rollback**, hệ khác có thể cập nhật theo thay đổi chưa từng được commit.

### 9.1. Transactional outbox giải quyết điểm nào?

**Transactional outbox** lưu một bản ghi sự kiện vào **bảng outbox trong cùng transaction** với thay đổi nghiệp vụ. Sau commit, một worker riêng chuyển các sự kiện đã commit tới queue/consumer.

```mermaid
flowchart LR
    A["Request sửa đơn"] --> TX["PostgreSQL transaction"]
    TX --> SRC["Ghi order_items / orders"]
    TX --> OB["Ghi outbox event"]
    SRC --> COMMIT["COMMIT hoặc ROLLBACK cùng nhau"]
    OB --> COMMIT
    COMMIT -->|"Đã commit"| W["Outbox publisher"]
    W --> MQ["Queue / stream"]
    MQ --> CONS["Consumer idempotent"]
    CONS --> PROJ["Projection / cache"]
    CONS --> MET["Theo dõi lag, retry, đối soát"]
```

Outbox giải quyết khoảng trống **giữa commit dữ liệu và ghi nhận ý định phát sự kiện** trong cùng DB. Nó **không tự bảo đảm** mọi consumer chỉ xử lý đúng một lần, không bị lỗi, không xử lý sai thứ tự và luôn cập nhật tức thời.

### 9.2. Bảng outbox tối giản trên PostgreSQL

```sql
CREATE TABLE projection_outbox (
    event_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id   BIGINT NOT NULL,
    event_type     TEXT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    delivered_at   TIMESTAMPTZ
);
```

Ví dụ **minh họa** cập nhật tổng và ghi sự kiện trong một transaction. `ROLLBACK` ở cuối cố ý giữ nguyên dữ liệu cho các phần thực hành; trong ứng dụng thật, khi thao tác hợp lệ sẽ `COMMIT` để cả thay đổi và sự kiện cùng được lưu.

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
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

INSERT INTO projection_outbox (
    aggregate_type, aggregate_id, event_type,
    aggregate_version, payload
)
SELECT
    'order',
    o.order_id,
    'order_changed',
    o.version,
    jsonb_build_object(
        'order_id', o.order_id,
        'cached_total_vnd', o.cached_total_vnd,
        'version', o.version
    )
FROM orders AS o
WHERE o.order_id = 1001;

-- Dùng COMMIT nếu muốn lưu thật cả dữ liệu và outbox.
ROLLBACK;
```

Nếu transaction **commit**, publisher sẽ có sự kiện để gửi; nếu **rollback**, cả thay đổi tổng lẫn event đều không tồn tại sau transaction. Consumer chỉ nên dựa trên các sự kiện đã commit.

### 9.3. Consumer phải xử lý được thông điệp lặp

Trong các hệ phân phối sự kiện thực tế, một worker có thể đã ghi projection nhưng **chưa kịp xác nhận hoàn tất** với queue rồi bị khởi động lại. Sự kiện sẽ được gửi lại. Nếu consumer áp dụng phép “cộng thêm 50.000” **hai lần**, cache sẽ sai.

Một cách thiết kế:

- Mỗi sự kiện có `event_id` duy nhất.
- Consumer lưu dấu đã xử lý theo khóa `(consumer_name, event_id)` tại nơi phù hợp.
- Ghi dấu đã xử lý và cập nhật projection trong **một transaction của nơi lưu projection**, hoặc dùng phép cập nhật idempotent tương đương.
- Nếu cùng sự kiện được gửi lại, không cộng delta lần nữa.
- Nếu projection chỉ cần trạng thái mới nhất, có thể áp dụng **upsert trạng thái đầy đủ theo phiên bản** thay vì chỉ nhận delta.

Ví dụ bảng lưu dấu với PostgreSQL:

```sql
CREATE TABLE applied_projection_events (
    consumer_name TEXT NOT NULL,
    event_id BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Một consumer có thể bắt đầu bằng `INSERT ... ON CONFLICT DO NOTHING RETURNING ...` rồi **chỉ áp dụng hiệu ứng nếu vừa ghi được dấu mới**, cùng transaction với projection. Mẫu này đòi hỏi cả dấu và projection có thể tham gia transaction thích hợp; nếu ở hai hệ độc lập, phải chọn cơ chế idempotent/đối soát khác. Không nên tùy tiện tuyên bố **“exactly once” end-to-end** chỉ vì có khóa sự kiện.

### 9.4. Sai thứ tự và phiên bản

Giả sử hai sự kiện cho đơn 1001:

```text
event A: version = 7, total = 250.000
event B: version = 8, total = 300.000
```

Nếu consumer nhận **B trước A** rồi ghi đè vô điều kiện, projection cuối có thể bị lùi về 250.000 dù phiên bản mới nhất là 8. Cần cơ chế:

```text
Chỉ áp dụng trạng thái sự kiện nếu:
    incoming_version > stored_version
hoặc có quy tắc hợp nhất/thứ tự khác được chứng minh.
```

Điều kiện này phù hợp nếu mỗi aggregate có **phiên bản tăng đơn điệu và đáng tin**, và mỗi event phản ánh trạng thái tương ứng. Một chuỗi event delta đòi hỏi nhiều quy tắc hơn việc áp dụng snapshot mới nhất.

### 9.5. Retry, dead-letter và đối soát

Một pipeline bất đồng bộ cần:

1. Retry có backoff khi lỗi tạm thời.
2. Cơ chế không áp dụng lặp hiệu ứng.
3. Quy định thứ tự sự kiện theo thực thể khi cần.
4. Giám sát hàng đợi, lỗi consumer và độ trễ cập nhật.
5. Cơ chế cô lập sự kiện lỗi lâu dài để điều tra (dead-letter/quarantine).
6. **Rebuild/reconciliation** để phục hồi nếu projection bị mất hoặc sai.

Độ trễ cuối cùng không phải lúc nào cũng có giới hạn cố định. Nếu nghiệp vụ hứa projection cập nhật dưới một ngưỡng, phải **đo và giám sát thực tế**, kèm hành vi khi ngưỡng bị vượt.

## 10. Materialized view và làm mới định kỳ

Một lựa chọn khác là không tự lưu cache trong bảng `orders` mà để DBMS lưu kết quả một truy vấn tổng hợp trong **materialized view**.

PostgreSQL:

```sql
CREATE MATERIALIZED VIEW order_totals_mv AS
SELECT
    o.order_id,
    COALESCE(SUM(i.line_total_vnd), 0)::NUMERIC(18, 2)
        AS computed_total_vnd
FROM orders AS o
LEFT JOIN order_items AS i ON i.order_id = o.order_id
GROUP BY o.order_id;
```

Bản này chứa tổng theo **dữ liệu tại lần tạo/làm mới**, không tự đổi ngay sau mọi `UPDATE order_items`. Đọc:

```sql
SELECT order_id, computed_total_vnd
FROM order_totals_mv
WHERE order_id = 1001;
```

Lúc vừa tạo từ dữ liệu mẫu, kết quả là 295.000.

### 10.1. Làm mới kết quả

```sql
REFRESH MATERIALIZED VIEW order_totals_mv;
```

Lệnh tính lại dữ liệu từ truy vấn định nghĩa view theo cơ chế PostgreSQL. Lưu ý quá trình refresh có chi phí đọc/tính/ghi, và cách chạy có thể ảnh hưởng truy cập đồng thời.

Nếu muốn dùng tùy chọn `CONCURRENTLY` trong PostgreSQL, cần đáp ứng các điều kiện của DBMS, trong đó có **materialized view đã có dữ liệu** và **unique index đủ điều kiện**:

```sql
CREATE UNIQUE INDEX ux_order_totals_mv_order_id
ON order_totals_mv (order_id);

-- Khi thỏa điều kiện của PostgreSQL:
REFRESH MATERIALIZED VIEW CONCURRENTLY order_totals_mv;
```

Không nên hiểu `CONCURRENTLY` là miễn phí hoặc làm thay đổi tính chất dữ liệu thành “thời gian thực”. Dữ liệu vẫn phản ánh trạng thái **tại lần refresh tương ứng**; hiệu năng, lock, số lần refresh đồng thời và yêu cầu chỉ mục cần kiểm chứng trên DBMS/phiên bản đang dùng.

### 10.2. Khi nào materialized view phù hợp?

| Tình huống | Đánh giá |
| --- | --- |
| Báo cáo doanh thu theo ngày, chấp nhận trễ đến lần refresh tiếp | Thường phù hợp để cân nhắc |
| Danh sách dashboard đọc nhiều, tổng hợp có chi phí cao | Có thể phù hợp nếu độ cũ được công bố |
| Giá trị dùng để trừ tiền/ghi sổ chính xác ngay sau ghi | **Không nên** dùng view có thể cũ làm nguồn quyết định duy nhất |
| Nguồn cập nhật liên tục, refresh toàn bộ quá tốn | Cân nhắc incremental aggregate/read model hoặc truy vấn khác |

Một **view thông thường** ở PostgreSQL lưu định nghĩa truy vấn và tính khi đọc theo ngữ nghĩa thực thi; **materialized view** lưu kết quả cần được refresh. Không nên đồng nhất hai loại chỉ vì đều có chữ `VIEW`.

## 11. Cache và chiến lược vô hiệu hóa (invalidation)

Cache thường xuất hiện khi cần giảm độ trễ đọc hoặc tải DBMS, ví dụ cache chi tiết đơn hàng được yêu cầu nhiều lần trong một phút.

Ba mẫu phổ biến:

### 11.1. Cache-aside

```text
Đọc:
    nếu cache có dữ liệu → trả cache
    nếu cache thiếu → đọc DB nguồn rồi ghi cache, trả kết quả

Ghi:
    cập nhật DB nguồn
    vô hiệu hóa cache liên quan sau khi ghi thành công
```

Ưu điểm: đơn giản và chỉ cache những khóa được truy cập. Nguy cơ: **cửa sổ cạnh tranh** giữa việc đọc/đổ đầy cache và hành động vô hiệu hóa. Một request có thể đọc dữ liệu cũ rồi ghi lại vào cache sau khi luồng ghi đã xóa khóa cache. Nếu yêu cầu nhất quán mạnh, phải xử lý cuộc đua này bằng version, khóa, giao thức cập nhật hoặc chọn đường đọc nguồn.

### 11.2. TTL (time-to-live)

Đặt cache hết hạn sau một khoảng thời gian. TTL giúp giới hạn thời gian sống của một mục **nếu hệ cache thực thi đúng và không có cơ chế khác làm kéo dài mục cũ**; nó không bảo đảm mọi yêu cầu luôn thấy dữ liệu mới ngay sau commit.

Nếu TTL là 5 phút, bản sao có thể còn cũ tới gần 5 phút trong trường hợp xấu theo giả định cache bắt đầu ngay trước thay đổi. Con số 5 phút ở đây **chỉ là ví dụ cấu hình**, không phải ngưỡng khuyến nghị cho dữ liệu tài chính.

### 11.3. Write-through, write-behind và sự cố

- **Write-through:** thao tác ghi cập nhật nơi lưu chính và cache theo một quy trình. Cần xác định điều gì xảy ra nếu một phía thành công còn phía kia thất bại.
- **Write-behind/write-back:** dữ liệu được ghi vào một tầng trước, sau đó đẩy xuống nơi khác. Có thể giảm độ trễ đường ghi nhưng phải thiết kế độ bền, thứ tự, retry và xử lý lỗi.
- **Invalidation theo sự kiện:** sau khi dữ liệu nguồn thay đổi, phát thông điệp “đơn 1001 thay đổi” để các cache xóa hoặc dựng lại giá trị.

**Cache không phải nguồn sự thật** chỉ vì nó trả lời nhanh. Với các quyết định nhạy cảm như kiểm tra quyền, giá thanh toán hoặc số dư, cần chiến lược chống sử dụng dữ liệu quá cũ.

## 12. Chi phí cập nhật: không chỉ là thêm một câu `UPDATE`

Phi chuẩn hóa thường tiết kiệm thao tác đọc bằng cách **chuyển một phần chi phí sang đường ghi**, hoặc sang tác vụ đồng bộ/làm mới. Để đánh giá, phải xét toàn bộ vòng đời dữ liệu.

### 12.1. Những loại chi phí thường tăng

| Loại chi phí | Nguyên nhân | Cách nhận biết |
| --- | --- | --- |
| **Số lần ghi** | Một thay đổi nguồn phải ghi thêm một hoặc nhiều bản sao | Số lệnh ghi, transaction log/WAL, IOPS |
| **Độ trễ ghi** | Tính tổng, giữ khóa, đợi index/trigger hoặc commit | p50/p95/p99 latency đường ghi |
| **Tranh chấp khóa** | Nhiều giao dịch cùng cập nhật một hàng tổng hợp nóng | Lock waits, deadlocks, throughput |
| **Chỉ mục và WAL** | Bản sao có cột/index riêng; cập nhật có thể viết lại bản ghi | Dung lượng index, log, vacuum/compaction |
| **Dung lượng lưu trữ** | Sao chép giá trị vào nhiều hàng/tài liệu | Kích thước bảng và sao lưu |
| **CPU/tính toán lại** | `SUM`/`GROUP BY` hoặc refresh toàn bộ bảng tổng | CPU, truy vấn nền, thời gian job |
| **Hạ tầng sự kiện** | Queue, publisher, consumer, retry, lưu dấu | Queue depth, consumer lag, vận hành |
| **Sửa chữa khi sai** | Reconciliation, backfill, hỗ trợ khách hàng | Thời gian on-call, số hàng lệch |
| **Chi phí thay đổi schema** | Công thức và bản sao cần nâng cấp cùng nhau | Migration time, số đường ghi/read model |
| **Chi phí kiểm thử** | Phải thử đồng thời, lỗi mạng, crash, retry và đúng thứ tự | Bộ integration/chaos tests |

**Không được chỉ tính chi phí của một lệnh SQL.** Một bản sao có thể có hàng triệu dòng và nhiều chỉ mục; thêm một thuộc tính “tiện đọc” có thể làm tăng dữ liệu truyền qua replication, dung lượng backup và thời gian phục hồi.

### 12.2. Fan-out: một giá trị thay đổi, bao nhiêu bản sao phải sửa?

Giả sử tên sản phẩm được sao chép vào mọi dòng đơn hàng.

```text
products.product_name = "Sách SQL cơ bản"
order_items.product_name_cache = "Sách SQL cơ bản"
```

Nếu một sản phẩm xuất hiện trong **20.000 dòng đơn**, đổi tên sản phẩm có thể buộc cập nhật **20.000 bản sao** nếu định nghĩa bản sao là “tên hiện hành”. Trong thiết kế chuẩn hóa, đổi tên ở `products` có thể chỉ cần cập nhật một hàng, còn các truy vấn lấy tên mới qua `JOIN`.

Đây là **write amplification**: một thay đổi logic ở nguồn kéo theo nhiều ghi vật lý. Với bản sao lịch sử (“tên sản phẩm hiển thị tại thời điểm mua”), **không nên cập nhật theo tên hiện hành**; đó là một quy tắc nghiệp vụ khác.

Để ước lượng số dòng có thể bị ảnh hưởng trên dữ liệu nguồn `order_items` của bài:

```sql
SELECT product_id, COUNT(*) AS referring_lines
FROM order_items
GROUP BY product_id
ORDER BY referring_lines DESC, product_id;
```

Câu truy vấn **đếm dòng tham chiếu**, không giả định bảng thực tế đã lưu `product_name_cache`. Số hàng tham chiếu lớn cho thấy mức độ fan-out tiềm tàng nếu quyết định sao chép một thuộc tính hiện hành.

### 12.3. Cập nhật một hàng tổng hợp nóng

Nếu mọi giao dịch bán hàng đều cập nhật `daily_sales(total_vnd)` cho **cùng một ngày**, bản ghi ngày đó có thể trở thành **hot row**:

```text
Giao dịch A ──┐
Giao dịch B ──┼──> Cùng UPDATE daily_sales ngày hôm nay
Giao dịch C ──┘
```

Một thiết kế chỉ ghi một dòng tổng giúp đọc cực nhanh, nhưng nhiều luồng ghi phải tranh chấp cùng hàng. Giải pháp có thể là:

- Tính tổng khi đọc nếu lưu lượng chưa lớn.
- Duy trì tổng theo nhiều phân vùng/shard rồi cộng khi đọc.
- Xử lý sự kiện bất đồng bộ thành những lô cập nhật.
- Duy trì bảng tổng theo khoảng thời gian/nhóm nhỏ hơn.
- Chọn cơ chế lock và transaction phù hợp nếu cần nhất quán mạnh.

Mỗi giải pháp lại có chi phí và độ phức tạp riêng. Không có “phi chuẩn hóa = nhanh hơn” cho cả đường đọc và đường ghi.

## 13. Một mô hình định lượng đơn giản để đánh giá đánh đổi

Giả sử một màn hình được truy cập **500.000 lần/ngày**. Đọc từ dữ liệu tổng hợp có thể làm giảm **4 ms độ trễ** so với truy vấn phải tổng hợp dòng, trong môi trường thử nghiệm tương tự thực tế. Mỗi ngày có **10.000 lần cập nhật nguồn**, và việc duy trì bản sao làm tăng trung bình **2 ms xử lý trên đường ghi**.

Ước lượng cộng dồn theo số yêu cầu:

```text
Tiết kiệm độ trễ đọc:
    500.000 × 4 ms = 2.000.000 ms
                   = 2.000 giây cộng dồn/ngày

Tăng độ trễ ghi:
     10.000 × 2 ms = 20.000 ms
                   = 20 giây cộng dồn/ngày
```

**Không được kết luận tự động “lợi 100 lần”.** Đây chỉ là phép cộng thời gian chờ theo yêu cầu, **không phải** đo trực tiếp CPU, I/O, tiền hạ tầng hay năng lực xử lý. Các yêu cầu chạy đồng thời; vài ms có thể là thời gian chờ mạng/khóa, không phải tài nguyên tính toán bị tiêu thụ độc lập. Còn có thể có chi phí queue, refresh, log, backup, sửa sai và tác động p99.

Một bảng đánh giá thực tế cần tối thiểu:

| Đại lượng | Nên đo gì? |
| --- | --- |
| Tần suất đọc | Số request/giây, phân bố theo giờ, p95/p99 |
| Tần suất ghi | Số update/insert/delete, tỉ lệ đụng cùng aggregate |
| Chi phí đường đọc gốc | Latency, CPU, buffer reads, số hàng quét |
| Chi phí đường đọc phi chuẩn hóa | Latency, cache hit ratio, số bytes trả về |
| Chi phí đường ghi bổ sung | Latency, WAL/IOPS, lock waits, deadlocks |
| Dung lượng bản sao | Tổng bytes bảng/index/backup, tốc độ tăng |
| Chất lượng dữ liệu | Số và giá trị sai lệch, tuổi bản sao, thời gian phục hồi |
| Mức nhất quán được yêu cầu | Đọc ngay sau ghi, giới hạn độ trễ, fallback |

### 13.1. Ước lượng lưu trữ sơ bộ

Nếu một thuộc tính trung bình **200 byte** được sao chép tới **2 triệu hàng**, riêng phần dữ liệu thô thêm vào có thể xấp xỉ:

```text
200 byte × 2.000.000 = 400.000.000 byte
                      ≈ 400 MB (theo hệ thập phân)
```

Con số này **chưa tính** overhead của row/page, index, WAL, replication, backup, phiên bản bản ghi và nén. Nó cũng không cho biết bản sao có thật sự tiêu tốn đúng 400 MB trên đĩa hay không, vì cơ chế lưu trữ khác nhau giữa DBMS.

Để quyết định, phải đo kích thước thật sau khi tạo dữ liệu tương tự workload và xem lợi ích đọc có tương xứng với dung lượng/chi phí vận hành tăng lên không.

## 14. Sai lệch do transaction và mức cô lập

Ngay cả trong một DBMS, **cách đọc và cách ghi đồng thời** có thể tạo kết quả khó hiểu nếu người thiết kế chỉ nhìn vào một câu SQL.

### 14.1. Atomicity không đồng nghĩa mọi logic đọc–sửa–ghi an toàn

Giả sử hai transaction cùng tính lại tổng cho cùng đơn bằng cách đọc các dòng trước khi lấy khóa cần thiết. Một giao dịch có thể sử dụng **snapshot không phản ánh thay đổi của giao dịch kia**; cuối cùng một phép ghi có thể làm bản tổng hợp lệch nếu quy trình cập nhật không được phối hợp.

Một giao thức hợp lý trong mô hình minh họa:

```text
BEGIN
    SELECT orders WHERE order_id = X FOR UPDATE
    Thay đổi order_items của X
    Tính lại hoặc cập nhật delta cho tổng của X
    Tăng phiên bản và ghi outbox nếu cần
COMMIT
```

**Điều kiện:** các đường ghi khác cũng phải tuân thủ việc khóa hàng cha trước khi sửa dòng của đơn, kể cả script nền. Trong PostgreSQL, những transaction dùng mức cô lập cao hơn như `REPEATABLE READ`/`SERIALIZABLE` có thể cần retry khi xảy ra xung đột; không được dựa vào mô tả đơn giản này để bỏ kiểm thử đồng thời.

### 14.2. Cập nhật nhiều tổng dễ phát sinh deadlock

Một thao tác chuyển dòng từ đơn X sang Y có thể cần cập nhật hai tổng. Nếu transaction A khóa X rồi Y, trong khi transaction B khóa Y rồi X, hai bên có thể đợi nhau tạo thành **deadlock**.

Giảm rủi ro bằng cách:

- Chốt thứ tự khóa ổn định, ví dụ khóa `order_id` nhỏ trước lớn sau.
- Giữ transaction đủ ngắn.
- Chỉ cập nhật những aggregate thật sự liên quan.
- Có chính sách retry cho lỗi deadlock/serialization failure.
- Ghi nhận và giám sát số lần xung đột.

Việc thêm cache tổng ở hàng cha có thể khiến những thao tác trước đây chỉ ghi hai dòng độc lập bây giờ phải tranh chấp trên hàng tổng chung.

### 14.3. Đọc bản sao trên replica

Dữ liệu nguồn và cache trong cùng DB primary có thể được commit nguyên tử, nhưng một **read replica** được sao chép bất đồng bộ có thể vẫn hiển thị phiên bản cũ trong một khoảng thời gian. Nếu client vừa ghi trên primary rồi đọc từ replica, nó có thể chưa thấy thay đổi mới.

Phải phân biệt:

- **Sai lệch nội bộ giữa hai biểu diễn** của một trạng thái đã commit.
- **Độ cũ của toàn bộ bản sao DB/replica** so với primary.
- **Độ cũ của projection bên ngoài** so với database nguồn.

Cả ba đều ảnh hưởng điều người dùng thấy, nhưng cơ chế giải quyết không giống nhau. Nếu cần *read-your-writes*, có thể chọn đọc primary, dùng version/watermark hoặc cơ chế nhất quán do kiến trúc cung cấp.

## 15. Đối soát và sửa chữa bản sao bị lệch

Một hệ thống phi chuẩn hóa tốt **không chỉ cố gắng tránh lỗi**; nó còn phải có khả năng **phát hiện, định lượng và sửa chữa** khi sai lệch xảy ra.

### 15.1. Truy vấn phát hiện tổng sai

Với dữ liệu PostgreSQL của bài, truy vấn sau so sánh tổng lưu sẵn với tổng tính lại từ nguồn:

```sql
SELECT
    o.order_id,
    o.cached_total_vnd,
    COALESCE(SUM(i.line_total_vnd), 0)::NUMERIC(18, 2)
        AS source_total_vnd,
    o.cached_total_vnd
      - COALESCE(SUM(i.line_total_vnd), 0) AS difference_vnd
FROM orders AS o
LEFT JOIN order_items AS i
    ON i.order_id = o.order_id
GROUP BY o.order_id, o.cached_total_vnd
HAVING o.cached_total_vnd IS DISTINCT FROM
       COALESCE(SUM(i.line_total_vnd), 0);
```

Nếu đồng bộ đúng và dữ liệu mẫu không bị thay đổi, kết quả **0 hàng**. Nếu một đơn có cache sai, truy vấn trả ID và mức chênh lệch.

Tại sao dùng `IS DISTINCT FROM`? Trong PostgreSQL, nó có ngữ nghĩa so sánh được xác định cả khi có `NULL`. Ở schema này `cached_total_vnd NOT NULL`, còn `COALESCE` đã thay tổng rỗng thành 0, nên phép so sánh thông thường cũng có thể dùng; cách viết trên làm rõ chủ đích đối soát khi thay đổi lược đồ.

**Nhưng đối soát cũng cần snapshot nhất quán.** Khi nhiều giao dịch đang sửa dữ liệu, thời điểm đọc và mức cô lập có thể khiến kết quả phản ánh một trạng thái trung gian hoặc độ trễ hợp lệ của kiến trúc. Với projection eventual consistency, nên so theo **version/watermark** chứ không phải luôn kỳ vọng bằng nhau tại mọi mili giây.

### 15.2. Sửa chữa một đơn có kiểm soát

```sql
BEGIN;

SELECT order_id
FROM orders
WHERE order_id = 1001
FOR UPDATE;

UPDATE orders AS o
SET cached_total_vnd = (
        SELECT COALESCE(SUM(i.line_total_vnd), 0)
        FROM order_items AS i
        WHERE i.order_id = o.order_id
    ),
    version = version + 1
WHERE o.order_id = 1001;

COMMIT;
```

Quy trình này tính lại từ nguồn trong cùng transaction. Nó thích hợp **khi công thức và dữ liệu nguồn là đúng**, có giao thức khóa phù hợp và không có consumer khác đè lại bằng bản cũ. Việc tăng phiên bản nên tương thích với hệ thống phát sự kiện/projection nếu có; trong ví dụ độc lập, nó chỉ là thông tin hỗ trợ.

Với dữ liệu sản xuất nhiều triệu đơn, không nhất thiết quét đối soát toàn bảng mọi phút. Có thể:

- Kiểm tra những đơn vừa thay đổi.
- Chia công việc theo khoảng ID/thời gian.
- Đối soát theo tỷ lệ mẫu và theo lô đầy đủ định kỳ.
- Lưu `source_version`, `projection_version`, `last_reconciled_at` để đo độ mới.
- Có hàng đợi sửa chữa riêng, tránh làm nghẽn đường giao dịch.
- Kiểm tra lại sau sửa, báo cáo số hàng và tổng giá trị đã điều chỉnh.

### 15.3. Đừng “sửa” sai lệch bằng cách đổi nguồn cho khớp cache

Nếu tính từ `order_items` ra 420.000 nhưng `cached_total_vnd` là 295.000, không được tự động giảm số lượng/dòng hàng cho tổng khớp cache. **Nguồn sự thật đã được thiết kế phải thắng**, trừ khi điều tra phát hiện chính nguồn bị nhập sai theo bằng chứng nghiệp vụ khác.

Với số tiền đã thanh toán, hóa đơn đã phát hành hoặc giao dịch sổ cái, hành động điều chỉnh cần tuân thủ **quy trình nghiệp vụ và kiểm toán**. Không dùng một lệnh `UPDATE` tiện tay để thay đổi lịch sử tài chính.

## 16. Chọn thời gian làm mới và đo độ mới (freshness)

Bản sao bất đồng bộ không thể chỉ được mô tả bằng “sớm thôi sẽ đúng”. Hãy định nghĩa chỉ tiêu vận hành.

Ví dụ mục tiêu được thiết kế cho **một dashboard không dùng quyết định thanh toán**:

```text
Mục tiêu giả định:
- p95 projection lag <= 30 giây
- p99 projection lag <= 2 phút
- Nếu vượt 5 phút: cảnh báo và hiển thị nhãn "Dữ liệu có thể trễ"
- Nếu lỗi quá lâu: ngừng dùng bản sao cho một số màn hình
```

Các con số **chỉ minh họa cách diễn đạt SLO**, không phải khuyến nghị áp dụng cho mọi hệ.

Nên phân biệt:

- **Event lag:** thời gian từ commit nguồn đến khi event được consumer nhận/xử lý.
- **Projection freshness:** thời gian hoặc phiên bản mới nhất đã phản ánh vào bản sao.
- **Staleness của kết quả đọc:** mức độ một câu trả lời chậm hơn nguồn tại thời điểm truy vấn.
- **Drift về giá trị:** độ chênh lệch nội dung, chẳng hạn số tiền hoặc số lượng không bằng nguồn.
- **Backlog:** số event/aggregate đang chờ xử lý.
- **Repair time:** thời gian từ phát hiện lệch đến phục hồi.

Một bản sao có thể **mới nhưng sai** nếu công thức tính sai, và cũng có thể **cũ nhưng từng đúng** ở thời điểm chụp. Vì vậy cần đo cả **độ mới** và **độ đúng**.

### 16.1. Version và watermark

Nếu `orders.version` tăng cho mỗi thay đổi làm ảnh hưởng projection, consumer có thể ghi `projection_version`. Khi đọc, ứng dụng có thể so:

```text
source_version = 14
projection_version = 12

=> projection chưa phản ánh ít nhất hai phiên bản cuối.
```

Đây là cách biểu diễn độ mới theo **thứ tự thay đổi**, không phụ thuộc hoàn toàn vào đồng hồ của các máy có thể lệch nhau. Nhưng vẫn cần bảo đảm source version tăng đúng, event không bị bỏ sót và consumer có cơ chế xử lý khi mất phiên bản.

## 17. Phi chuẩn hóa theo mục đích: một số tình huống thiết kế

### 17.1. Tên khách hàng trong đơn hàng

**Yêu cầu A:** màn hình quản trị luôn phải hiển thị **tên hiện tại của khách**.

Nguồn thích hợp là `customers.customer_name`. Nếu sao chép thành `orders.customer_name_cache`, đổi tên khách yêu cầu cập nhật nhiều đơn (fan-out) hoặc đồng bộ bất đồng bộ. Có thể cân nhắc `JOIN` trước, vì PostgreSQL có thể tối ưu phép nối theo khóa.

**Yêu cầu B:** hóa đơn phải giữ **tên người mua tại thời điểm xuất hóa đơn**.

Có thể lưu `invoice.customer_name_at_issue` như **snapshot lịch sử** và **không cập nhật nó** khi khách đổi tên về sau. Đây không phải sai lệch cần sửa; thay đổi giá trị lịch sử để khớp thông tin hiện tại mới có thể là sai.

### 17.2. Tổng số sản phẩm trong giỏ

Nếu giỏ chỉ có vài dòng, tính `COUNT(*)` hoặc `SUM(quantity)` thường có thể đủ nhanh. Nếu hệ có hàng triệu lần đọc danh sách giỏ và việc tính tổng đã được đo là nút thắt, có thể lưu `cart.item_count_cache`.

Nhưng cần quyết định **“số loại sản phẩm”** và **“tổng số đơn vị sản phẩm”** có khác nhau không:

```text
Hai dòng hàng, số lượng mỗi dòng = 3 và 2

COUNT(*)      = 2 loại/dòng
SUM(quantity) = 5 đơn vị
```

Nếu API A duy trì `COUNT(*)` còn API B duy trì `SUM(quantity)`, bản sao có thể không phải “sai dữ liệu” theo nghĩa kỹ thuật mà là **hai định nghĩa chỉ số khác nhau**. Phải thống nhất **công thức, bộ lọc và đơn vị** trước khi đồng bộ.

### 17.3. Danh mục sản phẩm và chỉ mục tìm kiếm

Sản phẩm có thể thuộc nhiều danh mục qua bảng `product_categories`. Để tìm kiếm nhanh, hệ tìm kiếm bên ngoài có thể lưu danh sách tên danh mục trong document của từng sản phẩm.

Đổi tên một danh mục có thể làm nhiều sản phẩm cần reindex. Nếu thao tác đổi tên có fan-out rất lớn, nên cân nhắc:

- Rebuild có phân lô, theo dõi tiến độ.
- Dùng ID danh mục và hiển thị tên qua dữ liệu khác khi cần.
- Cho phép trễ có nhãn rõ ràng nếu nghiệp vụ chấp nhận.
- Thiết kế pipeline retry và đối soát.

### 17.4. Tổng doanh thu ngày trong kho dữ liệu

`daily_sales` có thể dùng cho dashboard phân tích với refresh theo lô. Cần công bố rõ:

- Chỉ tính đơn trạng thái nào?
- Dùng thời điểm đặt đơn, thanh toán hay hoàn tiền?
- Tiền tệ được đổi theo tỉ giá thời điểm nào?
- Có trừ hoàn tiền/giảm giá/thuế không?
- Báo cáo “ngày” tính theo múi giờ nào?
- Dữ liệu đến trễ được ghi bù vào ngày cũ hay ngày xử lý?

Nếu định nghĩa chưa rõ, bản tổng hợp dù được refresh đúng giờ vẫn có thể **sai về mặt nghiệp vụ**.

## 18. Quy trình quyết định có nên phi chuẩn hóa

Nên đánh giá theo từng truy vấn hoặc luồng sử dụng, không theo niềm tin rằng mô hình nào hiện đại hơn.

### Bước 1 — Xác định nguồn sự thật

Liệt kê các trường là nguồn; các trường tính lại được; các snapshot lịch sử. Với mỗi bản sao dự kiến, ghi **công thức/nguồn truy xuất chuẩn**.

### Bước 2 — Chứng minh vấn đề đọc thực sự tồn tại

Thử trước những cách ít rủi ro:

- Thêm chỉ mục đúng cột `WHERE`/`JOIN`.
- Viết lại truy vấn và giới hạn dữ liệu trả về.
- Phân trang/batch đọc và tránh truy vấn N+1 từ ORM.
- Kiểm tra thống kê, kế hoạch `EXPLAIN`.
- Tối ưu cache tạm với quy tắc rõ ràng nếu phù hợp.

Nếu `JOIN` giữa hai bảng đã đủ nhanh, lưu lặp một cột tên ở hàng triệu đơn có thể không mang lại lợi ích tương xứng.

### Bước 3 — Chọn mức đúng và độ trễ

Xác định liệu bản sao:

- **Phải đúng cùng commit** với nguồn.
- **Được phép cập nhật trong vài giây/phút**, có watermark và fallback.
- **Chỉ cần nhất quán theo ngày/giờ báo cáo**.

Ghi rõ người sở hữu cam kết, cách hệ thống xử lý khi bản sao quá cũ.

### Bước 4 — Chọn một đường ghi chủ đạo

- Transaction ứng dụng với khóa và logic chung.
- Trigger DBMS được quản lý, kiểm thử.
- Outbox/CDC và consumer idempotent.
- Materialized view/job refresh.
- Cache-aside với invalidation/version.

Không cần triển khai tất cả. Mỗi đường ghi thêm một lớp cần duy trì, cảnh báo và phục hồi.

### Bước 5 — Đo chi phí trên dữ liệu giống thực tế

So sánh truy vấn chuẩn hóa với read model theo p50/p95/p99, throughput, CPU, I/O. Đồng thời đo WAL, dung lượng, lock waits, deadlocks, thời gian refresh, event lag và số bản sao cần cập nhật khi một thực thể thay đổi.

### Bước 6 — Chuẩn bị đối soát và rollback

Có khả năng so kết quả với nguồn, rebuild theo lô và **quay về đường đọc nguồn** nếu projection lỗi. Nếu schema/logic mới không đạt lợi ích dự kiến, nên có cách tắt/loại bỏ bản sao mà không mất dữ liệu nguồn.

## 19. Bảng so sánh các lựa chọn đồng bộ

| Lựa chọn | Độ mới thường hướng tới | Chi phí đường ghi | Chi phí vận hành | Rủi ro chính |
| --- | --- | --- | --- | --- |
| **Không lưu bản sao**; tính qua `JOIN`/`SUM` | Đọc nguồn theo transaction/snapshot | Thấp hơn về số bản sao cần ghi | Ít pipeline đồng bộ | Đọc tổng hợp có thể tốn |
| **Cột lưu sẵn + transaction ứng dụng** | Cùng commit trong một DB | Tăng do đọc/tính/ghi và khóa | Logic ghi, đồng thời | API hoặc job bỏ sót giao thức |
| **Trigger DBMS** | Cùng transaction trong DB | Tăng, có thể gây tranh chấp | Debug/triển khai trigger | Thiếu nhánh, vòng lặp, chi phí ẩn |
| **Projection qua outbox/CDC** | Cuối cùng nhất quán theo lag | Ghi outbox/log, đường ghi nguồn nhẹ hơn | Queue, consumer, retry, version | Event lặp/trễ/sai thứ tự |
| **Materialized view** | Theo lần refresh | Ít chi phí trên từng ghi nguồn nếu chỉ refresh theo lịch | Job, lock/CPU refresh | Stale giữa các lần refresh |
| **Cache TTL/invalidation** | Tùy TTL và giao thức cache | Chi phí cache/invalidation | Mất cache, hit ratio, race | Cache trả dữ liệu cũ |
| **Bảng báo cáo làm mới theo lô** | Theo kỳ báo cáo | Chi phí ETL riêng | Pipeline, backfill, kiểm chứng | Định nghĩa chỉ số sai, dữ liệu đến trễ |

Đây là đánh giá **định tính**, không xếp hạng hiệu năng tuyệt đối. Chi phí và bảo đảm thực tế khác nhau giữa hệ quản trị, hạ tầng và cách triển khai.

## 20. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Phi chuẩn hóa là sai quy tắc thiết kế.” | Phi chuẩn hóa có chủ đích có thể phù hợp, nhưng cần hợp đồng nhất quán và đo lợi ích. |
| “Bỏ JOIN chắc chắn nhanh hơn.” | JOIN đúng khóa/index có thể rất nhanh; bản sao làm tăng chi phí ghi và dung lượng. |
| “Một bản sao khác dữ liệu hiện tại luôn là lỗi.” | Snapshot lịch sử có thể **cố ý** khác giá hoặc tên hiện tại; phải xem ngữ nghĩa. |
| “Chỉ cần cập nhật cache sau mỗi INSERT.” | UPDATE, DELETE, thay đổi trạng thái và quy tắc tính cũng làm cache sai. |
| “Cứ đặt trong một transaction là hết lost update.” | Cần giao thức khóa hoặc cập nhật có điều kiện/mức cô lập phù hợp. |
| “Trigger tự bảo đảm mọi sự thật.” | Trigger phải xử lý đủ ca, có thể gây khóa lâu và xung đột. |
| “Outbox làm consumer chạy đúng một lần.” | Outbox giúp liên kết commit với sự kiện; consumer vẫn cần idempotency/retry/thứ tự. |
| “Sự kiện nào đến sau thì phải mới hơn.” | Hệ bất đồng bộ có thể giao sai thứ tự; cần version theo aggregate. |
| “Materialized view luôn tự cập nhật theo bảng nguồn.” | PostgreSQL materialized view cần refresh thích hợp; có thể stale. |
| “TTL 5 phút thì mọi đọc luôn đúng trong 5 phút.” | TTL chỉ quy định hạn sống theo cách cấu hình; dữ liệu vẫn có thể cũ trong khoảng đó. |
| “`CHECK (cached_total >= 0)` bảo đảm tổng đúng.” | Nó chỉ chặn tổng âm; không so với mọi dòng hàng. |
| “Tổng ngày bằng nhau nghĩa là dữ liệu không lệch.” | Hai sai lệch trái dấu có thể triệt tiêu ở tổng; cần đối soát theo khóa/phiên bản. |
| “Chỉ cần đối soát khi có sự cố.” | Nên giám sát định kỳ để phát hiện drift âm thầm và kiểm chứng pipeline. |
| “Tăng ghi 2 ms không đáng kể.” | Cần xét p99, hot row, index/WAL, fan-out và tổng tải đồng thời. |
| “Nếu hệ thống có cache thì cache là nguồn sự thật.” | Nguồn sự thật do mô hình nghiệp vụ định nghĩa, không do tốc độ đọc quyết định. |
| “Nhân đôi tên khách trong đơn luôn phải đồng bộ.” | Nếu là tên tại thời điểm xuất hóa đơn, đó là snapshot lịch sử; không tự sửa theo tên hiện tại. |

## 21. Thực hành: chọn và kiểm chứng giải pháp phi chuẩn hóa

Các bài dùng dữ liệu mẫu:

```text
customers(10, "An")
products(101, 125000), (102, 45000)
orders(1001, cached_total_vnd=295000, version=1)
order_items(1001,1,101,2,125000), (1001,2,102,1,45000)
```

từ mục 5. Nếu đã chạy những ví dụ transaction có `ROLLBACK`, dữ liệu mẫu không bị thay đổi. Với bài cố ý làm sai, luôn thử trong môi trường thực hành và hoàn tác phù hợp.

### Bài 1 — Phân biệt snapshot với bản sao hiện tại

Một sản phẩm đổi giá niêm yết từ 125.000 lên 140.000 sau khi khách đã đặt đơn với đơn giá 125.000.

**Câu hỏi:** `order_items.unit_price_vnd` có nên tự động đổi thành 140.000 không? Nếu `product_name_cache` trong màn hình danh sách được định nghĩa là “tên hiện tại”, nó cần làm gì khi tên sản phẩm đổi?

**Gợi ý đáp án:** đơn giá lúc mua là **snapshot lịch sử** nên không tự cập nhật theo giá hiện tại. Tên sản phẩm **hiện tại** nếu được lưu lặp thì cần đồng bộ theo định nghĩa, hoặc đọc trực tiếp từ `products`.

### Bài 2 — Tìm phép tính đúng

Đơn 1001 có:

```text
2 × 125.000
1 ×  45.000
```

Nếu dòng đầu đổi số lượng thành 3, hãy tính tổng mới và chênh lệch so với cache cũ.

**Đáp án:** tổng mới là `420000`, cache cũ `295000`, chênh lệch nguồn trừ cache là `125000`.

### Bài 3 — Tái hiện drift an toàn

Chạy đoạn `BEGIN`/`UPDATE`/`SELECT`/`ROLLBACK` ở mục 6. Trước khi rollback, dự đoán giá trị `cached_total_vnd` và `computed_total_vnd`.

**Đáp án:** `295000` và `420000`. Sau rollback, cả hai đường đọc trở về `295000` theo dữ liệu ban đầu.

### Bài 4 — Viết truy vấn đối soát

Viết câu SQL liệt kê đơn có `cached_total_vnd` khác tổng dòng hàng, kèm giá trị lệch. Giải thích vì sao phải dùng `LEFT JOIN` và `COALESCE` nếu muốn tính cả đơn chưa có dòng.

**Gợi ý:** dùng truy vấn ở mục 15; `LEFT JOIN` giữ đơn chưa có dòng, `COALESCE(SUM(...),0)` quy định tổng của đơn rỗng bằng 0. Không dùng `COUNT(*)` để đếm dòng sau `LEFT JOIN` mà bỏ qua hàng nối rỗng.

### Bài 5 — Chọn cập nhật tương đối hay tính lại

Giả sử thêm dòng `2 × 45000` vào đơn. Hãy mô tả hai cách cập nhật tổng:

1. Tính lại `SUM` toàn bộ dòng.
2. Cộng delta `90000`.

**Gợi ý đáp án:** cả hai có thể cho `385000` nếu bắt đầu từ `295000`, nhưng tính lại có thể sửa lệch cũ, còn delta dựa vào cache cũ đúng và chỉ được áp dụng một lần. Cả hai cần transaction và giao thức đồng thời phù hợp.

### Bài 6 — Chọn cơ chế cho bảng tổng theo ngày

Dashboard doanh thu hiển thị xu hướng theo ngày, chấp nhận dữ liệu trễ đến lần làm mới tiếp theo. Số lượng giao dịch lớn và không dùng dashboard để xác nhận thanh toán.

**Câu hỏi:** nên cân nhắc materialized view/ETL batch hay bắt mọi giao dịch cập nhật một hàng tổng ngày?

**Gợi ý:** materialized view hoặc ETL batch là ứng viên hợp lý vì chấp nhận độ cũ. Cập nhật cùng hàng `daily_sales` cho mọi transaction có thể gây hot-row contention; cần đo workload trước khi quyết định.

### Bài 7 — Sự kiện xử lý lặp

Consumer nhận cùng một sự kiện “cộng thêm 50.000” hai lần vì publisher retry.

**Câu hỏi:** nếu chỉ cộng delta thì tổng bị lệch bao nhiêu? Nêu hai biện pháp tránh.

**Đáp án:** bị tăng thừa `50000`. Dùng lưu dấu event id và áp dụng trong cùng transaction với projection, hoặc dùng event chứa trạng thái đầy đủ + version và upsert idempotent theo phiên bản.

### Bài 8 — Sự kiện đến sai thứ tự

Projection hiện ở phiên bản 8, tổng 300.000. Một sự kiện cũ phiên bản 7 có tổng 250.000 đến muộn.

**Câu hỏi:** có nên ghi đè projection không? Vì sao?

**Đáp án:** không nếu ứng dụng dùng chính sách trạng thái phiên bản tăng và chỉ chấp nhận `incoming_version > stored_version`. Cần chắc rằng version được tăng đúng với mọi thay đổi ảnh hưởng dữ liệu.

### Bài 9 — Chọn mức nhất quán

Phân loại khả năng chấp nhận độ trễ cho:

1. Cache số lượt xem bài viết.
2. Số dư dùng để phê duyệt chuyển tiền.
3. Danh sách sản phẩm trong công cụ tìm kiếm.
4. Quyền truy cập vào hồ sơ nhạy cảm.
5. Báo cáo doanh thu tháng trước.

**Gợi ý:** số lượt xem, tìm kiếm và báo cáo có thể chấp nhận projection trễ theo hợp đồng; kiểm soát chuyển tiền và quyền nhạy cảm cần đường kiểm tra đáng tin cậy, không thể dựa duy nhất vào cache có thể cũ. Mức cam kết cụ thể do nghiệp vụ quyết định.

### Bài 10 — Ước lượng fan-out

Một tên danh mục được sao chép vào 60.000 tài liệu sản phẩm. Một lần đổi tên cần đồng bộ bao nhiêu bản sao nếu định nghĩa là tên hiện tại?

**Đáp án:** tối đa 60.000 tài liệu theo giả định mỗi tài liệu chứa một bản sao liên quan; phải xét liệu có những tài liệu không thuộc danh mục và cách phân lô/reindex/đối soát. Số thực tế phụ thuộc cấu trúc dữ liệu.

### Bài 11 — Phân tích cuộc đua cập nhật

Hai request đọc cache tổng là 100.000; request A thêm 20.000, B thêm 30.000. Mỗi request gửi `UPDATE ... SET cached_total = <giá trị tự tính>`.

**Câu hỏi:** vì sao có thể thu được 130.000 thay vì 150.000? Nêu cách tránh.

**Gợi ý:** T2 ghi đè kết quả của T1 theo giá trị cũ; dùng `UPDATE ... SET cached_total = cached_total + delta` trong transaction tương ứng, hoặc khóa/optimistic version và retry.

### Bài 12 — Thiết kế kế hoạch triển khai

Một đội kỹ thuật muốn thay phép `SUM(order_items)` bằng `orders.cached_total_vnd` cho trang danh sách.

Hãy viết kế hoạch ngắn có:

- Truy vấn cần tối ưu và số liệu ban đầu.
- Nguồn sự thật và công thức tổng.
- Các lệnh INSERT/UPDATE/DELETE làm thay đổi nguồn.
- Giao thức đồng bộ, xử lý xung đột và rollback.
- Câu đối soát và khả năng rebuild cache.
- Metrics độ mới/đúng và chi phí ghi.
- Cách chuyển hướng đọc về nguồn nếu bản sao sai.

**Gợi ý:** kế hoạch đạt yêu cầu phải giải thích được **không tạo nguồn sự thật thứ hai mâu thuẫn** chỉ vì muốn một màn hình nhanh hơn.

### Bài 13 — Phân biệt tổng đúng về số và đúng về nghĩa

Báo cáo ghi tổng doanh thu 10 triệu đồng, trùng với kết quả nhóm khác. Nhưng một bên chỉ tính đơn `confirmed`, bên kia tính cả đơn `cancelled` và trừ thêm refund.

**Câu hỏi:** có thể kết luận hai báo cáo tương đương không?

**Đáp án:** không. Hai số tổng trùng có thể là ngẫu nhiên; cần đối chiếu **đơn vị quan sát, công thức, trạng thái lọc, thời điểm và các hàng nguồn**. Đây là sai lệch ngữ nghĩa, không được chữa bằng cách “cố làm hai số bằng nhau”.

## 22. Checklist vận hành cho một bản sao phi chuẩn hóa

Trước khi đưa ra môi trường sử dụng thật, hãy xác nhận:

- [ ] Có một **nguồn sự thật** và định nghĩa bản sao rõ ràng?
- [ ] Đã phân biệt **snapshot lịch sử** với **cache của giá trị hiện tại**?
- [ ] Công thức tính có quy định trạng thái, đơn vị, tiền tệ, múi giờ và xử lý `NULL`?
- [ ] Đã liệt kê mọi đường ghi **INSERT, UPDATE, DELETE**, kể cả API, job, migration và backfill?
- [ ] Có **một cơ chế chủ đạo** cập nhật bản sao, không bị cộng hai lần giữa app và trigger?
- [ ] Nếu cần cùng commit, transaction có khóa/điều kiện đồng thời phù hợp và xử lý retry?
- [ ] Nếu dùng sự kiện, có outbox/CDC đáng tin, idempotency, version/order, retry và giám sát lag?
- [ ] Nếu dùng cache/materialized view, hợp đồng độ cũ và hành vi khi refresh thất bại đã rõ?
- [ ] Đã có **truy vấn đối soát**, kế hoạch rebuild và đường fallback về nguồn?
- [ ] Đã đo **tần suất đọc, ghi, fan-out, p95/p99, CPU, I/O, lock, WAL và dung lượng**?
- [ ] Có chiến lược xử lý lỗi khi bản sao quá cũ hoặc chênh lệch vượt ngưỡng?
- [ ] Đã thử các trường hợp chèn/sửa/xóa, rollback, hai giao dịch đồng thời, crash, retry lặp và sự kiện sai thứ tự?

## 23. Tổng kết

**Phi chuẩn hóa** có thể giảm chi phí đọc bằng cách lưu sẵn dữ liệu dẫn xuất hoặc tổ chức một bản sao tối ưu truy cập. Đổi lại, cùng một sự thật có thể xuất hiện ở nhiều nơi, khiến hệ thống phải bảo đảm **đồng bộ, tính đúng đắn và khả năng sửa chữa**.

Năm nguyên tắc cần nhớ:

1. **Định nghĩa nguồn sự thật và ngữ nghĩa dữ liệu trước.** Không nhầm giá lịch sử với giá hiện tại, hoặc bản tổng hợp với dữ liệu gốc.
2. **Chọn mức nhất quán theo mức độ rủi ro.** Giá trị quyết định tiền, quyền và tồn kho không nên phụ thuộc duy nhất vào bản sao có thể cũ; dashboard có thể dùng dữ liệu làm mới theo lịch nếu công bố rõ.
3. **Chọn cơ chế đồng bộ phù hợp.** Transaction/trigger cho trường hợp cần cùng commit trong một DB; outbox/CDC cho projection bất đồng bộ; materialized view/job cho tổng hợp theo kỳ; cache có chiến lược invalidation.
4. **Tính đủ chi phí cập nhật.** Không chỉ có một `UPDATE` bổ sung mà còn fan-out, lock, WAL, index, backup, retry, đối soát và độ phức tạp vận hành.
5. **Luôn có khả năng kiểm chứng và phục hồi.** Dùng truy vấn đối soát, phiên bản, metrics độ mới và cơ chế rebuild/fallback để tránh sai lệch âm thầm kéo dài.

Câu hỏi then chốt là: **“Lợi ích đọc đo được có xứng đáng với chi phí duy trì thêm một bản sao, và hệ thống sẽ chứng minh bản sao đó đúng trong giới hạn nào?”**. Trả lời được câu hỏi ấy mới biến phi chuẩn hóa từ một mẹo tăng tốc thành một quyết định thiết kế cơ sở dữ liệu có kiểm soát.
