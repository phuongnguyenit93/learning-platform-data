# Dựng lại cây nhị phân từ các thứ tự duyệt và điều kiện duy nhất

Một cây nhị phân có thể được duyệt theo nhiều thứ tự: **preorder** (gốc–trái–phải), **inorder** (trái–gốc–phải), **postorder** (trái–phải–gốc) và **level-order** (theo tầng). Nếu chỉ nhận một hoặc hai dãy giá trị được duyệt, ta có thể dựng lại chính xác cây ban đầu hay không? Câu trả lời phụ thuộc vào **cặp thứ tự duyệt**, **nhãn nút có phân biệt hay không**, và **những ràng buộc bổ sung về hình dạng cây**.

Với các nút có nhãn duy nhất, hai cặp **preorder + inorder** và **postorder + inorder** xác định duy nhất một cây nhị phân có thứ tự. Ngược lại, **preorder + postorder** nói chung chưa đủ: nếu một nút chỉ có một con, ta không biết con đó nằm bên trái hay bên phải. Cặp này trở nên đủ trong điều kiện quan trọng như cây nhị phân đầy đủ (mỗi nút có 0 hoặc 2 con) và các nhãn nút phân biệt.

Bài thuộc chương **Duyệt và biến đổi cây** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này giải thích điều kiện dựng lại duy nhất, thuật toán chia đoạn bằng chỉ số, cách xác minh dữ liệu đầu vào và các trường hợp không thể suy ra một cấu trúc duy nhất.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhắc lại chính xác thứ tự **preorder**, **inorder**, **postorder** và vai trò của từng thứ tự khi dựng lại cây.
2. Giải thích vì sao **preorder + inorder** xác định duy nhất cây nhị phân khi mọi nút có nhãn phân biệt.
3. Dựng cây từ **postorder + inorder** bằng cách lấy gốc từ cuối postorder và xây cây con phải trước.
4. Dùng bảng băm ánh xạ nhãn nút sang vị trí trong inorder để đạt **O(n) thời gian kỳ vọng**.
5. Kiểm tra độ dài, tập nhãn, tính duy nhất và tính nhất quán của hai dãy duyệt.
6. Chứng minh vì sao **preorder + postorder** không xác định duy nhất cây nhị phân tổng quát.
7. Dựng cây duy nhất từ preorder + postorder khi biết cây là **full/proper binary tree** và các nhãn phân biệt.
8. Nhận diện ảnh hưởng của **giá trị trùng**, nút có một con, dữ liệu sai và giới hạn đệ quy.
9. Phân biệt dựng cây từ các dãy duyệt với **serialization có marker null**, vốn có thể mang đủ thông tin cấu trúc.
10. Chọn cấu trúc phụ trợ và phân tích thời gian, bộ nhớ cho từng phương pháp.

## 2. Các thứ tự duyệt cần biết

Xét cây nhị phân có thứ tự:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
           /
          G
~~~

Ba phép duyệt DFS thường gặp:

| Tên | Quy tắc | Kết quả trên cây ví dụ |
| --- | --- | --- |
| **Preorder** | Gốc → cây con trái → cây con phải | `A, B, D, E, G, C, F` |
| **Inorder** | Cây con trái → gốc → cây con phải | `D, B, G, E, A, F, C` |
| **Postorder** | Cây con trái → cây con phải → gốc | `D, G, E, B, F, C, A` |

**Level-order** dùng hàng đợi FIFO và thăm theo tầng:

~~~text
A, B, C, D, E, F, G
~~~

Trong bài này, từ “cây nhị phân” được hiểu là **cây nhị phân có thứ tự**: con trái và con phải là hai vị trí khác nhau. Đổi chỗ hai cây con có thể tạo ra một cây khác, ngay cả khi tập nút vẫn giống nhau.

### 2.1. Vai trò của gốc trong từng dãy

- **Preorder:** phần tử đầu tiên luôn là gốc của cây (hoặc cây con) đang xét.
- **Inorder:** vị trí của gốc chia dãy thành phần thuộc cây con trái và cây con phải.
- **Postorder:** phần tử cuối cùng luôn là gốc của cây (hoặc cây con) đang xét.
- **Level-order:** phần tử đầu tiên là gốc; các nút sau được nhóm theo độ sâu nhưng cần thêm quy tắc/marker để xác định chính xác con trái, con phải và vị trí trống.

Để dựng cây từ hai dãy, ta thường tìm **vị trí của gốc trong inorder**, rồi dùng độ dài hai đoạn trái/phải để chia dãy duyệt còn lại.

## 3. Cặp thứ tự duyệt nào xác định duy nhất cây?

Điều kiện cơ bản trong các định lý sau:

- Cây là **cây nhị phân có thứ tự**.
- Mỗi nút có một **nhãn phân biệt**, tức không có hai nút khác nhau cùng giá trị dùng làm nhãn trong dãy.
- Hai dãy thực sự là traversal của **cùng một cây**, không chỉ tình cờ có cùng độ dài.

| Dữ liệu được cung cấp | Có xác định duy nhất cây nhị phân tổng quát không? | Điều kiện hoặc lý do |
| --- | --- | --- |
| Preorder + inorder | **Có** | Nhãn phân biệt |
| Postorder + inorder | **Có** | Nhãn phân biệt |
| Preorder + postorder | **Không, nói chung** | Nút có một con không cho biết con trái hay phải |
| Chỉ preorder | **Không, nói chung** | Không biết ranh giới giữa cây con trái/phải |
| Chỉ inorder | **Không, nói chung** | Không biết nút nào là gốc |
| Preorder + postorder + full-tree constraint | **Có** | Mỗi nút có 0 hoặc 2 con và nhãn phân biệt |

“Xác định duy nhất” nghĩa là **không tồn tại hai cây nhị phân có thứ tự khác nhau cùng thỏa toàn bộ dữ liệu và điều kiện đã cho**. Nó không chỉ có nghĩa thuật toán có thể dựng ra một cây nào đó.

## 4. Vì sao preorder + inorder xác định duy nhất?

### 4.1. Phần tử đầu preorder là gốc

Với preorder:

\[
\text{Root},\ \text{Preorder(left)},\ \text{Preorder(right)}
\]

phần tử đầu tiên của dãy luôn là gốc. Khi nhãn phân biệt, ta tìm được **đúng một vị trí** của gốc trong inorder:

\[
\text{Inorder(left)},\ \text{Root},\ \text{Inorder(right)}.
\]

Vị trí đó chia inorder thành hai đoạn:

- Các nút đứng trước gốc thuộc cây con trái.
- Các nút đứng sau gốc thuộc cây con phải.

Gọi số nút ở cây con trái là L. Vì preorder cũng duyệt toàn bộ cây con trái ngay sau gốc, ta biết chính xác:

- Phần tử đầu: gốc.
- L phần tử tiếp theo: preorder của cây con trái.
- Phần còn lại: preorder của cây con phải.

Ta đã chia bài toán lớn thành hai bài toán nhỏ cùng dạng. Lặp lại cho từng cây con.

### 4.2. Ví dụ chia đoạn

Cho:

~~~text
Preorder = [A, B, D, E, C, F]
Inorder  = [D, B, E, A, F, C]
~~~

Bước đầu:

~~~text
Preorder: [A | B, D, E | C, F]
           ^   cây con trái  cây con phải
           gốc

Inorder:  [D, B, E | A | F, C]
          cây con trái gốc cây con phải
~~~

Gốc A ở vị trí 3 trong inorder (đánh chỉ số từ 0), nên cây con trái có 3 nút và cây con phải có 2 nút.

- Cây con trái: preorder `[B,D,E]`, inorder `[D,B,E]`.
- Cây con phải: preorder `[C,F]`, inorder `[F,C]`.

Tiếp tục chia từng đoạn:

~~~text
             A
           /   \
          B     C
         / \   /
        D   E F
~~~

Mỗi lần chia là duy nhất vì vị trí gốc trong inorder là duy nhất.

### 4.3. Lập luận duy nhất bằng quy nạp

- Với cây rỗng, chỉ có một cấu trúc rỗng.
- Với cây một nút, preorder và inorder đều chứa đúng nhãn ấy; chỉ có một cây.
- Giả sử mọi cây nhỏ hơn thỏa điều kiện nhãn phân biệt đều dựng duy nhất.
- Với cây n nút, phần tử đầu preorder xác định gốc. Inorder xác định duy nhất ranh giới và số nút của hai cây con.
- Hai cặp dãy con được xác định duy nhất; theo giả thiết quy nạp, cây con trái và phải đều duy nhất.
- Ghép chúng dưới gốc đã xác định tạo ra đúng một cây.

Do đó, **preorder + inorder xác định duy nhất cây nhị phân có thứ tự khi nhãn nút phân biệt**.

## 5. Dựng cây từ preorder + inorder bằng bảng băm

### 5.1. Vì sao cần bảng băm?

Nếu mỗi lần dựng một cây con, ta quét inorder để tìm vị trí của gốc, một trường hợp xấu có thể tốn:

\[
n+(n-1)+\cdots+1=O(n^2).
\]

Ta có thể tạo một bảng:

\[
\text{position}[value]=\text{index trong inorder}.
\]

Khi ấy, tra vị trí gốc trong bảng băm có **O(1) kỳ vọng**. Mỗi nút được tạo đúng một lần; tổng thời gian xây cây là **O(n) kỳ vọng**.

### 5.2. Mã Python

Các ví dụ dùng nút có hai liên kết `left` và `right`. `eq=False` giúp đối tượng nút được phân biệt theo danh tính nếu sau này cần đưa vào tập đã thăm.

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: str
    left: "Node | None" = None
    right: "Node | None" = None


def validate_unique_traversals(first, second):
    """Kiểm tra hai dãy có cùng nhãn phân biệt, đều hashable."""
    if len(first) != len(second):
        raise ValueError("Hai dãy phải có cùng số phần tử")

    try:
        first_set = set(first)
        second_set = set(second)
        positions = {value: i for i, value in enumerate(second)}
    except TypeError as exc:
        raise TypeError("Nhãn phải hashable trong cách cài đặt này") from exc

    if len(first_set) != len(first) or len(second_set) != len(second):
        raise ValueError("Cần nhãn phân biệt để dựng duy nhất")

    if first_set != second_set:
        raise ValueError("Hai dãy không chứa cùng tập nhãn")

    return positions


def build_from_preorder_inorder(preorder, inorder):
    positions = validate_unique_traversals(preorder, inorder)
    n = len(preorder)
    preorder_index = 0

    def build(in_left, in_right):
        nonlocal preorder_index

        # Dùng đoạn nửa mở [in_left, in_right).
        if in_left == in_right:
            return None

        if preorder_index >= n:
            raise ValueError("Preorder không nhất quán với inorder")

        value = preorder[preorder_index]
        preorder_index += 1

        middle = positions[value]
        if not in_left <= middle < in_right:
            raise ValueError("Hai dãy không phải traversal của cùng cây")

        node = Node(value)

        # Preorder đi cây con trái trước cây con phải.
        node.left = build(in_left, middle)
        node.right = build(middle + 1, in_right)

        return node

    root = build(0, n)

    if preorder_index != n:
        raise ValueError("Preorder còn phần tử chưa sử dụng")

    return root


def preorder_values(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        # Stack LIFO: đẩy phải trước để lấy trái trước.
        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


def inorder_values(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


pre = ["A", "B", "D", "E", "C", "F"]
ino = ["D", "B", "E", "A", "F", "C"]

tree = build_from_preorder_inorder(pre, ino)

assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

### 5.3. Ý nghĩa của đoạn nửa mở

Hàm `build(in_left, in_right)` nhận đoạn inorder:

\[
[in\_left,\ in\_right)
\]

tức có lấy phần tử ở `in_left`, nhưng **không** lấy phần tử ở `in_right`.

Nếu gốc nằm ở `middle`:

- Cây con trái dùng `[in_left, middle)`.
- Gốc ở `middle`.
- Cây con phải dùng `[middle+1, in_right)`.

Cách dùng đoạn nửa mở tránh phải xử lý nhiều trường hợp `middle - 1` và đoạn có chỉ số âm. Đoạn rỗng khi `in_left == in_right`, trả về `None`.

### 5.4. Bất biến của hàm đệ quy

Tại mỗi lời gọi `build(in_left, in_right)`:

1. Đoạn inorder xác định chính xác tập nút của cây con cần dựng.
2. `preorder_index` trỏ tới phần tử preorder đầu tiên chưa được tiêu thụ; theo quy tắc preorder, đó phải là gốc cây con hiện tại.
3. Vị trí gốc `middle` phải nằm trong đoạn inorder đang xét.
4. Hai lời gọi đệ quy tiêu thụ đúng các phần tương ứng của preorder, theo thứ tự trái trước phải.
5. Khi đoạn inorder rỗng, cây con tương ứng không có nút và không tiêu thụ preorder.

Nếu một gốc được tra thấy **nằm ngoài đoạn inorder đang xét**, hai dãy không thể mô tả cùng một cây theo các giả định đã nêu, nên hàm báo lỗi.

## 6. Kiểm tra đầu vào trước và sau khi dựng

Một thuật toán dựng cây nên từ chối dữ liệu sai một cách rõ ràng, thay vì tạo ra cấu trúc có vẻ hợp lệ nhưng không khớp traversal.

### 6.1. Kiểm tra độ dài

Hai traversal của cùng một cây phải chứa cùng số nút:

~~~python
preorder = ["A", "B", "C"]
inorder = ["B", "A"]

# Độ dài khác nhau -> không thể là hai traversal của cùng cây.
~~~

### 6.2. Kiểm tra tập nhãn và tính duy nhất

Trong cách cài đặt dùng dictionary vị trí, nhãn phải **hashable và phân biệt**. Các kiểm tra trong `validate_unique_traversals` bảo đảm:

- Không có nhãn lặp trong mỗi dãy.
- Hai dãy có cùng tập nhãn.
- Mỗi nhãn có đúng một vị trí inorder.

Nếu dữ liệu chứa list/dict làm nhãn, `set` và dictionary vị trí không dùng trực tiếp được. Có thể chuyển sang **ID nút hashable riêng**, hoặc dùng một quy tắc đối sánh khác với chi phí có thể cao hơn.

### 6.3. Cùng tập nhãn vẫn chưa đủ

Ví dụ:

~~~text
Preorder = [A, B, C]
Inorder  = [C, A, B]
~~~

Hai dãy có cùng độ dài và cùng tập nhãn phân biệt. Nhưng gốc A nằm giữa inorder, do đó cây con trái chỉ chứa C, cây con phải chỉ chứa B. Trong preorder, sau A lại là B; B thuộc cây con phải, nhưng preorder bắt buộc phải duyệt hết cây con trái trước. Thuật toán phát hiện B không nằm trong đoạn inorder trái và báo lỗi.

Vì thế cần cả ba lớp kiểm tra:

1. **Độ dài bằng nhau**.
2. **Tập nhãn và tính duy nhất phù hợp**.
3. **Các vị trí chia đoạn nhất quán trong suốt quá trình dựng**.

### 6.4. Xác minh bằng cách duyệt lại

Sau khi dựng, có thể chạy lại các traversal tương ứng rồi so với đầu vào:

~~~python
assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

Đây là bước kiểm chứng hữu ích trong chương trình kiểm thử, chuyển đổi dữ liệu hoặc đọc định dạng cây từ nguồn bên ngoài. Nó không thay thế các kiểm tra tiền điều kiện; nó giúp xác nhận kết quả cuối cùng khớp đúng hai dãy đã cho.

## 7. Dựng cây từ postorder + inorder

Cặp **postorder + inorder** cũng xác định duy nhất cây khi nhãn nút phân biệt. Khác biệt chính là thứ tự xây hai cây con.

### 7.1. Lấy gốc từ cuối postorder

Postorder có dạng:

\[
\text{Postorder(left)},\ \text{Postorder(right)},\ \text{Root}.
\]

Vì thế, phần tử cuối cùng của postorder là gốc. Khi chia inorder tại vị trí gốc:

- Đoạn bên trái thuộc cây con trái.
- Đoạn bên phải thuộc cây con phải.

Nhưng nếu ta đọc postorder **từ cuối về đầu**, thứ tự các phần tử là:

\[
\text{Root},\ \text{Postorder(right) đảo},\ \text{Postorder(left) đảo}.
\]

Do đó, khi dùng một chỉ số lùi từ cuối postorder, phải dựng **cây con phải trước cây con trái**.

### 7.2. Mã Python

Dùng lại lớp `Node` và hàm `validate_unique_traversals` ở mục 5:

~~~python
def build_from_postorder_inorder(postorder, inorder):
    positions = validate_unique_traversals(postorder, inorder)
    postorder_index = len(postorder) - 1

    def build(in_left, in_right):
        nonlocal postorder_index

        if in_left == in_right:
            return None

        if postorder_index < 0:
            raise ValueError("Postorder không nhất quán với inorder")

        value = postorder[postorder_index]
        postorder_index -= 1

        middle = positions[value]
        if not in_left <= middle < in_right:
            raise ValueError("Hai dãy không phải traversal của cùng cây")

        node = Node(value)

        # Đọc postorder từ phải sang trái:
        # root, right subtree, left subtree.
        node.right = build(middle + 1, in_right)
        node.left = build(in_left, middle)

        return node

    root = build(0, len(inorder))

    if postorder_index != -1:
        raise ValueError("Postorder còn phần tử chưa sử dụng")

    return root


post = ["D", "G", "E", "B", "F", "C", "A"]
ino = ["D", "B", "G", "E", "A", "F", "C"]

tree2 = build_from_postorder_inorder(post, ino)

assert inorder_values(tree2) == ino
# Hàm postorder kiểm chứng:
def postorder_values(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if expanded:
            result.append(node.value)
        else:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))

    return result


assert postorder_values(tree2) == post
~~~

### 7.3. Lỗi phổ biến: dựng trái trước

Nếu đọc postorder từ cuối mà vẫn gọi:

~~~python
# Sai thứ tự khi postorder_index đang giảm:
node.left = build(in_left, middle)
node.right = build(middle + 1, in_right)
~~~

thì phần tử tiếp theo đang trỏ tới **gốc cây con phải**, nhưng hàm lại mong nó thuộc đoạn trái. Kết quả có thể báo lỗi hoặc tạo cây không khớp dữ liệu. Quy tắc cần nhớ:

- Preorder đọc từ đầu: **trái trước, phải sau**.
- Postorder đọc từ cuối: **phải trước, trái sau**.

## 8. Vì sao preorder + postorder chưa đủ cho cây nhị phân bất kỳ?

### 8.1. Một nút có một con tạo ra sự mơ hồ

Cho hai dãy:

~~~text
Preorder  = [A, B]
Postorder = [B, A]
~~~

Có ít nhất hai cây khác nhau:

~~~text
Cây 1:              Cây 2:

   A                   A
  /                     \
 B                       B
~~~

Cả hai có cùng preorder `[A,B]` và cùng postorder `[B,A]`. Hai dãy không cho biết B là **con trái** hay **con phải** của A.

Vì tồn tại ít nhất hai cây thỏa cùng dữ liệu, preorder + postorder **không xác định duy nhất** cây nhị phân tổng quát.

### 8.2. Thêm nhiều nút vẫn có thể mơ hồ

~~~text
Cây 1:               Cây 2:

      A                    A
     /                    /
    B                    B
   /                      \
  C                        C

Preorder cả hai:  A, B, C
Postorder cả hai: C, B, A
~~~

Dãy preorder và postorder chỉ cho biết thứ tự các nút được gặp, không ghi vị trí con trái/phải ở nơi có một con duy nhất.

### 8.3. Không thể giải quyết bằng cách “chọn luôn con trái”

Một chương trình có thể tự đặt quy ước:

> Nếu chỉ thấy một con, luôn dựng nó thành con trái.

Quy tắc này tạo ra **một cây nhất quán với dữ liệu** trong nhiều trường hợp, nhưng nó không chứng minh cây ấy là cấu trúc ban đầu. Nó chỉ chọn một trong các khả năng theo quy ước bổ sung.

Nếu hệ thống nguồn có cam kết mọi nút một con luôn nằm bên trái, đó là **thông tin bổ sung** có thể làm bài toán xác định hơn. Nếu không có cam kết ấy, không được tuyên bố kết quả khôi phục duy nhất.

## 9. Khi nào preorder + postorder xác định duy nhất?

Một điều kiện đủ quan trọng là **cây nhị phân đầy đủ (full/proper binary tree)**:

> Mỗi nút có **hoặc 0 con hoặc đúng 2 con**; không có nút nào có đúng 1 con.

Kết hợp với nhãn phân biệt và quy ước trái/phải, preorder + postorder xác định duy nhất cây.

### 9.1. Trực giác

Với một nút không phải lá, cây full buộc nó có cả hai cây con:

~~~text
         Root
        /    \
   Left tree  Right tree
~~~

Trong preorder, phần tử ngay sau Root là gốc của **cây con trái**. Tìm nhãn ấy trong postorder sẽ cho biết **vị trí kết thúc** của toàn bộ cây con trái, bởi postorder của cây con trái được xuất thành một đoạn liên tục trước cây con phải.

Vì nút hiện tại có hai con, sau đoạn cây con trái phải còn một đoạn không rỗng cho cây con phải. Không còn lựa chọn “chỉ có một con nằm bên trái hay bên phải”.

### 9.2. Phân biệt full, complete và perfect

| Thuật ngữ | Điều kiện |
| --- | --- |
| **Full / proper** | Mỗi nút có 0 hoặc 2 con |
| **Complete** | Mọi tầng trừ có thể tầng cuối được lấp đầy; tầng cuối điền từ trái sang phải |
| **Perfect** | Mọi nút trong có 2 con và mọi lá ở cùng một độ sâu |

Full tree **không bắt buộc** mọi lá ở cùng độ sâu. Đừng nhầm “full” với “complete” hoặc “perfect”. Điều kiện dùng để dựng duy nhất từ preorder + postorder ở đây là **full/proper** cùng nhãn phân biệt.

### 9.3. Lập luận xác định cây con trái

Giả sử preorder và postorder đang mô tả một cây con:

- Gốc là phần tử đầu preorder và cuối postorder.
- Nếu cây con chỉ có một nút, nó là lá.
- Nếu còn nút khác, do cây full, gốc phải có cả trái và phải.
- Phần tử tiếp theo trong preorder là gốc cây con trái.
- Vị trí của gốc trái trong postorder là cuối đoạn postorder của cây con trái.
- Phần còn lại trước gốc hiện tại là cây con phải.

Lặp lại cho hai cây con. Mỗi bước xác định duy nhất hai đoạn, nên cây được xác định duy nhất.

## 10. Dựng cây full từ preorder + postorder

### 10.1. Mã Python với kiểm tra điều kiện full

Dùng lại `Node` và `validate_unique_traversals` ở mục 5:

~~~python
def build_full_from_preorder_postorder(preorder, postorder):
    positions = validate_unique_traversals(preorder, postorder)
    n = len(preorder)
    preorder_index = 0

    def build(post_left, post_right):
        nonlocal preorder_index

        # Đoạn postorder nửa mở [post_left, post_right).
        if post_left == post_right:
            return None

        if preorder_index >= n:
            raise ValueError("Preorder không nhất quán với postorder")

        value = preorder[preorder_index]
        preorder_index += 1

        # Gốc của cây con phải là phần tử cuối đoạn postorder.
        if value != postorder[post_right - 1]:
            raise ValueError("Hai dãy không nhất quán")

        node = Node(value)

        # Đoạn chỉ có một nút: lá.
        if post_right - post_left == 1:
            return node

        # Cây con không phải lá phải có đủ hai cây con.
        if preorder_index >= n:
            raise ValueError("Thiếu gốc cây con trái")

        left_root = preorder[preorder_index]
        middle = positions[left_root]

        # Cần đoạn trái không rỗng và còn đoạn phải không rỗng.
        if not post_left <= middle < post_right - 2:
            raise ValueError(
                "Không thỏa điều kiện full binary tree"
            )

        node.left = build(post_left, middle + 1)
        node.right = build(middle + 1, post_right - 1)

        return node

    if n == 0:
        return None

    root = build(0, n)

    if preorder_index != n:
        raise ValueError("Preorder còn phần tử chưa sử dụng")

    return root


pre = ["A", "B", "D", "E", "C", "F", "G"]
post = ["D", "E", "B", "F", "G", "C", "A"]

full_tree = build_full_from_preorder_postorder(pre, post)

assert preorder_values(full_tree) == pre
assert postorder_values(full_tree) == post
~~~

**Lưu ý:** đoạn mã chỉ dựng cây theo điều kiện full. Nó từ chối các dãy buộc phải tạo một nút chỉ có một con. Kiểm tra gốc cuối mỗi đoạn và vị trí chia giúp phát hiện nhiều dạng dữ liệu không nhất quán; xác minh lại hai traversal sau khi dựng là bước kiểm tra hữu ích.

### 10.2. Vì sao kiểm tra `middle < post_right - 2`?

Đoạn postorder đang xét là `[post_left, post_right)`; phần tử cuối đoạn là gốc hiện tại. Phần tử preorder kế tiếp là gốc cây con trái. Vị trí của gốc ấy trong postorder phải:

- Không nhỏ hơn `post_left`: cây con trái có ít nhất một nút.
- Nhỏ hơn `post_right - 2`: sau khi kết thúc cây con trái vẫn phải còn **ít nhất một nút** dành cho cây con phải trước gốc hiện tại.

Nếu `middle == post_right - 2`, phần bên phải trước gốc chỉ rỗng; nút hiện tại chỉ có một cây con. Điều đó vi phạm điều kiện full.

### 10.3. Trường hợp cây chỉ có một nút

~~~python
one = build_full_from_preorder_postorder(["X"], ["X"])

assert preorder_values(one) == ["X"]
assert postorder_values(one) == ["X"]
~~~

Nút lá có 0 con, nên thỏa điều kiện full. Cây rỗng cũng được trả về `None` với hai dãy rỗng. Nếu ứng dụng không chấp nhận cây rỗng, đó là tiền điều kiện riêng của ứng dụng.

## 11. Nhãn trùng: tại sao điều kiện phân biệt quan trọng?

Các chứng minh duy nhất ở trên dựa trên việc **tìm được đúng một vị trí của nhãn gốc trong inorder hoặc postorder**.

Nếu nhiều nút có cùng giá trị, phép tra:

~~~python
positions = {value: index for index, value in enumerate(inorder)}
~~~

chỉ giữ **một vị trí cuối cùng** cho mỗi giá trị. Nó không thể đại diện cho các nút khác nhau cùng nhãn.

### 11.1. Ví dụ mơ hồ với hai nhãn X

~~~text
Cây 1:              Cây 2:

    X                   X
   /                     \
  X                       X

Preorder cả hai: [X, X]
Inorder cả hai:  [X, X]
~~~

Hai cây khác nhau nhưng hai dãy giống nhau. Vì vậy, **preorder + inorder không bảo đảm duy nhất nếu nhãn có thể trùng**.

### 11.2. Dùng ID nút riêng biệt

Nếu giá trị nghiệp vụ có thể trùng, hãy dùng một định danh duy nhất cho mỗi nút:

~~~python
# Thay vì chỉ dùng value:
# ["A", "X", "X"]

preorder_ids = ["n1", "n2", "n3"]
inorder_ids = ["n2", "n1", "n3"]

# Dựng cấu trúc theo ID, sau đó tra nội dung value riêng.
values_by_id = {
    "n1": "A",
    "n2": "X",
    "n3": "X",
}
~~~

Mỗi ID biểu diễn **một nút cụ thể**, còn `value` có thể lặp. Dùng ID để dựng cấu trúc, sau đó gắn hoặc tra giá trị nghiệp vụ. Cách này giữ đúng phân biệt giữa **danh tính nút** và **nội dung nút**.

### 11.3. Có thể dùng vị trí xuất hiện thay cho ID không?

Một số bài toán biết rõ quy tắc phân biệt lần xuất hiện, ví dụ đánh số các lần xuất hiện của giá trị trong một thứ tự nhất định. Khi đó có thể biến mỗi lần xuất hiện thành một nhãn duy nhất như `(value, occurrence_id)`.

Tuy nhiên, **không được tự gán ID chỉ từ vị trí trong một dãy nếu không có quy tắc tương ứng giữa các dãy**. Phải biết occurrence nào trong preorder tương ứng với occurrence nào trong inorder/postorder. Nếu không có thông tin đó, việc ghép ID có thể chọn một cây bất kỳ và không khôi phục được cấu trúc gốc.

## 12. Kiểm tra thêm bằng các traversal sau khi dựng

Một cách kiểm chứng thực tế là triển khai đủ các thứ tự duyệt rồi so sánh kết quả. Các hàm preorder, inorder và postorder lặp sau đây không phụ thuộc đệ quy của thuật toán dựng:

~~~python
def preorder_values(root):
    if root is None:
        return []

    result = []
    stack = [root]

    while stack:
        node = stack.pop()
        result.append(node.value)

        if node.right is not None:
            stack.append(node.right)
        if node.left is not None:
            stack.append(node.left)

    return result


def inorder_values(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.value)
        current = current.right

    return result


def postorder_values(root):
    if root is None:
        return []

    result = []
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if expanded:
            result.append(node.value)
            continue

        stack.append((node, True))

        if node.right is not None:
            stack.append((node.right, False))
        if node.left is not None:
            stack.append((node.left, False))

    return result
~~~

Với cây được dựng từ preorder + inorder:

~~~python
assert preorder_values(tree) == pre
assert inorder_values(tree) == ino
~~~

Với cây dựng từ postorder + inorder:

~~~python
assert postorder_values(tree2) == post
assert inorder_values(tree2) == ino
~~~

Với cây full dựng từ preorder + postorder:

~~~python
assert preorder_values(full_tree) == pre
assert postorder_values(full_tree) == post
~~~

Các kiểm tra này đặc biệt hữu ích khi thuật toán được dùng trong quá trình **nhập dữ liệu cây**, chuyển đổi định dạng, khôi phục cấu trúc từ log hoặc kiểm thử một parser.

## 13. Độ phức tạp thời gian và bộ nhớ

Gọi n là số nút, H là chiều cao cây (tính theo số nút trên đường dài nhất).

| Cách làm | Thời gian | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- |
| Mỗi lần quét inorder tìm gốc | **O(n²)** trường hợp xấu | O(H) stack đệ quy | Có thể chậm với cây lệch |
| Bảng băm value → vị trí inorder + preorder | **O(n) kỳ vọng** | O(n) bảng vị trí + O(H) stack | Mỗi vị trí tra kỳ vọng O(1) |
| Bảng băm value → vị trí inorder + postorder | **O(n) kỳ vọng** | O(n) bảng vị trí + O(H) stack | Dựng phải trước khi đọc ngược |
| Bảng băm vị trí postorder + preorder cho full tree | **O(n) kỳ vọng** | O(n) bảng vị trí + O(H) stack | Cần kiểm tra điều kiện hai cây con |
| Duyệt lại để xác minh | O(n) | O(H) với traversal lặp/đệ quy tương ứng | Không đổi bậc tổng thể |

Các cận O(n) kỳ vọng giả định:

- Tạo và tra dictionary vị trí có chi phí hash/equality hợp lý.
- Nhãn phân biệt và hashable.
- Mỗi nút được tạo đúng một lần.
- Mỗi lời gọi xử lý một đoạn inorder/postorder xác định.

### 13.1. Bộ nhớ của cây kết quả và bộ nhớ phụ

Cây kết quả có n nút nên bản thân nó cần **O(n) bộ nhớ**. Ngoài cây, thuật toán dùng:

- Bảng vị trí: O(n).
- Ngăn xếp lời gọi đệ quy: O(H).
- Các biến chỉ số và tham chiếu tạm: O(1) mỗi lời gọi.

Nếu tính cả cây kết quả, tổng bộ nhớ vẫn O(n). Khi nói “bộ nhớ phụ O(n+H)” thường đang **không tính các nút kết quả** hoặc tách riêng chúng để dễ phân tích.

### 13.2. Cây lệch có thể làm đệ quy quá sâu

Với cây gần cân bằng, H thường O(log n). Nhưng cây lệch:

~~~text
A
 \
  B
   \
    C
     \
      D
       \
        E
~~~

có H=n. Thuật toán đệ quy có thể tạo n lời gọi lồng nhau và vượt giới hạn recursion của Python với dữ liệu đủ lớn.

Khi cần xử lý cây rất sâu, cân nhắc:

- Dùng thuật toán dựng **lặp với stack tường minh**.
- Giới hạn kích thước đầu vào theo khả năng hệ thống.
- Dùng ngôn ngữ/runtime có cơ chế stack phù hợp hơn nếu ứng dụng yêu cầu.
- Không tùy tiện tăng recursion limit mà không đánh giá stack và tài nguyên tiến trình.

Việc dùng bảng băm giảm thời gian tìm vị trí nhưng **không tự làm giảm chiều sâu đệ quy**.

## 14. Dựng bằng cách quét tuyến tính: dễ hiểu nhưng có thể O(n²)

Trước khi tối ưu bằng bảng băm, có thể hiểu ý tưởng với hàm tìm vị trí tuyến tính. Đoạn mã minh họa dưới đây chỉ dùng nhãn phân biệt và giả định dữ liệu hợp lệ:

~~~python
def find_inorder_index(inorder, value, left, right):
    for index in range(left, right):
        if inorder[index] == value:
            return index
    raise ValueError("Không tìm thấy gốc trong đoạn inorder")


def build_slow(preorder, inorder):
    pre_index = 0

    def build(left, right):
        nonlocal pre_index

        if left == right:
            return None

        value = preorder[pre_index]
        pre_index += 1

        middle = find_inorder_index(
            inorder, value, left, right
        )

        node = Node(value)
        node.left = build(left, middle)
        node.right = build(middle + 1, right)
        return node

    if len(preorder) != len(inorder):
        raise ValueError("Độ dài khác nhau")

    return build(0, len(inorder))
~~~

Mỗi nút có thể cần quét một đoạn inorder để tìm vị trí gốc. Nếu cây lệch, các đoạn tìm kiếm có kích thước n, n−1, ..., 1; tổng có thể O(n²).

**Bảng băm không thay đổi logic chia cây**. Nó chỉ thay bước “tìm gốc ở đâu?” từ quét tuyến tính sang tra vị trí kỳ vọng O(1). Đây là một ví dụ điển hình của việc kết hợp **bảng băm** với **đệ quy trên cây** để cải thiện độ phức tạp.

## 15. Dựng cây BST từ preorder với điều kiện bổ sung

Có một trường hợp khác đáng biết: nếu ta được cho **preorder của một Binary Search Tree (BST)** hợp lệ và biết quy tắc khóa duy nhất, preorder một mình có thể đủ để dựng lại BST. Lý do là bất biến BST cung cấp thêm thông tin:

- Mọi khóa ở cây con trái nhỏ hơn gốc.
- Mọi khóa ở cây con phải lớn hơn gốc (với quy ước khóa phân biệt).
- Preorder cho biết gốc trước, các vùng giá trị quyết định nơi chia trái/phải.

Đây là **bài toán có ràng buộc BST**, không mâu thuẫn với nhận xét “preorder đơn lẻ không đủ cho cây nhị phân tổng quát”. Nếu không có bất biến thứ tự BST, cùng preorder có thể ứng với nhiều hình dạng khác nhau.

Ví dụ:

~~~text
Preorder = [8, 3, 1, 6, 10, 14]

Với điều kiện BST, có thể dựng:

          8
        /   \
       3     10
      / \      \
     1   6      14
~~~

Khi khóa có thể trùng, cần định nghĩa quy tắc rõ: khóa bằng nhau luôn về trái, luôn về phải, hay có bộ khóa phụ. Nếu không, tính duy nhất có thể mất.

## 16. Serialization và marker null: cách lưu đủ hình dạng cây

Một dãy preorder chỉ ghi **giá trị nút** không nói rõ con trái/phải nào không tồn tại. Nhưng nếu serialization thêm **marker cho nút null**, một traversal đơn lẻ có thể mang đủ thông tin để dựng lại cây.

Ví dụ cây:

~~~text
    A
   / \
  B   C
 /
D
~~~

Preorder kèm marker null có thể là:

~~~text
[A, B, D, null, null, null, C, null, null]
~~~

Mỗi nút được ghi trước các cây con; khi gặp marker null, parser biết vị trí con ấy **thực sự không tồn tại**. Định dạng phải quy định rõ marker và cách mã hóa giá trị để không nhầm giá trị dữ liệu với null.

### 16.1. Dựng lại từ preorder có marker null

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    value: str
    left: "Node | None" = None
    right: "Node | None" = None


def build_from_preorder_with_nulls(tokens):
    index = 0

    def build():
        nonlocal index

        if index >= len(tokens):
            raise ValueError("Thiếu token khi dựng cây")

        value = tokens[index]
        index += 1

        if value is None:
            return None

        node = Node(value)
        node.left = build()
        node.right = build()
        return node

    root = build()

    if index != len(tokens):
        raise ValueError("Còn token thừa sau khi dựng cây")

    return root


encoded = ["A", "B", "D", None, None, None, "C", None, None]
decoded = build_from_preorder_with_nulls(encoded)
~~~

Đây là serialization theo **cấu trúc có marker null**, không phải preorder thông thường ở các mục trước. Nó có thể phân biệt cây con trái/phải bị thiếu vì các marker biểu diễn cả những vị trí trống.

Trong hệ thống thật, nếu `None` có thể là giá trị dữ liệu hợp lệ, hãy dùng một **token sentinel riêng** hoặc một định dạng có tag kiểu. Nếu dữ liệu có thể không tin cậy, parser cần giới hạn số token, độ sâu và kích thước để tránh cạn tài nguyên hoặc đệ quy quá sâu.

## 17. Các lỗi triển khai thường gặp

**Lỗi 1 — Cho rằng mọi cặp traversal đều dựng duy nhất.** Preorder + postorder không đủ cho cây nhị phân tổng quát; cần điều kiện bổ sung như full tree.

**Lỗi 2 — Quên điều kiện nhãn phân biệt.** Nếu hai nút cùng giá trị, tra value → vị trí trong inorder không còn xác định một vị trí duy nhất.

**Lỗi 3 — Dùng preorder đầu làm gốc nhưng chia sai đoạn.** Số nút cây con trái phải lấy từ vị trí gốc trong inorder, không lấy theo phỏng đoán.

**Lỗi 4 — Đọc postorder từ cuối nhưng vẫn dựng trái trước.** Khi chỉ số postorder giảm dần, thứ tự tiêu thụ là root, right, left; phải dựng cây con phải trước.

**Lỗi 5 — Chỉ kiểm tra hai dãy cùng độ dài.** Cần kiểm tra nhãn, tính duy nhất và vị trí chia đoạn có nhất quán hay không.

**Lỗi 6 — Chỉ kiểm tra cùng tập nhãn.** Hai dãy cùng tập vẫn có thể là traversal không hợp lệ của cùng một cây; thuật toán phải kiểm tra các đoạn con.

**Lỗi 7 — Dùng dictionary comprehension khi nhãn lặp.** Các vị trí trùng bị ghi đè; dữ liệu lặp cần ID riêng hoặc một đặc tả khác.

**Lỗi 8 — Nhầm full tree với complete tree.** Điều kiện cần ở đây là mỗi nút có 0 hoặc 2 con, không phải tầng cuối điền từ trái.

**Lỗi 9 — Tự chọn con trái khi preorder + postorder chỉ ra một con.** Đó là quy ước mới do chương trình đặt, không phải thông tin khôi phục từ dữ liệu.

**Lỗi 10 — Bỏ qua cây rỗng và cây một nút.** Đoạn rỗng phải trả `None`; cây một nút là trường hợp cơ sở của mọi thuật toán.

**Lỗi 11 — Quên xác minh traversal sau khi dựng.** Duyệt lại giúp bắt lỗi chia đoạn hoặc xử lý chỉ số sai.

**Lỗi 12 — Không xét giới hạn đệ quy.** Cây lệch n nút có thể tạo độ sâu lời gọi O(n), dù thời gian tổng là O(n).

**Lỗi 13 — Dùng giá trị nghiệp vụ thay cho danh tính nút.** Nếu hai nút có cùng tên hiển thị, hãy dùng ID riêng để ghép các lần xuất hiện.

**Lỗi 14 — Nghĩ traversal phẳng là serialization đầy đủ.** Dãy giá trị thường không ghi các vị trí null; muốn phục hồi hình dạng cần marker hoặc dữ liệu bổ sung.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — Dựng từ preorder và inorder

Cho:

~~~text
Preorder = [M, B, A, D, Q, P, Z]
Inorder  = [A, B, D, M, P, Q, Z]
~~~

Hãy xác định gốc và các cây con trực tiếp của gốc.

**Đáp án:** Gốc là M (đầu preorder). Inorder chia thành trái `[A,B,D]` và phải `[P,Q,Z]`. Cây con trái có preorder `[B,A,D]`, gốc B; cây con phải có preorder `[Q,P,Z]`, gốc Q.

### Bài 2 — Dựng từ postorder và inorder

Cho:

~~~text
Postorder = [A, D, B, P, Z, Q, M]
Inorder   = [A, B, D, M, P, Q, Z]
~~~

Gốc của cây là gì? Vì sao khi đọc postorder từ cuối phải dựng cây con phải trước?

**Đáp án:** Gốc là M (cuối postorder). Khi đọc ngược, phần tử sau gốc thuộc cây con phải trước cây con trái, nên phải dựng phải trước để tiêu thụ đúng chỉ số postorder.

### Bài 3 — Kiểm tra cặp dãy không hợp lệ

Cho:

~~~text
Preorder = [A, C, B]
Inorder  = [B, A, C]
~~~

Hai dãy có cùng tập nhãn. Có dựng được cùng một cây không?

**Đáp án:** Không. Gốc A chia inorder thành trái `[B]`, phải `[C]`; preorder sau A phải duyệt B trước C, nhưng lại gặp C. Vị trí C nằm ngoài đoạn inorder trái nên thuật toán phát hiện mâu thuẫn.

### Bài 4 — Preorder và postorder có đủ không?

Cho:

~~~text
Preorder  = [A, B]
Postorder = [B, A]
~~~

Liệt kê hai cây khác nhau có cùng hai dãy.

**Đáp án:** A có B là con trái; hoặc A có B là con phải. Vì vậy không xác định duy nhất cây nhị phân tổng quát.

### Bài 5 — Điều kiện full tree

Một cây có nút gốc A và chỉ một con B. Cây có thỏa điều kiện full/proper không? Preorder + postorder có xác định bên trái/phải không?

**Đáp án:** Không thỏa full vì A có đúng một con. Hai traversal không cho biết B ở bên trái hay phải.

### Bài 6 — Nhãn trùng

Hai cây gồm một gốc X và một nút con X; một cây có con trái, cây còn lại có con phải. Preorder + inorder theo giá trị là gì?

**Đáp án:** Cả hai đều `[X,X]` cho cả preorder và inorder. Giá trị trùng không phân biệt được nút, nên cần ID riêng hoặc thông tin cấu trúc bổ sung.

### Bài 7 — Tính chi phí quét tuyến tính

Nếu mỗi lần tìm gốc trong inorder đều quét đoạn hiện tại và cây bị lệch, tổng số phần tử có thể phải kiểm tra có bậc nào?

**Đáp án:** Có thể là `n+(n-1)+...+1 = Θ(n²)`. Dùng bảng băm giá trị → vị trí inorder để giảm xuống O(n) kỳ vọng.

### Bài 8 — Bất biến của chỉ số preorder

Trong thuật toán preorder + inorder, tại đầu lời gọi `build(left,right)`, `preorder_index` đại diện cho điều gì?

**Đáp án:** Nó trỏ tới phần tử preorder đầu tiên chưa tiêu thụ, chính là gốc của cây con ứng với đoạn inorder hiện tại. Sau đó chỉ số tăng, xây trái trước rồi phải.

### Bài 9 — Vì sao full-tree preorder + postorder duy nhất?

Nút không phải lá có hai cây con. Phần tử ngay sau gốc trong preorder cho biết điều gì? Vị trí nó trong postorder cho biết điều gì?

**Đáp án:** Nó là gốc cây con trái; vị trí trong postorder là điểm kết thúc đoạn cây con trái. Do cây full còn có cây con phải không rỗng, ranh giới hai cây con được xác định duy nhất.

### Bài 10 — Hashable labels

Tại sao ví dụ dùng dictionary `positions[value] = index` cần nhãn hashable? Nếu giá trị nghiệp vụ là list, giải pháp nào phù hợp?

**Đáp án:** Khóa dictionary Python phải hashable; list mutable không hashable. Có thể cấp ID nút hashable riêng, hoặc chuyển nội dung sang biểu diễn bất biến/hashable theo ngữ nghĩa đã định.

### Bài 11 — Cây lệch và đệ quy

Một cây có n=100.000 nút lệch phải. Thuật toán đệ quy có thể gặp vấn đề gì dù số thao tác lý thuyết O(n)?

**Đáp án:** Độ sâu lời gọi có thể O(n), vượt recursion limit hoặc stack của tiến trình. Dùng cách dựng lặp với stack tường minh hoặc kiểm soát giới hạn dữ liệu.

### Bài 12 — Serialization có marker null

Vì sao preorder `[A,B]` không đủ biết B ở trái hay phải, nhưng preorder kèm marker null có thể đủ?

**Đáp án:** Dãy phẳng không ghi vị trí con vắng mặt. Marker null ghi rõ cả hai vị trí left/right tồn tại hay không, nên parser có thể phục hồi cấu trúc theo quy tắc serialization.

## 19. Quy trình lựa chọn phương pháp dựng cây

Trước khi viết thuật toán, hãy trả lời theo thứ tự:

1. **Có những dãy traversal nào?** Preorder, inorder, postorder hay level-order?
2. **Nhãn nút có phân biệt không?** Nếu trùng, có ID nút hoặc quy tắc ghép lần xuất hiện nào được cung cấp không?
3. **Có ràng buộc hình dạng nào?** Cây nhị phân tổng quát, BST, full/proper, complete hay một loại khác?
4. **Cây có thứ tự trái/phải không?** Có được phép hoán đổi con mà vẫn xem là cùng cấu trúc không?
5. **Dữ liệu có hợp lệ không?** Kiểm tra độ dài, tập nhãn và tính nhất quán của các đoạn.
6. **Kích thước và chiều cao có thể lớn đến đâu?** Chọn đệ quy hay stack lặp để tránh tràn stack.
7. **Cần xác minh kết quả thế nào?** Duyệt lại theo thứ tự đầu vào, kiểm tra số nút và bất biến cấu trúc.
8. **Có cần phục hồi đầy đủ cả vị trí null không?** Nếu có, dùng serialization chứa marker null hoặc định dạng cấu trúc tương đương.

Tóm tắt lựa chọn:

- **Preorder + inorder:** lựa chọn chuẩn khi nhãn phân biệt; hash map vị trí inorder, xây trái trước phải.
- **Postorder + inorder:** tương tự; đọc postorder từ cuối, xây phải trước trái.
- **Preorder + postorder:** chỉ đủ duy nhất khi có điều kiện cấu trúc bổ sung như full binary tree; nếu không, phải báo mơ hồ hoặc chấp nhận một quy ước chọn cây.
- **Nhãn trùng:** bổ sung ID/định danh nút hoặc thông tin phân biệt; không tự đoán.
- **Cần serialization có thể phục hồi:** thêm marker null hoặc ghi rõ cấu trúc liên kết.

## 20. Tổng kết

Dựng lại cây nhị phân từ traversal là bài toán về **thông tin có đủ để xác định cấu trúc hay không**, chứ không chỉ là viết đệ quy:

- **Preorder + inorder** xác định duy nhất cây khi nhãn phân biệt: preorder cho gốc, inorder chia trái/phải.
- **Postorder + inorder** cũng xác định duy nhất: postorder cho gốc ở cuối; khi đọc ngược phải dựng cây con phải trước.
- **Preorder + postorder** không đủ cho cây nhị phân tổng quát vì một nút có một con không cho biết vị trí trái hay phải. Nếu cây **full/proper** và nhãn phân biệt, ranh giới hai cây con được xác định duy nhất.
- **Nhãn trùng** làm mất khả năng tìm vị trí gốc duy nhất; dùng ID nút hoặc ràng buộc bổ sung.
- **Bảng băm vị trí** giảm việc tìm gốc từ quét tuyến tính O(n²) trường hợp xấu xuống O(n) kỳ vọng, với O(n) bộ nhớ cho bảng vị trí.
- **Xác minh đầu vào và traversal sau dựng** giúp phát hiện dữ liệu mâu thuẫn; cây lệch cần cân nhắc giới hạn đệ quy.
- **Serialization có marker null** mang nhiều thông tin hơn traversal phẳng và có thể khôi phục cả những vị trí con vắng mặt.

Khi thiết kế hệ thống lưu hoặc truyền cây, hãy chọn dữ liệu đầu vào sao cho **các nút được nhận diện rõ, điều kiện hình dạng được công bố và cấu trúc có thể kiểm chứng**. Đây là cách kết hợp cây, bảng băm, stack và các phép duyệt để biến một dãy thứ tự thành một cấu trúc có bất biến rõ ràng.
