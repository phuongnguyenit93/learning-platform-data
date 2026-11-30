# Sao chép nông, sao chép sâu và tác động đến dữ liệu dùng chung

Bạn có một danh sách đơn hàng, rồi tạo một “bản sao” để thử chỉnh sửa trước khi lưu. Bạn sửa giá một dòng hàng trong bản sao, nhưng màn hình đang hiển thị dữ liệu gốc cũng thay đổi theo. Chương trình không có phép thuật: **hai đường truy cập đang đi tới cùng một đối tượng có thể thay đổi trong bộ nhớ**.

Vấn đề này xuất hiện ở mọi quy mô: danh sách lồng nhau trong Python, object JavaScript, cấu trúc C chứa con trỏ, dữ liệu React, cache của máy chủ, đối tượng được chia sẻ giữa các luồng và các bản sao snapshot của hệ điều hành hoặc cơ sở dữ liệu. Vì thế, chọn cách sao chép không chỉ là chọn một hàm; nó là quyết định về **danh tính, quyền sở hữu, tính nhất quán, độ đúng và chi phí bộ nhớ**.

Trong chương **Chương trình và bộ nhớ** của nền tảng khoa học máy tính, bài học làm rõ:

- **Gán tên** khác **tạo bản sao** như thế nào.
- **Sao chép nông (shallow copy)** sao chép những gì và giữ chung những gì.
- **Sao chép sâu (deep copy)** đi theo cấu trúc tham chiếu ra sao, kể cả khi có chu trình hoặc tham chiếu lặp.
- Khi nào **dữ liệu dùng chung** là chủ ý và khi nào gây lỗi không mong muốn.
- Cách chọn giữa sao chép, cấu trúc bất biến, copy-on-write, quyền sở hữu và đồng bộ hóa.

Ví dụ chính dùng **Python** vì sự khác nhau giữa tên, đối tượng và tham chiếu rất dễ quan sát; các phần sau đối chiếu JavaScript, C/C++, hệ điều hành, mạng và cơ sở dữ liệu. Mọi kích thước và hành vi phụ thuộc ngôn ngữ sẽ được nói rõ thay vì coi là quy tắc chung.

## 1. Phân biệt giá trị, danh tính, tên và tham chiếu

Trước khi bàn về copy, hãy xác định chính xác **cái gì được copy**.

Trong Python, các tên có thể được ràng buộc với **đối tượng**. Đối tượng có danh tính, kiểu và giá trị hoặc trạng thái. Nhiều tên có thể trỏ tới **cùng một** đối tượng:

```python
orders = ["A", "B"]
alias = orders

print(orders == alias)  # True: giá trị tương đương.
print(orders is alias)  # True: cùng một đối tượng.

alias.append("C")
print(orders)           # ['A', 'B', 'C']
```

Lệnh `alias = orders` **không tạo một danh sách mới**. Nó chỉ ràng buộc tên `alias` tới cùng đối tượng mà `orders` đã tham chiếu.

### Bằng nhau không đồng nghĩa cùng danh tính

```python
a = [1, 2, 3]
b = [1, 2, 3]

print(a == b)  # True
print(a is b)  # False
```

Hai danh sách có thể chứa cùng giá trị nhưng có **danh tính khác nhau**. Đây là khác biệt giữa:

- **Equality (bằng nhau):** đối tượng có tương đương theo phép so sánh `==` được định nghĩa hay không?
- **Identity (đồng nhất):** hai biểu thức có tham chiếu cùng một đối tượng không?

Không nên lấy `id(obj)` trong Python làm “địa chỉ bộ nhớ có thể dùng ở mọi nơi”: `id` là định danh duy nhất cho đối tượng đang sống trong phạm vi quy định bởi triển khai; cách tạo giá trị đó phụ thuộc runtime. Dùng `is` để kiểm tra danh tính trong ví dụ trực tiếp sẽ rõ hơn.

### Gán lại tên khác với thay đổi đối tượng

```python
first = ["A"]
second = first

second = ["B"]  # Gán lại second tới danh sách mới.
print(first)     # ['A']
print(second)    # ['B']
```

Sau khi gán lại `second`, bản thân danh sách `["A"]` không bị sửa. Ngược lại, `second.append("B")` khi cả hai tên còn trỏ tới cùng danh sách sẽ làm cả hai đường truy cập quan sát thấy thay đổi.

Một quy tắc cần nhớ:

> **Gán tên thay đổi quan hệ tham chiếu; thao tác trên đối tượng mutable thay đổi trạng thái mà mọi đường tham chiếu tới đối tượng ấy có thể nhìn thấy.**

## 2. Aliasing: nguyên nhân gốc của thay đổi ngoài ý muốn

**Aliasing** là hiện tượng nhiều tên, biến, trường hoặc đường truy cập cùng tham chiếu tới **một đối tượng**.

```text
                 tên "orders"
                     |
                     v
                +----------+
                | List #1  | ----> "A"
                |          | ----> "B"
                +----------+
                     ^
                     |
                 tên "alias"
```

Aliasing không mặc nhiên là lỗi. Chia sẻ cùng một đối tượng có thể giúp giảm bộ nhớ hoặc cho phép nhiều phần ứng dụng cùng thấy trạng thái cập nhật. Nhưng khi object mutable và **quyền thay đổi không được quản lý**, dữ liệu dễ bị sửa thông qua một đường không ngờ tới.

### Một ví dụ về hàm có tác dụng phụ

```python
def mark_processed(tasks: list[dict[str, object]]) -> None:
    for task in tasks:
        task["processed"] = True


original = [{"id": 1, "processed": False}]
mark_processed(original)

print(original[0]["processed"])  # True
```

Hàm nhận danh sách và sửa **dict bên trong**. Bên gọi sẽ thấy thay đổi. Nếu hợp đồng hàm là “chỉ đọc đầu vào”, đây là lỗi; nếu hợp đồng là “đánh dấu ngay trên dữ liệu gốc”, đây có thể là hành vi đúng.

### Sơ đồ chuỗi tham chiếu

```mermaid
flowchart TD
    A["original"] --> L["Danh sách chứa các task"]
    B["tham số tasks"] --> L
    L --> D["Dict task id=1"]
    C["original[0]"] --> D
    E["tasks[0]"] --> D
```

Đổi `tasks[0]["processed"]` tác động lên **dict D**; mọi đường từ `original` đến D đều nhìn thấy trạng thái mới.

### Có hai loại thay đổi cần phân biệt

1. **Sửa container:** thêm/xóa một phần tử của `list`, đổi giá trị tại một chỉ số hoặc khóa.
2. **Sửa phần tử lồng bên trong:** giữ container, nhưng thay đổi một `dict`/`list`/object mà container tham chiếu.

Sao chép nông có thể tách loại (1) ở cấp ngoài, nhưng **không tự tách loại (2)** khi các phần tử bên trong còn chia sẻ.

## 3. Sao chép nông: tạo container mới, giữ tham chiếu đến phần tử

**Sao chép nông (shallow copy)** tạo một đối tượng/container ngoài mới và điền vào đó **những tham chiếu hoặc giá trị thành phần** theo quy tắc sao chép trực tiếp của kiểu dữ liệu. Nó **không đệ quy tạo bản sao độc lập cho toàn bộ object lồng nhau**.

Trong Python với `list`:

```python
original = [
    {"id": 1, "quantity": 2},
    {"id": 2, "quantity": 4},
]

shallow = original.copy()

print(original is shallow)        # False: hai danh sách khác nhau.
print(original == shallow)        # True: giá trị ban đầu bằng nhau.
print(original[0] is shallow[0])  # True: cùng dict ở phần tử 0.
```

Sơ đồ:

```text
original ──> List A ──┐
                     ├──> Dict X {"id": 1, "quantity": 2}
                     └──> Dict Y {"id": 2, "quantity": 4}

shallow ───> List B ──┐
                     ├──> Dict X (dùng chung)
                     └──> Dict Y (dùng chung)
```

### Sửa danh sách ngoài không sửa bản kia

```python
shallow.append({"id": 3, "quantity": 1})

print(len(original))  # 2
print(len(shallow))   # 3
```

Đối tượng `List A` không chứa phần tử vừa thêm vào `List B`.

### Sửa dict bên trong thì cả hai đường cùng quan sát

```python
shallow[0]["quantity"] = 99

print(original[0]["quantity"])  # 99
print(shallow[0]["quantity"])   # 99
```

Kết quả này không phải do Python “đồng bộ hai danh sách”, mà do hai danh sách vẫn cùng chứa **tham chiếu tới một dict**.

### Những cách shallow copy thường gặp trong Python

```python
import copy

source = [1, 2, 3]

a = source.copy()
b = list(source)
c = source[:]
d = copy.copy(source)
```

Với `list` thông thường, bốn cách trên tạo container danh sách mới, không đệ quy sao chép phần tử. Nhưng với các **kiểu do người dùng định nghĩa**, `copy.copy(obj)` có thể gọi cơ chế sao chép riêng; không nên áp quy luật “copy luôn tạo list mới” cho mọi loại đối tượng.

## 4. Các cấp độ sao chép dưới dạng bảng

Giả sử cấu trúc:

```python
data = {
    "user": {"name": "Lan"},
    "scores": [8, 9],
}
```

Ta có ba cách:

```python
import copy

alias = data
shallow = copy.copy(data)
deep = copy.deepcopy(data)
```

| Kiểm tra ngay sau khi tạo | `alias` | `shallow` | `deep` |
| --- | --- | --- | --- |
| Có cùng object ngoài với `data`? | Có | Không | Không, trong ví dụ này |
| `["user"]` có cùng dict bên trong? | Có | Có | Không |
| `["scores"]` có cùng list bên trong? | Có | Có | Không |
| Sửa `["scores"][0]` có ảnh hưởng `data`? | Có | Có | Không |
| Gán `["new_key"]` ở container ngoài có ảnh hưởng `data`? | Có | Không | Không |

Hành vi `deep` trong bảng được nói cho đồ thị gồm **dict, list, str và int thông thường**. Với đối tượng tùy biến, tài nguyên hệ thống hoặc kiểu đặc biệt, `deepcopy` có thể giữ lại một tham chiếu, gọi logic sao chép tự định nghĩa, hoặc từ chối sao chép.

### Sơ đồ ba trường hợp

```text
Gán alias:
name A ----+
           +----> Outer ----> Inner mutable
name B ----+

Sao chép nông:
name A ---------> Outer A ----+
                              +----> Inner mutable (chung)
name B ---------> Outer B ----+

Sao chép sâu với cấu trúc có thể copy:
name A ---------> Outer A --------> Inner A
name B ---------> Outer B --------> Inner B
```

**Trực giác an toàn nhất:** luôn đặt câu hỏi “**đối tượng mutable nào còn được chia sẻ**?” thay vì chỉ hỏi “đã dùng `copy` chưa?”.

## 5. Sao chép sâu: đi qua đồ thị đối tượng

**Sao chép sâu (deep copy)** thường cố gắng tạo một đồ thị đối tượng mới tương ứng với các thành phần cần sao chép của đồ thị gốc. Với các container lồng nhau phổ biến trong Python, `copy.deepcopy` đi qua những tham chiếu bên trong và sao chép chúng theo quy tắc của từng kiểu.

```python
import copy

original = {
    "profile": {"name": "Lan", "tags": ["member"]},
    "score": 10,
}

snapshot = copy.deepcopy(original)

print(snapshot is original)                        # False
print(snapshot["profile"] is original["profile"])   # False
print(snapshot["profile"]["tags"] is original["profile"]["tags"])  # False

snapshot["profile"]["tags"].append("vip")

print(original["profile"]["tags"])  # ['member']
print(snapshot["profile"]["tags"])  # ['member', 'vip']
```

### Deep copy không có nghĩa mọi bit đều được tạo lại

Các giá trị **bất biến** như số nguyên và chuỗi thường có thể được dùng lại trong kết quả `deepcopy` vì chúng không thể bị sửa tại chỗ theo các thao tác thông thường:

```python
import copy

value = "hello"
cloned = copy.deepcopy(value)
print(value == cloned)  # True
```

Không nên dùng `value is cloned` làm thước đo bắt buộc rằng deep copy “thành công”: với kiểu bất biến, việc cùng danh tính có thể hoàn toàn hợp lý và hành vi cụ thể tùy kiểu/runtime.

Mục tiêu của sao chép sâu không phải “mọi node đều có địa chỉ khác bằng bất cứ giá nào”, mà là tạo ra **mức độc lập về trạng thái có thể thay đổi phù hợp với quy tắc sao chép đã chọn**.

### Deep copy không phải serialization

Sao chép sâu nhằm tạo đối tượng mới **trong bộ nhớ chương trình**. Serialization nhằm mã hóa dữ liệu thành byte hoặc định dạng truyền tải; nó có thể làm mất danh tính, kiểu tùy biến, tham chiếu vòng và trạng thái của tài nguyên mở.

`json.loads(json.dumps(obj))` không phải phương pháp deep copy tổng quát: nó chỉ hỗ trợ những giá trị có thể mã hóa JSON theo quy tắc thư viện, và có thể thay đổi kiểu, khóa hay quan hệ chia sẻ. Hai khái niệm cần được tách rõ.

## 6. Đồ thị tham chiếu: đối tượng có thể được dùng chung ở nhiều vị trí

Khi dữ liệu có cấu trúc lồng nhau, mô hình tốt hơn một cái cây đơn giản là **đồ thị đối tượng**:

- **Đỉnh:** các đối tượng.
- **Cạnh:** tham chiếu từ một đối tượng tới đối tượng khác.
- **Nhiều cạnh vào một đỉnh:** cùng một đối tượng đang được chia sẻ.
- **Chu trình:** đi theo các tham chiếu có thể quay lại đối tượng ban đầu.

Ví dụ:

```python
shared = {"visits": 0}
graph = {
    "left": shared,
    "right": shared,
}

print(graph["left"] is graph["right"])  # True
```

Hai khóa `left` và `right` không chứa hai dict khác nhau. Chúng là **hai đường đi tới một dict**.

### Deep copy có giữ quan hệ chia sẻ nội bộ không?

Với `copy.deepcopy` của Python, cơ chế **memo** giúp nhận ra các đối tượng đã được sao chép trong **cùng một lời gọi**:

```python
import copy

cloned = copy.deepcopy(graph)

print(cloned["left"] is cloned["right"])  # True
print(cloned["left"] is shared)           # False

cloned["left"]["visits"] = 5
print(cloned["right"]["visits"])  # 5
print(shared["visits"])           # 0
```

Điều này có hai ý nghĩa:

1. `cloned` đã tách khỏi dict `shared` của đồ thị gốc.
2. **Quan hệ aliasing bên trong đồ thị mới vẫn được bảo toàn**: `cloned["left"]` và `cloned["right"]` là cùng một dict mới.

Vì thế, mệnh đề “deep copy làm mọi tham chiếu trở nên độc lập với nhau” là **sai**. Nó không tách hai đường tham chiếu vốn chỉ về cùng một đối tượng thành hai bản sao khác nhau trong cùng một đồ thị sao chép.

### Hai lời gọi deep copy riêng là hai câu chuyện khác

```python
left_copy = copy.deepcopy(shared)
right_copy = copy.deepcopy(shared)

print(left_copy is right_copy)  # False: hai lần sao chép tách biệt.
```

Mỗi lời gọi `deepcopy` thông thường tạo memo riêng. Nếu cần **cùng một ảnh chụp nhất quán** của một đồ thị nhiều đối tượng có quan hệ chia sẻ, nên copy **toàn bộ đồ thị một lần** thay vì tự deep copy mỗi nhánh rồi ghép lại.

## 7. Chu trình tham chiếu và vì sao deepcopy cần ghi nhớ

Một cấu trúc có chu trình có thể trỏ trở lại chính nó:

```python
import copy

node = []
node.append(node)

print(node[0] is node)  # True

cloned = copy.deepcopy(node)
print(cloned is node)         # False
print(cloned[0] is cloned)    # True
```

Nếu thuật toán sao chép đệ quy ngây thơ gặp một danh sách tự tham chiếu, nó sẽ cố sao chép danh sách đó mãi. `deepcopy` dùng **memo** để ghi lại đối tượng đã xử lý và tránh việc sao chép vô hạn cho các cấu trúc hỗ trợ.

### Sơ đồ

```text
node ─────> List A ──┐
             ^       |
             └───────┘

cloned ────> List B ──┐
             ^       |
             └───────┘

List B không phải List A nhưng vẫn tự trỏ về nó.
```

### Không nên tự viết deepcopy chỉ bằng đệ quy đơn giản

Một hàm `deep_clone(x)` tự duyệt `dict`/`list` rồi tạo phần tử mới có thể gặp:

- Chu trình làm đệ quy vô hạn.
- Nhiều tham chiếu tới cùng đối tượng bị sao thành nhiều object khác nhau, làm **mất danh tính chia sẻ**.
- Đối tượng không thể copy như file handle, lock, socket.
- Các class có bất biến/constructor đặc biệt.
- Độ sâu đệ quy quá lớn hoặc tài nguyên không đủ.

Khi cần sao chép đồ thị tùy biến, phải thiết kế **định danh và bảng memo**, quy tắc cho từng loại object và cách xử lý tài nguyên. Chỉ dùng `copy.deepcopy` khi **ngữ nghĩa sao chép của các kiểu bên trong phù hợp nhu cầu**, không mặc định rằng nó tái tạo hoàn hảo mọi hệ thống.

## 8. Bẫy thường gặp: nhân danh sách lồng nhau

Một người muốn tạo ma trận ba hàng, mỗi hàng bốn số 0, có thể viết:

```python
matrix = [[0] * 4] * 3
matrix[0][0] = 7

print(matrix)
# [[7, 0, 0, 0], [7, 0, 0, 0], [7, 0, 0, 0]]
```

Vì sao cả ba hàng thay đổi? Toán tử nhân trên danh sách ngoài lặp lại **tham chiếu tới cùng một danh sách hàng**, chứ không tạo ba hàng độc lập.

```python
print(matrix[0] is matrix[1])  # True
print(matrix[1] is matrix[2])  # True
```

### Cách tạo hàng độc lập

```python
rows, cols = 3, 4
matrix = [[0 for _ in range(cols)] for _ in range(rows)]

matrix[0][0] = 7
print(matrix)
# [[7, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
```

Mỗi lần lặp của list comprehension tạo **một danh sách hàng mới**. Các giá trị số nguyên 0 vẫn có thể dùng chung như đối tượng bất biến, nhưng chúng không gây lỗi sửa tại chỗ như một hàng `list` mutable dùng chung.

### Đổi một hàng khác với sửa hàng

```python
matrix = [[0] * 4] * 3
matrix[0] = [1, 2, 3, 4]

print(matrix)
# [[1, 2, 3, 4], [0, 0, 0, 0], [0, 0, 0, 0]]
```

Lệnh `matrix[0] = ...` **đổi tham chiếu ở ô 0 của danh sách ngoài**, không sửa hàng gốc được các ô 1 và 2 chia sẻ. Đây là khác biệt giữa **thay cạnh của đồ thị tham chiếu** và **sửa nút đang được chia sẻ**.

### Không riêng Python

Các ngôn ngữ với mảng tham chiếu, object hoặc con trỏ cũng có thể tạo nhiều “ô” trỏ tới cùng một đối tượng khi nhân bản hoặc lặp tham chiếu. Để đọc kết quả đúng, phải hiểu ngữ nghĩa phép nhân bản của **container cụ thể**, không chỉ cú pháp.

## 9. Bẫy tham số mặc định mutable và trạng thái sống lâu

Trong Python, biểu thức mặc định của tham số hàm được tính khi định nghĩa hàm, không tạo mới tự động sau mỗi lần gọi.

```python
def add_tag(tag: str, tags: list[str] = []) -> list[str]:
    tags.append(tag)
    return tags


print(add_tag("A"))  # ['A']
print(add_tag("B"))  # ['A', 'B']
```

Hai lời gọi không truyền `tags` đang sử dụng **cùng một danh sách mặc định**. Đây là một hình thức dữ liệu dùng chung ngoài ý muốn, dù không hề xuất hiện `copy` trong mã.

### Cách tạo danh sách mới khi cần

```python
def add_tag_safe(tag: str, tags: list[str] | None = None) -> list[str]:
    if tags is None:
        tags = []
    tags.append(tag)
    return tags


print(add_tag_safe("A"))  # ['A']
print(add_tag_safe("B"))  # ['B']
```

Hàm thứ hai vẫn **sửa danh sách được truyền vào** nếu người gọi cung cấp `tags`. Nếu hợp đồng muốn không sửa dữ liệu người gọi, cần thêm bước sao chép:

```python
def add_tag_without_mutation(
    tag: str, tags: list[str] | None = None
) -> list[str]:
    result = list(tags) if tags is not None else []
    result.append(tag)
    return result
```

Vì `str` bất biến, shallow copy danh sách chuỗi là đủ cho mục đích **thêm phần tử mà không sửa danh sách đầu vào**. Nếu phần tử là object mutable và hàm sẽ sửa object đó, shallow copy có thể không đủ.

### Trạng thái dùng chung có thể là chủ ý

Một bộ nhớ đệm nội bộ, bộ đếm thống kê hoặc danh sách kết nối được giữ giữa các lời gọi có thể là thiết kế có chủ đích. Khi đó cần quy định **vòng đời, cách làm mới, giới hạn kích thước, đồng thời và quyền sửa** thay vì dựa vào một tham số mặc định mutable không được giải thích.

## 10. Bất biến, thay đổi tại chỗ và thay thế giá trị

**Đối tượng mutable** cho phép thay đổi trạng thái tại chỗ. **Đối tượng immutable** không cung cấp cách sửa chính trạng thái của nó theo mô hình ngôn ngữ thông thường.

Trong Python:

```python
numbers = [1, 2]
numbers.append(3)  # Sửa object list tại chỗ.

name = "Lan"
name += " Anh"      # Gán tên tới giá trị chuỗi mới.
```

Chuỗi `str` bất biến; thao tác nối tạo giá trị chuỗi, không sửa ký tự của object ban đầu.

### Vì sao bất biến giúp giảm nguy cơ?

Nếu hai phần chương trình cùng tham chiếu một `tuple[int, ...]` hoặc một `str`, không bên nào có thể dùng `append` hay gán ký tự để biến đổi giá trị ấy tại chỗ. Chia sẻ dữ liệu bất biến thường **dễ suy luận hơn**.

Nhưng cần phân biệt:

```python
inner = {"count": 0}
outer = (inner,)

outer[0]["count"] = 5
print(outer)  # ({'count': 5},)
```

`outer` là tuple, nhưng nó chứa **tham chiếu tới dict mutable**. Đối tượng tuple không đổi phần tử tham chiếu ở vị trí 0, còn dict ở vị trí ấy vẫn thay đổi.

### Bất biến nông và bất biến sâu

- **Bất biến nông (shallow immutability):** cấu trúc ngoài không thể bị sửa, nhưng các đối tượng con có thể mutable.
- **Bất biến sâu (deep immutability):** không có phần trạng thái mutable có thể bị thay đổi qua những đường tham chiếu được mô hình hóa.

Không phải một kiểu `frozen`, `const` hoặc `readonly` trong mọi ngôn ngữ đều bảo đảm bất biến sâu. Ví dụ `dataclass(frozen=True)` trong Python ngăn gán lại trường thông thường nhưng không tự làm `list` nằm trong trường bất biến.

Nếu một giá trị cần trở thành snapshot đáng tin cậy, phải kiểm tra cả **kiểu dữ liệu bên trong** và **khả năng có các tham chiếu bên ngoài vẫn sửa trạng thái**.

## 11. Những thao tác sao chép khác nhau trong Python

Các đối tượng khác nhau cung cấp giao diện tạo bản sao khác nhau. Không thể khẳng định một cách ngắn gọn rằng “có chữ `copy` thì luôn sâu” hoặc “cắt `[:]` luôn tách toàn bộ dữ liệu”.

| Cách thực hiện | Trường hợp thường dùng | Mức sao chép quan trọng |
| --- | --- | --- |
| `new = old` | Ràng buộc tên | Không copy object |
| `list_obj.copy()`, `list(list_obj)` | Danh sách | Copy danh sách ngoài, chia sẻ phần tử |
| `dict_obj.copy()` | Từ điển | Copy dict ngoài, chia sẻ khóa/giá trị |
| `set_obj.copy()` | Tập | Copy set ngoài; phần tử hashable được tham chiếu/dùng lại |
| `copy.copy(obj)` | Đối tượng hỗ trợ giao thức `copy` | Sao chép nông theo kiểu đối tượng |
| `copy.deepcopy(obj)` | Đồ thị đối tượng hỗ trợ `deepcopy` | Sao chép đệ quy có memo, theo quy tắc kiểu |
| `dataclasses.replace(obj, ...)` | Dataclass | Tạo instance mới qua cơ chế dataclass, không tự deep copy mọi trường |
| `list comprehension` | Tạo danh sách theo biểu thức | Mức tạo object do biểu thức trong comprehension quyết định |

### `dataclasses.replace` không phải deep copy

```python
from dataclasses import dataclass, replace


@dataclass
class Settings:
    name: str
    flags: list[str]


base = Settings("service-A", ["read"])
next_settings = replace(base, name="service-B")

print(base is next_settings)                # False
print(base.flags is next_settings.flags)    # True

next_settings.flags.append("write")
print(base.flags)  # ['read', 'write']
```

`replace` tạo dataclass mới theo các trường được cung cấp và phần còn lại lấy từ instance trước; nó không tự đệ quy copy mọi object trong các trường. Nếu cần tách `flags`, phải lựa chọn rõ:

```python
next_settings = replace(base, flags=list(base.flags))
```

Ở đây đủ nếu phần tử là `str` bất biến; với phần tử lồng mutable có thể cần chiến lược khác.

### Dict comprehension có thể biến đổi có chọn lọc

```python
original = {
    "A": {"price": 100, "tags": ["new"]},
    "B": {"price": 200, "tags": ["sale"]},
}

updated = {
    key: {**item, "price": item["price"] + 10}
    for key, item in original.items()
}
```

Trong ví dụ:

- `updated` là dict ngoài mới.
- Mỗi `{**item, ...}` tạo dict dòng mới.
- Các trường `price` được tính lại.
- Các list `tags` **vẫn được chia sẻ** vì biểu thức chưa copy chúng.

Đây là **sao chép có chọn lọc theo những cấp bị thay đổi**, không phải deep copy toàn bộ. Nó có thể phù hợp nếu ta chỉ sửa giá, không sửa tag, và biết rõ hợp đồng về mutable shared data.

## 12. JavaScript: spread, Object.assign và structuredClone

Trong JavaScript, các object và array thông thường được truy cập qua tham chiếu. Phép gán một biến object sang biến khác không làm phát sinh object mới:

```javascript
const original = { profile: { name: "Lan" }, tags: ["member"] };
const alias = original;
alias.profile.name = "Minh";

console.log(original.profile.name); // "Minh"
```

### Spread tạo bản sao nông

```javascript
const original = {
  profile: { name: "Lan" },
  tags: ["member"],
};

const shallow = { ...original };
console.log(shallow === original);         // false
console.log(shallow.profile === original.profile); // true

shallow.profile.name = "Minh";
console.log(original.profile.name); // "Minh"

shallow.tags = ["new"]; // Thay thuộc tính top-level trong shallow.
console.log(original.tags); // ["member"]
```

`Object.assign({}, original)` cũng là một cách sao chép nông những **own enumerable properties** theo quy tắc của JS; nó có thể kích hoạt getter ở nguồn và setter ở đích, khác một số thao tác spread trong chi tiết cụ thể. Vì thế không nên coi mọi cú pháp copy object là hoàn toàn tương đương đối với object có accessor và hành vi đặc biệt.

### Sao chép array bằng `slice` hoặc spread vẫn nông

```javascript
const rows = [{ count: 1 }];
const copied = rows.slice();

copied[0].count = 5;
console.log(rows[0].count); // 5
```

`rows.slice()` tạo array khác nhưng giữ **cùng object phần tử**.

### `structuredClone` tạo bản sao có cấu trúc

Trong những môi trường JavaScript hỗ trợ **structured clone algorithm**, có thể viết:

```javascript
const shared = { count: 1 };
const source = { a: shared, b: shared };

const cloned = structuredClone(source);
console.log(cloned !== source);          // true
console.log(cloned.a === cloned.b);      // true
console.log(cloned.a !== shared);        // true

cloned.a.count = 9;
console.log(source.a.count); // 1
```

`structuredClone` xử lý được nhiều cấu trúc lồng nhau, chu trình và một số built-in như `Map`, `Set`, `Date` theo thuật toán của nền tảng. Nhưng:

- **Không phải mọi giá trị đều clone được**; ví dụ function thường gây `DataCloneError`.
- Nó **không phải công cụ clone giữ nguyên mọi prototype, descriptor, getter/setter, private class field** của object tùy biến.
- Các kiểu gắn với tài nguyên hoặc môi trường host có quy tắc riêng.
- Với đối tượng chuyển giao được (*transferable*), tùy chọn chuyển giao có thể **chuyển quyền sở hữu tài nguyên** thay vì copy byte thông thường.

Không nên thay tất cả `deepcopy` bằng `structuredClone` như thể ngữ nghĩa đồng nhất; đây là hai hệ sinh thái và hai tập quy tắc khác nhau.

### JSON round-trip không phải deep clone tổng quát

```javascript
const original = {
  createdAt: new Date("2026-01-01T00:00:00Z"),
  optional: undefined,
};

const restored = JSON.parse(JSON.stringify(original));
console.log(typeof restored.createdAt); // "string"
console.log("optional" in restored);     // false
```

`Date` chuyển thành chuỗi và thuộc tính giá trị `undefined` bị bỏ trong ví dụ này. JSON cũng không mã hóa trực tiếp chu trình object; các dạng dữ liệu và quy tắc tuần tự hóa khác có thể làm mất danh tính hoặc thay đổi biểu diễn.

### `Object.freeze` là bất biến nông

```javascript
const config = Object.freeze({
  db: { timeout: 5 },
});

config.db.timeout = 10; // Object db bên trong vẫn mutable.
console.log(config.db.timeout); // 10
```

`Object.freeze` ngăn các thay đổi thuộc tính top-level của `config` theo quy tắc JS, nhưng **không tự làm đóng băng đệ quy** các object được tham chiếu.

## 13. C: gán struct có con trỏ thường chỉ sao chép địa chỉ

Trong C, cần phân biệt **giá trị trực tiếp trong struct** với **đối tượng nằm ở vùng nhớ do con trỏ trỏ tới**.

```c
#include <stdio.h>

typedef struct {
    int id;
    int *score;
} Record;

int main(void) {
    int shared_score = 10;
    Record a = {1, &shared_score};
    Record b = a;  /* Gán struct: copy các thành phần của struct. */

    b.id = 2;
    *b.score = 99;

    printf("%d %d\n", a.id, b.id);     /* 1 2 */
    printf("%d\n", *a.score);          /* 99 */
    return 0;
}
```

Lệnh `Record b = a` sao chép **giá trị trường `id`** và **giá trị con trỏ `score`**, không tự tạo vùng int mới cho `b.score`. Vì `a.score` và `b.score` cùng trỏ `shared_score`, sửa `*b.score` làm `*a.score` quan sát thấy thay đổi.

### Deep copy trong C cần được thiết kế tường minh

Đối với một con trỏ tới bộ nhớ động, cần quyết định:

- Ai sở hữu vùng nhớ?
- Muốn tách vùng nhớ thì cấp phát bao nhiêu byte?
- Có sao chép được toàn bộ nội dung không?
- Nếu cấp phát thất bại, dữ liệu gốc/đích ở trạng thái nào?
- Ai giải phóng mỗi vùng nhớ và lúc nào?

Ví dụ minh họa một bản sao độc lập của trường `score`:

```c
#include <stdlib.h>

typedef struct {
    int id;
    int *score;
} Record;

int copy_record(const Record *src, Record *dst) {
    if (src == NULL || dst == NULL || src->score == NULL) {
        return 0;
    }
    int *new_score = malloc(sizeof *new_score);
    if (new_score == NULL) {
        return 0;
    }
    *new_score = *src->score;
    dst->id = src->id;
    dst->score = new_score;
    return 1;
}

int main(void) {
    int value = 10;
    Record source = {1, &value};
    Record destination;
    if (!copy_record(&source, &destination)) {
        return 1;
    }
    *destination.score = 20;
    /* source.score vẫn trỏ tới value=10. */
    free(destination.score);
    return 0;
}
```

Hàm này chỉ có ngữ nghĩa với **một int được trỏ tới**, không phải một deep copy tổng quát của mọi đồ thị C. Nó giả định `dst` là đích chưa sở hữu vùng nhớ phải giải phóng, `src` hợp lệ và không trùng địa chỉ `dst`. Với struct có nhiều con trỏ, chu trình hoặc chuỗi biến độ dài, cần giao thức sở hữu và dọn dẹp lỗi phức tạp hơn.

### Sai lầm nguy hiểm: giải phóng hai lần

Nếu hai struct được sao chép nông cùng trỏ tới **một vùng malloc**, mà cả hai đều gọi `free` trên con trỏ ấy, chương trình gặp **double free** và hành vi không xác định theo ngữ nghĩa C. Vì vậy ở ngôn ngữ quản lý bộ nhớ thủ công, lựa chọn copy còn liên quan trực tiếp tới **an toàn bộ nhớ**, không chỉ dữ liệu bị sửa ngoài ý muốn.

## 14. C++ và Rust: sao chép phụ thuộc kiểu và quyền sở hữu

Trong C++, một `std::vector<int>` có ngữ nghĩa sở hữu các phần tử giá trị; sao chép vector thường tạo vùng lưu phần tử riêng:

```cpp
#include <vector>

int main() {
    std::vector<int> a = {1, 2};
    std::vector<int> b = a;
    b[0] = 99;
    // a[0] vẫn bằng 1.
}
```

Nhưng một `std::vector<std::shared_ptr<Record>>` chứa **shared pointers**. Sao chép vector tạo container mới và **sao chép shared_ptr**, khiến các con trỏ vẫn cùng sở hữu **Record gốc**.

```cpp
#include <memory>
#include <vector>

struct Item { int value; };

int main() {
    auto item = std::make_shared<Item>(Item{1});
    std::vector<std::shared_ptr<Item>> a{item};
    auto b = a;

    b[0]->value = 9;
    // a[0]->value cũng là 9.
}
```

`shared_ptr` quản lý **số lượng chủ sở hữu**, không tự tạo deep copy object được trỏ tới. Nó cũng không tự làm những thao tác ghi lên `Item` an toàn đồng thời chỉ vì đếm tham chiếu được quản lý phù hợp.

### Rust: `Clone` không đồng nghĩa deep clone

`Clone` là một **trait** mô tả hành vi nhân bản do từng kiểu định nghĩa:

```rust
fn main() {
    let a = vec![1, 2, 3];
    let mut b = a.clone();
    b[0] = 9;
    assert_eq!(a[0], 1);
}
```

Với `Vec<i32>`, `clone` tạo vector có vùng phần tử riêng. Nhưng `Rc<T>::clone` hoặc `Arc<T>::clone` chủ yếu tạo **một chủ sở hữu khác của cùng allocation** và tăng bộ đếm tham chiếu, không deep-copy `T`.

Vì vậy trong Rust cũng phải hỏi **clone của kiểu nào**, không thể suy rằng chữ `clone` có nghĩa “tách mọi đối tượng”.

### Move khác copy

Một thao tác **move** chuyển quyền sở hữu hoặc chuyển trạng thái nguồn sang trạng thái không còn được phép dùng theo quy tắc ngôn ngữ, thay vì tạo bản sao độc lập. Ví dụ chuyển một `Vec<T>` sang hàm nhận quyền sở hữu trong Rust có thể **không sao chép payload của vector**.

Đây là một chiến lược khác để tránh overhead copy nhưng vẫn quản lý người được phép dùng dữ liệu. Hệ thống kiểu sở hữu và mượn giúp compiler theo dõi một phần các ràng buộc đó trong **safe Rust**, nhưng không tự loại trừ mọi lỗi logic hoặc deadlock.

## 15. View, slice và copy: những từ dễ bị nhầm

Một **view** có thể là đối tượng cung cấp cách nhìn tới **cùng vùng dữ liệu gốc**, không tạo payload mới. Ngược lại, **copy** có thể tạo vùng lưu mới. Điều này phụ thuộc thư viện.

### Slice trong Python list

```python
values = [[1], [2], [3]]
slice_copy = values[0:2]

print(slice_copy is values)        # False
print(slice_copy[0] is values[0])  # True
```

`list` slicing tạo **danh sách mới** nhưng phần tử lồng vẫn được chia sẻ, tức shallow copy của các vị trí được chọn.

### Slice/view trong NumPy

Trong NumPy, nhiều thao tác **basic slicing** tạo view của cùng một vùng payload:

```python
import numpy as np

a = np.array([10, 20, 30, 40])
view = a[1:3]
view[0] = 99

print(a.tolist())  # [10, 99, 30, 40]
```

Muốn tách vùng dữ liệu số:

```python
independent = a[1:3].copy()
independent[0] = 77
print(a.tolist())  # [10, 99, 30, 40]
```

Đây là ví dụ cần thư viện **NumPy** và dùng array số thông thường. Với **advanced indexing**, NumPy thường trả copy thay vì view; các layout đặc biệt và dữ liệu kiểu object cần phân tích riêng. `np.copy` của mảng `dtype=object` tạo vùng chứa phần tử mới nhưng **không đệ quy clone mọi object Python được tham chiếu**.

### Một phép kiểm tra quan trọng

Đừng mặc định:

```text
slice == copy == view
```

Hãy đọc hợp đồng API của container: việc đọc/sửa qua kết quả có tác động vùng gốc không, và phép toán có tạo thêm bộ nhớ không?

## 16. Copy-on-write: trì hoãn sao chép đến khi có ghi

**Copy-on-write (COW)** là một chiến lược để **dùng chung dữ liệu khi chỉ đọc** và chỉ tách thành bản riêng khi có thao tác thay đổi cần giữ hai phiên bản độc lập.

Sơ đồ khái niệm:

```text
Ban đầu:    Snapshot A ─┐
                       ├──> Vùng dữ liệu X (chỉ đọc/chia sẻ)
            Snapshot B ─┘

Khi B ghi và cơ chế COW cần tách:

            Snapshot A ─────> Vùng X
            Snapshot B ─────> Vùng X' (bản mới để B sửa)
```

COW có thể giảm chi phí tạo snapshot nếu phần lớn dữ liệu **không bao giờ bị sửa**. Nhưng nó không làm phép ghi miễn phí: lúc ghi, hệ thống phải tách vùng liên quan, cập nhật tham chiếu hoặc metadata, đồng thời duy trì cơ chế kiểm soát sự thay đổi.

### Ví dụ ở cấp hệ điều hành

Trên nhiều hệ điều hành, sau khi tiến trình gọi `fork()` theo ngữ nghĩa POSIX, tiến trình cha và con có các **không gian địa chỉ ảo** tương ứng. Hệ điều hành có thể dùng COW cho những trang bộ nhớ phù hợp: hai tiến trình ban đầu chia sẻ **trang vật lý** dưới những điều kiện cho phép, và khi một bên ghi, cơ chế bảo vệ trang có thể kích hoạt việc tạo bản riêng.

Điều này không có nghĩa **mọi byte** trong tiến trình đều được sao chép sâu, hay mọi tài nguyên đều tách: **file descriptor, socket, mapping chia sẻ, bộ đệm bên ngoài và tài nguyên kernel** có quy tắc riêng.

### COW không phải phép màu cho dữ liệu dùng chung

Nếu hai đối tượng mutable bình thường cùng trỏ tới một list Python, việc sửa list **không tự** làm Python tách một bản riêng chỉ vì có hai biến. COW chỉ có tác dụng ở những cấu trúc và tầng thực sự **thiết kế cơ chế copy-on-write**.

### Chi phí cần xét

- **Lúc tạo phiên bản:** có thể rẻ vì chỉ thêm metadata/tham chiếu.
- **Lần ghi đầu tiên:** có thể phải sao chép một trang hoặc một block.
- **Ghi nhiều vùng khác nhau:** chi phí tách có thể tích lũy.
- **Nhiều snapshot lâu đời:** giữ nhiều phiên bản bộ nhớ hơn dự kiến.
- **Đồng thời:** vẫn cần xác định ai sở hữu quyền ghi và quy tắc thấy dữ liệu giữa các bên.

**COW là một chiến lược trì hoãn bản sao**, không phải cùng nghĩa với shallow copy hay deep copy. Cần đọc hợp đồng và cơ chế của runtime, thư viện hoặc hệ thống lưu trữ.

## 17. Defensive copying: giữ quyền kiểm soát ở ranh giới API

**Defensive copy (sao chép phòng vệ)** là cách tạo bản sao để bên nhận hoặc bên cung cấp API không vô tình bị ảnh hưởng bởi những thay đổi bên ngoài.

### Sao chép khi nhận dữ liệu

Giả sử một đối tượng cấu hình nhận danh sách máy chủ:

```python
class EndpointConfig:
    def __init__(self, endpoints: list[str]) -> None:
        if not all(isinstance(x, str) and x for x in endpoints):
            raise ValueError("Danh sách endpoint không hợp lệ")
        self._endpoints = tuple(endpoints)

    @property
    def endpoints(self) -> tuple[str, ...]:
        return self._endpoints
```

`tuple(endpoints)` tạo một chuỗi tham chiếu bất biến ở lớp ngoài. Vì các phần tử trong ví dụ là **chuỗi `str` bất biến**, việc người gọi sửa danh sách `endpoints` sau lúc tạo object không làm thay đổi tập endpoint trong `EndpointConfig`:

```python
external = ["https://a.example"]
config = EndpointConfig(external)
external.append("https://b.example")

print(config.endpoints)  # ('https://a.example',)
```

### Sao chép khi trả dữ liệu

`endpoints` trả tuple đã giữ; vì tuple và các chuỗi thành phần đều bất biến theo mô hình này, trả trực tiếp thường hợp lý. Nếu đối tượng lưu **list những dict mutable**, chỉ trả `tuple(list_of_dicts)` chưa tách những dict con.

Một giải pháp khác là trả **DTO bất biến** hoặc các **giá trị đã kiểm tra** thay cho toàn bộ mô hình nội bộ, tùy bài toán.

### Sao chép phòng vệ không thay thế xác thực

`copy.deepcopy(user_input)` không làm dữ liệu sai schema trở thành đúng. Nếu người dùng gửi giá âm, mã định danh sai hoặc chuỗi chưa được kiểm tra, bản sao vẫn chứa dữ liệu sai đó. API cần vừa:

1. **Xác thực giá trị** và những điều kiện nghiệp vụ.
2. **Xác định quyền sở hữu và mức chia sẻ**.
3. **Công bố kiểu và mức độc lập của kết quả**.

## 18. Snapshot: “bản sao” tại thời điểm nào?

Trong một ứng dụng có thể thay đổi dữ liệu, từ **snapshot** thường được dùng để chỉ một góc nhìn về trạng thái tại một thời điểm hoặc một phiên bản nhất quán. Nhưng không phải mọi thao tác copy đều bảo đảm góc nhìn **nguyên tử**.

### Trạng thái có hai trường liên quan

Giả sử một đối tượng lưu:

```python
account = {
    "balance_minor": 1000,
    "version": 7,
}
```

Một luồng khác cập nhật **cả số dư và version**. Nếu luồng đọc gọi hai thao tác copy/đọc riêng trong lúc dữ liệu thay đổi, nó có thể quan sát:

```text
balance_minor = 1000  (phiên bản cũ)
version       = 8     (phiên bản mới)
```

Đó là một trạng thái **không nhất quán theo bất biến nghiệp vụ**, dù từng giá trị có đúng kiểu. Một deep copy không tự là giao dịch nguyên tử trên dữ liệu đang bị bên khác sửa.

### Snapshot nhất quán cần phối hợp

Tùy mô hình, có thể dùng:

- **Lock** bao quanh cả cập nhật và thao tác tạo snapshot.
- **Versioned immutable state:** tạo trạng thái mới hoàn chỉnh rồi công bố một tham chiếu/phiên bản theo cơ chế đồng bộ.
- **MVCC** trong database: đọc một phiên bản nhất quán theo chính sách cô lập.
- **Seqlock hoặc version check:** đọc lại nếu phiên bản thay đổi, với các điều kiện bộ nhớ/đồng bộ phù hợp.

Chỉ gọi `deepcopy` **mà không đồng bộ với bên ghi** có thể sao chép một tổ hợp trạng thái chưa bao giờ hợp lệ tại bất kỳ thời điểm nào.

### Một cách snapshot dưới lock trong Python

```python
import copy
import threading


class SharedDocument:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data = {"title": "Draft", "tags": ["new"]}

    def update_title(self, title: str) -> None:
        with self._lock:
            self._data["title"] = title

    def add_tag(self, tag: str) -> None:
        with self._lock:
            self._data["tags"].append(tag)

    def snapshot(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._data)
```

Trong ví dụ, **mọi thao tác ghi do class công bố đều giữ cùng một lock**, và `snapshot` copy khi đang giữ lock. Do vậy nó tránh việc chính những thao tác đó xen vào giữa khi snapshot được tạo.

**Giới hạn quan trọng:** nếu bên ngoài có thể truy cập `_data` hoặc tham chiếu tới các object bên trong rồi sửa không qua lock, bảo đảm không còn. Nếu object có tài nguyên không sao chép được hoặc callback với tác dụng phụ, `deepcopy` có thể lỗi. Snapshot dưới lock có thể giữ lock lâu nếu đồ thị lớn, làm giảm throughput.

## 19. Copy không phải cơ chế đồng bộ hóa

Nếu hai luồng cùng sửa một object mutable mà không có đồng bộ phù hợp, việc tạo bản sao ở một luồng **không sửa được lỗi race**.

Ví dụ:

```text
Luồng A: đọc counter = 10
Luồng B: đọc counter = 10
Luồng A: ghi counter = 11
Luồng B: ghi counter = 11

Hai phép tăng nhưng kết quả chỉ là 11.
```

Đó là một dạng **lost update**, phụ thuộc mô hình thực thi và cách thao tác được triển khai. Nếu luồng A lấy shallow copy của dict ngoài nhưng cả hai dict vẫn tham chiếu cùng một object counter mutable, tranh chấp vẫn có thể tồn tại.

### Chiến lược xử lý

| Chiến lược | Khi hữu ích | Điều cần chú ý |
| --- | --- | --- |
| Lock hoặc transaction | Nhiều bước phải cập nhật nhất quán | Khả năng tranh chấp, deadlock, phạm vi khóa |
| Giá trị bất biến + chuyển phiên bản | Nhiều người đọc, ít người ghi | Công bố phiên bản phải đồng bộ và có thể cần CAS |
| Phân chia quyền sở hữu | Mỗi worker sở hữu vùng dữ liệu khác nhau | Không được cùng ghi vùng không thuộc quyền |
| Message passing | Gửi dữ liệu hoặc thông điệp cho một nơi sở hữu trạng thái | Ngữ nghĩa sao chép/chuyển giao thông điệp |
| Snapshot được đồng bộ | Đọc tập dữ liệu nhất quán | Chi phí tạo snapshot và giữ phiên bản |

### Đọc đúng nghĩa của thread safety

Một thư viện có thể bảo đảm **mỗi thao tác đơn lẻ** là thread-safe nhưng không bảo đảm **chuỗi hai thao tác** là nguyên tử. Ví dụ:

```text
if inventory.available() >= 1:
    inventory.reserve(1)
```

Nếu hai luồng cùng chạy, có thể cả hai đều thấy còn hàng rồi cùng đặt, trừ khi `reserve` **tự bao gồm kiểm tra và cập nhật nguyên tử** hoặc caller dùng giao dịch/lock phù hợp.

Sao chép đầu vào hoặc kết quả không tự bảo đảm điều kiện “chỉ bán một đơn vị còn lại”.

### Tránh sao chép dữ liệu nhạy cảm không kiểm soát

Tạo nhiều bản sao object có thể làm tăng **số nơi lưu thông tin bí mật** trong RAM, snapshot, log hoặc core dump. Với dữ liệu nhạy cảm, cần chính sách retention, xóa/truy cập, mã hóa và bảo vệ bộ nhớ phù hợp. Không nên giả định rằng xóa một biến Python sẽ lập tức xóa mọi bản sao giá trị ở các vùng nhớ do runtime quản lý.

## 20. Chi phí thời gian và bộ nhớ của từng chiến lược

Một lần copy có thể cần cấp phát, duyệt các phần tử, sao chép byte và cập nhật metadata. Càng nhiều object cần tạo mới, chi phí càng tăng.

### Mô hình chi phí

Gọi:

- `n` là số vị trí trong container ngoài.
- `V` là số object phải đi qua trong đồ thị.
- `E` là số tham chiếu/quan hệ giữa các object.
- `B` là lượng byte payload thực sự cần tạo bản độc lập.

Trong một mô hình đơn giản với các thao tác trên object có chi phí hằng số và không xét chi phí GC bất thường:

| Phép toán | Thời gian minh họa | Bộ nhớ phụ | Mức tách |
| --- | --- | --- | --- |
| Gán tên/tham chiếu | `O(1)` | `O(1)` | Không tạo object mới |
| Shallow copy list `n` tham chiếu | `O(n)` | `O(n)` tham chiếu | Tách container ngoài |
| Deep copy đồ thị hỗ trợ với memo | Xấp xỉ `O(V+E+B)` nếu tính cả byte cần chép và giả định thao tác thành phần phù hợp | Tỷ lệ với object/byte đã sao + memo | Tách các phần mutable theo hợp đồng kiểu |
| COW snapshot | Có thể gần `O(1)` cho một root/tham chiếu, tùy cấu trúc | Metadata ban đầu | Tách block khi ghi |
| Copy một nhánh cần sửa | Tùy độ sâu và số nút trên đường sửa | Chỉ các vùng cần tách | Chia sẻ phần không bị sửa có chủ đích |
| Truyền quyền sở hữu/move | Có thể rẻ nếu không chép payload | Thường ít copy dữ liệu | Đổi chủ sở hữu thay vì tạo bản độc lập |

`V+E+B` là **mô hình minh họa**, không phải cận chính xác của mọi `deepcopy`: một object có constructor, hàm tùy biến, cấp phát hoặc xử lý ngoại lệ tốn chi phí khác; payload có thể chứa BigInt/chuỗi lớn, và một số loại không copy được.

### Ví dụ tính byte

Giả sử có một mảng một triệu số nguyên 64 bit được lưu trực tiếp theo dạng dày đặc:

\[
1\,000\,000\times8=8\,000\,000\ \text{byte}.
\]

Một bản sao độc lập vùng payload này cần thêm **xấp xỉ 8 MB thập phân** dữ liệu, chưa tính metadata/container, alignment và vùng nhớ đỉnh khi cấp phát.

Nhưng với `list` Python chứa một triệu tham chiếu `int`, shallow copy danh sách thường cần thêm **vùng lưu tham chiếu** chứ không sao chép tất cả object số nguyên. Do đó không được tự lấy 8 MB làm kích thước chính xác cho cả hai mô hình.

### Tốc độ không chỉ do Big O

Hai phép copy cùng `O(n)` có thể khác rất nhiều:

- Sao chép một mảng byte liên tiếp có thể tận dụng cache, vectorization và băng thông bộ nhớ.
- Sao chép một triệu object phân tán có thể tốn nhiều cấp phát nhỏ, pointer chasing và công việc cho garbage collector.
- Copy một dict lớn có thể cần cấp phát lại bảng băm hoặc metadata nội bộ.
- Một bản sao tạo xong rồi bỏ ngay có thể tăng áp lực memory allocator/GC.

Đo **wall-clock time, RAM đỉnh, số lần cấp phát và byte copy** trên workload đại diện sẽ hữu ích hơn một khẳng định “deep copy luôn chậm”.

### Nguy cơ bộ nhớ đỉnh

Nếu chương trình đang giữ một đồ thị lớn và phải tạo deep copy hoàn chỉnh **trước khi giải phóng bản cũ**, bộ nhớ đỉnh có thể tăng mạnh. Trong một hệ thống có giới hạn RAM, bản sao có thể gây:

- Bộ cấp phát thất bại.
- Garbage collector chạy nhiều hơn.
- Tăng page fault hoặc paging nếu working set vượt RAM.
- Độ trễ khó dự đoán của API.

Không nên gọi `deepcopy` trên toàn bộ trạng thái ứng dụng ở mỗi request nếu chỉ cần đổi một trường nhỏ, trừ khi đo đạc và yêu cầu tính đúng chứng minh đây là giải pháp phù hợp.

## 21. Sao chép có chọn lọc và structural sharing

Giữa hai cực “dùng chung mọi thứ” và “deep copy mọi thứ”, còn lựa chọn **chỉ sao chép những vùng cần thay đổi**, giữ chung những phần được xem là bất biến.

### Ví dụ cập nhật một nhánh của cấu hình

```python
original = {
    "service": {"name": "catalog", "timeout": 5},
    "features": {"search": True, "recommend": False},
}

updated = {
    **original,
    "service": {
        **original["service"],
        "timeout": 10,
    },
}

print(original["service"]["timeout"])  # 5
print(updated["service"]["timeout"])   # 10
print(original["features"] is updated["features"])  # True
```

Ở đây:

- Dict ngoài của `updated` là object mới.
- Dict `service` là object mới để tách nhánh được sửa.
- Dict `features` **vẫn được chia sẻ**.

Thiết kế này an toàn với những thay đổi trên nhánh `service` đã tách, nhưng nếu người gọi sau đó làm `updated["features"]["search"] = False`, dữ liệu `original` cũng thay đổi.

### Structural sharing cần hợp đồng bất biến

Các **persistent data structures** thường dùng structural sharing có chủ ý: tạo phiên bản mới nhưng giữ lại các nút không thay đổi, theo quy tắc ngăn sửa tại chỗ những nút đã được chia sẻ.

Ví dụ một cây bất biến:

```text
Phiên bản cũ:            Phiên bản mới:

        R                       R'
       / \                     /  \
      A   B                   A    B'
         / \                      /  \
        C   D                    C    D'

A và C có thể được chia sẻ; các nút trên
đường cập nhật cần được tạo mới.
```

Với cấu trúc cây cân bằng có chiều cao `O(\log n)`, một cập nhật đơn lẻ có thể chỉ cần tạo `O(\log n)` nút mới trong những điều kiện phù hợp, thay vì chép `O(n)` nút. Chi phí cụ thể còn phụ thuộc loại cấu trúc và thao tác.

### Phân biệt với shallow copy thông thường

Shallow copy của một dict mutable **không biến những object lồng nhau thành bất biến**. Persistent structure có chủ đích sử dụng **quy tắc cập nhật tạo phiên bản mới** để giữ an toàn cho các node chia sẻ.

Nếu cần hai phiên bản có thể sửa độc lập từng object nội bộ theo kiểu imperative tùy ý, structural sharing không đáp ứng được trừ khi có cơ chế COW hoặc giới hạn thao tác đủ chặt.

## 22. Cách các kiểu tùy biến định nghĩa ngữ nghĩa copy

Không phải mọi class Python đều muốn được `deepcopy` theo hành vi mặc định.

Ví dụ một đối tượng `Document` có:

- `_sections`: dữ liệu nghiệp vụ có thể sửa, cần tách khi clone.
- `_repository`: một dịch vụ dùng chung/connection pool, **không được deep copy như dữ liệu**.

Có thể định nghĩa riêng `__copy__` và `__deepcopy__`.

```python
import copy


class Document:
    def __init__(self, sections: list[dict], repository) -> None:
        self._sections = sections
        self._repository = repository

    def __copy__(self):
        # Container sections mới, nhưng các dict phần tử còn chia sẻ.
        return type(self)(list(self._sections), self._repository)

    def __deepcopy__(self, memo):
        # Đăng ký bản sao vào memo trước khi đi qua object lồng.
        duplicate = type(self).__new__(type(self))
        memo[id(self)] = duplicate
        duplicate._sections = copy.deepcopy(self._sections, memo)
        duplicate._repository = self._repository
        return duplicate
```

Ở đây, “deep copy `Document`” được thiết kế để:

- Tách **dữ liệu `sections`**.
- Giữ chung **repository** vì đó là một phụ thuộc hạ tầng.
- Dùng cùng `memo` để giữ quan hệ aliasing và tránh vòng lặp đệ quy với những object liên quan được hỗ trợ.

### Đây là một quyết định nghiệp vụ, không phải deep copy tuyệt đối

Nếu chương trình tưởng rằng `copy.deepcopy(document)` làm bản sao tách hoàn toàn **mọi thứ**, nó có thể ngạc nhiên vì hai bản tài liệu vẫn gọi cùng repository. Nhưng việc copy một connection pool thường **không có ý nghĩa** như copy một list chứa nội dung.

Để tránh hiểu nhầm, API có thể công bố rõ:

```text
clone_document_data():
  - tạo bản sao độc lập của dữ liệu tài liệu;
  - tiếp tục chia sẻ repository;
  - không tạo giao dịch hoặc bản sao database.
```

### Cảnh báo về `__new__` và bất biến

Ví dụ dùng `__new__` để cấp instance trước khi đi qua dữ liệu lồng. Cách đó bỏ qua logic `__init__` thông thường và **người viết class phải tự đảm bảo mọi trường/bất biến được thiết lập đúng**. Các kiểu có slots, descriptor, tài nguyên C/native, subclass phức tạp hoặc constructor bắt buộc có thể cần cách xử lý khác.

### Những đối tượng không nên deep copy mù quáng

| Đối tượng | Vì sao cần hợp đồng riêng? |
| --- | --- |
| File handle | Có con trỏ vị trí đọc, quyền sở hữu descriptor và trạng thái OS |
| Socket/connection | Kết nối và trạng thái giao thức thuộc tài nguyên ngoài tiến trình |
| Lock/condition | Sao chép trạng thái khóa không tương đương tạo một đồng bộ mới |
| Thread/task | Vòng đời thực thi không thể được nhân bản như list dữ liệu |
| Database transaction | Gắn với phiên kết nối, tính nhất quán và hệ quản trị |
| Cache chia sẻ | Có thể cần giữ chung hoặc tạo cache mới với chính sách khác |
| Object chứa callback | Tính đúng tùy hàm được tham chiếu và ràng buộc môi trường |

Một chương trình có thể **không copy được** những object này hoặc có thể chỉ giữ chung tham chiếu. Cần quy định rõ mức sao chép được hỗ trợ.

## 23. Case study: chỉnh sửa giỏ hàng mà không làm hỏng dữ liệu gốc

Giả sử giao diện bán hàng đang hiển thị một giỏ hàng:

```python
cart = {
    "customer_id": "C-101",
    "lines": [
        {"sku": "BOOK", "quantity": 2, "unit_price_minor": 1200},
        {"sku": "PEN", "quantity": 3, "unit_price_minor": 200},
    ],
    "metadata": {"source": "web", "tags": ["new"]},
}
```

Người dùng muốn **thử tăng số lượng sách** rồi xem tổng tiền; nếu bấm “Hủy”, giỏ hàng gốc phải giữ nguyên.

### Phương án sai 1: chỉ gán tên

```python
draft = cart
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])  # 5
```

Không có bản sao. `draft` và `cart` là cùng dict ngoài.

### Phương án sai 2: shallow copy mỗi dict ngoài

```python
draft = cart.copy()
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])  # 5
```

Dict ngoài tách nhưng `lines` và các dict dòng hàng vẫn được chia sẻ. Đổi `draft["lines"] = []` sẽ không sửa `cart["lines"]`, nhưng đổi một trường trong dòng hàng thì có.

### Phương án đúng trong một mô hình đơn giản: deep copy dữ liệu

```python
import copy

draft = copy.deepcopy(cart)
draft["lines"][0]["quantity"] = 5

print(cart["lines"][0]["quantity"])   # 5 nếu cart đã bị sửa ở các bước trước
print(draft["lines"][0]["quantity"])  # 5
```

**Chú ý về trình tự ví dụ:** nếu thực sự chạy liên tiếp ba đoạn trên **cùng biến `cart`**, hai phương án sai đã làm `cart` đổi thành 5. `deepcopy` không thể quay lại trạng thái cũ trước khi lỗi xảy ra. Để so sánh độc lập, phải **khởi tạo lại dữ liệu gốc** trước mỗi phương án.

Với một `cart` mới ban đầu có sách số lượng 2:

```python
fresh_cart = {
    "lines": [{"sku": "BOOK", "quantity": 2}]
}

draft = copy.deepcopy(fresh_cart)
draft["lines"][0]["quantity"] = 5

assert fresh_cart["lines"][0]["quantity"] == 2
assert draft["lines"][0]["quantity"] == 5
```

Đây là bảo đảm mong muốn: sửa bản nháp không làm **object dữ liệu gốc trong bộ nhớ** thay đổi.

### Phương án tiết kiệm hơn: copy đúng đường dẫn cần cập nhật

Giả sử chỉ thay số lượng ở dòng đầu, không sửa `metadata`:

```python
fresh_cart = {
    "customer_id": "C-101",
    "lines": [
        {"sku": "BOOK", "quantity": 2, "unit_price_minor": 1200},
        {"sku": "PEN", "quantity": 3, "unit_price_minor": 200},
    ],
    "metadata": {"source": "web", "tags": ["new"]},
}

draft = {
    **fresh_cart,
    "lines": [
        {**fresh_cart["lines"][0], "quantity": 5},
        *fresh_cart["lines"][1:],
    ],
}

assert draft is not fresh_cart
assert draft["lines"] is not fresh_cart["lines"]
assert draft["lines"][0] is not fresh_cart["lines"][0]
assert draft["lines"][1] is fresh_cart["lines"][1]
assert draft["metadata"] is fresh_cart["metadata"]
```

Ở cách này, phần dòng đầu được tạo object mới; những dòng khác và metadata được **dùng chung có chủ ý**. Nếu sau đó muốn sửa `tags` hoặc dòng thứ hai, cần tiếp tục tách nhánh tương ứng trước khi ghi.

### Vấn đề khi lưu vào database

Ngay cả một bản nháp đã deep copy **không tự làm việc lưu an toàn** nếu hai khách/nhân viên cùng sửa một đơn trong database:

1. A đọc đơn phiên bản 5.
2. B đọc đơn phiên bản 5.
3. A lưu phiên bản 6.
4. B lưu đè dữ liệu từ phiên bản 5, làm mất chỉnh sửa của A.

Đây là **lost update** ở tầng lưu trữ. Một thiết kế thực tế có thể dùng cột `version` và optimistic concurrency control:

```sql
UPDATE carts
SET payload = :new_payload, version = version + 1
WHERE cart_id = :cart_id AND version = :expected_version;
```

Sau câu lệnh, ứng dụng kiểm tra **số hàng thực sự được cập nhật**: bằng 1 nghĩa là có bản phù hợp phiên bản kỳ vọng (dưới những điều kiện transaction/driver thích hợp), bằng 0 có thể là dữ liệu đã đổi hoặc không tồn tại. Không nên bỏ qua sự khác nhau này.

**Bài học:** deep copy giải quyết **độc lập của bản nháp trong bộ nhớ**, còn chống ghi đè trong database cần **kiểm soát phiên bản/giao dịch**.

## 24. Tác động của sao chép tới module, cache, mạng và cơ sở dữ liệu

### 24.1. Ranh giới module và hợp đồng sở hữu

Một API có thể ghi:

```text
get_config() -> Config
```

Nhưng người dùng cần biết `Config` trả về là:

- Tham chiếu tới cấu hình toàn cục dùng chung?
- Shallow copy của container?
- Deep copy của những trường mutable?
- Snapshot bất biến?
- Một view gắn với tài nguyên?

Nếu API không công bố mức độ chia sẻ, bên gọi có thể **sửa cấu hình toàn hệ thống** chỉ vì tưởng rằng dữ liệu nhận về là bản của mình.

Một giao diện rõ hơn có thể là:

```text
get_config_snapshot() -> ImmutableConfig
update_config(command) -> Result
```

Nó tách **thao tác đọc phiên bản** khỏi **thao tác cập nhật có kiểm soát**. Độ độc lập của snapshot và cách xử lý cạnh tranh vẫn cần được định nghĩa, không chỉ đổi tên hàm.

### 24.2. Cache và các object dùng chung

Một cache có thể chứa đối tượng `Profile`. Nếu trả trực tiếp tham chiếu mutable cho mọi request:

```python
cached = {"id": "U1", "preferences": {"theme": "light"}}

request_a = cached
request_b = cached

request_a["preferences"]["theme"] = "dark"
print(request_b["preferences"]["theme"])  # dark
```

Một request đã sửa **đối tượng cache** dùng chung; các request khác nhìn thấy thay đổi không được cập nhật qua cơ chế cache.

Các lựa chọn:

1. Cache chỉ lưu **giá trị bất biến**.
2. Trả **bản sao phòng vệ** theo mức độ cần thiết.
3. Công bố API cache trả object chỉ đọc/snapshot có phiên bản.
4. Cấm sửa trực tiếp; thay bằng thao tác cập nhật qua một thành phần duy nhất.

Mỗi lựa chọn có chi phí CPU, RAM và sự phức tạp khác nhau.

### 24.3. Mạng: serialization thường tạo giá trị theo định dạng

Khi gửi dữ liệu qua HTTP dưới dạng JSON, bên nhận thường phân tích dữ liệu thành **các object trong tiến trình khác**. Nó không giữ địa chỉ con trỏ trong bộ nhớ của tiến trình gửi.

Ví dụ:

```text
Process A:
  object -> JSON bytes -> network

Process B:
  JSON bytes -> object mới theo parser của B
```

Nhưng điều đó không có nghĩa mọi kiểu nghiệp vụ hoặc quan hệ aliasing được giữ. JSON không biểu diễn đồ thị object với tham chiếu chia sẻ một cách trực tiếp theo chuẩn cơ bản; hai nơi trỏ tới một object ở bên gửi có thể trở thành hai object độc lập hoặc phải được mã hóa bằng **ID tham chiếu riêng**.

Đối với đồ thị, giao thức có thể dùng:

```json
{
  "nodes": [{"id": "N1", "name": "Lan"}],
  "left_id": "N1",
  "right_id": "N1"
}
```

Bên nhận có thể khôi phục quan hệ “hai cạnh tới cùng một node” dựa trên ID `N1`, thay vì dựa vào địa chỉ bộ nhớ của bên gửi.

### 24.4. Database snapshot không đồng nghĩa deep copy object

Một cơ sở dữ liệu có thể sử dụng **MVCC (Multi-Version Concurrency Control)** để các giao dịch đọc những phiên bản dữ liệu phù hợp mức cô lập. Một truy vấn lấy dữ liệu theo snapshot không nhất thiết tạo **bản sao sâu của mọi object** trong bộ nhớ ứng dụng; nó là một cơ chế nhất quán và quản lý phiên bản ở tầng database.

Tương tự, **backup/snapshot lưu trữ** có thể dùng COW hoặc block-level snapshot, với tiêu chí khôi phục và nhất quán khác một `copy.deepcopy` của Python.

Khi nói “sao chép dữ liệu”, luôn hỏi:

- **Cấp độ:** object, vùng RAM, trang ảo, dòng SQL, bản ghi file hay block lưu trữ?
- **Mục tiêu:** tránh aliasing, khôi phục, lưu lịch sử, gửi qua mạng hay chạy song song?
- **Thời điểm nhất quán:** các thay đổi đồng thời được nhìn thấy theo quy tắc nào?
- **Độ bền:** bản sao chỉ nằm trong RAM hay vẫn còn sau khi tắt tiến trình?

## 25. Quy trình chọn chiến lược sao chép phù hợp

Thay vì chọn deep copy theo phản xạ, hãy quyết định theo **điều mà phần mềm cần bảo đảm**.

```mermaid
flowchart TD
    A["Có cần một trạng thái khác độc lập không?"] -->|Không| B["Dùng chung theo hợp đồng sở hữu"]
    A -->|Có| C{"Phần dữ liệu sẽ bị sửa?"}
    C -->|"Chỉ container ngoài"| D["Shallow copy có thể đủ"]
    C -->|"Một vài nhánh"| E["Copy đúng đường cập nhật + bất biến phần chia sẻ"]
    C -->|"Nhiều nhánh mutable bất kỳ"| F["Deep copy hoặc thiết kế clone chuyên biệt"]
    D --> G{"Có ghi đồng thời không?"}
    E --> G
    F --> G
    B --> G
    G -->|Có| H["Bổ sung lock / version / transaction"]
    G -->|Không| I["Kiểm thử bất biến và đo chi phí"]
    H --> I
    I --> J["Công bố mức chia sẻ và quyền sở hữu trong API"]
```

### Bước 1 — Viết hậu điều kiện về dữ liệu gốc

Ví dụ:

> “Sau khi thử sửa một bản nháp, trạng thái của đơn hàng gốc phải giữ nguyên ngay cả khi sửa sâu vào `lines[i].discount`.”

Điều này khác mục tiêu chỉ “thêm một phần tử vào danh sách ngoài mà không sửa danh sách gốc”.

### Bước 2 — Vẽ những đường tham chiếu mutable

Đánh dấu:

- Container ngoài.
- List/dict/object lồng nhau.
- Object được dùng chung ở nhiều nhánh.
- Cache, connection, lock hoặc tài nguyên không nên sao chép.
- Những tham chiếu vẫn thuộc bên ngoài cấu trúc đang copy.

Nếu chỉ có giá trị bất biến ở bên trong, **shallow copy có thể là đủ**. Nếu nhiều lớp mutable được sửa độc lập, cần giải pháp sâu hơn.

### Bước 3 — Chọn đúng cơ chế

- **Không copy:** khi chia sẻ là chủ ý và mọi bên tuân hợp đồng.
- **Shallow copy:** khi chỉ thay container ngoài hoặc phần tử bất biến.
- **Selective/path copy:** khi chỉ thay vài nhánh và phần còn lại được xem bất biến/chỉ đọc.
- **Deep copy:** khi cần tách nhiều cấu trúc mutable hỗ trợ việc clone.
- **COW/persistent structure:** khi cần nhiều phiên bản nhưng chỉ ít thay đổi.
- **Move/ownership transfer:** khi một bên không còn dùng dữ liệu sau khi chuyển quyền.
- **Serialization/DTO:** khi chuyển dữ liệu qua ranh giới tiến trình/hệ thống.

### Bước 4 — Xử lý tài nguyên và đồng thời riêng

Đừng cố deep copy lock/socket/transaction. Hãy quyết định **giữ chung, tạo tài nguyên mới hoặc bỏ khỏi bản sao** theo hợp đồng. Nếu có ghi đồng thời, thêm cơ chế snapshot nhất quán hoặc khóa; nếu có lưu database, dùng version/transaction theo yêu cầu.

### Bước 5 — Kiểm thử và đo

Kiểm tra:

1. Bản sao có giữ **giá trị ban đầu** đúng không?
2. Container ngoài có **danh tính** khác đúng kỳ vọng không?
3. Object lồng cần tách có thực sự **khác danh tính** không?
4. Các phần cố ý chia sẻ có vẫn **cùng danh tính** không?
5. Sửa bản sao có làm bản gốc thay đổi không?
6. Chu trình, aliasing lặp hoặc object đặc biệt được xử lý thế nào?
7. Khi lỗi cấp phát/copy, trạng thái và tài nguyên có được giữ an toàn không?
8. RAM đỉnh và độ trễ có phù hợp với kích thước dữ liệu thực tế không?

**Kết quả đúng** và **chi phí phù hợp** là hai mục tiêu cần xác nhận cùng nhau.

## 26. Những nhầm lẫn dễ làm hỏng dữ liệu

### “Gán `b = a` là sao chép”

Không đúng với những object Python thông thường: `b` chỉ có thêm một đường tham chiếu tới object. Cần kiểm tra ngữ nghĩa phép gán theo **ngôn ngữ và kiểu dữ liệu cụ thể**, đặc biệt trong C/C++ và Rust.

### “Shallow copy không cho hai danh sách ảnh hưởng nhau”

Chỉ đúng với việc **sửa container ngoài** của những trường hợp thông thường. Các list/dict/object bên trong vẫn có thể được chia sẻ.

### “Deep copy làm mọi đường tham chiếu độc lập”

Không. Một đồ thị gốc có hai nhánh cùng trỏ một object có thể được deep copy thành đồ thị mới **vẫn giữ hai nhánh trỏ cùng object mới**, nhờ memo.

### “Deep copy có nghĩa mọi đối tượng đều có địa chỉ khác”

Không. Giá trị bất biến có thể được dùng lại; tài nguyên và kiểu tùy biến có ngữ nghĩa clone riêng. Điều cần xét là **những phần mutable nào phải độc lập**.

### “`copy.deepcopy` có thể clone mọi thứ”

Không. File handle, lock, kết nối, callback và những object native có thể không hỗ trợ hoặc cần chính sách riêng.

### “Deep copy là rollback”

Không. Deep copy tạo ảnh từ **trạng thái hiện tại**. Nếu bản gốc đã bị sửa do aliasing, deep copy sau đó không khôi phục trạng thái cũ. Rollback cần lưu phiên bản trước, transaction hoặc cơ chế lịch sử riêng.

### “`[[0] * M] * N` tạo N hàng độc lập”

Không. Nó có thể tạo `N` tham chiếu tới **cùng một list hàng**. Khi sửa một ô của hàng, các vị trí khác cũng quan sát thay đổi.

### “Tuple hoặc frozen dataclass luôn bất biến sâu”

Không. Container bên ngoài có thể không sửa được, nhưng object mutable bên trong vẫn có thể đổi.

### “Cứ dùng `copy.deepcopy` là thiết kế API tốt”

Không. Nó có thể che giấu hợp đồng sở hữu chưa rõ, tạo nhiều bản sao lớn và làm tăng RAM/độ trễ. Có bài toán chỉ cần copy một nhánh hoặc chọn cấu trúc bất biến.

### “Đổi object qua một tên khác là sửa object cũ”

Không. `name = other_object` thường chỉ đổi **ràng buộc tên**. `name.attr = ...` hoặc `name.append(...)` mới là thao tác có thể thay đổi object mà tên đang trỏ tới.

### “Một view của array giống một bản sao”

Không. Một view có thể ghi trực tiếp vào payload của mảng gốc. Quy tắc còn tùy container, chẳng hạn `list` slicing và NumPy basic slicing có hành vi khác nhau.

### “`NewType`, `Protocol` hoặc type hint tự giải quyết aliasing”

Không. Type hint thông thường mô tả những thao tác có thể dùng và kiểu giá trị, không tự tạo object mới hoặc quản lý độc quyền quyền ghi. Ownership type system có những bảo đảm mạnh hơn ở ngôn ngữ phù hợp.

### “Sao chép giá trị đồng nghĩa an toàn nhiều luồng”

Không. Tạo snapshot khi bên khác đang sửa có thể đọc trạng thái không nhất quán; thao tác cập nhật nhiều bước vẫn cần đồng bộ hoặc giao dịch.

### “COW có sẵn cho mọi object có nhiều tham chiếu”

Không. COW phải được cài đặt ở tầng cụ thể như bộ nhớ ảo hoặc persistent container; một list Python dùng chung không tự tách khi có ghi.

### “Serialization giống deepcopy”

Không. Serialization tạo một biểu diễn để lưu/truyền; nó có thể không giữ kiểu, chu trình, identity, object đặc biệt hoặc kết nối.

### “Sao chép một object database nghĩa là đã có backup”

Không. Một object trong RAM có thể chỉ giữ khóa và dữ liệu đọc tại một thời điểm. Backup cần bảo đảm **độ bền, tính đầy đủ, chính sách khôi phục và tính nhất quán** ở cấp lưu trữ.

### “Chỉ cần thấy `a == b` là đã tách bộ nhớ”

Không. Hai giá trị bằng nhau có thể chính là cùng object. Muốn kiểm tra object identity trong Python dùng `is`; sau đó cần kiểm tra **các nút con** tùy mục tiêu.

### “Copy shallow luôn `O(1)` vì không copy sâu”

Không. Shallow copy một danh sách có `n` phần tử thường phải tạo vùng chứa và sao chép `n` tham chiếu, tức `O(n)` theo mô hình thông thường.

### “Đã clone xong thì dữ liệu mới có cùng bảo đảm an ninh”

Không tự động. Bản sao có thể được đặt ở nơi ít bảo vệ hơn, sống lâu hơn hoặc được log/dump. Chính sách quyền và vòng đời dữ liệu cần bao trùm **mọi bản sao**.

### “Một shared_ptr đã làm object đích an toàn đồng thời”

Không. Số lượng chủ sở hữu được quản lý an toàn không tự bảo vệ **các trường mutable trong object được trỏ tới** khỏi race.

## 27. Bài tập thực hành

Với mỗi bài, hãy dự đoán **giá trị**, **danh tính** và **đối tượng mutable nào còn chia sẻ**. Khi có yêu cầu hiệu năng hay đồng thời, nêu các giả định thay vì kết luận tốc độ tuyệt đối.

**Bài 1 — Gán tên.** Trong Python:

```python
a = [1, 2]
b = a
b.append(3)
```

`a` là gì? `a is b` có giá trị nào?

**Bài 2 — Bằng nhau và danh tính.** Cho `a = [1,2]` và `b = [1,2]` được tạo bằng hai literal riêng. `a == b` và `a is b` bằng gì?

**Bài 3 — Shallow copy của list lồng.** Cho `a = [[1], [2]]` và `b = a.copy()`. Sau `b.append([3])`, chiều dài của `a` và `b` là bao nhiêu? Sau `b[0].append(9)`, `a[0]` là gì?

**Bài 4 — Gán lại phần tử.** Tiếp tục từ đầu với `a = [[1],[2]]` và `b = a.copy()`. Sau `b[0] = [7]`, `a[0]` bằng gì? `b[0]` có cùng danh tính với `a[0]` không?

**Bài 5 — Deep copy dict lồng.** Cho `a = {"x": {"count": 1}}` và `b = copy.deepcopy(a)`. Sau `b["x"]["count"] = 8`, `a["x"]["count"]` là bao nhiêu?

**Bài 6 — Tham chiếu lặp.** Cho `shared = []`; `a = [shared, shared]`; `b = copy.deepcopy(a)`. `b[0] is b[1]` và `b[0] is shared` bằng gì? Vì sao?

**Bài 7 — Chu trình.** Cho `a = []`; `a.append(a)`; `b = copy.deepcopy(a)`. `b[0] is b` và `b is a` bằng gì?

**Bài 8 — Ma trận.** Với `m = [[0]*2]*3`, thực hiện `m[1][0] = 5`. Kết quả `m` là gì? Viết một dòng Python tạo ba hàng độc lập.

**Bài 9 — Tham số mặc định.** Hàm `def add(x, items=[]): items.append(x); return items` được gọi `add(1)` rồi `add(2)`. Hai kết quả là gì, và vì sao?

**Bài 10 — Tuple lồng.** Cho `inner = {"n": 1}`, `outer = (inner,)`. `outer[0]["n"] = 2` có hợp lệ không? Có phải `outer` là tuple mutable không?

**Bài 11 — JavaScript spread.** Với `a = { profile: { name: "Lan" } }` và `b = {...a}`, sau `b.profile.name = "Minh"` thì `a.profile.name` là gì?

**Bài 12 — `structuredClone`.** Nếu một object có hai thuộc tính `left` và `right` cùng trỏ tới một object con, `structuredClone` trên môi trường hỗ trợ sẽ giữ quan hệ `clone.left === clone.right` không? Object con của clone có còn là object gốc không?

**Bài 13 — C và con trỏ.** Hai struct có trường `int *p`. Sau `b = a` và `*b.p = 9`, vì sao `*a.p` cũng có thể là 9? Khi nào giải phóng hai con trỏ có nguy cơ double free?

**Bài 14 — C++ shared_ptr.** Sao chép một `std::vector<std::shared_ptr<Item>>` có deep-copy từng `Item` không? Giải thích.

**Bài 15 — Rust clone.** Phân biệt `Vec<i32>::clone` và `Arc<T>::clone` theo quyền sở hữu dữ liệu được tạo mới/chia sẻ.

**Bài 16 — NumPy view.** Cho `a=np.array([1,2,3])`, `b=a[1:]` rồi `b[0]=9`. `a` là gì? Muốn tách payload ở phần chọn này, làm thế nào?

**Bài 17 — Chi phí.** Một list Python có một triệu tham chiếu. Sao chép nông `list.copy()` có thời gian `O(1)` hay `O(n)` theo số phần tử? Deep copy một đồ thị có thể tốn thêm những khoản nào?

**Bài 18 — Sao chép có chọn lọc.** Một dict chứa `settings` và `cache`, cả hai là dict mutable. Bạn chỉ cần đổi `settings["timeout"]` ở phiên bản mới, trong khi `cache` được quy định là chỉ đọc. Nên dùng copy mức nào và cần bảo đảm thêm điều gì?

**Bài 19 — Defensive copy.** Một class nhận list endpoint rồi lưu trực tiếp tham chiếu. Người gọi thay list sau đó. Hậu quả gì? Với phần tử chuỗi bất biến, đưa ra một cách lưu phòng vệ.

**Bài 20 — Snapshot đồng thời.** Một thread đang thay hai trường của object, thread khác gọi `copy.deepcopy` cùng lúc không dùng lock. Có thể khẳng định bản sao chứa trạng thái nhất quán không? Nêu ít nhất hai biện pháp.

**Bài 21 — Cache.** Hai request nhận tham chiếu trực tiếp tới cùng dict trong cache. Một request sửa nested dict. Request kia nhìn thấy gì, và nên đổi hợp đồng cache ra sao?

**Bài 22 — Database.** Hai người cùng đọc phiên bản 4 của bản ghi, rồi đều sửa và lưu. Deep copy bản nháp của từng người có ngăn mất cập nhật không? Một cơ chế kiểm soát thích hợp là gì?

**Bài 23 — JSON.** Tại sao `JSON.parse(JSON.stringify(obj))` không phải deep copy tổng quát cho object JavaScript chứa `Date`, `undefined`, function hoặc chu trình?

**Bài 24 — Vòng đời tài nguyên.** Một class chứa `sections` (list mutable) và `connection` (socket mở). Một thao tác `clone` nên làm gì với hai trường này? Trả lời theo hợp đồng, không mặc định clone socket.

**Bài 25 — COW.** Một snapshot COW ban đầu rẻ nhưng sau đó ghi hầu hết các trang dữ liệu. Vì sao RAM/chi phí cuối cùng có thể tăng đáng kể? COW có tự áp dụng với list Python chia sẻ bằng phép gán không?

**Bài 26 — Thiết kế hệ thống.** API trả cấu hình ứng dụng cho nhiều plugin. Bạn cần cho phép plugin đọc nhưng không làm thay đổi cấu hình toàn cục, dữ liệu có thể gồm dict lồng và list. Đề xuất giao diện, chiến lược sao chép/immutable và một bộ test xác nhận ranh giới.

## 28. Đáp án và giải thích

### Bài 1 — Gán tên

`a` trở thành `[1, 2, 3]` và `a is b` là **True**. `a` và `b` cùng trỏ một list; `append` sửa list đó tại chỗ.

### Bài 2 — Bằng nhau và danh tính

`a == b` là **True**, vì hai list chứa cùng giá trị theo thứ tự. `a is b` là **False**, vì chúng được tạo thành hai list riêng trong ví dụ. Không được dùng `==` để xác nhận có chia sẻ object hay không.

### Bài 3 — Shallow copy list lồng

Sau `b.append([3])`, `len(a)=2`, `len(b)=3`. Sau `b[0].append(9)`, `a[0] == [1,9]` vì hai container ngoài vẫn trỏ tới cùng list trong.

### Bài 4 — Gán lại phần tử

`a[0] == [1]`; `b[0] == [7]`. `b[0] is a[0]` là **False**. Thao tác gán chỉ thay tham chiếu trong container ngoài `b`, không sửa list ban đầu được `a` giữ.

### Bài 5 — Deep copy dict lồng

`a["x"]["count"]` vẫn là **1**. Trong đồ thị dict/list đơn giản này, `deepcopy` tạo dict ngoài mới và dict `x` mới; sửa dict con trong bản sao không ảnh hưởng bản gốc.

### Bài 6 — Giữ aliasing nội bộ

`b[0] is b[1]` là **True**, `b[0] is shared` là **False**. `deepcopy` tạo một bản mới của list `shared` và dùng memo để **tái sử dụng cùng bản mới** ở cả hai vị trí trong đồ thị clone.

### Bài 7 — Chu trình

`b[0] is b` là **True** và `b is a` là **False**. Chu trình của đồ thị gốc được bảo toàn trong bản copy nhờ memo.

### Bài 8 — Ma trận

Kết quả là:

```python
[[5, 0], [5, 0], [5, 0]]
```

Vì cả ba vị trí ở list ngoài tham chiếu một hàng. Để tạo hàng độc lập:

```python
m = [[0] * 2 for _ in range(3)]
```

### Bài 9 — Tham số mặc định mutable

Lần đầu trả list `[1]`; lần thứ hai trả **chính list ấy** lúc này có `[1,2]`. Lưu ý nếu giữ biến `first_result = add(1)`, sau lần gọi thứ hai thì `first_result` cũng hiển thị `[1,2]`. Điều này là hệ quả của việc **cùng tham chiếu list mặc định**. Dùng `None` làm mặc định rồi tạo list mới khi cần.

### Bài 10 — Tuple chứa dict mutable

`outer[0]["n"] = 2` **hợp lệ** vì nó sửa dict con. `outer` vẫn là tuple và không thể gán lại chính ô `outer[0]` bằng cách thông thường. Đây là **bất biến nông**, không phải bất biến sâu.

### Bài 11 — JavaScript spread

`a.profile.name` trở thành **"Minh"** vì spread chỉ tạo object ngoài mới; `b.profile` và `a.profile` vẫn trỏ cùng object `profile`.

### Bài 12 — Structured clone và tham chiếu lặp

Trong ví dụ object plain được thuật toán hỗ trợ, `clone.left === clone.right` là **true**, vì quan hệ hai đường dẫn tới cùng object con được bảo toàn. `clone.left !== source.left` cũng là **true**, vì bản con clone đã tách khỏi object gốc.

### Bài 13 — Struct chứa con trỏ

Gán struct sao chép giá trị **con trỏ**, do đó `a.p` và `b.p` cùng địa chỉ; ghi qua một con trỏ sẽ được quan sát qua con trỏ kia nếu vùng nhớ hợp lệ. Nếu vùng ấy do `malloc` cấp và mỗi struct đều `free` cùng địa chỉ, sẽ xảy ra double free và hành vi không xác định.

### Bài 14 — C++ shared_ptr

Sao chép vector tạo container mới với các bản `shared_ptr` sao chép; chúng vẫn **cùng sở hữu từng `Item`**. Không deep-copy các `Item` mặc định. Muốn tạo `Item` độc lập cần clone/dựng các object mới theo quy tắc kiểu.

### Bài 15 — Rust clone

`Vec<i32>::clone` tạo vector có vùng phần tử riêng và copy/clone các `i32`; sửa phần tử `b` không ảnh hưởng `a`. `Arc<T>::clone` tăng số chủ sở hữu của cùng allocation, không clone `T` ở bên trong. Cần phân biệt **clone một giá trị** với **chia sẻ một tài nguyên có đếm tham chiếu**.

### Bài 16 — NumPy view

Sau `b = a[1:]` và `b[0] = 9`, mảng `a` là `[1,9,3]` vì basic slice là view trong ví dụ. Muốn tách payload, dùng `b = a[1:].copy()` **trước khi sửa**.

### Bài 17 — Chi phí

Shallow copy một list có một triệu tham chiếu thường là **`O(n)`** theo số phần tử, không phải `O(1)`. Deep copy có thể phát sinh cấp phát cho container/nút con, duyệt đồ thị, memo, sao chép payload, GC và bộ nhớ đỉnh tăng.

### Bài 18 — Sao chép có chọn lọc

Có thể tạo dict ngoài mới và dict `settings` mới, rồi sửa `timeout` ở bản settings mới; `cache` tiếp tục chia sẻ nếu được **quy định là chỉ đọc/immutable trong thời gian liên quan**. Cần bảo đảm không có đường nào sửa `cache`, hoặc dùng cấu trúc bất biến/cơ chế COW phù hợp.

### Bài 19 — Defensive copy

Nếu class lưu trực tiếp list, người gọi gọi `append`/`remove` sau khi khởi tạo sẽ làm trạng thái class thay đổi ngoài API. Với endpoint là `str` bất biến, có thể lưu `tuple(endpoints)` và chỉ cho đọc tuple, sau khi đã xác thực endpoint.

### Bài 20 — Snapshot đồng thời

**Không thể khẳng định** snapshot nhất quán khi copy có thể xen kẽ với ghi. Có thể giữ lock chung trong cả thao tác update và snapshot, hoặc dùng phiên bản bất biến được công bố nguyên tử theo cơ chế phù hợp, hoặc transaction/MVCC nếu dữ liệu nằm trong database.

### Bài 21 — Cache dùng chung

Request kia nhìn thấy thay đổi ở dict lồng vì cả hai cùng tham chiếu object cache. Có thể trả snapshot bất biến, defensive copy, hoặc cấm sửa dữ liệu nhận được và buộc cập nhật qua API có kiểm soát phiên bản. Phải công bố chính xác **mức độ chia sẻ và quyền ghi**.

### Bài 22 — Database

Deep copy bản nháp không tránh được lost update khi cả hai người lưu từ cùng phiên bản. Dùng **optimistic concurrency control** với `version` ở điều kiện cập nhật và kiểm tra affected rows, hoặc transaction/locking phù hợp.

### Bài 23 — JSON round-trip

Nó có thể chuyển `Date` thành chuỗi, bỏ thuộc tính `undefined`, không mã hóa function như dữ liệu JSON thông thường và lỗi với chu trình; còn có giới hạn với một số giá trị khác. Vì thế nó không bảo toàn **kiểu, danh tính và đồ thị** trong mọi trường hợp.

### Bài 24 — Dữ liệu và tài nguyên

Có thể **clone `sections` theo mức độc lập yêu cầu** nhưng giữ chung `connection` với quy tắc rõ hoặc tạo kết nối mới thông qua factory nếu nghiệp vụ cần. Không tự deep-copy socket. API phải mô tả ai sở hữu, ai đóng, có được dùng đồng thời không và điều gì xảy ra khi kết nối hỏng.

### Bài 25 — Copy-on-write

Nếu cuối cùng ghi phần lớn trang/block đã chia sẻ, cơ chế COW sẽ phải tạo thêm nhiều bản riêng; RAM và chi phí copy tích lũy có thể gần với hoặc vượt kỳ vọng so với copy ngay tùy metadata/chiến lược. Gán hai tên cùng một list Python **không tự kích hoạt COW** khi list được sửa.

### Bài 26 — API cho plugin

Một phương án:

1. Giao diện `get_config_snapshot()` trả cấu trúc **bất biến sâu**/DTO chỉ đọc đã được validation.
2. Dữ liệu snapshot được tạo dưới cơ chế nhất quán phù hợp; có thể dùng deep copy rồi đóng băng cấu trúc, hoặc dùng persistent data structure/phiên bản bất biến.
3. Plugin không có API sửa object gốc; thay đổi cấu hình qua `request_config_update(command)` với phân quyền và kiểm tra nghiệp vụ.

Test:

- Snapshot có giá trị đúng ở thời điểm định nghĩa.
- Không thể sửa container ngoài bằng cách dùng API thông thường.
- Không thể sửa nested list/dict dẫn tới thay đổi cấu hình toàn cục.
- Một plugin tạo snapshot mới không làm đổi snapshot cũ.
- Update hợp lệ của hệ thống có phiên bản và xử lý đồng thời đúng quy tắc.

Nếu chỉ trả `tuple` chứa dict, thử sửa dict con sẽ cho thấy **chưa đạt bất biến sâu**. Nếu chỉ trả deep copy, plugin có thể sửa **bản riêng** nhưng không tác động gốc — điều này cũng có thể phù hợp nếu hợp đồng cho phép bản nháp độc lập.

## 29. Bộ kiểm tra nhỏ trước khi công bố API sao chép

Một cách thử hiệu quả là kiểm tra **cả giá trị và danh tính** sau khi tạo bản copy. Đoạn mã sau dùng cấu trúc có hai nhánh cùng tham chiếu đến một object mutable:

```python
import copy


def check_shallow_and_deep_copy() -> None:
    shared = {"score": [10, 20]}
    original = {"left": shared, "right": shared}

    shallow = copy.copy(original)
    deep = copy.deepcopy(original)

    # Container ngoài của cả hai bản sao đều khác bản gốc.
    assert shallow is not original
    assert deep is not original

    # Bản nông giữ các tham chiếu tới dict con.
    assert shallow["left"] is original["left"]
    assert shallow["right"] is original["right"]

    # Bản sâu tạo dict con khác nhưng giữ aliasing nội bộ.
    assert deep["left"] is not original["left"]
    assert deep["left"] is deep["right"]
    assert deep["left"]["score"] is not original["left"]["score"]

    # Sửa deep copy không đụng bản gốc.
    deep["left"]["score"][0] = 99
    assert original["left"]["score"] == [10, 20]

    # Sửa qua shallow copy tác động object con dùng chung.
    shallow["left"]["score"][0] = 77
    assert original["right"]["score"][0] == 77
    assert deep["right"]["score"][0] == 99


check_shallow_and_deep_copy()
```

Bộ test này chỉ xác nhận hành vi với **dict/list/int thông thường** theo ngữ nghĩa Python. Nó không chứng minh rằng `deepcopy` của một class có socket, lock hoặc cơ chế tùy biến tạo bản sao độc lập theo mọi khía cạnh.

### Tư duy kiểm thử theo hợp đồng

Khi một API hứa rằng `clone()` trả “bản sao độc lập”, hãy viết cụ thể:

- Độc lập của **container ngoài**, hay của **mọi đối tượng lồng mutable**?
- Có giữ **quan hệ aliasing nội bộ** của đồ thị hay không?
- Có giữ chung **cache, connection, callback hoặc tài nguyên dùng chung** không?
- Kết quả có mang **cùng kiểu, cùng schema và cùng giá trị ban đầu** không?
- Khi tạo clone lỗi giữa chừng, có **dọn bộ nhớ/tài nguyên** hoặc giữ được trạng thái gốc không?
- Có phải một **snapshot nhất quán** khi đang có tác vụ ghi đồng thời không?

Một hợp đồng không thể kiểm thử rõ thường là dấu hiệu rằng từ “copy” đang được dùng **quá mơ hồ**.

## 30. Checklist lựa chọn mức sao chép và quản lý dữ liệu dùng chung

Trước khi viết `copy`, `deepcopy` hoặc truyền object cho một component khác, hãy tự hỏi:

1. **Dữ liệu thật nằm ở đâu?** Trong object Python, vùng nhớ C, NumPy array, cache, database, file hay bộ nhớ chia sẻ?
2. **Đang gán tên, tạo container mới, clone payload hay chuyển quyền sở hữu?** Không suy nghĩa từ cú pháp một cách máy móc.
3. **Có những object mutable nào?** List, dict, class instance, buffer, socket, connection?
4. **Có bao nhiêu đường tham chiếu tới chúng?** Hai khóa có đang trỏ cùng object? Có tham chiếu từ bên ngoài đồ thị?
5. **Chỉ sửa container ngoài hay sửa sâu vào phần tử?** Điều này quyết định shallow copy có đủ hay không.
6. **Có chu trình hoặc aliasing lặp không?** Thuật toán clone có memo và giữ quan hệ đồng nhất mong muốn không?
7. **Có thành phần không copy được không?** Lock, thread, file, network handle, transaction, callback?
8. **Ai được quyền sửa dữ liệu sau khi copy?** Có chính sách ownership/chỉ đọc rõ ràng không?
9. **Bản sao có cần giữ nguyên schema, kiểu hoặc prototype?** Serialization và structured clone có đáp ứng không?
10. **Có thể dùng giá trị bất biến thay vì copy liên tục không?** Cần bất biến nông hay sâu?
11. **Có thể chỉ copy nhánh được sửa không?** Structural sharing hoặc COW có phù hợp với mô hình cập nhật?
12. **Có nhiều luồng/process cùng ghi không?** Copy có cần lock, version check hay transaction để tạo snapshot nhất quán?
13. **Dữ liệu có thuộc cache dùng chung không?** API có trả thẳng object mutable cho mọi người dùng không?
14. **Có nguy cơ lost update ở database không?** Deep copy bản nháp không thay optimistic locking hoặc transaction.
15. **Sao chép có tạo thêm nơi chứa dữ liệu nhạy cảm không?** Chính sách quyền truy cập và vòng đời có bao phủ các bản copy?
16. **Thao tác copy lớn đến đâu?** Chi phí `O(n)`/`O(V+E+B)` và số lượng cấp phát có phù hợp giới hạn thời gian/RAM?
17. **Bộ nhớ đỉnh có vượt ngân sách không?** Có phải giữ cả bản cũ và bản mới trong lúc tạo clone?
18. **Đã kiểm tra bằng `==` và `is` đúng mục đích chưa?** Bằng giá trị không chứng minh độc lập về danh tính.
19. **Đã có test sửa sâu, chu trình và trường hợp lỗi chưa?** Ít nhất test những nhánh mutable mà API hứa tách.
20. **Đã đo và mô tả rõ hợp đồng sao chép chưa?** Người dùng có biết những phần còn chia sẻ và khi nào dữ liệu thay đổi?

### Bảng ghi nhớ

| Phương án | Được tạo mới | Được giữ chung | Dùng khi |
| --- | --- | --- | --- |
| Gán tham chiếu | Không nhất thiết tạo dữ liệu mới | Cùng object | Muốn chủ động chia sẻ/truy cập chung |
| Shallow copy | Container/top-level theo kiểu | Những object con được tham chiếu | Chỉ sửa container ngoài hoặc các phần tử bất biến |
| Deep copy | Các thành phần được thuật toán/kiểu hỗ trợ clone đệ quy | Có thể giữ chung bất biến/tài nguyên theo hợp đồng; aliasing nội bộ trong bản clone | Cần tách nhiều nhánh mutable |
| Selective copy | Những nhánh trên đường cập nhật | Nhánh không sửa | Bản nháp/snapshot có cập nhật cục bộ, dữ liệu khác chỉ đọc |
| Copy-on-write | Ban đầu thường ít, sau ghi tạo block riêng | Block chưa ghi | Nhiều bản đọc, ít thay đổi |
| Immutable/persistent state | Trạng thái phiên bản mới theo quy tắc | Các nút bất biến được chia sẻ | Lịch sử, undo, đọc đồng thời và state management |
| Move/transfer | Có thể không copy payload | Quyền sử dụng chuyển cho bên nhận | Muốn tránh copy và quản lý quyền sở hữu |
| Serialization | Biểu diễn byte/định dạng; bên nhận tái tạo theo schema | Không mặc định giữ con trỏ/identity trong RAM | File, mạng, giao tiếp đa ngôn ngữ |

### Tóm tắt cuối bài

**Sao chép nông** tạo một lớp chứa mới nhưng thường giữ các **tham chiếu tới phần tử lồng bên trong**. **Sao chép sâu** cố tạo bản riêng cho những phần mutable trong **đồ thị đối tượng**, đồng thời có thể giữ quan hệ aliasing nội bộ và phải tuân theo quy tắc của từng kiểu. **Gán tên** chỉ tạo một đường tham chiếu khác, còn **copy-on-write, cấu trúc bất biến và chuyển quyền sở hữu** là những chiến lược riêng có thể giảm chi phí sao chép.

Không có lựa chọn tốt nhất cho mọi dữ liệu. Muốn bảo vệ tính đúng, cần xác định **đối tượng nào được dùng chung, ai được sửa, snapshot có nhất quán không và mức sao chép nào API cam kết**. Muốn bảo vệ hiệu năng, cần cân nhắc **số object, byte phải chép, vòng đời và bộ nhớ đỉnh**. Khi nắm được cả hai góc nhìn, ta có thể thay đổi cấu trúc dữ liệu, xây dựng module, xử lý đồng thời và trao đổi dữ liệu qua hệ thống mà không để một phép sửa nhỏ bất ngờ lan sang những phần không liên quan.
