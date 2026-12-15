# Những bài toán cốt lõi: lưu trữ, tìm kiếm, cập nhật và chia sẻ dữ liệu

Một ứng dụng có thể bắt đầu bằng vài biến trong bộ nhớ hoặc một tệp dữ liệu. Nhưng khi dữ liệu phải tồn tại qua nhiều lần khởi động, được tìm kiếm nhanh, thay đổi chính xác và phục vụ nhiều người cùng lúc, cách quản lý ấy sớm bộc lộ giới hạn. **Hệ quản trị cơ sở dữ liệu (Database Management System – DBMS)** cung cấp những cơ chế để giải quyết bốn nhóm bài toán nền tảng: **lưu trữ, tìm kiếm, cập nhật và chia sẻ dữ liệu**.

Bốn nhóm này liên quan chặt chẽ với nhau. Lưu được dữ liệu nhưng không tìm được bản ghi cần thiết thì ứng dụng khó sử dụng; tìm được nhưng cập nhật sai khi nhiều người thao tác thì kết quả không đáng tin; cập nhật đúng ở một nơi nhưng các thành phần khác nhìn thấy dữ liệu không phù hợp thì hệ thống vẫn gặp sự cố.

Sau bài này, người học có thể:

- Nhận diện yêu cầu kỹ thuật ẩn sau mỗi thao tác dữ liệu thông thường.
- Giải thích vai trò của bảng, khóa, ràng buộc, truy vấn, chỉ mục và giao dịch trong một hệ quản trị cơ sở dữ liệu quan hệ.
- Phân tích tình huống nhiều người đọc, ghi cùng một dữ liệu và hậu quả nếu thiếu kiểm soát đồng thời.
- Đặt các câu hỏi cơ bản khi lựa chọn mô hình dữ liệu, cách kết nối và cách vận hành một kho dữ liệu dùng chung.

## 1. Tình huống xuyên suốt: cửa hàng bán hàng trực tuyến

Giả sử một cửa hàng có website đặt hàng, màn hình quản trị kho và hệ thống báo cáo. Một sản phẩm có mã `SP-101`, giá 250.000 đồng và **chỉ còn một sản phẩm trong kho**. Hai khách hàng cùng bấm đặt mua trong khoảng thời gian rất ngắn.

Ở bề mặt, ứng dụng chỉ cần hiển thị sản phẩm và tạo đơn hàng. Bên dưới, hệ thống phải trả lời một loạt câu hỏi:

| Bài toán | Câu hỏi thực tế | Nếu xử lý không tốt |
|---|---|---|
| **Lưu trữ** | Thông tin sản phẩm, khách hàng và đơn hàng được giữ ở đâu, có còn sau khi máy chủ khởi động lại không? | Mất dữ liệu, đơn hàng thiếu thông tin, dữ liệu mâu thuẫn. |
| **Tìm kiếm** | Làm sao tra sản phẩm theo mã, lọc đơn của một khách hàng và thống kê doanh thu? | Trang tải chậm, báo cáo tốn tài nguyên hoặc tìm sai bản ghi. |
| **Cập nhật** | Khi hai khách cùng mua món hàng cuối cùng, ai được mua và tồn kho giảm như thế nào? | Bán vượt tồn kho, tạo đơn nửa chừng, ghi đè thay đổi của nhau. |
| **Chia sẻ** | Website, nhân viên kho và bộ phận báo cáo cùng dùng dữ liệu ra sao? | Mỗi bên giữ một phiên bản khác nhau; truy cập trái phép hoặc dữ liệu hiển thị chậm cập nhật. |

Đây không phải bốn tính năng tách biệt. **Một lần đặt hàng thường sử dụng cả bốn**: tìm sản phẩm đã lưu, cập nhật tồn kho và đơn hàng, rồi chia sẻ trạng thái mới với các màn hình liên quan.

## 2. Lưu trữ: giữ dữ liệu bền vững, có cấu trúc và có ý nghĩa

### 2.1. Lưu trữ không chỉ là ghi xuống đĩa

Với dữ liệu nghiệp vụ, lưu trữ tốt thường cần thỏa mãn các yêu cầu:

1. **Tính bền vững:** dữ liệu đã được ghi nhận thành công không biến mất chỉ vì tiến trình ứng dụng dừng. Phạm vi bảo đảm cụ thể phụ thuộc vào cấu hình, cơ chế ghi và sự cố gặp phải.
2. **Khả năng tổ chức:** có thể xác định mỗi bản ghi đại diện cho đối tượng nào và liên hệ với những bản ghi nào khác.
3. **Tính toàn vẹn:** dữ liệu không vi phạm các quy tắc cơ bản, chẳng hạn số lượng tồn kho không âm hoặc một dòng đơn hàng phải thuộc về một đơn hàng hợp lệ.
4. **Khả năng phục hồi và thay đổi:** có kế hoạch sao lưu, khôi phục và cập nhật cấu trúc dữ liệu khi ứng dụng phát triển.

Một tệp JSON hoặc CSV cũng có thể lưu dữ liệu bền vững nếu được ghi và quản lý đúng cách. Giá trị nổi bật của DBMS là cung cấp thêm cơ chế truy vấn, ràng buộc và phối hợp nhiều thao tác dữ liệu; đổi lại, hệ thống phải quản lý kết nối, cấu hình và vận hành cơ sở dữ liệu.

### 2.2. Từ đối tượng nghiệp vụ đến bảng và quan hệ

Trong mô hình quan hệ, thông tin của cửa hàng có thể được chia thành các bảng:

| Bảng | Một số cột tiêu biểu | Vai trò |
|---|---|---|
| `customers` | `customer_id`, `email` | Lưu danh tính khách hàng. |
| `products` | `product_id`, `sku`, `name`, `price`, `stock` | Lưu sản phẩm, giá hiện tại và tồn kho. |
| `orders` | `order_id`, `customer_id`, `created_at`, `status` | Lưu từng đơn hàng và người đặt. |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price_at_sale` | Lưu từng sản phẩm trong đơn, số lượng và giá tại thời điểm bán. |

Các bảng liên hệ với nhau qua **khóa**:

- **Khóa chính (primary key)** định danh duy nhất một bản ghi, ví dụ `products.product_id`.
- **Khóa ngoại (foreign key)** liên kết một bản ghi với bản ghi ở bảng khác, ví dụ `orders.customer_id` tham chiếu `customers.customer_id`.
- **Ràng buộc duy nhất (unique)** ngăn trùng các giá trị cần duy nhất theo nghiệp vụ, ví dụ mã sản phẩm `sku`.
- **`NOT NULL` và `CHECK`** giúp ngăn thiếu dữ liệu bắt buộc hoặc giá trị không hợp lệ.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--|{ ORDER_ITEMS : "gồm"
    PRODUCTS ||--o{ ORDER_ITEMS : "xuất hiện trong"
```

Ví dụ, bảng `products` có thể được tạo bằng SQL như sau:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0),
    stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0)
);
```

SQL ở đây minh họa cú pháp thông dụng của cơ sở dữ liệu quan hệ; chi tiết kiểu dữ liệu, tạo mã tự động và cú pháp có thể khác nhau giữa các DBMS. Ràng buộc `CHECK (stock >= 0)` bảo vệ một quy tắc quan trọng ngay tại nơi lưu dữ liệu, kể cả khi có nhiều chương trình cùng ghi vào bảng.

Việc tách thông tin thành `orders` và `order_items` là một ví dụ đơn giản về **tổ chức và chuẩn hóa dữ liệu**: thông tin chung của đơn không cần lặp lại trên từng dòng hàng, còn sản phẩm có thể xuất hiện ở nhiều đơn. Tuy nhiên, `unit_price_at_sale` vẫn cần nằm ở dòng đơn hàng để lưu **giá lúc bán**; nếu chỉ tham chiếu `products.price`, các đơn cũ có thể bị hiển thị theo giá mới.

### 2.3. Dữ liệu quan hệ và phi quan hệ

Không phải mọi dữ liệu đều cần biểu diễn bằng nhiều bảng. Chẳng hạn, hồ sơ sản phẩm có thể chứa tập thuộc tính thay đổi theo loại hàng và được lưu thành một tài liệu JSON trong cơ sở dữ liệu tài liệu (document database). Kho khóa–giá trị (key–value store) phù hợp với các thao tác lấy hoặc ghi giá trị theo khóa đã biết, như một số kiểu dữ liệu phiên làm việc hoặc cache.

Mô hình quan hệ đặc biệt thuận lợi khi có nhiều mối liên hệ, cần truy vấn kết hợp và ràng buộc chặt chẽ. Mô hình phi quan hệ có thể thuận tiện cho dữ liệu linh hoạt hoặc cách truy cập chuyên biệt. **Không thể kết luận mọi cơ sở dữ liệu phi quan hệ đều thiếu giao dịch hay nhất quán**: khả năng thực tế tùy sản phẩm và cấu hình. Việc lựa chọn phải bắt đầu từ yêu cầu nghiệp vụ và kiểu truy cập dữ liệu.

## 3. Tìm kiếm: lấy đúng dữ liệu với chi phí phù hợp

Khi có vài chục bản ghi, đọc tuần tự toàn bộ dữ liệu có thể vẫn chấp nhận được. Khi có hàng triệu đơn hàng, mỗi thao tác quét toàn bộ dữ liệu sẽ làm chậm ứng dụng và tăng tải máy chủ.

### 3.1. Truy vấn khác nhau cần cách truy cập khác nhau

Ứng dụng có thể cần:

- **Tra cứu chính xác:** tìm sản phẩm theo mã `sku`.
- **Lọc và sắp xếp:** hiển thị 20 đơn gần nhất của một khách hàng.
- **Kết hợp dữ liệu:** lấy tên sản phẩm và số lượng của từng dòng trong một đơn.
- **Tổng hợp:** tính tổng số lượng bán hoặc doanh thu trong một giai đoạn.

Ví dụ, tìm sản phẩm theo mã:

```sql
SELECT product_id, name, price, stock
FROM products
WHERE sku = :sku;
```

Lấy danh sách đơn hàng gần nhất của khách:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 20;
```

Lấy chi tiết một đơn hàng bằng phép **kết hợp bảng (JOIN)**:

```sql
SELECT p.name, oi.quantity, oi.unit_price_at_sale
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id;
```

Các ký hiệu `:sku`, `:customer_id`, `:order_id` biểu thị tham số được ứng dụng truyền vào. Cú pháp placeholder cụ thể phụ thuộc trình điều khiển kết nối; nên dùng **truy vấn có tham số** thay vì ghép chuỗi từ đầu vào người dùng để giảm nguy cơ SQL injection.

### 3.2. Chỉ mục làm gì và có đánh đổi nào?

**Chỉ mục (index)** là một cấu trúc hỗ trợ DBMS tìm đến bản ghi phù hợp mà không phải luôn đọc toàn bộ bảng. Hãy hình dung chỉ mục ở cuối sách: muốn biết một chủ đề nằm trang nào, ta tra mục lục thay vì lật từng trang.

Với truy vấn đơn hàng ở trên, chỉ mục kết hợp có thể hữu ích:

```sql
CREATE INDEX idx_orders_customer_created_at
ON orders (customer_id, created_at DESC);
```

Trong nhiều DBMS quan hệ, khóa chính và ràng buộc duy nhất đã được hỗ trợ bằng chỉ mục; vì thế không cần mặc định tạo thêm một chỉ mục giống hệt cho `sku`. Cách DBMS chọn chỉ mục còn phụ thuộc số lượng bản ghi, mức độ chọn lọc, thống kê và kế hoạch thực thi.

Chỉ mục **không miễn phí**: chiếm thêm dung lượng, tăng công việc khi thêm/sửa/xóa dữ liệu và không bảo đảm mọi truy vấn đều nhanh hơn. Cần đo những truy vấn thực tế, kiểm tra kế hoạch thực thi (ví dụ `EXPLAIN` nếu DBMS hỗ trợ) rồi mới quyết định tạo chỉ mục nào. Một truy vấn trả đúng dữ liệu nhưng mất 30 giây vẫn là vấn đề khi người dùng phải chờ kết quả.

## 4. Cập nhật: giữ các thay đổi đúng, đủ và không xung đột

Trong ứng dụng, cập nhật dữ liệu không chỉ là lệnh `UPDATE`. Nhóm thao tác thường được gọi là **CRUD** gồm tạo (`CREATE`), đọc (`READ`), cập nhật (`UPDATE`) và xóa (`DELETE`). Mỗi thao tác cần tuân thủ quy tắc nghiệp vụ và phải tính đến người dùng khác đang thao tác đồng thời.

### 4.1. Vấn đề của hai khách cùng mua sản phẩm cuối cùng

Giả sử số lượng tồn kho hiện tại là `1`:

1. Khách A đọc thấy `stock = 1` và bắt đầu đặt mua.
2. Gần như cùng lúc, khách B cũng đọc thấy `stock = 1`.
3. Nếu hai yêu cầu đều tin vào kết quả đọc trước đó và cùng tạo đơn, hệ thống có thể **bán hai món trong khi chỉ có một**.

Vấn đề nằm ở khoảng cách giữa thao tác **kiểm tra** và **ghi thay đổi**. Kiểm tra tồn kho trong giao diện trước khi gửi yêu cầu đặt hàng chỉ giúp trải nghiệm người dùng, không thể là cơ chế bảo vệ cuối cùng.

Một cách xử lý thông dụng trong cơ sở dữ liệu quan hệ là đưa phép kiểm tra và trừ tồn kho vào **một câu lệnh cập nhật có điều kiện**:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;
```

Ứng dụng phải kiểm tra **số dòng thực sự được cập nhật**. Nếu là `0`, sản phẩm không tồn tại hoặc không đủ hàng; ứng dụng phải báo thất bại và không tạo đơn thành công. Với hệ quản trị hỗ trợ khóa và cập nhật giao dịch thông thường, thao tác cập nhật có điều kiện trên cùng một dòng giúp tránh trường hợp hai yêu cầu cùng trừ thành công từ một đơn vị tồn kho. Cần kiểm thử hành vi theo DBMS và mức cô lập giao dịch đang dùng.

### 4.2. Giao dịch giữ một quy trình nhất quán

Một đơn hàng thành công cần cả **trừ tồn kho, tạo đơn và tạo dòng đơn hàng**. Nếu chỉ trừ kho rồi ứng dụng gặp lỗi trước khi tạo đơn, dữ liệu sẽ sai. **Giao dịch (transaction)** nhóm nhiều thao tác thành một đơn vị xử lý.

Ví dụ luồng giao dịch đơn giản dưới đây, với `orders`, `order_items` và các khóa ngoại đã được định nghĩa như ở phần mô hình dữ liệu:

```sql
BEGIN;

UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND stock >= :quantity;

-- Ứng dụng kiểm tra số dòng cập nhật:
--   0 dòng: ROLLBACK và trả lỗi không đủ hàng.
--   1 dòng: tiếp tục tạo đơn và dòng đơn hàng.

INSERT INTO orders (order_id, customer_id, created_at, status)
VALUES (:order_id, :customer_id, CURRENT_TIMESTAMP, 'PLACED');

INSERT INTO order_items
    (order_id, product_id, quantity, unit_price_at_sale)
VALUES (:order_id, :product_id, :quantity, :unit_price_at_sale);

COMMIT;
```

Đây là **mã minh họa có nhánh xử lý ở tầng ứng dụng**, không phải một khối SQL có thể chạy nguyên vẹn mà tự biết kiểm tra số dòng. Mã thực tế phải thực hiện `ROLLBACK` khi không đủ hàng hoặc bất kỳ câu lệnh nào thất bại, bảo đảm số lượng `:quantity` là số dương và xác định giá bán đáng tin cậy trước khi ghi. Dữ liệu đầu vào phải được xác thực và ràng buộc ngay trong cơ sở dữ liệu khi phù hợp.

Các thuộc tính **ACID** tóm tắt các mục tiêu quan trọng của giao dịch:

| Thuộc tính | Ý nghĩa với đơn hàng |
|---|---|
| **Atomicity – Nguyên tử** | Trừ kho và tạo đơn cùng thành công hoặc cùng bị hoàn tác. |
| **Consistency – Nhất quán** | Giao dịch hợp lệ phải đưa dữ liệu từ trạng thái thỏa các ràng buộc sang trạng thái vẫn thỏa chúng; ứng dụng cũng phải thực thi đúng quy tắc nghiệp vụ. |
| **Isolation – Cô lập** | Các giao dịch đồng thời được kiểm soát theo mức cô lập đã cấu hình; mức bảo vệ trước từng loại xung đột có thể khác nhau. |
| **Durability – Bền vững** | Sau khi xác nhận `COMMIT` thành công, DBMS bảo đảm lưu giữ kết quả theo cơ chế bền vững mà hệ thống đã cấu hình. |

**Giao dịch không tự giải quyết mọi lỗi nghiệp vụ.** Nếu khách bấm lại nút đặt hàng vì mất kết nối, ứng dụng có thể nhận hai yêu cầu giống nhau. Để tránh tạo đơn trùng, hệ thống thường dùng **khóa chống lặp** (idempotency key), ràng buộc duy nhất và quy trình nhận diện yêu cầu đã được xử lý.

## 5. Chia sẻ: nhiều người và nhiều dịch vụ nhìn vào cùng một nguồn dữ liệu

Website không phải thành phần duy nhất cần biết trạng thái đơn hàng. Nhân viên kho cần danh sách để đóng gói; bộ phận hỗ trợ cần tra cứu lịch sử; bộ phận báo cáo cần tổng hợp dữ liệu. Bài toán chia sẻ xuất hiện khi các bên cần dùng chung thông tin mà vẫn **hiểu đúng quyền truy cập, độ mới và ý nghĩa của dữ liệu**.

```mermaid
flowchart TD
    W["Website đặt hàng"] --> A["Dịch vụ ứng dụng / API"]
    M["Màn hình nhân viên kho"] --> A
    C["Chăm sóc khách hàng"] --> A
    A --> D[("Cơ sở dữ liệu")]
    D --> R["Quy trình tổng hợp báo cáo"]
```

Sơ đồ chỉ biểu diễn một kiến trúc thường gặp: ứng dụng đi qua API để thực thi kiểm tra nghiệp vụ và phân quyền; quy trình báo cáo có đường đọc dữ liệu được cấp phép. Tùy hệ thống, báo cáo cũng có thể sử dụng bản sao đọc, kho phân tích hoặc dữ liệu được đồng bộ theo lô.

### 5.1. Chia sẻ đúng không có nghĩa là ai cũng được xem hoặc sửa

Các lớp bảo vệ thường bao gồm:

- **Xác thực:** xác định ai hoặc dịch vụ nào đang yêu cầu truy cập.
- **Phân quyền:** khách chỉ xem đơn của mình; nhân viên kho chỉ sử dụng các thao tác cần thiết; dịch vụ báo cáo không mặc định có quyền sửa tồn kho.
- **Giới hạn dữ liệu chia sẻ:** API chỉ trả các trường cần thiết, tránh lộ thông tin cá nhân hoặc trường nội bộ.
- **Ghi nhận và bảo vệ vận hành:** theo dõi thay đổi nhạy cảm, quản lý bí mật kết nối, dùng kết nối mã hóa khi cần và áp dụng quyền tối thiểu cho tài khoản DBMS.

Chính DBMS có thể quản lý quyền của tài khoản kết nối, nhưng **quyền của người dùng ứng dụng** thường còn phải được kiểm tra ở tầng dịch vụ. Việc cả website và kho cùng kết nối tới một DBMS không tự động khiến dữ liệu được sử dụng an toàn.

### 5.2. Mỗi bên có thể nhìn thấy dữ liệu ở thời điểm khác nhau

Khi một giao dịch vừa `COMMIT`, đọc trực tiếp từ cơ sở dữ liệu chính thường quan sát được dữ liệu đã ghi theo quy tắc cô lập của hệ quản trị. Tuy nhiên, **bản sao chỉ đọc (read replica)** hoặc hệ thống báo cáo đồng bộ bất đồng bộ có thể trễ vài giây hoặc lâu hơn. Vì vậy:

- Màn hình xác nhận vừa đặt hàng cần dựa vào kết quả giao dịch vừa thực hiện, hoặc một nguồn có độ mới phù hợp.
- Báo cáo doanh thu có thể chấp nhận trễ theo phút nếu người sử dụng được thông báo rõ.
- Thao tác kiểm tra tồn kho trước khi chốt đơn cần dựa vào nguồn và cơ chế ghi bảo đảm tính đúng đắn, không dựa đơn thuần vào dữ liệu cache hoặc bản sao có thể trễ.

**Sao lưu (backup) và sao chép (replication) có vai trò khác nhau.** Bản sao có thể giúp tăng khả năng phục vụ hoặc đọc dữ liệu nhưng cũng có thể sao chép theo một thao tác xóa nhầm. Bản sao không thay thế được bản sao lưu có kiểm tra khả năng khôi phục. Đây là phần quan trọng của bài toán chia sẻ và vận hành dữ liệu lâu dài.

## 6. Bốn bài toán kết hợp thành một luồng nghiệp vụ

Hãy theo dõi một yêu cầu **đặt mua 1 sản phẩm** từ lúc khách bấm nút đến khi giao diện hiển thị kết quả:

1. **Nhận yêu cầu và kiểm tra quyền:** API xác định khách hàng, kiểm tra dữ liệu đầu vào và mã nhận diện yêu cầu để hạn chế xử lý lặp.
2. **Tìm kiếm:** hệ thống tra sản phẩm, xác định giá bán áp dụng và kiểm tra các quy tắc cần thiết. Thông tin dùng để quyết định giao dịch cần được đọc hoặc xác nhận trong ngữ cảnh nhất quán phù hợp.
3. **Cập nhật trong giao dịch:** hệ thống giảm tồn kho bằng cập nhật có điều kiện, kiểm tra số dòng bị ảnh hưởng, ghi đơn hàng cùng các dòng hàng rồi `COMMIT`, hoặc `ROLLBACK` nếu thất bại.
4. **Lưu trữ:** các bản ghi sản phẩm và đơn hàng, cùng ràng buộc khóa/quan hệ, lưu lại kết quả để có thể tra cứu về sau.
5. **Chia sẻ kết quả:** API trả mã đơn và trạng thái cho khách; màn hình kho hoặc hệ thống báo cáo nhận thông tin qua truy vấn hay cơ chế đồng bộ thích hợp.
6. **Theo dõi vận hành:** hệ thống ghi log và chỉ số để nhận biết lỗi giao dịch, truy vấn chậm, kết nối quá tải hoặc độ trễ đồng bộ.

Một chi tiết quan trọng: **gửi email xác nhận hoặc gọi dịch vụ ngoài không tự động được hoàn tác khi giao dịch DB thất bại**. Ứng dụng cần thiết kế cách phối hợp thao tác bên ngoài với kết quả `COMMIT` (chẳng hạn chỉ gửi sau khi giao dịch thành công, hoặc dùng mẫu *transactional outbox* trong hệ thống yêu cầu độ tin cậy cao).

### Chuyển yêu cầu nghiệp vụ thành quyết định kỹ thuật

| Câu hỏi thiết kế | Điều cần xác định |
|---|---|
| Dữ liệu nào phải tồn tại lâu dài? | Thực thể, trường bắt buộc, khóa, thời hạn lưu giữ, sao lưu và khôi phục. |
| Người dùng thường tìm theo điều kiện gì? | Kiểu truy vấn, tần suất, lượng dữ liệu, phân trang, chỉ mục và mục tiêu thời gian phản hồi. |
| Những thay đổi nào phải thành công cùng nhau? | Phạm vi giao dịch, quy tắc toàn vẹn, xử lý lỗi và cơ chế chống yêu cầu trùng. |
| Ai có quyền đọc/ghi, và cần dữ liệu mới đến mức nào? | API, xác thực, phân quyền, sự đồng bộ giữa các hệ thống và độ trễ chấp nhận được. |
| Dữ liệu có cấu trúc và quan hệ ra sao? | Mô hình quan hệ hay phi quan hệ, chuẩn hóa, thay đổi lược đồ và cách truy cập chủ đạo. |
| Điều gì xảy ra khi cơ sở dữ liệu quá tải hoặc ngừng hoạt động? | Quản lý kết nối, giám sát, kế hoạch sao lưu/khôi phục, khả năng mở rộng và phục hồi dịch vụ. |

Không có một lựa chọn cơ sở dữ liệu phù hợp cho mọi ứng dụng. Với hệ thống đặt hàng có nhiều ràng buộc và thao tác cập nhật cùng lúc, một DBMS quan hệ hỗ trợ giao dịch thường là điểm xuất phát hợp lý. Với một kho nhật ký lớn chủ yếu ghi thêm và phân tích sau, hoặc dữ liệu tài liệu có cấu trúc thay đổi thường xuyên, mô hình dữ liệu và công cụ khác có thể phù hợp hơn. **Tiêu chí lựa chọn là yêu cầu lưu trữ, kiểu truy vấn, mức nhất quán, khả năng chia sẻ và chi phí vận hành thực tế**, không chỉ tên công nghệ.

## 7. Tự kiểm tra với tình huống gần thực tế

**Tình huống A – Hệ thống mượn sách:** hai sinh viên cùng đăng ký mượn bản sách cuối cùng. Nếu cả hai đọc được trạng thái "còn sách" trước khi một người cập nhật, liệu điều kiện `if (available > 0)` trong ứng dụng đã đủ an toàn chưa?

**Gợi ý:** chưa đủ. Cần thực hiện kiểm tra và thay đổi số lượng có sẵn bằng cơ chế đồng thời an toàn, đồng thời ghi phiếu mượn trong giao dịch thích hợp.

**Tình huống B – Tra cứu đơn hàng:** bảng `orders` có vài triệu dòng; chức năng thường xuyên lấy 20 đơn mới nhất của một khách hàng lại chậm. Bước chẩn đoán hợp lý đầu tiên là gì?

**Gợi ý:** quan sát truy vấn thật và kế hoạch thực thi, kiểm tra chỉ mục phục vụ `customer_id` cùng `created_at`; không tạo hàng loạt chỉ mục khi chưa có bằng chứng.

**Tình huống C – Báo cáo chậm vài phút:** khách vừa đặt đơn thành công nhưng báo cáo tổng hợp chưa hiển thị ngay. Đây có chắc là lỗi mất dữ liệu không?

**Gợi ý:** không. Cần phân biệt giao dịch tại nguồn đã `COMMIT` với độ trễ của bản sao đọc hoặc quy trình tổng hợp; đối chiếu nguồn dữ liệu và mức độ mới mà chức năng báo cáo cam kết.

## Kết luận

**Lưu trữ** trả lời dữ liệu được giữ và bảo vệ ra sao. **Tìm kiếm** trả lời lấy đúng thông tin bằng cách nào và tốn bao nhiêu chi phí. **Cập nhật** trả lời làm sao dữ liệu luôn hợp lệ ngay cả khi có lỗi hoặc nhiều yêu cầu đồng thời. **Chia sẻ** trả lời ai có thể sử dụng dữ liệu, thông qua đường nào và với mức độ mới nào.

Từ bốn bài toán này, những khái niệm nền tảng của cơ sở dữ liệu trở nên có mục đích rõ ràng: **bảng và khóa** giúp tổ chức dữ liệu, **ràng buộc và chuẩn hóa** giúp giữ ý nghĩa, **SQL và chỉ mục** hỗ trợ truy vấn, **giao dịch và kiểm soát đồng thời** giữ các thay đổi đúng đắn, còn **kết nối, phân quyền, sao lưu và giám sát** giúp dữ liệu phục vụ nhiều thành phần một cách đáng tin cậy.
