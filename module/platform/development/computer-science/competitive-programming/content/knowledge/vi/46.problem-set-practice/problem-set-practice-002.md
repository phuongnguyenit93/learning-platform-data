# So sánh hai cách tính chi phí tối thiểu và khôi phục một đường nhảy trong AtCoder DP A

## Mục tiêu của lượt luyện

Với cùng một bài toán, ta sẽ đi từ lời giải thử mọi đường đi đến quy hoạch động tuyến tính, rồi lưu đủ thông tin để dựng lại **một** đường nhảy tối ưu. Lời giải chậm không bị bỏ đi: nó trở thành bộ đối chiếu cho lời giải nhanh trên dữ liệu nhỏ.

Bài tương ứng là [AtCoder Educational DP Contest, A — Frog 1](https://atcoder.jp/contests/dp/tasks/dp_a). Khi chuẩn bị nộp, đọc lại định dạng, giới hạn và môi trường ngôn ngữ trên trang đề. Phần khôi phục đường đi trong bài học là phần mở rộng để kiểm tra cục bộ; đầu ra của đề gốc chỉ yêu cầu chi phí nhỏ nhất.

## 1. Đề bài tự chứa

Có `n` hòn đá đánh số từ `1` đến `n`, hòn đá `i` có độ cao `h[i]`. Con ếch bắt đầu ở đá `1`, cần đến đá `n`.

Từ đá `i`, nó được nhảy đến:

- Đá `i + 1`, nếu vị trí này tồn tại.
- Đá `i + 2`, nếu vị trí này tồn tại.

Chi phí nhảy từ `i` đến `j` là `|h[i] - h[j]|`. Chi phí của một đường đi là tổng chi phí các bước nhảy. Hãy tìm giá trị nhỏ nhất.

Các giới hạn để phân tích lời giải:

- `2 ≤ n ≤ 100000`.
- `1 ≤ h[i] ≤ 10000`.
- Mọi bước nhảy đều đi về phía chỉ số lớn hơn.

Định dạng đầu vào:

```text
n
h[1] h[2] ... h[n]
```

Đầu ra: một số nguyên là chi phí tối thiểu. Không in danh sách các đá lên đầu ra chuẩn khi nộp bài.

### Ca luyện chính

Hãy tự giải trước khi xem phần đối chiếu:

```text
4
5 12 6 9
```

Yêu cầu cục bộ:

1. Liệt kê mọi đường đi hợp lệ.
2. Tính chi phí từng bước, không chỉ ghi tổng.
3. Tìm chi phí tối thiểu.
4. Khôi phục một đường đạt chi phí đó bằng chương trình.
5. Kiểm tra lại đường được khôi phục từ đầu vào, độc lập với bảng chi phí.

## 2. Cách thứ nhất: thử mọi đường đi

Gọi `F(i)` là chi phí nhỏ nhất để đi **từ đá i đến đá n**. Từ `i`, ta thử từng bước nhảy hợp lệ, giải tiếp phần còn lại rồi chọn tổng nhỏ nhất:

```text
F(n) = 0
F(i) = min(
    |h[i] - h[i+1]| + F(i+1),
    |h[i] - h[i+2]| + F(i+2)    nếu i+2 ≤ n
)
```

Nếu viết đệ quy trực tiếp mà không lưu kết quả, mỗi nhánh tương ứng với một lựa chọn đường đi. Mọi lời gọi đều tiến về phía đá cuối nên quá trình kết thúc.

Bản Python sau dùng chỉ số mảng từ `0`; đá có số hiệu `i + 1` nằm tại `h[i]`:

```python
def brute_cost(h):
    n = len(h)

    def visit(i):
        if i == n - 1:
            return 0

        best = abs(h[i] - h[i + 1]) + visit(i + 1)
        if i + 2 < n:
            candidate = abs(h[i] - h[i + 2]) + visit(i + 2)
            best = min(best, candidate)
        return best

    return visit(0)
```

Đây là vét cạn có chủ ý: **không thêm ghi nhớ** vào hàm trên khi dùng nó để quan sát việc tính lại.

### Vì sao cách này nhanh chóng quá chậm?

Từ đá đầu, hai nhánh có thể cùng đi đến một đá về sau. Ví dụ, bài toán bắt đầu tại đá `3` được gọi lại qua đường `1 → 3` và qua đường `1 → 2 → 3`. Hai lần gọi xử lý cùng một phần còn lại.

Số đường đi thỏa quan hệ kiểu Fibonacci. Thời gian của bản đệ quy trực tiếp tăng theo hàm mũ, cỡ `O(φ^n)`, với `φ ≈ 1,618`; cận đơn giản hơn là `O(2^n)`. Độ sâu ngăn xếp là `O(n)`.

Cách này chỉ phù hợp để kiểm tra dãy ngắn. Không gọi nó với `n = 100000`: vừa có quá nhiều nhánh, vừa có nguy cơ vượt giới hạn ngăn xếp.

## 3. Cách thứ hai: quy hoạch động từ trái sang phải

Lần này định nghĩa trạng thái theo hướng ngược lại với `F`:

> `dp[i]` là chi phí nhỏ nhất để đi **từ đá 1 đến đá i**.

Đừng trộn ý nghĩa của `F(i)` và `dp[i]` trong cùng một phép chuyển. Cả hai cùng trả lời toàn bài toán, nhưng một trạng thái mô tả phần đuôi và trạng thái kia mô tả phần đầu.

### Công thức chuyển

Để đến đá `i`, bước cuối chỉ có thể đến từ đá `i - 1` hoặc `i - 2`. Do đó:

```text
dp[1] = 0
dp[2] = |h[2] - h[1]|

Với i ≥ 3:
dp[i] = min(
    dp[i-1] + |h[i] - h[i-1]|,
    dp[i-2] + |h[i] - h[i-2]|
)
```

Đáp án là `dp[n]`. Duyệt `i` tăng dần để các trạng thái cần dùng đều đã được tính.

### Chứng minh tính đúng

**Cơ sở:** Đang ở đá `1` nên không phải trả chi phí; `dp[1] = 0`.

**Bước quy nạp:** Giả sử các trạng thái trước `i` đều đúng. Mọi đường đến `i` phải có bước cuối từ `i - 1` hoặc `i - 2`. Nếu phần đường đến đá trước đó không tối ưu, thay nó bằng phần đường tối ưu sẽ không tăng chi phí và vẫn cho một đường hợp lệ.

Vì thế, chi phí tốt nhất trong mỗi nhóm đường đi chính là chi phí tối ưu đến đá trước cộng với giá của bước cuối. Lấy nhỏ nhất trong các nhóm xét đủ mọi khả năng, nên tính đúng `dp[i]`.

Theo quy nạp, `dp[n]` là chi phí tối thiểu.

### Đối chiếu hai cách

| Tiêu chí | Vét cạn đệ quy | Quy hoạch động |
|---|---|---|
| Việc được làm | Thử các lựa chọn, tính lại nhiều phần đuôi | Tính mỗi trạng thái một lần |
| Thời gian | Hàm mũ theo `n` | `O(n)` |
| Bộ nhớ phụ | `O(n)` ngăn xếp | `O(n)` khi lưu bảng và đường đi |
| Dùng cho dữ liệu lớn | Không | Có |
| Vai trò trong lượt luyện | Bộ đối chiếu trên dãy ngắn | Lời giải chính |

Nếu chỉ cần giá trị tối ưu, có thể giữ hai trạng thái gần nhất để dùng `O(1)` bộ nhớ phụ ngoài mảng đầu vào. Tuy nhiên, hai giá trị đó không chứa lịch sử lựa chọn. Bài học này dùng bảng và mảng truy vết để khôi phục đường đi rõ ràng.

## 4. Tự đối chiếu ca chính

Với độ cao `5, 12, 6, 9`, tất cả đường đi hợp lệ là:

| Đường đi | Chi phí từng bước | Tổng |
|---|---|---:|
| `1 → 2 → 3 → 4` | `7 + 6 + 3` | 16 |
| `1 → 2 → 4` | `7 + 3` | 10 |
| `1 → 3 → 4` | `1 + 3` | 4 |

Vì vậy đầu ra chuẩn là:

```text
4
```

Bảng tính quy hoạch động tương ứng:

| Đá `i` | `h[i]` | Qua `i - 1` | Qua `i - 2` | `dp[i]` | Đá trước được chọn |
|---:|---:|---:|---:|---:|---:|
| 1 | 5 | Không có | Không có | 0 | Không có |
| 2 | 12 | `0 + 7 = 7` | Không có | 7 | 1 |
| 3 | 6 | `7 + 6 = 13` | `0 + 1 = 1` | 1 | 1 |
| 4 | 9 | `1 + 3 = 4` | `7 + 3 = 10` | 4 | 3 |

Ở đây chi phí `1` của bước `1 → 3` là `|5 - 6|`, không phải chênh lệch chỉ số `3 - 1`.

## 5. Khôi phục một đường nhảy tối ưu

Lưu thêm `parent[i]`: đá đứng ngay trước `i` trong phương án đã chọn cho `dp[i]`.

Khi xét một ứng viên tốt hơn, phải cập nhật **cả chi phí lẫn đá trước**. Nếu chỉ sửa chi phí mà quên sửa `parent`, giá trị đáp án có thể đúng trong khi đường truy vết lại sai.

Quy tắc khi hòa:

1. Xét ứng viên từ `i - 1` trước.
2. Chỉ chuyển sang `i - 2` khi chi phí nhỏ hơn nghiêm ngặt.

Đây là quy tắc để kết quả lặp lại ổn định, không phải yêu cầu của bài. Nó không đảm bảo ít bước nhảy nhất hay thứ tự từ điển nhỏ nhất. Nếu hai đường có cùng chi phí, khôi phục bất kỳ một đường tối ưu nào cũng đạt mục tiêu đang xét.

Sau khi tính xong:

```text
Bắt đầu tại n
Đưa đá hiện tại vào danh sách
Đi về parent của đá đó cho đến khi qua đá 1
Đảo ngược danh sách
```

Với ca chính, truy ngược là `4 → 3 → 1`; đảo lại được `1 → 3 → 4`.

### Vì sao truy vết không lặp vô hạn?

Mỗi `parent[i]` hợp lệ nhỏ hơn `i` đúng `1` hoặc `2`. Chỉ số giảm nghiêm ngặt qua từng lần truy ngược. Đá đầu dùng một giá trị đánh dấu kết thúc, không trỏ về chính nó.

Mỗi cạnh được lưu cũng chính là cạnh tạo nên `dp[i]`. Cộng các chi phí trên đường truy vết sẽ thu được `dp[n]`.

## 6. Cài đặt C++17

Mã dùng chỉ số từ `1`, trả về cả chi phí và đường đi. Hàm `main` chỉ in chi phí theo đúng giao diện của bài toán.

```cpp
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <vector>
using namespace std;

struct Result {
    long long cost;
    vector<int> path;
};

Result solve(const vector<long long>& h) {
    const int n = static_cast<int>(h.size()) - 1;
    vector<long long> dp(n + 1, 0);
    vector<int> parent(n + 1, 0);

    for (int i = 2; i <= n; ++i) {
        dp[i] = dp[i - 1] + abs(h[i] - h[i - 1]);
        parent[i] = i - 1;

        if (i >= 3) {
            long long candidate =
                dp[i - 2] + abs(h[i] - h[i - 2]);

            if (candidate < dp[i]) {
                dp[i] = candidate;
                parent[i] = i - 2;
            }
        }
    }

    vector<int> path;
    for (int current = n; current != 0; current = parent[current]) {
        path.push_back(current);
    }
    reverse(path.begin(), path.end());
    return {dp[n], path};
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    if (!(cin >> n)) return 0;

    vector<long long> h(n + 1);
    for (int i = 1; i <= n; ++i) cin >> h[i];

    Result answer = solve(h);
    cout << answer.cost << '\n';

    // Khi kiểm tra cục bộ, có thể mở các dòng sau.
    // Không đưa đường đi vào stdout của lời giải nộp.
    // for (int stone : answer.path) cerr << stone << ' ';
    // cerr << '\n';
}
```

Dùng `long long` cho độ cao và chi phí giúp phép trừ, lấy trị tuyệt đối và cộng đều được thực hiện trên kiểu rộng. Không suy từ đó rằng đề gốc bắt buộc phải tràn `int`; việc chọn kiểu luôn cần dựa trên các cận số cụ thể.

Hai ứng viên được so sánh trực tiếp, không cần đặt một giá trị “vô cực” rồi cộng tiếp vào nó.

## 7. Cài đặt Python

Lưu thành `frog_dp.py` nếu muốn dùng bộ kiểm thử ở phần sau. Mảng nội bộ bắt đầu từ `0`, nhưng đường trả về vẫn dùng số hiệu đá từ `1`.

```python
import sys


def solve(h):
    n = len(h)
    dp = [0] * n
    parent = [-1] * n

    for i in range(1, n):
        dp[i] = dp[i - 1] + abs(h[i] - h[i - 1])
        parent[i] = i - 1

        if i >= 2:
            candidate = dp[i - 2] + abs(h[i] - h[i - 2])
            if candidate < dp[i]:
                dp[i] = candidate
                parent[i] = i - 2

    path = []
    current = n - 1
    while current != -1:
        path.append(current + 1)
        current = parent[current]
    path.reverse()

    return dp[-1], path


def main():
    data = list(map(int, sys.stdin.buffer.read().split()))
    if not data:
        return

    n = data[0]
    h = data[1:]
    if n < 1 or len(h) != n:
        raise ValueError("Du lieu khong khop so luong hon da")

    cost, path = solve(h)
    print(cost)

    # Chỉ mở khi cần xem đường đi cục bộ:
    # print(*path, file=sys.stderr)


if __name__ == "__main__":
    main()
```

Hai bản đều dùng `O(n)` thời gian cho tính toán và truy vết, `O(n)` bộ nhớ tổng thể. Python còn giữ danh sách các số đã đọc; khi đo bộ nhớ, phải tính cả phần đầu vào này chứ không chỉ mảng `dp`.

## 8. Kiểm tra chi phí và đường đi là hai việc khác nhau

Một chương trình có thể in chi phí đúng nhưng lưu đường sai. Với kết quả `(cost, path)`, kiểm tra độc lập:

- Danh sách không rỗng, bắt đầu bằng `1`, kết thúc bằng `n`.
- Mọi số hiệu nằm trong `[1, n]`.
- Hiệu hai số hiệu liên tiếp bằng `1` hoặc `2`.
- Tổng `|h[u] - h[v]|` trên các bước bằng `cost`.
- Trên dãy ngắn, `cost` bằng kết quả vét cạn.

Chỉ kiểm tra tổng đường đi bằng `cost` chưa chứng minh tối ưu: một đường tốn kém vẫn có thể khớp với một đáp án tốn kém. Phép đối chiếu vét cạn giúp kiểm tra phần tối ưu trên các ca nhỏ; chứng minh quy hoạch động giải thích vì sao thuật toán đúng với mọi ca hợp lệ.

### Ca biên cần thử trước

Mỗi dòng dưới đây là một ca độc lập, không phải nhiều bộ dữ liệu ghép vào định dạng đề:

| Độ cao | Chi phí mong đợi | Một đường hợp lệ tối ưu | Lỗi dễ lộ |
|---|---:|---|---|
| `5, 12` | 7 | `1 → 2` | Truy cập trạng thái chưa tồn tại |
| `7, 7, 7, 7` | 0 | `1 → 2 → 3 → 4` | Xử lý hòa, truy vết |
| `10, 100, 10` | 0 | `1 → 3` | Quên lựa chọn nhảy hai đá |
| `9, 6, 12, 5` | 4 | `1 → 2 → 4` | Quên trị tuyệt đối |
| `5, 12, 6, 9` | 4 | `1 → 3 → 4` | Cập nhật sai chi phí hoặc parent |

Đường trong bảng chỉ là ví dụ. Bộ kiểm thử không nên yêu cầu mọi lời giải đều trả đúng cùng một chuỗi số hiệu, trừ khi đã quy định thêm cách phá hòa.

### Bộ đối chiếu ngẫu nhiên nhỏ

Đặt đoạn sau trong `check_frog.py`, cùng thư mục với `frog_dp.py`. Nó tạo 100 dãy ngắn bằng seed `17`; đây là bộ sinh dành riêng cho bài nhảy, không có thao tác cập nhật hay truy vấn.

```python
import random
from pathlib import Path

from frog_dp import solve


def brute_cost(h):
    def visit(i):
        if i == len(h) - 1:
            return 0

        choices = [
            abs(h[i] - h[i + 1]) + visit(i + 1)
        ]
        if i + 2 < len(h):
            choices.append(
                abs(h[i] - h[i + 2]) + visit(i + 2)
            )
        return min(choices)

    return visit(0)


def check_path(h, cost, path):
    n = len(h)
    assert path, "Duong di rong"
    assert path[0] == 1 and path[-1] == n, "Sai dau hoac dich"
    assert all(1 <= x <= n for x in path), "Chi so vuot bien"

    total = 0
    for u, v in zip(path, path[1:]):
        assert v - u in (1, 2), "Buoc nhay khong hop le"
        total += abs(h[u - 1] - h[v - 1])

    assert total == cost, (total, cost, path)


rng = random.Random(17)

for case_id in range(1, 101):
    n = rng.randint(2, 18)
    h = [rng.randint(1, 20) for _ in range(n)]
    input_text = f"{n}\n" + " ".join(map(str, h)) + "\n"

    try:
        cost, path = solve(h)
        expected = brute_cost(h)
        assert cost == expected, (cost, expected)
        check_path(h, cost, path)
    except Exception:
        failure = Path("frog_failure.in")
        failure.write_text(input_text, encoding="utf-8")
        print("FIRST FAILURE:", case_id)
        print(input_text, end="")
        raise

print("PASS: 100 small cases")
```

Thông báo `PASS` chỉ xuất hiện nếu lần chạy thực tế đi qua tất cả các phép kiểm tra; không xem nó là kết quả đã có sẵn. Nếu muốn so cả C++ và Python trên từng ca, lưu các đầu vào đã sinh rồi cho hai chương trình đọc cùng tệp, đối chiếu chi phí với vét cạn. Seed giúp tái lập, còn chính tệp đầu vào lỗi là bằng chứng dễ trao đổi nhất.

Khi có sai lệch, giữ lại ca lỗi đầu tiên. Thử xóa một số hòn đá hoặc giảm độ cao, nhưng chỉ giữ thay đổi nếu lỗi vẫn còn. Mục tiêu là có phản ví dụ nhỏ giải thích được bằng tay trước khi sửa mã.

## 9. Từ kiểm thử nhỏ đến giới hạn lớn

Sau khi qua các ca nhỏ, dùng riêng những mảng lớn gần cận `n`:

- Độ cao bằng nhau: chi phí phải bằng `0`, dù có nhiều đường tối ưu.
- Độ cao tăng dần trong miền cho phép: tổng chi phí mọi đường đều bằng độ cao cuối trừ độ cao đầu.
- Độ cao xen kẽ hai mức xa nhau: kiểm tra thuật toán không bỏ sót bước nhảy hai đá.
- Độ cao ngẫu nhiên trong miền cho phép: đo tốc độ và bộ nhớ.

Không dùng vét cạn làm bộ đối chiếu trên những ca lớn này. Với dãy không giảm, tính chất chi phí bằng chênh lệch hai đầu là một phép kiểm tra độc lập hữu ích. Với các dãy khác, vẫn kiểm tra tính hợp lệ và tổng chi phí của đường truy vết.

Đo riêng thời gian đọc dữ liệu, thời gian tính toán và bộ nhớ nếu môi trường hỗ trợ. Ghi lại phiên bản trình biên dịch hoặc trình thông dịch, lệnh chạy và giới hạn của môi trường. Chạy nhiều ca qua `solve` trong cùng tiến trình để phát hiện mảng dùng chung còn dữ liệu cũ; không tự ghép nhiều bộ vào `main`, vì giao diện đề chỉ đọc một bộ.

Trước khi nộp, xác nhận:

- `dp` biểu diễn chi phí đến một đá, không phải chi phí của riêng bước cuối.
- Không bỏ sót trường hợp `n = 2`.
- Đã lấy trị tuyệt đối khi độ cao giảm.
- `parent` cập nhật cùng ứng viên thắng.
- Đường truy vết được đảo về thứ tự từ đầu đến đích.
- Đầu ra chuẩn chỉ có chi phí, không có lời nhắc hay đường đi.
- Mã gửi đi là đúng phiên bản đã kiểm thử.

Nếu tự nộp và nhận kết quả chấm, lưu mã đề, ngôn ngữ, kết quả thực tế, ca gây sai đầu tiên nếu tìm được, nguyên nhân và quyết định thử tiếp. Không ghi “đã được chấp nhận” chỉ vì ví dụ và các ca cục bộ đều đúng.

## Kết luận

Điểm chuyển từ vét cạn sang quy hoạch động không nằm ở việc viết vòng lặp thay cho đệ quy, mà ở việc **nhận ra các bài toán con trùng nhau và tính mỗi trạng thái một lần**. Mảng truy vết bổ sung chứng cứ cụ thể: không chỉ biết chi phí nhỏ nhất là bao nhiêu, mà còn dựng được một đường hợp lệ đạt đúng chi phí ấy.

