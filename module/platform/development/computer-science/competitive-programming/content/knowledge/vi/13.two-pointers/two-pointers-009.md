# Kết hợp hai con trỏ với tiền xử lý và tìm kiếm nhị phân

Hai con trỏ không phải một công thức độc lập áp vào mọi dãy. Nhiều bài chỉ có chuyển động con trỏ đơn điệu sau khi đã sắp xếp hoặc xây một cấu trúc tiền xử lý. Trong những bài khác, hai con trỏ là phần lõi của hàm kiểm tra, được gọi nhiều lần bên trong tìm kiếm nhị phân trên đáp án.

Muốn ghép các kỹ thuật đúng, cần xác định vai trò riêng của từng lớp: tiền xử lý giữ thông tin gì, hai con trỏ đếm hoặc tìm gì, predicate có hướng đơn điệu nào và khung nhị phân giữ đáp án ở đâu. Tổng độ phức tạp phải tính cả các lớp, không chỉ một lần quét.

Bài học dùng bài tìm khoảng cách nhỏ thứ `k` giữa các cặp phần tử làm ví dụ chính, sau đó đối chiếu với tiền tố và tìm biên trong dãy không âm.

## 1. Ba vai trò thường gặp khi kết hợp

| Lớp | Mục đích | Ví dụ |
|---|---|---|
| Tiền xử lý | Tạo thứ tự hoặc trả thống kê nhanh | Sắp giá trị, xây tổng tiền tố |
| Hai con trỏ | Khai thác các biên chỉ tiến theo thứ tự đó | Đếm cặp có khoảng cách không quá ngưỡng |
| Tìm kiếm nhị phân | Giảm số ngưỡng phải thử | Tìm ngưỡng nhỏ nhất mà số cặp đã đạt `k` |

Không phải bài nào cũng cần đủ ba lớp. Nếu một lần quét đã tìm trực tiếp đáp án, thêm nhị phân có thể tạo một hệ số logarithm không cần thiết.

Cũng không được sắp xếp tùy ý để tạo sự đơn điệu nếu yêu cầu phụ thuộc thứ tự gốc. Bài về cặp giá trị có khoảng cách đối xứng có thể khác hoàn toàn bài về đoạn con liên tiếp trong dãy ban đầu.

## 2. Bài toán chính: khoảng cách nhỏ thứ k

Cho dãy `a` với:

```text
2 ≤ n ≤ 200000
|a[i]| ≤ 10⁹
1 ≤ k ≤ n(n - 1)/2
```

Mỗi cặp chỉ số `i < j` tạo một khoảng cách:

```text
|a[i] - a[j]|
```

Sắp mọi khoảng cách này không giảm, **có tính lặp theo cặp chỉ số**, rồi tìm giá trị ở thứ hạng `k` tính từ `1`.

Hai cặp khác nhau có cùng khoảng cách vẫn chiếm hai vị trí trong danh sách. Hai phần tử bằng giá trị ở hai chỉ số khác nhau tạo khoảng cách `0`, không được loại như thể chúng là một phần tử.

Ví dụ:

```text
a = [1,2,4,4,7]
k = 6
```

Mười khoảng cách đã sắp là:

```text
0,1,2,2,3,3,3,3,5,6
```

Khoảng cách nhỏ thứ `6` là `3`.

Không thể tạo mọi khoảng cách ở giới hạn lớn vì số cặp là `O(n²)`. Với `n = 200000`, có `19999900000` cặp, ngay cả lưu chúng cũng không phù hợp nhiều giới hạn thi đấu.

## 3. Vì sao được sắp dãy giá trị trước?

Khoảng cách là đại lượng đối xứng của hai phần tử. Mỗi cặp hai đối tượng gốc vẫn là một cặp sau khi sắp, chỉ vị trí biểu diễn của chúng đổi.

Giữ mọi lần xuất hiện, kể cả các bản sao bằng nhau, tạo một tương ứng một-một giữa các cặp chỉ số trước và sau sắp. Vì vậy đa tập khoảng cách không đổi.

Sau sắp không giảm:

```text
a[0] ≤ a[1] ≤ ... ≤ a[n - 1]
```

với `left < right` ta có:

```text
|a[right] - a[left]| = a[right] - a[left]
```

Không cần phép trị tuyệt đối và có thể khai thác thứ tự để đếm theo nhóm.

### Khi không được làm tương tự

Nếu đề hỏi một đoạn liên tiếp của dãy gốc, sắp xếp có thể thay hoàn toàn các đoạn được phép. Nếu đề yêu cầu xuất chỉ số gốc của một cặp, cần giữ ánh xạ danh tính phù hợp.

Trong bài chỉ trả một giá trị khoảng cách thứ hạng, không cần xuất cặp nên mã chính không giữ chỉ số gốc. Điều này là lựa chọn theo đầu ra, không có nghĩa mọi bài cặp đều được bỏ thông tin ấy.

## 4. Chuyển thứ hạng thành bài đếm ngưỡng

Đặt:

```text
F(D) = số cặp chỉ số i < j có khoảng cách ≤ D
```

Nếu `D` tăng, các cặp đã hợp lệ vẫn hợp lệ. Vì vậy `F(D)` không giảm.

Predicate cần cho nhị phân:

```text
P(D): F(D) ≥ k
```

Nó có dạng:

```text
sai sai ... sai đúng đúng ... đúng
```

Khoảng cách nhỏ thứ `k` chính là giá trị nguyên nhỏ nhất có ít nhất `k` khoảng cách không lớn hơn nó.

Không dùng `F(D) == k` làm predicate. Nhiều khoảng cách có thể bằng nhau khiến số đếm nhảy từ nhỏ hơn `k` lên lớn hơn `k`, không bao giờ bằng đúng `k`.

Với ví dụ, `F(2) = 4`, còn `F(3) = 8`. Với `k = 6`, giá trị `3` đúng là đáp án dù `F(3)` không bằng `6`.

## 5. Tính F(D) bằng hai con trỏ trên dãy đã sắp

Với một đầu phải `right`, cần các đầu trái `i < right` sao cho:

```text
a[right] - a[i] ≤ D
```

Vì dãy đã sắp, nếu một đầu trái hợp lệ thì mọi đầu trái lớn hơn nhưng vẫn nhỏ hơn `right` cũng hợp lệ. Những giá trị gần bên phải hơn không nhỏ hơn `a[i]`, nên khoảng cách không lớn hơn.

Duy trì `left` là đầu trái nhỏ nhất thỏa điều kiện. Khi tăng `right`, `a[right]` không giảm, nên một đầu trái đã không hợp lệ không thể trở lại hợp lệ. `left` chỉ cần đi tới.

Mẫu đếm:

```cpp
long long count_pairs_at_most(const vector<long long>& a, long long limit) {
    if (limit < 0) return 0;
    int left = 0;
    long long count = 0;

    for (int right = 0; right < static_cast<int>(a.size()); ++right) {
        while (a[right] - a[left] > limit) {
            ++left;
        }
        count += right - left;
    }
    return count;
}
```

Tiền điều kiện là `a` đã không giảm và các phép hiệu nằm trong kiểu số. Với `limit ≥ 0`, cửa sổ một phần tử có khoảng cách `0`, nên vòng thu hẹp dừng chậm nhất tại `left == right`. Khi dãy rỗng, vòng ngoài không chạy và hàm trả `0`.

### Vì sao cộng right-left thay vì cộng thêm 1?

Các đầu trái hợp lệ của một cặp là:

```text
left, left + 1, ..., right - 1
```

Không có cặp `(right,right)`, nên số lượng là `right - left`.

Công thức `right - left + 1` thường đếm các đoạn con không rỗng kết thúc tại `right`, nhưng đây là bài đếm cặp hai chỉ số khác nhau. Chép công thức từ bài cửa sổ khác có thể thêm sai một cặp tự ghép ở mỗi bước.

## 6. Lần theo hàm đếm trên ví dụ

Với `[1,2,4,4,7]`, `D = 2`:

| `right` | `a[right]` | `left` sau thu hẹp | Số cặp thêm `right-left` |
|---:|---:|---:|---:|
| 0 | 1 | 0 | 0 |
| 1 | 2 | 0 | 1 |
| 2 | 4 | 1 | 1 |
| 3 | 4 | 1 | 2 |
| 4 | 7 | 4 | 0 |
| Tổng | — | — | 4 |

Khi `D = 3`, số cặp thêm theo từng đầu phải là:

```text
0,1,2,3,2
```

Tổng bằng `8`.

Hai phần tử `4` ở hai vị trí vẫn tạo một cặp khoảng cách `0`, và mỗi số `4` còn tạo các cặp riêng với những vị trí khác. Không gọi `unique` để bỏ chúng khỏi dãy trước khi đếm.

### Chứng minh tính đúng

Sau vòng thu hẹp, `left` là vị trí nhỏ nhất thỏa khoảng cách với đầu phải. Mọi vị trí trước nó vi phạm, mọi vị trí trong `[left,right)` thỏa. Nhóm cặp được cộng vì vậy đúng và đủ cho `right`.

Mỗi cặp có một chỉ số phải duy nhất, nên cộng qua các đầu phải không đếm lặp. Mỗi con trỏ tăng không quá `n` lần, nên một lần đếm mất `O(n)` thời gian và bộ nhớ phụ hằng số ngoài dãy đã sắp.

## 7. Chọn cận và ghép tìm kiếm nhị phân

Mọi khoảng cách là số nguyên không âm. Sau sắp:

```text
lower = 0
upper = a[n - 1] - a[0]
```

Cận trên chứa mọi cặp nên `F(upper)` bằng tổng số cặp và ít nhất `k` theo tiền điều kiện. Đáp án tồn tại trong khoảng đóng `[lower,upper]`.

Tìm điểm đúng đầu tiên:

```cpp
while (lower < upper) {
    long long middle = lower + (upper - lower) / 2;
    if (count_pairs_at_most(a, middle) >= k) {
        upper = middle;
    } else {
        lower = middle + 1;
    }
}
```

Bất biến: giá trị khoảng cách nhỏ thứ `k` luôn nằm trong `[lower,upper]`, đầu phải đủ số cặp.

- Nếu `F(middle) ≥ k`, thứ hạng cần tìm không lớn hơn `middle`; giữ cả `middle` ở nửa trái.
- Nếu `F(middle) < k`, mọi ngưỡng không lớn hơn nó cũng chưa đủ; bỏ tới `middle`.

Khoảng số nguyên ngắn lại ở mỗi bước, nên khi hai đầu bằng nhau, đó là đáp án.

Không cần cận dưới phải là ngưỡng sai. Nếu có đủ cặp bằng giá trị, đáp án có thể là `0` và predicate đúng ngay tại đầu trái. Khung đang giữ một khoảng chứa đáp án, khác với khung dùng một biên ảo chắc sai.

## 8. Chương trình C++17 hoàn chỉnh

Đầu vào gồm `n`, `k`, rồi `n` giá trị theo giới hạn đã nêu. In khoảng cách nhỏ thứ `k`.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

long long count_pairs_at_most(const vector<long long>& a, long long limit) {
    if (limit < 0) return 0;
    int left = 0;
    long long count = 0;

    for (int right = 0; right < static_cast<int>(a.size()); ++right) {
        while (a[right] - a[left] > limit) {
            ++left;
        }
        count += right - left;
    }
    return count;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long k;
    cin >> n >> k;
    vector<long long> a(n);
    for (long long& value : a) cin >> value;
    sort(a.begin(), a.end());

    long long lower = 0;
    long long upper = a.back() - a.front();

    while (lower < upper) {
        long long middle = lower + (upper - lower) / 2;
        if (count_pairs_at_most(a, middle) >= k) {
            upper = middle;
        } else {
            lower = middle + 1;
        }
    }

    cout << lower << '\n';
}
```

Ví dụ:

```text
5 6
1 2 4 4 7
```

Đầu ra:

```text
3
```

Chương trình giả sử `n ≥ 2` và thứ hạng hợp lệ. Với một API mở rộng cho `n < 2`, cần báo không có cặp hoặc xử lý theo hợp đồng khác, không đọc `front/back` của mảng rỗng.

### Tổng độ phức tạp

- Sắp một lần: `O(n log n)`.
- Một checker: `O(n)`.
- Số checker: `O(log(V + 1))` theo độ rộng số nguyên, với `V = max(a) - min(a)`.

Một cách ghi đủ cả trường hợp `V = 0` là:

```text
O(n log n + n · (1 + log(V + 1)))
```

Khi mọi giá trị bằng nhau, khoảng đầu đã rộng `0` nên vòng nhị phân không cần chạy; phần đọc và sắp vẫn tồn tại.

Bộ nhớ dữ liệu là `O(n)`, không lưu danh sách mọi cặp. Bộ nhớ phụ của thao tác sắp cần tính theo cách triển khai được dùng nếu đang đối chiếu chi tiết giới hạn.

### Kiểu số

Số cặp có thể là `19999900000`, nên `k` và bộ đếm dùng `long long`. Các giá trị được lưu bằng `long long`, phép hiệu không vượt `2·10⁹` theo miền bài và nằm trong kiểu này.

Cách tính tổng số cặp để kiểm tra đầu vào cần đưa phép nhân sang kiểu rộng từ đầu:

```cpp
long long pair_count = 1LL * n * (n - 1) / 2;
```

Nếu đổi miền giá trị gần giới hạn hai đầu `long long`, hiệu hai giá trị có thể không còn vừa kiểu. Kiểu chứa từng phần tử không tự bảo đảm chứa mọi hiệu của chúng.

## 9. Có thể dừng đếm khi đã đạt k

Khung tìm kiếm chỉ cần biết `F(D) ≥ k`, không nhất thiết cần toàn bộ `F(D)`.

Vì mỗi số cặp thêm vào không âm, có thể trả `true` ngay khi bộ đếm đã đạt `k`. Phần chưa xét không thể làm số cặp giảm.

Một giao diện phù hợp có thể là:

```text
has_at_least_k_pairs(D)
```

thay vì một hàm mang tên “đếm mọi cặp” nhưng trả một số đã bị chặn mà bộ gọi lại tưởng là kết quả chính xác.

Nếu tự chặn số đếm để tránh tăng quá mục tiêu, phải làm an toàn ngay trước phép cộng theo giới hạn số học. Trong miền của ví dụ, `long long` đã đủ cho tổng mọi cặp, nên tối ưu dừng sớm chủ yếu giảm công việc trên một số lần gọi.

Tuy nhiên, đầu trái và bộ đếm vẫn phải được khởi tạo lại ở mỗi checker. Các ngưỡng trong nhị phân không được thử theo thứ tự tăng; giữ một con trỏ từ ngưỡng trước rồi chỉ cho tiến có thể làm sai.

## 10. Thay quét hai con trỏ bằng tìm biên: một cách đối chứng

Trên dãy đã sắp và một ngưỡng `D`, với mỗi `right`, có thể tìm vị trí đầu tiên trong phần trước có:

```text
a[i] ≥ a[right] - D
```

Dùng `lower_bound` trong đoạn trước hoặc tới vị trí hiện tại để xác định biên, rồi cộng số vị trí hợp lệ trước `right`.

Mỗi đầu phải cần một tìm kiếm `O(log n)`, nên một checker tốn `O(n log n)`. Cách này có thể đơn giản để đối chứng biên trên các ca vừa, nhưng khi đặt trong nhị phân đáp án thì tổng có thêm hệ số logarithm theo `n`.

Hai con trỏ tiết kiệm vì biên tìm được ở `right` sau không nằm bên trái biên của `right` trước. Nó dùng lại **thứ tự các truy vấn biên trong cùng một checker**, không dùng lại trạng thái giữa các ngưỡng khác nhau.

Đây là một mẫu kết hợp phổ biến:

```text
Nhiều lần lower_bound độc lập
    → nhận ra vị trí kết quả đơn điệu theo thứ tự xử lý
    → thay bằng một con trỏ chỉ tiến
```

Không thực hiện thay thế nếu các khóa tìm kiếm tăng giảm tùy ý. Tính đơn điệu của chuỗi khóa và tập dữ liệu được giữ ổn định là phần cần chứng minh.

## 11. Tiền tố và nhị phân trên mảng không âm

Xét một bài khác: cho dãy số nguyên không âm, với mỗi đầu trái tìm đầu phải xa nhất sao cho tổng đoạn không vượt `S ≥ 0`.

Xây tổng tiền tố:

```text
P[0] = 0
P[r] = tổng r phần tử đầu
```

Với đoạn nửa mở `[l,r)`:

```text
sum(l,r) = P[r] - P[l]
```

Vì giá trị không âm, `P` không giảm. Với `l` cố định, các đầu phải hợp lệ có:

```text
P[r] ≤ P[l] + S
```

Có thể dùng `upper_bound` trên phần tiền tố phù hợp rồi lấy biên cuối còn thỏa. Mỗi đầu trái làm `O(log n)`, tổng `O(n log n)` sau tiền xử lý.

Khi đầu trái tăng, phần tử bị bỏ không âm, nên đầu phải hợp lệ xa nhất không cần đi lùi. Có thể thay các tìm kiếm độc lập bằng một con trỏ phải, đồng thời dùng tiền tố hoặc một tổng cửa sổ cập nhật để kiểm tra mỗi bước.

Nếu chỉ cần tổng cửa sổ hiện tại, giữ một biến tổng có thể đủ và bỏ bảng tiền tố. Nếu còn nhiều truy vấn tổng tùy ý khác, bảng tiền tố vẫn có vai trò riêng. Không bắt buộc ghép mọi kỹ thuật khi một phần không còn cần thiết.

### Điều kiện số âm phá lớp nào?

Tổng tiền tố và công thức hiệu vẫn đúng khi có số âm. Nhưng `P` không còn không giảm, nên tìm biên trực tiếp bằng `upper_bound` trên toàn bảng không còn hợp lệ. Biên đầu phải tối đa cũng không mặc nhiên đơn điệu theo mẫu cửa sổ cũ.

Đây là lý do phải kiểm tra giả thiết của từng lớp, không kết luận rằng “có tiền tố thì luôn nhị phân được”.

## 12. Nhị phân độ dài hay tìm trực tiếp bằng cửa sổ?

Với số không âm, có thể định nghĩa:

```text
exists_length(L): có đoạn dài L có tổng không quá S không?
```

Với `S ≥ 0`, nếu có một đoạn hợp lệ dài `L > 0`, bỏ một đầu tạo một đoạn ngắn hơn không có tổng lớn hơn. Vì thế tính tồn tại theo độ dài có hướng đúng rồi sai, kể cả quy ước độ dài `0` là khả thi trong giao diện quyết định.

Mỗi lần kiểm tra một độ dài có thể quét các cửa sổ cố định bằng tổng tiền tố trong `O(n)`, rồi nhị phân cho tổng `O(n log n)`.

Nhưng nếu chỉ cần độ dài dài nhất có tổng không quá `S` trên mảng không âm, một cửa sổ biến độ dài có thể tìm trực tiếp trong `O(n)`. Trong trường hợp đó, thêm nhị phân không tạo lợi thế về bậc.

Ngược lại, bài khoảng cách thứ `k` ở phần chính không chỉ cần một cửa sổ dài nhất. Một lần quét đếm ở một ngưỡng trả lời được một predicate, còn giá trị khoảng cách đáp án chưa được tạo trực tiếp từ một biên duy nhất. Nhị phân có vai trò rõ ràng ở đó.

Câu hỏi trước khi ghép là: lớp ngoài đang giải một điều kiện chưa biết nào mà một lần quét chưa trả trực tiếp?

## 13. Những dữ liệu tiền xử lý nên giữ ổn định

Sắp xếp, nén hoặc tiền tố thường được làm một lần trước vòng nhị phân. Checker chỉ đọc dữ liệu đó và dùng trạng thái cục bộ.

Các lỗi cần tránh:

- Sắp lại cùng mảng ở mỗi lần kiểm tra dù không có thay đổi.
- Sao chép toàn bộ cấu trúc chỉ để đọc trong checker mà chưa tính chi phí.
- Xóa phần tử hoặc sửa giá trị rồi lần thử sau không còn cùng bài toán.
- Một mảng tần suất hoặc đánh dấu không được đặt lại cho ngưỡng mới.
- Bộ nhớ đệm dùng khóa chỉ có ngưỡng nhưng bỏ dữ liệu hoặc cấu hình khác.

Tiền xử lý có ý nghĩa khi nó giữ đúng một biểu diễn dùng chung cho mọi ngưỡng. Nếu chính dữ liệu thay đổi giữa các câu hỏi, cần xem phần nào còn hiệu lực và phần nào phải xây lại.

Với bài thứ hạng chính, dãy đã sắp giữ nguyên suốt nhị phân. Mỗi `count_pairs_at_most` chỉ tạo `left`, `count` mới. Điều này giúp kết quả là hàm của đúng dãy và ngưỡng hiện tại.

## 14. Oracle cho khoảng cách thứ k trên miền nhỏ

Với `n` nhỏ, duyệt mọi cặp, lưu khoảng cách rồi sắp:

```python
def kth_distance_bruteforce(values, rank):
    distances = []
    for first in range(len(values)):
        for second in range(first + 1, len(values)):
            distances.append(abs(values[first] - values[second]))
    distances.sort()
    return distances[rank - 1]
```

Hàm giả sử `n ≥ 2` và `rank` hợp lệ. Thời gian, bộ nhớ tăng theo số cặp nên chỉ dùng miền nhỏ làm đối chứng.

Kiểm tra từng lớp:

1. Với mọi `D` nhỏ cần thiết, so số cặp của checker với duyệt cặp trực tiếp.
2. Xác nhận số đếm không giảm khi `D` tăng.
3. So kết quả nhị phân cuối với phần tử thứ `k` của oracle.

Chỉ kiểm tra đơn điệu chưa đủ: một hàm luôn trả tổng số cặp cũng không giảm nhưng có thể sai ở mọi ngưỡng nhỏ.

Các ca có đáp án rõ:

| Dãy và thứ hạng | Đáp án | Điều muốn kiểm tra |
|---|---:|---|
| `[1,6]`, `k = 1` | 5 | Một cặp duy nhất |
| `[4,4]`, `k = 1` | 0 | Cặp bằng nhau |
| `[1,1,6]`, `k = 2` | 5 | Tính lặp theo chỉ số |
| `[1,2,4,4,7]`, `k = 6` | 3 | Số đếm nhảy qua `k` |
| `[-5,-2,3]`, `k = 2` | 5 | Số âm và hiệu sau sắp |
| Mọi phần tử bằng nhau | 0 với mọi `k` hợp lệ | Khoảng nhị phân rộng 0 |
| `k = 1` | Khoảng cách nhỏ nhất | Biên thứ hạng đầu |
| `k = n(n - 1)/2` | `max-min` | Biên thứ hạng cuối |

Giữ nguyên mọi phần tử trùng trong oracle và bản nhanh. Nếu một bản bỏ trùng, bạn không còn so cùng đa tập cặp.

## 15. Đánh giá thời gian và bộ nhớ toàn lời giải

Các sai lầm khi báo độ phức tạp thường là:

| Cách báo thiếu | Phần bị bỏ quên |
|---|---|
| “Hai con trỏ O(n)” | Sắp trước và nhiều lần gọi trong nhị phân |
| “Truy vấn tiền tố O(1)” | Xây bảng, số lần quét và dữ liệu đang giữ |
| “Mỗi lower_bound O(log n)” | Số lượng tìm biên trong mỗi checker và số checker |
| “Không lưu mọi cặp nên O(1)” | Vẫn giữ mảng đầu, bản sao hoặc vùng sắp |
| “Nhị phân 31 lần luôn đúng” | Phụ thuộc độ rộng miền nguyên và kiểu số của bài |

Với miền khoảng cách của ví dụ, `V ≤ 2·10⁹`, số lần kiểm tra nhỏ theo logarithm của miền. Nếu đổi miền, cận số vòng cũng cần được xem lại. Với số thực, cách dừng phải theo sai số và độ chính xác, không giữ nguyên điều kiện số nguyên.

Khi đo, lưu phiên bản công cụ, lệnh, tệp đầu vào và các pha như sắp/tiền xử lý, checker, xuất. Các số đo chỉ được ghi sau khi thực hiện; không suy ra một mức giây cố định từ công thức `O(n log V)`.

Trước khi đo lớn, kiểm tra tính đúng trên miền nhỏ. Một checker dừng sớm sai có thể trông rất nhanh vì không hoàn tất cùng công việc.

## 16. Khoanh vùng khi kết quả chấm sai

Nếu Wrong Answer ở bài khoảng cách thứ `k`, ưu tiên:

- Đã sắp trước khi dùng hiệu và con trỏ chưa?
- Có giữ các phần tử trùng theo chỉ số không?
- Đang đếm `≤ D` hay `< D`?
- Có cộng `right-left`, tránh cặp tự ghép không?
- Predicate là `count >= k`, không phải `== k`?
- Hai cận có bao `0` và khoảng cách lớn nhất không?
- Bộ đếm và thứ hạng có đủ rộng không?
- Checker có trạng thái mới cho mỗi ngưỡng không?

Nếu Runtime Error, kiểm tra `n ≥ 2` trước `front/back`, chỉ số `left` khi ngưỡng âm và miền tạo giá trị trung gian. Nếu Time Limit Exceeded, xem có đang tính mọi cặp, sắp lại ở mỗi checker hoặc dùng tìm biên độc lập dù có thể quét tuyến tính không.

Lưu ca sai và ngưỡng đầu tiên mà checker lệch oracle. Nếu checker đúng từng ngưỡng nhưng đáp án cuối sai, phần cần xét là cận và cập nhật nhị phân. Tách các lớp giúp tránh sửa một phần đã đúng.

## 17. Bài tập tự luyện

### Bài 1 — Giữ đa tập khoảng cách

Với `[1,1,6]`, liệt kê ba khoảng cách theo cặp chỉ số. Vì sao bỏ một số `1` trước khi đếm làm sai bài thứ hạng?

### Bài 2 — Dấu của predicate

Với `[1,2,4,4,7]`, biết `F(2) = 4`, `F(3) = 8`, `k = 6`. Vì sao câu hỏi `F(D) == k` không phải predicate thích hợp? Đáp án thật là gì?

### Bài 3 — Số cặp theo đầu phải

Giả sử tại một `right`, đầu trái nhỏ nhất hợp lệ là `left`. Vì sao số cặp được thêm là `right-left`, khác với số đoạn không rỗng trong cùng cửa sổ?

### Bài 4 — Cận trên

Vì sao `max(a)-min(a)` luôn đủ cặp cho mọi `k` hợp lệ? Cận dưới `0` có bắt buộc là một ngưỡng sai không trong khung của bài?

### Bài 5 — Tiền tố có số âm

Tổng tiền tố vẫn tính đúng khi mảng có số âm. Vì sao không được vì thế dùng `upper_bound` trực tiếp trên toàn mảng tiền tố để tìm tổng đoạn không quá ngưỡng?

### Bài 6 — Thêm nhị phân khi không cần

Với mảng không âm, muốn độ dài đoạn dài nhất có tổng không quá `S ≥ 0`, một cửa sổ có thể giải `O(n)`. Nhị phân độ dài với checker `O(n)` có cận gì và có lợi hơn về bậc không?

### Bài 7 — Kiểm tra từng lớp

Nếu checker trả đúng số cặp cho mọi ngưỡng của một ca nhỏ nhưng nhị phân trả sai thứ hạng, nên ưu tiên kiểm tra phần nào? Nếu chỉ kiểm tra đáp án cuối thì thông tin này bị mất thế nào?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Các khoảng cách là `0`, `5`, `5`. Bỏ một số `1` làm mất một đối tượng và các cặp liên quan, đổi số lượng cùng thứ hạng của đa tập cần xét.

**Bài 2.** Số đếm có thể nhảy qua `6`, nên không có giá trị bằng đúng `6` dù đáp án tồn tại. Cần `F(D) ≥ 6`; điểm đầu là `3`.

**Bài 3.** Đầu trái là mọi vị trí từ `left` đến `right - 1`, vì hai chỉ số phải khác nhau. Đoạn một phần tử `[right,right]` là một đoạn nhưng không tạo cặp hợp lệ, nên không cộng thêm `1`.

**Bài 4.** Mọi khoảng cách đều không vượt hiệu cực trị, nên số cặp tại đó bằng toàn bộ `n(n - 1)/2`. Cận dưới `0` có thể đã đúng khi có cặp bằng nhau; bất biến của khung chỉ cần đáp án nằm trong khoảng và đầu phải đủ cặp.

**Bài 5.** `upper_bound` cần đoạn dữ liệu có thứ tự hoặc phân hoạch đúng theo phép so. Số âm có thể làm tiền tố tăng rồi giảm, phá điều kiện đó dù đẳng thức hiệu vẫn đúng.

**Bài 6.** Cận là `O(n log n)` theo miền độ dài, cộng phần tiền xử lý nếu có. Không tốt hơn về bậc khi cửa sổ trực tiếp `O(n)` đã trả đúng mục tiêu.

**Bài 7.** Kiểm tra `k`, hướng predicate, hai cận và các bước cập nhật, vì lớp đếm đã được xác nhận trên ca đó. Chỉ nhìn một kết quả cuối không cho biết bất đồng bắt đầu ở checker hay lớp tìm kiếm bên ngoài.

## 19. Danh sách tự kiểm tra trước khi nộp

1. Tiền xử lý có giữ đúng không gian nghiệm và thông tin thứ tự mà bài yêu cầu không?
2. Chuyển động con trỏ có được chứng minh đơn điệu sau tiền xử lý không?
3. Một lần quét đếm cặp, đếm đoạn hay trả một giá trị tối ưu nào?
4. Mỗi nhóm được cộng có đúng số lượng và không đếm lặp không?
5. Predicate theo ngưỡng có hướng đúng và xử lý được các giá trị lặp không?
6. Cận cùng khung nhị phân có bất biến rõ ràng không?
7. Mỗi checker có trạng thái độc lập khi ngưỡng được thử tăng giảm không theo thứ tự không?
8. Tổng độ phức tạp đã gồm sắp, tiền tố và mọi lần gọi checker chưa?
9. Kiểu số chứa được giá trị, hiệu, số cặp và phép tính cận không?
10. Đã kiểm tra từng lớp với oracle trên miền nhỏ trước khi đo tải lớn chưa?

Kết hợp kỹ thuật hiệu quả bắt đầu bằng cách giải thích công việc của từng lớp. Khi tiền xử lý tạo đúng thứ tự, hai con trỏ khai thác được biên chỉ tiến, và nhị phân giải đúng ngưỡng chưa biết, lời giải vừa nhanh vừa có cấu trúc đủ rõ để chứng minh và gỡ lỗi.