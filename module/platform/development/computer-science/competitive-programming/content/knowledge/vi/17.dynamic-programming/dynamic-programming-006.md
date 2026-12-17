# Giải LIS, LCS và các bài toán biến đổi dãy

Nhiều bài trên dãy có thể diễn đạt bằng việc giữ lại một phần tử, bỏ qua một phần tử hoặc ghép hai phần đã xử lý. Tuy nhiên, thay đổi một điều kiện như “liên tiếp”, “tăng nghiêm ngặt” hay “được thay thế ký tự” có thể làm công thức và độ phức tạp khác hẳn.

Bài này trình bày dãy con tăng dài nhất (LIS), dãy con chung dài nhất (LCS) và khoảng cách chỉnh sửa với phép chèn, xóa, thay thế. Mục tiêu là hiểu trạng thái và chứng minh công thức trước, rồi chọn cài đặt phù hợp với giới hạn, dựng lại một lời giải và tạo các ca kiểm thử có thể phân biệt những biến thể dễ nhầm.

## 1. Thống nhất khái niệm dãy con

Một dãy con được tạo bằng cách xóa một số phần tử nhưng giữ nguyên thứ tự những phần tử còn lại. Các phần tử không bắt buộc liên tiếp.

Với:

```text
a = [4, 1, 5, 2, 6]
```

`[1, 2, 6]` là dãy con, lấy các chỉ số 1, 3, 4 nếu đánh số từ 0. `[1, 6, 2]` không phải dãy con vì đổi thứ tự của 2 và 6.

Một đoạn con liên tiếp lại phải chiếm các vị trí kề nhau. Với cùng dãy trên, `[1, 5, 2]` là đoạn con, còn `[1, 2, 6]` không phải đoạn con.

Với chuỗi, cần phân biệt:

- **Subsequence:** dãy con, cho phép bỏ các ký tự ở giữa.
- **Substring:** chuỗi con liên tiếp.

LCS trong bài là longest common subsequence, không phải bài tìm chuỗi con chung liên tiếp dài nhất.

### 1.1. Tăng nghiêm ngặt và không giảm

```text
Tăng nghiêm ngặt: x_1 < x_2 < ... < x_k
Không giảm:      x_1 <= x_2 <= ... <= x_k
```

Với `[2, 2, 2]`, LIS tăng nghiêm ngặt có độ dài 1, còn dãy con không giảm dài nhất có độ dài 3. Không được xem sự khác biệt giữa `<` và `<=` là một chi tiết cài đặt không đáng kể.

### 1.2. Bảng định hướng

| Bài toán | Yêu cầu chính | Cách tiếp cận trong bài |
|---|---|---|
| LIS | Một dãy, chọn các giá trị tăng theo thứ tự gốc | DP kết thúc tại vị trí; tối ưu bằng đuôi nhỏ nhất |
| LCS | Hai dãy, chọn dãy xuất hiện theo thứ tự trong cả hai | DP theo hai tiền tố |
| Khoảng cách chỉnh sửa | Biến dãy A thành B bằng các thao tác cho phép | DP theo hai tiền tố và thao tác cuối |
| Xóa ít nhất để tăng | Giữ lại một dãy tăng dài nhất | Suy từ LIS |
| Chèn, xóa ít nhất để đổi A thành B | Giữ lại phần chung theo thứ tự | Suy từ LCS khi không cho thay thế trực tiếp |

Các bài cùng xuất hiện ở đây vì có quan hệ về cấu trúc, không có nghĩa một công thức dùng được cho mọi mục tiêu.

## 2. LIS bằng quy hoạch động O(n^2)

### 2.1. Trạng thái kết thúc tại một vị trí

Cho dãy `a[0..n - 1]`. Đặt:

```text
dp[i] = độ dài dãy con tăng nghiêm ngặt dài nhất kết thúc tại a[i].
```

“Kết thúc tại i” là điều kiện quan trọng. Nhờ biết phần tử cuối, ta kiểm tra được phần tử nào có thể đứng ngay trước nó.

Mọi dãy chỉ gồm `a[i]` đều hợp lệ, nên cơ sở là:

```text
dp[i] = 1
```

Với mỗi `j < i` và `a[j] < a[i]`, có thể nối `a[i]` vào một dãy tối ưu kết thúc tại j:

```text
dp[i] = max(dp[i], dp[j] + 1)
```

Đáp án là giá trị lớn nhất trong toàn bộ `dp`, vì dãy tăng tối ưu có thể kết thúc tại bất kỳ vị trí nào. Với n bằng 0, đáp án là 0 và không lấy max trên một mảng rỗng.

### 2.2. Vì sao công thức đúng?

Xét một dãy tăng kết thúc tại i. Nếu nó có một phần tử, độ dài là 1. Nếu dài hơn, phần tử áp chót có chỉ số j thỏa `j < i` và `a[j] < a[i]`.

Phần trước của dãy là một dãy tăng kết thúc tại j. Thay phần ấy bằng một dãy dài nhất kết thúc tại j vẫn ghép được với `a[i]`, vì phần tử cuối vẫn là `a[j]`. Vì thế không cần lưu mọi dãy trước đó, chỉ cần độ dài tốt nhất cho từng điểm kết thúc.

Các j hợp lệ bao phủ mọi khả năng của phần tử áp chót, nên phép max cho đáp án đúng.

### 2.3. Cài đặt và dấu vết

```cpp
vector<int> dp(n, 1);
vector<int> previous(n, -1);

int bestLength = 0;
int bestEnd = -1;

for (int i = 0; i < n; ++i) {
    for (int j = 0; j < i; ++j) {
        if (a[j] < a[i] && dp[j] + 1 > dp[i]) {
            dp[i] = dp[j] + 1;
            previous[i] = j;
        }
    }
    if (dp[i] > bestLength) {
        bestLength = dp[i];
        bestEnd = i;
    }
}
```

Đoạn mã giả định `a`, n đã được khai báo; `a` có thể dùng `long long` nếu giá trị lớn. Các độ dài và chỉ số chỉ cần kiểu chứa được n.

Dựng lại bằng cách đi từ `bestEnd` qua `previous`, rồi đảo kết quả. Mỗi liên kết đi tới một chỉ số nhỏ hơn, nên không tạo chu trình.

Có `O(n^2)` cặp chỉ số được xét, bộ nhớ `O(n)`. Với n vài nghìn, đây có thể là một lời giải phù hợp tùy giới hạn. Với n bằng 200000, số cặp đã quá lớn, cần một hướng nhanh hơn.

### 2.4. Theo dõi một ví dụ

```text
a = [3, 1, 2, 2, 4]
```

| i | `a[i]` | `dp[i]` | Một dãy tối ưu kết thúc tại i |
|---:|---:|---:|---|
| 0 | 3 | 1 | `[3]` |
| 1 | 1 | 1 | `[1]` |
| 2 | 2 | 2 | `[1, 2]` |
| 3 | 2 | 2 | `[1, 2]` |
| 4 | 4 | 3 | `[1, 2, 4]` |

Hai giá trị 2 không nối với nhau trong LIS nghiêm ngặt. Đáp án là 3.

## 3. Tối ưu LIS bằng đuôi nhỏ nhất

### 3.1. Ý tưởng lưu theo độ dài

Sau khi xử lý một tiền tố, đặt:

```text
tails[len - 1] = giá trị cuối nhỏ nhất trong các dãy con
                 tăng nghiêm ngặt có độ dài len của tiền tố ấy.
```

Với cùng độ dài, đuôi nhỏ hơn thuận lợi ít nhất bằng đuôi lớn hơn cho việc nối phần tử tương lai. Nếu một số x nối được sau đuôi lớn, nó cũng nối được sau đuôi nhỏ.

Ta không cần giữ mọi đuôi để tính độ dài tốt nhất. Giữ đuôi nhỏ nhất cho mỗi độ dài là đủ.

### 3.2. Vị trí thay bằng lower_bound

Với phần tử mới x, tìm vị trí đầu tiên `pos` sao cho:

```text
tails[pos] >= x
```

Trong C++, đây là `lower_bound` trên mảng tails tăng dần.

- Nếu không có vị trí ấy, x lớn hơn mọi đuôi đang có: nối x để tạo độ dài mới.
- Nếu có, thay `tails[pos]` bằng x để cải thiện hoặc giữ nguyên đuôi của độ dài `pos + 1`.

Ví dụ:

| x vừa xử lý | tails sau cập nhật |
|---:|---|
| 3 | `[3]` |
| 1 | `[1]` |
| 2 | `[1, 2]` |
| 2 | `[1, 2]` |
| 4 | `[1, 2, 4]` |

Giá trị 2 thứ hai thay vị trí có đuôi bằng 2, không kéo dài dãy. Điều này giữ tính tăng nghiêm ngặt.

### 3.3. Vì sao có thể tìm kiếm nhị phân?

Các đuôi được lưu theo độ dài tăng nghiêm ngặt. Một dãy tăng dài `len + 1` có phần tử áp chót nhỏ hơn phần tử cuối; đuôi nhỏ nhất của độ dài len không lớn hơn phần tử áp chót ấy, nên nhỏ hơn đuôi nhỏ nhất của độ dài `len + 1`.

Khi x thay vào vị trí đầu tiên có giá trị không nhỏ hơn x, các đuôi trước nó nhỏ hơn x, còn các đuôi phía sau vẫn lớn hơn hoặc phù hợp với thứ tự đang có. Bất biến được giữ qua từng cập nhật.

### 3.4. Vì sao độ dài cuối là tối ưu?

Giả sử x được đặt ở vị trí pos. Nếu pos lớn hơn 0, đã tồn tại một dãy độ dài pos có đuôi `tails[pos - 1] < x`, nên có thể nối x để tạo độ dài `pos + 1`. Nếu pos bằng 0, dãy một phần tử x là hợp lệ.

Không thể tạo một độ dài lớn hơn từ x: muốn nối vào một dãy dài hơn hoặc bằng `pos + 1`, cần một đuôi trước đó nhỏ hơn x ở độ dài ấy, trái với việc pos là vị trí đầu tiên có đuôi không nhỏ hơn x.

Giữ đuôi nhỏ nhất không loại bỏ khả năng nối tốt hơn trong tương lai. Vì vậy số phần tử của tails sau toàn bộ dãy chính là độ dài LIS.

### 3.5. tails không nhất thiết là một dãy con thật

Với:

```text
a = [3, 5, 6, 2, 4]
```

Tails cuối có thể là `[2, 4, 6]`. Nhưng 6 xuất hiện trước 2 và 4 trong đầu vào, nên `[2, 4, 6]` không phải một dãy con theo thứ tự gốc.

Tails là một tập hợp các giá trị tốt nhất **cho những độ dài khác nhau**, có thể xuất phát từ những dãy khác nhau. Nếu đề cần in một LIS, phải lưu dấu vết chỉ số; không in thẳng tails rồi coi đó là lời giải.
## 4. C++17: LIS O(n log n) và dựng lại một dãy

### 4.1. Dữ liệu và kết quả

Cho `0 <= n <= 200000`, `|a[i]| <= 10^12`. Đầu vào gồm n, sau đó n giá trị. In độ dài LIS tăng nghiêm ngặt và một LIS bất kỳ ở dòng tiếp theo.

Nếu n bằng 0, in 0 và một dòng trống cho dãy kết quả. Chương trình không yêu cầu dãy có thứ tự từ điển nhỏ nhất hoặc bộ chỉ số nhỏ nhất.

### 4.2. Lưu chỉ số và phần tử trước

Ngoài `tails`, lưu:

```text
tailIndex[len - 1] = chỉ số của phần tử đang đại diện đuôi ấy.
previous[i] = chỉ số đứng trước i trong một dãy được tạo khi xét i.
```

Trước khi thay đuôi ở pos, nếu pos lớn hơn 0, gán `previous[i] = tailIndex[pos - 1]`. Chỉ số nguồn thuộc tiền tố đã xử lý và có giá trị nhỏ hơn `a[i]`, nên liên kết tạo được một dãy tăng hợp lệ.

Dù một đuôi về sau bị thay, chỉ số và liên kết cũ vẫn nằm trong các mảng đầu vào, `previous`. Ta không xóa lịch sử của những dãy đã được tạo.

### 4.3. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> a(n);
    for (long long &value : a) cin >> value;

    vector<long long> tails;
    vector<int> tailIndex;
    vector<int> previous(n, -1);
    tails.reserve(n);
    tailIndex.reserve(n);

    for (int i = 0; i < n; ++i) {
        int pos = int(lower_bound(tails.begin(), tails.end(), a[i])
                      - tails.begin());

        if (pos > 0) previous[i] = tailIndex[pos - 1];

        if (pos == int(tails.size())) {
            tails.push_back(a[i]);
            tailIndex.push_back(i);
        } else {
            tails[pos] = a[i];
            tailIndex[pos] = i;
        }
    }

    vector<long long> answer;
    if (!tailIndex.empty()) {
        for (int at = tailIndex.back(); at != -1; at = previous[at]) {
            answer.push_back(a[at]);
        }
        reverse(answer.begin(), answer.end());
    }

    cout << answer.size() << '\n';
    for (int i = 0; i < int(answer.size()); ++i) {
        if (i > 0) cout << ' ';
        cout << answer[i];
    }
    cout << '\n';
}
```

Mỗi lần tìm kiếm tốn `O(log n)`, tổng thời gian `O(n log n)`. Dựng lại và đảo dãy tốn `O(n)` trong trường hợp xấu nhất. Các mảng chỉ số, đuôi và kết quả cần `O(n)` bộ nhớ.

Độ dài của dãy được dựng bằng đúng kích thước tails, vì mỗi liên kết giảm độ dài một đơn vị. Mọi chỉ số trên đường truy ngược nhỏ dần, và mọi cặp giá trị liền nhau theo chiều thuận tăng nghiêm ngặt.

### 4.4. Biến thể không giảm

Nếu yêu cầu dãy con không giảm, quan hệ DP là `a[j] <= a[i]`. Trong thuật toán tails, tìm phần tử đầu tiên **lớn hơn** x bằng `upper_bound` thay cho `lower_bound`.

Với `[2, 2, 2]`:

```text
lower_bound: tails co do dai 1
upper_bound: tails co do dai 3
```

Đổi hàm tìm kiếm là hệ quả của đổi điều kiện nối. Không chọn một trong hai theo thói quen hoặc bằng cách thử vài ví dụ không có phần tử bằng nhau.

## 5. LCS bằng quy hoạch động hai tiền tố

Cho hai chuỗi A dài m và B dài n. Ký tự được so sánh bằng bằng nhau; không được đổi thứ tự hay dùng cùng một vị trí hai lần.

### 5.1. Trạng thái và cơ sở

```text
dp[i][j] = độ dài LCS của A[0..i) và B[0..j).
```

Các chỉ số i, j biểu diễn số ký tự đã xét, nên:

```text
dp[0][j] = 0
dp[i][0] = 0
```

Một chuỗi rỗng không có dãy con chung không rỗng với chuỗi kia. Các trạng thái đều hợp lệ, không cần dùng vô cùng cho bài độ dài này.

### 5.2. Khi hai ký tự cuối bằng nhau

Nếu `A[i - 1] == B[j - 1]`:

```text
dp[i][j] = dp[i - 1][j - 1] + 1
```

Có thể ghép ký tự cuối chung sau một LCS của hai tiền tố ngắn hơn. Đồng thời, tồn tại một LCS dùng cặp ký tự cuối bằng nhau: nếu một lời giải tối ưu dùng một lần xuất hiện sớm hơn của ký tự cuối làm ký tự chung cuối cùng, có thể dời lần ghép ấy tới hai vị trí cuối mà không phá thứ tự của phần trước. Nếu một lời giải tối ưu bỏ cả hai vị trí cuối, ta còn có thể nối ký tự chung ấy, nên nó chưa thể dài hơn phương án có ghép.

Như vậy, có một lời giải tối ưu thuộc trường hợp ghép hai ký tự cuối và phần trước là một LCS của hai tiền tố ngắn hơn.

### 5.3. Khi hai ký tự cuối khác nhau

Nếu `A[i - 1] != B[j - 1]`:

```text
dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
```

Một dãy con chung không thể dùng hai vị trí cuối khác nhau làm cùng một lần ghép. Trong một cách ghép theo thứ tự, cũng không thể đồng thời dùng cả hai vị trí cuối theo hai lần ghép khác nhau: mỗi vị trí cuối nếu ghép với vị trí sớm hơn phía kia sẽ làm hai cặp giao thứ tự. Vì vậy phải bỏ ít nhất một trong hai vị trí cuối.

Bỏ ký tự cuối của A hoặc bỏ ký tự cuối của B bao phủ mọi khả năng. Các nhóm có thể giao nhau, nhưng lấy max độ dài không bị đếm trùng như một phép cộng số cách.

### 5.4. Thứ tự tính

Duyệt i từ 1 đến m, j từ 1 đến n. Mỗi ô chỉ đọc ô phía trên, bên trái hoặc chéo trên trái đã có.

Có `(m + 1)(n + 1)` trạng thái, mỗi trạng thái hằng số chuyển. Thời gian `O(mn)`, bộ nhớ bảng `O(mn)`.

Ví dụ `A = "abcde"`, `B = "ace"` có LCS là `"ace"`, độ dài 3. Các ký tự b và d được bỏ qua; đây là dãy con chung, không phải yêu cầu liên tiếp.

## 6. C++17: LCS và truy vết một lời giải

### 6.1. Quy định đầu vào

Đầu vào gồm đúng hai dòng, lần lượt là A và B. Mỗi chuỗi chỉ chứa chữ cái thường, có thể rỗng, độ dài không quá 2000. Việc dùng `getline` cho phép biểu diễn chuỗi rỗng bằng dòng trống.

Đầu ra gồm độ dài LCS và một LCS bất kỳ. Khi độ dài bằng 0, dòng thứ hai rỗng.

### 6.2. Quy tắc truy vết

Bắt đầu tại `(m, n)`:

- Nếu hai ký tự cuối bằng nhau, lấy ký tự ấy và đi chéo lên trái.
- Nếu khác nhau, đi về một ô nguồn có giá trị bằng giá trị hiện tại.
- Dừng khi một tiền tố rỗng.

Vì đi từ cuối về đầu, đảo chuỗi thu được. Khi hai nguồn có cùng giá trị, chọn một trong hai vẫn có thể dựng một LCS; quy tắc phá hòa đơn giản không tự bảo đảm thứ tự từ điển nhỏ nhất.

### 6.3. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string a, b;
    getline(cin, a);
    getline(cin, b);
    int m = int(a.size());
    int n = int(b.size());

    vector<vector<int>> dp(m + 1, vector<int>(n + 1, 0));

    for (int i = 1; i <= m; ++i) {
        for (int j = 1; j <= n; ++j) {
            if (a[i - 1] == b[j - 1]) {
                dp[i][j] = dp[i - 1][j - 1] + 1;
            } else {
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1]);
            }
        }
    }

    string answer;
    int i = m;
    int j = n;
    while (i > 0 && j > 0) {
        if (a[i - 1] == b[j - 1]) {
            answer.push_back(a[i - 1]);
            --i;
            --j;
        } else if (dp[i - 1][j] >= dp[i][j - 1]) {
            --i;
        } else {
            --j;
        }
    }
    reverse(answer.begin(), answer.end());

    cout << dp[m][n] << '\n';
    cout << answer << '\n';
}
```

Truy vết làm i hoặc j giảm ở mỗi bước, nên tốn `O(m + n)` thời gian. Chuỗi dựng được có độ dài `dp[m][n]` và là dãy con của cả hai đầu vào.

Với `A = "ab"`, `B = "ba"`, cả `"a"` và `"b"` đều là LCS. Nếu tự kiểm thử, không so sánh cứng với một chuỗi duy nhất khi đề chấp nhận mọi lời giải tối ưu; hãy kiểm tra độ dài và quan hệ dãy con.

### 6.4. Nếu chỉ cần độ dài

Có thể dùng hai hàng `previous`, `current`:

```text
current[j] = previous[j - 1] + 1 nếu hai ký tự bằng nhau
current[j] = max(previous[j], current[j - 1]) nếu khác nhau
```

Đặt `current[0] = 0` ở mỗi hàng, sau đó đổi vai trò hai mảng. Bộ nhớ bảng giảm xuống `O(n)`; có thể chọn chuỗi ngắn hơn làm chiều cột để dùng `O(min(m, n))` bộ nhớ cho phần DP.

Đổi sang hai hàng làm mất phần lớn bảng dùng cho cách truy vết vừa trình bày. Nếu cần cả lời giải và bộ nhớ nhỏ, phải thiết kế phương pháp dựng lại phù hợp, không tiếp tục truy cập các hàng đã bị ghi đè.
## 7. Từ LCS đến các bài chỉ chèn và xóa

Gọi `L = LCS(A, B)`, m và n là hai độ dài.

### 7.1. Chỉ xóa ở cả hai phía để hai dãy bằng nhau

Nếu kết quả chung sau khi xóa là C, C phải là dãy con của cả A và B. Vì thế độ dài C không vượt L.

Giữ một LCS dài L:

```text
Số phần tử xóa khỏi A: m - L
Số phần tử xóa khỏi B: n - L
Tổng số lần xóa nhỏ nhất: m + n - 2L
```

Đây vừa là một cận dưới vừa đạt được bằng cách giữ LCS, nên là tối ưu.

### 7.2. Biến A thành B, chỉ được chèn hoặc xóa

Giữ lại các phần tử của một LCS theo đúng thứ tự, xóa các phần tử khác của A, rồi chèn các phần tử còn thiếu để thành B. Số thao tác là:

```text
(m - L) + (n - L) = m + n - 2L
```

Để thấy không thể ít hơn, xét các phần tử gốc của A còn được giữ tới B trong một phương án biến đổi. Chúng tạo một dãy con chung, nên có không quá L phần tử. Vì thế phải xóa ít nhất `m - L` phần tử gốc và chèn ít nhất `n - L` phần tử mới.

Ví dụ:

```text
A = "heap", B = "pea"
Một LCS là "ea", L = 2
Số chèn/xóa ít nhất = 4 + 3 - 4 = 3
```

Có thể xóa h, xóa p cuối, rồi chèn p ở đầu để được `"pea"`.

### 7.3. Chỉ được xóa từ A, B cố định

Nếu chỉ được xóa từ A để được đúng B, điều kiện cần và đủ là B là dãy con của A. Khi đó số lần xóa bằng `m - n`. Nếu B không là dãy con của A, không có lời giải.

Không được dùng `m - L` rồi mặc định phần còn lại sẽ bằng B: nếu `L < n`, LCS vẫn thiếu một phần của B và đề không cho chèn để bù.

Có thể kiểm tra B là dãy con của A bằng hai con trỏ trong `O(m + n)`, không cần tính toàn bảng LCS chỉ cho câu hỏi này.

## 8. Khoảng cách chỉnh sửa khi có phép thay thế

### 8.1. Mô hình thao tác

Cho phép ba thao tác, mỗi thao tác có chi phí 1:

- Xóa một ký tự.
- Chèn một ký tự.
- Thay một ký tự bằng một ký tự khác.

Không cho phép hoán đổi hai ký tự như một thao tác riêng. Cần tìm số thao tác nhỏ nhất để biến A thành B, thường gọi là khoảng cách Levenshtein trong mô hình chi phí này.

Với `A = "a"`, `B = "b"`:

```text
Chỉ chèn/xóa: cần 2 thao tác.
Có thay thế: chỉ cần 1 thao tác.
```

Do đó công thức `m + n - 2LCS(A, B)` không phải khoảng cách chỉnh sửa cho mô hình có thay thế giá 1.

### 8.2. Trạng thái và điều kiện đầu

```text
dp[i][j] = chi phí nhỏ nhất biến A[0..i) thành B[0..j).
```

Cơ sở:

```text
dp[i][0] = i  vì cần xóa i ký tự
dp[0][j] = j  vì cần chèn j ký tự
```

Đặc biệt `dp[0][0] = 0`. Những cơ sở này khác LCS dù cùng hình dạng bảng hai tiền tố.

### 8.3. Các chuyển

Với `i > 0`, `j > 0`, xét:

```text
Xóa ký tự cuối của tiền tố A:
    dp[i - 1][j] + 1

Chèn ký tự cuối cần có của tiền tố B:
    dp[i][j - 1] + 1

Ghép cặp hai ký tự cuối:
    dp[i - 1][j - 1] + cost
    cost = 0 nếu hai ký tự bằng nhau, ngược lại cost = 1
```

Lấy min của ba ứng viên. Trường hợp ghép cặp là giữ nguyên ký tự nếu bằng nhau hoặc thay thế nếu khác nhau.

Có thể nhìn một phương án tối ưu như một cách căn chỉnh hai chuỗi: mỗi cột ghép một ký tự với một ký tự, một ký tự với chỗ trống, hoặc chỗ trống với một ký tự. Ba kiểu cột cuối chính là ba chuyển trên. Các kiểu này bao phủ một căn chỉnh hợp lệ, và ghép thêm cột cuối vào một phương án tiền tố tạo được một phương án đúng.

### 8.4. Thứ tự và chi phí

Duyệt i và j tăng dần vì nguồn ở trên, trái và chéo trên trái. Thời gian `O(mn)`, bộ nhớ bảng đầy đủ `O(mn)`.

Nếu chỉ cần khoảng cách, hai hàng là đủ. Nếu cần in từng thao tác, bảng đầy đủ hoặc một phương án lưu dấu vết phù hợp giúp truy vết các nguồn đạt min.

Khi dựng thao tác cụ thể, chỉ số của chuỗi đang biến đổi có thể thay đổi sau một lần chèn hoặc xóa. Cần phân biệt tọa độ trong hai chuỗi gốc với vị trí hiện tại mà định dạng đầu ra yêu cầu; không in nguyên chỉ số DP như thể chuỗi chưa từng thay đổi.

## 9. C++17: khoảng cách chỉnh sửa với hai hàng

### 9.1. Quy định

Đầu vào gồm hai dòng A, B, mỗi chuỗi chỉ chứa chữ cái thường, có thể rỗng, độ dài không quá 3000. In số thao tác nhỏ nhất với chi phí đơn vị và ba thao tác đã nêu.

### 9.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    string a, b;
    getline(cin, a);
    getline(cin, b);
    int m = int(a.size());
    int n = int(b.size());

    vector<int> previous(n + 1);
    vector<int> current(n + 1);
    for (int j = 0; j <= n; ++j) previous[j] = j;

    for (int i = 1; i <= m; ++i) {
        current[0] = i;
        for (int j = 1; j <= n; ++j) {
            int remove = previous[j] + 1;
            int insert = current[j - 1] + 1;
            int change = previous[j - 1]
                       + (a[i - 1] == b[j - 1] ? 0 : 1);
            current[j] = min({remove, insert, change});
        }
        swap(previous, current);
    }

    cout << previous[n] << '\n';
}
```

Trước khi tính hàng i, `previous` là hàng `i - 1`. Khi duyệt j tăng, `current[j - 1]` đã là ô trái của hàng i. Sau khi tính đủ hàng, đổi hai mảng để tiếp tục.

`current[0]` được gán lại ở mỗi hàng, không giữ giá trị cơ sở của một hàng cũ. Mọi ô còn lại của current đều được ghi đè trước khi dùng làm nguồn ở cùng hàng.

Nếu A rỗng, vòng ngoài không chạy và `previous[n] = n`, đúng bằng số ký tự cần chèn. Nếu B rỗng, chỉ các giá trị cơ sở theo i được cập nhật và đáp án bằng m.

Với `"kitten"` và `"sitting"`, khoảng cách là 3: thay k bằng s, thay e bằng i, chèn g ở cuối. Đây là ví dụ đối chiếu theo mô hình thao tác, không phải báo cáo đã chạy chương trình.

Thời gian `O(mn)`, bộ nhớ DP `O(n)`, ngoài hai chuỗi. Vì chi phí chèn và xóa đều bằng 1, khoảng cách đối xứng; có thể đổi hai chuỗi để chuỗi ngắn hơn làm chiều cột và giảm bộ nhớ xuống `O(min(m, n))` cho phần bảng.

Nếu chèn và xóa có chi phí khác nhau, việc đổi hai chuỗi mà giữ nguyên chi phí không còn tự động bảo toàn bài toán có hướng A thành B.

## 10. Các bài biến đổi một dãy từ LIS

### 10.1. Xóa ít nhất để tăng nghiêm ngặt

Sau khi xóa, phần còn lại là một dãy con của dãy ban đầu. Nếu yêu cầu phần còn lại tăng nghiêm ngặt, số phần tử giữ lại không thể vượt LIS.

Giữ một LIS đạt đúng độ dài tối đa ấy. Do đó:

```text
Số lần xóa nhỏ nhất = n - LIS_length
```

Ví dụ `[3, 1, 2, 2, 4]` có LIS dài 3, nên cần xóa ít nhất 2 phần tử để được một dãy tăng nghiêm ngặt. Một kết quả có thể là `[1, 2, 4]`.

Nếu yêu cầu chỉ không giảm, thay LIS bằng độ dài dãy con không giảm dài nhất. Với `[2, 2, 2]`, số lần xóa là 2 cho tăng nghiêm ngặt nhưng là 0 cho không giảm.

### 10.2. Được xóa không đồng nghĩa được sắp lại

Sắp xếp toàn bộ dãy trước khi tính LIS sẽ làm mất thứ tự cần bảo toàn. Với `[3, 2, 1]`, LIS gốc có độ dài 1; dãy đã sắp `[1, 2, 3]` có độ dài 3 và trả lời một bài toán khác.

Nếu đề cho phép hoán đổi, di chuyển một phần tử sang vị trí khác hoặc thay đổi giá trị, cần xây mô hình theo đúng thao tác. Không tự áp dụng công thức `n - LIS` chỉ vì mục tiêu cuối có liên quan đến thứ tự tăng.

## 11. Quan hệ giữa LIS và LCS

### 11.1. LCS với bản đã sắp và loại trùng

Lấy dãy B bằng cách sắp tăng các giá trị phân biệt của A. Khi đó:

```text
LIS_length(A) = LCS_length(A, B)
```

Một dãy con chung của A và B phải tăng nghiêm ngặt vì B đã tăng và không có giá trị trùng. Ngược lại, mọi dãy con tăng nghiêm ngặt của A đều xuất hiện theo thứ tự trong B. Hai phía có cùng tập dãy giá trị hợp lệ, nên độ dài tối ưu bằng nhau.

Nếu giữ các bản sao trùng trong B đã sắp, quan hệ sẽ gắn với dãy không giảm thay vì tăng nghiêm ngặt. Ví dụ `A = [2, 2]`, B đã sắp vẫn là `[2, 2]`; LCS dài 2 trong khi LIS nghiêm ngặt dài 1.

Đây là một quan hệ khái niệm hữu ích, nhưng tính LCS bằng bảng `O(n^2)` không tốt hơn thuật toán LIS `O(n log n)` khi n lớn.

### 11.2. LCS của các giá trị phân biệt có thể đưa về LIS vị trí

Nếu B chứa các giá trị phân biệt, lập bảng vị trí của từng giá trị trong B. Duyệt A theo thứ tự và đổi các phần tử có xuất hiện trong B thành vị trí tương ứng; bỏ những phần tử không có trong B.

Một dãy con chung phải có các vị trí tăng nghiêm ngặt trong B, nên LCS bằng LIS của dãy vị trí ấy. Điều này hữu ích khi cấu trúc dữ liệu thỏa giả thiết phân biệt.

Nếu B có phần tử trùng nhau, một giá trị có thể khớp với nhiều vị trí. Không thể tùy ý giữ duy nhất một vị trí rồi dùng cùng lập luận. Chẳng hạn A và B đều là `[1, 1]`: LCS dài 2, nhưng nếu mỗi số 1 chỉ được đổi thành cùng một vị trí cố định thì LIS nghiêm ngặt của dãy vị trí chỉ dài 1.

## 12. Dãy siêu chung ngắn nhất và phần giữ chung

Một dãy siêu chung của A và B là một dãy chứa cả A và B dưới dạng dãy con. Nếu `L = LCS(A, B)`, độ dài dãy siêu chung ngắn nhất là:

```text
m + n - L
```

Có thể dựng một dãy bằng cách đi theo một LCS, chèn các đoạn riêng của A và B trước mỗi ký tự được ghép, và chỉ ghi mỗi ký tự chung một lần. Ta tiết kiệm L lần ghi so với nối toàn bộ A và B.

Ngược lại, những vị trí được dùng chung khi nhúng cả A và B vào một dãy siêu chung tạo một dãy con chung, nên có không quá L vị trí có thể được chia sẻ. Vì vậy độ dài không thể nhỏ hơn `m + n - L`.

Với `A = "ab"`, `B = "ac"`, L bằng 1, độ dài ngắn nhất là 3; `"abc"` hoặc `"acb"` đều được. Đây là dãy chứa cả hai theo thứ tự, không yêu cầu mỗi chuỗi xuất hiện như một đoạn liên tiếp.
## 13. Những biến thể cần đổi mô hình

### 13.1. Dãy tăng có tổng lớn nhất

Tối đa độ dài không giống tối đa tổng giá trị. Với `[1, 100, 2, 3]`, LIS dài 3 là `[1, 2, 3]`, nhưng một dãy tăng có tổng lớn nhất là `[1, 100]`, tổng 101.

Nếu phải chọn một dãy tăng không rỗng, có thể bắt đầu với trạng thái:

```text
bestSum[i] = tổng lớn nhất của một dãy tăng kết thúc tại i
bestSum[i] = a[i] ban đầu
bestSum[i] = max(bestSum[i], bestSum[j] + a[i])
             với j < i và a[j] < a[i]
```

Giá trị và tổng có thể cần `long long`. Tails chỉ giữ đuôi nhỏ nhất theo **độ dài** không tự trả lời mục tiêu tổng này; muốn tối ưu thời gian phải khai thác thêm cấu trúc phù hợp.

### 13.2. Đếm số LIS hoặc số LCS

Các chương trình trong bài tính độ dài và dựng một lời giải. Chúng không đếm mọi lời giải tối ưu.

Muốn đếm, cần định nghĩa hai lời giải khác nhau theo bộ chỉ số hay theo dãy giá trị, rồi thiết kế cách gộp khi có nhiều lựa chọn đạt cùng độ dài. Với LCS có ký tự lặp, nhiều đường truy vết có thể tạo cùng một chuỗi kết quả; đếm đường đi trong bảng không tự bằng số chuỗi LCS phân biệt.

Với LIS, thay một đuôi bằng đuôi khác có thể bỏ đi thông tin về số cách, dù không làm mất độ dài tối ưu. Không lấy số lần tails tăng làm số LIS; đó chỉ là số độ dài mới đã đạt được trong quá trình xử lý.

### 13.3. Chuỗi con chung liên tiếp

Nếu yêu cầu các ký tự liên tiếp, một trạng thái quen thuộc là:

```text
same[i][j] = độ dài đoạn chung liên tiếp kết thúc tại A[i - 1], B[j - 1]
```

Khi hai ký tự bằng nhau, nối từ đường chéo; khi khác nhau, giá trị phải về 0. Đáp án lấy max trên toàn bảng, không nhất thiết nằm tại `(m, n)`.

Đây khác LCS, nơi khi hai ký tự khác nhau ta vẫn có thể bỏ một ký tự và giữ độ dài tốt nhất từ ô trên hoặc trái. Dùng công thức LCS cho bài liên tiếp sẽ cho phép bỏ ký tự ở giữa và có thể trả kết quả quá lớn.

### 13.4. Đổi chi phí chỉnh sửa

Nếu chèn, xóa hoặc thay thế có chi phí khác 1, thay chi phí trên các chuyển tương ứng và khởi tạo biên theo tổng chi phí thích hợp. Nếu chi phí phụ thuộc ký tự, không chỉ nhân i hoặc j với một hằng số khi tính biên.

Nếu cho phép hoán đổi hai ký tự như một thao tác, bộ chuyển ba hướng trong bài chưa mô tả thao tác đó. Các biến thể về hoán đổi cũng có điều kiện khác nhau; cần đọc chính xác đề thay vì dùng tên “edit distance” như một công thức duy nhất.

Nếu chi phí có thể âm hoặc có các thao tác làm độ dài thay đổi rồi quay lại với tổng chi phí âm, cần xét mục tiêu có bị giảm vô hạn không. Các chương trình ở đây dùng chi phí đơn vị không âm và không gặp vấn đề ấy.

## 14. Chọn lời giải theo ràng buộc

| Dữ liệu và yêu cầu | Hướng nên cân nhắc | Giới hạn thực hành cần kiểm tra |
|---|---|---|
| LIS với n nhỏ | DP `O(n^2)` | Số cặp chỉ số và thời gian chấm |
| LIS với n khoảng 200000 | Tails và tìm kiếm nhị phân `O(n log n)` | Phân biệt lower_bound, upper_bound; lưu dấu vết nếu cần |
| LCS với hai độ dài vài nghìn | DP hai tiền tố `O(mn)` | Bộ nhớ bảng, thời gian cho tích hai độ dài |
| LCS chỉ cần độ dài | Hai hàng | Mất khả năng truy vết trực tiếp của bảng đầy đủ |
| LCS với cấu trúc phân biệt đặc biệt | Chuyển sang LIS vị trí khi giả thiết đúng | Không gộp sai các lần xuất hiện trùng |
| Edit distance chi phí đơn vị | DP hai tiền tố; hai hàng nếu chỉ cần giá trị | Có cho thay thế, hoán đổi hoặc chi phí khác không |
| Chỉ kiểm tra B là dãy con của A | Hai con trỏ | Không cần tính toàn bảng LCS |

“Vài nghìn” không phải một ngưỡng bảo đảm cho mọi môi trường. Hãy tính số ô và số thao tác theo giới hạn cụ thể. Ví dụ hai chuỗi dài 200000 cho khoảng 40 tỷ cặp vị trí; việc nén bảng chỉ giảm bộ nhớ, không biến thời gian `O(mn)` thành phù hợp.

Với bảng LCS có hai độ dài cùng bằng 2000 và `int` 32 bit, riêng dữ liệu các ô có khoảng `2001 * 2001 * 4` byte, xấp xỉ 16 triệu byte. Cộng thêm dữ liệu chuỗi và quản lý container trước khi đối chiếu giới hạn bộ nhớ.

Không lưu cả một chuỗi lời giải trong mọi ô nếu chỉ cần độ dài hoặc có thể truy vết bằng bảng số. Việc sao chép các chuỗi trung gian có thể làm chi phí lớn hơn nhiều so với phân tích mỗi ô là hằng số.

## 15. Kiểm tra lời giải được dựng, không chỉ độ dài

### 15.1. Với LIS

Một kết quả hợp lệ cần đồng thời:

1. Có đúng độ dài tối ưu được tính.
2. Là dãy con của đầu vào theo thứ tự chỉ số.
3. Các giá trị tăng nghiêm ngặt, hoặc không giảm nếu đề yêu cầu biến thể ấy.

Nếu chương trình lưu các chỉ số, có thể kiểm tra trực tiếp chỉ số tăng và quan hệ giữa các giá trị kề nhau. Nếu chỉ in giá trị, dùng hai con trỏ để kiểm tra dãy kết quả xuất hiện theo thứ tự trong đầu vào.

Không dùng kiểm tra “các giá trị đều xuất hiện trong mảng” thay cho quan hệ dãy con. Điều kiện ấy không kiểm tra thứ tự và có thể dùng một lần xuất hiện để giải thích nhiều phần tử trùng nhau.

### 15.2. Với LCS

Kiểm tra chuỗi kết quả là dãy con của A và của B, rồi kiểm tra độ dài bằng giá trị tối ưu. Có thể dùng hàm:

```cpp
bool isSubsequence(const string &small, const string &large) {
    int at = 0;
    for (char ch : large) {
        if (at < int(small.size()) && small[at] == ch) {
            ++at;
        }
    }
    return at == int(small.size());
}
```

Dãy rỗng là dãy con của mọi dãy; hàm trả đúng trong trường hợp đó. Điều kiện `at < small.size()` ngăn đọc vượt chuỗi.

Nếu hệ thống chấm yêu cầu một quy tắc phụ như LCS nhỏ nhất theo thứ tự từ điển, các chương trình truy vết một lời giải bất kỳ trong bài chưa đủ. Cần giải quyết riêng quy tắc phụ; phá hòa bằng “luôn đi lên” hoặc “luôn đi trái” không tự chứng minh được yêu cầu ấy.

### 15.3. Với các thao tác biến đổi

Nếu in danh sách thao tác, tự áp dụng chúng lên một bản sao của A theo đúng quy ước vị trí của đề, rồi xác nhận kết quả cuối bằng B. Kiểm tra số thao tác hoặc tổng chi phí bằng giá trị tối ưu.

Một đường truy vết đúng trên bảng chưa bảo đảm danh sách vị trí được in ra đúng sau những lần chèn, xóa. Kiểm tra bằng cách thực thi lại danh sách giúp tách lỗi tính khoảng cách và lỗi biểu diễn thao tác.

## 16. Ca kiểm thử nhỏ có khả năng phân biệt các lỗi

Các kết quả dưới đây là giá trị suy ra để đối chiếu, không phải báo cáo chạy mã hay kết quả chấm.

### 16.1. LIS tăng nghiêm ngặt

| Dãy | Độ dài | Điều được kiểm tra |
|---|---:|---|
| `[]` | 0 | Không lấy phần tử cuối của vector rỗng |
| `[7]` | 1 | Trường hợp cơ sở |
| `[1, 2, 3, 4]` | 4 | Nối được toàn dãy |
| `[4, 3, 2, 1]` | 1 | Không được sắp xếp trước |
| `[2, 2, 2]` | 1 | Tăng nghiêm ngặt, dùng lower_bound |
| `[3, 1, 2, 2, 4]` | 3 | Giá trị bằng nhau và thay đuôi |
| `[3, 5, 6, 2, 4]` | 3 | Tails cuối không nhất thiết là dãy con thật |
| `[-3, -2, -5, -1]` | 3 | Không phụ thuộc các giá trị phải dương |

Với n rất nhỏ, có thể liệt kê mọi tập con chỉ số theo thứ tự gốc, kiểm tra dãy giá trị tăng và lấy độ dài lớn nhất. Bộ đối chiếu này bám sát định nghĩa và có thể dùng để so với cả bản `O(n^2)` lẫn bản tails.

Các quan hệ hữu ích:

- Thêm một hằng số vào mọi giá trị không đổi LIS.
- Nhân mọi giá trị với cùng một số dương, nếu không tràn kiểu, không đổi các quan hệ so sánh nên không đổi LIS.
- Thêm một phần tử ở cuối không làm độ dài giảm và chỉ có thể tăng tối đa 1.
- Hoán vị tùy ý dãy có thể làm LIS đổi; đây không phải một quan hệ bất biến để dùng kiểm thử.

### 16.2. LCS

| A | B | Độ dài | Một kết quả hợp lệ |
|---|---|---:|---|
| Rỗng | `abc` | 0 | Rỗng |
| `abc` | `abc` | 3 | `abc` |
| `abc` | `def` | 0 | Rỗng |
| `aaaa` | `aa` | 2 | `aa` |
| `abcde` | `ace` | 3 | `ace` |
| `ab` | `ba` | 1 | `a` hoặc `b` |
| `aab` | `aba` | 2 | `aa` hoặc `ab` |

Các tính chất để tự đối chiếu:

```text
LCS_length(A, B) = LCS_length(B, A)
0 <= LCS_length(A, B) <= min(|A|, |B|)
LCS_length(A, A) = |A|
```

Thêm một ký tự vào cuối một phía không làm LCS giảm và tăng tối đa 1. Với chuỗi rất ngắn, có thể liệt kê dãy con của chuỗi ngắn hơn rồi dùng hai con trỏ kiểm tra trong chuỗi kia.

Không đếm mọi dãy con rồi dùng số lượng dãy trùng như độ dài LCS. Mục tiêu đang tối đa hóa độ dài một dãy chung, không đếm số cách chọn hay số chuỗi phân biệt.

### 16.3. Khoảng cách chỉnh sửa

| A | B | Khoảng cách chi phí đơn vị | Điều được kiểm tra |
|---|---|---:|---|
| Rỗng | Rỗng | 0 | Góc bảng cơ sở |
| Rỗng | `abc` | 3 | Cần chèn toàn bộ |
| `abc` | Rỗng | 3 | Cần xóa toàn bộ |
| `abc` | `abc` | 0 | Ký tự bằng nhau không tốn chi phí |
| `a` | `b` | 1 | Có phép thay thế |
| `abc` | `ab` | 1 | Một lần xóa |
| `ab` | `ba` | 2 | Không có phép hoán đổi giá 1 |
| `kitten` | `sitting` | 3 | Kết hợp thay thế và chèn |

Với mô hình chi phí đơn vị trong bài:

```text
abs(m - n) <= distance(A, B) <= max(m, n)
distance(A, B) = distance(B, A)
distance(A, A) = 0
```

Cận dưới đến từ chênh lệch độ dài. Cận trên đạt được bằng cách thay thế các vị trí ghép được rồi chèn hoặc xóa phần dài thừa. Nếu chi phí thao tác đổi, các tính chất cần được xét lại.

## 17. Khoanh vùng lỗi theo kết quả chấm

| Triệu chứng | Nguyên nhân nên kiểm tra |
|---|---|
| LIS chỉ sai khi có giá trị bằng nhau | `<` và `<=`, lower_bound và upper_bound bị dùng lẫn |
| Độ dài LIS đúng, dãy in ra sai thứ tự gốc | In thẳng tails hoặc lưu dấu vết không gắn chỉ số |
| LCS quá ngắn khi ký tự không liên tiếp | Nhầm subsequence với substring |
| LCS truy vết có chuỗi đúng nhưng không tối ưu | Đi về nguồn không giữ giá trị tối ưu hoặc dừng quá sớm |
| Chuỗi rỗng bị đọc sai | Dùng định dạng nhập không biểu diễn được dòng trống theo đề |
| Edit distance sai ngay khi một phía rỗng | Khởi tạo hàng 0, cột 0 bằng 0 như LCS |
| Edit distance của `a`, `b` ra 2 thay vì 1 | Dùng công thức chỉ chèn/xóa cho bài có thay thế |
| Edit distance của `ab`, `ba` ra 1 | Tự cho phép hoán đổi mà đề không cho |
| Bản hai hàng sai nhưng bảng đầy đủ đúng | Nguồn cũ, mới hoặc biên current[0] không đúng |
| Chạy chậm hoặc vượt bộ nhớ | Dùng `O(mn)` khi tích độ dài quá lớn, hoặc lưu chuỗi trong mọi ô |

Với **Wrong Answer**, hãy chọn ca nhỏ phân biệt đúng biến thể: phần tử bằng nhau cho LIS, ký tự bị ngắt giữa cho LCS, một ký tự khác nhau cho phép thay thế. Ca ngẫu nhiên lớn khó giúp nhận ra lỗi mô hình hơn một phản ví dụ có chủ đích.

Với **Time Limit Exceeded**, tính số cặp vị trí thật sự được xét. Chỉ thay kiểu mảng, nén hàng hoặc dùng `long long` không giảm bậc thời gian. Với LIS, một chuyển từ `O(n^2)` sang tails cần bất biến đúng; với LCS, muốn nhanh hơn phải dựa vào cấu trúc cụ thể của dữ liệu hoặc một thuật toán khác phù hợp.

Với **Memory Limit Exceeded**, phân biệt cần độ dài hay cần cả lời giải. Hai hàng có thể đủ cho giá trị, nhưng phải có kế hoạch truy vết nếu đề cần in dãy. Không xóa bảng rồi tiếp tục dùng cách truy vết đòi hỏi toàn bảng.

Sau mỗi sửa đổi, kiểm tra lại ca đã gây lỗi và ca sát điều kiện vừa sửa. Không thay lower_bound bằng upper_bound chỉ vì một đáp án mẫu chưa đúng mà chưa xác định đề yêu cầu quan hệ nào.

## 18. Bài tập tự kiểm tra

### Câu 1

Cho `[5, 1, 4, 2, 3]`. Tìm độ dài LIS tăng nghiêm ngặt, một LIS và số lần xóa ít nhất để phần còn lại tăng nghiêm ngặt.

### Câu 2

Với `[2, 2, 2]`, hãy so sánh kết quả khi dùng lower_bound và upper_bound. Mỗi lựa chọn tương ứng yêu cầu nào?

### Câu 3

Vì sao không thể luôn in tails làm một LIS? Dùng `[3, 5, 6, 2, 4]` để chỉ ra vấn đề.

### Câu 4

Cho A là `"abc"`, B là `"acb"`. Tìm LCS, số lần chèn/xóa ít nhất để biến A thành B khi không cho thay thế, và độ dài dãy siêu chung ngắn nhất.

### Câu 5

Cho A là `"a"`, B là `"b"`. So sánh đáp án giữa mô hình chỉ chèn/xóa và mô hình có thay thế giá 1. Vì sao không dùng cùng công thức từ LCS?

### Câu 6

Nếu chỉ được xóa từ `"abc"` để thu được `"acd"`, lấy `m - LCS_length` có cho số thao tác hợp lệ không? Cần kiểm tra điều kiện nào?

### Câu 7

Trong DP edit distance hai hàng, vì sao phải đặt `current[0] = i` ở mỗi hàng? Ô này biểu diễn bài toán gì?

### Câu 8

Một chương trình tìm LCS cho hai chuỗi dài 200000, dùng hai hàng nên bộ nhớ nhỏ. Điều đó có đủ để kết luận chạy kịp không? Hãy xét số ô được tính.

## 19. Đáp án tự đối chiếu

### Câu 1

LIS dài 3, một lời giải là `[1, 2, 3]`. Cần xóa ít nhất `5 - 3 = 2` phần tử, chẳng hạn xóa 5 và 4.

### Câu 2

Lower_bound thay vị trí đầu tiên có đuôi không nhỏ hơn x, nên các số 2 bằng nhau không kéo dài dãy: kết quả 1 cho tăng nghiêm ngặt. Upper_bound tìm vị trí đầu tiên lớn hơn x, cho phép nối các số bằng nhau: kết quả 3 cho không giảm.

### Câu 3

Tails cuối có thể là `[2, 4, 6]`, nhưng 6 xuất hiện trước 2 và 4 trong đầu vào. Các đuôi tối ưu cho từng độ dài không nhất thiết thuộc cùng một dãy. Muốn in LIS, lưu chỉ số đại diện và liên kết về phần tử trước.

### Câu 4

LCS dài 2, có thể là `"ab"` hoặc `"ac"`. Số lần chèn/xóa ít nhất là `3 + 3 - 2*2 = 2`. Dãy siêu chung ngắn nhất dài `3 + 3 - 2 = 4`, chẳng hạn `"abcb"`.

### Câu 5

LCS dài 0 nên chỉ chèn/xóa cần 2 thao tác: xóa a và chèn b. Có thay thế giá 1 thì chỉ cần một lần thay a bằng b. Phép thay thế rẻ hơn một lần xóa cộng một lần chèn, nên công thức chỉ dựa vào số phần tử giữ chung không trả lời mô hình mới.

### Câu 6

Không. Ký tự d không xuất hiện trong A, nên không thể tạo đúng B chỉ bằng xóa. Điều kiện cần và đủ là B là dãy con của A; chỉ khi đó số lần xóa bằng `m - n`.

### Câu 7

Ô ấy là chi phí biến tiền tố A dài i thành chuỗi rỗng, cần xóa i ký tự. Vì i thay đổi theo hàng, giữ một giá trị cũ hoặc khởi tạo bằng 0 sẽ làm sai điều kiện biên và có thể ảnh hưởng các ô bên phải.

### Câu 8

Không. Bảng vẫn tính khoảng `200000 * 200000 = 40000000000` cặp vị trí. Hai hàng giảm bộ nhớ nhưng thời gian vẫn `O(mn)`, nên cần một hướng phù hợp hơn với ràng buộc và cấu trúc cụ thể của bài toán.