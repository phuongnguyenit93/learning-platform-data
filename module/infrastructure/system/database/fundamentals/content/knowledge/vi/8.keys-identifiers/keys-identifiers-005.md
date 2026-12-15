# Khóa nghiệp vụ và định danh kỹ thuật của cùng một thực thể

> **Chương:** Khóa và định danh  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Trong hệ thống bán hàng, khách hàng An có **mã khách hàng** `KH-2026-001` để nhân viên tra cứu. Đồng thời, cơ sở dữ liệu có thể gán cho hồ sơ đó một **định danh kỹ thuật** `customer_id = 101` để liên kết đơn hàng. Cả hai giá trị cùng chỉ tới **một thực thể khách hàng**, nhưng phục vụ những nhu cầu khác nhau. Khi doanh nghiệp đổi quy tắc đánh mã, các đơn hàng vẫn nên gắn với cùng hồ sơ.

Đây là lý do phân biệt **khóa nghiệp vụ (business key)** và **khóa thay thế/định danh kỹ thuật (surrogate key/technical identifier)**. Việc chọn và sử dụng chúng tác động đến tính toàn vẹn quan hệ, chuẩn hóa, cách viết SQL, xử lý cập nhật đồng thời, tích hợp các hệ thống và kho dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **danh tính thực thể**, **khóa nghiệp vụ** và **định danh kỹ thuật**.
2. Phân biệt **khóa ứng viên**, **khóa chính**, **khóa thay thế**, **khóa ngoại** và **ràng buộc duy nhất**.
3. Thiết kế bảng có **khóa kỹ thuật làm khóa chính** đồng thời bảo vệ tính duy nhất của **mã nghiệp vụ**.
4. Nêu ưu, nhược điểm của số nguyên tự sinh và UUID khi tạo định danh kỹ thuật.
5. Giải thích cách giữ liên kết khi mã nghiệp vụ được sửa, nhiều hệ thống cấp mã khác nhau hoặc một thực thể bị ghi trùng.
6. Áp dụng nguyên tắc chọn khóa vào API, giao dịch, hệ thống nhiều khách thuê và kho dữ liệu.

## 1. Danh tính thực thể khác với cách đặt tên

**Thực thể (entity)** là đối tượng mà hệ thống cần ghi nhận, chẳng hạn một khách hàng, sản phẩm hoặc đơn hàng. **Danh tính thực thể** trả lời câu hỏi: *Hai bản ghi đang nói về cùng một đối tượng hay hai đối tượng khác nhau?* Trong khi đó, **định danh** là giá trị hoặc tổ hợp giá trị dùng để nhận biết đối tượng theo một quy tắc xác định.

Một khách hàng có thể có:

| Dữ liệu | Ví dụ | Vai trò |
|---|---|---|
| Họ tên | An Nguyễn | Thuộc tính mô tả; có thể trùng và thay đổi |
| Số điện thoại | `0900000001` | Thông tin liên hệ, có thể thay đổi hoặc được tái cấp |
| Mã khách hàng | `KH-2026-001` | Mã nghiệp vụ để nhân viên, chứng từ hoặc đối tác tra cứu |
| Định danh kỹ thuật | `101` | Mã nội bộ của hồ sơ khách hàng trong cơ sở dữ liệu |
| Mã trên hệ thống đối tác | `EXT-A-778` | Định danh ở một không gian tên khác |

Giả sử hồ sơ của An có `customer_id = 101` và `customer_code = 'KH-2026-001'`. Khi bộ phận kinh doanh đổi mã thành `KH-HCM-001`, nếu quy tắc nghiệp vụ cho phép thì đó vẫn là **cùng khách hàng**. Nếu An đổi số điện thoại, danh tính cũng không tự thay đổi. Ngược lại, hai người cùng tên “An Nguyễn” vẫn là **hai thực thể khác nhau**.

**Lưu ý:** một định danh kỹ thuật cũng chỉ nhận biết **một bản ghi theo phạm vi của hệ thống cấp mã**. Nó không tự chứng minh hai hồ sơ trong hai hệ thống là cùng người, và cũng không tự ngăn một người bị lập hai hồ sơ riêng.

## 2. Khóa nghiệp vụ là gì?

**Khóa nghiệp vụ (business key)** là một thuộc tính hoặc tổ hợp thuộc tính được nghiệp vụ dùng để nhận diện một thực thể trong **phạm vi xác định**. Khóa nghiệp vụ cần có **quy tắc duy nhất rõ ràng** nếu được dùng để định danh duy nhất.

Ví dụ:

- Mã khách hàng do doanh nghiệp quản lý: `customer_code`.
- Mã sản phẩm (SKU) duy nhất **trong một danh mục được quy định**: `sku`.
- Mã đơn hàng có thể duy nhất trong toàn doanh nghiệp hoặc chỉ trong một chi nhánh/năm, tùy chính sách.
- Cặp `(tenant_id, customer_code)` khi mỗi khách thuê được tự cấp mã khách hàng trong hệ thống nhiều khách thuê.

Một giá trị được doanh nghiệp sử dụng **không mặc nhiên là khóa**. Họ tên, số điện thoại hoặc email có thể trùng, được sửa hoặc tái sử dụng. Chúng chỉ có thể được coi là khóa nghiệp vụ nếu quy định định danh và phạm vi duy nhất thực sự được bảo đảm. Trong dữ liệu thực tế, mã khách hàng được cấp có thể là một **business identifier** ngay cả khi mã ấy không xuất phát từ thuộc tính “tự nhiên” như ngày sinh hoặc email.

### Đặc điểm cần xác định trước khi dùng

| Câu hỏi | Vì sao quan trọng? | Ví dụ |
|---|---|---|
| **Duy nhất trong phạm vi nào?** | Cùng mã có thể xuất hiện ở hai chi nhánh/khách thuê | `(tenant_id, customer_code)` |
| **Ai cấp mã?** | Nhiều nguồn cấp mã cần không gian tên hoặc đối soát | ERP, CRM, hệ đối tác |
| **Có thể thay đổi không?** | Đổi mã ảnh hưởng đối tác và mọi nơi lưu bản sao | Đổi tiền tố `KH-` theo thương hiệu |
| **Có thể tái sử dụng không?** | Mã được cấp lại có thể khiến dữ liệu lịch sử nhập nhằng | Mã tài khoản đã đóng rồi mở lại |
| **Có thể chưa biết lúc tạo hồ sơ không?** | Khóa nghiệp vụ chưa có cần quy trình cấp mã | Hồ sơ tạm trước khi được phê duyệt |
| **Có phải dữ liệu nhạy cảm không?** | Không nên phơi bày số định danh cá nhân như khóa trong URL/log | Số giấy tờ nhận diện |
| **Có cần giữ lịch sử mã cũ không?** | Tích hợp và đối soát cần tìm lại mã trước đây | Bảng ánh xạ mã hiện hành/mã lịch sử |

Một khóa nghiệp vụ tốt thường **dễ hiểu trong ngữ cảnh, nhất quán, ít thay đổi và có quy tắc duy nhất được kiểm chứng**. Nhưng ngay cả mã tốt vẫn có thể cần đổi khi quy trình nghiệp vụ, hệ thống nguồn hoặc phạm vi cấp mã thay đổi.

### Khóa nghiệp vụ và khóa tự nhiên có hoàn toàn giống nhau?

Hai thuật ngữ thường được dùng gần nhau nhưng không luôn trùng nghĩa:

- **Khóa tự nhiên (natural key):** giá trị có sẵn từ đặc điểm của lĩnh vực nghiệp vụ, ví dụ một mã định danh chính thức nếu nó thực sự duy nhất và ổn định trong phạm vi áp dụng.
- **Khóa nghiệp vụ (business key):** giá trị được nghiệp vụ công nhận làm cách định danh, có thể là mã **do doanh nghiệp tự cấp** theo quy tắc.
- **Khóa thay thế (surrogate key):** định danh được hệ thống tạo chủ yếu để nhận biết bản ghi; giá trị không mang ý nghĩa nghiệp vụ.

Chẳng hạn, `KH-2026-001` do doanh nghiệp cấp là **khóa nghiệp vụ**; tùy cách dùng thuật ngữ, không nhất thiết gọi nó là “khóa tự nhiên”. Giá trị `101` do DBMS tự sinh làm khóa chính là **khóa thay thế**. Hai mã có thể cùng tồn tại và cùng hợp lệ theo những ràng buộc khác nhau.

## 3. Định danh kỹ thuật và khóa thay thế

**Định danh kỹ thuật (technical identifier)** là mã phục vụ vận hành phần mềm, lưu trữ hoặc liên kết dữ liệu. Khi một mã được tạo để nhận diện dòng mà **không mang nội dung nghiệp vụ**, nó thường được dùng làm **khóa thay thế (surrogate key)**.

Ví dụ:

```text
customer_id   = 101
customer_code = KH-2026-001
full_name     = An Nguyễn
```

Ở đây:

- `customer_id` là giá trị nội bộ, dùng để nối các bảng và quản lý quan hệ.
- `customer_code` là mã mà người dùng nghiệp vụ có thể tra cứu hoặc đưa lên chứng từ.
- `full_name` chỉ là thuộc tính mô tả, không đủ điều kiện làm khóa.

**Khóa kỹ thuật không thay thế quy tắc duy nhất của nghiệp vụ.** Nếu chỉ tạo khóa chính `customer_id` và không ràng buộc `customer_code`, DBMS vẫn có thể chấp nhận hai dòng khách hàng khác nhau mang cùng mã `KH-2026-001`. Cách thiết kế đúng khi mã phải duy nhất là bảo vệ **cả hai điều kiện**.

### Những cách cấp định danh kỹ thuật thường gặp

| Cách cấp | Ưu điểm | Đánh đổi |
|---|---|---|
| **Số nguyên tự sinh (identity/sequence)** | Ngắn gọn, dễ lưu, nối và lập chỉ mục | Cần cơ chế cấp số phù hợp nếu có nhiều nơi cùng tạo; có thể lộ thứ tự tương đối hoặc quy mô khi công khai |
| **UUID ngẫu nhiên (thường dùng UUIDv4)** | Khả năng tạo ở nhiều nơi mà ít nguy cơ trùng, khó đoán hơn mã tuần tự | Dài hơn số nguyên, chi phí chỉ mục/lưu trữ cao hơn trong nhiều triển khai; cần dùng bộ sinh chuẩn |
| **UUID có yếu tố thời gian (ví dụ UUIDv7)** | Có thể hỗ trợ tính cục bộ khi lưu theo thứ tự, tùy DBMS và bộ sinh | Chứa thông tin thời gian; hành vi sắp xếp và độ duy nhất phải theo triển khai; không phải cơ chế bảo mật |
| **Mã được một dịch vụ định danh cấp** | Có thể phối hợp định danh giữa nhiều thành phần | Cần đánh giá tính sẵn sàng, độ trễ và quản trị dịch vụ cấp mã |

Không nên suy từ `customer_id = 101` rằng đây là khách hàng thứ 101, hay mọi số nhỏ hơn đều từng tồn tại. **Sequence/identity có thể có khoảng trống** do giao dịch thất bại, rollback, bộ nhớ đệm hoặc thao tác cấp số khác. Khóa kỹ thuật cũng **không phải bí mật hay bằng chứng phân quyền**: dù dùng UUID khó đoán, API vẫn phải kiểm tra người gọi có quyền truy cập bản ghi đó hay không.

### Kiểu dữ liệu và phạm vi duy nhất

- `BIGINT` phù hợp với nhiều hệ thống có cơ chế cấp số nội bộ đáng tin cậy.
- `UUID` phù hợp khi muốn tạo định danh phân tán hoặc có yêu cầu tích hợp cụ thể.
- Với hệ thống nhiều khách thuê, `customer_id` có thể duy nhất **toàn hệ thống**, còn `customer_code` chỉ duy nhất **trong một tenant**.

Lựa chọn kiểu khóa ảnh hưởng kích thước khóa ngoại, chỉ mục và cách truyền dữ liệu qua API. Cần cân nhắc phạm vi định danh, tốc độ ghi, khả năng di chuyển và đặc tính của DBMS thay vì mặc định một kiểu luôn tốt nhất.

## 4. Một thực thể có hai định danh: mô hình quan hệ cụ thể

Giả sử hệ thống có hai bảng `customers` và `orders`. Người dùng nhập **mã khách hàng**, nhưng quan hệ từ đơn hàng đến khách hàng được giữ qua **khóa kỹ thuật**.

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : "có đơn"
    CUSTOMER {
        bigint customer_id PK
        string customer_code UK
        string full_name
    }
    ORDER {
        bigint order_id PK
        bigint customer_id FK
        numeric total_vnd
    }
```

Ví dụ DDL dùng cú pháp **PostgreSQL**:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(32) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT ck_customer_code_nonblank
        CHECK (LENGTH(BTRIM(customer_code)) > 0),
    CONSTRAINT uq_customer_code UNIQUE (customer_code)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    total_vnd NUMERIC(18,0) NOT NULL CHECK (total_vnd >= 0)
);
```

Lược đồ minh họa ba quy tắc độc lập:

1. **Mỗi hồ sơ có một định danh kỹ thuật duy nhất** nhờ `PRIMARY KEY(customer_id)`.
2. **Mỗi mã khách hàng chỉ được cấp cho một hồ sơ trong phạm vi bảng này** nhờ `UNIQUE(customer_code)` và `NOT NULL`.
3. **Mỗi đơn phải tham chiếu khách hàng tồn tại** nhờ `FOREIGN KEY(orders.customer_id)`.

Kiểm tra chuỗi mã không rỗng chỉ giới hạn **chuỗi rỗng hoặc toàn khoảng trắng thông thường** theo hành vi `BTRIM`. Nếu nghiệp vụ yêu cầu mã không phân biệt hoa/thường, bỏ khoảng trắng hoặc chuẩn hóa Unicode, cần xác định và áp dụng **một chính sách chuẩn hóa thống nhất** trước khi kiểm tra duy nhất. `UNIQUE(customer_code)` theo thiết lập mặc định không tự hiểu hai biểu diễn khác nhau là cùng một mã nghiệp vụ.

### 4.1. Ghi dữ liệu và nhận mã kỹ thuật

```sql
INSERT INTO customers (customer_code, full_name)
VALUES
    ('KH-2026-001', 'An Nguyễn'),
    ('KH-2026-002', 'Bình Trần')
RETURNING customer_id, customer_code;
```

DBMS tạo `customer_id`. Không cần và **không nên** dựa vào giả định rằng hai mã lần lượt là `1` và `2`; giá trị được trả về là nguồn đáng tin cậy để tiếp tục thao tác.

Giả sử muốn tạo đơn hàng cho mã nghiệp vụ `KH-2026-001`:

```sql
INSERT INTO orders (customer_id, total_vnd)
SELECT customer_id, 125000
FROM customers
WHERE customer_code = 'KH-2026-001'
RETURNING order_id, customer_id, total_vnd;
```

Từ góc nhìn nghiệp vụ, đơn được tạo cho **mã khách hàng mà người dùng biết**. Từ góc nhìn cơ sở dữ liệu, `orders.customer_id` lưu **khóa ngoại kỹ thuật**. Do `customer_code` là duy nhất, điều kiện tìm có tối đa một khách hàng phù hợp. Ứng dụng vẫn phải xử lý trường hợp **không tìm thấy** (lệnh chèn trên tạo 0 dòng).

### 4.2. Truy vấn để hiển thị cả hai định danh

```sql
SELECT
    o.order_id,
    c.customer_id,
    c.customer_code,
    c.full_name,
    o.total_vnd
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE c.customer_code = 'KH-2026-001';
```

Khi hiển thị chứng từ, ta có thể chọn `customer_code` vì nó có ý nghĩa với nhân viên. Khi xử lý quan hệ và truy vấn nội bộ, `customer_id` là định danh tham chiếu. Cả hai chỉ tới **cùng dòng `customers`**.

### 4.3. Khi mã nghiệp vụ thay đổi

Giả sử chính sách nghiệp vụ cho phép đổi mã khách hàng từ `KH-2026-001` sang `KH-HCM-001`:

```sql
UPDATE customers
SET customer_code = 'KH-HCM-001'
WHERE customer_code = 'KH-2026-001'
RETURNING customer_id, customer_code;
```

Sau thay đổi:

- `customers.customer_code` đã khác.
- `customers.customer_id` **không đổi**.
- `orders.customer_id` **không cần thay đổi** vì khóa ngoại vẫn trỏ tới cùng hồ sơ.
- Các truy vấn, báo cáo hoặc hệ thống bên ngoài **đang tìm theo mã cũ** cần được cập nhật hoặc được hỗ trợ bằng quy trình ánh xạ mã lịch sử.

Việc đổi mã có thể phải lưu **lịch sử, người thực hiện, lý do và thời điểm hiệu lực**. Không nên đổi mã tùy tiện nếu mã được ghi trên chứng từ pháp lý hoặc là khóa liên kết đã cam kết với đối tác.

### 4.4. Khóa kỹ thuật không ngăn trùng thực thể nghiệp vụ

Giả sử hai bộ phận cùng tạo hồ sơ cho một người nhưng cấp hai mã:

| customer_id | customer_code | full_name |
|---:|---|---|
| 101 | KH-2026-001 | An Nguyễn |
| 205 | KH-2026-088 | An Nguyễn |

Hai dòng **không vi phạm** `PRIMARY KEY` hay `UNIQUE(customer_code)` vì cả khóa kỹ thuật lẫn mã nghiệp vụ đều khác nhau. Vậy chúng có phải cùng một người không? **Không thể kết luận từ họ tên.** Cần quy trình xác minh danh tính, nguồn dữ liệu được tin cậy và xử lý hồ sơ trùng theo quy tắc nghiệp vụ.

Phân biệt ba việc:

- **Duy nhất của khóa kỹ thuật:** không có hai dòng cùng `customer_id`.
- **Duy nhất của mã nghiệp vụ:** không có hai dòng cùng `customer_code` trong phạm vi đã khai báo.
- **Không trùng thực thể ngoài đời:** cần quy tắc nhận diện và đối soát dữ liệu ngoài hai ràng buộc trên.

## 5. Khóa chính, khóa ứng viên, khóa thay thế và khóa ngoại

Những thuật ngữ này mô tả **vai trò trong mô hình quan hệ**, còn “nghiệp vụ” và “kỹ thuật” mô tả **nguồn gốc/ý nghĩa của định danh**.

| Thuật ngữ | Ý nghĩa | Ví dụ ở `customers` |
|---|---|---|
| **Siêu khóa (superkey)** | Tập thuộc tính có khả năng phân biệt mỗi hàng; có thể chứa thuộc tính thừa | `(customer_id, full_name)` |
| **Khóa ứng viên (candidate key)** | Siêu khóa **tối thiểu**, bỏ bất kỳ thuộc tính nào sẽ mất khả năng định danh duy nhất | `customer_id`; `customer_code` theo quy tắc |
| **Khóa chính (primary key)** | Khóa ứng viên được chọn làm định danh chính của bảng | `customer_id` |
| **Khóa thay thế (surrogate key)** | Khóa được cấp vì mục đích kỹ thuật, không mang ngữ nghĩa nghiệp vụ | `customer_id` tự sinh |
| **Khóa nghiệp vụ (business key)** | Giá trị được nghiệp vụ dùng làm định danh trong phạm vi đã thống nhất | `customer_code` |
| **Khóa thay thế theo nghĩa “khóa ứng viên còn lại” (alternate key)** | Khóa ứng viên không được chọn làm khóa chính; thường được bảo vệ bằng `UNIQUE` | `customer_code` |
| **Khóa ngoại (foreign key)** | Thuộc tính/tổ hợp thuộc tính tham chiếu khóa phù hợp ở bảng khác (hoặc cùng bảng) | `orders.customer_id` |

Để tránh nhầm hai nghĩa tiếng Anh gần giống: **surrogate key** là khóa thay thế **do hệ thống tạo**, còn **alternate key** là **khóa ứng viên khác khóa chính**. Cả hai có thể được gọi bằng những từ gần nhau trong tiếng Việt; nên nêu rõ tên tiếng Anh khi thảo luận thiết kế.

Một khóa nghiệp vụ **có thể** được chọn làm khóa chính nếu ổn định, nhỏ gọn và đáp ứng yêu cầu. Không có quy tắc rằng khóa chính bắt buộc là số nguyên tự sinh. Cũng không có quy tắc rằng tạo khóa kỹ thuật là có thể bỏ `UNIQUE` của khóa nghiệp vụ.

### NULL và ràng buộc duy nhất

Trong PostgreSQL, `PRIMARY KEY` bao gồm yêu cầu **`NOT NULL`**. Ràng buộc `UNIQUE` thông thường **cho phép nhiều hàng có `NULL`** ở cột được phép NULL, vì các giá trị NULL mặc định không được xem là bằng nhau cho mục đích này.

Nếu một mã nghiệp vụ **bắt buộc tồn tại và duy nhất**, nên khai báo **`NOT NULL` và `UNIQUE`**; không chỉ viết `UNIQUE` rồi mặc định rằng mọi hàng đều có mã. Nếu mã chỉ được cấp sau khi phê duyệt, có thể cần **trạng thái hồ sơ tạm**, quy trình cấp mã hoặc chính sách duy nhất có điều kiện; đừng tự ý dùng `'UNKNOWN'` hay `0` làm một mã giả cho tất cả hồ sơ.

### Khóa ghép cũng có thể là khóa nghiệp vụ

Ví dụ một dòng sản phẩm trong đơn có thể được định danh trong nghiệp vụ bởi **(mã đơn hàng, số thứ tự dòng)**. Hai thuộc tính này tạo một khóa ghép trong phạm vi đã xác định.

```text
(order_code = DH001, line_no = 1)
(order_code = DH001, line_no = 2)
(order_code = DH002, line_no = 1)
```

`line_no = 1` một mình không duy nhất trong toàn bộ hệ thống. Nếu dùng `order_line_id` tự sinh làm khóa chính, vẫn có thể thêm ràng buộc `UNIQUE(order_id, line_no)` để bảo vệ quy tắc “một số thứ tự chỉ xuất hiện một lần trong mỗi đơn”.

## 6. Phạm vi duy nhất: toàn hệ thống, khách thuê hay nguồn phát sinh?

Mã `C001` có thể duy nhất trong **doanh nghiệp A** nhưng cũng tồn tại trong **doanh nghiệp B**. Nếu hệ thống đa khách thuê (**multi-tenant**) lưu cả hai doanh nghiệp, `UNIQUE(customer_code)` trên toàn bảng có thể **quá chặt**; thay vào đó, nghiệp vụ cần `UNIQUE(tenant_id, customer_code)`.

Một ví dụ lược đồ **độc lập** với bảng ở phần 4:

```sql
CREATE TABLE tenant_customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_code VARCHAR(32) NOT NULL,
    full_name VARCHAR(150) NOT NULL,

    CONSTRAINT uq_tenant_customer_code
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_tenant_customer_id
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE tenant_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    CONSTRAINT fk_order_same_tenant_customer
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES tenant_customers (tenant_id, customer_id)
);
```

Ở đây:

- `customer_id` định danh kỹ thuật **duy nhất toàn bảng**.
- `(tenant_id, customer_code)` là khóa nghiệp vụ **trong từng tenant**.
- Khóa ngoại ghép `(tenant_id, customer_id)` giúp ngăn một đơn của tenant A tham chiếu nhầm khách hàng thuộc tenant B.
- Ràng buộc `UNIQUE(tenant_id, customer_id)` phục vụ mục tiêu tham chiếu ghép; dù `customer_id` đã là khóa chính toàn bảng, DBMS vẫn cần tập cột được tham chiếu được khai báo duy nhất theo quy tắc khóa ngoại của PostgreSQL.

Trong hệ thống thực tế, `tenant_id` cũng cần tham chiếu bảng tenant, đồng thời phải có **phân quyền và giới hạn dữ liệu theo tenant**. Khóa ngoại đúng không tự tạo cơ chế bảo mật tenant.

Nếu nhiều nguồn bên ngoài có cùng mã như `C001`, một cách biểu diễn khác có thể là **(source_system, external_customer_code)**. Không nên nhập mã nguồn A và B vào cùng một trường rồi mặc định chúng nhận biết cùng thực thể.

## 7. Vì sao khóa ngoại thường tham chiếu khóa kỹ thuật?

Khi mô hình quan hệ dùng `customer_id` làm khóa chính, các bảng liên quan thường tham chiếu `customer_id` thay vì sao chép mã nghiệp vụ:

```mermaid
flowchart LR
    CODE["Mã nghiệp vụ: KH-2026-001"] --> C["Hồ sơ khách hàng\ncustomer_id = 101"]
    ORDER["Đơn hàng\ncustomer_id = 101"] --> C
    C -->|Đổi mã theo quy định| NEW["Mã mới: KH-HCM-001"]
```

Lợi ích:

- Đổi tên hoặc mã theo nghiệp vụ **không buộc cập nhật mọi khóa ngoại**.
- Các khóa ngoại dạng `BIGINT` thường nhỏ gọn hơn chuỗi mã dài, có thể giảm chi phí lưu trữ/chỉ mục trong nhiều triển khai.
- Phân tách hợp đồng nghiệp vụ bên ngoài khỏi cấu trúc tham chiếu bên trong.
- Cho phép nhiều hệ thống nguồn có mã khác nhau được **ánh xạ** tới cùng hồ sơ sau khi đã xác minh.

Tuy nhiên, tham chiếu bằng khóa nghiệp vụ **không sai về bản chất**. Trong một số bảng tra cứu ổn định như mã quốc gia hoặc loại đơn vị, khóa nghiệp vụ ngắn và được quản lý chặt có thể phù hợp làm khóa chính/ngoại. Lựa chọn phụ thuộc độ ổn định của mã, đặc tính truy vấn và chi phí thay đổi.

### Đừng nhân bản mã nghiệp vụ khi không cần

Nếu `orders` chứa cả `customer_id` lẫn `customer_code` mà hai trường phải luôn nói về cùng khách hàng, hệ thống cần cơ chế giữ chúng nhất quán. Đây là một dạng **dư thừa** có thể gây bất thường khi cập nhật.

- Để hiển thị mã hiện hành, có thể **JOIN** sang `customers`.
- Nếu chứng từ bắt buộc lưu **mã khách hàng đúng tại thời điểm phát hành**, có thể lưu riêng `customer_code_at_issue` với ngữ nghĩa **ảnh chụp lịch sử**, không nhầm với mã hiện hành.
- Nếu dùng bản sao mã nghiệp vụ nhằm tăng tốc truy vấn, đó là **phi chuẩn hóa có chủ đích** và cần kế hoạch đồng bộ/kiểm thử.

## 8. Thay đổi mã, gộp hồ sơ và giữ lịch sử định danh

### 8.1. Đổi mã nghiệp vụ

Khi khách hàng đổi mã do chính sách mới, cần xác định:

1. Mã cũ còn được tìm kiếm trong bao lâu?
2. Có được tái sử dụng mã cũ cho khách hàng khác không?
3. API và đối tác đang lưu mã cũ sẽ biết mã mới bằng cách nào?
4. Chứng từ lịch sử phải thể hiện mã **tại thời điểm phát hành** hay mã **hiện hành**?
5. Ai có quyền đổi mã, có lưu dấu vết và kiểm tra trùng trước khi đổi không?

Một mô hình lịch sử đơn giản có thể lưu bảng `customer_code_history` gồm `customer_id`, `old_code`, `new_code`, `changed_at`, `reason`. Trong hệ phức tạp hơn, mã có thể có **khoảng hiệu lực** và các ràng buộc chống trùng mã theo thời gian. Phải xác định rõ một mã cũ có được tái sử dụng hay bị giữ vĩnh viễn.

### 8.2. Gộp hai hồ sơ trùng là bài toán khác đổi mã

Giả sử bộ phận hỗ trợ xác minh rằng hai hồ sơ kỹ thuật `101` và `205` thực sự thuộc cùng một khách hàng. Việc **gộp (merge)** có thể đòi hỏi:

- Chọn hồ sơ được giữ làm nguồn chính theo quy tắc nghiệp vụ.
- Xác minh những đơn, địa chỉ, sự đồng ý, lịch sử giao dịch nào được chuyển.
- Cập nhật các tham chiếu liên quan một cách nhất quán trong giao dịch hoặc quy trình chuyển dữ liệu có kiểm soát.
- Lưu ánh xạ từ định danh cũ sang định danh còn hiệu lực và theo dõi các hệ thống bên ngoài.
- Tránh xóa nhầm dữ liệu mà luật, hợp đồng hoặc nghiệp vụ yêu cầu giữ.

**Khóa kỹ thuật giúp phân biệt các hồ sơ, không tự quyết định hồ sơ nào đúng hoặc được phép gộp.** Gộp hai hồ sơ có thể làm thay đổi nghĩa của dữ liệu lịch sử, nên thường cần đối soát nghiệp vụ và kiểm toán riêng.

### 8.3. Khi một thực thể tách thành nhiều thực thể

Chiều ngược lại cũng có thể xảy ra: một khách hàng tổ chức ban đầu có một hồ sơ, sau đó cần tách thành hai pháp nhân. Không thể chỉ đổi mã trên một dòng và coi là xong. Cần xác định **hai thực thể mới**, phân bổ các giao dịch và duy trì nguồn gốc thay đổi. Đây là thay đổi **mô hình nghiệp vụ** chứ không chỉ vấn đề sinh mã.

## 9. Khóa và thao tác đồng thời: kiểm tra trước rồi chèn có đủ không?

Giả sử hai yêu cầu đồng thời cùng tạo khách hàng với mã `KH-2026-003`:

1. Yêu cầu A chạy `SELECT`, chưa thấy mã.
2. Yêu cầu B cũng chạy `SELECT`, chưa thấy mã.
3. Cả hai cùng cố gắng `INSERT`.

Nếu chỉ kiểm tra trùng ở mã ứng dụng, **cả hai yêu cầu có thể tưởng mã đang trống**. Ràng buộc `UNIQUE(customer_code)` trong DBMS mới là lớp bảo vệ giúp ngăn hai dòng cam kết cùng mã theo chính sách được khai báo.

Ví dụ PostgreSQL:

```sql
INSERT INTO customers (customer_code, full_name)
VALUES ('KH-2026-003', 'Cường Lê')
ON CONFLICT ON CONSTRAINT uq_customer_code
DO NOTHING
RETURNING customer_id;
```

Nếu chèn thành công, lệnh trả về mã kỹ thuật vừa tạo. Nếu đụng ràng buộc duy nhất, `DO NOTHING` không chèn và `RETURNING` không trả dòng. Ứng dụng phải xử lý **cả hai kết quả**; không được hiểu im lặng do xung đột là đã tạo khách hàng thành công.

Trong hệ thống cần **tạo hoặc lấy hồ sơ hiện có**, có thể thiết kế quy trình idempotent và tra cứu lại dưới điều kiện phù hợp. Nhưng **trùng mã nghiệp vụ không nhất thiết chứng minh nội dung yêu cầu mới giống hồ sơ cũ**. Đừng tự động dùng `ON CONFLICT DO UPDATE` để ghi đè thông tin khách hàng mà chưa kiểm tra quyền và quy tắc cập nhật.

**Giao dịch và truy cập đồng thời** vẫn cần được xét: ví dụ tạo đơn và ghi thanh toán phải có ranh giới giao dịch rõ ràng. Khóa, `UNIQUE` và `FOREIGN KEY` giúp bảo vệ các bất biến đã khai báo, nhưng không thay thế toàn bộ logic nghiệp vụ.

## 10. Định danh trong API, log và tích hợp nhiều hệ thống

### Mã nào nên xuất hiện bên ngoài?

Một API có thể dùng mã nghiệp vụ:

```http
GET /customers/by-code/KH-2026-001
```

hoặc dùng định danh kỹ thuật dạng UUID/số:

```http
GET /customers/101
```

Lựa chọn phụ thuộc hợp đồng API:

- Dùng mã nghiệp vụ thường dễ đối chiếu với chứng từ và quy trình của người dùng, nhưng phải có chiến lược xử lý **đổi mã**.
- Dùng định danh kỹ thuật giúp đường dẫn ổn định khi mã nghiệp vụ đổi, nhưng **có thể khiến chi tiết triển khai bị phụ thuộc bởi hệ thống ngoài**. Khi đã công bố nó qua API, mã này không còn chỉ là vấn đề nội bộ.
- Bất kể dùng loại mã nào, máy chủ vẫn phải **kiểm tra quyền truy cập**; không dựa vào mã khó đoán để bảo mật dữ liệu.
- Không nên công khai hoặc ghi log những mã chứa thông tin nhận diện nhạy cảm nếu không cần thiết.

### Ánh xạ định danh giữa hai hệ thống

Giả sử CRM có `crm_customer_id = 'CRM-778'`, hệ bán hàng có `customer_id = 101` và đối tác có `partner_ref = 'P-55'`. Các mã này thuộc **ba không gian tên** khác nhau. Chỉ sau khi xác minh là cùng khách hàng, ta mới tạo ánh xạ:

| Hệ thống cấp mã | Định danh tại nguồn | Định danh nội bộ đã đối soát |
|---|---|---|
| CRM | `CRM-778` | `101` |
| Đối tác | `P-55` | `101` |
| Bán hàng | `101` | `101` |

Một bảng ánh xạ có thể dùng `(source_system, source_customer_id)` làm **khóa nghiệp vụ trong phạm vi tích hợp**, và `customer_id` làm khóa ngoại đến hồ sơ chuẩn. Cần lưu nguồn, phiên bản/hiệu lực và tình trạng xác minh nếu quan hệ ánh xạ có thể thay đổi.

**Không nên đồng nhất hai bản ghi chỉ vì mã bằng nhau** khi chúng đến từ hai nguồn khác nhau. Ví dụ `C001` của CRM A và `C001` của CRM B chưa chắc cùng khách hàng.

## 11. Khóa trong kho dữ liệu và dữ liệu phân tích

Trong một **kho dữ liệu (data warehouse)**, người ta thường phân biệt:

- **Khóa nghiệp vụ của nguồn:** mã mà hệ thống nghiệp vụ dùng, có thể kèm `source_system` và `tenant_id`.
- **Khóa kỹ thuật của nguồn:** mã nội bộ dùng trong hệ giao dịch; không đương nhiên duy nhất giữa nhiều nguồn.
- **Khóa thay thế của bảng chiều (dimension surrogate key):** mã do kho dữ liệu cấp để liên kết **bảng sự kiện (fact)** với hàng chiều phù hợp.

Ví dụ bảng chiều khách hàng có thể có:

| customer_dim_key | source_system | customer_business_code | customer_name | valid_from | valid_to |
|---:|---|---|---|---|---|
| 5001 | CRM | KH-2026-001 | An Nguyễn | 2026-01-01 | 2026-06-30 |
| 5002 | CRM | KH-2026-001 | An Nguyễn (mới) | 2026-07-01 | còn hiệu lực |

Trong thiết kế **lưu lịch sử thay đổi kiểu SCD Type 2**, `customer_dim_key` có thể định danh **một phiên bản của hàng chiều**, chứ không chỉ định danh thực thể khách hàng xuyên thời gian. Hai hàng có cùng khóa nghiệp vụ nhưng khoảng hiệu lực khác nhau. Tùy mục tiêu, kho dữ liệu còn cần một **định danh thực thể ổn định** để liên kết các phiên bản của cùng khách hàng.

Bởi vậy, không thể suy rằng “một khóa nghiệp vụ phải ứng với đúng một khóa thay thế trong mọi mô hình và mọi thời điểm”. Quan hệ ánh xạ phụ thuộc **phạm vi, nguồn và ý nghĩa của bản ghi**. Thiết kế phân tích cần chỉ rõ dùng khóa nào khi báo cáo trạng thái hiện tại và khi tái dựng lịch sử.

## 12. Quy trình quyết định dùng khóa nghiệp vụ và khóa kỹ thuật

Khi thiết kế một bảng mới, hãy thực hiện tuần tự:

1. **Xác định thực thể:** một dòng ứng với điều gì? Một khách hàng, một hợp đồng hay một lần gia hạn hợp đồng?
2. **Nêu quy tắc định danh nghiệp vụ:** trường nào thực sự duy nhất, trong phạm vi và khoảng thời gian nào? Có đổi hoặc tái sử dụng được không?
3. **Chọn khóa chính:** dùng trực tiếp khóa nghiệp vụ khi thích hợp, hoặc tạo khóa kỹ thuật ổn định bằng `BIGINT`/`UUID`.
4. **Giữ ràng buộc nghiệp vụ:** nếu dùng khóa kỹ thuật làm `PRIMARY KEY`, vẫn tạo `UNIQUE`/`NOT NULL`/`CHECK` theo yêu cầu ở các trường nghiệp vụ.
5. **Thiết kế tham chiếu:** chọn khóa ngoại phản ánh đúng thực thể và ngăn liên kết sai phạm vi, đặc biệt ở hệ multi-tenant.
6. **Quy định vòng đời mã:** ai cấp, kiểm tra trùng, thay đổi, thu hồi, ánh xạ lịch sử, gộp và tách hồ sơ.
7. **Xác định hợp đồng API:** mã nào được phép công khai, cách xử lý đổi mã và phân quyền.
8. **Kiểm thử các trường hợp khó:** tạo đồng thời, mã trùng, mã thiếu, đổi mã, nhập dữ liệu từ hai nguồn, hồ sơ trùng người nhưng khác mã.

### Những quyết định thường gặp

| Tình huống | Một phương án hợp lý | Điều phải kiểm chứng |
|---|---|---|
| Khách hàng có mã nghiệp vụ có thể đổi | `customer_id` làm PK, `customer_code` UNIQUE | Mã cũ được xử lý và lưu lịch sử thế nào? |
| Danh mục mã ít đổi, được chuẩn hóa chặt | Có thể dùng mã nghiệp vụ làm PK | Mã có thực sự ổn định và không bị cấp lại không? |
| Đơn hàng cấp mã hiển thị theo chi nhánh/năm | PK kỹ thuật, UNIQUE theo phạm vi nghiệp vụ | Mã có thể trùng giữa chi nhánh hoặc năm không? |
| Hệ nhiều tenant | PK kỹ thuật và UNIQUE `(tenant_id, code)` | FK có bảo vệ đúng tenant không? |
| Sự kiện được tạo trên nhiều thiết bị trước khi đồng bộ | Định danh phân tán phù hợp | Có va chạm, trùng sự kiện hoặc cần idempotency không? |
| Kho dữ liệu lưu lịch sử phiên bản khách hàng | Khóa thay thế theo **phiên bản** hàng chiều | Cần thêm khóa thực thể ổn định và phạm vi mã nguồn nào? |

Không có quy tắc tuyệt đối “mọi bảng đều phải có khóa `id` tự sinh” hoặc “khóa nghiệp vụ luôn phải là khóa chính”. Điều quan trọng là **định danh chính xác thực thể và giữ đúng các bất biến nghiệp vụ**, đồng thời hỗ trợ truy vấn, thay đổi và vận hành.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Có `id` tự sinh rồi thì không cần UNIQUE cho mã nghiệp vụ.” | PK kỹ thuật ngăn trùng `id`, **không ngăn hai dòng có cùng mã nghiệp vụ**. |
| “Khóa nghiệp vụ luôn là khóa tự nhiên.” | Mã do doanh nghiệp cấp có thể là business key dù không phải thuộc tính tự nhiên của đối tượng. |
| “Một mã tồn tại trong dữ liệu nghĩa là nó duy nhất.” | Cần xác định phạm vi và ràng buộc; dữ liệu mẫu không chứng minh mọi trường hợp. |
| “Email hoặc số điện thoại đương nhiên là khóa khách hàng.” | Chúng có thể đổi, trùng, bị tái sử dụng hoặc chưa được xác minh. |
| “Hai người trùng tên là cùng một khách hàng.” | Tên không đủ bằng chứng để gộp thực thể. |
| “Đổi mã khách hàng thì phải đổi mọi khóa ngoại.” | Nếu FK tham chiếu khóa kỹ thuật ổn định, thường không phải đổi liên kết đơn hàng. |
| “UUID là bảo mật và không bao giờ trùng.” | UUID giảm nguy cơ trùng khi sinh đúng cách; vẫn cần ràng buộc duy nhất và kiểm tra quyền. |
| “Số tự tăng liên tiếp cho biết thứ tự giao dịch đã commit.” | Sequence có thể có khoảng trống và thứ tự cấp không đảm bảo thứ tự commit. |
| “Mã `C001` từ hai nguồn chắc chắn là cùng khách hàng.” | Cần thêm không gian tên nguồn và quy trình đối soát. |
| “Tạo khóa thay thế sẽ tự giải quyết hồ sơ trùng người.” | Khóa thay thế nhận biết **dòng dữ liệu**; xác định cùng thực thể cần quy tắc nghiệp vụ. |
| “Khóa thay thế kho dữ liệu luôn đại diện một thực thể.” | Trong mô hình lưu lịch sử, nó có thể đại diện **một phiên bản hàng chiều**. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Một hồ sơ có `customer_id = 101`, `customer_code = 'KH-001'`. Hãy nêu vai trò của hai trường. Nếu doanh nghiệp đổi `customer_code`, đơn hàng liên kết theo `customer_id` có phải cập nhật không?

**Câu 2.** Bảng `customers` có `customer_id` làm PK nhưng không có `UNIQUE(customer_code)`. Điều gì vẫn có thể xảy ra?

**Câu 3.** Một nhân viên đề nghị dùng `full_name` làm khóa chính vì “ai cũng có tên”. Hãy nêu hai lý do không phù hợp.

**Câu 4.** Trong hệ đa khách thuê, hai tenant đều có mã khách hàng `C001`. Nên dùng ràng buộc duy nhất nào nếu mã chỉ cần duy nhất trong từng tenant?

**Câu 5.** Vì sao ID tự tăng trong PostgreSQL có thể bỏ qua số `103`, và vì sao điều này không có nghĩa cơ sở dữ liệu mất một khách hàng?

**Câu 6.** Có hai hồ sơ khách hàng khác `customer_id` và khác `customer_code` nhưng trùng họ tên. Có nên tự động gộp không?

**Câu 7.** Một đơn hàng bắt buộc lưu mã khách hàng đã in trên chứng từ tại thời điểm phát hành. Khi mã hiện tại của khách hàng thay đổi, nên phân biệt hai trường dữ liệu như thế nào?

**Câu 8.** Hai dịch vụ cùng tạo khách hàng với một mã nghiệp vụ. Vì sao kiểm tra `SELECT` trước khi `INSERT` ở ứng dụng chưa đủ để ngăn trùng?

**Câu 9.** Trong kho dữ liệu dùng SCD Type 2, vì sao một khách hàng có thể có hai `customer_dim_key` khác nhau?

**Câu 10.** Khóa nghiệp vụ có thể là tổ hợp nhiều cột không? Cho một ví dụ có ý nghĩa.

### Đáp án gợi ý

1. `customer_id` là **định danh kỹ thuật/PK**; `customer_code` là **mã nghiệp vụ**. Nếu FK lưu `customer_id` không đổi thì đơn hàng vẫn tham chiếu đúng khách hàng; cần xử lý mã cũ ở các tích hợp/tra cứu.
2. Hai dòng có thể có **hai `customer_id` khác nhau nhưng cùng `customer_code`**; PK không bảo vệ quy tắc duy nhất của mã.
3. **Tên có thể trùng**, **có thể thay đổi** và có thể biểu diễn khác nhau ở các hệ thống/ngôn ngữ.
4. `UNIQUE(tenant_id, customer_code)`, kết hợp `NOT NULL` theo quy tắc và kiểm soát tham chiếu/phân quyền đúng tenant.
5. **Sequence cấp số độc lập với rollback** và có thể tạo khoảng trống; không được suy ra dữ liệu bị mất chỉ từ số thiếu.
6. **Không.** Cần xác minh danh tính và quy tắc gộp; trùng tên không đủ kết luận.
7. Lưu `customer_id` làm liên kết ổn định; nếu chứng từ phải giữ lịch sử, lưu thêm mã tại phát hành với tên/ý nghĩa rõ như `customer_code_at_issue`.
8. Hai yêu cầu có thể cùng thấy “chưa tồn tại” trước khi chèn. `UNIQUE` trong DBMS mới bảo vệ bất biến trước cạnh tranh ghi; ứng dụng xử lý xung đột.
9. Mỗi khóa chiều có thể chỉ đến **một phiên bản lịch sử** của khách hàng với khoảng hiệu lực riêng.
10. **Có.** Ví dụ `(tenant_id, customer_code)` hoặc `(order_id, line_no)` khi tính duy nhất chỉ đúng trong một phạm vi.

## Ghi nhớ

- **Một thực thể có thể có đồng thời khóa nghiệp vụ và định danh kỹ thuật**: chúng cùng chỉ tới đối tượng nhưng có vai trò, phạm vi và vòng đời khác nhau.
- **Khóa chính kỹ thuật không tự bảo đảm duy nhất nghiệp vụ**; cần bổ sung `UNIQUE`, `NOT NULL` và ràng buộc thích hợp.
- Khóa nghiệp vụ phải có **phạm vi duy nhất, quy tắc cấp, thay đổi, tái sử dụng và đối soát rõ ràng**; khóa kỹ thuật nên ổn định khi các thuộc tính nghiệp vụ đổi.
- **Khóa ngoại** giúp duy trì liên kết; trong hệ nhiều tenant hoặc nhiều nguồn, phải giữ đúng **không gian tên** của định danh.
- Định danh chỉ phân biệt **bản ghi trong phạm vi cấp mã**, không tự chứng minh hai bản ghi có cùng danh tính ngoài đời.
- Chọn khóa đúng giúp chuẩn hóa dữ liệu, viết SQL an toàn, xử lý cạnh tranh ghi, tích hợp API và thiết kế kho dữ liệu có thể kiểm chứng.
