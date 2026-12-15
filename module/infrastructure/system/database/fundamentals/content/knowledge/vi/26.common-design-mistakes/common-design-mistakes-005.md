# Bỏ ràng buộc cơ sở dữ liệu và chỉ dựa vào kiểm tra ứng dụng

Một ứng dụng có thể kiểm tra dữ liệu trước khi lưu: email đúng định dạng, số lượng sản phẩm lớn hơn 0, mã đơn hàng chưa tồn tại hoặc khách hàng được tham chiếu vẫn còn hoạt động. Những kiểm tra này cần thiết để hướng dẫn người dùng và trả lỗi dễ hiểu. Nhưng nếu chỉ kiểm tra ở ứng dụng rồi bỏ ràng buộc trong database, dữ liệu vẫn có thể sai khi có nhiều request đồng thời, nhiều dịch vụ cùng ghi, batch job chạy trực tiếp hoặc một đoạn code mới quên kiểm tra.

**Ràng buộc toàn vẹn (integrity constraint)** là quy tắc được DBMS thực thi để bảo vệ dữ liệu khi một thao tác ghi xảy ra. Khóa chính, khóa ngoại, UNIQUE, NOT NULL và CHECK giúp ngăn dữ liệu trùng, thiếu hoặc vi phạm quan hệ. Kiểm tra ở ứng dụng và ràng buộc ở database có mục đích bổ sung cho nhau: ứng dụng giúp người dùng hiểu lỗi sớm; database bảo vệ trạng thái lưu trữ trước mọi đường ghi.

Bài thuộc chương **Lỗi thiết kế thường gặp** của **DATABASE_FUNDAMENTALS**. Người học sẽ hiểu vì sao kiểm tra ứng dụng đơn lẻ không bảo đảm tính toàn vẹn, cách race condition làm hỏng giả định “đã kiểm tra rồi”, vai trò của từng loại constraint, cách phối hợp validation với transaction và cách xử lý lỗi constraint trong ứng dụng. Ví dụ dùng SQL PostgreSQL và Java; một số cú pháp hoặc hành vi NULL có thể khác giữa các DBMS.

## 1. Vì sao kiểm tra ở ứng dụng là chưa đủ?

Giả sử ứng dụng đăng ký tài khoản bằng email. Luồng xử lý ban đầu:

1. Nhận email từ người dùng.
2. Kiểm tra email có đúng định dạng.
3. Truy vấn database xem email đã tồn tại chưa.
4. Nếu chưa có, INSERT tài khoản mới.
5. Trả thông báo đăng ký thành công.

Luồng này có vẻ hợp lý khi chỉ có một request. Nhưng hai request có thể chạy cùng lúc và cùng đọc trạng thái “email chưa tồn tại” trước khi một trong hai ghi dữ liệu.

```text
Request A                     Request B
---------                     ---------
SELECT email: chưa có
                              SELECT email: chưa có
INSERT email
                              INSERT cùng email
COMMIT
                              COMMIT
```

Nếu database không có UNIQUE constraint, cả hai INSERT có thể thành công. Hệ thống có hai tài khoản cùng email dù từng request đều đã kiểm tra trước khi ghi.

Đây là một dạng **race condition**: kết quả của thao tác phụ thuộc vào thứ tự xen kẽ giữa các tiến trình đồng thời. Kiểm tra ở ứng dụng và thao tác ghi không phải một hành động nguyên tử, nên trạng thái có thể thay đổi ở giữa hai bước.

### 1.1. Database là điểm bảo vệ chung

Một hệ thống thực tế có thể ghi dữ liệu từ web/API, ứng dụng mobile, dịch vụ đối tác, worker xử lý hàng đợi, batch import, script vận hành hoặc một phiên bản ứng dụng cũ vẫn đang chạy trong lúc deploy. Nếu quy tắc chỉ nằm trong một đoạn code, mọi đường ghi khác phải nhớ triển khai đúng quy tắc đó. Một đường ghi bị bỏ sót có thể làm hỏng dữ liệu dùng chung.

Constraint ở database bảo vệ dữ liệu bất kể câu lệnh đến từ JDBC, ORM, công cụ SQL hay một dịch vụ khác, miễn là thao tác đi qua DBMS và không cố ý vô hiệu hóa cơ chế bảo vệ.

### 1.2. Kiểm tra ứng dụng vẫn cần thiết

Không nên hiểu rằng database có constraint thì ứng dụng không cần validation. Ứng dụng cần kiểm tra sớm để trả thông báo dễ hiểu, đánh dấu trường nhập liệu sai, không gửi request vô ích, áp dụng quy tắc phụ thuộc ngữ cảnh người dùng và hướng dẫn cách sửa dữ liệu.

Nhưng kiểm tra trước chỉ giúp cải thiện trải nghiệm. Constraint là hàng rào cuối cùng bảo vệ trạng thái đã lưu.

## 2. Phân biệt validation và integrity constraint

Hai lớp kiểm tra có điểm giao nhau nhưng không có cùng trách nhiệm.

| Khía cạnh | Validation ở ứng dụng | Constraint ở database |
| --- | --- | --- |
| Mục tiêu | Phản hồi sớm, dễ hiểu, kiểm tra quy tắc đầu vào/nghiệp vụ | Bảo vệ trạng thái dữ liệu được lưu |
| Phạm vi | Một request, người dùng, luồng nghiệp vụ | Mọi thao tác ghi vào các bảng được ràng buộc |
| Ngữ cảnh | Có thể biết người dùng, quyền, trạng thái workflow | Biết dữ liệu và quan hệ trong database |
| Đồng thời | Có thể gặp race condition nếu đọc rồi mới ghi | DBMS điều phối việc thực thi constraint khi ghi |
| Thông báo | Có thể diễn giải theo ngôn ngữ nghiệp vụ | Thường trả lỗi kỹ thuật/SQLSTATE |
| Bỏ qua | Một endpoint/job có thể quên gọi validation | Vẫn được áp dụng cho đường ghi bình thường |
| Ví dụ | Email có dấu @, ngày giao hàng không nằm trong quá khứ theo quy tắc màn hình | Email không trùng, quantity không âm, order phải tham chiếu customer tồn tại |

### 2.1. Kiểm tra trùng trước khi ghi

Ứng dụng có thể chạy:

```sql
SELECT customer_id
FROM customers
WHERE email = 'linh@example.com';
```

Nếu không có hàng, ứng dụng cho phép tiếp tục. Nhưng kết quả SELECT chỉ mô tả trạng thái tại thời điểm truy vấn. Một transaction khác có thể INSERT cùng email ngay sau đó.

Nếu quy tắc là email phải duy nhất, database phải có constraint UNIQUE. Ứng dụng vẫn có thể thực hiện SELECT để báo trước, nhưng cần sẵn sàng xử lý trường hợp INSERT bị từ chối do xung đột đồng thời.

### 2.2. Quy tắc nghiệp vụ và quy tắc toàn vẹn

Không phải mọi validation đều phải biến thành constraint. Ví dụ:

- “Tên hiển thị không được rỗng” có thể được bảo vệ bằng NOT NULL và CHECK phù hợp.
- “Mỗi email chỉ được gắn với một tài khoản” phù hợp với UNIQUE.
- “Đơn hàng phải thuộc một khách hàng có thật” phù hợp với FOREIGN KEY.
- “Người dùng hiện tại có quyền hủy đơn hay không” thường cần kiểm tra nghiệp vụ và quyền ở ứng dụng.
- “Có thể giảm giá tối đa bao nhiêu trong chiến dịch này” có thể cần logic ứng dụng, bảng cấu hình và transaction; một phần bất biến vẫn có thể được bảo vệ bằng CHECK hoặc thiết kế dữ liệu phù hợp.

Hãy xác định quy tắc nào là bất biến của dữ liệu và cần đúng với mọi client. Những bất biến đó nên được database bảo vệ khi có thể.

## 3. Các loại constraint cơ bản

| Constraint | Bảo đảm | Ví dụ |
| --- | --- | --- |
| PRIMARY KEY | Mỗi hàng có định danh duy nhất và không NULL | customer_id |
| UNIQUE | Giá trị hoặc tổ hợp giá trị không trùng theo quy tắc DBMS | email |
| FOREIGN KEY | Giá trị tham chiếu phải khớp khóa được tham chiếu hoặc NULL nếu cho phép | orders.customer_id |
| NOT NULL | Cột không được nhận NULL | full_name |
| CHECK | Biểu thức điều kiện của hàng phải không FALSE theo ngữ nghĩa DBMS | quantity > 0 |
| EXCLUSION | Cấm các hàng có giá trị xung đột theo toán tử/kiểu dữ liệu được hỗ trợ | Khoảng thời gian đặt phòng không chồng lấn trong PostgreSQL |

Constraint được khai báo trong schema và DBMS thực thi trong quá trình INSERT/UPDATE hoặc thao tác liên quan. Chúng có thể được tạo ngay khi định nghĩa bảng hoặc bổ sung sau khi dữ liệu hiện có đã được kiểm tra.

### 3.1. PRIMARY KEY

Khóa chính xác định duy nhất mỗi hàng. Một bảng có thể có khóa chính đơn hoặc khóa ghép.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id)
);
```

Trong PostgreSQL, PRIMARY KEY bảo đảm các cột khóa không NULL và duy nhất. DBMS tạo unique index hỗ trợ thực thi khóa chính.

### 3.2. UNIQUE

UNIQUE ngăn các hàng có cùng giá trị khóa duy nhất theo quy tắc của DBMS.

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
```

Với PostgreSQL, UNIQUE mặc định cho phép nhiều hàng có NULL trong cột khóa vì NULL không được xem là bằng nhau theo quy tắc mặc định của unique constraint. PostgreSQL có cú pháp `NULLS NOT DISTINCT` ở các phiên bản hỗ trợ nếu muốn coi các NULL là trùng nhau. DBMS khác có thể có quy tắc khác; cần kiểm tra tài liệu của hệ quản trị đang dùng.

Nếu quy tắc nghiệp vụ yêu cầu email luôn có giá trị, hãy kết hợp UNIQUE với NOT NULL. UNIQUE một mình không đồng nghĩa với “bắt buộc phải nhập”.

### 3.3. FOREIGN KEY

Foreign key bảo vệ quan hệ giữa các bảng:

```sql
CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Với constraint này, một order không thể tham chiếu tới customer không tồn tại. Nếu ứng dụng chỉ SELECT kiểm tra customer trước khi INSERT, customer vẫn có thể bị xóa giữa hai thao tác. Foreign key giúp DBMS xử lý xung đột đó theo chính sách tham chiếu đã khai báo.

### 3.4. NOT NULL

NOT NULL bảo đảm cột có giá trị:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_name TEXT NOT NULL,
    price NUMERIC(12, 2) NOT NULL
);
```

NOT NULL khác với CHECK đơn giản như `CHECK (price IS NOT NULL)` về ý nghĩa khai báo và khả năng tối ưu/metadata. Hãy dùng NOT NULL khi cột thực sự bắt buộc.

### 3.5. CHECK

CHECK bảo vệ điều kiện trên giá trị của hàng:

```sql
CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price CHECK (unit_price >= 0)
);
```

Một lỗi dễ gặp là nghĩ CHECK sẽ tự loại mọi giá trị NULL. Trong PostgreSQL, CHECK chỉ vi phạm khi biểu thức trả FALSE; nếu biểu thức trả NULL/UNKNOWN, hàng vẫn được chấp nhận. Vì vậy, `CHECK (quantity > 0)` không thay thế `NOT NULL`. Nếu quantity bắt buộc có giá trị, cần khai báo cả hai.

## 4. CHECK không thay thế được mọi quy tắc

CHECK phù hợp với điều kiện trên một hàng. Không nên dùng CHECK như một cách tổng quát để truy vấn hàng khác hoặc bảo vệ bất biến đa hàng.

Ví dụ, quy tắc “mỗi khách hàng chỉ có một đơn đang mở” liên quan nhiều hàng orders. Một CHECK trên từng hàng không thể bảo đảm quy tắc này bằng cách truy vấn các hàng khác một cách an toàn.

Tùy yêu cầu, có thể dùng UNIQUE constraint hoặc unique partial index, FOREIGN KEY, exclusion constraint, transaction với khóa phù hợp, cấu trúc dữ liệu biểu diễn bất biến, hoặc trigger được thiết kế cẩn thận khi constraint thông thường không đủ.

### 4.1. CHECK trên một hàng

Ví dụ ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc:

```sql
CREATE TABLE campaigns (
    campaign_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    starts_on DATE NOT NULL,
    ends_on DATE NOT NULL,
    CONSTRAINT ck_campaign_dates
        CHECK (starts_on <= ends_on)
);
```

Hai cột thuộc cùng một hàng nên CHECK diễn đạt được quy tắc này.

### 4.2. Không dùng CHECK để kiểm tra bảng khác

Không nên giả định CHECK có thể chứa một subquery để kiểm tra tổng số hàng hoặc trạng thái của bảng khác. PostgreSQL không hỗ trợ subquery trong CHECK; ngay cả trigger tự viết để kiểm tra nhiều hàng cũng cần xử lý đồng thời cẩn thận. Nếu hai transaction cùng đọc tổng rồi ghi, chúng vẫn có thể cùng vượt qua kiểm tra.

Hãy chọn cơ chế bảo vệ có ngữ nghĩa đồng thời rõ ràng, chẳng hạn UNIQUE, khóa hàng cha, transaction SERIALIZABLE hoặc thiết kế khác phù hợp với bất biến.

## 5. Race condition: lỗi TOCTOU trong kiểm tra ứng dụng

**TOCTOU (Time Of Check to Time Of Use)** là tình huống trạng thái thay đổi giữa lúc kiểm tra và lúc sử dụng. Đây là nguyên nhân phổ biến khiến validation trước khi ghi không đủ.

### 5.1. Tình huống hai request cùng đăng ký email

Giả sử bảng customers chưa có UNIQUE(email):

```text
T0: Request A kiểm tra email -> chưa có
T1: Request B kiểm tra email -> chưa có
T2: Request A INSERT -> thành công
T3: Request B INSERT -> thành công
T4: Database có hai hàng cùng email
```

Mỗi request làm đúng đoạn kiểm tra của nó. Lỗi nằm ở giả định rằng kết quả kiểm tra vẫn còn đúng tại thời điểm ghi.

### 5.2. Đặt UNIQUE tại database

```sql
ALTER TABLE customers
ADD CONSTRAINT uq_customers_email UNIQUE (email);
```

Sau khi có constraint, một trong hai thao tác ghi xung đột sẽ thất bại. DBMS điều phối việc kiểm tra unique index/constraint để không cho hai hàng cùng thỏa một khóa duy nhất.

Ứng dụng cần bắt lỗi và chuyển thành phản hồi như “Email đã được sử dụng”. Nếu muốn tránh truy vấn kiểm tra trước, có thể thử INSERT trực tiếp và xử lý unique violation; cách nào tốt hơn phụ thuộc trải nghiệm và workload.

### 5.3. Không phải mọi race condition đều giải quyết bằng UNIQUE

Ví dụ giới hạn số ghế còn lại của một sự kiện là 10. Nhiều request cùng đọc số ghế còn 1 rồi cùng đặt chỗ có thể khiến vượt giới hạn nếu chỉ kiểm tra ở ứng dụng.

Có thể bảo vệ bằng cập nhật nguyên tử:

```sql
UPDATE events
SET remaining_seats = remaining_seats - 1
WHERE event_id = 42
  AND remaining_seats > 0;
```

Ứng dụng kiểm tra số hàng bị cập nhật. Nếu là 1 thì giữ được một chỗ; nếu là 0 thì sự kiện không còn chỗ hoặc không tồn tại. Cột có thể có thêm CHECK bảo đảm remaining_seats không âm.

```sql
ALTER TABLE events
ADD CONSTRAINT ck_events_remaining_seats
CHECK (remaining_seats >= 0);
```

Ở đây, điều kiện trong UPDATE và row-level locking của DBMS phối hợp để thao tác giảm số ghế là nguyên tử. CHECK là lớp bảo vệ bổ sung nếu có một đường ghi khác cố đặt số âm.

## 6. Ví dụ thiết kế schema với nhiều constraint

Một schema đơn giản cho khách hàng, sản phẩm và đơn hàng:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    full_name   TEXT NOT NULL,
    email       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'active',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT ck_customers_status
        CHECK (status IN ('active', 'suspended', 'closed'))
);

CREATE TABLE products (
    product_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    product_name TEXT NOT NULL,
    price        NUMERIC(12, 2) NOT NULL,
    active       BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT ck_products_price CHECK (price >= 0)
);

CREATE TABLE orders (
    order_id    BIGINT GENERATED ALWAYS AS IDENTITY,
    customer_id BIGINT NOT NULL,
    order_status TEXT NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),
    CONSTRAINT ck_orders_status
        CHECK (order_status IN ('pending', 'paid', 'cancelled', 'shipped'))
);

CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_id      BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    quantity      INTEGER NOT NULL,
    unit_price    NUMERIC(12, 2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products(product_id),
    CONSTRAINT uq_order_items_product UNIQUE (order_id, product_id),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_unit_price CHECK (unit_price >= 0)
);
```

Các constraint bảo vệ những bất biến nền tảng:

- Mỗi customer, product, order và order item có khóa chính.
- Email customer không trùng và không NULL.
- Trạng thái chỉ nhận các giá trị đã định nghĩa.
- Giá và số lượng tuân thủ miền giá trị.
- Order phải tham chiếu customer có thật.
- Order item phải tham chiếu order và product có thật.
- Một sản phẩm chỉ xuất hiện một lần trong mỗi order theo mô hình dữ liệu đang chọn.

Schema này vẫn cần validation ứng dụng cho quy tắc như khách hàng có được phép đặt hàng hay không, sản phẩm có đang mở bán, giá áp dụng theo chương trình nào và người dùng có quyền tạo order không. Constraint không thay thế toàn bộ nghiệp vụ.

## 7. Foreign key và hành vi khi xóa/cập nhật

Foreign key cần xác định điều gì xảy ra khi hàng được tham chiếu bị xóa hoặc khóa được cập nhật.

| Hành vi | Ý nghĩa |
| --- | --- |
| NO ACTION | Không cho thao tác tạo vi phạm; thời điểm kiểm tra phụ thuộc tính deferrable |
| RESTRICT | Từ chối thao tác nếu còn hàng tham chiếu theo quy tắc DBMS |
| CASCADE | Lan truyền xóa/cập nhật khóa tới hàng tham chiếu |
| SET NULL | Đặt cột khóa ngoại thành NULL nếu thao tác được phép |
| SET DEFAULT | Đặt giá trị mặc định cho cột khóa ngoại; giá trị đó vẫn phải thỏa quan hệ |

Ví dụ, không muốn xóa customer khi vẫn còn order:

```sql
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
ON DELETE RESTRICT
```

Nếu dùng ON DELETE CASCADE, xóa customer có thể kéo theo xóa order và các dữ liệu phụ thuộc nếu chuỗi cascade được định nghĩa như vậy. Đây là quyết định nghiệp vụ quan trọng, không nên chọn CASCADE chỉ để câu lệnh DELETE chạy dễ hơn.

### 7.1. Xóa mềm và foreign key

Nhiều hệ thống dùng soft delete: đặt deleted_at hoặc status thay vì xóa hàng. Foreign key vẫn tham chiếu hàng đó vì hàng vẫn tồn tại. Ứng dụng phải xác định có cho tạo order mới với customer đã đóng hay không; quy tắc này có thể cần logic service hoặc thiết kế trạng thái riêng.

Không nên xóa vật lý một hàng cha rồi mong ứng dụng tự phát hiện và sửa mọi hàng con. Foreign key giúp ngăn orphan rows hoặc áp dụng hành vi đã được chọn rõ ràng.

## 8. UNIQUE, khóa ghép và unique partial index

Quy tắc duy nhất có thể áp dụng trên một cột hoặc tổ hợp cột.

### 8.1. UNIQUE trên nhiều cột

Ví dụ mỗi khách hàng chỉ có một dòng cho mỗi sản phẩm trong một đơn hàng:

```sql
ALTER TABLE order_items
ADD CONSTRAINT uq_order_items_order_product
UNIQUE (order_id, product_id);
```

Nếu ứng dụng kiểm tra “đã có dòng sản phẩm này trong đơn chưa?” rồi mới INSERT, hai request đồng thời vẫn có thể tạo hai dòng trùng. UNIQUE ghép bảo vệ quy tắc này.

### 8.2. Unique partial index

PostgreSQL hỗ trợ partial index. Ví dụ mỗi customer chỉ có một order đang mở theo định nghĩa status:

```sql
CREATE UNIQUE INDEX uq_one_open_order_per_customer
ON orders (customer_id)
WHERE order_status = 'pending';
```

Index chỉ áp dụng với hàng thỏa predicate. Cần định nghĩa chính xác “đang mở”: nếu pending, paid và processing đều được coi là mở, predicate phải bao gồm toàn bộ trạng thái đó. Khi trạng thái thay đổi, index tự kiểm tra việc chuyển vào/ra tập hàng được lập chỉ mục.

Đây là tính năng đặc thù của một số DBMS; không nên giả định mọi hệ quản trị hỗ trợ cùng cú pháp hoặc semantics.

## 9. NULL và những hiểu nhầm phổ biến

NULL biểu diễn giá trị chưa biết/không có theo mô hình dữ liệu, không giống chuỗi rỗng hoặc số 0. Ngữ nghĩa NULL ảnh hưởng tới UNIQUE, CHECK và truy vấn.

### 9.1. CHECK có thể chấp nhận NULL

Trong PostgreSQL, CHECK chỉ từ chối hàng khi biểu thức trả FALSE. Nếu biểu thức trả NULL, constraint được xem là thỏa.

Ví dụ:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity >= 0)
);
```

Một hàng có quantity = NULL vẫn có thể được chấp nhận. Nếu quantity bắt buộc, cần:

```sql
quantity INTEGER NOT NULL CHECK (quantity >= 0)
```

### 9.2. UNIQUE và NULL

Trong PostgreSQL, UNIQUE mặc định cho phép nhiều NULL trong một cột vì các NULL không được coi là bằng nhau trong kiểm tra duy nhất thông thường. Nếu yêu cầu chỉ có tối đa một hàng không cung cấp giá trị, có thể cân nhắc NOT NULL hoặc cú pháp NULLS NOT DISTINCT ở phiên bản hỗ trợ.

Không nên dựa vào giả định của một DBMS khi chuyển schema sang DBMS khác. Hãy kiểm tra tài liệu về NULL và unique semantics.

### 9.3. So sánh NULL trong truy vấn

Dùng `IS NULL` hoặc `IS NOT NULL`, không dùng `= NULL`:

```sql
SELECT customer_id
FROM customers
WHERE phone_number IS NULL;
```

Một ứng dụng cần phân biệt rõ “không biết”, “chưa nhập”, “không áp dụng” và “chuỗi rỗng”. Thiết kế NULL không rõ ràng dễ tạo ra điều kiện CHECK/UNIQUE khó hiểu.

## 10. Transaction và constraint

Constraint được DBMS kiểm tra trong quá trình thực thi thao tác ghi. Nếu một câu lệnh vi phạm constraint, câu lệnh đó thất bại; trong transaction tường minh, transaction có thể chuyển sang trạng thái lỗi và cần rollback hoặc xử lý theo cơ chế DBMS.

### 10.1. Nhiều thao tác cùng một transaction

Ví dụ tạo order và các dòng order item:

```sql
BEGIN;

INSERT INTO orders (customer_id)
VALUES (1001)
RETURNING order_id;

-- Dùng order_id trả về để INSERT các dòng order_items.

COMMIT;
```

Nếu một order item tham chiếu product không tồn tại hoặc quantity không hợp lệ, foreign key/CHECK từ chối thao tác. Ứng dụng cần rollback transaction để không giữ lại order thiếu các dòng bắt buộc.

### 10.2. Constraint không tự tạo transaction nghiệp vụ hoàn chỉnh

Constraint bảo vệ từng bất biến được khai báo. Chúng không tự hiểu toàn bộ quy trình nghiệp vụ. Ví dụ, database có thể bảo đảm order tham chiếu customer tồn tại nhưng không tự biết người dùng hiện tại có quyền đặt hàng thay customer đó hay không.

Transaction gom các thao tác liên quan. Constraint xác nhận các trạng thái được phép. Hai cơ chế cần được thiết kế cùng nhau.

### 10.3. Deferrable constraint

Một số DBMS, trong đó có PostgreSQL, hỗ trợ constraint có thể trì hoãn kiểm tra đến cuối transaction:

```sql
ALTER TABLE order_items
ADD CONSTRAINT fk_order_items_order
FOREIGN KEY (order_id)
REFERENCES orders(order_id)
DEFERRABLE INITIALLY DEFERRED;
```

Điều này hữu ích cho một số thao tác cập nhật nhiều bước mà trạng thái trung gian tạm thời vi phạm quan hệ nhưng trạng thái cuối transaction hợp lệ. Không phải constraint nào cũng có thể deferrable; cú pháp và loại hỗ trợ tùy DBMS.

Không dùng deferred constraint để che giấu dữ liệu sai. Trạng thái cuối cùng vẫn phải thỏa quy tắc khi transaction commit.

## 11. Xử lý lỗi constraint trong ứng dụng

Khi database từ chối ghi, ứng dụng cần phân biệt lỗi dữ liệu, xung đột đồng thời và lỗi hệ thống.

Với PostgreSQL, một số SQLSTATE thường gặp:

| SQLSTATE | Ý nghĩa |
| --- | --- |
| 23502 | NOT NULL violation |
| 23503 | FOREIGN KEY violation |
| 23505 | UNIQUE violation |
| 23514 | CHECK violation |
| 23P01 | Exclusion constraint violation |

Ứng dụng Java có thể đọc SQLSTATE từ SQLException hoặc exception do ORM bọc lại. Ví dụ:

```java
try {
    repository.insertCustomer(email);
} catch (SQLException error) {
    String state = error.getSQLState();

    if ("23505".equals(state)) {
        throw new EmailAlreadyRegisteredException();
    }

    throw error;
}
```

Đoạn code minh họa ý tưởng phân loại lỗi. Trong ứng dụng thực tế, repository/framework có thể bọc SQLException trong DataAccessException hoặc persistence exception; cần lấy nguyên nhân gốc và constraint name theo API của framework/driver.

### 11.1. Không trả nguyên văn lỗi database cho người dùng

Thông báo database có thể chứa tên bảng, cột, schema hoặc chi tiết triển khai. Hãy chuyển lỗi đã biết thành thông báo nghiệp vụ phù hợp, còn chi tiết kỹ thuật được ghi log có kiểm soát.

Ví dụ:

- UNIQUE email → “Email đã được sử dụng”.
- FOREIGN KEY → “Không thể lưu vì bản ghi liên quan không còn tồn tại”.
- CHECK quantity → “Số lượng phải lớn hơn 0”.
- NOT NULL → “Thiếu trường bắt buộc”.

Không nên ánh xạ mọi lỗi SQLSTATE class 23 thành “dữ liệu không hợp lệ” mà không phân biệt nguyên nhân. Một số lỗi có thể cho thấy bug hoặc đường ghi không đúng.

### 11.2. Xung đột không phải lúc nào cũng là lỗi cần retry

Unique violation thường không tự hết khi retry cùng dữ liệu. Serialization failure hoặc deadlock có thể cần retry toàn transaction nếu thao tác có thể lặp an toàn. Hãy phân loại lỗi theo SQLSTATE và semantics DBMS; không retry mù quáng mọi constraint violation.

## 12. Constraint trong ORM không thay thế constraint trong database

ORM có annotation giúp mô tả mapping và một số quy tắc. Nhưng cần phân biệt metadata của ORM với constraint thực sự tồn tại trong schema database.

Ví dụ:

```java
@Entity
@Table(
    name = "customers",
    uniqueConstraints = {
        @UniqueConstraint(
            name = "uq_customers_email",
            columnNames = "email"
        )
    }
)
public class Customer {
    @Id
    private Long id;

    @Column(nullable = false)
    private String email;
}
```

Các annotation có thể được provider sử dụng khi tạo schema hoặc kiểm tra mapping. Nếu production schema được quản lý bằng migration, cần xác nhận migration đã thực sự tạo UNIQUE và NOT NULL trong database. Chỉ khai báo annotation trong source code không chứng minh constraint đã tồn tại ở môi trường đang chạy.

### 12.1. Schema generation và migration

Có hai cách thường gặp:

- ORM tự tạo/cập nhật schema từ mapping, thường phù hợp môi trường học tập hoặc thử nghiệm có kiểm soát.
- Migration versioned như Flyway/Liquibase hoặc công cụ tương tự quản lý thay đổi schema theo phiên bản.

Trong production, migration rõ ràng giúp review, kiểm soát thứ tự và tái tạo schema nhất quán. Sau khi triển khai, nên xác minh constraint có trong catalog của DBMS và kiểm tra trạng thái migration.

### 12.2. Annotation validation không đồng nghĩa DB constraint

Một số framework có Bean Validation như `@NotNull`, `@Size`, `@Email`. Chúng thường kiểm tra object ở tầng ứng dụng. `@Column(nullable = false)` là metadata mapping có thể ảnh hưởng schema generation, nhưng nếu schema hiện tại không có NOT NULL thì DBMS không tự bảo vệ chỉ vì annotation tồn tại trong code.

Cần hiểu annotation nào chạy ở runtime validation, annotation nào mô tả mapping và migration nào thực sự thay đổi database.

## 13. Bổ sung constraint vào database đang có dữ liệu

Thêm constraint vào bảng lớn đang chạy có thể thất bại vì dữ liệu cũ vi phạm, hoặc làm phát sinh lock và ảnh hưởng workload.

### 13.1. Kiểm tra dữ liệu trước

Trước khi thêm UNIQUE:

```sql
SELECT email, COUNT(*)
FROM customers
GROUP BY email
HAVING COUNT(*) > 1;
```

Trước khi thêm NOT NULL:

```sql
SELECT COUNT(*)
FROM customers
WHERE email IS NULL;
```

Trước khi thêm CHECK:

```sql
SELECT COUNT(*)
FROM order_items
WHERE quantity <= 0 OR quantity IS NULL;
```

Trước khi thêm FOREIGN KEY:

```sql
SELECT oi.order_id
FROM order_items oi
LEFT JOIN orders o ON o.order_id = oi.order_id
WHERE o.order_id IS NULL;
```

Các truy vấn cần điều chỉnh theo schema và chính sách NULL thực tế. Nếu tìm thấy vi phạm, phải xác định cách sửa hoặc loại bỏ dữ liệu theo quyết định nghiệp vụ; không tự động xóa bản ghi chỉ để migration chạy.

### 13.2. Quy trình triển khai an toàn

1. Xác định constraint và tác động tới dữ liệu hiện có.
2. Thống kê hàng vi phạm và thống nhất cách xử lý.
3. Triển khai validation ứng dụng để giảm phát sinh dữ liệu sai mới.
4. Làm sạch/backfill dữ liệu theo batch có kiểm soát.
5. Tạo constraint hoặc index theo cách phù hợp với DBMS.
6. Xác minh constraint được bật và dữ liệu hợp lệ.
7. Theo dõi lỗi ghi, lock, latency và log sau triển khai.

Bước 3 không thay thế bước 5. Nó giúp giảm số lỗi trong giai đoạn chuyển tiếp; DBMS vẫn cần constraint để bảo vệ sau cùng.

### 13.3. PostgreSQL NOT VALID và VALIDATE CONSTRAINT

PostgreSQL hỗ trợ một số constraint như CHECK và FOREIGN KEY được thêm bằng `NOT VALID` để tránh quét xác minh toàn bộ dữ liệu cũ ngay trong bước thêm. Constraint vẫn được áp dụng cho các thay đổi mới theo hành vi của PostgreSQL; sau khi làm sạch dữ liệu cũ, dùng `VALIDATE CONSTRAINT` để xác minh toàn bộ.

Ví dụ:

```sql
ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer
FOREIGN KEY (customer_id)
REFERENCES customers(customer_id)
NOT VALID;

ALTER TABLE orders
VALIDATE CONSTRAINT fk_orders_customer;
```

Khả năng này có giới hạn theo loại constraint và phiên bản PostgreSQL. UNIQUE/PRIMARY KEY thường cần quy trình index riêng, chẳng hạn tạo unique index concurrently rồi gắn constraint theo cú pháp được hỗ trợ. Phải kiểm tra lock level và tài liệu phiên bản trước khi triển khai trên bảng lớn.

## 14. Anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Hướng sửa |
| --- | --- | --- |
| SELECT kiểm tra trùng rồi INSERT, không có UNIQUE | Race condition tạo dữ liệu trùng | UNIQUE ở DBMS, ứng dụng xử lý conflict |
| Chỉ validate trong một API | Batch/job hoặc service khác có thể bỏ qua | Constraint bảo vệ bất biến dùng chung |
| Dùng CHECK thay NOT NULL | CHECK có thể chấp nhận UNKNOWN/NULL | Khai báo NOT NULL riêng |
| Dùng application code để bảo đảm foreign key | Hàng cha có thể bị xóa giữa lúc kiểm tra và ghi | FOREIGN KEY |
| Dựa vào ORM annotation nhưng không migration | Schema production có thể không có constraint | Migration và xác minh catalog |
| Bắt mọi lỗi constraint rồi bỏ qua | Che giấu bug và dữ liệu không được ghi | Phân loại lỗi, chỉ xử lý conflict dự kiến |
| Dùng CASCADE không cân nhắc | Xóa một hàng có thể kéo theo dữ liệu quan trọng | Chọn hành vi FK theo nghiệp vụ |
| Dùng trigger kiểm tra nhiều hàng mà không khóa | Trigger cũng có thể gặp race condition | Dùng constraint/locking/isolation phù hợp |
| Bỏ constraint để import nhanh rồi quên bật lại | Dữ liệu sai tồn tại lâu dài | Quy trình disable/re-enable có kiểm soát và validation |
| Chỉ sửa lỗi ở frontend | API và các đường ghi khác vẫn có thể gửi dữ liệu sai | Validation nhiều lớp và DB constraint |

## 15. Những gì nên kiểm tra ở ứng dụng và những gì nên ràng buộc ở database?

| Quy tắc | Ứng dụng | Database |
| --- | --- | --- |
| Trường nhập liệu bắt buộc trên form | Kiểm tra để phản hồi sớm | NOT NULL nếu dữ liệu lưu bắt buộc |
| Email đúng định dạng | Kiểm tra và chuẩn hóa | UNIQUE + NOT NULL nếu email phải duy nhất và luôn có |
| ID tham chiếu tồn tại | Có thể kiểm tra để báo trước | FOREIGN KEY |
| Số lượng phải dương | Kiểm tra đầu vào | NOT NULL + CHECK |
| Trạng thái thuộc tập giá trị hợp lệ | Kiểm tra workflow | CHECK hoặc lookup/FK tùy mô hình |
| Người dùng có quyền sửa hàng | Authorization | Quyền DB bổ sung khi cần, nhưng không thay authorization nghiệp vụ |
| Tổng ngân sách không vượt hạn mức | Kiểm tra và điều phối nghiệp vụ | Transaction/locking hoặc mô hình dữ liệu phù hợp để bảo vệ bất biến |
| Một email chỉ có một tài khoản | Có thể kiểm tra trước | UNIQUE |
| Mã ngoài hệ thống không trùng | Kiểm tra sớm | UNIQUE trên khóa nghiệp vụ |
| Thời điểm kết thúc sau thời điểm bắt đầu | Kiểm tra đầu vào | CHECK trên cùng hàng |

Một nguyên tắc hữu ích: nếu quy tắc phải đúng bất kể ai ghi vào database, hãy tìm cách bảo vệ nó ở DBMS. Nếu quy tắc phụ thuộc vào ngữ cảnh request hoặc quyền người dùng, ứng dụng vẫn cần kiểm tra. Nhiều quy tắc cần cả hai lớp.

## 16. Kiểm thử constraint

Constraint cần được kiểm thử như một phần của schema và đường ghi dữ liệu.

### 16.1. Kiểm thử dương

Xác nhận dữ liệu hợp lệ được chấp nhận: tạo customer với email mới, tạo order tham chiếu customer tồn tại, tạo order item với quantity dương, cập nhật status sang giá trị được phép và xóa hàng cha theo hành vi FK đã thiết kế.

### 16.2. Kiểm thử âm

Xác nhận DBMS từ chối dữ liệu không hợp lệ: INSERT email trùng, INSERT cột NOT NULL với NULL, INSERT quantity bằng 0 hoặc âm, INSERT order tham chiếu customer không tồn tại, UPDATE status sang giá trị ngoài tập cho phép và DELETE hàng cha đang được tham chiếu khi dùng RESTRICT.

### 16.3. Kiểm thử đồng thời

Một bài test concurrency có thể mở hai connection và đồng thời cố ghi cùng một email hoặc cùng khóa ghép. Kết quả mong đợi là chỉ một thao tác thành công nếu constraint yêu cầu duy nhất; thao tác còn lại nhận conflict có thể xử lý được.

Không chỉ mock repository. Hãy chạy integration test trên cùng DBMS/version hoặc môi trường tương thích để kiểm tra đúng semantics constraint, NULL, locking và SQLSTATE.

### 16.4. Kiểm thử migration

- Tạo schema từ đầu và áp dụng toàn bộ migration.
- Nâng cấp schema cũ có dữ liệu thực tế hoặc dữ liệu mô phỏng đủ tình huống.
- Xác minh constraint tồn tại, được validate và không bị bỏ sót.
- Kiểm tra thời gian, lock và ảnh hưởng truy vấn.
- Xác nhận rollback/forward-fix theo chiến lược migration của dự án.

## 17. Bài tập thực hành kèm đáp án

### Bài 1 — Vì sao SELECT trước INSERT chưa đủ?

Hai request cùng kiểm tra email chưa tồn tại và sau đó cùng INSERT. Nếu chỉ có validation ứng dụng, điều gì có thể xảy ra?

**Đáp án:** Cả hai có thể cùng vượt qua kiểm tra rồi ghi hai hàng trùng. UNIQUE constraint ở database ngăn trạng thái trùng.

### Bài 2 — Chọn constraint cho email

Email phải có giá trị và không được trùng. Cần constraint nào?

**Đáp án:** NOT NULL và UNIQUE. UNIQUE đơn lẻ có thể cho phép nhiều NULL tùy DBMS.

### Bài 3 — CHECK có ngăn NULL không?

Cột quantity có CHECK(quantity > 0), không khai báo NOT NULL. Có thể lưu NULL không?

**Đáp án:** Có thể trong PostgreSQL vì CHECK không từ chối biểu thức UNKNOWN/NULL. Cần thêm NOT NULL.

### Bài 4 — Chọn FOREIGN KEY

Bảng orders có customer_id. Làm sao bảo đảm customer được tham chiếu tồn tại?

**Đáp án:** Khai báo FOREIGN KEY từ orders.customer_id tới khóa của customers. Ứng dụng có thể kiểm tra trước để phản hồi sớm.

### Bài 5 — Chọn UNIQUE ghép

Mỗi sản phẩm chỉ được xuất hiện một lần trong một đơn hàng. Nên ràng buộc thế nào?

**Đáp án:** UNIQUE(order_id, product_id) trên order_items.

### Bài 6 — Quy tắc trên một hàng

starts_at phải trước ends_at. Dùng cơ chế nào?

**Đáp án:** CHECK(starts_at < ends_at) cùng NOT NULL nếu hai thời điểm bắt buộc có giá trị.

### Bài 7 — Quy tắc nhiều hàng

Mỗi customer chỉ được có tối đa một order pending. CHECK trên từng hàng có đủ không?

**Đáp án:** Không. Với PostgreSQL có thể dùng unique partial index trên customer_id với predicate order_status = 'pending', hoặc cơ chế khác phù hợp DBMS.

### Bài 8 — Xóa hàng cha

Một customer có order tham chiếu. Nếu không muốn xóa customer khi còn order, dùng hành vi FK nào?

**Đáp án:** RESTRICT hoặc NO ACTION theo semantics và thời điểm kiểm tra mong muốn.

### Bài 9 — CASCADE có luôn tốt?

Nếu xóa customer thì ON DELETE CASCADE xóa luôn orders và payments. Có nên bật mặc định không?

**Đáp án:** Không. Cần đánh giá yêu cầu lưu lịch sử, kế toán và quan hệ nghiệp vụ. Cascade có thể xóa dữ liệu quan trọng ngoài ý muốn.

### Bài 10 — Lỗi constraint trong PostgreSQL

SQLSTATE 23505 biểu thị điều gì?

**Đáp án:** Unique violation. Ứng dụng có thể chuyển thành thông báo nghiệp vụ như mã/email đã tồn tại.

### Bài 11 — ORM annotation

Entity có @Column(nullable = false), nhưng database hiện tại không có NOT NULL. DBMS có tự từ chối NULL không?

**Đáp án:** Không. Annotation không tự thay đổi schema production nếu migration/schema generation chưa tạo constraint thực tế.

### Bài 12 — Kiểm tra dữ liệu trước migration

Trước khi thêm UNIQUE(email), cần truy vấn nào để tìm dữ liệu trùng?

**Đáp án:**

```sql
SELECT email, COUNT(*)
FROM customers
GROUP BY email
HAVING COUNT(*) > 1;
```

### Bài 13 — Cập nhật số ghế

Hai request cùng đặt chỗ cuối. Tại sao UPDATE có điều kiện remaining_seats > 0 tốt hơn SELECT rồi UPDATE?

**Đáp án:** Điều kiện và cập nhật được thực hiện nguyên tử trên hàng bởi DBMS; ứng dụng kiểm tra row count để biết có giữ được chỗ hay không. CHECK không âm bảo vệ bổ sung.

### Bài 14 — Có nên bỏ constraint để import?

Một batch import gặp lỗi foreign key. Có nên xóa constraint để import chạy nhanh rồi để đó không?

**Đáp án:** Không. Cần xác định thứ tự import, dữ liệu tham chiếu thiếu và cách xử lý. Nếu có quy trình tạm vô hiệu hóa constraint được DBMS hỗ trợ, phải có kiểm soát, xác minh và bật/validate lại trước khi hoàn tất.

### Bài 15 — Kiểm thử đủ chưa?

Unit test mock repository đều pass. Có thể kết luận UNIQUE và FK hoạt động trong database không?

**Đáp án:** Chưa. Cần integration test trên DBMS để thực thi INSERT/UPDATE/DELETE vi phạm constraint và kiểm thử concurrency/migration.

## 18. Checklist thiết kế và review

Khi review một schema hoặc API ghi dữ liệu, hãy hỏi:

- [ ] Bất biến nào phải đúng với mọi client ghi vào database?
- [ ] Khóa chính đã được khai báo chưa?
- [ ] Các khóa nghiệp vụ cần duy nhất đã có UNIQUE chưa?
- [ ] Cột bắt buộc đã có NOT NULL chưa?
- [ ] Miền giá trị quan trọng đã có CHECK hoặc kiểu dữ liệu phù hợp chưa?
- [ ] Quan hệ giữa bảng đã có FOREIGN KEY chưa?
- [ ] Hành vi ON DELETE/ON UPDATE có phù hợp nghiệp vụ không?
- [ ] UNIQUE/NULL semantics đã được xác nhận theo DBMS?
- [ ] Quy tắc nhiều hàng có cần unique partial index, exclusion constraint, locking hoặc isolation không?
- [ ] Validation ứng dụng có trả lỗi sớm và dễ hiểu không?
- [ ] Ứng dụng có xử lý SQLSTATE/constraint violation dự kiến không?
- [ ] ORM annotation đã được phản ánh thành migration thực tế chưa?
- [ ] Migration đã kiểm tra và làm sạch dữ liệu cũ chưa?
- [ ] Constraint sau migration đã được xác minh và validate chưa?
- [ ] Có integration test âm, dương và concurrency test không?
- [ ] Không có đường ghi batch/job/service nào bỏ qua bất biến chung?
- [ ] Có log đủ để điều tra mà không lộ dữ liệu nhạy cảm không?

## 19. Tổng kết

Chỉ dựa vào kiểm tra ở ứng dụng là một lỗi thiết kế vì kiểm tra và ghi dữ liệu có thể bị tách rời bởi concurrency, nhiều client và những đường ghi khác nhau.

1. **Validation ứng dụng cải thiện trải nghiệm.** Nó giúp phát hiện dữ liệu sai sớm và đưa thông báo thân thiện.
2. **Constraint database bảo vệ bất biến chung.** PRIMARY KEY, UNIQUE, FOREIGN KEY, NOT NULL và CHECK ngăn trạng thái sai đi vào nơi lưu trữ.
3. **Race condition làm hỏng giả định kiểm tra trước rồi ghi sau.** UNIQUE, cập nhật nguyên tử, khóa và transaction giải quyết các trường hợp tương ứng.
4. **NULL và hành vi constraint cần hiểu đúng theo DBMS.** CHECK có thể chấp nhận UNKNOWN; UNIQUE và NULL có khác biệt giữa hệ quản trị.
5. **ORM annotation không chứng minh constraint tồn tại trong production.** Migration và kiểm tra schema thực tế mới xác nhận database được bảo vệ.
6. **Lỗi constraint phải được xử lý có chủ đích.** Phân loại SQLSTATE, chuyển lỗi dự kiến thành thông báo nghiệp vụ và không retry mù quáng.
7. **Kiểm thử phải chạy trên DBMS.** Kiểm thử dương, âm, đồng thời và migration chứng minh ràng buộc thực sự hoạt động.

Hãy dùng ứng dụng để kiểm tra sớm và giải thích lỗi, đồng thời đặt các bất biến dữ liệu quan trọng tại database. Khi mọi đường ghi đều đi qua cùng một lớp bảo vệ, dữ liệu đáng tin cậy hơn và ứng dụng ít phải tự xử lý các trạng thái không nhất quán.
