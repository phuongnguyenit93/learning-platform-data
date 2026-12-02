# B+-tree và việc lưu bản ghi ở tầng lá

Một chỉ mục cơ sở dữ liệu có thể chứa hàng triệu khóa. Nếu dùng cây tìm kiếm nhị phân, một nút chỉ có tối đa hai nhánh; ngay cả khi cây cân bằng, đường tìm kiếm vẫn có nhiều mức. **B-tree** và **B+-tree** giảm số mức bằng cách cho mỗi nút chứa nhiều khóa phân cách và nhiều con trỏ. B+-tree còn tổ chức dữ liệu theo một nguyên tắc quan trọng: **các bản ghi hoặc tham chiếu tới bản ghi nằm ở tầng lá**, còn các nút trong chủ yếu giữ khóa phân cách để định tuyến.

Thiết kế này phù hợp với lưu trữ theo trang (*page*) hoặc khối (*block*). Một lần đọc trang đĩa/SSD có chi phí đáng kể; vì vậy ta muốn mỗi trang chỉ mục chứa được nhiều khóa và giảm số lần phải đọc trang để tìm bản ghi. Các lá còn được liên kết theo thứ tự khóa, giúp truy vấn khoảng và quét tuần tự hiệu quả.

Bài thuộc chương **Cây nhiều nhánh** trong học phần cấu trúc dữ liệu. Ta sẽ xem cấu trúc nút trong và lá, bất biến cân bằng, quy ước khóa phân cách, đường tìm kiếm, liên kết lá, thao tác split/merge, chi phí I/O và cách B+-tree khác B-tree.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao B+-tree dùng nút nhiều nhánh để giảm chiều cao và số lần đọc trang.
- Phân biệt **khóa phân cách** trong nút trong với **khóa và bản ghi** ở nút lá.
- Mô tả bất biến: khóa trong nút được sắp xếp, miền khóa của từng con không chồng lấn sai, mọi lá cùng độ sâu.
- Theo dấu phép tìm kiếm bằng một quy ước separator nhất quán.
- Giải thích vai trò của liên kết lá trong truy vấn khoảng và quét tuần tự.
- Mô tả split khi chèn, borrow/merge khi xóa và cách cập nhật khóa phân cách.
- Phân tích chi phí theo số trang I/O, fanout, dung lượng lá và số bản ghi trả về.
- Nhận biết chính sách khóa trùng và phân biệt lưu bản ghi đầy đủ với lưu con trỏ tới bản ghi.

## 1. Vì sao cần cây nhiều nhánh cho lưu trữ ngoài bộ nhớ?

Trong RAM, đọc một con trỏ thường rẻ hơn nhiều so với đọc một trang từ thiết bị lưu trữ. Khi dữ liệu lớn hơn bộ nhớ, một thao tác tìm kiếm có thể phải đọc nhiều trang. Nếu mỗi nút chỉ có hai con, cây cần nhiều tầng; B+-tree tăng **fanout** — số con của một nút trong — để giảm số tầng.

Giả sử một nút chỉ mục vừa một trang và có thể chứa tối đa F con trỏ. Với một cây cân bằng có fanout trung bình lớn, số nút ở mỗi tầng tăng theo cấp số nhân:

\[
1,\ F,\ F^2,\ F^3,\ldots
\]

Do đó, số tầng cần thiết để định tuyến tới một trong n khóa xấp xỉ:

\[
h=O(\log_F n).
\]

Ở đây F là fanout, không phải số khóa trong toàn bộ cây. Trong một trang, mỗi khóa phân cách đi cùng con trỏ nên số khóa thường ít hơn số con trỏ một đơn vị.

### Ví dụ trực giác

~~~text
BST nhị phân:             B+-tree nhiều nhánh:

        40                         [20 | 40 | 60]
       /  \                      /    |    |    \
     20    60                 [10]  [30]  [50]  [70]
    / \   / \
  ...   ...                 Mỗi nút trong có thể định tuyến
                            tới nhiều trang con.
~~~

Hình minh họa chỉ so sánh fanout. Trong B+-tree thực tế, các nút lá chứa nhiều khóa và bản ghi hơn một nút đơn trong sơ đồ; cây có thể có hàng trăm con trỏ ở một nút nếu kích thước trang và kích thước khóa cho phép.

## 2. Cấu trúc tổng thể của B+-tree

Một B+-tree có ba thành phần chính:

1. **Nút gốc (root):** điểm bắt đầu của mọi thao tác tìm kiếm. Khi cây chỉ có một trang lá, trang đó đồng thời là gốc.
2. **Nút trong (internal node):** chứa các khóa phân cách (*separator keys*) và con trỏ tới các nút con. Chúng giúp chọn đúng khoảng khóa.
3. **Nút lá (leaf):** chứa các khóa dữ liệu cùng bản ghi hoặc tham chiếu tới bản ghi. Các lá thường được nối với nhau theo thứ tự khóa.

~~~mermaid
flowchart TD
    R["Root / internal page<br/>separators: 30 | 50 | 70"]
    R --> L1["Leaf: 10, 20"]
    R --> L2["Leaf: 30, 40"]
    R --> L3["Leaf: 50, 60"]
    R --> L4["Leaf: 70, 80"]
    L1 -. "next" .-> L2
    L2 -. "next" .-> L3
    L3 -. "next" .-> L4
~~~

Trong hình, gốc có ba khóa phân cách và bốn con trỏ. Các lá chứa các khóa dữ liệu. Liên kết nét đứt là con trỏ sang lá kế tiếp, dùng để quét khóa tăng dần.

### Bản ghi nằm ở đâu?

Trong cách tổ chức B+-tree phổ biến:

- Nút trong chỉ giữ **separator** và con trỏ con.
- Lá giữ **entry dữ liệu**: khóa cùng giá trị/bản ghi, hoặc khóa cùng địa chỉ/ID của bản ghi ở trang dữ liệu khác.
- Một khóa có thể xuất hiện ở cả tầng trong và tầng lá: bản sao ở nút trong chỉ làm nhiệm vụ định tuyến; entry dữ liệu ở lá mới là nơi tìm bản ghi.

Điểm thứ ba rất quan trọng: **khóa phân cách không phải một bản ghi dữ liệu thứ hai**. Nó có thể là bản sao của khóa nhỏ nhất trong cây con bên phải, nhưng nội dung bản ghi được quản lý ở tầng lá.

## 3. Bất biến của B+-tree

Chi tiết về số khóa tối thiểu/tối đa phụ thuộc cách định nghĩa *order*, *degree*, kích thước trang và chính sách lấp đầy của từng implementation. Để tránh nhầm quy ước, bài này dùng ký hiệu:

- F: số con trỏ con tối đa của một nút trong.
- F−1: số khóa phân cách tối đa trong một nút trong.
- L: số entry dữ liệu tối đa trong một lá.

Các bất biến cấu trúc cốt lõi:

1. **Khóa được sắp tăng dần** trong mỗi nút trong và mỗi lá.
2. **Miền khóa của con** tuân theo các separator của cha.
3. **Mọi lá nằm cùng độ sâu**, nên đường đi từ gốc tới bất kỳ lá nào có cùng số mức.
4. **Nút không phải gốc phải đạt mức occupancy tối thiểu** theo quy tắc của biến thể; khi thiếu entry/con trỏ sau xóa, cần borrow hoặc merge.
5. **Nút gốc có quy tắc ngoại lệ** về occupancy; nếu gốc trong chỉ còn một con, có thể rút gọn chiều cao bằng cách cho con đó làm gốc.
6. **Các lá liên kết theo thứ tự khóa**, nếu implementation hỗ trợ range scan qua leaf chain.
7. **Bản ghi/record reference nằm ở lá**; nút trong giữ thông tin định tuyến.

### Vì sao cần quy định occupancy?

Nếu một nút có thể chứa một khóa nhưng không có giới hạn tối thiểu, cây có thể rất thưa, làm tăng chiều cao và lãng phí trang. Occupancy tối thiểu giúp bảo đảm mỗi nút trong có đủ con để fanout trung bình không suy giảm quá mức.

Không nên áp dụng một công thức min-keys duy nhất cho mọi tài liệu B+-tree: một số sách định nghĩa order là số con tối đa, một số dùng số khóa tối đa, một số phân biệt capacity của internal page và leaf page. Hãy đọc hợp đồng của implementation trước khi tính ngưỡng split/merge.

## 4. Quy ước separator: khóa nhỏ nhất của cây con bên phải

Để theo dấu tìm kiếm nhất quán, bài này chọn quy ước:

> Mỗi separator s_i trong nút trong bằng **khóa nhỏ nhất của cây con bên phải tương ứng**.

Với các separator tăng dần s_1, s_2, ..., s_k, nút có k+1 cây con:

- C_0 chứa khóa nhỏ hơn s_1.
- C_1 chứa khóa từ s_1 tới nhỏ hơn s_2.
- ...
- C_k chứa khóa lớn hơn hoặc bằng s_k.

Với các khóa duy nhất, các khoảng có thể viết:

\[
C_0: key<s_1
\]
\[
C_i: s_i\le key<s_{i+1}
\]
\[
C_k: key\ge s_k.
\]

Khi tìm key, ta chọn **con bên phải của separator bằng key**. Do đó, với mảng separator đã sắp tăng, vị trí con được chọn là:

\[
child\_index=upper\_bound(separators,key).
\]

Trong Python, thao tác này là `bisect_right`.

### Ví dụ

~~~text
Separators: [30, 50, 70]

Child 0: key < 30
Child 1: 30 <= key < 50
Child 2: 50 <= key < 70
Child 3: key >= 70
~~~

| Khóa cần tìm | Con được chọn | Lý do |
|---:|---:|---|
| 12 | 0 | Nhỏ hơn 30 |
| 30 | 1 | Bằng separator 30 nên đi phải |
| 42 | 1 | Nằm giữa 30 và 50 |
| 50 | 2 | Bằng separator 50 nên đi phải |
| 69 | 2 | Nằm giữa 50 và 70 |
| 70 | 3 | Bằng separator 70 nên đi phải |
| 91 | 3 | Lớn hơn 70 |

**Quy ước separator quyết định phép so sánh ở biên.** Một số implementation lưu khóa lớn nhất của con bên trái và dùng quy tắc khác; không được lấy bisect_left hay bisect_right tùy ý mà không khớp với invariant của cây.

## 5. Nút lá lưu bản ghi hoặc tham chiếu bản ghi

Một entry ở lá có thể có dạng:

~~~text
(key, record)
(key, record_id)
(key, page_id, slot_id)
~~~

Tùy cách lưu:

- **Clustered/primary index:** lá có thể chứa toàn bộ hàng hoặc phần lớn dữ liệu hàng, sắp theo khóa chỉ mục.
- **Secondary/non-clustered index:** lá thường chứa khóa chỉ mục cùng RID/row ID hoặc con trỏ tới vị trí bản ghi ở trang dữ liệu.
- **Key-value store:** lá có thể chứa khóa và payload/value trực tiếp.

Nút trong không cần mang payload của bản ghi; nó chỉ cần separator và con trỏ con để đưa tìm kiếm tới đúng lá. Nhờ đó một trang trong có thể chứa nhiều separator hơn nếu không phải dành chỗ cho record lớn.

### Phân biệt khóa lặp và bản ghi lặp

Có thể có nhiều bản ghi cùng một khóa tìm kiếm, ví dụ nhiều người có cùng họ tên hoặc nhiều giao dịch cùng timestamp. Cần một chính sách rõ ràng:

1. Lưu tất cả bản ghi cùng khóa trong một bucket/list ở entry lá.
2. Dùng khóa ghép (search_key, unique_id) để tạo thứ tự duy nhất.
3. Cho phép nhiều entry có cùng search_key và định nghĩa rõ cách tìm bản ghi đầu tiên, cuối cùng và quét toàn bộ bản ghi bằng khóa đó.

Nếu khóa trùng có thể nằm qua ranh giới hai lá, thuật toán tìm kiếm phải định tuyến tới vị trí đầu tiên có thể chứa khóa trùng rồi quét tiếp. Không thể mặc định phép bisect_right ở mọi separator sẽ tìm được **bản ghi trùng đầu tiên**. Ví dụ mã sau giả định khóa duy nhất.

## 6. Liên kết các lá: lý do B+-tree quét khoảng tốt

Các lá thường được nối theo thứ tự khóa:

~~~text
[10, 20] -> [30, 40] -> [50, 60] -> [70, 80] -> None
~~~

Khi tìm một khoảng, ví dụ tất cả khóa từ 25 tới 65:

1. Tìm lá đầu tiên có thể chứa khóa 25 bằng một lần đi từ root.
2. Trong lá, tìm vị trí đầu tiên có khóa >= 25.
3. Đọc lần lượt các entry trong lá.
4. Khi hết lá, theo con trỏ next_leaf sang lá kế tiếp.
5. Dừng khi gặp khóa > 65 hoặc hết lá.

Không cần quay lại root cho từng entry hoặc từng lá tiếp theo.

~~~mermaid
flowchart LR
    Q["Range [25, 65]"] --> S["Search root -> leaf chứa vị trí 25"]
    S --> A["Leaf: 30, 40"]
    A --> B["next_leaf"]
    B --> C["Leaf: 50, 60"]
    C --> D["Dừng trước 70"]
~~~

### Chi phí truy vấn khoảng

Gọi:

- h là số mức từ root tới leaf đầu tiên.
- L là số entry tối đa trong một lá.
- r là số bản ghi kết quả.
- P_r là số trang lá phải đọc để trả kết quả.

Một range scan thường tốn:

- O(log_F n) lần đọc trang để tới lá đầu tiên.
- O(P_r) lần đọc trang lá để quét phần kết quả.
- O(r) công việc xử lý entry được trả về.

Nếu các lá được lấp tương đối đầy và kết quả nằm liên tục, P_r xấp xỉ O(1 + r/L). Đây là lý do leaf chain hữu ích cho truy vấn BETWEEN, prefix/range theo thứ tự và quét tuần tự.

Nếu chỉ lưu con trỏ lá kế tiếp một chiều, quét tiến thuận tiện; nếu cần quét ngược, implementation có thể lưu thêm prev_leaf hoặc dùng cursor/parent navigation. Không phải mọi B+-tree đều bắt buộc dùng danh sách liên kết hai chiều.

## 7. Mô hình trang và fanout

Giả sử một trang chỉ mục có dung lượng B byte. Một nút trong cần lưu:

- Header và metadata.
- F con trỏ trang con, mỗi con trỏ tốn P byte.
- F−1 separator, mỗi separator trung bình K byte.

Ước lượng dung lượng:

\[
H + F\cdot P + (F-1)\cdot K \le B,
\]

trong đó H là overhead header. Đây chỉ là mô hình đơn giản; thực tế còn có slot directory, prefix compression, alignment, variable-length key, checksum, page ID và metadata concurrency.

Với fanout lớn, chiều cao thấp. Ví dụ nếu fanout hiệu dụng là 200, một cây có hàng chục triệu khóa có thể chỉ cần vài tầng internal/leaf. Số chính xác phụ thuộc occupancy và kích thước khóa.

### Internal page và leaf page có capacity khác nhau

Nút trong chủ yếu lưu separator và child pointer. Lá lưu key cùng record hoặc record reference; payload có thể lớn hơn separator. Vì vậy implementation thường có capacity lá L khác capacity internal F−1.

Không nên dùng một con số order duy nhất để suy ra chính xác số record trên lá nếu chưa biết layout trang và loại entry.

## 8. Cài đặt Python học tập: nút trong và nút lá

Ví dụ sau minh họa cấu trúc và thao tác tìm kiếm/range scan trên một cây nhỏ đã được dựng sẵn. Nó dùng quy ước separator là **khóa nhỏ nhất của con bên phải**, khóa dữ liệu duy nhất, và danh sách lá liên kết một chiều.

~~~python
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass


@dataclass
class Leaf:
    keys: list[int]
    records: list[str]
    next_leaf: Leaf | None = None

    def __post_init__(self) -> None:
        if self.keys != sorted(self.keys):
            raise ValueError("Khóa trong lá phải tăng dần")
        if len(self.keys) != len(self.records):
            raise ValueError("Mỗi khóa phải có một record")


@dataclass
class Internal:
    separators: list[int]
    children: list[Internal | Leaf]

    def __post_init__(self) -> None:
        if self.separators != sorted(self.separators):
            raise ValueError("Separator phải tăng dần")
        if len(self.children) != len(self.separators) + 1:
            raise ValueError("Số con phải bằng số separator + 1")


Node = Internal | Leaf


def find_leaf(root: Node, key: int) -> Leaf:
    node = root

    while isinstance(node, Internal):
        # Separator = min key của child bên phải.
        # Bằng separator thì chọn child bên phải.
        index = bisect_right(node.separators, key)
        node = node.children[index]

    return node


def find_record(root: Node, key: int) -> str | None:
    leaf = find_leaf(root, key)
    index = bisect_left(leaf.keys, key)

    if index < len(leaf.keys) and leaf.keys[index] == key:
        return leaf.records[index]
    return None


def range_records(root: Node, low: int, high: int) -> list[tuple[int, str]]:
    if low > high:
        return []

    leaf = find_leaf(root, low)
    index = bisect_left(leaf.keys, low)
    result: list[tuple[int, str]] = []

    while leaf is not None:
        while index < len(leaf.keys):
            key = leaf.keys[index]
            if key > high:
                return result
            result.append((key, leaf.records[index]))
            index += 1

        leaf = leaf.next_leaf
        index = 0

    return result


leaf0 = Leaf([10, 20], ["r10", "r20"])
leaf1 = Leaf([30, 40], ["r30", "r40"])
leaf2 = Leaf([50, 60], ["r50", "r60"])
leaf3 = Leaf([70, 80], ["r70", "r80"])

leaf0.next_leaf = leaf1
leaf1.next_leaf = leaf2
leaf2.next_leaf = leaf3

root = Internal(
    separators=[30, 50, 70],
    children=[leaf0, leaf1, leaf2, leaf3],
)

assert find_record(root, 50) == "r50"
assert find_record(root, 62) is None
assert find_record(root, 10) == "r10"
assert range_records(root, 25, 65) == [
    (30, "r30"),
    (40, "r40"),
    (50, "r50"),
    (60, "r60"),
]
~~~

### Đọc mã theo bất biến

- Internal có k separator và k+1 con.
- Leaf có danh sách khóa tăng dần, mỗi khóa đi với một record.
- find_leaf dùng `bisect_right`: nếu khóa bằng separator, chọn con bên phải.
- find_record dùng `bisect_left` trong lá để tìm chính xác khóa.
- range_records tìm lá bắt đầu một lần, rồi theo next_leaf tới khi vượt cận trên.

Đây là **mô hình học tập**, chưa phải implementation B+-tree hoàn chỉnh. Nó không chèn/xóa, không xử lý duplicate key, không chia/ghép trang, không khóa đồng thời và không ghi trang ra đĩa. Trong hệ thống thật, một trang có thể được nạp vào buffer pool, pin trong lúc thao tác và đánh dấu dirty khi cập nhật.

## 9. Chèn: split lá và đẩy separator lên cha

Khi chèn một entry vào lá còn chỗ, ta chèn theo thứ tự khóa. Nếu lá vượt capacity L, cần **split**:

1. Chia các entry thành hai nhóm theo thứ tự.
2. Giữ một nhóm trong lá cũ, tạo lá mới cho nhóm còn lại.
3. Nối lại next_leaf để thứ tự lá không bị đứt.
4. Đưa separator lên cha. Theo quy ước bài này, separator được đẩy lên là **khóa nhỏ nhất của lá mới bên phải**.
5. Nếu cha vượt capacity, split internal node và tiếp tục đẩy separator lên.
6. Nếu gốc bị split, tạo gốc mới với hai con; chiều cao tăng một mức.

~~~text
Trước split lá (capacity 3):
Leaf: [10 | 20 | 30 | 40]   <- tạm vượt capacity

Sau split:
Leaf cũ: [10 | 20] -> Leaf mới: [30 | 40]

Separator đưa lên cha: 30
~~~

Trong ví dụ này, 30 vẫn nằm trong lá mới; separator ở cha là bản sao dùng để định tuyến. Bản ghi của khóa 30 vẫn ở lá.

### Split internal node khác split leaf

- **Split leaf:** chia các entry dữ liệu; separator được sao chép lên cha nhưng entry vẫn nằm ở lá.
- **Split internal:** chia các separator và con trỏ; một separator trung tâm được đẩy lên cha để phân tách hai node mới. Separator trung tâm có thể không còn nằm trong internal child sau khi split.
- **Split root:** tạo một root mới; chỉ trường hợp này làm chiều cao tăng.

Chi tiết chia đôi, chọn phần tử giữa và ngưỡng capacity phụ thuộc implementation, nhưng bất biến separator và mọi lá cùng độ sâu phải được giữ.

## 10. Xóa: borrow, merge và cập nhật separator

Khi xóa entry ở lá, nếu lá vẫn đạt occupancy tối thiểu thì chỉ cần cập nhật entry và có thể cập nhật separator nếu khóa nhỏ nhất của lá thay đổi.

Nếu lá thiếu entry:

1. Thử **borrow/redistribute** từ lá anh em cùng cha có nhiều entry hơn mức tối thiểu.
2. Khi mượn, chuyển entry theo thứ tự và cập nhật separator ở cha.
3. Nếu không thể mượn, **merge** hai lá kề nhau thành một lá; cập nhật liên kết next_leaf.
4. Xóa separator và con trỏ tương ứng ở cha.
5. Nếu cha bị thiếu con trỏ, tiếp tục borrow/merge ở tầng internal.
6. Nếu root internal chỉ còn một con, cho con đó làm root mới và giảm chiều cao một mức.

~~~text
Borrow:
Leaf trái: [10 | 20 | 30]    Leaf phải: [40]
             |                            |
        Chuyển entry phù hợp qua ranh giới,
        cập nhật separator ở cha.

Merge:
Leaf trái: [10 | 20] -> Leaf phải: [30]
                 gộp thành [10 | 20 | 30]
                 bỏ một separator ở cha
~~~

Hình borrow chỉ nêu ý tưởng; hướng chuyển entry phụ thuộc lá nào thiếu và lá anh em nào có dư. Không được di chuyển một entry mà quên cập nhật separator, nếu không tìm kiếm có thể đi nhầm lá.

## 11. Độ phức tạp: tách CPU và I/O

B+-tree thường được đánh giá theo **số lần đọc/ghi trang**, không chỉ số phép so sánh trong RAM.

Đặt:
- n: số entry dữ liệu.
- F: fanout tối đa/hiệu dụng của internal node.
- L: capacity của leaf.
- h: số mức từ root tới leaf.
- r: số record trong kết quả range scan.

| Thao tác | Chi phí CPU trong mô hình | Chi phí trang điển hình |
|---|---:|---:|
| Tìm một khóa | O(h log F + log L) nếu tìm nhị phân trong node | O(h) page reads |
| Chèn một khóa | O(h log F + log L), chưa tính split propagation | O(h) reads và số page writes khi split |
| Xóa một khóa | O(h log F + log L), chưa tính borrow/merge | O(h) reads và số page writes khi tái cân bằng |
| Quét khoảng r record | O(log F mỗi tầng + r) gần đúng | O(h + P_r), P_r là số lá cần đọc |
| Duyệt toàn bộ dữ liệu | Θ(n) | Θ(số trang lá) nếu quét tuần tự |

Nếu fanout hiệu dụng F lớn, số mức h xấp xỉ O(log_F n). Với một nút trong có tối đa F−1 separator, tìm nhánh có thể dùng binary search O(log F) CPU; một số implementation dùng linear search vì số khóa trong trang nhỏ hoặc vì tối ưu cache/vectorization.

**Không đồng nhất O(log_F n) page reads với O(log n) phép so sánh.** Một page read có thể chứa nhiều separator; CPU có thể thực hiện nhiều so sánh trong một trang đã ở RAM.

### Range scan

Nếu mỗi lá có L entry và các lá tương đối đầy, quét r entry cần khoảng O(1+r/L) trang lá sau khi tìm lá bắt đầu. Tổng page I/O gần:

\[
O(\log_F n + r/L)
\]

trong trường hợp quét tuần tự lý tưởng. Nếu dữ liệu phân mảnh, lá thưa hoặc phải đọc record ở trang dữ liệu riêng, số I/O thực tế cao hơn.

## 12. B+-tree khác B-tree như thế nào?

Cả B-tree và B+-tree đều là cây tìm kiếm nhiều nhánh, có nút chứa nhiều khóa và dùng occupancy để giữ chiều cao thấp. Khác biệt phổ biến:

| Khía cạnh | B-tree | B+-tree |
|---|---|---|
| Vị trí record | Có thể ở nút trong hoặc lá | Record/record reference tập trung ở lá |
| Khóa phân cách | Có thể đồng thời là khóa dữ liệu | Là bản sao định tuyến; entry dữ liệu ở lá |
| Tìm kiếm thành công | Có thể dừng ở nút trong | Thường đi tới lá để lấy entry |
| Liên kết lá | Không phải đặc điểm bắt buộc trong định nghĩa chung | Thường có, giúp range scan |
| Fanout internal | Bị ảnh hưởng bởi record lưu cùng khóa | Có thể lớn hơn vì chủ yếu lưu separator + child pointer |
| Quét toàn bộ theo thứ tự | Có thể cần traversal qua nhiều tầng | Có thể đi theo chuỗi lá tuần tự |

Một số sách dùng tên gọi và biến thể khác nhau; hãy dựa vào layout cụ thể. Điểm cốt lõi của B+-tree là **tất cả entry dữ liệu ở lá và nút trong dùng để định tuyến**.

### Vì sao internal node có thể có fanout cao hơn?

Nếu internal node lưu cả record lớn, số entry trên trang giảm. Khi chỉ lưu separator và con trỏ, nhiều cặp separator/pointer có thể vừa trong một trang hơn, tăng F và giảm chiều cao. Đây là một lý do quan trọng khiến B+-tree phù hợp với index trên dữ liệu lớn.

## 13. Separator phải được cập nhật đúng

Dùng quy ước separator = khóa nhỏ nhất của con bên phải. Khi khóa nhỏ nhất ở một leaf thay đổi, separator cha tương ứng có thể phải đổi.

Ví dụ:

~~~text
Cha: separators [30 | 50 | 70]
Con:       C0     C1     C2     C3

C1 có [30, 40].
Xóa 30 -> C1 còn [40, ...].

Separator giữa C0 và C1 phải phản ánh min(C1), tức 40,
nếu C1 vẫn là con bên phải của separator đó.
~~~

Một implementation có thể tối ưu chỉ cập nhật separator ở tổ tiên gần nhất nơi miền khóa thay đổi; nhưng logic phải giữ đúng bất biến ở mọi mức.

Khi split leaf, separator mới là min của leaf phải. Khi merge hai leaf, separator ngăn chúng bị loại khỏi cha. Khi borrow, separator có thể thay đổi vì minimum của một leaf thay đổi. Vì vậy **split/borrow/merge không chỉ là sửa danh sách khóa**, mà còn là cập nhật toàn bộ đường định tuyến liên quan.

## 14. Các vấn đề triển khai trong hệ thống thật

### Con trỏ trang và buffer pool

Con trỏ trong internal node thường là page ID hoặc block ID, không nhất thiết là con trỏ RAM. Khi đi xuống, hệ thống tìm/nạp trang từ buffer pool. Nếu trang đã ở cache, không cần I/O vật lý; nếu chưa, có thể phát sinh đọc đĩa.

### Cập nhật đồng thời

Khi split một leaf, một transaction khác có thể đang tìm hoặc quét qua leaf chain. Cần cơ chế latch/lock, phiên bản trang, B-link pointer hoặc giao thức đồng thời phù hợp để không quan sát liên kết dở dang. Bài học cấu trúc dữ liệu chỉ mô tả bất biến sau khi thao tác hoàn tất; hệ thống thật còn phải định nghĩa trạng thái trung gian an toàn.

### Ghi bền vững và phục hồi

Một split có thể sửa trang lá, trang mới, trang cha và liên kết lá. Nếu hệ thống crash giữa các ghi, cấu trúc có thể mất liên kết hoặc separator không khớp. Cơ sở dữ liệu dùng write-ahead logging, copy-on-write hoặc cơ chế phục hồi khác để bảo đảm cập nhật có thể được phục hồi.

### Kích thước khóa và nén

Khóa dài làm giảm số separator vừa trong internal page, giảm fanout. Prefix compression hoặc separator rút gọn có thể tiết kiệm chỗ nhưng phải bảo đảm vẫn phân chia miền khóa chính xác. Nếu khóa là chuỗi, chi phí so sánh cũng phụ thuộc độ dài và collation.

## 15. Các lỗi thường gặp

1. **Cho rằng internal node giữ toàn bộ record.** Trong B+-tree phổ biến, record/record reference nằm ở leaf.
2. **Cho rằng separator là một record khác.** Nó thường là bản sao khóa dùng định tuyến.
3. **Nhầm số khóa với số con.** Internal node có k separator thì có k+1 con.
4. **Dùng sai quy ước separator.** Nếu separator là min của con phải, khóa bằng separator phải đi phải.
5. **Dùng bisect_left thay bisect_right mà không đổi invariant.** Có thể chọn sai child ở biên.
6. **Quên liên kết lá sau split.** Range scan có thể bỏ sót hoặc lặp dữ liệu.
7. **Cho rằng leaf chain thay thế cây chỉ mục.** Nó hỗ trợ quét tuần tự; tìm lá đầu tiên vẫn cần đi từ root.
8. **Quên mọi lá phải cùng độ sâu.** Split/merge phải giữ chiều cao đồng nhất.
9. **Áp dụng min occupancy không đúng biến thể.** Quy ước order/fanout/capacity khác nhau giữa tài liệu.
10. **Chèn separator nhưng không giữ entry ở leaf.** Record vẫn phải được lưu tại lá theo mô hình B+.
11. **Xóa record nhưng không cập nhật separator.** Tìm kiếm có thể đi nhầm nhánh.
12. **Chỉ mượn entry mà quên cập nhật cha.** Separator và miền khóa của các con phải đồng bộ.
13. **Nhầm split leaf với split internal.** Leaf separator thường được sao chép lên cha; internal separator giữa được đẩy lên.
14. **Bỏ qua khóa trùng.** Duplicate có thể nằm qua ranh giới lá và cần quy tắc tìm đầu tiên/quét đầy đủ.
15. **Đánh giá chỉ bằng số phép so sánh.** Page I/O và buffer cache mới là trọng tâm của cây ngoài bộ nhớ.
16. **Cho rằng mọi record ở leaf đều là payload đầy đủ.** Secondary index thường lưu RID/record pointer.
17. **Đánh đồng B-tree với B+-tree.** Vị trí record và cách quét lá khác nhau.
18. **Cho rằng B+-tree có hiệu năng giống nhau ở mọi workload.** Kích thước khóa, occupancy, cache, page split và pattern truy vấn đều ảnh hưởng.

## 16. Bài tập tự kiểm tra

**Câu 1.** Một internal node có 4 separator. Theo cấu trúc B+-tree, nó có bao nhiêu con?

**Câu 2.** Với quy ước separator là min key của child bên phải, nút có separators [30, 50, 70]. Khóa 50 phải đi child index nào nếu đánh chỉ số từ 0? Vì sao?

**Câu 3.** Phân biệt separator 30 ở internal node với entry khóa 30 ở leaf. Chúng có thể cùng tồn tại không?

**Câu 4.** Vì sao mọi lá của B+-tree phải ở cùng độ sâu? Điều đó hỗ trợ cận chiều cao như thế nào?

**Câu 5.** Một range query cần các khóa từ 25 đến 65. Sau khi tìm leaf đầu tiên, vì sao leaf chain giúp tránh quay lại root?

**Câu 6.** Khi split leaf [10, 20, 30, 40] thành [10, 20] và [30, 40], separator nào được đưa lên cha theo quy ước min-of-right-child? Entry 30 có bị xóa khỏi leaf không?

**Câu 7.** Phân biệt split leaf và split internal node. Separator được xử lý khác nhau thế nào?

**Câu 8.** Khi xóa khóa nhỏ nhất của một leaf, vì sao có thể phải cập nhật separator ở cha?

**Câu 9.** Nếu một internal node có tối đa F child pointers, số separator tối đa là bao nhiêu? Vì sao fanout lớn làm giảm page I/O?

**Câu 10.** Một secondary index thường lưu gì ở leaf nếu không lưu toàn bộ row?

**Câu 11.** Vì sao không thể dùng bisect_right một cách máy móc để tìm bản ghi trùng đầu tiên khi duplicate keys có thể trải qua nhiều leaf?

**Câu 12.** So sánh B-tree và B+-tree về vị trí record, fanout internal và range scan.

**Câu 13.** Vì sao chi phí tìm kiếm nên được phân tích theo page reads bên cạnh CPU comparisons?

**Câu 14.** Một split đã sửa leaf và tạo leaf mới nhưng crash trước khi cập nhật parent. Cần loại cơ chế hệ thống nào để phục hồi cấu trúc nhất quán?

### Gợi ý đáp án

1. **5 con**, vì k separator chia miền khóa thành k+1 khoảng.
2. **Child index 2**: khóa bằng separator 50 đi sang con bên phải separator đó theo quy ước min-of-right-child; bisect_right([30,50,70], 50) trả 2.
3. Separator 30 ở internal node chỉ định tuyến; entry 30 ở leaf lưu record hoặc record reference. Có thể cùng tồn tại vì separator là bản sao khóa.
4. Mọi đường root-to-leaf có cùng số mức; kết hợp occupancy tối thiểu và fanout bị chặn tạo cận chiều cao O(log_F n).
5. Các leaf được nối theo thứ tự khóa; sau khi tới leaf đầu, đi next_leaf tuần tự qua các trang chứa khóa tiếp theo.
6. Separator là **30**. Entry 30 vẫn nằm trong leaf mới; separator là bản sao định tuyến ở cha.
7. Split leaf chia entry dữ liệu và sao chép min của leaf phải lên cha. Split internal chia separator/con trỏ và đẩy separator trung tâm lên cha.
8. Vì separator theo quy ước là min của child bên phải; khi min leaf đổi, giá trị phân cách phải phản ánh miền mới.
9. Tối đa **F−1 separator**. Fanout lớn giúp số mức giảm, do đó ít trang phải đọc để tới leaf.
10. Thường là khóa chỉ mục cùng RID/row ID hoặc con trỏ trang/slot tới bản ghi.
11. Nếu duplicate phân bố qua nhiều leaf, chọn child bên phải tại separator bằng khóa có thể bỏ qua bản sao ở leaf trước. Cần định nghĩa duplicate policy và định tuyến tới vị trí đầu tiên có thể chứa duplicate.
12. B-tree có thể lưu record ở internal hoặc leaf; B+-tree tập trung record/reference ở leaf, internal chỉ định tuyến, thường tăng fanout và hỗ trợ leaf chain cho range scan.
13. CPU có thể so sánh nhiều separator trong một trang đã nạp; page read là chi phí I/O lớn và phụ thuộc chiều cao/fanout.
14. Cần WAL, copy-on-write hoặc cơ chế transaction/recovery tương đương để ghi nhận và phục hồi các cập nhật nhiều trang.

## Ghi nhớ

**B+-tree lưu entry dữ liệu ở tầng lá**; nút trong giữ separator và con trỏ để định tuyến. Với quy ước separator là khóa nhỏ nhất của con bên phải, khóa bằng separator đi sang nhánh phải. Các lá nằm cùng độ sâu và thường liên kết theo thứ tự khóa, nhờ đó tìm một khoảng chỉ cần đi từ root tới lá đầu rồi quét tuần tự qua leaf chain.

Fanout lớn làm chiều cao khoảng O(log_F n), giảm số trang phải đọc. Khi chèn, leaf split tạo separator mới ở cha; split internal có thể đẩy separator lên tầng trên và split root làm tăng chiều cao. Khi xóa, borrow/merge phải cập nhật separator, liên kết lá và occupancy. Cần phân biệt khóa separator với entry record, B+-tree với B-tree, và số phép so sánh CPU với số lần đọc/ghi trang.

Trong hệ thống thật, record ở lá có thể là payload đầy đủ hoặc RID/con trỏ tới row; duplicate keys, đồng thời, buffer pool và crash recovery đều cần chính sách riêng. Hiểu đúng **bất biến tầng lá và đường định tuyến** là nền tảng để đọc hoặc thiết kế chỉ mục B+-tree.
