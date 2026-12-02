# Dựng BST cân đối từ dãy khóa đã sắp xếp

> **Chương:** Cây tìm kiếm nhị phân  
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một cây tìm kiếm nhị phân (*Binary Search Tree — BST*) cho phép tìm khóa bằng cách so sánh tại nút hiện tại rồi đi sang trái hoặc phải. Nhưng BST không tự động nhanh: nếu chèn lần lượt các khóa đã tăng dần vào cây rỗng, mỗi khóa mới thường trở thành con phải của khóa trước, tạo thành một **chuỗi** có chiều cao gần bằng số nút. Khi đó tìm kiếm có thể mất `O(n)`.

Nếu đã có một dãy khóa **được sắp xếp**, ta có thể dựng BST cân đối ngay từ đầu bằng cách chọn **phần tử ở giữa làm gốc**, rồi áp dụng cùng cách làm cho nửa trái và nửa phải. Mỗi bước chia bài toán thành hai đoạn có kích thước gần bằng nhau; kết quả có chiều cao `O(log n)` và được dựng trong `O(n)` thời gian.

Bài học trình bày điều kiện đầu vào, bất biến thứ tự BST, cách chọn median, chứng minh chiều cao, cách cài đặt bằng Python/C++, biến thể cho danh sách liên kết đã sắp xếp, và những giới hạn sau khi cây bắt đầu nhận thêm/xóa khóa. Đây là cách kết nối **mảng, danh sách liên kết, cây và độ phức tạp** trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`.

## 1. BST và bất biến thứ tự

Với BST chứa các khóa phân biệt, tại mỗi nút `u`:

\[
\forall x\in left(u): x.key < u.key
\]
\[
\forall y\in right(u): y.key > u.key.
\]

Nghĩa là **mọi khóa** trong cây con trái nhỏ hơn khóa nút, và mọi khóa trong cây con phải lớn hơn khóa nút. Điều kiện chỉ so sánh hai con trực tiếp là chưa đủ.

Ví dụ:

```text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14

Cây con trái của 8 chỉ chứa khóa < 8.
Cây con phải của 8 chỉ chứa khóa > 8.
```

Tính chất tìm kiếm:

- Nếu khóa cần tìm bằng khóa nút hiện tại: tìm thấy.
- Nếu nhỏ hơn: mọi vị trí hợp lệ chỉ có thể nằm trong cây con trái.
- Nếu lớn hơn: mọi vị trí hợp lệ chỉ có thể nằm trong cây con phải.

Vì vậy, tìm kiếm đi theo một đường từ gốc xuống, có thời gian `O(h)` với `h` là chiều cao cây. BST cân đối giữ `h=O(log n)`; BST lệch có thể có `h=O(n)`.

### 1.1. Duyệt inorder trả về khóa tăng dần

Với BST có các khóa phân biệt, duyệt **inorder** (trái → nút → phải) trả về khóa theo thứ tự tăng dần:

```text
             8
           /   \
          3     12
         / \    / \
        1   6  10  14

Inorder: 1, 3, 6, 8, 10, 12, 14
```

Đây là phép kiểm tra hữu ích sau khi dựng cây. Tuy nhiên, inorder tăng dần chỉ kiểm tra một phần biểu hiện của thứ tự; khi xác minh một BST tổng quát, nên dùng **giới hạn dưới/trên** cho từng nhánh để bắt lỗi nằm sâu trong cây.

## 2. Điều kiện của dãy đầu vào

Cách dựng đơn giản nhất nhận một dãy:

\[
A[0],A[1],\ldots,A[n-1]
\]

thỏa mãn **tăng nghiêm ngặt**:

\[
A[i-1] < A[i]\quad \text{với mọi }1\le i<n.
\]

Điều này bảo đảm mọi khóa phân biệt và có thứ tự toàn phần phù hợp với phép so sánh BST.

### 2.1. Nếu dãy chưa được sắp xếp

Không thể chỉ lấy phần tử giữa theo chỉ số rồi giả định hai nửa thỏa bất biến BST. Trước tiên cần sắp xếp:

- Kiểm tra dãy đã tăng: `O(n)`.
- Nếu chưa, sắp xếp: thường `O(n\log n)`.
- Dựng cây từ dãy đã sắp xếp: `O(n)`.

Tổng thời gian khi cần sắp xếp vẫn là `O(n\log n)`. Nếu dữ liệu đã được sắp xếp từ nguồn trước đó, ta tránh được bước này.

### 2.2. Nếu có khóa trùng

Bài học dùng **BST nghiêm ngặt với khóa phân biệt**. Khi dữ liệu có khóa trùng, phải xác định hợp đồng trước khi dựng:

1. **Map:** mỗi khóa chỉ có một nút; khóa trùng được gộp hoặc cập nhật giá trị.
2. **Multiset:** một nút lưu `count` số lần xuất hiện của khóa; thứ tự cây vẫn nghiêm ngặt theo khóa.
3. **Khóa ghép:** dùng cặp `(key, unique_id)` để tạo thứ tự toàn phần nếu mỗi bản ghi trùng khóa vẫn cần là mục riêng.
4. **Quy tắc bằng nhau sang một phía:** có thể định nghĩa, nhưng cần áp dụng nhất quán trong tìm/chèn/xóa và có thể làm cây mất cân đối khi nhiều khóa bằng nhau.

Không nên âm thầm bỏ khóa trùng, cũng không nên chia một dãy toàn khóa giống nhau thành hai nửa rồi đặt chúng ở hai phía của gốc nếu hợp đồng yêu cầu `left < root < right`.

## 3. Ý tưởng chọn median làm gốc

Cho đoạn đã sắp xếp theo chỉ số nửa mở `[lo, hi)`:

- Nếu `lo=hi`, đoạn rỗng, trả cây con rỗng.
- Chọn `mid = lo + (hi-lo)//2`.
- Tạo nút mang khóa `A[mid]`.
- Dựng cây trái từ `[lo, mid)`.
- Dựng cây phải từ `[mid+1, hi)`.

```text
A = [1, 3, 6, 8, 10, 12, 14]

lo=0, hi=7, mid=3
             8
           /   \
  [1,3,6]       [10,12,14]
    mid=1          mid=5
      3              12
     / \            /  \
    1   6          10  14
```

Hai nửa đều có ba khóa, nên gốc 8 có hai cây con cùng kích thước. Mỗi cây con tiếp tục lấy median của đoạn riêng.

### 3.1. Chọn chỉ số giữa khi số phần tử chẵn

Nếu đoạn có số phần tử chẵn, có **hai phần tử giữa**. Chọn phần tử giữa thấp hơn hoặc cao hơn đều có thể tạo cây cân đối.

Với đoạn `[0,4)` có bốn phần tử, công thức `lo + (hi-lo)//2` chọn **phần tử giữa phía trên**. Khi chọn giữa phía dưới, hai cây con vẫn chênh lệch tối đa một nút.

Điều quan trọng không phải chọn đúng một median duy nhất, mà là giữ hai đoạn con có kích thước **gần bằng nhau** và không đưa khóa gốc vào lại một trong hai đoạn.

### 3.2. Vì sao dùng đoạn nửa mở?

Đoạn `[lo,hi)` gồm các chỉ số `lo, lo+1, ..., hi-1`:

- Kích thước đoạn là `hi-lo`.
- Đoạn rỗng khi `lo=hi`.
- Cây trái kết thúc tại `mid` nhưng không gồm `mid`.
- Cây phải bắt đầu tại `mid+1`.

Quy ước này giúp tránh lỗi lệch một đơn vị ở biên và không cần tính `hi+1`. Khi tính median trong C/C++, biểu thức `lo + (hi - lo) / 2` cũng tránh rủi ro tràn số có thể có ở `(lo + hi) / 2`.

## 4. Thuật toán dựng BST cân đối

Pseudocode:

```text
BUILD(A, lo, hi, parent):
    if lo == hi:
        return null

    mid = lo + (hi - lo) // 2
    node = new Node(A[mid])
    node.parent = parent

    node.left  = BUILD(A, lo, mid, node)
    node.right = BUILD(A, mid + 1, hi, node)

    return node

BUILD_BST(A):
    yêu cầu A tăng nghiêm ngặt
    return BUILD(A, 0, length(A), null)
```

Mỗi phần tử trở thành đúng một nút. Cây trái chỉ nhận khóa trước median; cây phải chỉ nhận khóa sau median.

### 4.1. Bất biến đúng đắn trong mỗi lời gọi

Với một lời gọi `BUILD(A, lo, hi, parent)`:

1. Đoạn `A[lo:hi]` đã tăng nghiêm ngặt.
2. Nếu đoạn không rỗng, gốc trả về có khóa `A[mid]`.
3. Tất cả khóa của cây trái nằm trong `[lo, mid)` nên nhỏ hơn khóa gốc.
4. Tất cả khóa của cây phải nằm trong `[mid+1, hi)` nên lớn hơn khóa gốc.
5. Mọi nút trong cây con trả về đều có quan hệ cha–con đúng; gốc cây con có `parent` bằng nút gọi đã truyền vào.
6. Mọi phần tử trong đoạn được dùng đúng một lần.

Từ đó, cây trả về thỏa bất biến BST nghiêm ngặt và chứa đúng tập khóa đầu vào.

## 5. Ví dụ Python: dựng cây từ list đã sắp xếp

Ta dùng nút có `parent`, `left`, `right`. Trường `parent` không bắt buộc cho tìm kiếm BST, nhưng hữu ích khi cần đi ngược từ nút lên gốc hoặc cập nhật một nút đã tìm thấy.

```python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class BSTNode:
    key: int
    left: BSTNode | None = None
    right: BSTNode | None = None
    parent: BSTNode | None = None


def build_balanced_bst(keys: list[int]) -> BSTNode | None:
    """Dựng BST cân đối từ dãy khóa tăng nghiêm ngặt."""
    for i in range(1, len(keys)):
        if keys[i - 1] >= keys[i]:
            raise ValueError("keys must be strictly increasing")

    def build(lo: int, hi: int, parent: BSTNode | None) -> BSTNode | None:
        if lo >= hi:
            return None

        mid = lo + (hi - lo) // 2
        node = BSTNode(key=keys[mid], parent=parent)

        node.left = build(lo, mid, node)
        node.right = build(mid + 1, hi, node)
        return node

    return build(0, len(keys), None)


def inorder(root: BSTNode | None) -> list[int]:
    result: list[int] = []
    stack: list[BSTNode] = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result


keys = [1, 3, 6, 8, 10, 12, 14]
root = build_balanced_bst(keys)

assert root is not None
assert root.key == 8
assert inorder(root) == keys
assert root.parent is None
assert root.left is not None and root.left.parent is root
assert root.right is not None and root.right.parent is root
```

Hàm kiểm tra tăng nghiêm ngặt mất `O(n)` thời gian và `O(1)` bộ nhớ phụ. Phần dựng cây dùng chỉ số, **không tạo list con bằng slicing** ở mỗi lời gọi.

### 5.1. Vì sao tránh slicing ở mỗi bước?

Cách viết ngắn như:

```python
left = build(keys[:mid])
right = build(keys[mid + 1:])
```

tạo các list mới. Ở mỗi mức, nhiều phần tử bị sao chép sang các list con; tổng số phần tử được copy qua các mức có thể lên `O(n\log n)`. Dùng hai chỉ số `lo`, `hi` giữ nguyên dãy đầu vào và chỉ tạo một nút cho mỗi khóa, nên thời gian dựng là `O(n)`.

### 5.2. Đếm nút và chiều cao bằng duyệt lặp

Có thể xác nhận số nút và chiều cao mà không dùng đệ quy:

```python
def count_and_height(root: BSTNode | None) -> tuple[int, int]:
    if root is None:
        return 0, -1  # chiều cao tính theo cạnh

    count = 0
    height = -1
    stack = [(root, 0)]

    while stack:
        node, depth = stack.pop()
        count += 1
        height = max(height, depth)

        if node.left is not None:
            stack.append((node.left, depth + 1))
        if node.right is not None:
            stack.append((node.right, depth + 1))

    return count, height


assert count_and_height(root) == (7, 2)
```

Đoạn kiểm tra dùng stack các nút chờ. Vì BST là cây nhị phân, stack này có thể giữ tối đa một nhánh anh em cho mỗi mức nên bộ nhớ phụ là `O(h)`; với cây tổng quát có nhiều con, kiểu push toàn bộ con có thể lên `O(n)`. Nếu chỉ cần tính chiều cao của cây đã dựng cân đối, một phép đệ quy cũng chỉ sâu `O(log n)`; nếu kiểm tra cây bất kỳ có thể rất sâu, hãy chọn frame iterator hoặc duyệt lặp thích hợp.

## 6. Chứng minh cây cân đối và chiều cao logarit

Gọi `n` là số khóa trong một lời gọi không rỗng. Khi chọn median, số khóa ở hai nhánh là:

\[
n_L=\left\lfloor\frac{n-1}{2}\right\rfloor,\qquad
n_R=\left\lceil\frac{n-1}{2}\right\rceil.
\]

Do đó:

\[
|n_L-n_R|\le 1.
\]

Mỗi cây con có nhiều nhất khoảng một nửa số khóa của cây hiện tại. Sau mỗi mức, kích thước bài toán giảm theo cấp số nhân:

\[
n,\ \frac n2,\ \frac n4,\ \frac n8,\ldots
\]

Số lần chia cho đến khi đoạn có kích thước 0 hoặc 1 là `O(log n)`. Vì vậy chiều cao:

\[
h=O(\log n).
\]

Với cách chọn median như trên, chiều cao theo số cạnh đạt mức tối thiểu có thể có cho số nút:

\[
h\le \left\lceil\log_2(n+1)\right\rceil-1
\quad (n\ge 1).
\]

Cận này nói về **chiều cao của cây vừa dựng**. Nó không tự đảm bảo chiều cao sẽ còn logarit sau một chuỗi cập nhật tùy ý.

### 6.1. Số nút tối đa theo chiều cao

Một cây nhị phân có chiều cao `h` (đếm cạnh) có tối đa:

\[
1+2+4+\cdots+2^h=2^{h+1}-1
\]

nút. Cây cân đối gần lấp đầy các mức nên cần chiều cao logarithm để chứa `n` nút.

### 6.2. Cây cân đối không có nghĩa mọi mức đều đầy

Với `n=6`, cây có thể có dạng:

```text
             6
           /   \
          3     10
         / \    /
        1   4  8
```

Một số vị trí ở mức cuối trống. Điều cần thiết là kích thước hai cây con gần bằng nhau tại mỗi lần chia, không phải mọi nút lá đều ở cùng một mức trong mọi cây có số nút bất kỳ.

## 7. Phân tích độ phức tạp

Mỗi lời gọi xử lý một nút gốc và chia hai đoạn con. Có đúng `n` lời gọi tạo nút và mỗi khóa được đọc một lần.

| Thành phần | Độ phức tạp |
|---|---|
| Kiểm tra dãy tăng nghiêm ngặt | `O(n)` thời gian, `O(1)` phụ |
| Tạo các nút | `O(n)` thời gian |
| Gắn hai liên kết con và parent | `O(1)` mỗi nút |
| Tổng thời gian dựng | `O(n)` |
| Số nút đầu ra | `O(n)` bộ nhớ |
| Call stack của bản đệ quy | `O(log n)` |
| Bộ nhớ phụ ngoài cây và đầu vào | `O(log n)` cho call stack |

Có thể viết recurrence:

\[
T(n)=T(n_L)+T(n_R)+O(1)=O(n).
\]

Tổng các công việc ở mỗi nút là hằng số, và có đúng `n` nút.

**Đừng nhầm** `O(n)` bộ nhớ của cây kết quả với `O(log n)` bộ nhớ phụ. Cây phải chứa `n` nút; stack đệ quy chỉ chứa các lời gọi đang hoạt động trên một đường từ gốc tới lá.

## 8. Dựng BST từ danh sách liên kết đã sắp xếp

Nếu đầu vào là **mảng/list hỗ trợ truy cập theo chỉ số**, lấy median có thể thực hiện trong `O(1)` mỗi lời gọi. Với danh sách liên kết đơn, không thể nhảy thẳng tới nút giữa; nếu mỗi lời gọi quét từ đầu đoạn để tìm median, tổng chi phí có thể tăng lên `O(n\log n)`.

Có cách dựng trong `O(n)` bằng cách mô phỏng inorder:

1. Biết trước số nút `n`.
2. Dựng cây trái với khoảng `n//2` nút.
3. Dùng con trỏ `cursor` làm gốc hiện tại, rồi tiến `cursor` sang nút kế tiếp.
4. Dựng cây phải với số nút còn lại.

```text
BUILD_FROM_LIST(size):
    if size == 0:
        return null

    left_size = size // 2
    left = BUILD_FROM_LIST(left_size)

    root = new Node(cursor.key)
    cursor = cursor.next

    root.left = left
    root.right = BUILD_FROM_LIST(size - left_size - 1)
    return root
```

Dù không tìm median bằng cách nhảy tới giữa, thứ tự inorder của cây được dựng sẽ trùng thứ tự danh sách. Stack đệ quy chỉ sâu `O(log n)` vì kích thước được chia đôi.

### 8.1. Ví dụ Python cho danh sách liên kết

```python
@dataclass(slots=True)
class ListNode:
    key: int
    next: ListNode | None = None


def build_bst_from_sorted_linked_list(
    head: ListNode | None,
    size: int,
) -> BSTNode | None:
    if size < 0:
        raise ValueError("size must be non-negative")

    cursor = head

    def build(count: int, parent: BSTNode | None) -> BSTNode | None:
        nonlocal cursor
        if count == 0:
            return None

        left_count = count // 2
        left = build(left_count, None)

        if cursor is None:
            raise ValueError("list has fewer nodes than size")

        node = BSTNode(key=cursor.key, parent=parent)
        cursor = cursor.next

        node.left = left
        if left is not None:
            left.parent = node

        node.right = build(count - left_count - 1, node)
        return node

    root = build(size, None)

    if cursor is not None:
        raise ValueError("list has more nodes than size")

    return root


linked = ListNode(1, ListNode(3, ListNode(6, ListNode(8,
         ListNode(10, ListNode(12, ListNode(14)))))))

linked_bst = build_bst_from_sorted_linked_list(linked, 7)
assert inorder(linked_bst) == [1, 3, 6, 8, 10, 12, 14]
```

Hàm giả định danh sách hữu hạn, không có chu trình, đã được sắp xếp tăng nghiêm ngặt và `size` đúng bằng số nút. Kiểm tra `size` giúp phát hiện số lượng khai báo không khớp; nếu đầu vào không tin cậy, cần xác minh thứ tự và chu trình riêng. Cây kết quả có các nút mới; danh sách nguồn không bị thay đổi.

## 9. Ví dụ C++: dựng BST bằng unique_ptr

Với C++, `std::unique_ptr` thể hiện quyền sở hữu duy nhất của nút cha đối với các cây con. Con trỏ `parent` là liên kết ngược **không sở hữu**.

```cpp
#include <cstddef>
#include <memory>
#include <stdexcept>
#include <vector>

struct Node {
    int key;
    Node* parent = nullptr;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int value) : key(value) {}
};

std::unique_ptr<Node> build_range(
    const std::vector<int>& keys,
    std::size_t lo,
    std::size_t hi,
    Node* parent
) {
    if (lo >= hi) {
        return nullptr;
    }

    const std::size_t mid = lo + (hi - lo) / 2;
    auto root = std::make_unique<Node>(keys[mid]);
    root->parent = parent;

    Node* root_ptr = root.get();
    root->left = build_range(keys, lo, mid, root_ptr);
    root->right = build_range(keys, mid + 1, hi, root_ptr);

    return root;
}

std::unique_ptr<Node> build_balanced_bst(
    const std::vector<int>& keys
) {
    for (std::size_t i = 1; i < keys.size(); ++i) {
        if (keys[i - 1] >= keys[i]) {
            throw std::invalid_argument(
                "keys must be strictly increasing"
            );
        }
    }

    return build_range(keys, 0, keys.size(), nullptr);
}
```

Kiểm tra nhỏ:

```cpp
#include <cassert>

int main() {
    const std::vector<int> keys{1, 3, 6, 8, 10, 12, 14};
    auto root = build_balanced_bst(keys);

    assert(root);
    assert(root->key == 8);
    assert(root->parent == nullptr);
    assert(root->left && root->left->key == 3);
    assert(root->right && root->right->key == 12);
    assert(root->left->parent == root.get());
}
```

Trong C++, cần lưu ý:

- `root_ptr` chỉ là con trỏ quan sát tạm tới đối tượng do `root` sở hữu; khi di chuyển `unique_ptr` vào một thành viên cha, địa chỉ đối tượng con không đổi.
- Khi cây bị hủy, `unique_ptr` hủy cây con theo cấu trúc sở hữu. Cây được dựng cân đối có độ sâu hủy `O(log n)`, nhưng nếu cây sau này bị biến đổi thành chuỗi rất sâu thì cần xem lại chiến lược hủy.
- Nếu muốn giữ iterator/tham chiếu tới nút qua thao tác tái cấu trúc, cần hiểu chính xác API và vòng đời đối tượng; không dùng con trỏ tới nút đã bị xóa.

## 10. Kiểm tra BST sau khi dựng

Duyệt inorder xác nhận dãy khóa tăng nghiêm ngặt:

```python
def is_strict_bst(root: BSTNode | None) -> bool:
    stack: list[BSTNode] = []
    current = root
    previous: int | None = None
    has_previous = False

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()

        if has_previous and not previous < current.key:
            return False

        previous = current.key
        has_previous = True
        current = current.right

    return True


assert is_strict_bst(root)
```

Một cách xác minh tổng quát hơn là duyệt với giới hạn:

```python
def validate_bst_bounds(root: BSTNode | None) -> bool:
    if root is None:
        return True

    stack = [(root, None, None, None)]
    seen: set[int] = set()

    while stack:
        node, lower, upper, expected_parent = stack.pop()

        if id(node) in seen:
            return False
        seen.add(id(node))

        if node.parent is not expected_parent:
            return False
        if lower is not None and not lower < node.key:
            return False
        if upper is not None and not node.key < upper:
            return False

        if node.left is not None:
            stack.append((node.left, lower, node.key, node))
        if node.right is not None:
            stack.append((node.right, node.key, upper, node))

    return True


assert validate_bst_bounds(root)
```

Hàm thứ hai kiểm tra **cả bất biến BST toàn cục**, liên kết `parent` và việc một nút không xuất hiện lặp trong cây. Nếu khóa có thể là `None`, cần dùng sentinel riêng thay cho `None` làm giới hạn; ví dụ này dùng khóa số nguyên.

### 10.1. Kiểm tra cân bằng chiều cao

BST đúng thứ tự chưa chắc cân đối. Có thể kiểm tra chênh lệch chiều cao hai cây con ở mọi nút bằng một lượt postorder:

```python
def is_height_balanced(root: BSTNode | None) -> bool:
    if root is None:
        return True

    heights: dict[int, int] = {}
    stack = [(root, False)]

    while stack:
        node, expanded = stack.pop()

        if not expanded:
            stack.append((node, True))
            if node.right is not None:
                stack.append((node.right, False))
            if node.left is not None:
                stack.append((node.left, False))
        else:
            left_h = heights.get(id(node.left), -1)
            right_h = heights.get(id(node.right), -1)

            if abs(left_h - right_h) > 1:
                return False

            heights[id(node)] = 1 + max(left_h, right_h)

    return True


assert is_height_balanced(root)
```

Đây là điều kiện cân bằng kiểu AVL: chênh lệch chiều cao hai cây con tại **mọi nút** không vượt quá 1. Cây dựng từ median thỏa điều kiện này. Bảng `heights` dùng `O(n)` bộ nhớ phụ; có thể tối ưu nếu dùng frame mang kết quả chiều cao và không lưu toàn bộ từ điển.

## 11. Sau khi dựng: BST không tự cân bằng khi cập nhật

Một BST dựng từ median có chiều cao `O(log n)` **tại thời điểm xây dựng**. Nếu sau đó chèn khóa mới mà không có phép xoay/cân bằng, chiều cao có thể tăng.

Ví dụ, bắt đầu từ:

```text
      4
     / \
    2   6
   / \ / \
  1  3 5  7
```

Chèn lần lượt `8,9,10,11` theo quy tắc BST không cân bằng:

```text
      4
     / \
    2   6
   / \ / \
  1  3 5  7
             \
              8
               \
                9
                 \
                  10
                   \
                    11
```

Các nút mới tạo thành một nhánh phải dài. Tìm kiếm khóa ở cuối nhánh lại có chi phí gần `O(n)`.

### 11.1. Ba lựa chọn khi có cập nhật

- **Dựng lại định kỳ:** lấy inorder, tạo dãy đã sắp xếp và dựng lại median. Chi phí một lần `O(n)`; phù hợp khi cập nhật theo đợt và chấp nhận thời gian rebuild.
- **BST tự cân bằng:** AVL hoặc Red–Black Tree dùng phép xoay và quy tắc cân bằng để giữ chiều cao `O(log n)` sau insert/delete.
- **Chấp nhận cây không cân bằng:** chỉ hợp lý nếu dữ liệu và thứ tự cập nhật được kiểm soát, hoặc số nút nhỏ.

Dựng cân đối một lần **không biến BST thành AVL hay Red–Black Tree**. Các cấu trúc tự cân bằng cần duy trì bất biến riêng sau mỗi thao tác.

### 11.2. So sánh thao tác trên cây cân đối và cây lệch

| Thao tác | BST cân đối ban đầu | BST lệch dạng chuỗi |
|---|---:|---:|
| Tìm kiếm | `O(log n)` | `O(n)` |
| Chèn khóa mới | `O(log n)` nếu cây chưa lệch | `O(n)` |
| Xóa khóa | `O(log n)` nếu cây chưa lệch | `O(n)` |
| Duyệt inorder | `O(n)` | `O(n)` |
| Bộ nhớ stack tìm/duyệt đệ quy | `O(log n)` | `O(n)` |

Với BST tự cân bằng, tìm/chèn/xóa có cận `O(log n)` theo số nút trong các điều kiện chuẩn của cấu trúc. Đừng áp cột “cân đối ban đầu” cho mọi trạng thái sau cập nhật.

## 12. Những trường hợp biên và lỗi thường gặp

| Trường hợp/lỗi | Cách xử lý |
|---|---|
| Dãy rỗng | Trả cây rỗng (`None`/`nullptr`) |
| Một khóa | Tạo một nút gốc, không có con |
| Dãy giảm dần hoặc chưa sắp xếp | Từ chối hoặc sắp xếp trước; không dựng trực tiếp |
| Dãy có khóa trùng | Chọn chính sách map/multiset/khóa ghép rõ ràng |
| Chọn sai `mid`/ranh giới | Dùng đoạn nửa mở `[lo, hi)` và hai đoạn `[lo, mid)`, `[mid+1, hi)` |
| Dùng slicing trong mỗi lần gọi | Có thể tăng thời gian copy lên `O(n log n)`; dùng chỉ số |
| Quên `parent` | Đường đi ngược hoặc thao tác cần parent không đúng |
| Gán `parent` sang nút nguồn | Liên kết sai khi dựng bản sao/cây mới |
| Nhầm “cân đối” với “tự cân bằng” | Cập nhật sau đó vẫn có thể làm cây lệch |
| Chỉ kiểm tra con trực tiếp | Có thể bỏ sót khóa vi phạm ở sâu trong cây con |
| Tính `mid=(lo+hi)//2` trong kiểu số có thể tràn | Dùng `lo+(hi-lo)//2` |
| Dùng BST khi cần thứ tự cập nhật động mà không có cân bằng | Cân nhắc AVL/Red–Black Tree hoặc cấu trúc khác |

### 12.1. Kiểm tra đầu vào là một phần của hợp đồng

Nếu dãy đầu vào đến từ file hoặc người dùng, đừng dựa vào lời hứa “đã sắp xếp” nếu chương trình không có ranh giới tin cậy rõ. Có thể:

- Xác minh một lượt `O(n)` trước khi dựng.
- Dùng kiểu dữ liệu hoặc API chỉ phát ra dãy đã sắp xếp.
- Ghi rõ hàm dựng yêu cầu khóa tăng nghiêm ngặt và để caller chịu trách nhiệm tiền điều kiện.

Cũng cần xác định phép so sánh có **tính nhất quán** và tạo thứ tự toàn phần trên miền khóa. Với số thực có NaN, chẳng hạn, so sánh thông thường không thỏa tính chất thứ tự mong đợi; cần chính sách riêng.

## 13. Khi nào nên dựng từ dãy đã sắp xếp?

**Phù hợp:**

- Dữ liệu ban đầu đã được sắp xếp và cần tạo chỉ mục tìm kiếm.
- Có một lô khóa tĩnh hoặc thay đổi theo đợt.
- Muốn có BST chiều cao nhỏ ngay sau khi dựng.
- Cần giữ thứ tự khóa và duyệt inorder tăng dần.

**Cần cân nhắc cấu trúc khác:**

- Dữ liệu chèn/xóa liên tục và cần bảo đảm chiều cao sau mọi cập nhật: AVL/Red–Black Tree.
- Chỉ cần tìm theo khóa, không cần thứ tự: hash map có thể phù hợp.
- Dữ liệu gần như bất biến, cần tìm kiếm theo khoảng trên mảng: binary search trên mảng đã sắp xếp có thể đơn giản và locality tốt hơn.
- Cần lấy phần tử ưu tiên lớn nhất/nhỏ nhất: heap phù hợp với thao tác ưu tiên, không thay thế BST cho mọi truy vấn theo khóa.
- Cần truy vấn theo khoảng trên dữ liệu ngoài bộ nhớ: B-tree/B+ tree thường đáng cân nhắc.

Dựng BST từ dãy đã sắp xếp là một kỹ thuật xây chỉ mục, không phải lý do để mọi ứng dụng thay mảng hoặc hash map bằng BST.

## 14. Bài tập tự luyện và gợi ý

**Bài 1 — Chọn gốc.** Dãy tăng nghiêm ngặt `[2, 4, 7, 9, 12, 15, 18]`. Chọn median làm gốc và vẽ hai mức tiếp theo.

*Gợi ý:* Gốc 9; trái từ `[2,4,7]` có gốc 4; phải từ `[12,15,18]` có gốc 15.

**Bài 2 — Đoạn nửa mở.** Với `lo=3`, `hi=8`, tính `mid` theo `lo+(hi-lo)//2`. Những chỉ số thuộc cây trái, gốc và cây phải là gì?

*Gợi ý:* `mid=5`; trái `[3,5)` gồm 3,4; gốc 5; phải `[6,8)` gồm 6,7.

**Bài 3 — Chứng minh BST.** Vì sao mọi khóa ở nửa trái của một dãy tăng nghiêm ngặt đều nhỏ hơn median, và mọi khóa ở nửa phải đều lớn hơn median?

*Gợi ý:* Thứ tự tăng nghiêm ngặt bảo đảm mọi chỉ số nhỏ hơn `mid` có khóa nhỏ hơn `A[mid]`, và mọi chỉ số lớn hơn `mid` có khóa lớn hơn `A[mid]`.

**Bài 4 — Độ cao.** Với `n=1.023` khóa, chiều cao theo số cạnh của cây dựng cân đối không vượt quá bao nhiêu theo cận `ceil(log2(n+1))-1`?

*Gợi ý:* `ceil(log2(1024))-1=10-1=9` cạnh.

**Bài 5 — Thời gian.** Vì sao dựng từ mảng đã sắp xếp mất `O(n)` thay vì `O(n log n)` dù có hai lời gọi đệ quy ở mỗi nút?

*Gợi ý:* Mỗi khóa trở thành gốc đúng một lần; tổng số lời gọi tạo nút là n, mỗi nút làm `O(1)` việc ngoài hai lời gọi con.

**Bài 6 — Slicing.** Nếu mỗi lời gọi tạo `keys[:mid]` và `keys[mid + 1:]`, tại sao có thể tăng chi phí lên `O(n log n)`?

*Gợi ý:* Các phần tử được sao chép lại qua mỗi tầng chia; tổng số phần tử copy trên một tầng có thể `O(n)`, có `O(log n)` tầng.

**Bài 7 — Khóa trùng.** Một dãy gồm 100 khóa đều bằng 5. Vì sao không thể tạo BST nghiêm ngặt cân đối bằng cách đặt một số khóa 5 ở bên trái và số còn lại ở bên phải?

*Gợi ý:* BST nghiêm ngặt yêu cầu mọi khóa trái < 5 và mọi khóa phải > 5; khóa bằng nhau vi phạm. Gộp count hoặc dùng khóa ghép.

**Bài 8 — BST không tự cân bằng.** Sau khi dựng cây cân đối từ `[1,2,3,4,5,6,7]`, chèn lần lượt `[8,9,10,11]` mà không xoay. Điều gì xảy ra với nhánh phải?

*Gợi ý:* Các khóa lớn hơn liên tiếp đi xuống phải, tạo nhánh dài và có thể làm chiều cao tăng tuyến tính theo số lần chèn.

**Bài 9 — Inorder.** Viết thứ tự inorder của BST có gốc 8, trái 3 (con 1 và 6), phải 12 (con 10 và 14).

*Gợi ý:* `[1,3,6,8,10,12,14]`.

**Bài 10 — Linked list.** Vì sao tìm median bằng cách quét danh sách liên kết ở mỗi lời gọi đệ quy có thể tốn `O(n log n)`? Ý tưởng cursor inorder giảm còn `O(n)` thế nào?

*Gợi ý:* Mỗi tầng có thể quét tổng cộng O(n) nút; cursor chỉ đi tiến qua từng nút đúng một lần theo thứ tự inorder.

**Bài 11 — Parent pointer.** Khi dựng cây trái của một nút `u`, parent của gốc cây trái phải là ai? Có cần đặt parent cho mọi hậu duệ lần nữa không?

*Gợi ý:* Gốc cây trái trỏ parent về u; các hậu duệ đã được gán parent trong các lời gọi con của chính chúng.

**Bài 12 — Kiểm tra BST.** Vì sao chỉ so sánh `node.left.key < node.key` và `node.right.key > node.key` chưa đủ?

*Gợi ý:* Một hậu duệ sâu trong cây trái có thể lớn hơn gốc tổ tiên; cần truyền lower/upper bounds.

**Bài 13 — Đổi quy tắc median.** Với đoạn có số phần tử chẵn, chọn lower median thay upper median có còn cho chiều cao `O(log n)` không?

*Gợi ý:* Có; hai nhánh vẫn chênh lệch tối đa một phần tử.

**Bài 14 — Chọn cấu trúc.** Dữ liệu đã sắp xếp, chủ yếu đọc theo khoảng và ít cập nhật. Khi nào mảng đã sắp xếp có thể tốt hơn BST?

*Gợi ý:* Binary search `O(log n)`, dữ liệu liên tiếp có locality tốt và không cần cấp phát nút; BST hữu ích hơn khi cần cập nhật theo khóa với cấu trúc thứ tự phù hợp.

**Bài 15 — Cập nhật động.** Ứng dụng cần hàng triệu insert/delete và muốn cận `O(log n)` cho mỗi thao tác. Dựng BST cân đối một lần có đủ không?

*Gợi ý:* Không. Cần cây tự cân bằng như AVL/Red–Black Tree hoặc cơ chế rebuild có hợp đồng phù hợp.

---

**Điểm cần nắm:** Với dãy khóa **tăng nghiêm ngặt**, chọn median làm gốc và lặp lại trên hai nửa tạo BST thỏa thứ tự trái–gốc–phải, có hai cây con chênh lệch kích thước tối đa một nút. Mỗi khóa được dùng đúng một lần nên dựng cây mất **`O(n)` thời gian**, cây kết quả có chiều cao **`O(log n)`** và bản đệ quy dùng **`O(log n)` call stack**. Dùng đoạn nửa mở và chỉ số để tránh slicing; nếu đầu vào là linked list, dùng cursor inorder để vẫn đạt `O(n)`. Xử lý khóa trùng theo hợp đồng rõ ràng, và nhớ rằng BST chỉ cân đối tại lúc dựng — muốn giữ cận logarithm sau cập nhật cần AVL, Red–Black Tree hoặc chiến lược cân bằng/rebuild riêng.
