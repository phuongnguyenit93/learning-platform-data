# Kết hợp sliding window với multiset hoặc deque

Hai con trỏ xác định cửa sổ đang xét, nhưng không tự tính được mọi thông tin bên trong nó. Tổng có thể cập nhật bằng cộng phần tử mới và trừ phần tử cũ. Cực đại, cực tiểu thì khó hơn: khi phần tử lớn nhất rời cửa sổ, cần biết phần tử nào sẽ thay thế nó.

Có hai hướng thường dùng. `multiset` giữ mọi lần xuất hiện theo thứ tự, hỗ trợ thêm và xóa một phần tử với chi phí logarithm. Deque đơn điệu chỉ giữ những ứng viên còn có thể trở thành cực trị, đạt thời gian tuyến tính tổng cộng khi cửa sổ dịch theo một chiều.

Bài học trình bày cách ghép từng cấu trúc với cửa sổ cố định và cửa sổ biến độ dài, nhấn mạnh điều kiện loại ứng viên, thời điểm hết hạn và giá trị trùng nhau.

## 1. Tách hai nhiệm vụ của lời giải

Một lời giải cửa sổ thường có:

1. **Quy tắc di chuyển biên:** thêm bên phải, khi nào bỏ bên trái, cửa sổ nào cần ghi nhận.
2. **Cấu trúc duy trì thống kê:** tổng, tần suất, max, min hoặc một đại lượng khác.

Cấu trúc trả max/min đúng chưa chứng minh được quy tắc hai con trỏ. Ngược lại, biết đầu trái chỉ tiến chưa bảo đảm thống kê vẫn đúng sau một lần xóa.

Ví dụ, với cửa sổ cố định dài `k`, biên được xác định sẵn. Với bài tìm đoạn dài nhất có `max - min ≤ limit`, phải chứng minh thêm rằng thu hẹp bên trái làm điều kiện dễ thỏa hơn và những đầu trái đã loại không thể quay lại thành một nghiệm cần xét khi mở rộng phải.

Hãy kiểm tra riêng hai lớp này trong cả chứng minh lẫn kiểm thử.

## 2. Cửa sổ cố định và bài toán cực đại

Cho dãy `a[0..n)` và `1 ≤ k ≤ n`. Với mỗi đoạn liên tiếp dài `k`, in giá trị lớn nhất.

Ví dụ:

```text
a = [4,2,2,5,1,5]
k = 3
```

Các cửa sổ và kết quả:

| Đoạn chỉ số không gốc | Phần tử | Cực đại |
|---|---|---:|
| `[0,2]` | `4,2,2` | 4 |
| `[1,3]` | `2,2,5` | 5 |
| `[2,4]` | `2,5,1` | 5 |
| `[3,5]` | `5,1,5` | 5 |

Có `n - k + 1` kết quả. Quét lại `k` phần tử cho mỗi cửa sổ mất `O(nk)` trong trường hợp xấu nhất.

Nếu chỉ giữ một biến `maximum`, việc bỏ phần tử cũ không đủ để cập nhật nó. Khi cực đại cũ hết hạn, các phần tử trước đây không phải cực đại vẫn có thể cần được chọn làm cực đại mới.

## 3. Multiset: giữ đủ mọi lần xuất hiện

Trong C++, `multiset` giữ nhiều phần tử bằng nhau và có thứ tự theo bộ so sánh. Với thứ tự tăng thông thường:

```text
*window.begin()  là giá trị nhỏ nhất
*window.rbegin() là giá trị lớn nhất
```

Chỉ lấy các giá trị này khi container không rỗng.

Một mẫu cho cực đại cửa sổ cố định:

```cpp
vector<long long> maxima_with_multiset(
    const vector<long long>& a,
    int k
) {
    multiset<long long> window;
    vector<long long> result;

    for (int right = 0; right < static_cast<int>(a.size()); ++right) {
        window.insert(a[right]);

        if (right >= k) {
            auto removed = window.find(a[right - k]);
            window.erase(removed);
        }

        if (right >= k - 1) {
            result.push_back(*window.rbegin());
        }
    }
    return result;
}
```

Đoạn mẫu cần các header và khai báo không gian tên phù hợp, có tiền điều kiện `1 ≤ k ≤ a.size()`. `find` tìm được phần tử cũ vì cấu trúc đang giữ đúng mọi lần xuất hiện của cửa sổ; nếu đang phát triển một giao diện không có bảo đảm đó, cần kiểm tra kết quả khác `end()` trước khi xóa iterator.

Trước khi ghi một kết quả, container chứa đúng các giá trị tại chỉ số từ `right - k + 1` đến `right`. Thêm phần tử mới rồi xóa đúng một phần tử rời cửa sổ duy trì bất biến này.

### Giá trị trùng: xóa một lần khác xóa mọi lần

```cpp
window.erase(value);
```

với overload theo khóa có thể xóa mọi phần tử bằng `value`. Khi cửa sổ chỉ mất một vị trí, đó thường là hành vi sai.

Dùng:

```cpp
auto it = window.find(value);
window.erase(it);
```

để xóa đúng một lần xuất hiện đã được bảo đảm tồn tại.

Với cửa sổ có `[5,5,1]`, bỏ một số `5` vẫn phải giữ số `5` còn lại. Xóa theo khóa làm mất cả hai và có thể trả cực đại `1` sai.

Nếu cần phân biệt chính xác chỉ số ngoài giá trị, có thể lưu cặp `(giá trị,chỉ số)` rồi xóa đúng cặp. Cách đó cũng thể hiện danh tính của từng lần xuất hiện, nhưng tốn thêm dữ liệu so với chỉ lưu giá trị.

### Chi phí

Mỗi phần tử được thêm và xóa một lần. Các thao tác tìm, thêm theo cấu trúc có thứ tự có chi phí logarithm theo kích thước, nên tổng thời gian của cách trên là `O(n log k)`, bộ nhớ cho cửa sổ `O(k)`, ngoài danh sách kết quả nếu lưu.

Cách này dễ mở rộng khi cần các thao tác theo thứ tự mà deque cực trị không hỗ trợ. Tuy nhiên, một `multiset` thông thường không tự cung cấp phần tử hạng `k` trong `O(log n)` chỉ bằng cách tiến iterator; cần phân tích riêng nếu bài hỏi trung vị hoặc thống kê thứ tự khác.

## 4. Deque đơn điệu: giữ ứng viên còn có ích

Deque là hàng đợi hai đầu, hỗ trợ thêm và bỏ ở cả đầu lẫn cuối. Trong bài cực đại, giữ **chỉ số** của các ứng viên sao cho:

- Chỉ số tăng dần từ đầu tới cuối.
- Giá trị tương ứng giảm dần nếu loại cả ứng viên bằng nhau cũ.
- Mọi chỉ số còn nằm trong cửa sổ hiện tại.

Đầu deque là chỉ số của cực đại.

### 4.1. Vì sao được bỏ một phần tử nhỏ hơn ở cuối?

Giả sử `i < j`, `a[i] ≤ a[j]`, và cả hai đang có thể thuộc các cửa sổ tương lai. Phần tử `j`:

- Không nhỏ hơn `i`.
- Đến sau, nên hết hạn không sớm hơn `i` khi đầu trái chỉ đi sang phải.

Trong mọi cửa sổ tương lai có chứa `i` và đã chứa `j`, `j` ít nhất tốt bằng `i` để làm cực đại. Khi `j` hết hạn, `i` cũ hơn cũng đã hết hạn. Vì vậy `i` không còn cần làm một ứng viên cực đại.

Có thể bỏ các ứng viên ở cuối trong khi giá trị của chúng không lớn hơn phần tử mới. Điều này không phải bỏ phần tử khỏi mảng; chỉ bỏ chúng khỏi danh sách ứng viên cho thống kê max.

### 4.2. Điều kiện về cách dịch cửa sổ

Lập luận phụ thuộc việc thêm chỉ số mới theo thứ tự và không đưa đầu trái quay lại để cần một phần tử đã hết hạn. Nếu có truy vấn cửa sổ tùy ý theo thứ tự bất kỳ, deque đã bỏ ứng viên không tự hỗ trợ khôi phục những trạng thái quá khứ.

Đây là cấu trúc cho một lịch truy cập phù hợp, không thay thế mọi cấu trúc truy vấn đoạn tĩnh hoặc động.

## 5. Cài đặt deque cho cực đại cửa sổ cố định

```cpp
vector<long long> maxima_with_deque(
    const vector<long long>& a,
    int k
) {
    deque<int> candidates;
    vector<long long> result;

    for (int right = 0; right < static_cast<int>(a.size()); ++right) {
        while (!candidates.empty() && candidates.front() <= right - k) {
            candidates.pop_front();
        }

        while (!candidates.empty()
               && a[candidates.back()] <= a[right]) {
            candidates.pop_back();
        }
        candidates.push_back(right);

        if (right >= k - 1) {
            result.push_back(a[candidates.front()]);
        }
    }
    return result;
}
```

Tiền điều kiện vẫn là `1 ≤ k ≤ a.size()`. Cần `<deque>` cùng các header của vector và kiểu dữ liệu trong chương trình đầy đủ.

Tại bước `right`, cửa sổ dài `k` nếu đã đủ phần tử là:

```text
[right - k + 1, right]
```

Vì vậy chỉ số `≤ right - k` đã hết hạn. Không dùng `< right - k`, vì như thế một phần tử vừa rời cửa sổ còn ở lại thêm một bước.

Deque giữ chỉ số thay vì chỉ giá trị để biết chính xác ứng viên nào đã ra ngoài. Các giá trị bằng nhau ở nhiều vị trí có thể có thời điểm hết hạn khác nhau.

### Lần theo dãy ví dụ

Với `[4,2,2,5,1,5]`, `k = 3`, dùng cặp `chỉ số:giá trị`:

| `right` | Deque sau thêm và bỏ ứng viên | Kết quả nếu đủ cửa sổ |
|---:|---|---:|
| 0 | `0:4` | — |
| 1 | `0:4, 1:2` | — |
| 2 | `0:4, 2:2` | 4 |
| 3 | `3:5` | 5 |
| 4 | `3:5, 4:1` | 5 |
| 5 | `5:5` | 5 |

Khi thêm số `2` mới ở vị trí `2`, bản sao cũ bị loại khỏi ứng viên, nhưng vị trí mới thay nó vì sống lâu hơn và có cùng giá trị. Khi thêm `5`, các ứng viên nhỏ hơn ở cuối không còn cần thiết.

## 6. Chứng minh tính đúng và thời gian khấu hao

### Đúng cực đại

Sau mỗi bước:

- Các chỉ số hết hạn đã bị bỏ ở đầu.
- Giá trị các ứng viên giảm dần theo deque.
- Một phần tử bị bỏ ở cuối luôn có một phần tử đến sau không nhỏ hơn nó làm nhân chứng thay thế.

Nếu một phần tử không còn trong deque nhưng vẫn thuộc cửa sổ, lần theo các nhân chứng thay thế dẫn tới một ứng viên còn sống có giá trị ít nhất bằng nó. Do đó không thể mất một giá trị lớn hơn mọi ứng viên còn lại.

Đầu deque có giá trị lớn nhất trong các ứng viên vì thứ tự giảm. Kết hợp hai điều, đó là cực đại của toàn cửa sổ.

### Vì sao vòng while không làm thành O(n²)?

Một chỉ số:

1. Được thêm vào cuối đúng một lần.
2. Bị lấy ra nhiều nhất một lần, hoặc ở đầu do hết hạn, hoặc ở cuối do bị ứng viên mới trội hơn.

Tổng số lần thêm và bỏ trên toàn dãy là `O(n)`, dù một bước đơn lẻ có thể bỏ nhiều ứng viên. Vì vậy phần xử lý deque là `O(n)` thời gian tổng cộng, thường gọi là phân tích khấu hao.

Bộ nhớ cho deque không vượt số phần tử cửa sổ, tức `O(k)` với cửa sổ cố định. Nếu giữ mọi kết quả vào vector, danh sách đầu ra còn cần `O(n - k + 1)` phần tử. Muốn báo bộ nhớ phụ cửa sổ `O(k)`, phải phân biệt nó với bộ nhớ giữ kết quả hoặc xuất lần lượt thay vì lưu toàn bộ.

## 7. Giá trị bằng nhau và quy tắc chọn vị trí cực đại

Trong mã max, điều kiện:

```text
a[back] ≤ a[new]
```

loại cả phần tử cũ bằng giá trị, nên giữ đại diện mới hơn. Nếu chỉ hỏi giá trị cực đại, điều này an toàn và thường giúp deque ngắn hơn.

Nếu đổi thành `<`, có thể giữ nhiều bản sao bằng nhau; giá trị cực đại vẫn đúng nếu quản lý hết hạn bằng chỉ số. Nhưng khi đầu ra là **chỉ số** cực đại và có quy tắc hòa, hai phiên bản có hành vi khác:

- Loại bằng nhau cũ ưu tiên vị trí mới hơn trong các ứng viên cực đại.
- Giữ bằng nhau có thể giúp trả vị trí sớm hơn còn trong cửa sổ.

Hãy đọc xem đề cần giá trị, bất kỳ vị trí đạt max, vị trí trái nhất hay phải nhất. Quy tắc loại trội phải giữ đúng yêu cầu phụ, không chỉ đúng giá trị chính.

Với cực tiểu, đảo hướng so sánh: bỏ ở cuối khi giá trị cũ không nhỏ hơn giá trị mới nếu muốn giữ đại diện mới bằng nhau.

## 8. Cửa sổ biến độ dài: đoạn dài nhất có max-min không quá ngưỡng

### Đặc tả

Cho:

```text
0 ≤ n ≤ 200000
|a[i]| ≤ 10¹²
0 ≤ limit ≤ 2·10¹²
```

Tìm độ dài lớn nhất của một đoạn con có:

```text
max(segment) - min(segment) ≤ limit
```

Đoạn được chọn phải không rỗng nếu dãy có một nghiệm; với dãy rỗng trả `0`. Vì `limit ≥ 0`, mọi đoạn một phần tử đều hợp lệ.

Ví dụ:

```text
a = [8,2,4,7]
limit = 4
```

Đoạn `[2,4]` có hiệu `2`, đoạn `[4,7]` có hiệu `3`, đều dài `2`. Mọi đoạn dài `3` đều vi phạm, nên đáp án là `2`.

### Vì sao hai con trỏ phù hợp?

Bỏ phần tử không thể làm max tăng hoặc min giảm, nên hiệu `max-min` không tăng khi thu hẹp. Thêm phần tử không thể làm max giảm hoặc min tăng, nên hiệu không giảm khi mở rộng.

Với mỗi đầu phải, các đầu trái hợp lệ tạo một hậu tố liên tiếp. Một đầu trái đã không hợp lệ không thể được cứu chỉ bằng thêm phần tử bên phải. Vì vậy `left` chỉ cần đi tới.

Cần cấu trúc trả cả min và max trong lúc thêm, bỏ. Có thể dùng một `multiset` hoặc hai deque đơn điệu.

## 9. Bản multiset cho cửa sổ biến độ dài

Mẫu chính:

```cpp
multiset<long long> window;
int left = 0;
int best = 0;

for (int right = 0; right < n; ++right) {
    window.insert(a[right]);

    while (*window.rbegin() - *window.begin() > limit) {
        auto it = window.find(a[left]);
        window.erase(it);
        ++left;
    }

    best = max(best, right - left + 1);
}
```

Với tiền điều kiện `limit ≥ 0`, quá trình thu hẹp dừng trước khi phải loại phần tử cuối cùng: cửa sổ một phần tử có hiệu `0`. Vì thế tại mỗi lần đánh giá hiệu, container vẫn không rỗng.

Nếu mở rộng giao diện cho `limit < 0`, không có đoạn không rỗng nào hợp lệ; nên xử lý riêng thay vì cho vòng lặp đọc min/max của container rỗng.

Mỗi phần tử thêm và xóa một lần, thao tác theo thứ tự tốn logarithm, nên tổng thời gian `O(n log n)` trong trường hợp cửa sổ có thể dài `n`, bộ nhớ `O(n)` cho cửa sổ lớn nhất.

Theo giới hạn, phần tử và phép hiệu lưu bằng `long long`. Đổi sang `int` vì chỉ số vừa `int` sẽ không phù hợp miền giá trị `10¹²`.

## 10. Bản hai deque C++17 hoàn chỉnh

Một deque giữ ứng viên max giảm dần, deque kia giữ ứng viên min tăng dần. Cả hai lưu chỉ số.

```cpp
#include <algorithm>
#include <deque>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long limit;
    cin >> n >> limit;
    vector<long long> a(n);
    for (long long& value : a) cin >> value;

    deque<int> maximums;
    deque<int> minimums;
    int left = 0;
    int best = 0;

    for (int right = 0; right < n; ++right) {
        while (!maximums.empty() && a[maximums.back()] <= a[right]) {
            maximums.pop_back();
        }
        while (!minimums.empty() && a[minimums.back()] >= a[right]) {
            minimums.pop_back();
        }
        maximums.push_back(right);
        minimums.push_back(right);

        while (a[maximums.front()] - a[minimums.front()] > limit) {
            if (maximums.front() == left) maximums.pop_front();
            if (minimums.front() == left) minimums.pop_front();
            ++left;
        }

        best = max(best, right - left + 1);
    }

    cout << best << '\n';
}
```

Đầu vào minh họa:

```text
4 4
8 2 4 7
```

Đầu ra:

```text
2
```

Mã giả sử `limit` thuộc miền không âm đã nêu. Hai deque không rỗng khi kiểm tra hiệu: mỗi lần vừa thêm phần tử phải, và khi chỉ còn nó, hiệu bằng `0` nên vòng thu hẹp dừng.

Khi bỏ vị trí `left`, chỉ cần lấy đầu deque nếu nó đúng bằng vị trí đó. Nếu vị trí đã bị loại ở cuối do trội, nó không còn trong deque và không cần tìm xóa nữa.

Không bỏ cả hai đầu một cách vô điều kiện khi tăng `left`: cực đại hoặc cực tiểu ở đầu có thể thuộc một vị trí khác vẫn nằm trong cửa sổ.

### Chứng minh phần cửa sổ

Hai deque trả đúng min và max của cửa sổ theo lập luận ứng viên. Vòng `while` bỏ các đầu trái trong lúc chúng còn vi phạm điều kiện.

Khi dừng, cửa sổ hợp lệ. Mọi đầu trái trước `left` đã từng vi phạm ở cùng đầu phải hoặc đầu phải trước đó; mở rộng không thể giảm hiệu max-min, nên chúng không tạo một đoạn hợp lệ dài hơn bị bỏ sót.

Vì vậy với mỗi `right`, thuật toán giữ cửa sổ hợp lệ dài nhất kết thúc ở đó. Lấy max qua mọi đầu phải cho đáp án toàn cục.

### Tài nguyên

Mỗi chỉ số vào mỗi deque một lần và ra nhiều nhất một lần. `left`, `right` đều tăng không quá `n` bước. Tổng thời gian `O(n)`, bộ nhớ `O(n)` trong trường hợp xấu nhất, ngoài hay gồm mảng đầu vào theo cách báo cáo đã chọn.

Hiệu cực trị không vượt `2·10¹²` theo miền giá trị, nên `long long` đủ. Không được áp kết luận này cho các giá trị gần hai đầu giới hạn `long long` mà không kiểm tra phép trừ trung gian.

## 11. Mở rộng từ dài nhất sang đếm mọi đoạn

Với cùng điều kiện `max-min ≤ limit`, sau khi thu hẹp có đầu trái nhỏ nhất hợp lệ. Mọi hậu tố của cửa sổ cũng hợp lệ, nên số đoạn kết thúc ở `right` là:

```text
right - left + 1
```

Thay việc chỉ cập nhật `best` bằng cộng nhóm này sẽ đếm mọi đoạn hợp lệ, nếu mục tiêu bài đã đổi thành đếm.

Đáp án đếm cần kiểu đủ rộng. Với `n = 200000`, số đoạn có thể là `20000100000`, dù độ dài tốt nhất chỉ cần một kiểu chứa `n`.

Điều này minh họa một phân biệt quan trọng: hai con trỏ có thể giống nhau nhưng cách tổng hợp kết quả phụ thuộc yêu cầu. Không trả số cửa sổ tối đa khi đề cần số đoạn, cũng không lấy hiệu các độ dài tối ưu để thay một phép đếm.

## 12. Python: dùng deque ở đúng hai đầu

Một bản cực đại cửa sổ cố định:

```python
from collections import deque


def sliding_maximum(values, width):
    if not (1 <= width <= len(values)):
        raise ValueError("width is outside the valid range")

    candidates = deque()
    result = []

    for right, value in enumerate(values):
        while candidates and candidates[0] <= right - width:
            candidates.popleft()
        while candidates and values[candidates[-1]] <= value:
            candidates.pop()
        candidates.append(right)

        if right >= width - 1:
            result.append(values[candidates[0]])

    return result
```

Dùng `deque.popleft()` để bỏ đầu. Nếu dùng một list rồi gọi `pop(0)` liên tục, việc dịch phần tử có thể làm mất cận tuyến tính mong muốn.

Bộ nhớ cho ứng viên là `O(width)`, nhưng `result` còn lưu `O(n)` kết quả trong trường hợp tổng quát. Nếu bài và bộ gọi cho phép, có thể xuất hoặc tiêu thụ từng kết quả khi tạo ra; cần quản lý thêm định dạng, bộ đệm và vòng đời dữ liệu đầu vào.

Python không có một `multiset` có thứ tự giống giao diện C++ chỉ bằng cách dùng dictionary tần suất. Dictionary giữ số lần xuất hiện không tự trả min/max động với cùng chi phí. Chọn một cách cài đặt đúng và có sẵn trong môi trường bài, không giả định hai ngôn ngữ có cùng cấu trúc chuẩn.

Nếu dùng heap với xóa lười để thay thế, còn phải quản lý phần tử hết hạn và bộ nhớ tích lũy; đó là một thiết kế khác cần phân tích riêng.

## 13. Chọn multiset hay deque?

| Nhu cầu | Multiset | Deque đơn điệu |
|---|---|---|
| Max hoặc min khi cửa sổ tiến một chiều | Làm được với logarithm mỗi thao tác | Thường đạt tuyến tính tổng cộng |
| Giữ mọi lần xuất hiện theo thứ tự | Có | Chỉ giữ ứng viên cực trị |
| Xóa phần tử rời cửa sổ theo giá trị | Xóa đúng một lần hoặc đúng cặp | Hết hạn theo chỉ số ở đầu |
| Đổi lịch cửa sổ tùy ý | Có thể cập nhật theo thiết kế phù hợp | Không tự khôi phục ứng viên đã bỏ |
| Trung vị hoặc hạng bất kỳ | Cần thiết kế thống kê thứ tự riêng | Quy tắc trội max/min không đủ |
| Mã xử lý biến độ dài max-min | Một cấu trúc với min/max | Hai cấu trúc ứng viên |

Deque nhanh vì có một phép loại ứng viên được chứng minh bằng ưu thế về giá trị và thời gian sống. Không có phép loại tương tự cho mọi thống kê.

Ví dụ, một phần tử nhỏ hơn phần tử mới vẫn có thể cần cho trung vị. Bỏ nó theo quy tắc max sẽ mất thông tin thứ hạng. Không dùng một deque max để suy ra toàn bộ thứ tự trong cửa sổ.

Với bài nhỏ hoặc thao tác phức tạp, `multiset` có thể đơn giản hơn. Với cửa sổ tiến một chiều chỉ cần cực trị, deque thường khai thác được cấu trúc tốt hơn. Đánh giá theo đúng yêu cầu và giới hạn.

## 14. Kiểm thử với bản quét trực tiếp

Trên dãy ngắn, mỗi cửa sổ có thể quét trực tiếp để tính min/max. Với bài dài nhất, duyệt mọi cặp đầu mút rồi kiểm tra hiệu làm oracle miền nhỏ.

Các ca quan trọng:

| Ca | Điều cần kiểm tra |
|---|---|
| `k = 1` | Mỗi kết quả đúng phần tử tại đó |
| `k = n` | Chỉ một cửa sổ toàn dãy |
| Dãy tăng nghiêm ngặt | Nhiều ứng viên max bị loại ở cuối |
| Dãy giảm nghiêm ngặt | Nhiều ứng viên được giữ rồi hết hạn ở đầu |
| Mọi phần tử bằng nhau | Chính sách bằng nhau và xóa một lần |
| Giá trị lớn nhất ở phần tử đầu | Hết hạn đúng thời điểm |
| Mẫu xen kẽ cao–thấp | Nhiều lần thay ứng viên |
| Có số âm | Không khởi tạo max giả bằng `0` |
| `limit = 0` | Chỉ các đoạn cùng một giá trị thỏa max-min |
| Giá trị gần cận âm và dương | Kiểu của phép trừ |

Ca phát hiện xóa trùng sai ở `multiset` là `[5,5,1,1]`, `k = 3`. Cực đại hai cửa sổ phải là `[5,5]`. Xóa mọi số `5` khi số đầu rời cửa sổ có thể làm kết quả sau thành `1`.

Ca phát hiện hết hạn chậm của deque là `[9,1,2]`, `k = 2`. Kết quả phải là `[9,2]`; giữ chỉ số `0` thêm một bước sẽ in `9` cho cửa sổ sau.

Dùng seed tường minh và lưu chính ca bất đồng. Nếu cả multiset và deque cùng sai trên một ca, kiểm tra hợp đồng cửa sổ hoặc oracle thay vì tự coi hai bản đồng ý là bảo đảm.

## 15. Khoanh vùng lỗi từ hệ thống chấm

Nếu Wrong Answer:

- Xóa đúng một lần xuất hiện hay mọi lần bằng nhau?
- Chỉ số hết hạn được kiểm tra bằng đúng biên chưa?
- Deque lưu chỉ số hay chỉ giá trị không đủ phân biệt thời gian sống?
- Hướng so sánh của max và min có bị đảo không?
- Cần vị trí cực trị theo quy tắc hòa hay chỉ giá trị?
- Cửa sổ biến độ dài có thu hẹp bằng `while` cho tới hợp lệ không?
- Đáp án là dài nhất hay số lượng đoạn?

Nếu Runtime Error, kiểm tra dereference `begin`, `rbegin`, `front`, `back` khi rỗng, và việc xóa một iterator bằng `end()`. Với miền ngưỡng mở rộng, kiểm tra `limit < 0` có làm thu hẹp qua cửa sổ rỗng không.

Nếu Time Limit Exceeded, xem việc quét lại min/max, xóa đầu list, tìm rồi xóa ứng viên giữa deque hoặc dựng lại cấu trúc mỗi cửa sổ. Các thao tác đó có thể không còn thuộc phân tích khấu hao đã chứng minh.

Không chỉ đổi cấu trúc để chữa một ca mà bỏ chứng minh di chuyển biên. Thống kê đúng và cửa sổ đúng đều cần thiết.

## 16. Bài tập tự luyện

### Bài 1 — Xóa giá trị trùng

Với `[5,5,1,1]`, `k = 3`, tại sao xóa `window.erase(5)` có thể sai khi chuyển sang cửa sổ thứ hai? Cần xóa theo giao diện nào để chỉ mất một vị trí?

### Bài 2 — Nhân chứng trội

Có hai chỉ số `i < j`, `a[i] ≤ a[j]`. Giải thích vì sao `i` không còn cần làm ứng viên max cho các cửa sổ tương lai đã chứa `j` và có đầu trái chỉ đi tới.

### Bài 3 — Biên hết hạn

Với cửa sổ dài `k` kết thúc ở `right`, chỉ số nào đầu tiên còn hợp lệ? Điều kiện bỏ đầu deque nên là `<= right - k` hay `< right - k`?

### Bài 4 — Khấu hao

Một lần thêm số rất lớn bỏ nhiều phần tử khỏi cuối deque. Vì sao tổng số lần bỏ trên cả dãy vẫn tuyến tính, thay vì mỗi bước có thể lặp `n` lần độc lập?

### Bài 5 — Max-min

Với `[8,2,4,7]`, `limit = 4`, tìm độ dài lớn nhất. Vì sao mở rộng không thể làm hiệu max-min giảm, còn thu hẹp không thể làm nó tăng?

### Bài 6 — Giá trị và vị trí

Nếu cần vị trí trái nhất đạt max, tại sao việc loại phần tử cũ có giá trị bằng phần tử mới phải được xét lại? Có thể giữ các giá trị bằng nhau và quản lý hết hạn bằng chỉ số không?

### Bài 7 — Trung vị

Một phần tử bị phần tử mới lớn hơn thay thế trong deque max. Vì sao không thể dùng lập luận ấy để loại nó khi cần trung vị của cửa sổ?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Hai số `5` thuộc hai vị trí khác nhau. Cửa sổ thứ hai vẫn chứa một số `5`; xóa theo khóa có thể bỏ cả hai. Tìm một iterator tới giá trị rồi xóa đúng iterator, hoặc lưu cặp có chỉ số và xóa đúng cặp.

**Bài 2.** Phần tử mới ít nhất lớn bằng và hết hạn không sớm hơn. Trong mọi cửa sổ còn chứa phần tử cũ sau thời điểm mới xuất hiện, ứng viên mới cũng còn và tốt ít nhất bằng cho mục tiêu max.

**Bài 3.** Chỉ số đầu hợp lệ là `right - k + 1`. Vì vậy mọi chỉ số `<= right - k` đã ra ngoài và phải bỏ.

**Bài 4.** Mỗi chỉ số được thêm một lần, bị lấy ra nhiều nhất một lần. Một phần tử đã bị bỏ không thể tiếp tục bị bỏ ở những bước sau; tổng công việc được tính trên các phần tử đó.

**Bài 5.** Đáp án là `2`. Thêm dữ liệu chỉ có thể tăng hoặc giữ max, giảm hoặc giữ min. Bỏ dữ liệu có tác động ngược theo các cận, nên hiệu có các hướng đơn điệu cần cho cửa sổ.

**Bài 6.** Bỏ bản cũ bằng nhau có thể làm mất vị trí sớm hơn vẫn hợp lệ, dù giá trị max không đổi. Giữ bằng nhau với điều kiện chỉ loại khi nhỏ hơn có thể giữ chính sách trái nhất, kèm hết hạn đúng; phải kiểm tra đúng hợp đồng đầu ra.

**Bài 7.** Trung vị phụ thuộc toàn bộ phân bố thứ hạng. Một phần tử nhỏ hơn vẫn có thể nằm ở vị trí giữa khi các phần tử khác rời đi. Ưu thế đủ cho max không phải ưu thế cho mọi thống kê.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Đã tách chứng minh di chuyển biên khỏi chứng minh thống kê cửa sổ chưa?
2. Multiset có giữ đúng mọi lần xuất hiện và xóa đúng một phần tử rời đi không?
3. Deque có lưu đủ thông tin thời gian hết hạn, thường là chỉ số không?
4. Điều kiện loại ở cuối có một chứng minh trội và đúng quy tắc hòa không?
5. Mọi ứng viên ngoài cửa sổ có bị loại đúng thời điểm không?
6. Các thao tác đầu/cuối container có luôn được thực hiện khi không rỗng không?
7. Tổng chi phí có dựa đúng vào số lần thêm, bỏ, thay vì đếm vòng lặp một cách hình thức không?
8. Kiểu số của hiệu min-max và đáp án đếm có đủ rộng không?
9. Bộ nhớ kết quả có được tính riêng với bộ nhớ cửa sổ không?
10. Đã đối chiếu trên ca trùng, tăng, giảm, hết hạn và cửa sổ biên chưa?

Multiset giữ đủ dữ liệu rồi khai thác thứ tự, còn deque đơn điệu giảm dữ liệu bằng một lập luận thay thế an toàn. Chọn đúng cấu trúc và giữ rõ vòng đời ứng viên giúp bạn duy trì cực trị trong cửa sổ mà không phải quét lại từng đoạn.