# Vì sao cần cơ sở dữ liệu khi đã có tệp và bảng tính?

> **Chương:** Bức tranh tổng thể  
> **Phạm vi:** DATABASE_FUNDAMENTALS — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc, SQL, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc vận hành dữ liệu.

## 1. Bài toán bắt đầu từ một bảng tính rất quen thuộc

Giả sử một cửa hàng trực tuyến mới mở dùng bảng tính để quản lý đơn hàng. Mỗi dòng gồm mã đơn, tên khách, số điện thoại, sản phẩm, số lượng, giá và trạng thái thanh toán. Lúc đầu, một nhân viên nhập vài đơn mỗi ngày, nên cách làm này nhanh, dễ kiểm tra và hầu như không tốn công thiết lập.

Sau vài tháng, cửa hàng có năm người cùng làm việc: người nhận đơn, người thu tiền, người soạn hàng, người chăm sóc khách và người lập báo cáo. Họ bắt đầu gặp các tình huống:

- Hai người cùng xử lý một sản phẩm cuối cùng trong kho và đều xác nhận bán thành công.
- Một khách đổi số điện thoại nhưng thông tin cũ vẫn nằm ở nhiều đơn; không rõ nên sửa ô nào.
- Mã đơn bị nhập trùng, số lượng bằng `-2`, hoặc trạng thái đơn ghi là `đã trả tiền` dù chưa thu được tiền.
- Báo cáo doanh thu khác nhau vì người tính lọc những dòng khác nhau, hoặc đếm một đơn có nhiều sản phẩm thành nhiều đơn.
- Tệp bị ghi đè, bị xóa, hoặc chia sẻ nhầm cho người không có quyền xem dữ liệu khách hàng.

Vấn đề không đơn giản là **bảng tính có quá nhiều dòng**. Vấn đề là dữ liệu đã trở thành **trạng thái chung của một hoạt động kinh doanh**: nhiều người và chương trình phải đọc, cập nhật và dựa vào cùng một tập dữ liệu đúng đắn. Đây là lúc cần tìm hiểu cơ sở dữ liệu và hệ quản trị cơ sở dữ liệu.

### Sau bài này, bạn có thể

1. Phân biệt tệp, bảng tính, cơ sở dữ liệu và hệ quản trị cơ sở dữ liệu (DBMS).
2. Giải thích vì sao dữ liệu dùng chung phát sinh vấn đề trùng lặp, toàn vẹn, truy cập đồng thời và phục hồi.
3. Nhận diện cách bảng, khóa, ràng buộc, truy vấn, giao dịch và chỉ mục giải quyết từng nhóm vấn đề.
4. Quyết định lúc nào nên tiếp tục dùng tệp hoặc bảng tính và lúc nào nên dùng DBMS.
5. Phác thảo lộ trình chuyển một quy trình từ bảng tính sang ứng dụng dùng cơ sở dữ liệu.

## 2. Hiểu đúng bốn khái niệm

**Tệp (file)** là đơn vị lưu trữ dữ liệu, chẳng hạn `orders.csv`, `customers.json`, một tệp văn bản hay ảnh sản phẩm. Tệp trả lời câu hỏi *dữ liệu được ghi vào đâu và theo định dạng gì*. Với CSV, các giá trị thường được biểu diễn thành những dòng và cột; với JSON, dữ liệu có thể là các đối tượng lồng nhau.

**Bảng tính (spreadsheet)** là công cụ tổ chức, nhập liệu, tính toán và trực quan hóa dữ liệu theo ô, hàng và cột. Excel hoặc Google Sheets phù hợp với tính toán tương tác, tổng hợp nhanh, cộng tác nhẹ và các công việc mà con người cần nhìn, sửa trực tiếp. Bảng tính trực tuyến có thể hỗ trợ đồng chỉnh sửa, quyền chia sẻ và lịch sử phiên bản; tuy vậy, chúng không tự động cung cấp mọi ràng buộc nghiệp vụ và cơ chế giao dịch mà một hệ thống đơn hàng cần.

**Cơ sở dữ liệu (database)** là tập hợp dữ liệu được tổ chức để phục vụ một mục đích, với những quy tắc về cấu trúc và quan hệ giữa các phần dữ liệu. Cơ sở dữ liệu có thể theo mô hình quan hệ (các bảng có liên kết) hoặc phi quan hệ (ví dụ document, key-value, đồ thị). Thuật ngữ này nói đến tập dữ liệu được tổ chức, không mặc nhiên chỉ một phần mềm cụ thể.

**Hệ quản trị cơ sở dữ liệu (Database Management System — DBMS)** là phần mềm quản lý việc lưu, truy vấn, cập nhật, kiểm soát truy cập và phục hồi cơ sở dữ liệu. PostgreSQL, MySQL và SQLite là những ví dụ thuộc nhóm hệ quản trị quan hệ. Các DBMS cuối cùng vẫn ghi dữ liệu xuống các tệp hay thiết bị lưu trữ; giá trị của chúng là **các quy tắc và cơ chế được cung cấp ở phía trên lớp lưu trữ đó**.

| Góc nhìn | Tệp CSV/JSON | Bảng tính | Cơ sở dữ liệu qua DBMS |
|---|---|---|---|
| Cách thao tác điển hình | Đọc/ghi tệp bằng chương trình | Con người sửa ô và công thức | Ứng dụng hoặc người dùng gửi truy vấn/lệnh cập nhật |
| Cấu trúc dữ liệu | Theo định dạng, thường do ứng dụng tự quy định | Hàng, cột, ô, công thức; khá linh hoạt | Lược đồ, kiểu dữ liệu và/hoặc quy tắc dữ liệu tùy hệ |
| Liên kết dữ liệu | Tự quy ước mã tham chiếu | Tra cứu/công thức, liên kết thủ công | Quan hệ, khóa và cơ chế kiểm tra tham chiếu ở hệ hỗ trợ |
| Nhiều thao tác đồng thời | Phải tự xây dựng phối hợp/khóa nếu cần | Có thể đồng chỉnh sửa, nhưng khó ràng buộc nhiều bước nghiệp vụ | Có giao dịch và cơ chế điều phối truy cập theo khả năng của DBMS |
| Tính đúng đắn | Phần lớn do chương trình hoặc người nhập chịu trách nhiệm | Kiểm tra dữ liệu/công thức hỗ trợ một phần | Có thể cưỡng chế kiểu, khóa, ràng buộc và giao dịch |
| Truy vấn và báo cáo | Viết mã xử lý | Lọc, pivot, hàm, biểu đồ | SQL hoặc API truy vấn chuyên dụng, có tối ưu hóa |
| Quản trị lâu dài | Phụ thuộc quy trình sao lưu và ứng dụng | Phụ thuộc công cụ và cách vận hành | Có cơ chế phân quyền, sao lưu, phục hồi, giám sát tùy hệ và cấu hình |

**Lưu ý:** Bảng so sánh nói về khả năng điển hình, không phải giới hạn tuyệt đối. Có thể lập trình để quản lý CSV rất chặt chẽ; cũng có thể cấu hình DBMS sai và làm mất dữ liệu. Chọn đúng công cụ và vận hành đúng vẫn là trách nhiệm của nhóm xây dựng hệ thống.

## 3. Vấn đề thứ nhất: một sự thật nằm ở quá nhiều chỗ

Xem dữ liệu được xuất thành CSV dưới đây:

```csv
order_id,customer_email,customer_name,product,qty,unit_price_vnd,status
DH001,lan@example.com,Lan,Chuot,2,150000,PAID
DH001,lan@example.com,Lan,Ban phim,1,450000,PAID
DH002,lan@example.com,Lan,Chuot,1,150000,NEW
```

Hai dòng đầu cùng thuộc một đơn `DH001` vì đơn đó có hai sản phẩm. Đây là cách biểu diễn có thể dùng được cho báo cáo, nhưng nó cũng lặp lại email, tên khách và trạng thái đơn trên từng dòng sản phẩm. Khi thay đổi trạng thái `DH001`, nếu chỉ sửa dòng đầu, cùng một đơn sẽ mang hai trạng thái. Nếu Lan đổi tên hiển thị, một số dòng có thể được cập nhật còn các dòng khác thì không.

Trong thiết kế dữ liệu, đây là các dạng **bất thường khi cập nhật** (*update anomaly*). Sự lặp lại còn tạo ra bất thường khi thêm hoặc xóa: chưa có đơn nào thì khó lưu một khách mới nếu mọi dữ liệu buộc phải nằm trong bảng đơn hàng; xóa đơn cuối cùng có thể vô tình xóa luôn thông tin duy nhất về khách đó.

### Tách dữ liệu theo thực thể và mối quan hệ

Ở mô hình quan hệ, ta thường xác định các thực thể như `customers` (khách hàng), `products` (sản phẩm), `orders` (đơn hàng), `order_items` (dòng sản phẩm trong đơn). Mỗi thực thể giữ một nhóm sự thật phù hợp; các bảng liên kết qua mã định danh.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        int customer_id PK
        string email UK
        string full_name
    }
    ORDERS {
        int order_id PK
        int customer_id FK
        datetime created_at
        string status
    }
    PRODUCTS {
        int product_id PK
        string product_name
        int stock
    }
    ORDER_ITEMS {
        int order_id PK,FK
        int line_no PK
        int product_id FK
        int quantity
        decimal unit_price_vnd
    }
```

- **Khóa chính (primary key — PK):** xác định duy nhất từng bản ghi, ví dụ `orders.order_id`.
- **Khóa ngoại (foreign key — FK):** tham chiếu đến một bản ghi có thật ở bảng khác, ví dụ `orders.customer_id` trỏ đến `customers.customer_id`.
- **Ràng buộc (constraint):** quy định giá trị hợp lệ, như email không trùng, số lượng lớn hơn 0, mã khách phải tồn tại.
- **Chuẩn hóa (normalization):** nhóm các kỹ thuật thiết kế bảng nhằm giảm lặp lại không cần thiết và các bất thường khi thêm/sửa/xóa. Không có nghĩa phải loại bỏ mọi dữ liệu lặp trong mọi tình huống.

Giá sản phẩm trong `products` có thể là **giá niêm yết hiện tại**, còn `order_items.unit_price_vnd` là **giá đã chốt lúc mua**. Việc giữ lại giá tại thời điểm giao dịch là có chủ đích: thay đổi giá niêm yết hôm nay không được làm biến đổi số tiền của đơn hàng hôm qua. Thiết kế tốt phân biệt rõ dữ liệu trùng lặp gây lỗi với dữ liệu lịch sử cần được lưu riêng.

Đây là ví dụ tạo lược đồ quan hệ bằng SQL. Cú pháp chi tiết có thể khác nhau giữa các DBMS:

```sql
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name VARCHAR(200) NOT NULL,
    stock INTEGER NOT NULL CHECK (stock >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELED'))
);

CREATE TABLE order_items (
    order_id INTEGER NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd DECIMAL(14, 0) NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ví dụ này cho thấy DBMS có thể từ chối những thao tác như tạo đơn với mã khách không tồn tại hay thêm dòng hàng có số lượng âm. Tuy nhiên, không phải mọi quy tắc nghiệp vụ đều diễn tả được chỉ bằng `CHECK` hoặc `FOREIGN KEY`. Quy tắc *đơn đã giao không thể quay lại trạng thái mới*, chẳng hạn, thường còn cần kiểm tra trong logic ứng dụng hoặc một cơ chế nghiệp vụ phù hợp.

## 4. Vấn đề thứ hai: nhiều người thay đổi cùng một trạng thái

Giả sử kho chỉ còn **một** sản phẩm. Nhân viên A và B cùng mở thông tin tồn kho khi giá trị đang là `1`:

| Thời điểm | Nhân viên A | Nhân viên B |
|---|---|---|
| 09:00:01 | Đọc tồn kho = 1 | Đọc tồn kho = 1 |
| 09:00:02 | Xác nhận bán 1 chiếc | Xác nhận bán 1 chiếc |
| 09:00:03 | Ghi tồn kho = 0 | Ghi tồn kho = 0 |

Nếu hai người dựa vào ảnh chụp dữ liệu cũ và các thao tác không được phối hợp, cả hai đơn có thể đều được nhận mặc dù chỉ có một sản phẩm. Giá trị cuối cùng `0` còn che mất việc đã bán quá số lượng. Đây là một ví dụ về **điều kiện tranh chấp** (*race condition*) và có thể đi kèm hiện tượng ghi đè cập nhật (*lost update*).

DBMS hỗ trợ các **giao dịch (transaction)** và cơ chế điều phối truy cập đồng thời. Một giao dịch nhóm những thay đổi liên quan để hệ thống có thể xác nhận thành công cùng nhau hoặc hủy khi có lỗi. Với nhiều DBMS quan hệ, người học sẽ gặp bốn thuộc tính **ACID**:

| Thuộc tính | Ý nghĩa thực tế |
|---|---|
| **Atomicity** — nguyên tử | Một nhóm thao tác cùng thành công hoặc được hoàn tác theo ngữ nghĩa giao dịch. |
| **Consistency** — nhất quán | Giao dịch hợp lệ giữ các ràng buộc đã định nghĩa; quy tắc nghiệp vụ vẫn phải được thiết kế đúng. |
| **Isolation** — cô lập | Hạn chế các giao dịch đồng thời can thiệp sai vào kết quả của nhau; mức cô lập quyết định hiện tượng nào còn có thể xảy ra. |
| **Durability** — bền vững | Sau khi giao dịch được xác nhận, DBMS có cơ chế giữ kết quả theo cam kết bền vững và cấu hình của hệ. |

Trong ví dụ tồn kho, một hướng xử lý là **cập nhật có điều kiện ngay trong DBMS**, rồi kiểm tra số dòng bị thay đổi:

```sql
BEGIN;

UPDATE products
SET stock = stock - 1
WHERE product_id = 12 AND stock >= 1;

-- Ứng dụng phải kiểm tra có đúng 1 dòng được cập nhật.
-- Nếu 0 dòng: hết hàng hoặc mã sản phẩm không tồn tại -> ROLLBACK.
-- Nếu thành công: tạo đơn và dòng đơn trong cùng giao dịch.

COMMIT;
```

Khi hai giao dịch cạnh tranh cho cùng một dòng sản phẩm, DBMS điều phối việc cập nhật theo cơ chế khóa/đồng thời của hệ. Điều kiện `stock >= 1` giúp tránh việc hai lượt bán đều trừ thành công từ số lượng cuối cùng, **với điều kiện** mọi lối đi làm giảm tồn kho tuân thủ quy tắc đó, ứng dụng kiểm tra kết quả cập nhật và chỉ xác nhận đơn khi toàn bộ giao dịch thành công. Nếu phần ghi đơn bị lỗi, ứng dụng phải hoàn tác giao dịch. Chỉ viết `BEGIN` và `COMMIT` quanh một quy trình sai không tự khiến quy trình đó đúng.

Ngoài quản lý tồn kho, giao dịch quan trọng trong chuyển tiền giữa tài khoản, đặt chỗ, cấp số hóa đơn và mọi thao tác gồm nhiều bước phải có cùng kết quả nghiệp vụ. Mức cô lập, khóa, cơ chế phát hiện xung đột và cách thử lại giao dịch cần được chọn theo từng hệ thống.

## 5. Vấn đề thứ ba: hỏi dữ liệu đúng câu hỏi, đúng thời điểm

Trên bảng tính, ta có thể lọc các đơn đã thanh toán rồi tính tổng. Cách này thuận tiện khi phạm vi nhỏ và báo cáo mang tính khám phá. Khi nhiều ứng dụng cùng cần dữ liệu — trang bán hàng, bộ phận kế toán, dịch vụ giao hàng, báo cáo quản trị — việc mỗi nơi tự sao chép và lọc một kiểu dễ tạo ra nhiều phiên bản của sự thật.

DBMS cung cấp cơ chế truy vấn nhất quán. Với cơ sở dữ liệu quan hệ, **SQL (Structured Query Language)** cho phép chọn, nối, lọc, nhóm và tổng hợp dữ liệu. Chẳng hạn, để xem giá trị từng đơn đã thanh toán:

```sql
SELECT
    o.order_id,
    c.full_name,
    SUM(oi.quantity * oi.unit_price_vnd) AS total_vnd
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

Ta không phải nhân bản tên khách lên mọi dòng dữ liệu để làm được báo cáo; truy vấn dùng quan hệ giữa các bảng. Tổng tiền cũng được tính từ **giá tại thời điểm mua** ở `order_items`, tránh sử dụng nhầm giá niêm yết hiện tại.

Khi truy vấn thường xuyên tìm đơn của một khách theo thời gian, ta có thể cân nhắc thêm **chỉ mục (index)**:

```sql
CREATE INDEX idx_orders_customer_time
    ON orders(customer_id, created_at);
```

Chỉ mục hoạt động gần giống mục tra cứu trong sách: giúp DBMS có khả năng tìm các dòng liên quan mà không cần đọc toàn bộ bảng cho một số kiểu truy vấn. Tuy nhiên, chỉ mục tốn dung lượng và làm phát sinh chi phí cập nhật khi ghi dữ liệu. DBMS cũng có thể không sử dụng một chỉ mục cụ thể nếu bộ tối ưu hóa đánh giá phương án khác tốt hơn. Vì vậy, **đo truy vấn thực tế** và xem kế hoạch thực thi quan trọng hơn việc tạo chỉ mục cho mọi cột.

Truy vấn SQL chỉ cho kết quả đúng khi dữ liệu nguồn, định nghĩa chỉ tiêu và các điều kiện truy vấn đúng. Ví dụ, doanh thu cần làm rõ có tính đơn hủy, hoàn tiền, giảm giá, thuế và phí vận chuyển hay không. DBMS hỗ trợ truy vấn, nhưng không tự quyết định thay doanh nghiệp rằng *doanh thu* nghĩa là gì.

## 6. Vấn đề thứ tư: dữ liệu phải an toàn và phục hồi được

Khi chỉ có một tệp chia sẻ, việc sao chép hoặc đổi tên tệp có thể vô tình phá vỡ quy trình; khi một người xóa dòng, việc tìm lại nguồn dữ liệu đáng tin cậy có thể khó khăn. Hệ thống dùng DBMS có thêm những công cụ để thiết kế kiểm soát:

- **Phân quyền:** giới hạn tài khoản nào được đọc, thêm, sửa hoặc xóa loại dữ liệu nào. Ví dụ, nhân viên kho cần xem mã hàng và số lượng, nhưng không nhất thiết cần xem thông tin thanh toán của khách.
- **Ràng buộc toàn vẹn:** chặn những dữ liệu sai cấu trúc, tham chiếu không tồn tại hoặc giá trị nằm ngoài miền hợp lệ.
- **Ghi nhật ký và giám sát:** tùy DBMS và cấu hình, có thể theo dõi lỗi, hoạt động truy vấn và các sự kiện phục vụ điều tra hoặc vận hành.
- **Sao lưu và phục hồi:** có thể lập chính sách backup, kiểm tra khả năng restore và, với cấu hình hỗ trợ, phục hồi đến một thời điểm phù hợp.
- **Bảo vệ kết nối và dữ liệu:** kết hợp xác thực, phân quyền tối thiểu, mã hóa khi truyền/lưu và quản lý bí mật của ứng dụng.

**DBMS không mặc nhiên bảo đảm an toàn hay có sẵn bản sao lưu tốt.** Cần cấu hình quyền, chọn cách sao lưu, xác định mục tiêu mất dữ liệu có thể chấp nhận (RPO), mục tiêu thời gian phục hồi (RTO), thử khôi phục định kỳ và giám sát lỗi. Bản sao cơ sở dữ liệu (replica) giúp tăng tính sẵn sàng trong một số kiến trúc nhưng không tự thay thế bản backup: một lệnh xóa nhầm có thể được nhân bản sang replica.

## 7. DBMS nằm ở đâu trong ứng dụng?

```mermaid
flowchart TD
    U[Người dùng và các hệ thống khác] --> A[Ứng dụng / API]
    A -->|Đọc, ghi, giao dịch| D[DBMS]
    D --> S[(Dữ liệu trên thiết bị lưu trữ)]
    D -->|Theo chính sách sao lưu| B[(Bản sao lưu)]
    A --> R[Báo cáo / xuất CSV]
```

Ứng dụng chịu trách nhiệm về trải nghiệm người dùng và phần lớn quy tắc nghiệp vụ: ai được đặt hàng, khi nào được hủy, mỗi vai trò được thấy màn hình gì. DBMS chịu trách nhiệm duy trì dữ liệu theo các ràng buộc, giao dịch, quyền và cơ chế lưu trữ đã cấu hình. Hai lớp **bổ trợ cho nhau**; không nên giao hết toàn bộ nghiệp vụ cho bảng tính, cũng không nên trông chờ DBMS tự hiểu mọi quy tắc kinh doanh.

Trong một ứng dụng thực tế, máy khách thường gọi API thay vì tự kết nối trực tiếp bằng tài khoản có quyền cao vào DBMS. API xác thực yêu cầu, áp dụng quyền nghiệp vụ, gửi truy vấn có tham số và xử lý giao dịch; kết nối DBMS sử dụng tài khoản được cấp quyền phù hợp. Đó là một phương án kiến trúc phổ biến, không phải hình thức triển khai duy nhất.

## 8. Khi nào tệp hoặc bảng tính vẫn là lựa chọn tốt?

Không phải dữ liệu nào cũng nên đưa vào hệ quản trị phức tạp. Một câu lạc bộ tổ chức sự kiện một lần, có 30 người đăng ký và một người quản lý danh sách, có thể hoàn thành công việc tốt bằng bảng tính. Nhật ký chạy chương trình hoặc tệp cấu hình thường phù hợp với tệp; ảnh, video và tài liệu lớn có thể lưu trong hệ lưu trữ đối tượng, còn DBMS giữ metadata và đường dẫn tham chiếu.

| Tình huống | Cách tiếp cận hợp lý | Lý do |
|---|---|---|
| Danh sách mua sắm cá nhân, báo cáo một lần | Bảng tính | Dễ chỉnh sửa, tính toán, chia sẻ, chi phí vận hành thấp |
| Xuất dữ liệu sang hệ khác hoặc lưu kết quả phân tích | CSV/JSON hoặc định dạng tệp phù hợp | Đơn giản, linh hoạt, dễ trao đổi |
| Ứng dụng cá nhân có dữ liệu cấu trúc, chạy trên một máy | DBMS nhúng như SQLite có thể phù hợp | Có SQL, ràng buộc và giao dịch mà không cần vận hành máy chủ DB riêng |
| Hệ thống bán hàng nhiều nhân viên, đơn hàng và tồn kho cùng cập nhật | DBMS quan hệ thường là lựa chọn tốt | Cần quan hệ, giao dịch, kiểm soát đồng thời và báo cáo ổn định |
| Nội dung linh hoạt với cấu trúc thay đổi nhiều | Cân nhắc DBMS dạng document | Có thể thuận tiện cho truy cập theo tài liệu; vẫn phải xét tính nhất quán và nhu cầu truy vấn |
| Kho sự kiện rất lớn phục vụ phân tích lịch sử | Kho dữ liệu hoặc hệ phân tích chuyên dụng | Tối ưu cho tổng hợp, quét lượng lớn dữ liệu và báo cáo |

Không có ngưỡng kiểu **“hơn 10.000 dòng là phải dùng database”** áp dụng cho mọi trường hợp. Một bảng vài trăm dòng nhưng liên quan tiền bạc, nhiều người cùng cập nhật và cần tính nhất quán có thể cần DBMS sớm. Ngược lại, một tệp hàng triệu dòng bất biến dùng để phân tích theo lô có thể vẫn là lựa chọn hợp lý.

### Sáu câu hỏi giúp ra quyết định

1. **Dữ liệu có là nguồn sự thật chung không?** Nhiều bộ phận cần đọc/ghi cùng trạng thái hay chỉ một người làm báo cáo?
2. **Sai dữ liệu gây hậu quả gì?** Mất một ghi chú cá nhân khác với bán vượt tồn kho hoặc tính sai số dư.
3. **Có cần cập nhật nhiều bước cùng thành công không?** Ví dụ vừa trừ kho vừa tạo đơn và ghi thanh toán.
4. **Có nhiều người hoặc dịch vụ ghi đồng thời không?** Cần quy định rõ cách giải quyết xung đột hay không?
5. **Dữ liệu có mối quan hệ, quy tắc và truy vấn lặp lại không?** Ví dụ khách–đơn–chi tiết đơn, mã định danh duy nhất, báo cáo định kỳ.
6. **Có đủ năng lực vận hành không?** Ai quản lý tài khoản, giám sát, backup, phục hồi, nâng cấp và xử lý sự cố?

Nếu nhiều câu trả lời đầu là “có”, DBMS thường đem lại lợi ích rõ ràng. Nếu nhu cầu chỉ là tính toán linh hoạt của một nhóm nhỏ, bảng tính có thể vẫn phù hợp. Quyết định nên dựa vào **tính chất công việc và rủi ro** trước khi xét quy mô dữ liệu.

## 9. Cơ sở dữ liệu quan hệ, phi quan hệ và kho dữ liệu khác nhau thế nào?

Từ “cơ sở dữ liệu” không đồng nghĩa duy nhất với SQL hay bảng quan hệ:

- **Cơ sở dữ liệu quan hệ:** biểu diễn dữ liệu qua bảng, hàng, cột, khóa và quan hệ; thuận tiện khi cần ràng buộc tham chiếu, giao dịch và kết hợp nhiều thực thể. PostgreSQL, MySQL và SQLite là ví dụ.
- **Cơ sở dữ liệu phi quan hệ (NoSQL):** có nhiều mô hình. Document lưu đối tượng như JSON; key-value tra cứu theo khóa; graph biểu diễn đỉnh và cạnh. Mỗi hệ có đặc điểm truy vấn, giao dịch và nhất quán khác nhau. “NoSQL” không có nghĩa là không có cấu trúc hay không hỗ trợ giao dịch.
- **Kho dữ liệu (data warehouse):** thường tập hợp dữ liệu từ nhiều nguồn cho phân tích lịch sử và báo cáo quy mô lớn. Hệ vận hành đơn hàng thường tối ưu cho nhiều cập nhật nhỏ (OLTP); kho dữ liệu thường tối ưu cho những truy vấn đọc, tổng hợp lớn (OLAP). Chúng có thể phối hợp: ứng dụng ghi vào cơ sở dữ liệu vận hành, quy trình nạp dữ liệu đưa thông tin đã kiểm tra sang kho phân tích.

Một tổ chức có thể dùng **nhiều loại công nghệ cho các nhu cầu khác nhau**, kể cả tệp và bảng tính. Ví dụ đơn hàng là dữ liệu giao dịch trong DBMS quan hệ, ảnh sản phẩm nằm ở object storage, sự kiện truy cập vào hệ thu thập log, dữ liệu phân tích vào kho dữ liệu, còn nhà quản lý tải báo cáo ra bảng tính để xem. Mục tiêu không phải loại bỏ mọi tệp; mục tiêu là đặt **đúng trách nhiệm** vào đúng công cụ.

## 10. Chuyển từ bảng tính sang DBMS như thế nào?

Không nên bắt đầu bằng cách “đổ toàn bộ ô trong bảng tính vào một bảng SQL” rồi coi như đã hoàn tất. Một lộ trình thực dụng cho cửa hàng ví dụ:

1. **Xác định dữ liệu gốc và quy tắc:** làm rõ mã đơn nào duy nhất, khi nào được sửa đơn, trạng thái hợp lệ và cách tính tổng tiền. Thống nhất ai chịu trách nhiệm dữ liệu.
2. **Làm sạch dữ liệu hiện có:** phát hiện mã trùng, ô trống, giá sai, ngày tháng không thống nhất. Phân biệt trường hợp trùng hợp lệ như nhiều dòng sản phẩm trong một đơn với trùng nhập liệu.
3. **Thiết kế mô hình và ràng buộc:** tách khách hàng, sản phẩm, đơn hàng, dòng đơn; chọn khóa chính, khóa ngoại và các ràng buộc quan trọng. Chỉ lưu một bản dữ liệu chủ khi đó thực sự là cùng một sự thật.
4. **Nạp và đối chiếu dữ liệu:** nhập thử vào DBMS; so số khách, số đơn, số dòng đơn, tổng số tiền và các ngoại lệ với dữ liệu gốc. Lưu bản nguồn có thể tra cứu khi cần.
5. **Cho ứng dụng làm việc với DBMS:** dùng giao diện/API để nhập, tra cứu và cập nhật; gói các thao tác cần thiết trong giao dịch, kiểm thử tình huống hai người ghi đồng thời và lỗi giữa chừng.
6. **Thiết lập vận hành trước khi dùng thật:** phân quyền theo vai trò, sao lưu và thử khôi phục, theo dõi lỗi, xác định quy trình xử lý sự cố và cách xuất báo cáo khi cần.

Với dữ liệu ít và yêu cầu đơn giản, DBMS nhúng có thể là bước đầu phù hợp. Với ứng dụng nhiều người truy cập qua mạng, có thể cần một DBMS dạng dịch vụ hoặc máy chủ cùng phương án vận hành tương ứng. Không nhất thiết chọn hệ thống lớn nhất ngay từ ngày đầu.

## 11. Những hiểu lầm thường gặp

**“Database là bảng tính có nhiều dòng hơn.”** Khả năng chịu tải là một phần; khác biệt quan trọng hơn nằm ở cách quản lý quan hệ, kiểm tra dữ liệu, truy cập đồng thời, giao dịch và khôi phục.

**“Đưa dữ liệu vào database thì dữ liệu tự nhiên đúng.”** DBMS chỉ cưỡng chế những quy tắc đã được thiết kế và cấu hình. Nếu ứng dụng gửi sai mã nghiệp vụ, công thức doanh thu sai hoặc quyền truy cập quá rộng, kết quả vẫn có thể sai hay không an toàn.

**“Hễ cần nhiều người sửa thì bảng tính hoàn toàn không dùng được.”** Nhiều bảng tính trực tuyến hỗ trợ cộng tác rất tốt. Điểm cần đánh giá là số lượng quy tắc nghiệp vụ, mức độ quan trọng của tính đúng đắn và các thao tác phải nhất quán xuyên nhiều bản ghi.

**“Dùng transaction là hết mọi lỗi cạnh tranh.”** Giao dịch là nền tảng, nhưng vẫn phải chọn mức cô lập phù hợp, thiết kế cập nhật an toàn, xử lý xung đột và thử lại trong những trường hợp cần thiết.

**“Cứ thêm index là mọi truy vấn sẽ nhanh hơn.”** Chỉ mục hữu ích cho một số mẫu truy vấn, nhưng làm tốn dung lượng và chi phí ghi. Hiệu quả còn phụ thuộc dữ liệu, điều kiện lọc và bộ tối ưu hóa của DBMS.

**“DBMS luôn tốt hơn tệp.”** Tệp bất biến, tệp cấu hình, báo cáo xuất ra và dữ liệu đa phương tiện có những đặc điểm riêng. Đôi khi tệp đơn giản hơn, dễ quản lý hơn và phù hợp hơn.

## 12. Tự kiểm tra bằng ba tình huống

**Tình huống A.** Một giáo viên thu thập 25 phiếu đăng ký cho buổi học cuối tuần, một người chỉnh sửa và cuối buổi xuất danh sách điểm danh. Bạn chọn gì?  
*Gợi ý:* Bảng tính là lựa chọn hợp lý; thiết lập một DBMS phục vụ mục tiêu này có thể tạo thêm công việc không cần thiết.

**Tình huống B.** Ba nhân viên cùng nhận đặt vé cho chuyến xe còn hai ghế; thanh toán thành công phải gắn với đúng vé đã giữ. Bạn cần điều gì?  
*Gợi ý:* Nguồn dữ liệu chung, mã vé/đơn duy nhất, giao dịch và kiểm soát cạnh tranh để tránh giữ cùng một ghế hai lần; cần xử lý trường hợp thanh toán bên ngoài thất bại hoặc phản hồi chậm. DBMS hỗ trợ nhưng thiết kế quy trình vẫn quan trọng.

**Tình huống C.** Công ty muốn xem xu hướng doanh thu ba năm theo vùng, lấy dữ liệu từ bán hàng, CRM và kế toán. Có nên chạy mọi báo cáo trực tiếp trên cơ sở dữ liệu đặt đơn đang phục vụ khách hàng?  
*Gợi ý:* Cân nhắc hệ phân tích hoặc kho dữ liệu được đồng bộ từ các nguồn, với định nghĩa chỉ tiêu chung. Truy vấn tổng hợp lớn trực tiếp trên hệ giao dịch có thể ảnh hưởng hiệu năng vận hành.

### Điều cần nhớ

Tệp giúp lưu dữ liệu; bảng tính giúp con người làm việc trực tiếp với dữ liệu; DBMS giúp nhiều tác nhân **chia sẻ và thay đổi dữ liệu có quy tắc**. Nhu cầu DBMS xuất hiện rõ nhất khi phải kiểm soát quan hệ, tính toàn vẹn, giao dịch, truy cập đồng thời, truy vấn lặp lại và phục hồi. Dù vậy, DBMS không thay thế việc thiết kế quy tắc nghiệp vụ, làm sạch dữ liệu hay vận hành hệ thống cẩn thận. Bài tiếp theo có thể đi sâu vào các mô hình và thành phần cụ thể đứng sau những khả năng này.
