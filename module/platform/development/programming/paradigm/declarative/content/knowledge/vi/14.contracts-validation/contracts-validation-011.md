# Đảm bảo các điều kiện quan trọng vẫn đúng ở ranh giới lưu trữ

Một ứng dụng có thể kiểm tra dữ liệu rất kỹ trước khi ghi vào cơ sở dữ liệu, nhưng điều đó chưa đủ để bảo đảm dữ liệu luôn hợp lệ. Nhiều request có thể chạy đồng thời; dữ liệu có thể được ghi bởi một job nền, một dịch vụ khác, một công cụ quản trị hoặc một lần import. Một kiểm tra trong bộ nhớ chỉ phản ánh trạng thái mà tiến trình nhìn thấy tại thời điểm kiểm tra. Khi dữ liệu được ghi, trạng thái có thể đã thay đổi.

Vì vậy, những điều kiện quan trọng của miền dữ liệu cần được bảo vệ tại **ranh giới lưu trữ** (*persistence boundary*). Cơ sở dữ liệu là nơi cuối cùng có thể áp dụng các quy tắc chung cho mọi đường ghi cùng truy cập một tập dữ liệu. Các cơ chế như `NOT NULL`, `CHECK`, `UNIQUE`, khóa chính, khóa ngoại, transaction, khóa đồng thời và chỉ mục có điều kiện giúp duy trì bất biến ngay cả khi nhiều thành phần cùng ghi.

Trong lập trình khai báo, ta mô tả điều gì phải đúng đối với dữ liệu đã lưu. DBMS kiểm tra các điều kiện đó khi thực hiện thao tác ghi hoặc commit transaction. Ứng dụng vẫn cần validation sớm để trả thông báo dễ hiểu, nhưng tính hợp lệ cuối cùng phải được bảo vệ ở nơi dữ liệu thực sự được lưu.

## 1. Vì sao validation trong ứng dụng chưa đủ?

Giả sử một hệ thống đặt chỗ cần bảo đảm một ghế chỉ có một booking đang hoạt động. Cách triển khai đơn giản thường làm hai bước:

1. Truy vấn xem ghế đã có booking hay chưa.
2. Nếu chưa có, tạo booking mới.

Với một request đơn lẻ, cách này có vẻ đúng. Nhưng hai request có thể chạy đồng thời:

```text
Request A: SELECT -> chưa có booking
Request B: SELECT -> chưa có booking
Request A: INSERT booking
Request B: INSERT booking
```

Nếu không có ràng buộc tại database, cả hai request có thể cùng ghi thành công. Kết quả là một ghế có hai booking dù mỗi request đều đã kiểm tra trước khi ghi.

Đây là race condition kiểu *time-of-check to time-of-use* (TOCTOU): điều kiện đúng lúc kiểm tra nhưng không còn đúng lúc sử dụng. Các nguyên nhân khác khiến validation ứng dụng không đủ gồm:

- Nhiều instance của cùng dịch vụ chạy đồng thời.
- Một API khác hoặc job nền ghi cùng bảng.
- Dữ liệu được import hoặc sửa bằng công cụ quản trị.
- Một request dùng cache hoặc bản đọc đã cũ.
- Một transaction khác thay đổi dữ liệu giữa lúc đọc và lúc ghi.

Nếu bất biến phải đúng với mọi dữ liệu đã commit, cần có cơ chế lưu trữ bảo vệ nó. Validation ở ứng dụng giúp phát hiện sớm và cải thiện trải nghiệm; constraint và transaction ở database bảo vệ tính đúng đắn trước cạnh tranh và nhiều đường ghi.

## 2. Chọn nơi bảo vệ từng loại điều kiện

Không phải mọi quy tắc đều có thể hoặc nên đặt hoàn toàn trong database. Cần chọn đúng lớp chịu trách nhiệm:

| Loại điều kiện | Nơi thường phù hợp | Ví dụ |
|---|---|---|
| Cấu trúc và miền giá trị của một cột | Database constraint và application validation | `quantity > 0`, `email NOT NULL` |
| Định danh duy nhất | Primary key hoặc unique constraint/index | Một mã hóa đơn không trùng trong tenant |
| Quan hệ tham chiếu | Foreign key | Dòng đơn hàng phải thuộc một đơn hàng tồn tại |
| Quan hệ giữa nhiều hàng | Unique/exclusion constraint, transaction, khóa hoặc mô hình dữ liệu phù hợp | Một ghế chỉ có một booking đang hoạt động |
| Quyền nghiệp vụ theo caller | Authorization trong dịch vụ; có thể bổ sung row-level security | Người dùng chỉ sửa tài nguyên của mình |
| Quy tắc qua nhiều hệ thống | Workflow, saga, outbox và đối soát | Đơn hàng và hệ thống vận chuyển |
| Quy tắc trình bày và phản hồi | Application/UI validation | Hiển thị lỗi cạnh trường nhập |

Nguyên tắc là đặt bất biến ở lớp thấp nhất có thể bảo vệ nhất quán cho mọi đường ghi, đồng thời giữ các kiểm tra cấp cao để diễn giải nghiệp vụ và trả lỗi thân thiện. Một constraint database không thay thế authorization, và một validator ở API không thay thế constraint lưu trữ.

## 3. NOT NULL và CHECK: bảo vệ giá trị trên từng hàng

`NOT NULL` yêu cầu một cột phải có giá trị. `CHECK` yêu cầu biểu thức trên hàng phải không sai theo ngữ nghĩa của DBMS.

```sql
CREATE TABLE order_line (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Trong ví dụ:

- `order_id` và `line_no` không được thiếu.
- `quantity` phải là số nguyên dương.
- `unit_price` không được âm.
- Cặp `(order_id, line_no)` xác định duy nhất một dòng trong đơn hàng.

### 3.1. Lưu ý về NULL trong CHECK

SQL dùng logic ba giá trị: `TRUE`, `FALSE` và `UNKNOWN`. Với nhiều DBMS, một `CHECK` từ chối hàng khi biểu thức là `FALSE`; biểu thức `UNKNOWN` do `NULL` không bị xem như `FALSE`. Vì vậy:

```sql
quantity INTEGER CHECK (quantity > 0)
```

không nhất thiết từ chối `quantity = NULL`. Nếu cột bắt buộc phải có giá trị, hãy kết hợp `NOT NULL`:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Đây là một ví dụ quan trọng về việc hiểu ngữ nghĩa của constraint, thay vì chỉ nhìn thấy một biểu thức có vẻ hợp lý.

### 3.2. CHECK phù hợp với điều kiện trên một hàng

`CHECK` thường phù hợp với quan hệ giữa các cột trong cùng hàng:

```sql
CHECK (start_at <= end_at)
CHECK (discount >= 0 AND discount <= subtotal)
CHECK (min_quantity <= max_quantity)
```

Không nên dựa vào `CHECK` để kiểm tra dữ liệu ở hàng khác hoặc tính tổng trên cả bảng. Cú pháp và khả năng tham chiếu phụ thuộc DBMS; nhiều hệ quản trị không hỗ trợ hoặc không bảo đảm tính đúng đắn cho subquery trong `CHECK`. Với bất biến xuyên nhiều hàng, hãy xem xét unique/exclusion constraint, khóa, transaction hoặc mô hình dữ liệu khác.

## 4. PRIMARY KEY và UNIQUE: bảo vệ định danh

Khóa chính (`PRIMARY KEY`) xác định mỗi hàng bằng một giá trị hoặc tổ hợp giá trị duy nhất và không null. `UNIQUE` bảo vệ tính duy nhất cho một cột hoặc một nhóm cột.

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(320) NOT NULL,
    CONSTRAINT uq_customer_tenant_email UNIQUE (tenant_id, email)
);
```

Trong mô hình này, cùng một tenant không thể có hai khách hàng với cùng email theo quy tắc so sánh/collation của database. Hai tenant khác nhau vẫn có thể dùng cùng email.

### 4.1. UNIQUE và NULL có khác biệt theo DBMS

Không nên giả định mọi hệ quản trị xử lý nhiều giá trị `NULL` trong unique constraint giống nhau. Ví dụ, PostgreSQL mặc định cho phép nhiều hàng có `NULL` ở cột unique vì `NULL` không được xem là bằng `NULL` trong so sánh thông thường; PostgreSQL cũng có tùy chọn `NULLS NOT DISTINCT` ở các phiên bản hỗ trợ để thay đổi hành vi. Hệ quản trị khác có quy tắc riêng.

Nếu giá trị định danh bắt buộc phải có, hãy khai báo `NOT NULL` cùng `UNIQUE`. Nếu muốn có nhiều giá trị thiếu nhưng các giá trị hiện diện phải duy nhất, cần hiểu rõ hành vi của DBMS và kiểm thử đúng dialect.

### 4.2. Unique constraint và unique index

Nhiều DBMS triển khai unique constraint bằng một unique index. Một số hệ thống còn cho phép tạo unique index trực tiếp, bao gồm chỉ mục có điều kiện (*partial* hoặc *filtered unique index*). Hãy chọn cách phù hợp với hệ quản trị và mục đích: constraint thể hiện bất biến dữ liệu trong schema; index có điều kiện có thể bảo vệ tính duy nhất trong một tập con hàng.

## 5. Foreign key: bảo vệ quan hệ tham chiếu

Foreign key bảo đảm giá trị tham chiếu đến một hàng hợp lệ ở bảng cha, theo khóa được chỉ định.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(customer_id)
);
```

Database từ chối thao tác tạo đơn hàng với `customer_id` không tồn tại, hoặc xóa khách hàng đang được tham chiếu nếu hành động xóa không được phép theo cấu hình constraint.

Foreign key có thể quy định hành vi khi hàng cha bị xóa hoặc cập nhật:

- `RESTRICT` hoặc `NO ACTION`: từ chối khi còn hàng con tham chiếu, với khác biệt về thời điểm kiểm tra tùy DBMS và khả năng trì hoãn constraint.
- `CASCADE`: lan truyền thao tác xóa/cập nhật sang hàng con theo quy tắc được khai báo.
- `SET NULL`: đặt cột tham chiếu ở hàng con thành `NULL`, nên cột đó phải cho phép null.
- `SET DEFAULT`: đặt về giá trị mặc định nếu DBMS và cấu hình constraint hỗ trợ.

Chọn hành vi phải dựa trên ý nghĩa nghiệp vụ. `ON DELETE CASCADE` tiện cho dữ liệu phụ thuộc vòng đời hoàn toàn vào hàng cha, nhưng nguy hiểm nếu hàng con cần được giữ làm lịch sử hoặc chứng từ.

### 5.1. Foreign key không tự động giải quyết mọi vấn đề về phạm vi

Nếu dữ liệu được phân chia theo tenant, chỉ tham chiếu `customer_id` có thể chưa đủ để bảo đảm đơn hàng thuộc đúng tenant. Một mô hình có thể dùng khóa ghép:

```sql
CREATE TABLE customer (
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customer(tenant_id, customer_id)
);
```

Khóa ngoại ghép bảo đảm cặp tenant và customer cùng tồn tại ở bảng cha. Đây là cách biến quan hệ thuộc tenant thành bất biến lưu trữ. Ứng dụng vẫn phải xác thực caller có quyền thao tác trên tenant đó.

## 6. Bất biến xuyên nhiều hàng: một ghế chỉ có một booking hoạt động

Giả sử bảng booking lưu nhiều trạng thái lịch sử, nhưng mỗi ghế chỉ được có một booking ở trạng thái `HELD` hoặc `CONFIRMED` tại cùng một thời điểm logic. Một unique constraint đơn giản trên `seat_id` sẽ cấm cả các booking lịch sử, nên không đúng yêu cầu.

Với PostgreSQL, có thể dùng partial unique index:

```sql
CREATE UNIQUE INDEX uq_active_booking_per_seat
ON booking(seat_id)
WHERE status IN ('HELD', 'CONFIRMED');
```

Chỉ các hàng thỏa predicate mới tham gia chỉ mục duy nhất. Khi booking chuyển sang `CANCELLED` hoặc `EXPIRED`, hàng đó không còn nằm trong tập được bảo vệ; một booking mới có thể được tạo.

Partial/filtered index là tính năng phụ thuộc DBMS. Nếu hệ quản trị không hỗ trợ, có thể cần bảng giữ chỗ riêng, cột trạng thái được chuẩn hóa, constraint khác hoặc một transaction với cơ chế khóa thích hợp.

### 6.1. Đừng dùng thời gian hiện tại trong predicate một cách tùy tiện

Một ý tưởng có vẻ tự nhiên là tạo unique index chỉ cho hàng có `expires_at > CURRENT_TIMESTAMP`. Nhưng predicate của index thường phải ổn định theo quy tắc của DBMS; biểu thức phụ thuộc thời gian hiện tại thay đổi theo thời gian và có thể không được chấp nhận hoặc không cập nhật index khi đồng hồ trôi qua.

Một thiết kế rõ hơn là có trạng thái booking tường minh. Một transaction hoặc worker chuyển hold hết hạn sang `EXPIRED`; partial unique index bảo vệ các trạng thái còn hoạt động. Việc chuyển trạng thái cần được thực hiện an toàn trước khi cấp ghế lại.

## 7. Exclusion constraint và các khoảng không được chồng lấn

Một số bất biến không phải tính duy nhất của một giá trị đơn lẻ. Ví dụ, cùng một phòng họp không thể có hai lịch đặt chồng lấn thời gian. Trong PostgreSQL, exclusion constraint có thể bảo vệ loại quan hệ này:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_booking (
    booking_id BIGINT PRIMARY KEY,
    room_id BIGINT NOT NULL,
    during TSTZRANGE NOT NULL,
    EXCLUDE USING gist (
        room_id WITH =,
        during WITH &&
    )
);
```

Constraint này từ chối hai hàng nếu cùng `room_id` và hai khoảng thời gian giao nhau theo toán tử `&&` của range. Cần xác định rõ khoảng là đóng hay mở ở hai đầu, ví dụ `[start, end)` thường cho phép cuộc họp kết thúc đúng lúc cuộc họp tiếp theo bắt đầu.

Exclusion constraint và kiểu range là tính năng đặc thù PostgreSQL. Với DBMS khác, có thể dùng khóa, transaction với isolation phù hợp, bảng slot thời gian hoặc một mô hình lưu trữ khác. Không nên thay thế bằng `SELECT` kiểm tra chồng lấn đơn thuần rồi `INSERT` mà không có bảo vệ đồng thời.

## 8. Transaction: giữ nhiều thay đổi trong cùng một đơn vị

Một nghiệp vụ có thể thay đổi nhiều hàng nhưng cần được xem như một đơn vị. Chuyển tiền là ví dụ:

1. Trừ số dư tài khoản nguồn.
2. Cộng số dư tài khoản đích.
3. Ghi lịch sử chuyển tiền.

Nếu bước 1 thành công nhưng bước 2 thất bại, dữ liệu sẽ sai nếu không có cơ chế rollback. Transaction giúp nhóm các thao tác và chỉ commit khi toàn bộ đơn vị công việc thành công.

```sql
BEGIN;

UPDATE account
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Ứng dụng phải kiểm tra số hàng bị ảnh hưởng là 1.

UPDATE account
SET balance = balance + :amount
WHERE account_id = :target_id;

-- Kiểm tra số hàng bị ảnh hưởng và ghi transfer record.

COMMIT;
```

Đây là phác thảo luồng; ứng dụng cần rollback nếu bất kỳ bước nào không đạt điều kiện, kiểm tra tài khoản nguồn/đích, xác thực cùng loại tiền và bảo đảm các cập nhật liên quan nằm trong cùng transaction. Các placeholder `:amount` là ký pháp named parameter của một số framework; JDBC thuần thường dùng `?`, PostgreSQL protocol dùng `$1`, `$2` và SQL Server thường dùng `@name`.

### 8.1. Atomicity không tự bảo đảm mọi bất biến

Transaction bảo đảm tính nguyên tử của các thao tác trong transaction boundary, nhưng không tự động làm mọi logic đúng. Nếu câu `UPDATE` không có điều kiện `balance >= :amount`, transaction vẫn có thể commit một số dư âm. Cần kết hợp transaction với constraint `CHECK (balance >= 0)` và điều kiện cập nhật phù hợp.

Transaction cũng không bao trùm mặc định các side effect bên ngoài database như gửi email, gọi cổng thanh toán hoặc publish message. Các tác động đó cần thiết kế riêng, ví dụ transactional outbox, idempotency và cơ chế retry.

## 9. Bảo vệ thao tác đọc-sửa-ghi dưới cạnh tranh

Khi nhiều transaction cùng sửa một hàng, có một số chiến lược thường dùng.

### 9.1. Cập nhật có điều kiện

Thay vì đọc giá trị rồi tính trong ứng dụng, có thể đưa điều kiện vào chính câu cập nhật:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
```

Nếu số hàng bị ảnh hưởng bằng 1, phép trừ đã được thực hiện khi điều kiện còn đúng. Nếu bằng 0, không đủ hàng hoặc không có sản phẩm phù hợp. DBMS thực thi câu lệnh như một thao tác ghi, tránh khoảng trống giữa kiểm tra và cập nhật theo cách read-then-write riêng rẽ.

Vẫn cần constraint `CHECK (available >= 0)` để bảo vệ bất biến trước các đường ghi khác và lỗi trong ứng dụng.

### 9.2. Pessimistic locking

Một transaction có thể khóa hàng trước khi kiểm tra và sửa:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = :product_id
FOR UPDATE;

-- Kiểm tra số lượng và cập nhật trong cùng transaction.

COMMIT;
```

`FOR UPDATE` là cú pháp phổ biến ở PostgreSQL và một số hệ quản trị khác, nhưng chi tiết khóa và cú pháp khác nhau theo DBMS. Khóa cần được giữ trong transaction; không nên giữ lâu hơn cần thiết vì có thể làm giảm thông lượng và gây chờ.

### 9.3. Optimistic locking

Nếu xung đột ít, có thể dùng cột `version`:

```sql
UPDATE document
SET body = :new_body,
    version = version + 1
WHERE document_id = :id
  AND version = :expected_version;
```

Nếu một hàng được cập nhật, caller đã ghi dựa trên phiên bản mong đợi. Nếu không có hàng nào được cập nhật, dữ liệu đã thay đổi từ lúc caller đọc; ứng dụng cần tải lại, hợp nhất hoặc báo xung đột.

Optimistic locking phát hiện cập nhật lỗi thời, nhưng không thay thế unique constraint hoặc foreign key. Nó bảo vệ một kiểu xung đột cập nhật trên phiên bản được kiểm tra.

## 10. Isolation level và giới hạn của transaction

Isolation level xác định các hiện tượng mà transaction có thể quan sát khi chạy đồng thời. Các DBMS có cách triển khai khác nhau, nhưng những vấn đề thường được thảo luận gồm:

- **Dirty read:** đọc dữ liệu chưa commit từ transaction khác.
- **Non-repeatable read:** đọc lại cùng hàng nhưng nhận giá trị khác do transaction khác commit.
- **Phantom read:** truy vấn cùng điều kiện nhưng tập hàng phù hợp thay đổi.
- **Lost update:** cập nhật của một transaction ghi đè thay đổi của transaction khác.
- **Write skew:** các transaction cùng đọc một tập dữ liệu và ghi các hàng khác nhau, nhưng kết hợp lại phá vỡ một bất biến chung.

Không nên giả định tên isolation level tạo hành vi giống hệt nhau ở mọi DBMS. Một số hệ thống dùng MVCC, một số kết hợp khóa; `SERIALIZABLE` có thể phát hiện xung đột và yêu cầu ứng dụng retry transaction.

### 10.1. Constraint thường là hàng rào mạnh hơn kiểm tra ứng dụng

Unique constraint có thể bảo vệ tính duy nhất ngay cả khi hai transaction cùng thử insert. Một transaction thành công; transaction còn lại bị từ chối khi xung đột được phát hiện. Điều này thường đơn giản và đáng tin cậy hơn tự viết quy trình “kiểm tra trước rồi insert”.

Với bất biến phức tạp không thể biểu diễn bằng constraint trực tiếp, cần chọn isolation level, khóa hoặc thiết kế dữ liệu phù hợp. Nếu dùng serializable transaction, ứng dụng phải sẵn sàng retry toàn bộ transaction khi DBMS báo serialization failure; không chỉ retry câu lệnh cuối cùng.

## 11. Idempotency: ngăn một yêu cầu được áp dụng nhiều lần

Retry là cần thiết khi có timeout hoặc lỗi mạng, nhưng caller có thể không biết transaction trước đã commit hay chưa. Nếu gửi lại một yêu cầu thanh toán hoặc tạo đơn hàng, hệ thống có thể tạo bản ghi trùng.

Một mẫu phổ biến là idempotency key duy nhất theo phạm vi nghiệp vụ:

```sql
CREATE TABLE payment_request (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(100) NOT NULL,
    request_hash VARCHAR(64) NOT NULL,
    payment_id BIGINT,
    response_payload JSONB,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

`JSONB` là kiểu dữ liệu của PostgreSQL; với DBMS khác, dùng kiểu JSON hoặc kiểu lưu payload tương đương được hệ quản trị hỗ trợ.

Khi nhận request:

1. Tạo hoặc chiếm idempotency key trong transaction.
2. Nếu key chưa tồn tại, xử lý nghiệp vụ và lưu kết quả.
3. Nếu key đã tồn tại với cùng nội dung request, trả lại kết quả đã ghi nhận theo hợp đồng.
4. Nếu key đã tồn tại nhưng nội dung khác, từ chối vì caller đã tái sử dụng key sai cách.

Khóa chính ghép bảo vệ uniqueness tại database. Ứng dụng vẫn phải thiết kế trạng thái xử lý, lỗi giữa chừng và việc lưu response sao cho retry có thể khôi phục đúng kết quả. Idempotency không có nghĩa mọi side effect bên ngoài tự động chỉ xảy ra một lần; cần outbox hoặc idempotency ở dịch vụ đích khi phù hợp.

## 12. Deferred constraints và thứ tự cập nhật

Một số thao tác cần tạm thời tạo trạng thái trung gian vi phạm constraint nhưng trạng thái cuối transaction vẫn hợp lệ. Ví dụ đổi chỗ hai giá trị có unique constraint, hoặc tạo hai hàng tham chiếu lẫn nhau trong cùng transaction.

Một số DBMS, bao gồm PostgreSQL, hỗ trợ constraint có thể trì hoãn (*deferrable constraints*):

```sql
ALTER TABLE task_dependency
ADD CONSTRAINT fk_task_dependency
FOREIGN KEY (depends_on_task_id)
REFERENCES task(task_id)
DEFERRABLE INITIALLY DEFERRED;
```

Constraint được kiểm tra vào thời điểm commit thay vì sau từng statement, theo cấu hình trì hoãn. Điều này không có nghĩa có thể commit dữ liệu sai; transaction vẫn phải thỏa constraint tại thời điểm kiểm tra cuối.

Khả năng trì hoãn và loại constraint được hỗ trợ khác nhau giữa các DBMS. Hãy chỉ dùng khi cần thiết, vì lỗi có thể xuất hiện ở commit thay vì ngay câu lệnh tạo ra trạng thái trung gian, làm việc chẩn đoán phức tạp hơn.

## 13. Migration: thêm bất biến vào dữ liệu đã tồn tại

Thêm một constraint vào bảng đang có dữ liệu không chỉ là thay đổi schema. Dữ liệu cũ có thể vi phạm quy tắc mới; việc kiểm tra toàn bảng có thể khóa hoặc ảnh hưởng tải hệ thống tùy DBMS.

Một quy trình triển khai an toàn thường gồm:

1. **Khảo sát dữ liệu hiện có:** tìm hàng null, trùng lặp, tham chiếu mồ côi hoặc giá trị ngoài miền.
2. **Sửa dữ liệu:** làm sạch hoặc xử lý ngoại lệ theo quyết định nghiệp vụ.
3. **Triển khai ứng dụng tương thích:** bảo đảm các đường ghi mới tuân thủ quy tắc.
4. **Tạo constraint/index:** chọn phương thức phù hợp với DBMS và quy mô bảng.
5. **Validate dữ liệu cũ:** xác nhận toàn bộ dữ liệu đáp ứng điều kiện.
6. **Bỏ logic chuyển tiếp:** loại bỏ code kiểm tra tạm hoặc tương thích cũ khi đã an toàn.

### 13.1. Expand-and-contract

Với hệ thống cần triển khai không gián đoạn, có thể dùng chiến lược expand-and-contract:

- **Expand:** thêm cột hoặc constraint tương thích, cho phép phiên bản cũ và mới cùng hoạt động trong giai đoạn chuyển tiếp.
- **Backfill:** cập nhật dữ liệu cũ theo lô, theo dõi tiến độ và lỗi.
- **Switch:** chuyển ứng dụng sang đọc/ghi theo mô hình mới.
- **Validate:** xác minh bất biến trên toàn bộ dữ liệu.
- **Contract:** loại bỏ cột, đường ghi hoặc quy tắc cũ sau khi không còn phiên bản nào phụ thuộc.

Không nên thêm `NOT NULL` hoặc unique constraint vào bảng lớn mà chưa khảo sát dữ liệu và tác động khóa. Cú pháp tạo index online/concurrently, validate constraint theo từng bước và mức khóa phụ thuộc hệ quản trị; phải kiểm tra tài liệu và thử trên dữ liệu gần với production.

### 13.2. Constraint thất bại trong migration

Nếu migration thất bại vì dữ liệu cũ vi phạm, không nên bỏ constraint một cách âm thầm để cho deployment tiếp tục. Cần xác định hàng vi phạm, quyết định cách sửa dữ liệu, chạy lại validation và chỉ hoàn tất khi bất biến được bảo vệ. Với dữ liệu quan trọng, migration cần có log, số liệu đối soát và kế hoạch khôi phục.

## 14. Bảo vệ dữ liệu đa tenant và quyền truy cập

Trong hệ thống multi-tenant, bất biến không chỉ là “khóa ngoại trỏ đến một hàng tồn tại”. Quan hệ phải trỏ đến hàng thuộc đúng tenant. Có thể dùng khóa ghép như ví dụ ở phần foreign key, hoặc kết hợp row-level security (RLS) nếu DBMS hỗ trợ.

RLS có thể giới hạn những hàng một database role được đọc hoặc sửa theo policy. Tuy nhiên:

- Policy phải được cấu hình và kiểm thử với đúng role mà ứng dụng sử dụng.
- Kết nối dùng quyền quản trị hoặc owner có thể có hành vi vượt qua policy tùy DBMS và cấu hình.
- Session context hoặc tenant identifier phải được thiết lập an toàn, không tin giá trị do caller tùy ý cung cấp.
- RLS không thay thế khóa ngoại ghép khi cần bảo vệ tính nhất quán của quan hệ giữa các tenant.

Quyền truy cập là một lớp bảo vệ riêng. Constraint bảo đảm dữ liệu có cấu trúc hợp lệ; authorization/RLS xác định ai được phép nhìn hoặc thay đổi dữ liệu.

## 15. Transactional outbox cho tác dụng phụ ngoài database

Giả sử sau khi tạo đơn hàng, ứng dụng cần publish sự kiện `OrderCreated` lên message broker. Nếu commit đơn hàng rồi publish thất bại, hệ thống có đơn hàng nhưng không có sự kiện. Nếu publish trước rồi transaction rollback, consumer có thể nhận một sự kiện cho đơn hàng chưa tồn tại.

Transactional outbox giải quyết khoảng trống này bằng cách ghi dữ liệu nghiệp vụ và một hàng outbox trong cùng transaction:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, status)
VALUES (:order_id, :customer_id, 'CREATED');

INSERT INTO outbox(event_id, aggregate_id, event_type, payload)
VALUES (:event_id, :order_id, 'OrderCreated', :payload);

COMMIT;
```

Kiểu `payload` trong bảng outbox có thể là `JSONB` ở PostgreSQL hoặc kiểu JSON/kiểu văn bản có schema được kiểm soát ở hệ quản trị khác.

Một publisher nền đọc các hàng outbox chưa gửi và publish lên broker. Việc publish có thể được retry; consumer nên xử lý idempotent theo `event_id` vì outbox thường bảo đảm phát ít nhất một lần, không tự bảo đảm exactly-once end-to-end.

Outbox giúp gắn sự kiện với commit dữ liệu trong cùng database transaction. Nó không biến một giao dịch phân tán thành transaction nguyên tử; cần theo dõi trạng thái gửi, retry, dead-letter và deduplication.

## 16. Hiệu năng và vận hành của constraint

Constraint bảo vệ tính đúng đắn nhưng cũng có chi phí. Unique constraint thường cần kiểm tra chỉ mục; foreign key cần xác minh hàng cha; check constraint cần tính biểu thức; khóa có thể làm transaction chờ nhau.

Một số điểm cần xem:

- Chọn khóa và chỉ mục hỗ trợ truy vấn kiểm tra quan hệ.
- Với foreign key, cân nhắc index ở cột phía bảng con nếu workload join, delete hoặc update hàng cha cần tra cứu nhanh; nhiều DBMS không tự tạo index ở phía con.
- Tránh transaction quá dài và khóa tài nguyên theo thứ tự nhất quán để giảm deadlock.
- Theo dõi lỗi vi phạm constraint, deadlock, lock wait và serialization retry.
- Kiểm tra kế hoạch truy vấn và thời gian commit sau khi thêm index/constraint.
- Không vô hiệu hóa constraint trong đường ghi thông thường chỉ để tăng tốc nếu điều đó làm mất bất biến.

Nếu một constraint gây chi phí cao, hãy đo và tối ưu mô hình, index hoặc transaction. Đừng loại bỏ hàng rào dữ liệu quan trọng mà không có một cơ chế bảo vệ tương đương.

## 17. Ánh xạ lỗi lưu trữ thành lỗi nghiệp vụ

Database thường trả mã lỗi hoặc tên constraint khi thao tác vi phạm. Ứng dụng nên ánh xạ những lỗi đã biết sang phản hồi nghiệp vụ ổn định:

| Lỗi lưu trữ | Phản hồi nghiệp vụ có thể phù hợp |
|---|---|
| Unique violation trên idempotency key | Trả kết quả request đã xử lý hoặc xung đột key |
| Unique violation trên ghế đặt | Ghế vừa được người khác đặt |
| Foreign key violation | Tài nguyên tham chiếu không còn hợp lệ |
| Check violation trên số lượng | Số lượng nằm ngoài miền cho phép |
| Optimistic version conflict | Dữ liệu đã thay đổi; yêu cầu tải lại |
| Serialization failure | Có thể retry toàn transaction theo chính sách |

Không nên phân tích chuỗi thông báo lỗi tự do để quyết định nghiệp vụ vì nội dung có thể thay đổi theo phiên bản, driver hoặc ngôn ngữ. Nên dùng SQLSTATE, vendor error code và tên constraint nếu driver cung cấp đáng tin cậy.

Log nội bộ cần có correlation ID, tên constraint, loại thao tác và thông tin đủ để điều tra. Không trả trực tiếp SQL, tên bảng nhạy cảm hoặc dữ liệu nội bộ cho người dùng cuối.

## 18. Kiểm thử bất biến tại ranh giới lưu trữ

Unit test cho validator rất hữu ích nhưng không chứng minh database thực sự bảo vệ constraint. Cần có integration test chạy trên DBMS và phiên bản tương thích với production, vì cú pháp và ngữ nghĩa constraint có thể khác giữa các hệ quản trị.

Các nhóm kiểm thử nên có:

1. **Giá trị hợp lệ:** insert/update thành công với dữ liệu hợp lệ.
2. **Giá trị biên:** kiểm tra min, max, rỗng, null và độ chính xác số.
3. **Constraint violation:** thử duplicate key, foreign key mồ côi và check sai.
4. **Transaction rollback:** cố tình làm một bước giữa transaction thất bại và xác minh không có thay đổi một phần.
5. **Concurrency:** hai transaction cùng đặt một ghế hoặc cùng dùng một idempotency key; chỉ một kết quả hợp lệ được commit.
6. **Optimistic locking:** hai caller cùng cập nhật một version; một caller nhận conflict.
7. **Tenant isolation:** cố tạo quan hệ chéo tenant và xác minh database từ chối.
8. **Migration:** chạy migration trên bản sao dữ liệu có hàng hợp lệ, hàng lỗi và bảng có kích thước gần thực tế.
9. **Outbox/retry:** commit dữ liệu nhưng mô phỏng publisher lỗi; xác minh event được gửi lại mà consumer không áp dụng trùng.
10. **Quyền DB:** chạy test bằng role ứng dụng thực tế, không chỉ bằng superuser.

### 18.1. Kiểm thử cạnh tranh cần đồng bộ hóa rõ ràng

Để tái hiện race condition, tạo hai connection riêng và dùng barrier/latch để hai transaction cùng đến điểm kiểm tra trước khi tiếp tục ghi. Sau khi cả hai hoàn tất, xác minh bất biến bằng truy vấn trực tiếp trên database.

Không nên chỉ chạy hai thread và hy vọng chúng va chạm đúng thời điểm. Một test concurrency đáng tin cậy phải điều khiển thứ tự tương đối đủ để kích hoạt tình huống cần kiểm tra, đồng thời có timeout để tránh treo suite.

## 19. Checklist bảo vệ bất biến ở persistence boundary

1. Bất biến nào phải đúng với mọi hàng đã commit?
2. Điều kiện là trên một cột, một hàng, nhiều hàng hay quan hệ giữa nhiều bảng?
3. Có thể dùng `NOT NULL`, `CHECK`, `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY` hoặc exclusion constraint không?
4. Ngữ nghĩa `NULL`, collation và uniqueness của DBMS đã được hiểu rõ chưa?
5. Quan hệ tenant có được bảo vệ bằng khóa ghép hoặc cơ chế tương đương không?
6. Có race giữa bước kiểm tra và bước ghi không?
7. Cần conditional update, pessimistic lock, optimistic lock hay isolation level nào?
8. Nhiều thay đổi có cần nằm trong cùng transaction không?
9. Retry có thể tạo tác dụng phụ trùng; có idempotency key không?
10. Tác dụng phụ ngoài database có cần transactional outbox hoặc saga không?
11. Constraint mới có làm dữ liệu cũ vi phạm; migration/backfill/validate được triển khai ra sao?
12. Có index hỗ trợ kiểm tra quan hệ và truy vấn liên quan không?
13. Lỗi constraint được ánh xạ sang lỗi nghiệp vụ và quan sát như thế nào?
14. Integration test có chạy trên DBMS thật, bao gồm concurrency và tenant boundary không?
15. Role ứng dụng có quyền tối thiểu và vẫn bị các constraint/policy bảo vệ không?

Điều kiện quan trọng phải còn đúng sau khi dữ liệu được ghi, kể cả khi nhiều request hoặc nhiều dịch vụ cùng hoạt động. Đặt bất biến ở ranh giới lưu trữ giúp mọi đường ghi chia sẻ một quy tắc nhất quán; transaction và cơ chế concurrency giữ các thay đổi liên quan trong trạng thái hợp lệ; migration và integration test bảo đảm quy tắc đó tồn tại trong suốt vòng đời hệ thống. Đây là cách biến yêu cầu nghiệp vụ thành hợp đồng dữ liệu có thể được DBMS thực thi và kiểm chứng.
