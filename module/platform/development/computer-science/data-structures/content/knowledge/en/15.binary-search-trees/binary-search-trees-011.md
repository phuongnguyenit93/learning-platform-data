# Chi phí theo chiều cao và nguy cơ suy biến khi dữ liệu đã có thứ tự

Một cây tìm kiếm nhị phân (Binary Search Tree — BST) có thể tìm khóa nhanh hơn việc quét một danh sách khi cây giữ được chiều cao nhỏ. Nhưng BST cơ bản **không tự cân bằng**. Nếu lần lượt chèn các khóa đã tăng dần, mỗi khóa mới có thể trở thành con phải của khóa trước đó, biến cây thành một chuỗi dài. Khi ấy, tìm kiếm vốn thường được kỳ vọng O(log n) có thể suy giảm thành **O(n)**, còn việc xây cây bằng n lần chèn có thể tốn **O(n²)**.

Điểm quyết định chi phí của BST không chỉ là số nút n, mà là **chiều cao h**. Tìm kiếm, chèn và xóa trên BST cơ bản đi theo một đường từ gốc xuống, nên mỗi thao tác có chi phí **O(h)**. Cây cân bằng có h = O(log n); cây suy biến có h = O(n). Muốn hiệu năng dự đoán được khi dữ liệu có thứ tự hoặc do người dùng kiểm soát, cần chọn chiến lược cân bằng hay cấu trúc có thứ tự phù hợp.

Bài thuộc chương **Cây tìm kiếm nhị phân** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào mối liên hệ giữa chiều cao và chi phí, hiện tượng suy biến do thứ tự chèn, các cách giảm rủi ro và giới hạn của từng lựa chọn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu bất biến BST và giải thích vì sao thao tác tìm kiếm/chèn/xóa chỉ đi theo một đường từ gốc xuống.
2. Dùng **chiều cao h** để biểu diễn chi phí BST tổng quát thay vì mặc định mọi thao tác là O(log n).
3. Phân tích vì sao chèn khóa tăng dần hoặc giảm dần vào BST thường tạo cây lệch có h = n−1 cạnh.
4. Tính tổng số phép so sánh khi xây BST bằng cách chèn tuần tự các khóa đã có thứ tự và suy ra Θ(n²).
5. Phân biệt trường hợp xấu nhất, trường hợp trung bình và kỳ vọng dưới giả định thứ tự chèn ngẫu nhiên.
6. Cài đặt BST lặp, đo chiều cao và số phép so sánh mà không dựa vào đệ quy sâu.
7. Dựng cây cân bằng từ mảng đã sắp xếp trong O(n) khi dữ liệu tĩnh và khóa phân biệt.
8. Giải thích cách AVL và Red-Black tree dùng phép quay để duy trì chiều cao O(log n).
9. So sánh BST thường với sorted array, hash map, heap và cây tự cân bằng theo workload.
10. Chọn cấu trúc phù hợp khi dữ liệu đã có thứ tự, cập nhật liên tục hoặc đầu vào có thể mang tính đối kháng.

## 2. Bất biến BST và chiều cao cây

### 2.1. Bất biến thứ tự

Với BST chứa khóa phân biệt, tại mỗi nút có khóa k:

- Mọi khóa trong cây con trái đều **nhỏ hơn k**.
- Mọi khóa trong cây con phải đều **lớn hơn k**.
- Hai cây con cũng thỏa bất biến BST.

Ví dụ:

~~~text
                 50
               /    \
             30      70
            /  \    /  \
          20   40  60   80
~~~

Bất biến cho phép bỏ qua cả một cây con sau một phép so sánh. Khi tìm khóa x:

- Nếu x = k, tìm thấy.
- Nếu x < k, chỉ cây con trái có thể chứa x.
- Nếu x > k, chỉ cây con phải có thể chứa x.

Tương tự, khi chèn một khóa chưa tồn tại, ta đi xuống một đường cho tới liên kết con rỗng thích hợp. Khi xóa, ta tìm nút cần xóa theo cùng quy tắc, rồi xử lý tối đa hai cây con tại vị trí đó.

### 2.2. Định nghĩa chiều cao

Trong bài này:

- **Độ sâu (depth)** của gốc là 0; mỗi cạnh đi xuống làm độ sâu tăng 1.
- **Chiều cao h** của cây không rỗng là số cạnh trên đường dài nhất từ gốc tới một lá.
- Cây rỗng có h = −1 theo quy ước này.
- Cây chỉ có một nút có h = 0.

Với n nút:

\[
0 \le h \le n-1
\]

đối với cây không rỗng. Cận dưới 0 đạt ở cây một nút; cận trên n−1 đạt khi mọi nút nằm trên một đường duy nhất.

~~~text
Cây cân bằng (n=7, h=2):       Cây lệch (n=4, h=3):

          4                    1
        /   \                   \
       2     6                   2
      / \   / \                   \
     1   3 5   7                   3
                                    \
                                     4
~~~

Hai cây có cùng kiểu nút và cùng bất biến thứ tự có thể có chiều cao rất khác. BST chỉ đảm bảo **thứ tự khóa**, không tự đảm bảo **hình dạng cân bằng**.

### 2.3. Vì sao chiều cao là đại lượng chi phối?

Một thao tác tìm kiếm bắt đầu ở gốc và mỗi lần so sánh chỉ đi trái hoặc phải. Số nút tối đa được thăm trên một đường là h+1. Vì vậy:

\[
T_{\text{search}}(n)=O(h).
\]

Tìm vị trí chèn cũng đi theo một đường và dừng ở liên kết rỗng:

\[
T_{\text{insert}}(n)=O(h).
\]

Xóa cần tìm nút và có thể tìm thêm nút kế tiếp (successor) hoặc tiền nhiệm (predecessor) trong cây con, nhưng tổng số đường đi vẫn bị chặn bởi một hằng số lần chiều cao:

\[
T_{\text{delete}}(n)=O(h).
\]

Do đó, cách viết chính xác và tổng quát là **O(h)**. Chỉ khi biết h = O(log n) mới được kết luận O(log n).

## 3. Cây cân bằng và cây suy biến

### 3.1. Hình dạng cân bằng

Một cây nhị phân gần cân bằng phân bố các nút trên nhiều nhánh. Số nút có thể tăng theo cấp số nhân theo chiều sâu: ở mức d có tối đa 2^d nút. Vì thế, với cây cân bằng có n nút:

\[
h=O(\log n).
\]

Ví dụ cây hoàn hảo có 2^(h+1)−1 nút. Khi giải ngược:

\[
h=\log_2(n+1)-1.
\]

Không phải mọi cây có chiều cao logarithmic đều hoàn hảo; điều quan trọng là chiều cao vẫn bị chặn bởi một hằng số nhân với log n.

### 3.2. Cây suy biến

Một cây suy biến (degenerate BST) có hình dạng gần như danh sách liên kết: mỗi nút chỉ có một con.

~~~text
BST suy biến:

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

Với n nút, h = n−1. Tìm khóa ở cuối cây cần đi qua gần n nút; thao tác tìm kiếm, chèn hoặc xóa có thể thành O(n).

Cây vẫn là BST hợp lệ vì mọi khóa bên phải lớn hơn nút cha. **Hợp lệ về thứ tự không có nghĩa là hiệu quả về chiều cao.**

### 3.3. Suy biến có thể sang trái hoặc sang phải

Chèn khóa giảm dần tạo chuỗi con trái:

~~~text
50
/
40
/
30
/
20
/
10
~~~

Chèn khóa tăng dần tạo chuỗi con phải. Cả hai có cùng vấn đề: đường đi dài tuyến tính. Hướng lệch không quan trọng đối với bậc độ phức tạp; số nút trên đường mới là yếu tố quyết định.

## 4. Dữ liệu đã có thứ tự làm BST thường suy biến như thế nào?

### 4.1. Chèn tăng dần

Giả sử bắt đầu cây rỗng và lần lượt chèn:

~~~python
values = [10, 20, 30, 40, 50]
~~~

Mỗi giá trị mới lớn hơn mọi giá trị đã chèn. Vì vậy, khi đi từ gốc, ta luôn rẽ phải cho tới nút cuối hiện tại:

~~~text
Sau 10:       10

Sau 20:       10
                \
                 20

Sau 30:       10
                \
                 20
                   \
                    30

Sau 40:       10
                \
                 20
                   \
                    30
                      \
                       40
~~~

Sau n lần chèn, cây có n nút trên một đường, chiều cao h=n−1.

### 4.2. Chèn giảm dần

Với:

~~~python
values = [50, 40, 30, 20, 10]
~~~

mọi khóa mới nhỏ hơn gốc hiện tại, nên ta luôn đi trái. Kết quả cũng là một chuỗi dài n nút.

### 4.3. Dãy gần có thứ tự cũng có thể gây mất cân bằng

Không cần dữ liệu tăng dần hoàn toàn mới có nguy cơ. Nếu phần lớn khóa được chèn theo thứ tự tăng, một số ít phần tử chen ngang có thể chỉ tạo nhánh nhỏ mà không khôi phục chiều cao logarithmic.

Ví dụ:

~~~python
values = [10, 20, 30, 40, 50, 15, 25]
~~~

Các khóa 15 và 25 tạo thêm nhánh, nhưng hình dạng cây vẫn có thể cao hơn nhiều so với cây cân bằng cùng số nút. Phân tích hiệu năng nên dựa trên **chiều cao thực tế hoặc bảo đảm của cấu trúc**, không chỉ nhìn số lượng vài phần tử lệch.

## 5. Tổng chi phí xây BST bằng các lần chèn

### 5.1. Một phép chèn có thể cần nhiều phép so sánh

Khi chèn khóa thứ i vào cây đã có i−1 nút, chi phí là số nút trên đường tìm vị trí chèn. Với dãy tăng dần, các đường đi có độ dài:

~~~text
Chèn 10: 0 phép so sánh
Chèn 20: 1 phép so sánh
Chèn 30: 2 phép so sánh
Chèn 40: 3 phép so sánh
Chèn 50: 4 phép so sánh
~~~

Tổng:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=\Theta(n^2).
\]

Vì vậy, xây BST thường bằng cách chèn n khóa đã sắp xếp có thời gian **Θ(n²)** trong trường hợp này.

### 5.2. Không chỉ riêng thao tác tìm kiếm bị chậm

Khi cây đã lệch:

- Tìm một khóa ở cuối đường có thể O(n).
- Chèn khóa mới ở cuối có thể O(n).
- Xóa một khóa ở cuối có thể O(n).
- Tìm min/max có thể O(n) nếu phải đi tới nút trái/phải sâu nhất.
- Duyệt inorder vẫn O(n), nhưng độ sâu đệ quy của phiên bản recursive có thể O(n).

Cấu trúc vẫn trả kết quả đúng; vấn đề là chi phí không còn gần logarithmic.

### 5.3. Bảng so sánh theo hình dạng

| Thao tác | BST cân bằng, h=O(log n) | BST suy biến, h=O(n) |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Find min/max | O(log n) | O(n) |
| Predecessor/successor | O(log n) | O(n) |
| Inorder traversal | O(n) | O(n) |
| Recursive stack | O(log n) | O(n) |

Duyệt inorder phải thăm tất cả n nút nên O(n) ở cả hai hình dạng. Cân bằng không làm một lần duyệt toàn bộ trở thành O(log n); nó chủ yếu cải thiện những thao tác đi theo đường tìm kiếm.

## 6. Cài đặt BST cơ bản để quan sát số phép so sánh

Đoạn mã sau dùng BST không tự cân bằng và **bỏ qua khóa trùng**. Mục tiêu là quan sát chi phí đường đi, không phải thay thế một thư viện ordered map sản xuất.

### 6.1. Node và insert có đếm so sánh

~~~python
from dataclasses import dataclass


@dataclass(eq=False, slots=True)
class Node:
    key: int
    left: "Node | None" = None
    right: "Node | None" = None


def insert_counted(root, key):
    """Chèn khóa phân biệt; trả (root, số lần so sánh khóa)."""
    if root is None:
        return Node(key), 0

    current = root
    comparisons = 0

    while True:
        comparisons += 1

        if key == current.key:
            # Chính sách: không chèn bản sao khóa.
            return root, comparisons

        if key < current.key:
            if current.left is None:
                current.left = Node(key)
                return root, comparisons
            current = current.left
        else:
            if current.right is None:
                current.right = Node(key)
                return root, comparisons
            current = current.right
~~~

### 6.2. Xây cây và đếm tổng phép so sánh

~~~python
def build_bst(values):
    root = None
    total_comparisons = 0

    for value in values:
        root, comparisons = insert_counted(root, value)
        total_comparisons += comparisons

    return root, total_comparisons


ascending = [10, 20, 30, 40, 50]
root, count = build_bst(ascending)

assert count == 10
~~~

Với 5 khóa tăng dần, phép so sánh lần lượt là 0, 1, 2, 3, 4, tổng bằng 10. Công thức tổng quát là n(n−1)/2 khi chèn n khóa phân biệt tăng dần vào cây rỗng theo đúng thứ tự đó.

### 6.3. Tìm kiếm có đếm số phép so sánh

~~~python
def search_counted(root, target):
    current = root
    comparisons = 0

    while current is not None:
        comparisons += 1

        if target == current.key:
            return current, comparisons

        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None, comparisons


found, search_comparisons = search_counted(root, 50)

assert found is not None
assert search_comparisons == 5
~~~

Tìm 50 trong chuỗi 10→20→30→40→50 phải kiểm tra cả năm nút. Trong cây cân bằng cùng năm khóa, đường đi tới một nút có thể ngắn hơn đáng kể.

## 7. Đo chiều cao mà không dùng đệ quy

Một cách phổ biến để đo chiều cao là đệ quy:

~~~python
def height_recursive(root):
    if root is None:
        return -1
    return 1 + max(
        height_recursive(root.left),
        height_recursive(root.right),
    )
~~~

Công thức đúng theo quy ước chiều cao tính bằng cạnh, nhưng trên cây suy biến lớn, đệ quy có thể vượt giới hạn call stack của Python. Có thể đo bằng stack tường minh:

~~~python
def height_iterative(root):
    if root is None:
        return -1

    stack = [(root, 0)]
    maximum_depth = 0

    while stack:
        node, depth = stack.pop()
        maximum_depth = max(maximum_depth, depth)

        if node.left is not None:
            stack.append((node.left, depth + 1))
        if node.right is not None:
            stack.append((node.right, depth + 1))

    return maximum_depth


assert height_iterative(root) == 4
assert height_iterative(None) == -1
~~~

Hàm trên duyệt tất cả n nút nên O(n) thời gian. Stack tường minh có thể chứa các nút chờ xử lý; bộ nhớ phụ phụ thuộc hình dạng cây và trong trường hợp xấu có thể O(n). Mục tiêu ở đây là tránh **độ sâu lời gọi hàm**, không phải biến mọi phép đo chiều cao thành O(1) bộ nhớ.

Một cách khác là BFS theo tầng, đếm số tầng rồi trừ 1 theo quy ước cạnh; queue có bộ nhớ O(W), với W là độ rộng lớn nhất.

## 8. Thứ tự chèn ngẫu nhiên có giúp không?

### 8.1. Cây tìm kiếm ngẫu nhiên

Nếu các khóa phân biệt và thứ tự chèn là một **hoán vị ngẫu nhiên** của tập khóa, BST thường có chiều cao kỳ vọng O(log n). Trực giác là mỗi khóa có cơ hội trở thành gốc của các đoạn khóa, khiến cây ít có khả năng liên tục lệch về một phía như thứ tự tăng dần cố định.

Trong mô hình ngẫu nhiên lý tưởng, chi phí tìm kiếm thành công trung bình và chiều cao kỳ vọng có bậc logarithmic. Nhưng đây là **kỳ vọng theo phân phối thứ tự chèn**, không phải bảo đảm worst-case cho từng cây.

### 8.2. Randomize thứ tự chèn không phải giải pháp bảo đảm

Có những giới hạn:

- Dữ liệu đầu vào có thể bị người khác kiểm soát hoặc thứ tự ngẫu nhiên không thực sự độc lập.
- Một hoán vị ngẫu nhiên vẫn có thể tạo cây lệch với xác suất nhỏ.
- Sau nhiều lần chèn/xóa, hình dạng cây có thể không còn tương ứng với mô hình một hoán vị ngẫu nhiên đơn giản.
- Việc xáo trộn có thể tốn O(n) thời gian và bộ nhớ, và không phù hợp nếu dữ liệu phải được xử lý trực tuyến.

Vì vậy, randomize thứ tự có thể cải thiện **kỳ vọng**, nhưng nếu cần giới hạn O(log n) trong trường hợp xấu nhất, hãy dùng cấu trúc tự cân bằng.

### 8.3. Khi nào random insertion phù hợp?

Có thể chấp nhận BST thường khi:

- Dữ liệu nhỏ và ít thay đổi.
- Thứ tự chèn được xáo trộn độc lập, không do đối thủ kiểm soát.
- Ứng dụng chấp nhận hiệu năng kỳ vọng thay vì worst-case.
- Việc triển khai cây tự cân bằng không cần thiết so với chi phí vận hành.

Nếu yêu cầu độ trễ ổn định, workload lớn hoặc đầu vào không tin cậy, đừng dựa vào may mắn của thứ tự chèn.

## 9. Dựng cây cân bằng từ mảng đã sắp xếp

Nếu dữ liệu **tĩnh**, đã sắp xếp và khóa phân biệt, ta có thể chọn phần tử giữa làm gốc rồi đệ quy dựng hai nửa. Cách này tạo cây có chiều cao O(log n) trong O(n) thời gian.

### 9.1. Ý tưởng chia đôi

Với:

~~~text
[10, 20, 30, 40, 50, 60, 70]
~~~

chọn 40 làm gốc:

~~~text
          40
        /    \
      20      60
     /  \    /  \
   10   30  50   70
~~~

Mỗi cây con chứa khoảng một nửa số phần tử. Chiều cao có bậc O(log n).

### 9.2. Mã Python

~~~python
def build_balanced_from_sorted(values):
    """Dựng BST cân bằng từ list tăng nghiêm ngặt, không sửa list đầu vào."""
    if any(values[i] >= values[i + 1]
           for i in range(len(values) - 1)):
        raise ValueError("Đầu vào phải tăng nghiêm ngặt")

    def build(left, right):
        if left >= right:
            return None

        middle = (left + right) // 2
        node = Node(values[middle])
        node.left = build(left, middle)
        node.right = build(middle + 1, right)
        return node

    return build(0, len(values))


sorted_values = [10, 20, 30, 40, 50, 60, 70]
balanced = build_balanced_from_sorted(sorted_values)

assert height_iterative(balanced) == 2
~~~

### 9.3. Vì sao tổng thời gian là O(n), không phải O(n log n)?

Mỗi nút được tạo đúng một lần và mỗi lời gọi xử lý một đoạn. Công việc ngoài hai lời gọi đệ quy là O(1): tính midpoint, tạo node và nối hai con.

Ta có truy hồi:

\[
T(n)=2T(n/2)+O(1)=O(n).
\]

Cây kết quả có n nút, nên riêng việc tạo n nút đã cần Ω(n); do đó thời gian là **Θ(n)**.

### 9.4. Hạn chế

- Chỉ thích hợp khi dữ liệu có sẵn và không cần cập nhật thường xuyên.
- Đầu vào phải được sắp xếp theo đúng comparator và phải xử lý chính sách khóa trùng.
- Sau khi chèn/xóa tùy ý, cây có thể mất cân bằng vì đây không phải cấu trúc tự cân bằng.
- Hàm dựng dùng đệ quy nhưng độ sâu chỉ O(log n) khi chia đôi đúng, nên ít rủi ro hơn cây lệch.

## 10. Cây tự cân bằng: AVL và Red-Black tree

Để duy trì thao tác O(log n) ngay cả khi chèn theo thứ tự tăng dần, có thể dùng BST tự cân bằng. Hai họ phổ biến là **AVL tree** và **Red-Black tree**.

### 10.1. AVL tree

AVL duy trì chênh lệch chiều cao hai cây con của mỗi nút trong một giới hạn nhỏ, thường biểu diễn bằng **balance factor**:

\[
BF(node)=height(left)-height(right).
\]

Theo quy ước thường dùng, mỗi nút phải có BF thuộc \{-1,0,1\}. Khi chèn hoặc xóa làm mất cân bằng, cây thực hiện một hoặc hai **phép quay (rotation)** để phục hồi điều kiện.

Các trường hợp kinh điển:

- **LL:** lệch trái ở cây con trái → quay phải.
- **RR:** lệch phải ở cây con phải → quay trái.
- **LR:** lệch phải trong cây con trái → quay trái tại con, rồi quay phải tại nút.
- **RL:** lệch trái trong cây con phải → quay phải tại con, rồi quay trái tại nút.

~~~text
Quay trái tại x:

       x                         y
      / \                       / \
     A   y       ---->         x   C
        / \                   / \
       B   C                 A   B
~~~

Phép quay thay đổi liên kết nhưng **bảo toàn thứ tự inorder**, vì mọi khóa trong A < x < B < y < C theo bất biến trước và sau phép quay.

AVL thường giữ cây thấp chặt hơn, có thể hữu ích khi truy vấn nhiều; chi phí cập nhật cần duy trì balance factor và quay khi cần.

### 10.2. Red-Black tree

Red-Black tree gán màu đỏ/đen cho nút và duy trì một tập quy tắc về màu, đường đi từ gốc tới lá và quan hệ cha–con. Các quy tắc bảo đảm chiều cao cây là O(log n), dù không cân bằng chặt như AVL.

Sau chèn/xóa, cấu trúc sửa màu và thực hiện rotation để phục hồi bất biến. Nhiều thư viện ordered map/set dùng biến thể cây đỏ–đen vì hỗ trợ tìm kiếm, chèn, xóa, predecessor/successor và duyệt theo thứ tự với cận logarithmic.

### 10.3. Tại sao rotation không làm mất BST?

Xét cây con:

~~~text
       x
      / \
     A   y
        / \
       B   C
~~~

Điều kiện BST cho biết:

\[
A < x < B < y < C
\]

(theo nghĩa mọi khóa trong vùng tương ứng đều thỏa thứ tự).

Sau quay trái:

~~~text
         y
        / \
       x   C
      / \
     A   B
~~~

Thứ tự inorder vẫn là:

~~~text
A, x, B, y, C
~~~

Vì vậy rotation có thể sửa chiều cao mà không làm thay đổi quan hệ thứ tự của các khóa.

### 10.4. Bảo đảm độ phức tạp

Với AVL hoặc Red-Black tree đúng triển khai:

| Thao tác | Cận thời gian |
| --- | --- |
| Search | O(log n) worst-case |
| Insert | O(log n) worst-case |
| Delete | O(log n) worst-case |
| Floor/ceil | O(log n) worst-case |
| Predecessor/successor | O(log n) worst-case |
| Inorder traversal | O(n) |

Điểm khác biệt quan trọng là cận logarithmic không phụ thuộc vào việc đầu vào được chèn tăng dần hay giảm dần. Cấu trúc **chủ động duy trì bất biến cân bằng**.

## 11. Cấu trúc thay thế khi dữ liệu có thứ tự

Không phải lúc nào cũng cần BST tự cân bằng. Chọn theo số lần đọc, cập nhật và kiểu truy vấn.

| Cấu trúc | Tra khóa chính xác | Tìm cận/lân cận | Chèn/xóa | Khi phù hợp |
| --- | --- | --- | --- | --- |
| BST thường | O(h) | O(h) | O(h) | Dạy nguyên lý, dữ liệu nhỏ hoặc thứ tự thuận lợi |
| AVL / Red-Black | O(log n) | O(log n) | O(log n) | Cần ordered set/map và cận worst-case |
| Mảng đã sắp xếp | O(log n) | O(log n) | O(n) | Dữ liệu tĩnh, đọc nhiều |
| Hash map | O(1) kỳ vọng | Không có cận theo thứ tự trực tiếp | O(1) kỳ vọng/khấu hao | Tra chính xác theo khóa |
| Heap | Không phù hợp tìm tùy khóa | Chỉ lấy min/max toàn cục | O(log n) thêm/lấy | Ưu tiên cực trị hiện tại |
| B-tree / B+ tree | O(log n) theo số mức cây | Có truy vấn thứ tự/range | O(log n) theo số mức | Dữ liệu lớn, lưu trên đĩa hoặc database |

### 11.1. Mảng đã sắp xếp

Nếu dữ liệu tĩnh, binary search tìm khóa/cận trong O(log n). Tuy nhiên chèn một phần tử vào giữa cần dịch O(n) phần tử. Với workload gần như chỉ đọc, mảng có thể nhanh nhờ locality bộ nhớ và overhead thấp.

### 11.2. Hash map

Hash map rất tốt cho truy vấn **bằng khóa chính xác**, nhưng không giữ thứ tự khóa. Nếu cần predecessor, successor hoặc mọi khóa trong khoảng, phải xây thêm chỉ mục có thứ tự hoặc dùng ordered map.

### 11.3. Heap

Heap chỉ bảo đảm phần tử min/max nằm ở gốc (tùy loại heap), không bảo đảm toàn bộ cây con trái nhỏ hơn cây con phải theo kiểu BST. Tìm một khóa tùy ý hoặc floor/ceil không thể dựa vào heap property để đi một nhánh duy nhất.

### 11.4. B-tree và B+ tree

B-tree/B+ tree có nhiều khóa trên mỗi nút, giảm số lần truy cập mức cây và phù hợp với bộ nhớ ngoài. Cơ sở dữ liệu thường dùng B-tree family để hỗ trợ index có thứ tự và range scan. Đây là lựa chọn khi dữ liệu lớn hơn RAM hoặc chi phí I/O chi phối, thay vì chỉ tối ưu số phép so sánh trong bộ nhớ.

## 12. Chiều cao ảnh hưởng tới bộ nhớ và đệ quy

### 12.1. Đệ quy dùng call stack theo chiều cao

Một hàm search recursive:

~~~python
def search_recursive(root, target):
    if root is None or root.key == target:
        return root

    if target < root.key:
        return search_recursive(root.left, target)

    return search_recursive(root.right, target)
~~~

Số lời gọi lồng nhau tối đa O(h). Với cây cân bằng, O(log n); cây lệch, O(n). Python có giới hạn recursion, nên dữ liệu lớn có thể gây `RecursionError` ngay cả khi thuật toán đúng về mặt logic.

### 12.2. Phiên bản lặp dùng O(1) bộ nhớ phụ

~~~python
def search_iterative(root, target):
    current = root

    while current is not None:
        if target == current.key:
            return current
        if target < current.key:
            current = current.left
        else:
            current = current.right

    return None
~~~

Phiên bản này không tạo call stack theo h; nó dùng O(1) bộ nhớ phụ và O(h) thời gian. Nó không cải thiện số nút phải đi qua, nhưng tránh giới hạn đệ quy.

### 12.3. Đệ quy trong inorder traversal

Duyệt inorder recursive trên cây lệch có độ sâu gọi O(n). Nếu chỉ cần xuất toàn bộ khóa, có thể dùng stack tường minh:

~~~python
def inorder_iterative(root):
    result = []
    stack = []
    current = root

    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left

        current = stack.pop()
        result.append(current.key)
        current = current.right

    return result
~~~

Thời gian O(n), bộ nhớ stack O(h) ở cận điển hình theo đường đi; với cây lệch, O(n). Cách lặp tránh giới hạn call stack của ngôn ngữ nhưng không làm mất nhu cầu lưu các nút đang chờ.

## 13. Tác động của thứ tự chèn tới tìm kiếm trung bình

Với cây lệch tăng dần có n khóa:

- Khóa gốc cần 1 lần kiểm tra.
- Khóa thứ hai trên đường cần 2 lần.
- ...
- Khóa cuối cần n lần.

Nếu chọn ngẫu nhiên đều một trong n khóa đã lưu, số lần so sánh trung bình trong ví dụ chuỗi là:

\[
\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
=\Theta(n).
\]

Trong một cây cân bằng, độ sâu trung bình của nút thường O(log n), nên số phép so sánh trung bình có bậc logarithmic.

Cần phân biệt:

- **Trung bình trên các khóa truy vấn** của một cây cố định.
- **Kỳ vọng trên các thứ tự chèn** tạo ra cây khác nhau.
- **Worst-case** trên mọi thứ tự chèn hợp lệ.

Ba đại lượng này trả lời ba câu hỏi khác nhau. Không thể lấy một kết quả kỳ vọng của random BST để cam kết mọi cây do dữ liệu thực tế tạo ra đều cân bằng.

## 14. Khóa trùng và thứ tự chèn

Nếu khóa trùng được phép, hình dạng cây còn phụ thuộc **chính sách xử lý trùng**:

- Bỏ qua bản sao: số nút chỉ tăng khi có khóa mới.
- Ghi đè giá trị tại nút có khóa bằng: vẫn một nút cho mỗi khóa.
- Đưa khóa bằng luôn sang phải: nhiều bản sao có thể tạo chuỗi dài, nhất là khi toàn bộ đầu vào bằng nhau.
- Lưu bucket các giá trị tại một nút: cây sắp theo khóa phân biệt, bucket quản lý các bản ghi cùng khóa.
- Dùng composite key như `(key, unique_id)`: biến các bản ghi thành khóa có thứ tự phân biệt.

Ví dụ nếu tất cả n khóa đều bằng nhau và quy tắc là “bằng thì sang phải”, cây có thể suy biến thành chuỗi n nút dù dữ liệu không tăng hay giảm. Vì vậy, phân tích thứ tự chèn phải xét cả **quy tắc duplicate-key**.

Trong ứng dụng, hãy quyết định rõ một khóa có duy nhất không, cập nhật hay từ chối khi trùng, và nếu có nhiều bản ghi cùng khóa thì API floor/ceil trả một bản ghi hay cả nhóm.

## 15. Kiểm thử và đo lường suy biến

### 15.1. So sánh dãy tăng, giảm và xen kẽ

~~~python
def make_values(n, mode):
    if mode == "ascending":
        return list(range(n))
    if mode == "descending":
        return list(range(n - 1, -1, -1))
    if mode == "alternating":
        values = []
        low, high = 0, n - 1
        while low <= high:
            values.append(low)
            low += 1
            if low <= high:
                values.append(high)
                high -= 1
        return values
    raise ValueError("mode không hợp lệ")


for mode in ("ascending", "descending", "alternating"):
    values = make_values(15, mode)
    tree, comparisons = build_bst(values)
    print(mode, height_iterative(tree), comparisons)
~~~

Đây là cách quan sát định tính, không phải benchmark chuẩn. Dãy tăng/giảm chắc chắn tạo chuỗi trong BST thường với khóa phân biệt. Dãy xen kẽ có thể cho hình dạng khác, nhưng vẫn cần đo chiều cao thực.

### 15.2. Benchmark đúng cách

Khi đo hiệu năng, cần:

- Dùng cùng tập khóa cho các chiến lược khác nhau.
- Tách thời gian **xây cây** khỏi thời gian **truy vấn**.
- Đo nhiều thứ tự chèn, gồm tăng dần, giảm dần, xáo trộn và phân phối gần workload thật.
- Chạy đủ số lần và báo cáo median/percentile thay vì chỉ một lượt.
- Đo cả chiều cao, số phép so sánh, thời gian và bộ nhớ.
- Tránh so sánh code Python tự viết với thư viện native nếu mục tiêu là đo thuật toán thuần túy.
- Kiểm tra kết quả đúng trước khi so tốc độ.

Không nên kết luận “BST nhanh hơn hash map” từ một benchmark duy nhất không kiểm soát dữ liệu đầu vào và kiểu truy vấn.

## 16. Rủi ro khi đầu vào có thể bị kiểm soát

Nếu server nhận khóa từ người dùng, họ có thể gửi dữ liệu tăng dần để làm BST thường lệch nếu hệ thống chèn theo thứ tự nhận. Hậu quả:

- Truy vấn chậm dần theo số bản ghi.
- Chèn mỗi bản ghi mới phải đi đường dài hơn.
- Đệ quy có thể vượt giới hạn.
- Một request có thể tiêu thụ nhiều CPU hơn dự kiến.
- Độ trễ p95/p99 tăng dù số bản ghi không quá lớn.

Các biện pháp:

1. Dùng AVL/Red-Black tree hoặc thư viện ordered map có bảo đảm cân bằng.
2. Nếu dữ liệu tĩnh, sắp xếp rồi dựng cân bằng một lần.
3. Giới hạn số lượng/kích thước đầu vào và theo dõi chiều cao thực.
4. Dùng thuật toán lặp cho thao tác có thể gặp cây sâu.
5. Không dựa vào random insertion nếu đối thủ có thể ảnh hưởng thứ tự hoặc nếu cần worst-case guarantee.
6. Kiểm tra bất biến sau thao tác cập nhật trong môi trường phát triển và kiểm thử.

Cân bằng cây không thay thế xác thực dữ liệu hay giới hạn tài nguyên; nó giúp bảo đảm **chiều cao và chi phí đường đi**.

## 17. Những lỗi tư duy phổ biến

**Lỗi 1 — “BST luôn tìm kiếm O(log n).”** BST thường chỉ bảo đảm O(h); cây lệch có h=O(n).

**Lỗi 2 — “Dữ liệu đã sắp xếp làm BST nhanh hơn.”** Với cách chèn lần lượt vào BST không cân bằng, dữ liệu tăng/giảm dần tạo chuỗi.

**Lỗi 3 — “Chèn n khóa đều là O(n).”** Mỗi lần chèn O(h); tổng chi phí phụ thuộc hình dạng cây ở từng thời điểm. Dãy tăng dần cho tổng Θ(n²).

**Lỗi 4 — “Cây lệch không còn là BST.”** Nó vẫn thỏa bất biến thứ tự; chỉ là cấu trúc có chiều cao xấu.

**Lỗi 5 — “Một vài khóa ngẫu nhiên sẽ cân bằng cây.”** Không có bảo đảm; cần xét toàn bộ thứ tự và chiều cao.

**Lỗi 6 — “Random shuffle bảo đảm O(log n) worst-case.”** Nó chỉ hỗ trợ kỳ vọng dưới giả định phân phối phù hợp; vẫn có thể tạo cây lệch.

**Lỗi 7 — “Đệ quy và lặp có cùng giới hạn bộ nhớ.”** Đệ quy dùng call stack O(h); phiên bản lặp có thể dùng O(1) cho search hoặc stack tường minh cho traversal.

**Lỗi 8 — “Balanced tree chỉ thay đổi thứ tự traversal.”** Rotation bảo toàn inorder; mục tiêu là thay hình dạng và chiều cao mà giữ thứ tự khóa.

**Lỗi 9 — “Heap có thể thay BST cho mọi truy vấn thứ tự.”** Heap chỉ bảo đảm cực trị ở gốc, không hỗ trợ floor/ceil tùy target.

**Lỗi 10 — “Hash map có thể tìm predecessor.”** Hash map không duy trì thứ tự khóa; cần cấu trúc có thứ tự hoặc chỉ mục bổ sung.

**Lỗi 11 — “Mảng đã sắp xếp luôn tốt hơn cây.”** Binary search tốt cho dữ liệu tĩnh, nhưng chèn/xóa giữa mảng thường O(n).

**Lỗi 12 — “Bỏ qua khóa trùng không ảnh hưởng phân tích.”** Chính sách duplicate-key có thể thay đổi số nút và hình dạng cây đáng kể.

**Lỗi 13 — “Đo chiều cao bằng đệ quy an toàn cho mọi cây.”** Cây lệch lớn có thể vượt recursion limit; dùng cách lặp hoặc giới hạn dữ liệu.

**Lỗi 14 — “Đã dùng AVL thì mọi thao tác đều O(log n) bất kể code.”** Cận chỉ đúng khi implementation duy trì đầy đủ bất biến AVL; một phép cập nhật sai có thể phá cân bằng và tính đúng.

## 18. Bài tập vận dụng có đáp án

### Bài 1 — Chiều cao của cây lệch

Chèn lần lượt `[5, 10, 15, 20, 25]` vào BST rỗng, bỏ qua khóa trùng. Chiều cao theo số cạnh là bao nhiêu?

**Đáp án:** Cây là một chuỗi con phải gồm 5 nút, nên h=4.

### Bài 2 — Tổng phép so sánh

Chèn n khóa phân biệt tăng dần vào BST thường. Mỗi lần chèn cần số phép so sánh lần lượt là gì và tổng là bao nhiêu?

**Đáp án:** `0,1,2,...,n-1` nếu nút đầu tiên không cần so sánh; tổng là `n(n-1)/2 = Θ(n²)`.

### Bài 3 — Tìm kiếm cuối chuỗi

Trong BST được tạo bằng cách chèn tăng dần `[10,20,30,40,50]`, tìm 50 cần bao nhiêu lần so sánh khóa?

**Đáp án:** 5 lần, tại các nút 10, 20, 30, 40, 50.

### Bài 4 — Chi phí tổng quát

Một BST có chiều cao h. Cận thời gian tìm kiếm, chèn và xóa tổng quát là gì?

**Đáp án:** O(h) cho từng thao tác. Chỉ kết luận O(log n) khi có bảo đảm h=O(log n).

### Bài 5 — Random insertion

Một dãy khóa được xáo trộn ngẫu nhiên trước khi chèn. Có thể cam kết chiều cao luôn O(log n) không?

**Đáp án:** Không. Với mô hình hoán vị ngẫu nhiên, chiều cao kỳ vọng O(log n), nhưng worst-case vẫn O(n).

### Bài 6 — Dựng cân bằng từ mảng

Với mảng tăng nghiêm ngặt `[10,20,30,40,50,60,70]`, chọn gốc nào theo cách lấy midpoint? Chiều cao kết quả?

**Đáp án:** Chọn 40 làm gốc; hai nửa tạo thành hai cây con cân đối. Chiều cao theo cạnh là 2.

### Bài 7 — Vì sao build-balanced là O(n)?

Mỗi lời gọi tạo một nút và chia đoạn thành hai nửa. Tổng số nút được tạo là bao nhiêu?

**Đáp án:** Đúng n nút, mỗi nút tạo một lần; công việc O(1) mỗi nút nên tổng Θ(n), không phải O(n log n).

### Bài 8 — Đệ quy trên cây lệch

Một hàm recursive search có độ sâu gọi tối đa bao nhiêu trên cây lệch n nút?

**Đáp án:** O(n), có thể gây RecursionError trong Python với n đủ lớn. Phiên bản lặp tránh call stack lồng sâu.

### Bài 9 — Rotation bảo toàn điều gì?

Sau phép quay trái tại nút x, cấu trúc liên kết thay đổi. Tại sao cây vẫn là BST?

**Đáp án:** Vì quan hệ thứ tự vùng A < x < B < y < C được giữ; thứ tự inorder trước và sau quay không đổi.

### Bài 10 — Chọn cấu trúc cho dữ liệu tĩnh

Có 10 triệu khóa đã sắp xếp, gần như không cập nhật, cần tìm chính xác và tìm cận. Mảng đã sắp xếp có thể là lựa chọn tốt không?

**Đáp án:** Có. Binary search cho tìm/cận O(log n), dữ liệu liên tục có locality tốt. Cần tính chi phí O(n) nếu phải chèn/xóa giữa mảng.

### Bài 11 — Chọn cấu trúc cho tra cứu chính xác

Một cache chỉ cần ánh xạ ID duy nhất tới giá trị, không cần predecessor/range. Hash map có thể phù hợp hơn BST không?

**Đáp án:** Có. Hash map thường O(1) kỳ vọng cho tra cứu chính xác, còn BST có thêm chi phí duy trì thứ tự mà ứng dụng không dùng tới.

### Bài 12 — Khóa trùng

Nếu mọi khóa đều bằng 7 và quy tắc là “bằng thì chèn sang phải”, hình dạng cây có thể thế nào?

**Đáp án:** Có thể thành chuỗi n nút con phải. Cần chọn chính sách duplicate như bỏ qua, cập nhật, bucket hoặc composite key.

### Bài 13 — Đầu vào đối kháng

Một API nhận danh sách ID do client gửi và chèn vào BST thường. Client gửi ID tăng dần. Rủi ro hiệu năng là gì và biện pháp phù hợp?

**Đáp án:** Cây lệch, thao tác O(n), xây n phần tử O(n²), có thể tăng CPU và độ trễ. Dùng cây tự cân bằng, sorted-build khi dữ liệu tĩnh, giới hạn tài nguyên và tránh phụ thuộc thứ tự ngẫu nhiên.

### Bài 14 — Đo đúng workload

Khi benchmark BST thường và AVL, vì sao phải chạy cả thứ tự tăng dần, giảm dần, xáo trộn và dữ liệu thực tế?

**Đáp án:** Hình dạng BST thường phụ thuộc thứ tự chèn; một workload duy nhất có thể che giấu worst-case hoặc tạo lợi thế không đại diện. Cần tách thời gian xây và truy vấn, đồng thời kiểm tra kết quả đúng.

## 19. Quy trình lựa chọn cấu trúc

Trước khi dùng BST thường, hãy hỏi:

1. **Dữ liệu đến theo thứ tự nào?** Có thể tăng dần, giảm dần, gần có thứ tự hoặc do người dùng kiểm soát không?
2. **Có cần thứ tự khóa không?** Nếu chỉ tra chính xác, hash map có thể phù hợp hơn.
3. **Cần bảo đảm worst-case hay chỉ kỳ vọng?** Nếu cần O(log n) ổn định, dùng AVL/Red-Black hoặc cấu trúc có bảo đảm cân bằng.
4. **Dữ liệu tĩnh hay cập nhật liên tục?** Dữ liệu tĩnh đã sắp có thể dựng cây cân bằng hoặc dùng mảng binary search.
5. **Khóa trùng xử lý thế nào?** Unique, overwrite, bucket hay composite key.
6. **Cây có thể sâu tới đâu?** Dùng lặp hoặc stack tường minh nếu nguy cơ vượt recursion limit.
7. **Truy vấn chủ đạo là gì?** Exact lookup, predecessor/successor, range scan hay min/max toàn cục.
8. **Có đo chiều cao và chi phí thực không?** Theo dõi h, số phép so sánh, latency và phân bố đầu vào.

Tóm tắt:

- **BST thường:** đơn giản, tốt để học bất biến; chi phí phụ thuộc h.
- **BST tự cân bằng:** phù hợp khi cần thứ tự và cận O(log n) worst-case.
- **Sorted array:** phù hợp dữ liệu tĩnh, đọc nhiều, cập nhật ít.
- **Hash map:** phù hợp tra chính xác theo khóa, không cần thứ tự.
- **Heap:** phù hợp lấy cực trị ưu tiên, không phải tìm cận tùy ý.
- **B-tree family:** phù hợp chỉ mục lớn và lưu trữ ngoài RAM.

## 20. Tổng kết

Chi phí của BST được quyết định trực tiếp bởi **chiều cao h**:

- Tìm kiếm, chèn và xóa đều có chi phí **O(h)** vì đi theo một đường từ gốc xuống.
- Cây cân bằng có h=O(log n), nên các thao tác này O(log n).
- Chèn khóa đã tăng dần hoặc giảm dần vào BST không tự cân bằng có thể tạo chuỗi n nút, h=n−1; tìm kiếm xấu nhất O(n).
- Xây cây bằng n lần chèn tăng dần có tổng chi phí Θ(n²), vì các lần chèn lần lượt đi qua 0, 1, ..., n−1 nút.
- Thứ tự chèn ngẫu nhiên thường cho chiều cao kỳ vọng O(log n) dưới giả định thích hợp, nhưng không phải bảo đảm worst-case.
- Dữ liệu tĩnh đã sắp xếp có thể dựng cây cân bằng bằng cách chọn midpoint trong Θ(n).
- AVL và Red-Black tree duy trì chiều cao O(log n) qua bất biến cân bằng, đổi lại chi phí và độ phức tạp triển khai cao hơn.

Điều quan trọng là không đồng nhất **“BST đúng thứ tự”** với **“BST có hiệu năng tốt”**. Khi dữ liệu có thể đến theo thứ tự bất lợi, hãy chọn cấu trúc tự cân bằng hoặc phương án có bảo đảm phù hợp; nếu vẫn dùng BST cơ bản, phải đo và kiểm soát chiều cao thay vì mặc định mọi thao tác đều logarithmic.
