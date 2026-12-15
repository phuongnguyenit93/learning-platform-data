# Gộp nhiều giá trị hoặc danh sách định danh vào một cột

> **Chương:** Lỗi thiết kế thường gặp  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành kho dữ liệu.  
> **Hệ quản trị minh họa:** PostgreSQL.

Một bảng có thể trông gọn khi lưu danh sách sản phẩm trong một cột như `'P-101,P-205,P-310'`, lưu nhiều số điện thoại trong `phone_numbers` bằng dấu chấm phẩy, hoặc lưu danh sách ID dưới dạng chuỗi JSON. Cách làm này thường xuất hiện khi ứng dụng nhận một mảng từ giao diện rồi nối các phần tử thành chuỗi để lưu vào database.

Vấn đề bắt đầu khi mỗi phần tử trong danh sách cần được tìm kiếm, cập nhật, kiểm tra hợp lệ, liên kết với bảng khác hoặc thống kê độc lập. Database chỉ nhìn thấy một giá trị của cột; nó không tự hiểu mỗi mã trong chuỗi là một quan hệ riêng. Khóa ngoại, UNIQUE, CHECK và index thông thường cũng không thể bảo vệ từng phần tử như khi mỗi phần tử là một hàng.

Bài học phân tích lỗi thiết kế này, chỉ ra khi nào cần bảng con một-nhiều hoặc bảng liên kết nhiều-nhiều, cách dùng khóa và ràng buộc để bảo vệ dữ liệu, cách chuyển dữ liệu cũ an toàn, và những trường hợp array/JSONB vẫn phù hợp khi danh sách thực sự là một phần của tài liệu tổng hợp.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện cột chứa nhiều giá trị hoặc danh sách định danh được mã hóa thành chuỗi.
2. Giải thích các vấn đề về tìm kiếm, cập nhật, kiểm tra hợp lệ và toàn vẹn tham chiếu.
3. Phân biệt một giá trị phức hợp với một thuộc tính có nhiều giá trị độc lập.
4. Phân tích quan hệ một-nhiều và nhiều-nhiều để chọn cấu trúc bảng phù hợp.
5. Thiết kế bảng con và bảng liên kết có primary key, foreign key, UNIQUE và CHECK.
6. Hiểu vì sao nhiều cột lặp như `phone1`, `phone2`, `phone3` cũng là dấu hiệu thiết kế yếu.
7. Viết truy vấn JOIN, EXISTS, GROUP BY và aggregate trên dữ liệu đã chuẩn hóa.
8. Chọn index cho bảng con và bảng liên kết.
9. Phân biệt danh sách trong giao diện với cách lưu trữ trong database.
10. Biết khi nào array hoặc JSONB là lựa chọn phù hợp và các giới hạn của chúng.
11. Lập kế hoạch chuyển dữ liệu từ chuỗi phân tách sang bảng quan hệ.
12. Tránh mất dữ liệu, trùng dữ liệu và lỗi đồng thời khi migration.
13. Đánh giá denormalization khi có bằng chứng hiệu năng.
14. Xây dựng checklist rà soát thiết kế trước khi đưa schema vào production.

## 2. Nhận diện anti-pattern: nhiều phần tử trong một ô

Giả sử một hệ thống bán hàng lưu danh sách mã sản phẩm trên đơn hàng:

~~~sql
CREATE TABLE legacy_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    product_codes TEXT NOT NULL
);
~~~

Dữ liệu:

| order_id | customer_id | product_codes |
|---:|---:|---|
| 1001 | 42 | P-101,P-205,P-310 |
| 1002 | 43 | P-205,P-410 |
| 1003 | 44 | P-101 |

Mỗi ô product_codes chứa nhiều mã. Một hàng legacy_orders vì thế đang đại diện đồng thời cho đơn hàng và một tập các quan hệ đơn hàng-sản phẩm.

Nếu mã sản phẩm có bảng products, database không thể khai báo một foreign key thông thường từ từng mã nằm bên trong chuỗi sang products.product_code. Nó cũng không thể áp dụng UNIQUE hoặc CHECK riêng cho từng phần tử theo cách tự nhiên.

### 2.1. Những biến thể thường gặp

- Danh sách ID phân tách bằng dấu phẩy, dấu chấm phẩy hoặc dấu gạch đứng.
- Nhiều email hoặc số điện thoại nối trong một cột TEXT.
- Danh sách vai trò như `'admin,editor,viewer'`.
- Chuỗi JSON lưu ID của các hàng khác nhưng không có quan hệ khóa ngoại.
- Một cột items chứa chuỗi mã hàng và số lượng ghép bằng ký tự đặc biệt.
- Các cột lặp phone1, phone2, phone3 để giới hạn số phần tử.

Tên cột hoặc định dạng khác nhau, nhưng điểm chung là nhiều thực thể/giá trị độc lập bị ép vào một thuộc tính.

### 2.2. Không phải mọi chuỗi có dấu phân cách đều sai

Một chuỗi văn bản như địa chỉ hiển thị, mô tả hoặc nội dung ghi chú có thể chứa dấu phẩy mà vẫn là một giá trị văn bản duy nhất. Lỗi thiết kế nằm ở việc ứng dụng cần coi các phần trong chuỗi là các thành viên riêng biệt, có vòng đời và quy tắc toàn vẹn riêng, nhưng database chỉ lưu một chuỗi không cấu trúc.

## 3. Vì sao cách lưu danh sách gây khó khăn?

### 3.1. Tìm kiếm không chính xác

Tìm mã P-10 bằng:

~~~sql
SELECT *
FROM legacy_orders
WHERE product_codes LIKE '%P-10%';
~~~

có thể khớp cả P-101, P-100 hoặc chuỗi khác có chứa đoạn ký tự đó. Thêm dấu phân cách vào điều kiện LIKE cũng dễ sai khi có khoảng trắng, ký tự escape, dữ liệu rỗng hoặc quy tắc chuẩn hóa không đồng nhất.

### 3.2. Cập nhật phải phân tích và ghép chuỗi

Muốn xóa P-205 khỏi một đơn hàng, ứng dụng phải đọc chuỗi, tách phần tử, loại mã, xử lý trùng rồi nối lại. Hai request cùng cập nhật một danh sách có thể ghi đè thay đổi của nhau nếu không có cơ chế concurrency phù hợp.

### 3.3. Không có toàn vẹn tham chiếu cho từng mã

Nếu P-999 không tồn tại trong bảng sản phẩm, database vẫn có thể chấp nhận chuỗi chứa mã đó. Khi sản phẩm bị xóa hoặc đổi mã, không có foreign key để phát hiện và xử lý quan hệ bị ảnh hưởng.

### 3.4. Khó ngăn phần tử trùng

Chuỗi P-101,P-101,P-205 có thể là lỗi nhập liệu, hoặc có ý nghĩa số lượng hai sản phẩm. Nếu không có mô hình rõ ràng, database không thể áp dụng quy tắc UNIQUE hoặc quantity cho từng phần tử.

### 3.5. Khó thống kê và phân tích

Các câu hỏi như “mỗi sản phẩm xuất hiện trong bao nhiêu đơn hàng?”, “tổng số lượng theo sản phẩm?” hoặc “khách hàng nào đã mua sản phẩm này?” đòi hỏi tách chuỗi, chuyển kiểu và xử lý dữ liệu lặp. Truy vấn phức tạp, khó tối ưu và dễ sai.

### 3.6. Khó kiểm soát quyền và lịch sử

Nếu mỗi phần tử cần được phân quyền, audit hoặc cập nhật độc lập, một cột chứa cả danh sách không tạo được ranh giới thao tác rõ ràng. Khó biết phần tử nào thay đổi và ai thay đổi phần tử đó.

## 4. So sánh các cách lưu trữ

| Thiết kế | Tìm kiếm phần tử | Foreign key cho từng phần tử | Cập nhật độc lập | Thống kê/JOIN |
|---|---|---|---|---|
| Chuỗi phân tách | Khó và dễ khớp nhầm | Không có trực tiếp | Phải tách/ghép chuỗi | Phức tạp |
| Các cột lặp | Phải kiểm tra nhiều cột | Có thể khai báo FK từng cột nhưng cồng kềnh | Khó mở rộng | Nhiều nhánh UNION/OR |
| Array | Có toán tử và GIN index | Không có FK thông thường cho từng phần tử | Cập nhật array, không độc lập như hàng | Có thể unnest, JOIN phức tạp hơn |
| JSONB | Có toán tử và GIN index | Không có FK thông thường cho từng ID bên trong | Cập nhật path/JSON | Có thể khai thác nhưng cần xử lý cấu trúc |
| Bảng con/bảng liên kết | Tự nhiên qua JOIN/EXISTS | Có | Có | Tự nhiên và dễ ràng buộc |

Không phải mọi array/JSONB đều là anti-pattern. Quyết định phụ thuộc vào việc từng phần tử có phải đối tượng quan hệ độc lập hay chỉ là một phần trong tài liệu tổng hợp.

## 5. Phân biệt giá trị phức hợp và thuộc tính đa trị

Cần xác định đúng bản chất dữ liệu trước khi tách bảng.

### 5.1. Giá trị phức hợp

Một địa chỉ có thể gồm số nhà, đường, phường, thành phố và mã bưu chính. Những thành phần này mô tả cùng một địa chỉ. Có thể lưu chúng trong các cột riêng để tìm kiếm/lọc, hoặc trong một kiểu dữ liệu/tài liệu có cấu trúc nếu ứng dụng xử lý như một đơn vị.

Một giá trị phức hợp không tự động là danh sách nhiều thực thể.

### 5.2. Thuộc tính đa trị

Một khách hàng có thể có nhiều số điện thoại. Mỗi số có thể có loại, trạng thái xác minh, thời điểm bắt đầu và kết thúc sử dụng. Đây là nhiều giá trị cùng thuộc về một khách hàng và có thể cần quản lý độc lập.

Mô hình phù hợp thường là bảng customer_phones, mỗi số điện thoại là một hàng.

### 5.3. Câu hỏi để phân biệt

Hãy hỏi:

- Mỗi phần tử có thể có thuộc tính riêng không?
- Có cần xác thực từng phần tử không?
- Có cần tham chiếu tới một hàng ở bảng khác không?
- Có thể thêm/xóa/sửa một phần tử mà không thay đổi các phần tử còn lại không?
- Có cần tìm, đếm, phân quyền hoặc lưu lịch sử từng phần tử không?

Nếu nhiều câu trả lời là có, hãy xem xét mô hình một hàng cho mỗi phần tử.

## 6. Vì sao các cột phone1, phone2, phone3 cũng không tốt?

Một cách tránh chuỗi danh sách là tạo các cột cố định:

~~~sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    phone1 TEXT,
    phone2 TEXT,
    phone3 TEXT
);
~~~

Thiết kế này vẫn có vấn đề:

- Giới hạn số điện thoại tùy ý; thêm số thứ tư cần đổi schema.
- Không thể tạo một ràng buộc đơn giản bảo đảm tất cả cột không trùng.
- Truy vấn số điện thoại cần viết điều kiện trên nhiều cột.
- Mỗi số khó có metadata riêng như loại, trạng thái xác minh hoặc ngày hết hạn.
- Một số điện thoại có thể bị lưu ở cột khác nhau giữa các hàng.

Tách thành bảng con:

~~~sql
CREATE TABLE customer_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    phone_number TEXT NOT NULL,
    phone_type TEXT NOT NULL
        CHECK (phone_type IN ('mobile', 'home', 'work')),
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, phone_number)
);
~~~

Mỗi số điện thoại có danh tính riêng, có thể tìm kiếm và cập nhật độc lập. Nếu nghiệp vụ cho phép cùng một số xuất hiện nhiều lần theo giai đoạn lịch sử, thay UNIQUE hiện tại bằng quy tắc phù hợp với khoảng hiệu lực.

## 7. Chọn mô hình quan hệ theo cardinality

Không phải mọi danh sách đều cần cùng một loại bảng. Hãy xác định cardinality.

### 7.1. Một-nhiều (1:N)

Một khách hàng có nhiều số điện thoại; mỗi số điện thoại thuộc một khách hàng. Đặt foreign key ở bảng con:

~~~sql
CREATE TABLE customer_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    contact_value TEXT NOT NULL
);
~~~

customer_contacts.customer_id chỉ về một khách hàng. Một khách hàng có thể có nhiều hàng contact.

### 7.2. Nhiều-nhiều (M:N)

Một sinh viên có thể đăng ký nhiều khóa học và một khóa học có nhiều sinh viên. Cần bảng liên kết:

~~~sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id),
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL DEFAULT 'enrolled',
    PRIMARY KEY (student_id, course_id)
);
~~~

Bảng enrollments đại diện cho quan hệ sinh viên-khóa học. Các thuộc tính thuộc về chính mối quan hệ, ví dụ ngày đăng ký hoặc trạng thái học.

### 7.3. Sơ đồ chuyển đổi từ danh sách sang quan hệ

~~~mermaid
flowchart TD
    A["orders.product_codes = 'P-101,P-205,P-310'"] --> B["Tách từng mã thành một phần tử"]
    B --> C["Kiểm tra mã và loại dữ liệu không hợp lệ"]
    C --> D["Tạo một hàng cho mỗi quan hệ đơn hàng-sản phẩm"]
    D --> E["order_items.order_id"]
    D --> F["order_items.product_id"]
    E --> G["PRIMARY KEY / FOREIGN KEY / CHECK"]
    F --> G
~~~

## 8. Thiết kế bảng con cho danh sách sản phẩm của đơn hàng

Giả sử đã có hai bảng orders và products:

~~~sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL
);
~~~

Các truy vấn minh họa bên dưới giả định hai bảng đã có dữ liệu mẫu và các khóa được tham chiếu tồn tại. Trong ứng dụng thật, lấy khóa từ `INSERT ... RETURNING` hoặc truy vấn theo mã nghiệp vụ; không giả định ID tự sinh sẽ luôn là một con số cố định.

Thay cột product_codes bằng bảng order_items:

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
~~~

Mỗi hàng là một dòng sản phẩm trên đơn hàng. line_no xác định vị trí dòng trong đơn hàng; cùng một sản phẩm có thể xuất hiện trên nhiều dòng nếu nghiệp vụ cho phép.

### 8.1. Tại sao dùng line_no thay cho PRIMARY KEY (order_id, product_id)?

Một đơn hàng có thể chứa cùng sản phẩm ở hai dòng khác nhau do khuyến mãi, lô hàng, giá áp dụng hoặc nguồn giao khác nhau. Khóa (order_id, line_no) cho phép trường hợp đó.

Nếu nghiệp vụ quy định mỗi sản phẩm chỉ được xuất hiện một lần trên một đơn hàng, có thể dùng:

~~~sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_product
UNIQUE (order_id, product_id);
~~~

Chỉ thêm ràng buộc này sau khi xác nhận quy tắc nghiệp vụ và xử lý dữ liệu trùng hiện có.

### 8.2. Vì sao quantity là cột riêng?

Nếu chuỗi lưu P-101:2,P-205:1, ứng dụng phải tự phân tích mã và số lượng. Trong bảng con, product_id và quantity là hai cột có kiểu và constraint rõ ràng. Có thể kiểm tra quantity > 0, cộng tổng số lượng và cập nhật một dòng mà không phân tích chuỗi.

### 8.3. Lưu giá bán tại thời điểm đặt hàng

Giá sản phẩm hiện tại có thể thay đổi. Nếu đơn hàng cần giữ giá đã chốt, lưu unit_price snapshot trên order_items:

~~~sql
ALTER TABLE order_items
ADD COLUMN unit_price NUMERIC(14, 2)
CHECK (unit_price >= 0);
~~~

Giá snapshot là thuộc tính của dòng đơn hàng tại thời điểm giao dịch, không nên luôn tính lại bằng cách JOIN tới giá hiện tại của sản phẩm.

## 9. Truy vấn dữ liệu đã chuẩn hóa

### 9.1. Lấy sản phẩm của một đơn hàng

~~~sql
SELECT
    oi.order_id,
    oi.line_no,
    p.product_code,
    p.product_name,
    oi.quantity
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = 1001
ORDER BY oi.line_no;
~~~

JOIN thể hiện quan hệ rõ ràng, không cần tách chuỗi.

### 9.2. Tìm đơn hàng có một sản phẩm

~~~sql
SELECT o.order_id, o.customer_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS oi
    JOIN products AS p
        ON p.product_id = oi.product_id
    WHERE oi.order_id = o.order_id
      AND p.product_code = 'P-101'
);
~~~

### 9.3. Đếm số đơn hàng theo sản phẩm

~~~sql
SELECT
    p.product_id,
    p.product_code,
    p.product_name,
    COUNT(DISTINCT oi.order_id) AS order_count,
    SUM(oi.quantity) AS units_sold
FROM products AS p
LEFT JOIN order_items AS oi
    ON oi.product_id = p.product_id
GROUP BY p.product_id, p.product_code, p.product_name
ORDER BY units_sold DESC NULLS LAST;
~~~

### 9.4. Tổng hợp thành chuỗi chỉ khi trình bày

Nếu giao diện cần hiển thị danh sách mã sản phẩm trên một dòng, có thể tổng hợp khi SELECT:

~~~sql
SELECT
    oi.order_id,
    string_agg(p.product_code, ', ' ORDER BY oi.line_no) AS product_list
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
GROUP BY oi.order_id;
~~~

string_agg phục vụ trình bày kết quả. Dữ liệu gốc vẫn nằm ở từng hàng có khóa và quan hệ rõ ràng. Không cần lưu chuỗi tổng hợp trở lại làm nguồn dữ liệu chính.

## 10. Bảng liên kết cho quan hệ nhiều-nhiều

Một bài viết có nhiều tag và một tag có thể gắn với nhiều bài viết. Không nên lưu tag_ids = '3,7,9' trong bảng bài viết nếu cần quản lý tag độc lập.

~~~sql
CREATE TABLE posts (
    post_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE tags (
    tag_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tag_name TEXT NOT NULL UNIQUE
);

CREATE TABLE post_tags (
    post_id BIGINT NOT NULL
        REFERENCES posts(post_id) ON DELETE CASCADE,
    tag_id BIGINT NOT NULL
        REFERENCES tags(tag_id) ON DELETE RESTRICT,
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (post_id, tag_id)
);

CREATE INDEX idx_post_tags_tag_id
ON post_tags(tag_id);
~~~

Khóa chính ghép ngăn cùng một tag được gắn hai lần cho cùng một bài. Index đảo chiều hỗ trợ tìm bài viết theo tag.

### 10.1. Tìm bài theo tag

~~~sql
SELECT p.post_id, p.title
FROM posts AS p
JOIN post_tags AS pt
    ON pt.post_id = p.post_id
JOIN tags AS t
    ON t.tag_id = pt.tag_id
WHERE t.tag_name = 'database';
~~~

### 10.2. Xóa một quan hệ

~~~sql
DELETE FROM post_tags
WHERE post_id = 100
  AND tag_id = 7;
~~~

Lệnh này chỉ xóa quan hệ giữa bài và tag. Nó không xóa bài viết hoặc tag dùng chung.

### 10.3. Bảng liên kết có thể mang thuộc tính riêng

Quan hệ đăng ký khóa học có thể lưu enrolled_at, status, grade; quan hệ thành viên nhóm có thể lưu joined_at, role. Khi mối quan hệ có dữ liệu riêng, bảng liên kết trở thành một thực thể quan hệ rõ ràng.

## 11. Toàn vẹn dữ liệu khi tách bảng

Khi mỗi phần tử thành một hàng, database có thể thực thi các quy tắc tại đúng cấp dữ liệu.

| Quy tắc | Cơ chế |
|---|---|
| Mỗi dòng phải có định danh | PRIMARY KEY |
| Dòng phải thuộc một đơn hàng tồn tại | FOREIGN KEY |
| Sản phẩm phải tồn tại | FOREIGN KEY |
| Số lượng phải dương | CHECK |
| Không lặp một quan hệ | UNIQUE hoặc khóa chính ghép |
| Không cho giá trị bắt buộc bị thiếu | NOT NULL |
| Xóa cha thì xử lý con | ON DELETE CASCADE/RESTRICT/SET NULL theo nghiệp vụ |

### 11.1. Chọn ON DELETE có chủ đích

- CASCADE: xóa hàng con khi hàng cha bị xóa; phù hợp với dữ liệu phụ thuộc không tồn tại độc lập.
- RESTRICT/NO ACTION: ngăn xóa hàng cha khi còn tham chiếu; phù hợp khi cần bảo vệ lịch sử.
- SET NULL: đặt khóa ngoại thành NULL nếu quan hệ có thể trở thành chưa gắn; cột phải cho phép NULL.

Đơn hàng đã phát sinh giao dịch thường cần được giữ lại; không nên chọn CASCADE chỉ vì tiện. Trong ví dụ, order_items phụ thuộc vòng đời orders, còn products dùng RESTRICT để ngăn xóa sản phẩm đang được tham chiếu.

### 11.2. Foreign key không tự tạo index ở cột tham chiếu

PostgreSQL tạo index cho PRIMARY KEY và UNIQUE, nhưng không tự động tạo index trên phía referencing của mọi foreign key. Hãy xem truy vấn thực tế và tạo index cần thiết, ví dụ:

~~~sql
CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
~~~

Khóa chính (order_id, line_no) đã hỗ trợ truy vấn theo order_id nhờ cột đầu tiên của B-tree index. Index product_id hỗ trợ tra cứu ngược và một số thao tác kiểm tra/xóa sản phẩm được tham chiếu.

### 11.3. Ràng buộc quan trọng hơn kiểm tra ở giao diện

Giao diện có thể kiểm tra sản phẩm trước khi thêm vào đơn hàng, nhưng request khác, script import hoặc worker vẫn có thể ghi dữ liệu. Foreign key và CHECK tại database bảo vệ mọi đường ghi dữ liệu được thực thi qua database.

## 12. Giao dịch và cập nhật danh sách

Khi một đơn hàng có nhiều dòng, việc thêm các dòng thường nên thực hiện trong cùng transaction với thao tác nghiệp vụ liên quan.

~~~sql
BEGIN;

INSERT INTO orders(customer_id)
VALUES (42)
RETURNING order_id;

-- Giả sử order_id vừa trả về là 1001.
INSERT INTO order_items(order_id, line_no, product_id, quantity)
VALUES
    (1001, 1, 101, 2),
    (1001, 2, 205, 1);

COMMIT;
~~~

Nếu một product_id không tồn tại, foreign key làm thao tác thất bại; transaction có thể rollback để tránh đơn hàng ở trạng thái dở dang theo logic của nghiệp vụ.

Trong ứng dụng, dùng RETURNING order_id để lấy khóa vừa tạo và truyền giá trị đó vào các INSERT con bằng parameter binding. Không giả định ID kế tiếp là một con số cố định.

### 12.1. Tránh lost update khi còn dùng chuỗi danh sách

Nếu hai request cùng đọc chuỗi cũ, mỗi request sửa một phần rồi ghi toàn bộ chuỗi mới, request ghi sau có thể làm mất thay đổi của request trước. Tách thành hàng con cho phép thao tác thêm/xóa một quan hệ cụ thể; vẫn cần transaction, unique constraint và xử lý lỗi concurrency.

### 12.2. Chống thêm trùng khi retry

Nếu client retry sau timeout, thao tác thêm một dòng có thể được gửi lại. Dùng khóa idempotency hoặc UNIQUE constraint phù hợp với nghiệp vụ để nhận diện thao tác lặp. Không chỉ dựa vào kiểm tra SELECT trước INSERT vì hai transaction có thể cùng kiểm tra và cùng ghi.

## 13. Truy vấn với EXISTS, IN và JOIN

Bảng liên kết cho phép chọn cách truy vấn rõ ràng theo mục đích.

Tìm khách hàng có ít nhất một đơn hàng chứa sản phẩm cụ thể:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    JOIN products AS p ON p.product_id = oi.product_id
    WHERE o.customer_id = c.customer_id
      AND p.product_code = 'P-101'
);
~~~

Lấy danh sách ID sản phẩm của một đơn hàng:

~~~sql
SELECT array_agg(product_id ORDER BY line_no) AS product_ids
FROM order_items
WHERE order_id = 1001;
~~~

Ở đây array được tạo trong kết quả truy vấn để phục vụ API hoặc giao diện. Nguồn dữ liệu quan hệ vẫn là các hàng trong order_items.

## 14. Vì sao không nên thay chuỗi bằng một cột array trong mọi trường hợp?

PostgreSQL hỗ trợ array:

~~~sql
CREATE TABLE order_snapshots (
    order_id BIGINT PRIMARY KEY,
    product_ids BIGINT[] NOT NULL
);
~~~

Có thể truy vấn phần tử:

~~~sql
SELECT order_id
FROM order_snapshots
WHERE product_ids @> ARRAY[101]::BIGINT[];
~~~

Có thể tạo GIN index cho một số toán tử array:

~~~sql
CREATE INDEX idx_order_snapshots_product_ids
ON order_snapshots USING GIN(product_ids);
~~~

Toán tử containment `@>` trong truy vấn ví dụ thuộc nhóm toán tử có thể tận dụng GIN array index với operator class phù hợp. Không phải mọi cách viết điều kiện trên array, chẳng hạn `= ANY(array)`, đều dùng cùng đường truy cập index.

Array hữu ích khi danh sách là một giá trị aggregate nhỏ, có cấu trúc ổn định, được đọc/ghi cùng nhau và không cần quản lý từng phần tử như thực thể quan hệ độc lập.

Nhưng array không thay thế bảng liên kết khi từng ID cần foreign key thông thường, metadata riêng, uniqueness theo quan hệ, cập nhật độc lập, audit hoặc JOIN thường xuyên. PostgreSQL không cung cấp một foreign key tiêu chuẩn áp dụng tự động tới từng phần tử của array.

### 14.1. Array không phải giải pháp cho mọi danh sách

Một cột product_ids kiểu BIGINT[] có thể chứa ID không tồn tại trong products. Bạn có thể dùng trigger hoặc logic ứng dụng để kiểm tra, nhưng khi đó đang tự xây dựng lại một phần cơ chế toàn vẹn mà foreign key trên bảng con đã cung cấp.

### 14.2. Khi array phù hợp

Ví dụ một cấu hình nhỏ như tập các ngày trong tuần được bật, hoặc một tập cờ số học không tham chiếu tới bảng độc lập, có thể phù hợp với array. Vẫn cần quy định kiểu phần tử, giới hạn, giá trị NULL và index dựa trên truy vấn thực tế.

## 15. JSONB: tài liệu linh hoạt hay danh sách khóa ngoại?

PostgreSQL JSONB phù hợp với dữ liệu dạng tài liệu có cấu trúc linh hoạt:

~~~sql
CREATE TABLE device_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id BIGINT NOT NULL,
    payload JSONB NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Ví dụ payload:

~~~json
{
  "temperature": 28.4,
  "unit": "C",
  "firmware": "2.1.0",
  "measurements": [
    {"channel": "north", "value": 27.9},
    {"channel": "south", "value": 28.7}
  ]
}
~~~

Nếu payload là sự kiện từ thiết bị, được lưu như một tài liệu và các phần tử không cần FK/CRUD độc lập, JSONB có thể phù hợp.

Ngược lại, nếu payload.product_ids chứa ID sản phẩm mà hệ thống phải bảo đảm tồn tại, tham gia JOIN, có quyền riêng hoặc được cập nhật độc lập, hãy cân nhắc bảng liên kết.

### 15.1. JSONB có index nhưng không tự có toàn vẹn tham chiếu

Có thể tạo GIN index:

~~~sql
CREATE INDEX idx_device_events_payload
ON device_events USING GIN(payload);
~~~

Index giúp một số truy vấn containment/path hiệu quả hơn. Nó không tự tạo quan hệ khóa ngoại tới từng giá trị ID bên trong JSONB, cũng không tự áp dụng uniqueness cho từng phần tử theo quan hệ.

### 15.2. Kiểm tra cấu trúc JSONB

Có thể dùng CHECK để bảo vệ một số hình dạng tài liệu, ví dụ bắt buộc payload là object:

~~~sql
ALTER TABLE device_events
ADD CONSTRAINT ck_payload_object
CHECK (jsonb_typeof(payload) = 'object');
~~~

Đây là kiểm tra hình dạng tài liệu; nó không thay thế foreign key hoặc bảng con khi các phần tử là thực thể quan hệ.

## 16. Chuẩn hóa và nguyên tắc 1NF

Thiết kế quan hệ thường hướng tới việc mỗi thuộc tính trong một hàng biểu diễn một giá trị theo miền dữ liệu đã xác định, và các nhóm lặp được tách thành quan hệ thích hợp. Đây là tinh thần thực hành của First Normal Form (1NF).

Không nên diễn giải 1NF thành quy tắc máy móc rằng mọi cột chỉ được chứa một chuỗi ký tự đơn giản. Một cột có thể lưu giá trị ngày, địa chỉ, tài liệu JSON hoặc kiểu dữ liệu phức hợp tùy mô hình. Điều cần xem xét là các phần tử bên trong có thực sự là những giá trị quan hệ độc lập mà hệ thống phải quản lý riêng hay không.

Nếu một cột chứa danh sách mã sản phẩm và ứng dụng thường xuyên phải tách từng mã để JOIN với products, thì về mặt nghiệp vụ, danh sách đó đang biểu diễn một nhóm quan hệ chưa được mô hình hóa thành hàng.

### 16.1. Chuẩn hóa giúp giảm bất thường cập nhật

Tách bảng con giúp:

- Thêm một sản phẩm vào đơn hàng mà không sửa chuỗi lớn.
- Xóa một dòng mà không tái tạo cả danh sách.
- Cập nhật metadata của dòng mà không ảnh hưởng phần tử khác.
- Bảo vệ tham chiếu tới sản phẩm.
- Thống kê số lượng và quan hệ bằng SQL thông thường.

### 16.2. Chuẩn hóa không đồng nghĩa tách mọi thứ thành bảng

Không cần tạo bảng riêng cho mọi chuỗi hoặc mọi cấu trúc nhỏ. Nếu một thuộc tính là giá trị đơn nhất theo nghiệp vụ và không cần quản lý các phần bên trong độc lập, việc tách nhỏ quá mức có thể làm schema khó hiểu.

Mục tiêu là mô hình hóa đúng các thực thể, thuộc tính và quan hệ cần được quản lý, không phải tối đa hóa số bảng.

## 17. Quy trình chuyển dữ liệu từ chuỗi sang bảng quan hệ

Migration từ cột chuỗi sang bảng con cần được lập kế hoạch. Không xóa cột cũ ngay sau khi tạo bảng mới.

Giả sử bảng legacy có order_id và product_codes dạng P-101,P-205.

### Bước 1 — Sao lưu và xác định quy tắc

Trước tiên:

- Backup database và xác nhận có thể restore.
- Xác định delimiter, encoding, khoảng trắng và quy tắc phân biệt chữ hoa/thường.
- Quyết định token trùng có nghĩa là dòng riêng, số lượng hay dữ liệu lỗi.
- Xác định cách xử lý mã rỗng, mã không tồn tại và khoảng trắng.
- Xác định cách ứng dụng tiếp tục ghi trong thời gian chuyển đổi.

Không tự chọn quy tắc loại bỏ duplicate nếu nó có thể làm thay đổi số lượng hoặc ý nghĩa đơn hàng.

### Bước 2 — Tìm token rỗng

~~~sql
SELECT
    o.order_id,
    t.ordinality,
    t.token
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NULL;
~~~

Kết quả cần được rà soát. Ví dụ chuỗi P-101,,P-205 tạo token rỗng ở giữa; không nên âm thầm bỏ qua nếu cần đối soát nguồn.

### Bước 3 — Tìm mã không tồn tại

~~~sql
SELECT
    o.order_id,
    t.ordinality,
    btrim(t.token) AS product_code
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM products AS p
      WHERE p.product_code = btrim(t.token)
  );
~~~

Phải xử lý các mã không khớp trước khi thêm foreign key. Không dùng JOIN trong câu INSERT migration rồi bỏ qua các token không tìm thấy mà không báo cáo, vì như vậy có thể âm thầm làm mất dòng.

### Bước 4 — Kiểm tra phần tử trùng

~~~sql
SELECT
    o.order_id,
    btrim(t.token) AS product_code,
    count(*) AS occurrences
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(COALESCE(o.product_codes, ''), ',')
    WITH ORDINALITY AS t(token, ordinality)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL
GROUP BY o.order_id, btrim(t.token)
HAVING count(*) > 1;
~~~

Đối chiếu với quy tắc nghiệp vụ: duplicate có thể là dữ liệu sai, hoặc biểu diễn nhiều đơn vị hàng. Nếu có ý nghĩa quantity, hãy chuyển đổi có chủ đích.

### Bước 5 — Tạo bảng con

Ví dụ này giả định mỗi order_id trong legacy_orders đã có hàng tương ứng trong orders và mọi product_code hợp lệ đều tồn tại duy nhất trong products. Bảng order_items dùng khóa ngoại để database xác minh hai điều kiện đó khi nạp.

~~~sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE CASCADE,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE INDEX idx_order_items_product_id
ON order_items(product_id);
~~~

Chọn kiểu dữ liệu và ràng buộc theo schema thực tế. Nếu ID, bảng cha hoặc kiểu mã khác ví dụ, điều chỉnh tương ứng.

### Bước 6 — Nạp dữ liệu sau khi đã xử lý lỗi

Ví dụ chuyển từng token thành một dòng, giữ vị trí ban đầu bằng WITH ORDINALITY:

~~~sql
INSERT INTO order_items(order_id, line_no, product_id, quantity)
SELECT
    o.order_id,
    t.ordinality::INTEGER,
    p.product_id,
    1
FROM legacy_orders AS o
CROSS JOIN LATERAL
    regexp_split_to_table(o.product_codes, ',')
    WITH ORDINALITY AS t(token, ordinality)
JOIN products AS p
    ON p.product_code = btrim(t.token)
WHERE NULLIF(btrim(t.token), '') IS NOT NULL;
~~~

Ví dụ trên giả định mỗi token đại diện một dòng với quantity bằng 1 và mọi token đã được kiểm tra hợp lệ. Nếu danh sách có duplicate, các token sẽ trở thành các dòng riêng theo thứ tự ban đầu; nếu nghiệp vụ muốn gộp thành quantity, phải dùng quy tắc GROUP BY riêng và đối soát kết quả.

### Bước 7 — Đối soát trước khi chuyển ứng dụng

Kiểm tra số hàng đã nạp theo từng đơn hàng:

~~~sql
SELECT
    o.order_id,
    cardinality(string_to_array(o.product_codes, ',')) AS legacy_token_count,
    count(oi.line_no) AS migrated_line_count
FROM legacy_orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.product_codes
ORDER BY o.order_id;
~~~

Cách đếm trên là kiểm tra sơ bộ; chuỗi rỗng, NULL, token rỗng và duplicate cần được xử lý theo quy tắc đã thống nhất. Đối soát thêm từng mã, số lượng, tổng tiền và các mẫu dữ liệu bất thường.

### Bước 8 — Chuyển luồng đọc/ghi

Một quy trình triển khai thường gồm:

1. Tạo bảng mới và nạp dữ liệu lịch sử.
2. Đồng bộ các thay đổi phát sinh trong thời gian migration (dual-write có kiểm soát, CDC hoặc khoảng bảo trì).
3. Đối soát giữa dữ liệu cũ và mới.
4. Chuyển ứng dụng sang đọc/ghi bảng con.
5. Theo dõi lỗi và kết quả nghiệp vụ.
6. Chỉ bỏ cột cũ sau khi xác nhận không còn consumer phụ thuộc và đã có kế hoạch rollback.

Không chạy migration ví dụ trên production mà chưa chỉnh theo schema, khóa, dữ liệu thực và kế hoạch triển khai.

## 18. Khi nào nên dùng array hoặc JSONB thay vì bảng con?

Một danh sách có thể là thành phần của một tài liệu aggregate, không phải quan hệ tới các thực thể cần quản lý độc lập.

Array/JSONB có thể hợp lý khi:

- Phần tử nhỏ, số lượng giới hạn và thường được đọc/ghi cùng cha.
- Không cần foreign key riêng cho từng phần tử.
- Không cần cập nhật, audit, phân quyền từng phần tử.
- Cấu trúc thuộc payload bên ngoài và cần giữ gần với dạng nguồn.
- Truy vấn chủ yếu lấy cả tài liệu; lọc phần tử chỉ là nhu cầu phụ.
- Hệ thống đã đo hiệu năng và có index phù hợp.

Bảng con thường phù hợp hơn khi:

- Mỗi phần tử tham chiếu tới một hàng khác.
- Phần tử có thuộc tính riêng.
- Cần uniqueness hoặc ràng buộc theo từng phần tử.
- Thường xuyên JOIN, GROUP BY, lọc hoặc phân trang theo phần tử.
- Nhiều request cập nhật các phần tử riêng biệt.
- Cần audit, quyền truy cập hoặc retention riêng.

### 18.1. Quyết định theo vòng đời, không theo cú pháp

Việc PostgreSQL hỗ trợ ANY, unnest, JSON path hoặc GIN index không tự chứng minh array/JSONB là mô hình tốt nhất. Hãy xem ai sở hữu từng phần tử, ai cập nhật, những bất biến nào phải giữ và cách dữ liệu được truy vấn trong suốt vòng đời.

## 19. Denormalization có kiểm soát

Có thể có lý do hiệu năng để lưu thêm một bản tổng hợp, cache hoặc snapshot. Ví dụ API muốn trả product_codes đã ghép để giảm bước xử lý ở client.

Cách an toàn hơn:

- Bảng order_items là nguồn dữ liệu chuẩn.
- Chuỗi tổng hợp được tạo trong query, view hoặc cache.
- Nếu lưu snapshot, xác định rõ thời điểm cập nhật và nguồn sự thật.
- Có cơ chế rebuild khi dữ liệu nguồn thay đổi.
- Đo lợi ích bằng workload thực tế trước khi duy trì bản sao.

Không để chuỗi tổng hợp trở thành nguồn ghi duy nhất nếu các phần tử cần tính toàn vẹn quan hệ. Denormalization nên là quyết định có đo lường, có thể kiểm tra và có đường đồng bộ.

## 20. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| Lưu `id1,id2,id3` trong TEXT | Không có FK từng ID | Bảng con hoặc bảng liên kết |
| Tìm bằng `LIKE '%id%'` | Khớp nhầm ID có tiền tố giống nhau | JOIN/EXISTS trên khóa |
| Dùng phone1, phone2, phone3 | Giới hạn tùy ý, query nhiều cột | Bảng con phone |
| Lưu `code:quantity` trong chuỗi | Parse lỗi, không có CHECK | Cột product_id và quantity |
| Dùng array cho danh sách khóa ngoại | Không có FK chuẩn cho từng phần tử | Bảng liên kết |
| Dùng JSONB để né thiết kế quan hệ | Khó enforce uniqueness/FK | Tách thực thể quan hệ |
| Dùng JOIN migration rồi bỏ token lỗi | Mất dữ liệu âm thầm | Báo cáo token không hợp lệ trước |
| Bỏ duplicate không hỏi nghiệp vụ | Có thể làm mất quantity | Xác định duplicate có nghĩa gì |
| Không có PK ở bảng liên kết | Có thể thêm quan hệ trùng | PK/UNIQUE ghép |
| Không index cột FK phía con | Truy vấn/xóa cha có thể chậm | Index theo workload |
| Ghi cả danh sách bằng một UPDATE | Lost update giữa request | Hàng con, transaction và constraint |
| Lưu chuỗi tổng hợp làm nguồn chuẩn | Khó đối soát và đồng bộ | Lưu quan hệ chuẩn, tổng hợp khi đọc |

## 21. Bài tập tự luyện có đáp án

### Bài 1 — Nhận diện anti-pattern

Cột product_ids = '12,18,25' được dùng để liên kết tới bảng products. Vấn đề chính là gì?

**Đáp án:** Nhiều quan hệ sản phẩm bị mã hóa trong một giá trị; database không thể áp dụng foreign key thông thường cho từng ID và truy vấn JOIN phải tách chuỗi.

### Bài 2 — Tìm bằng LIKE

Vì sao điều kiện product_ids LIKE '%12%' có thể trả kết quả sai?

**Đáp án:** Nó có thể khớp 12, 120 hoặc bất kỳ chuỗi nào chứa đoạn ký tự 12; đây không phải phép so sánh phần tử theo định danh.

### Bài 3 — Số điện thoại

Một khách hàng có số điện thoại cá nhân, công việc và số dự phòng. Nên dùng phone1, phone2, phone3 hay bảng con?

**Đáp án:** Bảng con phù hợp hơn nếu số điện thoại có thể tăng/giảm, cần loại, xác minh hoặc lịch sử riêng.

### Bài 4 — Một-nhiều

Một đơn hàng có nhiều dòng hàng, mỗi dòng thuộc đúng một đơn hàng. Khóa ngoại nên nằm ở đâu?

**Đáp án:** Trong bảng con order_items, cột order_id tham chiếu orders.order_id.

### Bài 5 — Nhiều-nhiều

Một sinh viên có thể học nhiều môn và một môn có nhiều sinh viên. Cần mô hình nào?

**Đáp án:** Bảng liên kết enrollments chứa student_id và course_id, thường dùng khóa chính ghép hoặc khóa thay thế cùng UNIQUE.

### Bài 6 — Khóa chính ghép

Vì sao PRIMARY KEY (post_id, tag_id) hữu ích trong bảng post_tags?

**Đáp án:** Nó ngăn cùng một tag được gắn lặp vào cùng một bài viết.

### Bài 7 — Metadata của quan hệ

Ngày đăng ký khóa học thuộc bảng students, courses hay enrollments?

**Đáp án:** Thuộc enrollments, vì ngày đăng ký mô tả quan hệ giữa một sinh viên và một khóa học.

### Bài 8 — Quantity

Chuỗi P-101:3,P-205:1 nên được mô hình hóa thế nào?

**Đáp án:** Mỗi dòng trong order_items có product_id và quantity riêng, kèm CHECK quantity > 0.

### Bài 9 — Foreign key

Nếu sản phẩm P-999 không tồn tại, bảng order_items có thể ngăn tham chiếu đó bằng gì?

**Đáp án:** Foreign key product_id REFERENCES products(product_id).

### Bài 10 — ON DELETE

Có nên dùng CASCADE để xóa sản phẩm khỏi mọi đơn hàng lịch sử không?

**Đáp án:** Thường không. Đơn hàng là lịch sử giao dịch; nên ngăn xóa sản phẩm đang được tham chiếu hoặc dùng chiến lược lưu trữ phù hợp.

### Bài 11 — Index

PostgreSQL có tự động tạo index ở phía cột foreign key tham chiếu không?

**Đáp án:** Không. PK/UNIQUE tạo index ở bảng được tham chiếu; cột FK phía bảng con cần index riêng nếu workload cần.

### Bài 12 — Array

BIGINT[] có thể được index bằng GIN không?

**Đáp án:** Có, GIN hỗ trợ một số toán tử array; tuy vậy GIN không tự cung cấp foreign key thông thường cho từng phần tử.

### Bài 13 — JSONB

Một payload thiết bị có nhiều phép đo được lưu nguyên dạng và thường đọc cả tài liệu. JSONB có thể phù hợp không?

**Đáp án:** Có, nếu các phép đo không cần quản lý như thực thể quan hệ độc lập và không cần FK/CRUD riêng cho từng phần tử.

### Bài 14 — 1NF

Có thể kết luận mọi cột JSONB đều vi phạm 1NF không?

**Đáp án:** Không nên kết luận máy móc. Cần xem ngữ nghĩa và cách quản lý các phần bên trong. Vấn đề của bài học là danh sách các quan hệ độc lập bị nhét vào một giá trị.

### Bài 15 — string_agg

Có thể dùng string_agg để hiển thị danh sách sản phẩm trên một dòng không?

**Đáp án:** Có. Tổng hợp ở thời điểm truy vấn để trình bày, còn dữ liệu nguồn vẫn lưu ở các hàng quan hệ.

### Bài 16 — Migration token rỗng

Trước khi chuyển chuỗi sang bảng con, tại sao cần tìm token rỗng?

**Đáp án:** Chuỗi có delimiter liên tiếp hoặc đầu/cuối có delimiter có thể tạo phần tử rỗng; cần xử lý rõ thay vì âm thầm bỏ qua.

### Bài 17 — Mã không tồn tại

Nếu migration dùng INNER JOIN với products, điều gì xảy ra với mã không tìm thấy?

**Đáp án:** Token đó bị loại khỏi kết quả INSERT. Vì vậy phải truy vấn và xử lý các mã không tồn tại trước khi nạp, nếu không sẽ mất dữ liệu âm thầm.

### Bài 18 — Duplicate

Hai token cùng mã sản phẩm có nhất thiết phải loại bỏ một token không?

**Đáp án:** Không. Có thể chúng biểu diễn quantity hoặc hai dòng nghiệp vụ riêng. Cần xác định ý nghĩa trước khi chuyển đổi.

### Bài 19 — Concurrency

Vì sao SELECT kiểm tra “chưa có dòng này” trước INSERT không đủ chống duplicate?

**Đáp án:** Hai transaction đồng thời có thể cùng thấy chưa tồn tại rồi cùng INSERT. UNIQUE/PRIMARY KEY bảo vệ bất biến tại database.

### Bài 20 — Denormalization

Nếu API cần chuỗi danh sách sản phẩm để hiển thị, có phải lưu chuỗi đó làm nguồn chính không?

**Đáp án:** Không. Có thể dùng string_agg, view hoặc cache được tạo từ bảng con; bảng quan hệ vẫn là nguồn dữ liệu chuẩn.

## 22. Checklist rà soát cột đa trị

1. Một cột có đang chứa danh sách ID/mã phân tách bằng delimiter không?
2. Một cột có lưu nhiều email, số điện thoại hoặc vai trò độc lập không?
3. Có các cột lặp như item1, item2, item3 không?
4. Mỗi phần tử có thuộc tính riêng như quantity, type, status hoặc timestamp không?
5. Có cần foreign key cho từng phần tử không?
6. Có cần ngăn duplicate theo cha và phần tử không?
7. Quan hệ là một-nhiều hay nhiều-nhiều?
8. Có cần bảng con/bảng liên kết với PK và FK không?
9. Đã chọn ON DELETE theo ý nghĩa lịch sử chưa?
10. Đã thêm index cho truy vấn theo cả hai hướng quan hệ chưa?
11. Query có đang dùng LIKE hoặc tách chuỗi thường xuyên không?
12. Array/JSONB có thực sự là aggregate document hay đang che giấu quan hệ?
13. Nếu dùng JSONB/array, có cần validation bổ sung và GIN index không?
14. Migration đã tìm token rỗng, mã không tồn tại và duplicate chưa?
15. Đã thống nhất cách chuyển duplicate thành quantity hay dòng riêng chưa?
16. Đã đối soát số hàng, từng mã và tổng số lượng chưa?
17. Đã có cách đồng bộ write trong thời gian migration chưa?
18. Đã thử rollback và restore backup chưa?
19. Dữ liệu tổng hợp có được tạo từ nguồn chuẩn và có thể rebuild không?
20. Đã kiểm thử concurrency và retry để tránh lost update/duplicate chưa?

## 23. Ghi nhớ cốt lõi

**Nếu mỗi phần tử trong một danh sách cần được tìm kiếm, xác thực, liên kết, cập nhật hoặc thống kê độc lập, hãy mô hình hóa nó thành một hàng trong bảng con hoặc bảng liên kết.** Một chuỗi phân tách bằng dấu phẩy chỉ là văn bản; database không tự coi từng token là một quan hệ có khóa.

Trong PostgreSQL, hãy nhớ:

- Quan hệ 1:N thường dùng foreign key ở bảng con.
- Quan hệ M:N thường dùng bảng liên kết có khóa chính ghép hoặc UNIQUE.
- Dùng NOT NULL, CHECK, FOREIGN KEY và UNIQUE để bảo vệ từng phần tử.
- Tạo index trên phía referencing khi truy vấn và thao tác cần đến nó.
- Dùng JOIN, EXISTS và GROUP BY để tìm kiếm và thống kê.
- string_agg có thể tạo chuỗi cho giao diện mà không làm thay đổi mô hình lưu trữ.
- Array/JSONB phù hợp với aggregate hoặc payload có cấu trúc khi phần tử không cần toàn vẹn quan hệ độc lập.
- Migration cần kiểm tra token rỗng, mã sai, duplicate, đối soát và đồng bộ ghi.
- Denormalization chỉ nên được áp dụng có chủ đích, có đo lường và có nguồn dữ liệu chuẩn.

Một schema tốt giúp database hiểu được từng thực thể và quan hệ, thực thi quy tắc ngay tại nơi lưu trữ, và giúp ứng dụng truy vấn dữ liệu chính xác khi hệ thống phát triển.
