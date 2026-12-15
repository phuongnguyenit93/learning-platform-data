# Hàm và thủ tục lưu trữ: mục đích sử dụng cơ bản

Một ứng dụng bán hàng có nhiều nơi cần tính tổng tiền của một dòng đơn hàng: màn hình xem đơn, báo cáo doanh thu, quy trình hoàn tiền và tác vụ đối soát. Nếu mỗi nơi tự viết phép tính theo cách riêng, rất dễ xảy ra tình huống một màn hình đã trừ giảm giá nhưng báo cáo lại quên, hoặc một tác vụ dùng giá hiện tại thay vì giá đã chốt khi đặt hàng.

Cơ sở dữ liệu quan hệ cung cấp **hàm lưu trữ (stored function)** và **thủ tục lưu trữ (stored procedure)** để đặt một đoạn logic có tên ngay trong DBMS. Ứng dụng có thể gọi lại logic đó bằng SQL, truyền tham số và nhận kết quả hoặc yêu cầu DBMS thực hiện một công việc.

Hai loại đối tượng có mục đích gần nhau nhưng cách gọi và khả năng khác nhau:

- **Function** thường được dùng như một biểu thức: nhận đầu vào, trả về một giá trị hoặc một tập hàng, có thể được gọi trong truy vấn SQL nếu DBMS cho phép.
- **Procedure** thường được dùng như một thao tác: được gọi bằng câu lệnh riêng để thực hiện một quy trình, có thể gồm nhiều bước đọc/ghi và trả kết quả qua tham số đầu ra hoặc tập kết quả tùy DBMS.

Bài học thuộc chương **Đối tượng lược đồ** của module `DATABASE_FUNDAMENTALS`. Nội dung kết nối hàm và thủ tục với bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch và vận hành cơ sở dữ liệu. Các ví dụ chính dùng **PostgreSQL**; những điểm khác biệt giữa PostgreSQL, MySQL, SQL Server, Oracle và SQLite được nêu rõ để tránh giả định mọi DBMS có cùng cú pháp hoặc ngữ nghĩa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích stored function và stored procedure là gì, được lưu và quản lý như thế nào trong DBMS.
- Phân biệt mục đích sử dụng function với procedure qua cách gọi, giá trị trả về và tác động dữ liệu.
- Tạo function trả về một giá trị và function trả về một tập hàng.
- Tạo và gọi procedure có tham số đầu vào, xử lý nhiều bước và báo lỗi.
- Hiểu mối quan hệ giữa stored routine với giao dịch, quyền thực thi và ràng buộc toàn vẹn.
- Nhận diện những giới hạn khi dùng function/procedure trên PostgreSQL, MySQL, SQL Server, Oracle và SQLite.
- Chọn logic nào nên đặt trong ứng dụng, function, procedure, constraint hoặc trigger.
- Kiểm thử routine bằng dữ liệu đúng, dữ liệu sai, giao dịch lỗi và nhiều lời gọi đồng thời.

## 2. Stored routine là gì?

**Stored routine** là đoạn chương trình có tên được định nghĩa và lưu trong cơ sở dữ liệu, để có thể gọi lại mà không phải gửi toàn bộ nội dung logic từ ứng dụng mỗi lần.

Hai loại routine phổ biến:

| Loại | Mục đích thường gặp | Cách dùng khái quát |
|---|---|---|
| **Stored function** | Tính toán, chuẩn hóa một phép biến đổi, truy vấn một tập dữ liệu hoặc tạo giá trị. | Dùng trong biểu thức SQL hoặc gọi theo cú pháp function của DBMS. |
| **Stored procedure** | Thực hiện một thao tác nghiệp vụ gồm một hay nhiều bước, điều phối ghi dữ liệu và trả trạng thái. | Gọi bằng câu lệnh riêng như `CALL` hoặc `EXECUTE` tùy DBMS. |

Ví dụ trong hệ thống bán hàng:

- Function `line_total(quantity, unit_price)` tính thành tiền của một dòng.
- Function `orders_for_customer(customer_id)` trả các đơn của khách.
- Procedure `confirm_order(order_id)` kiểm tra trạng thái và chuyển đơn sang trạng thái xác nhận.
- Procedure `close_month(month)` thực hiện quy trình tổng hợp dữ liệu theo tháng, nếu được thiết kế và phân quyền phù hợp.

Tên gọi **stored routine** nhấn mạnh đoạn logic được lưu ở DBMS. Nó khác với:

- **Hàm tích hợp (built-in function):** hàm DBMS cung cấp sẵn như `COUNT`, `SUM`, `LOWER`, `CURRENT_TIMESTAMP`.
- **Hàm trong ứng dụng:** đoạn mã nằm trong Java, C#, Python, JavaScript hoặc ngôn ngữ khác, không phải đối tượng được định nghĩa trong schema DBMS.
- **Trigger:** logic tự kích hoạt khi có sự kiện trên bảng hoặc view, theo quy tắc của DBMS. Trigger có thể gọi function hoặc thực hiện routine tương ứng; trigger không đồng nghĩa với procedure.
- **View:** đối tượng lưu định nghĩa truy vấn; view thông thường không phải một chương trình có tham số và luồng điều khiển như procedure.

### 2.1. Vì sao đặt logic trong cơ sở dữ liệu?

Một số lợi ích có thể đạt được:

1. **Tái sử dụng:** nhiều ứng dụng hoặc tác vụ có thể gọi chung một phép tính/quy trình.
2. **Tập trung quy tắc:** một thay đổi logic có thể được triển khai tại một nơi, thay vì sửa nhiều bản sao trong các ứng dụng.
3. **Giảm trao đổi mạng:** một procedure có thể thực hiện nhiều thao tác trong DBMS, tránh ứng dụng gửi từng câu lệnh riêng.
4. **Kiểm soát quyền:** ứng dụng có thể được cấp quyền gọi routine mà không nhất thiết được quyền trực tiếp sửa mọi bảng, tùy thiết kế bảo mật.
5. **Gần dữ liệu:** logic có thể thao tác trực tiếp trên các bảng và ràng buộc trong cùng DBMS.

Nhưng stored routine cũng có chi phí:

- Logic gắn chặt hơn với DBMS và ngôn ngữ thủ tục của sản phẩm.
- Cần quy trình versioning, review, migration, kiểm thử và triển khai đồng bộ với ứng dụng.
- Debug, quan sát hiệu năng và kiểm thử đơn vị có thể khó hơn nếu công cụ không hỗ trợ tốt.
- Một routine quá lớn có thể che giấu luồng nghiệp vụ và tạo điểm nghẽn khi nhiều ứng dụng phụ thuộc.
- Không tự giải quyết giao dịch xuyên nhiều dịch vụ, thông điệp, thanh toán hoặc hệ thống bên ngoài.

**Không nên chuyển mọi logic vào database chỉ vì có thể làm được.** Hãy chọn theo ranh giới dữ liệu, tính nhất quán, khả năng tái sử dụng, yêu cầu vận hành và năng lực đội ngũ.

## 3. Phân biệt function và procedure

### 3.1. Function thường được dùng để tạo ra kết quả

Function có một kiểu trả về hoặc một hợp đồng trả về tập dữ liệu. Ví dụ:

```sql
-- PostgreSQL
CREATE FUNCTION shop_lab.line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC
)
RETURNS NUMERIC
LANGUAGE SQL
IMMUTABLE
STRICT
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Gọi function trong một câu truy vấn:

```sql
SELECT shop_lab.line_total(3, 125000.00) AS total_amount;
```

Kết quả:

| total_amount |
|---:|
| 375000.00 |

Giải thích:

- `p_quantity` và `p_unit_price` là tham số đầu vào.
- `RETURNS NUMERIC` khai báo kiểu kết quả.
- `LANGUAGE SQL` cho biết phần thân được viết bằng SQL.
- `IMMUTABLE` khai báo kết quả chỉ phụ thuộc các đối số và không thay đổi theo trạng thái DBMS hay dữ liệu bên ngoài.
- `STRICT` nghĩa là nếu một đối số là `NULL`, PostgreSQL không gọi phần thân mà trả `NULL`.
- Function có thể được dùng trong `SELECT` như một biểu thức.

Khai báo volatility như `IMMUTABLE` phải đúng với logic thực tế. Nếu function đọc bảng hoặc phụ thuộc thời điểm hiện tại, không được đánh dấu immutable chỉ để mong tối ưu. PostgreSQL có các mức `IMMUTABLE`, `STABLE` và `VOLATILE` với ngữ nghĩa riêng.

### 3.2. Procedure thường được dùng để thực hiện một thao tác

Ví dụ, procedure xác nhận một đơn đang chờ thanh toán:

```sql
-- PostgreSQL / PL/pgSQL
CREATE PROCEDURE shop_lab.confirm_order(
    IN p_order_id BIGINT,
    IN p_paid_at TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = 'PAID',
        paid_at = p_paid_at
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Order % does not exist or is not awaiting payment',
            p_order_id;
    END IF;
END;
$$;
```

Gọi procedure:

```sql
CALL shop_lab.confirm_order(9001, CURRENT_TIMESTAMP);
```

Procedure trên:

- Không khai báo `RETURNS` như function.
- Nhận hai tham số đầu vào.
- Thực hiện một lệnh `UPDATE` có điều kiện.
- Nếu không có hàng được cập nhật, phát sinh lỗi để bên gọi biết đơn không ở trạng thái chờ thanh toán hoặc không tồn tại.

Ví dụ này giả định `shop_lab.orders` có các cột `order_id`, `status` và `paid_at`; đó là lược đồ minh họa riêng, không phải bảng bắt buộc phải tồn tại trong mọi ứng dụng.

### 3.3. Bảng so sánh khái quát

| Tiêu chí | Function | Procedure |
|---|---|---|
| Mục đích chính | Tính toán/truy vấn và trả kết quả. | Thực hiện một lệnh hoặc quy trình. |
| Cách gọi phổ biến | Trong biểu thức SQL hoặc cú pháp gọi function. | `CALL`, `EXEC` hoặc cú pháp theo DBMS. |
| Kết quả | Giá trị đơn, bản ghi, tập hàng hoặc kiểu đặc thù. | Có thể trả tập kết quả, tham số OUT/INOUT hoặc trạng thái tùy DBMS. |
| Tham số | Thường là IN; một số DBMS hỗ trợ thêm chế độ khác. | Thường có IN, OUT, INOUT tùy sản phẩm. |
| Tác động dữ liệu | Phụ thuộc DBMS/ngôn ngữ; nên thiết kế function dùng trong biểu thức theo hướng ít tác dụng phụ. | Thường phù hợp với thao tác ghi nhiều bước. |
| Giao dịch | Có những giới hạn đặc thù khi function được gọi trong câu SQL. | Một số DBMS cho phép điều khiển giao dịch trong procedure với điều kiện cụ thể. |
| Dùng trong SELECT | Có thể nếu kiểu function và DBMS cho phép. | Thông thường không dùng như một biểu thức trong SELECT. |

Đây là **quy tắc chọn ban đầu**, không phải định nghĩa tuyệt đối áp dụng mọi sản phẩm. Chẳng hạn PostgreSQL function có thể thực hiện một số thao tác ghi, trong khi SQL Server có giới hạn mạnh hơn với user-defined function. Luôn kiểm tra DBMS cụ thể.

## 4. Tạo function trả về một giá trị

Function phù hợp khi kết quả có thể diễn đạt rõ như một giá trị từ các tham số đầu vào hoặc dữ liệu mà function được phép đọc.

### 4.1. Function tính thành tiền dòng hàng

```sql
-- PostgreSQL
CREATE OR REPLACE FUNCTION shop_lab.calculate_line_total(
    p_quantity INTEGER,
    p_unit_price NUMERIC(18, 2)
)
RETURNS NUMERIC(20, 2)
LANGUAGE SQL
IMMUTABLE
STRICT
AS $$
    SELECT p_quantity * p_unit_price;
$$;
```

Dùng function:

```sql
SELECT
    shop_lab.calculate_line_total(2, 150000.00) AS line_total,
    shop_lab.calculate_line_total(5,  20000.00) AS another_total;
```

Kết quả kỳ vọng:

| line_total | another_total |
|---:|---:|
| 300000.00 | 100000.00 |

Function này có tính chất gần như hàm toán học: cùng số lượng và đơn giá sẽ cho cùng kết quả, không đọc bảng và không phụ thuộc thời điểm. Do đó `IMMUTABLE` phù hợp trong ví dụ.

**Giới hạn nghiệp vụ:** phép nhân trên chưa tính giảm giá, thuế, phí, tỷ giá hay quy tắc làm tròn. Khi logic tính tiền phức tạp, nên xác định công thức và các thành phần đầu vào trước khi đặt tên một routine chung như `calculate_total`.

### 4.2. Function có xử lý NULL

Do function khai báo `STRICT`, kết quả của lời gọi sau là `NULL`:

```sql
SELECT shop_lab.calculate_line_total(NULL, 150000.00);
```

Đây có thể là hành vi hợp lý nếu thiếu số lượng thì không thể tính. Nhưng nếu nghiệp vụ quy định số lượng bắt buộc, **nên bảo vệ dữ liệu ở bảng bằng `NOT NULL` và `CHECK`**, thay vì chỉ trông chờ function.

Ví dụ:

```sql
CREATE TABLE shop_lab.order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(18, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Một routine có thể được gọi từ nhiều nơi, nhưng **constraint ở bảng mới là hàng rào trực tiếp bảo vệ mọi đường ghi vào bảng**, kể cả những ứng dụng không gọi function đó.

### 4.3. SQL function và function viết bằng ngôn ngữ thủ tục

PostgreSQL hỗ trợ nhiều ngôn ngữ định nghĩa function, phổ biến là:

- `LANGUAGE SQL`: thân hàm gồm một hoặc nhiều câu SQL phù hợp.
- `LANGUAGE plpgsql`: hỗ trợ biến, điều kiện, vòng lặp, xử lý lỗi và luồng điều khiển.

Ví dụ function PL/pgSQL:

```sql
CREATE OR REPLACE FUNCTION shop_lab.order_status_label(
    p_status TEXT
)
RETURNS TEXT
LANGUAGE plpgsql
IMMUTABLE
AS $$
BEGIN
    IF p_status = 'PAID' THEN
        RETURN 'Đã thanh toán';
    ELSIF p_status = 'CANCELLED' THEN
        RETURN 'Đã hủy';
    ELSIF p_status = 'PENDING_PAYMENT' THEN
        RETURN 'Chờ thanh toán';
    ELSE
        RETURN 'Trạng thái khác';
    END IF;
END;
$$;
```

Function này biến mã trạng thái thành nhãn hiển thị. Tuy nhiên, nếu nhiều ngôn ngữ hoặc ứng dụng cần dịch nhãn, **bảng danh mục hoặc lớp trình bày của ứng dụng** có thể phù hợp hơn việc cố định ngôn ngữ trong DBMS.

## 5. Function trả về một tập hàng

Một function không chỉ trả một số hay chuỗi. Một số DBMS cho phép function trả về **bảng hoặc tập bản ghi**, hữu ích khi muốn đặt một truy vấn có tham số thành đối tượng có tên.

### 5.1. PostgreSQL: RETURNS TABLE

```sql
-- PostgreSQL
CREATE OR REPLACE FUNCTION shop_lab.orders_for_customer(
    p_customer_id BIGINT
)
RETURNS TABLE (
    order_id BIGINT,
    status TEXT,
    created_at TIMESTAMPTZ
)
LANGUAGE SQL
STABLE
AS $$
    SELECT o.order_id,
           o.status::TEXT,
           o.created_at
    FROM shop_lab.orders AS o
    WHERE o.customer_id = p_customer_id
    ORDER BY o.created_at DESC, o.order_id DESC;
$$;
```

Gọi trong `FROM`:

```sql
SELECT *
FROM shop_lab.orders_for_customer(101);
```

Có thể tiếp tục lọc hoặc JOIN với kết quả function như một nguồn hàng, theo cú pháp PostgreSQL.

`STABLE` ở đây có nghĩa kết quả của function được xem là ổn định trong phạm vi một câu lệnh SQL theo ngữ nghĩa PostgreSQL; nó vẫn có thể đọc dữ liệu bảng và kết quả giữa các câu lệnh khác nhau có thể thay đổi.

### 5.2. Khi nào dùng function trả tập hàng?

Có thể phù hợp khi:

- Nhiều truy vấn cần dùng chung một cách lọc dữ liệu có tham số.
- Muốn đặt tên cho một tập kết quả có ý nghĩa nghiệp vụ.
- Cần đóng gói logic truy vấn để quản lý quyền truy cập hoặc tái sử dụng.
- DBMS hỗ trợ function dạng bảng và cách tối ưu phù hợp.

Không nên tạo function cho mọi câu `SELECT` nhỏ. Một function quá nhiều lớp lồng nhau có thể khiến người đọc khó hiểu kế hoạch truy vấn, gây khó khăn cho tối ưu hóa hoặc làm che khuất điều kiện lọc quan trọng.

Cần kiểm tra **kế hoạch thực thi thực tế**. Tên function gọn không bảo đảm truy vấn bên trong được tối ưu như một câu SQL viết trực tiếp.

## 6. Tạo procedure thực hiện nhiều bước

Procedure thường phù hợp khi một thao tác nghiệp vụ gồm nhiều câu SQL có quan hệ với nhau.

### 6.1. Ví dụ: chuyển trạng thái đơn hàng

Giả sử quy tắc đơn giản:

- Chỉ đơn ở trạng thái `PENDING_PAYMENT` mới được xác nhận thanh toán.
- Khi xác nhận, lưu thời điểm thanh toán.
- Nếu đơn không tồn tại hoặc đã ở trạng thái khác, báo lỗi.

Procedure ở phần 3 thực hiện đúng quy tắc chuyển trạng thái có điều kiện. Một biến thể có thể trả thông báo bằng tham số `OUT`, tùy khả năng DBMS.

Ví dụ dưới đây vẫn dùng PostgreSQL, phát sinh lỗi khi không cập nhật được:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.cancel_pending_order(
    IN p_order_id BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = 'CANCELLED'
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Cannot cancel order %: it is missing or not pending',
            p_order_id;
    END IF;
END;
$$;
```

Gọi:

```sql
CALL shop_lab.cancel_pending_order(9001);
```

Nếu thao tác cần hoàn kho, ghi lịch sử hoặc phát sinh bản ghi refund, procedure có thể phối hợp nhiều bảng trong cùng DBMS. Khi đó cần định nghĩa rõ **thứ tự cập nhật, khóa, điều kiện và cách rollback**.

### 6.2. Procedure không tự động làm mọi thao tác thành công cùng nhau trên nhiều hệ thống

Nếu procedure:

1. Cập nhật đơn trong PostgreSQL.
2. Gọi API của cổng thanh toán.
3. Gửi email.
4. Ghi vào một hệ thống vận chuyển khác.

thì các hệ thống bên ngoài **không tự nằm trong cùng một giao dịch ACID** chỉ vì lời gọi được bắt đầu từ procedure. DBMS không thể tự rollback một email đã gửi hoặc khoản tiền đã thu ở dịch vụ khác.

Với tích hợp nhiều hệ thống, cần mô hình phù hợp như **transactional outbox**, saga, idempotency và quy trình đối soát. Stored procedure có thể ghi sự kiện outbox trong giao dịch nội bộ; một worker bên ngoài đọc và gửi sự kiện sau khi commit.

## 7. Giao dịch và quyền kiểm soát COMMIT

### 7.1. Giao dịch do bên gọi quản lý

Với ví dụ PostgreSQL ở trên, procedure chỉ cập nhật trạng thái và phát sinh lỗi khi không thỏa điều kiện. Ứng dụng hoặc phiên SQL có thể quản lý giao dịch:

```sql
BEGIN;

CALL shop_lab.confirm_order(9001, CURRENT_TIMESTAMP);

-- Có thể thực hiện các thay đổi liên quan khác ở đây.

COMMIT;
```

Nếu procedure phát sinh exception không được xử lý, PostgreSQL đánh dấu giao dịch hiện tại là lỗi; bên gọi cần rollback hoặc xử lý theo cơ chế savepoint phù hợp.

**Trong ví dụ này, caller quản lý giao dịch.** Đây là cách đơn giản để hiểu ranh giới: procedure là một phần thao tác trong giao dịch của bên gọi, không tự tuyên bố mọi nghiệp vụ liên quan đã hoàn tất.

### 7.2. Procedure có thể điều khiển giao dịch không?

Câu trả lời phụ thuộc DBMS:

- **PostgreSQL:** procedure được gọi bằng `CALL` có thể thực hiện `COMMIT`/`ROLLBACK` trong những điều kiện cụ thể, chẳng hạn lời gọi ở cấp phù hợp và không nằm trong một transaction block do bên gọi mở; function không được tự điều khiển giao dịch như vậy. Có những giới hạn khi gọi lồng nhau hoặc dùng cấu hình đặc biệt.
- **MySQL:** stored procedure có thể sử dụng các câu lệnh điều khiển giao dịch trong phạm vi được hỗ trợ; stored function và trigger có nhiều hạn chế hơn.
- **SQL Server:** stored procedure có thể dùng `BEGIN TRANSACTION`, `COMMIT`, `ROLLBACK`; cần hiểu transaction lồng nhau chủ yếu dùng bộ đếm `@@TRANCOUNT`, không phải các transaction độc lập tự động.
- **Oracle:** procedure chạy trong ngữ cảnh giao dịch của phiên; có thể dùng `COMMIT`/`ROLLBACK` trong PL/SQL, với các lựa chọn như autonomous transaction cho trường hợp chuyên biệt và nhiều lưu ý.
- **SQLite:** không cung cấp stored procedure lưu trong database theo kiểu các hệ trên; ứng dụng điều khiển giao dịch qua API/SQL.

Không nên viết một procedure có `COMMIT` bên trong rồi giả định ứng dụng có thể gọi nó từ mọi giao dịch theo cùng cách trên tất cả DBMS. Hãy xác định rõ **ai sở hữu ranh giới giao dịch** và kiểm thử khi có lỗi giữa chừng.

### 7.3. Giao dịch không thay thế constraint

Giả sử procedure kiểm tra `quantity > 0` rồi chèn dòng đơn. Một ứng dụng khác có quyền ghi trực tiếp vào bảng và bỏ qua procedure. Nếu bảng không có `CHECK (quantity > 0)`, dữ liệu sai vẫn có thể xuất hiện.

Vì vậy:

- Dùng **PK/FK/UNIQUE/NOT NULL/CHECK** để bảo vệ những điều kiện dữ liệu có thể diễn đạt ở mức schema.
- Dùng **giao dịch** để nhóm các thay đổi phải cùng thành công hoặc cùng thất bại.
- Dùng **procedure** để đóng gói một thao tác nhiều bước khi cần.
- Dùng **quyền truy cập** để giới hạn ai được phép thực hiện từng đường ghi.

Bốn cơ chế bổ trợ nhau, không thay thế nhau.

## 8. Tham số, kiểu dữ liệu và giá trị trả về

### 8.1. Tham số đầu vào IN

Tham số `IN` truyền dữ liệu cho routine. Trong nhiều DBMS, `IN` là mặc định nếu không ghi rõ.

Ví dụ PostgreSQL:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.set_product_active(
    IN p_product_id BIGINT,
    IN p_is_active BOOLEAN
)
LANGUAGE SQL
AS $$
    UPDATE shop_lab.products
    SET is_active = p_is_active
    WHERE product_id = p_product_id;
$$;
```

Gọi:

```sql
CALL shop_lab.set_product_active(501, FALSE);
```

Đoạn này giả định bảng `shop_lab.products` có `product_id` và `is_active`. Nếu ID không tồn tại, lệnh cập nhật có thể không tác động hàng nào; nếu nghiệp vụ yêu cầu phải báo lỗi, procedure cần kiểm tra số hàng ảnh hưởng.

### 8.2. OUT và INOUT

Một số DBMS hỗ trợ:

- `IN`: truyền giá trị vào routine.
- `OUT`: routine ghi kết quả ra tham số đầu ra.
- `INOUT`: tham số vừa có giá trị đầu vào vừa nhận giá trị sau khi thực thi.

PostgreSQL procedure hỗ trợ tham số `OUT` và `INOUT` theo quy tắc của `CALL` và driver; function có cơ chế trả về riêng. MySQL và SQL Server có cách khai báo/gọi tham số đầu ra khác.

Ví dụ minh họa PostgreSQL:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.count_customer_orders(
    IN p_customer_id BIGINT,
    OUT p_order_count BIGINT
)
LANGUAGE plpgsql
AS $$
BEGIN
    SELECT COUNT(*)
    INTO p_order_count
    FROM shop_lab.orders
    WHERE customer_id = p_customer_id;
END;
$$;
```

Cách gọi procedure có tham số OUT và cách nhận kết quả phụ thuộc giao diện SQL/driver; trong PostgreSQL, `CALL` có vị trí tham số cho OUT, còn công cụ client có thể hiển thị hàng kết quả khác nhau.

### 8.3. Kiểu tham số là một phần của hợp đồng

Tham số cần có kiểu phù hợp với cột và miền nghiệp vụ:

| Dữ liệu | Kiểu thường gặp | Điều cần xác định |
|---|---|---|
| ID | `BIGINT`, UUID hoặc kiểu tương ứng | Phạm vi, cách sinh, cách binding. |
| Số lượng | `INTEGER` hoặc kiểu số nguyên thích hợp | Có cho phép số lẻ hay không, giới hạn trên. |
| Tiền | `NUMERIC/DECIMAL` hoặc mô hình số nguyên đơn vị nhỏ nhất | Tiền tệ, scale, làm tròn và giới hạn. |
| Thời điểm | Kiểu có/không timezone theo DBMS | Thời điểm tuyệt đối hay giờ địa phương. |
| Trạng thái | `VARCHAR`, enum hoặc bảng danh mục | Miền giá trị và cách mở rộng. |

Không nên nhận tiền dưới dạng chuỗi tự do rồi ép kiểu tùy ý bên trong procedure. Driver nên truyền **tham số có kiểu**; routine vẫn cần kiểm tra điều kiện nghiệp vụ và ràng buộc dữ liệu.

## 9. Function và procedure trong các DBMS phổ biến

Cùng khái niệm nhưng cú pháp, ngôn ngữ thủ tục và khả năng có thể khác đáng kể.

| DBMS | Function | Procedure | Ghi chú |
|---|---|---|---|
| **PostgreSQL** | `CREATE FUNCTION`; có thể trả scalar, record hoặc set/table. Gọi trong biểu thức phù hợp. | `CREATE PROCEDURE`, gọi bằng `CALL`. | Có SQL và PL/pgSQL; procedure có thể điều khiển transaction trong điều kiện nhất định. |
| **MySQL** | `CREATE FUNCTION`, thường dùng trong biểu thức SQL; có giới hạn về câu lệnh được phép. | `CREATE PROCEDURE`, gọi bằng `CALL`. | Có tham số IN/OUT/INOUT; routine có đặc điểm và giới hạn riêng về transaction, binary logging và data access. |
| **SQL Server** | User-defined function scalar hoặc table-valued; dùng trong biểu thức/truy vấn. | Stored procedure, thường gọi bằng `EXEC` hoặc `EXECUTE`. | UDF có giới hạn tác dụng phụ và một số câu lệnh; procedure phù hợp với thao tác. |
| **Oracle Database** | Function trong PL/SQL, có thể được gọi từ SQL nếu đáp ứng điều kiện. | Procedure trong PL/SQL, gọi bằng `EXEC`, `CALL` hoặc block PL/SQL. | Có package để nhóm function/procedure và trạng thái liên quan. |
| **SQLite** | Không có `CREATE FUNCTION` để lưu routine SQL trong file database theo kiểu server DBMS; ứng dụng có thể đăng ký hàm tùy biến qua API. | Không có stored procedure tích hợp tương đương. | Có thể dùng trigger, view và hàm do ứng dụng đăng ký; logic thủ tục thường ở ứng dụng. |

### 9.1. PostgreSQL: function dùng trong SELECT, procedure gọi bằng CALL

Function:

```sql
SELECT shop_lab.calculate_line_total(2, 100000.00);
```

Procedure:

```sql
CALL shop_lab.cancel_pending_order(9001);
```

Hai cách gọi thể hiện rõ mục đích khác nhau. PostgreSQL cho phép function có nhiều kiểu trả về và procedure có tham số đầu ra, nhưng không nên suy ra procedure có thể đặt vào bất kỳ vị trí biểu thức nào trong SQL.

### 9.2. MySQL: stored function và procedure

Ví dụ MySQL về function:

```sql
-- MySQL; ví dụ độc lập
DELIMITER //

CREATE FUNCTION line_total(
    p_quantity INT,
    p_unit_price DECIMAL(18, 2)
)
RETURNS DECIMAL(20, 2)
DETERMINISTIC
NO SQL
RETURN p_quantity * p_unit_price//

DELIMITER ;
```

`DELIMITER` là lệnh của client MySQL thường dùng trong công cụ dòng lệnh để đổi ký tự kết thúc câu lệnh khi định nghĩa routine có dấu chấm phẩy bên trong. Nó **không phải câu lệnh SQL gửi trực tiếp đến server**.

Gọi function:

```sql
SELECT line_total(2, 150000.00);
```

Procedure MySQL:

```sql
DELIMITER //

CREATE PROCEDURE mark_order_cancelled(IN p_order_id BIGINT)
BEGIN
    UPDATE orders
    SET status = 'CANCELLED'
    WHERE order_id = p_order_id
      AND status = 'PENDING_PAYMENT';
END//

DELIMITER ;
```

Gọi:

```sql
CALL mark_order_cancelled(9001);
```

MySQL function có các đặc điểm khai báo như `DETERMINISTIC`, `NO SQL` hoặc `READS SQL DATA`; những khai báo này phải phù hợp với nội dung thật và quy tắc binary logging. Không khai báo `DETERMINISTIC` nếu function thực tế phụ thuộc dữ liệu thay đổi hoặc thời điểm hiện tại.

### 9.3. SQL Server: function và procedure có cách gọi khác

Function scalar minh họa:

```sql
-- SQL Server / T-SQL
CREATE FUNCTION dbo.line_total(
    @quantity INT,
    @unit_price DECIMAL(18, 2)
)
RETURNS DECIMAL(20, 2)
AS
BEGIN
    RETURN @quantity * @unit_price;
END;
GO
```

Gọi function:

```sql
SELECT dbo.line_total(2, 150000.00) AS line_total;
```

Procedure minh họa:

```sql
CREATE PROCEDURE dbo.cancel_pending_order
    @order_id BIGINT
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE dbo.orders
    SET status = 'CANCELLED'
    WHERE order_id = @order_id
      AND status = 'PENDING_PAYMENT';
END;
GO
```

Gọi:

```sql
EXEC dbo.cancel_pending_order @order_id = 9001;
```

`GO` là dấu phân cách batch được công cụ như SQL Server Management Studio/sqlcmd hiểu; nó không phải câu lệnh T-SQL gửi đến engine như một câu SQL thông thường.

SQL Server user-defined function có giới hạn riêng về cập nhật trạng thái database, gọi procedure và tác dụng phụ. Không lấy ví dụ function PostgreSQL có thể thao tác dữ liệu rồi giả định function T-SQL có quyền tương tự.

### 9.4. SQLite: hàm do ứng dụng đăng ký

SQLite không có stored procedure hoặc stored function được tạo bằng `CREATE FUNCTION`/`CREATE PROCEDURE` như các DBMS server kể trên. Tuy nhiên, ứng dụng có thể đăng ký **application-defined SQL function** thông qua API của thư viện SQLite, rồi gọi nó trong truy vấn.

Ví dụ khái niệm:

```sql
-- Chỉ gọi được nếu ứng dụng đã đăng ký hàm calculate_line_total.
SELECT calculate_line_total(quantity, unit_price)
FROM order_items;
```

Định nghĩa hàm nằm trong mã ứng dụng hoặc thư viện được đăng ký vào từng kết nối, không phải routine lưu bền vững trong schema SQLite. Nếu có nhiều tiến trình hoặc kết nối, mỗi kết nối cần đăng ký hàm theo cách thư viện yêu cầu.

## 10. Quyền thực thi và bảo mật

Stored routine có thể trở thành **ranh giới quyền truy cập**. Thay vì cấp ứng dụng quyền trực tiếp cập nhật nhiều bảng, DBA có thể cho phép ứng dụng gọi một procedure được kiểm soát.

### 10.1. GRANT EXECUTE

Ví dụ PostgreSQL:

```sql
GRANT EXECUTE
ON PROCEDURE shop_lab.cancel_pending_order(BIGINT)
TO order_service_role;
```

Và function:

```sql
GRANT EXECUTE
ON FUNCTION shop_lab.calculate_line_total(INTEGER, NUMERIC)
TO order_service_role;
```

Cú pháp chỉ rõ kiểu tham số để xác định routine, đặc biệt khi có overload. Quyền thực thi routine **không tự động giải quyết mọi quyền đọc/ghi**; còn phụ thuộc quyền của routine, chủ sở hữu, security mode và các bảng được truy cập.

### 10.2. Quyền người gọi và quyền chủ sở hữu

Một số DBMS cho phép routine chạy theo quyền người gọi hoặc quyền định nghĩa/chủ sở hữu. PostgreSQL có tùy chọn `SECURITY INVOKER` và `SECURITY DEFINER`; MySQL có `SQL SECURITY DEFINER/INVOKER`; SQL Server có các cơ chế execution context và ownership chaining.

- **Quyền người gọi:** routine thực hiện trong bối cảnh quyền của người gọi theo quy tắc DBMS.
- **Quyền chủ sở hữu/definer:** routine có thể truy cập đối tượng mà người gọi không được truy cập trực tiếp, nếu được cấu hình.

`SECURITY DEFINER` hoặc cơ chế tương tự có thể hữu ích để cấp quyền tối thiểu, nhưng nếu routine không kiểm soát tên đối tượng, tham số và search path đúng cách, nó có thể trở thành **đường nâng quyền**.

### 10.3. Cẩn thận với SQL động

Ví dụ rủi ro:

```text
Nối trực tiếp tên bảng hoặc giá trị do người dùng gửi
vào chuỗi SQL động rồi EXECUTE.
```

Nếu đầu vào chứa ký tự có ý nghĩa SQL, ứng dụng/routine có thể bị SQL injection hoặc truy cập nhầm đối tượng.

Nguyên tắc:

- Dùng **tham số hóa** cho giá trị dữ liệu.
- Với tên bảng/cột hoặc phần cú pháp không thể binding như giá trị, ánh xạ từ **danh sách được cho phép**.
- Trong PostgreSQL, khi dùng `SECURITY DEFINER`, kiểm soát `search_path` và tham chiếu đối tượng có schema rõ ràng.
- Cấp quyền `EXECUTE` theo vai trò tối thiểu cần thiết.
- Không đưa mật khẩu, token hoặc dữ liệu nhạy cảm vào thông báo lỗi và log.

## 11. Lỗi, kết quả và quan sát vận hành

### 11.1. Một routine phải có hợp đồng lỗi rõ ràng

Với procedure `cancel_pending_order`, khi `UPDATE` không thay đổi hàng nào, có thể hiểu theo nhiều khả năng:

- ID đơn không tồn tại.
- Đơn đã thanh toán.
- Đơn đã hủy.
- Đơn đang ở trạng thái không cho phép hủy.

Có thể trả một lỗi tổng quát như ví dụ, hoặc phân biệt chi tiết bằng cách đọc trạng thái hiện tại. **Không nên làm lộ dữ liệu của khách khác** chỉ vì muốn báo lỗi chi tiết cho người không có quyền.

### 11.2. Xử lý lỗi PostgreSQL bằng EXCEPTION

PL/pgSQL có cấu trúc `EXCEPTION`:

```sql
CREATE OR REPLACE PROCEDURE shop_lab.safe_update_order_status(
    IN p_order_id BIGINT,
    IN p_new_status TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    UPDATE shop_lab.orders
    SET status = p_new_status
    WHERE order_id = p_order_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Order % not found', p_order_id;
    END IF;

EXCEPTION
    WHEN check_violation THEN
        RAISE EXCEPTION 'The requested status is not allowed';
END;
$$;
```

Ví dụ giả định bảng có ràng buộc `CHECK` trên trạng thái. Trong PostgreSQL, khối exception có cơ chế subtransaction nội bộ đối với phần thân khối; khi bắt lỗi, những thay đổi trong khối được xử lý theo ngữ nghĩa PL/pgSQL. Không nên dùng bắt lỗi tổng quát để che mọi nguyên nhân và tiếp tục như thể thao tác thành công.

### 11.3. Phân biệt kết quả nghiệp vụ và lỗi kỹ thuật

| Tình huống | Loại kết quả | Hướng xử lý |
|---|---|---|
| Đơn đã ở trạng thái PAID nên không thể hủy | Kết quả nghiệp vụ không cho phép | Trả trạng thái phù hợp; không hoàn kho. |
| ID đơn không tồn tại | Không tìm thấy hoặc không được phép biết | Trả kết quả an toàn theo chính sách API. |
| Vi phạm CHECK/FK/UNIQUE | Lỗi toàn vẹn dữ liệu | Rollback phạm vi giao dịch và ghi nhận mã lỗi. |
| Deadlock hoặc serialization failure | Xung đột đồng thời | Có thể retry toàn bộ giao dịch theo chính sách an toàn. |
| Mất kết nối khi COMMIT | Kết quả có thể chưa rõ với client | Tra cứu bằng idempotency key hoặc định danh nghiệp vụ trước khi thử lại. |
| DBMS không tìm thấy routine | Lỗi triển khai/schema/version | Kiểm tra migration, schema, quyền và phiên bản ứng dụng. |

**Không được coi mọi lỗi routine là cùng một lỗi.** Mã lỗi, SQLSTATE, cách rollback và retry phụ thuộc DBMS.

## 12. Function, procedure, constraint và trigger: chọn đúng công cụ

| Nhu cầu | Công cụ thường phù hợp | Vì sao |
|---|---|---|
| Tính một biểu thức từ đầu vào, ví dụ tiền dòng hàng | Function thuần hoặc logic ứng dụng | Có kết quả rõ và dễ kiểm thử. |
| Truy vấn một tập hàng theo tham số | Table-valued/set-returning function hoặc câu SELECT/repository | Dễ kết hợp với truy vấn khác nếu DBMS hỗ trợ. |
| Thực hiện nhiều bước ghi trong cùng DBMS | Procedure hoặc transaction ở ứng dụng | Có thể đóng gói luồng thao tác và xử lý lỗi. |
| Bảo vệ khóa duy nhất | `UNIQUE`/`PRIMARY KEY` | DBMS bảo vệ mọi đường ghi, không chỉ lời gọi routine. |
| Ngăn giá trị âm | `CHECK` và `NOT NULL` | Quy tắc nằm trực tiếp ở schema. |
| Tự ghi audit khi hàng thay đổi | Trigger hoặc luồng ghi tường minh | Tùy yêu cầu tự động, khả năng truy vết và chi phí. |
| Điều phối API thanh toán, email, dịch vụ khác | Ứng dụng/worker, outbox hoặc saga | Giao dịch DBMS không bao phủ hệ thống ngoài. |
| Báo cáo phức tạp, truy vấn một lần | SELECT/CTE/view hoặc công cụ phân tích | Không nhất thiết cần routine lưu trữ. |

### 12.1. Đừng dùng function thay cho ràng buộc

Giả sử có function `is_valid_quantity(q)` và ứng dụng gọi nó trước khi chèn. Một tiến trình khác ghi trực tiếp vào bảng có thể không gọi function; nếu không có constraint, dữ liệu sai vẫn lọt.

Nếu quy tắc có thể biểu diễn trực tiếp:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

thì khai báo tại bảng thường là hàng rào phù hợp hơn. Function có thể hỗ trợ tái sử dụng phép tính hoặc kiểm tra phức tạp, nhưng không nên thay thế ràng buộc cốt lõi chỉ vì tiện gọi.

### 12.2. Trigger không phải procedure được gọi thủ công

Trigger được kích hoạt khi có sự kiện như `INSERT`, `UPDATE` hoặc `DELETE`, theo cách DBMS hỗ trợ. Procedure được gọi rõ ràng bởi ứng dụng hoặc một routine khác.

Ví dụ khái niệm:

- Trigger ghi dấu thời điểm cập nhật khi bất kỳ ứng dụng nào sửa bảng.
- Procedure `cancel_order` thực hiện hành động hủy đơn khi ứng dụng yêu cầu.
- Function `calculate_total` trả kết quả để truy vấn sử dụng.

Có thể kết hợp các đối tượng, nhưng quá nhiều logic ẩn trong trigger và procedure làm khó xác định **một thao tác ghi thực sự đã thay đổi những gì**.

## 13. Hiệu năng và cách kiểm tra routine

### 13.1. Stored routine không tự động nhanh hơn SQL trực tiếp

Routine có thể giảm số lần round-trip giữa ứng dụng và DBMS khi gom nhiều bước. Nhưng:

- Function gọi cho từng hàng trong một truy vấn lớn có thể gây chi phí tính toán hoặc gọi hàm lặp lại.
- Procedure có thể chứa truy vấn thiếu chỉ mục hoặc đọc quá nhiều hàng.
- Routine lồng nhiều routine khác làm kế hoạch và luồng thực thi khó theo dõi.
- Một routine có thể trở thành điểm tranh chấp nếu nhiều giao dịch cùng cập nhật một hàng hoặc tài nguyên.
- Việc lưu logic trong DBMS không tự bảo đảm cache, kế hoạch hoặc thống kê luôn phù hợp.

**Đo trước và sau** bằng dữ liệu đại diện, kế hoạch thực thi, số lần gọi, thời gian p50/p95/p99, CPU/I/O, khóa chờ và deadlock.

### 13.2. Function trong truy vấn nhiều hàng

Ví dụ:

```sql
SELECT oi.order_id,
       oi.line_no,
       shop_lab.calculate_line_total(
           oi.quantity,
           oi.unit_price_at_order
       ) AS line_total
FROM shop_lab.order_items AS oi;
```

Function được gọi theo từng hàng kết quả. Với vài chục hàng, chi phí có thể không đáng kể; với hàng chục triệu dòng, phải đo. Nếu phép tính đơn giản và chỉ dùng một lần, biểu thức trực tiếp:

```sql
SELECT order_id,
       line_no,
       quantity * unit_price_at_order AS line_total
FROM shop_lab.order_items;
```

có thể dễ đọc hoặc tối ưu hơn. Function đáng dùng khi phép tính có ý nghĩa tái sử dụng, hợp đồng rõ và chi phí được kiểm chứng.

### 13.3. Đo procedure nhiều bước

Với procedure tạo đơn, đo:

- Số câu SQL được thực hiện.
- Số hàng đọc/cập nhật.
- Thời gian chờ khóa và số deadlock.
- Thời gian giữ transaction mở.
- Tỷ lệ rollback và lỗi nghiệp vụ.
- Tỷ lệ retry và kết quả sau retry.
- Tác động tới các truy vấn đọc khác.

Một procedure thực hiện nhiều thao tác trong một lần gọi có thể giảm round-trip, nhưng nếu giữ khóa lâu vì xử lý logic không cần thiết, nó có thể làm throughput giảm.

## 14. Kiểm thử function và procedure

### 14.1. Kiểm thử function bằng bảng đầu vào – đầu ra

Với `calculate_line_total(quantity, unit_price)`:

| quantity | unit_price | Kết quả kỳ vọng |
|---:|---:|---:|
| 1 | 100000.00 | 100000.00 |
| 3 | 125000.00 | 375000.00 |
| 0 | 100000.00 | 0 theo phép tính thuần; nhưng bảng nghiệp vụ có thể cấm số lượng 0. |
| 2 | 0.00 | 0.00 |
| `NULL` | 100000.00 | `NULL` do `STRICT` trong PostgreSQL. |
| 2 | `NULL` | `NULL` do `STRICT` trong PostgreSQL. |

Chú ý: function toán học có thể tính `0`, trong khi ràng buộc bảng cấm số lượng 0. **Kiểm thử function và kiểm thử ràng buộc bảng là hai việc riêng**.

### 14.2. Kiểm thử procedure với trạng thái hợp lệ và không hợp lệ

Với `cancel_pending_order`, cần thử:

| Trạng thái trước gọi | Hành động | Kết quả mong đợi |
|---|---|---|
| Đơn PENDING_PAYMENT | Gọi hủy một lần | Chuyển sang CANCELLED. |
| Đơn CANCELLED | Gọi hủy lại | Không thay đổi; trả kết quả/lỗi theo hợp đồng. |
| Đơn PAID | Gọi hủy | Không hủy theo procedure này. |
| ID không tồn tại | Gọi hủy | Không có hàng bị sửa; trả lỗi phù hợp. |
| Cập nhật lỗi do constraint | Gọi hủy | Giao dịch xử lý lỗi đúng, không để dữ liệu dở dang. |

Nếu procedure hoàn kho, phải kiểm tra **không cộng tồn kho hai lần khi hủy lặp**. Điều kiện chuyển trạng thái và thao tác hoàn kho cần cùng một giao dịch.

### 14.3. Kiểm thử rollback

Một ca quan trọng: procedure thực hiện bước A thành công, bước B gây lỗi. Cần xác minh cả A và B có rollback đúng theo hợp đồng hay không.

Ví dụ quy trình tạo đơn:

1. Trừ tồn kho.
2. Chèn đơn.
3. Chèn các dòng đơn.
4. Một dòng vi phạm FK.
5. Giao dịch rollback.

Kết quả đúng theo thiết kế “tất cả hoặc không” là **tồn kho trở về trước thao tác và không có đơn dở dang được xác nhận**. Nếu ứng dụng chia thành nhiều giao dịch hoặc có ngoại tác bên ngoài, cần kiểm tra thêm cơ chế bù trừ.

### 14.4. Kiểm thử đồng thời và idempotency

- Hai yêu cầu cùng xác nhận một đơn: chỉ một lần chuyển trạng thái hợp lệ.
- Hai yêu cầu cùng hủy đơn: không hoàn kho hai lần.
- Cùng request key được gửi lại sau timeout: không tạo hai đơn.
- Hai giao dịch cùng cập nhật sản phẩm cuối cùng: không bán vượt số lượng.
- Một transaction bị deadlock: retry toàn bộ thao tác theo quy tắc, không chạy lặp ngoại tác không idempotent.

## 15. Triển khai, versioning và quản lý quyền

Stored routine là một phần schema nên cần được quản lý giống bảng và chỉ mục:

1. Đặt routine trong schema có tên rõ ràng.
2. Đặt tên theo động từ/hành động hoặc ý nghĩa kết quả, ví dụ `calculate_line_total`, `cancel_pending_order`.
3. Ghi rõ tham số, kiểu dữ liệu, giá trị trả về, tác dụng phụ và hợp đồng lỗi.
4. Lưu định nghĩa trong hệ thống quản lý mã nguồn và migration.
5. Kiểm tra thứ tự triển khai: bảng/ràng buộc cần có trước routine tham chiếu chúng.
6. Cấp quyền tối thiểu cho role gọi routine.
7. Chạy kiểm thử trước và sau migration, đặc biệt khi thay đổi signature hoặc return type.
8. Theo dõi thời gian thực thi, lỗi, số lần gọi và deadlock.

### 15.1. Thay đổi chữ ký function

Một function có tên `calculate_total` nhưng đổi kiểu tham số hoặc kiểu trả về có thể ảnh hưởng tới câu truy vấn và routine gọi nó. PostgreSQL hỗ trợ overload function theo tên và kiểu tham số, nhưng việc thay đổi return type thường cần cách migration phù hợp; không nên giả định `CREATE OR REPLACE FUNCTION` thay được mọi thay đổi.

Cần kiểm tra:

- Các câu SQL đang gọi function.
- View, trigger, function/procedure khác phụ thuộc.
- Quyền `EXECUTE` theo signature.
- Ứng dụng cũ có đang gọi phiên bản cũ không.
- Migration có thể triển khai theo giai đoạn hay cần đổi đồng thời.

### 15.2. Xóa routine

Khi không còn dùng, có thể xóa routine bằng cú pháp DBMS hỗ trợ. Ví dụ PostgreSQL:

```sql
DROP FUNCTION IF EXISTS shop_lab.calculate_line_total(INTEGER, NUMERIC);
DROP PROCEDURE IF EXISTS shop_lab.cancel_pending_order(BIGINT);
```

Với function có overload, PostgreSQL cần xác định kiểu tham số để biết chính xác routine cần xóa. Không dùng `CASCADE` chỉ để bỏ qua lỗi dependency nếu chưa kiểm kê view, routine khác và ứng dụng phụ thuộc.

## 16. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng procedure ở vị trí biểu thức `SELECT` | Cú pháp không phù hợp; procedure không trả giá trị như function theo DBMS. | Chọn function hoặc gọi procedure riêng. |
| Dùng function để ẩn một quy trình ghi phức tạp | Tác dụng phụ khó nhận biết, khác biệt DBMS và tối ưu. | Dùng procedure hoặc giao dịch ở ứng dụng khi phù hợp. |
| Function đánh dấu `IMMUTABLE` dù đọc bảng/thời gian | DBMS có thể tối ưu dựa trên khai báo sai, dẫn đến kết quả không đúng. | Chọn volatility đúng với phụ thuộc thật. |
| Cho rằng function luôn không thể ghi dữ liệu | Bỏ qua khác biệt giữa DBMS; PostgreSQL có function có tác dụng phụ. | Kiểm tra giới hạn sản phẩm và tránh side effect khi dùng như biểu thức. |
| Procedure tự `COMMIT` không theo hợp đồng | Bên gọi mất quyền kiểm soát giao dịch hoặc không tương thích DBMS. | Xác định rõ caller hay routine sở hữu transaction. |
| Bắt mọi lỗi rồi bỏ qua | Dữ liệu có thể ở trạng thái không như ứng dụng kỳ vọng. | Chỉ xử lý lỗi dự kiến, còn lỗi khác phải truyền lên. |
| Dùng routine thay constraint | Luồng ghi trực tiếp khác có thể bỏ qua kiểm tra. | Bảo vệ quy tắc cốt lõi bằng constraint và quyền. |
| Cấp quyền EXECUTE quá rộng | Người dùng có thể gọi thao tác vượt phạm vi. | Role riêng, quyền tối thiểu, kiểm soát definer/invoker. |
| Ghép SQL động từ đầu vào | SQL injection hoặc truy cập nhầm đối tượng. | Binding tham số và allowlist cho tên đối tượng. |
| Gọi function cho hàng triệu hàng mà chưa đo | Tốn CPU hoặc gây kế hoạch truy vấn không mong muốn. | So sánh với biểu thức trực tiếp và đo thực tế. |
| Procedure hoàn kho trước khi xác nhận hủy | Có thể hoàn hàng hai lần hoặc hoàn đơn đã thanh toán. | Chuyển trạng thái có điều kiện và hoàn kho trong cùng transaction. |
| Nghĩ SQLite có stored procedure như PostgreSQL | Migration routine không chạy được. | Đưa logic vào ứng dụng hoặc dùng khả năng SQLite thực sự hỗ trợ. |

## 17. Checklist chọn function hay procedure

Trước khi tạo routine, hãy trả lời:

1. **Kết quả cần là gì?** Một giá trị, tập hàng, trạng thái hay một thao tác?
2. **Logic có tác dụng phụ không?** Chỉ tính toán/đọc dữ liệu hay sửa một hay nhiều bảng?
3. **Nơi gọi là đâu?** Trong `SELECT`, view, trigger, API hay job?
4. **Ai sở hữu giao dịch?** Caller, routine hay quy trình phối hợp bên ngoài?
5. **Điều kiện toàn vẹn nào phải luôn đúng?** Có thể dùng PK/FK/UNIQUE/CHECK/NOT NULL không?
6. **Lỗi được biểu diễn thế nào?** Exception, return code, OUT parameter hay tập kết quả?
7. **Ai được phép gọi?** Role nào cần `EXECUTE` và routine chạy theo quyền nào?
8. **DBMS nào hỗ trợ?** Cú pháp, ngôn ngữ, khả năng trả tập hàng, điều khiển transaction có khác không?
9. **Có cần tái sử dụng thật không?** Một câu SQL đơn giản chỉ dùng một lần có cần tạo routine?
10. **Đo và kiểm thử thế nào?** Dữ liệu thường, biên, lỗi, đồng thời, rollback và hiệu năng.

### Ma trận lựa chọn nhanh

| Nếu nhu cầu là... | Bắt đầu xem xét... |
|---|---|
| Tính một giá trị có đầu vào/đầu ra rõ | Function. |
| Trả tập hàng theo tham số | Table-valued/set-returning function hoặc SELECT có tham số. |
| Cập nhật nhiều bảng trong một quy trình | Procedure hoặc transaction ở lớp ứng dụng. |
| Bảo vệ dữ liệu không hợp lệ ở mọi đường ghi | Constraint. |
| Tự phản ứng với mọi thay đổi hàng | Trigger, nếu tính tự động và tác động phụ được quản lý rõ. |
| Gọi nhiều dịch vụ ngoài DBMS | Ứng dụng/worker với outbox hoặc saga; không chỉ stored procedure. |
| Logic nhỏ, chỉ dùng một lần | Câu SQL trực tiếp có thể đơn giản hơn. |

## 18. Bài tập tình huống

**Tình huống 1 — Tính thành tiền.** Nhiều màn hình cần tính `quantity × unit_price` với cùng quy tắc. Nên cân nhắc function hay procedure?

**Gợi ý:** function phù hợp vì kết quả là một giá trị được dùng trong biểu thức/truy vấn. Nếu phép tính rất đơn giản và chỉ dùng một nơi, biểu thức SQL trực tiếp cũng có thể đủ.

**Tình huống 2 — Xác nhận đơn.** Một thao tác cần kiểm tra trạng thái, cập nhật đơn và ghi lịch sử thay đổi. Nên dùng function hay procedure?

**Gợi ý:** procedure thường phù hợp với một thao tác có tác dụng phụ và nhiều bước; cần đặt các thay đổi trong giao dịch và xác định caller sở hữu commit.

**Tình huống 3 — Function bị khai báo IMMUTABLE.** Function đọc `products.current_price` nhưng được đánh dấu `IMMUTABLE`. Giá sản phẩm đổi mà kết quả vẫn bị tối ưu dựa trên giả định cũ. Lỗi nằm ở đâu?

**Gợi ý:** khai báo volatility không đúng. Function phụ thuộc dữ liệu bảng không phải immutable chỉ vì cùng một tham số có vẻ thường cho kết quả giống nhau.

**Tình huống 4 — Procedure tự commit.** Ứng dụng mở transaction, gọi procedure có `COMMIT` bên trong, rồi muốn rollback toàn bộ nếu bước sau lỗi. Có thể giả định rollback bao gồm cả phần procedure đã commit không?

**Gợi ý:** không. Sau commit, thay đổi đã được xác nhận theo transaction đó. Phải thống nhất ranh giới transaction và khả năng điều khiển giao dịch của DBMS.

**Tình huống 5 — Dùng function thay CHECK.** Ứng dụng gọi function kiểm tra số lượng dương trước khi INSERT, nhưng một batch import ghi trực tiếp vào bảng. Điều gì có thể xảy ra?

**Gợi ý:** batch import có thể bỏ qua function. Dùng `NOT NULL` và `CHECK (quantity > 0)` trên bảng để bảo vệ mọi đường ghi.

**Tình huống 6 — Hủy đơn hai lần.** Procedure hủy đơn thực hiện cộng tồn kho trước, sau đó mới cập nhật trạng thái. Hai yêu cầu hủy đến gần như đồng thời. Rủi ro gì?

**Gợi ý:** có thể cộng tồn kho hai lần. Chuyển trạng thái có điều kiện và chỉ hoàn kho khi đúng một giao dịch chuyển thành công, tất cả trong cùng transaction.

**Tình huống 7 — SQLite.** Nhóm muốn tạo `CREATE PROCEDURE cancel_order ...` trong file SQLite. Có khả thi theo cơ chế stored procedure tích hợp không?

**Gợi ý:** không. SQLite không có stored procedure tích hợp như PostgreSQL/MySQL/SQL Server. Có thể đặt logic trong ứng dụng và đăng ký hàm tùy biến qua API khi cần biểu thức SQL.

**Tình huống 8 — Quyền thực thi.** Ứng dụng cần hủy đơn qua procedure nhưng không nên được cập nhật trực tiếp mọi bảng. Cần xem xét gì?

**Gợi ý:** role riêng chỉ có quyền cần thiết, `EXECUTE` trên procedure, quyền chủ sở hữu/người gọi và cách procedure truy cập bảng. Nếu dùng definer, kiểm soát search path, SQL động và tham số.

**Tình huống 9 — Function chạy trên nhiều hàng.** Một truy vấn gọi function cho 20 triệu dòng. Function chỉ nhân hai số. Có nên giữ function vì đã tái sử dụng?

**Gợi ý:** đo chi phí gọi và kế hoạch; biểu thức trực tiếp có thể đơn giản hơn. Tái sử dụng không tự động đồng nghĩa hiệu năng tốt hơn.

**Tình huống 10 — MySQL delimiter.** Một người thấy `DELIMITER //` trong script tạo procedure và gửi nguyên câu đó qua JDBC đến server. Vì sao có thể lỗi?

**Gợi ý:** `DELIMITER` là lệnh của client dòng lệnh MySQL, không phải SQL server command. Driver cần gửi định nghĩa routine theo cách thư viện hỗ trợ, không gửi lệnh client này như câu SQL.

**Tình huống 11 — SQL Server UDF.** Nhóm chuyển function PostgreSQL có câu UPDATE trong thân hàm sang SQL Server UDF và gặp giới hạn. Có phải SQL Server thiếu function không?

**Gợi ý:** không. SQL Server có scalar và table-valued function nhưng giới hạn tác dụng phụ/ghi dữ liệu khác PostgreSQL. Cân nhắc procedure hoặc logic ứng dụng.

**Tình huống 12 — Gửi email từ procedure.** Procedure cập nhật đơn rồi gọi dịch vụ email; giao dịch DBMS rollback sau đó. Email đã gửi có tự biến mất không?

**Gợi ý:** không. Ngoại tác bên ngoài không thuộc transaction DBMS. Cân nhắc ghi outbox cùng giao dịch rồi worker gửi sau commit, có retry và idempotency.

## Tổng kết

**Stored function** phù hợp khi cần một kết quả có tên — một giá trị hoặc tập hàng — có thể được gọi trong ngữ cảnh SQL mà DBMS hỗ trợ. **Stored procedure** phù hợp khi cần gọi một thao tác có chủ đích, thường gồm nhiều bước đọc/ghi, xử lý lỗi và phối hợp trong phạm vi cơ sở dữ liệu.

Hai loại routine giúp tái sử dụng logic và đặt một phần quy tắc gần dữ liệu, nhưng **không thay thế khóa, ràng buộc, giao dịch, quyền truy cập hoặc quy trình tích hợp bên ngoài**. Khả năng của function và procedure khác nhau đáng kể giữa PostgreSQL, MySQL, SQL Server, Oracle và SQLite; đặc biệt ở tác dụng phụ, tham số, điều khiển transaction và cách gọi.

Trước khi tạo routine, hãy xác định **đầu vào, đầu ra, tác dụng phụ, ranh giới giao dịch, hợp đồng lỗi và quyền thực thi**. Viết routine vừa đủ, quản lý bằng migration, kiểm thử trường hợp đúng/sai và đo trên workload thực tế. Đó là cách dùng hàm và thủ tục lưu trữ để hỗ trợ ứng dụng mà vẫn giữ được tính toàn vẹn và khả năng vận hành của cơ sở dữ liệu.

