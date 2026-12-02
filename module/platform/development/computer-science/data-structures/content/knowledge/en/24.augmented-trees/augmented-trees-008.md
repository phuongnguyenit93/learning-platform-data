# Cây rope cho chuỗi dài và các thao tác ghép–cắt

**Rope** là cấu trúc dữ liệu biểu diễn một chuỗi dài bằng nhiều đoạn văn bản nhỏ được tổ chức trong một cây cân bằng. Thay vì lưu toàn bộ văn bản trong một mảng ký tự liên tục và phải dịch nhiều ký tự khi chèn/xóa ở giữa, rope lưu các đoạn (*chunks*) tại những nút của cây và lưu thêm độ dài chuỗi con ở mỗi nút. Nhờ metadata độ dài này, cấu trúc có thể tìm vị trí, cắt chuỗi tại một chỉ số và ghép hai phần theo thứ tự trong thời gian kỳ vọng O(log c), với c là số chunk.

Bài thuộc chương **Cây tăng cường** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ tìm hiểu cách rope biểu diễn chuỗi, vì sao cần trường `subtree_length`, cách định vị ký tự theo độ dài cây con, các thao tác split/concat/insert/delete/slice, rồi cài đặt một rope bằng implicit treap có chunk. Phần cuối so sánh rope với chuỗi và mảng thông thường, phân tích ảnh hưởng của kích thước chunk, tính cân bằng, bộ nhớ và các giới hạn khi dùng văn bản Unicode.

## 1. Vấn đề khi chỉnh sửa chuỗi dài

Giả sử một trình soạn thảo đang giữ văn bản dài hàng triệu ký tự. Người dùng thường xuyên:

- Chèn một đoạn mới ở giữa tài liệu.
- Xóa một vùng văn bản.
- Cắt tài liệu thành hai phần tại vị trí con trỏ.
- Ghép hai tài liệu hoặc hai vùng văn bản.
- Đọc một ký tự hoặc lấy một đoạn con.

Với chuỗi bất biến như `str` trong Python, một thao tác nối thường tạo ra chuỗi mới và sao chép nội dung cần thiết. Với mảng ký tự có thể sửa tại chỗ, chèn hoặc xóa giữa mảng vẫn phải dịch các phần tử phía sau.

Ví dụ chèn `XYZ` vào vị trí 2:

~~~text
Trước:  A B C D E F
Chèn:       X Y Z
Sau:    A B X Y Z C D E F
                  <--- các ký tự phía sau phải dịch nếu dùng mảng liên tục
~~~

Rope giảm lượng dịch chuyển bằng cách giữ các đoạn văn bản riêng và thay đổi liên kết giữa các nút trong cây.

## 2. Rope lưu chuỗi theo các chunk

Thay vì một chuỗi duy nhất, rope chia văn bản thành các chunk:

~~~text
Văn bản: "Cấu trúc dữ liệu rất hữu ích"

Rope:
             root
            /    \
         "Cấu trúc "   node
                      /    \
                  "dữ liệu "  "rất hữu ích"
~~~

Hình minh họa chỉ thể hiện ý tưởng phân đoạn. Trong một rope cân bằng, các chunk được đặt trong cây có cấu trúc sao cho việc tìm vị trí không cần duyệt từ đầu qua từng chunk.

Có hai cách tổ chức phổ biến:

- **Leaf-oriented rope:** các lá giữ chunk văn bản; nút trong giữ metadata như tổng độ dài cây con.
- **Chunked implicit tree:** mỗi nút giữ một chunk cùng hai cây con; metadata độ dài bao gồm cả chunk tại nút.

Bài này cài đặt cách thứ hai bằng **implicit treap**. Nó vẫn là một rope: thứ tự văn bản được xác định bởi thứ tự duyệt giữa cây con trái, chunk tại nút và cây con phải; không cần lưu khóa ký tự riêng.

## 3. Metadata tăng cường: độ dài cây con

Mỗi nút lưu:

| Trường | Ý nghĩa |
| --- | --- |
| `chunk` | Đoạn văn bản tại nút |
| `left`, `right` | Hai cây con theo thứ tự chuỗi |
| `priority` | Rank ngẫu nhiên để duy trì treap cân bằng theo kỳ vọng |
| `subtree_length` | Tổng số ký tự trong cây con, gồm cả chunk của nút |

Bất biến quan trọng:

\[
subtree\_length(v)=
subtree\_length(v.left)+|v.chunk|+subtree\_length(v.right).
\]

Quy ước cây rỗng có độ dài 0.

Ví dụ:

~~~text
                 node "de"
                 length = 7
                /        \
          node "abc"    node "fg"
          length = 3    length = 2

Tổng = 3 + 2 + 2 = 7
~~~

Nhờ `subtree_length`, ta có thể biết vị trí ký tự nằm ở cây con trái, chunk hiện tại hay cây con phải mà không phải đếm lại toàn bộ ký tự.

## 4. Vì sao đây là cây tăng cường?

Một cây tìm kiếm hoặc treap thông thường duy trì quan hệ cấu trúc như thứ tự khóa và heap order. Rope cần thêm thông tin tổng hợp từ các nút con:

- `subtree_length` được tính từ độ dài hai cây con và chunk hiện tại.
- Sau mỗi phép quay, split hoặc merge, ta cập nhật lại metadata của những nút trên đường thay đổi.
- Mọi thao tác định vị dựa vào metadata phải dùng giá trị đã được cập nhật chính xác.

Nếu quên cập nhật `subtree_length` sau khi đổi liên kết, cây có thể vẫn có hình dạng hợp lệ nhưng việc tìm vị trí và cắt chuỗi sẽ trả kết quả sai.

Hàm cập nhật metadata cốt lõi:

~~~python
def update(node):
    if node is not None:
        node.subtree_length = (
            length(node.left)
            + len(node.chunk)
            + length(node.right)
        )
~~~

Đây là ví dụ điển hình của **augmentation**: bổ sung thông tin vào nút để hỗ trợ truy vấn nhanh hơn.

## 5. Định vị một ký tự bằng độ dài cây con

Giả sử cần đọc ký tự ở vị trí `index` (0-based). Tại nút hiện tại, đặt:

- `L = subtree_length(left)`.
- `C = len(chunk)`.

Có ba trường hợp:

1. Nếu `index < L`, ký tự nằm trong cây con trái; đi trái.
2. Nếu `L <= index < L + C`, ký tự nằm trong chunk hiện tại tại offset `index - L`.
3. Nếu `index >= L + C`, ký tự nằm trong cây con phải; trừ `L + C` khỏi index rồi đi phải.

~~~text
                 chunk "de"
                 left length = 3
                 /          \
              "abc"         "fg"

Vị trí toàn cục:
0 1 2 | 3 4 | 5 6
a b c | d e | f g
      L=3   C=2
~~~

Mỗi bước đi xuống một mức cây. Nếu cây cân bằng, `char_at(index)` tốn O(log c) kỳ vọng, với c là số chunk.

## 6. Cắt chuỗi tại một vị trí: split

`split(k)` chia rope thành hai rope:

- Rope trái chứa các ký tự trong `[0,k)`.
- Rope phải chứa các ký tự trong `[k,n)`.

Khi đi xuống cây, ta dùng `subtree_length` để xác định điểm cắt:

- Cắt trong cây con trái: đệ quy split trái, rồi ghép phần còn lại với nút hiện tại.
- Cắt trong cây con phải: đệ quy split phải sau khi trừ độ dài phần trái và chunk hiện tại.
- Cắt đúng ranh giới chunk: tách liên kết tại nút.
- Cắt bên trong chunk: chia chuỗi chunk thành hai đoạn nhỏ rồi ghép mỗi đoạn vào cây tương ứng.

~~~text
Trước:
       ["abc"] + ["defg"] + ["hi"]

split(5):

Trái:  "abcde"
Phải:  "fghi"

Chunk "defg" được tách thành "de" và "fg".
~~~

Với cây cân bằng và chunk đã được lưu, thao tác split chỉ đi theo một đường từ root xuống, sau đó ghép lại các phần bị tách. Chi phí cấu trúc là O(log c) kỳ vọng.

## 7. Ghép hai rope: concat

`concat(left, right)` tạo chuỗi mới bằng toàn bộ nội dung left đứng trước toàn bộ nội dung right:

\[
text(concat(A,B))=text(A)+text(B).
\]

Với treap ngầm định, ta có thể merge hai cây theo thứ tự chuỗi:

- Mọi ký tự trong cây A đứng trước mọi ký tự trong cây B.
- So sánh priority của hai root.
- Root có priority lớn hơn trở thành root kết quả.
- Chỉ cần merge đệ quy vào một nhánh phù hợp và cập nhật `subtree_length`.

~~~text
Trước:

   Rope A              Rope B
  "Hello "            "world"

Sau concat(A, B):

          merged root
             /   \
          Rope A  Rope B

Nội dung: "Hello world"
~~~

Merge hai treap độc lập có chi phí O(log c) kỳ vọng, trong đó c là tổng số chunk. Phép ghép không cần sao chép toàn bộ ký tự; nó thay đổi liên kết cây.

## 8. Chèn và xóa một đoạn

Chèn văn bản `text` tại vị trí `k` có thể mô tả bằng ba bước:

1. `left, right = split(root, k)`.
2. Xây cây cho các chunk của văn bản mới.
3. `root = merge(merge(left, inserted), right)`.

Xóa đoạn `[l,r)`:

1. Tách `left` và `rest` tại l.
2. Tách `removed` và `right` từ `rest` tại độ dài r-l.
3. Ghép `left` với `right`.
4. Nếu cần trả nội dung đã xóa, duyệt `removed` để tạo chuỗi kết quả.

~~~text
Trước:  "Cây rope hỗ trợ chỉnh sửa"

Xóa [4, 9):
       "rope "

Sau:    "Cây hỗ trợ chỉnh sửa"
~~~

Phần thay đổi cấu trúc có chi phí kỳ vọng O(log c). Nếu API cần trả lại đoạn đã xóa dài d ký tự, việc tạo chuỗi kết quả cần thêm O(d).

## 9. Lấy một đoạn con mà không thay đổi rope

`slice(l,r)` trả nội dung `[l,r)` mà không sửa cây gốc. Ta dùng độ dài cây con để bỏ qua các nhánh không giao với khoảng cần lấy:

- Nếu khoảng nằm hoàn toàn trước chunk hiện tại, chỉ đi cây trái.
- Nếu khoảng nằm hoàn toàn sau chunk hiện tại, chỉ đi cây phải với offset đã điều chỉnh.
- Nếu khoảng giao chunk, chỉ lấy phần giao của chunk.
- Nếu khoảng giao cả hai phía, duyệt các nhánh tương ứng.

Để trả một chuỗi Python, cuối cùng ta phải ghép các phần được lấy lại. Nếu kết quả dài d ký tự và đi qua q chunk, chi phí đầu ra ít nhất là O(d); phần tìm các chunk biên thêm O(log c) kỳ vọng.

`slice` không nhất thiết là O(log c) vì nó phải tạo ra nội dung kết quả. Chi phí O(log c + d) là cách mô tả phù hợp cho thao tác trả về chuỗi con có độ dài d.

## 10. Chọn kích thước chunk

Rope không tạo một nút cho từng ký tự. Mỗi nút giữ một chunk gồm nhiều ký tự, thường có kích thước mục tiêu B.

Số chunk xấp xỉ:

\[
c=\left\lceil\frac{n}{B}\right\rceil.
\]

Nếu B quá nhỏ:

- Số nút tăng.
- Metadata, con trỏ và chi phí cân bằng cây tăng.
- Truy vấn đi qua nhiều nút hơn.

Nếu B quá lớn:

- Chèn/xóa bên trong chunk phải sao chép hoặc cắt chuỗi con dài hơn.
- Chunk có thể tạo bản sao lớn khi chỉnh sửa cục bộ.
- Bộ nhớ cho phần cuối chunk có thể bị lãng phí.

Kích thước chunk là lựa chọn kỹ thuật phụ thuộc workload, encoding và runtime. Giá trị vài trăm hoặc vài nghìn ký tự có thể là điểm bắt đầu để đo benchmark, không phải quy tắc cố định.

## 11. Một cách cân bằng rope: implicit treap

Có nhiều cách xây cây cân bằng cho rope:

- AVL tree: giữ chiều cao O(log c) worst case.
- Red-Black Tree: giữ chiều cao O(log c) worst case.
- Weight-balanced tree: cân bằng dựa trên kích thước cây con.
- B-tree/B+ tree: mỗi nút có nhiều nhánh, thường hữu ích cho dữ liệu lớn và lưu trữ ngoài bộ nhớ.
- Implicit treap: dùng random priority để có chiều cao O(log c) theo kỳ vọng.

Bài này chọn **implicit treap** vì split và concat tự nhiên, dễ minh họa cách metadata độ dài hỗ trợ vị trí. “Implicit” nghĩa là thứ tự phần tử được suy ra từ vị trí trong phép duyệt inorder, không cần khóa số nguyên riêng cho từng chunk.

Mỗi nút có random priority phục vụ heap order; trường `subtree_length` phục vụ định vị. Hai trường có vai trò khác nhau.

## 12. Bất biến của implicit treap rope

Để rope hoạt động đúng, cần duy trì:

1. **Sequence order:** duyệt inorder theo thứ tự `left`, `chunk`, `right` phải tạo ra đúng văn bản.
2. **Heap order:** priority của nút cha không nhỏ hơn priority của các con (max-heap).
3. **Length augmentation:** `subtree_length` bằng tổng độ dài cây trái, chunk và cây phải.
4. **Chunk validity:** mỗi chunk không rỗng; rope rỗng được biểu diễn bằng root `None`.
5. **Ownership:** một nút chỉ thuộc một cây đang hoạt động; khi concat/split kiểu destructive, không giữ hai root cùng sở hữu một cây con.

Sau mọi thao tác thay đổi liên kết, phải cập nhật length từ dưới lên. Các phép merge và split trong phần cài đặt làm việc này ở những nút trên đường thay đổi.

## 13. Cài đặt node và các hàm merge/split

Đoạn mã dưới đây là lõi của rope. Mỗi node giữ một chunk; `subtree_length` là metadata tăng cường. Rank ngẫu nhiên được sinh một lần và giữ cố định trong vòng đời node.

~~~python
import random
from itertools import count


_ROPE_SERIAL = count()


class _RopeNode:
    def __init__(self, chunk, priority):
        self.chunk = chunk
        self.priority = priority
        self.left = None
        self.right = None
        self.subtree_length = len(chunk)


def _length(node):
    return 0 if node is None else node.subtree_length


def _update(node):
    if node is not None:
        node.subtree_length = (
            _length(node.left)
            + len(node.chunk)
            + _length(node.right)
        )


def _merge(left, right):
    """Ghép hai treap theo thứ tự: toàn bộ left đứng trước right."""
    if left is None:
        return right
    if right is None:
        return left

    if left.priority > right.priority:
        left.right = _merge(left.right, right)
        _update(left)
        return left

    right.left = _merge(left, right.left)
    _update(right)
    return right


def _split(root, count_left, make_node):
    """Trả (first count_left characters, phần còn lại)."""
    if root is None:
        return None, None

    left_length = _length(root.left)
    chunk_end = left_length + len(root.chunk)

    if count_left < left_length:
        first, remainder = _split(
            root.left, count_left, make_node
        )
        root.left = remainder
        _update(root)
        return first, root

    if count_left > chunk_end:
        first, remainder = _split(
            root.right, count_left - chunk_end, make_node
        )
        root.right = first
        _update(root)
        return root, remainder

    if count_left == left_length:
        first = root.left
        root.left = None
        _update(root)
        return first, root

    if count_left == chunk_end:
        remainder = root.right
        root.right = None
        _update(root)
        return root, remainder

    # Điểm cắt nằm bên trong chunk hiện tại.
    offset = count_left - left_length
    left_chunk = make_node(root.chunk[:offset])
    right_chunk = make_node(root.chunk[offset:])

    first = _merge(root.left, left_chunk)
    remainder = _merge(right_chunk, root.right)
    return first, remainder
~~~

`_split` có thể chia một chunk thành hai chunk mới nếu điểm cắt nằm giữa chunk. Mỗi cây kết quả vẫn giữ thứ tự chuỗi; `_merge` cập nhật lại length trên đường đi.

## 14. Xây rope từ văn bản bằng Cartesian tree

Ta chia chuỗi đầu vào thành các chunk liên tiếp. Mỗi chunk trở thành một node có priority ngẫu nhiên. Có thể dựng treap Cartesian trong O(c) bằng stack đơn điệu theo priority, sau đó cập nhật `subtree_length` theo thứ tự hậu tự.

~~~python
def _build_cartesian(nodes):
    if not nodes:
        return None

    stack = []
    for node in nodes:
        last = None
        while stack and stack[-1].priority < node.priority:
            last = stack.pop()

        node.left = last
        if stack:
            stack[-1].right = node
        stack.append(node)

    root = stack[0]

    # Cập nhật metadata theo hậu tự, không cần đệ quy.
    work = [(root, False)]
    while work:
        node, expanded = work.pop()
        if expanded:
            _update(node)
            continue
        work.append((node, True))
        if node.right is not None:
            work.append((node.right, False))
        if node.left is not None:
            work.append((node.left, False))

    return root
~~~

Cartesian tree giữ thứ tự inorder theo thứ tự chunk ban đầu và heap order theo priority. Đây là cách dựng nhanh một implicit treap từ dãy node đã có priority.

## 15. Lớp Rope hoàn chỉnh

Lớp dưới đây dùng chỉ số ký tự 0-based và khoảng nửa mở `[start,end)`. `split` và `concat` là thao tác **chuyển quyền sở hữu**: `split` làm rope gốc rỗng và trả hai rope mới; `concat` chuyển cây của rope phải vào rope trái rồi làm rope phải rỗng. Quy ước này tránh hai đối tượng cùng sửa một cây con.

~~~python
class Rope:
    def __init__(self, text="", chunk_size=256, seed=None):
        if not isinstance(text, str):
            raise TypeError("Rope nhận văn bản kiểu str")
        if chunk_size < 1:
            raise ValueError("chunk_size phải >= 1")

        self.chunk_size = chunk_size
        self._rng = random.Random(seed)
        self.root = self._build_text(text)

    @classmethod
    def _from_root(cls, root, chunk_size, rng):
        rope = cls.__new__(cls)
        rope.chunk_size = chunk_size
        rope._rng = rng
        rope.root = root
        return rope

    def _new_priority(self):
        return (self._rng.getrandbits(128), next(_ROPE_SERIAL))

    def _make_node(self, chunk):
        if not chunk:
            raise ValueError("Chunk không được rỗng")
        return _RopeNode(chunk, self._new_priority())

    def _build_text(self, text):
        if not text:
            return None
        chunks = [
            text[i:i + self.chunk_size]
            for i in range(0, len(text), self.chunk_size)
        ]
        nodes = [self._make_node(chunk) for chunk in chunks]
        return _build_cartesian(nodes)

    def __len__(self):
        return _length(self.root)

    def _check_boundary(self, index):
        if not 0 <= index <= len(self):
            raise IndexError("Vị trí phải nằm trong [0, len(rope)]")

    def _check_range(self, start, end):
        if not 0 <= start <= end <= len(self):
            raise IndexError("Cần 0 <= start <= end <= len(rope)")

    def char_at(self, index):
        if not 0 <= index < len(self):
            raise IndexError("Chỉ số ký tự nằm ngoài rope")

        node = self.root
        while node is not None:
            left_length = _length(node.left)
            chunk_end = left_length + len(node.chunk)

            if index < left_length:
                node = node.left
            elif index < chunk_end:
                return node.chunk[index - left_length]
            else:
                index -= chunk_end
                node = node.right

        raise AssertionError("subtree_length không nhất quán")

    def _to_string_root(self, root):
        parts = []
        stack = []
        node = root

        while stack or node is not None:
            while node is not None:
                stack.append(node)
                node = node.left

            node = stack.pop()
            parts.append(node.chunk)
            node = node.right

        return "".join(parts)

    def __str__(self):
        return self._to_string_root(self.root)

    def slice(self, start, end):
        self._check_range(start, end)
        parts = []

        def collect(node, lo, hi):
            if node is None or lo >= hi:
                return

            left_length = _length(node.left)
            chunk_end = left_length + len(node.chunk)

            if lo < left_length:
                collect(
                    node.left,
                    lo,
                    min(hi, left_length),
                )

            overlap_start = max(lo, left_length)
            overlap_end = min(hi, chunk_end)
            if overlap_start < overlap_end:
                parts.append(
                    node.chunk[
                        overlap_start - left_length:
                        overlap_end - left_length
                    ]
                )

            if hi > chunk_end:
                collect(
                    node.right,
                    max(0, lo - chunk_end),
                    hi - chunk_end,
                )

        collect(self.root, start, end)
        return "".join(parts)

    def split(self, index):
        self._check_boundary(index)
        left_root, right_root = _split(
            self.root, index, self._make_node
        )
        self.root = None
        return (
            Rope._from_root(left_root, self.chunk_size, self._rng),
            Rope._from_root(right_root, self.chunk_size, self._rng),
        )

    def concat(self, other):
        if not isinstance(other, Rope):
            raise TypeError("concat cần một Rope khác")
        if other is self:
            raise ValueError("Không thể concat một rope với chính nó")

        self.root = _merge(self.root, other.root)
        other.root = None
        return self

    def insert(self, index, text):
        self._check_boundary(index)
        if not isinstance(text, str):
            raise TypeError("Nội dung chèn phải là str")
        if not text:
            return

        left_root, right_root = _split(
            self.root, index, self._make_node
        )
        inserted_root = self._build_text(text)
        self.root = _merge(
            _merge(left_root, inserted_root),
            right_root,
        )

    def append(self, text):
        self.insert(len(self), text)

    def delete(self, start, end, return_removed=False):
        self._check_range(start, end)
        left_root, tail_root = _split(
            self.root, start, self._make_node
        )
        removed_root, right_root = _split(
            tail_root, end - start, self._make_node
        )
        self.root = _merge(left_root, right_root)
        if return_removed:
            return self._to_string_root(removed_root)
        return None
~~~

Mặc định, `delete` chỉ bỏ đoạn khỏi cây và trả `None`, nên phần cấu trúc tốn O(log c) kỳ vọng. Truyền `return_removed=True` nếu cần tạo và nhận chuỗi đã xóa; khi đó phải cộng thêm O(d) để duyệt và sao chép d ký tự.

Ví dụ sử dụng:

~~~python
rope = Rope("Hello world", chunk_size=4, seed=7)

assert len(rope) == 11
assert rope.char_at(6) == "w"
assert rope.slice(6, 11) == "world"

rope.insert(5, ",")
assert str(rope) == "Hello, world"

removed = rope.delete(5, 7, return_removed=True)
assert removed == ", "
assert str(rope) == "Helloworld"

left, right = rope.split(5)
assert str(left) == "Hello"
assert str(right) == "world"

left.concat(right)
assert str(left) == "Helloworld"
assert len(right) == 0  # concat đã chuyển cây từ right sang left.
~~~

Lớp minh họa các thao tác cốt lõi và quyền sở hữu cây. Trong một thư viện production, có thể chọn API bất biến (*persistent rope*) để giữ phiên bản cũ; khi đó split/concat cần chia sẻ cấu trúc có kiểm soát hoặc sao chép đường đi thay đổi.

## 16. Độ phức tạp theo số chunk

Gọi:

- n là tổng số ký tự.
- B là kích thước chunk mục tiêu.
- c là số chunk, xấp xỉ ceil(n/B).
- d là độ dài chuỗi kết quả khi slice hoặc nội dung xóa được trả về.

Với implicit treap có priority ngẫu nhiên độc lập:

| Thao tác | Chi phí kỳ vọng |
| --- | --- |
| Lấy độ dài `len(rope)` | O(1) |
| Đọc ký tự `char_at(i)` | O(log c) |
| Cắt cấu trúc `split(i)` | O(log c) |
| Ghép hai rope `concat` | O(log c) |
| Chèn chuỗi dài m | O(m + log(c + q)) với q chunk mới |
| Xóa `[l,r)` nếu bỏ nội dung xóa | O(log c) |
| Xóa và trả chuỗi đã xóa dài d | O(log c + d) |
| Lấy `slice(l,r)` dài d | O(log c + d) |
| Chuyển toàn bộ thành `str` | O(n) |
| Xây từ văn bản dài n | O(n) |

Các thao tác split/merge đi theo chiều cao treap, O(log c) kỳ vọng. Việc tạo hoặc xuất nội dung văn bản vẫn cần thời gian tỷ lệ với số ký tự được sao chép. Vì vậy không nên mô tả `slice` trả về một chuỗi mới là O(log c) thuần túy.

Để bảo toàn giả định ngẫu nhiên khi ghép hai rope được xây độc lập, hãy dùng seed độc lập hoặc để bộ sinh tự chọn seed. Hai rope được tạo với cùng seed và cùng chuỗi thao tác có thể có các dãy random bits tương quan; điều đó không phù hợp với giả định priority độc lập trong phân tích kỳ vọng.

Với random priority, worst case của chiều cao cây là O(c), nên các thao tác đi theo đường cây cũng có worst case O(c). AVL hoặc Red-Black rope có thể bảo đảm chiều cao O(log c) worst case.

Bộ nhớ gồm n ký tự được giữ trong các chunk và O(c) nút/metadata, tức O(n + c); vì mỗi chunk không rỗng nên c <= n khi n > 0, tổng vẫn là O(n). Cấu trúc thực tế có thêm overhead cho object và con trỏ, nên hệ số bộ nhớ thường cao hơn một chuỗi liên tục.

## 17. Rope so với string và mảng động

| Tiêu chí | String bất biến | Mảng ký tự động | Rope |
| --- | --- | --- | --- |
| Đọc ký tự theo chỉ số | O(1) | O(1) | O(log c) kỳ vọng |
| Lấy đoạn con mới dài d | O(d) | O(d) để sao chép | O(log c + d) |
| Nối hai chuỗi | Thường O(n + m) khi tạo kết quả | Có thể O(n + m) | O(log c) kỳ vọng nếu chuyển quyền sở hữu |
| Chèn giữa | Thường tạo chuỗi mới O(n + m) | O(n) do dịch phần tử | O(m + log c) kỳ vọng |
| Xóa giữa | Thường tạo chuỗi mới O(n) | O(n) do dịch phần tử | O(log c), cộng O(d) nếu trả nội dung xóa |
| Bộ nhớ | Nội dung liên tục | Nội dung và capacity | Chunk + node + metadata |
| Tính liên tục bộ nhớ | Cao | Cao | Thấp hơn |

Rope không thắng ở mọi thao tác. Đọc một ký tự trong chuỗi thường O(1), còn rope phải đi qua cây O(log c). Rope phát huy lợi thế khi có nhiều chỉnh sửa giữa chuỗi dài, ghép/cắt tài liệu và cần tránh sao chép toàn bộ văn bản sau mỗi thao tác.

## 18. Unicode, encoding và vị trí ký tự

Trong Python, `len(str)` và chỉ số chuỗi đếm **Unicode code point**, không phải byte UTF-8 và cũng không nhất thiết là ký tự hiển thị mà người dùng nhìn thấy. Một ký tự hiển thị có thể gồm nhiều code point, ví dụ chữ cái kết hợp dấu.

Vì rope trong bài lưu Python `str`, `char_at(i)`, `split(i)` và `slice(l,r)` dùng chỉ số code point. Nếu trình soạn thảo cần thao tác theo:

- **Byte:** lưu chunk dưới dạng `bytes` và tính subtree length theo byte.
- **Grapheme cluster:** tiền xử lý/segment văn bản thành cụm ký tự hiển thị và lưu số cụm trong metadata.
- **UTF-16 code unit:** cần quy ước riêng nếu giao tiếp với API dùng chỉ số UTF-16.

Không được trộn đơn vị độ dài. Nếu metadata đếm code point nhưng con trỏ giao diện gửi byte offset, split sẽ cắt sai vị trí.

## 19. Giới hạn và lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Quên cập nhật `subtree_length` sau merge/split | Đọc, cắt hoặc chèn sai vị trí | Gọi update từ dưới lên sau khi đổi con |
| Chỉ lưu chiều cao mà không lưu độ dài cây con | Không định vị được offset ký tự trong O(log c) | Augment mỗi nút bằng tổng độ dài |
| Tạo một node cho mỗi ký tự | Overhead node/con trỏ rất lớn | Gom ký tự thành chunk |
| Chunk quá lớn | Chỉnh sửa bên trong chunk phải sao chép nhiều ký tự | Đo workload và chọn B hợp lý |
| Chunk quá nhỏ | Nhiều node và chi phí cân bằng | Tăng B để giảm số chunk |
| Dùng cây không cân bằng | Các thao tác có thể suy giảm thành O(c) | Dùng AVL, Red-Black, weight-balanced hoặc treap |
| Nhầm số chunk c với số ký tự n | Phân tích sai độ phức tạp | Tách rõ c ≈ ceil(n/B) và chi phí sao chép ký tự |
| Cho rằng slice luôn O(log c) | Bỏ qua việc tạo chuỗi kết quả | Cộng thêm O(d) cho d ký tự đầu ra |
| Chia sẻ node giữa hai rope có thể sửa độc lập | Một thao tác làm hỏng rope còn lại | Quy định ownership hoặc dùng persistent tree |
| Trộn byte offset với code point offset | Cắt sai Unicode | Chọn một đơn vị độ dài thống nhất |
| Dùng random priority như bảo đảm worst case | Có thể gặp cây cao O(c) | Phân biệt expected và worst case |

### Kiểm thử biên

Nên kiểm tra:

- Rope rỗng; split tại 0 và tại len.
- Chunk chỉ có một ký tự; split đúng đầu/cuối chunk và giữa chunk.
- Insert/delete tại đầu, giữa và cuối.
- Delete đoạn rỗng `[i,i)`.
- Concat với rope rỗng.
- Slice toàn bộ, slice rỗng và slice chỉ một ký tự.
- Nhiều thao tác nối, cắt, chèn, xóa liên tiếp.
- Unicode có dấu kết hợp và emoji nhiều code point.

## 20. Quy trình chọn và sử dụng rope

Khi quyết định dùng rope:

1. **Đánh giá kích thước:** chuỗi có đủ dài để chi phí cây và chunk đáng giá không?
2. **Đánh giá workload:** có nhiều insert/delete/split/concat ở giữa hay chủ yếu đọc tuần tự?
3. **Chọn đơn vị vị trí:** byte, code point, code unit hay grapheme cluster.
4. **Chọn kích thước chunk:** đo số chunk, chi phí sao chép trong chunk và overhead node.
5. **Chọn cây cân bằng:** treap cho expected O(log c), AVL/Red-Black cho worst-case O(log c), B-tree cho node nhiều nhánh.
6. **Duy trì augmentation:** sau mỗi thay đổi cấu trúc, cập nhật `subtree_length`.
7. **Định nghĩa ownership:** split/concat destructive hay persistent; tránh chia sẻ cây con có thể sửa ngoài ý muốn.
8. **Phân tích đầu ra:** slice hoặc delete trả chuỗi mới phải tính chi phí O(d) để tạo nội dung.
9. **Benchmark workload thật:** so sánh với string/list đơn giản trước khi chọn rope cho ứng dụng.

### Câu hỏi tự kiểm tra

1. Rope giải quyết hạn chế nào của chuỗi/mảng khi chèn hoặc xóa ở giữa?
2. Vì sao rope chia văn bản thành chunk thay vì tạo một node cho mỗi ký tự?
3. `subtree_length` của một nút được tính từ những thành phần nào?
4. Làm thế nào dùng độ dài cây con để tìm ký tự tại một index?
5. `split(k)` phải trả về những đoạn nào theo quy ước nửa mở?
6. Vì sao split có thể cần chia một chunk thành hai chunk mới?
7. `concat(A,B)` phải bảo toàn thứ tự nội dung như thế nào?
8. Vì sao implicit treap phù hợp để triển khai rope có split/merge?
9. Random priority và subtree_length có hai vai trò khác nhau ra sao?
10. Vì sao split/concat có O(log c) kỳ vọng nhưng worst case O(c) trong treap?
11. Khi slice trả về d ký tự, vì sao cần cộng O(d) vào chi phí?
12. Chunk quá lớn và quá nhỏ gây ra những chi phí nào?
13. Khi nào AVL hoặc Red-Black rope phù hợp hơn treap?
14. Vì sao cần quy định ownership khi concat hoặc split?
15. Chỉ số Python `str` đếm code point hay grapheme cluster?

**Ghi nhớ:** rope lưu chuỗi thành các **chunk trong cây cân bằng**. Metadata `subtree_length` cho phép định vị ký tự và điểm cắt theo độ dài cây con. Với implicit treap, split và concat có thời gian **O(log c) kỳ vọng**, trong đó c là số chunk; chèn chuỗi còn phải tính chi phí tạo nội dung mới, còn slice trả d ký tự cần O(d) để xuất kết quả. Rope phù hợp với văn bản dài có nhiều thao tác ghép–cắt–chèn–xóa; chuỗi hoặc mảng liên tục vẫn tốt hơn khi chủ yếu đọc ký tự ngẫu nhiên hoặc xử lý văn bản nhỏ.
