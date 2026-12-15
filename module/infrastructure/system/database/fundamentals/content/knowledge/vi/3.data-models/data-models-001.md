# Mô hình dữ liệu là gì và vì sao phải chọn cách biểu diễn phù hợp

> **Chương:** Các mô hình dữ liệu  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Một nền tảng học trực tuyến cần lưu học viên, khóa học, bài học, lượt đăng ký và tiến độ học. Người học muốn xem các khóa đã đăng ký; giảng viên muốn biết ai đã hoàn thành khóa; nhóm nội dung muốn cập nhật bài học; bộ phận phân tích muốn đo tỷ lệ hoàn thành theo tháng. Nếu đưa tất cả vào một danh sách bản ghi khổng lồ hoặc một tài liệu chứa mọi thứ, hệ thống có thể vẫn chạy ở giai đoạn đầu nhưng sẽ gặp khó khăn khi dữ liệu tăng, phát sinh nhiều mối quan hệ và các thao tác cập nhật diễn ra đồng thời.

Đó là lý do cần **mô hình dữ liệu (data model)**: cách mô tả các đối tượng, thuộc tính, mối quan hệ và quy tắc của dữ liệu, đồng thời xác định hệ thống sẽ biểu diễn và thao tác với dữ liệu như thế nào. Chọn mô hình phù hợp giúp ứng dụng trả lời đúng câu hỏi, giữ dữ liệu nhất quán và phát triển thuận lợi theo yêu cầu thực tế.

Bài học này nằm trong nền tảng về hệ quản trị cơ sở dữ liệu (DBMS), mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa, ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục và nguyên tắc chọn, kết nối, vận hành các hệ thống dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích mô hình dữ liệu là gì; phân biệt **mô hình**, **lược đồ**, **dữ liệu cụ thể** và **DBMS**.
2. Xác định thực thể, thuộc tính, mối quan hệ, lực lượng liên kết và ràng buộc trong một bài toán.
3. Nhận biết ba mức thiết kế **khái niệm – logic – vật lý** và hiểu vai trò của từng mức.
4. So sánh những cách biểu diễn phổ biến: **quan hệ**, **tài liệu**, **khóa–giá trị**, **đồ thị** và **cột rộng**.
5. Giải thích các đánh đổi khi chọn cách biểu diễn theo truy vấn, cập nhật, tính toàn vẹn, quy mô và khả năng vận hành.
6. Phác thảo một mô hình dữ liệu ban đầu từ các yêu cầu nghiệp vụ.

## 1. Mô hình dữ liệu là gì?

**Mô hình dữ liệu** là tập hợp các khái niệm và quy tắc dùng để mô tả dữ liệu: dữ liệu gồm những thành phần nào, chúng liên hệ với nhau ra sao, điều kiện hợp lệ là gì và hệ thống có thể thao tác với chúng theo cách nào.

Ví dụ ở nền tảng học trực tuyến:

- **Học viên** có mã định danh và họ tên.
- **Khóa học** có mã, tiêu đề và các bài học.
- **Đăng ký học** kết nối một học viên với một khóa học, ghi nhận ngày đăng ký, trạng thái và tiến độ.
- **Quy tắc nghiệp vụ:** một bản ghi đăng ký phải gắn với học viên và khóa học tồn tại; tiến độ có giá trị từ 0 đến 100%; mỗi học viên có tối đa một lượt đăng ký *đang được mô hình này quản lý* cho mỗi khóa học.

Các mô tả đó tạo nên một mô hình đơn giản, dù chưa có một dòng SQL hay một tệp dữ liệu nào.

### Những thành phần cơ bản

| Thành phần | Câu hỏi nó giải quyết | Ví dụ |
|---|---|---|
| **Thực thể (entity)** | Hệ thống cần ghi nhận đối tượng gì? | Học viên, khóa học, đăng ký |
| **Thuộc tính (attribute)** | Đối tượng có thông tin nào? | `student_id`, `title`, `progress_percent` |
| **Mối quan hệ (relationship)** | Các đối tượng liên hệ với nhau như thế nào? | Học viên đăng ký khóa học |
| **Lực lượng liên kết (cardinality)** | Một đối tượng có thể liên hệ với bao nhiêu đối tượng khác? | Một học viên có thể đăng ký nhiều khóa |
| **Định danh/khóa (identifier/key)** | Làm sao phân biệt từng đối tượng? | `student_id`, `course_id` |
| **Ràng buộc (constraint)** | Trạng thái dữ liệu nào được coi là hợp lệ? | Tiến độ trong khoảng 0–100% |
| **Thao tác/truy vấn (operations/queries)** | Cần đọc hoặc thay đổi dữ liệu theo cách nào? | Tìm các khóa học mà một học viên đang học |

Trong từng hệ thống, các thuật ngữ có thể được biểu diễn khác nhau: ở hệ quan hệ là bảng, hàng, cột, khóa; ở hệ tài liệu có thể là tài liệu, trường và tham chiếu; ở hệ đồ thị là đỉnh, cạnh và thuộc tính. Điểm chung là **mô hình thể hiện cấu trúc và ý nghĩa**, thay vì chỉ lưu một chuỗi byte không rõ ngữ cảnh.

### Phân biệt mô hình, lược đồ, bản ghi và DBMS

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Mô hình dữ liệu** | Cách tư duy và các quy tắc biểu diễn dữ liệu | Mô hình quan hệ biểu diễn dữ liệu bằng các quan hệ; mô hình đồ thị dùng đỉnh và cạnh |
| **Lược đồ (schema)** | Bản thiết kế cụ thể cho một hệ thống theo mô hình đã chọn | Bảng `students` có `student_id` và `full_name` |
| **Dữ liệu hiện có (instance)** | Giá trị được lưu ở một thời điểm | Học viên `HV01` có tên “An” |
| **DBMS** | Phần mềm quản lý, lưu trữ, truy vấn và cập nhật cơ sở dữ liệu | PostgreSQL, MySQL, MongoDB, Neo4j |
| **Định dạng trao đổi** | Cách mã hóa dữ liệu khi truyền hoặc lưu | JSON, CSV; bản thân định dạng không quyết định toàn bộ mô hình dữ liệu |

Một đoạn JSON có thể được dùng trong cơ sở dữ liệu tài liệu, gửi qua API hoặc lưu trong cột JSON của cơ sở dữ liệu quan hệ. Vì thế **thấy dữ liệu dạng JSON không đủ để kết luận hệ thống dùng mô hình tài liệu**. Tương tự, dùng PostgreSQL không có nghĩa mọi dữ liệu phải được biểu diễn như một bảng phẳng; một DBMS có thể hỗ trợ nhiều kiểu dữ liệu và cơ chế truy vấn.

## 2. Ba mức thiết kế: từ nghiệp vụ đến lưu trữ

Trong thiết kế cơ sở dữ liệu, người ta thường phân biệt các mức mô hình hóa sau:

| Mức | Tập trung vào | Ví dụ trên nền tảng học |
|---|---|---|
| **Khái niệm (conceptual)** | Đối tượng và quan hệ nghiệp vụ, ít phụ thuộc công nghệ | Học viên đăng ký khóa học; khóa học chứa bài học |
| **Logic (logical)** | Biểu diễn bằng cấu trúc của mô hình đã chọn, xác định định danh và ràng buộc | Bảng `students`, `courses`, `enrollments` cùng khóa chính và khóa ngoại |
| **Vật lý (physical)** | Cách DBMS lưu và truy cập dữ liệu trong môi trường triển khai | Chỉ mục trên `student_id`; phân vùng, bố trí dữ liệu, cấu hình lưu trữ |

Ba mức này trả lời những câu hỏi khác nhau. **Mô hình khái niệm** giúp kiểm tra xem ta hiểu đúng bài toán chưa. **Mô hình logic** quyết định cấu trúc dữ liệu để giải quyết bài toán. **Thiết kế vật lý** cân nhắc cách triển khai đạt hiệu năng và chi phí phù hợp.

Việc thêm chỉ mục có thể không đòi hỏi thay đổi nghiệp vụ hoặc danh sách trường mà ứng dụng đọc. Ngược lại, đổi từ “mỗi học viên chỉ đăng ký một lần mỗi khóa” sang “có thể học lại khóa nhiều lần, lưu từng lần riêng biệt” là thay đổi **quy tắc nghiệp vụ và mô hình logic**; không thể chỉ thêm chỉ mục để giải quyết.

### Ví dụ mô hình khái niệm bằng sơ đồ

```mermaid
erDiagram
    STUDENT ||--o{ ENROLLMENT : registers
    COURSE ||--o{ ENROLLMENT : receives
    COURSE ||--o{ LESSON : contains

    STUDENT {
        string student_id
        string full_name
    }
    COURSE {
        string course_id
        string title
    }
    ENROLLMENT {
        string student_id
        string course_id
        date enrolled_at
        string status
        decimal progress_percent
    }
    LESSON {
        string lesson_id
        string course_id
        string title
    }
```

Diễn giải: một học viên có thể có nhiều đăng ký; mỗi đăng ký thuộc một học viên và một khóa học; một khóa học có thể có nhiều đăng ký và nhiều bài học. Ký hiệu trong sơ đồ là một cách trực quan hóa các thực thể và quan hệ. Cần kiểm tra thêm với nghiệp vụ liệu khóa học có bắt buộc phải có bài học hay không, một bài học có thể xuất hiện trong nhiều khóa hay không và có cho phép học lại nhiều lần hay không.

**Điều quan trọng:** mô hình khái niệm là một giả thuyết thiết kế được kiểm chứng cùng người hiểu nghiệp vụ. Nếu giả định về số lượng hoặc ý nghĩa mối quan hệ sai, dù chọn DBMS mạnh đến đâu hệ thống vẫn có thể cho kết quả không đúng yêu cầu.

## 3. Vì sao không nên chọn cách biểu diễn một cách tùy ý?

Mọi cách biểu diễn đều làm một số thao tác **dễ hơn** và một số thao tác khác **phức tạp hơn**. Hãy xem các yêu cầu khác nhau đối với cùng nền tảng:

| Yêu cầu thường gặp | Điều mô hình cần hỗ trợ |
|---|---|
| “Liệt kê khóa đang học của `HV01`.” | Tìm theo học viên và liên kết với khóa |
| “Đăng ký học viên vào một khóa, không tạo đăng ký trùng.” | Ràng buộc duy nhất và cập nhật nhất quán |
| “Mở trang khóa học cùng danh sách 10 bài của khóa.” | Đọc nhiều thông tin liên quan thành một nhóm |
| “Kiểm tra các khóa tiên quyết nhiều cấp.” | Duyệt mối quan hệ nối tiếp |
| “Lấy dữ liệu phiên đăng nhập theo mã phiên.” | Truy cập trực tiếp bằng khóa |
| “Thống kê tỷ lệ hoàn thành theo từng tháng.” | Tổng hợp khối lượng lớn qua thời gian |

Một bảng duy nhất chứa toàn bộ thông tin học viên, khóa học, bài học và lượt học có thể gây lặp dữ liệu. Chẳng hạn, đổi tiêu đề một khóa học có thể phải sửa hàng nghìn dòng đăng ký; nếu chỉ sửa một phần, các dòng sẽ mâu thuẫn. Ngược lại, tách dữ liệu thành rất nhiều thực thể và mối quan hệ có thể làm một số thao tác đọc phải ghép nhiều nguồn hơn.

**Mô hình phù hợp** là mô hình đáp ứng những yêu cầu quan trọng nhất với sự đánh đổi mà hệ thống chấp nhận được. Không có mô hình nào tốt nhất cho mọi tình huống; ngay trong một sản phẩm, các nhóm dữ liệu khác nhau có thể dùng các cách biểu diễn khác nhau.

## 4. Mô hình quan hệ (relational model)

Mô hình quan hệ biểu diễn dữ liệu qua các **quan hệ**; trong triển khai DBMS phổ biến, ta làm việc với **bảng**, **hàng**, **cột**, **khóa** và **ràng buộc**. Các quan hệ được liên kết về mặt logic thông qua giá trị khóa, thay vì nhúng mọi thông tin liên quan vào một bản ghi lớn.

### Biểu diễn đăng ký học bằng các bảng

Có thể thiết kế các bảng `students`, `courses`, `enrollments`. Ví dụ DDL dùng cú pháp SQL thông dụng được PostgreSQL hỗ trợ:

```sql
CREATE TABLE students (
    student_id VARCHAR(12) PRIMARY KEY,
    full_name  VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    title     VARCHAR(200) NOT NULL
);

CREATE TABLE enrollments (
    student_id       VARCHAR(12) NOT NULL
                     REFERENCES students(student_id),
    course_id        VARCHAR(12) NOT NULL
                     REFERENCES courses(course_id),
    enrolled_at      TIMESTAMP NOT NULL,
    status           VARCHAR(20) NOT NULL
                     CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_percent DECIMAL(5,2) NOT NULL DEFAULT 0
                     CHECK (progress_percent BETWEEN 0 AND 100),
    PRIMARY KEY (student_id, course_id)
);
```

Hai khóa ngoại bảo đảm mỗi đăng ký tham chiếu một học viên và khóa học đang tồn tại trong cơ sở dữ liệu, nếu DBMS đang thực thi các ràng buộc đó. Khóa chính ghép `(student_id, course_id)` thể hiện một giả định nghiệp vụ: **mỗi cặp học viên–khóa học chỉ có một bản ghi đăng ký**. Nếu sau này cần lưu lịch sử nhiều lần đăng ký, mô hình này phải thay đổi, chẳng hạn dùng `enrollment_id` riêng và ràng buộc phù hợp cho mỗi lần học.

Ví dụ dữ liệu rút gọn (lược bớt cột `enrolled_at` khi trình bày):

**Bảng `students`:**

| student_id | full_name |
|---|---|
| HV01 | An |
| HV02 | Bình |

**Bảng `courses`:**

| course_id | title |
|---|---|
| KH10 | SQL cơ bản |
| KH20 | Giao dịch và truy cập đồng thời |

**Bảng `enrollments`:**

| student_id | course_id | status | progress_percent |
|---|---|---|---|
| HV01 | KH10 | ACTIVE | 40.00 |
| HV01 | KH20 | ACTIVE | 10.00 |
| HV02 | KH10 | COMPLETED | 100.00 |

Khi hiển thị các khóa đang học của An, ứng dụng có thể sử dụng truy vấn:

```sql
SELECT
    c.course_id,
    c.title,
    e.progress_percent
FROM enrollments AS e
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.student_id = 'HV01'
  AND e.status = 'ACTIVE'
ORDER BY c.title;
```

Kết quả tương ứng: khóa `KH10` có tiến độ `40%` và khóa `KH20` có tiến độ `10%`. Ta không phải sao chép tiêu đề khóa học vào mọi dòng đăng ký: phép `JOIN` liên kết dựa trên khóa.

### Điểm mạnh và đánh đổi

- **Phù hợp:** dữ liệu có nhiều quan hệ rõ ràng, cần ràng buộc toàn vẹn, truy vấn linh hoạt, phép nối và giao dịch cập nhật nhất quán.
- **Cần cân nhắc:** các phép nối qua nhiều bảng có thể tốn tài nguyên; thiết kế lược đồ, chỉ mục và truy vấn ảnh hưởng lớn đến hiệu năng; thay đổi lược đồ vẫn cần quản lý tương thích.
- **Chuẩn hóa:** tách các thông tin như tên học viên, tiêu đề khóa khỏi bảng đăng ký giúp giảm trùng lặp và các lỗi cập nhật. Tuy nhiên, không phải tách càng nhiều bảng càng tốt: phải cân bằng tính toàn vẹn, cách truy vấn và chi phí xử lý.

Một DBMS quan hệ có thể hỗ trợ cột JSON, chỉ mục chuyên biệt và các cấu trúc khác. **Mô hình quan hệ không đồng nghĩa với “chỉ lưu số và chữ trong bảng đơn giản”**.

## 5. Mô hình tài liệu (document model)

Trong mô hình tài liệu, dữ liệu thường được tổ chức thành các **tài liệu** có trường và cấu trúc lồng nhau. JSON là dạng minh họa dễ hiểu; cách DBMS lưu trên đĩa có thể khác định dạng JSON văn bản.

Giả sử màn hình chính của nền tảng cần hiển thị **thông tin khóa học kèm danh sách bài học**. Nếu danh sách bài học đủ nhỏ và phần lớn được đọc, quản lý cùng khóa, một tài liệu có thể biểu diễn một khóa như sau:

```json
{
  "course_id": "KH10",
  "title": "SQL cơ bản",
  "level": "beginner",
  "lessons": [
    {
      "lesson_id": "BH101",
      "title": "Bảng, hàng và cột",
      "position": 1
    },
    {
      "lesson_id": "BH102",
      "title": "Truy vấn SELECT",
      "position": 2
    }
  ]
}
```

Khi truy cập khóa `KH10`, ứng dụng có thể lấy một tài liệu chứa cả dữ liệu cần hiển thị. Các trường có thể thay đổi linh hoạt giữa những loại khóa học, trong giới hạn mà ứng dụng và DBMS chấp nhận.

**Vì sao không nhúng mọi lượt đăng ký vào tài liệu khóa?** Một khóa phổ biến có thể có hàng trăm nghìn học viên, lượt đăng ký tăng liên tục và nhiều người cùng cập nhật tiến độ. Nếu tất cả lượt đăng ký nằm trong một tài liệu, tài liệu có thể quá lớn, cập nhật trở thành điểm tranh chấp và việc tìm tiến độ của một học viên trên nhiều khóa trở nên khó khăn. Vì thế, **đăng ký** có thể được lưu trong một tập tài liệu riêng, tham chiếu đến `student_id` và `course_id`, hoặc được mô hình hóa theo cách khác dựa trên nhu cầu truy vấn.

### Nhúng và tham chiếu là hai quyết định quan trọng

| Cách biểu diễn | Khi có thể phù hợp | Điều cần cân nhắc |
|---|---|---|
| **Nhúng (embed)** danh sách bài học trong khóa | Danh sách có giới hạn hợp lý, thường đọc cùng khóa, cùng vòng đời | Kích thước tài liệu, tần suất và xung đột cập nhật, sử dụng lại bài học |
| **Tham chiếu (reference)** bài học bằng mã | Bài học được dùng ở nhiều khóa, cập nhật độc lập, số lượng lớn | Cần thêm truy vấn hoặc cơ chế ghép dữ liệu, bảo vệ tính hợp lệ của tham chiếu |
| **Nhân bản có chủ đích** một số trường, ví dụ tiêu đề khóa trong bản ghi đăng ký | Truy vấn thường xuyên cần trường đó và chấp nhận quy tắc đồng bộ | Dữ liệu có thể không nhất quán khi tiêu đề thay đổi; phải xác định nguồn chính |

Không có quy tắc “mô hình tài liệu luôn nhúng” hay “NoSQL không có lược đồ”. Nhiều hệ tài liệu hỗ trợ kiểm tra cấu trúc, chỉ mục, truy vấn tổng hợp và giao dịch ở các mức khác nhau. **Khả năng giao dịch, giới hạn kích thước tài liệu và ràng buộc giữa tài liệu phụ thuộc DBMS cụ thể**.

## 6. Mô hình khóa–giá trị (key–value model)

Trong mô hình **khóa–giá trị**, mỗi khóa định danh một giá trị. Thao tác điển hình là lấy, ghi hoặc xóa theo **khóa đã biết**.

Ví dụ ứng dụng giữ trạng thái của một phiên đăng nhập:

```text
Khóa:   session:SESS123
Giá trị: {"student_id":"HV01","role":"student"}
```

Khi ứng dụng nhận mã phiên `SESS123`, hệ thống tra cứu trực tiếp khóa tương ứng. Một số kho khóa–giá trị hỗ trợ đặt thời gian sống (**TTL**) để bản ghi phiên hết hạn tự động.

Mô hình này có thể rất phù hợp khi **mẫu truy cập chính là biết khóa rồi lấy giá trị**. Tuy nhiên, nếu yêu cầu chuyển thành “liệt kê mọi học viên đang học `KH10`”, việc chỉ lưu mỗi học viên dưới một khóa đơn lẻ sẽ không đủ thuận tiện nếu không có thêm chỉ mục, cấu trúc dữ liệu hoặc cơ chế truy vấn phù hợp.

Không nên coi lưu trữ phiên trong bộ nhớ như giải pháp thay thế tự động cho cơ sở dữ liệu đăng ký học lâu dài: yêu cầu **lưu bền, khôi phục, quyền truy cập và tính nhất quán** có thể khác nhau.

## 7. Mô hình đồ thị (graph model)

Trong mô hình đồ thị, trọng tâm là **đỉnh (node/vertex)** mô tả đối tượng và **cạnh (edge)** mô tả quan hệ giữa các đối tượng. Đỉnh và cạnh có thể có thuộc tính.

Giả sử muốn học `KH30` “Tối ưu truy vấn”, học viên cần biết `KH20` “Giao dịch và truy cập đồng thời”; để học `KH20` cần biết `KH10` “SQL cơ bản”. Ta có thể biểu diễn:

```mermaid
flowchart LR
    C30["KH30: Tối ưu truy vấn"] -->|"REQUIRES"| C20["KH20: Giao dịch và truy cập đồng thời"]
    C20 -->|"REQUIRES"| C10["KH10: SQL cơ bản"]
```

Câu hỏi “`KH30` có những khóa tiên quyết **trực tiếp và gián tiếp** nào?” là bài toán **duyệt quan hệ nhiều cấp**. Mô hình đồ thị diễn đạt tự nhiên các quan hệ như tiên quyết, theo dõi, phụ thuộc dịch vụ, tuyến đường hoặc mạng lưới liên kết.

- **Phù hợp:** quan hệ là trọng tâm của sản phẩm; cần duyệt đường đi hoặc khám phá nhiều cấp.
- **Cần cân nhắc:** dạng truy vấn hỗ trợ, khả năng mở rộng, vận hành và tích hợp với các nguồn dữ liệu khác; không phải mọi hệ đồ thị đều có cùng năng lực giao dịch và ràng buộc.
- **Không phải điều kiện bắt buộc:** dữ liệu có quan hệ không đồng nghĩa phải dùng graph DBMS. Với bài toán nhỏ, mô hình quan hệ và truy vấn đệ quy vẫn có thể giải quyết tốt.

## 8. Mô hình cột rộng và những cách tổ chức khác

Các hệ **cột rộng (wide-column/column-family)** thường cho phép tổ chức dữ liệu theo khóa phân vùng và các nhóm cột, hỗ trợ những mẫu truy cập được thiết kế trước, đặc biệt khi cần khối lượng ghi lớn hoặc phân tán trên nhiều nút.

Ví dụ, dữ liệu sự kiện học tập có thể được thiết kế theo **học viên và tháng**, với các bản ghi sắp theo thời điểm:

```text
Partition key: (student_id = HV01, month = 2026-12)

2026-12-10T09:00 | VIEW_LESSON     | BH101
2026-12-10T09:20 | COMPLETE_LESSON | BH101
2026-12-11T08:45 | VIEW_LESSON     | BH102
```

Nếu ứng dụng thường hỏi “Các sự kiện học của học viên `HV01` trong tháng 12”, cách chọn khóa phân vùng này có thể hỗ trợ truy vấn hiệu quả. Nếu lại cần “Tất cả học viên từng xem `BH101` trong mọi tháng”, cấu trúc hiện tại có thể cần thêm bảng truy vấn, chỉ mục hoặc đường tổng hợp riêng.

**Không nhầm hệ cột rộng với cơ sở dữ liệu phân tích lưu theo cột (columnar analytic storage).** Cả hai đều có chữ “cột” nhưng thường dùng cách tổ chức và mục tiêu xử lý khác nhau. Tương tự, cơ sở dữ liệu chuỗi thời gian, tìm kiếm toàn văn và không gian địa lý có những cơ chế tối ưu cho các kiểu dữ liệu/truy vấn đặc thù.

Đây là lý do phải đánh giá **cách sử dụng dữ liệu**, không chỉ nhìn cách bản ghi được hiển thị.

## 9. So sánh các mô hình theo yêu cầu

| Mô hình | Cách tổ chức nổi bật | Mẫu truy cập thường phù hợp | Đánh đổi cần đánh giá |
|---|---|---|---|
| **Quan hệ** | Bảng, hàng, cột, khóa và ràng buộc | Liên kết nhiều thực thể, lọc/tổng hợp linh hoạt, giao dịch nghiệp vụ | Phép nối, thiết kế chỉ mục và thay đổi lược đồ |
| **Tài liệu** | Tài liệu có trường lồng nhau | Đọc/ghi một nhóm dữ liệu thường dùng cùng nhau | Kích thước tài liệu, dữ liệu lặp, tham chiếu và cập nhật liên tài liệu |
| **Khóa–giá trị** | Một khóa ánh xạ tới một giá trị | Lấy và cập nhật theo khóa đã biết | Truy vấn theo thuộc tính khác, tổ chức chỉ mục và độ bền dữ liệu |
| **Đồ thị** | Đỉnh và cạnh biểu diễn quan hệ | Duyệt mạng lưới, đường đi, quan hệ nhiều cấp | Công cụ truy vấn, vận hành và tích hợp với dữ liệu khác |
| **Cột rộng** | Dữ liệu tổ chức theo khóa phân vùng và các cột | Đọc/ghi ở quy mô lớn theo mẫu truy cập đã thiết kế | Thiết kế khóa phân vùng, truy vấn ngoài mẫu, phân phối tải |

Bảng này là **định hướng**, không phải bảng xếp hạng tốc độ. Một truy vấn có nhanh hay không còn phụ thuộc DBMS, chỉ mục, thiết kế lược đồ, kích thước dữ liệu, hạ tầng, phân bố tải và cách triển khai. Nhiều DBMS hỗ trợ hơn một kiểu dữ liệu hoặc cách truy vấn; tên một nhóm mô hình không thể thay thế việc kiểm tra tính năng của sản phẩm cụ thể.

## 10. Chọn mô hình từ nhu cầu nghiệp vụ: quy trình thực hành

Giả sử bạn được giao thiết kế dữ liệu cho một nền tảng đào tạo mới. Một cách tiếp cận thực tế:

### Bước 1. Ghi câu hỏi và thao tác quan trọng

Viết các câu mà hệ thống phải trả lời, ví dụ:

- Học viên `HV01` đang học những khóa nào?
- Ai đã hoàn thành `KH10` trong tuần này?
- Khi học viên đăng ký, có được phép đăng ký trùng không?
- Có thể hiển thị nội dung và danh sách bài của `KH10` trong một thao tác không?
- Những khóa nào cần hoàn thành trước `KH30`?
- Báo cáo số lượt đăng ký theo tháng được tạo thường xuyên đến đâu?

Cũng cần ghi **thao tác ghi**, không chỉ truy vấn đọc: tạo tài khoản, đăng ký, đổi tiến độ, hoàn thành khóa, chỉnh sửa bài học.

### Bước 2. Nhận diện đối tượng, quan hệ và vòng đời

Lập danh sách thực thể, thuộc tính, định danh và điều kiện hợp lệ. Xác định các mối quan hệ **một–một**, **một–nhiều**, **nhiều–nhiều** và các trường hợp ngoại lệ. Chú ý đối tượng nào thay đổi độc lập, đối tượng nào luôn được tạo hoặc xóa cùng nhau.

Chẳng hạn, học viên có thể học nhiều khóa và mỗi khóa có nhiều học viên: quan hệ nhiều–nhiều này được biểu diễn bằng `enrollments` trong mô hình quan hệ. Các bài học có thể thuộc một khóa hoặc được sử dụng lại ở nhiều khóa; câu trả lời ảnh hưởng đến cách mô hình hóa.

### Bước 3. Ưu tiên toàn vẹn và tính nhất quán

Đặt câu hỏi: điều gì phải xảy ra **cùng nhau**?

- Không tạo đăng ký tham chiếu đến học viên không tồn tại.
- Không có hai đăng ký đang được coi là cùng một bản ghi nghiệp vụ.
- Nếu hệ thống ghi một lần thanh toán và kích hoạt khóa học, cần xác định điều kiện thành công và cách xử lý khi một bước thất bại.
- Nếu hai thiết bị cùng cập nhật tiến độ, cần quy tắc chống ghi đè sai, tính lại tiến độ hoặc xử lý xung đột.

Từ đó xác định yêu cầu **ràng buộc**, **giao dịch**, **truy cập đồng thời** và mô hình nhất quán. Không phải mọi DBMS đều cung cấp cùng mức bảo đảm, nhất là khi dữ liệu trải qua nhiều thực thể hoặc nút.

### Bước 4. Ước lượng cách dữ liệu lớn lên

Phân biệt các tập dữ liệu có bản chất khác nhau:

- Danh mục khóa học có thể tương đối nhỏ và cập nhật ít.
- Lượt đăng ký tăng đều theo số người dùng.
- Sự kiện xem bài có thể tăng nhanh hơn nhiều.
- Các mối quan hệ tiên quyết có thể khá nhỏ, nhưng cần truy vấn nhiều cấp.
- Phiên đăng nhập thường có thời gian sống ngắn.

Việc đưa cả triệu sự kiện học vào một tài liệu khóa học hoặc một bản ghi đơn lẻ dễ tạo điểm nghẽn. Một mô hình hợp lý cần xét **kích thước từng đơn vị dữ liệu**, tần suất cập nhật và giới hạn phân vùng, thay vì chỉ tổng dung lượng toàn hệ thống.

### Bước 5. Đề xuất một mô hình khả thi cho từng nhóm yêu cầu

Một lựa chọn ban đầu *có thể* là:

| Nhóm dữ liệu | Đề xuất khởi đầu | Lý do |
|---|---|---|
| Học viên, khóa học, đăng ký và kết quả | Quan hệ | Mối quan hệ và ràng buộc rõ, cần truy vấn và cập nhật nhất quán |
| Nội dung khóa có cấu trúc lồng nhau | Bảng liên quan hoặc tài liệu | Cần cân nhắc việc đọc cùng nhau và khả năng sử dụng lại bài học |
| Phiên đăng nhập ngắn hạn | Khóa–giá trị với TTL, nếu đáp ứng yêu cầu bảo mật/độ bền | Truy cập theo mã phiên |
| Quan hệ tiên quyết phức tạp | Ban đầu thử bảng quan hệ; cân nhắc mô hình đồ thị khi truy vấn sâu trở thành trọng tâm | Tránh tăng số loại hệ thống khi chưa có nhu cầu rõ |
| Sự kiện học và báo cáo lịch sử | Lưu sự kiện theo cách phù hợp rồi tổng hợp sang hệ phân tích khi cần | Khối lượng và kiểu truy vấn khác với giao dịch đăng ký |

Đây là **phương án minh họa**, không phải yêu cầu mỗi nhóm phải có một DBMS riêng. Bắt đầu với một DBMS đáp ứng phần lớn nhu cầu có thể giảm chi phí kết nối, vận hành, sao lưu, phân quyền và đồng bộ dữ liệu. Chỉ thêm công nghệ khác khi lợi ích đã được kiểm chứng.

### Bước 6. Thử với tình huống thật và tình huống xấu

Thử mẫu dữ liệu đủ thể hiện các trường hợp đặc biệt: học viên trùng tên, đổi tên khóa, khóa có nhiều bài, hai thiết bị cập nhật đồng thời, đăng ký lại, hủy rồi khôi phục, bài dùng ở nhiều khóa. Chạy những truy vấn quan trọng, kiểm tra kết quả, thời gian phản hồi và hành vi lỗi.

Chẳng hạn, nếu mô hình dùng khóa chính `(student_id, course_id)` nhưng nghiệp vụ muốn lưu **hai lần học riêng biệt**, bài kiểm thử “học viên đăng ký lại một khóa đã hoàn thành” sẽ bộc lộ sự không phù hợp. Đây là lỗi giả định mô hình, không thể sửa hoàn toàn chỉ bằng tối ưu truy vấn.

### Bước 7. Đánh giá vận hành và thay đổi về sau

Kiểm tra khả năng sao lưu/khôi phục, giám sát, quyền truy cập, kết nối từ ứng dụng, kỹ năng đội ngũ, hỗ trợ công cụ di chuyển lược đồ và chi phí hạ tầng. Xác định cách đổi cấu trúc dữ liệu khi yêu cầu thay đổi mà vẫn duy trì giao diện ứng dụng.

**Chọn mô hình là quyết định thiết kế có thể được điều chỉnh**, nhưng thay đổi sau khi có dữ liệu thật thường tốn công: cần di chuyển và đối soát dữ liệu, giữ tương thích với các chức năng hiện tại và kiểm soát rủi ro vận hành.

## 11. Mô hình dữ liệu liên quan thế nào đến chuẩn hóa, SQL, chỉ mục và kho dữ liệu?

### Chuẩn hóa và tránh bất nhất

Với mô hình quan hệ, **chuẩn hóa** hướng đến cách phân chia dữ liệu theo phụ thuộc hợp lý để giảm lặp không cần thiết và các bất thường khi thêm, sửa hoặc xóa. Ví dụ, giữ tên học viên ở bảng `students` thay vì sao chép vào mọi lượt đăng ký thường giúp việc đổi tên nhất quán hơn.

Đôi khi **phi chuẩn hóa có chủ đích** cũng hữu ích để tăng tốc những truy vấn phổ biến. Đổi lại, cần chiến lược cập nhật dữ liệu sao chép, xác định nguồn dữ liệu chính và kiểm thử tính nhất quán.

### SQL, khóa và ràng buộc

SQL cho phép định nghĩa bảng, khóa, ràng buộc và thực hiện truy vấn trong nhiều hệ quản trị quan hệ. Các khóa giúp xác định và liên kết thực thể; ràng buộc giúp phát hiện một số trạng thái không hợp lệ ngay tại cơ sở dữ liệu. Tuy vậy, DBMS không thể tự biết mọi quy tắc nghiệp vụ nếu chúng chưa được mô hình hóa hoặc thực thi.

### Giao dịch và đồng thời

Mô hình tác động đến **phạm vi cập nhật**. Nếu một thao tác cần sửa nhiều bảng hoặc nhiều tài liệu, phải kiểm tra cơ chế giao dịch của DBMS có hỗ trợ tính nhất quán cần thiết không. Nếu cùng lúc nhiều người ghi tiến độ, phải xác định cách phát hiện hoặc ngăn mất cập nhật. Những vấn đề này có liên hệ với mô hình nhưng còn phụ thuộc tính năng, cấu hình và mã ứng dụng.

### Chỉ mục và phân vùng

**Chỉ mục** hỗ trợ truy vấn theo các trường hoặc khóa cụ thể; **phân vùng** giúp tổ chức dữ liệu phù hợp với quy mô và mẫu truy cập. Đây thường là quyết định ở mức triển khai/vật lý, được đưa ra sau khi xác định **cần truy vấn điều gì**. Chọn sai cấu trúc hoặc khóa phân vùng có thể làm truy vấn ngoài dự kiến tốn kém, dù bản ghi nhìn bề ngoài có vẻ hợp lý.

### Dữ liệu vận hành và kho dữ liệu

Một mô hình phục vụ ghi nhận đăng ký mỗi giây có thể khác mô hình phục vụ báo cáo tỷ lệ hoàn thành qua nhiều năm. Trong kho dữ liệu, có thể dùng **bảng sự kiện (fact)** như lượt đăng ký hoặc hoạt động học, kết hợp **bảng chiều (dimension)** như khóa học, học viên và thời gian.

Ví dụ báo cáo “Số lượt đăng ký theo tháng và nhóm khóa học” cần xác định rõ: một “lượt” là sự kiện đăng ký mới hay số người học duy nhất? Nếu học viên đăng ký lại, có đếm hai lần không? **Mô hình tốt phải thể hiện đúng ý nghĩa của chỉ số**; chỉ chọn cách lưu nhanh không đủ bảo đảm số liệu phân tích đúng.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Mô hình dữ liệu chính là DBMS.” | Mô hình là cách tổ chức và hiểu dữ liệu; DBMS là phần mềm hiện thực hóa và quản lý dữ liệu. |
| “Mô hình dữ liệu chỉ là vẽ sơ đồ bảng.” | Sơ đồ là một hình thức thể hiện. Mô hình còn gồm quy tắc định danh, quan hệ, ràng buộc và thao tác cần hỗ trợ. |
| “SQL chỉ dùng cho dữ liệu phức tạp; NoSQL luôn nhanh hơn.” | Hiệu năng phụ thuộc truy vấn, thiết kế, chỉ mục, cấu hình và tải. Không thể kết luận từ tên nhóm. |
| “NoSQL nghĩa là không có cấu trúc hay lược đồ.” | Dữ liệu vẫn có cấu trúc và những kỳ vọng về trường, kiểu, ngữ nghĩa; chúng có thể được kiểm soát ở DBMS, ứng dụng hoặc cả hai. |
| “JSON thì bắt buộc dùng cơ sở dữ liệu tài liệu.” | JSON là cách biểu diễn/trao đổi; nhiều DBMS và ứng dụng xử lý JSON. |
| “Dữ liệu có nhiều quan hệ thì chắc chắn phải dùng đồ thị.” | Hệ quan hệ cũng mô hình hóa quan hệ và có thể duyệt đệ quy; lựa chọn dựa trên mẫu truy vấn thực tế. |
| “Mô hình chọn một lần rồi không cần thay đổi.” | Nhu cầu, khối lượng và quy tắc nghiệp vụ thay đổi; cần chiến lược chuyển đổi, tương thích và kiểm thử. |
| “Có thể tối ưu mọi vấn đề bằng chỉ mục.” | Chỉ mục không sửa được quan hệ nghiệp vụ sai, mô hình quá nhiều dữ liệu trong một bản ghi hay định nghĩa chỉ số sai. |

## 13. Tự kiểm tra

**Câu 1.** Trong hệ thống học trực tuyến, đâu là mô hình dữ liệu, đâu là lược đồ, đâu là dữ liệu cụ thể: (a) “Mỗi học viên có thể đăng ký nhiều khóa”; (b) bảng `enrollments(student_id, course_id, status)`; (c) `HV01` đã đăng ký `KH10`?

**Câu 2.** Nếu hai học viên trùng tên, vì sao không nên dùng `full_name` làm khóa chính? Nên dùng gì?

**Câu 3.** Hệ thống cần lưu các phiên ngắn hạn và chỉ lấy theo mã phiên. Mô hình nào có thể phù hợp? Cần kiểm tra thêm yêu cầu gì?

**Câu 4.** Một khóa học có 300.000 học viên, mỗi học viên thường xuyên cập nhật tiến độ. Nêu hai rủi ro khi đặt toàn bộ lượt đăng ký trong một tài liệu khóa học.

**Câu 5.** Tại sao hai yêu cầu “Tìm một phiên theo khóa” và “Tìm mọi khóa tiên quyết nhiều cấp” có thể dẫn tới hai cách biểu diễn khác nhau?

**Câu 6.** Sau một năm, nền tảng muốn lưu nhiều lần đăng ký của cùng một học viên với cùng một khóa. Điều gì phải xem xét lại trong thiết kế bảng `enrollments` ở phần 4?

**Câu 7.** Một báo cáo hỏi “Số người học mới mỗi tháng” nhưng cơ sở dữ liệu chỉ lưu sự kiện đăng ký khóa. Có thể lấy ngay số dòng đăng ký làm số người học mới không? Vì sao?

### Đáp án gợi ý

1. (a) là **quy tắc trong mô hình khái niệm**; (b) là **lược đồ logic cụ thể**; (c) là **dữ liệu hiện có**.
2. Họ tên không bảo đảm duy nhất và có thể thay đổi. Dùng một mã định danh ổn định như `student_id`, kết hợp ràng buộc phù hợp.
3. **Khóa–giá trị** có thể phù hợp; kiểm tra TTL, bảo mật, độ bền, khả năng khôi phục, số phiên đồng thời và nhu cầu truy vấn ngoài khóa.
4. Tài liệu có thể quá lớn hoặc chạm giới hạn DBMS; nhiều cập nhật cùng một tài liệu tạo tranh chấp, tăng chi phí ghi và đồng bộ.
5. Truy cập một đối tượng theo khóa khác với duyệt chuỗi quan hệ nhiều cấp. Mỗi mô hình có những khả năng và đánh đổi khác nhau cho hai mẫu truy vấn này.
6. Khóa chính ghép `(student_id, course_id)` đang cấm lặp cặp đó. Cần mô hình hóa **mỗi lần đăng ký** bằng định danh riêng, thời gian/lần học và ràng buộc để phân biệt các lần hợp lệ.
7. **Không.** Một người có thể đăng ký nhiều khóa trong tháng hoặc đã học từ trước. Cần định nghĩa “người học mới”, xác định sự kiện đầu tiên phù hợp, đếm người duy nhất và làm rõ khoảng thời gian.

## Ghi nhớ

- **Mô hình dữ liệu** mô tả thực thể, thuộc tính, mối quan hệ, ràng buộc và cách dữ liệu được thao tác; **lược đồ** là thiết kế cụ thể theo mô hình.
- Phân biệt **mức khái niệm**, **mức logic** và **mức vật lý** giúp thiết kế đúng nghiệp vụ trước khi tối ưu lưu trữ.
- Quan hệ, tài liệu, khóa–giá trị, đồ thị và cột rộng có các lợi thế khác nhau; **không có mô hình tốt nhất cho mọi bài toán**.
- Hãy bắt đầu bằng **câu hỏi cần trả lời**, **thao tác cập nhật**, **quy tắc toàn vẹn**, **mẫu truy cập** và **tốc độ tăng dữ liệu** trước khi chọn mô hình hay DBMS.
- Mô hình phù hợp giúp dữ liệu đáng tin cậy, truy vấn có ý nghĩa và việc mở rộng, kết nối, vận hành hệ thống dễ kiểm soát hơn.
