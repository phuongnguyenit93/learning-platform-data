# Wavelet tree cho dãy ký hiệu và truy vấn tần suất

**Wavelet tree** là cấu trúc dữ liệu tĩnh trên một dãy ký hiệu, cho phép trả lời nhiều truy vấn về giá trị trong một đoạn con mà không cần sắp xếp lại đoạn đó. Với dãy A có n phần tử thuộc bảng chữ cái gồm σ giá trị, wavelet tree hỗ trợ đếm số phần tử nhỏ hơn một ngưỡng, đếm tần suất một ký hiệu trong đoạn, tìm phần tử nhỏ thứ k và truy cập phần tử ở một vị trí trong \(O(\log\sigma)\) thời gian.

Ý tưởng là phân hoạch bảng chữ cái thành hai nửa ở mỗi node. Dãy được chia ổn định thành hai dãy con: các phần tử thuộc nửa trái và các phần tử thuộc nửa phải, vẫn giữ thứ tự xuất hiện ban đầu. Một bitvector hoặc mảng prefix-rank ghi lại mỗi phần tử đi về nhánh nào. Nhờ phép rank, một đoạn vị trí [l,r) trong node cha được ánh xạ thành đúng hai đoạn liên tiếp tương ứng trong node con.

Wavelet tree đặc biệt hữu ích khi dữ liệu là ký hiệu có miền nhỏ hoặc có thể nén tọa độ: ký tự, mã màu, loại sự kiện, điểm số rời rạc, hoặc các giá trị số đã được ánh xạ thành rank. Cấu trúc thường được xây một lần rồi phục vụ nhiều truy vấn. Nó không tự hỗ trợ cập nhật phần tử tùy ý như một segment tree mutable thông thường.

Bài thuộc chương **Biểu diễn gọn** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng wavelet tree từ stable partition và prefix-rank, triển khai truy vấn tần suất, rank, access và kth, xử lý bảng chữ cái thưa bằng coordinate compression, rồi phân tích đánh đổi giữa biểu diễn dễ hiểu bằng mảng số đếm và biểu diễn gọn bằng bitvector.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định độ dài dãy n và kích thước bảng chữ cái σ.
- Giải thích cách wavelet tree phân hoạch miền giá trị theo từng mức.
- Mô tả stable partition và vì sao phải giữ thứ tự phần tử.
- Diễn giải prefix-rank/bitvector và ánh xạ đoạn [l,r) xuống node con.
- Trả lời truy vấn count-less-than và range frequency.
- Tính rank của một ký hiệu trong prefix hoặc đoạn con.
- Tìm phần tử nhỏ thứ k trong một đoạn bằng truy vấn quantile.
- Truy cập ký hiệu tại một vị trí bằng đường đi trong cây.
- Dùng coordinate compression khi bảng chữ cái thưa hoặc giá trị gốc lớn.
- Phân biệt bộ nhớ của bản cài đặt prefix-count đơn giản với wavelet tree succinct.
- Chọn wavelet tree cho workload tĩnh và nhận biết giới hạn khi cần cập nhật.

## 1. Bài toán truy vấn tần suất trong một đoạn

Cho dãy:

\[
A=[5,1,4,1,3,5,2,1].
\]

Ta có thể cần trả lời nhiều câu hỏi trên một đoạn con [l,r):

- Có bao nhiêu phần tử nhỏ hơn 3?
- Giá trị 1 xuất hiện bao nhiêu lần?
- Có bao nhiêu phần tử nằm trong khoảng giá trị [2,5)?
- Phần tử nhỏ thứ 3 trong đoạn là bao nhiêu?
- Giá trị tại vị trí i là gì?

Nếu mỗi truy vấn quét toàn bộ đoạn, một truy vấn tốn O(r−l), tối đa O(n). Nếu có hàng triệu truy vấn trên cùng dãy, chi phí quét lặp lại rất lớn.

Wavelet tree tiền xử lý dãy thành các tầng phân hoạch. Sau đó, mỗi truy vấn chỉ đi theo một đường qua cây có chiều cao O(log σ), thay vì quét từng phần tử.

### Phân biệt hai loại khoảng

Bài này dùng khoảng nửa mở:

- Khoảng vị trí [l,r) gồm các chỉ số l,l+1,...,r−1.
- Khoảng giá trị [a,b) gồm các giá trị a,a+1,...,b−1.

Vì vậy độ dài đoạn vị trí là r−l. Điều kiện hợp lệ là:

\[
0\le l\le r\le n.
\]

Dùng cùng quy ước nửa mở cho vị trí và miền giá trị giúp phép trừ hai truy vấn count-less-than được viết gọn.

## 2. Bảng chữ cái và miền giá trị

Wavelet tree thường giả định mỗi phần tử thuộc một miền số nguyên nhỏ:

\[
A[i]\in\{0,1,\ldots,\sigma-1\}.
\]

Trong đó:

- n là số phần tử trong dãy.
- σ là số giá trị có thể xuất hiện, tức kích thước bảng chữ cái.
- Chiều cao cây là O(log σ).

Nếu giá trị nằm trong [L,H] liên tiếp, có thể dịch về 0..H−L bằng offset. Nếu giá trị rời rạc hoặc rất lớn, nên nén tọa độ.

Ví dụ dãy chứa các điểm số:

\[
[100,500,100,900,500].
\]

Các giá trị phân biệt là [100,500,900]. Ta ánh xạ:

| Giá trị gốc | Rank nén |
|---:|---:|
| 100 | 0 |
| 500 | 1 |
| 900 | 2 |

Dãy sau nén là [0,1,0,2,1]. Wavelet tree làm việc trên rank 0..2; khi trả kết quả kth, ta ánh xạ rank trở lại giá trị gốc.

### Tại sao cần σ chứ không chỉ n?

Nếu dãy có n=1.000.000 phần tử nhưng chỉ chứa 4 ký hiệu, cây chỉ cần khoảng log₂4=2 mức. Ngược lại, nếu mỗi phần tử là một giá trị phân biệt, σ có thể gần n và chiều cao là O(log n).

Wavelet tree tận dụng miền giá trị nhỏ hoặc khả năng nén bảng chữ cái để giảm chi phí truy vấn.

## 3. Ý tưởng phân hoạch đệ quy

Ở một node quản lý miền giá trị [low,high]:

1. Tính mid=(low+high)//2.
2. Nhánh trái quản lý [low,mid].
3. Nhánh phải quản lý [mid+1,high].
4. Phần tử x≤mid đi trái; x>mid đi phải.
5. Mỗi nhánh nhận các phần tử theo đúng thứ tự xuất hiện trong dãy node cha.

Bước cuối được gọi là **stable partition** (phân hoạch ổn định). Nếu dãy node cha là [5,1,4,1,3,5,2,1] và miền 1..5, mid=3:

- Dãy trái gồm [1,1,3,2,1].
- Dãy phải gồm [5,4,5].

Thứ tự tương đối của các phần tử trong từng nhánh được giữ nguyên. Đây là điều cho phép ánh xạ một đoạn liên tục ở cha thành một đoạn liên tục ở con.

~~~text
Dãy tại node cha:
[5, 1, 4, 1, 3, 5, 2, 1]
       miền 1..5, mid=3

Nhánh trái (1..3): [1, 1, 3, 2, 1]
Nhánh phải (4..5): [5, 4, 5]
~~~

Wavelet tree không sắp xếp toàn bộ dãy theo giá trị. Nó chỉ phân phối phần tử vào các nhánh theo miền giá trị và giữ thứ tự gốc bên trong từng nhánh.

## 4. Bitvector và prefix-rank tại một node

Tại node có mid, tạo một bit cho mỗi phần tử trong dãy node:

- Bit 0 nếu phần tử đi nhánh trái.
- Bit 1 nếu phần tử đi nhánh phải.

Với dãy [5,1,4,1,3,5,2,1] và mid=3:

~~~text
Giá trị:       5  1  4  1  3  5  2  1
Đi nhánh:      1  0  1  0  0  1  0  0
Bitvector B:   1  0  1  0  0  1  0  0
~~~

Định nghĩa:

\[
rank_0(B,i)=\text{số bit 0 trong }B[0:i),
\]

\[
rank_1(B,i)=\text{số bit 1 trong }B[0:i).
\]

Với một đoạn vị trí [l,r) ở node cha, đoạn tương ứng ở nhánh trái là:

\[
[rank_0(B,l),rank_0(B,r)).
\]

Đoạn tương ứng ở nhánh phải là:

\[
[rank_1(B,l),rank_1(B,r)).
\]

Trong bản cài đặt dễ hiểu, thay vì lưu bitvector và cấu trúc rank, ta lưu mảng prefix_left:

\[
prefixLeft[i]=rank_0(B,i).
\]

Khi đó:

- left_l=prefixLeft[l].
- left_r=prefixLeft[r].
- right_l=l−left_l.
- right_r=r−left_r.

Mảng prefix_left có độ dài m+1 nếu node đang chứa m phần tử; phần tử đầu là 0.

### Ví dụ ánh xạ đoạn

Với bitvector [1,0,1,0,0,1,0,0], xét đoạn [1,6):

- rank₀(1)=0, rank₀(6)=3 nên đoạn trái là [0,3).
- rank₁(1)=1, rank₁(6)=3 nên đoạn phải là [1,3).

Các phần tử gốc ở vị trí 1..5 là [1,4,1,3,5]. Sau stable partition:

- Nhánh trái nhận [1,1,3], đúng đoạn [0,3).
- Nhánh phải nhận [4,5], đúng đoạn [1,3).

Không cần quét lại đoạn [l,r) khi truy vấn. Hai giá trị rank ở biên đủ để xác định đoạn con.

## 5. Cấu trúc node và cách xây cây

Một node wavelet tree có thể lưu:

- low, high: miền giá trị node quản lý.
- prefix_left: số phần tử đi trái trong prefix của dãy node.
- left: node con quản lý miền thấp.
- right: node con quản lý miền cao.

Nếu low==high, node là lá: mọi phần tử trong node có cùng giá trị. Nếu nhánh không có phần tử, có thể không tạo node con.

Tại node nội bộ:

1. Khởi tạo prefix_left=[0], left_values=[], right_values=[].
2. Duyệt dãy node theo thứ tự.
3. Nếu value≤mid, thêm vào left_values và tăng bộ đếm trái.
4. Nếu value>mid, thêm vào right_values.
5. Sau mỗi phần tử, thêm số lượng trái hiện tại vào prefix_left.
6. Đệ quy xây hai node con không rỗng.

Stable partition khiến thứ tự trong mỗi dãy con giống thứ tự xuất hiện ở node cha.

### Số mức

Mỗi lần miền giá trị được chia gần đôi. Nếu σ không phải lũy thừa hai, hai miền con có thể lệch nhau một giá trị, nhưng chiều cao vẫn là O(log σ). Khi σ=1, node gốc cũng là lá và không cần phân hoạch.

## 6. Truy vấn count-less-than

Định nghĩa:

\[
countLess(l,r,x)=|\{i\mid l\le i<r,\ A[i]<x\}|.
\]

Tức là đếm số phần tử nhỏ hơn x trong đoạn vị trí [l,r).

Tại node quản lý [low,high]:

- Nếu đoạn rỗng hoặc node không tồn tại, kết quả là 0.
- Nếu x≤low, không giá trị nào trong node nhỏ hơn x; trả 0.
- Nếu high<x, mọi phần tử trong node đều nhỏ hơn x; trả r−l.
- Nếu không, ánh xạ [l,r) xuống hai node con bằng prefix_left.

Gọi leftCount là số phần tử của đoạn đi sang trái:

\[
leftCount=prefixLeft[r]-prefixLeft[l].
\]

Có hai trường hợp:

- Nếu x≤mid+1, mọi phần tử ở nhánh phải đều ≥mid+1≥x; chỉ cần đệ quy nhánh trái.
- Nếu x>mid+1, mọi phần tử ở nhánh trái đều <x; cộng leftCount rồi đệ quy nhánh phải.

Pseudocode:

~~~text
countLess(node, l, r, x):
    if node is empty or l == r:
        return 0
    if x <= node.low:
        return 0
    if node.high < x:
        return r - l

    mid = (node.low + node.high) // 2
    left_l = node.prefixLeft[l]
    left_r = node.prefixLeft[r]
    right_l = l - left_l
    right_r = r - left_r

    if x <= mid + 1:
        return countLess(node.left, left_l, left_r, x)

    left_count = left_r - left_l
    return left_count + countLess(node.right, right_l, right_r, x)
~~~

Mỗi bước chỉ đi xuống một nhánh, nên thời gian O(log σ).

## 7. Truy vấn tần suất trong khoảng giá trị

Muốn đếm số phần tử trong A[l:r] có giá trị thuộc [a,b), ta dùng hiệu hai truy vấn:

\[
rangeFreq(l,r,a,b)=countLess(l,r,b)-countLess(l,r,a).
\]

Lý do: tập giá trị nhỏ hơn b gồm hai phần: những giá trị nhỏ hơn a và những giá trị trong [a,b). Lấy tổng đầu trừ phần nhỏ hơn a sẽ còn đúng khoảng [a,b).

Để đếm số lần xuất hiện của một ký hiệu c:

\[
count(c,l,r)=countLess(l,r,c+1)-countLess(l,r,c).
\]

Đây là truy vấn tần suất chính xác trong đoạn.

### Ví dụ

Với A=[5,1,4,1,3,5,2,1], xét đoạn [1,7):

\[
A[1:7]=[1,4,1,3,5,2].
\]

Đếm các giá trị trong [2,5):

- countLess(1,7,5)=5 vì có 1,4,1,3,2.
- countLess(1,7,2)=2 vì có hai số 1.
- Hiệu là 3: các giá trị 4,3,2.

Do đó rangeFreq(1,7,2,5)=3.

## 8. Rank và truy vấn phần tử nhỏ thứ k

**Rank** của ký hiệu c trong prefix kết thúc tại vị trí r là số lần c xuất hiện trong A[0:r):

\[
rank(c,r)=count(c,0,r).
\]

Rank trong đoạn [l,r) là:

\[
rank(c,l,r)=count(c,l,r).
\]

**Kth smallest** (quantile) trả về phần tử nhỏ thứ k trong A[l:r), với k đánh số từ 0:

- k=0: nhỏ nhất.
- k=1: nhỏ thứ hai.
- k=r−l−1: lớn nhất.

Tại node:

1. Tính số phần tử của đoạn [l,r) đi trái.
2. Nếu k nhỏ hơn số đó, đáp án nằm ở nhánh trái.
3. Nếu không, bỏ qua toàn bộ phần tử trái, trừ leftCount khỏi k và đi nhánh phải.
4. Tiếp tục đến lá; giá trị ở lá là kết quả.

Pseudocode:

~~~text
kth(node, l, r, k):
    if node.low == node.high:
        return node.low

    left_l = node.prefixLeft[l]
    left_r = node.prefixLeft[r]
    left_count = left_r - left_l

    if k < left_count:
        return kth(node.left, left_l, left_r, k)

    right_l = l - left_l
    right_r = r - left_r
    return kth(node.right, right_l, right_r, k - left_count)
~~~

Truy vấn kth đi qua một đường từ gốc đến lá, nên O(log σ). Nếu muốn median của đoạn có độ dài m, có thể gọi kth với k=(m−1)//2 để lấy median dưới theo thứ tự tăng dần.

## 9. Access: lấy giá trị tại một vị trí

Wavelet tree cũng có thể truy cập A[i] mà không lưu lại dãy gốc. Tại node:

1. Kiểm tra bit ở vị trí i thuộc nhánh trái hay phải.
2. Nếu đi trái, ánh xạ i thành prefixLeft[i].
3. Nếu đi phải, ánh xạ i thành i−prefixLeft[i].
4. Đi xuống node con tương ứng.
5. Khi đến lá, giá trị của lá chính là A[i].

Với bản prefix_left:

\[
A[i]=access(root,i)
\]

được thực hiện trong O(log σ).

Một cách khác trong API là gọi kth(i,i+1,0), nhưng access trực tiếp diễn giải rõ hơn cách lần theo bitvector của từng mức.
+## 10. Cài đặt wavelet tree bằng Python

Ví dụ dưới đây dùng node bất biến với `dataclass(frozen=True)` và lưu `prefix_left` dưới dạng tuple. Cách này giúp minh họa rõ stable partition và phép rank; đây chưa phải bản succinct đóng gói bitvector.

Các thao tác được cung cấp:

- `count_less(l,r,x)`: đếm giá trị nhỏ hơn x trong đoạn vị trí.
- `range_freq(l,r,a,b)`: đếm giá trị thuộc [a,b).
- `count_symbol(c,l,r)`: đếm số lần ký hiệu c xuất hiện.
- `rank(c,end)`: số lần c xuất hiện trong A[0:end).
- `kth(l,r,k)`: phần tử nhỏ thứ k, với k bắt đầu từ 0.
- `access(i)`: lấy giá trị tại vị trí i.

Dãy đầu vào phải chứa số nguyên trong [0,alphabet_size). Với ký hiệu hoặc giá trị lớn, hãy nén tọa độ trước.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class WaveletNode:
    low: int
    high: int
    prefix_left: tuple
    left: "WaveletNode | None" = None
    right: "WaveletNode | None" = None


class WaveletTree:
    def __init__(self, values, alphabet_size):
        if (
            not isinstance(alphabet_size, int)
            or isinstance(alphabet_size, bool)
            or alphabet_size <= 0
        ):
            raise ValueError("alphabet_size must be a positive integer")

        values = list(values)
        self.n = len(values)
        self.sigma = alphabet_size

        for value in values:
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError("all values must be integers")
            if not 0 <= value < self.sigma:
                raise ValueError("value outside the alphabet")

        self.root = self._build(values, 0, self.sigma - 1)

    def _build(self, values, low, high):
        prefix_left = [0]

        if not values or low == high:
            return WaveletNode(low, high, tuple(prefix_left))

        mid = (low + high) // 2
        left_values = []
        right_values = []

        for value in values:
            if value <= mid:
                left_values.append(value)
            else:
                right_values.append(value)
            prefix_left.append(len(left_values))

        left_node = (
            self._build(left_values, low, mid)
            if left_values else None
        )
        right_node = (
            self._build(right_values, mid + 1, high)
            if right_values else None
        )

        return WaveletNode(
            low, high, tuple(prefix_left), left_node, right_node
        )

    def _check_range(self, left, right):
        if (
            not isinstance(left, int) or isinstance(left, bool)
            or not isinstance(right, int) or isinstance(right, bool)
            or not 0 <= left <= right <= self.n
        ):
            raise ValueError("invalid position range")

    def count_less(self, left, right, x):
        self._check_range(left, right)
        if not isinstance(x, int) or isinstance(x, bool):
            raise TypeError("x must be an integer")
        if not 0 <= x <= self.sigma:
            raise ValueError("x outside [0, alphabet_size]")
        return self._count_less(self.root, left, right, x)

    def _count_less(self, node, left, right, x):
        if node is None or left == right:
            return 0
        if x <= node.low:
            return 0
        if node.high < x:
            return right - left

        mid = (node.low + node.high) // 2
        left_l = node.prefix_left[left]
        left_r = node.prefix_left[right]
        right_l = left - left_l
        right_r = right - left_r

        if x <= mid + 1:
            return self._count_less(
                node.left, left_l, left_r, x
            )

        left_count = left_r - left_l
        return left_count + self._count_less(
            node.right, right_l, right_r, x
        )

    def range_freq(self, left, right, low_value, high_value):
        self._check_range(left, right)
        if (
            not isinstance(low_value, int) or isinstance(low_value, bool)
            or not isinstance(high_value, int) or isinstance(high_value, bool)
            or not 0 <= low_value <= high_value <= self.sigma
        ):
            raise ValueError("invalid value range")

        return (
            self.count_less(left, right, high_value)
            - self.count_less(left, right, low_value)
        )

    def count_symbol(self, symbol, left, right):
        if (
            not isinstance(symbol, int) or isinstance(symbol, bool)
            or not 0 <= symbol < self.sigma
        ):
            raise ValueError("symbol outside the alphabet")
        return self.range_freq(left, right, symbol, symbol + 1)

    def rank(self, symbol, end):
        self._check_range(0, end)
        return self.count_symbol(symbol, 0, end)

    def kth(self, left, right, k):
        self._check_range(left, right)
        if (
            not isinstance(k, int) or isinstance(k, bool)
            or not 0 <= k < right - left
        ):
            raise IndexError("k outside the selected range")
        return self._kth(self.root, left, right, k)

    def _kth(self, node, left, right, k):
        if node.low == node.high:
            return node.low

        left_l = node.prefix_left[left]
        left_r = node.prefix_left[right]
        left_count = left_r - left_l

        if k < left_count:
            return self._kth(node.left, left_l, left_r, k)

        right_l = left - left_l
        right_r = right - left_r
        return self._kth(
            node.right, right_l, right_r, k - left_count
        )

    def access(self, index):
        if (
            not isinstance(index, int) or isinstance(index, bool)
            or not 0 <= index < self.n
        ):
            raise IndexError("index out of range")
        return self._access(self.root, index)

    def _access(self, node, index):
        if node.low == node.high:
            return node.low

        left_l = node.prefix_left[index]
        left_count = node.prefix_left[index + 1] - left_l
        if left_count == 1:
            return self._access(node.left, left_l)

        right_index = index - left_l
        return self._access(node.right, right_index)


sequence = [5, 1, 4, 1, 3, 5, 2, 1]
wt = WaveletTree(sequence, alphabet_size=6)

assert wt.count_less(1, 7, 5) == 5
assert wt.count_less(1, 7, 2) == 2
assert wt.range_freq(1, 7, 2, 5) == 3
assert wt.count_symbol(1, 0, 8) == 3
assert wt.rank(1, 4) == 2

assert wt.kth(1, 7, 0) == 1
assert wt.kth(1, 7, 2) == 2
assert wt.kth(1, 7, 5) == 5

assert wt.access(0) == 5
assert wt.access(3) == 1
assert wt.access(7) == 1
~~~

### Đọc code theo bất biến

- `prefix_left[i]` là số phần tử trong prefix có i phần tử đầu đã được phân vào nhánh trái.
- Stable partition giữ thứ tự trong mỗi nhánh.
- `_count_less` chỉ đệ quy một nhánh ở mỗi mức; nhánh trái được cộng toàn bộ khi ngưỡng nằm bên phải.
- `_kth` so sánh k với số phần tử đi trái để quyết định nhánh.
- `_access` dùng hiệu hai prefix liên tiếp để biết phần tử ở vị trí hiện tại đi trái hay phải.
- `root` không thay đổi sau khi build; cấu trúc này phục vụ truy vấn tĩnh.

Node là frozen và prefix_left là tuple, nên dữ liệu điều hướng không bị sửa sau khi xây cây.

## 11. Nén tọa độ cho ký hiệu hoặc giá trị lớn

Nếu đầu vào không nằm trong 0..σ−1, hãy nén các giá trị phân biệt thành rank liên tiếp.

Ví dụ:

~~~python
original = ["pear", "apple", "pear", "orange", "apple"]

alphabet = sorted(set(original))
to_rank = {value: index for index, value in enumerate(alphabet)}
encoded = [to_rank[value] for value in original]

wt = WaveletTree(encoded, alphabet_size=len(alphabet))

# Phần tử nhỏ thứ 3 (k=2) trong toàn dãy, theo thứ tự từ điển:
rank_value = wt.kth(0, len(encoded), 2)
original_value = alphabet[rank_value]
assert original_value == "orange"
~~~

Nén tọa độ giữ nguyên thứ tự tương đối của các giá trị, vì vậy truy vấn kth và khoảng giá trị vẫn có ý nghĩa nếu biên truy vấn được chuyển sang rank tương ứng. Tuy nhiên, rank không giữ khoảng cách số học: hai giá trị gốc cách nhau 1000 đơn vị vẫn có thể có rank liên tiếp.

Nếu cần đếm giá trị trong khoảng số học [a,b), dùng binary search trên danh sách alphabet để tìm:

- `left_rank = bisect_left(alphabet, a)`
- `right_rank = bisect_left(alphabet, b)`

Sau đó truy vấn `range_freq(l,r,left_rank,right_rank)`.

## 12. Độ phức tạp thời gian

Gọi n là số phần tử và σ là số giá trị trong bảng chữ cái.

| Thao tác | Thời gian |
|---|---:|
| Build wavelet tree | O(n log σ) |
| count_less(l,r,x) | O(log σ) |
| range_freq(l,r,a,b) | O(log σ) |
| count_symbol(c,l,r) | O(log σ) |
| rank(c,end) | O(log σ) |
| kth(l,r,k) | O(log σ) |
| access(i) | O(log σ) |

Build xử lý mỗi phần tử ở tối đa O(log σ) mức. Mỗi truy vấn chỉ đi xuống một nhánh tại mỗi mức, nên O(log σ).

Nếu σ=1, cây chỉ có một lá và các truy vấn hợp lệ có thể trả lời trong O(1). Có thể viết cận thống nhất là O(1+log σ).

## 13. Bộ nhớ: prefix-count và biểu diễn succinct

Cần phân biệt hai cách biểu diễn.

### Bản prefix-count dễ hiểu

Mỗi node lưu một số nguyên prefix cho mỗi vị trí của dãy node. Tổng số entry trên một mức là O(n); có O(log σ) mức. Do đó có O(n log σ) số nguyên prefix.

Nếu mỗi số nguyên cần O(log n) bit, dung lượng bit thô của các số đếm có thể là O(n log σ log n), chưa kể overhead object/list trong Python. Bản code trên ưu tiên rõ ràng và dễ kiểm tra, không phải cài đặt succinct.

### Bản bitvector succinct

Thay mảng prefix số nguyên bằng bitvector B ở mỗi node hoặc mỗi mức, kết hợp cấu trúc rank hỗ trợ:

- B chiếm m bit cho m phần tử tại node.
- Rank hỗ trợ trả số bit 0/1 trong prefix nhanh.
- Tổng chiều dài bitvector trên một mức là n.
- Có O(log σ) mức.

Vì vậy phần bitvector chính cần O(n log σ) bit, cộng phần overhead cho rank support và node metadata. Đây là lý do wavelet tree được xem là một cấu trúc biểu diễn gọn.

### So sánh bộ nhớ

| Biểu diễn | Bộ nhớ chính |
|---|---:|
| Dãy gốc | O(n log σ) bit nếu mỗi giá trị dùng log σ bit |
| Prefix-count bằng số nguyên | O(n log σ) số nguyên |
| Wavelet tree succinct | O(n log σ) bit + rank metadata |

Bản succinct có thể giảm bộ nhớ đáng kể so với danh sách số nguyên Python, nhưng cần bitvector đóng gói và rank support hiệu quả.

## 14. Wavelet tree phù hợp với bài toán nào?

Wavelet tree hữu ích khi dãy ít thay đổi nhưng cần nhiều truy vấn về phân phối giá trị theo đoạn:

- Đếm tần suất một ký hiệu trong đoạn văn bản.
- Đếm số điểm số nằm trong một khoảng trên đoạn thời gian.
- Tìm median hoặc kth smallest của một đoạn.
- Trả lời truy vấn quantile trên chuỗi sự kiện.
- Phân tích dãy mã màu, loại giao dịch hoặc trạng thái đã nén thành rank.

Không nên chọn wavelet tree nếu cần cập nhật phần tử tùy ý liên tục mà không có biến thể động phù hợp. Cấu trúc cơ bản là static: sau khi thay đổi dãy, cần rebuild.

### So sánh với cấu trúc khác

| Cấu trúc | Truy vấn tần suất đoạn | Kth trong đoạn | Cập nhật điểm |
|---|---:|---:|---:|
| Quét trực tiếp | O(r−l) | O(m log m) nếu sắp xếp đoạn | Dễ |
| Merge sort tree | O(log² n) | Thường O(log² n log σ) hoặc binary search trên giá trị | O(log² n) nếu cập nhật thiết kế phù hợp |
| Persistent frequency segment tree | O(log σ) với hiệu hai root prefix | O(log σ) | Xây phiên bản theo prefix |
| Wavelet tree | O(log σ) | O(log σ) | Static; bản cơ bản cần rebuild |
| Wavelet matrix | O(log σ) | O(log σ) | Thường static |

Persistent frequency segment tree và wavelet tree đều có thể trả lời kth trong đoạn. Persistent frequency tree thường tạo root cho từng prefix; wavelet tree lưu phân hoạch ổn định của dãy. Lựa chọn phụ thuộc loại truy vấn, cách lưu trữ và yêu cầu phiên bản.

## 15. Các lỗi thường gặp

1. **Không giữ stable partition:** thứ tự phần tử bị đổi, ánh xạ đoạn [l,r) xuống con sai.
2. **Nhầm rank với giá trị:** rank₀(B,i) đếm số bit 0 trong prefix, không phải số lần ký hiệu 0 xuất hiện trong dãy gốc.
3. **Dùng prefix có độ dài m thay vì m+1:** cần prefix[0]=0 và prefix[i] ứng với i phần tử đầu.
4. **Ánh xạ nhánh phải sai:** right_l=l−prefixLeft[l], right_r=r−prefixLeft[r].
5. **Đếm khoảng giá trị sai biên:** [a,b) phải dùng countLess(b)−countLess(a).
6. **Nhầm kth 0-based và 1-based:** code dùng k=0 cho phần tử nhỏ nhất.
7. **Không kiểm tra k trong đoạn:** k phải thuộc 0..r−l−1.
8. **Không xử lý σ=1:** node gốc có thể là lá, không có prefix của nhánh con.
9. **Tạo node con rỗng rồi truy cập như node có dữ liệu:** phải kiểm tra đoạn ánh xạ rỗng hoặc con không tồn tại.
10. **Giả định giá trị gốc luôn nhỏ:** dùng coordinate compression khi alphabet thưa hoặc giá trị lớn.
11. **Coi rank nén là khoảng cách số học:** nén giữ thứ tự, không giữ khoảng cách.
12. **Gọi bản prefix-count là succinct:** danh sách số nguyên tốn nhiều hơn bitvector đóng gói.
13. **Kỳ vọng cập nhật tại chỗ:** wavelet tree cơ bản là cấu trúc tĩnh.
14. **Nhầm range frequency với count của một ký hiệu:** range frequency [a,b) đếm nhiều giá trị; count_symbol chỉ đếm một giá trị.
15. **Không thống nhất khoảng nửa mở:** cả vị trí [l,r) và miền giá trị [a,b) đều không gồm biên phải.

## 16. Bài tập tự kiểm tra

**Câu 1.** Với A=[5,1,4,1,3,5,2,1], n và σ là bao nhiêu nếu miền giá trị là 0..5?

**Câu 2.** Ở node có mid=3, dãy [5,1,4,1,3,5,2,1] tạo ra bitvector nào?

**Câu 3.** Vì sao stable partition cần giữ thứ tự xuất hiện ban đầu trong từng nhánh?

**Câu 4.** Nếu prefixLeft=[0,0,1,1,2], đoạn [1,4) ánh xạ xuống nhánh trái thành đoạn nào?

**Câu 5.** Viết công thức rangeFreq(l,r,a,b) theo countLess.

**Câu 6.** Với A[1:7]=[1,4,1,3,5,2], có bao nhiêu giá trị thuộc [2,5)?

**Câu 7.** Với đoạn có m phần tử, chỉ số k nào chọn phần tử nhỏ nhất? Chỉ số nào chọn lớn nhất?

**Câu 8.** Vì sao kth chỉ cần đi xuống một nhánh ở mỗi mức?

**Câu 9.** Với σ=1, cấu trúc có bao nhiêu mức phân hoạch?

**Câu 10.** Vì sao coordinate compression giữ thứ tự nhưng không giữ khoảng cách số học?

**Câu 11.** Bản prefix-count bằng Python list có bộ nhớ khác gì wavelet tree succinct?

**Câu 12.** Vì sao wavelet tree cơ bản không thích hợp cho cập nhật điểm tùy ý thường xuyên?

### Gợi ý đáp án

1. n=8; σ=6 nếu universe khai báo 0..5, dù chỉ có 5 giá trị phân biệt thực sự xuất hiện.
2. [1,0,1,0,0,1,0,0].
3. Để mọi đoạn liên tục ở node cha được ánh xạ thành đoạn liên tục ở node con thông qua hai giá trị rank tại biên.
4. prefixLeft[1]=0 và prefixLeft[4]=2, nên đoạn trái là [0,2).
5. countLess(l,r,b)−countLess(l,r,a).
6. Có 3 giá trị: 4,3,2.
7. k=0 chọn nhỏ nhất; k=m−1 chọn lớn nhất.
8. left_count cho biết có bao nhiêu phần tử thuộc miền trái; so sánh k với số đó xác định chắc chắn nhánh chứa thứ hạng cần tìm.
9. Không có mức phân hoạch; root là một lá.
10. Các giá trị được thay bằng thứ hạng trong danh sách đã sắp xếp; thứ tự tương đối còn nguyên nhưng khoảng cách gốc bị loại bỏ.
11. Prefix-count lưu O(n log σ) số nguyên; succinct dùng khoảng O(n log σ) bit cho bitvector chính cộng rank metadata.
12. Thay một phần tử có thể làm thay đổi phân hoạch và prefix-rank ở nhiều node; bản static không có cơ chế cập nhật hiệu quả.

## Ghi nhớ

Wavelet tree là cấu trúc tĩnh cho dãy ký hiệu thuộc bảng chữ cái σ. Mỗi node chia miền giá trị thành hai nửa và stable-partition dãy theo nhánh trái/phải. Bitvector hoặc prefixLeft ghi số phần tử đi trái trong mỗi prefix; nhờ rank, đoạn [l,r) ở cha được ánh xạ thành hai đoạn liên tục ở con.

countLess(l,r,x) đếm phần tử nhỏ hơn x; rangeFreq(l,r,a,b)=countLess(l,r,b)−countLess(l,r,a). Rank của ký hiệu là tần suất trong prefix, còn kth đi theo nhánh dựa trên số phần tử trái. Access lần theo bit của vị trí đến lá. Các truy vấn này có O(log σ) thời gian sau khi xây cây O(n log σ).

Bản prefix-count dễ hiểu lưu O(n log σ) số nguyên; wavelet tree succinct dùng bitvector đóng gói cần O(n log σ) bit cộng metadata rank. Khi giá trị gốc lớn hoặc rời rạc, dùng coordinate compression và ánh xạ kết quả về bảng chữ cái ban đầu. Wavelet tree cơ bản phù hợp với workload tĩnh có nhiều truy vấn đoạn; nếu cần cập nhật thường xuyên, hãy cân nhắc cấu trúc động hoặc xây dựng lại theo batch.
