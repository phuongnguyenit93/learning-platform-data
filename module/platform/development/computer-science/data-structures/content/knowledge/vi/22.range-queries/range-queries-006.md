# Bảng thưa (sparse table) cho dữ liệu tĩnh

Một hệ thống thống kê có thể cần trả lời hàng triệu câu hỏi như: giá trị nhỏ nhất trong đoạn ngày [l, r), mức nhiệt độ cao nhất trong một khoảng thời gian, hoặc ước chung lớn nhất của một dãy số. Nếu dữ liệu không thay đổi sau khi xây chỉ mục, ta có thể tiền xử lý để mỗi truy vấn chỉ cần một vài lần truy cập mảng.

**Bảng thưa (sparse table)** là cấu trúc dữ liệu tiền xử lý các đoạn có độ dài là lũy thừa của hai. Với những phép toán vừa **kết hợp** vừa **lũy đẳng** như min, max, gcd, bitwise AND và bitwise OR, sparse table trả lời truy vấn đoạn không rỗng trong **O(1)** sau khi xây bảng O(n log n). Cấu trúc này đặc biệt hữu ích cho RMQ (Range Minimum Query) trên mảng tĩnh.

Bài thuộc chương **Truy vấn đoạn** của mô-đun **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mô-đun xây dựng nền tảng qua **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**, tập trung vào bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào sparse table cho dữ liệu tĩnh, quy ước đoạn nửa mở, điều kiện để truy vấn O(1), cài đặt Python và cách chọn cấu trúc thay thế khi dữ liệu thay đổi hoặc phép toán không phù hợp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao sparse table phù hợp với dữ liệu tĩnh và nhiều truy vấn đoạn.
2. Mô tả bảng `st[k][i]` lưu kết quả trên đoạn dài 2^k bắt đầu tại i.
3. Xây sparse table bằng cách ghép hai nửa có độ dài bằng nhau.
4. Trả lời truy vấn min/max/gcd trên đoạn [l, r) trong O(1).
5. Giải thích vai trò của tính kết hợp và tính lũy đẳng trong phép truy vấn hai khối chồng lấp.
6. Phân biệt sparse table O(1) với cách phân rã đoạn thành các khối rời nhau O(log n).
7. Nhận diện vì sao phép cộng không dùng được công thức chồng lấp.
8. Cài đặt sparse table tổng quát bằng Python và kiểm thử các biên.
9. So sánh sparse table với prefix sums, Fenwick tree và segment tree.
10. Chọn cấu trúc phù hợp dựa trên phép toán, tần suất truy vấn và nhu cầu cập nhật.

## 2. Bài toán truy vấn đoạn trên dữ liệu tĩnh

### 2.1. Truy vấn đoạn là gì?

Cho mảng:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

Một truy vấn đoạn yêu cầu tính một kết quả trên một khoảng phần tử liên tiếp. Ví dụ:

- Giá trị nhỏ nhất trong A[1..5].
- Giá trị lớn nhất từ ngày thứ 10 đến ngày thứ 30.
- GCD của các số trong một đoạn.
- AND bitwise của các cờ trong một khoảng.

Nếu có Q truy vấn và mỗi truy vấn quét toàn đoạn, tổng thời gian có thể lên tới O(Qn). Khi Q rất lớn, việc tiền xử lý trở nên có ích.

### 2.2. Dữ liệu tĩnh nghĩa là gì?

Trong bài này, **dữ liệu tĩnh** nghĩa là mảng không bị cập nhật sau khi xây sparse table.

Ta có thể:

1. Đọc mảng ban đầu.
2. Xây bảng tiền xử lý.
3. Trả lời nhiều truy vấn trên cùng mảng.
4. Giữ nguyên các giá trị trong suốt vòng đời chỉ mục.

Nếu thay đổi một phần tử, nhiều ô đã tiền xử lý có thể trở nên sai. Sparse table cơ bản không hỗ trợ cập nhật điểm hiệu quả; khi có cập nhật, thường nên dùng segment tree hoặc một cấu trúc khác.

### 2.3. Ví dụ truy vấn minimum

Với:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

Truy vấn min trên [1, 6) xét các phần tử ở chỉ số 1, 2, 3, 4, 5:

~~~text
A[1:6] = [2, 9, 4, 6, 1]
min = 1
~~~

Sparse table sẽ trả lời kết quả này bằng cách đọc hai ô đã tính trước, thay vì quét năm phần tử.

## 3. Quy ước đoạn và phép toán

### 3.1. Dùng đoạn nửa mở [l, r)

Toàn bài dùng quy ước:

\[
[l,r)=\{l,l+1,\ldots,r-1\}.
\]

Độ dài đoạn là:

\[
length=r-l.
\]

Điều kiện của một truy vấn hợp lệ trên mảng n phần tử:

\[
0\le l<r\le n.
\]

Đoạn phải không rỗng. Với min hoặc max, kết quả của đoạn rỗng không được định nghĩa nếu ta không cung cấp một phần tử đơn vị phù hợp.

Quy ước nửa mở có một số lợi ích:

- Độ dài tính bằng r−l.
- Hai đoạn [a,b) và [b,c) nối nhau mà không trùng phần tử.
- Đoạn toàn mảng là [0,n).
- Chuyển đổi giữa slicing Python và truy vấn rất tự nhiên.

### 3.2. Phép toán kết hợp (associative)

Một phép toán op có tính kết hợp nếu:

\[
op(op(a,b),c)=op(a,op(b,c)).
\]

Tính kết hợp cho phép chia một đoạn thành các phần nhỏ, tính riêng kết quả từng phần rồi ghép lại mà không phụ thuộc cách đặt dấu ngoặc.

Ví dụ:

- min: min(min(a,b),c) = min(a,min(b,c)).
- max: có tính kết hợp.
- gcd trên các số nguyên không âm: có tính kết hợp.
- Tổng: có tính kết hợp.
- Phép AND/OR bitwise: có tính kết hợp.

### 3.3. Phép toán lũy đẳng (idempotent)

Một phép toán lũy đẳng thỏa:

\[
op(x,x)=x.
\]

Ví dụ:

- min(x,x) = x.
- max(x,x) = x.
- gcd(x,x) = x khi miền giá trị là số nguyên không âm; nếu dữ liệu có số âm, chuẩn hóa bằng trị tuyệt đối trước khi xây bảng.
- x AND x = x.
- x OR x = x.

Phép cộng không lũy đẳng:

\[
x+x\ne x
\]

trong trường hợp tổng quát.

Tính lũy đẳng là điều kiện quan trọng cho truy vấn O(1) bằng hai khối chồng lấp. Sparse table vẫn có thể dùng với phép toán kết hợp không lũy đẳng, nhưng phải ghép các khối **không chồng lấp**, thường cần O(log n) khối cho một truy vấn.

### 3.4. Thứ tự phần tử

Cài đặt tổng quát giữ nguyên thứ tự trái sang phải khi ghép hai nửa. Ta không cần phép toán giao hoán để xây bảng hoặc dùng công thức chồng lấp nếu phép toán vừa kết hợp vừa lũy đẳng; điều quan trọng là hai khối được ghép đúng thứ tự và vùng giao nhau xuất hiện liên tiếp trong cả hai kết quả.

Trong các ví dụ chính, min, max, gcd, AND và OR đều có tính giao hoán, nên thứ tự ghép không gây khác biệt.

## 4. Ý tưởng sparse table: các đoạn dài lũy thừa của hai

### 4.1. Định nghĩa bảng

Gọi A là mảng có n phần tử. Đặt:

\[
st[k][i]
\]

là kết quả áp dụng phép toán lên đoạn:

\[
[i,i+2^k).
\]

Nói cách khác:

- `st[0][i]` chứa A[i], vì đoạn có độ dài 1.
- `st[1][i]` chứa kết quả trên hai phần tử A[i], A[i+1].
- `st[2][i]` chứa kết quả trên bốn phần tử bắt đầu tại i.
- `st[3][i]` chứa kết quả trên tám phần tử bắt đầu tại i.

Chỉ lưu những đoạn nằm hoàn toàn trong mảng.

### 4.2. Các mức của bảng

Với ví dụ:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

Mức k = 0:

~~~text
st[0] = [7, 2, 9, 4, 6, 1, 8]
~~~

Mức k = 1, mỗi ô là min của hai phần tử liên tiếp:

~~~text
st[1] = [2, 2, 4, 4, 1, 1]
~~~

Mức k = 2, mỗi ô là min của bốn phần tử liên tiếp:

~~~text
st[2] = [2, 2, 1, 1]
~~~

Mức k = 3 không tồn tại vì 2^3 = 8 lớn hơn n = 7.

### 4.3. Công thức xây dựng

Đoạn độ dài 2^k có thể chia thành hai nửa liên tiếp, mỗi nửa dài 2^(k−1):

\[
[i,i+2^k)
=
[i,i+2^{k-1})
\cup
[i+2^{k-1},i+2^k).
\]

Do phép toán kết hợp:

\[
st[k][i]
=
op\left(
st[k-1][i],
st[k-1][i+2^{k-1}]
\right).
\]

Đây là công thức cốt lõi của sparse table.

### 4.4. Sơ đồ ghép hai nửa

~~~text
Đoạn dài 8 bắt đầu tại i:

[i, i+8)
|-------------|
|-----|-------|
  4       4

st[3][i] = op(st[2][i], st[2][i+4])
~~~

Mỗi ô ở mức mới được xây từ hai ô mức trước. Vì vậy không cần tính lại toàn bộ đoạn từ đầu.

## 5. Xây dựng sparse table trong Python

### 5.1. Cài đặt tổng quát

Lớp sau nhận một dãy giá trị và một phép toán op. Các hàng của bảng được lưu gọn: hàng k chỉ có n−2^k+1 ô hợp lệ.

~~~python
class SparseTable:
    def __init__(self, values, op):
        self.values = list(values)
        self.n = len(self.values)
        self.op = op
        self.table = []

        if self.n == 0:
            return

        # Mức 0: các đoạn có độ dài 1.
        self.table.append(self.values[:])

        k = 1
        while (1 << k) <= self.n:
            width = 1 << k
            half = width >> 1
            previous = self.table[k - 1]

            row = [
                op(previous[i], previous[i + half])
                for i in range(self.n - width + 1)
            ]

            self.table.append(row)
            k += 1

    def query(self, left, right):
        """Trả kết quả trên đoạn nửa mở [left, right)."""
        if not 0 <= left < right <= self.n:
            raise IndexError("đoạn truy vấn phải thỏa 0 <= left < right <= n")

        length = right - left
        k = length.bit_length() - 1
        width = 1 << k

        left_result = self.table[k][left]
        right_result = self.table[k][right - width]

        return self.op(left_result, right_result)
~~~

### 5.2. Xây bảng cho minimum

~~~python
values = [7, 2, 9, 4, 6, 1, 8]
rmq = SparseTable(values, min)

assert rmq.query(1, 6) == 1
assert rmq.query(0, 3) == 2
assert rmq.query(3, 4) == 4
assert rmq.query(0, 7) == 1
~~~

### 5.3. Xây bảng cho maximum và GCD

~~~python
from math import gcd

values = [18, 30, 42, 12, 24, 6]

range_max = SparseTable(values, max)
range_gcd = SparseTable(values, gcd)

assert range_max.query(1, 5) == 42
assert range_gcd.query(0, 3) == 6
assert range_gcd.query(3, 6) == 6
~~~

Các phép toán này đều kết hợp và lũy đẳng nên có thể dùng công thức truy vấn O(1). Ví dụ GCD ở đây dùng số nguyên không âm; nếu đầu vào có thể âm, hãy chuẩn hóa từng phần tử bằng `abs` trước khi xây bảng.

### 5.4. Chi phí xây bảng

Có khoảng \(\lfloor\log_2 n\rfloor+1\) mức. Mức k có n−2^k+1 ô, nên tổng số ô:

\[
\sum_{k=0}^{\lfloor\log_2 n\rfloor}(n-2^k+1)
=O(n\log n).
\]

Mỗi ô mới chỉ cần một lần gọi op, vì vậy:

- Thời gian xây: O(n log n), giả sử op có chi phí O(1).
- Bộ nhớ: O(n log n).
- Số mức: O(log n).

Nếu phép toán có chi phí C thay vì O(1), thời gian xây sẽ là O(n log n × C).

## 6. Truy vấn O(1) bằng hai khối chồng lấp

### 6.1. Chọn độ dài khối lớn nhất không vượt đoạn

Với truy vấn [l,r), đặt:

\[
len=r-l
\]

và:

\[
k=\lfloor\log_2 len\rfloor,\qquad block=2^k.
\]

Hai khối được chọn:

- Khối trái: [l, l+block).
- Khối phải: [r−block, r).

Cả hai có cùng độ dài block và đều nằm trong đoạn truy vấn.

### 6.2. Ví dụ

Với đoạn [1,6), độ dài là 5:

\[
k=\lfloor\log_2 5\rfloor=2,\quad block=4.
\]

Hai khối:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
     0  1  2  3  4  5  6

Truy vấn [1, 6):
     [2, 9, 4, 6, 1]

Khối trái [1, 5):
     [2, 9, 4, 6]

Khối phải [2, 6):
        [9, 4, 6, 1]

Vùng giao:
        [9, 4, 6]
~~~

Hai khối phủ toàn bộ truy vấn; một phần ở giữa xuất hiện trong cả hai.

### 6.3. Vì sao chồng lấp không làm sai kết quả?

Gọi:

- P là phần chỉ thuộc khối trái.
- M là vùng giao.
- S là phần chỉ thuộc khối phải.

Kết quả khối trái là op(P, M), khối phải là op(M, S). Ghép hai kết quả:

\[
op(op(P,M),op(M,S)).
\]

Nhờ tính kết hợp, ta có thể nhóm lại:

\[
op(P,op(M,op(M,S))).
\]

Vì phép toán lũy đẳng nên:

\[
op(M,M)=M.
\]

Do đó kết quả bằng:

\[
op(P,op(M,S)),
\]

chính là kết quả trên toàn bộ đoạn [l,r).

Nếu hai khối chỉ tiếp xúc mà không chồng lấp (khi len là đúng lũy thừa của hai), chúng ghép thành đoạn truy vấn mà không có phần tử nào bị lặp. Công thức vẫn đúng.

### 6.4. Độ phức tạp truy vấn

Truy vấn chỉ cần:

1. Tính k bằng bit_length().
2. Đọc hai ô trong bảng.
3. Gọi phép toán một lần.

Vì vậy, truy vấn tốn O(1) thời gian và O(1) bộ nhớ phụ, giả sử phép toán có chi phí O(1).

## 7. Các phép toán phù hợp và không phù hợp

### 7.1. Những phép toán thường dùng

| Phép toán | Kết hợp | Lũy đẳng | Sparse table O(1) |
| --- | --- | --- | --- |
| Minimum | Có | Có | Có |
| Maximum | Có | Có | Có |
| GCD | Có | Có | Có |
| Bitwise AND | Có | Có | Có |
| Bitwise OR | Có | Có | Có |
| Tổng | Có | Không | Không dùng hai khối chồng lấp |
| Tích | Có | Không | Không dùng hai khối chồng lấp nói chung |
| XOR | Có | Không | Không dùng hai khối chồng lấp nói chung |

Điều kiện chính là phép toán phải kết hợp và lũy đẳng. Các ví dụ phổ biến ở trên cũng giao hoán, nhưng công thức chồng lấp chỉ cần giữ thứ tự kết hợp và lũy đẳng.

### 7.2. Vì sao tổng đoạn không dùng được hai khối chồng lấp?

Với mảng:

~~~text
A = [1, 2, 3, 4, 5]
~~~

Truy vấn tổng [0,5), chọn block = 4:

- Khối trái [0,4): tổng = 10.
- Khối phải [1,5): tổng = 14.

Cộng hai kết quả được 24, trong khi tổng thật là 15. Các phần tử 2, 3, 4 bị cộng hai lần.

Nguyên nhân là:

\[
x+x\ne x.
\]

Tổng có tính kết hợp nhưng không lũy đẳng.

### 7.3. Cách xử lý tổng đoạn

Nếu dữ liệu tĩnh và chỉ cần tổng, **prefix sums** thường đơn giản hơn:

\[
prefix[i]=A[0]+A[1]+\cdots+A[i-1].
\]

Khi đó:

\[
sum(l,r)=prefix[r]-prefix[l].
\]

Tiền xử lý O(n), mỗi truy vấn O(1), bộ nhớ O(n).

Nếu cần cập nhật điểm và truy vấn tổng, dùng Fenwick tree hoặc segment tree. Nếu phép toán là min/max và có cập nhật, segment tree thường phù hợp hơn sparse table cơ bản.

### 7.4. Phép toán kết hợp nhưng không lũy đẳng

Ta vẫn có thể dùng sparse table để trả lời truy vấn bằng cách phân rã [l,r) thành các khối lũy thừa hai **rời nhau**. Mỗi khối được lấy từ bảng đúng một lần; kết quả ghép theo thứ tự trái sang phải.

Số khối trong phân rã tối đa O(log n), nên truy vấn mất O(log n). Cách này dùng được cho phép toán kết hợp như tổng, phép nối chuỗi hoặc phép nhân ma trận (nếu chi phí mỗi phép toán được tính riêng).

Nếu muốn truy vấn O(1) cho một phép toán kết hợp bất kỳ trên dữ liệu tĩnh, có thể cân nhắc **Disjoint Sparse Table**. Cấu trúc đó xây các tiền tố/hậu tố trong từng khối để một truy vấn ghép đúng hai phần rời nhau bằng một phép toán; đây là biến thể khác với sparse table chồng lấp trong bài.

## 8. Ứng dụng: Range Minimum Query (RMQ)

### 8.1. RMQ là gì?

RMQ yêu cầu tìm giá trị nhỏ nhất trong một đoạn của mảng:

\[
RMQ(l,r)=\min(A[l],A[l+1],\ldots,A[r-1]).
\]

Đây là bài toán tiêu biểu cho sparse table.

Ví dụ dữ liệu cảm biến:

~~~text
Nhiệt độ theo giờ:
[31, 29, 30, 27, 28, 25, 26, 32]

RMQ(2, 7) = min(30, 27, 28, 25, 26) = 25
~~~

Nếu dữ liệu cảm biến đã đóng băng và hệ thống nhận rất nhiều truy vấn, sparse table cho phép trả lời mỗi RMQ trong O(1).

### 8.2. Truy vấn giá trị và truy vấn vị trí

Đôi khi ta cần vị trí của giá trị nhỏ nhất, không chỉ giá trị. Có thể lưu cặp (value, index) và dùng phép toán chọn cặp nhỏ hơn theo thứ tự từ điển:

~~~python
def choose_leftmost_min(a, b):
    return min(a, b)

items = [(value, index) for index, value in enumerate([7, 2, 9, 2, 6])]
argmin_table = SparseTable(items, choose_leftmost_min)

assert argmin_table.query(0, 5) == (2, 1)
~~~

Vì so sánh tuple Python ưu tiên phần tử đầu rồi tới phần tử thứ hai, cặp (value,index) chọn giá trị nhỏ nhất và nếu hòa thì chọn vị trí trái nhất. Phép chọn này kết hợp và lũy đẳng, nên vẫn phù hợp với sparse table O(1).

### 8.3. RMQ và LCA

Một ứng dụng quan trọng là tìm tổ tiên chung thấp nhất (Lowest Common Ancestor, LCA) trong cây:

1. Euler tour cây để tạo dãy đỉnh được thăm.
2. Lưu cặp `(depth, vertex)` tại mỗi vị trí Euler.
3. Lấy vị trí xuất hiện đầu tiên của u và v, rồi sắp hai vị trí theo thứ tự tăng dần để tạo đoạn RMQ.
4. Phần tử có depth nhỏ nhất trên đoạn đó chứa đỉnh LCA(u,v); dùng tie-break nhất quán nếu cần.

Bài toán bước 4 là RMQ trên dãy cặp, với phép chọn cặp có depth nhỏ hơn (và tie-break theo vertex nếu cần). Sparse table có thể tiền xử lý dãy này và trả lời mỗi LCA trong O(1) sau khi xây chỉ mục, với điều kiện cấu trúc cây và Euler tour không thay đổi.

## 9. Sparse table và các cấu trúc truy vấn đoạn khác

### 9.1. So sánh tổng quan

| Cấu trúc | Xây dựng | Truy vấn đoạn | Cập nhật điểm | Phép toán |
| --- | --- | --- | --- | --- |
| Prefix sums | O(n) | O(1) cho tổng | O(n) nếu xây lại | Tổng hoặc phép có inverse phù hợp |
| Sparse table idempotent | O(n log n) | O(1) | Không hiệu quả | Kết hợp + lũy đẳng |
| Sparse table phân rã rời | O(n log n) | O(log n) | Không hiệu quả | Kết hợp |
| Disjoint Sparse Table | O(n log n) | O(1) | Không hiệu quả | Kết hợp |
| Fenwick tree | O(n) hoặc O(n log n) | O(log n) cho prefix/range phù hợp | O(log n) | Thường dùng tổng và phép toán có inverse |
| Segment tree | O(n) | O(log n) | O(log n) | Phép kết hợp |

Bảng mô tả các phiên bản phổ biến; chi tiết hỗ trợ cập nhật và phép toán còn tùy cách triển khai.

### 9.2. Khi nào chọn sparse table?

Chọn sparse table O(1) khi:

- Mảng không thay đổi sau tiền xử lý.
- Có nhiều truy vấn đoạn.
- Phép toán kết hợp và lũy đẳng.
- Bộ nhớ O(n log n) chấp nhận được.
- Muốn truy vấn ngắn và nhanh, đặc biệt với RMQ.

### 9.3. Khi nào chọn segment tree?

Chọn segment tree khi:

- Có cập nhật điểm hoặc cập nhật đoạn.
- Cần truy vấn min/max/sum/gcd trên dữ liệu thay đổi.
- Phép toán kết hợp nhưng không lũy đẳng.
- Cần giữ dữ liệu trực tuyến sau mỗi cập nhật.

### 9.4. Khi nào chọn Fenwick tree hoặc prefix sums?

- Prefix sums: dữ liệu tĩnh, truy vấn tổng đoạn nhiều lần.
- Fenwick tree: tổng tiền tố/đoạn với cập nhật điểm; có thể mở rộng cho một số phép toán khác.
- Sparse table: dữ liệu tĩnh, truy vấn min/max/gcd hoặc phép toán lũy đẳng tương tự.

## 10. Tính đúng đắn và các bất biến

### 10.1. Bất biến của từng ô

Với mọi k và i hợp lệ:

\[
st[k][i]
=
op(A[i],A[i+1],\ldots,A[i+2^k-1]).
\]

Ở mức 0, bất biến đúng vì `st[0][i] = A[i]`.

Giả sử bất biến đúng ở mức k−1. Mức k ghép hai đoạn liên tiếp, mỗi đoạn dài 2^(k−1), bằng công thức xây dựng. Tính kết hợp bảo đảm kết quả bằng phép toán trên toàn đoạn dài 2^k. Do đó bất biến đúng ở mọi mức bằng quy nạp.

### 10.2. Bất biến của truy vấn

Với truy vấn [l,r), hai khối:

\[
[l,l+2^k)
\]

và:

\[
[r-2^k,r)
\]

nằm trong đoạn truy vấn và phủ hết đoạn. Chúng có thể chồng lấp, nhưng phần giao xuất hiện đúng hai lần liên tiếp trong biểu thức kết quả. Tính lũy đẳng loại bỏ lần xuất hiện lặp đó; tính kết hợp cho phép đặt lại dấu ngoặc mà không đổi kết quả.

Vì vậy kết quả `op(st[k][l], st[k][r−2^k])` chính là kết quả của toàn đoạn.

## 11. Những lỗi thường gặp

**Lỗi 1 — Dùng sparse table cho dữ liệu cập nhật liên tục.** Một lần thay đổi có thể làm sai nhiều ô ở nhiều mức; segment tree phù hợp hơn.

**Lỗi 2 — Nghĩ mọi phép toán kết hợp đều dùng được truy vấn O(1) chồng lấp.** Cần thêm tính lũy đẳng.

**Lỗi 3 — Dùng hai khối chồng lấp để tính tổng.** Phần giao sẽ bị tính hai lần.

**Lỗi 4 — Nhầm đoạn [l,r) với đoạn đóng [l,r].** Bài này dùng nửa mở; độ dài là r−l và chỉ số phải nhỏ hơn r.

**Lỗi 5 — Tính k bằng log sai hoặc làm tròn số thực.** Dùng `length.bit_length() - 1` để tính floor(log2(length)) chính xác trên số nguyên dương.

**Lỗi 6 — Xây cả những đoạn vượt cuối mảng.** Mức k chỉ có n−2^k+1 ô hợp lệ.

**Lỗi 7 — Truy vấn đoạn rỗng.** Công thức chọn mức không có ý nghĩa khi length = 0; code chủ động từ chối đoạn rỗng.

**Lỗi 8 — Quên rằng mảng rỗng không có truy vấn hợp lệ.** Constructor có thể tạo bảng rỗng, nhưng mọi query đều bị từ chối.

**Lỗi 9 — Ghép hai nửa sai độ lệch.** Nửa phải bắt đầu tại i+2^(k−1), không phải i+2^k.

**Lỗi 10 — Dùng phép toán có trạng thái hoặc không ổn định.** Sparse table giả định op cho cùng kết quả khi được gọi trên cùng đầu vào; không nên dùng hàm phụ thuộc thời gian hay thay đổi dữ liệu.

**Lỗi 11 — Không xác định quy tắc khi giá trị bằng nhau.** Nếu cần vị trí argmin/argmax, hãy định nghĩa tie-break như chọn chỉ số nhỏ nhất.

**Lỗi 12 — Nhầm sparse table với Disjoint Sparse Table.** Bảng thường dùng hai khối chồng lấp và cần idempotence cho O(1); Disjoint Sparse Table là cấu trúc khác dùng các phần rời nhau cho phép toán kết hợp tổng quát.

**Lỗi 13 — Ước lượng bộ nhớ chỉ theo n.** Bảng có O(n log n) ô; với n lớn, bộ nhớ có thể là giới hạn trước thời gian truy vấn.

**Lỗi 14 — Quên chi phí của phép toán.** Phân tích O(1) mỗi truy vấn giả định op có chi phí O(1); nếu op làm việc trên chuỗi dài hoặc ma trận lớn, chi phí đó phải được tính riêng.

## 12. Bài tập vận dụng có đáp án

Dùng mảng:

~~~text
A = [7, 2, 9, 4, 6, 1, 8]
~~~

### Bài 1 — Độ dài truy vấn

Độ dài của đoạn [1,6) là bao nhiêu?

**Đáp án:** 5 phần tử.

### Bài 2 — Mức cần dùng

Với đoạn dài 5, chọn k bằng bao nhiêu và block bằng bao nhiêu?

**Đáp án:** k = floor(log2 5) = 2; block = 4.

### Bài 3 — Hai khối

Với truy vấn [1,6), hai khối dài 4 là những đoạn nào?

**Đáp án:** [1,5) và [2,6).

### Bài 4 — RMQ

Giá trị nhỏ nhất trên [1,6) là bao nhiêu?

**Đáp án:** 1.

### Bài 5 — Lũy đẳng

Vì sao min phù hợp với công thức hai khối chồng lấp?

**Đáp án:** Vì min(x,x)=x; phần giao bị xét hai lần nhưng không làm thay đổi kết quả.

### Bài 6 — Tổng đoạn

Vì sao không dùng hai khối chồng lấp để tính tổng?

**Đáp án:** Phần giao bị cộng hai lần và x+x không bằng x nói chung.

### Bài 7 — Số mức

Mảng có n = 7 phần tử cần các mức k nào?

**Đáp án:** k = 0, 1, 2 vì 2^k không vượt 7.

### Bài 8 — Kích thước hàng

Ở mức k = 2 với n = 7, có bao nhiêu ô hợp lệ?

**Đáp án:** 7−4+1 = 4 ô.

### Bài 9 — Truy vấn một phần tử

RMQ(i,i+1) trả về gì?

**Đáp án:** A[i]. Khi đó k=0 và hai khối cùng là đoạn một phần tử.

### Bài 10 — GCD

GCD có thể dùng sparse table O(1) không?

**Đáp án:** Có. GCD kết hợp và lũy đẳng nếu kết quả được chuẩn hóa không âm.

### Bài 11 — Cập nhật điểm

Nếu thay A[3] sau khi xây bảng, có thể chỉ sửa st[0][3] không?

**Đáp án:** Không. Mọi đoạn ở các mức cao hơn chứa vị trí 3 cũng có thể sai; sparse table cơ bản không hỗ trợ cập nhật hiệu quả.

### Bài 12 — Chọn cấu trúc cho tổng

Mảng tĩnh chỉ cần nhiều truy vấn tổng đoạn. Cấu trúc nào đơn giản hơn sparse table?

**Đáp án:** Prefix sums: xây O(n), truy vấn O(1) bằng hiệu hai prefix.

### Bài 13 — Phép kết hợp không lũy đẳng

Nếu cần phép nối chuỗi trên đoạn, có thể dùng sparse table không?

**Đáp án:** Có thể dùng phân rã các khối rời nhau O(log n), hoặc Disjoint Sparse Table để đạt O(1); không dùng công thức hai khối chồng lấp.

### Bài 14 — LCA

Tại sao sparse table có thể hỗ trợ LCA qua Euler tour?

**Đáp án:** LCA có thể quy về RMQ độ sâu trên một đoạn Euler tour; min độ sâu là phép toán lũy đẳng.

## 13. Quy trình chọn cấu trúc truy vấn đoạn

Khi gặp bài toán truy vấn đoạn, hãy xác định:

1. **Dữ liệu có thay đổi không?** Nếu có cập nhật, sparse table cơ bản thường không phù hợp.
2. **Phép toán là gì?** Min, max, gcd, AND, OR, tổng hay phép ghép khác?
3. **Có tính kết hợp không?** Nếu không, không thể ghép các khối theo công thức sparse table tiêu chuẩn.
4. **Có tính lũy đẳng không?** Nếu muốn dùng hai khối chồng lấp O(1), cần tính chất này.
5. **Có cần thứ tự không?** Với phép toán không giao hoán, giữ thứ tự ghép trái sang phải.
6. **Đoạn có thể rỗng không?** Nếu có, định nghĩa identity hoặc quy tắc API riêng.
7. **Số truy vấn so với số cập nhật:** Nhiều truy vấn trên dữ liệu tĩnh làm chi phí tiền xử lý đáng giá.
8. **Bộ nhớ:** O(n log n) có nằm trong giới hạn không?
9. **Chọn phương án:** Sparse table O(1), phân rã rời O(log n), prefix sums, Fenwick hoặc segment tree.
10. **Kiểm thử:** n=0, n=1, đoạn dài 1, đoạn toàn mảng, độ dài là lũy thừa hai và ngay dưới/sát lũy thừa hai.

## 14. Tổng kết

**Sparse table** tiền xử lý các đoạn có độ dài 1, 2, 4, 8, ... bằng cách ghép hai nửa đã biết. Với mảng tĩnh dài n và phép toán có chi phí O(1), việc xây bảng tốn O(n log n) thời gian và bộ nhớ.

Đối với phép toán **kết hợp và lũy đẳng** như min, max, gcd, AND và OR, một truy vấn [l,r) có thể dùng hai khối dài \(2^{\lfloor\log_2(r-l)\rfloor}\) ở hai đầu đoạn. Hai khối phủ toàn bộ đoạn và có thể chồng lấp; tính lũy đẳng loại bỏ phần bị lặp, nên truy vấn chỉ tốn O(1).

Không áp dụng công thức chồng lấp cho tổng, tích hoặc XOR nói chung. Với tổng tĩnh, prefix sums thường đơn giản; với dữ liệu cập nhật, segment tree hoặc Fenwick tree phù hợp hơn. Nếu phép toán chỉ kết hợp mà không lũy đẳng, có thể phân rã thành các khối rời nhau O(log n) hoặc cân nhắc Disjoint Sparse Table.

Hãy nhớ ba điều khi chọn cấu trúc: **dữ liệu tĩnh, phép toán kết hợp, và tính lũy đẳng cho truy vấn chồng lấp O(1)**. Khi ba điều kiện phù hợp, sparse table là một chỉ mục gọn về cách truy vấn và rất nhanh cho các bài toán RMQ.
