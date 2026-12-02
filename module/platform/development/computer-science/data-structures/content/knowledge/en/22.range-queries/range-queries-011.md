# Cây đoạn (segment tree) và phân chia miền chỉ số

> **Chương:** Truy vấn đoạn
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Segment tree lưu kết quả tổng hợp trên các khoảng liên tiếp của mảng. Mỗi nút đại diện cho đoạn nửa mở `[l,r)`. Nút trong chia đoạn thành hai con không giao nhau; nút lá đại diện một phần tử. Ta chia miền gốc `[0,n)`, giữ bất biến hai con ghép đúng bằng đoạn cha, rồi dùng các nút phủ hoàn toàn để trả lời truy vấn.

## 1. Quy ước miền

Cho mảng `A[0..n-1]`. Nút đại diện `[l,r)` với `0≤l<r≤n` và lưu aggregate của các phần tử `A[l],...,A[r-1]`. Độ dài đoạn là `r-l`; nút lá `i` đại diện `[i,i+1)`. Đoạn rỗng `[l,l)` là đầu vào truy vấn hợp lệ nhưng không phải nút cây.

## 2. Chia đôi đoạn

Chọn midpoint:

\[
m=l+\lfloor(r-l)/2\rfloor.
\]

Hai con là `[l,m)` và `[m,r)`. Khi `r-l=1`, dừng ở lá.

Hai con không giao nhau vì con trái không lấy `m`, con phải bắt đầu tại `m`. Hợp của chúng đúng bằng đoạn cha:

\[
[l,r)=[l,m)\;\dot\cup\;[m,r).
\]

Với `n=5`, cây đệ quy chia `[0,5)` thành `[0,2)` và `[2,5)`, sau đó tiếp tục chia cho tới năm lá. Không cần padding để dựng cây đệ quy.

## 3. Bất biến nút

Nút `v` đại diện `[l,r)` phải thỏa:

1. Giá trị nút là aggregate của mọi phần tử trong đoạn.
2. Nếu `r-l=1`, nút là lá và giá trị bằng `A[l]`.
3. Nếu `r-l>1`, hai con đại diện `[l,m)` và `[m,r)`.
4. Giá trị cha là phép kết hợp kết quả trái rồi phải.

Với `n>0`, cây có `n` lá, `n-1` nút trong và `2n-1` nút tổng cộng. Độ cao là `O(log n)`.

## 4. Truy vấn

Với truy vấn `[ql,qr)`, xét nút `[l,r)`:

- Không giao nếu `qr≤l` hoặc `r≤ql`.
- Phủ hoàn toàn nếu `ql≤l` và `r≤qr`.
- Còn lại là giao một phần, cần đi xuống hai con.

Các nút phủ hoàn toàn tạo thành các đoạn rời nhau, hợp đúng bằng truy vấn; tập các nút này gọi là **nút phủ chuẩn tắc** (*canonical cover*). Ở mỗi mức chỉ có tối đa hai nhánh giao một phần theo hai biên, nên truy vấn thăm `O(log n)` nút. Đoạn rỗng trả identity của phép tổng hợp.

### 4.1. Ví dụ truy vấn trên một cây nhỏ

Cho mảng `[2,1,3,5]`. Cây tổng có gốc `[0,4)` lưu 11; hai con `[0,2)` và `[2,4)` lần lượt lưu 3 và 8. Các lá lưu 2, 1, 3 và 5 theo thứ tự.

Truy vấn `[1,4)` không thể dùng nguyên gốc vì gốc còn chứa phần tử ở chỉ số 0. Ta đi xuống: lấy lá `[1,2)` có giá trị 1, đồng thời lấy trọn nút `[2,4)` có giá trị 8. Kết quả là `1+8=9`.

Nếu truy vấn `[0,4)`, gốc được phủ hoàn toàn nên trả 11 ngay, không cần đi xuống. Nếu truy vấn `[2,2)`, đoạn rỗng trả identity 0.

## 5. Cập nhật điểm

Khi thay `A[i]`, đi từ gốc tới lá `[i,i+1)`, chọn trái nếu `i<m` và phải nếu ngược lại. Ghi giá trị mới ở lá, rồi tính lại các nút tổ tiên khi quay lui. Chỉ một đường đi có độ dài `O(log n)` cần cập nhật.

## 6. Python: cây tổng đệ quy

```python
class SumSegmentTree:
    def __init__(self, values):
        self.n = len(values)
        self.tree = [0] * (4 * max(1, self.n))
        if self.n:
            self._build(1, 0, self.n, values)

    def _build(self, node, left, right, values):
        if right - left == 1:
            self.tree[node] = values[left]
            return
        mid = left + (right - left) // 2
        self._build(node * 2, left, mid, values)
        self._build(node * 2 + 1, mid, right, values)
        self.tree[node] = self.tree[node * 2] + self.tree[node * 2 + 1]

    def range_sum(self, ql, qr):
        if not (0 <= ql <= qr <= self.n):
            raise IndexError("invalid range")
        if ql == qr:
            return 0
        return self._query(1, 0, self.n, ql, qr)

    def _query(self, node, left, right, ql, qr):
        if qr <= left or right <= ql:
            return 0
        if ql <= left and right <= qr:
            return self.tree[node]
        mid = left + (right - left) // 2
        return (
            self._query(node * 2, left, mid, ql, qr)
            + self._query(node * 2 + 1, mid, right, ql, qr)
        )

    def set_value(self, index, value):
        if not 0 <= index < self.n:
            raise IndexError("point index out of bounds")
        self._set_value(1, 0, self.n, index, value)

    def _set_value(self, node, left, right, index, value):
        if right - left == 1:
            self.tree[node] = value
            return
        mid = left + (right - left) // 2
        if index < mid:
            self._set_value(node * 2, left, mid, index, value)
        else:
            self._set_value(node * 2 + 1, mid, right, index, value)
        self.tree[node] = self.tree[node * 2] + self.tree[node * 2 + 1]


tree = SumSegmentTree([2, 1, 3, 5])
assert tree.range_sum(1, 4) == 9
tree.set_value(2, 10)
assert tree.range_sum(1, 4) == 16
assert SumSegmentTree([]).range_sum(0, 0) == 0
```

## 7. Cài đặt C++: cây đoạn tổng

Ví dụ C++17 dưới đây giữ cùng quy ước nửa mở. Constructor xử lý riêng mảng rỗng; hàm truy vấn xác nhận biên trước khi đi vào cây.

```cpp
#include <cstddef>
#include <stdexcept>
#include <vector>

class SumSegmentTree {
public:
    explicit SumSegmentTree(const std::vector<long long>& values)
        : n_(values.size()),
          tree_(4 * (values.empty() ? 1 : values.size()), 0) {
        if (n_ > 0) {
            build(1, 0, n_, values);
        }
    }

    long long range_sum(std::size_t left, std::size_t right) const {
        check_range(left, right);
        if (left == right) {
            return 0;
        }
        return query(1, 0, n_, left, right);
    }

    void set_value(std::size_t index, long long value) {
        if (index >= n_) {
            throw std::out_of_range("point index out of bounds");
        }
        update(1, 0, n_, index, value);
    }

private:
    std::size_t n_;
    std::vector<long long> tree_;

    void check_range(std::size_t left, std::size_t right) const {
        if (left > right || right > n_) {
            throw std::out_of_range("invalid half-open range");
        }
    }

    void build(std::size_t node, std::size_t left,
               std::size_t right,
               const std::vector<long long>& values) {
        if (right - left == 1) {
            tree_[node] = values[left];
            return;
        }

        const std::size_t mid = left + (right - left) / 2;
        build(node * 2, left, mid, values);
        build(node * 2 + 1, mid, right, values);
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }

    long long query(std::size_t node, std::size_t seg_left,
                    std::size_t seg_right, std::size_t ql,
                    std::size_t qr) const {
        if (qr <= seg_left || seg_right <= ql) {
            return 0;
        }
        if (ql <= seg_left && seg_right <= qr) {
            return tree_[node];
        }

        const std::size_t mid =
            seg_left + (seg_right - seg_left) / 2;
        const long long left_value =
            query(node * 2, seg_left, mid, ql, qr);
        const long long right_value =
            query(node * 2 + 1, mid, seg_right, ql, qr);
        return left_value + right_value;
    }

    void update(std::size_t node, std::size_t left,
                std::size_t right, std::size_t index,
                long long value) {
        if (right - left == 1) {
            tree_[node] = value;
            return;
        }

        const std::size_t mid = left + (right - left) / 2;
        if (index < mid) {
            update(node * 2, left, mid, index, value);
        } else {
            update(node * 2 + 1, mid, right, index, value);
        }
        tree_[node] = tree_[node * 2] + tree_[node * 2 + 1];
    }
};
```

Vì tham số dùng `std::size_t`, API này không nhận trực tiếp biên âm. Nếu đầu vào là số nguyên có dấu, cần kiểm tra số âm trước khi chuyển sang unsigned. Kiểu `long long` cũng vẫn có giới hạn; ứng dụng phải bảo đảm tổng không vượt miền biểu diễn.

## 8. Độ phức tạp và cách lưu

| Thao tác | Chi phí |
|---|---:|
| Build | `O(n)` |
| Range query | `O(log n)` |
| Point update | `O(log n)` |
| Bộ nhớ | `O(n)` |

Cây đệ quy có đúng `2n-1` nút; mảng heap-index thường cấp phát `4n` ô để có cận đơn giản khi `n` không là lũy thừa của 2.

Một layout iterative thường chọn `S` là lũy thừa 2 nhỏ nhất không nhỏ hơn `n`, đặt lá ở `[S,2S)` và điền identity vào các lá padding. Chỉ `n` lá đầu là dữ liệu thật; API vẫn phải validate theo `[0,n)`.

Với phép kết hợp không giao hoán, truy vấn iterative cần hai accumulator: ghép đoạn bên trái vào cuối accumulator trái; ghép đoạn bên phải vào đầu accumulator phải; cuối cùng ghép trái với phải để giữ thứ tự.

## 9. Lỗi thường gặp

- Chia con trái `[l,m]` và con phải `[m+1,r)` làm sai biên.
- Dùng midpoint `(l+r)/2` có thể tràn; dùng `l+(r-l)/2`.
- Trả aggregate của nút chỉ giao một phần với truy vấn sẽ lấy thừa dữ liệu.
- Quên tính lại tổ tiên sau cập nhật làm giá trị cây lỗi thời.
- Truy vấn vào lá padding mở rộng sai miền dữ liệu.
- Dùng identity 0 cho min/max có thể trả kết quả sai trên đoạn rỗng.

## 10. Bài tập tự luyện

1. Với `n=9`, miền gốc là gì? Hai con đầu tiên khi chia là gì?
   *Gợi ý:* `[0,9)`; midpoint 4, hai con `[0,4)` và `[4,9)`.
2. Chứng minh hai con `[l,m)` và `[m,r)` không giao nhau.
   *Gợi ý:* Mọi chỉ số ở con trái nhỏ hơn m; mọi chỉ số ở con phải lớn hơn hoặc bằng m.
3. Cây có 13 lá có tổng cộng bao nhiêu nút?
   *Gợi ý:* `2n-1=25`.
4. Nút `[2,5)` có được dùng trực tiếp cho truy vấn `[1,6)` không?
   *Gợi ý:* Có, vì nút được phủ hoàn toàn.
5. Nút `[0,4)` có được dùng trực tiếp cho truy vấn `[1,3)` không?
   *Gợi ý:* Không, cần đi xuống.
6. Truy vấn `[3,3)` của cây tổng trả gì?
   *Gợi ý:* Identity 0.
7. Khi cập nhật `A[6]`, những nút nào được tính lại?
   *Gợi ý:* Lá chứa 6 và các tổ tiên tới gốc.
8. Với `n=6`, layout iterative cần `S` bằng bao nhiêu và có bao nhiêu lá đệm?
   *Gợi ý:* `S=8`, hai lá đệm.
9. Vì sao truy vấn không giao hoán cần giữ thứ tự trái-phải?
   *Gợi ý:* Nối chuỗi hoặc ghép ma trận phụ thuộc thứ tự.
10. Khi nào prefix sum thích hợp hơn segment tree?
    *Gợi ý:* Mảng tĩnh, nhiều truy vấn tổng, không cập nhật.
11. Vì sao mảng `4n` ô thường đủ cho cây đệ quy?
    *Gợi ý:* Đây là cận cấp phát đơn giản cho heap-index tree với kích thước không hoàn hảo.
12. Nêu cách kiểm tra kết quả cây sau nhiều cập nhật.
    *Gợi ý:* So sánh truy vấn ngẫu nhiên với phép quét trên mảng tham chiếu.

---

## 11. Chứng minh tính đúng của build, query và update

### 11.1. Build tạo đúng aggregate cho mỗi nút

Chứng minh quy nạp theo độ dài đoạn:

- **Cơ sở:** nếu `r-l=1`, nút lưu `A[l]`, đúng aggregate của đoạn chỉ có một phần tử.
- **Bước quy nạp:** giả sử hai cây con lưu đúng aggregate cho `[l,m)` và `[m,r)`. Hai đoạn rời nhau và hợp đúng bằng `[l,r)`. Kết hợp hai giá trị con theo đúng thứ tự sẽ cho aggregate chính xác của đoạn cha.

Do đó mọi nút sau build đều lưu đúng giá trị.

### 11.2. Query trả đúng kết quả trên đoạn yêu cầu

Trong quá trình query:

- Nút không giao bị bỏ qua nên không đưa phần tử ngoài truy vấn vào kết quả.
- Nút được phủ hoàn toàn đóng góp aggregate của chính đoạn nút.
- Nút giao một phần được chia tiếp thành hai con, không bỏ sót và không đếm lặp vì hai con tạo thành phân hoạch rời nhau.

Cuối quá trình, các nút phủ được chọn là những đoạn rời nhau có hợp đúng bằng truy vấn. Ghép aggregate của chúng theo thứ tự trái sang phải sẽ cho kết quả truy vấn.

### 11.3. Point update giữ bất biến

Một cập nhật điểm chỉ thay đổi đúng một lá. Sau khi ghi giá trị mới, mỗi nút tổ tiên được tính lại từ hai con đã đúng. Các nút không nằm trên đường từ lá tới gốc đại diện các đoạn không chứa chỉ số cập nhật, nên giá trị của chúng vẫn đúng.

Vì vậy, sau cập nhật, bất biến aggregate của mọi nút tiếp tục được giữ.

## 12. Layout iterative và padding

Một layout iterative thường chọn `S` là lũy thừa nhỏ nhất của 2 sao cho `S≥n`. Các lá nằm ở vùng `[S,2S)`:

- Lá `S+i` lưu `A[i]` nếu `0≤i<n`.
- Các lá còn lại lưu identity.
- Nút cha của `v` nằm ở `v//2`; hai con là `2v` và `2v+1`.

Ví dụ `n=5` thì `S=8`. Ba lá cuối là padding và không đại diện cho phần tử thật. Với phép tổng, chúng lưu 0; với phép min, chúng lưu +∞ hoặc một biểu diễn identity phù hợp.

### 12.1. Truy vấn lặp và thứ tự kết hợp

Khi xử lý đoạn trên layout iterative, có thể chọn các nút phủ bằng cách nâng hai biên lên cha. Nếu phép kết hợp giao hoán như tổng, một biến kết quả là đủ. Nếu phép kết hợp không giao hoán, dùng hai bộ tích lũy:

Trước vòng lặp, dịch hai biên sang vùng lá bằng cách cộng `S`: `left += S`, `right += S`. Biên phải vẫn là biên loại trừ. Nếu đoạn rỗng, trả identity ngay.

```text
left_result = IDENTITY
right_result = IDENTITY

while left < right:
    if left % 2 == 1:
        left_result = combine(left_result, tree[left])
        left += 1

    if right % 2 == 1:
        right -= 1
        right_result = combine(tree[right], right_result)

    left //= 2
    right //= 2

return combine(left_result, right_result)
```

Đoạn lấy từ phía trái được nối vào cuối kết quả trái. Đoạn lấy từ phía phải được đặt vào đầu kết quả phải vì thứ tự lấy nút có thể ngược với thứ tự dữ liệu. Cuối cùng ghép kết quả trái trước kết quả phải.

### 12.2. Padding không mở rộng miền dữ liệu

Mặc dù cây iterative có `S` lá, API vẫn chỉ nhận truy vấn thỏa `0≤l≤r≤n`. Không được truy vấn tới `S` chỉ vì mảng cây có đệm. Identity ở các lá đệm bảo vệ phép tổng hợp, không biến các lá đó thành phần tử thật.

## 13. Chọn cách cài đặt theo workload

| Nhu cầu | Cách phù hợp | Lý do |
|---|---|---|
| Muốn hiểu rõ phân hoạch và dễ gỡ lỗi | Cây đệ quy lưu khoảng | Biên mỗi node hiển thị trực tiếp |
| Muốn code gọn, chỉ số con tính bằng phép nhân | Cây đệ quy trên mảng `4n` | Không cần node object |
| Muốn vòng lặp, không dùng đệ quy | Layout iterative | Lưu gọn trong mảng phẳng |
| Mảng có n không là lũy thừa 2 | Cây đệ quy hoặc iterative padding | Cả hai đều xử lý được nếu giới hạn API theo n |
| Phép kết hợp không giao hoán | Recursive hoặc iterative hai accumulator | Bảo toàn thứ tự trái-phải |

Cây đệ quy chia trực tiếp `[0,n)` nên có đúng `n` lá và `2n-1` nút logic. Layout iterative dễ tính chỉ số nhưng cần đệm tới `S`; vì `n≤S<2n` với `n>1`, bộ nhớ vẫn là `O(n)`.

---

**Điểm cần nắm:** Segment tree phân hoạch miền chỉ số gốc `[0,n)` thành các đoạn nửa mở. Nút `[l,r)` có hai con `[l,m)` và `[m,r)`, không giao nhau và hợp đúng bằng đoạn cha; khi `r-l=1`, nút là lá. Truy vấn `[ql,qr)` ghép các nút được phủ hoàn toàn, bỏ nút không giao và đi xuống khi giao một phần. Build mất `O(n)`, range query và point update mất `O(log n)`, bộ nhớ `O(n)`. Mảng không cần có kích thước lũy thừa của 2; chỉ layout iterative mới thường đệm tới lũy thừa 2. Giữ một quy ước biên, identity và thứ tự kết hợp nhất quán trong mọi thao tác để tránh bỏ sót hoặc đếm lặp phần tử.
