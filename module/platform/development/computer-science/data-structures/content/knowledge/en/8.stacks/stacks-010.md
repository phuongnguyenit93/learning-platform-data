# Lịch sử hoàn tác và giới hạn của mô hình một ngăn xếp

Trong trình soạn thảo, bạn gõ `A`, rồi `B`, sau đó bấm **Undo**: thao tác gần nhất bị hoàn tác trước. Đây chính là nguyên tắc **LIFO** (*Last In, First Out*) của **ngăn xếp — Stack**. Nhưng nếu bấm **Redo**, ứng dụng phải biết thao tác nào vừa được hoàn tác. Và nếu sau Undo bạn lại gõ một nội dung khác, chuyện gì xảy ra với nhánh lịch sử cũ?

Lịch sử hoàn tác là một ứng dụng tiêu biểu của Stack, đồng thời là ví dụ cho thấy **một cấu trúc dữ liệu có thể phù hợp với một phần yêu cầu nhưng chưa đủ cho toàn bộ nghiệp vụ**. Trong học phần cấu trúc dữ liệu, ta cần phân biệt *bất biến*, *cách biểu diễn*, *độ phức tạp thời gian* và *chi phí bộ nhớ* trước khi chọn một stack, hai stack, một danh sách có con trỏ lịch sử hay một cây phiên bản.

Sau bài học thuộc chương **Ngăn xếp**, bạn có thể:

- Giải thích vì sao Undo thường đi theo thứ tự LIFO, và phân biệt **trạng thái hiện tại** với **lịch sử thay đổi**.
- Xây dựng lịch sử Undo cơ bản bằng **một stack**, nêu chính xác khả năng và giới hạn của mô hình này.
- Cài đặt Undo/Redo tuyến tính bằng **hai stack**, duy trì các bất biến của chúng.
- Nhận biết lý do **Redo bị vô hiệu hóa** khi có thao tác chỉnh sửa mới sau Undo.
- So sánh **snapshot trạng thái** với **lệnh có thể đảo ngược**, tính thời gian và bộ nhớ thực tế.
- Phân tích các trường hợp một lịch sử tuyến tính chưa đủ: nhánh phiên bản, nhóm thao tác, cập nhật đồng thời, tác dụng phụ bên ngoài và giới hạn lưu trữ.

## 1. LIFO phù hợp với Undo như thế nào?

Giả sử bắt đầu từ trạng thái văn bản rỗng, rồi thực hiện ba chỉnh sửa liên tiếp:

```text
S0: ""           (ban đầu)
 |
 | gõ A
 v
S1: "A"
 |
 | gõ B
 v
S2: "AB"
 |
 | gõ C
 v
S3: "ABC"        (hiện tại)
```

Khi người dùng yêu cầu hoàn tác một bước, ứng dụng thường quay từ `S3` về `S2`; hoàn tác tiếp thì từ `S2` về `S1`. Nói cách khác, **thay đổi mới nhất phải được hoàn tác trước** để tránh làm mất ngữ cảnh của những thay đổi sau nó.

Stack hỗ trợ ba thao tác cơ bản:

| Thao tác | Ý nghĩa đối với lịch sử | Thời gian điển hình |
|---|---|---|
| `push(x)` | Lưu một bản ghi để có thể hoàn tác sau này. | O(1) khấu hao với mảng động, O(1) với danh sách liên kết có đầu. |
| `pop()` | Lấy bản ghi mới nhất và bỏ nó khỏi stack. | O(1) đối với thao tác cuối mảng trong mô hình thông thường. |
| `peek()` / `top()` | Đọc bản ghi mới nhất mà chưa bỏ. | O(1). |

**Bất biến LIFO:** mỗi lần lấy phần tử từ stack là lấy bản ghi vừa được thêm gần nhất trong số các bản ghi chưa lấy. Đây là bất biến của **trật tự lịch sử**, không tự động chứng minh rằng trạng thái ứng dụng đã được phục hồi đúng.

Một lịch sử Undo cần trả lời thêm câu hỏi: **stack đang lưu gì?** Có ít nhất hai lựa chọn phổ biến:

1. **Ảnh chụp trạng thái (*snapshot*)** trước khi sửa. Undo khôi phục ảnh chụp cũ.
2. **Bản ghi thao tác (*command/delta*)** và đủ thông tin để áp dụng thao tác ngược.

Hai lựa chọn có cùng trật tự LIFO nhưng khác chi phí và điều kiện đúng đắn. Ta bắt đầu bằng snapshot vì dễ quan sát.

## 2. Một stack có thể Undo, nhưng không tự giữ Redo

Một thiết kế tối giản lưu **trạng thái hiện tại** `current` và **stack các trạng thái cũ**:

```text
undo_stack (đỉnh ở bên phải)
+---------------------------+
| S0 | S1 | S2              |
+---------------------------+
               ^
              top

current = S3
```

Khi người dùng chỉnh sửa từ `S3` sang `S4`:

1. Đưa `S3` vào `undo_stack`.
2. Đặt `current = S4`.

Khi người dùng Undo:

1. Nếu stack rỗng, không còn gì để hoàn tác.
2. Lấy trạng thái trên đỉnh stack làm `current` mới.

```python
class UndoOnlyText:
    def __init__(self, initial: str = "") -> None:
        self.current = initial
        self._undo: list[str] = []

    def edit(self, new_text: str) -> None:
        self._undo.append(self.current)
        self.current = new_text

    def undo(self) -> bool:
        if not self._undo:
            return False
        self.current = self._undo.pop()
        return True


doc = UndoOnlyText()
doc.edit("A")
doc.edit("AB")
doc.edit("ABC")

assert doc.current == "ABC"
assert doc.undo() and doc.current == "AB"
assert doc.undo() and doc.current == "A"
assert doc.undo() and doc.current == ""
assert not doc.undo()
```

Trong ví dụ này, nội dung là `str` **bất biến** của Python: đưa tham chiếu chuỗi vào stack không làm snapshot bị sửa tại chỗ. Tuy nhiên, nếu trạng thái là một `list` hoặc `dict` mutable, chỉ ghi `_undo.append(current)` có thể giữ **cùng một đối tượng đang bị sửa**, khiến snapshot không còn là trạng thái cũ. Khi đó cần sao chép phù hợp, dùng cấu trúc bất biến hoặc ghi lại thao tác đảo ngược.

### Điểm giới hạn nằm ở thao tác pop

Sau khi Undo từ `S3` về `S2`, phần tử `S2` vừa được lấy ra khỏi stack; còn **`S3` là trạng thái vừa bị rời bỏ**. Trong mã một stack trên, `S3` không được chuyển tới nơi lưu nào khác. Vì vậy, mô hình **“chỉ có current và một stack chứa quá khứ, pop xong bỏ trạng thái vừa rời”** không có đủ thông tin để Redo một cách tổng quát.

Điều này **không** có nghĩa về mặt toán học không thể triển khai Redo chỉ với một cấu trúc lưu trữ. Ta có thể dùng mảng các phiên bản kèm **con trỏ vị trí hiện tại**, một log có khả năng phát lại hoặc một cấu trúc lịch sử khác. Giới hạn chính xác là: **mô hình một stack thuần LIFO, chỉ giữ các trạng thái trước đó và hủy thông tin sau khi pop, không tự bảo toàn tương lai để Redo**.

## 3. Hai stack: một bên quá khứ, một bên tương lai có thể làm lại

Giải pháp tuyến tính quen thuộc là:

- **`undo_stack`:** các trạng thái có thể khôi phục bằng Undo.
- **`redo_stack`:** các trạng thái có thể khôi phục bằng Redo.
- **`current`:** trạng thái đang được hiển thị.

Khi Undo, đẩy `current` vào `redo_stack` **trước khi** lấy trạng thái từ `undo_stack`. Khi Redo, làm điều ngược lại. Mỗi stack có đỉnh là **bước gần nhất có thể thực hiện theo hướng tương ứng**.

```text
Trước Undo:
undo_stack = [S0, S1]    current = S2    redo_stack = []

Sau Undo:
undo_stack = [S0]        current = S1    redo_stack = [S2]

Sau Redo:
undo_stack = [S0, S1]    current = S2    redo_stack = []
```

### Bảng chuyển trạng thái

| Sự kiện | Undo stack | Current | Redo stack |
|---|---|---|---|
| Bắt đầu | `[]` | `S0` | `[]` |
| Chỉnh sửa thành S1 | `[S0]` | `S1` | `[]` |
| Chỉnh sửa thành S2 | `[S0, S1]` | `S2` | `[]` |
| Undo | `[S0]` | `S1` | `[S2]` |
| Redo | `[S0, S1]` | `S2` | `[]` |
| Undo lần nữa | `[S0]` | `S1` | `[S2]` |
| Chỉnh sửa thành S3 | `[S0, S1]` | `S3` | **`[]`** |

Trong bảng, **đỉnh stack nằm bên phải**. Dòng cuối quan trọng nhất: sau khi quay về S1, người dùng tạo một chỉnh sửa **mới** thành S3. Nhánh cũ đi tới S2 không còn là con đường Redo mặc định trong lịch sử tuyến tính, nên phải **xóa redo_stack**.

```mermaid
flowchart LR
    S0["S0"] -->|"edit 1"| S1["S1"]
    S1 -->|"edit 2"| S2["S2"]
    S1 -. "edit mới sau Undo" .-> S3["S3"]
```

Trong mô hình hai stack tuyến tính, đường S1 → S2 bị loại khỏi lịch sử redo sau khi chuyển sang S3. Nếu ứng dụng cần **giữ cả S2 và S3 để chọn nhánh**, phải dùng mô hình lịch sử phân nhánh khác, sẽ được phân tích ở mục 6.

## 4. Cài đặt Undo/Redo tuyến tính bằng Python

Ta dùng trạng thái văn bản là `str` bất biến để phép giữ tham chiếu tới snapshot là an toàn. Mã cố tình phân biệt **sửa mới** (`edit`), **Undo** và **Redo**, đồng thời từ chối Undo/Redo khi không còn mục lịch sử.

```python
class UndoRedoText:
    def __init__(self, initial: str = "") -> None:
        self._text = initial
        self._undo: list[str] = []
        self._redo: list[str] = []

    @property
    def text(self) -> str:
        return self._text

    def edit(self, new_text: str) -> bool:
        if new_text == self._text:
            return False  # Không tạo mục lịch sử cho lần sửa không đổi nội dung.

        self._undo.append(self._text)
        self._text = new_text
        self._redo.clear()  # Thao tác mới tạo một nhánh tuyến tính mới.
        return True

    def undo(self) -> bool:
        if not self._undo:
            return False

        self._redo.append(self._text)
        self._text = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False

        self._undo.append(self._text)
        self._text = self._redo.pop()
        return True


doc = UndoRedoText()
assert doc.edit("A")
assert doc.edit("AB")
assert doc.text == "AB"

assert doc.undo()
assert doc.text == "A"

assert doc.redo()
assert doc.text == "AB"

assert doc.undo()
assert doc.text == "A"

assert doc.edit("AX")
assert doc.text == "AX"
assert not doc.redo()      # Nhánh đi tới "AB" đã bị xóa.
assert not doc.edit("AX")  # No-op: không thêm lịch sử.
```

### Bất biến cần giữ

1. **Thứ tự thời gian:** đỉnh `_undo` là trạng thái gần nhất có thể quay lại; đỉnh `_redo` là trạng thái gần nhất có thể làm lại.
2. **Không mất current:** trước Undo phải ghi current vào redo; trước Redo phải ghi current vào undo.
3. **Chỉnh sửa mới làm mất Redo tuyến tính:** sau một `edit` có thay đổi thật, `_redo` phải rỗng.
4. **No-op không tạo bước Undo thừa:** nếu nghiệp vụ quy định không lưu thay đổi vô hiệu, phải nhận biết nó trước khi đẩy history.
5. **Không sửa snapshot cũ:** hoặc sử dụng trạng thái bất biến, hoặc sao chép/ghi delta để tránh aliasing với dữ liệu mutable.
6. **Trạng thái nhất quán:** việc sửa và ghi lịch sử phải được phối hợp; không để stack đã cập nhật mà tài liệu chưa được cập nhật khi xảy ra lỗi giữa chừng.

### Thời gian thực tế có phải mọi thao tác đều O(1)?

Nếu chỉ tính **push/pop tham chiếu** trên hai Python list, đó là O(1) khấu hao theo mô hình mảng động. Tuy nhiên, **đó chưa phải tổng chi phí của một lần chỉnh sửa tài liệu**:

- So sánh `new_text == _text` có thể duyệt tới **O(L)** ký tự, với `L` là độ dài văn bản.
- Tạo chuỗi văn bản mới ở nơi gọi `edit` có thể cần **O(L)** thời gian và bộ nhớ vì `str` bất biến.
- `_redo.clear()` có thể phải giải phóng/giảm tham chiếu cho **r** mục redo; do đó thao tác này có thể tốn **O(r)**, không thể nói toàn bộ `edit` luôn O(1) trong mọi tình huống.
- Giữ các snapshot chuỗi cũ làm tăng bộ nhớ theo tổng độ dài các phiên bản còn được giữ.

**Kết luận chính xác:** **thao tác stack** O(1) khấu hao không tự bảo đảm **cả tính năng Undo/Redo** có chi phí O(1). Phải tính thêm chi phí tạo, áp dụng, khôi phục và dọn lịch sử của **dữ liệu nghiệp vụ**.

## 5. Lưu toàn bộ trạng thái hay lưu lệnh đảo ngược?

Có hai mô hình lịch sử lớn thường gặp.

### 5.1. Snapshot: dễ hiểu, nhưng có thể tốn bộ nhớ

Mỗi lần sửa, lưu một ảnh chụp trạng thái cũ. Undo đặt lại trạng thái từ snapshot:

```text
undo_stack = [snapshot S0, snapshot S1, snapshot S2]
current = S3
```

**Ưu điểm:** dễ hiểu, không phải viết hàm đảo ngược riêng cho mọi thao tác. Thích hợp với tài liệu nhỏ, trạng thái bất biến, hoặc ứng dụng có cơ chế chia sẻ cấu trúc.

**Nhược điểm:** nếu mỗi snapshot phải sao chép một đối tượng gồm `L` phần tử, một lần lưu có thể tốn **Θ(L) thời gian và Θ(L) bộ nhớ**. Nếu lưu `m` trạng thái độc lập đều có kích thước Θ(L), tổng bộ nhớ lưu lịch sử có thể là **Θ(mL)**.

Nếu dùng **mảng hoặc dictionary mutable**, sao chép nông chưa chắc đủ:

```python
state = {"items": [{"name": "A", "done": False}]}
wrong_snapshot = state.copy()

state["items"][0]["done"] = True
assert wrong_snapshot["items"][0]["done"] is True  # Snapshot đã bị ảnh hưởng.

from copy import deepcopy

state = {"items": [{"name": "A", "done": False}]}
safe_snapshot = deepcopy(state)

state["items"][0]["done"] = True
assert safe_snapshot["items"][0]["done"] is False
```

Cũng không nên khẳng định `deepcopy` luôn phù hợp cho tài nguyên ngoài bộ nhớ, callback, socket hay đối tượng có quy tắc sao chép riêng. Nếu trạng thái gồm **cấu trúc bất biến có chia sẻ nút** (*structural sharing*), các phiên bản có thể tái sử dụng phần dữ liệu không đổi để giảm chi phí; mức tiết kiệm phụ thuộc cấu trúc và số nút thay đổi.

### 5.2. Command/delta: lưu điều đã thay đổi

Thay vì snapshot toàn bộ, một bản ghi Undo có thể ghi:

- Loại thao tác: chèn, xóa, thay thế, di chuyển, đổi thuộc tính...
- Vị trí hoặc định danh đối tượng chịu tác động.
- Giá trị **trước** và **sau**, hoặc thông tin đủ để dựng lại trạng thái trước.

Ví dụ thao tác thay đoạn văn bản:

```text
Trước:  "con mèo"
Lệnh:   thay "mèo" tại vị trí 4 bằng "chó"
Sau:    "con chó"

Undo:   thay "chó" tại vị trí 4 bằng "mèo"
Redo:   thay "mèo" tại vị trí 4 bằng "chó"
```

Một bản ghi ngắn có thể dùng ít bộ nhớ hơn snapshot tài liệu dài. Nhưng lệnh **phải có thông tin đảo ngược đầy đủ**: chỉ lưu “xóa từ vị trí 4 đến 7” mà không lưu nội dung đã xóa thì không thể phục hồi chính xác đoạn cũ khi Undo.

## 6. Ví dụ Python: lịch sử các lệnh thay thế có thể đảo ngược

Bản cài đặt sau minh họa hai stack lưu **lệnh**, thay vì lưu mọi snapshot. Mỗi lệnh biết áp dụng tiến (`forward`) và hoàn tác (`backward`). Ta kiểm tra **điều kiện trước** để tránh âm thầm ghi đè dữ liệu không còn đúng ngữ cảnh.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ReplaceEdit:
    pos: int
    before: str
    after: str

    def _replace(self, text: str, old: str, new: str) -> str:
        end = self.pos + len(old)
        if (
            self.pos < 0
            or self.pos > len(text)
            or text[self.pos:end] != old
        ):
            raise ValueError("Văn bản không khớp điều kiện của lệnh")
        return text[:self.pos] + new + text[end:]

    def forward(self, text: str) -> str:
        return self._replace(text, self.before, self.after)

    def backward(self, text: str) -> str:
        return self._replace(text, self.after, self.before)


class CommandHistory:
    def __init__(self, initial: str = "") -> None:
        self._text = initial
        self._undo: list[ReplaceEdit] = []
        self._redo: list[ReplaceEdit] = []

    @property
    def text(self) -> str:
        return self._text

    def execute(self, edit: ReplaceEdit) -> None:
        updated = edit.forward(self._text)  # Kiểm tra trước khi sửa history.
        self._undo.append(edit)
        self._text = updated
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        edit = self._undo[-1]
        updated = edit.backward(self._text)
        self._undo.pop()
        self._text = updated
        self._redo.append(edit)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        edit = self._redo[-1]
        updated = edit.forward(self._text)
        self._redo.pop()
        self._text = updated
        self._undo.append(edit)
        return True


history = CommandHistory("cat")
history.execute(ReplaceEdit(3, "", "s"))       # cat -> cats
history.execute(ReplaceEdit(0, "cat", "dog"))  # cats -> dogs

assert history.text == "dogs"
assert history.undo() and history.text == "cats"
assert history.redo() and history.text == "dogs"

assert history.undo() and history.text == "cats"
history.execute(ReplaceEdit(0, "cat", "rat"))
assert history.text == "rats"
assert not history.redo()
```

**Bất biến của lệnh:** Undo phải khôi phục chính xác hiệu ứng mà Redo đã áp dụng; Redo phải tái tạo đúng kết quả với **trạng thái mà lệnh kỳ vọng**. Vì vậy, ví dụ kiểm tra chuỗi cũ ở vị trí đã lưu trước khi sửa. Nếu một thành phần khác sửa văn bản mà không đi qua `CommandHistory`, bản ghi vị trí có thể không còn đúng; hệ thống phải cấm sửa ngoài lịch sử, ánh xạ lại vị trí hoặc thiết kế cơ chế đồng bộ.

### Chi phí command không tự là O(1)

- `push/pop` bản ghi: O(1) khấu hao theo mô hình mảng động.
- Lưu mỗi lệnh: O(`|before|+|after|`) dung lượng nội dung lệnh, thay vì sao chép toàn bộ văn bản; metadata có chi phí hằng.
- `_replace` trên Python `str` phải tạo chuỗi mới bằng nối các lát cắt: **O(L + |new|)** thời gian và bộ nhớ kết quả trong trường hợp thông thường, với `L` là độ dài chuỗi đang sửa.
- Nếu thay cấu trúc lưu văn bản bằng *gap buffer*, *rope* hoặc *piece table*, chi phí thực hiện lệnh có thể khác; vẫn cần xét việc tìm vị trí, cập nhật cân bằng hoặc di chuyển vùng đệm.

Vì vậy, **command history có thể tiết kiệm chi phí lưu lịch sử**, nhưng không thể tự biến mọi sửa đổi trên chuỗi bất biến thành O(1).

## 7. Giới hạn lớn của hai stack: lịch sử chỉ tuyến tính

Giả sử người dùng tạo:

```text
S0 -> S1 -> S2 -> S3
            ^
            current sau khi Undo một lần
```

Nếu tại `S2` người dùng sửa thành `S4`, lịch sử không còn là một đường duy nhất:

```text
            S3
           /
S0 -> S1 -> S2
           \
            S4 (trạng thái mới)
```

**Hai stack tuyến tính** thường chọn một quy tắc đơn giản: làm mất các trạng thái trong redo khi có chỉnh sửa mới. Đây là lựa chọn hợp lý của nhiều trình soạn thảo, nhưng **không phải yêu cầu bắt buộc của khái niệm Undo**.

Nếu muốn giữ nhiều nhánh và cho người dùng quay lại `S3` hoặc `S4`, cần biểu diễn như:

- **Cây lịch sử**: mỗi phiên bản trỏ đến phiên bản cha và có thể có nhiều phiên bản con.
- **Đồ thị phiên bản/DAG** khi có thêm quan hệ hợp nhất (*merge*) hoặc chia sẻ lịch sử theo thiết kế.
- **Cấu trúc dữ liệu bền vững (*persistent*)**: nhiều phiên bản bất biến cùng chia sẻ những nút chưa thay đổi.
- **Nhật ký sự kiện** hoặc hệ thống phiên bản với snapshot định kỳ và khả năng phát lại các lệnh, nếu nghiệp vụ cần.

### Một mảng lịch sử và con trỏ cũng làm được Undo/Redo tuyến tính

Thay vì hai stack, ta có thể dùng:

```text
states = [S0, S1, S2, S3]
                   ^
                 cursor=2
```

Undo làm `cursor -= 1`; Redo làm `cursor += 1` nếu còn trạng thái. Khi sửa mới tại `cursor=2`, phải loại bỏ các trạng thái sau con trỏ trước khi thêm phiên bản mới, nếu vẫn muốn lịch sử tuyến tính.

Mô hình này dùng **một mảng và con trỏ**, không phải một stack thuần LIFO. Việc có hai stack hay mảng+cursor là **chi tiết cài đặt**; giới hạn quan trọng của cả hai khi giữ một đường duy nhất là **không lưu được nhiều nhánh độc lập** mà không thêm cấu trúc hoặc quy tắc mới.

## 8. Độ hạt của Undo: một phím, một từ hay một giao dịch?

Một lần **`push`** không nhất thiết tương ứng một lần nhấn phím. Người dùng thường kỳ vọng **Ctrl+Z hoàn tác một hành động có ý nghĩa**:

- Gõ một từ liên tục có thể được gộp thành một bước.
- Dán một đoạn lớn thường nên được hoàn tác bằng một bước.
- Kéo một hình qua 100 tọa độ trong lúc giữ chuột có thể được gom thành một thao tác “di chuyển hình”.
- Chỉnh sửa nhiều dòng qua một lệnh “replace all” có thể phải khôi phục như **một giao dịch**.

Cơ chế gom lệnh (*coalescing/grouping*) cần quy định **ranh giới của một bước Undo**. Có thể dựa vào loại sự kiện, vị trí con trỏ, ngắt giữa các thao tác, thời gian hoặc lệnh do ứng dụng phát sinh. Nếu gom quá nhiều, Undo gây bất ngờ; nếu gom quá ít, người dùng phải bấm nhiều lần.

### Thao tác gộp phải đảo ngược đúng thứ tự

Giả sử một lệnh tổng hợp gồm ba thao tác con `A`, `B`, `C` thực hiện theo thứ tự đó. Khi Undo, phải hoàn tác theo thứ tự:

```text
Thực hiện: A -> B -> C
Hoàn tác:  undo(C) -> undo(B) -> undo(A)
```

Đây lại là LIFO, nhưng **ở bên trong một nhóm thao tác**, không chỉ trong lịch sử các nhóm.

Khi một thao tác con thất bại, cần quyết định rõ **rollback** các thao tác đã thành công hay ghi nhận trạng thái một phần. Nếu nghiệp vụ yêu cầu nguyên tử, hãy thiết kế giao dịch/khả năng đảo ngược trước khi coi nhóm lệnh là một mục hoàn tác.

## 9. Giới hạn bộ nhớ và vòng đời lịch sử

Nếu ứng dụng giữ lịch sử vô hạn, bộ nhớ có thể tăng mãi. Chi phí không chỉ là số phần tử của hai stack, mà là **dữ liệu mà từng bản ghi giữ lại**.

| Biểu diễn lịch sử | Bộ nhớ lưu một bước | Khi nào phù hợp? |
|---|---|---|
| Snapshot sâu toàn trạng thái kích thước `L` | Thường Θ(L) | Trạng thái nhỏ, dễ sao chép, cần khôi phục độc lập. |
| Tham chiếu snapshot bất biến | O(1) cho tham chiếu, nhưng phiên bản được giữ lại vẫn chiếm bộ nhớ | Trạng thái bất biến; có thể chia sẻ vùng nhớ hoặc lưu từng phiên bản riêng. |
| Lệnh chèn/xóa/thay thế | Theo kích thước delta và metadata, có thể nhỏ hơn L nhiều | Tập thao tác có ngữ nghĩa đảo ngược rõ ràng. |
| Cấu trúc bất biến chia sẻ nhánh | Theo số nút mới/cập nhật, tùy biểu diễn | Cần nhiều phiên bản và muốn tránh sao chép toàn bộ. |
| Log + snapshot định kỳ | Tổng log, snapshot và chi phí phát lại | Muốn cân bằng thời gian khôi phục với mức lưu trữ. |

Ví dụ: gõ thêm 1 ký tự vào cuối chuỗi `n` lần, mỗi lần tạo và giữ một snapshot chuỗi mới có độ dài lần lượt 1, 2, ..., n. Nếu các snapshot độc lập, tổng số ký tự được giữ là:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2).
\]

Đối với lịch sử chỉ lưu **delta một ký tự** cho mỗi lần gõ, tổng nội dung delta có thể chỉ Θ(n), chưa tính metadata. Tuy nhiên, nếu bản thân văn bản dùng `str` bất biến và mỗi lần nối tạo chuỗi mới, **chi phí tạo trạng thái** vẫn có thể tăng theo độ dài; tiết kiệm bộ nhớ log không đồng nghĩa mọi hoạt động đều O(1).

### Giới hạn lịch sử theo số bước hoặc dung lượng

Một ứng dụng có thể:

1. Chỉ giữ tối đa `M` bước Undo gần nhất.
2. Giới hạn tổng byte của snapshot/delta, bỏ dần mục cũ để giữ trong ngân sách.
3. Gom thao tác nhỏ để giảm số mục.
4. Lưu snapshot định kỳ và chỉ giữ delta giữa các mốc.
5. Chuyển dữ liệu lịch sử cũ ra đĩa nếu cần lâu dài.

Nếu dùng Python `list.pop(0)` để loại mục **cũ nhất**, thao tác phải dịch các phần tử còn lại, nên tốn O(M) cho danh sách `M` mục. `collections.deque` phù hợp hơn khi cần loại phía trái trong O(1); với `deque(maxlen=M)`, thêm vào khi đầy tự loại mục cũ nhất.

Mất mục cũ nhất đồng nghĩa **giới hạn tầm Undo**: sau khi đã quay lại trạng thái cũ nhất còn giữ, không thể Undo thêm nếu không còn thông tin. Hệ thống nên phản ánh giới hạn này rõ ràng trên giao diện.

## 10. Không phải hành động nào cũng đảo ngược được hoàn toàn

Một số thay đổi ở ngoài trạng thái trong RAM:

- Gửi email, đăng bài, gửi thông báo.
- Thanh toán hoặc thao tác với hệ thống bên thứ ba.
- Ghi dữ liệu đã được hệ thống khác đọc và sử dụng.
- Thay đổi thiết bị, file hoặc tài nguyên không được snapshot.

**Đảo ngược trạng thái ứng dụng** không tự đảo ngược **tác dụng phụ bên ngoài**. Chẳng hạn, nếu Undo một thao tác “gửi email” bằng cách xóa mục “đã gửi” khỏi màn hình, email không biến mất khỏi hộp thư người nhận.

Với nghiệp vụ có tác dụng phụ, nhiều hệ thống cần một **thao tác bù trừ** (*compensating action*) như “hủy đơn hàng nếu còn cho phép”, “hoàn tiền” hoặc “gửi thông báo sửa đổi”. Hành động bù trừ có thể thất bại, có điều kiện, bị trễ hoặc không trả hệ thống về chính xác trạng thái cũ. Do đó, không nên mô tả mọi tác vụ là một cặp `do()/undo()` đảo ngược hoàn hảo.

**Quy tắc thiết kế:** phân biệt **khôi phục biểu diễn nội bộ**, **đảo ngược lệnh cục bộ** và **bù trừ nghiệp vụ**. Nếu hệ thống yêu cầu kiểm toán, không nên xóa dấu vết hành động đã thực hiện chỉ vì người dùng Undo.

### Nhiều người cùng sửa một tài liệu

Nếu người A chỉnh sửa, sau đó người B chỉnh sửa dựa trên kết quả của A, thao tác Undo của A có thể không còn áp dụng đúng ở cùng vị trí cũ. Trong tài liệu cộng tác, cách triển khai cần xét **xung đột, ánh xạ lại vị trí, thứ tự biến đổi**, hoặc các mô hình cộng tác như operational transformation / CRDT tùy ứng dụng.

Hai stack cục bộ không tự giải quyết việc **ai được Undo thay đổi của ai**, hay cách bảo toàn sửa đổi của người khác. Đây là giới hạn về mô hình **thứ tự sự kiện và quyền sở hữu**, không phải một lỗi nhỏ của `push` hoặc `pop`.

## 11. Bảng độ phức tạp và lựa chọn cấu trúc

Đặt `m` là số mục history, `L` là kích thước trạng thái hiện tại, `r` là số mục trên redo stack, và `d` là kích thước dữ liệu trong một delta. Các bậc sau chỉ mang ý nghĩa khi nêu rõ mô hình dữ liệu và thao tác.

| Thao tác / thiết kế | Chi phí phần quản lý history | Chi phí ngoài stack cần cộng |
|---|---|---|
| Undo bằng một stack snapshot | O(1) cho `pop` tham chiếu | Khôi phục snapshot có thể O(1) bằng đổi tham chiếu bất biến, hoặc O(L) nếu cần copy dữ liệu. |
| Undo bằng hai stack | O(1) khấu hao cho push/pop | Phục hồi dữ liệu hoặc áp dụng lệnh đảo ngược có chi phí riêng. |
| Redo bằng hai stack | O(1) khấu hao cho push/pop | Phát lại lệnh hoặc dựng lại trạng thái có chi phí riêng. |
| Edit mới sau Undo | O(1) cho push, nhưng `clear` redo có thể O(r) | Tạo trạng thái mới, kiểm tra no-op và lưu snapshot/delta. |
| Lưu snapshot sâu | Một lần đẩy tham chiếu O(1) | Tạo snapshot thường Θ(L) thời gian và bộ nhớ. |
| Lưu lệnh delta | O(1) cho đẩy bản ghi | Lưu payload Θ(d); thực hiện/đảo ngược tùy cấu trúc dữ liệu. |
| Tìm một mục history không nằm trên đỉnh | Không được stack thuần hỗ trợ truy cập trực tiếp | Có thể phải duyệt O(m) hoặc dùng cấu trúc có chỉ mục. |
| Xóa mục cũ nhất khỏi `list` | O(m) do dời phần tử | Dùng deque nếu thường xuyên loại phía đầu. |
| Giữ các nhánh phiên bản | Ngoài mô hình hai stack tuyến tính | Cần cây/DAG, định danh phiên bản và chính sách quản lý bộ nhớ. |

### Chọn mô hình theo yêu cầu

| Yêu cầu | Mô hình đáng cân nhắc |
|---|---|
| Chỉ cần Undo gần nhất, trạng thái nhỏ | Một stack snapshot, hoặc log lệnh đảo ngược. |
| Cần Undo và Redo theo một đường lịch sử | Hai stack hoặc mảng phiên bản kèm cursor. |
| Người dùng muốn quay lại nhiều nhánh lịch sử | Cây/đồ thị phiên bản; có thể kết hợp cấu trúc dữ liệu bền vững. |
| Văn bản lớn, chỉnh sửa nhỏ thường xuyên | Command/delta kết hợp buffer văn bản thích hợp; tránh snapshot toàn bộ mỗi lần. |
| Lịch sử có giới hạn bộ nhớ | Deque giới hạn bước, ngân sách theo byte hoặc log/snapshot theo mốc. |
| Tác dụng phụ bên ngoài, cần kiểm toán | Command log, hành động bù trừ, quy tắc nghiệp vụ và ghi nhận bất biến sự kiện. |
| Chỉnh sửa đồng thời bởi nhiều người | Mô hình cộng tác và xử lý xung đột, không chỉ LIFO cục bộ. |

**Điểm mấu chốt:** Stack giải quyết **thứ tự lấy bản ghi** rất tốt. Nó không quyết định bản ghi chứa gì, lệnh có đảo ngược được không, phiên bản nào hợp lệ, chi phí lưu trữ bao nhiêu, hay điều gì xảy ra khi lịch sử phân nhánh.

## 12. Những lỗi triển khai thường gặp

1. **Mất Redo:** chỉ pop snapshot cũ mà không lưu trạng thái vừa rời.
2. **Redo sai sau một edit mới:** quên xóa redo stack nên phát lại một trạng thái không còn nằm trên nhánh hiện tại.
3. **Aliasing với đối tượng mutable:** lưu tham chiếu vào cùng list/dict đang sửa rồi tưởng đó là snapshot độc lập.
4. **Thiếu dữ liệu cho lệnh đảo ngược:** xóa nội dung nhưng không lưu nội dung đã xóa.
5. **Không kiểm tra tiền điều kiện:** lệnh Undo/Redo ghi đè lên trạng thái đã khác ngữ cảnh, nhất là khi có sửa ngoài history.
6. **Đánh đồng O(1) push/pop với O(1) toàn tính năng:** bỏ qua chi phí sao chép, dựng lại tài liệu và dọn redo.
7. **Quên trường hợp history rỗng:** gọi pop trên stack rỗng và gây lỗi không được xử lý.
8. **Tạo mục thừa cho no-op:** một lần bấm Undo không làm thay đổi gì, gây cảm giác hỏng.
9. **Gom thao tác sai:** gõ liên tục bị chia thành quá nhiều bước, hoặc gộp nhiều thao tác độc lập thành một lần Undo khó dự đoán.
10. **Bỏ qua giới hạn bộ nhớ:** giữ vô hạn snapshot lớn khiến ứng dụng tăng RAM liên tục.
11. **Dùng một stack cho yêu cầu phân nhánh:** không có cách chọn lại phiên bản đã bị hủy khỏi redo tuyến tính.
12. **Coi tác dụng phụ đã xảy ra có thể đảo ngược hoàn toàn:** hoàn tác UI không thể thu hồi email hoặc giao dịch từ hệ thống bên ngoài.
13. **Để thao tác hỏng làm sai lịch sử:** chuyển bản ghi giữa các stack trước khi xác nhận việc phục hồi trạng thái có thể thực hiện được.
14. **Không đồng bộ sửa đổi:** hai luồng cùng sửa state/history tạo bất biến sai hoặc bỏ sót thay đổi.

## 13. Tự kiểm tra

**Câu 1.** Có chuỗi trạng thái `S0 → S1 → S2 → S3`. Nếu current là S3 và undo stack lưu `[S0,S1,S2]` (đỉnh bên phải), sau hai lần Undo hợp lệ thì current và undo stack là gì? Nếu chỉ dùng mô hình một stack như mục 2, thông tin nào đã không được lưu cho Redo?

**Câu 2.** Với hai stack, bắt đầu từ S0, lần lượt `edit(S1)`, `edit(S2)`, `undo()`, `edit(S3)`. Hãy cho biết current, undo và redo sau từng bước. Vì sao Redo không thể trở về S2 theo chính sách tuyến tính?

**Câu 3.** Tại sao `history.append(state)` chưa đủ để tạo một snapshot an toàn nếu `state` là dictionary chứa các danh sách con mutable? Đề xuất hai hướng giải quyết.

**Câu 4.** Một biên tập viên lưu snapshot đầy đủ sau mỗi ký tự được thêm vào. Sau `n` lần thêm, độ dài văn bản tăng từ 1 đến n. Tổng số ký tự cần lưu trong các snapshot độc lập là bậc bao nhiêu? Nếu lưu một delta một ký tự cho mỗi lần thì bộ nhớ payload của history là bậc nào?

**Câu 5.** Đỉnh Undo stack là một lệnh “xóa 5 ký tự tại vị trí 10”, nhưng bản ghi không lưu những ký tự đã bị xóa. Vì sao lệnh này có thể không có phép Undo chính xác?

**Câu 6.** Một người dùng Undo từ S3 về S2 rồi tạo S4; họ muốn sau này vẫn chọn được cả S3 và S4. Cấu trúc hai stack tuyến tính có đáp ứng trực tiếp không? Cần loại biểu diễn lịch sử nào?

**Câu 7.** `list.pop(0)` trên Python được dùng để xóa bản ghi cũ nhất khi history đầy. Với `m` bản ghi, thao tác này có độ phức tạp gì và nên dùng cấu trúc nào khi thường xuyên loại đầu?

**Câu 8.** Một lệnh nghiệp vụ “đặt hàng” đã được gửi và xử lý ở dịch vụ bên ngoài. Vì sao một thao tác Undo thay đổi UI chưa đủ để coi việc đặt hàng chưa từng xảy ra?

**Câu 9.** Một command gồm ba hành động A, B, C thực hiện theo thứ tự đó. Khi Undo toàn bộ command, các hành động con cần được hoàn tác theo thứ tự nào, và điều gì xảy ra nếu một bước đảo ngược thất bại?

### Gợi ý đáp án

1. Sau hai Undo: **current = S1**, `undo_stack = [S0]`. Với mô hình chỉ pop và bỏ, trạng thái vừa rời `S3` và `S2` không được chuyển vào redo stack hay một kho tương đương, nên không có đường Redo đầy đủ.
2. Bắt đầu: S0, `undo=[]`, `redo=[]`. Sau edit S1: S1, `undo=[S0]`. Sau edit S2: S2, `undo=[S0,S1]`. Sau Undo: S1, `undo=[S0]`, `redo=[S2]`. Sau edit S3: S3, `undo=[S0,S1]`, `redo=[]`. Theo chính sách tuyến tính, edit mới xóa nhánh redo cũ.
3. Dictionary và các danh sách con còn được cùng tham chiếu nên thay đổi có thể lan vào snapshot. Có thể **deep copy đủ sâu** theo hợp đồng kiểu dữ liệu, hoặc sử dụng **cấu trúc bất biến/command delta** và kiểm soát các thay đổi.
4. Tổng độ dài là `1+2+...+n = Θ(n²)`. Payload một delta một ký tự cho mỗi bước là **Θ(n)**, chưa tính metadata và cách biểu diễn văn bản.
5. Để Undo một lần xóa, phải biết **chính xác nội dung đã bị xóa** (và vị trí/điều kiện hợp lệ) để chèn lại. Chỉ có chiều dài và vị trí không khôi phục được các ký tự cũ.
6. **Không** theo mô hình hai stack tuyến tính xóa redo khi có edit mới. Cần **cây/đồ thị phiên bản** hoặc một lịch sử khác có thể lưu và chọn nhiều nhánh.
7. `list.pop(0)` tốn **O(m)** vì phải dịch các mục còn lại. Dùng `collections.deque` với thao tác `popleft`, hoặc cơ chế giới hạn bước thích hợp.
8. Đơn hàng đã được hệ thống bên ngoài xử lý; đổi màn hình không hủy hiệu ứng. Phải xem có hành động hủy/bù trừ hợp lệ, trạng thái đã xử lý và yêu cầu kiểm toán hay không.
9. Undo theo thứ tự **C, B, A**. Nếu một bước đảo ngược thất bại, hệ thống phải có chính sách rollback, báo lỗi và bảo toàn tính nhất quán của trạng thái/history, thay vì giả định mọi lệnh đều đảo ngược được.

## Ghi nhớ

**Stack** phù hợp tự nhiên với Undo vì thay đổi mới nhất được hoàn tác trước (**LIFO**). Với mô hình đơn giản, **một stack chứa quá khứ** đủ để Undo nhưng **không tự giữ các trạng thái vừa rời để Redo**. **Hai stack** hoặc **mảng phiên bản kèm con trỏ** giải quyết Undo/Redo theo **một đường lịch sử**; khi xuất hiện chỉnh sửa mới sau Undo, chính sách tuyến tính thường xóa redo cũ.

Giới hạn không nằm riêng ở `push`/`pop`: lịch sử còn phải quản lý **snapshot hoặc delta, tính đảo ngược, độ hạt hành động, bộ nhớ, nhánh phiên bản và tác dụng phụ**. Khi chọn cấu trúc dữ liệu cho Undo, luôn tính **chi phí thực thi/khôi phục trạng thái** và xác định **bất biến nghiệp vụ**, không chỉ độ phức tạp của thao tác stack.
