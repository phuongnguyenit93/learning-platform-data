# Tập hợp như kiểu dữ liệu trừu tượng không chứa phần tử trùng

Một hệ thống đăng ký hội thảo nhận được những mã người tham dự sau: `["A17", "B04", "A17", "C12", "B04"]`. Nếu mục tiêu là đếm **người tham dự khác nhau**, câu trả lời phải là `3` chứ không phải `5`. Ta không quan tâm một mã được gửi đến mấy lần; điều quan trọng là mã đó **có thuộc tập mã đã đăng ký hay không**.

Đây là tư duy của **tập hợp** (*set*), một **kiểu dữ liệu trừu tượng** (*abstract data type – ADT*) biểu diễn một tập các phần tử phân biệt và cung cấp những thao tác như thêm, xóa, kiểm tra thành viên, hợp và giao. Tính chất trung tâm là: **một phần tử không thể xuất hiện hai lần theo quan hệ bằng nhau mà tập hợp đã chọn**.

Bài học thuộc chương **Tập hợp và ánh xạ** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời nghiên cứu bất biến, phép toán và độ phức tạp về thời gian, bộ nhớ để chọn cấu trúc phù hợp. Từ Set ADT, ta sẽ thấy **cùng một hợp đồng logic** có thể được cài bằng mảng, danh sách liên kết, bảng băm, cây tìm kiếm hoặc dãy bit, nhưng chi phí rất khác nhau.

Sau bài này, bạn có thể:

- Đặc tả tập hợp bằng **trạng thái, bất biến và các phép toán**, không phụ thuộc cách lưu trữ.
- Giải thích tính không trùng lặp theo **quan hệ bằng nhau** chứ không đơn thuần theo địa chỉ đối tượng.
- Phân biệt `Set` với `List`, `Multiset` và `Map`, đặc biệt về thứ tự và số lần xuất hiện.
- Viết các phép thêm, xóa, kiểm tra thành viên, hợp, giao, hiệu, hiệu đối xứng và kiểm tra tập con.
- Phân tích chi phí của những cách cài đặt khác nhau và lý do Hash Set chỉ có `O(1)` **kỳ vọng** cho một số thao tác.
- Áp dụng tập hợp để khử trùng, theo dõi trạng thái đã thăm trong đồ thị và xử lý danh sách quyền.

## 1. Set là một ADT, không phải một kiểu mảng cụ thể

Trong toán học, một tập hợp `S` là một tập các phần tử, trong đó mỗi phần tử chỉ được tính **một lần**. Chẳng hạn:

\[
S=\{2,5,8\}.
\]

Khi nói “thêm `5` vào `S`”, ta không tạo một phần tử `5` thứ hai:

\[
\{2,5,8\}\cup\{5\}=\{2,5,8\}.
\]

Ở mức ADT, Set mô tả:

- **Trạng thái quan sát được:** tập các phần tử hiện có.
- **Quy tắc bằng nhau:** khi nào hai đầu vào được coi là cùng một phần tử.
- **Phép toán hợp lệ:** thêm, xóa, kiểm tra có mặt, lấy số phần tử, kết hợp nhiều tập.
- **Cam kết đối với người dùng:** phần tử không trùng và các phép toán trả kết quả đúng theo đặc tả.

ADT **không bắt buộc** phải dùng bảng băm. Một `Set` có thể lưu bằng danh sách chưa sắp xếp, mảng đã sắp, cây tìm kiếm cân bằng hoặc bitset. Tính duy nhất là **bất biến logic**; cách duy trì bất biến mới quyết định độ phức tạp.

### 1.1. Sự khác nhau giữa tập hợp và dãy

Xét hai dãy:

```text
L1 = [2, 5, 2, 8]
L2 = [8, 2, 5]
```

Là **dãy** (*sequence*), chúng khác nhau: `L1` chứa hai lần `2` và có thứ tự khác `L2`. Nhưng nếu diễn giải thành tập hợp, cả hai cho:

\[
\operatorname{set}(L1)=\operatorname{set}(L2)=\{2,5,8\}.
\]

Từ “không chứa phần tử trùng” nghĩa là không ghi nhận số lần xuất hiện; không có nghĩa mọi ngôn ngữ phải hiển thị tập theo một thứ tự cố định. Nếu đề bài cần **thứ tự xuất hiện** hoặc **số lần lặp**, một Set đơn thuần không cung cấp đủ thông tin.

### 1.2. Quan hệ bằng nhau là phần của hợp đồng

Giả sử hai bản ghi:

```text
User(id=42, name="Minh")
User(id=42, name="MINH")
```

Chúng là **cùng phần tử hay hai phần tử khác nhau**? Điều này tùy quy tắc:

- Nếu định danh người dùng là `id`, hai bản ghi có cùng `id=42` là một người.
- Nếu so sánh toàn bộ cặp `(id,name)`, chúng có thể được coi là khác.
- Nếu tên được so sánh không phân biệt chữ hoa/chữ thường, có thể cần **chuẩn hóa** trước khi xác định bằng nhau.

Đối với một Set, quan hệ nhận biết “cùng phần tử” phải đủ nhất quán để các phép kiểm tra và thao tác duy trì được tính duy nhất. Về mặt toán học, quan hệ tương đương thường cần **phản xạ, đối xứng và bắc cầu**. Nếu phép bằng nhau thay đổi tùy thời điểm hoặc không nhất quán với cách đánh chỉ mục, một tập hợp đã cài có thể hoạt động khó dự đoán.

## 2. Đặc tả hình thức của Set ADT

Gọi `U` là miền các phần tử được phép đưa vào tập. Trạng thái của ADT là một tập con hữu hạn:

\[
S\subseteq U.
\]

Trong mỗi thao tác, ký hiệu `S` là trạng thái **trước**, `S'` là trạng thái **sau**. Một hợp đồng cơ bản có thể là:

| Phép toán | Điều kiện đầu vào | Giá trị trả về | Trạng thái sau |
| --- | --- | --- | --- |
| `empty()` | Không | Set rỗng | `S' = ∅` |
| `contains(x)` | `x ∈ U` | `true` khi và chỉ khi `x ∈ S` | `S' = S` |
| `add(x)` | `x ∈ U` | Có thể trả cờ “mới được thêm” | `S' = S ∪ {x}` |
| `discard(x)` | `x ∈ U` | Có thể trả cờ “đã xóa” | `S' = S ∖ {x}` |
| `size()` | Không | Số phần tử của `S` | `S' = S` |
| `is_empty()` | Không | `true` khi `S` không có phần tử | `S' = S` |
| `clear()` | Không | Không bắt buộc | `S' = ∅` |

Chỉ `add`, `discard` và `clear` thay đổi trạng thái. Những thao tác đọc như `contains` và `size` không đổi tập.

### 2.1. Các hậu điều kiện quan trọng

Với `add(x)`:

- Sau khi thêm, `contains(x)` phải đúng.
- Nếu `x` đã thuộc `S`, tập không thay đổi.
- Nếu `x` chưa thuộc `S`, kích thước tăng đúng `1`.

Với `discard(x)`:

- Sau khi xóa, `contains(x)` phải sai.
- Nếu `x` không có sẵn, tập không thay đổi.
- Nếu `x` có sẵn, kích thước giảm đúng `1`.

Do đó, hai thao tác này có **tính lũy đẳng** ở mức trạng thái:

\[
\operatorname{add}(\operatorname{add}(S,x),x)
=\operatorname{add}(S,x),
\]

\[
\operatorname{discard}(\operatorname{discard}(S,x),x)
=\operatorname{discard}(S,x).
\]

Lưu ý: không phải mọi API dùng cùng tên hay cùng kiểu giá trị trả về. Trong Python, `set.add(x)` trả `None`, `set.discard(x)` không lỗi nếu `x` vắng mặt, còn `set.remove(x)` ném `KeyError` khi vắng mặt. Trong C++ `std::unordered_set::insert` trả thông tin về việc thêm có thành công hay phần tử đã tồn tại. **Hợp đồng ADT** tách ngữ nghĩa tập hợp khỏi lựa chọn API cụ thể.

### 2.2. Bất biến biểu diễn và bất biến logic

**Bất biến logic** là:

\[
\forall x\in U,\quad \text{số lần xuất hiện của }x\text{ trong }S\in\{0,1\}.
\]

Nhưng cách cài đặt phải diễn đạt bất biến theo biểu diễn đang dùng:

- **Mảng chưa sắp:** không có hai vị trí `i ≠ j` chứa hai giá trị được coi là bằng nhau.
- **Mảng đã sắp:** mọi phần tử theo thứ tự khóa và không có hai phần tử kề nhau bằng nhau.
- **Hash Set:** phần tử được đặt vào bucket theo hash, không có hai khóa bằng nhau trong toàn tập.
- **Cây tìm kiếm cân bằng:** khóa tuân thủ quan hệ thứ tự của cây; không có hai khóa bằng nhau.
- **Bitset:** bit `i` chỉ có hai trạng thái `0` hoặc `1`, tự nhiên không lưu được “ba bản sao” của phần tử thứ `i`.

Như vậy, “đưa thêm phần tử trùng vào Set” không đơn thuần là lỗi hiển thị. Nó sẽ phá đặc tả `size`, `contains` và các phép toán tập hợp.

## 3. Các phép đại số trên tập hợp

Với hai tập `A` và `B` cùng quy tắc định danh phần tử, những phép cơ bản gồm:

| Phép | Ký hiệu | Ý nghĩa |
| --- | --- | --- |
| **Hợp** (*union*) | `A ∪ B` | Có trong ít nhất một tập |
| **Giao** (*intersection*) | `A ∩ B` | Có trong cả hai tập |
| **Hiệu** (*difference*) | `A ∖ B` | Có trong `A` nhưng không có trong `B` |
| **Hiệu đối xứng** (*symmetric difference*) | `A △ B` | Có trong đúng một tập |
| **Tập con** (*subset*) | `A ⊆ B` | Mọi phần tử của `A` cũng thuộc `B` |
| **Rời nhau** (*disjoint*) | `A ∩ B = ∅` | Không có phần tử chung |

Đặt:

\[
A=\{1,2,3,5\},\qquad B=\{3,4,5,7\}.
\]

Ta có:

```text
A = {1, 2, 3, 5}
B = {3, 4, 5, 7}

A ∪ B = {1, 2, 3, 4, 5, 7}
A ∩ B = {3, 5}
A ∖ B = {1, 2}
B ∖ A = {4, 7}
A △ B = {1, 2, 4, 7}
```

Tập hợp **không chứa trùng** nên trong `A ∪ B`, các phần tử `3` và `5` chỉ xuất hiện một lần, dù chúng có mặt ở cả hai tập.

### 3.1. Các luật cần nhớ

Với các tập `A`, `B`, `C`:

**Giao hoán:**

\[
A\cup B=B\cup A,\qquad A\cap B=B\cap A.
\]

**Kết hợp:**

\[
(A\cup B)\cup C=A\cup(B\cup C).
\]

**Lũy đẳng:**

\[
A\cup A=A,\qquad A\cap A=A.
\]

**Phân phối:**

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C).
\]

**Hiệu không giao hoán:** `A ∖ B` thường **khác** `B ∖ A`.

**Kích thước hợp hai tập:**

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Ví dụ `A` và `B` đều có 4 phần tử, giao có 2 phần tử nên hợp có `4+4-2=6` phần tử. Công thức này phản ánh việc không được tính phần tử chung hai lần.

### 3.2. Hai phép kiểm tra rất hữu ích

Ta có:

\[
A\subseteq B\quad\Longleftrightarrow\quad A\setminus B=\varnothing,
\]

\[
A\cap B=\varnothing\quad\Longleftrightarrow\quad
\text{A và B rời nhau}.
\]

Những đẳng thức này vừa là định nghĩa, vừa có thể dùng làm kiểm thử tự động cho một hiện thực Set.

## 4. Python `set`: ví dụ đầy đủ về ngữ nghĩa

Python cung cấp `set` để lưu các phần tử phân biệt và `frozenset` cho một tập bất biến ở mức giao diện. Mặc định, `set` dùng phép bằng nhau và hash của các phần tử.

```python
attendees = {"A17", "B04", "A17", "C12", "B04"}

assert len(attendees) == 3
assert attendees == {"A17", "B04", "C12"}
assert "A17" in attendees
assert "Z99" not in attendees

attendees.add("A17")     # Đã có: không thêm lần hai.
assert len(attendees) == 3

attendees.add("D08")     # Mã mới: tăng đúng một phần tử.
assert len(attendees) == 4

attendees.discard("Z99") # Vắng mặt: không ném lỗi.
attendees.remove("D08")  # Có mặt: xóa phần tử.
assert attendees == {"A17", "B04", "C12"}
```

**Không nên phụ thuộc thứ tự duyệt của `set` trong Python.** Việc in `set` có thể cho thứ tự trông ổn định trong một số lần chạy nhưng API không cam kết một thứ tự chèn hay thứ tự sắp xếp. Tương tự, thứ tự các kết quả của phép hợp/giao không phải phần của Set ADT.

### 4.1. Tập rỗng: cú pháp dễ nhầm

```python
empty_set = set()
empty_dict = {}

assert isinstance(empty_set, set)
assert isinstance(empty_dict, dict)
assert len(empty_set) == 0
```

Trong Python, `{}` tạo **dictionary (map)** rỗng chứ không tạo set rỗng; vì vậy phải dùng `set()`.

### 4.2. Các phép tập hợp trong Python

```python
a = {1, 2, 3, 5}
b = {3, 4, 5, 7}

assert a.union(b) == {1, 2, 3, 4, 5, 7}
assert a.intersection(b) == {3, 5}
assert a.difference(b) == {1, 2}
assert b.difference(a) == {4, 7}
assert a.symmetric_difference(b) == {1, 2, 4, 7}

assert {3, 5}.issubset(a)
assert a.issuperset({1, 5})
assert {8, 9}.isdisjoint(a)
assert a != b

# Các phương thức ở trên tạo tập kết quả mới, không sửa a và b.
assert a == {1, 2, 3, 5}
assert b == {3, 4, 5, 7}
```

Ở đây dùng phương thức để tránh nhầm toán tử bit với phép tập hợp, nhưng Python `set` cũng hỗ trợ toán tử tương ứng: `a | b` cho hợp, `a & b` cho giao, `a - b` cho hiệu và `a ^ b` cho hiệu đối xứng. Khi viết những toán tử này bên trong **bảng Markdown**, ký tự gạch đứng cần được thoát để không bị hiểu nhầm là cột mới.

### 4.3. Tính duy nhất không có nghĩa “phân biệt mọi kiểu”

Trong Python:

```python
values = {1, True}
assert len(values) == 1
assert 1 == True

codes = {"a", "A"}
assert len(codes) == 2
```

`True` được coi là bằng `1` trong ngữ nghĩa so sánh và hash thích hợp của Python, nên tập trên chỉ có một phần tử. Trong khi đó hai chuỗi `"a"` và `"A"` được coi là khác theo phép bằng nhau mặc định. Nếu nghiệp vụ yêu cầu **không phân biệt chữ hoa/chữ thường**, hãy **chuẩn hóa trước** khi đưa vào tập:

```python
raw_codes = ["AbC", "abc", "XYZ", "xYz"]
normalized = {code.casefold() for code in raw_codes}
assert normalized == {"abc", "xyz"}
```

Với mã người dùng, địa chỉ email, tên sản phẩm hoặc chuỗi Unicode, quy tắc chuẩn hóa phải được thiết kế theo nghiệp vụ; `casefold()` là một kỹ thuật so khớp không phân biệt hoa/thường chứ không phải quy tắc nhận dạng chính xác mọi loại định danh.

## 5. Tập hợp không có phần tử trùng khác gì List, Multiset và Map?

Nhiều lỗi thiết kế bắt nguồn từ việc dùng Set khi bài toán thực sự cần **thứ tự**, **tần suất** hoặc **giá trị gắn với khóa**.

| Kiểu dữ liệu trừu tượng | Phần tử trùng | Có yêu cầu thứ tự vị trí? | Thông tin chính |
| --- | --- | --- | --- |
| **Set** | Không, theo quan hệ bằng nhau đã chọn | Không, theo ADT cơ bản | Phần tử có thuộc tập hay không |
| **List/Sequence** | Có thể có | Có | Phần tử ở vị trí thứ `i`; thứ tự xuất hiện |
| **Multiset/Bag** | Có, lưu số lần xuất hiện | Không bắt buộc | Phần tử xuất hiện **bao nhiêu lần** |
| **Map/Dictionary** | **Khóa** không trùng; giá trị có thể trùng | Không bắt buộc theo ADT cơ bản | Ánh xạ từ mỗi khóa đến một giá trị |

Xét dữ liệu:

```text
["red", "blue", "red", "green", "red"]
```

- `Set` giữ `{"red","blue","green"}`: có 3 màu phân biệt.
- `List` giữ cả 5 lượt theo thứ tự.
- `Multiset` ghi số lần: `red:3`, `blue:1`, `green:1`.
- `Map` có thể lưu `{"red":3,"blue":1,"green":1}`; đây là một cách **cài đếm tần suất bằng map**, không có nghĩa mọi Map đều là Multiset.

### 5.1. Set và Map có quan hệ nhưng không đồng nhất

Một Map chứa các cặp `(key,value)`; mỗi khóa chỉ có một giá trị đang được gắn vào tại thời điểm quan sát. Ta có thể xem **tập các khóa** của Map là một Set, nhưng Map giữ thêm dữ liệu ở mỗi khóa.

Ví dụ Python:

```python
scores = {"Lan": 9, "Minh": 8, "Hoa": 9}
names = set(scores)  # Lấy các khóa của map.

assert names == {"Lan", "Minh", "Hoa"}
assert len(names) == 3
assert scores["Lan"] == scores["Hoa"] == 9
```

Hai giá trị `9` giống nhau không làm Map vi phạm tính duy nhất: **chỉ có khóa mới phải duy nhất**. Nếu cần lưu nhiều giá trị cho cùng một khóa, có thể thiết kế `Map<Key, List<Value>>` hoặc một multimap theo đúng yêu cầu.

### 5.2. Khử trùng nhưng vẫn giữ thứ tự xuất hiện

Nếu đầu ra cần giữ thứ tự **lần xuất hiện đầu tiên**, không nên chỉ chuyển danh sách sang `set` rồi dùng trực tiếp thứ tự duyệt. Có thể dùng một Set để kiểm tra nhanh, đồng thời giữ một List làm kết quả:

```python
def unique_in_first_seen_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []

    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


data = ["A17", "B04", "A17", "C12", "B04"]
assert unique_in_first_seen_order(data) == ["A17", "B04", "C12"]
```

Với giả định tra cứu/thêm hash set có thời gian hằng số kỳ vọng, toàn bộ thao tác mất `O(n)` thời gian kỳ vọng, thêm `O(k)` bộ nhớ cho `k` phần tử phân biệt. Nó trả **dãy không lặp theo thứ tự xuất hiện**, không phải bản thân Set có thứ tự.

## 6. Tự xây Set bằng danh sách: thấy rõ bất biến không trùng

Để hiểu Set là ADT, ta có thể cài một phiên bản đơn giản bằng mảng động. Cách này **không tối ưu**, nhưng minh họa rõ điều kiện “thêm nếu chưa có”.

```python
class ListBackedSet:
    def __init__(self) -> None:
        self._items: list[int] = []

    def contains(self, x: int) -> bool:
        return x in self._items

    def add(self, x: int) -> bool:
        """Trả True nếu thêm mới; False nếu đã có."""
        if self.contains(x):
            return False
        self._items.append(x)
        return True

    def discard(self, x: int) -> bool:
        """Trả True nếu thực sự xóa; False nếu x vắng mặt."""
        for i, value in enumerate(self._items):
            if value == x:
                self._items.pop(i)
                return True
        return False

    def size(self) -> int:
        return len(self._items)

    def is_empty(self) -> bool:
        return self.size() == 0


my_set = ListBackedSet()
assert my_set.add(5) is True
assert my_set.add(2) is True
assert my_set.add(5) is False
assert my_set.size() == 2
assert my_set.contains(2) is True
assert my_set.discard(2) is True
assert my_set.discard(2) is False
assert my_set.size() == 1
```

**Bất biến:** với mọi `i ≠ j` là chỉ số hợp lệ, `_items[i] != _items[j]` theo phép bằng nhau đã chọn.

**Vì sao `add` giữ bất biến?**

1. Trước `add`, giả định danh sách chưa có phần tử trùng.
2. Nếu tìm thấy `x`, thuật toán không làm gì: bất biến vẫn đúng.
3. Nếu không tìm thấy `x`, thêm một phần tử mới khác mọi phần tử đang có: bất biến vẫn đúng.

**Vì sao `discard` giữ bất biến?** Xóa một phần tử khỏi một danh sách không trùng không thể tạo ra hai phần tử trùng mới.

Chi phí: `contains` duyệt tối đa `n` phần tử nên `O(n)`; `add` cũng `O(n)` do kiểm tra tồn tại; `discard` tìm kiếm và có thể dồn phần tử trong mảng nên `O(n)` trường hợp xấu. Bộ nhớ lưu `n` phần tử là `O(n)`, chưa kể dung lượng dự trữ của mảng động. Tuy chậm với `n` lớn, đây vẫn là một **hiện thực Set đúng**.

## 7. Các cách biểu diễn Set và độ phức tạp

Gọi `n=|S|` là số phần tử phân biệt. Bảng dưới xét thao tác đơn lẻ trong điều kiện triển khai và so sánh khóa phù hợp.

| Biểu diễn | `contains(x)` | `add(x)` | `discard(x)` | Thế mạnh / hạn chế |
| --- | --- | --- | --- | --- |
| Mảng/danh sách chưa sắp | `O(n)` xấu nhất | `O(n)` xấu nhất để chống trùng | `O(n)` xấu nhất | Dễ cài; phù hợp tập nhỏ |
| Mảng đã sắp, không trùng | `O(log(n+1))` bằng nhị phân | `O(n)` xấu nhất do dịch phần tử | `O(n)` xấu nhất | Duyệt theo thứ tự, cache tốt; cập nhật giữa dãy tốn kém |
| Hash Set với băm/phân bố phù hợp | `O(1)` kỳ vọng | `O(1)` kỳ vọng, khấu hao khi mở rộng | `O(1)` kỳ vọng | Tra cứu nhanh; không bảo đảm thứ tự duyệt |
| Cây tìm kiếm cân bằng | `O(log(n+1))` xấu nhất | `O(log(n+1))` xấu nhất | `O(log(n+1))` xấu nhất | Duyệt có thứ tự và hỗ trợ truy vấn khoảng |
| Bitset trên miền `m` phần tử đã đánh số | `O(1)` truy cập bit | `O(1)` đặt bit | `O(1)` xóa bit | Bộ nhớ phụ thuộc miền: `Θ(m)` bit, dù tập thưa |

Đối với Hash Set, các cận kỳ vọng phụ thuộc chất lượng hàm băm, quản lý tải và mô hình khóa. **Trường hợp xấu** của thao tác riêng lẻ có thể là `O(n)` khi nhiều khóa va chạm hoặc cấu trúc cần mở rộng; do đó không được nói “mọi lần thêm hay tìm của Set đều chắc chắn `O(1)`”.

Ở một số bảng băm triển khai bucket bằng cây hoặc có cơ chế chống tấn công va chạm, cận xấu nhất có thể khác. Muốn đưa ra bảo đảm cụ thể, phải dựa trên hợp đồng thư viện đang dùng.

### 7.1. Dung lượng bộ nhớ

- **Mảng chứa `n` phần tử:** `O(n)` ô chứa, có thể có dung lượng trống dự trữ.
- **Hash Set:** thường `O(n)` bộ nhớ theo số phần tử với bảng có hệ số tải được khống chế; có thêm bucket, metadata và khoảng trống.
- **Cây cân bằng:** `O(n)` nút, mỗi nút thường mang thêm con trỏ và thông tin cân bằng.
- **Bitset:** `m` bit cho toàn miền cộng đệm theo từ máy; thích hợp khi `m` quản lý được và thao tác tập hợp số lượng lớn là thường xuyên.

Thứ tự duyệt là khác biệt chức năng: một **ordered set** như `std::set` của C++ duyệt khóa theo thứ tự so sánh; một **unordered set** như `std::unordered_set` không cam kết thứ tự ấy. Không được dựa vào việc “hash set hiện ra đã sắp” chỉ vì dữ liệu đầu vào nhỏ.

### 7.2. Chi phí so sánh khóa

Ký hiệu `O(1)` cho kiểm tra một khóa thường giả định việc tính hash hoặc so sánh một khóa có chi phí hằng số. Nếu khóa là chuỗi dài `L` ký tự, tính hash và so sánh có thể tốn thời gian theo `L`; khi đó phải tính thêm chi phí xử lý khóa.

Tương tự, cây tìm kiếm cần một phép so sánh thứ tự nhất quán; với khóa dài và bộ so sánh phức tạp, `O(log n)` bước trong cây không đồng nghĩa `O(log n)` thời gian máy không phụ thuộc kích thước khóa.

## 8. Hash Set: bằng nhau, băm và phần tử có thể thay đổi

Với Set cài bằng bảng băm, hàm `hash(x)` quyết định vùng dự kiến để tìm `x`. Muốn hoạt động đúng, hai phần tử **bằng nhau** phải cho giá trị hash **bằng nhau**:

\[
x=y\quad\Longrightarrow\quad hash(x)=hash(y).
\]

Chiều ngược lại **không bắt buộc**: hai giá trị khác nhau có thể va chạm hash và vẫn phải được giữ thành hai phần tử của Set nếu chúng không bằng nhau.

### 8.1. Vì sao khóa phải ổn định khi nằm trong Hash Set?

Giả sử một đối tượng được đưa vào bảng băm dựa trên trường `id`. Sau đó chương trình sửa `id`, làm thay đổi kết quả hash hoặc bằng nhau. Khi tìm lại, bảng có thể tra theo bucket mới trong khi đối tượng vẫn nằm ở bucket cũ. Lúc đó, việc tìm, xóa hoặc ngăn phần tử trùng có thể thất bại.

Vì vậy, một nguyên tắc thực hành là **không sửa những thuộc tính quyết định hash/equality của phần tử trong lúc nó đang nằm trong Hash Set**. Nếu cần đổi khóa, hãy xóa theo khóa cũ, tạo khóa mới rồi thêm lại theo hợp đồng thư viện; cũng có thể dùng đối tượng khóa bất biến.

Trong Python, `set` yêu cầu phần tử **hashable**. List và dictionary có thể thay đổi nên mặc định không thể làm phần tử của `set`:

```python
allowed = {(12, "read"), (15, "write")}
assert (12, "read") in allowed

# Lỗi TypeError nếu chạy vì list không hashable:
# bad = {[12, "read"]}
```

Không phải một tuple bất kỳ đều hashable: nếu bên trong tuple chứa một list thì tuple ấy cũng không thể được hash theo mặc định. Ngược lại, Set ADT về mặt toán học **không đòi hỏi hash**; đó là ràng buộc của một kiểu hiện thực.

### 8.2. Khóa định danh bất biến

Với một bản ghi người dùng, nên phân biệt **định danh dùng làm khóa Set** và **các thuộc tính có thể thay đổi**:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class UserKey:
    tenant_id: int
    user_id: int


registered: set[UserKey] = set()
registered.add(UserKey(1, 42))
registered.add(UserKey(1, 42))
registered.add(UserKey(2, 42))

assert len(registered) == 2
assert UserKey(1, 42) in registered
```

Ở đây `UserKey(1,42)` và `UserKey(2,42)` là **hai khóa khác nhau** vì `tenant_id` khác. Bộ khóa bất biến giúp giữ ổn định ngữ nghĩa của hash và equality; phần hồ sơ có thể thay đổi nên được lưu riêng, chẳng hạn trong Map từ `UserKey` đến dữ liệu hồ sơ.

### 8.3. Chú ý hiệu lực của bộ duyệt

Set là tập hợp **không có thứ tự logic** theo đặc tả cơ bản, nhưng mỗi cách cài vẫn có một cơ chế duyệt. Thao tác thêm/xóa khi đang duyệt có thể làm bộ duyệt mất hiệu lực hoặc ném lỗi, tùy container.

Trong Python, đổi kích thước `set` trong lúc lặp trực tiếp có thể gây `RuntimeError`. Nếu cần xóa theo điều kiện, có thể tạo tập kết quả mới:

```python
ids = {10, 11, 12, 13}
ids = {x for x in ids if x % 2 == 0}
assert ids == {10, 12}
```

Trong C++, `std::unordered_set` có thể làm mất iterator khi rehash; việc xóa phần tử làm mất iterator tới chính phần tử bị xóa. **Không thể suy quy tắc iterator chỉ từ việc Set có duy nhất các phần tử.**

## 9. Đếm chi phí của hợp, giao và hiệu

Đặt `n=|A|` và `m=|B|`. Nếu `A` và `B` được lưu bằng **Hash Set** và kiểm tra thành viên có thời gian `O(1)` kỳ vọng, ta có thể cài các phép toán như sau:

| Phép | Phương pháp | Thời gian kỳ vọng | Bộ nhớ cho kết quả |
| --- | --- | --- | --- |
| `A ∪ B` | Đưa toàn bộ phần tử của `A` và `B` vào Set mới | `O(n+m)` | `O(n+m)` trường hợp xấu |
| `A ∩ B` | Duyệt tập nhỏ hơn, kiểm tra thành viên trong tập lớn hơn | `O(min(n,m))` | `O(min(n,m))` |
| `A ∖ B` | Duyệt `A`, giữ phần tử không có trong `B` | `O(n)` | `O(n)` |
| `A △ B` | Lấy phần tử chỉ thuộc đúng một tập | `O(n+m)` | `O(n+m)` |
| `A ⊆ B` | Kiểm tra từng phần tử của `A` có trong `B` không | `O(n)` | `O(1)` phụ |
| `A` và `B` rời nhau | Duyệt tập nhỏ hơn, dừng khi thấy phần tử chung | `O(min(n,m))` xấu nhất theo kỳ vọng hash | `O(1)` phụ |

Bảng giả định chỉ tính số thao tác trên phần tử/khóa với chi phí hash và so sánh phù hợp; các cận bộ nhớ kết quả không bao gồm dữ liệu nguồn. Một phép hợp/giao tạo Set mới còn phải cấp phát vùng lưu trữ và có thể rehash.

**Lưu ý về cận giao `O(min(n,m))`:** kết quả được xây bằng cách duyệt **tập có ít phần tử hơn** và tra cứu trong tập kia. Nếu code luôn duyệt tập lớn, cận thao tác theo kích thước lớn hơn có thể thành `O(max(n,m))`.

### 9.1. Cùng phép toán, biểu diễn khác thì chi phí khác

Nếu hai tập được lưu bằng **hai dãy đã sắp**, ta có thể tìm giao bằng hai con trỏ, mỗi con trỏ tiến về phía trước không quá số phần tử của dãy:

```python
def intersect_sorted_unique(a: list[int], b: list[int]) -> list[int]:
    """Hai dãy đầu vào đã tăng nghiêm ngặt, không trùng."""
    i = j = 0
    result: list[int] = []

    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            result.append(a[i])
            i += 1
            j += 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1

    return result


assert intersect_sorted_unique([1, 3, 5, 7], [2, 3, 4, 7, 9]) == [3, 7]
```

Độ phức tạp là `O(n+m)` thời gian và `O(|A∩B|)` bộ nhớ đầu ra, chưa kể hai dãy đầu vào. Cách làm này có thể tận dụng truy cập tuần tự và locality của mảng.

Nếu các tập có miền hữu hạn `U={0,...,M-1}` được biểu diễn bằng **bitset** với `w` bit mỗi từ máy, hợp và giao dùng phép bitwise OR/AND theo từng từ: thời gian `O(⌈M/w⌉)`, không phụ thuộc trực tiếp vào số phần tử thực sự có mặt. Đó là lý do bài toán có rất nhiều phép kết hợp tập trên một miền nhỏ thường cân nhắc bitset.

### 9.2. Không nhầm chi phí để dựng Set với chi phí sau khi đã có Set

Nếu dữ liệu ban đầu là một danh sách `n` phần tử, xây một Hash Set bằng cách thêm tuần tự thường mất `O(n)` **kỳ vọng**, rồi tra một khóa mới mất `O(1)` **kỳ vọng**. Với đúng **một** truy vấn, công dựng Set có thể vượt lợi ích.

Nếu có `q` truy vấn thành viên trên cùng một tập:

- Duyệt tuyến tính mỗi truy vấn có tổng chi phí xấu nhất `O(qn)`.
- Xây Hash Set một lần rồi tra `q` lần có tổng chi phí kỳ vọng `O(n+q)`, giả định hash và so sánh khóa không đắt.

Nhưng nếu dữ liệu liên tục đổi, cần tính thêm chi phí cập nhật, đồng bộ, duy trì bộ nhớ và nguy cơ va chạm hash. Chọn cấu trúc dựa trên **tải công việc tổng thể**, không chỉ một phép `contains`.

## 10. Ví dụ C++: hai hiện thực khác nhau của Set

C++ có `std::set<T>` thường được hiện thực bằng cây tìm kiếm cân bằng và `std::unordered_set<T>` dựa trên bảng băm. Hai cấu trúc đều bảo đảm **khóa là duy nhất**, nhưng khác thứ tự và độ phức tạp.

```cpp
#include <cassert>
#include <set>
#include <unordered_set>

int main() {
    std::set<int> ordered{5, 2, 5, 9, 2};
    std::unordered_set<int> hashed{5, 2, 5, 9, 2};

    assert(ordered.size() == 3);
    assert(hashed.size() == 3);
    assert(ordered.count(5) == 1);
    assert(hashed.count(7) == 0);

    auto [it, inserted] = hashed.insert(5);
    assert(!inserted); // 5 đã có, không thêm một bản sao.

    ordered.insert(3);
    assert(*ordered.begin() == 2); // set có thứ tự tăng mặc định.

    hashed.erase(9);
    assert(hashed.find(9) == hashed.end());
}
```

`std::set` có thể duyệt các khóa theo thứ tự, thường cho `O(log n)` với tìm/thêm/xóa. `std::unordered_set` có thời gian trung bình hằng số cho những thao tác này khi giả định băm phù hợp, nhưng không cam kết thứ tự. Trong `std::set`, việc không cho sửa trực tiếp khóa thông qua iterator cũng liên quan tới việc bảo vệ bất biến thứ tự của cây.

**Đừng nhầm tên `set` với một độ phức tạp cố định.** Python `set` và C++ `std::set` không được cài theo cùng chiến lược mặc định; phải xác định rõ loại container khi phân tích.

## 11. Ứng dụng thực tế của tính duy nhất

### 11.1. Khử trùng mã từ sự kiện

Nếu hệ thống nhận thông báo đăng ký có thể bị gửi lại, một Set mã đăng ký giúp kiểm tra mã đã được xử lý:

```python
processed: set[str] = set()
events = ["evt-1", "evt-2", "evt-1", "evt-3", "evt-2"]

new_events: list[str] = []
for event_id in events:
    if event_id not in processed:
        processed.add(event_id)
        new_events.append(event_id)

assert new_events == ["evt-1", "evt-2", "evt-3"]
```

**Giới hạn nghiệp vụ:** Set trong bộ nhớ chỉ ghi nhận những mã đã được xử lý **trong vòng đời của tiến trình và phạm vi đang lưu**. Một hệ thống phân tán cần chống xử lý lặp xuyên nhiều tiến trình hoặc sau khởi động lại phải có cơ chế lưu bền vững, đồng bộ hay giao dịch thích hợp; một `set` cục bộ không tự bảo đảm “xử lý đúng một lần”.

### 11.2. Tập đỉnh đã thăm trong đồ thị

Trong tìm kiếm đồ thị, `visited` là một Set để mỗi đỉnh chỉ được đưa vào danh sách chờ duyệt một lần:

```python
def reachable(graph: dict[str, list[str]], start: str) -> set[str]:
    visited = {start}
    pending = [start]  # Dùng list như stack LIFO.

    while pending:
        u = pending.pop()
        for v in graph.get(u, []):
            if v not in visited:
                visited.add(v)
                pending.append(v)

    return visited


graph = {
    "A": ["B", "C"],
    "B": ["C"],
    "C": ["A", "D"],
    "D": [],
}
assert reachable(graph, "A") == {"A", "B", "C", "D"}
```

Bất biến của `visited`: một đỉnh đã được thêm sẽ không bị thêm lần hai, nhờ vậy tránh bị mắc kẹt trong chu trình `A -> C -> A`. Với biểu diễn danh sách kề và tra cứu Set có chi phí hằng số kỳ vọng, thuật toán duyệt các đỉnh/cạnh có chi phí `O(V+E)` kỳ vọng trên phần đồ thị được thăm.

Nếu chương trình cần biết **số đường đi đến một đỉnh**, Set `visited` là không đủ; bài toán đếm đường đi cần thêm thuật toán và trạng thái khác. Tính không trùng là một đặc tính hữu ích, nhưng không giải quyết mọi yêu cầu đồ thị.

### 11.3. So sánh hai danh sách quyền

Giả sử nhóm A có các quyền `{"read","write","delete"}` và nhóm B có `{"read","export"}`. Các câu hỏi:

- Quyền **chung** là `A ∩ B`: `{"read"}`.
- Quyền **chỉ A có** là `A ∖ B`: `{"write","delete"}`.
- Quyền **hợp** là `A ∪ B`: `{"read","write","delete","export"}`.
- A có đủ quyền yêu cầu `required` hay không: `required ⊆ A`.

Set thích hợp khi mỗi quyền được định danh duy nhất và không cần ghi số lần cấp. Nếu quyền có ràng buộc theo thời gian, vai trò phân cấp hoặc chính sách từ chối, cần mô hình bổ sung chứ không chỉ có phép tập hợp.

## 12. Những lỗi phổ biến khi dùng Set

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xem Set như List có thể lưu nhiều bản sao | `size` và phép đếm bị hiểu sai | Chọn Multiset/Map đếm tần suất nếu cần số lần xuất hiện |
| Cho rằng Set luôn giữ thứ tự chèn | Đầu ra phụ thuộc triển khai | Dùng dãy kết quả song song nếu cần thứ tự đầu tiên |
| Dùng `{}` tạo set rỗng trong Python | Thực tế tạo dictionary | Dùng `set()` |
| So sánh hai đối tượng bằng địa chỉ khi nghiệp vụ cần so theo ID | Vẫn xuất hiện “trùng nghiệp vụ” | Định nghĩa khóa chuẩn hóa và quy tắc equality |
| Đổi trường tham gia hash/equality khi đối tượng đang ở Hash Set | Tra cứu/xóa có thể sai | Dùng khóa bất biến hoặc xóa rồi thêm lại |
| Nghĩ hai khóa có hash giống nhau phải là cùng phần tử | Đánh đồng va chạm với bằng nhau | Sau hash vẫn phải kiểm tra equality |
| Tuyên bố thao tác của mọi Set đều `O(1)` | Bỏ qua cách cài và trường hợp xấu | Phân biệt mảng, cây, hash và bitset |
| Tạo Set để phục vụ một lần tìm duy nhất trên dữ liệu nhỏ | Có thể tăng chi phí dựng và cấp phát | Cân nhắc duyệt trực tiếp nếu thích hợp |
| Đổi Set trong lúc đang lặp mà không theo API | Iterator có thể mất hiệu lực hoặc lỗi | Dùng kết quả mới hoặc phương thức xóa được hỗ trợ |
| Trộn các khóa sử dụng quy tắc chuẩn hóa khác nhau | Hợp/giao trả kết quả sai nghĩa nghiệp vụ | Chuẩn hóa trước khi đưa khóa vào Set |
| Dùng Set cục bộ làm chứng nhận xử lý đúng một lần phân tán | Không giữ trạng thái giữa tiến trình/khởi động lại | Kết hợp lưu bền vững và đồng bộ/giao dịch |
| Dùng Set khi cần gắn nhiều giá trị với một khóa | Mất thông tin liên kết | Dùng Map hoặc cấu trúc thích hợp |

### 12.1. Quy trình lựa chọn biểu diễn

1. **Xác định phần tử và bằng nhau:** “trùng” nghĩa là cùng ID, cùng nội dung hay cùng khóa chuẩn hóa?
2. **Xác định phép toán chính:** kiểm tra thành viên, cập nhật, hợp/giao, duyệt theo thứ tự hay truy vấn khoảng?
3. **Xác định kích thước:** số phần tử hiện diện `n` so với kích thước toàn miền `m` là bao nhiêu?
4. **Đánh giá chi phí:** có cần ưu tiên tra nhanh kỳ vọng, bảo đảm logarit trường hợp xấu hay lưu trữ liên tiếp ít overhead?
5. **Xem vòng đời khóa:** các thuộc tính làm khóa có thể đổi không, có dùng nhiều luồng hoặc lưu bền vững không?
6. **Kiểm tra đầu ra:** kết quả cần một tập, một dãy giữ thứ tự, hay bảng đếm?

## 13. Bài tập vận dụng

**Bài 1 — Tính duy nhất.** Chuyển danh sách `[4,2,4,2,5,4]` thành tập. Số phần tử của tập là bao nhiêu? Thêm `5` lần nữa có làm thay đổi số phần tử không?

**Bài 2 — Đặc tả phép thêm/xóa.** Cho `S={1,3,5}`. Hãy xác định `S'` và độ thay đổi kích thước sau các thao tác `add(3)`, `add(7)`, `discard(2)` và `discard(1)`, thực hiện tuần tự.

**Bài 3 — Hợp, giao, hiệu.** Với `A={1,2,3,5}` và `B={3,4,5,7}`, hãy tính `A∪B`, `A∩B`, `A∖B`, `B∖A` và `A△B`. Kiểm tra công thức kích thước hợp.

**Bài 4 — Chọn ADT.** Chọn List, Set, Multiset hoặc Map cho từng yêu cầu: (a) giữ lịch sử mã theo thứ tự nhận, kể cả mã lặp; (b) kiểm tra mã đã xuất hiện chưa; (c) đếm số lần xuất hiện mỗi mã; (d) tra điểm theo mã học viên.

**Bài 5 — Hiện thực bằng mảng.** Vì sao `add(x)` của `ListBackedSet` cần kiểm tra `contains(x)` trước khi thêm? Nếu bỏ kiểm tra ấy, bất biến nào bị phá? Chi phí trường hợp xấu là bao nhiêu?

**Bài 6 — Hash/equality.** Hai đối tượng có `id` bằng nhau và `hash` bằng nhau nhưng `name` khác nhau. Trong một Hash Set, chúng có được xem là một phần tử không? Cần biết thêm điều gì để trả lời?

**Bài 7 — Chi phí.** Có `n` khóa phân biệt và `q` truy vấn kiểm tra thành viên. So sánh chi phí tra tuyến tính trên mảng với việc dựng Hash Set rồi tra `q` lần. Điều kiện nào khiến cận `O(n+q)` chỉ là kỳ vọng?

**Bài 8 — Khử trùng giữ thứ tự.** Với dãy `["X","Y","X","Z","Y"]`, hãy viết logic trả `["X","Y","Z"]` mà không dựa vào thứ tự duyệt của Set.

**Bài 9 — Thuộc tính kiểm thử.** Đề xuất bốn bất biến/đẳng thức có thể dùng kiểm thử `add`, `discard`, `union`, `intersection` và `size`.

<details>
<summary>Gợi ý đáp án</summary>

1. Tập là `{2,4,5}`, số phần tử `3`; thêm `5` lần nữa không thay đổi tập hay `size`.
2. Bắt đầu `{1,3,5}`: `add(3)` không đổi, kích thước `3`; `add(7)` thành `{1,3,5,7}`, kích thước `4`; `discard(2)` không đổi; `discard(1)` thành `{3,5,7}`, kích thước `3`.
3. Hợp `{1,2,3,4,5,7}`; giao `{3,5}`; hiệu `A∖B={1,2}` và `B∖A={4,7}`; hiệu đối xứng `{1,2,4,7}`. `|A∪B|=4+4-2=6`.
4. (a) List; (b) Set; (c) Multiset hoặc Map từ mã tới số lần; (d) Map từ mã tới điểm.
5. Nếu thêm thẳng vào danh sách, có thể tồn tại hai vị trí có cùng giá trị, trái bất biến không trùng. `contains` phải duyệt `O(n)` phần tử trong trường hợp xấu; `add` do đó `O(n)`.
6. Chưa đủ thông tin: `hash` giống nhau **không chứng minh** hai đối tượng bằng nhau. Phải biết phép equality mà Set dùng; nếu chỉ so `id` thì trùng, nếu so cả `name` thì có thể là hai phần tử.
7. Duyệt mảng `q` lần là `O(qn)` trường hợp xấu; dựng Hash Set và tra là `O(n+q)` kỳ vọng khi hash phân bố phù hợp và tính hash/so sánh khóa có chi phí thích hợp. Va chạm, rehash và khóa có chi phí lớn làm thay đổi chi phí thực tế.
8. Duyệt dãy gốc, giữ `seen=set()` và `result=[]`; chỉ append vào `result` và add vào `seen` khi phần tử chưa thuộc `seen`. Kết quả theo thứ tự xuất hiện đầu tiên.
9. Ví dụ: thêm cùng `x` hai lần không đổi tập so với thêm một lần; `size(add(S,x))` tăng tối đa một; sau `discard(S,x)` thì `x` không thuộc tập; `A∪A=A`; `A∩A=A`; `|A∪B|=|A|+|B|-|A∩B|`.

</details>

## 14. Ghi nhớ

**Set là ADT của các phần tử phân biệt; thêm một phần tử đã có không tạo bản sao thứ hai.** Trạng thái logic của tập và các phép `contains`, `add`, `discard`, `union`, `intersection` hay `difference` được định nghĩa độc lập với việc lưu bằng mảng, hash table, cây hoặc bitset.

Để dùng Set đúng, hãy xác định **quy tắc bằng nhau**, **bất biến không trùng**, **kiểu đầu ra cần thiết** và **chi phí cài đặt**. Set rất phù hợp cho tra cứu thành viên, khử trùng và theo dõi đối tượng đã thăm; nhưng nếu cần **thứ tự, số lần lặp hoặc giá trị gắn với khóa**, hãy dùng List, Multiset hoặc Map tương ứng. Một thiết kế cấu trúc dữ liệu tốt luôn xuất phát từ hợp đồng bài toán rồi mới chọn biểu diễn và thuật toán.
