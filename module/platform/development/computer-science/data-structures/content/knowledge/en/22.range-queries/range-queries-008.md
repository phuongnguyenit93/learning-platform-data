# Cập nhật điểm và truy vấn tiền tố bằng Fenwick

**Fenwick Tree**, còn gọi là **Binary Indexed Tree (BIT)**, là cấu trúc dữ liệu dùng để duy trì tổng tiền tố khi các phần tử của mảng thay đổi. Nó hỗ trợ cập nhật một phần tử và truy vấn tổng một đoạn hoặc một tiền tố trong O(log n), với O(n) bộ nhớ. Thay vì lưu riêng mọi tổng tiền tố như một mảng prefix sum tĩnh, Fenwick chia mảng thành các khối có kích thước theo bit thấp nhất của chỉ số. Một lần cập nhật chỉ chạm một số ô, còn một lần truy vấn ghép một số khối rời nhau.

Bài thuộc chương **Truy vấn đoạn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng trực giác từ tổng tiền tố, hiểu hàm lowbit, thống nhất API chỉ số 0-based bên ngoài và 1-based bên trong, cài đặt add, set, prefix_sum và range_sum, lần theo các ô được cập nhật/truy vấn, chứng minh bất biến, phân tích độ phức tạp và xem giới hạn của Fenwick so với prefix sum tĩnh và segment tree.

## 1. Bài toán: mảng thay đổi nhưng vẫn cần hỏi tổng tiền tố

Cho mảng số:

~~~text
A = [3, 2, -1, 6, 5, 4]
index  0  1   2  3  4  5
~~~

Ta cần thường xuyên thực hiện hai loại thao tác:

- **Cập nhật điểm:** thay đổi giá trị tại một chỉ số, ví dụ tăng A[2] thêm 5.
- **Truy vấn tiền tố:** tính tổng một số phần tử đầu tiên, ví dụ A[0] + A[1] + A[2] + A[3].

Nếu mỗi truy vấn duyệt mảng từ đầu, chi phí là O(n). Nếu lưu mảng tổng tiền tố prefix, truy vấn có thể O(1), nhưng khi một phần tử thay đổi, mọi prefix phía sau nó đều phải cập nhật, tốn O(n).

Fenwick Tree cân bằng hai thao tác:

| Cấu trúc | Cập nhật một phần tử | Truy vấn tiền tố | Bộ nhớ |
| --- | --- | --- | --- |
| Duyệt mảng trực tiếp | O(1) | O(n) | O(n) |
| Prefix sum tĩnh | O(n) để sửa prefix | O(1) | O(n) |
| Fenwick Tree | O(log n) | O(log n) | O(n) |

Fenwick phù hợp khi có nhiều cập nhật điểm và nhiều truy vấn tổng tiền tố/đoạn xen kẽ.

## 2. Tổng tiền tố và quy ước khoảng

Để tránh nhầm lẫn chỉ số, bài này dùng **khoảng nửa mở [left, right)**:

- left được tính.
- right không được tính.
- Độ dài đoạn là right − left.

Định nghĩa:

\[
prefix(k)=\sum_{i=0}^{k-1}A[i].
\]

Nghĩa là prefix(k) là tổng của k phần tử đầu tiên, hay tổng trên đoạn [0, k).

Ví dụ với A ở trên:

| Truy vấn | Phép tính | Kết quả |
| --- | --- | ---: |
| prefix(0) | Đoạn rỗng | 0 |
| prefix(1) | 3 | 3 |
| prefix(3) | 3 + 2 − 1 | 4 |
| prefix(4) | 3 + 2 − 1 + 6 | 10 |
| prefix(6) | 3 + 2 − 1 + 6 + 5 + 4 | 19 |

Tổng đoạn bất kỳ được suy ra từ hai tổng tiền tố:

\[
sum(left,right)=prefix(right)-prefix(left).
\]

Ví dụ tổng A[1:4] = 2 − 1 + 6 = 7:

\[
sum(1,4)=prefix(4)-prefix(1)=10-3=7.
\]

Quy ước nửa mở giúp xử lý đoạn rỗng [k,k) tự nhiên và cho phép truy vấn toàn mảng bằng [0,n).

## 3. Ý tưởng chia mảng thành các khối

Fenwick không lưu riêng mọi tổng tiền tố. Mỗi ô của mảng BIT lưu tổng của một khối liên tiếp kết thúc tại chỉ số của ô đó.

Để hiểu khối nào được lưu, ta cần hàm **lowbit**:

\[
lowbit(i)=i\ \&\ (-i).
\]

Trong đó & là phép AND bit. Với i dương, lowbit(i) lấy ra bit 1 thấp nhất của i.

Ví dụ:

~~~text
i       = 12 = 1100₂
-i      =    ...0100₂ (theo biểu diễn bù hai)
i & -i  =  4 = 0100₂

i       = 10 = 1010₂
i & -i  =  2 = 0010₂

i       =  8 = 1000₂
i & -i  =  8 = 1000₂
~~~

Các giá trị thường gặp:

| i | Nhị phân | lowbit(i) |
| ---: | --- | ---: |
| 1 | 0001 | 1 |
| 2 | 0010 | 2 |
| 3 | 0011 | 1 |
| 4 | 0100 | 4 |
| 5 | 0101 | 1 |
| 6 | 0110 | 2 |
| 7 | 0111 | 1 |
| 8 | 1000 | 8 |

Ta sẽ dùng chỉ số nội bộ bắt đầu từ 1. Ô bit[i] lưu tổng của lowbit(i) phần tử kết thúc tại i:

\[
bit[i]=\sum_{j=i-lowbit(i)+1}^{i}A[j]
\]

Trong công thức này A được hiểu theo chỉ số 1-based. Nếu nhìn theo mảng gốc 0-based, ô bit[i] lưu tổng trên đoạn [i − lowbit(i), i).

## 4. Vì sao Fenwick dùng chỉ số nội bộ 1-based?

Với chỉ số 1-based, lowbit(i) luôn dương khi i > 0 và ta có hai bước dịch đơn giản:

- Truy vấn tiền tố: i -= lowbit(i) để bỏ khối vừa cộng.
- Cập nhật điểm: i += lowbit(i) để đi tới ô lớn hơn tiếp theo chứa phần tử đang thay đổi.

API bên ngoài vẫn có thể dùng chỉ số 0-based như Python. Chỉ khi truy cập BIT, ta đổi:

\[
internal\_index=array\_index+1.
\]

Ví dụ:

~~~text
Mảng gốc (0-based):   A[0] A[1] A[2] A[3] A[4] A[5]
Chỉ số BIT (1-based): bit[1] bit[2] bit[3] bit[4] bit[5] bit[6]
~~~

Ô bit[0] không được dùng; ta dành nó làm sentinel để vòng lặp truy vấn dừng khi chỉ số về 0.

## 5. Fenwick lưu những đoạn nào?

Với mảng có 6 phần tử, các ô BIT lưu:

| Ô BIT i | lowbit(i) | Đoạn mảng gốc 0-based | Tổng |
| ---: | ---: | --- | ---: |
| 1 | 1 | [0, 1) | 3 |
| 2 | 2 | [0, 2) | 5 |
| 3 | 1 | [2, 3) | −1 |
| 4 | 4 | [0, 4) | 10 |
| 5 | 1 | [4, 5) | 5 |
| 6 | 2 | [4, 6) | 9 |

Do đó:

~~~text
bit = [0, 3, 5, -1, 10, 5, 9]
       ^
       ô 0 không dùng
~~~

Không phải mọi ô BIT đều lưu một prefix từ đầu mảng. Ví dụ bit[6] chỉ lưu A[4] + A[5], vì lowbit(6) = 2.

Các khối này được sắp xếp sao cho một prefix bất kỳ có thể ghép từ một số khối rời nhau, không chồng lấn.

## 6. Truy vấn tiền tố bằng cách đi xuống các khối

Muốn tính prefix_sum(k) cho mảng gốc 0-based, ta khởi tạo chỉ số nội bộ i = k. Khi i > 0:

1. Cộng bit[i] vào kết quả.
2. Lùi i về i − lowbit(i).
3. Lặp tới khi i = 0.

~~~python
def prefix_sum(bit, end):
    total = 0
    i = end

    while i > 0:
        total += bit[i]
        i -= i & -i

    return total
~~~

Ví dụ tính tổng 5 phần tử đầu tiên, prefix_sum(5):

~~~text
Ban đầu i = 5

i = 5: cộng bit[5] = 5
        i = 5 - lowbit(5) = 4

i = 4: cộng bit[4] = 10
        i = 4 - lowbit(4) = 0

Dừng.
Kết quả = 5 + 10 = 15.
~~~

Hai khối tương ứng:

- bit[5]: A[4] = 5.
- bit[4]: A[0] + A[1] + A[2] + A[3] = 10.

Chúng không chồng lấn và phủ đúng đoạn [0,5).

## 7. Cập nhật một phần tử bằng cách đi lên các khối

Giả sử tăng A[index] thêm delta. Ta đổi sang chỉ số nội bộ:

\[
i=index+1.
\]

Sau đó:

1. Cộng delta vào bit[i].
2. Đi tới i + lowbit(i).
3. Tiếp tục tới khi i vượt quá n.

~~~python
def add(bit, n, index, delta):
    i = index + 1

    while i <= n:
        bit[i] += delta
        i += i & -i
~~~

Ví dụ tăng A[2] thêm 5:

~~~text
index gốc = 2
i nội bộ = 3

i = 3: bit[3] += 5
        i = 3 + lowbit(3) = 4

i = 4: bit[4] += 5
        i = 4 + lowbit(4) = 8

8 > n = 6, dừng.
~~~

Chỉ bit[3] và bit[4] cần thay đổi:

~~~text
Trước: bit = [0, 3, 5, -1, 10, 5, 9]
Sau:   bit = [0, 3, 5,  4, 15, 5, 9]
~~~

Vì A[2] thuộc cả khối của bit[3] lẫn khối của bit[4], nhưng không thuộc các khối của bit[5] và bit[6].

## 8. Từ cập nhật cộng delta đến cập nhật gán giá trị

Hai thao tác có ý nghĩa khác nhau:

- add(index, delta): cộng thêm delta vào giá trị hiện tại.
- set(index, value): gán phần tử thành một giá trị mới.

Nếu hiện tại A[index] = old_value, để gán thành new_value ta tính:

\[
delta=new\_value-old\_value.
\]

Sau đó gọi add(index, delta).

Ví dụ A[2] = −1, muốn đổi thành 4:

\[
delta=4-(-1)=5.
\]

Ta gọi add(2, 5).

Fenwick chuẩn tự nhiên hỗ trợ cập nhật cộng delta. Để hỗ trợ phép gán, lớp cài đặt cần lưu thêm mảng giá trị hiện tại hoặc người gọi phải tự theo dõi old_value.

## 9. Cài đặt Fenwick Tree hoàn chỉnh

Lớp dưới đây dùng chỉ số 0-based trong API, chỉ số 1-based bên trong. Hàm khởi tạo xây BIT trong O(n); add và set cập nhật một điểm; prefix_sum(end) tính tổng [0,end); range_sum(left,right) tính tổng [left,right).

~~~python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values.copy()

        # Xây dựng tuyến tính: chuyển tổng mỗi nút lên cha Fenwick.
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def __len__(self):
        return self.n

    def _check_index(self, index):
        if not 0 <= index < self.n:
            raise IndexError("Chỉ số phần tử nằm ngoài Fenwick Tree")

    def add(self, index, delta):
        self._check_index(index)
        self.values[index] += delta

        i = index + 1
        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set(self, index, value):
        self._check_index(index)
        delta = value - self.values[index]
        self.add(index, delta)

    def get(self, index):
        self._check_index(index)
        return self.values[index]

    def prefix_sum(self, end):
        if not 0 <= end <= self.n:
            raise IndexError("end phải nằm trong [0, n]")

        total = 0
        i = end
        while i > 0:
            total += self.bit[i]
            i -= i & -i
        return total

    def range_sum(self, left, right):
        if not 0 <= left <= right <= self.n:
            raise IndexError("Cần 0 <= left <= right <= n")
        return self.prefix_sum(right) - self.prefix_sum(left)


values = [3, 2, -1, 6, 5, 4]
fenwick = FenwickTree(values)

assert fenwick.prefix_sum(4) == 10
assert fenwick.prefix_sum(6) == 19
assert fenwick.range_sum(1, 4) == 7

fenwick.add(2, 5)       # A[2]: -1 -> 4
assert fenwick.get(2) == 4
assert fenwick.prefix_sum(3) == 9
assert fenwick.range_sum(2, 5) == 15

fenwick.set(0, 1)       # A[0]: 3 -> 1
assert fenwick.get(0) == 1
assert fenwick.prefix_sum(3) == 7
~~~

Mảng values được giữ để set tính delta và get đọc giá trị điểm trong O(1). Nếu chỉ cần add và prefix sum, có thể bỏ mảng này để giảm một bản sao O(n).

## 10. Xây dựng Fenwick trong O(n)

Cách dễ hiểu nhất để tạo BIT là khởi tạo mảng 0 rồi gọi add(i, A[i]) cho mọi i. Cách này tốn O(n log n).

Ta có thể xây dựng trong O(n) nhờ quan hệ cha:

\[
parent(i)=i+lowbit(i).
\]

Với mỗi i từ 1 tới n:

1. bit[i] đã chứa tổng khối của chính i và các nút con được xử lý trước.
2. Cộng bit[i] lên bit[parent(i)] nếu cha không vượt n.
3. Tiếp tục theo thứ tự tăng dần để mỗi nút được chuyển lên cha sau khi đã nhận đóng góp từ các con trực tiếp.

~~~python
def build_fenwick(values):
    n = len(values)
    bit = [0] + list(values)

    for i in range(1, n + 1):
        parent = i + (i & -i)
        if parent <= n:
            bit[parent] += bit[i]

    return bit


assert build_fenwick([3, 2, -1, 6, 5, 4]) == [
    0, 3, 5, -1, 10, 5, 9
]
~~~

Đây là cùng cách xây được dùng trong constructor của lớp FenwickTree. Mỗi i thực hiện O(1) công việc, nên tổng thời gian O(n).

## 11. Theo dõi một truy vấn và một cập nhật

Bắt đầu:

~~~text
A   = [3, 2, -1, 6, 5, 4]
bit = [0, 3, 5, -1, 10, 5, 9]
~~~

**Truy vấn** prefix_sum(5):

| Bước | i | lowbit(i) | Giá trị cộng | i tiếp theo |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 5 | 1 | bit[5] = 5 | 4 |
| 2 | 4 | 4 | bit[4] = 10 | 0 |

Kết quả là 15.

**Cập nhật** add(2, 5):

| Bước | i nội bộ | Ô được sửa | i tiếp theo |
| ---: | ---: | --- | ---: |
| 1 | 3 | bit[3] += 5 | 4 |
| 2 | 4 | bit[4] += 5 | 8 |
| Dừng | 8 | Vượt n = 6 | — |

Sau cập nhật:

~~~text
A   = [3, 2, 4, 6, 5, 4]
bit = [0, 3, 5, 4, 15, 5, 9]
~~~

Truy vấn prefix_sum(5) lúc này cho 20; truy vấn range_sum(2,5) cho 15.

## 12. Bất biến của ô BIT

Với chỉ số nội bộ i (1-based), bất biến là:

\[
bit[i]=\sum_{j=i-lowbit(i)+1}^{i}A[j].
\]

Nói cách khác, bit[i] lưu tổng của đúng khối dài lowbit(i) kết thúc tại i.

### Vì sao truy vấn tiền tố đúng?

Bắt đầu tại i = k. Khối của bit[i] kết thúc tại i. Sau khi cộng khối đó, ta chuyển i về i − lowbit(i), tức điểm ngay trước khối vừa cộng. Vì thế khối tiếp theo không chồng lấn với khối trước.

Lặp lại, ta phân hoạch chính xác đoạn từ 1 tới k thành các khối rời nhau. Tổng các bit[i] được cộng chính là tổng tiền tố cần tìm.

### Vì sao cập nhật điểm đúng?

Khi thay đổi A[p], mọi ô BIT có khối chứa p phải thay đổi cùng delta. Bắt đầu từ i = p (đã đổi sang 1-based), ta đi tới i + lowbit(i). Đây là ô cha kế tiếp có khối bao gồm khối hiện tại, nên cũng chứa vị trí p. Lặp theo các cha tiếp theo sẽ thăm đúng các khối BIT chứa p; các ô không đi qua không chứa p nên không cần sửa.

Đây là lý do add không cập nhật mọi ô từ p tới n, mà chỉ cập nhật một đường các chỉ số.

## 13. Vì sao số bước là O(log n)?

Với truy vấn tiền tố, mỗi lần:

\[
i\leftarrow i-lowbit(i).
\]

Ta xóa bit 1 thấp nhất đang bật trong biểu diễn nhị phân của i. Một số không vượt n có tối đa O(log n) bit, nên số bước không vượt O(log n).

Với cập nhật điểm, mỗi lần:

\[
i\leftarrow i+lowbit(i).
\]

Ta chuyển sang khối cha lớn hơn. Chỉ số tăng theo cấu trúc bit và không vượt n quá O(log n) lần trước khi vượt biên.

Do đó:

| Thao tác | Thời gian |
| --- | --- |
| get(index) nếu giữ mảng values | O(1) |
| add(index, delta) | O(log n) |
| set(index, value) | O(log n) |
| prefix_sum(end) | O(log n) |
| range_sum(left, right) | O(log n) |
| Xây bằng repeated add | O(n log n) |
| Xây tuyến tính | O(n) |

Fenwick lưu n + 1 ô BIT và, trong lớp ví dụ, thêm n giá trị gốc; tổng bộ nhớ vẫn là **O(n)**.

## 14. Truy vấn đoạn từ hai tiền tố

Vì:

\[
prefix(r)=A[0]+\cdots+A[r-1]
\]

và:

\[
prefix(l)=A[0]+\cdots+A[l-1],
\]

khi lấy hiệu, phần chung bị triệt tiêu:

\[
sum(l,r)=prefix(r)-prefix(l).
\]

Ví dụ:

~~~text
A = [3, 2, -1, 6, 5, 4]

sum(2, 5)
= A[2] + A[3] + A[4]
= -1 + 6 + 5
= 10

prefix(5) - prefix(2)
= 15 - 5
= 10
~~~

Sau khi cập nhật A[2] thêm 5, tổng đoạn [2,5) trở thành 15:

~~~python
assert fenwick.range_sum(2, 5) == 15
assert fenwick.range_sum(0, len(fenwick)) == 22
assert fenwick.range_sum(3, 3) == 0
~~~

range_sum gọi hai truy vấn tiền tố, nên vẫn O(log n), không phải O(log² n), vì hai lần gọi chạy tuần tự và tổng hai chi phí cùng bậc.

## 15. Giá trị âm, số 0 và khoảng rỗng

Fenwick Tree cho tổng cộng delta hoạt động với số âm, số 0 và số dương. Không cần giả định mọi phần tử đều không âm để tính prefix sum hoặc range sum.

Ví dụ A có thể chứa:

~~~text
[-4, 0, 7, -2, 5]
~~~

Tổng tiền tố vẫn tính chính xác bằng các khối BIT. Truy vấn đoạn rỗng [k,k) luôn bằng:

\[
prefix(k)-prefix(k)=0.
\]

Một số thuật toán mở rộng trên Fenwick, chẳng hạn tìm vị trí có prefix frequency đạt k bằng binary lifting, **cần tần suất không âm** để prefix sum không giảm. Điều kiện đó thuộc thuật toán tìm thứ tự, không phải điều kiện của Fenwick sum cơ bản.

## 16. Ứng dụng: tổng tích lũy và tần suất động

### Tổng doanh thu theo ngày

Mỗi vị trí lưu doanh thu của một ngày. Khi có giao dịch điều chỉnh ngày i, gọi add(i, delta). Để hỏi tổng doanh thu từ đầu kỳ tới ngày r, gọi prefix_sum(r + 1) nếu r là chỉ số ngày 0-based và muốn tính cả ngày r.

### Tần suất xuất hiện

Mỗi vị trí lưu số lần một loại sự kiện đã xuất hiện. Khi sự kiện x đến, tăng bộ đếm của x thêm 1. Fenwick trả lời có bao nhiêu sự kiện thuộc nhóm chỉ số nhỏ hơn một ngưỡng.

### Đếm nghịch thế

Với dãy số, sau khi nén tọa độ các giá trị thành hạng 1..m, Fenwick có thể lưu số lần mỗi hạng đã gặp. Khi đọc phần tử có hạng r, truy vấn số phần tử trước đó có hạng lớn hơn r để đếm số nghịch thế mới tạo ra; sau đó tăng tần suất của r.

Ví dụ dãy [3, 1, 2]:

1. Đọc 3: chưa có phần tử trước, thêm tần suất hạng 3.
2. Đọc 1: có một phần tử trước lớn hơn 1 (là 3), tạo một nghịch thế.
3. Đọc 2: có một phần tử trước lớn hơn 2 (là 3), tạo thêm một nghịch thế.

Tổng cộng có 2 nghịch thế: (3,1) và (3,2). Mỗi bước dùng truy vấn tiền tố và cập nhật điểm trong O(log m).

## 17. Nén tọa độ khi miền chỉ số lớn

Fenwick cần một mảng chỉ số liên tục từ 1 tới n. Nếu dữ liệu là các tọa độ rất lớn hoặc thưa, ví dụ [100, 1000000, 9000000000], không nên tạo BIT theo giá trị lớn nhất.

Ta dùng **coordinate compression**:

1. Lấy các giá trị phân biệt.
2. Sắp xếp tăng dần.
3. Gán mỗi giá trị một hạng liên tục 0..m−1.
4. Dùng hạng làm chỉ số Fenwick.

~~~python
coordinates = [100, 1_000_000, 9_000_000_000]
ordered = sorted(set(coordinates))
rank = {value: i for i, value in enumerate(ordered)}

bit = FenwickTree([0] * len(ordered))
bit.add(rank[1_000_000], 1)

assert bit.prefix_sum(rank[9_000_000_000] + 1) == 1
~~~

Nén tọa độ giữ nguyên thứ tự tương đối nhưng không giữ khoảng cách số học. Nếu bài toán cần tổng độ dài hoặc khoảng cách thực, phải lưu riêng giá trị tọa độ gốc để tính toán.

## 18. Fenwick so với prefix array và segment tree

| Tiêu chí | Prefix sum tĩnh | Fenwick Tree | Segment tree |
| --- | --- | --- | --- |
| Xây dựng | O(n) | O(n) | O(n) |
| Cập nhật điểm | O(n) | O(log n) | O(log n) |
| Tổng tiền tố | O(1) | O(log n) | O(log n) |
| Tổng đoạn | O(1) | O(log n) | O(log n) |
| Min/max đoạn | Không hỗ trợ trực tiếp | Không hỗ trợ tổng quát với point update | Hỗ trợ tự nhiên |
| Bộ nhớ | O(n) | O(n) | Thường O(n), hệ số lớn hơn |
| Độ phức tạp cài đặt | Thấp | Vừa | Cao hơn |

Chọn prefix array khi dữ liệu không thay đổi và cần truy vấn tổng thật nhanh. Chọn Fenwick khi thao tác chính là cập nhật điểm và tổng tiền tố/đoạn. Chọn segment tree khi cần nhiều loại phép gộp, min/max, hoặc cập nhật đoạn phức tạp.

## 19. Giới hạn và các mở rộng của Fenwick

Fenwick cơ bản rất hiệu quả cho phép cộng:

- Cập nhật một điểm bằng delta.
- Truy vấn tổng tiền tố.
- Suy ra tổng đoạn bằng hiệu hai prefix.

Nhưng nó không phải lựa chọn tự nhiên cho mọi phép toán:

- **Min/max đoạn:** không thể dùng phép trừ hai prefix để suy ra min/max đoạn như với tổng.
- **Cập nhật cả đoạn:** nếu cập nhật nhiều phần tử cùng lúc, BIT cơ bản có thể phải chạm nhiều chỉ số; có biến thể dùng mảng hiệu và hai BIT để hỗ trợ range add/range sum.
- **Tìm phần tử theo thứ tự:** có thể dùng binary lifting trên BIT tần suất, nhưng cần tần suất không âm và prefix không giảm.
- **Giá trị chỉ số chưa biết trước:** cần nén tọa độ hoặc cấu trúc động khác.

### Mở rộng hai BIT cho range add/range sum

Với mảng hiệu D, cộng x vào đoạn [l,r) tương đương:

- D[l] += x
- D[r] -= x (nếu r < n)

Để truy vấn tổng tiền tố của mảng gốc sau các cập nhật đoạn, có thể duy trì hai Fenwick. Gọi D[i] là mảng hiệu theo chỉ số 1-based: BIT thứ nhất lưu D[i], còn BIT thứ hai lưu (i − 1)·D[i]. Nếu query(B, x) là tổng x phần tử đầu tiên trong BIT B, công thức tổng x phần tử đầu của mảng gốc là:

\[
prefix(x)=x\cdot sum(B_1,x)-sum(B_2,x).
\]

Đây là một mở rộng riêng; không nên nhầm nó với BIT một cây trong bài này, vốn chỉ hỗ trợ cập nhật điểm và truy vấn tổng tiền tố.

## 20. Quy trình sử dụng và câu hỏi tự kiểm tra

Khi dùng Fenwick Tree:

1. **Xác định phép gộp:** bài toán cần tổng cộng delta và có phép trừ để lấy hiệu hai prefix.
2. **Chốt quy ước chỉ số:** API 0-based; BIT nội bộ 1-based; prefix_sum(end) tính [0,end).
3. **Khởi tạo:** dùng xây dựng O(n) nếu đã có toàn bộ mảng.
4. **Cập nhật điểm:** dùng add(index, delta); nếu gán giá trị, tính delta từ giá trị cũ.
5. **Truy vấn tiền tố:** bắt đầu i = end, cộng bit[i], rồi lùi bằng i -= lowbit(i).
6. **Truy vấn đoạn:** lấy prefix_sum(right) − prefix_sum(left).
7. **Kiểm tra biên:** end = 0, end = n, đoạn rỗng, chỉ số âm và chỉ số vượt n.
8. **Chọn cấu trúc phù hợp:** dùng segment tree nếu cần min/max hoặc cập nhật đoạn tổng quát.

### Câu hỏi tự kiểm tra

1. Vì sao prefix array tĩnh có truy vấn O(1) nhưng cập nhật điểm O(n)?
2. lowbit(i) tính bằng biểu thức bit nào?
3. Ô bit[i] lưu tổng trên đoạn nào?
4. Vì sao API bên ngoài có thể 0-based nhưng Fenwick nội bộ thường 1-based?
5. Truy vấn prefix_sum(end) bắt đầu từ i nào?
6. Vì sao sau khi cộng bit[i], truy vấn chuyển tới i − lowbit(i)?
7. Cập nhật điểm đi qua các chỉ số nào và vì sao chỉ những ô đó cần thay đổi?
8. Vì sao phải dùng delta = new_value − old_value cho thao tác set?
9. range_sum(left,right) được suy ra từ hai prefix nào?
10. Bất biến của mỗi ô BIT giúp chứng minh truy vấn tiền tố đúng ra sao?
11. Vì sao cả cập nhật và truy vấn chỉ cần O(log n) bước?
12. Fenwick có tính tổng đúng khi mảng chứa số âm không?
13. Vì sao tìm phần tử theo tần suất bằng binary lifting cần tần suất không âm?
14. Khi nào nên nén tọa độ trước khi dùng Fenwick?
15. Khi nào segment tree phù hợp hơn Fenwick?

**Ghi nhớ:** Fenwick Tree dùng mảng BIT 1-based, trong đó **bit[i] lưu tổng của khối dài lowbit(i) kết thúc tại i**. Truy vấn tiền tố cộng các khối bằng cách đi i -= lowbit(i); cập nhật điểm sửa các khối chứa phần tử bằng cách đi i += lowbit(i). Với API nửa mở, prefix_sum(end) tính [0,end) và range_sum(l,r) = prefix_sum(r) − prefix_sum(l). Xây dựng tuyến tính O(n), cập nhật điểm và truy vấn tiền tố/đoạn O(log n), bộ nhớ O(n).
