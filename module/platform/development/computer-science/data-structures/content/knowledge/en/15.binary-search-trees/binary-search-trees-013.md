# Kiểm tra BST bằng miền khóa hợp lệ thay vì chỉ so sánh con trực tiếp

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây tìm kiếm nhị phân

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phát biểu bất biến BST trên **toàn bộ cây con**, không chỉ quan hệ giữa một nút và hai con trực tiếp.
2. Giải thích vì sao kiểm tra từng cặp cha-con có thể chấp nhận nhầm một cây sai.
3. Kiểm tra BST bằng cách truyền **cận dưới và cận trên hợp lệ** từ tổ tiên xuống từng nút.
4. Cài đặt bộ kiểm tra bằng **đệ quy** và **stack tường minh**, xử lý đúng cây rỗng và cây lệch sâu.
5. Định nghĩa chính sách khóa trùng, biên bao gồm/không bao gồm và cách comparator ảnh hưởng tới phép kiểm tra.
6. Phân tích thời gian O(n), bộ nhớ O(h), và chọn phép kiểm tra phù hợp với dữ liệu thực tế.

## 1. Bài toán: một cây trông có vẻ đúng nhưng thật ra sai

Xét cây:

~~~text
          10
         /  \
        5    15
         \
          12
~~~

Nếu chỉ so sánh mỗi nút với **hai con trực tiếp**:

- 5 nhỏ hơn 10: đúng.
- 15 lớn hơn 10: đúng.
- 12 lớn hơn 5: đúng.

Mọi cặp cha-con đều có vẻ hợp lệ. Nhưng cây này **không phải BST**: nút 12 nằm trong cây con trái của 10, nên nó phải nhỏ hơn 10. Thực tế 12 lớn hơn 10.

Một BST không chỉ yêu cầu:

~~~text
left.key < node.key < right.key
~~~

cho các con trực tiếp. Quy tắc đúng là:

> **Mọi khóa trong toàn bộ cây con trái phải nhỏ hơn khóa của nút; mọi khóa trong toàn bộ cây con phải phải lớn hơn khóa của nút.**

Vì vậy, khi kiểm tra một nút, ta phải mang theo các ràng buộc mà **tất cả tổ tiên** đã đặt ra.

## 2. Bất biến BST là ràng buộc toàn cục

Với BST chứa khóa phân biệt và dùng thứ tự tăng nghiêm ngặt:

~~~text
                 x
               /   \
              /     \
       mọi khóa     mọi khóa
       trong trái   trong phải
          < x          > x
~~~

Một cách phát biểu tương đương là: với mỗi nút x:

- Mọi nút thuộc cây con trái của x có khóa nhỏ hơn x.
- Mọi nút thuộc cây con phải của x có khóa lớn hơn x.
- Hai cây con trái và phải tự chúng cũng là BST.

### 2.1. Ràng buộc truyền từ tổ tiên

Ví dụ:

~~~text
              20
             /  \
           10    30
             \
              15
                \
                 18
~~~

Khi đi từ root 20 sang trái, mọi nút trong nhánh đó phải **nhỏ hơn 20**. Đi tiếp từ 10 sang phải, nút ở nhánh phải của 10 phải lớn hơn 10, nhưng vẫn phải nhỏ hơn 20.

Vì vậy, miền hợp lệ của nút 15 là:

~~~text
10 < key(15) < 20
~~~

Khi đi tiếp sang phải từ 15, miền của nút 18 được thu hẹp:

~~~text
15 < key(18) < 20
~~~

Ràng buộc từ root 20 vẫn còn hiệu lực dù ta đã đi sâu qua nhiều tầng. Mỗi bước xuống cây chỉ **thu hẹp** miền khóa hợp lệ, không xóa ràng buộc của tổ tiên.

### 2.2. Miền khóa là gì?

Ta mô tả các giới hạn mà một nút phải thỏa bằng hai cận:

- **lower bound:** giới hạn dưới; khóa phải lớn hơn cận này (trong BST khóa phân biệt).
- **upper bound:** giới hạn trên; khóa phải nhỏ hơn cận này.

Miền hợp lệ thường được viết:

~~~text
lower < node.key < upper
~~~

Ở root, chưa có giới hạn dưới hoặc trên. Nếu root có khóa 20:

- Đi trái: miền trở thành (-∞, 20).
- Đi phải: miền trở thành (20, +∞).

Nếu nút 10 ở cây con trái của 20 có con phải 15:

- Nút 10 nhận miền (-∞, 20).
- Con phải 15 nhận miền (10, 20), không phải (10, +∞).

**Đây chính là thông tin mà phép kiểm tra con trực tiếp làm mất.**

## 3. Phản ví dụ cho kiểm tra cha-con

Hãy so sánh hai thuật toán.

### 3.1. Kiểm tra sai: chỉ so sánh con trực tiếp

~~~python
def is_bst_local(node):
    if node is None:
        return True

    if node.left is not None and node.left.key >= node.key:
        return False
    if node.right is not None and node.right.key <= node.key:
        return False

    return (
        is_bst_local(node.left)
        and is_bst_local(node.right)
    )
~~~

Hàm trên kiểm tra:

- Con trái trực tiếp nhỏ hơn cha.
- Con phải trực tiếp lớn hơn cha.
- Lặp lại cùng phép kiểm tra ở các nút con.

Nhưng nó **không giữ cận từ tổ tiên**. Nút 12 trong cây sai ở phần 1 chỉ được so với cha 5, nên hàm chấp nhận nó.

### 3.2. Một ví dụ sai khác ở nhánh phải

~~~text
           20
          /  \
        10    30
             /
            15
~~~

15 nhỏ hơn cha trực tiếp 30, nhưng nó nằm trong cây con phải của 20 nên phải lớn hơn 20. Cây này cũng không phải BST.

### 3.3. Kiểm tra một tầng là chưa đủ

Không thể chỉ kiểm tra:

- Root lớn hơn con trái và nhỏ hơn con phải.
- Mỗi nút con lại lớn hơn/nhỏ hơn các con của chính nó.

Điều kiện BST áp dụng theo **vị trí của một nút trong toàn bộ đường đi từ root**, không chỉ theo cạnh cuối cùng.

## 4. Thuật toán truyền lower bound và upper bound

Ta bắt đầu tại root với miền chưa bị giới hạn. Mỗi khi đi xuống:

- Sang trái: giữ lower bound cũ, đặt upper bound bằng khóa nút hiện tại.
- Sang phải: đặt lower bound bằng khóa nút hiện tại, giữ upper bound cũ.

~~~text
validate(node, lower, upper):
    nếu node rỗng:
        hợp lệ

    nếu lower tồn tại và node.key <= lower:
        không hợp lệ

    nếu upper tồn tại và node.key >= upper:
        không hợp lệ

    kiểm tra cây trái với (lower, node.key)
    kiểm tra cây phải với (node.key, upper)
~~~

### 4.1. Theo dõi miền trên một cây hợp lệ

~~~text
                  20
                /    \
              10      30
             /  \    /  \
            5   15  25  40
~~~

| Nút | Đường đi | Miền hợp lệ |
| ---: | --- | --- |
| 20 | Root | Không có cận dưới, không có cận trên |
| 10 | 20 → trái | (-∞, 20) |
| 30 | 20 → phải | (20, +∞) |
| 5 | 20 → trái → trái | (-∞, 10) |
| 15 | 20 → trái → phải | (10, 20) |
| 25 | 20 → phải → trái | (20, 30) |
| 40 | 20 → phải → phải | (30, +∞) |

### 4.2. Theo dõi miền trên cây sai

~~~text
          10
         /  \
        5    15
         \
          12
~~~

Khi đi từ 10 sang trái:

~~~text
node 5: lower = -∞, upper = 10
~~~

Khi đi từ 5 sang phải:

~~~text
node 12: lower = 5, upper = 10
~~~

12 không nhỏ hơn 10, nên vi phạm upper bound. Thuật toán kết luận cây không phải BST ngay tại nút 12.

## 5. Cài đặt kiểm tra BST bằng đệ quy

Trong Python, ta cần biểu diễn trạng thái “không có cận”. Không nên dùng một giá trị khóa cụ thể như 0 hoặc None làm dấu hiệu không giới hạn, vì những giá trị đó có thể là khóa hợp lệ trong một kiểu dữ liệu khác.

Dùng một sentinel riêng:

~~~python
UNBOUNDED = object()


def is_bst_recursive(root):
    def validate(node, lower, upper):
        if node is None:
            return True

        if lower is not UNBOUNDED and not (lower < node.key):
            return False

        if upper is not UNBOUNDED and not (node.key < upper):
            return False

        return (
            validate(node.left, lower, node.key)
            and validate(node.right, node.key, upper)
        )

    return validate(root, UNBOUNDED, UNBOUNDED)
~~~

### 5.1. Vì sao dùng phép so sánh nghiêm ngặt?

Trong phiên bản này, bài toán giả định **khóa phân biệt**. Do đó:

- Khóa phải lớn hơn lower bound.
- Khóa phải nhỏ hơn upper bound.
- Khóa bằng một cận cũng bị từ chối.

Viết:

~~~python
not (lower < node.key)
~~~

thay vì chỉ kiểm tra:

~~~python
node.key < lower
~~~

giúp từ chối cả trường hợp bằng lower bound. Tương tự với upper bound.

### 5.2. Vì sao sentinel tốt hơn None?

Nếu dùng:

~~~python
def validate(node, lower=None, upper=None):
    ...
~~~

thì hàm không phân biệt được:

- Không có giới hạn dưới.
- Giới hạn dưới thực sự là None.

Với khóa số nguyên thì có thể chưa thấy vấn đề, nhưng với một miền khóa tổng quát, None có thể là giá trị hợp lệ nếu comparator hỗ trợ nó. Sentinel là một đối tượng riêng, không thể bị nhầm với khóa.

### 5.3. Short-circuit giúp dừng ngay khi sai

Biểu thức:

~~~python
return (
    validate(node.left, lower, node.key)
    and validate(node.right, node.key, upper)
)
~~~

Nếu cây con trái đã sai, Python không cần kiểm tra cây con phải nữa. Với cây hợp lệ, mọi nút đều được thăm. Với cây sai, thuật toán có thể dừng trước khi duyệt hết cây.

## 6. Cài đặt lặp bằng stack

Đệ quy tự dùng call stack để giữ các giới hạn. Nếu BST lệch thành một đường dài hàng trăm nghìn nút, độ sâu đệ quy Python có thể vượt giới hạn runtime.

Ta có thể thay call stack bằng stack tường minh. Mỗi phần tử stack giữ:

~~~text
(node, lower_bound, upper_bound)
~~~

### 6.1. Mã Python

~~~python
def is_bst_iterative(root):
    pending = [(root, UNBOUNDED, UNBOUNDED)]

    while pending:
        node, lower, upper = pending.pop()

        if node is None:
            continue

        if lower is not UNBOUNDED and not (lower < node.key):
            return False

        if upper is not UNBOUNDED and not (node.key < upper):
            return False

        pending.append((node.right, node.key, upper))
        pending.append((node.left, lower, node.key))

    return True
~~~

### 6.2. Vì sao stack phải lưu cả hai cận?

Nếu stack chỉ lưu node, khi lấy một nút ở sâu trong cây, thuật toán không còn biết những giới hạn mà tổ tiên đã đặt ra. Đó chính là lỗi của cách kiểm tra từng cặp cha-con.

Ví dụ khi đẩy con phải của nút 5 nằm trong cây con trái của root 10:

~~~text
node = 12
lower = 5
upper = 10
~~~

Stack phải lưu cả upper = 10 để phát hiện 12 vượt miền.

### 6.3. Vì sao đẩy phải trước rồi trái?

Stack là LIFO. Đẩy phải trước khiến cây con trái được lấy ra trước. Thứ tự duyệt không ảnh hưởng tính đúng đắn của phép kiểm tra, vì mọi nút đều phải được xét; nhưng cách đẩy này thường giúp ví dụ theo dõi giống thứ tự preorder.

Có thể đổi thứ tự push nếu muốn kiểm tra cây phải trước. Điều quan trọng là **mỗi nút đi cùng đúng cặp cận của nó**.

## 7. Mô hình nút và kiểm thử phản ví dụ

Để các ví dụ có thể ghép thành một chương trình nhỏ, dùng lớp nút:

~~~python
class Node:
    def __init__(self, key, left=None, right=None):
        self.key = key
        self.left = left
        self.right = right
~~~

Tạo một cây hợp lệ:

~~~python
valid = Node(
    20,
    left=Node(10, Node(5), Node(15)),
    right=Node(30, Node(25), Node(40)),
)

assert is_bst_recursive(valid)
assert is_bst_iterative(valid)
~~~

Tạo cây sai mà mọi cặp cha-con trực tiếp đều có vẻ đúng:

~~~python
invalid = Node(
    10,
    left=Node(5, right=Node(12)),
    right=Node(15),
)

assert is_bst_local(invalid) is True
assert is_bst_recursive(invalid) is False
assert is_bst_iterative(invalid) is False
~~~

Ở cây sai, nút 12 thỏa 12 > 5 nhưng vi phạm cận trên 10. Ví dụ này cho thấy **kiểm tra cục bộ có thể trả kết quả dương tính giả**.

Một phản ví dụ ở nhánh phải:

~~~python
invalid_right = Node(
    20,
    left=Node(10),
    right=Node(30, left=Node(15)),
)

assert is_bst_recursive(invalid_right) is False
~~~

15 nhỏ hơn cha 30 nhưng lại nằm trong cây con phải của 20, nơi mọi khóa phải lớn hơn 20.

## 8. Một cách kiểm tra khác: inorder phải tăng nghiêm ngặt

Nếu BST chứa khóa phân biệt, một tính chất tương đương là: **duyệt inorder phải tạo dãy tăng nghiêm ngặt**.

Ta có thể kiểm tra mà không tạo danh sách:

~~~python
def is_bst_by_inorder(root):
    pending = []
    current = root
    previous_key = UNBOUNDED

    while current is not None or pending:
        while current is not None:
            pending.append(current)
            current = current.left

        current = pending.pop()

        if (previous_key is not UNBOUNDED
                and not (previous_key < current.key)):
            return False

        previous_key = current.key
        current = current.right

    return True
~~~

### 8.1. Vì sao cách này đúng?

Nếu mọi khóa được xuất theo inorder và mỗi khóa sau **lớn hơn nghiêm ngặt** khóa trước, dãy đã sắp xếp tăng nghiêm ngặt. Với một cây nhị phân, điều đó tương đương bất biến BST trên toàn bộ cây con.

Thuật toán chỉ giữ:

- Stack các tổ tiên đang chờ.
- Khóa trước đó đã xuất.
- Con trỏ hiện tại.

Do đó thời gian O(n), bộ nhớ phụ O(h), không cần lưu toàn bộ kết quả.

### 8.2. So sánh hai cách kiểm tra

| Cách kiểm tra | Trạng thái giữ | Điểm mạnh | Điểm cần chú ý |
| --- | --- | --- | --- |
| **Miền lower/upper** | Nút cùng hai cận | Nêu trực tiếp lý do một nút vi phạm; dễ mở rộng chính sách biên | Phải truyền đúng cận từ mọi tổ tiên |
| **Inorder tăng nghiêm ngặt** | Stack và khóa trước | Mã lặp gọn; dựa trên thứ tự đầu ra | Cần quy định rõ khóa trùng; lỗi được phát hiện theo thứ tự duyệt |

Hai cách đều O(n) thời gian và O(h) bộ nhớ phụ. Chọn cách nào tùy mục đích: kiểm tra bất biến theo đường đi thì lower/upper trực quan; kiểm tra thứ tự toàn cục thì inorder cũng rất tự nhiên.

**Không nên** tạo list inorder rồi mới gọi sort/so sánh. Điều đó cần thêm O(n) bộ nhớ và có thể che mất việc thuật toán kiểm tra trực tiếp bất biến của cây.

## 9. Khóa trùng: phải xác định quy tắc trước khi xác thực

Các hàm ở phần 5 và 6 giả định khóa **phân biệt**:

~~~text
mọi khóa trái < node.key < mọi khóa phải
~~~

Nếu cho phép hai nút có cùng khóa, câu hỏi “BST hợp lệ không?” chưa đủ rõ. Cần chọn một chính sách.

### 9.1. Chính sách 1: từ chối khóa trùng

Mỗi khóa chỉ có tối đa một nút. Nếu chèn lại khóa đã tồn tại, cập nhật payload hoặc báo lỗi. Đây là chính sách đơn giản nhất; validator strict ở trên dùng đúng hợp đồng này.

### 9.2. Chính sách 2: gộp số lần xuất hiện trong một nút

Mỗi khóa chỉ có một nút, nút lưu thêm count:

~~~text
Node:
    key
    count
    left
    right
~~~

Thứ tự giữa các nút vẫn nghiêm ngặt. Validator strict vẫn đúng vì bản sao không tạo thêm nút có cùng key. Cách này thường đơn giản khi ứng dụng chỉ cần đếm tần suất.

### 9.3. Chính sách 3: cho khóa bằng nhau đi về một phía

Một số BST cho phép:

- **Duplicates left:** cây con trái có khóa nhỏ hơn hoặc bằng nút; cây con phải chỉ có khóa lớn hơn.
- **Duplicates right:** cây con trái chỉ có khóa nhỏ hơn; cây con phải có khóa lớn hơn hoặc bằng nút.

Miền hợp lệ lúc này có biên **bao gồm** hoặc **không bao gồm**:

~~~text
Duplicates left:
    left:  lower < key <= node.key
    right: node.key < key < upper

Duplicates right:
    left:  lower < key < node.key
    right: node.key <= key < upper
~~~

Để hỗ trợ cả ba chế độ, mỗi cận cần lưu thêm cờ inclusive:

~~~python
def is_bst_with_duplicates(root, duplicates="reject"):
    if duplicates not in {"reject", "left", "right"}:
        raise ValueError("duplicates must be reject, left, or right")

    def validate(node, lower, lower_inclusive,
                 upper, upper_inclusive):
        if node is None:
            return True

        if lower is not UNBOUNDED:
            if lower_inclusive:
                if node.key < lower:
                    return False
            elif not (lower < node.key):
                return False

        if upper is not UNBOUNDED:
            if upper_inclusive:
                if upper < node.key:
                    return False
            elif not (node.key < upper):
                return False

        left_upper_inclusive = duplicates == "left"
        right_lower_inclusive = duplicates == "right"

        return (
            validate(
                node.left,
                lower, lower_inclusive,
                node.key, left_upper_inclusive,
            )
            and validate(
                node.right,
                node.key, right_lower_inclusive,
                upper, upper_inclusive,
            )
        )

    return validate(
        root,
        UNBOUNDED, False,
        UNBOUNDED, False,
    )
~~~

### 9.4. Ví dụ biên inclusive

Với chính sách duplicates-right:

~~~text
       10
         \
          10
            \
             12
~~~

Hai khóa 10 nằm ở nhánh phải theo chính sách đã chọn; cây này được chấp nhận bởi chế độ right. Nếu nút 10 thứ hai nằm trong nhánh trái của root 10, chế độ right phải từ chối.

Với chính sách duplicates-left, điều ngược lại được áp dụng:

~~~text
          10
         /
        10
       /
      8
~~~

### 9.5. Cẩn thận khi dùng chính sách một phía với cây tự cân bằng

Quy tắc “mọi khóa bằng nhau luôn nằm bên phải” có thể bị phá bởi một phép xoay. Ví dụ hai nút 10 nối theo nhánh phải; xoay trái có thể đưa một nút 10 xuống nhánh trái của nút 10 còn lại.

Vì vậy:

- Nếu cần cây tự cân bằng và cho phép nhiều bản ghi cùng khóa, thường nên **gộp count/danh sách bản ghi trong một nút**.
- Hoặc dùng khóa ghép như (business_key, unique_id) để tạo thứ tự phân biệt.
- Nếu vẫn chọn duplicates-left/right, mọi phép xoay và thao tác cập nhật phải duy trì đúng bất biến tương ứng.

Không chọn quy tắc khóa trùng chỉ trong validator; quy tắc đó phải thống nhất với insert, delete, search và rotation.

## 10. Chứng minh tính đúng đắn của cách truyền cận

Ta có thể chứng minh bằng quy nạp theo cấu trúc cây.

**Bước cơ sở:** Cây rỗng là BST. Hàm trả True khi node là None.

**Bước quy nạp:** Giả sử hàm được gọi cho node x với miền hợp lệ (lower, upper), và mọi tổ tiên của x đã được xử lý đúng:

1. Hàm kiểm tra x nằm trong miền mà tất cả tổ tiên áp đặt. Nếu không, cây chắc chắn vi phạm bất biến và hàm trả False.
2. Nếu x hợp lệ, mọi khóa trong cây con trái phải nhỏ hơn x. Vì vậy, lời gọi đệ quy bên trái giữ lower cũ và thay upper bằng x.
3. Mọi khóa trong cây con phải phải lớn hơn x. Vì vậy, lời gọi bên phải thay lower bằng x và giữ upper cũ.
4. Nếu cả hai cây con hợp lệ trong miền mới, x cùng hai cây con tạo thành một BST hợp lệ trong miền ban đầu.

Mỗi lời gọi kiểm tra đúng một nút và truyền các giới hạn chặt hơn xuống dưới. Vì thế:

- Nếu một nút vi phạm bất kỳ giới hạn tổ tiên nào, nó sẽ bị phát hiện tại chính nút đó.
- Nếu mọi nút đều qua kiểm tra, mọi quan hệ thứ tự với mọi tổ tiên đều được bảo đảm.

Đây là lý do lower/upper bounds giải quyết được lỗi mà kiểm tra cha-con trực tiếp bỏ sót.

## 11. Comparator và kiểu khóa

Các ví dụ dùng toán tử so sánh của Python và giả định khóa thuộc một **thứ tự toàn phần nhất quán**:

- Mọi cặp khóa cần so sánh đều so sánh được.
- Quan hệ nhỏ hơn có tính bắc cầu.
- Nếu hai khóa được xem là bằng nhau, không thể đồng thời có a < b hoặc b < a.
- Insert, search và validator sử dụng cùng một quy tắc so sánh.

### 11.1. Khóa có kiểu không tương thích

Trong Python, so sánh số nguyên với chuỗi bằng toán tử nhỏ hơn thường phát sinh TypeError. Một validator không nên âm thầm bỏ qua lỗi này rồi báo cây hợp lệ. API có thể:

- Yêu cầu mọi khóa cùng kiểu hoặc cùng miền so sánh.
- Nhận một comparator được định nghĩa rõ.
- Để TypeError truyền ra để người gọi biết dữ liệu không thể so sánh.

### 11.2. Giá trị NaN

Số thực NaN không tuân theo thứ tự thông thường:

~~~python
nan = float("nan")
assert not (nan < 1)
assert not (1 < nan)
assert not (nan == nan)
~~~

Một cây có NaN không thể được diễn giải bằng quy tắc thứ tự số học thông thường. Đặc biệt, nếu NaN nằm ở root, validator dựa trên cận có thể không có phép so sánh nào để phát hiện nó. Hệ thống cần **từ chối NaN** hoặc định nghĩa comparator sắp xếp NaN theo một quy tắc tổng thứ tự rõ ràng.

### 11.3. Dùng comparator riêng

Nếu khóa là đối tượng tùy chỉnh, có thể định nghĩa comparator:

~~~python
def compare(a, b):
    if a < b:
        return -1
    if b < a:
        return 1
    return 0
~~~

Sau đó thay điều kiện:

~~~text
lower < node.key
node.key < upper
~~~

bằng:

~~~text
compare(lower, node.key) < 0
compare(node.key, upper) < 0
~~~

Trong thực tế, comparator phải xử lý nhất quán trường hợp bằng nhau và mọi kiểu khóa hợp lệ. Không dùng comparator khác nhau giữa lúc xây cây và lúc xác thực.

## 12. Cây phải là cây, không phải đồ thị tùy ý

Các thuật toán trên giả định cấu trúc đầu vào là một **cây nhị phân thực sự**:

- Không có chu trình.
- Mỗi nút con có tối đa một cha.
- Một đối tượng nút không xuất hiện ở hai vị trí khác nhau trong cấu trúc.

Nếu dữ liệu con trỏ bị lỗi, có thể gặp:

~~~text
       A
      / \
     B   C
      \ /
       D
~~~

Nút D được dùng chung bởi B và C. Đây là DAG có nút dùng chung, không phải cây có gốc theo định nghĩa thông thường. Validator chỉ kiểm tra miền khóa có thể chưa đủ để phát hiện lỗi cấu trúc này.

Với dữ liệu không đáng tin cậy, có thể dùng tập danh tính để phát hiện nút đã gặp:

~~~python
def has_tree_shape(root):
    if root is None:
        return True

    seen = set()
    pending = [root]

    while pending:
        node = pending.pop()
        identity = id(node)

        if identity in seen:
            return False

        seen.add(identity)
        if node.left is not None:
            pending.append(node.left)
        if node.right is not None:
            pending.append(node.right)

    return True
~~~

Tập seen cần O(n) bộ nhớ. Có thể kết hợp kiểm tra hình dạng cây với kiểm tra BST:

~~~python
def is_valid_bst_structure(root):
    return has_tree_shape(root) and is_bst_iterative(root)
~~~

Nếu cấu trúc đã được tạo và bảo vệ bởi một lớp BST tin cậy, thường không cần lặp lại bước kiểm tra hình dạng cây ở mỗi truy vấn. Bước này hữu ích khi **nhập cây từ file, deserialize hoặc nhận cấu trúc từ nguồn không tin cậy**.

## 13. Độ phức tạp và lựa chọn cách kiểm tra

Gọi:

- **n:** số nút.
- **h:** chiều cao cây, tính theo số nút trên đường dài nhất từ root đến lá.

| Phương pháp | Thời gian xấu nhất | Bộ nhớ phụ | Ghi chú |
| --- | --- | --- | --- |
| **Đệ quy lower/upper** | O(n) | O(h) call stack | Mỗi nút được kiểm tra một lần |
| **Lặp với stack bounds** | O(n) | O(h) stack | Không phụ thuộc giới hạn đệ quy Python |
| **Inorder tăng nghiêm ngặt** | O(n) | O(h) stack | Cần quy tắc rõ cho khóa trùng |
| **Kiểm tra cha-con trực tiếp** | O(n) | O(h) nếu đệ quy | Không đủ để xác thực BST |
| **Kiểm tra hình dạng bằng seen** | O(n) | O(n) | Phát hiện chu trình/nút dùng chung |

### 13.1. Cây cân bằng

Với cây cân bằng, h = O(log n). Call stack hoặc stack DFS của validator thường giữ O(log n) nút.

### 13.2. Cây lệch

Với cây lệch, h = O(n). Validator đệ quy có thể vượt giới hạn đệ quy của Python. Dùng phiên bản iterative để tránh phụ thuộc call stack của ngôn ngữ.

### 13.3. Dừng sớm

Nếu nút đầu tiên được kiểm tra đã vi phạm cận, validator trả False ngay. Nếu cây hợp lệ, hoặc nút sai nằm gần cuối thứ tự duyệt, cần kiểm tra gần như toàn bộ n nút.

### 13.4. Khi nào cần kiểm tra BST?

- **Sau khi deserialize:** dữ liệu cây đến từ file hoặc mạng có thể không thỏa bất biến.
- **Trong unit test:** xác nhận insert/delete/rotation không làm hỏng thứ tự.
- **Sau khi chuyển đổi cấu trúc:** một thuật toán biến đổi cây cần bảo đảm kết quả vẫn là BST.
- **Ở ranh giới API:** dữ liệu được nhận từ thành phần không đáng tin cậy.

Trong đường chạy nóng của ứng dụng, không nên xác thực lại toàn bộ cây O(n) trước mỗi lần search O(h), trừ khi hợp đồng an toàn yêu cầu điều đó. Tốt hơn là duy trì bất biến ở các thao tác cập nhật và kiểm tra ở điểm thích hợp.

## 14. Kiểm thử các trường hợp quan trọng

### 14.1. Cây rỗng

~~~python
assert is_bst_recursive(None) is True
assert is_bst_iterative(None) is True
assert is_bst_by_inorder(None) is True
~~~

Cây rỗng được xem là BST hợp lệ theo định nghĩa đệ quy: không có nút nào vi phạm bất biến.

### 14.2. Một nút

~~~python
single = Node(7)

assert is_bst_recursive(single)
assert is_bst_iterative(single)
assert is_bst_by_inorder(single)
~~~

### 14.3. Khóa âm và khóa bằng 0

~~~python
mixed = Node(0, Node(-10), Node(10))

assert is_bst_recursive(mixed)
assert is_bst_iterative(mixed)
~~~

Không dùng 0 làm sentinel “không có cận”; nó là một khóa hợp lệ.

### 14.4. Sai ở sâu trong cây con trái/phải

~~~python
bad_left = Node(10, Node(5, right=Node(12)), Node(15))
bad_right = Node(20, Node(10), Node(30, left=Node(15)))

assert not is_bst_recursive(bad_left)
assert not is_bst_recursive(bad_right)
assert not is_bst_iterative(bad_left)
assert not is_bst_iterative(bad_right)
~~~

### 14.5. Giá trị trùng theo từng chính sách

~~~python
duplicate_right = Node(10, right=Node(10, right=Node(12)))
duplicate_left = Node(10, left=Node(10, left=Node(8)))
wrong_side = Node(10, left=Node(10))

assert is_bst_with_duplicates(duplicate_right, "right")
assert is_bst_with_duplicates(duplicate_left, "left")
assert not is_bst_with_duplicates(duplicate_right, "reject")
assert not is_bst_with_duplicates(wrong_side, "right")
~~~

### 14.6. So sánh ba validator

Với cây khóa phân biệt và comparator hợp lệ:

~~~python
for tree in (None, valid, invalid, invalid_right, single, mixed):
    assert is_bst_recursive(tree) == is_bst_iterative(tree)
    assert is_bst_recursive(tree) == is_bst_by_inorder(tree)
~~~

Đây là một dạng kiểm thử đối chiếu: ba cách diễn đạt cùng một bất biến phải đồng ý trên cùng dữ liệu.

## 15. Lỗi phổ biến khi kiểm tra BST

1. **Chỉ so sánh cha với con trực tiếp:** Bỏ sót ràng buộc do tổ tiên đặt ra.
2. **Chỉ truyền một cận:** Nhánh trái cần giữ lower cũ; nhánh phải cần giữ upper cũ. Mỗi nút phải nhận cả hai.
3. **Quên giữ cận tổ tiên:** Đi xuống cây con không có nghĩa là giới hạn cũ hết hiệu lực.
4. **Đổi nhầm cận khi đi trái/phải:** Đi trái phải cập nhật upper; đi phải phải cập nhật lower.
5. **Dùng điều kiện inclusive cho BST khóa phân biệt:** Có thể vô tình chấp nhận khóa trùng với tổ tiên.
6. **Dùng None hoặc 0 làm dấu không giới hạn:** Có thể nhầm với khóa hợp lệ.
7. **Kiểm tra inorder bằng <= thay vì < trong chế độ khóa phân biệt:** Có thể chấp nhận hai khóa bằng nhau.
8. **Cho phép duplicate nhưng không chỉ rõ bên được phép:** Validator và insert có thể hiểu khác nhau.
9. **Dùng quy tắc duplicates-left/right cùng phép xoay mà không xét lại:** Rotation có thể chuyển khóa bằng sang phía bị cấm.
10. **Giả định mọi kiểu khóa so sánh được:** Hỗn hợp kiểu hoặc NaN có thể phá thứ tự.
11. **Không xử lý cây lệch sâu:** Đệ quy có thể vượt giới hạn stack của Python.
12. **Nhầm DAG với cây:** Nút dùng chung hoặc chu trình cần kiểm tra cấu trúc riêng.
13. **Dùng validator O(n) trước mọi thao tác search:** Có thể làm mất lợi ích O(h) của BST.
14. **Tin rằng validator chứng minh cây được tạo đúng:** Nó chỉ kiểm tra trạng thái hiện tại theo hợp đồng; không bảo vệ cây khỏi bị sửa sai sau đó.

## 16. Quy trình xác thực BST trong ứng dụng

1. **Chọn hợp đồng khóa:** Phân biệt hay cho trùng? Comparator nào? NaN/None có được phép?
2. **Xác định cấu trúc đầu vào:** Cây chuẩn hay dữ liệu con trỏ có thể có chu trình/nút dùng chung?
3. **Chọn validator:** Recursive bounds cho code ngắn; iterative bounds cho cây sâu; inorder nếu muốn xác minh thứ tự xuất.
4. **Duy trì cận đúng:** Root không có cận; con trái nhận upper = key cha; con phải nhận lower = key cha.
5. **Kiểm tra trường hợp biên:** Rỗng, một nút, khóa âm/0, sai ở sâu, khóa trùng và khóa không so sánh được.
6. **Kiểm tra sau thao tác cấu trúc:** Chạy validator trong test sau insert, delete hoặc rotation.
7. **Đặt validator đúng chỗ:** Xác thực khi nhập hoặc trong test/debug; tránh quét O(n) trước mỗi truy vấn trong production nếu không cần.

## 17. Bài tập tự luyện

**Bài 1.** Vì sao cây có root 10, con trái 5 và con phải của 5 là 12 không phải BST dù từng cặp cha-con đều đúng?

**Bài 2.** Với nút 15 trong cây root 20, trái 10, phải của 10 là 15, miền hợp lệ là gì?

**Bài 3.** Khi đi từ nút x sang con trái, lower bound và upper bound mới được xác định thế nào?

**Bài 4.** Khi đi sang con phải, cận nào được cập nhật?

**Bài 5.** Viết lại điều kiện BST cho khóa phân biệt bằng hai bất đẳng thức.

**Bài 6.** Vì sao không nên dùng None làm sentinel nếu kiểu khóa có thể chứa None?

**Bài 7.** Validator đệ quy và iterative đều có thời gian xấu nhất bao nhiêu? Bộ nhớ phụ phụ thuộc đại lượng nào?

**Bài 8.** Vì sao inorder tăng nghiêm ngặt là một cách kiểm tra BST hợp lệ?

**Bài 9.** Nếu cho phép duplicates-right, biên dưới của cây con phải là inclusive hay exclusive?

**Bài 10.** Vì sao quy tắc duplicates-right có thể xung đột với phép xoay trái trong cây tự cân bằng?

**Bài 11.** Cây có một nút root mang NaN có nên được chấp nhận theo thứ tự số học thông thường không?

**Bài 12.** Một cấu trúc có nút D được chia sẻ bởi hai cha có phải cây nhị phân chuẩn không?

**Bài 13.** Nếu cây có một triệu nút và lệch thành một đường, nên dùng validator recursive hay iterative trong Python? Vì sao?

**Bài 14.** Vì sao không nên chạy validator O(n) trước mỗi lần tìm kiếm O(h) trong một BST đã được bảo vệ bởi API cập nhật?

<details>
<summary>Gợi ý đáp án</summary>

1. Vì 12 thuộc cây con trái của 10 nhưng 12 > 10; kiểm tra cha-con chỉ thấy 12 > 5 nên bỏ sót cận tổ tiên.
2. **(10, 20)**: lớn hơn 10 nhưng nhỏ hơn 20.
3. Giữ nguyên lower bound, đặt upper bound mới bằng khóa của x.
4. Giữ nguyên upper bound, đặt lower bound mới bằng khóa của x.
5. Mọi khóa trái < key(node) và mọi khóa phải > key(node); tương đương mỗi nút phải nằm trong lower < key < upper được truyền từ tổ tiên.
6. Vì None có thể là một khóa hợp lệ; sentinel riêng phân biệt “không có cận” với “cận có giá trị None”.
7. **O(n)** thời gian; bộ nhớ phụ **O(h)** cho call stack hoặc stack tường minh.
8. Inorder của BST có khóa phân biệt phải xuất mọi khóa theo thứ tự tăng nghiêm ngặt; vi phạm thứ tự chứng tỏ cấu trúc không thỏa BST.
9. **Inclusive**: khóa con phải được phép bằng khóa nút theo chính sách duplicates-right.
10. Xoay có thể đưa một khóa bằng từ nhánh phải xuống nhánh trái của khóa bằng khác, phá quy tắc chỉ cho phép bằng ở bên phải.
11. **Không nên** nếu dùng thứ tự số học thông thường, vì NaN không có quan hệ nhỏ hơn nhất quán; cần từ chối hoặc định nghĩa total order.
12. Không. Đó là DAG có nút dùng chung; một cây chuẩn yêu cầu mỗi nút không phải root có đúng một cha.
13. **Iterative**, vì không phụ thuộc giới hạn đệ quy của Python; vẫn O(n) thời gian và O(h) stack phụ.
14. Vì xác thực toàn cây tốn O(n), có thể làm mỗi truy vấn chậm hơn rất nhiều; duy trì bất biến tại insert/delete/rotation và xác thực ở điểm phù hợp.

</details>

## Ghi nhớ

BST được xác định bởi **miền khóa hợp lệ của mỗi nút**, hình thành từ tất cả tổ tiên trên đường đi từ root. Kiểm tra riêng từng cặp cha-con là chưa đủ: một nút có thể đúng so với cha nhưng vẫn vượt cận của ông/bà tổ tiên.

Validator đúng truyền hai cận: đi trái giữ lower và đặt upper bằng khóa cha; đi phải đặt lower bằng khóa cha và giữ upper. Với khóa phân biệt, phải thỏa **lower < key < upper**. Cách đệ quy và cách dùng stack đều tốn **O(n) thời gian, O(h) bộ nhớ phụ**; inorder tăng nghiêm ngặt là một cách kiểm tra tương đương. Hãy định nghĩa rõ chính sách khóa trùng, comparator và hình dạng cây trước khi xác thực.
