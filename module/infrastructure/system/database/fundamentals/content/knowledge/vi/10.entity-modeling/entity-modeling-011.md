# Đọc sơ đồ ER và ký pháp chân quạ

> **Chương:** Mô hình thực thể  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc lựa chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao cần biết đọc sơ đồ trước khi viết SQL?

Một hệ thống bán hàng cần lưu khách hàng, đơn hàng, sản phẩm và các dòng hàng trong từng đơn. Người thiết kế cơ sở dữ liệu phải trả lời những câu hỏi như:

- Một khách hàng có thể chưa đặt đơn nào không?
- Mỗi đơn hàng có phải thuộc về đúng một khách hàng không?
- Một đơn hàng có thể có nhiều sản phẩm không?
- Một sản phẩm có thể xuất hiện trong nhiều đơn hàng không?
- Có bắt buộc mỗi đơn hàng phải có ít nhất một dòng hàng không?
- Nếu một khách hàng bị xóa, các đơn hàng cũ sẽ ra sao?

Nếu chỉ nhìn các bảng dữ liệu rời rạc, ta dễ nhầm lẫn các quy tắc quan hệ. **Sơ đồ thực thể–liên kết** (*Entity–Relationship Diagram*, ERD) giúp trình bày trực quan các thực thể, thuộc tính và quan hệ giữa chúng. **Ký pháp chân quạ** (*Crow's Foot notation*) diễn tả số lượng thực thể có thể tham gia mỗi quan hệ, nhất là các giới hạn **tối thiểu** và **tối đa**.

ERD là **bản mô tả cấu trúc và quy tắc nghiệp vụ**, không phải ảnh chụp trực tiếp của dữ liệu hiện có. Một đường nối ghi “một khách hàng có thể có nhiều đơn hàng” không có nghĩa khách hàng nào hiện cũng đang có nhiều đơn hàng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện thực thể, thuộc tính, khóa định danh và các đường quan hệ trong ERD.
2. Giải mã ký pháp chân quạ thành các cặp giới hạn `0..1`, `1..1`, `0..N` và `1..N`.
3. Đọc đúng một quan hệ **theo hai chiều** mà không đảo vị trí ký hiệu.
4. Phân biệt các quan hệ **một–một (1:1)**, **một–nhiều (1:N)**, **nhiều–nhiều (N:M)** và tính tùy chọn/bắt buộc.
5. Nhận biết thực thể kết hợp, quan hệ tự tham chiếu và quan hệ định danh.
6. Chuyển một ERD đơn giản thành bảng, khóa chính, khóa ngoại và ràng buộc SQL.
7. Xác định những quy tắc ERD mà `FOREIGN KEY` hoặc `NOT NULL` **chưa tự bảo đảm** ở DBMS.
8. Dùng ERD để trao đổi, rà soát và giải thích mô hình dữ liệu trước khi triển khai.

## 2. Nhận diện ba thành phần cơ bản

Một sơ đồ ERD thường có:

| Thành phần | Cách thể hiện thường gặp | Ý nghĩa |
|---|---|---|
| **Thực thể** (*entity*) | Hình chữ nhật chứa tên | Một loại đối tượng cần quản lý, ví dụ `CUSTOMER`, `ORDER` |
| **Thuộc tính** (*attribute*) | Dòng trong hộp thực thể hoặc hình oval tùy ký pháp | Thông tin mô tả đối tượng, ví dụ `email`, `order_date` |
| **Quan hệ** (*relationship*) | Đường nối giữa thực thể; đôi khi kèm động từ | Quy tắc liên kết, ví dụ “khách hàng đặt đơn hàng” |
| **Khóa** (*key*) | Biểu tượng khóa, chữ `PK`/`FK` hoặc gạch chân | Cách định danh thực thể hoặc tham chiếu thực thể khác |
| **Ký pháp tại đầu đường nối** | Vạch, vòng tròn và chân quạ | Số lượng tham gia tối thiểu/tối đa |

Ví dụ đơn giản:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    CUSTOMER {
        bigint customer_id PK
        string full_name
        string email
    }
    SALES_ORDER {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
```

Trong sơ đồ trên:

- `CUSTOMER` và `SALES_ORDER` là hai **loại thực thể**.
- `customer_id` là khóa chính của `CUSTOMER`.
- `order_id` là khóa chính của `SALES_ORDER`.
- `SALES_ORDER.customer_id` là khóa ngoại dự kiến tham chiếu `CUSTOMER.customer_id`.
- `places` mô tả ý nghĩa đường quan hệ: khách hàng **đặt** đơn hàng.
- `||` gần `CUSTOMER` và `o{` gần `SALES_ORDER` là ký pháp chân quạ sẽ được giải thích ngay sau đây.

Một **bản thể thực thể** (*entity instance*) là một khách hàng hoặc đơn hàng cụ thể. Nó khác **loại thực thể** (*entity type*) là `CUSTOMER` hoặc `SALES_ORDER` được mô tả trong sơ đồ.

### 2.1. Tên thực thể không nhất thiết là tên bảng vật lý

Ở mức **khái niệm (conceptual)**, sơ đồ có thể chỉ gồm “Khách hàng”, “Đơn hàng” và đường “đặt”. Ở mức **logic (logical)**, người thiết kế thêm thuộc tính, khóa ứng viên và ràng buộc. Ở mức **vật lý (physical)**, mô hình gắn với bảng, cột, kiểu dữ liệu, chỉ mục, DBMS và tên thật trong SQL.

Vì vậy, khi đọc ERD, cần biết đây là sơ đồ **khái niệm, logic hay vật lý**. Không nên mặc định mỗi hộp đều đã tồn tại thành một bảng trong DBMS.

### 2.2. Thực thể và thuộc tính: chọn cấp độ mô hình phù hợp

Ví dụ “địa chỉ giao hàng” có thể chỉ là nhóm cột trên đơn hàng (đường, quận, thành phố), hoặc là thực thể `ADDRESS` riêng khi nhiều đơn cần tham chiếu một địa chỉ đã lưu. Quyết định phụ thuộc:

- Địa chỉ có danh tính riêng và vòng đời riêng không?
- Có cần nhiều địa chỉ cho một khách hàng không?
- Địa chỉ trong đơn hàng phải lưu đúng **ảnh chụp tại thời điểm mua** hay luôn phản ánh địa chỉ hiện tại?
- Có quy tắc chia sẻ, sửa hoặc xóa địa chỉ không?

ERD không phải công cụ tự quyết định cách chuẩn hóa: người thiết kế phải xác định ngữ nghĩa nghiệp vụ và từ đó chọn thực thể, thuộc tính và quan hệ.

## 3. Giải mã ký pháp chân quạ

Ký pháp chân quạ thường ghép **một ký hiệu tối thiểu** và **một ký hiệu tối đa** ở mỗi đầu của đường quan hệ.

Các hình cơ bản:

- **Vòng tròn** `o`: tối thiểu **0**, tức tham gia có thể tùy chọn (*optional*).
- **Vạch đứng** `|`: trong vị trí tối thiểu, có nghĩa phải có ít nhất **1**; trong vị trí tối đa, có nghĩa tối đa **1**.
- **Chân quạ** `{` (nhìn như ba nhánh ở đầu đường): tối đa **nhiều**, thường ký hiệu `N` hoặc `*`.

Kết hợp hai dấu tại **một đầu** đường quan hệ tạo ra bốn khả năng chính:

| Dạng nhìn ở một đầu | Ký hiệu Mermaid ở **đầu phải** | Giới hạn | Cách đọc |
|---|---|---|---|
| Vòng tròn + vạch | `o|` | `0..1` | Không hoặc một |
| Vạch + vạch | `||` | `1..1` | Đúng một |
| Vòng tròn + chân quạ | `o{` | `0..N` | Không hoặc nhiều |
| Vạch + chân quạ | `|{` | `1..N` | Một hoặc nhiều |

Ở **đầu trái**, các ký hiệu có thể bị đảo chiều hình học do cách vẽ; không nên học thuộc chuỗi ký tự cho cả hai đầu rồi đọc máy móc. Hãy nhìn **hình vòng tròn, vạch và chân quạ** tại đầu mình đang xét.

### 3.1. Minh họa bốn trường hợp phổ biến

```mermaid
erDiagram
    A ||--o| B : zero_or_one
    C ||--|| D : exactly_one
    E ||--o{ F : zero_or_many
    G ||--|{ H : one_or_many
```

Cách đọc từ thực thể phía trái sang phía phải:

1. Một `A` liên kết với **0 hoặc 1** `B`.
2. Một `C` liên kết với **đúng 1** `D`.
3. Một `E` liên kết với **0 hoặc nhiều** `F`.
4. Một `G` liên kết với **1 hoặc nhiều** `H`.

Trong sơ đồ minh họa, đầu bên trái đều là `||`, nên mỗi bản thể phía phải cũng liên kết với **đúng một** bản thể phía trái. Các chữ A–H chỉ nhằm minh họa ký hiệu, không phải mô hình nghiệp vụ đề xuất.

### 3.2. Hai dấu ở mỗi đầu là hai chiều đọc khác nhau

Đây là quy tắc quan trọng nhất của Crow's Foot:

> **Ký hiệu gần thực thể X cho biết một bản thể của thực thể ở đầu bên kia có thể liên kết với bao nhiêu bản thể X.**

Chẳng hạn:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

Đọc theo hai chiều:

- **Từ khách hàng sang đơn hàng:** Một khách hàng có **0 đến nhiều** đơn hàng, vì ký hiệu **gần SALES_ORDER** là `o{`.
- **Từ đơn hàng về khách hàng:** Mỗi đơn hàng thuộc **đúng một** khách hàng, vì ký hiệu **gần CUSTOMER** là `||`.

Nếu nhìn thấy chân quạ cạnh `SALES_ORDER` rồi nói “mỗi đơn hàng có nhiều khách hàng” thì đã **đọc ngược đầu đường nối**.

### 3.3. “Bắt buộc” là bắt buộc của phía nào?

Câu “đơn hàng bắt buộc có khách hàng” có nghĩa là **mỗi đơn hàng** phải liên kết với ít nhất một khách hàng: đầu gần `CUSTOMER` là `||`.

Câu “khách hàng bắt buộc phải có đơn hàng” có nghĩa **mỗi khách hàng** phải liên kết với ít nhất một đơn hàng: đầu gần `SALES_ORDER` là `|{` (nếu khách hàng có thể nhiều đơn).

Hai quy tắc độc lập. Một hệ thường cho phép tạo tài khoản khách hàng trước khi đặt đơn, do đó lựa chọn `CUSTOMER ||--o{ SALES_ORDER` là hợp lý: khách hàng có thể có 0 đơn, nhưng đơn hàng phải có đúng 1 khách hàng.

## 4. Đọc quan hệ một–một (1:1)

Quan hệ **1:1** giới hạn tối đa một bản thể ở mỗi đầu. Nó có thể **bắt buộc hoặc tùy chọn** ở một hay cả hai phía.

Ví dụ: mỗi đơn hàng có thể có **tối đa một hóa đơn tổng hợp**, còn mỗi hóa đơn **phải** thuộc đúng một đơn hàng. Hệ thống cho phép đơn mới tạo chưa có hóa đơn:

```mermaid
erDiagram
    SALES_ORDER ||--o| INVOICE : has
    SALES_ORDER {
        bigint order_id PK
        string status
    }
    INVOICE {
        bigint invoice_id PK
        bigint order_id FK,UK
        datetime issued_at
    }
```

Cách đọc:

- Từ đơn hàng sang hóa đơn: **0 hoặc 1** hóa đơn (`o|` gần `INVOICE`).
- Từ hóa đơn sang đơn hàng: **đúng 1** đơn hàng (`||` gần `SALES_ORDER`).

Lưu ý đây là **quy ước nghiệp vụ giả định**. Một hệ hóa đơn thực tế có thể cần nhiều hóa đơn, hóa đơn điều chỉnh hoặc hoàn tiền; khi đó quan hệ phải được thiết kế khác.

### 4.1. Cách thực hiện 1:1 trong SQL

Với PostgreSQL, một cách phổ biến:

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE
        REFERENCES sales_orders(order_id),
    issued_at TIMESTAMPTZ NOT NULL
);
```

- `invoices.order_id` là `FOREIGN KEY`, ngăn hóa đơn tham chiếu đơn hàng không tồn tại.
- `NOT NULL` khiến mỗi hóa đơn phải có một `order_id`.
- `UNIQUE` khiến mỗi đơn hàng được tham chiếu bởi **tối đa một** hóa đơn.
- Chưa có hóa đơn cũng không vi phạm, vì `sales_orders` không bắt buộc luôn có hàng tương ứng trong `invoices`.

Có thể dùng `invoices.order_id` làm luôn **khóa chính** và khóa ngoại (*shared primary key*); lựa chọn phụ thuộc vòng đời và nhu cầu định danh hóa đơn.

### 4.2. Vì sao 1:1 không nhất thiết phải chia hai bảng?

Nếu thông tin hóa đơn rất ít, luôn xuất hiện cùng đơn hàng và có cùng vòng đời, người thiết kế có thể cân nhắc một nhóm cột chung trong bảng đơn hàng. Tách bảng 1:1 hữu ích khi có quyền truy cập khác nhau, thuộc tính tùy chọn/lớn, vòng đời riêng hoặc yêu cầu chuẩn hóa cụ thể.

**ERD cho biết liên kết**, không tự chứng minh chia hai bảng là tối ưu. Cần đánh giá nghiệp vụ và truy vấn thực tế.

## 5. Đọc quan hệ một–nhiều (1:N)

Đây là quan hệ rất thường gặp trong cơ sở dữ liệu quan hệ.

Ví dụ:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

**Một khách hàng** có thể đặt nhiều đơn hàng. **Một đơn hàng** thuộc đúng một khách hàng.

Ở mức lưu trữ quan hệ, khóa ngoại thường nằm ở **phía nhiều**, tức bảng `sales_orders` lưu `customer_id`:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Ở ví dụ này, `NOT NULL` + `FOREIGN KEY` bảo vệ việc **mỗi đơn hàng có đúng một khách hàng hợp lệ**. Nhưng chỉ những ràng buộc này **không bắt buộc mỗi khách hàng phải có ít nhất một đơn hàng**. Đó là lý do ký hiệu `o{` gần đơn hàng là hợp lý.

### 5.1. Optionality của phía một: khóa ngoại nullable

Giả sử một nhân viên **có thể chưa được phân công bộ phận**. Mỗi nhân viên thuộc tối đa một bộ phận, còn bộ phận có thể có nhiều nhân viên:

```mermaid
erDiagram
    DEPARTMENT o|--o{ EMPLOYEE : includes
```

Cách đọc:

- Từ bộ phận sang nhân viên: một bộ phận có **0 đến nhiều** nhân viên.
- Từ nhân viên sang bộ phận: mỗi nhân viên có **0 hoặc 1** bộ phận.

Ví dụ SQL:

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    department_id BIGINT NULL REFERENCES departments(department_id)
);
```

Cột `department_id` nullable thể hiện một nhân viên có thể chưa có bộ phận. Khi khác `NULL`, khóa ngoại phải tham chiếu hàng hiện có theo quy tắc DBMS.

Nếu quy định **mọi nhân viên phải thuộc một bộ phận**, đổi sang `department_id BIGINT NOT NULL REFERENCES ...` và đặt dấu `||` gần `DEPARTMENT`.

### 5.2. “Một–nhiều” không tự nói có được phép 0 hay không

Cùng gọi là 1:N, ta có thể gặp:

- `CUSTOMER ||--o{ SALES_ORDER`: một khách hàng có **0..N** đơn.
- `SALES_ORDER ||--|{ ORDER_ITEM`: một đơn có **1..N** dòng hàng.

Cả hai có phía “nhiều”, nhưng **mức tối thiểu khác nhau**. Trong tài liệu yêu cầu, ghi mỗi “1:N” mà không nói optionality là chưa đủ để xác định toàn bộ quy tắc.

## 6. Đọc quan hệ nhiều–nhiều (N:M) và thực thể kết hợp

Giả sử học viên đăng ký khóa học:

- Một học viên có thể học nhiều khóa.
- Một khóa có thể có nhiều học viên.

Ở mức khái niệm có thể vẽ:

```mermaid
erDiagram
    STUDENT }o--o{ COURSE : enrolls_in
```

Đây là quan hệ **N:M**. Hai phía đều có thể tham gia nhiều lần. Trong hình, ký hiệu ở mỗi đầu có phần tùy chọn, nên một học viên có thể chưa có khóa và một khóa có thể chưa có học viên.

Tuy nhiên, **một bảng quan hệ thông thường không chứa cả danh sách nhiều khóa trong một cột `student_id`**, và cũng không nên thêm một cột nhiều giá trị như `course_ids = "C01,C02,C03"`. Khi chuyển thành mô hình quan hệ, ta thường tạo một **thực thể kết hợp** (*associative entity*, *junction table*, *bridge table*) tên `ENROLLMENT`.

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : creates
    COURSE ||--o{ ENROLLMENT : receives
    STUDENT {
        bigint student_id PK
        string full_name
    }
    COURSE {
        bigint course_id PK
        string title
    }
    ENROLLMENT {
        bigint student_id PK,FK
        bigint course_id PK,FK
        datetime enrolled_at
        string status
    }
```

Cách đọc:

1. Một học viên có **0 hoặc nhiều** bản ghi đăng ký.
2. Mỗi bản ghi đăng ký thuộc **đúng một** học viên.
3. Một khóa học có **0 hoặc nhiều** bản ghi đăng ký.
4. Mỗi bản ghi đăng ký thuộc **đúng một** khóa học.

### 6.1. SQL cho bảng kết hợp

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    PRIMARY KEY (student_id, course_id)
);
```

Khóa chính kết hợp `(student_id, course_id)` bảo đảm một cặp học viên–khóa học xuất hiện tối đa một lần trong bảng. Điều này phù hợp nếu một học viên **không được đăng ký lại cùng khóa**.

Nếu nghiệp vụ cho phép học lại hoặc mỗi đợt đăng ký là một sự kiện riêng, khóa kết hợp trên **hai cột này** sẽ quá chặt. Ta có thể cần `enrollment_id` riêng hoặc bổ sung `attempt_no`/`session_id` để phân biệt lần học. **Thiết kế khóa phải bám quy tắc thực thể, không chỉ hình vẽ N:M.**

### 6.2. Vì sao thực thể kết hợp thường có thuộc tính riêng?

Bản ghi đăng ký không chỉ là cặp ID. Nó có thể có `enrolled_at`, `status`, `grade`, `fee_paid`... Những thuộc tính đó mô tả **lần liên kết cụ thể**, không phải mô tả riêng học viên hay riêng khóa học. Đó là dấu hiệu rõ ràng cần một thực thể kết hợp.

Ví dụ với sản phẩm và đơn hàng, `quantity` thuộc về **dòng hàng** (*ORDER_ITEM*) vì cùng một sản phẩm có thể được mua với lượng khác nhau trong từng đơn.

## 7. Ví dụ ERD bán hàng đầy đủ và cách đọc

Ta ghép các thành phần đã học vào một sơ đồ logic:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    SALES_ORDER ||--o| INVOICE : receives
    CUSTOMER {
        bigint customer_id PK
        string full_name
        string email UK
    }
    SALES_ORDER {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
    PRODUCT {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
    }
    ORDER_ITEM {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
    INVOICE {
        bigint invoice_id PK
        bigint order_id FK,UK
        datetime issued_at
    }
```

**Các giả định nghiệp vụ của sơ đồ:**

- Một khách hàng có thể có **0..N** đơn hàng; mỗi đơn thuộc **1** khách hàng.
- Một đơn phải có **1..N** dòng hàng; mỗi dòng thuộc **1** đơn.
- Một sản phẩm có thể xuất hiện trong **0..N** dòng hàng; mỗi dòng tham chiếu **1** sản phẩm.
- Một đơn có **0..1** hóa đơn; mỗi hóa đơn thuộc **1** đơn.

Đọc theo hai chiều từng quan hệ:

| Đường nối | Từ trái sang phải | Từ phải sang trái |
|---|---|---|
| `CUSTOMER` — `SALES_ORDER` | Một khách hàng có 0..N đơn | Một đơn có đúng 1 khách hàng |
| `SALES_ORDER` — `ORDER_ITEM` | Một đơn có 1..N dòng | Một dòng thuộc đúng 1 đơn |
| `PRODUCT` — `ORDER_ITEM` | Một sản phẩm có 0..N dòng đặt hàng | Một dòng chỉ một sản phẩm |
| `SALES_ORDER` — `INVOICE` | Một đơn có 0..1 hóa đơn | Một hóa đơn thuộc đúng 1 đơn |

**Quan trọng:** sơ đồ mô tả bất biến mong muốn của nghiệp vụ. Chỉ dựa vào `FOREIGN KEY` từ `ORDER_ITEM` tới `SALES_ORDER` thì DBMS bảo đảm **mỗi dòng có một đơn hợp lệ**, nhưng **chưa bảo đảm mỗi đơn có ít nhất một dòng**. Ràng buộc tối thiểu `1` ở phía nhiều có thể cần thao tác tạo đơn và dòng hàng trong cùng giao dịch, quy trình trạng thái hoặc cơ chế DB bổ sung.

### 7.1. Đừng nhầm mũi tên nghiệp vụ với quan hệ có hướng

Trong ERD, đường quan hệ thường không có ý nghĩa “dữ liệu chỉ đi từ trái sang phải”. Hướng trái/phải chủ yếu phục vụ bố cục và cách diễn đạt vai trò. Một quan hệ luôn cần đọc được theo **cả hai chiều**. Việc FK nằm ở bảng nào, API gọi theo hướng nào hoặc truy vấn SQL dùng `LEFT JOIN` theo phía nào là những vấn đề tiếp theo của triển khai.

## 8. Chuyển ERD thành bảng và ràng buộc SQL

Sơ đồ là đầu vào tốt để suy ra bảng, khóa và một phần tính toàn vẹn. Ta chuyển ví dụ bán hàng thành DDL PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) UNIQUE
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12,2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('DRAFT', 'CONFIRMED', 'CANCELED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES sales_orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE invoices (
    invoice_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE
        REFERENCES sales_orders(order_id),
    issued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Các câu lệnh minh họa những cách biểu đạt phổ biến:

- `PRIMARY KEY` định danh hàng và ngăn giá trị trùng.
- `FOREIGN KEY` bảo đảm tham chiếu tồn tại.
- `NOT NULL` có thể biểu đạt **mối liên kết bắt buộc từ hàng con tới hàng cha**.
- `UNIQUE` trên `invoices.order_id` biểu đạt tối đa một hóa đơn cho một đơn.
- Khóa chính `(order_id, line_no)` giữ mỗi số dòng duy nhất **trong phạm vi một đơn**, không bắt buộc duy nhất toàn bộ hệ thống.

**Cần xác minh thêm** những quy tắc mà DDL này chưa bảo vệ toàn diện:

1. Mỗi đơn **đã xác nhận** phải có ít nhất một dòng hàng.
2. Khi xác nhận, số lượng và giá của từng dòng phải hợp lệ theo thời điểm đặt.
3. Hóa đơn chỉ được phát hành cho đơn đủ điều kiện.
4. Một số thao tác xóa phải bị chặn hoặc thực hiện theo quy trình lưu lịch sử.
5. Người dùng hiện tại có quyền đọc hoặc sửa dữ liệu của khách hàng đó hay không.

Các quy tắc này thuộc **giao dịch, trạng thái nghiệp vụ, kiểm soát quyền** hoặc logic nâng cao, không thể tự suy ra từ dấu chân quạ và vài FK.

### 8.1. Vì sao không đặt `order_ids` thành chuỗi trong bảng khách hàng?

Một khách hàng có thể có nhiều đơn hàng. Nếu ghi `order_ids = '12,15,19'` vào một ô, việc kiểm tra FK từng phần tử, nối, thêm/xóa, đánh chỉ mục và bảo vệ tính toàn vẹn trở nên khó khăn. Mô hình quan hệ thông thường sử dụng **một hàng cho một đơn** và một FK `customer_id` trong bảng `sales_orders`. Thiết kế này phù hợp với nguyên tắc lưu giá trị nguyên tố trong bảng quan hệ và giúp quản trị khóa tham chiếu.

## 9. Tính tùy chọn và `NULL`: mối quan hệ cần đọc cẩn thận

Một liên kết `0..1` từ hàng con tới hàng cha có thể được thực hiện bằng **FK nullable**, nhưng kết luận chỉ đúng khi hiểu chính xác vai trò cột và giới hạn phía bên kia.

Ví dụ nhân viên có thể chưa có bộ phận:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    department_id BIGINT NULL
        REFERENCES departments(department_id)
);
```

Giá trị `department_id = NULL` biểu thị không có bộ phận được liên kết trong cách thiết kế này. Nhưng **`NULL` không phải một hàng bộ phận**; không được tạo “bộ phận NULL” để nối cho mọi nhân viên chưa phân công.

Một liên kết `0..N` từ bộ phận sang nhân viên lại **không yêu cầu cột mảng chứa N ID** ở bộ phận. Nó thường được biểu diễn bởi nhiều hàng nhân viên cùng tham chiếu một `department_id`.

### 9.1. Những trường hợp `NULL` không đủ diễn đạt ngữ nghĩa

Nếu doanh nghiệp cần phân biệt:
- Chưa được phân công.
- Không áp dụng bộ phận.
- Đã từng có bộ phận nhưng đã kết thúc phân công.
- Không được phép tiết lộ bộ phận.

thì một `department_id = NULL` duy nhất không tự thể hiện mọi trạng thái. Có thể cần cột trạng thái hoặc bảng lịch sử phân công. ERD chỉ rõ liên kết tùy chọn, nhưng mô hình nghiệp vụ phải giải thích **vì sao** nó tùy chọn.

### 9.2. `ON DELETE CASCADE` không được suy từ chân quạ

Ký pháp `1:N`, `0..1` hoặc `1..N` **không quyết định hành động xóa**. Xóa khách hàng có thể phải:
- Bị từ chối nếu vẫn có đơn hàng.
- Chỉ đánh dấu khách hàng ngừng hoạt động.
- Ẩn dữ liệu cá nhân nhưng giữ đơn theo chính sách lưu trữ.
- Xóa lan truyền trong một số quan hệ con có vòng đời phụ thuộc.

Cần thiết kế `ON DELETE RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL` hoặc logic ứng dụng theo nghiệp vụ/DBMS. Không có quy tắc “nhìn thấy chân quạ thì phải CASCADE”.

## 10. Quan hệ định danh và không định danh

Một số công cụ ERD dùng **đường liền** và **đường nét đứt** để phân biệt:

- **Quan hệ định danh (*identifying relationship*):** khóa của thực thể cha trở thành **một phần khóa chính** của thực thể con.
- **Quan hệ không định danh (*non-identifying relationship*):** con có FK tham chiếu cha nhưng FK **không nằm trong khóa chính** của con.

Tuy nhiên, quy ước về **kiểu nét đường** khác nhau giữa các công cụ và trường phái ký pháp. Luôn xem chú giải (*legend*) của sơ đồ. Không nên kết luận chỉ từ một đường liền rằng quan hệ chắc chắn bắt buộc, cũng không đồng nhất “định danh” với “xóa lan truyền”.

### 10.1. Ví dụ quan hệ định danh

Với bảng `order_items`:

```text
ORDER_ITEM(
    order_id   -- FK tới SALES_ORDER, đồng thời thuộc PK
    line_no    -- số dòng trong phạm vi một đơn, đồng thời thuộc PK
    product_id -- FK tới PRODUCT
    quantity
)

PRIMARY KEY (order_id, line_no)
```

Không thể định danh một dòng chỉ bằng `line_no = 1` vì mọi đơn đều có thể có dòng 1. Phải dùng cặp `(order_id, line_no)`. Vì vậy, `SALES_ORDER → ORDER_ITEM` là ví dụ tự nhiên cho quan hệ định danh.

### 10.2. Ví dụ quan hệ không định danh

Với `SALES_ORDER` có PK riêng `order_id` và FK `customer_id`, ta không cần đưa `customer_id` vào PK của đơn. Tức là quan hệ `CUSTOMER → SALES_ORDER` thường là **không định danh** trong thiết kế này, dù đơn vẫn bắt buộc phải có khách hàng theo FK `NOT NULL`.

**Kết luận:** “con bắt buộc có cha” là vấn đề **optional/mandatory**; “khóa cha là thành phần khóa con” là vấn đề **identifying/non-identifying**. Hai chiều phân loại độc lập.

### 10.3. Thực thể yếu (*weak entity*) và vòng đời

Trong mô hình ER cổ điển, thực thể yếu thường không có định danh hoàn chỉnh nếu tách khỏi thực thể chủ sở hữu. Ví dụ dòng hàng định danh bằng `order_id + line_no` có thể được xem là phụ thuộc định danh của đơn hàng. Nhưng các công cụ khác nhau có thể dùng thuật ngữ “weak entity” và ký hiệu riêng.

Một bảng dùng khóa kỹ thuật `order_item_id` dù vẫn có FK tới đơn hàng có thể được xem là **không phụ thuộc định danh** về mặt khóa chính, nhưng vòng đời và trách nhiệm xóa vẫn có thể phụ thuộc đơn. Đừng chỉ từ sơ đồ suy rằng hệ thống có hoặc không có ràng buộc vòng đời.

## 11. Quan hệ tự tham chiếu (*recursive relationship*)

Đôi khi một loại thực thể có quan hệ với **chính nó**. Ví dụ một nhân viên có thể có một người quản lý, và một người quản lý có thể hướng dẫn nhiều nhân viên.

Minh họa vai trò:

```mermaid
erDiagram
    EMPLOYEE o|--o{ EMPLOYEE : manages
```

Vì hai đầu đều là `EMPLOYEE`, cần gắn nhãn rõ ràng để người đọc không nhầm:

- Đối với vai trò **cấp dưới**, có **0..1** nhân viên trong vai trò người quản lý.
- Đối với vai trò **người quản lý**, có **0..N** nhân viên trong vai trò cấp dưới.

SQL:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    manager_id BIGINT NULL
        REFERENCES employees(employee_id),
    CONSTRAINT ck_not_self_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

Cột `manager_id` là FK tự tham chiếu. `NULL` cho phép nhân viên chưa có quản lý trực tiếp, chẳng hạn giám đốc cao nhất.

**Giới hạn:** `CHECK (manager_id <> employee_id)` chỉ cấm một người tự trỏ trực tiếp chính mình. Nó **không cấm chu trình dài** như A quản lý B, B quản lý C, C quản lý A. Nếu nghiệp vụ yêu cầu cây phân cấp không có chu trình, phải thiết kế thêm kiểm tra khi cập nhật, thủ tục phù hợp hoặc quy tắc quản lý đồ thị.

## 12. Quan hệ bậc ba và khi nào không nên ép thành nhiều đường 1:N

Đa số ERD nhập môn dùng đường giữa **hai** loại thực thể. Nhưng có nghiệp vụ liên kết đồng thời **ba** loại thực thể, ví dụ:

> Một giảng viên dạy một môn học tại một học kỳ cụ thể.

Ba yếu tố cùng xác định một phân công:
- `INSTRUCTOR`,
- `COURSE`,
- `SEMESTER`.

Nếu chỉ vẽ ba quan hệ đôi rời rạc “giảng viên dạy môn”, “môn ở học kỳ”, “giảng viên có học kỳ”, ta có thể **mất thông tin** về tổ hợp giảng viên–môn–học kỳ thực sự được phân công.

Khi chuyển sang cơ sở dữ liệu quan hệ, có thể tạo thực thể kết hợp `TEACHING_ASSIGNMENT` gồm các FK:

```mermaid
erDiagram
    INSTRUCTOR ||--o{ TEACHING_ASSIGNMENT : teaches
    COURSE ||--o{ TEACHING_ASSIGNMENT : for
    SEMESTER ||--o{ TEACHING_ASSIGNMENT : during
    TEACHING_ASSIGNMENT {
        bigint assignment_id PK
        bigint instructor_id FK
        bigint course_id FK
        bigint semester_id FK
        string classroom
    }
```

Các ràng buộc duy nhất cho tổ hợp phụ thuộc nghiệp vụ. Nếu **một môn có thể có nhiều lớp trong cùng học kỳ**, thì `UNIQUE(course_id, semester_id)` sẽ quá chặt; có thể cần thêm `class_section`. Đây là ví dụ tại sao ERD chỉ là bước đầu để hỏi đúng câu hỏi về khóa, định danh và quan hệ.

## 13. Phân biệt cardinality trong ERD và cardinality của quan hệ

Từ **cardinality** xuất hiện ở nhiều ngữ cảnh khác nhau của `DATABASE_FUNDAMENTALS`:

| Ngữ cảnh | Ý nghĩa của cardinality |
|---|---|
| **Mô hình quan hệ** | Số bộ/hàng hiện có trong một quan hệ |
| **ERD/Crow's Foot** | Số bản thể thực thể **được phép liên kết** với một bản thể phía đối diện, như `0..1`, `1..N` |
| **Thống kê cột/chỉ mục** | Có thể dùng để chỉ số giá trị phân biệt của một thuộc tính |

Ví dụ `CUSTOMER ||--o{ SALES_ORDER` mô tả **một khách hàng có thể có 0..N đơn hàng**, nhưng từ ký hiệu đó **không thể biết hiện có bao nhiêu hàng** trong `sales_orders`.

Một cơ sở dữ liệu có thể có 10.000 khách hàng và 500 đơn hàng mà vẫn tuân đúng sơ đồ. Hoặc 1 khách hàng có 100 đơn và 9.999 khách hàng chưa đặt đơn nào cũng vẫn tuân `0..N`.

**Không nhầm ký pháp chân quạ với số lượng hàng thực tế**; số hàng trong SQL cần được xác định bằng truy vấn/phép đếm thích hợp theo trạng thái giao dịch.

## 14. Những gì ERD thường không diễn đạt đủ

Một sơ đồ chân quạ rất hữu ích nhưng **không thay thế toàn bộ đặc tả hệ thống**. Nó thường không diễn đạt đầy đủ:

### 14.1. Quy tắc chuyển trạng thái

ERD có thể cho thấy `SALES_ORDER.status` nhưng không tự cho biết đơn có được chuyển từ `CANCELED` sang `CONFIRMED` hay không. Đây là quy tắc vòng đời, cần state machine/logic nghiệp vụ hoặc thao tác cập nhật có điều kiện.

### 14.2. Giới hạn theo thời gian

Một học viên có thể đăng ký lại một khóa sau một năm: quan hệ N:M vẫn đúng, nhưng khóa định danh của `ENROLLMENT` phải bao gồm thông tin phân biệt lần đăng ký. Một sơ đồ không ghi thời gian có thể che giấu yêu cầu này.

### 14.3. Điều kiện liên quan nhiều hàng

Ký hiệu `1..N` ở phía dòng hàng nói **mỗi đơn cần ít nhất một dòng**, nhưng DBMS với các FK thông thường có thể cho phép tạo đơn trống. Bảo đảm tối thiểu một con có thể đòi hỏi transaction, trạng thái `DRAFT`/`CONFIRMED`, trigger hoặc logic kiểm tra tại thời điểm xác nhận.

### 14.4. Quyền truy cập và chính sách bảo mật

Một đường nối không chứng minh người dùng được phép xem thông tin ở bảng liên quan. Hệ thống cần xác thực/ủy quyền, phân quyền DB hoặc RLS khi thích hợp. Quan hệ dữ liệu **không tự là quyền truy cập**.

### 14.5. Xóa, lưu lịch sử và bảo vệ tính liên tục

ERD không tự nói cần hard delete, soft delete, lưu phiên bản hay xóa lan truyền. Các quyết định đó liên quan yêu cầu tuân thủ, kiểm toán, giao dịch và vòng đời dữ liệu.

### 14.6. Hiệu năng vật lý

ERD không cho biết tải truy vấn, chỉ mục, phân vùng, bộ đệm, lưu trữ vật lý hoặc phương án truy cập mạng. Từ ERD có thể suy ra một số khóa và các FK cần được đánh giá về chỉ mục, nhưng tối ưu hiệu năng đòi hỏi đo tải thực tế.

## 15. Quy trình đọc ERD có hệ thống

Khi nhận một sơ đồ lạ, hãy làm theo thứ tự sau.

### Bước 1. Xác định ngữ cảnh và cấp độ sơ đồ

Nó mô tả hệ thống gì: tuyển sinh, bán hàng, y tế hay kho vận? Sơ đồ là conceptual, logical hay physical? Nó dùng biến thể Crow's Foot nào và có **chú giải** riêng không?

### Bước 2. Đọc các hộp thực thể và thuộc tính chính

Liệt kê thực thể và định danh có sẵn. Nếu hộp ghi PK/FK, xác định cột nào là khóa chính, cột nào tham chiếu bảng khác. Đừng vội suy quan hệ chỉ từ tên giống nhau nếu sơ đồ không có liên kết tương ứng.

### Bước 3. Đọc **từng đầu** quan hệ thành cặp min/max

Nhìn dấu **gần đầu bên phải**, nói một thực thể bên trái có bao nhiêu thực thể bên phải. Sau đó nhìn dấu **gần đầu bên trái** và đọc chiều ngược lại. Luôn nói thành **hai câu**.

### Bước 4. Dịch thành câu nghiệp vụ cụ thể

Thay vì chỉ ghi “1:N”, hãy viết:

- “Mỗi khách hàng có thể có **0 hoặc nhiều** đơn hàng.”
- “Mỗi đơn hàng phải có **đúng một** khách hàng.”

Nếu hai câu mâu thuẫn chính sách sản phẩm, cần sửa sơ đồ **trước** khi thiết kế bảng.

### Bước 5. Xác định cột FK và ràng buộc dự kiến

- 1:N thường FK ở phía nhiều.
- 1:1 thường cần FK cùng `UNIQUE` hoặc shared PK.
- N:M thường cần thực thể kết hợp.
- Cạnh bắt buộc từ con tới cha thường gắn với FK `NOT NULL`.
- Kiểm tra tối thiểu một hàng con hoặc quy tắc xuyên nhiều hàng thường cần cơ chế ngoài FK đơn giản.

### Bước 6. Hỏi về vòng đời và ngoại lệ

Thực thể có thể tồn tại độc lập không? Được xóa khi nào? Có được đăng ký lại, chuyển chủ sở hữu hoặc gắn nhiều vai trò không? Những câu hỏi này ảnh hưởng khóa và ràng buộc ngay cả khi ký pháp nhìn giống nhau.

### Bước 7. Đối chiếu SQL và dữ liệu mẫu

Tạo vài hàng minh họa, thử trường hợp không có quan hệ, một quan hệ, nhiều quan hệ và thao tác vi phạm. Nếu ERD ghi đúng một mà DDL không có `UNIQUE`, hoặc ERD ghi bắt buộc mà FK nullable, có thể tồn tại **độ lệch mô hình–triển khai**.

## 16. Những lỗi thường gặp khi đọc chân quạ

**“Chân quạ cạnh CUSTOMER nghĩa là khách hàng có nhiều đơn hàng.”** Sai nếu chân quạ thực sự ở **đầu CUSTOMER**. Ký hiệu gần CUSTOMER mô tả số khách hàng trên mỗi thực thể phía kia. Phải đọc từ cả hai chiều.

**“Có vòng tròn ở đâu thì toàn quan hệ là tùy chọn.”** Không đủ. Vòng tròn thuộc **một đầu quan hệ** và cho biết min=0 của phía đó. Đầu còn lại có thể bắt buộc.

**“1:N nghĩa là phía một luôn phải có ít nhất một phía nhiều.”** Sai. Cần phân biệt `0..N` và `1..N`.

**“Vẽ 1:1 thì chỉ cần FK là đủ.”** Sai. Nếu muốn mỗi bản thể cha được gắn với tối đa một con, thường cần `UNIQUE` trên FK hoặc shared PK.

**“N:M được lưu thành nhiều ID ngăn bởi dấu phẩy trong một ô.”** Không phù hợp với mô hình quan hệ thông thường. Nên dùng bảng/thực thể kết hợp với FK và khóa phù hợp.

**“Đường nối 1..N có nghĩa DBMS tự bảo đảm cha có ít nhất một con.”** Không đúng với FK thông thường. Cần kiểm tra quy tắc min=1 phía nhiều bằng cơ chế bổ sung nếu quan trọng.

**“Quan hệ định danh chính là quan hệ bắt buộc.”** Không. Định danh nói FK có là thành phần PK của con không; bắt buộc nói số tham gia tối thiểu là bao nhiêu.

**“Đường liền trên mọi công cụ đều có cùng ý nghĩa.”** Không. Ký pháp Chen, Crow's Foot, IDEF1X, UML và biến thể công cụ có cách thể hiện khác nhau; phải xem legend.

**“Ký hiệu N:M thể hiện số bản ghi hiện tại.”** Không. Nó là quy tắc số lượng tham gia cho phép, không phải `COUNT(*)` của bảng.

**“FK trong sơ đồ có nghĩa DBMS chắc chắn đã tạo ràng buộc.”** Chưa chắc. Sơ đồ logic có thể chỉ là đặc tả; cần kiểm tra DDL thực tế.

**“ERD nói CASCADE khi vẽ đường tới bảng con.”** Không. Cách xóa/cập nhật tham chiếu phải được thiết kế riêng.

**“Một hàng con có FK không NULL thì luôn đủ mọi quy tắc nghiệp vụ.”** FK + NOT NULL bảo vệ tham chiếu và hiện diện theo chính sách DBMS; các ràng buộc như quyền truy cập, trạng thái hay giới hạn sức chứa vẫn cần xử lý.

## 17. Tự luyện tập

### Bài 1. Đọc quan hệ khách hàng–đơn hàng

Cho ký pháp:

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
```

**Hỏi:** Một khách hàng có thể chưa có đơn hàng không? Một đơn hàng có thể không có khách hàng không?

*Đáp án:* Khách hàng có thể có **0** đơn vì đầu gần SALES_ORDER là `o{`. Đơn hàng phải có **đúng 1** khách vì đầu gần CUSTOMER là `||`.

### Bài 2. Đọc ký hiệu tối đa một

Cho:

```mermaid
erDiagram
    SALES_ORDER ||--o| INVOICE : has
```

**Hỏi:** Một đơn có thể có hai hóa đơn không? Một hóa đơn có thể không thuộc đơn nào không?

*Đáp án:* Không: đơn có `0..1` hóa đơn. Mỗi hóa đơn phải thuộc đúng một đơn, vì đầu cạnh SALES_ORDER là `||`.

### Bài 3. Chọn chỗ đặt khóa ngoại

Một bộ phận có nhiều nhân viên, mỗi nhân viên bắt buộc thuộc đúng một bộ phận. **Nên đặt FK ở đâu?**

*Đáp án:* Đặt `employees.department_id NOT NULL REFERENCES departments(department_id)` ở bảng phía nhiều. Ký pháp: `DEPARTMENT ||--o{ EMPLOYEE` nếu cho phép bộ phận chưa có nhân viên; đổi `o{` thành `|{` nếu nghiệp vụ yêu cầu luôn có ít nhất một nhân viên.

### Bài 4. Từ quan hệ N:M sang bảng

Một sinh viên có thể tham gia nhiều câu lạc bộ và mỗi câu lạc bộ có nhiều sinh viên. Cần lưu ngày tham gia. **Thiết kế ba bảng như thế nào?**

*Đáp án:* `STUDENT`, `CLUB` và `MEMBERSHIP(student_id FK, club_id FK, joined_at)`. Nếu mỗi sinh viên chỉ được tham gia một lần tại một câu lạc bộ, có thể dùng `PRIMARY KEY(student_id, club_id)`; nếu cho phép rời rồi tham gia lại nhiều lần, cần khóa nhận diện từng lần tham gia.

### Bài 5. Chỉ có FK chưa đủ

ERD ghi `SALES_ORDER ||--|{ ORDER_ITEM`. Bạn đã có `order_items.order_id NOT NULL REFERENCES sales_orders(order_id)`. **Điều gì vẫn chưa được DB tự bảo đảm?**

*Đáp án:* Chưa bảo đảm **mỗi đơn đều có ít nhất một dòng hàng**. Có thể tạo một đơn mà chưa có dòng nào. Cần cơ chế trạng thái hoặc transaction/validation tại thời điểm xác nhận, hoặc biện pháp DB phù hợp.

### Bài 6. Phân biệt identifying và non-identifying

Hai bảng:

```text
ORDERS(order_id PK, customer_id FK)
ORDER_ITEMS(order_id PK, FK; line_no PK; product_id FK)
```

**Hỏi:** Quan hệ nào thường là định danh và vì sao?

*Đáp án:* `ORDERS → ORDER_ITEMS` là định danh vì `order_id` (PK của cha) trở thành một phần PK của con. `CUSTOMERS → ORDERS` có thể là không định danh vì `customer_id` không thuộc PK của `ORDERS`.

### Bài 7. Tự tham chiếu

Một nhân viên có thể có một quản lý, nhưng quản lý có thể có nhiều cấp dưới. **Đặt cột nào và cần lưu ý điều gì?**

*Đáp án:* Dùng `employees.manager_id` nullable FK về `employees.employee_id`. Có thể cấm tự quản lý bằng `CHECK(manager_id <> employee_id)` theo quy tắc NULL của DBMS, nhưng muốn cấm chu trình nhiều người phải kiểm tra bổ sung.

### Bài 8. Đọc từ dữ liệu mẫu

Giả sử bảng đơn hàng có:

| order_id | customer_id |
|---:|---:|
| 10 | 2 |
| 11 | 2 |
| 12 | 3 |

Khách hàng 1 chưa đặt đơn. **Dữ liệu này có phù hợp với `CUSTOMER ||--o{ SALES_ORDER` không?**

*Đáp án:* Phù hợp nếu khách hàng 1, 2, 3 đều tồn tại và FK được bảo vệ: khách hàng 1 có 0 đơn, khách hàng 2 có 2 đơn, khách hàng 3 có 1 đơn; mỗi đơn có đúng một khách hàng.

### Bài 9. Phân biệt ER cardinality với COUNT

Sơ đồ cho phép một sản phẩm xuất hiện trong vô số dòng đơn hàng. Truy vấn `SELECT COUNT(*) FROM order_items WHERE product_id = 5` trả 0. **Có mâu thuẫn không?**

*Đáp án:* Không. `0..N` là số lượng liên kết **được phép**; `COUNT(*) = 0` là số hàng **thực tế** ở thời điểm truy vấn.

### Bài 10. Xác định ràng buộc 1:1

Một đơn hàng có tối đa một biên bản bàn giao, mỗi biên bản bắt buộc thuộc một đơn. **Chỉ `handover.order_id REFERENCES orders(order_id)` có đủ không?**

*Đáp án:* Chưa đủ; cần `NOT NULL` để biên bản bắt buộc gắn đơn và `UNIQUE` (hoặc shared PK) để mỗi đơn có tối đa một biên bản.

### Bài 11. Phát hiện mô hình chưa đầy đủ

Sơ đồ `INSTRUCTOR`–`COURSE` cho phép nhiều–nhiều, nhưng một giảng viên có thể dạy cùng môn ở nhiều học kỳ. **Chỉ bảng `instructor_course(instructor_id, course_id)` với PK hai cột có đủ không?**

*Đáp án:* Không nếu cần nhiều phân công cho cùng cặp giảng viên–môn. Nên mô hình hóa từng phân công theo học kỳ/lớp học, thêm `semester_id`, `section_id` hoặc khóa định danh riêng theo quy tắc nghiệp vụ.

### Bài 12. Giải thích đường nét đứt

Một công cụ ERD dùng đường nét đứt giữa CUSTOMER và SALES_ORDER. **Có thể kết luận mỗi đơn hàng không cần khách hàng không?**

*Đáp án:* Không. Ở nhiều công cụ nét đứt chỉ **non-identifying relationship**; điều đó không nói FK có nullable không. Phải kiểm tra ký hiệu min/max và ràng buộc FK/NOT NULL, cùng chú giải công cụ.

## 18. Ghi nhớ

- **ERD** mô tả các thực thể, thuộc tính, khóa và quy tắc liên kết; **Crow's Foot** giúp đọc giới hạn tham gia ở hai đầu của quan hệ.
- **Vòng tròn `o`** thường nghĩa là min=0; **vạch `|`** thể hiện một; **chân quạ** thể hiện max=nhiều.
- **Đọc ký hiệu gần phía X để biết một bản thể phía đối diện có thể liên kết với bao nhiêu X.** Luôn đọc đường nối theo cả hai chiều.
- Phân biệt **`0..1`, `1..1`, `0..N`, `1..N`** thay vì chỉ ghi 1:1 hay 1:N.
- **1:N** thường dùng FK ở phía nhiều; **1:1** có thể cần FK + `UNIQUE`; **N:M** thường dùng thực thể kết hợp.
- **Bắt buộc/tùy chọn** khác **định danh/không định danh**. Quan hệ có FK `NOT NULL` vẫn có thể là non-identifying nếu FK không thuộc PK của con.
- **FK không tự bắt buộc cha phải có ít nhất một con**, cũng không quyết định hành vi `ON DELETE`, lịch sử trạng thái, bảo mật hay tính đúng đắn nghiệp vụ.
- **Cardinality trên ERD** là quy tắc số liên kết được phép; **cardinality của quan hệ** là số hàng/bộ hiện có.
- Để triển khai chính xác, hãy **đối chiếu sơ đồ, DDL, dữ liệu mẫu và các trường hợp biên**.

Khi đọc thành thạo ký pháp chân quạ, bạn không chỉ nhận biết được “một–một”, “một–nhiều” hay “nhiều–nhiều”, mà còn diễn đạt được chính xác **mỗi đối tượng cần, được phép và không được phép liên kết với bao nhiêu đối tượng khác**. Đó là nền tảng để xây dựng bảng, khóa, ràng buộc toàn vẹn và truy vấn SQL đúng với nghiệp vụ.
