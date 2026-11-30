# Tìm kiếm khóa trong một nút và chọn nhánh con

Trong **cây tìm kiếm nhiều nhánh** (*multiway search tree*), một nút có thể lưu nhiều khóa đã được sắp xếp và có nhiều con. Khi tìm một khóa, thuật toán trước hết xác định khóa có nằm ngay trong nút hiện tại hay không; nếu không, nó chọn **đúng một nhánh con** dựa trên khoảng giá trị mà nhánh đó phụ trách. Đây là điểm khác biệt quan trọng so với BST: một nút nhiều nhánh có thể cần so sánh khóa với nhiều khóa phân cách trước khi đi xuống.

Bài thuộc chương **Cây nhiều nhánh** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng bất biến thứ tự trong nút, hiểu cách chia miền khóa thành các khoảng, dùng **lower bound** và **upper bound** để tìm vị trí trong danh sách khóa, rồi áp dụng cho **B-tree** và **B+ tree**. Bài cũng phân tích khóa trùng, truy vấn khoảng, chi phí CPU/I/O, và các lỗi thường gặp khi chọn nhánh sai.

## 1. Từ nút nhị phân đến nút nhiều nhánh

Trong BST, một nút thường giữ một khóa và tối đa hai con:

~~~text
       30
      /  \
    <30  >30
~~~

Trong cây tìm kiếm nhiều nhánh, một nút có thể chứa nhiều khóa:

~~~text
              [20 | 40 | 70]
             /     |     |     \
            C0    C1    C2     C3

C0: khóa < 20
C1: 20 < khóa < 40
C2: 40 < khóa < 70
C3: khóa > 70
~~~

Với nút có k khóa phân biệt được sắp tăng dần, ta thường có **k + 1 nhánh con**. Các khóa trong nút đóng vai trò **khóa phân cách** (*separator keys*), chia miền giá trị thành các khoảng không giao nhau.

Trong một B-tree chuẩn, khóa có thể được lưu ở cả **nút trong** và **nút lá**. Nếu tìm thấy khóa trong một nút trong, phép tìm kiếm thành công ngay. Trong B+ tree, nút trong thường chỉ chứa separator để định tuyến; bản ghi dữ liệu nằm ở lá, nên dù gặp khóa bằng separator vẫn phải đi xuống lá theo quy ước của cấu trúc.

## 2. Bất biến thứ tự của một nút nhiều nhánh

Giả sử nút x chứa k khóa:

\[
a_0 < a_1 < \dots < a_{k-1}.
\]

Nút có k + 1 con:

\[
C_0,C_1,\dots,C_k.
\]

Với quy ước **khóa phân biệt, không có giá trị trùng**, các miền khóa là:

| Nhánh | Khoảng khóa được phép |
| --- | --- |
| C0 | key < a0 |
| C1 | a0 < key < a1 |
| C2 | a1 < key < a2 |
| ... | ... |
| Ck-1 | a(k-2) < key < a(k-1) |
| Ck | key > a(k-1) |

Nếu nút là nút lá, nó không có con và các khóa trong nó vẫn được sắp thứ tự.

**Bất biến toàn cây:** mọi khóa trong một cây con phải nằm trong khoảng được xác định bởi tất cả separator trên đường từ gốc tới nút đó. Chỉ kiểm tra các khóa trong cùng một nút là chưa đủ; một khóa có thể được đặt sai khoảng so với separator ở tổ tiên.

## 3. Ví dụ chọn nhánh bằng các khoảng khóa

Xét nút:

~~~text
                 [20 | 40 | 70]
                /     |     |     \
              C0     C1    C2      C3
~~~

Ta có thể tìm khóa như sau:

| Khóa cần tìm | So sánh | Hành động |
| --- | --- | --- |
| 12 | 12 < 20 | Đi C0 |
| 20 | Bằng separator đầu tiên | Tìm thấy trong nút nếu là B-tree |
| 31 | 20 < 31 < 40 | Đi C1 |
| 40 | Bằng separator thứ hai | Tìm thấy trong nút nếu là B-tree |
| 55 | 40 < 55 < 70 | Đi C2 |
| 70 | Bằng separator cuối | Tìm thấy trong nút nếu là B-tree |
| 95 | 95 > 70 | Đi C3 |

Một phép tìm kiếm trong nút phải phân biệt ba kết quả:

1. **Bằng một khóa đang lưu:** trả về vị trí khóa nếu cấu trúc lưu dữ liệu tại nút này.
2. **Nằm giữa hai khóa:** chọn con ở giữa tương ứng.
3. **Nhỏ hơn tất cả hoặc lớn hơn tất cả:** chọn con đầu hoặc con cuối.

Với nút B-tree, trường hợp 1 kết thúc phép tìm. Với nút trong B+ tree, separator không phải bản ghi dữ liệu; ta tiếp tục xuống con đã được quy ước cho khóa đó.

## 4. Vị trí chèn vào danh sách khóa: lower bound

Để chọn nhánh hiệu quả, ta cần tìm **vị trí đầu tiên có khóa lớn hơn hoặc bằng key**. Vị trí này được gọi là **lower bound**:

\[
lower\_bound(A,key)=\min\{i\mid A[i]\ge key\}.
\]

Nếu không có phần tử nào thỏa điều kiện, kết quả là **len(A)**.

Ví dụ:

~~~text
A = [20, 40, 70]

key = 12 -> lower_bound = 0
key = 20 -> lower_bound = 0
key = 31 -> lower_bound = 1
key = 40 -> lower_bound = 1
key = 55 -> lower_bound = 2
key = 95 -> lower_bound = 3
~~~

Với B-tree lưu khóa phân biệt:

- Nếu vị trí i nhỏ hơn k và A[i] == key, khóa nằm trong nút.
- Nếu không bằng, đi xuống **children[i]**.

Lý do là A[i] là separator đầu tiên không nhỏ hơn key. Khi không bằng, key nằm trong khoảng ngay trước separator A[i], chính là nhánh i.

## 5. Cài đặt lower bound bằng tìm kiếm nhị phân

Vì các khóa trong nút đã được sắp tăng, ta có thể dùng **binary search**:

~~~python
def lower_bound(keys, target):
    """Chỉ số đầu tiên i sao cho keys[i] >= target."""
    lo = 0
    hi = len(keys)

    while lo < hi:
        mid = (lo + hi) // 2
        if keys[mid] < target:
            lo = mid + 1
        else:
            hi = mid

    return lo


keys = [20, 40, 70]
assert lower_bound(keys, 12) == 0
assert lower_bound(keys, 20) == 0
assert lower_bound(keys, 31) == 1
assert lower_bound(keys, 40) == 1
assert lower_bound(keys, 55) == 2
assert lower_bound(keys, 95) == 3
~~~

**Bất biến của vòng lặp:**

- Mọi vị trí nhỏ hơn lo đều có khóa nhỏ hơn target.
- Mọi vị trí từ hi trở đi đều có khóa lớn hơn hoặc bằng target.
- Vị trí lower bound thật luôn nằm trong đoạn [lo, hi).

Mỗi bước giảm ít nhất một nửa độ dài đoạn đang xét, nên thời gian là **O(log(k + 1))** với k khóa trong nút; bộ nhớ phụ O(1).

## 6. Tìm tuyến tính hay tìm nhị phân trong một nút?

Một nút có ít khóa có thể dùng quét tuyến tính:

~~~python
def lower_bound_linear(keys, target):
    i = 0
    while i < len(keys) and keys[i] < target:
        i += 1
    return i
~~~

So sánh:

| Cách tìm | Thời gian trong nút | Đặc điểm |
| --- | --- | --- |
| Quét tuyến tính | O(k) | Đơn giản, truy cập tuần tự, có thể nhanh với nút rất nhỏ |
| Tìm nhị phân | O(log k) | Ít phép so sánh hơn khi nút có nhiều khóa |

Trong thực tế, B-tree thường đặt nhiều khóa trong một **trang lưu trữ**. Nút có thể đủ lớn để binary search giảm đáng kể số phép so sánh. Tuy nhiên, quét tuyến tính vẫn có thể hiệu quả khi số khóa nhỏ hoặc dữ liệu nằm liên tục trong cache. Việc chọn cách nào nên dựa trên kích thước node, chi phí comparator và phép đo thực tế.

**Không nhầm số phép so sánh với số lần đọc trang:** nếu toàn bộ khóa trong một node nằm trong một trang đã được đọc vào RAM, binary search giảm CPU so sánh nhưng không nhất thiết giảm số I/O đĩa cho node đó.

## 7. Thuật toán tìm trong B-tree

Trong B-tree, mỗi nút chứa các khóa đã sắp thứ tự và có thể chứa các bản ghi tương ứng. Nếu nút có k khóa thì nút trong có k + 1 con.

Thuật toán:

1. Bắt đầu tại root.
2. Tìm lower bound của key trong node.keys.
3. Nếu vị trí hợp lệ và khóa bằng key, trả về nút cùng vị trí.
4. Nếu node là lá, báo không tìm thấy.
5. Nếu node là nút trong, đi xuống children[i].
6. Lặp lại cho đến khi tìm thấy hoặc chạm lá.

~~~text
search_btree(node, key):
    while node != NIL:
        i = lower_bound(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return (node, i)

        if node is leaf:
            return NOT_FOUND

        node = node.children[i]

    return NOT_FOUND
~~~

**Vì sao chọn children[i]?** Lower bound trả về separator đầu tiên không nhỏ hơn key. Nếu key không bằng separator đó, key phải nằm trong khoảng phía trước separator, được quản lý bởi children[i]. Nếu i bằng số khóa, key lớn hơn mọi separator và đi xuống con cuối cùng.

## 8. Lần theo một phép tìm cụ thể trong B-tree

Giả sử root có các khóa [20, 40, 70], và các cây con được minh họa:

~~~text
                     [20 | 40 | 70]
                    /      |      |      \
             [5 | 12]  [25 | 31] [50 | 60] [80 | 95]
~~~

Tìm **31**:

1. Ở root, lower bound của 31 là chỉ số 1, vì 40 là khóa đầu tiên không nhỏ hơn 31.
2. 31 không bằng 40.
3. Đi children[1], tức nút [25 | 31].
4. Trong nút này, lower bound của 31 là 1.
5. Khóa tại vị trí 1 bằng 31, trả về thành công.

Tìm **55**:

1. Ở root, lower bound của 55 là 2, separator là 70.
2. 55 không bằng 70, đi children[2].
3. Nút [50 | 60] có lower bound là 1.
4. 55 không bằng 60 và đây là lá, trả về NOT_FOUND.

Tìm **72**:

1. Ở root, lower bound là 3, bằng số khóa.
2. Đi children[3], nút [80 | 95].
3. 72 nhỏ hơn 80 và nút là lá, không tìm thấy.

Ví dụ minh họa đường tìm, không phải một B-tree hoàn chỉnh theo mọi tham số bậc; trong B-tree thật, số khóa tối thiểu/tối đa của mỗi nút còn bị ràng buộc bởi bậc cây.

## 9. B-tree và bậc tối thiểu t

Một cách định nghĩa phổ biến của B-tree dùng **minimum degree t**, với t ≥ 2:

- Một nút có tối đa **2t − 1 khóa**.
- Một nút không phải root có ít nhất **t − 1 khóa**.
- Nút trong có k khóa thì có đúng **k + 1 con**.
- Nút trong không phải root có ít nhất **t con**.
- Root nếu không phải lá có ít nhất **2 con**.
- Tất cả lá nằm trên cùng một độ sâu.

Ví dụ t = 2:

| Thuộc tính | Giới hạn |
| --- | --- |
| Khóa tối thiểu của nút không phải root | 1 |
| Khóa tối đa mỗi nút | 3 |
| Con tối đa của nút trong | 4 |
| Con tối thiểu của nút trong không phải root | 2 |

Một nút có thể chứa nhiều khóa nên chiều cao của B-tree thấp hơn đáng kể so với BST có cùng số khóa. Tăng t làm tăng số khóa mỗi trang và giảm số tầng, nhưng mỗi node cần nhiều công việc tìm kiếm hơn.

## 10. Cài đặt cấu trúc nút và tìm kiếm B-tree bằng Python

Ta dùng một biểu diễn tối giản cho mục đích tìm kiếm. Nút lá có danh sách children rỗng; nút trong có k + 1 children cho k khóa.

~~~python
class BTreeNode:
    def __init__(self, keys=None, children=None):
        self.keys = [] if keys is None else list(keys)
        self.children = [] if children is None else list(children)

    @property
    def is_leaf(self):
        return len(self.children) == 0


def btree_search(root, key):
    node = root

    while node is not None:
        i = lower_bound(node.keys, key)

        if i < len(node.keys) and node.keys[i] == key:
            return node, i

        if node.is_leaf:
            return None

        if len(node.children) != len(node.keys) + 1:
            raise ValueError("Nút B-tree sai số lượng con")

        node = node.children[i]

    return None


tree = BTreeNode(
    [20, 40, 70],
    [
        BTreeNode([5, 12]),
        BTreeNode([25, 31]),
        BTreeNode([50, 60]),
        BTreeNode([80, 95]),
    ],
)

found = btree_search(tree, 31)
assert found is not None
assert found[0].keys[found[1]] == 31
assert btree_search(tree, 55) is None
assert btree_search(tree, 12)[0].keys == [5, 12]
~~~

Hàm trả về **(node, index)** thay vì chỉ True/False để bên gọi có thể lấy bản ghi hoặc cập nhật giá trị đi kèm. Nếu ứng dụng chỉ cần kiểm tra tồn tại, có thể trả boolean hoặc dùng một kiểu kết quả thống nhất cho cả thành công/thất bại.

**Mã trên tập trung vào phép tìm:** nó kiểm tra số con khi đi vào nút trong, nhưng chưa xác minh toàn bộ bất biến của B-tree như thứ tự toàn cây, độ sâu lá và giới hạn số khóa. Dữ liệu node cần được xây dựng hoặc kiểm tra theo hợp đồng B-tree riêng.

## 11. B+ tree: separator dùng để định tuyến, dữ liệu ở lá

B+ tree có cách lưu trữ khác B-tree:

- **Nút trong** chủ yếu lưu separator và con trỏ tới con.
- **Bản ghi dữ liệu** được lưu ở các nút lá.
- Các nút lá thường được liên kết với nhau theo thứ tự để hỗ trợ range scan.

Trong bài này ta dùng quy ước separator là **khóa nhỏ nhất của cây con bên phải**:

~~~text
              [20 | 40 | 70]
             /     |     |     \
            C0    C1    C2     C3

C0: key < 20
C1: 20 <= key < 40
C2: 40 <= key < 70
C3: key >= 70
~~~

Với quy ước này, nếu key bằng separator, phải đi vào **cây con bên phải** chứa separator đó. Vì vậy B+ tree dùng **upper bound** để chọn con:

\[
upper\_bound(S,key)=\min\{i\mid S[i]>key\}.
\]

Khác biệt cốt lõi:

| Cấu trúc | Khi key bằng một khóa ở nút trong |
| --- | --- |
| **B-tree** | Có thể trả về ngay vì khóa đó là khóa dữ liệu |
| **B+ tree** | Separator chỉ định tuyến; tiếp tục xuống lá theo quy tắc separator |

Các biến thể B+ tree có thể chọn quy ước separator khác; điều quan trọng là điều kiện khoảng và cách chọn con phải nhất quán với quy ước đó.

## 12. Upper bound và tìm kiếm trong B+ tree

Upper bound trả về vị trí đầu tiên có separator **lớn hơn nghiêm ngặt** key:

~~~python
def upper_bound(keys, target):
    """Chỉ số đầu tiên i sao cho keys[i] > target."""
    lo = 0
    hi = len(keys)

    while lo < hi:
        mid = (lo + hi) // 2
        if target < keys[mid]:
            hi = mid
        else:
            lo = mid + 1

    return lo


separators = [20, 40, 70]
assert upper_bound(separators, 12) == 0
assert upper_bound(separators, 20) == 1
assert upper_bound(separators, 31) == 1
assert upper_bound(separators, 40) == 2
assert upper_bound(separators, 70) == 3
assert upper_bound(separators, 95) == 3
~~~

Tìm trong B+ tree theo quy ước separator là **min của con phải**:

~~~python
def bplus_find_leaf(root, key):
    node = root

    while node is not None and not node.is_leaf:
        i = upper_bound(node.keys, key)
        if len(node.children) != len(node.keys) + 1:
            raise ValueError("Nút trong B+ tree sai số lượng con")
        node = node.children[i]

    return node


def bplus_search(root, key):
    leaf = bplus_find_leaf(root, key)
    if leaf is None:
        return None

    i = lower_bound(leaf.keys, key)
    if i < len(leaf.keys) and leaf.keys[i] == key:
        return leaf, i
    return None
~~~

**Vì sao dùng upper bound ở nút trong nhưng lower bound ở lá?** Ở nút trong, equality phải đi sang con phải theo quy ước separator. Ở lá, ta cần tìm vị trí đầu tiên có khóa bằng hoặc lớn hơn để kiểm tra bản ghi có thực sự tồn tại hay không.

## 13. Minh họa equality trong B+ tree

Giả sử:

~~~text
                [20 | 40 | 70]
               /     |     |     \
          L0       L1      L2      L3
        [5,12]  [20,31] [40,60] [70,95]
~~~

Với quy ước min-right:

- Tìm 20: upper bound của separator [20,40,70] là 1, đi L1; ở lá lower bound tìm thấy 20.
- Tìm 40: upper bound là 2, đi L2; ở lá tìm thấy 40.
- Tìm 70: upper bound là 3, đi L3; ở lá tìm thấy 70.
- Tìm 35: upper bound là 1, đi L1; lower bound tại lá trả vị trí cuối, không có khóa 35.

**Không trả về thành công chỉ vì thấy 20 ở nút trong.** Separator có thể được sao chép từ lá để định tuyến; bản ghi cần tìm vẫn phải được xác nhận ở lá.

## 14. Khóa trùng và quy tắc separator

Khóa trùng cần được xử lý rõ vì nó ảnh hưởng trực tiếp đến việc chọn nhánh.

Một số chính sách thường gặp:

1. **Khóa duy nhất:** mỗi key chỉ có một record; insert trùng cập nhật record hoặc báo lỗi.
2. **Đếm số lần xuất hiện:** lưu một key cùng count hoặc danh sách record trong một entry.
3. **Nhiều record cùng key:** dùng khóa tổng hợp (key, record_id) để tạo thứ tự toàn phần, hoặc giữ các record trùng trong một nhóm.

Với B+ tree dùng separator là min của con phải và phép chọn con bằng upper bound, điều kiện khoảng là **con trái < separator, con phải >= separator**. Nếu cùng một key trùng xuất hiện ở cả hai phía của separator, bất biến khoảng này bị phá.

Vì vậy nếu một key có nhiều record và có thể trải qua nhiều lá:

- Dùng **khóa tổng hợp** như (key, unique_id) để phân biệt thứ tự từng record.
- Hoặc bảo đảm toàn bộ nhóm record có cùng key được giữ trong một leaf entry/bucket.
- Khi tìm theo key gốc, dùng lower/upper bound trên phần key và quét mọi record có cùng key theo thiết kế.

**Không tùy tiện đổi upper bound thành lower bound** chỉ để tìm thấy một bản sao. Điều đó có thể đưa truy vấn tới nhánh không đúng theo bất biến separator của cây.

## 15. Truy vấn khoảng trên B+ tree

Liên kết giữa các lá là lợi thế lớn của B+ tree cho truy vấn khoảng.

Ví dụ cần lấy mọi khóa trong [25, 65]:

1. Dùng separator ở các nút trong để tìm lá có thể chứa khóa đầu tiên ≥ 25.
2. Tại lá, dùng lower bound để tìm vị trí đầu tiên ≥ 25.
3. Đọc các khóa từ vị trí đó.
4. Khi hết lá, đi theo con trỏ next sang lá kế tiếp.
5. Dừng khi gặp khóa > 65.

~~~text
Root / internal separators
          |
          v
      Leaf L1: [20, 31]
                   └──── next ────► Leaf L2: [40, 60]
                                         └──── next ────► Leaf L3: [70, 95]

Range [25, 65]:
    bỏ 20
    lấy 31, 40, 60
    gặp 70 > 65 thì dừng
~~~

Nếu cây có chiều cao h, truy cập lá đầu tiên tốn O(h) lần đi qua nút; sau đó đọc q khóa phù hợp tốn O(q) theo số bản ghi xuất ra, cộng chi phí chuyển trang/lá. Tổng thời gian thường được mô tả **O(h + q)** khi các lá được liên kết và dữ liệu mỗi trang được đọc tuần tự.

## 16. Chi phí tìm kiếm và ảnh hưởng của fan-out

Đặt:

- **n:** số khóa hoặc bản ghi.
- **f:** fan-out, số con tối đa của một nút.
- **k:** số khóa trong một nút cụ thể, thường k ≤ f − 1.
- **h:** chiều cao tính theo số nút trên đường gốc tới lá.

Với B-tree/B+ tree cân bằng, mọi lá cùng độ sâu và fan-out tương đối lớn nên:

\[
h=O(\log_f n).
\]

Nếu dùng binary search trong node:

- Mỗi tầng cần O(log f) phép so sánh CPU.
- Đi qua O(log_f n) tầng.
- Tổng phép so sánh xấp xỉ O(log f · log_f n) = O(log n).

Nếu quét tuyến tính mỗi node:

- Mỗi tầng có thể cần O(f) so sánh.
- Tổng là O(f log_f n) theo mô hình so sánh đơn giản.

Trong cơ sở dữ liệu, mục tiêu quan trọng còn là **số lần đọc trang**. Một phép tìm chính xác thường đọc hoặc truy cập khoảng O(log_f n) node/page nếu root được cache và mỗi node tương ứng một trang. Tăng fan-out giúp giảm số tầng và I/O, nhưng làm node lớn hơn, có nhiều separator hơn và tăng công tìm trong node.

## 17. Bất biến cần kiểm tra trước khi tin kết quả tìm kiếm

Một node nhiều nhánh hợp lệ cần:

1. **Khóa được sắp thứ tự:** keys[i] < keys[i+1] nếu dùng khóa phân biệt.
2. **Đúng số con:** node trong có len(children) = len(keys) + 1.
3. **Nút lá không có con:** theo biểu diễn dùng trong bài.
4. **Miền khóa của con đúng:** mọi khóa trong children[i] thuộc khoảng do các separator xác định.
5. **Độ sâu lá nhất quán:** với B-tree/B+ tree cân bằng, tất cả lá cùng độ sâu.
6. **Giới hạn số khóa:** không vượt max keys và (trừ root) không thấp hơn min keys theo bậc đã chọn.
7. **Không có chu trình/chia sẻ nút ngoài ý muốn:** mỗi node thuộc đúng vị trí trong cây, trừ cấu trúc liên kết lá riêng của B+ tree.

Một ví dụ sai:

~~~text
Nút cha: [20 | 40]
children[1] phải chỉ chứa khóa 20 < key < 40

Nhưng children[1] có [25, 45]
                         ^^
45 vi phạm khoảng vì lớn hơn separator 40.
~~~

Một thuật toán tìm kiếm vẫn có thể chạy và trả NOT_FOUND cho 45 dù khóa 45 đang hiện diện trong cây con sai vị trí. Đây là lỗi **cấu trúc**, không phải lỗi lower bound.

## 18. Kiểm thử đường tìm và các trường hợp biên

Các ca quan trọng:

| Trường hợp | Kết quả cần xác minh |
| --- | --- |
| Khóa bằng separator trong B-tree | Trả về ngay tại node |
| Khóa nhỏ hơn mọi separator | Chọn con đầu tiên |
| Khóa lớn hơn mọi separator | Chọn con cuối |
| Khóa nằm giữa hai separator | Chọn đúng con khoảng giữa |
| Khóa vắng mặt tại lá | NOT_FOUND |
| Nút có một khóa | Có hai nhánh nếu là node trong |
| Nút có số khóa tối đa | lower/upper bound vẫn đúng tại đầu/cuối |
| B+ tree key bằng separator | Đi con phải theo min-right |
| B+ tree key không có ở lá | NOT_FOUND dù từng bằng separator ở tầng trên |
| Khóa trùng | Tuân thủ đúng chính sách unique/count/composite key |
| Cây rỗng | NOT_FOUND |
| Cấu trúc sai số con | Báo lỗi cấu trúc, không truy cập index tùy tiện |

Có thể kiểm thử lower bound và upper bound độc lập bằng các giá trị trước, bằng, giữa và sau phần tử:

~~~python
values = [20, 40, 70]

for key, expected in [
    (10, 0), (20, 0), (21, 1),
    (40, 1), (41, 2), (70, 2), (90, 3),
]:
    assert lower_bound(values, key) == expected

for key, expected in [
    (10, 0), (20, 1), (21, 1),
    (40, 2), (41, 2), (70, 3), (90, 3),
]:
    assert upper_bound(values, key) == expected
~~~

## 19. Lỗi thường gặp và cách chọn cấu trúc

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Cho rằng nút nhiều khóa có cùng số con | Đi nhánh sai hoặc thiếu nhánh | Nút trong k khóa cần k + 1 con |
| Quên sắp xếp keys | lower bound/binary search cho kết quả sai | Giữ keys tăng dần sau mọi cập nhật |
| Dùng children[i+1] khi đã tính lower bound | Đi sang khoảng bên phải separator | B-tree không bằng khóa thì đi children[i] |
| Dùng lower bound cho B+ min-right | Separator bằng key sẽ đi con trái sai | Dùng upper bound ở nút trong |
| Trả về khi gặp separator trong B+ tree | Nhầm khóa định tuyến với bản ghi dữ liệu | Tiếp tục tìm ở lá |
| Chỉ kiểm tra khóa trong node | Bỏ sót khóa nằm sai khoảng ở hậu duệ | Kiểm tra cận trên/dưới toàn đường |
| Không định nghĩa khóa trùng | Có thể bỏ sót bản sao ở lá khác | Dùng unique key, count hoặc composite key |
| Nhầm binary search trong node với số I/O | Đánh giá sai hiệu năng lưu trữ | Phân biệt CPU compare và page access |
| Nghĩ multiway tree bất kỳ đều cân bằng | Ước lượng sai chiều cao | Chỉ dùng O(log_f n) khi có bất biến cân bằng |
| Duyệt lá B+ tree bằng cách quay lại root mỗi lần | Tốn nhiều lần tìm đường | Dùng liên kết next giữa các lá |

### Chọn B-tree hay B+ tree?

- Chọn **B-tree** khi mô hình dữ liệu và triển khai muốn lưu record ngay tại các nút trong lẫn lá; tìm thấy separator có thể kết thúc sớm.
- Chọn **B+ tree** khi cần dải khóa/range scan, muốn nút trong gọn để tăng fan-out, và dữ liệu có thể được duyệt tuần tự qua liên kết lá.
- Chọn **BST tự cân bằng** khi dữ liệu chủ yếu ở RAM, mỗi nút ít khóa và cần thao tác theo thứ tự.
- Chọn **hash map** khi chỉ cần tra cứu chính xác, không cần thứ tự hay truy vấn khoảng.

## 20. Quy trình tìm kiếm và câu hỏi tự kiểm tra

Khi triển khai tìm khóa trong cây nhiều nhánh:

1. **Xác định biến thể:** multiway search tree tổng quát, B-tree hay B+ tree.
2. **Chốt ý nghĩa khóa trong node:** khóa dữ liệu hay separator định tuyến?
3. **Chốt khoảng con:** separator phân chia khoảng trái/phải như thế nào, đặc biệt với equality?
4. **Giữ keys tăng dần:** mọi thao tác chèn/tách/gộp phải bảo toàn thứ tự.
5. **Chọn bound phù hợp:** B-tree dùng lower bound để tìm hoặc chọn con; B+ min-right dùng upper bound để chọn con trong và lower bound tại lá.
6. **Kiểm tra arity:** node trong k khóa phải có k + 1 con.
7. **Xử lý khóa trùng:** quy định unique, count, group hoặc composite key.
8. **Đo chi phí:** số tầng/page access, số phép so sánh trong node và lượng dữ liệu xuất ra.
9. **Kiểm thử ranh giới:** trước, bằng, giữa và sau từng separator; lá đầu/cuối; khóa vắng mặt.

### Câu hỏi tự kiểm tra

1. Một node có k khóa phân biệt thì cần bao nhiêu nhánh con? Vì sao?
2. Với keys = [20, 40, 70], key = 55 phải đi nhánh nào?
3. lower bound trả về vị trí đầu tiên thỏa điều kiện gì? Khi không có phần tử phù hợp thì trả gì?
4. Vì sao B-tree dùng lower bound và chọn children[i] khi khóa không bằng separator?
5. Trong B+ tree dùng separator là khóa nhỏ nhất của con phải, vì sao equality phải đi sang phải?
6. Phân biệt vai trò của lower bound ở lá với upper bound ở nút trong B+ tree.
7. Vì sao không thể trả về ngay khi key bằng separator của B+ tree?
8. Khi cho phép nhiều record cùng key, vì sao có thể cần composite key hoặc nhóm record?
9. Nếu node có 3 khóa nhưng chỉ 3 con, bất biến nào bị vi phạm?
10. Tìm tuyến tính và tìm nhị phân trong một node khác nhau thế nào về CPU?
11. Tại sao tăng fan-out thường giảm số tầng và số page access?
12. Vì sao tìm kiếm một khóa vẫn có thể thất bại dù khóa đó tồn tại ở một cây con bị đặt sai khoảng?
13. B+ tree dùng liên kết giữa các lá để cải thiện truy vấn khoảng ra sao?
14. Khi nào nên chọn BST tự cân bằng hoặc hash map thay cho cây nhiều nhánh?

**Ghi nhớ:** một nút có k khóa đã sắp thứ tự thường có **k + 1 nhánh**, mỗi nhánh phụ trách một khoảng giá trị. Trong **B-tree**, lower bound vừa tìm khóa ngay trong node vừa xác định children[i] nếu không bằng. Trong **B+ tree** với separator là min của con phải, dùng upper bound để định tuyến equality sang phải, rồi dùng lower bound để xác nhận bản ghi ở lá. Tìm kiếm đúng phụ thuộc vào **bất biến khoảng trên toàn cây**, quy ước khóa trùng và số con hợp lệ; hiệu năng phụ thuộc cả số tầng, phép so sánh trong node và chi phí đọc trang.
