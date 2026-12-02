# Duyệt cây bằng đệ quy và chi phí ngăn xếp theo chiều cao

## 1. Vì sao đệ quy phù hợp với cấu trúc cây?

Một cây được tạo từ các cây con nhỏ hơn: nút gốc có các nút con, mỗi nút con lại có thể là gốc của một cây con. Cấu trúc tự lặp này phù hợp với tư duy **đệ quy** (*recursion*): xử lý nút hiện tại, rồi gọi cùng một thuật toán trên các cây con.

Ví dụ, để duyệt toàn bộ cây, ta có thể:

1. Xử lý nút hiện tại.
2. Duyệt cây con trái.
3. Duyệt cây con phải.

Đổi thứ tự ba bước trên sẽ tạo ra những kiểu duyệt khác nhau. Khi gọi hàm đệ quy, chương trình cần lưu **nút đang xử lý**, **vị trí tiếp tục** và **các biến cục bộ** của mỗi lời gọi. Những thông tin này nằm trong **ngăn xếp lời gọi hàm** (*call stack*).

Độ sâu của cây quyết định số lời gọi đệ quy có thể đang hoạt động đồng thời. Một cây có hàng triệu nút nhưng rất cân bằng có thể chỉ cần một số lượng khung lời gọi theo logarit; một cây lệch thành chuỗi có thể cần một khung cho gần như mỗi nút.

Trong chương **Duyệt và biến đổi cây** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này giải thích các thứ tự duyệt, cách đệ quy sử dụng call stack và chi phí thời gian–bộ nhớ theo chiều cao. Các khái niệm liên hệ trực tiếp với **stack**, **queue**, cây tìm kiếm, heap và đồ thị; hiểu bất biến và chi phí của mỗi cấu trúc giúp chọn cách triển khai phù hợp.

**Sau bài học, bạn có thể:**

- Mô tả preorder, inorder và postorder trên cây nhị phân; preorder và postorder trên cây tổng quát.
- Theo dõi các lời gọi hàm đang chờ trong call stack khi duyệt cây.
- Giải thích vì sao duyệt toàn bộ cây tốn thời gian tuyến tính theo số nút, nhưng call stack chỉ cần tỷ lệ với chiều cao.
- So sánh cây cân bằng với cây suy biến thành chuỗi.
- Nhận biết giới hạn đệ quy, dữ liệu không phải cây và khi nào nên dùng stack tường minh hoặc BFS bằng queue.

## 2. Cây và giả định của thuật toán

Một **cây có gốc** (*rooted tree*) hữu hạn có một nút gốc; mỗi nút khác gốc có đúng một cha; các liên kết cha–con không tạo chu trình; mọi nút đều đi tới được từ gốc theo đúng một đường.

Trong bài, ta dùng hai kiểu biểu diễn:

- **Cây nhị phân:** mỗi nút có tối đa hai liên kết `left` và `right`.
- **Cây tổng quát:** mỗi nút có danh sách `children` chứa từ 0 con trở lên.

Ví dụ cây nhị phân:

```text
             A
           /   \
          B     C
         / \
        D   E
```

Ví dụ cây tổng quát:

```text
             A
          /  |  \
         B   C   D
        / \      |
       E   F     G
```

Các thuật toán đệ quy dưới đây giả định cấu trúc đầu vào **thực sự là cây**. Nếu một nút có thể được truy cập qua nhiều cha, hoặc có liên kết quay về tổ tiên, dữ liệu là DAG/đồ thị chứ không còn là cây thông thường. Khi đó cần quy tắc xử lý nút đã thăm và phát hiện chu trình.

### 2.1. Chiều cao và độ sâu dùng trong bài

Để không lệch một đơn vị khi phân tích call stack, bài dùng quy ước:

- Độ sâu của gốc bằng `0`.
- Chiều cao tính bằng **số cạnh** trên đường dài nhất từ nút xuống lá.
- Nút lá có chiều cao `0`.
- Cây rỗng có chiều cao `-1` theo quy ước đếm cạnh.

Nếu cây không rỗng có chiều cao `h`, đường dài nhất từ gốc đến lá có `h` cạnh và `h+1` nút.

Với cây ở hình trên, `A → B → D` có 2 cạnh, do đó chiều cao cây là `h = 2`. Một đường gọi đệ quy sâu nhất có các lời gọi cho `A`, `B`, `D`, tức **3 khung đang hoạt động**.

## 3. Đệ quy hoạt động thế nào trong call stack?

Một lời gọi hàm chưa hoàn tất phải giữ lại đủ thông tin để tiếp tục sau khi lời gọi con trả về. Một **khung lời gọi** (*stack frame*) thường chứa:

- Đối số, chẳng hạn nút hiện tại.
- Biến cục bộ, chẳng hạn kết quả của cây con trái.
- Vị trí thực thi tiếp theo sau khi lời gọi con kết thúc.
- Thông tin phục vụ khôi phục môi trường thực thi và trả kết quả.

Giả sử hàm duyệt cây gọi `visit(A)`, sau đó gọi `visit(B)`, rồi `visit(D)`. Khi đang ở `D`, các lời gọi `A` và `B` chưa kết thúc nên vẫn phải nằm trong call stack.

```text
Đáy call stack
┌──────────────────────────────┐
│ frame visit(A)               │  đang chờ duyệt cây con phải C
├──────────────────────────────┤
│ frame visit(B)               │  đang chờ duyệt cây con phải E
├──────────────────────────────┤
│ frame visit(D)               │  đang xử lý nút D
└──────────────────────────────┘
Đỉnh call stack
```

Khi `visit(D)` trả về, frame `D` được lấy khỏi stack. Chương trình quay lại frame `B` và tiếp tục tại câu lệnh sau `visit(D)`, tức lời gọi `visit(E)`. Khi `B` hoàn tất, chương trình quay lại `A` để duyệt `C`.

Đây là nguyên tắc **LIFO**: lời gọi được tạo sau cùng hoàn tất trước, rồi chương trình quay lại lời gọi đã tạo nó.

### 3.1. Đệ quy phải có trường hợp cơ sở

Một hàm đệ quy cần có **trường hợp cơ sở** (*base case*) để dừng:

```python
def visit(node):
    if node is None:
        return
    # Xử lý node và các cây con
```

Với cây nhị phân, `None` biểu diễn một liên kết con không có nút. Nếu bỏ kiểm tra này, hàm có thể tiếp tục truy cập thuộc tính của `None` hoặc gọi sai vô hạn.

### 3.2. Mỗi lời gọi giải quyết một bài toán nhỏ hơn

Với cây hợp lệ, lời gọi `visit(node.left)` và `visit(node.right)` chỉ xử lý các cây con. Những cây con này nhỏ hơn cây gốc hiện tại; một lá không có cây con nên kết thúc ngay.

Để chứng minh một thuật toán đệ quy trên cây đúng, thường cần nêu:

1. **Trường hợp cơ sở:** kết quả đúng khi nút không tồn tại hoặc là lá.
2. **Giả thuyết quy nạp:** các lời gọi trên cây con trả kết quả đúng.
3. **Bước kết hợp:** dùng kết quả các cây con và nút hiện tại để tạo kết quả đúng cho cả cây.

## 4. Ba thứ tự duyệt cây nhị phân

Với cây nhị phân, ba thứ tự duyệt DFS phổ biến được đặt tên theo thời điểm xử lý **nút hiện tại** so với hai cây con:

| Kiểu duyệt | Thứ tự | Mẫu ghi nhớ |
| --- | --- | --- |
| **Preorder** | Nút → Trái → Phải | NLR |
| **Inorder** | Trái → Nút → Phải | LNR |
| **Postorder** | Trái → Phải → Nút | LRN |

Áp dụng trên cây:

```text
             A
           /   \
          B     C
         / \
        D   E
```

| Kiểu duyệt | Kết quả |
| --- | --- |
| Preorder | `A, B, D, E, C` |
| Inorder | `D, B, E, A, C` |
| Postorder | `D, E, B, C, A` |

**Inorder là khái niệm đặc trưng của cây nhị phân** vì nó phân biệt cây con trái và phải. Với cây tổng quát có nhiều con, không có một quy ước inorder duy nhất được chấp nhận rộng rãi nếu đề bài không định nghĩa rõ.

### 4.1. Preorder: xử lý cha trước con

Trong preorder, ta xử lý nút hiện tại trước, rồi lần lượt duyệt trái và phải:

```text
PREORDER(node):
    if node == null:
        return
    VISIT(node)
    PREORDER(node.left)
    PREORDER(node.right)
```

Kết quả trên ví dụ là `A, B, D, E, C`.

Preorder phù hợp khi cần:

- Ghi lại cấu trúc cây theo thứ tự cha trước con.
- Sao chép cây: tạo nút cha rồi mới tạo các cây con.
- Tuần tự hóa cây khi định dạng lưu trữ có quy tắc biểu diễn nút rỗng hoặc cấu trúc con.
- Xử lý cấu hình, thư mục hoặc cấu trúc lồng nhau từ ngoài vào trong.

### 4.2. Inorder: cây con trái trước, nút ở giữa

```text
INORDER(node):
    if node == null:
        return
    INORDER(node.left)
    VISIT(node)
    INORDER(node.right)
```

Với ví dụ, kết quả là `D, B, E, A, C`.

Trong **cây tìm kiếm nhị phân (BST)** thỏa bất biến khóa trái nhỏ hơn nút và khóa phải lớn hơn nút (hoặc có quy tắc xử lý khóa trùng nhất quán), inorder cho các khóa theo thứ tự tăng dần.

Inorder không tự sắp xếp một cây nhị phân bất kỳ. Nếu không có bất biến BST, kết quả chỉ là thứ tự duyệt trái–nút–phải.

### 4.3. Postorder: xử lý con trước cha

```text
POSTORDER(node):
    if node == null:
        return
    POSTORDER(node.left)
    POSTORDER(node.right)
    VISIT(node)
```

Kết quả trên ví dụ là `D, E, B, C, A`.

Postorder phù hợp khi kết quả của nút cha phụ thuộc kết quả các con:

- Tính kích thước hoặc chiều cao cây con.
- Giải phóng cây theo cách con được xử lý trước cha trong môi trường quản lý bộ nhớ thủ công.
- Tính biểu thức dạng cây: hoàn tất các toán hạng trước phép toán.
- Tính kích thước thư mục bằng cách cộng kích thước các thư mục con.

### 4.4. Theo dấu call stack với preorder

Với preorder trên cây ví dụ, thứ tự các sự kiện chính là:

```text
Gọi visit(A)
  VISIT A
  Gọi visit(B)
    VISIT B
    Gọi visit(D)
      VISIT D
    D trả về
    Gọi visit(E)
      VISIT E
    E trả về
  B trả về
  Gọi visit(C)
    VISIT C
  C trả về
A trả về

Thứ tự VISIT: A, B, D, E, C
```

Khi lời gọi con trả về, chương trình tiếp tục ở frame cha. Các câu lệnh sau lời gọi con **không mất đi**; vị trí tiếp tục là một phần của trạng thái lời gọi.

## 5. Cài đặt ba kiểu duyệt bằng Python

Dùng một lớp nút nhị phân đơn giản:

```python
class BinaryNode:
    def __init__(self, value, left=None, right=None):
        self.value = value
        self.left = left
        self.right = right


def preorder(node, visit):
    if node is None:
        return
    visit(node.value)
    preorder(node.left, visit)
    preorder(node.right, visit)


def inorder(node, visit):
    if node is None:
        return
    inorder(node.left, visit)
    visit(node.value)
    inorder(node.right, visit)


def postorder(node, visit):
    if node is None:
        return
    postorder(node.left, visit)
    postorder(node.right, visit)
    visit(node.value)


root = BinaryNode(
    "A",
    left=BinaryNode(
        "B",
        left=BinaryNode("D"),
        right=BinaryNode("E"),
    ),
    right=BinaryNode("C"),
)

pre = []
ino = []
post = []
preorder(root, pre.append)
inorder(root, ino.append)
postorder(root, post.append)

print(pre)   # ['A', 'B', 'D', 'E', 'C']
print(ino)   # ['D', 'B', 'E', 'A', 'C']
print(post)  # ['D', 'E', 'B', 'C', 'A']
```

Ở đây hàm `visit` là callback. Ví dụ `pre.append` thêm giá trị vào list kết quả. Cách này giúp tách **chi phí duyệt cây** khỏi **cách lưu kết quả**:

- Các lời gọi đệ quy giữ tối đa một đường từ gốc xuống nút đang xử lý: `O(h+1)` frame.
- Ba list `pre`, `ino`, `post` chứa kết quả: mỗi list có `O(n)` phần tử.
- Nếu chỉ in, cộng dồn hoặc gửi kết quả qua callback và không lưu lại toàn bộ, phần bộ nhớ kết quả có thể không cần `O(n)`.

Không nên viết hàm trả về list bằng cách nối các list con một cách lặp đi lặp lại nếu không phân tích chi phí sao chép. Ví dụ `return [node.value] + left_result + right_result` có thể tạo nhiều list trung gian và sao chép phần tử nhiều lần; tổng thời gian có thể vượt `O(n)`.

## 6. Duyệt cây tổng quát bằng đệ quy

Với cây tổng quát, mỗi nút có danh sách con. Ta vẫn có thể duyệt **preorder** và **postorder**:

**Preorder tổng quát:** xử lý nút hiện tại, sau đó lần lượt duyệt từng cây con theo thứ tự danh sách.

```python
def preorder_general(node, visit):
    if node is None:
        return

    visit(node.value)
    for child in node.children:
        preorder_general(child, visit)
```

**Postorder tổng quát:** duyệt tất cả cây con trước, rồi xử lý nút hiện tại.

```python
def postorder_general(node, visit):
    if node is None:
        return

    for child in node.children:
        postorder_general(child, visit)
    visit(node.value)
```

Ví dụ:

```python
class TreeNode:
    def __init__(self, value, children=None):
        self.value = value
        self.children = children if children is not None else []


tree = TreeNode("A", [
    TreeNode("B", [TreeNode("E"), TreeNode("F")]),
    TreeNode("C"),
    TreeNode("D", [TreeNode("G")]),
])

pre = []
post = []
preorder_general(tree, pre.append)
postorder_general(tree, post.append)

print(pre)   # ['A', 'B', 'E', 'F', 'C', 'D', 'G']
print(post)  # ['E', 'F', 'B', 'C', 'G', 'D', 'A']
```

**Thứ tự các anh chị em** trong kết quả phụ thuộc thứ tự của `children`. Nếu danh sách con thay đổi thứ tự, preorder và postorder cũng thay đổi theo.

### 6.1. Vì sao cây tổng quát không có inorder mặc định?

Trong cây nhị phân, ta có đúng hai vị trí con có vai trò riêng: trái và phải. Inorder được định nghĩa là **trái → nút → phải**.

Với nút có 4 con, ta có nhiều cách đặt nút hiện tại vào giữa các cây con: trước tất cả, sau tất cả, giữa con thứ nhất và phần còn lại, hoặc theo một quy tắc riêng. Không có một lựa chọn tự nhiên duy nhất cho mọi bài toán.

Vì vậy, nếu đề bài yêu cầu “inorder của cây tổng quát”, cần **định nghĩa thứ tự cụ thể** trước khi viết thuật toán.

## 7. Vì sao thời gian duyệt là O(n)?

Gọi `n` là số nút của cây:

- Mỗi nút không rỗng được xử lý đúng một lần.
- Mỗi liên kết cha–con được đi qua một số lần hằng số trong thuật toán duyệt chuẩn.
- Với cây có gốc, số cạnh bằng `n-1` nếu cây không rỗng.
- Mỗi lần gọi trên `None` kết thúc ngay; số lời gọi cơ sở này cũng tỷ lệ với số liên kết con được kiểm tra.

Do đó preorder, inorder, postorder trên cây nhị phân và preorder/postorder trên cây tổng quát đều có:

\[
\boxed{T(n)=O(n)}.
\]

Nếu callback `visit` có chi phí `O(1)`. Nếu callback tự thực hiện tìm kiếm, ghi file hoặc một phép toán khác, cần cộng chi phí đó vào tổng thời gian.

**Điểm quan trọng:** cây lệch không làm thuật toán duyệt bớt xử lý nút. Dù cây cân bằng hay thành chuỗi, muốn duyệt tất cả `n` nút vẫn cần ít nhất `Ω(n)` thời gian. Hình dạng cây chủ yếu ảnh hưởng **độ sâu lời gọi và bộ nhớ call stack**.

## 8. Chi phí call stack phụ thuộc chiều cao cây

### 8.1. Một đường đi là giới hạn số frame đồng thời

Trong DFS đệ quy, chương trình chỉ đi sâu vào **một cây con tại một thời điểm**. Các cây con còn lại chưa được xử lý sẽ được giữ dưới dạng vị trí tiếp tục trong frame của cha.

Vì vậy, số frame đồng thời không bằng tổng số nút; nó bị chặn bởi số nút trên đường từ gốc đến nút hiện tại.

Nếu chiều cao theo cạnh là `h`:

- Đường sâu nhất có `h+1` nút.
- Call stack có tối đa khoảng `h+1` lời gọi `visit(node)` đang hoạt động, cộng một lượng hằng số tùy cách cài.
- Bộ nhớ call stack phụ là `O(h+1)`, thường viết gọn `O(h)` với cây không rỗng và `h≥0`.

### 8.2. Cây cân bằng và cây suy biến

Xét hai cây có cùng `n=7` nút:

```text
Cây nhị phân cân bằng:         Cây suy biến dạng chuỗi:

          A                           A
        /   \                           \
       B     C                           B
      / \   / \                            \
     D   E F   G                             C
                                               \
                                                D
                                                 \
                                                  E
                                                   \
                                                    F
                                                     \
                                                      G

h = 2 cạnh                    h = 6 cạnh
frame tối đa ≈ 3              frame tối đa ≈ 7
```

Với cây nhị phân cân bằng, chiều cao có bậc `O(log n)`, nên call stack thường là `O(log n)`. Với cây lệch thành chuỗi, `h=n-1`, nên call stack là `O(n)`.

| Hình dạng cây | Chiều cao theo cạnh | Số frame sâu nhất (xấp xỉ) | Call stack |
| --- | ---: | ---: | --- |
| Cây nhị phân cân bằng | `O(log n)` | `O(log n)` | `O(log n)` |
| Cây nhị phân suy biến | `n-1` | `n` | `O(n)` |
| Cây tổng quát hình sao | `1` | Khoảng 2 | `O(1)` |
| Cây tổng quát dạng chuỗi | `n-1` | `n` | `O(n)` |

**Cây hình sao** có thể chứa rất nhiều nút con ở gốc nhưng độ sâu đệ quy vẫn nhỏ: vòng lặp duyệt các con lần lượt, không gọi đệ quy đồng thời cho tất cả chúng. Đây là lý do **độ rộng** không trực tiếp làm tăng số frame đệ quy.

### 8.3. Ví dụ số lượng frame

Với cây một nhánh có `n=100.000` nút:

- Thời gian duyệt: vẫn `O(100.000)`.
- Độ sâu lớn nhất: `99.999` cạnh.
- Một lời gọi đệ quy thông thường cho mỗi nút trên nhánh: gần `100.000` frame đồng thời.

Với cây nhị phân cân bằng có khoảng `n=100.000` nút, chiều cao chỉ khoảng vài chục cạnh; số frame sâu nhất nhỏ hơn rất nhiều.

Đây là phân tích **tiệm cận**, không khẳng định một chương trình cụ thể chắc chắn chạy được với 100.000 frame. Runtime, kích thước frame và giới hạn stack quyết định ngưỡng thực tế.

## 9. Phân tích bộ nhớ đầy đủ: call stack không phải toàn bộ bộ nhớ

Khi báo độ phức tạp bộ nhớ, phải nói rõ đang tính **bộ nhớ phụ** nào:

| Thành phần | Bộ nhớ | Có phụ thuộc chiều cao không? |
| --- | --- | --- |
| Các nút cây đầu vào | `O(n)` | Không; đã tồn tại trước khi duyệt |
| Call stack của DFS đệ quy | `O(h+1)` | Có |
| List lưu thứ tự duyệt tất cả nút | `O(n)` | Không |
| Bộ đếm hoặc biến tạm mỗi frame | `O(1)` mỗi frame | Tổng theo số frame là `O(h+1)` |
| Queue của BFS | `O(w)` trong đó `w` là độ rộng lớn nhất cần giữ | Phụ thuộc bề rộng, không chỉ chiều cao |

Nếu hàm chỉ gọi callback và không lưu kết quả, **bộ nhớ phụ chủ yếu là call stack `O(h+1)`**. Nếu tạo một list chứa thứ tự duyệt, tổng bộ nhớ phụ thành `O(n+h) = O(n)`.

### 9.1. Độ rộng khác chiều cao

**Độ rộng** (*width*) của một tầng là số nút ở tầng đó; độ rộng lớn nhất là số nút nhiều nhất trên một tầng.

Trong cây hình sao có 1 gốc và `n-1` lá:

- Chiều cao theo cạnh là `1`.
- DFS đệ quy chỉ có một lời gọi gốc và một lời gọi con đang hoạt động tại một thời điểm: `O(1)` frame.
- BFS có thể đưa gần `n-1` nút lá vào queue sau khi mở rộng gốc: `O(n)` bộ nhớ queue.

Vì vậy:

- **DFS đệ quy:** call stack theo chiều cao.
- **BFS:** queue theo số nút chờ, thường được chặn bởi độ rộng.

Không được lấy kết luận `O(h)` của đệ quy áp dụng cho queue BFS.

### 9.2. Đệ quy có trả về kết quả và chi phí trung gian

Một hàm tính kích thước cây:

```python
def count_nodes(node):
    if node is None:
        return 0
    return (
        1
        + count_nodes(node.left)
        + count_nodes(node.right)
    )
```

Mỗi frame giữ kết quả trả về từ cây con trái trong lúc chờ cây con phải, cùng các biến cần thiết để hoàn tất phép cộng. Số frame vẫn tỷ lệ với `h+1`; phép cộng và trả về mỗi nút là hằng số, nên tổng thời gian `O(n)`.

Nếu thay bằng:

```python
def collect_values(node):
    if node is None:
        return []
    return (
        [node.value]
        + collect_values(node.left)
        + collect_values(node.right)
    )
```

các list trung gian có thể sao chép lại phần tử ở nhiều mức. **Đệ quy không tự bảo đảm thời gian tuyến tính**; cần phân tích cả công việc ngoài lời gọi con. Dùng callback, generator phù hợp hoặc một buffer kết quả được truyền vào thường tránh được kiểu nối list tốn kém này.

## 10. Cài đặt duyệt không đệ quy bằng stack tường minh

Nếu cây có thể rất sâu, ta có thể chuyển call stack ngầm của runtime thành **stack dữ liệu** do chương trình tự quản lý. Ví dụ preorder nhị phân:

```python
def preorder_iterative(root, visit):
    if root is None:
        return

    stack = [root]
    while stack:
        node = stack.pop()
        visit(node.value)

        # Đẩy phải trước để trái được pop và xử lý trước.
        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)
```

Thứ tự vẫn là **nút → trái → phải**, bởi stack LIFO lấy `left` ra trước sau khi ta đẩy `right` rồi `left`.

Với cây nhị phân, stack trong cách cài này thường có kích thước `O(h)` cho DFS preorder chuẩn, nhưng với cây tổng quát, nếu đẩy **tất cả con** của một nút lên stack cùng lúc thì có thể giữ nhiều anh chị em đang chờ; để giữ trạng thái theo một đường đi và tiến độ con, dùng frame `(node, next_child_index)`.

### 10.1. Frame tường minh cho cây tổng quát

```python
def preorder_general_iterative(root, visit):
    if root is None:
        return

    # Frame lưu nút và chỉ số con kế tiếp.
    stack = [[root, 0]]
    visit(root.value)

    while stack:
        node, index = stack[-1]
        if index == len(node.children):
            stack.pop()
            continue

        child = node.children[index]
        stack[-1][1] += 1
        visit(child.value)
        stack.append([child, 0])
```

Stack frame chỉ lưu **đường đang hoạt động** và vị trí con kế tiếp. Vì vậy bộ nhớ phụ là `O(h+1)`, kể cả khi một nút có rất nhiều con. Mã giả và mã Python trên giả định cấu trúc đầu vào là cây, không có chu trình hoặc nút dùng chung giữa nhiều cha.

### 10.2. Đệ quy và stack tường minh

| Tiêu chí | Đệ quy | Stack tường minh |
| --- | --- | --- |
| Lưu trạng thái | Runtime lưu frame | Chương trình lưu đối tượng/frame |
| Cách diễn đạt | Gần với định nghĩa cây, ngắn gọn | Kiểm soát thứ tự và tiến độ rõ hơn |
| Chi phí stack | `O(h+1)` frame | Phụ thuộc nội dung stack; frame theo đường đi là `O(h+1)` |
| Giới hạn độ sâu | Bị giới hạn bởi runtime/call stack | Không dùng call stack sâu, nhưng vẫn cần RAM cho stack |
| Tiếp tục sau mỗi con | Runtime tự lưu vị trí câu lệnh | Cần lưu `next_child_index` hoặc trạng thái tương đương |
| Phù hợp | Cây vừa phải, định nghĩa đệ quy rõ | Cây sâu, cần kiểm soát, hoặc mô phỏng nhiều trạng thái |

**Chuyển sang stack tường minh không loại bỏ chi phí bộ nhớ theo chiều cao.** Nó chỉ thay nơi lưu trạng thái và giúp tránh giới hạn đệ quy của ngôn ngữ/runtime.

## 11. Khi nào đệ quy có thể gây vấn đề?

### 11.1. Cây suy biến và giới hạn recursion

Một cây dây có chiều cao `n-1`. Đệ quy duyệt cây phải giữ gần `n` frame cùng lúc. Với cây rất sâu, runtime có thể phát sinh lỗi vượt giới hạn đệ quy hoặc tràn stack.

Trong Python, `RecursionError` có thể xuất hiện khi vượt giới hạn đệ quy của interpreter. Không nên mặc định tăng giới hạn là giải pháp: mỗi frame vẫn tiêu tốn bộ nhớ, và giới hạn stack của môi trường có thể vẫn tồn tại.

### 11.2. Tail recursion không phải lúc nào cũng được tối ưu

Một số ngôn ngữ/compiler có thể tối ưu lời gọi đệ quy ở vị trí cuối hàm (*tail-call optimization*). Nhưng:

- Không phải ngôn ngữ nào cũng hỗ trợ.
- Không phải runtime nào cũng bật hoặc bảo đảm tối ưu.
- Duyệt cây thường cần xử lý thêm một cây con hoặc kết hợp kết quả **sau khi** lời gọi con trả về, nên không đơn giản là một lời gọi đuôi duy nhất.

Vì vậy, khi phân tích một chương trình, hãy tính theo **call stack thực tế của ngôn ngữ**; không tự giả định tail-call optimization.

### 11.3. Đầu vào không phải cây

Nếu một nút trỏ ngược về tổ tiên, đệ quy có thể lặp vô hạn cho tới khi runtime dừng vì tràn stack. Nếu hai cha cùng trỏ đến một nút, hàm có thể duyệt nút đó nhiều lần.

Với đồ thị, cần dùng `visited` hoặc trạng thái `WHITE/GRAY/BLACK` phù hợp. Với DAG, cần quyết định muốn xử lý **mỗi đường đi** hay **mỗi nút duy nhất**; hai mục tiêu cho kết quả và chi phí khác nhau.

### 11.4. Sửa cây trong khi đang duyệt

Nếu callback xóa, thay hoặc thêm con vào nút hiện tại trong lúc vòng lặp `for child in node.children` đang chạy, thứ tự duyệt có thể thay đổi hoặc bỏ sót nút. API cần quy định:

- Cấm sửa cấu trúc trong lúc duyệt.
- Duyệt trên snapshot của danh sách con.
- Hoặc định nghĩa rõ hành vi khi cấu trúc thay đổi.

Snapshot có thể cần thêm bộ nhớ tỷ lệ với số con được sao chép.

### 11.5. Tác dụng phụ và ngoại lệ

Nếu callback ném ngoại lệ, các frame đệ quy sẽ được tháo khi ngoại lệ lan truyền, nhưng phần còn lại của cây có thể chưa được duyệt. Nếu thuật toán đang biến đổi cây, cần xem xét tính nhất quán khi bị dừng giữa chừng.

## 12. Biến đổi cây cũng thường dùng đệ quy

Duyệt chỉ quan sát hoặc gọi callback; **biến đổi** trả về cây mới hoặc sửa cấu trúc hiện tại. Cách thiết kế đệ quy vẫn dựa trên cây con.

### 12.1. Đếm nút và tính chiều cao

```python
def count_nodes(node):
    if node is None:
        return 0
    return (
        1
        + count_nodes(node.left)
        + count_nodes(node.right)
    )


def height_edges(node):
    if node is None:
        return -1
    return 1 + max(
        height_edges(node.left),
        height_edges(node.right),
    )
```

Với quy ước chiều cao đếm cạnh, `height_edges(None) = -1`, do đó nút lá có chiều cao `1 + max(-1, -1) = 0`. Công thức này là ví dụ cho thấy **quy ước cây rỗng** giúp thống nhất trường hợp cơ sở.

### 12.2. Tạo cây phản chiếu

Phản chiếu cây nhị phân đổi vị trí cây con trái và phải tại mọi nút:

```python
def mirror(node):
    if node is None:
        return None

    return BinaryNode(
        node.value,
        left=mirror(node.right),
        right=mirror(node.left),
    )
```

Đây là cách tạo **cây mới** (không sửa cây gốc). Mỗi nút được tạo đúng một lần nên thời gian `O(n)`. Call stack sâu tối đa `O(h+1)`; cây kết quả cần `O(n)` bộ nhớ riêng.

Nếu muốn sửa tại chỗ:

```python
def mirror_in_place(node):
    if node is None:
        return
    node.left, node.right = node.right, node.left
    mirror_in_place(node.left)
    mirror_in_place(node.right)
```

Phiên bản tại chỗ không tạo nút mới nhưng **thay đổi cấu trúc đầu vào**. Nếu có tham chiếu khác đang dùng cây hoặc đang duyệt cây, cần cân nhắc tác động của thay đổi.

### 12.3. Tính tổng các giá trị

Nếu mỗi nút chứa số, tổng cây là:

\[
sum(v)=value(v)+sum(left(v))+sum(right(v)).
\]

Trường hợp cơ sở là cây rỗng có tổng 0. Mỗi nút được đọc một lần, nên thời gian `O(n)`; bộ nhớ call stack `O(h+1)`, không tính cây đầu vào.

## 13. So sánh DFS đệ quy với BFS

DFS đệ quy và BFS có thứ tự xử lý khác nhau:

| Thuộc tính | DFS đệ quy | BFS |
| --- | --- | --- |
| Cấu trúc điều phối | Call stack | Queue |
| Thứ tự | Đi sâu một nhánh rồi quay lui | Theo từng tầng từ gần gốc tới xa |
| Đại lượng dễ tính | Postorder cho height/kết quả từ con | Depth và khoảng cách theo số cạnh trong cây/đồ thị không trọng số |
| Bộ nhớ phụ | `O(h+1)` call stack | `O(w)` queue theo độ rộng lớn nhất |
| Khi hữu ích | Xử lý lồng nhau, kết quả phụ thuộc cây con | Tìm theo tầng, tìm đường ít cạnh trong cây/đồ thị không trọng số |

Trong cây có gốc, BFS gán:

\[
depth(root)=0,\qquad depth(child)=depth(parent)+1.
\]

Để tính chiều cao của mọi nút, postorder DFS thuận tiện vì **con hoàn tất trước cha**. BFS không sai, nhưng nếu chỉ đi từ trên xuống thì chưa có chiều cao của các con để tính ngay cho cha; có thể lưu thứ tự rồi xử lý ngược.

**Đừng nhầm call stack với stack ADT:** call stack là cơ chế runtime dùng để quản lý lời gọi hàm; một stack tường minh là cấu trúc dữ liệu do chương trình tạo ra, thường cài bằng mảng động hoặc danh sách liên kết.

## 14. Quy trình phân tích một hàm đệ quy trên cây

Khi đọc hoặc thiết kế hàm đệ quy, hãy trả lời:

1. **Đầu vào của một lời gọi là gì?** Một nút, một cây con, hay thêm trạng thái khác?
2. **Trường hợp cơ sở là gì?** `None`, lá hay một trạng thái kết thúc khác?
3. **Mỗi nút tạo bao nhiêu lời gọi con?** Hai với cây nhị phân, hoặc số phần tử trong `children` với cây tổng quát.
4. **Công việc ở nút hiện tại diễn ra trước hay sau các con?** Điều này quyết định preorder/inorder/postorder.
5. **Một nút được xử lý bao nhiêu lần?** Trong cây chuẩn, thường đúng một lần.
6. **Chiều sâu lời gọi tối đa là bao nhiêu?** Theo số nút trên đường dài nhất, tức `h+1` với quy ước chiều cao cạnh.
7. **Có lưu kết quả không?** List kết quả `O(n)`, call stack `O(h+1)`; cần tách hai khoản.
8. **Đầu vào có chắc là cây không?** Nếu là đồ thị/DAG hoặc có chu trình, cần visited và chính sách riêng.
9. **Runtime có giới hạn đệ quy không?** Nếu cây có thể rất sâu, cân nhắc stack tường minh.
10. **Callback có sửa cây hoặc ném lỗi không?** Quy định hành vi và tính nhất quán khi duyệt.

### 14.1. Mẫu chứng minh tính đúng

Với preorder:

- Trường hợp cơ sở: cây rỗng không có nút cần thăm.
- Giả sử lời gọi preorder trên mỗi cây con trả thứ tự đúng.
- Xử lý gốc trước, sau đó ghép thứ tự đúng của cây con trái và cây con phải, nên kết quả đúng là NLR.

Với postorder, lập luận tương tự nhưng ghép kết quả hai cây con trước, rồi mới thêm gốc ở cuối.

## 15. Các lỗi thường gặp

### Lỗi 1 — Không có trường hợp cơ sở

Thiếu `if node is None: return` làm thuật toán truy cập nút không tồn tại hoặc không kết thúc đúng.

### Lỗi 2 — Đặt `visit` sai vị trí

Đưa `visit(node)` trước hai lời gọi con tạo preorder; đặt giữa hai lời gọi tạo inorder; đặt sau cả hai tạo postorder. Chỉ đổi một vị trí có thể làm thứ tự kết quả khác hoàn toàn.

### Lỗi 3 — Nghĩ mọi cây đều có inorder

Inorder trái–nút–phải dựa trên hai vị trí con trái/phải của cây nhị phân. Cây tổng quát cần một định nghĩa thứ tự riêng nếu muốn dùng khái niệm tương tự.

### Lỗi 4 — Coi call stack có O(n) cho mọi cây

Call stack của DFS đệ quy phụ thuộc **chiều cao `h`**, không phải tổng số nút `n`. Nó có thể `O(log n)` với cây cân bằng hoặc `O(n)` với cây dây.

### Lỗi 5 — Coi mọi cây có n nút đều cao log n

Chỉ những cây được bảo đảm cân bằng hoặc có hình dạng phù hợp mới có chiều cao logarit. Cây nhị phân bất kỳ có thể suy biến thành chuỗi.

### Lỗi 6 — Cộng bộ nhớ đầu ra vào call stack

List thứ tự duyệt có `O(n)` phần tử; call stack có `O(h+1)` frame. Hãy báo riêng hai thành phần.

### Lỗi 7 — Dùng đệ quy cây cho đồ thị có chu trình

Liên kết quay về tổ tiên có thể khiến lời gọi lặp vô hạn. Dùng `visited`/màu trạng thái hoặc xác thực đầu vào là cây.

### Lỗi 8 — Tưởng stack tường minh làm hết tốn bộ nhớ

Stack tường minh vẫn phải lưu trạng thái đường đi và công việc đang chờ. Nó giúp chủ động quản lý và tránh giới hạn call stack, không xóa chi phí trạng thái.

### Lỗi 9 — Dùng đệ quy sâu mà không xét giới hạn runtime

Cây lệch lớn có thể làm chương trình vượt recursion limit hoặc stack memory. Cân nhắc thuật toán lặp.

### Lỗi 10 — Nối list kết quả ở mọi lời gọi

Tạo list trung gian và nối lặp đi lặp lại có thể sao chép dữ liệu nhiều lần, làm thời gian vượt `O(n)`. Truyền callback hoặc buffer kết quả dùng chung thường phù hợp hơn.

### Lỗi 11 — Không phân biệt thời gian và bộ nhớ

Một lượt duyệt vẫn cần `O(n)` thời gian ngay cả khi stack chỉ `O(h)`. Cây rộng hay sâu tác động tới cấu trúc bộ nhớ khác nhau.

### Lỗi 12 — Sửa cây trong callback mà không quy định

Thay đổi danh sách con khi đang lặp có thể làm bỏ sót hoặc duyệt lặp nút. Chọn chính sách snapshot, cấm sửa hoặc xác định rõ semantics.

## 16. Kiểm thử và xác nhận thứ tự duyệt

Với cây ví dụ `A(B(D,E), C)`, có thể kiểm tra:

```python
assert pre == ["A", "B", "D", "E", "C"]
assert ino == ["D", "B", "E", "A", "C"]
assert post == ["D", "E", "B", "C", "A"]
```

Ngoài thứ tự, cần kiểm tra:

1. **Cây rỗng:** không gọi callback lần nào.
2. **Một nút:** cả ba thứ tự đều chỉ thăm gốc một lần.
3. **Chỉ có con trái:** inorder phải thăm cây trái trước gốc.
4. **Chỉ có con phải:** preorder thăm gốc trước cây phải.
5. **Cây dây sâu:** đo độ sâu lớn nhất và xác định có vượt giới hạn đệ quy của runtime không.
6. **Cây sao rộng:** DFS đệ quy không giữ tất cả con trong call stack cùng lúc; BFS có queue rộng.
7. **Cây tổng quát:** giữ đúng thứ tự danh sách `children`.
8. **Dữ liệu có chu trình hoặc nút nhiều cha:** phải từ chối hoặc dùng thuật toán đồ thị có trạng thái đã thăm.
9. **Callback ném ngoại lệ:** xác nhận hành vi dừng và trạng thái cây.
10. **Biến đổi cây:** kiểm tra cây nguồn có bị thay đổi ngoài ý muốn hay không.

Một tính chất tổng quát cho cây hợp lệ: mỗi nút được thăm **đúng một lần** trong một lượt preorder/inorder/postorder. Nếu callback ghi kết quả, số phần tử kết quả phải bằng `n`.

## 17. Bài tập tự kiểm tra

**Bài 1 — Thứ tự duyệt.** Với cây nhị phân gốc `A`, trái là `B`, phải là `C`; `B` có trái `D` và phải `E`. Viết preorder, inorder và postorder.

**Bài 2 — Theo dõi call stack.** Khi chạy preorder trên cây ở Bài 1, ngay lúc đang xử lý `D`, những frame nào còn hoạt động? Sau khi `D` trả về, lời gọi nào chạy tiếp?

**Bài 3 — Độ sâu và số frame.** Một cây có chiều cao 5 cạnh theo quy ước đếm cạnh. Đường sâu nhất chứa bao nhiêu nút? Có khoảng bao nhiêu lời gọi `visit(node)` đồng thời trên đường đó?

**Bài 4 — Cùng n, khác h.** Hai cây đều có 1.023 nút: một cây nhị phân gần hoàn hảo và một cây suy biến thành chuỗi. So sánh bậc độ lớn của call stack khi duyệt đệ quy.

**Bài 5 — Cây tổng quát.** Nút `A` có con theo thứ tự `[B, C, D]`; `B` có `[E, F]`; `D` có `[G]`. Viết preorder và postorder. Vì sao không thể đưa ra inorder nếu đề không định nghĩa quy tắc?

**Bài 6 — Thời gian và bộ nhớ.** Một hàm duyệt gọi callback hằng số thời gian, không lưu kết quả. Hãy phân tích thời gian và bộ nhớ phụ theo `n` nút và chiều cao cạnh `h`.

**Bài 7 — Chi phí list kết quả.** Nếu callback là `result.append`, tổng bộ nhớ phụ thay đổi thế nào? Vì sao không thể chỉ báo `O(h)` cho toàn bộ hàm?

**Bài 8 — DFS hay BFS?** Một cây hình sao có một gốc và 10.000 lá. So sánh call stack DFS đệ quy và queue BFS theo bậc độ lớn bộ nhớ phụ.

**Bài 9 — Cây không hợp lệ.** Một nút con được tham chiếu từ hai cha. Điều gì có thể xảy ra nếu dùng thuật toán duyệt cây chuẩn? Khi nào cần `visited`?

**Bài 10 — Chuyển sang lặp.** Viết ý tưởng stack tường minh cho preorder cây nhị phân. Vì sao phải đẩy con phải trước con trái?

**Bài 11 — Biến đổi.** Hàm `mirror` trả cây phản chiếu mới. Số nút được tạo, thời gian và call stack phụ thuộc vào `n` và `h` thế nào?

**Bài 12 — Giới hạn đệ quy.** Vì sao tăng recursion limit không phải lúc nào cũng giải quyết an toàn vấn đề cây sâu? Nêu một hướng thay thế.

### Gợi ý đáp án

- **Bài 1:** preorder `A, B, D, E, C`; inorder `D, B, E, A, C`; postorder `D, E, B, C, A`.
- **Bài 2:** `visit(A)`, `visit(B)`, `visit(D)`; sau khi D trả về, frame B tiếp tục gọi `visit(E)`.
- **Bài 3:** 6 nút trên đường sâu nhất, khoảng 6 frame nút đang hoạt động.
- **Bài 4:** cây gần hoàn hảo có `O(log n)` frame; cây dây có `O(n)` frame.
- **Bài 5:** preorder `A, B, E, F, C, D, G`; postorder `E, F, B, C, G, D, A`. Inorder cần quy tắc đặt nút hiện tại giữa nhiều cây con.
- **Bài 6:** thời gian `O(n)`, call stack phụ `O(h+1)` (viết gọn `O(h)` với cây không rỗng).
- **Bài 7:** list kết quả thêm `O(n)`, tổng bộ nhớ phụ `O(n+h)=O(n)`.
- **Bài 8:** DFS đệ quy `O(1)` frame theo chiều cao 1; BFS có thể giữ `O(n)` nút lá trong queue.
- **Bài 9:** có thể duyệt lặp một nút hoặc đệ quy vô hạn nếu có chu trình; dùng `visited` nếu xử lý đồ thị theo nút duy nhất.
- **Bài 10:** đẩy phải trước, trái sau để LIFO lấy trái ra trước.
- **Bài 11:** tạo `n` nút, thời gian `O(n)`, call stack `O(h+1)`, cây mới `O(n)` bộ nhớ.
- **Bài 12:** mỗi frame vẫn tốn bộ nhớ; dùng DFS lặp với stack tường minh hoặc thuật toán phù hợp với độ sâu lớn.

## 18. Ghi nhớ

Đệ quy duyệt cây dựa trên việc **giải quyết nút hiện tại và gọi lại thuật toán cho các cây con**. Preorder xử lý nút trước con, inorder xử lý trái–nút–phải trên cây nhị phân, còn postorder xử lý các con trước nút. Một lượt duyệt chuẩn thăm mỗi nút một lần nên tốn **`O(n)` thời gian**. Call stack giữ các lời gọi đang chờ dọc theo một đường từ gốc xuống, vì vậy cần **`O(h+1)` bộ nhớ phụ**, với `h` là chiều cao theo cạnh; cây cân bằng có thể cần `O(log n)` frame, cây suy biến có thể cần `O(n)`. List kết quả, queue BFS và dữ liệu cây là các khoản bộ nhớ riêng. Khi cây có thể rất sâu hoặc runtime giới hạn đệ quy, hãy cân nhắc stack tường minh; nếu đầu vào là đồ thị có chu trình hoặc nhiều cha, phải bổ sung quy tắc đã thăm thay vì áp dụng đệ quy cây một cách máy móc.
