# ORDER BY, giới hạn kết quả và yêu cầu thứ tự ổn định

## 1. Vấn đề: “10 đơn mới nhất” có luôn là 10 đơn giống nhau?

Một nền tảng bán hàng có bảng `orders` lưu các đơn theo thời điểm tạo. Nhóm sản phẩm muốn hiển thị **ba đơn mới nhất** trên trang đầu tiên, ba đơn tiếp theo trên trang thứ hai.

Nhà phát triển viết:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
ORDER BY created_at DESC
LIMIT 3;
```

Câu lệnh có `ORDER BY` và `LIMIT` nên tưởng như đã đủ. Nhưng **nhiều đơn có thể có cùng `created_at`**, đặc biệt nếu hệ thống lưu thời gian với độ chính xác hạn chế, tạo nhiều đơn cùng lúc hoặc nhập dữ liệu hàng loạt. Khi hai đơn có cùng giá trị sắp xếp, SQL **không cam kết đơn nào đứng trước** nếu không có tiêu chí khác.

Hậu quả thực tế:

- Một đơn có thể xuất hiện ở cuối trang 1 trong lần truy vấn này và đầu trang 2 ở lần khác.
- Khi người dùng chuyển trang, một vài đơn có thể bị **lặp hoặc bỏ sót**.
- Truy vấn `LIMIT 1` có thể trả về một trong hai đơn cùng mới nhất.
- Nếu dữ liệu thay đổi giữa các lần lấy trang, chỉ thêm một khóa phụ vẫn **chưa đủ** để cố định toàn bộ tập kết quả theo thời gian.

Trong chương **Nền tảng SQL** của **DATABASE_FUNDAMENTALS**, bài này phân tích ba câu hỏi khác nhau nhưng liên quan chặt chẽ:

1. **ORDER BY** xác định thứ tự hàng như thế nào?
2. **LIMIT/OFFSET/FETCH** chọn một phần kết quả ra sao?
3. Thế nào là một **thứ tự xác định đầy đủ** và làm sao phân trang đáng tin cậy khi dữ liệu lớn hoặc đang thay đổi?

Kiến thức này nối trực tiếp với truy vấn SQL cơ bản, khóa và ràng buộc duy nhất, chỉ mục, giao dịch, truy cập đồng thời và nguyên tắc đọc dữ liệu từ hệ quản trị cơ sở dữ liệu.

**Sau bài học, người học có thể:**

- Viết `ORDER BY` với một hoặc nhiều cột, `ASC`, `DESC` và biểu thức.
- Xử lý rõ giá trị `NULL`, trường hợp bằng nhau (*ties*) và quy tắc so sánh chuỗi.
- Phân biệt truy vấn **không có thứ tự**, **có thứ tự một phần** và **có thứ tự toàn phần**.
- Dùng `LIMIT`, `OFFSET`, `FETCH FIRST` và `WITH TIES` đúng mục tiêu.
- Thiết kế phân trang offset và *keyset/cursor pagination* với khóa phá hòa.
- Giải thích vì sao một thứ tự toàn phần vẫn có thể thay đổi giữa **hai snapshot dữ liệu**.
- Đọc cơ bản tác động của sắp xếp và chỉ mục lên hiệu năng.
- Viết truy vấn top-N sau tổng hợp hoặc theo từng nhóm mà không làm sai mức hạt dữ liệu.

Các ví dụ sử dụng **PostgreSQL**. `ORDER BY` là cú pháp SQL quen thuộc, còn `LIMIT`, `NULLS FIRST/LAST` và một số lựa chọn giới hạn kết quả có khác biệt giữa các DBMS.

---

## 2. SQL không mặc định bảo đảm thứ tự các hàng

Trong mô hình quan hệ, một quan hệ không phải danh sách có vị trí thứ nhất, thứ hai, thứ ba. Kết quả `SELECT` cũng **không có thứ tự được bảo đảm** nếu truy vấn ngoài cùng không có `ORDER BY` thích hợp.

Ví dụ:

```sql
SELECT order_id, total_vnd
FROM orders;
```

DBMS có thể trả hàng theo trình tự nhìn giống khóa chính, vị trí vật lý hoặc thứ tự chèn trong một số lần chạy. Nhưng những điều đó **không phải hợp đồng thứ tự** của câu lệnh. Thứ tự có thể đổi do:

- DBMS chọn kế hoạch thực thi khác.
- Thêm/bỏ chỉ mục, cập nhật thống kê hoặc nâng cấp phiên bản.
- Xử lý song song, `JOIN`, `GROUP BY` hoặc các phép biến đổi truy vấn.
- Sửa, xóa, chèn dữ liệu, thay đổi phân vùng hay cách lưu vật lý.

**Không có `ORDER BY` không có nghĩa kết quả “ngẫu nhiên” theo nghĩa lấy mẫu ngẫu nhiên**; đơn giản là SQL **không bảo đảm** thứ tự. Quan sát vài lần cùng kết quả không biến thứ tự đó thành quy tắc.

### 2.1. ORDER BY là yêu cầu đối với kết quả truy vấn

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC;
```

Đây là cách diễn đạt: hãy trả kết quả theo `total_vnd` **giảm dần**. Tuy nhiên, nếu nhiều đơn có tổng bằng nhau, chưa có tiêu chí quyết định thứ tự **giữa chúng**.

### 2.2. Không nhầm thứ tự hiển thị với thứ tự lưu dữ liệu

`ORDER BY` quy định cách **trả các hàng**, không thay đổi vị trí lưu vật lý của bảng hay làm các lần truy vấn khác tự sắp cùng thứ tự. Để có thứ tự ở lần truy vấn khác, lần truy vấn đó cũng cần quy định thứ tự.

Khóa chính `PRIMARY KEY` giúp định danh duy nhất hàng, nhưng **không đồng nghĩa** với “`SELECT` luôn mặc định sắp theo khóa chính”.

## 3. Bộ dữ liệu minh họa dùng xuyên suốt

Ta tạo bảng đơn hàng để kiểm tra các trường hợp có cùng thời điểm, cùng tổng tiền, nhiều trạng thái và thời điểm giao hàng để trống.

### 3.1. Tạo bảng

```sql
CREATE TABLE orders (
    order_id   BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status     TEXT NOT NULL
               CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    total_vnd  NUMERIC(14, 0) NOT NULL
               CHECK (total_vnd >= 0),
    shipped_at TIMESTAMPTZ
);
```

Ý nghĩa:

- `order_id` là khóa chính **duy nhất, không NULL**.
- `created_at` là thời điểm tạo đơn, có thể **trùng giữa nhiều đơn**.
- `total_vnd` là tổng minh họa của đơn theo quy tắc đã được tính trước; không phải phép tính doanh thu kế toán.
- `status` thuộc một miền giá trị hợp lệ.
- `shipped_at` được phép `NULL` nếu chưa ghi nhận thời điểm giao cho đơn vị vận chuyển. Đây là **giá trị thiếu**, không phải thời điểm bằng 0.
- `customer_id` trong bài là mã tham chiếu minh họa; ta không tạo bảng khách vì mục tiêu chính là sắp xếp. Trong thiết kế sản xuất, cần FK đến bảng khách phù hợp.

### 3.2. Nạp dữ liệu

```sql
INSERT INTO orders (
    order_id, customer_id, created_at,
    status, total_vnd, shipped_at
) VALUES
    (1001, 1, '2026-12-01 09:00:00+07', 'PAID',
        285000, '2026-12-02 08:00:00+07'),
    (1002, 2, '2026-12-01 09:00:00+07', 'PAID',
        285000, NULL),
    (1003, 1, '2026-12-02 12:00:00+07', 'PENDING',
             0, NULL),
    (1004, 3, '2026-12-02 12:00:00+07', 'PAID',
        450000, '2026-12-04 10:30:00+07'),
    (1005, 2, '2026-12-03 08:30:00+07', 'CANCELLED',
        150000, NULL),
    (1006, 1, '2026-12-03 08:30:00+07', 'PAID',
        150000, NULL),
    (1007, 4, '2026-12-04 10:00:00+07', 'PAID',
         60000, '2026-12-05 09:00:00+07'),
    (1008, 2, '2026-12-04 10:00:00+07', 'PAID',
         60000, NULL),
    (1009, 3, '2026-12-05 11:15:00+07', 'PAID',
        350000, NULL),
    (1010, 4, '2026-12-05 11:15:00+07', 'PAID',
        350000, NULL);
```

Các thời điểm minh họa được nhập kèm độ lệch `+07`; kiểu `TIMESTAMPTZ` lưu **mốc thời gian tuyệt đối**. PostgreSQL có thể hiển thị `created_at` theo múi giờ của phiên truy vấn, nhưng so sánh thời điểm vẫn dựa trên thời gian thực tương ứng.

Bảng rút gọn:

| order_id | Thời điểm tạo (giờ +07) | status | total_vnd | shipped_at |
| ---: | --- | --- | ---: | --- |
| 1001 | 01/12 09:00 | PAID | 285000 | Có |
| 1002 | 01/12 09:00 | PAID | 285000 | NULL |
| 1003 | 02/12 12:00 | PENDING | 0 | NULL |
| 1004 | 02/12 12:00 | PAID | 450000 | Có |
| 1005 | 03/12 08:30 | CANCELLED | 150000 | NULL |
| 1006 | 03/12 08:30 | PAID | 150000 | NULL |
| 1007 | 04/12 10:00 | PAID | 60000 | Có |
| 1008 | 04/12 10:00 | PAID | 60000 | NULL |
| 1009 | 05/12 11:15 | PAID | 350000 | NULL |
| 1010 | 05/12 11:15 | PAID | 350000 | NULL |

**Các trường hợp được cố ý tạo ra:**

- `1009` và `1010` có cùng `created_at` và `total_vnd`.
- `1007` và `1008` cũng cùng thời điểm và tổng tiền.
- `1005` và `1006` có cùng thời điểm nhưng **khác trạng thái**.
- Có một đơn `PENDING` với tổng 0: **0 không phải NULL**.
- Nhiều đơn có `shipped_at IS NULL` để kiểm tra sắp xếp NULL.

Các kết quả trong bài giả định **chưa thay đổi dữ liệu** trừ khi phần ví dụ nêu rõ.

## 4. ORDER BY ASC và DESC

Cú pháp cơ bản:

```sql
SELECT <danh_sách_cột>
FROM <bảng_hoặc_nguồn>
WHERE <điều_kiện>
ORDER BY <biểu_thức_1> [ASC | DESC],
         <biểu_thức_2> [ASC | DESC];
```

Trong biểu thức cú pháp trên, dấu ngoặc nhọn/góc chỉ là **ký hiệu giải thích**, không phải lệnh SQL chạy trực tiếp.

- `ASC` (*ascending*): tăng dần.
- `DESC` (*descending*): giảm dần.
- Với PostgreSQL và nhiều DBMS, nếu không ghi hướng thì mặc định là **`ASC`**.
- Có thể chỉ định **hướng khác nhau cho từng biểu thức**.

### 4.1. Tăng dần

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd ASC, order_id ASC;
```

Đầu kết quả:

| order_id | total_vnd |
| ---: | ---: |
| 1003 | 0 |
| 1007 | 60000 |
| 1008 | 60000 |
| 1005 | 150000 |
| 1006 | 150000 |

Trong cặp `1007` và `1008`, tổng bằng nhau nên tiêu chí thứ hai `order_id ASC` quyết định 1007 trước 1008.

### 4.2. Giảm dần

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC, order_id DESC;
```

Đầu kết quả:

| order_id | total_vnd |
| ---: | ---: |
| 1004 | 450000 |
| 1010 | 350000 |
| 1009 | 350000 |
| 1002 | 285000 |
| 1001 | 285000 |

`total_vnd DESC` đặt số tiền lớn trước. Khi tổng bằng nhau, `order_id DESC` đặt ID lớn trước.

### 4.3. Sắp xếp theo nhiều tiêu chí có thứ bậc

```sql
SELECT order_id, status, created_at
FROM orders
ORDER BY status ASC, created_at DESC, order_id DESC;
```

Quy tắc so sánh được áp dụng **từ trái sang phải**:

1. So `status`.
2. Trong nhóm cùng `status`, so `created_at` từ mới tới cũ.
3. Trong nhóm cùng trạng thái và thời điểm, so `order_id` giảm dần.

**Không được diễn giải** thành ba phép sắp xếp độc lập mà phép sau ghi đè hoàn toàn phép trước. Đây là **thứ tự từ điển (*lexicographic order*)** của bộ khóa sắp xếp.

Thứ tự tên trạng thái `CANCELLED`, `PAID`, `PENDING` trong `ASC` tuân theo quy tắc so sánh chuỗi/đối chiếu của DBMS; nếu nghiệp vụ muốn `PENDING` trước `PAID` trước `CANCELLED` thì không nên dựa vào thứ tự chữ cái.

## 5. ORDER BY với biểu thức, bí danh và quy tắc nghiệp vụ

### 5.1. Sắp theo biểu thức

```sql
SELECT
    order_id,
    total_vnd,
    total_vnd * 0.9 AS after_demo_discount
FROM orders
ORDER BY after_demo_discount DESC, order_id DESC;
```

`after_demo_discount` là **biểu thức minh họa**, không phải giá sau giảm thực tế nếu chưa có chính sách tính tiền đúng nghiệp vụ. Một alias của cột kết quả có thể được dùng trong `ORDER BY` của truy vấn này.

### 5.2. Sắp theo thứ tự trạng thái tùy định nghĩa

Một yêu cầu giao diện:

> Hiển thị đơn đang chờ trước, đã thanh toán sau, đã hủy cuối cùng.

Thứ tự này không theo bảng chữ cái. Dùng `CASE`:

```sql
SELECT order_id, status, created_at
FROM orders
ORDER BY
    CASE status
        WHEN 'PENDING'   THEN 1
        WHEN 'PAID'      THEN 2
        WHEN 'CANCELLED' THEN 3
        ELSE 4
    END ASC,
    created_at DESC,
    order_id DESC;
```

Tiêu chí đầu mã hóa **thứ tự ưu tiên nghiệp vụ**. Hai tiêu chí tiếp theo giúp thứ tự ổn định trong từng nhóm.

Nếu trạng thái có thứ tự quản trị thường xuyên thay đổi, có thể lưu bảng danh mục trạng thái với cột `display_priority` rồi `JOIN`; không bắt buộc nhúng một `CASE` dài trong mọi truy vấn.

### 5.3. Vị trí cột trong ORDER BY

SQL/PostgreSQL cho phép ở một số ngữ cảnh:

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY 2 DESC, 1 DESC;
```

`2` biểu thị cột thứ hai của danh sách `SELECT`, `1` biểu thị cột thứ nhất. Cú pháp này ngắn nhưng **dễ đổi nghĩa khi sắp lại danh sách cột**. Trong mã cần bảo trì, nên viết `ORDER BY total_vnd DESC, order_id DESC`.

### 5.4. Định danh và tham số truy vấn

Các tham số giá trị như `WHERE status = $1` có thể được bind từ ứng dụng. Nhưng **tên cột, `ASC` và `DESC` không phải các giá trị dữ liệu thông thường** để thay trực tiếp bằng bind parameter.

Nếu người dùng chọn thứ tự trên giao diện, ứng dụng nên ánh xạ từ một **danh sách lựa chọn cho phép** (ví dụ `newest` → `created_at DESC, order_id DESC`; `highest_total` → `total_vnd DESC, order_id DESC`). Không ghép nguyên chuỗi `sort` do người dùng gửi vào SQL: điều đó gây rủi ro cú pháp, bảo mật và mất kiểm soát nghĩa của truy vấn.

## 6. ORDER BY và NULL: phải chỉ rõ nơi đặt giá trị thiếu

Trong PostgreSQL, hành vi mặc định đối với NULL là:

- `ORDER BY expression ASC` mặc định **`NULLS LAST`**.
- `ORDER BY expression DESC` mặc định **`NULLS FIRST`**.

Các DBMS khác có thể có quy tắc mặc định khác. Vì vậy, nếu vị trí NULL quan trọng, nên **viết tường minh**.

### 6.1. Đơn chưa có shipped_at

```sql
SELECT order_id, shipped_at
FROM orders
ORDER BY shipped_at ASC NULLS LAST, order_id ASC;
```

Kết quả trước tiên là các đơn có thời điểm giao hàng, theo thứ tự:

| order_id | shipped_at |
| ---: | --- |
| 1001 | 02/12/2026 08:00 +07 |
| 1004 | 04/12/2026 10:30 +07 |
| 1007 | 05/12/2026 09:00 +07 |
| ... | NULL, những đơn còn lại |

Các đơn có `shipped_at NULL` được đẩy xuống cuối. Trong nhóm NULL, `order_id ASC` tạo thứ tự duy nhất.

Nếu muốn các đơn **chưa giao hàng** ở đầu:

```sql
SELECT order_id, shipped_at
FROM orders
ORDER BY shipped_at ASC NULLS FIRST, order_id ASC;
```

### 6.2. NULL khác số 0 và chuỗi rỗng

- `total_vnd = 0` là giá trị số hợp lệ và được so theo thứ tự số.
- `shipped_at IS NULL` không phải một thời điểm cụ thể.
- `status = ''` (nếu miền cho phép) là một chuỗi rỗng, không phải NULL.

Không dùng `COALESCE(shipped_at, TIMESTAMPTZ '1970-01-01')` một cách mặc định nếu ý nghĩa nghiệp vụ không coi chưa giao là thời điểm quá khứ. `NULLS FIRST/LAST` mô tả mục tiêu **đặt giá trị thiếu ở đâu** rõ ràng hơn.

### 6.3. Kết hợp hướng và NULL độc lập

```sql
ORDER BY shipped_at DESC NULLS LAST, order_id DESC
```

Lệnh này có nghĩa:

1. Các thời điểm có giá trị được sắp từ **mới đến cũ**.
2. Các giá trị NULL ở **cuối**.
3. Trong các trường hợp hòa, ID giảm dần.

**Không đồng nhất `DESC` với `NULLS LAST`.** Ở PostgreSQL, `DESC` mặc định đưa NULL lên đầu, nên nếu cần “mới nhất đã biết trước, chưa có thời điểm sau” hãy nêu rõ `NULLS LAST`.

### 6.4. Cột nullable và cursor

Khi xây keyset pagination, sử dụng một cột nullable làm khóa cursor có thể làm điều kiện `<`, `>` trả `UNKNOWN` đối với NULL. Cần thiết kế điều kiện riêng cho các nhóm NULL hoặc chọn khóa cursor **`NOT NULL`** đã chuẩn hóa ngữ nghĩa.

Trong bộ dữ liệu này, `created_at NOT NULL` và `order_id PRIMARY KEY` là cặp cursor thuận tiện hơn `shipped_at`.

## 7. Vì sao ORDER BY một cột có thể chưa ổn định?

### 7.1. Các hàng có cùng khóa sắp xếp (*ties*)

Xem hai đơn:

| order_id | created_at |
| ---: | --- |
| 1009 | 05/12/2026 11:15 +07 |
| 1010 | 05/12/2026 11:15 +07 |

Truy vấn:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 1;
```

SQL cho phép trả **1009 hoặc 1010**: cả hai đều có thời gian tạo lớn nhất. Không có điều kiện nào phân định chúng.

Có thể trong một môi trường, truy vấn luôn trả 1009 nhiều lần; đây chỉ là **quan sát kế hoạch thực thi hiện tại**, không phải đảm bảo trong hợp đồng SQL.

### 7.2. Thêm khóa phá hòa (*tie-breaker*)

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 1;
-- 1010.
```

Khi thời điểm bằng nhau, ID 1010 lớn hơn 1009 nên luôn được đặt trước **trong cùng một snapshot dữ liệu**.

Để đảm bảo một thứ tự **xác định đầy đủ** trên tập hàng kết quả, cần một chuỗi biểu thức sắp xếp mà **không có hai hàng khác nhau nào còn hòa**. Thường thêm **khóa chính duy nhất và không NULL** của đơn vị dữ liệu đang trả ra làm tiêu chí cuối.

Ví dụ:

```sql
ORDER BY created_at DESC, order_id DESC
```

với bảng `orders` cho thứ tự đầy đủ vì `order_id` là PK.

### 7.3. Thứ tự một phần và thứ tự toàn phần

| Điều kiện ORDER BY | Trạng thái với bảng orders | Vì sao |
| --- | --- | --- |
| Không có `ORDER BY` | Không bảo đảm thứ tự | SQL không có hợp đồng thứ tự |
| `ORDER BY created_at DESC` | Có thứ tự **một phần** | Nhiều đơn cùng thời điểm |
| `ORDER BY total_vnd DESC` | Có thứ tự **một phần** | Nhiều đơn cùng tổng tiền |
| `ORDER BY status, created_at` | Vẫn có thể hòa | Hai đơn cùng status và thời điểm |
| `ORDER BY created_at DESC, order_id DESC` | **Thứ tự toàn phần** trên bảng orders | `order_id` là duy nhất và không NULL |
| `ORDER BY customer_id, order_id` | **Thứ tự toàn phần** trên bảng orders | Tiêu chí cuối là khóa duy nhất |

**Một thứ tự toàn phần chỉ đảm bảo** mọi hàng trong **cùng tập dữ liệu được quan sát** có vị trí xác định. Nó **không** đóng băng dữ liệu nếu người khác chèn, xóa hay sửa hàng giữa hai truy vấn.

### 7.4. Khi JOIN, ID cuối phải duy nhất ở mức hạt đầu ra

Giả sử ta `JOIN orders` với `order_items` và một đơn có nhiều dòng. Trong kết quả sau JOIN, `order_id` **lặp lại** theo số dòng; vì vậy:

```sql
ORDER BY o.created_at DESC, o.order_id DESC
```

**chưa xác định đầy đủ** thứ tự giữa nhiều dòng của cùng một đơn. Nếu mỗi dòng có khóa ghép `(order_id, line_no)`, cần thêm `line_no`:

```sql
ORDER BY o.created_at DESC, o.order_id DESC, i.line_no ASC
```

*Đây là mẫu cú pháp; bảng `order_items` không được tạo trong bộ dữ liệu `orders` của bài này.*

Quy tắc: **khóa phá hòa phải duy nhất ở đúng mức hạt của kết quả** — một hàng đơn, một dòng đơn, một sự kiện hay một lượt đăng ký.

## 8. LIMIT: lấy N hàng đầu của thứ tự đã chọn

### 8.1. LIMIT không tự quyết định “đầu”

```sql
SELECT order_id, created_at
FROM orders
LIMIT 3;
```

Câu lệnh chỉ yêu cầu tối đa **ba hàng**. Khi không có `ORDER BY`, không thể khẳng định đó là ba đơn mới nhất, ba đơn nhỏ nhất hoặc ba đơn được chèn đầu tiên.

### 8.2. LIMIT kết hợp thứ tự xác định đầy đủ

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Kết quả:

| Vị trí | order_id | Thời điểm (giờ +07) |
| ---: | ---: | --- |
| 1 | 1010 | 05/12 11:15 |
| 2 | 1009 | 05/12 11:15 |
| 3 | 1008 | 04/12 10:00 |

Nhờ có `order_id DESC`, hai đơn cùng thời điểm được phân định rõ.

### 8.3. Có nên luôn dùng LIMIT?

`LIMIT` thích hợp cho:

- Danh sách một số bản ghi mới nhất.
- Trang đầu của tìm kiếm.
- Truy vấn top-N.
- API có giới hạn kích thước kết quả rõ ràng.

Tuy nhiên, nếu mục đích là **kiểm toán đầy đủ** hoặc xuất toàn bộ dữ liệu, giới hạn kết quả có thể làm thiếu dữ liệu. Không dùng `LIMIT 100` rồi hiểu rằng bảng chỉ có tối đa 100 hàng.

`LIMIT 0` trả về không hàng, đôi khi được dùng để kiểm tra cấu trúc hoặc lập kế hoạch; nó không phục vụ lấy dữ liệu thực tế.

## 9. OFFSET: bỏ qua hàng trước trang đang xem

### 9.1. Công thức phân trang theo số trang

Với kích thước trang `page_size = 3` và trang đánh số từ 1:

\[
\text{OFFSET}=(\text{page}-1)\times\text{page\_size}.
\]

| Trang | LIMIT | OFFSET |
| ---: | ---: | ---: |
| 1 | 3 | 0 |
| 2 | 3 | 3 |
| 3 | 3 | 6 |
| 4 | 3 | 9 |

Ví dụ trang 2:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

Kết quả khi bảng giữ nguyên:

| Vị trí toàn cục | order_id |
| ---: | ---: |
| 4 | 1007 |
| 5 | 1006 |
| 6 | 1005 |

Trang 1 gồm `1010, 1009, 1008`; trang 2 gồm `1007, 1006, 1005`; trang 3 gồm `1004, 1003, 1002`; trang 4 gồm `1001`.

### 9.2. Thứ tự và giới hạn thuộc cùng một truy vấn

Trong ý nghĩa xử lý kết quả, `ORDER BY` quyết định thứ tự **trước khi** `OFFSET` bỏ qua và `LIMIT` chọn phần còn lại.

Có thể hình dung:

```text
Các hàng đủ điều kiện
      |
      v
ORDER BY created_at DESC, order_id DESC
      |
      v
OFFSET 3  (bỏ ba hàng đầu)
      |
      v
LIMIT 3   (lấy tối đa ba hàng kế tiếp)
```

Đây là **mô hình ngữ nghĩa để hiểu kết quả**, không phải cam kết DBMS vật lý luôn thực thi thành các bước tách rời theo thứ tự ấy. PostgreSQL có thể chọn kế hoạch chỉ mục hoặc tối ưu top-N để giảm chi phí.

### 9.3. OFFSET lớn có thể đắt

Để lấy trang sâu:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

DBMS thường phải xử lý hoặc đi qua lượng lớn hàng đứng trước trang cần lấy, ngay cả khi chỉ trả lại 20 hàng. Chỉ mục phù hợp có thể giảm chi phí sắp xếp, nhưng việc **bỏ qua một số lượng lớn hàng** vẫn có thể tốn thời gian và tài nguyên.

Không có quy tắc tuyệt đối rằng `OFFSET` “luôn chậm”: với tập nhỏ, trang nông và chỉ mục phù hợp, nó đơn giản và hiệu quả. Với luồng dữ liệu lớn, cần cân nhắc keyset pagination.

## 10. Phân trang OFFSET vẫn có thể lặp/bỏ sót khi dữ liệu thay đổi

**Khóa phá hòa giải quyết bất định thứ tự trong một snapshot, không giải quyết mọi thay đổi giữa hai snapshot.**

### 10.1. Tình huống chèn thêm hàng mới

Giả sử trang 1 được lấy tại thời điểm T1:

```text
Trang 1 (T1): 1010, 1009, 1008
```

Sau đó, trước khi người dùng nhấn trang 2, xuất hiện đơn **1011** có thời điểm tạo mới nhất. Thứ tự mới trở thành:

```text
1011, 1010, 1009, 1008, 1007, 1006, ...
```

Nếu tiếp tục:

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;
```

thì trang 2 có thể là:

```text
1008, 1007, 1006
```

`1008` đã có ở trang 1, nên người dùng thấy **trùng hàng**. Không phải DBMS bỏ qua tiêu chí `ORDER BY`; nguyên nhân là **vị trí các hàng đã dịch chuyển do tập kết quả thay đổi**.

### 10.2. Tình huống xóa hoặc lọc mất hàng

Nếu một hàng ở trước ranh giới trang bị xóa hoặc đổi trạng thái nên không còn thỏa `WHERE`, các vị trí phía sau dịch lên. Khi dùng `OFFSET` cố định, người dùng có thể **bỏ sót** một hàng chưa xem.

### 10.3. Phân biệt hai mức ổn định

| Yêu cầu | Giải pháp cơ bản | Điều chưa giải quyết |
| --- | --- | --- |
| Cùng snapshot, các hàng không bị hòa | Thêm khóa phá hòa duy nhất vào `ORDER BY` | Không đóng băng dữ liệu giữa truy vấn |
| Không lặp vì hàng mới chen lên đầu trong thao tác cuộn tiếp | Keyset pagination bằng giá trị khóa cuối | Hàng đã đổi khóa/vào-ra bộ lọc vẫn có thể ảnh hưởng |
| Cần lặp lại **đúng toàn bộ cùng tập dữ liệu** qua nhiều trang | Snapshot nhất quán, kết quả được đóng băng hoặc cơ chế version/điểm chốt phù hợp | Chi phí lưu, giữ snapshot, quản lý vòng đời |

Một API cần trả “dữ liệu hiện tại theo từng trang” có yêu cầu khác với một báo cáo “tập kết quả cố định tại thời điểm bắt đầu xuất”.

## 11. Keyset pagination: phân trang theo khóa sắp xếp

Thay vì nói “bỏ qua 3 hàng”, keyset pagination nói:

> “Tiếp tục **sau khóa sắp xếp cuối cùng** tôi vừa nhận được.”

### 11.1. Trang đầu tiên

```sql
SELECT order_id, created_at, total_vnd
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Kết quả trang đầu:

```text
1010 | 2026-12-05 11:15 +07
1009 | 2026-12-05 11:15 +07
1008 | 2026-12-04 10:00 +07  <-- hàng cuối trang
```

Lấy **cả hai khóa** của hàng cuối làm cursor:

```text
last_created_at = 2026-12-04 10:00:00+07
last_order_id   = 1008
```

### 11.2. Trang kế tiếp với cặp khóa DESC

Vì cả hai tiêu chí đều giảm dần, những hàng đứng **sau cursor** có cặp khóa **nhỏ hơn theo thứ tự từ điển**.

Trong PostgreSQL:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE (created_at, order_id)
    < (TIMESTAMPTZ '2026-12-04 10:00:00+07', 1008)
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Kết quả:

| order_id | created_at |
| ---: | --- |
| 1007 | 04/12/2026 10:00 +07 |
| 1006 | 03/12/2026 08:30 +07 |
| 1005 | 03/12/2026 08:30 +07 |

So sánh cặp `(created_at, order_id)` diễn đạt điều kiện tương đương:

```sql
WHERE
    created_at < TIMESTAMPTZ '2026-12-04 10:00:00+07'
    OR (
        created_at = TIMESTAMPTZ '2026-12-04 10:00:00+07'
        AND order_id < 1008
    )
```

Ở đây cả `created_at` và `order_id` đều **NOT NULL**. Nếu có thành phần cursor NULL, phép so sánh có thể cho `UNKNOWN`, cần quy tắc khác.

**Vì sao không chỉ dùng `WHERE created_at < last_created_at`?** Làm thế sẽ bỏ mất `1007`, vì đơn này có cùng `created_at` với `1008` nhưng đứng **sau** `1008` do ID nhỏ hơn.

### 11.3. Dùng tham số trong ứng dụng

Ở ứng dụng, thay giá trị cố định bằng tham số, ví dụ:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE (created_at, order_id) < ($1::TIMESTAMPTZ, $2::BIGINT)
ORDER BY created_at DESC, order_id DESC
LIMIT $3;
```

`$1` là thời điểm cuối trang, `$2` là ID cuối trang, `$3` là số hàng tối đa. Ví dụ này sử dụng kiểu tham số PostgreSQL; ứng dụng phải **bind giá trị** theo trình điều khiển thay vì nối chuỗi SQL từ dữ liệu người dùng.

Một cursor API có thể đóng gói các trường này thành chuỗi mã hóa có phiên bản, kèm bộ lọc và thông tin thứ tự. **Base64 chỉ là mã hóa, không phải cơ chế bảo mật hoặc xác thực**. Nếu cursor chứa thông tin nhạy cảm hoặc không được phép bị chỉnh, cần thiết kế bảo vệ chữ ký/mã hóa và kiểm tra quyền theo nhu cầu.

### 11.4. Luôn giữ cùng WHERE và ORDER BY giữa các trang

Giả sử mục tiêu chỉ lấy đơn `PAID`:

```sql
-- Trang đầu: các đơn PAID.
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Các hàng đầu: `1010, 1009, 1008`. Trang tiếp:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
  AND (created_at, order_id)
      < (TIMESTAMPTZ '2026-12-04 10:00:00+07', 1008)
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Các hàng tiếp: `1007, 1006, 1004`. `1005` bị bỏ vì `CANCELLED`, đúng với bộ lọc `PAID`.

**Lỗi thường gặp:** trang đầu lọc `status = 'PAID'` nhưng trang sau quên bộ lọc, hoặc đổi chiều `DESC` thành `ASC`. Cursor phải gắn với **cùng hợp đồng truy vấn**, không chỉ một ID bất kỳ.

### 11.5. Điều kiện cursor phụ thuộc chiều sắp xếp

| Thứ tự | Điều kiện tiếp tục (các trường không NULL) |
| --- | --- |
| `ORDER BY created_at DESC, order_id DESC` | `(created_at, order_id) < (last_time, last_id)` |
| `ORDER BY created_at ASC, order_id ASC` | `(created_at, order_id) > (last_time, last_id)` |

Nếu các hướng **khác nhau**, ví dụ `created_at DESC, order_id ASC`, không được dùng phép so sánh tuple `<` đơn giản trên cả hai thành phần vì hướng của tiêu chí thứ hai ngược lại. Điều kiện sau cursor là:

```sql
WHERE
    created_at < $1::TIMESTAMPTZ
    OR (
        created_at = $1::TIMESTAMPTZ
        AND order_id > $2::BIGINT
    )
ORDER BY created_at DESC, order_id ASC
```

Điều kiện keyset cần khớp **chính xác cách so sánh của toàn bộ `ORDER BY`**, bao gồm hướng và vị trí NULL.

### 11.6. Keyset giải quyết được gì, chưa giải quyết được gì?

**Ưu điểm:**

- Không cần bỏ qua hàng loạt bản ghi của những trang trước bằng `OFFSET`.
- Thường tận dụng được chỉ mục theo khóa lọc/sắp xếp.
- Một hàng mới chen lên **trước cursor** không làm dịch vị trí trang sau như `OFFSET`.
- Dễ mô tả luồng “tải thêm” sau hàng đã thấy cuối cùng.

**Giới hạn:**

- Không thuận tiện để **nhảy trực tiếp tới trang 100** nếu không có cursor tương ứng.
- Thường chỉ hỗ trợ đi tuần tự hoặc cần cơ chế cursor hai chiều riêng.
- Nếu giá trị khóa sắp xếp của một hàng **bị cập nhật** giữa hai trang, hàng có thể di chuyển qua ranh giới và bị lặp/bỏ sót tùy hướng.
- Nếu hàng bị xóa/đổi bộ lọc, tập kết quả cũng thay đổi.
- Nếu cần bảo đảm toàn bộ tập như một ảnh chụp bất biến, keyset một mình **không đủ**.

Lựa chọn phụ thuộc vào mục tiêu: trang danh sách tương tác, feed liên tục, hoặc báo cáo cần xuất một tập đóng băng.

## 12. Ổn định thứ tự khác với ổn định tập dữ liệu

### 12.1. Hai khái niệm thường bị nhầm

**Deterministic ordering**: Với **cùng tập hàng, cùng giá trị sắp xếp và cùng quy tắc so sánh**, thứ tự được xác định rõ. Ví dụ `ORDER BY created_at DESC, order_id DESC`.

**Consistent snapshot**: Nhiều truy vấn cùng quan sát **một trạng thái dữ liệu** theo quy tắc cô lập của DBMS, để các hàng không thay đổi bất ngờ giữa các lần đọc trong phạm vi được bảo đảm.

Một ứng dụng có thể có deterministic ordering nhưng vẫn **không có cùng snapshot** giữa hai request HTTP.

### 12.2. READ COMMITTED và REPEATABLE READ trong PostgreSQL

Ở PostgreSQL, tại mức cô lập `READ COMMITTED`, các câu `SELECT` độc lập thường có snapshot của riêng từng câu. Trong khi đó, giao dịch `REPEATABLE READ` dùng một snapshot ổn định đối với các thay đổi của giao dịch khác trong phạm vi giao dịch đó.

Ví dụ khái niệm:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 0;

SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 3;

COMMIT;
```

Trong cùng giao dịch đọc này, hai truy vấn quan sát dữ liệu nhất quán theo snapshot của giao dịch, tránh việc các transaction khác vừa chèn/xóa làm dịch trang giữa hai câu.

**Không nên giữ một giao dịch snapshot mở quá lâu chỉ để người dùng bấm trang trong nhiều phút hoặc giờ.** Giao dịch dài có chi phí tài nguyên, có thể ảnh hưởng cơ chế dọn phiên bản MVCC và vận hành. Với nhiều request độc lập, cần xem xét giới hạn “as-of”, snapshot/result set được lưu có thời hạn, hoặc kiến trúc xuất báo cáo riêng.

### 12.3. Mốc thời gian cao nhất không tự tạo snapshot đầy đủ

Một cách phổ biến là ghi nhận:

```text
cutoff_created_at = 2026-12-05 11:15:00+07
```

và thêm:

```sql
WHERE created_at <= TIMESTAMPTZ '2026-12-05 11:15:00+07'
```

Điều này có thể **chặn đơn mới có created_at muộn hơn mốc**, nhưng chưa bảo đảm tập dữ liệu cố định:

- Có thể chèn trễ một đơn có `created_at` **cũ hơn cutoff**.
- Trạng thái, tổng tiền hoặc thời điểm của đơn cũ có thể thay đổi.
- Một đơn bị xóa hoặc thay đổi bộ lọc vẫn làm kết quả khác.
- Nếu nhiều đơn cùng đúng cutoff, phải tiếp tục có tie-breaker.

Vì vậy, một điều kiện cutoff **không đồng nghĩa** với snapshot MVCC đầy đủ. Muốn “xuất chính xác những hàng tồn tại ở T”, phải có cơ chế lưu/tái dựng trạng thái T với hỗ trợ của hệ thống.

### 12.4. Chọn chính sách theo nghiệp vụ

| Nhu cầu | Hướng thiết kế thường hợp lý |
| --- | --- |
| Danh sách đơn cập nhật liên tục, người dùng kéo để tải thêm | `ORDER BY` toàn phần + keyset cursor |
| Bảng nhỏ, cần chọn trang số 1, 2, 3 | `ORDER BY` toàn phần + `LIMIT/OFFSET` |
| Báo cáo đối soát cố định trong một giao dịch ngắn | Snapshot nhất quán và thứ tự toàn phần |
| Xuất dữ liệu lớn qua nhiều tác vụ/giờ | Đóng băng danh sách ID, snapshot/phiên bản dữ liệu hoặc cơ chế export nhất quán thích hợp |
| Một bản ghi vừa tạo phải xuất hiện ngay trong giao diện | Đọc từ nguồn đáp ứng read-your-writes hoặc cơ chế phiên bản/đồng bộ phù hợp |
| Đọc từ read replica bất đồng bộ | Xem xét độ trễ replication ngoài vấn đề sắp xếp |

Phân biệt yêu cầu **thứ tự** với yêu cầu **độ mới** là một phần quan trọng của thiết kế dữ liệu đáng tin cậy.

## 13. FETCH FIRST, OFFSET theo chuẩn và WITH TIES

### 13.1. FETCH FIRST ... ROWS ONLY

Trong PostgreSQL, có thể viết truy vấn tương đương với `LIMIT 3`:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 3 ROWS ONLY;
```

Kết quả là `1010, 1009, 1008`.

Có thể dùng cú pháp `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY`:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 3 ROWS FETCH NEXT 3 ROWS ONLY;
```

Kết quả trang 2 là `1007, 1006, 1005` trên tập dữ liệu không đổi.

`FETCH FIRST`/`FETCH NEXT` có nguồn gốc từ cú pháp SQL chuẩn; `LIMIT` là cú pháp phổ biến được PostgreSQL và nhiều DBMS hỗ trợ. Một số hệ khác sử dụng `TOP` hoặc cú pháp riêng; không sao chép nguyên câu lệnh giới hạn giữa mọi DBMS mà không kiểm tra.

### 13.2. WITH TIES — lấy thêm những hàng hòa với ranh giới

Một yêu cầu khác với “lấy đúng hai hàng” là:

> “Lấy hai vị trí cao nhất theo tổng tiền; nếu nhiều đơn có tổng bằng đơn cuối, lấy tất cả các đơn hòa điểm.”

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC
FETCH FIRST 2 ROWS WITH TIES;
```

Theo dữ liệu mẫu, thứ tự tổng tiền lớn nhất:

- `1004`: 450000.
- `1009` và `1010`: 350000, cùng đứng ở mức tổng tiền tiếp theo.

Vì hàng thứ hai có `total_vnd = 350000`, `WITH TIES` giữ **cả hai** đơn có tổng 350000. Kết quả có **ba hàng**, dù yêu cầu `FETCH FIRST 2 ROWS`.

Để trình bày theo thứ tự ổn định giữa hai hàng hòa, cần một lớp truy vấn ngoài sắp xếp kết quả nếu cần, bởi thêm `order_id` vào **chính `ORDER BY` được dùng để xác định ties** sẽ thay đổi tập giá trị dùng để xét hòa:

```sql
-- Hai hàng không còn hòa theo TOÀN BỘ bộ khóa ORDER BY.
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC, order_id DESC
FETCH FIRST 2 ROWS WITH TIES;
-- Chỉ hai hàng: 1004 và 1010.
```

**Quy tắc:** `WITH TIES` xét các hàng có **cùng toàn bộ giá trị `ORDER BY` liên quan tại ranh giới**, không chỉ cùng giá trị của cột đầu tiên nếu đã bổ sung cột phá hòa.

### 13.3. Lấy nhóm hòa nhưng sắp kết quả ổn định

Nếu nghiệp vụ muốn lấy hai vị trí xếp theo **tổng tiền** (kèm tất cả hàng hòa), rồi hiển thị ổn định theo ID, có thể dùng truy vấn con:

```sql
SELECT t.order_id, t.total_vnd
FROM (
    SELECT order_id, total_vnd
    FROM orders
    ORDER BY total_vnd DESC
    FETCH FIRST 2 ROWS WITH TIES
) AS t
ORDER BY t.total_vnd DESC, t.order_id DESC;
```

Kết quả:

| order_id | total_vnd |
| ---: | ---: |
| 1004 | 450000 |
| 1010 | 350000 |
| 1009 | 350000 |

Lớp trong quyết định **những hàng thuộc kết quả top-N with ties**, lớp ngoài quyết định **thứ tự trình bày giữa các hàng đã chọn**.

Trong SQL, nhiều biến thể xếp hạng có thể được viết bằng window functions; chọn phương pháp theo định nghĩa “hai vị trí” hay “hai giá trị khác nhau”.

## 14. TOP-N sau GROUP BY và HAVING

`ORDER BY` và giới hạn thường xuất hiện trong báo cáo tổng hợp.

### 14.1. Khách nào có tổng giá trị đơn lớn nhất?

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_order_value_vnd
FROM orders
GROUP BY customer_id
ORDER BY total_order_value_vnd DESC, customer_id ASC
LIMIT 3;
```

Từ dữ liệu mẫu:

| customer_id | order_count | total_order_value_vnd |
| ---: | ---: | ---: |
| 3 | 2 | 800000 |
| 2 | 3 | 495000 |
| 1 | 3 | 435000 |

Khách 4 có hai đơn tổng 410000, nên nằm sau ba khách trên.

**Chú ý:** `SUM(total_vnd)` ở đây cộng **mọi trạng thái** gồm `CANCELLED` và `PENDING`. Đây là **tổng giá trị đơn ghi nhận** theo ví dụ, **không phải doanh thu đã thu**. Muốn báo cáo “đơn PAID” thì thêm `WHERE status = 'PAID'` trước tổng hợp:

```sql
SELECT
    customer_id,
    SUM(total_vnd) AS paid_order_value_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_order_value_vnd DESC, customer_id ASC;
```

Ngay cả khi đơn có `status = 'PAID'`, hệ thống kế toán thực tế vẫn cần quy tắc ghi nhận doanh thu, phí, thuế, hoàn tiền và thời điểm đối soát; không tự đồng nhất `PAID` với doanh thu kế toán.

### 14.2. Thứ tự của GROUP BY không được bảo đảm

`GROUP BY customer_id` không nói rằng các nhóm phải xuất hiện theo `customer_id` tăng dần. DBMS có thể dùng hash aggregation hoặc sắp xếp trung gian.

Muốn thứ tự kết quả tổng hợp, phải có `ORDER BY` **ở truy vấn ngoài cùng**.

### 14.3. HAVING lọc nhóm, ORDER BY sắp nhóm còn lại

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_vnd) AS total_order_value_vnd
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 3
ORDER BY total_order_value_vnd DESC, customer_id ASC
LIMIT 2;
```

- `GROUP BY` tạo nhóm theo khách.
- `HAVING COUNT(*) >= 3` giữ những khách có ít nhất ba đơn.
- `ORDER BY` xếp các nhóm còn lại.
- `LIMIT 2` chỉ lấy tối đa hai nhóm đầu.

Trong ví dụ có hai khách đủ điều kiện: khách 2 rồi khách 1.

## 15. Top-N theo từng nhóm: ROW_NUMBER, RANK và DENSE_RANK

Yêu cầu “lấy ba đơn mới nhất toàn hệ thống” khác với “lấy **một đơn mới nhất cho mỗi khách**”.

### 15.1. ROW_NUMBER với khóa phá hòa

PostgreSQL hỗ trợ window functions:

```sql
WITH ranked_orders AS (
    SELECT
        order_id,
        customer_id,
        created_at,
        total_vnd,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM orders
)
SELECT
    customer_id, order_id, created_at, total_vnd
FROM ranked_orders
WHERE rn = 1
ORDER BY customer_id ASC;
```

Kết quả trên dữ liệu minh họa:

| customer_id | order_id | Lý do |
| ---: | ---: | --- |
| 1 | 1006 | Đơn mới nhất của khách 1 |
| 2 | 1008 | Đơn mới nhất của khách 2 |
| 3 | 1009 | Đơn mới nhất của khách 3 |
| 4 | 1010 | Đơn mới nhất của khách 4 |

`PARTITION BY customer_id` tạo các nhóm để đánh số; `ORDER BY created_at DESC, order_id DESC` bên trong window xác định hàng mới nhất **trong từng khách**.

**Lưu ý quan trọng:** `ORDER BY` **bên trong `OVER (...)`** dùng để tính thứ tự/cửa sổ của hàm; nó **không bảo đảm thứ tự trả hàng cuối cùng**. Vì vậy truy vấn ngoài vẫn có `ORDER BY customer_id ASC`.

### 15.2. RANK và DENSE_RANK cho các hàng hòa

Nếu chỉ xếp theo `total_vnd DESC`:

- `ROW_NUMBER()` gán số thứ tự khác nhau cho từng hàng, dù cùng tổng.
- `RANK()` cho các hàng hòa cùng hạng, để lại **khoảng trống** ở hạng tiếp theo.
- `DENSE_RANK()` cho các hàng hòa cùng hạng, **không để khoảng trống** giữa các giá trị hạng khác nhau.

Ví dụ tổng cao nhất 450000 có hạng 1; hai đơn 350000 có hạng 2; giá trị tiếp theo 285000 có hạng 4 theo `RANK` nhưng hạng 3 theo `DENSE_RANK`.

```sql
SELECT
    order_id,
    total_vnd,
    RANK() OVER (ORDER BY total_vnd DESC) AS rank_number,
    DENSE_RANK() OVER (ORDER BY total_vnd DESC)
        AS dense_rank_number
FROM orders
ORDER BY total_vnd DESC, order_id DESC;
```

Nếu muốn hai **mức giá trị khác nhau** cao nhất, có thể dùng `DENSE_RANK() <= 2`, nhận một đơn 450000 và hai đơn 350000. Điều này khác với “lấy đúng hai hàng” dùng `ROW_NUMBER`.

Khi muốn phá hòa để **chọn đúng một hàng**, bổ sung khóa duy nhất vào `ORDER BY` bên trong `ROW_NUMBER`. Khi muốn **giữ tất cả các hàng hòa theo tổng tiền**, đừng đưa khóa duy nhất vào window `ORDER BY` dùng để định nghĩa hạng bằng nhau, vì nó sẽ làm các hàng không còn hòa.

## 16. Sắp xếp văn bản, mã và thời gian: cẩn thận với quy tắc so sánh

### 16.1. Số và chuỗi biểu diễn số khác nhau

Nếu ID lưu bằng chuỗi:

```text
'2', '10', '100'
```

thứ tự **từ điển chuỗi** có thể không phải thứ tự số: tùy collation, `'10'` có thể đứng trước `'2'`. Nếu ý nghĩa là lượng hoặc ID dạng số, nên dùng **kiểu dữ liệu phù hợp**, không chỉ ép kiểu trong mọi truy vấn.

Ví dụ minh họa:

```sql
SELECT value_text
FROM (VALUES ('2'), ('10'), ('100')) AS t(value_text)
ORDER BY value_text COLLATE "C" ASC;
```

Với collation `"C"`, thứ tự là `10, 100, 2` dưới dạng văn bản. Nếu một truy vấn muốn hiểu giá trị như số:

```sql
SELECT value_text
FROM (VALUES ('2'), ('10'), ('100')) AS t(value_text)
ORDER BY value_text::INTEGER ASC;
-- 2, 10, 100
```

**Không ép kiểu tùy tiện** trên dữ liệu thực không bảo đảm là số: giá trị như `'A10'` sẽ làm phép ép kiểu thất bại. Lựa chọn kiểu dữ liệu phù hợp ngay từ thiết kế là tốt hơn.

### 16.2. Collation và thứ tự chữ

Thứ tự so sánh chuỗi có thể phụ thuộc **collation**: quy tắc ngôn ngữ, phân biệt chữ hoa/thường và dấu. Ví dụ tên tiếng Việt có dấu có thể được xếp khác với thứ tự byte của ký tự.

Không nên khẳng định một thứ tự chữ nhất định sẽ đúng trên mọi máy và DBMS. Khi thứ tự phải ổn định trong sản phẩm:

- Chỉ định collation hoặc quy tắc chuẩn hóa tên phù hợp.
- Kiểm thử với tên có dấu, viết hoa và viết thường.
- Thêm khóa phá hòa duy nhất, vì collation có thể coi một số chuỗi tương đương khi sắp xếp.
- Khi nâng cấp DBMS hoặc dữ liệu collation, đánh giá tác động tới thứ tự và chỉ mục.

### 16.3. Sắp theo LOWER(...)

Ví dụ:

```sql
SELECT full_name
FROM (
    VALUES ('An'), ('an'), ('Bình'), ('bình')
) AS n(full_name)
ORDER BY LOWER(full_name), full_name;
```

`LOWER(full_name)` giảm ảnh hưởng của khác biệt chữ hoa/thường nhưng **không tự giải quyết mọi quy tắc đối chiếu có dấu**. Nếu hai hàng vẫn hòa, một khóa duy nhất cuối cùng sẽ cần thiết khi phân trang.

Hàm đặt trên cột có thể ảnh hưởng khả năng tận dụng chỉ mục thông thường; PostgreSQL có thể cần **expression index** phù hợp nếu workload thật sự cần.

### 16.4. Thời gian và múi giờ

`TIMESTAMPTZ` có thể hiển thị khác theo thiết lập phiên. Để xem theo giờ Việt Nam:

```sql
SELECT
    order_id,
    created_at,
    created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS created_at_vietnam
FROM orders
ORDER BY created_at DESC, order_id DESC;
```

Sắp xếp theo `created_at` giữ thứ tự **mốc thời gian tuyệt đối**. Nếu mục tiêu là “đơn theo **ngày kinh doanh địa phương**”, cần xác định timezone, quy tắc ngày và dùng biểu thức tương ứng. Không chỉ đổi định dạng hiển thị rồi suy ra cách nhóm hay sắp theo ngày đã đúng.

## 17. ORDER BY trong subquery, CTE, VIEW và UNION

### 17.1. ORDER BY bên trong không phải bảo đảm thứ tự cuối cùng

Xét:

```sql
SELECT q.order_id, q.created_at
FROM (
    SELECT order_id, created_at
    FROM orders
    ORDER BY created_at DESC, order_id DESC
) AS q;
```

Không nên dựa vào thứ tự của truy vấn con để coi kết quả của **truy vấn ngoài** đã có hợp đồng thứ tự. Trong SQL, muốn bảo đảm thứ tự khi trả ra người dùng, cần `ORDER BY` ở **cấp trả kết quả cuối cùng**.

Cách viết rõ:

```sql
SELECT q.order_id, q.created_at
FROM (
    SELECT order_id, created_at
    FROM orders
) AS q
ORDER BY q.created_at DESC, q.order_id DESC;
```

### 17.2. ORDER BY trong subquery có LIMIT chọn **tập top-N**

Một truy vấn con có thể dùng `ORDER BY ... LIMIT` để xác định **những hàng thuộc tập top-N**:

```sql
SELECT q.order_id, q.total_vnd
FROM (
    SELECT order_id, total_vnd
    FROM orders
    ORDER BY total_vnd DESC, order_id DESC
    LIMIT 3
) AS q
ORDER BY q.total_vnd ASC, q.order_id ASC;
```

Lớp trong chọn **ba hàng có tổng tiền cao nhất theo thứ tự xác định đầy đủ**: `1004, 1010, 1009`. Lớp ngoài hiển thị **ba hàng đó** theo thứ tự tăng dần của tổng và ID: `1009, 1010, 1004`.

Vì vậy cần phân biệt:

- `ORDER BY` **đi với `LIMIT` ở trong**: quyết định **tập hàng nào được lấy**.
- `ORDER BY` **ở ngoài cùng**: quyết định **trật tự trình bày cuối**.

### 17.3. CTE và VIEW không tự bảo đảm thứ tự cho bên ngoài

Một CTE hoặc view có thể chứa truy vấn sắp xếp, nhưng các lớp truy vấn sử dụng nó không nên giả định thứ tự cuối cùng được kế thừa. Nếu cần phân trang trên dữ liệu từ view, đặt `ORDER BY` cùng với `LIMIT/OFFSET` ở **truy vấn lấy trang**, theo khóa duy nhất phù hợp.

### 17.4. UNION/UNION ALL

Khi kết hợp nhiều nguồn:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'

UNION ALL

SELECT order_id, created_at
FROM orders
WHERE status = 'PENDING'

ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`ORDER BY` cuối cùng sắp **kết quả kết hợp**. Trong ví dụ này, hai điều kiện trạng thái loại trừ nhau nên mỗi đơn không xuất hiện ở cả hai nhánh; nếu các nhánh chồng lấn, `UNION ALL` có thể tạo hàng lặp, và `order_id` không còn duy nhất ở **kết quả hợp nhất**. Khi đó cần xác định lại mức hạt/khóa phá hòa hoặc dùng `UNION`/một phép lọc phù hợp nếu mục tiêu là hàng phân biệt.

Không dùng thứ tự của từng nhánh riêng lẻ để suy ra thứ tự của kết quả chung.

## 18. DISTINCT, GROUP BY và giới hạn kết quả

### 18.1. DISTINCT không tự tạo thứ tự

```sql
SELECT DISTINCT customer_id
FROM orders;
```

Truy vấn trả tập các giá trị khách khác nhau nhưng **không cam kết** thứ tự.

Muốn sắp theo ID:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id ASC;
```

### 18.2. Sắp DISTINCT theo cột không có trong kết quả

Trong PostgreSQL, câu lệnh như sau không hợp lệ khi `ORDER BY created_at` không nằm trong danh sách `SELECT DISTINCT`:

```sql
-- Ví dụ lỗi:
SELECT DISTINCT customer_id
FROM orders
ORDER BY created_at DESC;
```

Ngay cả bỏ qua cú pháp, câu hỏi “sắp **mỗi khách duy nhất** theo `created_at` của đơn nào?” cũng **chưa được định nghĩa**: mỗi khách có thể có nhiều đơn.

Phải xác định quy tắc, ví dụ “mỗi khách theo thời gian đơn **gần nhất**”:

```sql
SELECT
    customer_id,
    MAX(created_at) AS last_order_at
FROM orders
GROUP BY customer_id
ORDER BY last_order_at DESC, customer_id ASC;
```

Hoặc “lấy **đúng một đơn mới nhất mỗi khách**” dùng `ROW_NUMBER` như mục 15.

**Điểm cốt lõi:** Muốn có thứ tự ổn định, trước tiên phải xác định **một hàng kết quả đại diện cho đối tượng nào** và giá trị sắp xếp của đối tượng ấy được tính ra sao.

## 19. Chỉ mục và chi phí ORDER BY + LIMIT

### 19.1. Khi không có chỉ mục sắp xếp phù hợp

Với nhiều hàng, DBMS có thể phải thu thập các hàng thỏa bộ lọc rồi **sắp xếp** để tìm top-N. Các kỹ thuật thực thi có thể gồm sort toàn bộ, top-N sort hoặc các phương án khác theo tối ưu hóa.

Chi phí phụ thuộc vào:

- Số hàng sau `WHERE`.
- Số biểu thức và kiểu dữ liệu cần so sánh.
- Có cần đọc thêm cột ngoài chỉ mục hay không.
- Số hàng yêu cầu bởi `LIMIT`.
- Chỉ mục, phân bố dữ liệu và lựa chọn kế hoạch.
- Bộ nhớ, I/O, xử lý song song và phiên bản DBMS.

`LIMIT 10` không tự bảo đảm truy vấn nhanh nếu DBMS phải duyệt một lượng dữ liệu rất lớn để xác định 10 hàng đầu.

### 19.2. Chỉ mục theo cột lọc và thứ tự

Với danh sách đơn `PAID` mới nhất:

```sql
CREATE INDEX idx_orders_status_created_id
ON orders(status, created_at DESC, order_id DESC);
```

Kết hợp với truy vấn:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Chỉ mục có thể giúp DBMS tìm các đơn trạng thái `PAID` theo trật tự phù hợp mà không cần sắp xếp toàn bộ, tùy kế hoạch. Thứ tự chỉ mục đặt `status` trước vì đó là điều kiện **bằng nhau** trong bộ lọc, sau đó là hai khóa sắp xếp.

Một truy vấn keyset với cùng bộ lọc và khóa có thể tận dụng chỉ mục này để tiếp tục từ vị trí thích hợp.

**Không bảo đảm:** PostgreSQL có thể chọn scan khác nếu bảng nhỏ, thống kê hoặc mức độ chọn lọc không phù hợp. Chỉ mục còn tăng chi phí ghi và lưu trữ.

### 19.3. Hướng sắp xếp trong chỉ mục

Chỉ mục B-tree có khả năng hỗ trợ một số truy vấn sắp xếp theo chiều xuôi/ngược tùy cấu trúc và DBMS. Với tổ hợp nhiều cột có **hướng trộn**, ví dụ `created_at DESC, order_id ASC`, lựa chọn hướng trong index có thể quan trọng hơn so với chỉ một cột.

Khi thiết kế chỉ mục, hãy xét **đúng chuỗi điều kiện `WHERE` và `ORDER BY`**, thay vì tạo index cho từng cột rời rạc rồi mặc định chúng cộng lại như một thứ tự tổng hợp.

### 19.4. Xem kế hoạch thực thi

```sql
EXPLAIN
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`EXPLAIN` cho biết kế hoạch dự kiến. Trong môi trường kiểm thử với tải đại diện, có thể dùng:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 5;
```

`EXPLAIN ANALYZE` **thực thi truy vấn** để đo; với các truy vấn ghi, điều đó có tác động dữ liệu nếu không có biện pháp kiểm soát. Ở đây là `SELECT` nhưng vẫn nên cân nhắc môi trường, tải và quyền.

Quan sát kế hoạch, độ trễ và chi phí I/O trước khi kết luận một chỉ mục có lợi. **Truy vấn nhanh nhưng sắp xếp không toàn phần vẫn có thể phân trang sai.**

## 20. Phân trang trong ứng dụng: giao ước API

Một API danh sách thường nhận yêu cầu kiểu:

```text
GET /orders?status=PAID&limit=20&cursor=...
```

Phía máy chủ phải định nghĩa một hợp đồng rõ:

| Thành phần | Ví dụ | Điều cần bảo đảm |
| --- | --- | --- |
| Bộ lọc | `status=PAID` | Giữ nhất quán giữa các trang |
| Thứ tự | `created_at DESC, order_id DESC` | Có khóa phá hòa duy nhất |
| Giới hạn | `limit=20` | Giới hạn tối đa hợp lý, chặn lạm dụng |
| Cursor | `last_created_at` + `last_order_id` | Khớp bộ lọc và định nghĩa thứ tự |
| Độ mới | Danh sách sống, có thể thay đổi | Nêu rõ không phải snapshot đóng băng |
| Quyền truy cập | Chỉ đơn người dùng được xem | Áp dụng trước khi giới hạn/phân trang |
| Tín hiệu hết trang | Ít hàng hơn limit hoặc truy vấn thêm một hàng | Không suy luận từ thứ tự không bảo đảm |

### 20.1. Lấy limit + 1 để biết còn trang sau

Nếu API muốn hiển thị nút “tải thêm”, một cách thường dùng là lấy `page_size + 1` hàng:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 4;
```

Giả sử kích thước trang công bố là 3. Máy chủ chỉ trả **ba hàng đầu**, đồng thời dùng hàng thứ tư để biết **tại thời điểm truy vấn có thêm hàng** sau trang đó. Cursor gửi về được lấy từ **hàng thứ ba đã trả**, không phải hàng thứ tư bị giữ lại.

Nếu có thêm/xóa dữ liệu sau đó, trạng thái “còn trang” có thể thay đổi. Đây là tín hiệu cho snapshot hiện tại, không phải cam kết tồn tại vĩnh viễn.

### 20.2. Bộ lọc quyền phải tham gia truy vấn

Nếu người dùng chỉ được xem đơn của `customer_id = 2`:

```sql
SELECT order_id, created_at, total_vnd
FROM orders
WHERE customer_id = 2
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

Ứng dụng phải xác minh `customer_id` tương ứng với người dùng đã xác thực và phạm vi quyền được phép. Không nên lấy mọi đơn rồi **phân trang trước**, sau đó chỉ lọc quyền ở tầng giao diện: cách đó vừa sai số lượng trang, vừa có thể làm lộ dữ liệu.

Trong hệ thống đa thuê bao, các khóa tenant và quyền phải nằm trong quy tắc truy vấn, index và cursor phù hợp. Một khóa duy nhất trong phạm vi tenant có thể không duy nhất toàn hệ thống; khi xây khóa phá hòa, xét đúng tập dữ liệu và khóa được khai báo.

### 20.3. Không nhầm thứ tự của API với thứ tự dữ liệu bên trong JSON

Một response chứa mảng các đơn có thứ tự theo query, nhưng ý nghĩa thứ tự phải xuất phát từ **ORDER BY đã cam kết**. Không nên để lớp ORM, serializer hoặc UI vô tình tự xếp lại theo tên, trạng thái hay ID nếu API đã công bố thứ tự “mới nhất”.

Nếu API đổi tiêu chí từ `created_at` sang `updated_at`, cursor cũ có thể không còn hợp lệ; cần version hóa hoặc từ chối cursor không tương thích.

## 21. Lỗi thường gặp khi sắp xếp và giới hạn

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| `LIMIT 10` không có `ORDER BY` để lấy “10 mới nhất” | Lấy một tập 10 hàng bất kỳ theo kế hoạch | Chỉ rõ `ORDER BY created_at DESC` |
| Sắp theo `created_at` nhưng không có phá hòa | Các đơn cùng thời điểm đổi vị trí | Thêm khóa duy nhất `order_id` |
| Tin khóa chính tự làm kết quả `SELECT` có thứ tự | Thứ tự quan sát không được bảo đảm | `ORDER BY` tường minh |
| `LIMIT/OFFSET` trên dữ liệu đang chèn/xóa | Trang sau trùng hoặc thiếu hàng | Cân nhắc keyset/snapshot theo yêu cầu |
| Keyset chỉ so `created_at < last_time` | Bỏ sót đơn cùng thời điểm đứng sau cursor | So cả `(created_at, order_id)` |
| Dùng điều kiện `<` cho mọi kiểu ORDER BY | Sai với ASC hoặc hướng trộn | Tạo predicate khớp từng chiều |
| Dùng cột nullable trong cursor mà không xử lý NULL | So sánh có thể thành UNKNOWN | Khóa NOT NULL hoặc predicate theo nhóm NULL |
| Thêm ID phá hòa vào `WITH TIES` | Làm các hàng không còn hòa theo tổng tiền | Tách tập WITH TIES và thứ tự trình bày |
| Dùng `ORDER BY` trong CTE rồi nghĩ ngoài cùng cũng đã sắp | Kết quả ngoài không có hợp đồng thứ tự | `ORDER BY` ở truy vấn ngoài cùng |
| `ROW_NUMBER() OVER (ORDER BY ...)` rồi quên sắp kết quả cuối | Đánh số đúng nhưng hiển thị không bảo đảm thứ tự | Thêm `ORDER BY` ngoài cùng |
| `DISTINCT customer_id ORDER BY created_at` | Không xác định đơn nào của khách dùng để sắp | `GROUP BY/MAX` hoặc chọn một đơn mỗi khách |
| Sắp chuỗi ID như số | `'10'` có thể đứng trước `'2'` | Chọn kiểu đúng; ép kiểu có kiểm soát |
| Không chỉ định `NULLS FIRST/LAST` | NULL xuất hiện vị trí bất ngờ giữa DBMS | Viết tường minh nếu có ý nghĩa |
| Đổi collation nhưng không kiểm thử | Thứ tự tên và cursor có thể đổi | Kiểm thử và version hóa hợp đồng sort |
| `ORDER BY created_at, order_id` sau `JOIN` nhiều dòng/đơn | `order_id` không còn duy nhất trong kết quả | Thêm khóa dòng hoặc tổng hợp về mức đơn |
| Tạo index nhưng bỏ qua nghĩa của query | Truy vấn nhanh vẫn trả sai kết quả | Đúng ngữ nghĩa trước, tối ưu sau |
| Tin cutoff timestamp là snapshot bất biến | Đơn chèn trễ/đổi trạng thái vẫn thay tập | Cơ chế snapshot/phiên bản phù hợp |
| Ghép chuỗi `sort` từ người dùng vào SQL | Rủi ro injection hoặc sort ngoài hợp đồng | Whitelist tên sort và hướng |
| Tách dữ liệu sang replica nhưng đòi mới ngay sau ghi | Có thể đọc bản cũ dù ORDER BY đúng | Read-your-writes/đồng bộ phù hợp |

## 22. Bài tập vận dụng

Các bài sau dùng bảng `orders` đã tạo ở mục 3, trừ khi có ghi chú khác.

### Bài 1 — Ba đơn mới nhất

**Yêu cầu:** Viết SQL trả `order_id`, `created_at` của **ba đơn mới nhất**, luôn phân định những đơn cùng thời gian bằng ID lớn trước.

**Gợi ý:**

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

Kết quả: `1010, 1009, 1008`.

### Bài 2 — Tổng tiền lớn và trường hợp hòa

**Yêu cầu:** Viết SQL lấy ba đơn có tổng tiền cao nhất; khi tổng bằng nhau, ID lớn hơn đứng trước. Hãy dự đoán ID.

**Gợi ý:** `ORDER BY total_vnd DESC, order_id DESC LIMIT 3`. Kết quả: `1004, 1010, 1009`.

### Bài 3 — Phân trang theo OFFSET

Với `page_size = 3`, hãy viết trang 3 theo thứ tự mới nhất với khóa phá hòa. Dự đoán những ID được trả về.

**Gợi ý:**

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3 OFFSET 6;
```

Kết quả: `1004, 1003, 1002`.

### Bài 4 — Vì sao LIMIT 1 không xác định?

Truy vấn:

```sql
SELECT order_id
FROM orders
ORDER BY created_at DESC
LIMIT 1;
```

**Câu hỏi:** Có thể ra `1009` hoặc `1010` không? Sửa thế nào để luôn chọn một đơn theo quy tắc đã định?

**Gợi ý:** Có, vì hai đơn cùng thời điểm lớn nhất. Thêm `order_id DESC` để chọn `1010`.

### Bài 5 — Keyset sau cursor

Trang đầu theo `created_at DESC, order_id DESC` có hàng cuối là `1008` tại `2026-12-04 10:00:00+07`.

**Yêu cầu:** Viết điều kiện để lấy ba hàng tiếp theo. Tại sao chỉ dùng `created_at < last_time` là thiếu?

**Gợi ý:** Dùng `WHERE (created_at,order_id) < (TIMESTAMPTZ '2026-12-04 10:00:00+07',1008)`. Kết quả `1007,1006,1005`; `1007` cùng thời điểm nhưng ID nhỏ hơn `1008`.

### Bài 6 — NULLS FIRST và NULLS LAST

Cột `shipped_at` của nhiều đơn là NULL.

**Yêu cầu:** Viết hai truy vấn: một đưa đơn chưa có thời điểm giao lên đầu, một đưa chúng xuống cuối; trong mỗi nhóm, ID tăng dần.

**Gợi ý:** `ORDER BY shipped_at ASC NULLS FIRST, order_id ASC` và `ORDER BY shipped_at ASC NULLS LAST, order_id ASC`.

### Bài 7 — Hai chiều trong keyset

Với thứ tự `ORDER BY created_at DESC, order_id ASC`, cursor cuối trang có `created_at = t` và `order_id = x`.

**Câu hỏi:** Vì sao `(created_at,order_id) < (t,x)` không đúng trong trường hợp này? Viết predicate.

**Gợi ý:** Dùng `created_at < t OR (created_at = t AND order_id > x)`; tiêu chí thứ hai là ASC.

### Bài 8 — WITH TIES khác LIMIT

Trên bảng orders, chạy:

```sql
SELECT order_id, total_vnd
FROM orders
ORDER BY total_vnd DESC
FETCH FIRST 2 ROWS WITH TIES;
```

**Câu hỏi:** Vì sao có thể trả ba hàng? Nếu thêm `order_id DESC` vào `ORDER BY`, kết quả thay đổi thế nào?

**Gợi ý:** Hai đơn có cùng mức 350000 tại vị trí thứ hai nên được giữ cả. Khi thêm ID vào bộ khóa xét hòa, chỉ còn hai hàng được chọn.

### Bài 9 — Tổng theo khách

**Yêu cầu:** Tính tổng `total_vnd` của các đơn `PAID` cho mỗi khách. Sắp theo tổng giảm dần, phá hòa bằng `customer_id ASC`.

**Gợi ý:**

```sql
SELECT customer_id, SUM(total_vnd) AS paid_total_vnd
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY paid_total_vnd DESC, customer_id ASC;
```

Đừng gọi chỉ số này là doanh thu kế toán khi chưa có quy tắc kế toán/hoàn tiền.

### Bài 10 — Top một đơn mỗi khách

**Yêu cầu:** Dùng `ROW_NUMBER` lấy một đơn mới nhất của mỗi khách, phân định bằng ID giảm dần, rồi xuất kết quả theo `customer_id ASC`.

**Gợi ý:** Dùng `PARTITION BY customer_id ORDER BY created_at DESC, order_id DESC` trong window, sau đó lọc `rn=1` ở truy vấn ngoài.

### Bài 11 — Chèn đơn giữa hai trang

Trang 1 chứa `1010,1009,1008`. Một đơn mới hơn tất cả được chèn trước khi lấy trang 2 bằng `OFFSET 3`.

**Câu hỏi:** Vì sao `1008` có thể lặp lại? Thêm `order_id` vào `ORDER BY` đã đủ giải quyết chưa?

**Gợi ý:** Vị trí trong danh sách dịch đi một hàng. Khóa phá hòa giúp thứ tự đầy đủ trong mỗi snapshot, **không** làm các snapshot giống nhau. Cân nhắc keyset hoặc cơ chế đóng băng kết quả.

### Bài 12 — Kiểm tra kỳ vọng về thời gian

Hai thời điểm sau có cùng mốc tuyệt đối hay không?

```text
2026-12-01 09:00:00+07
2026-12-01 02:00:00+00
```

**Gợi ý:** Có. Với kiểu `TIMESTAMPTZ`, hai chuỗi biểu diễn cùng một mốc thời gian, nên nếu sắp chỉ theo trường thời gian chúng hòa. Cần ID/khóa phụ nếu muốn thứ tự toàn phần.

### Bài 13 — DISTINCT và ý nghĩa xếp hạng

Nhà phân tích muốn danh sách **khách duy nhất** xếp theo ngày đặt đơn gần nhất. Họ thử:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY created_at DESC;
```

**Câu hỏi:** Vì sao cách viết này không phù hợp trong PostgreSQL và chưa rõ về mặt ý nghĩa? Viết cách đúng.

**Gợi ý:** Một khách có nhiều thời điểm tạo; cần xác định `MAX(created_at)` theo khách rồi sắp các nhóm, hoặc chọn bản ghi mới nhất bằng window. `SELECT DISTINCT` không tự chọn “đơn gần nhất của khách”.

### Bài 14 — Khóa phá hòa sau JOIN

Bảng `order_items(order_id,line_no,product_id)` có hai dòng cho đơn `1001`. Truy vấn ghép `orders` và `order_items`, rồi sắp theo `created_at DESC, order_id DESC`.

**Câu hỏi:** Thứ tự đã đầy đủ ở mức từng **dòng hàng** chưa?

**Gợi ý:** Chưa, vì hai dòng có cùng thời điểm và `order_id`. Thêm `line_no` (giả sử khóa ghép `(order_id,line_no)` là duy nhất) để phân định các hàng.

### Bài 15 — Chọn chỉ mục phù hợp

API thường chạy:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

**Yêu cầu:** Đề xuất một chỉ mục, giải thích vai trò của từng cột và cách kiểm chứng hiệu quả.

**Gợi ý:** `CREATE INDEX ... ON orders(status, created_at DESC, order_id DESC)`; xem `EXPLAIN` hoặc `EXPLAIN (ANALYZE, BUFFERS)` với quy mô dữ liệu đại diện. Không bảo đảm optimizer luôn chọn index.

### Bài 16 — Đề xuất API tải thêm

**Yêu cầu:** Thiết kế API trả 20 đơn `PAID` mới nhất mỗi lần, có cursor, tín hiệu còn trang và không cho khách truy cập đơn người khác.

**Gợi ý:** Cố định bộ lọc quyền + status, dùng `ORDER BY created_at DESC, order_id DESC`, lấy 21 hàng để biết có trang tiếp, gửi 20 hàng và cursor từ hàng cuối đã gửi. Cursor phải gắn với bộ lọc/hướng và không được tin thông tin quyền do client tự khai báo.

## 23. Bảng kiểm trước khi đưa ORDER BY + LIMIT vào sản xuất

| Câu hỏi tự kiểm | Kết quả mong muốn |
| --- | --- |
| Truy vấn có `ORDER BY` ở cấp cuối trả kết quả không? | Có, nếu người dùng/API cần thứ tự |
| Có xác định rõ tăng hay giảm cho từng tiêu chí? | `ASC`/`DESC` đúng yêu cầu |
| Các hàng có thể hòa trên tiêu chí chính không? | Đã xét timestamp, tổng tiền, status |
| Đã thêm khóa phá hòa duy nhất đúng mức hạt? | Không còn hai hàng đầu ra cùng bộ khóa |
| Có cột nullable trong điều kiện sort/cursor? | Vị trí NULL và predicate được định nghĩa |
| Có quy định collation khi sắp văn bản quan trọng? | Có định nghĩa và kiểm thử |
| Có phân biệt “đúng N hàng” với “N kèm ties”? | Chọn `LIMIT`/`FETCH ... WITH TIES` đúng |
| Phân trang có thể chịu chèn/xóa/sửa trong lúc sử dụng? | Đã chọn offset/keyset/snapshot theo SLA |
| Cursor có gắn cùng filter, sort và quyền? | Không lấy nhầm trang của truy vấn khác |
| Có giao ước độ mới/read-your-writes? | Khớp primary/replica và nhu cầu người dùng |
| Có index phù hợp và số liệu đo? | Không dựa trên phỏng đoán |
| Sau `JOIN`, khóa phá hòa vẫn duy nhất không? | Đã kiểm tra grain của hàng đầu ra |
| Có cần top toàn hệ thống hay top theo nhóm? | Dùng `LIMIT` hoặc window đúng bài toán |
| Có kiểm thử thêm cột, đổi trạng thái, nhiều timestamp trùng? | Bao phủ ca biên |
| Có tránh SQL động từ sort do người dùng nhập? | Dùng whitelist và bind giá trị |

## 24. Ghi nhớ

- **Không có `ORDER BY` thì SQL không bảo đảm thứ tự**. `PRIMARY KEY` hay thứ tự chèn không thay cho việc yêu cầu sắp xếp.
- **ORDER BY có thể chỉ tạo thứ tự một phần**. Khi nhiều hàng trùng giá trị sắp xếp, cần thêm khóa duy nhất thích hợp, ví dụ `ORDER BY created_at DESC, order_id DESC`.
- **`LIMIT`, `OFFSET` và `FETCH` chọn một phần kết quả theo thứ tự đã định**. `WITH TIES` có thể trả nhiều hơn số hàng yêu cầu vì giữ các hàng hòa tại ranh giới.
- **Phân trang cần cả thứ tự và chính sách nhất quán**. Offset có thể lặp/bỏ sót hàng khi dữ liệu thay đổi; keyset dùng khóa cuối trang giúp tránh dịch vị trí do hàng mới chèn trước cursor, nhưng không tự đóng băng toàn bộ dữ liệu.
- **Thứ tự ổn định trong cùng snapshot khác với snapshot ổn định giữa nhiều lần đọc**. Khi yêu cầu xuất dữ liệu cố định, cần cơ chế snapshot/phiên bản phù hợp.
- **Tối ưu bằng chỉ mục sau khi đã đúng ngữ nghĩa**. Index có thể hỗ trợ `WHERE + ORDER BY + LIMIT` nhưng không sửa được một thứ tự thiếu khóa phá hòa hoặc một bộ lọc sai.

Hiểu vững `ORDER BY`, giới hạn kết quả và thứ tự xác định đầy đủ giúp xây danh sách, API phân trang, truy vấn top-N và báo cáo đáng tin cậy. Đây là một bước nền tảng của **DATABASE_FUNDAMENTALS**, liên kết SQL với mô hình quan hệ, khóa và ràng buộc, giao dịch, truy cập đồng thời, chỉ mục và cách vận hành dữ liệu có thể kiểm chứng.
