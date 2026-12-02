# Vì sao cần hệ quản trị dữ liệu thay vì chỉ đọc, ghi tệp

## 1. Bài toán: lưu được dữ liệu chưa có nghĩa là quản lý được dữ liệu

Một chương trình có thể lưu dữ liệu vào tệp bằng những thao tác rất cơ bản: mở tệp, đọc byte, ghi byte và đóng tệp. Với một ứng dụng nhỏ, cách làm này có thể hoàn toàn phù hợp. Chẳng hạn, chương trình ghi cấu hình vào một tệp JSON hoặc lưu một bản ghi nhật ký vào tệp văn bản.

Khó khăn xuất hiện khi dữ liệu tăng lên, có nhiều người hoặc nhiều tiến trình cùng sử dụng, cần tìm kiếm theo nhiều điều kiện, hoặc phải bảo đảm dữ liệu không rơi vào trạng thái mâu thuẫn khi chương trình gặp lỗi. Lúc đó, ứng dụng phải tự giải quyết nhiều vấn đề: định dạng dữ liệu, tìm kiếm, cập nhật đồng thời, kiểm tra tính hợp lệ, phân quyền, sao lưu và phục hồi.

**Hệ quản trị cơ sở dữ liệu (Database Management System, DBMS)** cung cấp một lớp phần mềm để tổ chức, truy vấn, cập nhật, bảo vệ và phục hồi dữ liệu. DBMS vẫn dùng các cơ chế lưu trữ của hệ điều hành và thiết bị lưu trữ ở bên dưới, nhưng nó quản lý các thao tác đó theo những quy tắc nhất quán và có thể phối hợp giữa nhiều ứng dụng.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối thao tác vào/ra tệp với hệ điều hành, bộ nhớ, đồng bộ, lưu trữ bền vững và độ tin cậy của hệ thống.

## 2. Nếu chỉ dùng tệp, ứng dụng phải tự làm những gì?

Giả sử một cửa hàng lưu thông tin khách hàng và đơn hàng trong các tệp CSV. Ứng dụng cần tự quyết định:

- Mỗi dòng có những trường nào, thứ tự ra sao, kiểu dữ liệu và cách biểu diễn giá trị rỗng như thế nào.
- Làm thế nào tìm một khách hàng theo mã, lọc đơn hàng theo ngày hoặc sắp xếp theo tổng tiền mà không phải đọc toàn bộ dữ liệu.
- Khi sửa một bản ghi, làm thế nào tránh ghi đè dữ liệu do một tiến trình khác vừa cập nhật.
- Nếu chương trình dừng giữa lúc ghi, làm thế nào phát hiện và sửa tệp bị ghi dở.
- Làm thế nào giữ cho thông tin khách hàng trong nhiều tệp không mâu thuẫn.
- Ai được phép đọc hoặc sửa dữ liệu, và làm thế nào ghi nhận thay đổi.
- Làm thế nào sao lưu dữ liệu và khôi phục về trạng thái có thể sử dụng sau sự cố.

Có thể tự xây dựng các cơ chế này. Hệ điều hành còn cung cấp khóa tệp, quyền truy cập, thao tác ghi và các cơ chế đồng bộ. Tuy nhiên, khi ứng dụng tự kết hợp chúng, nhóm phát triển phải thiết kế, kiểm thử và bảo trì một hệ thống quản lý dữ liệu của riêng mình. Mỗi ứng dụng có thể giải quyết khác nhau, dẫn đến khó chia sẻ dữ liệu và khó bảo đảm hành vi thống nhất.

### 2.1. Dữ liệu trùng lặp gây ra bất thường

Giả sử thông tin khách hàng được sao chép vào cả **customers.csv** và **orders.csv**:

| customer_id | customer_name | phone | order_id | total |
|---|---|---|---|---:|
| C01 | An | 0901000001 | O100 | 500000 |
| C01 | An | 0901000001 | O101 | 250000 |
| C02 | Bình | 0902000002 | O102 | 800000 |

Nếu khách hàng An đổi số điện thoại, ứng dụng phải tìm và sửa mọi bản sao. Nếu chỉ sửa một tệp, dữ liệu sẽ không còn thống nhất. Nếu xóa đơn hàng cuối cùng của một khách hàng và thông tin khách hàng chỉ xuất hiện trong các dòng đơn hàng, ứng dụng có thể vô tình làm mất luôn thông tin khách hàng.

Đây là các dạng **bất thường dữ liệu (data anomalies)**:

- **Bất thường cập nhật (update anomaly):** cùng một thông tin phải sửa ở nhiều nơi; bỏ sót một nơi sẽ tạo ra mâu thuẫn.
- **Bất thường chèn (insertion anomaly):** không thể thêm một đối tượng nếu chưa có một đối tượng khác đi kèm, hoặc phải tạo dữ liệu giả để vượt qua cấu trúc tệp.
- **Bất thường xóa (deletion anomaly):** xóa một bản ghi có thể làm mất cả thông tin khác vẫn cần giữ.

Một thiết kế dữ liệu tốt giảm lặp lại không cần thiết. Trong cơ sở dữ liệu quan hệ, thông tin khách hàng thường được lưu ở bảng **customers**, còn bảng **orders** tham chiếu khách hàng bằng khóa ngoại.

## 3. DBMS là gì và khác gì với cơ sở dữ liệu?

Hai khái niệm liên quan nhưng không đồng nghĩa:

- **Cơ sở dữ liệu (database):** tập hợp dữ liệu được tổ chức theo một mô hình và có ý nghĩa đối với một miền nghiệp vụ.
- **Hệ quản trị cơ sở dữ liệu (DBMS):** phần mềm định nghĩa cấu trúc, lưu trữ, truy vấn, cập nhật, kiểm soát truy cập, phối hợp truy cập đồng thời và phục hồi cơ sở dữ liệu.

Ví dụ, dữ liệu sản phẩm và đơn hàng là cơ sở dữ liệu; PostgreSQL, MySQL, SQLite và Microsoft SQL Server là các DBMS. Mỗi hệ thống có kiến trúc, giao diện, tính năng và giới hạn riêng.

DBMS không làm cho dữ liệu tự động đúng. Nó cung cấp công cụ và cơ chế để ứng dụng mô tả quy tắc, thực thi cập nhật có kiểm soát và bảo vệ dữ liệu. Nhà phát triển vẫn phải thiết kế mô hình hợp lý, đặt ràng buộc phù hợp và xử lý lỗi khi gọi DBMS.

## 4. DBMS đứng ở đâu trong hệ thống?

Một ứng dụng thường giao tiếp với DBMS qua thư viện hoặc trình điều khiển (driver). Ứng dụng gửi câu lệnh truy vấn hoặc yêu cầu thao tác; DBMS phân tích yêu cầu, chọn cách thực hiện, phối hợp truy cập dữ liệu và trả kết quả.

~~~mermaid
flowchart TD
    APP["Ứng dụng"]
    DRIVER["Thư viện / Driver"]
    DBMS["Hệ quản trị cơ sở dữ liệu"]
    PARSER["Phân tích và tối ưu truy vấn"]
    TX["Quản lý giao dịch và đồng thời"]
    STORAGE["Quản lý bộ nhớ đệm, trang và chỉ mục"]
    FILES["Tệp dữ liệu · chỉ mục · nhật ký"]
    OS["Hệ điều hành"]
    DEVICE["SSD / HDD"]

    APP --> DRIVER --> DBMS
    DBMS --> PARSER
    DBMS --> TX
    DBMS --> STORAGE
    PARSER --> STORAGE
    TX --> STORAGE
    STORAGE --> FILES
    FILES --> OS --> DEVICE
~~~

Đây là mô hình khái quát. Một DBMS thực tế có thể chia thành nhiều tiến trình hoặc dịch vụ, dùng bộ nhớ chia sẻ, giao tiếp mạng và nhiều lớp lưu trữ. DBMS nhúng như SQLite có thể chạy ngay trong tiến trình ứng dụng, còn DBMS máy chủ thường chạy như một dịch vụ riêng.

DBMS cũng sử dụng bộ nhớ đệm (buffer pool hoặc page cache nội bộ) để giữ các trang dữ liệu thường dùng trong RAM. Khi cần, hệ thống đọc hoặc ghi các trang này với thiết bị lưu trữ. Nhật ký giao dịch (transaction log hoặc write-ahead log) giúp DBMS phục hồi các thay đổi sau sự cố. Như vậy, DBMS tiếp tục dựa trên các tầng bộ nhớ và cơ chế vào/ra đã học trong môn nền tảng hệ thống.

## 5. Những vấn đề DBMS giải quyết

### 5.1. Mô tả cấu trúc và kiểu dữ liệu

DBMS cho phép định nghĩa bảng, cột, kiểu dữ liệu, quan hệ và các quy tắc. Ví dụ:

~~~sql
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL,
    phone         VARCHAR(30) UNIQUE
);

CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL,
    order_date    DATE NOT NULL,
    total_amount  DECIMAL(12, 2) NOT NULL CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
~~~

Trong ví dụ này:

- **PRIMARY KEY** xác định duy nhất mỗi khách hàng hoặc đơn hàng.
- **NOT NULL** yêu cầu trường phải có giá trị.
- **UNIQUE** ngăn số điện thoại bị trùng trong bảng.
- **CHECK** giới hạn tổng tiền không âm.
- **FOREIGN KEY** bảo đảm đơn hàng tham chiếu đến khách hàng tồn tại.

Đây là **ràng buộc toàn vẹn (integrity constraints)**. Khi ràng buộc được khai báo trong DBMS, nhiều ứng dụng có thể cùng dựa vào một quy tắc chung. Cú pháp và mức hỗ trợ chi tiết có thể khác giữa các DBMS.

### 5.2. Truy vấn dữ liệu theo yêu cầu

Với tệp CSV, ứng dụng thường phải tự đọc từng dòng, phân tích trường, lọc và sắp xếp. Với DBMS quan hệ, ứng dụng có thể mô tả kết quả mong muốn bằng SQL:

~~~sql
SELECT c.customer_name, o.order_id, o.total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_date >= DATE '2026-01-01'
  AND o.total_amount >= 500000
ORDER BY o.total_amount DESC;
~~~

SQL là ngôn ngữ khai báo: câu lệnh mô tả dữ liệu cần lấy và các điều kiện, còn DBMS quyết định cách thực hiện. Bộ tối ưu truy vấn (query optimizer) có thể chọn thứ tự kết hợp bảng, cách dùng chỉ mục và chiến lược đọc dữ liệu dựa trên thống kê cùng chi phí ước lượng.

Điều này tách **ý định truy vấn** khỏi **chi tiết truy cập vật lý**. Khi cấu trúc lưu trữ hoặc chỉ mục thay đổi, ứng dụng thường không cần viết lại toàn bộ thuật toán đọc tệp.

### 5.3. Tăng tốc tìm kiếm bằng chỉ mục

Nếu cần tìm khách hàng theo **phone**, DBMS có thể phải quét toàn bộ bảng khi không có chỉ mục phù hợp. Một chỉ mục (index) là cấu trúc phụ giúp tìm vị trí bản ghi hiệu quả hơn:

~~~sql
CREATE INDEX idx_orders_order_date
ON orders(order_date);
~~~

Nhiều DBMS quan hệ dùng cây B (B-tree hoặc biến thể) cho chỉ mục có thứ tự; một số hỗ trợ chỉ mục băm hoặc các loại chỉ mục chuyên biệt. Chỉ mục có thể tăng tốc lọc, kết hợp và sắp xếp trong những trường hợp phù hợp.

Chỉ mục cũng có chi phí:

- Tốn thêm dung lượng lưu trữ.
- Làm thao tác chèn, sửa và xóa phức tạp hơn vì chỉ mục cần được cập nhật.
- Có thể không hữu ích nếu truy vấn trả về phần lớn bảng hoặc điều kiện lọc không phù hợp với thứ tự cột của chỉ mục.

Vì vậy, không nên tạo chỉ mục cho mọi cột. Hãy dựa trên truy vấn thực tế và kế hoạch thực thi (execution plan) để quyết định.

### 5.4. Chia sẻ dữ liệu và kiểm soát truy cập

Nhiều ứng dụng hoặc người dùng có thể truy cập cùng một cơ sở dữ liệu. DBMS hỗ trợ xác thực, vai trò và quyền như quyền đọc bảng, thêm bản ghi hoặc thực thi thủ tục. Có thể cấp quyền tối thiểu cần thiết cho từng tài khoản.

Việc kiểm soát truy cập ở DBMS là một lớp bảo vệ quan trọng, nhưng không thay thế bảo mật toàn hệ thống. Ứng dụng vẫn cần bảo vệ thông tin đăng nhập, mã hóa kết nối khi phù hợp, kiểm tra đầu vào, quản lý bí mật và tránh đưa dữ liệu nhạy cảm vào log không cần thiết.

### 5.5. Phối hợp cập nhật đồng thời

Giả sử kho có 5 sản phẩm. Hai nhân viên cùng đặt mua 4 sản phẩm gần như đồng thời. Nếu cả hai ứng dụng cùng đọc số lượng là 5, tự tính còn 1 rồi ghi kết quả, cả hai có thể cùng tin rằng đơn hàng đã thành công. Dữ liệu cuối cùng có thể chỉ còn 1, trong khi tổng cộng 8 sản phẩm đã được hứa bán.

DBMS cung cấp các cơ chế kiểm soát đồng thời (concurrency control), chẳng hạn khóa (locking), phiên bản nhiều bản (multi-version concurrency control, MVCC) hoặc các kỹ thuật phối hợp khác. Cơ chế cụ thể phụ thuộc hệ thống và mức cô lập giao dịch.

### 5.6. Phục hồi sau lỗi

Một tiến trình có thể bị dừng, máy chủ có thể mất điện hoặc thiết bị lưu trữ có thể gặp sự cố giữa lúc cập nhật. DBMS dùng nhật ký và các cơ chế phục hồi để xác định thay đổi nào đã hoàn tất, thay đổi nào cần hoàn tác hoặc phát lại.

Với kỹ thuật **write-ahead logging (WAL)**, thông tin nhật ký cần thiết được ghi bền vững trước khi trang dữ liệu tương ứng được ghi xuống vị trí dữ liệu chính. Sau sự cố, DBMS có thể dùng nhật ký để phục hồi trạng thái nhất quán theo quy tắc của nó. Chi tiết bảo đảm còn phụ thuộc cấu hình đồng bộ ghi, phần cứng và DBMS.

## 6. Giao dịch và ACID

Một **giao dịch (transaction)** là một nhóm thao tác dữ liệu được DBMS xử lý như một đơn vị logic. Ví dụ, tạo đơn hàng có thể gồm trừ tồn kho, thêm đơn hàng và thêm các dòng chi tiết. Nếu chỉ một phần được thực hiện, dữ liệu có thể mâu thuẫn.

Các DBMS giao dịch thường mô tả thuộc tính ACID:

- **Atomicity — Tính nguyên tử:** giao dịch được xem như hoàn tất toàn bộ hoặc không hoàn tất; nếu thất bại trước khi commit, các thay đổi có thể được rollback.
- **Consistency — Tính nhất quán:** giao dịch hợp lệ phải đưa cơ sở dữ liệu từ một trạng thái thỏa ràng buộc sang trạng thái cũng thỏa ràng buộc. DBMS kiểm tra các ràng buộc đã khai báo; ứng dụng vẫn phải mô tả đúng quy tắc nghiệp vụ.
- **Isolation — Tính cô lập:** các giao dịch đồng thời được kiểm soát để kết quả không vi phạm mức cô lập đã chọn. Mức cô lập khác nhau có thể cho phép các hiện tượng đọc khác nhau.
- **Durability — Tính bền vững:** sau khi commit thành công theo bảo đảm của DBMS, thay đổi được giữ qua các sự cố thuộc phạm vi mà hệ thống cam kết xử lý.

Không phải mọi DBMS hay mọi cấu hình đều cung cấp cùng một mức bảo đảm. Chẳng hạn, một hệ thống có thể cho phép mức cô lập thấp hơn để tăng thông lượng; cấu hình xác nhận commit trước khi dữ liệu được ghi bền vững cũng có thể làm thay đổi phạm vi bảo đảm khi mất điện. Cần đọc tài liệu DBMS và cấu hình thực tế.

### 6.1. Ví dụ giao dịch đặt hàng

Một thao tác trừ tồn kho có thể được viết theo dạng SQL sau:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 42
  AND quantity >= 2;

-- Ứng dụng kiểm tra số dòng bị cập nhật.
-- Nếu không phải đúng 1 dòng, thực hiện ROLLBACK và báo hết hàng.

INSERT INTO orders(order_id, customer_id, order_date)
VALUES (1001, 7, CURRENT_DATE);

INSERT INTO order_items(order_id, product_id, quantity)
VALUES (1001, 42, 2);

COMMIT;
~~~

Ứng dụng chỉ thực hiện các lệnh INSERT và COMMIT nếu lệnh cập nhật tồn kho thành công đúng một dòng. Nếu sản phẩm không tồn tại hoặc số lượng không đủ, ứng dụng rollback giao dịch. Câu lệnh cập nhật có điều kiện giúp kiểm tra và trừ số lượng trong cùng một thao tác, giảm nguy cơ hai giao dịch cùng đọc một số lượng cũ rồi ghi đè kết quả.

Đây là ví dụ khái niệm; cú pháp kiểm tra số dòng cập nhật, xử lý lỗi và mức khóa cần điều chỉnh theo driver và DBMS cụ thể. Trong ứng dụng thật, mã phải xử lý lỗi ở mọi bước và bảo đảm rollback khi một thao tác không thành công.

## 7. So sánh lưu trực tiếp bằng tệp và dùng DBMS

| Khía cạnh | Chỉ đọc/ghi tệp | Dùng DBMS |
|---|---|---|
| Cấu trúc dữ liệu | Ứng dụng tự định nghĩa và phân tích định dạng | Khai báo schema và kiểu dữ liệu trong DBMS |
| Tìm kiếm, lọc, kết hợp | Thường phải tự duyệt và xử lý | Có ngôn ngữ truy vấn và bộ tối ưu |
| Cập nhật đồng thời | Ứng dụng tự phối hợp khóa và ghi | Có cơ chế kiểm soát đồng thời |
| Toàn vẹn dữ liệu | Tự kiểm tra trong từng ứng dụng | Có thể khai báo khóa và ràng buộc tập trung |
| Giao dịch | Tự xây dựng quy trình ghi/hoàn tác | DBMS cung cấp giao dịch theo mức hỗ trợ |
| Phục hồi | Tự thiết kế định dạng, bản sao và quy trình phục hồi | Có nhật ký và cơ chế phục hồi tích hợp |
| Phân quyền dữ liệu | Thường dựa vào quyền tệp và logic ứng dụng | Có tài khoản, vai trò và quyền ở mức dữ liệu |
| Chi phí vận hành | Thấp với bài toán đơn giản | Có chi phí triển khai, cấu hình, giám sát và sao lưu |

DBMS gom nhiều trách nhiệm quản lý dữ liệu vào một hệ thống dùng chung. Đổi lại, ứng dụng phải phụ thuộc vào DBMS, thiết kế schema và vận hành cơ sở dữ liệu phù hợp.

## 8. DBMS có loại nào?

Có nhiều mô hình DBMS, mỗi mô hình phù hợp với kiểu dữ liệu và cách truy cập khác nhau:

- **DBMS quan hệ (relational DBMS):** tổ chức dữ liệu thành bảng có hàng và cột, thường truy vấn bằng SQL. Phù hợp với dữ liệu có cấu trúc, quan hệ rõ ràng và nhu cầu giao dịch.
- **DBMS tài liệu (document database):** lưu bản ghi dưới dạng tài liệu, thường là JSON hoặc cấu trúc tương tự. Hữu ích khi dữ liệu có cấu trúc linh hoạt hoặc các đối tượng thường được đọc cùng nhau.
- **DBMS khóa-giá trị (key-value):** tra cứu giá trị bằng khóa, thường phù hợp với cache, phiên đăng nhập hoặc các truy cập đơn giản có độ trễ thấp.
- **DBMS cột rộng (wide-column):** tổ chức dữ liệu theo họ cột và phân tán theo cách phù hợp với một số tải ghi/đọc lớn.
- **DBMS đồ thị (graph database):** biểu diễn nút và cạnh, thuận tiện khi quan hệ giữa thực thể là trọng tâm truy vấn.

Tên gọi NoSQL thường dùng cho một nhóm mô hình phi quan hệ, nhưng các hệ thống trong nhóm này rất khác nhau về truy vấn, nhất quán và giao dịch. Không có một loại DBMS tốt nhất cho mọi ứng dụng. Việc chọn lựa cần dựa vào cấu trúc dữ liệu, mẫu truy cập, yêu cầu giao dịch, khả năng mở rộng và năng lực vận hành.

## 9. Khi nào tệp vẫn là lựa chọn hợp lý?

DBMS không cần thiết cho mọi dữ liệu. Tệp thường phù hợp khi:

- Dữ liệu nhỏ, có cấu trúc đơn giản và chỉ một chương trình hoặc một người quản lý.
- Dữ liệu chủ yếu được đọc tuần tự, ví dụ ảnh, âm thanh, video, tệp cấu hình hoặc bản xuất báo cáo.
- Ứng dụng cần định dạng trao đổi độc lập, dễ sao chép hoặc xử lý bằng nhiều công cụ.
- Không cần truy vấn phức tạp, cập nhật đồng thời hoặc giao dịch nhiều bước.
- Chi phí vận hành một DBMS lớn hơn lợi ích mà nó mang lại.

Ngay cả ứng dụng dùng DBMS vẫn thường lưu tệp ở bên ngoài cơ sở dữ liệu, ví dụ ảnh hoặc tài liệu lớn. Cơ sở dữ liệu có thể lưu đường dẫn, mã định danh, kích thước, loại nội dung và quyền truy cập của tệp. Một số hệ thống có thể lưu trực tiếp nội dung nhị phân trong DBMS nếu cần giao dịch và quản lý thống nhất; lựa chọn phụ thuộc yêu cầu.

Điểm cần cân nhắc là ranh giới nhất quán. Nếu tệp và bản ghi cơ sở dữ liệu được cập nhật riêng rẽ, một sự cố có thể khiến một bên thành công còn bên kia thất bại. Ứng dụng phải có quy trình xử lý tình huống đó, chẳng hạn ghi tệp tạm, xác nhận trạng thái và dọn dẹp hoặc thử lại.

## 10. Chi phí và giới hạn khi dùng DBMS

DBMS giải quyết nhiều vấn đề nhưng cũng thêm thành phần cần quản lý:

- Cần cài đặt, cấu hình, nâng cấp, giám sát và sao lưu.
- Cần thiết kế schema, chỉ mục, truy vấn và chiến lược phân quyền.
- Truy vấn kém hoặc chỉ mục không phù hợp vẫn có thể chậm.
- Khóa và giao dịch dài có thể làm các giao dịch khác phải chờ.
- Một máy chủ cơ sở dữ liệu có thể trở thành điểm nghẽn hoặc điểm lỗi nếu kiến trúc không có phương án dự phòng.
- Khi dữ liệu tăng lớn, phân vùng, sao chép, phân tán hoặc mở rộng dung lượng có thể làm hệ thống phức tạp hơn.

Dùng DBMS không tự động giải quyết vấn đề hiệu năng hay độ tin cậy. Cần đo truy vấn, quan sát tài nguyên, kiểm tra kế hoạch thực thi, thử phục hồi từ bản sao lưu và đánh giá tải đồng thời. Bản sao lưu cũng cần được kiểm tra bằng cách khôi phục thử; chỉ có tệp backup mà chưa chứng minh khôi phục được thì chưa đủ để bảo đảm khả năng phục hồi.

## 11. Một số nguyên tắc làm việc an toàn với DBMS

1. **Dùng truy vấn có tham số (parameterized query):** không ghép trực tiếp dữ liệu người dùng vào chuỗi SQL. Điều này giảm nguy cơ SQL injection.
2. **Cấp quyền tối thiểu:** tài khoản của ứng dụng chỉ nên có quyền cần thiết cho chức năng của nó.
3. **Đặt ràng buộc ở nơi dữ liệu được quản lý:** dùng khóa chính, khóa ngoại, NOT NULL, UNIQUE và CHECK khi phù hợp để bảo vệ tính toàn vẹn chung.
4. **Giữ giao dịch ngắn:** tránh giữ khóa lâu hoặc chờ người dùng thao tác trong khi giao dịch vẫn mở.
5. **Xử lý lỗi và thử lại có kiểm soát:** lỗi khóa, mất kết nối hoặc xung đột đồng thời có thể yêu cầu rollback và thử lại. Với thao tác có thể gửi lặp, cần thiết kế tính lũy đẳng hoặc khóa định danh yêu cầu để tránh tạo giao dịch trùng.
6. **Theo dõi và kiểm thử sao lưu:** đặt lịch phù hợp, bảo vệ bản sao và thực hành khôi phục.
7. **Đo trước khi tối ưu:** xem truy vấn nào chậm, dữ liệu nào được truy cập nhiều và chỉ mục có thực sự được sử dụng hay không.

## 12. Kết nối với nền tảng hệ thống

Một DBMS là ví dụ rõ ràng về việc xây dựng một lớp trừu tượng trên các cơ chế hệ thống thấp hơn:

- **Hệ điều hành** cung cấp tiến trình, luồng, bộ nhớ ảo, quyền truy cập, hệ thống tệp và giao diện vào/ra.
- **CPU và bộ nhớ** thực thi mã DBMS, giữ trang dữ liệu trong RAM và dùng cache phần cứng để tăng tốc.
- **Đồng bộ** giúp nhiều luồng hoặc nhiều yêu cầu cùng thao tác mà không làm hỏng cấu trúc dữ liệu.
- **Thiết bị lưu trữ** giữ tệp dữ liệu, chỉ mục và nhật ký qua lần khởi động lại.
- **Mạng** cho phép ứng dụng trên máy khác gửi yêu cầu đến DBMS máy chủ.
- **Ảo hóa và container** giúp đóng gói môi trường chạy, nhưng dữ liệu bền vững vẫn cần được đặt trên vùng lưu trữ phù hợp và được sao lưu độc lập.

Khi một ứng dụng chỉ đọc và ghi tệp, nó có thể kiểm soát ít thành phần hơn nhưng phải tự xử lý các vấn đề phát sinh khi dữ liệu trở nên dùng chung và cần độ tin cậy cao. Khi dùng DBMS, ứng dụng giao một phần trách nhiệm đó cho một hệ thống chuyên quản lý dữ liệu, đồng thời phải hiểu cách thiết kế, cấu hình và vận hành hệ thống này.

## 13. Ghi nhớ

- Tệp là cách lưu byte; để quản lý dữ liệu dùng chung, ứng dụng còn cần cấu trúc, truy vấn, đồng bộ, toàn vẹn, bảo mật và phục hồi.
- DBMS cung cấp giao diện và cơ chế chung để nhiều ứng dụng lưu trữ, truy vấn và cập nhật dữ liệu.
- Schema, chỉ mục, ràng buộc và SQL giúp quản lý cấu trúc và truy vấn dữ liệu.
- Giao dịch và kiểm soát đồng thời giúp phối hợp nhiều thao tác, nhiều người dùng.
- Nhật ký và cơ chế phục hồi giúp bảo vệ dữ liệu trước những sự cố trong phạm vi DBMS hỗ trợ.
- DBMS có chi phí vận hành và không cần thiết cho mọi tệp; lựa chọn phụ thuộc yêu cầu dữ liệu và tải công việc.
- DBMS vẫn dựa trên hệ điều hành, bộ nhớ, thiết bị lưu trữ và mạng, nên hiểu nền tảng hệ thống giúp thiết kế và vận hành cơ sở dữ liệu tốt hơn.

