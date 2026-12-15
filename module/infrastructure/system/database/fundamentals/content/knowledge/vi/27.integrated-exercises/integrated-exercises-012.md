# Sao lưu, khôi phục và đối soát bộ dữ liệu thử nghiệm

Một nhóm phát triển cần kiểm tra phiên bản mới của nền tảng học trực tuyến trước khi phát hành. Nhóm phải có một bộ dữ liệu thử nghiệm đủ đại diện để kiểm tra học viên, khóa học, đăng ký và thanh toán. Bộ dữ liệu cần được tạo lại nhất quán, sao lưu, khôi phục sang một database riêng và đối soát để chứng minh bản khôi phục giống với nguồn tại thời điểm chụp.

Bài thực hành yêu cầu bạn thực hiện trọn quy trình đó. Bạn sẽ tạo dữ liệu tổng hợp, ghi nhận phiên bản và số liệu chuẩn, tạo logical backup PostgreSQL, kiểm tra file backup, restore vào môi trường cô lập, rồi đối chiếu số hàng, khóa, quan hệ, trạng thái, tổng tiền, dấu vân tay dữ liệu và sequence. Cuối cùng, bạn sẽ diễn tập một tình huống dữ liệu thử nghiệm bị thay đổi ngoài ý muốn và khôi phục lại từ backup.

Bài học thuộc chương **Thực hành tổng hợp** của module **DATABASE_FUNDAMENTALS**. Module cung cấp nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc chọn, kết nối, vận hành kho dữ liệu. Bài này dùng PostgreSQL làm ví dụ triển khai; nếu dùng DBMS khác, cần thay công cụ backup/restore và điều chỉnh cú pháp theo engine cùng phiên bản.

Sau bài thực hành, bạn có thể:

- Tạo một bộ dữ liệu thử nghiệm tổng hợp có thể tái tạo.
- Ghi lại phiên bản dataset và số liệu đối soát mong đợi.
- Tạo logical backup PostgreSQL ở định dạng phù hợp.
- Kiểm tra catalog và tính toàn vẹn cơ bản của file backup.
- Khôi phục backup vào database mới, tách biệt với nguồn.
- Đối soát số hàng, khóa ngoại, trạng thái và tổng tiền.
- So sánh fingerprint theo khóa nghiệp vụ để phát hiện dữ liệu thiếu hoặc sai.
- Kiểm tra sequence/identity sau restore.
- Phân biệt lỗi dữ liệu với sai lệch do hai snapshot khác thời điểm.
- Lập runbook, lưu bằng chứng và quyết định PASS/FAIL theo tiêu chí rõ ràng.

## 1. Kịch bản và phạm vi

Một nền tảng khóa học có database thử nghiệm tên learning_test. Nhóm QA cần một bản sao để chạy regression test. Database nguồn chứa các bảng học viên, khóa học, lượt đăng ký và thanh toán. Dữ liệu sử dụng trong bài là dữ liệu giả lập, không chứa thông tin cá nhân hoặc thông tin thanh toán thật.

Quy trình cần hoàn thành:

1. Chuẩn bị database thử nghiệm và schema.
2. Nạp fixture có version.
3. Chạy kiểm tra dữ liệu nguồn.
4. Ghi lại manifest và số liệu chuẩn.
5. Tạo backup logical.
6. Xác minh file backup.
7. Tạo database đích rỗng.
8. Restore vào database đích.
9. Chạy cùng bộ truy vấn đối soát ở nguồn và đích.
10. Kiểm tra sequence, quyền và truy vấn nghiệp vụ.
11. Ghi kết quả và lưu bằng chứng.
12. Diễn tập khôi phục sau khi dữ liệu đích bị làm sai.

**Không restore đè lên database nguồn trong bài thực hành.** Database đích phải có tên khác và được xác nhận là môi trường thử nghiệm. Trong thực tế, luôn kiểm tra host, database name và tài khoản trước khi chạy lệnh có thể xóa hoặc thay thế dữ liệu.

## 2. Điều kiện chuẩn bị

Cần có:

- PostgreSQL server và client tools tương thích.
- Quyền tạo database thử nghiệm và quyền backup phù hợp.
- Quyền tạo database đích để restore.
- Dung lượng lưu trữ đủ cho file dump và database sau restore.
- Một thư mục backup riêng, không nằm trong thư mục dữ liệu đang chạy của PostgreSQL.
- Cấu hình xác thực an toàn qua secret manager, service account hoặc password file có quyền hạn chế.
- Một nơi lưu manifest, log và kết quả đối soát.

### Xác định phiên bản

Trên client:

```bash
pg_dump --version
pg_restore --version
psql --version
```

Trên server:

```sql
SELECT version();
SHOW server_version;
```

Client pg_dump không thể dump server có major version mới hơn major version của client. Dùng client phù hợp với server và kiểm tra hướng tương thích theo tài liệu phiên bản PostgreSQL đang chạy.

### Xác định đúng môi trường

Ví dụ biến môi trường trong shell:

```bash
export PGHOST=db-test.example.internal
export PGPORT=5432
export PGUSER=qa_backup
export PGSSLMODE=verify-full
export PGPASSFILE=/secure/path/pgpass
```

Đây là cấu hình minh họa. Không ghi mật khẩu thật vào lệnh, script được commit hoặc log. Trên Windows, có thể dùng biến môi trường trong PowerShell và file pgpass tại vị trí được PostgreSQL client hỗ trợ; bảo đảm ACL chỉ cho tài khoản cần thiết đọc file.

Trước mọi thao tác, kiểm tra server và database đang kết nối:

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port;
```

Nếu host hoặc database không đúng môi trường thử nghiệm, dừng lại và sửa cấu hình.

## 3. Thiết kế bộ dữ liệu thử nghiệm

Bộ dữ liệu gồm bốn bảng:

- students: học viên.
- courses: khóa học.
- enrollments: lượt đăng ký.
- payments: giao dịch thanh toán.

Dùng external_key làm khóa nghiệp vụ ổn định trong fixture. ID identity do database sinh có thể khác nếu dataset được tạo lại ở môi trường khác; external_key giúp đối chiếu bản ghi mà không phụ thuộc ID vật lý.

### Data dictionary

| Bảng | Cột quan trọng | Ý nghĩa |
| --- | --- | --- |
| students | external_key | Mã ổn định trong fixture. |
| students | email | Email giả lập, miền .test. |
| courses | external_key | Mã ổn định của khóa. |
| courses | price/currency | Giá và loại tiền. |
| enrollments | external_key | Mã lượt đăng ký. |
| enrollments | student_id/course_id | Quan hệ tới học viên và khóa. |
| enrollments | status | pending, active, completed hoặc cancelled. |
| payments | external_key | Mã giao dịch trong fixture. |
| payments | idempotency_key | Khóa chống xử lý lặp. |
| payments | enrollment_id | Quan hệ tới lượt đăng ký. |
| payments | amount/status | Số tiền và trạng thái giao dịch. |

### Số liệu kỳ vọng của fixture v1

| Đối tượng | Số hàng |
| --- | ---: |
| Students | 5 |
| Courses | 3 |
| Enrollments | 5 |
| Payments | 5 |

Trạng thái enrollment dự kiến:

| Trạng thái | Số hàng |
| --- | ---: |
| active | 2 |
| completed | 1 |
| pending | 1 |
| cancelled | 1 |

Trạng thái payment dự kiến:

| Trạng thái | Số hàng |
| --- | ---: |
| succeeded | 3 |
| initiated | 1 |
| refunded | 1 |

Tổng tiền theo trạng thái và currency:

| Trạng thái | Currency | Tổng |
| --- | --- | ---: |
| succeeded | VND | 1.450.000 |
| initiated | VND | 300.000 |
| refunded | VND | 300.000 |

Các số liệu này là baseline để đối soát. Nếu fixture thay đổi, phải tăng dataset_version và cập nhật lại expected values.

## 4. Tạo database và schema thử nghiệm

Tạo database rỗng bằng tài khoản được phép quản trị môi trường thử nghiệm:

```bash
createdb --template=template0 learning_test
```

Kết nối vào database learning_test rồi tạo schema:

```sql
CREATE SCHEMA lab;
```

Tách schema lab giúp nhận diện rõ phạm vi dữ liệu fixture. Nếu database được dùng cho nhiều bài test, có thể tạo schema riêng theo suite hoặc run ID để tránh dữ liệu test va chạm.

## 5. Tạo bảng cho fixture

### 5.1. Manifest dataset

Manifest ghi phiên bản và thời điểm nạp fixture:

```sql
CREATE TABLE lab.dataset_manifest (
    dataset_key VARCHAR(100) PRIMARY KEY,
    dataset_version VARCHAR(40) NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    description TEXT NOT NULL
);
```

Không dùng manifest thay thế kiểm tra dữ liệu. Nó chỉ cho biết fixture được khai báo là phiên bản nào; số hàng và quan hệ vẫn phải được đối soát riêng.

### 5.2. Students

```sql
CREATE TABLE lab.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    email VARCHAR(320) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_students_status_ck
        CHECK (status IN ('active', 'suspended'))
);
```

### 5.3. Courses

```sql
CREATE TABLE lab.courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    course_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(250) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    capacity INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT lab_courses_price_ck CHECK (price >= 0),
    CONSTRAINT lab_courses_capacity_ck CHECK (capacity >= 0),
    CONSTRAINT lab_courses_status_ck
        CHECK (status IN ('draft', 'published', 'archived'))
);
```

### 5.4. Enrollments

```sql
CREATE TABLE lab.enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    student_id BIGINT NOT NULL REFERENCES lab.students(student_id),
    course_id BIGINT NOT NULL REFERENCES lab.courses(course_id),
    status VARCHAR(20) NOT NULL,
    amount_due NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_enrollments_amount_ck CHECK (amount_due >= 0),
    CONSTRAINT lab_enrollments_status_ck
        CHECK (status IN ('pending', 'active', 'completed', 'cancelled')),
    CONSTRAINT lab_enrollments_student_course_uq
        UNIQUE (student_id, course_id)
);
```

### 5.5. Payments

```sql
CREATE TABLE lab.payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key VARCHAR(40) NOT NULL UNIQUE,
    enrollment_id BIGINT NOT NULL REFERENCES lab.enrollments(enrollment_id),
    idempotency_key UUID NOT NULL UNIQUE,
    provider_reference VARCHAR(100) UNIQUE,
    amount NUMERIC(14, 2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT lab_payments_amount_ck CHECK (amount >= 0),
    CONSTRAINT lab_payments_status_ck
        CHECK (status IN ('initiated', 'succeeded', 'refunded'))
);
```

Các bảng có PK, FK, UNIQUE và CHECK để bộ dữ liệu không chỉ có nội dung mà còn có thể kiểm tra tính toàn vẹn.

## 6. Nạp fixture có thể tái tạo

Fixture dùng email miền example.test và dữ liệu hoàn toàn giả lập. Không dùng dữ liệu học viên, email, số điện thoại, token hoặc giao dịch thật trong database kiểm thử.

### 6.1. Ghi manifest

```sql
INSERT INTO lab.dataset_manifest (
    dataset_key, dataset_version, description
)
VALUES (
    'learning-platform-core',
    'v1',
    'Synthetic QA fixture for backup and restore exercise'
)
ON CONFLICT (dataset_key)
DO UPDATE SET
    dataset_version = EXCLUDED.dataset_version,
    generated_at = CURRENT_TIMESTAMP,
    description = EXCLUDED.description;
```

### 6.2. Nạp học viên

```sql
INSERT INTO lab.students (external_key, email, full_name, status)
VALUES
    ('STU-001', 'an@example.test', 'Nguyen An', 'active'),
    ('STU-002', 'binh@example.test', 'Tran Binh', 'active'),
    ('STU-003', 'chi@example.test', 'Le Chi', 'active'),
    ('STU-004', 'dung@example.test', 'Pham Dung', 'active'),
    ('STU-005', 'ha@example.test', 'Vu Ha', 'suspended')
ON CONFLICT (external_key)
DO UPDATE SET
    email = EXCLUDED.email,
    full_name = EXCLUDED.full_name,
    status = EXCLUDED.status;
```

### 6.3. Nạp khóa học

```sql
INSERT INTO lab.courses (
    external_key, course_code, title, price, currency, capacity, status
)
VALUES
    ('CRS-DB-01', 'DB-FOUND-01', 'Database Fundamentals',
     500000, 'VND', 30, 'published'),
    ('CRS-SQL-01', 'SQL-START-01', 'SQL for Beginners',
     300000, 'VND', 20, 'published'),
    ('CRS-NOSQL-01', 'NOSQL-INTRO-01', 'NoSQL Introduction',
     450000, 'VND', 10, 'draft')
ON CONFLICT (external_key)
DO UPDATE SET
    course_code = EXCLUDED.course_code,
    title = EXCLUDED.title,
    price = EXCLUDED.price,
    currency = EXCLUDED.currency,
    capacity = EXCLUDED.capacity,
    status = EXCLUDED.status;
```

### 6.4. Nạp enrollment theo khóa nghiệp vụ

Dùng external_key để tra ID, không giả định identity bắt đầu từ một giá trị cụ thể:

```sql
INSERT INTO lab.enrollments (
    external_key, student_id, course_id, status,
    amount_due, currency, enrolled_at
)
SELECT
    x.external_key,
    s.student_id,
    c.course_id,
    x.status,
    x.amount_due,
    'VND',
    TIMESTAMPTZ '2026-12-01 09:00:00+07'
        + x.row_no * INTERVAL '1 hour'
FROM (
    VALUES
        ('ENR-001', 'STU-001', 'CRS-DB-01', 'active', 500000::numeric, 1),
        ('ENR-002', 'STU-002', 'CRS-DB-01', 'completed', 500000::numeric, 2),
        ('ENR-003', 'STU-003', 'CRS-SQL-01', 'pending', 300000::numeric, 3),
        ('ENR-004', 'STU-001', 'CRS-SQL-01', 'cancelled', 300000::numeric, 4),
        ('ENR-005', 'STU-004', 'CRS-NOSQL-01', 'active', 450000::numeric, 5)
) AS x(external_key, student_key, course_key, status, amount_due, row_no)
JOIN lab.students AS s
  ON s.external_key = x.student_key
JOIN lab.courses AS c
  ON c.external_key = x.course_key
ON CONFLICT (external_key)
DO UPDATE SET
    student_id = EXCLUDED.student_id,
    course_id = EXCLUDED.course_id,
    status = EXCLUDED.status,
    amount_due = EXCLUDED.amount_due,
    currency = EXCLUDED.currency,
    enrolled_at = EXCLUDED.enrolled_at;
```

### 6.5. Nạp payments

```sql
INSERT INTO lab.payments (
    external_key, enrollment_id, idempotency_key,
    provider_reference, amount, currency, status
)
SELECT
    x.external_key,
    e.enrollment_id,
    x.idempotency_key::uuid,
    x.provider_reference,
    x.amount,
    'VND',
    x.status
FROM (
    VALUES
        ('PAY-001', 'ENR-001',
         '00000000-0000-4000-8000-000000000001',
         'QA-PROVIDER-001', 500000::numeric, 'succeeded'),
        ('PAY-002', 'ENR-002',
         '00000000-0000-4000-8000-000000000002',
         'QA-PROVIDER-002', 500000::numeric, 'succeeded'),
        ('PAY-003', 'ENR-003',
         '00000000-0000-4000-8000-000000000003',
         'QA-PROVIDER-003', 300000::numeric, 'initiated'),
        ('PAY-004', 'ENR-004',
         '00000000-0000-4000-8000-000000000004',
         'QA-PROVIDER-004', 300000::numeric, 'refunded'),
        ('PAY-005', 'ENR-005',
         '00000000-0000-4000-8000-000000000005',
         'QA-PROVIDER-005', 450000::numeric, 'succeeded')
) AS x(external_key, enrollment_key, idempotency_key,
       provider_reference, amount, status)
JOIN lab.enrollments AS e
  ON e.external_key = x.enrollment_key
ON CONFLICT (external_key)
DO UPDATE SET
    enrollment_id = EXCLUDED.enrollment_id,
    idempotency_key = EXCLUDED.idempotency_key,
    provider_reference = EXCLUDED.provider_reference,
    amount = EXCLUDED.amount,
    currency = EXCLUDED.currency,
    status = EXCLUDED.status;
```

Các lệnh upsert làm fixture có thể chạy lại để đưa các hàng về trạng thái chuẩn. Trong một bộ test thực tế, hãy phân biệt thao tác reset fixture với thao tác nạp bổ sung; không chạy reset trong lúc test đang cần giữ lại trạng thái đã biến đổi.

## 7. Kiểm tra nguồn trước khi backup

Chạy các truy vấn baseline và lưu kết quả. Nếu dữ liệu đang được ghi đồng thời, số liệu kiểm tra phải thuộc cùng snapshot với backup. Với fixture bất biến trong bài này, hãy tạm dừng mọi thao tác ghi trong thời gian ghi nhận baseline và tạo dump.

### 7.1. Phiên bản fixture

```sql
SELECT dataset_key, dataset_version, generated_at, description
FROM lab.dataset_manifest;
```

Kết quả mong đợi: một dòng, dataset_key là learning-platform-core, dataset_version là v1.

### 7.2. Số hàng

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM lab.students
UNION ALL
SELECT 'courses', COUNT(*) FROM lab.courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM lab.enrollments
UNION ALL
SELECT 'payments', COUNT(*) FROM lab.payments
ORDER BY table_name;
```

Kết quả mong đợi: 5, 3, 5 và 5 theo từng bảng.

### 7.3. Trạng thái enrollment

```sql
SELECT status, COUNT(*) AS row_count
FROM lab.enrollments
GROUP BY status
ORDER BY status;
```

Kết quả mong đợi: active 2, cancelled 1, completed 1, pending 1.

### 7.4. Trạng thái và tổng payment

```sql
SELECT status, currency, COUNT(*) AS payment_count,
       SUM(amount) AS amount_total
FROM lab.payments
GROUP BY status, currency
ORDER BY status, currency;
```

Kết quả mong đợi:

- succeeded: 3 giao dịch, tổng 1.450.000 VND.
- initiated: 1 giao dịch, tổng 300.000 VND.
- refunded: 1 giao dịch, tổng 300.000 VND.

Không cộng các currency khác nhau vào một tổng duy nhất nếu chưa có quy tắc quy đổi tỷ giá.

## 8. Đối soát quan hệ và dữ liệu nghiệp vụ ở nguồn

### 8.1. Tìm enrollment không có học viên hoặc khóa

Foreign key phải ngăn hàng mồ côi, nhưng vẫn nên có truy vấn kiểm tra độc lập:

```sql
SELECT e.external_key
FROM lab.enrollments AS e
LEFT JOIN lab.students AS s
  ON s.student_id = e.student_id
LEFT JOIN lab.courses AS c
  ON c.course_id = e.course_id
WHERE s.student_id IS NULL
   OR c.course_id IS NULL;
```

Kết quả mong đợi: 0 dòng.

### 8.2. Tìm payment không có enrollment

```sql
SELECT p.external_key
FROM lab.payments AS p
LEFT JOIN lab.enrollments AS e
  ON e.enrollment_id = p.enrollment_id
WHERE e.enrollment_id IS NULL;
```

Kết quả mong đợi: 0 dòng.

### 8.3. Kiểm tra khóa trùng

```sql
SELECT external_key, COUNT(*)
FROM lab.students
GROUP BY external_key
HAVING COUNT(*) > 1;

SELECT external_key, COUNT(*)
FROM lab.enrollments
GROUP BY external_key
HAVING COUNT(*) > 1;
```

Kết quả mong đợi: cả hai truy vấn không trả hàng. UNIQUE constraint cũng phải tồn tại và được enforce.

### 8.4. Đối chiếu sức chứa

Trong fixture, pending và active đang giữ chỗ:

```sql
SELECT
    c.external_key,
    c.capacity,
    COUNT(e.enrollment_id)
        FILTER (WHERE e.status IN ('pending', 'active')) AS seats_held
FROM lab.courses AS c
LEFT JOIN lab.enrollments AS e
  ON e.course_id = c.course_id
GROUP BY c.external_key, c.capacity
HAVING COUNT(e.enrollment_id)
        FILTER (WHERE e.status IN ('pending', 'active')) > c.capacity;
```

Kết quả mong đợi: 0 dòng.

## 9. Tạo manifest đối soát

Manifest là tập số liệu được chụp tại thời điểm backup để so sánh với database sau restore. Trong bài thực hành, lưu kết quả truy vấn baseline vào file văn bản hoặc bảng kết quả có version. Không chỉ ghi “backup thành công”.

Một manifest tối thiểu gồm:

| Trường | Giá trị ví dụ |
| --- | --- |
| Dataset key | learning-platform-core |
| Dataset version | v1 |
| Source database | learning_test |
| Source schema | lab |
| Backup timestamp | Thời điểm bắt đầu/chụp dump |
| PostgreSQL version | Kết quả SELECT version(). |
| Students count | 5 |
| Courses count | 3 |
| Enrollments count | 5 |
| Payments count | 5 |
| Succeeded payment total | 1.450.000 VND |
| Initiated payment total | 300.000 VND |
| Refunded payment total | 300.000 VND |
| Orphan enrollment/payment | 0 |
| Duplicate business key | 0 |

### Vì sao snapshot nhất quán quan trọng?

Nếu ứng dụng vẫn ghi trong lúc backup và trong lúc chạy các truy vấn baseline, các kết quả có thể đại diện cho những thời điểm khác nhau. Khi đó, restore đúng từ dump vẫn có thể không khớp manifest được chụp sau đó.

Với fixture nhỏ, hãy tạm dừng ghi trong lúc baseline và dump. Với database đang hoạt động, dùng cơ chế snapshot nhất quán của DBMS. PostgreSQL hỗ trợ exported snapshot và tùy chọn snapshot của pg_dump; transaction xuất snapshot phải còn mở trong lúc dump sử dụng snapshot đó. Không so sánh hai kết quả từ hai thời điểm khác nhau rồi kết luận backup hỏng.

## 10. Tạo logical backup PostgreSQL

Với database thử nghiệm nhỏ và vừa, logical backup định dạng custom là lựa chọn thuận tiện cho bài này.

```bash
pg_dump \
  --host=db-test.example.internal \
  --port=5432 \
  --username=qa_backup \
  --format=custom \
  --no-owner \
  --no-acl \
  --file=learning_test_v1.dump \
  learning_test
```

Định dạng custom có catalog để pg_restore liệt kê object và hỗ trợ phục hồi chọn lọc. Các tùy chọn no-owner và no-acl giúp database thử nghiệm sau restore dùng owner/quyền được cấp tại môi trường đích. Nếu mục tiêu là bảo toàn owner và ACL, cần một quy trình khác có quản lý role tương ứng.

### Không chỉ sao lưu một số file trong data directory

Không copy tùy tiện các file PostgreSQL đang hoạt động rồi coi đó là physical backup hợp lệ. Logical dump dùng pg_dump; physical backup cần công cụ và quy trình như pg_basebackup hoặc giải pháp backup vật lý đã được kiểm chứng, có WAL và hướng dẫn restore phù hợp.

## 11. Kiểm tra file backup

### 11.1. Xác nhận lệnh thành công

Kiểm tra exit code của pg_dump và log. Nếu lệnh thất bại hoặc bị ngắt, không đưa file vào danh sách backup hợp lệ.

### 11.2. Kiểm tra file tồn tại và dung lượng

Trên Linux:

```bash
ls -lh learning_test_v1.dump
sha256sum learning_test_v1.dump
```

Trên Windows PowerShell:

```powershell
Get-Item .\learning_test_v1.dump |
    Select-Object Name, Length, LastWriteTime

Get-FileHash .\learning_test_v1.dump -Algorithm SHA256
```

Lưu SHA-256 cùng manifest ở nơi có quyền truy cập được kiểm soát. Hash giúp phát hiện file bị thay đổi sau khi tạo; nó không chứng minh database bên trong có thể restore thành công.

### 11.3. Đọc catalog của archive

```bash
pg_restore --list learning_test_v1.dump
```

Danh sách nên có schema lab, bảng, constraint, index và dữ liệu cần thiết. Nếu catalog không đọc được, file có thể hỏng hoặc không phải archive custom hợp lệ.

### 11.4. Giới hạn của kiểm tra file

File có kích thước lớn, checksum ổn định và catalog đọc được vẫn chưa chứng minh restore thành công. Restore thử là bước bắt buộc để xác minh khả năng sử dụng.

## 12. Tạo database đích cô lập

Tạo database đích mới:

```bash
createdb \
  --host=db-restore.example.internal \
  --port=5432 \
  --username=restore_admin \
  --template=template0 \
  learning_restore
```

Trước khi restore, kiểm tra:

```sql
SELECT
    current_database(),
    current_user,
    inet_server_addr(),
    inet_server_port();
```

Xác nhận database là learning_restore trên server thử nghiệm. Không dùng production endpoint hoặc database nguồn làm đích.

Nếu cần role hoặc extension, chuẩn bị chúng bằng migration/infra script được quản lý. Không restore toàn bộ global roles từ production vào môi trường thử nghiệm một cách máy móc vì có thể đưa theo tài khoản và quyền không phù hợp.

## 13. Restore vào database đích

```bash
pg_restore \
  --host=db-restore.example.internal \
  --port=5432 \
  --username=restore_admin \
  --dbname=learning_restore \
  --no-owner \
  --no-acl \
  --exit-on-error \
  --verbose \
  learning_test_v1.dump
```

Giải thích:

- host/port/user xác định server và tài khoản đích.
- dbname xác định database nhận dữ liệu.
- no-owner không cố gán owner nguồn.
- no-acl không áp dụng ACL nguồn.
- exit-on-error làm restore dừng khi gặp lỗi.
- verbose giúp ghi log các object được phục hồi.

Sau restore, chạy ANALYZE để cập nhật thống kê cho optimizer nếu cần kiểm thử truy vấn:

```sql
ANALYZE;
```

Nếu restore lỗi, giữ log và xử lý nguyên nhân trước khi chạy lại. Với database đích dùng riêng cho bài lab, có thể xóa và tạo lại database đích sau khi xác minh đúng host; không dùng lệnh drop trên môi trường chưa được xác nhận.

## 14. Đối soát sau restore

Chạy cùng truy vấn baseline trên learning_restore. Trước hết chuyển kết nối sang database đích và xác minh current_database().

### 14.1. Kiểm tra manifest

```sql
SELECT dataset_key, dataset_version, generated_at, description
FROM lab.dataset_manifest;
```

Kết quả phải có dataset key và version đúng với manifest nguồn.

### 14.2. So sánh số hàng

```sql
SELECT 'students' AS table_name, COUNT(*) AS row_count
FROM lab.students
UNION ALL
SELECT 'courses', COUNT(*) FROM lab.courses
UNION ALL
SELECT 'enrollments', COUNT(*) FROM lab.enrollments
UNION ALL
SELECT 'payments', COUNT(*) FROM lab.payments
ORDER BY table_name;
```

Kết quả phải khớp baseline: students 5, courses 3, enrollments 5, payments 5.

### 14.3. So sánh phân bố trạng thái

```sql
SELECT status, COUNT(*) AS row_count
FROM lab.enrollments
GROUP BY status
ORDER BY status;

SELECT status, currency, COUNT(*) AS payment_count,
       SUM(amount) AS amount_total
FROM lab.payments
GROUP BY status, currency
ORDER BY status, currency;
```

Phải khớp các giá trị kỳ vọng đã ghi trong manifest.

### 14.4. Kiểm tra hàng mồ côi

Chạy lại hai truy vấn LEFT JOIN ở phần kiểm tra nguồn. Kết quả phải là 0 hàng. Nếu có hàng mồ côi, hãy kiểm tra constraint, dữ liệu được restore chọn lọc, thứ tự restore và các thao tác ghi sau restore.

### 14.5. Kiểm tra sức chứa

Chạy lại truy vấn đối chiếu capacity. Không có khóa học nào có số enrollment pending/active vượt capacity.

### 14.6. Kiểm tra UNIQUE và constraint

Xác minh constraint vẫn tồn tại:

```sql
SELECT
    conrelid::regclass AS table_name,
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE connamespace = 'lab'::regnamespace
ORDER BY table_name, conname;
```

Kiểm tra index:

```sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'lab'
ORDER BY tablename, indexname;
```

Không chỉ kiểm tra dữ liệu hiện có; cần bảo đảm các constraint và index tiếp tục bảo vệ dữ liệu mới.

## 15. Fingerprint theo khóa nghiệp vụ

Số hàng và tổng tiền có thể khớp dù một số hàng bị thay thế bằng hàng khác. Fingerprint giúp so sánh nội dung theo thứ tự ổn định.

Ví dụ fingerprint students:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            external_key || '|' || email || '|' ||
            full_name || '|' || status,
            E'\n' ORDER BY external_key
        ),
        ''
    )
) AS students_fingerprint
FROM lab.students;
```

Fingerprint courses:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            external_key || '|' || course_code || '|' ||
            title || '|' || price::text || '|' ||
            currency || '|' || capacity::text || '|' || status,
            E'\n' ORDER BY external_key
        ),
        ''
    )
) AS courses_fingerprint
FROM lab.courses;
```

Fingerprint enrollments nên dùng external_key của quan hệ thay vì chỉ dựa vào identity ID:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            e.external_key || '|' ||
            s.external_key || '|' ||
            c.external_key || '|' ||
            e.status || '|' ||
            e.amount_due::text || '|' || e.currency,
            E'\n' ORDER BY e.external_key
        ),
        ''
    )
) AS enrollments_fingerprint
FROM lab.enrollments AS e
JOIN lab.students AS s ON s.student_id = e.student_id
JOIN lab.courses AS c ON c.course_id = e.course_id;
```

Fingerprint payments:

```sql
SELECT md5(
    COALESCE(
        string_agg(
            p.external_key || '|' ||
            e.external_key || '|' ||
            p.idempotency_key::text || '|' ||
            COALESCE(p.provider_reference, '') || '|' ||
            p.amount::text || '|' || p.currency || '|' || p.status,
            E'\n' ORDER BY p.external_key
        ),
        ''
    )
) AS payments_fingerprint
FROM lab.payments AS p
JOIN lab.enrollments AS e
  ON e.enrollment_id = p.enrollment_id;
```

Chạy cùng các câu lệnh trên nguồn và đích. Fingerprint phải khớp.

MD5 ở đây chỉ dùng làm dấu vân tay so sánh dữ liệu trong bài lab, không dùng làm chữ ký bảo mật hoặc bằng chứng chống giả mạo. Nếu cần bảo đảm chống sửa đổi, hãy dùng SHA-256/HMAC hoặc chữ ký số trong quy trình lưu trữ manifest.

## 16. Kiểm tra sequence và identity

Sau restore, các cột identity phải tiếp tục cấp giá trị mới mà không đụng khóa đã tồn tại.

Liệt kê sequence trong schema:

```sql
SELECT schemaname, sequencename, last_value
FROM pg_sequences
WHERE schemaname = 'lab'
ORDER BY sequencename;
```

Kiểm tra sequence gắn với cột identity:

```sql
SELECT pg_get_serial_sequence('lab.students', 'student_id');
SELECT pg_get_serial_sequence('lab.courses', 'course_id');
SELECT pg_get_serial_sequence('lab.enrollments', 'enrollment_id');
SELECT pg_get_serial_sequence('lab.payments', 'payment_id');
```

Trong database đích thử nghiệm, tạo một hàng test tạm thời để xác nhận ID mới được cấp lớn hơn ID hiện có:

```sql
BEGIN;

INSERT INTO lab.students (external_key, email, full_name, status)
VALUES (
    'RESTORE-SMOKE-001',
    'restore-smoke@example.test',
    'Restore Smoke Test',
    'active'
)
RETURNING student_id;

ROLLBACK;
```

Sequence có thể vẫn tăng sau ROLLBACK vì thao tác cấp sequence không được hoàn tác như dữ liệu bảng. Điều đó bình thường. Không chạy smoke insert này trên nguồn nếu không muốn thay đổi sequence của nguồn.

## 17. Kiểm tra quyền, extension và object phụ thuộc

Logical dump có thể không mang theo mọi cấu hình hạ tầng hoặc global object theo cách bạn kỳ vọng. Sau restore, kiểm tra:

- Owner của schema và bảng.
- Quyền USAGE trên schema.
- SELECT/INSERT/UPDATE cần thiết cho role ứng dụng.
- Quyền sequence nếu cách triển khai yêu cầu.
- Extension đã được cài ở database đích.
- View, function, trigger và procedure cần thiết.
- Default privileges.
- Collation và encoding.
- Search path và cấu hình session.
- Kết nối TLS và quyền truy cập mạng.

Role runtime ở môi trường thử nghiệm nên được tạo theo cấu hình môi trường đích. Không sao chép password hoặc quyền production vào test chỉ để làm cho restore “giống hệt”.

## 18. Kiểm thử truy vấn nghiệp vụ sau restore

Chạy một số truy vấn có ý nghĩa với ứng dụng:

### Danh sách khóa học

```sql
SELECT external_key, course_code, title, price, currency
FROM lab.courses
WHERE status = 'published'
ORDER BY course_code;
```

### Lịch sử đăng ký

```sql
SELECT
    s.external_key AS student_key,
    c.external_key AS course_key,
    e.external_key AS enrollment_key,
    e.status,
    e.amount_due,
    e.currency
FROM lab.enrollments AS e
JOIN lab.students AS s ON s.student_id = e.student_id
JOIN lab.courses AS c ON c.course_id = e.course_id
ORDER BY e.external_key;
```

### Tổng thanh toán theo khóa và trạng thái

```sql
SELECT
    c.external_key AS course_key,
    p.status,
    p.currency,
    SUM(p.amount) AS total_amount
FROM lab.payments AS p
JOIN lab.enrollments AS e ON e.enrollment_id = p.enrollment_id
JOIN lab.courses AS c ON c.course_id = e.course_id
GROUP BY c.external_key, p.status, p.currency
ORDER BY c.external_key, p.status;
```

Kết quả phải khớp với nguồn và không có lỗi kiểu dữ liệu, function hoặc quyền truy cập.

## 19. Diễn tập dữ liệu thử nghiệm bị thay đổi

Sau khi xác nhận restore thành công, thực hiện một thay đổi có chủ đích trên database đích để diễn tập khôi phục:

```sql
UPDATE lab.courses
SET title = 'CORRUPTED TEST TITLE'
WHERE external_key = 'CRS-DB-01';

DELETE FROM lab.payments
WHERE external_key = 'PAY-005';
```

Chạy lại fingerprint và số hàng. Kết quả phải khác baseline. Điều này chứng minh truy vấn đối soát có thể phát hiện sai lệch.

Khôi phục database đích bằng cách tạo một database restore mới và chạy lại pg_restore từ file backup gốc. Với bài thực hành, cách đơn giản nhất là drop database đích thử nghiệm sau khi xác minh đúng host, rồi tạo mới và restore lại. Không xóa database nguồn.

Sau lần restore thứ hai, chạy lại toàn bộ đối soát. Kết quả phải trở về baseline.

## 20. PITR và WAL: phần mở rộng

Logical dump đủ cho bài thực hành cơ bản. Nếu cần phục hồi tới một thời điểm sau backup, PostgreSQL có thể dùng physical base backup kết hợp WAL archive để point-in-time recovery (PITR).

Khái quát:

1. Tạo base backup vật lý bằng công cụ phù hợp.
2. Bật và kiểm tra WAL archiving.
3. Lưu WAL liên tục ra storage bền vững, độc lập.
4. Khi cần phục hồi, restore base backup vào instance mới.
5. Phát lại WAL tới thời điểm mục tiêu.
6. Xác minh database dừng đúng điểm.
7. Đối soát dữ liệu và chỉ sau đó mới chuyển ứng dụng.

PITR hữu ích khi cần phục hồi trạng thái trước một thao tác xóa nhầm xảy ra sau base backup. Nó không thay thế logical dump cho mọi nhu cầu khôi phục chọn lọc. Cấu hình và cú pháp recovery phụ thuộc phiên bản PostgreSQL; hãy diễn tập riêng trên môi trường cô lập.

## 21. Bảo vệ backup và dữ liệu thử nghiệm

Backup có thể chứa toàn bộ nội dung database. Dù dataset trong bài này là dữ liệu giả, quy trình vẫn cần bảo vệ:

- Mã hóa khi truyền và khi lưu.
- Giới hạn quyền đọc, ghi và xóa file backup.
- Lưu bản backup ngoài miền lỗi của database nguồn.
- Có retention và quy trình xóa an toàn.
- Lưu checksum/manifest ở nơi có quyền phù hợp.
- Không commit file dump vào repository.
- Không gửi file backup qua kênh chat hoặc nơi chia sẻ công khai.
- Không dùng dữ liệu cá nhân production trong QA nếu chưa có quy trình phê duyệt, masking và kiểm soát truy cập.
- Tách credential backup khỏi credential ứng dụng.
- Kiểm thử quyền restore, không chỉ quyền tạo backup.

Với dữ liệu production cần đưa sang QA, hãy ưu tiên synthetic data. Nếu bắt buộc dùng dữ liệu thật, cần ẩn danh hoặc giả danh theo chính sách, kiểm tra các trường gián tiếp có thể nhận diện và kiểm soát retention.

## 22. Lỗi thường gặp và cách xử lý

| Lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Backup sai database | Manifest hoặc current_database không khớp. | Dừng, xác minh host và database trước khi chạy lại. |
| Client pg_dump quá cũ | Lỗi không hỗ trợ server version. | Dùng client tương thích với server. |
| File dump bị thiếu hoặc hỏng | pg_restore --list thất bại. | Tạo lại backup và kiểm tra exit code. |
| Restore sai database đích | current_database không đúng. | Dừng ngay, không tiếp tục đối soát hoặc ghi dữ liệu. |
| Thiếu role/extension | Restore báo object hoặc permission lỗi. | Chuẩn bị dependency ở môi trường đích theo quy trình. |
| Số hàng khớp nhưng fingerprint khác | Có hàng bị thay thế hoặc nội dung sai. | So sánh theo external_key và cột nghiệp vụ. |
| Fingerprint khác do snapshot | Nguồn thay đổi trong lúc chụp manifest. | Dùng fixture bất biến hoặc snapshot nhất quán. |
| Sequence cấp ID trùng | Insert smoke test lỗi duplicate key. | Kiểm tra sequence state và đồng bộ lại trong database đích. |
| FK lỗi sau restore | Dữ liệu thiếu hoặc restore chọn lọc sai thứ tự. | Kiểm tra dump, constraint và dữ liệu tham chiếu. |
| Tổng tiền khác | Thiếu payment, currency bị trộn hoặc dữ liệu sai. | Đối soát theo status và currency riêng. |
| File backup bị lộ | Người không có quyền đọc được dump. | Thu hồi quyền, rotate secret liên quan và đánh giá sự cố. |
| Restore thành công nhưng ứng dụng lỗi | Thiếu quyền, extension, cấu hình hoặc object. | Chạy smoke test bằng role runtime thực tế. |

## 23. Runbook thực hành

Dùng checklist này cho mỗi lần backup/restore:

### Trước backup

- [ ] Xác nhận đúng source host và database.
- [ ] Xác nhận dataset version.
- [ ] Dừng ghi hoặc xác định snapshot nhất quán.
- [ ] Chạy kiểm tra row count và business totals.
- [ ] Kiểm tra orphan và duplicate.
- [ ] Ghi manifest và thời điểm backup.
- [ ] Kiểm tra dung lượng backup storage.

### Trong backup

- [ ] Chạy pg_dump bằng tài khoản phù hợp.
- [ ] Ghi log và exit code.
- [ ] Kiểm tra file tồn tại và dung lượng.
- [ ] Tính SHA-256.
- [ ] Chạy pg_restore --list.
- [ ] Lưu file vào vị trí có quyền truy cập giới hạn.

### Trong restore

- [ ] Xác nhận host đích và database đích.
- [ ] Tạo database rỗng.
- [ ] Chuẩn bị role/extension cần thiết.
- [ ] Chạy pg_restore với log và exit-on-error.
- [ ] Chạy ANALYZE nếu cần.
- [ ] Không ghi đè source.

### Sau restore

- [ ] Kiểm tra manifest và version.
- [ ] So sánh số hàng.
- [ ] So sánh trạng thái và tổng tiền theo currency.
- [ ] Kiểm tra FK, UNIQUE và CHECK.
- [ ] So sánh fingerprint.
- [ ] Kiểm tra sequence/identity.
- [ ] Kiểm tra quyền và object phụ thuộc.
- [ ] Chạy smoke test nghiệp vụ.
- [ ] Ghi PASS/FAIL và bằng chứng.

## 24. Tiêu chí nghiệm thu

Một lần backup/restore chỉ được đánh dấu PASS khi tất cả điều kiện bắt buộc đều đạt:

| Tiêu chí | Điều kiện PASS |
| --- | --- |
| Source identity | Đúng host, database và dataset version. |
| Backup command | Exit code thành công. |
| Backup artifact | File tồn tại, checksum được ghi nhận, catalog đọc được. |
| Restore target | Là database mới, tách biệt với source. |
| Restore command | Hoàn tất không có lỗi chưa xử lý. |
| Row counts | Tất cả bảng khớp manifest. |
| Business totals | Trạng thái và tổng tiền theo currency khớp. |
| Referential integrity | Không có hàng mồ côi. |
| Uniqueness | Không có khóa nghiệp vụ trùng. |
| Fingerprints | Khớp giữa source snapshot và restore. |
| Identity/sequence | Có thể cấp ID mới không xung đột. |
| Runtime smoke test | Truy vấn nghiệp vụ chạy bằng role ứng dụng. |
| Evidence | Có log, manifest, checksum và người xác nhận. |

Nếu một tiêu chí thất bại, ghi FAIL, giữ log và không dùng database đích làm fixture chuẩn cho regression test cho tới khi xử lý xong.

## 25. Bài tập tự kiểm tra

### Bài 1 — Fixture có thể tái tạo

Vì sao nên có external_key ngoài identity ID trong dữ liệu thử nghiệm?

**Gợi ý:** Identity ID có thể thay đổi khi tạo lại fixture; external_key ổn định giúp upsert và đối chiếu bản ghi.

### Bài 2 — Dữ liệu giả lập

Vì sao nên dùng email miền example.test thay vì email người dùng thật?

**Gợi ý:** Tránh gửi nhầm thông báo và giảm nguy cơ lộ dữ liệu cá nhân trong môi trường QA.

### Bài 3 — Snapshot

Nguồn tiếp tục nhận ghi sau khi chạy baseline nhưng trước khi pg_dump hoàn tất. Điều gì có thể xảy ra?

**Gợi ý:** Manifest và dump có thể đại diện cho hai thời điểm khác nhau; cần fixture bất biến hoặc snapshot nhất quán.

### Bài 4 — Logical backup

Vì sao file dump có checksum hợp lệ vẫn chưa chứng minh database có thể phục hồi?

**Gợi ý:** Checksum chỉ xác nhận file không đổi so với lúc tính hash; phải restore và kiểm tra object/dữ liệu.

### Bài 5 — Restore target

Vì sao cần restore vào database mới thay vì restore đè source?

**Gợi ý:** Tránh phá dữ liệu nguồn, cho phép so sánh hai trạng thái và cô lập lỗi trong quá trình phục hồi.

### Bài 6 — Row count

Hai database có cùng số hàng nhưng nội dung có thể khác không?

**Gợi ý:** Có. Một hàng có thể bị thay bằng hàng khác; cần so sánh khóa nghiệp vụ, giá trị và fingerprint.

### Bài 7 — Tổng tiền

Vì sao phải nhóm tổng payment theo currency?

**Gợi ý:** Không thể cộng trực tiếp các loại tiền khác nhau nếu chưa có quy tắc quy đổi tỷ giá.

### Bài 8 — Foreign key

Vì sao cần chạy truy vấn tìm orphan dù database có FK?

**Gợi ý:** Kiểm tra độc lập phát hiện constraint không được tạo/enforce, dữ liệu nhập ngoài hoặc lỗi trong quy trình restore chọn lọc.

### Bài 9 — Sequence

Vì sao cần kiểm tra identity sequence sau restore?

**Gợi ý:** Sequence sai trạng thái có thể cấp ID đã tồn tại hoặc làm insert tiếp theo thất bại.

### Bài 10 — Role và extension

Một restore hoàn tất nhưng ứng dụng không kết nối được. Những dependency nào cần kiểm tra?

**Gợi ý:** Role, grant, schema usage, extension, default privilege, TLS và cấu hình kết nối.

### Bài 11 — Replica

Vì sao replica không thay thế bản backup dùng để khôi phục sau lệnh DELETE nhầm?

**Gợi ý:** DELETE có thể được replicate; backup/PITR giữ điểm phục hồi trước sự cố.

### Bài 12 — PASS/FAIL

Nếu row count khớp nhưng fingerprint khác, có được đánh dấu PASS không?

**Gợi ý:** Không. Có sai lệch nội dung cần điều tra theo external_key và cột nghiệp vụ.

### Bài 13 — Dữ liệu production

Nếu QA cần dữ liệu giống production, có thể restore nguyên dump production vào môi trường dùng chung không?

**Gợi ý:** Không nên. Cần phê duyệt, masking/ẩn danh, giới hạn quyền, mã hóa và retention phù hợp; ưu tiên synthetic data.

### Bài 14 — Diễn tập

Sau khi sửa một hàng và xóa một payment trên database đích, cách đơn giản nhất để khôi phục trạng thái fixture ban đầu trong bài này là gì?

**Gợi ý:** Tạo lại database đích cô lập rồi restore từ dump gốc, sau đó chạy toàn bộ đối soát.

---

**Kết luận thực hành:** Backup chỉ có giá trị khi bản dump có thể restore và dữ liệu sau restore vượt qua đối soát. Hãy dùng fixture tổng hợp có version và khóa nghiệp vụ ổn định; ghi manifest tại cùng snapshot với backup; restore vào database riêng; so sánh số hàng, trạng thái, tổng tiền, quan hệ, fingerprint và sequence; cuối cùng chạy smoke test bằng role ứng dụng. Một lần restore có bằng chứng PASS mới đủ cơ sở dùng dataset đó cho kiểm thử tiếp theo.
