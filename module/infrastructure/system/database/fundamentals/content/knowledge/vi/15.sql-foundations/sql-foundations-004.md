# INSERT, UPDATE và DELETE: thay đổi dữ liệu có điều kiện

Một nhân viên hỗ trợ cần **thêm phiếu mới**, **chuyển đúng phiếu đang xử lý sang trạng thái hoàn tất**, rồi **xóa một phiếu nháp thử nghiệm**. Ba thao tác tương ứng với `INSERT`, `UPDATE` và `DELETE` trong SQL. Vấn đề không chỉ là nhớ cú pháp: chỉ một câu `UPDATE` hoặc `DELETE` thiếu `WHERE` có thể tác động đến **mọi hàng** trong bảng; một điều kiện quá rộng có thể sửa dữ liệu của nhiều khách; một điều kiện quá chặt có thể không sửa hàng nào.

Bài thuộc chương **Nền tảng SQL** trong mô-đun **DATABASE_FUNDAMENTALS**, nơi người học xây dựng hiểu biết về mô hình quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn, truy vấn, giao dịch và truy cập đồng thời. Ta sẽ học cách **diễn đạt chính xác tập hàng cần thay đổi**, kết hợp điều kiện với khóa định danh, kiểm tra ảnh hưởng của câu lệnh, và hiểu giới hạn của các cơ chế bảo vệ dữ liệu.

**Mục tiêu sau bài học:**

1. Dùng `INSERT` để thêm một hoặc nhiều hàng, kể cả thêm theo điều kiện bằng `INSERT ... SELECT`.
2. Dùng `UPDATE ... WHERE` để sửa chính xác hàng đáp ứng điều kiện và `DELETE ... WHERE` để xóa có chọn lọc.
3. Giải thích tác động của `NULL`, `AND`, `OR`, khóa chính, khóa ngoại và các ràng buộc khi thay đổi dữ liệu.
4. Áp dụng kiểm tra trước/sau, giao dịch, số hàng bị ảnh hưởng và phiên bản bản ghi để giảm rủi ro.
5. Phân biệt cú pháp phổ biến với các tiện ích theo hệ quản trị như `RETURNING` hoặc `ON CONFLICT`.

Các ví dụ chính dùng **SQL kiểu PostgreSQL**; kiến thức nền về `INSERT`, `UPDATE` và `DELETE` phổ biến ở nhiều DBMS, nhưng cú pháp chi tiết về trả hàng, upsert, tham số hóa, khóa và giao dịch có thể khác. Các đoạn mã là **minh họa để học**, không phải lệnh đã chạy trên cơ sở dữ liệu của người học.

## 1. Ba lệnh thay đổi dữ liệu làm gì?

| Câu lệnh | Tác động | Câu hỏi phải trả lời trước khi chạy |
| --- | --- | --- |
| `INSERT` | Thêm hàng mới vào một bảng. | Hàng nào được thêm, lấy giá trị từ đâu, có trùng khóa/vi phạm ràng buộc không? |
| `UPDATE` | Sửa giá trị cột của **các hàng được chọn**. | Hàng nào thỏa `WHERE`, cột nào bị sửa, giá trị mới có hợp lệ không? |
| `DELETE` | Loại bỏ **các hàng được chọn** khỏi bảng. | Hàng nào sẽ mất, có tham chiếu từ bảng khác không, có cần giữ lịch sử không? |

`INSERT`, `UPDATE` và `DELETE` thường được gọi chung là các lệnh **DML — Data Manipulation Language**. Chúng làm thay đổi **các hàng dữ liệu**, khác với `CREATE TABLE` hay `ALTER TABLE` vốn dùng để định nghĩa/chỉnh sửa **cấu trúc**.

Mỗi câu lệnh thay đổi dữ liệu tương tác với:

- **Khóa chính (PK):** xác định hàng, cấm trùng khóa.
- **Khóa ngoại (FK):** giữ liên kết tham chiếu hợp lệ giữa các bảng.
- **`NOT NULL`, `UNIQUE`, `CHECK`:** ngăn một số giá trị hoặc tổ hợp không hợp lệ.
- **Giao dịch:** cho phép kết hợp các thay đổi cần xảy ra cùng nhau.
- **Điều kiện lọc `WHERE`:** xác định tập hàng chịu tác động của `UPDATE` và `DELETE`.

**Chú ý:** `INSERT` không có `WHERE` trực tiếp trong dạng `INSERT ... VALUES`. Muốn thêm hàng **theo điều kiện truy vấn**, có thể dùng `INSERT ... SELECT ... WHERE`; xem phần 3.

## 2. Chuẩn bị bộ dữ liệu mẫu tự chứa

Ta mô hình hóa một hệ thống quản lý **phiếu hỗ trợ khách hàng**. Một khách có thể có nhiều phiếu; một nhân viên hỗ trợ có thể phụ trách nhiều phiếu; một phiếu có trạng thái và mức ưu tiên.

### 2.1. Lược đồ và các quy tắc

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE agents (
    agent_id BIGINT PRIMARY KEY,
    agent_name VARCHAR(100) NOT NULL
);

CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    subject VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN
            ('open', 'in_progress', 'resolved', 'cancelled')),
    priority SMALLINT NOT NULL
        CHECK (priority BETWEEN 1 AND 3),
    assigned_agent_id BIGINT REFERENCES agents(agent_id),
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    version INTEGER NOT NULL DEFAULT 1
        CHECK (version >= 1),
    CHECK (
        (status = 'resolved' AND resolved_at IS NOT NULL)
        OR
        (status <> 'resolved' AND resolved_at IS NULL)
    )
);
```

Giả định của bài:

- `ticket_id` là định danh ổn định của một phiếu. **Không dùng STT hiển thị** để sửa/xóa.
- `customer_id` bắt buộc trỏ đến khách có thật. `assigned_agent_id` cho phép `NULL` nếu chưa phân công.
- `priority` có giá trị 1 (thấp), 2 (thường), 3 (cao).
- Trạng thái `resolved` phải có `resolved_at`; các trạng thái khác phải có `resolved_at IS NULL`.
- `version` tăng khi ta thực hiện những cập nhật có kiểm soát bằng phiên bản. `DEFAULT 1` chỉ áp dụng nếu câu `INSERT` bỏ qua cột này hoặc yêu cầu dùng mặc định.
- Tất cả mốc thời gian là dữ liệu minh họa, không xử lý múi giờ trong bài. Hệ thống thực tế cần quy định rõ thời gian theo UTC/múi giờ và kiểu dữ liệu thích hợp.

Sơ đồ quan hệ:

```mermaid
erDiagram
    CUSTOMERS ||--o{ TICKETS : submits
    AGENTS |o--o{ TICKETS : handles
    CUSTOMERS {
        bigint customer_id PK
        string customer_name
    }
    AGENTS {
        bigint agent_id PK
        string agent_name
    }
    TICKETS {
        bigint ticket_id PK
        bigint customer_id FK
        bigint assigned_agent_id FK
        string status
        int priority
        int version
    }
```

### 2.2. Nạp dữ liệu khởi đầu

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES
    (10, 'Lan'),
    (20, 'Minh'),
    (30, 'Huy');

INSERT INTO agents (agent_id, agent_name)
VALUES
    (7, 'An'),
    (8, 'Vy');

INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at, version
)
VALUES
    (101, 10, 'Không đăng nhập', 'open', 3, NULL,
     '2026-12-10 09:00:00', '2026-12-10 09:00:00', NULL, 1),
    (102, 20, 'Yêu cầu hóa đơn', 'in_progress', 2, 7,
     '2026-12-10 10:00:00', '2026-12-10 10:15:00', NULL, 1),
    (103, 10, 'Cập nhật tài khoản', 'resolved', 1, 7,
     '2026-12-09 15:00:00', '2026-12-10 11:00:00',
     '2026-12-10 11:00:00', 2),
    (104, 30, 'Giao hàng chậm', 'open', 2, NULL,
     '2026-12-12 08:15:00', '2026-12-12 08:15:00', NULL, 1),
    (105, 20, 'Hủy yêu cầu', 'cancelled', 1, NULL,
     '2026-12-08 13:00:00', '2026-12-08 13:00:00', NULL, 1),
    (106, 30, 'Lỗi tải dữ liệu', 'in_progress', 3, 8,
     '2026-12-12 10:30:00', '2026-12-12 10:45:00', NULL, 1);
```

Bảng `tickets` có dữ liệu ban đầu:

| ticket_id | customer_id | status | priority | assigned_agent_id | version |
| ---: | ---: | --- | ---: | ---: | ---: |
| 101 | 10 | open | 3 | NULL | 1 |
| 102 | 20 | in_progress | 2 | 7 | 1 |
| 103 | 10 | resolved | 1 | 7 | 2 |
| 104 | 30 | open | 2 | NULL | 1 |
| 105 | 20 | cancelled | 1 | NULL | 1 |
| 106 | 30 | in_progress | 3 | 8 | 1 |

**Quy ước quan trọng:** các ví dụ ở những phần tiếp theo **được xét độc lập trên dữ liệu khởi đầu**, trừ khi có ghi chú rõ ràng là đang thực hiện tuần tự trong một giao dịch. Nếu sao chép và chạy tất cả câu lệnh lần lượt trên cùng một CSDL mà không khôi phục dữ liệu mẫu, các kết quả sẽ thay đổi.

## 3. INSERT: thêm hàng và thêm có điều kiện

### 3.1. Thêm một hàng với danh sách cột rõ ràng

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES (
    107, 10, 'Cần hỗ trợ đổi mật khẩu', 'open', 2,
    NULL, '2026-12-13 09:30:00', '2026-12-13 09:30:00', NULL
);
```

Câu lệnh thêm **một phiếu mới** có `ticket_id = 107`. Vì bỏ qua `version`, DBMS sử dụng `DEFAULT 1` theo DDL. Khóa ngoại `customer_id = 10` hợp lệ vì khách 10 tồn tại; `assigned_agent_id IS NULL` hợp lệ vì phiếu chưa được phân công.

**Khuyến nghị:** nêu tên cột ngay trong `INSERT` thay vì viết `INSERT INTO tickets VALUES (...)`. Danh sách cột giúp tránh nhầm thứ tự khi lược đồ đổi và cho phép dùng giá trị mặc định một cách tường minh.

### 3.2. Thêm nhiều hàng bằng một câu lệnh

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES
    (107, 10, 'Đổi mật khẩu', 'open', 2, NULL,
     '2026-12-13 09:30:00', '2026-12-13 09:30:00', NULL),
    (108, 30, 'Kiểm tra đơn hàng', 'open', 1, NULL,
     '2026-12-13 09:35:00', '2026-12-13 09:35:00', NULL);
```

Ví dụ này **thay thế** câu chèn một hàng phía trên, không được chạy tiếp ngay sau khi đã tạo 107, vì sẽ trùng `PRIMARY KEY(ticket_id)`. Trong tình huống này, `INSERT` thành công sẽ bổ sung hai hàng.

### 3.3. INSERT ... SELECT: nguồn dữ liệu là một truy vấn

`INSERT ... SELECT` chọn các hàng từ kết quả của `SELECT` và chèn chúng vào bảng đích. Vì `SELECT` có thể có `WHERE`, đây là cách biểu diễn **điều kiện để một hàng được chèn**.

Ví dụ: chỉ tạo phiếu 108 cho khách 30 **nếu khách đó tồn tại và phiếu 108 chưa tồn tại**:

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
SELECT
    108, c.customer_id, 'Kiểm tra đơn hàng', 'open', 1,
    NULL, TIMESTAMP '2026-12-13 09:35:00',
    TIMESTAMP '2026-12-13 09:35:00', NULL
FROM customers AS c
WHERE c.customer_id = 30
  AND NOT EXISTS (
      SELECT 1
      FROM tickets AS t
      WHERE t.ticket_id = 108
  );
```

Trên dữ liệu ban đầu, `customers` có khách 30 và chưa có phiếu 108, nên `SELECT` trả **một hàng** để chèn. Nếu không có khách 30 hoặc đã có phiếu 108, `SELECT` không trả hàng phù hợp, vì vậy không có hàng được thêm.

**Cảnh báo truy cập đồng thời:** `NOT EXISTS` chỉ kiểm tra theo dữ liệu mà câu truy vấn nhìn thấy. Hai giao dịch đồng thời có thể cùng thấy “chưa có 108” và cùng thử chèn; **khóa chính** mới là rào chắn cuối cùng ngăn lưu trùng ID, khiến một giao dịch có thể gặp lỗi. Nếu mục tiêu là xử lý yêu cầu tạo lặp một cách an toàn, cần chiến lược xử lý xung đột phù hợp DBMS và nghiệp vụ, không chỉ phụ thuộc vào `NOT EXISTS`.

### 3.4. INSERT không có nghĩa là UPDATE khi đã có khóa

Chạy:

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (10, 'Lan mới');
```

trên dữ liệu mẫu sẽ **vi phạm khóa chính**, không tự cập nhật tên của khách 10. Để sửa bản ghi hiện hữu phải dùng `UPDATE`, hoặc một cơ chế **upsert** có quy tắc rõ ràng (phần 12).

### 3.5. Những lỗi INSERT cần nhận diện

| Tình huống | Kết quả mong đợi từ ràng buộc |
| --- | --- |
| Chèn `ticket_id = 101` lần nữa | Vi phạm `PRIMARY KEY`. |
| Chèn `customer_id = 999` không tồn tại | Vi phạm `FOREIGN KEY`. |
| Chèn `subject = NULL` | Vi phạm `NOT NULL`. |
| Chèn `priority = 5` | Vi phạm `CHECK(priority BETWEEN 1 AND 3)`. |
| Chèn `status = 'resolved'` nhưng `resolved_at = NULL` | Vi phạm `CHECK` liên kết trạng thái–thời điểm. |
| Bỏ qua `version` | Dùng `DEFAULT 1`. |

Các ràng buộc hoạt động ở cấp DBMS, nhưng **không thay thế** việc kiểm tra quyền người dùng, chính sách chống gửi lặp từ ứng dụng và tính đúng nghiệp vụ của các giá trị được phép.

## 4. UPDATE: thay đổi hàng có điều kiện

Cú pháp nền tảng:

```sql
UPDATE table_name
SET column_1 = expression_1,
    column_2 = expression_2
WHERE condition;
```

`UPDATE` áp dụng cho **mọi hàng thỏa điều kiện `WHERE`**, không mặc định chỉ một hàng. Mỗi biểu thức ở `SET` xác định giá trị mới của cột; có thể dùng giá trị hiện tại, toán tử, hàm và biểu thức điều kiện tùy DBMS.

### 4.1. Sửa đúng một phiếu theo khóa chính

Yêu cầu: phân công phiếu 101 (đang mở và chưa được phân công) cho nhân viên 7:

```sql
UPDATE tickets
SET assigned_agent_id = 7,
    status = 'in_progress',
    updated_at = TIMESTAMP '2026-12-13 10:00:00',
    version = version + 1
WHERE ticket_id = 101
  AND status = 'open'
  AND assigned_agent_id IS NULL
  AND version = 1;
```

Trên dữ liệu ban đầu:

- `ticket_id = 101` định vị phiếu cụ thể.
- `status = 'open'` ngăn chuyển phiếu đã đóng hoặc đã xử lý sang trạng thái đang xử lý bằng câu lệnh này.
- `assigned_agent_id IS NULL` chỉ phân công khi hiện chưa có người nhận.
- `version = 1` yêu cầu phiên bản dữ liệu vẫn là phiên bản mà người thao tác dự kiến.
- `version = version + 1` tăng phiên bản khi cập nhật thành công.

Kết quả kỳ vọng: **một hàng được cập nhật**; phiếu 101 có `status = 'in_progress'`, `assigned_agent_id = 7`, `version = 2`.

### 4.2. Điều kiện WHERE có thể chọn nhiều hàng

Yêu cầu: tăng mức ưu tiên thêm một bậc cho **mọi phiếu đang mở có ưu tiên dưới 3**:

```sql
UPDATE tickets
SET priority = priority + 1,
    updated_at = TIMESTAMP '2026-12-13 10:10:00',
    version = version + 1
WHERE status = 'open'
  AND priority < 3;
```

Trên dữ liệu ban đầu, **chỉ phiếu 104** có `status = 'open'` và `priority = 2`. Phiếu 101 đã có ưu tiên 3 nên không bị tăng vượt mức cho phép.

Đây là một **cập nhật hàng loạt có chủ đích**. Không phải mọi câu `UPDATE` tác động nhiều hàng đều sai: điều quan trọng là điều kiện có đúng **phạm vi được nghiệp vụ cho phép** không.

### 4.3. Quên WHERE là một nguy cơ lớn

```sql
-- KHÔNG CHẠY TRÊN DỮ LIỆU CẦN GIỮ:
UPDATE tickets
SET status = 'cancelled',
    resolved_at = NULL;
```

Vì không có `WHERE`, câu này **cố tác động mọi hàng**. Nếu có giá trị/ràng buộc khiến thao tác thất bại, DBMS sẽ báo lỗi và xử lý theo cơ chế giao dịch; nếu tất cả cập nhật hợp lệ thì nhiều hàng có thể bị thay đổi ngoài ý định.

Trong DDL mẫu, `status = 'cancelled'` và `resolved_at = NULL` tạo một trạng thái hợp lệ cho mọi hàng, vì vậy câu lệnh nguy hiểm ở trên có thể cập nhật **cả sáu phiếu**.

**Không nên xem thiếu `WHERE` là lỗi cú pháp** — SQL cho phép cập nhật toàn bảng. Đây là lỗi **phạm vi thao tác** khi người viết chỉ định sửa một phần dữ liệu.

### 4.4. Cập nhật đồng thời nhiều cột theo quy tắc nhất quán

Trạng thái `resolved` yêu cầu `resolved_at IS NOT NULL`. Vì vậy, muốn hoàn tất phiếu 102:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 11:00:00',
    updated_at = TIMESTAMP '2026-12-13 11:00:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

Nếu chỉ cập nhật `status = 'resolved'` mà không đặt `resolved_at`, ràng buộc `CHECK` sẽ từ chối trạng thái kết quả không hợp lệ.

Ngược lại, nếu chuyển phiếu đã hoàn tất sang `open` theo chính sách được phép, phải đồng thời đặt `resolved_at = NULL`. Điều kiện về trạng thái chuyển tiếp cần được xác nhận với nghiệp vụ, không suy ra chỉ từ tập mã trạng thái.

### 4.5. UPDATE không bảo đảm một hàng được sửa chỉ vì có ID

Một câu `UPDATE ... WHERE ticket_id = 102 AND version = 1` có thể không sửa hàng nào nếu:

- Không có phiếu 102.
- Phiếu đã có `version = 2` do người khác cập nhật.
- Điều kiện trạng thái không còn đúng.
- Chính sách hoặc cơ chế quyền truy cập làm hàng không thể cập nhật.

Vì vậy ứng dụng phải **kiểm tra số hàng bị ảnh hưởng**; không báo “đã lưu” chỉ dựa trên việc câu lệnh không gây lỗi.

## 5. DELETE: xóa hàng có điều kiện

Cú pháp thông dụng:

```sql
DELETE FROM table_name
WHERE condition;
```

`DELETE` loại bỏ **các hàng thỏa điều kiện** khỏi bảng. Không có `WHERE` đồng nghĩa với việc cố xóa **mọi hàng của bảng**; các ràng buộc, trigger, chính sách phân quyền và giao dịch có thể ảnh hưởng việc câu lệnh hoàn tất.

### 5.1. Xóa theo ID và trạng thái

Ví dụ, phiếu 105 đã có trạng thái `cancelled`. Nếu quy định nghiệp vụ **cho phép xóa vật lý** một phiếu như vậy:

```sql
DELETE FROM tickets
WHERE ticket_id = 105
  AND status = 'cancelled';
```

Trên dữ liệu ban đầu, câu này xóa **một hàng**. Điều kiện trạng thái bảo vệ khỏi tình huống phiếu 105 đã được mở lại hoặc đổi trạng thái trước khi thao tác xóa.

### 5.2. Xóa theo nhiều điều kiện

Ví dụ chính sách kiểm thử cho phép xóa những phiếu **đã hủy và tạo trước 10/12/2026**:

```sql
DELETE FROM tickets
WHERE status = 'cancelled'
  AND created_at < TIMESTAMP '2026-12-10 00:00:00';
```

Trên dữ liệu ban đầu, chỉ phiếu **105** thỏa điều kiện. Trong hệ thống sản xuất, không nên biến đây thành quy tắc lưu trữ mặc định: xóa chứng từ/ticket có thể liên quan yêu cầu kiểm toán, khôi phục, bảo vệ dữ liệu cá nhân và chính sách retention.

### 5.3. DELETE thiếu WHERE

```sql
-- NGUY HIỂM: cố xóa toàn bộ hàng trong tickets.
DELETE FROM tickets;
```

Về ngữ nghĩa, đây là lệnh xóa tất cả hàng, **không phải xóa phiếu mà người dùng đang chọn**. Cần dùng khóa chính thật, không dùng số thứ tự hiển thị trên giao diện.

### 5.4. DELETE và TRUNCATE khác nhau

`DELETE FROM tickets WHERE ...` cho phép lọc từng hàng. `TRUNCATE TABLE tickets` (ở những DBMS hỗ trợ) là thao tác làm rỗng bảng theo cơ chế riêng; nó **không có `WHERE`** và có thể khác `DELETE` về quyền, trigger, logging, khóa, hành vi giao dịch và khóa ngoại.

**Không thay `DELETE` bằng `TRUNCATE` chỉ vì muốn nhanh hơn**, nhất là khi dữ liệu phải được lưu giữ hoặc cần cơ chế kiểm soát theo hàng.

### 5.5. Xóa mềm (*soft delete*) khi cần giữ lịch sử

Nếu không muốn xóa vật lý, ứng dụng có thể thêm cột `deleted_at` hoặc trạng thái nghiệp vụ phù hợp. Ví dụ **sau khi đã bổ sung cột**:

```sql
-- Giả định bảng đã có cột deleted_at TIMESTAMP.
UPDATE tickets
SET deleted_at = TIMESTAMP '2026-12-13 12:00:00',
    updated_at = TIMESTAMP '2026-12-13 12:00:00',
    version = version + 1
WHERE ticket_id = 105
  AND status = 'cancelled'
  AND deleted_at IS NULL;
```

Đây là **một thiết kế bổ sung**, không chạy được trên lược đồ ban đầu nếu chưa thêm `deleted_at`. Xóa mềm không tự bảo đảm an toàn: mọi truy vấn có liên quan phải xác định có bỏ qua hàng đã xóa mềm không, cách xử lý `UNIQUE`, khóa ngoại, thời hạn lưu giữ và quyền truy cập.

## 6. Điều kiện WHERE: cách tránh lọc thiếu hoặc thừa hàng

`WHERE` xác định tập hàng chịu tác động ở `UPDATE`/`DELETE`. Vì thế hiểu điều kiện lọc là kỹ năng **an toàn dữ liệu**, không chỉ là kỹ năng đọc dữ liệu.

### 6.1. AND và OR cần dùng đúng ngoặc

Yêu cầu: tìm các phiếu của khách 20 mà trạng thái là `open` **hoặc** `in_progress`:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id = 20
  AND (status = 'open' OR status = 'in_progress');
```

Trên dữ liệu ban đầu, chỉ trả phiếu **102**.

Viết sai như sau:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id = 20
  AND status = 'open'
   OR status = 'in_progress';
```

Vì `AND` có độ ưu tiên cao hơn `OR`, truy vấn được hiểu là:

```text
(customer_id = 20 AND status = 'open')
OR status = 'in_progress'
```

Do đó nó chọn **102 và 106**: phiếu 106 của khách 30 cũng có `status = 'in_progress'`.

Nếu thay `SELECT` bằng `DELETE` hoặc `UPDATE`, **lỗi ngoặc** có thể sửa/xóa dữ liệu của khách ngoài phạm vi.

### 6.2. NULL không so sánh bằng =

Tìm các phiếu chưa được phân công:

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id IS NULL
ORDER BY ticket_id;
```

Kết quả: **101, 104, 105**.

Sai:

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id = NULL;
```

Vì `col = NULL` cho **UNKNOWN** trong logic SQL, `WHERE` không chọn hàng nào. Phủ định `NOT (assigned_agent_id = 7)` cũng **không chọn** hàng `NULL`; muốn bao gồm chúng phải nêu `OR assigned_agent_id IS NULL` nếu đúng ý nghĩa nghiệp vụ.

**Quy tắc nhớ:** `WHERE` giữ những hàng mà điều kiện đánh giá thành **TRUE**, không giữ FALSE hoặc UNKNOWN.

### 6.3. IN, EXISTS và điều kiện tập hợp

Nếu muốn tìm các phiếu của khách 10 hoặc 30:

```sql
SELECT ticket_id
FROM tickets
WHERE customer_id IN (10, 30)
ORDER BY ticket_id;
```

Kết quả: **101, 103, 104, 106**.

Nếu điều kiện dựa vào một bảng khác, thường có thể dùng `EXISTS`:

```sql
SELECT t.ticket_id
FROM tickets AS t
WHERE EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.customer_id = t.customer_id
      AND c.customer_name = 'Lan'
)
ORDER BY t.ticket_id;
```

Kết quả: **101, 103**. `EXISTS` kiểm tra có hàng phù hợp; tên khách dùng làm **điều kiện tìm kiếm**, không thay thế ID khách trong khóa ngoại.

Khi dùng `NOT IN` với truy vấn con có thể trả `NULL`, cần lưu ý logic ba giá trị; với bài toán loại trừ theo quan hệ, `NOT EXISTS` thường dễ diễn đạt hơn khi điều kiện khớp được xác định đúng.

### 6.4. Không có “hàng thứ ba” ổn định khi chưa có thứ tự

Không nên viết logic ứng dụng kiểu “xóa hàng đang ở STT 3”. Tập kết quả có thể đổi vị trí vì sắp xếp, lọc, phân trang hoặc dữ liệu mới. Thao tác phải dùng **`ticket_id` của hàng đã chọn**.

`ORDER BY` ở một truy vấn `SELECT` giúp hiển thị thứ tự, **không định nghĩa danh tính** cho `UPDATE`/`DELETE`. Cú pháp cập nhật/xóa kèm `ORDER BY`/`LIMIT` nếu có là **đặc thù từng DBMS**, không nên dựa vào để thay thế khóa định danh.

## 7. Quy trình an toàn trước khi UPDATE hoặc DELETE

Một cách làm có thể áp dụng cho các thay đổi dữ liệu quan trọng:

```mermaid
flowchart TD
    A["Xác định yêu cầu và khóa bản ghi"] --> B["Viết WHERE với điều kiện nghiệp vụ"]
    B --> C["SELECT trước: xem ID và số hàng dự kiến"]
    C --> D{"Có đúng phạm vi không?"}
    D -->|Không| B
    D -->|Có| E["BEGIN: bắt đầu giao dịch nếu phù hợp"]
    E --> F["UPDATE hoặc DELETE với cùng điều kiện"]
    F --> G["Kiểm tra RETURNING / row count / ràng buộc"]
    G --> H{"Kết quả đúng?"}
    H -->|Không| I["ROLLBACK và điều tra"]
    H -->|Có| J["COMMIT và kiểm tra sau"]
```

### 7.1. Xem trước chính những hàng sẽ bị tác động

Trước khi xóa phiếu đã hủy trước ngày giới hạn:

```sql
SELECT ticket_id, customer_id, status, created_at
FROM tickets
WHERE status = 'cancelled'
  AND created_at < TIMESTAMP '2026-12-10 00:00:00'
ORDER BY ticket_id;
```

Với dữ liệu ban đầu, kết quả chỉ có **105**. Sau khi xác nhận chính sách cho phép xóa, mới viết `DELETE` với **cùng điều kiện**.

**Giới hạn quan trọng:** `SELECT` kiểm tra trước và `DELETE` chạy sau có thể quan sát **hai trạng thái khác nhau** nếu dữ liệu bị thay đổi đồng thời. Kiểm tra trước giúp phát hiện lỗi phạm vi nhưng không tự đảm bảo tập hàng không đổi. Với thao tác quan trọng, dùng giao dịch, điều kiện trạng thái/phiên bản, mức cô lập hoặc khóa phù hợp theo DBMS.

### 7.2. Kiểm tra trong giao dịch và chủ động ROLLBACK

Ví dụ trên PostgreSQL, muốn **thử** chuyển phiếu 104 sang ưu tiên cao rồi hủy thay đổi:

```sql
BEGIN;

UPDATE tickets
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 13:00:00',
    version = version + 1
WHERE ticket_id = 104
  AND status = 'open'
  AND priority = 2
  AND version = 1
RETURNING ticket_id, status, priority, version;

ROLLBACK;
```

Lệnh `RETURNING` trong PostgreSQL cho thấy hàng vừa được thay đổi trong giao dịch. `ROLLBACK` hủy các thay đổi thuộc giao dịch chưa commit. Nếu muốn thực sự áp dụng, thực hiện **một giao dịch mới** với điều kiện đã kiểm tra, đánh giá số hàng, rồi `COMMIT` theo quy trình kiểm soát.

**Không giả định** rằng cứ gõ `BEGIN ... COMMIT` là mọi lỗi ứng dụng đều tự được xử lý. Ứng dụng phải bắt lỗi, quyết định rollback, tránh mở giao dịch lâu và hiểu mức cô lập/khóa của hệ quản trị.

### 7.3. RETURNING và số hàng bị ảnh hưởng

Trên PostgreSQL:

```sql
UPDATE tickets
SET priority = 3
WHERE ticket_id = 104
  AND status = 'open'
RETURNING ticket_id, priority;
```

Nếu điều kiện thỏa trên dữ liệu khởi đầu, kết quả có **một hàng**:

| ticket_id | priority |
| ---: | ---: |
| 104 | 3 |

Trong ứng dụng, kiểm tra **row count/affected rows** được driver trả về. Một số DBMS/driver có khác biệt giữa số hàng **khớp điều kiện** và số hàng **thực sự đổi giá trị**; phải hiểu cách driver định nghĩa con số đó. Với thao tác trên một ID duy nhất, **0 hàng** cần được xử lý như kết quả nghiệp vụ có thể xảy ra, không tự tuyên bố thành công.

`RETURNING` không được hỗ trợ giống nhau ở mọi DBMS. SQL Server thường dùng `OUTPUT`; các phiên bản/hệ quản trị khác có khả năng và hạn chế khác nhau.

## 8. Khóa và ràng buộc: ngăn trạng thái dữ liệu không hợp lệ

`WHERE` chọn hàng; còn **ràng buộc CSDL** quyết định giá trị sau thay đổi có được chấp nhận hay không.

| Ràng buộc | Ví dụ trong bài | Điều được bảo vệ |
| --- | --- | --- |
| `PRIMARY KEY` | `tickets.ticket_id` | Không có hai phiếu dùng cùng mã và mã không `NULL`. |
| `FOREIGN KEY` | `tickets.customer_id` | Không có phiếu trỏ tới khách không tồn tại. |
| FK tùy chọn | `assigned_agent_id` | Nếu khác `NULL`, phải trỏ đến nhân viên hỗ trợ tồn tại. |
| `NOT NULL` | `subject`, `status` | Không thiếu giá trị ở các cột bắt buộc. |
| `CHECK` | `priority BETWEEN 1 AND 3` | Không nhận giá trị ưu tiên ngoài 1–3. |
| `CHECK` liên cột | `status` và `resolved_at` | Trạng thái hoàn tất phải có thời điểm hoàn tất, các trạng thái khác không có. |
| `DEFAULT` | `version DEFAULT 1` | Cung cấp giá trị mặc định khi được yêu cầu/không truyền cột. |

### 8.1. Khóa ngoại và xóa dữ liệu cha

Ví dụ:

```sql
DELETE FROM customers
WHERE customer_id = 10;
```

Khách 10 vẫn có phiếu 101, 103. Với khóa ngoại `tickets.customer_id REFERENCES customers(customer_id)` **không khai báo `ON DELETE CASCADE`**, DBMS sẽ ngăn thao tác xóa cha nếu nó khiến hàng con còn lại tham chiếu không hợp lệ, theo cơ chế kiểm tra ràng buộc của hệ quản trị.

Nếu thiết kế khai báo `ON DELETE CASCADE`, xóa cha có thể kéo theo xóa hàng con; điều này nguy hiểm nếu phiếu là dữ liệu cần lưu lịch sử. Không chọn cascade chỉ để “cho lệnh xóa chạy được”.

### 8.2. CHECK không thay thế quyền và quy tắc chuyển trạng thái

Ràng buộc trong bảng mẫu bảo đảm `status` thuộc tập mã và `resolved_at` tương thích, nhưng không tự biết:

- Ai được quyền đóng phiếu?
- Có được chuyển thẳng từ `open` sang `resolved` không?
- Có được mở lại phiếu đã giải quyết không?
- Đơn vị nào đang sở hữu quyền thao tác?

Những điều này phải được kiểm soát bằng **điều kiện nghiệp vụ**, quyền truy cập, giao dịch hoặc ràng buộc bổ sung phù hợp. Một câu SQL đúng cú pháp và thỏa `CHECK` vẫn có thể sai **quy trình**.

## 9. Truy cập đồng thời: điều kiện phiên bản và cập nhật thất bại hợp lệ

Hai người cùng xem phiếu 102 khi `version = 1`. Người A đóng phiếu trước. Nếu người B tiếp tục cập nhật bằng giá trị đã đọc trước đó mà không kiểm tra phiên bản, thay đổi của A có thể bị ghi đè.

### 9.1. Optimistic concurrency control

Người A chạy:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 14:00:00',
    updated_at = TIMESTAMP '2026-12-13 14:00:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

Nếu thành công, phiếu 102 thành `version = 2`. Người B gửi yêu cầu cập nhật dựa trên phiên bản cũ:

```sql
UPDATE tickets
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 14:01:00',
    version = version + 1
WHERE ticket_id = 102
  AND version = 1;
```

Lần cập nhật thứ hai sẽ ảnh hưởng **0 hàng** vì `version` không còn 1. Ứng dụng phải báo xung đột hoặc tải lại phiên bản mới, không âm thầm ghi đè.

**Tính đúng của kỹ thuật này phụ thuộc vào việc mọi đường cập nhật liên quan đều tuân thủ chính sách tăng/kiểm tra `version`.** Nếu có tác vụ khác cập nhật dữ liệu nhưng quên tăng phiên bản, ứng dụng có thể bỏ sót xung đột.

### 9.2. Điều kiện WHERE được đánh giá khi ghi

Điều kiện `WHERE ticket_id = 102 AND version = 1` không phải chỉ là bước kiểm tra trên giao diện. Nó nằm **trong chính câu lệnh cập nhật**, cho phép DBMS phối hợp việc kiểm tra với cơ chế đồng thời/khóa của nó.

Một quy trình “`SELECT` xem version, sau đó `UPDATE` không kèm version” tạo khoảng hở *check-then-act*. Dùng điều kiện trong `UPDATE` giúp giảm nguy cơ đó.

### 9.3. 0 hàng không chỉ có một nguyên nhân

Khi row count bằng 0, có thể do:

- ID không tồn tại.
- Trạng thái không còn hợp lệ.
- Phiên bản đã đổi.
- Phạm vi tenant hoặc quyền không khớp.

Không nên suy ra chắc chắn “phiếu đã bị xóa” chỉ từ số hàng cập nhật bằng 0. Phần mềm phải xác định cách phản hồi phù hợp mà không vô tình tiết lộ dữ liệu người dùng không có quyền xem.

## 10. Thay đổi nhiều bảng: giao dịch và nhật ký sự kiện

Giả sử hệ thống muốn vừa **đóng phiếu 102**, vừa **ghi một sự kiện vào lịch sử phiếu**. Hai thao tác cần nhất quán: nếu phiếu không được đóng vì xung đột phiên bản, không được ghi một sự kiện “đã đóng” sai.

### 10.1. Thêm bảng lịch sử riêng

```sql
CREATE TABLE ticket_events (
    event_id BIGINT PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES tickets(ticket_id),
    event_type VARCHAR(30) NOT NULL,
    event_at TIMESTAMP NOT NULL
);
```

`ticket_events` là bảng **bổ sung** cho ví dụ này, được tạo sau bảng `tickets`. Các bài tập xóa phiếu từ những phần trước được hiểu độc lập khi chưa có sự kiện tham chiếu; nếu đã có `ticket_events`, cần xem xét FK trước khi xóa vật lý.

### 10.2. Cập nhật có điều kiện và ghi sự kiện cùng giao dịch

Ví dụ cách viết dành cho PostgreSQL sử dụng **CTE có lệnh UPDATE ... RETURNING**:

```sql
BEGIN;

WITH changed AS (
    UPDATE tickets
    SET status = 'resolved',
        resolved_at = TIMESTAMP '2026-12-13 14:30:00',
        updated_at = TIMESTAMP '2026-12-13 14:30:00',
        version = version + 1
    WHERE ticket_id = 102
      AND status = 'in_progress'
      AND version = 1
    RETURNING ticket_id
)
INSERT INTO ticket_events (
    event_id, ticket_id, event_type, event_at
)
SELECT
    9001, ticket_id, 'resolved',
    TIMESTAMP '2026-12-13 14:30:00'
FROM changed
RETURNING event_id, ticket_id, event_type;

COMMIT;
```

**Cách hoạt động:**

1. CTE `changed` chỉ trả `ticket_id` khi cập nhật phiếu thật sự đáp ứng điều kiện.
2. `INSERT ... SELECT FROM changed` chỉ ghi sự kiện khi `changed` có hàng.
3. Hai thao tác nằm trong **cùng một giao dịch**. Nếu một phần thất bại và giao dịch được rollback, các thay đổi chưa commit sẽ được hủy theo cơ chế giao dịch.
4. Trên dữ liệu ban đầu, nếu không có can thiệp khác và ID sự kiện 9001 chưa tồn tại, một phiếu và một sự kiện sẽ được ghi nhận.

**Giới hạn:** câu lệnh trên không tự khiến row count bằng 0 thành lỗi; giao dịch có thể `COMMIT` mà không tạo sự kiện nếu điều kiện không khớp. Ứng dụng cần kiểm tra rằng số hàng thay đổi là **đúng bằng 1**, và chỉ công bố thành công khi điều kiện ấy thỏa.

### 10.3. Giao dịch không thay thế kiểm tra thiết kế

Kể cả khi mọi câu lệnh được commit nguyên tử, chúng vẫn có thể cùng nhau thực hiện một hành động **sai nghiệp vụ** nếu điều kiện chọn sai hoặc người dùng không có quyền. Giao dịch giải quyết một lớp vấn đề về tính nhất quán; nó không tự suy ra ý định người dùng.

Với luồng phức tạp, cần thiết kế thêm idempotency key, chính sách retry, xử lý deadlock, isolation, kiểm tra quyền, lịch sử và chiến lược đối soát. Đây là bước phát triển từ SQL cơ bản sang vận hành hệ thống có đồng thời.

## 11. Thay đổi dữ liệu dựa vào bảng liên quan

Đôi khi điều kiện chọn hàng không nằm hoàn toàn trên bảng đang sửa. Ví dụ “đánh dấu ưu tiên cao những phiếu đang mở của khách Minh”.

### 11.1. Dùng EXISTS: điều kiện tương quan rõ ràng

```sql
UPDATE tickets AS t
SET priority = 3,
    updated_at = TIMESTAMP '2026-12-13 15:00:00',
    version = version + 1
WHERE t.status = 'open'
  AND EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = t.customer_id
        AND c.customer_name = 'Minh'
  );
```

Với dữ liệu ban đầu **không có phiếu đang `open` của Minh** (phiếu 102 là `in_progress`, 105 là `cancelled`), nên câu này cập nhật **0 hàng**.

Đó có thể là kết quả **đúng** của điều kiện. Nếu nghiệp vụ muốn đổi mức ưu tiên của tất cả phiếu **chưa được giải quyết** của Minh, điều kiện trạng thái phải được định nghĩa lại. **Không tự xóa điều kiện khi không thấy hàng cập nhật.**

### 11.2. Không dùng tên làm định danh

Trong ví dụ trên, `customer_name = 'Minh'` chỉ là tiêu chí tìm kiếm. Nếu có hai khách tên Minh, cả hai đều có thể được chọn. Với yêu cầu “khách đã được xác định trên giao diện”, ứng dụng nên truyền **customer_id thật** và phạm vi quyền, chẳng hạn:

```sql
UPDATE tickets
SET priority = 3
WHERE customer_id = 20
  AND status = 'in_progress';
```

Trên dữ liệu ban đầu, câu này chọn phiếu **102**. Khi thiết kế ứng dụng nhiều tenant, còn phải ràng buộc điều kiện phạm vi tenant/đơn vị và phân quyền trong backend, không chỉ tin vào giá trị ID do client gửi.

### 11.3. UPDATE ... FROM và DELETE ... USING: lưu ý tính di động

PostgreSQL hỗ trợ những dạng tiện lợi như:

```sql
-- PostgreSQL: điều kiện bảng liên quan dùng FROM.
UPDATE tickets AS t
SET priority = 3
FROM customers AS c
WHERE c.customer_id = t.customer_id
  AND c.customer_id = 20
  AND t.status = 'in_progress';
```

Với dữ liệu mẫu, phiếu 102 được chọn. Tuy nhiên `UPDATE ... FROM` **không có cú pháp giống nhau ở mọi DBMS**; cần chú ý nếu phép nối tạo **nhiều hàng nguồn** cho một hàng đích thì việc dùng giá trị từ bảng nguồn trong `SET` có thể không xác định hoặc phụ thuộc hệ quản trị. Hãy đảm bảo điều kiện nối phù hợp với khóa và tính duy nhất.

Tương tự, trong PostgreSQL:

```sql
-- PostgreSQL: xóa có điều kiện qua bảng khác.
DELETE FROM tickets AS t
USING customers AS c
WHERE c.customer_id = t.customer_id
  AND c.customer_id = 20
  AND t.status = 'cancelled';
```

Ví dụ này xóa phiếu **105** trên dữ liệu ban đầu. Với các hệ quản trị khác, có thể cần dùng dạng `WHERE EXISTS` hoặc cú pháp nối khi xóa riêng của DBMS.

**Nguyên tắc:** điều kiện có bảng liên quan phải xác định đúng **tập hàng đích**, không vô tình làm rộng phạm vi vì phép nối thiếu điều kiện.

## 12. UPSERT và xử lý yêu cầu gửi lặp

Các thao tác thực tế có thể nhận cùng yêu cầu nhiều lần do retry, mạng lỗi hoặc hai tiến trình cùng gửi. Nếu muốn “chèn nếu chưa có, còn nếu đã có thì cập nhật có chủ đích”, đây là bài toán **upsert**.

### 12.1. Ví dụ PostgreSQL ON CONFLICT

Giả sử chủ sở hữu nghiệp vụ cho phép cập nhật tên khách 20 theo mã khách:

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (20, 'Minh Nguyễn')
ON CONFLICT (customer_id)
DO UPDATE
SET customer_name = EXCLUDED.customer_name;
```

Trên PostgreSQL, `ON CONFLICT (customer_id)` dựa vào ràng buộc duy nhất/khóa chính thích hợp. Nếu ID 20 đã có thì tên được cập nhật; nếu chưa có thì hàng mới được chèn.

**Lưu ý nghiệp vụ:** “đã có ID thì ghi đè mọi giá trị” không tự động là lựa chọn tốt. Có thể cần kiểm tra phiên bản, quyền, nguồn dữ liệu ưu tiên, trạng thái hiện tại hoặc chỉ cập nhật các cột thực sự được phép.

### 12.2. DO NOTHING khác với thành công nghiệp vụ

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (20, 'Một tên gửi lặp')
ON CONFLICT (customer_id) DO NOTHING;
```

Với ID 20 đã tồn tại, câu lệnh không chèn hàng mới. Điều đó **không xác nhận** dữ liệu đã có đúng giống yêu cầu hiện tại; chỉ có nghĩa xung đột khóa được xử lý theo lựa chọn “không làm gì”.

Các DBMS khác có `MERGE`, `INSERT ... ON DUPLICATE KEY UPDATE` hoặc tính năng tương đương với cú pháp/semantics khác. **Không sao chép một câu UPSERT giữa các DBMS mà không kiểm tra cách xử lý đồng thời và xung đột.**

### 12.3. Phân biệt chống trùng bản ghi với chống thực hiện lặp một thao tác

`PRIMARY KEY(ticket_id)` bảo đảm không lưu hai phiếu cùng mã, nhưng **không tự giải quyết** yêu cầu “hai lần gửi cùng một thao tác thanh toán chỉ được ghi nhận một lần”. Nếu mỗi retry tự tạo ID mới, vẫn có thể sinh hai giao dịch nghiệp vụ.

Với tác vụ cần chính xác một hiệu ứng theo yêu cầu, có thể cần **idempotency key duy nhất cho yêu cầu**, giao dịch phù hợp và chính sách phản hồi khi retry. Đây là vấn đề thiết kế dịch vụ, không chỉ là cú pháp `INSERT`.

## 13. Bảo mật và các khác biệt giữa hệ quản trị

### 13.1. Dùng tham số hóa để ngăn SQL injection

Không ghép trực tiếp dữ liệu người dùng vào câu SQL:

```text
-- Mã giả KHÔNG AN TOÀN:
sql = "DELETE FROM tickets WHERE ticket_id = " + user_input
```

Thay vào đó, dùng tham số được driver bind:

```sql
-- Cú pháp :ticket_id là minh họa; placeholder phụ thuộc driver.
DELETE FROM tickets
WHERE ticket_id = :ticket_id
  AND customer_id = :authorized_customer_id
  AND status = 'cancelled';
```

`:ticket_id` và `:authorized_customer_id` là ký hiệu **tham số của ứng dụng**, không phải cú pháp chạy được nguyên xi trên mọi SQL console. `authorized_customer_id` phải đến từ ngữ cảnh **đã xác thực và phân quyền**, không đơn thuần từ dữ liệu client tự khai.

Tham số hóa bảo vệ cách đưa **giá trị** vào SQL; tên bảng/tên cột động cần xử lý riêng theo danh sách cho phép, không được ghép chuỗi tùy ý.

### 13.2. Cấp quyền tối thiểu cho thao tác DML

Không phải tài khoản ứng dụng nào cũng nên có quyền `DELETE` trên mọi bảng. Cân nhắc cấp tối thiểu quyền `SELECT`, `INSERT`, `UPDATE` và `DELETE` cho đúng đối tượng và đúng vai trò. Một số DBMS hỗ trợ chính sách bảo mật theo hàng (*row-level security*), nhưng vẫn cần kiểm tra các tình huống và cấu hình cụ thể.

**Khóa chính không phải quyền truy cập.** Biết `ticket_id = 101` không đồng nghĩa người dùng được phép sửa phiếu 101.

### 13.3. Những điểm SQL khác nhau theo DBMS

| Nhu cầu | Điều cần kiểm tra |
| --- | --- |
| Trả hàng vừa chèn/sửa/xóa | PostgreSQL có `RETURNING`; SQL Server thường dùng `OUTPUT`; DBMS khác có cách hỗ trợ khác. |
| Upsert | `ON CONFLICT`, `MERGE`, `ON DUPLICATE KEY UPDATE` không đồng nhất về cú pháp/hành vi. |
| Cập nhật có bảng nguồn | `UPDATE ... FROM`, `UPDATE ... JOIN`, truy vấn con hoặc `EXISTS` tùy DBMS. |
| Xóa có nối bảng | `DELETE ... USING`, multi-table DELETE hoặc `EXISTS` tùy DBMS. |
| Thời gian và giá trị mặc định | Kiểu `TIMESTAMP`, hàm thời gian hiện tại, múi giờ và `IDENTITY`/sequence khác nhau. |
| Số hàng bị ảnh hưởng | Driver có thể báo hàng khớp hoặc hàng đổi giá trị theo quy tắc riêng. |
| Giao dịch và khóa | Phụ thuộc engine, mức cô lập, chế độ autocommit, trigger và ràng buộc. |

Không cần thuộc lòng mọi phương ngữ ngay lập tức. Hãy nắm chắc **ngữ nghĩa hàng nào được chèn/sửa/xóa** trước, rồi kiểm tra cú pháp phù hợp với hệ quản trị cụ thể.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`UPDATE` không có `WHERE` sẽ sửa một hàng bất kỳ.” | Nó cố cập nhật **mọi hàng** trong bảng. |
| “`DELETE FROM` không có `WHERE` là lỗi cú pháp.” | Đây là cú pháp hợp lệ để xóa toàn bảng, rất nguy hiểm nếu không chủ định. |
| “`INSERT` gặp ID đã có sẽ tự cập nhật.” | Thông thường vi phạm khóa; upsert là lựa chọn riêng có cú pháp/quy tắc. |
| “`WHERE id = 5` chắc chắn cập nhật một hàng.” | Chỉ tối đa một nếu id có ràng buộc duy nhất; có thể **0 hàng** do không tồn tại/điều kiện khác. |
| “Thêm `OR` không cần ngoặc.” | `AND` ưu tiên hơn `OR`; có thể mở rộng phạm vi ngoài ý định. |
| “`col = NULL` tìm hàng thiếu dữ liệu.” | Dùng `col IS NULL`; phép so sánh bằng với `NULL` cho UNKNOWN. |
| “Đã SELECT xem trước thì DELETE chắc chắn xóa đúng cùng các hàng.” | Dữ liệu có thể đổi giữa hai câu lệnh; cần xem đồng thời/giao dịch. |
| “Row count bằng 0 nghĩa là SQL lỗi.” | Có thể câu lệnh hợp lệ nhưng không có hàng nào khớp. |
| “Có FK là xóa cha tự động xóa con.” | Hành vi xóa cha phụ thuộc `ON DELETE` và các ràng buộc khác. |
| “`CASCADE` là cách nhanh để xóa khách và mọi lịch sử.” | Có thể làm mất dữ liệu cần giữ; phải xác định chính sách vòng đời. |
| “Dùng transaction thì không thể sửa sai dữ liệu.” | Giao dịch bảo vệ tính nguyên tử, không tự bảo đảm điều kiện nghiệp vụ đúng. |
| “Hai người cùng sửa thì bản cuối là bản đúng.” | Có thể xảy ra lost update; kiểm soát phiên bản hoặc khóa khi cần. |
| “Có ID thì ai cũng có thể thao tác.” | Phải xác thực, phân quyền và giới hạn phạm vi. |
| “Đã có UNIQUE thì mọi retry đều an toàn.” | UNIQUE cấm trùng khóa; chưa tự giải quyết idempotency và hiệu ứng nghiệp vụ lặp. |

## 15. Bài tập vận dụng có lời giải

Các bài tập dưới đây được hiểu trên **dữ liệu ban đầu của phần 2**, trừ khi đề bài nêu rõ điều kiện tiếp diễn. Có thể thực hành trên CSDL thử nghiệm và bọc các câu lệnh thay đổi bằng giao dịch để chủ động `ROLLBACK`.

### Bài 1 — Thêm phiếu hợp lệ

Viết SQL thêm phiếu 109 cho khách 10, trạng thái `open`, ưu tiên 2, chưa phân công, thời điểm tạo/cập nhật `2026-12-13 16:00:00`. Dùng `version` mặc định.

**Đáp án:**

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
VALUES (
    109, 10, 'Hỏi về đơn hàng', 'open', 2,
    NULL, TIMESTAMP '2026-12-13 16:00:00',
    TIMESTAMP '2026-12-13 16:00:00', NULL
);
```

`version` được bỏ qua nên nhận `DEFAULT 1`.

### Bài 2 — INSERT theo điều kiện

Làm thế nào chỉ chèn phiếu 110 nếu khách 30 tồn tại? Không cần xử lý retry trong bài này.

**Đáp án:**

```sql
INSERT INTO tickets (
    ticket_id, customer_id, subject, status, priority,
    assigned_agent_id, created_at, updated_at, resolved_at
)
SELECT
    110, c.customer_id, 'Xác nhận thông tin',
    'open', 1, NULL,
    TIMESTAMP '2026-12-13 16:05:00',
    TIMESTAMP '2026-12-13 16:05:00', NULL
FROM customers AS c
WHERE c.customer_id = 30;
```

Nếu khách 30 không tồn tại, `SELECT` không trả hàng nên không chèn. Nếu phiếu 110 đã tồn tại, vẫn có thể vi phạm PK; cần cơ chế tránh trùng riêng nếu nghiệp vụ đòi hỏi.

### Bài 3 — Điều kiện UPDATE theo khóa

Viết SQL chuyển phiếu 104 từ `open` sang `in_progress`, giao cho nhân viên 8, chỉ nếu chưa được phân công và phiên bản đang là 1.

**Đáp án:**

```sql
UPDATE tickets
SET status = 'in_progress',
    assigned_agent_id = 8,
    updated_at = TIMESTAMP '2026-12-13 16:10:00',
    version = version + 1
WHERE ticket_id = 104
  AND status = 'open'
  AND assigned_agent_id IS NULL
  AND version = 1;
```

Trên dữ liệu ban đầu, dự kiến **một hàng** được sửa.

### Bài 4 — Tìm lỗi AND/OR

Đoạn `WHERE` sau có thể chọn phiếu của khách khác 20 không?

```sql
WHERE customer_id = 20 AND status = 'open'
   OR status = 'in_progress'
```

**Đáp án:** Có. Phiếu 106 thuộc khách 30 nhưng đang `in_progress` vẫn được chọn. Sửa:

```sql
WHERE customer_id = 20
  AND (status = 'open' OR status = 'in_progress')
```

### Bài 5 — Tìm hàng có NULL

Viết truy vấn xem ID những phiếu chưa được phân công.

**Đáp án:**

```sql
SELECT ticket_id
FROM tickets
WHERE assigned_agent_id IS NULL
ORDER BY ticket_id;
```

Kết quả: **101, 104, 105**.

### Bài 6 — Xóa có điều kiện

Chính sách thử nghiệm chỉ cho xóa phiếu `cancelled` có mã 105. Viết câu SQL phù hợp và nêu nguy cơ nếu bỏ `WHERE`.

**Đáp án:**

```sql
DELETE FROM tickets
WHERE ticket_id = 105
  AND status = 'cancelled';
```

Nếu bỏ `WHERE`, câu lệnh cố xóa toàn bộ bảng `tickets`, không phải chỉ phiếu 105.

### Bài 7 — CHECK và cập nhật nhiều cột

Vì sao câu `UPDATE tickets SET status = 'resolved' WHERE ticket_id = 102` không hợp lệ với dữ liệu ban đầu? Hãy sửa.

**Đáp án:** `resolved_at` vẫn `NULL`, vi phạm ràng buộc liên cột. Sửa:

```sql
UPDATE tickets
SET status = 'resolved',
    resolved_at = TIMESTAMP '2026-12-13 16:20:00',
    updated_at = TIMESTAMP '2026-12-13 16:20:00',
    version = version + 1
WHERE ticket_id = 102
  AND status = 'in_progress'
  AND version = 1;
```

### Bài 8 — Row count bằng 0

Một `UPDATE` có `WHERE ticket_id = 999 AND version = 1` và driver báo 0 hàng. Có phải câu SQL sai cú pháp không?

**Đáp án:** Không. Có thể không có phiếu 999 hoặc điều kiện khác không khớp. 0 hàng là một kết quả hợp lệ; ứng dụng cần phân biệt thất bại nghiệp vụ và lỗi thực thi.

### Bài 9 — Xung đột phiên bản

Người A cập nhật phiếu 102 từ version 1 lên 2. Người B vẫn gửi `WHERE ticket_id = 102 AND version = 1`. Điều gì xảy ra?

**Đáp án:** Nếu thay đổi của A đã được ghi nhận và không có thao tác đổi ngược phiên bản bất thường, câu lệnh B ảnh hưởng **0 hàng**. Ứng dụng nên báo xung đột/tải lại bản mới, không bỏ điều kiện phiên bản để ép ghi.

### Bài 10 — Khóa ngoại khi xóa khách

Khách 10 có hai phiếu. Với DDL ban đầu, có thể xóa khách 10 rồi giữ hai phiếu 101 và 103 trỏ tới customer_id 10 không?

**Đáp án:** Không. FK không cho phép hai phiếu còn lại tham chiếu khách đã mất. Cần chính sách xóa/giữ dữ liệu phù hợp; không xóa khách trước rồi bỏ mặc tham chiếu mồ côi.

### Bài 11 — EXISTS với dữ liệu liên quan

Viết SQL lấy ID phiếu thuộc khách có mã 20 bằng một subquery `EXISTS`.

**Đáp án:**

```sql
SELECT t.ticket_id
FROM tickets AS t
WHERE EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.customer_id = t.customer_id
      AND c.customer_id = 20
)
ORDER BY t.ticket_id;
```

Kết quả: **102, 105**.

### Bài 12 — RETURNING và ROLLBACK

Vì sao thử một lệnh `UPDATE ... RETURNING` trong `BEGIN; ... ROLLBACK;` có ích? Nó đã bảo đảm an toàn tuyệt đối chưa?

**Đáp án:** `RETURNING` giúp xem hàng thực tế được cập nhật, `ROLLBACK` cho phép hủy thay đổi chưa commit. Tuy nhiên cần biết cơ chế transaction/trigger của DBMS, kiểm tra quyền, số hàng, dữ liệu đồng thời và quy tắc nghiệp vụ; không thể coi đây là bảo vệ tuyệt đối.

### Bài 13 — Chọn INSERT hay UPDATE

Phiếu 101 đã tồn tại. Muốn sửa `priority` của chính phiếu đó thành 2, dùng `INSERT` hay `UPDATE`?

**Đáp án:** `UPDATE`:

```sql
UPDATE tickets
SET priority = 2,
    updated_at = TIMESTAMP '2026-12-13 16:30:00',
    version = version + 1
WHERE ticket_id = 101
  AND version = 1;
```

`INSERT` cùng `ticket_id` sẽ vi phạm khóa chính nếu không dùng upsert có chủ đích.

### Bài 14 — Thiết kế thao tác an toàn

Một giao diện gửi yêu cầu “xóa hàng số 3 của bảng đang hiển thị” và backend thực hiện `DELETE FROM tickets WHERE ticket_id = 3`. Có gì sai?

**Đáp án:** STT hiển thị không phải `ticket_id`. Backend phải nhận định danh thật của hàng đã chọn, xác minh quyền và điều kiện nghiệp vụ, rồi mới xóa. Vị trí hàng có thể đổi khi lọc, sắp xếp hay phân trang.

### Bài 15 — Cập nhật và ghi sự kiện

Nếu việc hoàn tất phiếu 102 bị từ chối vì `version` không còn 1, có nên vẫn chèn sự kiện lịch sử `'resolved'` không?

**Đáp án:** Không. Sự kiện phải phản ánh đúng một thay đổi thực tế. Có thể dùng giao dịch và câu `INSERT ... SELECT` từ tập hàng được `UPDATE ... RETURNING` trả về theo PostgreSQL, hoặc cơ chế tương đương trong ứng dụng/DBMS. Kiểm tra đúng một hàng trước khi công bố thành công.

## 16. Checklist trước khi triển khai DML vào ứng dụng

- **Phạm vi:** tôi đang chèn, sửa hay xóa **những hàng nào**? Điều kiện `WHERE` đã đúng theo yêu cầu chưa?
- **Định danh:** tôi dùng khóa thật, không dùng STT hiển thị hoặc tên có thể trùng?
- **Bộ lọc:** đã dùng ngoặc cho `AND`/`OR`, `IS NULL` cho giá trị thiếu và xem xét `NOT IN` nếu subquery nullable?
- **Ràng buộc:** các giá trị mới có thỏa PK, FK, `NOT NULL`, `UNIQUE`, `CHECK` và trạng thái nghiệp vụ?
- **Dữ liệu liên quan:** xóa hàng cha có tác động tới hàng con hoặc lịch sử không? Có `CASCADE` ngoài ý muốn không?
- **Bảo mật:** tham số hóa giá trị, xác thực người gọi, áp dụng quyền và phạm vi tenant/đơn vị từ backend?
- **Đồng thời:** có cần điều kiện phiên bản/trạng thái, khóa hoặc mức cô lập giao dịch?
- **Giao dịch:** thao tác có nhiều bảng cần cùng thành công hay cùng thất bại không?
- **Kiểm chứng:** đã `SELECT` xem trước, kiểm tra row count/`RETURNING` và xử lý trường hợp 0 hay nhiều hàng khác dự kiến?
- **Khôi phục và theo dõi:** có chính sách sao lưu, audit, retention, xóa mềm hoặc cơ chế hoàn tác phù hợp với dữ liệu quan trọng?
- **Tính di động:** cú pháp `RETURNING`, `ON CONFLICT`, `UPDATE ... FROM`, `DELETE ... USING` có đúng với DBMS đang dùng?

## Ghi nhớ

**`INSERT` thêm hàng, `UPDATE` sửa những hàng thỏa điều kiện, `DELETE` xóa những hàng thỏa điều kiện.** SQL không tự hiểu “bản ghi đang được người dùng nhìn thấy”: phải chỉ định đúng **khóa và tập điều kiện nghiệp vụ**. `UPDATE` hoặc `DELETE` thiếu `WHERE` có thể tác động toàn bảng; điều kiện có `OR` thiếu ngoặc hoặc so sánh `NULL` sai cũng có thể gây ra kết quả không mong muốn.

**An toàn DML là kết hợp nhiều lớp bảo vệ:** điều kiện `WHERE` chính xác, ràng buộc toàn vẹn ở DBMS, tham số hóa và phân quyền, kiểm tra số hàng bị ảnh hưởng, giao dịch và xử lý truy cập đồng thời. Hãy kiểm tra trước khi ghi, và **chỉ xác nhận thao tác thành công khi kết quả thực sự khớp yêu cầu** — không chỉ vì câu SQL chạy xong mà không báo lỗi.
