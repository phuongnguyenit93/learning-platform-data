# Phân biệt memoization và tabulation

Memoization và tabulation là hai cách tổ chức việc tính các trạng thái quy hoạch động. Chúng có thể dùng **cùng định nghĩa trạng thái, cùng công thức chuyển và cùng điều kiện cơ sở**, nhưng quyết định thời điểm tính một trạng thái theo hai cách khác nhau.

- **Memoization:** khi cần một trạng thái, tính nó từ các trạng thái phụ thuộc và lưu kết quả để dùng lại.
- **Tabulation:** chủ động tính các trạng thái theo một thứ tự mà mọi phụ thuộc cần thiết đã có trước.

Chọn cách nào không thay thế việc thiết kế quy hoạch động. Nếu trạng thái thiếu thông tin hoặc công thức chuyển sai, thêm một bảng nhớ hay đổi đệ quy thành vòng lặp vẫn không tạo ra lời giải đúng.

Bài học dùng một bài chi phí di chuyển có ô bị chặn và chi phí âm để làm rõ sự khác nhau, cách quản lý trạng thái chưa tính, giới hạn ngăn xếp và khả năng giảm bộ nhớ.

## 1. Cùng một đồ thị phụ thuộc, hai cách duyệt

Có thể xem mỗi trạng thái là một đỉnh. Nếu muốn tính `F(i)` phải biết `F(j)`, ta nói `F(i)` phụ thuộc vào `F(j)`.

Trong một bài quy hoạch động không có chu trình phụ thuộc:

- Memoization bắt đầu từ trạng thái được hỏi, đi theo các phụ thuộc khi cần, rồi ghi nhớ kết quả.
- Tabulation chọn một thứ tự phù hợp với quan hệ phụ thuộc và tính theo thứ tự đó.

Ví dụ:

\[
F(i)=\min(F(i-1),F(i-2))+c_i.
\]

Muốn tính `F(5)`, cần `F(4)` và `F(3)`. Memoization có thể gọi các hàm tương ứng; tabulation có thể tính lần lượt `F(0),F(1),...,F(5)`.

Đừng đồng nhất “top-down” với chỉ số giảm và “bottom-up” với chỉ số tăng. Nếu định nghĩa trạng thái là chi phí từ vị trí `i` tới đích và nó phụ thuộc các vị trí lớn hơn, thứ tự vòng lặp phù hợp có thể là giảm dần. Điều quyết định là **phụ thuộc đã được giải quyết hay chưa**, không phải dấu tăng giảm của biến chỉ số.

## 2. Bài toán mẫu: chi phí tới đích với bước dài 1 hoặc 2

Có các vị trí `0,1,...,n`. Bạn bắt đầu ở vị trí `0`, cần tới đúng vị trí `n`.

Mỗi bước được đi từ `i` tới `i+1` hoặc `i+2`, miễn không vượt quá `n`. Vị trí `i≥1` có:

- Chi phí `c_i` phải trả khi đáp xuống.
- Cờ `blocked_i` bằng `1` nếu không được đáp xuống đó, bằng `0` nếu được phép.

Có thể nhảy qua một vị trí bị chặn, nhưng không được đứng tại nó. Vị trí `0` luôn hợp lệ và không có chi phí.

Hãy tìm tổng chi phí nhỏ nhất. Nếu không thể tới đích, in `IMPOSSIBLE`.

### Giới hạn

- `0 ≤ n ≤ 200000`.
- `-10^9 ≤ c_i ≤ 10^9`.
- Mỗi cờ chặn bằng `0` hoặc `1`.
- Nếu `n=0`, bạn đã ở đích, đáp án bằng `0`.

Chi phí có thể âm nhưng mỗi bước luôn tăng vị trí. Không thể quay lại để tạo chu trình và giảm chi phí vô hạn.

### Đầu vào và đầu ra

Dòng đầu chứa `n`. Mỗi dòng trong `n` dòng tiếp theo chứa `c_i blocked_i`.

In chi phí nhỏ nhất hoặc `IMPOSSIBLE`.

```text
Input
5
3 0
2 0
4 1
1 0
-2 0

Output
1
```

Một đường đi tối ưu là:

\[
0\to2\to4\to5,
\]

có chi phí `2+1-2=1`. Vị trí `3` bị chặn nhưng không cản bước nhảy từ `2` tới `4`.

## 3. Thiết kế trạng thái trước khi chọn cách cài

Đặt:

\[
F(i)=\text{chi phí nhỏ nhất để đi từ 0 tới đúng vị trí }i.
\]

Nếu không có đường tới `i`, dùng ký hiệu `∞`.

### Cơ sở

\[
F(0)=0.
\]

### Vị trí bị chặn

\[
F(i)=\infty\quad\text{nếu }blocked_i=1.
\]

### Vị trí được phép đáp xuống

Một đường tới `i` phải có bước cuối từ `i-1` hoặc, nếu `i≥2`, từ `i-2`.

Lấy chi phí nhỏ hơn trong các vị trí trước hợp lệ. Nếu ít nhất một vị trí đó tới được:

\[
F(i)=c_i+\min\{F(i-1),F(i-2)\},
\]

với `F(i-2)` chỉ được xét khi `i≥2`. Nếu cả hai không tới được, `F(i)=∞`.

Công thức đúng vì nó xét mọi khả năng của bước cuối. Khi đã cố định bước cuối, phần đường đi trước đó phải có chi phí nhỏ nhất tới vị trí xuất phát của bước ấy; nếu không, thay bằng đường rẻ hơn sẽ cải thiện toàn bộ đường đi.

Trạng thái chỉ cần chỉ số `i` vì mảng chi phí và cờ chặn cố định. Nếu còn ngân sách, số lần dùng một loại bước hoặc một quyền đặc biệt, có thể cần thêm chiều trạng thái.

## 4. Vì sao đệ quy trực tiếp lặp lại công việc?

Nếu viết `solve(i)` gọi `solve(i-1)` và `solve(i-2)` mà không lưu kết quả, cùng một trạng thái xuất hiện ở nhiều nhánh.

Ví dụ `solve(4)` cần `solve(3)` và `solve(2)`. Bên trong `solve(3)` lại cần `solve(2)`, nên trạng thái `2` bị tính lại.

Với dữ liệu không chặn và cách gọi cả hai nhánh, cây lời gọi phát triển theo kiểu Fibonacci. Một cận trên đơn giản là `O(2^n)`, thay vì tuyến tính theo số trạng thái.

Vấn đề không phải bản thân cú pháp đệ quy. Vấn đề là một bài toán con có thể được giải nhiều lần. Memoization giữ kết quả để các lần gọi sau chỉ tra lại.

## 5. Memoization: tính khi có yêu cầu

Dùng hai mảng riêng:

- `memo[i]`: kết quả đã tính cho `F(i)`.
- `computed[i]`: kết quả đó đã được tính xong hay chưa.

Không dùng một giá trị chi phí hợp lệ để đồng thời biểu diễn “chưa tính”.

Đoạn C++17 sau minh họa phần giải đệ quy. Nó giả định `cost`, `blocked`, `memo` và `computed` đã có kích thước `n+1`; `cost[0]=0`, `blocked[0]=0`, và mọi phần tử `computed` ban đầu bằng `0`.

```cpp
#include <vector>
using namespace std;

const long long INF = 4000000000000000000LL;

vector<long long> cost, memo;
vector<unsigned char> blocked, computed;

long long solve(int i) {
    if (computed[i]) {
        return memo[i];
    }

    long long result;
    if (blocked[i]) {
        result = INF;
    } else if (i == 0) {
        result = 0;
    } else {
        long long best = solve(i - 1);
        if (i >= 2) {
            long long other = solve(i - 2);
            if (other < best) {
                best = other;
            }
        }

        if (best == INF) {
            result = INF;
        } else {
            result = best + cost[i];
        }
    }

    memo[i] = result;
    computed[i] = 1;
    return result;
}
```

Để hỏi đáp án, gọi `solve(n)`. Khi kết quả bằng `INF`, không có đường đi; trường hợp khác, kết quả là chi phí hợp lệ, kể cả `0` hoặc số âm.

### Bảng nhớ được đánh dấu sau khi tính xong

`computed[i]=1` có nghĩa kết quả hoàn chỉnh đã có trong `memo[i]`. Mã đặt cờ sau khi giải các phụ thuộc.

Trong bài này, các chỉ số phụ thuộc luôn nhỏ hơn `i`, nên không có chu trình. Không cần một cờ “đang tính” để phát hiện chu trình.

Với đồ thị phụ thuộc có chu trình, bảng nhớ thông thường không tự giải quyết được vấn đề. Đánh dấu hoàn thành quá sớm có thể trả một giá trị chưa được tính; không đánh dấu có thể dẫn tới đệ quy lặp. Cần kiểm tra lại mô hình và thuật toán của bài có chu trình.

### Chiều sâu đệ quy cần xét riêng

Chuỗi gọi `solve(n) -> solve(n-1) -> ... -> solve(0)` có thể dài `Θ(n)`. Với giới hạn `n=200000`, bản đệ quy minh họa không tự bảo đảm phù hợp giới hạn ngăn xếp của môi trường chấm.

Dù số trạng thái và số phép tính là tuyến tính, chương trình vẫn có thể lỗi ngăn xếp. Bản tabulation đầy đủ ở phần sau dùng vòng lặp và tránh chuỗi lời gọi này. Nếu cần giữ cách tính theo yêu cầu trên trạng thái sâu, có thể mô phỏng lời gọi bằng ngăn xếp tường minh, nhưng phải quản lý giai đoạn trước và sau khi tính các phụ thuộc.

## 6. Ba trạng thái không được gộp nhầm

Đối với một chỉ số, có ba tình huống:

| Tình huống | computed | Giá trị có ý nghĩa |
|---|---:|---|
| Chưa tính | 0 | Không được đọc `memo` như đáp án |
| Đã tính, không tới được | 1 | `memo=INF` |
| Đã tính, tới được | 1 | Một chi phí hữu hạn, có thể âm hoặc bằng 0 |

### Vì sao không dùng -1 làm chưa tính?

Đề cho chi phí âm. Đáp án `-1` có thể hoàn toàn hợp lệ.

Chẳng hạn `c_1=-1`, các chi phí sau bằng `0`, mọi vị trí mở. Khi đó `F(i)=-1` với mọi `i≥1`.

Nếu bảng dùng `-1` để nhận biết chưa tính, những trạng thái đã tính ra `-1` vẫn bị xem là chưa tính ở lần gọi sau. Các bài toán con có thể tiếp tục bị tính lại rất nhiều lần, làm mất lợi ích của memoization.

### Vì sao không dùng 0 làm chưa tính?

`F(0)=0`, và nhiều đường đi khác cũng có chi phí `0`. Bài đếm cách còn có thể có một trạng thái đã tính ra đúng `0` cách.

### Vì sao INF cũng không nên kiêm vai trò chưa tính?

Một trạng thái không tới được vẫn là một kết quả đã tính xong. Nếu dùng `memo[i]==INF` để luôn tính lại, các nhánh bất khả thi có thể bị giải lặp.

Tách cờ trạng thái khỏi giá trị kết quả giúp hợp đồng rõ ràng và không phụ thuộc vào việc một giá trị đặc biệt có thể xuất hiện hay không.

## 7. Memoization có thể chỉ chạm một phần không gian trạng thái

Hàm bắt đầu từ trạng thái được hỏi và chỉ đi theo các phụ thuộc thật sự cần xử lý trong mã.

Ví dụ đích là `6`, vị trí `3` và `4` đều bị chặn. Khi hỏi `solve(6)`:

- Cần `solve(5)` và `solve(4)`.
- `solve(5)` cần `solve(4)` và `solve(3)`.
- Hai vị trí `3,4` bị chặn nên trả `INF` ngay, không gọi tiếp các vị trí trước chúng.

Trong lần hỏi này, các trạng thái `0,1,2` không cần được hàm đệ quy tính.

Đây là một lợi thế khi không gian trạng thái lớn nhưng phần liên quan tới truy vấn nhỏ. Tuy nhiên, cần phân biệt thời gian giải trạng thái với thời gian tạo cấu trúc:

- Nếu đã cấp và khởi tạo mảng kích thước `n+1`, riêng việc đó vẫn tốn `O(n)` thời gian và bộ nhớ.
- Nếu dùng bảng thưa theo trạng thái thật sự ghé thăm, có thể lưu ít hơn, nhưng phải tính chi phí tra cứu và cách biểu diễn khóa.
- Trong ví dụ không chặn, hỏi `solve(n)` thường dẫn tới việc tính mọi trạng thái từ `0` đến `n`; memoization không tự giảm số trạng thái trong trường hợp đó.

Không nên nói “memoization luôn nhanh hơn vì chỉ tính điều cần thiết” mà bỏ qua cấu trúc bài và cách khởi tạo.

## 8. Tabulation: tính theo thứ tự phụ thuộc

Với định nghĩa `F(i)` đang dùng, mọi phụ thuộc của `i` đều có chỉ số nhỏ hơn. Vì vậy có thể tính từ `0` tới `n`:

```text
đặt dp[0] = 0
đặt các dp khác bằng INF
với i từ 1 tới n:
    nếu i bị chặn:
        giữ dp[i] = INF
    ngược lại:
        lấy best từ dp[i-1] và dp[i-2] nếu tồn tại
        nếu best hữu hạn:
            dp[i] = best + cost[i]
```

Ở đầu vòng lặp tại `i`, các trạng thái cần dùng đã tính xong. Không cần cờ `computed`, vì thứ tự vòng lặp xác định trạng thái nào đã hoàn thành.

Các giá trị `INF` trong phần đã duyệt có nghĩa không tới được. Phần chưa duyệt cũng có thể khởi tạo bằng `INF`, nhưng mã không đọc nó như một phụ thuộc trước khi tới lượt. Chính thứ tự tính đảm bảo việc dùng chung giá trị khởi tạo không gây nhập nhằng như trong tra cứu memoization.

### Chứng minh bằng bất biến vòng lặp

Trước khi xử lý `i`, giả sử `dp[0..i-1]` đều đúng.

- Nếu `i` bị chặn, không có đường hợp lệ đáp xuống, nên giữ `INF` là đúng.
- Nếu mở, mọi đường tới `i` phải đi từ một trong hai vị trí trước. Các chi phí trước đã đúng, nên lấy nhỏ nhất rồi cộng chi phí đáp xuống cho đúng `F(i)`.
- Nếu cả hai trước đều không tới được, không có đường tới `i`.

Sau bước đó, `dp[0..i]` đúng. Cơ sở `dp[0]=0` đúng, nên cuối cùng `dp[n]` là đáp án.

## 9. Cài đặt tabulation C++17 cho giới hạn lớn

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

    vector<long long> cost(n + 1, 0);
    vector<unsigned char> blocked(n + 1, 0);

    for (int i = 1; i <= n; ++i) {
        int flag;
        cin >> cost[i] >> flag;
        blocked[i] = static_cast<unsigned char>(flag);
    }

    const long long INF = 4000000000000000000LL;
    vector<long long> dp(n + 1, INF);
    dp[0] = 0;

    for (int i = 1; i <= n; ++i) {
        if (blocked[i]) {
            continue;
        }

        long long best = dp[i - 1];
        if (i >= 2) {
            best = min(best, dp[i - 2]);
        }

        if (best != INF) {
            dp[i] = best + cost[i];
        }
    }

    if (dp[n] == INF) {
        cout << "IMPOSSIBLE\n";
    } else {
        cout << dp[n] << '\n';
    }
    return 0;
}
```

Thời gian là `O(n)`, bộ nhớ là `O(n)`. Các vòng lặp không tạo độ sâu lời gọi phụ thuộc `n`.

Nếu `n=0`, vòng đọc và vòng chuyển đều không chạy; `dp[0]=0` được in đúng theo đề.

### Vì sao chọn INF và tránh cộng từ INF?

Một đường đi đáp xuống nhiều nhất `n` vị trí, nên tổng chi phí hợp lệ có trị tuyệt đối không vượt:

\[
n\cdot10^9\le2\cdot10^{14}.
\]

`INF=4·10^18` lớn hơn mọi chi phí hợp lệ và nằm trong miền `long long`.

Vẫn phải kiểm tra `best!=INF` trước khi cộng. Nếu cộng một chi phí âm vào `INF`, kết quả có thể thành `INF-1`, rồi bị nhận nhầm là một chi phí hữu hạn dù không có đường đi.

Nếu chọn một sentinel sát giới hạn kiểu, phép cộng còn có thể gây tràn. Sentinel lớn không thay thế điều kiện hợp lệ của chuyển trạng thái.

Đề dùng chữ `IMPOSSIBLE` cho không tới được, nên không nhầm một đáp án thật bằng `-1` với trạng thái bất khả thi.

## 10. Cùng ví dụ, khác lịch tính

Với dữ liệu mẫu, bảng trạng thái là:

| i | Chi phí | Bị chặn? | Nguồn có thể dùng | F(i) |
|---:|---:|---|---|---:|
| 0 | 0 | Không | Cơ sở | 0 |
| 1 | 3 | Không | `F(0)` | 3 |
| 2 | 2 | Không | `F(1),F(0)` | 2 |
| 3 | 4 | Có | Không được đáp xuống | `∞` |
| 4 | 1 | Không | `F(3),F(2)` | 3 |
| 5 | -2 | Không | `F(4),F(3)` | 1 |

Tabulation chủ động hoàn thành bảng từ trên xuống theo thứ tự chỉ số.

Memoization bắt đầu từ `F(5)`, yêu cầu `F(4)` và `F(3)`, rồi tiếp tục yêu cầu các phụ thuộc chưa tính. Khi các kết quả trả về, nó lưu lại đúng những giá trị trong cùng công thức.

Trong trường hợp không chặn, một thứ tự gọi thường thấy là đi sâu `F(4),F(3),F(2),F(1),F(0)`, nhưng thứ tự các trạng thái hoàn thành lại từ cơ sở đi lên. Các lời gọi sau tới trạng thái đã hoàn thành chỉ tra bảng.

Vì vậy, memoization không “bỏ qua tính cơ sở”. Nó tìm tới cơ sở theo yêu cầu rồi dùng kết quả để giải các trạng thái phía trên.

## 11. So sánh hai cách một cách chính xác

| Tiêu chí | Memoization | Tabulation |
|---|---|---|
| Cách khởi động | Từ trạng thái cần trả lời | Từ các trạng thái cơ sở hoặc thứ tự đã định |
| Khi nào tính trạng thái | Khi lời gọi yêu cầu và chưa có kết quả | Khi vòng lặp hoặc thứ tự duyệt tới nó |
| Cách tránh tính lại | Bảng nhớ và dấu đã tính | Mỗi trạng thái có lượt tính được tổ chức sẵn |
| Phần trạng thái được duyệt | Phần phụ thuộc được mã thực sự ghé tới | Phần được chọn trong lịch tính |
| Quản lý thứ tự phụ thuộc | Thể hiện qua lời gọi hàm | Phải tổ chức tường minh |
| Ngăn xếp đệ quy | Có trong bản đệ quy thông thường | Không cần nếu viết bằng vòng lặp |
| Hằng số thời gian | Có chi phí lời gọi và kiểm tra cache | Thường có vòng lặp và truy cập bảng đều hơn |
| Khả năng truy vết | Có thể lưu lựa chọn khi tính trạng thái | Có thể lưu lựa chọn khi điền bảng |
| Giảm bộ nhớ | Có thể, tùy cấu trúc và nhu cầu giữ cache | Thuận lợi khi chỉ cần một vài lớp trước |

Không có kết luận rằng một cách luôn tốt hơn cách kia. Cần xét số trạng thái thực sự cần, thứ tự phụ thuộc, độ sâu, chi phí cấu trúc nhớ và yêu cầu truy vết.

Tabulation cũng không bắt buộc phải điền mọi ô của một hình chữ nhật lớn nếu ta đã thiết kế được một lịch chỉ xử lý các trạng thái phù hợp. Memoization cũng không bắt buộc phải dùng mảng dày; có thể dùng cấu trúc theo khóa trạng thái.

## 12. Phân tích thời gian bằng trạng thái và chuyển

Một quy tắc hữu ích là:

\[
\text{thời gian}\approx
\text{số trạng thái được xử lý}\times
\text{chi phí xét chuyển của một trạng thái},
\]

khi các trạng thái có số chuyển cùng bậc. Tổng quát hơn, cộng chi phí xử lý mọi trạng thái và mọi chuyển đã duyệt.

Trong bài mẫu:

- Có nhiều nhất `n+1` trạng thái.
- Mỗi trạng thái xét nhiều nhất hai phụ thuộc.
- Mỗi phép so sánh và cộng chi phí hữu hạn là hằng số.

Cả hai cách có thời gian xấu nhất `O(n)` cho phần giải quy hoạch động nếu memoization đánh dấu đúng mọi kết quả đã tính.

Với memoization, gọi `R` là số trạng thái được tính, `E_R` là số quan hệ phụ thuộc được duyệt. Phần đi theo yêu cầu có chi phí `O(R+E_R)` khi tra cache hằng số. Nhưng nếu dùng mảng dày, thời gian khởi tạo vẫn là `O(n)`.

Bộ nhớ cũng cần tách:

- Memoization bản mảng: `O(n)` cho kết quả và cờ, cộng ngăn xếp tối đa `O(n)` trong bài này.
- Tabulation bản bảng: `O(n)` cho `dp`, cùng các mảng đầu vào; ngăn xếp lời giải không tăng theo `n`.

Hai chương trình cùng có cận tổng bộ nhớ `O(n)`, nhưng một chương trình có thể vượt giới hạn ngăn xếp trước khi hết tổng bộ nhớ cho phép. Cận tiệm cận không thay thế việc hiểu nơi dữ liệu được cấp.

## 13. Giảm bộ nhớ tabulation bằng hai trạng thái trước

Vì `F(i)` chỉ phụ thuộc `F(i-1)` và `F(i-2)`, nếu chỉ cần đáp án cuối, có thể giữ hai giá trị:

```cpp
long long previousTwo = INF; // vi tri -1 khong hop le
long long previousOne = 0;   // F(0)

for (int i = 1; i <= n; ++i) {
    long long current = INF;

    if (!blocked[i]) {
        long long best = min(previousOne, previousTwo);
        if (best != INF) {
            current = best + cost[i];
        }
    }

    previousTwo = previousOne;
    previousOne = current;
}

// previousOne la F(n), ke ca n = 0.
```

Sau mỗi vòng, hai biến phải đại diện đúng hai chỉ số liên tiếp. Ngay cả khi vị trí bị chặn, vẫn phải dịch trạng thái và đưa `INF` vào vị trí mới.

### Một lỗi khi dùng continue

Nếu vị trí bị chặn mà `continue` trước hai phép dịch, các biến vẫn giữ chỉ số cũ. Một lần sau có thể vô tình cho phép nhảy qua hơn hai vị trí.

Xét ba vị trí:

```text
Chi phi:  1  0  5
Bi chan:  0  1  0
```

Đường đúng phải đi `0->1->3`, chi phí `6`. Bỏ qua việc dịch ở vị trí `2` có thể làm thuật toán dùng lại `F(0)=0` như một tiền nhiệm của vị trí `3`, rồi trả sai `5`.

### Bộ nhớ giảm tới đâu?

Bộ nhớ của riêng lớp DP giảm từ `O(n)` xuống `O(1)`. Nếu vẫn lưu toàn bộ `cost` và `blocked`, tổng chương trình vẫn dùng `O(n)`.

Muốn cả chương trình chỉ dùng bộ nhớ hằng số cho bài mẫu, có thể đọc từng cặp chi phí–cờ và cập nhật ngay vì công thức chỉ cần dữ liệu hiện tại cùng hai trạng thái trước.

Nếu cần in một đường đi tối ưu, hai giá trị cuối không tự giữ đủ lịch sử. Có thể lưu lựa chọn tiền nhiệm hoặc có cách khôi phục khác; chi phí bộ nhớ phải được tính theo yêu cầu đó. Memoization cũng có thể lưu lựa chọn khi tính trạng thái, nên truy vết không phải đặc quyền của một cách.

## 14. Chọn memoization khi nào, tabulation khi nào?

### Memoization là một lựa chọn đáng cân nhắc khi

- Công thức đệ quy theo trạng thái rõ ràng.
- Chỉ một phần nhỏ của không gian trạng thái liên quan tới truy vấn.
- Việc liệt kê trước một thứ tự tính đầy đủ khó hơn đi theo phụ thuộc.
- Chiều sâu lời gọi nằm trong giới hạn phù hợp, hoặc đã có cách dùng ngăn xếp tường minh.
- Khóa trạng thái có thể lưu và tra cứu với chi phí chấp nhận được.

### Tabulation là một lựa chọn đáng cân nhắc khi

- Có thứ tự tính đơn giản từ công thức.
- Phần lớn trạng thái sẽ được dùng.
- Độ sâu đệ quy có thể lớn.
- Muốn duyệt đều trên mảng hoặc giảm bộ nhớ theo lớp.
- Cần kiểm soát rõ trạng thái nào đã hoàn thành trước khi chuyển.

Trong bài mẫu, thứ tự tăng dần theo vị trí rất rõ và `n` có thể lớn. Tabulation là cách trực tiếp để đạt cận tuyến tính mà không phụ thuộc độ sâu ngăn xếp đệ quy.

Điều này không biến memoization thành sai về công thức. Nó phân biệt tính đúng đắn toán học với tính phù hợp của một cách cài đặt cho giới hạn cụ thể.

## 15. Những lỗi không thuộc riêng một cách cài

### Khóa cache thiếu thành phần trạng thái

Nếu lời giải thực sự phụ thuộc cả `i` và số quyền đặc biệt còn lại, không được chỉ nhớ theo `i`. Hai lời gọi có cùng chỉ số nhưng tài nguyên khác nhau là hai bài toán con khác nhau.

Tabulation cũng sai nếu thiếu cùng chiều đó trong bảng.

### Dùng cache cũ sau khi đầu vào thay đổi

Kết quả `F(i)` phụ thuộc mảng chi phí và cờ chặn. Sang test case khác phải khởi tạo trạng thái nhớ mới hoặc có cơ chế phân biệt phiên dữ liệu.

Nếu cập nhật một chi phí mà giữ nguyên mọi kết quả cũ, việc cùng gọi `solve(i)` không còn có nghĩa là cùng bài toán con.

### Đặt cơ sở trái với định nghĩa trạng thái

Trong bài này, `F(0)=0` vì bắt đầu ở vị trí `0` chưa phải trả tiền. Đặt mọi `dp[i]=0` rồi lấy `min` có thể tạo các đường miễn phí không tồn tại, nhất là khi có vị trí bị chặn.

### Cộng từ trạng thái bất khả thi

Chuyển `INF+cost` mà không kiểm tra có thể biến trạng thái không tới được thành một số nhìn có vẻ hữu hạn. Đây là lỗi logic của chuyển trạng thái, không chỉ là vấn đề tràn số.

### Cho rằng có bảng là đã có quy hoạch động hiệu quả

Nếu một trạng thái hợp lệ có giá trị trùng sentinel chưa tính và luôn bị giải lại, memoization vẫn có thể lặp công việc rất nhiều. Nếu mỗi ô tabulation còn quét toàn bộ các ô trước, tổng thời gian cũng có thể là bậc hai.

Phải đếm trạng thái và chuyển thật sự, không nhận diện độ phức tạp chỉ bằng hình thức có mảng `dp`.

### Cho rằng đệ quy có nhớ giải được mọi chu trình

Bài mẫu không có chu trình vì chỉ số giảm trong lời gọi. Nếu các trạng thái quay lại nhau, cần một cách xử lý phù hợp với bài toán đó; cache không tự xác định giá trị của một hệ phụ thuộc vòng.

## 16. Ca kiểm tra và cách đối chiếu

Mỗi hàng là một trường hợp độc lập. Mỗi vị trí ghi `(chi phí, cờ chặn)`; không liệt kê vị trí `0` vì nó luôn là cơ sở.

| Các vị trí 1..n | Đáp án | Điều cần kiểm tra |
|---|---|---|
| Không có vị trí, `n=0` | 0 | Cơ sở ngay tại đích |
| `(5,0)` | 5 | Một bước tới đích |
| `(-1,0)` | -1 | `-1` là đáp án hợp lệ |
| `(0,0), (0,0), (0,0)` | 0 | `0` không phải dấu chưa tính |
| `(5,1)` | `IMPOSSIBLE` | Đích bị chặn |
| `(100,1), (7,0)` | 7 | Nhảy qua một vị trí chặn |
| `(2,1), (3,1), (1,0)` | `IMPOSSIBLE` | Hai vị trí chặn liên tiếp |
| `(1,0), (0,1), (5,0)` | 6 | Dịch đúng trạng thái khi cuộn bộ nhớ |
| `(-2,0), (-3,0)` | -5 | Đi qua cả hai chi phí âm tốt hơn bỏ qua |
| `(3,0), (2,0), (4,1), (1,0), (-2,0)` | 1 | Ví dụ đầy đủ |

### Đối chiếu bằng liệt kê đường đi nhỏ

Với `n` nhỏ, chẳng hạn `n≤20`, có thể viết cách duyệt từ vị trí hiện tại:

1. Nếu đã ở `n`, dùng chi phí tích lũy để cập nhật đáp án.
2. Thử bước dài `1` và `2`.
3. Chỉ đi nếu điểm đáp không vượt `n` và không bị chặn.
4. Liệt kê mọi đường hợp lệ và lấy chi phí nhỏ nhất.

Cách này có thể tốn thời gian tăng theo hàm mũ nên chỉ là bộ đối chiếu nhỏ. Nó giúp kiểm tra cả memoization lẫn tabulation; việc hai cách DP cho cùng kết quả chưa loại trừ khả năng chúng cùng dùng một công thức sai.

Nên tạo nhiều chi phí `-1`, `0`, `1` để phát hiện sentinel sai, thêm các đích bị chặn và các cặp vị trí chặn liên tiếp. Khi so sánh trạng thái bất khả thi, so đúng ý nghĩa `IMPOSSIBLE`, không dựa vào một số chi phí tùy ý.

### Dữ liệu lớn kiểm tra phần nào?

- Một dãy dài không chặn cho thấy chuỗi phụ thuộc có thể sâu trong bản đệ quy.
- Nhiều trạng thái kết quả `-1` có thể làm lộ lỗi dùng `-1` làm chưa tính.
- Một đích bị chặn kiểm tra việc trả kết quả bất khả thi mà không thực hiện chuyển sai.
- Các chi phí gần giới hạn kiểm tra kiểu số của tổng.

Các dữ liệu và phương pháp trên là thiết kế thực hành. Bài không khẳng định đã chạy chương trình, đo thời gian hoặc nhận một verdict AC từ hệ thống chấm.

## 17. Câu hỏi tự kiểm tra

### Câu 1: Memoization và tabulation có dùng hai công thức chuyển khác nhau không?

**Gợi ý giải:** Không bắt buộc. Trong bài mẫu, cả hai tính cùng `F(i)`. Chúng khác cách quyết định khi nào giải một trạng thái và cách tổ chức phụ thuộc.

### Câu 2: Vì sao một trạng thái trả INF vẫn cần được đánh dấu đã tính?

**Gợi ý giải:** “Không tới được” là kết quả hợp lệ của bài toán con, không phải bằng chứng nó chưa được xử lý. Không ghi nhận điều đó có thể khiến các nhánh bất khả thi bị tính lại.

### Câu 3: Có thể dùng memo[i] != -1 để nhận biết đã tính trong bài này không?

**Gợi ý giải:** Không an toàn vì chi phí tối ưu có thể bằng `-1`. Dùng cờ riêng hoặc một cách biểu diễn trạng thái chưa tính chắc chắn không trùng kết quả.

### Câu 4: Cả hai đều O(n), tại sao bản đệ quy vẫn có thể RE ở n lớn?

**Gợi ý giải:** Thời gian tuyến tính không giới hạn độ sâu. Chuỗi gọi có thể dài `Θ(n)` và dùng quá nhiều khung ngăn xếp. Tabulation theo vòng lặp tránh chuỗi đó.

### Câu 5: Top-down có luôn đi theo chỉ số giảm không?

**Gợi ý giải:** Không. Hướng chỉ số phụ thuộc định nghĩa trạng thái. Top-down nghĩa là đi từ yêu cầu tới các phụ thuộc, không quy định chỉ số phải tăng hay giảm.

### Câu 6: Trong bản cuộn bộ nhớ, có được bỏ qua mọi cập nhật khi vị trí bị chặn không?

**Gợi ý giải:** Không. Vẫn phải dịch hai trạng thái theo vị trí và đặt giá trị hiện tại là `INF`. Nếu không, biến có thể đại diện các chỉ số cũ và cho phép một bước nhảy dài hơn giới hạn.

### Câu 7: Memoization chỉ ghé R trạng thái thì tổng bộ nhớ luôn O(R) không?

**Gợi ý giải:** Không. Nếu cấp mảng cho toàn miền `n+1`, bộ nhớ và chi phí khởi tạo vẫn tuyến tính theo `n`, ngoài ngăn xếp. Cần xét cấu trúc thật sự được dùng.

### Câu 8: Nếu memoization và tabulation cùng trả lời sai, nên kiểm tra gì trước khi đổi cấu trúc dữ liệu?

**Gợi ý giải:** Kiểm tra định nghĩa trạng thái, cơ sở, tập chuyển, cách biểu diễn không tới được và ý nghĩa đầu vào. Hai cách tổ chức cùng một công thức sai có thể cho cùng một đáp án sai.