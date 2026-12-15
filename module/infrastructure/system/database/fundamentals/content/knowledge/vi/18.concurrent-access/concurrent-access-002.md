# Cập nhật bị mất và thao tác kiểm tra rồi mới ghi

Một kho hàng còn **10 chiếc** của một sản phẩm. Hai nhân viên cùng xử lý đơn, mỗi người cần lấy 7 chiếc. Cả hai cùng đọc thấy tồn kho là 10, cùng kết luận “đủ hàng”, rồi mỗi người ghi tồn kho mới là 3. Nếu hệ thống không phối hợp hai giao dịch, kho có thể xác nhận **14 chiếc đã được bán trong khi chỉ có 10 chiếc ban đầu**. Một lần cập nhật đã ghi đè kết quả của lần kia; đây là **lost update (cập nhật bị mất)**. Việc kiểm tra số lượng rồi mới thực hiện thao tác còn tạo ra **check-then-act race condition**: điều kiện đúng lúc kiểm tra có thể không còn đúng lúc ghi.

Hai vấn đề này thường xuất hiện trong ứng dụng nhiều người dùng, nơi các giao dịch đọc và ghi cùng một dữ liệu. Cách xử lý cần phối hợp **câu lệnh SQL nguyên tử, khóa, ràng buộc toàn vẹn, mức cô lập giao dịch và logic retry**. Không thể chỉ dựa vào việc mỗi câu SQL riêng lẻ chạy thành công.

Bài thuộc chương **Truy cập đồng thời** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung liên hệ trực tiếp với giao dịch, khóa, ràng buộc, SQL, tính nhất quán, chỉ mục và vận hành DBMS. Ví dụ sử dụng PostgreSQL; chi tiết hành vi khóa và isolation level có thể khác giữa các hệ quản trị.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **lost update** và **check-then-act** bằng lịch thực thi của hai giao dịch đồng thời.
2. Phân biệt việc đọc dữ liệu cũ với việc cập nhật trên giá trị hiện hành của DBMS.
3. Dùng **atomic conditional UPDATE** để kiểm tra điều kiện và thay đổi dữ liệu trong cùng một câu lệnh.
4. Dùng **SELECT ... FOR UPDATE** để khóa hàng trước khi đọc và quyết định cập nhật.
5. Dùng **optimistic concurrency control** với cột phiên bản và điều kiện cập nhật có kiểm tra.
6. Sử dụng PK, UNIQUE, CHECK và các thao tác như `INSERT ... ON CONFLICT` để bảo vệ các quy tắc chống trùng.
7. So sánh cách PostgreSQL xử lý `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE`.
8. Nhận biết deadlock, serialization failure và kết quả không rõ khi client mất kết nối; xây dựng chiến lược retry an toàn.

## 2. Truy cập đồng thời và lịch thực thi

Một **transaction** gồm một hoặc nhiều câu lệnh đọc/ghi được DBMS quản lý như một đơn vị. Khi nhiều người dùng làm việc cùng lúc, các thao tác có thể xen kẽ nhau.

Ví dụ:

- Giao dịch **T1** đọc tồn kho.
- Giao dịch **T2** cũng đọc tồn kho trước khi T1 ghi.
- T1 và T2 cùng đưa ra quyết định dựa trên một giá trị cũ.
- Một giao dịch ghi sau có thể ghi đè hoặc làm vô hiệu kết quả của giao dịch trước.

Đây là lý do phải xem **lịch thực thi (schedule)**, tức thứ tự các thao tác của nhiều transaction, thay vì chỉ đọc từng câu SQL riêng lẻ.

### 2.1. Bảng tồn kho minh họa

Ta dùng một sản phẩm có:

| product_id | product_name | available_qty | version |
|---:|---|---:|---:|
| 1 | Bàn phím cơ | 10 | 0 |

Ý nghĩa:

- `available_qty`: số lượng còn có thể bán.
- `version`: số phiên bản, tăng mỗi khi một giao dịch cập nhật hàng này thành công.
- Quy tắc nghiệp vụ: tồn kho không được âm; một yêu cầu bán chỉ được chấp nhận nếu còn đủ số lượng.

Mục tiêu khi hai người cùng mua 7 chiếc là **chỉ một yêu cầu thành công**, yêu cầu còn lại phải bị từ chối hoặc thử lại sau khi kiểm tra tồn kho mới.

## 3. Lost update — cập nhật bị mất

Lost update xảy ra khi hai giao dịch cùng đọc một giá trị, tự tính giá trị mới dựa trên dữ liệu đó, rồi ghi kết quả khiến thay đổi của giao dịch kia bị ghi đè.

### 3.1. Ví dụ với hai phiên PostgreSQL

Giả sử cả hai phiên đều đọc `available_qty = 10` và ứng dụng tự tính `10 - 7 = 3`.

| Thời điểm | Phiên T1 | Phiên T2 |
|---|---|---|
| 1 | `BEGIN` | |
| 2 | `SELECT available_qty` → 10 | |
| 3 | | `BEGIN` |
| 4 | | `SELECT available_qty` → 10 |
| 5 | `UPDATE ... SET available_qty = 3` | |
| 6 | `COMMIT` | |
| 7 | | `UPDATE ... SET available_qty = 3` |
| 8 | | `COMMIT` |

Trạng thái cuối là 3. Hai yêu cầu đã được ứng dụng coi là thành công, nhưng tồn kho chỉ giảm 7 thay vì 14. Một lần giảm đã **mất** do lần ghi sau đặt lại cùng một giá trị tính từ dữ liệu cũ.

### 3.2. SQL tái hiện lỗi

Chuẩn bị bảng trong database học tập:

```sql
CREATE SCHEMA training_concurrency;

CREATE TABLE training_concurrency.inventory (
    product_id BIGINT PRIMARY KEY,
    product_name TEXT NOT NULL,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO training_concurrency.inventory
    (product_id, product_name, available_qty)
VALUES (1, 'Bàn phím cơ', 10);
```

Chạy các lệnh dưới đây trong **hai phiên SQL riêng**. Thứ tự xen kẽ là quan trọng.

**Phiên T1:**

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
-- 10

-- Ứng dụng tính 10 - 7 = 3.
UPDATE training_concurrency.inventory
SET available_qty = 3
WHERE product_id = 1;

COMMIT;
```

**Phiên T2** cần bắt đầu và đọc giá trị 10 **trước khi T1 thực hiện UPDATE**:

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
-- 10

-- Sau khi T1 commit, T2 ghi giá trị 3 đã tính từ lần đọc cũ.
UPDATE training_concurrency.inventory
SET available_qty = 3
WHERE product_id = 1;

COMMIT;
```

Nếu T2 gửi câu `UPDATE` khi T1 vẫn đang giữ khóa hàng, câu lệnh T2 sẽ chờ. Khi T1 commit, ở mức mặc định PostgreSQL `READ COMMITTED`, T2 có thể cập nhật phiên bản hàng mới nhất nhưng vẫn đặt `available_qty = 3` vì giá trị này là hằng số ứng dụng đã tính trước. Kết quả của T1 bị ghi đè về mặt nghiệp vụ.

`CHECK (available_qty >= 0)` không ngăn được lỗi này: giá trị 3 vẫn không âm. Constraint bảo vệ **miền giá trị**, nhưng không biết rằng hai yêu cầu bán đã cùng sử dụng một lượng tồn kho cũ.

### 3.3. Vì sao UPDATE vẫn có khóa mà vẫn lost update?

PostgreSQL khóa hàng khi cập nhật và không cho hai câu UPDATE đồng thời ghi cùng một phiên bản hàng theo cách không kiểm soát. Nhưng khóa hàng không tự biết rằng ứng dụng đã đọc giá trị 10 từ trước và tính giá trị 3 ở bên ngoài.

T2 có thể chờ T1, rồi ghi 3 lên phiên bản mới nhất. Đây là một thao tác ghi tuần tự về mặt vật lý, nhưng **giá trị được ghi đã được tính trên trạng thái cũ**. Cần kết hợp khóa với cách tính toán/điều kiện cập nhật phù hợp.

## 4. Check-then-act — kiểm tra rồi mới thực hiện

**Check-then-act** là mẫu xử lý:

1. Đọc hoặc kiểm tra một điều kiện.
2. Nếu điều kiện đúng, thực hiện hành động.

Vấn đề xuất hiện khi có khoảng thời gian giữa hai bước, và một transaction khác có thể thay đổi dữ liệu trong khoảng đó. Hiện tượng này còn được gọi là **TOCTOU (time-of-check to time-of-use)**.

### 4.1. Hai người cùng đặt mua hàng

Hai nhân viên cùng chạy:

```sql
SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1;
```

Mỗi người thấy 10, sau đó ứng dụng kiểm tra `available_qty >= 7` và quyết định tạo đơn. Nếu cả hai cùng tạo đơn mà không giữ chỗ hoặc cập nhật tồn kho có điều kiện, hệ thống có thể nhận đơn cho 14 chiếc trong khi chỉ có 10 chiếc.

Đọc thành công không tạo ra quyền độc quyền đối với giá trị đã đọc. **Điều kiện phải được kiểm tra tại thời điểm thay đổi có hiệu lực**, hoặc phải được bảo vệ bằng khóa/constraint.

### 4.2. Những tình huống check-then-act thường gặp

| Nghiệp vụ | Bước kiểm tra | Hành động sau đó | Rủi ro khi đồng thời |
|---|---|---|---|
| Đặt vé | Kiểm tra còn ghế | Ghi đặt chỗ | Hai người nhận cùng ghế |
| Đăng ký tên người dùng | Kiểm tra username chưa tồn tại | INSERT tài khoản | Hai phiên cùng tạo một tên |
| Trừ tồn kho | Kiểm tra số lượng đủ | Trừ số lượng, tạo đơn | Bán vượt tồn kho |
| Giới hạn số thành viên | Đếm số thành viên hiện có | Thêm thành viên | Vượt giới hạn |
| Chuyển trạng thái công việc | Kiểm tra trạng thái là `PENDING` | Đổi sang `APPROVED` | Hai người cùng duyệt hoặc ghi đè quyết định |

Không phải mọi kiểm tra đều sai. Vấn đề là **điều kiện có thể thay đổi bởi transaction khác** mà hệ thống không khóa, không kiểm tra lại hoặc không có constraint bảo vệ.

## 5. Giải pháp 1: atomic conditional UPDATE

Một cách thường đơn giản và hiệu quả là gộp **kiểm tra điều kiện và cập nhật** vào cùng một câu lệnh:

```sql
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 7
WHERE product_id = 1
  AND available_qty >= 7
RETURNING product_id, available_qty;
```

Điểm quan trọng:

- DBMS kiểm tra `available_qty >= 7` và cập nhật trên cùng một thao tác SQL.
- Khi hai phiên cùng chạy, thao tác cập nhật trên cùng hàng được phối hợp bằng khóa hàng.
- Trong PostgreSQL `READ COMMITTED`, nếu một UPDATE phải chờ transaction khác cập nhật cùng hàng, PostgreSQL đánh giá lại điều kiện WHERE trên phiên bản hàng mới nhất trước khi cập nhật.
- Sau khi phiên đầu giảm 10 xuống 3 và commit, phiên sau đánh giá lại `available_qty >= 7`; điều kiện sai nên không cập nhật hàng nào.

### 5.1. Cách đọc kết quả RETURNING

| Kết quả | Ý nghĩa | Xử lý ứng dụng |
|---|---|---|
| Trả về đúng 1 hàng | Đã giữ/trừ được số lượng theo điều kiện | Tiếp tục tạo đơn trong cùng transaction rồi commit |
| Không trả hàng nào | Không có sản phẩm phù hợp hoặc số lượng không đủ | Từ chối yêu cầu hoặc báo hết hàng |
| Phát sinh lỗi SQL | Transaction/câu lệnh thất bại | Rollback và phân loại lỗi; không coi là thành công |

Không được bỏ qua số hàng trả về. Nếu câu lệnh không cập nhật hàng nào mà ứng dụng vẫn tạo đơn, thao tác kiểm tra đã bị tách rời khỏi hành động và lỗi check-then-act quay trở lại.

### 5.2. Kết hợp giữ hàng và tạo reservation

Ví dụ dưới đây gộp cập nhật tồn kho và chèn bản ghi giữ hàng vào **một câu lệnh**:

```sql
CREATE TABLE training_concurrency.reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES training_concurrency.inventory(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    request_key UUID NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

```sql
WITH reserved AS (
    UPDATE training_concurrency.inventory
    SET available_qty = available_qty - $2
    WHERE product_id = $1
      AND $2 > 0
      AND available_qty >= $2
    RETURNING product_id
)
INSERT INTO training_concurrency.reservations
    (product_id, quantity, request_key)
SELECT product_id, $2, $3
FROM reserved
RETURNING reservation_id, product_id, quantity;
```

`$1`, `$2`, `$3` là tham số của prepared statement (lần lượt là mã sản phẩm, số lượng, request key). Nếu không đủ hàng, CTE `reserved` trả 0 dòng nên không có reservation nào được chèn. Nếu INSERT vi phạm UNIQUE của `request_key`, cả câu lệnh thất bại; thay đổi tồn kho trong cùng câu lệnh cũng không được commit riêng lẻ.

Với retry cùng `request_key`, ứng dụng cần xử lý lỗi trùng khóa bằng cách đọc reservation đã tồn tại để trả lại kết quả trước đó, không thực hiện một lần trừ kho mới. Không dùng `ON CONFLICT DO NOTHING` một cách ngây thơ trong câu lệnh này: nếu CTE đã trừ kho nhưng INSERT bị bỏ qua do xung đột, ứng dụng có thể vô tình commit phần trừ kho. Cần thiết kế idempotency sao cho toàn bộ thao tác được xử lý như một đơn vị.

### 5.3. Vì sao cách này chống lost update?

Hai giao dịch không còn ghi một hằng số được tính từ lần đọc cũ. Chúng cùng yêu cầu DBMS thực hiện:

```text
available_qty = giá trị hiện hành - số lượng cần lấy
```

với điều kiện `available_qty >= số lượng cần lấy`. Thao tác trên một hàng được tuần tự hóa bởi cơ chế khóa và kiểm tra lại điều kiện phù hợp với isolation level. Một giao dịch thành công giảm số lượng; giao dịch còn lại thấy số lượng mới và không thể giảm tiếp nếu không đủ.

**Đây thường là lựa chọn tốt nhất** khi quy tắc nghiệp vụ có thể diễn đạt thành một câu UPDATE có điều kiện trên cùng hàng.

## 6. Giải pháp 2: SELECT ... FOR UPDATE

Khi nghiệp vụ cần đọc nhiều thuộc tính, tính toán hoặc kiểm tra vài điều kiện trước khi cập nhật, có thể khóa hàng trước:

```sql
BEGIN;

SELECT available_qty
FROM training_concurrency.inventory
WHERE product_id = 1
FOR UPDATE;

-- Ứng dụng kiểm tra số lượng vừa đọc.
-- Nếu đủ:
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 7
WHERE product_id = 1;

-- Chèn đơn/giữ hàng liên quan trong cùng transaction.
COMMIT;
```

`FOR UPDATE` yêu cầu khóa hàng phù hợp cho đến khi transaction kết thúc. Giao dịch khác muốn cập nhật hoặc lấy khóa xung đột trên hàng đó phải chờ. Nhờ vậy, hai phiên không thể đồng thời dựa vào một giá trị hàng mà cả hai đều đang giữ quyền cập nhật.

### 6.1. Lịch thực thi khi dùng khóa

| Thời điểm | T1 | T2 |
|---|---|---|
| 1 | `BEGIN` | |
| 2 | `SELECT ... FOR UPDATE` → khóa hàng, đọc 10 | |
| 3 | | `BEGIN` |
| 4 | | `SELECT ... FOR UPDATE` → chờ T1 |
| 5 | Kiểm tra đủ, UPDATE 10 → 3 | |
| 6 | `COMMIT`, nhả khóa | |
| 7 | | Lấy được khóa và đọc phiên bản mới, số lượng 3 |
| 8 | | Kiểm tra 3 < 7, không đặt hàng; `ROLLBACK` |

Trong PostgreSQL ở `READ COMMITTED`, một câu lệnh `SELECT FOR UPDATE` chờ hàng bị transaction khác sửa sẽ khóa và trả phiên bản hàng đã cập nhật nếu transaction kia commit; nếu transaction kia rollback, nó xử lý theo phiên bản còn hiệu lực. Ở `REPEATABLE READ` hoặc `SERIALIZABLE`, tình huống hàng đã thay đổi kể từ snapshot có thể dẫn tới lỗi serialization; ứng dụng phải retry cả transaction.

### 6.2. Giữ transaction ngắn

Không nên giữ khóa trong lúc:

- Gọi dịch vụ thanh toán bên ngoài.
- Chờ người dùng xác nhận trên giao diện.
- Gửi email hoặc tải tệp.
- Thực hiện tác vụ mất nhiều giây không cần thiết.

Khóa lâu làm tăng thời gian chờ, giảm thông lượng và tăng nguy cơ deadlock. Nên thực hiện phần đọc/ghi cần khóa trong một transaction ngắn, còn các tác động bên ngoài nên thiết kế qua cơ chế phù hợp như outbox hoặc quy trình xác nhận riêng.

### 6.3. Khóa nhiều hàng và deadlock

Nếu T1 khóa hàng A rồi B, còn T2 khóa B rồi A, hai giao dịch có thể chờ lẫn nhau. Đây là **deadlock**. Một quy tắc hữu ích là khóa nhiều hàng theo cùng thứ tự ổn định (ví dụ tăng dần `product_id` hoặc `account_id`) trong mọi transaction.

DBMS có thể phát hiện và hủy một transaction để phá deadlock. Ứng dụng cần xử lý lỗi, rollback và retry có giới hạn với độ trễ ngẫu nhiên phù hợp; không nên lặp vô hạn.

## 7. Giải pháp 3: optimistic concurrency với version

Không phải ứng dụng nào cũng muốn khóa hàng ngay từ lúc đọc. Khi xung đột ít và có thể yêu cầu người dùng thử lại, có thể dùng **optimistic concurrency control**.

Ý tưởng:

1. Đọc hàng cùng cột `version`.
2. Ứng dụng tính giá trị mới.
3. Cập nhật chỉ khi `version` vẫn bằng phiên bản đã đọc.
4. Nếu không có hàng nào được cập nhật, dữ liệu đã thay đổi; báo xung đột hoặc đọc lại và thử lại.

### 7.1. Câu UPDATE có điều kiện phiên bản

Giả sử ứng dụng đọc được `available_qty = 10`, `version = 0`:

```sql
UPDATE training_concurrency.inventory
SET available_qty = 3,
    version = version + 1
WHERE product_id = 1
  AND version = 0
RETURNING available_qty, version;
```

Nếu một transaction khác đã cập nhật và tăng `version` lên 1, câu UPDATE cũ không còn khớp `version = 0`; nó trả 0 hàng. Ứng dụng nhận biết xung đột và không ghi đè dữ liệu mới.

### 7.2. Lịch hai phiên

| Bước | T1 | T2 |
|---|---|---|
| 1 | Đọc qty=10, version=0 | |
| 2 | | Đọc qty=10, version=0 |
| 3 | UPDATE WHERE version=0 → thành công, version=1 | |
| 4 | COMMIT | |
| 5 | | UPDATE WHERE version=0 → 0 hàng |
| 6 | | Phát hiện conflict; đọc lại và quyết định thử lại |

### 7.3. Khi nào dùng?

Optimistic concurrency phù hợp khi:

- Xung đột ghi hiếm.
- Thao tác đọc lâu hoặc người dùng chỉnh sửa trước khi lưu.
- Ứng dụng có thể thông báo “dữ liệu đã thay đổi, vui lòng tải lại”.
- Muốn tránh giữ khóa trong suốt thời gian người dùng suy nghĩ.

Không phù hợp nếu xung đột xảy ra liên tục và retry làm tăng tải đáng kể. Cột version cũng không thay thế các constraint nghiệp vụ như `CHECK`, `UNIQUE` hay FK.

## 8. Chặn race condition bằng constraint

Một số check-then-act có thể giải quyết trực tiếp bằng **ràng buộc duy nhất**.

### 8.1. Ví dụ username chưa tồn tại

```sql
CREATE TABLE training_concurrency.users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL UNIQUE
);
```

Mẫu dễ lỗi là kiểm tra trước khi chèn:

```sql
SELECT 1
FROM training_concurrency.users
WHERE username = 'an';
```

Nếu không thấy hàng, ứng dụng mới INSERT. Hai phiên có thể cùng thấy chưa có `an` rồi cùng INSERT. Vì vậy, ràng buộc `UNIQUE(username)` phải được đặt tại DBMS; bước SELECT chỉ có thể phục vụ thông báo sớm, không phải cơ chế bảo vệ tính duy nhất.

Sau đó dùng:

```sql
INSERT INTO training_concurrency.users (username)
VALUES ('an')
ON CONFLICT (username) DO NOTHING
RETURNING user_id;
```

Chỉ một phiên có thể tạo username đó. Phiên còn lại không chèn hàng và có thể đọc tài khoản đã tồn tại để trả kết quả phù hợp.

### 8.2. Constraint bảo vệ dữ liệu ở tầng DBMS

| Cơ chế | Ví dụ | Tác dụng |
|---|---|---|
| `PRIMARY KEY` | `user_id` | Ngăn hai hàng có cùng định danh |
| `UNIQUE` | `username` | Ngăn hai hàng cùng username |
| `CHECK` | `available_qty >= 0` | Ngăn trạng thái tồn kho âm |
| `FOREIGN KEY` | `order.customer_id` | Ngăn đơn trỏ tới khách không tồn tại |
| Conditional UPDATE | `WHERE available_qty >= quantity` | Kiểm tra và thay đổi số lượng trong cùng câu lệnh |
| Version check | `WHERE version = old_version` | Phát hiện dữ liệu đã thay đổi từ lúc đọc |

Constraint là hàng rào cuối cùng của dữ liệu. Kiểm tra ở ứng dụng giúp trải nghiệm tốt hơn, nhưng **không thay thế ràng buộc trong DBMS** khi nhiều ứng dụng hoặc phiên cùng ghi.

### 8.3. Constraint không phải lúc nào cũng đủ cho quy tắc tổng hợp

Giả sử một lớp chỉ được có tối đa 30 học viên. `CHECK` trên từng hàng đăng ký không thể trực tiếp đếm tổng số hàng của lớp để bảo đảm giới hạn. Hai phiên cùng đếm 29 rồi cùng thêm một người có thể khiến lớp có 31 học viên.

Các cách xử lý:

- Dùng một hàng lớp có cột `enrolled_count` và conditional UPDATE `WHERE enrolled_count < 30`, sau đó thêm đăng ký trong cùng transaction.
- Khóa hàng lớp bằng `SELECT ... FOR UPDATE`, kiểm tra số lượng rồi thêm.
- Dùng transaction `SERIALIZABLE` và xử lý serialization failure/retry.
- Thiết kế lại mô hình để từng ghế/vị trí là một tài nguyên có định danh duy nhất; dùng UNIQUE để ngăn hai người giữ cùng ghế.

Quy tắc phụ thuộc nhiều hàng cần một **điểm đồng bộ chung** hoặc cơ chế phát hiện xung đột phù hợp; chỉ khóa một hàng đăng ký mới không bảo vệ được tổng số của cả lớp.

## 9. Isolation level và lost update trong PostgreSQL

Isolation level quyết định transaction nhìn thấy thay đổi của transaction khác như thế nào và DBMS ngăn các bất thường nào.

### 9.1. READ COMMITTED

Đây là mức mặc định thông thường của PostgreSQL:

- Mỗi câu lệnh có snapshot riêng tại thời điểm bắt đầu câu lệnh.
- Một câu SELECT tiếp theo trong cùng transaction có thể thấy dữ liệu đã commit mới hơn.
- UPDATE/DELETE khi phải chờ một transaction khác sửa cùng hàng sẽ xử lý phiên bản mới nhất và đánh giá lại điều kiện WHERE theo quy tắc `READ COMMITTED`.
- Tuy nhiên, ứng dụng vẫn có thể lost update nếu tự tính giá trị mới từ lần đọc cũ rồi ghi hằng số như ví dụ `SET available_qty = 3`.

`READ COMMITTED` không tự biến chuỗi SELECT ở ứng dụng và UPDATE sau đó thành một thao tác nguyên tử.

### 9.2. REPEATABLE READ

PostgreSQL triển khai `REPEATABLE READ` theo kiểu snapshot isolation:

- Các câu lệnh đọc trong transaction dùng cùng snapshot.
- Nếu transaction muốn cập nhật một hàng đã bị transaction khác cập nhật và commit kể từ khi snapshot của nó bắt đầu, PostgreSQL có thể hủy transaction với lỗi serialization (ví dụ `could not serialize access due to concurrent update`).
- Ứng dụng phải retry **toàn bộ transaction** từ đầu, không chỉ chạy lại câu UPDATE cuối trên trạng thái cũ.

Mức này ngăn kiểu lost update cùng hàng nêu trên bằng cách từ chối transaction xung đột, nhưng không có nghĩa mọi quy tắc nghiệp vụ trên nhiều hàng đều tự động an toàn trong mọi mô hình.

### 9.3. SERIALIZABLE

PostgreSQL `SERIALIZABLE` bổ sung phát hiện các tương tác có thể tạo kết quả không tương đương bất kỳ thứ tự tuần tự hợp lệ nào. DBMS có thể hủy một transaction với serialization failure để ứng dụng chạy lại.

Đổi lại:

- Ứng dụng phải có logic retry.
- Có thể tăng chi phí theo dõi phụ thuộc và số lần retry.
- Transaction dài làm tăng khả năng xung đột.
- Tác động ngoài DBMS (gửi email, gọi API thanh toán) không tự được rollback; cần thiết kế riêng để tránh thực hiện lặp.

### 9.4. Bảng so sánh

| Isolation level PostgreSQL | Snapshot đọc | Xung đột cập nhật cùng hàng | Cần xử lý gì ở ứng dụng? |
|---|---|---|---|
| `READ COMMITTED` | Mỗi câu lệnh có snapshot mới | Câu UPDATE có thể chờ và cập nhật hàng mới; stale value tính ở client vẫn có thể ghi đè | Dùng atomic UPDATE/lock/version và kiểm tra kết quả |
| `REPEATABLE READ` | Một snapshot ổn định cho transaction | Cập nhật hàng đã thay đổi kể từ snapshot có thể gây serialization failure | Retry toàn bộ transaction |
| `SERIALIZABLE` | Snapshot + kiểm tra phụ thuộc tuần tự hóa | Có thể abort khi phát hiện lịch không tuần tự hóa được | Retry toàn bộ transaction; giữ transaction ngắn |

### 9.5. Đặt isolation level trong PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Các thao tác đọc/ghi nghiệp vụ ở đây.

COMMIT;
```

Nếu commit hoặc câu lệnh phát sinh serialization failure, ứng dụng phải rollback (nếu transaction còn mở/lỗi) và thực hiện lại **toàn bộ đơn vị công việc** với dữ liệu mới. Không nên chỉ retry câu lệnh cuối nếu các quyết định trước đó dựa trên snapshot cũ.

## 10. Deadlock, serialization failure và retry

Hai loại lỗi cần phân biệt:

- **Deadlock:** các transaction chờ khóa lẫn nhau theo chu trình. DBMS phát hiện và hủy một bên.
- **Serialization failure:** DBMS từ chối transaction vì không thể bảo đảm kết quả tương đương lịch tuần tự theo isolation level.

Ứng dụng nên:

1. Bắt đúng mã lỗi có thể retry (ví dụ serialization failure `40001`, deadlock `40P01` trong PostgreSQL).
2. Rollback toàn bộ transaction lỗi.
3. Chờ một khoảng ngẫu nhiên ngắn (*backoff with jitter*) và retry với giới hạn.
4. Không retry lỗi nghiệp vụ vĩnh viễn như hết hàng, username đã tồn tại hoặc số tiền không hợp lệ.
5. Bảo đảm tác động bên ngoài có tính idempotent hoặc dùng outbox để phát sự kiện sau commit.

Không nên retry vô hạn vì có thể làm hệ thống quá tải đúng lúc đang có tranh chấp cao.

## 11. Quy trình chọn giải pháp

| Tình huống | Giải pháp thường phù hợp | Lý do |
|---|---|---|
| Trừ tồn kho trên một hàng, điều kiện đơn giản | Atomic conditional UPDATE | Kiểm tra và cập nhật trong một câu lệnh |
| Đọc nhiều thuộc tính rồi quyết định cập nhật | `SELECT ... FOR UPDATE` | Giữ khóa trong lúc kiểm tra và ghi |
| Người dùng chỉnh sửa biểu mẫu lâu, xung đột ít | Version column | Không giữ khóa trong thời gian người dùng thao tác |
| Không được trùng username/mã nghiệp vụ | `UNIQUE` + `INSERT ... ON CONFLICT` | DBMS là nơi quyết định tính duy nhất |
| Quy tắc tổng hợp nhiều hàng | Khóa hàng điều phối, counter row hoặc SERIALIZABLE | Cần đồng bộ trên cùng một điểm nghiệp vụ |
| Transaction nhiều bước, có nguy cơ deadlock | Khóa theo thứ tự cố định + retry | Giảm deadlock và phục hồi khi có xung đột |

### 11.1. Cây quyết định gợi ý

```mermaid
flowchart TD
    A["Có thể gộp điều kiện và cập nhật vào một SQL?"] -->|Có| B["Atomic conditional UPDATE"]
    A -->|Không| C["Cần đọc rồi quyết định trên cùng hàng?"]
    C -->|Có| D["SELECT FOR UPDATE"]
    C -->|Không| E["Xung đột hiếm, có thể báo thử lại?"]
    E -->|Có| F["Version / optimistic concurrency"]
    E -->|Không| G["Ràng buộc UNIQUE hoặc SERIALIZABLE / thiết kế lại"]
```

Đây là hướng dẫn lựa chọn ban đầu. Một hệ thống thực có thể kết hợp nhiều cơ chế: atomic UPDATE để giữ hàng, UNIQUE để chống yêu cầu trùng, và idempotency key để xử lý retry từ client.

## 12. Ví dụ tổng hợp: đặt hàng an toàn

Giả sử một API nhận yêu cầu mua sản phẩm với `request_key` duy nhất. Một thao tác đặt hàng cần:

1. Trừ tồn kho nếu đủ.
2. Tạo reservation/đơn hàng.
3. Commit cả hai thay đổi cùng nhau.

Nếu chèn reservation thất bại, phần giảm tồn kho cũng phải rollback. Cách dùng CTE ở phần 5.2 đặt cập nhật tồn kho và INSERT trong cùng một statement; nếu hệ thống có thêm bảng đơn hàng, chi tiết hàng và audit, cần đưa các ghi liên quan vào cùng transaction.

### 12.1. Luồng nghiệp vụ

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant DB as PostgreSQL
    A->>DB: UPDATE tồn kho WHERE available_qty >= quantity
    DB-->>A: RETURNING 1 hàng hoặc 0 hàng
    alt Có hàng được cập nhật
        A->>DB: INSERT reservation cùng request_key
        DB-->>A: reservation_id
        A->>DB: COMMIT
        DB-->>A: COMMIT thành công
    else Không đủ hàng
        A->>DB: ROLLBACK
        DB-->>A: Không tạo reservation
    end
```

### 12.2. Những điểm phải xác minh

- Cập nhật tồn kho phải trả đúng một hàng; không được bỏ qua kết quả `RETURNING`.
- `request_key` phải có UNIQUE để cùng yêu cầu không tạo hai reservation.
- Reservation phải được tạo trong cùng transaction với cập nhật tồn kho.
- Nếu commit bị timeout, ứng dụng tra cứu bằng `request_key` trước khi retry.
- Nếu có nhiều sản phẩm trong một đơn, cần xác định cách khóa/cập nhật nhiều hàng theo thứ tự ổn định và rollback toàn bộ nếu một mặt hàng không đủ.
- Gửi email hoặc gọi cổng thanh toán không nên được coi là một phần tự rollback của DB transaction; cần outbox hoặc cơ chế phối hợp riêng.

## 13. Kiểm thử lost update và check-then-act

### 13.1. Kiểm thử hai phiên

Trong database học tập:

1. Reset tồn kho về 10.
2. Mở hai phiên SQL.
3. Thử lịch đọc 10 ở cả hai phiên, sau đó cập nhật hằng số 3; quan sát lost update.
4. Reset lại tồn kho về 10.
5. Thử hai phiên cùng chạy atomic conditional UPDATE trừ 7; chỉ một phiên được trả về hàng.
6. Reset lại, thử `SELECT FOR UPDATE`; phiên thứ hai phải chờ rồi đọc trạng thái mới.
7. Thử version check; một phiên thành công, phiên còn lại nhận 0 hàng và xử lý conflict.

Không dùng bài kiểm thử này trên dữ liệu sản xuất. Có thể chạy trong hai terminal `psql` hoặc hai kết nối độc lập của công cụ quản trị.

### 13.2. Điều cần quan sát

| Cách thử | Kết quả kỳ vọng khi hai yêu cầu cùng lấy 7 từ 10 |
|---|---|
| Đọc rồi ghi hằng số 3 | Có thể cả hai báo thành công; một lần giảm bị mất |
| Atomic conditional UPDATE | Một lần thành công; lần kia không đủ hàng và cập nhật 0 hàng |
| `SELECT FOR UPDATE` | Phiên sau chờ; đọc số lượng sau khi phiên trước commit |
| Version check | Một lần cập nhật thành công; lần còn lại phát hiện version cũ |
| `SERIALIZABLE` | Có thể một transaction bị serialization failure; ứng dụng phải retry toàn bộ |

### 13.3. Không chỉ nhìn số dư cuối

Nên lưu mã yêu cầu và trạng thái kết quả để đối chiếu:

- Có bao nhiêu yêu cầu được chấp nhận?
- Có bao nhiêu reservation được tạo?
- Tổng số lượng đã giữ có vượt tồn kho ban đầu không?
- Một `request_key` có tạo nhiều reservation không?
- Có transaction bị rollback hoặc retry không?

Một số dư cuối bằng 3 không đủ chứng minh hệ thống xử lý đúng: có thể chỉ một yêu cầu thành công, hoặc hai yêu cầu cùng thành công nhưng một lần trừ bị mất. Cần đối chiếu cả **sự kiện nghiệp vụ và số dư**.

## 14. Những hiểu lầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “UPDATE tự động ngăn lost update trong mọi trường hợp.” | UPDATE khóa hàng, nhưng giá trị hằng số tính từ lần đọc cũ vẫn có thể ghi đè. |
| “SELECT xong rồi UPDATE ngay thì không có race.” | Transaction khác có thể thay đổi dữ liệu giữa hai câu lệnh nếu không có cơ chế bảo vệ. |
| “CHECK available_qty >= 0 ngăn bán vượt tồn kho.” | Nó ngăn số âm, nhưng không tự phát hiện hai yêu cầu cùng dùng một lần đọc cũ. |
| “READ COMMITTED đảm bảo mọi thao tác đọc rồi ghi an toàn.” | Mỗi câu lệnh có snapshot riêng; quyết định ở ứng dụng có thể stale. |
| “SELECT FOR UPDATE khóa toàn bảng.” | Nó khóa các hàng được chọn theo cách khóa phù hợp, không khóa toàn bộ bảng như một khóa độc quyền. |
| “UNIQUE ở ứng dụng là đủ.” | Hai phiên có thể cùng kiểm tra trước khi ghi; cần UNIQUE constraint tại DBMS. |
| “SERIALIZABLE nghĩa là không bao giờ có lỗi.” | DBMS có thể hủy transaction; ứng dụng phải retry. |
| “Khi retry chỉ cần chạy lại câu lệnh cuối.” | Nhiều quyết định trước đó dựa trên snapshot cũ; cần retry toàn bộ transaction. |
| “Khóa càng lâu càng an toàn.” | Khóa lâu làm giảm thông lượng và tăng chờ/deadlock. |
| “Idempotency key tự làm transaction bền vững.” | Nó chống xử lý trùng khi retry; WAL/commit và phục hồi vẫn bảo vệ dữ liệu đã commit. |
| “Hai hàng con cùng FK không thể nhân kết quả.” | Hai nhánh 1:N cùng được JOIN có thể tạo fan-out N×M. |

## 15. Bài tập vận dụng

### Bài 1. Nhận diện lost update

Hai phiên cùng đọc `available_qty = 12`. T1 cần 5, T2 cần 4. Cả hai tính giá trị mới ở ứng dụng rồi ghi số lượng còn lại lần lượt là 7 và 8.

1. Nếu T1 ghi 7 rồi T2 ghi 8, giá trị cuối là bao nhiêu?
2. Theo nghiệp vụ, giá trị đúng phải là bao nhiêu nếu cả hai yêu cầu đều được chấp nhận?
3. Thay đổi nào đã bị mất?

### Bài 2. Viết atomic conditional UPDATE

Viết một câu SQL trừ 4 đơn vị khỏi sản phẩm `product_id = 1` chỉ khi còn ít nhất 4. Dùng `RETURNING` để ứng dụng biết thao tác thành công hay không.

### Bài 3. Check-then-act khi đặt ghế

Một buổi biểu diễn có một ghế `A10`. Hai người cùng chạy SELECT để kiểm tra ghế chưa có trong bảng booking rồi INSERT. Hãy đề xuất PK/UNIQUE phù hợp để DBMS chỉ cho một người giữ ghế.

### Bài 4. Optimistic version

Một hàng có `version = 5`. Viết câu UPDATE đổi tên sản phẩm nhưng chỉ thành công nếu version vẫn là 5; tăng version lên 6 và trả kết quả.

### Bài 5. Isolation và retry

Trong PostgreSQL `REPEATABLE READ`, T1 bắt đầu transaction và đọc một hàng. T2 sửa hàng đó rồi commit. T1 sau đó UPDATE cùng hàng.

1. Vì sao T1 có thể nhận serialization failure?
2. Ứng dụng nên retry câu UPDATE hay toàn bộ transaction?

### Bài 6. Giới hạn tổng số người đăng ký

Một lớp tối đa 30 học viên. Hiện có 29. Hai transaction cùng đếm được 29 rồi mỗi transaction thêm một học viên. Nêu hai cách thiết kế để không vượt giới hạn.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Giá trị cuối theo thứ tự T1 rồi T2 là 8. Giá trị đúng nếu cả hai đơn đều được chấp nhận là `12 - 5 - 4 = 3`. Lần giảm 5 của T1 bị ghi đè khi T2 ghi giá trị 8 tính từ lần đọc ban đầu.

**Bài 2.**

```sql
UPDATE training_concurrency.inventory
SET available_qty = available_qty - 4
WHERE product_id = 1
  AND available_qty >= 4
RETURNING product_id, available_qty;
```

Một hàng trả về nghĩa là cập nhật thành công; không có hàng nghĩa là không đủ số lượng hoặc không tìm thấy sản phẩm.

**Bài 3.** Tạo `PRIMARY KEY (show_id, seat_code)` hoặc `UNIQUE (show_id, seat_code)` trên bảng booking. Hai phiên có thể cùng kiểm tra ghế trống, nhưng chỉ một INSERT thành công; phiên còn lại nhận lỗi unique violation hoặc xử lý bằng `ON CONFLICT DO NOTHING` rồi báo ghế đã có người giữ.

**Bài 4.**

```sql
UPDATE training_concurrency.inventory
SET product_name = 'Bàn phím cơ mới',
    version = version + 1
WHERE product_id = 1
  AND version = 5
RETURNING product_id, product_name, version;
```

Nếu version không còn là 5, không hàng nào được cập nhật; ứng dụng phải đọc lại và xử lý xung đột.

**Bài 5.** Snapshot của T1 bắt đầu trước thay đổi của T2. PostgreSQL `REPEATABLE READ` không cho T1 ghi đè hàng đã bị transaction khác cập nhật sau snapshot của T1; T1 có thể bị hủy với serialization failure. Ứng dụng phải rollback và retry **toàn bộ transaction** để mọi quyết định được tính trên snapshot mới.

**Bài 6.** Hai cách:

1. Có một hàng `classes` với cột `enrolled_count`; dùng conditional UPDATE `SET enrolled_count = enrolled_count + 1 WHERE enrolled_count < 30 RETURNING ...`, rồi INSERT đăng ký trong cùng transaction.
2. Khóa hàng lớp bằng `SELECT ... FOR UPDATE`, đếm/kiểm tra số lượng, INSERT và commit trong cùng transaction.

Có thể dùng `SERIALIZABLE` với retry toàn transaction nếu thiết kế phù hợp. Chỉ đếm rồi INSERT không khóa/không constraint vẫn có race.

</details>

## 16. Tổng kết

- **Lost update** xảy ra khi một transaction ghi giá trị được tính từ dữ liệu cũ và ghi đè thay đổi của transaction khác.
- **Check-then-act** nguy hiểm khi điều kiện được kiểm tra ở một thời điểm nhưng hành động diễn ra sau đó, trong khi dữ liệu có thể thay đổi.
- **Atomic conditional UPDATE** thường là cách gọn nhất khi điều kiện và thay đổi nằm trên cùng một hàng; kiểm tra số hàng `RETURNING` trước khi tạo phần dữ liệu liên quan.
- **SELECT FOR UPDATE** phù hợp khi phải đọc, kiểm tra rồi cập nhật trong cùng transaction; giữ transaction ngắn và khóa nhiều hàng theo thứ tự ổn định.
- **Optimistic version check** phát hiện dữ liệu thay đổi kể từ lúc đọc; nếu xung đột, không ghi đè và yêu cầu xử lý lại.
- **PRIMARY KEY, UNIQUE, CHECK và FOREIGN KEY** bảo vệ các bất biến ở DBMS; ứng dụng không nên chỉ dựa vào bước SELECT kiểm tra trước INSERT.
- `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` có hành vi khác nhau; PostgreSQL có thể hủy transaction do serialization failure hoặc deadlock, nên ứng dụng phải retry đúng phạm vi.
- Idempotency key giúp xử lý an toàn khi client retry, nhưng không thay thế transaction, WAL hoặc tính bền vững.

Trước khi triển khai một thao tác ghi đồng thời, hãy tự hỏi: **“Điều kiện tôi vừa kiểm tra có còn đúng ngay lúc ghi không, và DBMS có cơ chế nào bảo vệ điều kiện đó?”**. Trả lời được câu hỏi này giúp tránh cập nhật bị mất, đặt hàng vượt tồn kho và nhiều lỗi tranh chấp dữ liệu khác.
