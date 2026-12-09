# Ràng buộc dữ liệu trong schema và khác biệt với điều kiện truy vấn

Trong SQL, **ràng buộc schema** và **điều kiện truy vấn** đều có thể được viết dưới dạng biểu thức logic, nhưng chúng giải quyết hai vấn đề khác nhau. Ràng buộc schema xác định điều gì được phép tồn tại trong dữ liệu của bảng và được cơ sở dữ liệu kiểm tra khi dữ liệu thay đổi. Điều kiện truy vấn xác định hàng nào được chọn hoặc hàng nào tham gia vào một phép tính trong một lần truy vấn cụ thể.

Phân biệt hai khái niệm này rất quan trọng trong lập trình khai báo. Schema mô tả hợp đồng lâu dài của dữ liệu; truy vấn mô tả câu hỏi đang cần trả lời. Nếu chỉ lọc những hàng hợp lệ trong một câu SELECT, ta chưa bảo đảm dữ liệu lưu trữ luôn hợp lệ. Ngược lại, một ràng buộc toàn vẹn không thay thế được điều kiện lọc theo mục đích của từng báo cáo hay màn hình.

Bài này trình bày các loại ràng buộc phổ biến, cách điều kiện truy vấn hoạt động, sự khác biệt về phạm vi và thời điểm kiểm tra, vai trò của chúng đối với bộ tối ưu truy vấn và quy trình thiết kế, kiểm thử schema SQL.

## 1. Hai loại khai báo, hai hợp đồng khác nhau

Hãy xét bảng tài khoản. Một quy tắc nghiệp vụ là số dư không được âm. Quy tắc này cần đúng với mọi bản ghi tài khoản được lưu, bất kể bản ghi được tạo từ ứng dụng web, API, tác vụ nền hay lệnh SQL trực tiếp.

Ta có thể khai báo quy tắc đó trong schema:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    owner_id   BIGINT NOT NULL,
    balance    DECIMAL(14, 2) NOT NULL,
    CONSTRAINT ck_accounts_nonnegative_balance
        CHECK (balance >= 0)
);
~~~

Ràng buộc CHECK là một phần của hợp đồng dữ liệu. Cơ sở dữ liệu từ chối thao tác ghi nếu hàng mới hoặc hàng sau cập nhật vi phạm điều kiện.

Trong khi đó, truy vấn sau chỉ chọn những tài khoản hiện có số dư không âm:

~~~sql
SELECT account_id, owner_id, balance
FROM accounts
WHERE balance >= 0;
~~~

WHERE trả lời câu hỏi: “Trong lần truy vấn này, lấy những hàng có số dư không âm.” Nó không ngăn một câu INSERT hoặc UPDATE khác ghi số dư âm. Nếu bảng không có ràng buộc, dữ liệu âm vẫn có thể tồn tại nhưng bị truy vấn này bỏ qua.

| Tiêu chí | Ràng buộc trong schema | Điều kiện truy vấn |
|---|---|---|
| Mục đích | Bảo vệ bất biến của dữ liệu | Chọn, nối hoặc tính toán trên dữ liệu |
| Phạm vi | Áp dụng cho các thao tác ghi thuộc phạm vi ràng buộc | Áp dụng trong một câu truy vấn hoặc một biểu thức truy vấn |
| Thời điểm | Khi INSERT, UPDATE hoặc thao tác liên quan được kiểm tra | Khi câu truy vấn được thực thi |
| Tác động khi sai | Thao tác ghi có thể bị từ chối | Hàng không thỏa điều kiện bị loại hoặc không tham gia kết quả |
| Người được bảo vệ | Mọi luồng ghi vào bảng, tùy trạng thái và cấu hình ràng buộc | Người gọi truy vấn hiện tại |
| Vai trò với engine | Cung cấp sự thật lâu dài về dữ liệu | Giới hạn tập dữ liệu cho một phép tính cụ thể |

Có thể dùng cùng một biểu thức ở cả hai nơi, nhưng ý nghĩa vận hành vẫn khác nhau. CHECK (balance >= 0) bảo vệ dữ liệu được lưu; WHERE balance >= 0 lọc kết quả đọc.

## 2. Các ràng buộc toàn vẹn thường gặp trong schema

Ràng buộc là cách khai báo các bất biến mà dữ liệu phải tuân thủ. Các nhóm phổ biến gồm miền giá trị, tính duy nhất, tham chiếu và điều kiện trên từng hàng.

### 2.1. NOT NULL: trường bắt buộc phải có giá trị

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   VARCHAR(200) NOT NULL,
    created_at  TIMESTAMP NOT NULL
);
~~~

NOT NULL ngăn một cột nhận giá trị NULL. Nó không ngăn chuỗi rỗng hoặc chuỗi chỉ có khoảng trắng. Nếu tên phải có nội dung thực, cần thêm quy tắc phù hợp, chẳng hạn CHECK trên giá trị đã chuẩn hóa; cách viết chính xác phụ thuộc DBMS.

NOT NULL là quy tắc về dữ liệu được lưu. Một truy vấn có điều kiện WHERE full_name IS NOT NULL chỉ bỏ qua các hàng thiếu tên trong kết quả. Nó không biến cột thành bắt buộc và cũng không sửa các hàng hiện có.

### 2.2. CHECK: giới hạn miền giá trị hoặc quan hệ trong một hàng

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    price      DECIMAL(12, 2) NOT NULL
        CHECK (price >= 0),
    status     VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'ACTIVE', 'RETIRED'))
);
~~~

CHECK thường phù hợp với điều kiện trên một hàng: giá không âm, ngày kết thúc không trước ngày bắt đầu, số lượng nằm trong giới hạn hoặc trạng thái thuộc tập cho phép.

Ví dụ kiểm tra ngày trong cùng một hàng:

~~~sql
CHECK (end_date IS NULL OR end_date >= start_date)
~~~

CHECK không phải công cụ tổng quát để kiểm tra điều kiện tổng hợp trên nhiều hàng hoặc tham chiếu bảng khác. Các bất biến liên quan đến nhiều hàng thường cần UNIQUE, khóa ngoại, exclusion constraint ở DBMS hỗ trợ, hoặc thiết kế giao dịch phù hợp. Trigger và các cơ chế khác có thể giải quyết trường hợp phức tạp, nhưng cần đánh giá rõ tính đồng thời và khả năng bảo trì.

Một điểm quan trọng là trong SQL, biểu thức logic có thể trả về TRUE, FALSE hoặc UNKNOWN. Nhiều DBMS chấp nhận một hàng khi CHECK cho kết quả TRUE hoặc UNKNOWN và chỉ từ chối FALSE. Do đó:

~~~sql
CHECK (quantity >= 0)
~~~

không tự ngăn quantity là NULL nếu cột cho phép NULL. Nếu giá trị bắt buộc, phải kết hợp NOT NULL.

### 2.3. PRIMARY KEY và UNIQUE: bảo vệ tính duy nhất

~~~sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    company_id  BIGINT NOT NULL,
    employee_no VARCHAR(40) NOT NULL,
    email       VARCHAR(320),
    CONSTRAINT uq_employee_number
        UNIQUE (company_id, employee_no)
);
~~~

PRIMARY KEY xác định khóa chính của bảng, bảo đảm duy nhất và không cho phép NULL trong các cột khóa. UNIQUE bảo vệ một khóa ứng viên hoặc một quy tắc duy nhất bổ sung. Ở đây, số nhân viên chỉ cần duy nhất trong phạm vi công ty nên dùng khóa ghép (company_id, employee_no).

Cần lưu ý ngữ nghĩa UNIQUE khi có NULL khác nhau giữa các DBMS và tùy chọn. Nếu email có thể bỏ trống nhưng khi được cung cấp phải duy nhất, hãy xác định quy tắc NULL mong muốn và chọn cú pháp phù hợp. Một số hệ quản trị hỗ trợ chỉ mục duy nhất có điều kiện:

~~~sql
-- Ví dụ PostgreSQL: chỉ yêu cầu duy nhất khi email có giá trị
CREATE UNIQUE INDEX uq_employees_email_present
ON employees (company_id, lower(email))
WHERE email IS NOT NULL;
~~~

Chỉ mục duy nhất có điều kiện vừa tạo cấu trúc truy cập vừa bảo vệ tính duy nhất trong tập hàng thỏa predicate. Nó là một cơ chế schema có hiệu lực lâu dài; một điều kiện WHERE trong SELECT thì không có tác dụng bảo vệ như vậy.

### 2.4. FOREIGN KEY: bảo vệ quan hệ tham chiếu

~~~sql
CREATE TABLE orders (
    order_id    BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount      DECIMAL(14, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
);
~~~

Khóa ngoại bảo đảm mỗi customer_id khác NULL trong orders tham chiếu đến một khách hàng hợp lệ theo khóa được tham chiếu. Nếu khách hàng bị xóa hoặc khóa bị thay đổi, hành vi được kiểm soát bởi chính sách tham chiếu như RESTRICT, CASCADE hoặc SET NULL tùy DBMS và khai báo.

Một truy vấn JOIN không tạo ra bảo đảm tương tự. INNER JOIN chỉ trả về các hàng có cặp khóa khớp tại thời điểm truy vấn; nếu một đơn hàng tham chiếu đến khách hàng không tồn tại, đơn hàng đó có thể biến mất khỏi kết quả nối. Điều đó che khuất dữ liệu mồ côi chứ không ngăn dữ liệu mồ côi được lưu.

### 2.5. Ràng buộc nhiều cột và bất biến nghiệp vụ

Nhiều quy tắc chỉ có ý nghĩa khi xét nhiều cột cùng lúc:

~~~sql
CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    starts_at      TIMESTAMP NOT NULL,
    ends_at        TIMESTAMP NOT NULL,
    CONSTRAINT ck_reservation_interval
        CHECK (ends_at > starts_at)
);
~~~

Quy tắc này đảm bảo mỗi khoảng đặt chỗ có thời điểm kết thúc sau thời điểm bắt đầu.

Nếu cần ngăn hai khoảng thời gian của cùng một phòng bị chồng lấn, CHECK trên từng hàng không đủ vì phải so sánh với những hàng khác. Có thể dùng exclusion constraint ở DBMS hỗ trợ, hoặc một thiết kế khóa/giao dịch phù hợp. Chỉ kiểm tra bằng SELECT trước khi INSERT có thể gặp race condition khi hai request đồng thời cùng kiểm tra thấy chưa có lịch trùng.

## 3. Điều kiện truy vấn SQL làm gì?

Điều kiện truy vấn là biểu thức xác định hàng nào tham gia vào kết quả hoặc phép tính. SQL có nhiều vị trí đặt điều kiện, mỗi vị trí có ngữ nghĩa riêng.

### 3.1. WHERE lọc hàng trước khi nhóm

~~~sql
SELECT customer_id, amount
FROM orders
WHERE status = 'PAID'
  AND amount >= 1000000;
~~~

WHERE lọc các hàng đầu vào của truy vấn. Điều kiện này có thể thay đổi theo mục tiêu của màn hình, báo cáo hoặc tác vụ. Ví dụ, một báo cáo doanh thu chỉ cần đơn đã thanh toán trong tháng hiện tại. Điều đó không có nghĩa schema phải cấm lưu đơn ở trạng thái PENDING hoặc đơn có giá trị thấp hơn một triệu.

WHERE có thể sử dụng cột, hàm, tham số và điều kiện phụ thuộc vào thời điểm truy vấn. Nó không phải một quy tắc toàn cục cho mọi thao tác ghi.

### 3.2. HAVING lọc nhóm sau khi tổng hợp

~~~sql
SELECT customer_id, SUM(amount) AS paid_total
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(amount) >= 10000000;
~~~

WHERE chọn các đơn được đưa vào phép nhóm. HAVING chọn những nhóm có tổng doanh thu đạt ngưỡng. Hai điều kiện này phục vụ hai cấp dữ liệu khác nhau.

Nếu nghiệp vụ quy định mỗi khách hàng không được có tổng hạn mức tín dụng vượt một ngưỡng, HAVING chỉ phát hiện nhóm hiện đang vượt ngưỡng trong kết quả truy vấn. Nó không bảo vệ việc ghi thêm khoản tín dụng mới. Bất biến tổng hợp xuyên nhiều hàng đòi hỏi một thiết kế bảo đảm phù hợp, chẳng hạn giao dịch có khóa hoặc cập nhật nguyên tử, chứ không chỉ một truy vấn đọc.

### 3.3. ON xác định điều kiện ghép hàng

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
~~~

Điều kiện trong ON xác định hàng nào được xem là khớp trong phép nối. Với LEFT JOIN, khách hàng vẫn được giữ ngay cả khi không có đơn đã thanh toán; các cột của orders sẽ là NULL.

Nếu chuyển điều kiện trạng thái sang WHERE:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

các hàng không có đơn khớp sẽ bị loại vì o.status là NULL và phép so sánh cho kết quả UNKNOWN. Kết quả gần giống INNER JOIN đối với điều kiện này. Đây là khác biệt ngữ nghĩa của vị trí điều kiện, không phải khác biệt về ràng buộc schema.

### 3.4. Điều kiện truy vấn có thể phụ thuộc tham số và ngữ cảnh

Một truy vấn có thể nhận tham số theo người dùng hoặc thời điểm:

~~~sql
SELECT order_id, amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time;
~~~

Khoảng thời gian được chọn thay đổi theo yêu cầu. Không nên biến điều kiện này thành ràng buộc schema vì một đơn hàng cũ vẫn hợp lệ khi người dùng đang xem báo cáo tháng hiện tại.

Điều kiện truy vấn thường là câu hỏi tạm thời trên dữ liệu: “lấy gì?”, “ghép với gì?”, “nhóm nào cần giữ?”. Ràng buộc schema là tuyên bố bền vững: “dữ liệu nào được phép tồn tại?”.

## 4. Cùng một quy tắc có thể xuất hiện ở hai nơi nhưng không thay thế nhau

Một điều kiện có thể vừa là bất biến dữ liệu vừa được dùng làm bộ lọc truy vấn. Chẳng hạn, số lượng tồn kho không được âm:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT ck_inventory_nonnegative
CHECK (quantity >= 0);
~~~

Một màn hình chỉ hiển thị sản phẩm còn hàng có thể dùng:

~~~sql
SELECT product_id, quantity
FROM inventory
WHERE quantity > 0;
~~~

Hai điều kiện liên quan nhưng không đồng nghĩa:

- CHECK (quantity >= 0) cho phép tồn kho bằng 0 và cấm tồn kho âm khi ghi.
- WHERE quantity > 0 chỉ lấy sản phẩm đang có hàng trong kết quả truy vấn.
- WHERE quantity >= 0 chỉ lọc các hàng không âm; nó không cấm thao tác ghi hàng âm.
- CHECK (quantity > 0) sẽ là quy tắc mạnh hơn, cấm cả trạng thái hết hàng, có thể không phù hợp nghiệp vụ.

Đặt đúng quy tắc ở đúng nơi tránh hai lỗi phổ biến: dùng bộ lọc để che dữ liệu không hợp lệ, hoặc đặt một điều kiện hiển thị tạm thời thành ràng buộc vĩnh viễn khiến dữ liệu hợp lệ không thể được lưu.

## 5. Điều kiện trong DML có bảo vệ dữ liệu không?

Các lệnh INSERT, UPDATE và DELETE cũng có thể chứa điều kiện. Điều kiện đó kiểm soát một thao tác cụ thể, nhưng không tự động trở thành ràng buộc schema.

### 5.1. UPDATE có điều kiện

~~~sql
UPDATE inventory
SET quantity = quantity - :requested
WHERE product_id = :product_id
  AND quantity >= :requested;
~~~

Điều kiện WHERE ngăn câu lệnh cập nhật hàng nếu lượng tồn hiện tại không đủ. Ứng dụng có thể kiểm tra số hàng bị ảnh hưởng để biết thao tác có thành công hay không.

Đây là một mẫu cập nhật có điều kiện hữu ích, đặc biệt khi phép kiểm tra và thay đổi diễn ra trong cùng một câu lệnh. Tuy nhiên, nếu một đường ghi khác cập nhật quantity mà không có điều kiện tương tự, dữ liệu vẫn có thể âm nếu schema không có CHECK. Vì vậy, nên kết hợp logic cập nhật nguyên tử với ràng buộc CHECK (quantity >= 0) để bảo vệ bất biến ở mọi đường ghi.

### 5.2. SELECT trước rồi INSERT có thể gặp race condition

Một cách triển khai thường thấy:

~~~text
1. SELECT xem mã tài khoản đã tồn tại chưa
2. Nếu chưa có thì INSERT tài khoản
~~~

Hai transaction đồng thời có thể cùng đọc và thấy mã chưa tồn tại. Sau đó cả hai cùng INSERT. Nếu không có ràng buộc UNIQUE ở database, dữ liệu trùng có thể được tạo.

Ràng buộc UNIQUE là nơi bảo vệ tính duy nhất ngay cả khi có nhiều tiến trình ghi đồng thời. Ứng dụng có thể bắt lỗi vi phạm duy nhất và trả phản hồi phù hợp. Cơ chế UPSERT hoặc ON CONFLICT cũng dựa trên một khóa duy nhất hoặc chỉ mục duy nhất để xác định xung đột; cú pháp và chi tiết xử lý phụ thuộc DBMS.

### 5.3. Điều kiện DELETE cũng không thay thế quy tắc tham chiếu

~~~sql
DELETE FROM customers
WHERE customer_id = :customer_id
  AND status = 'INACTIVE';
~~~

Điều kiện giúp chỉ xóa khách hàng không hoạt động trong lần thao tác này. Nó không đảm bảo khách hàng không còn đơn hàng tham chiếu. Khóa ngoại mới bảo vệ quan hệ tham chiếu khi xóa, với chính sách hành động được khai báo.

## 6. Phạm vi và thời điểm thực thi ràng buộc

Để hiểu một ràng buộc thực sự bảo vệ điều gì, cần xem xét nơi nó được kiểm tra và trạng thái hiệu lực của nó.

### 6.1. Ràng buộc được kiểm tra khi dữ liệu thay đổi

Thông thường, ràng buộc được kiểm tra trong các thao tác ghi có thể làm thay đổi điều kiện liên quan. Ví dụ, CHECK được kiểm tra trên hàng được INSERT hoặc UPDATE; UNIQUE và khóa ngoại cần xét dữ liệu liên quan trong bảng. Một thao tác vi phạm sẽ bị từ chối và transaction có thể cần rollback tùy cách xử lý lỗi.

Điều kiện WHERE trong SELECT không tham gia vào quá trình bảo vệ ghi. Nó chỉ quyết định hàng nào xuất hiện trong kết quả đọc.

### 6.2. Immediate và deferred constraints

Một số DBMS hỗ trợ ràng buộc có thể trì hoãn kiểm tra đến cuối transaction (deferred), trong khi nhiều ràng buộc mặc định được kiểm tra ngay khi câu lệnh thực hiện (immediate). Khả năng trì hoãn và loại ràng buộc được phép trì hoãn phụ thuộc hệ quản trị.

Ví dụ, khi đổi hai giá trị khóa duy nhất cho nhau trong cùng một transaction, kiểm tra ngay ở từng câu UPDATE có thể từ chối trạng thái trung gian. Ràng buộc duy nhất có thể trì hoãn cho phép transaction hoàn tất các thay đổi rồi kiểm tra trạng thái cuối. Cần đọc tài liệu DBMS trước khi dựa vào khả năng này.

### 6.3. Ràng buộc chưa được xác thực hoặc bị vô hiệu hóa

Trong migration hoặc tải dữ liệu lớn, một số hệ quản trị cho phép thêm ràng buộc mà chưa kiểm tra toàn bộ dữ liệu cũ, hoặc tạm thời vô hiệu hóa việc kiểm tra. Trạng thái này ảnh hưởng đến điều engine và ứng dụng có thể tin cậy.

Khi một ràng buộc chưa được xác thực, dữ liệu lịch sử có thể vẫn vi phạm dù các thao tác mới được kiểm tra. Khi ràng buộc bị vô hiệu hóa, các đường ghi có thể tạo dữ liệu không hợp lệ. Tên ràng buộc xuất hiện trong schema không đủ chứng minh rằng mọi hàng đang có đều tuân thủ nó.

Quy trình triển khai nên xác định rõ trạng thái enabled/validated/trusted theo DBMS, xử lý dữ liệu cũ, xác thực lại và chỉ dựa vào ràng buộc sau khi đã bảo đảm điều kiện thực sự được thực thi.

## 7. Ràng buộc và điều kiện truy vấn giúp bộ tối ưu như thế nào?

SQL là ngôn ngữ khai báo. Người viết mô tả tập kết quả và quy tắc, còn bộ tối ưu chọn kế hoạch vật lý. Ràng buộc schema và điều kiện truy vấn cung cấp hai loại thông tin khác nhau cho quá trình này.

### 7.1. Ràng buộc cung cấp sự thật lâu dài

Nếu bảng có PRIMARY KEY (customer_id), bộ tối ưu biết mỗi customer_id xác định tối đa một hàng. Nếu orders.customer_id là khóa ngoại tham chiếu customers.customer_id và ràng buộc đang được thực thi, engine có thêm thông tin về quan hệ giữa hai bảng.

Tùy DBMS và hình dạng truy vấn, thông tin này có thể giúp:

- Ước lượng cardinality của phép nối.
- Chọn thuật toán nested-loop, hash join hoặc merge join.
- Suy luận một phép nối không thể tạo nhiều bản sao từ phía được bảo đảm duy nhất.
- Loại bỏ một phép nối khi các điều kiện và cột được dùng cho phép chứng minh nó không ảnh hưởng kết quả.
- Phát hiện một điều kiện là dư thừa hoặc không thể thỏa mãn.

Không phải DBMS nào cũng thực hiện mọi tối ưu trên trong mọi trường hợp. Bộ tối ưu chỉ được phép dựa vào những ràng buộc mà nó có thể tin cậy.

### 7.2. Predicate của truy vấn giới hạn tập dữ liệu hiện tại

~~~sql
SELECT order_id, amount
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01';
~~~

Bộ tối ưu có thể dùng chỉ mục phù hợp, đẩy điều kiện xuống nguồn dữ liệu hoặc chọn thứ tự phép toán để giảm số hàng phải xử lý. Predicate này giúp tối ưu lần truy vấn hiện tại; nó không khẳng định mọi hàng trong orders đều đã thanh toán hoặc được tạo sau ngày đó.

Nếu người viết khai báo điều kiện lọc giống nhau trong nhiều truy vấn, việc lặp lại predicate không tạo ra một bất biến schema. Muốn bảo đảm trạng thái hợp lệ, phải dùng ràng buộc hoặc một cơ chế kiểm soát ghi phù hợp.

### 7.3. Ràng buộc sai hoặc không đáng tin có thể làm suy luận sai

Nếu schema khai báo một khóa duy nhất nhưng dữ liệu thực tế có bản ghi trùng do ràng buộc bị vô hiệu hóa hoặc không được xác thực, ứng dụng và engine có thể dựa trên giả định không còn đúng. Điều này có thể gây kết quả sai hoặc khiến kế hoạch tối ưu không phù hợp.

Vì vậy, việc khai báo ràng buộc cần đi cùng việc duy trì hiệu lực, kiểm tra dữ liệu cũ và giám sát các đường ghi. Schema là hợp đồng thực thi, không chỉ là tài liệu mô tả ý định.

## 8. Ràng buộc schema, kiểm tra ở ứng dụng và trigger

Ba lớp này có thể bổ trợ nhau nhưng phạm vi bảo vệ khác nhau.

| Cơ chế | Vai trò chính | Giới hạn |
|---|---|---|
| Constraint trong schema | Bảo vệ bất biến tại nơi lưu trữ | Một số quy tắc phức tạp xuyên nhiều hàng cần cơ chế khác |
| Validation ở ứng dụng | Kiểm tra sớm, trả thông báo thân thiện, xác thực định dạng | Có thể bị bỏ qua bởi tiến trình khác hoặc gặp race condition |
| Trigger | Thực thi logic phản ứng với thao tác ghi | Khó thấy hơn trong luồng dữ liệu; có thể tạo tác dụng phụ và phụ thuộc DBMS |

Validation ứng dụng hữu ích để báo lỗi gần người dùng, nhưng cần constraint làm hàng rào toàn vẹn cuối cùng cho những bất biến mà DBMS có thể biểu diễn. Trigger phù hợp với một số quy tắc cần phản ứng khi dữ liệu thay đổi, nhưng không nên dùng trigger thay cho một CHECK hoặc UNIQUE đơn giản nếu constraint đã diễn đạt được quy tắc rõ ràng.

Các quy tắc truy cập như “người dùng chỉ được xem đơn hàng của tổ chức mình” lại là vấn đề phân quyền, có thể dùng row-level security ở DBMS hỗ trợ. WHERE tenant_id = :tenant_id trong một truy vấn thông thường chỉ lọc truy vấn đó; nó không tự bảo vệ mọi câu SELECT khác. Đây là một ví dụ khác về việc một predicate đọc dữ liệu không thể thay thế một chính sách bảo mật được áp dụng ở cấp hệ thống.

## 9. Thiết kế schema và truy vấn theo đúng mục đích

Có thể dùng quy trình sau khi chuyển một quy tắc nghiệp vụ thành SQL:

1. **Xác định bất biến lâu dài.** Hỏi quy tắc phải đúng với mọi bản ghi được lưu hay chỉ đúng cho một báo cáo, màn hình hoặc tác vụ.
2. **Chọn cơ chế schema phù hợp.** Dùng NOT NULL, CHECK, PRIMARY KEY, UNIQUE, FOREIGN KEY hoặc cơ chế đặc thù của DBMS.
3. **Xác định phạm vi và NULL.** Làm rõ quy tắc áp dụng cho mọi hàng hay một tập hàng, các cột nào được thiếu và cách so sánh giá trị.
4. **Thiết kế predicate truy vấn riêng.** Dùng WHERE, ON, HAVING và điều kiện tham số theo câu hỏi cụ thể, hiểu đúng vị trí và ngữ nghĩa.
5. **Bảo vệ thao tác ghi đồng thời.** Dùng constraint, transaction, cập nhật nguyên tử hoặc khóa phù hợp thay cho kiểm tra trước khi ghi đơn thuần.
6. **Migration và xác thực dữ liệu hiện có.** Tìm hàng vi phạm trước khi thêm constraint; xử lý dữ liệu rồi xác nhận ràng buộc được bật và đáng tin cậy.
7. **Kiểm thử cả ghi lẫn đọc.** Thử INSERT/UPDATE vi phạm, truy vấn lọc, phép nối, NULL, dữ liệu trùng và các transaction đồng thời.

Bảng dưới đây tóm tắt cách chọn nơi đặt điều kiện:

| Yêu cầu | Nơi khai báo phù hợp | Lý do |
|---|---|---|
| Mã tài khoản không được trùng | PRIMARY KEY hoặc UNIQUE | Bảo vệ mọi đường ghi |
| Số dư không âm | CHECK và NOT NULL nếu bắt buộc | Bảo vệ bất biến trên từng hàng |
| Đơn hàng phải tham chiếu khách hàng tồn tại | FOREIGN KEY | Bảo vệ quan hệ tham chiếu |
| Báo cáo chỉ lấy đơn đã thanh toán | WHERE | Đây là tiêu chí của lần đọc |
| Chỉ giữ khách có tổng chi tiêu vượt ngưỡng | HAVING | Đây là điều kiện trên nhóm kết quả |
| Giữ mọi khách hàng dù chưa có đơn đã thanh toán | LEFT JOIN với predicate trạng thái trong ON | Giữ hàng phía trái không có hàng khớp |
| Người dùng chỉ được xem dữ liệu thuộc tổ chức của mình | Chính sách phân quyền phù hợp, chẳng hạn row-level security | Bảo vệ mọi đường truy cập theo danh tính |

## 10. Những lỗi thiết kế thường gặp

- **Dùng WHERE để che dữ liệu sai:** truy vấn bỏ qua hàng vi phạm nhưng dữ liệu sai vẫn tồn tại và có thể ảnh hưởng truy vấn khác.
- **Nhầm CHECK với điều kiện lọc:** CHECK bảo vệ thao tác ghi; WHERE giới hạn kết quả đọc.
- **Đặt điều kiện ở sai vị trí trong outer join:** chuyển predicate từ ON sang WHERE có thể loại các hàng không có quan hệ khớp.
- **Quên ba giá trị logic:** UNKNOWN do NULL có thể được xử lý khác kỳ vọng trong WHERE, CHECK và các biểu thức điều kiện.
- **Chỉ xác thực ở ứng dụng:** một client khác hoặc hai request đồng thời có thể bỏ qua kiểm tra và tạo dữ liệu vi phạm.
- **Dùng CHECK cho quy tắc xuyên nhiều hàng:** điều kiện tổng hợp hoặc không chồng lấn thường cần cơ chế khác.
- **Tin rằng constraint đã khai báo chắc chắn đang được thực thi:** migration có thể để ràng buộc chưa xác thực hoặc bị vô hiệu hóa.
- **Biến tiêu chí báo cáo thành bất biến:** ví dụ chỉ cho phép lưu đơn đã thanh toán dù vòng đời đơn hàng cần các trạng thái PENDING, FAILED hoặc CANCELLED.
- **Dùng trigger quá mức:** logic ẩn làm khó hiểu tác dụng phụ và luồng cập nhật khi một constraint đơn giản đã đủ.

## 11. Nguyên tắc ghi nhớ

Ràng buộc schema mô tả những điều phải đúng đối với dữ liệu được lưu. Điều kiện truy vấn mô tả những hàng hoặc nhóm cần tham gia vào một phép tính cụ thể. Một biểu thức có thể xuất hiện ở cả hai nơi, nhưng tác dụng của nó phụ thuộc vào nơi khai báo và thời điểm thực thi.

Hãy đặt bất biến lâu dài ở nơi cơ sở dữ liệu có thể bảo vệ chúng, dùng predicate để diễn đạt câu hỏi của từng truy vấn và hiểu ngữ nghĩa của WHERE, ON, HAVING cùng NULL. Khi quy tắc liên quan đến nhiều hàng hoặc nhiều transaction, cần cơ chế bảo đảm phù hợp với tính đồng thời. Khi schema thay đổi, hãy xác thực dữ liệu hiện có và kiểm tra trạng thái thực thi của ràng buộc.

**Schema nói dữ liệu nào được phép tồn tại; truy vấn nói dữ liệu nào cần được xem xét trong lần tính toán này.** Phân định đúng hai vai trò giúp dữ liệu đáng tin cậy và giúp engine tối ưu trong giới hạn ngữ nghĩa mà người viết đã khai báo.
