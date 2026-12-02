# Tổng tiền tố và truy vấn tổng khi dữ liệu không đổi

Giả sử một ứng dụng lưu doanh thu từng ngày và cần trả lời hàng nghìn câu hỏi như “tổng doanh thu từ ngày thứ 12 đến ngày thứ 40 là bao nhiêu?”. Nếu mỗi lần hỏi đều cộng lại từng phần tử trong đoạn, một truy vấn có thể tốn thời gian tỷ lệ với độ dài đoạn. Khi dữ liệu **không thay đổi sau khi xây dựng chỉ mục**, ta có thể tính trước **mảng tổng tiền tố (prefix sum array)** để trả lời mỗi truy vấn tổng trong thời gian hằng số.

Ý tưởng là lưu tổng từ đầu mảng tới từng vị trí. Tổng trên một đoạn bất kỳ được lấy bằng hiệu của hai tổng tiền tố, nhờ các phần tử ở trước đoạn tự triệt tiêu. Ta trả chi phí xây dựng O(n) một lần và dùng thêm O(n) bộ nhớ để đổi lấy O(1) cho mỗi truy vấn.

Bài thuộc chương **Truy vấn đoạn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **tổng tiền tố và truy vấn tổng trên mảng tĩnh**, quy ước chỉ số, chứng minh công thức và thời điểm nên chuyển sang cấu trúc hỗ trợ cập nhật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa prefix sum và xây dựng mảng tổng tiền tố từ một mảng đầu vào.
2. Dùng quy ước nửa mở [l, r) để biểu diễn đoạn một cách nhất quán.
3. Tính tổng đoạn trong O(1) bằng hiệu hai tổng tiền tố.
4. Chuyển đổi đúng giữa đoạn nửa mở và đoạn đóng [l, r].
5. Xử lý đoạn rỗng, đoạn đầu mảng, đoạn cuối mảng và phần tử âm.
6. Phân tích tổng chi phí khi có q truy vấn trên mảng tĩnh.
7. Giải thích vì sao cập nhật một phần tử làm nhiều prefix sum thay đổi.
8. Chọn prefix sum, Fenwick tree hoặc segment tree theo workload.
9. Nhận diện rủi ro tràn số và sai số số thực.
10. Mở rộng ý tưởng sang prefix XOR và tổng tiền tố hai chiều.

## 2. Bài toán truy vấn tổng trên mảng tĩnh

Cho mảng:

```text
A = [4, -2, 7, 1, -3, 5]
```

Ứng dụng cần trả lời các truy vấn:

- Tổng các phần tử từ vị trí 1 tới trước vị trí 5.
- Tổng ba phần tử đầu tiên.
- Tổng toàn bộ mảng.
- Tổng của một đoạn không chứa phần tử nào.

Nếu cộng trực tiếp từng đoạn, truy vấn dài k tốn O(k). Với q truy vấn, tổng thời gian có thể lên tới O(qn) khi các đoạn dài gần n.

**Mảng tĩnh (static array)** trong bài này nghĩa là các giá trị không bị thay đổi trong suốt thời gian sử dụng chỉ mục prefix sum. Ta có thể đọc và truy vấn nhiều lần, nhưng nếu một phần tử thay đổi, mảng prefix sum cũ không còn hợp lệ.

## 3. Định nghĩa mảng tổng tiền tố

Với mảng A có n phần tử, định nghĩa:

\[
P[0]=0
\]

và:

\[
\boxed{P[i+1]=P[i]+A[i]\quad (0\le i<n).}
\]

Tương đương:

\[
P[k]=\sum_{i=0}^{k-1}A[i].
\]

Vì vậy P[k] là tổng của k phần tử đầu tiên, tức A[0] đến A[k-1]. Mảng P có n+1 phần tử:

```text
A:  index    0    1    2    3    4    5
    value    4   -2    7    1   -3    5

P:  index    0    1    2    3    4    5    6
    value    0    4    2    9   10    7   12
```

Mỗi giá trị được tính lần lượt:

- P[0] = 0.
- P[1] = 0 + 4 = 4.
- P[2] = 4 + (-2) = 2.
- P[3] = 2 + 7 = 9.
- P[4] = 9 + 1 = 10.
- P[5] = 10 + (-3) = 7.
- P[6] = 7 + 5 = 12.

P[0] = 0 là mốc rất quan trọng: nó giúp biểu diễn tổng từ đầu mảng mà không cần xử lý riêng một trường hợp.

## 4. Vì sao truy vấn đoạn dùng hiệu hai prefix sum?

Ta dùng quy ước đoạn nửa mở [l, r): lấy phần tử có chỉ số từ l tới r-1, không lấy A[r].

Theo định nghĩa:

\[
P[r]=A[0]+A[1]+\cdots+A[l-1]+A[l]+\cdots+A[r-1]
\]

và:

\[
P[l]=A[0]+A[1]+\cdots+A[l-1].
\]

Lấy hiệu, phần tổng trước l triệt tiêu:

\[
P[r]-P[l]=A[l]+A[l+1]+\cdots+A[r-1].
\]

Do đó:

\[
\boxed{\operatorname{sum}(l,r)=P[r]-P[l].}
\]

Chỉ cần hai lần đọc mảng và một phép trừ, nên truy vấn tốn O(1) thời gian.

### Ví dụ

Với:

```text
A = [4, -2, 7, 1, -3, 5]
P = [0,  4,  2, 9, 10, 7, 12]
```

Tổng đoạn [1, 5) là:

\[
A[1]+A[2]+A[3]+A[4]=-2+7+1-3=3.
\]

Dùng prefix sum:

\[
P[5]-P[1]=7-4=\boxed{3}.
\]

Không cần duyệt bốn phần tử trong đoạn.

## 5. Quy ước nửa mở [l, r) giúp tránh lệch chỉ số

Một đoạn nửa mở gồm các chỉ số:

\[
l,l+1,\ldots,r-1.
\]

Độ dài đoạn bằng r-l. Quy ước này có một số lợi ích:

- Đoạn rỗng được biểu diễn tự nhiên bằng [k, k).
- Đoạn đầu mảng là [0, r).
- Đoạn toàn mảng là [0, n).
- Đoạn hậu tố bắt đầu tại l là [l, n).
- Công thức luôn là P[r] - P[l].

Các điều kiện hợp lệ:

\[
0\le l\le r\le n.
\]

Ví dụ:

| Đoạn | Các phần tử được lấy | Tổng |
|---|---|---:|
| [0, 0) | Không có phần tử | 0 |
| [0, 3) | 4, -2, 7 | 9 |
| [2, 5) | 7, 1, -3 | 5 |
| [0, 6) | Toàn bộ mảng | 12 |
| [5, 6) | 5 | 5 |
| [6, 6) | Không có phần tử | 0 |

Đặc biệt, P[r] luôn tồn tại vì mảng prefix có n+1 phần tử, kể cả khi r=n.

## 6. Chuyển đổi từ đoạn đóng [l, r]

Một số đề bài dùng đoạn đóng, nghĩa là lấy cả hai đầu mút:

\[
A[l]+A[l+1]+\cdots+A[r].
\]

Để dùng công thức nửa mở, đổi:

\[
[l,r]\quad\longrightarrow\quad[l,r+1).
\]

Vì thế:

\[
\boxed{\operatorname{sumClosed}(l,r)=P[r+1]-P[l].}
\]

Ví dụ tổng đoạn đóng [1, 4]:

\[
P[5]-P[1]=7-4=3.
\]

Khi API nhận left và right, cần ghi rõ right là inclusive hay exclusive. Không nên trộn hai quy ước trong cùng một codebase.

## 7. Xây dựng prefix sum trong O(n)

Ta chỉ cần một vòng lặp:

```text
BUILD-PREFIX(A):
    n = length(A)
    P = array of n+1 zeros

    for i from 0 to n-1:
        P[i+1] = P[i] + A[i]

    return P
```

Mỗi phần tử được đọc và cộng đúng một lần:

- Thời gian xây dựng: O(n).
- Bộ nhớ phụ: O(n) cho mảng P.
- Truy vấn tổng: O(1).

Không cần sắp xếp mảng và không cần tạo cây. Thứ tự phần tử được giữ nguyên.

## 8. Cài đặt Python với lớp PrefixSum

Một lớp nhỏ có thể đóng gói dữ liệu prefix và kiểm tra biên chỉ số:

```python
class PrefixSum:
    def __init__(self, values):
        self.n = len(values)
        self.prefix = [0] * (self.n + 1)

        for i, value in enumerate(values):
            self.prefix[i + 1] = self.prefix[i] + value

    def sum_range(self, left, right):
        """Return sum(values[left:right]) using a half-open range."""
        if not (0 <= left <= right <= self.n):
            raise IndexError("invalid range")
        return self.prefix[right] - self.prefix[left]

    def sum_closed(self, left, right):
        """Return sum(values[left:right+1]) using inclusive endpoints."""
        if not (0 <= left <= right < self.n):
            raise IndexError("invalid closed range")
        return self.sum_range(left, right + 1)

    def total(self):
        return self.prefix[self.n]
```

Ví dụ:

```python
values = [4, -2, 7, 1, -3, 5]
ps = PrefixSum(values)

print(ps.sum_range(1, 5))   # 3
print(ps.sum_range(0, 3))   # 9
print(ps.sum_closed(1, 4))  # 3
print(ps.sum_range(2, 2))   # 0: đoạn rỗng
print(ps.total())           # 12
```

Lớp không giữ bản sao values, vì sau khi xây dựng, các truy vấn chỉ cần mảng prefix. Điều đó cũng có nghĩa PrefixSum đại diện cho **snapshot tại thời điểm khởi tạo**. Nếu danh sách đầu vào thay đổi sau đó, kết quả trong ps không tự cập nhật.

## 9. Xử lý phần tử âm

Prefix sum không yêu cầu mọi phần tử phải không âm. Tổng tiền tố có thể tăng hoặc giảm:

```text
A = [5, -8, 4, -1]
P = [0, 5, -3, 1, 0]
```

Tổng đoạn [1, 4):

\[
P[4]-P[1]=0-5=-5.
\]

Đúng với:

\[
-8+4-1=-5.
\]

Điều này là một khác biệt quan trọng so với một số kỹ thuật cửa sổ trượt (sliding window) thường dựa vào tính không âm để mở rộng/thu hẹp cửa sổ theo tổng. Prefix sum vẫn tính được tổng đoạn khi có số âm.

Không được giả định P luôn tăng. Nếu có số âm, hai prefix sum liên tiếp có thể giảm.

## 10. Đoạn rỗng và các trường hợp biên

Với quy ước nửa mở, đoạn [k,k) có tổng:

\[
P[k]-P[k]=0.
\]

Đây là hành vi tự nhiên của phép cộng: tổng của tập rỗng là phần tử trung hòa 0.

Các trường hợp nên kiểm tra:

1. Mảng rỗng: n=0, prefix là [0], tổng toàn mảng là 0.
2. Đoạn rỗng ở đầu: [0,0).
3. Đoạn rỗng ở giữa: [k,k).
4. Đoạn rỗng ở cuối: [n,n).
5. Một phần tử: [i,i+1).
6. Toàn mảng: [0,n).
7. Đoạn có tổng âm hoặc tổng bằng 0.
8. Biên không hợp lệ như l<0, r>n hoặc l>r.

API có thể chọn trả lỗi, assertion hoặc kiểu kết quả phù hợp khi biên không hợp lệ. Nhưng cần giữ một hợp đồng nhất quán; không nên âm thầm cắt biên vì điều đó dễ che lỗi gọi hàm.

## 11. Nhiều truy vấn: khi nào prefix sum có lợi?

So sánh hai cách xử lý q truy vấn:

| Cách làm | Tiền xử lý | Mỗi truy vấn | Tổng thời gian |
|---|---:|---:|---:|
| Cộng trực tiếp từng đoạn | O(1) | O(k) với đoạn dài k, tối đa O(n) | Tối đa O(qn) |
| Prefix sum | O(n) | O(1) | O(n+q) |

Nếu chỉ có một truy vấn ngắn, xây prefix sum có thể không đáng. Nhưng khi có nhiều truy vấn trên cùng một mảng tĩnh, chi phí tiền xử lý được chia sẻ.

Ví dụ n=1.000.000, q=100.000:

- Quét trực tiếp mỗi truy vấn có thể cần khoảng 10^11 phép cộng trong trường hợp các đoạn dài gần n.
- Prefix sum cần khoảng 10^6 phép cộng để xây dựng, sau đó khoảng 10^5 phép trừ cho các truy vấn.

Đây là lợi ích của việc **đổi chi phí tiền xử lý và bộ nhớ lấy truy vấn nhanh**.

## 12. Prefix sum là snapshot: điều gì xảy ra khi dữ liệu thay đổi?

Giả sử:

```text
A = [4, -2, 7, 1]
P = [0,  4,  2, 9, 10]
```

Nếu cập nhật A[1] từ -2 thành 3, mọi prefix bắt đầu sau vị trí 1 đều thay đổi:

```text
A mới = [4, 3, 7, 1]
P mới = [0, 4, 7, 14, 15]
```

Cụ thể:

- P[0] và P[1] không đổi.
- P[2], P[3], P[4] đều tăng 5.

Một cập nhật tại chỉ số i làm thay đổi mọi P[k] với k>i. Do đó:

- Cập nhật trực tiếp một phần tử trong mảng prefix: O(n) trong trường hợp xấu.
- Xây lại toàn bộ prefix: O(n).
- Nếu cập nhật diễn ra thường xuyên, prefix sum tĩnh không còn là lựa chọn phù hợp.

Không được sửa A rồi tiếp tục dùng P cũ như thể chúng vẫn đồng bộ.

## 13. Chọn Prefix Sum, Fenwick Tree hay Segment Tree?

Ba cấu trúc phù hợp với các workload khác nhau:

| Cấu trúc | Xây dựng | Truy vấn tổng đoạn | Cập nhật một phần tử | Khi phù hợp |
|---|---:|---:|---:|---|
| Prefix sum | O(n) | O(1) | O(n) nếu cập nhật chỉ mục prefix | Dữ liệu không đổi, truy vấn nhiều |
| Fenwick tree (BIT) | O(n) hoặc O(n log n) tùy cách dựng | O(log n) | O(log n) | Có cập nhật điểm và truy vấn prefix/range sum |
| Segment tree | O(n) | O(log n) | O(log n) | Có cập nhật và truy vấn đoạn linh hoạt |

Nếu mảng bất biến, prefix sum thường đơn giản và nhanh nhất cho truy vấn tổng. Nếu giá trị thay đổi thường xuyên, Fenwick tree hoặc segment tree cho phép cập nhật mà không phải xây lại toàn bộ mảng tổng.

Không cần dùng segment tree chỉ vì bài toán có “truy vấn đoạn”. Hãy xét xem dữ liệu có thay đổi hay không và có những thao tác nào cần hỗ trợ.

## 14. Prefix sum và tính chất triệt tiêu

Công thức P[r]-P[l] hoạt động vì phép cộng có phép nghịch đảo là phép trừ:

\[
(a_0+\cdots+a_{r-1})-(a_0+\cdots+a_{l-1})
=a_l+\cdots+a_{r-1}.
\]

Tổng quát hơn, cách lấy hiệu hai prefix áp dụng được với những phép gộp có tính kết hợp và có phép nghịch đảo phù hợp (nhóm), ví dụ:

- Tổng số nguyên: nghịch đảo là đổi dấu/trừ.
- Tổng modulo M: nghịch đảo cộng là trừ modulo M.
- XOR bit: XOR một prefix với prefix trước đó sẽ triệt tiêu các bit đã xuất hiện hai lần.

Không thể dùng hai prefix đơn giản để lấy range minimum hoặc range maximum bằng phép “trừ”. min và max không có phép nghịch đảo tương ứng để loại bỏ phần prefix trước l.

Đây là lý do prefix sum giải quyết tốt **range sum**, nhưng không tự động giải quyết mọi loại truy vấn đoạn.

## 15. Prefix XOR: một biến thể gần gũi

Định nghĩa:

\[
X[0]=0,\qquad X[i+1]=X[i]\oplus A[i].
\]

Khi đó:

\[
\boxed{\operatorname{xor}(l,r)=X[r]\oplus X[l].}
\]

Vì a XOR a = 0 và a XOR 0 = a, phần prefix chung tự triệt tiêu.

Ví dụ:

```text
A = [3, 5, 6]
X = [0, 3, 6, 0]

XOR đoạn [1, 3):
X[3] XOR X[1] = 0 XOR 3 = 3
5 XOR 6 = 3
```

Prefix XOR thường được dùng trong bài toán XOR đoạn và maximum subarray XOR. Cần phân biệt XOR với tổng số học; không thể thay phép cộng bằng XOR ở một phần của công thức mà không đổi định nghĩa.

## 16. Ứng dụng: trung bình đoạn và chuẩn hóa theo độ dài

Khi đã có tổng đoạn, trung bình của đoạn không rỗng [l,r) là:

\[
\operatorname{avg}(l,r)=\frac{P[r]-P[l]}{r-l}.
\]

Điều kiện r>l để tránh chia cho 0.

Ví dụ doanh thu trong các ngày [2,5) có tổng 5 và có 3 ngày, nên trung bình là 5/3.

Prefix sum cũng hỗ trợ:

- Tổng số lượt truy cập trong một khoảng thời gian.
- Tổng điểm của các bài thi trong một đoạn câu hỏi.
- Tổng lượng hàng nhập/xuất trong một khoảng chỉ số.
- Tính nhanh tổng của nhiều cửa sổ có độ dài khác nhau.

Nếu cần trung bình có trọng số, có thể lưu thêm prefix của trọng số và prefix của tích value × weight, rồi chia tổng có trọng số cho tổng trọng số đoạn (khi mẫu số khác 0).

## 17. Ứng dụng: tìm đoạn con có tổng bằng K

Prefix sum còn là nền tảng cho bài toán tìm đoạn con có tổng bằng K.

Nếu đoạn con từ l tới trước r có tổng K:

\[
P[r]-P[l]=K
\quad\Longleftrightarrow\quad
P[l]=P[r]-K.
\]

Khi duyệt từng prefix P[r], ta có thể dùng hash map đếm số prefix trước đó bằng P[r]-K. Cách này xử lý được cả phần tử âm, trong khi sliding window dựa trên tổng đơn điệu thường không phù hợp khi có số âm.

Mã giả:

```text
count = 0
frequency = {0: 1}
prefix = 0

for x in A:
    prefix += x
    count += frequency.get(prefix - K, 0)
    frequency[prefix] = frequency.get(prefix, 0) + 1
```

Đây là ứng dụng kết hợp **prefix sum và hash map**; bản thân prefix array vẫn là công cụ trả lời tổng đoạn tĩnh trực tiếp.

## 18. Mở rộng: tổng tiền tố hai chiều

Với ma trận A có n hàng và m cột, có thể xây prefix sum hai chiều:

\[
P[i+1][j+1]
=A[i][j]+P[i][j+1]+P[i+1][j]-P[i][j].
\]

P[i][j] là tổng hình chữ nhật từ góc trên trái tới trước hàng i và cột j.

Tổng hình chữ nhật nửa mở [r1,r2) × [c1,c2):

\[
\boxed{
\begin{aligned}
S={}&P[r2][c2]-P[r1][c2]\\
&-P[r2][c1]+P[r1][c1].
\end{aligned}
}
\]

Phần giao ở góc trên trái bị trừ hai lần nên phải cộng lại một lần. Đây là nguyên lý bao hàm–loại trừ (inclusion-exclusion).

Xây dựng mất O(nm) thời gian và bộ nhớ; mỗi truy vấn hình chữ nhật mất O(1). Đây là mở rộng trực tiếp của prefix sum một chiều, không làm thay đổi nguyên tắc “tính trước để truy vấn bằng các biên”.

## 19. Kiểu số, tràn số và sai số dấu phẩy động

Prefix sum có thể lớn hơn từng phần tử rất nhiều. Ví dụ, một triệu phần tử đều bằng 10^9 có tổng 10^15.

Khi cài đặt, hãy kiểm tra:

- Kiểu số có đủ miền biểu diễn cho tổng tiền tố lớn nhất không?
- Phép cộng trung gian có tràn trước khi được gán sang kiểu rộng hơn không?
- Nếu dùng số thực, sai số tích lũy có chấp nhận được không?

### Số nguyên

Trong Python, int có độ chính xác tùy ý nên không tràn theo giới hạn 32/64 bit thông thường. Trong C/C++/Java hoặc ngôn ngữ có số nguyên độ rộng cố định, cần chọn kiểu đủ rộng (ví dụ int64_t/long khi phù hợp) và kiểm tra giới hạn dữ liệu.

### Số thực

Với số dấu phẩy động, hai prefix lớn gần nhau có thể được trừ để tạo ra một tổng đoạn nhỏ. Hiện tượng triệt tiêu số học có thể làm mất độ chính xác tương đối. Nếu cần độ chính xác tài chính, cân nhắc số nguyên theo đơn vị nhỏ nhất (ví dụ cent/đồng), decimal hoặc kỹ thuật số học phù hợp.

Prefix sum là công thức đúng về mặt đại số; biểu diễn số trong máy có thể tạo sai số riêng.

## 20. Kiểm thử và xác minh kết quả

Một cách kiểm tra đơn giản là so sánh truy vấn prefix sum với phép cộng trực tiếp trên nhiều đoạn:

```python
def build_prefix(values):
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    return prefix


def range_sum(prefix, left, right):
    return prefix[right] - prefix[left]


values = [4, -2, 7, 1, -3, 5]
prefix = build_prefix(values)

for left in range(len(values) + 1):
    for right in range(left, len(values) + 1):
        fast = range_sum(prefix, left, right)
        direct = sum(values[left:right])
        assert fast == direct
```

Những thuộc tính hữu ích để kiểm tra:

1. P[0] == 0.
2. P[i+1] - P[i] == A[i].
3. sum(l,r) == sum(A[l:r]) với mọi biên hợp lệ.
4. sum(l,l) == 0.
5. sum(0,n) == P[n].
6. Với l≤m≤r, sum(l,r) = sum(l,m) + sum(m,r).

Kiểm thử ngẫu nhiên trên mảng có số âm và số dương giúp phát hiện lỗi lệch một đơn vị ở biên.

## 21. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Tạo P chỉ có n phần tử | Không biểu diễn thuận tiện tổng toàn mảng | Dùng n+1 phần tử và P[0]=0 |
| Đặt P[i] là tổng tới A[i] nhưng dùng công thức nửa mở | Lệch một chỉ số | Dùng định nghĩa P[k]=sum(A[0:k]) |
| Dùng P[r]-P[l] cho đoạn đóng [l,r] | Bỏ sót A[r] | Dùng P[r+1]-P[l] |
| Quên P[0]=0 | Phải xử lý riêng đoạn bắt đầu ở đầu mảng | Thêm prefix sentinel bằng 0 |
| Giả định prefix luôn tăng | Sai khi mảng có số âm | Chỉ dựa vào công thức hiệu |
| Dùng prefix cũ sau khi sửa A | Trả tổng không còn đúng | Xây lại hoặc dùng cấu trúc động |
| Nghĩ mọi truy vấn đoạn đều dùng prefix sum | Không xử lý được min/max bằng phép trừ | Chọn cấu trúc theo phép gộp |
| Không kiểm tra l≤r và biên n | Truy cập sai hoặc trả kết quả vô nghĩa | Xác thực hợp đồng chỉ số |
| Chia trung bình cho độ dài đoạn rỗng | Chia cho 0 | Yêu cầu r>l |
| Bỏ qua tràn số | Tổng bị sai dù công thức đúng | Chọn kiểu số đủ rộng |
| Dùng float khi cần chính xác tuyệt đối | Sai số do biểu diễn và triệt tiêu | Dùng số nguyên/decimal phù hợp |
| Xây prefix sum cho chỉ một truy vấn nhỏ | Tiền xử lý có thể không đáng | So sánh tổng workload trước khi chọn |

## 22. Bài tập vận dụng

**Bài 1 — Xây dựng.** Với A = [2, 5, -1, 4], hãy viết mảng P.

**Gợi ý:** P = [0, 2, 7, 6, 10].

**Bài 2 — Truy vấn nửa mở.** Tính tổng [1,4) bằng prefix sum của bài 1.

**Gợi ý:** P[4]-P[1] = 10-2 = 8.

**Bài 3 — Truy vấn đóng.** Tính tổng đoạn đóng [1,3].

**Gợi ý:** Đổi thành [1,4), rồi dùng P[4]-P[1] = 8.

**Bài 4 — Đoạn rỗng.** Vì sao [2,2) luôn có tổng 0?

**Gợi ý:** P[2]-P[2]=0; đây là tổng của tập rỗng.

**Bài 5 — Số âm.** Với A=[5,-8,4,-1], tổng [1,4) là bao nhiêu?

**Gợi ý:** -8+4-1=-5; prefix không cần đơn điệu.

**Bài 6 — Độ phức tạp.** Có n phần tử và q truy vấn tổng đoạn. So sánh cộng trực tiếp với prefix sum.

**Gợi ý:** Trực tiếp tối đa O(qn); prefix O(n+q) thời gian và O(n) bộ nhớ.

**Bài 7 — Cập nhật.** Nếu thay A[i] thêm delta, những prefix nào cần đổi?

**Gợi ý:** Mọi P[k] với k>i tăng delta; cập nhật trực tiếp tốn O(n) trong trường hợp xấu.

**Bài 8 — Chọn cấu trúc.** Dữ liệu có một triệu phần tử và được cập nhật liên tục. Prefix sum tĩnh có còn phù hợp?

**Gợi ý:** Không nếu cần cập nhật hiệu quả; cân nhắc Fenwick tree hoặc segment tree.

**Bài 9 — Triệt tiêu.** Vì sao P[r]-P[l] loại được phần tử trước l?

**Gợi ý:** Hai prefix chứa cùng tổng A[0] tới A[l-1]; phép trừ làm phần chung triệt tiêu.

**Bài 10 — Prefix XOR.** Công thức XOR đoạn [l,r) là gì?

**Gợi ý:** X[r] XOR X[l].

**Bài 11 — Hai chiều.** Vì sao công thức tổng hình chữ nhật phải cộng lại P[r1][c1]?

**Gợi ý:** Vùng góc trên trái bị trừ hai lần trong hai phép trừ nên cần cộng lại một lần.

**Bài 12 — Số học.** Vì sao tổng prefix có thể tràn dù từng phần tử vẫn nằm trong kiểu dữ liệu?

**Gợi ý:** Tổng tích lũy có thể lớn tới n lần độ lớn phần tử; cần kiểu đủ rộng cho tổng.

## 23. Checklist thiết kế truy vấn tổng tĩnh

Trước khi dùng prefix sum, hãy xác định:

1. **Dữ liệu:** mảng có bất biến trong suốt vòng đời chỉ mục không?
2. **Chỉ số:** API dùng [l,r) hay [l,r]?
3. **Sentinel:** có P[0]=0 và n+1 phần tử?
4. **Công thức:** truy vấn dùng P[r]-P[l] đúng quy ước?
5. **Biên:** đoạn rỗng, đầu mảng và cuối mảng có hợp lệ?
6. **Giá trị:** phần tử âm có được xử lý?
7. **Cập nhật:** nếu dữ liệu đổi, prefix được xây lại hay chuyển cấu trúc?
8. **Kiểu số:** tổng tích lũy có thể tràn hoặc mất chính xác?
9. **Workload:** số truy vấn đủ nhiều để tiền xử lý có lợi?
10. **Phép gộp:** có phép nghịch đảo để triệt tiêu prefix chung không?
11. **Mở rộng:** có cần prefix XOR hoặc prefix hai chiều?
12. **Kiểm thử:** có so sánh kết quả nhanh với phép cộng trực tiếp trên các đoạn?

## 24. Tổng kết

**Mảng tổng tiền tố lưu tổng tích lũy từ đầu mảng để biến truy vấn tổng đoạn thành hiệu của hai giá trị đã tính trước.** Với định nghĩa P[0]=0 và P[i+1]=P[i]+A[i], tổng đoạn nửa mở [l,r) là:

\[
\boxed{\operatorname{sum}(l,r)=P[r]-P[l].}
\]

Ta xây dựng prefix trong O(n), dùng O(n) bộ nhớ và trả lời mỗi truy vấn trong O(1). Quy ước nửa mở giúp đoạn rỗng, đoạn đầu mảng và toàn mảng dùng cùng một công thức. Số âm không gây vấn đề vì prefix sum không cần đơn điệu.

Prefix sum là chỉ mục cho **snapshot dữ liệu**. Cập nhật một phần tử làm thay đổi toàn bộ prefix phía sau, nên workload có cập nhật thường xuyên phù hợp hơn với Fenwick tree hoặc segment tree. Hãy xác định quy ước chỉ số, kiểu số và tần suất cập nhật trước khi chọn cấu trúc; khi dữ liệu thật sự tĩnh và cần nhiều truy vấn tổng, prefix sum là giải pháp đơn giản với truy vấn rất nhanh.
