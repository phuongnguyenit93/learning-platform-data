# Đối chiếu hai thứ tự vòng lặp trong CSES 1635 và 1636 bằng bộ tiền có nhiều cách sắp xếp

## 1. Mục tiêu của lượt luyện

CSES 1635 (Coin Combinations I) và CSES 1636 (Coin Combinations II) có dữ liệu gần giống nhau nhưng **khác định nghĩa một cách tạo tổng**. Trong 1635, đổi thứ tự các đồng tiền có thể tạo cách mới. Trong 1636, chỉ số lượng đồng thuộc từng mệnh giá quyết định cách đó.

Sau bài này, bạn cần làm được ba việc:

- Liệt kê bằng tay để phân biệt dãy có thứ tự với tổ hợp không xét thứ tự.
- Giải thích vì sao đổi hai vòng lặp làm thay đổi đối tượng được đếm, dù công thức cập nhật trông giống nhau.
- Viết lời giải, kiểm tra cục bộ và chọn đúng lời giải theo mã đề, thay vì dựa vào việc ví dụ đã khớp.

Không có kết quả chấm trực tuyến nào được giả định trong bài. Khi luyện trên hệ thống chấm, hãy đọc lại định dạng, giới hạn và môi trường chạy của đúng mã đề.

## 2. Đề luyện tự chứa

Có `n` mệnh giá nguyên dương **đôi một khác nhau** `c[0], ..., c[n-1]`. Mỗi mệnh giá được dùng không giới hạn số lần. Hãy đếm số cách tạo tổng `x`, lấy phần dư theo `M = 1_000_000_007`.

Hai phiên bản dùng cùng một đầu vào:

```text
n x
c[0] c[1] ... c[n-1]
```

Mỗi phiên bản in một số nguyên:

- **Phiên bản 1635:** đếm các dãy mệnh giá có tổng bằng `x`; vị trí trong dãy có ý nghĩa.
- **Phiên bản 1636:** đếm các bộ số lượng theo mệnh giá; thứ tự sử dụng không có ý nghĩa.

Các đồng cùng mệnh giá không có nhãn riêng. Chẳng hạn, dùng hai đồng mệnh giá `1` không tạo hai cách bằng việc hoán đổi chính hai đồng đó.

### Ca chính cần tự giải trước

```text
3 4
1 2 3
```

Hãy viết ra tất cả cách trước khi xem phần đối chiếu. Trả lời:

1. `1 + 3` và `3 + 1` là một hay hai cách ở từng phiên bản?
2. Có bao nhiêu dãy khác nhau được tạo từ hai số `1` và một số `2`?
3. Nếu chương trình cho hai phiên bản cùng một đáp án, bạn sẽ kiểm tra dòng nào trước?

## 3. Tự đối chiếu: vì sao đáp án là 7 và 4?

### 3.1. Đếm dãy cho 1635

Bảy dãy có tổng bằng `4` là:

```text
1 + 1 + 1 + 1
1 + 1 + 2
1 + 2 + 1
2 + 1 + 1
2 + 2
1 + 3
3 + 1
```

Đáp án của 1635:

```text
7
```

### 3.2. Đếm bộ số lượng cho 1636

Gom các dãy chỉ khác thứ tự vào cùng một nhóm:

| Bộ tiền, viết theo thứ tự tăng | Số dãy tương ứng ở 1635 |
|---|---:|
| `1 + 1 + 1 + 1` | 1 |
| `1 + 1 + 2` | 3 |
| `2 + 2` | 1 |
| `1 + 3` | 2 |
| Tổng | 7 |

Có bốn hàng lựa chọn tiền, nên đáp án của 1636 là:

```text
4
```

Nhóm có `k_i` đồng thuộc mệnh giá thứ `i`, tổng cộng `k` đồng, có `k! / (k_1! ... k_n!)` dãy khác nhau. Công thức này giúp giải thích bảng nhỏ; không cần dùng giai thừa trong lời giải quy hoạch động.

Điểm mấu chốt: `1635` đếm mọi thứ tự hợp lệ trong từng nhóm, còn `1636` đếm mỗi nhóm đúng một lần.

## 4. Phiên bản 1635: chọn đồng tiền cuối cùng

Đặt `F[s]` là số **dãy có thứ tự** tạo được tổng `s` bằng tất cả mệnh giá.

Khởi tạo:

```text
F[0] = 1
F[s] = 0 với s > 0
```

`F[0] = 1` đại diện cho một dãy rỗng. Đây là điểm xuất phát để khi thêm một đồng có giá trị `c`, tổng `c` nhận được một cách. Nếu khởi tạo toàn bộ bằng `0`, mọi trạng thái sẽ mãi bằng `0`.

Với tổng `s > 0`, tách các dãy theo đồng cuối cùng:

```text
F[s] = tổng F[s - c] với mọi c <= s
```

Tất cả phép cộng đều lấy modulo `M`. Mệnh giá dương bảo đảm `s - c < s`, nên có thể tính các tổng từ nhỏ đến lớn.

### Thứ tự vòng lặp

```text
cho s từ 1 đến x:
    cho từng mệnh giá c:
        nếu c <= s:
            F[s] += F[s - c]
```

### Chứng minh không thiếu, không trùng

Mỗi dãy không rỗng có một đồng cuối cùng xác định. Bỏ đồng cuối `c`, ta được đúng một dãy tạo tổng `s - c`. Ngược lại, nối `c` vào cuối một dãy như vậy tạo đúng một dãy tổng `s`.

Hai nhóm có đồng cuối khác nhau không giao nhau. Trong một nhóm, hai tiền tố khác nhau cũng tạo hai dãy khác nhau. Vì thế cộng số cách của các nhóm là đúng.

### Theo dõi ca chính

| Tổng `s` | Phân tích theo đồng cuối | `F[s]` |
|---:|---|---:|
| 0 | Dãy rỗng | 1 |
| 1 | `F[0]` | 1 |
| 2 | `F[1] + F[0]` | 2 |
| 3 | `F[2] + F[1] + F[0]` | 4 |
| 4 | `F[3] + F[2] + F[1]` | 7 |

Ở `s = 3`, các dãy đã gồm cả `1 + 2` và `2 + 1`. Khi tính tổng tiếp theo, các thứ tự này tiếp tục được bảo toàn.

## 5. Phiên bản 1636: giới hạn tập mệnh giá được dùng

Nếu vẫn dùng trạng thái “mọi dãy tạo tổng `s`” và chọn đồng cuối cùng, ta vẫn đếm thứ tự. Muốn loại thứ tự, cần thêm một ý nghĩa vào trạng thái.

Cố định một thứ tự xét mệnh giá. Đặt `G[i][s]` là số bộ số lượng tạo tổng `s`, chỉ dùng `i` mệnh giá đầu tiên.

```text
G[0][0] = 1
G[0][s] = 0 với s > 0
```

Với mệnh giá đang xét là `c`, mỗi tổ hợp thuộc đúng một trong hai nhóm:

- Không dùng `c`: lấy từ `G[i - 1][s]`.
- Dùng ít nhất một đồng `c`: bỏ một đồng `c`, còn một tổ hợp thuộc `G[i][s - c]`.

Do đó:

```text
G[i][s] = G[i - 1][s] + G[i][s - c]     nếu s >= c
G[i][s] = G[i - 1][s]                  nếu s < c
```

Vế phải của trường hợp có dùng `c` là **hàng hiện tại `i`**, không phải hàng `i - 1`, vì còn được dùng tiếp mệnh giá `c` không giới hạn.

### Nén xuống mảng một chiều

```text
dp[0] = 1
cho từng mệnh giá c:
    cho s từ c đến x, theo chiều tăng:
        dp[s] += dp[s - c]
```

Ngay trước khi cập nhật `dp[s]`:

- `dp[s]` còn là số cách dùng các mệnh giá trước `c`.
- `dp[s - c]` đã là số cách dùng các mệnh giá trước đó **và cả `c`**, vì tổng được duyệt tăng.

Sau khi xử lý xong một mệnh giá, mảng thể hiện đúng một hàng của bảng hai chiều. Đây là bất biến giải thích cả thứ tự hai vòng lặp lẫn chiều duyệt tổng.

### Theo dõi ca chính

Xét mệnh giá theo thứ tự `1`, `2`, `3`:

| Sau bước | `dp[0]` | `dp[1]` | `dp[2]` | `dp[3]` | `dp[4]` |
|---|---:|---:|---:|---:|---:|
| Khởi tạo | 1 | 0 | 0 | 0 | 0 |
| Xét `1` | 1 | 1 | 1 | 1 | 1 |
| Xét `2` | 1 | 1 | 2 | 2 | 3 |
| Xét `3` | 1 | 1 | 2 | 3 | 4 |

Khi xét `3` tại tổng `4`, ta thêm `dp[1] = 1`, tức nhóm gồm một đồng `1` và một đồng `3`. Không có một lượt khác để thêm lại nhóm đó dưới tên `3 + 1`.

Không bắt buộc sắp xếp mệnh giá tăng dần để thuật toán đúng. Chỉ cần xét mỗi mệnh giá đúng một lượt ngoài cùng theo một thứ tự cố định. Sắp xếp giúp bảng diễn giải dễ đọc hơn, không phải bước khử trùng lặp cho các dãy.

## 6. Một dòng cập nhật, ba bài toán khác nhau

| Vòng ngoài | Vòng trong | Đối tượng được đếm |
|---|---|---|
| Tổng `s` tăng | Từng mệnh giá `c` | Dãy có thứ tự, dùng không giới hạn: 1635 |
| Từng mệnh giá `c` | Tổng `s` tăng từ `c` | Tổ hợp không xét thứ tự, dùng không giới hạn: 1636 |
| Từng mệnh giá `c` | Tổng `s` giảm từ `x` về `c` | Chọn mỗi phần tử mệnh giá trong danh sách tối đa một lần: một mô hình khác |

Ở dòng cuối, `dp[s - c]` chưa chứa kết quả dùng `c` của lượt hiện tại, nên không thể dùng đồng đó lần thứ hai. Ví dụ, với chỉ mệnh giá `2`, tổng `4` phải có một cách nếu được dùng không giới hạn. Duyệt giảm lại cho `0`.

Không nên ghi nhớ “đếm cách thì duyệt tăng” như một khẩu quyết độc lập. Hãy ghi rõ trạng thái đang đếm dãy hay bộ số lượng và trạng thái nguồn đã bao gồm mệnh giá hiện tại chưa.

## 7. Cài đặt C++

Hai hàm dưới đây dùng chung cách đọc dữ liệu nhưng không dùng chung ý nghĩa trạng thái. Chương trình đang gọi lời giải cho **1635**. Để chạy **1636**, thay duy nhất lời gọi ở `main` bằng `count1636(coins, x)`; chỉ in một kết quả cho mã đề đang luyện.

```cpp
#include <iostream>
#include <vector>
using namespace std;

constexpr int MOD = 1'000'000'007;

int count1635(const vector<int>& coins, int x) {
    vector<int> dp(x + 1, 0);
    dp[0] = 1;

    for (int s = 1; s <= x; ++s) {
        for (int c : coins) {
            if (c <= s) {
                dp[s] += dp[s - c];
                if (dp[s] >= MOD) dp[s] -= MOD;
            }
        }
    }
    return dp[x];
}

int count1636(const vector<int>& coins, int x) {
    vector<int> dp(x + 1, 0);
    dp[0] = 1;

    for (int c : coins) {
        for (int s = c; s <= x; ++s) {
            dp[s] += dp[s - c];
            if (dp[s] >= MOD) dp[s] -= MOD;
        }
    }
    return dp[x];
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, x;
    cin >> n >> x;
    vector<int> coins(n);
    for (int& c : coins) cin >> c;

    cout << count1635(coins, x) << '\n';
    // Với 1636, thay dòng trên bằng:
    // cout << count1636(coins, x) << '\n';
}
```

### Vì sao phép cộng trên dùng được với `int` 32 bit?

Trước mỗi lần cộng, cả hai số đều thuộc `[0, MOD - 1]`. Tổng lớn nhất là `2_000_000_012`, vẫn nhỏ hơn `2_147_483_647`. Một lần trừ `MOD` là đủ đưa kết quả về khoảng hợp lệ.

Lập luận này chỉ đúng vì ta giảm modulo **sau từng phép cộng**. Nếu cộng dồn một lượt qua nhiều mệnh giá rồi mới lấy modulo bằng một biến `int`, tổng trung gian có thể tràn. Có thể dùng kiểu rộng hơn, nhưng vẫn phải kiểm soát thời điểm giảm modulo.

Cả hai hàm tạo mới mảng trạng thái mỗi lần gọi. Điều này tránh giữ kết quả của ca trước khi chạy nhiều bộ kiểm thử liên tiếp.

## 8. Cài đặt Python để đối chiếu cục bộ

Lưu mã dưới đây thành `coins.py` nếu muốn dùng bộ kiểm tra ở phần sau. Chọn `solve(count1635)` hoặc `solve(count1636)` ở cuối theo đúng mã đề.

```python
import sys

MOD = 1_000_000_007


def count1635(coins, x):
    dp = [0] * (x + 1)
    dp[0] = 1
    for s in range(1, x + 1):
        for c in coins:
            if c <= s:
                value = dp[s] + dp[s - c]
                if value >= MOD:
                    value -= MOD
                dp[s] = value
    return dp[x]


def count1636(coins, x):
    dp = [0] * (x + 1)
    dp[0] = 1
    for c in coins:
        for s in range(c, x + 1):
            value = dp[s] + dp[s - c]
            if value >= MOD:
                value -= MOD
            dp[s] = value
    return dp[x]


def solve(counter):
    data = list(map(int, sys.stdin.buffer.read().split()))
    n, x = data[0], data[1]
    coins = data[2:2 + n]
    print(counter(coins, x))


if __name__ == "__main__":
    solve(count1635)
    # Với 1636, thay lời gọi trên bằng solve(count1636).
```

Python có số nguyên độ chính xác tùy ý nhưng vẫn cần modulo để trả đúng yêu cầu và giữ các phép tính nhỏ. Vòng lặp Python có hằng số thời gian khác C++; đúng độ phức tạp không phải lời bảo đảm qua giới hạn thời gian của một hệ thống chấm cụ thể.

## 9. Thời gian, bộ nhớ và lựa chọn theo ràng buộc

Cả hai thuật toán có thời gian `O(n × x)` và bộ nhớ phụ `O(x)`. Mảng một chiều có `x + 1` ô, không phải bảng `n × x`.

Ví dụ để ước lượng chi phí, nếu `n = 100`, `x = 1_000_000`, số lượt xét có thể lên đến khoảng `100_000_000`. Với ô `int` 32 bit, riêng mảng C++ dùng khoảng `4_000_004` byte; số này chưa tính dữ liệu đầu vào và chi phí tiến trình. Danh sách Python không phải mảng số nguyên 4 byte, nên không được dùng cùng phép tính để kết luận bộ nhớ Python.

Khi đo cục bộ:

1. Dùng đúng đầu vào cho cả hai ngôn ngữ.
2. Tách thời gian đọc khỏi thời gian xử lý nếu đang tìm nút thắt.
3. Ghi phiên bản trình biên dịch hoặc trình thông dịch và mức tối ưu hóa.
4. Đo bộ nhớ của tiến trình, không chỉ ước lượng số ô.
5. Không bỏ modulo để “tăng tốc” rồi coi đó là cùng một thuật toán.

Nếu thời gian chưa đạt, trước tiên xác nhận chương trình thực sự dùng `O(n × x)` thay vì thêm vòng lặp đếm số đồng của từng mệnh giá. Với Python, cần đo trong môi trường gần môi trường chấm trước khi quyết định ngôn ngữ và cách tối ưu.

## 10. Bộ ca nhỏ có chủ đích

Mỗi hàng là một đầu vào độc lập. Không cộng dồn đáp án giữa các hàng.

| Mệnh giá | Tổng | Kết quả 1635 | Kết quả 1636 | Mục tiêu |
|---|---:|---:|---:|---|
| `1, 2, 3` | 4 | 7 | 4 | Phân biệt thứ tự |
| `1, 2` | 3 | 3 | 2 | Phản ví dụ nhỏ: `1+2` và `2+1` |
| `2` | 4 | 1 | 1 | Phát hiện duyệt tổng giảm |
| `2, 4` | 3 | 0 | 0 | Tổng không thể tạo |
| `5` | 5 | 1 | 1 | Đúng một đồng |
| `5, 7` | 1 | 0 | 0 | Mọi mệnh giá đều quá lớn |
| `3, 1, 2` | 4 | 7 | 4 | Hoán vị danh sách đầu vào không đổi đáp án |
| `1, 2, 3` | 0 | 1 | 1 | Kiểm tra cơ sở của hàm DP |

Hàng `x = 0` dùng cho kiểm thử nội bộ ý nghĩa trạng thái. Không tự suy ra nó thuộc miền đầu vào chính thức của đề.

Danh sách mệnh giá trùng nhau không thuộc giả định bài luyện. Nếu đưa `[1, 1, 2]` vào thuật toán như ba loại riêng biệt, số cách sẽ bị đếm theo các loại trùng. Trong một biến thể thật sự cho phép dữ liệu trùng, cần đọc định nghĩa xem đó là các đồng có nhãn, các loại tiền riêng hay chỉ là mệnh giá lặp trước khi quyết định khử trùng.

## 11. Kiểm chứng bằng vét cạn độc lập

Hai bản DP có cấu trúc gần nhau, nên việc chúng “chạy được” không đủ làm bằng chứng. Dùng một bộ đếm vét cạn trên tổng nhỏ:

- Sinh mọi dãy bằng cách nối lần lượt các mệnh giá vào dãy hiện tại.
- Mỗi dãy đạt tổng đích đóng góp một cách cho 1635.
- Sắp xếp các phần tử trong dãy và đưa vào tập hợp để chuẩn hóa; kích thước tập hợp là số cách cho 1636.

Bộ kiểm tra sau nhập hai hàm từ `coins.py`, không gửi dữ liệu lên hệ thống chấm. Chỉ dùng với số nhỏ vì số dãy tăng nhanh.

```python
from itertools import combinations
from coins import count1635, count1636


def brute(coins, x):
    ordered = 0
    groups = set()

    def visit(remaining, path):
        nonlocal ordered
        if remaining == 0:
            ordered += 1
            groups.add(tuple(sorted(path)))
            return
        for c in coins:
            if c <= remaining:
                path.append(c)
                visit(remaining - c, path)
                path.pop()

    visit(x, [])
    return ordered, len(groups)


for size in range(1, 5):
    for coins in combinations(range(1, 5), size):
        for x in range(11):
            expected = brute(coins, x)
            actual = (count1635(coins, x), count1636(coins, x))
            assert actual == expected, (coins, x, expected, actual)

print("Các ca vét cạn nhỏ đã khớp")
```

Ở miền nhỏ trên, số cách chưa chạm modulo, nên có thể so trực tiếp với số đếm nguyên của vét cạn. Nếu mở rộng miền, phải so phần dư tương ứng và cân nhắc chi phí vét cạn trước.

Khi có sai lệch, giữ nguyên bộ mệnh giá, tổng, đáp án chuẩn và đáp án thực tế. Rút gọn bằng cách thử bỏ một mệnh giá hoặc giảm tổng nhưng vẫn giữ sai lệch. Một ca như `[1, 2], x = 3` thường giải thích lỗi thứ tự tốt hơn một đầu vào rất lớn.

## 12. Đọc lỗi và ghi lại lượt luyện

| Biểu hiện | Kiểm tra đầu tiên |
|---|---|
| 1635 cho `4` ở ca chính | Có đang đặt mệnh giá ở vòng ngoài? |
| 1636 cho `7` ở ca chính | Có đang đếm theo đồng cuối và cho phép mọi thứ tự? |
| Cả hai luôn cho `0` | `dp[0]` có bằng `1` không? |
| Chỉ mệnh giá `2`, tổng `4` lại cho `0` | Vòng tổng có đang đi giảm? |
| Ca nhỏ đúng, ca nhiều cách sai | Modulo, kiểu trung gian và vị trí giảm modulo |
| Ca đầu đúng, ca sau sai | Mảng có được khởi tạo lại không? |
| Thời gian vượt giới hạn | Số vòng lặp thực tế, môi trường và thời gian đọc dữ liệu |

Mỗi lượt luyện nên lưu mã đề, định nghĩa cách được đếm, ca phân biệt hai phiên bản, kết quả chạy cục bộ, và nguyên nhân lần sai đầu tiên. Chỉ ghi kết quả chấm thực tế nếu đã có; không đổi “đã khớp bộ ca nhỏ” thành “đã được chấp nhận”.

### Tự kiểm tra cuối bài

Trước khi kết thúc, hãy giải thích bằng lời của mình:

1. Vì sao `F[s - c]` trong 1635 là số dãy hoàn chỉnh của một tổng nhỏ hơn?
2. Vì sao `dp[s - c]` trong 1636 lại thuộc hàng mệnh giá hiện tại khi duyệt tăng?
3. Vì sao đổi thứ tự các mệnh giá đầu vào không làm đổi đáp án, còn đổi thứ tự đồng tiền trong một cách có thể làm đổi đáp án 1635?
4. Vì sao không thể chỉ nhìn vào câu lệnh `dp[s] += dp[s - c]` để biết chương trình đang giải bài nào?

**Kết luận:** thứ tự vòng lặp là cách thực hiện bất biến trạng thái. Tổng ở ngoài hoàn thiện các dãy theo đồng cuối; mệnh giá ở ngoài hoàn thiện các tổ hợp theo tập loại tiền được phép dùng. Hãy xác định điều đang được đếm trước khi viết vòng lặp.

