# Cây khoảng (interval tree) và phát hiện các khoảng giao nhau

**Interval tree** là cấu trúc dữ liệu dùng để lưu các khoảng và tìm những khoảng giao với một khoảng truy vấn. Nó xuất hiện trong lập lịch, quản lý tài nguyên, phát hiện va chạm, phân tích vùng nhớ, lịch sử phiên hoạt động và các bài toán hình học.

Một cách triển khai động phổ biến là dùng cây tìm kiếm nhị phân cân bằng, sắp xếp nút theo đầu trái của khoảng và **tăng cường** mỗi nút bằng giá trị max_high: đầu phải lớn nhất trong toàn bộ cây con. Thông tin bổ sung này cho phép bỏ qua cả một cây con nếu mọi khoảng trong đó kết thúc trước khoảng truy vấn.

Bài học tập trung vào interval search tree dùng AVL tree và max_high. Ta sẽ định nghĩa giao nhau, xây dựng bất biến của cây, tìm một khoảng hoặc liệt kê nhiều khoảng giao nhau, cập nhật sau insert/delete/rotation và phân tích chi phí. Cuối bài có mã Python minh họa một cây AVL lưu khoảng.

Sau bài học, bạn có thể:

1. Xác định hai khoảng có giao nhau theo quy ước đầu mút đã chọn.
2. Giải thích vì sao sắp xếp theo đầu trái chưa đủ để truy vấn giao nhau hiệu quả.
3. Duy trì max_high cho mỗi cây con.
4. Tìm một khoảng giao nhau trong O(log n) trên cây cân bằng.
5. Liệt kê tất cả khoảng giao nhau bằng cách cắt tỉa cây con.
6. Cập nhật metadata khi chèn, xóa và xoay AVL.
7. Phân biệt augmented interval tree với centered interval tree và segment tree.

## 1. Khoảng và điều kiện giao nhau

Một khoảng đóng được biểu diễn:

\[
I=[low,high],\qquad low\le high.
\]

low là đầu trái, high là đầu phải. Trong bài này, hai khoảng được xem là giao nhau nếu chúng có ít nhất một điểm chung, kể cả điểm ở đầu mút.

Cho:

\[
A=[a_l,a_h],\qquad B=[b_l,b_h].
\]

Hai khoảng giao nhau khi và chỉ khi:

\[
a_l\le b_h\quad\text{và}\quad b_l\le a_h.
\]

Tương đương, chúng không giao nhau nếu một khoảng nằm hoàn toàn bên trái khoảng còn lại:

\[
a_h<b_l\quad\text{hoặc}\quad b_h<a_l.
\]

Ví dụ:

~~~text
A = [2, 6]
B = [5, 9]

2 ----- 5 ----- 6 ----- 9
|------ A ------|
        |------ B ------|

Phần giao: [5, 6]
~~~

Hai khoảng [2,6] và [5,9] giao nhau vì 5 ≤ 6 và 2 ≤ 9.

### Những trường hợp ở biên

Với khoảng đóng:

- [1,4] và [4,7] giao nhau tại điểm 4.
- [1,4] và [5,7] không giao nhau.
- [3,3] là khoảng hợp lệ chứa đúng điểm 3.
- [3,3] giao với [2,3] và [3,8].

Nếu ứng dụng dùng khoảng nửa mở [low, high), điều kiện giao nhau đổi thành:

\[
a_l<b_h\quad\text{và}\quad b_l<a_h.
\]

Khi đó [1,4) và [4,7) không giao nhau; khoảng [3,3) là rỗng. Không được trộn điều kiện so sánh của khoảng đóng và khoảng nửa mở trong cùng một chỉ mục.

Vì vậy, điều kiện cắt tỉa cũng phải đổi đồng bộ: với khoảng nửa mở, có thể bỏ cây con khi max_high <= query.low và bỏ nút/cây phải khi node.low >= query.high. Phần còn lại của bài dùng khoảng đóng và các phép so sánh nghiêm/ngặt tương ứng.

## 2. Bài toán phát hiện khoảng giao nhau

Giả sử ta lưu n khoảng:

\[
S=\{I_1,I_2,\ldots,I_n\}.
\]

Một truy vấn đưa vào khoảng Q và yêu cầu:

1. **Any-overlap query:** có ít nhất một khoảng nào giao với Q không? Nếu có, trả về một khoảng.
2. **All-overlaps query:** trả về tất cả khoảng giao với Q.
3. **Point-stabbing query:** những khoảng nào chứa điểm x? Đây là trường hợp đặc biệt của truy vấn giao nhau với [x,x] khi dùng khoảng đóng.

Nếu quét toàn bộ danh sách, mỗi truy vấn tốn O(n). Khi có nhiều truy vấn, ta muốn bỏ qua các nhóm khoảng chắc chắn không thể giao với Q.

### Vì sao chỉ sắp xếp theo đầu trái chưa đủ?

Sắp xếp theo low giúp biết các khoảng bắt đầu ở đâu, nhưng không cho biết một khoảng trong cây con có thể kéo dài đến đâu.

Ví dụ:

| Khoảng | low | high |
| --- | ---: | ---: |
| A | 1 | 2 |
| B | 3 | 100 |
| C | 4 | 5 |
| D | 6 | 8 |

Nếu truy vấn [50,60], khoảng B giao với truy vấn dù bắt đầu từ 3. Chỉ nhìn low của một cây con không đủ để quyết định bỏ qua cây con đó. Ta cần biết đầu phải lớn nhất mà cây con có thể đạt tới.

## 3. Tăng cường cây tìm kiếm bằng max_high

Ta lưu các khoảng trong cây tìm kiếm nhị phân cân bằng, thường là AVL tree hoặc red-black tree. Các nút được sắp xếp theo khóa:

\[
key(I)=(I.low,\ I.high,\ I.id).
\]

low là thành phần sắp xếp chính. high và id dùng để phân biệt các khoảng có cùng đầu trái; ID cho phép lưu nhiều khoảng trùng nhau.

Mỗi nút lưu:

- low: đầu trái của khoảng.
- high: đầu phải của khoảng.
- id: định danh khoảng.
- left, right: hai cây con.
- height hoặc metadata cân bằng của cây.
- max_high: đầu phải lớn nhất trong cây con có gốc tại nút đó.

Bất biến tăng cường:

\[
max\_high(x)=
\max\bigl(
x.high,\ max\_high(x.left),\ max\_high(x.right)
\bigr).
\]

Nếu cây con rỗng, bỏ thành phần tương ứng khỏi phép max.

Ví dụ:

~~~text
                  [8, 12]
                  max=30
                 /      \
          [3, 30]         [14, 18]
          max=30          max=25
               \              \
              [5, 9]          [20, 25]
              max=9           max=25
~~~

Ở gốc, max_high=30 vì khoảng [3,30] có đầu phải lớn nhất. Cây con bên phải có max_high=25, nghĩa là không khoảng nào trong cây con đó kết thúc sau 25.

### Bất biến tìm kiếm và bất biến tăng cường

Cây phải duy trì đồng thời hai nhóm điều kiện:

1. **BST ordering:** mọi khóa trong cây trái nhỏ hơn khóa nút; mọi khóa trong cây phải lớn hơn khóa nút.
2. **Augmentation:** max_high bằng đầu phải lớn nhất của chính nút và hai cây con.

BST ordering giúp giới hạn các khoảng theo low; max_high giúp cắt tỉa theo high. Cả hai đều cần đúng để truy vấn hoạt động.

## 4. Vì sao max_high giúp cắt tỉa?

Cho khoảng truy vấn đóng:

\[
Q=[q_l,q_h].
\]

Nếu một cây con có:

\[
max\_high<q_l,
\]

thì mọi khoảng trong cây con đều kết thúc trước đầu trái của Q. Không khoảng nào có thể giao với Q, vì vậy ta bỏ qua toàn bộ cây con.

Đây là phép cắt tỉa quan trọng nhất:

~~~text
Nếu subtree.max_high < query.low:
    bỏ qua subtree
~~~

Ngược lại, max_high >= q_l chỉ nói rằng có ít nhất một khoảng trong cây con kéo dài đủ xa. Nó chưa đảm bảo khoảng đó bắt đầu trước hoặc tại q_h. Ta vẫn cần kiểm tra low và khoảng cụ thể.

### Ví dụ

Truy vấn Q=[10,15].

- Cây con A có max_high=8: bỏ qua, vì mọi khoảng kết thúc trước 10.
- Cây con B có max_high=12: chưa thể bỏ qua; có thể tồn tại khoảng [7,12] giao với Q.
- Nút có low=18: bản thân nút và mọi nút bên phải nó đều bắt đầu sau 15, nên không thể giao với Q.

max_high cắt tỉa theo đầu phải; thứ tự BST cắt tỉa theo đầu trái.

## 5. Tìm một khoảng giao nhau

Với cây BST tăng cường bằng max_high, ta có thể tìm một khoảng giao với Q bằng cách đi từ gốc:

~~~text
find_any_overlap(node, Q):
    while node tồn tại:
        nếu node.interval giao Q:
            return node.interval

        nếu node.left tồn tại
           và node.left.max_high >= Q.low:
            node = node.left
        ngược lại:
            node = node.right

    return không tìm thấy
~~~

Với khoảng đóng, kiểm tra giao nhau:

\[
node.low\le q_h\quad\text{và}\quad q_l\le node.high.
\]

### Trực giác lựa chọn nhánh

Nếu cây trái có max_high < q_l, mọi khoảng trong cây trái kết thúc quá sớm. Ta biết chắc không có kết quả bên trái, nên đi phải.

Nếu cây trái có max_high >= q_l, cây trái còn có khả năng chứa kết quả; ta ưu tiên đi trái. Do các khóa được sắp xếp theo low, nếu nút hiện tại đã bắt đầu sau q_h thì cây phải chắc chắn không có kết quả.

Có thể kiểm tra tính đúng của lựa chọn nhánh theo hai trường hợp khi nút hiện tại chưa giao Q:

- Nếu node.low > q_h, nút hiện tại và toàn bộ cây phải bắt đầu quá muộn. Chỉ cây trái còn có thể chứa kết quả.
- Nếu node.low <= q_h, vì nút hiện tại không giao Q nên node.high < q_l. Nếu left.max_high < q_l thì mọi khoảng bên trái kết thúc quá sớm, do đó phải đi phải. Nếu left.max_high >= q_l, một khoảng đạt đầu phải đó nằm bên trái nên có low <= node.low <= q_h và high >= q_l; nó giao Q, vì vậy đi trái không bỏ sót kết quả.

Trong trường hợp đầu, nếu cây trái cũng có max_high < q_l thì không cây con nào có thể giao Q; việc đi phải cuối cùng sẽ kết thúc mà không tìm thấy khoảng.

### Chi phí

Nếu cây được cân bằng, chiều cao là O(log n). Mỗi bước chỉ kiểm tra khoảng hiện tại và đi xuống một nhánh:

\[
T_{\text{any overlap}}=O(\log n).
\]

Đây là truy vấn tìm **một** khoảng giao nhau. Không được suy ra rằng liệt kê tất cả khoảng giao nhau cũng luôn O(log n).

## 6. Liệt kê tất cả khoảng giao nhau

Để trả về tất cả khoảng giao với Q, ta duyệt đệ quy có cắt tỉa:

~~~text
report(node, Q):
    nếu node rỗng hoặc node.max_high < Q.low:
        return

    report(node.left, Q)

    nếu node.low > Q.high:
        return

    nếu node.interval giao Q:
        xuất node.interval

    report(node.right, Q)
~~~

Hai quy tắc cắt tỉa:

1. node.max_high < Q.low: toàn bộ cây con kết thúc quá sớm.
2. node.low > Q.high: nút hiện tại và toàn bộ cây phải bắt đầu quá muộn; chỉ cây trái còn có thể chứa kết quả.

### Ví dụ

Tập khoảng:

\[
\{[1,4],[3,8],[6,10],[12,15],[18,22]\}.
\]

Truy vấn:

\[
Q=[7,13].
\]

Các kết quả:

- [3,8] giao Q tại [7,8].
- [6,10] giao Q tại [7,10].
- [12,15] giao Q tại [12,13].
- [1,4] và [18,22] không giao.

Kết quả trả về có thể được duyệt theo thứ tự low tăng dần nếu ta duyệt trái, nút, phải.

### Chi phí liệt kê

Với cây AVL, mỗi cây con bị bỏ qua trong O(1) tại gốc của nó. Cách duyệt đơn giản này có cận bảo thủ:

\[
O(\min(n,(k+1)\log n)),
\]

trong đó k là số khoảng được trả về. Cận này phản ánh các đường đi trong cây tới các kết quả và các nhánh biên bị cắt tỉa. Khi k lớn, không thể tránh chi phí ít nhất O(k) để xuất k kết quả.

Trực giác của cận: mỗi nút được thăm hoặc nằm trên đường tới một khoảng được báo cáo, hoặc nằm trên đường tìm ranh giới nơi low vượt query.high. AVL có chiều cao O(log n), nên hợp của k đường tới kết quả và đường ranh giới có tối đa O((k+1)log n) nút; tổng số nút cũng không vượt n.

Stack đệ quy của cách duyệt này có độ sâu O(log n) nhờ AVL; danh sách kết quả cần O(k) bộ nhớ. Nếu chỉ cần kiểm tra có tồn tại kết quả hay không, dùng truy vấn any-overlap sẽ tiết kiệm hơn và có O(log n) thời gian.

Có các cấu trúc interval tree chuyên biệt, chẳng hạn centered interval tree tĩnh, hỗ trợ báo cáo k kết quả trong O(log n+k) với mô hình và cách lưu phù hợp. Không nên gán cận O(log n+k) đó cho mọi augmented BST chỉ vì nó có trường max_high.

## 7. Chèn một khoảng

Khi chèn khoảng I=[low,high]:

1. Kiểm tra low <= high.
2. Dùng khóa (low, high, id) để tìm vị trí trong BST.
3. Tạo nút mới tại vị trí lá.
4. Đi ngược lên các tổ tiên, cập nhật height và max_high.
5. Nếu dùng AVL, cân bằng lại cây bằng rotation khi cần.

Sau khi cập nhật một nút x:

\[
max\_high(x)=
\max(x.high,\ max\_high(x.left),\ max\_high(x.right)).
\]

Nếu cây là AVL, đường từ nút mới lên gốc có O(log n) nút. Mỗi lần tính lại max_high tốn O(1), mỗi rotation cũng cập nhật metadata trong O(1). Vì vậy:

\[
T_{\text{insert}}=O(\log n).
\]

Nếu có sẵn một tập khoảng tĩnh, có thể sắp xếp theo khóa rồi dựng cây cân bằng từ giữa mảng trong O(n) sau bước sắp xếp O(n log n); khi dựng từ dưới lên, tính height và max_high ngay sau khi tạo hai cây con.

### Chèn khoảng trùng nhau

Hai khoảng có thể có cùng low và high. Nếu ứng dụng cần giữ từng bản ghi, hãy gắn ID riêng và dùng ID làm thành phần phân biệt khóa. Nếu chỉ cần lưu tập khoảng không trùng, hãy quy định rõ cách xử lý khi chèn một khoảng đã tồn tại.

## 8. Xóa một khoảng

Xóa theo khóa BST (low, high, id):

1. Tìm đúng nút cần xóa.
2. Thực hiện xóa BST: nút lá, nút có một con hoặc nút có hai con.
3. Với nút có hai con, thay bằng successor/predecessor theo quy tắc BST.
4. Cập nhật height và max_high trên đường đi lên.
5. Cân bằng lại AVL nếu cần.

Điểm quan trọng: xóa một khoảng có đầu phải lớn nhất trong cây con có thể làm max_high giảm. Vì vậy không thể chỉ giảm giá trị cũ theo một công thức cố định; phải tính lại từ khoảng ở nút và metadata của hai cây con.

Với cây AVL, đường tìm và cập nhật có O(log n) nút:

\[
T_{\text{delete}}=O(\log n).
\]

Nếu không lưu ID hoặc khóa đủ phân biệt, xóa có thể loại nhầm một trong nhiều khoảng trùng nhau.

## 9. Duy trì max_high khi xoay cây

AVL rotation thay đổi cấu trúc cây con. Sau rotation, max_high ở các nút bị ảnh hưởng phải được tính lại theo cấu trúc mới.

Ví dụ xoay phải:

~~~text
        y                       x
       / \                     / \
      x   C       -->         A   y
     / \                         / \
    A   B                       B   C
~~~

Thứ tự cập nhật:

1. Nối lại các con trỏ.
2. Tính lại metadata của y (nút đi xuống).
3. Tính lại metadata của x (nút đi lên).

Với mỗi nút:

\[
max\_high=\max(high,\ left.max\_high,\ right.max\_high).
\]

Rotation trái đối xứng. Nếu cập nhật x trước y, x có thể đọc metadata cũ của cây con y và lưu giá trị sai.

### Vì sao chỉ cập nhật trên đường tìm kiếm là đủ?

Insert/delete chỉ thay đổi một nhánh từ vị trí sửa tới gốc. Những cây con không nằm trên đường này giữ nguyên nội dung, nên max_high của chúng không đổi. Mỗi tổ tiên trên đường đi được tính lại từ giá trị của chính nó và hai cây con; sau mỗi rotation, các nút bị thay đổi cấu trúc được tính lại ngay.

## 10. Độ phức tạp tổng hợp

Giả sử dùng AVL tree, mỗi nút lưu một khoảng và max_high:

| Thao tác | Độ phức tạp |
| --- | --- |
| Tìm một khoảng giao nhau | O(log n) |
| Chèn một khoảng | O(log n) |
| Xóa một khoảng theo khóa | O(log n) |
| Truy vấn điểm x | O(log n) để tìm một khoảng chứa x |
| Liệt kê tất cả k khoảng giao nhau bằng cách cắt tỉa | O(min(n,(k+1) log n)) với cách duyệt đơn giản |
| Duyệt toàn bộ khoảng theo thứ tự | O(n) |
| Bộ nhớ | O(n) |

Nếu thay AVL bằng BST không cân bằng, chiều cao h có thể lên tới n:

- Search any overlap: O(h), worst-case O(n).
- Insert/delete: O(h), worst-case O(n).
- Các truy vấn báo cáo cũng có thể phải thăm O(n) nút.

max_high không tự cân bằng cây. Muốn giữ O(log n) cho thao tác cập nhật và truy vấn một kết quả, cần kết hợp augmentation với cây cân bằng như AVL hoặc red-black tree.

## 11. Cài đặt Python: AVL interval tree

Ví dụ sau dùng khoảng đóng, endpoint có thể so sánh được và ID có thể so sánh được. Khóa (low, high, interval_id) cho phép lưu các khoảng trùng endpoint nhưng có ID khác nhau. Cây duy trì cả height và max_high.

~~~python
class IntervalNode:
    def __init__(self, low, high, interval_id):
        self.low = low
        self.high = high
        self.interval_id = interval_id
        self.left = None
        self.right = None
        self.height = 1
        self.max_high = high

    @property
    def key(self):
        return (self.low, self.high, self.interval_id)


class IntervalTree:
    def __init__(self):
        self.root = None
        self.size = 0

    @staticmethod
    def _height(node):
        return node.height if node is not None else 0

    def _refresh(self, node):
        node.height = 1 + max(
            self._height(node.left),
            self._height(node.right),
        )

        maximum = node.high
        if node.left is not None:
            maximum = max(maximum, node.left.max_high)
        if node.right is not None:
            maximum = max(maximum, node.right.max_high)
        node.max_high = maximum

    def _balance_factor(self, node):
        return (
            self._height(node.left)
            - self._height(node.right)
        )

    def _rotate_right(self, old_root):
        new_root = old_root.left
        middle = new_root.right

        new_root.right = old_root
        old_root.left = middle

        self._refresh(old_root)
        self._refresh(new_root)
        return new_root

    def _rotate_left(self, old_root):
        new_root = old_root.right
        middle = new_root.left

        new_root.left = old_root
        old_root.right = middle

        self._refresh(old_root)
        self._refresh(new_root)
        return new_root

    def _rebalance(self, node):
        if node is None:
            return None

        self._refresh(node)
        balance = self._balance_factor(node)

        if balance > 1:
            if self._balance_factor(node.left) < 0:
                node.left = self._rotate_left(node.left)
            return self._rotate_right(node)

        if balance < -1:
            if self._balance_factor(node.right) > 0:
                node.right = self._rotate_right(node.right)
            return self._rotate_left(node)

        return node

    def insert(self, low, high, interval_id):
        if low > high:
            raise ValueError("low phải nhỏ hơn hoặc bằng high")

        key = (low, high, interval_id)

        def add(node):
            if node is None:
                return IntervalNode(low, high, interval_id)

            if key < node.key:
                node.left = add(node.left)
            elif key > node.key:
                node.right = add(node.right)
            else:
                raise ValueError("khoảng với cùng khóa đã tồn tại")

            return self._rebalance(node)

        self.root = add(self.root)
        self.size += 1

    @staticmethod
    def _overlaps(node, query_low, query_high):
        return (
            node.low <= query_high
            and query_low <= node.high
        )

    def find_any_overlap(self, query_low, query_high):
        if query_low > query_high:
            raise ValueError("query_low phải <= query_high")

        node = self.root
        while node is not None:
            if self._overlaps(node, query_low, query_high):
                return (node.low, node.high, node.interval_id)

            if (
                node.left is not None
                and node.left.max_high >= query_low
            ):
                node = node.left
            else:
                node = node.right

        return None

    def all_overlaps(self, query_low, query_high):
        if query_low > query_high:
            raise ValueError("query_low phải <= query_high")

        result = []

        def visit(node):
            if node is None or node.max_high < query_low:
                return

            visit(node.left)

            # Mọi khóa ở cây phải có low >= node.low.
            if node.low > query_high:
                return

            if self._overlaps(node, query_low, query_high):
                result.append(
                    (node.low, node.high, node.interval_id)
                )

            visit(node.right)

        visit(self.root)
        return result

    @staticmethod
    def _minimum(node):
        while node.left is not None:
            node = node.left
        return node

    def delete(self, low, high, interval_id):
        key = (low, high, interval_id)

        def remove_key(node, target_key):
            if node is None:
                return None, False

            if target_key < node.key:
                node.left, removed = remove_key(
                    node.left, target_key
                )
            elif target_key > node.key:
                node.right, removed = remove_key(
                    node.right, target_key
                )
            else:
                if node.left is None:
                    return node.right, True
                if node.right is None:
                    return node.left, True

                successor = self._minimum(node.right)
                successor_key = successor.key
                node.low = successor.low
                node.high = successor.high
                node.interval_id = successor.interval_id
                node.right, _ = remove_key(
                    node.right, successor_key
                )
                removed = True

            if not removed:
                return node, False
            return self._rebalance(node), True

        self.root, removed = remove_key(self.root, key)
        if removed:
            self.size -= 1
        return removed

    def __iter__(self):
        def walk(node):
            if node is None:
                return
            yield from walk(node.left)
            yield (node.low, node.high, node.interval_id)
            yield from walk(node.right)

        return walk(self.root)


tree = IntervalTree()
for interval_id, (low, high) in enumerate([
    (1, 4),
    (3, 8),
    (6, 10),
    (12, 15),
    (18, 22),
]):
    tree.insert(low, high, interval_id)

assert tree.find_any_overlap(7, 13) is not None
assert tree.all_overlaps(7, 13) == [
    (3, 8, 1),
    (6, 10, 2),
    (12, 15, 3),
]

assert tree.delete(6, 10, 2)
assert not tree.delete(6, 10, 2)
assert tree.all_overlaps(7, 13) == [
    (3, 8, 1),
    (12, 15, 3),
]
~~~

### Cách đọc mã

- height duy trì cân bằng AVL; max_high duy trì thông tin đầu phải lớn nhất.
- _refresh() cập nhật cả hai metadata từ nút và hai cây con.
- Mỗi rotation gọi _refresh() cho nút đi xuống trước, rồi nút đi lên.
- find_any_overlap() chỉ đi theo một nhánh, dùng left.max_high để quyết định có thể bỏ qua cây trái hay không.
- all_overlaps() duyệt có cắt tỉa và trả kết quả theo thứ tự khóa.
- delete() xóa đúng khóa (low, high, id) rồi tính lại metadata khi đi ngược lên.
- Ví dụ cho phép nhiều khoảng cùng endpoint nếu ID khác nhau; khóa trùng hoàn toàn bị từ chối.

Mã minh họa giả định endpoint và ID có thứ tự so sánh nhất quán. Trong một ứng dụng thực tế, nên định nghĩa kiểu ID, chính sách trùng khoảng và cách xử lý endpoint ngay từ đầu.

## 12. Kiểm tra bất biến của cây

Khi debug interval tree, cần kiểm tra cả cấu trúc BST, cân bằng AVL và augmentation.

Với mỗi nút x:

1. Mọi khóa trong cây trái nhỏ hơn x.key.
2. Mọi khóa trong cây phải lớn hơn x.key.
3. height(x) = 1 + max(height(left), height(right)).
4. abs(height(left) - height(right)) <= 1.
5. max_high(x) = max(x.high, left.max_high, right.max_high) với cây con rỗng được bỏ qua.
6. Số nút đếm được bằng size.

Nếu BST ordering đúng nhưng max_high sai, truy vấn có thể bỏ qua cây con chứa kết quả. Nếu max_high đúng nhưng BST ordering sai, quy tắc cắt tỉa theo low có thể loại nhầm nhánh.

### Một kiểm tra tay

Giả sử cây con có các khoảng:

\[
[2,5],\ [4,20],\ [7,9].
\]

Đầu phải lớn nhất là 20, nên max_high của gốc cây con phải bằng 20. Nếu xóa [4,20], giá trị mới phải là 9, không được giữ 20.

## 13. Interval tree và các cấu trúc liên quan

Tên “interval tree” được dùng cho một số biến thể khác nhau. Cần chọn đúng biến thể theo workload.

| Cấu trúc | Cách tổ chức | Trường hợp phù hợp |
| --- | --- | --- |
| Augmented interval search tree | BST cân bằng theo low, mỗi nút lưu max_high | Insert/delete động và tìm một khoảng giao nhau |
| Centered interval tree | Chọn tâm, lưu khoảng cắt tâm và đệ quy hai phía | Tập khoảng tĩnh, báo cáo các khoảng giao truy vấn |
| Segment tree | Phân rã miền tọa độ thành các đoạn chuẩn | Truy vấn điểm/đoạn và aggregate hoặc lưu khoảng theo miền |
| Interval skip list | Danh sách nhiều tầng với cấu trúc lưu khoảng | Một số workload động cần kỳ vọng tốt |
| Quét danh sách đã sắp xếp | Sắp theo low rồi lọc | Dữ liệu nhỏ hoặc ít truy vấn |

### Interval tree không đồng nghĩa segment tree

Augmented interval tree lưu mỗi khoảng tại một nút và dùng max_high để cắt tỉa cây tìm kiếm. Segment tree phân rã miền tọa độ; một khoảng có thể được ánh xạ vào nhiều nút chuẩn của cây. Hai cấu trúc giải quyết các bài toán liên quan nhưng cách lưu, bộ nhớ và chi phí truy vấn khác nhau.

### Khi cần báo cáo nhiều kết quả nhanh

Nếu ứng dụng chủ yếu thực hiện all-overlaps query trên dữ liệu tĩnh, centered interval tree có thể phù hợp hơn. Nếu cần insert/delete thường xuyên, augmented balanced BST thường thuận tiện hơn. Nếu cần truy vấn theo tọa độ rời rạc hoặc aggregate trên đoạn, segment tree có thể là lựa chọn đúng hơn.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Chỉ sắp xếp theo low mà không lưu max_high | Phải quét nhiều nút để biết cây con có thể giao hay không | Duy trì max_high cho từng cây con |
| Cập nhật max_high khi insert nhưng quên delete | Giá trị cũ quá lớn hoặc quá nhỏ làm cắt tỉa sai | Tính lại từ nút và hai cây con sau mọi thay đổi |
| Xoay cây nhưng không refresh metadata | Cây vẫn có thể đúng BST/AVL nhưng truy vấn interval sai | Refresh nút đi xuống trước, nút đi lên sau |
| Dùng điều kiện đầu mút sai | Bỏ sót giao tại endpoint hoặc báo giao giả | Chốt closed/half-open semantics |
| Cho rằng max_high >= query.low đủ để kết luận có giao | Có thể có khoảng bắt đầu sau query.high | Kiểm tra cả low và high của khoảng |
| Nhầm tìm một khoảng với liệt kê tất cả | Đưa ra cận O(log n) sai cho mọi kết quả | Phân tích riêng any-overlap và all-overlaps |
| Gán O(log n) cho BST không cân bằng | Cây có thể suy biến thành danh sách | Dùng AVL/red-black tree nếu cần O(log n) |
| Không dùng ID khi các khoảng trùng nhau | Không thể phân biệt bản ghi khi xóa | Dùng khóa có thành phần ID duy nhất |
| Dùng max_high để thay cho cân bằng cây | Đường đi vẫn có thể dài O(n) | Augmentation và balancing giải quyết hai vấn đề riêng |
| Nhầm interval tree với segment tree | Chọn sai cách lưu và độ phức tạp | Xác định truy vấn là overlap, point-stabbing hay range aggregate |

## 15. Bài tập tự kiểm tra

### Bài 1 — Kiểm tra giao nhau

Hai khoảng đóng [2,6] và [6,9] có giao nhau không?

**Đáp án:** Có. Chúng giao nhau tại điểm 6.

### Bài 2 — Khoảng không giao

Hai khoảng [1,3] và [4,8] có giao nhau không? Điều kiện nào cho biết điều đó?

**Đáp án:** Không. Khoảng thứ nhất kết thúc trước khi khoảng thứ hai bắt đầu: 3 < 4.

### Bài 3 — Điều kiện overlap

Viết điều kiện để hai khoảng đóng [a_l,a_h] và [b_l,b_h] giao nhau.

**Đáp án:** \(a_l\le b_h\) và \(b_l\le a_h\).

### Bài 4 — Tính max_high

Một cây con chứa [1,5], [3,12], [8,10]. max_high của cây con là bao nhiêu?

**Đáp án:** 12.

### Bài 5 — Cắt tỉa cây con

Truy vấn Q=[10,15]. Một cây con có max_high=7. Có cần duyệt cây con đó không?

**Đáp án:** Không. Mọi khoảng trong cây con kết thúc trước 10 nên không thể giao Q.

### Bài 6 — Giới hạn của max_high

Truy vấn Q=[10,15], cây con có max_high=20. Có thể kết luận chắc chắn có khoảng giao nhau không?

**Đáp án:** Không. Khoảng đạt high=20 có thể bắt đầu sau 15. max_high chỉ cho biết cây con chưa thể bị loại theo đầu phải.

### Bài 7 — Chèn khoảng

Khi chèn [4,18] vào cây, một tổ tiên có max_high=12 và hai cây con có max lần lượt 18 và 9. Giá trị mới của max_high tại tổ tiên là bao nhiêu?

**Đáp án:** 18, là giá trị lớn nhất giữa high của nút và max_high của hai cây con.

### Bài 8 — Xóa khoảng lớn nhất

Một cây con có max_high=100 do khoảng [20,100] tạo ra. Sau khi xóa khoảng đó, có thể giữ nguyên max_high=100 không?

**Đáp án:** Không, phải tính lại từ nút và hai cây con. Nếu không còn khoảng nào kết thúc ở 100, max_high phải giảm.

### Bài 9 — Cập nhật rotation

Sau một phép xoay phải, nên refresh metadata của nút nào trước?

**Đáp án:** Nút đi xuống trước, sau đó nút đi lên, vì nút đi lên phụ thuộc metadata mới của cây con vừa thay đổi.

### Bài 10 — Độ phức tạp

Với AVL interval tree có n khoảng, tìm một khoảng giao nhau tốn bao nhiêu thời gian?

**Đáp án:** O(log n), vì mỗi bước đi xuống một nhánh và chiều cao AVL là O(log n).

### Bài 11 — All-overlaps

Nếu truy vấn trả về k khoảng giao nhau, có thể luôn khẳng định cách duyệt augmented BST đơn giản tốn O(log n+k) không?

**Đáp án:** Không. Cách duyệt max_high đơn giản có cận bảo thủ O(min(n,(k+1)log n)); các cấu trúc centered interval tree chuyên biệt có thể đạt O(log n+k).

### Bài 12 — Chọn cấu trúc

Ứng dụng có nhiều insert/delete khoảng và thường xuyên hỏi một khoảng bất kỳ giao với Q. Cấu trúc nào phù hợp?

**Đáp án:** Augmented balanced interval search tree, chẳng hạn AVL với max_high, vì cập nhật và truy vấn một overlap đều O(log n).

---

**Ghi nhớ:** Với khoảng đóng, hai khoảng [a_l,a_h] và [b_l,b_h] giao nhau khi \(a_l\le b_h\) và \(b_l\le a_h\). Augmented interval tree sắp xếp theo low và lưu max_high cho mỗi cây con; nếu max_high < query.low, có thể bỏ qua toàn bộ cây con. Kết hợp với AVL hoặc red-black tree, tìm một khoảng giao nhau, insert và delete có O(log n). Khi liệt kê tất cả kết quả, phải tính cả chi phí duyệt; cách augmented BST đơn giản có cận bảo thủ O(min(n,(k+1)log n)). Luôn cập nhật max_high sau insert, delete và rotation, đồng thời xác định rõ quy ước đầu mút.
