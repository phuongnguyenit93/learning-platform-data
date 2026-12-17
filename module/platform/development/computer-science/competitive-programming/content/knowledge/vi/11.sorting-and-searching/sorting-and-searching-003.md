# Đếm nghịch thế và các ứng dụng của merge sort

Merge sort không chỉ sắp xếp. Khi trộn hai nửa đã có thứ tự, một phép so sánh có thể cho biết quan hệ giữa một phần tử với cả một nhóm phần tử còn lại. Nhờ đó, một bài toán đếm cặp `O(n²)` có thể được giải trong `O(n log n)`.

Đếm nghịch thế là ví dụ cơ bản của kỹ thuật này. Từ chứng minh cách đếm trong bước trộn, bạn còn có thể phát triển các bài đếm phần tử nhỏ hơn bên phải, cặp có bất đẳng thức khác hoặc các truy vấn đếm theo giá trị.

Sau bài học, bạn cần có khả năng:

- Phát biểu đúng nghịch thế theo cả thứ tự chỉ số lẫn giá trị.
- Phân loại mỗi cặp theo hai nửa của một lần chia.
- Giải thích vì sao một bước trộn cộng được `mid - i` thay vì chỉ `1`.
- Xử lý giá trị bằng nhau và kiểu số của đáp án.
- Tách bước đếm khỏi bước trộn khi đổi điều kiện cặp.
- Đối chiếu với một bản duyệt mọi cặp trên miền nhỏ.

## 1. Nghịch thế là một cặp chỉ số có thứ tự ngược

Với dãy `a[0], a[1], …, a[n - 1]`, một nghịch thế là cặp `(i,j)` thỏa:

```text
i < j
và a[i] > a[j]
```

Hai điều kiện đều cần. Không được chỉ đếm bao nhiêu cặp giá trị khác nhau có số lớn hơn; vị trí xuất hiện quyết định cặp có là nghịch thế hay không.

Ví dụ:

```text
a = [3,1,2,2]
```

Có ba nghịch thế, dùng chỉ số từ `0`:

```text
(0,1): 3 > 1
(0,2): 3 > 2
(0,3): 3 > 2
```

Hai số `2` bằng nhau không tạo nghịch thế. Chúng ở hai vị trí riêng, nên số `3` đứng trước vẫn tạo một nghịch thế với từng vị trí đó.

Một bản trực tiếp:

```cpp
long long count_inversions_slow(const vector<long long>& a) {
    long long result = 0;
    for (int i = 0; i < static_cast<int>(a.size()); ++i) {
        for (int j = i + 1; j < static_cast<int>(a.size()); ++j) {
            if (a[i] > a[j]) ++result;
        }
    }
    return result;
}
```

Thời gian `O(n²)`, bộ nhớ phụ hằng số. Đây là một oracle đơn giản cho ca nhỏ, nhưng không phù hợp khi `n` cỡ hàng trăm nghìn.

## 2. Chia cặp theo vị trí gốc

Xét một đoạn nửa mở `[left,right)`, chia tại:

```text
mid = left + (right - left) / 2
```

Hai nửa là `[left,mid)` và `[mid,right)`.

Mọi nghịch thế trong đoạn thuộc đúng một nhóm:

1. Cả hai chỉ số nằm trong nửa trái.
2. Cả hai chỉ số nằm trong nửa phải.
3. Chỉ số đầu nằm trong nửa trái, chỉ số sau nằm trong nửa phải.

Không có nhóm “đầu ở nửa phải, sau ở nửa trái”, vì mọi vị trí của nửa trái đứng trước mọi vị trí của nửa phải.

Do đó:

```text
Số nghịch thế của đoạn
    = số trong trái + số trong phải + số chéo hai nửa
```

Hai nhóm đầu được giải đệ quy. Khi đếm nhóm chéo, hai nửa đã được sắp không giảm, nhưng mỗi phần tử vẫn thuộc cùng phía của lần chia này. Việc sắp bên trong từng nửa không làm mất điều kiện chỉ số gốc “trái đứng trước phải”.

Đây là lý do có thể dùng giá trị đã sắp để đếm mà vẫn tôn trọng thứ tự chỉ số ban đầu.

## 3. Đếm nghịch thế chéo ngay trong bước trộn

Gọi `i` là vị trí chưa lấy đầu tiên của nửa trái, `j` tương tự ở nửa phải.

### 3.1. Nếu `a[i] ≤ a[j]`

Vì nửa phải đã không giảm, mọi phần tử phải chưa lấy đều không nhỏ hơn `a[j]`, nên cũng không nhỏ hơn `a[i]`.

Phần tử `a[i]` không tạo nghịch thế với các phần tử phải còn lại. Đưa nó vào mảng kết quả và tăng `i`.

Nó có thể đã tạo nghịch thế với một phần tử phải được lấy trước đó; các cặp đó đã được đếm ở chính thời điểm lấy phần tử phải tương ứng.

### 3.2. Nếu `a[i] > a[j]`

Vì nửa trái đã không giảm:

```text
a[i] ≤ a[i + 1] ≤ ... ≤ a[mid - 1]
```

Tất cả `mid - i` phần tử trái chưa lấy đều lớn hơn `a[j]`. Mỗi phần tử tạo một nghịch thế chéo với phần tử phải hiện tại.

Cộng:

```text
mid - i
```

rồi lấy `a[j]` vào kết quả và tăng `j`.

Không chỉ cộng `1`, vì một phần tử bên phải có thể nhỏ hơn nhiều phần tử còn lại bên trái cùng lúc.

### 3.3. Vì sao dùng `≤` ở nhánh lấy trái?

Nghịch thế dùng bất đẳng thức nghiêm ngặt `>`.

Nếu `a[i] == a[j]`, hai giá trị không tạo nghịch thế. Lấy trái trong trường hợp bằng nhau giữ bước đếm đúng và làm phép trộn ổn định đối với các phần tử bằng giá trị.

Nếu dùng `if (a[i] < a[j])` rồi đưa trường hợp còn lại vào nhánh cộng `mid - i`, các cặp bằng nhau bị đếm sai.

## 4. Tự lần bước trộn

Giả sử sau khi xử lý đệ quy có:

```text
Trái: [2,4,5]
Phải: [1,3,6]
```

Xét các nghịch thế chéo:

| Hai đầu hiện tại | Thao tác | Số cộng thêm | Lý do |
|---|---|---:|---|
| `2` và `1` | Lấy `1` | 3 | `2,4,5` đều lớn hơn `1` |
| `2` và `3` | Lấy `2` | 0 | Không lớn hơn các phần tử phải còn lại |
| `4` và `3` | Lấy `3` | 2 | `4,5` đều lớn hơn `3` |
| `4` và `6` | Lấy `4` | 0 | Không tạo cặp mới với phần phải còn lại |
| `5` và `6` | Lấy `5` | 0 | Tương tự |
| Trái hết | Chép `6` | 0 | Không còn phần tử trái để ghép |

Tổng chéo là `5`. Mảng sau trộn là `[1,2,3,4,5,6]`.

Những nghịch thế hoàn toàn trong trái hoặc phải đã được cộng từ các lời gọi con; không cộng chúng lại trong bước này.

## 5. Cài đặt C++17 với một vùng đệm dùng chung

### 5.1. Đặc tả minh họa

Cho `0 ≤ n ≤ 200000` phần tử nguyên, `|a[i]| ≤ 10⁹`. In số nghịch thế. Dãy rỗng có đáp án `0`.

Chương trình dùng đoạn nửa mở và sắp xếp chính mảng được truyền vào trong quá trình đếm.

```cpp
#include <iostream>
#include <vector>
using namespace std;

long long sort_and_count(
    vector<long long>& a,
    vector<long long>& buffer,
    int left,
    int right
) {
    if (right - left <= 1) return 0;

    int mid = left + (right - left) / 2;
    long long result = sort_and_count(a, buffer, left, mid);
    result += sort_and_count(a, buffer, mid, right);

    int i = left;
    int j = mid;
    int out = left;

    while (i < mid && j < right) {
        if (a[i] <= a[j]) {
            buffer[out++] = a[i++];
        } else {
            result += mid - i;
            buffer[out++] = a[j++];
        }
    }

    while (i < mid) buffer[out++] = a[i++];
    while (j < right) buffer[out++] = a[j++];

    for (int pos = left; pos < right; ++pos) {
        a[pos] = buffer[pos];
    }
    return result;
}

long long count_inversions(vector<long long>& a) {
    vector<long long> buffer(a.size());
    return sort_and_count(a, buffer, 0, static_cast<int>(a.size()));
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> a(n);
    for (long long& value : a) cin >> value;

    cout << count_inversions(a) << '\n';
}
```

Vùng `buffer` được cấp một lần có `n` ô. Mỗi lần trộn chỉ ghi và đọc trong đoạn đang xử lý. Sau khi lời gọi con hoàn tất, nó không còn cần các giá trị đệm cũ của đoạn đó.

### 5.2. Hợp đồng thay đổi đầu vào

Sau `count_inversions(a)`, mảng `a` đã được sắp không giảm. Nếu bộ gọi còn cần thứ tự ban đầu, tạo một bản sao có chủ đích trước khi gọi hoặc để giao diện nhận một bản sao.

Đặc biệt khi tự đối chiếu, tính oracle trên mảng gốc, không chạy bản merge trước rồi lấy mảng đã sắp cho oracle. Cách sau thường trả `0` và tạo một bất đồng do bộ kiểm thử, không phải do thuật toán đếm.

## 6. Chứng minh tổng quát

Chứng minh theo độ dài đoạn, đồng thời giữ hai hậu điều kiện:

1. Đoạn sau lời gọi được sắp không giảm.
2. Giá trị trả về bằng số nghịch thế trong đoạn theo thứ tự các phần tử lúc lời gọi bắt đầu.

**Cơ sở.** Đoạn có không hoặc một phần tử đã sắp và không có cặp `i < j`, nên trả `0` đúng.

**Giả thiết quy nạp.** Hai lời gọi con sắp đúng từng nửa và đếm đúng nghịch thế trong từng nửa.

**Bước trộn.** Phép trộn lấy phần tử nhỏ hơn trong hai đầu nên tạo đoạn đã sắp. Khi lấy một phần tử phải nhỏ hơn đầu trái, đúng các phần tử trái còn lại tạo nghịch thế với nó, có số lượng `mid - i`.

Mỗi phần tử phải chỉ được lấy một lần. Với một cặp chéo:

- Nếu giá trị trái lớn hơn giá trị phải, phần tử trái chưa thể bị lấy trước phần tử phải đó, nên cặp được đếm khi lấy phải.
- Nếu giá trị trái không lớn hơn, cặp không thuộc nhóm được cộng.

Do đó mọi nghịch thế chéo được đếm đúng một lần và không có cặp không phải nghịch thế bị thêm.

Ba nhóm cặp trong trái, trong phải và chéo rời nhau, bao phủ mọi cặp cần xét. Cộng kết quả của chúng cho đúng số nghịch thế của đoạn.

Độ dài mỗi lời gọi con nhỏ hơn khi độ dài hiện tại ít nhất `2`, nên đệ quy tiến tới cơ sở và dừng. Hai hậu điều kiện vì vậy đúng với toàn mảng.

## 7. Thời gian, bộ nhớ và kiểu số

Ở mỗi lời gọi độ dài `m`, trộn và chép lại tốn `O(m)`. Hai nửa có tổng độ dài `m`, nên:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + O(n)
```

Có `O(log n)` mức, tổng công việc mỗi mức `O(n)`, dẫn đến `O(n log n)` với `n ≥ 2`; các ca `n = 0,1` xử lý hằng số.

Vùng đệm cần `O(n)` bộ nhớ, chuỗi gọi cần `O(log n)`. Tổng bộ nhớ phụ là `O(n)` theo giới hạn thông thường của bài. Đệ quy chia đôi có độ sâu logarithm, khác với DFS trên cây hình dây có thể sâu tuyến tính.

### Đáp án có thể vượt 32 bit

Với dãy giảm nghiêm ngặt, mọi cặp chỉ số là nghịch thế:

```text
max_inversions = n(n - 1) / 2
```

Với `n = 200000`:

```text
max_inversions = 19999900000
```

Do đó dùng `long long` cho đáp án. Khi tự tính cận trong C++, cần đưa phép nhân sang kiểu rộng ngay từ đầu:

```cpp
long long maximum = 1LL * n * (n - 1) / 2;
```

Gán `n * (n - 1) / 2` đã tràn ở kiểu `int` vào `long long` không sửa được phép tính trước đó.

Giá trị phần tử không cần được trừ để so. Tránh viết một phép so dựa trên `a[i] - a[j]` nếu miền mới có thể làm hiệu tràn; dùng trực tiếp toán tử so sánh phù hợp.

## 8. Một hàm Python cùng ý nghĩa

Hàm dưới tạo bản sao để giữ nguyên dữ liệu của bộ gọi, rồi dùng một vùng đệm chung:

```python
def count_inversions(values):
    a = list(values)
    buffer = [0] * len(a)

    def sort_count(left, right):
        if right - left <= 1:
            return 0

        mid = left + (right - left) // 2
        result = sort_count(left, mid) + sort_count(mid, right)
        i, j, out = left, mid, left

        while i < mid and j < right:
            if a[i] <= a[j]:
                buffer[out] = a[i]
                i += 1
            else:
                result += mid - i
                buffer[out] = a[j]
                j += 1
            out += 1

        while i < mid:
            buffer[out] = a[i]
            i += 1
            out += 1
        while j < right:
            buffer[out] = a[j]
            j += 1
            out += 1

        for pos in range(left, right):
            a[pos] = buffer[pos]
        return result

    return sort_count(0, len(a))
```

Độ phức tạp thuật toán vẫn là `O(n log n)`, nhưng chi phí vòng lặp, đối tượng và môi trường chạy khác C++. Cần đo bản thực tế khi đề có giới hạn chặt, không khẳng định một thời gian cố định chỉ từ công thức.

Không trộn bằng cách lặp `pop(0)` trên list. Lấy ở đầu có thể phải dịch nhiều phần tử, làm bước tưởng là tuyến tính trở nên đắt hơn. Con trỏ chỉ số như trên tránh việc xóa đầu liên tục.

Việc cắt chuỗi con hoặc list ở mỗi lời gọi cũng có chi phí tạo dữ liệu mới. Có thể viết các phiên bản như vậy, nhưng phải phân tích đúng các vùng và thời gian phát sinh, thay vì giả định mọi cách biểu diễn đều hằng số.

## 9. Ứng dụng: số phần tử nhỏ hơn bên phải của từng vị trí

Thay vì một tổng toàn cục, cần tính:

```text
smaller_right[i] = số j > i sao cho a[j] < a[i]
```

Giữ mỗi phần tử dưới dạng `(giá trị, chỉ số gốc)`. Khi trộn:

- Mỗi lần lấy một phần tử phải có giá trị nhỏ hơn đầu trái, tăng số phần tử phải nhỏ đã đi qua.
- Mỗi lần lấy một phần tử trái, cộng số đã đi qua đó vào đáp án tại chỉ số gốc của nó.
- Khi nửa phải hết, mọi phần tử trái còn lại nhận cùng số phần tử phải đã đi qua.

Trong trường hợp giá trị bằng nhau, lấy trái trước để các phần tử phải bằng giá trị không bị tính là nhỏ hơn.

Với `[3,1,2,2]`:

```text
smaller_right = [3,0,0,0]
```

Tổng của các giá trị này bằng số nghịch thế toàn dãy, vì mỗi nghịch thế có đúng một chỉ số đầu.

Chỉ số gốc là cần thiết: sau sắp, vị trí trong mảng trộn không còn là vị trí cần trả đáp án. Một thư viện trả số đếm từng phần tử phải ghi rõ nó giữ hay làm thay đổi đầu vào và trả theo thứ tự nào.

## 10. Ứng dụng: đếm cặp `a[i] > 2·a[j]`

Đổi điều kiện thành:

```text
i < j và a[i] > 2·a[j]
```

Không thể giữ nguyên dòng `result += mid - i` chỉ khi `a[i] > a[j]` rồi cho rằng đã đếm đúng điều kiện mới.

Ví dụ `[-5,-3]` không có nghịch thế thông thường, vì `-5 > -3` là sai. Nhưng nó có một cặp theo điều kiện mới:

```text
-5 > 2·(-3) = -6
```

Hai điều kiện khác nhau ngay cả trên một mảng đã không giảm.

### 10.1. Đếm riêng trước khi trộn

Sau khi hai nửa đã sắp, dùng con trỏ `j` ở nửa phải:

```cpp
int j = mid;
for (int i = left; i < mid; ++i) {
    while (j < right && a[i] > 2LL * a[j]) {
        ++j;
    }
    cross_count += j - mid;
}
```

Với mỗi `a[i]`, các phần tử phải thỏa điều kiện nằm ở một tiền tố của nửa phải. Khi `a[i]` tăng theo thứ tự đã sắp, tập tiền tố thỏa không thể nhỏ đi, nên `j` không cần quay lại.

Tổng số bước tăng của `i` và `j` là tuyến tính theo độ dài đoạn. Sau bước đếm riêng, trộn hai nửa theo thứ tự giá trị như merge sort thông thường.

### 10.2. Giữ đúng thời điểm và kiểu số

Bước đếm phải dùng hai nửa còn phân biệt trước khi chúng được trộn thành một đoạn chung. Nếu đã trộn xong rồi dùng `mid` cũ như ranh giới hai phía, bạn đã mất cách phân loại cặp gốc của lần chia.

Với `|a[i]| ≤ 10⁹` trong ví dụ, tích `2LL * a[j]` nằm trong `long long`. Nếu đổi miền tới gần giới hạn `long long`, phép nhân này cần một cách so sánh hoặc kiểu rộng hơn phù hợp; viết `2LL` không tạo an toàn cho mọi số nguyên bất kỳ.

Cũng giữ dấu `>` nghiêm ngặt. Trường hợp `a[i] == 2·a[j]` không được đếm.

## 11. Ứng dụng: đếm tổng đoạn nằm trong một khoảng

Với tổng tiền tố:

```text
prefix[0] = 0
prefix[j] = tổng j phần tử đầu
```

Tổng đoạn từ sau vị trí tiền tố `i` đến vị trí `j` là:

```text
prefix[j] - prefix[i], với i < j
```

Muốn đếm các tổng đoạn nằm trong `[lower,upper]`, bài toán trở thành đếm cặp tiền tố:

```text
i < j
lower ≤ prefix[j] - prefix[i] ≤ upper
```

Có thể chia theo thứ tự chỉ số tiền tố gốc. Khi xét hai nửa đã sắp theo giá trị, với mỗi tiền tố trái `x`, tìm trong nửa phải:

- Biên đầu tiên có `value - x ≥ lower`.
- Biên đầu tiên có `value - x > upper`.

Số phần tử giữa hai biên là số cặp chéo hợp lệ với `x`. Vì các giá trị trái được xét tăng dần, các biên có thể dịch đơn điệu, cho bước đếm tuyến tính ở mỗi lần chia.

Đây là phác thảo ứng dụng của cùng mô hình: giữ thứ tự chỉ số bằng cách chia theo vị trí gốc, khai thác thứ tự giá trị trong mỗi nửa để đếm theo nhóm, rồi trộn.

Khi triển khai, cần kiểm tra `lower ≤ upper`, xử lý đúng hai dấu biên, kiểu tổng tiền tố và phép hiệu. Nếu dãy có `n` phần tử thì dãy tiền tố có `n + 1` phần tử; không bỏ tiền tố rỗng `prefix[0]` vì nó tạo các đoạn bắt đầu ở phần tử đầu.

## 12. Mối liên hệ với đổi chỗ kề nhau

Trong một dãy, đổi chỗ hai phần tử kề nhau đang ngược thứ tự nghiêm ngặt làm số nghịch thế giảm đúng `1`. Chỉ quan hệ giữa hai phần tử đó thay đổi theo thứ tự của chúng; các phần tử khác nằm cùng phía hoặc được so với cả hai nên tổng đóng góp không đổi.

Sắp dãy không giảm bằng cách chỉ đổi các cặp kề nhau ngược thứ tự cần đúng số lần bằng số nghịch thế ban đầu. Vì mỗi phép đổi kề nhau chỉ có thể làm số nghịch thế thay đổi tối đa `1`, số nghịch thế cũng là cận dưới cho số phép đổi kề nhau để sắp.

Các phần tử bằng nhau không cần đổi chỗ cho mục tiêu không giảm. Nếu bài yêu cầu sắp các đối tượng có nhãn tới một thứ tự đích cụ thể, phải xác định cách ghép các phần tử trùng giá trị với vị trí đích; không tự lấy số nghịch thế của giá trị làm đáp án cho mọi bài biến đổi.

Ứng dụng này giúp giải thích vì sao một dãy gần đúng thứ tự có thể chỉ cần ít đổi chỗ kề nhau, dù số phần tử rất lớn. Thuật toán đếm merge sort tính được số đó mà không thực hiện từng phép đổi.

## 13. Kiểm thử với oracle duyệt mọi cặp

Trên dãy ngắn, so hàm nhanh với hai vòng lặp theo đúng định nghĩa `i < j`, `a[i] > a[j]`.

Các ca cố định:

| Dãy | Số nghịch thế | Điều muốn kiểm tra |
|---|---:|---|
| `[]` | 0 | Cơ sở dãy rỗng nếu hợp lệ |
| `[7]` | 0 | Một phần tử |
| `[1,2,3,4]` | 0 | Đã không giảm |
| `[4,3,2,1]` | 6 | Mọi cặp nghịch thế |
| `[2,2,2]` | 0 | Không đếm giá trị bằng nhau |
| `[2,1,1]` | 2 | Hai vị trí bằng nhau vẫn tạo hai cặp với phần tử trước |
| `[3,1,2,2]` | 3 | Trộn với giá trị trùng |
| `[2,3,8,6,1]` | 5 | Nghịch thế ở nhiều mức chia |
| `[-1,-3,-2]` | 2 | Thứ tự số âm |

Sau khi chạy bản C++ làm đổi mảng, có thể kiểm tra thêm mảng kết quả đã không giảm. Tuy nhiên, việc sắp đúng không tự chứng minh số đếm đúng; cần kiểm tra cả hai hậu điều kiện.

Với ngẫu nhiên, tạo nhiều dãy ngắn trong một miền giá trị nhỏ để tăng tỉ lệ trùng. Lưu seed và chính dãy sai nếu bất đồng. Một lỗi dùng `<` thay `≤` dễ bị che nếu bộ sinh chỉ tạo các giá trị phân biệt.

### Ca lớn có đáp án biết trước

Dãy `200000` giá trị giảm nghiêm ngặt có đáp án `19999900000`. Dãy cùng kích thước không giảm hoặc toàn bằng nhau có đáp án `0`.

Dùng các ca này để kiểm tra kiểu đếm và tài nguyên, không chạy oracle `O(n²)` lên chúng chỉ để tạo đáp án vốn đã biết bằng công thức.

## 14. Những lỗi triển khai cần khoanh vùng

| Lỗi | Hậu quả |
|---|---|
| Cộng `1` thay `mid - i` | Bỏ nhiều cặp chéo |
| Đếm nhánh bằng nhau như nhỏ hơn | Tăng sai số khi có phần tử trùng |
| Dùng `int` cho tổng nghịch thế | Có thể tràn trên dãy dài giảm dần |
| Trộn xong nhưng không chép lại đúng đoạn | Lần chia phía trên không nhận hai nửa đã sắp |
| Đệm có chỉ số lệch giữa cục bộ và toàn mảng | Ghi hoặc đọc sai vùng |
| Cơ sở chỉ xử lý độ dài `0` | Đoạn một phần tử có thể không giảm qua đệ quy |
| Oracle đọc mảng đã bị sắp | Đối chiếu sai dữ liệu ban đầu |
| Đổi điều kiện cặp nhưng giữ nguyên cách đếm | Công thức chéo không còn phù hợp |
| Tính cặp mới sau khi đã mất ranh giới hai nửa | Không giữ thứ tự chỉ số gốc cần thiết |

Khi hệ thống chấm báo Wrong Answer, hãy thu nhỏ về một cặp hoặc hai nửa ngắn để xem số cộng thêm. Khi Runtime Error, kiểm tra các đầu mút nửa mở, kích thước đệm và điều kiện cơ sở. Khi Time Limit Exceeded, kiểm tra bước trộn có thật sự tuyến tính hay đang xóa đầu list, tìm lại vị trí hoặc cấp phát đắt ở mọi thao tác.

Tên kết quả chấm chỉ là hướng ban đầu. Cần một ca và trạng thái cụ thể để xác định đúng nguyên nhân.

## 15. Bài tập tự luyện

### Bài 1 — Đếm trực tiếp

Với dãy `[4,1,3,2]`, liệt kê các nghịch thế theo chỉ số từ `0`. Đáp án là bao nhiêu?

### Bài 2 — Cộng theo nhóm

Hai nửa đã sắp là `[3,5,7]` và `[2,6]`. Khi lấy `2` rồi sau đó lấy `6`, mỗi lần cộng thêm bao nhiêu nghịch thế chéo? Tổng chéo là bao nhiêu?

### Bài 3 — Phần tử bằng nhau

Mã lấy trái chỉ khi `<`, còn mọi trường hợp khác cộng số phần tử trái còn lại. Hãy dùng `[1,1]` để giải thích lỗi và sửa điều kiện.

### Bài 4 — Kiểu phép nhân

Vì sao viết `long long bound = n * (n - 1) / 2;` vẫn có thể sai khi `n` là `int`? Viết biểu thức phù hợp với giới hạn `n ≤ 200000`.

### Bài 5 — Điều kiện mới

Với `[-5,-3]`, có bao nhiêu nghịch thế thường và bao nhiêu cặp `a[i] > 2·a[j]`? Vì sao không thể dùng nguyên nhánh trộn của bài thường để đếm điều kiện mới?

### Bài 6 — Trạng thái sau khi gọi

Bản C++ sắp mảng tại chỗ. Một bộ kiểm thử gọi bản nhanh rồi đưa cùng mảng cho oracle. Vì sao điều đó không còn là so hai bản trên cùng dãy ban đầu?

### Bài 7 — Chỉ số gốc

Khi tính số phần tử nhỏ hơn bên phải của từng vị trí, vì sao phải giữ chỉ số gốc qua bước trộn? Nếu chỉ cần tổng số nghịch thế thì có nhất thiết giữ trường đó không?

## 16. Gợi ý tự đối chiếu

**Bài 1.** Các cặp là `(0,1)`, `(0,2)`, `(0,3)`, `(2,3)`, tổng `4`.

**Bài 2.** `2` nhỏ hơn cả `3,5,7`, cộng `3`. Sau khi lấy `3`, `5`, lúc lấy `6` chỉ còn `7` bên trái lớn hơn, cộng `1`. Tổng chéo bằng `4`.

**Bài 3.** Hai giá trị bằng nhau không phải nghịch thế, nhưng mã sai đưa cặp đó vào nhánh cộng `1`. Dùng `≤` ở nhánh lấy trái cho định nghĩa nghiêm ngặt `>`.

**Bài 4.** Phép nhân được tính theo các toán hạng `int` trước khi gán. Dùng `1LL * n * (n - 1) / 2` để thực hiện ở kiểu đủ rộng theo cận đã nêu.

**Bài 5.** Có `0` nghịch thế thường và `1` cặp theo điều kiện mới. Quan hệ lớn hơn và lớn hơn gấp đôi khác nhau, đặc biệt dễ thấy ở số âm; cần đếm chéo theo đúng bất đẳng thức trước khi trộn.

**Bài 6.** Oracle nhìn dãy đã không giảm nên thường trả `0`, trong khi bản nhanh vừa đếm thứ tự cũ. Giữ một bản sao gốc hoặc tính oracle trước khi mảng bị thay đổi.

**Bài 7.** Kết quả từng phần tử phải trả về đúng vị trí đầu vào, trong khi merge thay vị trí theo giá trị. Với chỉ một tổng toàn cục, phân loại theo các nửa gốc trong đệ quy đã đủ và không bắt buộc giữ chỉ số gốc riêng trong mỗi phần tử.

## 17. Danh sách tự kiểm tra trước khi nộp

1. Điều kiện cặp có đúng cả thứ tự chỉ số và dấu so sánh không?
2. Ba nhóm cặp trong trái, trong phải và chéo có được đếm rời nhau không?
3. Dòng cộng theo nhóm có giải thích được số phần tử được đếm không?
4. Trường hợp bằng nhau có đúng với định nghĩa nghiêm ngặt hoặc không nghiêm ngặt của bài không?
5. Hai nửa có thật sự đã sắp trước bước đếm chéo không?
6. Mảng sau trộn có được chép lại đúng đoạn nửa mở không?
7. Kiểu đếm và phép nhân tạo cận có đủ rộng không?
8. Hợp đồng có nói rõ mảng đầu vào bị thay đổi không?
9. Khi đổi điều kiện cặp, bước đếm có được chứng minh lại riêng không?
10. Đã so oracle trên dãy ngắn có số âm, số trùng và các ca lớn có đáp án công thức chưa?

Merge sort giúp biến việc xét từng cặp thành đếm các nhóm đã có thứ tự. Khả năng mở rộng nằm ở việc giữ đúng thứ tự chỉ số qua phép chia, rồi thiết kế một bước đếm chéo tuyến tính đúng với quan hệ của bài trước khi trộn hai nửa.