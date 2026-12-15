# Tính nguyên tử của giá trị theo miền đã chọn

Trong mô hình quan hệ, dữ liệu được tổ chức thành **quan hệ** (thường được triển khai bằng bảng), mỗi bộ (*tuple*, gần với một hàng trong SQL) chứa giá trị của các **thuộc tính** (gần với các cột). Một nguyên tắc căn bản là: **tại giao điểm giữa một bộ và một thuộc tính, phải có một giá trị thuộc miền đã quy định cho thuộc tính đó**.

Nguyên tắc ấy thường được giải thích bằng cụm từ **tính nguyên tử của giá trị (atomicity of values)**. Điểm dễ gây nhầm lẫn là “nguyên tử” **không có nghĩa dữ liệu không thể chia thành những ký tự, byte hoặc thành phần nhỏ hơn trong mọi hoàn cảnh**. Một ngày có thể tách thành năm–tháng–ngày; một tên người gồm nhiều từ; một tọa độ gồm vĩ độ và kinh độ. Điều cần hỏi là: **đối với miền dữ liệu và các thao tác nghiệp vụ đang xét, giá trị đó có được xem là một đơn vị hay không?**

Bài học thuộc phần **Mô hình quan hệ** của nền tảng cơ sở dữ liệu. Hiểu đúng tính nguyên tử giúp thiết kế bảng, chọn kiểu dữ liệu và ràng buộc, viết SQL, đánh giá chỉ mục cũng như chuẩn hóa dữ liệu. Các ví dụ sử dụng SQL quan hệ phổ biến; chi tiết cú pháp và kiểu dữ liệu có thể khác giữa các hệ quản trị cơ sở dữ liệu (DBMS).

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **miền giá trị (domain)**, **thuộc tính (attribute)** và một giá trị đơn trong một bộ dữ liệu.
- Nhận biết dữ liệu đa trị bị nhồi vào một cột và các nhóm thuộc tính lặp gây khó khăn khi lưu trữ, tìm kiếm hoặc cập nhật.
- Phân biệt một giá trị gồm nhiều thành phần có ý nghĩa với một cột chứa **nhiều giá trị cùng loại**.
- Quyết định khi nào nên giữ một giá trị như một đơn vị, khi nào cần tách thành thuộc tính khác hoặc bảng quan hệ khác.
- Phân biệt **tính nguyên tử của giá trị** trong mô hình quan hệ với **Atomicity của giao dịch ACID**.

## 2. Miền giá trị quyết định một giá trị có ý nghĩa gì

### 2.1. Miền là gì?

**Miền giá trị** là tập các giá trị hợp lệ mà một thuộc tính có thể nhận, kèm theo cách hiểu và các phép xử lý phù hợp. Trong thiết kế cơ sở dữ liệu, miền không chỉ là tên kiểu dữ liệu được khai báo mà còn chứa **ngữ nghĩa nghiệp vụ**.

Ví dụ, trong hệ thống quản lý khách hàng:

| Thuộc tính | Miền dữ liệu dự kiến | Ví dụ một giá trị | Quy tắc quan trọng |
|---|---|---|---|
| `customer_id` | Mã định danh khách hàng | `1001` | Mỗi khách có một mã duy nhất. |
| `full_name` | Chuỗi thể hiện tên đầy đủ | `Nguyễn Thị Minh Anh` | Dùng để hiển thị tên theo quy tắc hệ thống. |
| `birth_date` | Một ngày theo lịch | `2002-04-16` | Ngày hợp lệ; không phải một danh sách ngày. |
| `email` | Một địa chỉ email | `minh@example.org` | Mỗi ô chỉ thể hiện một địa chỉ, nếu miền được định nghĩa như vậy. |
| `phone_number` | Một số điện thoại ở dạng văn bản | `0901234567` | Giữ số 0 đầu và ký hiệu quốc tế nếu có. |

Chọn `VARCHAR` cho cột `phone_number` mới chỉ xác định kiểu lưu trữ ở mức SQL. Nếu yêu cầu nghiệp vụ là **một số điện thoại trên mỗi bản ghi số điện thoại**, nội dung `0901234567; 0912345678` không phù hợp với miền đã chọn, dù DBMS hoàn toàn có thể lưu chuỗi này.

Ngược lại, với một cột `notes` có miền là **đoạn văn ghi chú**, nội dung `Gọi số A; nếu không được thì gọi số B` vẫn là **một giá trị văn bản** theo đúng ý nghĩa của thuộc tính. Cần dựa vào mục đích dữ liệu, không chỉ đếm dấu phẩy hay dấu chấm phẩy.

### 2.2. Quan hệ nhìn dữ liệu như thế nào?

Có thể hình dung một lược đồ quan hệ như sau:

```text
CUSTOMERS(
    customer_id : CustomerId,
    full_name   : PersonName,
    birth_date  : CalendarDate
)
```

Đối với mỗi hàng, `customer_id` nhận **một giá trị từ miền `CustomerId`**, `full_name` nhận **một giá trị từ miền `PersonName`**, và `birth_date` nhận **một giá trị từ miền `CalendarDate`**.

Trong ký hiệu khái quát, nếu thuộc tính `A` được gắn với miền `D` thì giá trị của `A` trong mỗi bộ phải thuộc `D`. Từ “một” ở đây nói về **đơn vị dữ liệu mà thuộc tính đại diện**, không nói về kích thước bộ nhớ dùng để mã hóa giá trị.

Ví dụ, DBMS có thể lưu một ngày thành một con số hoặc định dạng nội bộ khác; ứng dụng có thể đọc riêng năm hay tháng. Điều đó không làm thay đổi việc **một giá trị `DATE` vẫn là một ngày** theo miền đã chọn.

### 2.3. “Nguyên tử” là khái niệm tương đối với cách sử dụng

Hãy xét ngày `2026-12-15`:

- Nếu `birth_date` đại diện cho **một ngày sinh**, giá trị `2026-12-15` là một đơn vị có ý nghĩa. Chương trình vẫn có thể lấy năm sinh để thống kê.
- Nếu một ô chứa `2026-12-15, 2026-12-16` vì dùng để lưu **hai ngày hẹn khác nhau**, đó là hai giá trị nghiệp vụ được ghép trong một trường.
- Nếu ngày được lưu như `15/12/2026` bằng chuỗi văn bản, nó vẫn có thể mang ý nghĩa một ngày, nhưng kiểu `DATE` thường thuận lợi hơn cho kiểm tra tính hợp lệ, so sánh và tính khoảng thời gian.

Vì vậy, hai câu hỏi tách biệt là:

1. **Thuộc tính thể hiện mấy giá trị nghiệp vụ?**
2. **Kiểu dữ liệu được chọn có phù hợp với ý nghĩa và phép toán của giá trị đó không?**

Một cột chỉ chứa một chuỗi không đồng nghĩa thiết kế đã tốt; một giá trị gồm nhiều thành phần không tự động là sai.

## 3. Liên hệ với dạng chuẩn thứ nhất (1NF)

**Dạng chuẩn thứ nhất (First Normal Form — 1NF)** thường được giới thiệu trong nhập môn cơ sở dữ liệu quan hệ bằng nguyên tắc: **mỗi ô chứa một giá trị thuộc miền của cột; tránh nhóm lặp và tránh nhồi một danh sách giá trị nghiệp vụ vào một ô**.

Ở mức thực hành, nguyên tắc này giúp tạo bảng dễ truy vấn, chỉnh sửa và ràng buộc.

### 3.1. Ví dụ chưa phù hợp: nhiều số điện thoại trong một ô

Giả sử bảng `customers` được xây dựng như sau:

| customer_id | full_name | phone_numbers |
|---|---|---|
| 1001 | Nguyễn Minh Anh | `0901234567, 0912345678` |
| 1002 | Trần Quốc Bảo | `0987654321` |

Vấn đề xuất hiện vì cột `phone_numbers` đang **kiêm nhiệm danh sách nhiều số điện thoại**, trong khi nghiệp vụ cần tra cứu, thay đổi và xác minh **từng số**.

Ví dụ, muốn tìm khách bằng số `0912345678`, một ứng dụng có thể phải tách chuỗi hoặc dùng tìm kiếm gần đúng:

```sql
-- Ví dụ về thiết kế kém: có thể khớp nhầm số hoặc định dạng.
SELECT customer_id, full_name
FROM customers
WHERE phone_numbers LIKE '%0912345678%';
```

Một câu `LIKE` theo chuỗi có thể chậm, tìm sai khi dữ liệu không thống nhất dấu phân cách, và khó tận dụng chỉ mục tra cứu số điện thoại chính xác. Xóa một số điện thoại cũng đòi hỏi sửa một phần chuỗi, tiềm ẩn nguy cơ xóa nhầm hoặc giữ dấu phân cách thừa.

**Lưu ý về thuật ngữ:** ở cấp độ kiểu lưu trữ, một chuỗi gồm dấu phẩy vẫn là một giá trị `VARCHAR`. Tuy nhiên, nếu cột được định nghĩa để đại diện cho **các số điện thoại riêng rẽ**, đó là dữ liệu đa trị không phù hợp với ý nghĩa miền và mục tiêu thiết kế quan hệ. Các giáo trình 1NF thường dùng chính tình huống này để minh họa cách **không** tổ chức dữ liệu tác nghiệp.

### 3.2. Một cách làm khác vẫn bất tiện: cột lặp `phone_1`, `phone_2`

| customer_id | full_name | phone_1 | phone_2 | phone_3 |
|---|---|---|---|---|
| 1001 | Nguyễn Minh Anh | `0901234567` | `0912345678` | *(trống)* |
| 1002 | Trần Quốc Bảo | `0987654321` | *(trống)* | *(trống)* |

Mỗi ô ở đây có thể chứa **một** giá trị, nhưng thiết kế vẫn gặp những vấn đề:

- Giới hạn cứng số điện thoại tối đa cho mỗi khách.
- Muốn thêm điện thoại thứ tư phải thay đổi lược đồ.
- Muốn tìm một số điện thoại phải kiểm tra nhiều cột.
- Khó biểu diễn thuộc tính riêng của từng số, ví dụ `phone_type`, thời điểm xác minh hoặc thứ tự ưu tiên.

Cần phân biệt kỹ: **sự xuất hiện của các cột `phone_1`, `phone_2` không tự động chứng minh vi phạm định nghĩa hình thức của 1NF trong mọi tài liệu**, vì mỗi cột vẫn có thể đơn trị. Tuy vậy, đây là **nhóm thuộc tính lặp về mặt ngữ nghĩa**, một dấu hiệu mạnh cho thấy nên xây dựng quan hệ con nếu số phần tử thay đổi theo từng khách.

### 3.3. Thiết kế theo quan hệ: một hàng cho mỗi số điện thoại

Tách dữ liệu thành hai quan hệ:

**`customers` — một hàng cho mỗi khách hàng**

| customer_id | full_name |
|---|---|
| 1001 | Nguyễn Minh Anh |
| 1002 | Trần Quốc Bảo |

**`customer_phones` — một hàng cho mỗi số điện thoại của khách**

| customer_id | phone_number | phone_type |
|---|---|---|
| 1001 | 0901234567 | mobile |
| 1001 | 0912345678 | work |
| 1002 | 0987654321 | mobile |

Sơ đồ quan hệ:

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_PHONES : "có"
    CUSTOMERS {
        bigint customer_id PK
        string full_name
    }
    CUSTOMER_PHONES {
        bigint customer_id PK,FK
        string phone_number PK
        string phone_type
    }
```

Trong thiết kế này:

- `customers.customer_id` là **khóa chính** định danh khách hàng.
- `customer_phones.customer_id` là **khóa ngoại** liên kết mỗi số điện thoại với khách tương ứng.
- Cặp `(customer_id, phone_number)` có thể là **khóa chính kết hợp** nếu nghiệp vụ chỉ cho phép mỗi số xuất hiện một lần trên một khách.
- Một khách có thể có 0, 1 hoặc nhiều số; thêm số điện thoại không cần thêm cột.

**Một hàng không nhất thiết phải tương ứng với một người.** Trong bảng số điện thoại, mỗi hàng tương ứng với **một mối liên hệ giữa khách hàng và một số điện thoại**. Chọn “mỗi hàng đại diện cho điều gì” là bước cốt lõi khi thiết kế mô hình quan hệ.

## 4. Chuyển thiết kế thành bảng và truy vấn SQL

### 4.1. Khai báo bảng, miền và ràng buộc

Ví dụ SQL minh họa:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    birth_date DATE
);

CREATE TABLE customer_phones (
    customer_id BIGINT NOT NULL,
    phone_number VARCHAR(20) NOT NULL,
    phone_type VARCHAR(20),

    PRIMARY KEY (customer_id, phone_number),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Phân tích từng quyết định:

| Quyết định | Tác dụng |
|---|---|
| `BIGINT` cho `customer_id` | Miền định danh dạng số nguyên; khóa chính ngăn hai khách trùng mã. |
| `VARCHAR(150)` cho `full_name` | Lưu tên như một giá trị văn bản phù hợp nhu cầu hiển thị hiện tại. |
| `DATE` cho `birth_date` | DBMS cung cấp miền ngày với quy tắc kiểu dữ liệu, thay vì tự xử lý mọi ngày như chuỗi. |
| `VARCHAR(20)` cho `phone_number` | Giữ số 0 ở đầu và ký hiệu `+` của số quốc tế; số điện thoại không phải số lượng dùng để cộng/trừ. |
| `PRIMARY KEY (customer_id, phone_number)` | Ngăn lặp cùng số trên cùng khách theo quy tắc đã chọn. |
| `FOREIGN KEY (customer_id)` | Ngăn tạo bản ghi điện thoại trỏ tới khách không tồn tại, theo cơ chế kiểm tra khóa ngoại của DBMS. |

**Một giá trị đơn chưa chắc hợp lệ.** Chẳng hạn `phone_number = 'abc'` vẫn là một chuỗi đơn nhưng không đáp ứng yêu cầu số điện thoại nếu miền quy định chỉ nhận định dạng số nhất định. Ngoài việc chọn kiểu, hệ thống phải xác định **quy tắc kiểm tra định dạng, chuẩn hóa đầu vào và quyền cập nhật**. Cú pháp kiểm tra số điện thoại bằng biểu thức chính quy có khác biệt giữa các DBMS nên không sử dụng một mẫu `CHECK` không bảo đảm tính tương thích ở đây.

Các ràng buộc `NOT NULL`, khóa, và quy tắc giá trị hợp lệ có mục đích khác nhau. **Nguyên tử của giá trị không thay thế ràng buộc toàn vẹn**, cũng như ràng buộc toàn vẹn không tự động làm một thiết kế đa trị trở nên dễ quản lý.

### 4.2. Ghi từng số điện thoại như một bản ghi

```sql
INSERT INTO customers (customer_id, full_name, birth_date)
VALUES (1001, 'Nguyễn Minh Anh', DATE '2002-04-16');

INSERT INTO customer_phones (customer_id, phone_number, phone_type)
VALUES
    (1001, '0901234567', 'mobile'),
    (1001, '0912345678', 'work');
```

Cú pháp literal `DATE '2002-04-16'` được nhiều DBMS hỗ trợ; khi lập trình thực tế nên truyền ngày bằng **tham số có kiểu ngày** của driver.

Nếu muốn tìm khách bằng **một số điện thoại chính xác**:

```sql
SELECT c.customer_id, c.full_name, p.phone_number
FROM customers AS c
JOIN customer_phones AS p
    ON p.customer_id = c.customer_id
WHERE p.phone_number = :phone_number;
```

Dấu `:phone_number` đại diện cho tham số truyền vào; cú pháp placeholder thay đổi theo thư viện và DBMS. Dùng truy vấn tham số thay vì nối trực tiếp chuỗi người dùng để giảm nguy cơ SQL injection.

Nếu truy vấn tìm theo số điện thoại được dùng thường xuyên, có thể cân nhắc:

```sql
CREATE INDEX idx_customer_phones_phone
    ON customer_phones (phone_number);
```

Chỉ mục này phục vụ truy vấn theo `phone_number`. **Không nên mặc định rằng khóa chính kết hợp `(customer_id, phone_number)` đã tối ưu cho mọi truy vấn chỉ lọc `phone_number`**, vì hiệu quả sử dụng chỉ mục phụ thuộc thứ tự cột và DBMS. Đo truy vấn và xem kế hoạch thực thi trước khi tạo thêm chỉ mục.

### 4.3. Cập nhật và xóa từng giá trị cụ thể

Với cấu trúc hai bảng, thay đổi loại số điện thoại thực hiện trên **một hàng liên quan**:

```sql
UPDATE customer_phones
SET phone_type = 'mobile'
WHERE customer_id = 1001
  AND phone_number = '0912345678';
```

Xóa một số cũng không cần tự phân tích dấu phẩy trong chuỗi:

```sql
DELETE FROM customer_phones
WHERE customer_id = 1001
  AND phone_number = '0901234567';
```

**Điều kiện `WHERE` phải đủ chính xác** theo phạm vi cần sửa. Khi xóa điện thoại của khách cụ thể, điều kiện chỉ có `phone_number` có thể tác động cả những khách khác nếu một số được chia sẻ và không có ràng buộc duy nhất toàn hệ thống.

Mỗi câu lệnh `INSERT`, `UPDATE` hoặc `DELETE` còn liên quan đến **giao dịch và truy cập đồng thời** khi có nhiều người thao tác. Thiết kế dữ liệu theo giá trị đơn giúp truy cập từng thành phần rõ ràng, nhưng **không tự động giải quyết mọi xung đột khi ghi**.

## 5. Khi nào một giá trị nhiều thành phần vẫn được xem là nguyên tử?

Không có quy tắc “thấy hai thành phần thì nhất định tách thành hai cột”. Cần dựa vào **miền** và **cách sử dụng**.

### 5.1. Họ và tên

Giả sử hệ thống chỉ cần hiển thị tên đầy đủ trên hóa đơn. `full_name = 'Nguyễn Thị Minh Anh'` có thể là một giá trị thuộc miền `PersonName`. Dấu cách giữa các từ không làm tên trở thành “nhiều giá trị tên”.

Nếu hệ thống có yêu cầu **tìm theo tên gọi**, **xưng hô**, hoặc định dạng tên phù hợp nhiều quốc gia, thiết kế có thể cần các thuộc tính riêng hoặc cấu trúc tên phức tạp hơn.

Tuy nhiên, không nên mặc định cắt tên theo dấu cách vì quy tắc đặt tên khác nhau theo ngôn ngữ và văn hóa. Quyết định phân tách phải được người sử dụng xác nhận theo quy tắc nghiệp vụ.

### 5.2. Ngày, giờ và dấu thời gian

`birth_date` thường đại diện cho **một ngày**. Dù có thể lấy năm, tháng hoặc ngày bằng hàm của DBMS, một giá trị `DATE` vẫn được xem là một đơn vị theo miền ngày.

Với `created_at`, một dấu thời gian cũng là một giá trị. Nếu hệ thống cần múi giờ, thời điểm tuyệt đối và hiển thị giờ địa phương, kiểu dữ liệu và quy tắc chuyển đổi phải được chọn cẩn thận; **tách thành ba cột ngày, giờ, múi giờ không phải mặc định là cách chuẩn hóa tốt hơn**.

### 5.3. Số tiền và đơn vị tiền tệ

Một giá sản phẩm `250000` có thể là một giá trị `NUMERIC` khi **toàn hệ thống chỉ dùng VND** và đơn vị tiền được định nghĩa rõ.

Nếu nhiều loại tiền được hỗ trợ, thường cần ít nhất:

| amount | currency_code |
|---:|---|
| 250000.00 | VND |
| 12.50 | USD |

Cặp giá trị này cùng biểu diễn **một khoản tiền về mặt nghiệp vụ**; việc dùng hai cột `amount` và `currency_code` giúp kiểm tra đơn vị tiền, lọc và tính toán đúng. Hệ quản trị có kiểu dữ liệu tiền chuyên dụng hoặc kiểu cấu trúc có thể cung cấp cách biểu diễn khác. Không thể kết luận chỉ bằng cách đếm số cột rằng một mô hình “nguyên tử” hơn mô hình kia.

### 5.4. Địa chỉ và tọa độ

- `shipping_address_text` có thể là một chuỗi đơn nếu chỉ cần **in nguyên văn lên nhãn giao hàng**.
- Nếu cần lọc theo tỉnh/thành, mã bưu chính hoặc vùng vận chuyển, một cấu trúc `province`, `postal_code`, `street_line` có thể phù hợp hơn.
- Một tọa độ có thể được biểu diễn như **một giá trị không gian** trong miền `POINT` của DBMS hỗ trợ dữ liệu địa lý, dù về mặt toán học nó có thành phần vĩ độ và kinh độ.
- Cũng có thể lưu vĩ độ và kinh độ thành hai cột số khi nghiệp vụ và bộ công cụ yêu cầu, đồng thời bảo đảm chúng được dùng như một cặp nhất quán.

**Việc một kiểu dữ liệu cho phép lấy các thành phần bên trong không tự động làm mất tính nguyên tử của giá trị ở miền đó.** Điều cần kiểm tra là những phép toán, ràng buộc và truy vấn thực tế.

### 5.5. JSON, mảng và kiểu dữ liệu phức hợp

Một số DBMS hiện đại cho phép cột chứa **JSON**, **mảng** hoặc **kiểu phức hợp**. Khi đó, cần tách hai câu hỏi:

1. **Về kiểu dữ liệu:** giá trị JSON có thể được DBMS tiếp nhận như **một giá trị thuộc miền JSON**, dù cấu trúc bên trong chứa nhiều thuộc tính hoặc phần tử.
2. **Về nghiệp vụ và mô hình hóa:** nếu các phần tử trong JSON là nhiều **thực thể có vòng đời, khóa, ràng buộc và nhu cầu truy vấn riêng**, lưu tất cả dưới dạng một khối có thể gây khó khăn hơn việc tách bảng.

Chẳng hạn, cột `preferences_json` dùng để lưu một cấu hình giao diện và thường được đọc/ghi như một khối có thể hợp lý. Nhưng dùng cột `orders_json` của khách để nhồi nhiều đơn hàng cần tra cứu, sửa trạng thái, kết hợp với thanh toán và áp dụng khóa ngoại thường khiến ứng dụng khó kiểm soát toàn vẹn.

Trong giảng dạy 1NF nhập môn, người ta thường dùng quy tắc **“mỗi ô một giá trị đơn”** để tránh danh sách lặp. Ở mức lý thuyết và triển khai hiện đại, **khái niệm giá trị nguyên tử phụ thuộc miền và phép toán được cho phép**; do đó không nên khẳng định tuyệt đối “cứ có JSON hoặc mảng là vi phạm 1NF” mà không nói rõ định nghĩa và cách sử dụng đang áp dụng.

## 6. Hai vấn đề khác nhau: tách thành phần và tách tập giá trị

Ví dụ sau giúp quyết định cách thiết kế:

| Dữ liệu ban đầu | Loại vấn đề | Cách xem xét |
|---|---|---|
| `full_name = 'Nguyễn Minh Anh'` | **Một đối tượng có các thành phần có thể quan tâm** | Giữ một cột nếu chỉ hiển thị; cân nhắc thuộc tính bổ sung nếu cần xử lý từng phần. |
| `birth_date = 2002-04-16` | **Một ngày gồm các thành phần lịch** | Thường dùng `DATE`; không cần ba cột năm, tháng, ngày chỉ để đạt 1NF. |
| `phones = '090...;091...'` | **Hai giá trị cùng loại trong một ô** | Tách thành nhiều hàng trong quan hệ `customer_phones` khi mỗi số có ý nghĩa riêng. |
| `skill_1`, `skill_2`, `skill_3` | **Nhóm cột lặp theo thứ tự** | Dùng bảng `employee_skills` nếu mỗi nhân viên có số kỹ năng không cố định. |
| `location = POINT(10.8, 106.6)` | **Một giá trị miền không gian có cấu trúc** | Có thể giữ kiểu `POINT` nếu DBMS và truy vấn hỗ trợ. |
| `tags = ['sql','database']` | **Một tập nhãn gắn với bản ghi** | Cân nhắc bảng liên kết nếu cần ràng buộc nhãn, tìm kiếm, đếm và quản lý vòng đời riêng. |

Một cách nhận biết hữu ích: hãy hỏi **“ngày mai người dùng có cần thêm, xóa, sửa, tra cứu hay kiểm tra từng phần tử của tập này như một đơn vị độc lập không?”** Nếu có, đó là dấu hiệu mạnh để tách các phần tử thành **những hàng riêng** có khóa và ràng buộc thích hợp.

Ngược lại, việc **phân rã một giá trị đơn** như ngày thành năm–tháng–ngày chỉ vì nó có nhiều thành phần có thể làm tăng sự phức tạp và tạo cơ hội lưu dữ liệu sai.

## 7. Liên hệ với khóa, chuẩn hóa, SQL và tính toàn vẹn

### 7.1. Thiết kế giá trị đơn giúp xác định khóa rõ hơn

Trong `customer_phones`, mỗi hàng đại diện cho một số điện thoại gắn với một khách. Quyết định này cho phép sử dụng khóa kết hợp `(customer_id, phone_number)`, tạo quan hệ nhiều hàng theo khách, và khai báo khóa ngoại về `customers`.

Nếu gộp mọi số thành một chuỗi, DBMS khó dùng ràng buộc khóa để ngăn cùng số điện thoại xuất hiện hai lần trong danh sách của cùng khách; ứng dụng phải tự phân tích và so sánh chuỗi.

**Tính nguyên tử là tiền đề để xác định đúng đơn vị dữ liệu cần ràng buộc**, nhưng bản thân nó không đủ để định nghĩa khóa, quan hệ hay toàn vẹn nghiệp vụ.

### 7.2. 1NF không đồng nghĩa với việc hoàn tất chuẩn hóa

Một bảng có **mỗi ô một giá trị** vẫn có thể dư thừa dữ liệu. Xét bảng lưu đăng ký môn học:

| student_id | section_id | student_name | section_title |
|---|---|---|---|
| 101 | CSDL01 | Nguyễn Minh Anh | Cơ sở dữ liệu |
| 101 | CTDL01 | Nguyễn Minh Anh | Cấu trúc dữ liệu |
| 102 | CSDL01 | Trần Quốc Bảo | Cơ sở dữ liệu |

Mỗi ô ở đây là một giá trị đơn. Dù vậy, tên sinh viên và tên lớp bị **lặp lại** trên nhiều lượt đăng ký. Khi đổi tên sinh viên hoặc tên lớp, có thể phải cập nhật nhiều hàng.

Đây là câu hỏi về **phụ thuộc hàm**, khóa và các dạng chuẩn cao hơn như **2NF, 3NF**; không thể khắc phục chỉ bằng việc kiểm tra xem ô có dấu phẩy hay không.

Có thể phân chia dữ liệu thành:

- `students(student_id, student_name)`
- `sections(section_id, section_title)`
- `enrollments(student_id, section_id, ...)`

Việc tách bảng phải dựa trên **quy tắc phụ thuộc và nghiệp vụ**. Chẳng hạn, một lớp học phần có tên thay đổi theo học kỳ thì cần mô hình hóa lịch sử tương ứng; không tự suy luận đơn thuần từ tên cột.

### 7.3. Giá trị đơn thuận lợi cho truy vấn và chỉ mục

Khi `phone_number` là một giá trị được quản lý trong hàng riêng, điều kiện `WHERE phone_number = :value` xác định rõ đối tượng cần tìm. DBMS có thể xây dựng chỉ mục thích hợp và sử dụng thống kê để chọn kế hoạch thực thi.

Khi nhiều số được nhồi vào một chuỗi, ứng dụng dễ phải dùng tìm kiếm ký tự, tách chuỗi ở thời điểm truy vấn hoặc quét dữ liệu; việc lọc, đếm và cập nhật từng số trở nên khó kiểm soát. Tuy nhiên, **không có nghĩa mọi giá trị phức hợp đều làm truy vấn chậm**: DBMS có thể hỗ trợ chỉ mục chuyên dụng cho JSON, mảng hoặc dữ liệu không gian. Hiệu năng phải được kiểm chứng theo kiểu truy vấn và công nghệ cụ thể.

### 7.4. Đơn trị không đồng nghĩa giao dịch nguyên tử

Hai khái niệm cùng dùng từ “atomicity” nhưng trả lời hai câu hỏi khác nhau:

| Khía cạnh | Tính nguyên tử **của giá trị** | Tính nguyên tử **của giao dịch ACID** |
|---|---|---|
| Trọng tâm | Một thuộc tính chứa bao nhiêu giá trị thuộc miền của nó? | Nhiều thao tác cập nhật có được cam kết như một đơn vị hay không? |
| Mức xem xét | Mô hình dữ liệu, thuộc tính, miền, bản ghi | Giao dịch gồm các lệnh đọc/ghi được DBMS điều phối |
| Ví dụ | Mỗi hàng `customer_phones` chứa một số điện thoại | Tạo đơn và trừ kho cùng thành công hoặc cùng bị hoàn tác |
| Cơ chế chính | Thiết kế lược đồ, kiểu dữ liệu, khóa và ràng buộc | `BEGIN`, `COMMIT`, `ROLLBACK` và cơ chế giao dịch của DBMS |

Một bảng có giá trị đơn hoàn hảo vẫn có thể sai khi hai giao dịch cập nhật đồng thời thiếu kiểm soát. Ngược lại, một giao dịch ACID thành công vẫn có thể ghi **thiết kế dữ liệu kém**, chẳng hạn một ô chứa danh sách số điện thoại khó tra cứu. Hai vấn đề cần được giải quyết ở những lớp khác nhau.

## 8. Quy trình xác định tính nguyên tử trong thiết kế thực tế

Khi khảo sát một thuộc tính, có thể đi theo sáu bước:

1. **Nêu rõ ý nghĩa của thuộc tính:** “`phone_number` là một số của một khách” khác với “`contact_note` là đoạn hướng dẫn liên hệ”.
2. **Xác định miền và giá trị hợp lệ:** kiểu SQL, phạm vi, định dạng, trường hợp không có giá trị, quy tắc duy nhất nếu cần.
3. **Xác định số lượng phần tử:** một đối tượng có thể có 0, 1 hay nhiều phần tử của loại dữ liệu này?
4. **Hỏi các thao tác thường dùng:** có cần tìm kiếm, thay đổi, đếm, sắp xếp, xác minh hoặc gán quyền riêng cho từng phần tử?
5. **Chọn đơn vị lưu hợp lý:** một cột giá trị đơn, nhiều cột có ý nghĩa khác nhau, một bảng con nhiều hàng, hoặc một kiểu dữ liệu phức hợp có hỗ trợ phù hợp.
6. **Kiểm thử quy tắc và truy vấn thật:** có thể thêm phần tử mới, xóa đúng phần tử, ngăn trùng, tạo chỉ mục và thay đổi dữ liệu mà không làm mất thông tin khác không?

### Ví dụ vận dụng: đơn hàng có nhiều sản phẩm

Giả sử một bảng đơn hàng lưu:

| order_id | product_ids |
|---|---|
| D001 | `SP01,SP05,SP10` |

Mỗi mã trong danh sách đại diện cho **một sản phẩm riêng**. Nếu cần số lượng, đơn giá lúc bán, giảm giá hay trạng thái hoàn trả của từng sản phẩm, các dữ liệu đó sẽ phải được ghép vào chuỗi theo cách khó bảo đảm toàn vẹn.

Thiết kế thích hợp hơn có thể là:

```text
orders(order_id, customer_id, created_at, ...)
order_items(order_id, line_no, product_id, quantity, unit_price_at_sale, ...)
```

Mỗi dòng `order_items` là **một dòng hàng của đơn** với khóa `(order_id, line_no)`. Một sản phẩm có thể xuất hiện trên nhiều đơn, và nếu nghiệp vụ cho phép, có thể có nhiều dòng của cùng sản phẩm trong cùng một đơn với đặc điểm riêng. Thiết kế này cũng cho phép lưu giá tại thời điểm bán thay vì làm các đơn cũ thay đổi theo giá sản phẩm hiện tại.

Nên thực thi khóa ngoại, `quantity > 0` và các quy tắc hợp lệ khác bằng cơ chế DBMS khi phù hợp, đồng thời dùng giao dịch để bảo vệ nhiều thay đổi phải thành công cùng nhau.

## 9. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Nguyên tử nghĩa là không thể chia nhỏ về mặt vật lý.” | Một giá trị có thể có nhiều byte, nhiều từ hoặc thành phần nội tại; điều quan trọng là **miền và thao tác nghiệp vụ**. |
| “Có dấu phẩy trong ô chắc chắn sai 1NF.” | Dấu phẩy trong ghi chú hoặc tên là một phần của chuỗi; vấn đề nảy sinh khi ô biểu diễn **một tập giá trị riêng** cần quản lý. |
| “Mọi tên người phải tách họ và tên để đạt 1NF.” | `full_name` vẫn có thể là một giá trị của miền tên đầy đủ; chỉ tách khi nghiệp vụ cần và có quy tắc đáng tin cậy. |
| “Thêm cột `phone_2` giải quyết triệt để danh sách điện thoại.” | Mỗi ô đơn trị nhưng nhóm cột lặp không linh hoạt; quan hệ con thường phù hợp hơn. |
| “Một cột JSON luôn sai 1NF.” | Cần phân biệt **giá trị JSON** theo miền và **nhiều thực thể nghiệp vụ** nằm bên trong; đánh giá theo mục tiêu và định nghĩa đang dùng. |
| “Bảng ở 1NF đã không còn dư thừa.” | 1NF chỉ là bước nền; phụ thuộc hàm và các dạng chuẩn cao hơn giải quyết nhiều dạng dư thừa khác. |
| “Atomicity là `ROLLBACK` khi lệnh lỗi.” | Đó là **tính nguyên tử của giao dịch ACID**, khác với tính nguyên tử của **giá trị thuộc tính**. |

## 10. Bài tập tự kiểm tra

**Tình huống 1 — Nhiều sở thích:** Bảng `employees` có cột `skills` lưu `Java,SQL,Python`. Hệ thống cần tìm những nhân viên biết SQL, gắn trình độ và ngày đánh giá cho từng kỹ năng. Nên giữ cột đó hay tạo cấu trúc khác?

**Gợi ý:** `skills` là danh sách nhiều kỹ năng có thông tin riêng; có thể tạo `skills` và `employee_skills` với các khóa, quan hệ và thuộc tính trình độ/ngày đánh giá. Không nên dựa vào phép tìm chuỗi `LIKE '%SQL%'` để xác định kỹ năng.

**Tình huống 2 — Ngày sinh:** Một người đề xuất thay cột `birth_date DATE` bằng `birth_day`, `birth_month`, `birth_year` với lý do “ngày có ba thành phần nên không nguyên tử”. Nhận định có đúng không?

**Gợi ý:** không. `DATE` là một giá trị đơn theo miền ngày; DBMS có thể trích xuất thành phần khi cần. Tách cột chỉ nên làm nếu có yêu cầu nghiệp vụ cụ thể và cơ chế bảo đảm ngày hợp lệ.

**Tình huống 3 — Tên địa chỉ:** Ứng dụng chỉ in nguyên văn nhãn nhận hàng. Sau đó công ty muốn lọc đơn theo tỉnh/thành. Nên xem lại lựa chọn gì?

**Gợi ý:** miền `address_text` phù hợp cho nhu cầu ban đầu, nhưng truy vấn mới có thể cần thuộc tính địa lý có cấu trúc và cách thu thập dữ liệu có kiểm chứng. Không nên tùy tiện tách địa chỉ tự do theo dấu phẩy.

**Tình huống 4 — Hai số điện thoại giống nhau:** Sau khi tách sang bảng `customer_phones` với khóa `(customer_id, phone_number)`, một khách thêm lại số đã có. Điều gì xảy ra?

**Gợi ý:** khóa chính kết hợp ngăn tạo hai hàng có cùng cặp giá trị, nếu dữ liệu được chuẩn hóa cùng một định dạng. Nếu `+84901234567` và `0901234567` được coi là cùng số, hệ thống còn cần quy tắc chuẩn hóa phù hợp trước khi lưu hoặc so sánh.

**Tình huống 5 — Giao dịch đặt hàng:** Một đơn có hai dòng sản phẩm. Mỗi dòng `order_items` đã lưu `quantity` và `unit_price_at_sale` thành các giá trị đơn. Nếu ứng dụng chỉ ghi dòng đầu rồi gặp lỗi, thiết kế có tự động bảo đảm đơn hàng hợp lệ không?

**Gợi ý:** không. Cần **giao dịch** hoặc quy trình nhất quán phù hợp để bảo đảm tất cả thay đổi bắt buộc cùng được ghi nhận hoặc cùng hoàn tác. Tính nguyên tử của cột không thay thế nguyên tử của giao dịch.

**Tình huống 6 — Một khối cấu hình:** Cột `ui_preferences` lưu JSON như `{"theme":"dark","density":"compact"}`. Ứng dụng luôn tải và thay cả cấu hình như một khối, không cần kết hợp với bảng khác. Có đủ bằng chứng buộc phải tách thành hai bảng không?

**Gợi ý:** chưa. Có thể coi đó là một giá trị cấu hình thuộc miền JSON. Vẫn cần đánh giá cách kiểm tra hợp lệ, mức độ cập nhật đồng thời, chỉ mục và năng lực truy vấn của DBMS; quyết định dựa trên nhu cầu thực tế, không suy luận chỉ từ dấu ngoặc của JSON.

## Tổng kết

**Tính nguyên tử của giá trị theo miền đã chọn** nói rằng mỗi thuộc tính của một bộ dữ liệu đại diện cho **một giá trị có ý nghĩa trong miền của thuộc tính đó**. Một ngày, một tên đầy đủ hay một tọa độ có thể là đơn vị hợp lệ dù có các thành phần bên trong. Ngược lại, khi một ô đang giữ **danh sách nhiều đối tượng nghiệp vụ cần quản lý riêng**, thiết kế thường nên đưa những đối tượng đó thành các hàng trong một quan hệ phù hợp.

Hiểu nguyên tắc này giúp lựa chọn **thuộc tính, kiểu dữ liệu, khóa, ràng buộc, truy vấn và chỉ mục** đúng với nhu cầu. Đây là nền tảng để học tiếp **dạng chuẩn thứ nhất**, các dạng chuẩn cao hơn, SQL và giao dịch. Hãy luôn bắt đầu bằng câu hỏi: **“Một giá trị thuộc miền này đại diện cho điều gì, và hệ thống cần thao tác với nó như một đơn vị hay nhiều đơn vị độc lập?”**

