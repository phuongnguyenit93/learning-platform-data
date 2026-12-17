# Thiết kế quy hoạch động trên đoạn và thứ tự tăng độ dài

Nhiều bài toán yêu cầu xử lý một dãy mà thứ tự các phần tử phải được giữ: ghép các khối kề nhau, đặt ngoặc cho một biểu thức hoặc tìm một cấu trúc tốt nhất bên trong một đoạn liên tiếp.

Nếu một lời giải trên đoạn có thể được phân rã thành những lời giải trên các đoạn ngắn hơn, ta có thể dùng **quy hoạch động trên đoạn**. Trạng thái thường có hai đầu mút, còn thứ tự tính dựa vào độ dài để các bài toán con luôn được giải trước.

Phần khó không nằm ở việc viết hai hoặc ba vòng lặp. Cần xác định:

- Một trạng thái của đoạn giữ thông tin gì.
- Quyết định nào tách lời giải thành các đoạn con độc lập.
- Chi phí nào đã được tính trong đoạn con và chi phí nào chỉ xuất hiện ở bước kết hợp.
- Thứ tự nào bảo đảm mọi giá trị được đọc đều đã có nghĩa.

Bài học dùng bài ghép các khối kề nhau với chi phí nhỏ nhất để triển khai đầy đủ các bước đó, rồi đối chiếu với một dạng xét hai đầu đoạn.

## 1. Khi nào nên nghĩ tới trạng thái theo đoạn?

Các dấu hiệu đáng cân nhắc gồm:

- Đầu vào có thứ tự và thao tác phải tôn trọng thứ tự đó.
- Một đối tượng trung gian luôn đại diện cho một đoạn liên tiếp ban đầu.
- Quyết định đầu tiên hoặc cuối cùng chia đoạn thành những phần nhỏ hơn.
- Các đoạn con giống nhau xuất hiện trong nhiều cách phân chia.
- Đề cần tối ưu một cấu trúc lồng nhau như cây ghép, cặp ngoặc hoặc cặp đầu mút.

Ví dụ, nếu chỉ được ghép hai khối đang kề nhau, mỗi khối mới luôn gồm một đoạn liên tiếp của dãy gốc. Hai đầu mút của đoạn đủ để nhận diện phần dữ liệu mà khối đó chứa.

Ngược lại, không phải mọi bài có truy vấn `[l,r]` đều cần DP trên đoạn. Nếu mỗi truy vấn chỉ hỏi tổng, có thể tiền tố đã đủ. Nếu bài cho cập nhật và truy vấn, cần phân tích cấu trúc thao tác thay vì tự động điền một bảng mọi đoạn.

DP trên đoạn và một cấu trúc cây lưu đoạn cũng không phải cùng một kỹ thuật. Ở đây ta đang tối ưu các cách xử lý của từng đoạn qua các trạng thái chồng lặp.

## 2. Bài toán mẫu: ghép các khối kề nhau

Có `n` khối xếp theo hàng, kích thước lần lượt là:

\[
a_0,a_1,\ldots,a_{n-1}.
\]

Mỗi thao tác chọn **hai khối đang kề nhau** để ghép:

- Chi phí là tổng kích thước hai khối.
- Hai khối được thay bằng một khối có kích thước bằng tổng ấy.
- Vị trí tương đối của các khối còn lại được giữ nguyên.

Thực hiện cho tới khi còn đúng một khối. Hãy tìm tổng chi phí nhỏ nhất.

### Giới hạn

- `1 ≤ n ≤ 400`.
- `0 ≤ a_i ≤ 10^9`.
- Mỗi lần chỉ ghép hai khối.
- Không được hoán vị các khối trước hoặc trong quá trình ghép.

### Đầu vào và đầu ra

Dòng đầu chứa `n`. Dòng tiếp theo chứa `n` kích thước. In tổng chi phí nhỏ nhất.

```text
Input
4
4 1 3 2

Output
20
```

Một cách đạt `20`:

1. Ghép `1` và `3`, trả `4`, dãy thành `[4,4,2]`.
2. Ghép khối giữa với `2`, trả `6`, dãy thành `[4,6]`.
3. Ghép hai khối còn lại, trả `10`.

Tổng là `4+6+10=20`.

Cũng có một cách khác: ghép hai khối đầu, ghép hai khối cuối rồi ghép hai kết quả, chi phí `5+5+10=20`. Đề chỉ cần giá trị nhỏ nhất, không yêu cầu một thứ tự ghép duy nhất.

## 3. Vì sao không dùng luôn tham lam với heap?

Nếu được ghép hai khối bất kỳ, một bài toán quen thuộc cho phép liên tục lấy hai khối nhỏ nhất. Nhưng ràng buộc kề nhau thay đổi tập thao tác hợp lệ.

Hai khối nhỏ nhất toàn dãy có thể không kề nhau, nên không được chọn chung ở bước đó.

Ngay cả quy tắc sửa thành “mỗi lần ghép cặp kề nhau có tổng nhỏ nhất” cũng không luôn tối ưu.

Xét:

\[
[6,4,4,6].
\]

Cặp giữa có tổng nhỏ nhất là `8`. Ghép nó trước:

```text
[6,4,4,6] -> [6,8,6] -> [14,6] -> [20]
Chi phi:       8          14        20
```

Tổng là `42`; chọn cặp còn lại ở bước thứ hai cũng cho cùng tổng này.

Trong khi đó:

```text
[6,4,4,6] -> [10,4,6] -> [10,10] -> [20]
Chi phi:       10           10         20
```

Tổng là `40`.

Thao tác rẻ nhất trước mắt có thể khiến một khối phải chịu thêm chi phí ở các lần ghép sau. Ta cần xét những cấu trúc chia đoạn khác nhau thay vì cam kết một cặp theo tiêu chí chưa được chứng minh.

## 4. Định nghĩa trạng thái đủ để kết hợp

Dùng đoạn đóng `[l,r]`, với `0≤l≤r<n`.

Đặt:

\[
DP[l][r]=\text{chi phí nhỏ nhất để ghép toàn bộ các khối gốc }l..r\text{ thành một khối}.
\]

Trạng thái không lưu chi tiết trình tự đã ghép. Điều này được phép vì sau khi đoạn đã thành một khối:

- Kích thước khối bằng tổng các `a_i` trong đoạn.
- Nó vẫn nằm đúng giữa các phần trước và sau đoạn.
- Các lần ghép tiếp theo không phụ thuộc cách nội bộ đoạn đã được ghép.

Vì vậy, để dùng một đoạn làm khối con, chỉ cần chi phí tối ưu tạo nó và kích thước tổng của nó. Kích thước tổng được suy từ hai đầu mút và dữ liệu gốc, không cần thêm một chiều DP.

### Trường hợp cơ sở

Một khối đã là một khối, không cần thao tác:

\[
DP[i][i]=0.
\]

Không đặt cơ sở bằng `a_i`. Đó là kích thước khối, không phải chi phí đã trả để xử lý một khối riêng lẻ.

Trong bài mẫu có `n≥1`, các trạng thái đều là đoạn không rỗng. Công thức bên dưới không cần đọc đoạn rỗng.

## 5. Nhìn thao tác cuối để tìm công thức chuyển

Xét một cách ghép hoàn chỉnh của đoạn `[l,r]` có ít nhất hai khối gốc.

Ngay trước thao tác cuối, đoạn phải gồm đúng hai khối đang kề nhau. Vì mọi khối trung gian đại diện một đoạn liên tiếp gốc, có một điểm chia `k` sao cho:

- Khối trái chứa đúng đoạn `[l,k]`.
- Khối phải chứa đúng đoạn `[k+1,r]`.
- `l≤k<r`.

Gọi:

\[
S(l,r)=\sum_{i=l}^{r}a_i.
\]

Chi phí lần ghép cuối là `S(l,r)`, không phụ thuộc vị trí chia. Chi phí toàn bộ gồm:

1. Chi phí tạo khối trái.
2. Chi phí tạo khối phải.
3. Chi phí ghép hai khối ấy.

Do đó:

\[
DP[l][r]
=\min_{l\le k<r}
\left(DP[l][k]+DP[k+1][r]+S(l,r)\right).
\]

### Vì sao xét thao tác cuối thuận lợi?

Nếu xét thao tác đầu, sau một lần ghép độ dài dãy và chỉ số các khối hiện tại thay đổi. Ta phải mô tả trạng thái còn lại phức tạp hơn nếu bám vào toàn dãy đã biến đổi.

Xét thao tác cuối giữ nguyên một đoạn gốc và chia nó thành hai đoạn gốc. Hai đầu mút cùng một điểm chia mô tả rõ mọi khả năng cần thử.

Đây là một cách thiết kế thường dùng: nếu khó mô tả điều gì xảy ra tiếp theo, thử hỏi ngay trước bước hoàn thành, cấu trúc bắt buộc có dạng gì.

## 6. Chứng minh công thức bằng hai chiều

### Mọi phương án đều không rẻ hơn vế phải

Lấy một phương án ghép bất kỳ của `[l,r]`. Thao tác cuối xác định một `k` như trên.

- Phần việc trong `[l,k]` có chi phí ít nhất `DP[l][k]`.
- Phần việc trong `[k+1,r]` có chi phí ít nhất `DP[k+1][r]`.
- Lần ghép cuối trả đúng `S(l,r)`.

Vì vậy phương án có chi phí không nhỏ hơn ứng viên của điểm chia đó, và không nhỏ hơn giá trị nhỏ nhất trên mọi `k`.

Các thao tác của hai đoạn con có thể xen kẽ trong một phương án gốc, nhưng không ảnh hưởng tính hợp lệ hoặc chi phí nội bộ của nhau. Trước bước cuối, chưa có thao tác nào trộn hai phía qua ranh giới cuối cùng.

### Mỗi ứng viên đều dựng được thành phương án hợp lệ

Chọn một `k`. Ghép tối ưu toàn bộ đoạn trái thành một khối, ghép tối ưu toàn bộ đoạn phải thành một khối, rồi ghép hai kết quả.

Hai khối kết quả kề nhau vì hai đoạn con liền nhau và không có khối ngoài nào nằm giữa chúng. Tổng chi phí đúng bằng biểu thức ứng viên.

Vậy giá trị nhỏ nhất trên các điểm chia vừa là cận dưới, vừa đạt được. Công thức đúng.

### Vì sao các đoạn con phải tối ưu?

Nếu một phía dùng cách ghép chưa tối ưu, thay bằng cách rẻ hơn không đổi kích thước hoặc vị trí của khối kết quả. Lần ghép cuối và phía còn lại không bị ảnh hưởng, nhưng tổng chi phí giảm.

Đó là tính chất cho phép một số `DP[l][r]` đại diện mọi cách xử lý nội bộ đoạn.

## 7. Tính tổng đoạn trong O(1) bằng tiền tố

Tạo:

\[
prefix[0]=0,
\qquad prefix[i+1]=prefix[i]+a_i.
\]

Khi đó:

\[
S(l,r)=prefix[r+1]-prefix[l].
\]

Tốn `O(n)` để tạo tiền tố, mỗi tổng đoạn tốn `O(1)`.

Không tính lại tổng bằng một vòng duyệt bên trong mỗi lần thử `k`. Khi có ba vòng theo độ dài, đầu trái và điểm chia, thêm một vòng tính tổng có thể làm chi phí tăng tới `O(n^4)` theo cách cài đó.

Nếu không dùng tiền tố nhưng tính tổng đúng một lần cho mỗi đoạn ở ngoài vòng `k`, riêng phần tính tổng có tổng chi phí `O(n^3)`, nên toàn bộ vẫn có cận `O(n^3)`. Tuy nhiên, tiền tố làm công việc mỗi đoạn rõ ràng hơn và tránh quét lặp không cần thiết.

Độ phức tạp phụ thuộc vị trí thực sự của thao tác, không chỉ việc chương trình có gọi một hàm tên `sum` hay không.

## 8. Vì sao phải tính theo độ dài tăng dần?

Đoạn cha `[l,r]` có độ dài:

\[
len=r-l+1.
\]

Với mọi `l≤k<r`, hai đoạn con có độ dài:

\[
k-l+1\quad\text{và}\quad r-k,
\]

đều nằm trong `1..len-1`.

Do đó nếu đã tính mọi đoạn ngắn hơn `len`, tất cả phụ thuộc của một đoạn dài `len` đều sẵn sàng.

Thứ tự trực tiếp là:

```text
khởi tạo mọi đoạn độ dài 1
với len từ 2 tới n:
    với left sao cho đoạn dài len còn nằm trong mảng:
        right = left + len - 1
        thử mọi điểm chia left <= k < right
```

Đây là một thứ tự tô-pô của đồ thị phụ thuộc trạng thái: mọi cạnh phụ thuộc đi từ độ dài nhỏ tới độ dài lớn.

### Vì sao hai vòng đầu mút tăng dần có thể sai?

Nếu duyệt `left=0,1,...` và bên trong duyệt `right` tăng, khi tính `DP[0][3]` có thể cần `DP[1][3]`. Hàng `left=1` chưa được xử lý.

Nếu bảng mặc định toàn số `0`, chương trình có thể đọc `0` này như một chi phí đã tối ưu. Lỗi không nhất thiết gây truy cập ngoài mảng, nhưng làm đáp án nhỏ giả tạo.

Thứ tự khác vẫn có thể đúng nếu được chứng minh. Chẳng hạn duyệt `left` giảm, và với mỗi `left` duyệt `right` tăng, cũng làm các trạng thái cần thiết có trước trong công thức đang xét.

Tăng độ dài là cách dễ đối chiếu với tính chất “mọi đoạn con ngắn hơn”. Nó không phải một mệnh lệnh áp dụng cho mọi bảng có hai chỉ số; phải dựa vào công thức phụ thuộc cụ thể.

## 9. Điền bảng cho ví dụ bằng từng lớp độ dài

Với `[4,1,3,2]`, các tổng tiền tố là `0,4,5,8,10`.

### Độ dài 1

Mọi chi phí bằng `0`.

### Độ dài 2

Mỗi đoạn chỉ có một điểm chia:

\[
DP[0][1]=5,\quad DP[1][2]=4,\quad DP[2][3]=5.
\]

### Độ dài 3

Với `[0,2]`, tổng kích thước bằng `8`:

- Chia tại `0`: `0+4+8=12`.
- Chia tại `1`: `5+0+8=13`.

Nên `DP[0][2]=12`.

Với `[1,3]`, tổng bằng `6`:

- Chia tại `1`: `0+5+6=11`.
- Chia tại `2`: `4+0+6=10`.

Nên `DP[1][3]=10`.

### Độ dài 4

Tổng cả đoạn bằng `10`:

| Điểm chia k | Đoạn trái | Đoạn phải | Ứng viên |
|---:|---|---|---:|
| 0 | `[0,0]` | `[1,3]` | `0+10+10=20` |
| 1 | `[0,1]` | `[2,3]` | `5+5+10=20` |
| 2 | `[0,2]` | `[3,3]` | `12+0+10=22` |

Đáp án là `20`.

Bảng tam giác trên cuối cùng:

| l \\ r | 0 | 1 | 2 | 3 |
|---:|---:|---:|---:|---:|
| 0 | 0 | 5 | 12 | 20 |
| 1 | — | 0 | 4 | 10 |
| 2 | — | — | 0 | 5 |
| 3 | — | — | — | 0 |

Dấu gạch chỉ các ô ngoài miền `l≤r` không được công thức dùng. Chúng không phải các chi phí âm hoặc các trạng thái cần tối ưu.

## 10. Chương trình C++17 đầy đủ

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
    vector<long long> prefix(n + 1, 0);
    for (int i = 0; i < n; ++i) {
        cin >> a[i];
        prefix[i + 1] = prefix[i] + a[i];
    }

    const long long INF = 4000000000000000000LL;
    vector<vector<long long>> dp(n, vector<long long>(n, 0));

    for (int len = 2; len <= n; ++len) {
        for (int left = 0; left + len <= n; ++left) {
            int right = left + len - 1;
            long long segmentSum = prefix[right + 1] - prefix[left];
            long long best = INF;

            for (int split = left; split < right; ++split) {
                long long candidate = dp[left][split]
                                    + dp[split + 1][right]
                                    + segmentSum;
                best = min(best, candidate);
            }

            dp[left][right] = best;
        }
    }

    cout << dp[0][n - 1] << '\n';
    return 0;
}
```

Chương trình dựa trên giới hạn `n≥1`. Với `n=1`, không vòng chuyển nào chạy và ô đường chéo `0` được in.

Nếu một đề khác cho phép `n=0`, cần định nghĩa ý nghĩa đầu ra và xử lý riêng trước truy cập `dp[0][n-1]`. Không coi việc dùng vector làm chỉ số âm hoặc truy cập một bảng rỗng trở nên hợp lệ.

### Khởi tạo ô dài hơn 1

Mảng ban đầu toàn `0` thuận tiện cho cơ sở đường chéo. Mỗi đoạn dài hơn `1` được tính lại từ `best=INF`.

Nếu chỉ dùng:

```cpp
dp[left][right] = min(dp[left][right], candidate);
```

trên ô vẫn bằng `0`, các ứng viên chi phí không âm không thể làm nó tăng. Chương trình sẽ giữ một chi phí `0` giả. Phải đặt giá trị ban đầu của phép lấy nhỏ nhất phù hợp hoặc dùng biến `best` riêng như mã chính.

### Giới hạn số

Gọi tổng kích thước toàn dãy là `S`, có:

\[
S\le400\cdot10^9=4\cdot10^{11}.
\]

Mỗi thao tác ghép có chi phí không vượt `S`, và có `n-1` thao tác. Mọi phương án có tổng chi phí không vượt:

\[
(n-1)S\le399\cdot4\cdot10^{11}
=159600000000000.
\]

Cả tiền tố lẫn chi phí DP cần `long long`. `INF` trong mã lớn hơn mọi chi phí hợp lệ và nằm trong miền của kiểu.

Mọi đoạn con đều ghép được. Theo thứ tự độ dài, các ô nguồn đã có giá trị hữu hạn trước khi được dùng; `INF` không tham gia như một nghiệm con. Với bài có trạng thái bất khả thi, phải kiểm tra nguồn hợp lệ trước phép cộng.

## 11. Phân tích O(n³) bằng số điểm chia

Có `n-len+1` đoạn độ dài `len`. Mỗi đoạn thử `len-1` điểm chia.

Tổng số ứng viên là:

\[
\sum_{len=2}^{n}(n-len+1)(len-1)
=\frac{n(n-1)(n+1)}6.
\]

Mỗi ứng viên chỉ cần đọc hai ô DP, cộng với tổng đoạn đã biết và so sánh. Vì vậy thời gian là:

\[
O(n^3).
\]

Với `n=400`, số ứng viên đúng bằng `10666600`. Đây là số lần xét điểm chia theo mã, không phải số lệnh máy hoặc kết quả đo thời gian.

Bộ nhớ gồm:

- Bảng `n·n` giá trị: `O(n²)`.
- Dữ liệu và tiền tố: `O(n)`.

Riêng bảng `400·400` số 64 bit dùng khoảng `1,28` triệu byte, chưa tính quản lý vector và dữ liệu khác.

### Không thể giảm còn hai đường chéo một cách tùy ý

Một đoạn dài `len` có thể cần những đoạn con dài từ `1` tới `len-1`, tùy điểm chia. Nó không chỉ phụ thuộc độ dài `len-1`.

Do đó, việc duyệt theo độ dài không tự cho phép chỉ giữ lớp hiện tại và lớp trước như một số DP tuần tự. Muốn bỏ ô cũ phải chứng minh không còn trạng thái tương lai cần đọc nó.

### Khi n lớn hơn nhiều

Nếu `n` lên tới hàng nghìn hoặc hàng chục nghìn, `O(n³)` có thể không còn phù hợp. Có các tối ưu giảm số điểm chia trong những lớp bài có tính chất bổ sung, nhưng phải chứng minh điều kiện của tối ưu đó.

Không thu hẹp khoảng `k` chỉ vì điểm chia tốt nhất trên vài ví dụ trông có vẻ tăng dần. Bài hiện tại xây dựng công thức nền và kiểm tra theo giới hạn `n≤400`, chưa áp dụng một tối ưu cần giả thiết khác.

## 12. Lưu điểm chia để dựng lại cách ghép

Nếu đề cần in thao tác, lưu `cut[l][r]` là điểm chia tạo giá trị tốt nhất cho đoạn.

Trong vòng thử `split`, khi có cải thiện:

```cpp
if (candidate < best) {
    best = candidate;
    cut[left][right] = split;
}
```

Bảng `cut` cần được tạo theo kích thước `n·n`; các ô đoạn dài hơn `1` đều có ít nhất một ứng viên. Dùng so sánh `<` như trên giữ điểm chia đầu tiên khi hòa, đủ nếu đề cần một cách ghép bất kỳ.

Khôi phục bằng duyệt sau:

```text
restore(l,r):
    nếu l == r: trả về
    k = cut[l][r]
    restore(l,k)
    restore(k+1,r)
    ghi thao tác ghép khối đại diện [l,k] với khối đại diện [k+1,r]
```

Hai lời gọi con phải hoàn thành trước khi ghi thao tác cha. Khi đó hai đoạn con đã thành hai khối và chúng kề nhau, nên thao tác cha hợp lệ.

### Giữ chỉ số gốc khi mô tả thao tác

Bộ ba `(l,k,r)` mô tả ranh giới của các khối bằng vị trí trong dãy gốc. Nó không có nghĩa vị trí hiện tại của khối sau nhiều lần xóa vẫn là `l` hoặc `k`.

Nếu đề yêu cầu chỉ số của khối trong dãy đang thay đổi, cần một cách ánh xạ hoặc mô phỏng thêm theo đúng định dạng đề. Không in chỉ số gốc vào một giao thức đòi chỉ số hiện tại.

Cây khôi phục có `n` lá và `n-1` nút ghép. Duyệt cây tốn `O(n)` nếu mỗi nút chỉ ghi một bản mô tả hằng số. Bảng điểm chia dùng thêm `O(n²)` bộ nhớ; chiều sâu cây có thể tới `O(n)` nếu các điểm chia lệch, dù bảng DP được điền không đệ quy.

## 13. Một dạng khác: xét hai đầu của đoạn

Không phải DP trên đoạn nào cũng thử mọi điểm chia. Có những công thức chỉ bỏ hoặc ghép hai đầu.

Ví dụ tìm độ dài dãy con đối xứng dài nhất của chuỗi `s`. Đặt:

\[
L[l][r]=\text{độ dài dãy con đối xứng dài nhất trong }s[l..r].
\]

Cơ sở một ký tự:

\[
L[i][i]=1.
\]

Với đoạn dài ít nhất hai:

- Nếu `s[l]=s[r]`, có thể dùng hai ký tự đầu cuối; giá trị là `2+L[l+1][r-1]`.
- Nếu khác nhau, ít nhất một đầu không được dùng trong một dãy đối xứng; lấy `max(L[l+1][r],L[l][r-1])`.

Khi hai đầu bằng nhau và độ dài bằng `2`, phần giữa rỗng nên đóng góp `0`. Có thể viết rõ:

```text
nếu s[l] == s[r]:
    nếu len == 2: L[l][r] = 2
    ngược lại: L[l][r] = 2 + L[l+1][r-1]
ngược lại:
    L[l][r] = max(L[l+1][r], L[l][r-1])
```

Các nguồn có độ dài `len-1` hoặc `len-2`, nên thứ tự tăng độ dài vẫn đúng.

Nhưng mỗi trạng thái chỉ có số lựa chọn hằng số, không có vòng điểm chia. Tổng thời gian là `O(n²)`, khác với `O(n³)` của bài ghép khối.

Ví dụ này dùng **dãy con**: được bỏ ký tự nhưng giữ thứ tự. Nó không phải bài tìm một đoạn đối xứng liên tiếp. Tên trạng thái có hai đầu mút không xóa bỏ sự khác nhau giữa hai mục tiêu.

### Điều cần rút ra khi thiết kế

Hãy xác định cấu trúc quyết định:

- Tách thành hai đoạn liên tiếp ở mọi `k`.
- Xử lý hai đầu rồi đi vào phần trong.
- Bỏ một đầu.
- Chọn một đối tượng đặc biệt làm thao tác cuối.

Mỗi dạng có tập phụ thuộc và số lần chuyển khác nhau. Không gắn mặc định ba vòng lặp cho mọi bài trên đoạn.

## 14. Quy ước đoạn rỗng và hai đầu mút

Mã ghép khối dùng đoạn đóng `[l,r]`. Độ dài là `r-l+1`, và điểm chia thuộc `l..r-1`.

Nếu đổi sang đoạn nửa mở `[l,r)`, công thức phải đổi đồng bộ:

- Độ dài là `r-l`.
- Một khối có `r-l=1`.
- Chia thành `[l,k)` và `[k,r)` với `l<k<r`.
- Tổng đoạn là `prefix[r]-prefix[l]`.

Không dùng cơ sở của một quy ước với giới hạn vòng lặp của quy ước khác.

### Giá trị của đoạn rỗng phụ thuộc bài

- Với độ dài dãy con đối xứng, phần trong rỗng có giá trị `0`.
- Với bài ghép thành một khối, đoạn rỗng không đại diện một khối để đem ghép ở bước cuối.

Trong công thức ghép, giới hạn `l≤k<r` đảm bảo hai phía đều không rỗng. Nếu thử cả `k=r`, ta có thể đọc một đoạn ngoài miền và thậm chí tạo phụ thuộc vào chính đoạn cha.

Không thêm một giá trị cho đoạn rỗng chỉ để làm công thức trông ngắn hơn nếu nó làm thay đổi tập cấu trúc hợp lệ.

## 15. Những lỗi thường gặp và ca làm lộ lỗi

### Đặt DP đoạn một phần tử bằng kích thước

Mảng `[7]` phải có đáp án `0`, vì không thực hiện lần ghép nào. Đặt cơ sở bằng `7` sẽ tính phí cho một thao tác không tồn tại.

### Quên cộng chi phí bước cuối

Hai khối `[2,5]` phải có chi phí `7`. Nếu chỉ cộng hai trạng thái cơ sở, kết quả sẽ là `0`.

### Cộng tổng đoạn nhiều lần trong cùng một ứng viên

Chi phí `DP[l][k]` và `DP[k+1][r]` đã chứa mọi lần ghép nội bộ. Ở nút cha chỉ cộng đúng một lần `S(l,r)` cho lần ghép cuối.

Với `[1,2,3]`, đáp án là `9`: ghép `1+2=3`, rồi `3+3=6`, tổng `3+6`. Đây là ca nhỏ để lần theo từng khoản đã tính.

### Dùng điểm chia tạo một phía rỗng

Vòng `split<=right` sai với công thức đoạn đóng. Có thể truy cập `DP[right+1][right]` và không còn hai bài toán con ngắn hơn.

### Đọc các ô chưa tính vì thứ tự đầu mút

Các ca từ độ dài `3` hoặc `4` bắt đầu yêu cầu đoạn phải không nằm trên đường chéo. Theo dõi một ứng viên cần `DP[l+1][r]` để kiểm tra lớp đó đã hoàn thành chưa.

### Mọi ô ban đầu bằng 0 và không đặt lại best

Phép lấy nhỏ nhất trên chi phí dương sẽ giữ nguyên `0`. Hai khối có tổng dương là ca làm lộ ngay lỗi này.

### Bỏ sót đoạn chạm cuối mảng

Điều kiện `left+len<n` thay vì `<=n` làm mất đoạn kết thúc tại `n-1`. Đoạn toàn mảng ở `len=n` cũng không được tính.

### Dùng tham lam khi vẫn có ràng buộc kề nhau

Ca `[6,4,4,6]` phân biệt đáp án tối ưu `40` với cách ghép cặp kề rẻ nhất cho `42`.

### Dùng int cho tổng và chi phí

Hai khối cùng kích thước `10^9` còn cho chi phí `2000000000`, nhưng ba khối như vậy có chi phí tối ưu `5000000000`, đã vượt số nguyên có dấu 32 bit. Đừng chỉ thử trường hợp hai phần tử rồi kết luận kiểu đủ lớn.

## 16. Ca đối chiếu và bộ vét cạn nhỏ

Mỗi hàng là một trường hợp độc lập.

| Kích thước khối | Chi phí nhỏ nhất | Điều cần kiểm tra |
|---|---:|---|
| `[7]` | 0 | Cơ sở một khối |
| `[0]` | 0 | Một khối kích thước 0 |
| `[2,5]` | 7 | Một lần ghép cuối |
| `[0,0,0]` | 0 | Chi phí 0 là đáp án hợp lệ |
| `[1,2,3]` | 9 | Hai lựa chọn cho ba khối |
| `[1,100,1]` | 203 | Kề nhau làm hai khối nhỏ ở hai đầu không ghép trước được |
| `[1,1,1,1]` | 8 | Cấu trúc ghép cân bằng |
| `[4,1,3,2]` | 20 | Nhiều điểm chia cùng tối ưu |
| `[6,4,4,6]` | 40 | Bác bỏ tham lam ghép cặp kề nhỏ nhất |
| `[1000000000,1000000000,1000000000]` | 5000000000 | Chi phí cần 64 bit |

Với ba khối `a,b,c`, có đúng hai cấu trúc chia cuối, nên đáp án có công thức đối chiếu nhanh:

\[
a+b+c+\min(a+b,b+c).
\]

Không dùng công thức đó cho bốn khối trở lên mà không phân tích các cấu trúc thêm.

### Vét cạn trực tiếp theo thao tác

Với `n` nhỏ, chẳng hạn `n≤8`, có thể viết một bộ đối chiếu khác với cách điền bảng:

```text
brute(currentBlocks):
    nếu chỉ còn một khối: trả 0
    best = vô cực
    với mỗi cặp vị trí kề nhau j và j+1:
        merged = tổng hai khối
        tạo dãy mới bằng cách thay cặp đó với merged
        candidate = merged + brute(dãy mới)
        cập nhật best
    trả best
```

Cách này thử các chuỗi thao tác hợp lệ trên dãy hiện tại, có thể tăng rất nhanh nên chỉ dùng dữ liệu nhỏ. Không thử mọi cặp bất kỳ, vì như vậy bộ đối chiếu đã bỏ mất ràng buộc kề nhau của đề.

Nên sinh nhiều số `0`, nhiều giá trị bằng nhau, một giá trị rất lớn ở giữa và các kích thước lẻ. Khi thấy khác biệt, giữ đầu vào nhỏ cùng bảng theo độ dài để tìm ứng viên đầu tiên sai.

Các ca và cách đối chiếu trong bài được trình bày để kiểm tra bằng lập luận hoặc tự chạy khi luyện tập. Bài không khẳng định đã chạy mã, đo thời gian hay nhận một verdict AC từ hệ thống chấm.

## 17. Tính chất có thể dùng để kiểm tra thêm

### Đảo ngược dãy giữ đáp án

Một trình tự ghép hợp lệ có thể được phản chiếu sang dãy đảo ngược, giữ các cặp kề tương ứng và chi phí từng lần ghép. Do đó đáp án của dãy và dãy đảo bằng nhau.

Tính chất này không nói mọi hoán vị giữ đáp án. Ràng buộc kề nhau vẫn phụ thuộc thứ tự.

### Nhân kích thước với cùng hệ số không âm

Nếu nhân mọi `a_i` với một hệ số nguyên không âm và các giá trị còn nằm trong giới hạn kiểm tra, chi phí của mỗi cấu trúc ghép cũng được nhân cùng hệ số. Giá trị nhỏ nhất vì thế được nhân theo.

Đặc biệt, dãy toàn `0` luôn có chi phí `0`.

### Cận của chi phí

Với `n≥2`, thao tác cuối luôn trả tổng kích thước `S`, nên:

\[
S\le OPT\le(n-1)S.
\]

Hai bất đẳng thức là điều kiện cần, không đủ để chứng minh một kết quả đúng. Với `n=1`, chi phí bằng `0`, không áp dụng cận dưới `S` nếu `S>0`.

### Kiểm tra nghiệm ghép nếu có lưu cut

- Có đúng `n-1` thao tác.
- Mỗi thao tác ghép hai khối đang kề nhau.
- Mỗi khối đại diện một đoạn liên tiếp gốc.
- Khối cuối chứa toàn bộ dãy.
- Tổng chi phí của các thao tác bằng `DP[0][n-1]`.

Chỉ kiểm tra tổng kích thước cuối bằng `S` chưa đủ: nhiều cách ghép sai ràng buộc hoặc không tối ưu vẫn có cùng tổng kích thước cuối.

## 18. Câu hỏi tự kiểm tra

### Câu 1: Vì sao trạng thái chỉ cần hai đầu mút, không cần lưu hình dạng cây ghép bên trong?

**Gợi ý giải:** Sau khi đoạn đã thành một khối, các bước ngoài chỉ cần vị trí liên tiếp và tổng kích thước của nó. Cách nội bộ đã ghép chỉ ảnh hưởng phần chi phí, và DP giữ giá trị nhỏ nhất của phần đó.

### Câu 2: Vì sao phải cộng S(l,r) trong mọi ứng viên điểm chia?

**Gợi ý giải:** Đó là chi phí ghép cuối cùng hai khối con thành khối của toàn đoạn. Hai ô con chỉ trả tiền tạo từng khối con, chưa trả thao tác nối chúng.

### Câu 3: Điểm chia k có được bằng r không?

**Gợi ý giải:** Không với công thức đoạn đóng. Cần `l≤k<r` để `[l,k]` và `[k+1,r]` đều không rỗng và đều ngắn hơn đoạn cha.

### Câu 4: Tại sao tăng độ dài là một thứ tự tính đúng?

**Gợi ý giải:** Mọi điểm chia tạo hai đoạn con có độ dài nhỏ hơn độ dài cha. Khi bắt đầu lớp `len`, mọi nguồn cần dùng đã thuộc các lớp hoàn thành trước đó.

### Câu 5: Có hai chỉ số đoạn thì thời gian luôn O(n²) không?

**Gợi ý giải:** Không. Có `O(n²)` trạng thái, nhưng mỗi trạng thái ghép khối còn thử `O(n)` điểm chia. Tổng là `O(n³)`. Với công thức chỉ xét vài chuyển ở hai đầu, thời gian mới có thể là `O(n²)`.

### Câu 6: Vì sao không tự giữ chỉ hai lớp độ dài để giảm bộ nhớ?

**Gợi ý giải:** Một đoạn có thể cần các đoạn con với nhiều độ dài khác nhau từ `1` tới `len-1`, không chỉ lớp ngay trước. Bỏ lớp cũ có thể làm mất giá trị còn cần ở một điểm chia tương lai.

### Câu 7: Ca [6,4,4,6] nói gì về quy tắc ghép cặp kề nhỏ nhất?

**Gợi ý giải:** Nó cho chi phí `42`, trong khi ghép từng cặp ngoài rồi ghép hai kết quả cho `40`. Đây là phản ví dụ hợp lệ, nên quy tắc tham lam đó không giải đúng toàn bộ bài kề nhau.

### Câu 8: Khi cần in thao tác ghép, vì sao khôi phục con trước cha?

**Gợi ý giải:** Hai đoạn con phải đã trở thành hai khối trước khi có thể ghép chúng ở thao tác cha. Duyệt sau giữ đúng thứ tự phụ thuộc này và tạo một trình tự thao tác hợp lệ.