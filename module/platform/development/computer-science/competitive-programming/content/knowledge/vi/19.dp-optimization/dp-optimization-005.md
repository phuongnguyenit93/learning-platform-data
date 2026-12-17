# Kiểm tra điều kiện và chỉ số trong Knuth optimization

Knuth optimization rút ngắn miền thử điểm chia của một số bài quy hoạch động trên đoạn từ thời gian `O(n^3)` xuống `O(n^2)`. Nó làm được điều đó nhờ một tính chất có thứ tự của chỉ số tối ưu, không phải vì mọi bài chia đoạn đều có ít điểm chia đáng xét.

Hai nguồn lỗi thường gặp là áp dụng khi chưa chứng minh điều kiện, hoặc dùng đúng ý tưởng nhưng sai hệ chỉ số. Một cận trên lấy từ `opt[i + 1][j]` có thể chạm j, trong khi công thức chỉ cho chia đến `j - 1`. Một đoạn một phần tử có chi phí 0 nhưng vẫn cần một giá trị opt quy ước để khởi động vòng tính đoạn dài 2.

Bài này dùng thống nhất đoạn đóng `[i, j]` và phép chia thành `[i, k]`, `[k + 1, j]`. Ví dụ chính là gộp các phần tử kề nhau có trọng số không âm. Các giá trị đối chiếu được suy ra từ công thức, không phải báo cáo đã chạy mã hoặc được hệ thống chấm chấp nhận.

## 1. Dạng công thức được xét

Với `0 <= i <= j < n`, đặt:

```text
dp[i][i] = 0

dp[i][j] = C(i, j)
           + min (dp[i][k] + dp[k + 1][j])
             trên i <= k < j, khi i < j.
```

C(i, j) là chi phí của đoạn hiện tại, **không phụ thuộc điểm chia k**. Những thông tin khác của bài toán phải được phản ánh đúng trong trạng thái và chi phí này.

Có `O(n^2)` đoạn. Nếu thử mọi điểm chia, một đoạn dài len có len - 1 ứng viên, nên toàn bộ số chuyển có bậc `n^3`.

### 1.1. Miền k là i đến j - 1

Điểm chia k là chỉ số cuối của đoạn trái:

```text
Đoạn trái: [i, k]
Đoạn phải: [k + 1, j]
```

Điều kiện `i <= k < j` bảo đảm hai đoạn đều không rỗng và ngắn hơn đoạn cha. Không được thử k bằng j: nó làm đoạn phải rỗng, còn đoạn trái vẫn là chính `[i, j]` đang tính.

Nếu chọn một quy ước khác như chia thành `[i, k - 1]` và `[k, j]`, miền k và các cận opt phải được suy lại. Không ghép công thức của một hệ chỉ số với mã lấy từ hệ khác.

### 1.2. Định nghĩa chỉ số tối ưu và phá hòa

Trong bài này, với i nhỏ hơn j:

```text
opt[i][j] = điểm chia k lớn nhất đạt giá trị nhỏ nhất
            của dp[i][k] + dp[k + 1][j].
```

C(i, j) giống nhau cho mọi k nên không ảnh hưởng vị trí argmin. Khi duyệt k tăng dần, cập nhật khi ứng viên **không lớn hơn** best, tức dùng `<=`, để chọn điểm chia tối ưu lớn nhất.

Với đoạn một phần tử, không có phép chia thật. Ta đặt quy ước:

```text
opt[i][i] = i.
```

Đó là giá trị biên dùng cho các công thức giới hạn, không phải khẳng định được chia đoạn một phần tử tại i.

## 2. Tính chất mà Knuth cần

Điều kiện về chỉ số tối ưu có dạng:

```text
opt[i][j - 1] <= opt[i][j] <= opt[i + 1][j].
```

Nó nói rằng khi mở rộng đầu phải hoặc dịch đầu trái, vị trí chia tối ưu có một thứ tự phù hợp. Nếu biết tính chất này cho đúng công thức và đúng quy tắc phá hòa, ta chỉ cần tìm trong:

```text
[opt[i][j - 1], opt[i + 1][j]]
```

rồi giao với miền chia hợp lệ `[i, j - 1]`.

Hai mệnh đề cần phân biệt:

- Chỉ số tối ưu thật của bài toán có tính chất trên.
- Một chương trình chỉ tìm trong khoảng trên luôn tạo ra các chỉ số trông có thứ tự.

Mệnh đề thứ hai không chứng minh mệnh đề thứ nhất. Nếu miền tìm bị thu hẹp sai, chương trình có thể tự tạo một bảng opt đẹp nhưng bỏ mất điểm chia tối ưu thật.

### 2.1. Knuth không chỉ là tính đơn điệu trên một hàng

Một số tối ưu DP khác dùng quan hệ đơn điệu của argmin khi một chỉ số tăng trong một hàng. Knuth ở đây dùng **hai cận từ hai đoạn ngắn hơn**:

```text
Bên trái: opt[i][j - 1]
Bên phải: opt[i + 1][j]
```

Không kết luận dùng được Knuth chỉ vì nhìn thấy một dạng “điểm chia có vẻ tăng”. Phải có đúng quan hệ hai phía cho đúng trạng thái trên đoạn đang xét.

## 3. Hai điều kiện đủ trên hàm chi phí

Với dạng công thức ở mục 1, một bộ điều kiện đủ quen thuộc là: với mọi bộ chỉ số

```text
a <= b <= c <= d,
```

hàm chi phí thỏa cả hai điều kiện sau.

### 3.1. Đơn điệu theo bao hàm đoạn

```text
C(b, c) <= C(a, d).
```

Đoạn `[b, c]` nằm trong `[a, d]`. Điều kiện yêu cầu chi phí của đoạn con không vượt chi phí của đoạn chứa nó.

Đây là tính đơn điệu theo **bao hàm đoạn**, khác tính đơn điệu của opt. Không thay điều kiện này bằng câu “C tăng khi chỉ số tăng” vì có hai đầu đoạn và ý nghĩa tăng cần được xác định rõ.

### 3.2. Bất đẳng thức tứ giác theo chiều min

```text
C(a, c) + C(b, d) <= C(a, d) + C(b, c).
```

Chiều `<=` gắn với dạng tối thiểu hóa đang xét. Không đổi sang `>=` theo trí nhớ của một bài max khác rồi tiếp tục dùng nguyên định lý.

Một số tài liệu mô tả tính chất này bằng ngôn ngữ Monge cho các ma trận chi phí thích hợp. Khi dùng, nên viết nguyên bất đẳng thức với bốn chỉ số để tránh nhầm hướng hoặc nhầm định nghĩa ma trận.

### 3.3. Hệ quả dùng trong thuật toán

Với các giả thiết trên, cơ sở và công thức tương ứng, bảng DP kế thừa một tính chất tứ giác phù hợp; từ đó có thể chứng minh quan hệ:

```text
opt[i][j - 1] <= opt[i][j] <= opt[i + 1][j]
```

khi opt được chọn nhất quán là điểm chia tối ưu lớn nhất.

Đây là một định lý đủ cho việc thu hẹp miền tìm, không phải một điều đúng cho mọi hàm C. Nếu không chứng minh được hai điều kiện trên, có thể bài vẫn có tính chất opt nhờ một chứng minh riêng, nhưng không được xem bộ điều kiện là đã được thỏa chỉ từ vài quan sát thực nghiệm.

Đồng thời, không cần nói hai điều kiện này là cần cho mọi bài có thể tối ưu: một bài đặc biệt có thể có tính chất opt vì lý do khác. Trách nhiệm vẫn là chứng minh miền tìm không bỏ điểm tối ưu.

## 4. Vì sao quy tắc phá hòa phải nhất quán?

Nếu có nhiều điểm chia cùng tốt nhất, việc chọn tùy ý cho từng đoạn có thể làm bảng argmin không còn thỏa quan hệ được dùng.

Ví dụ mọi C và mọi dp đều bằng 0. Với đoạn `[0, 2]`, cả k bằng 0 và 1 đều tối ưu; với đoạn `[0, 3]`, cả 0, 1, 2 đều tối ưu.

Nếu tùy chọn:

```text
opt[0][2] = 1
opt[0][3] = 0
```

thì cận trái yêu cầu `1 <= 0`, sai. Giá trị DP vẫn đúng, nhưng các đại diện argmin đã được chọn không phù hợp với tính chất ta muốn dùng.

Trong quy ước của bài:

```cpp
if (candidate <= best) {
    best = candidate;
    bestSplit = k;
}
```

Duyệt k tăng giữ điểm tối ưu lớn nhất. Không dùng `<` ở bản đối chiếu rồi so opt với bản tối ưu dùng `<=`, vì khi hòa chúng có thể khác đại diện dù cùng giá trị tốt nhất.

Một quy ước chọn điểm nhỏ nhất cũng cần một phát biểu và chứng minh phù hợp. Điều cần tránh là đổi quy tắc giữa các đoạn, giữa bản chậm và bản nhanh, hoặc giữa định lý đang viện dẫn và mã đang dùng.

## 5. Kiểm tra hai điều kiện trong bài gộp kề nhau

Có n khối theo thứ tự, trọng số `a[0], ..., a[n - 1]` không âm. Mỗi lần gộp hai khối kề nhau, trả chi phí bằng tổng trọng số của khối mới. Gộp cho đến khi còn một khối, tối thiểu hóa tổng chi phí.

Đặt dp[i][j] là chi phí nhỏ nhất để gộp các khối trong đoạn `[i, j]` thành một khối. Một khối đã là kết quả, nên `dp[i][i] = 0`.

Phép gộp cuối có một điểm chia k; trước đó hai đoạn `[i, k]`, `[k + 1, j]` được gộp độc lập. Phí gộp cuối là:

```text
C(i, j) = a[i] + ... + a[j].
```

Vì vậy công thức đúng dạng ở mục 1.

### 5.1. Kiểm tra bao hàm nhờ không âm

Nếu `[b, c]` nằm trong `[a, d]`, đoạn lớn chỉ thêm các phần tử không âm ở hai phía. Do đó:

```text
C(b, c) <= C(a, d).
```

Giả thiết không âm được dùng trực tiếp ở đây. Không được bỏ qua nó chỉ vì công thức tổng đoạn còn tính được với số âm.

### 5.2. Kiểm tra tứ giác bằng đẳng thức

Với tổng đoạn:

```text
C(a, c) + C(b, d) = C(a, d) + C(b, c).
```

Các phần tử của đoạn `[b, c]` được tính hai lần ở cả hai vế; các phần bên ngoài được tính một lần. Vì có đẳng thức, bất đẳng thức tứ giác theo chiều cần dùng được thỏa.

Đẳng thức này đúng ngay cả khi có số âm, nhưng tính bao hàm ở mục trước có thể sai. Kiểm tra được tứ giác **một mình** chưa đủ cho bộ giả thiết đang áp dụng.

### 5.3. Tính C trong thời gian hằng số

Dùng tổng tiền tố:

```text
prefix[0] = 0
prefix[t + 1] = prefix[t] + a[t]
C(i, j) = prefix[j + 1] - prefix[i].
```

Không dùng `prefix[j] - prefix[i]` cho đoạn đóng `[i, j]`; biểu thức ấy bỏ phần tử j. Nếu tính C bằng quét lại toàn đoạn cho mỗi trạng thái, một phần chi phí bậc ba có thể còn tồn tại dù đã giảm số điểm chia.
## 6. Tính theo độ dài và giao với miền chia hợp lệ

### 6.1. Thứ tự tính

Với đoạn dài len:

```text
j = i + len - 1
```

Mọi dp nguồn là các đoạn ngắn hơn len. Hai cận opt lấy từ `[i, j - 1]` và `[i + 1, j]`, cũng dài len - 1.

Vì vậy có thể khởi tạo đoạn dài 1 rồi tính len tăng từ 2 đến n. Khi đến một đoạn, mọi giá trị cần dùng đã hoàn tất.

Không duyệt i tăng rồi j tăng một cách tùy ý: các nguồn như `dp[k + 1][j]` có thể thuộc hàng chưa tính. Có những thứ tự khác vẫn đúng nếu chứng minh được phụ thuộc, nhưng duyệt theo độ dài thể hiện trực tiếp cấu trúc đoạn.

### 6.2. Cận tìm an toàn với đoạn đóng

Dùng:

```cpp
int left = max(i, opt[i][j - 1]);
int right = min(j - 1, opt[i + 1][j]);
```

Sau đó chỉ thử k trong `[left, right]`.

Với các đoạn nguồn không suy biến, các chỉ số opt đã thuộc miền tương ứng. Tuy nhiên, phép giao cận vẫn thể hiện rõ tính hợp lệ và đặc biệt cần cho đoạn dài 2.

### 6.3. Đoạn dài 2 là phép kiểm tra quan trọng

Đặt j bằng i + 1. Hai cận thô là:

```text
opt[i][j - 1] = opt[i][i] = i
opt[i + 1][j] = opt[i + 1][i + 1] = i + 1
```

Nhưng chỉ có một điểm chia thật là k bằng i. Sau khi chặn trên bằng `j - 1`, miền trở thành `[i, i]`.

Nếu thử đến i + 1, mã có thể đọc đoạn rỗng hoặc truy cập vượt mảng ở `dp[k + 1][j]`, đồng thời dùng lại dp[i][j] đang tính. Một lỗi lệch một đơn vị ở đây không phải chỉ làm thử thêm một phương án vô hại.

### 6.4. Khoảng rỗng là dấu hiệu cần điều tra

Trong bài đã chứng minh tính chất, với khởi tạo và quy tắc opt đúng, miền tìm không rỗng cho đoạn dài ít nhất 2.

Nếu left lớn hơn right, không tự đổi chỗ hai cận để tiếp tục. Cần kiểm tra:

- Bảng opt biên đã được khởi tạo chưa?
- Hai đoạn lấy cận có đúng hệ chỉ số không?
- Các đoạn ấy đã được tính chưa?
- Quy tắc phá hòa có nhất quán không?
- Bài toán có thật sự thỏa điều kiện áp dụng không?

Một nhánh âm thầm mở rộng lại toàn miền có thể che lỗi ở một số ca, nhưng không tạo một chứng minh cho phần còn lại. Khi tự gỡ lỗi, nên phát hiện khoảng bất thường rõ ràng và đối chiếu với bản chậm.

## 7. C++17: gộp kề nhau với trọng số không âm

### 7.1. Quy định đầu vào

Đầu vào gồm n, sau đó n trọng số:

```text
1 <= n <= 3000
0 <= a[i] <= 10^9
```

Đầu ra là tổng chi phí nhỏ nhất để gộp hết dãy bằng các lần gộp hai khối kề nhau. Bài minh họa giả định bộ nhớ cho phép lưu hai bảng đầy đủ như phân tích bên dưới, chẳng hạn giới hạn 256 MiB.

### 7.2. Chương trình

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<long long> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        long long weight;
        cin >> weight;
        prefix[i + 1] = prefix[i] + weight;
    }

    vector<vector<long long>> dp(n, vector<long long>(n, 0));
    vector<vector<int>> opt(n, vector<int>(n, 0));
    for (int i = 0; i < n; ++i) opt[i][i] = i;

    const long long INF = numeric_limits<long long>::max() / 4;

    for (int length = 2; length <= n; ++length) {
        for (int i = 0; i + length <= n; ++i) {
            int j = i + length - 1;
            int left = max(i, opt[i][j - 1]);
            int right = min(j - 1, opt[i + 1][j]);

            long long segmentCost = prefix[j + 1] - prefix[i];
            long long best = INF;
            int bestSplit = -1;

            for (int k = left; k <= right; ++k) {
                long long candidate = dp[i][k] + dp[k + 1][j]
                                    + segmentCost;
                if (candidate <= best) {
                    best = candidate;
                    bestSplit = k;
                }
            }

            dp[i][j] = best;
            opt[i][j] = bestSplit;
        }
    }

    cout << dp[0][n - 1] << '\n';
}
```

Theo miền dữ liệu không âm và chứng minh đã nêu, khoảng tìm luôn chứa điểm chia tối ưu nên bestSplit không giữ -1. Không dùng đoạn mã này cho một hàm chi phí tùy ý chỉ vì kích thước bảng và vòng lặp vẫn phù hợp.

Với n bằng 1, không có vòng length nào được thực hiện, dp[0][0] bằng 0. Một khối không cần gộp thêm, dù trọng số của nó có thể dương.

### 7.3. Miền số và giá trị INF

Gọi S là tổng mọi trọng số. Mỗi lần gộp có chi phí không vượt S vì trọng số không âm; có n - 1 lần gộp. Do đó tổng chi phí của bất kỳ thứ tự gộp nào không vượt:

```text
(n - 1) * S.
```

Theo giới hạn, S không vượt `3 * 10^12`, cận tổng nhỏ hơn `9 * 10^15`, nằm trong số nguyên 64 bit có dấu. Các tổng ứng viên trong chương trình cũng ở miền an toàn tương ứng.

INF được chọn lớn hơn mọi đáp án hữu hạn và không được dùng như một nguồn chưa đạt được để cộng. Trong bài gộp này, mọi đoạn đều có cách gộp nên các dp nguồn đã là giá trị hữu hạn trước lúc sử dụng.

Nếu một biến thể có các đoạn không thể gộp hoặc thêm các trạng thái vô cùng, cần thiết kế lại điều kiện chuyển và cận. Không cộng INF một cách máy móc rồi mong kết quả vẫn đại diện đúng bất khả thi.

### 7.4. Bộ nhớ

Trên môi trường `long long` 64 bit và int 32 bit, riêng dữ liệu hai bảng đầy đủ cần xấp xỉ:

```text
8*n^2 + 4*n^2 = 12*n^2 byte.
```

Với n bằng 3000, bằng 108 triệu byte, khoảng 103 MiB, chưa tính quản lý vector và mảng khác. Vì vậy thời gian bậc hai không có nghĩa n có thể tăng rất lớn mà bộ nhớ vẫn đủ.

Chỉ dùng nửa trên của bảng về mặt ý nghĩa không tự làm vector hai chiều cấp phát ít hơn. Muốn lưu dạng tam giác phải đổi cách đánh chỉ số và kiểm tra cẩn thận. Không giảm dp về int khi cận chi phí đã vượt kiểu ấy.

## 8. Theo dõi ví dụ từ công thức tới cận opt

Cho:

```text
a = [10, 20, 30, 40].
```

Đoạn dài 2 có một cách chia:

```text
dp[0][1] = 30, opt[0][1] = 0
dp[1][2] = 50, opt[1][2] = 1
dp[2][3] = 70, opt[2][3] = 2
```

Đoạn `[0, 2]` có C bằng 60:

```text
k = 0: 0 + 50 + 60 = 110
k = 1: 30 + 0 + 60 = 90
=> dp[0][2] = 90, opt[0][2] = 1.
```

Đoạn `[1, 3]` có C bằng 90:

```text
k = 1: 0 + 70 + 90 = 160
k = 2: 50 + 0 + 90 = 140
=> dp[1][3] = 140, opt[1][3] = 2.
```

Đoạn toàn bộ có C bằng 100. Knuth chỉ cần xét:

```text
k trong [opt[0][2], opt[1][3]] = [1, 2].
```

Các ứng viên:

```text
k = 1: 30 + 70 + 100 = 200
k = 2: 90 + 0 + 100 = 190
```

Đáp án 190. Nếu thử thêm k bằng 0 theo bản chậm, giá trị là `0 + 140 + 100 = 240`, không tốt hơn; định lý bảo đảm việc bỏ ứng viên ấy an toàn, không chỉ riêng ở ví dụ này.

Bảng dp:

```text
       j=0   1   2    3
i=0      0  30  90  190
i=1          0  50  140
i=2              0   70
i=3                   0
```

Một trình tự gộp đạt 190 là gộp 10 và 20, được 30; gộp khối 30 mới với khối 30 tiếp theo, được 60; gộp 60 với 40, được 100. Tổng phí `30 + 60 + 100 = 190`.

### 8.1. Truy vết cấu trúc gộp

Sau khi có opt, đoạn `[i, j]` với i nhỏ hơn j được chia tại `opt[i][j]`. Dựng hai cây con rồi ghép chúng là một cây gộp tối ưu. Nếu cần in các phép gộp theo thứ tự thực hiện, xử lý hai cây con trước rồi mới in phép gộp cha.

Các chỉ số `[i, j]` mô tả các khối gốc. Nếu định dạng đầu ra dùng vị trí của khối trong một danh sách đang co lại sau mỗi lần gộp, cần chuyển cách biểu diễn cho đúng; không in nguyên chỉ số gốc như thể vị trí hiện tại không đổi.

Cây tối ưu có thể lệch sâu `O(n)`. Nếu dựng bằng đệ quy trong môi trường có ngăn xếp hạn chế, cần xét độ sâu hoặc dùng một ngăn xếp tường minh. Tối ưu thời gian tính bảng không tự làm cây truy vết cân bằng.
## 9. Vai trò của bất đẳng thức tứ giác trong chứng minh opt

Để hiểu định lý đủ ở mục 3, cần phân biệt chi phí C và giá trị tối ưu dp. Trong công thức hiện tại, hai điều kiện về C cho phép suy ra một bổ đề:

```text
Với a <= b <= c <= d:
dp[a][c] + dp[b][d] <= dp[a][d] + dp[b][c].
```

Đây là tính chất tứ giác của **bảng kết quả DP**, không phải một điều được thêm vào bằng cách đặt tên cho biến. Bổ đề được chứng minh bằng quy nạp theo độ dài đoạn và so sánh các cách ghép tại những điểm chia tối ưu; điều kiện bao hàm xử lý các đoạn lồng nhau, còn bất đẳng thức tứ giác của C kiểm soát phần chi phí thêm vào khi đổi cách ghép.

Không được chỉ kiểm tra C thỏa tứ giác rồi bỏ hẳn điều kiện bao hàm trong việc áp dụng bổ đề. Phản ví dụ có số âm ở phần tiếp theo cho thấy lý do thực tế.

Một khi đã có bổ đề cho dp, quan hệ opt có thể thấy qua lập luận so sánh hai điểm chia. Phần dưới giải thích chính xác vai trò của quy tắc chọn điểm tối ưu lớn nhất.

### 9.1. Cận dưới từ đoạn bớt đầu phải

Đặt:

```text
p = opt[i][j - 1]
q = opt[i][j].
```

Giả sử ngược lại p lớn hơn q. Với cùng một đầu trái, đặt:

```text
A_t(k) = dp[i][k] + dp[k + 1][t].
```

p tối ưu cho t bằng j - 1, nên:

```text
A_(j-1)(p) <= A_(j-1)(q).
```

Tứ giác của dp trên các chỉ số `q + 1 <= p + 1 <= j - 1 <= j` cho:

```text
dp[q + 1][j - 1] + dp[p + 1][j]
<= dp[q + 1][j] + dp[p + 1][j - 1].
```

Chuyển vế rồi cộng phần bên trái của hai điểm chia, ta được:

```text
A_j(p) - A_j(q)
<= A_(j-1)(p) - A_(j-1)(q)
<= 0.
```

Nhưng q đã là một điểm tối ưu cho đoạn `[i, j]`, nên p cũng phải tối ưu nếu không tốt hơn. Nếu tốt hơn thì q không tối ưu; nếu bằng nhau thì q không phải điểm tối ưu lớn nhất vì p lớn hơn q. Cả hai đều mâu thuẫn.

Do đó:

```text
opt[i][j - 1] <= opt[i][j].
```

Đoạn dài 2 có thể kiểm tra riêng trực tiếp bằng miền chia duy nhất; lập luận so sánh trên chỉ cần dùng khi các điểm chia giả sử tồn tại hợp lệ.

### 9.2. Cận trên từ đoạn bớt đầu trái

Đặt:

```text
q = opt[i][j]
r = opt[i + 1][j].
```

Nếu q lớn hơn r, q là một ứng viên hợp lệ nhưng không thể hòa tối ưu cho đoạn `[i + 1, j]`, vì r được chọn là điểm tối ưu lớn nhất. Do đó r tốt hơn q một cách nghiêm ngặt ở đoạn ấy.

Áp dụng tứ giác dp cho `i <= i + 1 <= r <= q`, ta có:

```text
dp[i][r] + dp[i + 1][q]
<= dp[i][q] + dp[i + 1][r].
```

Ghép thêm các đoạn phải tương ứng cho thấy chênh lệch chi phí của r so với q ở đoạn `[i, j]` không lớn hơn chênh lệch ở đoạn `[i + 1, j]`. Vì chênh lệch sau âm, r cũng tốt hơn q ở đoạn `[i, j]`, mâu thuẫn q tối ưu.

Suy ra:

```text
opt[i][j] <= opt[i + 1][j].
```

Hai lập luận này giải thích tại sao một quy tắc chọn đại diện argmin nhất quán là một phần của chứng minh, thay vì chỉ là cách làm cho đầu ra ổn định.

### 9.3. Định lý hỗ trợ, kiểm thử không thay định lý

Trong một lời giải bài thi, có thể dùng định lý Knuth với bộ điều kiện đủ đã phát biểu, rồi chứng minh C của bài cụ thể thỏa các giả thiết. Không cần tái dựng toàn bộ định lý cho mỗi bài.

Tuy nhiên, cần nêu đúng công thức, cơ sở, hướng bất đẳng thức và quy tắc opt. Nói “chi phí là tổng đoạn nên dùng Knuth” còn thiếu việc xét dấu của các phần tử và miền chia cụ thể.

Nếu bài có một công thức khác, phải xác định có thể đưa chính xác về dạng đang dùng hay không. Một tên gọi thuật toán không thay thế bước đối chiếu giả thiết.

## 10. Vì sao tổng số điểm chia được thử là O(n^2)?

Không phải mỗi đoạn chỉ thử một số lượng hằng số điểm chia. Một đoạn có thể vẫn thử `O(n)` ứng viên. Cận bậc hai đến từ tổng độ dài các khoảng tìm trên **cùng một đường chéo độ dài**.

Cố định len lớn hơn hoặc bằng 2. Đặt:

```text
q_t = opt[t][t + len - 2],
```

là opt của các đoạn có độ dài len - 1. Với đoạn dài len bắt đầu ở i, khoảng thô là:

```text
[q_i, q_(i+1)].
```

Số ứng viên sau khi giao với `[i, j - 1]` không lớn hơn:

```text
q_(i+1) - q_i + 1.
```

Cộng qua i từ 0 đến n - len:

```text
Tổng số ứng viên
<= (q_1 - q_0 + 1)
 + (q_2 - q_1 + 1)
 + ...
 + (q_(n-len+1) - q_(n-len) + 1)

= q_(n-len+1) - q_0 + (n - len + 1)
= O(n).
```

Các hiệu giữa những q ở giữa triệt tiêu. Mọi chỉ số nằm trong miền từ 0 đến n - 1, nên chênh lệch hai đầu có bậc O(n).

Có n - 1 độ dài cần tính, mỗi độ dài tổng O(n) ứng viên. Do đó phần chuyển là `O(n^2)`. Khởi tạo bảng cũng là `O(n^2)`, còn tổng tiền tố tốn O(n).

### 10.1. Điều kiện để cận thời gian này có ích

Mỗi ứng viên phải được đánh giá trong O(1), như hai lần đọc dp và một phép cộng. C(i, j) cần tính O(1) hoặc được chuẩn bị trong tổng chi phí không vượt giới hạn mong muốn.

Nếu trong vòng k còn quét cả đoạn để tính một giá trị khác, phải cộng chi phí ấy. Tương tự, không dựng hoặc sao chép toàn bộ cây gộp cho mỗi ứng viên rồi vẫn xem mỗi chuyển là hằng số.

### 10.2. Cửa sổ hẹp trên dữ liệu mẫu không phải chứng minh

Một bảng opt thực tế có thể chỉ tạo khoảng một hoặc hai ứng viên cho phần lớn đoạn. Đó là quan sát của đầu vào ấy. Bậc hai được bảo đảm nhờ tính chất opt và phép cộng triệt tiêu, không nhờ giả thiết không có đoạn nào thử nhiều k.

Nếu kiểm đếm số ứng viên để gỡ lỗi, có thể dùng nó để phát hiện chương trình đang vô tình thử toàn miền. Không lấy một số đo nhỏ trên vài ca làm bằng chứng áp dụng được Knuth cho một hàm C chưa kiểm tra.

## 11. Phản ví dụ: tổng đoạn có số âm

Xét bài gộp kề nhau với:

```text
a = [0, -2, 1, -2].
```

C(i, j) vẫn là tổng đoạn. Tứ giác của C vẫn có đẳng thức, nhưng đơn điệu theo bao hàm có thể sai. Chẳng hạn:

```text
C(2, 2) = 1
C(0, 3) = -3
```

Đoạn một phần tử nằm trong đoạn toàn bộ, nhưng `1 <= -3` là sai.

Tính bằng công thức đầy đủ và chọn điểm tối ưu lớn nhất:

```text
dp[0][1] = -2, opt[0][1] = 0
dp[1][2] = -1, opt[1][2] = 1
dp[2][3] = -1, opt[2][3] = 2
```

Đoạn `[0, 2]` có tổng -1:

```text
k = 0: 0 + (-1) + (-1) = -2
k = 1: (-2) + 0 + (-1) = -3
=> dp[0][2] = -3, opt[0][2] = 1.
```

Đoạn `[1, 3]` có tổng -3:

```text
k = 1: 0 + (-1) + (-3) = -4
k = 2: (-1) + 0 + (-3) = -4
=> dp[1][3] = -4, opt[1][3] = 2.
```

Đoạn toàn bộ có tổng -3:

```text
k = 0: 0 + (-4) + (-3) = -7
k = 1: (-2) + (-1) + (-3) = -6
k = 2: (-3) + 0 + (-3) = -6
```

Điểm tối ưu thật là k bằng 0, nhưng cửa sổ Knuth lấy từ hai đoạn ngắn hơn là:

```text
[opt[0][2], opt[1][3]] = [1, 2].
```

Nó loại mất k bằng 0 và trả -6 thay vì -7. Quan hệ cận trái cũng bị vi phạm trực tiếp: `opt[0][2] = 1` lớn hơn `opt[0][3] = 0`.

### 11.1. Điều phản ví dụ chứng minh và không chứng minh

Ví dụ này chứng minh không thể cho số âm tùy ý vào chương trình gộp dùng Knuth chỉ vì C vẫn là tổng đoạn và vẫn có tứ giác.

Nó không nói mọi dãy có số âm đều làm thuật toán sai. Một số đầu vào có thể tình cờ giữ tính chất opt. Nhưng miền dữ liệu cho phép phản ví dụ đã đủ bác bỏ việc dùng tối ưu ấy như một lời giải được bảo đảm đúng cho toàn bộ miền.

Không sửa bằng cách cộng một hằng số lớn vào mỗi a[i] để tất cả không âm mà vẫn giữ nguyên đáp án theo một hiệu chỉnh đơn giản. Một phần tử có thể tham gia nhiều lần gộp tùy độ sâu trong cây; số lần nó đóng góp vào chi phí không cố định giữa các cấu trúc gộp. Phép thay dữ liệu ấy có thể làm đổi thứ tự tối ưu.
## 12. Những thay đổi công thức cần kiểm tra lại

### 12.1. Chi phí là bình phương tổng đoạn

Giả sử vẫn có đúng công thức chia đoạn và cơ sở ở mục 1, nhưng:

```text
C(i, j) = (a[i] + ... + a[j])^2,
```

với a không âm. Không nên kết luận dùng được chỉ vì hàm bình phương tăng. Cần kiểm tra cả hai điều kiện.

Với bao hàm, tổng đoạn con không lớn hơn tổng đoạn lớn và cả hai không âm; bình phương giữ thứ tự nên điều kiện thứ nhất đúng.

Với `a <= b <= c <= d`, gọi:

```text
x = tổng từ a đến b - 1
y = tổng từ b đến c
z = tổng từ c + 1 đến d.
```

Những phần rỗng có tổng 0. Khi đó x, y, z không âm và:

```text
C(a, d) + C(b, c) - C(a, c) - C(b, d)
= (x + y + z)^2 + y^2 - (x + y)^2 - (y + z)^2
= 2*x*z
>= 0.
```

Vì vậy tứ giác đúng theo chiều cần dùng. Nếu trạng thái và cơ sở của bài cụ thể khớp, đây là một trường hợp có thể áp dụng bộ điều kiện đủ.

Tuy nhiên, bình phương có thể vượt long long khi tổng đoạn lớn. Cận số của chương trình gộp tuyến tính không được dùng nguyên cho chi phí bình phương. Cần tính lại trước khi chọn kiểu, dùng một kiểu rộng được môi trường hỗ trợ khi phù hợp, hoặc một cách biểu diễn khác.

### 12.2. Chi phí phụ thuộc điểm chia

Bài nhân chuỗi ma trận có phần chi phí cuối như:

```text
d_(i-1) * d_k * d_j.
```

Nó phụ thuộc k. Không thể xem phần này là C(i, j) độc lập điểm chia rồi áp dụng ngay định lý ở bài này.

Tương tự, một bài có phạt riêng cho k, điều kiện chỉ một số k được phép hoặc chi phí khác nhau theo cách ghép cần được mô hình hóa đầy đủ. Một hình dạng “dp trái + dp phải + chi phí” chưa đủ để kết luận dùng được Knuth.

Có thể một biến thể vẫn tối ưu được nhờ một cấu trúc riêng, nhưng phải chứng minh lại quan hệ điểm chia và sự hợp lệ của miền tìm.

### 12.3. Được đổi thứ tự khối

Ví dụ chính giữ nguyên thứ tự và chỉ gộp các khối kề nhau. Nếu cho phép lấy hai khối bất kỳ để gộp, miền lời giải thay đổi; DP đoạn này không còn bao phủ mọi khả năng.

Không sắp xếp trọng số đầu vào trước để “làm chi phí tốt hơn” rồi tính bài gộp kề nhau. Với một bài có thứ tự gốc, sắp xếp là thay dữ liệu của bài toán, không phải một bước tối ưu cài đặt.

### 12.4. Cơ sở khác hoặc đoạn rỗng

Một số công thức trên đoạn định nghĩa trạng thái rỗng hoặc thêm trọng số ở đoạn một phần tử. Điều ấy có thể dẫn tới một phiên bản định lý và các cận chỉ số khác.

Khi chuyển sang đoạn nửa mở `[l, r)`, một cách viết của chính bài gộp là:

```text
D[l][l + 1] = 0
D[l][r] = C(l, r)
          + min (D[l][k] + D[k][r])
            với l < k < r.
```

Nếu gọi K là điểm cắt **đầu đoạn phải**, nó tương ứng `k_đóng + 1`. Quy ước biên của đoạn một phần tử cũng phải chuyển theo ý nghĩa đó. Chẳng hạn K cho `[l, l + 1)` có thể đặt bằng l + 1 để tương ứng opt[l][l] trong hệ đoạn đóng.

Điều cần làm là dịch từng trạng thái, miền chia và cận theo cùng một ánh xạ. Không chỉ thay j thành r trong mã cũ rồi giữ nguyên `k + 1` hoặc điều kiện vòng lặp.

Để giảm lỗi, khi học và triển khai một bài, nên chọn một hệ chỉ số xuyên suốt từ chứng minh tới mã và bộ đối chiếu.

## 13. Bản O(n^3) làm lời giải đối chiếu

Với dữ liệu nhỏ, tính đầy đủ mọi điểm chia giúp kiểm tra trực tiếp việc thu hẹp miền tìm. Quan trọng là bản chậm không dùng cận Knuth khi tìm opt.

Mã hàm dưới đây dùng cùng ý nghĩa trạng thái và chọn điểm tối ưu lớn nhất. Giả định n dương, tổng và chi phí của dữ liệu đối chiếu đủ nhỏ để không tràn long long. Các thư viện cần dùng là `<limits>` và `<vector>`.

```cpp
struct Tables {
    std::vector<std::vector<long long>> dp;
    std::vector<std::vector<int>> opt;
};

Tables solveSlow(const std::vector<long long> &a) {
    int n = int(a.size());
    std::vector<long long> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        prefix[i + 1] = prefix[i] + a[i];
    }

    Tables result{
        std::vector<std::vector<long long>>(n,
                                           std::vector<long long>(n, 0)),
        std::vector<std::vector<int>>(n, std::vector<int>(n, 0))
    };
    for (int i = 0; i < n; ++i) result.opt[i][i] = i;

    const long long INF = std::numeric_limits<long long>::max() / 4;
    for (int length = 2; length <= n; ++length) {
        for (int i = 0; i + length <= n; ++i) {
            int j = i + length - 1;
            long long best = INF;
            long long cost = prefix[j + 1] - prefix[i];
            int bestSplit = -1;

            for (int k = i; k < j; ++k) {
                long long candidate = result.dp[i][k]
                                    + result.dp[k + 1][j] + cost;
                if (candidate <= best) {
                    best = candidate;
                    bestSplit = k;
                }
            }
            result.dp[i][j] = best;
            result.opt[i][j] = bestSplit;
        }
    }
    return result;
}
```

Hàm này vẫn đúng theo công thức gộp cho dữ liệu nhỏ có số âm: mỗi trình tự gộp có hữu hạn n - 1 phép, không có chu trình để lặp chi phí âm vô hạn. Chính việc **thu hẹp miền** theo Knuth mới không được bảo đảm khi bỏ điều kiện không âm.

Không gọi solveSlow với n bằng 3000 để đối chiếu toàn bộ chương trình nhanh: chi phí bậc ba là lý do cần tối ưu. Dùng các dãy nhỏ như n không quá 8 hoặc 10 để liệt kê nhiều trường hợp.

### 13.1. So toàn bộ bảng, không chỉ đáp án cuối

Với mỗi đoạn `[i, j]`, so:

```text
dp_fast[i][j] với dp_slow[i][j].
```

Nếu cùng quy tắc chọn điểm lớn nhất, có thể so cả opt. Một sự khác biệt ở một đoạn nhỏ có thể chưa làm đáp án toàn bộ khác trong một ca, nhưng sẽ ảnh hưởng các cận của những đoạn lớn hơn.

Nếu chỉ so giá trị, hai quy tắc phá hòa có thể cùng đúng nhưng không cho cùng bảng opt. Vì vậy cần thống nhất trước khi dùng opt như một đầu ra để kiểm tra.

### 13.2. Kiểm tra đơn điệu trên bảng chậm

Từ bảng opt do **toàn miền chia** tạo ra, kiểm tra:

```text
opt_slow[i][j - 1] <= opt_slow[i][j]
opt_slow[i][j] <= opt_slow[i + 1][j].
```

Nếu có một vi phạm, ghi lại đoạn, các cận và toàn bộ ứng viên để tìm nguyên nhân. Vi phạm có thể do miền dữ liệu không thỏa giả thiết, công thức khác, lỗi lập bảng hoặc phá hòa không nhất quán.

Không dùng bảng fast bị giới hạn sẵn trong cửa sổ để xác nhận tính chất đó. Nó chỉ chọn trong miền đã áp đặt, nên việc không vượt cận là điều chương trình cố thực hiện, không phải bằng chứng điểm tối ưu thật nằm trong cận.

### 13.3. Kiểm tra giả thiết chi phí trên miền nhỏ

Có thể thử mọi bộ a, b, c, d trên một đầu vào nhỏ để xác nhận hàm C đang hiện thực đúng các bất đẳng thức. Việc này hữu ích khi C có công thức nhiều thành phần hoặc dùng tổng tiền tố dễ lệch biên.

Nhưng một tập thử hữu hạn không chứng minh một mệnh đề với mọi đầu vào của đề. Khi nộp lời giải, vẫn cần lập luận trên miền dữ liệu tổng quát, như cách tổng đoạn không âm đã được phân tích.

## 14. Bộ ca kiểm thử có chủ đích

Các kết quả sau được suy ra từ định nghĩa và công thức, không phải báo cáo đã chạy mã.

| Dãy trọng số | Chi phí tối ưu | Điều cần kiểm tra |
|---|---:|---|
| `[7]` | 0 | Không trả phí cho một khối chưa cần gộp |
| `[3, 5]` | 8 | Chỉ có một điểm chia, không thử k bằng j |
| `[0, 7]` | 7 | Trọng số 0 vẫn hợp lệ |
| `[0, 0, 0, 0]` | 0 | Nhiều điểm chia hòa, phá hòa nhất quán |
| `[5, 1, 1]` | 9 | Điểm chia tối ưu ở đầu miền |
| `[1, 1, 5]` | 9 | Điểm chia tối ưu ở cuối miền |
| `[1, 1, 1, 1]` | 8 | Cấu trúc cân bằng tốt hơn một số cây lệch |
| `[10, 20, 30, 40]` | 190 | Nhiều độ dài và cận opt |
| `[1000000000, 1000000000, 1000000000]` | 5000000000 | Tổng chi phí cần 64 bit |

Với mọi trọng số bằng 0 và quy tắc chọn điểm lớn nhất:

```text
opt[i][j] = j - 1 với i < j.
opt[i][i] = i theo quy ước biên.
```

Đây là một bảng opt dễ biết trước, giúp kiểm tra đúng dấu `<=` và cận j - 1. Nó cũng tạo cấu trúc truy vết lệch sâu, thích hợp để xét độ sâu của phần dựng lời giải.

Với `[5, 1, 1]`, gộp hai số 1 trước trả 2, rồi trả 7, tổng 9. Với dãy đảo `[1, 1, 5]`, cấu trúc đối xứng cho cùng chi phí; điểm chia tối ưu nằm phía còn lại.

### 14.1. Ca cố ý nằm ngoài miền áp dụng

Dãy `[0, -2, 1, -2]` không phải một đầu vào hợp lệ của chương trình nhanh đã quy định trọng số không âm. Nó dùng để kiểm tra **lý do cần giả thiết**, bằng cách cho bản chậm tính -7 và quan sát cửa sổ Knuth bỏ điểm chia 0.

Không coi việc mã nhanh trả -6 trên ca ấy là lỗi chỉ số cần vá bằng một dấu so sánh khác. Lỗi là áp dụng định lý ngoài giả thiết; vá một ca không tạo lời giải đúng cho mọi dãy có số âm.

### 14.2. Các quan hệ biến đổi giữ ý nghĩa bài

Với bài gộp kề nhau không âm:

- Đảo thứ tự cả dãy không làm đổi chi phí tối ưu: mỗi cây gộp có một cây phản chiếu cùng chi phí.
- Nhân mọi trọng số với cùng một số nguyên dương nhân chi phí tối ưu với số ấy, nếu không có tràn kiểu.
- Tăng một trọng số không thể làm chi phí tối ưu giảm: chi phí của mỗi cấu trúc gộp đều không giảm.
- Một dãy một phần tử luôn có đáp án 0.

Đảo dãy có thể đổi cách chọn opt khi có hòa, vì “điểm lớn nhất” ở dãy gốc phản chiếu thành “điểm nhỏ nhất” ở dãy đảo. So giá trị tối ưu theo tính chất phản chiếu, không mặc định mọi đại diện opt cũng phản chiếu đúng dưới cùng quy tắc phá hòa.

Hoán vị tùy ý các phần tử không phải phép biến đổi giữ đáp án của bài kề nhau. Ví dụ `[1, 1, 5]` có chi phí 9, còn `[1, 5, 1]` có chi phí 13. Thứ tự là một phần dữ liệu của bài toán.
## 15. Quy trình quyết định có dùng Knuth hay không

### Bước 1: Chốt trạng thái và phép chia

Viết rõ đoạn đóng hay nửa mở, điểm chia thuộc đoạn nào, có cho đoạn rỗng không. Chứng minh công thức chưa tối ưu đúng trước khi thu hẹp miền tìm.

Nếu cần nhiều chiều như số nhóm còn lại, kiểu gốc hoặc loại thao tác, phải xét đúng công thức có các chiều đó. Không bỏ một chiều chỉ để hình thức giống bài mẫu.

### Bước 2: Tách chi phí khỏi điểm chia

Kiểm tra C(i, j) thật sự không chứa k. Nếu còn một thành phần phụ thuộc k, không giấu nó trong tên C rồi dùng bộ điều kiện dành cho chi phí chỉ phụ thuộc hai đầu.

Xác định cách tính C: tổng tiền tố, bảng chi phí được chuẩn bị hay một công thức hằng số. Phân tích luôn thời gian chuẩn bị và miền số của nó.

### Bước 3: Viết hai bất đẳng thức đủ với đúng chiều

Với mọi `a <= b <= c <= d`, kiểm tra:

```text
C(b, c) <= C(a, d)
C(a, c) + C(b, d) <= C(a, d) + C(b, c).
```

Nêu rõ giả thiết đầu vào nào được dùng ở mỗi bước. Với tổng đoạn, không âm cần cho điều kiện bao hàm; đẳng thức tứ giác không tự thay thế điều kiện ấy.

Nếu không dùng bộ điều kiện đủ này mà có chứng minh trực tiếp về opt, phải phát biểu đúng tính chất hai phía và quy tắc phá hòa được chứng minh.

### Bước 4: Chốt một đại diện argmin

Ở bài này chọn điểm lớn nhất: duyệt k tăng và cập nhật với `<=`. Dùng cùng quy tắc trong cơ sở, bản chậm, bản nhanh và các bảng kiểm tra.

Không nhầm giữa “có một điểm tối ưu trong cửa sổ” và “điểm tối ưu theo quy tắc mình đang dùng nằm trong cửa sổ”. Muốn kiểm tra opt theo định lý và dùng nó làm cận cho các đoạn sau, quy ước đại diện cần nhất quán.

### Bước 5: Kiểm tra thứ tự phụ thuộc

Khởi tạo `dp[i][i] = 0`, `opt[i][i] = i`. Tính độ dài tăng dần để hai cận opt và mọi dp nguồn đã có.

Nếu thay cách duyệt, chứng minh mọi giá trị đọc đã hoàn tất. Những ô được vector khởi tạo bằng 0 không đồng nghĩa các trạng thái ấy đã được tính đúng.

### Bước 6: Giao cận với miền chia thật

Với đoạn đóng đang dùng:

```text
left = max(i, opt[i][j - 1])
right = min(j - 1, opt[i + 1][j]).
```

Giải tay trường hợp len bằng 2. Xem có bất kỳ phép đọc nào tạo đoạn rỗng hoặc đọc chính trạng thái hiện tại không.

### Bước 7: Tính cận thời gian, số học và bộ nhớ

Số trạng thái và tổng số ứng viên có bậc hai, nhưng bảng vẫn có thể quá lớn. Tính số byte cho dp, opt và mọi cấu trúc phụ. Tính cận tổng chi phí thật, tổng tiền tố và giá trị ứng viên trước khi chọn kiểu.

### Bước 8: Đối chiếu toàn bảng trên dữ liệu nhỏ

So với bản thử toàn miền k và cùng phá hòa. Kiểm tra quan hệ opt trên **bảng chậm**. Giữ các ca n bằng 1, len bằng 2, mọi trọng số 0 và các dãy có tối ưu nằm ở mép miền.

Đối chiếu giúp phát hiện lỗi cài đặt; chứng minh điều kiện quyết định việc tối ưu có hợp lệ cho toàn bộ miền đầu vào hay không. Hai việc hỗ trợ nhau, không thay thế nhau.

## 16. Những lỗi phổ biến và hướng tìm nguyên nhân

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Sai ngay ở n bằng 1 | Trả tổng trọng số thay vì chi phí không cần gộp | Đối chiếu nghĩa cơ sở dp[i][i] |
| Sai hoặc truy cập ngoài bảng ở đoạn dài 2 | Thử đến k bằng j | Chặn cận trên bằng j - 1 |
| Cửa sổ tìm rỗng | Opt đường chéo chưa khởi tạo, sai thứ tự hoặc sai giả thiết | Tìm đoạn đầu tiên có cận bất thường và so bản chậm |
| Giá trị đúng nhưng opt khác bản đối chiếu | Hai bản chọn điểm hòa khác nhau | Thống nhất điểm lớn nhất và điều kiện <= |
| Opt có vẻ đơn điệu nhưng đáp án vẫn sai | Chỉ kiểm tra bảng đã bị thu hẹp miền | Xem opt của bản thử toàn miền, kiểm tra điều kiện C |
| Chỉ sai khi có trọng số âm | Bao hàm chi phí không còn được bảo đảm | Dùng lời giải phù hợp miền dữ liệu hoặc chứng minh riêng |
| Chi phí đoạn luôn thiếu phần tử cuối | Công thức tổng tiền tố lệch một chỉ số | Với [i, j], dùng prefix[j + 1] - prefix[i] |
| Bảng có giá trị quá nhỏ không hợp lý | Đọc trạng thái chưa tính hoặc đọc chính đoạn cha | Kiểm tra thứ tự độ dài và miền i <= k < j |
| Dữ liệu lớn cho giá trị âm hoặc bất thường | Tràn tổng, tràn ứng viên hoặc kiểu INF quá nhỏ | Suy cận trước phép tính, dùng kiểu đủ rộng |
| Thời gian vẫn gần bậc ba | Quét lại C, thử toàn miền hoặc sao chép dữ liệu trong chuyển | Đếm tổng công việc, không chỉ số vòng length |
| Bộ nhớ vượt giới hạn dù n không quá lớn | Hai bảng n x n còn tốn hàng trăm MiB | Tính bytes theo từng kiểu và số bảng cùng tồn tại |
| Dựng cây bị lỗi ngăn xếp | Cây gộp có thể lệch sâu tuyến tính | Dùng cách duyệt phù hợp giới hạn ngăn xếp |

### 16.1. Wrong Answer

Lấy đoạn ngắn nhất mà bảng nhanh khác bảng chậm. Tại đó các đoạn nhỏ hơn có thể được đối chiếu trước, giúp tách lỗi nguồn khỏi lỗi cửa sổ.

In hoặc ghi lại:

```text
i, j, len
C(i, j)
opt_slow[i][j]
opt_fast[i][j - 1], opt_fast[i + 1][j]
left, right
Giá trị của mọi k trong miền đầy đủ i..j - 1.
```

Nếu điểm tối ưu thật nằm ngoài cửa sổ dù các đoạn ngắn và quy tắc phá hòa đều đúng, ưu tiên kiểm tra giả thiết áp dụng. Không chỉ mở cửa sổ thêm một vài vị trí theo ca đã thấy; không có bảo đảm điểm tối ưu ngoài ấy chỉ cách biên một hằng số.

Nếu điểm tối ưu nằm trong cửa sổ nhưng fast vẫn sai, kiểm tra phép đọc bảng, chi phí và điều kiện cập nhật best. Với nhiều điểm hòa, phân biệt khác giá trị và khác đại diện opt.

### 16.2. Time Limit Exceeded

Đếm số ứng viên thực sự được thử qua mọi đoạn. Nếu chương trình vẫn dùng `for k = i..j - 1`, việc đã tạo một bảng opt không làm giảm thời gian.

Nếu số ứng viên đã bậc hai, xem công việc trong mỗi ứng viên và cách tính C. Việc tính tổng đoạn bằng một vòng lặp riêng cho mỗi trạng thái đã có thể tạo thêm phần việc bậc ba, ngay cả khi C được tính ngoài vòng k.

Ngoài ra, cấp phát một container mới hoặc dựng lại cấu trúc lời giải trong mọi chuyển có thể tạo chi phí lớn hơn phân tích mô hình. Giữ bảng giá trị và chỉ số ngắn gọn, chỉ dựng lời giải sau khi bảng đã tính xong nếu đề cần.

### 16.3. Memory Limit Exceeded

Kiểm tra n tối đa theo giới hạn bộ nhớ thật. Mảng dp 64 bit và opt 32 bit không có cùng chi phí; đừng tính cả hai như mảng int.

Không thể nén dp xuống chỉ hai đường chéo theo cách đơn giản như DP chỉ phụ thuộc độ dài trước: công thức đọc `dp[i][k]` và `dp[k + 1][j]` với nhiều độ dài khác nhau. Muốn bỏ các đoạn cũ phải có một lập luận hoặc thuật toán khác, không chỉ thấy hai cận opt thuộc độ dài len - 1 rồi cho rằng dp cũng vậy.

Có thể giảm phần cấp phát không dùng bằng cách lưu tam giác hoặc chọn kiểu opt hẹp hơn khi giới hạn chỉ số cho phép và môi trường phù hợp. Mỗi thay đổi cần kiểm tra lại cách đánh chỉ số và miền kiểu; không đánh đổi tính đúng của chi phí để làm bảng nhỏ hơn.

### 16.4. Runtime Error và kết quả phụ thuộc cấu hình

Ưu tiên kiểm tra k bằng j, `k + 1` vượt bảng, j tính sai từ len, hoặc bestSplit giữ -1 do khoảng rỗng. Với kiểu chỉ số không dấu, các phép trừ như j - 1 ở những trạng thái ngoài miền cũng cần xét.

Bật cảnh báo biên dịch và dùng công cụ kiểm tra truy cập khi môi trường hỗ trợ có thể giúp tìm lỗi. Một lần chạy không báo lỗi không thay thế chứng minh chỉ số luôn trong miền cho mọi vòng lặp.

## 17. Bài tập tự kiểm tra

### Câu 1

Viết miền điểm chia cho công thức dùng đoạn đóng `[i, j]`, chia thành `[i, k]` và `[k + 1, j]`. Vì sao k bằng j không phải một ứng viên hợp lệ?

### Câu 2

Với một đoạn hai phần tử `[i, i + 1]`, hai cận opt thô là gì khi đặt `opt[t][t] = t`? Sau khi giao với miền chia hợp lệ, cần thử những k nào?

### Câu 3

Vì sao tổng đoạn với trọng số không âm thỏa cả bao hàm và tứ giác? Phần nào của chứng minh thực sự dùng điều kiện không âm?

### Câu 4

Mọi chi phí bằng 0, có nhiều điểm chia tối ưu. Nếu định nghĩa opt là điểm lớn nhất và duyệt k tăng dần, cần cập nhật bestSplit bằng điều kiện `<` hay `<=`? Bảng opt ngoài đường chéo khi ấy có dạng gì?

### Câu 5

Với dãy `[10, 20, 30, 40]`, hãy tính `opt[0][2]`, `opt[1][3]`, miền tìm cho đoạn toàn bộ và chi phí tối ưu.

### Câu 6

Dãy `[0, -2, 1, -2]` vẫn có C là tổng đoạn và thỏa tứ giác với đẳng thức. Vì sao không được kết luận dùng được Knuth? Điểm chia tối ưu của đoạn toàn bộ nằm ở đâu so với cửa sổ lấy từ hai đoạn ngắn hơn?

### Câu 7

Một đoạn có thể thử nhiều điểm chia. Điều đó có bác bỏ cận O(n^2) tổng thời gian không? Hãy nêu cách các khoảng tìm trên cùng một độ dài tạo phép cộng triệt tiêu.

### Câu 8

Một bản fast tự kiểm tra rằng opt[i][j] nằm giữa hai cận mà chính nó dùng để tìm. Kiểm tra ấy có xác nhận tính chất Knuth của bài toán không? Cần bảng nào để đối chiếu thực nghiệm có ý nghĩa hơn?

### Câu 9

Bảng opt chỉ đọc độ dài len - 1 để tạo hai cận. Có thể vì thế giữ dp của đúng hai độ dài gần nhất không? Hãy xét các nguồn trong chuyển.

## 18. Đáp án tự đối chiếu

### Câu 1

Miền là `i <= k < j`. Với k bằng j, đoạn trái là chính `[i, j]` chưa tính, còn đoạn phải rỗng `[j + 1, j]`. Nó vi phạm mô hình chia thành hai đoạn không rỗng ngắn hơn và có thể truy cập ngoài bảng.

### Câu 2

Cận thô là `[opt[i][i], opt[i + 1][i + 1]] = [i, i + 1]`. Miền chia thật chỉ là `[i, i]`, nên sau khi chặn cận trên bằng j - 1 chỉ thử k bằng i.

### Câu 3

Đoạn lớn thêm các trọng số không âm nên tổng không nhỏ hơn đoạn con. Đây là phần dùng không âm. Tứ giác có đẳng thức vì các phần tử ở đoạn giữa được tính hai lần ở cả hai vế và phần ngoài một lần; đẳng thức ấy còn đúng khi có số âm, nhưng không đủ một mình cho bộ điều kiện đang áp dụng.

### Câu 4

Dùng `<=` để ứng viên hòa xuất hiện sau thay ứng viên trước. Với i nhỏ hơn j, chọn điểm lớn nhất nên `opt[i][j] = j - 1`. Đường chéo vẫn đặt `opt[i][i] = i` theo quy ước, không phải một phép chia thật.

### Câu 5

`opt[0][2] = 1`, `opt[1][3] = 2`. Cửa sổ của `[0, 3]` là `[1, 2]`. Hai ứng viên cho 200 và 190, nên chi phí tối ưu 190 với điểm chia 2.

### Câu 6

Điều kiện bao hàm sai, ví dụ `C(2, 2) = 1` lớn hơn `C(0, 3) = -3`. Bản đầy đủ cho `opt[0][2] = 1`, `opt[1][3] = 2`, nhưng `opt[0][3] = 0` và chi phí -7. Cửa sổ `[1, 2]` bỏ điểm 0 và chỉ cho -6. Đây là sai giả thiết, không phải chỉ một dấu lệch biên.

### Câu 7

Không. Với một độ dài cố định, cận hai đầu của các khoảng liên tiếp dùng những giá trị opt kế tiếp trên đường chéo ngắn hơn. Tổng độ rộng thô có dạng tổng `q_(i+1) - q_i + 1`, triệt tiêu các q bên trong và còn O(n). Cộng qua O(n) độ dài được O(n^2), dù một khoảng riêng lẻ có thể dài O(n).

### Câu 8

Không. Bản fast đã bị buộc chỉ tìm trong cửa sổ, nên chỉ kiểm tra giới hạn của đại diện nó chọn không chứng minh điểm tối ưu thật nằm trong đó. Dùng bản chậm thử mọi k để tạo opt theo cùng quy tắc phá hòa, rồi kiểm tra quan hệ hai phía trên bảng ấy. Việc đối chiếu vẫn hỗ trợ tìm lỗi, không thay chứng minh tổng quát.

### Câu 9

Không theo cách nén đơn giản đó. Chuyển đọc các đoạn trái và phải có nhiều độ dài từ 1 đến len - 1, không chỉ đúng độ dài len - 1. Hai cận opt và các giá trị dp có cấu trúc phụ thuộc khác nhau; phải xét mọi nguồn trước khi bỏ dữ liệu cũ.