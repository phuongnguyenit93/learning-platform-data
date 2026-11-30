# Hợp thành nhãn cập nhật và bảo toàn bất biến tổng hợp

Lazy propagation cho phép cây phân đoạn xử lý cập nhật trên cả một đoạn mà không phải đi xuống từng lá. Thay vì cập nhật ngay mọi phần tử, ta áp dụng phép biến đổi lên giá trị tổng hợp ở nút đại diện cho đoạn đó và lưu một **nhãn cập nhật đang chờ** (lazy tag) để truyền xuống các nút con khi cần.

Khi một đoạn nhận nhiều cập nhật liên tiếp, các nhãn phải được **hợp thành theo đúng thứ tự thời gian**. Đây là phần dễ sai nhất: phép cộng rồi gán không tương đương với gán rồi cộng. Nếu hợp thành sai thứ tự, giá trị tổng hợp tại nút có thể trông hợp lệ trong một số truy vấn toàn đoạn nhưng sai khi truy vấn một đoạn con sau khi đẩy nhãn xuống.

Bài thuộc chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này trình bày cách mô hình hóa nhãn như phép biến đổi trên aggregate, quy tắc hợp thành, các bất biến khi apply/push/pull, ví dụ range add/range assign, và cài đặt cây phân đoạn lazy cho tổng đoạn.

## 1. Cây phân đoạn và aggregate của một đoạn

Cho mảng A có n phần tử. Cây phân đoạn chia mảng thành các đoạn liên tiếp. Mỗi nút biểu diễn một đoạn [l,r) và lưu một giá trị tổng hợp của các phần tử trong đoạn đó.

Ví dụ với mảng:

~~~text
A = [2, 1, 4, 3]

                 [0,4) sum=10
                 /           \
          [0,2) sum=3      [2,4) sum=7
           /     \          /     \
       [0,1)2  [1,2)1   [2,3)4  [3,4)3
~~~

Ở đây aggregate là tổng. Nếu cần truy vấn min hoặc max, mỗi nút có thể lưu giá trị nhỏ nhất hoặc lớn nhất. Nếu cần nhiều loại truy vấn, nút có thể lưu một tuple như (sum, min, max, length).

Phép gộp aggregate của hai đoạn con là:

\[
sum(parent)=sum(left)+sum(right).
\]

Ta gọi phép gộp này là combine. Với tổng, phần tử đơn vị là 0; với min, phần tử đơn vị thường là +∞; với max là -∞.

### 1.1. Vì sao cần lazy propagation?

Nếu cập nhật cộng d vào từng phần tử của đoạn [l,r), cách cập nhật trực tiếp có thể mất O(n) trong trường hợp xấu nhất. Cây phân đoạn thường chỉ cần O(log n) nút biên và các nút phủ trọn đoạn.

Với một nút biểu diễn đoạn có length = r-l và tổng s, cập nhật cộng d cho mọi phần tử biến tổng thành:

\[
s'=s+d\cdot length.
\]

Không cần đi xuống từng lá để tính lại từng phần tử. Ta cập nhật aggregate tại nút và ghi nhãn “cộng d” để các nút con nhận cập nhật đó sau.

## 2. Nhãn cập nhật là một phép biến đổi

Một lazy tag không chỉ là con số cần cộng; nó biểu diễn **một phép biến đổi sẽ được áp dụng lên từng phần tử trong đoạn**.

Gọi f là phép biến đổi trên giá trị phần tử. Với một đoạn X, ký hiệu aggregate của đoạn là S(X). Ta cần một hàm map để cập nhật aggregate mà không duyệt mọi phần tử:

\[
map(f,S(X),length(X))=S(f(X)).
\]

Ví dụ với tổng và phép cộng d:

\[
map(add(d),sum,length)=sum+d\cdot length.
\]

Với phép gán mọi phần tử thành c:

\[
map(assign(c),sum,length)=c\cdot length.
\]

Nếu chỉ lưu sum, length của đoạn là thông tin cần thiết để cập nhật chính xác.

### 2.1. Hai điều kiện để lazy propagation hợp lệ

Một aggregate và một họ nhãn có thể dùng lazy propagation hiệu quả khi:

1. Có thể cập nhật aggregate của cả đoạn bằng một công thức đủ nhanh, thường O(1).
2. Có thể hợp thành hai nhãn thành một nhãn tương đương, không cần lưu lại toàn bộ lịch sử cập nhật.

Nếu một phép cập nhật không thể được biểu diễn chính xác trên aggregate đang lưu, ta phải bổ sung metadata hoặc chọn cấu trúc khác. Không thể chỉ lưu sum rồi kỳ vọng xử lý mọi phép biến đổi tùy ý.

### 2.2. Tính tương thích với phép combine

Nếu một đoạn gồm hai đoạn con L và R, aggregate của cha là combine(SL, SR). Phép biến đổi phải tương thích với combine:

\[
map(f,combine(S_L,S_R))
=
combine(map(f,S_L),map(f,S_R)).
\]

Với tổng, combine là cộng và map của phép cộng d dùng cả length:

\[
(s_L+s_R)+d(len_L+len_R)
=
(s_L+d\,len_L)+(s_R+d\,len_R).
\]

Hai vế bằng nhau. Vì vậy có thể cập nhật aggregate cha trước rồi đẩy nhãn xuống con sau mà vẫn giữ bất biến.

## 3. Bất biến lazy của một nút

Một nút lazy segment tree cần giữ hai lớp thông tin:

- **Aggregate:** kết quả đúng cho toàn bộ đoạn của nút sau tất cả cập nhật đã áp dụng lên đoạn đó.
- **Lazy tag:** phép biến đổi còn đang chờ truyền xuống các nút con.

Nhãn đang chờ đã được áp dụng lên aggregate của nút. Nó chỉ chưa được áp dụng lên aggregate của các con.

Đây là bất biến quan trọng:

> Aggregate tại nút luôn phản ánh trạng thái mới nhất của toàn đoạn; lazy tag ghi lại phần cập nhật mà các cây con chưa nhận.

Ví dụ nút [0,4) đang có sum=30 sau khi cộng 5 lên cả bốn phần tử. Hai con có thể vẫn lưu tổng cũ, chẳng hạn 7 và 3, nhưng nút cha lưu 30 và lazy tag là add(5). Khi push, mỗi con được cộng thêm 5 trên từng phần tử thuộc đoạn của nó; tổng hai con sau push sẽ bằng 30.

### 3.1. Apply

Apply một tag f lên nút:

1. Biến đổi aggregate của nút bằng map(f, aggregate, length).
2. Hợp thành f vào lazy tag đang có của nút.
3. Không đi xuống các con.

Nếu nút có tag cũ g và vừa nhận cập nhật mới f, tag mới phải biểu diễn “làm g trước, rồi làm f”:

\[
tag_{new}=f\circ g.
\]

Đọc từ phải sang trái: g được thực hiện trước; f được thực hiện sau.

### 3.2. Push

Push truyền tag đang chờ từ nút cha xuống hai con:

1. Apply tag của cha lên aggregate và lazy tag của con trái.
2. Apply tag của cha lên aggregate và lazy tag của con phải.
3. Xóa tag đang chờ ở cha về identity.

Sau push, aggregate cha vẫn đúng. Vì tag đã được truyền xuống, combine của hai aggregate con giờ cũng bằng aggregate cha.

### 3.3. Pull

Sau khi cập nhật một phần đoạn con, pull tính lại aggregate cha từ hai con:

\[
aggregate(parent)=combine(aggregate(left),aggregate(right)).
\]

Pull chỉ an toàn sau khi tag của cha đã được push xuống trước đó. Nếu cha vẫn giữ một tag chưa truyền mà ta ghi đè aggregate bằng combine của hai con cũ, ta sẽ làm mất cập nhật đang chờ.

## 4. Hợp thành nhãn phải giữ thứ tự thời gian

Giả sử một phần tử ban đầu là x. Ta thực hiện:

1. Cộng 5.
2. Gán kết quả thành 3.

Kết quả cuối là 3, bất kể x ban đầu là gì.

Nếu đảo thứ tự:

1. Gán thành 3.
2. Cộng 5.

Kết quả cuối là 8.

Vậy:

\[
assign(3)\circ add(5)\ne add(5)\circ assign(3).
\]

Các phép cập nhật không giao hoán. Một lazy tag tổng hợp phải giữ đúng thứ tự.

### 4.1. Quy ước hàm compose

Trong bài, định nghĩa:

\[
compose(new,old)=new\circ old.
\]

Nghĩa là old được áp dụng trước, new được áp dụng sau.

Nếu nút đã có tag old và nhận thêm cập nhật new, ta lưu compose(new, old). Đây là quy ước dùng xuyên suốt các ví dụ và code.

Có thư viện hoặc codebase đặt tên tham số theo chiều ngược lại. Khi đọc implementation, hãy xác minh bằng một ví dụ không giao hoán như assign và add; không suy ra thứ tự chỉ từ tên hàm.

## 5. Ví dụ tag cộng và gán

Với cập nhật range add(d) và range assign(c), có thể biểu diễn tag bằng một trong hai dạng:

- add(d): cộng d.
- assign(c): thay mọi giá trị bằng c.

Bảng hợp thành, với cập nhật mới ở hàng và tag cũ ở cột:

| Tag cũ | Tag mới | Tag sau hợp thành |
| --- | --- | --- |
| add(a) | add(b) | add(a+b) |
| assign(c) | add(b) | assign(c+b) |
| add(a) | assign(c) | assign(c) |
| assign(c1) | assign(c2) | assign(c2) |

Ví dụ:

- Cũ add(5), mới assign(3): tag cuối là assign(3).
- Cũ assign(3), mới add(5): tag cuối là assign(8).
- Cũ add(5), mới add(2): tag cuối là add(7).

Nếu code chỉ lưu một trường add và một trường assign, cần định nghĩa rõ trạng thái “không có assignment” và cách xóa add cũ khi có assignment mới.

## 6. Biểu diễn tổng quát bằng phép affine

Một cách thống nhất là biểu diễn tag bằng hai hệ số (a,b), tương ứng phép biến đổi:

\[
f(x)=a x+b.
\]

Các thao tác phổ biến:

| Cập nhật | a | b |
| --- | ---: | ---: |
| Không đổi | 1 | 0 |
| Cộng d | 1 | d |
| Nhân m | m | 0 |
| Gán c | 0 | c |
| Nhân m rồi cộng d | m | d |

Cách biểu diễn này hỗ trợ add, multiply, assign và các tổ hợp của chúng, miễn là miền giá trị và phép toán được định nghĩa phù hợp.

### 6.1. Công thức hợp thành affine

Giả sử tag cũ:

\[
g(x)=a_1x+b_1
\]

và tag mới:

\[
f(x)=a_2x+b_2.
\]

Ta áp dụng g trước, rồi f:

\[
f(g(x))=a_2(a_1x+b_1)+b_2.
\]

Rút gọn:

\[
f(g(x))=(a_2a_1)x+(a_2b_1+b_2).
\]

Vì vậy:

\[
\boxed{compose((a_2,b_2),(a_1,b_1))
=(a_2a_1,\ a_2b_1+b_2)}.
\]

Trong code, nếu tag hiện tại là (lazy_a, lazy_b) và cập nhật mới là (a,b), ta gán:

~~~python
lazy_a = a * lazy_a
lazy_b = a * lazy_b + b
~~~

Không được dùng lazy_b = lazy_b + b trong trường hợp tổng quát, vì phép nhân mới phải tác động lên cả phần b cũ.

### 6.2. Kiểm tra bằng ví dụ không giao hoán

Cũ add(5) = (1,5), mới assign(3) = (0,3):

\[
(0,3)\circ(1,5)=(0,3).
\]

Kết quả là assign(3), đúng.

Cũ assign(3) = (0,3), mới add(5) = (1,5):

\[
(1,5)\circ(0,3)=(0,8).
\]

Kết quả là assign(8), đúng.

Đây là phép thử ngắn nhưng rất hiệu quả để phát hiện lỗi đảo thứ tự compose.

## 7. Map tag lên aggregate tổng

Nếu một nút đại diện cho đoạn có length = L và tổng sum, với tag affine:

\[
x'=ax+b,
\]

thì:

\[
sum'=\sum_{i=1}^{L}(ax_i+b)
=a\sum_{i=1}^{L}x_i+bL.
\]

Do đó:

\[
\boxed{map((a,b),sum,L)=a\cdot sum+b\cdot L}.
\]

Các trường hợp đặc biệt:

- Range add(d): sum' = sum + dL.
- Range assign(c): sum' = cL.
- Range multiply(m): sum' = m·sum.
- Identity: sum' = sum.

Chiều dài đoạn là bắt buộc. Nếu quên nhân b với L, phép gán sẽ chỉ đặt tổng bằng c thay vì c nhân số phần tử.

### 7.1. Aggregate gồm sum và length

Có thể lưu cặp (sum,length). Khi combine:

\[
(s_1,l_1)\oplus(s_2,l_2)=(s_1+s_2,l_1+l_2).
\]

Khi map affine:

\[
map((a,b),(s,l))=(as+bl,l).
\]

Cách này làm rõ rằng length là một phần của summary cần thiết để map chính xác.

## 8. Map tag lên min và max

Nếu aggregate lưu min và max của đoạn, với affine tag x' = ax+b:

- Nếu a >= 0, thứ tự không đảo:
  - min' = a·min+b.
  - max' = a·max+b.
- Nếu a < 0, thứ tự đảo:
  - min' = a·max+b.
  - max' = a·min+b.

Ví dụ đoạn có min=2, max=9. Áp dụng x'=-2x+1:

- Giá trị cũ nhỏ nhất 2 biến thành -3.
- Giá trị cũ lớn nhất 9 biến thành -17.
- Min mới là -17; max mới là -3.

Nếu chỉ lưu min mà cho phép nhân với hệ số âm, ta không đủ thông tin để tính min mới; cần lưu cả min và max.

### 8.1. Range add với min/max

Với range add(d), a=1 nên:

\[
min'=min+d,\qquad max'=max+d.
\]

Không cần length. Với range assign(c), min'=max'=c.

Đây là lý do cùng một tag có thể map lên các loại aggregate khác nhau, nhưng mỗi loại cần đủ metadata.

## 9. Bất biến khi cập nhật một đoạn

Giả sử nút u biểu diễn đoạn I và đang có lazy tag t.

- Aggregate[u] phải bằng aggregate thật của mọi phần tử trong I sau tất cả cập nhật đã áp dụng lên I.
- Tag t phải biểu diễn chính xác phép biến đổi còn chưa truyền xuống các con.
- Nếu áp dụng t lên aggregate của mỗi con, rồi combine, kết quả phải bằng aggregate[u].
- Nếu u là lá, không có con để push; tag có thể được giữ lại hoặc bỏ đi tùy implementation vì giá trị lá đã được cập nhật trực tiếp.

Khi thực hiện một cập nhật mới f phủ trọn I:

1. Map f lên aggregate[u].
2. Thay lazy[u] bằng compose(f, lazy[u]).
3. Không cần chạm vào con.

Khi cập nhật chỉ phủ một phần I:

1. Push lazy[u] xuống con.
2. Đệ quy vào những con giao với đoạn cập nhật.
3. Pull aggregate[u] từ hai con.

### 9.1. Bất biến sau push

Trước push, cha đã phản ánh tag nhưng con chưa phản ánh tag đó. Sau push:

- Cả hai con đã nhận tag.
- Lazy tag của cha trở về identity.
- Aggregate cha không cần thay đổi.
- Combine của hai con bằng aggregate cha.

Nếu code xóa tag cha trước khi apply thành công lên cả hai con, lỗi giữa chừng có thể làm mất cập nhật. Trong implementation không có exception giữa các phép gán đơn giản, thứ tự này ít rủi ro; với hệ thống có transaction hoặc phép map có thể lỗi, cần bảo đảm cập nhật nguyên tử.

## 10. Cài đặt Python: Lazy Segment Tree cho tổng với affine tags

Cài đặt sau hỗ trợ:

- Cộng d trên đoạn.
- Gán c trên đoạn.
- Nhân m trên đoạn.
- Cập nhật affine x := ax+b.
- Truy vấn tổng đoạn.

Quy ước đoạn nửa mở [l,r): bao gồm l, không bao gồm r. Vì vậy length = r-l.

~~~python
class RangeAffineSumTree:
    def __init__(self, values):
        self.n = len(values)
        capacity = max(1, 4 * self.n)

        self.tree = [0] * capacity
        # Lazy tag tại node: x -> lazy_a*x + lazy_b.
        self.lazy_a = [1] * capacity
        self.lazy_b = [0] * capacity

        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return

        middle = (left + right) // 2
        self._build(node * 2, left, middle, values)
        self._build(node * 2 + 1, middle, right, values)
        self._pull(node)

    def _pull(self, node):
        self.tree[node] = (
            self.tree[node * 2] + self.tree[node * 2 + 1]
        )

    def _apply(self, node, left, right, a, b):
        length = right - left

        # Map phép affine lên aggregate sum.
        self.tree[node] = a * self.tree[node] + b * length

        # Tag mới được thực hiện sau tag cũ:
        # (a,b) o (old_a,old_b).
        self.lazy_a[node] = a * self.lazy_a[node]
        self.lazy_b[node] = a * self.lazy_b[node] + b

    def _push(self, node, left, right):
        a = self.lazy_a[node]
        b = self.lazy_b[node]

        if (a, b) == (1, 0) or right - left == 1:
            return

        middle = (left + right) // 2

        self._apply(node * 2, left, middle, a, b)
        self._apply(node * 2 + 1, middle, right, a, b)

        # Các con đã nhận tag; cha không còn tag chờ.
        self.lazy_a[node] = 1
        self.lazy_b[node] = 0

    def _update(self, ql, qr, a, b, node, left, right):
        # Đoạn node nằm hoàn toàn trong đoạn cập nhật.
        if ql <= left and right <= qr:
            self._apply(node, left, right, a, b)
            return

        self._push(node, left, right)
        middle = (left + right) // 2

        if ql < middle:
            self._update(
                ql, qr, a, b, node * 2, left, middle
            )

        if qr > middle:
            self._update(
                ql, qr, a, b, node * 2 + 1, middle, right
            )

        self._pull(node)

    def range_affine(self, left, right, a, b):
        self._check_range(left, right)

        if left == right:
            return

        self._update(left, right, a, b, 1, 0, self.n)

    def range_add(self, left, right, delta):
        self.range_affine(left, right, 1, delta)

    def range_assign(self, left, right, value):
        self.range_affine(left, right, 0, value)

    def range_multiply(self, left, right, factor):
        self.range_affine(left, right, factor, 0)

    def _query(self, ql, qr, node, left, right):
        if ql <= left and right <= qr:
            return self.tree[node]

        self._push(node, left, right)
        middle = (left + right) // 2
        result = 0

        if ql < middle:
            result += self._query(
                ql, qr, node * 2, left, middle
            )

        if qr > middle:
            result += self._query(
                ql, qr, node * 2 + 1, middle, right
            )

        return result

    def range_sum(self, left, right):
        self._check_range(left, right)

        if left == right:
            return 0

        return self._query(left, right, 1, 0, self.n)

    def _check_range(self, left, right):
        if not (
            isinstance(left, int)
            and not isinstance(left, bool)
            and isinstance(right, int)
            and not isinstance(right, bool)
        ):
            raise TypeError("chỉ số đoạn phải là số nguyên")

        if not 0 <= left <= right <= self.n:
            raise IndexError("đoạn nằm ngoài mảng")
~~~

### 10.1. Điểm quan trọng trong hàm apply

Hai dòng hợp thành tag:

~~~python
self.lazy_a[node] = a * self.lazy_a[node]
self.lazy_b[node] = a * self.lazy_b[node] + b
~~~

tương ứng:

\[
new\circ old.
\]

Nếu đổi thành lazy_b += b, trường hợp một tag nhân hoặc gán xuất hiện sau tag cũ sẽ sai.

### 10.2. Vì sao push không cần pull ngay?

Trước push, aggregate cha đã là giá trị đúng sau tag đang chờ. Khi apply cùng tag lên hai con, tổng hai con sau cập nhật bằng aggregate cha cũ. Vì vậy push chỉ chuyển vị trí lưu thông tin; nó không thay đổi nội dung logic của đoạn cha.

Sau một cập nhật một phần, ta mới pull để kết hợp các con đã được sửa theo yêu cầu mới.

## 11. Ví dụ cập nhật có thứ tự khác nhau

~~~python
tree = RangeAffineSumTree([1, 2, 3, 4, 5])

# [1,4): cộng 10
tree.range_add(1, 4, 10)
assert tree.range_sum(0, 5) == 45

# [2,5): gán thành 7
tree.range_assign(2, 5, 7)
assert tree.range_sum(0, 5) == 34

# [3,4): cộng thêm 3
tree.range_add(3, 4, 3)

assert tree.range_sum(0, 5) == 37
assert tree.range_sum(1, 4) == 29
~~~

Mảng logic sau từng bước:

~~~text
Ban đầu:          [1, 2,  3,  4, 5]
Sau add [1,4):    [1,12, 13, 14, 5]
Sau assign [2,5): [1,12,  7,  7, 7]
Sau add [3,4):    [1,12,  7, 10, 7]
~~~

### 11.1. Hai thứ tự cho kết quả khác nhau

~~~python
first = RangeAffineSumTree([1, 2])
first.range_add(0, 2, 5)
first.range_assign(0, 2, 3)
assert first.range_sum(0, 2) == 6

second = RangeAffineSumTree([1, 2])
second.range_assign(0, 2, 3)
second.range_add(0, 2, 5)
assert second.range_sum(0, 2) == 16
~~~

Trong trường hợp đầu, tag cuối là assign(3), nên hai phần tử đều bằng 3. Trong trường hợp sau, tag cuối tương đương assign(8), nên hai phần tử đều bằng 8.

## 12. Bảo toàn aggregate khi có nhiều loại thống kê

Một nút có thể lưu nhiều trường để hỗ trợ nhiều truy vấn. Ví dụ:

\[
Summary=(sum,min,max,length).
\]

Khi combine hai con:

- sum = sumL + sumR.
- min = min(minL,minR).
- max = max(maxL,maxR).
- length = lengthL + lengthR.

Với affine tag x' = ax+b:

- sum' = a·sum+b·length.
- Nếu a >= 0: min'=a·min+b và max'=a·max+b.
- Nếu a < 0: min'=a·max+b và max'=a·min+b.
- length không đổi.

Như vậy một tag affine có thể map lên toàn bộ summary trong O(1).

### 12.1. Không phải aggregate nào cũng đủ thông tin

Nếu chỉ lưu sum, không thể trả lời min sau một cập nhật tùy ý. Nếu chỉ lưu min, không thể tính sum. Metadata phải đủ cho toàn bộ truy vấn và phép biến đổi mà cấu trúc hỗ trợ.

Ví dụ:
- Range add + range sum: chỉ cần sum và length.
- Range add + range min/max: cần min và/hoặc max.
- Range affine có hệ số âm + min/max: cần cả min và max để đổi vai trò khi đảo thứ tự.
- Range assign + range sum: cần length để tính c·length.

## 13. Khi phép cập nhật không thể map lên aggregate

Không phải phép cập nhật nào cũng có thể xử lý bằng lazy tag đơn giản.

Ví dụ muốn range chmin(c): thay mỗi phần tử x bằng min(x,c), đồng thời truy vấn sum. Nếu chỉ lưu sum và length, ta không thể biết tổng mới vì cần biết có bao nhiêu phần tử lớn hơn c và giá trị của chúng.

Segment Tree Beats giải quyết một số bài toán như vậy bằng cách lưu thêm max, second maximum và số lần xuất hiện max, rồi chỉ áp dụng cập nhật khi điều kiện an toàn thỏa mãn. Đây là kỹ thuật chuyên biệt, không phải mọi phép cập nhật đều có thể được đưa vào lazy affine tag.

Trước khi thiết kế tag, hãy kiểm tra xem aggregate hiện có có đủ để tính aggregate sau cập nhật mà không duyệt mọi phần tử hay không.

## 14. Độ phức tạp

Với cây phân đoạn có n phần tử:

| Thao tác | Độ phức tạp |
| --- | --- |
| Build cây | O(n) |
| Range update với lazy tag hợp lệ | O(log n) cho cập nhật đoạn chuẩn |
| Range query | O(log n) cho truy vấn đoạn chuẩn |
| Apply một tag tại một nút | O(1) nếu map và compose là O(1) |
| Push một nút | O(1) |
| Pull một nút | O(1) nếu combine là O(1) |
| Bộ nhớ | O(n) |

Một cập nhật đoạn phân rã thành O(log n) nút phủ chuẩn; mỗi nút được apply O(1). Push/pull diễn ra trên các đường đi biên có O(log n) nút. Vì vậy range update và range query có O(log n) trong mô hình chuẩn.

Nếu map hoặc compose tốn C, chi phí mỗi thao tác cần nhân thêm chi phí đó. Nếu summary là một vector có k trường cố định, C thường O(k).

## 15. Các lỗi thường gặp

1. **Hợp thành sai thứ tự.** Tag mới phải được áp dụng sau tag cũ: new ∘ old.
2. **Cho rằng add và assign giao hoán.** Add rồi assign khác assign rồi add.
3. **Cộng b vào lazy_b mà quên nhân phần tag cũ.** Công thức affine cần lazy_b = a·old_b+b.
4. **Quên nhân delta với length khi cập nhật sum.** Range add d làm sum tăng d·length.
5. **Gán sum bằng c khi assign(c).** Tổng đúng phải là c·length.
6. **Pull khi cha vẫn còn lazy tag chưa push.** Có thể ghi đè aggregate đã được cập nhật.
7. **Push xuống con nhưng không compose với lazy tag cũ của con.** Cập nhật trước đó ở con sẽ bị mất.
8. **Xóa tag cha trước khi truyền cho cả hai con.** Có thể làm mất cập nhật nếu thao tác truyền thất bại giữa chừng.
9. **Query đi xuống mà không push.** Con có thể chưa phản ánh trạng thái mới nhất.
10. **Dùng min để cập nhật affine với a âm mà không lưu max.** Phép nhân âm đảo thứ tự.
11. **Dùng sum để xử lý range chmin.** Aggregate không đủ thông tin để tính tổng mới.
12. **Nhầm đoạn đóng [l,r] với đoạn nửa mở [l,r).** Công thức length và điều kiện giao đoạn sẽ sai lệch một đơn vị.
13. **Không xử lý đoạn rỗng.** [l,l) không chứa phần tử và sum phải là 0.
14. **Không phân biệt tag identity với assignment bằng 0.** assign(0) là cập nhật thật; identity là không thay đổi.
15. **Cho rằng tag phải được push ngay sau mỗi update.** Lazy propagation trì hoãn có chủ đích; chỉ push khi cần đi xuống.

## 16. Kiểm thử bất biến và mô hình tham chiếu

Một cách kiểm thử đáng tin cậy là giữ một list Python làm mô hình tham chiếu. Sau mỗi cập nhật đoạn, áp dụng cùng thao tác trực tiếp lên list; sau đó so sánh các truy vấn tổng ngẫu nhiên.

~~~python
def apply_affine_naive(values, left, right, a, b):
    for i in range(left, right):
        values[i] = a * values[i] + b


def check_against_list():
    values = [3, 1, 4, 1, 5, 9]
    tree = RangeAffineSumTree(values.copy())

    operations = [
        ("add", 0, 4, 2),
        ("assign", 1, 5, 7),
        ("add", 3, 6, -3),
        ("affine", 0, 6, 2, 1),
        ("assign", 2, 2, 8),  # đoạn rỗng: không đổi
    ]

    for operation in operations:
        kind = operation[0]

        if kind == "add":
            _, left, right, delta = operation
            tree.range_add(left, right, delta)
            apply_affine_naive(values, left, right, 1, delta)

        elif kind == "assign":
            _, left, right, value = operation
            tree.range_assign(left, right, value)
            apply_affine_naive(values, left, right, 0, value)

        else:
            _, left, right, a, b = operation
            tree.range_affine(left, right, a, b)
            apply_affine_naive(values, left, right, a, b)

        for ql in range(len(values) + 1):
            for qr in range(ql, len(values) + 1):
                assert tree.range_sum(ql, qr) == sum(values[ql:qr])
~~~

Đoạn code này minh họa kiểm thử tuần tự, bao gồm cả cập nhật gán và cộng không giao hoán. Trong một bộ test đầy đủ, nên thêm chuỗi thao tác sinh từ seed cố định và kiểm tra sau từng thao tác.

### 16.1. Các trường hợp biên

- Mảng rỗng.
- Mảng một phần tử.
- Cập nhật toàn mảng.
- Cập nhật một phần tử.
- Cập nhật đoạn rỗng.
- Truy vấn đoạn rỗng.
- Gán thành 0.
- Cộng số âm.
- Nhân với 0.
- Nhân với số âm.
- Add rồi assign và assign rồi add.
- Nhiều cập nhật phủ toàn đoạn trước khi query một đoạn con.
- Query xen giữa các update để buộc push tag xuống.

### 16.2. Kiểm tra trực tiếp thứ tự compose

Ngoài test trên cây, nên kiểm tra hàm compose riêng:

~~~python
def compose(new_tag, old_tag):
    new_a, new_b = new_tag
    old_a, old_b = old_tag

    return (
        new_a * old_a,
        new_a * old_b + new_b,
    )


assert compose((0, 3), (1, 5)) == (0, 3)  # add 5, rồi assign 3
assert compose((1, 5), (0, 3)) == (0, 8)  # assign 3, rồi add 5
assert compose((1, 2), (1, 5)) == (1, 7)
~~~

Các assertion này khóa lại quy ước new ∘ old. Nếu đổi quy ước tham số trong codebase, cần đổi đồng thời tài liệu và test.

## 17. Bài tập tự luyện và gợi ý

**Bài 1.** Một đoạn có 6 phần tử và tổng bằng 20. Sau range add(3), tổng mới là bao nhiêu?

*Gợi ý:* 20 + 3×6 = 38.

**Bài 2.** Một đoạn dài 4 được assign(5). Aggregate sum phải bằng bao nhiêu?

*Gợi ý:* 5×4 = 20.

**Bài 3.** Tag cũ là add(7), tag mới là assign(2). Tag hợp thành là gì?

*Gợi ý:* assign(2), vì phép gán mới ghi đè kết quả trước đó.

**Bài 4.** Tag cũ là assign(2), tag mới là add(7). Tag hợp thành là gì?

*Gợi ý:* assign(9), không phải add(7).

**Bài 5.** Với tag affine cũ (2,3) và tag mới (4,5), tag hợp thành new ∘ old là gì?

*Gợi ý:* (4×2, 4×3+5) = (8,17).

**Bài 6.** Vì sao map affine lên sum cần biết length?

*Gợi ý:* Mỗi phần tử nhận thêm b; tổng tăng b lần số phần tử.

**Bài 7.** Với đoạn có min=2, max=9, áp dụng x'=-x. Min và max mới là bao nhiêu?

*Gợi ý:* Min mới = -9; max mới = -2. Hệ số âm đảo thứ tự.

**Bài 8.** Vì sao không được pull một nút khi lazy tag của nó chưa được push?

*Gợi ý:* Hai con có thể chưa nhận cập nhật mà aggregate cha đã phản ánh cập nhật đó; pull sẽ ghi đè trạng thái đúng.

**Bài 9.** Một cập nhật range chmin(c) và truy vấn sum có thể dùng tag chỉ lưu sum và length không? Vì sao?

*Gợi ý:* Không. Cần biết những phần tử nào vượt c và giá trị của chúng; Segment Tree Beats lưu thêm metadata.

**Bài 10.** Trong quy ước compose(new, old)=new∘old, tag nào được áp dụng trước?

*Gợi ý:* old được áp dụng trước, new được áp dụng sau.

## 18. Ghi nhớ trọng tâm

- Lazy tag là phép biến đổi đang chờ truyền xuống con; aggregate của nút đã phản ánh tag đó.
- Khi nhận cập nhật mới f trong khi đang có tag g, tag mới là **f ∘ g**: làm g trước, f sau.
- Add và assign không giao hoán; phải kiểm tra bằng ví dụ có thứ tự khác nhau.
- Với affine tag x' = ax+b, hợp thành tag mới (a2,b2) với tag cũ (a1,b1) là (a2a1, a2b1+b2).
- Với aggregate sum và length L, map affine là sum' = a·sum+b·L.
- Với min/max, hệ số âm làm đảo thứ tự nên phải đổi vai trò min và max.
- Apply cập nhật aggregate và compose lazy; push truyền tag xuống hai con rồi xóa tag cha; pull combine hai con sau khi cha đã được push.
- Lazy propagation chỉ hợp lệ khi aggregate đủ thông tin để map và phép map tương thích với combine.
- Không phải mọi cập nhật như range chmin + sum đều dùng được tag đơn giản; có thể cần Segment Tree Beats.
- Với map/compose/combine O(1), build O(n), range update và range query O(log n), bộ nhớ O(n).
- Kiểm thử phải bao gồm add/assign theo cả hai thứ tự, đoạn rỗng, cập nhật toàn đoạn rồi truy vấn con và đối chiếu với mô hình list.

Khi thiết kế lazy segment tree, hãy viết rõ ba thứ trước khi viết code: **aggregate lưu gì, tag biến đổi aggregate bằng công thức nào, và tag mới hợp thành với tag cũ theo thứ tự nào**. Nếu ba quy tắc đó nhất quán, apply, push và pull sẽ bảo toàn bất biến ngay cả khi nhiều cập nhật chồng lấn nhau.
