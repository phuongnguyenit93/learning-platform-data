# Ngôn ngữ đa phong cách và lựa chọn cách tổ chức phù hợp

Trong một nền tảng học tập, một chức năng «tính tiến độ khóa học» có thể được viết bằng vòng lặp, đóng gói vào một đối tượng, biểu diễn như một chuỗi phép biến đổi dữ liệu, hoặc đặt một phần tính toán vào câu truy vấn SQL. Tất cả có thể trả cùng một kết quả, nhưng khác nhau ở **cách tổ chức trạng thái, phân chia trách nhiệm, kiểm thử, mở rộng và tương tác với hệ thống bên ngoài**.

Những ngôn ngữ như Python, JavaScript hoặc Kotlin cho phép phối hợp nhiều **phong cách lập trình** (*programming styles/paradigms*) trong cùng một chương trình. Điều đó không có nghĩa mọi phong cách đều tương đương hoặc nên kết hợp tùy tiện. Một bài toán biến đổi dữ liệu nhỏ có thể cần vài hàm thuần; một đối tượng với trạng thái và bất biến riêng có thể thích hợp cho một phiên đăng ký; còn các thao tác đọc/ghi cơ sở dữ liệu cần quan tâm giao dịch và tính nhất quán, bất kể mã được viết theo phong cách nào.

Điểm cần học không phải «phong cách nào tốt nhất», mà là **phong cách nào làm rõ quy tắc, dữ liệu và luồng điều khiển của bài toán hiện tại**, đồng thời tránh ràng buộc không cần thiết khi phần mềm phát triển.

Bài thuộc chương **Phong cách lập trình** của nền tảng khoa học máy tính. Nội dung kết nối tư duy tính toán, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp với cách chương trình vận hành trên runtime, hệ điều hành, mạng và cơ sở dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt các phong cách **mệnh lệnh**, **thủ tục**, **hướng đối tượng**, **hàm**, **khai báo** và **hướng sự kiện** ở mức khái niệm và hiện thực.
2. Giải thích vì sao một **ngôn ngữ đa phong cách** không buộc toàn bộ dự án theo một phong cách duy nhất.
3. Hiện thực cùng một quy tắc tiến độ học tập bằng vòng lặp, hàm thuần và đối tượng có hợp đồng rõ.
4. Chọn cách biểu diễn trạng thái: biến cục bộ, đối tượng có vòng đời, giá trị bất biến hoặc bản ghi bền vững trong cơ sở dữ liệu.
5. Phân biệt **phong cách lập trình** với **kiến trúc phần mềm**, **mẫu thiết kế**, **cơ chế thực thi** và **cấu trúc dữ liệu**.
6. Kết hợp tính toán thuần với I/O, sự kiện và truy vấn mà không che giấu lỗi, hiệu ứng phụ hoặc rủi ro cạnh tranh.
7. Đánh giá lựa chọn theo tính đúng, khả năng đọc, độ gắn kết, phụ thuộc, kiểm thử, hiệu năng và nhu cầu thay đổi thực tế.
8. Nhận diện lạm dụng lớp đối tượng, chuỗi hàm khó đọc, cấu hình quá tổng quát và tính khai báo giả tạo.

## 1. Một ngôn ngữ đa phong cách là gì?

**Phong cách lập trình** là một cách tổ chức cách biểu diễn bài toán và các bước tính toán. Nó thường trả lời các câu hỏi như: chương trình mô tả **cách làm** hay **kết quả cần có**; trạng thái được thay đổi ở đâu; logic nằm trong các thủ tục, hàm hay đối tượng; việc xử lý được kích hoạt bởi một lời gọi trực tiếp hay một sự kiện?

**Ngôn ngữ đa phong cách** (*multi-paradigm language*) cung cấp cú pháp, mô hình dữ liệu và cơ chế để sử dụng **nhiều cách tổ chức** trong cùng ngôn ngữ.

Ví dụ, Python có thể viết:

```python
numbers = [2, 3, 5]

# Mệnh lệnh: chỉ rõ các bước thay đổi biến.
total = 0
for n in numbers:
    total += n

# Một biểu thức gọi hàm có sẵn:
total_again = sum(numbers)

# Một phép biến đổi có dạng biểu thức:
squares = [n * n for n in numbers]

print(total, total_again, squares)  # 10 10 [4, 9, 25]
```

Đoạn mã này chưa cần lớp đối tượng, mặc dù Python hỗ trợ lớp. Dùng `sum` cũng không khiến toàn bộ ứng dụng trở thành «lập trình hàm thuần túy».

### 1.1. Các phong cách không phải những hộp hoàn toàn tách biệt

Một hàm trong chương trình hướng đối tượng có thể dùng vòng lặp. Một phương thức của đối tượng có thể là **hàm thuần đối với trạng thái đã cho**. Một callback sự kiện có thể gọi một hàm khai báo truy vấn SQL.

Vì vậy, các nhãn phong cách là **góc nhìn hữu ích**, không nhất thiết là hệ thống phân loại loại trừ lẫn nhau.

### 1.2. Không phải cú pháp ngắn hơn là phong cách tốt hơn

Một biểu thức duy nhất chứa nhiều phép biến đổi có thể ngắn nhưng khó kiểm tra hơn ba bước được đặt tên rõ. Ngược lại, việc viết một lớp với mười phương thức cho một phép cộng đơn giản có thể làm tăng số nơi phải tìm hiểu. **Mục tiêu là làm rõ cấu trúc tính toán**, không phải giảm dòng mã bằng mọi giá.

## 2. Bản đồ các phong cách chủ yếu

| Phong cách | Tập trung vào | Dấu hiệu thường gặp | Ưu điểm khi phù hợp | Cần thận trọng |
| --- | --- | --- | --- | --- |
| **Mệnh lệnh (imperative)** | *Làm như thế nào?* | Gán biến, `if`, `for`, `while` | Luồng thao tác rõ, trực tiếp | Trạng thái rải rác, khó theo dõi |
| **Thủ tục (procedural)** | Tổ chức các bước thành thủ tục/hàm | Hàm nhận đầu vào, gọi hàm con | Dễ phân rã công việc | Hàm quá dài, phụ thuộc toàn cục |
| **Hướng đối tượng (OOP)** | Thực thể có trạng thái và hành vi | Lớp, đối tượng, phương thức | Gom bất biến và vòng đời liên quan | Lớp giả tạo, hệ phân cấp sâu |
| **Hàm (functional)** | Tính toán qua hàm, giảm thay đổi trạng thái | Hàm thuần, giá trị bất biến, `map`/`filter` | Dễ lập luận và kiểm thử | Sao chép dữ liệu, pipeline khó đọc |
| **Khai báo (declarative)** | *Muốn kết quả/quan hệ gì?* | SQL, biểu thức quy tắc | Giảm việc mô tả cơ chế thực hiện | Chi phí thực thi bị che; ngữ nghĩa phải rõ |
| **Hướng sự kiện (event-driven)** | Xử lý khi có sự kiện | Handler, callback, queue | Phù hợp giao diện, I/O và tác vụ bất đồng bộ | Khó theo dõi thời gian, trùng/lệch thứ tự sự kiện |

Một số mô hình như **logic programming**, **reactive programming**, **dataflow programming** hoặc **data-oriented programming** làm phong phú bức tranh. Không cần học mọi mô hình trước khi giải quyết bài toán căn bản; điều quan trọng là nhận ra **trách nhiệm và luồng dữ liệu**.

### 2.1. Phong cách không đồng nhất với ngôn ngữ

Python hỗ trợ OOP nhưng không bắt buộc tạo lớp. JavaScript có đối tượng, hàm bậc nhất và mô hình xử lý sự kiện. Java có lớp và đồng thời hỗ trợ biểu thức lambda, stream, và nhiều kiểu tổ chức khác. SQL thiên về khai báo quan hệ, nhưng hệ quản trị có thể cho phép thủ tục, trigger hoặc các mở rộng mệnh lệnh.

Không nên khẳng định «ngôn ngữ X chỉ có phong cách Y» chỉ dựa vào những ví dụ phổ biến.

## 3. Phong cách mệnh lệnh: mô tả tuần tự các thay đổi trạng thái

**Lập trình mệnh lệnh** (*imperative programming*) biểu diễn chương trình như các thao tác làm thay đổi trạng thái qua thời gian. Ta viết cách tính **từng bước**.

Giả sử một học viên có các ID bài bắt buộc và đã hoàn thành. Ta muốn tính **số bài bắt buộc đã hoàn thành**, không đếm bài ngoài tập yêu cầu.

```python
required_ids = [71, 72, 73]
completed_ids = {71, 73, 99}

done = 0
for lesson_id in required_ids:
    if lesson_id in completed_ids:
        done += 1

print(done)  # 2
```

Biến `done` thay đổi theo vòng lặp. Đối với người mới học, việc nhìn từng bước có thể rất trực quan.

### 3.1. Điều kiện đúng phụ thuộc giả định dữ liệu

Ví dụ trên ngầm giả định `required_ids` không có ID lặp. Nếu danh sách bắt buộc là `[71,71,72]`, phép đếm có thể tính bài 71 hai lần, trái với hợp đồng «mỗi bài chỉ tính một lần».

Nếu mục tiêu là **đếm ID bài học phân biệt**, cần chuẩn hóa thành tập:

```python
required_ids = {71, 72, 73}
completed_ids = {71, 73, 99}

done = 0
for lesson_id in required_ids:
    if lesson_id in completed_ids:
        done += 1

print(done)  # 2
```

**Phong cách lập trình không tự bảo đảm tính đúng của mô hình dữ liệu.** Cấu trúc `set` và hợp đồng duy nhất mới giúp làm rõ ý nghĩa «một bài học».

### 3.2. Bất biến vòng lặp

Sau khi xử lý `k` phần tử đầu tiên của tập đã duyệt, `done` bằng **số phần tử thuộc `completed_ids` trong phần đã xử lý**. Bất biến:

- Đúng lúc đầu: chưa xét phần tử nào, `done=0`.
- Được duy trì: gặp bài đã xong thì tăng một, chưa xong thì giữ nguyên.
- Đúng lúc kết thúc: mọi bài bắt buộc đã được xét.

Tư duy bất biến giúp chứng minh tính đúng của đoạn mã mệnh lệnh thay vì chỉ thử vài trường hợp.

### 3.3. Mệnh lệnh không có nghĩa luôn có tác động phụ bên ngoài

Thay đổi một **biến cục bộ** như `done` không đồng nghĩa ghi cơ sở dữ liệu hay thay đổi đối tượng do nơi gọi sở hữu. Một hàm có thể dùng nhiều câu lệnh mệnh lệnh bên trong nhưng vẫn cho cùng kết quả trên cùng đầu vào và không tạo tác động phụ quan sát được.

## 4. Phong cách thủ tục: phân chia công việc thành những hàm có hợp đồng

**Lập trình thủ tục** (*procedural programming*) tổ chức tính toán thành các thủ tục/hàm để mỗi đơn vị làm một công việc có tên rõ.

```python
def count_completed_required(
    required_ids: set[int],
    completed_ids: set[int],
) -> int:
    count = 0
    for lesson_id in required_ids:
        if lesson_id in completed_ids:
            count += 1
    return count


def completion_ratio(
    required_ids: set[int],
    completed_ids: set[int],
) -> float | None:
    if not required_ids:
        return None
    count = count_completed_required(required_ids, completed_ids)
    return count / len(required_ids)


print(completion_ratio({71, 72, 73}, {71, 73}))  # 0.6666666666666666
print(completion_ratio(set(), set()))             # None
```

Ở đây, `count_completed_required` chịu trách nhiệm **đếm**, còn `completion_ratio` chịu trách nhiệm **quy tắc tỷ lệ**. Trả `None` khi không có bài bắt buộc là **quy ước của ví dụ**, không phải giá trị toán học của `0/0`.

### 4.1. Vì sao không gom mọi bước vào một hàm?

Khi một hàm vừa truy vấn CSDL, vừa đếm bài, phân quyền, định dạng JSON và gửi thông báo, khó kiểm thử phần tính mà không cần cả hệ thống bên ngoài.

Chia thành hàm có nghĩa giúp:

- Đặt tên cho các bước thuật toán.
- Viết tiền điều kiện và hậu điều kiện.
- Kiểm tra độc lập từng phép xử lý.
- Thay cách lưu dữ liệu mà không đổi công thức tính.

Nhưng cũng không nên tạo một hàm riêng cho mỗi toán tử `+` hoặc `in` nếu điều đó không giúp thêm ý nghĩa.

### 4.2. Thủ tục và mệnh lệnh thường phối hợp

Đoạn mã trong `count_completed_required` là một **hàm thủ tục** có **vòng lặp mệnh lệnh**. Đó là sự kết hợp bình thường, không phải hai phong cách loại trừ nhau.

## 5. Phong cách hàm: nhấn mạnh phép biến đổi, hạn chế trạng thái chia sẻ

**Lập trình hàm** (*functional programming*) coi hàm và phép kết hợp hàm là công cụ tổ chức cốt lõi. Nhiều cách tiếp cận lập trình hàm nhấn mạnh:

- **Hàm thuần** (*pure function*) khi có thể.
- **Giá trị bất biến** thay vì sửa một đối tượng được chia sẻ.
- **Hàm bậc cao** nhận hoặc trả hàm.
- **Biến đổi dữ liệu theo biểu thức**.
- **Tính trong suốt tham chiếu** (*referential transparency*) trong những phần được thiết kế thuần.

### 5.1. Cùng bài toán bằng phép toán tập hợp

```python
def completion_ratio_functional(
    required_ids: frozenset[int],
    completed_ids: frozenset[int],
) -> float | None:
    if not required_ids:
        return None
    return len(required_ids & completed_ids) / len(required_ids)


required = frozenset({71, 72, 73})
completed = frozenset({71, 73, 99})
print(completion_ratio_functional(required, completed))
# 0.6666666666666666
```

`frozenset` là tập không thể thêm/xóa phần tử sau khi tạo. Hàm không sửa đối số, không có I/O và chỉ tính từ dữ liệu đầu vào, vì vậy thuận lợi cho kiểm thử và lập luận.

Nhưng **việc dùng `frozenset` không biến cả chương trình thành thuần túy**: nơi gọi vẫn có thể đọc mạng hoặc ghi CSDL. Tính thuần là thuộc tính của một phép tính và môi trường phụ thuộc cụ thể, không phải một nhãn gắn cứng cho mọi dòng của dự án.

### 5.2. Hàm bậc cao với `map` và `filter`

```python
scores = [32, 74, 51, 90]


def is_passing(score: int) -> bool:
    return score >= 50


passing = list(filter(is_passing, scores))
doubled = list(map(lambda score: score * 2, passing))

print(passing)  # [74, 51, 90]
print(doubled)  # [148, 102, 180]
```

Trong Python, biểu thức danh sách thường dễ đọc tương đương:

```python
passing = [score for score in scores if score >= 50]
doubled = [score * 2 for score in passing]
```

Hai dạng cùng có thể truyền đạt **biến đổi dữ liệu**, nhưng không nên kết luận dạng dùng `map`/`filter` luôn nhanh hơn hoặc «chuẩn hàm» hơn cho mọi bài toán. Hãy chọn cách rõ với người đọc và phù hợp yêu cầu thực tế.

### 5.3. Tác động phụ của callback làm phức tạp phép biến đổi

```python
events: list[int] = []


def record_and_double(value: int) -> int:
    events.append(value)  # Tác động phụ quan sát được.
    return value * 2
```

Truyền `record_and_double` vào `map` không khiến nó trở thành hàm thuần. Callback vẫn sửa `events`. **Cú pháp hàm bậc cao không tự bảo đảm không có tác động phụ.**

### 5.4. Đánh đổi của bất biến

Nếu cần tạo một danh sách mới dài `n` thay vì chỉnh một danh sách hiện có, thao tác sao chép có thể tốn `O(n)` thời gian và bộ nhớ. Một số cấu trúc bền vững (*persistent data structures*) chia sẻ cấu trúc để giảm chi phí sao chép, nhưng không nên tự cho rằng Python `list` hoặc `dict` thường có tính chia sẻ cấu trúc như vậy.

Phong cách hàm có lợi cho tính dự đoán, nhưng **bộ nhớ và chi phí phân bổ đối tượng** vẫn cần được phân tích.

## 6. Phong cách hướng đối tượng: trạng thái, hành vi và bất biến

**Lập trình hướng đối tượng** (*object-oriented programming, OOP*) thường tổ chức phần mềm quanh những **đối tượng có định danh/trạng thái** và các **phương thức** thao tác trên trạng thái ấy.

Không phải dữ liệu nào cũng nên thành đối tượng có phương thức. OOP có ích khi cần **quản lý một thực thể có vòng đời và các bất biến**.

### 6.1. Mô hình một phiên học có trạng thái

Ví dụ một phiên học có tập bài bắt buộc và một tập ID đã hoàn thành. Các phương thức bảo đảm **không ghi nhận một bài ngoài danh sách bắt buộc**:

```python
class StudySession:
    def __init__(self, required_ids: set[int]) -> None:
        self._required = frozenset(required_ids)
        self._completed: set[int] = set()

    def complete(self, lesson_id: int) -> None:
        if lesson_id not in self._required:
            raise ValueError("Bài học không thuộc phiên này")
        self._completed.add(lesson_id)

    def ratio(self) -> float | None:
        if not self._required:
            return None
        return len(self._completed) / len(self._required)

    def completed_ids(self) -> frozenset[int]:
        return frozenset(self._completed)


session = StudySession({71, 72, 73})
session.complete(71)
session.complete(73)
session.complete(73)  # Set không tăng vì trùng ID.

print(session.ratio())          # 0.6666666666666666
print(session.completed_ids())  # frozenset({71, 73})
```

Ở đây:

- `StudySession` có **trạng thái cần duy trì** giữa nhiều lời gọi.
- `complete` là một thao tác thay đổi trạng thái với **tiền điều kiện**.
- `ratio` là phép đọc suy ra từ trạng thái hiện tại.
- `completed_ids` trả bản xem bất biến, tránh để nơi gọi vô tình sửa trực tiếp tập nội bộ.

### 6.2. Dấu gạch dưới không phải bảo mật hoặc đóng gói tuyệt đối

Trong Python, tên `_required` và `_completed` là **quy ước nội bộ**, không phải cơ chế chặn truy cập tuyệt đối. Mã Python khác vẫn có thể truy cập chúng. Đóng gói ở đây là **hợp đồng cộng tác**; các quy tắc quan trọng về quyền và dữ liệu bền vững cần bảo đảm ở đúng tầng.

### 6.3. Đối tượng có trạng thái không tự an toàn khi đồng thời

Hai tác vụ cùng gọi phương thức trên một đối tượng mutable có thể cần cơ chế đồng bộ, tùy runtime và thao tác. Việc dùng lớp hoặc đặt dấu gạch dưới trước tên trường **không tạo bảo đảm nguyên tử cho toàn bộ chuỗi nghiệp vụ**.

Với đăng ký khóa học cần duy nhất giữa nhiều tiến trình, vẫn cần ràng buộc/giao dịch ở nguồn dữ liệu bền vững.

### 6.4. Khi nào OOP trở thành gánh nặng?

Ví dụ:

```python
class AddTwoNumbersManager:
    def execute(self, a: int, b: int) -> int:
        return a + b
```

Nếu không có trạng thái, vòng đời, giao diện thay thế hay bất biến cần quản lý, một hàm `add(a,b)` đơn giản có thể dễ hiểu hơn. **Một lớp không tự làm phép toán trở nên «chuyên nghiệp» hơn.**

## 7. OOP và phong cách hàm có thể phối hợp

Một cách phối hợp hữu ích là:

- Đối tượng chịu trách nhiệm **quản lý trạng thái và bất biến**.
- Các hàm thuần chịu trách nhiệm **tính toán từ dữ liệu đã chuẩn hóa**.

```python
def count_done(
    required: frozenset[int],
    completed: frozenset[int],
) -> int:
    return len(required & completed)


class ProgressTracker:
    def __init__(self, required: set[int]) -> None:
        self._required = frozenset(required)
        self._completed: set[int] = set()

    def complete(self, lesson_id: int) -> None:
        if lesson_id not in self._required:
            raise ValueError("Bài học không thuộc khóa")
        self._completed.add(lesson_id)

    def count(self) -> int:
        return count_done(self._required, frozenset(self._completed))
```

Ở cách này, phép giao tập được kiểm thử độc lập. Đối tượng vẫn nắm vòng đời của phiên học. Nếu nguồn dữ liệu sau này chuyển từ bộ nhớ sang cơ sở dữ liệu, **quy tắc đếm** không nhất thiết phải đổi.

### 7.1. OOP không bắt buộc dùng kế thừa

Không phải cứ có hai loại tài khoản học viên/giảng viên thì phải xây cây kế thừa sâu. Trong nhiều trường hợp, **thành phần hợp thành** (*composition*) và một tập giao diện hẹp dễ kiểm soát hơn.

Ví dụ, khả năng «gửi thông báo» có thể được truyền vào một đối tượng dịch vụ như một phụ thuộc, thay vì tạo nhiều lớp con chỉ để đổi cách gửi email/thông báo đẩy.

### 7.2. Bất biến ở đối tượng khác bất biến của dữ liệu bền vững

Một `ProgressTracker` trong bộ nhớ có thể từ chối ID sai, nhưng khi một người dùng mở nhiều phiên hoặc có nhiều máy chủ, đối tượng này không tự điều phối mọi bản sao. **Cơ sở dữ liệu và các ràng buộc của nó vẫn là nguồn sự thật** cho dữ liệu phải bền vững.

## 8. Phong cách khai báo: mô tả điều kiện kết quả thay vì tự duyệt mọi phần tử

**Lập trình khai báo** (*declarative programming*) tập trung mô tả **điều kiện hoặc quan hệ mà kết quả cần thỏa mãn**, trong khi một thành phần thực thi chọn cách thực hiện.

SQL là ví dụ thường gặp: ta viết **những hàng và cột cần trả về**, không phải tự viết vòng lặp đọc từng trang dữ liệu và lựa chọn chỉ mục.

### 8.1. Tính số bài học hoàn thành bằng SQL

Giả sử các bảng:

```sql
CREATE TABLE lesson (
    id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL,
    required BOOLEAN NOT NULL
);

CREATE TABLE completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    PRIMARY KEY (learner_id, lesson_id),
    FOREIGN KEY (lesson_id) REFERENCES lesson(id)
);
```

Trong ví dụ, mỗi cặp `(learner_id, lesson_id)` xuất hiện tối đa một lần. Muốn đếm bài **bắt buộc của khóa 7** và những bài học viên 101 đã hoàn thành:

```sql
SELECT
    COUNT(l.id) AS total_required,
    COUNT(c.lesson_id) AS completed_required
FROM lesson AS l
LEFT JOIN completion AS c
    ON c.lesson_id = l.id
   AND c.learner_id = 101
WHERE l.course_id = 7
  AND l.required = TRUE;
```

Ở đây:

- `WHERE` chọn bài thuộc khóa 7 và bắt buộc.
- `LEFT JOIN` giữ cả bài bắt buộc chưa hoàn thành.
- Điều kiện `c.learner_id = 101` nằm trong `ON` để không làm mất bài chưa hoàn thành.
- `COUNT(c.lesson_id)` bỏ qua `NULL` ở phía không khớp, nên đếm số bài đã hoàn thành.
- Khóa chính ghép của `completion` ngăn bản ghi hoàn thành trùng cho cùng một học viên và bài.

Với tập bài bắt buộc rỗng, hai số đếm đều bằng 0. **Không thể tự chia 0/0**; tầng nghiệp vụ phải quy định trả `NULL`, không có tỷ lệ, hay giá trị khác.

### 8.2. SQL không loại bỏ chi phí thực thi

Một câu truy vấn ngắn vẫn có thể:

- Quét rất nhiều hàng.
- Dùng chỉ mục hoặc bỏ qua chỉ mục.
- Tạo bảng tạm, sắp xếp dữ liệu.
- Chờ khóa/giao dịch hoặc truy cập đĩa.

**Cú pháp khai báo không có nghĩa thuật toán bên dưới có chi phí hằng số.** Cần dùng cơ chế xem kế hoạch thực thi và phép đo phù hợp với hệ quản trị.

### 8.3. SQL và Python có ranh giới ngữ nghĩa khác nhau

Trong SQL:

- `NULL` có ngữ nghĩa logic riêng, thường liên quan **logic ba giá trị**.
- Kết quả không có `ORDER BY` không được bảo đảm thứ tự.
- `JOIN` có thể nhân số hàng nếu dữ liệu liên quan theo 1:N.
- Toàn vẹn và giao dịch thuộc cơ chế lưu trữ, không phải chi tiết của vòng lặp Python.

Không nên viết lại SQL thành vòng lặp Python chỉ vì quen phong cách mệnh lệnh, nếu DB có thể xử lý tập dữ liệu tại chỗ hiệu quả và đúng hợp đồng.

## 9. Biểu thức khai báo cũng xuất hiện trong ngôn ngữ đa phong cách

Khai báo không chỉ giới hạn ở SQL. Nhiều ngôn ngữ cho phép biểu diễn **muốn chọn dữ liệu nào** bằng các biểu thức gần với câu hỏi nghiệp vụ:

```python
scores = [
    {"learner": 101, "score": 80},
    {"learner": 102, "score": 45},
    {"learner": 103, "score": 92},
]

passing_ids = [
    row["learner"]
    for row in scores
    if row["score"] >= 50
]

print(passing_ids)  # [101, 103]
```

Biểu thức trên nói «lấy ID của những hàng có điểm đạt», trong khi vòng lặp tường minh sẽ phải tạo list, kiểm tra, rồi `append`.

### 9.1. Độ khai báo là một phổ, không phải công tắc

List comprehension vẫn có **ngữ nghĩa thực thi cụ thể** của Python; chương trình không được trao cho một optimizer SQL quyết định dùng chỉ mục nào. Nó chỉ có cách diễn đạt nhấn mạnh **kết quả của phép biến đổi** hơn từng lệnh cập nhật.

Vì vậy, đừng gắn nhãn «khai báo» rồi suy rằng mọi phép tính đều được hệ thống tự tối ưu.

### 9.2. Tránh nhồi tác động phụ vào biểu thức

Nếu biểu thức comprehension gọi một hàm ghi CSDL hoặc gửi email, việc đánh giá dữ liệu có thể gây nhiều tác động phụ. Cú pháp ngắn có thể che giấu **thứ tự và số lần tác động**; những thao tác đó nên được đặt ở nơi có trách nhiệm rõ, nhất là khi lỗi giữa chừng.

## 10. Phong cách hướng sự kiện: chương trình phản ứng với điều đã xảy ra

**Lập trình hướng sự kiện** (*event-driven programming*) tổ chức hành vi quanh các sự kiện như:

- Người dùng nhấn nút «Đánh dấu hoàn thành».
- Máy chủ nhận một HTTP request.
- Bộ hẹn giờ kích hoạt.
- Hàng đợi chuyển tới một thông điệp.
- Một kết nối mạng đã có dữ liệu để đọc.

Hệ thống đăng ký **handler/callback** để xử lý những loại sự kiện đó.

### 10.1. Mô hình minh họa

```mermaid
flowchart LR
    A["Học viên nhấn Hoàn thành"] --> B["Handler xác thực yêu cầu"]
    B --> C["Dịch vụ cập nhật kết quả"]
    C --> D["Cơ sở dữ liệu"]
    C --> E["Phát sự kiện LessonCompleted nếu thành công"]
    E --> F["Consumer cập nhật thống kê"]
    E --> G["Consumer gửi thông báo"]
```

Sơ đồ minh họa **ranh giới trách nhiệm**, không đảm bảo tự động rằng ghi DB và phát sự kiện đã là một thao tác nguyên tử. Nếu giao dịch DB thành công nhưng phát sự kiện thất bại, hệ thống cần cơ chế bảo đảm phù hợp với yêu cầu nhất quán.

### 10.2. Một event handler Python đơn giản

```python
from collections.abc import Callable


handlers: dict[str, list[Callable[[dict], None]]] = {}


def subscribe(event_name: str, handler: Callable[[dict], None]) -> None:
    handlers.setdefault(event_name, []).append(handler)


def emit(event_name: str, payload: dict) -> None:
    for handler in handlers.get(event_name, []):
        handler(payload)


received: list[int] = []
subscribe(
    "lesson_completed",
    lambda event: received.append(event["lesson_id"]),
)

emit("lesson_completed", {"lesson_id": 71})
print(received)  # [71]
```

Đây là **bộ phát sự kiện trong bộ nhớ, chạy đồng bộ trong một tiến trình**, không phải message broker bền vững. Nếu handler phát sinh ngoại lệ, đoạn `emit` sẽ dừng tại đó trừ khi có chính sách xử lý. Nó cũng không tự lưu, retry hay phát sang tiến trình khác.

### 10.3. Hướng sự kiện không đồng nghĩa luôn bất đồng bộ

Trong ví dụ, `emit` gọi handler **ngay lập tức** theo vòng lặp. Một framework khác có thể lên lịch callback vào event loop, tạo tác vụ hoặc gửi thông điệp đến hàng đợi từ xa.

**Sự kiện** mô tả cách kích hoạt và giao tiếp, còn **bất đồng bộ/đồng thời** mô tả cơ chế thực thi. Hai khái niệm liên quan nhưng không trùng nhau.

## 11. Bất đồng bộ và concurrency: chọn theo I/O, không theo sở thích cú pháp

Trong một dịch vụ mạng, phần lớn thời gian một tác vụ có thể là **chờ I/O**: kết nối cơ sở dữ liệu, đọc tệp, gọi API bên ngoài. Phong cách bất đồng bộ có thể giúp một luồng thực thi **tiến hành công việc khác trong khi chờ**.

### 11.1. Ví dụ với `async` và `await`

```python
import asyncio


async def load_score(learner_id: int) -> tuple[int, int]:
    # Mô phỏng một thao tác chờ I/O, không phải truy vấn thật.
    await asyncio.sleep(0.01)
    return learner_id, 80


async def load_many_scores(ids: list[int]) -> list[tuple[int, int]]:
    tasks = [load_score(learner_id) for learner_id in ids]
    return await asyncio.gather(*tasks)


result = asyncio.run(load_many_scores([101, 102, 103]))
print(result)  # [(101, 80), (102, 80), (103, 80)]
```

Trong ví dụ, `asyncio.gather` lên lịch các coroutine đồng thời theo cơ chế event loop. Nó **không tự làm phép tính CPU nặng chạy song song trên nhiều lõi CPU**. Với I/O bất đồng bộ thực, mức hiệu quả phụ thuộc thư viện/driver có hỗ trợ await không bị chặn hay không.

### 11.2. Không dùng `time.sleep` để giả làm thao tác bất đồng bộ

Trong coroutine chạy trên một event loop, gọi trực tiếp một hàm **chặn** như `time.sleep` có thể làm event loop không xử lý công việc khác trong thời gian ngủ. `await asyncio.sleep(...)` nhường quyền thực thi theo cơ chế event loop.

Một thư viện đồng bộ vẫn có thể chặn dù được gọi bên trong `async def`. **Từ khóa `async` không tự biến mọi lời gọi bên trong thành không chặn.**

### 11.3. Concurrent không mặc nhiên đúng với trạng thái chung

Hai tác vụ cùng cập nhật một bộ đếm hoặc một bản ghi DB có thể gặp **race condition**. Phong cách hàm thuần làm giảm một số vấn đề vì tránh trạng thái chia sẻ mutable, nhưng không giải quyết mọi vấn đề cạnh tranh tại nguồn dữ liệu ngoài.

Để đảm bảo tính duy nhất và giao dịch trên nhiều tiến trình, cần cơ chế tại **cơ sở dữ liệu, hàng đợi hoặc dịch vụ** tương ứng.

### 11.4. Khi nào nên giữ xử lý đồng bộ?

Với một chương trình dòng lệnh ngắn, ít kết nối mạng và không có yêu cầu phục vụ đồng thời, mã đồng bộ có thể dễ đọc, dễ gỡ lỗi hơn. Chỉ chuyển sang async khi có **năng lực I/O và nhu cầu đồng thời thật**, hoặc framework ứng dụng yêu cầu.

## 12. Phong cách và cấu trúc dữ liệu: chọn đúng biểu diễn trước khi chọn cú pháp

Một vòng lặp có thể tệ vì dùng danh sách để tra cứu lặp lại, không phải vì nó «mệnh lệnh». Một biểu thức hàm có thể hiệu quả nếu dùng tập hợp, cũng có thể rất chậm nếu tính lại cùng dữ liệu nhiều lần.

### 12.1. Bài toán kiểm tra nhiều ID

Cho `n` ID đăng ký và `m` ID cần kiểm tra:

```python
def membership_list(
    registered_ids: list[int],
    query_ids: list[int],
) -> list[bool]:
    return [item in registered_ids for item in query_ids]


def membership_set(
    registered_ids: list[int],
    query_ids: list[int],
) -> list[bool]:
    registered = set(registered_ids)
    return [item in registered for item in query_ids]
```

Theo mô hình thao tác đơn giản:

- Với list, mỗi lần tìm có thể tốn `O(n)`, tổng `O(mn)`.
- Với hash set, xây tập thường `O(n)` trung bình và tra `m` lần `O(m)` trung bình, tổng `O(n+m)`; tốn thêm bộ nhớ `O(n)`.

Cả hai hàm đều được viết **dạng comprehension**, nhưng chênh lệch lớn đến từ **cấu trúc dữ liệu và thuật toán**.

### 12.2. Cùng một tập ID nhưng ba nhu cầu khác nhau

| Nhu cầu | Cấu trúc phù hợp thường gặp |
| --- | --- |
| Kiểm tra thành viên nhanh | `set` |
| Giữ thứ tự bài học do tác giả quy định | `list` có thứ tự rõ |
| Tra hồ sơ theo ID | `dict` từ ID tới bản ghi |
| Đếm số lần sự kiện xảy ra | `Counter` hoặc map từ ID tới tần suất |
| Dữ liệu đăng ký bền vững nhiều người dùng | Bảng liên kết có khóa và ràng buộc |

Lựa chọn dữ liệu sai có thể khiến **mọi phong cách** đều cho kết quả sai: dùng set để lưu lịch sử nhiều lượt đăng ký sẽ làm mất tần suất, còn dùng list để thay cho ràng buộc duy nhất trong DB sẽ không chống được chèn đồng thời.

## 13. Chọn cách tổ chức trạng thái theo vòng đời

Một cách phân loại hữu ích là xem **trạng thái sống trong bao lâu** và **có ai cùng quan sát nó**.

### 13.1. Trạng thái tạm thời trong một hàm

```python
def count_positive(values: list[int]) -> int:
    count = 0
    for value in values:
        if value > 0:
            count += 1
    return count
```

Biến `count` chỉ cần tồn tại trong lần gọi. Dùng vòng lặp và biến cục bộ là giải pháp rõ, không cần đối tượng có vòng đời riêng.

### 13.2. Trạng thái giữa nhiều thao tác trên một thực thể

Nếu một trò chơi bài học phải ghi nhận lần lượt các hành động trên **một phiên**, đối tượng có phương thức kiểm tra bất biến có thể thích hợp:

```python
class QuizAttempt:
    def __init__(self, question_count: int) -> None:
        if question_count < 0:
            raise ValueError("Số câu không được âm")
        self._question_count = question_count
        self._submitted: set[int] = set()

    def submit(self, question_index: int) -> None:
        if not 0 <= question_index < self._question_count:
            raise ValueError("Chỉ số câu hỏi không hợp lệ")
        self._submitted.add(question_index)

    def submitted_count(self) -> int:
        return len(self._submitted)
```

Trạng thái `_submitted` có vòng đời cùng lần làm bài. Đặt thao tác hợp lệ gần dữ liệu có thể làm rõ bất biến «không nộp chỉ số ngoài phạm vi».

### 13.3. Trạng thái chia sẻ và bền vững

Nếu học viên đăng nhập từ hai thiết bị, trạng thái phải tồn tại qua các request và có cơ chế phối hợp cập nhật. **Một đối tượng Python trong bộ nhớ không đủ**; có thể cần CSDL, giao dịch, phiên bản bản ghi hoặc các cơ chế đồng bộ.

### 13.4. Sơ đồ chọn nơi đặt trạng thái

```mermaid
flowchart TD
    A["Trạng thái cần quản lý"] --> B{"Chỉ dùng trong một lần tính?"}
    B -- "Có" --> C["Biến cục bộ / hàm thuần"]
    B -- "Không" --> D{"Gắn với một thực thể hoặc phiên?"}
    D -- "Có" --> E["Đối tượng với bất biến rõ"]
    D -- "Không" --> F["Xem lại phạm vi sở hữu dữ liệu"]
    E --> G{"Cần lưu qua nhiều request/máy?"}
    G -- "Có" --> H["Kho dữ liệu bền vững và giao dịch"]
    G -- "Không" --> I["Trạng thái trong phiên có thể đủ"]
    F --> H
```

Đây là khung tư duy, không phải thuật toán quyết định bắt buộc. Một ứng dụng có thể dùng **hàm thuần trên bản ghi bất biến được đọc từ DB** mà không cần một đối tượng trạng thái dài hạn.

## 14. Tách phần tính thuần khỏi I/O và hiệu ứng phụ

Một ứng dụng học tập có thể phối hợp nhiều phong cách qua **ranh giới rõ ràng**:

1. Nhận HTTP request và xác thực quyền.
2. Đọc dữ liệu từ CSDL.
3. Tính tiến độ trên dữ liệu đã chuẩn hóa.
4. Tạo kết quả JSON.
5. Gửi response hoặc lưu một cập nhật theo giao dịch.

```mermaid
flowchart LR
    A["Handler HTTP / sự kiện"] --> B["Repository: I/O CSDL"]
    B --> C["Hàm domain thuần"]
    C --> D["Định dạng JSON"]
    D --> E["Response / sự kiện tiếp theo"]
```

### 14.1. Hạt nhân thuần

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Progress:
    completed: int
    total: int
    rate: float | None


def compute_progress(
    required: frozenset[int],
    completed: frozenset[int],
) -> Progress:
    total = len(required)
    done = len(required & completed)
    rate = None if total == 0 else done / total
    return Progress(completed=done, total=total, rate=rate)


result = compute_progress(
    frozenset({71, 72, 73}),
    frozenset({71, 73, 99}),
)
print(result)  # Progress(completed=2, total=3, rate=0.6666666666666666)
```

Hàm `compute_progress` không gọi mạng, không ghi DB và không cần framework. Với hai tập đầu vào giống nhau, nó trả dữ liệu tương đương.

### 14.2. Lớp ứng dụng điều phối I/O

```python
from collections.abc import Callable


def load_progress(
    learner_id: int,
    course_id: int,
    fetch_ids: Callable[[int, int], tuple[set[int], set[int]]],
) -> Progress:
    if type(learner_id) is not int or learner_id <= 0:
        raise ValueError("learner_id không hợp lệ")
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("course_id không hợp lệ")

    required, completed = fetch_ids(learner_id, course_id)
    return compute_progress(frozenset(required), frozenset(completed))


def fake_fetch_ids(
    learner_id: int, course_id: int
) -> tuple[set[int], set[int]]:
    return {71, 72, 73}, {71, 73}


print(load_progress(101, 7, fake_fetch_ids))
```

`fetch_ids` là một phụ thuộc được truyền vào. Trong kiểm thử, ta dùng dữ liệu giả; trong ứng dụng thật, có thể cung cấp hàm truy vấn CSDL.

Điều này **không đồng nghĩa** tất cả ứng dụng phải có DI container, repository framework hoặc lớp trừu tượng phức tạp. Một callback hẹp có thể là đủ cho nhu cầu đang có.

### 14.3. Quyền truy cập không thuộc phép tính toán học

`load_progress` minh họa kiểm tra ID dương, nhưng chưa xác thực **người gọi có quyền xem dữ liệu học viên hay không**. API thực phải xác thực và phân quyền trước khi trả dữ liệu. Hàm thuần giúp tách tính toán, **không thay thế bảo mật**.

## 15. Phong cách xử lý lỗi và hợp đồng kết quả

Một lựa chọn cách tổ chức quan trọng là **lỗi xuất hiện ở đâu và được truyền đi thế nào**.

### 15.1. Ngoại lệ cho đầu vào không hợp lệ

```python
def ratio(done: int, total: int) -> float | None:
    if type(done) is not int or type(total) is not int:
        raise TypeError("Cần số nguyên")
    if not 0 <= done <= total:
        raise ValueError("Yêu cầu 0 <= done <= total")
    if total == 0:
        return None
    return done / total
```

Trong ví dụ:

- Dữ liệu sai kiểu hoặc vi phạm miền là **lỗi hợp đồng**.
- Tổng bằng 0 là **tình huống hợp lệ**, được biểu diễn bằng `None` theo quy ước.

Không nên trả `0.0` cho mọi lỗi chỉ vì muốn có một kiểu kết quả đơn giản: số 0 có thể bị hiểu là **tiến độ thực bằng 0%**.

### 15.2. Kiểu kết quả tường minh

Một số thiết kế sử dụng **kiểu tổng** như `Result[Value, Error]` để biểu diễn «thành công hoặc lỗi» bằng giá trị thay vì ném ngoại lệ. Trong Python có thể minh họa rất đơn giản:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Ok:
    value: int


@dataclass(frozen=True)
class Err:
    message: str


def parse_nonnegative_int(text: str) -> Ok | Err:
    try:
        value = int(text)
    except ValueError:
        return Err("Không phải số nguyên")
    if value < 0:
        return Err("Không được âm")
    return Ok(value)
```

Ví dụ chỉ minh họa hai nhánh kết quả **thành công** và **lỗi**. Nếu nhiều phép xử lý thực sự có cùng hợp đồng, kiểu kết quả có thể được tổng quát hóa; không cần xây framework chỉ để bao bọc một phép phân tích số nguyên.

### 15.3. Không nên chọn một phong cách lỗi cho toàn bộ hệ thống bằng thói quen

Lỗi I/O có thể cần retry; lỗi quyền truy cập cần phản hồi từ chối; lỗi validation cần thông điệp rõ; lỗi do lập trình cần được phát hiện và sửa. Dùng exception hay giá trị kết quả là **quyết định thiết kế theo hợp đồng**, không chỉ theo phong cách lập trình ưa thích.

## 16. Cạnh tranh, idempotency và giao dịch: phong cách không thay ràng buộc

Giả sử hai thiết bị đồng thời đánh dấu hoàn thành bài 71 cho học viên 101. Một lớp Python giữ `set` có thể loại trùng trong một tiến trình, nhưng không thể tự bảo đảm duy nhất giữa **hai máy chủ**.

### 16.1. Ràng buộc bền vững ở DB

```sql
CREATE TABLE completion (
    learner_id BIGINT NOT NULL,
    lesson_id BIGINT NOT NULL,
    completed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (learner_id, lesson_id)
);
```

Khóa chính ghép bảo đảm **mỗi cặp học viên–bài học có tối đa một hàng** trong bảng, kể cả khi các thao tác ghi cạnh tranh được hệ quản trị xử lý.

Nhưng nếu nghiệp vụ cần lưu **mọi lần học lại**, một hàng cho một cặp không còn phù hợp. Khi ấy cần mô hình sự kiện/lượt học với định danh riêng.

### 16.2. Handler có thể được gọi lại

Trong hệ thống sự kiện có hàng đợi, một thông điệp đôi khi có thể được chuyển lại sau lỗi hoặc retry theo cam kết của hệ thống. Vì vậy, handler phải có chính sách rõ:

- Sự kiện có **định danh riêng** không?
- Thao tác có thể **lặp lại mà không thay đổi kết quả** không?
- Ghi trạng thái và xác nhận xử lý được phối hợp thế nào?
- Nếu gửi thông báo hai lần, hậu quả là gì?

Một handler viết theo phong cách hàm hoặc OOP đều có thể sai nếu bỏ qua những điều kiện này.

### 16.3. DB transaction và event publishing

Nếu yêu cầu «ghi hoàn thành và chắc chắn phát sự kiện», chỉ viết:

```text
db.save_completion(...)
queue.publish("LessonCompleted", ...)
```

không tự bảo đảm tính nguyên tử giữa DB và hàng đợi. Một hướng thiết kế phổ biến là lưu **bản ghi sự kiện vào bảng outbox cùng giao dịch DB**, rồi có tiến trình phát ra ngoài và xử lý retry phù hợp.

Đây là bài toán về **tính nhất quán phân tán**, không được giải quyết chỉ bằng việc thay vòng lặp thành `map` hay chuyển hàm sang phương thức đối tượng.

## 17. Phong cách và độ phức tạp: đọc công việc bên dưới cú pháp

Trong phân tích thuật toán, cần tách **số thao tác** khỏi **cách viết mã**.

### 17.1. Cùng kết quả, cách dùng tài nguyên khác nhau

```python
def sum_positive_loop(numbers: list[int]) -> int:
    total = 0
    for n in numbers:
        if n > 0:
            total += n
    return total


def sum_positive_expression(numbers: list[int]) -> int:
    return sum(n for n in numbers if n > 0)
```

Trong mô hình phép toán số nguyên chi phí hằng, cả hai đều duyệt `n` phần tử và cần `O(n)` thời gian. Dạng generator trong `sum(...)` không tạo một list trung gian chứa mọi số dương; nó vẫn thực hiện việc duyệt và lọc.

Không thể kết luận biểu thức hàm luôn nhanh hơn; cần đo trên runtime, kích thước dữ liệu và điều kiện thực.

### 17.2. Chuyển sang sắp xếp có thể làm thay đổi chi phí

Nếu yêu cầu là loại trùng ID, dùng:

```python
unique_sorted = sorted(set([3, 1, 3, 2]))
print(unique_sorted)  # [1, 2, 3]
```

có thể cần chi phí sắp xếp `O(u log u)` với `u` ID phân biệt, bên cạnh chi phí tạo set. Nếu yêu cầu giữ **thứ tự xuất hiện đầu tiên**, giải pháp này **sai hợp đồng** dù có thể trông đẹp.

### 17.3. I/O thường quan trọng hơn cú pháp của handler

Một hàm gọi 100 lần API hay DB trong vòng lặp có thể tốn thời gian hơn nhiều so với một phép tính `O(n)` trong bộ nhớ. Việc chuyển:

```python
items = [fetch_by_id(item_id) for item_id in ids]
```

từ vòng lặp sang comprehension **không giảm số lần I/O**. Để sửa vấn đề N+1, cần thay **mẫu truy cập** (batch query, join, caching hợp lệ), không chỉ thay cú pháp.

## 18. Một ứng dụng có thể phối hợp phong cách ở những tầng khác nhau

Một thiết kế thực dụng có thể gồm:

| Tầng | Cách tổ chức thường hợp lý | Vì sao |
| --- | --- | --- |
| Hàm tính toán học | Hàm thuần hoặc thủ tục nhỏ | Dễ kiểm thử, đặc tả đầu vào/đầu ra |
| Quy tắc trên tập dữ liệu | Biểu thức tập hợp hoặc truy vấn khai báo | Tập trung vào quan hệ và điều kiện |
| Thực thể có vòng đời | Đối tượng với bất biến rõ | Quản lý trạng thái hợp lệ |
| HTTP/UI | Handler/callback theo sự kiện | Phù hợp luồng yêu cầu và sự kiện |
| Truy cập CSDL | Repository hoặc hàm truy vấn chuyên trách | Che chi tiết driver, công bố I/O |
| Gọi nhiều dịch vụ mạng | Đồng bộ hoặc async theo nhu cầu | Quản lý thời gian chờ và concurrency |
| Batch/ETL | Pipeline dữ liệu, iterator, hàm biến đổi | Xử lý dữ liệu lớn theo lô/luồng |

Đây là **các gợi ý**, không phải danh sách bắt buộc. Một chương trình CLI nhỏ có thể không cần repository class; một framework lớn có thể có các ràng buộc khác.

### 18.1. Đừng để phong cách làm mờ ranh giới phụ thuộc

Nếu phần tính tiến độ phải import trực tiếp đối tượng HTTP request, lớp ORM và trình dựng HTML, nó phụ thuộc quá nhiều tầng. Tách I/O khỏi hạt nhân tính giúp:

- Thay đổi DB mà ít ảnh hưởng logic.
- Test phép tính không cần máy chủ.
- Dùng lại logic trong CLI hoặc tác vụ batch.

### 18.2. DRY không có nghĩa gộp mọi đoạn giống nhau

Hai quy tắc cùng dùng ngưỡng 50 có thể thuộc hai chính sách khác nhau: qua môn và học bổng. Nếu sau này ngưỡng học bổng đổi, ép hai nơi dùng chung một hằng số sẽ gây lỗi.

Chỉ tái sử dụng khi phần chung có **ngữ nghĩa và lý do thay đổi chung**, không phải chỉ giống cú pháp.

## 19. Tránh áp dụng một mô hình thiết kế cho mọi thứ

### 19.1. Quá nhiều lớp cho một phép xử lý

```text
IProgressCalculator
  -> ProgressCalculatorFactory
     -> DefaultProgressCalculator
        -> ProgressCalculatorAdapter
           -> thực hiện phép chia
```

Nếu dự án chỉ cần một công thức ổn định và không có biến thể thực, nhiều lớp có thể làm khó tìm chức năng hơn một hàm có hợp đồng rõ.

### 19.2. Lạm dụng chuỗi hàm biến đổi

Một pipeline có mười bước `map`, `filter`, `reduce` lồng nhau có thể khó hiểu hơn các biến trung gian được đặt tên hoặc vài vòng lặp. Không phải phong cách hàm nào cũng nên tối ưu số dòng.

### 19.3. Lạm dụng kế thừa

Xây cây lớp sâu theo mọi biến thể loại người dùng hoặc khóa học có thể tạo liên kết chặt giữa các chính sách. **Composition** hoặc các vai trò/quyền được mô hình hóa bằng dữ liệu có thể phù hợp hơn.

### 19.4. Lạm dụng sự kiện cho thao tác cần kết quả ngay

Nếu người gọi cần biết ngay một phép validation có đạt hay không, việc gửi sự kiện qua nhiều hàng đợi rồi chờ phản hồi có thể làm phức tạp luồng xử lý. Event-driven phù hợp khi các phản ứng **thực sự tách rời theo thời gian hoặc trách nhiệm**, nhưng không thay mọi lời gọi hàm đồng bộ.

### 19.5. Lạm dụng «khai báo» để che mọi chi tiết

Một file cấu hình hoặc quy tắc động quá phức tạp có thể khó gỡ lỗi hơn mã thông thường. Khi bài toán chủ yếu là một chuỗi xử lý rõ ràng, dùng hàm/vòng lặp thường phù hợp hơn dựng một DSL riêng.

## 20. Phân biệt phong cách, kiến trúc và mô hình thực thi

Những khái niệm liên quan nhưng trả lời các câu hỏi khác nhau:

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Phong cách lập trình** | Cách biểu diễn và tổ chức logic? | Thủ tục, OOP, hàm |
| **Mẫu thiết kế** | Giải một vấn đề cấu trúc lặp lại bằng cách nào? | Strategy, Observer, Adapter |
| **Kiến trúc phần mềm** | Các thành phần lớn và quan hệ phụ thuộc? | Layered, hexagonal, event-driven architecture |
| **Mô hình thực thi** | Công việc được chạy theo cơ chế nào? | Luồng, tiến trình, event loop, async |
| **Cấu trúc dữ liệu** | Trạng thái được biểu diễn và truy cập ra sao? | List, set, map, tree |
| **Mô hình dữ liệu** | Các thực thể, quan hệ, ràng buộc có ý nghĩa gì? | Bảng học viên, khóa học, đăng ký |

Một hệ thống **kiến trúc sự kiện** có thể có consumer viết bằng OOP, sử dụng hàm thuần để tính toán và SQL khai báo để cập nhật dữ liệu.

### 20.1. Không có phong cách nào thay thế chứng minh tính đúng

Dù dùng phong cách nào, bài toán vẫn cần:

1. Đặc tả đầu vào/đầu ra.
2. Xử lý trường hợp biên.
3. Bất biến và điều kiện dừng khi có vòng lặp/đệ quy.
4. Kiểm tra toàn vẹn khi có trạng thái chia sẻ.
5. Kiểm thử và đo chi phí phù hợp.

Phong cách giúp **tổ chức chứng cứ và mã**, không phải là chứng cứ tính đúng tự thân.

## 21. Quy trình lựa chọn phong cách cho một nhiệm vụ

### Bước 1 — Xác định đầu vào, đầu ra và tác động phụ

Viết một câu mô tả đầu vào và giá trị trả; liệt kê liệu chức năng có ghi tệp, gửi mạng, thay đối tượng hay cập nhật DB không. Nếu không cần trạng thái lâu dài, ưu tiên bắt đầu bằng hàm đơn giản.

### Bước 2 — Xác định phần nào biến đổi dữ liệu, phần nào quản lý vòng đời

Phép chuyển dữ liệu có thể viết bằng hàm thuần hoặc thủ tục. Thực thể có trạng thái và bất biến qua nhiều thao tác có thể thích hợp để mô hình hóa bằng đối tượng.

### Bước 3 — Xác định nguồn sự thật

Nếu dữ liệu cần nhất quán giữa nhiều yêu cầu, đặt toàn vẹn ở nguồn dữ liệu phù hợp. Không dùng sự tiện lợi của một lớp hoặc set trong bộ nhớ để thay giao dịch.

### Bước 4 — Tận dụng khả năng có sẵn

Nếu DB có thể truy vấn tập dữ liệu bằng SQL rõ ràng, không nhất thiết kéo mọi hàng về rồi lọc bằng Python. Nếu runtime có iterator và hàm sẵn có, không cần tự xây một ngôn ngữ quy tắc.

### Bước 5 — Đánh giá độ phức tạp và khả năng kiểm thử

Ưu tiên cách tổ chức mà đồng đội có thể:

- Đọc hợp đồng mà không mở quá nhiều file.
- Test tình huống bình thường và biên.
- Lần theo dữ liệu và lỗi.
- Đo được chi phí và số lần I/O.

### Bước 6 — Refactor khi có bằng chứng thay đổi

Nếu hai phần phát triển theo cùng quy tắc, trích xuất phần chung. Nếu biến thể mới thực sự xuất hiện, cân nhắc Strategy, callback hay interface. Đừng xây nhiều tầng dự phòng chỉ vì «có thể một ngày sẽ cần».

### Sơ đồ lựa chọn rút gọn

```mermaid
flowchart TD
    A["Nhiệm vụ cần giải quyết"] --> B{"Có I/O/trạng thái bền vững?"}
    B -- "Không" --> C["Hàm thuần / thủ tục rõ"]
    B -- "Có" --> D["Tách tầng I/O và giao dịch"]
    C --> E{"Có trạng thái một thực thể qua nhiều thao tác?"}
    D --> E
    E -- "Có" --> F["Cân nhắc đối tượng có bất biến"]
    E -- "Không" --> G["Giữ hàm/giá trị đơn giản"]
    F --> H{"Dữ liệu lớn có thể xử lý tại DB?"}
    G --> H
    H -- "Có" --> I["Cân nhắc SQL khai báo"]
    H -- "Không" --> J["Thuật toán trên cấu trúc dữ liệu phù hợp"]
    I --> K["Kiểm thử, đo chi phí và quản lý lỗi"]
    J --> K
```

Sơ đồ không có ý định bao phủ mọi dự án; nó nhắc rằng **lựa chọn phong cách diễn ra sau khi hiểu vấn đề và dữ liệu**.

## 22. Bài tập thực hành và đáp án gợi ý

### Bài 1 — Nhận diện phong cách

Cho bốn đoạn mô tả:

1. Dùng `for` để cộng dồn số tiền.
2. Định nghĩa lớp `ShoppingCart` với phương thức `add_item` và `total`.
3. Viết `SELECT SUM(amount) FROM payment ...`.
4. Đăng ký handler để xử lý khi có sự kiện `PaymentCompleted`.

Hãy phân loại phong cách chủ yếu.

**Đáp án:** (1) mệnh lệnh; (2) OOP; (3) khai báo; (4) hướng sự kiện. Một chương trình thực có thể phối hợp cả bốn.

### Bài 2 — Thủ tục và hàm thuần

Hàm tính trung bình cộng một list số nguyên chỉ đọc list, trả một số, không ghi ra ngoài. Nếu bên trong dùng vòng lặp và biến `sum_value`, nó có thể được xem là hàm thuần không?

**Đáp án:** có thể, nếu kết quả chỉ phụ thuộc vào giá trị đầu vào và không có tác động phụ quan sát được. **Hàm thuần không bắt buộc chỉ gồm một biểu thức hoặc phải dùng `map`/`reduce`.**

### Bài 3 — Trường hợp rỗng

Hàm tính tiến độ trả `None` khi không có bài bắt buộc. Nếu một lập trình viên refactor thành `return done/max(total,1)`, với `total=0` hàm sẽ trả gì và có giữ hợp đồng không?

**Đáp án:** trả `0.0` với `done=0`, làm thay đổi ý nghĩa từ «chưa tính được» sang «0%». Đây là **thay đổi hợp đồng**, không chỉ đổi phong cách.

### Bài 4 — Khi nào cần đối tượng?

Một hàm chuyển độ C sang độ F không có trạng thái. Một phiên làm bài cần lưu những câu đã trả lời và cấm nộp câu không thuộc đề. Nhiệm vụ nào thích hợp hơn với đối tượng có trạng thái?

**Đáp án:** phiên làm bài, vì có vòng đời và bất biến qua nhiều thao tác. Chuyển đổi nhiệt độ thường chỉ cần hàm có đầu vào/đầu ra rõ.

### Bài 5 — SQL và COUNT

Khi tính số bài bắt buộc đã hoàn thành với `LEFT JOIN`, vì sao dùng `COUNT(c.lesson_id)` thay vì `COUNT(*)` nếu muốn có kết quả 0 khi chưa hoàn thành bài nào?

**Đáp án:** `LEFT JOIN` vẫn tạo một hàng nối với các cột phía `c` là `NULL` cho mỗi bài không khớp; `COUNT(*)` đếm hàng đó, còn `COUNT(c.lesson_id)` bỏ qua `NULL`.

### Bài 6 — Set và số lần xuất hiện

Đầu vào chứa ba sự kiện hoàn thành bài 71 và một sự kiện hoàn thành bài 72. Nếu yêu cầu «số bài phân biệt đã hoàn thành», dùng set có hợp lý không? Nếu yêu cầu «số lần học viên bấm hoàn thành», dùng set có đủ không?

**Đáp án:** set phù hợp với bài phân biệt; nó **không đủ** cho số lần phát sinh sự kiện vì mất tần suất và thời điểm.

### Bài 7 — Event-driven và async

Một hàm `emit` duyệt danh sách handler và gọi tuần tự. Hệ thống này có hướng sự kiện không? Có mặc nhiên bất đồng bộ không?

**Đáp án:** có hướng sự kiện vì hành vi được kích hoạt bằng sự kiện/handler, nhưng **không mặc nhiên async**. Phần mã này chạy đồng bộ.

### Bài 8 — Async không thay đổi công việc CPU

Một chương trình tính các số Fibonacci rất lớn bằng vòng lặp CPU và bọc nó trong `async def`. Điều đó có tự làm phép tính chạy song song nhiều lõi không?

**Đáp án:** không. `async def` không tự biến phép tính CPU thành tác vụ chạy song song trên nhiều lõi. Cần cơ chế thực thi song song phù hợp nếu đó là yêu cầu.

### Bài 9 — Phong cách so với thuật toán

Hai hàm đều dùng comprehension, nhưng hàm A tìm từng ID trong list và hàm B dựng set rồi tra. Nếu có `n` bản ghi và `m` lần tra, chi phí mô hình là gì?

**Đáp án:** A có thể `O(mn)`; B trung bình khoảng `O(n+m)` với hash phù hợp, đổi lại `O(n)` bộ nhớ. Khác biệt đến từ cấu trúc dữ liệu, không phải hình thức comprehension.

### Bài 10 — Đối tượng có đảm bảo duy nhất toàn hệ thống?

Hai máy chủ cùng tạo `StudySession` cho một học viên và cùng ghi hoàn thành bài 71. Vì sao biến `set` trong từng đối tượng không đủ để cấm hai bản ghi DB?

**Đáp án:** hai phiên có trạng thái bộ nhớ khác nhau. Cần ràng buộc/giao dịch tại nguồn dữ liệu bền vững và chính sách xử lý ghi cạnh tranh.

### Bài 11 — Tránh trừu tượng hóa quá sớm

Một ứng dụng chỉ có một thuật toán tính phần trăm, nhưng nhóm muốn tạo `IProgressFactory` cùng sáu lớp con dự phòng. Nên đánh giá bằng câu hỏi nào?

**Gợi ý:** có bao nhiêu biến thể thật, cùng hợp đồng không, lý do thay đổi chung hay riêng, lớp mới có đơn giản hóa kiểm thử/bảo trì không? Một hàm nhỏ có thể phù hợp hơn.

### Bài 12 — Xử lý lỗi

Hàm `ratio(done,total)` trả `None` cho `total=0`, nhưng `raise ValueError` khi `done>total`. Vì sao không gộp hai tình huống thành `0.0`?

**Đáp án:** một tình huống là dữ liệu hợp lệ nhưng không có mẫu số; tình huống còn lại vi phạm quy tắc. Gộp chúng khiến nơi gọi không phân biệt **dữ liệu chưa đủ** với **dữ liệu sai**.

### Bài 13 — Đọc một truy vấn khai báo

Truy vấn `SELECT ... FROM lesson LEFT JOIN completion ... WHERE ...` có tự đưa ra bảo đảm mọi truy vấn đều nhanh không? Cần dùng công cụ/quan sát gì khi dữ liệu lớn?

**Đáp án:** không. Cần xem kế hoạch truy vấn, chỉ mục, số hàng, thời gian thực thi, số lần I/O và tính đúng của điều kiện nối/lọc.

### Bài 14 — Bài toán áp dụng tổng hợp

Thiết kế chức năng «đánh dấu hoàn thành và cập nhật tiến độ», phục vụ cả web và tác vụ nhập dữ liệu theo lô. Hãy nêu tối thiểu ba phần trách nhiệm và phong cách phù hợp.

**Gợi ý:** handler HTTP/sự kiện nhận yêu cầu và xác thực; hàm dịch vụ điều phối giao dịch ghi hoàn thành; hàm thuần tính tiến độ trên tập ID; SQL hoặc repository truy vấn dữ liệu; có thể thêm sự kiện thống kê nếu cần các tác vụ tách rời. Quan trọng hơn tên phong cách là **hợp đồng và ranh giới I/O**.

## 23. Bảng kiểm trước khi chọn hoặc kết hợp phong cách

1. **Vấn đề:** đầu vào, đầu ra, trạng thái và tác động phụ đã được mô tả rõ chưa?
2. **Dữ liệu:** đã chọn list, set, map, cây hoặc bảng quan hệ phù hợp chưa?
3. **Đơn vị xử lý:** một hàm thủ tục nhỏ đã đủ hay cần đối tượng có vòng đời?
4. **Tính thuần:** phần tính toán có thể tách khỏi I/O để dễ kiểm thử không?
5. **Bất biến:** nếu dùng đối tượng, phương thức có bảo vệ trạng thái hợp lệ không?
6. **Tính khai báo:** bài toán truy vấn/lọc dữ liệu có thể diễn đạt rõ bằng SQL hoặc biểu thức dữ liệu không?
7. **Sự kiện:** có nhu cầu phản ứng tách rời theo thời gian hoặc nhiều consumer thực không?
8. **Async:** có I/O chờ đáng kể và thư viện tương ứng hỗ trợ không chặn không?
9. **Đồng thời:** trạng thái chia sẻ và dữ liệu bền vững được đồng bộ thế nào?
10. **Hợp đồng lỗi:** giá trị rỗng/không tồn tại và lỗi đầu vào đã được phân biệt chưa?
11. **Phụ thuộc:** các mô-đun có tránh kéo HTTP/DB vào hàm tính toán không?
12. **Tái sử dụng:** phần chung có cùng ý nghĩa và lý do thay đổi không?
13. **Độ phức tạp:** đã xét số lượt duyệt, sao chép bộ nhớ, I/O và N+1 query chưa?
14. **Kiểm thử:** có test cho kết quả, bất biến, trường hợp biên, cạnh tranh và lỗi I/O không?
15. **Khả năng đọc:** đồng đội có thể lần theo dữ liệu và hiệu ứng phụ mà không qua nhiều lớp ẩn không?
16. **Tương thích:** phong cách và thư viện đã chọn có phù hợp phiên bản runtime, hệ điều hành và công cụ dự án không?
17. **Nhu cầu thật:** đang giải vấn đề hiện tại hay xây một framework cho biến thể chưa xuất hiện?

**Ghi nhớ:** **ngôn ngữ đa phong cách** là công cụ cho phép tổ chức chương trình theo nhiều cách; không phải lời yêu cầu biến mọi chức năng thành đối tượng, pipeline hàm hay hệ thống sự kiện. **Mệnh lệnh** làm rõ các bước; **thủ tục** chia công việc; **hướng đối tượng** quản lý trạng thái và bất biến; **phong cách hàm** giúp kiểm soát phép biến đổi và hiệu ứng phụ; **khai báo** tập trung vào điều kiện kết quả; **hướng sự kiện** phù hợp với những tác nhân kích hoạt và công việc tách rời. Hãy chọn theo **dữ liệu, vòng đời trạng thái, I/O, yêu cầu đúng đắn, độ phức tạp và khả năng kiểm thử**, rồi phối hợp các phong cách khi thực sự giúp chương trình dễ hiểu và đáng tin cậy hơn.
