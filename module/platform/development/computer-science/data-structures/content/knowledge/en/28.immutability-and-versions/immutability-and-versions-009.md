# Trie băm HAMT và ánh xạ bất biến

> **Chương:** Bất biến và phiên bản
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một ánh xạ bất biến (*immutable map*) cho phép tra cứu khóa và giá trị nhưng không sửa phiên bản đang có. Khi thêm, thay hoặc xóa một cặp khóa-giá trị, thao tác trả về một ánh xạ mới; ánh xạ cũ vẫn đại diện cho trạng thái trước đó. Trie băm ánh xạ (*Hash Array Mapped Trie*, HAMT) là một cách triển khai phổ biến cho hợp đồng này.

HAMT kết hợp hai ý tưởng: dùng hàm băm để đưa khóa vào một đường đi có độ sâu giới hạn, và dùng trie phân nhánh để định vị các mục. Các phiên bản mới chỉ tạo lại những node trên đường đi thay đổi; các nhánh không đổi được chia sẻ. Cách này giữ được lịch sử phiên bản mà không phải sao chép toàn bộ map sau mỗi lần cập nhật.

Bài học đặt HAMT trong phạm vi `COMPUTER_SCIENCE_DATA_STRUCTURES`, nơi ta học mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Trọng tâm ở đây là bất biến của node, thao tác get/set/delete, structural sharing và chi phí thời gian/bộ nhớ khi duy trì nhiều phiên bản.

## 1. Ánh xạ bất biến là gì?

Map lưu các cặp khóa-giá trị. Với khóa `k`, thao tác lookup trả về giá trị đang gắn với khóa đó. Một map mutable có thể thay đổi tại chỗ; mọi alias trỏ tới map thường nhìn thấy trạng thái mới.

Map bất biến có hợp đồng khác:

- Sau khi tạo, một phiên bản giữ nguyên các cặp khóa-giá trị của nó.
- Phép set hoặc delete trả về một phiên bản mới.
- Phiên bản cũ tiếp tục dùng được và không bị cập nhật ngầm.
- Nhiều phiên bản có thể chia sẻ node không thay đổi.
- Việc tra cứu một phiên bản không làm thay đổi cấu trúc của phiên bản đó.

Ví dụ, nếu `M0` chứa `{"a": 1, "b": 2}`, thao tác `M1 = M0.set("a", 9)` tạo map mới có `{"a": 9, "b": 2}`. `M0` vẫn chứa `{"a": 1, "b": 2}`.

### 1.1. Bất biến của container và bất biến của payload

HAMT bảo vệ cấu trúc map: node, bitmap, thứ tự con và liên kết giữa các node không bị sửa tại chỗ. Điều đó chưa tự làm cho mọi giá trị được lưu trở thành bất biến sâu.

Nếu map lưu một list mutable làm value, hai phiên bản có thể cùng tham chiếu tới list đó. Sửa list qua một alias sẽ làm nội dung quan sát được thay đổi ở cả hai phiên bản, dù topology của HAMT không đổi.

Muốn snapshot sâu, khóa và value cần bất biến, hoặc phải sao chép/đóng gói payload theo hợp đồng rõ ràng. HAMT tự nó cung cấp persistence cho cấu trúc map, không tự đóng băng toàn bộ đồ thị object nằm bên trong.

### 1.2. Vì sao không chỉ dùng read-only view?

Một read-only view thường chỉ chặn thao tác ghi qua một tham chiếu. Chủ sở hữu map nền vẫn có thể cập nhật nó, và view live có thể nhìn thấy thay đổi đó.

HAMT persistent cung cấp phiên bản ổn định: khi tạo phiên bản mới, root mới được trả về, còn root cũ tiếp tục trỏ tới trạng thái cũ. Không cần giữ một map mutable bên dưới rồi chỉ che phương thức ghi.

## 2. Từ hash tới trie

Trie thông thường đi theo ký tự hoặc bit của khóa. HAMT trước tiên băm khóa rồi chia đầu ra hash thành các nhóm bit. Mỗi nhóm bit chọn một nhánh ở một tầng trie.

Giả sử hash có `w` bit và mỗi tầng tiêu thụ `r` bit. Số nhánh tối đa ở mỗi tầng là:

`B=2^r`.

Với `r=5`, mỗi tầng có tối đa 32 nhánh. Một hash 32 bit cần tối đa `ceil(32/5)=7` tầng; hash 64 bit cần tối đa `ceil(64/5)=13` tầng.

Tại tầng có độ lệch bit `s`, chỉ số nhánh là:

`slot(h,s)=(h >> s) AND (B-1)`.

Ở đây `h` là hash của khóa. Mỗi tầng dùng một nhóm bit khác nhau để đi sâu vào trie.

### 2.1. Ví dụ chia hash thành nhóm 5 bit

Với hash 64 bit, các tầng lần lượt xem những nhóm bit bắt đầu tại độ lệch 0, 5, 10, 15 và tiếp tục cho tới 60. Tầng cuối chỉ còn 4 bit có ý nghĩa; các giá trị slot của tầng đó vẫn nằm trong khoảng 0 đến 15.

Độ sâu được giới hạn bởi độ rộng hash, không phải bởi số phần tử n theo cách cây tìm kiếm cân bằng hoạt động. Nếu dùng hash 64 bit và nhóm 5 bit, đường đi có tối đa 13 tầng trước khi xử lý collision cùng hash.

### 2.2. Vì sao gọi là trie băm?

Khóa gốc không quyết định trực tiếp nhánh bằng ký tự hay giá trị số của nó. Hash của khóa quyết định các nhóm bit dẫn đường. Vì vậy, HAMT giữ được đặc tính phân tán của hash table và dùng cấu trúc trie để hỗ trợ chia sẻ phiên bản.

HAMT không phải cây tìm kiếm có thứ tự theo khóa. Duyệt các mục không tạo ra thứ tự tăng dần, và predecessor/range query không phải thao tác tự nhiên của cấu trúc này.

## 3. Các loại node trong HAMT

Một HAMT cần biểu diễn mục dữ liệu, nhánh trie và trường hợp nhiều khóa có cùng hash.

### 3.1. Leaf node

Leaf chứa:

- Hash của khóa.
- Khóa gốc.
- Giá trị gắn với khóa.

Giữ khóa gốc là cần thiết vì hash có thể va chạm. Khi lookup thấy hash trùng, cấu trúc vẫn phải so sánh khóa bằng phép equality để xác định đúng mục.

### 3.2. Bitmap-indexed node

Một node phân nhánh có thể có tới 32 vị trí con. Nếu lưu sẵn một mảng 32 con ở mọi node, nhiều node thưa sẽ lãng phí bộ nhớ. HAMT thường dùng bitmap để chỉ ra vị trí nào đang có con, sau đó lưu các con hiện diện trong một mảng gọn.

Với slot `i`:

`bit=1 << i`.

Nếu bitmap có bit đó, child tồn tại. Vị trí của child trong tuple gọn là số bit 1 nằm trước slot i:

`position=popcount(bitmap AND (bit-1))`.

Ví dụ bitmap có các slot 1, 4 và 7. Mảng con chỉ có ba phần tử theo thứ tự slot tăng dần. Slot 4 nằm ở vị trí 1 trong mảng vì chỉ có một bit bật trước nó.

### 3.3. Collision node

Hai khóa khác nhau có thể tạo cùng hash đầy đủ. Khi đó các nhóm bit không thể tách chúng thành nhánh khác nhau. Collision node giữ nhiều leaf có cùng hash và lookup tiếp tục so sánh khóa gốc.

Collision node bảo đảm tính đúng đắn khi hash va chạm, nhưng nếu nhiều khóa cố ý hoặc tình cờ có cùng hash, lookup trong collision node có thể tuyến tính theo số khóa ở đó.

### 3.4. Dense array node

Một số triển khai chuyển bitmap node sang dense array node khi số nhánh con đã đủ lớn. Dense node lưu trực tiếp mảng con có kích thước B để truy cập nhanh hơn; khi xóa làm node thưa đi, triển khai có thể nén trở lại bitmap node.

Bài cài đặt tham khảo bên dưới chỉ dùng bitmap-indexed node để làm rõ ý tưởng. Dense node là tối ưu hóa triển khai, không phải điều kiện bắt buộc để HAMT hoạt động.

## 4. Các thao tác chính

### 4.1. Lookup: get(key)

Lookup tính hash của khóa, sau đó đi qua trie theo từng nhóm bit:

1. Tại bitmap node, tính slot từ nhóm bit hiện tại.
2. Kiểm tra bit tương ứng trong bitmap.
3. Nếu bit không bật, khóa không tồn tại.
4. Nếu bit bật, dùng popcount để tìm child trong mảng gọn rồi đi xuống tầng tiếp theo.
5. Tại leaf, so sánh hash và khóa gốc.
6. Tại collision node, kiểm tra các leaf có cùng hash.

Lookup chỉ đọc node, không thay đổi bitmap hoặc mảng con. Vì node bất biến, nhiều reader có thể dùng chung một root mà không cần khóa để bảo vệ các thao tác ghi lên chính cấu trúc đó.

### 4.2. Insert hoặc update: set(key, value)

Set tính hash và đi theo đường trie giống lookup. Khi tới vị trí cần thay đổi:

- Nếu chưa có child tại slot, tạo leaf mới và bật bit trong bitmap.
- Nếu gặp leaf có cùng hash và cùng khóa, tạo leaf mới chứa value mới.
- Nếu gặp leaf có hash khác, tạo các bitmap node cần thiết để tách hai mục theo nhóm bit đầu tiên khác nhau.
- Nếu gặp collision node cùng hash, thay leaf có khóa trùng hoặc thêm leaf mới vào nhóm collision.
- Khi quay lui khỏi đệ quy, tạo lại các node tổ tiên trên đường đi và giữ nguyên các child không đổi.

Phiên bản cũ tiếp tục dùng các node cũ. Phiên bản mới trỏ tới root mới, trong đó nhánh vừa thay đổi được tạo lại.

### 4.3. Delete(key)

Delete đi tới leaf theo hash và slot. Nếu khóa không tồn tại, có thể trả lại chính phiên bản hiện tại. Nếu tìm thấy:

- Xóa leaf khỏi bitmap node cha.
- Tắt bit tương ứng và bỏ child khỏi mảng gọn.
- Nếu node không còn child, trả về rỗng cho cha.
- Nếu collision node chỉ còn một leaf, có thể thay collision node bằng leaf đó.
- Nếu node chỉ còn một bitmap child, không phải lúc nào cũng được gộp ngay; child bitmap cần giữ đúng độ sâu hash của nó.

Sau đó, các node tổ tiên trên đường đi được tạo lại. Các nhánh không liên quan vẫn được chia sẻ với phiên bản cũ.

### 4.4. Vì sao phải giữ đúng độ sâu?

Slot ở mỗi tầng được lấy từ một nhóm bit cụ thể. Nếu xóa một node rồi gộp tùy tiện một bitmap child lên trên, child đó có thể bị đọc ở độ lệch bit sai. Leaf có thể được gộp an toàn hơn vì leaf tự giữ hash đầy đủ và không phụ thuộc tầng; bitmap node thì phụ thuộc vị trí tầng.

Đây là một bất biến quan trọng của trie: mỗi bitmap node phải được diễn giải ở đúng độ lệch bit tương ứng với độ sâu của nó.

## 5. Structural sharing và các phiên bản

Giả sử map có root `R0`. Khi cập nhật một khóa, HAMT tạo root `R1` mới. Chỉ những node trên đường từ root tới leaf được tạo lại; các nhánh còn lại được giữ nguyên tham chiếu.

```text
             R0                         R1
          /   |   \                  /   |   \
        A0    B0   C0              A1    B0   C0
         |                            |
        ...                          ...

A1 là đường đi đã được tạo lại.
B0 và C0 vẫn được chia sẻ giữa hai phiên bản.
```

Hình minh họa cho thấy root và nhánh A được tạo mới; nhánh B và C không đổi nên dùng chung. Không có node nào trong B0 hoặc C0 bị sửa.

### 5.1. Lợi ích của structural sharing

- Giữ lịch sử phiên bản mà không copy toàn bộ map.
- Tạo snapshot nhanh khi phần lớn dữ liệu không đổi.
- Hỗ trợ undo/redo bằng cách giữ các root trước đó.
- Cho phép reader cũ tiếp tục đọc phiên bản cũ trong khi writer tạo root mới.
- Giảm lượng cấp phát so với copy toàn bộ map ở mỗi lần cập nhật.

### 5.2. Bộ nhớ vẫn cần được quản lý

Structural sharing không có nghĩa phiên bản cũ miễn phí. Mọi node chỉ được giải phóng khi không còn phiên bản hoặc tham chiếu nào cần nó. Nếu ứng dụng giữ vô hạn các root cũ, những node chỉ còn được root cũ sử dụng vẫn chiếm bộ nhớ.

Cần xác định chính sách vòng đời phiên bản: giữ bao nhiêu snapshot, khi nào bỏ lịch sử, và cách runtime thu hồi node không còn tham chiếu.

### 5.3. Nhiều reader và writer đồng thời

Một reader có thể lấy root hiện tại `R0` rồi dùng root đó trong toàn bộ tác vụ. Writer tạo `R1` bằng cách cập nhật persistent map và công bố root mới. Reader đang giữ `R0` tiếp tục thấy phiên bản cũ; reader bắt đầu sau khi `R1` được công bố có thể nhận phiên bản mới.

Node bất biến cho phép nhiều reader duyệt cùng một root mà không khóa từng node. Tuy nhiên, việc công bố root mới vẫn phải tuân theo cơ chế đồng bộ hoặc quy tắc atomic publication của ngôn ngữ/runtime. Nếu có nhiều writer, cần khóa, compare-and-swap hoặc cơ chế phối hợp tương đương để tránh writer sau ghi đè cập nhật của writer trước. Persistent structure không tự giải quyết xung đột cập nhật.

Trong ngôn ngữ quản lý bộ nhớ thủ công, cần thêm quy tắc thu hồi node: không giải phóng node đang được reader cũ sử dụng. Garbage collector hoặc reference counting có thể hỗ trợ, nhưng vẫn cần quản lý lifetime đúng.

## 6. Độ phức tạp thời gian và bộ nhớ

Gọi:

- `n` là số cặp khóa-giá trị trong map.
- `w` là số bit của hash.
- `r` là số bit được dùng ở mỗi tầng.
- `B=2^r` là số slot tối đa ở mỗi node.
- `c` là số leaf trong collision node được kiểm tra.

Độ sâu tối đa của trie là:

`d=ceil(w/r)`.

Nếu thao tác bit, hash và equality trên khóa có chi phí hằng số, mỗi tầng có chi phí hằng số vì B cố định. Do đó lookup có chi phí:

`O(d+c)=O(ceil(w/r)+c)`.

Nếu hash phân bố tốt, collision node thường nhỏ và thời gian gần với `O(w/r)`. Với hash 64 bit và r=5, số tầng tối đa là 13, nên lookup thường rất ngắn trong thực tế.

Set và delete cũng đi qua tối đa d tầng và tạo lại các node trên đường đi. Với B cố định, chi phí cập nhật cấu trúc là `O(d)` node mới, cộng chi phí xử lý collision node nếu có. Cập nhật collision node có thể cần copy tuple chứa c leaf, tức `O(c)`.

| Thao tác | Chi phí điển hình | Trường hợp xấu do collision |
|---|---:|---:|
| get | `O(w/r)` | `O(w/r+c)` |
| set mới | `O(w/r)` node mới | `O(w/r+c)` |
| update value | `O(w/r)` node mới | `O(w/r+c)` |
| delete | `O(w/r)` node mới | `O(w/r+c)` |
| Duyệt toàn bộ | `O(n)` | `O(n)` |
| Bộ nhớ ban đầu | `O(n)` node | `O(n)` node |
| Bộ nhớ thêm mỗi phiên bản | Thường `O(w/r)` node | Có thể thêm `O(c)` khi copy collision node |

Hash một khóa dài hoặc tính equality trên khóa phức tạp có thể tốn thêm chi phí theo kích thước khóa. Phân tích trên giả định hash của khóa đã được tính trong thời gian hằng số hoặc tách riêng chi phí đó.

### 6.1. So với copy toàn bộ map

Nếu copy toàn bộ map có n phần tử cho mỗi lần cập nhật, chi phí tạo phiên bản là `O(n)` thời gian và bộ nhớ thêm. HAMT thường chỉ tạo lại một đường đi có độ sâu theo số nhóm bit của hash, tức `O(w/r)` node mới.

Đổi lại, HAMT có nhiều node và con trỏ hơn một mảng liên tục; lookup phải đi qua một số tầng và tính bitmap/popcount. Với map nhỏ hoặc cập nhật hiếm, một bản sao đơn giản có thể dễ hiểu và đủ nhanh. HAMT phát huy lợi thế khi map lớn, nhiều phiên bản cùng tồn tại và mỗi phiên bản chỉ khác một phần nhỏ.

## 7. Cài đặt Python tham khảo

Ví dụ sau triển khai HAMT bitmap-indexed với branching factor 32 và hash 64 bit. Node được khai báo frozen để không sửa tại chỗ. API set/delete trả về PersistentHashMap mới.

Cài đặt này nhằm minh họa các bất biến và structural sharing. Nó không phải thư viện production: không có dense array node, transient builder, serialization ổn định hay tối ưu cấp phát chuyên sâu. Khóa phải hashable và tuân theo hợp đồng Python: hai khóa bằng nhau phải có hash bằng nhau.

```python
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator


HASH_BITS = 64
HASH_MASK = (1 << HASH_BITS) - 1
BITS_PER_LEVEL = 5
BRANCHING = 1 << BITS_PER_LEVEL
SLOT_MASK = BRANCHING - 1
MISSING = object()


@dataclass(frozen=True, slots=True)
class Leaf:
    hash_code: int
    key: object
    value: object


@dataclass(frozen=True, slots=True)
class Collision:
    hash_code: int
    entries: tuple[Leaf, ...]


@dataclass(frozen=True, slots=True)
class BitmapNode:
    bitmap: int
    children: tuple[Node, ...]


Node = Leaf | Collision | BitmapNode
Terminal = Leaf | Collision


def hash_key(key: object) -> int:
    """Chuẩn hóa hash Python thành một mẫu 64 bit không dấu."""
    return hash(key) & HASH_MASK


def terminal_hash(node: Terminal) -> int:
    return node.hash_code


def merge_terminals(
    left: Terminal,
    right: Terminal,
    shift: int,
) -> BitmapNode:
    """Tạo nhánh chung cho hai terminal có hash khác nhau."""
    left_hash = terminal_hash(left)
    right_hash = terminal_hash(right)

    if left_hash == right_hash:
        raise ValueError("equal hashes must use a collision node")

    if shift >= HASH_BITS:
        raise RuntimeError("distinct 64-bit hashes were not separated")

    left_slot = (left_hash >> shift) & SLOT_MASK
    right_slot = (right_hash >> shift) & SLOT_MASK

    if left_slot == right_slot:
        child = merge_terminals(left, right, shift + BITS_PER_LEVEL)
        return BitmapNode(1 << left_slot, (child,))

    bitmap = (1 << left_slot) | (1 << right_slot)
    if left_slot < right_slot:
        children = (left, right)
    else:
        children = (right, left)

    return BitmapNode(bitmap, children)


def assoc(
    node: Node | None,
    shift: int,
    new_leaf: Leaf,
) -> tuple[Node, bool]:
    """Trả về (root mới, added); added cho biết khóa có mới hay không."""
    if node is None:
        return new_leaf, True

    if isinstance(node, Leaf):
        if node.hash_code == new_leaf.hash_code:
            if node.key == new_leaf.key:
                return new_leaf, False
            return Collision(
                node.hash_code,
                (node, new_leaf),
            ), True

        return merge_terminals(node, new_leaf, shift), True

    if isinstance(node, Collision):
        if node.hash_code != new_leaf.hash_code:
            return merge_terminals(node, new_leaf, shift), True

        for index, old_leaf in enumerate(node.entries):
            if old_leaf.key == new_leaf.key:
                entries = (
                    node.entries[:index]
                    + (new_leaf,)
                    + node.entries[index + 1:]
                )
                return Collision(node.hash_code, entries), False

        return Collision(
            node.hash_code,
            node.entries + (new_leaf,),
        ), True

    slot = (new_leaf.hash_code >> shift) & SLOT_MASK
    bit = 1 << slot
    position = (node.bitmap & (bit - 1)).bit_count()

    if (node.bitmap & bit) == 0:
        children = (
            node.children[:position]
            + (new_leaf,)
            + node.children[position:]
        )
        return BitmapNode(node.bitmap | bit, children), True

    child, added = assoc(
        node.children[position],
        shift + BITS_PER_LEVEL,
        new_leaf,
    )
    children = (
        node.children[:position]
        + (child,)
        + node.children[position + 1:]
    )
    return BitmapNode(node.bitmap, children), added


def find_leaf(
    node: Node | None,
    shift: int,
    hash_code: int,
    key: object,
) -> Leaf | object:
    while node is not None:
        if isinstance(node, Leaf):
            if node.hash_code == hash_code and node.key == key:
                return node
            return MISSING

        if isinstance(node, Collision):
            if node.hash_code != hash_code:
                return MISSING
            for leaf in node.entries:
                if leaf.key == key:
                    return leaf
            return MISSING

        slot = (hash_code >> shift) & SLOT_MASK
        bit = 1 << slot
        if (node.bitmap & bit) == 0:
            return MISSING

        position = (node.bitmap & (bit - 1)).bit_count()
        node = node.children[position]
        shift += BITS_PER_LEVEL

    return MISSING


def without(
    node: Node | None,
    shift: int,
    hash_code: int,
    key: object,
) -> tuple[Node | None, bool]:
    """Xóa một khóa, trả về (root mới, removed)."""
    if node is None:
        return None, False

    if isinstance(node, Leaf):
        if node.hash_code == hash_code and node.key == key:
            return None, True
        return node, False

    if isinstance(node, Collision):
        if node.hash_code != hash_code:
            return node, False

        entries = tuple(
            leaf for leaf in node.entries
            if leaf.key != key
        )
        if len(entries) == len(node.entries):
            return node, False
        if len(entries) == 0:
            return None, True
        if len(entries) == 1:
            return entries[0], True
        return Collision(node.hash_code, entries), True

    slot = (hash_code >> shift) & SLOT_MASK
    bit = 1 << slot
    if (node.bitmap & bit) == 0:
        return node, False

    position = (node.bitmap & (bit - 1)).bit_count()
    child, removed = without(
        node.children[position],
        shift + BITS_PER_LEVEL,
        hash_code,
        key,
    )
    if not removed:
        return node, False

    if child is None:
        children = (
            node.children[:position]
            + node.children[position + 1:]
        )
        bitmap = node.bitmap & ~bit

        if not children:
            return None, True

        # Chỉ gộp terminal lên; bitmap child cần giữ đúng độ sâu.
        if len(children) == 1 and isinstance(
            children[0], (Leaf, Collision)
        ):
            return children[0], True

        return BitmapNode(bitmap, children), True

    children = (
        node.children[:position]
        + (child,)
        + node.children[position + 1:]
    )
    return BitmapNode(node.bitmap, children), True


def iter_leaves(node: Node | None) -> Iterator[Leaf]:
    if node is None:
        return
    if isinstance(node, Leaf):
        yield node
        return
    if isinstance(node, Collision):
        yield from node.entries
        return
    for child in node.children:
        yield from iter_leaves(child)


@dataclass(frozen=True, slots=True)
class PersistentHashMap:
    root: Node | None = None
    size: int = 0

    def get(self, key: object, default: object = None) -> object:
        leaf = find_leaf(self.root, 0, hash_key(key), key)
        if leaf is MISSING:
            return default
        return leaf.value

    def __getitem__(self, key: object) -> object:
        leaf = find_leaf(self.root, 0, hash_key(key), key)
        if leaf is MISSING:
            raise KeyError(key)
        return leaf.value

    def __contains__(self, key: object) -> bool:
        return find_leaf(
            self.root, 0, hash_key(key), key
        ) is not MISSING

    def __len__(self) -> int:
        return self.size

    def set(self, key: object, value: object) -> PersistentHashMap:
        leaf = Leaf(hash_key(key), key, value)
        root, added = assoc(self.root, 0, leaf)
        return PersistentHashMap(
            root=root,
            size=self.size + int(added),
        )

    def delete(self, key: object) -> PersistentHashMap:
        root, removed = without(
            self.root, 0, hash_key(key), key
        )
        if not removed:
            return self
        return PersistentHashMap(
            root=root,
            size=self.size - 1,
        )

    def items(self) -> Iterator[tuple[object, object]]:
        for leaf in iter_leaves(self.root):
            yield leaf.key, leaf.value


# Tạo nhiều phiên bản mà không sửa phiên bản trước.
empty = PersistentHashMap()
v1 = empty.set("language", "vi")
v2 = v1.set("topic", "HAMT")
v3 = v2.set("language", "en")
v4 = v3.delete("topic")

assert len(empty) == 0
assert v1["language"] == "vi"
assert v2["language"] == "vi"
assert v3["language"] == "en"
assert "topic" not in v4
assert v2["topic"] == "HAMT"
```

### 7.1. Đọc công thức bitmap

Ở bitmap node, `bit=1 << slot` đánh dấu child tại slot đó. Nếu bit đã bật, vị trí child trong tuple gọn là:

`position=popcount(bitmap AND (bit-1))`.

Phần `bit-1` có tất cả bit thấp hơn slot hiện tại được bật. AND với bitmap giữ lại những child nằm trước slot; popcount đếm chúng để tính vị trí trong tuple.

### 7.2. Vì sao set trả về root mới?

Hàm assoc không gán lại field của node cũ. Nó tạo leaf hoặc bitmap node mới, rồi trả dần các node cha mới khi đệ quy quay lui. Những child không nằm trên đường cập nhật được chép tham chiếu vào tuple mới, nên vẫn dùng chung node cũ.

### 7.3. Collision node trong code

Nếu hai khóa có cùng hash 64 bit nhưng không bằng nhau, code tạo Collision. Lookup trong node đó so sánh từng khóa. Đây là xử lý cần thiết để hash collision không làm hai khóa khác nhau ghi đè lên nhau.

Nếu khóa bằng nhau, hợp đồng hash của Python yêu cầu hash bằng nhau; assoc thay leaf cũ bằng leaf mới và không tăng size. Nếu khóa khác nhau nhưng hash giống nhau, assoc thêm leaf vào collision và tăng size.

### 7.4. Giới hạn của ví dụ Python

- Hash được chuẩn hóa về 64 bit trong tiến trình hiện tại. Hash của một số kiểu như string có thể được randomize giữa các tiến trình; không dùng trực tiếp hash này làm định dạng lưu trữ ổn định qua lần chạy.
- Key phải hashable và không được thay đổi trạng thái ảnh hưởng tới hash/equality trong khi đang nằm trong map.
- Value mutable vẫn có thể thay đổi qua alias. Cấu trúc map persistent không tự tạo deep copy.
- Code chỉ dùng bitmap node; thư viện thực tế có thể thêm dense node, transient update, tối ưu collision và quản lý bộ nhớ chuyên biệt.
- Tuple con được tạo mới khi cập nhật node; với branching factor 32, số tham chiếu copy ở mỗi tầng bị chặn bởi 32.

## 8. Bất biến và lập luận tính đúng đắn

Một HAMT cần duy trì các bất biến sau:

1. Mỗi leaf nằm ở đúng đường đi được xác định bởi các nhóm bit của hash khóa.
2. Bitmap có bit bật khi và chỉ khi child tương ứng hiện diện trong tuple gọn.
3. Các child trong tuple được sắp theo slot tăng dần.
4. Collision node chỉ chứa leaf có cùng hash đầy đủ.
5. Mỗi node đã công bố không bị sửa tại chỗ.
6. Mọi root đại diện cho một phiên bản hợp lệ và độc lập về mặt cấu trúc.

### 8.1. Lookup đúng

Lookup tính cùng hash và cùng chuỗi slot như insert. Bitmap và tuple con ánh xạ nhất quán từ slot tới child. Vì insert chỉ đặt leaf ở một vị trí được tạo từ chính hash đó, lookup đi theo đúng đường và tới leaf hoặc collision node chứa khóa.

Cuối cùng, so sánh khóa gốc phân biệt các khóa khác nhau có cùng hash. Do đó hash collision không gây trả nhầm value, miễn là equality và hash của khóa tuân theo hợp đồng.

### 8.2. Set giữ phiên bản cũ

Set tạo leaf mới và tạo lại các node trên đường đi. Nó không thay đổi bitmap hay tuple con của node cũ. Các nhánh khác được tham chiếu lại nhưng không bị sửa. Vì vậy, root cũ tiếp tục mô tả map trước cập nhật, còn root mới mô tả map sau cập nhật.

### 8.3. Delete giữ ánh xạ còn lại

Delete chỉ bỏ leaf khớp cả hash và key. Khi xóa child, bitmap tắt đúng bit và tuple loại đúng phần tử tại vị trí popcount. Nếu node còn child, thứ tự slot và child vẫn nhất quán. Nếu node rỗng, trạng thái rỗng được truyền lên cha. Nếu node còn một terminal child, terminal có thể được gộp lên vì leaf/collision không phụ thuộc độ sâu.

Bitmap child đơn lẻ không được gộp tùy tiện vì nó cần được đọc bằng nhóm bit của tầng tiếp theo. Quy tắc này giữ cho lookup sau delete dùng đúng độ lệch bit.

## 9. Collision, chất lượng hash và bảo mật

HAMT giải quyết collision chính xác bằng cách lưu khóa gốc và so sánh equality. Tuy vậy, collision vẫn ảnh hưởng hiệu năng.

Nếu nhiều khóa có cùng hash đầy đủ, chúng nằm trong cùng collision node. Lookup phải quét các leaf cho tới khi tìm thấy khóa hoặc hết danh sách. Trường hợp xấu nhất, nếu n khóa có cùng hash, một lookup có thể tốn `O(n)`.

Hash cần phân bố tốt trên các nhóm bit được dùng ở từng tầng. Nếu các bit thấp hoặc một số nhóm bit có phân bố lệch, trie có thể tạo các nhánh dài chung và nhiều collision cục bộ. Với đầu vào do đối thủ kiểm soát, nên dùng hash có khả năng chống tấn công hoặc cơ chế giới hạn tài nguyên phù hợp với môi trường.

Cần phân biệt hai vấn đề:

- Collision không làm sai kết quả nếu leaf vẫn giữ key và lookup kiểm tra equality.
- Collision có thể làm giảm hiệu năng và tăng chi phí copy collision node khi cập nhật.

HAMT là map chính xác, không phải probabilistic filter. Nó không trả false positive chỉ vì hash trùng; nó dùng hash để tìm vùng ứng viên rồi xác nhận bằng khóa gốc.

## 10. So sánh HAMT với các lựa chọn khác

| Cấu trúc | Tra cứu | Cập nhật | Phiên bản cũ | Điểm mạnh |
|---|---:|---:|---|---|
| Hash table mutable | Kỳ vọng `O(1)` | Kỳ vọng `O(1)` tại chỗ | Không giữ tự nhiên | Đơn giản, thường nhanh |
| Copy toàn bộ hash map | Theo map gốc | `O(n)` để tạo bản sao | Có | Dễ triển khai snapshot nhỏ |
| HAMT persistent | `O(w/r+c)` | `O(w/r+c)` node/chi phí collision | Có, structural sharing | Nhiều phiên bản với ít copy |
| Balanced search tree persistent | `O(log n)` | `O(log n)` node mới | Có | Duyệt có thứ tự, range query |
| Read-only view | Theo cấu trúc nền | Owner vẫn có thể cập nhật | Không đảm bảo snapshot | Giới hạn quyền ghi qua API |

HAMT phù hợp với map cần tra cứu theo khóa, cập nhật theo phiên bản và chia sẻ snapshot. Nếu cần thứ tự khóa hoặc range query, persistent balanced tree thường tự nhiên hơn. Nếu chỉ cần một map mutable và không giữ lịch sử, hash table thông thường có thể ít overhead hơn.

## 11. Khi nào nên dùng HAMT?

Cân nhắc HAMT khi:

- Ứng dụng giữ nhiều phiên bản của một map lớn.
- Mỗi lần cập nhật chỉ thay một số ít khóa.
- Nhiều reader cần tiếp tục đọc snapshot cũ.
- Muốn undo/redo hoặc lưu lịch sử trạng thái.
- Cần cấu trúc map chính xác với structural sharing.
- Có thể chấp nhận lookup qua một số tầng hash trie và overhead node.

Không nên chọn HAMT chỉ vì từ “immutable” nghe an toàn hơn. Nếu map nhỏ, một bản copy đơn giản dễ hiểu và đủ nhanh. Nếu cần sắp xếp khóa hoặc truy vấn khoảng, hãy cân nhắc cây có thứ tự. Nếu value mutable và nhiều alias có thể sửa, cần xử lý payload riêng để đạt snapshot sâu.

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Sửa node cũ khi set | Các phiên bản cũ bị thay đổi | Tạo node mới trên đường đi |
| Dùng hash mà không so key | Hai khóa collision bị coi là một | Leaf giữ key gốc và lookup kiểm tra equality |
| Tính slot từ cùng một nhóm bit ở mọi tầng | Nhiều hash không được phân tách | Tăng shift theo số bit mỗi tầng |
| Sai thứ tự child so với bitmap | Lookup đi tới nhầm child | Dùng popcount để tính vị trí và giữ thứ tự slot |
| Gộp bitmap child lên sai tầng sau delete | Đọc nhầm nhóm bit | Chỉ gộp terminal an toàn hoặc giữ độ sâu |
| Quên giảm size khi delete | Bộ đếm phần tử sai | Chỉ giảm khi tìm và xóa được key |
| Coi map persistent là deep immutable | Value mutable vẫn đổi qua alias | Dùng payload bất biến hoặc copy theo hợp đồng |
| Giữ mọi root vô thời hạn | Node cũ không được thu hồi, bộ nhớ tăng | Đặt chính sách vòng đời snapshot |
| Cho rằng iteration có thứ tự khóa | Kết quả phụ thuộc đường đi hash | Dùng cấu trúc có thứ tự nếu cần sort/range |
| Dùng hash không ổn định để serialize root | Không thể tái dựng đường trie ở tiến trình khác | Định nghĩa hash ổn định và định dạng serialization riêng |

## 13. Bài tập tự luyện và gợi ý

**Bài 1 — Persistence.** Một map có `M0={"x":1}`. Sau `M1=M0.set("x",2)`, giá trị của x trong M0 và M1 là gì?

*Gợi ý:* M0 vẫn là 1; M1 là 2.

**Bài 2 — Structural sharing.** Vì sao HAMT không cần copy mọi nhánh khi thay một value?

*Gợi ý:* Chỉ node trên đường từ root tới leaf thay đổi; các nhánh khác bất biến nên được chia sẻ.

**Bài 3 — Branching factor.** Nếu mỗi tầng dùng 5 bit hash, mỗi node có tối đa bao nhiêu slot?

*Gợi ý:* `2^5=32` slot.

**Bài 4 — Độ sâu.** Hash có 64 bit, mỗi tầng dùng 5 bit. Cần tối đa bao nhiêu tầng?

*Gợi ý:* `ceil(64/5)=13`.

**Bài 5 — Bitmap.** Bitmap bật các slot 1, 4 và 7. Child ở slot 7 có vị trí bao nhiêu trong tuple gọn?

*Gợi ý:* Hai bit bật đứng trước slot 7, nên vị trí là 2 nếu đánh chỉ số từ 0.

**Bài 6 — Collision.** Hai khóa khác nhau có cùng hash đầy đủ. Vì sao HAMT vẫn trả đúng value?

*Gợi ý:* Collision node giữ từng key/value; lookup so sánh key gốc chứ không chỉ so hash.

**Bài 7 — Hash quality.** Nếu nhiều khóa có cùng hash, chi phí lookup thay đổi thế nào?

*Gợi ý:* Lookup phải quét collision node; worst case có thể O(n).

**Bài 8 — Delete.** Vì sao không thể luôn gộp bitmap child đơn lẻ lên cha sau khi xóa?

*Gợi ý:* Bitmap child phụ thuộc độ sâu và nhóm bit của tầng tiếp theo; gộp làm lệch shift.

**Bài 9 — Value mutable.** Map persistent lưu một list làm value. Một alias append vào list. Các phiên bản có thể quan sát điều gì?

*Gợi ý:* Cả hai có thể thấy list đã đổi vì payload được chia sẻ dù node map bất biến.

**Bài 10 — So sánh copy.** Với map n phần tử, copy toàn bộ mỗi lần cập nhật tốn gì so với HAMT?

*Gợi ý:* Copy toàn bộ thường O(n); HAMT thường tạo lại O(w/r) node trên đường đi.

**Bài 11 — Ordered query.** Vì sao HAMT không phải lựa chọn tự nhiên cho predecessor?

*Gợi ý:* Nhánh dựa trên hash chứ không theo thứ tự khóa.

**Bài 12 — Read-only view.** Một wrapper chỉ đọc quanh hash map mutable có đảm bảo snapshot không?

*Gợi ý:* Không; owner vẫn có thể sửa map nền và view live có thể thấy thay đổi.

**Bài 13 — Size.** Khi set một khóa đã có, size của map mới thay đổi thế nào?

*Gợi ý:* Không đổi; chỉ value được thay trong phiên bản mới.

**Bài 14 — Bộ nhớ phiên bản.** Vì sao giữ quá nhiều root cũ có thể làm bộ nhớ tăng?

*Gợi ý:* Những node chỉ còn được phiên bản cũ tham chiếu vẫn chưa thể thu hồi.

**Bài 15 — Chọn cấu trúc.** Một ứng dụng cần lưu nhiều snapshot cấu hình lớn, mỗi snapshot chỉ khác vài khóa. Nên cân nhắc cấu trúc nào?

*Gợi ý:* HAMT persistent có thể tiết kiệm nhờ structural sharing; cần đo thêm overhead và đảm bảo payload bất biến.

---

**Điểm cần nắm:** HAMT là trie dẫn đường bằng các nhóm bit của hash để triển khai map bất biến. Bitmap-indexed node lưu gọn các nhánh đang có; popcount ánh xạ slot sang vị trí child. Leaf giữ khóa gốc để xử lý collision chính xác, còn collision node chứa nhiều khóa có cùng hash. Set và delete tạo lại đường đi từ root tới mục thay đổi, giữ nguyên các nhánh khác bằng structural sharing. Với hash w bit và r bit mỗi tầng, độ sâu tối đa là ceil(w/r); chi phí thường theo số tầng, cộng chi phí collision. HAMT hữu ích khi cần nhiều phiên bản map ổn định, nhưng payload mutable, hash kém phân bố và giữ quá nhiều root cũ vẫn có thể gây lỗi hoặc tăng chi phí.
