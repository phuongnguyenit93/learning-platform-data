# Tham số, giá trị trả về và truyền sự phụ thuộc rõ ràng

Giả sử nền tảng học tập cần ghi nhận một học viên đã hoàn thành bài học. Việc đơn giản nhất là viết một hàm `complete_lesson`. Tuy nhiên, một cách viết có thể **lấy mã học viên từ biến toàn cục**, **đọc thời điểm hiện tại từ đồng hồ hệ thống**, **truy vấn cơ sở dữ liệu** và **gửi thông báo** ngay trong hàm. Cách khác nhận mã học viên, mã bài học và những thành phần cần thiết thông qua giao diện tường minh, rồi trả về kết quả được đặc tả.

Cả hai có thể cho kết quả giống nhau trong một lần chạy. Nhưng cách thứ hai thường **dễ hiểu, dễ kiểm thử, dễ thay đổi môi trường thực thi và dễ phân tích độ đúng** hơn, vì ít phụ thuộc ẩn. Chìa khóa nằm ở **tham số**, **giá trị trả về** và **cách truyền sự phụ thuộc**.

Bài thuộc chương **Hàm và mô-đun** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Phạm vi module là xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Bài sử dụng **Python 3.10+** để minh họa nhưng các nguyên tắc thiết kế áp dụng cho nhiều ngôn ngữ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tham số** (*parameter*) trong định nghĩa hàm và **đối số** (*argument*) ở lời gọi.
2. Thiết kế một **hợp đồng hàm** xác định tiền điều kiện, hậu điều kiện, giá trị trả về và tác động phụ.
3. Sử dụng đúng đối số **theo vị trí**, **theo tên**, tham số có **giá trị mặc định**, `*args`, `**kwargs`, cùng ký hiệu `/` và `*` trong chữ ký Python.
4. Phân biệt **trả về giá trị** với **in ra màn hình**, **thay đổi đối tượng đầu vào** và **ném ngoại lệ**.
5. Hiểu cách gắn tên tham số với đối tượng trong Python; dự đoán đúng **mutation**, **rebinding**, **aliasing** và lỗi giá trị mặc định khả biến.
6. Nhận biết sự phụ thuộc **tường minh** và **ẩn**, đặc biệt đồng hồ, cơ sở dữ liệu, mạng, tệp, ngẫu nhiên và biến môi trường.
7. Truyền sự phụ thuộc bằng **đối tượng, hàm hoặc giao diện trừu tượng**, không buộc logic nghiệp vụ tự khởi tạo mọi tài nguyên.
8. Tổ chức mô-đun theo trách nhiệm, đặt ranh giới tác động phụ và tạo kiểm thử độc lập, lặp lại được.
9. Đánh giá đánh đổi về tính đúng, độ phức tạp, khả năng tái sử dụng, hiệu năng và độ an toàn khi chương trình chạy đồng thời.

## 2. Hàm là một giao diện có hợp đồng

Ở mức đơn giản, một hàm mô tả cách biến **đầu vào** thành **đầu ra**. Trong chương trình thực, hàm còn có thể thay đổi trạng thái và tương tác với những hệ thống bên ngoài.

Ví dụ hàm xác định học viên có đạt điểm tối thiểu hay không:

```python
def passed(score: float, threshold: float) -> bool:
    return score >= threshold


assert passed(8.0, 5.0) is True
assert passed(3.0, 5.0) is False
```

Hợp đồng của `passed`:

- **Đầu vào:** `score` và `threshold` là hai số có thể so sánh.
- **Đầu ra:** một giá trị Boolean, đúng nếu `score ≥ threshold`.
- **Tác động phụ:** không thay đổi đối tượng đầu vào, không truy cập I/O hay trạng thái bên ngoài.
- **Tính xác định:** cùng hai giá trị đầu vào cho cùng kết quả trong mô hình số học đã chọn.

Trong thực tế cần làm rõ thêm giới hạn giá trị, cách xử lý `NaN`, quy tắc làm tròn và việc điểm có nằm trong miền cho phép hay không. Một chữ ký có kiểu dữ liệu **không tự thay thế toàn bộ đặc tả nghiệp vụ**.

### 2.1. Tiền điều kiện và hậu điều kiện

Ví dụ hàm tính tỷ lệ hoàn thành:

```python
def completion_rate(completed: int, total: int) -> float:
    if (
        isinstance(completed, bool)
        or isinstance(total, bool)
        or not isinstance(completed, int)
        or not isinstance(total, int)
        or total <= 0
        or not 0 <= completed <= total
    ):
        raise ValueError("Cần 0 <= completed <= total và total > 0")

    return completed / total


assert completion_rate(3, 4) == 0.75
assert completion_rate(0, 10) == 0.0
```

**Tiền điều kiện:** `total > 0` và `0 ≤ completed ≤ total`, cả hai đều là số nguyên thực sự (không nhận Boolean). **Hậu điều kiện:** trả đúng tỷ lệ `completed/total`, nằm trong đoạn `[0,1]`. Đầu vào trái tiền điều kiện được từ chối bằng `ValueError`.

Không nên tự giả định `total=0` thì tỷ lệ bằng 0 hay 100%. Đó là quyết định nghiệp vụ phải được xác định ở **ranh giới hợp đồng**.

### 2.2. Hàm thuần và hàm có tác động phụ

| Khía cạnh | Hàm thuần (*pure function*) | Hàm có tác động phụ |
| --- | --- | --- |
| Kết quả phụ thuộc vào | Đầu vào tường minh | Có thể phụ thuộc trạng thái/nguồn bên ngoài |
| Thay đổi trạng thái bên ngoài | Không | Có thể |
| Ví dụ | Tính tỷ lệ, lọc dữ liệu vào tập mới | Ghi DB, gửi HTTP, ghi file |
| Kiểm thử | Thường chỉ cần cung cấp đầu vào và so sánh đầu ra | Cần kiểm soát hoặc quan sát các tương tác |
| Tái sử dụng | Thường thuận tiện trong thuật toán | Cần quan tâm môi trường và thứ tự gọi |

Không phải hàm có tác động phụ là sai: chương trình phải có cách lưu dữ liệu, gửi thông báo, đọc tệp. Mục tiêu là **làm rõ và đặt các tác động đó ở ranh giới thích hợp**.

## 3. Tham số khác đối số như thế nào?

**Tham số** xuất hiện trong định nghĩa hàm, đóng vai trò tên đại diện cho dữ liệu mà hàm sẽ nhận. **Đối số** là biểu thức hoặc giá trị được cung cấp tại thời điểm gọi hàm.

```python
def calculate_score(correct: int, total: int) -> float:
    return correct / total


result = calculate_score(8, 10)
assert result == 0.8
```

Trong ví dụ:

- `correct`, `total` là **tham số**.
- `8`, `10` là **đối số**.
- `0.8` là **giá trị trả về**, được gắn với tên `result`.

Để đọc mã dễ hơn, hãy phân biệt “tham số hàm cần” với “đối số người gọi truyền” ngay cả khi hai từ được dùng gần nhau trong hội thoại hằng ngày.

### 3.1. Một lời gọi tạo phạm vi tên riêng

```python
def add_bonus(score: int, bonus: int) -> int:
    new_score = score + bonus
    return new_score


score = 70
updated = add_bonus(score, 5)

assert score == 70
assert updated == 75
```

Tên `new_score` là tên cục bộ trong lời gọi hàm. Việc gán tên trong hàm không tự làm đổi tên `score` ở phạm vi người gọi. Nhưng nếu đối số là đối tượng khả biến, **sửa chính đối tượng đó** có thể được người gọi quan sát; phần 8 sẽ phân tích kỹ.

### 3.2. Đầu vào nên thể hiện nghĩa nghiệp vụ

So sánh:

```python
# Dễ nhầm vị trí vì cả hai đối số đều là số.
def f(a: int, b: int) -> bool:
    return a >= b


# Ý nghĩa rõ ràng hơn.
def meets_threshold(score: int, minimum_score: int) -> bool:
    return score >= minimum_score
```

Tên hàm và tên tham số là **một phần giao diện đọc hiểu**. Chúng không bảo đảm độ đúng, nhưng giảm gánh nặng suy luận cho người gọi và người bảo trì.

## 4. Đối số theo vị trí và theo tên

Python cho phép gọi các tham số thông thường theo **thứ tự** hoặc theo **tên**:

```python
def format_progress(learner_id: str, completed: int, total: int) -> str:
    return f"{learner_id}: {completed}/{total}"


a = format_progress("sv-01", 3, 5)
b = format_progress(
    total=5,
    learner_id="sv-01",
    completed=3,
)

assert a == b == "sv-01: 3/5"
```

Với đối số theo tên, thứ tự viết không quyết định vị trí tham số. Tuy nhiên, một tham số không được cung cấp **hai lần**, và không thể tùy tiện đặt đối số vị trí thông thường sau đối số đã gọi theo tên.

### 4.1. Khi nào nên ưu tiên đối số theo tên?

Các lời gọi chứa nhiều giá trị cùng kiểu dễ gây lỗi đảo vị trí:

```python
def create_window(start: int, end: int, limit: int) -> tuple[int, int, int]:
    return start, end, limit


window = create_window(start=10, end=20, limit=100)
assert window == (10, 20, 100)
```

Đối số theo tên đặc biệt hữu ích cho **cờ Boolean**, **ngưỡng**, **timeout**, **retry**, **định dạng**, hoặc các phụ thuộc có tên rõ ràng.

### 4.2. Không thay đổi ý nghĩa tham số khi đổi cách gọi

Một API tốt không nên có hành vi khác nhau tùy người gọi truyền cùng giá trị bằng vị trí hay bằng tên. Hai cơ chế chỉ là **cách ánh xạ đối số vào tham số**; ngữ nghĩa hàm nên gắn với tên và giá trị tham số, trừ trường hợp API chủ ý xác định các loại tham số khác nhau.

## 5. `/` và `*` trong chữ ký: định rõ cách truyền

Python hỗ trợ phân loại tham số:

- **Chỉ theo vị trí** (*positional-only*): xuất hiện trước `/`.
- **Theo vị trí hoặc theo tên**: phần thông thường.
- **Chỉ theo tên** (*keyword-only*): xuất hiện sau dấu `*` đơn lẻ hoặc sau nhóm `*args`.

```python
def build_report(
    learner_id: str,
    /,
    course_id: str,
    *,
    include_details: bool = False,
    max_items: int = 20,
) -> dict[str, object]:
    return {
        "learner": learner_id,
        "course": course_id,
        "include_details": include_details,
        "max_items": max_items,
    }


report = build_report(
    "sv-01",
    course_id="cs-fundamentals",
    include_details=True,
    max_items=50,
)

assert report["learner"] == "sv-01"
assert report["max_items"] == 50
```

Trong chữ ký này:

| Tham số | Cách truyền hợp lệ |
| --- | --- |
| `learner_id` | Chỉ theo vị trí |
| `course_id` | Theo vị trí hoặc theo tên |
| `include_details` | Chỉ theo tên |
| `max_items` | Chỉ theo tên |

Lệnh `build_report(learner_id="sv-01", course_id="cs-fundamentals")` không hợp lệ vì `learner_id` chỉ theo vị trí. Lệnh `build_report("sv-01", "cs-fundamentals", True)` không hợp lệ vì `include_details` chỉ theo tên.

### 5.1. Lý do thiết kế

Tham số **chỉ theo vị trí** có ích khi tên tham số là chi tiết triển khai hoặc giao diện mô tả một phép toán quen thuộc. Tham số **chỉ theo tên** làm rõ những tùy chọn quan trọng, tránh phụ thuộc vào thứ tự và giảm nguy cơ truyền nhầm các đối số cùng kiểu.

Không nên áp dụng một kiểu cho mọi API. Với hàm công khai dùng lâu dài, việc chọn `/` và `*` còn là quyết định về **tính tương thích khi thay đổi chữ ký**.

## 6. Giá trị mặc định và lỗi đối tượng khả biến được dùng chung

Giá trị mặc định giúp đơn giản hóa lời gọi:

```python
def greeting(name: str, *, prefix: str = "Xin chào") -> str:
    return f"{prefix}, {name}!"


assert greeting("Lan") == "Xin chào, Lan!"
assert greeting("Lan", prefix="Chào mừng") == "Chào mừng, Lan!"
```

**Trong Python, biểu thức giá trị mặc định được đánh giá tại lúc định nghĩa hàm**, không phải tạo lại ở mỗi lời gọi. Điều này đặc biệt quan trọng với danh sách, từ điển hoặc tập hợp mutable.

### 6.1. Một mẫu sai kinh điển

```python
def bad_add_lesson(lesson: str, completed: list[str] = []) -> list[str]:
    completed.append(lesson)
    return completed


first = bad_add_lesson("cs-01")
second = bad_add_lesson("logic-01")

assert first == ["cs-01", "logic-01"]
assert second == ["cs-01", "logic-01"]
assert first is second
```

Hai lời gọi không truyền `completed` cùng sửa **một đối tượng danh sách mặc định**. Người viết có thể tưởng `first` giữ trạng thái chỉ có `cs-01`, nhưng nó đã bị lời gọi sau làm thay đổi.

### 6.2. Cách sửa bằng sentinel `None`

```python
def add_lesson(
    lesson: str,
    completed: list[str] | None = None,
) -> list[str]:
    if completed is None:
        completed = []
    completed.append(lesson)
    return completed


first = add_lesson("cs-01")
second = add_lesson("logic-01")

assert first == ["cs-01"]
assert second == ["logic-01"]
assert first is not second
```

Lời gọi không truyền danh sách sẽ tạo danh sách mới. **Tuy nhiên, nếu người gọi có truyền một danh sách thật, hàm vẫn sửa chính danh sách đó.** Vì vậy, sửa lỗi mặc định không tự làm hàm trở thành hàm thuần.

### 6.3. Khi `None` cũng là một giá trị hợp lệ

Nếu cần phân biệt ba trường hợp “không truyền tham số”, “truyền `None`” và “truyền giá trị khác”, dùng sentinel riêng:

```python
_MISSING = object()


def describe_optional(value: object = _MISSING) -> str:
    if value is _MISSING:
        return "Không được cung cấp"
    if value is None:
        return "Được cung cấp với giá trị None"
    return f"Được cung cấp: {value!r}"


assert describe_optional() == "Không được cung cấp"
assert describe_optional(None) == "Được cung cấp với giá trị None"
```

Sentinel là **một đối tượng có danh tính riêng**. Kiểm tra bằng `is` thay vì `==` để không phụ thuộc cách một đối tượng khác định nghĩa phép so sánh bằng nhau.

## 7. `*args` và `**kwargs`: tập hợp và chuyển tiếp đối số

`*args` thu nhận những đối số vị trí còn lại thành tuple; `**kwargs` thu nhận các đối số theo tên còn lại thành dict. Đây là **tên quy ước phổ biến**, không phải từ khóa đặc biệt ngoài dấu `*` và `**`.

```python
def record_call(*args: object, **kwargs: object) -> tuple:
    return args, kwargs


positionals, keywords = record_call(
    "sv-01", "cs-01", source="mobile", retry=False
)

assert positionals == ("sv-01", "cs-01")
assert keywords == {"source": "mobile", "retry": False}
```

### 7.1. Mở rộng tuple/list và dict tại lời gọi

```python
def calculate(a: int, b: int, *, scale: int = 1) -> int:
    return (a + b) * scale


numbers = (2, 3)
options = {"scale": 4}

assert calculate(*numbers, **options) == 20
```

`*numbers` mở rộng thành các đối số vị trí; `**options` mở rộng thành đối số theo tên. Các khóa khi mở rộng `**` vào chữ ký thông thường cần là tên tham số dạng chuỗi phù hợp; truyền lặp một tên có thể gây `TypeError`.

### 7.2. Không lạm dụng đối số biến thiên

Một hàm công khai viết:

```python
# Ít rõ nghĩa đối với một API nghiệp vụ:
# def complete_lesson(*args, **kwargs):
#     ...
```

không cho người đọc biết nó cần **mã học viên**, **mã bài**, **repository**, **clock** hay các tùy chọn gì. Khi hợp đồng đã biết, **tham số đặt tên rõ ràng** thường dễ phát hiện lỗi và hỗ trợ IDE/kiểm tra kiểu hơn.

`*args` và `**kwargs` có ích cho **hàm bọc**, bộ công cụ chung hoặc những API thực sự chấp nhận số lượng đối số linh hoạt. Với hàm nghiệp vụ, hãy ưu tiên chữ ký thể hiện trách nhiệm của nó.

## 8. Truyền đối tượng trong Python: mutation và rebinding

Trong Python, lời gọi hàm gắn tên tham số với **đối tượng được truyền vào**. Không có bản sao sâu tự động của mọi đối số. Cũng không phải mọi phép gán lại tham số sẽ làm thay đổi tên ở phía người gọi.

### 8.1. Sửa đối tượng được chia sẻ

```python
def append_lesson(completed: list[str], lesson: str) -> None:
    completed.append(lesson)


lessons = ["cs-01"]
alias = lessons

append_lesson(lessons, "logic-01")

assert lessons == ["cs-01", "logic-01"]
assert alias == lessons
assert alias is lessons
```

`append` sửa danh sách tại chỗ. Vì cả người gọi và hàm đều truy cập cùng danh sách, trạng thái được quan sát từ bên ngoài thay đổi.

### 8.2. Gán lại tên cục bộ không sửa tên của người gọi

```python
def replace_local(items: list[int]) -> None:
    items = [9, 9]  # Gắn tên items ở phạm vi hàm với list mới.


numbers = [1, 2]
replace_local(numbers)
assert numbers == [1, 2]
```

Nếu thay dòng trên bằng `items[:] = [9, 9]`, danh sách ban đầu sẽ bị sửa. Hai câu lệnh nhìn khá giống nhau nhưng hợp đồng trạng thái khác nhau.

### 8.3. Hàm giữ nguyên đầu vào và trả kết quả mới

```python
def with_lesson(completed: frozenset[str], lesson: str) -> frozenset[str]:
    return completed | {lesson}


before = frozenset({"cs-01"})
after = with_lesson(before, "logic-01")

assert before == frozenset({"cs-01"})
assert after == frozenset({"cs-01", "logic-01"})
```

Hàm tạo **giá trị tập mới** thay vì sửa biến chứa tập cũ. Đây là một cách tốt để tách **phép chuyển trạng thái logic** khỏi **nơi công bố trạng thái mới**.

### 8.4. Bảng ngữ nghĩa

| Hành động | Đối tượng cũ bị sửa? | Người gọi giữ alias có thấy thay đổi? |
| --- | --- | --- |
| `items.append(x)` | Có | Có |
| `items[0] = x` | Có | Có |
| `items = [x]` trong hàm | Không | Không |
| `items = items + [x]` | Không sửa list cũ | Không qua alias cũ |
| `items += [x]` với list | Thường cập nhật list tại chỗ | Có |
| Trả tuple/frozenset mới | Không sửa giá trị cũ | Không |

**Bất biến** không có nghĩa “không thể gán lại biến”: phép `count = count+1` gắn tên với một số nguyên mới, không sửa đối tượng số nguyên cũ.

## 9. Giá trị trả về khác in ra màn hình và tác động phụ

`return` **chuyển giá trị** cho người gọi và kết thúc lời gọi hàm hiện tại. `print` gửi nội dung ra **luồng xuất chuẩn**, thường để hiển thị hoặc gỡ lỗi; nó không thay thế kết quả trả về.

```python
def print_score(score: int) -> None:
    print(f"Điểm: {score}")


def format_score(score: int) -> str:
    return f"Điểm: {score}"


result = format_score(85)
assert result == "Điểm: 85"
```

`print_score(85)` không có `return` tường minh nên Python trả `None`. Người gọi không nhận chuỗi `"Điểm: 85"` như giá trị của lời gọi, dù người dùng có thể nhìn thấy nó trên màn hình.

### 9.1. Một hàm có thể trả sớm

```python
def grading_label(score: int) -> str:
    if score < 0 or score > 100:
        raise ValueError("Điểm phải trong 0..100")
    if score >= 85:
        return "Giỏi"
    if score >= 70:
        return "Khá"
    if score >= 50:
        return "Đạt"
    return "Chưa đạt"


assert grading_label(90) == "Giỏi"
assert grading_label(75) == "Khá"
assert grading_label(50) == "Đạt"
assert grading_label(49) == "Chưa đạt"
```

Mỗi nhánh `return` kết thúc hàm, nên không cần `else` lồng nhau sau các điều kiện đã trả về. Nhưng cần bảo đảm **mọi đường đi hợp lệ** trả kết quả có kiểu và ý nghĩa đúng hợp đồng.

### 9.2. Không có `return` nghĩa là `None`

```python
def maybe_result(ok: bool) -> str | None:
    if ok:
        return "success"
    # Không có return ở nhánh False -> None.


assert maybe_result(True) == "success"
assert maybe_result(False) is None
```

Trong ví dụ, `None` là kết quả **được chủ ý cho phép** theo kiểu trả về. Nếu người gọi cần một chuỗi trong mọi trường hợp, một nhánh không `return` là lỗi hợp đồng chứ không phải lựa chọn mặc định hợp lệ.

## 10. Một giá trị trả về, nhiều thông tin

Python có thể trả về tuple chứa nhiều giá trị:

```python
def divmod_nonnegative(a: int, b: int) -> tuple[int, int]:
    if a < 0 or b <= 0:
        raise ValueError("Cần a >= 0 và b > 0")
    return a // b, a % b


quotient, remainder = divmod_nonnegative(17, 5)
assert (quotient, remainder) == (3, 2)
```

Đây là **một đối tượng tuple** được trả về, sau đó người gọi **unpack** thành hai tên. Nếu số trường lớn hoặc có ý nghĩa khác nhau khó nhớ, nên cân nhắc một **bản ghi có tên trường**.

### 10.1. Bản ghi kết quả bằng `dataclass`

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class GradeSummary:
    total_items: int
    correct_items: int
    passed: bool


def summarize_grade(
    correct: int, total: int, *, required_ratio: float = 0.6
) -> GradeSummary:
    if total <= 0 or not 0 <= correct <= total:
        raise ValueError("Cần 0 <= correct <= total và total > 0")
    if not 0.0 <= required_ratio <= 1.0:
        raise ValueError("required_ratio phải trong [0,1]")

    return GradeSummary(
        total_items=total,
        correct_items=correct,
        passed=(correct / total >= required_ratio),
    )


summary = summarize_grade(7, 10, required_ratio=0.7)
assert summary.total_items == 10
assert summary.correct_items == 7
assert summary.passed is True
```

Bản ghi kết quả giúp **giảm lỗi nhầm thứ tự trường** và mở rộng tài liệu hóa. `frozen=True` chủ yếu ngăn gán lại thuộc tính thông thường, **không làm bất biến sâu** mọi đối tượng con nếu bản ghi chứa list/dict mutable.

### 10.2. Kết quả thông thường và lỗi

Không nên dùng những giá trị như `-1`, chuỗi rỗng hoặc `None` làm dấu lỗi nếu chúng cũng có thể là **dữ liệu hợp lệ** mà không có quy tắc phân biệt rõ.

Ba cách biểu diễn hay gặp:

- **Ném ngoại lệ:** đầu vào sai hợp đồng hoặc thao tác I/O thất bại.
- **Giá trị tùy chọn:** trả `T | None` khi “không tìm thấy” là tình huống bình thường.
- **Bản ghi kết quả có trạng thái:** chứa `ok`, dữ liệu và thông tin lỗi theo một giao diện thống nhất.

Không có lựa chọn đúng cho mọi API. Quan trọng là người gọi hiểu **đường thành công**, **đường không có dữ liệu** và **đường lỗi** khác nhau như thế nào.

## 11. Kiểu dữ liệu trong chữ ký: lời hứa cho người đọc, không phải phép kiểm tra tự động

Python hỗ trợ **type hints** để diễn đạt kiểu của tham số và giá trị trả về:

```python
def find_lesson(
    lessons: list[str], target: str
) -> int | None:
    for index, lesson in enumerate(lessons):
        if lesson == target:
            return index
    return None
```

Kiểu `int | None` nói rằng kết quả là chỉ số nguyên hoặc `None`. Nhưng **trình thông dịch Python không tự từ chối mọi đối số sai kiểu chỉ vì có annotation**. Cần kết hợp bộ kiểm tra kiểu tĩnh, kiểm tra runtime tại ranh giới nhận dữ liệu và kiểm thử.

### 11.1. Dùng kiểu trừu tượng khi không cần thao tác cụ thể

Nếu hàm chỉ đọc tuần tự, `Sequence[str]` có thể phù hợp hơn `list[str]`:

```python
from collections.abc import Sequence


def count_items(lessons: Sequence[str]) -> int:
    return len(lessons)


assert count_items(["a", "b"]) == 2
assert count_items(("a", "b", "c")) == 3
```

Nếu hàm chỉ cần lặp, `Iterable[str]` là hợp đồng rộng hơn; nếu cần `len` hoặc truy cập `lessons[i]` thì phải chọn giao diện có những thao tác đó. **Không chọn kiểu quá rộng nếu mã thực sự cần nhiều khả năng hơn.**

### 11.2. Kiểu không thay thế kiểm tra miền

`score: float` không nói điểm nằm trong `[0,100]`; `total: int` không nói nó dương; `learner_id: str` không nói mã học viên tồn tại.

Hợp đồng tốt thường gồm:

1. **Kiểu cấu trúc:** dữ liệu có hình dạng gì?
2. **Ràng buộc miền:** giá trị nào hợp lệ?
3. **Quan hệ giữa các tham số:** `completed ≤ total`, `start ≤ end`.
4. **Ngữ nghĩa lỗi:** khi điều kiện không đúng thì xử lý ra sao?

## 12. Truyền sự phụ thuộc rõ ràng là gì?

**Sự phụ thuộc** (*dependency*) là thành phần mà một hàm hoặc mô-đun cần để thực hiện công việc. Đó có thể là:

- Một **giá trị cấu hình**: ngưỡng điểm, tập bài bắt buộc.
- Một **nguồn thời gian**: đồng hồ hiện tại.
- Một **nguồn sinh định danh hoặc ngẫu nhiên**.
- Một **nơi lưu dữ liệu**: repository, cơ sở dữ liệu, tệp.
- Một **kênh gửi thông báo**: email, HTTP, message broker.
- Một **logger** hoặc bộ thu thập metrics.

**Truyền sự phụ thuộc rõ ràng** nghĩa là thành phần sử dụng **nhận** những khả năng nó cần qua tham số hàm, đối tượng được khởi tạo hoặc một giao diện đã công bố; nó không âm thầm tự tìm và tự dựng mọi tài nguyên ở bên trong.

### 12.1. Ví dụ về sự phụ thuộc ẩn

```python
from datetime import datetime, timezone


def make_message_hidden(learner_id: str) -> str:
    # Trực tiếp đọc đồng hồ thực ở bên trong.
    now = datetime.now(timezone.utc)
    return f"{learner_id} lúc {now.isoformat()}"
```

Kết quả của cùng đầu vào `learner_id` khác nhau theo thời điểm chạy. Điều này không sai nếu chức năng cần thời gian hiện tại, nhưng làm kiểm thử mong đợi một chuỗi chính xác trở nên kém chủ động.

### 12.2. Truyền giá trị thời gian như một tham số

```python
from datetime import datetime, timezone


def make_message(
    learner_id: str, *, recorded_at: datetime
) -> str:
    return f"{learner_id} lúc {recorded_at.isoformat()}"


fixed_time = datetime(2026, 1, 2, 9, 30, tzinfo=timezone.utc)
assert make_message(
    "sv-01", recorded_at=fixed_time
) == "sv-01 lúc 2026-01-02T09:30:00+00:00"
```

Hàm `make_message` giờ chỉ **định dạng dữ liệu được cung cấp**. Thành phần gọi hàm quyết định **thời điểm nào** được dùng và có thể truyền cùng một thời điểm trong nhiều bước của một giao dịch nghiệp vụ.

### 12.3. Hai cách đưa dependency vào

| Cách | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| Truyền **giá trị** | `recorded_at=datetime(...)` | Chỉ cần một dữ kiện ở lần gọi |
| Truyền **khả năng/hành vi** | `clock.now()` hoặc `get_now()` | Hàm cần chủ động yêu cầu thời gian trong quá trình chạy |
| Truyền **giao diện dịch vụ** | `repository.get/save` | Nhiều thao tác và trạng thái tài nguyên có vòng đời |

Không nên tiêm một hệ thống đối tượng lớn nếu chỉ cần một giá trị nguyên đơn giản. Mục tiêu là **giảm phụ thuộc ẩn**, không phải tăng độ trừu tượng bằng mọi giá.

## 13. Truyền một hàm như dependency

Trong Python, hàm có thể được truyền như một giá trị. Đây là cách nhẹ để đưa hành vi thay thế vào thuật toán.

### 13.1. Truyền cách tính phí

```python
from collections.abc import Callable, Iterable


def total_cost(
    items: Iterable[int],
    *,
    price_of: Callable[[int], int],
) -> int:
    total = 0
    for item_id in items:
        total += price_of(item_id)
    return total


prices = {101: 20, 102: 35, 103: 50}
assert total_cost(
    [101, 103],
    price_of=lambda item_id: prices[item_id],
) == 70
```

Hàm `total_cost` không cần biết giá được lấy từ **dict, cache hay database**. Nó chỉ yêu cầu một hành vi: từ mã sản phẩm (ở đây là số nguyên) trả đơn giá nguyên.

Tuy nhiên, nếu `price_of` gọi mạng hoặc có tác động phụ, **hàm tổng hợp không còn thuần** trong thực thi thực tế; kết quả cũng có thể thay đổi giữa các lượt. Truyền dependency làm sự phụ thuộc rõ ràng hơn, không biến một tài nguyên ngoài thành hàm thuần.

### 13.2. Truyền chính sách thay vì dùng cờ khó hiểu

```python
from collections.abc import Callable, Sequence


def select_scores(
    scores: Sequence[int],
    *,
    accept: Callable[[int], bool],
) -> list[int]:
    return [score for score in scores if accept(score)]


scores = [30, 60, 75, 90]
assert select_scores(
    scores,
    accept=lambda score: score >= 70,
) == [75, 90]
```

Đây là **truyền hành vi** (*higher-order function*), không nhất thiết là một hệ thống dependency injection phức tạp. Nó cho phép thuật toán duyệt dữ liệu tái sử dụng **quy tắc chọn** được truyền rõ từ bên ngoài.

### 13.3. Hàm được truyền cũng có thể mang trạng thái

Một closure có thể đọc/ghi biến được đóng trong phạm vi xung quanh; một callable object cũng có thể lưu bộ đếm hay cache. Vì vậy, **“nhận callback” không tự bảo đảm không có tác động phụ**. Nếu yêu cầu tính thuần hoặc thread-safety, phải quy định trong **hợp đồng của callback** và kiểm thử.

## 14. Tình huống xuyên suốt: hoàn thành bài học với repository và đồng hồ

Xét nghiệp vụ: học viên `sv-01` đánh dấu hoàn thành `logic-01`. Hệ thống cần:

1. Kiểm tra mã bài nằm trong danh mục bài hợp lệ.
2. Đọc tiến độ học viên hiện tại.
3. Nếu bài đã hoàn thành, **không ghi lại** và không tăng phiên bản.
4. Nếu chưa hoàn thành, tạo tiến độ mới với bài vừa thêm, thời điểm cập nhật và phiên bản tăng một.
5. Yêu cầu kho lưu trữ ghi trạng thái mới, có kiểm tra phiên bản cũ.

Một cách thiết kế khó kiểm thử là để hàm nghiệp vụ **tự kết nối DB** và **tự đọc đồng hồ hệ thống**:

```python
# Phác thảo không nên dùng trực tiếp trong ứng dụng:
#
# def complete_lesson_hidden(learner_id, lesson_id):
#     db = create_production_connection()
#     current = db.query(learner_id)
#     updated_at = datetime.now(timezone.utc)
#     ...
#     db.save(...)
#
# Lỗi thiết kế: kết nối và thời gian bị ẩn trong hàm nghiệp vụ.
```

Chúng ta sẽ truyền **repository** và **clock** qua tham số chỉ theo tên. Điều này không làm mất yêu cầu lưu dữ liệu, nhưng tách **quyết định nghiệp vụ** khỏi **cách cung cấp hạ tầng**.

### 14.1. Định nghĩa bản ghi trạng thái bất biến

```python
from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class Progress:
    learner_id: str
    completed: frozenset[str]
    version: int = 0
    updated_at: datetime | None = None
```

Trường `completed` sử dụng `frozenset` chứa các mã bài là chuỗi; vì vậy khi tạo trạng thái mới, các bài đã hoàn thành của phiên bản cũ không bị sửa tại chỗ. `version` sẽ hỗ trợ kiểm tra xung đột khi ghi. `updated_at` chỉ được thay khi có cập nhật thực sự.

**Ranh giới mô hình:** đây là bản ghi minh họa, không phải toàn bộ mô hình quản lý tiến độ sản xuất. Ví dụ chưa chứa điểm, lịch sử nộp bài, phân quyền, thông tin khóa học hoặc quy tắc chứng nhận.

### 14.2. Định nghĩa khả năng cần thiết bằng `Protocol`

```python
class ProgressRepository(Protocol):
    def get(self, learner_id: str) -> Progress:
        """Đọc tiến độ; ném KeyError khi không tồn tại."""
        ...

    def save(
        self,
        progress: Progress,
        *,
        expected_version: int,
    ) -> None:
        """Ghi khi phiên bản hiện hành vẫn đúng expected_version.

        Nếu xung đột phải báo lỗi; không âm thầm ghi đè.
        """
        ...


class Clock(Protocol):
    def now(self) -> datetime:
        """Trả thời điểm hiện tại."""
        ...
```

`ProgressRepository` và `Clock` mô tả **những thao tác nghiệp vụ cần**, không ràng buộc ngay với PostgreSQL, SQLite, API, file hay một thư viện đồng hồ cụ thể. Đây là cách **phụ thuộc vào giao diện** (*depend on abstractions*) ở quy mô vừa phải.

Trong Python, `Protocol` hỗ trợ kiểm tra kiểu theo **cấu trúc**: đối tượng có các phương thức tương ứng có thể phù hợp mà không nhất thiết kế thừa trực tiếp. Điều này chủ yếu được các công cụ kiểu tĩnh sử dụng; **annotation không tự kiểm chứng hoàn toàn giao diện khi chạy**.

### 14.3. Logic nghiệp vụ nhận dependency tường minh

```python
def complete_lesson(
    learner_id: str,
    lesson_id: str,
    *,
    catalog: frozenset[str],
    repository: ProgressRepository,
    clock: Clock,
) -> Progress:
    """Ghi tiến độ mới; trả Progress đã lưu hoặc Progress hiện có.

    Các dependency repository, clock do nơi gọi cung cấp.
    """
    if not isinstance(learner_id, str) or not learner_id:
        raise ValueError("learner_id không hợp lệ")
    if (
        not isinstance(lesson_id, str)
        or not lesson_id
        or lesson_id not in catalog
    ):
        raise ValueError("lesson_id không thuộc catalog")

    current = repository.get(learner_id)
    if current.learner_id != learner_id:
        raise ValueError("Repository trả sai learner_id")
    if not current.completed <= catalog:
        raise ValueError("Dữ liệu tiến độ không phù hợp catalog")
    if current.version < 0:
        raise ValueError("Phiên bản tiến độ không hợp lệ")

    # Idempotent về trạng thái: không ghi lại nếu đã hoàn thành.
    if lesson_id in current.completed:
        return current

    proposed = replace(
        current,
        completed=current.completed | {lesson_id},
        version=current.version + 1,
        updated_at=clock.now(),
    )
    repository.save(
        proposed,
        expected_version=current.version,
    )
    return proposed
```

Đọc chữ ký ta biết ngay các đầu vào:

- `learner_id`, `lesson_id`: dữ liệu nghiệp vụ.
- `catalog`: danh mục bài được phép hoàn thành.
- `repository`: khả năng đọc/ghi tiến độ.
- `clock`: nguồn cung cấp thời gian.

Phần `*` bắt buộc truyền các dependency **theo tên**, giúp tránh nhầm giữa những đối tượng đóng vai trò khác nhau.

### 14.4. Bất biến và hậu điều kiện

Đặt `C` là tập bài đã hoàn thành và `U` là tập mã bài hợp lệ. Nếu `C ⊆ U` và `x ∈ U` thì:

```text
C' = C ∪ {x}
⇒ C' ⊆ U
⇒ C ⊆ C'.
```

Do đó, phép cập nhật **không làm mất bài đã hoàn thành** và vẫn giữ các mã thuộc catalog. Nếu x đã thuộc C, kết quả `C' = C`; hàm không ghi để giữ đúng hợp đồng idempotent về nội dung và phiên bản.

**Quan trọng:** việc gọi `repository.save` được thiết kế để báo xung đột phiên bản. Nếu cách hiện thực thật không thực hiện kiểm tra đó **nguyên tử**, lời gọi rõ ràng cũng không thể ngăn tình trạng mất cập nhật giữa nhiều tiến trình.

## 15. Hiện thực dependency và kiểm thử không cần cơ sở dữ liệu

Một lợi ích của giao diện `ProgressRepository` là có thể cung cấp một **fake** lưu trong bộ nhớ cho kiểm thử. Fake mô phỏng hành vi thiết yếu, không cần kết nối DB thật.

### 15.1. Fake repository và đồng hồ cố định

```python
class VersionConflict(Exception):
    pass


class InMemoryProgressRepository:
    def __init__(self, records: dict[str, Progress]) -> None:
        self._records = dict(records)
        self.read_calls = 0
        self.save_calls = 0

    def get(self, learner_id: str) -> Progress:
        self.read_calls += 1
        return self._records[learner_id]

    def save(
        self,
        progress: Progress,
        *,
        expected_version: int,
    ) -> None:
        current = self._records[progress.learner_id]
        if current.version != expected_version:
            raise VersionConflict("Dữ liệu đã được cập nhật")
        if progress.version != expected_version + 1:
            raise ValueError("Phiên bản đề xuất không liên tiếp")
        self._records[progress.learner_id] = progress
        self.save_calls += 1


class FixedClock:
    def __init__(self, instant: datetime) -> None:
        self._instant = instant
        self.calls = 0

    def now(self) -> datetime:
        self.calls += 1
        return self._instant
```

Fake này là mô hình **tuần tự**. Hai thao tác “đọc phiên bản hiện hành” và “ghi” trong `save` **không được bảo vệ bằng khóa**; vì vậy nó **không phải** một repository an toàn cho nhiều luồng hoặc nhiều tiến trình. Mục tiêu là kiểm thử **hợp đồng nghiệp vụ** trước khi kiểm thử riêng adapter DB.

### 15.2. Kiểm thử đường thành công

Các đoạn mã mục 15 giả sử những lớp ở mục 14 đã được định nghĩa trong cùng ngữ cảnh:

```python
catalog = frozenset({"cs-01", "logic-01", "db-01"})
original = Progress(
    learner_id="sv-01",
    completed=frozenset({"cs-01"}),
)
repo = InMemoryProgressRepository({"sv-01": original})
fixed = datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc)
clock = FixedClock(fixed)

updated = complete_lesson(
    "sv-01",
    "logic-01",
    catalog=catalog,
    repository=repo,
    clock=clock,
)

assert original.completed == frozenset({"cs-01"})
assert original.version == 0
assert updated.completed == frozenset({"cs-01", "logic-01"})
assert updated.version == 1
assert updated.updated_at == fixed
assert repo.get("sv-01") == updated
assert repo.save_calls == 1
assert clock.calls == 1
```

Kiểm thử không phải **giả vờ sửa đồng hồ hệ điều hành**. Ta chỉ truyền vào một đối tượng `FixedClock` trả thời điểm đã định, do đó kết quả chính xác, lặp lại được.

### 15.3. Kiểm thử tính idempotent

```python
same = complete_lesson(
    "sv-01",
    "logic-01",
    catalog=catalog,
    repository=repo,
    clock=clock,
)

assert same is updated
assert repo.save_calls == 1    # Không có lần ghi thứ hai.
assert clock.calls == 1       # Không lấy thời gian mới nếu không đổi.
```

Đây là **idempotency của phép chuyển trạng thái** với cùng bài đã hoàn thành. Nó không có nghĩa toàn hệ thống tự đạt **exactly-once processing** khi mạng lỗi; việc gửi sự kiện và xác nhận vẫn cần thiết kế độc lập.

### 15.4. Kiểm thử đầu vào sai trước khi đụng vào repository

```python
reads_before = repo.read_calls

try:
    complete_lesson(
        "sv-01",
        "unknown-lesson",
        catalog=catalog,
        repository=repo,
        clock=clock,
    )
except ValueError:
    pass
else:
    raise AssertionError("Phải từ chối bài không thuộc catalog")

assert repo.read_calls == reads_before
assert repo.save_calls == 1
```

Kết quả kiểm thử cho thấy **xác thực dữ liệu trước truy cập hạ tầng** giúp giảm tác động không cần thiết. Tùy nghiệp vụ, vẫn có những kiểm tra phải làm **sau khi đọc** dữ liệu hiện tại.

### 15.5. Đồng hồ hệ thống chỉ được đưa vào ở ranh giới

```python
class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)
```

Trong ứng dụng thật, nơi lắp ghép các thành phần (*composition root*) có thể chọn `SystemClock`. Trong kiểm thử, thay bằng `FixedClock` mà **không cần sửa `complete_lesson`**.

## 16. Dependency injection là cách cung cấp phụ thuộc, không chỉ một thư viện

**Dependency injection (DI)** nghĩa là một thành phần **nhận** các dependency nó cần từ phía bên ngoài thay vì tự tạo hoặc tự tìm ngầm bên trong. Có nhiều dạng:

| Dạng | Cách thực hiện | Phù hợp khi |
| --- | --- | --- |
| **Function/parameter injection** | Truyền `repository=...` vào lời gọi | Hàm thuần hoặc hàm nghiệp vụ ít trạng thái |
| **Constructor injection** | Truyền dependency khi khởi tạo đối tượng | Một service sử dụng cùng dependency qua nhiều phương thức |
| **Setter/property injection** | Gán dependency sau khi tạo đối tượng | Cần cấu hình thay thế, nhưng phải kiểm soát trạng thái chưa sẵn sàng |
| **Factory injection** | Truyền khả năng tạo tài nguyên khi cần | Mỗi tác vụ cần phiên tài nguyên riêng |

Không nhất thiết phải dùng một **DI container** hoặc framework để có DI. Một lời gọi Python cung cấp `repository` và `clock` đúng cách đã là dạng DI.

### 16.1. Constructor injection cho service

```python
class ProgressService:
    def __init__(
        self,
        repository: ProgressRepository,
        clock: Clock,
        catalog: frozenset[str],
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._catalog = catalog

    def complete(self, learner_id: str, lesson_id: str) -> Progress:
        return complete_lesson(
            learner_id,
            lesson_id,
            catalog=self._catalog,
            repository=self._repository,
            clock=self._clock,
        )


service = ProgressService(repo, clock, catalog)
assert service.complete("sv-01", "logic-01") == updated
```

Các dependency được lưu trong đối tượng service, rồi các phương thức dùng lại. **Không cần truyền cả repository và clock ở từng lời gọi phương thức** nếu chúng là phụ thuộc ổn định của service.

### 16.2. Sơ đồ quan hệ

```mermaid
flowchart TD
    ENTRY["Composition root"] --> SERVICE["ProgressService"]
    ENTRY --> CLOCK["SystemClock / FixedClock"]
    ENTRY --> REPO["DB Repository / Fake Repository"]
    SERVICE --> LOGIC["complete_lesson"]
    LOGIC --> IREPO["ProgressRepository (Protocol)"]
    LOGIC --> ICLOCK["Clock (Protocol)"]
    REPO -. thực hiện .-> IREPO
    CLOCK -. thực hiện .-> ICLOCK
```

Sơ đồ phân biệt **logic sử dụng giao diện** với **thành phần cụ thể thực hiện giao diện**. Các mũi tên không có nghĩa mọi đối tượng đều chạy trong một tiến trình hoặc mọi chức năng đều cần lớp đối tượng phức tạp.

### 16.3. Đừng đặt dependency ở nơi không có trách nhiệm

Ví dụ hàm `completion_rate` chỉ cần hai số. Nếu bắt nó nhận `repository`, `logger`, `http_client` và `clock` để “đồng nhất với framework”, giao diện trở nên cồng kềnh và làm tăng phụ thuộc vô ích.

**Nguyên tắc:** truyền **đúng khả năng tối thiểu** cần cho nhiệm vụ; những giá trị đã có không nên bị biến thành service chỉ để giống một mẫu kiến trúc.

## 17. Composition root: nơi lắp ghép hạ tầng với logic

**Composition root** là ranh giới ở đó chương trình chọn các hiện thực cụ thể, khởi tạo tài nguyên và nối chúng với các hàm/service nghiệp vụ.

Trong một ứng dụng:

```text
Khởi động ứng dụng
    |
    +-- Đọc cấu hình, xác nhận biến môi trường
    +-- Tạo kết nối/adapter repository
    +-- Tạo nguồn thời gian, logger, HTTP client
    +-- Lắp ProgressService(repository, clock, catalog)
    +-- Chạy handler/API/job
    +-- Đóng tài nguyên khi kết thúc
```

Hàm nghiệp vụ chỉ thấy những dependency **đã được cung cấp**, không cần biết cách đọc mật khẩu DB từ môi trường, cách mở kết nối hay cách đăng ký logger.

### 17.1. Ví dụ chạy cục bộ không cần DB thật

```python
def run_example() -> Progress:
    local_catalog = frozenset({"cs-01", "logic-01"})
    local_repo = InMemoryProgressRepository({
        "sv-01": Progress(
            learner_id="sv-01",
            completed=frozenset({"cs-01"}),
        )
    })
    local_clock = FixedClock(
        datetime(2026, 11, 1, 12, tzinfo=timezone.utc)
    )
    service = ProgressService(
        local_repo,
        local_clock,
        local_catalog,
    )
    return service.complete("sv-01", "logic-01")


assert "logic-01" in run_example().completed
```

**Chỉ vì có composition root không có nghĩa dependency phải là global**. Một hàm khởi tạo có thể tạo các đối tượng cần thiết và truyền chúng trực tiếp vào những phần của chương trình sở hữu vòng đời phù hợp.

### 17.2. Nơi cấp phát cũng là nơi cân nhắc giải phóng

Kết nối DB, HTTP client, tệp hay transaction không chỉ là tham số: chúng có **vòng đời tài nguyên**.

```python
# Phác thảo: có thể dùng context manager của thư viện thật.
#
# with open_repository(config) as repository:
#     service = ProgressService(
#         repository=repository,
#         clock=SystemClock(),
#         catalog=catalog,
#     )
#     handle_requests(service)
#
# Khi rời with, repository được đóng theo hợp đồng của adapter.
```

Không nên tạo một kết nối mới cho mỗi phép tính đơn giản hoặc giữ mãi một phiên giao dịch trong một singleton toàn cục nếu vòng đời đó không phù hợp với tài nguyên và cách chạy đồng thời.

## 18. Hàm trả về kết quả, hay tự thực hiện hành động?

Đôi khi nên tách một hàm **quyết định việc phải làm** khỏi một hàm **thực hiện tác động bên ngoài**.

Ví dụ:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Notification:
    learner_id: str
    subject: str
    message: str


def compose_notification(
    learner_id: str,
    lesson_title: str,
) -> Notification:
    return Notification(
        learner_id=learner_id,
        subject="Hoàn thành bài học",
        message=f"Bạn đã hoàn thành: {lesson_title}",
    )


notification = compose_notification(
    "sv-01", "Logic mệnh đề"
)
assert notification.learner_id == "sv-01"
assert "Logic mệnh đề" in notification.message
```

Hàm `compose_notification` **trả về dữ liệu mô tả thông báo**, không gửi email. Một thành phần khác có thể quyết định gửi qua email, ghi vào queue hoặc lưu làm lịch sử.

### 18.1. Lợi ích của việc tách

- Logic tạo nội dung có thể kiểm thử chỉ bằng **đầu vào và đầu ra**.
- Thành phần gửi có thể được thay thế theo môi trường.
- Khi gửi lỗi, chương trình còn có **một mô tả thông báo** để retry hoặc ghi nhận.
- Có thể chuẩn hóa bước kiểm tra quyền, giới hạn và logging ở ranh giới I/O.

### 18.2. Không thể hoàn tác tác động bên ngoài bằng gán lại biến

Giả sử hàm gửi email thành công rồi phát sinh ngoại lệ khi cập nhật DB. Việc tạo lại một đối tượng `Progress` cũ **không thu hồi email đã gửi**.

Khi một quy trình cần đồng bộ nhiều hệ thống, có thể phải dùng **transaction**, *outbox pattern*, tác vụ bù trừ hoặc idempotency key. DI giúp **nhìn thấy và thay thế dependency**, nhưng **không tự bảo đảm tính nguyên tử xuyên DB và mạng**.

## 19. Ngoại lệ, kết quả không tìm thấy và lỗi hạ tầng

Hàm có thể thất bại vì ba nhóm nguyên nhân khác nhau:

1. **Đầu vào sai hợp đồng:** mã bài rỗng, tỷ lệ không hợp lệ, kích thước âm.
2. **Kết quả hợp lệ nhưng không tồn tại:** tìm học viên không có trong một tập dữ liệu, tìm phần tử không thấy.
3. **Lỗi vận hành:** hết kết nối DB, timeout mạng, ghi dữ liệu xung đột hoặc bị từ chối quyền truy cập.

Không nên gộp mọi trường hợp thành `return None` nếu điều đó khiến người gọi không biết có nên **hiển thị “không tìm thấy”**, **sửa dữ liệu** hay **thử lại**.

### 19.1. Ví dụ giá trị tùy chọn cho tìm kiếm

```python
def find_first(
    values: list[str], target: str
) -> int | None:
    for index, value in enumerate(values):
        if value == target:
            return index
    return None


assert find_first(["A", "B"], "B") == 1
assert find_first(["A", "B"], "C") is None
```

`None` ở đây có nghĩa **không thấy phần tử**, không có I/O hoặc lỗi hạ tầng. Nếu danh sách không hợp lệ thì cần xác định riêng chính sách kiểm tra.

### 19.2. Không giả định ghi thất bại đồng nghĩa chưa ghi

Một yêu cầu ghi DB qua mạng có thể **đã được máy chủ chấp nhận** nhưng client mất phản hồi. Khi đó, việc bắt ngoại lệ và retry mù quáng có thể tạo **bản ghi trùng** hoặc phát nhiều sự kiện.

Cần thiết kế **idempotency**, kiểm tra trạng thái hiện tại, định danh yêu cầu hoặc transaction tùy loại thao tác. Một giao diện repository tốt nên công bố **ngữ nghĩa lỗi và retry** trong hợp đồng, không chỉ tên phương thức `save`.

### 19.3. Không nuốt mọi ngoại lệ

```python
# Nguy hiểm nếu không rõ ngữ nghĩa:
# try:
#     repository.save(progress)
# except Exception:
#     return progress
#
# Trả "thành công" dù save có thể thất bại.
```

Chỉ bắt những nhóm lỗi có cách xử lý xác định. Nếu không có cách phục hồi, nên để ngoại lệ đi lên lớp ứng dụng phù hợp, nơi có thể ghi log và trả phản hồi lỗi chính xác.

## 20. Trạng thái phiên bản và cập nhật đồng thời

Hai yêu cầu có thể đọc cùng một tiến độ `version=7`, rồi tính hai trạng thái mới khác nhau:

```text
Trạng thái ban đầu: {cs-01}, version 7

A đọc version 7, thêm logic-01 -> đề xuất version 8
B đọc version 7, thêm db-01    -> đề xuất version 8

Nếu B ghi đè sau A:
  thay đổi logic-01 có thể bị mất.
```

Đối tượng `Progress` bất biến giúp mỗi yêu cầu giữ được **bản trạng thái riêng**, nhưng không giải quyết việc **ai được ghi phiên bản mới vào nơi lưu trữ chính thức**.

### 20.1. Hợp đồng kiểm tra phiên bản tại DB

Ví dụ lệnh SQL mang tính minh họa:

```sql
UPDATE course_progress
SET completed_payload = :payload,
    updated_at = :updated_at,
    version = :expected_version + 1
WHERE learner_id = :learner_id
  AND version = :expected_version;
```

Repository cần kiểm tra **số hàng được cập nhật**. Nếu 0, phải phân biệt bản ghi không có hoặc có xung đột phiên bản theo hợp đồng; không được coi đó là thành công.

Trong một transaction phù hợp, điều kiện `version = expected_version` và thao tác tăng phiên bản được thực thi cùng **một câu lệnh cập nhật nguyên tử** ở DB. Mã fake ở mục 15 chỉ mô phỏng việc kiểm tra phiên bản **trong một luồng tuần tự**.

### 20.2. Cách xử lý xung đột

Nếu một thao tác có thể áp dụng lại:

1. Đọc lại trạng thái mới.
2. Kiểm tra yêu cầu đã được áp dụng hay chưa.
3. Nếu chưa, tính một trạng thái đề xuất từ phiên bản mới.
4. Thử ghi theo chính sách số lần retry và timeout.

Việc thử lại phải xét **tác động phụ**: nếu gửi email trước bước ghi, retry có thể gửi nhiều lần. Cần đặt ranh giới transaction và thông báo đúng vị trí.

### 20.3. Sự phụ thuộc rõ ràng không tự đồng nghĩa thread-safe

Ngay cả khi một service nhận `repository` và `clock` qua constructor, việc chia sẻ **một đối tượng repository không an toàn giữa nhiều luồng** vẫn có thể gây lỗi. Hợp đồng DI phải làm rõ:

- Dependency có thể được **chia sẻ** hay phải tạo riêng cho từng request?
- Có **trạng thái mutable** nội bộ không?
- Việc đọc/ghi có **đồng bộ** hoặc có ràng buộc transaction không?
- Vòng đời dependency kết thúc khi nào?

## 21. Ranh giới mô-đun: công bố giao diện, giấu chi tiết hiện thực

**Mô-đun** là một đơn vị tổ chức mã, thường gom những hàm, lớp, hằng số liên quan và cho phép các phần khác **import**. Trong Python, một tệp `.py` thường là một module. Nhưng “đã tách thành nhiều tệp” **không tự tạo thiết kế tốt**; điều quan trọng là trách nhiệm và hướng phụ thuộc.

Một cách phân trách nhiệm cho ví dụ tiến độ:

| Thành phần khái niệm | Trách nhiệm chính |
| --- | --- |
| `domain` | Quy tắc hoàn thành bài, bất biến tiến độ |
| `ports` | Giao diện `ProgressRepository`, `Clock` |
| `adapters` | Hiện thực đọc/ghi DB, đồng hồ, HTTP, logger |
| `application` | Điều phối thao tác, lỗi, transaction theo use case |
| `entrypoint` | Tạo dependency thật, khởi động ứng dụng, xử lý request |

Đây là **sơ đồ trách nhiệm minh họa**, không phải yêu cầu phải tạo các thư mục hoặc tệp tương ứng cho mọi dự án. Với chương trình nhỏ, một module có các hàm được đặt tên tốt có thể rõ ràng hơn một hệ thống nhiều lớp.

### 21.1. Tránh import vòng

Nếu A import B, B lại import A để dùng một hàm khởi tạo, việc tải module có thể gặp lỗi **module đang khởi tạo dở**. Một dấu hiệu thiết kế cần xem xét là logic nghiệp vụ phải import module “khởi động ứng dụng” chỉ để lấy repository hoặc cấu hình.

Cách tách đơn giản:

```text
entrypoint -> application -> domain/ports
entrypoint -> adapters    -> ports

domain và ports không import entrypoint
```

**Hướng phụ thuộc** rõ hơn khi các thành phần cụ thể dựa vào giao diện do phần nghiệp vụ công bố, thay vì phần nghiệp vụ tự import mọi adapter cụ thể.

### 21.2. Đừng thực hiện I/O nặng khi import module

```python
# Tránh đặt hành động này ở cấp module nếu chỉ import:
#
# repository = connect_to_production_database()
# start_background_worker()
#
# Việc import trong một bài kiểm thử cũng có thể mở DB
# hoặc khởi động worker ngoài ý muốn.
```

Nên lắp dependency và thực hiện hành động khởi động **một cách tường minh ở entrypoint**. Một script độc lập thường dùng:

```python
def main() -> None:
    print("Khởi động chương trình theo cấu hình cụ thể")


if __name__ == "__main__":
    main()
```

Đoạn mã chỉ minh họa **guard cho script**; trong một server hoặc framework, entrypoint có thể do framework gọi theo cách khác. Guard không có tác dụng biến mọi I/O thành an toàn nếu mã import khác đã gây tác động phụ.

## 22. Cấu hình, bí mật và nguồn thời gian cũng là dependency

Không phải dependency nào cũng nên là đối tượng phức tạp. Cấu hình thường có thể được **xác thực một lần ở ranh giới** rồi truyền cho các hàm sử dụng:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class GradingPolicy:
    pass_threshold: float
    max_attempts: int


def classify_attempt(
    score: float,
    *,
    policy: GradingPolicy,
) -> str:
    if score >= policy.pass_threshold:
        return "passed"
    return "retry"


policy = GradingPolicy(pass_threshold=60.0, max_attempts=3)
assert classify_attempt(75.0, policy=policy) == "passed"
```

**Giới hạn ví dụ:** hàm `classify_attempt` chỉ dùng ngưỡng `pass_threshold`, chưa thực thi quy tắc `max_attempts`. Trong ứng dụng thực, nơi tạo `GradingPolicy` phải kiểm tra `0≤pass_threshold≤100`, `max_attempts≥0`, các kiểu dữ liệu và chính sách làm tròn.

### 22.1. Truyền dữ liệu hợp lệ thay vì đọc môi trường mọi nơi

Một mô-đun nghiệp vụ không nên gọi `os.getenv("PASS_THRESHOLD")` ở từng lời gọi nếu giá trị đó là **cấu hình ổn định của ứng dụng**. Cách dễ quản lý hơn:

1. Entry point đọc biến môi trường.
2. Kiểm tra có tồn tại, kiểu và miền hợp lệ.
3. Tạo một bản ghi cấu hình.
4. Truyền cấu hình cho phần dùng nó.

Nếu ứng dụng có **cấu hình động**, cần quy định rõ thời điểm đọc phiên bản mới và cách đồng bộ; không thể giả định mọi tham chiếu tự nhìn thấy một bản chụp nhất quán.

### 22.2. Không đưa bí mật vào log hoặc thông báo lỗi

Credential, token và khóa API là dữ liệu nhạy cảm. Nếu phải được cung cấp cho adapter:

- Giới hạn **phạm vi** thành phần có quyền truy cập.
- Không in, serialize hoặc ghi log nguyên văn bí mật.
- Ưu tiên dịch vụ quản lý bí mật và cơ chế làm mới phù hợp.
- Không giấu việc dùng credential sâu trong hàm tính toán không liên quan.

DI giúp biết **thành phần nào nhận khả năng truy cập**, nhưng không tự thực hiện phân quyền, mã hóa hay lưu trữ bí mật an toàn.

## 23. Dependency injection, service locator và biến toàn cục

So sánh hai cách một hàm tìm repository:

```python
# Cách phụ thuộc ẩn (phác thảo):
#
# def complete_hidden(learner_id, lesson_id):
#     repo = global_services.get("progress_repository")
#     ...

# Cách phụ thuộc tường minh:
#
# def complete_explicit(
#     learner_id, lesson_id, *, repository: ProgressRepository
# ):
#     ...
```

**Service locator** là mô hình nơi một thành phần tìm dependency từ một kho dịch vụ chung. Nó có thể hợp lệ ở một số điểm khởi tạo hạ tầng, nhưng nếu **mọi hàm nghiệp vụ gọi bộ tìm dịch vụ toàn cục**, chữ ký hàm không còn thể hiện nó thật sự cần gì.

### 23.1. Tác hại của dependency ẩn

- Người đọc chữ ký không biết hàm truy cập DB hoặc clock.
- Kiểm thử cần sửa hoặc vá (*patch*) trạng thái toàn cục.
- Thứ tự chạy kiểm thử có thể ảnh hưởng nhau.
- Khó có hai bản cấu hình khác nhau trong cùng một tiến trình.
- Vòng đời tài nguyên không rõ ràng.

### 23.2. Không phải biến toàn cục nào cũng xấu

Một hằng số bất biến như `MAX_SCORE = 100` dùng để mô tả **quy tắc cố định** có thể hoàn toàn hợp lý ở cấp module. Vấn đề là **trạng thái hoặc khả năng bên ngoài bị phụ thuộc ngầm**, nhất là những dependency cần thay theo môi trường, yêu cầu hoặc kiểm thử.

Không nhất thiết tiêm mọi phép toán toán học hoặc hằng số chuẩn. Phân biệt **phụ thuộc gây tác động/có cấu hình** với **khái niệm ổn định, không thay đổi**.

## 24. Giá trị trả về và tác động phụ trong thuật toán đệ quy

Đệ quy cũng sử dụng tham số để **mang trạng thái từng bài toán con** và giá trị trả về để **ghép kết quả**.

### 24.1. Truyền kích thước bài toán con

```python
def factorial(n: int) -> int:
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("n phải là số nguyên không âm")
    if n == 0:
        return 1
    return n * factorial(n - 1)


assert factorial(0) == 1
assert factorial(5) == 120
```

Mỗi lời gọi có **tham số n cục bộ** và trả kết quả của bài toán con. Trong mô hình số học đơn vị chi phí, thời gian `T(n)=T(n-1)+Θ(1)=Θ(n)`; độ sâu ngăn xếp `Θ(n)`. Với số lớn, chi phí phép nhân theo số bit và giới hạn đệ quy Python phải được xem xét riêng.

### 24.2. Không dùng trạng thái toàn cục để tích lũy một cách không cần thiết

```python
# Không nên dùng một biến total toàn cục để tính:
# global_total = 0
# def sum_rec(values, i):
#     global global_total
#     ...
```

Có thể trả kết quả của bài toán con:

```python
def sum_recursive(values: tuple[int, ...], i: int = 0) -> int:
    if i == len(values):
        return 0
    return values[i] + sum_recursive(values, i + 1)


assert sum_recursive((2, 3, 5)) == 10
```

Hàm trên giả định `i` ban đầu hợp lệ `0≤i≤len(values)`; ví dụ không kiểm tra đầy đủ nếu người gọi truyền i sai. Với dữ liệu dài, cách lặp thường tránh giới hạn stack và phù hợp hơn.

### 24.3. Truyền dependency trong đệ quy

Nếu một thuật toán đệ quy cần **quy tắc đánh giá** từ bên ngoài, có thể truyền quy tắc đó qua tham số và giữ nó không đổi ở các lời gọi con. Nhưng phải cân nhắc:

- Mỗi lời gọi có cần truy cập dịch vụ ngoài không?
- Có thể **tải dữ liệu một lần** ở tầng điều phối rồi đệ quy trên dữ liệu thuần không?
- Dependency có trạng thái mutable hay cache cần đồng bộ không?

Gọi database ở **mỗi nút cây đệ quy** có thể tạo rất nhiều truy vấn. Một giao diện đẹp chưa bảo đảm hiệu năng tốt nếu mô hình tương tác với I/O chưa phù hợp.

## 25. Chi phí của tham số và giá trị trả về

Khi truyền một tham chiếu tới đối tượng trong Python, lời gọi thông thường **không sao chép toàn bộ danh sách/đối tượng**. Vì vậy, truyền một list có n phần tử như một tham số không tự tạo chi phí `Θ(n)`.

```python
def count_lessons(lessons: list[str]) -> int:
    return len(lessons)


lessons = ["cs-01", "logic-01"]
assert count_lessons(lessons) == 2
```

Tuy nhiên, nếu hàm **duyệt**, **sao chép** hoặc **serialize** nội dung thì chi phí phụ thuộc kích thước:

| Thao tác trong Python | Chi phí thường gặp |
| --- | --- |
| Truyền tham chiếu list vào hàm | `O(1)` cho bản thân thao tác truyền trong mô hình thông thường |
| `len(list)` | `O(1)` |
| `list.copy()` | `O(n)` cho n phần tử ở cấp ngoài |
| `tuple(list)` | `O(n)` khi xây tuple mới từ list |
| `sum(numbers)` | `O(n)` phép cộng |
| Trả danh sách đã được tạo | Không tự sao chép các phần tử chỉ vì có `return` |
| Tạo bản sao sâu | Phụ thuộc đồ thị dữ liệu, có thể lớn hoặc không hỗ trợ |

### 25.1. Trả về cấu trúc mutable và quyền sở hữu

```python
def get_items_bad() -> list[str]:
    # Phác thảo: trả thẳng danh sách dùng chung của module.
    return shared_items
```

Nếu `shared_items` là danh sách mutable được giữ trong module, người gọi có thể sửa trạng thái chung ngoài ý muốn. Khi công bố một giao diện:

- Có thể trả **bản sao** nếu muốn người gọi sửa độc lập.
- Có thể trả **tuple/frozenset** nếu dữ liệu phù hợp và cần ảnh chụp bất biến.
- Có thể trả một **giao diện chỉ đọc**, nhưng phải phân biệt **view đang thay đổi** với **snapshot độc lập**.
- Có thể công bố phương thức thao tác có kiểm soát thay vì trả trực tiếp cấu trúc nội bộ.

Quyền sở hữu dữ liệu là một phần của hợp đồng hàm, không chỉ là vấn đề tối ưu bộ nhớ.

### 25.2. Chi phí của dependency thật

Một lần gọi `clock.now()`, truy vấn DB, gửi HTTP hay lấy dữ liệu từ đĩa có chi phí và cơ chế lỗi khác nhau. Khi phân tích:

```text
T_total =
  T_logic
  + T_repository
  + T_clock
  + T_network_or_storage (nếu có)
```

Đây là cách **phân rã chi phí có tính khái niệm**, không phải công thức thời gian thực cố định trong môi trường song song. Cần đo và phân tích **các thao tác thực sự** thay vì coi mọi dòng Python là một phép `O(1)` giống nhau.

## 26. Những sai lầm thường gặp khi thiết kế giao diện hàm

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Đảo nhầm tham số cùng kiểu | Logic nghiệp vụ sai nhưng không báo lỗi kiểu | Đặt tên rõ, dùng keyword-only khi phù hợp |
| Dùng `[]` hoặc `{}` làm giá trị mặc định | Nhiều lời gọi chia sẻ đối tượng mutable | Dùng `None` hoặc sentinel riêng rồi tạo mới |
| Tưởng gán lại tham số sẽ đổi biến người gọi | Phán đoán sai trạng thái | Phân biệt rebinding và mutation |
| Tưởng `print` là giá trị trả về | Người gọi nhận `None` thay vì dữ liệu | Dùng `return` để chuyển kết quả |
| Không trả về ở một số nhánh | Kết quả `None` bất ngờ | Thiết kế mọi đường đi của hợp đồng |
| Dùng tuple nhiều trường khó nhớ | Nhầm vị trí các giá trị khi unpack | Dùng bản ghi có tên trường |
| Cho rằng type hints tự xác thực đầu vào | Dữ liệu ngoài miền vẫn vào hàm | Kiểm tra runtime ở ranh giới thích hợp |
| Trả danh sách nội bộ mutable | Người gọi sửa trạng thái chia sẻ | Định nghĩa ownership, trả bản sao hoặc dữ liệu bất biến |
| Hàm nghiệp vụ tự đọc clock/DB/config | Kết quả và kiểm thử phụ thuộc môi trường | Truyền dependency hoặc giá trị từ bên ngoài |
| Bắt mọi ngoại lệ rồi trả thành công | Mất lỗi DB/mạng; báo thành công giả | Chỉ xử lý lỗi đã hiểu, giữ đúng trạng thái kết quả |
| Tin fake repository chứng minh DB thật an toàn | Fake có thể thiếu đồng thời, transaction và lỗi mạng | Kiểm thử adapter và tích hợp riêng |
| Inject mọi dịch vụ vào mọi hàm | Giao diện cồng kềnh, phụ thuộc quá rộng | Truyền khả năng tối thiểu thực sự cần |
| Lấy dependency từ registry toàn cục khắp nơi | Phụ thuộc ẩn, kiểm thử phụ thuộc thứ tự | Lắp ghép tại composition root |
| Khởi tạo kết nối trong lúc import | Import cũng gây I/O hoặc mở tài nguyên | Trì hoãn đến entrypoint/vòng đời rõ ràng |
| Coi DI tự bảo đảm atomicity | Vẫn có lost update hoặc ghi trùng | Dùng transaction, version, idempotency |
| Không xác định vòng đời tài nguyên | Rò kết nối, dùng đối tượng đã đóng | Chủ thể tạo/quản lý phải có cơ chế đóng phù hợp |

## 27. Bài tập thực hành có đáp án

### Bài 1 — Xác định tham số, đối số, kết quả

**Đề:** Với:

```python
def multiply(a: int, b: int) -> int:
    return a * b


answer = multiply(6, 7)
```

Hãy chỉ ra tham số, đối số, giá trị trả về.

**Đáp án:** `a` và `b` là **tham số**; `6` và `7` là **đối số**. Lời gọi trả `42`, được gắn với tên `answer`.

### Bài 2 — Đối số theo tên

**Đề:** Hàm `def span(start: int, end: int, *, inclusive: bool=False): ...`. Cách gọi `span(2, 8, True)` có hợp lệ không? Viết cách gọi đúng.

**Đáp án:** Không hợp lệ vì `inclusive` là tham số **chỉ theo tên**. Gọi `span(2, 8, inclusive=True)` hoặc `span(start=2, end=8, inclusive=True)`.

### Bài 3 — Dấu `/`

**Đề:** Với `def f(x, /, y): return x + y`, `f(x=1,y=2)` có hợp lệ không?

**Đáp án:** Không; `x` chỉ được truyền theo vị trí. `f(1, y=2)` là hợp lệ, kết quả 3.

### Bài 4 — Giá trị mặc định mutable

**Đề:** Hai lời gọi `collect("A")`, `collect("B")` với hàm `def collect(x, items=[]): items.append(x); return items` cho kết quả thế nào?

**Đáp án:** Danh sách mặc định **được chia sẻ** giữa các lời gọi: cả hai kết quả tham chiếu cùng list cuối cùng chứa `["A","B"]`. Sửa bằng `items=None` rồi tạo list mới khi `items is None`.

### Bài 5 — Rebinding hay mutation?

**Đề:** Hàm nhận list `items`, làm `items = items + [1]` nhưng không trả kết quả. List gốc của người gọi có đổi không?

**Đáp án:** Không. Biểu thức tạo list mới và **gán lại tên tham số cục bộ**; người gọi vẫn tham chiếu list cũ. Nếu muốn người gọi nhận giá trị mới, cần `return items` và gán nhận; nếu muốn sửa tại chỗ, phải mô tả tác động phụ rõ ràng.

### Bài 6 — `return` khác `print`

**Đề:** `def show(x): print(x)`. Biến `y=show(5)` nhận gì?

**Đáp án:** Lệnh `print` ghi 5 ra đầu ra chuẩn, còn `y is None`. Muốn trả số 5 cho người gọi thì dùng `return x`.

### Bài 7 — Thiết kế kết quả tìm kiếm

**Đề:** Một hàm tìm vị trí phần tử trong list phải trả `None` nếu không có. Vì sao kết quả 0 không được dùng làm dấu “không tìm thấy”?

**Đáp án:** Chỉ số **0** là vị trí hợp lệ của phần tử đầu. Dùng `int | None` hoặc kiểu kết quả có trạng thái riêng để không trộn “không có” với vị trí đầu.

### Bài 8 — Truyền đồng hồ

**Đề:** Một hàm tạo thông báo dùng `datetime.now()` bên trong nên kiểm thử chuỗi đầu ra khó ổn định. Hãy nêu một cách sửa.

**Đáp án:** Truyền `recorded_at` qua tham số chỉ theo tên, hoặc truyền `Clock` có phương thức `now()`. Trong kiểm thử cung cấp thời điểm cố định; trong ứng dụng thật dùng đồng hồ hệ thống tại composition root.

### Bài 9 — Tạo fake repository

**Đề:** Logic hoàn thành bài nhận `repository` có `get` và `save`. Vì sao một fake lưu trong dict giúp kiểm thử nhanh hơn mà vẫn chưa chứng minh ứng dụng không mất cập nhật trong DB thật?

**Đáp án:** Fake cho phép kiểm tra hành vi mà không cần hạ tầng, thời gian chờ hoặc dữ liệu DB thật. Nhưng nó có thể không mô phỏng **transaction, xung đột đồng thời, lỗi mạng, timeout và ràng buộc DB**. Cần kiểm thử adapter và tích hợp riêng.

### Bài 10 — Trường hợp không thay đổi

**Đề:** Học viên đã hoàn thành bài `logic-01` và cùng yêu cầu đến lần nữa. Theo hợp đồng ở mục 14, hàm có nên tăng `version` hoặc gọi `clock.now()` không?

**Đáp án:** **Không.** Hàm trả trạng thái hiện tại, không ghi lại và không cập nhật thời điểm; kiểm thử có thể xác nhận `save_calls` và `clock.calls` không tăng.

### Bài 11 — Xung đột phiên bản

**Đề:** A và B cùng đọc `version=7`, cả hai dự kiến ghi `version=8`. Sau khi A ghi thành công, B nên được xử lý thế nào?

**Đáp án:** Repository cần **từ chối ghi theo expected_version=7** khi trạng thái hiện tại đã là 8. Nếu nghiệp vụ cho phép retry, B phải đọc lại trạng thái, tính lại thay đổi và ghi theo phiên bản mới; không ghi đè vô điều kiện.

### Bài 12 — Chọn mức trừu tượng

**Đề:** Một hàm chỉ cần tính `score >= threshold`. Có cần inject repository, HTTP client, clock và logger không?

**Đáp án:** Không. Truyền `score` và `threshold` là đủ nếu không có yêu cầu khác. Phụ thuộc tối thiểu giúp hàm dễ hiểu, kiểm thử và tái sử dụng.

### Bài 13 — Phân biệt dữ liệu và khả năng

**Đề:** Một hàm cần tạo báo cáo tại **thời điểm đã chốt trước đó**. Nên truyền `recorded_at` hay `Clock`?

**Đáp án:** Nếu nghiệp vụ yêu cầu dùng một **thời điểm đã được xác định**, truyền chính giá trị `recorded_at` là giao diện đơn giản và chính xác hơn. Chỉ truyền `Clock` khi hàm thực sự cần **chủ động lấy thời gian** trong quá trình xử lý.

### Bài 14 — Sửa dependency ẩn

**Đề:** Hàm `notify(learner_id)` tự đọc global `MAILER` và global `CURRENT_COURSE`. Hãy đề xuất chữ ký rõ nghĩa hơn.

**Đáp án tham khảo:**

```python
from typing import Protocol


class Mailer(Protocol):
    def send(self, recipient: str, message: str) -> None:
        ...


def notify(
    learner_id: str,
    *,
    course_id: str,
    mailer: Mailer,
) -> None:
    message = f"Thông báo cho {learner_id}, khóa {course_id}"
    mailer.send(learner_id, message)
```

Ở đây `recipient` chỉ là mã học viên cho mục đích minh họa; một hệ thống email thật cần **địa chỉ người nhận hợp lệ, quyền gửi, định dạng, retry và xử lý lỗi**. Điểm chính là cả `course_id` và `mailer` được truyền tường minh thay vì lấy từ biến toàn cục.

### Bài 15 — Trạng thái mutable của đối tượng trả về

**Đề:** Một hàm trả trực tiếp `self._items` là list nội bộ. Người gọi thực hiện `result.clear()`. Điều gì có thể xảy ra?

**Đáp án:** List nội bộ bị xóa phần tử do **aliasing**, dù đối tượng quản lý chưa cho phép thao tác xóa qua API chính thức. Có thể trả tuple, bản sao hoặc một đối tượng đọc phù hợp; cần phân biệt **ảnh chụp** với **góc nhìn trực tiếp**.

### Bài 16 — Phân biệt lỗi mạng và không có dữ liệu

**Đề:** Hàm `find_learner` trả `None` khi học viên không tồn tại. Nếu truy vấn DB bị timeout, có nên trả `None` không?

**Đáp án:** Thường **không**: timeout không chứng minh bản ghi không tồn tại. Cần báo lỗi vận hành hoặc kết quả có trạng thái lỗi riêng để người gọi quyết định retry, thông báo hoặc ghi log.

## 28. Checklist thiết kế hàm và mô-đun

Trước khi công bố một hàm trong module, hãy tự kiểm:

1. **Tên hàm** có mô tả hành động hoặc giá trị được tính không?
2. **Tham số** đã nêu đầy đủ dữ liệu và dependency thực sự cần chưa?
3. Các tham số cùng kiểu dễ nhầm có nên là **keyword-only** không?
4. **Giá trị mặc định** có phải là đối tượng mutable dùng chung ngoài ý muốn không?
5. Có phân biệt **không cung cấp**, **cung cấp `None`** và giá trị bình thường khi nghiệp vụ cần không?
6. **Kiểu và miền đầu vào** đã được mô tả/kiểm tra ở ranh giới thích hợp chưa?
7. **Đường trả về** nào cũng đáp ứng hợp đồng, kể cả trường hợp rỗng và lỗi?
8. Người gọi có cần biết **hàm sửa đối tượng được truyền vào** không?
9. Hàm có đọc **đồng hồ, biến môi trường, trạng thái toàn cục, file, mạng, DB** ở nơi không rõ ràng không?
10. Dependency có thể là **một giá trị hoặc callback nhỏ** thay vì cả một service lớn không?
11. Mô-đun nghiệp vụ có phụ thuộc vào **giao diện** thay vì import thẳng adapter sản xuất không?
12. **Composition root** có quản lý việc tạo và đóng tài nguyên không?
13. Test có thể truyền **fixed clock**, **fake repository** hoặc **fake notifier** và kiểm tra kết quả lặp lại được không?
14. Kiểm thử có xác nhận **không phát sinh tác động phụ khi không cần**, đặc biệt những yêu cầu lặp lại không đổi trạng thái không?
15. Nếu nhiều yêu cầu chạy đồng thời, có cơ chế **transaction/phiên bản/đồng bộ** đúng hợp đồng không?
16. Có nhầm **tính đúng của fake** với **tính đúng của adapter DB/mạng** hay không?
17. Có đo đúng chi phí **sao chép, serialize, truy cập I/O và cấp phát** không?
18. Có tránh **I/O lúc import** và phụ thuộc vòng giữa các module không?

### Bảng ghi nhớ nhanh

| Khái niệm | Điều cần nhớ |
| --- | --- |
| **Parameter** | Tên đại diện đầu vào trong định nghĩa hàm |
| **Argument** | Giá trị/biểu thức được cung cấp khi gọi |
| **Positional argument** | Được ánh xạ theo vị trí |
| **Keyword argument** | Được ánh xạ theo tên tham số |
| **Keyword-only** | Tham số sau dấu `*`, bắt buộc gọi bằng tên |
| **Positional-only** | Tham số trước dấu `/`, bắt buộc gọi bằng vị trí |
| **Mutable default** | Có thể bị chia sẻ giữa nhiều lời gọi nếu sửa tại chỗ |
| **Return** | Trả giá trị cho người gọi, khác với `print` |
| **Mutation** | Sửa nội dung một đối tượng hiện có |
| **Rebinding** | Gắn tên với một đối tượng khác |
| **Aliasing** | Nhiều tên/tham chiếu trỏ cùng đối tượng |
| **Dependency** | Dữ liệu, hành vi hoặc tài nguyên mà thành phần cần |
| **Dependency injection** | Cung cấp dependency từ bên ngoài thay vì tự tìm/ngầm tạo |
| **Protocol/port** | Giao diện mô tả khả năng mà logic cần |
| **Adapter** | Hiện thực cụ thể giao diện bằng DB, file, HTTP, clock |
| **Composition root** | Nơi chọn và lắp các hiện thực cùng vòng đời của chúng |
| **Fake** | Hiện thực thay thế phục vụ kiểm thử theo hành vi cần thiết |
| **Idempotency** | Lặp một thao tác không làm thay đổi kết quả trạng thái thêm lần nữa theo hợp đồng |
| **Optimistic concurrency** | Ghi khi phiên bản hiện tại còn khớp phiên bản đã đọc |

## 29. Kết luận

**Tham số** xác định dữ liệu và khả năng mà hàm cần nhận; **giá trị trả về** xác định thông tin mà hàm cung cấp lại cho người gọi. Một hợp đồng hàm tốt còn nêu **miền hợp lệ, tác động phụ, trạng thái có thể thay đổi và cơ chế báo lỗi**. Trong Python, hiểu rõ tham số theo vị trí/tên, giá trị mặc định, `*args`, `**kwargs`, mutation và rebinding giúp tránh những lỗi tinh vi ngay cả ở hàm ngắn.

**Truyền sự phụ thuộc rõ ràng** là bước tiếp theo để chương trình có cấu trúc: thay vì để logic nghiệp vụ âm thầm đọc DB, đồng hồ, biến toàn cục hoặc mạng, ta truyền **giá trị**, **callback** hay **giao diện** cần thiết vào hàm hoặc service. Điều này giúp kiểm thử bằng fake, cô lập tác động phụ, thay thế môi trường thực thi và dễ nhìn thấy ranh giới trách nhiệm giữa các module.

Tuy nhiên, DI không thay thế **kiểm tra đầu vào, transaction, đồng bộ, idempotency, quản lý tài nguyên hay phân tích hiệu năng**. Chúng vẫn phải được thiết kế và kiểm chứng theo hợp đồng của hệ thống. Khi chọn **giao diện nhỏ, rõ ý định**, trả **giá trị có ý nghĩa** và làm **dependency hiển lộ**, người học xây dựng được những thành phần dễ suy luận, dễ thử nghiệm và đủ linh hoạt để phục vụ từ thuật toán đơn lẻ đến dịch vụ vận hành trên hệ điều hành, mạng và cơ sở dữ liệu.
