# Quan hệ, bộ giá trị, thuộc tính và miền dữ liệu

Trong lập trình khai báo, một chương trình thường mô tả điều kiện mà dữ liệu cần thỏa mãn hoặc tập kết quả cần nhận. Để làm được điều đó, trước hết phải hiểu dữ liệu được tổ chức thành những đơn vị nào và quan hệ giữa các đơn vị được biểu diễn ra sao.

Mô hình quan hệ cung cấp một nền tảng rõ ràng: **quan hệ (relation)** là một tập các **bộ giá trị (tuple)**; mỗi bộ gán giá trị cho các **thuộc tính (attribute)**; mỗi thuộc tính nhận giá trị từ một **miền dữ liệu (domain)**. Bốn khái niệm này giúp ta mô tả cấu trúc dữ liệu độc lập với cách lưu trữ vật lý.

Bài viết giải thích các khái niệm đó, phân biệt lược đồ với dữ liệu cụ thể, liên hệ mô hình quan hệ với SQL, Java Stream, lập trình logic và ràng buộc, rồi chỉ ra cách kiểm tra tính đúng đắn của dữ liệu.

## 1. Bức tranh tổng thể của mô hình quan hệ

Giả sử một hệ thống bán hàng cần lưu thông tin khách hàng. Ta có thể mô tả một quan hệ tên là Customer với ba thuộc tính:

| customer_id | full_name | email |
|---:|---|---|
| 101 | Nguyễn An | an@example.test |
| 102 | Trần Bình | binh@example.test |
| 103 | Lê Chi | chi@example.test |

Có thể đọc bảng này theo bốn lớp:

- **Quan hệ Customer:** tập dữ liệu khách hàng đang được xét.
- **Bộ giá trị:** mỗi dòng mô tả một khách hàng, ví dụ bộ có customer_id là 101.
- **Thuộc tính:** customer_id, full_name và email là các thành phần có tên trong mỗi bộ.
- **Miền dữ liệu:** customer_id có miền số nguyên dương; full_name có miền chuỗi tên hợp lệ; email có miền các địa chỉ email được hệ thống chấp nhận.

~~~mermaid
flowchart TD
    R["Quan hệ Customer"] --> T1["Bộ giá trị khách hàng 101"]
    R --> T2["Bộ giá trị khách hàng 102"]
    R --> T3["Bộ giá trị khách hàng 103"]
    T1 --> A1["Thuộc tính customer_id"]
    T1 --> A2["Thuộc tính full_name"]
    T1 --> A3["Thuộc tính email"]
    A1 --> D1["Miền số nguyên dương"]
    A2 --> D2["Miền chuỗi tên"]
    A3 --> D3["Miền địa chỉ email hợp lệ"]
~~~

Đây là cách nhìn logic. Khi lưu trong cơ sở dữ liệu, dữ liệu có thể nằm trong trang đĩa, chỉ mục, file hoặc bộ nhớ đệm. Những chi tiết đó không làm thay đổi ý nghĩa logic của quan hệ.

## 2. Quan hệ (Relation)

Trong mô hình quan hệ, một quan hệ là một tập hợp các bộ giá trị có cùng cấu trúc thuộc tính. Tên quan hệ giúp xác định ý nghĩa nghiệp vụ, ví dụ Customer, Order hoặc Product.

### 2.1. Lược đồ và thể hiện quan hệ

Cần phân biệt hai khái niệm:

- **Lược đồ quan hệ (relation schema):** mô tả cấu trúc, gồm tên quan hệ và các thuộc tính cùng miền dữ liệu tương ứng.
- **Thể hiện quan hệ (relation instance):** tập các bộ giá trị đang tồn tại tại một thời điểm.

Ví dụ:

~~~text
Customer(customer_id: PositiveInteger,
         full_name: PersonName,
         email: EmailAddress)
~~~

Đây là lược đồ. Ba bộ khách hàng ở bảng phía trên là một thể hiện cụ thể của lược đồ đó. Ngày mai, tập khách hàng có thể thêm hoặc xóa bộ, nhưng lược đồ có thể vẫn giữ nguyên.

Lược đồ thường thay đổi chậm hơn dữ liệu. Thay đổi lược đồ, chẳng hạn thêm thuộc tính phone_number, là thay đổi cấu trúc mà các chương trình truy vấn, ánh xạ và kiểm thử phải hiểu.

### 2.2. Quan hệ có ngữ nghĩa tập hợp

Theo mô hình quan hệ cổ điển, một quan hệ là một **tập hợp** các bộ:

- Không có bộ trùng lặp.
- Thứ tự các bộ không có ý nghĩa.
- Thứ tự liệt kê thuộc tính trong một bộ không quyết định ý nghĩa; thuộc tính được nhận diện bằng tên và vị trí tương ứng trong lược đồ.

Điều này khác với một bảng kết quả SQL thông thường. SQL thường dùng ngữ nghĩa bag (multiset, tập đa), vì vậy một truy vấn có thể trả về nhiều dòng giống nhau, chẳng hạn khi phép chiếu bỏ đi khóa hoặc khi JOIN tạo nhiều kết quả có cùng giá trị hiển thị. DISTINCT loại các dòng trùng trong kết quả truy vấn. SQL cũng không bảo đảm thứ tự dòng nếu thiếu ORDER BY.

| Đặc điểm | Quan hệ theo mô hình toán học | Kết quả truy vấn SQL thông thường |
|---|---|---|
| Bộ trùng lặp | Không có | Có thể có |
| Thứ tự dòng | Không có | Không được bảo đảm nếu thiếu ORDER BY |
| Thuộc tính | Được xác định bởi lược đồ | Được biểu diễn thành cột |
| Giá trị | Thuộc miền đã quy định | Theo kiểu SQL, có thể kèm NULL |

Vì vậy, khi chuyển ý tưởng từ lý thuyết quan hệ sang SQL, phải nhớ rằng bảng SQL gần với quan hệ nhưng không hoàn toàn đồng nhất với quan hệ toán học.

### 2.3. Bậc và lực lượng

Hai số đo thường dùng:

- **Bậc (degree):** số thuộc tính trong lược đồ quan hệ.
- **Lực lượng (cardinality):** số bộ trong thể hiện quan hệ tại thời điểm xét.

Với Customer có ba thuộc tính và hiện có ba khách hàng, degree bằng 3 và cardinality bằng 3. Khi thêm khách hàng, cardinality tăng; khi thêm thuộc tính mới vào lược đồ, degree tăng.

Không nên nhầm cardinality của quan hệ với cardinality ước lượng mà query optimizer sử dụng. Trong tối ưu truy vấn, cardinality estimate thường là ước lượng số dòng trung gian hoặc đầu ra của một toán tử.

## 3. Bộ giá trị (Tuple)

Một tuple là một đơn vị dữ liệu trong quan hệ. Với lược đồ Customer ở trên, một tuple có thể được hiểu là:

~~~text
{
  customer_id: 101,
  full_name: "Nguyễn An",
  email: "an@example.test"
}
~~~

Tuple gán một giá trị cho mỗi thuộc tính của lược đồ. Giá trị phải thuộc miền tương ứng. Vì thế, tuple có cấu trúc nhất quán với các tuple khác trong cùng quan hệ.

### 3.1. Tuple không chỉ là một dòng được đánh số

Trong giao diện bảng, ta thường đọc dữ liệu theo vị trí dòng và cột. Trong mô hình quan hệ, tuple là một ánh xạ từ tên thuộc tính đến giá trị. Điều này giúp tránh nhầm lẫn khi thay đổi thứ tự cột hiển thị.

Ví dụ, hai cách trình bày sau mang cùng thông tin nếu tên thuộc tính được giữ đúng:

~~~text
(customer_id = 101, full_name = "Nguyễn An")
(full_name = "Nguyễn An", customer_id = 101)
~~~

Tuple không có thứ tự dòng trong quan hệ. Tuy nhiên, một số định dạng trao đổi hoặc ngôn ngữ lập trình biểu diễn record bằng cấu trúc có thứ tự trường. Khi chuyển đổi, cần ánh xạ theo tên và schema thay vì mặc định vị trí luôn tương ứng.

### 3.2. Tuple bằng nhau và trùng lặp

Hai tuple được xem là bằng nhau khi chúng có cùng cấu trúc và giá trị tương ứng bằng nhau theo ngữ nghĩa của miền dữ liệu. Trong quan hệ toán học, hai tuple bằng nhau không thể xuất hiện như hai phần tử riêng biệt của cùng một tập.

Trong SQL, hai dòng giống nhau có thể cùng tồn tại trong bảng nếu không có khóa hoặc ràng buộc loại trùng. Điều này có thể làm thay đổi kết quả COUNT, SUM hoặc phép JOIN. Nếu nghiệp vụ yêu cầu một khách hàng chỉ có một bản ghi theo customer_id, hãy biểu đạt điều đó bằng PRIMARY KEY hoặc UNIQUE thay vì dựa vào giả định dữ liệu tự nhiên không trùng.

### 3.3. Giá trị thiếu và NULL

Mô hình quan hệ cổ điển giả định mỗi thuộc tính trong mỗi tuple có một giá trị thuộc miền. SQL bổ sung NULL để biểu diễn thông tin chưa biết, không áp dụng hoặc bị thiếu. NULL không giống chuỗi rỗng, số 0 hay một giá trị thông thường của miền.

Trong SQL:

~~~sql
SELECT customer_id
FROM Customer
WHERE email IS NULL;
~~~

Không nên viết email = NULL để kiểm tra giá trị thiếu, vì so sánh với NULL tuân theo logic ba giá trị và thường cho kết quả UNKNOWN. Điều kiện WHERE chỉ giữ các dòng có biểu thức TRUE.

Khi thiết kế dữ liệu, cần xác định thuộc tính nào bắt buộc có giá trị, thuộc tính nào có thể thiếu và ý nghĩa của sự thiếu đó. Ràng buộc NOT NULL là một cách biểu đạt yêu cầu thuộc tính phải có giá trị trong SQL.

## 4. Thuộc tính (Attribute)

Thuộc tính là một thành phần có tên trong lược đồ quan hệ. Nó mô tả một khía cạnh của đối tượng hoặc sự kiện được lưu.

Ví dụ trong Order:

| Thuộc tính | Ý nghĩa |
|---|---|
| order_id | Mã đơn hàng |
| customer_id | Khách hàng đặt đơn |
| created_at | Thời điểm tạo |
| total_amount | Tổng tiền |
| status | Trạng thái đơn |

### 4.1. Tên thuộc tính và phạm vi

Tên thuộc tính cần rõ nghĩa và nhất quán. Trong một lược đồ quan hệ, mỗi thuộc tính cần được phân biệt để một tuple xác định được giá trị tương ứng. Hai quan hệ khác nhau có thể có thuộc tính cùng tên, chẳng hạn Customer.customer_id và Order.customer_id.

Khi kết hợp hai quan hệ, cần xác định thuộc tính nào đến từ quan hệ nào. Trong SQL, alias và tên đủ điều kiện giúp tránh nhập nhằng:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id
FROM Customer AS c
JOIN Orders AS o
  ON o.customer_id = c.customer_id;
~~~

### 4.2. Thuộc tính mô tả dữ liệu, không phải quy trình

Một thuộc tính thường mô tả giá trị của đối tượng hoặc sự kiện. Ví dụ, total_amount là số tiền của đơn hàng; nó không tự mô tả các bước tính tổng. Quy tắc tính total_amount có thể nằm trong logic nghiệp vụ, biểu thức, trigger hoặc mã ứng dụng.

Phân biệt cấu trúc dữ liệu và quy tắc tính toán giúp xác định nơi cần kiểm thử. Nếu total_amount được tính từ quantity và unit_price, cần kiểm tra công thức và thời điểm cập nhật. Nếu nó được lưu trực tiếp, cần kiểm tra tính nhất quán giữa giá trị lưu và các thành phần nguồn.

### 4.3. Khóa và nhận diện tuple

Một quan hệ thường cần thuộc tính hoặc nhóm thuộc tính có thể nhận diện duy nhất từng tuple:

- **Superkey:** tập thuộc tính xác định duy nhất mỗi tuple.
- **Candidate key:** superkey tối thiểu, không thể bỏ bớt thuộc tính mà vẫn giữ tính duy nhất.
- **Primary key:** candidate key được chọn làm khóa chính.
- **Foreign key:** thuộc tính hoặc nhóm thuộc tính tham chiếu khóa của quan hệ khác.

Ví dụ, customer_id có thể là khóa chính của Customer. Order có order_id làm khóa chính và customer_id làm khóa ngoại tham chiếu Customer. Khóa không chỉ giúp tìm kiếm; nó biểu đạt bất biến về danh tính và quan hệ giữa các dữ liệu.

## 5. Miền dữ liệu (Domain)

Miền dữ liệu là tập hợp các giá trị hợp lệ mà một thuộc tính có thể nhận. Miền xác định ý nghĩa và giới hạn của dữ liệu.

Ví dụ:

| Thuộc tính | Miền dữ liệu minh họa | Điều kiện nghiệp vụ |
|---|---|---|
| customer_id | Số nguyên dương | Không được trùng trong Customer |
| email | Chuỗi theo định dạng email | Có thể bắt buộc duy nhất |
| total_amount | Số thập phân | Không âm |
| status | Một trong PENDING, PAID, CANCELLED | Chỉ nhận trạng thái đã định nghĩa |
| created_at | Thời điểm hợp lệ | Theo múi giờ và quy ước hệ thống |

### 5.1. Kiểu dữ liệu và miền dữ liệu có liên quan nhưng khác nhau

Kiểu dữ liệu (data type) thường xác định cách biểu diễn và các phép toán cơ bản, chẳng hạn integer, decimal, date hoặc string. Domain có thể được hiểu rộng hơn: kiểu cộng với các điều kiện và ý nghĩa nghiệp vụ.

Ví dụ, integer là một kiểu tổng quát. PositiveInteger là miền con gồm các số nguyên lớn hơn 0. CustomerId có thể là miền nghiệp vụ dựa trên PositiveInteger và có thêm yêu cầu duy nhất trong quan hệ Customer.

Một domain có thể được mô tả bởi:

- Tập giá trị cho phép.
- Kiểu hoặc cấu trúc biểu diễn.
- Các điều kiện hợp lệ như khoảng giá trị, định dạng hoặc tập giá trị liệt kê.
- Ngữ nghĩa của giá trị trong miền nghiệp vụ.

Trong thiết kế hệ thống, không nên dùng một kiểu quá rộng nếu nghiệp vụ có giới hạn rõ. Ví dụ, dùng số nguyên cho trạng thái đơn hàng khiến nhiều giá trị không có ý nghĩa có thể lọt vào dữ liệu; một miền liệt kê giúp giới hạn trạng thái hợp lệ.

### 5.2. Miền con và ràng buộc miền

Một thuộc tính có thể nhận giá trị từ một miền con của kiểu tổng quát. Ví dụ, tuổi có thể dùng kiểu integer nhưng miền nghiệp vụ là từ 0 đến 130. Số lượng hàng có thể là integer không âm. Tỷ lệ giảm giá có thể là decimal trong khoảng từ 0 đến 1.

Trong SQL, có thể dùng CHECK để biểu đạt một số ràng buộc:

~~~sql
CREATE TABLE Product (
    product_id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL CHECK (price >= 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'DISCONTINUED'))
);
~~~

Một số hệ quản trị hỗ trợ CREATE DOMAIN để đặt tên cho miền có kiểu và điều kiện dùng lại. Ví dụ theo cú pháp PostgreSQL:

~~~sql
CREATE DOMAIN positive_amount AS NUMERIC(12, 2)
    CHECK (VALUE >= 0);
~~~

Sau đó domain có thể được dùng cho nhiều thuộc tính cần cùng quy tắc. Khả năng và cú pháp hỗ trợ domain khác nhau giữa các hệ quản trị; CHECK trên cột là cách phổ biến hơn khi cần tính tương thích.

### 5.3. Miền dữ liệu và xác thực đầu vào

Ràng buộc miền nên được kiểm tra tại ranh giới phù hợp. Giao diện có thể kiểm tra sớm để người dùng nhận phản hồi nhanh; ứng dụng kiểm tra ngữ nghĩa nghiệp vụ; cơ sở dữ liệu giữ các ràng buộc toàn vẹn cuối cùng để bảo vệ dữ liệu trước mọi đường ghi.

Không nên chỉ dựa vào kiểm tra ở giao diện, vì dữ liệu có thể đến từ API, batch job, script hoặc dịch vụ khác. Nếu nhiều thành phần cùng ghi một nguồn dữ liệu, ràng buộc ở tầng lưu trữ giúp giữ bất biến nhất quán.

## 6. Kết hợp quan hệ, tuple, thuộc tính và miền thành một lược đồ

Một hệ thống bán hàng đơn giản có thể có các quan hệ:

~~~text
Customer(
    customer_id: PositiveInteger,
    full_name: PersonName,
    email: EmailAddress
)

Orders(
    order_id: PositiveInteger,
    customer_id: PositiveInteger,
    total_amount: NonNegativeMoney,
    status: OrderStatus
)
~~~

Trong đó:

- Customer và Orders là tên quan hệ.
- Mỗi dòng là một tuple.
- customer_id, full_name, email, order_id, total_amount và status là các thuộc tính.
- PositiveInteger, PersonName, EmailAddress, NonNegativeMoney và OrderStatus là các miền dữ liệu minh họa.
- Orders.customer_id tham chiếu Customer.customer_id, tạo quan hệ giữa đơn hàng và khách hàng.

Mô hình này cho phép diễn đạt các quy tắc:

1. Mỗi khách hàng có một mã định danh duy nhất.
2. Mỗi đơn hàng có một mã định danh duy nhất.
3. Mỗi đơn hàng thuộc về một khách hàng tồn tại.
4. Tổng tiền không âm.
5. Trạng thái đơn hàng thuộc tập giá trị được phép.

Một phần SQL tương ứng:

~~~sql
CREATE TABLE Customer (
    customer_id BIGINT PRIMARY KEY CHECK (customer_id > 0),
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE Orders (
    order_id BIGINT PRIMARY KEY CHECK (order_id > 0),
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id)
);
~~~

Đoạn SQL minh họa cách biểu đạt một phần miền và bất biến trong cơ sở dữ liệu. Quy tắc như email đúng định dạng, chuyển trạng thái hợp lệ theo vòng đời đơn hàng hoặc cách tính tổng tiền có thể cần thêm validation và logic nghiệp vụ.

## 7. Quan hệ và phép toán quan hệ

Khi dữ liệu đã được mô hình hóa thành quan hệ, ta có thể mô tả kết quả bằng các phép toán trên quan hệ. Những phép toán cơ bản gồm:

- **Selection (chọn):** lấy các tuple thỏa điều kiện.
- **Projection (chiếu):** giữ lại một số thuộc tính.
- **Union (hợp):** kết hợp các tuple từ hai quan hệ tương thích.
- **Difference (hiệu):** lấy các tuple có trong quan hệ thứ nhất nhưng không có trong quan hệ thứ hai.
- **Cartesian product (tích Descartes):** ghép mọi tuple của quan hệ này với mọi tuple của quan hệ kia.
- **Join (kết):** kết hợp các tuple theo điều kiện liên hệ.

Ví dụ, yêu cầu lấy các đơn hàng đã thanh toán của khách hàng 101 có thể mô tả:

~~~sql
SELECT order_id, total_amount
FROM Orders
WHERE customer_id = 101
  AND status = 'PAID';
~~~

Phép chọn thu hẹp tập tuple theo điều kiện; phép chiếu giữ lại order_id và total_amount. Câu SQL là cách viết cụ thể trên một hệ quản trị, còn đại số quan hệ cung cấp nền tảng toán học để suy luận về phép biến đổi.

### 7.1. Join và quan hệ giữa các bảng

Join cho phép kết hợp thông tin từ nhiều quan hệ:

~~~sql
SELECT c.customer_id, c.full_name, o.order_id, o.total_amount
FROM Customer AS c
JOIN Orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

Kết quả ghép mỗi khách hàng với các đơn hàng phù hợp. Một khách hàng có thể xuất hiện nhiều lần nếu có nhiều đơn đã thanh toán. Đây là kết quả đúng theo quan hệ một-nhiều giữa Customer và Orders.

Khi đọc join, hãy hỏi:

- Hai quan hệ liên hệ qua thuộc tính nào?
- Thuộc tính nối có khóa và khóa ngoại hay không?
- Một tuple ở bên trái có thể khớp bao nhiêu tuple ở bên phải?
- Điều gì xảy ra khi không có tuple khớp?
- Có cần giữ tuple không khớp bằng outer join hay không?

Các câu hỏi này giúp phát hiện join sai khóa, kết quả nhân bản ngoài dự kiến hoặc mất dữ liệu do dùng inner join.

## 8. Liên hệ với các cách biểu đạt khai báo khác

Các khái niệm quan hệ, tuple, thuộc tính và miền dữ liệu không chỉ dùng trong SQL. Chúng còn giúp hiểu dữ liệu khi đi qua các công nghệ khác nhau.

### 8.1. SQL

SQL thể hiện quan hệ dưới dạng bảng, tuple dưới dạng dòng, thuộc tính dưới dạng cột và miền dữ liệu qua kiểu cùng constraint. Query mô tả tập kết quả cần lấy. Query optimizer quyết định kế hoạch thực thi phù hợp.

Điểm cần nhớ là SQL có bag semantics trong nhiều phép toán và có NULL. Vì vậy, phải chủ động dùng khóa, DISTINCT, NOT NULL, CHECK, ORDER BY và các ràng buộc khác theo đúng yêu cầu.

### 8.2. Java Stream

Trong Java, dữ liệu thường được biểu diễn thành các object hoặc record:

~~~java
record Customer(long customerId, String fullName, String email) {}
~~~

Một List<Customer> có thể được xử lý bằng Stream:

~~~java
List<String> names = customers.stream()
    .filter(customer -> customer.customerId() > 0)
    .map(Customer::fullName)
    .toList();
~~~

Record cung cấp cấu trúc thuộc tính; kiểu Java giới hạn một phần miền giá trị; validation bổ sung các điều kiện nghiệp vụ. Stream mô tả pipeline lọc và ánh xạ phần tử.

Tuy nhiên, List là một chuỗi có thứ tự và có thể chứa phần tử trùng. Nó không tự động có ngữ nghĩa tập hợp của relation. Nếu muốn loại trùng, phải xác định rõ tiêu chí bằng equals/hashCode, distinct hoặc tập hợp phù hợp. Nếu muốn kiểm tra khóa duy nhất, cần biểu đạt bằng validation hoặc cấu trúc tra cứu.

### 8.3. Lập trình logic

Trong Datalog, một quan hệ có thể được biểu diễn bằng predicate và các facts là những tuple của quan hệ đó:

~~~prolog
customer(101, "Nguyen An").
customer(102, "Tran Binh").
orders(5001, 101, 250000).
orders(5002, 101, 400000).
~~~

Predicate customer có hai đối số; mỗi fact là một tuple. Tên predicate và vị trí đối số xác định ý nghĩa của từng thuộc tính. Một hệ thống có thể áp dụng quy ước kiểu hoặc kiểm tra dữ liệu để bảo đảm đối số thuộc miền phù hợp.

Rule có thể kết hợp các quan hệ:

~~~prolog
customer_with_paid_order(CustomerId) :-
    orders(OrderId, CustomerId, Amount),
    paid(OrderId),
    Amount > 0.
~~~

Ở đây engine tìm các binding thỏa điều kiện của rule. Có thể xem đây là một cách mô tả quan hệ kết quả từ các quan hệ đầu vào.

### 8.4. Constraint programming

Trong constraint programming, miền dữ liệu trở thành miền giá trị của biến. Ví dụ, biến assigned_employee có thể nhận một trong các nhân viên đủ điều kiện. Ràng buộc xác định những tổ hợp giá trị nào được phép.

~~~text
assigned_employee[shift_1] in {employee_1, employee_2, employee_3}
assigned_employee[shift_2] in {employee_1, employee_2, employee_3}
assigned_employee[shift_1] != assigned_employee[shift_2]
~~~

Miền giá trị giới hạn không gian tìm kiếm; constraint loại các tổ hợp không hợp lệ. Solver tìm một phép gán thỏa tất cả điều kiện hoặc báo không có nghiệm.

### 8.5. DSL và desired state

Một DSL có thể đặt tên cho các miền dữ liệu và biểu đạt điều kiện trên thuộc tính bằng cú pháp gần ngôn ngữ nghiệp vụ. Ví dụ, quy tắc “total_amount phải không âm” có thể được khai báo trong schema hoặc DSL validation. Engine DSL diễn giải quy tắc theo ngữ nghĩa đã định nghĩa.

Desired-state configuration cũng là dữ liệu có cấu trúc: tên trường tương tự thuộc tính, mỗi cấu hình là một cấu trúc giá trị, còn schema xác định miền hợp lệ. Controller kiểm tra cấu hình, so sánh trạng thái thực tế và thực hiện hành động để đạt trạng thái mong muốn. Trong trường hợp này, dữ liệu khai báo mô tả tài nguyên và trạng thái, chứ không chỉ là các dòng trong bảng.

## 9. Kiểm tra chất lượng mô hình dữ liệu

Một lược đồ tốt phải mô tả đúng miền nghiệp vụ và bảo vệ được các bất biến quan trọng. Có thể dùng checklist sau khi thiết kế một quan hệ:

| Nội dung | Câu hỏi kiểm tra | Cách biểu đạt thường gặp |
|---|---|---|
| Danh tính | Điều gì nhận diện duy nhất một tuple? | PRIMARY KEY, candidate key |
| Miền dữ liệu | Giá trị nào được phép? | Kiểu, domain, CHECK, enum |
| Bắt buộc | Thuộc tính có thể thiếu không? | NOT NULL, validation |
| Duy nhất | Hai tuple có thể trùng giá trị ở thuộc tính nào? | UNIQUE, khóa |
| Tham chiếu | Tuple có thể liên hệ đến dữ liệu nào? | FOREIGN KEY |
| Quan hệ số lượng | Một tuple có thể liên kết với bao nhiêu tuple khác? | Cardinality, ràng buộc nghiệp vụ |
| Thời gian | Giá trị được xét tại thời điểm nào? | Timestamp, transaction, version |
| Trùng lặp | Kết quả có cần loại tuple trùng không? | DISTINCT, set, key |
| Thứ tự | Thứ tự có ý nghĩa nghiệp vụ không? | ORDER BY hoặc thuộc tính thứ tự tường minh |

Một số lỗi thường gặp:

- Dùng chuỗi tự do cho trạng thái khiến giá trị sai chính tả lọt vào dữ liệu.
- Dùng số tiền kiểu số thực nhị phân khiến phép tính tiền có sai số không mong muốn; thường nên chọn kiểu decimal phù hợp.
- Không đặt khóa khiến bản ghi bị trùng và join nhân bản kết quả.
- Không đặt khóa ngoại khiến dữ liệu tham chiếu đến khách hàng không tồn tại.
- Nhầm NULL với chuỗi rỗng hoặc giá trị mặc định.
- Dựa vào thứ tự dòng SQL dù không có ORDER BY.
- Ánh xạ dữ liệu theo vị trí cột thay vì tên trường, gây lỗi khi schema thay đổi.

## 10. Bài tập tự kiểm tra

### Bài 1: Nhận diện bốn khái niệm

Cho dữ liệu:

| product_id | name | price | status |
|---:|---|---:|---|
| 1 | Keyboard | 500000 | ACTIVE |
| 2 | Mouse | 200000 | ACTIVE |

Hãy xác định:

1. Tên quan hệ là gì?
2. Một tuple trong dữ liệu này gồm những giá trị nào?
3. Các thuộc tính là gì?
4. Miền dữ liệu hợp lý cho price và status là gì?
5. Ràng buộc nào giúp product_id duy nhất và price không âm?

### Bài 2: Phân biệt schema và instance

Nếu thêm một sản phẩm mới, điều gì thay đổi: lược đồ hay thể hiện quan hệ? Nếu thêm thuộc tính description vào Product, điều gì thay đổi? Giải thích bằng hai ví dụ riêng.

### Bài 3: Phân biệt relation và SQL result

Viết truy vấn lấy email khách hàng từ Orders bằng join với Customer. Nếu khách hàng có nhiều đơn đã thanh toán, kết quả có thể lặp email không? Dùng DISTINCT khi nào là đúng về mặt nghiệp vụ?

### Bài 4: Ánh xạ sang Java và logic

Tạo record Product trong Java với productId, name, price và status. Viết validation cho miền price không âm và status thuộc tập giá trị hợp lệ. Sau đó biểu diễn hai sản phẩm dưới dạng facts trong một predicate logic.

### Bài 5: Mô hình hóa miền và ràng buộc

Thiết kế quan hệ Enrollment(student_id, course_id, enrolled_at). Xác định miền dữ liệu của từng thuộc tính, khóa chính hoặc khóa ứng viên, khóa ngoại và điều kiện để một học viên không đăng ký trùng một khóa học.

## 11. Ghi nhớ khi đọc một mô hình dữ liệu

Khi gặp một bảng, record, predicate hoặc cấu hình, hãy lần lượt hỏi:

1. Đơn vị dữ liệu đang được mô tả là quan hệ, sự kiện, object hay tài nguyên?
2. Một tuple hoặc record có những thuộc tính nào?
3. Mỗi thuộc tính nhận giá trị từ miền nào?
4. Điều gì nhận diện duy nhất một đơn vị dữ liệu?
5. Các đơn vị liên hệ với nhau qua khóa hoặc quy tắc nào?
6. Dữ liệu có thể thiếu, trùng hoặc cần thứ tự không?
7. Engine nào kiểm tra và thực thi các điều kiện đó?

Khi trả lời được những câu hỏi này, ta có thể chuyển yêu cầu nghiệp vụ thành cấu trúc dữ liệu và quy tắc khai báo rõ ràng. Đây là nền tảng để viết truy vấn đúng, xây pipeline an toàn, mô hình hóa facts và constraints, cũng như kiểm thử tác dụng của engine trên dữ liệu thực tế.
