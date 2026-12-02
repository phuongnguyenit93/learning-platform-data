# Cây Fenwick: vùng phụ trách của mỗi chỉ số

## 1. Vì sao mỗi chỉ số trong Fenwick tree phụ trách một đoạn?

Khi cần tính tổng tiền tố của một mảng, ta có thể cộng lần lượt các phần tử từ đầu mảng tới vị trí cần hỏi. Cách này đơn giản nhưng mỗi truy vấn có thể tốn O(n). Nếu cần cập nhật một phần tử rồi tiếp tục truy vấn nhiều lần, việc tính lại từ đầu sẽ lãng phí.

**Cây Fenwick** (*Fenwick tree*), còn gọi là **Binary Indexed Tree (BIT)**, lưu các tổng từng phần để hỗ trợ cập nhật một điểm và truy vấn tổng tiền tố trong O(log n). Ý tưởng quan trọng nhất là: mỗi ô `bit[i]` phụ trách một đoạn liên tiếp kết thúc tại chỉ số i.

Với cách đánh chỉ số nội bộ bắt đầu từ 1, độ dài đoạn do i phụ trách là:

\[
lowbit(i)=i\ \&\ (-i)
\]

Vì vậy, ô `bit[i]` lưu tổng trên đoạn:

\[
\boxed{[i-lowbit(i)+1,\ i]}
\]

Đoạn này được gọi là *responsibility range* — vùng mà chỉ số i chịu trách nhiệm tổng hợp. Các vùng của hai chỉ số khác nhau có thể lồng nhau hoặc rời nhau; chúng không tạo thành một phân hoạch toàn cục. Khi truy vấn tiền tố, thuật toán chọn một nhóm vùng rời nhau để ghép thành đoạn cần hỏi. Khi cập nhật một phần tử, thuật toán đi qua đúng những ô có vùng phụ trách chứa vị trí đó.

Trong chương **Truy vấn đoạn** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này tập trung vào ý nghĩa vùng phụ trách của từng chỉ số. Ta sẽ đọc lowbit, xác định đoạn mà `bit[i]` lưu, theo dõi chuỗi chỉ số khi truy vấn/cập nhật và chứng minh vì sao các vùng được chọn tạo thành một phân hoạch chính xác.

**Sau bài học, bạn có thể:**

1. Tính `lowbit(i)` từ biểu diễn nhị phân của i.
2. Xác định chính xác đoạn `[i-lowbit(i)+1, i]` mà `bit[i]` phụ trách.
3. Giải thích vì sao `prefix_sum` dùng các đoạn rời nhau để bao phủ một tiền tố.
4. Giải thích vì sao cập nhật một vị trí phải sửa chuỗi ô `i += lowbit(i)`.
5. Phân biệt chỉ số nội bộ 1-based với chỉ số mảng 0-based trong API.
6. Phân tích độ phức tạp và các bất biến của Fenwick tree.

## 2. Quy ước chỉ số: nội bộ bắt đầu từ 1

Fenwick tree thường dùng chỉ số từ 1 vì công thức `lowbit(i)` và các bước nhảy sẽ không hoạt động đúng tại i = 0.

Với mảng gốc:

```text
Chỉ số mảng Python:   0   1   2   3   4   5
Giá trị:              4   2   7   1   3   5

Chỉ số BIT nội bộ:    1   2   3   4   5   6
Giá trị tương ứng:    4   2   7   1   3   5
```

Phần tử ở chỉ số mảng 0 được lưu như phần tử số 1 của Fenwick tree. Tổng quát:

\[
internal\_index=array\_index+1.
\]

Ô `bit[0]` được để trống và không tham gia truy vấn hoặc cập nhật. Vì vậy, nếu mảng có n phần tử, mảng BIT cần n+1 ô.

Trong bài này, công thức vùng phụ trách luôn dùng chỉ số nội bộ 1-based. Khi chuyển sang API Python ở phần sau, ta sẽ đổi chỉ số tại ranh giới của phương thức.

## 3. Hàm lowbit và ý nghĩa nhị phân

`lowbit(i)` lấy ra bit 1 thấp nhất của số nguyên dương i, hay nói cách khác là lũy thừa lớn nhất của 2 chia hết i.

Ví dụ:

| i | Nhị phân | lowbit(i) | Diễn giải |
| ---: | --- | ---: | --- |
| 1 | `0001` | 1 | 2⁰ |
| 2 | `0010` | 2 | 2¹ |
| 3 | `0011` | 1 | 2⁰ |
| 4 | `0100` | 4 | 2² |
| 5 | `0101` | 1 | 2⁰ |
| 6 | `0110` | 2 | 2¹ |
| 7 | `0111` | 1 | 2⁰ |
| 8 | `1000` | 8 | 2³ |
| 10 | `1010` | 2 | 2¹ |
| 12 | `1100` | 4 | 2² |

Trong số học bit:

\[
lowbit(i)=i\ \&\ (-i).
\]

Ví dụ với i = 12:

```text
 12 = 0000 1100
-12 = 1111 0100   (biểu diễn bù hai)
     ---------
&    0000 0100 = 4
```

Do đó `lowbit(12) = 4`. Với i dương, công thức này giữ lại đúng bit 1 thấp nhất và xóa các bit 1 còn lại.

### 3.1. Nhìn lowbit qua số lượng bit 0 ở cuối

Nếu i chia hết cho 8 nhưng không chia hết cho 16, các bit cuối có dạng ...1000; lowbit bằng 8. Nếu i chia hết cho 4 nhưng không chia hết cho 8, hai bit thấp nhất có dạng 00 và bit 1 ngay trước chúng là bit thấp nhất; lowbit bằng 4.

Số bit 0 liên tiếp ở cuối biểu diễn nhị phân cho biết số mũ của lũy thừa 2 trong lowbit:

- Kết thúc bằng ...1 → lowbit = 1.
- Kết thúc bằng ...10 → lowbit = 2.
- Kết thúc bằng ...100 → lowbit = 4.
- Kết thúc bằng ...1000 → lowbit = 8.

## 4. Vùng phụ trách của bit[i]

Ô BIT tại chỉ số i lưu tổng của đúng `lowbit(i)` phần tử kết thúc ở i:

\[
bit[i]=\sum_{k=i-lowbit(i)+1}^{i}a[k].
\]

Trong đó a là mảng gốc được đánh chỉ số từ 1 trong công thức.

Ví dụ:

- `bit[1]` lưu tổng đoạn [1,1].
- `bit[2]` lưu tổng đoạn [1,2].
- `bit[3]` lưu tổng đoạn [3,3].
- `bit[4]` lưu tổng đoạn [1,4].
- `bit[6]` lưu tổng đoạn [5,6].
- `bit[12]` lưu tổng đoạn [9,12].

Đây là định nghĩa cốt lõi của vùng phụ trách. Một ô không nhất thiết chỉ lưu giá trị tại chính chỉ số đó; nó có thể lưu tổng của nhiều phần tử.

### 4.1. Bảng vùng phụ trách từ 1 tới 12

| Chỉ số i | lowbit(i) | Vùng phụ trách của bit[i] |
| ---: | ---: | --- |
| 1 | 1 | [1,1] |
| 2 | 2 | [1,2] |
| 3 | 1 | [3,3] |
| 4 | 4 | [1,4] |
| 5 | 1 | [5,5] |
| 6 | 2 | [5,6] |
| 7 | 1 | [7,7] |
| 8 | 8 | [1,8] |
| 9 | 1 | [9,9] |
| 10 | 2 | [9,10] |
| 11 | 1 | [11,11] |
| 12 | 4 | [9,12] |

Hãy chú ý các vùng có thể lồng nhau:

- `bit[1]` nằm trong vùng `bit[2]`.
- Vùng `bit[2]` nằm trong vùng `bit[4]`.
- Vùng `bit[4]` nằm trong vùng `bit[8]`.

Các ô BIT không tạo thành một phân hoạch toàn cục. Chúng là những tổng đoạn có kích thước khác nhau, được thiết kế để có thể ghép thành các tiền tố.

### 4.2. Hình dung một số vùng

Với các chỉ số từ 1 tới 8:

```text
Chỉ số:  1  2  3  4  5  6  7  8

bit[1]:  [1]
bit[2]:  [1-----2]
bit[3]:        [3]
bit[4]:  [1-----------4]
bit[5]:              [5]
bit[6]:              [5-----6]
bit[7]:                    [7]
bit[8]:  [1-----------------------8]
```

Độ dài vùng tăng theo lũy thừa 2 tại những chỉ số chia hết cho lũy thừa tương ứng. Ví dụ `bit[8]` phụ trách tám phần tử, còn `bit[6]` phụ trách hai phần tử.

## 5. Vì sao đoạn bắt đầu tại i-lowbit(i)+1?

Gọi `t = lowbit(i)`. Vì t là lũy thừa của 2 lớn nhất chia hết i, i có thể viết thành:

\[
i=q\cdot t
\]

với q là số nguyên lẻ. Đoạn kết thúc tại i và có độ dài t là:

\[
[i-t+1,\ i].
\]

Đây là khối t phần tử cuối cùng kết thúc tại i. Ranh giới của khối được căn theo bội của t:

\[
i-t+1=(q-1)t+1.
\]

Vì q lẻ, khối này bắt đầu ngay sau bội chẵn liền trước của t. Quy tắc căn chỉnh đó khiến các khối có thể được nối tiếp chính xác khi ta bỏ dần lowbit trong truy vấn tiền tố.

Ví dụ i = 12:

- `lowbit(12) = 4`.
- 12 là bội của 4, nhưng không là bội của 8.
- Vùng phụ trách là bốn vị trí cuối kết thúc tại 12: [9,12].

Ví dụ i = 10:

- `lowbit(10) = 2`.
- Vùng phụ trách là [9,10].

## 6. Truy vấn tổng tiền tố: ghép các vùng rời nhau

Định nghĩa:

\[
prefix(r)=\sum_{k=1}^{r}a[k].
\]

Để tính tổng từ 1 tới r, Fenwick tree lấy ô `bit[r]`, rồi chuyển tới chỉ số:

\[
r\gets r-lowbit(r).
\]

Lặp lại cho tới khi r = 0.

Giả mã:

```text
PREFIX_SUM(r):
    total = 0
    trong khi r > 0:
        total = total + bit[r]
        r = r - lowbit(r)
    trả total
```

Mỗi lần lặp, thuật toán lấy vùng phụ trách kết thúc tại r. Chỉ số mới là điểm ngay trước vùng đó:

\[
new\_r=r-lowbit(r).
\]

Do đó vùng tiếp theo kết thúc tại `new_r`, không chồng lấn với vùng vừa lấy.

### 6.1. Ví dụ prefix(13)

Giả sử BIT đủ lớn để có chỉ số 13:

1. `r = 13`, `lowbit(13) = 1`: lấy vùng [13,13].
2. `r = 12`, `lowbit(12) = 4`: lấy vùng [9,12].
3. `r = 8`, `lowbit(8) = 8`: lấy vùng [1,8].
4. `r = 0`: dừng.

Ta có:

```text
prefix(13)
  = bit[13] + bit[12] + bit[8]
  = sum[13,13] + sum[9,12] + sum[1,8]
  = sum[1,13]
```

Ba vùng [1,8], [9,12], [13,13] rời nhau và phủ kín [1,13]. Không có phần tử nào bị bỏ sót hoặc được cộng hai lần.

Điều này cũng khớp với biểu diễn nhị phân `13 = 8 + 4 + 1`. Truy vấn lấy khối dài 1 kết thúc ở 13, khối dài 4 kết thúc ở 12, rồi khối dài 8 kết thúc ở 8. Các bit 1 của r quyết định kích thước các khối được ghép, còn lowbit cho biết khối tiếp theo cần lấy.

### 6.2. Ví dụ prefix(11)

Chuỗi chỉ số:

```text
11 → 10 → 8 → 0
```

Các vùng:

- `bit[11]`: [11,11].
- `bit[10]`: [9,10].
- `bit[8]`: [1,8].

Ghép lại:

\[
[1,8]\cup[9,10]\cup[11,11]=[1,11].
\]

Đây là lý do phép trừ lowbit tạo ra một phân hoạch tiền tố.

### 6.3. Chứng minh tổng quát bằng quy nạp

Tại một bước có chỉ số r > 0, ô `bit[r]` chứa tổng trên:

\[
[r-lowbit(r)+1,\ r].
\]

Sau khi lấy ô này, chỉ số mới là `r' = r-lowbit(r)`. Tiền tố còn lại chính xác là [1,r']. Theo cùng quy tắc, các bước tiếp theo phân hoạch [1,r']. Vì vậy, sau khi lặp đến 0, tất cả các vùng được chọn rời nhau và hợp của chúng là [1,r_ban_đầu].

## 7. Cập nhật một phần tử: tìm mọi vùng có chứa vị trí đó

Giả sử ta cộng thêm delta vào phần tử tại vị trí p. Mọi ô BIT có vùng phụ trách chứa p đều phải được cập nhật.

Chuỗi chỉ số được tạo bằng:

\[
i\gets i+lowbit(i)
\]

bắt đầu từ i = p, lặp khi i không vượt quá n.

Giả mã:

```text
ADD(p, delta):
    i = p
    trong khi i <= n:
        bit[i] = bit[i] + delta
        i = i + lowbit(i)
```

Mỗi ô được thăm có vùng phụ trách bao gồm vị trí p. Ta không sửa mọi ô lớn hơn p; ta nhảy tới các khối tổ tiên phù hợp trong cấu trúc chỉ số.

### 7.1. Ví dụ cập nhật vị trí 5

Với n = 12, bắt đầu p = 5:

```text
5 → 6 → 8 → 16 (vượt n, dừng)
```

Các ô được sửa:

| Chỉ số | lowbit | Vùng phụ trách | Có chứa vị trí 5? |
| ---: | ---: | --- | --- |
| 5 | 1 | [5,5] | Có |
| 6 | 2 | [5,6] | Có |
| 8 | 8 | [1,8] | Có |

Không sửa `bit[7]` vì vùng [7,7] không chứa vị trí 5. Không sửa `bit[12]` vì vùng [9,12] cũng không chứa vị trí 5.

### 7.2. Vì sao bước nhảy là i+lowbit(i)?

Ô hiện tại i phụ trách một khối có độ dài `t = lowbit(i)`. Chỉ số `i+t` là điểm kết thúc của khối lớn tiếp theo có vùng bao gồm khối hiện tại và vị trí p. Cộng lowbit sẽ bỏ qua các chỉ số không phụ trách p và đi tới ô tổng hợp tiếp theo.

Ví dụ với p = 5:

- `bit[5]` chứa [5,5].
- `bit[6]` chứa [5,6], bao gồm khối trước và phần tử 6.
- `bit[8]` chứa [1,8], bao gồm khối [5,6] và phần trước nó.

Chuỗi này tiếp tục cho tới khi chỉ số vượt kích thước mảng.

## 8. Mối quan hệ giữa hai cách đi chỉ số

Fenwick tree có hai vòng lặp quan trọng:

| Mục đích | Công thức | Ý nghĩa |
| --- | --- | --- |
| Truy vấn tiền tố | `i -= lowbit(i)` | Lùi về ngay trước vùng vừa cộng |
| Cập nhật điểm | `i += lowbit(i)` | Đi tới vùng tổng hợp tiếp theo có chứa điểm cập nhật |

Hai công thức nhìn gần giống nhau nhưng đi theo hai hướng và phục vụ hai mục đích khác nhau.

```text
QUERY:   r → r-lowbit(r) → ... → 0
         lấy các khối rời nhau để ghép tiền tố

UPDATE:  p → p+lowbit(p) → ... → > n
         sửa mọi khối BIT có chứa p
```

Không dùng công thức cập nhật trong truy vấn hoặc ngược lại. Nếu truy vấn dùng phép cộng lowbit, chỉ số sẽ đi xa khỏi tiền tố; nếu cập nhật dùng phép trừ, vòng lặp có thể lặp lại hoặc đi về 0.

## 9. Ví dụ số hoàn chỉnh

Xét mảng 1-based:

\[
a=[2,1,3,4,5,2,1,6].
\]

Ta có n = 8. Một số ô BIT:

| i | Vùng phụ trách | Tổng lưu trong bit[i] |
| ---: | --- | ---: |
| 1 | [1,1] | 2 |
| 2 | [1,2] | 3 |
| 3 | [3,3] | 3 |
| 4 | [1,4] | 10 |
| 5 | [5,5] | 5 |
| 6 | [5,6] | 7 |
| 7 | [7,7] | 1 |
| 8 | [1,8] | 24 |

### 9.1. Tính tổng bảy phần tử đầu

Chuỗi truy vấn:

```text
7 → 6 → 4 → 0
```

Các vùng:

- `bit[7] = sum[7,7] = 1`.
- `bit[6] = sum[5,6] = 7`.
- `bit[4] = sum[1,4] = 10`.

Vì vậy:

\[
prefix(7)=1+7+10=18.
\]

### 9.2. Cộng 3 vào phần tử thứ năm

Ban đầu `a[5] = 5`. Cập nhật `a[5] += 3`:

```text
5 → 6 → 8 → 16 (dừng vì n = 8)
```

Các ô được cộng thêm 3:

- `bit[5]`: vùng [5,5].
- `bit[6]`: vùng [5,6].
- `bit[8]`: vùng [1,8].

Các ô khác không chứa phần tử 5 nên không đổi. Sau cập nhật, tổng bảy phần tử đầu là 21.

## 10. Từ vùng phụ trách tới tổng đoạn bất kỳ

Khi đã có tổng tiền tố:

\[
prefix(r)=\sum_{k=1}^{r}a[k],
\]

ta tính tổng đoạn đóng [l,r] bằng:

\[
\boxed{range(l,r)=prefix(r)-prefix(l-1)}.
\]

Lý do: `prefix(r)` chứa các phần tử từ 1 tới r; trừ đi phần từ 1 tới l-1 sẽ còn đúng [l,r].

Với mảng 0-based trong Python, nếu API dùng đoạn nửa mở [left,right), công thức là:

\[
range\_sum(left,right)=prefix(right)-prefix(left).
\]

Đoạn nửa mở chứa các vị trí left, left+1, ..., right-1.

## 11. Cài đặt Fenwick tree bằng Python

Lớp dưới đây dùng chỉ số 0-based ở API bên ngoài, nhưng chuyển sang chỉ số 1-based bên trong. Nó hỗ trợ:

- Xây BIT từ mảng trong O(n).
- Cộng delta vào một phần tử.
- Gán giá trị mới cho một phần tử.
- Tính tổng tiền tố của end phần tử đầu tiên.
- Tính tổng đoạn nửa mở [left,right).

```python
class FenwickTree:
    def __init__(self, values):
        self.values = list(values)
        self.n = len(self.values)
        self.bit = [0] + self.values[:]

        # Xây BIT bottom-up trong O(n).
        for i in range(1, self.n + 1):
            parent = i + (i & -i)
            if parent <= self.n:
                self.bit[parent] += self.bit[i]

    def add(self, index, delta):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        self.values[index] += delta
        i = index + 1

        while i <= self.n:
            self.bit[i] += delta
            i += i & -i

    def set_value(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("index out of range")

        delta = value - self.values[index]
        self.add(index, delta)

    def prefix_sum(self, end):
        # Tổng values[0:end], với end nằm trong [0, n].
        if not 0 <= end <= self.n:
            raise IndexError("prefix boundary out of range")

        total = 0
        i = end

        while i > 0:
            total += self.bit[i]
            i -= i & -i

        return total

    def range_sum(self, left, right):
        # Tổng đoạn nửa mở [left, right).
        if not 0 <= left <= right <= self.n:
            raise IndexError("invalid range")

        return self.prefix_sum(right) - self.prefix_sum(left)


values = [2, 1, 3, 4, 5, 2, 1, 6]
fenwick = FenwickTree(values)

assert fenwick.prefix_sum(7) == 18
assert fenwick.range_sum(3, 7) == 12

fenwick.add(4, 3)  # phần tử chỉ số 4 tăng thêm 3
assert fenwick.prefix_sum(7) == 21
assert fenwick.range_sum(4, 5) == 8

fenwick.set_value(0, 10)
assert fenwick.range_sum(0, 1) == 10
```

### 11.1. Vì sao xây dựng trong O(n)?

Ta khởi tạo `bit[i]` bằng giá trị `a[i]`. Sau đó, mỗi ô i chuyển phần tổng hiện có của mình tới chỉ số:

\[
parent=i+lowbit(i).
\]

Vòng lặp đi theo i tăng dần, nên khi một ô chuyển tổng sang parent, phần tổng của các ô con nhỏ hơn đã được cộng vào nó. Mỗi chỉ số thực hiện tối đa một lần truyền, do đó quá trình xây dựng là O(n).

## 12. Bất biến quan trọng của Fenwick tree

Một Fenwick tree lưu tổng cần giữ các bất biến:

1. `bit[0]` không được dùng.
2. Với mỗi i từ 1 tới n, `bit[i]` bằng tổng trên [i-lowbit(i)+1, i].
3. Mỗi lần cập nhật phần tử p, mọi ô có vùng phụ trách chứa p đều được cộng delta.
4. Truy vấn tiền tố chọn các vùng rời nhau và hợp của chúng đúng bằng [1,r].
5. Kích thước BIT bằng n+1 nếu mảng gốc có n phần tử.

Nếu một ô BIT bị cập nhật thiếu hoặc thừa, truy vấn tiền tố có thể sai dù một số truy vấn khác vẫn tình cờ đúng.

## 13. Độ phức tạp

Với n phần tử:

| Thao tác | Thời gian |
| --- | ---: |
| Tính lowbit | O(1) |
| Truy vấn prefix sum | O(log n) |
| Cập nhật một điểm | O(log n) |
| Tổng đoạn qua hai prefix | O(log n) |
| Xây BIT bottom-up | O(n) |
| Bộ nhớ | O(n) |

Mỗi vòng truy vấn loại bỏ ít nhất một bit 1 thấp nhất khỏi chỉ số, nên số vòng bị chặn bởi số bit của n, tức O(log n). Với cập nhật, chỉ số tăng qua các khối lũy thừa hai và số bước cũng bị chặn bởi O(log n).

## 14. Phạm vi và giới hạn

Fenwick tree cơ bản rất phù hợp cho:

- Cập nhật giá trị tại một vị trí bằng delta.
- Truy vấn tổng tiền tố.
- Truy vấn tổng đoạn khi phép tổng có phép trừ.
- Một số phép gộp có tính chất phù hợp như XOR.

Với tổng, phép trừ cho phép lấy hiệu hai prefix để có đoạn bất kỳ. Không phải mọi phép toán đều có nghịch đảo. Ví dụ, không thể nói chung lấy min(l,r) bằng hiệu của hai prefix minimum. Các truy vấn min/max hoặc cập nhật đoạn phức tạp có thể cần cấu trúc khác hoặc một biến thể Fenwick có điều kiện riêng.

Fenwick tree cũng không tự lưu danh sách phần tử trong từng đoạn; nó chỉ lưu các tổng phụ trách. Nếu cần truy vấn nhiều loại thông tin hoặc thao tác đoạn phong phú hơn, segment tree có thể phù hợp hơn.

## 15. Lỗi thường gặp

### Lỗi 1 — Dùng chỉ số 0 trực tiếp trong công thức lowbit

`lowbit(0) = 0`, nên vòng cập nhật `i += lowbit(i)` sẽ không tiến lên. Hãy dùng chỉ số nội bộ 1-based.

### Lỗi 2 — Nghĩ bit[i] chỉ lưu a[i]

Ô BIT lưu tổng của cả vùng [i-lowbit(i)+1,i], không chỉ một phần tử.

### Lỗi 3 — Đi sai hướng trong truy vấn

Truy vấn dùng `i -= lowbit(i)` để lùi về phần tiền tố còn lại.

### Lỗi 4 — Đi sai hướng trong cập nhật

Cập nhật dùng `i += lowbit(i)` để tìm ô tổng hợp tiếp theo có chứa vị trí thay đổi.

### Lỗi 5 — Cộng trùng vùng trong prefix query

Các vùng lấy được phải rời nhau. Mỗi bước trừ lowbit để điểm kết thúc mới nằm ngay trước vùng vừa lấy.

### Lỗi 6 — Cập nhật mọi chỉ số lớn hơn p

Chỉ các ô trên chuỗi `p, p+lowbit(p), ...` phụ trách vị trí p. Các ô lớn hơn nhưng có vùng bắt đầu sau p không được sửa.

### Lỗi 7 — Nhầm đoạn đóng và đoạn nửa mở

Trong công thức nội bộ, vùng là [l,r] đóng. API Python trong bài dùng [left,right) để thuận tiện với slicing; cần đổi biên chính xác.

### Lỗi 8 — Dùng hiệu prefix cho phép toán không có nghịch đảo

Công thức `prefix(r)-prefix(l-1)` dựa trên phép trừ của tổng. Không thể áp dụng máy móc cho min hoặc max.

### Lỗi 9 — Xây BIT bằng cách gọi add cho từng phần tử rồi tưởng là O(n)

Nếu gọi add n lần, thời gian là O(n log n). Vòng truyền tổng tới parent trong phần cài đặt mới đạt O(n).

## 16. Bài tập tự kiểm tra

**Bài 1 — lowbit.** Tính `lowbit(18)`, `lowbit(24)` và `lowbit(31)`.

**Bài 2 — Vùng phụ trách.** Ô `bit[14]` phụ trách đoạn nào?

**Bài 3 — Chỉ số.** Mảng Python có phần tử ở chỉ số 6. Chỉ số nội bộ tương ứng trong BIT là bao nhiêu?

**Bài 4 — Prefix chain.** Khi truy vấn `prefix(13)`, chuỗi chỉ số được thăm là gì?

**Bài 5 — Phân hoạch.** Các vùng được chọn khi truy vấn `prefix(13)` có chồng lấn không? Chúng phủ đoạn nào?

**Bài 6 — Update chain.** Với n = 20, cập nhật vị trí nội bộ p = 6 sẽ sửa những chỉ số BIT nào?

**Bài 7 — Vùng cập nhật.** Vì sao `bit[7]` không cần sửa khi cập nhật vị trí 5?

**Bài 8 — Tổng đoạn.** Nếu `prefix(9)=31` và `prefix(3)=10`, tổng đoạn đóng [4,9] bằng bao nhiêu?

**Bài 9 — Bất biến.** Viết công thức tổng mà `bit[i]` phải lưu.

**Bài 10 — Độ phức tạp.** Vì sao truy vấn prefix không cần cộng lần lượt từ 1 tới r?

**Bài 11 — Xây dựng.** Vì sao truyền tổng từ i tới `i+lowbit(i)` theo thứ tự i tăng dần có thể xây BIT trong O(n)?

**Bài 12 — Giới hạn.** Vì sao không thể dùng hiệu hai prefix minimum để lấy minimum trên một đoạn bất kỳ?

### Gợi ý đáp án chọn lọc

- **Bài 1:** `lowbit(18)=2`, `lowbit(24)=8`, `lowbit(31)=1`.
- **Bài 2:** `lowbit(14)=2`, nên vùng là [13,14].
- **Bài 3:** Chỉ số nội bộ là 7.
- **Bài 4:** `13 → 12 → 8 → 0`.
- **Bài 5:** Không chồng lấn; các vùng [13,13], [9,12], [1,8] phủ đúng [1,13].
- **Bài 6:** `6 → 8 → 16`; 32 vượt n nên dừng. Sửa các ô 6, 8 và 16.
- **Bài 7:** Vùng `bit[7]` là [7,7], không chứa vị trí 5.
- **Bài 8:** `31 - 10 = 21`.
- **Bài 9:** `bit[i] = sum(a[i-lowbit(i)+1 ... i])`.
- **Bài 10:** Các vùng phụ trách được ghép thành một phân hoạch tiền tố; số vùng được chọn là O(log n).
- **Bài 11:** Mỗi i truyền tổng tối đa một lần tới parent; các đóng góp con đã tới i trước khi i được xử lý.
- **Bài 12:** Phép min không có phép nghịch đảo tương tự phép trừ; hai giá trị prefix min không đủ khôi phục min của đoạn ở giữa.

## 17. Ghi nhớ

Trong Fenwick tree 1-based, mỗi ô `bit[i]` phụ trách đúng đoạn [i-lowbit(i)+1, i], với `lowbit(i)=i & -i`. Khi truy vấn tiền tố, ta lấy `bit[i]` rồi giảm i bằng lowbit; mỗi vùng mới kết thúc ngay trước vùng trước đó, nên các vùng rời nhau và ghép thành đúng tiền tố. Khi cập nhật một phần tử p, ta tăng chỉ số bằng lowbit để đi qua các vùng tổng hợp có chứa p. Vì cả hai chuỗi chỉ số có tối đa O(log n) bước, cập nhật điểm và truy vấn prefix đều O(log n); tổng đoạn được tính bằng hiệu hai prefix. Điều quan trọng nhất là hiểu vùng phụ trách của từng chỉ số: BIT không lưu từng phần tử riêng lẻ tại mọi ô, mà lưu những tổng đoạn được căn theo biểu diễn nhị phân của chỉ số.
