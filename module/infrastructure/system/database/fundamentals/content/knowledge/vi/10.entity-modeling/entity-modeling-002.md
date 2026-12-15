# Xác định thực thể, thuộc tính và định danh

Giả sử một cửa hàng sách cần lưu khách hàng, sách đang bán và các đơn đặt hàng. Khi khách đổi email, đơn hàng cũ vẫn phải thuộc **đúng khách đó**. Khi cửa hàng đổi giá niêm yết của một cuốn sách, đơn đã xác nhận không được tự đổi số tiền đã thỏa thuận. Khi hai đơn cùng mua một cuốn sách, hệ thống phải biết chúng tham chiếu **cùng sản phẩm**, nhưng thuộc **hai giao dịch khác nhau**.

Để thiết kế dữ liệu đúng, ta cần phân biệt ba khái niệm:

- **Thực thể (entity):** đối tượng hoặc sự việc mà hệ thống cần nhận diện và quản lý.
- **Thuộc tính (attribute):** thông tin mô tả một thực thể hoặc một mối quan hệ.
- **Định danh (identifier):** giá trị hoặc tổ hợp giá trị giúp phân biệt một thực thể cụ thể với các thực thể khác trong phạm vi xác định.

Bài học thuộc chương **Mô hình thực thể** của mô-đun **DATABASE_FUNDAMENTALS**. Đây là bước nối yêu cầu nghiệp vụ với mô hình quan hệ, thiết kế bảng, khóa chính, khóa ngoại, ràng buộc toàn vẹn, chuẩn hóa và SQL; đồng thời đặt nền tảng cho việc lựa chọn, kết nối, vận hành và khai thác dữ liệu về sau.

## 1. Bắt đầu từ câu chuyện nghiệp vụ, không phải từ danh sách cột

Xét các phát biểu sau:

1. Cửa hàng có **khách hàng**. Mỗi khách có tên và email liên hệ.
2. Cửa hàng bán **sản phẩm**. Mỗi sản phẩm có mã SKU, tên và giá niêm yết hiện tại.
3. Một **đơn hàng** do một khách đặt vào một thời điểm, có trạng thái xử lý.
4. Mỗi đơn có các **dòng hàng**; một dòng chỉ rõ sản phẩm, số lượng và giá bán tại lúc đặt.
5. Một khách có thể đặt nhiều đơn; một sản phẩm có thể xuất hiện trong nhiều đơn khác nhau.

Từ đó ta phác thảo:

| Khái niệm nghiệp vụ | Ứng viên mô hình | Lý do |
| --- | --- | --- |
| Khách hàng | Thực thể `Customer` | Có thông tin, vòng đời và nhiều đơn hàng cùng tham chiếu. |
| Sản phẩm | Thực thể `Product` | Được quản lý độc lập và được nhiều đơn hàng tham chiếu. |
| Đơn hàng | Thực thể `Order` | Có danh tính giao dịch, thời điểm, trạng thái và các dòng hàng. |
| Dòng đơn hàng | Thực thể phụ thuộc/liên kết `OrderItem` | Gắn một sản phẩm với một đơn cụ thể và chứa `quantity`, `unit_price`. |
| Tên khách | Thuộc tính `full_name` của `Customer` | Mô tả khách, không cần một vòng đời riêng trong bài toán này. |
| Số lượng mua | Thuộc tính `quantity` của `OrderItem` | Số lượng có nghĩa **trong một dòng đơn**, không phải thuộc tính cố định của sản phẩm. |
| Giá bán của dòng đơn | Thuộc tính `unit_price` của `OrderItem` | Phải phản ánh giá đã ghi nhận cho giao dịch, có thể khác giá niêm yết hiện tại. |

**Không phải mọi danh từ đều trở thành một thực thể.** “Màu sắc” có thể chỉ là thuộc tính của sản phẩm; nhưng nếu cửa hàng quản lý bảng màu, quyền sử dụng, hình ảnh và quy tắc áp dụng màu như những đối tượng riêng, màu sắc lại có thể cần thực thể/danh mục riêng. Quyết định dựa vào **nghiệp vụ cần làm gì với khái niệm đó**.

## 2. Nhận diện thực thể: cái gì cần tồn tại và được tham chiếu?

Một **thực thể** là đối tượng có thể phân biệt được trong miền nghiệp vụ, chẳng hạn một người dùng, một sản phẩm, một hợp đồng, một lần thanh toán hay một sự kiện giao hàng.

Hãy hỏi năm câu:

1. **Có cần phân biệt từng đối tượng cụ thể không?** Hai người cùng tên “Lan” vẫn phải là hai khách khác nhau.
2. **Có cần lưu nhiều thông tin về đối tượng này không?** Ví dụ một sản phẩm có mã, tên, giá, trạng thái.
3. **Có vòng đời riêng không?** Đơn hàng được tạo, xác nhận, hủy; trạng thái có thể thay đổi.
4. **Có ai hoặc thứ gì tham chiếu đến nó không?** Dòng đơn cần trỏ đến đúng sản phẩm.
5. **Đối tượng có ý nghĩa khi một thông tin mô tả thay đổi không?** Khách vẫn là cùng người khi đổi email.

Đây là **câu hỏi gợi ý**, không phải thuật toán bắt buộc: một sự kiện chỉ có vài thuộc tính vẫn có thể là thực thể nếu cần nhận diện từng lần xảy ra.

### 2.1. Thực thể, thể hiện và loại thực thể

Phân biệt:

- **Loại thực thể (entity type):** `Customer`, mô tả đặc điểm chung của các khách.
- **Một thể hiện thực thể (entity instance):** khách có `customer_id = 42`, tên “Lan”.
- **Tập thực thể:** những khách đang thuộc phạm vi quản lý của hệ thống.

Khi chuyển sang thiết kế quan hệ, một loại thực thể **thường** được biểu diễn bằng một bảng, một thể hiện **thường** là một hàng. Nhưng đây không phải ánh xạ một-một bắt buộc: có thể tách một thực thể thành nhiều bảng do bảo mật, lịch sử, chuẩn hóa hoặc hiệu năng; cũng có bảng biểu diễn liên kết hay sự kiện chứ không đơn thuần là “một đồ vật”.

### 2.2. Thực thể độc lập và thực thể phụ thuộc

`Customer` và `Product` có thể được định danh độc lập với đơn hàng. Một dòng `OrderItem` lại chỉ có ý nghĩa **khi nằm trong một đơn cụ thể**. Cần quyết định danh tính của dòng là:

- Bộ `(order_id, line_no)`, trong đó `line_no` chỉ duy nhất **bên trong một đơn**; hoặc
- Một `order_item_id` duy nhất toàn bảng, đồng thời vẫn tham chiếu `order_id`.

Cả hai đều là thiết kế có thể chấp nhận, tùy việc dòng có bị tham chiếu riêng, chuyển vị trí, tách/gộp hay đồng bộ với hệ thống khác. **`line_no` nếu là một phần của khóa phải được quản lý như định danh ổn định**, không chỉ là STT tính lại trên màn hình.

### 2.3. Sự kiện cũng có thể là thực thể

“Thanh toán” không nhất thiết là thuộc tính `is_paid` của `Order`. Nếu một đơn có thể thanh toán nhiều lần, thanh toán từng phần, hoàn tiền hoặc nhận thông báo từ nhà cung cấp thanh toán, cần xem xét thực thể `Payment` với mã giao dịch, số tiền, trạng thái và thời điểm riêng.

Một cờ Boolean có thể phản ánh **trạng thái tổng hợp**, nhưng không thay thế lịch sử của nhiều sự kiện thanh toán khi nghiệp vụ cần đối soát.

## 3. Xác định thuộc tính: mô tả điều gì, thuộc về ai?

**Thuộc tính** mô tả một thực thể hoặc một quan hệ. Khi chọn thuộc tính, cần xác định tên, ý nghĩa, miền giá trị, khả năng thiếu dữ liệu, thời gian hiệu lực và các quy tắc kiểm tra.

Ví dụ:

| Thực thể | Thuộc tính | Ý nghĩa và quy tắc sơ bộ |
| --- | --- | --- |
| `Customer` | `customer_id` | Định danh nội bộ không thay đổi theo tên/email. |
| `Customer` | `full_name` | Tên hiển thị; không duy nhất. |
| `Customer` | `email` | Email liên hệ; có thể thay đổi, quy tắc trùng/thiếu phải được xác định. |
| `Product` | `product_id` | Định danh sản phẩm. |
| `Product` | `sku` | Mã quản lý tồn kho hoặc hàng bán; có thể có quy tắc duy nhất riêng. |
| `Product` | `current_price` | Giá niêm yết tại thời điểm hiện tại, chưa phải giá của đơn cũ. |
| `Order` | `order_id` | Định danh giao dịch. |
| `Order` | `customer_id` | Tham chiếu khách đặt đơn. |
| `Order` | `ordered_at` | Thời điểm đặt hàng theo hợp đồng dữ liệu. |
| `Order` | `status` | Trạng thái từ một tập mã được phép. |
| `OrderItem` | `quantity` | Số lượng sản phẩm trong dòng, phải dương. |
| `OrderItem` | `unit_price` | Đơn giá được chốt/ghi nhận trên dòng tại giao dịch. |

### 3.1. Thuộc tính đơn giản và thuộc tính phức hợp

Ví dụ, địa chỉ giao hàng có thể được nhìn như một nhóm trường: `street`, `ward`, `city`, `country_code`. Khi thiết kế bảng, có thể lưu các trường riêng để kiểm tra và tìm kiếm dễ hơn, hoặc lưu cấu trúc hợp lý tùy nhu cầu.

Đừng tự động tạo một thực thể `Address` chỉ vì địa chỉ gồm nhiều phần. Cần hỏi địa chỉ có **danh tính và vòng đời độc lập** không, có được nhiều đối tượng dùng chung không, hay chỉ là **ảnh chụp địa chỉ giao hàng trên một đơn**. Trong bán hàng, lưu địa chỉ giao tại lúc đặt dưới dạng snapshot có thể quan trọng: khách đổi địa chỉ mặc định không được làm thay đổi địa chỉ đã dùng để giao một đơn cũ.

### 3.2. Thuộc tính đa trị và lặp nhóm

Nếu một khách có nhiều số điện thoại, cố nhét `phone_1`, `phone_2`, `phone_3` vào bảng khách sẽ giới hạn số lượng và gây nhiều giá trị rỗng. Trong mô hình quan hệ, có thể cân nhắc thực thể phụ thuộc `CustomerPhone`:

```text
Customer(customer_id, full_name, ...)
CustomerPhone(customer_id, phone_no, phone_type, ...)
```

Nếu mỗi số có thuộc tính riêng như loại, xác minh hay thời gian sử dụng, việc tách ra càng có lý. Tuy nhiên, nhu cầu chỉ lưu **một số điện thoại liên hệ** có thể đơn giản hơn nhiều. Không nên mở rộng mô hình vô hạn khi chưa có yêu cầu.

### 3.3. Thuộc tính dẫn xuất và thuộc tính được lưu

`order_total` có thể tính từ các dòng:

```text
order_total = Σ (quantity × unit_price)
```

Đó là **thuộc tính dẫn xuất** nếu không được lưu riêng. Nếu lưu tổng để tối ưu truy vấn hoặc bảo toàn chứng từ, phải có quy tắc giữ nó nhất quán với các dòng và các khoản thuế/chiết khấu/phí giao hàng. Không được mặc định “tổng” là một thuộc tính gốc độc lập mà không biết công thức.

Tương tự, `age` là giá trị thay đổi theo ngày; nếu đã có ngày sinh và chỉ cần tuổi hiện tại, tuổi thường nên tính thay vì lưu một con số dễ lỗi thời. Cách xử lý ngoại lệ tùy bài toán.

### 3.4. Miền giá trị, NULL và tính tùy chọn

Một thuộc tính cần có quy tắc rõ:

- `quantity`: số nguyên dương.
- `unit_price`: số thập phân không âm, đơn vị tiền tệ đã quy định.
- `status`: một trong `draft`, `confirmed`, `cancelled` trong ví dụ.
- `email`: có bắt buộc không; có thể thay đổi không; có cho phép hai khách cùng email không?

`NULL` là tình trạng không có giá trị xác định trong SQL, không mặc nhiên là số 0 hoặc chuỗi rỗng. Ràng buộc `NOT NULL` yêu cầu giá trị hiện diện, còn `CHECK` kiểm tra miền được phép. Chọn đúng ràng buộc giúp giảm dữ liệu mâu thuẫn ngay tại DBMS.

## 4. Định danh: làm sao biết “đây vẫn là cùng thực thể”?

Hai khách cùng tên “Lan” có thể là hai người khác nhau. Một người có thể đổi số điện thoại, email hoặc địa chỉ. Vì vậy, **tên và thông tin liên hệ chưa chắc là định danh bền vững**.

Hãy phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Định danh nghiệp vụ (business identifier)** | Mã có ý nghĩa theo quy trình kinh doanh. | Mã hóa đơn `INV-2026-0042`, SKU nếu quy tắc đủ ổn định. |
| **Định danh thay thế (surrogate identifier)** | Mã được tạo để nhận diện, ít phụ thuộc nội dung nghiệp vụ. | `customer_id = 42`, UUID của đơn hàng. |
| **Khóa ứng viên (candidate key)** | Tập thuộc tính tối thiểu có khả năng phân biệt từng hàng theo quy tắc đã xác định. | Mã khách hàng được bảo đảm duy nhất. |
| **Khóa chính (primary key)** | Khóa ứng viên được chọn để định danh chính thức hàng trong bảng quan hệ. | `PRIMARY KEY(customer_id)`. |
| **Khóa duy nhất bổ sung (alternate/unique key)** | Định danh khác cần bảo vệ tính duy nhất ngoài khóa chính. | `UNIQUE(sku)` khi SKU phải duy nhất. |
| **Khóa ghép (composite key)** | Định danh bằng nhiều thuộc tính. | `(order_id, line_no)`. |
| **Khóa ngoại (foreign key)** | Cột hoặc nhóm cột tham chiếu một khóa hợp lệ của bảng khác. | `orders.customer_id → customers.customer_id`. |

**Một mã không tự trở thành định danh chỉ vì tên có hậu tố `_id`.** Cần chứng minh phạm vi duy nhất, vòng đời và chính sách cấp mã.

### 4.1. Vì sao email thường không nên là khóa chính của khách?

Email có thể thay đổi, viết với các biến thể chữ hoa/thường, được dùng chung trong tình huống kinh doanh nhất định hoặc bị thu hồi/tái sử dụng. Tên hiển thị càng không bảo đảm duy nhất.

Một giải pháp phổ biến là:

- Dùng `customer_id` nội bộ, duy nhất và ổn định, làm khóa chính.
- Lưu `email` như thuộc tính liên hệ, kèm quy tắc chuẩn hóa, xác minh và duy nhất **nếu nghiệp vụ yêu cầu**.
- Khi khách đổi email, cập nhật thuộc tính nhưng giữ nguyên `customer_id` để các đơn cũ tiếp tục tham chiếu chính xác.

Chú ý: ràng buộc `UNIQUE(email)` không tự trả lời câu hỏi **có phân biệt hoa/thường không**, **có được để `NULL` không** hay **có cho dùng chung email không**. Các quy tắc này phụ thuộc nghiệp vụ và DBMS.

### 4.2. Khóa tự nhiên và khóa thay thế: không có một đáp án cho mọi bảng

Khóa tự nhiên có lợi khi ý nghĩa duy nhất bền vững, ví dụ một mã chuẩn được kiểm soát tốt. Khóa thay thế thường dễ giữ ổn định khi thuộc tính nghiệp vụ thay đổi. Nhưng khóa thay thế **không thay thế các ràng buộc duy nhất nghiệp vụ**.

Ví dụ, có `product_id` là khóa chính không có nghĩa ứng dụng được phép tạo hai sản phẩm trùng `sku` nếu nghiệp vụ yêu cầu SKU duy nhất. Khi đó cần thêm ràng buộc `UNIQUE(sku)` hoặc cơ chế tương đương.

### 4.3. Phạm vi định danh: duy nhất ở đâu?

`order_id = 1001` có thể duy nhất toàn hệ thống, nhưng một số hệ bán hàng chỉ cấp số đơn trong từng cửa hàng. Nếu hai cửa hàng đều có đơn số 1001, định danh hợp lệ có thể cần:

```text
(store_id, local_order_no)
```

hoặc một `order_id` toàn cục khác. Khi tích hợp dữ liệu từ nhiều nguồn, đôi khi phải thêm `source_system` vào khóa đồng bộ. **Không thể ghép hai bản ghi thành một thực thể chỉ vì chúng cùng số định danh cục bộ.**

### 4.4. Định danh và thứ tự hiển thị là hai việc khác nhau

Mã sinh tự tăng như `1001, 1002, 1003` có thể có khoảng trống vì giao dịch lỗi, rollback, xóa dữ liệu hoặc cơ chế cấp số. Nó không bảo đảm rằng mã lớn hơn luôn được xác nhận sau hoặc rằng `SELECT` không có `ORDER BY` sẽ trả hàng theo mã tăng dần.

**Số thứ tự 1, 2, 3 trên giao diện** do lọc và sắp xếp tạo ra không phải khóa chính. Không dùng vị trí hàng để cập nhật, xóa hoặc liên kết dữ liệu; phải dùng **định danh thực**.

## 5. Xác định quan hệ và bội số trước khi tạo bảng

Mô hình thực thể không chỉ là một danh sách các hộp. Cần mô tả **thực thể nào liên quan đến thực thể nào, bằng vai trò gì, và một thực thể có thể có bao nhiêu đối tượng liên quan**.

Trong ví dụ cửa hàng sách:

| Quan hệ | Cách đọc | Bội số từ phía nguồn |
| --- | --- | --- |
| `Customer — Order` | Một khách đặt các đơn hàng. | Một khách có thể có **0..n** đơn; mỗi đơn thuộc đúng **1** khách. |
| `Order — OrderItem` | Một đơn gồm các dòng hàng. | Một đơn có thể có **0..n** dòng ở mức dữ liệu tối thiểu; mỗi dòng thuộc đúng **1** đơn. |
| `Product — OrderItem` | Một dòng đơn chọn một sản phẩm. | Một sản phẩm có thể xuất hiện trong **0..n** dòng; mỗi dòng chọn đúng **1** sản phẩm. |

Về nghiệp vụ, một đơn **đã xác nhận** có thể bắt buộc chứa **ít nhất một** dòng. Nhưng một bảng `orders` có khóa ngoại từ `order_items` **không tự bảo đảm** điều kiện “mỗi đơn ít nhất một dòng”; cần quy tắc giao dịch/luồng xác nhận hoặc cơ chế kiểm tra bổ sung.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    CUSTOMERS {
        bigint customer_id PK
        string email UK
        string full_name
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

Sơ đồ mô tả **mô hình logic dự kiến**, không thay thế toàn bộ lược đồ SQL và quy tắc nghiệp vụ. Đặc biệt, `UK` minh họa nhu cầu mã duy nhất; việc chữ hoa/thường hay `NULL` được xử lý ra sao phải định nghĩa khi thực thi.

### 5.1. Quan hệ nhiều–nhiều thường cần thực thể liên kết

Một `Order` có thể chứa nhiều `Product`, và một `Product` có thể xuất hiện trong nhiều `Order`. Đây là quan hệ **nhiều–nhiều** nếu chỉ nhìn hai thực thể đầu cuối.

Trong quan hệ này lại có `quantity` và `unit_price`. Hai thuộc tính ấy không thuộc riêng `Order` (vì đơn có nhiều sản phẩm), cũng không thuộc riêng `Product` (vì mỗi lần bán có thể có giá/số lượng khác). Chúng thuộc **lần một sản phẩm xuất hiện trong một dòng của đơn** — tức thực thể liên kết `OrderItem`.

**Sai lầm thường gặp:** đặt `quantity` vào bảng `products` rồi cập nhật mỗi khi có người đặt hàng. Việc đó làm số lượng mua của đơn A ghi đè số lượng mua của đơn B, vì `quantity` của dòng đơn **không phải** lượng tồn kho hoặc thuộc tính cố định của sản phẩm.

### 5.2. Tách quan hệ khỏi thuộc tính mô tả quan hệ

`orders.customer_id` trong bảng SQL là **khóa ngoại thực thi quan hệ** “đơn thuộc về khách”; nó không có nghĩa khách hàng chỉ là một chuỗi số. Bản ghi khách có danh tính và thuộc tính riêng.

Với quan hệ có nhiều vai trò hoặc lịch sử, có thể phải mô hình thành thực thể riêng. Ví dụ, một nhân viên được **phân công** nhiều phiếu theo từng giai đoạn có thể cần `Assignment(ticket_id, employee_id, assigned_at, released_at)` thay vì chỉ giữ một `employee_id` hiện tại nếu cần lịch sử.

## 6. Từ mô hình thực thể sang lược đồ quan hệ bằng SQL

Một cách triển khai minh họa trên hệ quản trị quan hệ hỗ trợ `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE` và `CHECK`:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(120) NOT NULL,
    current_price DECIMAL(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
```

Giải thích những quyết định chính:

1. `customers.customer_id` xác định mỗi khách, không phụ thuộc email.
2. `products.product_id` xác định sản phẩm; `sku` được ràng buộc duy nhất theo giả định **mỗi SKU ứng với một sản phẩm**.
3. `orders.order_id` định danh giao dịch; `orders.customer_id` phải trỏ đến khách tồn tại.
4. `order_items` dùng khóa chính ghép `(order_id, line_no)`: một đơn có thể có nhiều dòng, nhưng số dòng không được trùng **trong cùng đơn**.
5. `order_items.product_id` liên kết đến sản phẩm; `quantity` và `unit_price` thuộc từng dòng, không thuộc riêng sản phẩm.
6. `NOT NULL` và `CHECK` mô tả một phần miền giá trị; những quy tắc như “đơn đã xác nhận phải có dòng” cần xử lý bổ sung.

Cú pháp và tên kiểu có thể cần điều chỉnh trên từng DBMS. Các ví dụ này **chưa** đưa ra cơ chế tự sinh mã, chuẩn hóa email, thuế, tiền tệ, thanh toán, kiểm soát kho hoặc quy tắc xóa dữ liệu; đó là những quyết định phải thiết kế theo nghiệp vụ thực tế.

### 6.1. Chèn dữ liệu theo thứ tự tham chiếu

```sql
INSERT INTO customers (customer_id, full_name, email)
VALUES
    (42, 'Lan', 'lan@example.test'),
    (77, 'Minh', 'minh@example.test');

INSERT INTO products (product_id, sku, product_name, current_price)
VALUES
    (7, 'BOOK-DB01', 'Cơ sở dữ liệu căn bản', 120000.00),
    (8, 'BOOK-SQL02', 'Bài tập SQL', 80000.00);

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, '2026-12-10 09:00:00', 'confirmed');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 7, 2, 120000.00),
    (1001, 2, 8, 1, 80000.00);
```

Mỗi dòng của đơn 1001 có **định danh ghép khác nhau**:

| order_id | line_no | product_id | quantity | unit_price (VND) |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 7 | 2 | 120.000 |
| 1001 | 2 | 8 | 1 | 80.000 |

Ví dụ giả định tất cả số tiền cùng là VND, chưa có thuế, phí giao hàng hoặc giảm giá. Giá `current_price` có thể đổi sau này; `unit_price` trên dòng đơn vẫn giữ giá đã dùng khi lập đơn theo quy tắc lịch sử giao dịch.

### 6.2. Dùng khóa để truy vấn đúng thực thể và liên kết

```sql
SELECT
    o.order_id,
    c.full_name,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

Với dữ liệu mẫu, kết quả là:

| order_id | full_name | item_total (VND) |
| ---: | --- | ---: |
| 1001 | Lan | 320.000 |

**Tại sao phải `JOIN` theo khóa?** Vì tên “Lan” không duy nhất, và một sản phẩm có thể xuất hiện trong nhiều đơn. Các khóa cung cấp đường liên kết chính xác giữa **những thể hiện thực thể**, thay vì ghép theo tên hiển thị hoặc thứ tự hàng.

### 6.3. Ràng buộc nào do cơ sở dữ liệu bảo vệ?

| Ràng buộc | Ví dụ | Điều được bảo vệ | Điều chưa tự bảo vệ |
| --- | --- | --- | --- |
| `PRIMARY KEY` | `customers.customer_id` | Không có hai hàng cùng ID và ID không `NULL`. | Quyền truy cập của người dùng vào khách. |
| `UNIQUE` | `products.sku` | Không trùng mã SKU theo quy tắc so sánh của DBMS. | SKU có thực sự bền vững theo nghiệp vụ. |
| `FOREIGN KEY` | `orders.customer_id` | Đơn tham chiếu khách tồn tại theo cơ chế toàn vẹn tham chiếu. | Khách có được phép đặt đơn ở trạng thái tài khoản hiện tại không. |
| `NOT NULL` | `orders.ordered_at` | Phải có một giá trị tại cột. | Thời điểm có hợp lệ về múi giờ và quy trình không. |
| `CHECK` | `quantity > 0` | Số lượng không âm và khác 0 khi dữ liệu khác `NULL`, ở đây có thêm `NOT NULL`. | Còn đủ hàng trong kho để giao không. |

Khi thực hiện nhiều thao tác liên quan (ví dụ tạo đơn, thêm dòng và trừ tồn kho), cần giao dịch hoặc cơ chế phối hợp phù hợp để tránh trạng thái dở dang. **Có khóa đúng không đồng nghĩa mọi cập nhật đồng thời đều an toàn.**

## 7. Những ngã rẽ thiết kế quan trọng

### 7.1. Cùng tên, cùng email hay cùng số điện thoại chưa chắc là cùng người

Khi nhập dữ liệu từ hệ CRM và hệ bán hàng, có thể có hai bản ghi trùng email. Đó có thể là bản sao của cùng một người, hoặc hai người dùng chung địa chỉ hộp thư theo tình huống nghiệp vụ. Không nên tự hợp nhất định danh chỉ vì một thuộc tính “trông giống nhau”.

Cần quy tắc **matching/identity resolution** rõ: mã nguồn, bằng chứng xác minh, mức tin cậy, lịch sử gộp/tách và cách sửa liên kết nếu ghép nhầm.

### 7.2. Một sản phẩm có nhiều phiên bản hoặc biến thể

Nếu một cuốn sách có nhiều định dạng bìa hoặc phiên bản, cần xác định:

- `Product` là tác phẩm chung, ấn bản hay từng SKU bán được?
- `sku` duy nhất ở cấp nào?
- Giá và tồn kho được quản lý ở cấp sản phẩm hay biến thể?

Mô hình `Product` một bảng trong ví dụ giả định **mỗi SKU là một sản phẩm bán được**. Khi yêu cầu thay đổi, có thể cần `Product` và `ProductVariant` riêng. Đặt tên đúng từ đầu giúp tránh dùng cùng một ID cho nhiều đối tượng khác bản chất.

### 7.3. Định danh có thay đổi không?

Định danh lý tưởng nên ổn định, nhưng thực tế có lúc hệ thống hợp nhất tài khoản, chia tách thực thể hoặc chuyển sang hệ mới. Khi đó cần kế hoạch **giữ khóa cũ, tạo ánh xạ hoặc chuyển tham chiếu có kiểm soát**, thay vì sửa hàng loạt theo STT hoặc tên.

Nếu dùng mã nghiệp vụ trong URL/API, phải xem mã có thể đổi không. Để giữ tham chiếu ổn định, có thể dùng ID nội bộ và một mã hiển thị riêng có quy tắc duy nhất.

### 7.4. Lịch sử trạng thái có phải thực thể riêng?

Một cột `orders.status` chỉ thể hiện **trạng thái hiện tại**. Nếu cần biết “ai chuyển từ `draft` sang `confirmed` lúc nào”, hãy cân nhắc thực thể sự kiện `OrderStatusEvent` với định danh sự kiện, `order_id`, trạng thái cũ/mới, thời điểm và tác nhân. Dữ liệu hiện tại và lịch sử đáp ứng hai câu hỏi khác nhau.

### 7.5. Một định danh cục bộ không đủ cho kho dữ liệu

Khi sao chép `orders` từ nhiều cửa hàng vào kho dữ liệu, chỉ giữ `local_order_no` có thể gây trùng: hai nguồn đều có đơn số 1001. Kho phân tích cần giữ **đủ phạm vi định danh**, chẳng hạn `(source_system, store_id, local_order_no)`, hoặc ánh xạ sang một khóa kho có khả năng truy vết nguồn.

Đây là lý do thiết kế định danh ở tầng tác nghiệp ảnh hưởng đến chất lượng tổng hợp và vận hành dữ liệu phân tích về sau.

## 8. Quy trình xác định thực thể, thuộc tính và định danh

Một quy trình thực tế có thể dùng khi phỏng vấn người hiểu nghiệp vụ:

1. **Thu thập tình huống và động từ:** ai tạo gì, ai sửa gì, cái gì liên quan với cái gì? Ví dụ “khách đặt đơn”, “đơn chứa sản phẩm”.
2. **Liệt kê ứng viên thực thể:** khách, sản phẩm, đơn, dòng đơn, thanh toán... Không vội quyết định mỗi danh từ là một bảng.
3. **Xác định vòng đời và phạm vi:** khách có thể đổi email? Sản phẩm có thể ngừng bán? Đơn có thể hủy? Dòng đơn có tồn tại độc lập?
4. **Ghi thuộc tính theo đúng chủ sở hữu:** số lượng mua và giá bán thuộc dòng đơn, không thuộc sản phẩm; tên khách thuộc khách.
5. **Chọn định danh và phạm vi duy nhất:** ID toàn cục hay mã cục bộ theo cửa hàng? Khóa ghép hay surrogate? Thuộc tính nào có thể đổi?
6. **Vẽ quan hệ, bội số và tính bắt buộc:** một khách có nhiều đơn; một dòng phải thuộc một đơn và một sản phẩm; đơn nháp có thể chưa có dòng.
7. **Nêu ràng buộc và trường hợp biên:** nhập trùng email, xóa sản phẩm đã bán, giá đổi, đơn có dòng trùng SKU, thanh toán lại, dữ liệu `NULL`.
8. **Ánh xạ thành bảng/khóa và kiểm tra với truy vấn thực tế:** lấy lịch sử đơn một khách, tổng tiền đơn, tìm sản phẩm trong đơn, cập nhật địa chỉ.
9. **Thử thay đổi dữ liệu:** tên, email, giá, trạng thái, vị trí hiển thị có đổi mà các tham chiếu vẫn đúng không?

Không cần đợi đến khi tất cả các bảng đã được tạo mới thảo luận định danh. Nếu chưa phân biệt được hai thể hiện của một thực thể, **việc thiết kế quan hệ và khóa ngoại có nguy cơ sai ngay từ đầu**.

## 9. Các lỗi mô hình hóa thường gặp

| Cách làm dễ sai | Vấn đề gây ra | Hướng sửa |
| --- | --- | --- |
| Dùng `full_name` để định danh khách. | Trùng tên, đổi tên làm tham chiếu nhầm. | Chọn ID ổn định, giữ tên là thuộc tính. |
| Dùng email làm khóa chính nhưng cho phép đổi email thường xuyên. | Mỗi lần đổi có thể phải cập nhật nhiều quan hệ tham chiếu. | Cân nhắc ID nội bộ và ràng buộc email riêng theo nghiệp vụ. |
| Lưu `product_name_1`, `product_name_2` trong `orders`. | Số dòng đơn không cố định, khó truy vấn và ràng buộc. | Dùng `OrderItem` tham chiếu `Product`. |
| Đặt `quantity` trong `products` để biểu thị số lượng đã đặt. | Các giao dịch khác nhau ghi đè nhau. | Đặt số lượng mua trong `OrderItem`; tồn kho là khái niệm khác. |
| Chỉ lưu giá hiện tại của sản phẩm rồi dùng tính lại đơn cũ. | Đơn lịch sử đổi số tiền khi sản phẩm tăng giá. | Lưu giá của từng dòng giao dịch, có quy tắc nhất quán. |
| Xem STT 1, 2, 3 của danh sách là định danh. | Lọc/sắp xếp làm cập nhật hoặc xóa nhầm hàng. | Truyền khóa thật khi thao tác. |
| Tưởng `FOREIGN KEY` bảo đảm mọi quy tắc kinh doanh. | Vẫn có thể có đơn đã xác nhận nhưng không có dòng. | Thêm kiểm tra nghiệp vụ/giao dịch phù hợp. |
| Tạo bảng riêng cho mọi thuộc tính. | Mô hình phức tạp không đem lại lợi ích. | Chỉ tách khi thuộc tính có quan hệ, vòng đời hay nhu cầu khai thác rõ. |
| Gộp mọi thứ vào một bảng duy nhất. | Lặp thông tin, khó bảo vệ toàn vẹn và cập nhật nhất quán. | Phân tách thực thể và quan hệ phù hợp, cân nhắc chuẩn hóa. |
| Dùng ID cục bộ như ID toàn hệ thống khi tích hợp nhiều nguồn. | Hai thực thể khác nhau có thể bị ghép nhầm. | Mang theo namespace/nguồn hoặc ánh xạ định danh được quản lý. |

## 10. Bài tập vận dụng có lời giải

### Bài 1 — Chọn thực thể hay thuộc tính

Ứng dụng quản lý phòng khám cần lưu bệnh nhân, cuộc hẹn, ngày sinh bệnh nhân, thời gian cuộc hẹn, bác sĩ và số điện thoại liên hệ. Hãy phân loại sơ bộ.

**Gợi ý đáp án:** `Patient`, `Appointment` và `Doctor` là ứng viên thực thể. `birth_date` thuộc `Patient`; `appointment_at` thuộc `Appointment`. Số điện thoại có thể là thuộc tính bệnh nhân nếu chỉ cần một số; nếu cần nhiều số, xác minh và lịch sử, cân nhắc thực thể liên quan. Cuộc hẹn có thể tham chiếu bệnh nhân và bác sĩ bằng định danh.

### Bài 2 — Vì sao không nên dùng email làm khóa chính?

Khách 42 đổi email từ `lan@example.test` sang `lan.new@example.test`. Những đơn hàng đã lập có phải đổi người mua không?

**Đáp án:** Không. Nếu `customer_id = 42` là định danh ổn định, các đơn vẫn tham chiếu khách 42; chỉ cập nhật thuộc tính email theo quy tắc nghiệp vụ. Email có thể vẫn cần bảo vệ duy nhất nhưng không nhất thiết là khóa chính.

### Bài 3 — Thuộc tính thuộc thực thể nào?

Trong một đơn, khách mua hai cuốn `BOOK-DB01` với đơn giá 120.000 VND. Hôm sau cửa hàng niêm yết sách này 130.000 VND. Nên lưu `quantity` và `unit_price` của lần mua ở đâu?

**Đáp án:** `quantity` và `unit_price` của lần mua thuộc `OrderItem`. `Product.current_price` thể hiện giá hiện tại; không tự cập nhật giá đã ghi trên dòng đơn.

### Bài 4 — Khóa ghép

Bảng `order_items` dùng khóa chính `(order_id, line_no)`. Có hai dòng `(1001, 1)` và `(1002, 1)`. Có trùng khóa chính không?

**Đáp án:** Không, vì hai **cặp** giá trị khác nhau. `line_no = 1` chỉ duy nhất trong phạm vi một đơn; không phải định danh toàn bảng nếu đứng một mình.

### Bài 5 — Quan hệ nhiều–nhiều

Một học viên có thể đăng ký nhiều khóa học, một khóa học có nhiều học viên. Mỗi lần đăng ký có `enrolled_at` và `result`. Nên đặt hai thuộc tính này ở đâu?

**Gợi ý đáp án:** Tạo thực thể liên kết `Enrollment` giữa `Student` và `Course`, chứa `enrolled_at` và `result`. Cần chọn danh tính phù hợp: nếu mỗi học viên chỉ đăng ký một lần cho một khóa, có thể dùng `(student_id, course_id)`; nếu được đăng ký lại nhiều kỳ thì cần thêm kỳ/lần đăng ký hoặc một `enrollment_id`.

### Bài 6 — Ràng buộc còn thiếu

`OrderItem` đã có khóa ngoại trỏ tới `Order`. Vậy có chắc mỗi đơn `confirmed` đều có ít nhất một dòng không?

**Đáp án:** Không. Khóa ngoại chỉ bảo đảm **nếu có dòng đơn thì đơn tham chiếu phải tồn tại**. Muốn đơn đã xác nhận bắt buộc có dòng, cần quy tắc xác nhận có kiểm tra trong giao dịch hoặc cơ chế DBMS phù hợp.

### Bài 7 — Phạm vi của mã

Hai cửa hàng A và B đều có mã đơn hiển thị `1001`. Hãy đề xuất cách phân biệt khi nạp dữ liệu vào kho phân tích.

**Đáp án:** Dùng định danh ghép như `(store_id, local_order_no)` nếu tổ chức bảo đảm bộ này duy nhất, hoặc ánh xạ sang một `order_id` toàn cục; khi cần phân biệt hệ nguồn còn phải giữ `source_system`. Không tự coi hai đơn cùng số 1001 là một đơn.

### Bài 8 — Có nên tạo thực thể riêng cho địa chỉ?

Đơn hàng cần lưu địa chỉ giao tại thời điểm chốt đơn. Khách có thể đổi địa chỉ mặc định sau đó. Có nên để đơn chỉ trỏ tới bản ghi địa chỉ hiện tại của khách?

**Gợi ý đáp án:** Không nên nếu yêu cầu giữ chính xác địa chỉ đã giao/đã cam kết trong lịch sử. Có thể lưu **snapshot địa chỉ trên đơn** hoặc một phiên bản địa chỉ bất biến; chọn mô hình dựa trên nhu cầu tái sử dụng, thay đổi và truy vết.

### Bài 9 — SQL với định danh

Để lấy thông tin đơn 1001 và tên khách, vì sao truy vấn nối `orders.customer_id = customers.customer_id` đúng hơn nối theo tên khách?

**Đáp án:** Định danh được ràng buộc giúp chỉ rõ khách nào đặt đơn; tên có thể trùng hoặc thay đổi. Phép nối theo tên có thể ghép nhầm hoặc nhân bản hàng.

### Bài 10 — Dòng đơn và vị trí hiển thị

Nếu `line_no` được dùng trong khóa chính `(order_id, line_no)` và hệ thống cho kéo-thả đổi thứ tự hiển thị các dòng, có nên đánh số lại `line_no` mỗi lần kéo-thả?

**Gợi ý đáp án:** Cần tránh làm thay đổi khóa đang được tham chiếu. Có thể thêm `sort_position` riêng cho thứ tự hiển thị, giữ `line_no` ổn định làm thành phần định danh, hoặc thiết kế `order_item_id` riêng. Nếu thực sự phải đổi khóa, phải có cơ chế cập nhật các tham chiếu nhất quán.

## Ghi nhớ

**Mô hình thực thể tốt bắt đầu từ việc xác định đúng cái gì tồn tại, dữ liệu nào mô tả nó, và làm sao nhận biết cùng một đối tượng qua các thay đổi.** Thực thể có danh tính và vòng đời; thuộc tính có ý nghĩa, miền giá trị và chủ sở hữu; định danh cần đủ duy nhất và ổn định trong phạm vi nghiệp vụ.

Khi chuyển sang mô hình quan hệ, **khóa chính** định danh hàng, **khóa ngoại** liên kết các hàng, còn `NOT NULL`, `UNIQUE` và `CHECK` bảo vệ một phần toàn vẹn dữ liệu. Đừng nhầm tên, email, mã cục bộ hay **số thứ tự hiển thị** với định danh bền vững khi chưa kiểm chứng quy tắc của chúng. Cuối cùng, hãy đối chiếu mô hình với các thao tác tạo, sửa, xóa, liên kết và tra cứu thực tế — vì **dữ liệu đúng không chỉ là lưu được, mà còn phải tiếp tục biểu diễn đúng nghiệp vụ khi hệ thống thay đổi**.
