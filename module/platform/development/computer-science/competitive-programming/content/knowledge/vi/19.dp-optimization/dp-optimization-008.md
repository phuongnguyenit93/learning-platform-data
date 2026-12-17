# Tối ưu theo tham số phạt và tìm kiếm giá trị điều chỉnh

Một số bài quy hoạch động có thể giải nhanh nếu không giới hạn số lần thực hiện một quyết định, nhưng chậm đi nhiều khi phải dùng đúng K lần. Chiều số lượng tạo thêm một hệ số K trong thời gian và đôi khi cả bộ nhớ.

Tối ưu theo tham số phạt thay ràng buộc số lượng bằng một khoản điều chỉnh cho mỗi lựa chọn. Với một mức điều chỉnh cố định, ta giải bài toán dễ hơn, đồng thời ghi nhận số lượng mà phương án tối ưu sử dụng. Sau đó tìm kiếm mức điều chỉnh phù hợp để khôi phục giá trị tối ưu cho đúng K.

Kỹ thuật thường được gọi là Lagrangian relaxation, Aliens trick hoặc WQS binary search. Phần quan trọng không chỉ là số lượng thay đổi đơn điệu. Còn cần một tính chất của giá trị tối ưu theo số lượng để bảo đảm đáp án khôi phục là chính xác.

Bài học dùng bài chọn đúng K cặp kề nhau không dùng chung vị trí. Trường hợp này có thể chứng minh đầy đủ tính lõm rời rạc, xây DP có phạt tuyến tính và tìm kiếm trên tham số nguyên bằng C++17.

## 1. Quy ước dấu dùng trong bài

Trước hết cố định mục tiêu **tối đa hóa**.

Gọi:

```text
F(k) = phần thưởng lớn nhất của một phương án hợp lệ có đúng k lựa chọn.
```

Ta muốn F(K). Với tham số lambda, đặt:

```text
G(lambda) = max theo mọi số lượng k hợp lệ của:
            F(k) - lambda × k.
```

Mỗi lựa chọn bị trừ lambda:

- Lambda dương làm việc chọn thêm trở nên đắt hơn.
- Lambda âm là khoản thưởng thêm cho mỗi lựa chọn.
- Lambda bằng 0 là tối ưu phần thưởng gốc, không giới hạn số lượng.

Một lời giải cho mức lambda cần trả cả:

```text
score: điểm đã điều chỉnh lớn nhất.
count: số lựa chọn tạo điểm ấy.
```

Trong suốt bài, khi nhiều phương án có cùng score, ta ưu tiên **count lớn hơn**. Tìm kiếm và cách khôi phục sẽ dùng đúng quy tắc này.

Cách thêm phạt để bỏ một chiều số lượng, rồi tìm kiếm trên lambda, được giới thiệu trong [USACO Guide: Lagrangian Relaxation](https://usaco.guide/adv/lagrange?lang=cpp). Các công thức dưới đây phát triển theo quy ước tối đa hóa và trừ phạt đã nêu.

## 2. Vì sao chiều số lượng có thể biến mất?

Nếu chỉ cho phép đúng k lựa chọn, một trạng thái thường cần lưu chỉ số đã xử lý và số lượng đã chọn. Sau khi gắn một mức phạt cố định, không cần thử riêng từng số lượng trong một chiều mảng; số lượng được phản ánh vào điểm đã điều chỉnh.

Lời giải ở mỗi trạng thái giữ cặp `(score, count)` tốt nhất theo thứ tự:

```text
Score lớn hơn được ưu tiên.
Nếu score bằng nhau, count lớn hơn được ưu tiên.
```

Count vẫn được lưu, nhưng là thông tin đi kèm phương án tốt nhất, không phải một miền chỉ số có K ô cho mỗi trạng thái.

Điều này chỉ có ích khi bài có phạt thực sự dễ hơn. Nếu bỏ chiều số lượng mà phần chuyển vẫn xét quá nhiều nguồn, có thể còn cần tối ưu bên trong bằng cấu trúc dữ liệu, convex hull trick hoặc cách khác đã được chứng minh cho công thức mới.

## 3. Bài toán mẫu: chọn đúng K cặp kề nhau

### Đề bài

Có n vị trí xếp thành một hàng, đánh số từ 1 đến n. Với mỗi i từ 1 đến n - 1, cặp kề nhau `(i, i + 1)` có phần thưởng `reward[i]`.

Chọn đúng K cặp sao cho không có hai cặp dùng chung một vị trí. Tìm tổng phần thưởng lớn nhất.

Ràng buộc:

```text
1 ≤ n ≤ 100000
0 ≤ K ≤ floor(n / 2)
0 ≤ reward[i] ≤ 10^9
```

Đầu vào:

```text
n K
reward[1] reward[2] ... reward[n - 1]
```

Khi n bằng 1, không có số phần thưởng nào cần đọc. Đầu ra là một số nguyên. Với K bằng 0, đáp án bằng 0.

Ví dụ:

```text
Input
6 3
1 100 1 100 1

Output
3
```

Để chọn ba cặp không dùng chung vị trí, phải chọn `(1,2)`, `(3,4)`, `(5,6)`, mỗi cặp thưởng 1. Tổng bằng 3.

Nếu chỉ chọn hai cặp, có thể lấy `(2,3)` và `(4,5)`, được tổng 200. Điều đó cho thấy yêu cầu đúng K khác yêu cầu không quá K, dù mọi phần thưởng đều không âm.

### Mô hình đồ thị

Các vị trí là đỉnh của một đường đi; mỗi cặp kề là một cạnh có trọng số. Tập cạnh không chung đầu mút gọi là một matching. Bài yêu cầu matching có đúng K cạnh và tổng trọng số lớn nhất.

Thuật ngữ này sẽ được dùng để chứng minh tính lõm, nhưng DP vẫn có thể viết trực tiếp theo các vị trí trong hàng.

## 4. DP trực tiếp có chiều K

Đặt:

```text
D[i][k] = phần thưởng lớn nhất khi chỉ dùng i vị trí đầu,
          chọn đúng k cặp không dùng chung vị trí.
```

Vị trí i có hai khả năng:

1. Không ghép với vị trí i - 1: lấy D[i - 1][k].
2. Ghép `(i - 1, i)`: phần trước chỉ được dùng i - 2 vị trí và k - 1 cặp.

Công thức khi chỉ số hợp lệ:

```text
D[i][k] = max(D[i - 1][k],
              D[i - 2][k - 1] + reward[i - 1]).
```

Cơ sở có D[0][0] bằng D[1][0] bằng 0. Các số lượng không thể chọn phải có dấu hiệu không khả thi, không được khởi tạo bằng 0 rồi coi như một phương án thật.

Lời giải này có thời gian O(nK). Có thể cuộn lớp theo i, nhưng số lượng vẫn tạo một hệ số K trong thời gian. Với n bằng 100000 và K lớn, cần hướng khác.

## 5. DP sau khi gắn phạt

Với lambda cố định, mỗi cặp i có điểm mới:

```text
reward[i] - lambda.
```

Không còn ràng buộc số cặp. Đặt best[i] là cặp điểm và số lượng tốt nhất khi chỉ dùng i vị trí đầu.

Khởi tạo:

```text
best[0] = (0, 0).
best[1] = (0, 0).
```

Với i từ 2:

```text
skip = best[i - 1].

take.score = best[i - 2].score + reward[i - 1] - lambda.
take.count = best[i - 2].count + 1.

best[i] = phương án tốt hơn giữa skip và take.
```

Tập rỗng luôn hợp lệ cho bài có phạt. Những điểm âm không bắt buộc được giữ nếu bỏ mọi cặp cho score bằng 0 tốt hơn. Khi lambda âm, các phần thưởng điều chỉnh có thể rất lớn và phương án có nhiều cặp có thể được ưu tiên.

Một lần giải có phạt dùng O(n) thời gian và O(1) bộ nhớ DP ngoài mảng phần thưởng. Count được cộng khi chọn cặp, rồi so sánh khi hòa score.

Quy tắc so sánh cặp được áp dụng ở mọi trạng thái, không chỉ tại đáp án cuối. Với cùng phần hậu tố có thể ghép, phương án score cao hơn vẫn tốt hơn; khi score bằng nhau, count cao hơn vẫn tạo count cao hơn sau cùng một quyết định. Vì vậy việc giữ một cặp tốt nhất ở mỗi trạng thái đúng theo mục tiêu hai mức này.

## 6. Chứng minh số lượng giảm khi mức phạt tăng

Xét hai mức `lambda_1 < lambda_2`. Một phương án tối ưu ở mức thứ nhất có phần thưởng thật V1 và số cặp c1. Một phương án tối ưu ở mức thứ hai có V2, c2.

Tính tối ưu cho hai bất đẳng thức:

```text
V1 - lambda_1 × c1 ≥ V2 - lambda_1 × c2.
V2 - lambda_2 × c2 ≥ V1 - lambda_2 × c1.
```

Cộng lại:

```text
(lambda_2 - lambda_1) × (c1 - c2) ≥ 0.
```

Vì hiệu lambda dương, suy ra:

```text
c1 ≥ c2.
```

Như vậy số lựa chọn tối ưu không tăng khi phạt tăng. Lập luận này không cần F có tính lõm; nó chỉ dùng việc mỗi mức được giải tối ưu trên cùng tập phương án.

Quy tắc hòa xác định rõ c(lambda) tại một mức có nhiều số lượng cùng tối ưu. Nó quyết định chính xác điểm biên mà tìm kiếm trả về. Không trộn quy tắc ưu tiên nhiều với công thức tìm kiếm được chứng minh cho ưu tiên ít.

## 7. Đơn điệu chưa đủ để lấy lại F(K)

Từ định nghĩa G, với mọi lambda:

```text
G(lambda) ≥ F(K) - lambda × K.
```

Do đó:

```text
G(lambda) + lambda × K ≥ F(K).
```

Biểu thức hoàn nguyên luôn là một cận trên cho bài tối đa hóa, nhưng chưa chắc bằng đáp án. Muốn bằng, K phải là một số lượng đạt tối ưu của bài có phạt tại lambda đó, dù lời giải có thể trả số lượng khác do hòa.

### Phản ví dụ khi thiếu tính lõm

Giả sử các số lượng 0, 1, 2 đều khả thi, với:

```text
F(0) = 0.
F(1) = 1.
F(2) = 4.
```

K bằng 1. Khi lambda nhỏ hơn 2, số lượng 2 tốt hơn số lượng 1. Khi lambda lớn hơn 2, số lượng 0 tốt hơn số lượng 1. Tại lambda bằng 2:

```text
F(0) - 2 × 0 = 0.
F(1) - 2 × 1 = -1.
F(2) - 2 × 2 = 0.
```

Số lượng 1 không tối ưu ở bất kỳ mức phạt nào. Với quy tắc ưu tiên nhiều, số lượng nhảy từ 2 xuống 0 khi qua ngưỡng 2. Hoàn nguyên tại 2 cho `0 + 2 × 1 = 2`, trong khi F(1) thật bằng 1.

Một chương trình vẫn có thể tìm kiếm nhị phân rất ổn định trên số lượng đơn điệu mà trả sai giá trị đúng K. Cần chứng minh tính chất làm khoảng trống này biến mất.

## 8. Tính lõm rời rạc và lợi ích biên

Với mục tiêu tối đa hóa, một điều kiện đủ quan trọng là F lõm rời rạc trên mọi số lượng nguyên từ 0 đến q, trong đó q là số lượng tối đa khả thi:

```text
F(k) - F(k - 1) ≥ F(k + 1) - F(k).
```

Đặt lợi ích biên:

```text
Delta(k) = F(k) - F(k - 1), với 1 ≤ k ≤ q.
```

Tính lõm nghĩa là:

```text
Delta(1) ≥ Delta(2) ≥ ... ≥ Delta(q).
```

F không bắt buộc tăng. Delta có thể âm: yêu cầu thêm một cặp có thể buộc bỏ các cặp rất có giá trị. Tính lõm chỉ yêu cầu các lợi ích biên không tăng dần.

Với bài có phạt:

```text
[F(k) - lambda × k] - [F(k - 1) - lambda × (k - 1)]
    = Delta(k) - lambda.
```

Dãy lợi ích biên này cũng không tăng. Giá trị điều chỉnh vì vậy tăng khi biên dương, có thể hòa khi biên bằng 0, rồi giảm khi biên âm.

Khi ưu tiên số lượng lớn hơn ở mọi giá trị hòa, count tối ưu là số các Delta(k) không nhỏ hơn lambda. Vì vậy:

```text
c(lambda) ≥ K  khi và chỉ khi  lambda ≤ Delta(K).
```

Nếu F nguyên, mọi Delta cũng nguyên. Mức lambda nguyên lớn nhất thỏa c(lambda) ít nhất K chính là Delta(K).

Tại mức ấy, K là một số lượng tối ưu, dù c(lambda) có thể lớn hơn K nếu nhiều lợi ích biên bằng nhau. Do đó:

```text
F(K) = G(lambda*) + lambda* × K,
lambda* = mức nguyên lớn nhất thỏa c(lambda*) ≥ K.
```

Vai trò của tính lõm, quy tắc chọn số lượng lớn hơn và phép hoàn nguyên theo K được phân tích ở phần hình học của [USACO Guide: Lagrangian Relaxation](https://usaco.guide/adv/lagrange?lang=cpp).

## 9. Vì sao bài matching có tính lõm?

Cần chứng minh:

```text
2F(k) ≥ F(k - 1) + F(k + 1).
```

Lấy hai matching tối ưu A, B có số cạnh lần lượt k - 1 và k + 1. Xét những cạnh chỉ thuộc đúng một trong hai matching; các cạnh chung để nguyên.

Vì mỗi đỉnh có tối đa một cạnh của A và một cạnh của B, những cạnh khác nhau tách thành các đường xen kẽ cạnh A, cạnh B. Trên đồ thị đường đi không có chu trình. Trong mỗi thành phần, số cạnh của B và A chênh nhau nhiều nhất 1.

Tổng cộng B nhiều hơn A hai cạnh. Vì vậy tồn tại một thành phần có nhiều hơn một cạnh B so với A. Đổi quyền sở hữu toàn bộ cạnh trong thành phần ấy giữa A và B:

```text
A nhận thêm đúng một cạnh về số lượng, trở thành A' có k cạnh.
B mất đúng một cạnh về số lượng, trở thành B' có k cạnh.
```

Do các cạnh trong thành phần xen kẽ và tách khỏi những thành phần khác, cả hai tập sau đổi vẫn là matching hợp lệ. Tổng phần thưởng của hai tập không đổi:

```text
value(A') + value(B') = F(k - 1) + F(k + 1).
```

Mỗi matching k cạnh có phần thưởng không vượt F(k), nên tổng bên trái không vượt 2F(k). Suy ra bất đẳng thức lõm cần chứng minh.

Mọi số lượng từ 0 đến `floor(n / 2)` đều khả thi, chẳng hạn lấy các cặp `(1,2)`, `(3,4)` và tiếp tục theo số lượng cần. Do đó không có lỗ hổng số lượng trong miền đang xét.

Chứng minh dựa vào cấu trúc matching và phép đổi thành phần xen kẽ. Không suy ra rằng mọi bài chọn các đoạn hoặc mọi DP có chiều K đều có cùng tính lõm.

## 10. Một lần giải có phạt trả đúng cặp thông tin nào?

Hàm solve(lambda) cần trả:

```text
score = G(lambda).
count = số cặp lớn nhất trong những matching đạt G(lambda).
```

Count không phải tổng số phương án, cũng không phải K bị ép vào lời giải. Nó là số cặp trong một matching được ưu tiên theo quy tắc hòa.

Khi ghép thêm một cặp, cộng đúng một lần phần thưởng trừ phạt và tăng count một. Khi bỏ vị trí cuối, giữ cả score và count của tiền tố tương ứng.

Một bộ so sánh rõ ràng:

```cpp
struct Result {
    long long score;
    int count;
};

Result better(Result a, Result b) {
    if (a.score != b.score) {
        return a.score > b.score ? a : b;
    }
    return a.count >= b.count ? a : b;
}
```

Không dùng số thực epsilon để sửa score thành `score + epsilon*count`. Cặp số nguyên thể hiện chính xác thứ tự ưu tiên và không làm sai điểm điều chỉnh thật.

Cũng không chỉ giữ score trong DP rồi suy count sau từ một đường truy vết tùy ý. Đường ấy có thể có ít cặp hơn trong một lần hòa, làm sai quy tắc biên đã được dùng để chứng minh tìm kiếm.

## 11. Chọn khoảng tìm kiếm có chứng minh

Gọi:

```text
q = floor(n / 2).
M = phần thưởng lớn nhất của một cạnh, hoặc 0 khi không có cạnh.
B = q × M.
```

Với mọi số lượng hợp lệ:

```text
0 ≤ F(k) ≤ B.
```

Chọn hai đầu:

```text
low = -B - 1.
high = B + 1.
```

### Ở đầu phạt lớn

Với lambda bằng B + 1, mọi phương án không rỗng có:

```text
F(k) - lambda*k ≤ B - (B + 1) < 0.
```

Tập rỗng có score 0, nên count tối ưu bằng 0. Với K dương, điều kiện count ít nhất K sai ở đầu này.

### Ở đầu thưởng lớn

Với lambda bằng -B - 1, mỗi cặp được cộng B + 1. Một matching q cạnh có score ít nhất `q(B + 1)` vì phần thưởng gốc không âm.

Mọi phương án có nhiều nhất q - 1 cạnh có score không vượt:

```text
B + (q - 1)(B + 1) = q(B + 1) - 1.
```

Do đó đầu này buộc chọn q cạnh. Mọi K trong 1..q đều được bao bởi hai mức.

B có thể bằng 0. Khi ấy khoảng `[-1, 1]` vẫn hợp lệ: mức -1 ưu tiên số lượng tối đa, mức 1 ưu tiên tập rỗng. Không lấy log của 0 hoặc tạo hai đầu trùng nhau.

K bằng 0 được xử lý trực tiếp, vì F(0) bằng 0 và không cần tìm Delta(0), một đại lượng không được định nghĩa.

## 12. Tìm mức phạt lớn nhất còn có đủ K lựa chọn

Theo quy tắc ưu tiên nhiều, vị từ:

```text
P(lambda) = solve(lambda).count ≥ K
```

đúng ở phía lambda nhỏ và sai ở phía lambda lớn.

Tìm giá trị nguyên lớn nhất làm P đúng:

```cpp
while (low < high) {
    long long mid = low + (high - low + 1) / 2;
    if (solve(mid).count >= targetCount) {
        low = mid;
    } else {
        high = mid - 1;
    }
}
```

Dùng trung điểm làm tròn lên để tránh vòng lặp đứng yên khi low và high kề nhau, mà mid nếu làm tròn xuống bằng low.

Sau vòng lặp:

```text
lambdaStar = low.
result = solve(lambdaStar).
answer = result.score + lambdaStar × K.
```

Dùng K của đề để hoàn nguyên. Nếu thay K bằng result.count, ta lấy lại phần thưởng gốc của matching mà bộ giải đã chọn, có thể thuộc số lượng khác K.

### Không chờ count bằng đúng K mới dừng

Count có thể nhảy qua K do một dải nhiều số lượng cùng tối ưu ở ngưỡng. Quy tắc hòa chỉ trả số lượng lớn nhất trong dải đó.

Với F lõm rời rạc, K vẫn nằm trong những số lượng tối ưu tại mức ngưỡng thích hợp. Công thức theo K trả đúng giá trị dù count do hàm trả về không bằng K. Tìm kiếm phải tìm biên của một vị từ đơn điệu, không phải tìm một giá trị bằng nhau mà chưa chắc xuất hiện.

## 13. Theo dõi ví dụ cần mức phạt âm

Với n bằng 6 và phần thưởng cạnh `[1, 100, 1, 100, 1]`:

| Số cặp k | F(k) | Lợi ích biên Delta(k) |
|---:|---:|---:|
| 0 | 0 | Không áp dụng |
| 1 | 100 | 100 |
| 2 | 200 | 100 |
| 3 | 3 | -197 |

Các Delta không tăng, nhưng Delta cuối âm. Điều này phù hợp tính lõm, không có mâu thuẫn với phần thưởng cạnh không âm.

Một số kết quả của hàm có phạt:

| Lambda | G(lambda) | Count lớn nhất khi hòa |
|---:|---:|---:|
| -198 | 597 | 3 |
| -197 | 594 | 3 |
| -196 | 592 | 2 |
| 0 | 200 | 2 |
| 99 | 2 | 2 |
| 100 | 0 | 2 |
| 101 | 0 | 0 |

Với K bằng 3, mức lớn nhất còn count ít nhất 3 là -197. Tại đó:

```text
Phương án 2 cặp: 200 - (-197)*2 = 594.
Phương án 3 cặp:   3 - (-197)*3 = 594.
```

Quy tắc hòa lấy count bằng 3. Hoàn nguyên:

```text
594 + (-197)*3 = 3.
```

Nếu chỉ tìm lambda không âm, hàm luôn dùng nhiều nhất 2 cặp và không thể tiếp cận ngưỡng cần cho đúng 3.

### Ví dụ count nhảy qua K

Vẫn dữ liệu đó, đổi mục tiêu K bằng 1. Ngưỡng là 100, nhưng solve(100) trả count bằng 2 vì các số lượng 0, 1, 2 cùng có score 0.

Công thức đúng:

```text
G(100) + 100*1 = 100 = F(1).
```

Nếu cộng lại theo count bằng 2, nhận 200, là F(2), không phải câu trả lời cho K bằng 1.

## 14. Chương trình C++17 hoàn chỉnh

```cpp
#include <algorithm>
#include <iostream>
#include <vector>

struct Result {
    long long score;
    int count;
};

Result better(Result a, Result b) {
    if (a.score != b.score) {
        return a.score > b.score ? a : b;
    }
    return a.count >= b.count ? a : b;
}

Result solvePenalty(const std::vector<long long>& reward,
                    int positions, long long penalty) {
    Result twoBack = {0, 0};  // Dùng 0 vị trí.
    Result oneBack = {0, 0};  // Dùng 1 vị trí.

    for (int used = 2; used <= positions; ++used) {
        Result skip = oneBack;
        Result take = {
            twoBack.score + reward[used - 2] - penalty,
            twoBack.count + 1
        };
        Result current = better(skip, take);

        twoBack = oneBack;
        oneBack = current;
    }

    return oneBack;
}

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n, targetCount;
    std::cin >> n >> targetCount;

    std::vector<long long> reward(n - 1);
    long long maxReward = 0;
    for (long long& value : reward) {
        std::cin >> value;
        maxReward = std::max(maxReward, value);
    }

    if (targetCount == 0) {
        std::cout << 0 << '\n';
        return 0;
    }

    long long maxCount = n / 2;
    long long bound = maxCount * maxReward;
    long long low = -bound - 1;
    long long high = bound + 1;

    while (low < high) {
        long long mid = low + (high - low + 1) / 2;
        Result result = solvePenalty(reward, n, mid);

        if (result.count >= targetCount) {
            low = mid;
        } else {
            high = mid - 1;
        }
    }

    Result result = solvePenalty(reward, n, low);
    long long answer = result.score + low * targetCount;
    std::cout << answer << '\n';
    return 0;
}
```

### Kiểm tra ánh xạ chỉ số

Mảng reward trong mã bắt đầu từ 0. Khi xử lý used vị trí đầu, cặp cuối là `(used - 1, used)` theo cách đánh số đề, có phần thưởng tại `reward[used - 2]`.

Nhánh take đọc twoBack, nghĩa là chỉ dùng used - 2 vị trí phía trước. Đọc oneBack ở nhánh ấy có thể cho hai cặp cùng dùng vị trí used - 1.

Hai biến DP được thay sau khi đã tính current từ các giá trị cũ. Gán twoBack hoặc oneBack quá sớm làm lẫn lớp.

Với n bằng 1, ràng buộc của đề buộc K bằng 0. Chương trình đọc một vector rỗng rồi trả 0, không truy cập phần thưởng không tồn tại.

Hàm solvePenalty không giới hạn count về K. Đó là chủ đích: nó giải tối ưu trên mọi số lượng để tìm thông tin cần cho tìm kiếm. Nếu cắt count về K bên trong, ta đang giải một bài khác và phải làm lại lập luận ngưỡng.

## 15. Chứng minh toàn bộ chương trình

### Một lần solvePenalty là đúng

Với used vị trí đầu, một matching hoặc không dùng cạnh cuối, hoặc có cạnh cuối nối hai vị trí used - 1 và used.

Ở nhánh không dùng cạnh cuối, matching nằm trong used - 1 vị trí. Ở nhánh dùng, những cạnh còn lại chỉ dùng used - 2 vị trí. Công thức xét đủ hai khả năng và không tạo hai cạnh chung đầu mút.

Điểm đã điều chỉnh là tổng `reward - penalty`, nên thêm cạnh cuối cộng đúng biểu thức trong mã. Khi hai điểm bằng nhau, chọn count lớn hơn bảo toàn quy tắc ưu tiên ở mỗi bài toán con. Quy nạp theo used chứng minh hàm trả đúng G và số lượng lớn nhất trong mọi phương án đạt G.

### Tìm kiếm giữ đúng hướng

Phần chứng minh đơn điệu cho biết số lượng không tăng khi penalty tăng. Khoảng ban đầu chứa ngưỡng nhờ hai cận đã chứng minh. Vòng lặp chọn trung điểm trên và bỏ nửa không thể chứa mức đúng lớn nhất, nên kết thúc tại lambdaStar lớn nhất có count ít nhất K.

### Hoàn nguyên trả đúng giá trị

F(k) của matching lõm rời rạc và nguyên. Vì vậy lambdaStar bằng Delta(K), và số lượng K là một số lượng tối ưu của G(lambdaStar).

Suy ra:

```text
G(lambdaStar) = F(K) - lambdaStar*K.
```

Phép cộng cuối trong chương trình cho F(K). Nó không yêu cầu matching do solvePenalty chọn phải có đúng K cạnh.

K bằng 0 được xử lý bằng cơ sở F(0) bằng 0. Tất cả K còn lại nằm trong miền khả thi theo ràng buộc đề.

## 16. Giới hạn số học: điểm có phạt có thể lớn hơn đáp án

Từ ràng buộc bài mẫu:

```text
q ≤ 50000.
M ≤ 10^9.
B = qM ≤ 5 × 10^13.
|penalty| ≤ B + 1.
```

Với mọi phương án, phần thưởng gốc không vượt B và count không vượt q. Độ lớn của điểm điều chỉnh có cận:

```text
B + q(B + 1) ≤ 2500050000000050000.
```

Giá trị này nhỏ hơn giới hạn số nguyên có dấu 64 bit khoảng `9.22 × 10^18`. Tích `penalty × K` có độ lớn không vượt `q(B + 1)` và các phép toán trung gian trong chương trình cũng nằm trong kiểu long long với các cận đang cho.

Đáp án gốc không vượt B, nhưng chỉ kiểm tra cận đáp án là chưa đủ. Khi penalty âm lớn, solvePenalty cộng thêm khoản thưởng cho nhiều cặp và score có thể lớn hơn đáp án thật hàng chục nghìn lần.

Nếu tăng n hoặc miền phần thưởng, phải tính lại cả:

```text
B.
Khoảng tìm kiếm.
Điểm của bài có phạt.
Tích penalty × count.
Biểu thức hoàn nguyên.
```

Ở một đề lớn hơn, có thể cần kiểu trung gian rộng hơn dù F(K) vẫn vừa 64 bit. Ép kiểu sau một phép nhân đã tràn không khôi phục được kết quả đúng.

Mid được tính bằng `low + (high - low + 1)/2`, và hiệu high - low vẫn nằm an toàn trong cận của chương trình. Công thức tránh cộng trực tiếp hai đầu không thay thế việc kiểm tra hiệu nếu bài có miền số rộng hơn nữa.

## 17. Độ phức tạp và phần việc được tiết kiệm

Một lần solvePenalty:

```text
Thời gian O(n).
Bộ nhớ DP O(1).
```

Khoảng penalty có độ dài theo O(B + 1). Tìm kiếm nguyên mất O(log(B + 2)) lần gọi, cộng thêm một lần ở ngưỡng cuối:

```text
Tổng thời gian O(n log(B + 2)).
Bộ nhớ toàn chương trình O(n) cho mảng reward.
```

Nếu B đạt `5 × 10^13`, số bước tìm kiếm khoảng vài chục, không theo K. So với DP O(nK), hệ số theo K được thay bởi hệ số logarithm của miền tham số.

Đây không phải thời gian O(log B) cho toàn bộ thuật toán: mỗi bước tìm kiếm vẫn phải giải một DP tuyến tính. Nếu bộ giải có phạt tốn T(n), chi phí tổng là khoảng `T(n) × log(miền penalty)` cùng các bước tiền xử lý.

Không chuyển sang tìm kiếm số thực nếu dữ liệu nguyên và đã có lập luận cho ngưỡng nguyên. Tìm kiếm nguyên trả ngưỡng chính xác, không cần chọn epsilon hay làm tròn đáp án.

## 18. Đổi sang bài tối thiểu hóa phải đổi cả dấu

Nếu F(k) là **chi phí nhỏ nhất** khi dùng đúng k phần, một quy ước thường dùng là:

```text
H(lambda) = min_k(F(k) + lambda*k).
```

Tăng lambda vẫn làm số lượng lớn trở nên đắt hơn. Nhưng công thức hoàn nguyên là:

```text
F(K) = H(lambda*) - lambda* K,
```

khi K là số lượng tối ưu ở mức lambdaStar phù hợp.

Điều kiện tương ứng thường là F lồi rời rạc:

```text
F(k) - F(k - 1) ≤ F(k + 1) - F(k).
```

Với mọi lambda, H(lambda) - lambda*K là một cận dưới cho F(K), trái hướng cận của bài tối đa hóa dùng G.

Không chuyển mẫu max thành min chỉ bằng đổi hàm better. Phải viết lại:

- Dấu cộng hoặc trừ penalty trong điểm điều chỉnh.
- Hướng so sánh điểm.
- Quy tắc hòa về count.
- Vị từ và biên cần tìm.
- Dấu hoàn nguyên.
- Tính lồi hoặc lõm làm phép hoàn nguyên chính xác.

Có thể chọn quy ước khác bằng đổi dấu, nhưng một lời giải cụ thể cần dùng nhất quán từ định nghĩa đến mã.

## 19. Đúng K và không quá K cần phân biệt từ đầu

Gọi F(k) theo đúng số lượng. Bài không quá K có đáp án:

```text
max(F(0), F(1), ..., F(K)).
```

Không tự thay bằng F(K) nếu chưa biết F không giảm trong miền đó.

Ví dụ chính có F(2) bằng 200 và F(3) bằng 3. Với K bằng 3, đáp án không quá K là 200, còn đáp án đúng K là 3.

Việc mọi phần thưởng không âm không bảo đảm có thể thêm một lựa chọn mà giữ nguyên các lựa chọn cũ. Các cặp đang chọn có thể chặn mọi cạnh còn lại; để tăng số lượng phải tái cấu trúc matching và có thể mất phần thưởng.

Nếu đề cho phép các nhóm rỗng hoặc cho tách một nhóm thành hai mà không tăng chi phí, quan hệ giữa đúng K và không quá K có thể khác. Cần chứng minh theo cấu trúc đề, không suy từ tên “tham số phạt”.

## 20. Số lượng nhảy và khôi phục một phương án thật

Công thức `G(lambdaStar) + lambdaStar*K` khôi phục **giá trị**, không tự dựng một matching đúng K.

Ở ví dụ K bằng 1, solvePenalty(100) có thể trả matching 2 cạnh. Nó không thể được xuất nguyên như phương án trả lời cho đề đúng một cạnh, dù giá trị F(1) đã được tính đúng.

Muốn truy vết đúng số lượng cần thêm một phương pháp bảo đảm chọn được K trong tập các phương án hòa tại ngưỡng. Các hướng có thể gồm:

- Lưu thêm thông tin về miền số lượng của các phương án tối ưu có phạt và xây cách truy vết phù hợp với cấu trúc.
- Kết hợp hoặc trao đổi giữa những phương án tối ưu có số lượng ở hai phía, với chứng minh phép đổi bảo toàn điểm điều chỉnh.
- Dùng một DP hoặc một thuật toán truy vết bổ sung dựa trên yêu cầu và giới hạn của đề.

Không mặc định chỉ giữ count nhỏ nhất và lớn nhất ở mỗi trạng thái là đã đủ dựng mọi count ở giữa trong một DP bất kỳ. Việc các số lượng trung gian có đạt cùng giá trị hay không cũng cần cấu trúc chứng minh.

Nếu chỉ cần giá trị như đề mẫu, không cần thêm dữ liệu truy vết. Nếu cần đếm mọi phương án tối ưu, việc gộp bằng một cặp tốt nhất đã làm mất thông tin số cách và phải được thiết kế lại.

## 21. Các dấu hiệu không đủ để áp dụng kỹ thuật

### Có chiều K không nghĩa là luôn bỏ được bằng penalty

Bộ giải sau phạt có thể nhanh, nhưng nếu F có những điểm nằm dưới bao lõm, một số số lượng không bao giờ tối ưu với mọi lambda. Phản ví dụ F bằng `[0, 1, 4]` đã cho thấy phép tìm kiếm chỉ trả một cận.

### Số lượng đơn điệu không chứng minh tính lõm

Tính đơn điệu suy ra từ tính tối ưu của hai bài có phạt trên cùng tập phương án. Nó vẫn đúng trong phản ví dụ mà khôi phục sai. Kiểm tra số lượng không tăng trong thử nghiệm chỉ xác nhận một phần tính nhất quán của bộ giải.

### Kết quả nhỏ đúng không thay chứng minh tổng quát

Có thể tính F(k) trên nhiều đầu vào nhỏ để tìm phản ví dụ về tính lõm. Nếu không thấy phản ví dụ, vẫn cần chứng minh bằng tính chất cấu trúc, trao đổi phương án, bất đẳng thức chi phí hoặc một định lý áp dụng đúng điều kiện.

### Penalty có thể phải âm

Với đúng K, ngưỡng có thể âm ngay cả khi mọi điểm gốc không âm. Chỉ tìm `[0, maxReward]` cần một lập luận riêng về lợi ích biên của đề, không phải một mặc định an toàn.

### Lợi ích biên không nguyên cần cách tìm khác

Tìm penalty nguyên là chính xác trong bài này vì F nguyên và lõm rời rạc. Với chi phí thực hoặc những điểm số lượng khả thi không tạo một miền nguyên liên tục, không được giữ nguyên kết luận về ngưỡng nguyên. Cần phân tích độ chính xác và cách khôi phục theo dữ liệu thực tế.

## 22. Kết hợp với những tối ưu DP khác

Tham số phạt tác động vào số lượng quyết định, còn những kỹ thuật như CHT hoặc cây truy vấn tác động vào việc tìm nguồn chuyển. Hai hướng có thể bổ sung nhau.

Ví dụ công thức có chiều số đoạn:

```text
D[k][i] = min_j(D[k - 1][j] + cost(j, i)).
```

Nếu một lời giải có phạt dùng:

```text
dp[i] = min_j(dp[j] + cost(j, i) + lambda),
```

thì count đi kèm phải đếm đúng số đoạn. Nếu cost có thể biến đổi thành đường thẳng, có thể xem xét CHT cho từng lần giải có phạt.

Tuy nhiên cần kiểm tra lại các điều kiện của tối ưu bên trong:

```text
Thứ tự nguồn và truy vấn có giữ được không?
Khi hòa chi phí, cấu trúc có trả đúng ưu tiên count không?
Những đường bị loại có làm mất count cần cho tìm kiếm không?
Số học có an toàn khi intercept chứa penalty không?
```

Một CHT chỉ bảo toàn giá trị min nhưng tùy ý bỏ đường hòa có thể trả count không đúng quy tắc của vòng tìm kiếm. Tính đúng của hai thành phần riêng chưa tự động bảo đảm cách ghép chúng đúng nếu giao diện không trả đủ thông tin.

Trong bài matching mẫu, bộ giải có phạt vốn đã O(n), nên không cần thêm cấu trúc truy vấn.

## 23. Kiểm thử theo từng tầng lập luận

### Tầng 1: giá trị đúng số lượng

Với n nhỏ, tính toàn bộ F(k) bằng DP O(nK) hoặc vét cạn tập cạnh. Khi vét cạn, loại các tập chứa hai cạnh kề nhau vì chúng dùng chung một vị trí.

Kiểm tra:

```text
F(0) = 0.
Mọi k từ 0 đến floor(n/2) đều có giá trị hữu hạn.
2F(k) ≥ F(k - 1) + F(k + 1) trên miền bên trong.
```

Điều này hỗ trợ phát hiện sai mô hình hoặc cài đặt của bản tham chiếu. Chứng minh trao đổi matching vẫn là cơ sở tổng quát cho tính lõm.

### Tầng 2: bộ giải có phạt

Với từng lambda nguyên nhỏ, tính trực tiếp:

```text
G = max_k(F(k) - lambda*k).
c = k lớn nhất đạt G.
```

So sánh cả score và count với solvePenalty. Chỉ so score có thể bỏ sót lỗi xử lý hòa dẫn đến ngưỡng sai.

Thử lambda âm, 0, dương và đặc biệt các mức bằng một Delta(k), nơi nhiều số lượng có thể hòa.

### Tầng 3: tìm kiếm và hoàn nguyên

Với mọi K hợp lệ của một đầu vào nhỏ, chạy quy trình tìm ngưỡng rồi so với F(K) đã tính. Kiểm tra thêm:

```text
solve(lambdaStar).count ≥ K.
solve(lambdaStar + 1).count < K.
G(lambdaStar) + lambdaStar*K = F(K).
```

Điều kiện thứ hai dùng mức nguyên kế tiếp; đây là một cách kiểm tra đúng điểm biên của quy ước đang dùng.

Khi sinh ngẫu nhiên, lưu đầu vào và hạt giống nếu có để tái hiện lỗi. Dùng nhiều phần thưởng bằng nhau hoặc bằng 0 để tạo các trường hợp hòa thay vì chỉ sinh số phân biệt lớn.

Các bước trên là hướng dẫn thực hành dành cho người học. Bài không tuyên bố mã đã được chạy, được chấp nhận trên hệ thống chấm hoặc đo thời gian thực tế.

## 24. Các ca có chủ đích cho chương trình mẫu

| n, K | Phần thưởng các cạnh | Đáp án | Điều cần phát hiện |
|---|---|---:|---|
| `1, 0` | Rỗng | 0 | Không có cạnh |
| `2, 0` | `[9]` | 0 | Yêu cầu đúng 0 |
| `2, 1` | `[9]` | 9 | Một cặp duy nhất |
| `4, 1` | `[5, 0, 5]` | 5 | Nhiều số lượng hòa ở ngưỡng |
| `4, 2` | `[5, 0, 5]` | 10 | Cặp không chung vị trí |
| `6, 1` | `[1, 100, 1, 100, 1]` | 100 | Hoàn nguyên theo K thay vì count trả về |
| `6, 3` | `[1, 100, 1, 100, 1]` | 3 | Cần penalty âm |
| `5, 2` | `[0, 0, 0, 0]` | 0 | B bằng 0 và quy tắc hòa |
| `3, 1` | `[1000000000, 1000000000]` | 1000000000 | Không chọn hai cạnh chung đỉnh |

Thêm dữ liệu n lớn, mọi phần thưởng gần giới hạn để kiểm tra score có phạt; kiểm tra đáp án cuối nhỏ không đủ để phát hiện tràn trung gian.

Có thể dùng các quan hệ sau trong đúng bài mẫu:

- Đảo thứ tự dãy phần thưởng không đổi đáp án cho cùng K, vì phản chiếu hàng vị trí giữ các matching.
- Thêm hằng số d vào mọi phần thưởng, nếu vẫn thỏa miền, làm F(K) tăng đúng `d*K`.
- Tăng riêng một phần thưởng không làm F(K) giảm.
- Kết quả có cận từ 0 đến K*M, nhưng không nhất thiết tăng theo K.

Các quan hệ giúp phát hiện lỗi nhưng không xác nhận toàn bộ thuật toán nếu chỉ thử một vài trường hợp.

## 25. Đọc kết quả hệ thống chấm để khoanh vùng lỗi

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Đúng với K nhỏ nhưng sai khi K gần tối đa | Khoảng penalty có bao gồm phần âm cần thiết không? |
| Sai khi nhiều phần thưởng bằng nhau | Mọi phép so sánh hòa đã ưu tiên count lớn hơn chưa? |
| Trả giá trị của một số lượng khác | Có cộng lại penalty theo result.count thay vì K không? |
| Tìm kiếm không dừng | Trung điểm và cập nhật hai đầu có phù hợp tìm mức đúng lớn nhất không? |
| Số lượng luôn vượt hoặc luôn thiếu K | Hai đầu có thật sự bao ngưỡng không? Bộ giải có đang bị giới hạn K bên trong không? |
| Score đúng nhưng count sai | Có bỏ count khi cuộn lớp, truy vết tùy ý hoặc hòa không nhất quán không? |
| Giá trị hoàn nguyên sai dù count đơn điệu | Đã chứng minh F lõm và mọi số lượng trong miền khả thi chưa? |
| Sai ở giá trị lớn | Có tràn score có phạt, tích penalty*count hoặc cận tìm kiếm không? |
| Runtime Error tại n nhỏ | Có đọc reward không tồn tại hoặc chưa xử lý K bằng 0 không? |
| Time Limit Exceeded | Một lần solve có đúng O(n) không? Có giữ lại chiều K hoặc cấp nhiều bảng mỗi bước tìm kiếm không? |

Nếu chưa biết lỗi ở tầng nào, bắt đầu từ một n nhỏ và in F(k) tham chiếu, rồi đối chiếu solvePenalty trên từng lambda. Chỉ sau khi score và count đều đúng mới kiểm tra vòng tìm kiếm.

Một thuật toán có phạt có thể trả cận trên rất hợp lý về mặt số học nhưng vẫn sai đáp án đúng K nếu thiếu tính lõm. Đó là lỗi điều kiện áp dụng, không phải lỗi độ chính xác tìm kiếm.

## 26. Bài tập tự luyện

### Bài 1: lập hàm F và ngưỡng

Có n bằng 4, phần thưởng `[5, 0, 5]`.

- Tính F(0), F(1), F(2).
- Với lambda bằng 5, G và count theo quy tắc ưu tiên nhiều là gì?
- Nếu K bằng 1, công thức hoàn nguyên nào trả đúng đáp án?

### Bài 2: cần tham số âm

Dùng phần thưởng `[1, 100, 1, 100, 1]`, K bằng 3.

- Tính Delta(3).
- So sánh số lượng tại lambda bằng -197 và -196.
- Vì sao tìm lambda chỉ từ 0 trở lên không đáp ứng bài đúng K?

### Bài 3: phản ví dụ không lõm

Giả sử F bằng `[0, 1, 4]` trên các số lượng 0, 1, 2.

- Chứng minh số lượng 1 không bao giờ tối ưu với một lambda thực bất kỳ.
- Tính cận hoàn nguyên cho K bằng 1 tại lambda bằng 2.
- Số lượng tối ưu vẫn đơn điệu theo lambda có mâu thuẫn với việc đáp án này sai không?

### Bài 4: giữ count khi hòa

Một trạng thái có hai ứng viên:

```text
A: score = 20, count = 2.
B: score = 20, count = 4.
```

Với quy ước trong bài, phải chọn ứng viên nào? Nếu sau đó cùng thêm một lựa chọn có điểm điều chỉnh -3, thứ tự ưu tiên có đổi không?

### Bài 5: chi phí của vòng tìm kiếm

Một bộ giải có phạt có thời gian O(n log n), khoảng tham số có độ dài O(B + 1). Hãy viết độ phức tạp tổng và chỉ ra vì sao không thể chỉ ghi O(n log n) mà bỏ số lần tìm kiếm.

### Gợi ý tự đối chiếu

**Bài 1.** F là `[0, 5, 10]`. Tại lambda bằng 5, G bằng 0 và count lớn nhất là 2. Với K bằng 1, lấy `0 + 5*1 = 5`; cộng theo count bằng 2 sẽ trả 10 cho câu hỏi khác.

**Bài 2.** Delta(3) bằng `3 - 200 = -197`. Tại -197, số lượng 2 và 3 hòa score 594 nên lấy 3; tại -196, số lượng 2 có score 592 tốt hơn score 591 của số lượng 3. Mọi lambda không âm đều không khuyến khích đủ ba cặp trong ví dụ này.

**Bài 3.** Để số lượng 1 không kém 0 cần `1 - lambda ≥ 0`, tức lambda không vượt 1. Để không kém 2 cần `1 - lambda ≥ 4 - 2lambda`, tức lambda ít nhất 3. Hai điều kiện không thể đồng thời đúng. Tại lambda bằng 2, cận hoàn nguyên là 2, lớn hơn F(1) bằng 1. Tính đơn điệu của count không bảo đảm tính chính xác của cận ấy.

**Bài 4.** Chọn B do count lớn hơn. Sau cùng thêm một lựa chọn, cả hai score thành 17 và count lần lượt 3, 5, nên B vẫn được ưu tiên. Tính bảo toàn này giúp so sánh cặp trong bài toán con.

**Bài 5.** Tổng thời gian là `O(n log n log(B + 2))`, cộng các bước tiền xử lý nếu có. Tối ưu bên trong một lần solve và số lần gọi solve là hai yếu tố cần tính riêng.

Tối ưu theo tham số phạt có hiệu quả khi chiều số lượng có thể chuyển thành một khoản điều chỉnh, bộ giải có phạt nhanh và hàm giá trị theo số lượng có tính lồi hoặc lõm phù hợp. Để áp dụng chắc chắn, hãy khớp dấu phạt, quy tắc hòa, hướng tìm biên và công thức hoàn nguyên với cùng một chứng minh; riêng tính đơn điệu của số lượng chưa đủ để thay thế những điều kiện đó.