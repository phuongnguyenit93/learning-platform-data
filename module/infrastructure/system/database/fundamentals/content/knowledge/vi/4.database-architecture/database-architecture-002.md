# Mô hình khái niệm, mô hình logic và mô hình vật lý trong quá trình thiết kế

> **Chương:** Kiến trúc cơ sở dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Khi xây dựng một nền tảng học trực tuyến, người quản lý có thể yêu cầu: “Học viên đăng ký khóa học, mỗi khóa có nhiều bài học và hệ thống theo dõi tiến độ của từng học viên”. Yêu cầu này có thể hiểu ngay ở góc độ nghiệp vụ, nhưng chưa nói dữ liệu sẽ gồm những bảng nào, dùng khóa gì, lưu trên đĩa ra sao hay cần chỉ mục nào.

Nếu bắt đầu bằng việc tạo bảng hoặc tối ưu truy vấn mà chưa làm rõ nghiệp vụ, ta dễ thiết kế sai quan hệ, bỏ sót ràng buộc và phải sửa hệ thống khi có dữ liệu thật. Vì vậy, thiết kế cơ sở dữ liệu thường tiến qua **ba mức mô hình: khái niệm (conceptual), logic (logical) và vật lý (physical)**. Chúng nối tiếp nhau, đồng thời có thể được điều chỉnh lặp lại khi phát hiện yêu cầu mới.

Bài học thuộc mô-đun **DATABASE_FUNDAMENTALS**, cung cấp nền tảng để học hệ quản trị cơ sở dữ liệu (DBMS), mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc lựa chọn, kết nối, vận hành dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mục tiêu**, **phạm vi** và **sản phẩm đầu ra** của mô hình khái niệm, logic và vật lý.
2. Chuyển một mô tả nghiệp vụ thành **thực thể, thuộc tính, quan hệ và ràng buộc** ở mức khái niệm.
3. Từ mô hình khái niệm, xây dựng **lược đồ logic** gồm bảng, khóa chính, khóa ngoại, kiểu dữ liệu và quy tắc toàn vẹn.
4. Nêu các lựa chọn ở mức vật lý như **chỉ mục, tổ chức lưu trữ, phân vùng** và cách đo hiệu quả.
5. Giải thích vì sao thiết kế có tính lặp, cần kiểm thử bằng dữ liệu thực tế và phải quan tâm đến giao dịch, truy cập đồng thời và vận hành.
6. Tránh nhầm lẫn giữa ba mức **thiết kế dữ liệu** với các mức **khung kiến trúc DBMS**.

## 1. Ba mức mô hình giải quyết ba câu hỏi khác nhau

| Mức mô hình | Câu hỏi trọng tâm | Đối tượng tham gia chính | Sản phẩm điển hình |
|---|---|---|---|
| **Khái niệm (conceptual)** | Nghiệp vụ có những đối tượng nào, liên hệ ra sao, điều gì phải đúng? | Người hiểu nghiệp vụ, phân tích viên, kiến trúc sư dữ liệu | Thuật ngữ, quy tắc nghiệp vụ, sơ đồ thực thể–quan hệ (ER) ở mức cao |
| **Logic (logical)** | Biểu diễn các đối tượng đó thành cấu trúc dữ liệu và ràng buộc như thế nào? | Người thiết kế dữ liệu, lập trình viên, DBA | Lược đồ quan hệ/tài liệu/đồ thị; bảng, cột, khóa, tham chiếu, quy tắc hợp lệ |
| **Vật lý (physical)** | Triển khai dữ liệu và đường truy cập trong DBMS cụ thể để đáp ứng tải và vận hành ra sao? | DBA, kỹ sư dữ liệu, kỹ sư vận hành | Chỉ mục, cách tổ chức lưu trữ, phân vùng, cấu hình và kế hoạch kiểm chứng hiệu năng |

Có thể hình dung quá trình này như sau:

```mermaid
flowchart TD
    R["Yêu cầu nghiệp vụ và mẫu truy cập"] --> C["Mô hình khái niệm: thực thể, quan hệ, quy tắc"]
    C --> L["Mô hình logic: cấu trúc, khóa, ràng buộc"]
    L --> P["Thiết kế vật lý: chỉ mục, lưu trữ, phân vùng"]
    P --> V["Kiểm thử: đúng nghiệp vụ, hiệu năng, vận hành"]
    V --> A{"Đáp ứng yêu cầu?"}
    A -->|Có| D["Triển khai và theo dõi"]
    A -->|Chưa| R
```

Mũi tên cho thấy **thứ tự lập luận**, không bắt buộc ba nhóm công việc phải hoàn toàn tách biệt. Ví dụ, khi thấy truy vấn tiến độ chậm, nhóm có thể chỉnh chỉ mục vật lý; khi nhận ra học viên có thể đăng ký lại cùng một khóa nhiều lần, phải quay về xác nhận nghiệp vụ và sửa mô hình khái niệm, rồi mới điều chỉnh logic và vật lý.

### Mô hình, lược đồ và dữ liệu cụ thể

- **Mô hình dữ liệu** là hệ khái niệm để biểu diễn dữ liệu: thực thể, quan hệ, ràng buộc hoặc bảng, tài liệu, đồ thị tùy cách tiếp cận.
- **Lược đồ (schema)** là bản thiết kế cụ thể của dữ liệu tại một mức: ví dụ bảng `enrollments` gồm các cột `student_id`, `course_id`, `status`.
- **Dữ liệu hiện có (instance)** là các giá trị cụ thể tại một thời điểm: học viên `HV01` đăng ký khóa `KH10` vào ngày 10/12/2026.
- **DBMS** là phần mềm triển khai và quản lý cơ sở dữ liệu, ví dụ PostgreSQL, MySQL hay MongoDB.

Thêm một dòng đăng ký thường thay đổi **dữ liệu**. Thêm cột vào bảng thay đổi **lược đồ logic**. Thêm chỉ mục thường thay đổi cách tổ chức hoặc truy cập ở **mức vật lý**. Phân biệt các trường hợp này giúp nhận diện tác động và chọn loại kiểm thử phù hợp.

## 2. Bài toán xuyên suốt: đăng ký khóa học

Giả sử nền tảng cần chức năng cơ bản:

- Học viên có thể xem danh sách khóa học và đăng ký nhiều khóa.
- Một khóa học có thể có nhiều học viên và gồm nhiều bài học được sắp thứ tự.
- Khi đăng ký, hệ thống lưu thời điểm, trạng thái và tỷ lệ hoàn thành của học viên trong khóa.
- Trong **phiên bản nghiệp vụ đang thiết kế**, mỗi học viên chỉ có **một bản ghi đăng ký cho mỗi khóa**; chưa có chức năng học lại với lịch sử nhiều lần.
- Tiến độ hợp lệ từ **0% đến 100%**.
- Học viên không thể đăng ký một khóa hoặc sử dụng một mã học viên không tồn tại.
- Màn hình “Khóa học của tôi” cần liệt kê nhanh các khóa đang học theo thời điểm đăng ký mới nhất.

Các ý trên vừa mô tả **đối tượng và quy tắc**, vừa chứa một **mẫu truy cập** quan trọng. Ta sẽ lần lượt sử dụng chúng ở ba mức.

## 3. Mô hình khái niệm: hiểu đúng nghiệp vụ trước khi chọn cấu trúc

Ở mức **khái niệm**, trọng tâm là người dùng và hệ thống đang nói về điều gì. Ta chưa cần chọn PostgreSQL hay MongoDB, chưa cần quyết định chỉ mục B-tree hay kiểu dữ liệu `VARCHAR(100)`.

### 3.1. Xác định thực thể và thuộc tính nghiệp vụ

| Thực thể | Ý nghĩa | Thuộc tính nghiệp vụ tiêu biểu |
|---|---|---|
| **Học viên (Student)** | Người tham gia học | Mã học viên, họ tên |
| **Khóa học (Course)** | Chương trình học có thể đăng ký | Mã khóa học, tiêu đề |
| **Bài học (Lesson)** | Một đơn vị nội dung thuộc khóa | Mã bài, tiêu đề, vị trí trong khóa |
| **Đăng ký (Enrollment)** | Sự kiện/trạng thái học viên tham gia một khóa | Học viên, khóa, ngày đăng ký, trạng thái, tiến độ |

**Đăng ký** cần được xem là một thực thể liên kết, vì mối quan hệ “học viên học khóa” có những thuộc tính riêng: **ngày đăng ký, trạng thái và tiến độ**. Các thuộc tính này không mô tả riêng học viên hay riêng khóa học.

### 3.2. Xác định quan hệ và lực lượng liên kết

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : "co dang ky"
    COURSE ||--o{ ENROLLMENT : "duoc dang ky"
    COURSE ||--o{ LESSON : "gom bai hoc"

    STUDENT {
        string student_code "Ma hoc vien"
        string full_name "Ho ten"
    }
    COURSE {
        string course_code "Ma khoa hoc"
        string title "Tieu de"
    }
    ENROLLMENT {
        datetime enrolled_at "Thoi diem dang ky"
        string status "Trang thai"
        decimal progress_percent "Tien do 0-100"
    }
    LESSON {
        string lesson_code "Ma bai hoc"
        string title "Tieu de"
        integer position "Vi tri"
    }
```

Cách đọc sơ đồ:

- Một **học viên** có thể có **0 hoặc nhiều đăng ký**; mỗi bản đăng ký thuộc **đúng 1 học viên**.
- Một **khóa học** có thể có **0 hoặc nhiều đăng ký**; mỗi bản đăng ký thuộc **đúng 1 khóa**.
- Một **khóa học** có thể có **0 hoặc nhiều bài học** trong mô hình minh họa; mỗi bài thuộc **đúng 1 khóa**.
- Học viên và khóa học có quan hệ **nhiều–nhiều**, được biểu diễn thông qua **Đăng ký**.

Ký hiệu `||` ở đầu quan hệ có nghĩa một đối tượng bắt buộc; `o{` biểu thị có thể có không hoặc nhiều đối tượng liên quan. Sơ đồ dùng nhãn tiếng Việt không dấu để dễ tương thích với bộ vẽ Mermaid; nội dung nghiệp vụ vẫn theo các mô tả trên.

### 3.3. Ghi các ràng buộc bằng ngôn ngữ nghiệp vụ

Một sơ đồ ER chưa thể hiện hết quy tắc. Cần ghi rõ các giả định:

1. **Danh tính:** mỗi học viên có một mã ổn định; mỗi khóa có một mã ổn định. Hai học viên có thể trùng họ tên.
2. **Duy nhất:** mỗi cặp học viên–khóa học có tối đa một bản đăng ký trong phiên bản này.
3. **Tham chiếu hợp lệ:** đăng ký phải thuộc về học viên và khóa đang tồn tại.
4. **Tiến độ:** tỷ lệ hoàn thành nằm trong khoảng 0–100%, bao gồm hai đầu mút.
5. **Thứ tự bài học:** trong một khóa không có hai bài ở cùng vị trí.
6. **Trạng thái:** chỉ dùng các trạng thái đã xác định, ví dụ `ACTIVE`, `COMPLETED`, `CANCELLED`.

Một câu hỏi cần xác minh với người phụ trách nghiệp vụ là: **học viên có được đăng ký lại khóa đã hoàn thành hay không?** Nếu câu trả lời là “có, phải giữ lịch sử từng lần”, quy tắc duy nhất ở trên không còn phù hợp. Điều này cho thấy mô hình khái niệm không chỉ là sơ đồ đẹp; nó giúp phát hiện các quyết định nghiệp vụ còn thiếu.

### Kết quả của bước khái niệm

Ta đã có **ngôn ngữ chung**, danh sách thực thể và quan hệ, cùng các quy tắc có thể được kiểm chứng. Nhưng ta chưa xác định liệu ứng dụng sẽ lưu dữ liệu trong các bảng quan hệ, tài liệu JSON hay mô hình khác. Quyết định đó thuộc về mức logic.

## 4. Mô hình logic: chuyển nghiệp vụ thành cấu trúc dữ liệu

**Mô hình logic** biến các khái niệm nghiệp vụ thành cấu trúc mà một loại mô hình dữ liệu có thể biểu diễn được. Trong ví dụ này, ta chọn **mô hình quan hệ**, vì cần quan hệ rõ ràng giữa học viên, khóa và đăng ký, cùng khóa ngoại, ràng buộc duy nhất và truy vấn kết hợp.

Đây là lựa chọn phục vụ ví dụ, không phải quy tắc rằng mọi hệ thống học trực tuyến đều phải dùng DBMS quan hệ.

### 4.1. Ánh xạ thực thể và quan hệ sang bảng

| Đối tượng khái niệm | Cấu trúc logic | Định danh và liên kết |
|---|---|---|
| Học viên | `students` | Khóa chính `student_id` |
| Khóa học | `courses` | Khóa chính `course_id` |
| Bài học | `lessons` | Khóa chính `lesson_id`; khóa ngoại `course_id` |
| Đăng ký | `enrollments` | Khóa chính `enrollment_id`; khóa ngoại `student_id` và `course_id`; duy nhất cặp `(student_id, course_id)` |

Có thể chọn khóa chính ghép `(student_id, course_id)` cho `enrollments`. Ở đây ta dùng `enrollment_id` riêng để minh họa **khóa thay thế (surrogate key)**, đồng thời giữ ràng buộc `UNIQUE(student_id, course_id)` để bảo vệ quy tắc nghiệp vụ. Một khóa thay thế **không tự thay thế** được quy tắc duy nhất.

### 4.2. Lược đồ quan hệ đề xuất

```text
students(
  student_id PK,
  student_code UNIQUE,
  full_name
)

courses(
  course_id PK,
  course_code UNIQUE,
  title
)

lessons(
  lesson_id PK,
  course_id FK -> courses.course_id,
  position,
  title,
  UNIQUE(course_id, position)
)

enrollments(
  enrollment_id PK,
  student_id FK -> students.student_id,
  course_id FK -> courses.course_id,
  enrolled_at,
  status,
  progress_percent,
  UNIQUE(student_id, course_id)
)
```

Ở mức logic, các quan hệ và ràng buộc này quan trọng hơn việc DBMS đặt bản ghi trong trang đĩa nào. Cũng cần thống nhất quy tắc **xóa** học viên hoặc khóa: từ chối xóa khi còn đăng ký, xóa dây chuyền hay lưu trạng thái ngừng hoạt động? Ví dụ này chọn **không tự động xóa dây chuyền** để tránh mất thông tin đăng ký ngoài ý muốn.

### 4.3. DDL SQL minh họa

Đoạn sau dùng **PostgreSQL** làm ví dụ triển khai lược đồ logic; cú pháp và tính năng cụ thể có thể khác ở DBMS khác.

```sql
CREATE TABLE students (
    student_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(20) NOT NULL UNIQUE,
    full_name    VARCHAR(150) NOT NULL
);

CREATE TABLE courses (
    course_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title       VARCHAR(200) NOT NULL
);

CREATE TABLE lessons (
    lesson_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    position  INTEGER NOT NULL CHECK (position > 0),
    title     VARCHAR(200) NOT NULL,
    CONSTRAINT uq_lesson_position UNIQUE (course_id, position)
);

CREATE TABLE enrollments (
    enrollment_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id       BIGINT NOT NULL REFERENCES students(student_id),
    course_id        BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status           VARCHAR(20) NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_percent NUMERIC(5,2) NOT NULL DEFAULT 0
                     CHECK (progress_percent BETWEEN 0 AND 100),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
```

Giải thích các lựa chọn:

- `PRIMARY KEY` phân biệt từng bản ghi; ví dụ dùng `BIGINT` tự sinh làm định danh nội bộ.
- `UNIQUE` ở `student_code` và `course_code` đảm bảo mã nghiệp vụ không trùng; nếu được phép đổi mã, cần quy trình quản lý thay đổi.
- `FOREIGN KEY` thể hiện quan hệ và giúp ngăn tham chiếu đến bản ghi không tồn tại.
- `NOT NULL` yêu cầu giá trị ở các cột bắt buộc.
- `CHECK` giới hạn trạng thái, vị trí bài và tiến độ theo quy tắc đã thống nhất.
- `UNIQUE(student_id, course_id)` bảo vệ “một lượt đăng ký cho mỗi cặp học viên–khóa”.
- `TIMESTAMPTZ` là kiểu ngày giờ có xử lý múi giờ của PostgreSQL; cần thống nhất cách hiển thị múi giờ trong ứng dụng.

Cú pháp có tên DBMS cụ thể vì để chạy được cần chọn kiểu dữ liệu và cú pháp thật. **Ranh giới logic–vật lý không tuyệt đối:** chọn kiểu `VARCHAR` hay `BIGINT` trong DDL cũng có hệ quả lên lưu trữ, nhưng mục đích của lược đồ trên là minh họa quan hệ, trường và điều kiện hợp lệ. Ta sẽ đánh giá chi tiết truy cập và lưu trữ ở bước vật lý.

### 4.4. Vì sao không đặt mọi dữ liệu vào một bảng?

Một thiết kế phẳng như sau có vẻ tiện khi xem báo cáo:

| student_code | student_name | course_code | course_title | progress |
|---|---|---|---|---:|
| HV01 | An | KH10 | SQL cơ bản | 40 |
| HV01 | An | KH20 | Cơ sở dữ liệu | 20 |
| HV02 | Bình | KH10 | SQL cơ bản | 100 |

Nhưng tên học viên và tên khóa bị **lặp lại** theo số đăng ký. Nếu đổi tên khóa `KH10` mà chỉ sửa một số dòng, báo cáo sẽ xuất hiện nhiều tiêu đề cho cùng một khóa. Các vấn đề tương tự gồm **bất thường khi thêm, sửa và xóa** dữ liệu.

Việc tách `students`, `courses` và `enrollments` là một bước hướng tới **chuẩn hóa**: thông tin học viên và khóa được lưu ở nơi đại diện của chúng, còn đăng ký giữ quan hệ và thuộc tính của việc tham gia. Chuẩn hóa không phải mục tiêu “càng nhiều bảng càng tốt”; cần dựa trên **phụ thuộc dữ liệu**, quy tắc nghiệp vụ và nhu cầu truy vấn.

### 4.5. Kiểm chứng logic bằng truy vấn

Chức năng “Khóa học của tôi” cần hiển thị các khóa còn hoạt động của một học viên. Ví dụ, với `student_id = 42`:

```sql
SELECT
    c.course_code,
    c.title,
    e.progress_percent,
    e.enrolled_at
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 42
  AND e.status = 'ACTIVE'
ORDER BY e.enrolled_at DESC;
```

Câu truy vấn này giúp kiểm chứng rằng mô hình logic có thể **trả lời câu hỏi nghiệp vụ**. Sau đó mới cần đánh giá tốc độ khi bảng `enrollments` có hàng triệu bản ghi. Nếu truy vấn trả dữ liệu đúng nhưng mất vài giây, có thể cần điều chỉnh thiết kế vật lý. Nếu truy vấn không phân biệt được “học lần một” và “học lần hai” khi nghiệp vụ yêu cầu, vấn đề nằm ở mô hình logic và giả định nghiệp vụ, không thể giải quyết chỉ bằng chỉ mục.

### 4.6. Nếu chọn mô hình phi quan hệ thì sao?

Mức logic không nhất thiết biến thành bảng. Với một DBMS tài liệu, khóa học và danh sách bài học có thể được biểu diễn thành tài liệu lồng nhau:

```json
{
  "course_code": "KH10",
  "title": "SQL cơ bản",
  "lessons": [
    { "position": 1, "title": "Khái niệm cơ sở dữ liệu" },
    { "position": 2, "title": "Bảng và khóa" }
  ]
}
```

Cách biểu diễn này có thể thuận lợi khi nội dung khóa thường được **đọc cùng nhau** và danh sách bài học có kích thước hợp lý. Tuy nhiên, nếu một bài học cần dùng ở nhiều khóa và chỉnh sửa độc lập, nhúng toàn bộ nội dung có thể gây lặp. Các lượt đăng ký tăng theo số học viên và được cập nhật đồng thời thường nên được mô hình hóa riêng thay vì nhúng toàn bộ vào một tài liệu khóa.

Lựa chọn mô hình logic phụ thuộc các **mẫu truy cập**, cách cập nhật, ràng buộc, quy mô và khả năng của DBMS. Cùng một mô hình khái niệm có thể được ánh xạ thành nhiều mô hình logic khác nhau, miễn vẫn đáp ứng đúng nghiệp vụ.

## 5. Mô hình vật lý: tổ chức lưu trữ và truy cập cho hệ thống thật

**Thiết kế vật lý** chọn cách thực thi mô hình logic trên một DBMS và hạ tầng cụ thể. Trọng tâm gồm **tốc độ truy vấn**, **chi phí ghi**, **dung lượng**, **truy cập đồng thời**, **độ sẵn sàng** và **khả năng vận hành**.

Các quyết định vật lý thường gặp:

| Quyết định | Ví dụ | Vì sao cần cân nhắc |
|---|---|---|
| **Chỉ mục** | Chỉ mục theo `student_id`, `status`, `enrolled_at` | Tăng khả năng lọc và sắp xếp nhanh cho truy vấn phù hợp |
| **Tổ chức dữ liệu** | Bố trí bản ghi, trang lưu trữ, nén nếu DBMS hỗ trợ | Ảnh hưởng I/O, dung lượng và thời gian truy cập |
| **Phân vùng** | Phân vùng dữ liệu sự kiện theo tháng khi thật sự cần | Hỗ trợ quản lý tập dữ liệu lớn, có thể giúp thu hẹp vùng quét |
| **Thống kê, kế hoạch truy vấn** | `EXPLAIN`, `EXPLAIN ANALYZE` | Kiểm tra DBMS thực sự chọn cách truy cập nào |
| **Cấu hình và tài nguyên** | Bộ nhớ, kết nối, thiết bị lưu trữ, thời gian bảo trì | Tác động độ trễ, tải đồng thời và chi phí |
| **Sao lưu/khôi phục** | Chính sách sao lưu, kiểm thử khôi phục, mục tiêu phục hồi | Giữ dữ liệu có thể sử dụng lại sau sự cố |

### 5.1. Thiết kế chỉ mục theo truy vấn thực tế

Truy vấn ở phần trước thường lọc theo `student_id` và `status`, rồi sắp theo `enrolled_at` giảm dần. Trên PostgreSQL, có thể **thử** chỉ mục B-tree:

```sql
CREATE INDEX idx_enrollments_student_status_date
ON enrollments (student_id, status, enrolled_at DESC);
```

Thứ tự cột được chọn để phù hợp với điều kiện bằng nhau ở `student_id`, `status` và thứ tự sắp xếp theo thời gian. Nếu nhiều truy vấn chỉ lọc theo `student_id`, chỉ mục đã được tạo ngầm từ `UNIQUE(student_id, course_id)` có thể cũng hỗ trợ một phần. Vì vậy, cần xem xét **chỉ mục đã tồn tại**, tránh tạo thêm nhiều chỉ mục trùng lợi ích.

Để xem kế hoạch thực thi dự kiến:

```sql
EXPLAIN
SELECT
    c.course_code,
    c.title,
    e.progress_percent,
    e.enrolled_at
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 42
  AND e.status = 'ACTIVE'
ORDER BY e.enrolled_at DESC;
```

`EXPLAIN` không thực thi truy vấn đọc trong ví dụ này; nó cho biết kế hoạch mà PostgreSQL dự kiến sử dụng. `EXPLAIN ANALYZE` **thực thi truy vấn** để đo thực tế, nên phải cân nhắc chi phí, đặc biệt với truy vấn ghi hoặc tải hệ thống đang hoạt động. Một chỉ mục có sẵn không có nghĩa bộ tối ưu hóa luôn chọn nó.

**Đánh đổi:** chỉ mục chiếm dung lượng và phải được duy trì khi chèn, sửa hoặc xóa dòng. Thêm chỉ mục có thể giúp một truy vấn nhanh hơn nhưng khiến tốc độ ghi giảm. Quyết định cuối nên dựa trên phép đo với dữ liệu và tải gần giống sản xuất.

### 5.2. Có cần phân vùng dữ liệu đăng ký không?

Giả sử hệ thống mới có vài nghìn đăng ký. Tạo phân vùng ngay từ đầu có thể thêm độ phức tạp mà chưa giải quyết vấn đề thực tế. Khi số lượng sự kiện học tăng đến hàng trăm triệu bản ghi, dữ liệu sự kiện có thể cần phân vùng theo **thời gian phát sinh**, vì báo cáo và chính sách lưu giữ thường thao tác theo thời gian.

Nhưng không phải cứ “bảng lớn” là “phải phân vùng”:

- Cần biết truy vấn có lọc theo khóa phân vùng không, nếu không DBMS có thể phải kiểm tra nhiều phân vùng.
- Khóa chính, ràng buộc duy nhất và khóa ngoại có thể bị giới hạn hoặc thay đổi cách thực hiện tùy DBMS và chiến lược phân vùng.
- Việc chia phân vùng ảnh hưởng kế hoạch sao lưu, dọn dữ liệu cũ, thao tác ghi và kiểm thử.

Nếu cần đổi từ bảng thường sang bảng phân vùng, phải lập kế hoạch di chuyển dữ liệu và giảm ảnh hưởng đến ứng dụng; cách làm phụ thuộc sản phẩm DBMS. Phân vùng là quyết định **vật lý/cấu trúc triển khai**, nhưng có thể kéo theo thay đổi **logic** ở một số DBMS do giới hạn ràng buộc. Ba mức giúp phân loại vấn đề, không miễn trừ việc kiểm tra tác động chéo.

### 5.3. Hiệu năng không thể chỉ nhìn tốc độ đọc

Trong hệ đăng ký khóa học, hai học viên có thể đăng ký cùng lúc; một học viên cũng có thể gửi hai yêu cầu đăng ký gần như đồng thời từ hai thiết bị. Cần kết hợp:

- **Ràng buộc logic:** `UNIQUE(student_id, course_id)` xác định rõ không chấp nhận cặp đăng ký trùng.
- **Giao dịch:** cập nhật liên quan cần có điểm thành công hoặc thất bại rõ ràng; tránh để lại trạng thái dở dang.
- **Xử lý đồng thời:** ứng dụng phải xử lý trường hợp hai yêu cầu cạnh tranh, ví dụ một yêu cầu nhận lỗi vi phạm ràng buộc duy nhất.
- **Thiết kế vật lý:** chỉ mục và cấu hình ảnh hưởng hiệu năng ghi và mức tranh chấp khi tải tăng.

Một câu lệnh `SELECT` nhanh không có nghĩa toàn bộ hệ thống đáp ứng tốt tải thực tế; phải đo cả ghi, truy vấn hỗn hợp, thời gian chờ khóa, độ trễ ở mức cao (ví dụ p95/p99) và khả năng hồi phục sau sự cố.

## 6. Phân biệt ba mức thiết kế với kiến trúc ba lược đồ DBMS

Hai cách phân loại này thường bị nhầm vì cùng nhắc đến các từ “khái niệm” và “vật lý”.

**Ba mức *thiết kế*** trong bài học:

- **Khái niệm:** hiểu đối tượng và quan hệ từ góc nhìn nghiệp vụ.
- **Logic:** chọn mô hình và cấu trúc dữ liệu, định nghĩa khóa và ràng buộc.
- **Vật lý:** triển khai lưu trữ và đường truy cập trong DBMS cụ thể.

**Kiến trúc ba lược đồ ANSI/SPARC** là một cách giải thích sự trừu tượng hóa trong DBMS:

| Mức theo kiến trúc ba lược đồ | Nội dung |
|---|---|
| **Ngoài (external)** | Những cách nhìn dữ liệu dành cho từng người dùng/ứng dụng |
| **Khái niệm (conceptual schema)** | Lược đồ logic tổng thể của cơ sở dữ liệu được DBMS quản lý |
| **Trong (internal)** | Cách DBMS tổ chức, lưu trữ và truy cập dữ liệu |

Ở kiến trúc ba lược đồ, **lược đồ khái niệm** thường tương ứng gần với **thiết kế logic** của cơ sở dữ liệu; nó không đồng nghĩa hoàn toàn với **mô hình khái niệm nghiệp vụ** trong quy trình thiết kế. Mô hình nghiệp vụ có thể được thảo luận **trước khi** chọn loại DBMS hoặc định nghĩa lược đồ.

Hai bộ ba liên quan vì cùng phục vụ **trừu tượng hóa và giảm phụ thuộc**, nhưng dùng để trả lời hai câu hỏi khác nhau: “Chúng ta **thiết kế** dữ liệu qua những mức nào?” và “DBMS **che giấu** chi tiết ở những mức nào?”.

## 7. Quy trình thiết kế thực tế và điểm kiểm tra ở mỗi mức

Một quy trình vừa đủ thực tế cho bài toán đăng ký học:

### Bước 1 — Thu thập quy tắc và mẫu truy cập

Phỏng vấn người hiểu nghiệp vụ và người dùng, ghi các tình huống điển hình: đăng ký mới, hủy đăng ký, học lại, đổi tên khóa, xem tiến độ, báo cáo tổng hợp. Xác định dữ liệu nào có tính riêng tư, quyền truy cập nào cần hạn chế và hành vi khi có lỗi kết nối.

**Đầu ra:** yêu cầu được xác nhận, quy tắc nghiệp vụ, mẫu đọc/ghi, ước lượng quy mô và ưu tiên.

### Bước 2 — Phác thảo mô hình khái niệm

Vẽ thực thể và quan hệ, ghi rõ bắt buộc/tùy chọn, một–nhiều/nhiều–nhiều, định nghĩa trạng thái, ràng buộc tiến độ và câu hỏi còn mở.

**Điểm kiểm tra:** người phụ trách nghiệp vụ có xác nhận đúng “mỗi học viên chỉ đăng ký một lần mỗi khóa” không?

### Bước 3 — Chọn cách biểu diễn logic

Quyết định dùng mô hình quan hệ, tài liệu, đồ thị hay kết hợp có chủ đích. Với mô hình quan hệ, chuyển mối quan hệ nhiều–nhiều thành bảng liên kết, chọn khóa, kiểu dữ liệu và ràng buộc; xét các nguyên tắc chuẩn hóa.

**Điểm kiểm tra:** mọi quy tắc quan trọng đã được thể hiện bằng ràng buộc DBMS hoặc mã ứng dụng có kiểm thử chưa? Các mẫu truy vấn có thể biểu diễn và cho kết quả đúng không?

### Bước 4 — Thử nghiệm thiết kế vật lý

Tạo dữ liệu mẫu có phân bố gần thực tế, chạy các truy vấn quan trọng, xem kế hoạch thực thi, thử các chỉ mục hợp lý và đo trước/sau. Kiểm thử tải đồng thời, thời gian khôi phục và quy trình sao lưu.

**Điểm kiểm tra:** độ trễ, thông lượng, dung lượng và chi phí có đáp ứng yêu cầu không? Có chỉ mục hoặc cơ chế phân vùng nào tạo chi phí mà lợi ích không đáng kể không?

### Bước 5 — Xem xét thay đổi và vận hành lâu dài

Ghi lại vì sao chọn cấu trúc và các giả định nghiệp vụ. Thiết kế cách di chuyển lược đồ an toàn khi có tính năng mới; theo dõi truy vấn chậm, tăng trưởng dữ liệu, lỗi ràng buộc và khả năng phục hồi.

**Điểm kiểm tra:** nếu thay yêu cầu “một đăng ký” thành “nhiều lần học”, nhóm biết phải sửa mô hình nào trước, thay đổi dữ liệu ra sao và bảo vệ ứng dụng thế nào không?

## 8. Ví dụ phân loại thay đổi theo mức

| Yêu cầu/thay đổi | Mức cần xem xét trước | Giải thích |
|---|---|---|
| Cho phép học viên học lại cùng khóa và lưu từng lần học | **Khái niệm**, rồi **logic** | Thay đổi ý nghĩa và số lượng bản đăng ký; khóa duy nhất cần xem lại |
| Bổ sung địa chỉ email bắt buộc cho học viên | **Khái niệm/logic** | Thêm dữ liệu nghiệp vụ, ràng buộc và chính sách sử dụng; cần xử lý bản ghi cũ |
| Tách bài học khỏi tài liệu khóa để dùng chung ở nhiều khóa | **Khái niệm/logic** | Quan hệ giữa khóa và bài học thay đổi |
| Thêm chỉ mục cho truy vấn “Khóa học của tôi” | **Vật lý** | Giữ nguyên ý nghĩa bảng và truy vấn, đổi đường truy cập |
| Đổi cấu hình lưu trữ hoặc dung lượng bộ nhớ DBMS | **Vật lý/vận hành** | Không nhất thiết đổi lược đồ logic |
| Báo cáo cần “số học viên mới theo tháng” | **Khái niệm/logic**, sau đó tối ưu | Phải định nghĩa “mới”, thời điểm tính, đếm người hay lượt đăng ký |
| Di chuyển dữ liệu sang kho phân tích để dựng báo cáo lịch sử | **Cả ba mức** | Cần định nghĩa nghiệp vụ/chỉ số, mô hình phân tích và phương án tải/lưu trữ |

Việc một thay đổi **bắt đầu** ở một mức không có nghĩa các mức còn lại hoàn toàn không bị tác động. Ví dụ, thay đổi logic có thể buộc tạo lại chỉ mục, chạy di chuyển dữ liệu hoặc sửa kế hoạch sao lưu.

## 9. Các lỗi thiết kế thường gặp

**Lỗi 1 — Tạo bảng trước khi xác định quan hệ nghiệp vụ.**  
Hệ quả là phải sửa khóa và di chuyển dữ liệu khi phát hiện quan hệ nhiều–nhiều hoặc chức năng học lại. Khắc phục bằng cách kiểm tra mô hình khái niệm và quy tắc với người phụ trách.

**Lỗi 2 — Đồng nhất tên đối tượng nghiệp vụ với cấu trúc vật lý.**  
“Đăng ký” là một khái niệm; ở hệ quan hệ có thể thành bảng, ở hệ khác có thể thành tài liệu hoặc cạnh có thuộc tính. Cần tách **điều dữ liệu có nghĩa** khỏi **cách lưu cụ thể**.

**Lỗi 3 — Nghĩ khóa chính thay thế được mọi ràng buộc duy nhất.**  
`enrollment_id` là khóa chính nhưng không tự ngăn hai dòng có cùng `student_id` và `course_id`. Cần thêm ràng buộc phù hợp với quy tắc nghiệp vụ.

**Lỗi 4 — Nghĩ chỉ mục sửa được mô hình logic sai.**  
Chỉ mục có thể giúp truy vấn nhanh hơn, nhưng không khôi phục thông tin “lần học thứ hai” nếu lược đồ đã không có chỗ ghi nhận.

**Lỗi 5 — Tạo nhiều chỉ mục ngay từ đầu mà không đo đạc.**  
Mỗi chỉ mục có chi phí ghi, lưu trữ và bảo trì. Dùng mẫu truy cập thực tế và kế hoạch truy vấn để quyết định.

**Lỗi 6 — Xem sơ đồ ER như danh sách đầy đủ mọi quy tắc.**  
Sơ đồ có thể thiếu ràng buộc về thời gian, trạng thái, quyền xem dữ liệu và các điều kiện nghiệp vụ phức tạp; phải ghi chúng bằng lời và chuyển thành phép kiểm tra.

**Lỗi 7 — Coi thiết kế vật lý chỉ là “tối ưu sau cùng”.**  
Nên ưu tiên tính đúng đắn trước, nhưng các giới hạn của DBMS, khối lượng dữ liệu và mẫu truy cập phải được xem xét **sớm** để tránh thiết kế logic khó triển khai trong thực tế.

## 10. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Phân loại ba hoạt động sau: (a) xác định một học viên có thể học nhiều khóa; (b) tạo bảng `enrollments` với hai khóa ngoại; (c) thêm chỉ mục trên `(student_id, status, enrolled_at)`.

**Câu 2.** Vì sao `enrollments` được mô hình hóa như một thực thể liên kết thay vì chỉ thêm một cột `course_id` vào `students`?

**Câu 3.** Dù `enrollment_id` đã là khóa chính, vì sao vẫn có `UNIQUE(student_id, course_id)`? Khi nào ràng buộc này phải được điều chỉnh?

**Câu 4.** Đội vận hành thêm chỉ mục nhưng truy vấn vẫn quét toàn bảng. Đây là bằng chứng chắc chắn rằng chỉ mục được tạo sai không? Cần xem xét điều gì?

**Câu 5.** Hệ thống có 300 khóa học; mỗi khóa có bài học. Người dùng muốn sử dụng lại cùng một bài trong nhiều khóa mà không nhân đôi nội dung. Cần xem lại quan hệ nào ở mức khái niệm và logic?

**Câu 6.** Một người nói: “Trong kiến trúc ba lược đồ, mức khái niệm chính là bản vẽ thực thể nghiệp vụ không phụ thuộc DBMS”. Nhận định này đã chính xác chưa?

**Câu 7.** Tình huống đăng ký học bị gửi đồng thời hai lần. Mô hình logic và cơ chế xử lý nào cùng cần tham gia để tránh hai đăng ký trùng?

### Đáp án gợi ý

1. (a) **Khái niệm**; (b) **logic**; (c) **vật lý**.
2. Vì học viên có thể học nhiều khóa, mỗi khóa có nhiều học viên; đồng thời mỗi lần đăng ký có thời gian, trạng thái và tiến độ riêng. Một cột `course_id` trên `students` chỉ biểu diễn trực tiếp một khóa cho một học viên.
3. Khóa chính định danh từng dòng; ràng buộc duy nhất bảo vệ quy tắc nghiệp vụ về **một cặp học viên–khóa**. Nếu cho phép nhiều lần học và muốn lưu lịch sử, cần xác định lại định danh lần học và ràng buộc áp dụng.
4. **Không chắc.** Bộ tối ưu hóa có thể thấy quét bảng rẻ hơn khi bảng nhỏ, bộ lọc không chọn lọc hoặc thống kê chưa phản ánh dữ liệu. Cần xem kế hoạch, kích thước bảng, điều kiện truy vấn, chỉ mục hiện có và số liệu đo.
5. Ở mức khái niệm, kiểm tra lại quan hệ **Khóa học–Bài học** có trở thành **nhiều–nhiều** không. Ở mức logic quan hệ, có thể cần bảng liên kết `course_lessons` và ràng buộc vị trí bài trong từng khóa.
6. **Chưa chính xác.** Mức “conceptual schema” của kiến trúc ba lược đồ mô tả lược đồ logic tổng thể của DBMS; mô hình khái niệm nghiệp vụ trong thiết kế thường nằm ở bước trừu tượng hóa yêu cầu trước khi chọn cấu trúc logic.
7. Cần `UNIQUE(student_id, course_id)` ở **mức logic** và thao tác ghi trong **giao dịch**, xử lý hợp lệ trường hợp vi phạm duy nhất hoặc cơ chế chống yêu cầu lặp. Chỉ kiểm tra `SELECT` trước `INSERT` mà không có bảo vệ đồng thời là chưa đủ.

## Ghi nhớ

- **Khái niệm:** hệ thống cần ghi nhận đối tượng, quan hệ và quy tắc nghiệp vụ nào?
- **Logic:** biểu diễn các đối tượng đó bằng cấu trúc, khóa và ràng buộc cụ thể của mô hình dữ liệu được chọn ra sao?
- **Vật lý:** trên DBMS và hạ tầng thật, dữ liệu được truy cập, lưu trữ và vận hành hiệu quả như thế nào?
- Một bài toán nên đi từ **hiểu đúng yêu cầu** đến **mô hình hóa đúng**, rồi **triển khai và đo lường**, đồng thời quay lại các bước trước khi phát hiện giả định sai.
- **Tính toàn vẹn, mẫu truy vấn, giao dịch, chỉ mục và vận hành** phải được phối hợp; tối ưu kỹ thuật không bù đắp được một mô hình nghiệp vụ sai.
