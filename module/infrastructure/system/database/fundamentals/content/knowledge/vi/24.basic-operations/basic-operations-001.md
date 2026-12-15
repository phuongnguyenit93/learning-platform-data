# Môi trường học tập riêng và nguyên tắc không thử nghiệm trên dữ liệu thật

> **Chương:** Vận hành cơ bản  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Khi học SQL, thử một câu UPDATE, kiểm tra migration hoặc thực hành xóa bản ghi, người học cần một cơ sở dữ liệu có thể thay đổi và làm hỏng mà không ảnh hưởng tới hoạt động thật. Nếu dùng nhầm kết nối production, một câu lệnh viết sai có thể sửa hàng loạt hồ sơ, làm mất dữ liệu, gửi tác động sang hệ thống khác hoặc gây gián đoạn dịch vụ.

**Môi trường học tập riêng (isolated learning environment)** là hệ thống được tạo riêng cho học tập và thử nghiệm, có database, tài khoản, dữ liệu, cấu hình và ranh giới mạng riêng. Môi trường này phải được nhận diện rõ ràng, giới hạn quyền và có thể tái tạo hoặc xóa theo quy trình.

Nguyên tắc trung tâm của bài học là **không chạy thử nghiệm, bài tập, migration chưa kiểm chứng hoặc thao tác phá hủy trên dữ liệu thật**. Hãy dùng dữ liệu tổng hợp được tạo cho mục đích học tập. Một bản sao production đã che một vài trường vẫn có thể chứa thông tin nhận dạng, bí mật hoặc quan hệ dữ liệu có thể khôi phục danh tính; vì vậy, không tự ý sao chép dữ liệu thật sang máy cá nhân, sandbox hay môi trường học tập.

Bài học trình bày cách tách môi trường local, test, staging và production; tạo database cô lập; xây dựng dữ liệu giả; quản lý tài khoản và secrets; kiểm tra đích kết nối; thực hành SQL/migration/backup trong sandbox; và xử lý khi phát hiện đang kết nối nhầm hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cần tách môi trường học tập khỏi production và các môi trường có dữ liệu thật.
2. Phân biệt local, test, development, staging và production theo mục đích, quyền và loại dữ liệu.
3. Tạo một database sandbox riêng bằng container hoặc DBMS cục bộ.
4. Tạo dữ liệu tổng hợp có cấu trúc hợp lệ nhưng không đại diện cho người thật.
5. Tách connection string, tài khoản, secrets và quyền giữa các môi trường.
6. Thiết lập ranh giới mạng và xác nhận danh tính database trước khi chạy lệnh.
7. Thực hành SELECT, INSERT, UPDATE, DELETE, DDL và migration an toàn trong sandbox.
8. Tạo backup và kiểm thử restore bằng dữ liệu giả.
9. Thiết kế guardrail, quy trình review và kiểm thử CI để tránh chạy nhầm vào production.
10. Nhận diện giới hạn của rollback, masking và staging khi đánh giá rủi ro dữ liệu.

## 1. Vì sao không thử nghiệm trên dữ liệu thật?

### 1.1. Một câu lệnh học tập có thể gây hậu quả thật

Các bài thực hành thường có những thao tác như:

- UPDATE để sửa dữ liệu.
- DELETE để kiểm tra điều kiện lọc.
- DROP hoặc ALTER để hiểu cấu trúc schema.
- Chạy migration để thêm, đổi hoặc xóa cột.
- Thử transaction, lock và truy cập đồng thời.
- Import/export dữ liệu.
- Tạo index, trigger, view hoặc stored procedure.
- Kiểm tra quyền truy cập và cấu hình tài khoản.

Những thao tác đó hợp lệ trong môi trường học tập. Trên hệ thống thật, chúng có thể làm sai hồ sơ, ảnh hưởng giao dịch đang chạy, thay đổi quyền, làm mất dữ liệu hoặc tạo tải lớn.

Một câu lệnh thiếu WHERE có thể tác động mọi hàng:

```sql
-- Ví dụ nguy hiểm nếu chạy nhầm trên database thật:
UPDATE students
SET status = 'INACTIVE';
```

Mục đích học tập không làm giảm tác động của câu lệnh. Hãy luyện câu lệnh trên database giả, kiểm tra số hàng bị ảnh hưởng và chỉ thao tác trên môi trường đã xác nhận.

### 1.2. Dữ liệu thật mang theo rủi ro riêng

Dữ liệu production có thể chứa:

- Họ tên, email, số điện thoại và địa chỉ.
- Mã định danh, hồ sơ học tập hoặc lịch sử hoạt động.
- Thông tin thanh toán, hợp đồng hoặc dữ liệu tài chính.
- Token, password hash, thông tin xác thực hoặc dữ liệu kỹ thuật nhạy cảm.
- Quan hệ giữa các bản ghi giúp nhận diện một cá nhân dù một vài trường đã bị che.

Dữ liệu này có thể bị lộ qua terminal, file dump, ảnh chụp màn hình, log, notebook, lịch sử shell, bản backup hoặc repository. Sao chép dữ liệu thật sang một máy ít được bảo vệ làm mở rộng phạm vi rủi ro.

### 1.3. Rollback không phải giấy phép thử trên production

Một số người cho rằng có thể bắt đầu transaction, thử lệnh rồi ROLLBACK nên không có gì nguy hiểm. Cách nghĩ này không an toàn vì:

- Không phải mọi thao tác đều nằm trong transaction hoặc có thể rollback ở mọi DBMS.
- Một số lệnh DDL, tác vụ quản trị hoặc thao tác hệ thống có quy tắc commit riêng.
- Sequence, file, message, email, webhook hoặc dịch vụ bên ngoài có thể không được hoàn tác cùng transaction.
- Truy vấn thử vẫn có thể khóa hàng, tiêu thụ CPU/I/O hoặc làm tăng độ trễ.
- Người thực hiện có thể quên rollback, commit nhầm hoặc chạy trên kết nối khác.
- Kết quả commit có thể không rõ nếu kết nối bị mất trong lúc xác nhận.

Rollback là công cụ điều khiển giao dịch trong sandbox; nó không thay thế ranh giới môi trường an toàn.

## 2. Các môi trường và ranh giới sử dụng

Tên môi trường có thể khác giữa tổ chức, nhưng mục tiêu cần được phân biệt rõ.

| Môi trường | Mục đích | Dữ liệu phù hợp | Quyền điển hình |
|---|---|---|---|
| **Local / learning** | Học, thử SQL, khám phá schema | Dữ liệu tổng hợp | Quyền rộng trong sandbox riêng |
| **Test / CI** | Kiểm thử tự động, regression | Fixture và dữ liệu tổng hợp có thể tái tạo | Quyền do test harness cấp, chỉ trong DB test |
| **Development** | Phát triển tính năng | Dữ liệu tổng hợp | Quyền phát triển giới hạn |
| **Staging** | Diễn tập phát hành và xác nhận tích hợp | Dữ liệu tổng hợp hoặc bộ dữ liệu đã được phê duyệt riêng | Quyền gần production nhưng có kiểm soát |
| **Production** | Phục vụ người dùng và nghiệp vụ thật | Dữ liệu thật theo chính sách | Quyền runtime tối thiểu; thao tác thay đổi cần quy trình |

### 2.1. Local / learning

Đây là nơi phù hợp cho bài tập SQL, thử index, tạo bảng, xóa schema và kiểm tra lỗi. Người học nên tự khởi tạo database hoặc container riêng, dùng cổng localhost và dữ liệu giả.

Có thể tạo lại môi trường khi cần. Việc xóa dữ liệu trong sandbox phải có chủ đích và xác định đúng project/volume trước khi chạy lệnh.

### 2.2. Test / CI

Mỗi lượt kiểm thử nên có database riêng hoặc schema riêng, được tạo từ migration và fixture xác định. Sau khi chạy, môi trường có thể bị hủy và tạo lại.

Không để test suite tự động kết nối tới database development dùng chung, càng không dùng credential production. Một test cần được fail-fast nếu không xác định được database đích.

### 2.3. Development

Development phục vụ công việc lập trình hằng ngày và có thể được nhiều người chia sẻ. Vì vậy, quyền xóa hoặc reset toàn database có thể ảnh hưởng người khác. Cần thống nhất cách tạo schema/branch riêng, tên database theo người hoặc theo feature, và quy trình reset.

### 2.4. Staging

Staging giúp kiểm tra cấu hình và luồng tích hợp gần production. Tuy nhiên, staging không tự động là môi trường an toàn nếu nó chứa bản sao dữ liệu thật hoặc có quyền kết nối tới hệ thống thật.

Hãy dùng dữ liệu tổng hợp. Nếu một tổ chức có ngoại lệ dùng dữ liệu đã biến đổi, việc đó cần quy trình phê duyệt, đánh giá tái nhận dạng, giới hạn truy cập, thời hạn và biện pháp bảo vệ riêng. Người học không tự tạo ngoại lệ này.

### 2.5. Production

Production là môi trường phục vụ nghiệp vụ. Bài tập và thử nghiệm tự do không thuộc môi trường này. Việc quan sát production cần tuân theo quyền và quy trình vận hành; khi cần điều tra, ưu tiên dashboard, log đã kiểm soát và truy vấn chỉ đọc được phê duyệt.

Không chạy lệnh thử, migration chưa diễn tập, benchmark tự phát, DELETE/UPDATE kiểm tra hoặc thao tác DDL trên production.

## 3. Thiết kế một sandbox an toàn

Một sandbox hữu ích cần ranh giới rõ ở nhiều lớp, không chỉ đổi tên database.

### 3.1. Ranh giới tối thiểu

Một môi trường học tập nên có:

- Database hoặc instance riêng.
- Tên database dễ nhận ra là lab/test.
- Tài khoản và mật khẩu chỉ dùng cho sandbox.
- Connection string riêng, không dùng chung secret production.
- Port chỉ bind vào localhost nếu chỉ cần truy cập trên máy.
- Không có quyền ghi vào production hoặc dịch vụ nghiệp vụ.
- Dữ liệu giả được tạo từ script/fixture.
- Backup riêng, có thể xóa và phục hồi an toàn.
- Log không chứa credential hoặc dữ liệu nhạy cảm.
- Quy trình reset xác định đúng database và volume.

### 3.2. Cô lập bằng container

Container giúp tạo DBMS nhất quán mà không cần cài trực tiếp nhiều phiên bản trên máy. Ví dụ dưới đây tạo PostgreSQL local:

```yaml
services:
  db:
    image: postgres:17
    env_file:
      - .env
    environment:
      POSTGRES_DB: learning_lab
      POSTGRES_USER: lab_owner
    ports:
      - "127.0.0.1:55432:5432"
    volumes:
      - lab_pgdata:/var/lib/postgresql/data

volumes:
  lab_pgdata:
```

Tạo file **.env.example** với mật khẩu giả dành riêng cho máy local:

```text
POSTGRES_PASSWORD=replace-with-a-local-only-random-password
```

Sao chép thành **.env**, thay bằng secret ngẫu nhiên của sandbox và không commit file **.env** vào repository. File compose dùng **env_file** để chuyển biến vào container. Không tái sử dụng password từ bất kỳ môi trường thật nào.

Port mapping **127.0.0.1:55432:5432** chỉ bind trên loopback của máy. Nếu bỏ địa chỉ loopback và publish port trên mọi interface, database có thể được truy cập từ mạng rộng hơn tùy firewall.

### 3.3. Khởi động và xác nhận container

Chạy các lệnh trong đúng thư mục chứa file compose và file **.env**:

```powershell
docker compose up -d
docker compose ps
docker compose logs db
```

Kiểm tra container có trạng thái running theo cấu hình và log không có lỗi khởi tạo. Sau đó kết nối tới cổng local đã định:

```text
Host: 127.0.0.1
Port: 55432
Database: learning_lab
User: lab_owner
```

Đây là ví dụ minh họa. Hãy chọn tag image đã được tổ chức hỗ trợ và kiểm thử; với pipeline cần tái lập chính xác, có thể pin cả digest của image. Không lấy image mới nhất một cách không kiểm soát cho môi trường kiểm thử quan trọng.

### 3.4. Phân biệt dữ liệu bền vững và dữ liệu tạm

Named volume **lab_pgdata** giữ dữ liệu qua lần dừng container. Điều này thuận tiện cho học nhiều buổi, nhưng cần nhớ dữ liệu không tự biến mất khi container dừng.

Nếu cần môi trường tạm thời, có thể tạo database/project riêng hoặc dùng volume riêng theo lượt thực hành. Chỉ xóa volume sau khi xác nhận đúng project và chắc chắn không cần dữ liệu. Lệnh xóa volume là thao tác phá hủy dữ liệu local:

```powershell
docker compose down -v
```

Chỉ chạy lệnh này trong thư mục sandbox do bạn sở hữu, sau khi xác nhận project compose và volume đích. Không chạy lệnh reset tương tự trên host hoặc project dùng chung khi chưa xác minh quyền và phạm vi.

## 4. Xác nhận đúng database trước khi thực hành

Không dựa vào màu terminal, tên tab hoặc trí nhớ để xác định môi trường. Trước thao tác có tác động, kiểm tra thông tin kết nối từ chính phiên DBMS.

### 4.1. Kiểm tra danh tính phiên PostgreSQL

```sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    inet_server_addr() AS server_address,
    inet_server_port() AS server_port,
    current_setting('server_version') AS server_version;
```

Với sandbox ví dụ, database phải là **learning_lab** và cổng phải đúng với cấu hình local. Địa chỉ server có thể là NULL khi dùng Unix socket; cần hiểu transport thực tế thay vì coi NULL là lỗi.

### 4.2. Xác nhận ở tầng ứng dụng

Ứng dụng có thể kiểm tra cả môi trường cấu hình và database thực tế:

```python
ALLOWED_ENVIRONMENTS = {"local", "test"}
ALLOWED_DATABASES = {"learning_lab", "learning_test"}

if settings.environment not in ALLOWED_ENVIRONMENTS:
    raise RuntimeError("This operation is allowed only in local/test")

actual_database = connection.execute(
    "SELECT current_database()"
).fetchone()[0]

if actual_database not in ALLOWED_DATABASES:
    raise RuntimeError("Unexpected database target")
```

Đây là guardrail bổ sung, không phải cơ chế bảo mật duy nhất. Tên database có thể bị cấu hình sai hoặc bị giả mạo. Cần kiểm tra hostname/port, credential, network boundary và quyền DB thực tế. Với DBMS khác, dùng truy vấn tương ứng để xác minh server và database.

### 4.3. Dùng fail-closed

Nếu không xác định được môi trường hoặc database đích, dừng thao tác. Không đoán rằng kết nối “chắc là local”. Khi thiếu thông tin, yêu cầu người quản trị xác nhận cấu hình thay vì tiếp tục chạy lệnh.

Một quy tắc vận hành hữu ích: mọi script có thể thay đổi dữ liệu phải yêu cầu xác nhận target rõ ràng, ghi target vào output và từ chối môi trường không nằm trong allowlist.

## 5. Tạo dữ liệu tổng hợp

Dữ liệu tổng hợp (synthetic data) được tạo ra để mô phỏng cấu trúc và quy tắc nghiệp vụ mà không dùng bản ghi của người thật.

### 5.1. Dữ liệu giả phải hợp lệ về cấu trúc

Một fixture tốt nên tôn trọng:

- Kiểu dữ liệu và độ dài cột.
- Primary key và foreign key.
- UNIQUE, NOT NULL và CHECK.
- Quan hệ một-nhiều và nhiều-nhiều.
- Phân bố trạng thái và thời gian phù hợp với bài tập.
- Các trường hợp biên như chuỗi rỗng, Unicode, ngày nhuận và giá trị lớn.

Không cần dữ liệu giả giống hệt phân bố production nếu mục tiêu chỉ là học cú pháp. Nếu cần kiểm thử hiệu năng hoặc phân bố dữ liệu, hãy tạo dữ liệu tổng hợp theo mô hình thống kê đã xác định.

### 5.2. Ví dụ fixture đơn giản

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
        CHECK (status IN ('ACTIVE', 'PAUSED', 'COMPLETED'))
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    UNIQUE (student_id, course_id)
);

INSERT INTO students (student_id, full_name, email, status)
VALUES
    (101, 'Nguyen An Lab', 'student101@example.invalid', 'ACTIVE'),
    (102, 'Tran Binh Lab', 'student102@example.invalid', 'PAUSED'),
    (103, 'Le Chi Lab', 'student103@example.invalid', 'COMPLETED');

INSERT INTO courses (course_id, course_name)
VALUES
    (201, 'SQL Fundamentals'),
    (202, 'Database Design');

INSERT INTO enrollments
    (enrollment_id, student_id, course_id, enrolled_at)
VALUES
    (301, 101, 201, DATE '2026-01-10'),
    (302, 102, 202, DATE '2026-01-12');
```

Miền email **example.invalid** được dành cho ví dụ và không đại diện địa chỉ liên hệ thật. Tên và mã trong fixture là dữ liệu hư cấu. Không thay fixture bằng danh sách học viên thật để bài tập trông “thực tế hơn”.

### 5.3. Sinh dữ liệu quy mô lớn

Khi cần kiểm thử index, query plan hoặc pagination với nhiều hàng, có thể sinh dữ liệu giả bằng script hoặc công cụ chuyên dụng. Hãy cố định seed để kết quả có thể tái lập:

```python
from random import Random

rng = Random(20261215)

statuses = ["ACTIVE", "PAUSED", "COMPLETED"]

def synthetic_student(student_id):
    return {
        "student_id": student_id,
        "full_name": f"Student Lab {student_id}",
        "email": f"student{student_id}@example.invalid",
        "status": rng.choice(statuses),
    }
```

Ví dụ dùng tên/mã theo số thứ tự để tránh vô tình sinh thông tin cá nhân. Với bài tập cần tên đa dạng, dùng bộ dữ liệu hư cấu hoặc thư viện sinh dữ liệu giả; kiểm tra license, cấu hình locale và bảo đảm không nhập dữ liệu cá nhân từ nguồn ngoài.

### 5.4. Không dùng dữ liệu thật đã che như một lối tắt

Masking, tokenization và pseudonymization có thể giảm khả năng nhận dạng trực tiếp nhưng không bảo đảm dữ liệu vô danh. Các tổ hợp như tuổi, khu vực, thời điểm, lớp học, lịch sử giao dịch hoặc quan hệ giữa bảng có thể giúp tái nhận dạng.

Vì vậy:

- Không tự xuất production dump về máy local.
- Không chép backup production vào sandbox.
- Không tải file CSV thật lên notebook hoặc dịch vụ trực tuyến.
- Không dùng ảnh chụp màn hình chứa thông tin thật làm fixture.
- Không giả định xóa tên/email là đủ.
- Chỉ dùng dữ liệu đã được phê duyệt theo quy trình riêng nếu tổ chức có ngoại lệ; bài thực hành mặc định vẫn dùng dữ liệu tổng hợp.

## 6. Tài khoản và quyền riêng cho sandbox

Tách database không đủ nếu tài khoản sandbox vẫn có quyền trên hệ thống thật. Mỗi môi trường cần credential riêng và quyền tối thiểu.

### 6.1. Tách owner và tài khoản ứng dụng

Trong sandbox PostgreSQL, có thể tạo role ứng dụng riêng:

```sql
CREATE ROLE lab_app LOGIN PASSWORD 'local-only-change-this-password';

GRANT CONNECT ON DATABASE learning_lab TO lab_app;
GRANT USAGE ON SCHEMA public TO lab_app;

GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE students, courses, enrollments
TO lab_app;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO lab_app;
```

Mật khẩu trong ví dụ chỉ là placeholder local. Trong thực hành thật, đặt mật khẩu ngẫu nhiên qua công cụ tương tác hoặc secret store, không lưu trong source code hay tài liệu. Tài khoản owner dùng cho tạo schema/migration; tài khoản runtime chỉ có quyền cần thiết cho bài tập.

### 6.2. Không dùng superuser cho ứng dụng

Superuser có thể bỏ qua nhiều ranh giới bảo vệ và thay đổi quyền, schema hoặc cấu hình. Chỉ dùng tài khoản quản trị trong sandbox khi bài tập yêu cầu rõ và người học hiểu phạm vi.

Với ứng dụng thường ngày:

- Tách tài khoản migration khỏi tài khoản runtime.
- Tách read-only khỏi read-write khi nghiệp vụ cho phép.
- Không cấp quyền tạo role hoặc database cho tài khoản ứng dụng.
- Không tái sử dụng credential giữa local, test, staging và production.
- Xoay vòng hoặc hủy credential sandbox khi không còn cần.

### 6.3. Quyền file và secrets

Bảo vệ file cấu hình chứa password bằng quyền filesystem phù hợp. Đưa .env, file dump, certificate riêng và credential vào .gitignore theo dự án. Không đưa secret vào command line nếu shell history hoặc process listing có thể ghi lại; ưu tiên secret manager hoặc prompt tương tác.

Nếu secret từng bị commit, xóa khỏi file hiện tại chưa đủ; cần rotate/revoke vì lịch sử Git hoặc artifact có thể vẫn chứa giá trị cũ.

## 7. Cô lập mạng và dịch vụ phụ thuộc

Một sandbox an toàn cần tránh vô tình gửi email, thanh toán, webhook hoặc truy vấn tới dịch vụ thật.

### 7.1. Chỉ mở đường mạng cần thiết

- Bind database vào localhost nếu chỉ máy hiện tại cần truy cập.
- Không mở cổng DB ra Internet.
- Dùng firewall/security group để giới hạn nguồn truy cập.
- Không cho sandbox route tới subnet production nếu không có nhu cầu được phê duyệt.
- Dùng DNS/hostname dễ phân biệt cho lab.
- Không dùng tunnel hoặc port-forward tới DB thật để “tiện học”.

### 7.2. Dùng dịch vụ giả lập

Nếu bài tập có email, thanh toán, queue hoặc object storage, dùng mock server, local emulator hoặc test account được tạo riêng. Không dùng API key production.

Ví dụ, một luồng đăng ký học có thể ghi sự kiện email vào bảng outbox nhưng không gửi email thật. Test worker có thể ghi nội dung vào console hoặc mailbox giả.

### 7.3. Tách endpoint và cấu hình

Dùng cấu hình tường minh theo môi trường:

```text
LOCAL_DATABASE_URL = connection tới learning_lab trên localhost
TEST_DATABASE_URL  = connection tới database riêng cho CI
STAGING_DATABASE_URL = secret và endpoint staging được quản lý
PRODUCTION_DATABASE_URL = secret production do runtime được cấp
```

Các giá trị thực nên được cung cấp qua secret manager hoặc môi trường triển khai. Không đặt endpoint production làm giá trị mặc định trong file .env.example hoặc cấu hình developer.

## 8. Thực hành SQL an toàn trong sandbox

### 8.1. Kiểm tra trước khi sửa

Bắt đầu bằng SELECT để hiểu phạm vi:

```sql
SELECT student_id, full_name, status
FROM students
WHERE student_id = 101;
```

Trước UPDATE hoặc DELETE, kiểm tra điều kiện bằng SELECT cùng WHERE. Xác định số hàng dự kiến và khóa chính. Với bài học, dùng dữ liệu giả và xác nhận database là learning_lab.

### 8.2. Thử UPDATE với phạm vi hẹp

```sql
UPDATE students
SET status = 'PAUSED'
WHERE student_id = 101;
```

Sau thao tác, đọc lại hàng để xác nhận kết quả:

```sql
SELECT student_id, status
FROM students
WHERE student_id = 101;
```

Trong sandbox, có thể thử các điều kiện khác nhau để hiểu số hàng bị ảnh hưởng. Không xóa WHERE để “xem chuyện gì xảy ra” trên hệ thống thật.

### 8.3. Dùng transaction cho bài tập

```sql
BEGIN;

UPDATE students
SET status = 'ACTIVE'
WHERE student_id = 102;

SELECT student_id, status
FROM students
WHERE student_id = 102;

ROLLBACK;
```

Đây là bài thực hành trên sandbox. Sau rollback, trạng thái phải trở về giá trị trước transaction. Hãy xác minh bằng một SELECT mới.

### 8.4. DELETE và DDL

Có thể học DELETE, DROP, ALTER và TRUNCATE trong database dùng riêng. Trước khi chạy, xác nhận tên database, schema, quyền và dữ liệu có thể xóa. Tạo lại sandbox từ migration/fixture sau bài tập nếu cần.

Một lệnh DDL hoặc lệnh quản trị có thể có quy tắc transaction khác nhau giữa DBMS. Không dựa vào giả định rằng ROLLBACK luôn hoàn tác được mọi thao tác.

## 9. Migration và thay đổi schema

Migration thay đổi cấu trúc database và đôi khi cả dữ liệu. Đây là nơi dễ gây tác động rộng nếu chạy nhầm môi trường.

### 9.1. Quy trình diễn tập migration

Một quy trình an toàn:

1. Tạo sandbox mới từ phiên bản schema đã biết.
2. Nạp fixture tổng hợp.
3. Xác nhận database đích và phiên bản DBMS.
4. Chạy migration trong sandbox.
5. Kiểm tra schema, dữ liệu, index và constraint sau migration.
6. Chạy test ứng dụng và truy vấn quan trọng.
7. Thử đường rollback nếu migration hỗ trợ.
8. Ghi nhận thời gian chạy và tác động khóa.
9. Hủy hoặc giữ sandbox theo chính sách học tập.

### 9.2. Migration không phải lúc nào cũng đảo ngược được

Ví dụ thêm cột nullable thường dễ hoàn tác hơn việc xóa cột đã chứa dữ liệu. Một migration có thể làm mất thông tin nếu drop/overwrite cột hoặc đổi kiểu không bảo toàn giá trị.

Vì vậy, kiểm tra migration trên fixture không đủ nếu chưa có dữ liệu đại diện cho các trường hợp biên. Tạo fixture cho NULL, chuỗi dài, Unicode, giá trị ngoài miền và quan hệ khóa ngoại.

### 9.3. Không chạy migration trực tiếp để thử trên production

Trước khi phát hành, migration phải được review, diễn tập trên môi trường phù hợp, có backup/restore plan và cửa sổ thay đổi theo quy trình tổ chức. Bài học và thử nghiệm tự do chỉ chạy trong sandbox.

## 10. Backup và restore trong môi trường học tập

Backup là bản sao để phục hồi. Bài tập backup/restore phải dùng dữ liệu giả và đích restore riêng.

### 10.1. Tạo backup sandbox

Ví dụ PostgreSQL:

```powershell
pg_dump -Fc -h 127.0.0.1 -p 55432 -U lab_owner -d learning_lab -f learning_lab.dump
```

File dump cũng cần được bảo vệ vì nó chứa toàn bộ dữ liệu trong database. Dù chỉ có dữ liệu giả, hãy đặt file trong thư mục sandbox, không đưa vào repository nếu không cần.

### 10.2. Restore sang database mới

Tạo database đích riêng rồi restore:

```powershell
createdb -h 127.0.0.1 -p 55432 -U lab_owner learning_restore_test
pg_restore -h 127.0.0.1 -p 55432 -U lab_owner -d learning_restore_test learning_lab.dump
```

Sau restore, kiểm tra số bảng, số hàng, constraint, index và truy vấn mẫu. Không restore đè lên database khác chỉ vì tên gần giống.

### 10.3. Kiểm tra backup có dùng được không

Một file dump tồn tại chưa chứng minh có thể khôi phục. Cần thử restore thực tế vào database mới, xác minh tính toàn vẹn và đo thời gian. Với hệ thống thật, quy trình backup/restore phải theo runbook và được người có thẩm quyền phê duyệt; không dùng production backup làm dữ liệu học.

## 11. Kiểm thử tự động và database tạm thời

CI có thể tạo DB riêng cho mỗi job để tránh test ảnh hưởng lẫn nhau.

### 11.1. Fixture có thể tái lập

Một test suite nên:

- Tạo schema từ migration.
- Nạp fixture tổng hợp với seed xác định.
- Chạy test trong database dành riêng.
- Dọn dữ liệu sau test hoặc hủy database/instance.
- Không phụ thuộc thứ tự test.
- Không đọc dữ liệu từ môi trường ngoài.

### 11.2. Tách database theo job

Nếu nhiều job CI cùng dùng một database, test có thể xóa dữ liệu của job khác hoặc gây race condition. Dùng database/schema riêng theo job ID hoặc container DB riêng, tùy khả năng nền tảng.

Không để pipeline dùng chung một biến connection string mặc định có thể trỏ tới staging/production.

### 11.3. Chặn test nếu target sai

Test harness nên kiểm tra environment và database name trước khi chạy fixture hoặc cleanup. Nếu không khớp allowlist, test phải fail trước khi gửi lệnh SQL. Các bước cleanup phải chỉ xóa schema/database được tạo bởi chính job đó.

## 12. Quy tắc an toàn trước thao tác có tác động

Dùng checklist ngắn trước khi chạy UPDATE, DELETE, DDL, migration, import hoặc restore:

1. **Môi trường:** local, test hay sandbox đã được xác nhận?
2. **Máy chủ:** hostname/IP và port có đúng máy lab không?
3. **Database:** tên database có đúng allowlist không?
4. **Tài khoản:** user có đúng quyền và credential riêng không?
5. **Dữ liệu:** dữ liệu là tổng hợp, không phải dữ liệu thật?
6. **Phạm vi:** câu lệnh tác động những bảng/hàng nào?
7. **Số lượng:** số hàng dự kiến có hợp lý không?
8. **Khả năng phục hồi:** có fixture hoặc backup sandbox để tạo lại không?
9. **Tác động phụ:** có trigger, queue, webhook, email hoặc dịch vụ ngoài nào được kích hoạt không?
10. **Bằng chứng:** có log hoặc output xác nhận target và kết quả không?

Nếu bất kỳ câu trả lời nào chưa rõ, dừng và xác minh. Không dựa vào việc câu lệnh “trông có vẻ vô hại”.

## 13. Guardrail cho script và công cụ quản trị

### 13.1. Yêu cầu xác nhận target tường minh

Script có tác động nên yêu cầu tham số môi trường rõ ràng như --environment local và từ chối giá trị khác. Không tự suy luận từ tên branch Git hoặc hostname của máy.

### 13.2. Kiểm tra allowlist ở nhiều lớp

Có thể kết hợp:

- Environment variable phải là local/test.
- Database name phải nằm trong allowlist sandbox.
- Host/port phải khớp cấu hình local.
- Credential phải là tài khoản lab.
- Network route không tới subnet production.
- Tài khoản DB không có quyền trên production.

Không một kiểm tra tên database đơn lẻ nào đủ bảo vệ. Nếu một lớp cấu hình sai, lớp khác vẫn phải chặn.

### 13.3. Preview trước khi thực thi

Với script sửa dữ liệu, cung cấp chế độ preview hoặc dry run:

- In environment và database đích.
- Hiển thị câu lệnh/đối tượng sẽ bị tác động ở mức an toàn.
- Đếm số hàng phù hợp điều kiện.
- Yêu cầu xác nhận rõ khi phạm vi vượt ngưỡng trong sandbox.
- Ghi kết quả thực thi và số hàng thay đổi.

Dry run cũng cần chạy trên sandbox; một SELECT preview trên production vẫn phải tuân thủ quyền và quy trình truy cập production.

### 13.4. Không xem confirmation prompt là ranh giới duy nhất

Người dùng có thể nhấn nhầm hoặc script có thể bỏ qua prompt trong automation. Hãy dùng quyền DB, network isolation và allowlist làm ranh giới kỹ thuật. Prompt chỉ là lớp nhắc nhở bổ sung.

## 14. Khi phát hiện kết nối nhầm môi trường

Nếu nhận ra terminal hoặc ứng dụng đang kết nối tới database không dự kiến:

1. Dừng ngay thao tác đang chuẩn bị chạy.
2. Không thử thêm câu SQL để “xem có phải production không”.
3. Nếu chưa gửi lệnh thay đổi, đóng phiên theo cách an toàn và báo người phụ trách nếu cần.
4. Nếu đã gửi lệnh, không tự chạy thêm lệnh sửa chữa hoặc rollback khi chưa hiểu trạng thái transaction.
5. Ghi lại thời điểm, công cụ, target đã hiển thị và câu lệnh đã gửi; không sao chép dữ liệu nhạy cảm vào báo cáo.
6. Báo quản trị viên/đội vận hành theo quy trình sự cố của tổ chức.
7. Để người có thẩm quyền đánh giá transaction, lock, dữ liệu bị tác động và nhu cầu phục hồi.
8. Sau khi xử lý, sửa cấu hình và thêm guardrail để tránh lặp lại.

Nếu transaction chắc chắn vẫn mở, người có trách nhiệm có thể quyết định rollback theo runbook. Nhưng khi trạng thái commit không rõ hoặc có tác động ngoài DB, không tự phỏng đoán kết quả.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Dùng production để thử một câu SQL nhỏ | Câu lệnh có thể tác động dữ liệu hoặc tải thật | Dùng sandbox và fixture |
| Dùng chung connection string giữa môi trường | Dễ chạy nhầm target khi đổi cấu hình | Secret và endpoint riêng |
| Chỉ đổi tên database thành test | Database vẫn có thể nằm trên server thật hoặc có quyền rộng | Xác minh host, port, credential và network |
| Copy production dump về laptop | Mở rộng nơi lưu dữ liệu nhạy cảm | Tạo dữ liệu tổng hợp |
| Nghĩ masking vài cột là vô danh | Có thể tái nhận dạng qua tổ hợp dữ liệu | Không tự ý sao chép; cần phê duyệt riêng nếu ngoại lệ |
| Cho ứng dụng lab dùng superuser | Lỗi code có thể phá toàn instance | Tách owner và role runtime |
| Publish cổng DB ra mọi interface | Người khác trên mạng có thể truy cập nếu firewall cho phép | Bind localhost và giới hạn firewall |
| Nghĩ rollback hoàn tác mọi thứ | Có thao tác ngoài transaction hoặc tác động ngoài DB | Chỉ thử trong sandbox |
| Dùng chung database cho nhiều test job | Test có thể xóa hoặc ghi đè dữ liệu nhau | DB/schema/container riêng theo job |
| Restore đè lên database đang dùng | Có thể làm mất dữ liệu đích | Restore vào database mới trong sandbox |
| Xóa volume mà không kiểm tra project | Có thể xóa dữ liệu local cần giữ hoặc dữ liệu của người khác | Xác nhận project và volume trước |
| Chỉ dựa vào prompt xác nhận | Người dùng hoặc automation có thể bỏ qua | Guardrail bằng quyền, mạng và allowlist |
| Để .env hoặc dump trong Git | Secret và dữ liệu có thể tồn tại trong lịch sử repo | Ignore, kiểm tra và rotate secret |
| Gọi email/webhook thật trong bài test | Tác động ra ngoài database không rollback được | Mock hoặc endpoint giả lập |
| Coi staging luôn an toàn | Staging có thể chứa dữ liệu thật và quyền rộng | Kiểm tra dữ liệu, credential và network |

## 16. Tình huống thực hành: tạo môi trường học SQL riêng

Bạn cần học SELECT, JOIN, UPDATE, transaction, index và backup bằng PostgreSQL.

### 16.1. Chuẩn bị

1. Tạo một thư mục sandbox riêng trong workspace học tập.
2. Tạo file compose với service PostgreSQL và port loopback.
3. Tạo .env chứa password local-only; bảo đảm .env không được commit.
4. Khởi động container và xác nhận container đang chạy.
5. Kết nối tới 127.0.0.1:55432, database learning_lab.
6. Chạy truy vấn xác nhận current database, user và server version.

### 16.2. Tạo schema và dữ liệu giả

Chạy các lệnh tạo bảng students, courses, enrollments và fixture ở phần 5. Kiểm tra:

```sql
SELECT COUNT(*) FROM students;
SELECT COUNT(*) FROM courses;
SELECT COUNT(*) FROM enrollments;
```

Kết quả mong đợi lần lượt là 3, 2 và 2 hàng. Kiểm tra khóa ngoại bằng cách thử insert một enrollment với student_id không tồn tại trong sandbox; DBMS phải từ chối do foreign key.

### 16.3. Thực hành có kiểm soát

- SELECT học viên theo status.
- JOIN học viên với enrollment và course.
- UPDATE status của một student_id xác định.
- BEGIN, UPDATE, SELECT, ROLLBACK và xác nhận dữ liệu trở lại.
- Tạo index cho cột thường lọc rồi so sánh EXPLAIN.
- Tạo backup custom format.
- Restore sang database learning_restore_test.
- Đếm lại hàng và chạy truy vấn JOIN sau restore.

### 16.4. Kiểm tra ranh giới

Trước mỗi nhóm thao tác, chạy truy vấn xác nhận database. Dùng tài khoản lab_app cho truy vấn ứng dụng và chỉ dùng lab_owner khi cần tạo schema hoặc migration. Không cấu hình endpoint production vào file compose, .env hoặc IDE connection profile.

### 16.5. Kết thúc buổi học

Nếu cần giữ kết quả, lưu script schema và fixture để tái tạo; giữ dump giả trong thư mục được kiểm soát. Nếu muốn reset, xác nhận đúng project và volume trước khi xóa. Ghi lại phiên bản image và các lệnh đã dùng để lần học sau có thể lặp lại.

## 17. Checklist môi trường học tập an toàn

Trước khi bắt đầu bài thực hành:

- [ ] Database hoặc container được tạo riêng cho học tập.
- [ ] Tên database thể hiện rõ đây là lab/test.
- [ ] Host và port đã được xác nhận; chỉ mở trên localhost nếu phù hợp.
- [ ] Credential riêng, không dùng secret từ môi trường thật.
- [ ] Tài khoản runtime có quyền tối thiểu.
- [ ] Dữ liệu là synthetic fixture, không phải production dump.
- [ ] Không có endpoint email, payment, webhook hoặc dịch vụ thật trong luồng test.
- [ ] File .env, secret và dump không bị commit vào repository.
- [ ] Script có kiểm tra environment/database allowlist.
- [ ] Có cách tái tạo schema và fixture.
- [ ] Backup/restore chỉ dùng dữ liệu sandbox và đích restore riêng.
- [ ] Đã xác định phạm vi và số hàng trước UPDATE/DELETE.
- [ ] Đã kiểm tra trigger, cascade và tác động phụ của câu lệnh.
- [ ] Cleanup chỉ nhắm đúng project, database và volume sandbox.
- [ ] Có quy trình dừng và báo cáo khi phát hiện kết nối nhầm.

## 18. Bài tập tự kiểm tra

**Câu 1.** Vì sao không nên dùng production để thử một câu UPDATE hoặc DELETE dù chỉ định rollback?

**Câu 2.** Phân biệt local, test, staging và production theo mục đích sử dụng.

**Câu 3.** Một database có tên learning_test có đủ chứng minh nó an toàn để thử nghiệm không? Vì sao?

**Câu 4.** Nêu ít nhất năm lớp cô lập của một sandbox.

**Câu 5.** Vì sao port database trong ví dụ compose được bind vào 127.0.0.1?

**Câu 6.** Dữ liệu tổng hợp khác dữ liệu production đã masking ở điểm nào?

**Câu 7.** Nêu ba rủi ro khi sao chép production dump sang máy cá nhân.

**Câu 8.** Vì sao nên tách database owner khỏi tài khoản runtime?

**Câu 9.** Trước khi chạy UPDATE hoặc DELETE, cần xác minh những gì?

**Câu 10.** Vì sao rollback không bảo đảm hoàn tác email, webhook hoặc message đã gửi ra ngoài?

**Câu 11.** Nêu các bước diễn tập migration trong sandbox.

**Câu 12.** Vì sao backup chỉ được coi là đáng tin sau khi đã thử restore?

**Câu 13.** Làm sao ngăn một test job xóa database của job CI khác?

**Câu 14.** Nêu ít nhất bốn kiểm tra nên có trong guardrail của script quản trị.

**Câu 15.** Nếu không xác định được database đích, script nên làm gì?

**Câu 16.** Vì sao staging không mặc nhiên là môi trường an toàn?

**Câu 17.** Khi phát hiện đang kết nối nhầm production trước khi chạy lệnh thay đổi, nên làm gì?

**Câu 18.** Khi một lệnh đã chạy và kết quả commit không rõ, vì sao không nên tự chạy thêm lệnh sửa chữa?

**Câu 19.** Trong tình huống thực hành, vì sao cần kiểm tra số hàng sau khi nạp fixture và sau khi restore?

**Câu 20.** Hãy đề xuất một quy trình ngắn để tạo, sử dụng và kết thúc sandbox cho buổi học SQL.

### Đáp án gợi ý

1. Lệnh có thể gây tác động thật trước rollback; không phải mọi thao tác đều rollback được, truy vấn vẫn giữ lock/tốn tài nguyên và có thể tạo tác động ngoài DB.
2. Local dành cho học/phát triển trên máy; test dành cho kiểm thử có thể tái tạo; staging diễn tập phát hành; production phục vụ nghiệp vụ thật và bị giới hạn quyền.
3. Không. Nó có thể nằm trên server thật, có quyền rộng hoặc chứa dữ liệu thật; phải xác minh host, port, credential, network và loại dữ liệu.
4. Database riêng, credential riêng, quyền riêng, network riêng, fixture tổng hợp, secrets riêng, giới hạn cổng, backup riêng và guardrail.
5. Để chỉ cho phép kết nối qua loopback của máy local, giảm khả năng máy khác trên mạng truy cập trực tiếp.
6. Synthetic data được tạo mới và không đại diện bản ghi thật; dữ liệu masking vẫn có thể giữ quan hệ hoặc tổ hợp thuộc tính cho phép tái nhận dạng.
7. Lộ dữ liệu cá nhân, rò rỉ qua dump/log/repository và mở rộng phạm vi truy cập ngoài hệ thống được bảo vệ.
8. Owner cần tạo schema/migration; runtime chỉ cần quyền nghiệp vụ. Tách quyền giảm hậu quả khi code hoặc credential ứng dụng bị lộ.
9. Environment, host/port, database, user, loại dữ liệu, điều kiện WHERE, số hàng dự kiến, trigger/cascade và khả năng tái tạo.
10. Email/webhook/message có thể đã được dịch vụ ngoài nhận; transaction DB không điều khiển rollback của hệ thống bên ngoài.
11. Tạo sandbox, nạp fixture, xác nhận target, chạy migration, kiểm tra schema/dữ liệu/constraint, test ứng dụng, thử rollback nếu hỗ trợ và ghi nhận kết quả.
12. File có thể bị hỏng, thiếu quyền, thiếu object hoặc không tương thích; chỉ restore thực tế mới kiểm tra được khả năng phục hồi.
13. Cấp database/schema/container riêng theo job ID và cleanup chỉ xóa tài nguyên do job đó tạo.
14. Kiểm tra environment allowlist, database name, hostname/port, credential/role, network và phạm vi tác động.
15. Fail closed, dừng thao tác và yêu cầu xác minh; không đoán target.
16. Staging có thể chứa dữ liệu thật, credential rộng hoặc kết nối tới dịch vụ thật; cần đánh giá cả data, quyền và network.
17. Dừng, không chạy thêm SQL thử, đóng phiên an toàn và báo người phụ trách theo quy trình nếu cần.
18. Trạng thái transaction có thể không rõ và lệnh bổ sung có thể làm tình hình nặng hơn; cần người có thẩm quyền kiểm tra trạng thái theo runbook.
19. Để xác nhận fixture đúng số lượng và restore giữ nguyên cấu trúc, dữ liệu, constraint.
20. Tạo database/container riêng, cấu hình secret local, nạp fixture tổng hợp, xác nhận target, thực hành theo checklist, backup/restore nếu cần, rồi giữ hoặc xóa đúng sandbox theo chủ đích.

## Ghi nhớ

- Học SQL, thử migration, benchmark và thao tác phá hủy chỉ diễn ra trong **môi trường sandbox riêng** với dữ liệu tổng hợp.
- Local, test, development, staging và production có mục đích, quyền và dữ liệu khác nhau; tên database không đủ để chứng minh target an toàn.
- Tách database, credential, network, secret và quyền; dùng fail-closed guardrail để từ chối target không rõ.
- Không tự ý sao chép production dump, kể cả đã masking một số trường; dữ liệu có thể tái nhận dạng qua thuộc tính và quan hệ.
- Rollback không hoàn tác mọi DDL, tác động ngoài DB hoặc chi phí tài nguyên; không dùng rollback làm lý do thử trên production.
- Trước thao tác có tác động, xác nhận môi trường, máy chủ, database, tài khoản, dữ liệu và phạm vi hàng bị ảnh hưởng.
- Backup phải được restore thử trong sandbox; cleanup phải nhắm đúng database, project và volume đã xác nhận.
