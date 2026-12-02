# Vì sao tăng dung lượng từng đơn vị có thể gây chi phí bậc hai

Trong chương **Mảng động** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta biết rằng một mảng có thể tăng số phần tử khi chương trình chạy. Tuy nhiên, **có thể tăng kích thước** không đồng nghĩa với **tăng kích thước hiệu quả**. Nếu cứ hết chỗ lại cấp phát một vùng nhớ chỉ lớn hơn đúng một ô, rồi chép toàn bộ phần tử cũ sang, việc thêm liên tiếp `n` phần tử có thể tốn **Θ(n²)** thời gian, dù mỗi lần chỉ thêm một phần tử.

Bài này giải thích chính xác cơ chế gây chi phí bậc hai, chứng minh bằng phép đếm thao tác, phân biệt chi phí của *một lần thêm* với *toàn bộ chuỗi thêm*, và lý giải vì sao những mảng động thực tế thường tăng **sức chứa (capacity)** theo hệ số hoặc một chiến lược có mức tăng đủ lớn. Đây cũng là nền tảng để phân tích bộ nhớ, bất biến và chi phí khấu hao của các cấu trúc dùng mảng như stack, queue, heap; đồng thời giúp so sánh với danh sách liên kết, bảng băm, cây và đồ thị.

## 1. Ba khái niệm cần phân biệt: size, capacity và buffer

Một mảng động thường được cài đặt bằng một **vùng lưu trữ liên tiếp** (buffer) có khả năng chứa nhiều ô hơn số phần tử đang sử dụng.

- **`size` / `length`:** số phần tử đang thuộc dãy về mặt logic.
- **`capacity`:** số ô trong buffer có thể chứa phần tử mà chưa cần mở rộng.
- **Buffer:** vùng lưu trữ hiện tại. Khi không còn ô trống, cài đặt có thể xin buffer mới, chuyển phần tử đang tồn tại và bỏ buffer cũ.

Bất biến cơ bản là:

```text
0 <= size <= capacity

Các vị trí [0, size) chứa những phần tử logic.
Các vị trí [size, capacity) là các ô dự phòng.
```

Ví dụ:

```text
size = 3, capacity = 5

Chỉ số:        0     1     2     3     4
Buffer:      [ A ] [ B ] [ C ] [ - ] [ - ]
               └──── 3 phần tử ────┘
                                   └─ 2 ô dự phòng
```

Khi thêm `D`, chỉ cần ghi vào ô số 3 rồi tăng `size`. Nếu sau này `size == capacity` và cần thêm phần tử nữa, mảng không thể ghi vượt vùng nhớ đã cấp phát. Nó phải dùng một cơ chế mở rộng.

Mảng động vẫn hỗ trợ đọc/ghi theo chỉ số trong **O(1)** trên mô hình truy cập ngẫu nhiên. Chính sách tăng capacity chủ yếu quyết định chi phí của những lần **thêm phần tử khi hết chỗ** và lượng bộ nhớ dự phòng.

### 1.1. Quy trình mở rộng bằng sao chép

Trong mô hình thường dùng để phân tích thuật toán, khi mảng đầy:

1. Chọn `new_capacity > capacity`.
2. Cấp phát buffer mới có `new_capacity` ô.
3. Chép `size` phần tử đang có từ buffer cũ sang buffer mới.
4. Chuyển tham chiếu quản lý sang buffer mới, sau đó giải phóng buffer cũ khi thích hợp.
5. Ghi phần tử mới vào vị trí cuối, tăng `size`.

Nếu trước lúc thêm có `k` phần tử và việc mở rộng buộc phải chép tất cả, riêng bước 3 đã tốn **Θ(k)** thao tác. Bước cấp phát/khởi tạo bộ nhớ cũng có chi phí của nó, nhưng để chứng minh hiện tượng bậc hai, chỉ cần đếm **số phần tử cũ bị chép**.

**Điều kiện quan trọng của kết luận:** phân tích Θ(n²) dưới đây áp dụng cho chính sách “capacity tăng đúng một đơn vị” **kết hợp với** việc những lần mở rộng phải tạo vùng lưu trữ mới và chuyển dữ liệu cũ. Một bộ cấp phát có thể mở rộng vùng nhớ tại chỗ trong một số lần, nên không phải mọi chương trình dùng phép yêu cầu thêm một ô đều nhất thiết thực hiện số lần sao chép như mô hình này. Thuật toán không được *bảo đảm* nhanh nếu phụ thuộc vào may mắn mở rộng tại chỗ.

## 2. Tăng capacity đúng một ô: chuyện gì xảy ra?

Giả sử khởi đầu `size = 0`, `capacity = 0`. Mỗi khi cần chỗ, ta tăng capacity đúng **1**:

```text
if size == capacity:
    new_capacity = capacity + 1
    allocate(new_capacity)
    copy_all(size elements)
append(value)
```

Khi không có vùng dự phòng, mỗi lần thêm đều phải cấp phát lại. Lần thêm thứ `i`, tính từ `i = 1`, gặp mảng có `i - 1` phần tử cũ và buộc phải chép `i - 1` phần tử.

| Lần thêm | `size` trước khi thêm | `capacity` mới | Phần tử cũ phải chép | Tổng số bản chép đã thực hiện |
|---:|---:|---:|---:|---:|
| 1 | 0 | 1 | 0 | 0 |
| 2 | 1 | 2 | 1 | 1 |
| 3 | 2 | 3 | 2 | 3 |
| 4 | 3 | 4 | 3 | 6 |
| 5 | 4 | 5 | 4 | 10 |
| 6 | 5 | 6 | 5 | 15 |
| ... | ... | ... | ... | ... |
| `n` | `n - 1` | `n` | `n - 1` | `0 + 1 + ... + (n - 1)` |

Có thể hình dung các buffer liên tiếp:

```text
Thêm A:  []                → [ A ]                  chép 0
Thêm B:  [ A ]             → [ A | B ]              chép A
Thêm C:  [ A | B ]         → [ A | B | C ]          chép A, B
Thêm D:  [ A | B | C ]     → [ A | B | C | D ]      chép A, B, C
Thêm E:  [ A | B | C | D ] → [ A | B | C | D | E ]  chép A, B, C, D
```

Không những các phần tử mới phải được ghi vào buffer; những phần tử cũ còn bị dời lại nhiều lần. Phần tử `A` được chép ở mọi lần mở rộng tiếp theo, `B` được chép ở tất cả lần mở rộng sau khi nó đã có mặt, v.v. Số thao tác chép **tích lũy** tăng nhanh dù mỗi lần chỉ thêm đúng một giá trị.

## 3. Chứng minh chi phí Θ(n²)

Gọi `C(n)` là tổng số phần tử **cũ** phải sao chép trong quá trình thêm `n` phần tử từ mảng rỗng.

Với chính sách tăng một ô và buộc chép mảng mỗi lần, ta có:

```text
C(n) = 0 + 1 + 2 + ... + (n - 1)
     = n(n - 1) / 2
     = (n² - n) / 2
     = Θ(n²).
```

Vì sao có công thức đó? Ghép cặp số đầu với số cuối:

```text
0 + 1 + 2 + ... + (n - 2) + (n - 1)
│                                   │
└───────── tổng của cặp = n - 1 ────┘

Mọi cặp đối xứng đều có tổng n - 1.
Lấy tổng các số từ 0 đến n - 1 được n(n - 1)/2.
```

Viết bằng tổng ký hiệu:

\[
C(n) = \sum_{k=0}^{n-1} k = \frac{n(n-1)}{2}.
\]

Với `n` đủ lớn, số hạng `n²` chi phối `n`, nên ta viết **Θ(n²)**: vừa có cận trên O(n²), vừa có cận dưới Ω(n²) đối với mô hình đang xét.

Ngoài `C(n)` lần chép, mỗi lần thêm còn cần ít nhất một lần ghi phần tử mới, tổng là `n` lần ghi. Tổng số lần ghi/chuyển phần tử vì thế là:

```text
W(n) = n + C(n)
     = n + n(n - 1)/2
     = n(n + 1)/2
     = Θ(n²).
```

Ngay cả khi coi việc cấp phát buffer và cập nhật metadata đều có chi phí hằng số, riêng số phần tử phải chép đã đủ để tạo chi phí bậc hai. Nếu cài đặt còn phải khởi tạo toàn bộ buffer mới mỗi lần, tổng công có thể tăng thêm nhưng **bậc tiệm cận vẫn là Θ(n²)** trong mô hình này.

### 3.1. Ví dụ với số cụ thể

| Số phần tử thêm `n` | Số lần chép cũ khi tăng +1: `n(n-1)/2` |
|---:|---:|
| 8 | 28 |
| 16 | 120 |
| 32 | 496 |
| 100 | 4.950 |
| 1.000 | 499.500 |
| 10.000 | 49.995.000 |

Với `n = 10.000`, chỉ để cuối cùng có 10.000 phần tử, cấu trúc đã phải chuyển tổng cộng gần **50 triệu phần tử cũ**. Con số này chưa tính 10.000 lần ghi phần tử mới và overhead của các lần cấp phát.

Khi `n` tăng gần gấp đôi, tổng công sao chép tăng gần **bốn lần** ở quy mô lớn. Đó là dấu hiệu đặc trưng của hành vi bậc hai.

### 3.2. Một lần thêm và một chuỗi thêm không cùng độ phức tạp

Cần phân biệt rõ:

- **Một lần thêm khi còn chỗ:** O(1).
- **Một lần thêm khi đầy, tăng +1 và phải sao chép:** Θ(n) với `n` là số phần tử trước khi thêm.
- **Thêm `n` lần liên tiếp từ rỗng theo chính sách +1:** Θ(n²) tổng thời gian.
- **Chi phí khấu hao trên `n` lần thêm đó:** Θ(n²)/n = **Θ(n)** cho mỗi lần thêm.

Nói “thêm vào mảng động luôn là O(1)” là **sai** nếu chưa nêu chiến lược quản lý capacity. O(1) **khấu hao** thường được chứng minh cho chiến lược tăng **theo hệ số** phù hợp, chứ không tự động đúng cho mọi mảng có thể mở rộng.

## 4. Tăng theo hệ số: vì sao tổng chi phí giảm xuống O(n)?

Một cách phổ biến để tránh sao chép ở **mọi** lần thêm là dành chỗ dự phòng đáng kể khi mảng đầy. Ví dụ:

```text
if size == capacity:
    new_capacity = max(1, 2 * capacity)
    allocate(new_capacity)
    copy_all(size elements)
append(value)
```

Sau khi tăng từ capacity 4 lên 8, mảng có bốn ô dự phòng. Các lần thêm tiếp theo sử dụng chỗ trống mà không cần sao chép; chỉ đến khi đầy 8 ô mới tăng tiếp.

```text
size=0 cap=0  → thêm A → cap=1  [A]
size=1 cap=1  → thêm B → cap=2  [A B]               chép 1
size=2 cap=2  → thêm C → cap=4  [A B C -]           chép 2
size=3 cap=4  → thêm D → cap=4  [A B C D]           chép 0
size=4 cap=4  → thêm E → cap=8  [A B C D E - - -]   chép 4
size=5 cap=8  → thêm F → cap=8  [A B C D E F - -]   chép 0
```

Các thời điểm phải sao chép phần tử cũ xuất hiện khi capacity trước mở rộng lần lượt là:

```text
1, 2, 4, 8, 16, 32, ...
```

Gọi `C₂(n)` là tổng số phần tử cũ được chép sau khi thêm `n` phần tử từ rỗng, với capacity ban đầu là 0 và lần đầu tăng lên 1. Khi đó:

```text
C₂(n) = 1 + 2 + 4 + ... + lũy thừa 2 lớn nhất < n

       < 2n          (với n >= 1).
```

Lý do: tổng các lũy thừa của 2 tạo thành cấp số nhân:

\[
1 + 2 + 4 + \cdots + 2^m = 2^{m+1} - 1.
\]

Nếu `2^m` là lần mở rộng cuối trước khi chứa đủ `n` phần tử, thì `2^m < n` và:

```text
C₂(n) = 2^(m+1) - 1
      < 2n.
```

Đặc biệt, **số phần tử chép có cận O(n)**. Cộng với `n` lần ghi phần tử mới, tổng công để thêm `n` phần tử là **Θ(n)** trong mô hình đang xét. Chi phí **khấu hao của `append` là Θ(1) cho mỗi lần thêm**.

Đây không phải kết luận rằng mọi lần thêm đều mất O(1). Một lần thêm lúc capacity đang là 1.024 có thể phải chép 1.024 phần tử sang buffer mới. Điều được bảo đảm bằng phép phân tích trên là **những lần chậm như vậy đủ thưa**, nên tổng chi phí trên một chuỗi dài chỉ tăng tuyến tính.

### 4.1. So sánh trực quan số phần tử phải chép

| Số phần tử thêm | Tăng capacity +1 | Tăng capacity ×2 |
|---:|---:|---:|
| 8 | 28 | 7 |
| 16 | 120 | 15 |
| 32 | 496 | 31 |
| 100 | 4.950 | 127 |
| 1.000 | 499.500 | 1.023 |
| 10.000 | 49.995.000 | 16.383 |

Các con số ở cột ×2 giả định bắt đầu từ capacity 0, lần tăng đầu đặt capacity thành 1, mỗi lần tiếp theo nhân đôi, và mọi lần đổi buffer đều chép phần tử cũ. Chẳng hạn để chứa 100 phần tử, ta đã mở rộng tại các mốc 1, 2, 4, ..., 64; tổng phần tử cũ phải sao chép là 127.

**Không phải tăng ×2 là lựa chọn bắt buộc.** Nhiều cài đặt dùng hệ số khác hoặc chiến lược hỗn hợp. Điều làm tổng sao chép còn O(n) là những lần mở rộng tạo ra đủ dung lượng dự phòng để số lần sao chép đắt đỏ không xuất hiện quá thường xuyên.

## 5. Chứng minh khấu hao bằng phương pháp tổng hợp

**Phân tích khấu hao (amortized analysis)** xét toàn bộ một chuỗi thao tác, rồi phân bổ tổng chi phí cho từng thao tác. Đây là lập luận tiệm cận, **không phải** thống kê trung bình theo dữ liệu ngẫu nhiên.

Với tăng capacity gấp đôi:

1. Mỗi lần `append` thực sự ghi một phần tử mới: tổng `n` lần ghi.
2. Các lần tăng buffer chép `1 + 2 + 4 + ...` phần tử cũ: tổng `< 2n` lần chép.
3. Tổng số công thuộc mô hình là `< 3n`, tức O(n).
4. Chia cho `n` lần `append`: O(1) khấu hao.

Công thức tóm tắt:

```text
T(n appends)
  = O(n new writes) + O(total copied elements)
  = O(n) + O(n)
  = O(n)

Amortized cost per append
  = O(n) / n
  = O(1).
```

Với chính sách tăng +1:

```text
T(n appends)
  = O(n new writes) + Θ(n² copies)
  = Θ(n²)

Amortized cost per append
  = Θ(n²) / n
  = Θ(n).
```

Không cần giả định các phần tử có phân bố xác suất đặc biệt để có kết quả khấu hao. Việc thêm những phần tử nào không thay đổi dãy capacity do chính sách chọn.

### 5.1. Nếu mỗi lần tăng thêm hằng số `k > 1` thì sao?

Giả sử capacity tăng thêm **5 ô** mỗi lần đầy:

```text
capacity: 0, 5, 10, 15, 20, ...
```

Số lần mở rộng giảm khoảng năm lần so với tăng +1, nhưng mỗi lần vẫn phải chép một số phần tử tỷ lệ với kích thước hiện tại. Nếu cần chứa `n` phần tử, tổng số lần chép xấp xỉ:

```text
5 + 10 + 15 + ... + gần n.
```

Đó vẫn là tổng một cấp số cộng. Với `k` cố định, tổng công sao chép tăng theo **Θ(n²/k) = Θ(n²)** khi `n` tăng. Tăng thêm 5, 10 hay 100 ô một lần có thể cải thiện hệ số hằng trong thời gian thực tế, nhưng **không đổi bậc tăng trưởng** nếu độ lớn bước tăng luôn là một hằng số độc lập với `n`.

### 5.2. Nếu tăng theo hệ số `g > 1` thì sao?

Giả sử mỗi lần đầy, capacity được tăng xấp xỉ `g` lần với `g` cố định lớn hơn 1, có quy tắc làm tròn bảo đảm tăng ít nhất một ô. Các mốc capacity tạo thành một dãy có tốc độ tăng hình học. Tổng kích thước các buffer cũ phải chép bị chặn bởi một bội số hằng của kích thước cuối, nên **O(n)** cho `n` lần thêm từ rỗng, trong mô hình tăng hợp lý.

Hệ số `g` ảnh hưởng đến đánh đổi:

- `g` gần 1: ít ô dự phòng hơn nhưng thường xuyên mở rộng hơn, với hằng số sao chép có thể lớn.
- `g` lớn: ít lần mở rộng hơn, nhưng có thể giữ nhiều bộ nhớ chưa sử dụng hơn.
- Bất kỳ hệ số cố định `g > 1` nào, nếu thực hiện đúng chiến lược hình học, đều có thể hỗ trợ **O(1) khấu hao** cho việc thêm cuối.

Không nên đồng nhất **độ phức tạp giống nhau** với **hiệu suất thực tế bằng nhau**. Hai chính sách đều O(1) khấu hao vẫn khác về băng thông bộ nhớ, số lần cấp phát và bộ nhớ dư.

## 6. Mô phỏng bằng Python: đo số phần tử được sao chép

Ta có thể tự cài một mảng động nhỏ để **kiểm soát chính sách tăng** và đếm số bản chép. Python `list` đã có cơ chế quản lý bộ nhớ riêng; ví dụ sau cố ý tạo buffer mới ở mỗi lần mở rộng để minh họa thuật toán, **không mô phỏng chính xác chiến lược capacity của `list` Python**.

```python
class MeasuredArray:
    def __init__(self, growth: str):
        if growth not in ("one", "double"):
            raise ValueError("growth phải là 'one' hoặc 'double'")
        self.growth = growth
        self._buffer = []
        self.size = 0
        self.capacity = 0
        self.copied = 0
        self.reallocations = 0

    def append(self, value):
        if self.size == self.capacity:
            if self.growth == "one":
                new_capacity = self.capacity + 1
            else:
                new_capacity = max(1, self.capacity * 2)

            new_buffer = [None] * new_capacity
            for i in range(self.size):
                new_buffer[i] = self._buffer[i]
                self.copied += 1

            self._buffer = new_buffer
            self.capacity = new_capacity
            self.reallocations += 1

        self._buffer[self.size] = value
        self.size += 1

    def values(self):
        return self._buffer[:self.size]


def simulate(n: int, growth: str):
    arr = MeasuredArray(growth)
    for value in range(n):
        arr.append(value)
    assert arr.values() == list(range(n))
    return arr


for n in (8, 16, 32):
    one = simulate(n, "one")
    double = simulate(n, "double")
    print(
        n,
        "copies:", one.copied, double.copied,
        "reallocations:", one.reallocations, double.reallocations,
    )
```

Kết quả dự kiến:

```text
8 copies: 28 7 reallocations: 8 4
16 copies: 120 15 reallocations: 16 5
32 copies: 496 31 reallocations: 32 6
```

Với chính sách +1, cấp phát lại xảy ra sau **mỗi** lần thêm. Với ×2, số lần cấp phát lại khi thêm `n >= 1` phần tử chỉ xấp xỉ `1 + log₂(n)`. Việc đếm này giúp trực tiếp nhìn thấy hai điều khác nhau: **số lần cấp phát** và **tổng khối lượng phần tử bị chép**.

**Chi tiết về phép đo:** chương trình này đếm phần tử được chuyển, không đo thời gian đồng hồ. Thời gian Python còn phụ thuộc trình thông dịch, allocator, bộ nhớ đệm và chi phí khởi tạo `[None] * new_capacity`. Mô hình đếm thao tác thích hợp để giải thích độ phức tạp; benchmark thực tế phải đo với đầu vào và môi trường đại diện.

## 7. Bảng so sánh các chiến lược quản lý capacity

Giả sử thêm `n` phần tử từ rỗng, mỗi lần mở rộng phải chép toàn bộ phần tử cũ và phần tử được chép/ghi có chi phí hằng số.

| Chiến lược | Tổng số phần tử cũ phải chép | Chi phí khấu hao mỗi lần thêm | Bộ nhớ trống thường gặp |
|---|---:|---:|---|
| Tăng capacity **+1** khi đầy | Θ(n²) | Θ(n) | Gần như không còn ô trống ngay sau lần thêm. |
| Tăng capacity **+k** với `k` cố định | Θ(n²), hệ số phụ thuộc `k` | Θ(n) | Tối đa gần `k - 1` ô trước lần mở rộng kế tiếp. |
| Tăng capacity **×2** khi đầy | O(n) | O(1) | Có thể còn nhiều ô dự phòng; capacity dưới khoảng gấp đôi size khi size dương. |
| Tăng **×g**, `g > 1` cố định | O(n) | O(1) | Capacity lớn hơn size theo một tỷ lệ phụ thuộc `g`. |
| **Cấp phát đủ `n` ô từ đầu** khi biết chính xác `n` | Không cần chép lại do mở rộng trong `n` lần thêm | O(1) cho bước ghi mỗi phần tử, sau chi phí chuẩn bị | Không cần dư nếu `n` là đúng số phần tử cuối; cần biết quy mô trước. |

Ở hàng cuối, chi phí **cấp phát/khởi tạo vùng chứa ban đầu** phải được tính vào tổng công xây dựng: nếu khởi tạo `n` ô thì thường mất O(n), còn bước ghi `n` giá trị mất O(n). Vì vậy tổng vẫn là Θ(n) trong mô hình thông thường, dù không có thao tác sao chép lại phần tử cũ.

Ở hai hàng tăng theo hệ số, **một lần mở rộng** vẫn có thể tốn Θ(n) thời gian và cần buffer mới Θ(n) ô. Bảng mô tả **tổng chuỗi thao tác** và chi phí khấu hao, không khẳng định mọi lần chèn đều nhanh như nhau.

## 8. Đánh đổi bộ nhớ: ít ô dư nhưng nhiều lần chuyển

Một phản biện dễ hiểu đối với tăng gấp đôi là: “Tại sao phải giữ các ô chưa dùng, trong khi có thể thêm đúng một ô và không lãng phí capacity?”

Câu trả lời nằm ở việc phải tối ưu **cả thời gian lẫn bộ nhớ**, và xét cả **bộ nhớ đỉnh** khi mở rộng.

### 8.1. Mỗi chính sách dùng bộ nhớ dự phòng ra sao?

Với tăng +1 từ rỗng, ngay sau khi thêm, thường có `capacity = size`, tức không còn ô trống. Điều này giảm **phần bộ nhớ dự phòng đang giữ ở trạng thái ổn định** nhưng phải trả giá bằng việc cấp phát/chuyển dữ liệu gần như liên tục.

Với tăng ×2, khi mảng vừa đầy tại `capacity = c` rồi thêm phần tử thứ `c + 1`, capacity mới là `2c`. Phần lớn các ô mới có thể đang trống:

```text
Trước mở rộng:       size=8, capacity=8
                      [x x x x x x x x]

Sau thêm phần tử 9: size=9, capacity=16
                      [x x x x x x x x x - - - - - - -]
                                        7 ô dự phòng
```

Bộ nhớ của buffer vẫn là **O(n)** nếu capacity tăng theo hệ số cố định và `n` là số phần tử hiện có. Trong chiến lược ×2 xuất phát từ 1 và chỉ tăng khi đầy, capacity cho `n >= 1` là lũy thừa 2 nhỏ nhất không nhỏ hơn `n`, nên:

```text
n <= capacity < 2n      (với n >= 1).
```

Như vậy có thể dự phòng một tỷ lệ đáng kể, nhưng **không tăng bậc bộ nhớ lên O(n²)**. Chính sách +1 và ×2 đều dùng O(n) ô cho buffer hiện hành; khác biệt lớn nhất là **tổng công mở rộng** trên nhiều lần thêm.

### 8.2. Bộ nhớ đỉnh khi đang cấp phát lại

Khi thay buffer, hệ thống có thể tạm thời giữ **cả buffer cũ và mới** trước khi giải phóng cái cũ. Với mảng cũ capacity `c` và mới `2c`, tổng vùng chứa tạm thời có thể lên đến khoảng `3c` ô, chưa tính metadata hay bộ nhớ do allocator giữ. Đây vẫn là O(n) nhưng có thể quan trọng nếu bộ nhớ bị giới hạn chặt.

Với tăng +1, vùng nhớ cũ capacity `c` và mới `c + 1` cũng có thể cùng tồn tại trong lúc chuyển, nghĩa là **bộ nhớ đỉnh có thể gần gấp đôi** buffer đang cần, dù ngay sau thao tác không còn dư ô.

Vì vậy, **ít ô dư sau mỗi lần thêm không có nghĩa là luôn có bộ nhớ đỉnh thấp**, đặc biệt khi cài đặt buộc tạo bản sao.

### 8.3. Chi phí phụ thuộc phần tử chứa trong mảng

Trong Python, một `list` lưu các **tham chiếu** đến object, nên khi buffer thay đổi, trình thông dịch thường chỉ cần di chuyển những tham chiếu trong bộ đệm nội bộ; nó không sao chép sâu từng object người dùng. Ngược lại, với mảng chứa các cấu trúc lớn trực tiếp theo giá trị trong một ngôn ngữ khác, việc di chuyển có thể đắt hơn.

Big-O của số phần tử bị chuyển vẫn hữu ích, nhưng thời gian thực tế trên mỗi phần tử còn tùy kích thước giá trị, cache, bộ nhớ và cơ chế sao chép.

## 9. Phân biệt nguyên nhân bậc hai khác của thao tác mảng

Chi phí Θ(n²) có thể đến từ nhiều nguyên nhân. Không nên quy mọi hiện tượng chậm của mảng động về chính sách tăng capacity.

### 9.1. Chèn ở đầu mảng

Ngay cả khi mảng động tăng capacity rất hiệu quả, chèn một phần tử vào **đầu** phải dời các phần tử cũ về sau để giữ thứ tự vị trí:

```python
values = []
for x in range(10_000):
    values.insert(0, x)  # Lần thứ i có thể phải dịch khoảng i phần tử.
```

Tổng số phần tử bị dịch qua `n` lần chèn đầu có thể là `0 + 1 + ... + (n-1) = Θ(n²)`. Trong trường hợp này, **đổi chính sách tăng capacity không giải quyết chi phí dịch chuyển do chèn đầu**. Nếu cần thao tác thường xuyên ở hai đầu, một `deque` hoặc cấu trúc liên kết phù hợp có thể tốt hơn.

### 9.2. Tạo list mới sau mỗi lần nối

Đoạn code sau không dùng `append` mà cố ý xây một list mới ở mỗi vòng:

```python
values = []
for x in range(10_000):
    values = values + [x]  # Nối tạo list mới, chép các phần tử cũ.
```

Trong Python, phép `values + [x]` tạo một list mới chứa toàn bộ phần tử cũ và giá trị mới, nên tổng chi phí là Θ(n²) ngay cả khi cách cài đặt `list.append` được tối ưu.

Ngược lại:

```python
values = []
for x in range(10_000):
    values.append(x)      # Dùng API thêm tại chỗ, thường O(1) khấu hao.
```

Sự khác biệt nằm ở việc chương trình **tạo bản sao toàn bộ mỗi lần** hay **tái sử dụng buffer còn chỗ dự phòng**. Khi phân tích độ phức tạp, cần nhìn vào thao tác thực sự được gọi.

### 9.3. Xây cấu trúc có thứ tự từ các lần chèn vào giữa

Một mảng luôn phải duy trì thứ tự sắp xếp. Mỗi lần chèn đúng vị trí có thể phải dịch O(n) phần tử, nên thêm `n` giá trị theo cách bất lợi có thể tốn Θ(n²) tổng thời gian ngay cả khi việc mở rộng capacity đã được khấu hao O(1).

Để giảm chi phí khi có sẵn toàn bộ dữ liệu, cân nhắc **gom phần tử rồi sắp xếp** một lần O(n log n) theo thuật toán phù hợp, hoặc sắp lô mới rồi trộn với mảng cũ. Chi phí duy trì invariant sắp xếp là một đánh đổi khác với chi phí cấp phát buffer.

## 10. Liên hệ với các cấu trúc dữ liệu khác

**Mảng động** là thành phần triển khai thường gặp của nhiều cấu trúc:

| Cấu trúc | Vai trò của mảng động | Hệ quả của chính sách tăng +1 |
|---|---|---|
| **Stack** triển khai bằng mảng | `push` thêm cuối; `pop` xóa cuối. | Nếu mỗi lần `push` khi đầy phải sao chép toàn bộ, `n` lần `push` có thể tốn Θ(n²), dù một thao tác `push` khi còn chỗ là O(1). |
| **Queue/deque** dùng bộ đệm vòng | Thêm ở đuôi và lấy ở đầu bằng chỉ số vòng. | Nếu queue cần tăng bộ đệm và sao chép toàn bộ sau mỗi lần đầy, chuỗi thêm cũng có thể mang chi phí bậc hai. |
| **Binary heap** | Các nút heap thường nằm trong mảng; `push` thêm rồi điều chỉnh lên trên. | Ngoài O(log n) điều chỉnh heap mỗi lần, chính sách tăng +1 có thể cộng thêm tổng Θ(n²) công mở rộng buffer trên `n` lần `push`. |
| **Bảng băm** | Bucket thường nằm trong một mảng. | Mở rộng bảng cần bố trí lại/rehash mục; các nguyên tắc khấu hao tương tự nhưng phải xét tải và hàm băm. |
| **Đồ thị dạng danh sách kề** | Danh sách hàng xóm của mỗi đỉnh có thể là mảng động. | Đỉnh có bậc tăng lớn sẽ khiến list hàng xóm phải mở rộng; nếu cấp phát theo +1 và chép mỗi lần, chi phí tích lũy cho danh sách đó có thể bậc hai theo bậc đỉnh. |
| **Danh sách liên kết** | Thêm nút mới mà không cần di chuyển toàn bộ buffer liên tiếp. | Tránh được vấn đề mở rộng buffer này, nhưng phải trả chi phí con trỏ, cấp phát nút và thường không có truy cập theo chỉ số O(1). |
| **Cây liên kết** | Tăng số nút bằng các nút/đường dẫn mới. | Không bị chính sách cấp phát lại một buffer chung cho toàn bộ nút như mảng liên tiếp, nhưng có chi phí duy trì liên kết, cân bằng hoặc chỉ mục riêng. |

Điều cần rút ra là **chi phí nền tảng của một cấu trúc con có thể truyền lên cấu trúc sử dụng nó**. Khi đọc đặc tả “stack push O(1) khấu hao” hay “heap push O(log n)”, cần hiểu các giả định về việc quản lý vùng chứa và thao tác điều chỉnh bất biến.

## 11. Khi nào nên đặt capacity trước?

Nếu biết trước cần chứa khoảng `n` phần tử, có thể **dự trữ dung lượng** để giảm số lần mở rộng:

- Trong C++, `std::vector::reserve(n)` yêu cầu capacity đủ cho ít nhất `n` phần tử; size chưa tăng chỉ vì `reserve`. Việc dự trữ có thể cần cấp phát/chuyển các phần tử đang có tùy capacity hiện tại.
- Với `list` Python, không có phương thức `reserve` công khai như `std::vector`. Biểu thức `[None] * n` tạo **n phần tử logic** có giá trị `None`; nó không phải lệnh chỉ đặt capacity.
- Khi giới hạn tối đa được xác định và chặt, một buffer cố định có thể phù hợp nếu ứng dụng xử lý rõ trạng thái “đầy”.

Cấp phát đủ từ đầu đặc biệt hữu ích trong xử lý theo lô hoặc xây một cấu trúc từ số phần tử đã biết, nhưng có đánh đổi: nếu ước lượng quá cao thì phần lớn bộ nhớ bị giữ không sử dụng; nếu ước lượng quá thấp, về sau vẫn phải mở rộng.

Trong các cấu trúc cần giới hạn bộ nhớ như hệ thống nhúng hoặc thời gian thực, lựa chọn có thể là **cố định capacity** và chấp nhận thao tác thêm thất bại khi đầy, thay vì để thời gian cấp phát lại bất ngờ xuất hiện trong đường xử lý quan trọng.

## 12. Những sai lầm thường gặp

1. **Đồng nhất size và capacity.** Mảng có size 5 và capacity 8 vẫn có thể thêm ba phần tử mà không cần dời buffer.
2. **Chỉ xét một lần thêm.** Thêm vào buffer còn chỗ là O(1); phải xét tổng hàng nghìn lần thêm mới thấy sự khác biệt của các chiến lược mở rộng.
3. **Nói tăng +1 luôn Θ(n²) trong mọi hệ thống.** Kết luận cần mô hình cấp phát lại và sao chép; khả năng mở rộng tại chỗ của allocator có thể làm một lần mở rộng rẻ hơn.
4. **Nói tăng ×2 làm mọi lần thêm O(1).** Một lần gây mở rộng vẫn có thể O(n); O(1) là **chi phí khấu hao** trên chuỗi.
5. **Nhầm khấu hao với kỳ vọng xác suất.** Phân tích khấu hao không cần ngẫu nhiên; nó chia đều giới hạn tổng công cho nhiều thao tác.
6. **Cho rằng tăng thêm hằng số 10 hay 100 ô đã đổi thành O(n).** Chỉ cải thiện hệ số; nếu bước tăng là hằng số thì tổng công sao chép vẫn Θ(n²) theo `n`.
7. **Bỏ qua bộ nhớ dự phòng khi nhân đôi.** Tăng theo hệ số giảm lần sao chép nhưng có thể giữ nhiều ô trống; phải kiểm tra giới hạn bộ nhớ.
8. **Nhầm sao chép buffer với sao chép sâu object.** Với list các tham chiếu, những object được trỏ đến vẫn có thể là cùng một object sau khi buffer được thay.
9. **Quên chi phí dịch chuyển của chèn giữa/đầu.** Chính sách cấp phát tốt không làm `list.insert(0, x)` trở thành O(1).
10. **Nhầm `a = a + [x]` với `a.append(x)` trong Python.** Phép nối tạo list mới mỗi lần nên có thể bậc hai, dù `append` thường có O(1) khấu hao.

## 13. Tự kiểm tra

**Câu 1.** Một mảng rỗng tăng capacity đúng một ô và phải chép mọi phần tử cũ mỗi lần đầy. Sau 6 lần thêm, tổng số phần tử cũ được chép là bao nhiêu?

**Đáp án:** `0 + 1 + 2 + 3 + 4 + 5 = 15`. Tổng thời gian thêm 6 phần tử trong mô hình là số thao tác chép cộng với 6 lần ghi giá trị mới; khi `n` thay đổi, tổng tăng theo Θ(n²).

**Câu 2.** Vì sao `append` vào mảng động tăng capacity ×2 được gọi là O(1) **khấu hao**, dù có lần sao chép cả nghìn phần tử?

**Đáp án:** Các lần mở rộng diễn ra khi capacity chạm 1, 2, 4, 8, ...; tổng lượng phần tử chép qua `n` lần thêm chỉ O(n). Chia cho `n` lần thêm được O(1) khấu hao, nhưng lần riêng lẻ đúng thời điểm mở rộng vẫn có thể O(n).

**Câu 3.** Tăng capacity thêm 16 ô mỗi lần có giải quyết triệt để chi phí bậc hai không?

**Đáp án:** Không trong mô hình phải chép dữ liệu sau mỗi lần mở rộng. Bước tăng 16 là một hằng số; tổng kích thước các buffer cũ vẫn tạo cấp số cộng với tổng Θ(n²), chỉ giảm hệ số so với +1.

**Câu 4.** Với mảng tăng ×2 từ capacity 0, sau khi thêm 16 phần tử, đã chép tổng cộng bao nhiêu phần tử cũ?

**Đáp án:** `1 + 2 + 4 + 8 = 15`; lần đầu cấp phát capacity 1 không phải chép phần tử cũ.

**Câu 5.** Nếu chương trình dùng `values = values + [x]` trong mỗi vòng, việc `list` Python có chính sách tăng capacity hiệu quả có cứu được khỏi Θ(n²) không?

**Đáp án:** Không. Toán tử `+` tạo list mới từ toàn bộ list cũ và phần tử mới mỗi lần; tổng thao tác chép phần tử cũ có dạng cấp số cộng. Dùng `append` khi muốn thêm tại chỗ.

**Câu 6.** Cấu trúc tăng capacity ×2 nhưng luôn thêm phần tử tại đầu để giữ thứ tự vị trí. Tổng `n` lần thêm đầu có chắc là O(n) không?

**Đáp án:** Không. Dịch chuyển các phần tử cũ mỗi lần chèn đầu vẫn dẫn đến tổng Θ(n²); chiến lược tăng capacity chỉ khống chế chi phí **cấp phát lại**, không xóa chi phí **dịch vị trí**.

**Câu 7.** Vì sao tăng capacity ×2 vẫn chỉ cần O(n) bộ nhớ hiện hành dù đôi lúc có gần một nửa số ô chưa sử dụng?

**Đáp án:** Với `n >= 1` trong mô hình nhân đôi chuẩn, `n <= capacity < 2n`. Buffer hiện hành luôn lớn tối đa một hệ số hằng so với số phần tử logic, nên vẫn O(n).

**Câu 8.** Nếu biết chắc ngay từ đầu phải chứa 1.000.000 phần tử, có giải pháp nào tránh việc sao chép lặp lại khi tăng dung lượng không?

**Đáp án:** Dự trữ đủ capacity hoặc cấp phát buffer tương ứng trước khi thêm (nếu ngôn ngữ và API hỗ trợ), rồi ghi các phần tử vào vị trí mới. Cần tính chi phí cấp phát/khởi tạo ban đầu và bộ nhớ dự phòng, nhưng không cần chuyển lặp lại những phần tử đã thêm chỉ vì hết chỗ.

## Ghi nhớ

- **Tăng capacity từng đơn vị** đồng nghĩa với việc, trong mô hình buộc cấp phát lại và chép toàn bộ mỗi khi đầy, tổng số phần tử bị chép qua `n` lần thêm là `0 + 1 + ... + (n-1) = n(n-1)/2 = Θ(n²)`.
- **Tăng capacity theo hệ số** như ×2 giúp tổng số phần tử chép qua `n` lần thêm chỉ O(n), cho **O(1) khấu hao mỗi lần thêm cuối**; một lần đầy buffer vẫn có thể O(n).
- **Bộ nhớ dự phòng và số lần sao chép là một đánh đổi:** tăng theo hệ số dùng O(n) buffer nhưng có thể có nhiều ô dư, đổi lại giảm mạnh tổng công mở rộng.
- **Đừng nhầm nguồn chi phí:** chèn đầu, chèn vào giữa hoặc tạo list mới liên tục cũng có thể Θ(n²) vì dịch chuyển/sao chép, bất kể chính sách tăng capacity.
- **Phân tích đúng cấu trúc dữ liệu** cần chỉ rõ bất biến `0 <= size <= capacity`, chính sách tăng dung lượng, mô hình cấp phát và chi phí của cả chuỗi thao tác.
