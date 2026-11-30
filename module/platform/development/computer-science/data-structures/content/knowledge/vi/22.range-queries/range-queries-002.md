# Tính kết hợp, phần tử đơn vị, phép nghịch đảo và tính lũy đẳng

Một cấu trúc dữ liệu truy vấn đoạn không chỉ phụ thuộc vào số phần tử và cách chia đoạn. Nó còn phụ thuộc vào **phép toán dùng để gộp các phần tử**. Tổng, tích, min, max, gcd, XOR và phép nối chuỗi có những tính chất đại số khác nhau; các tính chất đó quyết định ta có thể dùng prefix sums, Fenwick tree, segment tree hay sparse table.

Bốn tính chất cần nhận biết là:

- **Tính kết hợp (associativity):** có thể đổi cách đặt dấu ngoặc mà không đổi kết quả.
- **Phần tử đơn vị (identity):** một giá trị trung hòa khi gộp với phần tử khác.
- **Phép nghịch đảo (inverse):** có thể khử một phần đã gộp để lấy phần còn lại.
- **Tính lũy đẳng (idempotence):** gộp một giá trị với chính nó vẫn giữ nguyên giá trị đó.

Chúng không đồng nghĩa với nhau. Ví dụ, phép min có tính kết hợp, có phần tử đơn vị là \(+\infty\), có tính lũy đẳng nhưng không có phép nghịch đảo tổng quát. Phép cộng số nguyên có tính kết hợp, đơn vị 0 và nghịch đảo cộng, nhưng không lũy đẳng. Hiểu đúng khác biệt này giúp chọn cấu trúc vừa đúng vừa hiệu quả.

Sau bài học, bạn có thể:

1. Kiểm tra một phép gộp có tính kết hợp hay không.
2. Xác định phần tử đơn vị và phép nghịch đảo nếu tồn tại.
3. Phân biệt tính lũy đẳng với tính kết hợp và tính giao hoán.
4. Giải thích vì sao prefix query cần inverse để trừ phần đầu.
5. Chọn giữa prefix aggregate, Fenwick tree, segment tree và sparse table.
6. Giữ đúng thứ tự khi phép gộp không giao hoán.
7. Cài đặt segment tree tổng quát với phép gộp tùy chọn.

## 1. Mô hình một truy vấn đoạn

Cho dãy:

\[
A=[a_0,a_1,\ldots,a_{n-1}]
\]

Ta muốn tính kết quả gộp trên đoạn chỉ số. Bài học dùng đoạn nửa mở \([l,r)\), nghĩa là lấy các phần tử:

\[
a_l,a_{l+1},\ldots,a_{r-1}
\]

Độ dài đoạn là \(r-l\). Đoạn rỗng có \(l=r\).

Gọi phép gộp là \(\otimes\). Kết quả truy vấn:

\[
Q(l,r)=a_l\otimes a_{l+1}\otimes\cdots\otimes a_{r-1}.
\]

Ví dụ với phép cộng:

\[
Q(1,4)=a_1+a_2+a_3.
\]

Với phép min:

\[
Q(1,4)=\min(a_1,a_2,a_3).
\]

Khi dãy dài, tính lại từ đầu cho mỗi truy vấn có thể tốn O(r−l). Ta muốn tiền xử lý hoặc tổ chức dữ liệu để trả lời nhanh hơn. Khả năng tối ưu phụ thuộc vào đại số của \(\otimes\).

### Phép gộp theo thứ tự

Ta luôn hiểu kết quả theo thứ tự trái sang phải của dãy. Nếu phép toán không giao hoán, không được tùy tiện đổi vị trí các phần tử.

Ví dụ phép nối chuỗi:

\[
\operatorname{concat}(\text{ab},\text{CD})=\text{abCD}\ne\text{CDab}.
\]

Tính kết hợp cho phép đặt lại dấu ngoặc, nhưng không cho phép hoán vị các toán hạng.

## 2. Tính kết hợp (associativity)

Phép toán \(\otimes\) có tính kết hợp nếu với mọi giá trị hợp lệ x, y, z:

\[
(x\otimes y)\otimes z=x\otimes(y\otimes z).
\]

Ta có thể chia một đoạn thành các đoạn con, tính kết quả từng đoạn rồi gộp lại mà không thay đổi kết quả cuối.

Ví dụ phép cộng:

\[
(2+5)+7=2+(5+7)=14.
\]

Ví dụ phép nối chuỗi:

\[
\operatorname{concat}(\operatorname{concat}(\text{ab},\text{c}),\text{D})
=\operatorname{concat}(\text{ab},\operatorname{concat}(\text{c},\text{D}))
=\text{abcD}.
\]

### Vì sao tính kết hợp quan trọng?

Segment tree chia dãy thành các đoạn con. Khi truy vấn, nó lấy kết quả của một số nút đại diện rồi gộp lại. Tính kết hợp bảo đảm kết quả không phụ thuộc vào cách cây nhóm các đoạn.

Sparse table cũng tiền xử lý kết quả các khối có độ dài lũy thừa của hai. Việc ghép kết quả các khối cần phép toán kết hợp.

### Những phép toán quen thuộc có tính kết hợp

| Phép toán | Kết hợp? | Ghi chú |
| --- | --- | --- |
| Cộng số nguyên | Có | \((a+b)+c=a+(b+c)\) |
| Nhân số nguyên | Có | \((ab)c=a(bc)\) |
| Min, max | Có | Có thể gộp theo nhóm bất kỳ |
| GCD | Có | \(\gcd(\gcd(a,b),c)=\gcd(a,\gcd(b,c))\) |
| XOR, AND, OR theo bit | Có | Các phép Boolean theo bit có tính kết hợp |
| Nối chuỗi | Có | Nhưng không giao hoán |
| Nhân ma trận | Có | Nhưng nói chung không giao hoán |
| Trừ | Không | \((a-b)-c\) thường khác \(a-(b-c)\) |
| Chia | Không | Cách đặt ngoặc làm thay đổi kết quả |

### Lưu ý về số thực dấu phẩy động

Trong toán học, phép cộng là kết hợp. Nhưng máy tính biểu diễn số thực với độ chính xác hữu hạn; làm tròn sau mỗi phép toán có thể khiến:

\[
(a+b)+c\ne a+(b+c)
\]

trong một số trường hợp thực tế. Segment tree hoặc cách chia nhóm khác có thể cho sai khác nhỏ so với phép cộng tuần tự. Nếu cần kết quả tái lập hoặc độ chính xác nghiêm ngặt, phải chọn kiểu số và quy tắc cộng phù hợp, ví dụ số nguyên có giới hạn rõ, số thập phân chính xác hoặc thuật toán cộng bù.

## 3. Phần tử đơn vị (identity)

Phần tử đơn vị e của phép toán \(\otimes\) là giá trị thỏa:

\[
e\otimes x=x\otimes e=x
\]

với mọi x trong miền giá trị.

Ví dụ:

| Phép gộp | Phần tử đơn vị | Vì sao? |
| --- | --- | --- |
| Cộng | 0 | \(0+x=x+0=x\) |
| Nhân | 1 | \(1x=x1=x\) |
| Min | \(+\infty\) | \(\min(x,+\infty)=x\) |
| Max | \(-\infty\) | \(\max(x,-\infty)=x\) |
| GCD trên số không âm | 0 | \(\gcd(x,0)=x\) |
| Bitwise OR | 0 (mọi bit 0) | \(x\ OR\ 0=x\) |
| Bitwise AND | Mask mọi bit 1 | \(x\ AND\ all\_ones=x\) |
| XOR | 0 | \(x\ XOR\ 0=x\) |
| Nối chuỗi | Chuỗi rỗng (epsilon) | concat(x, epsilon) = concat(epsilon, x) = x |
| Nhân ma trận vuông | Ma trận đơn vị I | AI = IA = A |

### Identity dùng để làm gì?

Identity cho phép xử lý đoạn rỗng và nút không có dữ liệu trong cấu trúc cây. Nó cũng là giá trị khởi tạo accumulator khi gộp kết quả:

~~~text
result = identity
for each value in range:
    result = combine(result, value)
~~~

Nếu đoạn rỗng được phép truy vấn, kết quả tự nhiên là identity.

### Semigroup và monoid

- **Semigroup:** tập giá trị cùng phép toán có tính kết hợp.
- **Monoid:** semigroup có thêm phần tử đơn vị hai phía.

Ví dụ:

- Chuỗi với phép nối và chuỗi rỗng tạo thành monoid.
- Số nguyên với phép cộng và 0 tạo thành monoid.
- Ma trận vuông cùng phép nhân và ma trận đơn vị tạo thành monoid.

Một segment tree tổng quát thường được mô tả bằng monoid: phép gộp kết hợp và có identity. Với truy vấn không bao giờ rỗng, một số cài đặt có thể làm việc trực tiếp với semigroup, nhưng identity giúp API và thuật toán rõ ràng hơn.

### Chọn identity đúng

Với min, dùng 0 làm giá trị trung hòa là sai vì:

\[
\min(7,0)=0\ne7.
\]

Identity phải trung hòa phép toán, không phải giá trị “nhỏ” hay “lớn” theo trực giác. Với miền dữ liệu bị giới hạn, có thể dùng một sentinel đủ lớn/nhỏ; nếu không có giới hạn an toàn, nên biểu diễn identity bằng một giá trị riêng hoặc kiểu tùy chọn.

## 4. Phép nghịch đảo (inverse)

Với phần tử x, một phần tử nghịch đảo \(x^{-1}\) thỏa:

\[
x\otimes x^{-1}=x^{-1}\otimes x=e.
\]

Nghịch đảo cho phép khử một phần đã gộp. Đây là cơ sở để lấy aggregate của đoạn con từ hai prefix aggregate.

Ví dụ phép cộng:

- Identity là 0.
- Nghịch đảo của x là −x.
- \(x+(-x)=0\).

Ví dụ XOR:

- Identity là 0.
- Mỗi giá trị tự là nghịch đảo của nó vì \(x\ XOR\ x=0\).

### Từ prefix aggregate tới range aggregate

Định nghĩa prefix:

\[
P_0=e,\qquad
P_k=a_0\otimes a_1\otimes\cdots\otimes a_{k-1}.
\]

Với phép toán kết hợp:

\[
P_r=P_l\otimes Q(l,r).
\]

Nếu có nghịch đảo, ta khử \(P_l\) ở bên trái:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

Với phép cộng, công thức trở thành:

\[
sum(l,r)=P_r-P_l.
\]

Với XOR:

\[
xor(l,r)=P_l\ XOR\ P_r.
\]

Đây là lý do prefix sums trả lời range sum O(1) sau O(n) tiền xử lý.

### Phép toán không giao hoán: thứ tự nghịch đảo rất quan trọng

Nếu phép toán kết hợp nhưng không giao hoán, vẫn có thể khử prefix bằng nghịch đảo, nhưng phải đặt nghịch đảo đúng phía:

\[
P_r=P_l\otimes Q(l,r)
\]

nên:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

Không được tự đổi thành \(P_r\otimes P_l^{-1}\). Với phép nhân ma trận, thứ tự nhân nói chung không thể đổi.

### Group

Một **group** là monoid mà mỗi phần tử đều có nghịch đảo. Nếu phép toán còn giao hoán, đó là abelian group.

Các ví dụ:

- Số nguyên với phép cộng tạo thành group.
- Vector bit với XOR tạo thành group.
- Số nguyên modulo m với phép cộng modulo m tạo thành group.
- Các số khác 0 với phép nhân tạo thành group trên số thực khác 0.
- Ma trận khả nghịch với phép nhân tạo thành group, nhưng phép nhân không giao hoán nói chung.

Không phải mọi phép toán có identity đều có inverse cho mọi phần tử. Ví dụ, phép nhân modulo m chỉ có nghịch đảo cho các phần tử nguyên tố cùng nhau với m.

## 5. Tính lũy đẳng (idempotence)

Phép toán \(\otimes\) có tính lũy đẳng nếu:

\[
x\otimes x=x
\]

với mọi x trong miền giá trị.

Ví dụ:

- \(\min(x,x)=x\).
- \(\max(x,x)=x\).
- \(\gcd(x,x)=x\) với x không âm.
- \(x\ OR\ x=x\).
- \(x\ AND\ x=x\).
- Hợp hai tập với chính nó vẫn là tập đó.

Không lũy đẳng:

- \(x+x=2x\), không bằng x nói chung.
- \(x\ XOR\ x=0\), không bằng x nói chung.
- \(x\times x=x^2\), không bằng x nói chung.
- Nối chuỗi x với chính nó tạo chuỗi lặp hai lần.

### Tính lũy đẳng khác tính kết hợp

Hai tính chất trả lời hai câu hỏi khác nhau:

- Kết hợp: đổi cách đặt ngoặc có giữ kết quả không?
- Lũy đẳng: gộp cùng một giá trị hai lần có giữ nguyên kết quả không?

Min vừa kết hợp vừa lũy đẳng. Cộng kết hợp nhưng không lũy đẳng. Phép toán lũy đẳng trong một cấu trúc vẫn cần được kiểm tra tính kết hợp riêng trước khi dùng các thuật toán truy vấn đoạn dựa trên việc chia khối.

### Tính lũy đẳng khác tính giao hoán

Giao hoán có nghĩa:

\[
x\otimes y=y\otimes x.
\]

Lũy đẳng có nghĩa:

\[
x\otimes x=x.
\]

Min, max, GCD, AND và OR vừa giao hoán vừa lũy đẳng. Nhưng phép toán lũy đẳng không nhất thiết giao hoán trong mọi đại số; hai tính chất phải được xét độc lập.

## 6. Bốn tính chất qua các ví dụ

| Phép gộp | Kết hợp | Identity | Inverse cho mọi phần tử | Lũy đẳng | Giao hoán |
| --- | --- | --- | --- | --- | --- |
| Cộng số nguyên | Có | 0 | Có, −x | Không | Có |
| XOR | Có | 0 | Có, chính x | Không | Có |
| Min | Có | +∞ | Không | Có | Có |
| Max | Có | −∞ | Không | Có | Có |
| GCD số không âm | Có | 0 | Không | Có | Có |
| OR theo bit | Có | 0 | Không | Có | Có |
| AND theo bit | Có | all-ones | Không | Có | Có |
| Nối chuỗi | Có | Chuỗi rỗng | Không | Không | Không |
| Nhân ma trận | Có | Ma trận I | Chỉ ma trận khả nghịch | Không nói chung | Không nói chung |
| Trừ | Không | Không có identity hai phía | — | Không | Không |

Bảng này giả định miền giá trị và phép toán được định nghĩa như mô tả. Ví dụ GCD dùng số nguyên không âm; identity AND phụ thuộc độ rộng bit hoặc mask đã chọn.

### Hai cặp dễ nhầm

**Sum và min**

- Sum có inverse nên prefix sum lấy range bằng hiệu hai prefix.
- Min không có inverse tổng quát nên không thể “trừ min của prefix”.
- Min lũy đẳng, vì vậy có thể dùng sparse table hai khối chồng lấp cho truy vấn tĩnh O(1).

**Sum và XOR**

- Cả hai đều kết hợp và có identity.
- Cả hai có inverse, nên prefix aggregate hỗ trợ range query O(1).
- XOR không lũy đẳng; không thể dùng mẹo sparse table hai khối chồng lấp như min.

## 7. Prefix aggregate: khi có inverse

Với phép gộp kết hợp và có nghịch đảo, ta có thể tiền xử lý prefix aggregate:

\[
P_0=e,\quad P_{i+1}=P_i\otimes a_i.
\]

Sau đó:

\[
Q(l,r)=P_l^{-1}\otimes P_r.
\]

### Ví dụ: prefix sum

~~~python
def build_prefix_sum(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix, left, right):
    return prefix[right] - prefix[left]


values = [4, 2, 7, 1, 3]
prefix = build_prefix_sum(values)

assert range_sum(prefix, 1, 4) == 10  # 2 + 7 + 1
assert range_sum(prefix, 0, 5) == 17
assert range_sum(prefix, 2, 2) == 0
~~~

### Ví dụ: prefix XOR

~~~python
def build_prefix_xor(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] ^ value)
    return prefix


def range_xor(prefix, left, right):
    return prefix[left] ^ prefix[right]


values = [5, 2, 7, 3]
prefix = build_prefix_xor(values)
assert range_xor(prefix, 1, 4) == (2 ^ 7 ^ 3)
~~~

### Độ phức tạp và giới hạn

| Thao tác | Chi phí |
| --- | --- |
| Xây prefix | O(n) |
| Truy vấn đoạn | O(1) |
| Cập nhật một phần tử | O(n) để sửa các prefix phía sau |
| Bộ nhớ | O(n) |

Prefix aggregate phù hợp khi dãy ít hoặc không cập nhật. Nếu có nhiều point updates, cần cấu trúc động như Fenwick tree hoặc segment tree.

## 8. Fenwick tree và vai trò của inverse

Fenwick tree (Binary Indexed Tree) lưu các tổng đoạn có cấu trúc để hỗ trợ:

- Cập nhật một phần tử.
- Truy vấn prefix aggregate.
- Truy vấn đoạn bằng cách kết hợp hai prefix với phép nghịch đảo.

Trong phiên bản chuẩn cho range sum, phép cộng số nguyên là một abelian group: có tính kết hợp, identity 0, inverse −x và giao hoán. Tính giao hoán giúp cấu trúc Fenwick đơn giản hóa việc gộp các khối theo thứ tự cập nhật.

Với dãy số:

- Point add: O(log n).
- Prefix sum: O(log n).
- Range sum: O(log n) bằng prefix(r) − prefix(l).
- Bộ nhớ: O(n).

Với phép cộng, Fenwick tree hỗ trợ point add trực tiếp. Khi cần gán một phần tử từ old thành new, ta chuyển phép gán thành delta = new − old rồi cộng delta vào vị trí đó. Đây là cách dùng inverse để biểu diễn cập nhật thay đổi như một phép cộng.

### Vì sao min không dùng được theo cách range-sum thông thường?

Min có identity \(+\infty\) và tính lũy đẳng, nhưng không có inverse. Từ:

\[
prefixMin(r)=\min(a_0,\ldots,a_{r-1})
\]

không thể khử prefixMin(l) để lấy min của đoạn [l,r). Nếu prefix trước đã chứa một giá trị rất nhỏ, nó che mất thông tin về các phần tử phía sau.

Có một số biến thể Fenwick hỗ trợ prefix min hoặc các kiểu cập nhật bị giới hạn, chẳng hạn chỉ giảm giá trị. Nhưng đó không phải phiên bản tổng quát hỗ trợ tùy ý tăng/giảm và range min bằng hiệu hai prefix.

### Điều kiện cần nói rõ

Fenwick tree không phải chỉ cần “có tính kết hợp” là tự động hỗ trợ mọi phép toán và mọi loại cập nhật. Cần xét chính xác:

- Cấu trúc cần prefix aggregate hay range aggregate?
- Phép toán có inverse không?
- Phép toán có giao hoán không?
- Cập nhật là cộng thêm delta hay gán giá trị tùy ý?
- Có cần truy vấn min/max sau cập nhật tăng và giảm không?

Với range sum và point assignment, ta tính delta = new − old rồi cập nhật Fenwick bằng delta. Điều này dựa vào cấu trúc đại số của phép cộng.

## 9. Segment tree: chỉ cần tính kết hợp và identity

Segment tree chia dãy thành các đoạn, mỗi nút lưu aggregate của đoạn đó. Khi gộp hai nút con trái và phải:

\[
tree[v]=tree[2v]\otimes tree[2v+1].
\]

Phép toán phải có tính kết hợp để kết quả không phụ thuộc cách cây chia đoạn. Identity được dùng cho nút ngoài phạm vi hoặc accumulator rỗng trong truy vấn.

Khác với prefix aggregate, segment tree **không cần inverse**. Vì vậy nó xử lý được:

- Range min/max.
- Range gcd.
- Range sum/product.
- XOR, AND, OR.
- Nối chuỗi hoặc phép gộp không giao hoán, miễn là kết hợp.
- Nhân ma trận theo đúng thứ tự.

Với monoid:

| Thao tác | Chi phí |
| --- | --- |
| Build | O(n) |
| Range query | O(log n) |
| Point update | O(log n) |
| Bộ nhớ | O(n) |

### Thứ tự khi phép gộp không giao hoán

Segment tree phải giữ thứ tự trái sang phải. Trong truy vấn iterative, thường dùng hai accumulator:

- Phần lấy từ phía trái được nối vào cuối accumulator trái.
- Phần lấy từ phía phải được nối vào đầu accumulator phải.
- Cuối cùng gộp accumulator trái với accumulator phải.

Nếu gộp phần phải theo thứ tự lấy ra mà không prepend, phép nối chuỗi hoặc nhân ma trận có thể cho kết quả sai.

### Ví dụ: segment tree tổng quát

~~~python
class SegmentTree:
    def __init__(self, values, combine, identity):
        self.n = len(values)
        self.combine = combine
        self.identity = identity

        self.size = 1
        while self.size < self.n:
            self.size *= 2

        self.tree = [identity] * (2 * self.size)
        self.tree[self.size:self.size + self.n] = values

        for node in range(self.size - 1, 0, -1):
            self.tree[node] = combine(
                self.tree[2 * node],
                self.tree[2 * node + 1],
            )

    def update(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index nằm ngoài dãy")

        node = self.size + index
        self.tree[node] = value
        node //= 2

        while node:
            self.tree[node] = self.combine(
                self.tree[2 * node],
                self.tree[2 * node + 1],
            )
            node //= 2

    def query(self, left, right):
        if not (0 <= left <= right <= self.n):
            raise IndexError("đoạn truy vấn không hợp lệ")

        left += self.size
        right += self.size
        left_result = self.identity
        right_result = self.identity

        while left < right:
            if left & 1:
                left_result = self.combine(
                    left_result, self.tree[left]
                )
                left += 1

            if right & 1:
                right -= 1
                right_result = self.combine(
                    self.tree[right], right_result
                )

            left //= 2
            right //= 2

        return self.combine(left_result, right_result)


values = [8, 3, 6, 2, 9]
minimum_tree = SegmentTree(values, min, float("inf"))
assert minimum_tree.query(1, 4) == 2
minimum_tree.update(3, 7)
assert minimum_tree.query(1, 4) == 3

text_tree = SegmentTree(
    ["ab", "C", "d"],
    lambda left, right: left + right,
    "",
)
assert text_tree.query(0, 3) == "abCd"
assert text_tree.query(1, 3) == "Cd"
~~~

Trong code, đoạn truy vấn là nửa mở [left, right). Hai accumulator bảo toàn thứ tự ngay cả khi combine không giao hoán. Identity được dùng khi một phía chưa nhận đoạn nào.

## 10. Sparse table: tính lũy đẳng cho phép khối chồng lấp

Sparse table thường dùng cho truy vấn tĩnh: sau khi xây dựng, không có cập nhật phần tử.

Ta tiền xử lý aggregate của các đoạn có độ dài \(2^k\). Với truy vấn [l,r), đặt:

\[
k=\lfloor\log_2(r-l)\rfloor.
\]

Hai khối độ dài \(2^k\) ở hai đầu là:

- Khối trái bắt đầu tại l.
- Khối phải kết thúc tại r.

Chúng có thể chồng lấp. Nếu phép gộp lũy đẳng, phần giao bị tính hai lần nhưng không làm đổi kết quả:

\[
x\otimes x=x.
\]

Có thể thấy điều này bằng cách gọi L là aggregate của phần chỉ nằm trong khối trái, M là aggregate của phần giao và R là aggregate của phần chỉ nằm trong khối phải. Nhờ tính kết hợp, kết quả ghép hai khối là:

\[
(L\otimes M)\otimes(M\otimes R)
=L\otimes(M\otimes M)\otimes R
=L\otimes M\otimes R.
\]

Vì M cũng là một giá trị trong miền phép toán nên tính lũy đẳng cho \(M\otimes M=M\). Không cần tính giao hoán; chỉ cần kết hợp và lũy đẳng, đồng thời giữ đúng thứ tự khối trái rồi khối phải. Nếu phần chỉ nằm bên trái hoặc bên phải rỗng, bỏ phần đó khỏi biểu thức; nếu hai khối trùng nhau, kết quả vẫn đúng nhờ tính lũy đẳng.

Vì thế:

\[
Q(l,r)=st[k][l]\otimes st[k][r-2^k].
\]

Với min, max, gcd, AND hoặc OR, truy vấn trả lời O(1) sau tiền xử lý O(n log n).

### Vì sao sum không dùng được cách này?

Giả sử phần giao chứa giá trị 5. Khi ghép hai khối, tổng sẽ cộng 5 hai lần. Phép cộng không lũy đẳng:

\[
5+5=10\ne5.
\]

Vì vậy sparse table chồng lấp hai khối không cho range sum đúng. Sum có inverse nên prefix sums là lựa chọn phù hợp hơn.

### Độ phức tạp

| Thao tác | Chi phí |
| --- | --- |
| Build | O(n log n) |
| Range query với phép lũy đẳng | O(1) |
| Cập nhật phần tử | Không hỗ trợ hiệu quả; thường phải build lại |
| Bộ nhớ | O(n log n) |

### Ví dụ: sparse table cho range min

~~~python
class SparseTableMin:
    def __init__(self, values):
        if not values:
            raise ValueError("cần ít nhất một phần tử")

        self.n = len(values)
        self.logs = [0] * (self.n + 1)
        for length in range(2, self.n + 1):
            self.logs[length] = self.logs[length // 2] + 1

        self.table = [list(values)]
        level = 1
        while (1 << level) <= self.n:
            half = 1 << (level - 1)
            previous = self.table[level - 1]
            current_length = self.n - (1 << level) + 1
            current = [
                min(previous[i], previous[i + half])
                for i in range(current_length)
            ]
            self.table.append(current)
            level += 1

    def query(self, left, right):
        if not (0 <= left < right <= self.n):
            raise IndexError("cần đoạn không rỗng hợp lệ")

        level = self.logs[right - left]
        block_length = 1 << level
        return min(
            self.table[level][left],
            self.table[level][right - block_length],
        )


values = [8, 3, 6, 2, 9, 4]
table = SparseTableMin(values)
assert table.query(1, 5) == 2
assert table.query(0, 2) == 3
~~~

Hai khối trong query có thể chồng lấp; điều này đúng vì min là lũy đẳng và kết hợp.

## 11. Không có idempotence vẫn có sparse table kiểu khác

Idempotence là điều kiện để dùng **hai khối chồng lấp** trong sparse table thông thường với truy vấn O(1). Nó không phải điều kiện bắt buộc cho mọi cấu trúc sparse table.

**Disjoint sparse table** chia truy vấn thành hai khối không giao nhau, nên chỉ cần phép gộp kết hợp. Nó có thể hỗ trợ sum, nối chuỗi hoặc các phép toán kết hợp không lũy đẳng với:

- Tiền xử lý: O(n log n).
- Truy vấn: O(1).
- Cập nhật: không phù hợp; thường phải xây lại.
- Bộ nhớ: O(n log n).

Các cận truy vấn O(1) ở đây áp dụng cho đoạn không rỗng. Nếu API cần truy vấn đoạn rỗng, phải quy định thêm identity hoặc xử lý riêng trường hợp đó. Đổi lại, cách xây và truy vấn phức tạp hơn sparse table cơ bản. Nếu cần cập nhật, segment tree thường phù hợp hơn.

## 12. Chọn cấu trúc từ tính chất đại số

| Tính chất của phép gộp | Cấu trúc thường phù hợp | Lý do |
| --- | --- | --- |
| Kết hợp + inverse, dãy tĩnh | Prefix aggregate | Khử prefix trái trong O(1) |
| Abelian group + point updates | Fenwick tree | Prefix query và inverse để lấy range |
| Kết hợp + identity, có cập nhật | Segment tree | Chia đoạn và gộp kết quả con |
| Kết hợp + lũy đẳng, tĩnh | Sparse table chồng lấp | Hai khối có thể giao nhau |
| Kết hợp, không lũy đẳng, tĩnh | Disjoint sparse table | Ghép hai khối rời nhau |
| Min/GCD có cập nhật tùy ý | Segment tree | Không cần inverse |
| Nối chuỗi hoặc nhân ma trận theo thứ tự | Segment tree hoặc disjoint sparse table | Giữ thứ tự, không đòi giao hoán |

### Cây quyết định nhanh

~~~text
Phép gộp có tính kết hợp?
    |
    +-- Không --> Không dùng các cấu trúc range aggregate dựa trên
    |            việc chia nhóm như segment tree/sparse table chuẩn.
    |
    +-- Có
         |
         +-- Có inverse?
         |    |
         |    +-- Dãy tĩnh --> Prefix aggregate
         |    |
         |    +-- Cập nhật điểm, phép toán giao hoán --> Fenwick
         |    |
         |    +-- Cập nhật phức tạp/thứ tự quan trọng --> Segment tree
         |
         +-- Không có inverse
              |
              +-- Có cập nhật --> Segment tree
              |
              +-- Tĩnh và lũy đẳng --> Sparse table
              |
              +-- Tĩnh, chỉ kết hợp --> Disjoint sparse table
~~~

Đây là hướng dẫn lựa chọn phổ biến, không phải danh sách duy nhất. Kích thước dữ liệu, kiểu cập nhật và giới hạn bộ nhớ vẫn có thể làm thay đổi lựa chọn.

## 13. Tính giao hoán, thứ tự và cập nhật

Một phép toán giao hoán thỏa:

\[
x\otimes y=y\otimes x.
\]

Giao hoán không bắt buộc để xây segment tree. Điều cần thiết là kết hợp và identity; thứ tự trái-phải phải được bảo toàn.

Ví dụ phép nối chuỗi kết hợp nhưng không giao hoán. Segment tree ở phần trước vẫn truy vấn đúng vì:

- Accumulator trái nối thêm khối mới vào bên phải.
- Accumulator phải nhận khối mới ở bên trái.
- Kết quả cuối là left_result nối right_result.

### Phép gộp và phép cập nhật là hai vai trò khác nhau

Trong segment tree có lazy propagation, một cập nhật đoạn phải biến đổi aggregate của nút theo cách tương thích với việc gộp các nút con. Ví dụ cộng x vào mọi phần tử của đoạn làm tổng thay đổi theo \(sum' = sum + x\cdot length\). Muốn hỗ trợ lazy update tổng quát, cần thêm quy luật tác động của update lên aggregate và cách kết hợp các update.

Chỉ biết phép gộp có tính kết hợp chưa đủ để suy ra mọi kiểu lazy update đều hợp lệ.

### Ví dụ: range assignment và sum

Nếu gán mọi phần tử trong đoạn thành c, tổng mới của đoạn là:

\[
sum'=c\cdot length.
\]

Nút phải lưu thêm độ dài đoạn để áp dụng cập nhật. Đây là thông tin ngoài identity và associativity của phép sum.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm tính kết hợp với giao hoán | Tự ý đổi thứ tự phần tử | Associativity chỉ cho đổi ngoặc; không cho hoán vị |
| Nghĩ mọi phép kết hợp đều có inverse | Dùng hiệu prefix cho min/gcd sai | Kiểm tra inverse tồn tại cho mọi phần tử |
| Chọn identity không đúng | Truy vấn rỗng hoặc accumulator cho kết quả sai | Kiểm tra \(e\otimes x=x\otimes e=x\) |
| Nhầm lũy đẳng với kết hợp | Dùng sparse table chồng lấp cho sum | Kiểm tra riêng \(x\otimes x=x\) |
| Dùng min prefix để lấy range min bằng phép trừ | Không thể khử prefix nhỏ nhất | Dùng sparse table hoặc segment tree |
| Dùng hai khối chồng lấp cho XOR | Phần giao bị XOR hai lần và triệt tiêu | Dùng prefix XOR hoặc disjoint sparse table |
| Gộp accumulator phải sai thứ tự | Sai kết quả với nối chuỗi/ma trận | Prepend khối lấy từ phía phải |
| Dùng Fenwick cho mọi monoid | Không hỗ trợ tổng quát nếu thiếu inverse | Xét nhóm phép toán và loại update |
| Coi cộng số thực luôn kết hợp chính xác | Kết quả phụ thuộc cách nhóm | Xem xét sai số làm tròn và kiểu số |
| Cho rằng associativity đủ cho lazy propagation | Update có thể không phân phối lên aggregate | Xác định action của update lên aggregate và độ dài đoạn |
| Cập nhật prefix array như cập nhật cây | Sửa một điểm phải cập nhật nhiều prefix | Dùng Fenwick hoặc segment tree khi có nhiều update |
| Dùng sparse table khi dữ liệu thường xuyên thay đổi | Phải xây lại bảng sau update | Dùng cấu trúc động |

## 15. Bài tập tự kiểm tra

### Bài 1 — Kiểm tra tính kết hợp

Phép trừ có tính kết hợp không? Hãy dùng a=10, b=3, c=2 để kiểm tra.

**Đáp án:** Không. \((10-3)-2=5\), còn \(10-(3-2)=9\).

### Bài 2 — Identity của min

Phần tử đơn vị của min trên số thực mở rộng là gì?

**Đáp án:** \(+\infty\), vì min(x,+∞)=min(+∞,x)=x.

### Bài 3 — Inverse của XOR

Inverse của x dưới phép XOR là gì?

**Đáp án:** Chính x, vì x XOR x = 0 và identity của XOR là 0.

### Bài 4 — Min có inverse không?

Min có tính kết hợp, identity và idempotence. Có thể tìm một inverse tổng quát để khử prefix min không?

**Đáp án:** Không. Min không có inverse tổng quát; một prefix min nhỏ có thể che mất mọi giá trị phía sau.

### Bài 5 — Phân loại phép cộng

Phép cộng số nguyên có bốn tính chất nào trong bài?

**Đáp án:** Có associativity, identity 0 và inverse −x; không có idempotence.

### Bài 6 — Prefix sum

Cho prefix [0, 4, 6, 13, 14]. Tổng đoạn [1,4) là bao nhiêu?

**Đáp án:** prefix[4] − prefix[1] = 14 − 4 = 10.

### Bài 7 — Prefix XOR

Với prefix XOR P, biểu thức lấy XOR đoạn [l,r) là gì?

**Đáp án:** P[l] XOR P[r], vì mỗi giá trị prefix trái xuất hiện hai lần và tự triệt tiêu.

### Bài 8 — Sparse table

Vì sao sparse table min có thể dùng hai khối chồng lấp?

**Đáp án:** Min kết hợp và lũy đẳng. Phần giao bị tính hai lần nhưng min(x,x)=x nên kết quả không đổi.

### Bài 9 — Sparse table cho sum

Vì sao không dùng hai khối chồng lấp để truy vấn sum?

**Đáp án:** Phần giao bị cộng hai lần; phép cộng không lũy đẳng.

### Bài 10 — Segment tree nối chuỗi

Phép nối chuỗi không giao hoán. Segment tree có thể truy vấn đúng không?

**Đáp án:** Có. Phép nối kết hợp và có identity là chuỗi rỗng; cài đặt phải giữ đúng thứ tự trái sang phải.

### Bài 11 — Chọn Fenwick hay segment tree

Dãy có point updates và range min tùy ý. Nên chọn Fenwick sum chuẩn hay segment tree?

**Đáp án:** Segment tree. Min không có inverse để lấy range từ hai prefix; Fenwick min thường chỉ hỗ trợ một số kiểu cập nhật bị giới hạn.

### Bài 12 — Phân biệt các cấu trúc

Phép gộp là kết hợp nhưng không có inverse và không lũy đẳng; dãy tĩnh, cần truy vấn O(1). Cấu trúc nào có thể phù hợp?

**Đáp án:** Disjoint sparse table. Nó dùng hai khối rời nhau nên chỉ cần associativity, không cần inverse hay idempotence.

---

**Ghi nhớ:** Associativity cho phép chia đoạn và đổi cách đặt ngoặc; identity xử lý đoạn rỗng; inverse cho phép khử prefix; idempotence cho phép một số cấu trúc gộp các khối chồng lấp. Prefix aggregate phù hợp với phép toán có inverse, Fenwick chuẩn thường dùng abelian group cho point updates và range query, segment tree cần monoid và hỗ trợ cả min/gcd hoặc phép gộp không giao hoán, còn sparse table chồng lấp cần associativity cùng idempotence. Luôn kiểm tra đúng tính chất của phép gộp và giữ thứ tự khi phép toán không giao hoán.
