# Khóa, tính duy nhất và các giả định về dữ liệu đầu vào

Lập trình khai báo dựa trên những sự thật mà người viết cung cấp về dữ liệu: một hàng được nhận diện bằng trường nào, giá trị nào được phép lặp, quan hệ giữa các bảng ra sao và dữ liệu đầu vào phải thỏa điều kiện gì. Những sự thật này quyết định ý nghĩa của truy vấn và cho phép engine lựa chọn kế hoạch thực thi phù hợp.

Một khóa được khai báo đúng giúp xác định danh tính bản ghi, ngăn dữ liệu mâu thuẫn và làm rõ quan hệ một-một hoặc một-nhiều. Ngược lại, một giả định sai về tính duy nhất có thể làm phép nối nhân bản hàng, phép tổng hợp đếm sai hoặc khiến hệ thống cập nhật nhầm đối tượng. Một chỉ mục thông thường cũng không thể thay thế cho một ràng buộc duy nhất: chỉ mục có thể giúp tìm nhanh, còn ràng buộc xác định dữ liệu nào được phép tồn tại.

Bài này giải thích các loại khóa, ngữ nghĩa của tính duy nhất, những giả định cần xác định ở biên dữ liệu và cách các engine khai thác những thông tin đó trong SQL, Java Stream, logic/constraint, DSL và cấu hình desired state.

## 1. Vì sao khóa và giả định đầu vào quan trọng trong lập trình khai báo?

Khi viết một truy vấn hoặc mô tả một tập dữ liệu, người viết thường không chỉ định từng hàng sẽ được đọc theo thứ tự nào. Engine tự chọn cách đọc, nối, lọc, nhóm và lưu trữ trung gian. Để lựa chọn đó vẫn tạo ra kết quả đúng, engine cần hiểu các quan hệ và ràng buộc của dữ liệu.

Ví dụ, giả sử mỗi khách hàng có một mã định danh duy nhất trong một tổ chức. Khi nối bảng đơn hàng với bảng khách hàng theo cặp mã tổ chức và mã khách hàng, mỗi đơn hàng phải khớp tối đa một khách hàng. Nếu dữ liệu khách hàng có hai hàng cùng cặp mã, phép nối sẽ tạo hai hàng cho một đơn hàng. Một truy vấn có thể chạy hoàn toàn đúng theo câu lệnh SQL nhưng kết quả nghiệp vụ vẫn sai vì giả định dữ liệu đã bị vi phạm.

Có ba lớp cần tách biệt:

- **Quy tắc nghiệp vụ:** điều gì làm một bản ghi trở thành một khách hàng, đơn hàng hoặc tài nguyên cụ thể?
- **Ràng buộc dữ liệu:** hệ thống bảo đảm những điều kiện nào, chẳng hạn khóa chính, khóa duy nhất, khóa ngoại và miền giá trị?
- **Chiến lược thực thi:** engine dùng chỉ mục, thuật toán nối, cách nhóm hoặc bộ nhớ đệm nào để xử lý dữ liệu?

Người viết chịu trách nhiệm xác định hai lớp đầu và hiểu hợp đồng của lớp thứ ba. Engine có thể tối ưu dựa trên các ràng buộc được khai báo và được bảo đảm. Nó không thể tự biến một giả định chưa được kiểm chứng thành sự thật.

## 2. Khóa là gì?

Một khóa là một thuộc tính hoặc tổ hợp thuộc tính có khả năng nhận diện một bản ghi trong một phạm vi quan hệ xác định. Khi một tập thuộc tính xác định duy nhất từng hàng, nó là siêu khóa (superkey). Một siêu khóa tối thiểu, tức không thể bỏ bớt thuộc tính mà vẫn giữ được tính duy nhất, là khóa ứng viên (candidate key).

### 2.1. Các loại khóa thường gặp

| Loại khóa | Ý nghĩa | Ví dụ |
|---|---|---|
| Siêu khóa (superkey) | Một hoặc nhiều thuộc tính xác định duy nhất hàng | {tenant_id, customer_id, email} nếu cặp tenant/customer đã duy nhất |
| Khóa ứng viên (candidate key) | Siêu khóa tối thiểu | {tenant_id, customer_id} |
| Khóa chính (primary key) | Khóa ứng viên được chọn làm định danh chính của bảng | PRIMARY KEY (tenant_id, customer_id) |
| Khóa thay thế (alternate key) | Khóa ứng viên còn lại, không được chọn làm khóa chính | Email duy nhất trong phạm vi tổ chức |
| Khóa ghép (composite key) | Khóa gồm nhiều thuộc tính | (tenant_id, external_id) |
| Khóa tự nhiên (natural key) | Định danh có ý nghĩa trong miền nghiệp vụ | Mã quốc gia, số hợp đồng theo quy tắc nghiệp vụ |
| Khóa thay thế nhân tạo (surrogate key) | Định danh được tạo để dùng trong hệ thống | Số nguyên tăng tự động hoặc UUID |

Một bảng có thể có nhiều khóa ứng viên nhưng chỉ chọn một khóa chính. Các khóa ứng viên còn lại vẫn cần được bảo vệ bằng ràng buộc UNIQUE nếu tính duy nhất của chúng là quy tắc nghiệp vụ.

Ví dụ, một tài khoản có thể có account_id làm khóa chính và có thêm cặp (tenant_id, external_account_code) là khóa ứng viên. account_id nhận diện hàng trong cơ sở dữ liệu; mã tài khoản bên ngoài nhận diện tài khoản trong hệ thống tích hợp. Cả hai có ý nghĩa khác nhau và có thể cần ràng buộc riêng.

### 2.2. Khóa ghép xác định danh tính trong một phạm vi

Một mã có thể chỉ duy nhất trong một tổ chức, một cửa hàng hoặc một hệ thống nguồn. Khi đó, chỉ dùng mã đó làm khóa là không đủ.

Ví dụ:

~~~sql
CREATE TABLE customers (
    tenant_id   BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    email       VARCHAR(320),
    full_name   VARCHAR(200) NOT NULL,
    CONSTRAINT pk_customers
        PRIMARY KEY (tenant_id, customer_id),
    CONSTRAINT uq_customers_email
        UNIQUE (tenant_id, email)
);
~~~

Trong ví dụ này, customer_id chỉ có ý nghĩa duy nhất trong từng tenant_id. Cặp (tenant_id, customer_id) mới nhận diện khách hàng trên toàn bảng. Hai tổ chức có thể cùng có khách hàng mang mã 42 mà không xung đột.

Ràng buộc UNIQUE (tenant_id, email) thể hiện email được kỳ vọng duy nhất trong từng tổ chức. Nó không có nghĩa tenant_id và email mỗi cột phải riêng lẻ duy nhất. Chỉ tổ hợp hai giá trị được kiểm tra.

Khóa ghép thường xuất hiện trong dữ liệu đa tổ chức, bảng chi tiết của một đối tượng cha, bảng liên kết nhiều-nhiều và dữ liệu nhập từ nhiều nguồn. Khi chọn khóa ghép, hãy xác định đúng phạm vi nghiệp vụ và giữ nhất quán phạm vi đó trong khóa ngoại, truy vấn và API.

### 2.3. Khóa tự nhiên và khóa thay thế

Khóa tự nhiên mang ý nghĩa nghiệp vụ, nhưng có thể thay đổi. Email, số điện thoại, mã nhân viên hoặc mã sản phẩm từ hệ thống bên ngoài có thể được sửa, tái sử dụng hoặc thay đổi quy tắc định dạng.

Khóa thay thế nhân tạo thường ổn định hơn để làm tham chiếu nội bộ, nhưng bản thân nó không ngăn hai bản ghi nghiệp vụ trùng nhau. Nếu mỗi tổ chức chỉ được có một tài khoản cho một mã bên ngoài, cần ràng buộc:

~~~sql
UNIQUE (tenant_id, external_account_code)
~~~

Ngay cả khi bảng đã có id làm khóa chính, ràng buộc khóa nghiệp vụ vẫn cần thiết. Nếu bỏ ràng buộc đó, hai hàng có id khác nhau nhưng cùng biểu diễn một tài khoản bên ngoài vẫn có thể tồn tại.

Lựa chọn tốt thường kết hợp một khóa chính ổn định để tham chiếu nội bộ với các khóa duy nhất bảo vệ danh tính nghiệp vụ. Nếu khóa tự nhiên thực sự bất biến và ngắn gọn, nó cũng có thể được chọn làm khóa chính. Quyết định phụ thuộc vào vòng đời dữ liệu, cách tích hợp và chi phí thay đổi khóa.

## 3. Tính duy nhất và các ràng buộc SQL

SQL cung cấp một số cơ chế để mô tả tính duy nhất. Mỗi cơ chế có ý nghĩa khác nhau.

### 3.1. PRIMARY KEY và UNIQUE

PRIMARY KEY vừa bảo đảm duy nhất vừa không cho phép giá trị NULL trong các cột khóa. Một bảng chỉ có một khai báo khóa chính, nhưng khóa đó có thể gồm nhiều cột.

UNIQUE bảo đảm các giá trị hoặc tổ hợp giá trị thuộc ràng buộc không bị trùng theo quy tắc của hệ quản trị cơ sở dữ liệu. Một bảng có thể có nhiều ràng buộc UNIQUE. Các cột trong một ràng buộc UNIQUE có thể cho phép NULL nếu không khai báo NOT NULL.

Ví dụ:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    name       VARCHAR(200) NOT NULL
);
~~~

product_id là khóa chính. sku là một khóa ứng viên khác và không được phép trùng. Nếu chỉ tạo chỉ mục thường trên sku, hệ thống có thể tìm SKU nhanh hơn nhưng vẫn cho phép hai sản phẩm có cùng SKU.

### 3.2. UNIQUE không đồng nghĩa với cách xử lý NULL giống nhau ở mọi hệ quản trị

NULL biểu thị một giá trị chưa biết hoặc không được cung cấp. Nó không phải một chuỗi rỗng và cũng không nhất thiết có nghĩa “không tồn tại”.

Ngữ nghĩa của UNIQUE khi có NULL khác nhau giữa các hệ quản trị và có thể phụ thuộc cú pháp cụ thể. Nhiều hệ quản trị mặc định cho phép nhiều hàng có NULL trong cột thuộc ràng buộc duy nhất; một số hệ quản trị hoặc cấu hình chỉ cho phép một giá trị NULL trong một số trường hợp. Một số phiên bản cung cấp tùy chọn coi các NULL là bằng nhau khi kiểm tra tính duy nhất.

Vì vậy, nếu nghiệp vụ nói “email có thể bỏ trống, nhưng nếu có thì phải duy nhất”, hãy xác định chính xác hành vi mong muốn và kiểm tra khả năng của DBMS đang dùng. Có thể dùng chỉ mục duy nhất có điều kiện trên các hàng email khác NULL ở những hệ quản trị hỗ trợ:

~~~sql
-- Ví dụ cú pháp PostgreSQL
CREATE UNIQUE INDEX uq_customer_email_present
ON customers (tenant_id, lower(email))
WHERE email IS NOT NULL;
~~~

Ví dụ này còn chuẩn hóa email về chữ thường trước khi so sánh. Đây là quyết định nghiệp vụ cần cân nhắc: không phải mọi hệ thống đều muốn coi hai địa chỉ chỉ khác chữ hoa/chữ thường là cùng một định danh. Cú pháp chỉ mục có điều kiện và cách so sánh chuỗi cũng phụ thuộc DBMS.

Nếu email bắt buộc phải có, cách rõ ràng hơn là khai báo NOT NULL cùng với UNIQUE. Khi đó, không còn phải suy luận ý nghĩa của một email bị thiếu.

### 3.3. Tính duy nhất phụ thuộc vào quy tắc so sánh

Hai chuỗi có thể khác nhau về byte nhưng được xem là bằng nhau theo collation hoặc quy tắc chuẩn hóa. Ví dụ:

- Alice@example.com và alice@example.com có thể được so sánh như nhau trong collation không phân biệt hoa thường.
- Ký tự Unicode có thể có nhiều cách biểu diễn tương đương về mặt hiển thị.
- Khoảng trắng đầu/cuối có thể được giữ nguyên hoặc chuẩn hóa tùy quy tắc.
- Mã có dấu gạch nối hoặc tiền tố có thể cần chuẩn hóa trước khi so sánh.

Do đó, ràng buộc duy nhất chỉ có ý nghĩa khi biết chính xác phép so sánh đang dùng. Nếu hệ thống nghiệp vụ coi mã sản phẩm không phân biệt hoa thường, hãy chuẩn hóa hoặc chọn collation phù hợp và áp dụng nhất quán ở mọi nơi ghi dữ liệu. Nếu chỉ chuẩn hóa ở tầng ứng dụng nhưng DBMS lại so sánh theo quy tắc khác, dữ liệu có thể trùng theo nghiệp vụ mà vẫn lọt vào bảng.

### 3.4. Khóa ngoại bảo đảm quan hệ tham chiếu

Khóa ngoại (foreign key) bảo đảm một giá trị tham chiếu đến một khóa được phép của bảng khác. Ví dụ:

~~~sql
CREATE TABLE orders (
    tenant_id   BIGINT NOT NULL,
    order_id    BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    amount      DECIMAL(12, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT pk_orders
        PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
~~~

Khóa ngoại ghép bảo đảm đơn hàng tham chiếu đến khách hàng trong đúng tổ chức. Nếu chỉ tham chiếu customer_id, hệ thống có thể vô tình liên kết đơn hàng của tổ chức này với khách hàng cùng mã ở tổ chức khác.

Khóa ngoại thường tham chiếu khóa chính hoặc một tập cột được bảo đảm duy nhất theo yêu cầu của DBMS. Nếu cột tham chiếu được phép NULL, ý nghĩa có thể là quan hệ chưa được xác định hoặc không bắt buộc. Với khóa ngoại ghép, cách xử lý khi chỉ một phần cột là NULL cũng cần kiểm tra theo DBMS và có thể cần thêm CHECK để bắt buộc toàn bộ khóa hoặc cùng có giá trị, hoặc cùng để trống.

### 3.5. CHECK và NOT NULL mô tả miền giá trị

Khóa chỉ mô tả danh tính và tính duy nhất. Dữ liệu còn cần các điều kiện miền giá trị:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    status     VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'DISCONTINUED'))
);
~~~

NOT NULL bảo đảm trường bắt buộc được cung cấp. CHECK giới hạn giá trị hợp lệ. Tuy nhiên, cần hiểu cách DBMS đánh giá biểu thức có NULL: trong SQL, CHECK thường chỉ từ chối khi biểu thức là FALSE; kết quả UNKNOWN do NULL có thể được chấp nhận. Vì vậy, nếu giá trị không được phép thiếu, hãy kết hợp NOT NULL với CHECK.

## 4. Các giả định đầu vào cần được xác định

Một truy vấn khai báo thường ngầm dựa trên những giả định về dữ liệu. Nếu không nêu rõ, người viết có thể hiểu một điều còn engine hoặc hệ thống nguồn lại thực hiện điều khác.

### 4.1. Cấu trúc và kiểu dữ liệu

Cần xác định mỗi trường có kiểu gì, có bắt buộc hay không, có độ dài hoặc độ chính xác ra sao. Ví dụ, số tiền nên có kiểu thập phân phù hợp thay vì số dấu phẩy động nhị phân nếu nghiệp vụ cần tính toán tiền tệ chính xác. Mốc thời gian cần xác định múi giờ hoặc quy ước lưu UTC. Mã định danh cần xác định kiểu, độ dài và quy tắc chuẩn hóa.

Nếu một trường đôi khi là chuỗi, đôi khi là số, hoặc ngày tháng được gửi theo nhiều định dạng, engine phải thực hiện chuyển đổi và có thể gặp lỗi hoặc kết quả khác nhau. Hợp đồng đầu vào nên mô tả kiểu và định dạng được chấp nhận.

### 4.2. Tính duy nhất và hạt dữ liệu (grain)

Hạt dữ liệu là ý nghĩa của một hàng trong bảng hoặc một phần tử trong luồng. Ví dụ:

- Một hàng trong orders đại diện cho một đơn hàng.
- Một hàng trong order_items đại diện cho một dòng sản phẩm trong đơn.
- Một hàng trong daily_sales đại diện cho tổng doanh số của một cửa hàng trong một ngày.

Nếu không xác định grain, người viết dễ nối hoặc tổng hợp ở sai cấp độ. Khóa thường là cách thể hiện grain: order_id nhận diện đơn hàng; (order_id, line_no) nhận diện dòng hàng; (store_id, sales_date) nhận diện tổng hợp ngày.

### 4.3. NULL, thiếu trường và giá trị mặc định

Cần phân biệt:

- Trường không được gửi trong payload.
- Trường được gửi với giá trị null.
- Trường được gửi với chuỗi rỗng hoặc số 0.
- Trường được gán giá trị mặc định ở tầng ứng dụng hoặc cơ sở dữ liệu.

Các trường hợp này có thể mang ý nghĩa khác nhau. Ví dụ, khi cập nhật hồ sơ, trường bị bỏ qua có thể có nghĩa “giữ nguyên giá trị cũ”, còn null có thể có nghĩa “xóa thông tin”. Nếu hệ thống nhập dữ liệu gộp cả hai thành NULL, nó có thể ghi đè dữ liệu hợp lệ hoặc làm mất thông tin.

Tương tự, 0 là một giá trị số thực, không phải giá trị thiếu. Không nên dùng một giá trị mặc định tùy tiện để đại diện cho thông tin không biết nếu điều đó làm mất khả năng phân biệt.

### 4.4. Miền giá trị và quy tắc nghiệp vụ

Một trường có kiểu số vẫn có thể chỉ nhận miền giá trị nhỏ hơn: số lượng không âm, tỷ lệ trong khoảng 0 đến 1, tuổi trong phạm vi nghiệp vụ hoặc trạng thái thuộc tập cho phép. Những điều kiện này nên được xác thực tại biên nhận dữ liệu và, khi phù hợp, được bảo vệ bằng ràng buộc ở cơ sở dữ liệu.

Ngoài kiểu dữ liệu, cần xác định quy tắc nghiệp vụ như đơn hàng đã hủy có được tính doanh thu không, một khách hàng có thể có nhiều địa chỉ chính hay không, hay một mã bên ngoài có được tái sử dụng sau khi bản ghi bị xóa không.

### 4.5. Tính đầy đủ, trùng lặp và nguồn gốc dữ liệu

Dữ liệu từ API, file CSV, hệ thống cũ hoặc message queue có thể thiếu hàng, gửi trùng hoặc đến sai thứ tự. Cần xác định:

- Một bản ghi có thể được gửi lại bao nhiêu lần?
- Khóa nào nhận diện cùng một sự kiện hoặc cùng một đối tượng?
- Khi hai bản ghi cùng khóa nhưng nội dung khác nhau, quy tắc chọn hoặc xử lý xung đột là gì?
- Có cho phép dữ liệu đến muộn hoặc cập nhật ngược thời gian không?
- Dữ liệu được xem là hoàn chỉnh khi nào?

Không nên tự động chọn hàng đầu tiên hoặc hàng cuối cùng khi gặp dữ liệu trùng nếu chưa có quy tắc xác định. Có thể cần đưa bản ghi vào vùng cách ly, ghi nhận xung đột và yêu cầu xử lý.

## 5. Khóa và tính duy nhất ảnh hưởng đến phép nối và tổng hợp ra sao?

Một trong những tác động rõ nhất của khóa là xác định số lượng hàng có thể sinh ra khi thực hiện phép nối.

### 5.1. Quan hệ một-một, một-nhiều và nhiều-nhiều

Giả sử bảng customers có khóa chính customer_id, còn bảng orders có khóa chính order_id và customer_id là khóa ngoại. Một khách hàng có thể có nhiều đơn hàng, nhưng mỗi đơn hàng thuộc tối đa một khách hàng.

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
    ON o.customer_id = c.customer_id;
~~~

Với ràng buộc khóa chính ở customers, mỗi đơn hàng khớp tối đa một khách hàng. Nếu bỏ hoặc vi phạm tính duy nhất của customers.customer_id, một đơn hàng có thể xuất hiện nhiều lần trong kết quả nối.

Với quan hệ nhiều-nhiều, bảng liên kết thường dùng khóa ghép:

~~~sql
CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

Khóa ghép ngăn cùng một sinh viên đăng ký cùng một khóa học hai lần. Nếu nghiệp vụ cho phép đăng ký lại theo học kỳ, grain phải thay đổi và khóa có thể là (student_id, course_id, term_id).

### 5.2. Dữ liệu trùng có thể làm phép tổng hợp sai

Giả sử một đơn hàng có tổng tiền 500.000 và có ba dòng sản phẩm. Nếu nối orders với order_items, tổng tiền đơn hàng sẽ được lặp ba lần trong kết quả trung gian. Truy vấn:

~~~sql
SELECT SUM(o.total_amount)
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id;
~~~

sẽ cộng tổng đơn hàng theo số dòng sản phẩm, thay vì cộng mỗi đơn một lần. Đây là lỗi grain và cardinality, không phải lỗi cú pháp.

Có thể tổng hợp dòng hàng trước, hoặc tổng hợp đơn hàng ở cấp đơn trước khi nối với dữ liệu có nhiều hàng con. Nếu cần điều kiện từ order_items, hãy xác định tập đơn thỏa điều kiện bằng EXISTS hoặc tạo tập đơn duy nhất trước khi cộng:

~~~sql
SELECT SUM(o.total_amount)
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.order_id = o.order_id
      AND i.product_id = 10
);
~~~

EXISTS kiểm tra có ít nhất một dòng phù hợp và không nhân bản đơn hàng khi có nhiều dòng con khớp.

### 5.3. DISTINCT không thay thế cho ràng buộc khóa

SELECT DISTINCT loại bỏ các hàng trùng trong kết quả chiếu. Nó không chứng minh rằng dữ liệu nguồn có khóa đúng, cũng không ngăn dữ liệu trùng được ghi vào bảng. Nếu dùng DISTINCT để che một phép nối sai cardinality, phép tổng hợp hoặc các cột khác vẫn có thể bị sai.

Ví dụ, DISTINCT customer_id chỉ loại các mã khách hàng lặp trong kết quả. Nó không giải quyết việc một đơn hàng bị nối với hai hàng khách hàng có nội dung khác nhau. Cần xác định và bảo vệ khóa ở nguồn dữ liệu, sau đó thiết kế phép nối theo đúng grain.

### 5.4. Khóa giúp engine suy luận cardinality

Khi DBMS biết cột nào là duy nhất và cột nào tham chiếu khóa khác, bộ tối ưu có thể ước lượng số hàng sau phép nối chính xác hơn. Tùy DBMS và cấu trúc truy vấn, các ràng buộc còn có thể hỗ trợ loại bỏ phép nối không cần thiết hoặc lựa chọn thuật toán nối phù hợp.

Thống kê dữ liệu (statistics) giúp ước lượng phân bố và số lượng giá trị khác nhau; ràng buộc khóa cung cấp sự bảo đảm logic. Hai nguồn thông tin này có vai trò khác nhau. Thống kê có thể cũ hoặc chỉ là ước lượng, còn ràng buộc được DBMS thực thi là điều kiện dữ liệu phải tuân thủ.

Nếu người viết biết dữ liệu đang duy nhất nhưng không khai báo ràng buộc, engine có thể không được phép dựa vào điều đó. Ngược lại, khai báo ràng buộc sai hoặc tắt kiểm tra ràng buộc có thể khiến engine và ứng dụng dựa vào một sự thật không còn đúng.

## 6. Khóa trong Java Stream và cấu trúc dữ liệu

Java Stream không tự biết khóa nghiệp vụ của một đối tượng. Phép distinct() dựa trên quy tắc bằng nhau của đối tượng, thường được biểu diễn qua equals() và hashCode(). Nếu hai đối tượng khách hàng có cùng email nhưng lớp Customer so sánh theo id, distinct() sẽ giữ cả hai.

Ví dụ:

~~~java
List<Customer> uniqueByTenantAndCode =
    customers.stream()
        .collect(Collectors.toMap(
            c -> new CustomerKey(c.tenantId(), c.externalCode()),
            Function.identity(),
            (first, second) -> first
        ))
        .values()
        .stream()
        .toList();
~~~

Đoạn code trên tạo map theo cặp (tenantId, externalCode). Tuy nhiên, hàm gộp (first, second) -> first đang âm thầm chọn bản ghi đầu tiên khi có trùng khóa. Đây chỉ là quy tắc đúng nếu nghiệp vụ xác định rõ bản ghi đầu tiên là bản ghi được giữ và thứ tự nguồn đáng tin cậy. Nếu hai bản ghi cùng khóa nhưng dữ liệu khác nhau, chọn tùy ý có thể che giấu xung đột.

Một cách an toàn hơn là phát hiện trùng và xử lý rõ:

~~~java
Map<CustomerKey, Customer> byKey = new HashMap<>();

for (Customer customer : customers) {
    CustomerKey key =
        new CustomerKey(customer.tenantId(), customer.externalCode());

    Customer previous = byKey.putIfAbsent(key, customer);
    if (previous != null && !previous.equals(customer)) {
        throw new IllegalStateException(
            "Conflicting customers for key " + key
        );
    }
}
~~~

Ví dụ này cho thấy cần phân biệt hai tình huống: bản ghi trùng hoàn toàn có thể là gửi lặp, còn cùng khóa nhưng nội dung khác nhau là xung đột dữ liệu. Chính sách xử lý cần được quyết định theo hợp đồng đầu vào.

Với Collectors.toMap, nếu không cung cấp hàm gộp và có khóa trùng, thao tác thu thập sẽ báo lỗi. Hành vi này có thể hữu ích vì nó làm lộ giả định duy nhất bị vi phạm. Nếu có hàm gộp, hãy đặt quy tắc chọn bản ghi hoặc kết hợp giá trị thành logic rõ ràng và có kiểm thử.

## 7. Khóa và ràng buộc trong logic/constraint, DSL và desired state

### 7.1. Logic và constraint

Trong mô hình ràng buộc, tính duy nhất có thể được biểu diễn bằng điều kiện như all_different:

~~~text
all_different(customer_id_1, customer_id_2, customer_id_3)
~~~

Điều kiện này bảo đảm các biến trong phạm vi mô hình nhận giá trị khác nhau. Tuy nhiên, nó chỉ có ý nghĩa nếu phạm vi biến và miền giá trị đã được xác định đúng. Nếu mã khách hàng chỉ duy nhất trong từng tổ chức, ràng buộc phải xét cặp (tenant_id, customer_id) hoặc mô hình hóa phạm vi tổ chức phù hợp.

Trong lập trình logic, một quan hệ có thể được xem là hàm nếu các thuộc tính đầu vào xác định duy nhất thuộc tính đầu ra. Ví dụ, nếu mỗi (tenant_id, customer_id) xác định đúng một email chính, ta có phụ thuộc hàm:

~~~text
(tenant_id, customer_id) -> primary_email
~~~

Nếu dữ liệu có hai email chính cho cùng khách hàng, giả định hàm này bị vi phạm. Bộ giải hoặc truy vấn có thể đưa ra nhiều kết quả hợp lệ theo mô hình đã khai báo, nhưng kết quả đó không còn khớp với quy tắc nghiệp vụ dự kiến.

### 7.2. DSL và build graph

Trong DSL mô tả tác vụ, khóa có thể là tên tác vụ hoặc định danh artifact. Nếu hai tác vụ cùng tên trong một phạm vi mà engine coi tên là duy nhất, cần xác định phạm vi namespace hoặc tạo khóa ghép như (project, task_name).

Với build graph, định danh đầu ra cũng quan trọng. Nếu hai tác vụ ghi cùng một file đích nhưng engine không biết chúng xung đột, chạy song song có thể làm hỏng kết quả. Khai báo input/output và quan hệ phụ thuộc giúp engine nhận ra tài nguyên nào được đọc hoặc ghi.

### 7.3. Desired state và danh tính tài nguyên

Trong hệ thống desired state, tên hoặc cặp namespace/name thường đóng vai trò định danh tài nguyên. Một controller cần biết một cấu hình mới đang mô tả tài nguyên cũ cần cập nhật hay tài nguyên mới cần tạo.

Nếu định danh không ổn định, controller có thể tạo tài nguyên trùng hoặc xóa nhầm tài nguyên. Nếu hai cấu hình dùng cùng định danh nhưng ý nghĩa khác nhau, cần quy tắc sở hữu, version hoặc namespace để phân biệt.

Tính duy nhất ở đây bảo vệ danh tính trong suốt vòng đời reconcile. Một trạng thái đích có thể được áp dụng nhiều lần; định danh ổn định giúp hệ thống nhận ra cùng một đối tượng qua các lần áp dụng.

## 8. Kiểm tra và bảo vệ giả định dữ liệu

Giả định đầu vào cần được kiểm chứng ở nơi có thể bảo đảm nó. Kiểm tra ở tầng ứng dụng giúp trả lỗi dễ hiểu, nhưng ràng buộc tại cơ sở dữ liệu mới bảo vệ được tính toàn vẹn khi có nhiều tiến trình ghi đồng thời.

### 8.1. Không chỉ kiểm tra trước khi ghi

Một mẫu dễ mắc lỗi là:

~~~text
1. SELECT để kiểm tra email đã tồn tại chưa
2. Nếu chưa có thì INSERT khách hàng mới
~~~

Hai request đồng thời có thể cùng kiểm tra và cùng thấy email chưa tồn tại, sau đó cùng insert. Đây là race condition. Cần ràng buộc UNIQUE ở cơ sở dữ liệu làm lớp bảo vệ cuối cùng; ứng dụng bắt lỗi vi phạm và chuyển thành phản hồi phù hợp.

Kiểm tra trước khi ghi vẫn hữu ích để đưa thông báo sớm, nhưng không thay thế ràng buộc nguyên tử ở nơi lưu trữ.

### 8.2. Kiểm tra chất lượng dữ liệu hiện có

Khi thêm ràng buộc vào một bảng đã tồn tại, cần kiểm tra dữ liệu trước:

~~~sql
SELECT tenant_id, external_code, COUNT(*) AS occurrences
FROM external_accounts
GROUP BY tenant_id, external_code
HAVING COUNT(*) > 1;
~~~

Truy vấn này tìm các cặp khóa bị lặp. Cũng cần kiểm tra NULL, giá trị sai định dạng, khóa ngoại mồ côi và dữ liệu nằm ngoài miền cho phép. Nếu dữ liệu cũ vi phạm, phải xác định quy tắc xử lý trùng trước khi bật ràng buộc. Không nên xóa tùy tiện một bản ghi chỉ vì nó làm cho phép thêm UNIQUE thất bại.

### 8.3. Kiểm thử ràng buộc và giả định ở nhiều cấp

| Cấp kiểm tra | Nội dung | Ví dụ |
|---|---|---|
| Schema/database | Ràng buộc được thực thi thật | Thử insert khóa trùng, khóa ngoại mồ côi, giá trị NULL |
| Application boundary | Payload được xác thực trước khi xử lý | Kiểm tra kiểu, trường bắt buộc, chuẩn hóa mã |
| Pipeline/ingestion | Dữ liệu nguồn có đúng hợp đồng | Phát hiện bản ghi lặp, sai schema, sự kiện đến muộn |
| Query/transform | Grain và cardinality được giữ đúng | So sánh số hàng trước/sau join, kiểm tra tổng hợp |
| Regression/property test | Bất biến vẫn đúng với nhiều bộ dữ liệu | Sinh nhiều khóa, dữ liệu trùng, thiếu và giá trị biên |

Một số bất biến hữu ích để kiểm thử:

- Mỗi khóa chính xác định tối đa một hàng.
- Mỗi khóa ngoại khác NULL tham chiếu đến một hàng cha tồn tại.
- Số lượng bản ghi sau phép nối phù hợp với quan hệ một-một hoặc một-nhiều đã khai báo.
- Tổng số tiền ở cấp đơn không bị nhân theo số dòng chi tiết.
- Dữ liệu cùng khóa nhưng khác nội dung được xử lý theo chính sách xung đột đã chọn.
- Việc nhập lại cùng một sự kiện không tạo thêm đối tượng nếu hợp đồng yêu cầu idempotency.

### 8.4. Quan sát giả định theo thời gian

Dữ liệu có thể thay đổi sau khi kiểm thử. Một nguồn tích hợp mới có thể bắt đầu gửi mã trùng, một phiên bản ứng dụng có thể bỏ qua trường bắt buộc hoặc quy tắc collation có thể thay đổi. Vì vậy, ngoài ràng buộc cứng, hệ thống lớn nên có kiểm tra chất lượng định kỳ, metric về số bản ghi bị từ chối, cảnh báo về tỷ lệ trùng và quy trình xử lý dữ liệu bất thường.

Nếu ràng buộc bị vô hiệu hóa tạm thời trong quá trình tải dữ liệu hoặc migration, cần có bước xác minh và bật lại. Engine chỉ có thể dựa vào bảo đảm đang có hiệu lực tại thời điểm thực thi.

## 9. Những nhầm lẫn thường gặp

- **Nhầm chỉ mục với khóa:** chỉ mục thường giúp truy cập nhanh; chỉ mục duy nhất hoặc ràng buộc UNIQUE mới bảo vệ tính duy nhất. Một chỉ mục không duy nhất không chứng minh không có bản ghi trùng.
- **Nhầm khóa chính với mọi định danh nghiệp vụ:** khóa chính nhận diện hàng trong bảng, nhưng mã bên ngoài hoặc email vẫn có thể cần ràng buộc duy nhất riêng.
- **Quên phạm vi của khóa ghép:** mã chỉ duy nhất trong tenant, cửa hàng hoặc hệ thống nguồn cần đi cùng thuộc tính phạm vi.
- **Coi NULL là chuỗi rỗng hoặc giá trị duy nhất:** NULL có ngữ nghĩa riêng và quy tắc của UNIQUE khác nhau giữa DBMS.
- **Dùng DISTINCT để che dữ liệu sai:** loại trùng ở kết quả truy vấn không sửa được vi phạm khóa trong nguồn.
- **Chọn bản ghi trùng tùy tiện:** lấy hàng đầu tiên hoặc cuối cùng chỉ hợp lệ khi có thứ tự và quy tắc nghiệp vụ xác định.
- **Kiểm tra duy nhất ở ứng dụng nhưng không bảo vệ ở database:** các request đồng thời vẫn có thể tạo bản ghi trùng.
- **Không xác định grain trước khi join:** phép nối một-nhiều có thể nhân bản giá trị ở cấp cha và làm sai phép tổng hợp.
- **Khai báo ràng buộc không phản ánh dữ liệu thật:** engine có thể tối ưu dựa trên điều kiện được tin là đúng, trong khi dữ liệu hoặc cấu hình vận hành đã vi phạm điều kiện đó.

## 10. Nguyên tắc thiết kế

Một mô hình dữ liệu khai báo tốt trả lời được bốn câu hỏi: mỗi hàng đại diện cho điều gì, khóa nào nhận diện hàng, giá trị nào được phép thiếu hoặc lặp, và quan hệ giữa các tập dữ liệu được bảo đảm ra sao.

Hãy chọn khóa theo danh tính nghiệp vụ và phạm vi thực tế; dùng PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL và CHECK để biến giả định quan trọng thành ràng buộc có thể kiểm chứng. Chuẩn hóa và so sánh dữ liệu nhất quán ở mọi đường ghi. Xác định grain trước khi nối hoặc tổng hợp. Khi dữ liệu đến từ bên ngoài, kiểm tra schema, tính duy nhất, tính đầy đủ và chính sách xử lý xung đột.

Những thông tin này vừa bảo vệ tính đúng đắn vừa giúp engine tối ưu. Khóa và ràng buộc rõ ràng cho biết phép nối có thể tạo bao nhiêu hàng, nhóm nào có thể là duy nhất và quan hệ nào được phép tồn tại. Khi giả định chưa chắc chắn, hãy xác thực hoặc cách ly dữ liệu trước khi dựa vào nó. **Engine có thể chọn cách thực thi, nhưng hợp đồng dữ liệu phải được người thiết kế xác định và bảo vệ.**
