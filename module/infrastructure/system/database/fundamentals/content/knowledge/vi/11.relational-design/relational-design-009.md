# Đặt tên bảng, cột, khóa và ràng buộc nhất quán

Một hệ thống bán hàng có thể được thiết kế bằng các bảng `Customer`, `tblProduct`, `ORDER_DATA` và `orderDetail`; trong đó mã khách hàng lần lượt mang tên `id`, `CustomerID`, `cust_no` hoặc `customer_code`. Dù SQL vẫn có thể chạy, sự thiếu nhất quán khiến người phát triển khó hiểu cấu trúc, dễ JOIN sai, phải viết nhiều đoạn ánh xạ và mất thời gian bảo trì.

**Quy ước đặt tên (naming convention)** là tập nguyên tắc thống nhất để diễn đạt ý nghĩa của **bảng, cột, khóa, ràng buộc và chỉ mục** bằng tên dễ đọc, dự đoán được và không gây nhầm lẫn. Đây không chỉ là chuyện thẩm mỹ: một tên tốt còn giúp người học nhận ra quan hệ giữa các thực thể, lý do tồn tại của ràng buộc và cách sử dụng dữ liệu đúng trong SQL.

Bài học thuộc chương **Thiết kế quan hệ** của học phần **DATABASE_FUNDAMENTALS**. Việc đặt tên nhất quán hỗ trợ trực tiếp cho thiết kế bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, viết SQL, truy cập dữ liệu từ ứng dụng, vận hành hệ quản trị cơ sở dữ liệu và tích hợp dữ liệu với các hệ thống khác.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết lập một quy ước đặt tên có thể áp dụng thống nhất cho **bảng, cột, khóa chính, khóa ngoại, ràng buộc và chỉ mục**.
2. Phân biệt tên diễn đạt **thực thể**, **thuộc tính**, **mã nghiệp vụ**, **định danh kỹ thuật** và **quan hệ tham chiếu**.
3. Đọc và hiểu những quy ước phổ biến như `snake_case`, tiền tố `pk_`, `fk_`, `uq_`, `ck_` và `idx_`.
4. Giải thích vì sao cùng một hệ thống phải thống nhất cách dùng số ít/số nhiều, chữ hoa/chữ thường, hậu tố loại dữ liệu và từ viết tắt.
5. Thiết kế một lược đồ PostgreSQL có tên nhất quán, gồm quan hệ 1:N, bảng chi tiết, khóa ghép và ràng buộc toàn vẹn.
6. Nhận diện các rủi ro khi đổi tên đối tượng cơ sở dữ liệu, tích hợp ORM/API, di trú và làm việc với nhiều DBMS.
7. Xây dựng danh sách kiểm tra và quy trình đánh giá tên đối tượng trước khi triển khai.

## 2. Nguyên tắc cốt lõi: tên phải diễn đạt đúng một ý nghĩa

Một tên đối tượng tốt thường đáp ứng những tiêu chí sau:

| Tiêu chí | Ý nghĩa | Ví dụ |
|---|---|---|
| **Rõ nghĩa** | Người đọc hiểu đối tượng biểu diễn điều gì mà không phải đoán. | `sales_orders` thay vì `data2`. |
| **Nhất quán** | Các đối tượng cùng vai trò tuân theo cùng một quy ước. | `customer_id` trong bảng khách và mọi khóa ngoại tới khách. |
| **Đủ cụ thể** | Tránh từ bao quát hoặc dễ hiểu nhiều nghĩa. | `paid_at` thay vì `date`. |
| **Ngắn vừa đủ** | Không kéo dài không cần thiết nhưng vẫn giữ ý nghĩa. | `order_number` thay vì `unique_external_human_readable_order_number_value`. |
| **Ổn định** | Tên mô tả khái niệm bền vững, không theo đặc điểm tạm thời. | `customers` thay vì `new_customers_2026` cho bảng chính. |
| **Khả chuyển** | Hạn chế quy tắc phụ thuộc cú pháp riêng của một DBMS. | `created_at` không cần đặt trong dấu nháy nhận diện đặc biệt. |
| **Có thể kiểm chứng** | Nhóm phát triển có thể kiểm tra quy tắc bằng review hoặc công cụ lint. | Mọi FK dùng mẫu `fk_<bang_con>_<cot_tham_chieu>`. |

**Không có một tiêu chuẩn tên duy nhất đúng cho mọi sản phẩm.** Dùng `customers` hay `customer` đều có thể hợp lý. Điều quan trọng hơn là chọn một quy ước, ghi nhận nó và áp dụng nhất quán, kể cả khi có thêm thành viên hoặc hệ thống mới.

### 2.1. Phân biệt nhất quán và giống hệt nhau

Nhất quán **không** có nghĩa mọi bảng đều phải có cột `name` và `id`, hoặc mọi quan hệ đều buộc phải dùng khóa đơn.

Ví dụ:

- `customers.customer_id` và `products.product_id` cùng quy tắc `<thuc_the>_id`.
- `sales_order_items.sales_order_id` cho biết nó tham chiếu đúng bảng đơn hàng.
- `sales_order_items.line_no` là số thứ tự dòng **trong một đơn**, không phải định danh toàn cục.
- `products.sku` là mã nghiệp vụ sản phẩm; không nên đổi thành `product_id` chỉ vì cả hai giúp tìm sản phẩm.

Tên phải giữ được sự khác nhau giữa **hai khái niệm nghiệp vụ**, không ép các khái niệm khác nhau vào một tên chung cho gọn.

## 3. Chọn quy ước kỹ thuật cho tên SQL

Một bộ quy ước dễ dùng trong PostgreSQL và nhiều hệ SQL là:

- Dùng **chữ thường** và **`snake_case`**: `sales_order_items`, `unit_price`, `created_at`.
- Dùng tên tiếng Anh, ký tự ASCII, chữ cái, chữ số và dấu gạch dưới; tránh khoảng trắng, dấu gạch ngang và ký tự cần trích dẫn.
- Bảng đặt theo **danh từ hoặc cụm danh từ** có ý nghĩa nghiệp vụ.
- Cột đặt theo **thuộc tính đơn nhất**, có tên và đơn vị hoặc vai trò rõ ràng khi cần.
- Không tự thêm các tiền tố vô nghĩa như `tbl_` hay `col_` nếu hệ thống không có nhu cầu thực sự.
- Tránh từ khóa SQL làm tên đối tượng, ví dụ `order`, `group` hoặc `user`, khi một tên khác rõ nghĩa hơn.

Đây là **bộ quy ước mẫu của bài học**, không phải yêu cầu bắt buộc của SQL. Nếu một cơ sở dữ liệu hiện hữu sử dụng `PascalCase` hoặc một chuẩn có chủ đích khác, không nên đổi toàn bộ tùy tiện; trước hết cần hiểu ràng buộc tích hợp và kế hoạch di trú.

### 3.1. Vì sao nên tránh tên phải trích dẫn?

Trong PostgreSQL, các định danh **không đặt trong dấu nháy kép** được chuẩn hóa về chữ thường. Định danh có dấu nháy kép giữ nguyên chữ hoa/thường và cần được tham chiếu chính xác.

~~~sql
-- Ví dụ PostgreSQL: bảng có tên chữ thường bình thường.
CREATE TABLE demo_customers (
    customer_id BIGINT PRIMARY KEY
);

-- Một bảng khác: tên có chữ hoa, được bảo toàn bởi dấu nháy.
CREATE TABLE "DemoCustomers" (
    "CustomerID" BIGINT PRIMARY KEY
);

-- Hai tên bảng trên là hai đối tượng khác nhau.
SELECT customer_id FROM demo_customers;
SELECT "CustomerID" FROM "DemoCustomers";
~~~

Trong ví dụ `"DemoCustomers"`, viết `SELECT CustomerID FROM DemoCustomers` **không** tương đương truy vấn có dấu nháy vì PostgreSQL xử lý hai định danh chưa trích dẫn thành chữ thường.

Các DBMS khác có quy tắc phân biệt chữ hoa/thường và cách trích dẫn khác nhau. Bộ quy ước **chữ thường + gạch dưới** giúp giảm một nhóm lỗi khi đổi môi trường, dùng ORM hoặc viết truy vấn thủ công.

### 3.2. Dấu gạch dưới không phải dấu gạch ngang

Tên `order_item` thường không cần trích dẫn. Ngược lại, dấu `-` trong `order-item` có thể được SQL hiểu là toán tử trừ; nếu cố dùng làm tên sẽ phải trích dẫn và gây bất tiện.

Tên có khoảng trắng như `"Order Item"` cũng làm tăng việc xử lý đặc biệt ở SQL, thư viện truy cập dữ liệu, migration và công cụ báo cáo.

### 3.3. Chú ý giới hạn độ dài định danh

PostgreSQL mặc định giới hạn **63 byte** cho một định danh; tên dài hơn có thể bị cắt khi được xử lý. Đây là **byte**, không nhất thiết là số ký tự, nhất là với Unicode. Các DBMS khác có giới hạn và quy tắc khác.

Tên ràng buộc có thể nhanh chóng dài vì ghép tên bảng và cột:

~~~text
fk_very_long_sales_order_items_name_very_long_product_identifier
~~~

Không nên trông chờ vào việc DBMS tự rút gọn những tên rất dài. Hãy chọn tên rõ nghĩa nhưng đủ ngắn, kiểm tra giới hạn của DBMS được triển khai và tránh tạo hai tên chỉ khác nhau ở phần bị cắt.

## 4. Đặt tên bảng: nhất quán theo khái niệm thực thể

### 4.1. Số ít hay số nhiều?

Hai phong cách phổ biến:

| Phong cách | Ví dụ | Cách hiểu |
|---|---|---|
| **Số ít** | `customer`, `product`, `sales_order` | Một dòng đại diện cho một thực thể. |
| **Số nhiều** | `customers`, `products`, `sales_orders` | Một bảng chứa tập các thực thể. |

Trong các ví dụ sau, bài học chọn **số nhiều**:

~~~text
customers
products
sales_orders
sales_order_items
~~~

Không nên trộn ngẫu nhiên `customer`, `products` và `sales_order` chỉ do thói quen từng người. Dù vậy, bảng hiện hữu có tên khác không tự động là “sai”; đổi tên trong hệ thống đang vận hành phải được xem là một **thay đổi giao diện dữ liệu**, không chỉ sửa chính tả.

### 4.2. Tên bảng phải phản ánh đối tượng hoặc sự kiện

| Tên chưa rõ | Tên gợi ý | Lý do |
|---|---|---|
| `data` | `sales_orders` | Chỉ rõ bảng chứa đơn hàng. |
| `list1` | `product_categories` | Biểu diễn tập danh mục sản phẩm, không phải danh sách chung. |
| `detail` | `sales_order_items` | Nêu rõ dòng chi tiết của loại chứng từ nào. |
| `info_customer` | `customers` | Không cần hậu tố `info` khi đây là bảng thực thể chính. |
| `user2` | `customer_accounts` nếu đúng ngữ nghĩa | Nói rõ đây là tài khoản khách hàng, không phải một bảng người dùng thứ hai tùy ý. |
| `temp_orders` cho bảng nghiệp vụ lâu dài | `order_drafts` nếu thực sự là bản nháp | Phân biệt trạng thái nghiệp vụ với tên “tạm” mơ hồ. |

Tránh đặt tên theo màn hình, chức năng tạm thời hoặc đội phát triển, chẳng hạn `screen_01_table`, khi đối tượng thực ra là một khái niệm dữ liệu bền vững.

### 4.3. Đặt tên bảng liên kết M:N

Với quan hệ M:N giữa sinh viên và lớp mở, có thể dùng tên diễn đạt **sự kiện liên kết**:

~~~text
students
course_offerings
enrollments
~~~

`enrollments` phù hợp hơn tên tổng quát `student_course_map` khi quan hệ còn có thuộc tính **ngày đăng ký, trạng thái, điểm**. Với một bảng liên kết thuần túy không mang dữ liệu riêng, tên ghép hai thực thể như `product_tags` cũng hợp lý.

Tên quan hệ nên phản ánh **ý nghĩa thực tế**. Không mặc định mọi bảng có hai khóa ngoại đều là bảng ánh xạ thuần túy: nó có thể biểu diễn một sự kiện có vòng đời riêng.

### 4.4. Khi nào dùng tên schema?

Trong một cơ sở dữ liệu có nhiều miền nghiệp vụ, có thể nhóm bảng bằng **schema**:

~~~sql
-- Ví dụ minh họa cách nhóm tên theo miền.
CREATE SCHEMA sales;
CREATE SCHEMA inventory;

-- Khi cần, bảng có thể được gọi đầy đủ:
-- sales.sales_orders
-- inventory.stock_movements
~~~

Không nên vừa đặt tên schema `sales` vừa lặp tiền tố `sales_` ở mọi bảng **chỉ vì thói quen**, nếu kết quả thành tên dài, khó đọc. Tuy nhiên, đôi khi bảng có tên đầy đủ `sales.sales_orders` vẫn hợp lý để giữ thuật ngữ nghiệp vụ nhất quán với nhiều hệ thống. Hãy có quy tắc thống nhất giữa các schema.

## 5. Đặt tên cột: diễn đạt thuộc tính, đơn vị và vai trò

### 5.1. Tên cột nên cụ thể khi đọc độc lập

Trong bảng `sales_orders`:

| Tên mơ hồ | Tên gợi ý | Ý nghĩa |
|---|---|---|
| `date` | `ordered_at` | Thời điểm đặt hàng. |
| `date2` | `paid_at` | Thời điểm thanh toán. |
| `amount` | `subtotal_amount` hoặc `total_amount` | Phân biệt tiền trước và sau các bước tính. |
| `code` | `order_number` | Mã đơn hiển thị/tra cứu theo nghiệp vụ. |
| `state` | `status` hoặc `payment_status` | Nêu rõ loại trạng thái cần lưu. |
| `desc` | `description` | Giảm viết tắt khó đoán hoặc dễ lẫn với từ khóa sắp xếp SQL. |

Một cột `status` có thể rõ trong bảng đơn chỉ lưu một quy trình trạng thái. Nhưng nếu bảng đồng thời có trạng thái xử lý đơn và thanh toán, cần tách `order_status` và `payment_status` thay vì dùng một tên chung.

### 5.2. Cột định danh: mã nghiệp vụ khác khóa kỹ thuật

Giả sử sản phẩm có:

~~~text
product_id = 501
sku        = 'KB-001'
name       = 'Bàn phím cơ'
~~~

`product_id` là **định danh nội bộ**, còn `sku` là **mã nghiệp vụ** dùng trong catalog. Chúng không phải một khái niệm dù đều có thể dùng để tra cứu sản phẩm.

Một quy ước dễ kiểm tra là:

- Khóa chính thay thế: `customer_id`, `product_id`, `sales_order_id`.
- Mã nghiệp vụ: `customer_code`, `sku`, `order_number`.
- Khóa ngoại: giữ cùng tên với khóa được tham chiếu, ví dụ `sales_orders.customer_id` trỏ đến `customers.customer_id`.
- Nếu một bảng có **nhiều vai trò tham chiếu cùng bảng**, tên FK cần mô tả vai trò, ví dụ `created_by_user_id` và `approved_by_user_id`.

Một tổ chức khác có thể chọn mọi bảng dùng khóa chính `id`, rồi ở bảng con dùng `customer_id`. Điều đó cũng có thể nhất quán nếu tài liệu quy ước giải thích rõ. Bài học chọn **tên khóa chính mang tên thực thể** để dễ nhận ra khóa khi đọc SQL nhiều bảng và xuất dữ liệu ngoài DBMS.

### 5.3. Hậu tố theo ý nghĩa dữ liệu

Một số hậu tố hữu ích:

| Hậu tố | Gợi ý sử dụng | Ví dụ |
|---|---|---|
| `_id` | Định danh, thường là khóa chính/ngoại. | `customer_id`. |
| `_code` | Mã nghiệp vụ hoặc mã danh mục. | `customer_code`. |
| `_number` | Số chứng từ, số thứ tự hay chuỗi nhận diện theo quy ước. | `order_number`. |
| `_at` | Thời điểm có giờ/phút/giây. | `created_at`, `paid_at`. |
| `_on` | Ngày lịch, không mang thời điểm chi tiết. | `due_on`, `birth_on` nếu nhóm thống nhất. |
| `is_` hoặc `has_` | Thuộc tính boolean. | `is_active`, `has_attachment`. |
| `_amount` | Số tiền theo quy ước đơn vị. | `discount_amount`. |
| `_rate` | Tỷ lệ; cần giải thích cơ sở biểu diễn. | `tax_rate`. |
| `_count` | Số lượng đếm nguyên. | `retry_count`. |

Không áp dụng hậu tố một cách máy móc. `quantity` có thể là `NUMERIC(12,3)`, không phải số đếm nguyên; `price` và `weight_kg` cần đơn vị rõ trong hợp đồng dữ liệu. Với `tax_rate`, phải thống nhất **0.08 nghĩa là 8%** hay **8 nghĩa là 8%**.

### 5.4. Đừng dùng tên để thay thế kiểu và ràng buộc

Tên `positive_quantity` không khiến DBMS tự cấm số âm. Cột cần đúng kiểu và `CHECK` phù hợp:

~~~sql
quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0)
~~~

Tương tự, `unique_email` không tự bảo đảm tính duy nhất. Muốn thực thi quy tắc này cần `UNIQUE` hoặc cơ chế phù hợp với cách chuẩn hóa và phạm vi email.

### 5.5. Hạn chế viết tắt và dùng một thuật ngữ cho một khái niệm

`cust_id`, `client_no` và `customer_id` có thể bị hiểu là cùng hoặc khác khái niệm. Nếu trong nghiệp vụ **customer** và **client** là hai vai trò khác nhau, phải diễn đạt sự khác nhau. Nếu là một, nên chọn một thuật ngữ chuẩn.

Chỉ sử dụng những từ viết tắt **phổ biến và đã được thống nhất**, như `id`, `sku`, `url`, khi không làm mất nghĩa. Những mã nội bộ như `prc_dt`, `cstnm` hoặc `flg` có thể rút ngắn chữ nhưng làm tăng thời gian đọc và rủi ro diễn giải sai.

## 6. Đặt tên khóa chính, khóa ứng viên và khóa ngoại

Các đoạn SQL trong mục 6 **minh họa riêng lẻ cách đặt tên khóa và ràng buộc**. Chúng sử dụng lại một số tên bảng ở mục 8, vì vậy **không chạy nối tiếp toàn bộ ví dụ mục 6 với bộ DDL hoàn chỉnh ở mục 8 trên cùng một schema**. Nếu muốn thực hành trọn vẹn từ đầu, hãy dùng bộ lệnh ở mục 8 trên một schema thử nghiệm sạch.

### 6.1. Khóa chính

Một quy tắc mẫu:

~~~text
Tên cột PK đơn: <ten_thuc_the_so_it>_id
Tên ràng buộc PK: pk_<ten_bang>
~~~

Ví dụ:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code VARCHAR(32) NOT NULL,
    customer_name TEXT NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id)
);
~~~

Trong PostgreSQL, lệnh `PRIMARY KEY` tự bảo đảm giá trị của cột khóa chính **không NULL và duy nhất**. Khóa chính có thể gồm nhiều cột: khi đó tên ràng buộc vẫn có thể là `pk_<ten_bang>`, còn danh sách cột trong câu lệnh mới cho biết cấu trúc khóa.

Tên cột `customer_id` không bắt buộc phải là số tự tăng hoặc UUID; kiểu và cơ chế sinh ID được chọn theo thiết kế. Chỉ đặt hậu tố `_id` khi cột thực sự đại diện cho định danh.

### 6.2. Khóa ứng viên khác và tính duy nhất

Nếu `customer_code` phải duy nhất cho mọi khách trong một hệ thống:

~~~sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_customer_code
UNIQUE (customer_code);
~~~

Tên `uq_customers_customer_code` cho biết **loại ràng buộc**, **bảng** và **phạm vi thuộc tính**. Nó còn giúp tìm đúng ràng buộc trong thông báo lỗi và migration.

Nếu mã khách chỉ duy nhất trong từng tenant, quy tắc phải phản ánh **tổ hợp**:

~~~text
UNIQUE (tenant_id, customer_code)
Tên gợi ý: uq_customers_tenant_customer_code
~~~

Không được rút gọn thành `UNIQUE(customer_code)` chỉ để tên ngắn hơn khi điều đó làm từ chối dữ liệu hợp lệ từ tenant khác.

**Lưu ý về NULL:** trong PostgreSQL mặc định, `UNIQUE` có thể cho phép nhiều giá trị `NULL`. Nếu muốn cột thực sự làm khóa ứng viên bắt buộc, cần kiểm soát `NOT NULL`. Cách xử lý NULL ở `UNIQUE` có thể khác giữa các DBMS.

### 6.3. Khóa ngoại

Một quy tắc mẫu cho **tên cột** và **tên constraint**:

~~~text
Tên cột FK: tên khóa được tham chiếu, hoặc tên có vai trò rõ ràng
Tên ràng buộc FK: fk_<bang_con>_<cot_fk_hoac_vai_tro>
~~~

Ví dụ:

~~~sql
CREATE TABLE sales_orders (
    sales_order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    CONSTRAINT pk_sales_orders PRIMARY KEY (sales_order_id),
    CONSTRAINT uq_sales_orders_order_number UNIQUE (order_number),
    CONSTRAINT fk_sales_orders_customer_id
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
~~~

Cách đọc:

- `sales_orders.customer_id` là khóa ngoại tới `customers.customer_id`.
- `fk_sales_orders_customer_id` xác định ràng buộc tham chiếu tại bảng con.
- `order_number` là mã nghiệp vụ của đơn, không đồng nghĩa với `sales_order_id`.

Trong quan hệ tự tham chiếu:

~~~text
employees.employee_id           (PK)
employees.manager_employee_id   (FK đến employees.employee_id)
~~~

Tên `manager_employee_id` diễn đạt **vai trò quản lý**. Với hai khóa ngoại cùng tham chiếu bảng `users`, có thể dùng `created_by_user_id` và `approved_by_user_id` để tránh nhập nhằng.

### 6.4. Khóa ghép

Giả sử mỗi đơn hàng có nhiều dòng, và `line_no` chỉ duy nhất **trong một đơn**. Khóa chính có thể là:

~~~text
PRIMARY KEY (sales_order_id, line_no)
Tên ràng buộc: pk_sales_order_items
~~~

Không nhất thiết tạo thêm `sales_order_item_id` nếu dòng không cần định danh độc lập ngoài cặp `(sales_order_id, line_no)`. Nếu nghiệp vụ cần tham chiếu từng dòng từ nhiều nơi hoặc cho phép tổ chức lại số dòng, khóa thay thế riêng có thể hữu ích, nhưng nên giữ các quy tắc duy nhất nghiệp vụ phù hợp.

## 7. Đặt tên ràng buộc CHECK, DEFAULT, NOT NULL và chỉ mục

### 7.1. Quy ước tên đối tượng

| Đối tượng | Mẫu gợi ý | Ví dụ |
|---|---|---|
| **PRIMARY KEY** | `pk_<table>` | `pk_sales_orders` |
| **FOREIGN KEY** | `fk_<table>_<role_or_column>` | `fk_sales_orders_customer_id` |
| **UNIQUE** | `uq_<table>_<column_or_rule>` | `uq_products_sku` |
| **CHECK** | `ck_<table>_<business_rule>` | `ck_sales_orders_status` |
| **Index không phải constraint** | `idx_<table>_<columns_or_purpose>` | `idx_sales_orders_customer_id` |
| **NOT NULL** | Thường khai báo ngay tại cột | `status TEXT NOT NULL` |
| **DEFAULT** | Thường khai báo ngay tại cột | `status TEXT DEFAULT 'new'` |

Trong ví dụ PostgreSQL, `NOT NULL` và `DEFAULT` thường không cần một tên constraint độc lập theo mẫu `nn_` hoặc `df_`. Các DBMS khác có thể hỗ trợ hoặc yêu cầu cách quản lý mặc định/constraint khác. **Không cố áp dụng một mẫu cú pháp không tồn tại chỉ để giữ hình thức đồng đều.**

### 7.2. Tên CHECK phải diễn đạt quy tắc thật sự

Ví dụ:

~~~sql
CONSTRAINT ck_sales_order_items_quantity_positive
    CHECK (quantity > 0)
~~~

Tên `quantity_positive` nêu đúng điều kiện. Nếu quy tắc cho phép số lượng bằng 0, nên dùng tên khác như `quantity_nonnegative` với `CHECK (quantity >= 0)`.

Đừng đặt tên `ck_quantity` nếu không rõ kiểm tra **giới hạn trên, giới hạn dưới, độ dài hay quan hệ với cột khác**. Đồng thời, không cần biến cả biểu thức SQL thành một cái tên dài vượt giới hạn.

### 7.3. Tránh chỉ mục trùng lặp với constraint

Trong PostgreSQL, khai báo `PRIMARY KEY` hoặc `UNIQUE` tạo chỉ mục duy nhất cần thiết để thực thi ràng buộc. Vì vậy, với:

~~~sql
CONSTRAINT uq_products_sku UNIQUE (sku)
~~~

thường **không cần** thêm một chỉ mục B-tree đơn cột khác có cùng mục tiêu:

~~~sql
-- Thường dư thừa nếu UNIQUE(sku) đã có:
-- CREATE INDEX idx_products_sku ON products(sku);
~~~

Ngược lại, PostgreSQL **không tự tạo chỉ mục trên cột khóa ngoại ở phía bảng con** chỉ vì khai báo `FOREIGN KEY`. Nếu thường xuyên truy vấn đơn hàng theo khách hoặc xóa/cập nhật khách cần dò các đơn tham chiếu, có thể cân nhắc:

~~~sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders(customer_id);
~~~

Chỉ mục là quyết định **về truy cập và hiệu năng**, không chỉ là quyết định đặt tên. Cần kiểm tra truy vấn thực tế, số lượng bản ghi, độ chọn lọc và chi phí ghi; không tự động thêm chỉ mục cho mọi cột.

### 7.4. Tên constraint cần ổn định nhưng không nên chứa chi tiết tạm thời

Tên `ck_sales_orders_status` phù hợp nếu CHECK kiểm soát các trạng thái hợp lệ. Nếu sau này tập mã trạng thái mở rộng từ `new/paid/cancelled` sang thêm `refunded`, tên constraint vẫn đúng mục tiêu. Một tên như `ck_sales_orders_status_three_values` sẽ trở nên lỗi thời.

Tương tự, tránh tên `fk_sales_orders_temp` hoặc `uq_orders_new_2026` nếu ràng buộc không thực sự là tạm thời hoặc phiên bản năm 2026.

## 8. Ví dụ hoàn chỉnh: bộ quy ước nhất quán cho hệ thống bán hàng

Phần này sử dụng **PostgreSQL**. Quy ước là **tên bảng số nhiều, chữ thường `snake_case`; khóa chính có hậu tố `_id`; khóa ngoại dùng tên cột có ý nghĩa; constraint có tiền tố `pk_`, `fk_`, `uq_`, `ck_`**.

### 8.1. Sơ đồ quan hệ

~~~mermaid
erDiagram
    CUSTOMERS ||--o{ SALES_ORDERS : "dat"
    SALES_ORDERS ||--|{ SALES_ORDER_ITEMS : "gom"
    PRODUCTS ||--o{ SALES_ORDER_ITEMS : "duoc_dat"
    CUSTOMERS {
        bigint customer_id PK
        varchar customer_code UK
        text customer_name
    }
    PRODUCTS {
        bigint product_id PK
        varchar sku UK
        text product_name
        numeric list_price_amount
    }
    SALES_ORDERS {
        bigint sales_order_id PK
        bigint customer_id FK
        varchar order_number UK
        text order_status
        timestamptz ordered_at
    }
    SALES_ORDER_ITEMS {
        bigint sales_order_id PK, FK
        integer line_no PK
        bigint product_id FK
        numeric quantity
        numeric unit_price_amount
    }
~~~

Sơ đồ thể hiện quan hệ nghiệp vụ kỳ vọng **một đơn có ít nhất một dòng** khi hoàn tất. Tuy nhiên, lược đồ SQL dưới đây cho phép **tạm thời tạo đơn chưa có dòng**, vì khóa ngoại từ dòng đơn đến đơn hàng **không tự kiểm tra rằng mọi đơn đều có ít nhất một dòng**. Nếu yêu cầu này phải đúng tại thời điểm chốt đơn, cần logic giao dịch/ràng buộc nghiệp vụ bổ sung.

### 8.2. Định nghĩa bốn bảng

~~~sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_code VARCHAR(32) NOT NULL,
    customer_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers
        PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_customer_code
        UNIQUE (customer_code),
    CONSTRAINT ck_customers_customer_code_not_blank
        CHECK (BTRIM(customer_code) <> ''),
    CONSTRAINT ck_customers_customer_name_not_blank
        CHECK (BTRIM(customer_name) <> '')
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku VARCHAR(40) NOT NULL,
    product_name TEXT NOT NULL,
    list_price_amount NUMERIC(14, 2) NOT NULL,

    CONSTRAINT pk_products
        PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku
        UNIQUE (sku),
    CONSTRAINT ck_products_sku_not_blank
        CHECK (BTRIM(sku) <> ''),
    CONSTRAINT ck_products_product_name_not_blank
        CHECK (BTRIM(product_name) <> ''),
    CONSTRAINT ck_products_list_price_nonnegative
        CHECK (list_price_amount >= 0)
);

CREATE TABLE sales_orders (
    sales_order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_number VARCHAR(32) NOT NULL,
    order_status VARCHAR(16) NOT NULL DEFAULT 'new',
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_sales_orders
        PRIMARY KEY (sales_order_id),
    CONSTRAINT fk_sales_orders_customer_id
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT uq_sales_orders_order_number
        UNIQUE (order_number),
    CONSTRAINT ck_sales_orders_order_number_not_blank
        CHECK (BTRIM(order_number) <> ''),
    CONSTRAINT ck_sales_orders_order_status
        CHECK (order_status IN ('new', 'paid', 'cancelled'))
);

CREATE TABLE sales_order_items (
    sales_order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity NUMERIC(12, 3) NOT NULL,
    unit_price_amount NUMERIC(14, 2) NOT NULL,

    CONSTRAINT pk_sales_order_items
        PRIMARY KEY (sales_order_id, line_no),
    CONSTRAINT fk_sales_order_items_sales_order_id
        FOREIGN KEY (sales_order_id)
        REFERENCES sales_orders(sales_order_id),
    CONSTRAINT fk_sales_order_items_product_id
        FOREIGN KEY (product_id)
        REFERENCES products(product_id),
    CONSTRAINT ck_sales_order_items_line_no_positive
        CHECK (line_no > 0),
    CONSTRAINT ck_sales_order_items_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_sales_order_items_unit_price_nonnegative
        CHECK (unit_price_amount >= 0)
);
~~~

Các tên có chủ đích:

- **`customers`, `products`:** bảng thực thể.
- **`sales_orders`:** đơn hàng, tránh tên quá chung `orders` trong hệ thống có nhiều loại yêu cầu.
- **`sales_order_items`:** dòng chi tiết gắn với một đơn.
- **`sales_order_id`:** khóa chính đơn và khóa ngoại dòng đơn có **cùng tên**.
- **`order_number`:** mã nghiệp vụ có thể dùng cho người dùng hoặc đối tác, được bảo vệ bởi `UNIQUE`.
- **`line_no`:** số thứ tự có ý nghĩa **trong phạm vi một đơn**; không được hiểu là mã toàn hệ thống.
- **`list_price_amount` và `unit_price_amount`:** phân biệt giá niêm yết hiện tại với giá đã áp dụng trên một dòng giao dịch.
- **`order_status`:** phân biệt trạng thái đơn với các trạng thái có thể bổ sung trong tương lai, như `payment_status`.

Giả định của ví dụ là **`customer_code`, `sku` và `order_number` duy nhất trên toàn bộ bảng tương ứng**. Nếu hệ thống hoạt động nhiều tenant/cửa hàng và mã chỉ duy nhất trong mỗi phạm vi, phải thay các ràng buộc `UNIQUE` cho đúng nghiệp vụ, không chỉ đổi tên constraint.

### 8.3. Thêm chỉ mục theo nhu cầu truy cập

~~~sql
CREATE INDEX idx_sales_orders_customer_id
    ON sales_orders(customer_id);

CREATE INDEX idx_sales_order_items_product_id
    ON sales_order_items(product_id);
~~~

Hai chỉ mục trên hỗ trợ các đường truy cập thường gặp từ khách đến đơn và từ sản phẩm đến dòng đơn. Chúng **không** thay thế hai khóa ngoại tương ứng. Việc có cần cả hai hay không phải được đánh giá với dữ liệu, kế hoạch truy vấn và khối lượng ghi thực tế.

Chỉ mục theo `sales_order_items.sales_order_id` có thể đã được hỗ trợ bởi chỉ mục khóa chính ghép `(sales_order_id, line_no)` trong PostgreSQL, vì cột `sales_order_id` nằm ở đầu khóa. Không nên thêm chỉ mục trùng mục đích mà chưa phân tích.

### 8.4. Tạo dữ liệu và truy vấn JOIN

~~~sql
INSERT INTO customers (customer_code, customer_name)
VALUES ('C-001', 'Nguyễn An');

INSERT INTO products (sku, product_name, list_price_amount)
VALUES ('KB-001', 'Bàn phím', 150000.00);

-- Chọn customer_id thông qua mã nghiệp vụ duy nhất.
INSERT INTO sales_orders (customer_id, order_number)
SELECT c.customer_id, 'SO-2026-0001'
FROM customers AS c
WHERE c.customer_code = 'C-001';

-- Chọn ID đơn và sản phẩm thông qua mã nghiệp vụ.
INSERT INTO sales_order_items
    (sales_order_id, line_no, product_id, quantity, unit_price_amount)
SELECT o.sales_order_id, 1, p.product_id, 2, 150000.00
FROM sales_orders AS o
CROSS JOIN products AS p
WHERE o.order_number = 'SO-2026-0001'
  AND p.sku = 'KB-001';

SELECT
    o.order_number,
    c.customer_name,
    i.line_no,
    p.sku,
    i.quantity,
    i.unit_price_amount,
    i.quantity * i.unit_price_amount AS line_total_amount
FROM sales_orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN sales_order_items AS i
  ON i.sales_order_id = o.sales_order_id
JOIN products AS p
  ON p.product_id = i.product_id
ORDER BY o.order_number, i.line_no;
~~~

Các điều kiện JOIN gần như đọc được từ tên cột vì bên chứa khóa ngoại và bên chứa khóa chính dùng tên giống nhau. Truy vấn minh họa trả về một dòng có `quantity = 2`, `unit_price_amount = 150000.00` và `line_total_amount = 300000.00`.

**Lưu ý về giao dịch:** trong ứng dụng thật, tạo đơn và các dòng đơn cần được phối hợp trong một giao dịch phù hợp để tránh tình huống đơn đã tạo nhưng dòng đơn bị lỗi. Đoạn SQL minh họa từng thao tác; không tự giải quyết mọi ràng buộc nghiệp vụ như tổng tiền, trạng thái và đối soát.

## 9. Đặt tên nhất quán giúp tránh nhầm trong SQL nhưng không thay thế thiết kế

### 9.1. Một tên giống nhau không bảo đảm tham chiếu đúng

Nếu bảng `sales_orders` có cột `customer_id` trùng tên với `customers.customer_id`, nhưng thiếu `FOREIGN KEY`, DBMS vẫn có thể chấp nhận một đơn tham chiếu khách không tồn tại.

Tương tự, việc có tên `order_number` không cấm hai đơn trùng mã nếu thiếu `UNIQUE`. **Naming convention là lớp diễn đạt; constraint mới là lớp thực thi toàn vẹn.**

### 9.2. Tránh chọn tên bằng cách đoán kiểu dữ liệu

Không nên đặt mọi cột kiểu số nguyên là `*_id`. Ví dụ:

| Cột | Kiểu minh họa | Vai trò |
|---|---|---|
| `product_id` | `BIGINT` | Định danh sản phẩm. |
| `retry_count` | `INTEGER` | Bộ đếm số lần thử. |
| `line_no` | `INTEGER` | Thứ tự dòng trong chứng từ. |
| `quantity` | `NUMERIC(12,3)` | Số lượng, có thể có phần thập phân. |
| `unit_price_amount` | `NUMERIC(14,2)` | Số tiền theo đơn vị và chính sách làm tròn. |

Tên phản ánh **ngữ nghĩa**, còn kiểu phản ánh **cách biểu diễn và phạm vi giá trị**. Hai quyết định bổ sung cho nhau.

### 9.3. Có nên lặp tên bảng trong mọi cột?

Một hệ thống có thể viết `customers.customer_name` thay vì `customers.name` để cột vẫn rõ khi được xuất ra CSV hoặc truy vấn nhiều bảng. Hệ khác có thể dùng `name` trong bảng và đặt bí danh khi SELECT:

~~~sql
SELECT c.customer_name AS customer_name,
       p.product_name AS product_name
FROM customers AS c
CROSS JOIN products AS p;
~~~

Không có quy tắc tuyệt đối rằng mọi thuộc tính phải mang tiền tố tên bảng. Với các khái niệm dễ nhầm như `status`, `code`, `date` hoặc `name`, ưu tiên tên đủ rõ trong phạm vi sử dụng. Đồng thời tránh những tên lặp dài dòng như `sales_orders.sales_orders_order_status`.

### 9.4. Các cột mang cùng tên phải có cùng nghĩa

Nếu `created_at` được định nghĩa là thời điểm tạo bản ghi trong một bảng nhưng là thời điểm giao dịch thực tế trong bảng khác, hai tên giống nhau dễ gây hiểu nhầm. Có thể dùng:

~~~text
created_at   -- thời điểm hệ thống ghi nhận bản ghi
occurred_at  -- thời điểm sự kiện nghiệp vụ thực sự xảy ra
paid_at      -- thời điểm thanh toán
~~~

Đặc biệt với kho dữ liệu và tích hợp, cần ghi rõ **múi giờ, đơn vị, độ chính xác, quy tắc NULL và ý nghĩa của từng timestamp**. Tên tốt là điểm bắt đầu, không thay thế hợp đồng dữ liệu.

## 10. Đổi tên đối tượng khi hệ thống đã có dữ liệu

Đổi tên bảng hoặc cột không đơn giản như sửa một biến trong mã nguồn. Tên SQL có thể đã được dùng bởi:

- Truy vấn viết tay trong ứng dụng hoặc dịch vụ khác.
- ORM và các câu lệnh migration.
- View, stored procedure, trigger, job định kỳ.
- Dashboard, ETL/ELT, báo cáo và công cụ BI.
- API hoặc định dạng xuất dữ liệu nếu tên cột được đưa ra bên ngoài.
- Bộ kiểm thử, quyền truy cập và tài liệu vận hành.

### 10.1. Ví dụ đổi tên cột bằng PostgreSQL

Giả sử một bảng cũ có tên cột `cust_no` nhưng cột đó **thực chất là khóa ngoại** đến `customers.customer_id`. Nếu muốn chuẩn hóa thành `customer_id`:

~~~sql
-- Chỉ minh họa migration khi bảng cũ thật sự có cột cust_no.
ALTER TABLE legacy_orders
RENAME COLUMN cust_no TO customer_id;
~~~

Lệnh trên đổi tên cột trong PostgreSQL, **không chứng minh** rằng dữ liệu đang có thực sự là ID khách hàng. Nếu `cust_no` đang lưu **mã nghiệp vụ dạng chuỗi**, đổi tên thành `customer_id` là **sai nghĩa**; cần lập bản đồ mã khách sang ID thực và chuyển đổi dữ liệu đúng.

Trong PostgreSQL, đổi tên một cột có thể được DBMS phản ánh trong các đối tượng phụ thuộc mà DBMS quản lý, nhưng **không tự sửa toàn bộ mã ứng dụng, truy vấn ở hệ thống ngoài hoặc hợp đồng API**. Cần kiểm thử những phụ thuộc này.

### 10.2. Đổi tên constraint và chỉ mục

PostgreSQL hỗ trợ các thao tác đổi tên, chẳng hạn:

~~~sql
-- Ví dụ có thể chạy sau khi tạo bảng sales_orders ở mục 8.
ALTER TABLE sales_orders
RENAME CONSTRAINT uq_sales_orders_order_number
TO uq_sales_orders_public_order_number;

-- Đổi lại nếu muốn tiếp tục theo quy ước ban đầu.
ALTER TABLE sales_orders
RENAME CONSTRAINT uq_sales_orders_public_order_number
TO uq_sales_orders_order_number;
~~~

Đây là **đổi tên constraint**, không thay đổi cột hoặc biểu thức ràng buộc duy nhất. Đối với chỉ mục do constraint quản lý, PostgreSQL xử lý sự liên kết của đối tượng tương ứng; vẫn cần kiểm tra tài liệu và hành vi trên phiên bản DBMS đang dùng.

Không nên đổi tên hàng loạt chỉ để thỏa quy ước mới nếu lợi ích không bù được chi phí tích hợp và khả năng phát sinh lỗi. Với hệ cũ, có thể **giữ nguyên các tên đã công khai**, áp dụng tiêu chuẩn mới cho đối tượng mới và lập kế hoạch nâng cấp có kiểm soát.

### 10.3. Một quy trình migration an toàn

1. **Xác định sự thay đổi mang tính tên gọi hay ý nghĩa.** `cust_no` có thực sự là `customer_id` không, hay là mã khách?
2. **Liệt kê phụ thuộc:** SQL, ORM, view, ETL, API, dashboard, truy vấn người dùng.
3. **Đặt quy ước tên đích:** kiểm tra dài/ngắn, va chạm, từ khóa và tên constraint.
4. **Chuẩn bị thay đổi tương thích:** cân nhắc view hoặc ánh xạ tạm thời nếu các bên tiêu thụ chưa thể nâng cấp đồng loạt.
5. **Kiểm thử dữ liệu và ràng buộc:** số dòng, khóa chính/ngoại, tính duy nhất, kết quả JOIN và truy vấn quan trọng.
6. **Triển khai có phương án khôi phục:** đánh giá thời điểm khóa schema, phạm vi lỗi và kế hoạch chuyển đổi từng thành phần.
7. **Cập nhật tài liệu và kiểm tra liên tục:** tránh để tên mới trong SQL nhưng tên cũ trong API, báo cáo hoặc tài liệu.

**Không nhầm lẫn giữa đổi tên và sửa dữ liệu.** Nếu tên mới thể hiện một ngữ nghĩa khác, việc cần làm có thể là thiết kế thêm cột, ánh xạ, di trú và xác minh, chứ không phải chỉ `RENAME COLUMN`.

## 11. Quy ước tên trong nhóm phát triển và môi trường nhiều công cụ

### 11.1. Một bộ quy ước cần được viết thành tài liệu ngắn

Một tài liệu quy ước hữu ích nên trả lời được:

| Câu hỏi | Quy ước minh họa của bài |
|---|---|
| Bảng số ít hay số nhiều? | **Số nhiều**: `customers`, `sales_orders`. |
| Chữ hoa hay chữ thường? | **Chữ thường** `snake_case`. |
| Định danh kỹ thuật đặt tên thế nào? | `<entity>_id`, ví dụ `product_id`. |
| FK có tên thế nào? | Theo tên khóa tham chiếu, thêm vai trò khi cần. |
| Mã nghiệp vụ đặt tên thế nào? | `customer_code`, `order_number`, `sku` theo ngữ nghĩa. |
| Khóa và ràng buộc đặt tên thế nào? | `pk_`, `fk_`, `uq_`, `ck_` + tên rõ nghĩa. |
| Chỉ mục đặt tên thế nào? | `idx_` + bảng + cột/mục đích. |
| Có dùng tên trích dẫn không? | Tránh khi không cần. |
| Ai phê duyệt tên mới? | Review thiết kế cùng người hiểu nghiệp vụ và người vận hành. |
| Khi nào được đổi tên cũ? | Khi có đánh giá phụ thuộc và migration phù hợp. |

Lưu quy ước như một phần của chuẩn thiết kế dự án, để code review và thay đổi schema dựa trên cùng tiêu chí thay vì sở thích cá nhân.

### 11.2. ORM và API không nhất thiết phải dùng tên giống hệt SQL

Một ứng dụng có thể dùng thuộc tính ngôn ngữ lập trình `customerId` nhưng ánh xạ tới cột SQL `customer_id`. Sự khác biệt về phong cách ngôn ngữ là bình thường nếu ánh xạ **rõ ràng và ổn định**.

Ví dụ quy ước ở ba tầng:

~~~text
SQL column:    customer_id
Application:   customerId
API field:     customerId
~~~

Hoặc một API công khai có thể dùng tên khác theo hợp đồng phiên bản. Vấn đề không phải bắt mọi tầng dùng `snake_case`, mà là bảo đảm **cùng một khái niệm được ánh xạ đúng**, và thay đổi ở DBMS không làm hỏng các tầng khác.

Với các cột như `is_active` hay `created_at`, chú ý khả năng ORM tự suy diễn tên, tự thêm số nhiều hoặc đổi quy tắc ánh xạ. Nên kiểm tra câu SQL thực tế và cấu hình migration thay vì đoán theo tên thuộc tính trong mã.

### 11.3. Khi hệ thống sử dụng nhiều ngôn ngữ tự nhiên

Tên kỹ thuật trong DBMS có thể dùng tiếng Anh, trong khi tiêu đề giao diện và tài liệu học sử dụng tiếng Việt. Ví dụ:

| Thuật ngữ nghiệp vụ tiếng Việt | Tên kỹ thuật |
|---|---|
| Khách hàng | `customers` |
| Mã khách hàng | `customer_code` |
| Đơn hàng | `sales_orders` |
| Dòng đơn hàng | `sales_order_items` |
| Thời điểm đặt hàng | `ordered_at` |
| Tiền đơn giá khi đặt mua | `unit_price_amount` |

Nên duy trì một bảng thuật ngữ để tránh việc cùng “khách hàng” lúc gọi `customers`, lúc gọi `clients`, lúc gọi `buyers` mà không có lý do nghiệp vụ. Tuy nhiên, nếu “người mua” và “khách hàng hợp đồng” thực sự là hai vai trò khác nhau, phải phân biệt chúng trong mô hình.

## 12. Những lỗi đặt tên thường gặp

| Lỗi | Vấn đề gây ra | Cách cải thiện |
|---|---|---|
| Trộn `CamelCase`, `UPPER_CASE` và `snake_case` không theo quy ước | Khó nhớ, dễ trích dẫn sai. | Thống nhất phong cách định danh. |
| Trộn bảng số ít và số nhiều tùy ý | Khó dự đoán tên bảng. | Chọn một phong cách cho các bảng mới. |
| Đặt `id` cho mọi FK mà không chỉ rõ nguồn | JOIN khó đọc, dễ nhầm vai trò. | Dùng `customer_id`, `product_id` hoặc hậu tố vai trò. |
| Đặt `customer_id` cho một mã nghiệp vụ dạng chuỗi | Người đọc tưởng đây là khóa kỹ thuật. | Dùng `customer_code` nếu đó thực sự là mã nghiệp vụ. |
| Dùng `date`, `amount`, `status` cho nhiều ý nghĩa khác nhau trong cùng bảng | Dễ tính toán và lọc sai. | Chọn tên theo ngữ cảnh: `paid_at`, `total_amount`, `payment_status`. |
| Dùng tiền tố `tbl_`/`col_` ở nơi không có giá trị | Tăng độ dài mà không bổ sung ý nghĩa. | Chỉ dùng nếu có lý do rõ và nhất quán. |
| Đặt CHECK tên `ck_1` | Không biết quy tắc khi đọc lỗi. | `ck_sales_order_items_quantity_positive`. |
| Tạo chỉ mục có tên `idx1`, `idx2` | Khó quản lý migration và vận hành. | `idx_sales_orders_customer_id`. |
| Thêm chỉ mục trùng khóa UNIQUE chỉ để có tên riêng | Tăng chi phí ghi và lưu trữ không cần thiết. | Kiểm tra các chỉ mục DBMS đã tạo. |
| Đổi tên cột mà không kiểm tra ứng dụng, API, BI | Làm hỏng truy vấn ngoài DBMS. | Lập danh sách phụ thuộc và triển khai migration có kiểm thử. |
| Lặp thông tin tạm thời như năm, sprint trong tên bảng gốc | Tên sớm lỗi thời khi nghiệp vụ phát triển. | Dùng tên thực thể ổn định, đặt tên bản lưu/version nếu thật sự cần. |
| Dùng một từ viết tắt theo nhiều nghĩa | Giảm khả năng hiểu và tạo lỗi tích hợp. | Dùng từ đầy đủ hoặc glossary nhất quán. |

## 13. Danh sách kiểm tra khi review tên bảng, cột và ràng buộc

Trước khi chấp nhận một migration hoặc lược đồ mới, hãy đối chiếu các câu hỏi:

1. **Tên bảng có mô tả đúng thực thể hoặc sự kiện** không? Có trùng/nhầm với một thực thể khác?
2. Bảng theo đúng **số ít/số nhiều và định dạng ký tự** mà dự án đã chọn chưa?
3. Tên cột thể hiện **một thuộc tính và vai trò rõ ràng** chưa? Đơn vị của tiền, trọng lượng, tỷ lệ, thời gian có được xác định không?
4. Cột định danh kỹ thuật và **mã nghiệp vụ** có được đặt tên khác nhau đúng bản chất không?
5. Khóa ngoại có dùng tên nhất quán với bảng được tham chiếu, hoặc thể hiện rõ **vai trò** khi có nhiều FK đến một bảng không?
6. Mỗi bảng có **PRIMARY KEY** phù hợp; các mã nghiệp vụ cần duy nhất đã có **UNIQUE** theo đúng phạm vi chưa?
7. Có khai báo **NOT NULL, CHECK và FOREIGN KEY** để thực thi điều mà tên cột gợi ra không?
8. Tên constraint và index có **rõ mục đích, không trùng**, đủ ngắn theo giới hạn DBMS và dễ tìm trong thông báo lỗi không?
9. Có chỉ mục nào được tạo **trùng với chỉ mục do PK/UNIQUE đã tạo** không?
10. Tên mới có xung đột từ khóa, chữ hoa/thường, quy tắc trích dẫn hoặc hệ quản trị mục tiêu không?
11. Nếu đây là đổi tên cũ: có kiểm kê truy vấn, ORM, API, view, dashboard và các hệ thống đồng bộ chưa?
12. Tài liệu và từ điển dữ liệu đã mô tả **ý nghĩa, đơn vị, NULL, mặc định và quy tắc duy nhất** của các cột quan trọng chưa?

Một bộ quy ước có giá trị khi nó có thể được **áp dụng tự động ở mức có thể** và được con người kiểm tra **về ý nghĩa nghiệp vụ**. Linter có thể phát hiện tên sai phong cách, nhưng khó tự biết `customer_no` là mã nghiệp vụ hay ID kỹ thuật nếu thiếu ngữ cảnh.

## 14. Bài tập tự đánh giá

### Bài 1. Chuẩn hóa tên bảng

Một hệ thống có bốn bảng `Customer`, `tblProduct`, `ORDER_DATA`, `orderDetail`. Theo quy ước trong bài, hãy đề xuất các tên mới.

**Gợi ý đáp án:** `customers`, `products`, `sales_orders`, `sales_order_items` nếu đúng ý nghĩa nghiệp vụ. Cần xác minh `orderDetail` thực sự là dòng đơn hàng, không phải bảng lưu nhật ký trạng thái hoặc bảng tệp đính kèm.

### Bài 2. Phân biệt ID và mã nghiệp vụ

Bảng `products` có hai cột: một số nguyên sinh tự động và chuỗi `KB-001` do nhân viên kho nhập. Hãy đặt tên và đề xuất ràng buộc.

**Đáp án:** `product_id` cho số nguyên kỹ thuật với `PRIMARY KEY`; `sku` (nếu đúng là SKU) cho mã nghiệp vụ với `UNIQUE` và `NOT NULL` theo phạm vi cấp mã. Kiểm tra chuỗi rỗng nếu nghiệp vụ cấm.

### Bài 3. Chọn tên khóa ngoại

Bảng `approval_requests` có hai tham chiếu đến `users.user_id`: người tạo yêu cầu và người duyệt. Hai cột nên đặt tên thế nào?

**Đáp án gợi ý:** `created_by_user_id` và `approved_by_user_id`. Việc cột người duyệt có thể NULL trước khi duyệt là quyết định nghiệp vụ cần ghi rõ; tên cột không tự đưa ra ràng buộc.

### Bài 4. Đặt tên constraint

Với bảng `sales_order_items`, viết tên và biểu thức cho một ràng buộc yêu cầu số lượng phải lớn hơn 0.

**Đáp án:**

~~~sql
CONSTRAINT ck_sales_order_items_quantity_positive
    CHECK (quantity > 0)
~~~

Nếu số lượng bắt buộc có, còn cần `NOT NULL`.

### Bài 5. UNIQUE theo phạm vi

Trong hệ thống nhiều chi nhánh, hai chi nhánh có thể dùng cùng SKU nhưng SKU không được lặp **trong một chi nhánh**. Nên đặt constraint nào?

**Gợi ý:** nếu bảng có `branch_id` và `sku` thì `UNIQUE (branch_id, sku)`, tên chẳng hạn `uq_products_branch_sku`. Cần có quy tắc bắt buộc và khóa ngoại phù hợp cho `branch_id`. `UNIQUE(sku)` toàn bảng sẽ quá chặt.

### Bài 6. Tên tốt có bảo đảm dữ liệu đúng?

Một bảng có `customer_id BIGINT NOT NULL` và `order_number TEXT NOT NULL`, nhưng không có FK hay UNIQUE. Những sai sót nào vẫn có thể xảy ra?

**Đáp án:** `customer_id` có thể trỏ tới khách không tồn tại; `order_number` có thể trùng nếu nghiệp vụ yêu cầu duy nhất. Cần `FOREIGN KEY` và `UNIQUE` tương ứng. Tên cột chỉ giúp người đọc hiểu ý định.

### Bài 7. Di trú tên cột

Một bảng cũ có `customer_no TEXT` lưu mã nghiệp vụ như `C-001`. Có nên chạy `ALTER TABLE ... RENAME COLUMN customer_no TO customer_id` không?

**Đáp án:** không nên chỉ đổi tên như vậy. Dữ liệu vẫn là mã nghiệp vụ, chưa trở thành khóa kỹ thuật. Nên dùng `customer_code` hoặc lập quy trình ánh xạ mã sang `customers.customer_id` nếu thiết kế đòi hỏi khóa ngoại.

### Bài 8. Chỉ mục trùng

Vì sao `CREATE INDEX idx_products_sku ON products(sku)` có thể dư thừa khi bảng đã có `UNIQUE(sku)` trong PostgreSQL?

**Đáp án:** PostgreSQL tạo chỉ mục duy nhất để hỗ trợ UNIQUE. Chỉ mục B-tree đơn cột cùng mục tiêu thường không bổ sung lợi ích tương xứng với chi phí. Cần xem chỉ mục hiện có và kế hoạch truy vấn.

### Bài 9. Chọn tên thời gian

Một bản ghi thanh toán có thời gian hệ thống nhận sự kiện và thời gian thực tế bên cung cấp ghi nhận giao dịch. Có nên gọi cả hai là `created_at` không?

**Gợi ý:** nên phân biệt các khái niệm, ví dụ `received_at` và `occurred_at` hoặc các tên cụ thể hơn, đồng thời quy định múi giờ, nguồn đồng hồ và cách xử lý khi thời gian bị thiếu hoặc sai lệch.

### Bài 10. Đánh giá quy ước của nhóm

Một nhóm chọn bảng số ít, `PascalCase` và khóa chính tên `Id` trong toàn bộ dự án, có tài liệu ánh xạ và công cụ kiểm tra. Có thể kết luận nhóm này thiết kế sai chỉ vì khác mẫu của bài học không?

**Đáp án:** không. Đó có thể là một quy ước nhất quán. Cần đánh giá khả năng đọc, tương thích DBMS, xử lý tên trích dẫn, công cụ, migration và mức độ thực thi toàn nhóm; không nên đồng nhất một phong cách ưa thích với yêu cầu của mô hình quan hệ.

## 15. Ghi nhớ

1. **Tên bảng và cột phải phản ánh ý nghĩa dữ liệu**, không chỉ phản ánh kiểu kỹ thuật hoặc thói quen viết SQL.
2. Chọn một phong cách nhất quán về **số ít/số nhiều, chữ hoa/chữ thường, từ viết tắt và cấu trúc tên**; ví dụ bài này dùng chữ thường `snake_case` và bảng số nhiều.
3. Phân biệt rõ **khóa kỹ thuật** `product_id` với **mã nghiệp vụ** `sku`, `order_number`; khóa ngoại nên nêu đúng đối tượng hoặc vai trò tham chiếu.
4. Đặt tên ràng buộc và chỉ mục dễ hiểu: **`pk_`, `fk_`, `uq_`, `ck_`, `idx_`** là các tiền tố gợi ý, không phải từ khóa bắt buộc của SQL.
5. **Tên tốt không tự bảo đảm tính toàn vẹn**. Vẫn cần kiểu dữ liệu, `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` và cơ chế giao dịch phù hợp.
6. **Đổi tên trong DBMS là một thay đổi hợp đồng dữ liệu**: kiểm tra mọi phụ thuộc từ SQL, ứng dụng, ORM, API đến báo cáo và hệ thống tích hợp.
