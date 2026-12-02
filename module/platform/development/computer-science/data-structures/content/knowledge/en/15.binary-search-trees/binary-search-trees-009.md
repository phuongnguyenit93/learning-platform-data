# Duyệt giữa để lấy các khóa theo thứ tự

**Cây tìm kiếm nhị phân** (*binary search tree – BST*) lưu khóa theo một quy tắc thứ tự: khóa nhỏ hơn một nút nằm trong cây con trái, khóa lớn hơn nằm trong cây con phải. Nhờ quy tắc này, phép **duyệt giữa** (*inorder traversal*) — trái, nút hiện tại, phải — tạo ra các khóa theo **thứ tự không giảm**. Đây là một cách lấy dữ liệu đã sắp xếp trực tiếp từ BST mà không cần gom toàn bộ khóa rồi gọi hàm sắp xếp.

Bài thuộc chương **Cây tìm kiếm nhị phân** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xác định bất biến thứ tự của BST, chứng minh vì sao inorder trả khóa có thứ tự, cài đặt bằng đệ quy và stack tường minh, xử lý khóa trùng, duyệt giảm dần, truy vấn một khoảng và phân tích chi phí theo chiều cao cây. Những nội dung này liên kết BST với **stack, mảng, danh sách, bảng băm và heap**: mỗi cấu trúc có lợi thế riêng, còn BST đặc biệt hữu ích khi vừa cần tìm theo khóa vừa cần duyệt theo thứ tự.

## 1. BST lưu khóa theo bất biến nào?

Một **BST** là cây nhị phân có gốc, thỏa quy tắc thứ tự ở **toàn bộ cây con**, không chỉ giữa nút và hai con trực tiếp.

Với quy ước **không lưu khóa trùng thành nút riêng**, tại mỗi nút x:

- Mọi khóa trong cây con trái của x **nhỏ hơn** khóa x.
- Mọi khóa trong cây con phải của x **lớn hơn** khóa x.
- Hai cây con trái/phải cũng phải tự thỏa bất biến BST.

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13
~~~

Ví dụ này là BST vì mọi khóa dưới nút 8 ở bên trái đều nhỏ hơn 8, còn bên phải đều lớn hơn 8. Dưới nút 3, khóa 1 nằm trái; 4, 6, 7 nằm trong cây con phải. Dưới nút 10, khóa 13 và 14 đều lớn hơn 10; 13 nằm trái 14.

**Điều kiện toàn cục rất quan trọng.** Chỉ kiểm tra khóa của con trái nhỏ hơn nút và khóa của con phải lớn hơn nút tại từng nút là chưa đủ; một hậu duệ sâu có thể nằm sai phía so với tổ tiên.

### Quy ước khóa trùng

BST cần một quy ước nhất quán cho khóa bằng nhau. Bài này dùng cách **mỗi khóa phân biệt có một nút, số lần xuất hiện được lưu trong count**. Khi đó:

\[
\forall k\in left(x): k<x.key,\qquad
\forall k\in right(x): k>x.key.
\]

Count là số nguyên dương và không ảnh hưởng đến vị trí nút trong cây. Cách khác là cho phép khóa bằng nhau đi về một phía, nhưng cần giữ đúng quy tắc đó trong insert, search, delete và validation; nếu không, kết quả inorder có thể khó kiểm soát.

## 2. Duyệt giữa là trái – nút – phải

**Inorder** xử lý một nút theo ba bước:

1. Duyệt hết cây con trái.
2. Thăm nút hiện tại.
3. Duyệt hết cây con phải.

Với BST ở trên:

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13

Inorder:
1 → 3 → 4 → 6 → 7 → 8 → 10 → 13 → 14
~~~

Ta nhận được dãy **tăng dần** vì mọi khóa trong cây con trái nhỏ hơn khóa nút, còn mọi khóa trong cây con phải lớn hơn khóa nút.

Ba thứ tự duyệt thường gặp:

| Kiểu duyệt | Quy tắc | Với cây ví dụ |
| --- | --- | --- |
| **Preorder** | Nút → trái → phải | 8, 3, 1, 6, 4, 7, 10, 14, 13 |
| **Inorder** | Trái → nút → phải | **1, 3, 4, 6, 7, 8, 10, 13, 14** |
| **Postorder** | Trái → phải → nút | 1, 4, 7, 6, 3, 13, 14, 10, 8 |

Preorder thường phù hợp khi cần xử lý nút trước các cây con; postorder phù hợp với phép tính từ con lên cha. **Inorder có ý nghĩa đặc biệt với BST** vì nó khai thác trực tiếp bất biến thứ tự để xuất khóa đã sắp xếp.

## 3. Vì sao inorder của BST luôn có thứ tự?

Ta chứng minh bằng quy nạp theo số nút của cây.

**Cơ sở:** cây rỗng có dãy inorder rỗng; cây chỉ có một nút có dãy một phần tử. Cả hai đều có thứ tự không giảm.

**Bước quy nạp:** giả sử mọi BST nhỏ hơn đều có dãy inorder không giảm. Xét một nút x:

- Theo giả thiết quy nạp, dãy inorder của cây con trái đã có thứ tự.
- Mọi khóa bên trái đều **nhỏ hơn x.key**.
- Nút x được đưa vào sau toàn bộ dãy trái.
- Mọi khóa bên phải đều **lớn hơn x.key**.
- Theo giả thiết quy nạp, dãy inorder bên phải cũng có thứ tự.

Ghép ba phần:

\[
inorder(x)=inorder(x.left)\;+\;[x.key]\;+\;inorder(x.right)
\]

Ta được một dãy tăng dần nghiêm ngặt nếu các khóa phân biệt. Nếu lưu số lần xuất hiện bằng count, việc lặp lại khóa tại vị trí nút tạo dãy **không giảm**.

**Kết luận:** thứ tự của kết quả không đến từ thuật toán tự sắp xếp, mà đến từ **bất biến BST**. Nếu cấu trúc không thỏa bất biến, inorder vẫn chạy được nhưng không có bảo đảm trả khóa đã sắp xếp.

## 4. Cài đặt BST nhỏ để quan sát kết quả

Ví dụ dưới đây lưu mỗi khóa phân biệt một lần và đếm số lần xuất hiện bằng count. Quy tắc so sánh giả định các khóa có **thứ tự toàn phần ổn định**; ví dụ số nguyên và chuỗi cùng kiểu đáp ứng giả định này.

~~~python
class BSTNode:
    def __init__(self, key):
        self.key = key
        self.count = 1
        self.left = None
        self.right = None


def bst_insert(root, key):
    if root is None:
        return BSTNode(key)

    current = root
    while True:
        if key < current.key:
            if current.left is None:
                current.left = BSTNode(key)
                return root
            current = current.left
        elif current.key < key:
            if current.right is None:
                current.right = BSTNode(key)
                return root
            current = current.right
        else:
            # Hai khóa tương đương theo quan hệ thứ tự.
            current.count += 1
            return root


def build_bst(values):
    root = None
    for value in values:
        root = bst_insert(root, value)
    return root


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
~~~

**Vì sao dùng hai phép so sánh nhỏ hơn?** Nếu cả key < current.key và current.key < key đều sai, theo hợp đồng thứ tự của ví dụ, hai khóa được xem là tương đương. Cách viết này dùng được với kiểu chỉ định nghĩa phép <; tuy nhiên kiểu khóa vẫn phải tuân theo quan hệ thứ tự nhất quán. Không nên đưa NaN hoặc khóa có so sánh không nhất quán vào BST nếu chưa chuẩn hóa.

Ta có thể đếm cả số nút phân biệt lẫn tổng số lần xuất hiện:

~~~python
root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13, 6, 6])

# Có 9 khóa phân biệt, 11 lần xuất hiện.
assert root.key == 8
assert root.left.right.count == 3
~~~

**Phân biệt count và số nút:** với cách biểu diễn này, một triệu lần xuất hiện của khóa 6 vẫn chỉ dùng **một nút** có count = 1.000.000. Khi xuất mọi lần xuất hiện, kết quả có một triệu phần tử; khi xuất các khóa phân biệt, chỉ xuất 6 một lần.

## 5. Inorder đệ quy: cách viết trực tiếp nhất

Phiên bản đệ quy thể hiện chính xác định nghĩa:

~~~python
def inorder_recursive(root):
    result = []

    def visit(node):
        if node is None:
            return
        visit(node.left)
        result.extend([node.key] * node.count)
        visit(node.right)

    visit(root)
    return result


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert inorder_recursive(root) == [
    1, 3, 4, 6, 7, 8, 10, 13, 14
]
assert inorder_recursive(None) == []
~~~

Lệnh visit(node.left) hoàn tất trước khi ghi node.key; visit(node.right) chỉ chạy sau đó. Chính thứ tự ba lệnh này tạo ra **trái – nút – phải**.

**Giới hạn:** mỗi lời gọi giữ một khung trên call stack. Nếu BST lệch thành một dây dài d nút, độ sâu lời gọi có thể là O(d), khiến runtime có giới hạn đệ quy báo lỗi hoặc tràn stack. Khi cây sâu không được kiểm soát, phiên bản lặp giúp quản lý stack rõ ràng.

## 6. Inorder không đệ quy bằng stack tường minh

Ta mô phỏng trạng thái quay về của đệ quy:

- current là nút đang đi xuống.
- stack lưu các tổ tiên đang chờ được thăm.
- Khi không còn nút trái để đi tiếp, pop tổ tiên gần nhất, thăm nó rồi chuyển sang cây con phải.

~~~text
              8
             / \
            3   10
           / \    \
          1   6    14
             / \   /
            4   7 13

Đi xuống trái: push 8, 3, 1
current = None

Pop 1  -> thăm 1
Pop 3  -> thăm 3, chuyển sang cây con phải là 6
Đi xuống trái của 6: push 6, 4
Pop 4  -> thăm 4
Pop 6  -> thăm 6, chuyển sang 7
...
~~~

### Mã Python

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        # Ghi nhớ toàn bộ tổ tiên khi đi hết nhánh trái.
        while current is not None:
            stack.append(current)
            current = current.left

        # Không còn trái: quay lại nút gần nhất.
        current = stack.pop()
        result.extend([current.key] * current.count)

        # Sau khi thăm nút, xử lý cây con phải.
        current = current.right

    return result


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert inorder_iterative(root) == [
    1, 3, 4, 6, 7, 8, 10, 13, 14
]
assert inorder_iterative(None) == []
~~~

**Điều kiện vòng ngoài phải là current khác None HOẶC stack chưa rỗng.** Khi current trở thành None, vẫn còn các tổ tiên trong stack cần pop và thăm. Nếu chỉ lặp khi current khác None, thuật toán dừng ngay khi vừa chạm đáy nhánh trái và bỏ qua phần còn lại.

## 7. Bất biến của stack trong inorder

Trước mỗi lượt của vòng ngoài:

1. Mọi khóa đã thêm vào result đã được thăm đúng thứ tự inorder.
2. Mỗi nút trong stack là một tổ tiên đã được đưa vào khi đi xuống nhánh trái, nhưng **chưa được thăm**.
3. Đỉnh stack là tổ tiên gần nhất cần quay lại sau khi hoàn tất nhánh trái hiện tại.
4. current là gốc của cây con tiếp theo cần đi sâu; nếu current là None, ta phải quay lại từ stack.

Khi pop nút x, cây con trái của x đã hoàn tất. Vì vậy có thể thăm x an toàn. Sau đó chuyển sang x.right; toàn bộ cây con phải sẽ được xử lý trước khi quay lại tổ tiên xa hơn.

### Mỗi nút được push và pop bao nhiêu lần?

Với một cây hợp lệ:

- Mỗi nút được push đúng **một lần** khi ta đi xuống nhánh trái.
- Mỗi nút được pop đúng **một lần** để thăm.
- Mỗi liên kết trái/phải được xét số lần hằng.

Do đó thời gian duyệt toàn cây là **O(d)** nếu d là số nút phân biệt. Nếu mỗi nút phát ra count lần, thời gian tạo toàn bộ kết quả còn phải tính tổng số lần xuất hiện **N = Σ count**.

Stack giữ một đường tổ tiên, nên bộ nhớ phụ là **O(h)** với h là chiều cao tính bằng số nút. Mảng result cần thêm O(N) nếu vật chất hóa tất cả lần xuất hiện.

## 8. Sinh khóa lười bằng generator

Không phải lúc nào cũng cần tạo một list chứa mọi khóa. Nếu chỉ muốn đọc tuần tự, ta có thể yield từng khóa:

~~~python
def iter_inorder(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        for _ in range(current.count):
            yield current.key
        current = current.right


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13, 6, 6])
assert list(iter_inorder(root)) == [
    1, 3, 4, 6, 6, 6, 7, 8, 10, 13, 14
]
~~~

Generator có một số lợi ích:

- Không cấp phát trước mảng O(N) chứa tất cả kết quả.
- Có thể dừng ngay khi đã đọc đủ số khóa cần thiết.
- Có thể nối trực tiếp với bộ lọc, ghi file, xử lý luồng hoặc phép tổng hợp.

Với một lượt duyệt đầy đủ, thời gian vẫn O(d + N) nếu phát mỗi lần xuất hiện. Bộ nhớ stack phụ O(h); dữ liệu đầu ra có thể được xử lý từng phần thay vì giữ toàn bộ trong RAM.

**Lưu ý về thay đổi cây:** nếu cây bị chèn/xóa trong khi generator đang tạm dừng tại yield, kết quả có thể phản ánh trạng thái trộn giữa trước và sau thay đổi. Nếu cần iterator ổn định, quy định cây không được sửa trong thời gian duyệt hoặc dùng cơ chế version/snapshot.

## 9. Khóa trùng: xuất một lần hay lặp theo số đếm?

Với cây được cài đặt theo quy ước count, có hai nhu cầu khác nhau:

- **Khóa phân biệt theo thứ tự:** mỗi nút chỉ xuất một lần.
- **Mọi lần xuất hiện theo thứ tự:** mỗi khóa được lặp count lần.

~~~python
def iter_distinct_inorder(root):
    stack = []
    current = root
    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left
        current = stack.pop()
        yield current.key
        current = current.right


root = build_bst([5, 2, 8, 5, 5, 2])

assert list(iter_distinct_inorder(root)) == [2, 5, 8]
assert list(iter_inorder(root)) == [2, 2, 5, 5, 5, 8]
~~~

Nếu mỗi khóa trùng được lưu thành **nút riêng**, thứ tự inorder có thể vẫn không giảm, nhưng phải quy định khóa bằng nhau đi bên trái hay bên phải. Khi đó mọi thao tác insert/search/delete và validation phải cùng tuân theo quy ước; không được thay đổi chính sách giữa chừng.

**Không dùng set để loại trùng sau khi duyệt nếu cần giữ số lần xuất hiện.** Set sẽ làm mất bội số; nếu chỉ cần khóa phân biệt thì generator iter_distinct_inorder đã đáp ứng mà không cần cấp thêm set.

## 10. Duyệt ngược: lấy khóa giảm dần

Đổi thứ tự hai cây con thành **phải – nút – trái** sẽ tạo khóa theo thứ tự **không tăng**. Đây thường được gọi là **reverse inorder**:

~~~python
def iter_reverse_inorder(root):
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.right

        current = stack.pop()
        for _ in range(current.count):
            yield current.key
        current = current.left


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert list(iter_reverse_inorder(root)) == [
    14, 13, 10, 8, 7, 6, 4, 3, 1
]
~~~

Không cần sắp xếp lại kết quả tăng dần bằng reverse. Cấu trúc BST cho phép duyệt trực tiếp theo chiều ngược. Với generator, ta có thể lấy **k khóa lớn nhất** bằng cách đọc k phần tử đầu của reverse inorder.

## 11. Truy vấn một khoảng khóa bằng inorder có cắt tỉa

Giả sử cần lấy các khóa trong đoạn đóng **[low, high]**. Duyệt toàn bộ BST rồi lọc vẫn đúng, nhưng có thể đi vào nhiều nhánh không liên quan.

Nhờ bất biến BST:

- Nếu node.key < low, toàn bộ cây con trái còn nhỏ hơn node, nên chắc chắn **không thuộc khoảng**. Bỏ qua trái, đi sang phải.
- Nếu node.key > high, toàn bộ cây con phải còn lớn hơn node, nên **không thuộc khoảng**. Sau khi đã xử lý xong trái và gặp node này theo inorder, có thể kết thúc.
- Nếu low <= node.key <= high, phát khóa rồi tiếp tục cây con phải; các khóa tiếp theo vẫn theo thứ tự.

~~~python
def iter_range(root, low, high):
    if high < low:
        return

    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            if current.key < low:
                # Trái của current chắc chắn nhỏ hơn low.
                current = current.right
            else:
                stack.append(current)
                current = current.left

        if not stack:
            break

        current = stack.pop()
        if high < current.key:
            # Inorder đã tới khóa lớn hơn high; phần sau càng lớn.
            break

        for _ in range(current.count):
            yield current.key
        current = current.right


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert list(iter_range(root, 4, 10)) == [4, 6, 7, 8, 10]
assert list(iter_range(root, 11, 12)) == []
assert list(iter_range(root, 9, 3)) == []
~~~

Với h là chiều cao, và q là số **nút khóa phân biệt** nằm trong khoảng, cách cắt tỉa thường tốn **O(h + q)** thời gian; nếu phát mọi bản sao thì cộng thêm số lần xuất ra. Bộ nhớ stack O(h). Trong cây lệch, h có thể là O(d), nên truy vấn khoảng xấu nhất vẫn O(d + q).

**Đây là lợi thế của BST so với heap:** heap hỗ trợ lấy phần tử ưu tiên nhất nhanh, nhưng không duy trì toàn bộ thứ tự khóa để cắt tỉa một khoảng theo cùng cách.

## 12. Lấy khóa nhỏ nhất, lớn nhất và phần tử thứ k

### Khóa nhỏ nhất/lớn nhất

Trong BST:

- **Nhỏ nhất** là nút ngoài cùng bên trái.
- **Lớn nhất** là nút ngoài cùng bên phải.

~~~python
def min_node(root):
    if root is None:
        return None
    current = root
    while current.left is not None:
        current = current.left
    return current


def max_node(root):
    if root is None:
        return None
    current = root
    while current.right is not None:
        current = current.right
    return current


root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])
assert min_node(root).key == 1
assert max_node(root).key == 14
~~~

Hai phép này đi theo một đường từ gốc xuống, có thời gian O(h), bộ nhớ phụ O(1).

### Phần tử nhỏ thứ k

Nếu count lưu số lần xuất hiện, cần nói rõ k tính theo **lần xuất hiện** hay theo **khóa phân biệt**. Phiên bản đơn giản có thể đọc k phần tử từ iterator:

~~~python
def kth_smallest(root, k):
    if k <= 0:
        raise ValueError("k phải bắt đầu từ 1")
    for index, key in enumerate(iter_inorder(root), start=1):
        if index == k:
            return key
    raise IndexError("k vượt quá tổng số lần xuất hiện")


def kth_distinct_smallest(root, k):
    if k <= 0:
        raise ValueError("k phải bắt đầu từ 1")
    for index, key in enumerate(iter_distinct_inorder(root), start=1):
        if index == k:
            return key
    raise IndexError("k vượt quá số khóa phân biệt")


root = build_bst([5, 2, 8, 5, 5, 2])
assert kth_smallest(root, 1) == 2
assert kth_smallest(root, 4) == 5
assert kth_distinct_smallest(root, 3) == 8
~~~

Chi phí là **O(h + k)** trong mô hình duyệt lười, vì cần đi đến phần tử thứ k; nếu k lớn, có thể gần O(d + N). Nếu truy vấn k-th xuất hiện thường xuyên, có thể **bổ sung subtree_size** vào mỗi nút và cập nhật nó sau insert/delete/rotation. Khi đó so k với kích thước cây con trái giúp đi xuống một đường, đạt O(h), nhưng đổi lại mọi phép biến đổi phải bảo trì metadata chính xác.

## 13. Inorder như một luồng khóa đã sắp xếp

Vì inorder trả khóa không giảm, BST có thể đóng vai trò như một **nguồn dữ liệu đã sắp xếp**:

- Ghi tuần tự khóa ra file hoặc stream.
- Tạo danh sách tăng dần mà không gọi sort.
- Tìm phần tử thứ k bằng cách đọc k mục đầu.
- Tìm các khóa trong khoảng bằng cắt tỉa.
- So sánh hai BST bằng cách duyệt hai iterator song song.
- Hợp nhất hai nguồn khóa đã sắp xếp bằng kỹ thuật hai con trỏ.

### So sánh hai BST có cùng tập khóa và số lần xuất hiện

~~~python
def same_multiset_bst(a, b):
    left = iter_inorder(a)
    right = iter_inorder(b)

    sentinel = object()
    while True:
        x = next(left, sentinel)
        y = next(right, sentinel)
        if x is sentinel or y is sentinel:
            return x is sentinel and y is sentinel
        if x != y:
            return False


first = build_bst([8, 3, 10, 1, 6])
second = build_bst([6, 1, 10, 8, 3])
third = build_bst([8, 3, 10, 1, 6, 6])

assert same_multiset_bst(first, second)
assert not same_multiset_bst(first, third)
~~~

Hai BST có hình dạng khác nhau nhưng cùng dãy inorder thì có cùng **multiset khóa** theo thứ tự. Không cần chuyển cả hai thành list; mỗi iterator chỉ cần stack O(h) và có thể dừng ngay khi gặp khác biệt.

### Hợp nhất hai luồng tăng dần

Nếu có hai BST A và B, có thể lấy kết quả tăng dần từ cả hai rồi dùng hai con trỏ để tạo dãy hợp nhất trong **O(nA + nB)** thời gian. Đây là cùng kỹ thuật merge trong merge sort, nhưng nguồn dữ liệu là hai iterator inorder thay vì hai mảng đã có sẵn.

Nếu chỉ cần xử lý một lần, không nhất thiết phải lưu cả hai mảng O(nA+nB); có thể đọc lười và phát kết quả từng phần tử.

## 14. Phân tích độ phức tạp theo số nút và chiều cao

Đặt:

- **d:** số khóa phân biệt, tương ứng số nút BST trong cách lưu count.
- **N:** tổng số lần xuất hiện, \(N=\sum count\).
- **h:** chiều cao tính theo số nút.

| Công việc | Thời gian | Bộ nhớ phụ |
| --- | --- | --- |
| Inorder chỉ các nút phân biệt | O(d) | O(h) stack |
| Inorder phát mọi lần xuất hiện | O(d + N) | O(h) stack, không tính đầu ra |
| Inorder tạo list mọi lần xuất hiện | O(d + N) | O(h + N) |
| Reverse inorder | O(d + N) nếu phát mọi bản sao | O(h) |
| Min/max | O(h) | O(1) |
| Truy vấn khoảng, q khóa phân biệt khớp | Thường O(h + q), cộng số bản sao xuất | O(h) |
| Tìm phần tử nhỏ thứ k bằng iterator | O(h + k) trong cách tính theo số lần pop/yield | O(h) |

**Tại sao không viết mọi truy vấn là O(log d)?** BST không tự động cân bằng. Với cây cân bằng, h = O(log d), nhưng với cây lệch, h = O(d). Bản thân inorder toàn cây luôn phải thăm mọi nút phân biệt, nên thời gian là O(d), không phải O(log d).

## 15. Hình dạng BST quyết định chi phí bộ nhớ stack

### Cây cân bằng tương đối

~~~text
              8
           /     \
          4       12
         / \     /  \
        2   6   10  14
       / \ / \  / \ / \
      1  3 5 7 9 11 13 15
~~~

Chiều cao h = O(log d). Khi đi sâu xuống nhánh trái, stack giữ tối đa một đường tổ tiên, nên bộ nhớ phụ của inorder là O(log d).

### Cây lệch thành dây trái

~~~text
          5
         /
        4
       /
      3
     /
    2
   /
  1
~~~

Chiều cao h = d. Thuật toán phải push gần như toàn bộ đường trước khi có thể pop nút đầu tiên, nên stack có thể đạt O(d).

### Cây lệch thành dây phải

~~~text
  1
   \
    2
     \
      3
       \
        4
         \
          5
~~~

Stack inorder có thể chỉ giữ một vài nút tại một thời điểm vì mỗi nút không có cây con trái; giới hạn tổng quát O(h) vẫn đúng. Thời gian duyệt vẫn O(d).

**Kết luận:** inorder không đệ quy tránh giới hạn call stack của ngôn ngữ, nhưng không biến một BST lệch thành cây cân bằng. Nếu cần hiệu năng ổn định cho search/insert/delete, hãy cân nhắc **AVL, Red–Black Tree** hoặc cấu trúc có bảo đảm chiều cao.

## 16. Quy tắc so sánh và dữ liệu khóa

Inorder chỉ đảm bảo kết quả có thứ tự nếu mọi phép so sánh khóa nhất quán. Một BST cần một **quan hệ thứ tự toàn phần** hoặc hợp đồng so sánh đủ mạnh để xác định nhánh trái, nhánh phải và tương đương.

### Các khóa phải so sánh được với nhau

Trong Python:

~~~python
assert 3 < 8
assert "apple" < "pear"
~~~

Nhưng không nên trộn tùy ý số và chuỗi:

~~~python
# 3 < "apple"  # TypeError trong Python 3
~~~

Nếu khóa là đối tượng, hãy cung cấp một quy tắc so sánh nhất quán, chẳng hạn so theo một trường ID duy nhất.

### NaN và thứ tự không nhất quán

Giá trị float("nan") có các phép so sánh <, >, == không tuân theo thứ tự thông thường. Trong mã insert ở mục 4, hai phép < đều có thể sai và NaN bị coi nhầm như khóa tương đương. Vì thế **không đưa NaN vào BST theo ví dụ này** nếu chưa định nghĩa cách chuẩn hóa hoặc comparator xử lý NaN.

### Thay đổi khóa sau khi chèn

Nếu khóa là một đối tượng mutable và trường tham gia so sánh bị thay đổi sau khi chèn, nút có thể nằm sai nhánh. Inorder khi đó không còn đảm bảo kết quả đúng thứ tự. Cách an toàn:

- Dùng khóa bất biến.
- Hoặc xóa nút theo khóa cũ rồi chèn lại theo khóa mới.
- Không sửa trực tiếp trường định danh của một nút đang thuộc BST.

## 17. Inorder và các cấu trúc dữ liệu khác

| Cấu trúc | Lấy phần tử nhỏ nhất | Duyệt toàn bộ theo thứ tự | Điểm mạnh chính |
| --- | --- | --- | --- |
| **BST thường** | O(h) | O(d), qua inorder | Đơn giản, hỗ trợ thứ tự nếu giữ invariant |
| **BST tự cân bằng** | O(log d) | O(d) | Chiều cao được kiểm soát |
| **Mảng đã sắp xếp** | O(1) ở đầu mảng | O(d) | Duyệt tuần tự nhanh, tìm kiếm nhị phân |
| **Linked list đã sắp xếp** | O(1) nếu giữ head | O(d) | Chèn vị trí đã biết thuận tiện, tìm kiếm chậm |
| **Hash map/set** | Không có min theo thứ tự chung | Không bảo đảm thứ tự khóa theo ngữ nghĩa | Tra cứu khóa kỳ vọng O(1) |
| **Heap** | O(1) cho min-heap ở gốc | Không xuất toàn bộ theo thứ tự chỉ bằng duyệt | Lấy min/max ưu tiên nhanh |

**Heap không thay thế BST khi cần duyệt mọi khóa tăng dần.** Pop liên tục từ min-heap có thể tạo dãy tăng, nhưng mỗi lần pop tốn O(log d), tổng O(d log d), và làm thay đổi heap. Inorder trên BST có thứ tự giữ nguyên cấu trúc và tốn O(d).

Ngược lại, BST thường không thay thế hash map khi chỉ cần tìm chính xác một khóa và không quan tâm thứ tự; hash map có thể có thao tác kỳ vọng O(1), còn BST phụ thuộc h.

## 18. Duyệt tăng dần có làm thay đổi BST không?

**Không.** Inorder chỉ đọc các liên kết và giá trị. Stack được tạo riêng cho lượt duyệt; khi kết thúc, cấu trúc cây không thay đổi.

~~~python
root = build_bst([8, 3, 10, 1, 6, 14, 4, 7, 13])

before = {
    "root": root,
    "left": root.left,
    "right": root.right,
    "left_key": root.left.key,
}

result = list(iter_inorder(root))

assert result == [1, 3, 4, 6, 7, 8, 10, 13, 14]
assert root is before["root"]
assert root.left is before["left"]
assert root.right is before["right"]
assert root.left.key == before["left_key"]
~~~

Điều này khác với phép biến đổi như mirror hoặc rotation: các phép đó thay đổi liên kết và có thể thay đổi bất biến BST nếu thực hiện sai. Một iterator inorder chỉ nên được xem là **đọc cấu trúc hiện tại**.

### Nếu chèn/xóa trong lúc đang duyệt thì sao?

Một iterator dựa trên stack đã ghi nhớ một số tổ tiên. Nếu cấu trúc thay đổi trong khi nó đang hoạt động:

- Nút mới có thể nằm ở một nhánh mà iterator đã đi qua.
- Nút đang chờ có thể bị gỡ khỏi cây.
- Một rotation có thể làm các liên kết mà iterator dựa vào thay đổi.

Không nên giả định iterator tự động phản ánh một snapshot nhất quán. Hãy quy định **không sửa cây trong lúc duyệt**, khóa cấu trúc, dùng snapshot hoặc dùng iterator có kiểm tra version theo thiết kế.

## 19. Kiểm thử kết quả inorder và lỗi thường gặp

### Kiểm thử với ví dụ và trường hợp biên

~~~python
# Cây rỗng.
assert list(iter_inorder(None)) == []

# Một nút.
single = BSTNode(42)
assert list(iter_inorder(single)) == [42]

# Chỉ có nhánh trái.
left_chain = build_bst([5, 4, 3, 2, 1])
assert list(iter_inorder(left_chain)) == [1, 2, 3, 4, 5]

# Chỉ có nhánh phải.
right_chain = build_bst([1, 2, 3, 4, 5])
assert list(iter_inorder(right_chain)) == [1, 2, 3, 4, 5]

# Khóa trùng được đếm trong một nút.
duplicates = build_bst([5, 5, 2, 5, 8, 2])
assert list(iter_inorder(duplicates)) == [2, 2, 5, 5, 5, 8]
assert list(iter_distinct_inorder(duplicates)) == [2, 5, 8]
~~~

### Kiểm tra thuộc tính không giảm

Với BST hợp lệ, dãy inorder phải thỏa:

\[
\forall i>0:\quad result[i-1]\le result[i].
\]

Có thể kiểm tra theo luồng, không cần giữ cả dãy:

~~~python
def is_nondecreasing_inorder(root):
    sentinel = object()
    previous = sentinel

    for key in iter_inorder(root):
        if previous is not sentinel and key < previous:
            return False
        previous = key
    return True
~~~

Phép kiểm tra này giúp phát hiện một số lỗi thứ tự, nhưng **không thay thế kiểm tra cấu trúc cây**. Nếu liên kết có chu trình, generator có thể không kết thúc; nếu có nút chia sẻ, một giá trị có thể được phát nhiều lần. Trước khi kiểm tra thứ tự trên dữ liệu không đáng tin cậy, cần xác minh nó là cây hữu hạn hoặc dùng duyệt đồ thị có visited phù hợp.

### Bảng lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ inorder của mọi cây nhị phân đều tăng dần | Kết luận sai trên cây không phải BST | Kiểm tra bất biến BST |
| Chỉ kiểm tra con trực tiếp | Bỏ sót hậu duệ nằm sai phía tổ tiên | Xét bất biến trên toàn cây con |
| Thăm nút trước khi đi trái | Kết quả giống preorder hoặc sai thứ tự | Thực hiện trái → nút → phải |
| Dừng vòng lặp khi current là None | Bỏ các tổ tiên đang chờ trong stack | Điều kiện current hoặc stack |
| Push sai thứ tự khi đổi sang stack kiểu khác | Thay đổi thứ tự duyệt | Phân tích LIFO và thứ tự push/pop |
| Quên count khi có khóa trùng | Mất số lần xuất hiện | Phân biệt khóa phân biệt và tổng multiplicity |
| Dùng set để loại trùng | Mất bội số và có thể mất thứ tự | Dùng count hoặc generator distinct |
| Giả định BST luôn cân bằng | Ước lượng sai O(h) thành O(log d) | Xét trường hợp h = d |
| Gọi hàm sort sau inorder mà không cần | Tốn thêm thời gian/bộ nhớ | Dùng trực tiếp luồng inorder |
| Sửa cây trong lúc generator chạy | Iterator có thể bỏ sót hoặc lặp nút | Dùng snapshot/khóa/version |
| Dùng khóa không có thứ tự nhất quán | Nút đi sai nhánh, inorder không còn đúng | Chuẩn hóa comparator/khóa |
| Dùng inorder để tìm khoảng nhưng duyệt mọi nhánh | Làm nhiều việc không cần thiết | Cắt tỉa theo low/high |

## 20. Quy trình áp dụng và câu hỏi tự kiểm tra

Khi cần lấy khóa có thứ tự từ BST:

1. **Xác minh cấu trúc:** dữ liệu thực sự là cây có gốc, không chu trình/chia sẻ nút ngoài ý muốn.
2. **Xác minh bất biến BST:** khóa trái nhỏ hơn, khóa phải lớn hơn theo cùng một quy tắc so sánh toàn cục.
3. **Chốt quy ước trùng khóa:** một nút kèm count, hay nhiều nút có quy tắc bằng nhau đi về một phía.
4. **Chọn cách duyệt:** đệ quy cho cây nhỏ, stack tường minh cho cây sâu, generator khi muốn đọc lười.
5. **Chọn chiều:** trái–nút–phải cho tăng dần; phải–nút–trái cho giảm dần.
6. **Cắt tỉa nếu có khoảng:** bỏ cây con chắc chắn nằm ngoài [low, high].
7. **Phân tích chi phí:** số nút d, số lần xuất hiện N, chiều cao h và bộ nhớ đầu ra.
8. **Giữ ổn định khi duyệt:** không thay đổi liên kết trong lúc iterator đang hoạt động, trừ khi đã định nghĩa cơ chế snapshot/version.

### Câu hỏi tự kiểm tra

1. Bất biến BST khác gì so với việc chỉ yêu cầu khóa con trái nhỏ hơn nút và khóa con phải lớn hơn nút trực tiếp?
2. Với cây ở mục 1, hãy viết kết quả preorder, inorder và postorder. Dãy nào tăng dần?
3. Chứng minh bằng quy nạp rằng inorder của BST có khóa phân biệt trả khóa tăng dần.
4. Vì sao inorder trên một cây nhị phân tùy ý không đảm bảo khóa có thứ tự?
5. Trong thuật toán lặp, vai trò của current và stack là gì?
6. Vì sao điều kiện vòng lặp phải là current khác None hoặc stack chưa rỗng?
7. Với cây lệch có d nút, stack inorder có thể cần O(d) bộ nhớ không? Vì sao?
8. Phân biệt iter_inorder và iter_distinct_inorder khi một nút có count > 1.
9. Làm thế nào đổi inorder thành reverse inorder để lấy khóa giảm dần?
10. Vì sao truy vấn [low, high] có thể bỏ cây con trái khi node.key < low?
11. Muốn tìm phần tử nhỏ thứ k nhanh hơn khi có nhiều truy vấn, cần bổ sung metadata nào vào mỗi nút?
12. Vì sao heap không cho phép duyệt toàn bộ khóa tăng dần chỉ bằng cách đi qua các liên kết?
13. Điều gì có thể xảy ra nếu chèn/xóa hoặc rotation cây khi generator inorder đang tạm dừng?
14. Vì sao cần phân biệt số khóa phân biệt d với tổng số lần xuất hiện N khi phân tích thời gian?

**Ghi nhớ:** BST giữ khóa theo bất biến **mọi khóa bên trái nhỏ hơn nút, mọi khóa bên phải lớn hơn nút**. Vì thế **inorder (trái – nút – phải)** trả khóa theo thứ tự không giảm; **reverse inorder** trả theo thứ tự không tăng. Cài đặt stack tường minh duyệt mỗi nút một lần trong **O(d) thời gian và O(h) bộ nhớ phụ**; nếu xuất mọi bản sao thì cộng chi phí theo N. Kết quả có thứ tự chỉ đúng khi BST và quy tắc so sánh được giữ nhất quán — chính bất biến của cấu trúc, chứ không phải bản thân thao tác duyệt, tạo ra thứ tự đó.
