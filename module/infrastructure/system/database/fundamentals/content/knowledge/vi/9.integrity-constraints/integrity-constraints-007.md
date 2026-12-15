# Hành vi khi cập nhật hoặc xóa: hạn chế, lan truyền và đặt NULL

Một bảng `orders` lưu `customer_id` để chỉ đến khách hàng tương ứng trong bảng `customers`. Điều gì xảy ra nếu khách hàng bị xóa? Cơ sở dữ liệu nên từ chối thao tác, xóa luôn các bản ghi liên quan hay giữ đơn hàng nhưng bỏ liên kết với khách? Nếu mã định danh khách hàng đổi, các tham chiếu có cần đổi theo không?

Những câu hỏi này được giải quyết một phần bằng **hành vi tham chiếu** (*referential actions*) của ràng buộc khóa ngoại (*foreign key — FK*), chủ yếu thông qua hai mệnh đề **`ON DELETE`** và **`ON UPDATE`**. Các lựa chọn phổ biến là **`RESTRICT`**, **`NO ACTION`**, **`CASCADE`**, **`SET NULL`** và **`SET DEFAULT`**. Chúng điều khiển cách DBMS bảo vệ tính toàn vẹn khi **hàng được tham chiếu** bị xóa hoặc khi **giá trị khóa đích** bị thay đổi.

Bài học thuộc chương **Ràng buộc toàn vẹn** của mô-đun **DATABASE_FUNDAMENTALS**. Ngoài việc hiểu khóa và cấu trúc bảng, chủ đề này kết nối trực tiếp với SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và cách quản lý thay đổi dữ liệu. Ví dụ sử dụng **PostgreSQL**; khi áp dụng cho một DBMS khác, cần kiểm tra cú pháp và ngữ nghĩa mà phiên bản đó hỗ trợ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao xóa hoặc cập nhật hàng được tham chiếu có thể vi phạm **toàn vẹn tham chiếu**.
2. So sánh chính xác tác dụng của `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL` và `SET DEFAULT` trên hai loại sự kiện.
3. Phân biệt xóa **hàng cha** với xóa **hàng con**, cập nhật **khóa đích** với sửa các thuộc tính thông thường.
4. Khai báo và thử nghiệm ràng buộc `ON DELETE`/`ON UPDATE` bằng SQL PostgreSQL.
5. Nhận diện yêu cầu `NULL`/`NOT NULL`, giá trị mặc định, khóa ghép, giao dịch và tác động khi có nhiều tầng tham chiếu.
6. Lựa chọn chính sách hợp lý dựa trên vòng đời nghiệp vụ, lưu giữ dữ liệu và chi phí vận hành.

## 2. Vì sao xóa hoặc sửa khóa có thể làm hỏng tham chiếu?

Giả sử bảng `departments` có hai phòng ban; bảng `employees` lưu mã phòng ban mà nhân viên thuộc về:

| departments.department_id (PK) | department_name |
|---:|---|
| 10 | Kinh doanh |
| 20 | Chăm sóc khách hàng |

| employees.employee_id (PK) | full_name | department_id (FK) |
|---:|---|---:|
| 1 | Lan | 20 |
| 2 | Minh | 10 |

`employees.department_id` là **khóa ngoại** tham chiếu `departments.department_id`. Khi FK được thực thi, giá trị phòng ban khác `NULL` trên nhân viên phải tham chiếu tới một phòng ban có thật.

Nếu xóa phòng ban mã `10` mà hàng nhân viên Minh vẫn giữ `department_id = 10`, ta có một **tham chiếu mồ côi** (*orphan reference*). Nếu sửa mã phòng ban `20 → 21` mà nhân viên Lan vẫn giữ `20`, vấn đề tương tự xảy ra.

```mermaid
flowchart LR
    D["departments: id = 10"] -- "được tham chiếu" --> E["employees: department_id = 10"]
    D --> X{"Xóa phòng ban 10?"}
    X --> R["RESTRICT / NO ACTION: từ chối nếu còn tham chiếu"]
    X --> C["CASCADE: xóa nhân viên tham chiếu"]
    X --> N["SET NULL: giữ nhân viên, bỏ mã phòng ban"]
```

Trong sơ đồ trên, ba nhánh là **những lựa chọn cấu hình thay thế nhau**, không phải ba hành động xảy ra đồng thời. FK có thể trỏ tới PK hoặc khóa duy nhất phù hợp theo quy tắc DBMS; các thuật ngữ “bảng cha” và “bảng con” dùng để chỉ **hướng tham chiếu**, không quyết định việc dữ liệu thuộc sở hữu của ai.

### 2.1. Phân biệt nơi phát sinh sự kiện

Giả sử có FK:

```sql
FOREIGN KEY (department_id)
REFERENCES departments(department_id)
ON DELETE SET NULL
ON UPDATE CASCADE
```

Đây là **mảnh khai báo trong CREATE TABLE/ALTER TABLE**, chưa phải một câu SQL độc lập.

- `ON DELETE ...` áp dụng khi **hàng trong `departments` bị DELETE**.
- `ON UPDATE ...` áp dụng khi **giá trị khóa đích `departments.department_id` bị UPDATE**.
- `UPDATE departments SET department_name = ...` không làm đổi khóa được tham chiếu, nên thông thường không kích hoạt hành vi cập nhật FK.
- `DELETE FROM employees ...` chủ động xóa hàng con, không cần “xóa ngược” phòng ban cha theo ràng buộc FK đó.
- `UPDATE employees SET department_id = ...` trực tiếp đổi giá trị FK của hàng con: DBMS kiểm tra nó có trỏ đến khóa đích hợp lệ hay không; **`ON UPDATE` không có nghĩa tự tạo hàng cha bị thiếu**.

Đây là phân biệt quan trọng: hành vi tham chiếu mô tả cách xử lý **thao tác trên phía được tham chiếu**, còn FK vẫn kiểm tra những giá trị do ứng dụng ghi trực tiếp vào phía tham chiếu.

## 3. Bảng so sánh các hành vi tham chiếu

| Lựa chọn | `ON DELETE`: xóa hàng cha | `ON UPDATE`: sửa khóa cha | Khi nào cân nhắc |
|---|---|---|---|
| **`NO ACTION`** | Không tự động sửa hàng con; từ chối nếu ở thời điểm kiểm tra còn tham chiếu vi phạm | Tương tự, không tự sửa FK của hàng con | Mặc định an toàn khi không có lý do tự động thay đổi dữ liệu liên quan |
| **`RESTRICT`** | Ngăn xóa khóa cha đang được tham chiếu | Ngăn đổi khóa cha đang được tham chiếu | Cần bảo vệ mạnh quan hệ và yêu cầu xử lý hàng con trước |
| **`CASCADE`** | Xóa các hàng con tương ứng | Cập nhật FK ở các hàng con theo giá trị khóa mới | Dữ liệu con phụ thuộc vòng đời cha hoặc cần đồng bộ mã khóa |
| **`SET NULL`** | Gán `NULL` cho FK ở các hàng con | Gán `NULL` cho FK ở các hàng con đang tham chiếu | Quan hệ được phép trở thành tùy chọn, vẫn cần giữ hàng con |
| **`SET DEFAULT`** | Gán giá trị mặc định của cột FK | Gán giá trị mặc định của cột FK | Có giá trị thay thế mang ý nghĩa nghiệp vụ rõ ràng và hợp lệ |

Không có lựa chọn “đúng nhất” cho mọi trường hợp. Quyết định cần phản ánh vòng đời dữ liệu, mức độ bắt buộc của quan hệ và chính sách lịch sử. Một sơ đồ có thể dùng **hành vi khác nhau cho UPDATE và DELETE**; ví dụ `ON UPDATE CASCADE ON DELETE RESTRICT`.

### 3.1. `NO ACTION` và `RESTRICT` giống nhau đến mức nào?

Khi kiểm tra FK theo thời điểm thông thường, cả hai đều **ngăn một thay đổi để lại tham chiếu không hợp lệ**. Khác biệt đáng chú ý trong **PostgreSQL**:

- `NO ACTION` là lựa chọn **mặc định** nếu không chỉ định hành vi. Khi FK được khai báo `DEFERRABLE`, kiểm tra vi phạm `NO ACTION` có thể được **hoãn tới cuối giao dịch**.
- `RESTRICT` không cho phép hoãn việc kiểm tra hành động hạn chế đó. Một thay đổi hàng cha còn đang được tham chiếu bị chặn ngay theo quy tắc xử lý của DBMS.

Vì thế, không nên nói “`NO ACTION` là không làm gì và luôn cho phép xóa”. Nó chỉ **không có hành động sửa/xóa hàng con tự động**; DBMS vẫn bảo vệ ràng buộc tham chiếu.

### 3.2. `CASCADE` không phải “cập nhật tất cả cột”

Với `ON UPDATE CASCADE`, chỉ **các giá trị FK liên quan** được cập nhật để theo khóa được tham chiếu. Nếu người dùng sửa tên phòng ban, FK không cần thay đổi. Với `ON DELETE CASCADE`, các **hàng tham chiếu** bị xóa, không chỉ xóa giá trị FK.

Nếu hàng con tiếp tục là hàng cha của một FK khác, thao tác xóa có thể kéo theo **chuỗi hành động lan truyền** nhiều cấp, tùy các constraint còn lại. Hãy đánh giá toàn bộ chuỗi liên hệ trước khi dùng `CASCADE`.

### 3.3. `SET NULL` có giữ lại mọi thông tin không?

`SET NULL` giữ **hàng con** nhưng bỏ liên kết bằng cách đặt FK thành `NULL`. Các cột khác của hàng con vẫn còn, nhưng một số câu truy vấn `INNER JOIN` có thể không còn lấy hàng đó vì nó không khớp hàng cha.

Nếu cột con được khai báo `NOT NULL`, chính sách `SET NULL` không thể hoàn thành thao tác hợp lệ: DBMS sẽ từ chối vì mâu thuẫn ràng buộc. Muốn một quan hệ trở nên tùy chọn, phải thiết kế cột và ngữ nghĩa `NULL` tương ứng.

### 3.4. `SET DEFAULT` cần một đích hợp lệ

Nếu `ON DELETE SET DEFAULT` gán `department_id = 0` cho nhân viên, giá trị `0` cũng phải tương thích với FK, chẳng hạn tồn tại phòng ban mã `0` đại diện cho “Chưa phân công”. Nếu không có hàng đích hợp lệ (và giá trị không phải `NULL` được phép), thao tác vẫn bị từ chối.

Không nên tạo bản ghi giả “Mặc định” khi nghiệp vụ không chấp nhận điều đó. Nếu ý nghĩa thật là “không có phòng ban”, `NULL` và một chính sách xử lý thích hợp có thể rõ ràng hơn.

## 4. Ví dụ PostgreSQL: ba chính sách trong cùng hệ thống

Xét hệ thống quản lý phòng ban, nhân viên, dự án và công việc. Mỗi mối liên hệ có vòng đời riêng:

| Quan hệ | Nhu cầu nghiệp vụ | Chính sách minh họa |
|---|---|---|
| Nhân viên → phòng ban | Giữ nhân viên khi phòng ban giải thể | `ON DELETE SET NULL` |
| Dự án → phòng ban | Không giải thể phòng ban còn dự án đang trực thuộc | `ON DELETE RESTRICT` |
| Công việc → dự án | Công việc ví dụ chỉ tồn tại trong phạm vi dự án | `ON DELETE CASCADE` |
| Nhân viên → phòng ban | Nếu mã phòng ban đổi, liên kết của nhân viên cần đổi theo | `ON UPDATE CASCADE` |

Các lựa chọn trên chỉ nhằm **minh họa**; dự án thật có thể yêu cầu lưu hồ sơ công việc, kể cả sau khi dự án kết thúc. Khi đó, `CASCADE` cho công việc có thể không phù hợp.

### 4.1. Tạo schema thử nghiệm và các bảng

Chạy trong một database học tập trên PostgreSQL mà bạn có quyền tạo schema. Các ví dụ dùng schema riêng `training_fk_actions` để tránh trùng tên với bảng nghiệp vụ. Không thực hiện script trên cơ sở dữ liệu sản xuất.

```sql
CREATE SCHEMA training_fk_actions;

CREATE TABLE training_fk_actions.departments (
    department_id BIGINT PRIMARY KEY,
    department_name TEXT NOT NULL UNIQUE
);

CREATE TABLE training_fk_actions.employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department_id BIGINT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES training_fk_actions.departments (department_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

CREATE TABLE training_fk_actions.projects (
    project_id BIGINT PRIMARY KEY,
    project_name TEXT NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_project_department
        FOREIGN KEY (department_id)
        REFERENCES training_fk_actions.departments (department_id)
        ON DELETE RESTRICT
        ON UPDATE RESTRICT
);

CREATE TABLE training_fk_actions.project_tasks (
    task_id BIGINT PRIMARY KEY,
    project_id BIGINT NOT NULL,
    task_title TEXT NOT NULL,
    CONSTRAINT fk_task_project
        FOREIGN KEY (project_id)
        REFERENCES training_fk_actions.projects (project_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);
```

Sơ đồ các quan hệ:

```mermaid
erDiagram
    DEPARTMENTS o|--o{ EMPLOYEES : "SET NULL khi xóa"
    DEPARTMENTS ||--o{ PROJECTS : "RESTRICT khi xóa"
    PROJECTS ||--o{ PROJECT_TASKS : "CASCADE khi xóa"
    DEPARTMENTS {
        bigint department_id PK
        text department_name
    }
    EMPLOYEES {
        bigint employee_id PK
        bigint department_id FK
    }
    PROJECTS {
        bigint project_id PK
        bigint department_id FK
    }
    PROJECT_TASKS {
        bigint task_id PK
        bigint project_id FK
    }
```

Ký hiệu mô hình biểu diễn các khóa và số lượng bản ghi; **chính câu DDL mới quy định hành vi UPDATE/DELETE**. Hình vẽ không thay thế việc kiểm tra nullability hoặc constraint thật trên DBMS.

### 4.2. Thêm dữ liệu thử

```sql
INSERT INTO training_fk_actions.departments
    (department_id, department_name)
VALUES
    (10, 'Kinh doanh'),
    (20, 'Chăm sóc khách hàng');

INSERT INTO training_fk_actions.employees
    (employee_id, full_name, department_id)
VALUES
    (1, 'Lan', 20),
    (2, 'Minh', 10);

INSERT INTO training_fk_actions.projects
    (project_id, project_name, department_id)
VALUES (100, 'CRM nội bộ', 10);

INSERT INTO training_fk_actions.project_tasks
    (task_id, project_id, task_title)
VALUES
    (1001, 100, 'Khảo sát yêu cầu'),
    (1002, 100, 'Kiểm thử');
```

Tại thời điểm này, phòng ban `10` có một nhân viên và một dự án; phòng ban `20` có một nhân viên, **chưa có dự án**.

### 4.3. Thử `RESTRICT`: không cho xóa phòng ban còn dự án

```sql
DELETE FROM training_fk_actions.departments
WHERE department_id = 10;
```

**Kết quả dự kiến: lỗi vi phạm FK.** Bởi vì dự án `100` vẫn tham chiếu phòng ban `10` theo `fk_project_department ... ON DELETE RESTRICT`, DBMS phải ngăn việc xóa. Khi lệnh bị từ chối, **phòng ban `10` vẫn tồn tại, nhân viên Minh vẫn thuộc phòng ban đó**, và không có tác động `SET NULL` một phần đã được commit.

Nếu chạy lệnh sai **bên trong một transaction PostgreSQL**, giao dịch có thể chuyển sang trạng thái lỗi và yêu cầu `ROLLBACK` trước khi thực hiện các lệnh khác. Để theo dõi các bước tiếp theo, hãy chạy mỗi thử nghiệm riêng và xử lý lỗi đúng cách trong công cụ SQL của bạn.

### 4.4. Thử `CASCADE`: xóa dự án sẽ xóa các công việc liên quan

```sql
DELETE FROM training_fk_actions.projects
WHERE project_id = 100;

SELECT task_id, project_id
FROM training_fk_actions.project_tasks
ORDER BY task_id;
```

Vì `fk_task_project ON DELETE CASCADE`, các công việc `1001` và `1002` cũng bị xóa. Bảng `project_tasks` không còn hàng liên kết dự án `100`. Việc xóa dự án **không tự xóa phòng ban `10`**, vì `fk_project_department` là FK có hướng ngược lại: dự án là hàng con của phòng ban.

Nếu cần giữ lịch sử công việc để kiểm toán hoặc phân tích, không nên sao chép chính sách `CASCADE` của ví dụ này vào hệ thống thực tế một cách máy móc.

### 4.5. Thử `SET NULL`: giữ nhân viên khi xóa phòng ban

Sau khi xóa dự án `100`, phòng ban `10` không còn hàng dự án tham chiếu. Bây giờ:

```sql
DELETE FROM training_fk_actions.departments
WHERE department_id = 10;

SELECT employee_id, full_name, department_id
FROM training_fk_actions.employees
ORDER BY employee_id;
```

**Kết quả dự kiến:** nhân viên Minh (`employee_id = 2`) vẫn còn nhưng `department_id = NULL`. Điều này khả thi vì cột `employees.department_id` cho phép `NULL`. Nhân viên Lan vẫn đang tham chiếu phòng ban `20`.

Truy vấn kiểm tra nhân viên chưa được phân công:

```sql
SELECT employee_id, full_name
FROM training_fk_actions.employees
WHERE department_id IS NULL;
```

Không dùng `WHERE department_id = NULL`, vì so sánh bằng với `NULL` không trả về `TRUE` trong SQL; cần `IS NULL`.

### 4.6. Thử `ON UPDATE CASCADE`: đổi khóa phòng ban

Phòng ban `20` chưa có dự án (tránh vướng `ON UPDATE RESTRICT`), nên có thể đổi mã:

```sql
UPDATE training_fk_actions.departments
SET department_id = 21
WHERE department_id = 20;

SELECT employee_id, full_name, department_id
FROM training_fk_actions.employees
ORDER BY employee_id;
```

**Kết quả dự kiến:** `employees.department_id` của Lan tự đổi từ `20` sang `21`, vì FK `fk_employee_department` được cấu hình `ON UPDATE CASCADE`. Minh vẫn có `department_id = NULL`.

Hành vi này chỉ xảy ra khi **khóa được tham chiếu thay đổi**. Trong phần lớn ứng dụng, mã định danh nhân tạo được giữ ổn định; sửa tên phòng ban không cần đổi `department_id`.

### 4.7. Đọc các ràng buộc để kiểm tra cấu hình

```sql
SELECT
    con.conname AS constraint_name,
    con.conrelid::regclass AS referencing_table,
    con.confrelid::regclass AS referenced_table,
    pg_get_constraintdef(con.oid) AS constraint_definition
FROM pg_catalog.pg_constraint AS con
WHERE con.contype = 'f'
  AND con.connamespace = 'training_fk_actions'::regnamespace
ORDER BY con.conrelid::regclass::text, con.conname;
```

Truy vấn chỉ dùng **catalog của PostgreSQL**. Nó giúp xác nhận các hành động FK đã khai báo; các DBMS khác có thể cung cấp metadata qua `information_schema` hoặc bảng/view riêng.

## 5. Trường hợp `NO ACTION`: có thể hoãn kiểm tra trong giao dịch

Xét một FK khai báo như sau:

```sql
CREATE TABLE training_fk_actions.parent_demo (
    id BIGINT PRIMARY KEY
);

CREATE TABLE training_fk_actions.child_demo (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_child_parent_demo
        FOREIGN KEY (parent_id)
        REFERENCES training_fk_actions.parent_demo (id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO training_fk_actions.parent_demo (id) VALUES (100);
INSERT INTO training_fk_actions.child_demo (id, parent_id)
VALUES (1, 100);
```

Nếu `DELETE FROM ...parent_demo WHERE id = 100` được chạy bình thường và vẫn có hàng con tham chiếu, lệnh sẽ lỗi. Nhưng khi FK **được khai báo `DEFERRABLE`**, một giao dịch có thể dời việc kiểm tra vi phạm `NO ACTION` đến lúc commit:

```sql
BEGIN;

SET CONSTRAINTS training_fk_actions.fk_child_parent_demo DEFERRED;

DELETE FROM training_fk_actions.parent_demo
WHERE id = 100;

-- Khôi phục tính hợp lệ của tham chiếu trước COMMIT:
INSERT INTO training_fk_actions.parent_demo (id) VALUES (100);

COMMIT;
```

Trong khoảng giữa hai thao tác, hàng con tạm thời không tìm thấy đích tham chiếu theo trạng thái trong giao dịch, nhưng tại thời điểm kiểm tra cuối, `parent_demo.id = 100` đã tồn tại trở lại. Vì vậy, giao dịch có thể commit thành công.

**Cần nhớ:** `DEFERRABLE` không cho phép commit với dữ liệu cuối cùng vi phạm FK. Nếu không khôi phục đích hoặc không xóa/sửa tham chiếu ở hàng con, `COMMIT` sẽ thất bại. Với `ON DELETE RESTRICT`, không thể sử dụng cách hoãn kiểm tra hành động hạn chế tương tự trong PostgreSQL.

Đừng dùng mẫu “xóa rồi tạo lại cùng khóa” như một quy trình nghiệp vụ mặc định: đây chỉ là ví dụ để giải thích **thời điểm kiểm tra**. Trên cơ sở dữ liệu nhiều người dùng, các thay đổi khóa và quan hệ có thể dẫn tới khóa chờ, xung đột giao dịch và tác động của trigger khác.

## 6. `SET NULL`, `NOT NULL` và khóa ngoại ghép

### 6.1. Điều kiện để `SET NULL` hợp lệ

Hai cấu hình sau không tương thích về hành vi xóa khi còn hàng con:

```sql
-- Chỉ để minh họa mâu thuẫn thiết kế:
department_id BIGINT NOT NULL
    REFERENCES departments(department_id)
    ON DELETE SET NULL
```

Nếu xóa phòng ban có nhân viên, DBMS cố đặt `department_id = NULL` theo FK nhưng lại gặp `NOT NULL`, nên thao tác phải thất bại. Quyết định nghiệp vụ là một trong hai:

- Nếu nhân viên **bắt buộc** có phòng ban: giữ `NOT NULL` và thường dùng `RESTRICT`/`NO ACTION` hoặc chủ động chuyển nhân viên sang phòng ban hợp lệ trước khi xóa.
- Nếu nhân viên **được phép** chờ phân công: để cột nhận `NULL` và dùng `SET NULL` khi muốn giữ hàng nhân viên.

### 6.2. Khóa ghép trong hệ nhiều tenant

Giả sử khóa của người phụ trách là `(tenant_id, user_id)`, còn tài liệu phải giữ `tenant_id` ngay cả khi người phụ trách bị xóa. PostgreSQL hỗ trợ chỉ định **một tập cột được đặt NULL** cho `ON DELETE SET NULL`:

```sql
CREATE TABLE training_fk_actions.tenant_users (
    tenant_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE training_fk_actions.documents (
    document_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    owner_user_id BIGINT NULL,
    title TEXT NOT NULL,
    CONSTRAINT fk_document_owner
        FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES training_fk_actions.tenant_users (tenant_id, user_id)
        ON DELETE SET NULL (owner_user_id)
);
```

Trong ví dụ, khi xóa người phụ trách, chỉ `owner_user_id` được đặt `NULL`; `tenant_id` vẫn được giữ. Thiết kế này dựa trên hành vi **`MATCH SIMPLE` mặc định**: nếu một thành phần của FK ghép là `NULL`, FK ghép không yêu cầu một hàng đích khớp đầy đủ. Nó cũng **không bảo đảm tài liệu luôn có tenant hợp lệ** nếu không có FK riêng từ `documents.tenant_id` đến bảng tenant.

Lưu ý tính đặc thù: cú pháp danh sách cột sau `ON DELETE SET NULL`/`SET DEFAULT` là tính năng PostgreSQL, **không áp dụng cho `ON UPDATE`**. Đừng giả định mọi DBMS hỗ trợ hành vi đặt từng cột tương tự.

Nếu dùng `MATCH FULL` cho FK ghép, sự kết hợp một thành phần `NULL` và một thành phần không `NULL` sẽ bị từ chối; phải xét lại thiết kế thay vì áp dụng mẫu ở trên nguyên xi.

## 7. Hành vi lan truyền và giao dịch

Một thao tác xóa lan truyền có thể chạm đến nhiều bảng:

```mermaid
flowchart TD
    P["Xóa dự án"] --> A["Xóa project_tasks (CASCADE)"]
    A --> B["Xóa các bản ghi con khác nếu FK tiếp theo cũng CASCADE"]
    P --> C["Một quan hệ khác có thể RESTRICT"]
    C --> D{"Tất cả ràng buộc đều hợp lệ?"}
    D -- "Có" --> E["Hoàn tất thao tác trong giao dịch"]
    D -- "Không" --> F["Lệnh thất bại; không giữ xóa dở dang"]
```

### 7.1. `CASCADE` không bỏ qua constraint khác

Giả sử công việc có thêm một bản ghi con được bảo vệ bởi `ON DELETE RESTRICT`. Khi xóa dự án, DBMS có thể bắt đầu quá trình xóa lan truyền, nhưng nếu xóa công việc vi phạm ràng buộc khác thì **toàn bộ câu lệnh xóa sẽ thất bại**. Không có kết quả thành công hợp lệ kiểu “đã xóa dự án nhưng giữ công việc mồ côi”.

Với DBMS quan hệ như PostgreSQL, các hành động này tham gia vào ngữ nghĩa giao dịch. Khi thao tác thất bại, cần xử lý rollback theo trạng thái giao dịch; khi commit thành công, các ràng buộc hiệu lực phải được thỏa mãn.

### 7.2. Giao dịch đồng thời vẫn cần kiểm soát

Nếu một transaction thêm hàng con tham chiếu phòng ban `10`, trong lúc transaction khác xóa phòng ban đó, DBMS phải phối hợp cơ chế khóa/kiểm tra constraint để tránh trạng thái đã commit trái với tính toàn vẹn. Ứng dụng vẫn có thể gặp **chờ khóa, lỗi xung đột hoặc deadlock**, và cần chiến lược retry phù hợp cho những lỗi có thể thử lại.

Không nên triển khai trình tự “`SELECT` xem có hàng con không, rồi `DELETE` hàng cha” như một cách thay thế FK: giữa bước kiểm tra và bước xóa, giao dịch khác có thể thêm tham chiếu. Constraint do DBMS thực thi giúp giữ đúng bất biến trong môi trường đồng thời.

### 7.3. Trigger và tác động phụ

Các thao tác thay đổi hàng con do hành động `CASCADE` hoặc `SET NULL` có thể tương tác với trigger, constraint khác và các cơ chế giám sát/thay đổi dữ liệu mà hệ quản trị hỗ trợ. Vì vậy, trước một thao tác có khả năng tác động nhiều hàng, cần kiểm tra sơ đồ phụ thuộc, trigger, lưu giữ dữ liệu và ước lượng số bản ghi liên quan.

## 8. Hiệu năng, chỉ mục và kế hoạch migration

Hành vi tham chiếu trước hết là **quy tắc đúng/sai của dữ liệu**, nhưng việc kiểm tra hoặc thay đổi hàng con có thể tốn tài nguyên:

- Khi xóa hoặc sửa khóa cha, DBMS cần tìm **các hàng con đang tham chiếu** để quyết định từ chối hay thực hiện hành động.
- `ON DELETE CASCADE` có thể xóa số lượng hàng con lớn hơn nhiều so với số hàng cha mà lệnh `DELETE` chỉ định.
- `ON UPDATE CASCADE` có thể viết lại giá trị FK ở nhiều hàng và gây thêm ghi log, cập nhật chỉ mục, phát sinh khóa hoặc tăng độ trễ.
- `SET NULL` có thể đổi dữ liệu mà ứng dụng dùng trong `JOIN` và các báo cáo, dù hàng con vẫn tồn tại.

Trong PostgreSQL, tạo khóa ngoại **không tự tạo chỉ mục trên cột FK của bảng con**. Với bảng lớn, nên đánh giá chỉ mục phù hợp trên cột tham chiếu để hỗ trợ tra cứu và kiểm tra liên quan đến FK:

```sql
CREATE INDEX idx_projects_department
ON training_fk_actions.projects (department_id);

CREATE INDEX idx_employees_department
ON training_fk_actions.employees (department_id);

CREATE INDEX idx_project_tasks_project
ON training_fk_actions.project_tasks (project_id);
```

Chỉ mục tốn dung lượng và chi phí duy trì khi ghi. Không nên tạo chỉ mục theo công thức cố định mà không cân nhắc kích thước bảng, mô hình truy vấn và kế hoạch thực thi. Với bảng nhỏ, quét tuần tự có thể hiệu quả hơn.

### 8.1. Nếu thay đổi chính sách FK đang hoạt động

Đổi từ `RESTRICT` sang `CASCADE` hoặc `SET NULL` là **thay đổi hành vi dữ liệu**, cần coi là một phần của migration. Một quy trình an toàn về mặt thiết kế thường gồm:

1. Xác định các bảng con, số hàng liên quan và các FK có thể tạo thành chuỗi hành động nhiều cấp.
2. Xác nhận nghiệp vụ: có được phép xóa lịch sử, bỏ liên kết hoặc đổi khóa hàng loạt không?
3. Kiểm tra `NOT NULL`, giá trị mặc định, `UNIQUE`, các FK khác, trigger và phân quyền.
4. Đánh giá ảnh hưởng đến truy vấn, API, báo cáo và yêu cầu tuân thủ/lưu giữ dữ liệu.
5. Lập migration phù hợp với DBMS và kiểm tra trên dữ liệu đại diện trước khi triển khai; xác định cách rollback và giám sát.

Không nên chỉ đổi đoạn SQL khai báo rồi cho rằng mọi bảng cũ tự chuyển sang chính sách mới. Cách thay constraint hiện có phụ thuộc DBMS; trong PostgreSQL, thay hành vi FK thường liên quan đến việc thay thế constraint bằng các câu `ALTER TABLE` phù hợp.

## 9. Xóa vật lý, xóa mềm và quản lý lịch sử

**Xóa vật lý** (*hard delete*) là `DELETE` loại bỏ hàng khỏi bảng; khi đó `ON DELETE` có thể áp dụng. **Xóa mềm** (*soft delete*) thường là `UPDATE deleted_at = ...` hoặc đổi cột `status` để đánh dấu không còn hoạt động nhưng hàng vẫn tồn tại.

| Tình huống | Tác động lên FK thông thường | Điều cần làm thêm |
|---|---|---|
| Xóa vật lý khách hàng | Kích hoạt hành vi `ON DELETE` theo FK liên quan | Cân nhắc lưu giữ đơn hàng, chứng từ và dữ liệu cá nhân |
| Đánh dấu khách hàng ngừng hoạt động | Hàng cha vẫn tồn tại nên FK tiếp tục hợp lệ | Ràng buộc nghiệp vụ/ứng dụng để ngăn tạo đơn cho khách không hoạt động, nếu cần |
| Đổi tên khách hàng | Không đổi khóa PK, không kích hoạt `ON UPDATE` FK | Kiểm tra hiển thị, cache hoặc dữ liệu sao chép |
| Đổi mã khách hàng PK | Kích hoạt `ON UPDATE` trên FK tham chiếu | Đánh giá tính ổn định định danh, xung đột và tác động rộng |

Xóa mềm **không tự động vô hiệu hóa tham chiếu**. Nếu nghiệp vụ yêu cầu “đơn hàng chỉ được tạo cho khách đang hoạt động”, FK đơn thuần chỉ kiểm tra sự tồn tại của khách; không kiểm tra điều kiện trạng thái này. Có thể cần logic nghiệp vụ, transaction hoặc thiết kế ràng buộc bổ sung phù hợp.

Đối với chứng từ, thanh toán, đăng ký học tập và dữ liệu có yêu cầu lưu giữ, nhiều hệ thống chọn **ngăn xóa** hoặc **lưu trữ/anonymize có kiểm soát** thay vì lan truyền xóa. Mức độ phù hợp còn tùy chính sách và nghĩa vụ thực tế của tổ chức.

## 10. Quy tắc lựa chọn chính sách theo nghiệp vụ

Đặt câu hỏi theo **quyền tồn tại độc lập của hàng con**, không chỉ theo số lượng quan hệ:

| Câu hỏi nghiệp vụ | Hành vi thường đáng xem xét | Ví dụ minh họa |
|---|---|---|
| Hàng con có được tồn tại khi hàng cha bị xóa không? | Nếu không: `CASCADE` hoặc `RESTRICT` tùy trách nhiệm xóa | Các dòng liên kết không còn nghĩa khi đối tượng liên kết biến mất |
| Cần giữ hàng con để làm lịch sử, kiểm toán hoặc phân tích? | Thường `RESTRICT`/`NO ACTION`; hoặc thiết kế lưu trữ riêng | Đơn hàng và chứng từ |
| Hàng con còn ý nghĩa nhưng quan hệ có thể trống? | `SET NULL` với cột cho phép `NULL` | Nhân viên chưa có phòng ban |
| Có một thực thể “mặc định” hợp lệ về nghiệp vụ? | Có thể cân nhắc `SET DEFAULT` | Mục đã được phân loại vào nhóm “Chưa gán”, với hàng nhóm hợp lệ |
| Định danh cha đôi khi phải đổi mà mọi liên kết vẫn cùng đối tượng? | `ON UPDATE CASCADE` nếu chi phí và tác động được kiểm soát | Đổi mã định danh trong một phạm vi có quản lý |
| Không chấp nhận tự động thay đổi hàng con? | `RESTRICT`/`NO ACTION` và xử lý rõ trong ứng dụng | Khóa tham chiếu của dữ liệu cần phê duyệt |

Đừng dùng `CASCADE` chỉ vì nó giảm số câu SQL. Nó mã hóa **quyết định về vòng đời dữ liệu**, và một sai lầm có thể tác động đến nhiều bảng trong một thao tác.

## 11. Những nhầm lẫn thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “`NO ACTION` nghĩa là DBMS không kiểm tra gì.” | DBMS vẫn kiểm tra FK; lỗi nếu dữ liệu cuối cùng vi phạm. |
| “`RESTRICT` và `NO ACTION` luôn hoàn toàn giống nhau.” | Trong PostgreSQL, `NO ACTION` có thể hoãn kiểm tra nếu constraint `DEFERRABLE`; `RESTRICT` không có hành vi hoãn tương đương. |
| “`ON DELETE CASCADE` chỉ xóa cột FK.” | Nó **xóa các hàng con tương ứng**; `SET NULL` mới là hành động đặt giá trị FK thành `NULL`. |
| “`ON UPDATE CASCADE` chạy khi sửa bất kỳ cột nào của cha.” | Chỉ liên quan khi **giá trị khóa được tham chiếu thay đổi**. |
| “Khai báo `SET NULL` là DBMS tự bỏ `NOT NULL`.” | Constraint `NOT NULL` vẫn có hiệu lực; thao tác xóa có thể thất bại. |
| “`SET DEFAULT` chắc chắn thành công.” | Giá trị mặc định cũng phải thỏa các constraint liên quan, kể cả FK. |
| “`CASCADE` không cần xét bảng phía sau.” | Chuỗi FK, trigger và các ràng buộc khác có thể khiến phạm vi tác động lớn hoặc khiến thao tác bị từ chối. |
| “Có FK là đã có chỉ mục tối ưu ở hàng con.” | Trong PostgreSQL, FK không tự tạo index phía tham chiếu; cần đánh giá riêng. |
| “Xóa mềm sẽ kích hoạt `ON DELETE`.” | Xóa mềm thường là `UPDATE` cột trạng thái, không phải `DELETE` hàng. |

## 12. Bài tập vận dụng

**Tình huống:** Một nền tảng học tập có ba loại dữ liệu:

- `courses(course_id PK, title)`: danh sách khóa học;
- `enrollments(enrollment_id PK, course_id FK NOT NULL, student_id, enrolled_at)`: lịch sử học viên ghi danh;
- `course_drafts(draft_id PK, course_id FK)`: bản nháp gắn với một khóa học;
- `course_reviews(review_id PK, course_id FK NULL, review_text)`: đánh giá có thể được giữ lại theo chính sách nghiệp vụ ngay cả khi khóa học không còn.

Đội vận hành yêu cầu: không được xóa khóa học khi còn lịch sử ghi danh; xóa khóa học thì xóa bản nháp thuộc về nó; giữ đánh giá nhưng bỏ liên kết nếu khóa học bị xóa.

**Yêu cầu:**

1. Chọn `ON DELETE` phù hợp cho ba FK trên và giải thích.
2. Với `course_reviews.course_id` dùng `ON DELETE SET NULL`, hãy cho biết điều gì xảy ra nếu cột này là `NOT NULL`.
3. Nếu đổi `course_id` trong bảng `courses`, cân nhắc `ON UPDATE CASCADE` hay `RESTRICT` dựa trên đặc điểm định danh.
4. Giả sử một khóa học có cả ghi danh lẫn bản nháp. Lệnh `DELETE` khóa học có được “xóa bản nháp rồi báo lỗi vì ghi danh” và giữ kết quả xóa dở dang không?
5. Viết câu truy vấn tìm các đánh giá không còn liên kết khóa học và giải thích vì sao `INNER JOIN` với `courses` không hiển thị chúng.

<details>
<summary>Gợi ý đối chiếu</summary>

1. `enrollments.course_id → courses.course_id`: dùng `RESTRICT` (hoặc `NO ACTION` với thời điểm kiểm tra phù hợp) vì cần bảo vệ lịch sử ghi danh. `course_drafts.course_id`: `ON DELETE CASCADE` nếu bản nháp không cần tồn tại độc lập. `course_reviews.course_id`: `ON DELETE SET NULL` nếu đánh giá được phép tồn tại không gắn khóa học.
2. DBMS phải từ chối thao tác xóa khi không thể gán `NULL` do `NOT NULL`. Phải sửa lại thiết kế hoặc xử lý quan hệ trước, không thể trông chờ FK tự bỏ constraint.
3. Nếu mã khóa học hiếm khi đổi, có thể hạn chế thay đổi bằng `RESTRICT`; nếu có nhu cầu đổi mã thật sự mà phải giữ liên kết, `ON UPDATE CASCADE` là một lựa chọn, nhưng cần kiểm tra tác động và đồng thời. Tốt hơn hết là định danh ổn định nếu mô hình cho phép.
4. Không. Trong PostgreSQL, thất bại của câu lệnh do một FK chặn sẽ không để lại tác động xóa lan truyền đã commit một phần. Các bước xóa sau đó chỉ hợp lệ khi giao dịch/lệnh thành công.
5. Ví dụ:

```sql
SELECT review_id, review_text
FROM course_reviews
WHERE course_id IS NULL;
```

    `INNER JOIN` yêu cầu có hàng ở hai phía khớp điều kiện nối; `NULL` không so khớp khóa `course_id` nên các đánh giá đã bỏ liên kết bị loại khỏi kết quả nối kiểu này.

</details>

## 13. Tổng kết

- `ON DELETE` quyết định điều gì xảy ra với **hàng con** khi xóa hàng cha; `ON UPDATE` quyết định cách xử lý tham chiếu khi **khóa đích** được cập nhật.
- `RESTRICT` và `NO ACTION` bảo vệ tham chiếu bằng cách chặn trạng thái không hợp lệ; trong PostgreSQL, `NO ACTION` có thể được hoãn kiểm tra với FK `DEFERRABLE`.
- `CASCADE` xóa hoặc cập nhật hàng con theo thao tác trên hàng cha; tác động có thể lan qua nhiều cấp quan hệ.
- `SET NULL` giữ hàng con và gỡ liên kết, chỉ thành công khi các ràng buộc trên cột cho phép; `SET DEFAULT` cần giá trị thay thế hợp lệ.
- FK hoạt động cùng giao dịch, khóa, chỉ mục và các constraint khác. Lựa chọn hành vi cần dựa trên vòng đời dữ liệu, quyền tồn tại độc lập, lịch sử nghiệp vụ và yêu cầu vận hành.

Hiểu rõ các hành vi khi cập nhật hoặc xóa giúp người học thiết kế bảng có toàn vẹn tham chiếu, tránh mất dữ liệu ngoài ý muốn và xây dựng quy trình SQL/migration an toàn hơn khi dữ liệu và ứng dụng phát triển.
