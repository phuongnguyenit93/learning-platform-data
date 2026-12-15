# Ánh xạ quan hệ một–một và bảo đảm tính duy nhất

## 1. Bài toán: “mỗi người một hồ sơ” có đơn giản như nghe thấy?

Một nền tảng học tập lưu thông tin học viên trong bảng `learners` và muốn bổ sung **hồ sơ mở rộng** chứa ngôn ngữ ưu tiên, tiểu sử và tùy chọn cá nhân. Yêu cầu nghiệp vụ là:

> Mỗi học viên có **tối đa một** hồ sơ mở rộng; mỗi hồ sơ mở rộng phải thuộc về **đúng một** học viên.

Nếu chỉ tạo một cột `learner_id` trong bảng hồ sơ, hai dòng hồ sơ có thể cùng trỏ tới một học viên. Lúc đó quan hệ thực tế là **một–nhiều (1–N)**, cho dù người thiết kế đặt tên bảng là “hồ sơ một–một”.

Để mô hình hóa đúng **một–một (1–1)**, phải hiểu **bội số của quan hệ**, **tính bắt buộc/tùy chọn** và ràng buộc ở cấp cơ sở dữ liệu. Trong chương **Thiết kế quan hệ** của học phần **DATABASE_FUNDAMENTALS**, bài này tập trung vào hai cách ánh xạ 1–1 phổ biến:

1. **Khóa chính dùng chung (*shared primary key*):** khóa của bảng phụ đồng thời là khóa ngoại đến bảng chính.
2. **Khóa ngoại có ràng buộc duy nhất (*foreign key + UNIQUE*):** bảng phụ có khóa riêng; cột liên kết được ràng buộc không trùng.

Bài học cũng chỉ ra khi nào **không cần tách bảng**, cách xử lý `NULL`, ý nghĩa của `ON DELETE`, các trường hợp yêu cầu 1–1 bắt buộc ở cả hai phía, và bẫy khi dữ liệu thay đổi theo thời gian.

**Mục tiêu học tập:** Sau bài, người học có thể đọc đúng ký hiệu 1–1/0..1; chọn vị trí FK; viết DDL PostgreSQL có `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE` và `NOT NULL`; chứng minh một lược đồ chỉ cho phép tối đa một bản ghi liên kết; phân biệt “tối đa một” với “bắt buộc có một”; thiết kế truy vấn, xử lý dữ liệu cũ và giao dịch an toàn.

Các ví dụ SQL sử dụng **PostgreSQL**. Ý tưởng nền tảng dùng được với nhiều hệ quản trị quan hệ, nhưng chi tiết về `NULL` trong `UNIQUE`, chỉ mục có điều kiện và ràng buộc trì hoãn phụ thuộc sản phẩm/phiên bản.

## 2. Quan hệ một–một được mô tả bằng hai hướng

**Quan hệ 1–1** nói rằng một bản ghi ở phía A liên kết với **tối đa một** bản ghi ở phía B, và một bản ghi ở phía B liên kết với **tối đa một** bản ghi ở phía A.

Điều này **không tự nói** mọi bản ghi A hoặc B đều bắt buộc phải có đối tác. Khi đọc yêu cầu, hãy tách hai trục:

- **Số lượng tối đa (*maximum cardinality*):** tối đa một hay tối đa nhiều?
- **Số lượng tối thiểu (*minimum participation*):** có thể không có (0), hay bắt buộc có (1)?

### 2.1. Các khả năng thường gặp

| Từ phía A sang B | Từ phía B sang A | Diễn giải |
| --- | --- | --- |
| `0..1` | `1..1` | Mỗi A có thể chưa có B; mỗi B bắt buộc thuộc đúng một A |
| `0..1` | `0..1` | Hai phía đều có thể đứng độc lập, nhưng không bên nào được ghép với hơn một đối tác |
| `1..1` | `1..1` | Mỗi A phải có đúng một B, và mỗi B phải có đúng một A |
| `1..1` | `0..1` | Mỗi A bắt buộc có B; B có thể chưa liên kết với A |

Ví dụ **học viên–hồ sơ**: một học viên có thể chưa khai báo hồ sơ mở rộng, nhưng hồ sơ đã tồn tại thì bắt buộc có học viên. Đây là **`0..1` từ học viên sang hồ sơ** và **`1..1` từ hồ sơ sang học viên**.

```mermaid
erDiagram
    LEARNERS ||--o| LEARNER_PROFILES : "có thể có"
    LEARNERS {
        bigint learner_id PK
        text email
        text full_name
    }
    LEARNER_PROFILES {
        bigint learner_id PK,FK
        text preferred_language
        text bio
    }
```

Trong sơ đồ, ở đầu phía `LEARNER_PROFILES`, ký hiệu tùy chọn một biểu thị mỗi học viên có **0 hoặc 1** hồ sơ. Ở đầu phía `LEARNERS`, ký hiệu đúng một biểu thị một hồ sơ phải liên kết với **một** học viên.

**Kiểm tra hai chiều là bắt buộc.** Nếu chỉ hỏi “mỗi hồ sơ thuộc một học viên”, quan hệ 1–N cũng thỏa phát biểu đó. Phải hỏi thêm “một học viên được có bao nhiêu hồ sơ?”.

### 2.2. Một–một khác một–nhiều và nhiều–nhiều

| Yêu cầu | Loại quan hệ | Cách biểu diễn thường dùng |
| --- | --- | --- |
| Một học viên có nhiều lượt đăng ký; mỗi lượt thuộc một học viên | 1–N | FK `enrollments.learner_id`, không đặt `UNIQUE` riêng trên cột này |
| Mỗi học viên có tối đa một hồ sơ; mỗi hồ sơ thuộc một học viên | 1–1 | PK dùng chung hoặc FK `UNIQUE NOT NULL` |
| Một học viên đăng ký nhiều khóa; một khóa có nhiều học viên | N–N | Bảng liên kết `enrollments` với hai FK và khóa/ràng buộc thích hợp |
| Một lượt đăng ký được cấp tối đa một chứng chỉ; mỗi chứng chỉ thuộc một lượt đăng ký | 1–1 | FK `certificates.enrollment_id UNIQUE NOT NULL` |

**Quy tắc phân biệt bằng SQL:** Một FK từ B sang A chỉ đảm bảo mỗi hàng B tham chiếu một hàng A hợp lệ (nếu không NULL); nó **chưa giới hạn** có bao nhiêu hàng B cùng tham chiếu một A. Giới hạn “tối đa một” cần thêm **`UNIQUE` trên FK** hoặc dùng **FK đồng thời làm PK**.

## 3. Trước tiên: có thực sự cần tách thành hai bảng?

Không phải quan hệ logic 1–1 nào cũng cần hai bảng vật lý.

Giả sử mỗi học viên bắt buộc có một trường `preferred_language`, giá trị này chỉ là thuộc tính đơn giản, được đọc cùng học viên và không có quyền truy cập/vòng đời riêng. Khi ấy một bảng có thể hợp lý:

```sql
CREATE TABLE learners_simple (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'vi'
);
```

Lưu `preferred_language` ngay trong `learners_simple` tránh phải `JOIN` khi truy vấn và không tạo vấn đề thiếu hàng ở bảng phụ.

Tách bảng thường có lý do hơn khi:

- Nhóm thuộc tính **tùy chọn**, nhiều học viên không cần có.
- Dữ liệu **nhạy cảm**, có chính sách phân quyền/giữ lại khác.
- Thuộc tính có **vòng đời riêng**: tạo sau, được duyệt hoặc bị thu hồi theo nghiệp vụ.
- Nhóm thuộc tính lớn, ít được đọc, cần tách tải và mô hình truy cập.
- Một hệ thống hoặc thành phần chức năng quản lý phần mở rộng theo quy trình độc lập.
- Cần chuẩn hóa quan hệ với những thực thể phụ có yêu cầu khác biệt.

**Không tách chỉ vì “bảng phải có một khóa chính”.** Một thuộc tính có thể được lưu trong bảng chính. Ngược lại, giữ một nhóm dữ liệu nhạy cảm ngay trong bảng chính không tự làm mô hình sai, nhưng có thể bất lợi về quyền truy cập và vận hành.

## 4. Cách 1 — Khóa chính dùng chung (shared primary key)

Đây là lựa chọn tự nhiên khi bảng phụ **không có danh tính độc lập** với bảng chính. ID của hồ sơ **chính là** ID học viên.

### 4.1. Khai báo bảng trong PostgreSQL

Ví dụ bên dưới là một lược đồ độc lập, dùng trong cơ sở dữ liệu thử nghiệm mới:

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
              CHECK (length(btrim(full_name)) > 0),
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE learner_profiles (
    learner_id BIGINT PRIMARY KEY
               REFERENCES learners(learner_id)
               ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    timezone_name TEXT NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    bio TEXT
);
```

Cột `learner_profiles.learner_id` đồng thời giữ **hai vai trò**:

1. **`PRIMARY KEY`:** mỗi `learner_id` chỉ xuất hiện **một lần** trong `learner_profiles` và không được `NULL`.
2. **`FOREIGN KEY`:** giá trị `learner_id` đó phải tồn tại trong `learners`.

Vậy **mỗi hồ sơ thuộc đúng một học viên và mỗi học viên có tối đa một hồ sơ**. Không cần thêm `UNIQUE(learner_id)` vì `PRIMARY KEY` đã bao gồm tính duy nhất.

**Lưu ý về `ON DELETE CASCADE`:** xóa một học viên sẽ khiến hồ sơ phụ bị xóa theo. Đây là một lựa chọn về vòng đời dữ liệu, phù hợp khi hồ sơ không có ý nghĩa nếu học viên bị xóa và không có yêu cầu phải giữ. Nó **không** có nghĩa xóa hồ sơ sẽ tự xóa học viên.

### 4.2. Chèn dữ liệu minh họa

```sql
INSERT INTO learners(learner_id, full_name, email)
VALUES
    (1, 'An', 'an@example.com'),
    (2, 'Bình', 'binh@example.com');

INSERT INTO learner_profiles(
    learner_id, preferred_language, timezone_name, bio
)
VALUES (1, 'vi', 'Asia/Ho_Chi_Minh', 'Đang học SQL');
```

Kết quả:

**`learners`**

| learner_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.com |
| 2 | Bình | binh@example.com |

**`learner_profiles`**

| learner_id | preferred_language | timezone_name | bio |
| ---: | --- | --- | --- |
| 1 | vi | Asia/Ho_Chi_Minh | Đang học SQL |

An có một hồ sơ; Bình chưa có hồ sơ. Mô hình này **hợp lệ**, vì phía học viên chỉ yêu cầu `0..1` hồ sơ.

### 4.3. Thử vi phạm tính duy nhất và tham chiếu

Hãy thử **mỗi lệnh riêng biệt** trong môi trường thử nghiệm:

```sql
-- Không hợp lệ: hồ sơ của learner_id = 1 đã tồn tại.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (1, 'Hồ sơ thứ hai của An');

-- Không hợp lệ: learner_id = 999 không có trong learners.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (999, 'Hồ sơ mồ côi');

-- Không hợp lệ: PK không được NULL.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (NULL, 'Không xác định học viên');

-- Hợp lệ: học viên Bình chưa có hồ sơ.
INSERT INTO learner_profiles(learner_id, bio)
VALUES (2, 'Hồ sơ của Bình');
```

Nếu dùng PostgreSQL và một lệnh gây lỗi nằm trong giao dịch tường minh, cần xử lý `ROLLBACK` hoặc `SAVEPOINT` trước khi tiếp tục. Không coi khối gồm nhiều lệnh lỗi là script cần chạy nguyên một lần rồi mong mọi lệnh sau vẫn thành công.

### 4.4. Vì sao gọi là “shared PK”?

Với thiết kế này, không cần một cột `profile_id` tự sinh riêng. Hồ sơ và học viên được liên kết bằng **cùng định danh**:

```text
learners:
    learner_id = 1        --> Học viên An

learner_profiles:
    learner_id = 1        --> Hồ sơ của An
    (vừa PK, vừa FK)
```

Ưu điểm:

- DDL ngắn và diễn đạt rõ phụ thuộc danh tính.
- Không thể vô tình tạo hai hồ sơ cho cùng học viên.
- Không cần cột ID phụ và một ràng buộc `UNIQUE` riêng.
- Tham chiếu và kết hợp bảng bằng cùng khóa, thường thuận lợi cho truy vấn.
- Tạo hồ sơ cho học viên không tồn tại bị chặn tại DBMS.

Hạn chế:

- Hồ sơ phụ không có ID độc lập; nếu nghiệp vụ cần quản lý nhiều **phiên bản hồ sơ** hoặc nhiều loại hồ sơ, mô hình phải thay đổi.
- Đổi định danh học viên sẽ liên quan đến hồ sơ; trong thực tế nên dùng ID ổn định để hạn chế thao tác đổi PK.
- Bảng phụ có thể tồn tại riêng trong một khoảng thời gian sau khi tạo học viên; chỉ có PK/FK **chưa** buộc mọi học viên phải có hồ sơ.

## 5. Cách 2 — Khóa riêng và khóa ngoại UNIQUE

Đôi khi bản ghi bên phụ có **định danh độc lập**, được phát hành ra bên ngoài hoặc được tham chiếu trong nghiệp vụ. Ví dụ mỗi **lượt đăng ký khóa học** có thể được cấp **tối đa một chứng chỉ hoàn thành chính thức**; chứng chỉ có mã riêng để xác minh công khai.

### 5.1. Lược đồ có hai khóa khác nhau

Ta sử dụng bảng `learners` đã tạo; bổ sung hai bảng `courses` và `enrollments`, sau đó bảng chứng chỉ:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (learner_id, course_id)
);

CREATE TABLE completion_certificates (
    certificate_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL UNIQUE
                  REFERENCES enrollments(enrollment_id),
    certificate_code TEXT NOT NULL UNIQUE,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Trong thiết kế này:

- `completion_certificates.certificate_id` là **PK độc lập** của chứng chỉ.
- `completion_certificates.enrollment_id` là **FK** đến lượt đăng ký.
- `UNIQUE(enrollment_id)` bảo đảm một lượt đăng ký **không có hai chứng chỉ**.
- `NOT NULL` bảo đảm chứng chỉ tồn tại thì phải gắn với một lượt đăng ký.
- `UNIQUE(certificate_code)` bảo vệ mã chứng chỉ công khai khỏi trùng lặp; nó **không thay thế** `UNIQUE(enrollment_id)`.

Trong bảng `enrollments`, `UNIQUE(learner_id, course_id)` là **giả định của ví dụ**: mỗi học viên đăng ký một khóa tối đa một lần. Nếu học viên có thể học lại khóa đó ở nhiều kỳ, cần bổ sung kỳ học/lượt học hoặc thiết kế khóa nghiệp vụ phù hợp; việc cấp chứng chỉ vẫn gắn với **đúng lượt đăng ký**.

```mermaid
erDiagram
    ENROLLMENTS ||--o| COMPLETION_CERTIFICATES : "được cấp"
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
    }
    COMPLETION_CERTIFICATES {
        bigint certificate_id PK
        bigint enrollment_id FK,UK
        text certificate_code UK
        timestamptz issued_at
    }
```

Ở chiều từ lượt đăng ký sang chứng chỉ là `0..1`: có thể chưa hoàn thành hoặc chưa được cấp chứng chỉ. Ở chiều ngược lại, mỗi chứng chỉ phải gắn với đúng một lượt đăng ký.

### 5.2. Vì sao chỉ có FK chưa đủ?

Nếu khai báo:

```sql
-- Thiết kế SAI nếu nghiệp vụ bắt buộc 1–1:
CREATE TABLE demo_certificates_without_unique (
    certificate_id BIGINT PRIMARY KEY,
    enrollment_id BIGINT NOT NULL
                  REFERENCES enrollments(enrollment_id)
);
```

Thì hai chứng chỉ có `certificate_id` khác nhau vẫn có thể cùng tham chiếu **một** `enrollment_id`. DBMS chỉ kiểm tra lượt đăng ký đích tồn tại, **không kiểm tra số lần được tham chiếu**.

Để chuyển từ khả năng **1–N** sang **1–1**, cần giới hạn phía nhiều:

```sql
-- Một cấu trúc thay thế hợp lệ:
enrollment_id BIGINT NOT NULL UNIQUE
              REFERENCES enrollments(enrollment_id)
```

Dòng trên là **đoạn định nghĩa cột** để minh họa, không phải lệnh SQL độc lập cần chạy sau `CREATE TABLE`.

### 5.3. Ví dụ minh họa hành vi

Giả định đã có lượt đăng ký `enrollment_id = 1001` và `1002` hợp lệ:

```sql
-- Một chứng chỉ cho lượt đăng ký 1001:
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (501, 1001, 'CERT-2026-0001');

-- Sai: enrollment_id = 1001 đã được một chứng chỉ sử dụng.
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (502, 1001, 'CERT-2026-0002');

-- Hợp lệ về 1–1 nếu lượt đăng ký 1002 tồn tại:
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (503, 1002, 'CERT-2026-0003');
```

Để chạy ví dụ, cần **chèn `courses` và `enrollments` trước**; những ID và lệnh ở đây chỉ minh họa. Những quy tắc nghiệp vụ như “phải đạt đủ điểm mới được cấp chứng chỉ” **chưa** được tự động kiểm tra bằng lược đồ này.

**Giả định quan trọng:** chỉ một chứng chỉ chính thức cho mỗi lượt đăng ký. Nếu chứng chỉ có thể được **cấp lại thành nhiều lần với bản phát hành độc lập**, hãy xem xét mô hình **1–N** giữa lượt đăng ký và các lần phát hành, hoặc 1–1 với chứng chỉ hiện hành và bảng lưu lịch sử phát hành. Không đặt `UNIQUE` trước khi làm rõ nghiệp vụ.

### 5.4. Khi nào chọn khóa chính dùng chung, khi nào chọn khóa riêng?

| Câu hỏi | Shared PK | FK + UNIQUE và PK riêng |
| --- | --- | --- |
| Bản ghi phụ có danh tính độc lập cần công bố? | Không điển hình | Phù hợp hơn |
| Bản ghi phụ sống phụ thuộc vào bản ghi chính? | Rất phù hợp | Cũng có thể dùng |
| Cần một ID ngắn/ổn định khác cho đối tượng phụ? | Không có sẵn | Có |
| Muốn FK luôn bắt buộc? | PK đồng thời cấm NULL | Khai báo `NOT NULL` rõ ràng |
| Muốn chứng minh một bản ghi chính có tối đa một bản ghi phụ? | PK trên FK | `UNIQUE` trên FK |
| Mức độ đơn giản | Ít cột/ràng buộc hơn | Linh hoạt hơn nhưng cần thêm ràng buộc |

Cả hai cách đều bảo đảm **tối đa một đối tác**, miễn là dùng đúng ràng buộc. Không có phương án luôn tốt nhất cho mọi loại thực thể.

## 6. Một–một tùy chọn cả hai phía: FK UNIQUE cho phép NULL

Xét một cơ quan có nhân viên và tủ đồ:

> Một nhân viên có thể được gán tối đa một tủ; một tủ có thể chưa được gán hoặc được gán cho tối đa một nhân viên.

Đây là quan hệ **`0..1` ở cả hai phía**.

```mermaid
erDiagram
    EMPLOYEES o|--o| LOCKERS : "có thể được cấp"
    EMPLOYEES {
        bigint employee_id PK
        bigint locker_id FK,UK
    }
    LOCKERS {
        bigint locker_id PK
        text locker_code UK
    }
```

### 6.1. Đặt FK ở phía nào?

Ta có thể đặt cột `locker_id` ở `employees` vì lúc xem nhân viên, ứng dụng thường cần biết tủ đang được cấp. Ví dụ độc lập:

```sql
CREATE TABLE lockers (
    locker_id BIGINT PRIMARY KEY,
    locker_code TEXT NOT NULL UNIQUE
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    locker_id BIGINT UNIQUE
              REFERENCES lockers(locker_id)
);
```

Ở đây `locker_id` **không có `NOT NULL`** vì nhân viên có thể chưa được cấp tủ.

Giả sử:

```sql
INSERT INTO lockers (locker_id, locker_code)
VALUES (10, 'L-10'), (20, 'L-20');

INSERT INTO employees(employee_id, full_name, locker_id)
VALUES
    (1, 'Lan', 10),
    (2, 'Minh', NULL),
    (3, 'Nga', NULL);
```

Trong PostgreSQL với ngữ nghĩa `UNIQUE` mặc định:

- Nhân viên Lan có tủ 10.
- Minh và Nga đều có `locker_id = NULL`; điều này **hợp lệ**.
- Tủ 20 chưa có người được gán.
- Không thể thêm một nhân viên khác có `locker_id = 10`, vì vi phạm `UNIQUE`.
- Không thể gán `locker_id = 999` nếu tủ đó không tồn tại, vì vi phạm FK.

### 6.2. Hai câu hỏi về NULL và UNIQUE

**Câu hỏi 1: `UNIQUE(locker_id)` có cho phép nhiều nhân viên `NULL` không?**

Trong PostgreSQL, **có theo mặc định**. NULL diễn tả không có giá trị chỉ định; `UNIQUE` mặc định không xem các giá trị NULL là bằng nhau để từ chối trùng. Nhờ vậy nhiều nhân viên có thể **chưa được cấp tủ**, trong khi mỗi mã tủ cụ thể không bị cấp cho hai người.

**Câu hỏi 2: Có nên dùng `UNIQUE NULLS NOT DISTINCT` không?**

PostgreSQL 15 trở lên hỗ trợ tùy chọn `NULLS NOT DISTINCT` để coi NULL như giá trị không phân biệt trong kiểm tra duy nhất. Nếu áp dụng vào cột `locker_id`, việc có **nhiều hơn một nhân viên chưa được cấp tủ** có thể bị từ chối, trái yêu cầu thông thường. Vì vậy, **không nên dùng tùy chọn ấy chỉ để “siết chặt” quan hệ 1–1**.

Những DBMS khác có thể có hành vi khác với `UNIQUE` và `NULL`; luôn xác minh hệ quản trị/phiên bản đang dùng.

### 6.3. Nếu đặt FK ở bảng lockers thì sao?

Có thể chọn:

```sql
CREATE TABLE demo_lockers_assignment (
    locker_id BIGINT PRIMARY KEY REFERENCES lockers(locker_id),
    assigned_employee_id BIGINT UNIQUE
                         REFERENCES employees(employee_id)
);
```

Với cách này, mọi tủ có một hàng trong bảng; một tủ có thể chưa gán ai, còn một nhân viên có thể được gán vào tối đa một tủ. Đó vẫn là 1–1 tùy chọn về bội số.

**Chọn phía chứa FK theo vòng đời, tính tùy chọn và cách truy cập**, không đặt FK ở cả hai bảng chỉ vì sơ đồ có hai mũi tên. Hai FK ngược chiều dễ tạo quan hệ vòng tròn khó ghi/xóa và dễ bất nhất nếu không thiết kế ràng buộc bổ sung cẩn thận.

## 7. “Tối đa một” khác “bắt buộc đúng một”

Đây là bẫy quan trọng nhất khi học ánh xạ 1–1.

### 7.1. Shared PK chưa bảo đảm mỗi học viên có hồ sơ

Trong ví dụ `learners`–`learner_profiles`, học viên Bình không có hồ sơ vẫn hợp lệ. Tại sao?

- PK và FK trong `learner_profiles` chỉ kiểm tra **những hàng hồ sơ đang có**.
- Không có ràng buộc nào buộc **mỗi hàng học viên** phải có một hàng ở bảng hồ sơ.

Nói cách khác:

\[
\text{PK chung + FK} \Rightarrow \text{mỗi hồ sơ có đúng một học viên, mỗi học viên có tối đa một hồ sơ.}
\]

Nó **không** tự suy ra rằng mỗi học viên có ít nhất một hồ sơ.

### 7.2. FK UNIQUE NOT NULL cũng chưa bảo đảm phía cha phải có con

Trong `completion_certificates`:

- `NOT NULL` bảo đảm chứng chỉ phải tham chiếu lượt đăng ký.
- FK bảo đảm lượt đăng ký đó tồn tại.
- `UNIQUE(enrollment_id)` bảo đảm mỗi lượt đăng ký có tối đa một chứng chỉ.

Nhưng một lượt đăng ký **chưa đủ điều kiện nhận chứng chỉ** vẫn có thể tồn tại. Không có chứng chỉ chưa phải lỗi FK.

### 7.3. Nếu nghiệp vụ yêu cầu đúng một ở **cả hai phía**?

Ví dụ:

> Mỗi tài khoản bắt buộc có đúng một bộ cấu hình; mỗi bộ cấu hình thuộc đúng một tài khoản. Trạng thái thiếu cấu hình không bao giờ được phép xuất hiện sau khi hoàn tất giao dịch.

Các hướng thiết kế:

1. **Gộp cùng một bảng** nếu cấu hình chỉ là thuộc tính không cần vòng đời/đặc quyền riêng. Khi cần mọi tài khoản luôn có giá trị, sử dụng `NOT NULL` và mặc định hợp lệ trong chính bảng tài khoản; đây thường là cách đơn giản nhất.
2. **Tạo đồng thời trong một giao dịch**: chèn cả tài khoản và cấu hình; nếu một bước thất bại, `ROLLBACK`. Điều này đáp ứng quy trình tạo thông thường nhưng **không tự ngăn** tác nhân khác sau đó chèn tài khoản đơn lẻ hoặc xóa riêng cấu hình nếu còn quyền.
3. **Đặt quy tắc chặt hơn tại DBMS** khi thật sự cần hai bảng và bắt buộc hai phía, ví dụ một mô hình có FK vòng và cơ chế kiểm tra trì hoãn phù hợp, hoặc trigger ràng buộc được thiết kế riêng; giải pháp phức tạp, phải xét thứ tự ghi/xóa, truy cập đồng thời và hỗ trợ của DBMS.
4. **Phân biệt trạng thái tạo chưa hoàn chỉnh** với trạng thái hoạt động: cho phép hồ sơ chưa tồn tại khi tài khoản `DRAFT`, nhưng cấm chuyển sang `ACTIVE` khi chưa đủ dữ liệu bằng logic giao dịch/ràng buộc bổ sung.

**Không nói “`UNIQUE` + `NOT NULL` luôn bảo đảm 1–1 bắt buộc hai chiều”.** Nó chỉ buộc **hàng phía chứa FK** phải có đích và không trùng FK với hàng khác.

## 8. Quyền sở hữu, vòng đời và xóa dữ liệu

Quan hệ 1–1 thường gắn với **phụ thuộc vòng đời**, nhưng 1–1 tự nó **không bắt buộc** phải xóa dây chuyền.

### 8.1. Các hành động khi xóa phía được tham chiếu

| Tùy chọn | Ảnh hưởng khi xóa hàng cha | Lưu ý nghiệp vụ |
| --- | --- | --- |
| `ON DELETE NO ACTION` | Ngăn xóa nếu còn tham chiếu không hợp lệ ở thời điểm kiểm tra | Thường là mặc định; có thể kết hợp ràng buộc trì hoãn theo DBMS |
| `ON DELETE RESTRICT` | Từ chối xóa hàng cha còn được tham chiếu | Phù hợp khi phải xử lý dữ liệu con trước |
| `ON DELETE CASCADE` | Tự xóa hàng con đang tham chiếu | Phù hợp với hồ sơ phụ không được tồn tại độc lập |
| `ON DELETE SET NULL` | Đặt FK hàng con thành NULL | Chỉ phù hợp nếu liên kết cho phép vắng và cột tương thích |
| `ON DELETE SET DEFAULT` | Đặt FK theo giá trị mặc định | Giá trị mặc định phải hợp lệ theo FK và ràng buộc khác |

Với `learner_profiles.learner_id` là PK nên **không thể NULL**, vì vậy `ON DELETE SET NULL` không phù hợp với thiết kế đó: xóa cha sẽ dẫn đến việc không thể đặt PK của con thành NULL.

Ngược lại, nếu dùng `employees.locker_id` cho phép NULL, `ON DELETE SET NULL` có thể phù hợp khi tủ bị loại khỏi hệ thống và nhân viên trở về trạng thái chưa được cấp tủ. Nhưng nếu nghiệp vụ cần giữ lịch sử cấp phát, việc chỉ đặt NULL sẽ làm mất thông tin ai từng dùng tủ nào; nên bổ sung lịch sử phân công.

### 8.2. Xóa mềm (*soft delete*) có tác động đến UNIQUE

Nhiều hệ thống thêm `deleted_at` hoặc `is_deleted` thay vì xóa vật lý. Khi đó hãy hỏi:

- Một học viên đã có hồ sơ bị đánh dấu xóa mềm, có được tạo hồ sơ **mới đang hoạt động** không?
- Một chứng chỉ bị thu hồi có được cấp **chứng chỉ thay thế** không?
- Hai bản ghi cùng tham chiếu một đối tượng có được cùng tồn tại nếu chỉ một bản ghi đang hoạt động?

Nếu ràng buộc `UNIQUE(learner_id)` toàn bảng, bản ghi cũ dù đã `deleted_at` vẫn chiếm giá trị duy nhất. Điều đó có thể đúng nếu muốn một hồ sơ cho mọi thời điểm, hoặc sai nếu muốn **tối đa một hồ sơ đang hoạt động**.

Trong PostgreSQL, có thể dùng **unique partial index** cho quy tắc theo điều kiện. Cần tách mô hình lịch sử ra bảng riêng, như sẽ phân tích ở phần sau.

## 9. Quan hệ 1–1 ở **một thời điểm** và lịch sử 1–N

Một yêu cầu dễ bị hiểu sai:

> “Mỗi học viên chỉ có **một** thẻ thành viên đang hiệu lực.”

Câu này không có nghĩa học viên chỉ từng có **một thẻ trong cả đời**. Họ có thể đổi thẻ khi mất, hết hạn hoặc được cấp mới. Quan hệ thực tế là:

- **Theo toàn bộ lịch sử:** một học viên có **nhiều lần cấp thẻ** (1–N).
- **Tại một thời điểm:** mỗi học viên có **tối đa một thẻ đang hiệu lực**.

Không nên dùng `UNIQUE(learner_id)` trên toàn bộ bảng lịch sử nếu cần giữ nhiều thẻ cũ.

### 9.1. Bảng lịch sử cấp thẻ

```sql
CREATE TABLE membership_cards (
    card_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    card_code TEXT NOT NULL UNIQUE,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    CONSTRAINT card_time_order
        CHECK (revoked_at IS NULL OR revoked_at >= issued_at)
);
```

Mỗi hàng là **một lần cấp thẻ** có ID riêng. Những thẻ đã bị thu hồi có `revoked_at IS NOT NULL`; thẻ đang hiệu lực theo quy ước đơn giản trong ví dụ có `revoked_at IS NULL`.

Để ngăn một học viên có hai thẻ chưa thu hồi:

```sql
CREATE UNIQUE INDEX ux_one_active_card_per_learner
    ON membership_cards(learner_id)
    WHERE revoked_at IS NULL;
```

Chỉ mục duy nhất có điều kiện (partial unique index) bảo đảm **tối đa một hàng** thỏa `revoked_at IS NULL` cho mỗi `learner_id`. Các hàng đã thu hồi không thuộc tập được kiểm tra và có thể được giữ làm lịch sử.

**Giới hạn:** `revoked_at IS NULL` mới là **quy ước trạng thái** của ví dụ, chưa tự tính thời hạn sử dụng, quyền bị khóa bởi hệ thống ngoài, hay những trường hợp hiệu lực chồng lấn theo khoảng thời gian phức tạp. Nếu cần bảo đảm không chồng lấn khoảng hiệu lực, có thể phải dùng mô hình khoảng thời gian và ràng buộc thích hợp của DBMS (ví dụ exclusion constraint trong PostgreSQL) hoặc cơ chế giao dịch bổ sung.

### 9.2. Tại sao UNIQUE(learner_id, revoked_at) không đủ?

Đặc biệt với PostgreSQL, `UNIQUE(learner_id, revoked_at)` mặc định **cho phép nhiều giá trị NULL**, nên **nhiều thẻ chưa thu hồi** có thể cùng có `revoked_at = NULL` mà không vi phạm. Đó là lý do unique partial index với điều kiện `WHERE revoked_at IS NULL` thể hiện quy tắc “một thẻ hoạt động” rõ ràng hơn.

Một **partial unique index** đảm bảo duy nhất trong tập hàng được lọc; nó **không tự đảm bảo có ít nhất một** hàng hoạt động cho mỗi học viên. Ngoài ra, partial unique index nói chung không dùng như một khóa đích FK thông thường để thay thế cho PK hoặc `UNIQUE` không có điều kiện.

### 9.3. Chuyển thẻ mà không tạo khoảng trống sai nghiệp vụ

Khi cấp thẻ mới thay thẻ cũ, ta có thể:

1. Trong giao dịch, thu hồi thẻ cũ.
2. Tạo thẻ mới.
3. Commit khi hai thao tác thành công.

Cần xét độ cô lập và khóa khi có hai yêu cầu đổi thẻ đồng thời; unique index là tuyến phòng vệ mạnh để không thể có hai thẻ đang hiệu lực cùng học viên theo quy tắc chỉ mục.

Với hệ thống yêu cầu **không bao giờ có thời điểm không có thẻ** trong cả giao dịch hay giữa các bước, cách kiểm soát và trạng thái chuyển tiếp phải thiết kế chặt hơn. Quy tắc “tối đa một” và quy tắc “luôn có một” là **hai yêu cầu khác nhau**.

## 10. Truy vấn quan hệ 1–1: INNER JOIN, LEFT JOIN và cách đếm

### 10.1. Hiển thị mọi học viên, kể cả người chưa có hồ sơ

```sql
SELECT
    l.learner_id,
    l.full_name,
    l.email,
    p.preferred_language,
    p.bio
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
ORDER BY l.learner_id;
```

Khi chỉ An có hồ sơ:

| learner_id | full_name | email | preferred_language | bio |
| ---: | --- | --- | --- | --- |
| 1 | An | an@example.com | vi | Đang học SQL |
| 2 | Bình | binh@example.com | NULL | NULL |

`LEFT JOIN` giữ học viên Bình dù không có bản ghi `learner_profiles`. Các cột phía phải là `NULL` trên **hàng không khớp**; điều này khác với một hồ sơ thực sự tồn tại nhưng có `bio IS NULL`.

Nếu ứng dụng chỉ muốn người **đã có hồ sơ**, dùng `INNER JOIN`:

```sql
SELECT l.learner_id, l.full_name, p.bio
FROM learners AS l
JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id;
```

### 10.2. Đếm số hồ sơ: tránh bẫy COUNT(*)

```sql
SELECT
    COUNT(*) AS learner_count,
    COUNT(p.learner_id) AS learner_with_profile
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id;
```

Với dữ liệu ví dụ trước khi chèn hồ sơ cho Bình, kết quả là **2 học viên** và **1 người có hồ sơ**. `COUNT(*)` đếm cả hàng học viên không khớp; `COUNT(p.learner_id)` chỉ đếm khi bảng hồ sơ thực sự có bản ghi.

Nếu muốn tìm học viên **chưa có hồ sơ**:

```sql
SELECT l.learner_id, l.full_name
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE p.learner_id IS NULL;
```

Dùng `p.learner_id IS NULL` an toàn ở đây vì khóa chính của `learner_profiles` không thể NULL trong bản ghi thực. Không dùng `p.bio IS NULL` để kết luận chưa có hồ sơ, vì một hồ sơ có thể tồn tại với `bio NULL`.

### 10.3. Tính duy nhất làm thay đổi số hàng của JOIN

Khi `learner_profiles.learner_id` là PK, một học viên chỉ ghép được tối đa một hồ sơ. Vì vậy:

- `LEFT JOIN` từ `learners` sang `learner_profiles` tạo đúng **một hàng cho mỗi học viên** trong ví dụ này.
- `INNER JOIN` tạo tối đa một hàng cho mỗi học viên được ghép.
- Nếu bỏ `UNIQUE` ở bảng hồ sơ, một học viên có thể ghép với nhiều hồ sơ, nhân số hàng và làm các phép đếm/tổng bị phóng đại.

**Điểm quan trọng:** ràng buộc 1–1 không chỉ phục vụ toàn vẹn ghi; nó còn làm rõ **mức hạt dữ liệu** khi viết `JOIN` và báo cáo SQL.

## 11. Ghi dữ liệu, chống trùng và truy cập đồng thời

### 11.1. Kiểm tra “chưa có hồ sơ” trong ứng dụng chưa đủ

Giả sử hai request đồng thời thực hiện:

1. `SELECT` xem học viên 1 đã có hồ sơ chưa.
2. Cả hai đều thấy “chưa có”.
3. Cả hai cùng `INSERT` hồ sơ cho học viên 1.

Nếu DBMS **không có ràng buộc duy nhất**, cả hai có thể tạo hai hồ sơ. Đây là lỗi *check-then-insert race*.

Với `learner_profiles.learner_id` là PK (hoặc FK `UNIQUE`), DBMS sẽ ngăn cả hai bản ghi trùng được chấp nhận. Ứng dụng cần bắt lỗi trùng khóa hoặc áp dụng chiến lược cập nhật phù hợp, chứ không thay ràng buộc bằng phép `SELECT` trước đó.

### 11.2. Upsert phù hợp khi nghiệp vụ cho phép cập nhật hồ sơ

PostgreSQL hỗ trợ `INSERT ... ON CONFLICT`:

```sql
INSERT INTO learner_profiles (
    learner_id, preferred_language, timezone_name, bio
)
VALUES (1, 'en', 'Asia/Ho_Chi_Minh', 'Đang học nâng cao')
ON CONFLICT (learner_id) DO UPDATE
SET preferred_language = EXCLUDED.preferred_language,
    timezone_name = EXCLUDED.timezone_name,
    bio = EXCLUDED.bio;
```

Lệnh này **chèn nếu chưa có**, hoặc **cập nhật chính bản ghi đang có** nếu trùng khóa `learner_id`. Nó không tạo một hồ sơ thứ hai.

**Cẩn thận:** upsert không tự kiểm tra **người gửi có quyền sửa hồ sơ** hoặc giá trị mới có được phép ghi đè dữ liệu khác vừa thay đổi không. Cần xác thực, phân quyền và, khi cần, kiểm soát phiên bản/đồng thời. Nếu thao tác nghiệp vụ phải từ chối khi hồ sơ đã có, không nên dùng upsert vì nó che giấu lỗi “tạo lần thứ hai”.

### 11.3. Tạo bản ghi chính và phụ trong cùng giao dịch

Nếu quy trình đăng ký yêu cầu tạo học viên và hồ sơ cùng nhau:

```sql
BEGIN;

WITH new_learner AS (
    INSERT INTO learners(learner_id, full_name, email)
    VALUES (3, 'Chi', 'chi@example.com')
    RETURNING learner_id
)
INSERT INTO learner_profiles (
    learner_id, preferred_language, timezone_name
)
SELECT learner_id, 'vi', 'Asia/Ho_Chi_Minh'
FROM new_learner;

COMMIT;
```

Lệnh dùng `RETURNING` chuyển ID **vừa được chèn** sang lệnh tạo hồ sơ, nên không phải thực hiện một truy vấn đoán ID sau khi ghi. Ở đây dùng ID tường minh `3` để chạy tiếp ví dụ đã chèn thủ công ID `1` và `2`; trong hệ thống thực tế nên để DBMS sinh ID và dùng `RETURNING`, đồng thời quản lý đúng sequence nếu từng nạp ID tường minh vào cột identity. Nếu thao tác tạo hồ sơ lỗi, giao dịch không nên commit một phần. Trong PostgreSQL, nếu lỗi xảy ra trong transaction, phải `ROLLBACK` hoặc xử lý bằng savepoint theo chính sách ứng dụng.

Như đã phân tích ở mục 7, việc **ứng dụng thường ghi cả hai trong một transaction** không tự tạo một ràng buộc bắt buộc ở cả hai chiều cho mọi thao tác khác trong tương lai.

### 11.4. Cập nhật phân công 1–1 có thể bị tranh chấp

Ví dụ nhân viên Lan đang có tủ 10, Minh muốn chuyển sang dùng tủ 10. Nếu DBMS còn ràng buộc `UNIQUE(locker_id)`, Minh không thể cùng lúc có `locker_id = 10` khi Lan vẫn được cấp tủ đó.

Ứng dụng phải tổ chức quy trình **thu hồi phân công cũ rồi cấp phân công mới** trong giao dịch phù hợp. Với nhiều thao tác đồng thời, cần kiểm tra số hàng cập nhật, khóa các hàng liên quan khi cần và xử lý xung đột duy nhất. Ràng buộc duy nhất giữ bất biến “không hai nhân viên được gán cùng một tủ”, còn **quy trình điều chuyển đúng nghiệp vụ** là trách nhiệm bổ sung.

## 12. UNIQUE, khóa ghép và phạm vi duy nhất

### 12.1. UNIQUE trên FK đơn khác UNIQUE ghép

Xét bảng:

```sql
CREATE TABLE demo_profiles_by_type (
    profile_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    profile_type TEXT NOT NULL,
    UNIQUE (learner_id, profile_type)
);
```

Ràng buộc `UNIQUE(learner_id, profile_type)` cho phép một học viên có:

- Một hồ sơ loại `'PUBLIC'`.
- Một hồ sơ loại `'PRIVATE'`.

Nhưng không cho phép **hai** hồ sơ `'PUBLIC'` cùng học viên.

Đây là quy tắc **một hồ sơ cho mỗi loại**, **không phải một hồ sơ duy nhất trong mọi loại**. Nếu yêu cầu “mỗi học viên tối đa một hồ sơ nói chung”, phải có `UNIQUE(learner_id)`, hoặc PK chung trên `learner_id`.

### 12.2. Khóa ứng viên và khóa nghiệp vụ không thể hoán đổi tùy tiện

Một hàng `completion_certificates` có thể có:

- `certificate_id`: PK kỹ thuật.
- `certificate_code`: mã chứng chỉ được công bố, yêu cầu `UNIQUE`.
- `enrollment_id`: FK và `UNIQUE` để giữ quan hệ một–một với lượt đăng ký.

Ba khóa có ý nghĩa khác nhau. `UNIQUE(certificate_code)` không chứng minh `enrollment_id` duy nhất. `PRIMARY KEY(certificate_id)` cũng không chứng minh một lượt đăng ký chỉ có một chứng chỉ. Phải đặt ràng buộc trên **đúng cột liên kết**.

### 12.3. Một bảng trung gian có hai UNIQUE có thể mô tả 1–1 hai phía

Trong vài bài toán, người thiết kế cần quản lý **quan hệ ghép đôi** như một bản ghi riêng với ngày gán. Ví dụ mỗi nhân viên tối đa một thẻ ra vào hoạt động, mỗi thẻ tối đa một nhân viên.

Có thể bắt đầu với bảng ghép:

```sql
CREATE TABLE demo_pairing (
    pairing_id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL UNIQUE
                REFERENCES employees(employee_id),
    locker_id BIGINT NOT NULL UNIQUE
              REFERENCES lockers(locker_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Ở đây hai `UNIQUE` **độc lập** giới hạn mỗi nhân viên và mỗi tủ có tối đa một ghép đôi. Một `UNIQUE(employee_id, locker_id)` **không tương đương**: nó chỉ cấm trùng cùng cặp, vẫn cho phép một nhân viên đi với nhiều tủ khác nhau và một tủ đi với nhiều nhân viên khác nhau.

**Cân nhắc:** Nếu muốn giữ lịch sử phân công qua nhiều thời điểm, không nên đặt `UNIQUE(employee_id)` và `UNIQUE(locker_id)` trên **toàn bộ các bản ghi lịch sử**; phải thiết kế quan hệ đang hiệu lực riêng hoặc ràng buộc có điều kiện.

## 13. Migration: chuyển dữ liệu 1–N cũ thành 1–1

Một hệ thống cũ có bảng `legacy_profiles`:

```text
profile_id | learner_id | updated_at
-----------+------------+----------------------
11         | 1          | 2026-11-01 10:00:00
12         | 1          | 2026-11-02 11:00:00
13         | 2          | 2026-11-03 09:00:00
```

Nếu yêu cầu mới quy định mỗi học viên **một hồ sơ**, không thể thêm `UNIQUE(learner_id)` khi vẫn còn hai hàng `learner_id = 1` mà mong DBMS tự biết phải giữ hàng nào.

### 13.1. Tìm các giá trị liên kết bị trùng

```sql
SELECT learner_id, COUNT(*) AS profile_count
FROM legacy_profiles
WHERE learner_id IS NOT NULL
GROUP BY learner_id
HAVING COUNT(*) > 1
ORDER BY profile_count DESC, learner_id;
```

Kết quả có `learner_id = 1, profile_count = 2`. Cần xác định:

- Hai dòng có phải thực sự là dữ liệu trùng ngoài ý muốn?
- Một dòng đã bị vô hiệu hóa, hay đây là hai **phiên bản hợp lệ**?
- Có thể chọn bản mới nhất không? Thời gian cập nhật có đáng tin không?
- Các bảng khác đang tham chiếu `profile_id` nào? Có cần di chuyển tham chiếu?
- Những dữ liệu không thể gộp có cần được giữ trong bảng lịch sử không?

**Không tự xóa hàng trùng bằng một câu lệnh tùy tiện** trước khi hiểu nghiệp vụ và ràng buộc từ bảng khác.

### 13.2. Tìm FK mồ côi

Nếu bảng cũ chưa có FK:

```sql
SELECT p.profile_id, p.learner_id
FROM legacy_profiles AS p
LEFT JOIN learners AS l
  ON l.learner_id = p.learner_id
WHERE p.learner_id IS NOT NULL
  AND l.learner_id IS NULL;
```

Kết quả là những hồ sơ trỏ đến học viên không tồn tại. Phải xử lý chúng trước khi thêm FK có kiểm tra toàn bộ dữ liệu.

**`learner_id IS NULL`** là một câu hỏi khác: bản ghi đó không có liên kết; nếu nghiệp vụ mới bắt buộc liên kết, phải xử lý và thêm `NOT NULL`.

### 13.3. Thêm ràng buộc sau khi đã sửa dữ liệu

Ví dụ với bảng cũ có cột `learner_id` và đã được dọn dữ liệu:

```sql
ALTER TABLE legacy_profiles
    ALTER COLUMN learner_id SET NOT NULL;

ALTER TABLE legacy_profiles
    ADD CONSTRAINT uq_legacy_profiles_learner
    UNIQUE (learner_id);

ALTER TABLE legacy_profiles
    ADD CONSTRAINT fk_legacy_profiles_learner
    FOREIGN KEY (learner_id)
    REFERENCES learners(learner_id);
```

Các lệnh này là **ví dụ migration**, không cần chạy trên bảng `learner_profiles` đã có shared PK ở mục 4. Trên bảng lớn, việc thêm `UNIQUE`/`NOT NULL`/FK có thể gây scan, tạo chỉ mục, chờ khóa và ảnh hưởng thời gian đáp ứng. Cần kế hoạch triển khai phù hợp, kiểm thử và xem xét khả năng tạo chỉ mục `CONCURRENTLY` hoặc xác thực ràng buộc theo giai đoạn của PostgreSQL nếu thích hợp.

Trong lúc chuyển đổi, nếu vẫn có tiến trình ghi dữ liệu, dữ liệu trùng **có thể phát sinh lại** giữa lúc dọn dữ liệu và lúc ràng buộc được thiết lập. Cần điều phối ghi, triển khai theo thứ tự và dùng DBMS bảo vệ tại điểm chuyển đổi.

## 14. Chỉ mục và hiệu năng của quan hệ một–một

Ràng buộc 1–1 ảnh hưởng cả **hiệu năng truy vấn** lẫn **chi phí ghi**:

- `PRIMARY KEY` và `UNIQUE` trong PostgreSQL được hỗ trợ bằng chỉ mục duy nhất tương ứng. Đối với FK đồng thời là PK, việc tìm hồ sơ theo `learner_id` thường thuận lợi.
- FK **không tự tạo chỉ mục ở cột tham chiếu phía con** chỉ vì có `REFERENCES`. Tuy nhiên, nếu cột FK đã có `UNIQUE` hoặc PK, thì chỉ mục bảo vệ tính duy nhất đã có.
- Khi ghi, DBMS cần kiểm tra trùng và tham chiếu; chỉ mục tốn dung lượng và tài nguyên cập nhật.
- Khi đọc, 1–1 với `JOIN` không nhân bản số hàng ở phía cha theo quan hệ đang mô hình hóa, giúp truy vấn và báo cáo dễ dự đoán hơn.
- Các chỉ mục khác (ví dụ theo `issued_at` của chứng chỉ) cần dựa vào bộ lọc/sắp xếp thực tế, không tạo chỉ vì mọi bảng “nên có nhiều index”.

Ví dụ:

```sql
EXPLAIN
SELECT l.learner_id, l.full_name, p.bio
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE l.learner_id = 1;
```

`EXPLAIN` cho kế hoạch dự kiến, không tự chứng minh toàn bộ hệ thống nhanh. Trên bảng nhỏ, PostgreSQL có thể chọn quét tuần tự; đó không nhất thiết là lỗi. Đánh giá hiệu năng cần dữ liệu có quy mô và phân bố tương tự sản xuất, dùng `EXPLAIN ANALYZE` trong môi trường phù hợp khi được phép.

## 15. Những sai lầm phổ biến khi ánh xạ 1–1

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ khai báo `FOREIGN KEY`, không có `UNIQUE` | Một hàng cha có thể có nhiều con | Shared PK hoặc `UNIQUE` trên FK bên phụ |
| Chỉ khai báo `UNIQUE`, không có FK | Mã liên kết duy nhất nhưng có thể trỏ đến đối tượng không tồn tại | Kết hợp `UNIQUE` và `FOREIGN KEY` |
| Cho FK `NULL` dù mỗi con bắt buộc có cha | Tồn tại bản ghi phụ không liên kết | Thêm `NOT NULL` hoặc dùng FK làm PK |
| Tin rằng `UNIQUE NOT NULL FK` bắt buộc mọi cha có con | Vẫn có cha không có hàng phụ | Gộp bảng hoặc cơ chế bảo đảm tham gia tối thiểu |
| Dùng `UNIQUE(a,b)` để giới hạn mỗi a hay mỗi b tối đa một | Vẫn cho phép a hoặc b lặp riêng lẻ | Đặt `UNIQUE(a)` và/hoặc `UNIQUE(b)` đúng theo nghiệp vụ |
| Dùng `UNIQUE(learner_id, revoked_at)` để cấm hai hàng `revoked_at NULL` | PostgreSQL vẫn có thể nhận nhiều NULL | Partial unique index theo hàng đang hiệu lực |
| Chọn `ON DELETE CASCADE` cho dữ liệu có nghĩa vụ lưu trữ | Mất chứng từ/lịch sử quan trọng | Xem xét vòng đời, retention và chính sách xóa |
| Đặt hai FK ngược chiều không có thiết kế vòng đời | Khó insert/delete, có thể phát sinh chu trình | Chọn một phía chứa FK và quy tắc rõ |
| Dùng `bio IS NULL` để suy ra chưa có hồ sơ | Hồ sơ tồn tại có thể có bio NULL | Kiểm tra PK của bảng bên phải `IS NULL` |
| Chỉ `SELECT` kiểm tra chưa tồn tại trước `INSERT` | Hai request đồng thời có thể tạo trùng | Ràng buộc duy nhất do DBMS thực thi |
| Đặt `UNIQUE(learner_id)` khi cần giữ nhiều phiên bản lịch sử | Không thể lưu lịch sử hoặc đổi phiên bản | Tách bản hiện hành và lịch sử, hoặc unique theo điều kiện |
| Bỏ qua dữ liệu cũ khi thêm `UNIQUE` | Migration thất bại hoặc khóa bảng lâu | Phát hiện trùng, phân tích, dọn và triển khai có kiểm soát |
| Tách thuộc tính đơn giản ra bảng 1–1 không có lý do | Tăng JOIN và phức tạp mà không có lợi ích | Gộp bảng nếu không cần vòng đời/quyền riêng |
| Cho rằng mã chứng chỉ `UNIQUE` đã đảm bảo 1–1 với đăng ký | Một đăng ký vẫn có thể có nhiều mã chứng chỉ khác nhau | `UNIQUE(enrollment_id)` bên cạnh mã riêng |
| Quên nói “tối đa một” hay “đúng một” | Lược đồ không phản ánh điều kiện tối thiểu | Ghi rõ `0..1`/`1..1` ở cả hai chiều |

## 16. Quy trình thiết kế 1–1 qua sáu bước

Khi nhận yêu cầu, hãy theo trình tự:

**Bước 1 — Xác định hai đối tượng và danh tính.** A và B là hai thực thể có vòng đời riêng, hay B chỉ là nhóm thuộc tính của A? B có mã định danh độc lập cần công bố không?

**Bước 2 — Viết bội số ở cả hai chiều.** Ví dụ: mỗi A có `0..1` B; mỗi B có `1..1` A. Không dừng ở câu “A và B là quan hệ một–một” vì chưa đủ thông tin bắt buộc/tùy chọn.

**Bước 3 — Quyết định một bảng hay hai bảng.** Nếu toàn bộ thuộc tính đi cùng nhau và B không có vòng đời/quyền riêng, cân nhắc gộp. Nếu tách, chọn phía chứa FK dựa vào phụ thuộc vòng đời và cách truy vấn.

**Bước 4 — Đặt ràng buộc để bảo đảm tối đa một.** Shared PK nếu B dùng danh tính A; hoặc `UNIQUE(FK)` nếu B có PK riêng. Thêm `NOT NULL` cho liên kết bắt buộc ở phía chứa FK và `FOREIGN KEY` để tránh tham chiếu mồ côi.

**Bước 5 — Quy định xóa, cập nhật, phiên bản.** Có xóa cùng nhau không? Có cho lưu nhiều bản lịch sử nhưng chỉ một bản đang hoạt động không? Nếu có, thiết kế mô hình theo thời gian thay vì ép một `UNIQUE` toàn bảng không phù hợp.

**Bước 6 — Thử các ca phản ví dụ và đồng thời.** Thử thêm B thứ hai cho cùng A, thêm B trỏ đến A không tồn tại, thêm A không có B, tạo hai B đồng thời, xóa A có B và cập nhật phiên bản đang hoạt động. Nếu kết quả không đúng quy tắc, xem lại DDL hoặc cơ chế nghiệp vụ bổ sung.

## 17. Bài tập vận dụng

### Bài 1 — Chỉ có FK có đủ không?

Cho lược đồ:

```sql
CREATE TABLE people (
    person_id BIGINT PRIMARY KEY
);

CREATE TABLE passports (
    passport_id BIGINT PRIMARY KEY,
    person_id BIGINT NOT NULL REFERENCES people(person_id)
);
```

**Câu hỏi:** Một người có thể có hai passport trong bảng không? Nếu quy tắc của bài tập là “mỗi người tối đa một passport”, cần thêm gì?

**Gợi ý:** Có thể, vì chưa có `UNIQUE(person_id)`. Thêm ràng buộc duy nhất trên `passports.person_id`; vẫn cần FK và `NOT NULL` như đã có. Trong thực tế, yêu cầu có thể phải xét nhiều hộ chiếu qua thời gian, nhưng giả định của bài tập là một bản ghi hiện hành cho mỗi người.

### Bài 2 — Shared PK và tính bắt buộc

Có `learners` và `learner_profiles` với `learner_profiles.learner_id` vừa PK vừa FK, không có cơ chế khác.

**Câu hỏi:** Có thể có học viên chưa có hồ sơ không? Có thể có hồ sơ trỏ đến học viên không tồn tại không? Có thể có hai hồ sơ cho cùng một học viên không?

**Gợi ý:** Có thể **chưa có hồ sơ**. Không thể có hồ sơ trỏ đến học viên không tồn tại. Không thể có hai hồ sơ cùng `learner_id`. Đây là trường hợp `0..1` từ học viên sang hồ sơ.

### Bài 3 — NULL trong UNIQUE

Bảng `employees` có `locker_id BIGINT UNIQUE REFERENCES lockers(locker_id)`, không khai báo `NOT NULL`. Với PostgreSQL thông thường, hai nhân viên đều có `locker_id = NULL` được không?

**Gợi ý:** Được. `UNIQUE` mặc định cho phép nhiều NULL; chúng biểu diễn hai nhân viên chưa được phân công. Hai nhân viên dùng **cùng một mã tủ khác NULL** thì không được.

### Bài 4 — UNIQUE ghép có đúng không?

Nhà phát triển dùng `UNIQUE(learner_id, profile_type)` để diễn đạt “mỗi học viên chỉ có một hồ sơ”. Có gì chưa đúng?

**Gợi ý:** Ràng buộc đó chỉ cấm trùng **cùng loại hồ sơ**, vẫn cho phép một học viên có hồ sơ `PUBLIC` và `PRIVATE`. Nếu thật sự chỉ một hồ sơ nói chung, cần `UNIQUE(learner_id)` hoặc shared PK.

### Bài 5 — Chứng chỉ có cấp lại

Trung tâm muốn giữ lịch sử tất cả các lần **cấp lại chứng chỉ**, nhưng trên giao diện chỉ có **một chứng chỉ hiện hành** cho mỗi lượt đăng ký.

**Yêu cầu:** Chọn bội số theo lịch sử và theo hiện hành. Đề xuất cách lưu.

**Gợi ý:** Lịch sử 1–N; hiện hành tối đa 1. Dùng bảng phát hành chứng chỉ nhiều hàng với trạng thái/thời điểm và một ràng buộc duy nhất có điều kiện cho bản hiện hành, hoặc tách bản hiện hành khỏi bảng lịch sử. Cần định nghĩa rõ thời điểm hiệu lực và xử lý đồng thời.

### Bài 6 — Tìm học viên chưa có hồ sơ

Với hai bảng `learners` và `learner_profiles`, viết SQL liệt kê học viên chưa có hồ sơ. Tại sao `p.bio IS NULL` chưa đủ?

**Gợi ý:**

```sql
SELECT l.learner_id, l.full_name
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE p.learner_id IS NULL;
```

Vì `bio` có thể là NULL ngay cả khi hàng hồ sơ tồn tại; `learner_id` phía hồ sơ là PK và không NULL trong hàng thật.

### Bài 7 — Hai request tạo trùng

Hai request đồng thời cùng tạo hồ sơ cho học viên 1, đều dùng `SELECT` để thấy “chưa có hồ sơ” trước khi chèn.

**Câu hỏi:** Vì sao kiểm tra trong ứng dụng chưa đủ? Cơ chế nào đảm bảo không thể commit hai hồ sơ?

**Gợi ý:** Đây là lỗi cạnh tranh kiểm tra–chèn. PK dùng chung hoặc `UNIQUE` trên FK được DBMS thực thi giúp ngăn cả hai bản ghi trùng cùng tồn tại. Ứng dụng phải xử lý lỗi/đường đi idempotent phù hợp.

### Bài 8 — Bắt buộc có đúng một ở hai phía

Một hệ thống muốn mọi tài khoản **phải có đúng một** bản cấu hình và mỗi cấu hình thuộc đúng một tài khoản. Nhà phát triển dùng `config.account_id UNIQUE NOT NULL REFERENCES accounts(account_id)`.

**Câu hỏi:** Đã bảo đảm mọi tài khoản có một cấu hình chưa? Nêu hai cách hoàn thiện.

**Gợi ý:** Chưa. Lược đồ chỉ bảo đảm **nếu cấu hình tồn tại** thì nó thuộc một tài khoản và không có cấu hình thứ hai cho cùng tài khoản. Có thể gộp cấu hình bắt buộc vào bảng tài khoản, hoặc dùng giao dịch tạo cả hai và cơ chế chặt hơn để ngăn trạng thái thiếu cấu hình trong toàn bộ vòng đời.

### Bài 9 — Phân công tủ và UNIQUE ở hai đầu

Một bảng `locker_assignments(employee_id, locker_id)` có FK đến bảng `employees` và `lockers`, và chỉ có `UNIQUE(employee_id, locker_id)`.

**Câu hỏi:** Có bảo đảm mỗi nhân viên chỉ một tủ và mỗi tủ chỉ một nhân viên không?

**Gợi ý:** Không. Hai cặp `(1,10)` và `(1,20)` vẫn khác nhau, cũng như `(1,10)` và `(2,10)`. Với một bảng chỉ lưu phân công hiện hành, cần `UNIQUE(employee_id)` và `UNIQUE(locker_id)` riêng, ngoài FK và quy tắc không NULL nếu phân công bắt buộc có cả hai đối tượng.

## 18. Tổng kết

Ánh xạ quan hệ 1–1 không chỉ là vẽ một đường nối trên sơ đồ ER. Đó là việc **biến một quy tắc nghiệp vụ thành ràng buộc mà DBMS có thể kiểm tra**.

Ghi nhớ bốn nguyên tắc:

1. **FK đảm bảo liên kết hợp lệ**, nhưng riêng FK **không giới hạn số hàng con** cùng tham chiếu một hàng cha.
2. **Shared PK** hoặc **FK có `UNIQUE`** bảo đảm mỗi hàng cha liên kết với **tối đa một hàng con**; `NOT NULL` hoặc PK bảo đảm hàng phía con không thiếu tham chiếu nếu nghiệp vụ yêu cầu.
3. **“Tối đa một” không phải “bắt buộc đúng một”**. Muốn bảo đảm mỗi cha luôn có con, cần thiết kế thêm (hoặc gộp bảng) chứ không chỉ đặt `UNIQUE`.
4. **Lịch sử có thể là 1–N dù trạng thái hiện hành là 1–1**. Đừng ép một `UNIQUE` toàn bảng lên các lần phát hành, phân công hay phiên bản hợp lệ trong quá khứ.

Khi thiết kế cơ sở dữ liệu, hãy đọc đúng bội số theo **hai chiều**, kiểm tra hành vi `NULL`, xác định vòng đời/xóa dữ liệu và thử tình huống ghi đồng thời. Cách tư duy này kết nối trực tiếp với các chủ đề của **DATABASE_FUNDAMENTALS**: mô hình quan hệ, khóa và ràng buộc toàn vẹn, chuẩn hóa, truy vấn `JOIN`, giao dịch, chỉ mục và vận hành dữ liệu đáng tin cậy.
