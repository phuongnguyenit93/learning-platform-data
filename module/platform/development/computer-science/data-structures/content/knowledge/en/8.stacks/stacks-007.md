# Ứng dụng kiểm tra dấu ngoặc và lưu trạng thái xử lý

## 1. Bài toán: khi công việc mới phải hoàn tất trước công việc cũ

Trong một biểu thức, dấu ngoặc được mở **sau cùng** phải được đóng **trước tiên**. Khi xử lý một nhánh con của cây, chương trình thường cần hoàn tất nhánh đó rồi quay lại công việc còn dang dở ở nút cha. Khi người dùng chọn **Hoàn tác**, thay đổi mới nhất thường được hủy trước.

Ba tình huống trên có cùng một nguyên tắc: **vào sau, ra trước** (*last in, first out — LIFO*). **Ngăn xếp** (*stack*) là kiểu dữ liệu trừu tượng phù hợp với nguyên tắc này.

Ví dụ chuỗi `{[()]}` có thứ tự mở là `{`, `[`, `(`, nhưng thứ tự đóng là `)`, `]`, `}`. Nếu lưu các dấu mở vào stack, dấu cần kiểm tra tiếp theo luôn nằm ở **đỉnh stack**, không phải phần tử đã vào sớm nhất.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, stack liên hệ trực tiếp tới mảng, danh sách liên kết, queue, bảng băm, cây, heap và đồ thị. Bài này tập trung vào hai ứng dụng quan trọng: **kiểm tra dấu ngoặc hợp lệ** và **lưu trạng thái xử lý còn dang dở**. Ta sẽ dùng bất biến để chứng minh tính đúng, rồi phân tích thời gian, bộ nhớ và lựa chọn cách cài đặt.

**Mục tiêu học tập:**

1. Sử dụng các thao tác `push`, `pop` và `peek` đúng theo LIFO.
2. Xây dựng bộ kiểm tra ba kiểu dấu ngoặc `()`, `[]` và `{}`, đồng thời quy định rõ phạm vi xử lý các ký tự khác.
3. Phát hiện ngoặc đóng dư, sai loại, thiếu ngoặc đóng và vị trí phát sinh lỗi.
4. Lưu được **khung trạng thái** để tạm dừng rồi tiếp tục một tác vụ xử lý lồng nhau.
5. Giải thích tại sao một stack có thể mô phỏng tiến trình đệ quy trong duyệt cây/đồ thị, nhưng **không thay thế hoàn toàn** mọi cơ chế xử lý trạng thái.

## 2. Nhắc lại đặc tả của stack

Một stack chứa dãy phần tử có **đáy** và **đỉnh**. Ta chỉ thêm hoặc lấy phần tử ở **đỉnh**.

| Thao tác | Ý nghĩa | Với stack có `n` phần tử |
| --- | --- | --- |
| `push(x)` | Đặt `x` lên đỉnh | Tạo dãy `[..., x]` |
| `pop()` | Lấy và loại bỏ phần tử đỉnh | Phải kiểm tra stack có phần tử |
| `peek()/top()` | Xem đỉnh nhưng không loại bỏ | Phải kiểm tra stack có phần tử |
| `is_empty()` | Kiểm tra không có phần tử | Đúng khi `n = 0` |
| `size()` | Số phần tử đang lưu | `n` |

Ví dụ:

```text
Ban đầu:    []                 (rỗng)
push("{"):  ["{"]              đỉnh = "{"
push("["):  ["{", "["]         đỉnh = "["
push("("):  ["{", "[", "("]    đỉnh = "("
pop():      ["{", "["]         lấy "("
pop():      ["{"]              lấy "["
pop():      []                 lấy "{"
```

### 2.1. Cài stack bằng mảng động

Trong Python, `list.append` thêm ở cuối, `list.pop()` lấy ở cuối, `stack[-1]` đọc đỉnh:

```python
stack = []
stack.append("A")            # push
stack.append("B")            # push
print(stack[-1])            # B: peek
print(stack.pop())          # B
print(stack.pop())          # A
print(not stack)            # True: rỗng
```

Chèn/lấy **cuối** một mảng động thường có thời gian `O(1)` amortized cho thao tác thêm, `O(1)` cho lấy cuối, vì không cần dịch các phần tử ở giữa. Một lần tăng capacity có thể làm `push` tốn `O(n)` do phải di chuyển vùng chứa. Khi dùng danh sách liên kết đơn, có thể cài stack bằng thao tác ở **đầu** trong `O(1)` nhưng phải trả chi phí cấp phát và liên kết mỗi nút.

**Phân biệt:** `list.pop(0)` lấy **đầu** list Python, phải dịch nhiều tham chiếu và có thể mất `O(n)`. Nó không phải thao tác pop đỉnh thông thường khi chọn **cuối list** làm đỉnh stack.

### 2.2. Bất biến tổng quát

Mọi thao tác phải đảm bảo phần tử được `pop` tiếp theo chính là phần tử được `push` gần nhất **trong số các phần tử chưa bị lấy ra**. Không được gọi `pop` hoặc `peek` khi stack rỗng nếu API không quy định một giá trị thay thế rõ ràng.

Trong Python, `pop()` trên list rỗng phát sinh `IndexError`. Ở cấp thuật toán, ta nên **kiểm tra trước** và báo lỗi có ý nghĩa thay vì để thao tác vượt điều kiện hợp lệ.

## 3. Kiểm tra dấu ngoặc đúng: phải xét cả loại lẫn thứ tự lồng nhau

Xét các dấu:

| Dấu mở | Dấu đóng tương ứng |
| --- | --- |
| `(` | `)` |
| `[` | `]` |
| `{` | `}` |

Một dãy ngoặc **hợp lệ** khi:

1. Mỗi dấu đóng ghép với đúng **loại dấu mở** gần nhất còn chưa được đóng.
2. Không có dấu đóng khi chưa có dấu mở tương ứng đang chờ.
3. Sau khi đọc hết đầu vào, không còn dấu mở chưa được đóng.

| Đầu vào | Hợp lệ? | Lý do |
| --- | --- | --- |
| `()[]{}` | Có | Các cặp độc lập đều đóng đúng |
| `{[()]}` | Có | Đóng đúng thứ tự lồng nhau |
| `([)]` | Không | Gặp `)` khi đỉnh đang là `[` |
| `(()` | Không | Còn `(` chưa được đóng khi hết chuỗi |
| `())` | Không | Dấu `)` cuối xuất hiện khi stack rỗng |
| `][` | Không | Dấu đóng xuất hiện trước dấu mở |
| Chuỗi rỗng | Có | Không có cặp nào vi phạm |

Đếm số lượng dấu mở và dấu đóng **không đủ**. `([)]` có một cặp tròn và một cặp vuông về số lượng, nhưng thứ tự đóng **cắt nhau**, nên không hợp lệ. Stack giải quyết phần **thứ tự lồng nhau** đó.

### 3.1. Ý tưởng thuật toán

Ta đọc chuỗi **từ trái sang phải**. Stack chứa các **dấu mở chưa được ghép**, theo thứ tự chúng xuất hiện:

- Gặp dấu mở: `push` vào stack.
- Gặp dấu đóng: kiểm tra stack không rỗng và dấu trên đỉnh có cùng loại. Nếu đúng thì `pop`, nếu không thì báo lỗi.
- Gặp ký tự khác: trong **phiên bản minh họa** này, bỏ qua.
- Đọc hết: chuỗi hợp lệ **khi và chỉ khi** stack rỗng.

### 3.2. Sơ đồ hoạt động

```mermaid
flowchart TD
    A[Khởi tạo stack rỗng] --> B{Còn ký tự?}
    B -->|Không| C{Stack rỗng?}
    C -->|Có| D[Hợp lệ]
    C -->|Không| E[Còn dấu mở chưa đóng]
    B -->|Có| F[Đọc ký tự tiếp theo]
    F --> G{Dấu mở?}
    G -->|Có| H[Push dấu mở]
    H --> B
    G -->|Không| I{Dấu đóng?}
    I -->|Không| B
    I -->|Có| J{Đỉnh khớp loại?}
    J -->|Không| K[Báo lỗi dấu đóng]
    J -->|Có| L[Pop dấu mở tương ứng]
    L --> B
```

Trong nút **Đỉnh khớp loại?**, điều kiện bao gồm **stack không rỗng**. Như vậy, cả trường hợp `pop` trên stack rỗng lẫn trường hợp dấu đóng sai loại đều được xử lý.

## 4. Theo dấu từng ký tự: ví dụ `{[()]}`

Quy ước trong bảng: đỉnh stack nằm **bên phải**.

| Bước | Ký tự | Thao tác | Stack sau bước |
| ---: | :---: | --- | --- |
| 0 | Chưa đọc | Khởi tạo | `[]` |
| 1 | `{` | Push `{` | `["{"]` |
| 2 | `[` | Push `[` | `["{", "["]` |
| 3 | `(` | Push `(` | `["{", "[", "("]` |
| 4 | `)` | Đỉnh là `(`, pop | `["{", "["]` |
| 5 | `]` | Đỉnh là `[`, pop | `["{"]` |
| 6 | `}` | Đỉnh là `{`, pop | `[]` |

Kết thúc, stack rỗng nên đầu vào hợp lệ.

So với chuỗi `([)]`:

```text
Đọc '('  → stack = ['(']
Đọc '['  → stack = ['(', '[']
Đọc ')'  → cần '(' nhưng đỉnh là '['
           ⇒ sai tại dấu ')' hiện tại
```

Điểm quan trọng là **dấu mở ở đỉnh mới được xét**, không được tìm ngược sâu trong stack một dấu cùng loại rồi bỏ qua dấu mở ở trên. Làm như vậy sẽ chấp nhận sai các cặp ngoặc cắt nhau.

## 5. Cài đặt Python: kiểm tra và trả thông tin lỗi

Phiên bản sau lưu vào stack cả **loại dấu mở** và **vị trí trong chuỗi**. Nhờ đó có thể giải thích lỗi hữu ích hơn chỉ trả `True`/`False`.

```python
OPENING = "([{"
PAIRS = {")": "(", "]": "[", "}": "{"}

def check_brackets(text):
    # Mỗi phần tử: (dấu mở, vị trí 0-based)
    stack = []

    for position, char in enumerate(text):
        if char in OPENING:
            stack.append((char, position))
        elif char in PAIRS:
            if not stack:
                return False, {
                    "kind": "unexpected_closing",
                    "position": position,
                    "found": char,
                }

            opening, opening_position = stack[-1]
            if opening != PAIRS[char]:
                return False, {
                    "kind": "mismatched_closing",
                    "position": position,
                    "found": char,
                    "opening": opening,
                    "opening_position": opening_position,
                }

            stack.pop()

    if stack:
        opening, opening_position = stack[-1]
        return False, {
            "kind": "unclosed_opening",
            "position": opening_position,
            "opening": opening,
        }

    return True, None


tests = [
    "(a + [b])",
    "{[()]}",
    "([)]",
    "())",
    "(()",
    "",
]
for text in tests:
    print(repr(text), "=>", check_brackets(text))
```

**Đặc tả của hàm:**

- Chỉ kiểm tra ba kiểu ngoặc `()`, `[]`, `{}`. Các ký tự khác được **bỏ qua**, kể cả chữ cái, khoảng trắng và toán tử.
- Vị trí trong kết quả là chỉ số **bắt đầu từ 0**, tính theo **ký tự Python được duyệt**, không phải offset byte UTF-8.
- `mismatched_closing` xảy ra khi có dấu mở ở đỉnh nhưng khác loại dấu cần đóng; `unexpected_closing` xảy ra khi gặp dấu đóng mà stack đã rỗng.
- `unclosed_opening` được báo **sau khi đọc hết chuỗi**, tại dấu mở chưa đóng nằm trên đỉnh. Nếu còn nhiều dấu mở, hàm trả vị trí của dấu mở chưa đóng gần cuối nhất.
- Một dấu đóng sai loại **không được phép** ghép với dấu mở nằm sâu hơn trong stack. Hàm kết thúc khi phát hiện lỗi đầu tiên theo thứ tự duyệt.

### 5.1. Bất biến của vòng lặp

Sau khi xử lý `k` ký tự đầu, với giả định chưa phát hiện lỗi:

> Stack chứa **chính xác các dấu mở chưa ghép** trong phần đầu vào đã đọc, theo thứ tự xuất hiện của chúng. Phần tử đỉnh là dấu mở gần nhất còn đang chờ dấu đóng.

Ta kiểm tra bất biến theo ba bước:

1. **Khởi tạo:** trước khi đọc ký tự nào, chưa có dấu mở, stack rỗng; bất biến đúng.
2. **Duy trì:** gặp dấu mở thì thêm đúng dấu chưa ghép; gặp dấu đóng đúng loại thì loại bỏ dấu mở trên đỉnh; ký tự khác không thay đổi trạng thái. Nếu dấu đóng sai loại hoặc stack rỗng, quy tắc ghép không thể tiếp tục đúng, nên báo lỗi.
3. **Kết thúc:** nếu hết chuỗi mà stack rỗng, mọi dấu mở đã có dấu đóng phù hợp, đúng thứ tự. Nếu stack còn phần tử, tồn tại dấu mở chưa được đóng; chuỗi không hợp lệ.

Lập luận này cho thấy **vì sao stack là đủ**, không chỉ cho thấy một đoạn mã chạy được vài ví dụ.

### 5.2. Thời gian và bộ nhớ

Gọi `n` là số ký tự, `d` là **độ sâu ngoặc mở chưa đóng lớn nhất** trong quá trình quét.

| Thành phần | Độ phức tạp | Giải thích |
| --- | --- | --- |
| Duyệt chuỗi | `O(n)` | Mỗi ký tự được xem tối đa một lần |
| Push/pop/peek | `O(1)` điển hình | Mỗi dấu mở được push tối đa một lần và pop tối đa một lần |
| Tổng thời gian | `O(n)` | Các phép xử lý trên mỗi ký tự là hằng số, theo mô hình stack thông thường |
| Bộ nhớ stack | `O(d)` | Chỉ giữ dấu mở chưa đóng |
| Trường hợp xấu nhất | `O(n)` bộ nhớ | Nếu toàn bộ `n` ký tự đều là dấu mở |

Với stack dùng mảng động, `push` cuối có thể gặp lần resize `O(d)` riêng lẻ; phân tích `O(n)` tổng vẫn đúng khi chiến lược tăng capacity cho thời gian thêm cuối **amortized `O(1)`**.

### 5.3. Lưu ý với mã nguồn thực tế

Hàm `check_brackets` trên là bộ kiểm tra **chuỗi ngoặc trừu tượng**, **không phải parser đầy đủ của Python, JavaScript hay C++**.

Ví dụ:

```python
sample = 'print(")")'
print(check_brackets(sample))
# Không hợp lệ theo phiên bản đơn giản:
# Dấu ')' nằm trong chuỗi ký tự vẫn bị tính như ngoặc.
```

Trong trình phân tích mã nguồn thật, cần có bước **phân tích từ vựng** (*lexing/tokenization*) để bỏ qua ngoặc xuất hiện trong string literal, comment hoặc biểu diễn đặc biệt của ngôn ngữ. Đồng thời phải xử lý escape `\`, các dạng dấu nháy, chuỗi nhiều dòng, nội suy biểu thức và quy tắc ngôn ngữ cụ thể.

Kỹ thuật vẫn là stack; khác biệt nằm ở **thông tin được đưa vào stack** và **những token được coi là dấu ngoặc có ý nghĩa cú pháp**. Việc chỉ thêm điều kiện “đang ở trong cặp dấu nháy” thường không đủ cho mọi ngôn ngữ.

## 6. Bài toán thứ hai: stack lưu trạng thái xử lý còn dang dở

Khi một hàm gọi một hàm khác, hệ thống cần nhớ **trở lại đâu** và **các biến cục bộ nào còn cần dùng**. Trong một trình duyệt cây theo chiều sâu, khi gặp nút con, ta cần xử lý con trước rồi tiếp tục từ **đứa con kế tiếp** của nút cha.

Một **khung trạng thái** (*frame*) thường gồm:

- **Đối tượng hiện tại**: nút cây, đỉnh đồ thị, tác vụ hoặc biểu thức.
- **Tiến độ**: chỉ số nhánh con tiếp theo hoặc bước xử lý tiếp theo.
- **Ngữ cảnh**: kết quả trung gian, giá trị cần phục hồi, biến cục bộ cần giữ lại.
- **Giai đoạn**: chẳng hạn `ENTER` (bắt đầu xử lý), `CHILDREN` (đang xử lý con), `EXIT` (kết thúc).

Ví dụ đang duyệt cây:

```text
             A
           /   \
          B     C
         /
        D

Khi đang ở D:

Đáy stack       [A, con tiếp theo = C]
                [B, không còn con nào sau D]
Đỉnh stack      [D, chưa xử lý xong]
```

Sau khi hoàn tất `D`, ta pop khung của `D` và quay lại `B`. Xong `B`, pop khung của `B` và tiếp tục `A` để xử lý `C`. Đây chính là LIFO của **công việc đang treo**, thay vì LIFO của các dấu mở.

**Chú ý:** stack dữ liệu (*stack ADT*) không phải khái niệm đồng nhất với **call stack** (vùng trạng thái lời gọi hàm do runtime quản lý). Ta có thể cài stack dữ liệu bằng mảng động trên heap memory, rồi dùng nó để mô phỏng nhiều hành vi của lời gọi đệ quy.

## 7. Duyệt cây không dùng đệ quy: mỗi khung lưu vị trí con kế tiếp

Giả sử có cây gốc, mỗi nút lưu danh sách con theo thứ tự. Ta muốn ghi hai sự kiện:

- `enter(node)`: bắt đầu xử lý nút.
- `exit(node)`: đã xử lý xong **toàn bộ** các con của nút.

Nếu chỉ lưu tên nút, sau khi quay về nút cha ta có thể không biết còn con nào chưa xử lý. Vì vậy mỗi khung gồm `(node, next_child_index)`.

### 7.1. Thuật toán

```text
Đặt khung (root, 0) lên stack
Ghi sự kiện enter(root)

Trong khi stack không rỗng:
    (node, i) = khung ở đỉnh
    nếu i bằng số con của node:
        ghi exit(node)
        pop khung của node
    ngược lại:
        child = con thứ i của node
        cập nhật khung đỉnh để next_child_index = i + 1
        ghi enter(child)
        push (child, 0)
```

Ta **tăng chỉ số con kế tiếp của cha trước khi đi xuống con**. Vì thế khi khung con bị pop, cha tiếp tục chính xác tại con chưa xử lý tiếp theo, không xử lý lại con cũ.

### 7.2. Ví dụ Python

```python
def walk_tree_events(tree, root):
    # Tiền điều kiện: tree là cây gốc hữu hạn, không có chu trình;
    # mỗi con xuất hiện trong tập khóa, và nút con có đúng một cha.
    if root not in tree:
        raise KeyError("Không tìm thấy gốc")

    events = [("enter", root)]
    # Frame là [node, next_child_index].
    stack = [[root, 0]]

    while stack:
        node, next_child_index = stack[-1]
        children = tree[node]

        if next_child_index == len(children):
            events.append(("exit", node))
            stack.pop()
            continue

        child = children[next_child_index]
        stack[-1][1] = next_child_index + 1
        events.append(("enter", child))
        stack.append([child, 0])

    return events


tree = {
    "A": ["B", "C"],
    "B": ["D"],
    "C": [],
    "D": [],
}

print(walk_tree_events(tree, "A"))
# [('enter', 'A'), ('enter', 'B'), ('enter', 'D'),
#  ('exit', 'D'), ('exit', 'B'), ('enter', 'C'),
#  ('exit', 'C'), ('exit', 'A')]
```

Mỗi khung của một nút lưu hai thông tin: **nút đang xử lý** và **chỉ số con tiếp theo**. Stack đảm bảo khung đang hoạt động sâu nhất ở đỉnh. Kết quả có thứ tự **vào nút trước khi duyệt con**, **ra nút sau khi duyệt hết con**.

### 7.3. Bất biến và độ phức tạp

Trong vòng lặp:

1. Stack chứa một **đường đi từ gốc tới nút đang xử lý sâu nhất**.
2. Ở mỗi khung `(node, i)`, các con có chỉ số **nhỏ hơn `i`** đã được chọn để xử lý; con số `i` là vị trí tiếp theo sẽ được chọn. Các con chưa được chọn có chỉ số **từ `i` trở đi**.
3. Khi khung con được pop, cha còn nguyên tiến độ để tiếp tục.
4. Một nút chỉ có thể phát sinh `exit` sau khi toàn bộ các con của nút đã hoàn thành.

Với cây `V` nút và `E = V - 1` cạnh, ta push và pop một lần cho mỗi nút, xem mỗi liên kết cha–con một lần. **Thời gian `O(V + E) = O(V)`**. Stack khung có kích thước theo **chiều cao cây `h`**, tức `O(h)`; nhưng danh sách `events` ở ví dụ chứa **`2V` sự kiện**, nên **toàn bộ bộ nhớ bổ sung của hàm là `O(h + V)`**. Nếu xuất sự kiện ngay qua luồng/generator thay vì lưu toàn bộ, có thể giảm phần bộ nhớ kết quả, tùy API.

Độ cao cây tính theo số nút trên đường dài nhất. Với cây suy biến dạng chuỗi, `h = V`; với cây cân bằng, `h` thường nhỏ hơn nhiều.

## 8. Khi dữ liệu là đồ thị: cần thêm trạng thái đã thăm

Ví dụ trước giả định là **cây**: không có chu trình và mỗi nút con chỉ được thăm theo một đường. Với **đồ thị**, một đỉnh có thể có nhiều đường đi tới hoặc có cạnh quay lại đỉnh đã nằm trên stack. Nếu cứ push mọi đỉnh kề, thuật toán có thể xử lý lặp vô hạn hoặc duyệt trùng.

Ta có thể dùng trạng thái:

- `WHITE = 0`: chưa được phát hiện.
- `GRAY = 1`: đã phát hiện và đang nằm trên nhánh xử lý.
- `BLACK = 2`: đã xử lý xong, không còn trong stack.

Các màu là **trạng thái thuật toán**, không phải dữ liệu đồ họa. Một đỉnh được chuyển `WHITE → GRAY` khi bắt đầu xử lý, và `GRAY → BLACK` khi hoàn thành. Trong duyệt chiều sâu có hướng, một cạnh đi tới đỉnh `GRAY` có thể cho thấy **chu trình có hướng**, nếu các giả định của DFS được thỏa.

### 8.1. DFS lặp với các khung có chỉ số hàng xóm

```python
WHITE, GRAY, BLACK = 0, 1, 2

def dfs_graph_events(adj, start):
    # Tiền điều kiện: mọi đỉnh kề đều là khóa của adj.
    if start not in adj:
        raise KeyError("Đỉnh bắt đầu không tồn tại")

    color = {node: WHITE for node in adj}
    color[start] = GRAY
    events = [("enter", start)]
    stack = [[start, 0]]

    while stack:
        node, next_index = stack[-1]
        neighbors = adj[node]

        if next_index == len(neighbors):
            color[node] = BLACK
            events.append(("exit", node))
            stack.pop()
            continue

        neighbor = neighbors[next_index]
        stack[-1][1] = next_index + 1
        if color[neighbor] == WHITE:
            color[neighbor] = GRAY
            events.append(("enter", neighbor))
            stack.append([neighbor, 0])

    return events


graph = {
    "A": ["B", "C"],
    "B": ["C"],
    "C": ["A"],
}
print(dfs_graph_events(graph, "A"))
# [('enter', 'A'), ('enter', 'B'), ('enter', 'C'),
#  ('exit', 'C'), ('exit', 'B'), ('exit', 'A')]
```

Khi `C` gặp lại `A`, `color["A"] == GRAY`, nên không đẩy `A` lần nữa. Thuật toán duyệt **thành phần có thể đi tới từ `start`**; nếu cần duyệt cả đồ thị có nhiều thành phần rời nhau, phải khởi động một lần DFS từ mỗi đỉnh còn `WHITE`.

Với danh sách kề của một đồ thị hữu hạn, thời gian xử lý từ một gốc là `O(V_r + E_r)`, trong đó `V_r` là số đỉnh đến được và `E_r` là số mục cạnh đi ra từ chúng. Bộ nhớ `color` chứa một mục cho **mọi đỉnh là khóa trong `adj`**, tức `O(V)`; stack chứa tối đa `O(V_r)` khung, và danh sách kết quả có `O(V_r)` sự kiện. Nếu `V_r = V`, thời gian trở thành `O(V + E)`.

**So với BFS:** DFS dùng **stack** để ưu tiên nhánh mới nhất, còn BFS dùng **queue** để xử lý theo lớp khoảng cách trong đồ thị không trọng số. Đổi stack thành queue không chỉ là thay API; nó thay đổi **thứ tự và ý nghĩa** của quá trình xử lý.

## 9. Lưu trạng thái để hoàn tác và quay lui

### 9.1. Undo: nhớ trạng thái trước khi sửa

Nếu một thao tác thay đổi trạng thái đối tượng, ta có thể lưu **thông tin hoàn tác** lên stack trước khi sửa. Khi người dùng yêu cầu **undo**, lấy mục gần nhất và khôi phục:

```python
document = {"title": "Bản nháp"}
undo_stack = []

def set_title(new_title):
    undo_stack.append(document["title"])  # Lưu trạng thái cũ
    document["title"] = new_title

def undo_title():
    if not undo_stack:
        raise IndexError("Không có thay đổi để hoàn tác")
    document["title"] = undo_stack.pop()


set_title("Chương 1")
set_title("Chương 1 - đã sửa")
print(document["title"])    # Chương 1 - đã sửa
undo_title()
print(document["title"])    # Chương 1
undo_title()
print(document["title"])    # Bản nháp
```

Ví dụ này đơn giản vì chỉ có **một trường chuỗi bất biến**. Trong ứng dụng thật, undo có thể lưu **lệnh đảo ngược** (*inverse command*), bản ghi trước/sau hoặc snapshot tùy mức độ cần khôi phục. Nếu trạng thái chứa đối tượng khả biến mà chỉ lưu **tham chiếu** tới nó, đối tượng vẫn có thể bị sửa và bản ghi undo không còn là ảnh chụp độc lập. Khi đó cần sao chép phần dữ liệu cần giữ hoặc ghi nhận các thay đổi cụ thể.

**Giới hạn:** stack undo một chiều chưa đủ để hỗ trợ redo, giao dịch nguyên tử, đồng bộ nhiều người dùng hoặc khôi phục sau khi tiến trình bị tắt. Redo thường cần một stack khác hoặc một lịch sử lệnh với vị trí hiện tại. Nếu có thao tác mới sau undo, chính sách thông thường là xóa lịch sử redo, nhưng đó là **quy tắc ứng dụng**, không phải bất biến của stack.

### 9.2. Quay lui (*backtracking*): cất lựa chọn và đường trở về

Trong bài toán tìm đường, thử tổ hợp hoặc giải mê cung, mỗi quyết định có thể cần một khung gồm **lựa chọn hiện tại** và **lựa chọn tiếp theo sẽ thử**. Khi nhánh hiện tại thất bại, pop để quay về trạng thái ngay trước đó.

```text
Frame:
    state = trạng thái hiện tại
    next_choice = vị trí lựa chọn kế tiếp
    restore_info = thông tin để phục hồi thay đổi đã làm

Nếu còn lựa chọn:
    cập nhật next_choice ở khung hiện tại
    áp dụng lựa chọn
    push khung cho trạng thái mới
Nếu hết lựa chọn:
    pop khung hiện tại
    khôi phục thay đổi nếu cần
```

Nếu có nhánh dùng chung đối tượng khả biến, **phục hồi trạng thái** sau mỗi lần thử là bắt buộc để những nhánh khác không bị ảnh hưởng. Các cách thực hiện gồm lưu hành động ngược, snapshot phù hợp hoặc dùng cấu trúc dữ liệu bất biến.

### 9.3. Nhận biết hai kiểu dữ liệu lưu trên stack

| Ứng dụng | Mỗi mục stack chứa gì? | Khi nào push? | Khi nào pop? |
| --- | --- | --- | --- |
| Kiểm tra ngoặc | Dấu mở, vị trí | Gặp dấu mở | Gặp dấu đóng đúng loại |
| DFS cây | Nút, chỉ số con tiếp theo | Bắt đầu xử lý nút | Đã xử lý hết con |
| DFS đồ thị | Đỉnh, chỉ số cạnh tiếp theo | Phát hiện đỉnh `WHITE` | Hoàn tất cạnh kề |
| Undo | Trạng thái cũ hoặc lệnh đảo ngược | Trước khi áp dụng sửa đổi | Có yêu cầu hoàn tác |
| Backtracking | Trạng thái, lựa chọn còn lại, thông tin phục hồi | Đi sâu vào một nhánh | Nhánh đã xong hoặc thất bại |

Điểm chung không phải mọi stack đều lưu cùng loại phần tử, mà là **công việc mới nhất cần giải quyết trước khi quay lại công việc trước đó**.

## 10. So sánh stack cài bằng mảng động và danh sách liên kết

| Tiêu chí | Stack dựa trên mảng động | Stack dựa trên danh sách liên kết đơn |
| --- | --- | --- |
| Vị trí đỉnh | Thường là cuối mảng | Thường là nút đầu |
| `push` | `O(1)` amortized; resize có thể `O(n)` | `O(1)` khi cấp phát nút thành công |
| `pop`, `peek` | Thường `O(1)` | `O(1)` |
| Bộ nhớ phụ | Capacity dự phòng và metadata mảng | Con trỏ `next` và chi phí cấp phát mỗi nút |
| Tính cục bộ bộ nhớ | Thường thuận lợi vì các ô mảng gần nhau | Nút có thể nằm phân tán |
| Giới hạn dung lượng | Tùy capacity, có thể mở rộng | Tùy bộ nhớ và chính sách cấp phát |
| Khi phù hợp | Stack thuật toán thông thường, thao tác cuối dãy | Khi đã quản lý node/pool hoặc cần đặc tính triển khai riêng |

**Stack không phải vùng nhớ call stack.** Một stack thuật toán có thể được cài bằng mảng cấp phát động. Ngược lại, các lời gọi hàm đệ quy dùng call stack do runtime quản lý, với giới hạn độ sâu và quy tắc khác. Dùng stack tường minh thường giúp kiểm soát kiểu thông tin lưu trữ và tránh một số giới hạn độ sâu đệ quy, nhưng không làm biến mất nhu cầu bộ nhớ để lưu trạng thái.

### Stack có thể là lựa chọn sai khi nào?

- Nếu bài toán cần **phục vụ yêu cầu cũ nhất trước**, đó là **FIFO**, nên dùng **queue**.
- Nếu cần **lấy công việc theo ưu tiên**, nên cân nhắc **heap/priority queue**, không phải LIFO.
- Nếu cần **tra cứu một tác vụ theo khóa** nhanh, có thể kết hợp bảng băm; riêng stack không hỗ trợ tìm theo khóa `O(1)`.
- Nếu phải truy cập tùy ý mọi phần tử theo chỉ số, cấu trúc mảng là lựa chọn cơ sở trực tiếp hơn.
- Nếu xử lý đồ thị, stack là **bộ phận điều phối duyệt**, còn danh sách kề, mảng trạng thái và các cấu trúc khác vẫn cần thiết.

## 11. Các lỗi thường gặp khi áp dụng stack

### Lỗi 1 — Chỉ đếm số ngoặc mở và đóng

`([)]` có đủ số dấu nhưng sai thứ tự ghép. Phải dùng stack để đối chiếu đúng **loại dấu mở ở đỉnh**.

### Lỗi 2 — Pop khi stack rỗng

Gặp `)` ngay đầu chuỗi không có dấu mở tương ứng. Kiểm tra stack không rỗng **trước khi peek/pop**, nếu không chương trình có thể báo lỗi runtime thay vì lỗi cú pháp có nghĩa.

### Lỗi 3 — Chỉ kiểm tra giữa chừng mà quên xét cuối chuỗi

`(([]` không có dấu đóng “sai” khi đang quét, nhưng vẫn còn dấu mở chưa ghép. Phải kiểm tra stack rỗng **sau vòng lặp**.

### Lỗi 4 — Ghép với một dấu mở nằm sâu hơn đỉnh

Với `([)]`, không được bỏ qua `[` để ghép `)` với `(`. Cách làm đó bỏ qua quy tắc lồng nhau và có thể chấp nhận cú pháp sai.

### Lỗi 5 — Kiểm tra ngoặc trong mã nguồn mà không tách token

Dấu ngoặc trong chuỗi ký tự, comment hoặc cú pháp escape có thể không phải ngoặc cấu trúc. Bộ kiểm tra ví dụ ở trên **chỉ phù hợp chuỗi ký tự trừu tượng**, không thay thế parser cho một ngôn ngữ cụ thể.

### Lỗi 6 — Lưu mỗi nút mà không lưu tiến độ

Trong DFS có yêu cầu tiếp tục xử lý các con kế tiếp, chỉ lưu `node` có thể khiến chương trình **xem lại con đã làm** hoặc không biết lúc nào đã xử lý hết con. Khung cần chứa `next_child_index` hoặc trạng thái tương đương.

### Lỗi 7 — Quên trạng thái đã thăm trong đồ thị

Stack không tự ngăn việc đi vào chu trình. Dùng `visited` hoặc `WHITE/GRAY/BLACK` và đánh dấu **trước khi push** đỉnh mới để tránh đưa cùng đỉnh nhiều lần.

### Lỗi 8 — Nhầm bộ nhớ stack với toàn bộ bộ nhớ thuật toán

DFS có thể chỉ cần `O(h)` khung khi duyệt cây, nhưng còn dữ liệu cây, mảng `visited` hoặc danh sách kết quả. Phải tính **các cấu trúc được giữ đồng thời**, không chỉ khung trên stack.

### Lỗi 9 — Lưu tham chiếu khả biến làm “snapshot”

Nếu một mục undo tham chiếu đến cùng list mà chương trình tiếp tục sửa, việc pop nó không khôi phục trạng thái cũ. Cần quyết định rõ **sao chép nông, sao chép sâu, bất biến hoặc lưu lệnh đảo ngược** tùy dữ liệu.

### Lỗi 10 — Sử dụng stack chung giữa các luồng mà không đồng bộ

LIFO không tự bảo đảm **thread safety**. Khi nhiều luồng cùng push/pop trên một cấu trúc có thể thay đổi, cần API concurrent hoặc cơ chế đồng bộ phù hợp.

## 12. Cách kiểm thử một giải pháp dựa trên stack

### 12.1. Trường hợp kiểm tra ngoặc

| Loại kiểm thử | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Rỗng | `""` | Hợp lệ |
| Một cặp | `"()"` | Hợp lệ |
| Nhiều loại độc lập | `"()[]{}"` | Hợp lệ |
| Lồng nhiều cấp | `"{[()]}"` | Hợp lệ |
| Dư dấu đóng | `")"` | Không hợp lệ |
| Thiếu dấu đóng | `"([{"` | Không hợp lệ |
| Sai loại ở đỉnh | `"([)]"` | Không hợp lệ |
| Ký tự khác | `"x + (y * [z])"` | Hợp lệ theo quy ước bỏ qua ký tự khác |
| Dấu ngoặc trong chuỗi nháy | `'print(")")'` | Không hợp lệ theo kiểm tra ký tự thô; parser mã nguồn có kết quả khác |

Có thể bổ sung **kiểm thử thuộc tính**:

- Với chuỗi ngoặc hợp lệ `s`, bọc nó bằng một cặp `(s)`, `[s]` hoặc `{s}` vẫn tạo chuỗi hợp lệ.
- Ghép hai chuỗi ngoặc hợp lệ liên tiếp vẫn tạo chuỗi hợp lệ.
- Khi đổi một dấu đóng thành loại không khớp với đỉnh trong một chuỗi cân bằng, bộ kiểm tra phải phát hiện sai.

Những thuộc tính này giúp tạo dữ liệu kiểm thử đa dạng, nhưng **không thay thế** các trường hợp biên và kiểm thử vị trí lỗi cụ thể.

### 12.2. Trường hợp lưu trạng thái DFS

Hãy kiểm tra:

1. Cây chỉ có một nút: phải có `enter` rồi `exit` cho đúng nút đó.
2. Cây dạng chuỗi: stack khung có thể sâu tới số nút.
3. Cây có nhiều con: thứ tự `enter/exit` phải phản ánh đúng thứ tự danh sách con.
4. Nút lá: pop ngay sau khi vào vì không còn con cần xử lý.
5. Đồ thị có cạnh vòng: một đỉnh không được push lặp liên tục.
6. Đồ thị không liên thông: chạy từ một gốc chỉ thăm các đỉnh đến được, trừ khi có vòng ngoài duyệt các gốc còn chưa thăm.
7. Bản ghi undo liên tiếp: mỗi lần hoàn tác phải trở về trạng thái **ngay trước lần sửa gần nhất**.

## 13. Quy trình chọn stack và thiết kế khung trạng thái

Khi nhận một bài toán có thao tác lồng nhau hoặc cần phục hồi tiến độ:

1. **Tìm quy tắc thứ tự.** Công việc mới nhất có phải hoàn tất trước công việc đang chờ không? Nếu đúng, LIFO là ứng viên tốt.
2. **Xác định phần tử stack.** Chỉ cần dấu mở, hay cần `(dấu, vị trí)`; chỉ cần đỉnh cây, hay cần `(nút, con kế tiếp)`?
3. **Viết bất biến.** Sau mỗi bước, stack đang mô tả chính xác những việc gì còn dang dở?
4. **Quy định điều kiện push/pop.** Khi nào một mục được tạo? Khi nào đủ điều kiện hoàn thành? Pop khi rỗng phải xử lý thế nào?
5. **Kiểm soát dữ liệu khả biến.** Frame đang giữ giá trị, tham chiếu sống hay snapshot? Điều đó ảnh hưởng undo/backtracking ra sao?
6. **Phân tích chi phí.** Mỗi mục được push và pop bao nhiêu lần? Độ sâu tối đa là bao nhiêu? Có `visited`, queue hoặc kết quả phụ cần tính bộ nhớ không?
7. **Kiểm thử biên.** Chuỗi rỗng, ngoặc sai loại, đồ thị có chu trình, cây sâu và lịch sử undo rỗng.

## 14. Bài tập tự kiểm tra

**Bài 1 — Theo dấu stack.** Với chuỗi `"{(a+[b])}"`, hãy ghi stack sau mỗi ký tự là dấu ngoặc và cho biết kết quả cuối cùng.

**Bài 2 — Phân loại lỗi.** Dùng quy tắc trong bài để tìm loại lỗi đầu tiên và vị trí 0-based cho các chuỗi `"]"`, `"([)]"`, `"(()"` và `"()}"`. Nếu còn dấu mở khi hết chuỗi, vị trí nào được báo theo hàm `check_brackets`?

**Bài 3 — Chứng minh tính đúng.** Phát biểu bất biến của stack sau khi đã quét `k` ký tự của chuỗi ngoặc. Dùng nó để giải thích vì sao chuỗi hợp lệ khi đọc hết và stack rỗng.

**Bài 4 — Độ phức tạp.** Cho chuỗi dài `n` có độ sâu lồng nhau lớn nhất `d`. Phân tích thời gian và bộ nhớ của thuật toán kiểm tra ngoặc. Khi nào bộ nhớ đạt `Θ(n)`?

**Bài 5 — Sửa khung DFS.** Cây `A → [B, C]`, `B → [D, E]`, `C, D, E` đều là lá. Viết danh sách sự kiện `enter/exit` theo thứ tự xuất hiện, và ghi tiến độ khung của `A` sau khi `B` hoàn tất.

**Bài 6 — Đồ thị có chu trình.** Cho danh sách kề `{0: [1], 1: [2], 2: [0]}`. Điều gì xảy ra nếu DFS lặp không có `visited` hoặc màu? Giải thích ý nghĩa của `GRAY` khi thăm lại đỉnh `0` từ `2`.

**Bài 7 — Undo.** Một ứng dụng lưu tham chiếu đến một list lên `undo_stack`, sau đó tiếp tục thay đổi chính list đó. Vì sao không thể coi mục stack là ảnh chụp trạng thái cũ? Hãy nêu ít nhất hai cách thiết kế lại.

**Bài 8 — Chọn kiểu dữ liệu.** Với ba hệ thống: lịch sử undo, hệ thống xử lý công việc FIFO và bộ xử lý công việc theo mức ưu tiên, hãy chọn lần lượt stack, queue hoặc priority queue và giải thích **bất biến thứ tự** của từng hệ thống.

**Bài 9 — Mở rộng bài.** Thiết kế bộ kiểm tra ngoặc của một ngôn ngữ có chuỗi ký tự và comment. Phác thảo bước lexer cần làm để chỉ đưa các token ngoặc **có ý nghĩa cấu trúc** đến stack; không cần cài đặt parser đầy đủ.

### Gợi ý đối chiếu

- **Bài 2:** `"]"`: `unexpected_closing` ở 0; `"([)]"`: `mismatched_closing` tại 2; `"(()"`: `unclosed_opening` tại 0; `"()}"`: `unexpected_closing` tại 2.
- **Bài 4:** thời gian `O(n)`, bộ nhớ stack `O(d)`, và `d = n` khi tất cả ký tự đều là dấu mở.
- **Bài 5:** `enter A, enter B, enter D, exit D, enter E, exit E, exit B, enter C, exit C, exit A`. Khi `B` hoàn tất, khung của `A` có `next_child_index = 1` để xử lý `C`.
- **Bài 6:** nếu không ghi nhận đã thăm, có thể push `0 → 1 → 2 → 0` lặp vô hạn. `GRAY` nghĩa là đỉnh đang thuộc đường xử lý hiện tại.

## 15. Ghi nhớ

**Stack** duy trì trật tự **LIFO**: phần tử mới nhất chưa hoàn thành nằm ở đỉnh. Khi kiểm tra dấu ngoặc, stack lưu **các dấu mở chưa ghép**; gặp dấu đóng thì đối chiếu với đỉnh, và chuỗi chỉ hợp lệ nếu không phát hiện sai loại/dư dấu đóng và stack rỗng khi hết đầu vào. Khi xử lý cây, đồ thị hoặc thuật toán quay lui, mỗi mục stack có thể là **khung trạng thái** gồm nút, tiến độ, kết quả trung gian và thông tin phục hồi; pop giúp quay về tác vụ trước. Muốn dùng đúng, phải xác định **bất biến**, thời điểm push/pop, nhu cầu phát hiện chu trình, chi phí bộ nhớ theo độ sâu và tính khả biến của dữ liệu lưu trên stack.
