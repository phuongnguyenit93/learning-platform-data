# Tra cứu khóa và đường đi quyết định bởi phép so sánh

**Cây tìm kiếm nhị phân** (*Binary Search Tree — BST*) lưu các khóa theo một quy tắc có thứ tự: với mỗi nút, mọi khóa trong cây con trái nhỏ hơn khóa tại nút, còn mọi khóa trong cây con phải lớn hơn. Khi cần tìm một khóa, ta so sánh nó với khóa ở nút hiện tại rồi **chỉ đi tiếp một nhánh**. Mỗi phép so sánh loại bỏ toàn bộ cây con ở phía không thể chứa khóa.

Đường đi từ gốc tới nút được tìm thấy — hoặc tới vị trí rỗng nơi khóa có thể được chèn — chính là **đường đi quyết định** (*search path*). Đường đi này giải thích vì sao BST có thể tra cứu nhanh khi cây thấp, và vì sao cây bị lệch thành chuỗi lại có thể chậm như danh sách liên kết.

Bài thuộc chương **Cây tìm kiếm nhị phân** của học phần cấu trúc dữ liệu. Ta tập trung vào bất biến thứ tự, cách so sánh quyết định nhánh, tra cứu thành công/thất bại, vị trí chèn và chi phí theo chiều cao cây.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phát biểu chính xác bất biến thứ tự của BST và giải thích phạm vi áp dụng cho toàn bộ cây con.
- Theo dấu đường đi tìm kiếm bằng các quyết định **trái/phải** sau mỗi phép so sánh.
- Cài đặt tra cứu lặp, ghi lại đường đi và xác định vị trí chèn khi không tìm thấy khóa.
- Phân biệt số nút với chiều cao cây, từ đó suy ra thời gian O(h), O(log n) hoặc O(n).
- Giải thích ảnh hưởng của thứ tự chèn, dữ liệu đã sắp xếp và chính sách xử lý khóa trùng.
- So sánh BST với tìm kiếm nhị phân trên mảng đã sắp xếp và tra cứu bảng băm.
- Nhận biết giới hạn của BST thường và khi nào cần cây tự cân bằng.

## 1. Bất biến thứ tự của cây tìm kiếm nhị phân

Một BST có khóa phân biệt thỏa mãn tại mọi nút u:

- Mọi khóa trong **toàn bộ cây con trái** của u đều nhỏ hơn khóa tại u.
- Mọi khóa trong **toàn bộ cây con phải** của u đều lớn hơn khóa tại u.
- Hai cây con trái và phải cũng phải là BST theo cùng quy tắc.

Viết gọn:

\[
\forall x\in left(u): key(x)<key(u)
\]
\[
\forall y\in right(u): key(y)>key(u).
\]

Điều kiện áp dụng cho **mọi hậu duệ**, không chỉ hai con trực tiếp.

Ví dụ hợp lệ:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

- Với nút 50, mọi khóa ở trái là 20, 30, 40; tất cả nhỏ hơn 50.
- Mọi khóa ở phải là 60, 65, 70, 80; tất cả lớn hơn 50.
- Với nút 70, các khóa 60 và 65 ở cây con trái đều nhỏ hơn 70; 80 ở cây con phải lớn hơn 70.
- Với nút 60, khóa 65 nằm ở cây con phải nên lớn hơn 60.

**Không đủ** nếu chỉ kiểm tra quan hệ giữa nút và hai con trực tiếp mà bỏ qua ràng buộc tổ tiên. Ví dụ, nút 45 nằm trong cây con phải của 50 là sai, dù 45 có thể lớn hơn cha trực tiếp 40.

### Cây nhị phân không nhất thiết là BST

Một cây có mỗi nút tối đa hai con chỉ là **cây nhị phân**. Nó chỉ là BST khi tất cả quan hệ thứ tự trên được giữ.

~~~text
Cây nhị phân nhưng không phải BST:

        50
       /
      30
        \
         60   <- 60 nằm trong cây con trái của 50: vi phạm.
~~~

Cây này có cấu trúc nhị phân hợp lệ, nhưng vi phạm bất biến BST vì 60 lớn hơn 50 mà lại nằm trong cây con trái của 50.

## 2. Phép so sánh quyết định nhánh nào?

Giả sử đang đứng ở nút có khóa x và muốn tìm k:

1. Nếu k tương đương x theo quy tắc thứ tự, đã tìm thấy.
2. Nếu k < x, mọi khóa trong cây con phải đều lớn hơn x, nên không thể chứa k. Ta đi **trái**.
3. Nếu k > x, mọi khóa trong cây con trái đều nhỏ hơn x, nên không thể chứa k. Ta đi **phải**.

~~~mermaid
flowchart TD
    S["Bắt đầu tại root"] --> E{"k tương đương node.key?"}
    E -->|"Có"| F["Tìm thấy"]
    E -->|"Không"| L{"k < node.key?"}
    L -->|"Có"| LL["Đi sang left"]
    L -->|"Không"| RR["Đi sang right"]
    LL --> N{"Con trái tồn tại?"}
    RR --> M{"Con phải tồn tại?"}
    N -->|"Có"| S
    M -->|"Có"| S
    N -->|"Không"| X["Không tìm thấy: vị trí trái rỗng"]
    M -->|"Không"| Y["Không tìm thấy: vị trí phải rỗng"]
~~~

Mỗi phép so sánh quyết định **một nhánh duy nhất**. Đây là điểm cốt lõi của BST: không cần duyệt cả hai cây con như khi tìm kiếm một giá trị trong cây nhị phân bất kỳ.

### Đường đi là một chuỗi quyết định

Ta có thể ghi:

- **L** khi đi sang trái.
- **R** khi đi sang phải.

Ví dụ đường đi **RLR** nghĩa là từ gốc đi phải, trái, rồi phải. Chuỗi này mô tả vị trí tương đối của nút trong cây, miễn là cấu trúc không thay đổi.

Đường đi có thể kết thúc theo hai cách:

- **Thành công:** gặp nút có khóa tương đương khóa cần tìm.
- **Thất bại:** nhánh được chọn trỏ tới None. Vị trí rỗng đó là nơi khóa có thể được chèn để giữ bất biến BST.

## 3. Theo dấu một lần tìm kiếm cụ thể

Dùng BST ví dụ:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

Tìm khóa **65**:

| Bước | Khóa tại nút | So sánh | Quyết định | Nút kế tiếp |
|---:|---:|---|---|---:|
| 1 | 50 | 65 > 50 | R | 70 |
| 2 | 70 | 65 < 70 | L | 60 |
| 3 | 60 | 65 > 60 | R | 65 |
| 4 | 65 | 65 tương đương 65 | Dừng | Tìm thấy |

Đường đi là:

\[
50 \xrightarrow{R}70\xrightarrow{L}60\xrightarrow{R}65.
\]

Tìm khóa **62**:

| Bước | Khóa tại nút | So sánh | Quyết định | Nút kế tiếp |
|---:|---:|---|---|---|
| 1 | 50 | 62 > 50 | R | 70 |
| 2 | 70 | 62 < 70 | L | 60 |
| 3 | 60 | 62 > 60 | R | 65 |
| 4 | 65 | 62 < 65 | L | None |

Đường đi quyết định là **RLRL** và kết quả **không tìm thấy**. Nút 65 là cha cuối cùng; con trái của 65 đang rỗng. Nếu chèn 62, ta đặt nó vào đúng vị trí đó.

**Không cần quay lại kiểm tra các nhánh đã bỏ qua.** Bất biến thứ tự đã chứng minh rằng các nhánh đó không thể chứa khóa cần tìm.

## 4. Tra cứu lặp bằng Python

Ta dùng nút có khóa nguyên và hai tham chiếu left, right. Ví dụ chọn chính sách **mỗi khóa chỉ xuất hiện một lần**; chèn khóa đã tồn tại sẽ không tạo nút mới.

~~~python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(eq=False)
class Node:
    key: int
    left: Node | None = None
    right: Node | None = None


def search(root: Node | None, key: int) -> Node | None:
    current = root

    while current is not None:
        if key == current.key:
            return current
        if key < current.key:
            current = current.left
        else:
            current = current.right

    return None


root = Node(
    50,
    left=Node(30, Node(20), Node(40)),
    right=Node(70, Node(60, None, Node(65)), Node(80)),
)

assert search(root, 65) is not None
assert search(root, 65).key == 65
assert search(root, 62) is None
assert search(root, 20).key == 20
assert search(root, 99) is None
~~~

Vòng lặp chỉ giữ một tham chiếu current. Ở mỗi bước, nó kiểm tra nút hiện tại và thay current bằng một con duy nhất. Khi current là None, đường đi đã đến một vị trí rỗng và không còn khóa nào cần xét.

### Ghi lại đường đi

Trong thực tế, ghi lại đường đi giúp giải thích kết quả, hiển thị giao diện hoặc tìm cha của vị trí chèn:

~~~python
def search_with_path(
    root: Node | None,
    key: int,
) -> tuple[Node | None, str]:
    current = root
    path: list[str] = []

    while current is not None:
        if key == current.key:
            return current, "".join(path)

        if key < current.key:
            path.append("L")
            current = current.left
        else:
            path.append("R")
            current = current.right

    return None, "".join(path)


found, path = search_with_path(root, 65)
assert found is not None and found.key == 65
assert path == "RLR"

missing, missing_path = search_with_path(root, 62)
assert missing is None
assert missing_path == "RLRL"
~~~

Hàm trả về:

- Nút tìm thấy và đường đi nếu thành công.
- None và đường đi đã đi nếu thất bại.

Trong ví dụ, search_with_path(root, 62) trả (None, "RLRL"). Đường đi thất bại không chỉ cho biết khóa không tồn tại; nó còn cho biết **nhánh rỗng cuối cùng** mà phép chèn sẽ sử dụng.

## 5. Tại sao tìm kiếm thất bại vẫn cho biết vị trí chèn?

BST giữ các khóa theo bất biến thứ tự. Nếu tìm khóa k nhưng kết thúc ở parent.left is None, điều đó có nghĩa:

- k < parent.key.
- Mọi nút ở cây con trái hiện tại đều đã bị loại khỏi đường tìm kiếm hoặc không tồn tại.
- Đặt k vào liên kết trái rỗng sẽ giữ thứ tự so với parent và mọi tổ tiên.

Tương tự, nếu kết thúc ở parent.right is None thì k > parent.key và ta chèn vào liên kết phải.

~~~text
Tìm 62:

        50
          \
           70
          /
         60
           \
            65
           /
          None  <- vị trí chèn 62
~~~

### Cài đặt insert lặp

~~~python
def insert(root: Node | None, key: int) -> tuple[Node, bool]:
    """Trả về (root mới, inserted).

    Khóa trùng không tạo nút thứ hai.
    """
    if root is None:
        return Node(key), True

    current = root

    while True:
        if key == current.key:
            return root, False

        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, True
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root, True
            current = current.right


root, inserted = insert(root, 62)
assert inserted
assert search(root, 62) is not None

root, inserted_again = insert(root, 62)
assert not inserted_again
~~~

Điểm quan trọng là **insert đi đúng đường tìm kiếm**. Nó không cần tìm vị trí bằng cách duyệt toàn cây, và cũng không cần dịch các phần tử như chèn vào giữa mảng đã sắp xếp. Khi khóa đã tồn tại, ví dụ trả False để thể hiện chính sách không thêm trùng.

### Nếu cần lưu giá trị đi kèm khóa

Một map dựa trên BST có thể lưu (key, value) trong nút. Khi tìm thấy khóa, ta cập nhật value; khi không tìm thấy, ta tạo nút mới. Khóa vẫn là trường quyết định thứ tự; không được dùng giá trị đi kèm để chọn nhánh.

## 6. Bất biến toàn cục và giới hạn của phép so sánh cục bộ

Một lỗi phổ biến là chỉ kiểm tra quan hệ giữa nút và hai con trực tiếp. Ví dụ:

~~~text
        50
       /
      30
        \
         60
~~~

Ở nút 30, 60 là con phải nên 60 > 30. Nhưng 30 nằm trong cây con trái của 50, vì vậy **mọi hậu duệ của 30 phải nhỏ hơn 50**. Nút 60 vi phạm bất biến toàn cục.

Một cách xác minh tổng quát là truyền **khoảng giới hạn** từ tổ tiên xuống:

- Cây con trái của 50 nhận giới hạn trên 50.
- Cây con phải của 50 nhận giới hạn dưới 50.
- Khi đi trái từ nút x, giới hạn trên mới là x.
- Khi đi phải từ nút x, giới hạn dưới mới là x.

Với khóa phân biệt và bất biến nghiêm ngặt, mỗi nút phải nằm trong khoảng mở (low, high) phù hợp.

~~~python
def is_valid_bst(
    node: Node | None,
    low: int | None = None,
    high: int | None = None,
) -> bool:
    if node is None:
        return True

    if low is not None and node.key <= low:
        return False
    if high is not None and node.key >= high:
        return False

    return (
        is_valid_bst(node.left, low, node.key)
        and is_valid_bst(node.right, node.key, high)
    )


assert is_valid_bst(root)

invalid = Node(50, left=Node(30, right=Node(60)))
assert not is_valid_bst(invalid)
~~~

Hàm kiểm tra trên dùng đệ quy, thời gian O(n), bộ nhớ stack O(h). Nó là ví dụ kiểm tra **toàn cục**, khác với phép search vốn chỉ đi theo một đường O(h).

Với khóa tổng quát có thể chứa giá trị biên hợp lệ, dùng None để biểu thị không có giới hạn thay vì chọn một số cực tiểu/cực đại giả định. Trong hệ thống thực, cũng cần xác định rõ cách xử lý NaN hoặc kiểu dữ liệu không tạo ra thứ tự toàn phần.

## 7. So sánh khóa: điều kiện để đường đi có ý nghĩa

BST cần một quy tắc so sánh nhất quán. Với số nguyên, phép < và > dễ hiểu. Với đối tượng, ta cần một **thứ tự nghiêm ngặt và nhất quán**:

- Nếu a < b thì không thể đồng thời có b < a.
- Nếu a < b và b < c thì phải có a < c.
- Hai khóa được xem là tương đương theo thứ tự khi không có khóa nào nhỏ hơn khóa kia.

Mã minh họa dùng phép == trước rồi mới dùng <. Với các kiểu người dùng tự định nghĩa, cần bảo đảm == nhất quán với thứ tự. Một cách tổng quát hơn là dùng hàm comparator trả về âm, 0 hoặc dương:

~~~python
def compare(a: int, b: int) -> int:
    if a < b:
        return -1
    if b < a:
        return 1
    return 0
~~~

Nếu comparator nói hai khóa tương đương, BST có thể coi chúng là **cùng một khóa logic**. Nếu thứ tự không nhất quán, đường tìm kiếm có thể đi sai nhánh và bỏ qua nút đã tồn tại.

### Khóa trùng: phải chọn chính sách

Bài này dùng **unique-key BST**: mỗi khóa chỉ xuất hiện một lần. Khi insert khóa trùng, không tạo nút mới.

Các hệ thống khác có thể chọn:

1. **Đếm số lần xuất hiện** bằng trường count trong nút.
2. **Lưu danh sách giá trị** cho cùng một khóa.
3. Đặt khóa trùng về một phía, ví dụ luôn sang phải — nhưng phải duy trì quy tắc đó nhất quán trong insert, search, delete và validate.
4. Dùng khóa ghép (key, unique_id) để tạo thứ tự phân biệt.

Không có chính sách khóa trùng nào tự đúng cho mọi ứng dụng. Nếu dùng quy tắc “bằng thì sang phải” nhưng hàm kiểm tra BST lại đòi mọi khóa cây phải nghiêm ngặt lớn hơn, hai hợp đồng sẽ mâu thuẫn.

## 8. Độ phức tạp phụ thuộc chiều cao cây

Đặt n là số nút trong cây và h là chiều cao tính bằng **số cạnh** trên đường dài nhất từ gốc tới lá.

Một phép tìm kiếm đi qua tối đa h+1 nút (tính cả gốc và nút cuối), do đó:

\[
T_{\text{search}}(n)=O(h+1).
\]

Với quy ước chiều cao đếm cạnh, cây một nút có h=0 nhưng search vẫn phải thăm một nút. Vì vậy cách viết O(h+1) tránh nhầm trường hợp cây một nút.

### Cây cân bằng

Nếu cây được cân bằng sao cho chiều cao O(log n), đường tìm kiếm có:

\[
T_{\text{search}}=O(\log n).
\]

Ví dụ cây gần cân bằng:

~~~text
          50
        /    \
      30      70
     / \     / \
   20  40   60  80
~~~

Mỗi quyết định loại bỏ một cây con lớn, vì thế số bước tăng theo số tầng.

### Cây lệch

Nếu chèn dữ liệu đã sắp xếp vào BST không tự cân bằng theo thứ tự 10, 20, 30, 40, 50:

~~~text
10
  \
   20
     \
      30
        \
         40
           \
            50
~~~

Cây có h=n-1. Tìm 50 phải thăm n nút; tìm một khóa lớn hơn tất cả cũng phải đi hết chuỗi tới liên kết rỗng cuối. Chi phí là **O(n)**.

| Trạng thái cây | Chiều cao | Search / insert theo đường đi |
|---|---:|---:|
| Cân bằng | O(log n) | O(log n) |
| Lệch thành chuỗi | O(n) | O(n) |
| Tổng quát | h | O(h+1) |

**BST thường không tự bảo đảm cân bằng.** Nếu ứng dụng cần cận O(log n) xấu nhất, cần cấu trúc tự cân bằng như AVL hoặc Red–Black Tree, hoặc dùng cấu trúc khác có bảo đảm phù hợp.

## 9. Thứ tự chèn ảnh hưởng hình dạng cây

Với BST không cân bằng, cùng một tập khóa có thể tạo hình dạng khác nhau tùy thứ tự chèn.

Tập khóa {20, 10, 30, 5, 15, 25, 35}:

- Chèn 20, 10, 30, 5, 15, 25, 35 tạo cây cân bằng.
- Chèn 5, 10, 15, 20, 25, 30, 35 tạo một chuỗi lệch phải.
- Chèn theo thứ tự giảm dần tạo chuỗi lệch trái.

~~~text
Thứ tự gần cân bằng:          Thứ tự tăng dần:

        20                         5
       /  \                         \
     10    30                       10
    / \   / \                        \
   5  15 25 35                       15
                                       \
                                        20
                                          \
                                           ...
~~~

Nếu thứ tự chèn là một hoán vị ngẫu nhiên của các khóa phân biệt, chiều cao và đường tìm kiếm **kỳ vọng** thường là O(log n) trong mô hình BST ngẫu nhiên. Nhưng điều đó không phải bảo đảm xấu nhất; dữ liệu thực có thể đến theo thứ tự có cấu trúc hoặc bị đối thủ lựa chọn.

Xáo trộn thứ tự chèn có thể giảm rủi ro trong một số ứng dụng, nhưng không thay thế cây tự cân bằng nếu cần bảo đảm worst-case.

## 10. Tìm kiếm thành công và thất bại

Tra cứu thành công dừng khi tìm thấy khóa. Tra cứu thất bại dừng khi nhánh quyết định không có nút.

Ví dụ tìm 62 kết thúc ở liên kết trái rỗng của 65. Vị trí đó có thể dùng cho insert mà không cần tìm lại từ gốc.

| Trường hợp | Điểm dừng | Thông tin thu được |
|---|---|---|
| Thành công | Nút có khóa tương đương | Có nút và đường đi tới nó. |
| Thất bại vì cây rỗng | Root là None | Khóa sẽ trở thành gốc nếu chèn. |
| Thất bại ở con trái rỗng | parent.left is None | Khóa nhỏ hơn parent, vị trí chèn bên trái. |
| Thất bại ở con phải rỗng | parent.right is None | Khóa lớn hơn parent, vị trí chèn bên phải. |

Trong BST unique-key, nếu khóa đã tồn tại, insert có thể cập nhật value hoặc báo không chèn tùy API. Nếu khóa chưa tồn tại, **đường đi thất bại xác định duy nhất vị trí lá mới**.

### Một lần search có thể trả cả cha và hướng

~~~python
def find_insert_position(
    root: Node | None,
    key: int,
) -> tuple[Node | None, str | None, Node | None]:
    """Trả (parent, side, found).

    side là 'L' hoặc 'R' khi key chưa có và root không rỗng.
    Nếu cây rỗng: (None, None, None).
    Nếu key tồn tại: (parent của nút tìm thấy, None, found).
    """
    parent = None
    current = root
    side = None

    while current is not None:
        if key == current.key:
            return parent, None, current

        parent = current
        if key < current.key:
            side = "L"
            current = current.left
        else:
            side = "R"
            current = current.right

    return parent, side, None


position_root = Node(
    50,
    left=Node(30, Node(20), Node(40)),
    right=Node(70, Node(60, None, Node(65)), Node(80)),
)

parent, side, found = find_insert_position(position_root, 62)
assert found is None
assert parent is not None and parent.key == 65
assert side == "L"

parent, side, found = find_insert_position(position_root, 65)
assert found is not None and found.key == 65
assert side is None
~~~

Hàm này không tự tạo nút. Nó trả **vị trí logic** để API insert có thể dùng. Nếu cấu trúc thay đổi giữa lúc tìm và lúc chèn trong môi trường đa luồng, vị trí đó có thể mất hiệu lực; cần đồng bộ hoặc gộp thao tác tìm và gắn nút trong cùng một vùng bảo vệ.

## 11. Search đệ quy và search lặp

Một phiên bản đệ quy ngắn:

~~~python
def search_recursive(root: Node | None, key: int) -> Node | None:
    if root is None or root.key == key:
        return root

    if key < root.key:
        return search_recursive(root.left, key)

    return search_recursive(root.right, key)


assert search_recursive(root, 65).key == 65
assert search_recursive(root, 99) is None
~~~

Cả đệ quy và lặp đều thăm cùng một đường đi, nên thời gian O(h+1).

| Cách cài đặt | Thời gian | Bộ nhớ phụ trợ | Đánh đổi |
|---|---:|---:|---|
| Lặp | O(h+1) | O(1) | Không dùng call stack; dễ ghi parent/path. |
| Đệ quy | O(h+1) | O(h+1) | Mã ngắn; cây lệch rất sâu có thể vượt giới hạn đệ quy. |

Nếu cần search trên cây có thể sâu hàng trăm nghìn nút, phiên bản lặp thường an toàn hơn trong Python. Với AVL/Red–Black Tree, chiều cao bị chặn O(log n), nên độ sâu đệ quy thường nhỏ hơn đáng kể, dù vẫn cần xét môi trường và API.

## 12. BST so với tìm kiếm nhị phân trên mảng và bảng băm

Ba cấu trúc có thể phục vụ tra cứu nhưng đường đi và bảo đảm khác nhau:

| Cấu trúc | Cách quyết định | Tra cứu điển hình | Trường hợp xấu nhất | Hỗ trợ thứ tự |
|---|---|---:|---:|---|
| **BST thường** | So với nút hiện tại, chọn trái/phải | O(h), cân bằng thì O(log n) | O(n) khi lệch | Có, inorder cho khóa tăng dần |
| **Mảng đã sắp xếp** | So sánh với phần tử giữa, thu hẹp nửa khoảng | O(log n) | O(log n) cho tìm kiếm | Có, truy cập theo chỉ số O(1) |
| **Bảng băm** | Hash rồi xử lý va chạm | O(1) kỳ vọng theo giả định | Có thể O(n) tùy xử lý va chạm | Không bảo đảm thứ tự khóa |

Mảng đã sắp xếp tìm kiếm nhanh nhưng chèn/xóa giữa mảng thường O(n) do dịch phần tử. BST cho phép chèn/xóa theo đường đi mà không dịch cả mảng, nhưng BST thường có thể lệch. Bảng băm phù hợp tra cứu theo khóa khi không cần thứ tự, nhưng không hỗ trợ truy vấn khoảng hoặc duyệt khóa tăng dần tự nhiên như BST.

Nếu workload cần **tìm khóa, lấy predecessor/successor, truy vấn khoảng, min/max và duyệt có thứ tự**, cây tìm kiếm cân bằng thường đáng cân nhắc. Nếu chỉ cần map theo khóa và không cần thứ tự, hash table thường là lựa chọn trực tiếp.

## 13. Giới hạn khi khóa thay đổi và khi có nhiều luồng

### Không sửa khóa sau khi đã đặt trong cây

Vị trí của một nút phụ thuộc vào khóa và mọi ràng buộc từ tổ tiên. Nếu sửa node.key tại chỗ, nút có thể nằm sai cây con và phá bất biến BST.

Ví dụ nút 40 đang ở cây con trái của 50. Nếu đổi khóa của nút thành 60 mà không tháo/chèn lại, 60 vẫn nằm trong cây con trái của 50 — sai.

Cách an toàn:

1. Xóa nút khỏi BST theo API.
2. Thay khóa hoặc tạo nút mới.
3. Chèn lại theo khóa mới.

### So sánh phải ổn định

Nếu hàm comparator thay đổi kết quả trong lúc các khóa đã lưu, cùng một khóa có thể đi một nhánh khác khi tìm lại. BST không thể bảo đảm tra cứu đúng nếu **quan hệ thứ tự không ổn định**.

### Đồng thời

Một luồng đang tìm có thể đọc con trỏ trái/phải trong lúc luồng khác thay đổi liên kết. Không có khóa hoặc cơ chế đồng bộ thích hợp, luồng đọc có thể thấy cấu trúc ở trạng thái trung gian. Cần dùng lock, API concurrent tree hoặc cơ chế snapshot theo hợp đồng hệ thống; chỉ vì search không sửa dữ liệu không có nghĩa nó tự an toàn khi một luồng khác đang sửa.

## 14. Những lỗi thường gặp

1. **Chỉ kiểm tra con trực tiếp:** bỏ qua ràng buộc từ tổ tiên và chấp nhận cây sai.
2. **Đi cả hai nhánh khi search:** BST chỉ cần chọn một nhánh theo so sánh; đi cả hai là duyệt cây, mất lợi ích.
3. **Đảo trái/phải:** với key < node.key phải đi trái.
4. **Dừng khi gặp nút lá mà không kiểm tra liên kết cần đi:** nếu khóa nhỏ hơn lá thì vị trí chèn có thể là left; nếu lớn hơn là right.
5. **Không định nghĩa khóa trùng:** insert và validate có thể áp dụng hai quy tắc khác nhau.
6. **Dùng phép equality không tương thích với comparator:** khóa được coi bằng nhau nhưng search đi nhánh khác.
7. **Cho rằng BST luôn O(log n):** BST thường không tự cân bằng.
8. **Bỏ qua thứ tự chèn:** dữ liệu tăng/giảm dần có thể tạo cây lệch.
9. **Nhầm chiều cao với số nút:** chiều cao đếm cạnh trong bài này; đường dài n nút có h=n-1.
10. **Tính O(h) rồi quên cây một nút:** dùng O(h+1) rõ ràng hơn với quy ước height lá 0.
11. **Dùng giá trị sentinel không an toàn cho giới hạn:** dùng None/kiểu Option khi kiểm tra khoảng.
12. **Sửa khóa tại chỗ:** vị trí cũ có thể vi phạm bất biến.
13. **Không giữ cha hoặc hướng khi cần insert:** có thể phải tìm lại đường đi không cần thiết.
14. **Dùng recursion cho cây cực sâu:** có thể gặp RecursionError; dùng vòng lặp.
15. **Cho rằng search thất bại không hữu ích:** nó xác định vị trí rỗng cho thao tác chèn.
16. **Không đồng bộ khi cập nhật liên kết:** search có thể quan sát cấu trúc đang sửa dở.

## 15. Bài tập tự kiểm tra

Dùng cây BST sau cho các câu 1–6:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
           20  40  60  80
                    \
                     65
~~~

**Câu 1.** Tìm khóa 65. Ghi từng nút được thăm, phép so sánh và đường đi L/R.

**Câu 2.** Tìm khóa 62. Đường đi kết thúc ở đâu? Nếu chèn 62, nó trở thành con trái hay con phải của nút nào?

**Câu 3.** Tìm khóa 20 và 99. Đường đi nào ngắn hơn? Vì sao không thể kết luận mọi khóa nhỏ hơn luôn được tìm nhanh hơn?

**Câu 4.** Cây có bao nhiêu nút và chiều cao theo số cạnh là bao nhiêu? Đường tìm kiếm dài nhất có thể thăm tối đa bao nhiêu nút?

**Câu 5.** Vì sao nút 60 có thể nằm ở cây con phải của 30 trong một BST khác mà vẫn hợp lệ, nhưng không thể nằm trong cây con trái của 50 trong cây đang xét?

**Câu 6.** Nếu đổi khóa nút 40 thành 55 tại chỗ, bất biến nào bị phá? Nêu cách cập nhật đúng.

**Câu 7.** Viết công thức hoặc mô tả thuật toán xác định nhánh tìm kiếm khi khóa nhỏ hơn, lớn hơn hoặc tương đương khóa nút hiện tại.

**Câu 8.** Một BST được tạo bằng cách chèn lần lượt 10, 20, 30, 40, 50. Hình dạng cây ra sao và search khóa 50 cần bao nhiêu lần so sánh?

**Câu 9.** Phân biệt cây nhị phân và BST. Một cây có tối đa hai con mỗi nút có tự động là BST không?

**Câu 10.** Tại sao tìm kiếm thất bại trong BST có thể xác định chính xác vị trí chèn mà không cần duyệt lại cây?

**Câu 11.** Một kiểu khóa tùy chỉnh có a < b và b < c nhưng comparator lại trả c < a. Đường tìm kiếm có còn đáng tin cậy không? Thuộc tính nào của thứ tự bị vi phạm?

**Câu 12.** So sánh bộ nhớ phụ trợ của search lặp và search đệ quy trên cây có chiều cao h.

**Câu 13.** Khi nào bảng băm phù hợp hơn BST, và khi nào BST cân bằng phù hợp hơn bảng băm?

### Gợi ý đáp án

1. Thăm 50 (65>50, R), 70 (65<70, L), 60 (65>60, R), 65 (bằng, dừng). Đường đi **RLR**.
2. Thăm 50→70→60→65; tại 65, 62<65 nên đi trái và gặp None. Chèn làm **con trái của 65**, đường đi thất bại **RLRL**.
3. 20 đi **LL**; 99 đi **RR** và kết thúc ở con phải rỗng của 80. Trong cây này 20 nhanh hơn 99 theo số bước, nhưng độ dài phụ thuộc hình dạng và vị trí cụ thể, không chỉ phụ thuộc khóa lớn/nhỏ.
4. **8 nút**, chiều cao **3 cạnh** (đường 50→70→60→65). Đường dài nhất thăm tối đa **h+1=4 nút** trong cây hiện tại.
5. Nút 60 ở cây con phải của 30 chỉ hợp lệ nếu nó vẫn thỏa mọi giới hạn của tổ tiên. Nếu 30 nằm trong cây con trái của 50, 60>50 nên không thể ở bất kỳ đâu trong cây con đó.
6. 55 nằm trong cây con trái của 50 nhưng lớn hơn 50, phá bất biến toàn cục. Xóa nút 40 theo API rồi chèn lại khóa 55 ở vị trí mới.
7. Nếu tương đương thì tìm thấy; nếu khóa nhỏ hơn thì đi left; nếu lớn hơn thì đi right; nếu liên kết được chọn là None thì thất bại hoặc là vị trí chèn.
8. Thành chuỗi lệch phải: 10→20→30→40→50. Tìm 50 cần **5 phép so sánh**.
9. Cây nhị phân chỉ giới hạn tối đa hai con. BST còn yêu cầu mọi khóa trong cây con trái nhỏ hơn và cây con phải lớn hơn theo bất biến toàn cục; không phải cây nhị phân nào cũng là BST.
10. Mỗi phép so sánh loại bỏ một phía; đường tìm đi đến đúng liên kết rỗng nơi khóa phải được đặt để giữ thứ tự.
11. Không đáng tin cậy. Tính **bắc cầu** của thứ tự bị vi phạm; có thể dẫn tới các quyết định mâu thuẫn và bỏ sót khóa.
12. Search lặp dùng **O(1)** bộ nhớ phụ trợ; đệ quy dùng **O(h+1)** cho call stack.
13. Hash table phù hợp tra cứu theo khóa không cần thứ tự và có O(1) kỳ vọng theo giả định hash/tải. BST cân bằng phù hợp khi cần thứ tự, predecessor/successor, truy vấn khoảng và cận O(log n) xấu nhất.

## Ghi nhớ

Trong BST, **mỗi phép so sánh quyết định một nhánh**: khóa nhỏ hơn đi trái, lớn hơn đi phải, tương đương thì tìm thấy theo chính sách khóa đã chọn. Đường đi từ gốc tới nút hoặc tới liên kết rỗng là **search path**; nếu thất bại, điểm rỗng cuối cùng cũng chính là vị trí có thể chèn khóa mà không phải tìm lại.

Bất biến phải đúng trên **toàn bộ cây con**, không chỉ hai con trực tiếp: mọi khóa ở trái nhỏ hơn nút hiện tại, mọi khóa ở phải lớn hơn. Với cây có chiều cao h tính bằng cạnh, tìm kiếm và chèn đi theo **O(h+1)** nút; cây cân bằng cho O(log n), còn BST thường có thể lệch và tốn O(n).

Hãy chọn BST khi cần giữ thứ tự và hỗ trợ các truy vấn có thứ tự; nếu cần bảo đảm O(log n) xấu nhất, dùng cây tự cân bằng. Với mọi cài đặt, phải thống nhất comparator, chính sách khóa trùng và không sửa khóa tại chỗ khi nó đang nằm trong cây.
