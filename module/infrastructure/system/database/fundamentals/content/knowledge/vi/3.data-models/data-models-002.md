# Mô hình phân cấp, mô hình mạng và mô hình hướng đối tượng: tổng quan

Khi xây dựng cơ sở dữ liệu, câu hỏi đầu tiên không phải là “dùng câu lệnh SQL nào?” mà là **dữ liệu được biểu diễn thành những đơn vị gì, các đơn vị liên hệ với nhau ra sao và chương trình tìm đến dữ liệu bằng cách nào?** Các câu hỏi đó thuộc phạm vi **mô hình dữ liệu (data model)**.

Ngoài mô hình quan hệ quen thuộc với bảng, hàng, cột và khóa, lịch sử hệ quản trị cơ sở dữ liệu (DBMS) còn có **mô hình phân cấp (hierarchical)**, **mô hình mạng (network)** và **mô hình hướng đối tượng (object-oriented)**. Ba mô hình này giúp thấy rõ những cách tiếp cận khác nhau để giải quyết cùng một nhu cầu: lưu trữ, tổ chức, tìm kiếm và cập nhật dữ liệu có liên hệ.

Sau bài học, bạn có thể:

- Nhận diện cấu trúc đặc trưng của mô hình phân cấp, mạng và hướng đối tượng.
- Biểu diễn cùng một bài toán bằng cây, mạng các bản ghi và các đối tượng có quan hệ tham chiếu.
- Giải thích vì sao quan hệ một-nhiều và nhiều-nhiều ảnh hưởng đến cách lựa chọn mô hình.
- So sánh cách điều hướng, cập nhật, bảo đảm toàn vẹn và mở rộng ứng dụng của ba mô hình.
- Phân biệt mô hình mạng truyền thống với cơ sở dữ liệu đồ thị, và cơ sở dữ liệu hướng đối tượng với thư viện ORM.

## 1. Tình huống xuyên suốt: hệ thống quản lý đào tạo

Giả sử một trường đại học quản lý **khoa**, **học phần**, **lớp học phần** được mở theo học kỳ, **sinh viên** và **lượt đăng ký học**.

- Mỗi học phần thuộc một khoa chịu trách nhiệm.
- Một học phần có thể có nhiều lớp học phần ở những kỳ khác nhau.
- Một sinh viên có thể đăng ký nhiều lớp học phần; một lớp có nhiều sinh viên.
- Mỗi lượt đăng ký có ngày đăng ký, trạng thái và điểm (nếu đã hoàn tất).

Điểm khó nằm ở quan hệ **nhiều-nhiều** giữa sinh viên và lớp học phần, đồng thời cần quản lý trạng thái riêng cho từng lượt đăng ký. Ta sẽ dùng chính bài toán này để nhìn ra ưu và nhược điểm của từng mô hình.

Trước hết, cần phân biệt ba khái niệm:

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Thực thể / đối tượng nghiệp vụ** | Điều cần mô tả trong hệ thống | Sinh viên, học phần, lớp học phần. |
| **Quan hệ** | Mối liên hệ giữa các thực thể | Sinh viên đăng ký lớp học phần. |
| **Bản ghi / thể hiện** | Một trường hợp cụ thể được lưu | Sinh viên `SV001`, lớp `CSDL-01` học kỳ 1. |

**Mô hình dữ liệu** quy định cách biểu diễn và liên kết những đơn vị này. Nó khác với **lược đồ (schema)**: mô hình là cách tiếp cận chung, còn lược đồ là thiết kế cụ thể áp dụng cho một hệ thống. Bài này tập trung vào mô hình tổ chức dữ liệu ở mức logic; cách dữ liệu thật được đặt trên trang đĩa hoặc trong bộ nhớ phụ thuộc vào DBMS.

## 2. Mô hình phân cấp (hierarchical data model)

### 2.1. Cấu trúc cây: từ cha đến con

Mô hình phân cấp tổ chức các bản ghi thành **cây (tree)**. Một bản ghi ở cấp cao hơn đóng vai trò **cha (parent)**; bản ghi ở cấp thấp hơn là **con (child)**. Trong dạng phân cấp cổ điển, **mỗi bản ghi con có đúng một bản ghi cha**; bản ghi gốc (root) không có cha. Một cha có thể có nhiều con, nên mô hình thể hiện tự nhiên quan hệ **một-nhiều (1:N)**.

Ví dụ, xét nhánh thông tin khoa và học phần:

```mermaid
flowchart TD
    R["Trường đại học"] --> F1["Khoa Công nghệ thông tin"]
    R --> F2["Khoa Kinh tế"]
    F1 --> C1["Học phần Cơ sở dữ liệu"]
    F1 --> C2["Học phần Cấu trúc dữ liệu"]
    F2 --> C3["Học phần Kinh tế vi mô"]
    C1 --> S1["Lớp CSDL-01"]
    C1 --> S2["Lớp CSDL-02"]
    C2 --> S3["Lớp CTDL-01"]
```

Để tìm lớp `CSDL-02`, chương trình có thể đi theo đường dẫn **Trường → Khoa Công nghệ thông tin → Học phần Cơ sở dữ liệu → Lớp CSDL-02**. Cách tìm dữ liệu bằng việc đi từ bản ghi đã biết theo các liên kết gọi là **truy cập điều hướng (navigational access)**.

Mô hình phân cấp xuất hiện từ những hệ DBMS đầu tiên; **IBM IMS** là một ví dụ nổi tiếng. Một số hệ thống nghiệp vụ lâu đời vẫn sử dụng những nền tảng như vậy. Việc sử dụng cấu trúc cây cũng rất phổ biến trong hệ thống hiện đại, nhưng **một cấu trúc cây trong ứng dụng không đồng nghĩa ứng dụng đang dùng DBMS phân cấp cổ điển**.

### 2.2. Khi dữ liệu thực sự có một đường đi tự nhiên

Mô hình phân cấp dễ hình dung với dữ liệu có quan hệ cha–con rõ ràng, chẳng hạn:

- Danh mục tổ chức: công ty → phòng ban → nhóm.
- Cấu trúc nội dung: khóa học → chương → bài học, nếu mỗi bài chỉ thuộc một chương.
- Danh mục sản phẩm: ngành hàng → nhóm hàng → loại hàng, khi mỗi mục chỉ có một cha.

Với những thao tác thường xuyên đi từ cha xuống con, đường truy cập cố định có thể rất thuận tiện. Nhờ đó, người phát triển hiểu rõ lộ trình lấy dữ liệu. Tuy nhiên, ưu điểm này phụ thuộc vào việc cấu trúc thực tế có phù hợp với cây và các truy vấn có chủ yếu đi theo đường đó hay không.

### 2.3. Hạn chế khi xuất hiện nhiều cha hoặc liên kết chéo

Trong bài toán quản lý đào tạo, **sinh viên `SV001` đăng ký cả `CSDL-01` và `CTDL-01`**. Nếu đặt sinh viên trực tiếp làm con của lớp học phần, cùng một sinh viên sẽ cần xuất hiện dưới hai nhánh:

```text
Trường
├── Khoa CNTT
│   ├── Học phần Cơ sở dữ liệu
│   │   └── Lớp CSDL-01
│   │       └── Sinh viên SV001
│   └── Học phần Cấu trúc dữ liệu
│       └── Lớp CTDL-01
│           └── Sinh viên SV001  (lặp lại)
```

Nếu hai vị trí chứa **hai bản sao độc lập** của tên, email và tình trạng sinh viên, thay đổi email ở một nơi nhưng quên nơi kia sẽ gây **bất nhất dữ liệu**. Hệ thống có thể tránh lặp thông tin bằng cơ chế tham chiếu hoặc tổ chức dữ liệu bổ sung, nhưng khi đó cách điều hướng và quản lý liên kết cũng phức tạp hơn.

Khó khăn khác là **thay đổi cấu trúc cây**. Khi một học phần được chuyển sang khoa khác, cách tổ chức dữ liệu và đường truy cập có thể phải đổi. Một truy vấn như “liệt kê tất cả lớp mà `SV001` đang học” có thể phải đi qua nhiều nhánh, nếu dữ liệu được tổ chức chủ yếu theo khoa và học phần.

> Quy tắc quan trọng: mô hình phân cấp thuận lợi khi mỗi bản ghi có **một cha tự nhiên** và ứng dụng chủ yếu đi **từ trên xuống**. Nó kém thuận tiện khi nhiều đối tượng cần liên hệ chéo hoặc khi đường truy cập thường xuyên thay đổi.

## 3. Mô hình mạng (network data model)

### 3.1. Từ cây sang mạng liên kết các bản ghi

Mô hình mạng truyền thống phát triển để mô tả những quan hệ phức tạp hơn cây. Dữ liệu vẫn có thể được tổ chức thành **bản ghi (record)**, nhưng các bản ghi tham gia **nhiều liên kết**. Một bản ghi có thể được tiếp cận từ nhiều nhánh quan hệ khác nhau thay vì bắt buộc chỉ có một cha trong toàn hệ thống.

Một cách biểu diễn kinh điển là mô hình theo đề xuất **CODASYL/DBTG**, sử dụng các **kiểu bản ghi** và **kiểu tập hợp (set type)**. Đối với mỗi tập hợp theo cách này, có một bản ghi **chủ (owner)** liên kết đến nhiều bản ghi **thành viên (member)**; thành viên có thể tham gia những tập hợp khác. Vì vậy, dữ liệu có thể hình thành một mạng các đường truy cập.

Để biểu diễn quan hệ sinh viên đăng ký lớp học phần, ta tạo thêm bản ghi **Đăng ký học (Enrollment)** với thuộc tính như thời điểm đăng ký và điểm. Mỗi lượt đăng ký liên hệ tới **một sinh viên** và **một lớp học phần** qua hai loại liên kết chủ–thành viên:

```mermaid
flowchart LR
    ST1["Sinh viên SV001"] -->|"đăng ký"| E1["Lượt đăng ký DK001"]
    ST1 -->|"đăng ký"| E2["Lượt đăng ký DK002"]
    ST2["Sinh viên SV002"] -->|"đăng ký"| E3["Lượt đăng ký DK003"]
    CL1["Lớp CSDL-01"] -->|"có lượt đăng ký"| E1
    CL1 -->|"có lượt đăng ký"| E3
    CL2["Lớp CTDL-01"] -->|"có lượt đăng ký"| E2
```

Trong sơ đồ, `DK001` được liên kết từ cả `SV001` và `CSDL-01` qua **hai loại quan hệ khác nhau**. Đây là sơ đồ khái niệm để dễ hiểu; cú pháp định nghĩa tập hợp, con trỏ và quy tắc thành viên cụ thể tùy hệ quản trị mạng. Quan hệ **nhiều-nhiều (N:M)** giữa sinh viên và lớp được diễn đạt thông qua nhiều bản ghi đăng ký, mỗi bản ghi đại diện cho một lần liên kết có dữ liệu riêng.

### 3.2. Đọc và cập nhật theo đường liên kết

Trong hệ quản trị mạng truyền thống, chương trình có thể đi từ bản ghi đang biết sang chủ hoặc thành viên trong một quan hệ. Ví dụ để lấy danh sách lớp của `SV001`:

1. Định vị bản ghi sinh viên `SV001`.
2. Đi qua các lượt đăng ký thuộc sinh viên đó.
3. Từ từng lượt đăng ký, lần theo liên kết tới lớp học phần liên quan.
4. Đọc tên lớp, lịch học, trạng thái đăng ký hoặc các thuộc tính cần thiết.

```text
SV001
  ├── DK001 ──> CSDL-01
  └── DK002 ──> CTDL-01
```

Đây là **thuật toán điều hướng khái niệm**, không phải cú pháp truy vấn chuẩn dùng chung cho mọi DBMS mạng. Các hệ thống CODASYL truyền thống có các lệnh thao tác bản ghi và trạng thái con trỏ riêng. Trong khi đó, DBMS quan hệ hiện đại có thể diễn đạt yêu cầu tương tự bằng một truy vấn `JOIN` dựa trên điều kiện kết hợp, thay vì chương trình phải tự chỉ rõ từng bước lần theo liên kết.

Khi sinh viên đăng ký thêm lớp, hệ thống phải tạo một lượt đăng ký mới và thiết lập đầy đủ các liên kết tới sinh viên, lớp. Nếu cập nhật thiếu một liên kết hoặc vi phạm điều kiện thành viên, mạng dữ liệu có thể mất tính đúng đắn. **Mô hình mạng giải quyết được việc biểu diễn quan hệ nhiều chiều, nhưng làm tăng nhu cầu quản lý liên kết và thứ tự thao tác.**

### 3.3. Điểm mạnh và giới hạn

| Điểm mạnh | Đánh đổi cần cân nhắc |
|---|---|
| Biểu diễn được nhiều kiểu liên hệ giữa bản ghi. | Cần thiết kế và bảo trì các quan hệ, đường điều hướng. |
| Hiệu quả với các thao tác đã biết trước đường đi giữa các bản ghi. | Truy vấn mới có thể yêu cầu thay đổi logic duyệt mạng trong chương trình. |
| Có thể truy cập bản ghi qua nhiều ngữ cảnh liên kết. | Phụ thuộc hơn vào cấu trúc truy cập và cách DBMS lưu, quản lý liên kết. |
| Phù hợp với một số hệ thống nghiệp vụ đã thiết kế ổn định từ lâu. | Chi phí thay đổi lược đồ, chuyển đổi và bảo trì kỹ năng chuyên biệt có thể cao. |

**Lưu ý về tên gọi:** “mô hình mạng” ở đây là **network data model** trong lịch sử DBMS. Nó **không** có nghĩa là hệ cơ sở dữ liệu chạy qua mạng máy tính, cũng **không đồng nhất** với **graph database** hiện đại. Graph database có thể lưu đỉnh, cạnh và thuộc tính, hỗ trợ những kiểu truy vấn duyệt đồ thị riêng; dù cùng biểu diễn quan hệ đa chiều, cách xây dựng mô hình, ngôn ngữ truy vấn và triển khai không nhất thiết giống CODASYL.

## 4. Mô hình hướng đối tượng (object-oriented data model)

### 4.1. Dữ liệu dưới dạng đối tượng có định danh

Trong lập trình hướng đối tượng, chúng ta thường làm việc với **lớp (class)** và **đối tượng (object)**. Mô hình dữ liệu hướng đối tượng sử dụng cách nhìn tương tự: một đối tượng có **trạng thái** (thuộc tính), **định danh** và có thể được mô tả cùng **hành vi/phương thức**. Những đối tượng này có thể liên kết với nhau bằng **tham chiếu đối tượng**.

Một **hệ quản trị cơ sở dữ liệu hướng đối tượng (OODBMS)** được thiết kế để lưu và truy xuất các đối tượng bền vững qua nhiều lần chạy chương trình, thường với khả năng giữ quan hệ tham chiếu giữa chúng. Một số đặc điểm tiêu biểu của mô hình là:

- **Định danh đối tượng (object identity/OID):** hai đối tượng khác nhau vẫn là hai đối tượng riêng, ngay cả khi chúng có các giá trị thuộc tính giống nhau. OID không nên bị nhầm với tên hiển thị hoặc mã nghiệp vụ có thể thay đổi.
- **Đóng gói (encapsulation):** đối tượng biểu diễn dữ liệu cùng các thao tác có ý nghĩa; cách DBMS lưu hoặc thực thi phương thức phụ thuộc sản phẩm, không phải OODBMS nào cũng chạy phương thức trong DBMS.
- **Kế thừa (inheritance):** có thể biểu diễn mối quan hệ lớp cha–lớp con và tái sử dụng thuộc tính/hành vi trong những hệ hỗ trợ tính năng này.
- **Tham chiếu và cấu trúc lồng nhau:** một đối tượng có thể tham chiếu hoặc chứa đối tượng khác, giúp biểu diễn cấu trúc nghiệp vụ phức tạp.
- **Tính bền vững (persistence):** trạng thái của đối tượng tồn tại vượt quá vòng đời của tiến trình ứng dụng, khi được lưu/ghi nhận đúng cách.

### 4.2. Ví dụ: lớp và đối tượng trong hệ thống đào tạo

```mermaid
classDiagram
    class Student {
        +studentCode: String
        +fullName: String
    }
    class Course {
        +courseCode: String
        +title: String
    }
    class Section {
        +sectionCode: String
        +semester: String
        +capacity: Integer
        +isFull(): Boolean
    }
    class Enrollment {
        +enrolledAt: DateTime
        +status: String
        +grade: Decimal
    }
    Course "1" --> "0..*" Section : opens
    Student "1" --> "0..*" Enrollment : has
    Section "1" --> "0..*" Enrollment : receives
```

Sơ đồ cho thấy một đối tượng `Enrollment` giữ tham chiếu đến `Student` và `Section`. Ta có thể hình dung một cách dùng ở mức mã giả như sau:

```text
student = database.findStudentByCode("SV001")
for enrollment in student.enrollments:
    print(enrollment.section.sectionCode, enrollment.status)
```

**Đây là mã giả minh họa cách truy cập theo đối tượng**, không phải API chuẩn hoặc cú pháp dùng chung cho mọi OODBMS. Tùy sản phẩm, truy vấn có thể dùng ngôn ngữ truy vấn đối tượng, API riêng hoặc hình thức khác. Khi một đối tượng được thay đổi, ứng dụng vẫn phải thực hiện thao tác lưu và giao dịch đúng quy định của hệ quản trị.

### 4.3. Ví dụ về kế thừa, hành vi và quy tắc nghiệp vụ

Giả sử hệ thống có hai nhóm người sử dụng là `Student` và `Lecturer`. Ta có thể mô hình hóa chúng cùng kế thừa từ một lớp `Person`, còn `Student` có chức năng xem các lượt đăng ký và `Lecturer` có chức năng quản lý lớp được phân công. Việc này có thể giúp biểu diễn nghiệp vụ gắn với cấu trúc lớp của phần mềm.

```mermaid
classDiagram
    class Person {
        +id: String
        +fullName: String
    }
    class Student {
        +studentCode: String
        +listEnrollments()
    }
    class Lecturer {
        +employeeCode: String
        +listAssignedSections()
    }
    Person <|-- Student
    Person <|-- Lecturer
```

Tuy vậy, **định nghĩa phương thức `isFull()` không tự động ngăn hai lượt đăng ký đồng thời vượt số chỗ**. Nếu ứng dụng đọc `capacity = 30`, thấy mới có 29 người, rồi hai yêu cầu cùng thêm lượt đăng ký, quy tắc có thể bị vi phạm nếu thiếu cơ chế giao dịch và kiểm soát đồng thời. Mô hình hướng đối tượng tổ chức dữ liệu và hành vi; tính nhất quán khi ghi vẫn đòi hỏi DBMS và mã ứng dụng có cơ chế phù hợp.

### 4.4. Điểm mạnh và giới hạn

**Điểm mạnh:**

- Gần với cách ứng dụng hướng đối tượng biểu diễn các thực thể nghiệp vụ.
- Biểu diễn thuận tiện cấu trúc đối tượng phức tạp, tham chiếu và kế thừa nếu DBMS hỗ trợ.
- Có thể giảm một số công việc chuyển đổi giữa đối tượng trong chương trình và cấu trúc lưu trữ.

**Giới hạn:**

- Không có một ngôn ngữ truy vấn hay cơ chế tương tác hoàn toàn thống nhất cho mọi OODBMS; kỹ năng và công cụ phụ thuộc sản phẩm.
- Truy vấn tổng hợp theo nhiều kiểu kết hợp bất kỳ, báo cáo và tích hợp dữ liệu có thể khó thuận tiện hơn so với hệ quan hệ hoặc kho phân tích, tùy hệ thống cụ thể.
- Đánh giá thay đổi lớp, cấu trúc đối tượng, phiên bản và cách dữ liệu tồn tại lâu dài cần được lập kế hoạch cẩn thận.
- Các đặc tính như giao dịch, chỉ mục, phân quyền, sao lưu và khả năng mở rộng cần được kiểm tra **ở sản phẩm DBMS thực tế**, không suy ra chỉ từ tên mô hình.

### 4.5. Phân biệt OODBMS, ORM và DBMS quan hệ–đối tượng

Ba khái niệm này dễ bị nhầm:

| Khái niệm | Dữ liệu được lưu ở đâu? | Điểm phân biệt |
|---|---|---|
| **OODBMS** | Hệ quản trị có mô hình lưu và quản lý các đối tượng bền vững. | Tham chiếu, định danh và cấu trúc đối tượng là một phần của mô hình quản lý dữ liệu. |
| **ORM (Object–Relational Mapping)** | Thông thường trong **DBMS quan hệ** với bảng và khóa. | Thư viện ánh xạ đối tượng/lớp trong chương trình sang hàng, bảng; ORM không tự biến DBMS quan hệ thành OODBMS. |
| **DBMS quan hệ–đối tượng (object–relational)** | Nền tảng quan hệ được mở rộng với một số kiểu dữ liệu hoặc tính năng đối tượng. | Kết hợp đặc điểm quan hệ với các mở rộng kiểu/phức hợp tùy hệ, không đồng nghĩa với OODBMS thuần túy. |

Ví dụ, lập trình viên tạo lớp `Student` trong Java, dùng ORM ánh xạ sang bảng `students` của PostgreSQL thì ứng dụng **có mã hướng đối tượng nhưng cơ sở dữ liệu vẫn dựa trên mô hình quan hệ**. Tương tự, lưu JSON chứa dữ liệu sinh viên trong cơ sở dữ liệu tài liệu không tự động tạo ra OODBMS với OID và ngữ nghĩa đối tượng như đã mô tả.

## 5. Đặt ba mô hình cạnh nhau

### 5.1. Cùng biểu diễn bài toán “sinh viên đăng ký nhiều lớp”

| Góc nhìn | Phân cấp | Mạng truyền thống | Hướng đối tượng |
|---|---|---|---|
| **Đơn vị dữ liệu nổi bật** | Bản ghi trong cây cha–con. | Bản ghi và các liên kết/tập hợp chủ–thành viên. | Đối tượng có định danh, thuộc tính và tham chiếu. |
| **Cách thể hiện quan hệ** | Đường cha–con; mỗi con có một cha trong cây cổ điển. | Một bản ghi có thể tham gia nhiều loại liên kết, tạo mạng. | Liên kết hoặc tập hợp các tham chiếu giữa đối tượng. |
| **Quan hệ nhiều-nhiều** | Không tự nhiên; thường cần tổ chức lại, tham chiếu hoặc lặp dữ liệu. | Có thể biểu diễn thông qua các bản ghi liên kết và nhiều quan hệ chủ–thành viên. | Có thể mô hình hóa bằng tập hợp tham chiếu hoặc đối tượng `Enrollment` lưu thuộc tính của quan hệ. |
| **Truy cập dữ liệu** | Thường đi theo đường từ gốc/cha xuống con. | Thường duyệt theo các đường liên kết đã định nghĩa. | Thông qua tham chiếu đối tượng và các API/ngôn ngữ truy vấn hệ hỗ trợ. |
| **Điểm thuận lợi** | Cấu trúc rõ, phù hợp dữ liệu cây và truy cập theo nhánh. | Linh hoạt hơn cây về liên kết giữa nhiều nhóm bản ghi. | Gần với mô hình lớp/đối tượng của ứng dụng hướng đối tượng. |
| **Đánh đổi chính** | Khó biểu diễn liên kết chéo và thay đổi đường truy cập. | Độ phức tạp của liên kết và sự phụ thuộc vào đường duyệt. | Khác biệt giữa hệ quản trị, đổi lược đồ và khả năng truy vấn/tích hợp tùy nền tảng. |

Có thể mô tả trực giác bằng ba hình ảnh:

```text
PHÂN CẤP:       Cây thư mục          -> đi qua các cấp cha/con.
MẠNG:           Bản đồ liên kết     -> đi theo nhiều quan hệ giữa bản ghi.
HƯỚNG ĐỐI TƯỢNG: Tập đối tượng      -> truy cập thuộc tính và tham chiếu.
```

Đây là **phép so sánh để hiểu ý tưởng**, không mô tả cách lưu vật lý trên đĩa. Ví dụ một đối tượng có thể được ghi thành nhiều khối dữ liệu, và một hệ quan hệ cũng có thể cung cấp công cụ duyệt cây hoặc đồ thị.

### 5.2. So sánh với mô hình quan hệ

Trong mô hình quan hệ, bài toán đăng ký học thường được diễn đạt thành các bảng `students`, `sections` và `enrollments`; bảng `enrollments` chứa khóa ngoại trỏ tới hai bảng còn lại. Để lấy các lớp một sinh viên đã đăng ký, người dùng có thể mô tả **kết quả cần lấy** bằng SQL:

```sql
SELECT se.section_code, en.status
FROM students AS st
JOIN enrollments AS en ON en.student_id = st.student_id
JOIN sections AS se ON se.section_id = en.section_id
WHERE st.student_code = :student_code;
```

Đây là truy vấn SQL minh họa với giả định các bảng và cột đã tồn tại. Điểm đáng chú ý không phải cú pháp `JOIN` mà là **sự khác nhau về cách truy cập**: trong mô hình mạng truyền thống, chương trình thường chỉ rõ đường điều hướng; trong SQL quan hệ, truy vấn nêu điều kiện kết hợp và hệ quản trị quyết định kế hoạch thực thi. Tất nhiên, hệ quan hệ vẫn cần khóa, ràng buộc, chỉ mục và thiết kế truy vấn hợp lý để bảo đảm đúng và nhanh.

Không nên xếp hạng “mô hình hiện đại luôn tốt hơn mô hình cũ” chỉ từ niên đại. Những hệ thống phân cấp hoặc mạng lâu đời vẫn có thể xử lý những nghiệp vụ ổn định với hiệu năng đáp ứng yêu cầu. Đổi lại, khi phát triển ứng dụng mới cần cân nhắc khả năng truy vấn, công cụ, đội ngũ, hệ sinh thái tích hợp và chi phí vận hành lâu dài.

## 6. Mô hình dữ liệu ảnh hưởng đến các bài toán nền tảng thế nào?

Ba mô hình mô tả **cấu trúc và cách nhìn dữ liệu**; các yêu cầu nền tảng của một hệ quản trị vẫn cần được giải quyết độc lập ở những mức độ khác nhau.

### 6.1. Lưu trữ và tính toàn vẹn

- Trong mô hình **phân cấp**, hệ thống cần giữ đúng quan hệ cha–con, không làm “mồ côi” bản ghi con và kiểm soát thao tác di chuyển/xóa cả nhánh.
- Trong mô hình **mạng**, phải bảo toàn các liên kết chủ–thành viên và tránh bản ghi liên kết tham chiếu tới đối tượng không hợp lệ.
- Trong mô hình **hướng đối tượng**, phải xử lý định danh, tham chiếu đối tượng, vòng đời đối tượng và những quy tắc nghiệp vụ liên quan đến nhiều đối tượng.

Ở cả ba mô hình, **quy tắc toàn vẹn** như “mỗi sinh viên không được đăng ký trùng cùng một lớp theo một loại đăng ký” cần được định nghĩa rõ và được bảo vệ bằng cơ chế thực sự có hiệu lực. Không có mô hình nào tự động hiểu mọi quy tắc nghiệp vụ chỉ từ hình dạng dữ liệu.

### 6.2. Truy vấn, chỉ mục và hiệu năng

Một đường truy cập cố định có thể rất nhanh nếu phù hợp với nhu cầu thường xuyên, nhưng kém thuận tiện khi cần nhiều loại báo cáo mới. Chỉ mục, cấu trúc con trỏ hoặc bộ nhớ đệm đều có chi phí bảo trì khi ghi. Với mỗi mô hình, cần biết ứng dụng thường:

1. Bắt đầu từ đối tượng nào (sinh viên, lớp hay khoa)?
2. Đi theo loại quan hệ nào và qua bao nhiêu bước?
3. Lấy một bản ghi, cả nhánh hay tổng hợp trên hàng triệu bản ghi?
4. Có bao nhiêu thao tác đọc/ghi và bao nhiêu yêu cầu đồng thời?

Không thể suy ra DBMS phân cấp chắc chắn nhanh hơn DBMS quan hệ, hoặc OODBMS chắc chắn nhanh hơn ORM, chỉ từ tên mô hình. Hiệu năng phụ thuộc **cách triển khai, cấu trúc truy cập, kích thước dữ liệu và mẫu truy vấn thực tế**.

### 6.3. Cập nhật, giao dịch và đồng thời

Nếu lớp học phần chỉ còn một chỗ, hai sinh viên có thể đăng ký trong cùng thời điểm. Dù thông tin được lưu dưới dạng bản ghi trong cây, mạng liên kết hay đối tượng, hệ thống đều cần **kiểm tra và cập nhật nhất quán** để không chấp nhận quá số chỗ.

Một quy trình đúng thường phải kiểm tra ràng buộc sức chứa, tạo lượt đăng ký và cập nhật số lượng trong phạm vi giao dịch hoặc cơ chế tương đương mà DBMS hỗ trợ; xử lý trường hợp bị tranh chấp và lỗi giữa chừng. **Tính nguyên tử, cô lập và bền vững phải được đánh giá theo khả năng giao dịch của sản phẩm DBMS cụ thể**, không dựa vào suy đoán rằng cứ dùng “đối tượng” hoặc “liên kết” sẽ tránh được lỗi đồng thời.

### 6.4. Chia sẻ, quyền truy cập và vận hành

Các màn hình dành cho sinh viên, giảng viên và quản trị đào tạo có thể cần xem những phần khác nhau của cùng một hệ thống. Khi chọn DBMS, ngoài mô hình dữ liệu còn phải xét:

- **Phân quyền:** ai được tra cứu điểm, ai được sửa trạng thái học phần, ai được quản lý danh sách đăng ký?
- **Kết nối và tích hợp:** ứng dụng có trình điều khiển, API, công cụ xuất nhập và cơ chế đồng bộ phù hợp không?
- **Sao lưu và khôi phục:** có thể khôi phục được trạng thái dữ liệu lẫn liên kết sau sự cố không?
- **Thay đổi lược đồ:** thêm kiểu thực thể, thuộc tính hoặc quan hệ mới ảnh hưởng mã ứng dụng và dữ liệu cũ như thế nào?
- **Khả năng bảo trì:** đội ngũ có đủ công cụ để quan sát lỗi, theo dõi truy vấn, kiểm tra dữ liệu và nâng cấp hệ thống không?

## 7. Chọn cách mô hình hóa theo đặc điểm bài toán

Hãy bắt đầu từ **quan hệ trong nghiệp vụ** và **các thao tác truy cập chủ đạo**, sau đó mới chọn công cụ.

| Đặc điểm bài toán | Cách tiếp cận có thể đáng xem xét | Lý do |
|---|---|---|
| Nội dung có thứ bậc ổn định, chủ yếu đi theo nhánh | Cấu trúc phân cấp; có thể triển khai bằng nhiều loại DBMS hiện đại | Quan hệ cha–con rõ ràng, đường đi dễ hình dung. |
| Nhiều liên kết giữa các bản ghi và ứng dụng có sẵn đường điều hướng ổn định | Mô hình mạng truyền thống trong ngữ cảnh hệ thống đang sử dụng nó | Hỗ trợ liên kết đa chiều, nhưng phải tính tới công cụ và chi phí duy trì. |
| Dữ liệu có cấu trúc đối tượng phức tạp, ứng dụng xoay quanh định danh và tham chiếu đối tượng | Mô hình hướng đối tượng hoặc công cụ phù hợp với đối tượng | Có thể gần với cấu trúc phần mềm; cần kiểm tra truy vấn, giao dịch và tích hợp. |
| Nhiều ràng buộc, quan hệ và truy vấn báo cáo linh hoạt | Mô hình quan hệ cũng là lựa chọn cần so sánh | Khóa, ràng buộc, SQL và khả năng kết hợp dữ liệu hỗ trợ nhiều dạng nghiệp vụ. |
| Dữ liệu có cấu trúc linh hoạt, thường đọc theo từng tài liệu | Mô hình tài liệu có thể phù hợp | Mỗi tài liệu có thể giữ một số cấu trúc lồng nhau, nhưng liên kết chéo vẫn cần thiết kế. |

Bảng này **không phải quy tắc chọn DBMS theo một dấu hiệu duy nhất**. Một hệ thống trường học có thể dùng DBMS quan hệ làm nguồn dữ liệu chính, lưu cấu trúc chương trình học dạng cây, đồng thời dùng các lớp đối tượng trong ứng dụng. Điều đó không mâu thuẫn: **mô hình dữ liệu ở tầng lưu trữ và mô hình đối tượng trong mã chương trình có thể khác nhau**.

## 8. Tự kiểm tra kiến thức

**Tình huống 1.** Một danh mục bài học có cấu trúc `Khóa học → Chương → Bài`, mỗi bài chỉ thuộc một chương. Cấu trúc dữ liệu nào dễ biểu diễn nhất ở mức khái niệm?

**Gợi ý:** cây phân cấp. Tuy nhiên, điều này chưa đủ để khẳng định phải chọn DBMS phân cấp; DBMS quan hệ hoặc tài liệu cũng có thể lưu cây.

**Tình huống 2.** Một bài học được dùng chung trong ba chương, và biên tập viên muốn cập nhật nội dung một lần để cả ba nơi cùng thay đổi. Vì sao mô hình cây thuần túy gây khó khăn?

**Gợi ý:** một bản ghi con có một cha; nếu sao chép nội dung dưới ba nhánh sẽ dễ bất nhất. Cần cơ chế tham chiếu/chia sẻ hoặc mô hình cho phép liên kết nhiều chiều.

**Tình huống 3.** Trong hệ thống đào tạo, một lượt đăng ký liên quan tới cả sinh viên lẫn lớp học phần, và có thuộc tính `grade`. Tại sao nên biểu diễn `Enrollment` thành đơn vị dữ liệu riêng?

**Gợi ý:** quan hệ đăng ký có thông tin riêng, không chỉ là đường nối. Bản ghi liên kết trong mô hình mạng, đối tượng `Enrollment` trong mô hình hướng đối tượng hoặc bảng trung gian trong mô hình quan hệ đều có thể biểu diễn thông tin này.

**Tình huống 4.** Ứng dụng Java có lớp `Course` và `Student`, sử dụng ORM để lưu vào các bảng SQL. Có phải ứng dụng đã dùng OODBMS không?

**Gợi ý:** không. ORM ánh xạ đối tượng trong mã sang một DBMS quan hệ; mô hình lưu trữ của DBMS vẫn là mô hình quan hệ.

**Tình huống 5.** Hai yêu cầu đăng ký lớp học phần cuối cùng cùng đến một lúc. Nếu lớp `Section` có phương thức `isFull()`, có bảo đảm không đăng ký vượt sức chứa không?

**Gợi ý:** chưa. Phải kiểm soát thay đổi đồng thời trong một cơ chế giao dịch/đồng bộ phù hợp, kể cả khi mã ứng dụng viết theo hướng đối tượng.

## Tổng kết

**Mô hình phân cấp** tổ chức dữ liệu thành cây cha–con và thuận lợi khi mỗi phần tử có một vị trí tự nhiên trong thứ bậc. **Mô hình mạng** cho phép các bản ghi tham gia nhiều quan hệ, xử lý những liên kết phức tạp hơn nhưng đòi hỏi hiểu rõ đường điều hướng và quản lý liên kết. **Mô hình hướng đối tượng** xem dữ liệu là các đối tượng có định danh, trạng thái, tham chiếu và có thể có hành vi, giúp biểu diễn các cấu trúc nghiệp vụ gần với cách lập trình hướng đối tượng.

Khi đánh giá một mô hình dữ liệu, hãy đặt đồng thời bốn câu hỏi: **dữ liệu được tổ chức thế nào, truy cập qua đường nào, cập nhật ra sao khi có nhiều thao tác đồng thời và hệ quản trị có thể bảo vệ/vận hành dữ liệu đến mức nào?** Trả lời được những câu hỏi này là nền tảng để học tiếp mô hình quan hệ, phi quan hệ, khóa, chuẩn hóa, SQL, giao dịch, chỉ mục và lựa chọn DBMS cho từng hệ thống.
