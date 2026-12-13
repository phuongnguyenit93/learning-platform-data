# Quan hệ một–một, một–nhiều và nhiều–nhiều

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt quan hệ **một–một (1:1)**, **một–nhiều (1:N)** và **nhiều–nhiều (N:M)** dựa trên quy tắc nghiệp vụ thay vì chỉ nhìn hình dạng dữ liệu.
- Mô tả **bội số**, **tính bắt buộc/tùy chọn**, **định danh** và **tính toàn vẹn tham chiếu** của mỗi quan hệ.
- Chọn cách biểu diễn bằng bản ghi, khóa ngoại, ánh xạ, danh sách/tập hợp hoặc bản ghi liên kết; nhận biết khi nào một quan hệ cần dữ liệu riêng.
- Viết phép tra cứu và biến đổi dữ liệu tách biệt với mô hình lưu trữ, tránh nhiều bản sao trạng thái khó đồng bộ.
- Cân nhắc thiết kế quan hệ theo kiểu Data-Oriented Programming: hợp đồng rõ ràng, trạng thái biến đổi có kiểm soát, bố trí bộ nhớ phù hợp và tối ưu theo kiểu truy cập thực tế.

## 1. Quan hệ dữ liệu trả lời câu hỏi gì?

Một bản ghi mô tả **một thực thể**: người dùng, hồ sơ, khóa học hoặc lượt ghi danh. Một quan hệ mô tả **những thực thể nào được liên kết với nhau và được phép liên kết bao nhiêu lần**.

Ví dụ trong một nền tảng học tập:

- Một người dùng có thể có tối đa một hồ sơ mở rộng; mỗi hồ sơ thuộc về đúng một người dùng.
- Một tác giả có thể tạo nhiều khóa học; mỗi khóa học có đúng một tác giả.
- Một học viên có thể ghi danh nhiều khóa học; một khóa học có thể có nhiều học viên.

Các câu này mô tả ba quy tắc khác nhau. Biến chúng thành cấu trúc dữ liệu là công việc thiết kế **hợp đồng dữ liệu**, không chỉ là chọn kiểu biến.

Trong Data-Oriented Programming (DOP), ta thường ưu tiên các giá trị dữ liệu rõ ràng và các hàm xử lý tách khỏi cấu trúc lưu trữ. Quan hệ có thể được biểu diễn bằng **ID**, bản ghi liên kết và chỉ mục truy vấn, nhờ đó chương trình không cần xây một mạng đối tượng tham chiếu vòng vèo để biết ai liên quan đến ai.

## 2. Bội số và tính tùy chọn

**Bội số (cardinality)** cho biết số thực thể ở một phía được phép liên kết với một thực thể ở phía còn lại. Các ký hiệu 1:1, 1:N và N:M thường nói về **số lượng tối đa**. Chúng chưa nói đủ **số lượng tối thiểu**.

Ví dụ:

| Phát biểu nghiệp vụ | Một phía | Phía còn lại | Loại quan hệ |
|---|---|---|---|
| Một người dùng có 0 hoặc 1 hồ sơ; hồ sơ phải thuộc 1 người dùng | User → Profile: 0..1 | Profile → User: 1 | 1:1 tùy chọn phía hồ sơ |
| Một tác giả tạo 0 hoặc nhiều khóa học; mỗi khóa học cần 1 tác giả | Author → Course: 0..N | Course → Author: 1 | 1:N |
| Một học viên học 0 hoặc nhiều khóa; mỗi khóa có 0 hoặc nhiều học viên | Student → Course: 0..N | Course → Student: 0..N | N:M |

Ký pháp **0..1**, **1..1**, **0..N** và **1..N** làm rõ hơn ký hiệu 1:1/1:N/N:M. Số tối thiểu ảnh hưởng đến kiểm tra dữ liệu:

- **0..1**: không có liên kết vẫn là trạng thái hợp lệ.
- **1..1**: phải có đúng một liên kết.
- **0..N**: tập quan hệ có thể rỗng.
- **1..N**: phải có ít nhất một liên kết.

Đừng đồng nhất **“không có quan hệ”** với **“ID bằng 0”** hay một chuỗi mã giả. Nếu liên kết là tùy chọn, hãy dùng giá trị thiếu được mô hình hóa rõ, chẳng hạn trường có thể là **None** hoặc không có bản ghi trong bảng quan hệ.

### 2.1. Hình dung ba mô hình

~~~mermaid
flowchart TB
  subgraph A["Một–một (1:1)"]
    U1["User U1"] --- P1["Profile P1"]
  end
  subgraph B["Một–nhiều (1:N)"]
    AU["Author U2"] --> C1["Course C1"]
    AU --> C2["Course C2"]
    AU --> C3["Course C3"]
  end
  subgraph C["Nhiều–nhiều (N:M)"]
    S1["Student U3"] --> E1["Enrollment U3/C1"]
    S1 --> E2["Enrollment U3/C2"]
    S2["Student U4"] --> E3["Enrollment U4/C1"]
    E1 --> K1["Course C1"]
    E2 --> K2["Course C2"]
    E3 --> K1
  end
~~~

Trong mô hình nhiều–nhiều, bản ghi **Enrollment** đóng vai trò **thực thể liên kết**. Nó không chỉ nối hai ID mà còn có thể chứa trạng thái ghi danh, thời điểm ghi danh và tiến độ.

## 3. Định danh và tính toàn vẹn tham chiếu

Một quan hệ phải chỉ tới **đúng thực thể**. Bản ghi có thể đổi tên, thay thông tin hiển thị hoặc di chuyển vị trí trong danh sách, vì thế tên và chỉ số mảng thường không thích hợp làm định danh lâu dài.

Ví dụ, thay vì liên kết một khóa học với tên tác giả:

~~~python
course = {
    "course_id": "C-101",
    "author_name": "Lan",
}
~~~

hãy dùng khóa ổn định:

~~~python
course = {
    "course_id": "C-101",
    "author_id": "U-010",
}
~~~

Tên hiển thị của tác giả được tra từ bản ghi **User** có ID **U-010**. Việc đổi tên không yêu cầu sửa mọi khóa học.

**Tính toàn vẹn tham chiếu (referential integrity)** nghĩa là liên kết trỏ đến thực thể tồn tại và thỏa quy tắc miền. Ví dụ:

1. Mỗi **course.author_id** phải trỏ đến một User hợp lệ.
2. Mỗi **profile.user_id** phải trỏ đến User tồn tại và không được trùng giữa hai Profile.
3. Mỗi **enrollment.student_id** và **enrollment.course_id** phải trỏ đến các thực thể tồn tại.
4. Nếu hợp đồng chỉ cho một lượt ghi danh đang hoạt động mỗi cặp học viên–khóa học, hệ thống phải thực thi quy tắc duy nhất đó.

Trong cơ sở dữ liệu quan hệ, khóa chính, khóa ngoại và ràng buộc **UNIQUE** có thể thực thi nhiều quy tắc này. Trong bộ nhớ, dữ liệu có thể được kiểm tra ở lúc nhập, lúc xây chỉ mục hoặc trước khi công bố một phiên bản mới.

## 4. Quan hệ một–một (1:1)

### 4.1. Ví dụ: User và Profile

Một User có thể chưa điền hồ sơ mở rộng. Khi đã có Profile, hồ sơ thuộc về đúng User đó và User không thể có hai hồ sơ.

Biểu diễn bằng các bản ghi riêng:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class User:
    user_id: str
    email: str

@dataclass(frozen=True)
class Profile:
    user_id: str
    display_name: str
    bio: str
~~~

Trường **Profile.user_id** vừa là khóa để nối sang User, vừa có thể là khóa duy nhất của Profile. Vì thế một User có tối đa một Profile.

Trong Python có thể tạo chỉ mục:

~~~python
users_by_id = {
    "U-010": User("U-010", "lan@example.org"),
    "U-011": User("U-011", "minh@example.org"),
}

profiles_by_user_id = {
    "U-010": Profile("U-010", "Lan", "Học thiết kế dữ liệu"),
}

def find_profile(user_id, profiles_by_user_id):
    return profiles_by_user_id.get(user_id)

assert find_profile("U-010", profiles_by_user_id) is not None
assert find_profile("U-011", profiles_by_user_id) is None
~~~

Ở đây:

- Ánh xạ tra cứu bằng **user_id** biểu diễn trực tiếp quy tắc **tối đa một**.
- Không có khóa tương ứng là **chưa có hồ sơ**, khác với hồ sơ tồn tại nhưng có **bio** rỗng.
- Vì khóa của ánh xạ luôn duy nhất, ta không thể có hai Profile cho cùng một khóa **trong ánh xạ kết quả**. Tuy nhiên, lúc nạp từ danh sách phải **phát hiện trùng** thay vì âm thầm ghi đè.

Ví dụ kiểm tra trước khi xây chỉ mục:

~~~python
def index_profiles(profiles, users_by_id):
    result = {}
    for profile in profiles:
        if profile.user_id not in users_by_id:
            raise ValueError("Profile trỏ đến User không tồn tại")
        if profile.user_id in result:
            raise ValueError("Một User có nhiều Profile")
        result[profile.user_id] = profile
    return result
~~~

### 4.2. Có nên gộp thành một bản ghi?

Có thể gộp hai nhóm trường vào một bản ghi User nếu chúng luôn được tạo, đọc, cập nhật và xóa cùng nhau. Nhưng tách thành User và Profile hữu ích khi:

- Profile tùy chọn và nhiều người dùng chưa có.
- Có quy tắc bảo mật hoặc vòng đời khác nhau.
- Truy vấn phần lớn chỉ cần thông tin tài khoản, không cần trường hồ sơ mở rộng.
- Phần hồ sơ lớn, tải thêm theo nhu cầu có lợi.

Ngược lại, nếu chia quá nhỏ khiến mọi thao tác phải tra qua nhiều ID và bản ghi, thiết kế có thể khó hiểu và chậm hơn. Bội số 1:1 **không bắt buộc** dữ liệu phải nằm ở hai bảng hoặc hai đối tượng; đó là một quyết định biểu diễn vật lý dựa trên cách sử dụng.

## 5. Quan hệ một–nhiều (1:N)

### 5.1. Ví dụ: một tác giả, nhiều khóa học

Mỗi Course cần đúng một tác giả. Mỗi User có thể là tác giả của 0, 1 hoặc nhiều Course.

~~~python
@dataclass(frozen=True)
class Course:
    course_id: str
    author_id: str
    title: str

courses = (
    Course("C-101", "U-010", "Nền tảng dữ liệu"),
    Course("C-102", "U-010", "Thiết kế API"),
    Course("C-103", "U-011", "Hệ thống phân tán"),
)
~~~

Quan hệ được lưu theo chiều **nhiều → một**: mỗi Course chứa một **author_id**. Đây thường là cách biểu diễn đơn giản vì mỗi bản ghi con chỉ cần giữ đúng một khóa.

Khi cần tra cứu các khóa học của một tác giả, có thể dựng chỉ mục phụ theo chiều ngược lại:

~~~python
from collections import defaultdict

def index_courses_by_author(courses, users_by_id):
    groups = defaultdict(list)
    for course in courses:
        if course.author_id not in users_by_id:
            raise ValueError("Course trỏ đến tác giả không tồn tại")
        groups[course.author_id].append(course)
    return {
        author_id: tuple(items)
        for author_id, items in groups.items()
    }

courses_by_author = index_courses_by_author(courses, users_by_id)
assert len(courses_by_author["U-010"]) == 2
~~~

Chỉ mục trên có đặc điểm:

- **Course.author_id** là quan hệ gốc.
- **courses_by_author** là dữ liệu **dẫn xuất** để tăng tốc truy vấn theo tác giả.
- Một tác giả chưa có khóa học có thể không xuất hiện trong chỉ mục; hàm truy vấn có thể trả về tuple rỗng.
- Khi tập Course thay đổi, phải xây lại chỉ mục hoặc cập nhật nó nhất quán với nguồn.

Không nên giữ danh sách khóa học có thể sửa trong User **và đồng thời** giữ **author_id** trong Course như hai nguồn sự thật độc lập, trừ khi hệ thống có một cơ chế đồng bộ rõ ràng.

### 5.2. Khóa ngoại ở phía nào?

Với 1:N, khóa ngoại thường nằm ở phía N, ví dụ:

~~~text
users
  U-010
  U-011

courses
  C-101, author_id = U-010
  C-102, author_id = U-010
  C-103, author_id = U-011
~~~

Nếu lưu tất cả **course_ids** vào trường của User, việc tìm các khóa học của User có thể dễ, nhưng cập nhật danh sách khi Course đổi tác giả sẽ phát sinh công việc đồng bộ. Đối với biểu diễn theo tài liệu (document model), việc nhúng danh sách con có thể hợp lý khi chúng có vòng đời giống nhau và luôn được tải chung. Quyết định cần dựa vào cách cập nhật, kích thước tập con và mẫu truy vấn.

### 5.3. Khi quan hệ là 1:N nhưng dữ liệu cần ít nhất một phần tử

Giả sử quy tắc yêu cầu mỗi khóa học đã xuất bản phải có **ít nhất một** bài học. Khi đó:

- Course đang soạn có thể có 0 Lesson.
- Course đã xuất bản cần từ 1 Lesson trở lên.

Quan hệ vật lý vẫn có thể là 1:N, nhưng quy tắc **tối thiểu** phụ thuộc trạng thái nghiệp vụ. Điều này thường không được diễn đạt đầy đủ chỉ bằng kiểu danh sách; cần xác thực ở thời điểm chuyển trạng thái sang **published**.

## 6. Quan hệ nhiều–nhiều (N:M)

### 6.1. Ví dụ: học viên và khóa học

Một học viên có thể học nhiều khóa học, còn một khóa học có thể có nhiều học viên. Nếu chỉ thêm **student_ids** vào Course và **course_ids** vào User, hệ thống phải sửa hai danh sách cho mỗi lần ghi danh. Nếu một bên cập nhật còn bên kia thất bại, dữ liệu mâu thuẫn.

Giải pháp thường gặp là tạo **bản ghi liên kết**:

~~~python
@dataclass(frozen=True)
class Enrollment:
    student_id: str
    course_id: str
    status: str

enrollments = (
    Enrollment("U-010", "C-103", "active"),
    Enrollment("U-011", "C-101", "active"),
    Enrollment("U-011", "C-102", "completed"),
)
~~~

Mỗi Enrollment nối **một** User và **một** Course. Nhiều bản ghi Enrollment tạo nên quan hệ N:M giữa User và Course.

Trong miền dữ liệu, quan hệ này có thể có thêm thông tin: ngày ghi danh, vai trò học viên, tiến độ, điểm số hoặc trạng thái. Khi đó bản ghi liên kết không còn là “dây nối thuần túy” mà là một **thực thể nghiệp vụ** có hợp đồng riêng.

### 6.2. Chọn khóa cho bản ghi liên kết

Nếu hợp đồng là **một học viên có tối đa một bản ghi ghi danh cho mỗi khóa học**, cặp **(student_id, course_id)** là một khóa tự nhiên phù hợp:

~~~python
def index_enrollments(enrollments, users_by_id, courses_by_id):
    result = {}
    for enrollment in enrollments:
        if enrollment.student_id not in users_by_id:
            raise ValueError("Học viên không tồn tại")
        if enrollment.course_id not in courses_by_id:
            raise ValueError("Khóa học không tồn tại")

        key = (enrollment.student_id, enrollment.course_id)
        if key in result:
            raise ValueError("Trùng cặp học viên và khóa học")
        result[key] = enrollment
    return result
~~~

Nếu một học viên được phép **ghi danh nhiều lần** cùng một khóa học qua các kỳ hoặc các đợt khác nhau, cặp hai ID **không còn là khóa duy nhất**. Có thể bổ sung **enrollment_id**, **term_id** hoặc **attempt_no** và điều chỉnh quy tắc xác thực. Không nên tự động loại bỏ các dòng trùng cặp nếu chúng biểu thị những lần tham gia khác nhau có ý nghĩa.

### 6.3. Chỉ mục cho hai hướng truy vấn

Một bảng/bộ bản ghi liên kết có thể trả lời hai câu hỏi:

1. Học viên U-011 đang học những khóa nào?
2. Khóa C-101 có những học viên nào?

Nếu mỗi lần đều duyệt toàn bộ Enrollment, chi phí một truy vấn thường là **O(E)** với **E** là số bản ghi liên kết. Có thể tạo chỉ mục dẫn xuất cho hai hướng:

~~~python
from collections import defaultdict

def enrollment_indexes(enrollments):
    course_ids_by_student = defaultdict(set)
    student_ids_by_course = defaultdict(set)

    for enrollment in enrollments:
        course_ids_by_student[enrollment.student_id].add(
            enrollment.course_id
        )
        student_ids_by_course[enrollment.course_id].add(
            enrollment.student_id
        )

    return (
        {k: frozenset(v) for k, v in course_ids_by_student.items()},
        {k: frozenset(v) for k, v in student_ids_by_course.items()},
    )

courses_of_student, students_of_course = enrollment_indexes(enrollments)
assert courses_of_student["U-011"] == frozenset({"C-101", "C-102"})
assert students_of_course["C-101"] == frozenset({"U-011"})
~~~

**Set** và **frozenset** được dùng khi cần tư cách thành viên và tính duy nhất, còn thứ tự không mang ý nghĩa. Nếu cần hiển thị khóa học theo thời điểm ghi danh, hãy **sắp xếp theo trường thời gian** hoặc lưu một dãy có thứ tự đã được xác định; đừng phụ thuộc thứ tự duyệt tập hợp.

Các chỉ mục là **ảnh chiếu** của dữ liệu gốc. Trong hệ thống dùng dữ liệu bất biến, có thể xây chúng từ một snapshot của Enrollment rồi công bố đồng thời như một phiên bản đã nhất quán. Trong hệ thống cho sửa tại chỗ, cập nhật thêm/xóa quan hệ phải tác động lên các chỉ mục liên quan một cách nguyên tử hoặc có cơ chế xây lại.

### 6.4. Quan hệ nhiều–nhiều không phải một danh sách các danh sách

Ví dụ lưu một **List[List[Course]]** cho mọi User tạo ra vấn đề:

- Danh sách Course cho mỗi User có thể giữ **bản sao đầy đủ** của các bản ghi khóa học.
- Đổi tiêu đề khóa học phải cập nhật nhiều nơi.
- Không có định danh rõ ràng để phát hiện ghi danh trùng.
- Hủy một khóa học đòi hỏi duyệt và sửa nhiều danh sách.

Dùng **ID** và bản ghi liên kết giúp mô tả bản chất quan hệ rõ hơn. Chỉ mục tra cứu có thể được dựng riêng để đáp ứng nhu cầu hiệu năng.

## 7. Biểu diễn bằng SQL: một ví dụ đối chiếu

Các quy tắc quan hệ không phụ thuộc cơ sở dữ liệu, nhưng SQL thể hiện khá trực tiếp các ràng buộc khóa và bội số. Ví dụ giản lược:

~~~sql
CREATE TABLE users (
    user_id VARCHAR(40) PRIMARY KEY,
    email VARCHAR(200) NOT NULL
);

-- Một User có tối đa một Profile, một Profile thuộc về một User.
CREATE TABLE profiles (
    user_id VARCHAR(40) PRIMARY KEY REFERENCES users(user_id),
    display_name VARCHAR(200) NOT NULL
);

-- Một tác giả có thể có nhiều Course; mỗi Course có một tác giả.
CREATE TABLE courses (
    course_id VARCHAR(40) PRIMARY KEY,
    author_id VARCHAR(40) NOT NULL REFERENCES users(user_id),
    title VARCHAR(200) NOT NULL
);

-- Nhiều học viên và nhiều Course, một cặp chỉ có một Enrollment.
CREATE TABLE enrollments (
    student_id VARCHAR(40) NOT NULL REFERENCES users(user_id),
    course_id VARCHAR(40) NOT NULL REFERENCES courses(course_id),
    status VARCHAR(30) NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
~~~

Những ràng buộc trên mô tả:

- **profiles.user_id** đồng thời là khóa chính và khóa ngoại: mỗi User có tối đa một Profile.
- **courses.author_id** là khóa ngoại bắt buộc, nhưng **không có UNIQUE** trên trường đó: nhiều Course được phép cùng tác giả.
- **enrollments** dùng khóa chính gồm hai cột: mỗi cặp học viên–khóa học xuất hiện tối đa một lần.

Một số quy tắc nghiệp vụ vẫn cần bổ sung ở tầng ứng dụng hoặc bằng cơ chế cơ sở dữ liệu khác, ví dụ “khóa học xuất bản phải có ít nhất một bài học”, “User phải có vai trò học viên” hay “không ghi danh vào khóa đã đóng”. Các hệ quản trị khác nhau có khác biệt trong cách cấu hình, thực thi khóa ngoại và hành vi xóa dây chuyền; cần kiểm tra hệ thống cụ thể.

### 7.1. Không nhầm quan hệ với cách truy vấn

Cùng một quan hệ có thể được truy xuất bằng:

- **JOIN** trong cơ sở dữ liệu quan hệ.
- **Dict/Map** tra ID trong bộ nhớ.
- **Danh sách cạnh (edge list)** hoặc **adjacency list** trong thuật toán đồ thị.
- **Cột ID** và mảng chỉ mục trong hệ thống xử lý theo lô.

Đây là những **cách biểu diễn và truy vấn** khác nhau cho cùng một hợp đồng. Chọn cấu trúc theo yêu cầu xử lý trước, rồi quyết định lưu trữ vật lý và các chỉ mục cần thiết.

## 8. Cập nhật quan hệ sao cho không mâu thuẫn?

### 8.1. Chỉ có một nguồn sự thật

Với 1:N, nguồn sự thật có thể là **Course.author_id**. Với N:M, nguồn sự thật có thể là tập **Enrollment**. Những ánh xạ:

- **courses_by_author**
- **course_ids_by_student**
- **student_ids_by_course**

là chỉ mục dẫn xuất, có thể xây lại từ dữ liệu nguồn.

Nếu vừa lưu quan hệ gốc vừa sửa độc lập các chỉ mục, sẽ có rủi ro:

~~~text
Thay đổi: Student U-011 rút khỏi Course C-102

Nguồn Enrollment: đã xóa U-011/C-102
Chỉ mục theo Student: còn U-011 -> C-102
Chỉ mục theo Course: đã xóa C-102 -> U-011

=> Hai truy vấn cho kết quả khác nhau.
~~~

Chỉ mục trong hệ thống giao dịch cần được cập nhật trong cùng giao dịch hoặc trong cơ chế nhất quán được công bố rõ. Trong bộ nhớ, một lựa chọn dễ suy luận là xây **phiên bản dữ liệu mới cùng các chỉ mục mới** rồi thay phiên bản được công bố khi cả bộ đã hoàn tất.

### 8.2. Thay đổi tác giả hoặc xóa thực thể

Đổi tác giả của một Course là thay đổi một liên kết 1:N. Khi đó:

- ID khóa học vẫn giữ nguyên.
- **author_id** đổi từ tác giả cũ sang tác giả mới.
- Chỉ mục theo tác giả phải được cập nhật hoặc xây lại.
- Hệ thống cần kiểm tra tác giả mới tồn tại và có quyền phù hợp.

Khi xóa User đang là tác giả của Course, cần quyết định chính sách: **từ chối xóa**, **chuyển quyền sở hữu**, **xóa phụ thuộc** hay **giữ dữ liệu lịch sử với một đại diện hợp lệ**. Đó là quyết định nghiệp vụ; không thể suy ra chỉ từ con số 1:N.

Tương tự, xóa Course có thể cần xử lý các Enrollment tham chiếu đến nó. Cần mô tả rõ mục tiêu giữ lịch sử, điều kiện ràng buộc và quy tắc xóa dây chuyền.

### 8.3. Bất biến giúp chốt một phiên bản quan hệ

Ví dụ một kết quả đóng gói dữ liệu:

~~~python
from dataclasses import dataclass
from types import MappingProxyType

@dataclass(frozen=True)
class LearningSnapshot:
    courses: tuple[Course, ...]
    enrollments: tuple[Enrollment, ...]

snapshot = LearningSnapshot(
    courses=tuple(courses),
    enrollments=tuple(enrollments),
)
~~~

Trong ví dụ này, các tuple giữ cấu trúc cố định và **Course**, **Enrollment** là các dataclass bất biến với trường chuỗi. Một snapshot có thể được dùng để tính chỉ mục và chạy phép đọc trên cùng bộ dữ liệu đã chốt. Khi cần cập nhật, tạo phiên bản mới thay vì sửa dữ liệu mà người đọc đang tham chiếu.

**Lưu ý:** **frozen=True** chỉ ngăn gán lại thuộc tính ở mức dataclass; nếu trường chứa list/dict có thể sửa, bản thân đối tượng vẫn không bất biến sâu. **MappingProxyType** tạo view chỉ đọc nhưng có thể phản ánh thay đổi của dict nền, vì thế không tự biến nguồn thành snapshot. Khi cần snapshot map, phải có bản sao riêng được giữ kín hoặc một kiểu ánh xạ bất biến phù hợp.

Không cần tạo snapshot tại mọi thao tác nếu số lượng liên kết lớn. Có thể tích lũy thay đổi trong một vùng sở hữu riêng, xác thực toàn vẹn rồi công bố theo lô.

## 9. Mẫu truy vấn và chi phí hiệu năng

Đối với tập dữ liệu gồm **U** người dùng, **C** khóa học và **E** bản ghi ghi danh, quy mô của ba nhóm có thể rất khác nhau. Chỉ mục nên được chọn dựa trên truy vấn thường xuyên:

| Truy vấn | Dữ liệu / chỉ mục phù hợp | Chi phí điển hình |
|---|---|---|
| Lấy Course theo ID | Map: course_id → Course | Trung bình O(1) với hash map |
| Lấy Profile của User | Map: user_id → Profile | Trung bình O(1) với hash map |
| Lấy mọi Course của tác giả | Map: author_id → nhóm Course | Tra nhóm nhanh, trả kết quả O(số Course của tác giả) |
| Kiểm tra học viên có ghi danh khóa học | Set/Map của cặp (student_id, course_id) | Trung bình O(1) với hash set/map |
| Lấy mọi khóa của học viên | Map: student_id → danh sách/set course_id | Tra nhanh, duyệt O(số khóa của học viên) |
| Tính số học viên của tất cả khóa | Duyệt Enrollment và đếm theo course_id | O(E) cho một lượt tổng hợp |

Các độ phức tạp là mô hình thường gặp cho cấu trúc băm; không phải bảo đảm thời gian tuyệt đối. Chúng chưa tính chi phí xây chỉ mục, bộ nhớ giữ chỉ mục, cache miss hoặc tải dữ liệu từ đĩa/mạng.

### 9.1. Đọc nhiều hay ghi nhiều?

Nếu hệ thống đọc danh sách học viên của khóa học liên tục nhưng thay đổi ghi danh ít, chỉ mục **student_ids_by_course** rất hữu ích. Nếu mọi giây có vô số cập nhật nhưng hiếm khi truy vấn ngược, việc duy trì thêm chỉ mục có thể tốn chi phí ghi và bộ nhớ không cần thiết.

Nếu quan hệ thay đổi theo lô, một chiến lược là:

1. Nhận dữ liệu cập nhật trong vùng có quyền ghi riêng.
2. Kiểm tra khóa ngoại, bội số, tính duy nhất và bất biến.
3. Xây hoặc cập nhật các chỉ mục cần thiết.
4. Công bố một phiên bản nhất quán cho các hàm đọc.

Cách này phù hợp với tư duy tách xử lý khỏi biểu diễn dữ liệu và giảm trạng thái chia sẻ biến đổi không kiểm soát.

### 9.2. Tính cục bộ bộ nhớ và chi phí truy cập

Một mô hình đối tượng có thể lưu **User** trỏ thẳng đến nhiều **Course**, và mỗi Course lại trỏ đến nhiều User. Việc duyệt có thể phải đi qua nhiều đối tượng nằm rời rạc trong bộ nhớ, làm giảm tính cục bộ.

Trong hệ thống xử lý hàng triệu liên kết, có thể cân nhắc:

- Lưu liên kết theo các **ID hoặc chỉ số nhỏ** trong mảng đồng nhất.
- Nhóm các quan hệ cùng khóa nguồn để duyệt liên tiếp.
- Dùng biểu diễn kiểu **CSR (Compressed Sparse Row)** cho đồ thị lớn khi việc đọc các hàng xóm thường xuyên và cập nhật ít.
- Giữ chỉ mục hoặc vị trí tra cứu để tránh quét toàn bộ liên kết.

Ví dụ dạng mảng song song đơn giản:

~~~python
student_ids = ["U-010", "U-011", "U-011"]
course_ids = ["C-103", "C-101", "C-102"]

for index in range(len(student_ids)):
    print(student_ids[index], course_ids[index])
~~~

Hai dãy phải giữ đúng quy tắc **cùng chỉ số là cùng một quan hệ**. Đây là phiên bản khái niệm của Structure of Arrays (SoA). Trong Python, **list** chứa tham chiếu đến đối tượng, nên ví dụ này chưa bảo đảm bố trí số nguyên liên tục hay SIMD. Khi hiệu năng quyết định, phải dùng cấu trúc mảng và triển khai phù hợp rồi đo thực nghiệm.

### 9.3. Liên hệ với ECS và xử lý theo lô

Trong **Entity-Component-System (ECS)**, Entity thường là ID; Component lưu dữ liệu; System xử lý các nhóm component cần thiết. Quan hệ cha–con, đội–thành viên hoặc quan hệ giữa entity có thể được biểu diễn bằng ID hay bảng liên kết riêng.

Nếu một System cập nhật nhiều component theo lô, việc liên tục lần theo các tham chiếu đối tượng có thể gây truy cập bộ nhớ ngẫu nhiên. Việc nhóm component/quan hệ theo mẫu truy cập giúp dễ tối ưu cache, xử lý theo lô và đôi khi SIMD. Tuy nhiên, quan hệ N:M phức tạp không tự nhiên trở nên nhanh chỉ vì chuyển sang ECS. Phải xét cách truy vấn cạnh liên kết, tần suất thêm/xóa cạnh và chi phí duy trì chỉ mục.

**SIMD** chủ yếu hữu ích khi áp dụng một phép toán đồng nhất lên nhiều giá trị. Các phép nối quan hệ dựa trên khóa và truy cập ngẫu nhiên đôi khi khó vector hóa hơn phép toán tuyến tính trên mảng số; vì vậy thường cần cân nhắc tiền xử lý và nhóm dữ liệu theo lô.

## 10. Những sai lầm thiết kế phổ biến

### Nhầm 1: “Một–một” có nghĩa là phải có bản ghi ở cả hai phía

Không. 1:1 nói về giới hạn số liên kết, chưa nói liên kết có bắt buộc hay không. User có thể tồn tại khi chưa tạo Profile nếu hợp đồng là 0..1.

### Nhầm 2: Dùng tên hiển thị làm khóa quan hệ

Tên có thể trùng hoặc đổi. Quan hệ nên dựa trên ID ổn định hoặc khóa nghiệp vụ được bảo đảm duy nhất.

### Nhầm 3: Mỗi bên của N:M đều giữ một danh sách có thể sửa và xem đó là nguồn sự thật

Nếu hai bên được cập nhật riêng, rất dễ lệch nhau. Nên xác định tập bản ghi liên kết hoặc một cấu trúc gốc duy nhất, còn các hướng truy vấn là chỉ mục dẫn xuất.

### Nhầm 4: Tự động loại bản ghi “trùng” mà không hiểu miền dữ liệu

Hai bản ghi cùng **student_id** và **course_id** có thể là lỗi, nhưng cũng có thể là hai lần học ở các kỳ khác nhau. Khóa duy nhất phải phản ánh hợp đồng thật.

### Nhầm 5: Lưu toàn bộ bản sao của thực thể trong từng quan hệ

Nhúng trọn Course vào mỗi Enrollment có thể gây dữ liệu cũ và làm chi phí đồng bộ tăng. Chỉ nhúng khi có nhu cầu snapshot lịch sử có chủ đích và mô tả rõ trạng thái nào đang được lưu.

### Nhầm 6: Coi chỉ mục là dữ liệu gốc

Một chỉ mục theo tác giả hoặc theo học viên có thể tạo lại từ các bản ghi gốc. Nếu không quy định nguồn sự thật và quy trình cập nhật, dữ liệu dẫn xuất dễ mâu thuẫn.

### Nhầm 7: Đo tối ưu qua số đối tượng nhưng bỏ qua kiểu truy vấn

Ít đối tượng hơn chưa chắc truy vấn nhanh hơn. Một biểu diễn mảng gọn có thể cần quét toàn bộ E liên kết khi truy vấn theo một học viên. Một hash index tốn thêm bộ nhớ có thể đáp ứng tốt hơn. Hãy đo theo công việc thực tế.

## 11. Quy trình thiết kế quan hệ dữ liệu

Khi thêm quan hệ mới vào hệ thống, hãy đi tuần tự:

1. **Viết thành câu nghiệp vụ:** “một A có bao nhiêu B?” và “một B có bao nhiêu A?”.
2. **Ghi số tối thiểu và tối đa:** 0..1, 1..1, 0..N hoặc 1..N.
3. **Xác định định danh ổn định:** khóa nào xác định mỗi A, mỗi B và bản ghi liên kết?
4. **Chọn nguồn sự thật:** khóa ngoại ở bản ghi phía N, hay tập bản ghi liên kết cho N:M?
5. **Thiết lập bất biến:** khóa ngoại hợp lệ, không trùng khi bị cấm, quan hệ bắt buộc có mặt.
6. **Xác định vòng đời:** khi đổi chủ sở hữu, hủy liên kết hoặc xóa thực thể thì chuyện gì xảy ra?
7. **Chọn chỉ mục theo truy vấn:** chiều nào đọc nhiều, kiểm tra thành viên nhiều, hay cần sắp xếp?
8. **Chốt ranh giới sửa/công bố:** dữ liệu nào được cập nhật tại chỗ, dữ liệu nào là snapshot cho người đọc?
9. **Đo hiệu năng trên dữ liệu thực tế:** số thực thể, số liên kết, mật độ N:M, phân bố bậc quan hệ và tần suất cập nhật.

Ví dụ, một khóa học có 20.000 học viên trong khi phần lớn khóa khác chỉ có 10 học viên sẽ tạo tải truy vấn rất lệch. Chỉ dùng “số học viên trung bình” có thể che khuất đường truy cập nóng nhất.

## 12. Bài tập tự kiểm tra

### Bài 1. Xác định bội số và tính bắt buộc

Một ứng dụng quản lý:

- Mỗi đơn hàng phải có đúng một khách hàng; mỗi khách hàng có thể có nhiều đơn hàng.
- Mỗi tài khoản có thể có tối đa một ảnh đại diện; ảnh đại diện phải thuộc một tài khoản.
- Mỗi nhân viên có thể tham gia nhiều dự án; mỗi dự án có thể có nhiều nhân viên.

Hãy phân loại quan hệ và ghi rõ số lượng tối thiểu/tối đa cho cả hai chiều.

**Gợi ý:** Customer–Order là 1:N với Order → Customer = 1; Account–Avatar là 1:1 tùy chọn phía Avatar; Employee–Project là N:M.

### Bài 2. Chọn nơi đặt khóa ngoại

Với quan hệ một tác giả có nhiều bài viết, bạn chọn lưu **author_id** trong Post hay **post_ids** trong Author? Nếu cần tra cứu mọi Post theo author_id thường xuyên, hãy đề xuất một chỉ mục phù hợp và giải thích đâu là nguồn sự thật.

**Gợi ý:** Có thể lưu author_id trong mỗi Post; tạo chỉ mục author_id → các Post hoặc post_id để tăng tốc chiều ngược.

### Bài 3. Phát hiện ghi danh trùng

Cho danh sách:

~~~python
rows = [
    Enrollment("U-010", "C-101", "active"),
    Enrollment("U-010", "C-101", "active"),
    Enrollment("U-011", "C-101", "active"),
]
~~~

Viết hàm phát hiện cặp **(student_id, course_id)** trùng. Sau đó giải thích bạn phải thay đổi hợp đồng và khóa như thế nào nếu hệ thống cho phép học lại cùng Course ở nhiều kỳ.

**Gợi ý:** Dùng tập hợp để kiểm tra cặp đã gặp; nếu cho phép học lại, thêm thông tin kỳ/attempt vào khóa duy nhất.

### Bài 4. Giải quyết dữ liệu không nhất quán

Trong hệ thống, **Enrollments** đã xóa bản ghi U-010/C-101 nhưng chỉ mục **course_ids_by_student["U-010"]** vẫn chứa **C-101**. Hãy chỉ ra hai cách phòng ngừa lỗi:

- Một cách dựa vào cập nhật nguyên tử hoặc giao dịch.
- Một cách dựa vào snapshot bất biến và xây lại chỉ mục từ nguồn.

**Gợi ý:** Cả hai cần quy định nguồn sự thật và thời điểm công bố trạng thái đã xác thực.

### Bài 5. Quan hệ dữ liệu và tính cục bộ

Một game có một triệu entity và các nhóm thành viên. System mỗi khung hình cần tính điểm tổng của từng nhóm. Hãy so sánh:

- Theo từng entity, tra một đối tượng nhóm qua chuỗi tham chiếu.
- Lưu nhóm–entity bằng ID, gom ID theo nhóm và xử lý theo lô.

Trường hợp nào có thể có lợi về cache? Điều gì xảy ra nếu thành viên thay đổi liên tục?

**Gợi ý:** Nhóm ID theo cách truy cập có thể giảm truy cập ngẫu nhiên, nhưng chi phí cập nhật chỉ mục và cách component nằm trong bộ nhớ cũng phải được đo.

### Bài 6. Thiết kế quan hệ có thuộc tính riêng

Một học viên ghi danh khóa học với **enrolled_at**, **status**, **final_score**. Vì sao không nên mô hình hóa quan hệ này chỉ bằng một set chứa ID học viên trong Course? Hãy thiết kế bản ghi liên kết và xác định khóa duy nhất nếu mỗi học viên chỉ được ghi danh một lần.

**Gợi ý:** Enrollment là bản ghi quan hệ mang dữ liệu riêng; cặp ID học viên–khóa học có thể là khóa duy nhất khi nghiệp vụ cấm ghi danh lặp.

## Tổng kết

**1:1** giới hạn tối đa một thực thể ở mỗi chiều; **1:N** cho một phía liên kết nhiều thực thể còn mỗi thực thể ở phía N trỏ về tối đa một thực thể phía 1; **N:M** cho nhiều liên kết ở cả hai chiều và thường cần bản ghi liên kết. Mỗi dạng phải đi kèm quy tắc về **số lượng tối thiểu, định danh, tính duy nhất, toàn vẹn tham chiếu và vòng đời**.

Trong Data-Oriented Programming, hãy biểu diễn quan hệ bằng dữ liệu có hợp đồng rõ ràng, xác định một nguồn sự thật và xây chỉ mục theo truy vấn cần thiết. Tách các phép xử lý khỏi việc lưu trữ quan hệ, kiểm soát thời điểm cập nhật và công bố, rồi cân nhắc chi phí bộ nhớ, tính cục bộ, ECS và xử lý theo lô khi quy mô lớn. Chọn cách biểu diễn làm rõ nghiệp vụ trước, sau đó đo hiệu năng để điều chỉnh.
