# Quản lý chỉ số, khoảng đóng, khoảng nửa mở và giá trị sentinel

Một thuật toán đúng vẫn có thể bị Wrong Answer hoặc Runtime Error vì lệch một đơn vị ở đầu mút. Những lỗi này thường xuất hiện khi đề dùng chỉ số từ `1`, mã dùng chỉ số từ `0`, vòng lặp dùng khoảng đóng nhưng hàm nhận khoảng nửa mở, hoặc một giá trị đánh dấu bị sử dụng như dữ liệu thật.

Cách làm ổn định là chọn quy ước rõ ràng, viết ý nghĩa của mỗi đầu mút và xử lý giá trị sentinel theo một hợp đồng cụ thể. Bài học này dùng C++17 để minh họa, nhưng các nguyên tắc về chỉ số và khoảng áp dụng rộng rãi.

Sau bài học, bạn cần có khả năng:

- Phân biệt chỉ số phần tử với vị trí biên giữa các phần tử.
- Tính đúng độ dài, điều kiện rỗng và vòng lặp của khoảng đóng, khoảng nửa mở.
- Chuyển truy vấn một gốc sang biểu diễn không gốc mà không đổi tập phần tử.
- Dùng sentinel vật lý, sentinel ảo và giá trị “không tồn tại” đúng miền.
- Kiểm tra giới hạn kiểu số, cấp phát bộ nhớ và các ca đầu mút trước khi nộp bài.

## 1. Chỉ số phần tử khác vị trí biên

Với mảng có `n` phần tử và chỉ số từ `0`, chỉ số phần tử hợp lệ là:

```text
0, 1, ..., n - 1
```

Nhưng có `n + 1` vị trí biên, từ `0` đến `n`. Biên `0` nằm trước phần tử đầu; biên `n` nằm sau phần tử cuối.

Ví dụ:

```text
Biên:       0     1     2     3     4     5
Phần tử:       a     b     c     d     e
Chỉ số:        0     1     2     3     4
```

Khoảng `[1, 4)` bắt đầu ở biên `1`, dừng trước biên `4`, chứa các phần tử có chỉ số `1, 2, 3`: `b, c, d`.

Điểm quan trọng:

> `n` là một đầu mút hợp lệ của khoảng, nhưng không phải chỉ số phần tử hợp lệ của mảng có đúng `n` phần tử.

Với `vector<int> a(n)`, biểu thức `a[n]` không hợp lệ. Việc một vòng lặp được phép có điều kiện `i < n` hoặc một hàm trả về `n` không cấp quyền đọc phần tử đó.

Khi `n = 0`, không có phần tử nào nhưng vẫn có biên `0`. Khoảng `[0, 0)` biểu diễn dãy rỗng một cách tự nhiên.

## 2. Khoảng đóng và khoảng nửa mở

### 2.1. Khoảng đóng `[l, r]`

Khoảng đóng chứa cả hai đầu mút:

```text
l, l + 1, ..., r
```

Nếu không rỗng, độ dài là `r - l + 1`. Khoảng `[l, l]` có đúng một phần tử.

Với mảng chỉ số từ `0`, một khoảng đóng không rỗng phải thỏa:

```text
0 ≤ l ≤ r < n
```

Có thể quy ước `l > r` biểu diễn khoảng rỗng, nhưng khi đó công thức `r - l + 1` không tự luôn là độ dài hợp lệ. Đặc biệt, cần thận trọng nếu chỉ số có kiểu không dấu.

### 2.2. Khoảng nửa mở `[l, r)`

Khoảng nửa mở chứa đầu trái, loại đầu phải:

```text
l, l + 1, ..., r - 1
```

Với điều kiện:

```text
0 ≤ l ≤ r ≤ n
```

ta có:

- Độ dài luôn bằng `r - l`.
- Khoảng rỗng khi và chỉ khi `l == r`.
- Khoảng một phần tử là `[l, l + 1)`.
- Toàn bộ mảng là `[0, n)`.

Bảng đối chiếu:

| Tính chất | Khoảng đóng | Khoảng nửa mở |
|---|---|---|
| Ký hiệu | `[l, r]` | `[l, r)` |
| Có chứa `r` không? | Có | Không |
| Độ dài khi không rỗng | `r - l + 1` | `r - l` |
| Một phần tử | `[l, l]` | `[l, l + 1)` |
| Toàn bộ mảng không rỗng | `[0, n - 1]` | `[0, n)` |
| Vòng lặp | `i <= r` | `i < r` |

Cả hai cách đều dùng được. Lỗi thường đến từ việc đổi ý nghĩa của `r` giữa các đoạn mã mà không chuyển đổi tương ứng.

## 3. Viết vòng lặp theo đúng hợp đồng khoảng

### 3.1. Duyệt khoảng nửa mở

```cpp
// Tien dieu kien: 0 <= l <= r <= n.
for (int i = l; i < r; ++i) {
    process(a[i]);
}
```

Nếu `l == r`, vòng lặp không chạy. Nếu `r == n`, chỉ số lớn nhất được truy cập vẫn là `n - 1`.

### 3.2. Duyệt khoảng đóng

```cpp
// Tien dieu kien: 0 <= l <= r < n.
for (int i = l; i <= r; ++i) {
    process(a[i]);
}
```

Ở đây `r` phải là chỉ số phần tử thật. Không thể truyền `r = n` như ở hợp đồng nửa mở.

Trong các ví dụ này, kiểu `int` phải đủ chứa chỉ số và các bước tăng theo giới hạn đề. Nếu dùng đầu mút gần giá trị lớn nhất của kiểu số, cả phép tăng sau lần lặp cuối cũng cần được xem xét.

### 3.3. Một lỗi lệch đơn vị điển hình

Hàm nhận `[l, r)` nhưng viết:

```cpp
for (int i = l; i <= r; ++i) {
    sum += a[i];
}
```

Vòng lặp đọc thừa phần tử tại `r`. Với `[2, 2)`, đáng lẽ không đọc gì nhưng lại đọc `a[2]`. Với `[0, n)`, nó đọc cả `a[n]`, vượt ngoài mảng.

Đổi dấu so sánh là phần sửa mã. Phần sửa tư duy là ghi rõ `r` là **biên loại trừ**, không phải chỉ số phần tử cuối.

## 4. Chuyển đổi quy ước mà vẫn giữ nguyên tập phần tử

### 4.1. Từ khoảng đóng không gốc sang nửa mở không gốc

```text
[l, r]  →  [l, r + 1)
```

Chỉ áp dụng khi `r + 1` biểu diễn được bằng kiểu số và tương ứng với miền chỉ số hợp lệ. Không nên cộng `1` một cách máy móc nếu đầu mút có thể bằng giá trị lớn nhất của kiểu số.

### 4.2. Từ truy vấn một gốc, đóng hai đầu sang không gốc, nửa mở

Đề cho các vị trí `L..R` tính từ `1`, với `1 ≤ L ≤ R ≤ n`.

Các phần tử đó có chỉ số không gốc từ `L - 1` đến `R - 1`. Dưới dạng nửa mở:

```text
[L, R] theo chỉ số từ 1  →  [L - 1, R) theo chỉ số từ 0
```

Ví dụ, truy vấn `[2, 5]` trong dãy có `5` phần tử trở thành `[1, 5)`, chứa `4` phần tử.

Một cách viết rõ ràng:

```cpp
int L, R;
cin >> L >> R;
int l = L - 1;
int r = R;       // bien phai loai tru
```

Không cần giảm cả hai đầu rồi lại cộng đầu phải trong một biểu thức khác. Chuyển một lần tại nơi đọc dữ liệu giúp phần còn lại dùng cùng quy ước.

### 4.3. Chuyển kết quả trở lại định dạng đề

Nếu thuật toán tìm được chỉ số không gốc `pos` và đề yêu cầu vị trí từ `1`, in `pos + 1` **sau khi xác nhận đã tìm thấy**.

Nếu dùng `pos = -1` để báo không tìm thấy, không được luôn in `pos + 1` rồi vô tình biến nó thành vị trí `0`. Nếu dùng `pos = n`, cũng phải kiểm tra trước khi cộng hoặc truy cập phần tử.

## 5. Vì sao khoảng nửa mở thuận tiện khi chia đoạn?

Cho `[l, r)`, chọn:

```cpp
int mid = l + (r - l) / 2;
```

Hai đoạn con là:

```text
[l, mid) và [mid, r)
```

Chúng có ba tính chất:

- Không chồng lấn.
- Hợp lại đúng đoạn ban đầu.
- Tổng độ dài bằng `(mid - l) + (r - mid) = r - l`.

Nếu `r - l ≥ 2`, cả hai đoạn con đều ngắn hơn đoạn ban đầu. Nếu độ dài bằng `1`, `mid == l`; một nhánh sẽ là đoạn rỗng và nhánh còn lại không giảm độ dài. Vì vậy, một thuật toán đệ quy chia đôi thường cần cơ sở:

```cpp
if (r - l <= 1) return;
```

Chỉ kiểm tra `l == r` rồi tiếp tục chia đoạn một phần tử có thể làm đệ quy không kết thúc.

Cách tính `l + (r - l) / 2` tránh tràn do cộng trực tiếp `l + r`, với giả thiết `0 ≤ l ≤ r` và hiệu `r - l` nằm trong miền biểu diễn. Nó không phải công thức bảo đảm an toàn cho mọi cặp số nguyên bất kỳ nếu các giả thiết đó bị bỏ đi.

## 6. Ví dụ hoàn chỉnh: tổng đoạn bằng mảng tiền tố

### 6.1. Ý nghĩa mảng tiền tố

Với dãy `a[0..n)`, định nghĩa:

```text
prefix[k] = tổng của a[0], ..., a[k - 1]
```

Nói cách khác, `prefix[k]` là tổng của khoảng `[0, k)`.

Do đó:

```text
prefix[0] = 0
prefix[k + 1] = prefix[k] + a[k]
```

Mảng tiền tố cần `n + 1` ô, có chỉ số hợp lệ `0..n`. Ô `prefix[n]` hợp lệ vì đây là **mảng khác**, được cấp phát với kích thước `n + 1`; nó không làm `a[n]` trở thành hợp lệ.

Tổng trên `[l, r)` là:

```text
prefix[r] - prefix[l]
```

Công thức đúng cả khi `l == r`, cho kết quả `0`, và khi `r == n`.

### 6.2. Mã C++17

Giả sử `1 ≤ n ≤ 200000`, `0 ≤ q ≤ 200000`, `|a[i]| ≤ 10⁹`. Mỗi truy vấn nhập `L`, `R` theo chỉ số từ `1`, đóng hai đầu và thỏa `1 ≤ L ≤ R ≤ n`.

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, q;
    cin >> n >> q;

    vector<long long> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        long long value;
        cin >> value;
        prefix[i + 1] = prefix[i] + value;
    }

    while (q--) {
        int L, R;
        cin >> L >> R;

        int l = L - 1;
        int r = R;
        cout << prefix[r] - prefix[l] << '\n';
    }
}
```

Mỗi tổng có trị tuyệt đối không vượt `2 · 10¹⁴`, nên `long long` đủ chứa. Thời gian là `O(n + q)`, bộ nhớ là `O(n)`.

Với dãy `[4, -2, 7, 1, 3]`, mảng tiền tố là:

| `k` | 0 | 1 | 2 | 3 | 4 | 5 |
|---:|---:|---:|---:|---:|---:|---:|
| `prefix[k]` | 0 | 4 | 2 | 9 | 10 | 13 |

Truy vấn một gốc `[2, 4]` chuyển thành `[1, 4)`, có tổng `prefix[4] - prefix[1] = 10 - 4 = 6`.

### 6.3. Các ca giúp phát hiện nhầm đầu mút

- Một phần tử: truy vấn `[L, L]` phải trả đúng giá trị ở vị trí đó.
- Toàn bộ dãy: truy vấn `[1, n]` dùng `prefix[n] - prefix[0]`.
- Phần tử đầu: `[1, 1]`.
- Phần tử cuối: `[n, n]`.
- Dãy có số âm: tránh nhầm tổng với một đại lượng luôn không âm.

Các ca này trực tiếp kiểm tra phép chuyển đổi giữa chỉ số đề và biểu diễn trong mã.

## 7. Sentinel là gì?

Sentinel là một giá trị, vị trí hoặc trạng thái đặc biệt được thêm vào để biểu diễn biên, báo không tồn tại hoặc làm thống nhất một thao tác. Cần xác định nó thuộc loại nào.

| Loại | Ví dụ | Điều phải nhớ |
|---|---|---|
| Ô phụ được cấp phát thật | `prefix[0]`, `diff[n]` | Chỉ được truy cập vì mảng đã có ô đó |
| Chỉ số báo không tìm thấy | `-1` hoặc `n` | Kiểm tra trước khi truy cập mảng |
| Biên ảo | `lo = -1`, `hi = n` trong một số dạng tìm kiếm | Dùng trong lập luận, không đọc `a[lo]` hay `a[hi]` |
| Giá trị chi phí đặc biệt | `INF` biểu diễn chưa tới được | Phải tách khỏi mọi chi phí hợp lệ và kiểm soát phép toán |
| Ký hiệu kết thúc dữ liệu | Một giá trị do đề quy định | Chỉ dùng nếu đặc tả bảo đảm ý nghĩa đặc biệt đó |

Không phải sentinel nào cũng là một phần tử được lưu trong mảng. Việc gọi một chỉ số là “biên ảo” không tạo bộ nhớ cho nó.

## 8. Sentinel vật lý: ô phụ trong mảng hiệu

Xét mảng ban đầu gồm `n` số `0`. Muốn cộng `delta` vào mọi phần tử của `[l, r)`, với `0 ≤ l ≤ r ≤ n`, có thể dùng mảng hiệu:

```cpp
vector<long long> diff(n + 1, 0);

// Moi lan cap nhat [l, r):
diff[l] += delta;
diff[r] -= delta;
```

Khôi phục các phần tử thật:

```cpp
long long current = 0;
for (int i = 0; i < n; ++i) {
    current += diff[i];
    cout << current << ' ';
}
```

Khi `r == n`, phép trừ ghi vào `diff[n]`. Ô này hợp lệ vì đã cấp phát `n + 1` phần tử. Nó là dấu kết thúc ảnh hưởng sau phần tử cuối, không phải phần tử thứ `n + 1` của dữ liệu cần xuất.

Ví dụ `n = 5`, thực hiện:

```text
Cộng 3 vào [1, 4)
Cộng 2 vào [2, 5)
```

Các thay đổi khác `0` là:

```text
diff[1] += 3
diff[4] -= 3
diff[2] += 2
diff[5] -= 2
```

Kết quả các phần tử thật là:

```text
0 3 5 5 2
```

Nếu chỉ cấp phát `diff(n)` mà vẫn luôn ghi `diff[r]`, cập nhật có `r == n` sẽ vượt ngoài mảng.

Một cách khác hợp lệ là cấp phát đúng `n` ô và chỉ ghi dấu kết thúc khi `r < n`. Cách đó có thêm nhánh kiểm tra. Không có yêu cầu bắt buộc phải dùng sentinel, nhưng mọi lựa chọn đều phải đi cùng một hợp đồng truy cập nhất quán.

Các phép cộng trong mảng hiệu và tổng đang khôi phục cũng cần kiểu đủ rộng cho số lượng cập nhật và độ lớn `delta`. Chỉ thêm một ô phụ không giải quyết được tràn số.

## 9. Sentinel là kết quả tìm kiếm, không phải phần tử

Cho dãy đã sắp xếp không giảm. Cần tìm chỉ số đầu tiên có giá trị không nhỏ hơn `x`; nếu không có, trả `n`.

```cpp
int first_at_least(const vector<long long>& a, long long x) {
    int n = static_cast<int>(a.size());
    int lo = 0;
    int hi = n;

    while (lo < hi) {
        int mid = lo + (hi - lo) / 2;
        if (a[mid] < x) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    return lo;
}
```

Ở đây giả sử kích thước dãy nằm trong miền `int`, như các giới hạn cỡ `200000` thường gặp trong ví dụ của bài.

### 9.1. Vì sao không đọc quá biên?

Trong vòng lặp có `lo < hi ≤ n`, nên:

```text
lo ≤ mid < hi ≤ n
```

Do đó `mid < n` và `a[mid]` là phần tử hợp lệ.

Những chỉ số nhỏ hơn `lo` đã được xác định có giá trị nhỏ hơn `x`. Những chỉ số từ `hi` đến `n - 1` đã được xác định có giá trị không nhỏ hơn `x`. Phần tử chưa phân loại nằm trong `[lo, hi)`.

Khi `lo == hi`, đó là biên đầu tiên giữa hai nhóm. Giá trị trả về có thể bằng `n`, nghĩa là không có phần tử thỏa mãn. Khoảng chưa phân loại là nửa mở, nhưng biên kết quả tìm kiếm được phép nằm tại đầu mút `n`.

### 9.2. Kiểm tra trước khi truy cập

```cpp
int pos = first_at_least(a, x);
if (pos < static_cast<int>(a.size())) {
    cout << a[pos] << '\n';
} else {
    cout << "NOT FOUND\n";
}
```

Ví dụ với `[1, 3, 3, 8]`:

- `x = 3` trả `1`.
- `x = 9` trả `4`, chính là `n`; không được đọc `a[4]`.
- Dãy rỗng trả `0`; không được đọc `a[0]`.

Tương tự, một iterator bằng `end()` biểu diễn vị trí sau phần tử cuối, không được giải tham chiếu để lấy giá trị.

### 9.3. Biên ảo `-1` và `n`

Một số cách tìm kiếm dùng cặp biên ban đầu `lo = -1`, `hi = n`, coi hai biên tương ứng với hai phía của một tính chất đơn điệu. Chúng là mốc logic để duy trì bất biến.

Nếu mảng chỉ có `n` phần tử, không được đọc `a[-1]` hoặc `a[n]`. Mỗi lần tính `mid` phải bảo đảm `0 ≤ mid < n`, và điều kiện dừng phải ngăn việc đánh giá tính chất tại biên ảo.

Không nên trộn công thức cập nhật của dạng biên ảo này với điều kiện vòng lặp của dạng `[lo, hi)` ở trên. Hai cách có bất biến khác nhau.

## 10. Sentinel giá trị: không tồn tại và vô cực

### 10.1. Chọn giá trị không va chạm với dữ liệu thật

Nếu mọi chỉ số hợp lệ không âm, `-1` có thể dùng để báo “chưa tìm thấy chỉ số”. Nhưng nếu đang lưu một tổng có thể âm, giá trị `-1` có thể là đáp án thật.

Ví dụ, tổng đoạn con lớn nhất của dãy `[-1]` là `-1`. Không thể chỉ dựa vào giá trị đó để kết luận “chưa tính” hoặc “không có nghiệm”. Có thể dùng thêm một cờ `computed`, một cờ `reachable` hoặc một cách biểu diễn tách biệt phù hợp.

Tương tự, không được đọc dữ liệu đến khi gặp `0` nếu `0` cũng là dữ liệu hợp lệ và đề không quy định nó là dấu kết thúc.

### 10.2. `INF` phải lớn hơn mọi giá trị hợp lệ

Trong bài toán chi phí nhỏ nhất, một số lớn thường được dùng để biểu diễn “chưa đến được”:

```cpp
#include <limits>

using ll = long long;
const ll INF = numeric_limits<ll>::max() / 4;
```

Chọn một số lớn chưa đủ. Cần chứng minh:

1. Mọi đáp án hữu hạn cần biểu diễn đều nhỏ hơn `INF`.
2. Các phép cộng trung gian nằm trong giới hạn kiểu số.
3. Trạng thái không thể đạt không bị dùng như một chi phí bình thường.

Ví dụ, nếu mọi chi phí hữu hạn được chứng minh không vượt `2 · 10¹⁴` và mỗi lần cộng thêm trọng số không âm không quá `10⁹`, kiểu `long long` và `INF` trên có khoảng an toàn đủ lớn. Có thể cập nhật như sau:

```cpp
if (dist[u] != INF) {
    // Can da chung minh dist[u] + weight khong tran kieu so.
    ll candidate = dist[u] + weight;
    if (candidate < dist[v]) {
        dist[v] = candidate;
    }
}
```

Kiểm tra `dist[u] != INF` tránh dùng trực tiếp trạng thái không thể đạt. Nó không tự bảo đảm phép cộng an toàn nếu dữ liệu thật được phép gần giới hạn kiểu số. Chứng minh giới hạn phép cộng vẫn cần thiết.

Nếu chọn `INF = 10⁹` nhưng đáp án hợp lệ có thể là `1500000000`, chương trình có thể không cập nhật đáp án đó vì nó lớn hơn giá trị đánh dấu. Đổi sang `long long` mà giữ nguyên sentinel quá nhỏ vẫn chưa sửa được lỗi mô hình.

### 10.3. Đừng tính toán tùy ý với giá trị đánh dấu

Nếu dùng một giá trị rất âm cho trạng thái không thể đạt trong bài toán tối đa hóa, cần kiểm tra trạng thái con có nghiệm trước khi cộng giá trị mới. Không nên kỳ vọng “vô cực cộng số nào vẫn là vô cực” khi đang dùng một số nguyên hữu hạn trên máy.

Một sentinel chỉ có ý nghĩa đặc biệt do quy ước của chương trình; phép cộng số nguyên không tự hiểu quy ước đó.

## 11. Kiểu không dấu và các bẫy ở dãy rỗng

`vector::size()` có kiểu không dấu. Vì vậy biểu thức sau nguy hiểm khi dãy rỗng:

```cpp
for (int i = 0; i < a.size() - 1; ++i) {
    process(a[i], a[i + 1]);
}
```

Khi `a.size() == 0`, phép trừ không dấu không tạo ra `-1` như nhiều người dự đoán; nó quay về một giá trị không dấu rất lớn. Điều kiện vòng lặp không còn mang ý nghĩa mong muốn.

Để xử lý các cặp kề nhau, có thể viết:

```cpp
for (size_t i = 1; i < a.size(); ++i) {
    process(a[i - 1], a[i]);
}
```

Dãy rỗng hoặc một phần tử đều không chạy vòng lặp, đúng với việc không có cặp kề nhau.

Để duyệt ngược an toàn với kiểu không dấu:

```cpp
for (size_t i = a.size(); i > 0; --i) {
    process(a[i - 1]);
}
```

Không viết điều kiện `i >= 0` cho một chỉ số không dấu rồi mong vòng lặp dừng sau khi giảm qua `0`.

Nếu bài cho kích thước nhỏ hơn giới hạn `int`, có thể lưu một lần:

```cpp
int n = static_cast<int>(a.size());
```

sau khi biết phép chuyển biểu diễn được giá trị. Sau đó dùng chỉ số có dấu nhất quán. Việc ép kiểu không phải cách che đi một kích thước vượt miền kiểu số.

## 12. Kích thước được cấp phát phải khớp với miền truy cập

Với `vector<int> a`, lệnh:

```cpp
a.reserve(n);
```

chỉ yêu cầu dung lượng dự trữ; nó không tạo ra `n` phần tử. Nếu `a` ban đầu rỗng, truy cập `a[0]` sau `reserve` vẫn không hợp lệ.

Muốn có `n` phần tử để ghi theo chỉ số, dùng:

```cpp
vector<int> a(n);
```

hoặc:

```cpp
a.resize(n);
```

Nếu cần ô phụ tại chỉ số `n`, kích thước phải ít nhất là `n + 1`. Cần tính cả khả năng biểu diễn và bộ nhớ của kích thước đó theo giới hạn bài.

Trong lúc tự kiểm tra, các điều kiện như sau có thể giúp phát hiện nhầm hợp đồng sớm:

```cpp
assert(0 <= l && l <= r && r <= n);
```

`assert` kiểm tra một giả thiết ở nơi gọi, không thay thế chứng minh rằng thuật toán luôn duy trì nó. Cũng không nên dựa vào tác dụng phụ trong biểu thức `assert`, vì phép kiểm tra có thể bị tắt trong một số chế độ biên dịch.

## 13. Chọn quy ước cho cả lời giải

Một cách tổ chức thuận tiện với mảng:

- Lưu dữ liệu theo chỉ số từ `0`.
- Dùng `[l, r)` cho các hàm xử lý đoạn.
- Chuyển chỉ số của đề ngay sau khi đọc.
- Dùng tên hoặc chú thích phân biệt đầu mút loại trừ với phần tử cuối.
- Ghi rõ hàm tìm kiếm trả `-1`, `n`, hay một kiểu kết quả khác khi không có nghiệm.

Đây là một lựa chọn thực hành, không bắt buộc mọi thuật toán phải đổi sang nửa mở. Chẳng hạn, một lời giải xử lý đoạn đóng nhất quán vẫn đúng. Điều cần tránh là truyền một cặp đầu mút giữa hai hàm có hợp đồng khác nhau mà không chuyển đổi.

Nếu một cấu trúc dữ liệu bên trong dùng chỉ số từ `1`, hãy đặt phép chuyển tại ranh giới gọi nó và giữ nguyên ý nghĩa phần còn lại. Thay đổi quy ước cần có lý do cụ thể, không nên rải các phép `+1`, `-1` khắp chương trình để chữa từng ca sai.

## 14. Tự tạo kiểm thử và đọc lỗi chấm

Các ca đầu mút nên có trước khi thử ngẫu nhiên:

| Tình huống | Điều cần kiểm tra |
|---|---|
| `n = 0` nếu đề cho phép | Không tính `n - 1` bằng kiểu không dấu; không đọc phần tử đầu |
| `n = 1` | Khoảng một phần tử; cơ sở đệ quy; vòng lặp không đọc hàng xóm |
| `[l, l)` | Không truy cập dữ liệu; tổng bằng `0` |
| `[0, n)` | Đầu phải có thể bằng `n` nhưng không đọc `a[n]` |
| Phần tử cuối | Chuyển đổi một gốc và không gốc chính xác |
| Tìm kiếm không có đáp án | Không giải tham chiếu vị trí sentinel |
| Cập nhật kết thúc ở `n` | Ô phụ có thật hoặc có nhánh xử lý phù hợp |
| Giá trị bằng sentinel dự kiến | Phát hiện va chạm với dữ liệu hợp lệ |

Khi hệ thống chấm báo Runtime Error, truy cập vượt chỉ số là một khả năng cần kiểm tra, nhưng không phải nguyên nhân duy nhất. Khi báo Wrong Answer, một lần đọc vượt biên vẫn có thể là nguyên nhân: truy cập không hợp lệ không được bảo đảm luôn làm chương trình dừng rõ ràng.

Hãy thu nhỏ ca lỗi rồi ghi lại từng cặp đầu mút và tập chỉ số mà nó phải chứa. Với lỗi lệch đơn vị, một dãy một hoặc hai phần tử thường làm nguyên nhân rõ hơn một ca ngẫu nhiên dài.

## 15. Bài tập tự luyện

### Bài 1 — Chuyển truy vấn

Dãy có `5` phần tử, đề dùng chỉ số từ `1`. Chuyển truy vấn đóng `[2, 5]` sang khoảng nửa mở không gốc. Khoảng đó dài bao nhiêu? Viết công thức tổng bằng mảng tiền tố.

### Bài 2 — Vòng lặp sai hợp đồng

Một hàm nhận `[l, r)` nhưng duyệt `for (int i = l; i <= r; ++i)`. Với `n = 5`, phân tích riêng hai lời gọi `[3, 3)` và `[0, 5)`. Lần nào đọc thừa dữ liệu, lần nào vượt ngoài mảng?

### Bài 3 — Kết quả tìm kiếm

Với dãy `[1, 3, 3, 8]`, hàm tìm phần tử đầu tiên không nhỏ hơn `x` trả gì khi `x = 3`, `x = 9`? Nếu dãy rỗng thì trả gì? Những kết quả nào được phép dùng trực tiếp để đọc phần tử?

### Bài 4 — Ô phụ của mảng hiệu

Bạn cấp phát mảng hiệu có đúng `n` ô rồi luôn áp dụng `diff[l] += x; diff[r] -= x;` cho `[l, r)`. Vì sao cập nhật toàn dãy có thể sai? Nêu hai cách sửa hợp lệ.

### Bài 5 — Sentinel quá nhỏ

Một chương trình dùng `long long` cho khoảng cách nhưng khởi tạo mọi khoảng cách bằng `1000000000` để biểu diễn vô cực. Đáp án hợp lệ có thể là `1500000000`. Vì sao đổi kiểu số chưa đủ bảo đảm đúng?

### Bài 6 — Duyệt cặp kề nhau

Giải thích vấn đề của `a.size() - 1` khi dãy rỗng. Viết một vòng lặp xử lý mọi cặp `(a[i - 1], a[i])` mà không cần trừ `1` khỏi kích thước trong điều kiện.

## 16. Gợi ý tự đối chiếu

**Bài 1.** Khoảng là `[1, 5)`, dài `5 - 1 = 4`. Tổng là `prefix[5] - prefix[1]`.

**Bài 2.** `[3, 3)` phải rỗng nhưng vòng lặp đọc `a[3]`; đó là phần tử thật nhưng không thuộc truy vấn. `[0, 5)` đọc thừa `a[5]`, vượt ngoài mảng có chỉ số hợp lệ `0..4`. Cả hai đều sai hợp đồng; chỉ trường hợp sau chắc chắn là truy cập ngoài miền phần tử.

**Bài 3.** Lần lượt trả `1` và `4`. Dãy rỗng trả `0`. Chỉ kết quả `1` trong các ví dụ này là chỉ số phần tử hợp lệ. Các kết quả bằng kích thước dãy là sentinel, phải xử lý trước khi đọc phần tử.

**Bài 4.** Cập nhật toàn dãy là `[0, n)`, dẫn đến ghi `diff[n]` khi mảng chỉ có chỉ số `0..n - 1`. Có thể cấp phát `n + 1` ô, hoặc chỉ ghi `diff[r]` khi `r < n` nếu thiết kế khôi phục chỉ cần các phần tử thật.

**Bài 5.** Giá trị đánh dấu nhỏ hơn một đáp án hợp lệ. Một phép cập nhật lấy `min` có thể giữ `1000000000` và không chấp nhận chi phí thật lớn hơn nó. Cần chọn sentinel ngoài miền đáp án và chứng minh cả các phép tính trung gian không tràn số.

**Bài 6.** Phép trừ trên kiểu không dấu ở kích thước `0` quay về một giá trị lớn. Có thể dùng:

```cpp
for (size_t i = 1; i < a.size(); ++i) {
    process(a[i - 1], a[i]);
}
```

## 17. Danh sách tự kiểm tra trước khi nộp

1. Mỗi chỉ số đang tính từ `0` hay từ `1`?
2. Mỗi cặp đầu mút biểu diễn `[l, r]` hay `[l, r)`?
3. Khoảng rỗng, một phần tử và toàn bộ dữ liệu có được xử lý đúng không?
4. Đầu mút bằng `n` có đang bị đọc như một phần tử không?
5. Mọi ô phụ được sử dụng đã thật sự thuộc kích thước mảng chưa?
6. Giá trị báo không tìm thấy có được kiểm tra trước khi truy cập không?
7. Sentinel có va chạm với dữ liệu hoặc đáp án hợp lệ không?
8. Các phép cộng, trừ chỉ số và chi phí có nằm trong miền kiểu số không?
9. Sau khi nén bộ nhớ hoặc chuyển đổi chỉ số, hợp đồng của các hàm còn khớp không?

Quy ước chỉ số nên xuất hiện trong định nghĩa của thuật toán, không chỉ trong mã nguồn. Khi ý nghĩa đầu mút và sentinel rõ ràng, việc chứng minh, kiểm thử và sửa lỗi ngoài biên đều dễ kiểm soát hơn.