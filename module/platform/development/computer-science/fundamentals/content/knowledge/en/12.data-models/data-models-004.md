# Dữ liệu khả biến, bất biến và quan hệ với trạng thái chương trình

Một học viên hoàn thành bài `cs-02`, hệ thống cập nhật danh sách bài đã học. Nếu có hai phần của chương trình cùng giữ tham chiếu đến danh sách đó, việc cập nhật ở một nơi có làm kết quả ở nơi kia thay đổi không? Nếu chương trình muốn lưu **ảnh chụp tiến độ trước khi cập nhật**, chỉ cần gán danh sách sang một biến khác đã đủ chưa? Nếu hai yêu cầu cập nhật đến đồng thời, làm cách nào tránh mất một thay đổi?

Đây là những câu hỏi về **dữ liệu khả biến** (*mutable data*), **dữ liệu bất biến** (*immutable data*) và **trạng thái chương trình** (*program state*). Chúng ảnh hưởng trực tiếp đến tính đúng của thuật toán, khả năng kiểm thử, thiết kế API, xử lý đồng thời và lưu trữ. Hiểu rõ dữ liệu **có thể bị sửa tại chỗ** hay chỉ có thể tạo phiên bản mới giúp phân biệt một giá trị toán học với đối tượng đang được quản lý bởi chương trình.

Bài thuộc chương **Mô hình dữ liệu** của **COMPUTER_SCIENCE_FUNDAMENTALS**, chương trình xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp; đồng thời kết nối các khái niệm với cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và những bài toán thực tế. Ví dụ sử dụng **Python 3.10+**, nhưng những nguyên tắc được áp dụng rộng rãi hơn một ngôn ngữ lập trình cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị**, **đối tượng**, **biến/tên**, **tham chiếu** và **trạng thái** của chương trình.
2. Giải thích sự khác nhau giữa **sửa đối tượng tại chỗ** (*mutation*) và **gán lại tên** (*rebinding*).
3. Nhận ra **aliasing**: hai tên trỏ đến cùng một đối tượng khả biến; dự đoán tác động của việc sửa đối tượng đó.
4. So sánh **bản sao nông**, **bản sao sâu**, **dữ liệu bất biến** và **cập nhật tạo phiên bản mới**.
5. Mô hình hóa một phép cập nhật bằng hàm chuyển trạng thái `S' = f(S, event)`, nêu tiền điều kiện, hậu điều kiện và bất biến.
6. Phân biệt bất biến **ở bề mặt** với bất biến **xuyên suốt cấu trúc lồng nhau**; hiểu giới hạn của `tuple`, `frozenset` và `dataclass(frozen=True)`.
7. Phân tích đánh đổi về độ rõ ràng, hiệu năng, bộ nhớ và đồng thời khi chọn cách lưu/cập nhật dữ liệu.
8. Thiết kế kiểm thử phát hiện lỗi do chia sẻ tham chiếu, sửa đầu vào ngoài ý muốn hoặc mất cập nhật khi nhiều tác nhân cùng làm việc.

## 2. Giá trị, đối tượng, biến và trạng thái chương trình

Ở mức nhập môn, có thể phân biệt bốn khái niệm:

- **Giá trị** (*value*): thông tin như số 5, chuỗi `"cs-01"`, hoặc tập các mã bài học.
- **Đối tượng** (*object*): một thực thể trong mô hình thực thi ngôn ngữ, có thể mang kiểu, danh tính và dữ liệu.
- **Tên/biến** (*name/variable*): phương tiện để chương trình truy cập hoặc tham chiếu một giá trị/đối tượng. Cách biểu diễn cụ thể phụ thuộc ngôn ngữ.
- **Trạng thái chương trình**: những thông tin có thể thay đổi theo thời gian và ảnh hưởng đến hành vi tiếp theo, chẳng hạn nội dung cấu trúc dữ liệu, các biến, con trỏ, tệp hoặc bản ghi lưu trữ.

Trong Python, một tên như `completed` được **gắn với** (*bound to*) một đối tượng; phép gán tên thông thường **không sao chép** đối tượng:

```python
completed = ["cs-01", "logic-01"]
other_name = completed

assert other_name is completed
assert other_name == completed
```

Hai tên cùng tham chiếu một đối tượng danh sách. Ký hiệu `is` kiểm tra **cùng danh tính đối tượng**, còn `==` thường kiểm tra **bằng nhau về giá trị/nội dung** theo cách định nghĩa của kiểu.

### 2.1. Cùng giá trị không có nghĩa cùng đối tượng

```python
a = ["cs-01", "logic-01"]
b = ["cs-01", "logic-01"]

assert a == b       # Nội dung bằng nhau.
assert a is not b   # Hai danh sách được tạo riêng.
```

Không nên dùng `is` để so sánh nội dung chuỗi, số hoặc danh sách; các tối ưu như *interning* có thể khiến một số đối tượng tình cờ dùng chung danh tính. Trong Python, cách dùng điển hình của `is` là kiểm tra **singleton**, đặc biệt `value is None`.

### 2.2. Trạng thái có phạm vi

Một chương trình có thể có:

| Loại trạng thái | Ví dụ | Ai quan sát hoặc cập nhật? |
| --- | --- | --- |
| **Cục bộ** | Biến tạm trong một lời gọi hàm | Lời gọi hiện tại và các hàm được truyền tham chiếu |
| **Đối tượng** | Danh sách bài đã hoàn thành của một tiến độ | Mọi nơi giữ quyền truy cập cùng đối tượng |
| **Phạm vi tiến trình** | Cache, cấu hình đang chạy | Nhiều phần trong cùng tiến trình |
| **Bền vững** | Bản ghi tiến độ trong cơ sở dữ liệu | Các yêu cầu, tiến trình, máy khác nhau |
| **Phân tán** | Trạng thái phiên và bộ nhớ đệm ở nhiều dịch vụ | Các thành phần cập nhật không nhất thiết đồng thời |

Khi nói “trạng thái đã thay đổi”, cần xác định **trạng thái nào**, **trong phạm vi nào**, **ở thời điểm nào**. Việc sửa một danh sách Python không tự đồng nghĩa đã cập nhật dữ liệu trong cơ sở dữ liệu.

## 3. Khả biến và bất biến: định nghĩa cốt lõi

**Đối tượng khả biến** (*mutable object*) cho phép thay đổi một phần nội dung của **chính đối tượng đó** sau khi được tạo. **Đối tượng bất biến** (*immutable object*) không cho phép thay đổi giá trị của chính đối tượng sau khi tạo theo các thao tác được kiểu hỗ trợ.

Trong Python:

| Loại dữ liệu | Thường khả biến? | Ghi chú |
| --- | --- | --- |
| `list` | Có | Có thể `append`, sửa `a[i]`, `pop`. |
| `dict` | Có | Có thể thêm, đổi, xóa cặp khóa/giá trị. |
| `set` | Có | Có thể `add`, `remove`, `discard`. |
| `bytearray` | Có | Có thể đổi các byte. |
| `int`, `bool`, `float` | Không | Phép tính tạo giá trị/đối tượng kết quả mới, không sửa số cũ. |
| `str`, `bytes` | Không | Không thể gán trực tiếp vào vị trí ký tự/byte. |
| `tuple` | Bất biến ở các **vị trí phần tử** | Phần tử bên trong vẫn có thể là đối tượng khả biến. |
| `frozenset` | Không thể thêm/xóa phần tử sau khi tạo | Các phần tử phải hashable. |

Tính khả biến là thuộc tính của **đối tượng và giao diện thao tác**, không đơn giản là thuộc tính của **tên biến**. Một tên có thể được gán lại sang đối tượng khác cho dù đối tượng trước đó bất biến.

### 3.1. Sửa tại chỗ

```python
completed = ["cs-01"]
alias = completed

completed.append("logic-01")

assert completed == ["cs-01", "logic-01"]
assert alias == ["cs-01", "logic-01"]
assert alias is completed
```

`append` **sửa nội dung danh sách đang có**. Vì `alias` trỏ cùng đối tượng, người quan sát qua tên đó cũng nhìn thấy phần tử mới.

### 3.2. Gán lại tên

```python
completed = ["cs-01"]
alias = completed

completed = completed + ["logic-01"]

assert completed == ["cs-01", "logic-01"]
assert alias == ["cs-01"]
assert completed is not alias
```

Biểu thức `completed + ["logic-01"]` tạo danh sách mới, sau đó tên `completed` được **gán lại**. Danh sách cũ không bị sửa bởi phép nối này; `alias` vẫn trỏ tới nó.

**Hai đoạn mã tạo ra giá trị cuối giống nhau khi đọc qua `completed`, nhưng tác động lên các tên khác là khác nhau.** Đây là lý do một hàm có “kết quả nhìn đúng” vẫn có thể gây lỗi trạng thái ở nơi khác.

### 3.3. Bất biến không phải là tên không đổi

```python
count = 3
count = count + 1
assert count == 4
```

Không có đối tượng số nguyên 3 nào bị sửa thành 4; tên `count` được gắn với giá trị số nguyên mới. Đối với cách chứng minh chương trình, phân biệt **thay đổi liên kết tên** với **thay đổi nội dung đối tượng** rất hữu ích.

## 4. Aliasing: nhiều tên, một đối tượng khả biến

**Aliasing** xuất hiện khi hai hay nhiều tham chiếu dẫn đến **cùng một đối tượng**. Nếu đối tượng đó khả biến, một thay đổi có thể được quan sát thông qua mọi tham chiếu liên quan.

```mermaid
flowchart LR
    A["completed"] --> L["Danh sách trong bộ nhớ"]
    B["cached_completed"] --> L
    L --> X["cs-01"]
    L --> Y["logic-01"]
```

Sơ đồ chỉ mô tả quan hệ tham chiếu, không phải cấu trúc vật lý chính xác của heap trong mọi trình thông dịch.

### 4.1. Lỗi với ảnh chụp tiến độ

```python
completed = ["cs-01"]
before = completed          # Không tạo bản sao.

completed.append("logic-01")

assert before == ["cs-01", "logic-01"]
```

Tên `before` nghe như “trạng thái trước”, nhưng thực tế nó giữ **tham chiếu sống** tới chính danh sách bị thay đổi. Nếu cần ảnh chụp độc lập về các phần tử cấp đầu tiên, phải tạo bản sao thích hợp:

```python
completed = ["cs-01"]
before = completed.copy()

completed.append("logic-01")

assert before == ["cs-01"]
assert completed == ["cs-01", "logic-01"]
```

Việc `copy()` đủ hay không còn phụ thuộc **cấu trúc lồng nhau**, được giải thích ở phần sau.

### 4.2. Đồ thị tham chiếu và quyền sở hữu

Trong mô hình có nhiều đối tượng, các tham chiếu tạo thành một **đồ thị**: một đối tượng có thể trỏ đến các đối tượng con, và nhiều đối tượng cha có thể cùng trỏ vào một đối tượng con.

Khi thiết kế, cần đặt câu hỏi:

- Ai là **chủ sở hữu logic** của cấu trúc dữ liệu?
- Ai được phép **sửa** nó?
- Có người đọc nào đang giữ **tham chiếu chia sẻ** không?
- Hàm được gọi sẽ **sửa đầu vào** hay **tạo kết quả mới**?
- Cần **ảnh chụp bất biến** hay chỉ một **góc nhìn đang thay đổi**?

Trả lời những câu hỏi này giúp giảm lỗi phụ thuộc trạng thái ẩn.

## 5. Tham số hàm và tác động phụ

Python truyền **tham chiếu đối tượng bằng cách gán tên tham số**: tên tham số của hàm được gắn với đối tượng mà lời gọi cung cấp. Điều này không có nghĩa mọi phép gán trong hàm đều làm thay đổi tên ở phía gọi.

### 5.1. Hàm sửa đầu vào khả biến

```python
def mark_complete_in_place(completed: list[str], lesson: str) -> None:
    if lesson not in completed:
        completed.append(lesson)


progress = ["cs-01"]
mark_complete_in_place(progress, "logic-01")
assert progress == ["cs-01", "logic-01"]
```

Hàm không trả một danh sách mới, nhưng có **tác động phụ** (*side effect*) lên đối tượng `progress` mà người gọi đang giữ.

### 5.2. Hàm tạo đầu ra mới

```python
def with_completed(completed: list[str], lesson: str) -> list[str]:
    result = completed.copy()
    if lesson not in result:
        result.append(lesson)
    return result


progress = ["cs-01"]
updated = with_completed(progress, "logic-01")
assert progress == ["cs-01"]
assert updated == ["cs-01", "logic-01"]
assert updated is not progress
```

Hàm này tạo kết quả mới, giữ nguyên danh sách đầu vào ở **cấp danh sách**, nhưng vẫn sử dụng **tham chiếu đến các phần tử** bên trong. Vì các phần tử ở đây là chuỗi bất biến, thiết kế đủ an toàn cho trường hợp đang xét.

### 5.3. Gán lại tham số không gán lại tên của người gọi

```python
def rebind_local(items: list[int]) -> None:
    items = [9, 9]     # Chỉ thay tên items ở phạm vi hàm.


values = [1, 2]
rebind_local(values)
assert values == [1, 2]
```

So sánh với `items[:] = [9,9]`: phép này **sửa danh sách gốc tại chỗ** và được người gọi quan sát. Hai cách viết nhìn gần nhau nhưng có hợp đồng trạng thái khác.

## 6. Bản sao nông và bản sao sâu

Một cấu trúc lồng nhau khiến việc sao chép phức tạp hơn. Ví dụ, hồ sơ học viên có danh sách điểm và thông tin liên hệ:

```python
student = {
    "id": "sv-01",
    "scores": [70, 85],
    "profile": {"city": "Da Nang"},
}
```

### 6.1. Bản sao nông (*shallow copy*)

Bản sao nông tạo một **đối tượng chứa mới** nhưng giữ tham chiếu tới **các đối tượng con** hiện có:

```python
student = {"id": "sv-01", "scores": [70, 85]}
snapshot = student.copy()

assert snapshot is not student
assert snapshot["scores"] is student["scores"]

student["id"] = "sv-02"
assert snapshot["id"] == "sv-01"   # Khóa cấp trên độc lập.

student["scores"].append(95)
assert snapshot["scores"] == [70, 85, 95]  # Danh sách con chia sẻ.
```

Bản sao nông **không đủ** để bảo vệ ảnh chụp nếu các đối tượng con khả biến còn bị cập nhật.

### 6.2. Bản sao sâu (*deep copy*)

`copy.deepcopy` cố gắng sao chép đệ quy các đối tượng con và xử lý những tham chiếu lặp trong một lần sao chép:

```python
from copy import deepcopy

student = {"id": "sv-01", "scores": [70, 85]}
snapshot = deepcopy(student)

student["scores"].append(95)

assert student["scores"] == [70, 85, 95]
assert snapshot["scores"] == [70, 85]
assert snapshot["scores"] is not student["scores"]
```

Tuy nhiên, **không phải mọi đối tượng đều sao chép sâu được hoặc nên sao chép**: tệp đang mở, kết nối mạng, khóa đồng bộ, các đối tượng có cơ chế quản lý tài nguyên riêng có thể không hỗ trợ hoặc không có ngữ nghĩa sao chép mong muốn. Bản sao sâu còn có thể tốn nhiều bộ nhớ và thời gian.

### 6.3. Bảng chọn cách sao chép

| Cách | Có tạo container mới? | Có tách các đối tượng con mutable? | Khi nào dùng? |
| --- | --- | --- | --- |
| `alias = original` | Không | Không | Chủ ý chia sẻ cùng đối tượng |
| `original.copy()` | Có, ở cấp ngoài | **Không** theo mặc định | Các phần tử bất biến hoặc chỉ cần tách cấp ngoài |
| `list(original)` | Có, nếu tạo danh sách mới | Không theo mặc định | Tạo danh sách mới từ iterable |
| `copy.deepcopy(original)` | Thường có | Thường có với các loại được hỗ trợ | Cần bản sao sâu thực sự và đã hiểu kiểu dữ liệu |
| Thiết kế dữ liệu bất biến | Tùy cấu trúc | Không cho sửa theo API thiết kế | Cần chia sẻ và lưu phiên bản an toàn hơn |

**Không dùng bản sao sâu như phản xạ mặc định.** Trước hết hãy xác định cấu trúc nào có thể thay đổi, có bao nhiêu cấp lồng nhau và mức cô lập cần đạt.

## 7. Bất biến nông và bất biến sâu

Một container không cho đổi **các tham chiếu phần tử** không đồng nghĩa toàn bộ dữ liệu mà nó dẫn tới đều bất biến.

### 7.1. `tuple` chứa danh sách vẫn quan sát được thay đổi

```python
group = (["sv-01", "sv-02"], "course-01")
members = group[0]

members.append("sv-03")

assert group[0] == ["sv-01", "sv-02", "sv-03"]
```

Ta không thể gán `group[0] = [...]` vì vị trí của tuple là bất biến. Nhưng đối tượng danh sách **đang nằm trong vị trí đó** vẫn có thể bị sửa.

### 7.2. `dataclass(frozen=True)` không tự đóng băng dữ liệu con

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Attempt:
    learner_id: str
    answers: list[str]


attempt = Attempt("sv-01", ["A", "B"])
attempt.answers.append("C")
assert attempt.answers == ["A", "B", "C"]
```

`frozen=True` ngăn việc gán lại thuộc tính như `attempt.answers = [...]` bằng cách sử dụng giao diện thông thường, nhưng **không biến danh sách trong thuộc tính thành dữ liệu bất biến**. Hơn nữa, các cơ chế cấp thấp hoặc mã có đặc quyền vẫn có thể vượt qua giới hạn của một số API; đây không phải cơ chế bảo vệ an ninh.

### 7.3. Bất biến xuyên suốt bằng kiểu phù hợp

Trong Python, có thể chọn cấu trúc lồng nhau chỉ chứa những giá trị bất biến:

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class AttemptSnapshot:
    learner_id: str
    answers: tuple[str, ...]


answers = ["A", "B"]
snapshot = AttemptSnapshot("sv-01", tuple(answers))
answers.append("C")

assert snapshot.answers == ("A", "B")
```

Ở đây, `answers` là tuple của các chuỗi (cũng bất biến), nên trạng thái câu trả lời **không bị thay đổi** qua tham chiếu của danh sách ban đầu. Nếu tuple chứa một đối tượng mutable khác thì kết luận phải được xét lại.

**Bất biến sâu** là một thuộc tính của **toàn bộ đồ thị dữ liệu có thể truy cập**, không được bảo đảm chỉ bằng tên lớp hay một từ khóa.

## 8. `frozenset` và vai trò của tập hợp trong trạng thái

Trạng thái “các bài đã hoàn thành” về bản chất là **một tập mã bài**, không có yêu cầu thứ tự hoặc trùng lặp. Do đó, `frozenset[str]` là biểu diễn phù hợp khi muốn phiên bản trạng thái bất biến:

```python
completed = frozenset({"cs-01", "logic-01"})
updated = completed | {"db-01"}

assert completed == frozenset({"cs-01", "logic-01"})
assert updated == frozenset({"cs-01", "logic-01", "db-01"})
assert completed is not updated
```

Phép hợp tạo một đối tượng tập kết quả mới; tập ban đầu không đổi. Các phần tử của `frozenset` phải **hashable**; trong ví dụ mã bài là chuỗi nên phù hợp.

### 8.1. Khi nào không nên dùng tập?

Nếu nghiệp vụ cần:

- **Thứ tự học:** bài nào hoàn thành trước?
- **Số lần làm lại:** mỗi bài được nộp bao nhiêu lần?
- **Điểm lịch sử:** mỗi lượt nộp đạt bao nhiêu điểm?
- **Dấu thời gian:** hoàn thành lúc nào?

thì một tập mã bài duy nhất **không đủ** dữ liệu. Có thể cần **danh sách sự kiện**, ánh xạ từ mã bài sang thông tin hoàn thành, hoặc các bản ghi có cấu trúc. Chọn kiểu bất biến không giải quyết được việc **mô hình dữ liệu thiếu trường quan trọng**.

### 8.2. Tập, danh sách và bản ghi có vai trò khác nhau

| Bài toán | Biểu diễn có thể phù hợp | Lý do |
| --- | --- | --- |
| Danh sách bài đã hoàn thành không lặp | `frozenset[str]` | Chỉ cần tính thuộc tập |
| Lịch sử các lần nộp bài theo thời gian | `tuple[AttemptEvent, ...]` hoặc nhật ký trong DB | Cần thứ tự, thời điểm, số lần |
| Bảng điểm hiện tại theo bài | Ánh xạ từ mã bài tới điểm | Cần tra cứu bằng khóa |
| Chuỗi bài học được sắp thứ tự | `tuple[str, ...]` | Thứ tự là một phần ngữ nghĩa |
| Bộ đếm lượt học đang cập nhật nhanh | Đối tượng mutable được sở hữu riêng | Cần cập nhật thường xuyên, kiểm soát phạm vi |

## 9. Trạng thái và hàm chuyển trạng thái

Một cách mô hình hóa rõ ràng là tách:

- **Trạng thái hiện tại** `S`.
- **Sự kiện hoặc yêu cầu cập nhật** `e`.
- **Hàm chuyển trạng thái** `f`.
- **Trạng thái mới** `S'`.

```text
S' = f(S, e)
```

Ví dụ:

```text
S = {cs-01, logic-01}
e = Hoàn thành db-01
S' = {cs-01, logic-01, db-01}
```

Thay vì giấu thay đổi trong một danh sách toàn cục, ta thiết kế hàm **nhận trạng thái và yêu cầu, trả trạng thái mới**. Nếu hàm không đọc/ghi dữ liệu ngoài và đầu vào bất biến, có thể xem nó như một **hàm thuần** (*pure function*) theo nghĩa thực dụng.

### 9.1. Lợi ích của cách nhìn này

1. **Dễ suy luận:** nếu biết S và e, có thể kiểm tra chính xác S' mong đợi.
2. **Dễ kiểm thử:** không cần dựng trạng thái toàn cục hoặc “reset” bộ nhớ giữa các ca thử.
3. **Dễ xem lịch sử:** giữ được cả trạng thái trước và sau mà không cần sao chép dữ liệu mutable tùy tiện.
4. **Dễ hoàn tác ở mức logic:** có thể quay lại dùng S cũ nếu chưa phát sinh tác động bên ngoài.
5. **Dễ đặt bất biến:** các phiên bản trạng thái phải thỏa điều kiện nghiệp vụ giống nhau.

Điểm cần nhấn mạnh: **trả trạng thái mới không tự ghi trạng thái đó vào cơ sở dữ liệu**. Việc lưu bền vững, đồng bộ và công bố kết quả là những bước riêng.

### 9.2. Bất biến và điều kiện trước/sau

Đặt `R` là tập bài bắt buộc, `C` là tập bài đã hoàn thành, `U` là tập tất cả mã bài hợp lệ trong khóa học:

```text
Tiền điều kiện:
  - C là tập mã bài hợp lệ.
  - C ⊆ U.
  - e.lesson_id ∈ U.

Bất biến:
  - C ⊆ U.

Hậu điều kiện khi hoàn thành bài x:
  - C' = C ∪ {x}.
  - C' ⊆ U.
  - C ⊆ C' (không mất bài đã hoàn thành).
```

Quan hệ tập hợp khiến quy tắc cập nhật chính xác và dễ kiểm tra hơn một câu mơ hồ như “cập nhật tiến độ cho đúng”.

## 10. Tình huống xuyên suốt: cập nhật tiến độ học viên

Ta thiết kế một mô hình trạng thái với các thuộc tính:

- `learner_id`: định danh học viên.
- `course_id`: định danh khóa học.
- `completed`: tập mã bài đã hoàn thành.
- `version`: số phiên bản trạng thái, tăng sau mỗi **thay đổi thực sự**.

Đây là **mô hình học tập minh họa**: chỉ theo dõi tập bài đã hoàn thành; không bao gồm điểm, thời điểm nộp, quyền truy cập hoặc các quy tắc cấp chứng nhận khác.

### 10.1. Định nghĩa kiểu dữ liệu

```python
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class CourseProgress:
    learner_id: str
    course_id: str
    completed: frozenset[str]
    version: int = 0


def complete_lesson(
    progress: CourseProgress,
    catalog: frozenset[str],
    lesson_id: str,
) -> CourseProgress:
    """Trả phiên bản tiến độ mới, không sửa progress."""
    if not isinstance(progress, CourseProgress):
        raise TypeError("progress phải là CourseProgress")
    if not isinstance(catalog, frozenset):
        raise TypeError("catalog phải là frozenset")
    if (
        not isinstance(lesson_id, str)
        or not lesson_id
        or lesson_id not in catalog
    ):
        raise ValueError("lesson_id không thuộc khóa học")
    if not progress.completed <= catalog:
        raise ValueError("completed chứa mã bài không hợp lệ")
    if isinstance(progress.version, bool) or progress.version < 0:
        raise ValueError("version phải không âm")

    if lesson_id in progress.completed:
        return progress  # Lặp lại yêu cầu, trạng thái không đổi.

    new_completed = progress.completed | {lesson_id}
    return replace(
        progress,
        completed=new_completed,
        version=progress.version + 1,
    )


catalog = frozenset({"cs-01", "cs-02", "logic-01"})
before = CourseProgress(
    learner_id="sv-01",
    course_id="cs-fundamentals",
    completed=frozenset({"cs-01"}),
)

after = complete_lesson(before, catalog, "logic-01")

assert before.completed == frozenset({"cs-01"})
assert before.version == 0
assert after.completed == frozenset({"cs-01", "logic-01"})
assert after.version == 1
assert after is not before
assert complete_lesson(after, catalog, "logic-01") is after
```

`CourseProgress` dùng `frozen=True`, và `completed` là `frozenset` chứa chuỗi bất biến. Theo các thao tác thông thường, không thể sửa danh sách bài đã hoàn thành trên chính phiên bản `before`. `replace` tạo một phiên bản đối tượng mới.

**Cẩn thận về đầu vào:** ví dụ kiểm tra một số điều kiện phổ biến nhưng không phải bộ kiểm định toàn diện mọi kiểu dữ liệu và định danh. Trong sản phẩm thật cần xác thực toàn bộ các trường, quan hệ giữa catalog và course, giới hạn phiên bản, và độ nhất quán của dữ liệu trước khi lưu.

### 10.2. Bảng chuyển trạng thái

| Trạng thái trước | Sự kiện | Trạng thái sau | Phiên bản |
| --- | --- | --- | --- |
| `{cs-01}` | Hoàn thành `logic-01` | `{cs-01, logic-01}` | 0 → 1 |
| `{cs-01, logic-01}` | Hoàn thành `logic-01` lần nữa | Không đổi | 1 → 1 |
| `{cs-01, logic-01}` | Hoàn thành `cs-02` | `{cs-01, logic-01, cs-02}` | 1 → 2 |
| Bất kỳ | Hoàn thành mã không thuộc catalog | Báo lỗi, không tạo phiên bản hợp lệ | Không đổi |

Ở đây, phép hoàn thành cùng bài được thiết kế **idempotent về trạng thái**: lặp cùng một sự kiện không làm tăng tập hoàn thành hoặc tăng phiên bản thêm lần nữa.

### 10.3. Trạng thái cũ có thể được giữ lại

```python
first = CourseProgress(
    "sv-01", "cs-fundamentals", frozenset({"cs-01"})
)
second = complete_lesson(first, catalog, "logic-01")
third = complete_lesson(second, catalog, "cs-02")

assert first.completed == frozenset({"cs-01"})
assert second.completed == frozenset({"cs-01", "logic-01"})
assert third.completed == catalog
assert (first.version, second.version, third.version) == (0, 1, 2)
```

Trong một chương trình đơn tiến trình, có thể giữ đồng thời các đối tượng `first`, `second`, `third` để so sánh. Chúng là **các giá trị trạng thái khác nhau**; không phải ba lần sửa cùng một danh sách.

### 10.4. Một hệ thống vẫn cần giới hạn thời điểm

Nếu catalog thay đổi giữa hai lần hoàn thành, cùng một mã bài có thể không còn thuộc khóa học. Hàm thuần chỉ xử lý đúng theo **catalog được truyền vào**; nó không biết catalog có phải phiên bản áp dụng tại thời điểm sự kiện hay không.

Khi chính sách thay đổi, nên gắn **phiên bản chương trình học** hoặc thời điểm hiệu lực với dữ liệu. Bất biến `completed ⊆ catalog` có thể cần điều chỉnh nếu muốn bảo tồn lịch sử của những bài đã bị xóa khỏi danh mục.

## 11. So sánh cập nhật tại chỗ và cập nhật tạo phiên bản

Cùng yêu cầu “đánh dấu một bài đã hoàn thành” có thể được triển khai theo hai phong cách.

### 11.1. Kiểu khả biến

```python
class MutableProgress:
    def __init__(self, completed: set[str]) -> None:
        self.completed = set(completed)

    def complete(self, lesson: str) -> None:
        self.completed.add(lesson)


progress = MutableProgress({"cs-01"})
observer = progress
progress.complete("logic-01")
assert observer.completed == {"cs-01", "logic-01"}
```

`self.completed = set(completed)` tạo một bản sao tập đầu vào để giảm phụ thuộc vào đối tượng do người gọi sở hữu. Tuy vậy, `progress` vẫn là một đối tượng mutable; mọi tên trỏ tới nó đều quan sát các cập nhật của `complete`.

### 11.2. Kiểu bất biến

```python
old = frozenset({"cs-01"})
new = old | {"logic-01"}

assert old == frozenset({"cs-01"})
assert new == frozenset({"cs-01", "logic-01"})
```

Phép cập nhật trở thành thao tác tạo **giá trị mới**. Người đọc đang giữ `old` sẽ không thấy thay đổi vô tình từ `new`.

### 11.3. Không có lựa chọn tốt nhất cho mọi tình huống

| Yêu cầu | Khả biến được quản lý tốt | Bất biến/tạo phiên bản |
| --- | --- | --- |
| Cập nhật lượng lớn phần tử trong một cấu trúc riêng | Thường ít cấp phát hơn | Có thể tốn chi phí tạo phiên bản |
| Lưu ảnh chụp để so sánh trước/sau | Cần sao chép đúng mức | Tự nhiên hơn nếu cấu trúc bất biến sâu |
| Truyền dữ liệu qua nhiều hàm | Cần hợp đồng rõ về quyền sửa | Giảm nguy cơ sửa từ phía người nhận |
| Xử lý đồng thời | Cần khóa, cô lập hoặc cơ chế phù hợp | Giảm tranh chấp khi **đọc**, nhưng vẫn phải đồng bộ khi công bố bản mới |
| Gỡ lỗi và kiểm thử | Cần theo dõi nơi và thời điểm sửa | Trạng thái đầu vào và đầu ra rõ ràng hơn |
| Bộ nhớ/hiệu năng | Có lợi trong một số mô hình | Có thể tận dụng **chia sẻ cấu trúc** nếu dùng cấu trúc persistent |

Đừng suy ra **bất biến luôn nhanh hơn** hoặc **khả biến luôn nguy hiểm**. Độ an toàn phụ thuộc **sở hữu và chia sẻ**, còn hiệu năng phụ thuộc kích thước dữ liệu, kiểu cấu trúc, tần suất cập nhật và chi phí sao chép.

## 12. Bất biến và thuật toán: cách suy luận về tính đúng

Trong toán học, một phép chuyển trạng thái có thể được mô tả bằng:

```text
new_state = transition(old_state, event)
```

Để chứng minh tính đúng, cần phân biệt:

- **Tiền điều kiện** `P(S,e)`: khi nào phép chuyển được phép thực hiện?
- **Hậu điều kiện** `Q(S,S',e)`: kết quả mới phải thỏa những gì?
- **Bất biến** `I(S)`: điều phải đúng ở mọi trạng thái hợp lệ.

Ví dụ cho tiến độ học tập:

```text
I(S): S.completed ⊆ catalog

P(S,e): e.lesson_id ∈ catalog

Q(S,S',e):
  S'.completed = S.completed ∪ {e.lesson_id}
  S'.version = S.version + 1 nếu e.lesson_id chưa thuộc S.completed
  S'.version = S.version nếu sự kiện không làm thay đổi trạng thái
  S không bị sửa
```

### 12.1. Chứng minh bảo toàn bất biến

Giả sử `S.completed ⊆ catalog` và `e.lesson_id ∈ catalog`. Khi đó:

```text
S'.completed = S.completed ∪ {e.lesson_id}
```

Mọi phần tử của `S'.completed` hoặc đã thuộc `S.completed` (suy ra thuộc catalog), hoặc chính là `e.lesson_id` (cũng thuộc catalog). Vậy `S'.completed ⊆ catalog`.

Lập luận này cho thấy **một lần chuyển trạng thái** bảo toàn điều kiện. Bằng quy nạp qua dãy sự kiện, nếu trạng thái ban đầu hợp lệ và mọi sự kiện đều thỏa tiền điều kiện, mọi trạng thái tạo ra cũng hợp lệ.

### 12.2. Thiết kế bất biến khác với bất biến dữ liệu

Cần phân biệt hai nghĩa của “bất biến” trong tiếng Việt:

1. **Dữ liệu bất biến** (*immutable data*): đối tượng không bị thay đổi tại chỗ theo giao diện.
2. **Bất biến chương trình** (*program invariant*): một **tính chất luôn đúng** qua các trạng thái, dù trạng thái có thể được cập nhật.

Ví dụ, tập `completed` là `frozenset` bất biến, còn mệnh đề `completed ⊆ catalog` là một **bất biến logic**. Chúng liên quan nhưng không đồng nghĩa.

## 13. Các cấu trúc persistent và chia sẻ cấu trúc

Một cấu trúc dữ liệu **persistent** giữ cho những phiên bản cũ vẫn truy cập được sau khi tạo phiên bản mới. Không cần hiểu “persistent” ở đây là “đã ghi xuống đĩa”: đây là khái niệm về **nhiều phiên bản của cấu trúc dữ liệu**.

### 13.1. Sao chép toàn bộ

Với danh sách/tập có `n` phần tử, tạo bản sao rồi thêm một phần tử thường cần `Θ(n)` thời gian và bộ nhớ để tạo container mới (giả định kích thước phần tử được xử lý như tham chiếu).

```python
before = frozenset(range(1000))
after = before | {1000}
assert len(before) == 1000
assert len(after) == 1001
```

`frozenset` bảo đảm không sửa tập cũ; nó không hứa việc tạo tập mới luôn `O(1)`.

### 13.2. Chia sẻ cấu trúc (*structural sharing*)

Một số cấu trúc persistent chuyên dụng, như **trie** hoặc **cây cân bằng bất biến**, có thể tạo phiên bản mới bằng cách sao chép **những nút trên đường đi bị ảnh hưởng**, còn những nhánh không đổi được **dùng chung**.

```text
Phiên bản cũ:  root_old -> nhánh A, nhánh B
Phiên bản mới: root_new -> nhánh A, nhánh B'

Nhánh A được chia sẻ nếu các nút của nó không thể bị sửa tại chỗ.
```

Với cấu trúc phù hợp, một cập nhật có thể tốn `O(log n)` thay vì sao chép toàn bộ, nhưng đây **không phải bảo đảm cho mọi cấu trúc bất biến**. Cần xem thuật toán, cách biểu diễn và chi phí thật.

### 13.3. Copy-on-write

**Copy-on-write (COW)** trì hoãn việc sao chép cho đến khi cần sửa dữ liệu đang chia sẻ. Cơ chế này có thể được sử dụng ở các tầng khác nhau, từ cấu trúc dữ liệu đến hệ điều hành và hệ thống tệp.

Trong mô hình logic, COW tạo một góc nhìn có thể chia sẻ khi đọc, rồi bảo vệ phiên bản cũ khi có ghi. Nhưng cách hiện thực cụ thể khác nhau; không nên coi mọi phép gán hay `copy()` trong Python đều là COW tự động.

## 14. Góc nhìn chỉ đọc không nhất thiết là ảnh chụp

Một trường hợp tinh vi: Python có `types.MappingProxyType` cho phép cung cấp **giao diện chỉ đọc** đối với một ánh xạ mutable.

```python
from types import MappingProxyType

scores = {"cs-01": 80}
read_only_view = MappingProxyType(scores)

assert read_only_view["cs-01"] == 80

scores["cs-01"] = 95
assert read_only_view["cs-01"] == 95
```

Người giữ `read_only_view` không thể dùng giao diện của proxy để gán `read_only_view["cs-01"] = 100`, nhưng **nguồn `scores` vẫn thay đổi được**. Proxy là một **góc nhìn chỉ đọc trực tiếp**, **không phải ảnh chụp bất biến**.

### 14.1. Ba khái niệm không nên đánh đồng

| Khái niệm | Điều được bảo đảm | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Giao diện chỉ đọc** | Người dùng giao diện không thể sửa qua API đó | Nguồn dữ liệu bên dưới không đổi |
| **Bản sao độc lập** | Những phần đã sao chép không bị sửa qua đối tượng gốc | Bất biến của bản sao, hoặc tách mọi dữ liệu con |
| **Giá trị bất biến sâu** | Không có đường đi hợp lệ để sửa nội dung của trạng thái đó qua các tham chiếu có thể truy cập | Ghi bền vững, phân quyền hay bảo mật mật mã |

Khi yêu cầu “cho người đọc một snapshot”, phải xác định rằng snapshot **không đổi theo thời gian** trong phạm vi hợp đồng, chứ không chỉ cấm một loại cú pháp gán.

## 15. Bằng nhau, hash và khóa của tập/từ điển

Trong Python, các phần tử của `set` và các khóa của `dict` phải **hashable**. Theo hợp đồng hash, những đối tượng bằng nhau phải có giá trị hash tương thích, và hash của một đối tượng dùng làm khóa phải ổn định trong thời gian được lưu.

```python
valid_keys = {("sv-01", "cs-01"), ("sv-02", "cs-01")}
assert ("sv-01", "cs-01") in valid_keys

frozen_key = frozenset({"cs-01", "logic-01"})
lookup = {frozen_key: "completed"}
assert lookup[frozen_key] == "completed"
```

Một `list` mặc định **không hashable** vì có thể bị thay đổi nội dung:

```python
try:
    invalid = {[1, 2]}
except TypeError:
    invalid = None

assert invalid is None
```

Chuyển thành `tuple` không tự đủ nếu **phần tử bên trong tuple không hashable**:

```python
good = (1, 2)
assert isinstance(hash(good), int)

not_hashable = ([1, 2], 3)
try:
    hash(not_hashable)
except TypeError:
    pass  # Tuple chứa list không hashable.
```

**Không dùng dữ liệu có nội dung ảnh hưởng đến `__hash__` rồi vẫn sửa nội dung ấy khi đối tượng đang là khóa**. Với lớp tùy chỉnh, một định nghĩa `__eq__` và `__hash__` không nhất quán có thể khiến tra cứu thất thường; cần tuân thủ hợp đồng của ngôn ngữ.

## 16. Trạng thái chia sẻ và xử lý đồng thời

Bất biến giúp giảm lỗi do **đọc một đối tượng đang bị sửa**, nhưng **không tự giải quyết** việc nhiều tác nhân cùng tạo phiên bản mới rồi tranh nhau công bố kết quả.

### 16.1. Hiện tượng mất cập nhật (*lost update*)

Giả sử hai yêu cầu đọc cùng một trạng thái:

```text
Ban đầu: C = {cs-01}, version = 0

Yêu cầu A đọc version 0, tính C_A = {cs-01, logic-01}.
Yêu cầu B đọc version 0, tính C_B = {cs-01, db-01}.

A ghi C_A vào bản ghi chung.
B ghi C_B vào bản ghi chung.

Kết quả cuối: {cs-01, db-01}
=> Thay đổi logic-01 của A bị mất.
```

Ngay cả khi `C_A` và `C_B` là hai `frozenset` hoàn toàn bất biến, thao tác **chọn phiên bản nào được ghi làm trạng thái chính thức** vẫn cần đồng bộ.

### 16.2. Kiểm tra phiên bản khi ghi

Một cách là **optimistic concurrency control**: bản ghi có số `version`; chỉ cho phép ghi nếu phiên bản hiện tại vẫn khớp phiên bản mà người cập nhật đã đọc.

Ví dụ SQL mang tính minh họa, với `:new_completed` là payload đã được mã hóa phù hợp hệ quản trị:

```sql
UPDATE course_progress
SET completed_payload = :new_completed,
    version = :new_version
WHERE learner_id = :learner_id
  AND course_id = :course_id
  AND version = :expected_version;
```

Sau câu lệnh, ứng dụng phải kiểm tra **số hàng thực sự được cập nhật**. Nếu là 0 vì có cập nhật khác chen vào, cần **đọc lại trạng thái mới, áp dụng lại yêu cầu và thử ghi theo chính sách**. Nếu thiếu kiểm tra này, tăng số version trong đối tượng Python không ngăn được mất cập nhật.

Trong hệ thống thực tế, còn phải chú ý **transaction**, mức cô lập, tính nguyên tử, ràng buộc duy nhất, idempotency và xử lý lỗi mạng.

### 16.3. Một thao tác gồm nhiều bước không tự nguyên tử

```text
Đọc bộ đếm
Tính bộ đếm + 1
Ghi bộ đếm
```

Hai luồng có thể cùng đọc giá trị cũ và cùng ghi kết quả giống nhau. Chuyển từ danh sách sang tuple hay từ dict sang frozen dataclass **không** làm chuỗi thao tác này trở thành nguyên tử.

Tùy môi trường, có thể cần khóa `Lock`, hàng đợi sự kiện xử lý tuần tự, giao dịch DB, phép cập nhật nguyên tử hoặc mô hình actor. Không được dựa vào giả định rằng cơ chế quản lý bộ nhớ hay GIL của một runtime sẽ tự bảo vệ một quy trình đọc–sửa–ghi gồm nhiều bước.

## 17. Sự kiện, nhật ký và trạng thái suy diễn

Thay vì chỉ lưu trạng thái cuối, một ứng dụng có thể lưu **chuỗi sự kiện** (*event log*):

```text
Event 1: Hoàn thành cs-01
Event 2: Hoàn thành logic-01
Event 3: Hoàn thành db-01
```

Trạng thái hiện tại có thể được tính bằng cách **gấp** (*fold/reduce*) các sự kiện qua một hàm chuyển trạng thái:

```text
S0 = trạng thái ban đầu
S1 = apply(S0, event1)
S2 = apply(S1, event2)
S3 = apply(S2, event3)
```

### 17.1. Cài đặt tối giản

```python
def replay(
    initial: frozenset[str],
    events: tuple[str, ...],
) -> frozenset[str]:
    state = initial
    for lesson_id in events:
        state = state | {lesson_id}
    return state


events = ("cs-01", "logic-01", "cs-01", "db-01")
state = replay(frozenset(), events)

assert state == frozenset({"cs-01", "logic-01", "db-01"})
```

Trong mô hình này, cùng một bài xuất hiện nhiều lần vẫn chỉ có một phần tử trong tập hoàn thành. Nhưng nếu ứng dụng cần tính **số lần làm bài**, phép gấp bằng tập như trên **làm mất thông tin**, nên phải chọn hàm chuyển và cấu trúc trạng thái khác.

### 17.2. Event sourcing không đơn giản chỉ là lưu một tuple

Một hệ thống lưu sự kiện thật còn phải xử lý:

- **Thứ tự** và định danh sự kiện.
- Kiểm tra sự kiện trùng hoặc được giao lại qua mạng.
- Phiên bản định dạng và quy tắc diễn giải sự kiện cũ.
- Quyền truy cập và dữ liệu nhạy cảm trong nhật ký.
- **Tính nguyên tử** giữa lưu sự kiện và công bố trạng thái.
- Tạo **snapshot** để không cần phát lại toàn bộ lịch sử mỗi khi truy vấn.

Ví dụ tuple ở trên chỉ minh họa ý tưởng hàm chuyển trạng thái. Nó không tự cung cấp các bảo đảm của một hệ thống event sourcing trong sản xuất.

## 18. Hiệu năng, bộ nhớ và lựa chọn kiến trúc

### 18.1. Chi phí thao tác

| Thao tác hoặc thiết kế | Chi phí thường gặp | Điều kiện |
| --- | --- | --- |
| `list.append(x)` | Trung bình khấu hao `O(1)` | Có thể có lần cần tăng dung lượng |
| `set.add(x)` | Trung bình `O(1)` | Bảng băm và hash phù hợp |
| `x in set` | Trung bình `O(1)` | Không phải cam kết mọi trường hợp |
| `list.copy()` | `O(n)` | Sao chép tham chiếu phần tử cấp ngoài |
| `set.copy()` | `O(n)` | Tạo container tập mới |
| `copy.deepcopy(obj)` | Phụ thuộc đồ thị đối tượng | Có thể rất lớn hoặc không hỗ trợ |
| `frozenset_union` tạo tập mới | Thường ít nhất tỷ lệ kích thước kết quả | Không phải cập nhật `O(1)` được bảo đảm |
| Cấu trúc persistent dựa trên cây cân bằng | Thường `O(log n)` cho cập nhật | Phụ thuộc cấu trúc và giả định |

Nếu cập nhật 10.000 phần tử từng bước bằng cách **sao chép toàn bộ tập** mỗi lần, có thể tạo ra tổng khối lượng sao chép bậc hai theo số cập nhật trong trường hợp kích thước tăng đều.

Trong một khu vực nội bộ có **quyền sở hữu riêng**, có thể tích lũy cập nhật bằng `set` khả biến rồi **đóng băng một lần** khi công bố:

```python
def collect_completed(events: list[str]) -> frozenset[str]:
    working: set[str] = set()
    for lesson in events:
        working.add(lesson)
    return frozenset(working)


assert collect_completed(["a", "b", "a"]) == frozenset({"a", "b"})
```

Đây là một mẫu thiết kế hữu ích: **khả biến cục bộ khi xây dựng, bất biến ở ranh giới công bố**.

### 18.2. Không tính bộ nhớ chỉ bằng số biến

Hai tên cùng trỏ một danh sách không có nghĩa dữ liệu danh sách được lưu hai lần; ngược lại, tạo 1.000 bản sao có thể tăng dùng bộ nhớ đáng kể. Với cấu trúc bất biến có chia sẻ nhánh, nhiều phiên bản có thể **dùng chung** phần lớn dữ liệu bên trong.

Khi đo bộ nhớ, hãy phân biệt:

- Đối tượng được cấp phát mới.
- Những đối tượng còn được giữ sống nhờ tham chiếu.
- Dữ liệu dùng chung giữa phiên bản.
- Phần lưu bền vững và cache ở tầng DB/hệ điều hành.

Kiểm thử bằng profiler có thể bổ trợ cho phân tích, nhưng kết quả phụ thuộc trình thông dịch và môi trường chạy.

## 19. Kiểm thử dữ liệu khả biến và bất biến

Một bộ kiểm thử tốt không chỉ kiểm tra **kết quả trả về**, mà còn kiểm tra **đầu vào có bị sửa không**, **trạng thái cũ còn nguyên không** và **các bất biến có giữ không**.

### 19.1. Những phép thử cốt lõi

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Gán alias rồi sửa container | Alias quan sát được thay đổi nếu cùng đối tượng |
| Tạo hai container có nội dung giống nhau | `==` có thể đúng, `is` sai |
| Sao chép nông dữ liệu lồng nhau | Container ngoài tách, dữ liệu con có thể chia sẻ |
| Sao chép sâu trường hợp được hỗ trợ | Dữ liệu con mutable được tách |
| Cập nhật trạng thái bất biến | Phiên bản cũ giữ nguyên, phiên bản mới đúng |
| Lặp yêu cầu hoàn thành cùng bài | Không ghi tăng trùng nếu đặc tả yêu cầu idempotent |
| Mã bài ngoài catalog | Bị từ chối theo hợp đồng |
| Hai yêu cầu đồng thời từ một version | Không mất một cập nhật khi công bố trạng thái |

### 19.2. Kiểm thử bằng thuộc tính

Đối với hàm `complete_lesson` ở mục 10:

```python
# Giả sử CourseProgress, complete_lesson và catalog đã được
# định nghĩa như ví dụ ở mục 10.

base = CourseProgress(
    learner_id="sv-01",
    course_id="cs-fundamentals",
    completed=frozenset({"cs-01"}),
)

new_state = complete_lesson(base, catalog, "logic-01")

# Bảo toàn các trường định danh và không xóa tiến độ cũ.
assert new_state.learner_id == base.learner_id
assert new_state.course_id == base.course_id
assert base.completed <= new_state.completed
assert new_state.completed <= catalog
assert "logic-01" in new_state.completed

# Trạng thái đầu vào không bị sửa.
assert base.completed == frozenset({"cs-01"})
assert base.version == 0

# Cùng bài đã hoàn thành không làm đổi nội dung hay phiên bản.
repeat = complete_lesson(new_state, catalog, "logic-01")
assert repeat is new_state
```

**Lưu ý:** đây là phép kiểm thử chức năng **trong một tiến trình**. Nó không chứng minh việc ghi kết quả vào cơ sở dữ liệu **nguyên tử** hoặc **không mất cập nhật**. Những yêu cầu đó cần kiểm thử tích hợp và kiểm tra cơ chế đồng bộ/transaction.

### 19.3. Ca kiểm thử phản ví dụ

Một hàm “snapshot” sai:

```python
def bad_snapshot(values: list[int]) -> list[int]:
    return values


numbers = [1, 2]
saved = bad_snapshot(numbers)
numbers.append(3)
assert saved == [1, 2, 3]  # Lộ lỗi: "ảnh chụp" đã thay đổi.
```

Một snapshot đúng cho **danh sách phẳng gồm số nguyên** có thể là `tuple(values)` hoặc `values.copy()`. Nếu danh sách chứa các đối tượng mutable, phải xét tiếp những đối tượng đó.

## 20. Sai lầm phổ biến và cách tránh

| Nhầm lẫn | Vì sao không đúng? | Cách xử lý |
| --- | --- | --- |
| Gán `backup = original` là tạo bản sao | Hai tên có thể cùng tham chiếu đối tượng | Dùng bản sao hoặc trạng thái bất biến phù hợp |
| `a == b` nghĩa là `a is b` | Bằng nội dung khác cùng danh tính | Dùng `==` cho nội dung, `is` cho danh tính/singleton |
| `tuple` luôn bất biến sâu | Phần tử của tuple có thể là list | Xét toàn bộ dữ liệu con |
| `dataclass(frozen=True)` đóng băng các danh sách bên trong | Nó chủ yếu cấm gán lại thuộc tính | Dùng tuple/frozenset/bản ghi con bất biến |
| `copy()` tạo snapshot sâu | Bản sao nông vẫn chia sẻ đối tượng con | Phân tích mức lồng nhau và quyền sửa |
| `deepcopy` giải quyết mọi vấn đề | Có thể đắt hoặc không phù hợp với tài nguyên ngoài | Thiết kế kiểu dữ liệu/sở hữu rõ ràng |
| Giao diện chỉ đọc là snapshot | Proxy có thể phản ánh thay đổi nguồn | Dùng phiên bản trạng thái thực sự bất biến |
| `frozenset` giữ thứ tự và số lần lặp | Tập chỉ lưu phần tử phân biệt | Dùng chuỗi sự kiện hoặc ánh xạ nếu cần |
| Bất biến tự giải quyết race condition | Hai tác nhân vẫn có thể ghi đè phiên bản của nhau | Có cơ chế đồng bộ/phiên bản/transaction |
| Tạo bản mới là đã ghi vào DB | Trạng thái trong bộ nhớ chưa được công bố bền vững | Tách hàm chuyển và bước ghi |
| Mọi cập nhật bất biến đều `O(1)` | Sao chép toàn bộ container có thể tốn `O(n)` | Chọn cấu trúc persistent hoặc batch |
| Bất biến đảm bảo tính bảo mật | Đối tượng bất biến không thay thế phân quyền/mật mã | Thiết kế kiểm soát truy cập và an ninh riêng |

## 21. Bài tập thực hành có đáp án

### Bài 1 — Sửa tại chỗ hay gán lại?

**Đề:**

```python
a = [1, 2]
b = a
a += [3]
c = a
a = a + [4]
```

Hỏi `a`, `b`, `c` có giá trị gì, `a is b` và `b is c` là đúng hay sai?

**Đáp án:** `a += [3]` đối với `list` là cập nhật tại chỗ, nên lúc này `a` và `b` đều tham chiếu `[1,2,3]`. `c=a` cũng trỏ tới cùng danh sách. `a = a + [4]` tạo danh sách mới rồi gán lại a. Cuối cùng `a=[1,2,3,4]`, `b=[1,2,3]`, `c=[1,2,3]`; `a is b` sai, `b is c` đúng.

### Bài 2 — Sao chép nông

**Đề:**

```python
old = {"scores": [7, 8]}
new = old.copy()
new["scores"].append(9)
```

Hỏi `old["scores"]` bằng gì và tại sao?

**Đáp án:** Bằng `[7,8,9]` vì `dict.copy()` tạo dict mới nhưng cả hai dict vẫn tham chiếu **cùng danh sách con**. Muốn snapshot độc lập có thể tạo bản sao phù hợp cho danh sách hoặc thiết kế điểm dưới dạng tuple.

### Bài 3 — Tuple có thực sự “đóng băng”?

**Đề:** `x=([1,2], "A")`. Có thể thay `x[0]` bằng danh sách khác không? Có thể thêm 3 vào `x[0]` không?

**Đáp án:** Không thể gán `x[0]=...` vì tuple không cho đổi vị trí. Nhưng `x[0].append(3)` được vì phần tử đầu là một list mutable.

### Bài 4 — Xây dựng hàm thuần

**Đề:** Viết hàm nhận tập bài `completed` và mã `lesson_id`, trả trạng thái mới đã có bài đó nhưng giữ nguyên tập cũ.

**Đáp án tham khảo:**

```python
def add_complete(
    completed: frozenset[str], lesson_id: str
) -> frozenset[str]:
    return completed | {lesson_id}


before = frozenset({"cs-01"})
after = add_complete(before, "db-01")
assert before == frozenset({"cs-01"})
assert after == frozenset({"cs-01", "db-01"})
```

Hàm giả định mã bài đã được kiểm tra ở lớp khác; nếu nghiệp vụ không cho mã tùy ý, cần bổ sung kiểm tra catalog.

### Bài 5 — Chứng minh bất biến

**Đề:** Cho `C ⊆ U` và `x ∈ U`. Chứng minh `C ∪ {x} ⊆ U`.

**Đáp án:** Một phần tử bất kỳ của `C ∪ {x}` hoặc thuộc C hoặc bằng x. Nếu thuộc C thì thuộc U do `C ⊆ U`; nếu bằng x thì thuộc U theo giả thiết. Vậy mọi phần tử của tập mới thuộc U.

### Bài 6 — Mất cập nhật đồng thời

**Đề:** Hai yêu cầu cùng đọc `version=4`, một yêu cầu thêm A, yêu cầu còn lại thêm B. Nếu cả hai ghi đè toàn bộ tập, điều gì có thể xảy ra?

**Đáp án:** Yêu cầu ghi sau có thể **xóa khỏi trạng thái chính thức** kết quả ghi trước, dù cả hai tính toán đúng trên trạng thái đã đọc. Cần cơ chế **compare-and-swap**, cập nhật nguyên tử hoặc transaction phù hợp; khi có xung đột phiên bản, đọc lại rồi áp dụng lại thao tác.

### Bài 7 — Chọn cấu trúc dữ liệu

**Đề:** Một ứng dụng cần biết mỗi bài được học viên làm bao nhiêu lần và lịch sử điểm từng lần. `frozenset` các mã bài có đủ không?

**Đáp án:** Không. Nó chỉ cho biết bài có thuộc tập hay không, mất thứ tự và số lần xuất hiện. Cần lưu lịch sử lần nộp hoặc ánh xạ đến danh sách/chuỗi sự kiện, với quy tắc trạng thái và mức bất biến phù hợp.

### Bài 8 — Hiệu năng cập nhật

**Đề:** Vì sao tạo một bản sao toàn bộ tập mỗi lần thêm bài có thể tốn kém với 100.000 lần cập nhật? Có cách nào vừa sử dụng mutable vừa tạo kết quả bất biến?

**Đáp án:** Nếu kích thước tập tăng dần, mỗi lần sao chép có thể cần duyệt lại hàng nghìn đến hàng trăm nghìn phần tử, tổng chi phí có thể tiến tới bậc hai. Có thể dùng `set` cục bộ để tích lũy, rồi tạo một `frozenset` khi công bố trạng thái. Nếu cần giữ nhiều phiên bản, cân nhắc cấu trúc persistent chia sẻ nhánh.

### Bài 9 — Giao diện chỉ đọc

**Đề:** Một `MappingProxyType` được tạo từ dict `settings`. Người nhận proxy không sửa trực tiếp được, vậy giá trị quan sát qua proxy có mãi không đổi không?

**Đáp án:** Không. Proxy là **góc nhìn trực tiếp** vào dict gốc; nếu chủ sở hữu dict sửa giá trị, proxy cũng thấy giá trị mới. Muốn snapshot, cần tạo phiên bản dữ liệu phù hợp rồi kiểm soát nguồn bên dưới.

### Bài 10 — Phiên bản dữ liệu

**Đề:** Trạng thái `S0` có `version=7`. Hai yêu cầu A, B cùng tính trạng thái mới từ S0. Một câu lệnh SQL chỉ ghi nếu phiên bản hiện tại bằng 7. Nếu A ghi thành công nâng lên 8, điều gì nên xảy ra khi B thử ghi?

**Đáp án:** B phải nhận kết quả **xung đột** (không có bản ghi được cập nhật với `version=7`), không được coi là đã ghi thành công. B có thể đọc phiên bản 8 rồi tính lại từ trạng thái mới, hoặc áp dụng chính sách xử lý xung đột phù hợp.

## 22. Quy trình chọn mô hình trạng thái

Khi thiết kế cấu trúc dữ liệu cho một chức năng, hãy tự kiểm:

1. **Ý nghĩa dữ liệu:** đây là tập, danh sách có thứ tự, bản ghi, ánh xạ hay lịch sử sự kiện?
2. **Ai sở hữu:** một hàm, một đối tượng, một tiến trình hay nhiều dịch vụ?
3. **Ai được phép cập nhật:** có chia sẻ tham chiếu hay không?
4. **Cần snapshot không:** bản sao nông, bản sao sâu, giá trị bất biến hay cấu trúc persistent?
5. **Dữ liệu có lồng nhau không:** loại container ngoài đã đủ để bảo vệ phần bên trong chưa?
6. **Phép chuyển trạng thái:** đầu vào, sự kiện, đầu ra và lỗi được định nghĩa như thế nào?
7. **Bất biến logic:** tính chất nào phải luôn đúng sau mỗi chuyển đổi?
8. **Đồng thời:** cập nhật nhiều tác nhân có thể mất dữ liệu không? Ai công bố phiên bản chính thức?
9. **Chi phí:** tần suất cập nhật, số phần tử, số phiên bản cần giữ, bộ nhớ và thời gian?
10. **Kiểm thử:** có kiểm tra ảnh chụp cũ, aliasing, sự kiện trùng và xung đột phiên bản không?

### Bảng ghi nhớ ngắn

| Khái niệm | Cần nhớ |
| --- | --- |
| Mutation | Sửa nội dung một đối tượng đã tồn tại. |
| Rebinding | Gán một tên sang đối tượng khác. |
| Aliasing | Nhiều tham chiếu cùng chỉ một đối tượng. |
| Shallow copy | Sao chép container ngoài, thường chia sẻ các phần tử con. |
| Deep copy | Sao chép đệ quy khi kiểu hỗ trợ, có chi phí và giới hạn. |
| Immutable object | Không bị sửa tại chỗ theo giao diện kiểu. |
| Deep immutability | Toàn bộ cấu trúc có thể truy cập không bị sửa qua các đường tham chiếu hợp lệ. |
| Pure transition | Tính trạng thái mới từ trạng thái và sự kiện, không thay đổi dữ liệu bên ngoài. |
| Persistent structure | Giữ được phiên bản cũ khi tạo phiên bản mới. |
| Structural sharing | Phiên bản mới dùng chung các nhánh bất biến không thay đổi. |
| Program invariant | Mệnh đề phải đúng ở mọi trạng thái hợp lệ. |
| Lost update | Một thay đổi bị ghi đè bởi thay đổi tính từ phiên bản cũ. |
| Optimistic concurrency | Chỉ ghi khi phiên bản đọc và phiên bản hiện tại khớp nhau. |

## 23. Kết luận

**Dữ liệu khả biến** cho phép sửa một đối tượng tại chỗ; **dữ liệu bất biến** yêu cầu tạo một giá trị hoặc phiên bản mới khi cần thay đổi nội dung. Hai cách đều có vai trò trong thiết kế chương trình. Điều quan trọng là phân biệt **tên**, **đối tượng**, **tham chiếu**, **giá trị** và **trạng thái**, bởi cùng một phép cập nhật có thể ảnh hưởng rất khác nhau đến những phần còn lại của hệ thống.

Các ví dụ `list`, `dict`, `tuple`, `frozenset` và `dataclass(frozen=True)` cho thấy bất biến không đơn thuần là “không có dòng lệnh gán”; phải xét cả **dữ liệu con và tham chiếu chia sẻ**. Thiết kế hàm chuyển `S' = f(S,e)` giúp làm rõ bất biến, dễ kiểm thử và bảo vệ phiên bản cũ, nhưng **không tự giải quyết ghi bền vững hoặc cập nhật đồng thời**. Những việc đó cần giao dịch, quản lý phiên bản và cơ chế nhất quán phù hợp.

Một nguyên tắc thực hành hữu ích là **sử dụng khả biến có kiểm soát trong phạm vi sở hữu riêng, công bố dữ liệu bằng giao diện và hợp đồng rõ ràng, ưu tiên phiên bản bất biến khi cần chia sẻ hoặc lưu snapshot**. Khi đánh giá cùng lúc tính đúng, cấu trúc dữ liệu, hiệu năng và trạng thái qua nhiều tác nhân, người học có nền tảng vững chắc để phát triển phần mềm dễ suy luận và ít lỗi hơn.
