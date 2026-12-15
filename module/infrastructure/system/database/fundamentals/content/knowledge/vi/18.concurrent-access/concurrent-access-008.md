# Khóa bi quan và kiểm tra phiên bản lạc quan ở mức ứng dụng

Hai nhân viên cùng mở hồ sơ một sản phẩm có giá 500.000 đồng và số lượng tồn kho là 10. Nhân viên A đổi giá thành 520.000 đồng; gần như cùng lúc, nhân viên B sửa mô tả rồi lưu toàn bộ biểu mẫu mà họ đã mở từ trước. Nếu ứng dụng ghi đè nguyên hàng mà không kiểm tra dữ liệu đã thay đổi, bản cập nhật của B có thể vô tình đưa giá trở lại 500.000 đồng, làm mất thay đổi hợp lệ của A.

Một tình huống khác: hai khách hàng cùng đặt chiếc ghế cuối cùng. Cả hai đều đọc thấy tồn kho bằng 1 rồi cùng quyết định mua. Nếu chỉ kiểm tra tồn kho ở ứng dụng trước khi ghi, cả hai có thể được xác nhận mua dù chỉ có một sản phẩm.

Đây là các vấn đề **truy cập đồng thời (concurrent access)**. Cơ sở dữ liệu cho phép nhiều phiên cùng đọc và ghi, nhưng ứng dụng phải chọn cách phối hợp để bảo vệ dữ liệu. Hai chiến lược phổ biến là:

- **Khóa bi quan (pessimistic locking):** giả định xung đột có thể xảy ra; khóa tài nguyên cần sửa trước khi kiểm tra và cập nhật để giao dịch khác phải chờ hoặc bị từ chối.
- **Kiểm tra phiên bản lạc quan (optimistic version checking):** cho phép nhiều bên đọc và chuẩn bị thay đổi; khi ghi, chỉ chấp nhận nếu phiên bản dữ liệu vẫn đúng với phiên bản đã đọc.

Bài thuộc chương **Truy cập đồng thời** của module **DATABASE_FUNDAMENTALS**. Các ví dụ dùng PostgreSQL và SQL quan hệ, tập trung vào khóa hàng, cập nhật có điều kiện, cột phiên bản, xử lý xung đột ở ứng dụng và cách chọn chiến lược theo đặc điểm nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao nhiều phiên đọc cùng một giá trị có thể ghi đè hoặc tiêu thụ cùng một tài nguyên.
2. Phân biệt **khóa bi quan** với **kiểm tra phiên bản lạc quan**.
3. Dùng `SELECT ... FOR UPDATE` để khóa hàng trước khi kiểm tra và cập nhật.
4. Hiểu phạm vi khóa, thời điểm giải phóng, `NOWAIT`, `SKIP LOCKED`, lock timeout và deadlock.
5. Thiết kế cột `version` và câu lệnh cập nhật kiểu compare-and-swap để phát hiện dữ liệu đã bị sửa.
6. Xử lý kết quả cập nhật 0 hàng như một xung đột cần giải quyết, không tự coi là thành công.
7. Phân biệt optimistic locking ở mức ứng dụng với isolation level `SERIALIZABLE`.
8. Chọn chiến lược phù hợp, kiểm thử bằng nhiều phiên và xử lý retry an toàn.

## 2. Vì sao truy cập đồng thời cần được kiểm soát?

Một cơ sở dữ liệu thường phục vụ nhiều kết nối cùng lúc. Các transaction có thể đọc cùng dữ liệu, sửa các hàng khác nhau hoặc cạnh tranh trên một hàng. Nếu ứng dụng không phối hợp đúng, dữ liệu cuối có thể không phản ánh ý định của người dùng.

### 2.1. Mất cập nhật (lost update)

Giả sử số dư ví ban đầu là 1.000. Hai phiên cùng đọc 1.000:

| Thời điểm | Session A | Session B |
|---|---|---|
| T1 | Đọc số dư 1.000 | |
| T2 | | Đọc số dư 1.000 |
| T3 | Tính số dư mới 900 | |
| T4 | | Tính số dư mới 800 |
| T5 | Ghi 900 | |
| T6 | | Ghi 800 |

Kết quả cuối là 800. Nếu hai thao tác là rút 100 và rút 200, số dư đúng theo ý định có thể phải là 700. Cập nhật của A đã bị B ghi đè.

Đây là một dạng **lost update**. Cách ghi `SET balance = 800` dựa trên giá trị cũ không thể biết rằng một giao dịch khác đã cập nhật hàng trong lúc đó.

### 2.2. Kiểm tra rồi mới ghi (check-then-act)

Tồn kho ban đầu bằng 1:

1. Session A đọc tồn kho: 1.
2. Session B đọc tồn kho: 1.
3. A kiểm tra `quantity > 0`, thấy đúng.
4. B cũng thấy đúng.
5. Cả hai cùng xác nhận đơn.

Việc kiểm tra trong ứng dụng không khóa hay ràng buộc thao tác ghi, nên hai bên có thể cùng hành động dựa trên một quan sát đã cũ.

**Quy tắc thực hành:** kiểm tra và cập nhật một tài nguyên cần được gắn với một cơ chế bảo vệ ở cơ sở dữ liệu. Đừng giả định hai câu lệnh riêng lẻ trong ứng dụng là một thao tác nguyên tử.

### 2.3. Các kiểu xung đột thường gặp

| Vấn đề | Mô tả | Ví dụ |
|---|---|---|
| Lost update | Bản ghi mới ghi đè thay đổi của phiên khác | Hai người sửa cùng hồ sơ |
| Double booking | Hai yêu cầu cùng chiếm một tài nguyên | Hai khách đặt ghế cuối |
| Stale write | Ghi dựa trên dữ liệu đã cũ | Form mở lâu rồi mới bấm lưu |
| Read-modify-write race | Đọc, tính ở ứng dụng rồi ghi lại | Hai giao dịch cùng trừ tồn kho |
| Write skew | Các phiên sửa hàng khác nhau nhưng phá vỡ quy tắc chung | Hai bác sĩ cùng tự rời ca trực |
| Duplicate action | Một yêu cầu được thực hiện nhiều lần do retry | Hai lần tạo đơn do client gửi lại |

Khóa bi quan và kiểm tra phiên bản lạc quan giải quyết tốt nhiều tình huống cạnh tranh trên một hàng hoặc một tập hàng xác định. Với bất biến nhiều hàng, cần xem thêm ràng buộc, mức cô lập, khóa chung hoặc thiết kế dữ liệu.

## 3. Hai chiến lược: khóa trước hay kiểm tra khi ghi?

### 3.1. Khóa bi quan

Mô hình:

```text
BEGIN
  lấy khóa trên hàng cần thay đổi
  đọc trạng thái mới nhất có thể dùng theo cơ chế DB
  kiểm tra điều kiện nghiệp vụ
  cập nhật dữ liệu
COMMIT
```

Giao dịch khác muốn khóa hoặc cập nhật hàng đang bị khóa có thể phải chờ. Khóa được giữ tới khi transaction kết thúc hoặc theo quy tắc cụ thể của RDBMS.

Phù hợp khi:

- Xung đột thường xuyên.
- Tài nguyên có giá trị cao hoặc không thể dễ dàng giải quyết xung đột sau đó.
- Thao tác cần đọc rồi quyết định trên cùng hàng.
- Có thể giữ transaction ngắn và khóa đúng phạm vi.

### 3.2. Kiểm tra phiên bản lạc quan

Mô hình:

```text
Đọc hàng cùng version = v
Người dùng chuẩn bị thay đổi
UPDATE ... WHERE id = ? AND version = v
  SET dữ liệu mới, version = version + 1
Nếu cập nhật 1 hàng: thành công
Nếu cập nhật 0 hàng: dữ liệu đã đổi hoặc không còn tồn tại
```

Nhiều người có thể đọc cùng phiên bản. Chỉ người ghi đầu tiên khớp `version` mới cập nhật thành công; người ghi sau không còn khớp và nhận xung đột.

Phù hợp khi:

- Nhiều lượt đọc, ít ghi đồng thời.
- Xung đột không thường xuyên.
- Có thể yêu cầu người dùng tải lại hoặc hợp nhất thay đổi.
- Không muốn giữ khóa trong lúc người dùng chỉnh sửa form.

### 3.3. So sánh nhanh

| Tiêu chí | Khóa bi quan | Kiểm tra phiên bản lạc quan |
|---|---|---|
| Giả định | Xung đột có thể xảy ra, cần ngăn trước | Xung đột tương đối ít, phát hiện khi ghi |
| Thời điểm phối hợp | Trước khi đọc/ghi phần cần bảo vệ | Tại câu lệnh cập nhật |
| Cơ chế | Row lock, table lock hoặc khóa phù hợp | Cột version/timestamp và điều kiện `WHERE` |
| Khi có xung đột | Chờ, timeout hoặc từ chối lấy khóa | Cập nhật 0 hàng; ứng dụng xử lý conflict |
| Thời gian giữ khóa | Trong transaction | Thường rất ngắn, chỉ lúc ghi |
| Trải nghiệm người dùng | Có thể chờ hoặc nhận thông báo đang bận | Có thể thấy thông báo dữ liệu đã thay đổi |
| Rủi ro | Chờ lâu, deadlock, giảm thông lượng | Xung đột cần xử lý; retry mù có thể ghi đè ý định |
| Phù hợp | Giao dịch ngắn, cạnh tranh cao | Form chỉnh sửa, đọc nhiều ghi ít |

Không có chiến lược nào luôn nhanh hơn. Lựa chọn phải dựa vào tần suất xung đột, thời gian thao tác, yêu cầu nghiệp vụ và cách ứng dụng phản hồi khi xung đột.

## 4. Khóa bi quan trong PostgreSQL

### 4.1. SELECT ... FOR UPDATE

PostgreSQL hỗ trợ khóa hàng qua `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT product_id, quantity
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- Kiểm tra số lượng sau khi đã lấy khóa.
-- Cập nhật trong cùng transaction.

COMMIT;
```

`FOR UPDATE` khóa các hàng được chọn để ngăn transaction khác sửa hoặc lấy khóa xung đột trên các hàng đó cho tới khi transaction kết thúc. Các phiên khác vẫn có thể đọc theo MVCC trong nhiều tình huống; khóa hàng không có nghĩa toàn bộ bảng bị khóa cho mọi truy vấn đọc.

**Quan trọng:** `SELECT ... FOR UPDATE` phải được chạy trong một transaction có thời gian sống phù hợp. Nếu autocommit kết thúc transaction ngay sau câu `SELECT`, khóa được giải phóng trước câu `UPDATE` kế tiếp. Vì vậy, thao tác đọc khóa, kiểm tra và ghi cần nằm trong cùng transaction.

### 4.2. Ví dụ đặt hàng từ tồn kho

Tạo bảng và dữ liệu:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory (product_id, product_name, quantity)
VALUES (501, 'Ghế gỗ', 1);
```

Một giao dịch đặt một sản phẩm:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- Ứng dụng kiểm tra hàng trả về.
-- Nếu quantity >= 1 thì mới cập nhật:
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;

-- Chỉ COMMIT nếu UPDATE trả về đúng một hàng.
COMMIT;
```

Đây là khung thực hành. Ứng dụng phải kiểm tra `RETURNING` trả về một hàng; nếu không, cần rollback và trả kết quả hết hàng hoặc không tìm thấy sản phẩm. Không được commit một đơn đã xác nhận nếu bước giữ hàng không thành công.

Vì hàng `product_id = 501` bị khóa trong transaction, một phiên khác muốn cập nhật cùng hàng phải chờ. Khi A commit, B tiếp tục và kiểm tra trạng thái hiện tại; số lượng lúc này bằng 0 nên B không thể trừ tiếp.

### 4.3. Cập nhật có điều kiện không cần đọc trước

Trong ví dụ tồn kho, có thể dùng một câu lệnh nguyên tử:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

Câu lệnh chỉ trừ hàng khi điều kiện còn đúng. Đây thường là cách gọn và hiệu quả cho một bất biến đơn giản trên cùng một hàng.

Trong PostgreSQL ở `READ COMMITTED`, nếu câu `UPDATE` phải chờ một updater khác, nó kiểm tra điều kiện trên phiên bản hàng phù hợp sau khi updater trước hoàn tất. Nếu tồn kho đã về 0, câu lệnh không cập nhật hàng nào.

**Một câu UPDATE có điều kiện cũng là một dạng phối hợp đồng thời ở DB**, không nhất thiết phải viết `SELECT FOR UPDATE` riêng trước. Dùng khóa tường minh khi cần đọc nhiều trường, kiểm tra nhiều điều kiện hoặc thực hiện nhiều thao tác phụ thuộc trong cùng transaction.

### 4.4. Khóa nhiều hàng theo thứ tự nhất quán

Khi giao dịch cần khóa hai tài khoản, hai phiên có thể deadlock nếu mỗi phiên khóa một hàng theo thứ tự ngược nhau:

- A khóa tài khoản 1 rồi chờ tài khoản 2.
- B khóa tài khoản 2 rồi chờ tài khoản 1.

Để giảm nguy cơ, mọi luồng nên khóa theo cùng một thứ tự, chẳng hạn `account_id` tăng dần:

```sql
BEGIN;

SELECT account_id, balance
FROM accounts
WHERE account_id IN (1, 2)
ORDER BY account_id
FOR UPDATE;

-- Sau khi khóa đủ hai hàng, kiểm tra và cập nhật.

COMMIT;
```

Việc thống nhất thứ tự giảm nguy cơ deadlock, nhưng không loại bỏ mọi deadlock trong hệ thống vì các luồng có thể khóa thêm những tài nguyên khác. Ứng dụng vẫn cần xử lý SQLSTATE `40P01` và retry toàn bộ transaction khi thích hợp.

## 5. NOWAIT, SKIP LOCKED và timeout

PostgreSQL cung cấp các tùy chọn để quyết định hành vi khi hàng đã bị khóa.

### 5.1. NOWAIT: không chờ khóa

```sql
BEGIN;

SELECT *
FROM inventory
WHERE product_id = 501
FOR UPDATE NOWAIT;

COMMIT;
```

Nếu hàng đang bị khóa xung đột, truy vấn trả lỗi ngay thay vì chờ. Ứng dụng có thể chuyển sang thông báo “sản phẩm đang được xử lý, vui lòng thử lại” hoặc dùng chính sách retry có giới hạn.

Nếu statement lỗi trong transaction tường minh, PostgreSQL đánh dấu transaction failed; cần rollback hoặc rollback tới savepoint trước khi tiếp tục.

### 5.2. SKIP LOCKED: bỏ qua hàng đang bị khóa

Hữu ích cho worker lấy việc từ hàng đợi:

```sql
BEGIN;

SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at, job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;

-- Worker đánh dấu các job đã lấy trong cùng transaction.

COMMIT;
```

`SKIP LOCKED` bỏ qua những hàng không thể khóa ngay và lấy các hàng khác. Hai worker có thể nhận các nhóm job khác nhau mà không chờ nhau trên cùng hàng.

Đây là ví dụ minh họa; bảng `job_queue` cần được thiết kế với trạng thái, worker ownership, thời hạn lease và cơ chế phục hồi job bị bỏ dở. `SKIP LOCKED` **không bảo đảm thứ tự FIFO tuyệt đối**, vì một job cũ đang bị khóa có thể bị bỏ qua để xử lý job mới hơn.

### 5.3. Lock timeout

Có thể đặt thời gian chờ khóa trong transaction:

```sql
BEGIN;

SET LOCAL lock_timeout = '2s';

SELECT *
FROM inventory
WHERE product_id = 501
FOR UPDATE;

COMMIT;
```

`SET LOCAL` chỉ áp dụng trong transaction hiện tại và hết hiệu lực khi transaction kết thúc.

Giá trị 2 giây là ví dụ, không phải mức khuyến nghị cho mọi hệ thống. Cần chọn theo SLA, thời gian xử lý bình thường và hành vi retry của ứng dụng.

## 6. Phạm vi và thời gian giữ khóa

Khóa bi quan chỉ hữu ích khi ứng dụng hiểu rõ **hàng nào bị khóa** và **khóa được giữ bao lâu**.

- Khóa hàng được giữ đến khi transaction commit/rollback hoặc kết thúc theo quy tắc của DB.
- Khóa không được giải phóng chỉ vì câu `SELECT FOR UPDATE` đã kết thúc nếu transaction vẫn mở.
- Khóa nhiều hàng hoặc giữ transaction trong lúc chờ người dùng thao tác có thể làm các phiên khác chờ lâu.
- Các câu lệnh đọc thông thường theo MVCC có thể vẫn đọc phiên bản đã commit trước đó; không nên diễn giải row lock là “không ai đọc được hàng”.
- Một truy vấn khóa có thể khóa nhiều hàng hơn dự kiến nếu điều kiện lọc rộng hoặc join phức tạp; cần kiểm tra câu SQL và kế hoạch thực thi.

**Không giữ transaction mở trong lúc người dùng chỉnh sửa form trên trình duyệt.** Ví dụ mở form, `BEGIN`, khóa hàng, chờ người dùng suy nghĩ vài phút rồi mới lưu là thiết kế nguy hiểm: giữ connection, khóa và tài nguyên quá lâu. Với form chỉnh sửa dài, kiểm tra phiên bản lạc quan thường phù hợp hơn.

## 7. Kiểm tra phiên bản lạc quan (optimistic version checking)

### 7.1. Thêm cột version

Một cách phổ biến là thêm cột số nguyên `version`:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    version BIGINT NOT NULL DEFAULT 1
        CHECK (version > 0)
);

INSERT INTO products (product_id, product_name, unit_price)
VALUES (501, 'Ghế gỗ', 500000);
```

Ứng dụng đọc:

```sql
SELECT product_id, product_name, unit_price, version
FROM products
WHERE product_id = 501;
```

Kết quả ban đầu:

| product_id | product_name | unit_price | version |
|---:|---|---:|---:|
| 501 | Ghế gỗ | 500000.00 | 1 |

Ứng dụng giữ giá trị `version = 1` cùng dữ liệu mà người dùng đang sửa.

### 7.2. Cập nhật kiểu compare-and-swap

Khi người dùng bấm lưu, ứng dụng gửi version đã đọc:

```sql
UPDATE products
SET product_name = 'Ghế gỗ tựa lưng',
    unit_price = 520000,
    version = version + 1
WHERE product_id = 501
  AND version = 1
RETURNING product_id, product_name, unit_price, version;
```

Nếu hàng vẫn có `version = 1`, câu lệnh cập nhật thành công và version mới thành 2. Nếu một phiên khác đã cập nhật trước, version đã tăng; điều kiện `WHERE version = 1` không còn đúng và câu lệnh trả về **0 hàng**.

Kết quả 0 hàng là tín hiệu cần phân loại:

- Hàng không tồn tại.
- Hàng đã bị xóa.
- Hàng tồn tại nhưng version đã thay đổi.
- Quyền truy cập hoặc điều kiện nghiệp vụ khác khiến không hàng nào phù hợp.

Nếu ứng dụng cần phân biệt “không tồn tại” với “xung đột version”, có thể truy vấn trạng thái mới bằng một câu đọc phù hợp sau khi cập nhật không thành công. Cần lưu ý rằng trạng thái có thể lại thay đổi trong lúc đọc; nếu cần quyết định nguyên tử phức tạp, dùng transaction và cơ chế phối hợp phù hợp.

### 7.3. Kịch bản hai người cùng sửa

Giả sử A và B cùng đọc version 1:

| Thời điểm | Session A | Session B |
|---|---|---|
| T1 | Đọc version 1 | |
| T2 | | Đọc version 1 |
| T3 | UPDATE với `version = 1`, thành công | |
| T4 | Version tăng lên 2 | |
| T5 | | UPDATE với `version = 1`, cập nhật 0 hàng |
| T6 | A lưu thành công | B nhận xung đột |

Thay đổi của A không bị B ghi đè âm thầm. B có thể tải dữ liệu mới, so sánh các trường, cho người dùng hợp nhất hoặc yêu cầu chỉnh sửa lại.

### 7.4. Tại sao phải tăng version trong cùng câu UPDATE?

Nếu ứng dụng làm:

1. Đọc version.
2. Kiểm tra version trong mã.
3. Chạy `UPDATE` không có điều kiện version.
4. Sau đó mới tăng version bằng một câu khác.

thì hai phiên vẫn có thể vượt qua kiểm tra cùng lúc. Điều kiện so sánh và tăng version phải nằm trong **cùng một thao tác UPDATE nguyên tử**:

```sql
UPDATE products
SET unit_price = 530000,
    version = version + 1
WHERE product_id = 501
  AND version = 2
RETURNING version;
```

Đây là mẫu **compare-and-swap (CAS)**: chỉ thay đổi nếu giá trị hiện tại vẫn bằng giá trị kỳ vọng.

## 8. Optimistic locking với dữ liệu nhiều cột và form chỉnh sửa

Ứng dụng web thường trả nhiều trường cho người dùng chỉnh sửa. Khi lưu, có hai cách thường gặp:

### Cách A: gửi toàn bộ biểu mẫu cùng version

```sql
UPDATE products
SET product_name = $1,
    unit_price = $2,
    version = version + 1
WHERE product_id = $3
  AND version = $4
RETURNING product_id, product_name, unit_price, version;
```

Nếu cập nhật 0 hàng, toàn bộ form bị coi là cũ. Ứng dụng tải lại bản mới và hiển thị xung đột.

### Cách B: gửi các trường thực sự thay đổi cùng version

Nếu người dùng chỉ sửa mô tả, có thể chỉ cập nhật mô tả và version. Điều này giảm nguy cơ ghi lại những trường mà người dùng không chủ ý thay đổi:

```sql
UPDATE products
SET product_name = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING product_id, product_name, unit_price, version;
```

Dù chỉ sửa một trường, version vẫn đại diện cho **phiên bản của cả hàng** trong mô hình đơn giản này. Nếu bất kỳ người nào thay đổi hàng trước đó, cập nhật sẽ bị từ chối.

### 8.1. Một version cho cả hàng hay version theo phần?

Một version cho cả hàng dễ hiểu và bảo vệ tính nhất quán giữa các trường. Tuy nhiên, hai người sửa hai thuộc tính độc lập có thể xung đột dù thay đổi không thực sự mâu thuẫn.

Ví dụ A sửa tên sản phẩm, B sửa ghi chú nội bộ. Nếu dùng một version chung, một trong hai có thể phải tải lại và thử lại. Có thể thiết kế version theo phần hoặc cập nhật có điều kiện theo các trường liên quan, nhưng việc đó phức tạp hơn và phải xác định rõ các trường có phụ thuộc nghiệp vụ với nhau hay không.

Đừng chia version chỉ để giảm số conflict nếu chưa hiểu các bất biến giữa các trường.

## 9. Version column và timestamp

Một số ứng dụng dùng `updated_at` thay vì version số nguyên:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Đọc `updated_at`, rồi cập nhật khi thời điểm vẫn bằng giá trị đã đọc:

```sql
UPDATE documents
SET body = $1,
    updated_at = clock_timestamp()
WHERE document_id = $2
  AND updated_at = $3
RETURNING document_id, updated_at;
```

Cách này có thể hoạt động nếu timestamp được quản lý nhất quán, nhưng có các điểm cần cân nhắc:

- Độ chính xác và cách biểu diễn thời gian.
- Hai thay đổi có thể nhận giá trị timestamp trùng trong một số thiết kế/nguồn thời gian.
- Timestamp có thể bị sửa thủ công hoặc được đặt lại.
- Cần phân biệt thời điểm nghiệp vụ với thời điểm dùng làm version.

Một cột `BIGINT version` tăng đơn điệu theo từng cập nhật thường biểu đạt ý định kiểm soát phiên bản rõ hơn. Timestamp hữu ích cho audit và hiển thị, nhưng không nên mặc định là token concurrency tốt nhất.

## 10. Xử lý xung đột ở ứng dụng

Optimistic locking phát hiện xung đột; nó không tự quyết định phải làm gì tiếp theo. Ứng dụng cần một chính sách.

### 10.1. Các cách phản hồi

| Chính sách | Hành vi | Phù hợp |
|---|---|---|
| Báo xung đột và yêu cầu tải lại | Người dùng xem dữ liệu mới rồi sửa lại | Form quản trị, chỉnh sửa nội dung |
| Hiển thị khác biệt từng trường | Người dùng chọn giữ thay đổi nào | Tài liệu, hồ sơ có nhiều trường |
| Tự hợp nhất trường không xung đột | Chỉ áp dụng thay đổi không chồng lấn | Dữ liệu có quy tắc hợp nhất rõ |
| Tự retry với dữ liệu mới | Tính lại thay đổi theo trạng thái mới | Phép cập nhật có thể lặp an toàn |
| Từ chối và yêu cầu thao tác mới | Không thể hợp nhất an toàn | Giá, hạn mức, phân quyền hoặc trạng thái nhạy cảm |

### 10.2. Không retry nguyên payload cũ một cách mù quáng

Giả sử B đọc giá 500.000, A đổi thành 520.000. B nhận conflict rồi ứng dụng chỉ lấy version mới 2 nhưng vẫn gửi lại payload giá 500.000 cũ. Khi đó B có thể ghi đè giá mới dù version check đã “thành công” ở lần thứ hai.

Đó là **retry kỹ thuật nhưng sai ý định nghiệp vụ**. Khi conflict, phải tải dữ liệu mới và quyết định:

- Giữ thay đổi của người khác.
- Hợp nhất thay đổi độc lập.
- Áp dụng lại ý định của người dùng trên trạng thái mới sau khi người dùng xác nhận.
- Từ chối nếu không thể hợp nhất an toàn.

### 10.3. Kết quả cập nhật cần được kiểm tra

Với SQL:

```sql
UPDATE products
SET product_name = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING version;
```

Ứng dụng nên kiểm tra:

- Trả về một hàng: cập nhật đã tác động đúng một hàng.
- Không trả hàng: không có hàng nào khớp; xử lý not-found hoặc conflict.
- Nhiều hàng: nếu `product_id` là PK thì không thể xảy ra theo thiết kế; nếu điều kiện không duy nhất, cần xem lại phạm vi cập nhật.

Không được bỏ qua kết quả trả về và hiển thị “đã lưu” chỉ vì không có exception.

## 11. Cập nhật nguyên tử và kiểm tra điều kiện

Không phải mọi thao tác đều cần đọc hàng trước. Với phép biến đổi đơn giản, một câu `UPDATE` có điều kiện thường đủ để tránh race.

### 11.1. Giảm tồn kho có điều kiện

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

Câu lệnh thực hiện kiểm tra và cập nhật trong cùng thao tác ở database. Nếu hai phiên cạnh tranh cho một sản phẩm cuối, chỉ một phiên có thể giảm thành công; phiên còn lại nhận 0 hàng sau khi điều kiện không còn đúng.

Đây là một cách **compare-and-update dựa trên trạng thái hiện tại**, không cần cột version nếu bất biến chỉ là `quantity >= 0` và thao tác giảm một đơn vị.

### 11.2. Tăng version và cập nhật có điều kiện

Với hàng có nhiều trường và cần phát hiện form cũ, dùng version:

```sql
UPDATE products
SET unit_price = $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
RETURNING version;
```

Cả hai mẫu đều dựa trên điều kiện ở câu ghi. Khác biệt là:

- Điều kiện tồn kho bảo vệ **miền giá trị và điều kiện nghiệp vụ hiện tại**.
- Điều kiện version bảo vệ **không ghi đè phiên bản mà người dùng chưa đọc**.

Có thể kết hợp cả hai:

```sql
UPDATE inventory
SET quantity = quantity - $1,
    version = version + 1
WHERE product_id = $2
  AND version = $3
  AND quantity >= $1
RETURNING quantity, version;
```

Câu lệnh chỉ thành công nếu cả phiên bản lẫn tồn kho còn hợp lệ.

## 12. Khóa bi quan và version lạc quan không thay thế mọi ràng buộc

Khóa và version kiểm soát **cạnh tranh cập nhật**, nhưng không tự thay thế ràng buộc toàn vẹn.

Ví dụ:

- `PRIMARY KEY` vẫn cần để định danh hàng.
- `FOREIGN KEY` vẫn cần để ngăn tham chiếu mồ côi.
- `CHECK (quantity >= 0)` vẫn là lớp bảo vệ giá trị.
- `UNIQUE` vẫn cần để chống trùng mã nghiệp vụ.
- Idempotency key vẫn cần khi một request có thể được gửi lại và tạo hiệu ứng lặp.

Một câu lệnh có version check có thể cập nhật thành công nhưng vẫn ghi một giá trị nghiệp vụ không hợp lệ nếu không có `CHECK` hoặc validation phù hợp.

### 12.1. Version một hàng không đủ cho bất biến nhiều hàng

Giả sử ca trực có hai bác sĩ. Mỗi hàng có cột version riêng. Hai người cùng đọc danh sách và mỗi người cập nhật hàng của mình với version đúng. Cả hai update có thể thành công nhưng kết quả cuối không còn bác sĩ nào trực.

Optimistic version trên từng hàng chỉ phát hiện hai người cùng sửa **cùng một hàng**. Nó không tự phát hiện hai giao dịch sửa các hàng khác nhau nhưng phá vỡ bất biến chung.

Các lựa chọn có thể gồm:

- Khóa một hàng chủ đại diện cho ca trực trước khi kiểm tra.
- Dùng `SERIALIZABLE` và xử lý serialization failure.
- Mô hình hóa bất biến bằng ràng buộc hoặc cấu trúc dữ liệu phù hợp nếu RDBMS hỗ trợ.
- Dùng một thao tác cập nhật có điều kiện tập trung ở database.

### 12.2. Không dùng version để thay thế transaction nhiều bước

Nếu một thao tác cập nhật hai bảng phải thành công cùng nhau, cần transaction. Version check trên bảng thứ nhất không làm cho thay đổi bảng thứ hai tự động nguyên tử.

Ví dụ:

```sql
BEGIN;

UPDATE products
SET unit_price = 520000,
    version = version + 1
WHERE product_id = 501
  AND version = 1
RETURNING product_id;

-- Chỉ tiếp tục nếu đúng một hàng được cập nhật.
-- Các cập nhật liên quan khác thuộc cùng transaction.

COMMIT;
```

Nếu không có hàng trả về, ứng dụng phải rollback hoặc xử lý nhánh conflict phù hợp. Nếu cập nhật liên quan sau đó thất bại, rollback transaction để không để lại một nửa thay đổi.

## 13. Optimistic locking và isolation level

Kiểm tra version ở ứng dụng là một **quy ước ghi dữ liệu**; isolation level là cơ chế mà database dùng để điều phối các transaction đồng thời. Chúng có liên quan nhưng không đồng nghĩa.

| Cơ chế | Bảo vệ điều gì? | Giới hạn |
|---|---|---|
| `READ COMMITTED` | Mỗi statement đọc snapshot phù hợp và các thao tác ghi có khóa theo quy tắc DB | Không tự ngăn mọi bất biến nhiều hàng |
| `SELECT FOR UPDATE` | Khóa hàng được chọn để phối hợp đọc-sửa | Cần transaction và giao thức thống nhất |
| Version check | Phát hiện hàng đã đổi kể từ lúc ứng dụng đọc | Chỉ bảo vệ những hàng/điều kiện có version được kiểm tra |
| `REPEATABLE READ` | Giữ snapshot nhất quán trong transaction theo cơ chế DB | Không tự bảo vệ mọi write skew trong mọi DB |
| `SERIALIZABLE` | Từ chối các lịch giao dịch không tương đương thứ tự tuần tự | Có thể trả serialization failure; ứng dụng cần retry |

Trong PostgreSQL, `REPEATABLE READ` dựa trên snapshot isolation; một số write skew vẫn có thể xảy ra nếu các giao dịch sửa các hàng khác nhau. `SERIALIZABLE` của PostgreSQL dùng cơ chế Serializable Snapshot Isolation để phát hiện một số phụ thuộc nguy hiểm và có thể hủy một transaction.

Không nên suy luận rằng “đã dùng optimistic locking” thì không cần quan tâm isolation. Cũng không nên nâng mọi transaction lên `SERIALIZABLE` mà không đo chi phí và thiết kế retry.

## 14. Deadlock, timeout và xử lý lỗi

Khóa bi quan làm tăng khả năng transaction phải chờ. Nếu các giao dịch lấy khóa theo thứ tự khác nhau, deadlock có thể xảy ra.

### 14.1. Deadlock minh họa

```mermaid
sequenceDiagram
    participant A as Session A
    participant B as Session B
    participant DB as Database
    A->>DB: Khóa hàng 1
    B->>DB: Khóa hàng 2
    A->>DB: Yêu cầu khóa hàng 2, phải chờ B
    B->>DB: Yêu cầu khóa hàng 1, phải chờ A
    DB-->>A: Phát hiện deadlock, hủy một transaction
    DB-->>B: Transaction còn lại có thể tiếp tục
```

Database thường phát hiện chu trình chờ và hủy một transaction để phá deadlock. Ứng dụng phải rollback/đóng transaction bị hủy, sau đó có thể retry **toàn bộ transaction** với giới hạn.

### 14.2. Giảm nguy cơ deadlock

- Khóa các hàng theo cùng thứ tự ổn định, ví dụ ID tăng dần.
- Giữ transaction ngắn; không gọi API bên ngoài trong khi giữ row lock nếu có thể tránh.
- Chỉ khóa những hàng cần thiết.
- Không chờ người dùng nhập liệu trong transaction đang giữ khóa.
- Đặt `lock_timeout` hợp lý và theo dõi thời gian chờ.
- Retry toàn bộ transaction sau deadlock/serialization failure, không retry một statement riêng lẻ dựa trên quyết định cũ.

### 14.3. Xử lý SQLSTATE PostgreSQL

Một số mã liên quan:

| SQLSTATE | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `40P01` | `deadlock_detected` | Rollback và cân nhắc retry toàn bộ transaction |
| `40001` | `serialization_failure` | Retry toàn bộ transaction với giới hạn |
| `55P03` | `lock_not_available` | Có thể do `NOWAIT` hoặc lock timeout; xử lý chờ/thử lại theo chính sách |
| `25P02` | `in_failed_sql_transaction` | Rollback hoặc rollback tới savepoint trước khi tiếp tục |
| `23505` | `unique_violation` | Phân tích xung đột khóa duy nhất; không retry mù |
| `23514` | `check_violation` | Sửa dữ liệu/logic; không retry cùng đầu vào |

Driver có thể bọc SQLSTATE trong exception riêng. Hãy dùng mã lỗi có cấu trúc, không phân loại bằng cách tìm chuỗi tiếng Anh trong thông báo.

## 15. Thiết kế version column an toàn

Một chiến lược version chỉ hoạt động nếu **mọi đường ghi có thể thay đổi hàng đều duy trì version đúng cách**.

### 15.1. Quy tắc cần thống nhất

1. Mỗi hàng có version ban đầu, ví dụ 1.
2. Mỗi cập nhật ảnh hưởng đến dữ liệu được bảo vệ phải tăng version.
3. Mọi lệnh cập nhật từ ứng dụng phải kiểm tra version đã đọc.
4. Không cho một script hoặc dịch vụ khác ghi hàng mà quên tăng version.
5. Xử lý trường hợp hàng bị xóa hoặc không tồn tại.
6. Nếu dùng version số nguyên, cân nhắc kiểu đủ lớn như `BIGINT`.
7. Các thao tác bulk update, migration và job nền cũng phải tuân thủ chính sách.

### 15.2. Dùng trigger để tăng version?

Có thể dùng trigger để tự tăng version khi hàng thay đổi, nhưng cần thiết kế cẩn thận: nếu trigger tự tăng version trong khi ứng dụng cũng tăng, có thể tăng hai lần; nếu câu lệnh không kiểm tra version, trigger **không tự ngăn lost update**.

Cốt lõi vẫn là câu lệnh ghi phải có điều kiện kiểu:

```sql
WHERE product_id = $id
  AND version = $expected_version
```

Trigger chỉ có thể hỗ trợ duy trì metadata; nó không thay thế compare-and-swap.

### 15.3. Không dùng updated_at như version nếu không hiểu độ chính xác

Timestamp có thể phù hợp cho optimistic check nếu được cập nhật chắc chắn và so sánh chính xác. Nhưng timestamp có thể bị trùng hoặc bị thay đổi theo quy tắc hệ thống. Một `BIGINT version` thường rõ nghĩa và ít phụ thuộc độ phân giải thời gian hơn.

### 15.4. Cập nhật trực tiếp ngoài ứng dụng

Nếu DBA chạy:

```sql
UPDATE products
SET unit_price = 530000
WHERE product_id = 501;
```

mà không tăng version, một ứng dụng đang giữ version cũ có thể không phát hiện thay đổi ngoài quy ước. Vì thế, phải quản lý mọi đường ghi hoặc đặt logic tăng version ở một cơ chế tập trung được kiểm soát. Không nên để các luồng ghi tùy ý phá vỡ hợp đồng concurrency.

## 16. Kiểm thử hai chiến lược bằng hai phiên

Để hiểu khác biệt, hãy mở **hai kết nối PostgreSQL độc lập** (hai tab SQL hoặc hai terminal). Không thể kiểm tra đầy đủ cạnh tranh bằng cách chạy tuần tự mọi câu lệnh trong một session.

### 16.1. Kiểm thử khóa bi quan

Tạo dữ liệu:

```sql
CREATE TABLE stock_demo (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO stock_demo VALUES (1, 1);
```

**Session A:**

```sql
BEGIN;

SELECT quantity
FROM stock_demo
WHERE product_id = 1
FOR UPDATE;

-- Tạm dừng ở đây, chưa COMMIT.
```

**Session B:**

```sql
BEGIN;

SELECT quantity
FROM stock_demo
WHERE product_id = 1
FOR UPDATE;

-- Lệnh này phải chờ Session A giải phóng khóa.
```

**Quay lại Session A:**

```sql
UPDATE stock_demo
SET quantity = quantity - 1
WHERE product_id = 1
  AND quantity >= 1;

COMMIT;
```

Sau khi A commit, B tiếp tục. Ở `READ COMMITTED`, B sẽ thấy phiên bản hàng mới phù hợp sau khi chờ. Nếu B thực hiện cập nhật có điều kiện `quantity >= 1`, nó sẽ không trừ thêm được vì số lượng đã về 0.

### 16.2. Kiểm thử optimistic version

Tạo bảng:

```sql
CREATE TABLE version_demo (
    item_id BIGINT PRIMARY KEY,
    item_name TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);

INSERT INTO version_demo (item_id, item_name)
VALUES (1, 'Bản nháp');
```

Cả A và B đọc `version = 1`.

**Session A:**

```sql
UPDATE version_demo
SET item_name = 'Bản sửa của A',
    version = version + 1
WHERE item_id = 1
  AND version = 1
RETURNING item_id, item_name, version;
```

A nhận một hàng, version thành 2.

**Session B:**

```sql
UPDATE version_demo
SET item_name = 'Bản sửa của B',
    version = version + 1
WHERE item_id = 1
  AND version = 1
RETURNING item_id, item_name, version;
```

B nhận **0 hàng**. Đây là conflict được phát hiện tại lúc ghi.

Nếu A chưa commit và B chạy câu lệnh, B có thể phải chờ theo cơ chế khóa ghi; sau khi A commit, PostgreSQL ở `READ COMMITTED` đánh giá lại điều kiện cập nhật trên hàng mới và B vẫn không khớp version 1. Nếu A rollback, B có thể cập nhật thành công vì version 1 vẫn còn.

### 16.3. Không dùng dữ liệu test chung với production

Thử nghiệm khóa và transaction cần dữ liệu riêng, quyền phù hợp và môi trường kiểm soát. Không cố tình giữ khóa hoặc tạo deadlock trên bảng sản xuất để học.

## 17. Chọn chiến lược theo tình huống

| Tình huống | Hướng nên cân nhắc | Lý do |
|---|---|---|
| Người dùng mở form, sửa trong vài phút rồi lưu | Optimistic version | Không giữ transaction/khóa trong lúc người dùng suy nghĩ |
| Trừ một đơn vị tồn kho | `UPDATE ... WHERE quantity >= 1` | Kiểm tra và giảm trên cùng hàng trong một câu lệnh |
| Chuyển tiền giữa hai tài khoản | Khóa bi quan trong transaction ngắn, hoặc cập nhật có điều kiện được thiết kế kỹ | Cần kiểm soát hai hàng và bất biến tiền |
| Worker lấy job từ hàng đợi | `FOR UPDATE SKIP LOCKED` kết hợp lease/state | Worker khác bỏ qua job đang được xử lý |
| Nhiều người sửa cùng một tài liệu, xung đột ít | Optimistic version | Phát hiện và yêu cầu hợp nhất khi cần |
| Đặt ghế duy nhất | `UNIQUE` trên ghế/sự kiện cùng transaction; có thể khóa theo thiết kế | Ràng buộc duy nhất là lớp bảo vệ trực tiếp |
| Bất biến liên quan nhiều hàng | Khóa hàng chủ hoặc `SERIALIZABLE` cùng retry, ràng buộc phù hợp | Version từng hàng có thể không đủ |
| Cập nhật batch rất lớn | Phân lô, khóa có kế hoạch, đánh giá isolation | Tránh giữ khóa quá lâu và gây tắc nghẽn |

### 17.1. Câu hỏi quyết định

Trước khi chọn, hãy hỏi:

1. Xung đột xảy ra thường xuyên đến mức nào?
2. Người dùng giữ dữ liệu đã đọc trong bao lâu trước khi ghi?
3. Có thể chấp nhận yêu cầu bị từ chối để tải lại không?
4. Một thao tác tác động một hàng hay nhiều hàng?
5. Có thể biểu đạt điều kiện ngay trong `UPDATE` hoặc `UNIQUE` không?
6. Có bao nhiêu đường ghi, và tất cả có tuân thủ cùng quy tắc không?
7. Khi timeout, deadlock hoặc serialization failure, ứng dụng có retry an toàn không?
8. Có cần bảo vệ bất biến nhiều hàng hoặc giữa nhiều dịch vụ không?

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Hậu quả | Cách hiểu đúng |
|---|---|---|
| “`FOR UPDATE` khóa cả bảng.” | Hiểu sai khả năng truy cập của phiên khác | Nó khóa các hàng được chọn theo chế độ khóa tương ứng |
| “`SELECT FOR UPDATE` ngoài transaction vẫn giữ khóa tới UPDATE sau.” | Khóa có thể được giải phóng ngay khi statement autocommit kết thúc | Đọc khóa và cập nhật phải cùng transaction |
| “Đã dùng row lock thì không thể deadlock.” | Giao dịch vẫn có thể khóa nhiều hàng theo thứ tự khác nhau | Thống nhất thứ tự khóa, xử lý deadlock |
| “Optimistic locking không dùng khóa database.” | Hiểu nhầm cơ chế thực thi | UPDATE vẫn cần khóa ghi ngắn ở DB; ứng dụng không giữ khóa trong lúc người dùng chỉnh sửa |
| “Có cột version là đủ.” | Đường ghi quên tăng version vẫn gây lost update | Mọi đường ghi phải tuân thủ hợp đồng version |
| “UPDATE trả 0 hàng là thành công vì không có SQL error.” | Ứng dụng báo lưu thành công sai | Phân biệt conflict, not-found và điều kiện không khớp |
| “Sau conflict cứ lấy version mới rồi gửi payload cũ.” | Có thể ghi đè thay đổi mới | Tải dữ liệu mới và hợp nhất theo ý định |
| “Version từng hàng ngăn write skew.” | Bất biến nhiều hàng vẫn có thể bị phá | Dùng khóa chung, constraint hoặc SERIALIZABLE phù hợp |
| “Timestamp luôn là version duy nhất.” | Có thể gặp độ phân giải/trùng hoặc cập nhật không nhất quán | Version số nguyên thường rõ ràng hơn |
| “SERIALIZABLE và optimistic locking là một.” | Nhầm isolation DB với quy ước version ứng dụng | Chúng có thể kết hợp, bảo vệ các phạm vi khác nhau |
| “Retry chỉ cần chạy lại câu UPDATE.” | Bỏ qua kiểm tra và quyết định dựa trên trạng thái cũ | Retry toàn bộ transaction khi transaction đã bị hủy |
| “SKIP LOCKED bảo đảm FIFO.” | Job cũ có thể bị bỏ qua khi đang bị khóa | Đây là công cụ phân phối công việc, không phải bảo đảm thứ tự tuyệt đối |

## 19. Quy trình thiết kế và triển khai

### Bước 1. Xác định tài nguyên và bất biến

Viết rõ hàng nào hoặc tập hàng nào cần bảo vệ. Ví dụ: tồn kho theo `product_id` không âm; mỗi ghế trong một sự kiện chỉ được bán một lần; hồ sơ không được ghi đè phiên bản đã thay đổi.

### Bước 2. Chọn cơ chế ở đúng phạm vi

- Một hàng và điều kiện đơn giản: cân nhắc `UPDATE` có điều kiện.
- Một số hàng cần đọc rồi cập nhật: cân nhắc `SELECT FOR UPDATE`.
- Form mở lâu, ít xung đột: cân nhắc version column.
- Duy nhất nghiệp vụ: dùng `UNIQUE` hoặc unique partial index.
- Bất biến nhiều hàng: xem khóa chung, isolation `SERIALIZABLE` và retry.

### Bước 3. Xác định hành vi khi xung đột

Ứng dụng phải biết cập nhật 0 hàng nghĩa là gì, có tải lại hay không, có hợp nhất trường hay không và thông báo nào phù hợp. Không để client tự suy diễn.

### Bước 4. Xác định timeout và retry

Đặt giới hạn chờ khóa, thời gian transaction, số lần retry và backoff. Retry phải dựa trên phân loại lỗi, không áp dụng chung cho mọi exception.

### Bước 5. Kiểm tra mọi đường ghi

API, job nền, import, script quản trị và migration đều có thể sửa dữ liệu. Nếu một đường ghi bỏ qua version hoặc giao thức khóa, bảo vệ sẽ không còn đầy đủ.

### Bước 6. Thử nghiệm đồng thời

Mở nhiều session và tái hiện lost update, lock wait, version conflict, deadlock và retry. Kiểm tra trạng thái cuối cùng theo bất biến, không chỉ xem câu SQL có chạy không.

### Bước 7. Theo dõi sau triển khai

Đo lock wait, deadlock, conflict rate, số lần retry, thời gian transaction, số cập nhật 0 hàng và tỷ lệ người dùng phải tải lại form. Dùng số liệu thực tế để điều chỉnh chiến lược.

## 20. Bài tập tự kiểm tra

### Bài 1. Nhận diện lost update

Số dư ban đầu 1.000. A và B cùng đọc số dư. A muốn trừ 100, B muốn trừ 200. Cả hai ghi lại số dư tính từ giá trị đã đọc.

**Hỏi:** Nếu B ghi sau A, kết quả cuối có thể là bao nhiêu? Vì sao sai?

**Đáp án:** Có thể là 800 thay vì 700, vì B ghi đè kết quả của A bằng phép tính dựa trên snapshot cũ.

### Bài 2. Chọn chiến lược cho form

Một nhân viên mở form chỉnh sửa mô tả sản phẩm, có thể để form mở 10 phút trước khi lưu. Có nên giữ `SELECT FOR UPDATE` trong suốt 10 phút không?

**Đáp án:** Không nên. Giữ transaction và khóa lâu gây chờ, chiếm connection và nguy cơ deadlock. Dùng version column để phát hiện dữ liệu thay đổi khi lưu thường phù hợp hơn.

### Bài 3. Đọc kết quả optimistic update

Câu lệnh `UPDATE ... WHERE id = 5 AND version = 3 RETURNING *` trả về 0 hàng.

**Hỏi:** Ứng dụng nên kết luận gì?

**Đáp án:** Không có hàng nào khớp điều kiện. Có thể hàng không tồn tại hoặc version không còn là 3. Cần truy vấn/kiểm tra trạng thái mới theo chính sách, không báo lưu thành công.

### Bài 4. Giải thích NOWAIT

Một session đã khóa hàng bằng `FOR UPDATE`. Session khác chạy `FOR UPDATE NOWAIT`.

**Hỏi:** Điều gì xảy ra?

**Đáp án:** Session thứ hai không chờ; PostgreSQL trả lỗi nếu hàng đang bị khóa xung đột. Trong transaction tường minh, cần rollback hoặc rollback tới savepoint trước khi tiếp tục.

### Bài 5. Tồn kho cuối cùng

Bảng inventory có quantity = 1. Hai phiên chạy cùng câu:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 501
  AND quantity >= 1
RETURNING quantity;
```

**Hỏi:** Có thể cả hai cùng giảm thành -1 không nếu không có lỗi thiết kế khác?

**Đáp án:** Với PostgreSQL và điều kiện cập nhật trên cùng hàng, các updater cạnh tranh được phối hợp bằng khóa ghi; câu lệnh thứ hai đánh giá điều kiện trên phiên bản hàng phù hợp sau khi chờ. Khi quantity đã là 0, điều kiện không còn đúng và câu lệnh không cập nhật hàng. `CHECK (quantity >= 0)` là lớp bảo vệ bổ sung.

### Bài 6. Vì sao tăng version cùng UPDATE?

Một ứng dụng kiểm tra version bằng `SELECT`, sau đó `UPDATE` không có điều kiện version và tăng version ở câu lệnh khác.

**Hỏi:** Có ngăn được hai phiên cùng ghi không?

**Đáp án:** Không. Hai phiên có thể cùng vượt qua kiểm tra trước khi bên nào ghi. Điều kiện `WHERE version = expected` và `version = version + 1` phải nằm trong cùng câu `UPDATE` nguyên tử.

### Bài 7. Version từng hàng có ngăn write skew?

Hai bác sĩ mỗi người có một hàng và version riêng. Cả hai cùng thấy có hai bác sĩ trực rồi mỗi người cập nhật hàng của mình với version đúng để nghỉ.

**Hỏi:** Điều gì có thể xảy ra?

**Đáp án:** Cả hai cập nhật hàng khác nhau có thể thành công, khiến không còn ai trực. Version từng hàng không bảo vệ bất biến nhiều hàng; cần khóa chung hoặc `SERIALIZABLE` cùng retry và kiểm tra nghiệp vụ.

### Bài 8. Deadlock

Session A khóa hàng 1 rồi chờ hàng 2. Session B khóa hàng 2 rồi chờ hàng 1.

**Hỏi:** Cách giảm nguy cơ?

**Đáp án:** Quy định mọi giao dịch khóa theo cùng thứ tự, ví dụ ID tăng dần; giữ transaction ngắn và xử lý `40P01` bằng retry toàn bộ transaction khi an toàn.

### Bài 9. Dữ liệu form đã cũ

A đổi giá sản phẩm từ 500.000 lên 520.000. B đã đọc giá cũ và chỉ định sửa mô tả. Optimistic locking với một version cho cả hàng từ chối cập nhật của B.

**Hỏi:** Đây có nhất thiết là lỗi không?

**Đáp án:** Không. Đó là xung đột được phát hiện theo chính sách version toàn hàng. Ứng dụng có thể tải giá mới và hợp nhất trường mô tả nếu nghiệp vụ cho phép, thay vì ghi đè toàn bộ payload cũ.

### Bài 10. Chọn cơ chế

Một worker lấy các công việc sẵn sàng từ hàng đợi, nhiều worker chạy cùng lúc và không muốn chờ trên cùng một job.

**Hỏi:** PostgreSQL hỗ trợ tùy chọn nào?

**Đáp án:** `FOR UPDATE SKIP LOCKED` có thể bỏ qua các hàng đang bị khóa để worker khác lấy hàng khác. Cần thêm trạng thái/lease và phục hồi job bị bỏ dở; không đảm bảo FIFO tuyệt đối.

### Bài 11. So sánh với SERIALIZABLE

Ứng dụng đã dùng version column để cập nhật hồ sơ một hàng. Có thể bỏ qua mọi vấn đề isolation cho các transaction khác trong hệ thống không?

**Đáp án:** Không. Version column chỉ bảo vệ các cập nhật tuân thủ điều kiện version trên những hàng tương ứng. Các bất biến nhiều hàng hoặc giao dịch khác vẫn cần isolation, khóa và ràng buộc phù hợp.

### Bài 12. Trắc nghiệm

Phát biểu nào đúng nhất?

A. `SELECT FOR UPDATE` giữ khóa sau khi autocommit kết thúc để câu UPDATE tiếp theo dùng lại.

B. Optimistic locking phát hiện xung đột bằng cách kiểm tra version tại câu UPDATE.

C. Có cột version là đủ kể cả khi một script khác cập nhật mà không tăng version.

D. `SKIP LOCKED` bảo đảm worker luôn lấy job cũ nhất.

**Đáp án:** **B**. A sai vì khóa được giải phóng khi transaction kết thúc; C sai vì mọi đường ghi phải tuân thủ version; D sai vì hàng đang khóa có thể bị bỏ qua.

## 21. Tổng kết

**Khóa bi quan** và **kiểm tra phiên bản lạc quan** là hai cách phối hợp cập nhật khi nhiều phiên cùng truy cập dữ liệu:

- **Khóa bi quan** lấy khóa trước khi đọc-sửa, giúp các giao dịch cạnh tranh trên hàng phải chờ hoặc thất bại. Cần giữ transaction ngắn, khóa đúng phạm vi, thống nhất thứ tự khóa và xử lý deadlock/timeout.
- **Optimistic version checking** lưu phiên bản đã đọc và chỉ cập nhật khi version hiện tại vẫn khớp. Câu `UPDATE ... WHERE id = ? AND version = ?` phải tăng version trong cùng thao tác; cập nhật 0 hàng là conflict cần xử lý.
- **Cập nhật có điều kiện** như giảm tồn kho khi `quantity >= 1` có thể là cách gọn để bảo vệ bất biến một hàng mà không cần đọc trước.
- **Ràng buộc toàn vẹn vẫn cần thiết.** Khóa và version không thay thế PK, FK, UNIQUE, CHECK, idempotency hoặc kiểm soát bất biến nhiều hàng.
- **Isolation level và ứng dụng phối hợp với nhau.** Version từng hàng không ngăn mọi write skew; bất biến nhiều hàng có thể cần khóa chung hoặc SERIALIZABLE và retry.
- **Xung đột phải được phản hồi đúng.** Không ghi đè payload cũ sau conflict, không báo thành công khi UPDATE tác động 0 hàng và không retry mù các giao dịch không idempotent.

Hãy bắt đầu từ **bất biến nghiệp vụ và mẫu truy cập đồng thời**: tài nguyên nào bị tranh chấp, người dùng giữ dữ liệu đã đọc bao lâu, xung đột thường xuyên tới đâu và ứng dụng có thể hợp nhất hay phải từ chối. Từ đó chọn khóa bi quan, version lạc quan hoặc cập nhật có điều kiện, rồi kiểm thử bằng nhiều phiên để chứng minh trạng thái cuối vẫn hợp lệ.

