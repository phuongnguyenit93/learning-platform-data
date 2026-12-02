# Nguyên tắc thêm thông tin phụ vào một cây nền

## 1. Khi cây tìm kiếm cần trả lời nhiều hơn việc tìm một khóa

Một cây tìm kiếm nhị phân cân bằng có thể tìm, chèn và xóa khóa trong thời gian O(log n). Nhưng nhiều bài toán cần hỏi thêm về cả một cây con hoặc một đoạn khóa:

- Phần tử này đứng thứ mấy trong thứ tự tăng dần?
- Phần tử đứng thứ k là khóa nào?
- Tổng giá trị của các khóa trong một khoảng là bao nhiêu?
- Cây con này có bao nhiêu nút?
- Trong các khoảng lưu ở cây con, đầu mút phải lớn nhất là bao nhiêu?
- Có khoảng nào giao với khoảng truy vấn hay không?

Nếu mỗi truy vấn phải duyệt nhiều nút để tự tính câu trả lời, lợi thế của cây cân bằng có thể biến mất. Một cách giải quyết là **cây tăng cường** (*augmented tree*): giữ một cây nền, rồi bổ sung thông tin phụ ở mỗi nút để tóm tắt cây con bên dưới nút đó.

Thông tin phụ phải được duy trì mỗi khi cây thay đổi. Khi thiết kế tốt, ta có thể cập nhật metadata từ nút hiện tại và metadata của hai cây con trong O(1). Vì cây nền có chiều cao O(log n), việc cập nhật metadata dọc đường chèn, xóa hoặc tái cân bằng cũng thường chỉ tốn O(log n).

Trong chương **Cây tăng cường** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này trình bày nguyên tắc tổng quát để thêm thông tin phụ vào một cây nền. Ta sẽ xác định bất biến metadata, cách tính lại từ con trái/con phải, xử lý phép quay, rồi dùng kích thước cây con và tổng cây con để xây truy vấn rank, select và tổng đoạn. Cuối bài, một treap minh họa cách kết hợp nhiều trường metadata trên cùng một cây.

**Sau bài học, bạn có thể:**

1. Giải thích cây tăng cường khác cây tìm kiếm nền ở điểm nào.
2. Phát biểu bất biến của metadata tại mỗi nút.
3. Xác định khi nào metadata có thể tính lại trong O(1) từ nút và hai cây con.
4. Duy trì metadata qua chèn, xóa, thay đổi giá trị và phép quay.
5. Dùng kích thước cây con để hỗ trợ rank và select.
6. Dùng metadata cực đại để hỗ trợ truy vấn giao nhau của khoảng.
7. Phân tích chi phí thời gian và bộ nhớ của một cây tăng cường.

## 2. Cây nền và thông tin phụ

Một cây tăng cường gồm hai lớp ý tưởng:

- **Cây nền:** cấu trúc duy trì hình dạng và thứ tự, chẳng hạn BST cân bằng AVL, Red-Black Tree hoặc Treap.
- **Metadata:** thông tin được lưu thêm tại mỗi nút, mô tả một thuộc tính của toàn bộ cây con có gốc tại nút đó.

Ví dụ, một nút BST có thể lưu:

```text
Node
  key
  value
  left
  right

  size       # số nút trong cây con
  subtreeSum # tổng value trong cây con
```

`key`, `left`, `right` tạo nên cây tìm kiếm. `size` và `subtreeSum` là metadata tăng cường.

Nếu `left` và `right` là hai cây con của nút x, ta muốn:

\[
size(x)=1+size(x.left)+size(x.right)
\]

và:

\[
sum(x)=value(x)+sum(x.left)+sum(x.right).
\]

Quy ước metadata của cây rỗng:

\[
size(\varnothing)=0,\qquad sum(\varnothing)=0.
\]

Nhờ quy ước này, công thức tính lại không cần xử lý riêng quá nhiều trường hợp.

### 2.1. Metadata mô tả cây con, không chỉ nút hiện tại

`value(x)` là dữ liệu gắn trực tiếp với nút x. Ngược lại, `subtreeSum(x)` là tổng của mọi nút trong cây con có gốc x, gồm x, cây con trái và cây con phải.

Metadata thường có ích vì nó tóm tắt một vùng lớn của cây. Khi thuật toán bỏ qua toàn bộ một cây con, metadata cho phép dùng kết quả của vùng đó mà không phải duyệt từng nút.

### 2.2. Không thay thế bất biến của cây nền

Thêm `size`, `sum` hoặc `maxEnd` không làm thay đổi quy tắc BST:

\[
key(left)<key(x)<key(right)
\]

theo quy ước khóa duy nhất trong bài này.

Nếu cây nền là AVL, bất biến chiều cao và hệ số cân bằng vẫn phải đúng. Nếu là Red-Black Tree, các quy tắc màu và đường đi đen vẫn phải đúng. Metadata là một lớp bất biến bổ sung; nó không sửa chữa một cây nền bị sai.

## 3. Nguyên tắc tính lại metadata

Một thiết kế dễ bảo trì thường có một hàm tính lại metadata cho một nút. Ta gọi hàm này là `pull`, `recompute` hoặc `update`.

Mẫu tổng quát:

\[
M(x)=F(M(x.left),\,data(x),\,M(x.right)).
\]

Trong đó:

- `M(x)` là metadata của cây con gốc x.
- `data(x)` là dữ liệu tại chính nút x.
- `F` kết hợp metadata hai con và dữ liệu của nút.

Nếu F chạy trong O(1), ta có thể tính lại metadata tại một nút trong thời gian hằng số.

### 3.1. Ví dụ hàm pull cho size và sum

```python
def size(node):
    return node.size if node is not None else 0


def total(node):
    return node.subtree_sum if node is not None else 0


def pull(node):
    if node is None:
        return

    node.size = 1 + size(node.left) + size(node.right)
    node.subtree_sum = (
        node.value
        + total(node.left)
        + total(node.right)
    )
```

Mọi thao tác làm thay đổi một cây con phải gọi `pull` theo thứ tự từ dưới lên. Không nên tính metadata của cha trước khi metadata của con đã được cập nhật.

### 3.2. Metadata đơn giản khác

| Metadata | Công thức tại nút x | Mục đích |
| --- | --- | --- |
| `size` | `1 + size(left) + size(right)` | Rank, select, đếm nút |
| `sum` | `value + sum(left) + sum(right)` | Tổng trên đoạn khóa |
| `minKey` | Min của key và hai min con | Khóa nhỏ nhất trong cây con |
| `maxKey` | Max của key và hai max con | Khóa lớn nhất trong cây con |
| `height` | `1 + max(height(left), height(right))` | Cân bằng cây |
| `maxEnd` | Max của end tại nút và hai max con | Cây khoảng |
| `hash` | Kết hợp hash của nút và hai con | So sánh/nhận diện nội dung cây |

Không phải metadata nào cũng hữu ích cho mọi bài toán. Chỉ thêm trường có thể phục vụ truy vấn cụ thể hoặc hỗ trợ duy trì cây nền.

## 4. Metadata và phép gộp kết hợp

Nhiều metadata có thể xem là kết quả gộp theo thứ tự duyệt giữa:

1. Metadata của cây con trái.
2. Dữ liệu tại nút.
3. Metadata của cây con phải.

Ví dụ tổng là phép gộp cộng:

\[
sum(x)=sum(left)+value(x)+sum(right).
\]

Phép cộng có tính kết hợp, nên cách nhóm các phần tử không làm đổi kết quả.

### 4.1. Monoid là một mô hình hữu ích

Một monoid gồm:

- Một tập giá trị.
- Một phép toán kết hợp `⊗`.
- Một phần tử đơn vị `e` sao cho `e ⊗ a = a ⊗ e = a`.

Ví dụ:

| Metadata | Phép gộp | Phần tử đơn vị |
| --- | --- | --- |
| Tổng | Cộng | 0 |
| Số lượng | Cộng | 0 |
| Cực đại | Max | -∞ |
| Cực tiểu | Min | +∞ |
| GCD | GCD | 0 |
| Ghép chuỗi | Nối chuỗi | Chuỗi rỗng |

Khi phép gộp kết hợp, metadata có thể được tính lại theo các khối cây con mà không cần mở rộng chúng thành danh sách phần tử.

Tuy nhiên, không phải metadata nào cũng chỉ là một monoid đơn giản. `height`, `size` hoặc một cặp giá trị nhiều trường vẫn có thể tính lại trong O(1), miễn là công thức chỉ cần metadata của hai con và dữ liệu nút.

### 4.2. Thứ tự có thể quan trọng

Với tổng, đổi thứ tự các phần tử không làm đổi kết quả. Nhưng với phép nối chuỗi, hash có thứ tự hoặc metadata tiền tố/hậu tố, thứ tự trái–nút–phải phải được giữ:

\[
M(x)=M(left)\otimes data(x)\otimes M(right).
\]

Không được tự ý đổi thành `data(x) ⊗ M(left) ⊗ M(right)` nếu phép gộp không giao hoán.

## 5. Vì sao augmentation có thể giữ độ phức tạp logarithmic?

Giả sử cây nền có n nút và luôn giữ chiều cao O(log n). Một thao tác chèn hoặc xóa thường chỉ thay đổi cấu trúc trên một số đường đi dài O(log n), cộng thêm số phép quay bị chặn hoặc có tổng chi phí cùng bậc.

Nếu metadata của mỗi nút được tính lại trong O(1):

- Mỗi nút trên đường đi chỉ cần một lượng công việc hằng số.
- Mỗi phép quay chỉ làm thay đổi một số nút cố định.
- Metadata có thể được tính lại tại các nút vừa thay đổi.

Do đó, chi phí cập nhật metadata không làm tăng bậc thời gian:

\[
O(\log n)\times O(1)=O(\log n).
\]

### 5.1. Điều kiện quan trọng

Lập luận trên cần các điều kiện:

1. Cây nền thực sự giữ chiều cao O(log n) hoặc có bảo đảm tương ứng.
2. Metadata tại một nút tính lại được từ dữ liệu nút và metadata của số lượng cây con cố định.
3. Phép tính lại metadata tốn O(1), hoặc có chi phí đã được phân tích riêng.
4. Mọi thay đổi cấu trúc đều cập nhật metadata đúng thứ tự.

Nếu metadata yêu cầu duyệt toàn bộ cây con để tính lại, mỗi lần `pull` có thể tốn O(n), và lợi thế logarithmic không còn.

### 5.2. Cây nền không cân bằng

Nếu dùng BST thường, chiều cao có thể thành O(n). Khi đó:

- Tìm kiếm có thể tốn O(n).
- Chèn/xóa có thể tốn O(n).
- Cập nhật metadata dọc đường cũng có thể tốn O(n).

Augmentation không tự cân bằng cây. Nó chỉ bổ sung thông tin vào cấu trúc nền.

## 6. Duy trì metadata khi chèn

Khi chèn một khóa vào BST, ta đi từ gốc xuống vị trí lá mới. Sau khi tạo nút, quay ngược lên các nút tổ tiên và tính lại metadata:

```text
INSERT(x, key, value):
    nếu x là null:
        trả nút mới(key, value)

    nếu key < x.key:
        x.left = INSERT(x.left, key, value)
    ngược lại nếu key > x.key:
        x.right = INSERT(x.right, key, value)
    ngược lại:
        cập nhật value tại x

    PULL(x)
    trả x
```

Nếu cây nền tự cân bằng, sau bước chèn có thể có phép quay. Khi đó phải tính lại metadata tại các nút được phép quay làm thay đổi liên kết.

### 6.1. Chèn khóa đã tồn tại

Cần định nghĩa rõ ngữ nghĩa khóa trùng:

- Từ chối khóa trùng.
- Cập nhật value của khóa hiện có.
- Lưu nhiều bản ghi có cùng khóa bằng một danh sách hoặc khóa phụ.

Nếu cập nhật value, `size` không đổi nhưng `sum` có thể đổi. Do đó vẫn phải gọi `pull` trên đường đi về gốc.

## 7. Duy trì metadata khi xóa

Xóa một nút có thể có ba trường hợp:

1. Nút lá: bỏ nút.
2. Nút có một con: nối cha của nút với đứa con duy nhất.
3. Nút có hai con: thay nút bằng successor/predecessor hoặc dùng phép ghép hai cây con.

Sau khi thay đổi liên kết, metadata của các nút bị ảnh hưởng phải được tính lại từ dưới lên.

Với cây AVL hoặc Red-Black Tree, xóa còn có thể kích hoạt tái cân bằng. Mỗi lần quay hoặc thay đổi màu/cấu trúc liên quan phải giữ cả bất biến cây nền lẫn bất biến metadata.

### 7.1. Metadata không được giữ giá trị cũ một cách mù quáng

Giả sử cây con có tổng 100 và ta xóa một nút có value 7. Nếu chỉ xóa nút mà không cập nhật tổng trên các tổ tiên, metadata vẫn là 100 dù tổng đúng chỉ còn 93.

Một truy vấn sau đó có thể trả kết quả sai mà hình dạng BST vẫn trông hợp lệ. Vì thế, kiểm tra thứ tự khóa thôi chưa đủ để xác minh cây tăng cường.

## 8. Duy trì metadata qua phép quay

Phép quay thay đổi quan hệ cha–con nhưng không thay đổi thứ tự inorder của BST.

Xét quay trái tại nút x, với y là con phải của x:

```text
Trước quay trái:             Sau quay trái:

      x                           y
     / \                         / \
    A   y                       x   C
       / \                     / \
      B   C                   A   B
```

Sau phép quay:

- `x.right = B`.
- `y.left = x`.
- y trở thành gốc của cây con vừa quay.

Metadata của x phải được tính lại trước vì x đã có các con mới. Sau đó mới tính metadata của y, vì cây con trái của y chính là x vừa được cập nhật.

```python
def rotate_left(x):
    y = x.right
    if y is None:
        raise ValueError("left rotation requires a right child")

    x.right = y.left
    y.left = x

    pull(x)  # nút thấp hơn trước
    pull(y)  # gốc mới sau khi x đã đúng
    return y
```

Quay phải đối xứng:

```python
def rotate_right(y):
    x = y.left
    if x is None:
        raise ValueError("right rotation requires a left child")

    y.left = x.right
    x.right = y

    pull(y)
    pull(x)
    return x
```

### 8.1. Vì sao thứ tự pull quan trọng?

Sau quay trái, metadata của y phụ thuộc metadata cây con trái mới là x. Nếu tính y trước x, nó sẽ đọc `size` hoặc `sum` cũ của x và lưu kết quả sai.

Quy tắc thực hành: **tính lại nút thấp hơn trước, rồi mới tính nút cao hơn** theo hướng phụ thuộc metadata.

### 8.2. Metadata có thể phụ thuộc hình dạng

`size` và `sum` phụ thuộc tập nút trong cây con, không phụ thuộc hình dạng cân bằng của cây con. Vì vậy, chúng có thể tính lại dễ dàng sau quay.

`height` thì phụ thuộc hình dạng hiện tại, nhưng vẫn tính được từ chiều cao hai con trong O(1). Một metadata phức tạp hơn có thể cần công thức riêng để bảo toàn sau quay.

## 9. Ví dụ quan trọng: kích thước cây con

Lưu `size(x)` là số nút trong cây con gốc x:

\[
size(x)=1+size(x.left)+size(x.right).
\]

Ví dụ:

```text
             20 [size=7]
            /  \
       10 [3]   30 [3]
         / \      / \
        5  15    25  40

size(10) = 3
size(30) = 3
size(20) = 1 + 3 + 3 = 7
```

Metadata `size` cho biết có bao nhiêu khóa trong mỗi cây con. Nhờ đó, ta có thể bỏ qua cả một cây con khi tìm phần tử theo thứ tự.

## 10. Truy vấn select: tìm phần tử đứng thứ k

Giả sử khóa duy nhất được sắp theo thứ tự tăng dần và `k` dùng chỉ số 0-based:

- `k = 0` là khóa nhỏ nhất.
- `k = 1` là khóa nhỏ thứ hai.
- `k = n-1` là khóa lớn nhất.

Tại nút x, đặt:

\[
L=size(x.left).
\]

Khi đó:

- Nếu `k < L`, phần tử cần tìm nằm trong cây trái.
- Nếu `k = L`, chính x là phần tử cần tìm.
- Nếu `k > L`, đi sang cây phải với chỉ số mới `k-L-1`.

Mã giả:

```text
SELECT(x, k):
    L = SIZE(x.left)

    nếu k < L:
        trả SELECT(x.left, k)
    nếu k == L:
        trả x
    trả SELECT(x.right, k - L - 1)
```

Mỗi bước đi xuống đúng một nhánh. Với cây cân bằng, truy vấn select tốn O(log n).

### 10.1. Ví dụ

Với các khóa theo thứ tự:

```text
[5, 10, 15, 20, 25, 30, 40]
```

Ta có:

- `select(0) = 5`.
- `select(3) = 20`.
- `select(6) = 40`.

Nếu tại gốc 20, cây trái có size 3 thì `select(3)` trả về gốc ngay vì có đúng ba khóa đứng trước nó.

### 10.2. Kiểm tra chỉ số

Nếu `k < 0` hoặc `k >= size(root)`, truy vấn không hợp lệ. API nên báo lỗi hoặc trả `None` theo quy ước được công bố, thay vì truy cập cây con rỗng rồi phát sinh lỗi khó hiểu.

## 11. Truy vấn rank: tìm vị trí của một khóa

`rank(key)` có thể được định nghĩa là số khóa nhỏ hơn `key`. Với khóa tồn tại, đó chính là vị trí 0-based của khóa trong thứ tự tăng dần.

Khi đi qua một nút x:

- Nếu `key <= x.key`, tiếp tục sang trái.
- Nếu `key > x.key`, mọi khóa ở cây trái và chính x đều nhỏ hơn key; cộng `size(x.left)+1`, rồi đi phải.

Mã giả:

```text
RANK(x, key):
    result = 0

    trong khi x khác null:
        nếu key <= x.key:
            x = x.left
        ngược lại:
            result += SIZE(x.left) + 1
            x = x.right

    trả result
```

Nếu key không tồn tại, kết quả là vị trí chèn của nó trong thứ tự đã sắp xếp, tức số khóa nhỏ hơn key. Đây thường là định nghĩa hữu ích cho `lower_bound rank`.

Với cây cân bằng, rank tốn O(log n).

## 12. Kết hợp size và sum để truy vấn tổng theo khoảng khóa

Nếu mỗi nút lưu thêm `subtree_sum`, ta có thể tính tổng value của mọi khóa nhỏ hơn một ngưỡng mà không duyệt tất cả nút.

Khi đi sang phải từ nút x, ta có thể cộng trọn:

\[
sum(x.left)+value(x)
\]

vì tất cả khóa trong cây trái và chính x đều nhỏ hơn các khóa ở nhánh phải.

Định nghĩa:

- `prefixSumLT(t)`: tổng value của các khóa nhỏ hơn t.
- `prefixSumLE(t)`: tổng value của các khóa nhỏ hơn hoặc bằng t.

Tổng trên khoảng đóng [low, high] là:

\[
rangeSum(low,high)=prefixSumLE(high)-prefixSumLT(low).
\]

Mỗi prefix sum đi theo một đường từ gốc xuống lá, nên có chi phí O(log n) trên cây cân bằng. Hiệu của hai prefix vẫn là O(log n).

### 12.1. Vì sao cách này vẫn đúng khi value âm?

Ta đang cộng value theo các khóa thuộc hai miền rời nhau rồi trừ tổng prefix. Phép cộng và phép trừ vẫn hợp lệ khi một số value âm. Không cần giả định value không âm.

### 12.2. Nếu khóa trùng?

Ví dụ trên giả định mỗi key xuất hiện một lần. Nếu cần nhiều bản ghi có cùng key, có thể:

- Gộp thành một nút với `count` và tổng value của nhóm.
- Dùng khóa tổng hợp `(key, unique_id)` để tạo thứ tự toàn phần.
- Lưu một bucket các bản ghi tại nút.

Khi đó công thức size/rank phải tính đúng số bản ghi hay số khóa phân biệt, tùy định nghĩa API.

## 13. Ví dụ khác: cây khoảng với metadata maxEnd

Một cây khoảng (*interval tree*) lưu các khoảng [low, high], thường tổ chức BST theo low. Để tìm nhanh khoảng giao với truy vấn [qLow,qHigh], mỗi nút có thể lưu:

\[
maxEnd(x)=\max(
high(x),
maxEnd(x.left),
maxEnd(x.right)
).
\]

Metadata `maxEnd` là đầu mút phải lớn nhất trong toàn bộ cây con.

Với cây con rỗng, có thể quy ước `maxEnd(∅) = -∞` để công thức max luôn có nghĩa.

Hai khoảng đóng [a,b] và [c,d] giao nhau khi:

\[
a\le d\quad\text{và}\quad c\le b.
\]

Vì vậy, một khoảng [low,high] giao với truy vấn [qLow,qHigh] khi:

\[
low\le qHigh\quad\text{và}\quad high\ge qLow.
\]

### 13.1. Dùng maxEnd để bỏ qua cây con

Nếu:

\[
maxEnd(x.left)<qLow,
\]

thì mọi khoảng ở cây trái đều kết thúc trước qLow. Không khoảng nào trong cây trái có thể giao với truy vấn, nên có thể bỏ qua cả cây trái.

Nếu `maxEnd(x.left) >= qLow`, cây trái vẫn có thể chứa một khoảng giao; ta ưu tiên tìm ở đó.

Metadata `maxEnd` giúp loại bỏ vùng chắc chắn không có đáp án. Cách tìm một khoảng giao cụ thể thường chỉ cần đi theo một đường tìm kiếm phù hợp. Nếu cần liệt kê tất cả khoảng giao, phải duyệt các cây con còn khả năng chứa đáp án và chi phí phụ thuộc số kết quả cùng số nút bị thăm.

### 13.2. Khóa trùng trong cây khoảng

Nhiều khoảng có thể có cùng low. Để tạo thứ tự BST duy nhất, dùng khóa tổng hợp `(low, interval_id)` hoặc lưu nhiều khoảng trong một bucket. `maxEnd` vẫn là max của mọi đầu mút phải trong cây con.

## 14. Một treap tăng cường với size và sum

Để thấy nhiều metadata cùng tồn tại, ta xây treap lưu các cặp (key, value):

- BST invariant: key ở trái nhỏ hơn key nút, key ở phải lớn hơn.
- Heap invariant: priority của cha không nhỏ hơn priority của con.
- `size`: số nút trong cây con.
- `subtree_sum`: tổng value trong cây con.

Treap dùng priority ngẫu nhiên để có chiều cao kỳ vọng O(log n). Bảo đảm này là kỳ vọng, không phải worst-case tuyệt đối; nếu cần bảo đảm worst-case, có thể dùng AVL hoặc Red-Black Tree với cùng nguyên tắc metadata.

### 14.1. Hàm pull

```python
def pull(node):
    if node is None:
        return

    left_size = node.left.size if node.left else 0
    right_size = node.right.size if node.right else 0
    left_sum = node.left.subtree_sum if node.left else 0
    right_sum = node.right.subtree_sum if node.right else 0

    node.size = 1 + left_size + right_size
    node.subtree_sum = node.value + left_sum + right_sum
```

Đây là nơi duy nhất tính lại hai metadata. Tách công thức vào một hàm giúp insert, delete, merge và rotation không phải tự viết lại logic.

### 14.2. Cài đặt Python

Implementation sau dùng khóa số nguyên duy nhất và value số nguyên. Chèn lại key sẽ thay value hiện tại. `select` dùng chỉ số 0-based; `rank` đếm số key nhỏ hơn; `range_sum` dùng khoảng đóng.

```python
from dataclasses import dataclass
from typing import Optional
import random


@dataclass
class TreapNode:
    key: int
    value: int
    priority: int
    left: Optional["TreapNode"] = None
    right: Optional["TreapNode"] = None
    size: int = 1
    subtree_sum: int = 0

    def __post_init__(self):
        self.subtree_sum = self.value


class AugmentedTreap:
    def __init__(self, seed=0):
        self.root = None
        self._rng = random.Random(seed)

    @staticmethod
    def _size(node):
        return node.size if node is not None else 0

    @staticmethod
    def _sum(node):
        return node.subtree_sum if node is not None else 0

    @classmethod
    def _pull(cls, node):
        if node is None:
            return
        node.size = 1 + cls._size(node.left) + cls._size(node.right)
        node.subtree_sum = (
            node.value + cls._sum(node.left) + cls._sum(node.right)
        )

    @classmethod
    def _rotate_right(cls, y):
        x = y.left
        if x is None:
            raise ValueError("right rotation requires a left child")

        y.left = x.right
        x.right = y

        cls._pull(y)
        cls._pull(x)
        return x

    @classmethod
    def _rotate_left(cls, x):
        y = x.right
        if y is None:
            raise ValueError("left rotation requires a right child")

        x.right = y.left
        y.left = x

        cls._pull(x)
        cls._pull(y)
        return y

    @classmethod
    def _merge(cls, left, right):
        if left is None:
            return right
        if right is None:
            return left

        if left.priority >= right.priority:
            left.right = cls._merge(left.right, right)
            cls._pull(left)
            return left

        right.left = cls._merge(left, right.left)
        cls._pull(right)
        return right

    @classmethod
    def _insert(cls, node, key, value, priority):
        if node is None:
            return TreapNode(key, value, priority)

        if key == node.key:
            node.value = value
            cls._pull(node)
            return node

        if key < node.key:
            node.left = cls._insert(node.left, key, value, priority)
            if node.left.priority > node.priority:
                node = cls._rotate_right(node)
        else:
            node.right = cls._insert(node.right, key, value, priority)
            if node.right.priority > node.priority:
                node = cls._rotate_left(node)

        cls._pull(node)
        return node

    @classmethod
    def _delete(cls, node, key):
        if node is None:
            return None

        if key < node.key:
            node.left = cls._delete(node.left, key)
        elif key > node.key:
            node.right = cls._delete(node.right, key)
        else:
            return cls._merge(node.left, node.right)

        cls._pull(node)
        return node

    def _find_node(self, key):
        node = self.root
        while node is not None:
            if key < node.key:
                node = node.left
            elif key > node.key:
                node = node.right
            else:
                return node
        return None

    def insert(self, key, value):
        priority = self._rng.randrange(1 << 30)
        self.root = self._insert(self.root, key, value, priority)

    def delete(self, key):
        if self._find_node(key) is None:
            return False
        self.root = self._delete(self.root, key)
        return True

    def select(self, index):
        if index < 0 or index >= self._size(self.root):
            raise IndexError("rank index outside the tree")

        node = self.root
        while node is not None:
            left_size = self._size(node.left)

            if index < left_size:
                node = node.left
            elif index == left_size:
                return node.key, node.value
            else:
                index -= left_size + 1
                node = node.right

        raise RuntimeError("invalid subtree size metadata")

    def rank(self, key):
        result = 0
        node = self.root

        while node is not None:
            if key <= node.key:
                node = node.left
            else:
                result += self._size(node.left) + 1
                node = node.right

        return result

    def _prefix_sum(self, key, inclusive):
        result = 0
        node = self.root

        while node is not None:
            belongs = (
                node.key < key
                or (inclusive and node.key == key)
            )

            if belongs:
                result += self._sum(node.left) + node.value
                node = node.right
            else:
                node = node.left

        return result

    def range_sum(self, low, high):
        if low > high:
            return 0
        return (
            self._prefix_sum(high, inclusive=True)
            - self._prefix_sum(low, inclusive=False)
        )

    def __len__(self):
        return self._size(self.root)

    def validate(self):
        seen = set()

        def check(node):
            if node is None:
                return True, 0, 0, None, None

            identity = id(node)
            if identity in seen:
                # Một nút được tham chiếu lặp: cây đã có chu trình
                # hoặc hai nhánh đang dùng chung một nút.
                return False, 0, 0, None, None
            seen.add(identity)

            ok_left, size_left, sum_left, min_left, max_left = check(node.left)
            ok_right, size_right, sum_right, min_right, max_right = check(node.right)

            ordered = (
                (max_left is None or max_left < node.key)
                and (min_right is None or node.key < min_right)
            )
            heap_ok = (
                (node.left is None or node.left.priority <= node.priority)
                and (node.right is None or node.right.priority <= node.priority)
            )

            expected_size = 1 + size_left + size_right
            expected_sum = node.value + sum_left + sum_right
            metadata_ok = (
                node.size == expected_size
                and node.subtree_sum == expected_sum
            )

            minimum = min_left if min_left is not None else node.key
            maximum = max_right if max_right is not None else node.key

            return (
                ok_left and ok_right and ordered and heap_ok and metadata_ok,
                expected_size,
                expected_sum,
                minimum,
                maximum,
            )

        return check(self.root)[0]


tree = AugmentedTreap(seed=7)
for key, value in [(20, 5), (10, 2), (30, 7), (25, 4), (40, 1)]:
    tree.insert(key, value)

assert len(tree) == 5
assert tree.select(0) == (10, 2)
assert tree.select(2) == (25, 4)
assert tree.rank(25) == 2
assert tree.range_sum(20, 30) == 16
assert tree.validate()

tree.insert(25, 6)  # cập nhật value, không tạo thêm key
assert len(tree) == 5
assert tree.range_sum(20, 30) == 18
assert tree.delete(20)
assert tree.select(1) == (25, 6)
assert tree.validate()
```

## 15. Đọc cài đặt: metadata được duy trì ở đâu?

Trong treap trên, có một số điểm cần quan sát:

- `_pull` là nơi duy nhất tính lại `size` và `subtree_sum`.
- `_insert` gọi `_pull` khi quay lui sau khi chèn hoặc cập nhật value.
- `_rotate_left` và `_rotate_right` tính lại nút thấp trước, gốc mới sau.
- `_merge` tính lại metadata ở mỗi nút có liên kết con thay đổi.
- `_delete` dùng `_merge` khi loại nút và tính lại metadata trên đường quay lui.
- `select`, `rank` và `range_sum` chỉ đọc metadata; chúng không duyệt toàn bộ cây.
- `validate` kiểm tra cả thứ tự BST, heap priority, size và tổng cây con.

Treap có chiều cao kỳ vọng O(log n) với priority ngẫu nhiên độc lập. Do đó, các thao tác trên có thời gian kỳ vọng O(log n). Trong trường hợp xấu, treap vẫn có thể lệch thành O(n); phần metadata không loại bỏ khả năng này.

| Thao tác | Treap tăng cường | AVL/Red-Black tăng cường |
| --- | ---: | ---: |
| Tìm khóa | O(log n) kỳ vọng | O(log n) worst-case |
| Chèn/xóa | O(log n) kỳ vọng | O(log n) worst-case |
| Rank/select | O(log n) kỳ vọng | O(log n) worst-case |
| Tổng trên khoảng khóa | O(log n) kỳ vọng | O(log n) worst-case |
| Metadata trên mỗi nút | O(1) trường cố định | O(1) trường cố định |

Các cài đặt đệ quy trong ví dụ có thể đạt độ sâu O(n) ở trường hợp xấu của treap. Với dữ liệu không tin cậy hoặc khóa rất lớn, cần cân nhắc phiên bản lặp hoặc cây có bảo đảm chiều cao worst-case.

## 16. Có thể thêm nhiều metadata trên cùng một cây không?

Có. Một nút có thể lưu đồng thời:

```text
Node
  key
  value
  left
  right
  priority

  size
  subtree_sum
  subtree_min
  subtree_max
  max_interval_end
```

Mỗi trường phải có công thức cập nhật riêng và được gọi trong cùng một hàm `pull`.

Ví dụ:

\[
subtreeMin(x)=\min(value(x),subtreeMin(left),subtreeMin(right)).
\]

\[
subtreeMax(x)=\max(value(x),subtreeMax(left),subtreeMax(right)).
\]

Nếu mỗi trường tính lại trong O(1), tổng số trường metadata cố định vẫn làm `pull` tốn O(1) theo n. Nhưng hằng số thời gian và bộ nhớ trên mỗi nút tăng.

Nếu số trường tăng theo n hoặc metadata chứa cấu trúc lớn cần sao chép mỗi lần cập nhật, chi phí không còn là hằng số. Cần phân tích kích thước thực tế của metadata.

## 17. Metadata nào phù hợp để tăng cường?

Một metadata tốt thường có ba đặc điểm:

1. Trả lời hoặc hỗ trợ một truy vấn quan trọng.
2. Có thể tính lại từ metadata của con và dữ liệu tại nút.
3. Có thể duy trì sau mọi thao tác cấu trúc mà không phải quét toàn cây con.

Ví dụ:

| Nhu cầu | Metadata | Truy vấn có thể hỗ trợ |
| --- | --- | --- |
| Đếm phần tử dưới một nút | `size` | Rank, select |
| Tổng giá trị trong cây con | `subtree_sum` | Tổng theo khoảng khóa |
| Đầu mút lớn nhất của khoảng | `maxEnd` | Tìm khoảng giao |
| Giá trị nhỏ nhất/lớn nhất | `subtree_min`, `subtree_max` | Pruning hoặc truy vấn cực trị |
| Số nút theo màu/loại | Bộ đếm theo nhóm | Đếm theo thuộc tính |
| Hash nội dung cây con | `subtree_hash` | So sánh nhanh nội dung cây, tìm ứng viên trùng |

Hash chỉ là dấu vân tay xác suất; nếu cần chứng minh hai cây giống hệt nhau, vẫn phải xử lý va chạm hoặc so sánh nội dung.

## 18. Giới hạn và các lỗi thiết kế thường gặp

### Lỗi 1 — Metadata không có định nghĩa chính xác

Trước khi viết code, hãy ghi thành công thức metadata mô tả điều gì. Nếu không thể nói rõ nó đại diện cho cây con nào, rất dễ cập nhật thiếu hoặc cập nhật thừa.

### Lỗi 2 — Tính metadata bằng cách duyệt lại cây con

Nếu `pull(x)` duyệt toàn bộ các nút bên dưới x, mỗi lần cập nhật có thể rất đắt. Mục tiêu là dùng metadata của hai con để tính lại trong O(1) hoặc một chi phí đã được kiểm soát.

### Lỗi 3 — Quên cập nhật sau phép quay

Phép quay giữ thứ tự BST nhưng đổi cây con của hai nút. Metadata cũ không còn mô tả đúng cây con mới.

### Lỗi 4 — Tính nút cha trước nút con

Metadata cha có thể phụ thuộc metadata con. Phải cập nhật theo thứ tự từ dưới lên.

### Lỗi 5 — Chỉ sửa metadata khi chèn

Xóa, cập nhật value, merge, split và rotation cũng có thể thay đổi nội dung cây con. Mọi đường thay đổi cấu trúc phải duy trì bất biến.

### Lỗi 6 — Nghĩ augmentation tự cân bằng cây

Metadata `size` không làm BST thường cân bằng. Muốn O(log n), cây nền cần có bảo đảm chiều cao phù hợp.

### Lỗi 7 — Dùng metadata không đủ để quyết định truy vấn

Ví dụ `maxEnd` giúp loại bỏ cây con chắc chắn không có khoảng giao, nhưng không tự chứa danh sách tất cả khoảng giao. Truy vấn reporting vẫn phải thăm và xuất các kết quả.

### Lỗi 8 — Không định nghĩa cách xử lý khóa trùng

Rank và select khác nhau nếu đếm khóa phân biệt hay đếm từng bản ghi. Phải xác định semantics trước khi thiết kế `size`.

### Lỗi 9 — Metadata quá lớn

Thêm nhiều mảng hoặc danh sách vào mỗi nút có thể làm bộ nhớ tăng mạnh và việc sao chép/ghép metadata trở nên đắt. Ưu tiên các bản tóm tắt gọn.

### Lỗi 10 — Validator chỉ kiểm tra thứ tự BST

Một cây có thể giữ đúng thứ tự khóa nhưng `size` hoặc `sum` đã sai. Validator của cây tăng cường phải kiểm tra cả metadata.

## 19. Cách kiểm tra một cây tăng cường

Một validator tổng quát nên kiểm tra:

1. Bất biến cây nền: thứ tự BST, cân bằng AVL hoặc quy tắc Red-Black/Treap tương ứng.
2. Với mỗi nút, tính lại metadata kỳ vọng từ dữ liệu nút và metadata hai con.
3. So sánh metadata lưu với metadata kỳ vọng.
4. Kiểm tra các chỉ số phụ hoặc con trỏ ngoài cây nếu có.
5. Sau chuỗi chèn, xóa, cập nhật và quay, chạy lại kiểm tra trên toàn cây trong môi trường phát triển.

Có thể kiểm tra metadata bằng một phép duyệt hậu tự (*postorder*): xác minh con trước, rồi tính giá trị đúng của nút cha.

Trong production, không nhất thiết chạy validator toàn cây sau mọi thao tác vì chi phí O(n). Nhưng trong giai đoạn phát triển và kiểm thử, nó giúp phát hiện sớm lỗi cập nhật metadata.

## 20. Bài tập tự kiểm tra

**Bài 1 — Định nghĩa metadata.** Với mỗi nút x, viết công thức tính số nút trong cây con từ size của hai con.

**Bài 2 — Tính tổng.** Nếu value(x)=8, tổng cây trái là 12 và tổng cây phải là -3, subtree_sum(x) bằng bao nhiêu?

**Bài 3 — Tính lại.** Vì sao một hàm pull có thể tính size và sum trong O(1)?

**Bài 4 — Điều kiện logarithmic.** Vì sao metadata tính lại O(1) chưa đủ để đảm bảo thao tác insert O(log n)?

**Bài 5 — Phép quay.** Sau quay trái tại x, vì sao phải pull(x) trước pull(y)?

**Bài 6 — Select.** Tại nút x, cây trái có size 4. Với chỉ số k=4 theo 0-based, phần tử cần tìm là nút nào?

**Bài 7 — Rank.** Khi tìm rank(key) và đi sang phải từ x, vì sao phải cộng size(x.left)+1?

**Bài 8 — Tổng đoạn.** Viết công thức tính tổng value của khóa trong khoảng đóng [L,R] từ prefixSumLT và prefixSumLE.

**Bài 9 — Khoảng.** Vì sao maxEnd(left) < queryLow cho phép bỏ qua toàn bộ cây trái?

**Bài 10 — Khóa trùng.** Nêu hai cách biểu diễn nhiều bản ghi có cùng key mà vẫn giữ thứ tự rõ ràng.

**Bài 11 — Nhiều metadata.** Nếu một nút có 5 trường metadata, mỗi trường tính lại O(1), chi phí pull theo n là bao nhiêu?

**Bài 12 — Validator.** Ngoài thứ tự BST, validator cần kiểm tra những gì trong một treap tăng cường lưu size và subtree_sum?

### Gợi ý đáp án chọn lọc

- **Bài 1:** `size(x)=1+size(x.left)+size(x.right)`.
- **Bài 2:** `8+12-3=17`.
- **Bài 3:** Chỉ cần đọc hai giá trị size/sum ở con và value của nút, rồi thực hiện số phép toán cố định.
- **Bài 4:** Cây nền còn phải có chiều cao O(log n); BST thường có thể lệch thành O(n).
- **Bài 5:** Metadata y phụ thuộc metadata cây con trái mới là x; x phải đúng trước.
- **Bài 6:** Chính nút x, vì có đúng bốn phần tử đứng trước nó trong cây trái.
- **Bài 7:** Mọi khóa trong cây trái và chính x đều nhỏ hơn key khi ta đi phải.
- **Bài 8:** `prefixSumLE(R) - prefixSumLT(L)`.
- **Bài 9:** Mọi khoảng trong cây trái có đầu mút phải không vượt quá maxEnd(left), nên tất cả đều kết thúc trước queryLow và không thể giao.
- **Bài 10:** Lưu bucket tại nút key; hoặc dùng khóa tổng hợp `(key, unique_id)`.
- **Bài 11:** O(1) theo n vì chỉ tính một số cố định trường metadata.
- **Bài 12:** Thứ tự BST, heap priority, size đúng, subtree_sum đúng và cấu trúc con không có chu trình.

## 21. Ghi nhớ

Cây tăng cường giữ một cây nền và bổ sung metadata tóm tắt cây con tại mỗi nút. Bất biến metadata thường có dạng `M(x)=F(M(left), data(x), M(right))`. Nếu F tính được trong O(1), ta có thể duy trì thông tin trên đường chèn/xóa và sau các phép quay với chi phí phụ nhỏ; để thao tác vẫn O(log n), cây nền cũng phải giữ chiều cao O(log n). Metadata `size` hỗ trợ rank/select, `subtree_sum` hỗ trợ tổng theo khoảng khóa, còn `maxEnd` hỗ trợ loại bỏ cây con trong truy vấn giao khoảng. Mọi thay đổi liên kết phải tính lại nút con trước nút cha, và validator phải kiểm tra cả bất biến cây nền lẫn metadata. Hãy chọn metadata gọn, có công thức rõ và phục vụ trực tiếp một loại truy vấn cần thiết.
