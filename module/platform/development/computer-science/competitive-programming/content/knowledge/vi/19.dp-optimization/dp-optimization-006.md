# Biến đổi công thức để áp dụng convex hull trick

Nhiều công thức quy hoạch động yêu cầu xét mọi trạng thái trước để tìm một chi phí nhỏ nhất. Khi chi phí chứa tích giữa một đại lượng của trạng thái hiện tại và một đại lượng của trạng thái nguồn, ta có thể biến mỗi nguồn thành một đường thẳng. Bài toán tìm nguồn tốt nhất trở thành truy vấn đường thẳng có giá trị nhỏ nhất tại một hoành độ.

Convex hull trick, viết tắt CHT, là một nhóm cách duy trì phần bao dưới hoặc bao trên của các hàm như vậy. Để dùng đúng, cần hai bước độc lập: biến đổi công thức thành truy vấn tuyến tính, rồi chọn cấu trúc dữ liệu phù hợp thứ tự thêm đường và thứ tự truy vấn.

Bài học xây dựng một lời giải có chi phí bình phương bằng CHT dùng deque. Phần cài đặt đặt rõ quy ước: truy vấn min, thêm hệ số góc không tăng, truy vấn hoành độ không giảm. Các phần sau chỉ ra điều gì thay đổi khi các giả thiết đó không còn đúng.

## 1. Nhận diện một công thức có thể tách thành đường thẳng

Dạng thường gặp:

```text
dp[i] = A[i] + min theo j hợp lệ của (M[j] × X[i] + B[j]).
```

Trong đó:

- A[i] chỉ phụ thuộc trạng thái hiện tại.
- X[i] là hoành độ của truy vấn hiện tại.
- M[j], B[j] chỉ phụ thuộc trạng thái nguồn đã tính.

Mỗi j tạo đường:

```text
L_j(x) = M[j] × x + B[j].
```

Khi tính i, hỏi giá trị nhỏ nhất của các đường hợp lệ tại `x = X[i]`, rồi cộng A[i].

Không nhất thiết đề có hình học hoặc nhắc đến đường thẳng. Ý nghĩa đường thẳng xuất hiện sau biến đổi đại số. Cách nhìn này được trình bày tại [cp-algorithms: Convex hull trick and Li Chao tree](https://cp-algorithms.com/geometry/convex_hull_trick.html).

CHT chỉ giúp phần tìm min trên các nguồn. Định nghĩa trạng thái, điều kiện nguồn hợp lệ, cơ sở và cách lấy đáp án vẫn cần được xác định trước.

## 2. Bài toán mẫu với chi phí bình phương

### Đề bài

Có n vị trí được đánh số từ 0 đến n - 1. Vị trí i có độ cao h[i]. Dãy độ cao đã được cho theo thứ tự không giảm:

```text
h[0] ≤ h[1] ≤ ... ≤ h[n - 1].
```

Bắt đầu ở vị trí 0, cần đến vị trí n - 1. Từ một vị trí j chỉ được nhảy tới vị trí i có `j < i`. Mỗi lần nhảy tốn:

```text
(h[i] - h[j])² + C.
```

Tìm tổng chi phí nhỏ nhất. Được bỏ qua các vị trí trung gian. Nếu n bằng 1 thì không cần nhảy, chi phí bằng 0.

Ràng buộc:

```text
1 ≤ n ≤ 200000
0 ≤ h[i] ≤ 10^9
0 ≤ C ≤ 10^15
Dãy h không giảm.
```

Đầu vào gồm `n C`, sau đó n độ cao. In chi phí nhỏ nhất để đến vị trí cuối.

Ví dụ:

```text
Input
4 4
1 3 4 7

Output
26
```

Một hành trình tối ưu đi qua các độ cao `1 → 4 → 7`, có chi phí:

```text
(4 - 1)² + 4 + (7 - 4)² + 4 = 13 + 13 = 26.
```

Trong khi nhảy thẳng từ 1 đến 7 tốn `36 + 4 = 40`.

Bài mẫu ở đây cho phép độ cao bằng nhau và n bằng 1 để làm rõ các trường hợp biên. Nó có ràng buộc riêng như đã nêu; không cần suy dữ liệu từ một đề bên ngoài.

### Trạng thái và lời giải trực tiếp

Đặt:

```text
dp[i] = chi phí nhỏ nhất để đi từ vị trí 0 đến vị trí i.
```

Cơ sở:

```text
dp[0] = 0.
```

Với i dương:

```text
dp[i] = min với 0 ≤ j < i của:
        dp[j] + (h[i] - h[j])² + C.
```

Mọi nguồn là một vị trí trước i. Vì luôn có thể nhảy trực tiếp từ vị trí 0 đến i, mọi trạng thái đều khả thi.

Xét mọi cặp j, i có thời gian `O(n²)`, quá lớn khi n lên đến 200000. Đây là phần cần tối ưu.

## 3. Khai triển và tách các thành phần

Khai triển bình phương:

```text
(h[i] - h[j])² = h[i]² - 2 × h[i] × h[j] + h[j]².
```

Thay vào công thức:

```text
dp[i] = min_j(dp[j] + h[i]² - 2h[i]h[j] + h[j]² + C)
      = h[i]² + C + min_j((-2h[j]) × h[i] + dp[j] + h[j]²).
```

Bảng đối chiếu:

| Thành phần | Biểu thức |
|---|---|
| Phần cộng ngoài truy vấn A[i] | `h[i]² + C` |
| Hoành độ X[i] | `h[i]` |
| Hệ số góc M[j] | `-2 × h[j]` |
| Tung độ gốc B[j] | `dp[j] + h[j]²` |
| Đường của nguồn j | `L_j(x) = -2h[j] × x + dp[j] + h[j]²` |

Điểm quan trọng là hệ số góc và tung độ gốc của đường j không còn phụ thuộc i. Khi dp[j] đã biết, đường đó có thể được thêm vào cấu trúc để dùng cho các trạng thái sau.

`h[i]² + C` giống nhau khi so sánh mọi j cho cùng i, nên được đưa ra ngoài min. Đưa một biểu thức còn phụ thuộc j ra ngoài min sẽ làm sai phép biến đổi.

## 4. Thêm đường theo đúng thời điểm của DP

Ban đầu chỉ có dp[0], nên chỉ thêm đường của vị trí 0:

```text
L_0(x) = -2h[0] × x + h[0]².
```

Với mỗi i từ 1 đến n - 1:

```text
1. Truy vấn min của các đường đã có tại x = h[i].
2. Tính dp[i] = h[i]² + C + kết quả truy vấn.
3. Thêm đường L_i(x) = -2h[i] × x + dp[i] + h[i]².
```

Khi hỏi i, các đường trong cấu trúc chỉ đến từ các chỉ số nhỏ hơn i. Đó là cách bảo đảm điều kiện `j < i`.

Không thể tính trước tung độ gốc của mọi đường rồi thêm chúng cùng lúc, vì nó chứa dp[j] chưa biết. Cũng không được thêm đường của trạng thái hiện tại bằng một dp mặc định trước khi truy vấn: nó chưa phải nguồn hợp lệ và có thể tạo quan hệ tự phụ thuộc.

Việc h đã không giảm cho phép khai thác tính đơn điệu. Không tự sắp xếp h nếu đề ban đầu không có điều kiện đó: sắp xếp các vị trí sẽ thay tập cạnh j đến i và có thể thay bài toán.

## 5. Vì sao giá trị nguồn tốt nhất phụ thuộc hoành độ?

Hai đường có thể đổi thứ tự khi x thay đổi. Ví dụ:

```text
L_1(x) = 2x + 1.
L_2(x) = -x + 10.
```

Tại x bằng 0, đường đầu cho 1 và tốt hơn 10. Tại x bằng 10, đường thứ hai cho 0 và tốt hơn 21.

Vì vậy không thể chỉ giữ nguồn có dp[j] nhỏ nhất, hoặc nguồn có tung độ gốc nhỏ nhất. Đóng góp `M[j] × X[i]` có thể đổi nguồn tối ưu theo trạng thái đang hỏi.

Cũng không thể thay bài này bằng một cây prefix-max chỉ lưu dp[j] nếu phần đánh giá nguồn còn phụ thuộc tích với h[i]. Cần giữ đủ quan hệ của cả hệ số góc và tung độ gốc.

CHT giữ những đường có thể tạo giá trị tối ưu trên một miền hoành độ, rồi bỏ các đường không còn cần thiết theo quy tắc được chứng minh.

## 6. Chọn biến thể CHT dựa trên hai thứ tự

Với bài mẫu:

```text
h[j] không giảm theo thứ tự thêm nguồn.
M[j] = -2h[j] không tăng.
X[i] = h[i] không giảm theo thứ tự truy vấn.
```

Ta có đúng cấu hình sẽ dùng:

```text
Mục tiêu: min.
Thêm đường: hệ số góc không tăng.
Truy vấn: x không giảm.
```

Khi x tăng, trong cấu hình này các đường có hệ số góc nhỏ hơn sẽ dần có lợi hơn. Đường tối ưu đi theo một chiều trên bao dưới, nên có thể dùng deque và bỏ những đường đã qua giai đoạn hữu ích.

Trường hợp đơn điệu này có thể đạt thời gian tuyến tính cộng dồn, như hướng tiếp cận deque được trình bày trong [USACO Guide: Convex Hull Trick](https://usaco.guide/plat/convex-hull-trick).

Từ “đơn điệu” phải ghi rõ thuộc đại lượng nào. Chỉ biết dp[i] không giảm không chứng minh hệ số góc hoặc hoành độ truy vấn có thứ tự cần thiết.

## 7. Xử lý hai đường có cùng hệ số góc

Nếu:

```text
L_1(x) = mx + b_1.
L_2(x) = mx + b_2.
```

thì chúng song song hoặc trùng nhau. Với truy vấn min:

- Nếu `b_1 < b_2`, đường thứ nhất luôn tốt hơn.
- Nếu `b_1 > b_2`, đường thứ hai luôn tốt hơn.
- Nếu hai tung độ gốc bằng nhau, hai đường cho cùng giá trị mọi nơi; chỉ cần một đại diện nếu chỉ hỏi giá trị nhỏ nhất.

Vì đường được thêm theo hệ số góc không tăng, các đường cùng hệ số góc xuất hiện liền nhau trong thứ tự thêm. So sánh với đường cuối trước khi kiểm tra ba đường có hệ số góc phân biệt.

Quy tắc:

```text
Nếu đường cuối có cùng m và b không lớn hơn đường mới: bỏ đường mới.
Nếu đường mới có cùng m và b nhỏ hơn: bỏ đường cuối, rồi tiếp tục chèn.
```

Không dùng công thức giao điểm cho hai đường song song rồi chia cho 0.

Trong bài mẫu, độ cao bằng nhau tạo cùng hệ số góc. Đây là lý do cần xử lý dù nhiều đề minh họa chỉ cho độ cao tăng nghiêm ngặt.

## 8. Khi nào một đường ở giữa có thể bỏ?

Xét ba đường theo thứ tự hệ số góc giảm nghiêm ngặt:

```text
L_1: m_1x + b_1
L_2: m_2x + b_2
L_3: m_3x + b_3
m_1 > m_2 > m_3.
```

Hoành độ giao điểm của hai đường liên tiếp:

```text
x_12 = (b_2 - b_1) / (m_1 - m_2).
x_23 = (b_3 - b_2) / (m_2 - m_3).
```

Với min, đường giữa chỉ có thể là lựa chọn tốt hơn cả hai đường kia trên phần giao của hai điều kiện:

```text
x ≥ x_12, để L_2 không lớn hơn L_1.
x ≤ x_23, để L_2 không lớn hơn L_3.
```

Nếu `x_12 ≥ x_23`, nó không có một khoảng riêng mà tốt hơn cả hai. Nếu hai mốc bằng nhau, nó có thể hòa tại một điểm nhưng bỏ đi vẫn giữ giá trị min nhờ hai đường còn lại.

Do các mẫu số đều dương, điều kiện tương đương:

```text
(b_2 - b_1) × (m_2 - m_3)
    ≥ (b_3 - b_2) × (m_1 - m_2).
```

Đây là phép so sánh tích chéo, không cần tính số thực của giao điểm.

### Ví dụ đường giữa không cần thiết

```text
L_1(x) = 5x.
L_2(x) = 3x + 4.
L_3(x) = x + 6.
```

Hai giao điểm liên tiếp là 2 và 1. L_2 cần đồng thời x ít nhất 2 và x nhiều nhất 1 mới không kém hai đường còn lại, nên không có miền hữu ích như vậy. Có thể bỏ L_2.

Khi thêm một đường mới vào cuối deque, liên tục kiểm tra hai đường cuối đang có và đường mới. Nếu đường giữa dư thừa thì bỏ nó, rồi kiểm tra lại bộ ba mới. Dừng khi các giao điểm liên tiếp có thứ tự tăng phù hợp hoặc chỉ còn ít đường.

## 9. Truy vấn bằng cách bỏ đường ở đầu deque

Với các đường còn lại và hoành độ x hiện tại, nếu hai đường đầu thỏa:

```text
L_2(x) ≤ L_1(x),
```

thì bỏ đường đầu.

Vì `m_1 > m_2`, hiệu:

```text
L_1(t) - L_2(t) = (m_1 - m_2)t + b_1 - b_2
```

tăng theo t. Nó đã không âm tại x, nên với mọi truy vấn tương lai `t ≥ x`, L_1 không thể trở lại tốt hơn L_2.

Có thể lặp việc bỏ đầu cho đến khi đường đầu tốt hơn đường thứ hai hoặc chỉ còn một đường. Khi bao dưới được giữ đúng thứ tự, đường đầu còn lại cho min tại x.

Dùng dấu không nghiêm khi hòa giúp chọn đường hệ số góc nhỏ hơn, vốn không kém ở những x về sau. Lựa chọn này giữ giá trị tối ưu; nếu đề cần số phương án hòa hoặc một tiêu chí phụ, cần thiết kế cách xử lý hòa riêng.

Thao tác bỏ đầu là không đảo ngược. Nó chỉ an toàn nhờ truy vấn tương lai không có x nhỏ hơn x hiện tại.

## 10. Kiểm tra giới hạn số học trước khi viết mã

Với ràng buộc đề mẫu, mỗi trạng thái i có thể đạt bằng một lần nhảy trực tiếp từ vị trí đầu, nên:

```text
0 ≤ dp[i] ≤ (h[i] - h[0])² + C ≤ 10^18 + 10^15.
```

Do đó:

```text
|m_j| = 2h[j] ≤ 2 × 10^9.
0 ≤ b_j = dp[j] + h[j]² ≤ 2 × 10^18 + 10^15.
```

Các hệ số và đáp án đều vừa số nguyên có dấu 64 bit. Tuy nhiên, phép loại đường cần nhân một hiệu tung độ gốc cỡ `10^18` với hiệu hệ số góc cỡ `10^9`. Tích có thể cỡ `10^27`, vượt 64 bit.

Vì vậy mã dùng số nguyên 128 bit cho:

- Đánh giá `m × x + b` khi so sánh hai đường.
- Hai vế tích chéo khi kiểm tra đường giữa dư thừa.
- Biểu thức bình phương và tổng trung gian trước khi chuyển về kiểu lưu 64 bit.

`__int128` là phần mở rộng của GCC trên các đích có hỗ trợ kiểu rộng tương ứng, theo [tài liệu GCC về số nguyên 128 bit](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fint128.html). Nó không phải một kiểu bắt buộc của chuẩn C++17. Chương trình dưới đây hướng đến môi trường thi dùng GNU++17 có hỗ trợ phần mở rộng này.

Nếu môi trường không hỗ trợ, cần một kiểu số nguyên rộng hoặc cách so sánh chính xác khác đã được kiểm tra theo giới hạn. Không thay bằng double một cách tự động rồi coi như cùng bảo đảm.

### Ép kiểu phải xảy ra trước phép toán có thể tràn

Đúng:

```cpp
static_cast<__int128>(a) * b
```

Cần tránh khi tích 64 bit có thể vượt giới hạn:

```cpp
static_cast<__int128>(a * b)
```

Ở biểu thức thứ hai, `a * b` được tính trước trong kiểu của a, b; chuyển kết quả sau đó không khôi phục phần thông tin đã tràn. Tương tự, với các giới hạn tổng quát lớn hơn, cần ép kiểu trước cả phép trừ hiệu nếu chính hiệu có thể vượt kiểu lưu.

### Vì sao không tính giao điểm bằng số thực?

Hai giao điểm có thể rất gần nhau. Một sai lệch làm đảo thứ tự giao điểm có thể loại nhầm một đường đang cần, rồi gây sai cho nhiều truy vấn sau.

Tích chéo với số nguyên đủ rộng giữ chính xác dấu của so sánh trên dữ liệu nguyên. Nó cũng tránh phải làm tròn giao điểm sang số nguyên và tránh chia cho mẫu có dấu nếu chưa chuẩn hóa quy ước hệ số góc.

Số nguyên 128 bit vẫn có giới hạn hữu hạn. Mức an toàn ở đây đến từ các cận số học đã tính cho đề mẫu, không phải từ tên một kiểu dữ liệu.

## 11. Chương trình GNU++17 hoàn chỉnh

```cpp
#include <deque>
#include <iostream>
#include <vector>

using int64 = long long;
using int128 = __int128;

struct Line {
    int64 slope;
    int64 intercept;

    int128 valueAt(int64 x) const {
        return static_cast<int128>(slope) * x + intercept;
    }
};

class MonotoneMinHull {
private:
    std::deque<Line> lines;

    static bool redundant(const Line& first,
                          const Line& middle,
                          const Line& last) {
        int128 left =
            (static_cast<int128>(middle.intercept) - first.intercept) *
            (static_cast<int128>(middle.slope) - last.slope);

        int128 right =
            (static_cast<int128>(last.intercept) - middle.intercept) *
            (static_cast<int128>(first.slope) - middle.slope);

        return left >= right;
    }

public:
    // Tiền điều kiện: slope của các đường thêm vào không tăng.
    void addLine(Line line) {
        while (!lines.empty() && lines.back().slope == line.slope) {
            if (lines.back().intercept <= line.intercept) {
                return;
            }
            lines.pop_back();
        }

        while (lines.size() >= 2 &&
               redundant(lines[lines.size() - 2], lines.back(), line)) {
            lines.pop_back();
        }

        lines.push_back(line);
    }

    // Tiền điều kiện: hull không rỗng, x của các truy vấn không giảm.
    int128 query(int64 x) {
        while (lines.size() >= 2 &&
               lines[1].valueAt(x) <= lines[0].valueAt(x)) {
            lines.pop_front();
        }
        return lines.front().valueAt(x);
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    int64 fixedCost;
    std::cin >> n >> fixedCost;

    std::vector<int64> height(n);
    for (int64& h : height) {
        std::cin >> h;
    }

    MonotoneMinHull hull;
    int64 firstIntercept = static_cast<int64>(
        static_cast<int128>(height[0]) * height[0]);
    hull.addLine({-2LL * height[0], firstIntercept});

    int64 answer = 0;

    for (int i = 1; i < n; ++i) {
        int64 x = height[i];
        int128 best = hull.query(x);

        int128 current = static_cast<int128>(x) * x + fixedCost + best;
        answer = static_cast<int64>(current);

        int128 intercept = current + static_cast<int128>(x) * x;
        hull.addLine({-2LL * x, static_cast<int64>(intercept)});
    }

    std::cout << answer << '\n';
    return 0;
}
```

### Các tiền điều kiện không được suy đoán từ mã

Lớp hull không tự sắp hệ số góc và không tự kiểm tra hoành độ truy vấn có giảm hay không. Tính đúng của chương trình dựa trên dãy height không giảm theo đề.

`redundant` chỉ được gọi sau khi đã xử lý các hệ số góc bằng nhau, nên ba hệ số góc phân biệt đúng thứ tự giảm nghiêm ngặt.

Hull có ít nhất đường của trạng thái 0 trước truy vấn đầu tiên. Với n bằng 1, không có truy vấn và biến answer giữ 0, đúng chi phí không nhảy.

Hai phép chuyển từ int128 về int64 dựa trên cận đã chứng minh: chi phí dp và tung độ gốc vừa kiểu lưu. Với đề có giới hạn khác, cần tính lại; không xem ép kiểu như một cách xử lý giá trị quá lớn.

Chương trình chỉ giữ dp hiện tại để tạo đường, không lưu toàn bộ mảng dp. Hull đã giữ những thông tin từ các trạng thái trước cần cho truy vấn. Dãy độ cao vẫn được lưu trong vector nên bộ nhớ toàn chương trình còn có phần O(n) cho đầu vào.

## 12. Theo dõi số liệu trong ví dụ

Với h bằng `[1, 3, 4, 7]`, C bằng 4:

```text
dp[0] = 0.
L_0(x) = -2x + 1.
```

Các bước tiếp theo:

| Vị trí i | h[i] | Giá trị min của đường tại h[i] | h[i]² + C | dp[i] | Đường mới |
|---:|---:|---:|---:|---:|---|
| 1 | 3 | -5 | 13 | 8 | `-6x + 17` |
| 2 | 4 | -7 | 20 | 13 | `-8x + 29` |
| 3 | 7 | -27 | 53 | 26 | `-14x + 75` |

Tại h bằng 4:

```text
L_0(4) = -8 + 1 = -7.
L_1(4) = -24 + 17 = -7.
```

Hai nguồn hòa. Deque có thể bỏ đường đầu và giữ đường hệ số góc nhỏ hơn cho các truy vấn tiếp theo; giá trị dp không đổi.

Tại h bằng 7:

```text
L_0(7) = -13.
L_1(7) = -25.
L_2(7) = -27.
```

Nguồn tốt nhất là vị trí có độ cao 4, cho dp bằng `49 + 4 - 27 = 26`.

Các giá trị của đường có thể âm dù chi phí DP không âm. Chúng chỉ là các thành phần sau biến đổi; không được chặn kết quả truy vấn về 0 vì cho rằng chi phí không âm. Làm vậy sẽ làm mất phần bù từ `h[i]² + C` và tính sai công thức.

## 13. Chứng minh tính đúng đắn của lời giải tối ưu

Có hai phần: hull trả đúng giá trị của những nguồn hợp lệ, và công thức dùng giá trị đó cho đúng DP.

### Hull giữ đủ các đường còn cần thiết

Các đường cùng hệ số góc được gộp bằng cách giữ tung độ gốc nhỏ nhất, nên min trên mọi hoành độ không đổi.

Với ba hệ số góc giảm nghiêm ngặt, nếu điều kiện tích chéo cho thấy đường giữa không có khoảng hữu ích riêng, ở mọi hoành độ đều có ít nhất một trong hai đường còn lại cho giá trị không lớn hơn. Bỏ đường giữa không đổi giá trị min của tập đường.

Các lần bỏ cuối giữ các giao điểm theo thứ tự thích hợp. Nếu đường thứ hai không kém đường đầu tại hoành độ hiện tại, hiệu hai đường cho thấy đường đầu không tốt hơn ở bất kỳ hoành độ tương lai nào. Bỏ đầu vì vậy bảo toàn mọi truy vấn còn lại, dù nó có thể từng hữu ích tại hoành độ nhỏ đã qua.

Do đó, sau khi chỉnh đầu deque, đường đầu còn lại cho min tại truy vấn hiện tại. Các đường đã bỏ đầu không trở lại cần thiết khi thêm nguồn mới: một đường thay thế đã không kém nó trên toàn miền truy vấn còn lại, và thêm các lựa chọn mới chỉ có thể làm giá trị min nhỏ hơn.

### DP được tính theo đúng các chỉ số trước

Trước khi tính i, chỉ các trạng thái từ 0 đến i - 1 đã được đưa vào hull, với hệ số đúng theo khai triển. Những đường bị loại không làm thay đổi kết quả trên miền truy vấn còn lại.

Truy vấn tại h[i] vì vậy trả:

```text
min với j < i của (-2h[j] × h[i] + dp[j] + h[j]²).
```

Cộng `h[i]² + C` cho đúng công thức ban đầu. Từ cơ sở dp[0] bằng 0, quy nạp theo i chứng minh mọi dp đúng.

Đáp án cần đến vị trí cuối, nên in dp[n - 1], được giữ trong answer. Không lấy min trên mọi dp: vị trí đầu có chi phí 0 nhưng chưa phải mục tiêu nếu còn vị trí khác.

## 14. Phân tích thời gian cộng dồn và bộ nhớ

Mỗi trạng thái tạo một đường. Mỗi đường được thêm một lần, và sau khi bị bỏ khỏi deque thì không quay lại.

Một đường có thể bị bỏ khỏi đầu do truy vấn hoặc khỏi cuối do chèn đường mới. Tổng số lần bỏ trên toàn bộ quá trình không vượt tổng số lần thêm. Vì vậy, dù có các vòng while lồng trong vòng xử lý i, tổng công việc của chúng là O(n).

```text
Thời gian đọc và xử lý: O(n).
Số đường được giữ đồng thời: tối đa O(n).
Bộ nhớ hull: O(n).
Bộ nhớ toàn chương trình mẫu: O(n).
```

Một lần chèn hoặc truy vấn riêng lẻ có thể bỏ nhiều đường; O(1) ở đây là chi phí cộng dồn trung bình trên chuỗi thao tác, không phải một giới hạn cố định cho từng lời gọi riêng.

Nếu đọc lần lượt độ cao trong đúng định dạng và không cần dùng lại, có thể không giữ vector đầu vào. Hull vẫn có thể chứa tuyến tính nhiều đường, nên không biến bộ nhớ xấu nhất thành O(1).

Kiểu int128 làm mỗi phép so sánh có chi phí hằng số theo giới hạn số học của chương trình. Nếu dùng số nguyên tùy độ dài ở một mô hình khác, cần tính chi phí phép toán theo số bit thay vì tự động giữ kết luận cùng hằng số.

Không phải mọi bài dùng CHT đều có thời gian O(n). Kết quả tuyến tính của mã này phụ thuộc cả thứ tự hệ số góc và thứ tự truy vấn.

## 15. Nếu hoành độ truy vấn không đơn điệu

Giả sử hull đang có:

```text
L_1(x) = 0.
L_2(x) = -x + 5.
```

Tại x bằng 10, L_2 tốt hơn L_1. Có thể bỏ L_1 nếu mọi x tương lai ít nhất 10. Nhưng nếu truy vấn kế tiếp là x bằng 0, L_1 mới tốt hơn.

Đây là phản ví dụ trực tiếp cho việc dùng pop_front khi x có thể giảm.

Nếu hệ số góc vẫn được thêm theo thứ tự, có thể giữ bao đường đầy đủ trong một cấu trúc hỗ trợ truy vấn bằng tìm kiếm nhị phân trên các đoạn tối ưu. Khi đó không xóa vĩnh viễn những đường chỉ vì đã đi qua một hoành độ truy vấn. Cách lưu các điểm đổi đường hoặc cách so sánh cần được thiết kế chính xác, kể cả phần giao điểm và hòa.

Một lựa chọn khác là Li Chao tree trên miền hoành độ thích hợp. Nó tổ chức các đường theo miền truy vấn thay vì dựa vào hoành độ hỏi tăng dần. Thời gian và bộ nhớ phụ thuộc phiên bản, miền tọa độ và cách cấp phát; không giữ nguyên kết luận tuyến tính của deque.

Không thể sửa lỗi truy vấn quay lại bằng cách chỉ đặt lại một biến con trỏ nếu những đường cũ đã bị xóa khỏi bộ nhớ.

## 16. Nếu hệ số góc không theo thứ tự

Bộ lọc ba đường ở cuối deque dựa trên hệ số góc có thứ tự. Nếu một đường mới có hệ số góc nằm giữa những đường cũ, nó không thể được xem như đường tiếp theo ở cuối bao dưới theo công thức đang dùng.

Nếu các đường được biết đầy đủ từ trước và không có phụ thuộc trực tuyến, có thể sắp theo hệ số góc, xử lý trùng và xây bao. Nhưng trong DP, tung độ gốc thường chứa dp[j]; đường j chỉ biết sau khi tính trạng thái j. Việc sắp đường hoặc sắp trạng thái có thể phá điều kiện nguồn `j < i`.

Khi không thể bảo đảm thứ tự, cần một cấu trúc hỗ trợ chèn đường không theo hệ số góc, chẳng hạn một biến thể hull động hoặc Li Chao tree. Phải kiểm tra cả miền hoành độ, kiểu dữ liệu và thao tác hợp lệ mà phiên bản ấy cung cấp.

Nếu h trong bài mẫu không có thứ tự, cả hệ số góc và truy vấn đều có thể mất tính đơn điệu. Không sắp h để cứu deque nếu đề vẫn định nghĩa bước nhảy theo thứ tự vị trí ban đầu.

## 17. Những dạng công thức khác có thể biến đổi

### Tích tuyến tính trực tiếp

```text
dp[i] = p[i] + min_j(dp[j] + q[j] × x[i]).
```

Đường của j:

```text
m_j = q[j].
b_j = dp[j].
```

Hoành độ hỏi là x[i], phần cộng ngoài là p[i]. Cần kiểm tra thứ tự q[j] và x[i] để chọn phiên bản CHT, không chỉ nhận ra có phép nhân.

### Chia tiền tố với chi phí bình phương tổng đoạn

Giả sử có tổng tiền tố S[i] và:

```text
dp[i] = min với 0 ≤ j < i của:
        dp[j] + (S[i] - S[j])² + C.
```

Khai triển tương tự cho:

```text
m_j = -2S[j].
b_j = dp[j] + S[j]².
x_i = S[i].
A_i = S[i]² + C.
```

Nếu các phần tử cộng vào tổng tiền tố không âm, S không giảm, có thể xuất hiện đúng cấu hình đơn điệu như bài mẫu. Nếu phần tử có dấu âm, không còn suy ra thứ tự đó. Điều kiện của dữ liệu quyết định phiên bản cấu trúc.

### Hệ số bình phương chung

Nếu có hằng số a:

```text
dp[i] = min_j(dp[j] + a(x[i] - x[j])² + b(x[i] - x[j]) + c),
```

thì:

```text
A_i = a × x[i]² + b × x[i] + c.
m_j = -2a × x[j].
b_j = dp[j] + a × x[j]² - b × x[j].
```

Dấu của a ảnh hưởng thứ tự hệ số góc và hướng có lợi khi truy vấn. Nếu a bằng 0, mọi đường có cùng hệ số góc 0 và bài có thể rút thành duy trì một giá trị nhỏ nhất. Nếu chuyển mục tiêu sang max, quy tắc giữ đường, loại đường và so sánh phải được chuyển đổi nhất quán.

Không lấy một mẫu deque min rồi chỉ đổi tên thành max. Có thể biến max thành min bằng đổi dấu hàm trong một số trường hợp, nhưng cần tính lại giới hạn và tránh tràn khi đổi dấu giá trị nhỏ nhất của kiểu số nguyên.

### Khi không còn là đường thẳng sau khi tách

Nếu hệ số của x[i]² phụ thuộc j, không thể đưa toàn bộ phần bình phương ra ngoài min như trước. Các nguồn có thể tạo những parabol khác hệ số, và hai hàm có thể cắt nhau nhiều hơn một lần.

Khi ấy công thức tuyến tính và điều kiện loại ba đường trong bài không tự áp dụng. Cần phân tích loại hàm và cấu trúc phù hợp, không gọi mọi tối ưu truy vấn hàm là cùng một đoạn mã CHT.

## 18. Tập nguồn hợp lệ có thể phức tạp hơn mọi j trước i

Bài mẫu giữ mọi trạng thái trước vì chúng không hết hiệu lực. Nếu đề chỉ cho `i - L ≤ j < i`, những đường quá cũ phải được loại khỏi tập nguồn khi i tăng.

Deque CHT trong bài không hỗ trợ xóa một đường bất kỳ theo thời gian. Việc một đường nằm giữa hull không có nghĩa có thể xóa nó mà không ảnh hưởng bao của những đường còn lại; những đường từng bị loại do nó cũng có thể cần xem lại khi nó hết hiệu lực.

Tương tự, nếu chỉ một nhóm j thỏa điều kiện tài nguyên hoặc tọa độ, một hull duy nhất chứa mọi đường quá khứ có thể trả nguồn không hợp lệ. Có thể cần nhiều hull hoặc một cấu trúc tổ chức tập nguồn khác, với phân tích riêng về thời gian và bộ nhớ.

Nhận diện `m_j x_i + b_j` là bước quan trọng, nhưng chưa giải quyết mọi điều kiện lọc nguồn. Trước mỗi truy vấn, phải biết chính xác những đường nào được phép tham gia.

## 19. Truy vết và xử lý hòa

Nếu cần in một hành trình, mỗi Line có thể giữ thêm chỉ số nguồn j. Query trả cả giá trị và chỉ số đường được chọn. Khi tính dp[i], lưu `parent[i] = j`.

Từ vị trí n - 1, lần theo parent về 0 rồi đảo thứ tự. Mọi parent nhỏ hơn chỉ số hiện tại vì đường chỉ được thêm sau khi trạng thái đó đã được tính, nên không tạo chu trình truy vết.

Các quy tắc loại đường trong bài chỉ bảo toàn giá trị min. Khi ba đường giao cùng một điểm hoặc hai đường trùng nhau, bỏ một đường có thể bỏ một tiền nhiệm khác nhưng vẫn còn một đường đạt cùng chi phí.

Vì vậy:

- Nếu chỉ cần một hành trình tối ưu, có thể giữ một đại diện khi hòa.
- Nếu cần số hành trình tối ưu, bỏ đường hòa tùy ý có thể làm mất số cách.
- Nếu cần ít bước nhất trong số các hành trình rẻ nhất, giá trị phụ và quy tắc chọn cần được đưa vào so sánh.
- Nếu cần hành trình nhỏ nhất theo thứ tự từ điển, chọn chỉ số nguồn nhỏ hơn ở một so sánh cục bộ chưa chắc đủ; cần chứng minh theo yêu cầu ấy.

Không suy ra số phương án tối ưu từ số đường còn trong hull. Hull là tập đại diện hàm cần cho truy vấn, không phải danh sách mọi lịch sử tối ưu.

## 20. Tự kiểm tra phép biến đổi trước khi kiểm tra hull

Có hai nhóm lỗi độc lập:

```text
Nhóm 1: công thức đường không tương đương DP gốc.
Nhóm 2: hull không trả đúng min của các đường được thêm.
```

Để tách chúng trên dữ liệu nhỏ:

1. Tính dp bằng công thức gốc O(n²).
2. Tính lại bằng công thức đã khai triển nhưng vẫn quét mọi j, không dùng hull.
3. So sánh hai bản để kiểm tra hệ số, hạng tử và cơ sở.
4. Sau khi hai bản đồng ý, so sánh bản hull với bản quét đường.

Nếu bản gốc và bản khai triển khác nhau, sửa đại số hoặc kiểu số trước. Nếu hai bản quét đúng mà hull sai, xem thứ tự slope, thứ tự x, điều kiện loại đường và đường trùng slope.

Có thể ghi ra đường của từng nguồn j và giá trị của nó tại một truy vấn bị sai. Khi mọi đường đều cho số đúng nhưng query chọn sai, vấn đề nằm ở việc giữ hoặc tìm đường trong hull.

## 21. Các ca kiểm thử có chủ đích

### Ca cho chương trình bài mẫu

| h | C | Đáp án | Điều cần kiểm tra |
|---|---:|---:|---|
| `[7]` | 5 | 0 | Không cần nhảy và không truy vấn hull rỗng |
| `[1, 4]` | 5 | 14 | Cơ sở và một bước chuyển |
| `[2, 2, 2]` | 7 | 7 | Độ cao bằng nhau, cùng hệ số góc, nhảy thẳng tốt hơn nhiều lần |
| `[2, 2, 2]` | 0 | 0 | Đường trùng và chi phí 0 |
| `[0, 1, 2]` | 0 | 2 | Nhiều bước có thể tốt hơn nhảy thẳng |
| `[0, 1, 2]` | 100 | 104 | Phí cố định lớn có thể làm nhảy thẳng tốt hơn |
| `[1, 3, 4, 7]` | 4 | 26 | Có truy vấn hòa và nhiều đường ứng viên |
| `[0, 1000000000]` | 1000000000000000 | 1001000000000000000 | Bình phương lớn và đáp án vượt 32 bit |

Thêm các dãy có độ cao trùng nhiều, nhiều truy vấn ở cùng x và các khoảng cách rất khác nhau. Các dãy ngẫu nhiên nhỏ được sắp không giảm phù hợp để đối chiếu với công thức O(n²) trong đúng tiền điều kiện của bài.

### Kiểm thử riêng hull

Tạo một danh sách đường có slope không tăng và một danh sách truy vấn x không giảm. Giữ bản tham chiếu bằng quét mọi đường đã thêm tại mỗi truy vấn.

Nên gồm:

- Hull có một đường.
- Hai đường cùng slope, đường mới tốt hơn.
- Hai đường cùng slope, đường mới kém hơn.
- Hai đường hoàn toàn trùng nhau.
- Ba đường có giao điểm theo thứ tự sai, phải bỏ đường giữa.
- Ba đường giao tại cùng một hoành độ.
- Query nằm đúng giao điểm.
- Nhiều lần query cùng x.
- Tung độ gốc và tích chéo lớn nhưng vẫn trong cận kiểu số đã chọn.

Những bài thử không đơn điệu cần được dùng để chứng minh giới hạn hoặc kiểm tra cơ chế phát hiện tiền điều kiện nếu tự bổ sung, không được lấy kết quả đúng tình cờ làm bằng chứng phiên bản deque hỗ trợ chúng.

### Quan hệ phụ để phát hiện lỗi

Trong bài mẫu:

- Nếu mọi độ cao bằng nhau và n lớn hơn 1, đáp án là C do có thể nhảy thẳng.
- Với n bằng 1, đáp án luôn 0 bất kể C.
- Đáp án không âm và không vượt chi phí nhảy thẳng từ đầu đến cuối.
- Tăng C không làm chi phí tối ưu giảm, vì mọi hành trình có cùng hoặc nhiều khoản phí không âm hơn.
- Cộng cùng một hằng số vào mọi độ cao giữ các chênh lệch và đáp án, nếu vẫn nằm trong miền đầu vào. Các hệ số đường thay đổi nhưng kết quả DP phải giữ nguyên.

Các cách thử này là hướng dẫn thực hành cho người học; bài không tuyên bố mã đã được chạy, được chấp nhận trên hệ thống chấm hoặc đo thời gian thực tế.

## 22. Đọc kết quả chấm để khoanh vùng lỗi

| Biểu hiện | Điểm cần xem trước |
|---|---|
| Đúng với n nhỏ nhưng sai ở giá trị lớn | Có tràn tích chéo, bình phương hoặc ép kiểu sau phép nhân không? |
| Sai khi độ cao trùng | Đã xử lý đường cùng slope trước công thức giao điểm chưa? |
| Sai tại các trường hợp hòa | Dấu trong điều kiện bỏ đường có nhất quán với mục tiêu chỉ cần min không? |
| Chỉ sai khi thứ tự đầu vào thay đổi | CHT có đang giả định slope hoặc x đơn điệu mà đề không bảo đảm không? |
| Kết quả gần đúng nhưng lệch nhỏ | Có dùng số thực cho giao điểm hoặc làm tròn điểm đổi đường sai không? |
| Đáp án lớn bất thường | Hệ số `-2h[j]`, tung độ gốc hoặc phần cộng ngoài có sai dấu không? |
| Đáp án quá nhỏ | Có dùng nguồn hiện tại hoặc tương lai, bỏ C, hoặc dùng một đường chưa có dp đúng không? |
| Runtime Error | Có query hull rỗng, truy cập đường thứ hai khi chưa đủ hai đường hoặc đọc h[0] khi n không hợp lệ không? |
| Time Limit Exceeded | Có đang quét lại hull cho mỗi query hoặc chèn lại những đường đã bỏ không? |

Khi mã hull được sao chép từ một quy ước khác, cần kiểm tra đồng thời bốn thứ: min hay max, slope tăng hay giảm, x tăng hay giảm và dấu loại đường. Chỉ đổi một dấu so sánh mà không làm lại lập luận thường tạo những lỗi khó phát hiện bằng ca ngắn.

## 23. Bài tập tự luyện

### Bài 1: lập bảng ánh xạ

Cho công thức:

```text
dp[i] = min với j < i của:
        dp[j] + 3(S[i] - S[j])² + 2(S[i] - S[j]) + 5.
```

Hãy viết phần cộng ngoài, slope, intercept và hoành độ truy vấn. Nếu S không giảm, thứ tự slope thế nào?

### Bài 2: đường trùng hệ số góc

Đã có đường `-4x + 12`. Lần lượt xét thêm:

```text
-4x + 20.
-4x + 7.
```

Với min, đường nào cần giữ? Quy tắc có cần biết x của truy vấn không?

### Bài 3: tìm đường giữa dư thừa

Xét ba đường:

```text
5x,
3x + 4,
x + 6.
```

Tính hai giao điểm liên tiếp, giải thích vì sao đường giữa có thể bỏ. Sau đó kiểm tra tại x bằng 0 và x bằng 3.

### Bài 4: chọn phiên bản cấu trúc

Một DP có slope được thêm giảm dần, nhưng truy vấn x lần lượt là `10`, `0`, `8`. Vì sao cách pop_front của bài không hợp lệ? Cần thay đổi điểm nào trong cách tổ chức truy vấn hoặc cấu trúc, thay vì chỉ đổi công thức đường?

### Bài 5: đối chiếu tay

Với h bằng `[0, 2, 5]`, C bằng 3:

- Tính dp[1], dp[2] từ công thức gốc.
- Viết hai đường cần có trước khi tính dp[2].
- Đánh giá chúng tại x bằng 5 để kiểm tra kết quả khai triển.

### Gợi ý tự đối chiếu

**Bài 1.** Phần ngoài là `3S[i]² + 2S[i] + 5`; slope của j là `-6S[j]`; intercept là `dp[j] + 3S[j]² - 2S[j]`. Hoành độ là S[i]. Khi S không giảm, slope không tăng.

**Bài 2.** Đường tung độ 20 luôn kém đường tung độ 12 nên bỏ. Đường tung độ 7 tốt hơn cả hai nên thay đường cũ. Không cần biết x vì cùng slope làm hiệu hai đường là hằng số.

**Bài 3.** Giao điểm thứ nhất là 2, thứ hai là 1. Đường giữa không có khoảng tốt hơn cả hai. Tại x bằng 0, các giá trị là 0, 4, 6; tại x bằng 3 là 15, 13, 9. Bỏ đường giữa giữ min ở cả hai và, theo lập luận giao điểm, trên toàn miền.

**Bài 4.** Một đường bị bỏ vì không còn tốt ở x ít nhất 10 có thể cần lại tại x bằng 0. Cần giữ hull đủ để tìm kiếm lại theo x, hoặc chọn một cấu trúc như Li Chao phù hợp miền và cách chèn. Không dùng thao tác xóa đầu không đảo ngược trong chuỗi truy vấn này.

**Bài 5.** dp[1] bằng `4 + 3 = 7`; dp[2] là min giữa `25 + 3 = 28` và `7 + 9 + 3 = 19`, nên bằng 19. Hai đường là `0` và `-4x + 11`. Tại x bằng 5, min là -9; cộng `25 + 3` được 19.

Có thể luyện tiếp với [AtCoder: Frog 3](https://atcoder.jp/contests/dp/tasks/dp_z), một bài có chi phí bình phương chênh lệch độ cao và thứ tự độ cao được nêu trong đề. Khi áp dụng mã, cần đọc lại ràng buộc và điều kiện chính xác của đề ấy thay vì suy từ ví dụ trong tài liệu.

Một công thức chứa bình phương hoặc tích chéo chưa tự bảo đảm dùng được deque CHT. Cần tách đúng các thành phần theo i và j, xác định đúng tập đường hợp lệ, rồi chứng minh thứ tự slope và truy vấn. Khi những điều kiện ấy khớp, việc xét mọi nguồn có thể được thay bằng duy trì một bao đường nhỏ hơn với chi phí cộng dồn tuyến tính.