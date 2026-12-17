# Thiết kế DP xác suất và kỳ vọng theo trạng thái

Trong lập trình thi đấu, nhiều quá trình ngẫu nhiên có quá nhiều lịch sử để liệt kê: tung nhiều đồng xu có xác suất khác nhau, thu thập các loại vật phẩm, hoặc di chuyển cho đến khi chạm đích. Quy hoạch động (DP) gom những lịch sử có cùng tương lai vào một **trạng thái**, rồi tính xác suất hoặc kỳ vọng trên các trạng thái đó.

Điểm khó không nằm ở phép nhân số thực. Điểm khó là trả lời đúng ba câu hỏi:

1. Trạng thái có giữ đủ thông tin để quyết định tương lai không?
2. Đại lượng cần lưu là xác suất của một sự kiện hay số bước/chi phí kỳ vọng?
3. Quan hệ chuyển có thứ tự tính được, có tự lặp, hay tạo thành chu trình nhiều trạng thái?

Bài này thuộc phần **Tổ hợp và xác suất**, tập trung vào cách thiết kế, cài đặt và kiểm thử DP trong giới hạn thời gian, bộ nhớ của hệ thống chấm tự động.

## 1. Kiến thức cần có và mục tiêu

Nên biết trước:

- Xác suất có điều kiện, các biến cố loại trừ nhau.
- Kỳ vọng của biến ngẫu nhiên rời rạc.
- DP cơ bản, mảng một chiều và thứ tự cập nhật.
- Độ phức tạp thời gian, bộ nhớ và kiểu số thực trong C++.

Sau bài học, bạn cần có khả năng:

- Nén lịch sử thành một trạng thái đủ thông tin.
- Viết công thức xác suất bằng quy tắc xác suất toàn phần.
- Viết công thức kỳ vọng bằng cách xét bước đầu tiên.
- Xử lý phép chuyển quay lại chính trạng thái hiện tại.
- Nhận ra khi nào DP thông thường không đủ và phải giải hệ phương trình.
- Kiểm tra biên, sai số và tính hợp lý của kết quả trước khi nộp bài.

## 2. Chọn trạng thái trước khi chọn công thức

### 2.1. Trạng thái phải mô tả được tương lai

Hai lịch sử được gom vào cùng trạng thái khi, từ thời điểm đó:

- Các hành động hoặc kết quả ngẫu nhiên tiếp theo có cùng phân phối.
- Điều kiện kết thúc giống nhau.
- Chi phí phát sinh trong tương lai tuân theo cùng quy luật.

Nói cách khác, khi đã biết trạng thái, các chi tiết bị bỏ đi của lịch sử không còn ảnh hưởng đến câu hỏi đang tính.

Ví dụ, đã tung lần lượt các đồng xu từ 1 đến i. Muốn tính số mặt ngửa, trạng thái (i, k) là đủ: đã xử lý i đồng và có k mặt ngửa. Thứ tự xuất hiện các mặt ngửa trước đó không thay đổi xác suất của đồng xu tiếp theo, nếu các lần tung độc lập.

Ngược lại, trong bài thu thập n loại vật phẩm:

- Nếu mỗi loại được chọn đều nhau, số loại đã có có thể đủ.
- Nếu xác suất của từng loại khác nhau, chỉ biết “đã có 3 loại” thường không đủ. Ba loại phổ biến và ba loại hiếm tạo ra tương lai khác nhau.
- Khi n nhỏ, một bitmask cho biết chính xác tập loại đã có thường là trạng thái phù hợp.

**Nguyên tắc:** chỉ loại bỏ một thông tin sau khi giải thích được vì sao nó không làm thay đổi các phép chuyển hoặc đáp án tương lai.

### 2.2. Cùng trạng thái nhưng khác ý nghĩa của DP

| Đại lượng lưu | Ý nghĩa | Điều kiện biên thường gặp |
|---|---|---|
| F[i][k] | Xác suất có k kết quả mong muốn sau i bước | F[0][0] = 1 |
| H[s] | Xác suất cuối cùng đạt đích tốt khi bắt đầu ở s | H[đích tốt] = 1, H[đích xấu] = 0 |
| E[s] | Chi phí hoặc số bước kỳ vọng còn lại từ s | E[trạng thái kết thúc] = 0 |

Đừng chỉ viết “dp[s] là đáp án ở trạng thái s”. Một định nghĩa tốt phải nói rõ:

- Đã thực hiện bao nhiêu bước hay còn phải thực hiện bao nhiêu bước?
- Đang xét xác suất hay kỳ vọng?
- Điều kiện nào đã được cố định?
- Chi phí của bước hiện tại đã được tính chưa?

Các câu trả lời này quyết định cả công thức lẫn thứ tự duyệt.

## 3. Hai nền tảng để lập công thức

Giả sử từ trạng thái s, bước tiếp theo chuyển sang t với xác suất P(s, t). Các khả năng của một bước phải bao phủ đầy đủ và không chồng lấn, nên:

~~~text
Σ_t P(s, t) = 1
~~~

Nếu có khả năng “không thay đổi gì”, đó cũng là một phép chuyển và không được bỏ quên.

### 3.1. Xác suất toàn phần

Nếu H[s] là xác suất cuối cùng đạt đích tốt khi bắt đầu tại s, ta xét bước đầu tiên:

~~~text
H[s] = Σ_t P(s, t) · H[t]
~~~

Tại đích tốt đặt H = 1; tại đích thất bại đặt H = 0. Công thức này phù hợp khi quá trình được dừng tại các đích đó.

Với DP phân phối theo từng bước, ta có thể đẩy khối lượng xác suất đi:

~~~text
F[bước + 1][t] += F[bước][s] · P(s, t)
~~~

Phải dùng cộng dồn vì nhiều trạng thái trước có thể cùng dẫn tới t. Chỉ được cộng trực tiếp xác suất của những trường hợp loại trừ nhau. Không cộng hai biến cố chồng lấn rồi coi đó là xác suất hợp của chúng.

### 3.2. Kỳ vọng toàn phần

Gọi E[s] là chi phí kỳ vọng còn lại từ s. Nếu khi chuyển từ s sang t ta trả chi phí c(s, t), thì:

~~~text
E[s] = Σ_t P(s, t) · (c(s, t) + E[t])
~~~

Nếu mỗi bước luôn có chi phí bằng 1:

~~~text
E[s] = 1 + Σ_t P(s, t) · E[t]
~~~

Số 1 là chi phí của bước vừa thực hiện, kể cả khi bước đó không giúp tiến gần đích. Không vừa cộng 1 ở ngoài vừa cộng thêm chi phí 1 trong từng nhánh.

Nếu chi phí của nhánh vẫn là ngẫu nhiên, có thể dùng chi phí kỳ vọng có điều kiện của nhánh ấy, với điều kiện trạng thái tiếp theo đã giữ đủ thông tin cần thiết.

### 3.3. Không lấy trung bình đều khi xác suất không đều

Nếu một bước có hai kết quả với xác suất 0,9 và 0,1, kỳ vọng phần tiếp theo là:

~~~text
0,9 · E[t1] + 0,1 · E[t2]
~~~

Nó không phải (E[t1] + E[t2]) / 2. Tương tự, kỳ vọng không phải giá trị xuất hiện nhiều nhất và cũng không bắt buộc là số nguyên.

## 4. Đồ thị trạng thái quyết định cách tính

Xem mỗi trạng thái là một đỉnh, mỗi phép chuyển có xác suất dương là một cạnh.

### Trường hợp A: Mỗi phép chuyển tiến theo một đại lượng

Ví dụ, số đồng xu đã xử lý luôn tăng, hoặc số phần tử còn lại luôn giảm. Có thể tính theo thứ tự bảo đảm các giá trị phụ thuộc đã có sẵn:

- DP xác suất sau i bước thường đi từ lớp i sang lớp i + 1.
- DP kỳ vọng còn lại thường đi từ trạng thái gần kết thúc về trạng thái xa hơn.
- Với đồ thị có hướng không chu trình, có thể dùng thứ tự topo phù hợp.

### Trường hợp B: Chỉ có cạnh tự lặp ngoài các cạnh tiến

Giả sử từ s:

- Xác suất q quay lại chính s.
- Các chuyển còn lại đi tới những trạng thái đã tính được.
- Mỗi lần thử tốn một bước.

Khi đó:

~~~text
E[s] = 1 + q · E[s] + Σ_{t khác s} P(s, t) · E[t]

E[s] = (1 + Σ_{t khác s} P(s, t) · E[t]) / (1 - q)
~~~

Chỉ áp dụng khi q < 1 và phần kỳ vọng phía sau hữu hạn.

Chia cho 1 - q đã tính cả các lần thử thất bại. Không được xóa nhánh tự lặp rồi chuẩn hóa xác suất mà vẫn chỉ tính chi phí một bước.

### Trường hợp C: Có chu trình giữa nhiều trạng thái

Nếu A phụ thuộc B và B lại phụ thuộc A, đệ quy có nhớ thông thường không giải được vấn đề chỉ bằng cách đánh dấu “đã thăm”.

Ta có thể cần:

- Biến đổi công thức dựa trên cấu trúc riêng của bài.
- Gom các thành phần liên thông mạnh và xử lý quan hệ bên trong.
- Giải hệ phương trình tuyến tính nếu số trạng thái đủ nhỏ.

Không áp dụng công thức loại tự lặp cho cả một chu trình nhiều đỉnh như thể đó là một cạnh quay về chính nó.

## 5. Ví dụ 1: Xác suất có đúng K mặt ngửa

### 5.1. Đề bài

Có N đồng xu độc lập. Đồng xu thứ i có xác suất ra mặt ngửa là p_i. Mỗi đồng được tung đúng một lần. Tính xác suất có đúng K mặt ngửa.

Giả sử:

~~~text
1 ≤ N ≤ 3000
0 ≤ K ≤ N
0 ≤ p_i ≤ 1
~~~

Đầu vào gồm N, K và N xác suất dạng số thập phân. Đầu ra là xác suất cần tìm.

Không thể liệt kê 2^N chuỗi kết quả. Nhưng số lịch sử có cùng số mặt ngửa có thể gom lại.

### 5.2. Trạng thái và chuyển

Đặt:

~~~text
F[i][k] = xác suất có đúng k mặt ngửa sau i đồng đầu tiên
~~~

Điều kiện ban đầu:

~~~text
F[0][0] = 1
F[0][k] = 0 với k > 0
~~~

Để sau i đồng có k mặt ngửa, có hai trường hợp loại trừ nhau:

1. Trước đó có k mặt ngửa, đồng i ra sấp.
2. Trước đó có k - 1 mặt ngửa, đồng i ra ngửa.

Do độc lập:

~~~text
F[i][k] = F[i - 1][k] · (1 - p_i)
        + F[i - 1][k - 1] · p_i
~~~

Quy ước trạng thái có số mặt ngửa ngoài miền hợp lệ có xác suất bằng 0.

Đáp án là F[N][K]. Không nhân thêm số tổ hợp: DP đã cộng xác suất của tất cả lịch sử dẫn đến cùng số mặt ngửa.

### 5.3. Ví dụ bằng tay

Với ba đồng xu công bằng, phân phối cuối là:

| Số mặt ngửa | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| Xác suất | 0,125 | 0,375 | 0,375 | 0,125 |

Với K = 2, đáp án là 0,375.

~~~text
Input
3 2
0.5 0.5 0.5

Output
0.375000000000
~~~

### 5.4. Nén xuống một chiều

F[i] chỉ phụ thuộc F[i - 1], nên có thể dùng một mảng dp[k].

Phải cập nhật k từ lớn xuống nhỏ. Khi tính dp[k], ta cần dp[k - 1] của lớp cũ. Nếu duyệt tăng, dp[k - 1] có thể đã chứa kết quả sau khi tung đồng hiện tại, khiến cùng một đồng bị sử dụng nhiều lần.

Không cần lưu các trạng thái k > K vì số mặt ngửa không thể giảm về K ở những bước sau.

~~~cpp
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int N, K;
    cin >> N >> K;

    vector<long double> dp(K + 1, 0.0L);
    dp[0] = 1.0L;

    for (int i = 1; i <= N; ++i) {
        long double p;
        cin >> p;

        for (int k = min(i, K); k >= 1; --k) {
            dp[k] = dp[k] * (1.0L - p) + dp[k - 1] * p;
        }
        dp[0] *= 1.0L - p;
    }

    cout << fixed << setprecision(12) << dp[K] << '\n';
    return 0;
}
~~~

Độ phức tạp:

- Thời gian O(NK), tối đa khoảng 9 triệu lượt cập nhật theo giới hạn trên.
- Bộ nhớ O(K).
- Không có đệ quy nên không có rủi ro tràn ngăn xếp.

**Bất biến khi cài đặt:** sau khi xử lý đồng thứ i, dp[k] là xác suất có đúng k mặt ngửa trong i đồng đầu tiên, với 0 ≤ k ≤ K.

## 6. Ví dụ 2: Kỳ vọng số lần tung để đến đúng đích

### 6.1. Đề bài

Bạn bắt đầu ở vị trí 0, cần đến đúng vị trí N.

Mỗi lượt tung một xúc xắc đều có các giá trị từ 1 đến M:

- Nếu đang ở i và i + d ≤ N, chuyển tới i + d.
- Nếu i + d > N, vẫn đứng ở i.
- Khi đến N thì dừng ngay.

Tính số lần tung kỳ vọng.

Giả sử:

~~~text
0 ≤ N ≤ 200000
1 ≤ M ≤ 6
~~~

Mỗi lần tung độc lập và vẫn được tính là một lượt kể cả khi vượt đích.

### 6.2. Vì sao có thể dùng trạng thái vị trí?

Khi biết vị trí i, các lần tung trước đó không ảnh hưởng tới phân phối lần tung tiếp theo. Điều kiện dừng chỉ phụ thuộc vị trí. Vì vậy:

~~~text
E[i] = số lần tung kỳ vọng còn lại khi đang ở i
E[N] = 0
~~~

Tất cả các phép chuyển có tiến triển đều đi tới vị trí lớn hơn. Có thể tính i từ N - 1 xuống 0 nếu xử lý được phép đứng yên.

### 6.3. Tách nhánh đứng yên

Đặt:

~~~text
r = min(M, N - i)
~~~

Có r kết quả hợp lệ, tương ứng chuyển tới i + 1, ..., i + r. Có M - r kết quả vượt đích và quay lại i.

~~~text
E[i] = 1
     + (E[i + 1] + ... + E[i + r]) / M
     + (M - r) / M · E[i]
~~~

Chuyển phần tự lặp sang trái:

~~~text
E[i] = (M + E[i + 1] + ... + E[i + r]) / r
~~~

Với i < N, r luôn ít nhất là 1 nên mẫu không bằng 0.

Kỳ vọng hữu hạn: tại mọi vị trí chưa kết thúc, xác suất tiến lên ít nhất là 1/M. Thời gian kỳ vọng để có một lần tiến không vượt quá M, và cần nhiều nhất N lần tiến. Do đó E[0] ≤ N · M.

### 6.4. Đối chiếu ví dụ

Với N = 2, M = 2:

~~~text
E[2] = 0
E[1] = (2 + E[2]) / 1 = 2
E[0] = (2 + E[1] + E[2]) / 2 = 2
~~~

Tại vị trí 1, tung được 2 không kết thúc quá trình, vì bị vượt đích. Đây là chi tiết làm xuất hiện E[1] ở hai phía của phương trình ban đầu.

~~~text
Input
2 2

Output
2.000000000000
~~~

### 6.5. Cài đặt C++17

~~~cpp
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int N, M;
    cin >> N >> M;

    vector<long double> E(N + 1, 0.0L);
    E[N] = 0.0L;

    for (int i = N - 1; i >= 0; --i) {
        int r = min(M, N - i);
        long double sumNext = 0.0L;

        for (int d = 1; d <= r; ++d) {
            sumNext += E[i + d];
        }

        E[i] = (static_cast<long double>(M) + sumNext) / r;
    }

    cout << fixed << setprecision(12) << E[0] << '\n';
    return 0;
}
~~~

Độ phức tạp thời gian O(NM), bộ nhớ O(N). Với M ≤ 6, số phép cộng không quá khoảng 1,2 triệu.

Nếu M cũng rất lớn, không nên giữ nguyên nhận xét “gần tuyến tính”. Khi đó có thể duy trì tổng của đoạn E[i + 1 ... min(N, i + M)] bằng cửa sổ trượt để giảm thời gian xuống O(N). Chỉ nên tối ưu sau khi đã có công thức đúng và đã đối chiếu ràng buộc.

## 7. Từ đếm số lượng sang bitmask: thu thập vật phẩm

Xét bài rút độc lập một trong n loại vật phẩm; mỗi lượt rút tốn một đơn vị thời gian và có thể rút lại loại đã có. Cần thu thập đủ tất cả các loại.

### 7.1. Các loại xuất hiện đều nhau

Đặt E[k] là số lượt kỳ vọng còn lại khi đã có k loại khác nhau.

~~~text
E[n] = 0

E[k] = 1
     + k/n · E[k]
     + (n-k)/n · E[k+1]
~~~

Suy ra:

~~~text
E[k] = n/(n-k) + E[k+1]
E[0] = n · (1 + 1/2 + ... + 1/n)
~~~

Mỗi lần tăng từ k lên k + 1 cần trung bình n/(n-k) lượt. Khi còn thiếu một loại, xác suất thành công mỗi lượt chỉ là 1/n, nên riêng giai đoạn cuối đã tốn kỳ vọng n lượt.

Công thức trên dựa vào tính đối xứng: mọi tập có k loại đều có cùng xác suất rút được loại mới.

### 7.2. Các loại có xác suất khác nhau

Giả sử loại j có xác suất p_j, với tổng các p_j bằng 1. Khi đó cần biết tập loại đã thu thập.

Đặt:

~~~text
E[mask] = số lượt kỳ vọng còn lại từ tập loại mask
E[full_mask] = 0

q(mask) = tổng p_j của những loại đã có trong mask
~~~

Phân tích một lượt:

~~~text
E[mask] = 1
        + q(mask) · E[mask]
        + Σ_{j chưa có} p_j · E[mask ∪ {j}]
~~~

Vì vậy:

~~~text
E[mask] =
    (1 + Σ_{j chưa có} p_j · E[mask ∪ {j}])
    / (1 - q(mask))
~~~

Các trạng thái kế tiếp có nhiều bit bật hơn. Có thể tính theo số bit bật giảm dần. Với cách xét từng loại ở mỗi mask, thời gian là O(n · 2^n), bộ nhớ O(2^n).

Đối với số thực, nên tính mẫu bằng tổng p_j của các loại chưa có, thay vì lấy 1 trừ tổng của các loại đã có khi hai số rất gần nhau.

Nếu một loại bắt buộc phải thu thập có p_j = 0, không thể hoàn thành từ trạng thái còn thiếu loại đó. Không được thay mẫu bằng một epsilon nhỏ để tạo ra một đáp án hữu hạn giả.

**Bài học thiết kế:** trạng thái ít chiều hơn không luôn tốt hơn. Nén quá mức làm mất thông tin là một lời giải sai, dù chạy nhanh.

## 8. Chu trình nhiều trạng thái: một hệ phương trình nhỏ

Giả sử A, B là hai trạng thái chưa kết thúc, T là trạng thái kết thúc:

- Từ A: xác suất 1/2 chuyển tới B, xác suất 1/2 tới T.
- Từ B: xác suất 1/4 chuyển tới A, xác suất 3/4 tới T.
- Mỗi chuyển tốn một bước.

Ta có:

~~~text
E[T] = 0
E[A] = 1 + (1/2) · E[B]
E[B] = 1 + (1/4) · E[A]
~~~

Thế phương trình thứ hai vào thứ nhất:

~~~text
E[A] = 3/2 + (1/8) · E[A]

E[A] = 12/7
E[B] = 10/7
~~~

Ở đây không tồn tại thứ tự duyệt A trước B hoặc B trước A để dùng trực tiếp giá trị đã tính. Nhưng chỉ có hai ẩn nên giải được bằng đại số.

Tổng quát, với m trạng thái chưa kết thúc:

~~~text
E[s] - Σ_{t chưa kết thúc} P(s, t) · E[t]
    = chi phí kỳ vọng của bước đầu từ s
~~~

Dạng ma trận là:

~~~text
(I - Q) · E = b
~~~

Trong đó Q chứa xác suất chuyển giữa các trạng thái chưa kết thúc; b chứa chi phí kỳ vọng của một bước. Khử Gauss trực tiếp thường tốn O(m^3) thời gian và O(m^2) bộ nhớ, vì vậy không phù hợp với hàng trăm nghìn trạng thái.

Trước khi chọn cách này, phải kiểm tra khả năng kết thúc và cấu trúc hệ. Lặp công thức nhiều lần đến khi “có vẻ ổn” không tự động cho một thuật toán đúng: cần điều kiện hội tụ, tiêu chuẩn dừng và phân tích sai số.

## 9. Phân biệt kết thúc chắc chắn với kỳ vọng hữu hạn

Trong bài tính số bước đến đích, cần biết thời điểm đến đích có tồn tại với xác suất 1 không.

Ví dụ, từ trạng thái đầu có xác suất dương đi vào một trạng thái không bao giờ tới đích. Nếu tính số bước chờ đến đích, thời gian đó là vô hạn trên nhánh ấy, nên kỳ vọng không hữu hạn.

Với mô hình **hữu hạn trạng thái**, nếu từ trạng thái đầu quá trình đến tập kết thúc với xác suất 1, kỳ vọng số bước đến đó là hữu hạn. Với không gian trạng thái vô hạn, kết thúc với xác suất 1 chưa đủ để suy ra kỳ vọng hữu hạn.

Khi đọc đề, cần phân biệt:

- Kỳ vọng thời gian đến đích, không điều kiện.
- Kỳ vọng thời gian đến đích, với điều kiện cuối cùng có đến đích.
- Kỳ vọng chi phí tích lũy cho đến khi quá trình dừng theo một quy tắc khác.

Đây là những đại lượng khác nhau. Không được loại các nhánh thất bại rồi tính trung bình trên phần còn lại nếu đề không yêu cầu kỳ vọng có điều kiện.

Riêng bài tính xác suất đạt đích, một trạng thái không bao giờ đạt đích có thể mang đáp án 0. Điều này không có nghĩa kỳ vọng thời gian đến đích ở đó cũng bằng 0.

## 10. Số thực và biểu diễn đáp án

### 10.1. Chọn kiểu dữ liệu

- double thường đủ cho nhiều bài có sai số cho phép khoảng 10^-6 hoặc 10^-9.
- long double có thể giảm sai số tích lũy, nhưng độ chính xác thực tế phụ thuộc nền tảng biên dịch.
- Không dùng float cho những DP có nhiều bước hoặc có phép chia cho xác suất nhỏ.
- Khi chia hai số nguyên để tạo xác suất, cần ép kiểu trước khi chia. Chẳng hạn 1.0L / n thay vì 1 / n.

Kỳ vọng có thể lớn hơn rất nhiều so với số trạng thái. Một lần thành công xác suất p rất nhỏ có thời gian chờ trung bình 1/p.

### 10.2. Sai số tuyệt đối và tương đối

Một cách kiểm tra thường gặp có dạng:

~~~text
|kết quả - giá trị chuẩn| ≤ eps_abs + eps_rel · |giá trị chuẩn|
~~~

Nhưng phải đọc đúng điều kiện của đề và checker. In nhiều chữ số không cứu được một công thức sai hoặc một quá trình tính mất chính xác.

Không tự động chuẩn hóa toàn bộ mảng xác suất sau mỗi bước để tổng bằng 1. Nếu DP đang cắt bỏ các trạng thái k > K, tổng phần còn giữ có thể nhỏ hơn 1 một cách hoàn toàn đúng.

Cũng không nên dùng phép chặn vào [0, 1] để che một kết quả sai rõ rệt. Chỉ xử lý các sai lệch rất nhỏ do làm tròn khi đã hiểu nguyên nhân.

### 10.3. Khi đề yêu cầu modulo

Một số bài yêu cầu xác suất hoặc kỳ vọng dưới dạng số modulo một số nguyên tố. Khi ấy phép chia được thay bằng nhân nghịch đảo modular, nếu mẫu khả nghịch theo modulo.

Đây là định dạng đại số do đề quy định, không phải cách xuất số thực. Không tự chuyển một bài có yêu cầu sai số sang modulo, và không dùng nghịch đảo modular để lờ đi trường hợp kỳ vọng thực sự vô hạn hoặc mẫu không khả nghịch.

## 11. Tự tạo ca kiểm thử

### 11.1. DP đồng xu

| Dữ kiện | Đáp án cần có | Lỗi dễ phát hiện |
|---|---:|---|
| N = 1, K = 0, p_1 = 0,3 | 0,7 | Quên xác suất mặt sấp |
| N = 1, K = 1, p_1 = 0,3 | 0,3 | Sai trạng thái ban đầu |
| N = 3, K = 2, p = [1, 0, 1] | 1 | Xử lý sai xác suất 0 hoặc 1 |
| N = 3, K = 2, mọi p_i = 0,5 | 0,375 | Cộng thiếu đường đi hoặc nhân thừa tổ hợp |
| N = 2, K = 0, p = [0,2; 0,7] | 0,24 | Quên cập nhật dp[0] |

Nếu tính đầy đủ k = 0 ... N, tổng xác suất cuối phải xấp xỉ 1. Nếu chỉ giữ đến K < N, tổng ấy chỉ biểu diễn xác suất có không quá K mặt ngửa, nên không nhất thiết bằng 1.

Với N nhỏ, có thể viết một chương trình đối chiếu bằng cách liệt kê tất cả 2^N kết quả, nhân xác suất các nhánh rồi cộng những nhánh có đúng K mặt ngửa. Đây là cách kiểm tra độc lập với công thức DP.

### 11.2. DP kỳ vọng xúc xắc

| N | M | Đáp án | Ý nghĩa |
|---:|---:|---:|---|
| 0 | 6 | 0 | Đã ở đích, không tung thêm |
| 5 | 1 | 5 | Quá trình hoàn toàn xác định |
| 1 | 6 | 6 | Chỉ giá trị 1 đưa tới đích |
| 2 | 2 | 2 | Có tự lặp ở sát đích |
| 3 | 2 | 3 | Kiểm tra nhiều lớp phụ thuộc |

Có thể mô phỏng ngẫu nhiên nhiều lượt để kiểm tra xu hướng, nhưng kết quả mô phỏng không phải đáp án chuẩn tuyệt đối. Nếu biến cố hiếm, mô phỏng ít lần có thể đánh giá kỳ vọng rất sai.

### 11.3. Những bất biến hữu ích

- Mỗi trạng thái có tổng xác suất chuyển xấp xỉ 1.
- Xác suất hữu hạn phải nằm trong [0, 1], ngoại trừ sai số làm tròn rất nhỏ.
- Kỳ vọng số bước không âm.
- Trạng thái kết thúc có kỳ vọng còn lại bằng 0.
- Trạng thái không thể tới được không tự sinh ra khối lượng xác suất.
- Sau khi nén bộ nhớ, thứ tự cập nhật vẫn phải bảo toàn ý nghĩa lớp cũ/lớp mới.

Không dùng tính đơn điệu như một bất biến chung cho mọi bài kỳ vọng. Chỉ kiểm tra nó khi cấu trúc riêng của bài bảo đảm điều đó.

## 12. Đọc kết quả chấm để khoanh vùng lỗi

| Kết quả | Những điểm nên kiểm tra trước |
|---|---|
| Wrong Answer | Ý nghĩa trạng thái, điều kiện kết thúc, nhánh tự lặp, cập nhật cùng lớp, ép kiểu khi chia |
| Time Limit Exceeded | Số trạng thái nhân số chuyển; có đang dùng O(NM) khi cả N và M đều lớn không |
| Memory Limit Exceeded | Có lưu mọi lớp dù chỉ cần lớp trước không; có cấp ma trận cho quá nhiều trạng thái không |
| Runtime Error | Chỉ số k - 1, i + d, kích thước bitmask, đệ quy trên chu trình |
| Đáp án nan hoặc inf ngoài dự kiến | Mẫu bằng 0, kỳ vọng không hữu hạn, tràn số hoặc giá trị chưa khởi tạo |

Một lời giải qua ví dụ mẫu chưa chứng minh được công thức đúng. Khi bị sai, nên quay lại phương trình từ bước đầu tiên, thay vì chỉ tăng số chữ số sau dấu phẩy.

## 13. Quy trình thiết kế dùng được trong phòng thi

1. **Xác định đúng đại lượng.** Xác suất kết thúc ở đâu, phân phối sau bao nhiêu bước, hay chi phí kỳ vọng còn lại?
2. **Viết trạng thái bằng một câu đầy đủ.** Nêu thông tin đã biết và thông tin được phép bỏ.
3. **Liệt kê toàn bộ kết quả của một bước.** Ghi xác suất, trạng thái sau chuyển và chi phí; đừng quên đứng yên.
4. **Đặt điều kiện biên.** Đích tốt, đích xấu, trạng thái bắt đầu, trạng thái không hợp lệ.
5. **Viết phương trình trước vòng lặp.** Dùng xác suất toàn phần hoặc kỳ vọng toàn phần.
6. **Phân loại phụ thuộc.** Có thứ tự tiến, có tự lặp, hay có chu trình nhiều trạng thái?
7. **Ước lượng tài nguyên.** Số trạng thái × số chuyển; số ô nhớ × kích thước kiểu dữ liệu.
8. **Chọn biểu diễn số.** Số thực hay modulo theo đúng yêu cầu đề.
9. **Tạo ca nhỏ có đáp án tính tay.** Thêm trường hợp xác suất 0, 1 và trường hợp không thể kết thúc nếu đề cho phép.
10. **Đọc phản hồi hệ thống chấm có mục tiêu.** Sửa mô hình trước, tối ưu và điều chỉnh số học sau.

## 14. Bài tập tự luyện

### Bài A: Ít nhất K mặt ngửa

Giữ nguyên mô hình đồng xu độc lập ở ví dụ 1, nhưng tính xác suất có ít nhất K mặt ngửa.

Gợi ý: có thể tính toàn bộ phân phối rồi cộng phần đuôi, hoặc lấy 1 trừ xác suất có ít hơn K mặt ngửa. Nếu đáp án rất nhỏ, cân nhắc việc trừ hai số gần nhau.

### Bài B: Được phép vượt đích

Sửa ví dụ 2: nếu vị trí mới lớn hơn hoặc bằng N thì kết thúc ngay. Viết lại phương trình và chỉ rõ vì sao không còn nhánh tự lặp do vượt đích.

### Bài C: Hai loại vật phẩm không đều

Có hai loại vật phẩm. Mỗi lượt nhận loại thứ nhất với xác suất 1/4 và loại thứ hai với xác suất 3/4, độc lập giữa các lượt. Bắt đầu chưa có loại nào, cần có đủ hai loại. Tính kỳ vọng số lượt.

Trước khi xem phần đối chiếu, hãy viết trạng thái bitmask và xử lý các lượt rút trùng.

### Tự đối chiếu

- **Bài A:** đáp án là tổng F[N][k] với k từ K đến N; K = 0 cho đáp án 1. Nếu dùng phần bù, chỉ cần giữ các trạng thái từ 0 đến K - 1.
- **Bài B:** đặt E[j] = 0 khi j ≥ N; khi i < N, E[i] = 1 + (Σ từ d = 1 đến M của E[i + d]) / M. Tất cả nhánh đều tiến hoặc kết thúc.
- **Bài C:** chỉ còn thiếu loại thứ nhất thì kỳ vọng là 4; chỉ còn thiếu loại thứ hai thì kỳ vọng là 4/3. Từ tập rỗng, lượt đầu luôn thu được một loại, nên E[rỗng] = 1 + (1/4) · (4/3) + (3/4) · 4 = 13/3.

## Kết luận

DP xác suất theo dõi khối lượng xác suất của các trường hợp; DP kỳ vọng theo dõi chi phí trung bình còn lại. Cả hai cùng bắt đầu từ một trạng thái đủ thông tin và phân tích đúng một bước ngẫu nhiên.

Trong thực hành thi đấu, hãy luôn kiểm tra bốn điểm: **định nghĩa trạng thái, điều kiện biên, cấu trúc chu trình và độ phức tạp**. Với phép chuyển tự lặp, giải phương trình trước khi cài đặt. Với chu trình nhiều trạng thái, đừng nhầm đệ quy có nhớ với lời giải của một hệ phương trình.

