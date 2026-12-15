# Trigger: thời điểm thực thi, lợi ích và rủi ro logic ẩn

Một hệ thống đăng ký lớp học cần ghi lại **ai đã đổi trạng thái đăng ký**, **đổi từ trạng thái nào sang trạng thái nào** và **thay đổi diễn ra khi nào**. Nếu mọi ứng dụng đều tự nhớ ghi nhật ký, chỉ cần một màn hình quản trị hoặc một tác vụ nhập dữ liệu quên bước đó là lịch sử sẽ thiếu.

Cơ sở dữ liệu có thể tự thực hiện một đoạn logic khi một sự kiện dữ liệu xảy ra. Cơ chế đó gọi là **trigger (bộ kích hoạt)**. Trigger cho phép gắn hành vi vào các sự kiện như thêm, sửa hoặc xóa hàng; tùy DBMS, trigger còn có thể chạy trước/sau câu lệnh hoặc thay thế thao tác trên một view.

Trigger hữu ích khi cần áp dụng một hành vi nhất quán tại tầng dữ liệu, nhưng cũng có thể tạo **logic ẩn**: một câu `INSERT` tưởng đơn giản lại âm thầm ghi thêm nhật ký, cập nhật bảng khác hoặc từ chối giao dịch. Vì vậy, cần hiểu rõ **thời điểm kích hoạt, phạm vi mỗi hàng hay mỗi câu lệnh, dữ liệu OLD/NEW, tác động giao dịch và cách kiểm thử** trước khi sử dụng.

Bài học thuộc chương **Đối tượng lược đồ** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng **PostgreSQL** làm hệ quản trị minh họa; cú pháp và hành vi trigger khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle Database và các DBMS khác.

Sau bài học, bạn có thể:

- Giải thích trigger là gì, gắn với sự kiện nào và chạy ở thời điểm nào.
- Phân biệt `BEFORE`, `AFTER`, `INSTEAD OF`, trigger theo hàng và trigger theo câu lệnh.
- Sử dụng `OLD` và `NEW` đúng ngữ cảnh để kiểm tra hoặc điều chỉnh dữ liệu.
- Viết trigger PostgreSQL để tự cập nhật thời điểm sửa và ghi lịch sử thay đổi.
- Phân biệt trigger với `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, default và logic ứng dụng.
- Nhận diện rủi ro về logic ẩn, đệ quy, thứ tự thực thi, giao dịch, truy cập đồng thời, hiệu năng và bảo mật.
- Quyết định khi nào nên dùng trigger, khi nào nên dùng ràng buộc, thủ tục, ứng dụng hoặc mô hình outbox.

## 1. Trigger là gì?

**Trigger** là một đối tượng lược đồ gắn với một bảng, view hoặc sự kiện được DBMS hỗ trợ. Khi sự kiện đã khai báo xảy ra, DBMS tự gọi trigger theo quy tắc đã định.

Ví dụ về các sự kiện:

- Một hàng mới được thêm vào `enrollments`.
- Trạng thái đăng ký được cập nhật.
- Một hàng bị xóa khỏi bảng.
- Một câu lệnh `TRUNCATE` làm rỗng bảng (đối với các DBMS hỗ trợ trigger cho sự kiện này).
- Một số DBMS còn hỗ trợ trigger ở cấp lược đồ hoặc cấp cơ sở dữ liệu cho các sự kiện DDL như tạo, sửa hoặc xóa đối tượng.

Trigger thường được dùng để:

- Ghi **audit log** (nhật ký thay đổi).
- Chuẩn hóa hoặc bổ sung giá trị trước khi lưu.
- Kiểm tra một quy tắc dữ liệu phức tạp.
- Duy trì dữ liệu tổng hợp hoặc bảng phụ trợ.
- Thực hiện logic khi ghi qua view.

Trigger không phải là một câu lệnh mà ứng dụng gọi trực tiếp như hàm thông thường. Ứng dụng thực hiện thao tác gây sự kiện; DBMS tự quyết định trigger tương ứng có được kích hoạt hay không.

### Trigger khác hàm thông thường thế nào?

Một hàm có thể được ứng dụng gọi rõ ràng:

```sql
SELECT calculate_discount(100000);
```

Một trigger được gọi **do một sự kiện**:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

Nếu có trigger `AFTER UPDATE` trên `enrollments`, DBMS tự gọi hàm trigger sau thao tác cập nhật theo phạm vi đã khai báo. Người viết câu `UPDATE` không cần gọi hàm audit bằng tay.

**Điểm cần nhớ:** trigger thường làm cho hành vi ghi dữ liệu có thêm tác động mà người đọc câu SQL không nhìn thấy ngay tại chỗ.

## 2. Những thành phần xác định cách trigger hoạt động

Khi đọc một định nghĩa trigger, hãy tìm sáu yếu tố:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Đối tượng** | Trigger gắn với bảng, view hay sự kiện nào? | `ON enrollments` |
| **Sự kiện** | Thao tác nào kích hoạt? | `INSERT`, `UPDATE`, `DELETE` |
| **Thời điểm** | Chạy trước, sau hay thay thế thao tác? | `BEFORE`, `AFTER`, `INSTEAD OF` |
| **Phạm vi** | Một lần cho mỗi hàng hay mỗi câu lệnh? | `FOR EACH ROW`, `FOR EACH STATEMENT` |
| **Điều kiện** | Có cần lọc trường hợp kích hoạt không? | `WHEN (OLD.status IS DISTINCT FROM NEW.status)` |
| **Hàm xử lý** | Logic nào được chạy? | `EXECUTE FUNCTION audit_status_change()` |

Một định nghĩa trigger chỉ có ý nghĩa khi đọc **toàn bộ các yếu tố**, không chỉ nhìn tên trigger.

Ví dụ một trigger `AFTER UPDATE` có thể chạy một lần cho từng hàng, trong khi một trigger khác cùng sự kiện chạy một lần cho toàn câu lệnh. Hai trigger có tác động và chi phí rất khác nhau.

## 3. Ba thời điểm: BEFORE, AFTER và INSTEAD OF

PostgreSQL cung cấp ba thời điểm kích hoạt chính cho trigger dữ liệu.

### 3.1. BEFORE: trước khi thao tác ghi hàng hoàn tất

`BEFORE` trigger chạy trước khi DBMS thực hiện thao tác hàng tương ứng. Trigger có thể:

- Kiểm tra dữ liệu mới.
- Chuẩn hóa hoặc thay đổi các trường của hàng sắp ghi.
- Từ chối hàng bằng cách phát sinh lỗi.
- Trong trigger theo hàng của PostgreSQL, trả `NULL` để bỏ qua thao tác đối với hàng đó.

Ví dụ: tự gán `updated_at` trước khi lưu hàng:

```sql
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_students_set_updated_at
BEFORE UPDATE ON students
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
```

Khi một hàng `students` được cập nhật, trigger đặt `NEW.updated_at` thành thời điểm bắt đầu câu lệnh hiện tại rồi trả `NEW` để DBMS tiếp tục lưu hàng đã điều chỉnh.

### 3.2. AFTER: sau khi thao tác hàng/câu lệnh đã diễn ra

`AFTER` trigger chạy sau sự kiện tương ứng. Nó phù hợp với các việc cần biết thao tác đã tạo ra trạng thái hàng nào, ví dụ:

- Ghi nhật ký thay đổi.
- Cập nhật bảng phụ trợ.
- Ghi nhận sự kiện nghiệp vụ vào bảng outbox.
- Kiểm tra hoặc xử lý kết quả sau thao tác.

Ví dụ: sau khi trạng thái đăng ký thay đổi, ghi một hàng vào bảng audit. Phần thực hành đầy đủ nằm ở mục 8.

**Lưu ý:** `AFTER` không có nghĩa dữ liệu đã được commit và mọi giao dịch khác đều nhìn thấy. Trong PostgreSQL, trigger vẫn chạy trong giao dịch của câu lệnh; nếu giao dịch bị rollback, thao tác và các bản ghi audit do trigger tạo ra cũng bị rollback.

### 3.3. INSTEAD OF: thay thế thao tác trên view

`INSTEAD OF` thường dùng với **view** khi cần định nghĩa cách một thao tác `INSERT`, `UPDATE` hoặc `DELETE` trên view được chuyển thành thao tác trên các bảng cơ sở.

Ví dụ một view kết hợp học viên và thông tin liên hệ có thể không tự cập nhật được theo cách mong muốn. Trigger `INSTEAD OF` có thể nhận thao tác trên view rồi ghi vào các bảng phù hợp.

Trong PostgreSQL, `INSTEAD OF` trigger là trigger **theo hàng** trên view. Nó cần trả `NEW` nếu hàng được xử lý hoặc `NULL` nếu hàng không được xử lý theo logic trigger.

Đây là tính năng nâng cao; không nên dùng view trigger chỉ để che giấu một mô hình dữ liệu khó hiểu.

### So sánh ba thời điểm

| Thời điểm | Mục đích thường gặp | Có thể thay đổi NEW? | Trường hợp tiêu biểu |
| --- | --- | --- | --- |
| `BEFORE` | Kiểm tra, chuẩn hóa hoặc điều chỉnh hàng trước khi ghi. | Có, trong trigger theo hàng phù hợp. | Gán `updated_at`, chuẩn hóa mã. |
| `AFTER` | Ghi nhận hoặc xử lý dựa trên thay đổi đã diễn ra. | Không dùng để sửa hàng gốc qua `NEW`; cần câu lệnh khác nếu muốn cập nhật bảng. | Audit, outbox, bảng phụ trợ. |
| `INSTEAD OF` | Thực hiện thao tác thay thế trên view. | Có thể tạo/chỉnh hàng được xử lý qua view. | View cập nhật được thông qua trigger. |

## 4. Trigger theo hàng và trigger theo câu lệnh

Ngoài thời điểm, cần xác định trigger chạy **bao nhiêu lần**.

### 4.1. Trigger theo hàng (FOR EACH ROW)

Trigger được gọi cho **mỗi hàng bị tác động**.

Nếu một câu lệnh cập nhật 100 hàng và có trigger `FOR EACH ROW`, trigger có thể được gọi 100 lần.

Ví dụ:

```sql
CREATE TRIGGER trg_students_set_updated_at
BEFORE UPDATE ON students
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
```

Nếu câu `UPDATE` sửa ba học viên, hàm trigger chạy cho từng hàng và mỗi hàng có `NEW` riêng.

### 4.2. Trigger theo câu lệnh (FOR EACH STATEMENT)

Trigger được gọi **một lần cho toàn câu lệnh**, bất kể câu lệnh tác động bao nhiêu hàng. Trong PostgreSQL, trigger theo câu lệnh còn chạy khi câu lệnh không tác động hàng nào.

Ví dụ khung trigger:

```sql
CREATE OR REPLACE FUNCTION log_student_update_statement()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE NOTICE 'Một câu lệnh UPDATE đã chạy trên students';
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_students_update_statement
AFTER UPDATE ON students
FOR EACH STATEMENT
EXECUTE FUNCTION log_student_update_statement();
```

Trigger này không có `OLD`/`NEW` cho từng hàng. Nó chỉ biết **sự kiện câu lệnh** đã xảy ra; muốn biết tập hàng cụ thể đã thay đổi, PostgreSQL có cơ chế transition tables trong một số loại trigger `AFTER` phù hợp.

### 4.3. So sánh

| Tiêu chí | Theo hàng | Theo câu lệnh |
| --- | --- | --- |
| Số lần chạy | Một lần mỗi hàng bị tác động. | Một lần mỗi câu lệnh. |
| Dữ liệu `OLD`/`NEW` | Có bản ghi hiện tại tương ứng. | Không có một cặp hàng đơn lẻ. |
| Hợp với | Điều chỉnh từng hàng, audit chi tiết từng bản ghi. | Ghi nhận sự kiện theo câu lệnh, xử lý tập thay đổi. |
| Chi phí | Có thể tăng đáng kể khi cập nhật hàng loạt. | Ít lần gọi hơn, nhưng không tự cung cấp chi tiết từng hàng. |
| PostgreSQL | Hỗ trợ `FOR EACH ROW`. | Hỗ trợ `FOR EACH STATEMENT`. |

**Không nhầm:** `FOR EACH STATEMENT` không có nghĩa chỉ chạy khi câu lệnh thực sự thay đổi ít nhất một hàng. Với PostgreSQL, statement-level trigger chạy khi sự kiện câu lệnh được thực hiện, kể cả khi không có hàng phù hợp.

## 5. Các sự kiện kích hoạt thường gặp

Trigger dữ liệu thường gắn với một hoặc nhiều sự kiện:

- `INSERT`: thêm hàng.
- `UPDATE`: sửa hàng; PostgreSQL còn hỗ trợ `UPDATE OF column_name` để giới hạn theo danh sách cột được nêu trong phần `SET`.
- `DELETE`: xóa hàng.
- `TRUNCATE`: làm rỗng bảng nhanh; PostgreSQL chỉ hỗ trợ trigger `TRUNCATE` ở mức câu lệnh.

Ví dụ trigger cho nhiều sự kiện:

```sql
CREATE TRIGGER trg_enrollments_change_audit
AFTER INSERT OR UPDATE OR DELETE ON enrollments
FOR EACH ROW
EXECUTE FUNCTION audit_enrollment_change();
```

Hàm trigger cần xử lý riêng từng trường hợp:

- Với `INSERT`, thường đọc `NEW`.
- Với `UPDATE`, thường so sánh `OLD` và `NEW`.
- Với `DELETE`, thường đọc `OLD`.

Không thể giả định mọi biến bản ghi đều có ý nghĩa trong mọi sự kiện. Trong PostgreSQL, `OLD` không có hàng cũ cho `INSERT`; `NEW` không có hàng mới cho `DELETE`.

### UPDATE OF column: cột được nêu trong SET

Ví dụ:

```sql
CREATE TRIGGER trg_enrollments_status_audit
AFTER UPDATE OF status ON enrollments
FOR EACH ROW
EXECUTE FUNCTION audit_enrollment_status();
```

Trigger được xem xét khi câu lệnh `UPDATE` có liệt kê cột `status` trong danh sách cập nhật. Điều đó **không tự chứng minh giá trị đã thay đổi**.

Ví dụ:

```sql
UPDATE enrollments
SET status = status
WHERE enrollment_id = 501;
```

Cột `status` vẫn được nêu trong `SET` dù giá trị cũ và mới bằng nhau. Nếu chỉ muốn ghi audit khi giá trị thật sự khác, hãy dùng điều kiện `WHEN` hoặc so sánh `OLD`/`NEW` trong hàm.

## 6. OLD và NEW: đọc trạng thái trước và sau

Trong trigger theo hàng của PostgreSQL:

- `OLD` là hàng **trước thao tác** đối với `UPDATE` và `DELETE`.
- `NEW` là hàng **mới** đối với `INSERT` và `UPDATE`.
- Với `DELETE`, không có `NEW` vì hàng đang bị xóa.
- Với `INSERT`, không có `OLD` vì chưa có hàng trước đó.

| Sự kiện | OLD | NEW |
| --- | --- | --- |
| `INSERT` | Không có hàng cũ. | Hàng sắp được thêm. |
| `UPDATE` | Hàng trước cập nhật. | Hàng mới sau cập nhật. |
| `DELETE` | Hàng sắp bị xóa. | Không có hàng mới. |

### Ví dụ: không cho sức chứa âm

```sql
CREATE OR REPLACE FUNCTION validate_class_capacity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.capacity <= 0 THEN
        RAISE EXCEPTION
            'Sức chứa phải lớn hơn 0, giá trị nhận được: %',
            NEW.capacity;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_class_capacity_positive
BEFORE INSERT OR UPDATE OF capacity ON class_offerings
FOR EACH ROW
EXECUTE FUNCTION validate_class_capacity();
```

Trigger đọc giá trị `NEW.capacity` trước khi hàng được ghi. Nếu giá trị không hợp lệ, `RAISE EXCEPTION` làm thao tác thất bại.

Tuy nhiên, quy tắc này **nên được khai báo bằng `NOT NULL` và `CHECK`** nếu chỉ là điều kiện trên một hàng:

```sql
capacity INTEGER NOT NULL CHECK (capacity > 0)
```

Dùng trigger cho ví dụ này chỉ để minh họa `NEW`, không phải lựa chọn thiết kế ưu tiên. Ràng buộc khai báo rõ ràng hơn, dễ kiểm tra hơn và thường được DBMS tối ưu tốt hơn.

## 7. Trigger BEFORE UPDATE tự cập nhật updated_at

Một trường hợp thường gặp là mỗi lần sửa hàng, cột `updated_at` phải phản ánh thời điểm sửa gần nhất.

Tạo bảng ví dụ:

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Tạo hàm trigger:

```sql
CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;
```

Gắn hàm vào sự kiện:

```sql
CREATE TRIGGER trg_student_profiles_touch
BEFORE UPDATE ON student_profiles
FOR EACH ROW
EXECUTE FUNCTION touch_updated_at();
```

Thử cập nhật:

```sql
UPDATE student_profiles
SET display_name = 'Tên mới'
WHERE student_id = 101;

SELECT student_id, display_name, updated_at
FROM student_profiles
WHERE student_id = 101;
```

`updated_at` được cập nhật tự động. Ứng dụng không phải tự nhớ thêm cột này vào mọi câu `UPDATE`.

### Vì sao dùng statement_timestamp()?

Trong PostgreSQL:

- `CURRENT_TIMESTAMP`/`transaction_timestamp()` phản ánh thời điểm bắt đầu **giao dịch**.
- `statement_timestamp()` phản ánh thời điểm bắt đầu **câu lệnh hiện tại**.
- `clock_timestamp()` đọc thời gian thực tại thời điểm hàm được gọi và có thể thay đổi ngay trong cùng câu lệnh.

Chọn hàm nào tùy ý nghĩa cần lưu. Với nhiều hàng cập nhật trong cùng một câu lệnh, `statement_timestamp()` cho cùng mốc thời gian của câu lệnh; `clock_timestamp()` có thể khác giữa các lần gọi.

**Lưu ý:** Trigger này chạy khi câu `UPDATE` tác động hàng, kể cả khi giá trị `display_name` được gán lại bằng chính giá trị cũ. Nếu chỉ muốn cập nhật thời gian khi một số cột thật sự thay đổi, thêm điều kiện `WHEN` hoặc so sánh `OLD` và `NEW`.

## 8. Trigger AFTER UPDATE ghi lịch sử thay đổi

Audit log giúp trả lời: trạng thái đăng ký đã đổi như thế nào? Ai thực hiện theo vai trò DB? Thay đổi xảy ra lúc nào?

Giả sử có bảng:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled', 'completed'))
);
```

Bảng audit:

```sql
CREATE TABLE enrollment_status_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    old_status VARCHAR(12),
    new_status VARCHAR(12),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    changed_by TEXT NOT NULL DEFAULT CURRENT_USER
);
```

Bảng audit ở đây cố ý **không khai báo FK tới `enrollments`** để lịch sử có thể tồn tại ngay cả khi chính sách lưu trữ cho phép xóa bản ghi đăng ký. Trong hệ thống thật, hãy chọn chính sách lưu trữ và liên kết lịch sử theo yêu cầu kiểm toán; có thể dùng FK `RESTRICT`, lưu snapshot hoặc thiết kế bảng sự kiện riêng.

Hàm trigger:

```sql
CREATE OR REPLACE FUNCTION audit_enrollment_status()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO enrollment_status_audit (
        enrollment_id,
        old_status,
        new_status
    )
    VALUES (
        OLD.enrollment_id,
        OLD.status,
        NEW.status
    );

    RETURN NEW;
END;
$$;
```

Định nghĩa trigger:

```sql
CREATE TRIGGER trg_enrollments_status_audit
AFTER UPDATE OF status ON enrollments
FOR EACH ROW
WHEN (OLD.status IS DISTINCT FROM NEW.status)
EXECUTE FUNCTION audit_enrollment_status();
```

Thử:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

Nếu trạng thái thực sự đổi, trigger ghi một hàng audit gồm trạng thái cũ, trạng thái mới, thời điểm và vai trò DB thực hiện.

### Vì sao dùng IS DISTINCT FROM?

So sánh thông thường với `NULL` có thể trả `UNKNOWN`. `IS DISTINCT FROM` trong PostgreSQL cung cấp phép so sánh null-safe:

- Hai giá trị bằng nhau, kể cả cả hai cùng `NULL`, thì không khác.
- Một bên `NULL`, một bên có giá trị thì khác.
- Hai giá trị khác nhau thì khác.

Trong ví dụ `status` là `NOT NULL`, nhưng cách viết này vẫn thể hiện rõ ý định và hữu ích với cột có thể thiếu giá trị.

### Audit trong trigger có tính nguyên tử không?

Có. Lệnh cập nhật đăng ký và lệnh thêm audit chạy trong **cùng giao dịch**. Nếu lệnh thêm audit thất bại, cập nhật gốc cũng không thể hoàn tất như một giao dịch thành công. Nếu giao dịch bị rollback, cả hai thay đổi đều bị hoàn tác.

Điều này hữu ích khi yêu cầu là **không bao giờ cập nhật trạng thái mà thiếu audit**. Nhưng nó cũng có nghĩa bảng audit hoặc trigger bị lỗi có thể làm luồng cập nhật chính thất bại. Đây là đánh đổi cần chủ động chấp nhận.

## 9. Trigger theo câu lệnh và transition tables trong PostgreSQL

Trigger theo hàng có `OLD`/`NEW` cho từng hàng. Nếu một câu lệnh cập nhật hàng nghìn bản ghi và muốn xử lý **tập hàng thay đổi**, PostgreSQL hỗ trợ **transition relations** (bảng chuyển tiếp) trong một số `AFTER` trigger theo câu lệnh.

Ví dụ khái niệm:

```sql
CREATE OR REPLACE FUNCTION log_updated_enrollments()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO enrollment_update_batches (
        enrollment_id,
        new_status
    )
    SELECT enrollment_id, status
    FROM new_rows;

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_enrollments_update_batch
AFTER UPDATE ON enrollments
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION log_updated_enrollments();
```

Ví dụ này giả định đã có bảng `enrollment_update_batches` với các cột phù hợp. `new_rows` là transition table chứa những hàng mới của câu lệnh cập nhật; nó không phải tên bảng lưu trữ lâu dài.

Transition tables có các giới hạn theo DBMS và loại trigger. Trong PostgreSQL, chúng được dùng với `AFTER` trigger phù hợp; không được tùy tiện ghép với mọi dạng trigger hoặc `UPDATE OF column` như ví dụ trigger theo hàng ở mục 5.

Nếu cần so sánh trạng thái cũ và mới của cả tập hàng, PostgreSQL có thể khai báo cả `OLD TABLE` và `NEW TABLE` trong một trigger statement-level phù hợp. Hãy kiểm tra tài liệu phiên bản PostgreSQL đang chạy trước khi chọn cú pháp chi tiết.

**Chỉ dùng statement-level trigger khi xử lý theo tập thực sự có lợi.** Một hàm trigger phức tạp dùng transition tables có thể khó hiểu hơn một truy vấn hoặc thủ tục được gọi tường minh.

## 10. Trigger và ràng buộc dữ liệu: chọn đúng công cụ

Không nên dùng trigger cho mọi điều kiện. SQL đã có nhiều cơ chế khai báo trực tiếp.

| Nhu cầu | Cơ chế thường ưu tiên | Ví dụ |
| --- | --- | --- |
| Một cột không được thiếu | `NOT NULL` | `full_name NOT NULL` |
| Giá trị phải duy nhất | `PRIMARY KEY` hoặc `UNIQUE` | `UNIQUE(email)` |
| Giá trị phải tham chiếu hàng tồn tại | `FOREIGN KEY` | `student_id REFERENCES students` |
| Điều kiện trên một hàng | `CHECK` | `capacity > 0` |
| Giá trị mặc định khi không truyền | `DEFAULT` | `created_at DEFAULT CURRENT_TIMESTAMP` |
| Ghi audit khi thay đổi | Trigger hoặc ứng dụng/thủ tục có kiểm soát | Lưu `OLD.status`, `NEW.status` |
| Logic nhiều bước được gọi có chủ đích | Stored procedure hoặc transaction trong ứng dụng | Đăng ký lớp và ghi nhận thanh toán |
| Tích hợp gửi email/sự kiện ngoài DB | Outbox + worker hoặc message broker | Gửi thông báo sau commit |

### Vì sao ràng buộc thường tốt hơn trigger?

- Ràng buộc khai báo **ý định** rõ ràng ngay trong lược đồ.
- DBMS có thể áp dụng cơ chế tối ưu và kiểm tra toàn vẹn phù hợp.
- Người đọc schema nhìn thấy điều kiện mà không phải tìm hàm trigger ẩn.
- Các công cụ migration, ORM và kiểm thử thường nhận diện ràng buộc dễ hơn.

Ví dụ, điều kiện `capacity > 0` nên viết:

```sql
ALTER TABLE class_offerings
ADD CONSTRAINT ck_class_offerings_capacity_positive
CHECK (capacity > 0);
```

Không cần viết trigger chỉ để kiểm tra một điều kiện đơn giản trên cùng hàng.

### Khi nào trigger hợp lý?

Trigger có thể phù hợp khi:

- Một bất biến phải được bảo vệ cho **mọi đường ghi vào database**, kể cả ứng dụng, tác vụ ETL và công cụ quản trị.
- Cần ghi audit ở một điểm tập trung.
- Cần xử lý dữ liệu theo hàng trước khi ghi và ràng buộc khai báo không đủ.
- Cần ánh xạ thao tác ghi qua view.
- Có yêu cầu kỹ thuật rõ ràng về bảng phụ trợ hoặc transition table.

Dù vậy, trigger vẫn cần được tài liệu hóa, kiểm thử và theo dõi như một phần quan trọng của logic ứng dụng.

## 11. Trigger không tự giải quyết tranh chấp đồng thời

Một lỗi thiết kế phổ biến là viết trigger kiểm tra số chỗ còn lại bằng cách đếm đăng ký hiện có:

```text
Nếu số đăng ký active >= capacity:
    từ chối
Ngược lại:
    cho phép INSERT
```

Nghe hợp lý, nhưng **hai giao dịch đồng thời** có thể cùng đọc thấy một chỗ còn trống:

1. Giao dịch A kiểm tra và thấy còn một chỗ.
2. Giao dịch B cũng kiểm tra và thấy còn một chỗ.
3. A thêm đăng ký.
4. B thêm đăng ký.
5. Lớp có thể vượt sức chứa.

Đặt phép đếm vào trigger không tự động loại bỏ race condition. Trigger chỉ là nơi chạy logic; nó không thay thế khóa, mức cô lập hoặc ràng buộc thích hợp.

### Hướng xử lý

Tùy mô hình, có thể:

- Khóa hàng lớp bằng `SELECT ... FOR UPDATE` trong cùng giao dịch trước khi đếm và thêm đăng ký, để các yêu cầu cho cùng lớp được tuần tự hóa.
- Duy trì bộ đếm chỗ bằng một câu `UPDATE` có điều kiện và kiểm tra số hàng được cập nhật.
- Dùng mức cô lập giao dịch phù hợp và xử lý retry khi gặp serialization failure.
- Thiết kế ràng buộc duy nhất cho các trường hợp trùng có thể biểu diễn bằng `UNIQUE`.

Nếu dùng trigger để thực hiện quy trình cấp chỗ, phải bảo đảm **mọi đường ghi** liên quan đến đăng ký và thay đổi sức chứa đều tuân thủ cùng chiến lược khóa. Kiểm thử bằng nhiều phiên kết nối đồng thời, không chỉ chạy từng câu lệnh tuần tự.

## 12. Trigger chạy trong giao dịch: lợi ích và giới hạn

Trong PostgreSQL, trigger được kích hoạt bởi câu lệnh ghi và chạy trong **ngữ cảnh giao dịch** của thao tác đó.

Sơ đồ:

```mermaid
flowchart TD
    A["Ứng dụng gửi UPDATE enrollments"]
    B["DBMS bắt đầu xử lý câu lệnh"]
    C["BEFORE trigger nếu có"]
    D["Thực hiện cập nhật hàng"]
    E["AFTER trigger nếu có"]
    F["Câu lệnh hoàn tất"]
    G["COMMIT giao dịch"]
    H["ROLLBACK nếu có lỗi"]
    A --> B --> C --> D --> E --> F --> G
    C --> H
    D --> H
    E --> H
```

Nếu trigger phát sinh lỗi, thao tác đang thực hiện bị thất bại và giao dịch có thể phải rollback. Điều này bảo vệ tính nguyên tử cho các thay đổi bên trong DBMS.

### Không gửi email trực tiếp từ trigger

Giả sử trigger gọi một dịch vụ email bên ngoài ngay khi đăng ký lớp. Có vấn đề:

- Email có thể gửi thành công nhưng giao dịch DB sau đó rollback.
- Giao dịch có thể commit nhưng dịch vụ email thất bại.
- Retry có thể gửi email hai lần.
- Kết nối ngoài có thể giữ giao dịch và khóa lâu hơn.

Một thiết kế thường an toàn hơn là **transactional outbox**:

1. Trong cùng giao dịch với đăng ký, ghi một hàng vào bảng `outbox_events`.
2. Giao dịch commit; đăng ký và sự kiện outbox cùng tồn tại hoặc cùng rollback.
3. Một worker riêng đọc outbox, gửi thông báo tới hệ thống ngoài.
4. Worker đánh dấu đã xử lý và có cơ chế retry/idempotency.

Trigger có thể ghi hàng outbox nếu đó là lựa chọn kiến trúc phù hợp, nhưng **không nên biến trigger thành nơi thực hiện mạng, email hoặc quy trình kéo dài**.

## 13. Rủi ro logic ẩn: câu lệnh đơn giản có thể gây nhiều tác động

Giả sử một lập trình viên đọc:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

Người đó có thể nghĩ chỉ có một cột trong một hàng được sửa. Nhưng các trigger có thể đồng thời:

- Ghi audit.
- Cập nhật số chỗ còn lại.
- Thêm sự kiện outbox.
- Gửi thông báo (nếu thiết kế sai và gọi dịch vụ ngoài).
- Cập nhật bảng thống kê hoặc trạng thái lớp.

Nếu không biết trigger tồn tại, rất khó giải thích vì sao một câu lệnh gây ra nhiều ghi dữ liệu.

### Các rủi ro thường gặp

| Rủi ro | Biểu hiện | Hậu quả |
| --- | --- | --- |
| **Side effect ẩn** | `INSERT` một bảng làm đổi bảng khác. | Người bảo trì khó lần theo tác động. |
| **Đệ quy** | Trigger cập nhật lại bảng đang kích hoạt chính nó. | Gọi lặp, lỗi sâu hoặc vòng lặp logic. |
| **Trigger chạy nhiều lần** | Cả trigger theo hàng và theo câu lệnh cùng được gắn. | Audit hoặc bộ đếm bị ghi lặp. |
| **Thứ tự phụ thuộc** | Nhiều trigger cùng timing/event thay đổi dữ liệu. | Kết quả khó đoán nếu không biết quy tắc DBMS. |
| **Tác động dây chuyền** | FK cascade kích hoạt thêm thao tác. | Một thao tác xóa có thể dẫn đến nhiều trigger khác. |
| **Khó kiểm thử** | Test chỉ gọi hàm ứng dụng mà không xét trigger. | Bỏ sót side effect hoặc rollback. |
| **Chi phí ghi** | Mỗi hàng ghi kéo theo nhiều lần xử lý. | Câu lệnh hàng loạt chậm hơn đáng kể. |
| **Phụ thuộc DBMS** | Logic dựa vào cú pháp riêng. | Khó chuyển hệ quản trị hoặc chạy test đa DBMS. |

Trigger có thể làm hệ thống nhất quán hơn, nhưng nếu tạo ra quá nhiều hành vi ngầm, chi phí bảo trì sẽ tăng.

## 14. Đệ quy và trigger kích hoạt lẫn nhau

Một trigger có thể phát sinh câu lệnh `UPDATE`/`INSERT` khác. Câu lệnh mới có thể kích hoạt trigger khác, kể cả trigger trên chính bảng ban đầu.

Ví dụ lỗi khái niệm:

```text
AFTER UPDATE ON students
  -> UPDATE students SET updated_at = ...
      -> trigger AFTER UPDATE trên students chạy lại
          -> UPDATE students ...
              -> tiếp tục lặp
```

Cách tránh:

- Nếu chỉ cần sửa `NEW` trước khi lưu, ưu tiên `BEFORE UPDATE` và gán trực tiếp `NEW.updated_at`.
- Tránh viết trigger `AFTER` cập nhật lại cùng hàng chỉ để chỉnh cột mà có thể chỉnh trong `BEFORE`.
- Vẽ rõ chuỗi trigger giữa các bảng.
- Kiểm thử các đường ghi có thể kích hoạt lẫn nhau.
- Nếu có điều kiện dừng, viết điều kiện theo **thay đổi thực tế**, không chỉ dựa vào cờ tùy tiện.

PostgreSQL cung cấp hàm `pg_trigger_depth()` để chẩn đoán độ sâu lồng trigger, nhưng dùng hàm này để che một vòng lặp thiết kế thường không phải giải pháp tốt. Hãy sửa nguyên nhân tạo đệ quy trước.

## 15. Thứ tự thực thi nhiều trigger

Một bảng có thể có nhiều trigger cho cùng một sự kiện. Ví dụ:

- Một trigger `BEFORE UPDATE` chuẩn hóa mã.
- Một trigger `BEFORE UPDATE` cập nhật thời gian.
- Một trigger `AFTER UPDATE` ghi audit.

Khi nhiều trigger cùng timing và sự kiện, thứ tự chạy có thể phụ thuộc DBMS.

**Trong PostgreSQL**, các trigger cùng loại được gọi theo **thứ tự tên trigger theo bảng chữ cái**. Vì vậy đặt tên có thể ảnh hưởng thứ tự. Không nên mặc định quy tắc này đúng ở mọi DBMS.

Nếu hai trigger cùng thay đổi `NEW.code`, kết quả cuối có thể phụ thuộc thứ tự gọi. Cách tốt hơn thường là hợp nhất những bước có quan hệ chặt vào một hàm `BEFORE` rõ ràng hoặc thiết kế sao cho thứ tự không làm thay đổi kết quả.

Đối với hệ thống có nhiều trigger, hãy lập danh sách:

| Trigger | Sự kiện | Timing | Granularity | Tác động |
| --- | --- | --- | --- | --- |
| `trg_students_normalize` | `INSERT`, `UPDATE` | `BEFORE` | `ROW` | Chuẩn hóa mã |
| `trg_students_touch` | `UPDATE` | `BEFORE` | `ROW` | Gán `updated_at` |
| `trg_students_audit` | `UPDATE` | `AFTER` | `ROW` | Ghi audit |

Bảng này giúp người đọc hiểu **các tác động thực tế** mà không phải dò từng file migration trước khi sửa một cột.

## 16. Trigger và thao tác xóa dây chuyền (cascade)

Khóa ngoại có thể dùng các hành động như `ON DELETE CASCADE`. Khi xóa hàng cha, DBMS có thể xóa các hàng con liên quan.

Ví dụ:

```sql
FOREIGN KEY (course_id)
REFERENCES courses(course_id)
ON DELETE CASCADE
```

Nếu có trigger trên bảng con `enrollments`, cần hiểu thao tác cascade có thể tạo ra những sự kiện xóa và kích hoạt logic liên quan theo hành vi của DBMS. PostgreSQL kích hoạt trigger tương ứng cho các thao tác do hành động tham chiếu tạo ra.

Đây là lý do cần thận trọng khi kết hợp:

- `ON DELETE CASCADE`.
- Trigger audit.
- Trigger cập nhật bộ đếm.
- Trigger trên nhiều bảng liên kết.

Nếu mục tiêu là **giữ lịch sử đăng ký**, cascade xóa vật lý có thể trái với yêu cầu nghiệp vụ. Có thể cần chặn xóa, xóa mềm hoặc lưu audit/snapshot theo chính sách rõ ràng.

## 17. Hiệu năng: trigger làm tăng chi phí của thao tác ghi

Mỗi trigger bổ sung công việc cho lệnh ghi. Trigger theo hàng đặc biệt có thể gây chi phí khi cập nhật nhiều hàng.

Ví dụ:

```sql
UPDATE students
SET is_active = FALSE
WHERE registered_at < TIMESTAMPTZ '2020-01-01 00:00:00+07:00';
```

Nếu câu lệnh ảnh hưởng 100.000 hàng và có ba trigger `FOR EACH ROW`, DBMS có thể phải thực hiện tới hàng trăm nghìn lần gọi hàm trigger, chưa tính các câu lệnh phụ trong hàm.

Các cách kiểm soát:

- Chỉ kích hoạt khi cần: `UPDATE OF status`, `WHEN (...)`.
- Tránh truy vấn lại bảng lớn cho mỗi hàng nếu có thể xử lý theo tập.
- Dùng statement-level trigger và transition tables khi phù hợp với PostgreSQL.
- Đặt chỉ mục cho các truy vấn mà trigger thực hiện nếu đo đạc cho thấy cần.
- Tránh gọi hàm đắt tiền hoặc dịch vụ ngoài trong mỗi lần kích hoạt.
- Đo hiệu năng với khối lượng ghi thực tế, bao gồm thao tác hàng loạt.

**Không mặc định statement-level luôn nhanh hơn.** Nếu cần logic theo từng hàng, trigger theo câu lệnh có thể làm code phức tạp hoặc buộc xử lý tập thay đổi. Chọn theo ngữ nghĩa và đo hiệu năng.

## 18. Bảo mật và quyền thực thi

Trigger chạy trong bối cảnh quyền hạn có ý nghĩa bảo mật. PostgreSQL có khái niệm hàm `SECURITY INVOKER` và `SECURITY DEFINER`; quyền thực thi, chủ sở hữu hàm và `search_path` có thể ảnh hưởng đến việc trigger truy cập đối tượng nào.

Các nguyên tắc:

- Hạn chế quyền `CREATE`, `ALTER`, `DROP TRIGGER` và quyền sửa hàm trigger.
- Đọc kỹ hàm có `SECURITY DEFINER`; tránh để người dùng có thể thay đối tượng được phân giải qua `search_path`.
- Nếu dùng `SECURITY DEFINER`, đặt `search_path` an toàn và tham chiếu bảng/hàm bằng tên schema đầy đủ khi thích hợp.
- Không xem `CURRENT_USER` trong mọi cấu hình là danh tính người dùng cuối của ứng dụng; connection pool thường dùng chung một DB role.
- Nếu cần ghi người dùng ứng dụng, dùng cơ chế session context được ứng dụng tin cậy thiết lập và kiểm soát ai được phép thay đổi.
- Kiểm tra tương tác giữa trigger, row-level security (RLS), quyền bảng và quyền hàm trên đúng phiên bản PostgreSQL.

Một trigger audit có thể bị vô hiệu hóa hoặc thay đổi bởi người có quyền quản trị phù hợp. Vì thế, **audit trong cùng database không tự bảo vệ trước mọi quản trị viên có toàn quyền**. Nếu yêu cầu kiểm toán đòi hỏi chống sửa đổi mạnh hơn, cần cân nhắc hệ thống log độc lập, quyền tách biệt và quy trình lưu trữ phù hợp.

## 19. Debug và kiểm thử trigger

Khi một câu lệnh ghi tạo kết quả bất ngờ, kiểm tra theo thứ tự:

1. Bảng/view có trigger nào được gắn?
2. Trigger chạy ở sự kiện nào và timing nào?
3. Là trigger theo hàng hay câu lệnh?
4. Có điều kiện `WHEN` hoặc `UPDATE OF` không?
5. Hàm trigger đọc `OLD`/`NEW` như thế nào?
6. Trigger gọi thêm hàm hoặc ghi bảng nào?
7. Có trigger khác kích hoạt tiếp không?
8. Giao dịch commit hay rollback?
9. Có cascade từ FK hoặc thao tác bulk không?
10. Quyền thực thi và RLS có ảnh hưởng không?

### Ma trận kiểm thử tối thiểu

| Trường hợp | Điều cần xác minh |
| --- | --- |
| `INSERT` một hàng | Trigger nào chạy, giá trị `NEW` đúng không? |
| `UPDATE` thay giá trị thật | Audit/logic phụ chạy đúng một lần chưa? |
| `UPDATE` gán lại cùng giá trị | `WHEN` có ngăn audit không cần thiết không? |
| `DELETE` một hàng | `OLD` được ghi đúng chưa? |
| Câu lệnh tác động 0 hàng | Statement-level trigger có chạy như dự kiến không? |
| Câu lệnh tác động nhiều hàng | Có ghi lặp hoặc xử lý quá chậm không? |
| Giao dịch rollback | Dữ liệu gốc và audit có cùng rollback không? |
| FK cascade | Các trigger liên quan có tạo tác động đúng không? |
| Hai phiên ghi đồng thời | Có race condition hoặc deadlock không? |
| Người dùng thiếu quyền | Trigger/hàm có hoạt động theo chính sách bảo mật không? |

### Thử rollback với trigger audit

Trong môi trường thử nghiệm:

```sql
BEGIN;

UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;

SELECT *
FROM enrollment_status_audit
WHERE enrollment_id = 501;

ROLLBACK;
```

Trong chính giao dịch, có thể thấy hàng audit vừa được tạo. Sau `ROLLBACK`, cả thay đổi trạng thái và hàng audit đó đều không còn trong dữ liệu đã commit.

Đây là kiểm tra quan trọng để hiểu **audit trigger không ghi ra một hệ thống độc lập**; nó là một phần của cùng giao dịch DB.

## 20. Triển khai, thay đổi và gỡ trigger an toàn

Trigger là một phần của lược đồ nên phải được quản lý trong migration/version control như bảng, chỉ mục và hàm.

Ví dụ gỡ trigger PostgreSQL:

```sql
DROP TRIGGER IF EXISTS trg_enrollments_status_audit
ON enrollments;
```

Nếu hàm không còn được dùng:

```sql
DROP FUNCTION IF EXISTS audit_enrollment_status();
```

**Không xóa hàm trước khi kiểm tra trigger khác có còn tham chiếu tới hàm đó hay không.** Có thể DBMS từ chối do phụ thuộc; không nên dùng `CASCADE` một cách tùy tiện.

Quy trình migration nên gồm:

1. Xem xét trigger và hàm hiện có.
2. Viết thay đổi DDL trong migration có thể review.
3. Xác định thứ tự tạo bảng, hàm, trigger và quyền.
4. Kiểm thử trên bản sao schema/dữ liệu đại diện.
5. Kiểm tra các đường ghi đơn lẻ, hàng loạt, rollback và đồng thời.
6. Đo tác động hiệu năng.
7. Triển khai theo thứ tự có thể khôi phục.
8. Theo dõi lỗi trigger và độ trễ ghi sau khi triển khai.

`CREATE OR REPLACE FUNCTION` có thể thay nội dung hàm trong PostgreSQL, nhưng thay đổi cấu trúc trigger hoặc đối tượng gắn thường cần migration tương ứng. Tránh sửa trực tiếp production mà không có lịch sử và phương án rollback.

## 21. Khác biệt giữa các DBMS

Trigger không phải tính năng có cú pháp và hành vi đồng nhất hoàn toàn.

| DBMS | Điểm cần tra cứu |
| --- | --- |
| **PostgreSQL** | Hàm trigger PL/pgSQL, `BEFORE`/`AFTER`/`INSTEAD OF`, row/statement triggers, transition tables, trigger event `TRUNCATE`. |
| **MySQL** | Trigger thường theo hàng; hỗ trợ `BEFORE`/`AFTER` cho `INSERT`, `UPDATE`, `DELETE`; cú pháp và giới hạn khác PostgreSQL. |
| **SQL Server** | Dùng `inserted` và `deleted` dạng tập; trigger DML thường được gọi theo câu lệnh, nên code phải xử lý nhiều hàng. |
| **Oracle Database** | Hỗ trợ nhiều loại timing/row/statement trigger, compound trigger và các tính năng riêng của PL/SQL. |
| **SQLite** | Hỗ trợ trigger với cú pháp và phạm vi riêng; không nên sao chép nguyên hàm PL/pgSQL sang SQLite. |

Một ví dụ dùng `NEW` và `OLD` trong PostgreSQL/MySQL không thể bê nguyên sang SQL Server, nơi trigger DML thường xử lý các bảng giả `inserted` và `deleted`.

**Khi chuyển DBMS, hãy kiểm tra tài liệu chính thức của đúng phiên bản**, đặc biệt về trigger order, statement/row behavior, recursion, cascade, quyền và khả năng chạy bulk operations.

## 22. Khi nào nên dùng trigger?

Có thể dùng bảng quyết định sau:

| Câu hỏi | Hướng ưu tiên |
| --- | --- |
| Điều kiện chỉ kiểm tra một hàng, như số lượng dương? | `CHECK`, `NOT NULL`. |
| Cần bảo đảm không trùng? | `PRIMARY KEY`, `UNIQUE` hoặc unique index. |
| Cần tham chiếu hàng tồn tại? | `FOREIGN KEY`. |
| Cần giá trị mặc định? | `DEFAULT`. |
| Cần cập nhật `updated_at` thống nhất ở mọi đường ghi? | Có thể dùng `BEFORE UPDATE` trigger hoặc cơ chế chuẩn hóa ở ứng dụng; cân nhắc cách quản trị. |
| Cần audit mọi thay đổi bất kể ứng dụng nào ghi? | Trigger audit là lựa chọn đáng cân nhắc. |
| Cần một quy trình nhiều bước dễ nhìn và gọi có chủ đích? | Stored procedure hoặc transaction ở tầng dịch vụ. |
| Cần gửi email, webhook hoặc gọi API ngoài? | Transactional outbox và worker sau commit. |
| Cần bảo vệ quy tắc liên hàng dưới ghi đồng thời? | Ràng buộc phù hợp, khóa/giao dịch và chiến lược concurrency; trigger một mình không đủ. |

### Checklist trước khi tạo trigger

- [ ] Đã xác định rõ sự kiện và đối tượng kích hoạt.
- [ ] Đã chọn đúng `BEFORE`, `AFTER` hoặc `INSTEAD OF`.
- [ ] Đã chọn `ROW` hay `STATEMENT` dựa trên grain xử lý.
- [ ] Đã hiểu `OLD`/`NEW` ở từng sự kiện.
- [ ] Đã xem xét dùng ràng buộc khai báo thay cho trigger chưa.
- [ ] Hàm trigger có tên, mục đích và tác động phụ dễ hiểu.
- [ ] Không tạo vòng lặp trigger hoặc chuỗi kích hoạt ngoài dự kiến.
- [ ] Logic đồng thời có khóa/transaction phù hợp.
- [ ] Tác động rollback và lỗi đã được kiểm thử.
- [ ] Có kiểm thử hàng loạt, cascade và câu lệnh không tác động hàng.
- [ ] Quyền, `SECURITY DEFINER`, `search_path` và RLS đã được xem xét.
- [ ] Hiệu năng và migration đã được đánh giá.
- [ ] Tài liệu hóa trigger để người bảo trì biết câu lệnh ghi có side effect nào.

## 23. Bài tập tự kiểm tra

### Bài 1 — Chọn timing

Cần tự động đặt `updated_at` vào hàng trước khi lưu. Nên dùng `BEFORE` hay `AFTER` trigger?

**Gợi ý:** Dùng **`BEFORE` theo hàng** để gán `NEW.updated_at` rồi `RETURN NEW`. `AFTER` phù hợp với việc ghi nhận sau thay đổi hơn là sửa `NEW` của hàng gốc.

### Bài 2 — OLD và NEW

Trong trigger `DELETE`, cần ghi lại tên học viên vừa bị xóa. Nên đọc biến nào?

**Gợi ý:** Đọc **`OLD`**, vì `NEW` không tồn tại trong sự kiện xóa.

### Bài 3 — Trigger theo hàng hay câu lệnh?

Một câu `UPDATE` tác động 500 hàng. Muốn ghi nhật ký **mỗi hàng thay đổi**, nên chọn loại nào?

**Gợi ý:** **`FOR EACH ROW`**. Nếu muốn một bản ghi cho toàn câu lệnh, cân nhắc statement-level trigger và dữ liệu transition phù hợp.

### Bài 4 — UPDATE OF có nghĩa là giá trị đổi?

Trigger được khai báo `AFTER UPDATE OF status`. Câu `SET status = status` có thể làm trigger được xét không?

**Gợi ý:** **Có**, vì cột `status` được nêu trong `SET`. Dùng `WHEN (OLD.status IS DISTINCT FROM NEW.status)` để chỉ xử lý khi giá trị thực sự khác.

### Bài 5 — Trigger có thay CHECK không?

Điều kiện `capacity > 0` trên cùng một hàng nên được kiểm tra bằng trigger hay `CHECK`?

**Gợi ý:** Ưu tiên **`CHECK (capacity > 0)` kết hợp `NOT NULL`** nếu cột bắt buộc. Đây là ràng buộc khai báo đơn giản và rõ nghĩa.

### Bài 6 — Audit rollback

Trigger `AFTER UPDATE` thêm một hàng vào bảng audit. Sau đó giao dịch rollback. Hàng audit còn tồn tại không?

**Gợi ý:** **Không**, nếu bảng audit nằm trong cùng PostgreSQL database/giao dịch. Thay đổi gốc và bản ghi audit cùng rollback.

### Bài 7 — Race condition

Trigger đếm số đăng ký active rồi cho phép thêm nếu còn chỗ. Hai giao dịch đồng thời cùng thấy còn một chỗ. Trigger có tự bảo đảm chỉ một người nhận chỗ không?

**Gợi ý:** **Không**. Cần khóa hàng lớp hoặc cơ chế cấp chỗ nguyên tử/mức cô lập phù hợp, rồi kiểm thử nhiều phiên đồng thời.

### Bài 8 — Trigger đệ quy

`AFTER UPDATE ON students` lại chạy `UPDATE students` để đổi `updated_at`. Rủi ro là gì và cách thiết kế tốt hơn?

**Gợi ý:** Có thể kích hoạt lại chính trigger và tạo đệ quy. Dùng `BEFORE UPDATE` để gán `NEW.updated_at` thường phù hợp hơn.

### Bài 9 — Gửi email trong trigger

Một trigger gửi email ngay khi đăng ký lớp. Giao dịch DB sau đó rollback. Điều gì có thể xảy ra?

**Gợi ý:** Email đã gửi nhưng đăng ký không commit. Dùng **transactional outbox** để ghi sự kiện trong giao dịch rồi worker gửi sau commit.

### Bài 10 — Statement-level ở PostgreSQL

Một câu `UPDATE` không khớp hàng nào. Statement-level trigger có chạy không?

**Gợi ý:** **Có** trong PostgreSQL: statement-level trigger chạy cho sự kiện câu lệnh ngay cả khi không có hàng bị tác động.

### Bài 11 — Thứ tự trigger

Hai trigger `BEFORE UPDATE` cùng bảng đều thay đổi `NEW.code`. Có thể giả định thứ tự tạo trigger quyết định thứ tự chạy trên PostgreSQL không?

**Gợi ý:** Không. PostgreSQL gọi các trigger cùng loại theo **tên trigger theo thứ tự chữ cái**. DBMS khác có thể có quy tắc khác.

### Bài 12 — Chọn công cụ

Ứng dụng cần bảo đảm email không trùng. Có nên tạo trigger để tìm email hiện có rồi từ chối không?

**Gợi ý:** Ưu tiên **`UNIQUE(email)`** (kết hợp `NOT NULL` nếu bắt buộc). Ràng buộc duy nhất xử lý xung đột đồng thời đúng mục đích hơn một trigger tự đếm.

### Bài 13 — Trigger và xóa dây chuyền

Một trigger audit chạy sau khi xóa hàng đăng ký. Muốn giữ audit kể cả khi bản ghi đăng ký bị xóa vật lý, bảng audit có nhất thiết phải có FK `ON DELETE CASCADE` về bảng đăng ký không?

**Gợi ý:** Không. Cascade có thể xóa cả audit. Cần chọn chính sách lịch sử; ví dụ lưu ID dạng snapshot và không cascade xóa log.

### Bài 14 — Trigger ngoài DBMS

Một trigger gọi webhook bên ngoài và webhook thành công, nhưng câu lệnh DB thất bại. Đây là vấn đề gì?

**Gợi ý:** Side effect ngoài DB không cùng giao dịch nguyên tử với DB. Ghi outbox trong transaction và gửi webhook sau commit giúp xử lý retry và đối soát tốt hơn.

---

**Ghi nhớ:** Trigger là logic được DBMS tự kích hoạt khi sự kiện xảy ra. Muốn hiểu một trigger, hãy xác định **sự kiện, timing, phạm vi mỗi hàng/câu lệnh, dữ liệu `OLD`/`NEW` và hàm xử lý**. Trigger rất hữu ích cho audit, chuẩn hóa dữ liệu và một số hành vi cần thống nhất ở tầng database; nhưng nó cũng tạo side effect ẩn, chi phí ghi, nguy cơ đệ quy và lỗi đồng thời. Ưu tiên `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL` và `DEFAULT` cho các quy tắc mà chúng diễn đạt được; chỉ thêm trigger khi có lý do rõ ràng, có tài liệu, kiểm thử rollback/đồng thời và quản lý như một phần của lược đồ.
