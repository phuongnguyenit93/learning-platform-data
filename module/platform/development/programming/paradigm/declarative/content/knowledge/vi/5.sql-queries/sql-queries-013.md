# INSERT, UPDATE, DELETE: tính khai báo đi cùng tác dụng thay đổi dữ liệu

SQL thường được giới thiệu như một ngôn ngữ khai báo vì người viết mô tả **dữ liệu nào cần truy vấn hoặc trạng thái dữ liệu nào cần thay đổi**, còn hệ quản trị cơ sở dữ liệu lựa chọn kế hoạch thực thi. Đặc tính này không chỉ xuất hiện ở `SELECT`. Các câu lệnh `INSERT`, `UPDATE` và `DELETE` cũng cho phép mô tả thay đổi theo tập hợp bản ghi, thay vì tự viết vòng lặp để đọc rồi sửa từng dòng.

Tuy nhiên, DML (Data Manipulation Language) có một điểm cần chú ý: câu lệnh vừa mô tả tập dữ liệu đích, vừa tạo ra tác dụng phụ có thể quan sát được. Một `UPDATE` có thể đổi trạng thái của hàng nghìn dòng; một `DELETE` có thể kích hoạt ràng buộc khóa ngoại hoặc trigger; một `INSERT` có thể tạo dữ liệu làm thay đổi kết quả của các truy vấn sau đó. Vì vậy, cần hiểu đồng thời ngữ nghĩa khai báo, phạm vi tác động, transaction, đồng thời và cách kiểm soát side effect.

## 1. DML vẫn có tính khai báo

### Mô tả tập bản ghi cần thay đổi

Giả sử cần tăng giá bán của các sản phẩm thuộc một nhóm lên 5%. Ta có thể mô tả trực tiếp tập hàng cần cập nhật:

```sql
UPDATE products
SET price = price * 1.05
WHERE category_id = :category_id
  AND active = TRUE;
```

Người viết nêu bảng đích, biểu thức giá trị mới và điều kiện chọn hàng. Cơ sở dữ liệu quyết định cách tìm các hàng phù hợp, có dùng chỉ mục hay không, đọc/ghi trang dữ liệu theo thứ tự nào và sử dụng kế hoạch vật lý nào. Ta không cần tự viết vòng lặp để lấy từng sản phẩm, nhân giá rồi ghi lại từng dòng.

Một cách viết mệnh lệnh tương đương về ý tưởng có thể là:

```text
for each product in products:
    if product.category_id == category_id and product.active:
        product.price = product.price * 1.05
        save(product)
```

Hai cách viết có khác biệt lớn về mức trừu tượng. SQL thể hiện điều kiện và phép biến đổi trên tập dữ liệu; engine xử lý việc tìm hàng và thực hiện cập nhật. Cách viết mệnh lệnh tự nêu trình tự duyệt, kiểm tra và lưu. Dù vậy, SQL vẫn phải thực hiện thao tác ghi thật sự; tính khai báo không làm mất tác dụng phụ.

### Phép biến đổi trên tập hợp

Với `INSERT`, ta chỉ ra các hàng cần thêm. Với `UPDATE`, ta chỉ ra tập hàng và giá trị mới. Với `DELETE`, ta chỉ ra tập hàng cần xóa. Phạm vi có thể là một hàng, nhiều hàng hoặc không có hàng nào.

| Lệnh | Ý định được mô tả | Tác dụng chính |
|---|---|---|
| `INSERT` | Những hàng và giá trị cần đưa vào bảng | Tạo hàng mới |
| `UPDATE` | Những hàng cần chọn và biểu thức giá trị mới | Thay đổi hàng hiện có |
| `DELETE` | Những hàng cần chọn để loại khỏi bảng | Xóa hàng khỏi bảng |

Một câu lệnh DML có thể tác động lên nhiều hàng trong một thao tác logic. Kết quả không phụ thuộc vào thứ tự các hàng được duyệt nội bộ, trừ khi ngữ nghĩa cụ thể của lệnh hoặc hệ quản trị quy định điều khác. Không nên dựa vào thứ tự vật lý của hàng trong bảng.

### Tính khai báo không đồng nghĩa với tính thuần

Một biểu thức thuần chỉ tính kết quả từ đầu vào mà không làm thay đổi trạng thái bên ngoài. DML không phải phép tính thuần: nó thay đổi trạng thái cơ sở dữ liệu. `UPDATE` có thể kích hoạt trigger; `DELETE` có thể gây cascade; `INSERT` có thể vi phạm unique constraint; mọi lệnh đều có thể chờ khóa hoặc thất bại vì xung đột đồng thời.

Vì vậy, nên xem DML là **mô tả khai báo của một thay đổi có tác dụng phụ**. Ta được lợi từ việc mô tả tập đích và để engine tối ưu cách thực thi, nhưng vẫn cần kiểm soát ranh giới transaction, quyền ghi và những hệ quả kéo theo.

## 2. INSERT: mô tả các hàng cần tạo

### INSERT với danh sách giá trị

Hình thức cơ bản của `INSERT` là chỉ rõ bảng, các cột và giá trị tương ứng:

```sql
INSERT INTO customers (customer_id, full_name, status)
VALUES (:customer_id, :full_name, 'ACTIVE');
```

Nêu rõ danh sách cột giúp câu lệnh không phụ thuộc vào thứ tự cột vật lý trong bảng. Tham số như `:customer_id` và `:full_name` nên được bind bằng prepared statement; không ghép trực tiếp dữ liệu người dùng vào chuỗi SQL.

Một lệnh có thể thêm nhiều hàng:

```sql
INSERT INTO product_tags (product_id, tag)
VALUES
  (101, 'featured'),
  (102, 'sale'),
  (103, 'new');
```

Đây là một câu lệnh chèn nhiều hàng. Cú pháp nhiều bộ giá trị được hỗ trợ rộng rãi, nhưng chi tiết giới hạn số hàng và tham số phụ thuộc hệ quản trị.

### INSERT ... SELECT

Khi dữ liệu mới được suy ra từ dữ liệu hiện có, có thể dùng `INSERT ... SELECT`:

```sql
INSERT INTO archived_orders (order_id, customer_id, total_amount, archived_at)
SELECT order_id, customer_id, total_amount, CURRENT_TIMESTAMP
FROM orders
WHERE status = 'COMPLETED'
  AND completed_at < :cutoff_time;
```

Lệnh này mô tả tập hàng cần sao chép sang bảng lưu trữ. Engine thực hiện truy vấn nguồn và thao tác ghi theo kế hoạch phù hợp. Cần kiểm tra rằng kiểu dữ liệu, số cột và ý nghĩa từng cột ở hai phía tương thích.

Nếu mục tiêu là chuyển hàng từ bảng này sang bảng khác rồi xóa nguồn, hãy xem xét transaction bao quanh cả hai thao tác. Nếu chỉ chạy câu `INSERT` trên mà không xóa nguồn, đó là sao chép; nếu cần chuyển, quy trình phải xác định rõ thời điểm và điều kiện xóa để tránh mất hoặc nhân đôi dữ liệu.

### Giá trị mặc định và generated values

Một số cột có `DEFAULT`, identity/sequence hoặc được hệ quản trị sinh tự động. Khi muốn dùng mặc định, có thể bỏ cột đó khỏi danh sách `INSERT` hoặc dùng từ khóa `DEFAULT` nếu dialect hỗ trợ trong ngữ cảnh cụ thể.

```sql
INSERT INTO audit_events (event_type, actor_id)
VALUES ('CUSTOMER_CREATED', :actor_id);
```

Ở đây, các cột không được liệt kê có thể nhận giá trị mặc định, giá trị sinh tự động hoặc `NULL` tùy schema. Không nên giả định cột bị bỏ qua luôn nhận `NULL`; cần đọc định nghĩa schema và constraint.

### Upsert: thêm mới hoặc xử lý khi trùng khóa

Một số nghiệp vụ cần “nếu chưa có thì thêm, nếu đã có thì cập nhật”. Đây thường được gọi là upsert. Cú pháp khác nhau giữa hệ quản trị. Ví dụ PostgreSQL:

```sql
INSERT INTO customer_preferences (customer_id, language_code)
VALUES (:customer_id, :language_code)
ON CONFLICT (customer_id)
DO UPDATE SET language_code = EXCLUDED.language_code;
```

`ON CONFLICT` ở đây dựa vào unique constraint/index được chỉ định. Hệ quản trị khác có thể dùng cú pháp khác, chẳng hạn `MERGE` hoặc `ON DUPLICATE KEY UPDATE`; không nên sao chép nguyên câu lệnh giữa các dialect mà chưa kiểm tra ngữ nghĩa.

Upsert không tự giải quyết mọi xung đột nghiệp vụ. Cần xác định trường nào được ghi đè, trường nào cần giữ lại, cách xử lý phiên bản cũ và liệu cập nhật có phải chỉ xảy ra khi dữ liệu nguồn mới hơn hay không. Cũng cần kiểm tra tác dụng của trigger và số hàng bị ảnh hưởng.

## 3. UPDATE: chọn hàng và mô tả giá trị mới

### WHERE xác định phạm vi tác động

Một `UPDATE` thường có ba phần:

1. Bảng cần thay đổi.
2. Biểu thức gán giá trị cho từng cột.
3. Điều kiện `WHERE` xác định hàng nào được cập nhật.

Ví dụ:

```sql
UPDATE orders
SET status = 'EXPIRED',
    updated_at = CURRENT_TIMESTAMP
WHERE status = 'PENDING'
  AND expires_at < CURRENT_TIMESTAMP;
```

Ý định là chuyển các đơn đang chờ đã quá hạn sang trạng thái hết hạn. Câu lệnh không yêu cầu cập nhật mọi hàng; điều kiện lọc xác định đúng tập đích. Nếu bỏ `WHERE`, hệ quản trị sẽ cập nhật mọi hàng trong bảng theo biểu thức `SET`.

Điều kiện phải thể hiện chính sách nghiệp vụ, không chỉ là một bộ lọc thuận tiện. Ví dụ `status = 'PENDING'` giúp tránh ghi đè đơn đã thanh toán hoặc đã hủy. Nếu quy tắc còn phụ thuộc phiên bản bản ghi, có thể thêm `version = :expected_version` để tránh ghi đè thay đổi mới của tiến trình khác.

### Cập nhật dựa trên giá trị hiện tại

Biểu thức `SET` có thể dùng giá trị cũ của hàng:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;
```

Điều kiện kiểm tra tồn kho và phép trừ được thực hiện trong cùng câu lệnh. Nếu chỉ còn ít hàng hơn số lượng yêu cầu, không hàng nào được cập nhật. Ứng dụng cần kiểm tra số hàng bị ảnh hưởng để biết thao tác có thành công theo ý định hay không.

Đây thường an toàn hơn quy trình đọc số lượng vào ứng dụng, tính số mới rồi ghi lại, bởi quy trình đọc-tính-ghi tách rời có thể bị một giao dịch khác thay đổi tồn kho ở giữa. Dù vậy, hành vi khóa và mức cô lập vẫn phụ thuộc hệ quản trị; cần hiểu isolation level và xử lý xung đột phù hợp.

### UPDATE từ dữ liệu khác

Một số hệ quản trị hỗ trợ `UPDATE ... FROM` hoặc cú pháp join trong `UPDATE`; cú pháp và ngữ nghĩa có khác biệt. Một cách biểu đạt có tính di động hơn là dùng subquery tương quan khi phù hợp:

```sql
UPDATE products p
SET price = (
    SELECT pr.new_price
    FROM price_updates pr
    WHERE pr.product_id = p.product_id
)
WHERE EXISTS (
    SELECT 1
    FROM price_updates pr
    WHERE pr.product_id = p.product_id
);
```

Ví dụ này giả định `price_updates` có tối đa một hàng cho mỗi `product_id`. Nếu subquery trả nhiều hàng, nhiều hệ quản trị sẽ báo lỗi. Nếu nguồn có nhiều mức giá, đặc tả phải định nghĩa cách chọn một hàng, chẳng hạn theo phiên bản mới nhất với tiêu chí phụ xác định. Không nên dựa vào một hàng bất kỳ.

### Giá trị NULL trong UPDATE

Gán `NULL` là một thay đổi có ý nghĩa riêng:

```sql
UPDATE customers
SET phone_number = NULL
WHERE customer_id = :customer_id;
```

Lệnh này xóa giá trị điện thoại đã lưu khỏi cột (nếu schema cho phép null). Nó không giống gán chuỗi rỗng `''`, chuỗi `'NULL'` hay giữ nguyên giá trị. Nếu cột có `NOT NULL`, câu lệnh có thể thất bại. Đặc tả cần phân biệt “xóa thông tin”, “chưa biết thông tin” và “người dùng không cung cấp thay đổi”.

## 4. DELETE: mô tả tập hàng cần loại bỏ

### DELETE có điều kiện

Ví dụ xóa các phiên đăng nhập đã hết hạn:

```sql
DELETE FROM sessions
WHERE expires_at < CURRENT_TIMESTAMP;
```

`WHERE` xác định tập hàng bị xóa. Nếu bỏ điều kiện, câu lệnh xóa toàn bộ hàng trong bảng. Vì vậy, điều kiện xóa cần được rà soát đặc biệt kỹ, nhất là khi thao tác chạy trên dữ liệu thật hoặc theo lịch tự động.

### Xóa có liên quan đến khóa ngoại

Một hàng có thể được tham chiếu bởi bảng khác. Khi xóa, hệ quản trị có thể:

- Từ chối thao tác vì vi phạm foreign key.
- Xóa các hàng con nếu constraint được khai báo `ON DELETE CASCADE`.
- Đặt khóa ngoại của hàng con thành `NULL` nếu được khai báo `ON DELETE SET NULL`.
- Áp dụng hành vi khác theo cấu hình constraint hoặc trigger.

Do đó, `DELETE FROM customers WHERE customer_id = ...` có thể ảnh hưởng đến dữ liệu ở các bảng khác. Trước khi dùng cascade, cần hiểu phạm vi và bảo đảm chính sách lưu trữ, kiểm toán và quyền riêng tư cho phép.

### DELETE và soft delete

Nhiều hệ thống không xóa vật lý ngay mà đánh dấu bản ghi đã xóa:

```sql
UPDATE customers
SET deleted_at = CURRENT_TIMESTAMP,
    status = 'DELETED'
WHERE customer_id = :customer_id
  AND deleted_at IS NULL;
```

Đây thường được gọi là soft delete. Dữ liệu vẫn tồn tại để hỗ trợ khôi phục, kiểm toán hoặc giữ liên kết. Nhưng mọi truy vấn đọc cần biết có lọc `deleted_at IS NULL` hay không. Nếu không thống nhất, dữ liệu đã xóa mềm vẫn có thể xuất hiện trong báo cáo hoặc được dùng để xử lý tiếp.

Soft delete không tự đáp ứng mọi yêu cầu xóa dữ liệu. Nếu chính sách yêu cầu xóa hoặc ẩn danh thực sự, cần có quy trình xóa/ẩn danh phù hợp, gồm dữ liệu liên quan, bản sao, log và thời hạn lưu trữ.

### DELETE khác TRUNCATE

`DELETE` là DML xóa hàng theo điều kiện. `TRUNCATE` là lệnh khác, thường được xếp vào nhóm DDL hoặc lệnh quản trị dữ liệu tùy hệ quản trị. `TRUNCATE` thường xóa nhanh toàn bộ dữ liệu trong bảng và có quy tắc riêng về trigger, identity, khóa và khả năng rollback. Không thay `DELETE` bằng `TRUNCATE` chỉ vì muốn xóa nhanh; hãy kiểm tra dialect và mục tiêu chính xác.

## 5. Tác dụng phụ và các ràng buộc dữ liệu

### Constraint bảo vệ bất biến

Schema có thể định nghĩa các quy tắc để ngăn trạng thái không hợp lệ:

- `PRIMARY KEY` bảo đảm khóa chính duy nhất và không null.
- `UNIQUE` giới hạn trùng lặp theo một hoặc nhiều cột.
- `NOT NULL` yêu cầu cột có giá trị.
- `CHECK` kiểm tra điều kiện trên hàng.
- `FOREIGN KEY` bảo đảm quan hệ tham chiếu hợp lệ.

Ví dụ:

```sql
CREATE TABLE inventory (
  product_id BIGINT PRIMARY KEY,
  available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0)
);
```

Sau khi có constraint, một câu `UPDATE` làm số lượng tồn kho âm sẽ bị từ chối. Constraint là lớp bảo vệ ở cấp dữ liệu, áp dụng cho nhiều ứng dụng cùng ghi vào bảng. Không nên chỉ dựa vào kiểm tra ở giao diện hoặc service vì các đường ghi khác có thể bỏ qua chúng.

### Trigger và các thay đổi gián tiếp

Trigger có thể chạy khi `INSERT`, `UPDATE` hoặc `DELETE` xảy ra. Chẳng hạn, trigger ghi lịch sử thay đổi, cập nhật bảng tổng hợp hoặc kiểm tra chính sách. Vì vậy, số lượng hàng mà câu lệnh trực tiếp tác động không nhất thiết bằng toàn bộ số hàng hoặc hệ quả phát sinh trong cơ sở dữ liệu.

Trigger có thể hữu ích để giữ bất biến ở cấp database, nhưng cũng làm hành vi DML khó quan sát nếu logic bị phân tán. Cần ghi nhận trigger nào tồn tại, chúng có sửa bảng khác hay không, có thể gọi hàm nào và có ảnh hưởng đến thời gian khóa không.

Không nên dùng trigger để âm thầm thực hiện tác dụng phụ bên ngoài không được transaction quản lý, ví dụ gửi email trực tiếp. Nếu transaction rollback sau khi email đã gửi, hệ thống sẽ có trạng thái không nhất quán. Mẫu transactional outbox thường an toàn hơn: ghi sự kiện vào bảng outbox trong cùng transaction, sau commit một worker khác đọc và gửi thông điệp, có cơ chế retry/idempotency.

### RETURNING hoặc OUTPUT để quan sát hàng đã thay đổi

Một số hệ quản trị hỗ trợ trả về dữ liệu từ các hàng vừa được thay đổi:

```sql
UPDATE orders
SET status = 'CANCELLED'
WHERE order_id = :order_id
  AND status = 'PENDING'
RETURNING order_id, status, updated_at;
```

`RETURNING` được hỗ trợ trong một số hệ quản trị như PostgreSQL; SQL Server có cú pháp `OUTPUT` riêng. Hãy kiểm tra dialect trước khi dùng. Kết quả trả về giúp ứng dụng biết hàng nào thực sự được cập nhật và có thể lấy giá trị sau thay đổi mà không phải truy vấn lại theo một bước tách rời.

Với các hệ quản trị không hỗ trợ cú pháp này, có thể kiểm tra số hàng bị ảnh hưởng hoặc truy vấn trong cùng transaction tùy nhu cầu. Cần lưu ý rằng số hàng bị ảnh hưởng và số hàng thực sự thay đổi giá trị có thể khác nhau theo hệ quản trị và cấu hình.

## 6. Transaction: nhóm các thay đổi thành một đơn vị

### Vì sao cần transaction?

Giả sử chuyển 500.000 đồng từ tài khoản A sang B. Công việc gồm hai cập nhật:

```sql
UPDATE accounts
SET balance = balance - 500000
WHERE account_id = :source_id
  AND balance >= 500000;

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = :destination_id;
```

Nếu cập nhật tài khoản A thành công nhưng cập nhật B thất bại, dữ liệu sẽ mất cân bằng nếu hai lệnh không nằm trong cùng transaction. Transaction cho phép nhóm chúng thành một đơn vị: cả hai cùng commit hoặc cả hai cùng rollback.

```sql
BEGIN;

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;

-- Ứng dụng kiểm tra đúng một hàng nguồn được cập nhật.
-- Nếu không, ROLLBACK và không tiếp tục.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :destination_id;

COMMIT;
```

Đây là phác thảo luồng xử lý; cách lấy row count, xử lý lỗi và cú pháp transaction phụ thuộc driver/hệ quản trị. Ứng dụng phải kiểm tra số hàng bị ảnh hưởng sau mỗi bước và rollback nếu một điều kiện nghiệp vụ không đạt.

### ACID và mức cô lập

Transaction thường được mô tả qua bốn thuộc tính ACID:

- **Atomicity:** các thay đổi trong transaction được áp dụng toàn bộ hoặc không áp dụng.
- **Consistency:** transaction đưa dữ liệu từ trạng thái hợp lệ này sang trạng thái hợp lệ khác theo các bất biến được định nghĩa.
- **Isolation:** các transaction đồng thời không được quan sát nhau theo cách vi phạm mức cô lập đã chọn.
- **Durability:** sau khi commit thành công, thay đổi được lưu bền vững theo bảo đảm của hệ quản trị.

Isolation level ảnh hưởng đến hiện tượng đọc bẩn, đọc không lặp lại, phantom và các bất thường khác. `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` và các cơ chế snapshot có khác biệt giữa hệ quản trị. Không nên cho rằng tên isolation level bảo đảm hành vi giống hệt nhau trên mọi database.

### Khóa và xung đột đồng thời

Hai giao dịch có thể cùng cập nhật một hàng. Hệ quản trị có thể khóa hàng, phát hiện xung đột ghi hoặc yêu cầu một transaction thử lại. Khi thiết kế DML, cần cân nhắc:

- Phạm vi `WHERE` có chọn đúng hàng và tận dụng chỉ mục không?
- Có transaction nào giữ khóa quá lâu không?
- Có thể cập nhật các hàng theo thứ tự nhất quán để giảm deadlock không?
- Khi nhận deadlock hoặc serialization failure, ứng dụng có retry toàn bộ transaction một cách an toàn không?
- Có cần optimistic locking bằng cột `version` không?

Ví dụ optimistic locking:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :expected_version;
```

Nếu không có hàng nào được cập nhật, phiên bản đã thay đổi hoặc bản ghi không còn tồn tại. Ứng dụng có thể đọc lại và yêu cầu người dùng giải quyết xung đột thay vì ghi đè dữ liệu mới.

## 7. Tác dụng phụ, retry và tính idempotent

### Không phải mọi DML đều an toàn khi chạy lại

Một thao tác là idempotent nếu thực hiện nhiều lần với cùng yêu cầu tạo ra cùng trạng thái cuối như thực hiện một lần. Ví dụ, đặt `status = 'EXPIRED'` cho cùng tập hàng có thể idempotent về trạng thái; nhưng `balance = balance - :amount` không idempotent vì mỗi lần chạy lại lại trừ thêm.

| Thao tác | Có thể idempotent? | Điều kiện hoặc rủi ro |
|---|---|---|
| `SET status = 'CANCELLED'` | Thường có | Cần xác định trigger/audit có ghi thêm mỗi lần không |
| `SET quantity = quantity - 1` | Không | Mỗi lần chạy lại tiếp tục giảm |
| `INSERT` một bản ghi | Không mặc định | Có thể tạo trùng nếu không có khóa duy nhất hoặc khóa idempotency |
| `DELETE` theo cùng điều kiện | Thường idempotent về tập hàng còn lại | Trigger, cascade và audit có thể tạo tác dụng phụ khác |
| Upsert theo khóa ổn định | Có thể | Cần định nghĩa hành vi cập nhật và side effect |

Khi ứng dụng mất kết nối sau khi gửi lệnh, nó có thể không biết server đã commit hay chưa. Gửi lại một lệnh không idempotent có thể lặp tác dụng phụ. Vì vậy, cần thiết kế idempotency key hoặc bảng ghi nhận yêu cầu đã xử lý đối với các thao tác quan trọng.

### Cập nhật có điều kiện để chống xử lý lặp

Ví dụ chỉ chuyển đơn từ `PENDING` sang `PAID` một lần:

```sql
UPDATE orders
SET status = 'PAID',
    paid_at = CURRENT_TIMESTAMP
WHERE order_id = :order_id
  AND status = 'PENDING';
```

Nếu câu lệnh chạy lại sau khi trạng thái đã là `PAID`, nó không còn khớp hàng. Ứng dụng cần phân biệt “đã được xử lý trước đó” với “không tìm thấy đơn” hoặc “trạng thái không hợp lệ” bằng cách kiểm tra trạng thái và mã yêu cầu. Điều kiện trạng thái giúp ngăn cập nhật lặp nhưng không thay thế một thiết kế idempotency đầy đủ.

### Side effect ngoài database

Một transaction SQL không tự động bao gồm việc gửi email, gọi API hoặc ghi sang một hệ thống độc lập. Nếu ứng dụng commit dữ liệu rồi gửi thông báo thất bại, hoặc gửi thông báo trước rồi transaction rollback, trạng thái giữa các hệ thống có thể lệch nhau.

Mẫu outbox giải quyết một phần vấn đề bằng cách ghi thay đổi nghiệp vụ và thông điệp cần phát trong cùng transaction. Worker đọc outbox sau commit và gửi thông điệp; phía nhận nên xử lý idempotent vì message có thể được gửi lại. Đây là cách phối hợp giữa DML khai báo, transaction và xử lý bất đồng bộ.

## 8. Quy trình an toàn khi viết DML

Trước một thao tác thay đổi dữ liệu, có thể áp dụng quy trình sau:

### Bước 1: Viết điều kiện nghiệp vụ trước

Xác định hàng nào được phép thay đổi, trạng thái hiện tại phải là gì, giá trị mới được tính ra sao và có ngoại lệ nào. Nêu rõ phạm vi tenant, tổ chức, người sở hữu hoặc quyền truy cập nếu bảng chứa dữ liệu nhiều khách hàng.

### Bước 2: Xem trước tập hàng đích

Trước `UPDATE` hoặc `DELETE`, chạy `SELECT` với cùng điều kiện `WHERE` để kiểm tra tập hàng dự kiến:

```sql
SELECT order_id, status, expires_at
FROM orders
WHERE status = 'PENDING'
  AND expires_at < :cutoff_time;
```

Đối chiếu số lượng và mẫu dữ liệu với kỳ vọng. Cách xem trước này không loại bỏ race condition: dữ liệu có thể thay đổi trước lúc DML chạy. Với thao tác quan trọng, cần transaction, khóa hoặc điều kiện kiểm tra trạng thái ngay trong câu lệnh.

### Bước 3: Dùng tham số và giới hạn quyền

Bind giá trị đầu vào thay vì nối chuỗi SQL. Dùng tài khoản database có quyền tối thiểu cần thiết. Với thao tác quản trị hàng loạt, giới hạn môi trường, schema và phạm vi thời gian. Nếu hệ quản trị hỗ trợ row-level security, cần hiểu chính sách đang áp dụng.

### Bước 4: Chọn ranh giới transaction

Nhóm các thay đổi phải cùng thành công hoặc cùng thất bại. Giữ transaction ngắn để giảm thời gian khóa. Không chờ người dùng hoặc gọi dịch vụ bên ngoài lâu trong khi đang giữ transaction mở.

### Bước 5: Kiểm tra kết quả sau lệnh

Kiểm tra số hàng bị ảnh hưởng, dữ liệu trả về bằng `RETURNING`/`OUTPUT` nếu có, và các bất biến quan trọng. Không coi việc câu lệnh không báo lỗi là bằng chứng rằng đúng số hàng đã được thay đổi.

### Bước 6: Xử lý lỗi và retry có chủ đích

Phân biệt lỗi dữ liệu, vi phạm constraint, deadlock, timeout và mất kết nối không rõ trạng thái commit. Chỉ retry khi biết thao tác có thể lặp an toàn hoặc có idempotency key. Với lỗi serialization, thường phải retry toàn bộ transaction theo quy tắc của ứng dụng.

### Bước 7: Ghi nhận và quan sát

Ghi log thông tin cần thiết như mã yêu cầu, loại thao tác, số hàng bị ảnh hưởng và thời gian thực thi. Tránh ghi dữ liệu nhạy cảm hoặc toàn bộ nội dung hàng vào log. Theo dõi thời gian khóa, deadlock, số lần retry và kích thước batch để phát hiện vấn đề vận hành.

## 9. Kiểm thử DML và các trường hợp biên

Một bộ kiểm thử DML nên bao phủ ít nhất:

- Tập đích có 0 hàng, 1 hàng và nhiều hàng.
- Giá trị bằng ngưỡng và nằm sát hai phía của ngưỡng.
- Cột nullable, default, unique và foreign key.
- Dữ liệu trùng, xung đột khóa và upsert.
- Hai transaction đồng thời cập nhật cùng một hàng.
- Trigger, cascade và các bảng liên quan.
- Rollback giữa chừng và lỗi sau khi gửi yêu cầu nhưng chưa biết trạng thái commit.
- Retry cùng một yêu cầu để kiểm tra idempotency.
- Tập dữ liệu lớn để đo thời gian, khóa và kế hoạch thực thi.

Có thể chạy thử trên database kiểm thử với dữ liệu đại diện. Một số hệ quản trị cho phép mở transaction, chạy lệnh và `ROLLBACK` để quan sát; tuy nhiên, không nên giả định mọi tác dụng phụ ngoài database hoặc mọi loại lệnh đều được rollback. Kiểm thử trigger, sequence, message và tích hợp bên ngoài cần thiết kế riêng.

Với `UPDATE` và `DELETE` hàng loạt, nên kiểm tra kế hoạch truy vấn và chỉ mục của điều kiện `WHERE`. Một câu lệnh khai báo có thể rất ngắn nhưng vẫn quét toàn bảng, giữ nhiều khóa hoặc tạo lượng log lớn. Nếu cần xử lý theo batch, xác định thứ tự phân lô và cách resume sao cho không bỏ sót hoặc lặp tác dụng phụ.

## 10. Những hiểu lầm thường gặp

**“SQL khai báo chỉ đọc dữ liệu.”** Không đúng. `INSERT`, `UPDATE` và `DELETE` mô tả thay đổi theo tập hợp và để engine lựa chọn cách thực thi.

**“Một câu UPDATE luôn chỉ sửa một hàng.”** Không đúng. Nếu điều kiện khớp nhiều hàng, tất cả hàng phù hợp đều có thể được cập nhật.

**“Bỏ WHERE chỉ là cập nhật mặc định.”** Không đúng. `UPDATE` không có `WHERE` tác động đến mọi hàng trong bảng; `DELETE` không có `WHERE` xóa mọi hàng.

**“Câu lệnh chạy thành công nghĩa là nghiệp vụ thành công.”** Không đúng. Lệnh có thể chạy thành công nhưng tác động 0 hàng, hoặc thay đổi số hàng khác kỳ vọng. Cần kiểm tra row count, dữ liệu trả về và bất biến.

**“Transaction ngăn mọi lỗi đồng thời.”** Không đúng. Mức cô lập và cơ chế khóa quyết định các hiện tượng có thể xảy ra; deadlock và serialization failure vẫn cần xử lý.

**“Có thể retry mọi câu lệnh sau timeout.”** Không đúng. Client có thể không biết transaction đã commit hay chưa. Lệnh không idempotent có thể lặp tác dụng phụ.

**“DELETE chỉ xóa đúng bảng được nêu.”** Không phải lúc nào cũng vậy. Foreign key cascade và trigger có thể ảnh hưởng đến bảng khác.

**“Soft delete tương đương xóa dữ liệu.”** Không đúng. Bản ghi vẫn tồn tại và cần chính sách lọc, lưu trữ, khôi phục hoặc xóa vật lý riêng.

## 11. Tự kiểm tra mức độ hiểu

1. Vì sao `UPDATE ... WHERE ...` vẫn là cách biểu đạt khai báo dù nó làm thay đổi trạng thái database?
2. Khác nhau giữa `INSERT ... VALUES` và `INSERT ... SELECT` là gì? Khi nào dùng mỗi dạng?
3. Vì sao điều kiện `available_quantity >= :quantity` nên nằm ngay trong câu `UPDATE` trừ tồn kho?
4. Nếu `DELETE` một khách hàng làm các hàng con bị xóa theo cascade, hệ quả này được định nghĩa ở đâu và cần kiểm tra điều gì?
5. Vì sao hai cập nhật chuyển tiền cần cùng một transaction? Cần kiểm tra số hàng bị ảnh hưởng ở bước nào?
6. Một câu `UPDATE` trả về 0 hàng. Có thể có những nguyên nhân nào và ứng dụng nên phân biệt chúng ra sao?
7. Vì sao retry lệnh `balance = balance - :amount` có thể gây lỗi nghiệp vụ? Idempotency key giúp gì?
8. Khi nào `RETURNING` hoặc `OUTPUT` giúp giảm bước đọc lại dữ liệu? Cần lưu ý gì về khác biệt dialect?
9. Trigger và transactional outbox khác nhau thế nào khi cần phát thông báo sau khi ghi dữ liệu?

Khi viết DML, hãy mô tả rõ tập hàng đích, phép biến đổi, bất biến phải giữ và ranh giới transaction. Engine có thể tối ưu cách thực thi, nhưng tính đúng đắn của thay đổi vẫn phụ thuộc vào điều kiện, ràng buộc, đồng thời và cách ứng dụng xử lý tác dụng phụ.
