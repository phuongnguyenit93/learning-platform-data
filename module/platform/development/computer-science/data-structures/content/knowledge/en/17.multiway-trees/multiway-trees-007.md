# Xóa bằng mượn khóa, gộp nút và điều chỉnh gốc

**B-tree** là cây tìm kiếm nhiều nhánh được thiết kế để lưu nhiều khóa trong mỗi nút. Khi xóa một khóa, ta phải giữ cho số khóa trong từng nút nằm trong giới hạn cho phép, đồng thời bảo toàn thứ tự giữa các khóa và các cây con. Ba thao tác quan trọng là **mượn khóa từ nút anh em**, **gộp hai nút qua khóa phân cách của cha**, và **điều chỉnh gốc** khi gốc không còn khóa.

Khác với BST nhị phân, một nút B-tree có thể chứa nhiều khóa đã sắp xếp và nhiều cây con. Vì vậy, xóa không chỉ là bỏ một liên kết. Nếu một nút có quá ít khóa sau khi xóa, ta phải tái phân phối khóa hoặc gộp nút để khôi phục bất biến cấu trúc.

Bài học dùng quy ước **minimum degree t** (bậc tối thiểu t), với t ≥ 2. Quy ước này giúp mô tả chính xác giới hạn số khóa và các phép mượn/gộp. Nội dung tập trung vào B-tree chuẩn; **B+ tree có quy tắc phân phối khóa và dữ liệu ở lá khác**, nên không áp dụng máy móc thuật toán này cho B+ tree.

Sau bài học, bạn có thể:

1. Nêu giới hạn số khóa của nút gốc và nút không phải gốc trong B-tree bậc tối thiểu t.
2. Xóa khóa nằm trong nút lá hoặc nút trong.
3. Thay khóa trong nút trong bằng predecessor hoặc successor.
4. Mượn khóa từ anh em trái/phải qua khóa phân cách của cha.
5. Gộp hai nút cùng khóa phân cách và cập nhật danh sách con.
6. Thu nhỏ gốc khi gốc hết khóa, đồng thời duy trì chiều cao các lá bằng nhau.
7. Giải thích vì sao thuật toán xóa top-down chuẩn có thời gian O(log n) theo chiều cao B-tree.

## 1. Bất biến của B-tree

Một B-tree có các tính chất sau:

- Mỗi nút chứa một dãy khóa **tăng dần nghiêm ngặt**.
- Nút có k khóa thì nếu là nút trong, có đúng k+1 con.
- Các khóa trong từng cây con nằm trong khoảng được xác định bởi các khóa ở nút cha.
- Mọi lá nằm ở **cùng một độ sâu**.
- Mọi nút không phải gốc có ít nhất t−1 và nhiều nhất 2t−1 khóa.
- Mỗi nút có nhiều nhất 2t−1 khóa; do đó nút trong có nhiều nhất 2t con.
- Gốc là trường hợp đặc biệt: nếu cây không rỗng, gốc có ít nhất 1 khóa; nếu gốc là nút trong thì có ít nhất 2 con. Gốc có thể có ít khóa hơn t−1.

Với t = 2:

- Mỗi nút không phải gốc có từ **1 đến 3 khóa**.
- Mỗi nút trong không phải gốc có từ **2 đến 4 con**.
- Một nút có 3 khóa có thể có tối đa 4 con.

### Ví dụ B-tree bậc tối thiểu 2

~~~text
                 [20 | 40]
                /    |    \
          [5 | 10] [25 | 30] [50 | 60]
~~~

Các khóa ở cây con thứ nhất nhỏ hơn 20; cây con giữa nằm giữa 20 và 40; cây con cuối lớn hơn 40. Cả ba nút lá đều ở cùng một độ sâu. Gốc có 2 khóa, mỗi lá có 2 khóa, nên cây thỏa giới hạn t=2.

### Ký hiệu dùng trong bài

| Ký hiệu | Ý nghĩa |
| --- | --- |
| t | Minimum degree, t ≥ 2 |
| n | Tổng số khóa trong toàn cây |
| h | Chiều cao cây, tính theo số cạnh từ gốc tới lá |
| x | Khóa cần xóa |
| parent | Nút cha đang chứa khóa phân cách |
| child[i] | Cây con nằm giữa hai khóa phân cách tương ứng |
| sibling | Nút anh em có cùng cha với child |

Nếu một nút có các khóa `[k0, k1, ..., k(q-1)]` thì nó có q+1 cây con `C0 ... Cq`:

\[
C_0 < k_0 < C_1 < k_1 < \cdots < k_{q-1} < C_q.
\]

Đây là bất biến thứ tự mà mọi thao tác xóa phải bảo toàn.

## 2. Vì sao xóa cần mượn hoặc gộp?

Giả sử t=2, mỗi nút không phải gốc phải có ít nhất 1 khóa. Nếu một nút lá đang có đúng một khóa và ta xóa khóa đó, nút sẽ còn 0 khóa — trạng thái **thiếu khóa** (*underflow*), không hợp lệ đối với nút không phải gốc.

~~~text
Trước:                  Nếu xóa 25 ngay:

      [20]                     [20]
      /  \                     /  \
    [10] [25]                [10] []

Nút [] không hợp lệ vì là nút không phải gốc có 0 khóa.
~~~

Để sửa, ta có hai lựa chọn:

- **Mượn (redistribution/rotation):** nếu một nút anh em có nhiều hơn số khóa tối thiểu, chuyển một khóa qua cha để nút thiếu nhận đủ khóa.
- **Gộp (merge):** nếu cả hai nút anh em đều đang ở mức tối thiểu, ghép một nút, khóa phân cách ở cha và nút còn lại thành một nút hợp lệ.

Mượn và gộp đều phải chuyển cả **con trỏ cây con** khi nút là nút trong; chỉ chuyển khóa mà quên chuyển con sẽ làm sai khoảng khóa.

### Giới hạn sau thao tác

Với nút không phải gốc:

\[
t-1 \le \#keys \le 2t-1.
\]

Với gốc không rỗng:

\[
1 \le \#keys(root) \le 2t-1.
\]

Gốc có thể tạm thời có 0 khóa trong lúc gộp; khi đó ta phải **thu nhỏ gốc** theo quy tắc ở phần 9.

## 3. Xóa khóa nằm trong nút lá

Nếu khóa x nằm trong một nút lá, ta có thể bỏ trực tiếp khóa khỏi dãy đã sắp xếp. Sau đó kiểm tra số khóa:

- Nếu nút vẫn có ít nhất t−1 khóa (hoặc nó chính là gốc), không cần mượn/gộp. Riêng khi gốc lá mất khóa cuối cùng, đặt root thành null để biểu diễn cây rỗng.
- Nếu nút không phải gốc và còn ít hơn t−1 khóa, phải sửa thiếu khóa bằng mượn hoặc gộp.

Ví dụ t=2:

~~~text
Trước:                    Sau khi xóa 10:

       [20 | 40]                 [20 | 40]
       /   |   \                 /   |   \
    [5|10] [25] [50|60]        [5]  [25] [50|60]
~~~

Nút lá trái còn một khóa, đúng giới hạn tối thiểu. Không cần mượn hay gộp.

Ví dụ khác, nếu nút lá chỉ có [10] và ta xóa 10, nút đó còn 0 khóa. Nếu nó không phải gốc, đây là underflow; cần xem xét hai anh em cùng cha.

**Không được tự ý xóa cả nút lá rồi bỏ khỏi danh sách con** khi nút cha vẫn cần đúng số con tương ứng với số khóa. Mọi thao tác xóa nút phải đi kèm cập nhật khóa phân cách và con trỏ ở cha.

## 4. Xóa khóa nằm trong nút trong

Nếu khóa x nằm ở nút trong, không thể đơn giản bỏ nó khỏi dãy khóa vì hai cây con kề hai bên cần một khóa phân cách. Ta thay x bằng một khóa kế cận theo thứ tự inorder:

- **Predecessor:** khóa lớn nhất trong cây con ngay bên trái x.
- **Successor:** khóa nhỏ nhất trong cây con ngay bên phải x.

Sau khi đưa khóa thay thế lên nút hiện tại, ta xóa bản sao của khóa đó ở nút lá nơi nó được lấy ra. Có ba trường hợp.

### 4.1. Thay bằng predecessor từ cây con trái đủ khóa

Nếu cây con trái kề x có ít nhất t khóa, tìm predecessor (đi theo các con phải tới nút lá cuối cùng), chép predecessor lên vị trí x, rồi xóa predecessor tại vị trí cũ.

~~~text
Trước:

             [20 | 40]
            /    |    \
      [5 | 10] [25] [50 | 60]

Giả sử cần xóa 20:
predecessor(20) = 10

Sau khi thay 20 bằng 10, xóa 10 ở lá:

             [10 | 40]
            /    |    \
          [5]   [25] [50 | 60]
~~~

Trong ví dụ t=2, cây con trái có 2 khóa, lớn hơn mức tối thiểu 1, nên sau khi lấy 10 nó vẫn còn [5] hợp lệ.

### 4.2. Thay bằng successor từ cây con phải đủ khóa

Nếu cây con trái chỉ có t−1 khóa nhưng cây con phải có ít nhất t khóa, lấy successor (đi theo các con trái tới nút lá đầu tiên), thay x bằng successor rồi xóa successor ở vị trí cũ.

~~~text
Trước:

             [20 | 40]
            /    |    \
          [5]  [25] [50 | 60]

Giả sử cần xóa 40:
successor(40) = 50

Sau khi thay 40 bằng 50 và xóa 50 ở lá:

             [20 | 50]
            /    |    \
          [5]  [25]  [60]
~~~

Lá phải còn [60], vẫn đạt mức tối thiểu.

### 4.3. Hai cây con kề đều ở mức tối thiểu

Nếu cả cây con trái và cây con phải đều chỉ có t−1 khóa, không thể lấy predecessor hoặc successor mà không làm một bên thiếu khóa. Ta **gộp**:

\[
left + [x] + right.
\]

Với mỗi bên có t−1 khóa, nút sau gộp có:

\[
(t-1)+1+(t-1)=2t-1
\]

khóa — đúng bằng giới hạn tối đa. Sau đó xóa x trong nút vừa gộp.

~~~text
Trước:

           [20]
          /    \
        [5]    [30]

Gộp qua khóa 20:

          [5 | 20 | 30]

Xóa 20:

            [5 | 30]
~~~

Nếu nút cha là gốc chỉ có khóa 20, gốc sẽ còn 0 khóa sau khi gộp; cây con vừa gộp sẽ trở thành gốc mới.

## 5. Mượn khóa từ anh em trái

Khi chuẩn bị đi xuống cây con i có đúng t−1 khóa, nếu anh em trái của nó có ít nhất t khóa, ta có thể **mượn khóa lớn nhất của anh em trái**.

Các bước:

1. Đưa khóa phân cách ở cha nằm ngay trước child i xuống **đầu** dãy khóa của child.
2. Đưa khóa lớn nhất của anh em trái lên thay vị trí khóa phân cách ở cha.
3. Nếu là nút trong, chuyển **con cuối cùng** của anh em trái thành con đầu tiên của child.

Ví dụ t=2:

~~~text
Trước:

              [20 | 40]
             /    |    \
        [5 | 10] [25] [50 | 60]

Child giữa thiếu khóa; anh em trái có [5 | 10].

Mượn qua cha:
10 đi lên cha, 20 đi xuống đầu child giữa.

Sau:

              [10 | 40]
             /    |    \
           [5] [20 | 25] [50 | 60]
~~~

Thứ tự vẫn đúng:

- [5] nhỏ hơn 10.
- [20 | 25] nằm giữa 10 và 40.
- [50 | 60] lớn hơn 40.

### Nếu nút là nút trong

Giả sử anh em trái có các con `A0, A1, ..., Aq`. Con cuối Aq nằm sau khóa lớn nhất của anh em trái. Khi mượn:

- Khóa phân cách từ cha xuống đầu child.
- Khóa cuối của anh em trái đi lên cha.
- Con cuối Aq của anh em trái chuyển thành con đầu của child.

Số khóa và số con vẫn khớp nhau: child nhận thêm một khóa và thêm đúng một con nếu nó là nút trong.

## 6. Mượn khóa từ anh em phải

Đối xứng với mượn trái. Nếu anh em phải có ít nhất t khóa:

1. Đưa khóa phân cách của cha nằm ngay sau child xuống **cuối** dãy khóa child.
2. Đưa khóa nhỏ nhất của anh em phải lên cha.
3. Nếu là nút trong, chuyển **con đầu tiên** của anh em phải thành con cuối của child.

Ví dụ t=2:

~~~text
Trước:

              [20 | 40]
             /    |    \
           [5]  [25] [50 | 60]

Child giữa thiếu khóa; anh em phải có [50 | 60].

Mượn qua cha:
50 đi lên cha, 40 đi xuống cuối child giữa.

Sau:

              [20 | 50]
             /    |    \
           [5] [25 | 40] [60]
~~~

Thứ tự vẫn đúng: child giữa [25 | 40] nằm giữa 20 và 50; anh em phải [60] lớn hơn 50.

### Nếu nút là nút trong

Khi mượn từ anh em phải:

- Khóa phân cách từ cha xuống cuối child.
- Khóa đầu của anh em phải đi lên cha.
- Con đầu của anh em phải chuyển thành con cuối của child.

Không chuyển con đầu ấy sẽ làm mất một khoảng khóa hoặc gán sai khoảng khóa cho child.

## 7. Gộp child với anh em và khóa phân cách

Nếu child có t−1 khóa và các anh em có sẵn đều cũng chỉ có t−1 khóa, không thể mượn. Ta gộp child với một anh em và **khóa nằm giữa chúng trong cha**.

Ví dụ gộp child i với anh em phải i+1:

~~~text
Cha trước:                 Cha sau:
       [20 | 40]                 [20]
       /   |   \                 /  \
     [5] [25] [50]             [5] [25 | 40 | 50]

Gộp child giữa [25] với separator 40 và child phải [50].
~~~

Nút mới có:

\[
(t-1)+1+(t-1)=2t-1
\]

khóa. Khóa phân cách bị loại khỏi cha; một trong hai con trỏ tới nút cũ cũng bị loại khỏi danh sách con của cha. Nếu là nút trong, nối danh sách con trái rồi tới danh sách con phải theo đúng thứ tự.

### Gộp với anh em trái

Nếu child i là con cuối cùng, không có anh em phải. Ta gộp anh em trái i−1 với separator i−1 và child i:

~~~text
Cha:       [20 | 40]
Con:       [5] [25] [50]

Gộp [25] với separator 40 và [50]:
Cha mới:   [20]
Con mới:   [5] [25 | 40 | 50]
~~~

Trong cách cài đặt, nút trái được giữ lại làm nút nhận; khóa phân cách được thêm vào cuối nút trái, sau đó nối các khóa và con của nút phải vào.

## 8. Chuẩn bị child trước khi đi xuống (top-down deletion)

Một thuật toán B-tree xóa phổ biến xử lý thiếu khóa **trước khi đệ quy xuống child**. Khi chuẩn bị đi vào child i:

- Nếu child có ít nhất t khóa, đi xuống trực tiếp.
- Nếu child có t−1 khóa, trước hết cố mượn từ anh em trái hoặc phải có ít nhất t khóa.
- Nếu không anh em nào đủ khóa, gộp child với một anh em qua separator của cha rồi đi xuống nút mới.

Nhờ đó, một nút không phải gốc mà ta vừa đi vào luôn có ít nhất t khóa. Nếu sau đó xóa một khóa trong nút, nó vẫn còn ít nhất t−1 khóa và không bị underflow ngay khi quay lui.

~~~text
delete(node, key):
    tìm vị trí i của key trong node

    nếu key nằm trong node:
        nếu node là lá:
            xóa key
        ngược lại:
            xử lý predecessor / successor / merge
    ngược lại:
        nếu node là lá:
            báo không tìm thấy
        child = node.children[i]
        nếu child chỉ có t-1 khóa:
            mượn từ anh em nếu có thể
            nếu không thể mượn:
                gộp child với anh em và separator
        đệ quy xóa key trong child đã chuẩn bị
~~~

### Vì sao chuẩn bị trước khi đi xuống?

Nếu đi xuống một child đang ở mức tối thiểu, rồi xóa một khóa trong đó, ta có thể tạo underflow sâu bên dưới và phải xử lý khi quay ngược lên. Cách bottom-up vẫn có thể cài đặt đúng, nhưng phải truyền trạng thái thiếu khóa và sửa ở cha sau đệ quy.

Top-down chủ động bảo đảm child có thêm một khóa trước khi đi vào. Nhờ vậy, khi xóa thành công trong child, child vẫn còn đủ số khóa tối thiểu. Việc sửa cấu trúc diễn ra ngay trên đường đi xuống, giúp thuật toán dễ diễn đạt theo bất biến.

**Lưu ý:** top-down có thể mượn hoặc gộp trên đường tìm ngay cả khi cuối cùng không tìm thấy khóa. Khi đó số khóa trong cây không đổi, nhưng hình dạng và phân bố khóa có thể đã được điều chỉnh hợp lệ. Nếu API yêu cầu tìm thất bại tuyệt đối không làm thay đổi cấu trúc, có thể tìm trước một lượt rồi mới xóa; đổi lại có thêm một lần duyệt O(h).

## 9. Điều chỉnh gốc sau khi gộp

Gốc B-tree được phép có ít khóa hơn nút thường. Tuy nhiên, nếu một lần gộp làm gốc mất khóa cuối cùng, gốc có 0 khóa và chỉ còn một cây con. Khi đó ta bỏ gốc cũ và đưa cây con duy nhất lên làm gốc mới.

Có hai tình huống:

- Nếu gốc cũ là **nút trong** và hết khóa, con duy nhất của nó trở thành gốc.
- Nếu gốc cũ là **lá** và hết khóa, cây trở thành rỗng.

Ví dụ t=2:

~~~text
Trước:

           [20]
          /    \
        [5]    [30]

Gộp hai lá qua khóa 20:

          [5 | 20 | 30]

Gốc cũ [ ] không còn khóa và có một con.
Đưa nút [5 | 20 | 30] lên làm gốc mới.

Nếu xóa tiếp 20:

          [5 | 30]
~~~

Trong triển khai, sau khi thuật toán đệ quy kết thúc, kiểm tra:

~~~text
if root có 0 khóa:
    if root là lá:
        root = null
    else:
        root = root.children[0]
~~~

Phải thực hiện kiểm tra này ở **gốc toàn cây**. Không được áp dụng ngoại lệ gốc cho một nút trong bất kỳ khác: mọi nút không phải gốc vẫn phải có ít nhất t−1 khóa.

### Vì sao chiều cao giảm đúng một?

Trước khi co gốc, mọi lá đều có cùng độ sâu. Khi gốc cũ bị bỏ, cây con duy nhất của nó trở thành gốc; mọi lá trong cây con đó đều giảm độ sâu đúng một. Vì vậy, tính chất **mọi lá cùng độ sâu** vẫn được giữ, còn chiều cao toàn cây giảm một mức.

## 10. Cài đặt Python: B-tree với mượn, gộp và co gốc

Ví dụ dưới đây dùng khóa số nguyên, không cho phép khóa trùng và biểu diễn mỗi nút bằng hai danh sách:

- `keys`: các khóa tăng dần.
- `children`: các nút con theo thứ tự; danh sách rỗng nghĩa là nút lá.

Lớp cài đặt thuật toán xóa **top-down**. Trước khi đi vào một child có t−1 khóa, nó mượn từ anh em đủ khóa hoặc gộp qua separator ở cha.

~~~python
from bisect import bisect_left
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BTreeNode:
    keys: list[int] = field(default_factory=list)
    children: list["BTreeNode"] = field(default_factory=list)

    @property
    def leaf(self) -> bool:
        return len(self.children) == 0


class BTree:
    def __init__(self, min_degree: int):
        if min_degree < 2:
            raise ValueError("B-tree cần minimum degree t >= 2")
        self.t = min_degree
        self.root: Optional[BTreeNode] = None

    @staticmethod
    def _max_key(node: BTreeNode) -> int:
        while node.children:
            node = node.children[-1]
        return node.keys[-1]

    @staticmethod
    def _min_key(node: BTreeNode) -> int:
        while node.children:
            node = node.children[0]
        return node.keys[0]

    def _borrow_from_prev(self, parent: BTreeNode, index: int) -> None:
        child = parent.children[index]
        sibling = parent.children[index - 1]

        # Separator của cha đi xuống đầu child.
        child.keys.insert(0, parent.keys[index - 1])
        # Khóa lớn nhất của sibling đi lên cha.
        parent.keys[index - 1] = sibling.keys.pop()

        # Với nút trong, chuyển con cuối của sibling sang đầu child.
        if sibling.children:
            child.children.insert(0, sibling.children.pop())

    def _borrow_from_next(self, parent: BTreeNode, index: int) -> None:
        child = parent.children[index]
        sibling = parent.children[index + 1]

        # Separator của cha đi xuống cuối child.
        child.keys.append(parent.keys[index])
        # Khóa nhỏ nhất của sibling đi lên cha.
        parent.keys[index] = sibling.keys.pop(0)

        # Với nút trong, chuyển con đầu của sibling sang cuối child.
        if sibling.children:
            child.children.append(sibling.children.pop(0))

    @staticmethod
    def _merge_children(parent: BTreeNode, index: int) -> BTreeNode:
        left = parent.children[index]
        right = parent.children[index + 1]
        separator = parent.keys.pop(index)

        left.keys.append(separator)
        left.keys.extend(right.keys)
        if right.children:
            left.children.extend(right.children)

        parent.children.pop(index + 1)
        return left

    def _delete(self, node: BTreeNode, key: int) -> bool:
        index = bisect_left(node.keys, key)

        # Trường hợp A: khóa nằm trong nút hiện tại.
        if index < len(node.keys) and node.keys[index] == key:
            if node.leaf:
                node.keys.pop(index)
                return True

            left = node.children[index]
            right = node.children[index + 1]

            # A1: lấy predecessor từ cây con trái đủ khóa.
            if len(left.keys) >= self.t:
                predecessor = self._max_key(left)
                node.keys[index] = predecessor
                return self._delete(left, predecessor)

            # A2: lấy successor từ cây con phải đủ khóa.
            if len(right.keys) >= self.t:
                successor = self._min_key(right)
                node.keys[index] = successor
                return self._delete(right, successor)

            # A3: cả hai con đều tối thiểu, gộp qua khóa hiện tại.
            merged = self._merge_children(node, index)
            return self._delete(merged, key)

        # Trường hợp B: khóa không nằm trong nút hiện tại.
        if node.leaf:
            return False

        child = node.children[index]

        # Chuẩn bị child trước khi đi xuống: child phải có ít nhất t khóa.
        if len(child.keys) == self.t - 1:
            if (
                index > 0
                and len(node.children[index - 1].keys) >= self.t
            ):
                self._borrow_from_prev(node, index)

            elif (
                index < len(node.children) - 1
                and len(node.children[index + 1].keys) >= self.t
            ):
                self._borrow_from_next(node, index)

            else:
                # Không anh em nào cho mượn được: gộp với một bên.
                if index < len(node.children) - 1:
                    child = self._merge_children(node, index)
                else:
                    child = self._merge_children(node, index - 1)

        return self._delete(child, key)

    def delete(self, key: int) -> bool:
        if self.root is None:
            return False

        deleted = self._delete(self.root, key)

        # Co gốc nếu một lần gộp làm gốc hết khóa.
        if len(self.root.keys) == 0:
            if self.root.leaf:
                self.root = None
            else:
                self.root = self.root.children[0]

        return deleted

    def inorder_keys(self) -> list[int]:
        result: list[int] = []

        def visit(node: BTreeNode) -> None:
            if node.leaf:
                result.extend(node.keys)
                return
            for index, key in enumerate(node.keys):
                visit(node.children[index])
                result.append(key)
            visit(node.children[-1])

        if self.root is not None:
            visit(self.root)
        return result

    def validate(self) -> bool:
        if self.root is None:
            return True

        leaf_depth: Optional[int] = None

        def walk(
            node: BTreeNode,
            low: Optional[int],
            high: Optional[int],
            is_root: bool,
            depth: int,
        ) -> None:
            nonlocal leaf_depth
            keys = node.keys

            if any(keys[i] >= keys[i + 1] for i in range(len(keys) - 1)):
                raise ValueError("Khóa trong nút không tăng nghiêm ngặt")
            if low is not None and any(key <= low for key in keys):
                raise ValueError("Khóa vi phạm cận dưới")
            if high is not None and any(key >= high for key in keys):
                raise ValueError("Khóa vi phạm cận trên")
            if len(keys) > 2 * self.t - 1:
                raise ValueError("Nút vượt số khóa tối đa")

            if is_root:
                if len(keys) == 0:
                    raise ValueError("Gốc rỗng chưa được co")
            elif len(keys) < self.t - 1:
                raise ValueError("Nút không phải gốc bị thiếu khóa")

            if node.leaf:
                if leaf_depth is None:
                    leaf_depth = depth
                elif leaf_depth != depth:
                    raise ValueError("Các lá không cùng độ sâu")
                return

            if len(node.children) != len(keys) + 1:
                raise ValueError("Số con phải bằng số khóa cộng một")
            if len(node.children) > 2 * self.t:
                raise ValueError("Nút vượt số con tối đa")
            if is_root and len(node.children) < 2:
                raise ValueError("Gốc trong phải có ít nhất hai con")

            for index, child in enumerate(node.children):
                child_low = low if index == 0 else keys[index - 1]
                child_high = high if index == len(keys) else keys[index]
                walk(child, child_low, child_high, False, depth + 1)

        walk(self.root, None, None, True, 0)
        return True
~~~

### Đọc các hàm quan trọng

- `_borrow_from_prev` và `_borrow_from_next` chuyển một separator giữa cha và child; nếu là nút trong, chúng cũng chuyển một cây con.
- `_merge_children` giữ nút trái làm nút nhận, thêm separator rồi nối khóa và con của nút phải.
- `_delete` xử lý khóa nằm trong nút và khóa nằm sâu hơn; trước khi đi xuống một child tối thiểu, nó bảo đảm child có thể chịu được một lần xóa.
- `delete` co gốc sau khi thuật toán đệ quy hoàn tất.
- `validate` kiểm tra thứ tự khóa, số khóa, số con và độ sâu lá.

Mã giả định khóa số nguyên phân biệt, các nút được tạo đúng cấu trúc ban đầu và không có thao tác đồng thời. `validate` là công cụ kiểm tra minh họa; trong hệ thống thật cần bổ sung kiểm tra định danh nút, dữ liệu bản ghi và lỗi cấp phát.

### Chạy thử trên các cây mẫu

Lớp tập trung vào xóa nên ví dụ khởi tạo trực tiếp một cây hợp lệ. Trường hợp đầu mượn từ anh em phải; trường hợp sau gộp và làm gốc co lại:

~~~python
# Mượn từ anh em phải rồi xóa 25.
tree = BTree(min_degree=2)
tree.root = BTreeNode(
    keys=[20, 40],
    children=[
        BTreeNode(keys=[5]),
        BTreeNode(keys=[25]),
        BTreeNode(keys=[50, 60]),
    ],
)

assert tree.validate()
print(tree.inorder_keys())
# [5, 20, 25, 40, 50, 60]

print(tree.delete(25))
# True
print(tree.root.keys)
# [20, 50]
print(tree.inorder_keys())
# [5, 20, 40, 50, 60]
assert tree.validate()


# Xóa khóa ở gốc: gộp hai con tối thiểu rồi co gốc.
small = BTree(min_degree=2)
small.root = BTreeNode(
    keys=[20],
    children=[
        BTreeNode(keys=[5]),
        BTreeNode(keys=[30]),
    ],
)

assert small.delete(20)
print(small.root.keys)
# [5, 30]
print(small.inorder_keys())
# [5, 30]
assert small.validate()
~~~

Ví dụ không bao gồm hàm chèn; các nút khởi tạo phải thỏa bất biến B-tree trước khi gọi `delete`. Trong ứng dụng hoàn chỉnh, constructor/loader nên kiểm tra dữ liệu đầu vào hoặc chỉ cho phép tạo cây qua các thao tác đã duy trì bất biến.

## 11. Theo dõi ba tình huống bằng ví dụ

Các ví dụ sau đều dùng t=2, nên mỗi nút không phải gốc phải giữ từ 1 đến 3 khóa.

### 11.1. Mượn từ anh em phải trước khi xóa

Ban đầu:

~~~text
             [20 | 40]
            /    |    \
          [5]  [25] [50 | 60]
~~~

Xóa 25. Child giữa có đúng t−1=1 khóa. Anh em phải có 2 khóa, nên mượn:

~~~text
             [20 | 50]
            /    |    \
          [5] [25 | 40] [60]
~~~

Sau đó xóa 25 ở nút giữa:

~~~text
             [20 | 50]
            /    |    \
          [5]  [40]  [60]
~~~

Mọi nút lá vẫn có ít nhất một khóa; không cần gộp.

### 11.2. Mượn từ anh em trái trước khi xóa

Ban đầu:

~~~text
             [20 | 40]
            /    |    \
       [5 | 10] [25] [50 | 60]
~~~

Xóa 25. Child giữa thiếu khả năng dự phòng, nhưng anh em trái có 2 khóa. Mượn:

~~~text
             [10 | 40]
            /    |    \
          [5] [20 | 25] [50 | 60]
~~~

Xóa 25:

~~~text
             [10 | 40]
            /    |    \
          [5]  [20] [50 | 60]
~~~

### 11.3. Gộp khi không có anh em đủ khóa

Ban đầu:

~~~text
             [20 | 40]
            /    |    \
          [5]  [25]  [50]
~~~

Xóa 25. Hai anh em trái/phải đều chỉ có một khóa, nên không thể mượn. Gộp child giữa với separator 40 và child phải:

~~~text
              [20]
             /    \
           [5] [25 | 40 | 50]
~~~

Sau đó xóa 25:

~~~text
              [20]
             /    \
           [5] [40 | 50]
~~~

Nút nhận sau gộp có ba khóa trước khi xóa, đúng giới hạn tối đa 2t−1=3; sau khi xóa còn hai khóa.

### 11.4. Gốc co lại

Ban đầu:

~~~text
              [20]
             /    \
           [5]    [30]
~~~

Xóa 20 ở nút trong. Hai con đều ở mức tối thiểu nên gộp thành [5 | 20 | 30], rồi xóa 20:

~~~text
Gốc cũ: []  →  nút con duy nhất: [5 | 30]
~~~

Nút [5 | 30] trở thành gốc. Chiều cao cây giảm một; hai khóa còn lại vẫn được tìm kiếm đúng.

## 12. Chứng minh các thao tác bảo toàn bất biến

### Mượn từ anh em trái

Giả sử child nằm ngay bên phải sibling trái, với separator s ở cha. Theo thứ tự B-tree:

\[
keys(sibling) < s < keys(child).
\]

Khóa lớn nhất của sibling nhỏ hơn s. Khi đưa s xuống đầu child và đưa khóa lớn nhất của sibling lên cha, quan hệ giữa ba vùng vẫn đúng. Nếu là nút trong, con cuối của sibling chứa các khóa nằm giữa khóa lớn nhất mới chuyển lên cha và s; chuyển con đó sang đầu child giữ đúng khoảng khóa.

### Mượn từ anh em phải

Tương tự, với separator s:

\[
keys(child) < s < keys(sibling).
\]

Khóa nhỏ nhất của sibling lớn hơn s. Đưa s xuống cuối child và đưa khóa nhỏ nhất sibling lên cha giữ nguyên thứ tự. Con đầu của sibling được chuyển sang cuối child vì nó chứa khoảng khóa giữa s và khóa nhỏ nhất vừa chuyển lên cha.

### Gộp hai nút

Hai nút anh em cùng cha có một separator s nằm giữa chúng. Mọi khóa của nút trái nhỏ hơn s; mọi khóa nút phải lớn hơn s. Vì vậy, nối:

\[
left.keys \;+\; [s] \;+\; right.keys
\]

vẫn tạo một dãy khóa tăng dần. Nếu mỗi nút có t−1 khóa, tổng là 2t−1 — không vượt sức chứa tối đa. Với nút trong, nối danh sách con theo cùng thứ tự cũng giữ quan hệ khoảng khóa.

### Thay bằng predecessor hoặc successor

Predecessor là khóa lớn nhất ở cây con trái, nên nó nhỏ hơn mọi khóa trong cây con phải và lớn hơn mọi khóa còn lại trong phần trái thích hợp. Thay khóa x bằng predecessor rồi xóa bản sao cũ giữ nguyên thứ tự. Successor có lập luận đối xứng.

### Co gốc

Gốc rỗng sau gộp chỉ có một con. Đưa con ấy lên gốc không thay đổi thứ tự khóa hoặc độ sâu tương đối giữa các lá; tất cả lá cùng giảm một mức. Nếu gốc rỗng không có con thì cây không còn khóa và được biểu diễn bằng root null.

## 13. Độ phức tạp và ý nghĩa của bậc tối thiểu

Với B-tree bậc tối thiểu t, mỗi nút có nhiều nhánh. Chiều cao tăng chậm theo số khóa:

\[
h=O(\log_t n).
\]

Ở mức thao tác trên cây:

| Công việc | Chi phí theo số nút/chiều cao |
| --- | --- |
| Đi từ gốc tới nút chứa khóa | O(h) lần truy cập nút |
| Mượn một khóa từ anh em | O(1) nút; có thể dịch O(t) phần tử trong mảng |
| Gộp hai nút | O(t) thao tác khóa/con trong cách lưu mảng |
| Tìm predecessor/successor | O(h) lần đi xuống |
| Co gốc | O(1) cập nhật gốc |
| Xóa tổng thể | O(h) lần truy cập nút; tương đương O(log_t n) I/O nút |

Nếu mỗi nút chứa tối đa 2t−1 khóa, tìm vị trí trong một nút bằng tìm kiếm nhị phân cần O(log t) phép so sánh; nếu quét tuyến tính thì O(t). Việc chèn/xóa phần tử giữa list/array có thể dịch O(t) khóa. Vì vậy, khi phân tích chi tiết thời gian CPU, có thể mô tả:

- Tìm kiếm trong nút: O(log t) nếu dùng binary search.
- Di chuyển khóa/con khi mượn hoặc gộp: O(t) trong biểu diễn mảng.
- Số nút đi qua: O(log_t n).

Trong cơ sở dữ liệu và hệ thống tệp, B-tree thường chọn t lớn để mỗi nút gần kích thước một **page/block** lưu trữ. Mục tiêu là giảm số lần đọc/ghi page; vì thế cận O(log_t n) lần truy cập nút (I/O) quan trọng hơn số phép so sánh khóa đơn lẻ.

### Vì sao t càng lớn thì cây càng thấp?

Mỗi nút trong có thể có tới 2t con. Khi t tăng, một mức có thể chứa nhiều nhánh hơn, nên để lưu cùng n khóa, số mức thường giảm. Tuy nhiên, nút lớn hơn làm thao tác tìm/chèn/xóa trong một nút có thể phải xử lý nhiều khóa hơn. Thiết kế thực tế cân bằng kích thước page, chi phí I/O, cache và chi phí dịch chuyển trong bộ nhớ.

## 14. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng nhầm giới hạn khóa của BST nhị phân | Cho phép nút B-tree thiếu hoặc thừa khóa | Chốt minimum degree t và dùng t−1..2t−1 |
| Quên ngoại lệ của root | Báo lỗi cho root có ít hơn t−1 khóa | Áp dụng quy tắc root riêng |
| Mượn khóa trực tiếp từ sibling mà không qua parent | Sai thứ tự giữa hai vùng khóa | Đổi chỗ qua separator ở cha |
| Mượn khóa nhưng quên chuyển con | Nút trong có khoảng khóa sai hoặc thiếu con | Chuyển con cuối/trước tương ứng cùng với khóa |
| Gộp hai nút nhưng quên separator | Mất khóa phân cách của cha | Gộp left + separator + right |
| Gộp mà không xóa khóa separator khỏi cha | Khóa trùng và số con không khớp | Xóa separator và con phải khỏi parent |
| Chọn predecessor dù cây con trái ở mức tối thiểu | Có thể làm underflow | Chỉ chọn bên có ít nhất t khóa |
| Quên co root sau merge | Giữ một gốc rỗng có một con | Đưa con duy nhất lên làm root |
| Co root nhưng không cập nhật tham chiếu | API vẫn trỏ vào gốc cũ | Gán lại root của đối tượng cây |
| Chỉ kiểm tra khóa trong một nút | Bỏ sót vi phạm khoảng khóa ở hậu duệ | Kiểm tra cận dưới/cận trên đệ quy |
| Cho rằng tìm thất bại không thể làm đổi hình dạng | Bất ngờ khi top-down đã mượn/gộp trên đường đi | Quy định rõ API; pre-search nếu cần không sửa cây khi thất bại |
| Áp dụng thuật toán B-tree cho B+ tree | Xóa sai separator hoặc bản ghi ở lá | Dùng đặc tả riêng của B+ tree |

### Checklist sau khi xóa

1. Khóa mục tiêu đã biến mất đúng một lần; nếu không tìm thấy thì số khóa không đổi.
2. Mọi nút không phải gốc có từ t−1 đến 2t−1 khóa.
3. Gốc không rỗng có ít nhất một khóa; gốc trong có ít nhất hai con.
4. Nút có k khóa và là nút trong có đúng k+1 con.
5. Khóa trong từng nút tăng dần; khoảng khóa của từng con đúng.
6. Mọi lá ở cùng độ sâu.
7. Không có nút nào bị mất hoặc được tham chiếu từ hai vị trí không hợp lệ.
8. Nếu gốc rỗng sau gộp, đã co gốc hoặc chuyển cây về rỗng.

## 15. B-tree và B+ tree: không nhầm quy tắc xóa

Trong **B-tree chuẩn**, khóa và bản ghi (hoặc giá trị gắn với khóa) có thể nằm ở nút trong hoặc nút lá. Vì vậy, khi xóa khóa trong nút trong, ta thường thay bằng predecessor/successor hoặc gộp hai cây con.

Trong **B+ tree**, bản ghi thường nằm ở lá; các khóa trong nút trong chủ yếu đóng vai trò separator/dẫn đường. Các lá thường được liên kết với nhau để quét theo khoảng. Khi xóa, ta phải xử lý bản ghi ở lá và có thể cần cập nhật separator ở nút trong theo quy tắc của biến thể B+ tree. Do đó:

- Không nên sao chép nguyên thuật toán xóa khóa trong nút trong của B-tree sang B+ tree.
- Quy tắc separator có thể là khóa nhỏ nhất của cây con phải hoặc một quy ước khác.
- Khi gộp lá, phải cập nhật liên kết lá trước/sau và metadata liên quan.
- Quy tắc mượn/gộp phụ thuộc số lượng bản ghi tối thiểu ở lá và số separator tối thiểu ở nút trong.

Bài này dùng **B-tree chuẩn với minimum degree t**. Khi triển khai B+ tree, cần dùng bất biến và thuật toán xóa đúng với cấu trúc B+ tree của hệ thống.

## 16. Bài tập tự kiểm tra

### Bài 1 — Giới hạn số khóa

Một B-tree có minimum degree t=3. Mỗi nút không phải gốc có ít nhất và nhiều nhất bao nhiêu khóa? Nút trong có thể có tối đa bao nhiêu con?

**Đáp án:** Ít nhất t−1=2 khóa, nhiều nhất 2t−1=5 khóa; nút trong tối đa 2t=6 con.

### Bài 2 — Xóa khóa ở lá không underflow

Với t=2, một lá có [10, 20]. Xóa 10 thì có cần mượn/gộp không?

**Đáp án:** Không. Lá còn [20], đúng mức tối thiểu một khóa.

### Bài 3 — Mượn từ anh em phải

Cha có [20 | 40], ba lá lần lượt [5], [25], [50 | 60]. Chuẩn bị đi xuống child giữa để xóa 25. Mượn khóa nào, separator nào đổi?

**Đáp án:** 50 từ anh em phải đi lên cha thay 40; 40 đi xuống cuối child giữa. Trước khi xóa, cha là [20 | 50], child giữa là [25 | 40], anh em phải là [60].

### Bài 4 — Mượn từ anh em trái

Cha có [20 | 40], các lá [5 | 10], [25], [50 | 60]. Chuẩn bị đi xuống child giữa. Kết quả sau khi mượn?

**Đáp án:** 10 đi lên cha thay 20; 20 đi xuống đầu child giữa. Cha thành [10 | 40], các lá thành [5], [20 | 25], [50 | 60].

### Bài 5 — Tính số khóa sau gộp

Với t=4, hai nút tối thiểu có bao nhiêu khóa mỗi nút? Sau khi gộp cùng separator, nút mới có bao nhiêu khóa?

**Đáp án:** Mỗi nút có t−1=3 khóa. Sau gộp: 3+1+3=7=2t−1 khóa, đúng mức tối đa.

### Bài 6 — Gộp child cuối

Một cha có hai khóa [20 | 40] và ba con [5], [25], [50]. Nếu child cuối [50] thiếu khóa và không thể mượn, phải gộp với nút nào và separator nào?

**Đáp án:** Gộp với anh em trái [25] qua separator 40. Nút nhận có [25 | 40 | 50], cha còn [20].

### Bài 7 — Xóa khóa trong nút trong bằng predecessor

Nút trong có khóa 20, cây con trái kề có ít nhất t khóa. Ta chọn predecessor nào và sau đó phải làm gì?

**Đáp án:** Chọn khóa lớn nhất trong cây con trái, thay 20 bằng khóa đó, rồi xóa bản sao predecessor ở vị trí cũ. Nếu đường đi tới predecessor có child tối thiểu, thuật toán top-down vẫn phải chuẩn bị child trước khi đi xuống.

### Bài 8 — Xóa khóa trong nút trong bằng successor

Khi nào chọn successor thay vì predecessor?

**Đáp án:** Khi cây con trái chỉ có t−1 khóa nhưng cây con phải có ít nhất t khóa. Chọn khóa nhỏ nhất cây con phải, thay khóa mục tiêu rồi xóa successor ở vị trí cũ.

### Bài 9 — Co gốc

Gốc có một khóa và hai con lá đều ở mức tối thiểu. Gộp hai con qua khóa gốc làm gốc còn bao nhiêu khóa? Cần làm gì?

**Đáp án:** Gốc cũ còn 0 khóa và một con là nút vừa gộp. Đưa nút con đó lên làm gốc mới; chiều cao giảm một.

### Bài 10 — Nút trong khi mượn khóa

Khi mượn từ anh em trái cho child là nút trong, con nào của sibling được chuyển sang child?

**Đáp án:** **Con cuối cùng** của sibling trái được chuyển thành **con đầu tiên** của child, vì nó nằm trong khoảng khóa giữa khóa cuối sibling và separator được đưa xuống.

### Bài 11 — Tìm thất bại trong top-down

Một lần xóa không tìm thấy khóa nhưng thuật toán đã mượn một khóa trên đường đi. Đây có phải lỗi không?

**Đáp án:** Không nhất thiết. Thuật toán top-down chuẩn có thể điều chỉnh nút trước khi biết khóa có tồn tại ở sâu hơn hay không. Cây vẫn hợp lệ và số khóa không đổi; nếu API cần không thay đổi cấu trúc khi tìm thất bại, hãy tìm trước một lượt.

### Bài 12 — Phân biệt B-tree và B+ tree

Vì sao không thể áp dụng nguyên xi bước thay predecessor/successor trong nút trong của B-tree cho B+ tree?

**Đáp án:** B+ tree thường lưu bản ghi ở lá, còn khóa nút trong chỉ là separator. Xóa bản ghi ở lá và cập nhật separator có quy tắc riêng; không phải xóa một bản ghi thực nằm trong nút trong như B-tree chuẩn.

---

**Ghi nhớ:** Với B-tree minimum degree t, nút không phải gốc phải có **t−1 đến 2t−1 khóa**. Khi xóa, nếu child sắp đi xuống chỉ có t−1 khóa, hãy **mượn** qua separator từ anh em có ít nhất t khóa; nếu không có anh em nào đủ khóa, **gộp** child với separator và một anh em. Khi xóa khóa trong nút trong, dùng predecessor/successor nếu một cây con đủ khóa; nếu cả hai đều tối thiểu, gộp hai cây con qua khóa đó. Nếu gốc hết khóa, đưa con duy nhất lên làm gốc mới hoặc đặt cây thành rỗng. Luôn giữ thứ tự khóa, số con và độ sâu lá nhất quán.
