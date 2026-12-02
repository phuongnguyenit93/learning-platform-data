# Sao chép dữ liệu so với chia sẻ cùng vùng lưu trữ

Trong một chương trình xử lý cấu trúc dữ liệu, hai biến có thể **cùng nhìn vào một đối tượng** hoặc **trỏ tới những đối tượng được sao chép riêng biệt**. Hai lựa chọn này thường cho cùng giá trị ban đầu, nhưng có thể dẫn tới hành vi khác hẳn khi dữ liệu thay đổi. Chẳng hạn, một lịch sử hoàn tác lưu bản tham chiếu tới trạng thái hiện tại sẽ không giữ được trạng thái cũ nếu ứng dụng tiếp tục sửa đối tượng đó.

Trong chương **Bộ nhớ và biểu diễn** của học phần cấu trúc dữ liệu, đây là nền tảng để hiểu mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị: chúng lưu **giá trị**, **tham chiếu** hay **nút được chia sẻ**? Thay đổi một nơi có ảnh hưởng nơi khác không? Và để có một bản độc lập, ta cần trả bao nhiêu chi phí thời gian, bộ nhớ?

Sau bài này, bạn có thể phân biệt **gán tham chiếu**, **sao chép nông** (*shallow copy*), **sao chép sâu** (*deep copy*), **view dùng chung bộ nhớ** và **chia sẻ cấu trúc bất biến**; nhận biết lỗi do chia sẻ dữ liệu có thể thay đổi (*mutable aliasing*); cũng như cân nhắc chi phí khi chọn cách lưu trữ.

## 1. Phải phân biệt đối tượng, giá trị và tham chiếu

Hãy xem ví dụ Python:

```python
a = [10, 20]
b = a
c = a.copy()

assert a == b == c       # Các danh sách chứa cùng giá trị.
assert a is b            # a và b tham chiếu CÙNG một đối tượng.
assert a is not c        # c là một đối tượng danh sách khác.

b.append(30)
assert a == [10, 20, 30]
assert c == [10, 20]
```

Trong Python, câu lệnh `b = a` **gán cho tên `b` tham chiếu tới đối tượng mà `a` đang tham chiếu**; nó không sao chép danh sách. Trái lại, `a.copy()` tạo một danh sách mới chứa các phần tử ban đầu. Vì các phần tử ở đây là số nguyên, ví dụ chưa bộc lộ rủi ro chia sẻ các đối tượng con có thể thay đổi.

| Khái niệm | Câu hỏi | Trong ví dụ |
|---|---|---|
| **Giá trị / nội dung** | Hai đối tượng có cùng thông tin quan sát được không? | `a == c` là `True` trước khi `a` bị sửa. |
| **Định danh đối tượng** (*identity*) | Hai tên có cùng tham chiếu tới đúng một đối tượng không? | `a is b` là `True`, `a is c` là `False`. |
| **Tham chiếu** (*reference*) | Làm sao truy cập một đối tượng đang tồn tại? | `a` và `b` cùng dẫn tới một danh sách. |
| **Bản sao** (*copy*) | Có tạo thêm đối tượng chứa dữ liệu tương ứng không? | `c = a.copy()` tạo danh sách ngoài mới. |

Trong Python, dùng `==` để kiểm tra bằng nhau theo ngữ nghĩa giá trị và `is` để kiểm tra cùng đối tượng; không dùng `is` để so sánh hai số hay hai chuỗi theo giá trị. Hàm `id()` có thể hỗ trợ quan sát identity khi gỡ lỗi, nhưng giá trị số mà nó trả về không phải địa chỉ bộ nhớ được ngôn ngữ bảo đảm cho mọi môi trường.

### Sơ đồ tham chiếu

```mermaid
flowchart LR
    A["Tên a"] --> L1["Danh sách X: [10, 20]"]
    B["Tên b"] --> L1
    C["Tên c"] --> L2["Danh sách Y: [10, 20]"]
```

Mũi tên cho thấy **quan hệ tham chiếu**, không bắt buộc tương ứng một con trỏ thô trong mọi ngôn ngữ hay runtime. Dù hai danh sách X và Y có cùng nội dung lúc đầu, chúng có danh tính riêng.

## 2. Thay đổi đối tượng khác với gán lại biến

Hai thao tác sau dễ bị nhầm:

- **Thay đổi tại chỗ (*mutation*)**: sửa trạng thái của đối tượng đang được chia sẻ, ví dụ `append`, gán chỉ số, sửa thuộc tính trên một đối tượng mutable.
- **Gán lại tên (*rebinding*)**: cho biến tham chiếu tới một đối tượng khác; các tên còn lại không tự chuyển theo.

```python
original = [1, 2]
alias = original

alias[0] = 99             # Sửa đối tượng chung.
assert original == [99, 2]

alias = [7, 8]            # Gán lại alias sang danh sách khác.
assert original == [99, 2]
assert alias == [7, 8]
assert alias is not original
```

Với đối tượng bất biến (*immutable*), như `int`, `str` và `tuple` trong Python, bạn không thể sửa trực tiếp chính đối tượng đó bằng các thao tác thường dùng. Biểu thức nhìn như thay đổi giá trị thường tạo hoặc chọn một đối tượng khác rồi gán lại biến:

```python
text = "data"
other = text

text += "-structures"    # str bất biến: tên text được gán sang chuỗi kết quả.
assert other == "data"
assert text == "data-structures"
```

**Bất biến ở mức ngoài không đồng nghĩa bất biến xuyên suốt.** Tuple không hỗ trợ gán lại một vị trí của tuple, nhưng có thể chứa danh sách mutable:

```python
item = ([1, 2], "label")
item[0].append(3)
assert item == ([1, 2, 3], "label")
```

Do đó, trước khi quyết định chia sẻ một đối tượng, cần hỏi: **đối tượng này và các đối tượng con mà người dùng truy cập có thể bị thay đổi không?**

## 3. Ba kiểu thao tác: dùng chung, sao chép nông, sao chép sâu

### 3.1. Dùng chung đối tượng (aliasing)

```python
scores = {"An": 8}
shared = scores
shared["An"] = 9

assert scores["An"] == 9
assert shared is scores
```

Cả hai tên tham chiếu cùng một dictionary. Gán thêm tên mới thường có chi phí **O(1)** thời gian và chỉ thêm một tham chiếu, **O(1)** bộ nhớ phụ trợ; nó không nhân đôi toàn bộ dictionary. Đổi lại, những ai có quyền sửa dictionary đều có thể làm thay đổi kết quả mà người dùng khác quan sát được.

### 3.2. Sao chép nông (*shallow copy*)

Sao chép nông tạo **vùng chứa lớp ngoài** mới, nhưng các phần tử bên trong vẫn tham chiếu tới các đối tượng cũ. Trong Python, `list.copy()`, `list(a)`, `a[:]`, `dict.copy()` và `copy.copy()` thường tạo bản sao nông của các vùng chứa tương ứng.

```python
matrix = [[1, 2], [3, 4]]
shallow = matrix.copy()

assert shallow is not matrix
assert shallow[0] is matrix[0]   # Danh sách con vẫn được chia sẻ.

shallow.append([5, 6])
assert len(matrix) == 2          # Thay đổi vùng chứa ngoài là độc lập.

shallow[0][0] = 99
assert matrix[0][0] == 99        # Nhưng phần tử con lại bị ảnh hưởng.
```

```mermaid
flowchart TB
    O["matrix: danh sách ngoài A"] --> X["Danh sách con X: [1, 2]"]
    O --> Y["Danh sách con Y: [3, 4]"]
    P["shallow: danh sách ngoài B"] --> X
    P --> Y
```

Sau khi shallow copy, A và B là hai vùng chứa riêng; X và Y vẫn là cùng các đối tượng con. Thay đổi X qua B thì A cũng thấy X đổi.

### 3.3. Sao chép sâu (*deep copy*)

Sao chép sâu cố gắng sao chép **đệ quy các đối tượng bên trong** để tách các phần có thể thay đổi. Trong Python dùng `copy.deepcopy`:

```python
from copy import deepcopy

matrix = [[1, 2], [3, 4]]
deep = deepcopy(matrix)

assert deep is not matrix
assert deep[0] is not matrix[0]

deep[0][0] = 99
assert matrix[0][0] == 1
assert deep[0][0] == 99
```

Tuy nhiên, “deep copy” không có nghĩa mọi byte hay mọi đối tượng phải được nhân bản tuyệt đối. Trong Python, các đối tượng bất biến có thể được tái sử dụng; một số kiểu tài nguyên ngoài tiến trình như file, socket, kết nối hay đối tượng tùy biến không thể hoặc không nên được sao chép theo cách thông thường. Lớp do người lập trình định nghĩa có thể tự quy định hành vi sao chép; phải đọc hợp đồng của kiểu dữ liệu cụ thể.

| Thao tác | Vùng chứa ngoài | Đối tượng con mutable | Thấy thay đổi ở bản gốc? |
|---|---|---|---|
| `b = a` | **Cùng một** đối tượng | Cùng chia sẻ | Có, khi sửa ở bất kỳ mức nào của cùng đối tượng. |
| `b = a.copy()` với list/dict | Đối tượng ngoài **mới** | Thường vẫn chia sẻ | Không khi chỉ sửa vùng chứa ngoài; **có** nếu sửa đối tượng con chung. |
| `b = deepcopy(a)` | Đối tượng ngoài **mới** | Thường sao chép đệ quy phần mutable | Thường không qua các đối tượng con đã được tách; phụ thuộc kiểu và quy tắc sao chép. |

### Chú ý: sao chép sâu phải xử lý đồ thị tham chiếu, không chỉ cây

Dữ liệu lồng nhau có thể có **tham chiếu lặp lại** hoặc **chu trình**:

```python
from copy import deepcopy

node = []
node.append(node)              # Danh sách tự tham chiếu.
clone = deepcopy(node)

assert clone is not node
assert clone[0] is clone       # Chu trình được giữ trong bản sao.
```

Cài đặt sao chép sâu đúng phải theo dõi các đối tượng đã thăm, thường thông qua bảng ánh xạ **đối tượng gốc → đối tượng sao chép**. Cách này tránh lặp vô hạn với chu trình và có thể bảo toàn việc hai tham chiếu cùng dẫn tới một đối tượng trong bản gốc. `copy.deepcopy` của Python dùng cơ chế ghi nhớ như vậy; viết một hàm đệ quy sao chép ngây thơ rất dễ lỗi với đồ thị có chu trình.

## 4. “View” dùng chung vùng nhớ và bản sao vật lý

Một số API cho phép tạo **góc nhìn (*view*)** lên vùng nhớ đang có, không cần sao chép các phần tử. View có thể có biên, chỉ số hay hình dạng riêng nhưng vẫn truy cập **vùng lưu trữ chung**.

Trong Python, `memoryview` trên một `bytearray` là ví dụ dùng thư viện chuẩn:

```python
buffer = bytearray(b"abcd")
view = memoryview(buffer)[1:3]  # Góc nhìn vào hai byte ở vị trí 1, 2.

view[0] = ord("X")
assert buffer == bytearray(b"aXcd")

snapshot = bytes(view)         # Tạo bytes bất biến mới từ hai byte hiện tại.
buffer[2] = ord("Y")

assert bytes(view) == b"XY"    # View thấy dữ liệu mới.
assert snapshot == b"Xc"       # Bản sao vẫn giữ dữ liệu cũ.
```

Với thư viện NumPy (nếu ứng dụng sử dụng), nhiều thao tác *basic slicing* tạo view chia sẻ vùng nhớ, trong khi *advanced indexing* thường tạo bản sao; `array.copy()` yêu cầu dữ liệu mới. Vì quy tắc khác nhau giữa thư viện và thao tác, phải xem tài liệu hoặc dùng API kiểm tra chia sẻ bộ nhớ (chẳng hạn `numpy.shares_memory`), không kết luận mọi biểu thức cắt lát đều là view.

**Phân biệt quan trọng:** lát cắt `a[1:3]` của **Python list** tạo danh sách ngoài mới, không phải view của list; nhưng nếu phần tử là đối tượng mutable thì các tham chiếu phần tử vẫn được chia sẻ. Với `memoryview`, dữ liệu byte bên dưới được chia sẻ thật sự. Trong khi còn view sử dụng vùng nhớ của `bytearray`, một số thao tác làm đổi kích thước `bytearray` có thể bị chặn bằng `BufferError` để tránh vô hiệu hóa view.

### Tính hợp lệ của vùng lưu trữ

Ở các ngôn ngữ cho phép tham chiếu, con trỏ hoặc view gắn với vùng nhớ có vòng đời quản lý thủ công, cần bảo đảm **vùng nhớ gốc còn tồn tại** và không bị cấp phát lại theo cách làm view không hợp lệ. Ví dụ trong C++, các thao tác thay đổi dung lượng của `std::vector` có thể làm mất hiệu lực iterator, tham chiếu và view trỏ tới phần tử cũ. Ngôn ngữ quản lý bộ nhớ như Python tránh nhiều trường hợp “con trỏ treo” thông thường, nhưng vẫn có quy tắc riêng về giữ vùng nhớ, khóa kích thước và đồng bộ truy cập.

## 5. Chi phí thời gian và bộ nhớ: trả ở lúc nào?

Giả sử cấu trúc gốc có `n` tham chiếu trực tiếp và tổng cộng `K` đối tượng/trường dữ liệu cần đi qua khi sao chép sâu.

| Cách làm | Chi phí tạo bản mới (mô hình thông thường) | Bộ nhớ mới cần thêm | Đặc điểm |
|---|---|---|---|
| **Gán thêm tham chiếu** | O(1) | O(1) cho tham chiếu mới | Nhanh và tiết kiệm, nhưng chia sẻ mọi thay đổi mutable. |
| **Sao chép nông list n phần tử** | Θ(n) | Θ(n) ô tham chiếu, **không** nhân bản đối tượng con | Tách thao tác thêm/xóa ở lớp ngoài. |
| **Sao chép nông dict n mục** | O(n) thông thường | O(n) cho bảng mục mới; khóa/giá trị thường còn dùng chung | Cần xét chi tiết triển khai và kích thước bảng. |
| **Sao chép sâu đồ thị đối tượng** | Thường O(K) nếu mỗi trường/cạnh được duyệt một số lần hằng | O(K) nếu phần cần sao chép có quy mô K; thêm ngăn xếp và bảng ghi nhớ | Có thể tốn kém; K phụ thuộc toàn bộ mạng đối tượng bên dưới, không chỉ n. |
| **View của vùng nhớ** | Thường O(1) để tạo mô tả view | Thường O(1) metadata | Sửa qua view có thể sửa vùng gốc; chi phí một số view phức tạp phụ thuộc API. |
| **Sao chép khi ghi (*copy-on-write*)** | Thường O(1) khi tạo bản chia sẻ | O(1) trước khi sửa | Lần ghi cần tách vùng có thể phải sao chép O(n) dữ liệu. |
| **Cấu trúc bất biến chia sẻ nhánh** | Phụ thuộc đường cập nhật, ví dụ O(log n) với cây cân bằng | Thêm nút mới trên đường cập nhật, có thể O(log n) | Giữ phiên bản cũ nhờ chia sẻ những nhánh không đổi. |

Các độ phức tạp trên là **mô hình khái quát**, không phải bảo đảm cho mọi thư viện. Với deep copy, một phương thức sao chép tùy biến có thể làm công việc bổ sung; hàm băm, so sánh, cấp phát và các đối tượng bên ngoài có thể đổi chi phí. Bộ nhớ phụ trợ phải nói rõ **có tính đối tượng kết quả**: bảng tính ở đây **có tính vùng lưu trữ mới** vào lượng bộ nhớ thêm.

Mức tiết kiệm RAM của chia sẻ phụ thuộc **số đối tượng duy nhất thực sự được lưu**, cùng phí quản lý tham chiếu, metadata, độ phân mảnh và khả năng thu hồi. Không thể đơn giản kết luận rằng hai biến trỏ cùng một list thì chương trình dùng “đúng một nửa bộ nhớ”.

### Độ trễ khấu hao và chi phí bất ngờ

- **Mảng động** có thể tăng sức chứa khi `append`: nhiều lần thêm cuối O(1), một lần tăng dung lượng cần di chuyển/sao chép nhiều **tham chiếu phần tử** O(n). Điều này không nhất thiết sao chép sâu những phần tử.
- **Bảng băm** khi mở rộng thường phân bố lại các mục; cần xử lý các vị trí băm mới, không mặc định tạo bản sao sâu của khóa và giá trị.
- **Copy-on-write** có thể dồn chi phí sang lệnh ghi đầu tiên; cần biết mức hạt sao chép: cả bộ đệm, từng trang nhớ, hay chỉ những nút trên đường cập nhật.
- **Deep copy** trả chi phí ngay khi tạo bản, kể cả phần dữ liệu sau đó không sửa; lợi ích là tránh được nhiều tương tác chia sẻ ngoài ý muốn.

## 6. Ảnh hưởng đến các cấu trúc dữ liệu trong học phần

### Mảng, stack và queue

Trong Python, một `list` có thể lưu **tham chiếu đến đối tượng**. Sao chép list tạo vùng chứa tham chiếu mới, nhưng không nhất thiết tạo bản sao của từng đối tượng được tham chiếu.

```python
events = [{"name": "click", "count": 1}]
stack_snapshot = events.copy()  # Sao chép nông vùng chứa.

events.append({"name": "hover", "count": 1})
assert len(stack_snapshot) == 1

events[0]["count"] = 2
assert stack_snapshot[0]["count"] == 2  # Đối tượng event dùng chung.
```

Nếu mỗi phần tử là một bản ghi bất biến thực sự, chia sẻ tham chiếu phần tử có thể tiết kiệm bộ nhớ mà vẫn an toàn về mặt thay đổi nội dung. Nếu phần tử mutable, snapshot nông chỉ bảo vệ **hình dạng vùng chứa ngoài**, không bảo vệ trạng thái bên trong. Với queue cũng tương tự: việc nhân bản vùng chứa queue không mặc nhiên cô lập các công việc mutable bên trong.

### Danh sách liên kết và chia sẻ phần đuôi

Với **nút bất biến**, hai danh sách liên kết có thể có các nút đầu khác nhau nhưng chia sẻ chung phần đuôi:

```mermaid
flowchart LR
    A["Đầu A: 1"] --> C["Nút chung: 3"]
    B["Đầu B: 2"] --> C
    C --> D["Nút chung: 4"]
    D --> N["None"]
```

Ta có thể tạo danh sách mới bằng cách thêm **một nút đầu** trỏ tới danh sách cũ: thường O(1) thời gian và O(1) bộ nhớ mới, trong khi các phiên bản chia sẻ toàn bộ phần đuôi. Đây là ví dụ của **structural sharing** trong cấu trúc dữ liệu bền vững (*persistent data structures*).

Ngược lại, nếu các nút được phép thay đổi `next` hoặc `value`, việc sửa một nút chung có thể tác động cả hai danh sách. Để chia sẻ an toàn, các nút đã được công bố ra nhiều phiên bản thường phải được coi là **bất biến**, và thao tác “sửa” phải tạo nút mới trên phần đường dẫn cần thay đổi.

### Cây, heap và bảng băm

- **Cây bất biến:** khi cập nhật một lá, có thể tạo mới các nút trên đường từ gốc tới lá và giữ nguyên các nhánh còn lại. Với cây cân bằng chiều cao O(log n), cập nhật có thể chỉ cần O(log n) nút mới, thay vì sao chép cả cây O(n). Tái cân bằng có thể thêm một số thao tác/nút theo thiết kế.
- **Binary heap dùng mảng mutable:** nếu sao chép nông vùng mảng chứa phần tử, cấu trúc mảng (vị trí phần tử) độc lập; nhưng trường hợp mỗi phần tử là đối tượng mutable, các đối tượng con vẫn có thể bị chia sẻ. Thay đổi khóa ưu tiên của một đối tượng ngoài API heap còn có thể phá **bất biến heap** mà không có thao tác sàng lại.
- **Hash map:** bản sao nông có bảng mục riêng; nếu các giá trị là danh sách/dictionary, chúng thường vẫn dùng chung. Đặc biệt, **không thay đổi các thuộc tính dùng để tính hash/so sánh khóa** khi khóa đang ở trong bảng băm, vì điều đó có thể làm hỏng giả định tra cứu.

### Đồ thị: sao chép nút và cạnh phải giữ quan hệ

Một đồ thị có thể có chu trình và nhiều cạnh trỏ đến cùng đỉnh. Việc sao chép không chỉ là tạo bản ghi đỉnh mới: phải dựng lại các cạnh sao cho các đỉnh được sao chép trỏ đúng tới **bản sao tương ứng**, đồng thời giữ được việc nhiều cạnh trỏ tới cùng một đỉnh.

Với biểu diễn danh sách kề dạng `dict[int, list[int]]`, cách sao chép mỗi danh sách láng giềng có thể tách được toàn bộ cấu trúc mutable ở hai tầng đó nếu các mã đỉnh là số nguyên bất biến:

```python
adjacency = {
    1: [2, 3],
    2: [1],
    3: [1],
}

shallow = adjacency.copy()
shallow[1].append(4)
assert adjacency[1] == [2, 3, 4]  # Danh sách kề vẫn chung.

independent = {u: neighbors.copy()
               for u, neighbors in adjacency.items()}
independent[1].append(5)
assert adjacency[1] == [2, 3, 4]  # Lần này tách cả danh sách kề.
```

Trong ví dụ này, tạo `independent` duyệt từng đỉnh và từng mục cạnh kề, thường tốn **O(V + E)** thời gian và bộ nhớ mới. Nếu các láng giềng là **đối tượng đỉnh mutable**, muốn tách hoàn toàn vẫn phải cân nhắc sao chép và nối lại toàn bộ đồ thị đối tượng, không chỉ copy danh sách.

## 7. Bài toán thực tế: snapshot để hoàn tác

Giả sử ứng dụng giữ trạng thái:

```python
state = {
    "players": [
        {"name": "Lan", "score": 0},
        {"name": "Minh", "score": 0},
    ]
}
```

Nếu lưu `history.append(state)`, lịch sử chỉ giữ **tham chiếu** đến state. Nếu lưu `history.append(state.copy())`, trạng thái ngoài mới nhưng danh sách `players` và từng dictionary phần tử vẫn được chia sẻ.

```python
history = []
history.append(state.copy())

state["players"][0]["score"] = 10

assert history[0]["players"][0]["score"] == 10
# Đây là lỗi logic nếu history cần giữ score bằng 0.
```

Một phương án rõ ràng cho dữ liệu nhỏ và có thể sao chép là **snapshot sâu trước khi chỉnh sửa**:

```python
from copy import deepcopy

state = {
    "players": [
        {"name": "Lan", "score": 0},
        {"name": "Minh", "score": 0},
    ]
}
history = [deepcopy(state)]

state["players"][0]["score"] = 10

assert history[0]["players"][0]["score"] == 0
assert state["players"][0]["score"] == 10
```

Đổi lại, mỗi snapshot sâu có thể phải duyệt và cấp phát lại nhiều đối tượng. Với `m` snapshot của trạng thái cỡ `n`, cách sao chép toàn bộ có thể cần **O(mn)** bộ nhớ và thời gian dựng snapshot, theo giả thiết mỗi trạng thái có quy mô Θ(n). Với ứng dụng lớn, có thể cân nhắc:

- **Nhật ký thao tác đảo ngược:** ghi thao tác và thông tin cần để undo, thay vì chụp toàn bộ trạng thái.
- **Cấu trúc bất biến có structural sharing:** phiên bản mới chỉ cấp phát những nút bị ảnh hưởng; phiên bản cũ vẫn đọc được.
- **Copy-on-write có kiểm soát:** chia sẻ dữ liệu cho tới khi cần sửa; chi phí tách phụ thuộc vùng dữ liệu bị viết.

Các giải pháp này yêu cầu thiết kế cụ thể để giữ đúng **bất biến** và tránh vô tình sửa dữ liệu được chia sẻ.

## 8. Chọn chia sẻ hay sao chép theo hợp đồng API

Trước khi để một hàm trả về hoặc nhận một cấu trúc mutable, hãy làm rõ **quyền sở hữu (*ownership*)** và **quyền sửa dữ liệu**:

| Câu hỏi | Nếu muốn chia sẻ | Nếu muốn cô lập |
|---|---|---|
| Hàm nhận dữ liệu có được sửa đầu vào? | Ghi rõ hàm thay đổi tại chỗ. | Tránh mutation hoặc tạo bản sao trước khi sửa. |
| Hàm trả về có lộ vùng lưu trữ nội bộ? | Cung cấp view/read-only interface có hợp đồng rõ. | Trả một bản sao phù hợp độ sâu dữ liệu. |
| Dữ liệu có phần tử con mutable? | Bảo đảm bất biến/không sửa, hoặc quản lý đồng bộ. | Copy đến **đúng mức** cần tách, hoặc dùng đối tượng bất biến. |
| Cần nhiều phiên bản đồng thời? | Structural sharing trên cấu trúc bất biến. | Deep copy nếu dữ liệu nhỏ và cần snapshot độc lập. |
| Thao tác nào bị giới hạn độ trễ? | Xem xét chi phí trì hoãn của copy-on-write. | Trả chi phí copy trước thời điểm cần truy cập, nếu phù hợp. |

### Ví dụ phòng tránh lộ trạng thái nội bộ

```python
class TaskStore:
    def __init__(self) -> None:
        self._tasks: list[dict[str, object]] = []

    def add(self, task: dict[str, object]) -> None:
        from copy import deepcopy
        self._tasks.append(deepcopy(task))

    def snapshot(self) -> list[dict[str, object]]:
        from copy import deepcopy
        return deepcopy(self._tasks)
```

`TaskStore` ở đây chủ động **sao chép khi nhận và khi trả** để tránh người gọi sửa trực tiếp các dictionary đang lưu. Đây là lựa chọn dễ hiểu nhưng có chi phí. Với hệ thống thực, cần xác định rõ những loại giá trị nào được chấp nhận: `deepcopy` có thể không phù hợp cho tài nguyên bên ngoài, đối tượng có quy tắc sao chép riêng hoặc đồ thị đối tượng rất lớn.

Khi chi phí sao chép quá cao, có thể thiết kế API trả về dữ liệu chỉ đọc, đối tượng bất biến, giá trị tổng hợp (chỉ chứa các trường cần thiết), hoặc các thao tác cập nhật được kiểm soát. **Không có một chiến lược tốt nhất cho mọi trường hợp.**

### Dữ liệu chia sẻ và đồng thời

Khi hai luồng hoặc hai tác vụ có thể cập nhật chung một đối tượng, aliasing còn tạo nguy cơ **race condition** hoặc trạng thái trung gian không nhất quán, tùy ngôn ngữ và mô hình thực thi. Chia sẻ **dữ liệu thực sự bất biến** giúp đơn giản hóa truy cập đọc; chia sẻ dữ liệu mutable đòi cơ chế đồng bộ, cô lập vùng ghi, hoặc mô hình trao quyền sở hữu rõ ràng. Sao chép trước khi xử lý cũng là một cách giảm vùng trạng thái chung, nhưng cần biết **snapshot được lấy nhất quán** trong khi có tác vụ khác đang ghi hay không.

## 9. Quy trình nhận biết lỗi do chia sẻ dữ liệu

Khi một thay đổi “bất ngờ lan sang nơi khác”, hãy lần theo các bước sau:

1. **Xác định đối tượng bị thay đổi:** tên biến nào chỉ là alias, tên nào giữ bản sao? Với Python, có thể kiểm tra identity bằng `is` tại từng mức lồng nhau.
2. **Kiểm tra có mutation hay rebinding:** `append`, sửa phần tử, sửa thuộc tính tác động đối tượng; `x = new_value` chỉ gán lại `x`.
3. **Xác định độ sâu sao chép:** bản sao vùng chứa ngoài có còn tham chiếu tới dictionary/list/nút chung không?
4. **Đọc hợp đồng view và vòng đời bộ nhớ:** dữ liệu có chung buffer, có bị cấp phát lại, có được sửa thông qua đường truy cập khác không?
5. **Chọn phạm vi tách hợp lý:** copy vài danh sách con, deep copy toàn bộ, chuyển sang kiểu bất biến, hoặc tổ chức cập nhật qua một API có kiểm soát.
6. **Đánh giá chi phí và thử tình huống khó:** dữ liệu lớn, nhiều tham chiếu tới cùng một nút, chu trình, ghi đồng thời, hoặc thay đổi khóa có liên quan đến bất biến của cấu trúc.

### Những ngộ nhận thường gặp

- **“`b = a` tạo bản sao.”** Trong Python, khi `a` tham chiếu tới list/dict, câu lệnh chỉ gán cùng tham chiếu.
- **“`a.copy()` sẽ an toàn cho mọi dữ liệu lồng nhau.”** Bản sao nông không tách các đối tượng con mutable.
- **“Bản sao sâu luôn sao chép cả file, socket, khóa hệ thống...”** Nhiều tài nguyên ngoài bộ nhớ có ngữ nghĩa đặc biệt; cần hợp đồng sao chép riêng.
- **“Sao chép làm chương trình nhanh hơn vì không chia sẻ.”** Sao chép có chi phí thời gian và bộ nhớ; lợi ích chính là cô lập trạng thái hoặc tối ưu một mô hình sử dụng cụ thể.
- **“Chia sẻ một đối tượng nghĩa là chỉ một nơi được quyền truy cập.”** Có thể có nhiều alias; phạm vi quan sát và sửa phải được quy định.
- **“View giống danh sách được cắt lát.”** Python list slicing tạo vùng chứa mới; `memoryview` hoặc nhiều thao tác slicing của NumPy có thể chia sẻ dữ liệu nền.
- **“Dùng đối tượng ngoài bất biến là đủ.”** Các đối tượng con mutable vẫn có thể làm trạng thái quan sát được thay đổi.
- **“Cấp phát lại mảng động tức sao chép sâu toàn bộ phần tử.”** Thông thường mảng chứa tham chiếu di chuyển/copy các tham chiếu, không nhân đôi đệ quy từng đối tượng.
- **“Chia sẻ cấu trúc với nút mutable luôn an toàn.”** Cần ràng buộc không sửa nút chung hoặc thiết kế cập nhật chỉ tạo nút mới.

## 10. Tự kiểm tra

**Câu 1.** Sau đoạn mã sau, `a`, `b`, `c` có nội dung gì? Vì sao?

```python
a = [[1], [2]]
b = a
c = a.copy()
b[0].append(3)
c.append([4])
```

**Câu 2.** Vì sao `snapshot = state.copy()` chưa đủ bảo đảm lưu được trạng thái của `state = {"items": [{"id": 1, "count": 0}]}` trước khi có chỉnh sửa `state["items"][0]["count"] += 1`?

**Câu 3.** Khi cần tạo 100 phiên bản của một danh sách liên kết bất biến, mỗi phiên bản thêm một phần tử ở đầu vào phiên bản trước, tại sao structural sharing có thể tiết kiệm bộ nhớ hơn deep copy toàn bộ từng phiên bản?

**Câu 4.** Một buffer có view chia sẻ. Một hàm thay đổi các byte qua view; hàm khác đọc buffer gốc. Điều gì cần được quy định trong API? Chi phí tạo view và chi phí sao chép `n` byte khác nhau thế nào?

**Câu 5.** Một graph có chu trình `A → B → A` và hai cạnh cùng trỏ đến B. Vì sao thuật toán deep copy phải nhớ đối tượng đã sao chép?

**Câu 6.** Một binary heap chứa các đối tượng `Job` mutable, so sánh độ ưu tiên bằng trường `priority`. Bên ngoài heap sửa `job.priority` mà không gọi API cập nhật heap. Rủi ro là gì, và chia sẻ tham chiếu góp phần ra sao?

### Đáp án tham khảo

1. `a` và `b` cùng là `[[1, 3], [2]]`; `c` là `[[1, 3], [2], [4]]`. `b` dùng chung vùng chứa với `a`. `c` có vùng chứa ngoài mới nhưng vẫn chung danh sách con `[1, 3]`.
2. `copy()` chỉ tách dictionary ngoài; danh sách `items` và dictionary phần tử vẫn dùng chung. Sửa `count` sẽ hiện trong cả snapshot. Cần copy đủ sâu phần dữ liệu mutable, ví dụ `deepcopy`.
3. Thêm một nút đầu mới có thể trỏ tới **phần đuôi bất biến** đã tồn tại, chi phí O(1) mỗi lần thêm; sao chép nguyên cả các phiên bản sẽ nhân bản nhiều nút cũ. Với 100 phiên bản phát sinh từ một danh sách dài `n`, chia sẻ phần đuôi tránh việc tạo thêm khoảng 100 lần `n` nút nền.
4. Phải nêu rõ view chia sẻ và cho phép ghi hay chỉ đọc, đồng thời quản lý vòng đời buffer và đồng bộ truy cập nếu có. Tạo view thường O(1) metadata; tạo bản sao `n` byte thường Θ(n) thời gian và Θ(n) bộ nhớ mới.
5. Không có bảng ánh xạ gốc → bản sao, thuật toán có thể lặp vô hạn theo chu trình và tạo nhiều bản sao khác nhau cho cùng một đỉnh B. Ghi nhớ cho phép giữ đúng kết nối và sharing.
6. **Bất biến heap** có thể bị phá vì vị trí phần tử chưa được sàng lại theo khóa ưu tiên mới. Khi heap và bên ngoài cùng giữ tham chiếu tới một `Job` mutable, sửa ngoài heap vẫn thay đổi giá trị mà heap dùng so sánh. Nên dùng khóa bất biến, điều khiển cập nhật qua API hoặc cập nhật và phục hồi thứ tự heap đúng cách.

## Ghi nhớ

**Gán tham chiếu** rẻ nhưng chia sẻ trạng thái; **sao chép nông** chỉ tách vùng chứa ngoài; **sao chép sâu** tách nhiều lớp đối tượng mutable với chi phí cao hơn; **view** chia sẻ vùng nhớ nền; **structural sharing** cho phép nhiều phiên bản dữ liệu bất biến dùng chung các nút không đổi. Muốn chọn đúng, hãy làm rõ **ai sở hữu dữ liệu, ai được sửa, phần nào cần độc lập và chi phí thời gian/bộ nhớ chấp nhận được**.
