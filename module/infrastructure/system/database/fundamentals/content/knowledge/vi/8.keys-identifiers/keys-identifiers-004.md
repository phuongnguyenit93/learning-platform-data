# Khóa ngoại và mối liên hệ giữa định danh với tham chiếu

Trong hệ thống quản lý đơn hàng, một đơn cần biết **nó thuộc khách hàng nào**. Bảng khách hàng có thể dùng mã định danh `customer_id` để phân biệt từng khách; bảng đơn hàng lưu chính mã đó để tham chiếu khách đã tồn tại. Cơ chế giúp cơ sở dữ liệu kiểm tra mối liên hệ này gọi là **khóa ngoại** (*foreign key*, viết tắt **FK**).

Khóa ngoại kết nối hai ý tưởng nền tảng: **định danh** (*identity*) cho phép nhận diện chính xác một thực thể hoặc bản ghi; **tham chiếu** (*reference*) cho phép bản ghi khác chỉ tới thực thể đó. Khi được khai báo và thực thi đúng, khóa ngoại giúp hạn chế những bản ghi có tham chiếu không hợp lệ, đồng thời làm rõ quan hệ giữa các bảng trong mô hình quan hệ.

Bài học thuộc chương **Khóa và định danh** trong mô-đun **DATABASE_FUNDAMENTALS**, tập trung vào cấu trúc bảng, khóa, ràng buộc toàn vẹn và SQL cơ bản. Các khái niệm còn liên quan đến chuẩn hóa, giao dịch, truy cập đồng thời, chỉ mục, thiết kế kết nối ứng dụng và nguyên tắc vận hành cơ sở dữ liệu. Ví dụ SQL chủ yếu dùng **PostgreSQL**; các DBMS khác có thể hỗ trợ những cú pháp hoặc hành vi khác nhau.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt khóa chính, khóa ứng viên, khóa duy nhất và khóa ngoại trong mối quan hệ giữa **định danh** và **tham chiếu**.
2. Giải thích ràng buộc toàn vẹn tham chiếu và hệ quả khi thêm, sửa, xóa bản ghi.
3. Sử dụng khóa ngoại để mô hình hóa quan hệ **một–nhiều**, **một–một**, **nhiều–nhiều** và **tự tham chiếu**.
4. Đọc và viết câu lệnh SQL khai báo FK đơn, FK ghép, `ON DELETE` và `ON UPDATE`.
5. Phân biệt ràng buộc FK với phép `JOIN`, chỉ mục, tính duy nhất, quyền truy cập và tham chiếu logic trong hệ thống phân tán/NoSQL.
6. Nhận diện các sai lầm thường gặp và lựa chọn chính sách thay đổi/xóa dữ liệu phù hợp nghiệp vụ.

## 2. Từ định danh đến tham chiếu

Giả sử bảng `customers` chứa khách hàng và bảng `orders` chứa đơn hàng:

| customers.customer_id | customers.full_name |
|---:|---|
| 101 | Nguyễn An |
| 102 | Trần Bình |

| orders.order_id | orders.customer_id | orders.total_amount |
|---:|---:|---:|
| 5001 | 101 | 150000 |
| 5002 | 101 | 220000 |
| 5003 | 102 | 90000 |

Trong ví dụ:

- `customers.customer_id` là **định danh** duy nhất của một khách hàng.
- `orders.order_id` là **định danh** duy nhất của một đơn hàng.
- `orders.customer_id` là **tham chiếu** từ đơn hàng tới khách hàng.
- Giá trị `101` lặp lại ở nhiều đơn hàng là điều bình thường: một khách hàng có thể có nhiều đơn.

Hai cột cùng tên `customer_id` không tự động tạo ra quan hệ. **Quan hệ được DBMS thực thi khi ta khai báo ràng buộc FOREIGN KEY** phù hợp; nếu chỉ giữ cột chứa mã nhưng không khai báo FK, ứng dụng phải tự kiểm tra và có thể để lọt tham chiếu không hợp lệ.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    CUSTOMERS {
        bigint customer_id PK
        text full_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        numeric total_amount
    }
```

Sơ đồ mô tả: một khách hàng có thể có **0, 1 hoặc nhiều đơn hàng**; mỗi đơn hàng trong mô hình này thuộc về **đúng một khách hàng** nếu cột FK còn có ràng buộc `NOT NULL`.

### 2.1. Các loại khóa liên quan

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Superkey (siêu khóa)** | Tập thuộc tính đủ để xác định duy nhất một hàng; có thể thừa thuộc tính | `(customer_id, full_name)` nếu `customer_id` vốn duy nhất |
| **Candidate key (khóa ứng viên)** | Siêu khóa tối thiểu, không có thuộc tính thừa | `customer_id` hoặc `email` nếu đều được bảo đảm duy nhất, không `NULL` |
| **Primary key (khóa chính — PK)** | Khóa ứng viên được chọn làm định danh chính; duy nhất, không `NULL` | `customers.customer_id` |
| **Alternate key (khóa thay thế)** | Khóa ứng viên khác không được chọn làm PK | `customers.email` nếu duy nhất và bắt buộc |
| **Foreign key (khóa ngoại — FK)** | Một hoặc nhiều cột tham chiếu tới khóa phù hợp ở bảng được tham chiếu | `orders.customer_id → customers.customer_id` |

**FK không buộc phải trỏ đến PK** trong mọi DBMS: một khóa hoặc tập cột có tính duy nhất phù hợp cũng có thể làm đích tham chiếu, theo quy tắc cụ thể của hệ quản trị. Ví dụ, một hệ thống có thể tham chiếu `customers.email` nếu email được khai báo làm đích hợp lệ. Tuy nhiên, email thường có thể thay đổi; mã định danh ổn định thường thuận tiện hơn cho liên kết lâu dài.

### 2.2. Khóa tự nhiên và khóa thay thế nhân tạo

- **Khóa tự nhiên** (*natural key*) dựa trên dữ liệu có ý nghĩa nghiệp vụ, chẳng hạn mã sản phẩm do tổ chức quản lý, với điều kiện nó thực sự duy nhất và ổn định trong phạm vi thích hợp.
- **Khóa thay thế nhân tạo** (*surrogate key*) được tạo chủ yếu để nhận diện bản ghi, chẳng hạn `BIGINT IDENTITY` hoặc UUID, và không nhằm mang ý nghĩa nghiệp vụ.

Không có loại khóa nào luôn tốt hơn trong mọi hoàn cảnh. Mã nhân tạo giúp giảm phụ thuộc khi thuộc tính nghiệp vụ thay đổi; nhưng vẫn cần constraint `UNIQUE` phù hợp để ngăn trùng lặp dữ liệu nghiệp vụ. Dù dùng khóa nào, **các bảng tham chiếu phải dùng giá trị định danh của đúng thực thể**.

## 3. Ràng buộc toàn vẹn tham chiếu

Một **ràng buộc toàn vẹn tham chiếu** (*referential integrity constraint*) nói rằng: giá trị FK khác `NULL` phải tìm được hàng tương ứng ở khóa đích được tham chiếu, theo quy tắc so khớp của FK.

Trong mô hình đơn hàng:

> Với mỗi hàng `orders` có `customer_id = x`, phải có một hàng `customers` mang `customer_id = x`. Nếu `orders.customer_id` được khai báo `NOT NULL`, không được bỏ trống mối liên hệ này.

Khi DBMS thực thi FK, các thao tác quan trọng được kiểm tra như sau:

| Thao tác | Điều DBMS phải bảo vệ |
|---|---|
| **INSERT** đơn hàng | Khách hàng được tham chiếu phải tồn tại; trừ trường hợp `NULL` được phép hoặc ràng buộc tạm hoãn hợp lệ |
| **UPDATE** cột FK | Mã khách mới phải hợp lệ theo constraint |
| **DELETE** khách hàng | Không được làm hỏng các tham chiếu còn lại; chính sách `ON DELETE` quyết định xử lý |
| **UPDATE** khóa được tham chiếu | Không được khiến các FK hiện có trở nên không hợp lệ; chính sách `ON UPDATE` quyết định xử lý |

### 3.1. Vai trò của `NULL`

FK **không tự động đồng nghĩa với bắt buộc có quan hệ**. Một cột FK đơn được phép `NULL` có thể biểu thị “chưa biết” hoặc “không áp dụng”. Trong SQL, `NULL` không phải mã định danh có thật và không cần có một hàng cha mang mã `NULL`.

Ví dụ `orders.customer_id BIGINT NULL REFERENCES customers(customer_id)` về mặt kỹ thuật cho phép đơn không gắn khách hàng. Nếu nghiệp vụ bắt buộc mỗi đơn thuộc một khách, nên dùng **`NOT NULL` cùng `FOREIGN KEY`**.

Đối với **FK ghép** nhiều cột, mặc định `MATCH SIMPLE` trong PostgreSQL cho phép bỏ qua kiểm tra khớp khi **bất kỳ** thành phần tham chiếu nào là `NULL`. `MATCH FULL` chỉ cho phép **tất cả cùng `NULL`** hoặc **tất cả cùng khác `NULL` và khớp**. Khi mọi thành phần được khai báo `NOT NULL`, khác biệt này không còn ảnh hưởng đến tính hợp lệ của các hàng mới.

### 3.2. FK không tự giải quyết mọi vấn đề dữ liệu

FK kiểm tra **sự tồn tại của đích tham chiếu**, nhưng không bảo đảm:

- Khách hàng hoặc đơn hàng có đúng quy tắc nghiệp vụ khác hay không;
- Đơn hàng chưa bị hủy, tài khoản còn hoạt động hoặc trạng thái hợp lệ theo quy trình phức tạp;
- Dữ liệu không bị trùng theo tiêu chí kinh doanh;
- Người dùng được phép đọc tất cả các bản ghi liên quan;
- Mọi dữ liệu trong hệ thống khác được đồng bộ đồng thời.

Các yêu cầu trên có thể cần `CHECK`, `UNIQUE`, transaction, kiểm soát quyền, logic ứng dụng hoặc quy trình đồng bộ riêng.

## 4. Khai báo và thử nghiệm FK bằng PostgreSQL

Các ví dụ dưới đây sử dụng bảng mới trong môi trường học tập. Khi triển khai thực tế, cần kiểm tra schema hiện hữu và quản lý thay đổi bằng migration. Giả định hai bảng chưa tồn tại trong schema `public`.

### 4.1. Tạo bảng cha và bảng con

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES public.customers (customer_id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);
```

Ở đây, bảng **được tham chiếu** (*referenced/parent table*) là `customers`; bảng **tham chiếu** (*referencing/child table*) là `orders`. Thuật ngữ “cha/con” nói đến quan hệ tham chiếu, không khẳng định thứ bậc sở hữu nghiệp vụ hay vị trí lưu trữ.

Ràng buộc `fk_orders_customer` có tên rõ ràng để hỗ trợ đọc lỗi và kiểm tra metadata. DBMS bảo đảm giá trị FK hợp lệ theo thời điểm kiểm tra constraint.

### 4.2. Thêm dữ liệu hợp lệ

Trong PostgreSQL có thể lấy khóa vừa tạo qua `RETURNING` rồi sử dụng khóa đó để thêm đơn ngay trong cùng câu lệnh:

```sql
WITH new_customer AS (
    INSERT INTO public.customers (email, full_name)
    VALUES ('an@example.test', 'Nguyễn An')
    RETURNING customer_id
)
INSERT INTO public.orders (customer_id, total_amount)
SELECT customer_id, 150000.00
FROM new_customer
RETURNING order_id, customer_id;
```

Cách này tránh giả định ID đầu tiên luôn bằng `1`: bộ sinh ID có thể đã được sử dụng hoặc bỏ qua một số giá trị. Khi cần dùng ID ở nhiều bước, ứng dụng có thể giữ ID do database trả về và thực hiện thao tác trong một giao dịch phù hợp.

### 4.3. Thử tham chiếu không tồn tại

```sql
-- Giả sử không có khách hàng mang customer_id = 999999999:
INSERT INTO public.orders (customer_id, total_amount)
VALUES (999999999, 50000.00);
```

Khi FK được thực thi và điều kiện giả định đúng, PostgreSQL từ chối thao tác với lỗi vi phạm khóa ngoại (SQLSTATE **23503**). Một thao tác bị từ chối không tự tạo ra “khách hàng rỗng” để thỏa FK.

Để quan sát các đơn hợp lệ cùng khách hàng:

```sql
SELECT o.order_id, c.full_name, o.total_amount
FROM public.orders AS o
JOIN public.customers AS c
  ON c.customer_id = o.customer_id
ORDER BY o.order_id;
```

**Phân biệt:** `FOREIGN KEY` là **ràng buộc dữ liệu**; `JOIN` là **phép kết hợp kết quả truy vấn**. Có thể `JOIN` hai bảng dù không khai báo FK nếu có điều kiện ghép phù hợp; ngược lại, có FK không có nghĩa DBMS tự động `JOIN` mỗi khi đọc bảng con.

## 5. Biểu diễn các kiểu quan hệ bằng FK

### 5.1. Một–nhiều (1:N)

Đây là mô hình thường gặp nhất: một khách có nhiều đơn; mỗi đơn thuộc một khách.

```text
customers(customer_id PK)
    1 ──────────── 0..N
                orders(order_id PK, customer_id FK NOT NULL)
```

Điều kiện FK bảo đảm **mỗi giá trị mã khách trên đơn tồn tại**. Việc `customer_id` ở bảng đơn **không có UNIQUE** cho phép nhiều đơn tham chiếu cùng một khách. FK không bắt buộc mọi khách hàng phải có đơn hàng.

### 5.2. Một–một (1:1)

Ví dụ mỗi khách có tối đa một hồ sơ mở rộng:

```sql
CREATE TABLE public.customer_profiles (
    customer_id BIGINT PRIMARY KEY
        REFERENCES public.customers(customer_id)
        ON DELETE CASCADE,
    preferred_language TEXT,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);
```

`customer_profiles.customer_id` **vừa là PK vừa là FK**. Tính duy nhất của PK giới hạn mỗi khách tối đa một hàng trong `customer_profiles`. Nếu mô hình cho phép khách không có hồ sơ, đây là quan hệ **0..1 hồ sơ trên một khách**; FK không tự bắt buộc mỗi khách phải có một hồ sơ.

Một cách khác là dùng cột FK kèm `UNIQUE` và `NOT NULL` phù hợp. **FK một mình không tạo quan hệ 1:1**, vì nhiều hàng con có thể cùng tham chiếu một hàng cha.

### 5.3. Nhiều–nhiều (N:M)

Ví dụ một đơn hàng có thể mang nhiều nhãn, và một nhãn có thể gắn cho nhiều đơn. Trong mô hình quan hệ, thường dùng **bảng liên kết** (*junction/association table*) với hai FK:

```sql
CREATE TABLE public.tags (
    tag_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tag_name TEXT NOT NULL UNIQUE
);

CREATE TABLE public.order_tags (
    order_id BIGINT NOT NULL
        REFERENCES public.orders(order_id)
        ON DELETE CASCADE,
    tag_id BIGINT NOT NULL
        REFERENCES public.tags(tag_id)
        ON DELETE RESTRICT,
    PRIMARY KEY (order_id, tag_id)
);
```

Khóa chính ghép `(order_id, tag_id)` ngăn gắn lặp **cùng một nhãn cho cùng một đơn**. Hai FK bảo đảm đơn và nhãn đều tồn tại. Quy tắc xóa nhãn được chọn `RESTRICT` trong ví dụ để không xóa nhãn còn được sử dụng; quy tắc xóa đơn là `CASCADE` để dọn các liên kết tương ứng. Đây là **lựa chọn nghiệp vụ có chủ đích**, không phải quy tắc mặc định cho mọi quan hệ N:M.

### 5.4. Quan hệ tự tham chiếu

Một bảng cũng có thể chứa FK trỏ về chính bảng đó; ví dụ nhân viên và người quản lý trực tiếp:

```sql
CREATE TABLE public.employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT NULL
        REFERENCES public.employees(employee_id)
);
```

`manager_id NULL` có thể biểu thị nhân viên không có quản lý trực tiếp. FK bảo đảm mã quản lý khác `NULL` tồn tại, nhưng **không tự bảo đảm sơ đồ quản lý không có chu trình** (A quản lý B và B quản lý A). Muốn ngăn chu trình cần quy tắc và cơ chế kiểm tra bổ sung.

## 6. Khóa ngoại ghép và định danh có phạm vi

Trong hệ thống nhiều tổ chức (*multi-tenant*), `project_id` có thể chỉ duy nhất **trong mỗi tenant**. Khi đó, định danh logic của dự án là cặp `(tenant_id, project_id)` chứ không phải riêng `project_id`.

```sql
CREATE TABLE public.projects (
    tenant_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    project_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE public.tasks (
    task_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    task_name TEXT NOT NULL,
    CONSTRAINT fk_tasks_project
        FOREIGN KEY (tenant_id, project_id)
        REFERENCES public.projects (tenant_id, project_id)
);
```

Ví dụ, dự án `(tenant_id=10, project_id=7)` khác dự án `(tenant_id=20, project_id=7)`. Nếu chỉ tham chiếu `project_id`, một task có nguy cơ gắn nhầm dự án của tenant khác. FK ghép buộc **cặp mã trên task phải khớp cùng một hàng dự án**, và cả hai cột đều `NOT NULL`.

**Cần phân biệt:** FK ghép không có nghĩa mỗi thành phần riêng lẻ phải duy nhất. Giá trị `project_id` có thể lặp ở nhiều tenant; chính **cặp** giá trị mới là khóa chính. Tương tự, cột đích của FK phải được khai báo theo đúng thứ tự/phạm vi phù hợp với khóa duy nhất được DBMS chấp nhận.

Khi FK ghép có thành phần được phép `NULL`, cần quyết định ngữ nghĩa `MATCH SIMPLE`/`MATCH FULL` thay vì mặc nhiên xem “một thành phần rỗng” là tham chiếu hợp lệ đến một thực thể.

## 7. Khi xóa hoặc cập nhật bản ghi được tham chiếu

Giả sử khách hàng `101` đã có hai đơn hàng. Nếu xóa hàng `customers.customer_id=101` mà các đơn vẫn giữ `orders.customer_id=101`, tham chiếu sẽ trở thành **mồ côi** (*orphan reference*). Câu lệnh khai báo FK quy định chính sách qua `ON DELETE` và `ON UPDATE`.

| Chính sách | Khi xóa/sửa khóa đích | Trường hợp phù hợp và lưu ý |
|---|---|---|
| `NO ACTION` | Không tự đổi hàng con; từ chối nếu khi kiểm tra constraint vẫn còn vi phạm | Chính sách mặc định trong PostgreSQL khi không ghi rõ hành động; có thể hoãn kiểm tra nếu constraint được khai báo hoãn |
| `RESTRICT` | Ngăn xóa/sửa khóa đích đang được tham chiếu | Phù hợp khi cần bảo vệ dữ liệu lịch sử; trong PostgreSQL không hoãn được hành động `RESTRICT` |
| `CASCADE` | Xóa các hàng con khi xóa cha; cập nhật giá trị FK tương ứng khi khóa cha thay đổi | Phù hợp với dữ liệu con phụ thuộc vòng đời cha; rất thận trọng với chuỗi xóa lan rộng |
| `SET NULL` | Đặt cột FK ở hàng con thành `NULL` | Chỉ dùng khi quan hệ tùy chọn và cột cho phép `NULL`; với cột `NOT NULL` sẽ không đạt yêu cầu |
| `SET DEFAULT` | Đặt cột FK về giá trị mặc định | Giá trị mặc định cũng phải thỏa FK hoặc cho phép `NULL`; không tự tạo hàng cha hợp lệ |

Ví dụ hai thiết kế có ngữ nghĩa khác nhau:

```sql
-- Minh họa phương án A: không cho xóa khách hàng còn đơn
FOREIGN KEY (customer_id)
REFERENCES public.customers(customer_id)
ON DELETE RESTRICT

-- Minh họa phương án B: bảng hồ sơ phụ thuộc vòng đời khách hàng
FOREIGN KEY (customer_id)
REFERENCES public.customers(customer_id)
ON DELETE CASCADE
```

Hai đoạn trên chỉ là **mảnh định nghĩa constraint**, không phải các câu lệnh độc lập để chạy trực tiếp. Phương án A được dùng trong `orders`; phương án B được dùng trong `customer_profiles`.

Không có lựa chọn hành động nào mặc định đúng cho mọi mô hình. Đơn hàng hoặc chứng từ kế toán thường cần chính sách lưu giữ riêng; cấu hình `CASCADE` bừa bãi có thể xóa cả dữ liệu lịch sử quan trọng. Khi cần “xóa mềm” (*soft delete*), cột trạng thái như `deleted_at` không thay thế được việc thiết kế FK và các truy vấn đọc dữ liệu đã đánh dấu xóa.

### 7.1. Cập nhật khóa định danh

Một lý do ưu tiên mã định danh ổn định là **khóa đích đổi sẽ ảnh hưởng đến mọi tham chiếu**. Với `ON UPDATE CASCADE`, PostgreSQL có thể cập nhật các FK tương ứng khi khóa cha đổi. Nhưng nếu dùng PK nhân tạo, thông thường không nên đổi PK thường xuyên chỉ để sửa thông tin nghiệp vụ như tên hoặc email. Khi cần đổi định danh, phải xem xét tất cả quan hệ, giao dịch và các hệ thống ngoài DBMS.

### 7.2. Kiểm tra ngay và kiểm tra hoãn

Trong PostgreSQL, một FK có thể được khai báo `DEFERRABLE` để cho phép hoãn kiểm tra một số ràng buộc đến cuối giao dịch, hữu ích trong một số thao tác cập nhật có quan hệ vòng hoặc chuyển đổi dữ liệu nhiều bước.

```sql
-- Ví dụ về khai báo một FK có thể hoãn kiểm tra:
CONSTRAINT fk_child_parent
FOREIGN KEY (parent_id)
REFERENCES parent(parent_id)
DEFERRABLE INITIALLY DEFERRED
```

Đây cũng là mảnh định nghĩa trong `CREATE TABLE` hoặc `ALTER TABLE`, không phải một lệnh độc lập. Ràng buộc được kiểm tra khi đến thời điểm áp dụng, thường vào cuối giao dịch; **hoãn kiểm tra không có nghĩa bỏ qua toàn vẹn tham chiếu**. Không phải mọi hành động `ON DELETE`/`ON UPDATE` đều có thể hoãn tương tự và hành vi cụ thể khác nhau giữa DBMS.

## 8. FK, JOIN, chỉ mục và hiệu năng: liên quan nhưng khác nhau

| Cơ chế | Mục tiêu chính | Điều không nên suy diễn |
|---|---|---|
| `PRIMARY KEY` / `UNIQUE` | Bảo đảm giá trị đích duy nhất theo quy tắc khóa | Không tự mô tả tất cả quan hệ nghiệp vụ |
| `FOREIGN KEY` | Bảo vệ sự tồn tại của bản ghi được tham chiếu | Không bảo đảm cột con duy nhất hoặc tự động thêm mọi chỉ mục |
| `JOIN` | Kết hợp dữ liệu giữa các nguồn trong một truy vấn | Không cần FK mới chạy được; JOIN không tạo constraint |
| `INDEX` | Hỗ trợ một số phương thức tìm kiếm, lọc, nối hoặc sắp xếp | Không thay thế FK; tạo index không bảo đảm mọi truy vấn dùng index |

Trong PostgreSQL, khai báo PK hoặc `UNIQUE` thông thường tạo chỉ mục phục vụ ràng buộc, còn **FK không tự tạo chỉ mục trên cột tham chiếu của bảng con**. Với bảng `orders` lớn, có thể cân nhắc:

```sql
CREATE INDEX idx_orders_customer_id
ON public.orders (customer_id);
```

Chỉ mục này có thể hỗ trợ `JOIN`, lọc theo mã khách và các thao tác kiểm tra FK liên quan đến bảng con. Tuy nhiên, nó chiếm dung lượng và tăng chi phí ghi; lựa chọn cần dựa trên dữ liệu, độ chọn lọc, kế hoạch thực thi và tải công việc. Có thể dùng `EXPLAIN` để xem kế hoạch dự kiến.

Với FK ghép `(tenant_id, project_id)`, thứ tự cột trong chỉ mục và điều kiện truy vấn thực tế cũng ảnh hưởng đến hiệu quả. Không nên đánh đồng “đã có constraint” với “đã có chỉ mục tối ưu”.

## 9. Toàn vẹn tham chiếu khi giao dịch và thay đổi schema

### 9.1. Ghi nhiều bảng trong cùng giao dịch

Ví dụ tạo khách hàng và đơn hàng gồm nhiều thao tác, cần xem xét tính **nguyên tử** (*atomicity*): nếu một bước lỗi, ứng dụng thường mong muốn hủy các bước liên quan. DBMS quan hệ hỗ trợ giao dịch để ràng buộc việc commit/rollback của các thao tác này.

```sql
BEGIN;

-- Thêm khách hàng, lấy customer_id bằng RETURNING.
-- Dùng customer_id vừa nhận để thêm đơn hàng phù hợp.

COMMIT;
```

Đây là khung thao tác minh họa. Các ứng dụng thực tế cần truyền giá trị ID giữa câu lệnh hoặc dùng CTE như phần 4.2. Việc kiểm tra FK diễn ra theo quy tắc giao dịch và chế độ hoãn của constraint; hệ quản trị có cơ chế đồng thời để bảo vệ tham chiếu trước các giao dịch tranh chấp xóa/thêm.

### 9.2. Bổ sung FK cho dữ liệu cũ

Khi hệ thống đã có dữ liệu từ trước, thêm FK có thể thất bại nếu tồn tại đơn hàng tham chiếu khách hàng không có trong bảng `customers`. Có thể kiểm tra **orphan reference** bằng:

```sql
SELECT o.order_id, o.customer_id
FROM public.orders AS o
LEFT JOIN public.customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.customer_id IS NULL;
```

Với dữ liệu hoàn toàn được bảo vệ bởi FK hiện hành, kết quả lý tưởng là **không có dòng**. Truy vấn đặc biệt hữu ích trước khi bật constraint trên bảng cũ hoặc khi kiểm tra dữ liệu nhập từ nguồn khác. Không nên tự động xóa các hàng mồ côi mà chưa hiểu nguyên nhân và yêu cầu lưu giữ.

PostgreSQL có hỗ trợ quy trình thêm FK dạng `NOT VALID` rồi `VALIDATE CONSTRAINT` để tách việc áp dụng ràng buộc cho thay đổi mới khỏi bước xác nhận dữ liệu hiện hữu. Tính phù hợp về khóa, thời gian quét bảng và khóa trong quá trình migration cần được kiểm tra theo phiên bản DBMS và tải thực tế.

### 9.3. Tra cứu khóa ngoại đã khai báo

Có thể xem định nghĩa FK trong PostgreSQL thông qua catalog:

```sql
SELECT conname AS constraint_name,
       pg_get_constraintdef(oid) AS definition
FROM pg_catalog.pg_constraint
WHERE contype = 'f'
  AND conrelid = 'public.orders'::regclass
ORDER BY conname;
```

Kết quả cho biết các ràng buộc FK được khai báo cho bảng `public.orders`, bao gồm cột tham chiếu, bảng đích và hành động nếu chúng có trong định nghĩa. Đây là giao diện riêng của PostgreSQL. Các DBMS khác có bảng/view metadata khác nhau; một số thông tin phổ biến có thể tra qua `information_schema` với mức độ hỗ trợ tùy hệ.

## 10. Mối liên hệ giữa FK và chuẩn hóa

Chuẩn hóa mô hình quan hệ giúp giảm trùng lặp và các bất nhất khi ghi. Ví dụ, thay vì chép `customer_name` và `email` vào **mỗi đơn**, có thể tách thông tin khách hàng sang `customers`, còn `orders` giữ `customer_id` làm FK.

Thiết kế này giúp:

- Thay đổi email khách ở **một nơi** thay vì sửa mọi đơn;
- Hạn chế việc nhiều đơn lưu các bản sao thông tin khách mâu thuẫn nhau;
- Thể hiện rõ quan hệ giữa hai loại thực thể;
- Dùng constraint để ngăn liên kết tới khách không tồn tại.

Tuy nhiên, **FK không tự bảo đảm cơ sở dữ liệu đã chuẩn hóa**. Một bảng có thể có FK nhưng vẫn chứa dữ liệu lặp không cần thiết hoặc phụ thuộc hàm không phù hợp. Ngược lại, với hệ phân tích, đôi khi người ta chủ động lưu dữ liệu đã tổng hợp/phi chuẩn hóa để tối ưu đọc; khi đó cần quản lý đồng bộ và ý nghĩa dữ liệu.

## 11. Khi tham chiếu vượt ra ngoài một cơ sở dữ liệu quan hệ

### 11.1. NoSQL và tham chiếu logic

Trong hệ quản trị tài liệu hoặc key-value, dữ liệu có thể được **nhúng** (*embed*) hoặc lưu mã tham chiếu ở tài liệu khác:

```json
{
  "orderId": "5001",
  "customerId": "101",
  "totalAmount": 150000
}
```

`customerId` là một tham chiếu **theo thiết kế ứng dụng**. Sự hiện diện của thuộc tính này **không đủ để suy ra** DBMS có constraint FK được thực thi như ở PostgreSQL. Các sản phẩm NoSQL có cơ chế bảo đảm nhất quán, validation và giao dịch khác nhau. Khi không có ràng buộc tham chiếu ở DBMS, ứng dụng hoặc quy trình dữ liệu phải xử lý bản ghi mồ côi, cập nhật và xóa một cách rõ ràng.

### 11.2. Nhiều dịch vụ và nhiều cơ sở dữ liệu

Nếu dịch vụ đơn hàng và dịch vụ khách hàng sử dụng **hai database độc lập**, FK trong một database thường không thể trực tiếp bảo đảm hàng của database còn lại tồn tại. Quan hệ khi đó có thể dựa trên định danh liên dịch vụ, API, sự kiện, cơ chế kiểm tra nhất quán cuối cùng, quy trình sửa sai và chính sách xóa dữ liệu.

Các nguyên tắc cần cân nhắc:

- Chọn định danh **ổn định, không nhập nhằng phạm vi**, đặc biệt trong môi trường nhiều tenant;
- Xác định hệ thống nào là **nguồn sở hữu** định danh và bản ghi;
- Nêu rõ thời điểm và mức độ nhất quán yêu cầu khi tạo/cập nhật/xóa tham chiếu;
- Thiết kế chiến lược xử lý sự kiện trễ, thực thể bị xóa và sự cố đồng bộ;
- Không tuyên bố có toàn vẹn tham chiếu ở cấp DBMS nếu thực tế chỉ có thỏa thuận ở ứng dụng.

## 12. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Hai cột cùng tên thì tự trở thành khóa ngoại.” | Chỉ thành constraint FK khi được khai báo và DBMS thực thi; tên cột có thể khác nhau. |
| “FK phải duy nhất trên bảng con.” | FK đơn thường được phép lặp; muốn 1:1 cần thêm `UNIQUE` hoặc dùng PK đồng thời làm FK. |
| “FK luôn bắt buộc có giá trị.” | Muốn bắt buộc phải thêm `NOT NULL`; tham chiếu tùy chọn có thể nhận `NULL`. |
| “FK chỉ tham chiếu PK.” | Tùy DBMS, khóa duy nhất phù hợp cũng có thể là đích FK. |
| “Có FK là truy vấn JOIN sẽ nhanh.” | Hiệu năng phụ thuộc chỉ mục, dữ liệu, thống kê và kế hoạch truy vấn. |
| “Đặt CASCADE cho mọi quan hệ sẽ đơn giản hơn.” | Có thể gây xóa lan truyền ngoài ý định và vi phạm yêu cầu lưu giữ dữ liệu. |
| “Có constraint FK là mọi quy tắc nghiệp vụ đã đúng.” | FK chỉ bảo vệ sự hợp lệ của tham chiếu theo constraint được khai báo. |
| “Trường customerId trong JSON tương đương FOREIGN KEY SQL.” | Đó có thể chỉ là tham chiếu logic; mức thực thi phụ thuộc công nghệ. |

## 13. Bài tập vận dụng

**Bối cảnh:** Một nền tảng học tập lưu `students`, `courses` và `enrollments`. Mỗi học viên có thể đăng ký nhiều khóa học; mỗi khóa học có nhiều học viên. Mỗi lượt đăng ký phải gắn với học viên và khóa học có thật.

**Yêu cầu:**

1. Thiết kế PK, FK và ràng buộc chống trùng đăng ký cho ba bảng.
2. Cho biết quan hệ N:M được biểu diễn bằng những quan hệ 1:N nào.
3. Nếu xóa một khóa học, hãy so sánh lựa chọn `ON DELETE RESTRICT` và `ON DELETE CASCADE` đối với bảng đăng ký. Trường hợp nào cần giữ lịch sử?
4. Một hàng `enrollments(student_id=12, course_id=800)` được thêm khi `course_id=800` chưa tồn tại. Điều gì xảy ra nếu FK đang được thực thi?
5. Nếu `courses` được chuyển sang database riêng của dịch vụ khác, có còn mặc định được DBMS bảo đảm FK liên dịch vụ không? Cần có cơ chế bổ sung nào?

<details>
<summary>Gợi ý đáp án</summary>

Một thiết kế quan hệ tối thiểu:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id) ON DELETE RESTRICT,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id) ON DELETE RESTRICT,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

1. `students.student_id` và `courses.course_id` là PK. Hai cột tương ứng trên `enrollments` là FK; PK ghép `(student_id, course_id)` ngăn đăng ký cùng khóa học nhiều lần trong thiết kế này. Nếu cho phép đăng ký lại nhiều kỳ, cần thêm mã lần đăng ký hoặc khóa theo kỳ.
2. Một học viên có nhiều hàng đăng ký; một khóa học có nhiều hàng đăng ký. Hai quan hệ 1:N qua bảng `enrollments` tạo nên quan hệ N:M giữa học viên và khóa học.
3. `RESTRICT` giữ khóa học nếu còn đăng ký; `CASCADE` xóa các bản ghi đăng ký liên quan khi khóa học bị xóa. Nếu dữ liệu đăng ký là chứng cứ lịch sử học tập, thường cần mô hình lưu giữ, vô hiệu hóa hoặc lưu trữ thay vì xóa hàng loạt; chính sách chính xác phụ thuộc nghiệp vụ.
4. DBMS từ chối thao tác nếu không có hàng `courses.course_id=800` ở thời điểm kiểm tra constraint (trừ ngữ cảnh hoãn kiểm tra hợp lệ trong giao dịch).
5. Không thể mặc nhiên dựa vào FK của một database để kiểm tra đối tượng trong database của dịch vụ độc lập. Cần thỏa thuận định danh, cơ chế xác minh, xử lý sự kiện/xóa và đối soát dữ liệu tùy yêu cầu nhất quán.

</details>

## 14. Tổng kết

- **Định danh** cho biết một hàng là ai/cái gì; **tham chiếu** cho biết hàng đó liên hệ tới thực thể nào.
- **Primary key** hoặc khóa duy nhất phù hợp xác định đích tham chiếu; **foreign key** giữ cho tham chiếu tới đích hợp lệ theo quy tắc DBMS.
- FK được dùng cho quan hệ 1:N, 1:1 (kèm tính duy nhất), N:M (qua bảng liên kết), tự tham chiếu và các định danh ghép.
- `ON DELETE`/`ON UPDATE` cần được chọn theo vòng đời dữ liệu; `CASCADE`, `RESTRICT` và `SET NULL` mang ý nghĩa nghiệp vụ rất khác nhau.
- FK khác `JOIN`, chỉ mục, `NOT NULL` và quyền truy cập; cần kết hợp đúng các cơ chế để bảo vệ dữ liệu và vận hành hiệu quả.
- Khi tham chiếu nằm ngoài phạm vi ràng buộc của một DBMS, thiết kế phải nêu rõ cơ chế duy trì quan hệ và giải quyết mất đồng bộ.

Hiểu rõ khóa ngoại giúp người học thiết kế các bảng có liên hệ chặt chẽ, tránh tham chiếu mồ côi, đọc truy vấn SQL đúng hơn và đánh giá an toàn các thao tác ghi, xóa hoặc thay đổi mô hình dữ liệu.
