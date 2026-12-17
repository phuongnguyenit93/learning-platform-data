# Giải bài toán dãy con, đường đi và tối ưu theo tiền tố

Nhiều bài quy hoạch động trên dãy và lưới có chung một cách xây dựng: cố định phần cuối của lời giải rồi tìm trạng thái có thể đứng ngay trước nó. Với dãy con, đó là phần tử trước phần tử cuối; với đường đi, đó là ô trước ô đích; với cách chia dãy, đó là tiền tố đứng trước đoạn cuối.

Cách nhìn này giúp xác định trạng thái, tách các trường hợp chuyển và tìm thứ tự tính. Nó cũng giúp tránh việc chép một công thức quen thuộc nhưng dùng sai ý nghĩa của chỉ số.

Bài học trình bày ba ví dụ có chương trình C++17: dãy con tăng dài nhất, đường đi có tổng chi phí nhỏ nhất trên lưới và chia tiền tố thành các đoạn có chi phí. Các phần mở rộng kết nối chúng với dãy con chung, tổng đoạn con và tối ưu phép chuyển.

## 1. Phân biệt dãy con, đoạn con và tiền tố

Với dãy:

```text
a = [4, 1, 3, 2, 5]
```

Ta có:

| Khái niệm | Điều kiện | Ví dụ |
|---|---|---|
| Dãy con, subsequence | Chọn một số phần tử, giữ thứ tự chỉ số; có thể bỏ qua phần tử ở giữa | `[1, 2, 5]` |
| Đoạn con liên tiếp, subarray | Chọn tất cả phần tử từ một chỉ số trái đến một chỉ số phải | `[1, 3, 2]` |
| Tiền tố, prefix | Đoạn bắt đầu từ phần tử đầu tiên | `[4, 1, 3]` |

Dãy `[1, 2, 5]` không phải đoạn liên tiếp của dãy ban đầu. Nếu đề cần đoạn liên tiếp, không thể dùng công thức cho phép nhảy qua tùy ý các phần tử.

Ngoài ra, cần phân biệt hai ý nghĩa trạng thái:

```text
end[i]  = kết quả tốt nhất bắt buộc kết thúc tại phần tử i.
best[i] = kết quả tốt nhất nằm trong i phần tử đầu.
```

Một lời giải tốt nhất trong tiền tố có thể kết thúc trước phần tử cuối tiền tố. Vì vậy, `end[n - 1]` không luôn là đáp án cho toàn dãy.

## 2. Khung suy nghĩ qua phần cuối

Trước mỗi bài, hãy trả lời lần lượt:

1. Một trạng thái đại diện cho những lời giải nào?
2. Phần tử, ô hoặc đoạn cuối đã được cố định bởi trạng thái chưa?
3. Nếu bỏ phần cuối đó, còn lại trạng thái nào?
4. Những trạng thái trước nào hợp lệ?
5. Gộp chúng bằng lấy lớn nhất, lấy nhỏ nhất hay cộng số cách?
6. Thứ tự nào bảo đảm các trạng thái nguồn đã được tính?

Một công thức dạng tổng quát là:

```text
Giá trị tại trạng thái mới
    = tổng hợp các phương án từ trạng thái trước hợp lệ
      sau khi thêm quyết định cuối.
```

Phép tổng hợp phụ thuộc câu hỏi của đề. Đếm đường đi dùng phép cộng, còn tối thiểu hóa chi phí dùng phép lấy nhỏ nhất. Cùng hình dạng chuyển trạng thái không có nghĩa là cùng khởi tạo hay cùng phép tổng hợp.

## 3. Bài toán 1: dãy con tăng nghiêm ngặt dài nhất

### Đề bài

Cho dãy `a` gồm `n` số nguyên. Tìm độ dài lớn nhất của một dãy con có giá trị tăng nghiêm ngặt.

Nếu chọn các chỉ số `i1, i2, ..., ik`, yêu cầu:

```text
i1 < i2 < ... < ik
a[i1] < a[i2] < ... < a[ik]
```

Ràng buộc cho lời giải đầu tiên:

```text
0 ≤ n ≤ 2500
-10^9 ≤ a[i] ≤ 10^9
```

Đầu vào gồm `n`, sau đó là `n` số. In ra độ dài dãy con tăng dài nhất. Khi `n = 0`, đáp án bằng `0`.

Ví dụ:

```text
Input
6
3 1 2 2 5 4

Output
3
```

Có thể chọn `[1, 2, 5]` hoặc `[1, 2, 4]`. Không được chọn cả hai số `2` trong cùng một dãy tăng nghiêm ngặt.

### Trạng thái bắt buộc kết thúc tại một vị trí

Đặt:

```text
length[i] = độ dài lớn nhất của dãy con tăng nghiêm ngặt
            bắt buộc kết thúc tại a[i].
```

Nếu chỉ lấy `a[i]`, ta có độ dài `1`. Nếu trước nó là một phần tử tại chỉ số `j`, điều kiện nối là:

```text
j < i và a[j] < a[i].
```

Do đó:

```text
length[i] = max(1, length[j] + 1 với mọi j < i và a[j] < a[i]).
```

Cách định nghĩa theo phần tử cuối và xét các vị trí nhỏ hơn cũng là công thức cơ bản trong [cp-algorithms: Longest Increasing Subsequence](https://cp-algorithms.com/dynamic_programming/longest_increasing_subsequence.html).

Sau khi tính xong, đáp án là giá trị lớn nhất trong toàn bộ mảng `length`. Không chỉ lấy ô cuối cùng: với dãy `[1, 2, 3, 0]`, độ dài kết thúc ở phần tử cuối là `1`, nhưng đáp án toàn dãy là `3`.

### Theo dõi ví dụ

| Chỉ số `i` | `a[i]` | `length[i]` | Một dãy con đạt giá trị đó |
|---:|---:|---:|---|
| 0 | 3 | 1 | `[3]` |
| 1 | 1 | 1 | `[1]` |
| 2 | 2 | 2 | `[1, 2]` |
| 3 | 2 | 2 | `[1, 2]` |
| 4 | 5 | 3 | `[1, 2, 5]` |
| 5 | 4 | 3 | `[1, 2, 4]` |

Ở chỉ số `3`, phần tử `2` tại chỉ số `2` không thể đứng trước nó trong dãy tăng nghiêm ngặt, vì hai giá trị bằng nhau.

### Chứng minh công thức

Mọi dãy con tăng kết thúc tại `i` hoặc chỉ có một phần tử, hoặc có một phần tử đứng ngay trước tại chỉ số `j` thỏa hai điều kiện nối.

Trong trường hợp thứ hai, phần trước đó có độ dài không vượt `length[j]`. Do vậy, độ dài toàn dãy không vượt `length[j] + 1`.

Ngược lại, từ một dãy đạt `length[j]`, nếu `j < i` và `a[j] < a[i]`, nối `a[i]` vào sẽ tạo một dãy con tăng hợp lệ. Công thức xét mọi khả năng nên lấy được giá trị tối ưu.

### Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::cin >> n;

    std::vector<long long> a(n);
    for (long long& x : a) {
        std::cin >> x;
    }

    std::vector<int> length(n, 1);
    int answer = 0;

    for (int i = 0; i < n; ++i) {
        for (int j = 0; j < i; ++j) {
            if (a[j] < a[i]) {
                length[i] = std::max(length[i], length[j] + 1);
            }
        }
        answer = std::max(answer, length[i]);
    }

    std::cout << answer << '\n';
    return 0;
}
```

Có `n` trạng thái; trạng thái `i` xét `i` vị trí trước, nên thời gian là `O(n²)`, bộ nhớ là `O(n)`. Giá trị phần tử có thể âm hoặc rất lớn, nhưng công thức chỉ so sánh chúng, không dùng giá trị làm chỉ số mảng.

### Nếu cần in ra một dãy con

Khi cập nhật `length[i]` từ `length[j] + 1`, có thể lưu `parent[i] = j`. Sau đó lấy vị trí có độ dài lớn nhất, lần theo các chỉ số cha và đảo ngược kết quả.

Nếu đề chỉ yêu cầu độ dài, không cần lưu mọi dãy cụ thể tại mỗi trạng thái. Lưu một vector dài cho từng vị trí sẽ làm phát sinh nhiều sao chép và tăng bộ nhớ không cần thiết.

## 4. Khi giới hạn lớn hơn: thay cách lưu để giảm phép chuyển

Nếu `n` đến hàng trăm nghìn, xét mọi cặp chỉ số là quá nhiều. Một mô hình khác cho LIS là:

```text
tails[len - 1] = giá trị cuối nhỏ nhất có thể
                 của một dãy con tăng độ dài len
                 trong phần đầu vào đã xử lý.
```

Với cùng độ dài, giá trị cuối nhỏ hơn không làm mất cơ hội nối một phần tử lớn hơn về sau. Vì vậy, khi đọc `x`, tìm vị trí đầu tiên có giá trị không nhỏ hơn `x`:

```cpp
std::vector<long long> tails;
for (long long x : a) {
    auto it = std::lower_bound(tails.begin(), tails.end(), x);
    if (it == tails.end()) {
        tails.push_back(x);
    } else {
        *it = x;
    }
}
// tails.size() là độ dài LIS.
```

Mảng `tails` được giữ tăng, nên tìm vị trí bằng tìm kiếm nhị phân cho thời gian `O(n log n)`. Đây là một thay đổi về ý nghĩa trạng thái, không phải chỉ thay vòng lặp bằng tìm kiếm nhị phân mà giữ nguyên định nghĩa `length[i]`.

Các giá trị đang nằm trong `tails` không nhất thiết tạo thành một dãy con theo thứ tự xuất hiện trong đầu vào. Muốn truy vết cần lưu thêm thông tin chỉ số và tiền nhiệm phù hợp.

Nếu yêu cầu không giảm thay vì tăng nghiêm ngặt, dấu so sánh và cách tìm vị trí phải thay đổi tương ứng. Không sửa một dấu trong đề rồi mặc định mọi thành phần còn lại vẫn đúng.

Một hướng khác là quay lại công thức `length[i]`: cần giá trị lớn nhất của các trạng thái trước có `a[j] < a[i]`. Sau nén tọa độ, đó là truy vấn lớn nhất trên một tiền tố của miền **giá trị**. Cấu trúc hỗ trợ truy vấn này có thể giảm thời gian, nhưng phải giữ riêng điều kiện thứ tự chỉ số bằng cách xử lý phần tử lần lượt. Với tăng nghiêm ngặt, chỉ truy vấn các hạng nhỏ hơn hạng hiện tại.

## 5. Dãy con chung dài nhất là DP trên hai tiền tố

Cho hai dãy hoặc chuỗi `X`, `Y` có độ dài lần lượt `n`, `m`. Dãy con chung dài nhất, LCS, là một dãy xuất hiện theo đúng thứ tự trong cả hai, nhưng có thể bỏ qua phần tử.

Đặt:

```text
lcs[i][j] = độ dài dãy con chung dài nhất
            giữa i phần tử đầu của X và j phần tử đầu của Y.
```

Biên:

```text
lcs[0][j] = 0
lcs[i][0] = 0
```

Với chỉ số phần tử bắt đầu từ `0`:

```text
Nếu X[i - 1] == Y[j - 1]:
    lcs[i][j] = lcs[i - 1][j - 1] + 1

Ngược lại:
    lcs[i][j] = max(lcs[i - 1][j], lcs[i][j - 1])
```

Khi hai phần tử cuối khác nhau, chúng không thể cùng đại diện cho phần tử cuối của một dãy con chung. Cần bỏ ít nhất một trong hai khỏi cặp tiền tố đang xét. Khi bằng nhau, tồn tại một lời giải tối ưu ghép cặp chúng và nối vào lời giải của hai tiền tố ngắn hơn.

Ví dụ, `X = "ABC"` và `Y = "BAC"` có LCS dài `2`, chẳng hạn `"AC"` hoặc `"BC"`. Đó không phải bài tìm chuỗi con liên tiếp chung dài nhất; ở ví dụ này không có chuỗi con liên tiếp chung dài `2`.

Có `(n + 1)(m + 1)` ô, mỗi ô có số phép chuyển hằng số, nên thời gian là `O(nm)`. Có thể dùng hai hàng để tính độ dài với bộ nhớ `O(m)`. Nếu nén còn một hàng, phải bảo toàn cả giá trị chéo trên trái cũ, ngoài giá trị phía trên và phía trái; ghi đè thiếu giá trị chéo sẽ làm sai công thức.

LCS cho thấy “tối ưu theo tiền tố” có thể dùng nhiều tiền tố cùng lúc, mỗi tiền tố thuộc một dãy khác nhau.

## 6. Bài toán 2: đường đi có tổng chi phí nhỏ nhất trên lưới

### Đề bài

Cho lưới `R × C`. Mỗi ô có một chi phí nguyên không âm, hoặc bằng `-1` nếu là ô cấm. Bắt đầu tại ô trên cùng bên trái, cần đến ô dưới cùng bên phải. Mỗi bước chỉ được đi sang phải hoặc xuống dưới.

Chi phí đường đi là tổng chi phí của tất cả ô đi qua, bao gồm cả ô bắt đầu và ô kết thúc.

Ràng buộc:

```text
1 ≤ R, C ≤ 1000
Mỗi ô bằng -1 hoặc có giá trị trong khoảng 0..10^9.
```

Đầu vào gồm `R C`, sau đó là `R` hàng, mỗi hàng `C` số. In tổng chi phí nhỏ nhất hoặc `-1` nếu không có đường đi.

Ví dụ:

```text
Input
3 4
1 3 -1 2
2 1 5 1
-1 2 1 4

Output
11
```

Một đường đi tối ưu đi qua các chi phí:

```text
1 → 2 → 1 → 2 → 1 → 4
```

### Trạng thái và bước cuối

Đặt:

```text
cost[r][c] = chi phí nhỏ nhất từ ô đầu đến ô (r, c).
```

Nếu ô cấm hoặc không đến được, giá trị là `INF`, biểu diễn không khả thi.

Đường đi đến `(r, c)` phải đến từ đúng một trong hai ô:

```text
(r - 1, c): đi xuống
(r, c - 1): đi sang phải
```

Với ô hợp lệ không phải điểm đầu:

```text
cost[r][c] = grid[r][c] + min(cost[r - 1][c], cost[r][c - 1])
```

Chỉ áp dụng phép cộng khi có ít nhất một nguồn đến được. Nguồn nằm ngoài lưới được coi là không khả thi.

Khởi tạo ô đầu bằng chi phí của chính nó nếu không bị cấm. Không khởi tạo bằng `0` trong đề này, vì tổng có tính cả ô đầu.

Tư duy xác định ô ngay trước và tính ô nguồn trước ô đích được trình bày với các biến thể đếm và tối ưu trong [USACO Guide: Paths on Grids](https://usaco.guide/gold/paths-grids).

### Thứ tự tính

Duyệt từ hàng trên xuống dưới, trong mỗi hàng từ trái sang phải. Khi tính một ô, ô phía trên thuộc hàng đã xử lý và ô bên trái thuộc phần đã xử lý của hàng hiện tại.

Bảng giá trị cho ví dụ:

| Hàng | Cột 1 | Cột 2 | Cột 3 | Cột 4 |
|---|---:|---:|---:|---:|
| 1 | 1 | 4 | INF | INF |
| 2 | 3 | 4 | 9 | 10 |
| 3 | INF | 6 | 7 | 11 |

Ô hàng 1 cột 4 không đến được dù không phải ô cấm: ô bên trái bị chặn và không có ô phía trên. “Ô hợp lệ” và “ô có thể đến được” là hai điều kiện khác nhau.

### Chứng minh

Với điểm đầu, chi phí được khởi tạo đúng. Xét một ô khác theo thứ tự duyệt.

Mọi đường hợp lệ đến nó phải kết thúc bằng một trong hai bước cho phép. Bỏ ô cuối để lại đường đến ô phía trên hoặc phía trái. Theo giả thiết các ô nguồn đã đúng, chi phí tiền tố tốt nhất là giá trị nhỏ hơn trong hai ô nguồn.

Thêm chi phí ô hiện tại tạo đường hợp lệ đạt công thức. Ngược lại, không đường nào có chi phí thấp hơn công thức vì tiền tố của nó không thể tốt hơn giá trị tối ưu tại nguồn. Ô cấm không nhận đường nào. Do đó mọi giá trị được tính đúng.

## 7. Nén DP lưới còn một hàng

Dùng mảng `dp[c]`. Ngay trước khi cập nhật ô hiện tại:

```text
dp[c]     đang là chi phí đến ô phía trên.
dp[c - 1] đã là chi phí đến ô bên trái của hàng hiện tại.
```

Sự khác nhau này quyết định hướng duyệt trái sang phải. Nếu duyệt ngược lại, `dp[c - 1]` vẫn là giá trị hàng trước và không còn đại diện cho ô bên trái cần dùng.

Khi gặp ô cấm, phải đặt `dp[c] = INF`. Nếu giữ nguyên, giá trị của ô phía trên có thể bị hiểu nhầm thành một đường đi xuyên qua ô cấm trong hàng hiện tại.

### Chương trình C++17

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int rows, cols;
    std::cin >> rows >> cols;

    const long long INF = std::numeric_limits<long long>::max() / 4;
    std::vector<long long> dp(cols, INF);

    for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < cols; ++c) {
            long long cell;
            std::cin >> cell;

            if (cell == -1) {
                dp[c] = INF;
                continue;
            }

            if (r == 0 && c == 0) {
                dp[c] = cell;
                continue;
            }

            long long best = dp[c];
            if (c > 0) {
                best = std::min(best, dp[c - 1]);
            }

            dp[c] = (best == INF ? INF : best + cell);
        }
    }

    std::cout << (dp[cols - 1] == INF ? -1 : dp[cols - 1]) << '\n';
    return 0;
}
```

Mỗi ô được xử lý một lần, thời gian `O(RC)`, bộ nhớ phụ `O(C)`. Chương trình đọc trực tiếp từng ô nên không lưu thêm toàn bộ lưới.

Một đường đi có đúng `R + C - 1` ô. Với giới hạn đã cho, chi phí hợp lệ không vượt `1999 × 10^9`, cần kiểu rộng hơn số nguyên có dấu 32 bit. `INF` được chọn cao hơn mọi đáp án hợp lệ, và chương trình không cộng vào nguồn không khả thi.

Nếu cần in đường đi, mảng một hàng này chưa lưu lựa chọn tiền nhiệm. Cần thêm dữ liệu truy vết hoặc một cách tính lại được phân tích riêng.

### Nếu đề yêu cầu đếm đường đi

Trạng thái có thể đổi thành số đường đến từng ô:

```text
ways[r][c] = ways[r - 1][c] + ways[r][c - 1]
```

Điểm đầu có một cách đi nếu không bị cấm; ô cấm có `0` cách. Nếu đề yêu cầu modulo `M`, thực hiện phép cộng và lấy modulo theo yêu cầu.

Không dùng `min` cho bài đếm; không dùng `0` để biểu diễn không đến được trong bài chi phí nếu đường đi có thể có chi phí `0`.

Nếu cho phép di chuyển theo bốn hướng, các trạng thái có thể tạo chu trình. Một lần quét hàng như trên không còn có lập luận nguồn đã được giải trước đích. Phải phân tích lại mô hình đường đi và thuật toán tương ứng.

## 8. Bài toán 3: chia tiền tố thành các đoạn tối ưu

### Đề bài

Cho dãy `a[1..n]`. Chia toàn bộ dãy thành các đoạn liên tiếp không rỗng, mỗi đoạn dài không quá `K`.

Chi phí của một đoạn là:

```text
F + giá trị lớn nhất trong đoạn - giá trị nhỏ nhất trong đoạn.
```

`F` là chi phí cố định cho mỗi đoạn. Tìm tổng chi phí nhỏ nhất.

Ràng buộc:

```text
0 ≤ n ≤ 2000
1 ≤ K ≤ 2000
0 ≤ F ≤ 10^9
0 ≤ a[i] ≤ 10^9
```

Dãy rỗng có chi phí `0`.

Đầu vào gồm `n K F`, sau đó là `n` phần tử. In chi phí nhỏ nhất.

Ví dụ:

```text
Input
5 3 5
4 1 3 8 9

Output
14
```

Chia thành `[4, 1, 3]` và `[8, 9]` có chi phí:

```text
(5 + 4 - 1) + (5 + 9 - 8) = 8 + 6 = 14.
```

### Trạng thái cho toàn bộ một tiền tố

Đặt:

```text
dp[i] = chi phí nhỏ nhất để chia hết i phần tử đầu tiên.
```

Từ “chia hết” có nghĩa không được bỏ phần tử ở giữa và không được chọn tùy ý một dãy con. Khi `i = 0`, tiền tố rỗng đã được chia với chi phí `0`:

```text
dp[0] = 0.
```

Xét đoạn cuối có độ dài `len`, với:

```text
1 ≤ len ≤ min(K, i).
```

Đoạn cuối là `[i - len + 1, i]`; phần trước nó là tiền tố dài `i - len`. Vì vậy:

```text
dp[i] = min theo len của:
        dp[i - len] + F
        + max(a[i - len + 1..i])
        - min(a[i - len + 1..i]).
```

Mỗi cách chia có một đoạn cuối xác định. Khi bỏ đoạn đó, phần còn lại đúng là một bài toán con cùng dạng trên tiền tố ngắn hơn.

### Tính chi phí đoạn cuối khi mở rộng

Nếu mỗi lần thử `len` lại quét toàn bộ đoạn để tìm lớn nhất và nhỏ nhất, một trạng thái có thể tốn `O(K²)`, toàn bộ lên tới `O(nK²)`.

Thay vào đó, giữ `low` và `high` khi mở rộng đoạn từ phải sang trái:

```text
Ban đầu chỉ có a[i].
Thêm a[i - 1]: cập nhật low và high.
Thêm a[i - 2]: tiếp tục cập nhật low và high.
...
```

Mỗi độ dài mới chỉ thêm một phần tử, nên cập nhật chi phí mất `O(1)`. Khi đó toàn bộ thuật toán là `O(nK)`.

Đây là tối ưu cách tính phép chuyển. Định nghĩa `dp[i]` và tập những đoạn cuối được xét không đổi.

### Theo dõi ví dụ

| Tiền tố dài `i` | `dp[i]` | Một cách chia đạt giá trị đó |
|---:|---:|---|
| 0 | 0 | Không có đoạn |
| 1 | 5 | `[4]` |
| 2 | 8 | `[4, 1]` |
| 3 | 8 | `[4, 1, 3]` |
| 4 | 13 | `[4, 1, 3]`, `[8]` |
| 5 | 14 | `[4, 1, 3]`, `[8, 9]` |

Khi tính `dp[5]`, những độ dài cuối được thử là `1`, `2`, `3`:

```text
len = 1: dp[4] + chi phí [9]       = 13 + 5 = 18
len = 2: dp[3] + chi phí [8, 9]    = 8 + 6 = 14
len = 3: dp[2] + chi phí [3, 8, 9] = 8 + 11 = 19
```

Kết quả nhỏ nhất là `14`.

## 9. Chương trình C++17 cho bài chia đoạn

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, maxLength;
    long long fixedCost;
    std::cin >> n >> maxLength >> fixedCost;

    std::vector<long long> a(n + 1);
    for (int i = 1; i <= n; ++i) {
        std::cin >> a[i];
    }

    const long long INF = std::numeric_limits<long long>::max() / 4;
    std::vector<long long> dp(n + 1, INF);
    dp[0] = 0;

    for (int i = 1; i <= n; ++i) {
        long long low = a[i];
        long long high = a[i];
        int limit = std::min(maxLength, i);

        for (int len = 1; len <= limit; ++len) {
            int left = i - len + 1;
            low = std::min(low, a[left]);
            high = std::max(high, a[left]);

            long long candidate = dp[left - 1] + fixedCost + high - low;
            dp[i] = std::min(dp[i], candidate);
        }
    }

    std::cout << dp[n] << '\n';
    return 0;
}
```

Với `K ≥ 1`, mọi tiền tố đều có thể chia thành các đoạn một phần tử, nên mọi nguồn `dp[left - 1]` trong chương trình đều khả thi. Ở biến thể có cấm một số độ dài, cần kiểm tra tính khả thi của nguồn trước khi cộng.

Thời gian là `O(n × min(n, K))`, thường viết gọn `O(nK)`; bộ nhớ `O(n)` cho dãy và các giá trị DP.

Luôn có cách chia từng phần tử riêng, có tổng chi phí `nF`, không vượt `2 × 10^12`. Các phép tính chi phí cần dùng `long long`, kể cả khi mỗi phần tử riêng lẻ vừa trong `int`.

### Chứng minh

Mọi cách chia hợp lệ của tiền tố dài `i` có đoạn cuối dài từ `1` đến `min(K, i)`. Nếu đoạn ấy bắt đầu ở `left`, phần còn lại chia hết tiền tố dài `left - 1` và có chi phí ít nhất `dp[left - 1]`.

Vì chi phí đoạn cuối chỉ phụ thuộc các phần tử trong chính đoạn đó, thay phần chia trước bằng cách tối ưu của tiền tố `left - 1` không ảnh hưởng đoạn cuối. Mỗi ứng viên của công thức vì vậy có thể được tạo thành bởi một cách chia hợp lệ, và mọi cách chia hợp lệ đều được bao phủ bởi một ứng viên.

Lấy nhỏ nhất trên các ứng viên cho đúng chi phí tối ưu.

### Tiền tố không đồng nghĩa với tổng tiền tố

`dp[i]` là đáp án tối ưu cho tiền tố, còn `prefixSum[i]` là tổng số học của tiền tố. Chúng có thể cùng dùng chỉ số `i` nhưng có ý nghĩa khác nhau.

Nếu chi phí đoạn phụ thuộc tổng, tổng tiền tố có thể giúp tính:

```text
sum(left..right) = prefixSum[right] - prefixSum[left - 1].
```

Giá trị lớn nhất hoặc nhỏ nhất trên một đoạn không được tính bằng cách lấy hiệu hai giá trị lớn nhất hoặc nhỏ nhất của các tiền tố. Với bài hiện tại, cập nhật `low`, `high` khi mở rộng đoạn là cách tính chi phí phù hợp với vòng lặp.

## 10. Đoạn con có tổng lớn nhất: kết thúc tại đây và tốt nhất đến đây

Xét bài tìm tổng lớn nhất của một đoạn liên tiếp không rỗng trong dãy không rỗng.

Đặt:

```text
ending[i] = tổng lớn nhất của đoạn liên tiếp bắt buộc kết thúc tại i.
```

Một đoạn như vậy hoặc chỉ có `a[i]`, hoặc nối `a[i]` vào một đoạn kết thúc tại `i - 1`:

```text
ending[i] = max(a[i], ending[i - 1] + a[i]).
```

Đáp án tốt nhất trong tiền tố được cập nhật:

```text
best[i] = max(best[i - 1], ending[i]).
```

Khởi tạo `ending[0] = best[0] = a[0]`. Hai giá trị trước đủ cho bước kế tiếp, nên có thể dùng thời gian `O(n)` và bộ nhớ phụ `O(1)`.

Với dãy `[-5, -2, -7]`, đáp án cho đoạn không rỗng là `-2`, không phải `0`. Nếu cho phép đoạn rỗng, đó là một đề khác và phải điều chỉnh khởi tạo hoặc cách lấy đáp án.

Sự khác nhau với LIS nằm ở nguồn chuyển:

```text
Đoạn liên tiếp: phần trước phải kết thúc ở i - 1.
Dãy con:       phần trước có thể kết thúc ở nhiều j < i.
```

Ràng buộc liên tiếp làm số nguồn cần xét giảm mạnh. Không thể tự bỏ ràng buộc đó để dùng một công thức quen thuộc cho “dãy con”.

## 11. Nhìn ba mẫu như đường đi trong đồ thị trạng thái

Có thể coi mỗi trạng thái là một đỉnh và mỗi phép chuyển hợp lệ là một cạnh.

| Bài toán | Đỉnh trạng thái | Cạnh chuyển | Giá trị tối ưu |
|---|---|---|---|
| LIS theo vị trí cuối | Vị trí phần tử | Từ `j` đến `i` khi `j < i`, `a[j] < a[i]` | Số phần tử lớn nhất |
| Đường đi lưới | Ô hợp lệ | Sang phải hoặc xuống | Tổng chi phí nhỏ nhất |
| Chia tiền tố | Số phần tử đã chia | Từ `j` đến `i` khi đoạn `j + 1..i` được phép | Tổng chi phí đoạn nhỏ nhất |

Trong cả ba, mỗi cạnh đi theo một hướng tiến triển:

- LIS tăng chỉ số.
- Lưới tăng hàng hoặc cột.
- Chia tiền tố tăng độ dài đã xử lý.

Vì không quay về trạng thái trước đó, có thể tính theo thứ tự nguồn trước đích. Đây là lý do một lượt DP có cơ sở.

Cách nhìn đồ thị cũng giúp chọn đáp án. Bài lưới yêu cầu một ô đích cụ thể; chia tiền tố yêu cầu đỉnh `n`; LIS có thể kết thúc tại nhiều vị trí nên cần lấy lớn nhất trên mọi đỉnh kết thúc.

Nếu một chuyển mới cho phép quay lại chỉ số nhỏ hơn hoặc vị trí cũ, cần kiểm tra lại tính không có chu trình. Không chỉ thêm chuyển vào công thức cũ rồi giữ nguyên thứ tự tính.

## 12. Những tối ưu nào có căn cứ?

Sau khi có công thức đúng, xác định chi phí đang nằm ở đâu:

| Nguồn chi phí | Ví dụ | Hướng xem xét |
|---|---|---|
| Quá nhiều trạng thái | Hai dãy đều rất dài trong LCS | Xem ràng buộc, cấu trúc đặc biệt hoặc chọn mô hình khác |
| Quá nhiều nguồn cho mỗi trạng thái | Mọi `j < i` trong LIS | Tìm đại lượng tổng hợp có thể truy vấn nhanh |
| Tính lại chi phí của cùng loại đoạn | Tìm max/min bằng cách quét lại mỗi đoạn | Cập nhật khi mở rộng hoặc tiền xử lý phù hợp |
| Lưu quá nhiều lớp | DP lưới chỉ đọc hàng trước | Nén hàng và chứng minh ý nghĩa từng ô đang lưu |
| Lưu toàn bộ phương án thay vì giá trị | Một vector dãy con cho mỗi vị trí | Lưu giá trị và tiền nhiệm nếu cần truy vết |

Không phải công thức nào có `min` trên tiền tố cũng dùng được cùng một kỹ thuật tối ưu. Muốn dùng cấu trúc dữ liệu, cần biến phần phụ thuộc vào trạng thái trước thành một truy vấn mà cấu trúc đó hỗ trợ. Muốn bỏ một ứng viên, cần chứng minh nó không còn có thể cải thiện kết quả.

Với bài chia đoạn, chỉ giữ một tiền tố có `dp` nhỏ nhất là chưa đủ: chi phí đoạn cuối còn phụ thuộc vị trí bắt đầu và các phần tử trong đoạn. Một tiền tố rẻ hơn có thể dẫn đến đoạn cuối đắt hơn.

## 13. Thiết kế kiểm thử theo từng loại lỗi

### Dãy con tăng

| Dãy | Độ dài LIS | Điều cần phát hiện |
|---|---:|---|
| Rỗng | 0 | Xử lý không có phần tử |
| `[7]` | 1 | Khởi tạo một phần tử |
| `[5, 4, 3, 2]` | 1 | Không mặc định có thể nối |
| `[2, 2, 2]` | 1 | Phân biệt tăng nghiêm ngặt và không giảm |
| `[1, 2, 3, 0]` | 3 | Không lấy riêng trạng thái kết thúc ở cuối |
| `[3, 1, 2, 2, 5, 4]` | 3 | Bỏ qua phần tử và xử lý trùng |

Với `n` nhỏ, vét cạn mọi tập chỉ số, giữ thứ tự rồi kiểm tra tăng để đối chiếu. Có thể so sánh thêm bản `O(n²)` và bản `O(n log n)` trên cùng đầu vào.

### Đường đi lưới

- Một ô có chi phí `7`: đáp án là `7`, vì có tính ô đầu.
- Một ô bị cấm: không có đường đi.
- Chỉ có một hàng hoặc một cột: ô cấm ở giữa phải chặn toàn bộ đường phía sau.
- Lưới toàn chi phí `0`: đường đến được có chi phí `0`, không được nhầm với không đến được.
- Lưới `2 × 2` có hai ô trung gian bị cấm: ô đích hợp lệ nhưng không đến được.
- Chi phí lớn và đường dài: kiểm tra kiểu dữ liệu tổng.

Với lưới nhỏ, liệt kê các chuỗi bước phải và xuống hợp lệ để lấy đáp án tham chiếu. So sánh bản DP hai chiều với bản một hàng nhằm phát hiện lỗi nén.

### Chia tiền tố

- `n = 0`: đáp án `0`.
- `K = 1`: chỉ được chia từng phần tử, đáp án `nF`.
- `F = 0`: chia từng phần tử cho tổng `0`, vì mọi chi phí đều không âm.
- Mọi phần tử bằng nhau và `F > 0`: nên dùng ít đoạn nhất, với số đoạn bằng `ceil(n / K)`.
- `K > n`: vẫn không xét đoạn dài hơn tiền tố hiện tại.
- Ví dụ `[4, 1, 3, 8, 9]`, `K = 3`, `F = 5`: đáp án `14`.

Với `n` nhỏ, có thể thử mọi cách đặt hoặc không đặt dấu ngăn giữa hai phần tử kề nhau, loại cách có đoạn quá dài, rồi tính tổng chi phí trực tiếp.

Các hướng đối chiếu trên là quy trình thực hành cho người học. Các đoạn mã trong tài liệu không kèm tuyên bố đã chạy trên một hệ thống chấm cụ thể.

## 14. Khoanh vùng lỗi khi nộp bài

| Kết quả | Những điểm nên kiểm tra trước |
|---|---|
| Wrong Answer ở dữ liệu trùng | LIS có dùng đúng dấu tăng nghiêm ngặt không? |
| Wrong Answer khi đáp án kết thúc sớm | Có lấy nhầm trạng thái kết thúc tại phần tử cuối thay cho tốt nhất toàn dãy không? |
| Wrong Answer ở ô cấm | Có xóa giá trị cũ của cột khi nén lưới không? |
| Wrong Answer ở biên đầu vào | Tiền tố rỗng, hàng đầu, cột đầu và phần tử đơn có được khởi tạo đúng không? |
| Wrong Answer ở số âm | Đề có cho phép chọn rỗng hay bắt buộc chọn ít nhất một phần tử? |
| Time Limit Exceeded | Có vòng lặp ẩn để tính lại chi phí đoạn hoặc sao chép phương án không? |
| Memory Limit Exceeded | Có lưu bảng đầy đủ khi chỉ cần vài lớp, hoặc lưu nhiều vector phương án không? |
| Runtime Error | Chỉ số `i - 1`, `left - 1`, vị trí ngoài lưới và kích thước cấp phát có hợp lệ không? |

Nếu chỉ sai sau khi tối ưu, giữ lại bản đơn giản đúng trên dữ liệu nhỏ để đối chiếu. Khi có khác biệt, xem trạng thái đầu tiên khác nhau thay vì chỉ nhìn đáp án cuối. Nó thường giúp xác định nguồn chuyển sai hoặc dữ liệu đã bị ghi đè.

## 15. Bài tập tự luyện

### Bài 1: bắt buộc kết thúc và toàn tiền tố

Với dãy `[2, 4, 1, 3, 0]`:

- Tính mảng độ dài dãy con tăng kết thúc tại từng vị trí.
- Tính độ dài LIS trong từng tiền tố.
- Giải thích vì sao hai mảng không giống nhau ở mọi vị trí.

### Bài 2: đổi phép tổng hợp trên lưới

Lưới `2 × 3` không có ô cấm, chỉ đi phải hoặc xuống.

- Có bao nhiêu đường đi từ góc trên trái đến góc dưới phải?
- Nếu mỗi ô có chi phí `1`, chi phí nhỏ nhất là bao nhiêu?
- Hai bài có cùng các nguồn chuyển, nhưng khởi tạo và phép tổng hợp khác nhau thế nào?

### Bài 3: chia đoạn có chi phí cố định

Cho `a = [2, 2, 2, 2, 2]`, `K = 2`, `F = 3`.

- Tính chi phí nhỏ nhất.
- Viết ít nhất một cách chia đạt kết quả đó.
- Nếu `K` tăng thành `5`, đáp án thay đổi thế nào?

### Bài 4: tìm bước tối ưu sai

Một lời giải cho bài chia đoạn, khi tính `dp[i]`, chỉ chọn tiền tố trước có `dp[j]` nhỏ nhất trong các `j` hợp lệ, rồi ghép đoạn `j + 1..i`.

Giải thích vì sao cách chọn này chưa xét đủ tổng chi phí. Tự tạo hai ứng viên mà tiền tố rẻ hơn lại có đoạn cuối đắt hơn đủ để làm tổng kém hơn.

### Gợi ý tự đối chiếu

**Bài 1.** Mảng kết thúc tại từng vị trí là `[1, 2, 1, 2, 1]`. Mảng tốt nhất trong từng tiền tố là `[1, 2, 2, 2, 2]`. Một lời giải tốt nhất trong tiền tố có thể bỏ qua phần tử cuối tiền tố.

**Bài 2.** Có `3` đường đi; mỗi đường đi qua `4` ô nên chi phí nhỏ nhất là `4`. Đếm dùng cộng số cách và giá trị đầu bằng `1`; tối thiểu hóa dùng lấy nhỏ nhất rồi cộng chi phí ô hiện tại, với ô đầu có chi phí `1`.

**Bài 3.** Mỗi đoạn có độ chênh lệch bằng `0`, nên cần ít đoạn nhất. Với `K = 2`, cần `3` đoạn, tổng chi phí `9`, chẳng hạn `[2, 2]`, `[2, 2]`, `[2]`. Với `K = 5`, một đoạn cho chi phí `3`.

**Bài 4.** Dùng `a = [0, 100]`, `K = 2`, `F = 1`. Khi tính `dp[2]`, tiền tố rỗng có `dp[0] = 0` nhỏ hơn `dp[1] = 1`, nhưng ghép cả đoạn `[0, 100]` tốn `101`. Chọn tiền tố một phần tử rồi ghép `[100]` chỉ tốn `1 + 1 = 2`.

Khi giải các bài dãy con, đường đi và tiền tố, hãy viết rõ phần cuối của lời giải và trạng thái trước khi bỏ phần cuối ấy. Từ đó có thể xác định nguồn chuyển, phép tổng hợp, thứ tự tính và những dữ liệu cần giữ mà không phải đoán công thức từ hình dạng của đầu vào.