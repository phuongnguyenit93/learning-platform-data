# NOT NULL và ý nghĩa bắt buộc cung cấp dữ liệu

Trong một hệ thống quản lý học viên, **mã học viên** phải xác định được mỗi bản ghi; **tên hiển thị** không nên bị bỏ trống; còn **email liên hệ** có thể chưa được cung cấp tại thời điểm đăng ký. Ba trường này có mức độ bắt buộc khác nhau. Nếu chỉ kiểm tra trong biểu mẫu của ứng dụng, một script nhập dữ liệu, một API khác hoặc một tác vụ chạy nền vẫn có thể ghi những bản ghi không hợp lệ. Vì vậy hệ quản trị cơ sở dữ liệu (DBMS) cung cấp **ràng buộc toàn vẹn** để kiểm tra dữ liệu ngay tại nơi lưu trữ.

**`NOT NULL`** là ràng buộc yêu cầu mỗi hàng trong một cột **không chứa giá trị SQL `NULL`**. Đây là công cụ cơ bản nhất để biểu diễn thuộc tính **bắt buộc có giá trị** trong mô hình quan hệ.

Bài học thuộc chương **Ràng buộc toàn vẹn** của **DATABASE_FUNDAMENTALS**. Bên cạnh việc học cú pháp, ta sẽ xem `NOT NULL` liên hệ với cấu trúc bảng, khóa chính/khóa ngoại, `UNIQUE`, `CHECK`, SQL ba giá trị, việc chuẩn hóa lược đồ, transaction và quy trình vận hành khi thay đổi dữ liệu. Ví dụ SQL chính sử dụng **PostgreSQL**; các ý tưởng nền tảng có thể áp dụng rộng rãi, còn cú pháp đổi schema và một số hành vi phụ thuộc DBMS.

## 1. `NOT NULL` thực sự cam kết điều gì?

Giả sử cột `full_name` có ràng buộc:

```sql
full_name TEXT NOT NULL
```

DBMS yêu cầu mỗi hàng được lưu có **giá trị khác SQL `NULL`** tại cột `full_name`. Nếu một thao tác `INSERT` hoặc `UPDATE` làm cột này thành SQL `NULL`, câu lệnh sẽ bị từ chối. Quy tắc này được áp dụng với thao tác ghi qua nhiều ứng dụng và kết nối sử dụng cùng bảng, trong phạm vi hiệu lực ràng buộc.

Nhưng cần phân biệt ba câu hỏi:

| Câu hỏi | `NOT NULL` có bảo đảm không? | Giải thích |
| --- | --- | --- |
| Hàng có giá trị SQL khác `NULL` ở cột đó? | **Có** | Đây là chính xác điều ràng buộc kiểm tra. |
| Người dùng đã tự nhập giá trị vào biểu mẫu? | **Không** | `DEFAULT`, cột sinh tự động, ứng dụng hoặc trigger có thể điền giá trị. |
| Giá trị hợp lệ về ý nghĩa nghiệp vụ? | **Không, nếu chỉ có `NOT NULL`** | `''`, `'   '` hoặc giá trị giả có thể vẫn khác `NULL`. Cần kiểu dữ liệu, `CHECK` và quy tắc xác thực bổ sung. |
| Giá trị là duy nhất? | **Không** | `UNIQUE` và `PRIMARY KEY` xử lý quy tắc định danh/tính duy nhất. |
| Giá trị tham chiếu tới bản ghi có thật? | **Không** | Cần `FOREIGN KEY` khi quan hệ đó phải được kiểm tra. |
| Có ít nhất một hàng trong bảng? | **Không** | Bảng rỗng vẫn thỏa mọi ràng buộc `NOT NULL` trên các hàng của nó. |
| Một nghiệp vụ nhiều bước hoàn tất đúng? | **Không** | Còn cần transaction, quy tắc chuyển trạng thái, khóa, kiểm soát đồng thời… |

Vì thế, nói “cột bắt buộc cung cấp dữ liệu” ở mức lược đồ thực chất nghĩa là **không thể lưu một hàng có `NULL` ở cột đó khi ràng buộc có hiệu lực**. Không nên đồng nhất điều này với quy tắc giao diện “người dùng bắt buộc điền vào ô nhập”.

### `NULL` là gì?

Trong SQL, `NULL` biểu thị **sự vắng mặt của một giá trị hoặc giá trị chưa được biết** theo ngữ cảnh. Nó không phải số `0`, boolean `FALSE`, chuỗi rỗng `''` hoặc một chuỗi ký tự `'NULL'`.

| Giá trị | Bản chất | Bị `NOT NULL` từ chối? |
| --- | --- | --- |
| `NULL` | Giá trị thiếu của SQL | **Có** |
| `''` | Chuỗi rỗng trên PostgreSQL và nhiều hệ khác | Không, nếu kiểu cột cho phép |
| `'   '` | Chuỗi gồm dấu cách | Không |
| `0` | Giá trị số bằng không | Không |
| `FALSE` | Giá trị boolean sai | Không |
| `'NULL'` | Bốn ký tự N, U, L, L | Không |
| `'Chưa rõ'` | Chuỗi mô tả trạng thái chưa rõ | Không |

Lưu ý khác biệt giữa DBMS: **Oracle Database** xử lý chuỗi ký tự độ dài bằng 0 như `NULL` đối với những kiểu ký tự thường gặp. Do đó, ví dụ `''` được chấp nhận vào cột `TEXT NOT NULL` của PostgreSQL **không được chuyển nguyên nhận định** sang mọi hệ quản trị.

## 2. Chọn trường bắt buộc từ ý nghĩa nghiệp vụ

Một cách tốt để thiết kế lược đồ là ghi rõ quy tắc của từng thuộc tính **trước khi** viết `CREATE TABLE`.

Ví dụ nền tảng học tập:

| Thuộc tính | Có bắt buộc ngay khi tạo? | Vì sao? | Cách mô hình hóa gợi ý |
| --- | --- | --- | --- |
| `learner_id` | Có | Mỗi học viên cần một định danh ổn định | `PRIMARY KEY`; có thể sinh mã tự động |
| `full_name` | Có | Cần tên hiển thị | `NOT NULL` cộng kiểm tra không rỗng |
| `school_email` | Không | Có người chưa được cấp email trường | Cho phép `NULL`, áp dụng `UNIQUE` khi có |
| `joined_at` | Có trong hàng lưu | Hệ thống phải ghi thời điểm tạo | `NOT NULL DEFAULT CURRENT_TIMESTAMP` |
| `active` | Có trong hàng lưu | Cần trạng thái mặc định rõ | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `enrollment.learner_id` | Có | Mỗi lượt đăng ký phải thuộc một học viên | `NOT NULL` và `FOREIGN KEY` |
| `grade_percent` | Chưa bắt buộc khi đăng ký | Chỉ có điểm sau khi chấm | Cho phép `NULL`, ràng buộc theo trạng thái |
| `graded_at` | Chỉ bắt buộc nếu đã chấm | Không thể có thời điểm chấm trước khi chấm | Điều kiện theo trạng thái, thay vì `NOT NULL` vô điều kiện |

Hai câu hỏi giúp quyết định đúng:

1. **Mọi bản ghi ở mọi trạng thái đều phải có giá trị này?** Nếu có, `NOT NULL` là ứng viên phù hợp.
2. **Giá trị chỉ có sau một sự kiện/trạng thái nhất định?** Nếu có, giữ cột nullable và bổ sung quy tắc theo trạng thái, hoặc tách mô hình theo vòng đời dữ liệu.

Một thiết kế quá chặt có thể buộc ứng dụng gán giá trị giả. Ví dụ đặt `graded_at NOT NULL` ngay khi học viên đăng ký có thể khiến ứng dụng ghi `'1970-01-01'` làm dấu “chưa chấm”; cách đó che khuất ý nghĩa dữ liệu và gây lỗi khi phân tích.

## 3. Tạo bảng mẫu với `NOT NULL`

Để thực hành, ta dùng ba bảng trên PostgreSQL: `cohorts` (khóa học), `learners` (học viên) và `enrollments` (lượt đăng ký). Khóa chính định danh hàng, khóa ngoại bảo vệ quan hệ giữa các bảng.

```sql
CREATE TABLE cohorts (
    cohort_id BIGINT PRIMARY KEY,
    code      TEXT NOT NULL UNIQUE,
    CONSTRAINT cohorts_code_not_blank
        CHECK (btrim(code) <> '')
);

CREATE TABLE learners (
    learner_id   BIGINT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    school_email TEXT UNIQUE,
    joined_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active       BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT learners_name_not_blank
        CHECK (btrim(full_name) <> '')
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    learner_id    BIGINT NOT NULL REFERENCES learners(learner_id),
    cohort_id     BIGINT NOT NULL REFERENCES cohorts(cohort_id),
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'graded')),
    grade_percent NUMERIC(5, 2)
                  CHECK (grade_percent BETWEEN 0 AND 100),

    -- Khi đã chấm xong thì phải có điểm.
    CONSTRAINT graded_requires_score
        CHECK (status <> 'graded' OR grade_percent IS NOT NULL)
);
```

Trong ba bảng này:

- `PRIMARY KEY` yêu cầu khóa **duy nhất** và **khác `NULL`**. Không cần lặp `NOT NULL` để bảo đảm khóa chính trong PostgreSQL.
- `cohorts.code` và `learners.full_name` được khai báo `NOT NULL`; thêm `CHECK (btrim(...) <> '')` để ngăn chuỗi rỗng hoặc toàn dấu cách theo ý nghĩa của ví dụ.
- `school_email` không có `NOT NULL` vì có thể thiếu. Trên PostgreSQL với `UNIQUE` mặc định, **nhiều hàng `NULL` được phép** trong một cột unique; các email có giá trị vẫn phải duy nhất theo quy tắc so sánh của DBMS/collation.
- `joined_at` và `active` vừa `NOT NULL` vừa có `DEFAULT`; ứng dụng có thể bỏ qua hai cột khi `INSERT` để DBMS tự điền.
- `enrollments.learner_id` và `cohort_id` vừa `NOT NULL` vừa có `FOREIGN KEY`. `NOT NULL` ngăn giá trị thiếu; khóa ngoại bảo đảm giá trị đã cung cấp tham chiếu hàng tồn tại.
- `grade_percent` ban đầu cho phép `NULL`, nhưng có `CHECK` yêu cầu điểm khi `status = 'graded'`. Đây là ví dụ **bắt buộc có điều kiện**.

### 3.1. Nạp dữ liệu hợp lệ

```sql
INSERT INTO cohorts (cohort_id, code)
VALUES (10, 'DB-FOUND-01');

INSERT INTO learners (learner_id, full_name, school_email)
VALUES
    (1, 'An', NULL),
    (2, 'Bình', 'binh@example.test');

-- joined_at và active được điền bằng DEFAULT.
SELECT learner_id, full_name, school_email, active
FROM learners
ORDER BY learner_id;
```

Kết quả cột được chọn:

| `learner_id` | `full_name` | `school_email` | `active` |
| ---: | --- | --- | --- |
| 1 | An | `NULL` | `TRUE` |
| 2 | Bình | binh@example.test | `TRUE` |

Cả hai hàng có `joined_at`, dù ta không gửi giá trị cho cột đó lúc `INSERT`.

```sql
INSERT INTO enrollments (
    enrollment_id, learner_id, cohort_id
) VALUES (501, 1, 10);

INSERT INTO enrollments (
    enrollment_id, learner_id, cohort_id, status, grade_percent
) VALUES (502, 2, 10, 'graded', 92.50);

SELECT enrollment_id, learner_id, status, grade_percent
FROM enrollments
ORDER BY enrollment_id;
```

Kết quả:

| `enrollment_id` | `learner_id` | `status` | `grade_percent` |
| ---: | ---: | --- | ---: |
| 501 | 1 | pending | `NULL` |
| 502 | 2 | graded | 92.50 |

Lượt đăng ký 501 chưa có điểm nhưng **vẫn hợp lệ**. Lượt 502 đã chấm nên phải có điểm; `NOT NULL` không được áp dụng vô điều kiện cho toàn bộ cột `grade_percent`.

## 4. Những thao tác bị `NOT NULL` từ chối

`NOT NULL` hoạt động khi tạo hàng mới hoặc cập nhật hàng hiện có. Những ví dụ lỗi dưới đây được **comment** để có thể đọc và thực hành từng câu riêng mà không làm gián đoạn toàn bộ script.

### 4.1. Chèn `NULL` tường minh

```sql
-- Sai: full_name không được NULL.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (3, NULL);
```

PostgreSQL sẽ báo lỗi vi phạm `NOT NULL` ở `full_name`. Quy tắc này được kiểm tra dù `learner_id = 3` chưa từng được dùng.

### 4.2. Bỏ một cột `NOT NULL` không có `DEFAULT`

```sql
-- Sai: bỏ qua full_name trong khi không có DEFAULT.
-- INSERT INTO learners (learner_id)
-- VALUES (3);
```

Bỏ cột `full_name` không khiến nó trở thành chuỗi rỗng hay một giá trị được đoán. Vì cột không có `DEFAULT` và cũng không được điền bằng cơ chế khác, kết quả dự kiến là `NULL` và bị DBMS từ chối.

### 4.3. Cập nhật từ giá trị đã biết thành `NULL`

```sql
-- Sai: hàng đang tồn tại cũng phải giữ NOT NULL.
-- UPDATE learners
-- SET full_name = NULL
-- WHERE learner_id = 1;
```

`NOT NULL` là bất biến của **trạng thái hàng lưu**, không phải chỉ là quy tắc kiểm tra lúc tạo hàng lần đầu.

### 4.4. Không thể xóa “giá trị bắt buộc” bằng `NULL`

Khi người dùng muốn xóa một trường bắt buộc, ứng dụng phải giải thích quy tắc: có thể yêu cầu giá trị thay thế hợp lệ, chuyển bản ghi sang trạng thái có mô hình khác hoặc từ chối yêu cầu. Không nên tự gửi `NULL` rồi hy vọng DBMS bỏ qua vì đây là thao tác `UPDATE`.

### 4.5. Giao dịch có bị ảnh hưởng không?

PostgreSQL kiểm tra `NOT NULL` đối với dữ liệu được thao tác; một câu lệnh vi phạm ràng buộc trong transaction thường khiến transaction rơi vào trạng thái lỗi, cần `ROLLBACK` hoặc phục hồi đến savepoint phù hợp trước khi thực hiện tiếp.

Ví dụ thực hành an toàn sử dụng savepoint:

```sql
BEGIN;

SAVEPOINT before_invalid_name;

-- Nếu bỏ comment lệnh này, nó sẽ lỗi NOT NULL:
-- UPDATE learners SET full_name = NULL WHERE learner_id = 1;

-- Khi đã chạy lệnh lỗi thực sự:
-- ROLLBACK TO SAVEPOINT before_invalid_name;

-- Nếu không thử lệnh lỗi, có thể kết thúc giao dịch như sau:
ROLLBACK;
```

Điểm cần nhớ: việc một câu lệnh bị từ chối giúp bảo vệ dữ liệu, nhưng ứng dụng vẫn phải quản lý transaction và phản hồi lỗi phù hợp. Không nên dùng thao tác ghi lỗi liên tục như một cách thay thế xác thực đầu vào.

## 5. `DEFAULT` và ý nghĩa “bắt buộc cung cấp dữ liệu”

`DEFAULT` quy định **giá trị dùng khi ứng dụng không cung cấp giá trị cho cột** trong những trường hợp áp dụng; `NOT NULL` yêu cầu **giá trị cuối cùng được lưu phải không `NULL`**. Chúng giải quyết hai vấn đề riêng.

Trong bảng `learners`:

```sql
joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
active    BOOLEAN NOT NULL DEFAULT TRUE
```

Các thao tác sau khác nhau:

```sql
-- Hợp lệ: joined_at và active được lấy từ DEFAULT.
INSERT INTO learners (learner_id, full_name)
VALUES (3, 'Chi');

-- Hợp lệ: chỉ rõ yêu cầu dùng DEFAULT.
INSERT INTO learners (learner_id, full_name, active)
VALUES (4, 'Dũng', DEFAULT);

-- Không hợp lệ: gửi NULL tường minh cho active NOT NULL.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (5, 'Hà', NULL);
```

Bảng so sánh:

| Cách gửi `active` | Giá trị DBMS dùng | Kết quả |
| --- | --- | --- |
| Không nêu cột trong `INSERT` | `DEFAULT TRUE` | Hợp lệ |
| Viết `DEFAULT` tường minh | `TRUE` | Hợp lệ |
| Gửi `TRUE` | `TRUE` | Hợp lệ |
| Gửi `FALSE` | `FALSE` | Hợp lệ: `FALSE` không phải `NULL` |
| Gửi `NULL` | SQL `NULL` | Bị `NOT NULL` từ chối |

**`DEFAULT` không tự động thay mọi `NULL` tường minh thành giá trị mặc định.** Đây là nguyên nhân thường gặp khi API gửi một object có trường `active: null` thay vì bỏ trường `active`.

### Giá trị sinh tự động

Một hệ thống có thể sinh mã bằng identity:

```sql
CREATE TABLE system_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO system_events (event_name)
VALUES ('learner_created')
RETURNING event_id, event_name, created_at;
```

Ứng dụng không gửi `event_id` hay `created_at` trong lệnh `INSERT`, nhưng hàng vẫn có hai giá trị bắt buộc. `PRIMARY KEY` bảo đảm `event_id` không `NULL`; cơ chế identity và `DEFAULT` cung cấp giá trị. Không nên diễn giải `NOT NULL` là “mọi trường bắt buộc người dùng phải tự gõ”.

Trigger hoặc computed/generated column ở những DBMS cho phép cũng có thể tham gia sinh dữ liệu. Tuy nhiên, hành vi thực tế phụ thuộc **thứ tự thực thi, giá trị trả về và khả năng DBMS**, nên không xây thiết kế dựa trên giả định trigger luôn sửa được mọi `NULL` trước khi ràng buộc chạy.

## 6. `NOT NULL` và `CHECK`: kiểm tra hai loại quy tắc

`NOT NULL` xác định **có giá trị**, còn `CHECK` xác định **giá trị thỏa điều kiện**. Chúng thường phải kết hợp.

Ví dụ:

```sql
CREATE TABLE invoice_lines (
    line_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
```

Mỗi dòng hóa đơn phải có `quantity` và `unit_price`; số lượng phải dương, đơn giá không âm. `NOT NULL` một mình vẫn cho `quantity = -10`; `CHECK` một mình chưa chắc chặn `NULL`.

### 6.1. Vì sao `CHECK (quantity > 0)` chưa đủ?

Trong SQL, so sánh với `NULL` có thể cho kết quả **`UNKNOWN`**, không phải `FALSE`. Trong PostgreSQL, `CHECK` chỉ từ chối hàng khi biểu thức cho `FALSE`; nếu biểu thức cho `TRUE` hoặc `UNKNOWN`, bản thân `CHECK` không từ chối.

```sql
CREATE TABLE weak_quantities (
    line_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity > 0)
);

-- Cả hai hàng hợp lệ trên PostgreSQL:
INSERT INTO weak_quantities (line_id, quantity)
VALUES (1, 5), (2, NULL);
```

`quantity = NULL` không phải số dương, nhưng `NULL > 0` cho `UNKNOWN`, nên ràng buộc `CHECK (quantity > 0)` không chặn hàng 2.

Bảng chân trị liên quan:

| `quantity` | `quantity > 0` | `CHECK` thông thường | `NOT NULL` |
| --- | --- | --- | --- |
| 5 | `TRUE` | Cho phép | Cho phép |
| 0 | `FALSE` | Từ chối | Cho phép |
| −3 | `FALSE` | Từ chối | Cho phép |
| `NULL` | `UNKNOWN` | Cho phép | Từ chối |

Vì vậy, khi dữ liệu vừa **bắt buộc** vừa có giới hạn miền giá trị, hãy khai báo **cả `NOT NULL` và `CHECK`**.

### 6.2. `CHECK (column IS NOT NULL)` có thay `NOT NULL` được không?

Trên PostgreSQL, có thể dùng một điều kiện `CHECK (col IS NOT NULL)` để từ chối `NULL`, vì phép `IS NOT NULL` trả `FALSE` khi cột thiếu. Tuy nhiên, **`NOT NULL` thể hiện chính xác và trực tiếp ràng buộc miền giá trị này**, được DBMS và nhiều công cụ introspection, ORM hiểu là thuộc tính của cột.

Ví dụ:

```sql
-- Dễ hiểu và nên ưu tiên:
full_name TEXT NOT NULL

-- Có thể chặn NULL, nhưng không phải cách diễn đạt ưu tiên:
-- full_name TEXT CHECK (full_name IS NOT NULL)
```

Không viết `CHECK (full_name <> NULL)`: so sánh thông thường với `NULL` tạo `UNKNOWN` và không thực hiện được mục tiêu.

## 7. `NOT NULL`, `UNIQUE`, `PRIMARY KEY` và `FOREIGN KEY`

Các ràng buộc thường đi cùng nhau nhưng không thay thế nhau.

| Ràng buộc | Bảo vệ điều gì? | Có tự ngăn `NULL` không? |
| --- | --- | --- |
| `NOT NULL` | Mỗi hàng phải có giá trị tại cột | **Có** |
| `UNIQUE` | Ngăn trùng giá trị theo quy tắc DBMS | **Không nhất thiết** |
| `PRIMARY KEY` | Định danh duy nhất từng hàng | **Có** đối với mọi thành phần của khóa |
| `FOREIGN KEY` | Giá trị tham chiếu (khi cần kiểm tra) có hàng đích hợp lệ | **Không**, nếu cột FK cho phép `NULL` |
| `CHECK` | Giá trị/hàng phải thỏa điều kiện khai báo | **Không luôn**, vì biểu thức có thể `UNKNOWN` |
| `DEFAULT` | Cung cấp giá trị khi không được gửi trong thao tác phù hợp | **Không**, nếu giá trị mặc định hoặc giá trị tường minh vẫn `NULL` |

### Khóa chính và `NOT NULL`

```sql
CREATE TABLE course_modules (
    module_id BIGINT PRIMARY KEY,
    module_name TEXT NOT NULL
);
```

`module_id` đã không thể `NULL` vì là `PRIMARY KEY`, dù không viết `NOT NULL` tường minh.

Với khóa ghép:

```sql
CREATE TABLE learner_module_progress (
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    module_id BIGINT NOT NULL REFERENCES course_modules(module_id),
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (learner_id, module_id)
);
```

`PRIMARY KEY (learner_id, module_id)` đã bao hàm cả hai cột khóa không `NULL`; việc viết thêm `NOT NULL` ở đây nhằm làm rõ chủ đích, không tạo thêm loại bảo đảm riêng.

### `UNIQUE` và cột có thể thiếu

Trong bảng `learners`, `school_email TEXT UNIQUE` cho phép thiếu email. Với PostgreSQL mặc định, **nhiều học viên có `school_email = NULL`** không vi phạm ràng buộc unique, trong khi hai học viên có cùng email **không `NULL`** có thể xung đột.

Nếu email bắt buộc khi tạo học viên, cần viết `school_email TEXT NOT NULL UNIQUE` và kiểm tra định dạng theo nghiệp vụ. Nếu email chỉ bắt buộc sau giai đoạn xác thực, cần thể hiện quy tắc theo trạng thái, không ép tất cả bản ghi ở mọi trạng thái có email ngay từ đầu.

**Khác biệt DBMS:** SQL Server có ngữ nghĩa `UNIQUE` một cột nullable thường chỉ cho một `NULL`; PostgreSQL, MySQL và SQLite phổ biến cho phép nhiều `NULL`, và PostgreSQL 15+ có tùy chọn `NULLS NOT DISTINCT`. Điều này không thay đổi ý nghĩa của `NOT NULL` nhưng ảnh hưởng thiết kế cột tùy chọn khi chuyển hệ quản trị.

### Khóa ngoại có thể thiếu

`enrollments.learner_id` có `NOT NULL REFERENCES learners(learner_id)`: mỗi lượt đăng ký phải thuộc một học viên có thật.

Ngược lại, trong bảng `employees` có thể khai báo:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id)
);
```

Một nhân viên chưa có người quản lý được phép có `manager_id = NULL`. Khi có giá trị `manager_id`, khóa ngoại bảo vệ tham chiếu đến nhân viên tồn tại. **`NULL` trong khóa ngoại không có nghĩa tham chiếu đến một hàng “có khóa chính `NULL`”.**

Nếu quy tắc nghiệp vụ nói mọi nhân viên phải có người quản lý, một quan hệ tự tham chiếu `manager_id NOT NULL` còn tạo vấn đề về người quản lý cao nhất; có thể cần mô hình cấp bậc, vai trò hoặc ngoại lệ nghiệp vụ rõ ràng.

## 8. Khi dữ liệu chỉ bắt buộc trong một trạng thái

Ví dụ học viên được đăng ký trước, chấm điểm sau. Nếu khai báo:

```sql
-- Thiết kế không phù hợp nếu vẫn cho phép lượt học chưa chấm:
-- grade_percent NUMERIC(5,2) NOT NULL
```

thì ứng dụng phải gán điểm giả để tạo lượt đăng ký. Thay vì vậy, bảng `enrollments` ở mục 3 giữ `grade_percent` nullable và yêu cầu có điểm **khi `status = 'graded'`**:

```sql
CONSTRAINT graded_requires_score
CHECK (status <> 'graded' OR grade_percent IS NOT NULL)
```

Do `status NOT NULL` và chỉ nhận `pending` hoặc `graded`, điều kiện trên có ý nghĩa:

| `status` | `grade_percent` | Hợp lệ? | Lý do |
| --- | --- | --- | --- |
| pending | `NULL` | Có | Chưa chấm |
| pending | 75 | Có | Ví dụ hiện tại chưa cấm điểm nháp |
| graded | 92.50 | Có | Đã chấm, có điểm |
| graded | `NULL` | **Không** | Đã chấm nhưng thiếu điểm |

**Chi tiết cần chú ý:** quy tắc chỉ nói “đã chấm thì phải có điểm”, không nói “đang pending thì phải chưa có điểm”. Nếu nghiệp vụ muốn hai trạng thái loại trừ nhau hoàn toàn, phải viết ràng buộc mạnh hơn:

```sql
-- Phương án khác, áp dụng khi nghiệp vụ yêu cầu rõ:
CHECK (
    (status = 'pending' AND grade_percent IS NULL)
    OR
    (status = 'graded' AND grade_percent IS NOT NULL)
)
```

Không tự áp dụng phương án mạnh hơn nếu hệ thống cần lưu điểm nháp trong trạng thái `pending`.

### 8.1. Chuyển trạng thái hợp lệ trong một lệnh

Nếu muốn đánh dấu lượt 501 đã chấm với 88 điểm:

```sql
UPDATE enrollments
SET status = 'graded',
    grade_percent = 88.00
WHERE enrollment_id = 501;
```

Câu lệnh thay đổi hai cột cùng lúc để trạng thái hàng sau câu lệnh thỏa `CHECK`.

Nếu chạy:

```sql
-- Sai: chuyển graded nhưng chưa có điểm.
-- UPDATE enrollments
-- SET status = 'graded'
-- WHERE enrollment_id = 501;
```

thì ràng buộc từ chối. Vì quy tắc dữ liệu đã được DBMS bảo vệ, không cần chấp nhận trạng thái “đã chấm nhưng chưa có điểm” tạm thời trong bảng.

Đây là khác biệt giữa **ràng buộc tại một cột luôn bắt buộc** (`NOT NULL`) và **ràng buộc điều kiện trên nhiều cột** (`CHECK`). Khi điều kiện trải qua nhiều bảng, có thể cần thay đổi mô hình, transaction hoặc cơ chế bổ sung; `CHECK` đơn giản không phải lựa chọn duy nhất.

## 9. SQL `NULL` trong truy vấn và thống kê

`NOT NULL` ảnh hưởng trực tiếp tới cách ứng dụng viết câu `SELECT` và giải thích dữ liệu.

### 9.1. Dùng `IS NULL` thay cho `= NULL`

```sql
-- Đúng: tìm học viên chưa cung cấp email.
SELECT learner_id, full_name
FROM learners
WHERE school_email IS NULL
ORDER BY learner_id;

-- Sai về ý nghĩa: không tìm được những hàng thiếu email.
-- SELECT learner_id FROM learners WHERE school_email = NULL;
```

`= NULL` cho kết quả `UNKNOWN` khi dùng phép so sánh thông thường; `WHERE` chỉ giữ hàng có điều kiện `TRUE`.

### 9.2. `COUNT(*)` khác `COUNT(column)`

Giả sử bảng `learners` có bốn học viên đã thêm trong mục 3 và 5: An, Bình, Chi, Dũng. Email chỉ có ở Bình.

```sql
SELECT
    COUNT(*) AS total_learners,
    COUNT(school_email) AS learners_with_email
FROM learners;
```

Kết quả là **4** và **1** theo dữ liệu mẫu. `COUNT(*)` đếm mọi hàng, còn `COUNT(school_email)` chỉ đếm các hàng email **không `NULL`**.

Muốn biết số hàng thiếu email:

```sql
SELECT COUNT(*) AS missing_email
FROM learners
WHERE school_email IS NULL;
```

Kết quả là **3**. Với một cột được khai báo `NOT NULL` và dữ liệu hợp lệ, `COUNT(column)` thường bằng `COUNT(*)` về ý nghĩa, nhưng kế hoạch thực thi và chi phí có thể khác; không dựa vào phép đếm đó để thay thế kiểm tra constraint.

### 9.3. `COALESCE` dùng để hiển thị, không sửa dữ liệu nguồn

```sql
SELECT
    learner_id,
    COALESCE(school_email, '(chưa cung cấp)') AS email_display
FROM learners
ORDER BY learner_id;
```

`COALESCE` trả giá trị đầu tiên không `NULL`. Nó có thể giúp hiển thị thông tin, nhưng **không biến cột `school_email` trong bảng thành `NOT NULL`** và không tự ghi chuỗi hiển thị vào bảng.

Không nên lưu `'(chưa cung cấp)'` vào cột email để “giải quyết” `NULL`, vì nó là giá trị giả và có thể làm sai thống kê hoặc ràng buộc duy nhất.

## 10. Ràng buộc và kiểm tra ở tầng ứng dụng bổ sung cho nhau

Một biểu mẫu có thể hiển thị dấu * cho trường bắt buộc, đánh dấu `required` trong HTML hoặc định nghĩa trường bắt buộc trong schema của API. Các kiểm tra đó cải thiện trải nghiệm và giúp phản hồi lỗi sớm, nhưng không bảo đảm toàn bộ hệ thống nếu dữ liệu còn đi từ tác vụ nhập liệu, tích hợp đối tác, script bảo trì hoặc kênh ghi khác.

```mermaid
flowchart TD
    UI["Form / API nhận dữ liệu"] --> V["Kiểm tra trải nghiệm:<br/>trường thiếu, độ dài, định dạng"]
    V --> APP["Ứng dụng xây thao tác SQL có tham số"]
    APP --> DB["DBMS thực thi lệnh"]
    DB --> NN["NOT NULL: cột bắt buộc có giá trị"]
    DB --> CK["CHECK / UNIQUE / FOREIGN KEY"]
    NN --> RESULT["Chấp nhận hàng hoặc báo lỗi"]
    CK --> RESULT
    RESULT --> RESP["Ứng dụng xử lý kết quả và phản hồi"]
```

Phân chia trách nhiệm hợp lý:

- **Giao diện:** thông báo rõ trường nào phải nhập, hiển thị lỗi dễ hiểu, có thể kiểm tra sơ bộ chuỗi rỗng và định dạng.
- **API/ứng dụng:** xác thực nghiệp vụ, phân biệt trường thiếu với `NULL` tường minh, chuẩn hóa dữ liệu theo quy tắc, dùng tham số SQL.
- **DBMS:** bảo vệ `NOT NULL`, khóa, `UNIQUE`, `CHECK`, `FOREIGN KEY` cho mọi đường ghi; duy trì tính nguyên tử của lệnh và transaction theo cơ chế của sản phẩm.
- **Quan sát/vận hành:** theo dõi lỗi ràng buộc, biết nguồn ghi lỗi, quản lý thay đổi schema và dữ liệu lịch sử.

### 10.1. Thiếu thuộc tính trong JSON/API khác gửi `null`

Một API tạo học viên có thể nhận hai payload:

```json
{
  "learner_id": 3,
  "full_name": "Chi"
}
```

```json
{
  "learner_id": 3,
  "full_name": "Chi",
  "active": null
}
```

Nếu server ánh xạ payload đầu tiên thành lệnh `INSERT` **bỏ cột `active`**, `DEFAULT TRUE` có thể được áp dụng. Nếu ánh xạ payload thứ hai thành `active = NULL`, `NOT NULL` từ chối. **JSON `null`, trường không tồn tại và SQL `NULL` phải được xử lý rõ ở tầng chuyển đổi**; chúng không luôn có cùng hành vi.

Một số ORM có cách riêng khi giá trị `undefined`, `null` hoặc giá trị mặc định của object được gửi tới DBMS. Không dựa vào suy đoán: kiểm tra SQL được phát ra và dùng các ca kiểm thử có trường thiếu/`null`/giá trị hợp lệ.

### 10.2. Giá trị có mặt nhưng không chính xác

`NOT NULL` vẫn cho phép các chuỗi `'Không biết'`, `'N/A'` hay `'---'` vì đây là những giá trị không `NULL`. Nếu API gửi sai dữ liệu nghiệp vụ, ràng buộc không thể tự suy nghĩa “giá trị giả”. Tốt hơn nên thiết kế mô hình đúng: cho phép `NULL` khi thông tin thực sự chưa có, hoặc bổ sung trạng thái về lý do thiếu.

Ví dụ email trường học có thể chưa tồn tại; ép `NOT NULL` bằng cách lưu `'no-email@example.test'` cho mọi người làm sai quy tắc `UNIQUE` lẫn ý nghĩa dữ liệu.

## 11. Thêm `NOT NULL` vào bảng đã có dữ liệu

Khi mới triển khai, một thuộc tính có thể tùy chọn. Sau này, quy trình nghiệp vụ yêu cầu mọi học viên đều có email trường học. Nếu cột đang có `NULL`, không thể đơn giản đổi lược đồ mà bỏ qua dữ liệu hiện hữu.

### 11.1. Kiểm tra trước khi thay đổi

```sql
SELECT
    COUNT(*) AS all_learners,
    COUNT(*) FILTER (WHERE school_email IS NULL) AS missing_email
FROM learners;
```

`FILTER` trên aggregate là cú pháp được PostgreSQL hỗ trợ. Nếu kết quả `missing_email > 0`, áp dụng `ALTER COLUMN ... SET NOT NULL` sẽ thất bại vì dữ liệu đang vi phạm.

Cũng nên xem các giá trị trông như rỗng nhưng không `NULL`:

```sql
SELECT learner_id, full_name, school_email
FROM learners
WHERE school_email IS NULL
   OR btrim(school_email) = ''
ORDER BY learner_id;
```

`NULL` và chuỗi trống là hai trường hợp khác nhau; quy tắc mới “email có thật” có thể cần kiểm tra cả hai, tùy DBMS và nghiệp vụ.

### 11.2. Quy trình migration theo từng giai đoạn

Một quá trình an toàn về mặt nghiệp vụ:

1. **Chốt yêu cầu:** từ thời điểm nào email là bắt buộc? Có bản ghi lịch sử hoặc loại tài khoản ngoại lệ không?
2. **Cập nhật luồng ghi:** API/ứng dụng bắt đầu yêu cầu email hợp lệ cho những trường hợp phải có, ngăn dữ liệu mới bị thiếu.
3. **Xác định dữ liệu cũ:** thống kê hàng `NULL`, giá trị rỗng, dữ liệu sai định dạng và trùng sau chuẩn hóa.
4. **Bổ sung giá trị có cơ sở:** thu thập email thật hoặc chuyển bản ghi sang trạng thái/mô hình được phép thiếu. Không bịa email cho đủ `NOT NULL`.
5. **Chạy migration DBMS:** chỉ khi dữ liệu đáp ứng bất biến mới, thêm `NOT NULL`.
6. **Kiểm chứng và giám sát:** thử các thao tác tạo/sửa, kiểm tra lỗi, xác nhận các kênh ghi đều dùng quy tắc mới.

Ví dụ dưới đây **giả định đã xác minh** email `an@example.test` thuộc học viên 1, và học viên 3, 4 cũng đã cung cấp email thật trước khi chạy. Nó minh họa cú pháp, không phải hướng dẫn tự động tự đặt email không có thật:

```sql
BEGIN;

-- Chỉ dùng các email đã xác minh.
UPDATE learners SET school_email = 'an@example.test'
WHERE learner_id = 1;
UPDATE learners SET school_email = 'chi@example.test'
WHERE learner_id = 3;
UPDATE learners SET school_email = 'dung@example.test'
WHERE learner_id = 4;

-- Không còn hàng NULL thì có thể bật NOT NULL.
ALTER TABLE learners
    ALTER COLUMN school_email SET NOT NULL;

COMMIT;
```

Nếu vẫn còn một hàng `school_email IS NULL`, lệnh `ALTER TABLE` trên PostgreSQL không thành công. Với bảng lớn, đổi constraint có thể cần khóa và/hoặc quét kiểm tra dữ liệu, ảnh hưởng thời gian triển khai; cần thử trên khối lượng tương tự sản xuất, lên kế hoạch thay đổi và khả năng rollback. Không mặc định mọi DBMS có cùng cú pháp hay đặc điểm khóa.

**Bài học thiết kế:** việc thêm `NOT NULL` là thay đổi **hợp đồng dữ liệu** giữa ứng dụng và database. Migration không chỉ là sửa một dòng DDL; cần xử lý dữ liệu lịch sử và các luồng ghi đang chạy.

### 11.3. Hủy bỏ `NOT NULL` khi quy tắc thay đổi

PostgreSQL cho phép:

```sql
ALTER TABLE learners
    ALTER COLUMN school_email DROP NOT NULL;
```

Câu lệnh làm cột cho phép `NULL` trở lại; nó không tự xóa `UNIQUE` hoặc những ràng buộc riêng khác. Trong quá trình thực hành, chỉ dùng khi muốn quay về mô hình ban đầu; không tự động thay đổi hợp đồng dữ liệu sản xuất mà chưa thống nhất với các hệ liên quan.

## 12. Thiết kế mức bắt buộc phù hợp với vòng đời dữ liệu

Có ba kiểu yêu cầu thường gặp:

| Kiểu | Ví dụ | Cách bảo vệ phù hợp |
| --- | --- | --- |
| **Luôn bắt buộc** | ID, tên có ý nghĩa, ngày tạo hàng | `PRIMARY KEY` / `NOT NULL`; thêm `CHECK`/`DEFAULT` khi cần |
| **Có thể thiếu vĩnh viễn** | Email phụ, số điện thoại thứ hai, ghi chú | Nullable, xác định ý nghĩa `NULL`, kiểm tra nếu có giá trị |
| **Bắt buộc theo trạng thái** | Ngày giao khi đơn đã giao, điểm khi đã chấm | Nullable cộng ràng buộc theo trạng thái hoặc bảng riêng cho sự kiện |

Ví dụ đơn hàng:

```sql
CREATE TABLE deliveries (
    delivery_id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
           CHECK (status IN ('pending', 'delivered')),
    delivered_at TIMESTAMPTZ,
    CONSTRAINT delivered_needs_timestamp
        CHECK (status <> 'delivered' OR delivered_at IS NOT NULL)
);
```

Khi `status = 'pending'`, `delivered_at` có thể `NULL`. Khi `status = 'delivered'`, phải có timestamp. Một quy tắc mạnh hơn có thể cấm `delivered_at` trong trạng thái `pending` nếu đó là yêu cầu thực tế.

Không nên dùng một ngày giả như `1900-01-01` để “thỏa” `NOT NULL` khi đơn chưa giao. Ngày giả có thể lọt vào báo cáo thời gian giao hàng, thống kê và kho dữ liệu, tạo dữ liệu sai mà truy vấn không nhận ra.

## 13. `NOT NULL` trong chuẩn hóa, giao dịch và vận hành

### 13.1. Liên hệ với mô hình quan hệ và chuẩn hóa

Trong mô hình quan hệ, mỗi bảng mô tả một kiểu thực thể/sự kiện, mỗi cột mô tả thuộc tính. Ràng buộc `NOT NULL` giúp biểu diễn **tính bắt buộc của thuộc tính**, nhưng không tự giải quyết mọi bài toán thiết kế lược đồ.

Ví dụ bảng `enrollments` nên giữ `learner_id` là một khóa ngoại bắt buộc thay vì lưu lặp tên học viên. Nếu cần tên, truy vấn có thể `JOIN` sang `learners`. Cách này giảm trùng lặp dữ liệu và giúp việc đổi tên học viên không phải cập nhật mọi lượt đăng ký.

Ngược lại, một thuộc tính chỉ xuất hiện ở một vài nhóm đối tượng có thể không phù hợp với `NOT NULL` trên bảng tổng quát. Có thể tách một bảng chi tiết có khóa ngoại hoặc lưu thuộc tính linh hoạt theo nhu cầu truy vấn và ràng buộc. Quy tắc chọn bảng, kiểu dữ liệu và điều kiện bắt buộc phải bắt đầu từ ý nghĩa nghiệp vụ.

### 13.2. Liên hệ với transaction và đồng thời

Nếu hai tiến trình cùng sửa một hàng, `NOT NULL` vẫn bảo vệ quy tắc không `NULL` tại cột được ràng buộc. Tuy nhiên nó **không** bảo vệ mọi bất biến liên quan nhiều hàng hoặc nhiều bước.

Ví dụ cập nhật số lượng tồn kho cần cả điều kiện không âm, cập nhật có điều kiện và transaction:

```sql
-- Minh họa trên bảng tồn kho đã được thiết kế riêng.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 10
  AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

Câu lệnh giả định bảng `inventory` và các ràng buộc thích hợp đã có trong ứng dụng; nó **không chạy trên bộ bảng học viên của bài**. `NOT NULL` trên `stock_qty` chỉ chặn giá trị thiếu, chưa bảo đảm số lượng không âm hay hai người cùng mua món cuối cùng. Điều đó cần thiết kế thêm `CHECK`, cập nhật có điều kiện, xử lý số hàng trả về và transaction đúng.

### 13.3. Liên hệ với chỉ mục và truy vấn

Nếu cột bắt buộc không `NULL`, bộ tối ưu DBMS có thể dùng thông tin ràng buộc cho một số phép biến đổi truy vấn và ước lượng. Nhưng không nên khẳng định “thêm `NOT NULL` luôn làm truy vấn nhanh hơn”.

Chỉ mục cần được chọn theo mẫu lọc, `JOIN` và `ORDER BY` thực tế; `NOT NULL` phục vụ tính toàn vẹn, không tự thay thế chỉ mục. Khi cần cải thiện hiệu năng, hãy kiểm tra `EXPLAIN`/công cụ tương đương và đo trên dữ liệu có kích thước phù hợp.

### 13.4. Liên hệ với kho dữ liệu

Trong pipeline ETL/ELT, một trường được khai báo `NOT NULL` tại nguồn không có nghĩa mọi bảng trung gian và bảng phân tích luôn đã kiểm tra đầy đủ kiểu dữ liệu, lỗi nhập hoặc ánh xạ thiếu. Khi trộn nhiều nguồn, phải phân biệt giá trị chưa đến, giá trị không áp dụng và lỗi chất lượng dữ liệu.

Ví dụ nếu kho dữ liệu yêu cầu `event_date` luôn có, cần chính sách xử lý hàng sự kiện thiếu thời gian: từ chối, đưa vào bảng lỗi hoặc sửa bằng dữ liệu đáng tin cậy. Gán ngày hiện tại cho mọi sự kiện thiếu thời gian có thể tạo sai báo cáo. Ràng buộc ở nguồn giúp nhưng không thay thế kiểm tra chất lượng trên toàn tuyến.

## 14. Những nhầm lẫn phổ biến

| Nhầm lẫn | Giải thích chính xác |
| --- | --- |
| “`NOT NULL` bắt buộc người dùng phải gõ một giá trị.” | DBMS chỉ kiểm tra cột không chứa SQL `NULL`; `DEFAULT` hoặc identity có thể sinh giá trị. |
| “`NOT NULL` bảo đảm văn bản không rỗng.” | `''` hay `'   '` vẫn có thể hợp lệ; cần `CHECK`/validation theo nghiệp vụ. |
| “`0` và `FALSE` bị xem là thiếu.” | Đây là các giá trị có nghĩa, khác `NULL`. |
| “Có `DEFAULT` thì gửi `NULL` cũng được thay bằng mặc định.” | `NULL` tường minh thường không kích hoạt `DEFAULT`; nếu cột `NOT NULL` sẽ bị từ chối. |
| “`CHECK (quantity > 0)` tự cấm `NULL`.” | `CHECK` có thể chấp nhận `UNKNOWN`; cần `NOT NULL` nếu bắt buộc có số lượng. |
| “Khóa chính cần thêm `NOT NULL` mới bảo đảm định danh.” | `PRIMARY KEY` đã yêu cầu các cột khóa khác `NULL`. |
| “`UNIQUE` làm email bắt buộc.” | `UNIQUE` kiểm soát tính duy nhất, không mặc định cấm `NULL` trong mọi hệ. |
| “Khóa ngoại luôn bắt buộc có giá trị.” | FK nullable có thể biểu diễn chưa liên kết; thêm `NOT NULL` khi mọi hàng phải có tham chiếu. |
| “Nếu cột có thể thiếu lúc đầu thì sau này không thể yêu cầu bắt buộc.” | Có thể migration, nhưng phải làm sạch/điền dữ liệu thật và phối hợp ứng dụng trước khi đặt `NOT NULL`. |
| “Đặt `NOT NULL` cho mọi cột là thiết kế an toàn nhất.” | Các thuộc tính chỉ xuất hiện ở trạng thái hoặc loại thực thể nhất định có thể cần nullable hoặc mô hình khác. |
| “Một hàng không vi phạm `NOT NULL` tức là nghiệp vụ đã đúng.” | Vẫn cần kiểm tra miền giá trị, quan hệ, tính duy nhất và transaction. |
| “Client đã kiểm tra form nên DBMS không cần constraint.” | Có nhiều đường ghi ngoài form; constraint ở DBMS bảo vệ điểm lưu chung. |

## 15. Thực hành theo tình huống

Các bài dưới đây dựa trên các bảng `cohorts`, `learners` và `enrollments` được tạo ở mục 3, dữ liệu mẫu ở mục 3 và mục 5. Chạy trên cơ sở dữ liệu học tập riêng để tránh trùng tên và tránh ảnh hưởng dữ liệu thật.

### Bài 1 — Nhận diện giá trị bị cấm

Dự đoán kết quả của từng lệnh:

```sql
-- Lệnh A: tạo hàng hợp lệ.
INSERT INTO learners (learner_id, full_name, active)
VALUES (6, 'Hòa', FALSE);

-- Lệnh B: sai vì full_name NULL.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (7, NULL);

-- Lệnh C: sai vì tên toàn dấu cách.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (8, '   ');

-- Lệnh D: sai vì active NULL tường minh.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (9, 'Lan', NULL);
```

**Gợi ý đáp án:** A thành công vì `FALSE` không phải `NULL`. B bị `NOT NULL` từ chối. C bị `CHECK (btrim(full_name) <> '')` từ chối dù tên không `NULL`. D bị `active NOT NULL` từ chối, dù cột có `DEFAULT TRUE`.

### Bài 2 — So sánh bỏ cột và gửi `NULL`

Hai câu sau có giống nhau không?

```sql
-- Câu 1: dùng mặc định.
INSERT INTO learners (learner_id, full_name)
VALUES (10, 'Mai');

-- Câu 2: gửi giá trị NULL tường minh.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (11, 'Nam', NULL);
```

**Đáp án:** khác nhau. Câu 1 dùng `DEFAULT TRUE` cho `active`; câu 2 không tự dùng mặc định và bị từ chối.

### Bài 3 — `CHECK` có đủ không?

Tạo:

```sql
CREATE TABLE practice_scores (
    row_id BIGINT PRIMARY KEY,
    score INTEGER CHECK (score BETWEEN 0 AND 100)
);

INSERT INTO practice_scores VALUES
    (1, 70),
    (2, NULL);
```

Cả hai hàng có hợp lệ không? Muốn mọi hàng bắt buộc có điểm 0–100, cần thêm ràng buộc gì?

**Đáp án:** cả hai hợp lệ trên PostgreSQL; thêm `score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)`.

### Bài 4 — Ràng buộc bắt buộc theo trạng thái

Dùng bảng `enrollments` có hàng `501` đang `pending` và chưa có điểm:

```sql
-- Hợp lệ:
UPDATE enrollments
SET status = 'graded',
    grade_percent = 88
WHERE enrollment_id = 501;

-- Sai nếu cố gỡ điểm khi status vẫn graded:
-- UPDATE enrollments
-- SET grade_percent = NULL
-- WHERE enrollment_id = 501;
```

Vì sao lệnh thứ hai bị từ chối dù cột `grade_percent` không có `NOT NULL`?

**Đáp án:** `CHECK (status <> 'graded' OR grade_percent IS NOT NULL)` yêu cầu điểm khi trạng thái là `graded`.

### Bài 5 — Khóa chính, unique và khóa ngoại

Một lượt đăng ký được chèn với `learner_id = NULL` có hợp lệ không? Nếu `learner_id = 9999` nhưng không có học viên 9999 thì sao? Nếu hai học viên cùng thiếu email thì sao?

**Đáp án:** `learner_id = NULL` bị `NOT NULL` từ chối; tham chiếu 9999 không tồn tại bị FK từ chối; nhiều email `NULL` hợp lệ theo `UNIQUE` mặc định của PostgreSQL. Ba kết luận ứng với ba quy tắc khác nhau.

### Bài 6 — Kế hoạch migration

Giả sử tổ chức quyết định email bắt buộc cho học viên đang hoạt động, nhưng học viên chưa kích hoạt vẫn có thể chưa có email.

Có nên đặt `school_email NOT NULL` cho **toàn bảng** không? Hãy đề xuất `CHECK` theo cột `active` và quy trình xử lý dữ liệu hiện hữu.

**Gợi ý:** nếu quy tắc là “`active = TRUE` thì phải có email”, có thể dùng:

```sql
ALTER TABLE learners
ADD CONSTRAINT active_requires_email
CHECK (NOT active OR school_email IS NOT NULL);
```

**Lưu ý:** lệnh này chỉ áp dụng thành công khi mọi hàng hiện tại thỏa constraint; dữ liệu mẫu có học viên `active = TRUE` nhưng `school_email = NULL` nên trước tiên phải điều chỉnh dữ liệu/đúng trạng thái theo nghiệp vụ. Vì `active` có `NOT NULL`, biểu thức `NOT active OR school_email IS NOT NULL` không rơi vào `UNKNOWN` do `active` thiếu. Đề xuất không buộc tất cả học viên chưa kích hoạt phải có email.

### Bài 7 — Phân biệt dữ liệu trống và giá trị giả

Nếu tên học viên là `''`, `'   '`, `'Không rõ'` và `NULL`, điều kiện nào loại từng trường hợp? Cần làm gì khi nghiệp vụ không cho phép tên giả?

**Gợi ý:** `NOT NULL` chặn `NULL`; `CHECK (btrim(full_name) <> '')` chặn chuỗi rỗng/toàn dấu cách; giá trị `'Không rõ'` cần quy tắc nghiệp vụ/validation đặc biệt hoặc mô hình dữ liệu khác nếu thực sự thiếu tên.

### Bài 8 — Thiết kế bảng riêng

Một API lập lịch có bảng cuộc hẹn với `appointment_id`, `customer_id`, `scheduled_at`, `cancelled_at`, `status`, `notes`. Hãy quyết định cột nào bắt buộc, cột nào nullable và điều kiện nào phụ thuộc trạng thái. Nêu thêm ràng buộc FK/UNIQUE thích hợp.

**Tiêu chí:** không ép `cancelled_at NOT NULL` cho cuộc hẹn còn hiệu lực; một cuộc hẹn đã hủy thường phải có thời điểm hủy theo quy tắc nghiệp vụ. `customer_id` cần FK và có thể `NOT NULL` nếu mọi cuộc hẹn phải có khách. `notes` thường tùy chọn.

## 16. Checklist trước khi khai báo `NOT NULL`

Trước khi chốt lược đồ hoặc chuyển từ cột nullable sang bắt buộc, hãy xác nhận:

- [ ] Giá trị thật sự phải có **ở mọi hàng và mọi trạng thái áp dụng**?
- [ ] Nếu thông tin chưa có, có một trạng thái nghiệp vụ hợp lệ hay một mô hình bảng khác nên dùng không?
- [ ] Cột có cần `DEFAULT` hoặc giá trị sinh tự động? Giá trị mặc định có ý nghĩa nghiệp vụ không?
- [ ] Có cần chặn chuỗi rỗng, dấu cách, giá trị âm, sai định dạng hoặc giá trị giả bên cạnh `NULL` không?
- [ ] Có cần `PRIMARY KEY`, `UNIQUE` hay `FOREIGN KEY` để bảo vệ thêm tính duy nhất và quan hệ không?
- [ ] Nếu thêm ràng buộc vào bảng cũ, đã xử lý hàng `NULL`, dữ liệu sai và các đường ghi đang hoạt động chưa?
- [ ] Đã kiểm tra hành vi `INSERT` bỏ cột, gửi `NULL`, `UPDATE` đặt `NULL` và transaction khi lỗi chưa?
- [ ] Đã thử nghiệm theo DBMS đang dùng, kể cả các khác biệt về chuỗi rỗng, constraint và cú pháp migration chưa?

## 17. Tổng kết

**`NOT NULL` là cam kết rằng cột bắt buộc có một giá trị SQL không `NULL` trong mỗi hàng được lưu.** Nó bảo vệ tính đầy đủ tối thiểu của dữ liệu tại DBMS, kể cả khi có nhiều ứng dụng và đường ghi. Tuy nhiên, “có giá trị” không có nghĩa “đúng ý nghĩa”: chuỗi rỗng, dấu cách và giá trị giả cần quy tắc riêng.

Một thiết kế có trách nhiệm cần phối hợp:

1. **`NOT NULL`** cho thuộc tính luôn bắt buộc.
2. **`DEFAULT` hoặc identity** khi giá trị có thể được tạo hợp lệ mà người dùng không nhập trực tiếp.
3. **`CHECK` và kiểm tra kiểu** cho điều kiện miền giá trị hoặc bắt buộc theo trạng thái.
4. **`PRIMARY KEY`, `UNIQUE` và `FOREIGN KEY`** cho định danh, tính duy nhất và liên kết.
5. **Transaction, validation và migration** để duy trì bất biến qua cập nhật đồng thời và thay đổi yêu cầu.

Câu hỏi quan trọng nhất không phải “có nên đặt tất cả cột thành `NOT NULL`?”, mà là **“thuộc tính này bắt buộc tồn tại ở những bản ghi và những thời điểm nghiệp vụ nào, và quy tắc nào đủ để bảo vệ dữ liệu đúng?”**. Trả lời được câu hỏi đó sẽ giúp thiết kế cơ sở dữ liệu vừa chặt chẽ vừa phản ánh trung thực thực tế.
