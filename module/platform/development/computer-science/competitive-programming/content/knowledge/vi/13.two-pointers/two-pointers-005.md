# Đếm đoạn thỏa điều kiện bằng chênh lệch hai bài toán ngưỡng

Một cửa sổ trượt thường dễ đếm các đoạn có **không quá** một ngưỡng hơn là các đoạn có **đúng bằng** ngưỡng. Với một đại lượng nguyên, có thể đếm đúng bằng bằng cách lấy chênh lệch hai tập ngưỡng lồng nhau.

Ví dụ, số đoạn có đúng `K` giá trị phân biệt bằng số đoạn có không quá `K` loại trừ số đoạn có không quá `K - 1` loại. Nhưng đẳng thức đếm chưa tự cho một thuật toán hai con trỏ: vẫn phải chứng minh mỗi bài toán ngưỡng có cấu trúc cửa sổ phù hợp.

Bài học đi từ đẳng thức tập hợp đến cài đặt, lấy bài đếm đoạn có đúng số loại làm ví dụ chính, rồi mở rộng sang tổng đoạn trên mảng không âm và các ngưỡng khác.

## 1. Đếm đúng bằng bằng hai tập lồng nhau

Gọi `measure(segment)` là một đại lượng nguyên của một đoạn con không rỗng. Đặt:

```text
atMost(K) = số đoạn có measure ≤ K
exactly(K) = số đoạn có measure = K
```

Mọi đoạn có đại lượng không quá `K` thuộc đúng một trong hai nhóm:

- Đại lượng không quá `K - 1`.
- Đại lượng đúng bằng `K`.

Hai nhóm rời nhau, nên:

```text
exactly(K) = atMost(K) - atMost(K - 1)
```

Đây là đẳng thức về các tập đoạn, không yêu cầu mảng đã sắp hoặc các giá trị phần tử dương. Tính nguyên của `measure` cho phép thay điều kiện nhỏ hơn `K` bằng không quá `K - 1`.

### Ví dụ nhỏ

Nếu trong một dãy có `12` đoạn dùng không quá hai loại và `5` đoạn dùng không quá một loại, thì số đoạn dùng đúng hai loại là `12 - 5 = 7`.

Không phải đếm riêng số loại trong từng đoạn rồi trừ. Hai hàm trả **số đoạn** trên cùng một dãy, theo cùng quy ước đoạn không rỗng.

### Đừng áp phép trừ cho mọi đại lượng đầu ra

Không thể lấy độ dài đoạn dài nhất có không quá `K` loại trừ độ dài dài nhất có không quá `K - 1` loại để suy ra số đoạn hoặc độ dài tốt nhất có đúng `K` loại. Đẳng thức trên dựa vào số phần tử của hai tập lồng nhau, không phải một phép toán tổng quát trên mọi kết quả tối ưu.

## 2. Vì sao bài toán đúng bằng khó duy trì trực tiếp?

Khi mở rộng cửa sổ sang phải, số loại có thể tăng. Khi bỏ phần tử bên trái, số loại có thể giảm hoặc giữ nguyên.

Nếu cửa sổ hiện tại có đúng `K` loại, có thể có nhiều đầu trái khác nhau cùng tạo đoạn đúng `K`. Một biến `left` duy nhất mà chỉ kiểm tra cửa sổ hiện tại có thể bỏ sót các đầu trái đó.

Ví dụ:

```text
[1,2,1,2], K = 2
```

Các đoạn kết thúc ở phần tử cuối có đúng hai loại là:

```text
[1,2,1,2]
[2,1,2]
[1,2]
```

Chỉ tăng đáp án một lần khi cửa sổ có hai loại sẽ đếm `1` thay vì `3` cho đầu phải này.

Bài không quá dễ tổ chức hơn: khi tìm được đầu trái nhỏ nhất khiến cửa sổ hợp lệ, mọi hậu tố không rỗng của cửa sổ cũng hợp lệ. Có thể cộng cả nhóm bằng một hiệu chỉ số.

## 3. Điều kiện để dùng cửa sổ cho atMost

Với một đầu phải `right`, muốn có dạng:

```text
Các đầu trái chưa hợp lệ: 0,1,...,left - 1
Các đầu trái hợp lệ:      left,left + 1,...,right
```

Khi đó số đoạn hợp lệ kết thúc tại `right` là:

```text
right - left + 1
```

Để duy trì `left` chỉ đi sang phải qua các lần tăng `right`, cần các tính chất tương ứng của bài toán.

Với số giá trị phân biệt:

- Bỏ phần tử khỏi đầu đoạn không thể tăng số loại.
- Thêm phần tử vào cuối không thể giảm số loại.

Do đó các đầu trái hợp lệ tạo một hậu tố liên tiếp. Một đầu trái đã không hợp lệ trước đó không tự trở thành hợp lệ chỉ vì thêm phần tử ở bên phải.

Đây là cơ sở của hai con trỏ. Nếu đại lượng không có các tính chất này, đẳng thức hai ngưỡng vẫn có thể đúng nhưng cách đếm cửa sổ cần được thay bằng thuật toán khác.

## 4. Bài toán chính: đúng K giá trị phân biệt

### Đặc tả

Cho dãy số nguyên có:

```text
0 ≤ n ≤ 200000
|a[i]| ≤ 10⁹
0 ≤ K ≤ n
```

Đếm số đoạn con **liên tiếp, không rỗng** chứa đúng `K` giá trị phân biệt. Giá trị phần tử có thể âm; chỉ sự bằng nhau giữa các giá trị ảnh hưởng số loại.

Nếu `K = 0`, đáp án là `0`, vì mọi đoạn không rỗng có ít nhất một loại. Nếu `n = 0`, không có đoạn không rỗng nên đáp án cũng bằng `0`.

Ví dụ:

```text
a = [1,2,1,2,3]
K = 2
```

Đáp án là `7`. Ta sẽ tính bằng hai lần đếm ngưỡng.

## 5. Xây hàm đếm không quá K loại

Giữ:

- `frequency[value]`: số lần giá trị đó xuất hiện trong cửa sổ.
- `distinct`: số ô tần suất đang dương.
- `left`: đầu trái cửa sổ hiện tại.

Với mỗi `right` từ trái sang phải:

1. Thêm `a[right]`; nếu tần suất từ `0` thành dương, tăng `distinct`.
2. Trong khi `distinct > K`, bỏ `a[left]` và tăng `left`.
3. Khi đã hợp lệ, cộng `right - left + 1` vào đáp án.

Nếu `K < 0`, không có đoạn nào có số loại không âm mà không quá ngưỡng đó, nên hàm trả `0` ngay.

### Tại sao cần vòng while?

Một phần tử mới có thể làm cần bỏ nhiều phần tử lặp trước khi một loại biến mất hoàn toàn. Chỉ bỏ đúng một phần tử khi vượt ngưỡng chưa chắc đưa `distinct` về mức hợp lệ.

### Khi ngưỡng bằng không

Sau khi thêm một phần tử, vòng thu hẹp có thể bỏ hết cửa sổ, làm `left = right + 1`. Khi đó:

```text
right - left + 1 = 0
```

Không có đoạn không rỗng hợp lệ để cộng. Đây là hành vi đúng của `atMost(0)` cho số loại.

## 6. Lần theo ví dụ bằng hai ngưỡng

Với `[1,2,1,2,3]`, dùng chỉ số từ `0`:

| `right` | Giá trị mới | `left` khi không quá 2 loại | Số đoạn thêm cho ngưỡng 2 | `left` khi không quá 1 loại | Số đoạn thêm cho ngưỡng 1 | Chênh lệch |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | 1 | 0 | 1 | 0 |
| 1 | 2 | 0 | 2 | 1 | 1 | 1 |
| 2 | 1 | 0 | 3 | 2 | 1 | 2 |
| 3 | 2 | 0 | 4 | 3 | 1 | 3 |
| 4 | 3 | 3 | 2 | 4 | 1 | 1 |
| Tổng | — | — | 12 | — | 5 | 7 |

Mỗi cột ngưỡng được tính bằng trạng thái riêng. Dùng hai lần gọi hàm độc lập là cách dễ kiểm tra; không cần ép hai cửa sổ vào một vòng lặp ngay từ đầu.

Chênh lệch theo từng `right` cũng có ý nghĩa: số đầu trái hợp lệ với ngưỡng `2` nhưng không hợp lệ với ngưỡng `1` là số đoạn kết thúc ở `right` có đúng hai loại.

## 7. Cài đặt C++17 với nén giá trị

Giá trị có thể âm hoặc tới `10⁹`, nên không dùng trực tiếp làm chỉ số một bảng cỡ `n`. Ta nén các giá trị phân biệt thành hạng. Nén giữ sự bằng nhau, nên số loại trong mọi đoạn không đổi.

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

long long count_at_most(
    const vector<int>& values,
    int number_of_values,
    int limit
) {
    if (limit < 0) return 0;

    vector<int> frequency(number_of_values, 0);
    int left = 0;
    int distinct = 0;
    long long answer = 0;

    for (int right = 0; right < static_cast<int>(values.size()); ++right) {
        int added = values[right];
        if (frequency[added] == 0) ++distinct;
        ++frequency[added];

        while (distinct > limit) {
            int removed = values[left];
            --frequency[removed];
            if (frequency[removed] == 0) --distinct;
            ++left;
        }

        answer += right - left + 1;
    }
    return answer;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, K;
    cin >> n >> K;
    vector<long long> original(n);
    for (long long& value : original) cin >> value;

    vector<long long> coordinates = original;
    sort(coordinates.begin(), coordinates.end());
    coordinates.erase(
        unique(coordinates.begin(), coordinates.end()),
        coordinates.end()
    );

    vector<int> compressed(n);
    for (int i = 0; i < n; ++i) {
        compressed[i] = static_cast<int>(
            lower_bound(coordinates.begin(), coordinates.end(), original[i])
            - coordinates.begin()
        );
    }

    int kinds = static_cast<int>(coordinates.size());
    long long answer = count_at_most(compressed, kinds, K)
                     - count_at_most(compressed, kinds, K - 1);
    cout << answer << '\n';
}
```

Đầu vào:

```text
5 2
1 2 1 2 3
```

Đầu ra:

```text
7
```

Mỗi lần gọi hàm tạo mới tần suất, đầu trái và bộ đếm. Không dùng dữ liệu của ngưỡng `K` làm trạng thái ban đầu cho ngưỡng `K - 1`.

### Tài nguyên

Trong một lần đếm, `right` tăng `n` lần và `left` tăng không quá `n` lần. Tổng công việc của các vòng thu hẹp là `O(n)`, không phải `O(n²)` chỉ vì có vòng lồng nhau.

Hai lần đếm vẫn là `O(n)`. Nén như mã trên mất `O(n log n)`, nên toàn bộ chương trình là `O(n log n)`, bộ nhớ `O(n)`.

Nếu giá trị thuộc một miền nhỏ đã biết, có thể bỏ nén và đạt thời gian `O(n + U)` theo cách khởi tạo bảng miền `U`. Nếu dùng bảng băm, cần nêu giả thiết độ phức tạp kỳ vọng của các thao tác, không báo cùng một cận xấu nhất như một mảng hạng trực tiếp mà chưa phân tích.

Số đoạn tối đa là:

```text
n(n + 1) / 2
```

Với `n = 200000`, bằng `20000100000`, vượt 32 bit. Vì vậy đáp án phải dùng kiểu rộng. Dù số đoạn thêm ở mỗi đầu phải không vượt `n`, tổng của chúng có thể lớn hơn nhiều.

## 8. Chứng minh hàm atMost đúng

Sau khi thêm phần tử phải và thu hẹp, giữ các tính chất:

1. Tần suất mô tả đúng cửa sổ `[left,right]`, hoặc cửa sổ rỗng khi `left = right + 1`.
2. `distinct` bằng số giá trị có tần suất dương.
3. Cửa sổ hiện tại không quá `K` loại.
4. Mọi đoạn kết thúc ở `right` và bắt đầu trước `left` có hơn `K` loại.

Khi tăng `right`, những đầu trái đã bị loại ở bước trước vẫn không hợp lệ: thêm một phần tử không thể giảm số loại. Những đầu trái mới bị bỏ trong vòng `while` được bỏ khi cửa sổ tương ứng còn hơn `K` loại.

Vòng thu hẹp dừng tại đầu trái nhỏ nhất còn hợp lệ. Bất kỳ đầu trái nào lớn hơn cũng chỉ bỏ bớt phần tử, nên không thể tăng số loại. Vì vậy toàn bộ các đầu trái hợp lệ chính là:

```text
left, left + 1, ..., right
```

Có `right - left + 1` đoạn không rỗng. Mỗi đoạn có đúng một đầu phải, nên cộng nhóm của từng đầu phải đếm mỗi đoạn hợp lệ đúng một lần.

Cuối cùng, các tập ngưỡng `K - 1` nằm trong ngưỡng `K`; lấy hiệu số lượng giữ đúng những đoạn có số loại bằng `K`.

Hàm trả `0` ngay khi ngưỡng âm, phù hợp số loại không âm. Điều này cũng làm công thức đúng cho `K = 0` mà không để cửa sổ thu hẹp vượt miền dữ liệu.

## 9. Ứng dụng với tổng đoạn: cần các phần tử không âm

Nếu `a[i]` là số nguyên không âm, tổng đoạn có các tính chất:

- Thêm phần tử bên phải không làm tổng giảm.
- Bỏ phần tử bên trái không làm tổng tăng.

Vì thế có thể đếm đoạn có tổng không quá `limit` bằng cửa sổ:

```python
def count_sum_at_most(values, limit):
    if limit < 0:
        return 0

    left = 0
    current_sum = 0
    answer = 0

    for right, value in enumerate(values):
        current_sum += value
        while current_sum > limit:
            current_sum -= values[left]
            left += 1
        answer += right - left + 1
    return answer


def count_sum_exactly(values, target):
    return (count_sum_at_most(values, target)
            - count_sum_at_most(values, target - 1))
```

Tiền điều kiện là mọi phần tử không âm và `target` nguyên. Với mỗi ngưỡng âm, không có tổng đoạn nào thỏa nên trả `0` ngay.

Mỗi lần đếm mất `O(n)` thời gian và bộ nhớ phụ hằng số ngoài dữ liệu đầu vào. Đáp án Python là số nguyên, còn khi chuyển sang C++ phải dùng kiểu đủ rộng cho cả tổng và số đoạn theo giới hạn bài.

### Số 0 không phá kỹ thuật, nhưng làm nhiều đầu trái cùng hợp lệ

Với:

```text
values = [0,1,0,1]
target = 1
```

Có `6` đoạn tổng đúng `1`. Hai bài ngưỡng cho:

```text
atMost(1) = 8
atMost(0) = 2
exactly(1) = 6
```

Nếu chỉ ghi nhận một cửa sổ khi tổng bằng đích, những đoạn khác nhau do bỏ hoặc giữ số `0` có thể bị mất. Công thức hiệu xử lý toàn bộ nhóm đầu trái thay vì chọn một đại diện.

Với `[0,0]`, `target = 0`, có ba đoạn không rỗng. `atMost(0) = 3`, `atMost(-1) = 0`, nên kết quả đúng bằng `3`.

## 10. Khi có số âm, đẳng thức còn đúng nhưng cửa sổ có thể sai

Với tổng số nguyên trên mảng bất kỳ:

```text
exactly(S) = atMost(S) - atMost(S - 1)
```

vẫn là đẳng thức tập hợp. Điều mất đi là cách tính `atMost` bằng quy tắc thu hẹp trên mảng không âm.

Phản ví dụ:

```text
values = [2,-2]
limit = 0
```

Có hai đoạn tổng không quá `0`:

```text
[-2] có tổng -2
[2,-2] có tổng 0
```

Cửa sổ không âm khi xét phần tử `2` sẽ bỏ nó vì vượt `0`. Đến phần tử `-2`, nó không tự khôi phục đầu trái đã bỏ, nên mất đoạn `[2,-2]`.

Thêm số âm ở bên phải có thể làm một đầu trái trước đó không hợp lệ trở thành hợp lệ. Tính chất cho phép `left` chỉ tiến mà không quay lại đã bị phá.

### Hướng khác khi tổng có số âm

Nếu chỉ cần đếm tổng đúng `S`, có thể dùng tổng tiền tố và tần suất:

```text
prefix[j] - prefix[i] = S
⇔ prefix[i] = prefix[j] - S
```

Khi xét tiền tố hiện tại, đếm những tiền tố trước đó bằng giá trị cần tìm. Cách này không cần tổng đoạn tăng khi mở rộng.

Nếu cần đếm tổng không quá một ngưỡng trên mảng có dấu, có thể cần một cách đếm theo thứ tự các tổng tiền tố, chẳng hạn dùng nén và cấu trúc đếm phù hợp. Không cố giữ hai con trỏ chỉ vì đã có công thức hai ngưỡng.

## 11. Đếm trong một dải ngưỡng

Với đại lượng nguyên và `A ≤ B`:

```text
Số đoạn có A ≤ measure ≤ B
    = atMost(B) - atMost(A - 1)
```

Chứng minh giống trường hợp đúng bằng: lấy tập không quá `B` rồi bỏ những đoạn nhỏ hơn `A`.

Ví dụ, với số loại, muốn từ hai tới ba loại thì lấy `atMost(3) - atMost(1)`.

Các biên phải khớp:

| Điều kiện cần đếm | Hiệu ngưỡng với đại lượng nguyên |
|---|---|
| `measure = K` | `atMost(K) - atMost(K - 1)` |
| `A ≤ measure ≤ B` | `atMost(B) - atMost(A - 1)` |
| `A < measure ≤ B` | `atMost(B) - atMost(A)` |

Nếu `A > B`, khoảng mục tiêu rỗng; nên trả `0` theo giao diện đã chọn, không dùng hiệu có thể âm rồi coi đó là số đoạn.

Nếu `A` có thể bằng giá trị nhỏ nhất của kiểu số, phép `A - 1` có thể không biểu diễn được. Có thể xử lý cận ngoài miền riêng, dùng hàm đếm `< A` hoặc một kiểu phù hợp theo giới hạn. Không làm phép trừ số học trước rồi mới kiểm tra đã tràn hay chưa.

Với số thực, “nhỏ hơn `K`” không tương đương “không quá `K - 1`”. Đẳng thức tổng quát là:

```text
count(measure = K) = count(measure ≤ K) - count(measure < K)
```

Kỹ thuật `K - 1` dựa trên tính rời rạc của đại lượng nguyên đang xét.

## 12. Có thể dùng atLeast thay vì atMost không?

Nếu thuận tiện đếm số đoạn có ít nhất một ngưỡng:

```text
atLeast(K) = số đoạn có measure ≥ K
```

thì với đại lượng nguyên:

```text
exactly(K) = atLeast(K) - atLeast(K + 1)
```

Một số bài dễ đếm phía ít nhất hơn phía không quá. Phải chứng minh riêng dạng tập đầu trái hoặc đầu phải hợp lệ và số nhóm được cộng.

Không đổi tên `atMost` thành `atLeast` rồi giữ nguyên cách cộng `right - left + 1`. Khi tập đầu trái hợp lệ nằm ở phía khác, công thức số lượng tại từng bước có thể khác.

Cũng có thể lấy tổng số đoạn trừ số không quá một ngưỡng để tính phần bù, nếu biết rõ toàn bộ không gian đếm là các đoạn không rỗng của cùng một dãy. Tổng số đoạn cần kiểu rộng:

```cpp
long long total = 1LL * n * (n + 1) / 2;
```

Nếu còn ràng buộc phụ như giới hạn độ dài, không được dùng tổng mọi đoạn làm không gian nền mà chưa tính ràng buộc ấy.

## 13. Kiểm thử từng lớp thay vì chỉ nhìn kết quả cuối

Có ba lớp nên kiểm tra:

1. Hàm tính đại lượng cửa sổ có đúng không: tổng, tần suất, số loại.
2. Hàm `atMost` có đếm đúng mọi đoạn của ngưỡng không.
3. Hai ngưỡng và dấu biên có kết hợp đúng điều kiện cuối không.

Nếu chỉ so `atMost(K) - atMost(K - 1)`, hai giá trị sai có thể tình cờ trừ ra đúng trên một ca. Trên dãy nhỏ, hãy kiểm tra cả từng ngưỡng với vét cạn.

Oracle số loại có thể duyệt đầu trái, kéo đầu phải và giữ tập các giá trị:

```python
def brute_distinct_counts(values, limit):
    at_most = 0
    exactly = 0
    for left in range(len(values)):
        kinds = set()
        for right in range(left, len(values)):
            kinds.add(values[right])
            if len(kinds) <= limit:
                at_most += 1
            if len(kinds) == limit:
                exactly += 1
    return at_most, exactly
```

Duyệt mọi đoạn trong `O(n²)` lần mở rộng theo mô hình của oracle, với chi phí tập hợp tương ứng. Phù hợp miền nhỏ, không dùng nó ở kích thước cực đại.

Với tổng, oracle cộng trực tiếp khi kéo đầu phải. Nếu đang kiểm tra cửa sổ không âm, chỉ sinh số không âm trong chiến dịch chứng minh đúng miền; dùng số âm riêng để thể hiện giới hạn và phát hiện việc bộ gọi dùng sai tiền điều kiện.

## 14. Các ca biên quan trọng

| Dữ liệu hoặc ngưỡng | Điều cần kiểm tra |
|---|---|
| Dãy rỗng theo miền cho phép | Không có đoạn không rỗng |
| Một phần tử | Ngưỡng `0`, `1` hoặc tổng đúng phần tử |
| `K = 0` cho số loại | Kết quả đúng bằng bằng `0`, `K - 1` xử lý riêng |
| Mọi phần tử bằng nhau | `exactly(1) = n(n + 1)/2` |
| Mọi phần tử khác nhau | Đoạn đúng `K` loại là đoạn dài `K` |
| Giá trị âm cho số loại | Không dùng giá trị trực tiếp làm chỉ số sai |
| Nhiều số `0` cho tổng | Đếm đủ nhiều đầu trái tương đương về tổng |
| Tổng hoặc số đoạn lớn | Kiểu của đại lượng và đáp án |
| Ngưỡng lớn hơn đại lượng tối đa | Mọi đoạn thuộc tập atMost |
| Gọi hai ngưỡng liên tiếp | Trạng thái tần suất và đầu trái độc lập |

Với mọi phần tử khác nhau và `1 ≤ K ≤ n`, số đoạn đúng `K` loại là `n - K + 1`. Với mọi phần tử bằng nhau, không có đoạn đúng hai loại. Các họ dữ liệu này có đáp án công thức để kiểm tra cả ca lớn.

Trong bài tổng không âm, tổng cửa sổ có thể lớn hơn đích rất nhiều. Kiểm tra kiểu tổng dựa trên số phần tử và cận giá trị, không chỉ kiểu của `target`.

## 15. Khoanh vùng lỗi từ kết quả chấm

Nếu Wrong Answer, các câu hỏi ưu tiên là:

- Có dùng `right - left + 1` thay vì chỉ cộng một cửa sổ không?
- `distinct` có tăng chỉ khi tần suất từ `0` sang `1`, giảm chỉ khi về `0` không?
- Có dùng `while` để thu hẹp đủ, hay chỉ một lần `if`?
- Hai hàm ngưỡng có khởi tạo lại trạng thái không?
- Ngưỡng âm và `K = 0` có hợp đồng đúng không?
- Bài tổng có cho số âm khiến hai con trỏ mất tính đơn điệu không?
- Điều kiện cuối là đúng bằng, không quá hay khoảng đóng?

Nếu Runtime Error, kiểm tra ngưỡng âm gây vòng thu hẹp đọc quá phần tử đã thêm, bảng tần suất theo miền giá trị không hợp lệ và chỉ số sau nén.

Nếu Time Limit Exceeded, tính cả tiền xử lý và thao tác duy trì cửa sổ. Một `set` được dựng lại cho mỗi đoạn hoặc việc đếm số loại bằng quét toàn bảng ở từng bước có thể làm mất cận tuyến tính của phần cửa sổ.

Dùng ca nhỏ để in `left`, `right`, đại lượng và số đoạn vừa cộng ở ngưỡng đầu tiên lệch oracle. Các dấu hiệu từ hệ thống chấm chỉ định hướng; một vết trạng thái cụ thể mới giải thích được nguyên nhân.

## 16. Bài tập tự luyện

### Bài 1 — Đẳng thức tập hợp

Giải thích vì sao số đoạn có đúng `K` loại bằng số không quá `K` trừ số không quá `K - 1`. Vì sao không dùng cùng phép trừ với độ dài đoạn dài nhất?

### Bài 2 — Đếm theo đầu phải

Với `[1,2,1,2]`, có bao nhiêu đoạn kết thúc ở phần tử cuối dùng đúng hai loại? Liệt kê các đầu trái và so với cách chỉ tăng một lần khi cửa sổ hiện tại đúng ngưỡng.

### Bài 3 — Ngưỡng bằng không

Với một dãy không rỗng bất kỳ, `atMost(0)` và `atMost(-1)` theo số loại phải bằng gì? Tại sao cần xử lý ngưỡng âm trước khi chạy cửa sổ?

### Bài 4 — Số 0 và tổng chính xác

Với `[0,0]`, tổng đích `0`, có bao nhiêu đoạn không rỗng? Viết hai giá trị ngưỡng dùng trong phép trừ.

### Bài 5 — Phản ví dụ số âm

Với `[2,-2]`, tổng không quá `0`, liệt kê các đoạn hợp lệ. Bản cửa sổ cho số không âm đã bỏ đầu trái nào quá sớm?

### Bài 6 — Khoảng ngưỡng

Muốn số loại thuộc đoạn đóng `[2,4]`, dùng hiệu hai hàm nào? Nếu muốn `2 < số loại ≤ 4`, công thức đổi ra sao?

### Bài 7 — Mọi giá trị khác nhau

Một dãy dài `n` có mọi phần tử khác nhau. Với `1 ≤ K ≤ n`, vì sao số đoạn có đúng `K` loại bằng `n - K + 1`? Dùng họ này kiểm tra được phần nào của thuật toán?

## 17. Gợi ý tự đối chiếu

**Bài 1.** Tập không quá `K` tách rời thành tập không quá `K - 1` và tập đúng `K`, do số loại là số nguyên. Hiệu số lượng có ý nghĩa tập hợp; hiệu hai giá trị tối ưu không mô tả phép loại tập như vậy.

**Bài 2.** Có ba đoạn, bắt đầu tại vị trí không gốc `0`, `1`, `2`. Cách chỉ cộng một bỏ mất hai đoạn; cần đếm toàn bộ nhóm đầu trái.

**Bài 3.** Cả hai bằng `0` cho các đoạn không rỗng. Ngưỡng âm không thể thỏa vì số loại không âm; chạy vòng thu hẹp với điều kiện không thể đạt có thể vượt cửa sổ và truy cập sai.

**Bài 4.** Có ba đoạn: hai đoạn một phần tử và cả dãy. `atMost(0) = 3`, `atMost(-1) = 0`, hiệu bằng `3`.

**Bài 5.** Các đoạn là `[-2]` và `[2,-2]`. Khi mới thấy `2`, cửa sổ cũ bỏ vị trí `0`; số âm sau đó làm đoạn bắt đầu ở vị trí ấy trở thành hợp lệ, nhưng con trỏ không quay lại để đếm.

**Bài 6.** Khoảng đóng dùng `atMost(4) - atMost(1)`. Khoảng `2 < số loại ≤ 4` dùng `atMost(4) - atMost(2)`.

**Bài 7.** Số loại của một đoạn bằng đúng độ dài của nó, nên chỉ các đoạn dài `K` được đếm. Có `n - K + 1` vị trí bắt đầu. Họ này kiểm tra ngưỡng, số lượng đầu trái và kiểu đáp án trên các kích thước được chọn.

## 18. Danh sách tự kiểm tra trước khi nộp

1. Đại lượng đang đếm có nguyên để dùng `K - 1` không?
2. Hai tập ngưỡng có đúng lồng nhau và cùng không gian đoạn không rỗng không?
3. Hàm trả số đoạn hay một giá trị tối ưu khác?
4. Mỗi bài ngưỡng có các tính chất cho phép con trỏ trái chỉ đi tới không?
5. Mọi hậu tố của cửa sổ hợp lệ có thực sự hợp lệ theo điều kiện đang xét không?
6. Có cộng đủ số đầu trái `right - left + 1` không?
7. Ngưỡng âm, `K = 0` và cửa sổ rỗng đã được xử lý đúng chưa?
8. Tần suất, tổng và trạng thái giữa hai lượt ngưỡng có chính xác không?
9. Kiểu số chứa được cả đại lượng cửa sổ và tổng số đoạn không?
10. Đã đối chiếu riêng từng ngưỡng cùng kết quả hiệu với vét cạn trên ca nhỏ chưa?

Chênh lệch hai ngưỡng là một cách tổ chức phép đếm, còn hai con trỏ là cách tính từng ngưỡng khi cấu trúc cho phép. Khi chứng minh riêng hai lớp đó, bạn vừa tận dụng được cửa sổ đơn điệu vừa nhận ra những trường hợp cần một công cụ đếm khác.