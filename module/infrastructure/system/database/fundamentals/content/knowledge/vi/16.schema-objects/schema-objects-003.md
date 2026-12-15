# View: đóng gói truy vấn và giới hạn cập nhật

Một trung tâm hỗ trợ muốn cung cấp cho nhân viên một danh sách **phiếu đang mở** gồm mã phiếu, tên khách, tiêu đề và mức ưu tiên. Nếu mỗi màn hình tự viết câu `SELECT` dài nối nhiều bảng, dễ xảy ra tình trạng màn hình A lọc `status = 'open'` còn màn hình B quên điều kiện ấy. Ta có thể **đặt tên cho một truy vấn** và tái sử dụng nó như một đối tượng trong lược đồ cơ sở dữ liệu: đó là **view** (khung nhìn).

Nhưng có một câu hỏi quan trọng: nếu người dùng nhìn thấy hàng trong view, họ có thể `UPDATE` hoặc `DELETE` hàng ấy không? Nếu sửa trạng thái từ `open` sang `resolved`, liệu hàng có biến mất khỏi view? Và làm sao ngăn một thao tác thêm/sửa làm xuất hiện bản ghi **không thỏa điều kiện của view**?

Bài học thuộc chương **Đối tượng lược đồ** của mô-đun **DATABASE_FUNDAMENTALS**. Người học sẽ kết nối `VIEW` với SQL cơ bản, cấu trúc bảng, khóa và ràng buộc toàn vẹn, thiết kế quyền truy cập, giao dịch, chỉ mục và vận hành dữ liệu. Trọng tâm là **đóng gói logic truy vấn đúng cách và hiểu chính xác giới hạn cập nhật**, không coi view là bản sao dữ liệu hoặc hàng rào bảo mật tự động.

## 1. View là gì, khác bảng ở đâu?

**View thông thường (ordinary view)** là một đối tượng lược đồ lưu **định nghĩa truy vấn**. Khi một câu SQL tham chiếu view, hệ quản trị đánh giá kết quả dựa trên các bảng hoặc view nguồn theo quy tắc của DBMS.

Ví dụ khái niệm:

```text
Bảng customers --------┐
                        ├──> định nghĩa v_ticket_overview
Bảng tickets -----------┘          |
                                   v
                         SELECT * FROM v_ticket_overview
                                   |
                                   v
                         Tập kết quả ở thời điểm truy vấn
```

Các khái niệm cần phân biệt:

| Đối tượng | Chứa gì? | Khi dữ liệu gốc thay đổi |
| --- | --- | --- |
| **Bảng (table)** | Các hàng dữ liệu được quản lý/lưu trữ theo cơ chế DBMS. | Hàng trong chính bảng thay đổi khi có DML hợp lệ. |
| **View thông thường** | Định nghĩa một truy vấn có tên. | Kết quả đọc thường phản ánh dữ liệu nguồn theo snapshot và quy tắc nhất quán của truy vấn mới. |
| **Materialized view** | Kết quả truy vấn được lưu vật lý theo cơ chế riêng. | Thường cần cơ chế làm mới; có thể chưa phản ánh ngay thay đổi nguồn. |
| **Truy vấn/CTE** | Biểu thức truy vấn trong một câu lệnh cụ thể. | Không tự tạo một đối tượng view có tên được tái sử dụng qua các câu lệnh. |

Một **view thông thường không mặc nhiên chứa các hàng độc lập với bảng gốc**. Câu `SELECT` trên view vẫn có thể làm DBMS đọc và xử lý dữ liệu nguồn. Vì vậy:

- `CREATE VIEW` không có nghĩa sao chép tất cả dữ liệu vào một bảng mới.
- Kết quả view **có thể thay đổi** sau khi bảng nguồn được cập nhật.
- Tên view tạo giao diện truy vấn ổn định hơn cho ứng dụng, nhưng không tự ngăn mọi thay đổi lược đồ nguồn.
- View không tự làm truy vấn nhanh hơn; hiệu năng phụ thuộc định nghĩa và kế hoạch thực thi.

> Nguyên tắc đầu tiên: **view là cách tổ chức và công bố một truy vấn**, không phải một bản sao dữ liệu theo mặc định.

## 2. Bộ dữ liệu mẫu cho toàn bài

Ta dùng hai bảng: `customers` lưu khách hàng; `tickets` lưu các phiếu hỗ trợ. Một khách có thể tạo nhiều phiếu, mỗi phiếu thuộc đúng một khách.

Các ví dụ chính viết theo **PostgreSQL**; nhiều ý tưởng áp dụng được cho SQL nói chung, nhưng khả năng cập nhật view, `WITH CHECK OPTION`, phân quyền và cú pháp DDL có thể khác giữa PostgreSQL, MySQL, SQL Server, Oracle và các hệ khác.

### 2.1. Tạo lược đồ

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    customer_segment VARCHAR(20) NOT NULL
        CHECK (customer_segment IN ('retail', 'business'))
);

CREATE TABLE tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    subject VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'open'
        CHECK (status IN
            ('open', 'in_progress', 'resolved', 'cancelled')),
    priority SMALLINT NOT NULL
        CHECK (priority BETWEEN 1 AND 3),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Ràng buộc chính:

1. `customer_id` và `ticket_id` là khóa chính của từng bảng.
2. `tickets.customer_id` là khóa ngoại đến khách hợp lệ.
3. `status` có bốn giá trị được chấp nhận và mặc định là `open` khi không cung cấp giá trị.
4. `priority` chỉ nhận giá trị từ 1 đến 3.
5. `created_at` bắt buộc có giá trị; có thể dùng thời điểm mặc định khi chèn phiếu.

### 2.2. Dữ liệu khởi đầu

```sql
INSERT INTO customers
    (customer_id, customer_name, customer_segment)
VALUES
    (10, 'Lan', 'retail'),
    (20, 'Minh', 'business'),
    (30, 'Huy', 'retail'),
    (40, 'Hoa', 'retail');

INSERT INTO tickets
    (ticket_id, customer_id, subject, status, priority, created_at)
VALUES
    (101, 10, 'Không đăng nhập', 'open', 3,
     '2026-12-10 09:00:00'),
    (102, 20, 'Xuất hóa đơn', 'in_progress', 2,
     '2026-12-10 10:00:00'),
    (103, 10, 'Đổi địa chỉ', 'resolved', 1,
     '2026-12-09 15:00:00'),
    (104, 30, 'Giao hàng chậm', 'open', 2,
     '2026-12-12 08:15:00'),
    (105, 20, 'Hủy yêu cầu', 'cancelled', 1,
     '2026-12-08 13:00:00'),
    (106, 30, 'Chưa nhận hàng', 'open', 3,
     '2026-12-12 10:30:00');
```

| ticket_id | customer_id | status | priority |
| ---: | ---: | --- | ---: |
| 101 | 10 | open | 3 |
| 102 | 20 | in_progress | 2 |
| 103 | 10 | resolved | 1 |
| 104 | 30 | open | 2 |
| 105 | 20 | cancelled | 1 |
| 106 | 30 | open | 3 |

Khách `40 – Hoa` chưa có phiếu nào. Điều này giúp ta kiểm tra các view dùng `LEFT JOIN` và phép đếm.

**Quy ước thực hành:** mỗi ví dụ `UPDATE`, `DELETE` hoặc `INSERT` ở các phần sau được hiểu **độc lập trên dữ liệu khởi đầu**, trừ khi ghi rõ là thực hiện nối tiếp. Nếu chạy tất cả câu lệnh thay đổi theo thứ tự trên cùng CSDL mà không khôi phục dữ liệu, kết quả những truy vấn tiếp theo sẽ khác.

## 3. CREATE VIEW: đóng gói một câu truy vấn

Giả sử ứng dụng thường xuyên cần danh sách phiếu đang mở. Thay vì lặp lại điều kiện lọc:

```sql
SELECT ticket_id, customer_id, subject, status, priority
FROM tickets
WHERE status = 'open';
```

ta định nghĩa view:

```sql
CREATE VIEW v_open_tickets AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM tickets
WHERE status = 'open';
```

Sau đó ứng dụng dùng:

```sql
SELECT ticket_id, subject, priority
FROM v_open_tickets
ORDER BY priority DESC, ticket_id;
```

Kết quả trên dữ liệu khởi đầu:

| ticket_id | subject | priority |
| ---: | --- | ---: |
| 101 | Không đăng nhập | 3 |
| 106 | Chưa nhận hàng | 3 |
| 104 | Giao hàng chậm | 2 |

**Ba việc view đã làm:** đặt một tên cho truy vấn, ẩn bớt các cột không muốn công bố trong view, và tập trung điều kiện `status = 'open'` tại một chỗ để các truy vấn đọc có thể tái sử dụng.

### 3.1. Xem view như quan hệ trong câu SELECT

Một view được dùng ở `FROM` gần giống bảng:

```sql
SELECT
    customer_id,
    COUNT(*) AS open_ticket_count
FROM v_open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

| customer_id | open_ticket_count |
| ---: | ---: |
| 10 | 1 |
| 30 | 2 |

Khách 20 và 40 không xuất hiện vì kết quả view không chứa phiếu `open` của họ. Nếu cần **tất cả khách kể cả số phiếu mở bằng 0**, ta phải bắt đầu từ bảng `customers` rồi `LEFT JOIN` hoặc tạo một view báo cáo khác.

### 3.2. View có thể dựa trên bảng hoặc view khác

```sql
CREATE VIEW v_high_priority_open AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM v_open_tickets
WHERE priority = 3;
```

`v_high_priority_open` dùng view `v_open_tickets` làm đầu vào. Trên dữ liệu khởi đầu, nó cho hai phiếu **101 và 106**.

Việc xếp chồng view giúp tái sử dụng, nhưng nếu tạo quá nhiều tầng phụ thuộc chồng chéo, người duy trì cần lần theo định nghĩa để hiểu điều kiện, quyền và chi phí truy vấn.

### 3.3. Tên view và tên cột là giao diện cho ứng dụng

Định nghĩa:

```sql
CREATE VIEW v_ticket_ids AS
SELECT
    ticket_id AS id,
    subject AS display_title
FROM tickets;
```

Từ đó client có thể đọc:

```sql
SELECT id, display_title
FROM v_ticket_ids
ORDER BY id;
```

Bí danh `AS id` và `AS display_title` là **tên cột trong kết quả view**, không đổi tên cột gốc `tickets.ticket_id` hoặc `tickets.subject`. Sử dụng tên cột rõ nghĩa, ổn định và ghi chú quy tắc thay đổi vì ứng dụng có thể phụ thuộc vào chúng.

## 4. View nhiều bảng: đơn giản hóa phép JOIN

Ứng dụng muốn thấy tên khách bên cạnh phiếu. Nếu lặp lại phép nối ở mọi màn hình, dễ viết sai khóa hoặc quên cột.

```sql
CREATE VIEW v_ticket_overview AS
SELECT
    t.ticket_id,
    t.customer_id,
    c.customer_name,
    c.customer_segment,
    t.subject,
    t.status,
    t.priority,
    t.created_at
FROM tickets AS t
JOIN customers AS c
    ON c.customer_id = t.customer_id;
```

Ví dụ đọc:

```sql
SELECT
    ticket_id,
    customer_name,
    status,
    priority
FROM v_ticket_overview
WHERE customer_id = 10
ORDER BY ticket_id;
```

| ticket_id | customer_name | status | priority |
| ---: | --- | --- | ---: |
| 101 | Lan | open | 3 |
| 103 | Lan | resolved | 1 |

**Lợi ích:** logic ghép theo khóa khách được tập trung, người đọc có giao diện truy vấn gần hơn với ngôn ngữ nghiệp vụ.

**Giới hạn:** `v_ticket_overview` kết hợp hai bảng bằng `JOIN`. Với PostgreSQL, loại view này **không tự động cập nhật được** theo quy tắc view đơn giản; việc đọc được không đồng nghĩa có thể `UPDATE` hay `INSERT` qua view ấy.

### 4.1. View tổng hợp

Muốn thống kê số phiếu của **mọi khách**, kể cả khách chưa có phiếu:

```sql
CREATE VIEW v_customer_ticket_counts AS
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(t.ticket_id) AS ticket_count,
    SUM(
        CASE WHEN t.status = 'open' THEN 1 ELSE 0 END
    ) AS open_ticket_count
FROM customers AS c
LEFT JOIN tickets AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.customer_name;
```

```sql
SELECT customer_id, customer_name,
       ticket_count, open_ticket_count
FROM v_customer_ticket_counts
ORDER BY customer_id;
```

| customer_id | customer_name | ticket_count | open_ticket_count |
| ---: | --- | ---: | ---: |
| 10 | Lan | 2 | 1 |
| 20 | Minh | 2 | 0 |
| 30 | Huy | 2 | 2 |
| 40 | Hoa | 0 | 0 |

Điểm cần chú ý:

- `COUNT(t.ticket_id)` không đếm hàng `NULL` do `LEFT JOIN` tạo ra cho Hoa; `COUNT(*)` trên kết quả join sẽ đếm **1** hàng cho Hoa, dù không có phiếu thực.
- `CASE WHEN ... THEN 1 ELSE 0 END` trả 0 với hàng không có phiếu, nên `SUM` cho Hoa bằng 0.
- View chứa `GROUP BY` và các hàm tổng hợp thường **không tự động cho phép cập nhật qua view**.
- Thay đổi trạng thái của một phiếu có thể làm số liệu của view **thay đổi khi truy vấn lại**.

### 4.2. View khác báo cáo lưu sẵn

Truy vấn vào `v_customer_ticket_counts` thông thường khiến DBMS phải tính số lượng từ các hàng nguồn mà nó nhìn thấy. Nếu số liệu được dùng rất thường xuyên trên dữ liệu lớn, có thể cân nhắc chỉ mục, tối ưu truy vấn, materialized view hoặc bảng tổng hợp có cơ chế đồng bộ.

Không nên kết luận “đã đóng gói vào view nên báo cáo chắc chắn chạy nhanh”.

## 5. Giới hạn cập nhật: view nào có thể sửa được?

SQL cho phép một số thao tác DML **qua view**. Khi hợp lệ, một `INSERT`, `UPDATE` hoặc `DELETE` trên view thông thường có thể được DBMS chuyển thành thay đổi ở **bảng nguồn**, không phải thay đổi một bản sao dữ liệu riêng.

Nhưng **không phải view nào cũng tự cập nhật được**. Các điều kiện cụ thể là **theo DBMS**.

### 5.1. Một số điều kiện chính của PostgreSQL

Trong PostgreSQL, một view **tự động cập nhật được (automatically updatable)** khi định nghĩa đủ đơn giản, điển hình:

- `FROM` tham chiếu **đúng một** bảng hoặc một view khác tự động cập nhật được.
- Không có `WITH` ở mức truy vấn view, `DISTINCT`, `GROUP BY`, `HAVING`, `LIMIT`, `OFFSET`, hoặc các phép hợp/giao/trừ tập ở mức truy vấn.
- Danh sách `SELECT` không dùng hàm tổng hợp, hàm cửa sổ hay hàm trả tập (set-returning function) trong phạm vi quy tắc liên quan.
- Một **cột đầu ra** chỉ cập nhật được theo cách tự động khi nó tham chiếu **đơn giản đến một cột gốc cập nhật được**, không phải biểu thức tính toán.

View đơn giản này là một ứng viên:

```sql
CREATE VIEW v_open_tickets AS
SELECT ticket_id, customer_id, subject,
       status, priority, created_at
FROM tickets
WHERE status = 'open';
```

Định nghĩa đã được tạo ở phần 3; đoạn trên chỉ **nhắc lại**, không chạy `CREATE VIEW` lần hai trên cùng tên.

Ví dụ khác:

```sql
CREATE VIEW v_subject_uppercase AS
SELECT
    ticket_id,
    subject,
    UPPER(subject) AS subject_uppercase
FROM tickets;
```

Trong PostgreSQL, `subject_uppercase` là **cột tính từ biểu thức**, không được tự động cập nhật như một cột nguồn:

```sql
-- Không hợp lệ khi chỉ dựa vào cơ chế cập nhật tự động:
UPDATE v_subject_uppercase
SET subject_uppercase = 'TEN MOI'
WHERE ticket_id = 101;
```

Ngược lại, `subject` là cột được tham chiếu trực tiếp từ bảng `tickets`, nên về nguyên tắc có thể được sửa qua view này nếu quyền và ràng buộc cho phép.

### 5.2. Những kiểu view thường chỉ dùng để đọc

| Kiểu view | Ví dụ | Tình trạng theo quy tắc tự động thông thường của PostgreSQL |
| --- | --- | --- |
| Một bảng và lọc bằng `WHERE` | `v_open_tickets` | **Có thể tự động cập nhật được**. |
| Một bảng, cột lấy trực tiếp và cột tính toán | `v_subject_uppercase` | Chỉ những cột nguồn phù hợp được cập nhật tự động. |
| Nối hai bảng bằng `JOIN` | `v_ticket_overview` | **Không tự động cập nhật** theo quy tắc view đơn giản. |
| `GROUP BY` và `COUNT` | `v_customer_ticket_counts` | **Không tự động cập nhật**. |
| `DISTINCT` | View loại bản ghi trùng | **Không tự động cập nhật**. |
| `UNION` | View gộp tập từ nhiều nguồn | **Không tự động cập nhật**. |
| `ROW_NUMBER()` | View có hàm cửa sổ trong `SELECT` | **Không tự động cập nhật** theo quy tắc này. |

Những giới hạn không phải “chân lý cho mọi sản phẩm”. Một số DBMS cho sửa một phần của view nối theo điều kiện riêng; PostgreSQL có thể dùng **`INSTEAD OF` trigger hoặc quy tắc đặc biệt** để tự định nghĩa thao tác thay thế đối với view không tự động cập nhật. Các cơ chế ấy cần được thiết kế và kiểm thử riêng.

### 5.3. Không thể tự suy ra cách UPDATE một giá trị tổng hợp

Ví dụ:

```text
customer_id = 30
ticket_count = 2
```

Nếu người dùng muốn sửa `ticket_count = 3`, DBMS không thể tự xác định phải:

- Chèn thêm phiếu nào?
- Cho khách nào, tiêu đề gì, trạng thái nào?
- Có cần tạo sự kiện lịch sử hoặc xác thực quyền không?

Đó là một lý do tự nhiên khiến view có `COUNT` không tự động hỗ trợ cập nhật: **kết quả tổng hợp không chứa đủ thông tin để diễn dịch thao tác ghi một cách duy nhất**.

## 6. UPDATE qua view lọc: hàng có thể biến mất khỏi view

Trước tiên xét `v_open_tickets` **không có `WITH CHECK OPTION`**.

```sql
SELECT ticket_id, status
FROM v_open_tickets
WHERE ticket_id = 101;
```

Trên dữ liệu ban đầu, kết quả là:

| ticket_id | status |
| ---: | --- |
| 101 | open |

Bây giờ cập nhật qua view:

```sql
UPDATE v_open_tickets
SET status = 'in_progress'
WHERE ticket_id = 101;
```

Nếu quyền và các ràng buộc cho phép, PostgreSQL có thể thực hiện cập nhật này ở bảng nguồn `tickets`.

Sau đó:

```sql
SELECT ticket_id, status
FROM tickets
WHERE ticket_id = 101;
```

trả:

| ticket_id | status |
| ---: | --- |
| 101 | in_progress |

Nhưng:

```sql
SELECT ticket_id, status
FROM v_open_tickets
WHERE ticket_id = 101;
```

trả **0 hàng**, vì điều kiện của view yêu cầu `status = 'open'`.

### 6.1. Tại sao hiện tượng này không phải lỗi?

View là **truy vấn lọc dữ liệu**, không phải “bảng giữ thành viên cố định”. Sau `UPDATE`, hàng nguồn vẫn tồn tại nhưng **không còn thỏa điều kiện để xuất hiện trong view**.

Điều này có thể **đúng ý định**: người xử lý chuyển phiếu từ `open` sang `in_progress` nên nó biến mất khỏi danh sách phiếu đang mở.

Nhưng cũng có tình huống ứng dụng muốn bảo đảm rằng **không ai chèn hoặc cập nhật qua view để tạo hàng nằm ngoài điều kiện view**. Khi đó cần cân nhắc `WITH CHECK OPTION`.

## 7. WITH CHECK OPTION: giới hạn INSERT và UPDATE qua view

Với view tự động cập nhật được, `WITH CHECK OPTION` là cơ chế yêu cầu những hàng **được chèn hoặc sửa qua view** phải thỏa điều kiện lọc tương ứng sau thao tác.

Định nghĩa một view mới:

```sql
CREATE VIEW v_open_tickets_guarded AS
SELECT
    ticket_id,
    customer_id,
    subject,
    status,
    priority,
    created_at
FROM tickets
WHERE status = 'open'
WITH CHECK OPTION;
```

Trong PostgreSQL, `WITH CHECK OPTION` không ghi rõ loại có hiệu lực như `CASCADED` theo mặc định. Ở đây view chỉ dựa trực tiếp vào một bảng và có một điều kiện lọc nên không có sự khác biệt đáng kể giữa `LOCAL` và `CASCADED`.

### 7.1. UPDATE khiến hàng không còn được hiển thị: bị từ chối

```sql
-- Minh họa thao tác bị từ chối bởi CHECK OPTION:
UPDATE v_open_tickets_guarded
SET status = 'in_progress'
WHERE ticket_id = 101;
```

Hàng sau cập nhật sẽ có `status = 'in_progress'`, không thỏa `status = 'open'` của view. Vì vậy, `WITH CHECK OPTION` **từ chối cập nhật này**; trên dữ liệu ban đầu, phiếu 101 tiếp tục ở trạng thái `open`.

### 7.2. UPDATE vẫn thỏa điều kiện: được phép

```sql
UPDATE v_open_tickets_guarded
SET priority = 2
WHERE ticket_id = 101;
```

Nếu không có ràng buộc/quyền khác cản trở, thao tác này hợp lệ vì `status` vẫn là `open`; nó chỉ thay đổi `priority` từ 3 sang 2.

### 7.3. INSERT qua view với giá trị hợp lệ

```sql
INSERT INTO v_open_tickets_guarded (
    ticket_id, customer_id, subject,
    status, priority, created_at
)
VALUES (
    107, 10, 'Cần hỗ trợ đổi mật khẩu',
    'open', 2, TIMESTAMP '2026-12-13 09:00:00'
);
```

Nếu ID 107 chưa tồn tại, các điều kiện khác đều hợp lệ và quyền cho phép, PostgreSQL sẽ chèn **một hàng vào bảng `tickets`**. Hàng ấy thỏa điều kiện của view, vì `status = 'open'`.

### 7.4. INSERT tạo hàng không phù hợp: bị từ chối

```sql
-- Minh họa thao tác bị từ chối bởi CHECK OPTION:
INSERT INTO v_open_tickets_guarded (
    ticket_id, customer_id, subject,
    status, priority, created_at
)
VALUES (
    108, 10, 'Yêu cầu đã xong',
    'resolved', 2, TIMESTAMP '2026-12-13 09:05:00'
);
```

Trạng thái `resolved` hợp lệ theo `CHECK` của bảng `tickets`, nhưng **không hợp lệ để được chèn qua view chỉ dành cho phiếu mở**.

Đây là hai tầng kiểm tra khác nhau:

- `CHECK(status IN (...))` ở bảng bảo vệ **tập trạng thái hợp lệ nói chung**.
- `WITH CHECK OPTION` ở view bảo vệ **điều kiện thành viên của view khi thao tác thông qua view**.

### 7.5. CHECK OPTION không làm view thành bảng chỉ đọc

`WITH CHECK OPTION` **không cấm toàn bộ DML**. Nó cho phép những thay đổi vẫn thỏa điều kiện và không tự động thay thế cơ chế phân quyền.

Nó cũng **không phải điều kiện bảo vệ thao tác `DELETE`**: xóa hàng đã hiển thị khỏi view có thể xóa hàng tương ứng trong bảng nguồn nếu view cho phép và quyền/ràng buộc chấp nhận.

```sql
-- Cẩn thận: nếu hợp lệ, xóa hàng nguồn ticket_id = 104.
DELETE FROM v_open_tickets_guarded
WHERE ticket_id = 104;
```

Nếu nghiệp vụ không cho phép xóa vật lý phiếu hỗ trợ, cần dùng **phân quyền và quy trình nghiệp vụ** để chặn, thay vì trông cậy vào `CHECK OPTION`.

## 8. LOCAL và CASCADED: kiểm tra điều kiện qua các tầng view

Sự khác biệt giữa `LOCAL` và `CASCADED` rõ hơn khi **một view được xây trên view khác**.

Ta tạo một view cha lọc trạng thái nhưng **không** có `WITH CHECK OPTION`:

```sql
CREATE VIEW v_open_parent AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM tickets
WHERE status = 'open';
```

Rồi tạo hai view con cùng lọc phiếu ưu tiên từ 2 trở lên:

```sql
CREATE VIEW v_priority_local AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM v_open_parent
WHERE priority >= 2
WITH LOCAL CHECK OPTION;

CREATE VIEW v_priority_cascaded AS
SELECT
    ticket_id, customer_id, subject,
    status, priority, created_at
FROM v_open_parent
WHERE priority >= 2
WITH CASCADED CHECK OPTION;
```

### 8.1. Ý nghĩa của LOCAL

Trong PostgreSQL, `WITH LOCAL CHECK OPTION` kiểm tra điều kiện được định nghĩa **trực tiếp trên view hiện tại**, cùng những điều kiện ở view bên dưới **nếu chính chúng cũng có CHECK OPTION**.

Ở đây `v_open_parent` **không có CHECK OPTION**, nên với `v_priority_local`, điều kiện cần giữ do LOCAL trực tiếp quản lý là:

```text
priority >= 2
```

Nếu trên dữ liệu khởi đầu thử:

```sql
-- Ví dụ độc lập trên bản dữ liệu ban đầu:
UPDATE v_priority_local
SET status = 'in_progress'
WHERE ticket_id = 101;
```

Hàng sau sửa vẫn có `priority = 3`, nên thỏa **điều kiện LOCAL của view con**. Điều kiện `status = 'open'` của view cha không có CHECK OPTION, vì vậy cập nhật **có thể được chấp nhận** và hàng 101 sẽ biến mất khỏi cả hai view khi truy vấn lại.

**LOCAL không có nghĩa bỏ qua mọi điều kiện ở mọi view cha:** một view cha có `WITH CHECK OPTION` của chính nó vẫn có thể áp đặt kiểm tra. Cần kiểm tra toàn bộ chuỗi view thực tế.

### 8.2. Ý nghĩa của CASCADED

`WITH CASCADED CHECK OPTION` yêu cầu kiểm tra điều kiện trên view hiện tại **và các view có thể cập nhật nằm bên dưới**, kể cả view bên dưới chưa tự khai báo `CHECK OPTION`, trong phạm vi cơ chế hỗ trợ.

Thử độc lập trên dữ liệu gốc:

```sql
-- Ví dụ độc lập; không chạy sau cập nhật LOCAL ở trên
-- nếu chưa khôi phục trạng thái 101 = 'open'.
UPDATE v_priority_cascaded
SET status = 'in_progress'
WHERE ticket_id = 101;
```

Hàng dự định có `priority = 3` nhưng `status = 'in_progress'`. Nó thỏa điều kiện con `priority >= 2` nhưng **không** thỏa điều kiện cha `status = 'open'`. Do đó thao tác bị **từ chối bởi CASCADED CHECK OPTION**.

### 8.3. Bảng so sánh

| Tình huống trên dữ liệu gốc | `v_priority_local` | `v_priority_cascaded` |
| --- | --- | --- |
| Đổi `priority` từ 3 xuống 2, vẫn `open` | Cho phép theo các điều kiện ví dụ. | Cho phép. |
| Đổi `priority` từ 3 xuống 1 | Từ chối: không còn `priority >= 2`. | Từ chối. |
| Đổi `status` từ `open` sang `in_progress`, giữ `priority = 3` | Có thể cho phép vì cha không có CHECK OPTION. | Từ chối vì vi phạm điều kiện cha. |
| Chèn `status = 'open'`, `priority = 3`, ID mới hợp lệ | Cho phép theo các ràng buộc. | Cho phép. |

**Phạm vi áp dụng:** ví dụ này nói về **các view PostgreSQL tự động cập nhật được**. Với view được xử lý bằng trigger/rule thay thế hoặc các DBMS khác, khả năng và cơ chế áp dụng CHECK OPTION có thể khác; đừng sao chép kết luận này mà bỏ qua nền tảng đang sử dụng.

## 9. Đọc qua view, sửa qua bảng: một lựa chọn thiết kế an toàn

Một mẫu kiến trúc hữu dụng là:

```mermaid
flowchart TD
    A["Ứng dụng đọc dữ liệu"] --> B["View: v_ticket_overview"]
    B --> C["Bảng tickets"]
    B --> D["Bảng customers"]
    E["Ứng dụng muốn sửa phiếu"] --> F["Dịch vụ nghiệp vụ"]
    F --> G["Kiểm tra quyền và trạng thái"]
    G --> H["UPDATE tickets WHERE ticket_id, version, ..."]
    H --> C
```

Trong mô hình này:

1. View đóng gói các phép nối và các cột cần hiển thị.
2. Dịch vụ nghiệp vụ thực hiện `UPDATE`/`DELETE` có điều kiện trên **bảng gốc** hoặc qua một API được kiểm soát.
3. Khóa chính và khóa ngoại bảo vệ định danh/tham chiếu; các ràng buộc nghiệp vụ bổ sung kiểm soát trạng thái, quyền và truy cập đồng thời.
4. Ứng dụng đọc lại view để lấy dữ liệu mới sau khi thay đổi đã được xác nhận.

**Không có yêu cầu bắt buộc phải cập nhật thông qua view.** Đôi khi dùng view **chỉ để đọc** là cách dễ kiểm soát hơn, nhất là view nhiều bảng và báo cáo.

### 9.1. Tại sao row count vẫn quan trọng?

Ví dụ dịch vụ xử lý phiếu 101:

```sql
UPDATE tickets
SET status = 'in_progress'
WHERE ticket_id = 101
  AND status = 'open';
```

Nếu có một hàng khớp, thao tác có thể thay đổi trạng thái đúng phiếu. Nếu không có hàng khớp, kết quả **0 hàng** có thể do phiếu đã chuyển trạng thái hoặc không tồn tại. Dịch vụ cần kiểm tra số hàng bị ảnh hưởng, quyền thao tác và chính sách trả lỗi.

View không giải quyết vấn đề cập nhật đồng thời. Với nghiệp vụ có nhiều người cùng sửa, có thể cần cột `version`, điều kiện so sánh phiên bản, khóa hoặc mức cô lập giao dịch thích hợp.

## 10. View và bảo mật: tiện ích, không phải phép màu

View có thể **chỉ hiển thị một số cột hoặc hàng**, nên thường được dùng để đơn giản hóa giao diện đọc. Tuy nhiên, phải phân biệt giữa:

- **Lọc kết quả**: điều kiện `WHERE` trong view.
- **Quyền đối tượng**: ai có quyền `SELECT`, `INSERT`, `UPDATE` hoặc `DELETE` trên view/bảng.
- **Quyền theo hàng/tenant**: ai được xem/sửa từng bản ghi.
- **Định danh và quyền hành động**: biết mã phiếu không chứng minh được quyền truy cập phiếu.

### 10.1. Chỉ cấp quyền đọc khi thực sự chỉ cần đọc

Ví dụ PostgreSQL, giả sử quản trị viên đã tạo role `support_reader` và cấp các quyền schema cần thiết:

```sql
GRANT SELECT ON v_ticket_overview TO support_reader;
```

Lệnh `GRANT SELECT` chỉ nhằm cấp **quyền đọc** trên view được nêu; nó **không** cấp quyền sửa/xóa thông qua view đó. Tuy nhiên, trước khi tuyên bố một role hoàn toàn chỉ đọc, cần kiểm tra cả **những quyền khác mà role đã nhận trực tiếp hoặc qua role thành viên**, quyền trên bảng gốc và cơ chế quyền của DBMS.

**Không nên cho rằng cứ tạo view rồi `GRANT SELECT` là mọi dữ liệu nhạy cảm đã được bảo vệ.** Một người có quyền đọc bảng nguồn theo đường khác có thể không cần đi qua view.

### 10.2. PostgreSQL: view owner và security_invoker

Trong PostgreSQL, cách kiểm tra quyền đọc bảng phía dưới view theo mặc định thường liên quan đến **chủ sở hữu view**, trừ khi cấu hình view theo cơ chế **`security_invoker`** được hỗ trợ từ PostgreSQL 15.

Ví dụ riêng cho PostgreSQL hỗ trợ tùy chọn đó:

```sql
CREATE VIEW v_open_tickets_invoker
WITH (security_invoker = true) AS
SELECT ticket_id, customer_id, subject,
       status, priority, created_at
FROM tickets
WHERE status = 'open';
```

Với `security_invoker = true`, quyền trên các bảng nguồn và cơ chế bảo mật theo hàng liên quan được đánh giá theo **người gọi** theo quy tắc PostgreSQL; người gọi có thể cần quyền `SELECT` phù hợp trên bảng nguồn, nên view này **không tự thay thế** mô hình phân quyền dựa trên chủ sở hữu view.

Các DBMS và phiên bản khác có mô hình *definer/invoker* khác nhau; không suy ra toàn bộ từ tên của một tùy chọn.

### 10.3. View lọc theo khách không tự tạo ranh giới tenant

Ví dụ một view:

```sql
CREATE VIEW v_customer_10_tickets AS
SELECT ticket_id, customer_id, subject, status
FROM tickets
WHERE customer_id = 10;
```

View này chỉ trả phiếu khách 10 **khi được truy vấn qua view**. Nhưng không có gì trong tên view chứng minh ứng dụng đã xác thực người dùng là khách 10. Nếu client vẫn có thể `SELECT` trực tiếp từ `tickets` hoặc dùng một view khác rộng hơn, cơ chế lọc này có thể không đủ bảo vệ.

Với hệ nhiều tenant, cần một chính sách **được cưỡng chế ở tầng phù hợp**, có thể kết hợp phân quyền database, row-level security, phân quyền backend và tham số hóa. Nếu dùng view cập nhật được để hạn chế DML theo hàng, còn phải cân nhắc `WITH CHECK OPTION` hoặc cơ chế tương đương, nhưng **CHECK OPTION không phải hệ thống xác thực hay phân quyền**.

### 10.4. Security barrier không đồng nghĩa với an toàn tuyệt đối

PostgreSQL có tùy chọn nâng cao `security_barrier` cho view, ảnh hưởng một số phép biến đổi/tối ưu điều kiện khi dùng view làm ranh giới bảo mật. Tùy chọn này có tác dụng cụ thể và có thể đánh đổi hiệu năng.

Không nên coi `security_barrier`, `security_invoker` hoặc một điều kiện `WHERE` đơn lẻ là biện pháp thay thế việc thiết kế và kiểm tra phân quyền toàn hệ thống.

## 11. View, chỉ mục và materialized view

### 11.1. View thông thường không có “chỉ mục riêng” theo cách bảng có

`v_open_tickets` là định nghĩa truy vấn. Với PostgreSQL, không thể mặc nhiên tạo một chỉ mục B-tree trực tiếp trên view thông thường như tạo trên bảng dữ liệu vật lý.

Thay vào đó, cần đánh giá chỉ mục trên các bảng nguồn, ví dụ:

```sql
CREATE INDEX idx_tickets_status_priority_id
ON tickets(status, priority DESC, ticket_id);
```

Chỉ mục này có thể hữu ích cho một số truy vấn lọc `status` và sắp `priority DESC, ticket_id`. Nó cũng có chi phí về dung lượng và thao tác ghi; với bảng nhỏ hoặc truy vấn khác, DBMS có thể chọn cách thực thi khác.

**Không khẳng định rằng `CREATE VIEW` tự sinh chỉ mục phù hợp hoặc tự lưu một kết quả đã sắp.** Để kiểm tra hiệu năng, dùng công cụ xem kế hoạch thực thi như `EXPLAIN` của DBMS.

### 11.2. View thông thường không cam kết thứ tự hàng

```sql
SELECT ticket_id, priority
FROM v_open_tickets;
```

Không có `ORDER BY` ở truy vấn ngoài cùng, thứ tự trả hàng **không được bảo đảm**. Dù định nghĩa view có thể chứa một cách sắp xếp được hệ quản trị cho phép, ứng dụng vẫn nên nêu `ORDER BY` trong truy vấn tiêu thụ nếu cần một hợp đồng thứ tự rõ ràng.

Đây là cùng nguyên tắc với `SELECT` trên bảng: **mã định danh không phải vị trí hiển thị**.

### 11.3. Materialized view lưu kết quả

Ví dụ PostgreSQL:

```sql
CREATE MATERIALIZED VIEW mv_ticket_counts AS
SELECT status, COUNT(*) AS ticket_count
FROM tickets
GROUP BY status;
```

Lệnh này tạo một đối tượng lưu kết quả tổng hợp. Khi bảng `tickets` thay đổi, số đếm trong materialized view **không tự động được cập nhật tức thì** chỉ vì đã chèn/sửa/xóa bảng nguồn.

Để làm mới trên PostgreSQL:

```sql
REFRESH MATERIALIZED VIEW mv_ticket_counts;
```

Sau khi làm mới thành công, kết quả phản ánh một lần tính lại theo cơ chế nhất quán/khóa của DBMS. Giữa các lần làm mới, dữ liệu có thể **cũ**.

### 11.4. Đối chiếu ba lựa chọn

| Lựa chọn | Điểm mạnh | Giới hạn cần quản lý |
| --- | --- | --- |
| View thông thường | Tái sử dụng truy vấn, luôn tham chiếu nguồn hiện tại theo thời điểm đọc. | Truy vấn có thể tốn chi phí mỗi lần đọc; khả năng cập nhật hạn chế. |
| Materialized view | Đọc nhanh hơn trong một số báo cáo vì kết quả được lưu. | Cần làm mới và chấp nhận độ trễ; thêm dung lượng và quy trình bảo trì. |
| Bảng tổng hợp do ứng dụng/ETL quản lý | Kiểm soát cấu trúc, lịch làm mới và dữ liệu phục vụ phân tích. | Phải giữ đồng bộ, kiểm toán và xử lý lỗi pipeline. |

Trong PostgreSQL, `REFRESH MATERIALIZED VIEW CONCURRENTLY` có thêm điều kiện tiên quyết, bao gồm một **chỉ mục duy nhất phù hợp** trên materialized view và yêu cầu đối tượng đã được nạp dữ liệu; không thể chỉ thêm từ khóa `CONCURRENTLY` vào mọi lệnh làm mới.

Đừng nhầm các khả năng này với “indexed view” của một số DBMS khác, nơi cú pháp và giới hạn vận hành khác đáng kể.

## 12. Thay đổi định nghĩa view và quản lý phụ thuộc

Ứng dụng có thể phụ thuộc vào tên cột và loại dữ liệu của view. Vì vậy, thay đổi view cũng là **thay đổi giao diện lược đồ**.

### 12.1. CREATE OR REPLACE VIEW

Ví dụ PostgreSQL, muốn thêm cột `is_urgent` ở cuối một view:

```sql
CREATE OR REPLACE VIEW v_ticket_overview AS
SELECT
    t.ticket_id,
    t.customer_id,
    c.customer_name,
    c.customer_segment,
    t.subject,
    t.status,
    t.priority,
    t.created_at,
    (t.priority = 3) AS is_urgent
FROM tickets AS t
JOIN customers AS c
    ON c.customer_id = t.customer_id;
```

Với PostgreSQL, `CREATE OR REPLACE VIEW` có các hạn chế: những cột hiện có của view phải tiếp tục giữ **cùng tên, thứ tự và kiểu dữ liệu**; có thể thêm các cột mới ở cuối trong phạm vi hỗ trợ.

Không nên tùy tiện đổi tên/xóa cột đang được ứng dụng sử dụng hoặc thay thứ tự, kiểu dữ liệu mà không có kế hoạch migration và kiểm tra các phụ thuộc.

### 12.2. View phụ thuộc bảng và view khác

Ví dụ chuỗi phụ thuộc:

```mermaid
flowchart LR
    A["tickets"] --> B["v_open_tickets"]
    B --> C["v_high_priority_open"]
    A --> D["v_ticket_overview"]
    E["customers"] --> D
    A --> F["v_customer_ticket_counts"]
    E --> F
```

Khi một cột nguồn thay đổi kiểu dữ liệu, bị đổi tên hoặc bị xóa, các view phụ thuộc có thể cần sửa. DBMS thường theo dõi một số quan hệ phụ thuộc giữa các đối tượng lược đồ và có thể chặn thao tác làm hỏng định nghĩa khác.

Một số thao tác `DROP ... CASCADE` cho phép loại bỏ đối tượng phụ thuộc, nhưng **đây là thao tác có rủi ro mất đối tượng lược đồ**; không dùng để “sửa nhanh lỗi phụ thuộc” trên môi trường thật mà chưa đánh giá phạm vi.

### 12.3. DROP VIEW

```sql
-- Chỉ dùng khi đã xác nhận không còn cần đối tượng này.
DROP VIEW v_ticket_ids;
```

Lệnh trên xóa **định nghĩa view** `v_ticket_ids`, không trực tiếp xóa các hàng của bảng `tickets`. Nhưng một ứng dụng hoặc một view khác đang tham chiếu nó có thể bị ảnh hưởng; cần kiểm tra phụ thuộc và quyền trước khi thay đổi.

### 12.4. Không dùng SELECT * trong hợp đồng lâu dài một cách tùy tiện

`CREATE VIEW v_all_tickets AS SELECT * FROM tickets` có thể tiện khi học, nhưng trong hệ thống lớn nên cân nhắc nêu **danh sách cột rõ ràng**. Nó giúp người duy trì biết cột nào thực sự được công bố và giảm phụ thuộc ngoài ý muốn khi bảng nguồn thay đổi.

Việc mở rộng `*` ở thời điểm định nghĩa hay cách view phản ứng với cột nguồn mới khác nhau theo DBMS; đừng giả định view sẽ tự cập nhật hợp đồng cột như mong muốn.

## 13. View so với CTE, subquery, function và API

Một yêu cầu có thể được giải bằng nhiều cách. Không có lựa chọn tối ưu cho tất cả tình huống.

### 13.1. CTE cho logic chỉ dùng trong một câu lệnh

```sql
WITH open_tickets AS (
    SELECT ticket_id, customer_id, priority
    FROM tickets
    WHERE status = 'open'
)
SELECT customer_id, COUNT(*) AS open_count
FROM open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

CTE `open_tickets` là biểu thức **trong phạm vi câu truy vấn**. Nó không tạo một view có tên có thể gọi ở câu SQL khác.

### 13.2. View cho giao diện đọc được dùng nhiều lần

```sql
SELECT customer_id, COUNT(*) AS open_count
FROM v_open_tickets
GROUP BY customer_id
ORDER BY customer_id;
```

Nếu nhiều báo cáo và ứng dụng cùng dùng cách định nghĩa “phiếu đang mở”, view có thể là điểm chung để tránh lặp biểu thức.

### 13.3. Function hoặc API cho thao tác có logic ghi phức tạp

Khi nghiệp vụ “đóng phiếu” yêu cầu:

- Kiểm tra quyền xử lý của nhân viên.
- Kiểm tra trạng thái và phiên bản hiện tại.
- Cập nhật phiếu.
- Ghi sự kiện lịch sử trong cùng giao dịch.
- Trả kết quả chi tiết về thành công/xung đột.

thì một hàm/stored procedure được thiết kế cẩn thận hoặc dịch vụ API có thể rõ ràng hơn so với việc cung cấp quyền `UPDATE` trực tiếp qua view.

View giúp **đọc dữ liệu theo một hình dạng mong muốn**; nó không tự thực hiện toàn bộ quy trình ghi nhiều bước.

## 14. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc lỗi | Cách hiểu đúng |
| --- | --- |
| “View là bảng sao chép dữ liệu.” | View thông thường chủ yếu lưu định nghĩa truy vấn; materialized view mới lưu kết quả theo cơ chế riêng. |
| “Tạo view làm truy vấn chắc chắn nhanh hơn.” | DBMS vẫn phải thực thi logic truy vấn; cần tối ưu nguồn, kế hoạch và chỉ mục. |
| “View có `WHERE` là chỉ đọc.” | View một bảng có điều kiện lọc **có thể tự động cập nhật được** trong PostgreSQL. |
| “Mọi view đều cập nhật được.” | View `JOIN`, `GROUP BY` hoặc `DISTINCT` thường không tự động cập nhật trong PostgreSQL. |
| “Cột tính `UPPER(subject)` có thể UPDATE như cột gốc.” | Cột biểu thức không phải cột nguồn cập nhật tự động. |
| “UPDATE qua view tạo một bản sao mới.” | Cập nhật qua view đơn giản hợp lệ làm thay đổi hàng của **bảng gốc**. |
| “Hàng biến mất khỏi view sau UPDATE tức đã bị xóa.” | Có thể hàng chỉ không còn thỏa `WHERE` của view. |
| “`WITH CHECK OPTION` cấm cả DELETE.” | Nó kiểm tra các hàng được **chèn/cập nhật** theo điều kiện view, không phải cơ chế cấm xóa. |
| “LOCAL luôn bỏ qua mọi điều kiện view cha.” | Điều kiện ở view cha có CHECK OPTION vẫn có thể được kiểm tra; phải hiểu chuỗi view. |
| “CASCADED chỉ kiểm tra view con.” | CASCADED xét điều kiện con và các tầng view bên dưới theo cơ chế hỗ trợ. |
| “SELECT qua view được nghĩa là sửa qua view được.” | Quyền `SELECT` khác `UPDATE`/`DELETE`; view có thể không cập nhật được. |
| “Một view lọc khách là đủ bảo vệ mọi tenant.” | Cần xác thực, phân quyền, chính sách theo hàng và kiểm soát đường truy cập khác. |
| “GRANT trên view tự bảo đảm role không có quyền trên bảng nguồn.” | Cần kiểm tra tất cả quyền thực tế được cấp và mô hình quyền của DBMS. |
| “View bảo đảm kết quả luôn được sắp xếp.” | Truy vấn tiêu thụ nên dùng `ORDER BY` ở ngoài cùng. |
| “Materialized view phản ánh mọi thay đổi ngay.” | Thường cần làm mới; có nguy cơ dữ liệu cũ giữa các lần refresh. |
| “DROP VIEW xóa dữ liệu của bảng nguồn.” | Thông thường nó xóa **đối tượng view**, không trực tiếp xóa hàng bảng nguồn. |
| “CREATE OR REPLACE VIEW cho thay mọi cột tùy ý.” | Có giới hạn về hợp đồng cột và các phụ thuộc, tùy DBMS. |

## 15. Bài tập vận dụng có lời giải

Các bài tập dưới đây dựa trên **dữ liệu ban đầu ở phần 2**, trừ khi đề bài nói rõ khác đi. Khi thực hành lệnh ghi, dùng cơ sở dữ liệu thử nghiệm và cân nhắc giao dịch có khả năng `ROLLBACK`.

### Bài 1 — Tạo view chỉ hiển thị phiếu ưu tiên cao

Viết SQL tạo view `v_urgent_tickets` chứa `ticket_id`, `subject`, `priority` của các phiếu có `priority = 3`.

**Đáp án:**

```sql
CREATE VIEW v_urgent_tickets AS
SELECT ticket_id, subject, priority
FROM tickets
WHERE priority = 3;
```

Trên dữ liệu khởi đầu, view này có **101 và 106**. Điều kiện chỉ dựa trên `priority`, nên các phiếu trạng thái khác vẫn có thể xuất hiện nếu cũng có ưu tiên 3.

### Bài 2 — Đọc từ view thay vì bảng

Viết truy vấn từ `v_open_tickets` lấy ID và mức ưu tiên các phiếu đang mở, ưu tiên cao trước; khi bằng nhau, ID nhỏ trước.

**Đáp án:**

```sql
SELECT ticket_id, priority
FROM v_open_tickets
ORDER BY priority DESC, ticket_id ASC;
```

Kết quả theo ID: **101, 106, 104**.

### Bài 3 — Kết quả thay đổi khi bảng nguồn đổi

Phiếu 104 trong bảng gốc đổi từ `open` sang `resolved`. `v_open_tickets` có còn chứa 104 không?

**Đáp án:** **Không**, sau khi thay đổi nguồn được ghi nhận và truy vấn đọc quan sát trạng thái mới. View có điều kiện `status = 'open'`, không phải danh sách lưu cố định.

### Bài 4 — Phân biệt view và materialized view

Sau một `INSERT` vào bảng `tickets`, một báo cáo dùng view thông thường và một báo cáo dùng materialized view chưa refresh có chắc cùng dữ liệu không?

**Đáp án:** **Không chắc**. View thông thường đọc theo trạng thái nguồn và quy tắc nhất quán của truy vấn; materialized view thường chỉ phản ánh dữ liệu đã được làm mới gần nhất.

### Bài 5 — View JOIN có cập nhật tự động được không?

Tại sao `v_ticket_overview` nối `tickets` với `customers` không tự động cho phép mọi `UPDATE` qua view trong PostgreSQL?

**Đáp án:** View hai bảng không đáp ứng quy tắc **tự động cập nhật view đơn giản** của PostgreSQL. Muốn hỗ trợ cập nhật phải thiết kế đường ghi vào bảng nguồn hoặc cơ chế `INSTEAD OF` trigger/rule thích hợp, kèm kiểm tra quyền và ràng buộc.

### Bài 6 — Cột tính toán

`v_subject_uppercase` trả `subject_uppercase = UPPER(subject)`. Có thể tự động sửa `subject_uppercase` bằng `UPDATE` qua view theo cơ chế thông thường không?

**Đáp án:** **Không.** Đó là cột được tính bằng biểu thức, không phải tham chiếu đơn giản đến một cột nguồn. Nếu cần đổi tiêu đề, cập nhật cột gốc `subject` qua đường ghi hợp lệ.

### Bài 7 — UPDATE qua view lọc không CHECK OPTION

Phiếu 101 ban đầu `open`. Chạy `UPDATE v_open_tickets SET status = 'in_progress' WHERE ticket_id = 101`. Hàng 101 bị xóa khỏi bảng gốc không?

**Đáp án:** **Không.** Nếu thao tác được phép, hàng gốc còn nhưng có trạng thái `in_progress`; nó không còn xuất hiện trong view lọc phiếu `open`.

### Bài 8 — UPDATE qua view có CHECK OPTION

Thay thao tác ở bài 7 bằng cập nhật qua `v_open_tickets_guarded` có `WITH CHECK OPTION`. Điều gì xảy ra?

**Đáp án:** **Bị từ chối**, vì trạng thái `in_progress` sau sửa không thỏa `status = 'open'` của view. Trên dữ liệu gốc, phiếu 101 vẫn ở `open`.

### Bài 9 — INSERT qua view

Hãy cho biết một dòng có `ticket_id = 107`, `status = 'open'`, `priority = 2`, `customer_id = 10` có được chèn qua `v_open_tickets_guarded` không, giả sử tiêu đề/thời điểm hợp lệ và ID chưa có.

**Đáp án:** **Có thể**, nếu quyền và các ràng buộc khác cho phép. Hàng sau chèn thỏa điều kiện view, khóa ngoại khách tồn tại và ưu tiên nằm trong miền hợp lệ.

### Bài 10 — DELETE và CHECK OPTION

Một lập trình viên nói “vì có `WITH CHECK OPTION`, `DELETE FROM v_open_tickets_guarded WHERE ticket_id = 104` không thể xóa phiếu”. Nhận định đúng không?

**Đáp án:** **Sai.** `CHECK OPTION` giới hạn `INSERT`/`UPDATE` qua view theo điều kiện thành viên; nó không phải cơ chế cấm `DELETE`. Nếu view cho phép xóa, quyền đủ và FK/ràng buộc cho phép, hàng nguồn 104 có thể bị xóa.

### Bài 11 — Phân biệt LOCAL và CASCADED

`v_open_parent` lọc `status = 'open'` và **không có CHECK OPTION**. View con lọc `priority >= 2`. Nếu cập nhật `status` của phiếu 101 thành `in_progress` nhưng vẫn giữ `priority = 3`, cách kiểm tra nào từ chối thao tác theo ví dụ?

**Đáp án:** `WITH CASCADED CHECK OPTION` ở view con từ chối, vì điều kiện cha bị vi phạm. `WITH LOCAL CHECK OPTION` chỉ xét điều kiện trực tiếp ở con và những CHECK OPTION đã được khai báo ở tầng dưới, nên trong cấu trúc này có thể chấp nhận cập nhật.

### Bài 12 — Đếm khách chưa có phiếu

Tại sao `v_customer_ticket_counts` dùng `COUNT(t.ticket_id)` sau `LEFT JOIN` thay vì `COUNT(*)`?

**Đáp án:** Vì khách Hoa không có phiếu vẫn tạo một hàng kết quả `LEFT JOIN` với các cột `t` là `NULL`. `COUNT(*)` sẽ đếm hàng ấy thành 1; `COUNT(t.ticket_id)` chỉ đếm ID phiếu có thật, nên Hoa có **0** phiếu.

### Bài 13 — Quyền SELECT và UPDATE

Một role chỉ được cấp `GRANT SELECT ON v_ticket_overview`, nhưng không có quyền sửa qua view. Có thể kết luận role ấy không có bất kỳ quyền ghi nào ở mọi đối tượng khác trong CSDL không?

**Đáp án:** **Không.** Phải kiểm tra những quyền được cấp trực tiếp, qua nhóm/role khác, và các đối tượng khác. Quyền `SELECT` trên một view không chứng minh trạng thái quyền toàn CSDL.

### Bài 14 — View với dữ liệu khách

Một ứng dụng tạo `v_customer_10_tickets` với `WHERE customer_id = 10`. Tại sao không thể dùng riêng định nghĩa view này làm bằng chứng rằng người gọi chắc chắn là khách 10?

**Đáp án:** Vì điều kiện view chỉ giới hạn **hàng trả qua view**. Cần xác thực danh tính người gọi, phân quyền theo khách/tenant, giới hạn đường truy cập dữ liệu khác và kiểm soát DML; tên view không thay thế bất kỳ bước bảo mật nào.

### Bài 15 — Chọn VIEW hay CTE

Một biểu thức lọc `status = 'open'` được dùng bởi mười báo cáo khác nhau. Nên cân nhắc đối tượng nào? Nếu logic chỉ dùng một lần trong một truy vấn phức tạp thì sao?

**Gợi ý đáp án:** Với logic được chia sẻ rộng rãi, **view có tên** giúp tập trung định nghĩa và quản lý giao diện đọc. Với logic chỉ dùng một lần, **CTE** có thể dễ đọc và không làm tăng số đối tượng lược đồ. Phải đánh giá quyền, phụ thuộc và chi phí thực thi.

## 16. Checklist thiết kế một view trong dự án thật

1. **Xác định đối tượng và nghiệp vụ:** view này trả cái gì, cho ai, dùng để đọc hay còn cho ghi?
2. **Chọn tên và danh sách cột rõ ràng:** cột nào thuộc hợp đồng ứng dụng, có cột nhạy cảm không?
3. **Kiểm tra khóa liên kết:** nếu có `JOIN`, dùng khóa đúng; có thể tạo nhiều hàng cho một thực thể không?
4. **Kiểm tra điều kiện lọc và `NULL`:** view có vô tình bỏ hàng cần thiết không? `WHERE` trên kết quả `LEFT JOIN` có làm biến đổi ngữ nghĩa không?
5. **Phân biệt tập hợp và bộ trùng:** có cần `DISTINCT` hay `GROUP BY` không? Việc loại trùng có che giấu lỗi nối không?
6. **Nếu muốn cập nhật:** view có đáp ứng điều kiện cập nhật của DBMS không; cột nào thực sự sửa được?
7. **Nếu có `WHERE` và cho ghi:** có cần `WITH CHECK OPTION`, `LOCAL` hay `CASCADED` không?
8. **Nếu muốn chỉ đọc:** đã cấp quyền tương ứng và kiểm tra các đường sửa bảng nguồn chưa?
9. **Đánh giá bảo mật:** kiểm tra chủ sở hữu, quyền người gọi, RLS, tenant và các view khác có thể truy cập.
10. **Đánh giá hiệu năng:** xác định truy vấn thường dùng, chỉ mục bảng nguồn và kế hoạch thực thi; có cần materialized view không?
11. **Xem xét tính nhất quán:** kết quả view dựa vào thời điểm/snapshot nào; có chấp nhận dữ liệu materialized bị trễ không?
12. **Quản lý thay đổi lược đồ:** view phụ thuộc bảng nào, ai đang dùng tên cột nào, cần migration và kiểm thử gì?
13. **Thử trường hợp biên:** bảng rỗng, khách không có phiếu, phiếu đổi trạng thái, `NULL`, hai role khác quyền, DML bị ràng buộc từ chối.
14. **Có kế hoạch vận hành:** biết ai sở hữu định nghĩa view, theo dõi hiệu năng, thu hồi quyền cũ và cập nhật tài liệu khi logic thay đổi.

## Ghi nhớ

**View thông thường là một truy vấn có tên được lưu trong lược đồ.** Nó giúp tái sử dụng logic `SELECT`, che bớt độ phức tạp của `JOIN` và cung cấp hình dạng dữ liệu phù hợp cho người dùng. **Nó không mặc nhiên lưu các hàng như bảng, không tự bảo đảm hiệu năng hay phân quyền, và không bảo đảm thứ tự trả về nếu truy vấn tiêu thụ thiếu `ORDER BY`.**

**Khả năng cập nhật qua view là có điều kiện.** Trong PostgreSQL, view đơn giản trên một bảng có thể tự động cho phép `INSERT`, `UPDATE`, `DELETE`; view `JOIN`, tổng hợp hay `DISTINCT` thường không tự động cập nhật được. Với view có lọc, `WITH CHECK OPTION` có thể ngăn `INSERT`/`UPDATE` tạo hàng nằm ngoài điều kiện; `LOCAL` và `CASCADED` khác nhau khi view được xếp thành nhiều tầng, nhưng **không dùng CHECK OPTION để thay thế quyền truy cập hoặc kiểm tra nghiệp vụ**.

Khi thiết kế hệ thống, hãy xác định rõ **view dùng để đọc hay ghi**, ràng buộc nào do bảng nguồn bảo vệ, chính sách quyền nào áp dụng và kết quả có cần materialize để tăng tốc không. Một view tốt không chỉ là câu `SELECT` đẹp hơn — nó là **giao diện dữ liệu có ý nghĩa, phạm vi cập nhật và trách nhiệm vận hành được xác định rõ**.
