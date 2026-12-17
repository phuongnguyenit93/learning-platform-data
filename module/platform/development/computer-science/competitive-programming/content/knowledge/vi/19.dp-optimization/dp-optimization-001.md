# Tối ưu chuyển trạng thái bằng prefix sum và suffix sum

Một công thức quy hoạch động có thể đúng nhưng quá chậm vì mỗi trạng thái lại cộng nhiều ô của lớp trước. Nếu các ô được cộng tạo thành một đoạn chỉ số, những tổng này thường chồng lặp rất nhiều.

**Prefix sum** và **suffix sum** cho phép tính trước tổng tích lũy của một lớp, rồi lấy tổng cần dùng cho mỗi chuyển trong thời gian hằng số.

Điểm quan trọng là nhận ra cấu trúc của tập chỉ số nguồn, giữ đúng lớp dữ liệu và xử lý chính xác các đầu mút. Không phải cứ có một dấu tổng trong công thức là có thể thay bằng một hiệu prefix sum.

Bài học triển khai đầy đủ bài phân phối đúng một lượng tài nguyên với giới hạn cho từng người. Sau đó, một bài đếm dãy có quan hệ lớn hơn hoặc nhỏ hơn giữa các phần tử kề nhau sẽ làm rõ vai trò đối xứng của suffix sum.

## 1. Nhìn công thức chuyển như một truy vấn trên lớp trước

Giả sử một lớp có các giá trị:

\[
old[0],old[1],\ldots,old[K].
\]

Lớp mới cần:

\[
next[s]=\sum_{j=L(s)}^{R(s)}old[j].
\]

Nếu tính từng tổng bằng vòng lặp, mỗi `s` có thể đọc `O(K)` ô. Có `K+1` trạng thái đích nên một lớp có thể tốn `O(K²)`.

Nhưng tất cả các truy vấn đều hỏi tổng đoạn trên **cùng một mảng `old` đã cố định**. Ta có thể:

1. Tạo tổng tích lũy của `old` một lần.
2. Trả lời mỗi tổng đoạn bằng hiệu hai giá trị tích lũy.
3. Ghi kết quả sang `next`.

Chi phí của một lớp giảm còn `O(K)` nếu việc xác định `L(s),R(s)` cũng hằng số.

Đây là tối ưu chi phí chuyển, không thay đổi ý nghĩa trạng thái hoặc tập phương án được đếm.

## 2. Quy ước prefix sum tránh nhập nhằng đầu mút

Với mảng `old[0..K]`, dùng:

\[
P[0]=0,
\qquad
P[t]=\sum_{j=0}^{t-1}old[j]
\quad\text{với }1\le t\le K+1.
\]

`P[t]` chứa `t` phần tử đầu, không chứa `old[t]`.

Tổng đoạn đóng `[L,R]` là:

\[
\sum_{j=L}^{R}old[j]=P[R+1]-P[L].
\]

Công thức áp dụng khi `0≤L≤R≤K`. Với một đoạn rỗng theo mô hình của bài, tổng bằng `0` và cần xử lý chỉ số phù hợp trước khi truy cập.

### Ví dụ

```text
old = [1, 2, 2, 1, 0]
P   = [0, 1, 3, 5, 6, 6]
```

Tổng `old[1]+old[2]+old[3]+old[4]` là:

\[
P[5]-P[1]=6-1=5.
\]

Có thể dùng quy ước prefix bao gồm vị trí `t` và viết công thức khác. Điều bắt buộc là giữ đồng bộ định nghĩa, kích thước mảng và các đầu mút trong mã. Không lấy công thức của một quy ước rồi ghép với bảng của quy ước còn lại.

## 3. Bài toán mẫu: phân phối đúng K đơn vị

Có `n` người phân biệt theo chỉ số. Người thứ `i` được nhận từ `0` tới `a_i` đơn vị nguyên của một loại tài nguyên.

Hãy đếm số cách phân phối **đúng `K` đơn vị**. Hai cách khác nhau nếu có ít nhất một người nhận số lượng khác nhau.

Các đơn vị không phân biệt với nhau. Không đếm thứ tự trao từng đơn vị, chỉ đếm các bộ số lượng:

\[
(x_1,x_2,\ldots,x_n),
\qquad
0\le x_i\le a_i,
\qquad
\sum_i x_i=K.
\]

In kết quả theo modulo `1000000007`.

### Giới hạn

- `0 ≤ n ≤ 100`.
- `0 ≤ K ≤ 100000`.
- `0 ≤ a_i ≤ 10^9`.
- Nếu không có người và `K=0`, có đúng một cách: phân phối rỗng.
- Nếu không có người nhưng `K>0`, không có cách.

### Đầu vào và đầu ra

Dòng đầu chứa `n K`. Tiếp theo là `n` giới hạn `a_i`. In số cách theo modulo đã cho.

```text
Input
3 4
1 2 3

Output
5
```

Năm bộ số lượng là:

\[
(0,1,3),\ (0,2,2),\ (1,0,3),\ (1,1,2),\ (1,2,1).
\]

Không tính các hoán vị như cùng một cách: người thứ nhất có giới hạn riêng, và bộ `(0,1,3)` khác bộ `(1,0,3)`.

## 4. Công thức DP trực tiếp

Đặt:

\[
F_i(s)=\text{số cách phân phối đúng }s\text{ đơn vị cho }i\text{ người đầu tiên}.
\]

Cơ sở:

\[
F_0(0)=1,
\qquad
F_0(s)=0\text{ với }s>0.
\]

Cơ sở `1` ở tổng `0` biểu diễn một lựa chọn rỗng, cần để các phép chọn sau có điểm xuất phát.

Nếu người `i` nhận `t` đơn vị, những người trước phải nhận đúng `s-t`. Vì thế:

\[
F_i(s)=\sum_{t=0}^{\min(a_i,s)}F_{i-1}(s-t).
\]

### Vì sao công thức đúng?

Mỗi cách phân phối có một số lượng `t` duy nhất tại người cuối đang xét. Bỏ số lượng đó ra cho một cách phân phối của lớp trước.

Ngược lại, lấy bất kỳ cách của lớp trước cho tổng `s-t`, rồi cho người hiện tại nhận `t`, sẽ tạo một cách hợp lệ của tổng `s`.

Các giá trị `t` khác nhau tạo những bộ phân phối khác nhau, nên cộng số cách mà không đếm trùng.

### Chi phí nếu dùng vòng thử t

Có `n` lớp và `K+1` tổng. Nếu `a_i` lớn, mỗi tổng thử tới `O(K)` giá trị `t`, nên thời gian có cận:

\[
O(nK^2).
\]

Với `n=100`, `K=100000`, cận này đã quá lớn để xem như một lời giải duyệt thông thường phù hợp.

Giới hạn `a_i` tới `10^9` không có nghĩa vòng `t` cần chạy tới `10^9`: phải chặn bởi `s`. Tuy nhiên, ngay cận sau khi chặn vẫn có thể quá chậm.

## 5. Đổi biến để thấy một đoạn chỉ số liên tiếp

Đặt:

\[
j=s-t.
\]

Khi `t` chạy từ `0` tới `min(a_i,s)`, chỉ số `j` đi qua mọi số nguyên trong:

\[
\max(0,s-a_i)\le j\le s.
\]

Do đó:

\[
F_i(s)=\sum_{j=\max(0,s-a_i)}^sF_{i-1}(j).
\]

Bây giờ ta có đúng một truy vấn tổng đoạn trên lớp trước.

Với prefix sum `P` của lớp `F_{i-1}`, theo quy ước ở đầu bài:

\[
F_i(s)=P[s+1]-P[\max(0,s-a_i)].
\]

Đầu trái của tổng được bao gồm. Ví dụ `s=4`, giới hạn `a_i=2` thì nguồn là các tổng `2,3,4`, không phải `3,4` và cũng không có tổng `1`.

Các giới hạn nhận nhiều hơn `K` có thể được thay bằng `K`, vì không phương án phân phối đúng `K` nào cần một người nhận hơn tổng ấy.

## 6. Tính theo từng lớp và giữ nguồn cố định

Với mỗi người:

1. `dp[s]` chứa lớp của những người đã xử lý trước đó.
2. Tính toàn bộ prefix sum từ `dp`.
3. Tính toàn bộ `next[s]` từ các giá trị prefix vừa có.
4. Đổi vai trò `dp` và `next`.

Mã giả:

```text
dp[0] = 1, các dp khác = 0
với từng giới hạn a:
    tạo P từ dp
    với s từ 0 tới K:
        left = max(0, s-a)
        next[s] = P[s+1] - P[left]
    đổi dp và next
```

### Vì sao không vừa tạo prefix vừa ghi đè dp tùy ý?

Prefix phải là tổng của **một lớp thống nhất**. Nếu các ô bị thay bằng lớp mới trước khi việc tạo prefix hoàn tất, một tổng có thể trộn dữ liệu của nhiều số người đã xử lý.

Khi đã tính xong toàn bộ prefix và không còn đọc trực tiếp lớp `dp` cũ, có thể thiết kế một bản ghi đè an toàn. Nhưng phải chứng minh mọi nguồn đã được lưu đủ trong prefix.

Mã chính giữ `next` riêng để quan hệ nguồn–đích rõ ràng. Thêm một mảng tuyến tính vẫn đáp ứng bộ nhớ của bài.

### Có cần xóa next sau mỗi lần đổi mảng không?

Không trong mã dưới đây, vì mỗi lượt ghi đè **mọi** chỉ số `0..K` của `next` trước khi dùng nó làm lớp hiện tại.

Nếu một cách cài chỉ cập nhật một số ô hoặc dùng phép `+=`, cần khởi tạo lại các ô liên quan. Việc bỏ bước xóa phải dựa vào phạm vi ghi thật sự của mã.

## 7. Modulo khi trừ hai prefix sum

Số cách có thể rất lớn. Ta lưu mọi tổng theo modulo:

\[
M=1000000007.
\]

Tính prefix bằng:

\[
P[t+1]=(P[t]+dp[t])\bmod M.
\]

Vì phép cộng và trừ tương thích với modulo, hiệu hai prefix vẫn cho đúng tổng đoạn theo modulo. Nhưng biểu diễn số học của hiệu có thể âm.

Một cách chuẩn hóa:

```cpp
next[s] = (prefix[s + 1] - prefix[left] + MOD) % MOD;
```

Cả hai prefix đều trong `[0,MOD-1]`, nên chỉ cần cộng một lần `MOD` trước phép lấy dư này.

Không được suy rằng `prefix[R+1]≥prefix[L]` vì `R+1≥L`. Sau khi lấy modulo, tổng tích lũy không còn không giảm theo chỉ số.

### Không trì hoãn modulo quá lâu

Tổng số cách phân phối có thể vượt miền 64 bit. Nếu cộng số thật qua nhiều ô rồi mới lấy modulo ở cuối, phép cộng có thể tràn trước khi được chuẩn hóa.

Mã dùng `long long` và lấy modulo sau mỗi bước prefix. Tổng hai giá trị đã chuẩn hóa nhỏ hơn `2·MOD`, nằm an toàn trong miền kiểu.

Đây là bài đếm, nên kết quả đúng là số cách theo modulo. Không áp dụng cùng phép lấy modulo cho một DP cực trị cần so sánh giá trị thật.

## 8. Theo dõi ví dụ qua các lớp

Chỉ giữ các tổng từ `0` tới `4` vì mục tiêu là `K=4`.

| Lớp | Tổng 0 | Tổng 1 | Tổng 2 | Tổng 3 | Tổng 4 |
|---|---:|---:|---:|---:|---:|
| Chưa có người | 1 | 0 | 0 | 0 | 0 |
| Người 1, giới hạn 1 | 1 | 1 | 0 | 0 | 0 |
| Thêm người 2, giới hạn 2 | 1 | 2 | 2 | 1 | 0 |
| Thêm người 3, giới hạn 3 | 1 | 3 | 5 | 6 | 5 |

Trước khi xử lý người thứ ba:

```text
dp     = [1, 2, 2, 1, 0]
prefix = [0, 1, 3, 5, 6, 6]
```

Để tạo tổng `4`, người thứ ba có thể nhận `0..3`, nên lớp trước cần các tổng `1..4`:

\[
F_3(4)=P[5]-P[1]=6-1=5.
\]

Không lấy `P[5]-P[0]`: giá trị đó còn tính trường hợp lớp trước nhận `0`, tương ứng người thứ ba phải nhận `4`, vượt giới hạn.

Những cột nhỏ hơn `K` vẫn phải được tính đúng vì chúng là nguồn của các lớp sau. Không chỉ cập nhật cột đáp án cuối ở mỗi người.

## 9. Chương trình C++17 đầy đủ

```cpp
#include <algorithm>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, target;
    cin >> n >> target;

    const long long MOD = 1000000007;
    vector<long long> dp(target + 1, 0);
    vector<long long> next(target + 1, 0);
    vector<long long> prefix(target + 2, 0);
    dp[0] = 1;

    for (int person = 0; person < n; ++person) {
        long long inputLimit;
        cin >> inputLimit;
        int limit = static_cast<int>(min(inputLimit,
                                         static_cast<long long>(target)));

        prefix[0] = 0;
        for (int sum = 0; sum <= target; ++sum) {
            prefix[sum + 1] = (prefix[sum] + dp[sum]) % MOD;
        }

        for (int sum = 0; sum <= target; ++sum) {
            int left = max(0, sum - limit);
            next[sum] = (prefix[sum + 1] - prefix[left] + MOD) % MOD;
        }

        dp.swap(next);
    }

    cout << dp[target] << '\n';
    return 0;
}
```

Mỗi giới hạn được đọc và dùng ngay, không cần lưu toàn bộ dãy `a_i`. Sau phép `swap`, `dp` là lớp mới, còn `next` chứa lớp cũ và sẽ được ghi đè đầy đủ ở lượt sau.

### Điều kiện biên

- `n=0`, `K=0`: `dp[0]=1`, không có lớp mới, in `1`.
- `n=0`, `K>0`: cột đích giữ `0`.
- `K=0`: mỗi người chỉ có thể nhận `0` trong một phân phối hợp lệ, nên đáp án vẫn `1`.
- `a_i=0`: đoạn nguồn chỉ có đúng `sum`, nên lớp không đổi.
- `a_i>K`: chặn về `K` không làm mất phương án nào.

Không có chỉ số âm trong prefix: `left` được chặn bởi `0`. Chỉ số lớn nhất được đọc là `target+1`, nên mảng prefix có `target+2` phần tử.

## 10. Chứng minh thuật toán tối ưu hóa không đổi đáp án

Quy nạp theo số người đã xử lý.

Cơ sở `dp[0]=1`, các tổng dương bằng `0`, đúng với cách phân phối cho không người.

Giả sử `dp[s]` đúng cho lớp trước. Prefix được tính từ chính lớp đó, nên:

\[
P[R+1]-P[L]
\]

là tổng số cách của các trạng thái nguồn từ `L` tới `R`, theo modulo.

Với mỗi tổng đích `s`, tập các nguồn hợp lệ là chính xác:

\[
[\max(0,s-a_i),s].
\]

Do đó `next[s]` bằng công thức trực tiếp đã chứng minh ở đầu bài. Sau khi đổi mảng, `dp` đúng cho thêm một người.

Lặp tới `n`, `dp[K]` đúng số cách cần tìm theo modulo.

Tối ưu không thay cách chia các phương án theo số lượng người cuối nhận. Nó chỉ thay cách tính nhanh tổng của những nhóm phương án đó.

## 11. Phân tích thời gian và bộ nhớ

Một lớp có:

- `K+1` bước tạo prefix.
- `K+1` bước tính lớp mới, mỗi bước chỉ vài phép toán hằng số.

Tổng thời gian là:

\[
O\bigl((n+1)(K+1)\bigr),
\]

thường viết `O(nK)` khi cả hai đại lượng dương và lớn.

Cách viết có `+1` thể hiện rõ việc khởi tạo và các trường hợp `n=0` hoặc `K=0` vẫn có công việc hằng số hay tuyến tính theo dữ liệu cần đọc.

Với `n=100`, `K=100000`, mỗi nhóm vòng chính có khoảng `10^7` lượt, thay cho cận bậc hai theo `K` tại mỗi lớp của bản trực tiếp.

Ba mảng số 64 bit có tổng:

\[
(K+1)+(K+1)+(K+2)=3K+4
\]

ô. Với `K=100000`, riêng dữ liệu của chúng dùng `2400032` byte. Bộ nhớ là `O(K+1)`.

Đây là phân tích số lượt và lượng lưu trữ của mã, không phải báo cáo đã đo thời gian hay dung lượng tiến trình thực tế.

## 12. Suffix sum là cùng ý tưởng từ phía còn lại

Nếu một chuyển lấy tổng các chỉ số lớn hơn một ngưỡng, suffix sum thường diễn đạt trực tiếp hơn.

Giả sử lớp cũ có các chỉ số `1..B`. Đặt:

\[
S[B+1]=0,
\qquad
S[t]=\sum_{u=t}^{B}old[u].
\]

Tính `S` bằng cách duyệt `t` giảm dần.

Khi đó:

| Tập nguồn | Tổng bằng suffix |
|---|---|
| `u≥v` | `S[v]` |
| `u>v` | `S[v+1]` |
| `L≤u≤R` | `S[L]-S[R+1]` |

Dấu `>` và `≥` khác nhau đúng một vị trí nhưng có thể làm đổi hoàn toàn bài toán.

Cũng có thể lấy tổng mọi nguồn trừ prefix của phần bị loại. Suffix sum không tạo thêm sức mạnh toán học; nó giúp công thức cùng hướng với điều kiện nguồn và có thể tránh các phép trừ không cần thiết.

Với modulo, hiệu hai suffix cũng phải được chuẩn hóa như prefix.

## 13. Ví dụ thứ hai: quan hệ giữa các giá trị kề nhau

Có một dãy dài `N`, mỗi phần tử thuộc `1..B`. Giữa các vị trí kề nhau cho một dấu `<` hoặc `>`:

- Dấu `<` yêu cầu phần tử trước nhỏ hơn phần tử sau.
- Dấu `>` yêu cầu phần tử trước lớn hơn phần tử sau.

Đếm số dãy thỏa các dấu, theo modulo `1000000007`.

Các giá trị **được phép lặp ở những vị trí không kề nhau**. Đây không phải bài đếm hoán vị của `1..N`; không có điều kiện mỗi giá trị chỉ dùng một lần.

Giả sử `N≥1`, `B≥1`, có đúng `N-1` dấu.

Đặt:

\[
D_i(v)=\text{số dãy hợp lệ dài i, kết thúc bằng giá trị v}.
\]

Cơ sở `D_1(v)=1` cho mọi `v=1..B`.

### Khi dấu tiếp theo là <

Để dãy mới kết thúc tại `v`, giá trị trước `u` phải nhỏ hơn `v`:

\[
D_i(v)=\sum_{u=1}^{v-1}D_{i-1}(u).
\]

Với prefix bao gồm chỉ số trên miền `1..B`:

\[
P[t]=\sum_{u=1}^{t}old[u],\quad P[0]=0,
\]

chuyển là `next[v]=P[v-1]`.

### Khi dấu tiếp theo là >

Nguồn phải lớn hơn `v`:

\[
D_i(v)=\sum_{u=v+1}^{B}D_{i-1}(u)=S[v+1].
\]

Đây là một tổng hậu tố. Nếu dùng `S[v]`, ta đã cho phép hai phần tử bằng nhau, trái dấu `>`.

### Ví dụ B = 3, chuỗi dấu <>

Lớp đầu là `[1,1,1]` trên các giá trị `1,2,3`.

- Sau dấu `<`, lớp mới là `[0,1,2]`.
- Sau dấu `>`, lớp mới là `[3,2,0]`.

Cộng lớp cuối được `5` dãy:

\[
(1,2,1),\ (1,3,1),\ (1,3,2),\ (2,3,1),\ (2,3,2).
\]

Các dãy như `(1,3,1)` hợp lệ vì chỉ hai quan hệ kề nhau được ràng buộc.

## 14. Hàm C++17 cho ví dụ quan hệ kề nhau

Hàm sau là một ví dụ độc lập về chuyển prefix/suffix, không thay thế `main` của bài phân phối.

```cpp
#include <string>
#include <vector>
using namespace std;

long long countLocalRelations(int maxValue, const string& signs) {
    const long long MOD = 1000000007;
    vector<long long> dp(maxValue + 2, 0);
    vector<long long> next(maxValue + 2, 0);
    vector<long long> prefix(maxValue + 2, 0);
    vector<long long> suffix(maxValue + 2, 0);

    for (int v = 1; v <= maxValue; ++v) {
        dp[v] = 1;
    }

    for (char relation : signs) {
        prefix[0] = 0;
        for (int v = 1; v <= maxValue; ++v) {
            prefix[v] = (prefix[v - 1] + dp[v]) % MOD;
        }

        suffix[maxValue + 1] = 0;
        for (int v = maxValue; v >= 1; --v) {
            suffix[v] = (suffix[v + 1] + dp[v]) % MOD;
        }

        for (int v = 1; v <= maxValue; ++v) {
            if (relation == '<') {
                next[v] = prefix[v - 1];
            } else {
                next[v] = suffix[v + 1];
            }
        }
        dp.swap(next);
    }

    long long answer = 0;
    for (int v = 1; v <= maxValue; ++v) {
        answer = (answer + dp[v]) % MOD;
    }
    return answer;
}
```

Hợp đồng của hàm yêu cầu `maxValue≥1` và mỗi ký tự trong `signs` là `<` hoặc `>`. Độ dài dãy là `signs.size()+1`.

Mỗi lớp tạo prefix, suffix và các trạng thái mới trong `O(B)`, nên tổng thời gian `O(NB)`, bộ nhớ `O(B)`.

Có thể chỉ tạo loại tổng tích lũy cần cho dấu hiện tại để giảm hệ số. Mã giữ cả hai nhằm thể hiện đối xứng hai phép chuyển; việc đó không thay đổi bậc độ phức tạp.

Ở hai biên:

- Dấu `<`, đích `v=1` có tổng nguồn rỗng `P[0]=0`.
- Dấu `>`, đích `v=B` có tổng nguồn rỗng `S[B+1]=0`.

Các ô biên này là những tổng rỗng có ý nghĩa, không phải các giá trị tùy ý thêm để tránh kiểm tra chỉ số.

## 15. Nhận diện các biến thể còn dùng được tổng tích lũy

### Hệ số không đổi theo nguồn

Nếu:

\[
next[i]=A(i)\sum_{j=L(i)}^{R(i)}old[j],
\]

có thể lấy tổng đoạn rồi nhân `A(i)`. Cần chọn kiểu số và modulo phù hợp cho phép nhân.

### Hệ số chỉ phụ thuộc nguồn

Nếu:

\[
next[i]=\sum_{j=L(i)}^{R(i)}B(j)old[j],
\]

tạo prefix trên dãy biến đổi `B(j)old[j]` thay vì `old[j]`.

### Hệ số tách được thành vài thành phần

Ví dụ:

\[
next[i]=\sum_{j=0}^{i-1}(i-j)old[j].
\]

Tách:

\[
next[i]
=i\sum_{j=0}^{i-1}old[j]
-\sum_{j=0}^{i-1}j\,old[j].
\]

Chỉ cần hai tổng tích lũy, một cho `old[j]`, một cho `j·old[j]`. Mỗi trạng thái lại có thể tính hằng số sau bước chuẩn bị.

Không phải mọi hệ số hai biến `cost(i,j)` đều tách được theo cách này. Phải biến đổi đại số cụ thể và kiểm tra phép nhân có thể vượt miền số trước khi lấy modulo hay không.

### Nguồn là nhiều đoạn rời nhau

Nếu có một số lượng hằng số đoạn nguồn không giao nhau, cộng các hiệu prefix của từng đoạn. Nếu các đoạn giao nhau, phải xử lý phần giao để không đếm trùng.

Nếu số đoạn theo mỗi trạng thái quá lớn, việc có prefix chưa tự làm mọi chuyển hằng số. Chi phí vẫn phụ thuộc số truy vấn đoạn cần thực hiện.

## 16. Khi prefix sum thông thường không giải được chuyển

### Phép kết hợp không phải tổng có thể lấy hiệu

Với:

\[
next[i]=\min_{j=L(i)}^{R(i)}old[j],
\]

không thể lấy “prefix min tới R trừ prefix min trước L” để ra min đoạn. Phép trừ không khôi phục thông tin đã bị phép lấy nhỏ nhất bỏ đi.

Nếu nguồn chỉ là một tiền tố, có thể duy trì min tiền tố trực tiếp. Nhưng với đoạn tùy ý, cần phân tích cấu trúc khác phù hợp, chẳng hạn cửa sổ trượt hoặc truy vấn cực trị theo mô hình của bài.

### Mảng nguồn thay đổi trong lúc trả lời

Prefix tĩnh được xây từ một phiên bản mảng. Nếu các ô nguồn thật sự bị cập nhật giữa các truy vấn tổng mà các truy vấn cần thấy bản mới, bảng prefix cũ không còn đủ.

Có thể cần Fenwick tree hoặc một cách sắp thứ tự lại, tùy phép cập nhật và bài toán. Trong ví dụ phân phối, điều kiện thuận lợi là toàn bộ lớp cũ cố định khi tạo lớp mới.

### Tập nguồn không phải đoạn theo thứ tự đang dùng

Một điều kiện tùy ý theo nhiều thuộc tính có thể chọn các chỉ số rời rạc. Cần chứng minh có thể sắp xếp, gom theo lớp hoặc biến đổi để nguồn thành những đoạn mà vẫn giữ mọi ràng buộc khác.

Không sắp xếp một dãy làm mất thứ tự thời gian chỉ để tạo một đoạn chỉ số đẹp cho prefix.

### Giữ toàn bộ đặc điểm quá khứ

Trong bài đếm hoán vị, yêu cầu chưa dùng lại một giá trị không được mô tả chỉ bằng giá trị cuối. Hàm quan hệ kề nhau ở trên không lưu tập giá trị đã dùng, nên không giải bài hoán vị đó.

Tối ưu chuyển không sửa một trạng thái thiếu thông tin. Trước khi tạo prefix, phải chắc công thức nền đã đúng bài.

## 17. Những lỗi thường gặp và ca làm lộ lỗi

### Sai cận trái của nguồn

Với tổng `s`, người nhận tối đa `a` làm nguồn từ `max(0,s-a)` tới `s`. Nếu loại nhầm đầu trái, mất các cách người hiện tại nhận đúng giới hạn.

**Ca nhỏ:** hai người có giới hạn `1,1`, cần tổng `2`; chỉ có `(1,1)`, đáp án `1`.

### Sai cơ sở của tổng chính xác

Khởi tạo mọi `dp[s]=1` cho không người sẽ tạo những tổng dương giả đã có sẵn.

**Ca nhỏ:** `n=0`, `K=3` phải trả `0`, còn `n=0`, `K=0` phải trả `1`.

### Đọc prefix s thay vì s+1

Theo quy ước của chương trình, `P[s]` không chứa `dp[s]`. Bỏ ô nguồn `s` tương ứng bỏ trường hợp người hiện tại nhận `0`.

**Ca nhỏ:** một người giới hạn `0`, tổng `0` vẫn có một cách.

### Không chuẩn hóa phép trừ modulo

Hiệu hai prefix đã lấy modulo có thể âm. Cần cộng `MOD` trong điều kiện hai số đều đã chuẩn hóa như mã.

Các ca nhỏ có số đếm chưa vượt modulo thường không phát hiện lỗi này; cần cả lập luận đúng và dữ liệu tạo nhiều cách.

### Lấy modulo quá muộn

Một bảng số cách không giới hạn kiểu có thể tràn ở các lớp trước khi đến đáp án. Lấy dư sau khi đã tràn không khôi phục kết quả đúng.

### Dùng lớp mới để tạo một phần prefix cũ

Việc trộn lớp có thể cho một người được “thêm” nhiều lần hoặc tạo những phân phối không tương ứng công thức. Giữ bảng tích lũy từ lớp cũ hoàn chỉnh trước khi ghi lớp mới.

### Không ghi lại hết next nhưng giữ dữ liệu cũ

Nếu đổi phạm vi vòng lặp để chỉ xử lý một phần tổng, các ô còn lại cần có giá trị đúng trước khi đổi mảng. Một tối ưu phạm vi sai có thể mang số cách từ lớp trước sang vị trí không còn phù hợp.

### Nhầm lớn hơn với lớn hơn hoặc bằng

Trong ví dụ quan hệ, `u>v` dùng `suffix[v+1]`, còn `u≥v` dùng `suffix[v]`.

**Ca nhỏ:** `B=1`, một dấu `<` hoặc `>` phải có `0` dãy dài `2`. Nếu nhận `1`, đã vô tình cho phép hai giá trị bằng nhau.

## 18. Ca kiểm tra cho bài phân phối

Mỗi hàng là một trường hợp độc lập.

| n | K | Các giới hạn | Số cách | Điều cần kiểm tra |
|---:|---:|---|---:|---|
| 0 | 0 | Không có | 1 | Phân phối rỗng |
| 0 | 3 | Không có | 0 | Không tạo tổng dương từ không người |
| 1 | 0 | `[0]` | 1 | Nhận 0 là một lựa chọn |
| 1 | 3 | `[2]` | 0 | Vượt giới hạn người duy nhất |
| 1 | 3 | `[3]` | 1 | Nhận đúng giới hạn |
| 2 | 2 | `[2,2]` | 3 | `(0,2),(1,1),(2,0)` |
| 2 | 3 | `[1,1]` | 0 | Tổng giới hạn không đủ |
| 2 | 3 | `[1,4]` | 2 | Giới hạn không đồng đều |
| 3 | 1 | `[0,0,5]` | 1 | Những lớp giới hạn 0 không đổi bảng |
| 3 | 3 | `[0,0,0]` | 0 | Không có tài nguyên nào được nhận |
| 3 | 4 | `[1,2,3]` | 5 | Ví dụ đầy đủ |
| 2 | 3 | `[1000000000,1000000000]` | 4 | Chặn giới hạn theo K |

### Bộ đối chiếu trực tiếp

Với `n`, `K` và các giới hạn nhỏ, có thể viết bản DP theo công thức ban đầu:

```text
F[0][0] = 1
với từng người i:
    với tổng s:
        F[i][s] = 0
        với t từ 0 tới min(a[i],s):
            cộng F[i-1][s-t] vào F[i][s]
```

Dùng cùng modulo nhưng không dùng prefix trong bộ đối chiếu. Sau mỗi lớp, so toàn bộ các tổng `0..K`, không chỉ ô đáp án cuối. Khi có khác biệt, lớp đầu tiên sai giúp xác định đầu mút hoặc dữ liệu nguồn đã bị dùng nhầm.

Với vài người và giới hạn rất nhỏ, còn có thể liệt kê trực tiếp mọi bộ số lượng rồi đếm các bộ có tổng đúng `K`. Đây là cách kiểm tra độc lập với cả hai cách tổ chức bảng.

### Ca cho prefix/suffix theo quan hệ

| B | Chuỗi dấu | Số dãy | Điều cần kiểm tra |
|---:|---|---:|---|
| 3 | Rỗng | 3 | Dãy một phần tử |
| 1 | `<` | 0 | Bất đẳng thức nghiêm ngặt ở biên |
| 1 | `>` | 0 | Hậu tố rỗng |
| 3 | `<` | 3 | Các cặp tăng |
| 3 | `>` | 3 | Các cặp giảm |
| 3 | `<>` | 5 | Dãy có đỉnh ở giữa |
| 3 | `<<` | 1 | Chỉ có `(1,2,3)` |

Các ca và phương pháp trong bài là thiết kế tự đối chiếu bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy chương trình, benchmark hay nhận một kết quả AC từ hệ thống chấm.

## 19. Tính chất giúp kiểm tra thêm

### Đổi thứ tự các giới hạn không đổi số phân phối

Hoán vị giới hạn tương ứng với đổi tên các người. Có một ánh xạ một–một giữa các bộ số lượng trước và sau hoán vị, nên số cách cho cùng `K` không đổi.

Các lớp trung gian có thể khác, chỉ đáp án đầy đủ phải giữ nguyên.

### Chặn giới hạn lớn không làm đổi đáp án

Thay mọi `a_i` bằng `min(a_i,K)` không loại một cách phân phối tổng `K` nào.

### Tổng giới hạn nhỏ hơn K thì đáp án bằng 0

Không thể đạt tổng nhiều hơn mọi người nhận tối đa cộng lại. Nếu dùng tính chất này để kiểm tra, tính tổng giới hạn bằng kiểu đủ rộng; `100` giới hạn tới `10^9` vượt 32 bit.

### Một người và hai người không bị giới hạn ở mục tiêu

- Một người có `a_1≥K`: đúng một cách nhận `K`.
- Hai người đều có giới hạn ít nhất `K`: có đúng `K+1` cách, theo số lượng người đầu nhận từ `0` tới `K`.

Đây là các đáp án dễ suy để kiểm tra prefix và đầu mút.

### Cẩn thận với tính đơn điệu sau modulo

Tăng giới hạn một người không thể làm số cách thật giảm. Nhưng số cách **theo modulo** có thể giảm khi số thật đi qua một bội của `MOD`.

Chỉ kiểm tra quan hệ không giảm trực tiếp trên các số nhỏ chưa vượt modulo, hoặc dùng một cách tính số thật đủ lớn cho bộ đối chiếu. Không kết luận chương trình sai vì hai phần dư không tuân theo thứ tự của hai số thật.

## 20. Quy trình nhận diện một tối ưu prefix/suffix

1. Viết công thức DP trực tiếp và chứng minh nó đếm hoặc tối ưu đúng đối tượng.
2. Xác định lớp dữ liệu mà mỗi nguồn thuộc về.
3. Đổi biến chỉ số nếu cần để thấy tập nguồn là tiền tố, hậu tố hoặc đoạn.
4. Chốt rõ đầu mút đóng, mở và dấu bất đẳng thức.
5. Chọn quy ước prefix hoặc suffix cùng các ô tổng rỗng.
6. Tạo tổng tích lũy từ một lớp nhất quán trước khi trả lời các chuyển.
7. Xử lý phép trừ và nhân theo kiểu số hoặc modulo của bài.
8. Đếm lại thời gian: chi phí chuẩn bị một lớp cộng chi phí mọi truy vấn của lớp.
9. So với bản trực tiếp trên dữ liệu nhỏ và kiểm tra riêng các biên.

Nếu nhận TLE ở bản trực tiếp, hãy tìm những đoạn nguồn chồng lặp trước khi thay đổi toàn bộ trạng thái. Nếu bản tối ưu nhận WA còn bản chậm đúng trên dữ liệu nhỏ, tập trung vào đổi biến, đầu mút, phiên bản lớp và chuẩn hóa modulo.

## 21. Câu hỏi tự kiểm tra

### Câu 1: Điều kiện nào giúp thay một vòng cộng bằng hiệu hai prefix?

**Gợi ý giải:** Các nguồn phải tạo thành một đoạn theo chỉ số của mảng đã có tổng tích lũy, và phép kết hợp là tổng có thể lấy hiệu theo mô hình số đang dùng. Cần giữ đúng phiên bản lớp nguồn.

### Câu 2: Vì sao nguồn của F_i(s) bắt đầu tại max(0,s-a_i)?

**Gợi ý giải:** Người hiện tại nhận `t`, lớp trước có tổng `s-t`. Giá trị lớn nhất của `t` là `min(a_i,s)`, cho chỉ số nguồn nhỏ nhất tương ứng. Mọi số lượng giữa hai cận đều hợp lệ.

### Câu 3: Theo quy ước P[t] cộng old[0..t), tổng old[L..R] là gì?

**Gợi ý giải:** `P[R+1]-P[L]`. Cần thêm `1` ở đầu phải để bao gồm `old[R]`.

### Câu 4: Vì sao cần cộng MOD trước khi lấy dư của hiệu hai prefix?

**Gợi ý giải:** Prefix đã lấy modulo không còn tăng theo chỉ số. Hiệu có thể âm dù số cách thật không âm. Khi cả hai số đã chuẩn hóa, cộng một `MOD` đủ đưa hiệu về miền không âm trước phép lấy dư.

### Câu 5: Trong điều kiện u>v, có dùng suffix[v] không?

**Gợi ý giải:** Không. `suffix[v]` có cả nguồn `u=v`. Bất đẳng thức nghiêm ngặt dùng `suffix[v+1]`.

### Câu 6: Sau swap có luôn phải xóa next không?

**Gợi ý giải:** Không nếu mọi ô sẽ được gán lại trước khi đọc, như mã bài phân phối. Nếu dùng cộng dồn hoặc chỉ ghi một phần, cần quản lý những ô còn dữ liệu cũ theo hợp đồng thật của mã.

### Câu 7: Có thể lấy hiệu hai prefix min để tìm min đoạn không?

**Gợi ý giải:** Không. Phép lấy nhỏ nhất làm mất thông tin và không có phép trừ tương ứng để loại phần đầu. Một tiền tố cực trị có thể hữu ích cho truy vấn tiền tố, nhưng không cho công thức hiệu tổng đoạn.

### Câu 8: Hàm quan hệ kề nhau có đếm hoán vị mà mỗi số chỉ xuất hiện một lần không?

**Gợi ý giải:** Không. Trạng thái chỉ giữ giá trị cuối, cho phép lặp ở vị trí không kề nhau. Điều kiện dùng mỗi giá trị một lần cần thông tin khác; tối ưu prefix/suffix không bù được phần trạng thái bị thiếu.