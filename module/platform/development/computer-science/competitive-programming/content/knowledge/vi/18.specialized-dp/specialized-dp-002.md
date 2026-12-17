# Quy hoạch động bitmask cho tập đã chọn và phần tử cuối

Khi cần sắp xếp hoặc đi qua một tập phần tử nhỏ, vét cạn mọi thứ tự có thể tạo ra số phương án theo giai thừa. Nhiều thứ tự khác nhau lại dẫn đến cùng một tình huống cho phần còn lại: đã dùng cùng một tập phần tử và đang kết thúc tại cùng một phần tử.

Quy hoạch động bitmask khai thác sự trùng nhau đó. Bitmask mã hóa tập đã chọn, còn một chỉ số riêng lưu phần tử cuối. Ta tổng hợp các tiền tố có cùng hai thông tin này thay vì tiếp tục giải lại phần tương lai cho từng thứ tự.

Mẫu trạng thái trọng tâm là:

```text
dp[mask][last]
```

Bài học xây dựng lời giải cho hành trình có chi phí nhỏ nhất đi qua mỗi đỉnh đúng một lần rồi quay về điểm đầu. Sau đó mở rộng sang đường đi không khép kín, đếm phương án, truy vết và phân tích giới hạn thời gian, bộ nhớ.

## 1. Khi nào nên nghĩ đến trạng thái tập đã chọn và phần tử cuối?

Các dấu hiệu thường gặp:

- Số phần tử nhỏ, khoảng hơn chục đến gần hai chục, nhưng không đủ nhỏ để thử mọi hoán vị.
- Mỗi phần tử được dùng tối đa hoặc đúng một lần.
- Quyết định tiếp theo phụ thuộc vào những phần tử còn chưa dùng.
- Chi phí hoặc tính hợp lệ khi nối thêm một phần tử phụ thuộc vào phần tử vừa đứng trước.

Ví dụ, trong một hành trình qua các thành phố, biết thành phố hiện tại chưa đủ vì phải biết thành phố nào đã đi qua. Biết tập thành phố đã đi qua cũng chưa đủ vì chi phí đi tiếp phụ thuộc vị trí hiện tại.

Trong một bài sắp xếp công việc có chi phí chuyển loại, `last` có thể là công việc cuối thay vì một đỉnh đồ thị. Điều quan trọng là vai trò của thông tin, không phải tên đối tượng trong đề.

Một dạng trạng thái theo tập thành phố và điểm kết thúc được trình bày cho bài đếm đường đi Hamilton trong [USACO Guide: Bitmask DP](https://usaco.guide/gold/dp-bitmasks).

## 2. Bitmask biểu diễn chính xác tập nào?

Đánh số các phần tử từ `0` đến `n - 1`. Bit `v` của `mask` bằng `1` khi phần tử `v` đã được chọn hoặc đã đi qua.

Với `n = 4`:

```text
mask = 0101₂ biểu diễn tập {0, 2}.
mask = 0111₂ biểu diễn tập {0, 1, 2}.
mask = 1111₂ biểu diễn toàn bộ tập {0, 1, 2, 3}.
```

Trong chuỗi nhị phân viết thông thường, bit chỉ số `0` nằm bên phải. Đừng nhầm thứ tự hiển thị với chỉ số đỉnh.

Các thao tác dùng trong bài:

```cpp
int bit = 1 << v;

bool contains = (mask & bit) != 0;
int withV = mask | bit;
int withoutV = mask & ~bit;
```

Nếu đã biết bit `v` đang bằng `1`, có thể bỏ nó bằng `mask ^ (1 << v)`. Nếu không biết trước bit có bật hay không, XOR chỉ là đảo bit, có thể thêm phần tử thay vì xóa.

Toàn bộ tập:

```cpp
int stateCount = 1 << n;
int fullMask = stateCount - 1;
```

Mã này dựa trên giới hạn nhỏ của `n` trong đề mẫu. Không dịch `1` vượt khả năng của kiểu số nguyên. Đổi sang một kiểu mask rộng hơn chỉ giải quyết khả năng biểu diễn bit, không giải quyết sự tăng theo hàm mũ của bảng trạng thái.

## 3. Vì sao cần cả `mask` lẫn `last`?

### Chỉ lưu phần tử cuối sẽ mất tập đã dùng

Hai tiền tố cùng kết thúc ở đỉnh `2` có thể đã đi qua các tập khác nhau:

```text
0 → 1 → 2
0 → 3 → 2
```

Ở tiền tố thứ nhất, đỉnh `1` không được chọn tiếp nhưng đỉnh `3` còn có thể chọn. Ở tiền tố thứ hai thì ngược lại. Nếu chỉ lưu `dp[last]`, không xác định được những bước tiếp theo hợp lệ.

### Chỉ lưu tập đã dùng sẽ mất điểm nối

Xét tập đã thăm `{0, 1, 2}`:

```text
Tiền tố P: 0 → 2 → 1, chi phí 4, kết thúc ở 1.
Tiền tố Q: 0 → 1 → 2, chi phí 7, kết thúc ở 2.
```

Nếu còn phải đến đỉnh `3`, với:

```text
cost[1][3] = 100
cost[2][3] = 1
```

thì tiền tố rẻ hơn không dẫn đến phương án rẻ hơn:

```text
P rồi đến 3: 4 + 100 = 104.
Q rồi đến 3: 7 + 1 = 8.
```

Không thể chỉ giữ chi phí nhỏ nhất cho cả tập mà bỏ `last` trong mô hình chi phí nối tổng quát.

### Vì sao không cần lưu toàn bộ thứ tự?

Nếu hai tiền tố có cùng tập đã thăm và cùng điểm cuối:

- Chúng có cùng tập đỉnh chưa thăm.
- Từ điểm cuối đó, chúng có cùng các cạnh có thể đi tiếp.
- Cùng một phần tiếp tục đóng góp cùng chi phí.

Do đó, với mục tiêu tối thiểu hóa tổng chi phí cộng dồn, tiền tố đắt hơn không cải thiện được bất kỳ phần tiếp tục nào. Chỉ cần giữ chi phí nhỏ nhất cho mỗi `(mask, last)`.

Lập luận này dựa trên quy tắc tương lai chỉ phụ thuộc hai thông tin đó. Nếu đề thêm giới hạn số cạnh đặc biệt đã dùng hoặc điều kiện khác chưa suy ra được từ `mask`, `last`, phải xem lại trạng thái.

## 4. Bài toán mẫu: hành trình qua mọi đỉnh và quay về đầu

### Đề bài

Cho đồ thị có hướng với `n` đỉnh đánh số từ `0` đến `n - 1`. Ma trận `cost[u][v]` mô tả chi phí đi trực tiếp từ `u` đến `v`:

- `cost[u][v] = -1` nghĩa là không có cạnh trực tiếp.
- Giá trị không âm nghĩa là có cạnh với chi phí đó.
- `cost[u][u] = 0` trên đường chéo.

Bắt đầu ở đỉnh `0`, đi qua mỗi đỉnh khác đúng một lần, sau đó quay về `0`. Không đi lại các đỉnh đã thăm trước khi hoàn thành, ngoại trừ lần trở về `0` ở cuối.

Tìm tổng chi phí nhỏ nhất hoặc in `-1` nếu không có hành trình hợp lệ. Với `n = 1`, hành trình không cần di chuyển và có chi phí `0`.

Ràng buộc:

```text
1 ≤ n ≤ 18
Chi phí mỗi cạnh có mặt nằm trong 0..10^9.
```

Đầu vào gồm `n`, sau đó là ma trận `n × n`. Đầu ra là một số nguyên.

Ví dụ:

```text
Input
4
0 2 1 -1
-1 0 5 100
-1 3 0 1
1 -1 -1 0

Output
9
```

Hành trình tối ưu:

```text
0 → 1 → 2 → 3 → 0
Chi phí = 2 + 5 + 1 + 1 = 9.
```

Hành trình `0 → 2 → 1 → 3 → 0` có chi phí `1 + 3 + 100 + 1 = 105`.

Các cạnh có hướng nên không được mặc định `cost[u][v] = cost[v][u]`. Chi phí bằng `0` vẫn là một cạnh hợp lệ; chỉ `-1` biểu diễn không có cạnh.

## 5. Định nghĩa trạng thái cho một đường đi chưa khép kín

Đặt:

```text
dp[mask][v] = chi phí nhỏ nhất của một đường đi:
              - bắt đầu tại đỉnh 0;
              - thăm đúng các đỉnh có bit 1 trong mask;
              - mỗi đỉnh trong tập được thăm đúng một lần;
              - kết thúc tại v.
```

Trạng thái này chưa tính lần quay về đỉnh `0`. Việc tách bước khép hành trình ra cuối giúp bảo đảm không quay về quá sớm.

Những điều kiện cấu trúc cần có:

```text
Bit 0 của mask phải bật.
Bit v của mask phải bật.
```

Ngoài ra, vì đường đi bắt đầu ở `0` và không được quay lại trước khi hoàn thành, trạng thái kết thúc ở `0` chỉ khả thi tại mask ban đầu `{0}` trong quá trình DP này.

Khởi tạo:

```text
dp[1 << 0][0] = 0.
Mọi trạng thái còn lại = INF.
```

`INF` biểu diễn không có đường đi hợp lệ theo định nghĩa, không phải chi phí bằng `0`. Khởi tạo toàn bộ bảng bằng `0` sẽ tạo hàng loạt tiền tố không tồn tại.

### Vì sao không cần thêm số đỉnh đã thăm?

Số đỉnh đã thăm chính là số bit `1` trong `mask`. Số cạnh của đường đi chưa khép bằng số bit đó trừ `1`.

Nếu thêm một chiều chỉ để lưu lại số lượng này, nó không phân biệt thêm trạng thái nào. Tập cụ thể vẫn cần được giữ, còn số lượng của tập đã suy ra được.

## 6. Chuyển trạng thái bằng cách chọn đỉnh tiếp theo

Từ trạng thái khả thi `(mask, v)`, chọn đỉnh `u` thỏa:

```text
u chưa nằm trong mask.
Có cạnh trực tiếp v → u.
```

Đặt:

```text
nextMask = mask | (1 << u).
```

Cập nhật:

```text
dp[nextMask][u]
    = min(dp[nextMask][u], dp[mask][v] + cost[v][u]).
```

Vì `u` chưa được thăm, phép thêm bit làm số đỉnh đã thăm tăng đúng một. Bit `0` đã bật ngay từ đầu nên quy tắc này không cho chọn lại đỉnh `0` trong các bước mở rộng.

### Dạng bỏ phần tử cuối

Có thể viết công thức tương đương cho `v` khác `0`:

```text
previousMask = mask bỏ bit v.

dp[mask][v] = min của:
              dp[previousMask][u] + cost[u][v]
```

với `u` nằm trong `previousMask`, có cạnh `u → v` và nguồn khả thi.

Dạng thêm đỉnh phù hợp với việc đẩy kết quả từ trạng thái hiện tại. Dạng bỏ đỉnh cuối phù hợp với việc kéo từ các trạng thái nguồn. Cả hai cần cùng định nghĩa trạng thái và cùng cơ sở.

## 7. Thứ tự duyệt mask có hợp lệ không?

Mỗi chuyển thêm một bit trước đó bằng `0`, nên:

```text
nextMask > mask.
```

Vì vậy, duyệt mask theo giá trị số nguyên tăng dần bảo đảm mọi phép chuyển đi tới một mask được xử lý sau. Không cần các mask liên tiếp phải có số bit tăng dần; chỉ cần mọi cạnh chuyển tôn trọng thứ tự đang chọn.

Một cách khác là duyệt theo số bit `1`: tính xong các tập có `k` đỉnh rồi mới đến các tập có `k + 1` đỉnh.

Đồ thị đầu vào có thể có chu trình, nhưng đồ thị **trạng thái** ở đây không có chu trình vì mỗi bước tăng số đỉnh đã thăm. Chính điều này cho phép dùng DP theo thứ tự mà không phải lặp đến khi ổn định.

## 8. Khép hành trình sau khi thăm đủ

Gọi:

```text
fullMask = (1 << n) - 1.
```

Sau khi đi qua mọi đỉnh, đường đi kết thúc ở một đỉnh `v`. Muốn có hành trình quay về đầu, phải có cạnh `v → 0`.

Đáp án là:

```text
min(dp[fullMask][v] + cost[v][0])
```

trên các `v` có nguồn khả thi và có cạnh quay về.

Không lấy `dp[fullMask][0]` làm đáp án cho cách định nghĩa hiện tại. Với `n > 1`, DP không cho trở lại `0` trong các bước mở rộng, nên ô đó không đại diện cho hành trình hoàn chỉnh.

Cũng không chỉ lấy `min(dp[fullMask][v])`: một đường đi qua đủ đỉnh có thể không có cạnh về `0`, hoặc có chi phí quay về rất lớn.

Với `n = 1`, nguồn ban đầu đã là toàn bộ tập. Đường chéo `cost[0][0] = 0` giúp công thức kết thúc cho kết quả `0`, phù hợp quy ước không cần di chuyển của đề.

## 9. Chương trình C++17 hoàn chỉnh

Bảng được lưu liên tục trong một vector. Ô `(mask, last)` nằm tại chỉ số `mask × n + last`.

```cpp
#include <algorithm>
#include <iostream>
#include <limits>
#include <vector>

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

    int n;
    std::cin >> n;

    std::vector<std::vector<long long>> cost(
        n, std::vector<long long>(n));
    for (int u = 0; u < n; ++u) {
        for (int v = 0; v < n; ++v) {
            std::cin >> cost[u][v];
        }
    }

    int stateCount = 1 << n;
    int fullMask = stateCount - 1;
    const long long INF = std::numeric_limits<long long>::max() / 4;

    std::vector<long long> dp(
        static_cast<std::size_t>(stateCount) * n, INF);

    auto index = [n](int mask, int last) -> std::size_t {
        return static_cast<std::size_t>(mask) * n + last;
    };

    dp[index(1, 0)] = 0;

    for (int mask = 1; mask < stateCount; ++mask) {
        if ((mask & 1) == 0) {
            continue;
        }

        for (int last = 0; last < n; ++last) {
            if ((mask & (1 << last)) == 0) {
                continue;
            }

            long long current = dp[index(mask, last)];
            if (current == INF) {
                continue;
            }

            for (int next = 0; next < n; ++next) {
                int bit = 1 << next;
                if ((mask & bit) != 0) {
                    continue;
                }
                if (cost[last][next] == -1) {
                    continue;
                }

                int nextMask = mask | bit;
                std::size_t destination = index(nextMask, next);
                dp[destination] = std::min(
                    dp[destination], current + cost[last][next]);
            }
        }
    }

    long long answer = INF;
    for (int last = 0; last < n; ++last) {
        long long pathCost = dp[index(fullMask, last)];
        if (pathCost == INF || cost[last][0] == -1) {
            continue;
        }
        answer = std::min(answer, pathCost + cost[last][0]);
    }

    std::cout << (answer == INF ? -1 : answer) << '\n';
    return 0;
}
```

### Những lựa chọn cài đặt gắn với ràng buộc

- `n ≤ 18` làm các biểu thức `1 << n` và `1 << vertex` nằm trong miền an toàn của kiểu số nguyên dùng cho mask trong chương trình.
- Chỉ số vector dùng `std::size_t`; phép nhân số mask với số đỉnh được chuyển sang kiểu này trước khi cấp phát và truy cập.
- Tổng chi phí của hành trình có nhiều nhất `18` cạnh, mỗi cạnh tối đa `10^9`, nên có thể vượt số nguyên có dấu 32 bit. Dùng `long long` cho chi phí.
- Không cộng từ nguồn `INF`, tránh tạo ứng viên không hợp lệ từ trạng thái không tồn tại.
- Mã đọc đúng chiều `cost[last][next]` khi mở rộng và `cost[last][0]` khi quay về.

## 10. Theo dõi các trạng thái quan trọng trong ví dụ

Ban đầu:

```text
dp[0001][0] = 0.
```

Sau một cạnh:

```text
dp[0011][1] = 2, từ 0 → 1.
dp[0101][2] = 1, từ 0 → 2.
```

Khi đã thăm tập `{0, 1, 2}`:

```text
dp[0111][1] = 1 + 3 = 4, từ 0 → 2 → 1.
dp[0111][2] = 2 + 5 = 7, từ 0 → 1 → 2.
```

Hai trạng thái này cùng mask nhưng phải giữ riêng điểm cuối.

Nối đỉnh `3`:

```text
Từ last = 1: 4 + 100 = 104.
Từ last = 2: 7 + 1 = 8.
```

Do đó:

```text
dp[1111][3] = 8.
```

Cuối cùng cộng cạnh `3 → 0` có chi phí `1`, được `9`.

Những tiền tố đến đỉnh `3` trước khi thăm đủ các đỉnh còn lại không thể đi tiếp trong đồ thị ví dụ, vì từ `3` chỉ có cạnh về `0`. Chúng không tạo trạng thái toàn bộ tập. DP tự giữ chúng là các nhánh không dẫn đến lời giải mà không cần đoán trước thứ tự tối ưu.

## 11. Chứng minh tính đúng đắn

Ta chứng minh theo số đỉnh trong mask rằng mỗi ô hữu hạn lưu đúng chi phí tối thiểu theo định nghĩa.

**Cơ sở.** Tập chỉ có đỉnh `0` được đạt bằng đường đi không có cạnh, chi phí `0`. Không có trạng thái một đỉnh khác nào bắt đầu từ `0` mà thăm đúng tập đó. Khởi tạo đúng.

**Tính hợp lệ của mỗi chuyển.** Từ một đường đi hợp lệ đến `last`, chỉ chọn `next` chưa có trong mask và có cạnh trực tiếp. Nối cạnh đó tạo đường đi bắt đầu ở `0`, thăm đúng tập mới, không lặp đỉnh và kết thúc ở `next`. Chi phí ứng viên bằng chi phí đường cũ cộng cạnh mới.

**Tính đầy đủ.** Xét bất kỳ đường đi hợp lệ của một trạng thái không phải cơ sở. Bỏ đỉnh cuối cùng và cạnh đi vào nó, ta có đường đi hợp lệ của một trạng thái nhỏ hơn đúng một đỉnh. Theo giả thiết quy nạp, DP đã giữ chi phí không lớn hơn tiền tố đó. Phép chuyển từ trạng thái trước đến đỉnh cuối được xét, nên DP không bỏ sót khả năng đạt chi phí tối ưu.

**Tính tối ưu khi gộp.** Các đường đi cùng `(mask, last)` có cùng những phần tiếp tục hợp lệ và cùng chi phí cho từng phần tiếp tục. Giữ đường rẻ nhất không làm mất lời giải tối ưu sau này.

Vậy bảng DP đúng. Mọi hành trình hợp lệ qua đủ đỉnh có một cạnh cuối quay về `0`; bỏ cạnh ấy để lại một đường đi được biểu diễn ở `dp[fullMask][last]`. Ngược lại, mỗi trạng thái toàn bộ tập có cạnh quay về tạo một hành trình hợp lệ. Lấy nhỏ nhất sau khi cộng cạnh quay về cho đúng đáp án.

## 12. Phân tích độ phức tạp và dung lượng thực tế

Có `2^n` mask, mỗi mask có tối đa `n` giá trị điểm cuối. Mỗi trạng thái xét tối đa `n` đỉnh tiếp theo.

```text
Thời gian xấu nhất: O(n² × 2^n).
Bộ nhớ bảng DP:    O(n × 2^n).
Ma trận cạnh:      O(n²).
```

Độ phức tạp này vẫn theo hàm mũ. Số đỉnh nhỏ là điều kiện quan trọng, không phải chi tiết phụ của đề.

Nếu mỗi giá trị chi phí chiếm 8 byte:

| `n` | Số ô `n × 2^n` | Dữ liệu bảng DP |
|---:|---:|---:|
| 16 | 1048576 | 8 MiB |
| 18 | 4718592 | 36 MiB |
| 20 | 20971520 | 160 MiB |

Các số trên là dung lượng phần tử của bảng theo giả định kiểu dữ liệu. Bộ nhớ toàn chương trình còn có ma trận cạnh, cấu trúc chứa, vùng cấp phát và những dữ liệu khác. Đây không phải số đo bộ nhớ khi chạy.

Chương trình bỏ qua mask không chứa đỉnh đầu, điểm cuối không nằm trong mask và trạng thái `INF`, nên giảm công việc thực tế. Tuy nhiên, vector vẫn cấp đủ `n × 2^n` ô. Bỏ qua trạng thái trong vòng lặp không tự làm giảm dung lượng đã cấp.

Với `n = 18`, biểu thức thô `n² × 2^n` tương ứng khoảng 85 triệu cặp kiểm tra trong cách đếm toàn bộ miền. Điều này chỉ giúp đánh giá quy mô; không phải cam kết thời gian chạy. Cần đối chiếu giới hạn chấm, số cạnh, thư viện và cách cài đặt.

## 13. Những cách cải thiện cài đặt có căn cứ

### Chỉ duyệt cạnh có thật

Trên đồ thị thưa, có thể lưu danh sách các đỉnh kề ra và chỉ xét cạnh từ `last`. Điều này giảm việc kiểm tra những cạnh không tồn tại. Trường hợp đồ thị dày vẫn giữ bậc xấu nhất như trên.

### Giảm miền mask bằng cách cố định đỉnh đầu

Đỉnh `0` luôn được thăm. Có thể chỉ dùng `n - 1` bit cho các đỉnh còn lại, với trạng thái ban đầu mask rỗng và điểm cuối `0`.

Cách này giảm số mask khoảng một nửa, nhưng phải đổi ánh xạ giữa đỉnh và bit một cách nhất quán. Không xóa bit `0` trong công thức cũ rồi tiếp tục dùng mọi chỉ số như chưa thay đổi.

### Lưu bảng liên tục

Vector một chiều như chương trình mẫu tránh tạo riêng một vector cho từng mask. Nó vẫn có cùng số ô về mặt toán học, nhưng cách cấp phát và truy cập đơn giản, dễ ước lượng dung lượng.

### Không nén thành một giá trị cho mỗi điểm cuối

Các trạng thái cùng `last` nhưng khác `mask` có tập đỉnh còn lại khác nhau. Chỉ giữ `dp[last]` sẽ làm mất ràng buộc không lặp đỉnh.

Nếu muốn lưu theo từng lớp số bit, cần tổ chức tất cả mask của lớp đó và ánh xạ trạng thái giữa các lớp. Không thể chỉ dùng hai hàng dài `n` như bài xử lý từng vật theo một thứ tự cố định.

### Không lưu mọi hoán vị dẫn tới một trạng thái

Với mục tiêu chỉ tìm chi phí nhỏ nhất, một giá trị cho mỗi `(mask, last)` là đủ. Nếu cần một hành trình, lưu thông tin tiền nhiệm hoặc truy ngược từ bảng giá trị, không cần giữ một vector đường đi tại mọi ô.

## 14. Khôi phục một hành trình tối ưu

Trong lúc cập nhật, nếu ứng viên cải thiện ô đích, có thể lưu:

```text
parent[nextMask][next] = last.
```

Khi đã tìm được điểm cuối cho đáp án nhỏ nhất trước cạnh quay về:

1. Bắt đầu với `mask = fullMask` và `last` đó.
2. Ghi nhận `last`.
3. Lấy đỉnh trước từ `parent[mask][last]`.
4. Xóa bit của đỉnh cuối hiện tại để thu được mask trước.
5. Tiếp tục đến trạng thái cơ sở `{0}, 0`.
6. Đảo dãy đỉnh rồi thêm `0` để biểu diễn lần quay về cuối.

Chỉ truy vết khi đáp án khả thi. Khi có nhiều ứng viên hòa chi phí, chọn một tiền nhiệm bất kỳ đáp ứng yêu cầu in một hành trình; các yêu cầu phụ như thứ tự từ điển cần xử lý riêng.

### Có thể không lưu bảng cha không?

Nếu giữ toàn bộ bảng giá trị, từ ô `(mask, v)` có thể thử các đỉnh trước `u` trong `mask` bỏ `v`, tìm một nguồn khả thi thỏa:

```text
dp[mask bỏ v][u] + cost[u][v] = dp[mask][v].
```

Có ít nhất một nguồn như vậy cho ô khả thi không phải cơ sở. Cách này dùng thêm thời gian truy ngược, tối đa `O(n²)` lần thử theo cách trực tiếp, nhưng không cần một bảng cha cùng số ô với DP.

Nếu lưu bảng cha, phải tính dung lượng đó vào tổng bộ nhớ. Kiểu và dấu hiệu tiền nhiệm cần đủ biểu diễn mọi đỉnh và trạng thái chưa có cha.

## 15. Đổi câu hỏi: đường đi, đếm và khả thi

### Đường đi không quay về đầu

Nếu cần bắt đầu ở `0`, thăm mọi đỉnh rồi được kết thúc tùy ý:

```text
Đáp án = min(dp[fullMask][v]) trên mọi v.
```

Nếu bắt buộc kết thúc ở đỉnh `target`:

```text
Đáp án = dp[fullMask][target].
```

Không cộng cạnh quay về. Một đường đi qua đủ đỉnh có thể tồn tại trong khi hành trình khép kín không tồn tại.

### Đếm đường đi Hamilton

Đổi giá trị lưu thành:

```text
ways[mask][last] = số thứ tự đường đi hợp lệ
                   bắt đầu ở 0, thăm đúng mask, kết thúc tại last.
```

Khởi tạo `ways[1][0] = 1`, các ô khác bằng `0`. Mỗi cạnh tới đỉnh chưa thăm chuyển số cách từ nguồn bằng phép cộng. Các tiền tố khác thứ tự có thể dẫn tới cùng ô và đều cần được tính nếu đề phân biệt chúng.

Nếu có modulo, số cách lưu bằng `0` không tự chứng minh trạng thái không thể đạt được. Nếu đề phân biệt nhiều cạnh song song là các lựa chọn khác nhau, phải giữ cả số lựa chọn cạnh khi đếm; ma trận chỉ lưu có hoặc không có cạnh có thể làm mất thông tin đó.

Bài luyện [CSES: Hamiltonian Flights](https://cses.fi/problemset/task/1690/) yêu cầu đếm các hành trình một chiều bắt đầu ở thành phố đầu, kết thúc ở thành phố cuối và đi qua mỗi thành phố đúng một lần. Khi chuyển từ bài mẫu sang bài này, cần đổi mục tiêu từ min sang đếm và bỏ bước quay về đầu.

### Chỉ kiểm tra tồn tại

Có thể dùng giá trị Boolean và OR các nguồn chuyển. Nếu đã có bảng chi phí nhỏ nhất đúng mô hình, một ô khác `INF` cũng cho biết tồn tại đường đi tới trạng thái đó.

Không dùng cùng một kiểu khởi tạo cho cả ba mục tiêu: số cách của cơ sở là `1`, chi phí của cơ sở là `0`, còn trạng thái không đạt phải có dấu hiệu phù hợp với phép tổng hợp.

## 16. Phân biệt tập đã chọn với thứ tự đang được đếm

Một mask chỉ biểu diễn một tập, nhưng `dp[mask][last]` có thể tổng hợp nhiều thứ tự của tập đó.

Ví dụ, các đường:

```text
0 → 1 → 2 → 3
0 → 2 → 1 → 3
```

có cùng mask toàn bộ tập và cùng điểm cuối `3`. Trong bài tối ưu, giữ chi phí nhỏ hơn. Trong bài đếm thứ tự đường đi, cần cộng cả hai nếu đều hợp lệ.

Không kết luận “một mask là một phương án”. Mask là một phần của khóa trạng thái, còn số phương án mà ô đại diện phụ thuộc định nghĩa giá trị và phép gộp.

Cũng không mặc định mọi bài dùng tập đều cần `last`. Trong bài ghép công việc theo thứ tự người cố định, người tiếp theo có thể suy ra từ số công việc đã chọn, và chi phí chỉ phụ thuộc người đó với công việc mới. Khi ấy `dp[mask]` có thể đủ vì không có chi phí nối phụ thuộc công việc cuối. Thành phần `last` chỉ có ích khi nó lưu một thông tin ảnh hưởng đến tương lai.

## 17. Những thay đổi mô hình dễ gây sai

### Đi qua đúng một lần khác với có thể đi qua nhiều lần

Bài mẫu dùng cạnh trực tiếp và cấm lặp đỉnh. Không tự thay `cost[u][v]` bằng chi phí đường ngắn nhất qua các đỉnh trung gian rồi giữ nguyên ý nghĩa “mỗi đỉnh đúng một lần”. Đường ngắn nhất ấy có thể đi qua một đỉnh đã thăm hoặc đỉnh sẽ được chọn ở bước khác.

Nếu đề chỉ yêu cầu ghé các địa điểm quan trọng và cho phép đi qua đỉnh trung gian nhiều lần, mô hình có thể khác. Cần phát biểu rõ đâu là một bước của hành trình và những đỉnh nào thuộc tập mask.

### Chi phí cạnh không tự có tính đối xứng

Trong đồ thị có hướng, một chiều có thể tồn tại mà chiều ngược lại không tồn tại. Đặc biệt, lúc khép hành trình phải đọc cạnh từ điểm cuối về `0`, không đọc chiều ngược.

### Không suy ra số lượng chu trình từ số lượng đường đi bằng một phép chia tùy ý

Cố định điểm đầu giúp loại việc biểu diễn cùng một chu trình bằng nhiều vị trí bắt đầu. Việc hai hướng đi ngược nhau có được coi là cùng một phương án hay không phụ thuộc đề và tính có hướng của đồ thị. Cần xác định quy tắc đếm trước khi áp dụng bất kỳ phép chia đối xứng nào.

### Ràng buộc phụ có thể cần trạng thái phụ

Nếu chi phí tương lai phụ thuộc một đại lượng chưa xác định bởi mask và last, hai tiền tố cùng khóa chưa chắc thay thế được cho nhau. Ví dụ, giới hạn số lần dùng một loại cạnh đặc biệt có thể đòi hỏi thêm số lần đã dùng hoặc một mô hình tương đương.

## 18. Thiết kế ca kiểm thử

### Các ca nhỏ có mục đích

| Trường hợp | Kết quả hoặc điều cần kiểm tra |
|---|---|
| `n = 1`, ma trận `[0]` | Chi phí `0` theo quy ước |
| Hai đỉnh, chi phí `0 → 1` là `3`, `1 → 0` là `5` | Đáp án `8` |
| Hai đỉnh, thiếu một chiều cần thiết | Không có hành trình khép kín |
| Có đường qua đủ đỉnh nhưng không có cạnh quay về | Phải in `-1`, không trả chi phí đường đi |
| Các cạnh có mặt có chi phí `0` | Không được nhầm `0` thành không có cạnh |
| Đồ thị có hướng bất đối xứng | Kiểm tra đúng chiều khi mở rộng và quay về |
| Mọi cạnh giữa các đỉnh khác nhau đều có chi phí `1` | Với `n > 1`, đáp án hành trình là `n` |
| Ví dụ bốn đỉnh của bài | Đáp án `9`, phát hiện bỏ thông tin điểm cuối |
| Chi phí gần `10^9`, nhiều đỉnh | Kiểm tra kiểu dữ liệu tổng |

Một ví dụ chỉ có đường đi mà không có hành trình quay về:

```text
3
0 2 -1
-1 0 3
-1 -1 0
```

Đường `0 → 1 → 2` có chi phí `5`, nhưng đáp án bài hành trình là `-1` vì thiếu cạnh `2 → 0`.

### Đối chiếu bằng vét cạn hoán vị nhỏ

Với số đỉnh nhỏ:

1. Cố định đỉnh `0` ở đầu.
2. Duyệt mọi hoán vị của các đỉnh `1..n - 1`.
3. Kiểm tra từng cạnh giữa các đỉnh liên tiếp và cạnh cuối về `0`.
4. Bỏ phương án có cạnh thiếu, cộng chi phí các phương án hợp lệ và lấy nhỏ nhất.
5. So sánh với DP trên cùng ma trận.

Có thể sinh đồ thị đủ cạnh, đồ thị thưa, chi phí bằng nhau và nhiều cạnh `0`. Khi tìm thấy khác biệt, lưu đầu vào cùng hạt giống nếu có, rồi rút gọn số đỉnh hoặc số cạnh để thấy lỗi mô hình.

### Bất biến hỗ trợ tìm lỗi

```text
Trạng thái khả thi luôn có bit 0 và bit last bật.
Mỗi chuyển chỉ thêm một đỉnh chưa có.
Mask đích luôn lớn hơn mask nguồn trong cách duyệt của chương trình.
Không có trạng thái kết thúc tại 0 ngoài cơ sở trong phần mở rộng.
Chỉ khép hành trình sau khi đã có fullMask.
```

Những gợi ý này là quy trình kiểm thử cho người học; tài liệu không tuyên bố chương trình đã được chạy hoặc chấp nhận trên một hệ thống chấm cụ thể.

## 19. Khoanh vùng kết quả từ hệ thống chấm

| Biểu hiện | Câu hỏi nên kiểm tra |
|---|---|
| Đáp án quá nhỏ | Có khởi tạo trạng thái không tồn tại bằng `0`, đi lại đỉnh hoặc bỏ chi phí quay về không? |
| Không tìm thấy hành trình dù có | Bit đầu, bit điểm cuối, chiều cạnh và điều kiện thêm đỉnh có đúng không? |
| Sai trên đồ thị có cạnh `0` | Có dùng `0` làm dấu hiệu không có cạnh không? |
| Sai trên đồ thị có hướng | Có đảo `cost[u][v]` thành `cost[v][u]` không? |
| Sai ở đỉnh đơn | Quy ước `n = 1` đã được xử lý nhất quán chưa? |
| Runtime Error | Kích thước bảng, chỉ số phẳng, độ dịch bit hoặc dung lượng cấp phát có vượt giới hạn không? |
| Memory Limit Exceeded | Đã nhân cả `2^n`, `n` và kích thước mỗi ô chưa? Có lưu thêm bảng cha hoặc vector đường đi tại mọi ô không? |
| Time Limit Exceeded | Số đỉnh có phù hợp DP hàm mũ không? Có duyệt cạnh thiếu, trạng thái không hợp lệ hoặc sao chép đường đi quá nhiều không? |

Nếu lỗi chỉ xuất hiện sau tối ưu bộ nhớ hoặc đổi cách mã hóa đỉnh đầu, so sánh từng trạng thái trên một đồ thị rất nhỏ với bản trực tiếp. Sai lệch ánh xạ giữa bit và đỉnh thường khó nhận ra nếu chỉ nhìn đáp án cuối.

## 20. Bài tập tự luyện

### Bài 1: tính các trạng thái toàn bộ tập

Cho ma trận:

```text
3
0 2 7
3 0 4
5 1 0
```

- Tính `dp[111₂][1]` và `dp[111₂][2]`.
- Tính chi phí hành trình tối ưu quay về `0`.
- Có bao nhiêu thứ tự của hai đỉnh còn lại đạt chi phí tối ưu?

### Bài 2: tìm trạng thái thiếu

Một lời giải lưu `best[mask]`, luôn giữ tiền tố có chi phí nhỏ nhất trong số mọi điểm cuối. Dùng ví dụ bốn đỉnh của bài để chỉ ra trạng thái nào làm mất tiền tố cần cho lời giải tối ưu.

### Bài 3: đổi điểm kết thúc

Đồ thị có hướng đầy đủ trên bốn đỉnh, giữa mọi hai đỉnh khác nhau đều có một cạnh. Bắt đầu tại `0`.

- Có bao nhiêu đường đi thăm mỗi đỉnh đúng một lần và kết thúc tại `3`?
- Có bao nhiêu thứ tự hành trình khép kín về `0` nếu phân biệt hướng và thứ tự đi?

### Bài 4: ước lượng bộ nhớ

Một bảng có `n × 2^n` ô, mỗi ô 8 byte. Tính dung lượng dữ liệu khi `n = 20`. Nếu vòng lặp bỏ qua mọi mask không chứa đỉnh `0` nhưng vẫn cấp bảng như cũ, dung lượng có giảm không?

### Gợi ý tự đối chiếu

**Bài 1.** Kết thúc tại `1` có đường `0 → 2 → 1`, chi phí `7 + 1 = 8`. Kết thúc tại `2` có đường `0 → 1 → 2`, chi phí `2 + 4 = 6`. Khép về đầu lần lượt được `8 + 3 = 11`, `6 + 5 = 11`, nên có hai thứ tự cùng tối ưu.

**Bài 2.** Với mask `{0, 1, 2}`, tiền tố rẻ nhất kết thúc ở `1` có chi phí `4`, nhưng tiền tố kết thúc ở `2` có chi phí `7` mới dẫn đến cạnh sang `3` giá `1`. Chỉ giữ `4` cho cả mask làm mất lời giải tổng chi phí `9`.

**Bài 3.** Khi bắt buộc kết thúc tại `3`, hai đỉnh trung gian `1`, `2` có hai thứ tự, nên có `2` đường. Với hành trình quay về `0`, ba đỉnh còn lại có `3! = 6` thứ tự theo quy tắc phân biệt đã nêu.

**Bài 4.** Có `20 × 1048576 = 20971520` ô, tương ứng `167772160` byte, tức `160 MiB`. Bỏ qua trong vòng lặp không thay kích thước vùng đã cấp.

Trạng thái `dp[mask][last]` có hiệu quả vì nó giữ đúng hai thông tin quyết định phần tiếp tục: những phần tử nào đã dùng và điểm nối hiện tại là gì. Khi kết hợp định nghĩa này với phép chuyển chỉ thêm phần tử chưa chọn, ta có một thứ tự DP rõ ràng và một cách kiểm tra trực tiếp cả tính đúng lẫn chi phí tài nguyên.