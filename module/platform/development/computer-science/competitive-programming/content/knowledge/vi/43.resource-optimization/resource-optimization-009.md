# Đo lại sau tối ưu và bảo đảm không làm thay đổi tính đúng

Trong lập trình thi đấu, tối ưu chỉ có ích khi lời giải vẫn đúng và dùng tài nguyên phù hợp với giới hạn đề bài. Một lần chạy nhanh hơn không đủ để kết luận; vượt qua vài ví dụ mẫu cũng không đủ để bảo đảm việc đổi cách lưu trạng thái không làm sai thuật toán.

Bài này xây dựng một quy trình khép kín: giữ lời giải gốc, nêu rõ điều cần bảo toàn, kiểm tra bản mới, đo lại trên các nhóm dữ liệu có chủ đích, rồi quyết định giữ hay bỏ thay đổi. Trọng tâm là kiểm chứng một tối ưu đã đề xuất, không phải tìm thêm mọi mẹo tăng tốc.

## 1. Hai câu hỏi độc lập trước khi chấp nhận tối ưu

Sau một thay đổi, cần trả lời riêng hai câu hỏi:

1. **Tính đúng:** với mọi đầu vào hợp lệ, bản mới có còn tạo ra một kết quả được đề bài chấp nhận không?
2. **Tài nguyên:** thời gian, bộ nhớ và độ ổn định trên dữ liệu cần xử lý có thực sự tốt hơn, hoặc đã đạt mục tiêu không?

Hai câu hỏi không thay thế nhau:

| Kết quả kiểm tra | Quyết định |
|---|---|
| Nhanh hơn nhưng sai một ca hợp lệ | Loại bỏ hoặc sửa; chưa phải lời giải |
| Đúng nhưng chậm hơn, không giảm tài nguyên cần thiết | Thường quay lại bản cũ |
| Đúng, giảm bộ nhớ đủ để hết MLE, thời gian vẫn đạt | Có thể chấp nhận dù thời gian không giảm |
| Đúng trên bộ kiểm thử nhưng chênh lệch thời gian nhỏ như dao động đo | Chưa đủ bằng chứng để tuyên bố nhanh hơn |
| AC nhưng chỉ được đo trên một ca thuận lợi | Có bằng chứng qua bộ chấm đó, chưa có kết luận tổng quát về hiệu năng |

Hãy đặt tiêu chí trước khi đo. Ví dụ: “Giảm vùng nhớ của bảng quy hoạch động từ cỡ hàng trăm MiB xuống dưới 1 MiB, giữ độ phức tạp thời gian và không đổi đáp án.” Mục tiêu này rõ hơn “làm chương trình nhanh nhất có thể”.

## 2. Đóng băng bản gốc và hợp đồng đầu vào, đầu ra

Giữ một bản nguồn gốc có thể biên dịch lại. Với mỗi phiên bản, ghi tối thiểu:

- Mã phiên bản hoặc bản sao nguồn chính xác.
- Trình biên dịch, tùy chọn biên dịch và môi trường chạy.
- Thay đổi đang kiểm tra: chẳng hạn chỉ nén bảng DP, chưa đồng thời đổi bộ đọc và kiểu số.
- Bộ sinh dữ liệu, seed, các tệp kiểm thử và kết quả mong đợi.
- Cách đo thời gian, cách lấy bộ nhớ đỉnh và phạm vi phép đo.

Chỉ đổi một yếu tố có ý nghĩa mỗi lượt giúp xác định nguyên nhân. Nếu vừa nén DP, đổi chỉ số, dùng kiểu số nhỏ hơn và thay thư viện I/O, một kết quả sai hoặc nhanh hơn sẽ rất khó quy về đúng thay đổi.

### 2.1. Xác định thế nào là “không đổi tính đúng”

Không phải đề nào cũng yêu cầu hai chương trình in giống từng byte:

- Nếu đề yêu cầu một số nguyên duy nhất, so sánh giá trị số và định dạng theo quy định.
- Nếu có nhiều phương án hợp lệ, kiểm tra ràng buộc của phương án và giá trị mục tiêu; không buộc hai phương án phải giống nhau.
- Nếu đề có sai số số thực, dùng đúng quy tắc sai số của đề. Không tự chọn một epsilon tùy ý để che sai lệch.
- Nếu tối ưu xóa thông tin truy vết, phải kiểm tra đề có cần in phương án hay chỉ cần giá trị tối ưu.

Đề bài là hợp đồng. Một bản mới chỉ giữ đúng giá trị tối ưu nhưng không thể xuất phương án được yêu cầu chưa phải là bản thay thế tương đương.

### 2.2. Bản gốc không tự động là chân lý

Bản mới và bản gốc có thể cùng sai vì dùng chung một công thức hoặc cùng tràn số. Vì thế, nên kết hợp:

- Lập luận về thuật toán và bất biến.
- So sánh bản gốc với bản mới.
- Một lời giải vét cạn độc lập cho đầu vào nhỏ.
- Các tính chất bắt buộc của đáp án.

Không tìm thấy phản ví dụ là một kết quả kiểm thử, không phải chứng minh đúng cho mọi đầu vào.

## 3. Ví dụ xuyên suốt: nén bảng DP của ba lô 0/1

### 3.1. Đề bài và miền hợp lệ

Có $n$ đồ vật. Đồ vật $i$ có khối lượng nguyên dương $w_i$ và giá trị nguyên không âm $v_i$. Chọn mỗi đồ vật nhiều nhất một lần sao cho tổng khối lượng không vượt quá $W$, và tổng giá trị lớn nhất.

Trong ví dụ này:

- $0 \le n \le 1000$.
- $0 \le W \le 100000$.
- $1 \le w_i \le 100000$.
- $0 \le v_i \le 10^9$.

Có thể không chọn đồ vật nào. Tổng giá trị không vượt $10^{12}$, nên dùng số nguyên có dấu 64 bit cho giá trị DP. Khối lượng, sức chứa và chỉ số dùng `int` trong các giới hạn trên.

**Hợp đồng đầu ra:** in duy nhất tổng giá trị lớn nhất, không cần truy vết tập đồ vật.

Định nghĩa $D_i[c]$ là giá trị lớn nhất dùng các đồ vật từ 1 đến $i$, với sức chứa tối đa $c$. Khi đó:

$$
D_0[c] = 0,
$$

$$
D_i[c] =
\begin{cases}
D_{i-1}[c], & c < w_i, \\
\max(D_{i-1}[c], D_{i-1}[c-w_i] + v_i), & c \ge w_i.
\end{cases}
$$

Đáp án là $D_n[W]$. Khởi tạo bằng 0 đúng vì đây là bài “không vượt sức chứa”, không phải “lấp đầy chính xác sức chứa”.

### 3.2. Thay đổi cần kiểm chứng

Bản gốc lưu cả $n+1$ hàng. Bản mới chỉ lưu một mảng `dp[c]` và xử lý sức chứa theo chiều giảm:

~~~cpp
for (const Item& item : items) {
    for (int c = W; c >= item.w; --c) {
        dp[c] = max(dp[c], dp[c - item.w] + item.v);
    }
}
~~~

Cả hai cùng có thời gian xấu nhất $O(nW)$. Bộ nhớ trạng thái giảm từ $O(nW)$ xuống $O(W)$. Mảng đồ vật vẫn tốn $O(n)$, nên bộ nhớ phụ toàn chương trình nếu giữ danh sách đầu vào là $O(n+W)$.

Không được suy ra rằng giảm bộ nhớ 1000 lần thì thời gian cũng giảm 1000 lần. Số lần cập nhật vẫn cùng bậc; thay đổi thời gian thực tế còn phụ thuộc cấp phát, truy cập bộ nhớ và dữ liệu.

### 3.3. Chứng minh nén không đổi ý nghĩa trạng thái

Trước khi xử lý đồ vật $i$, giả sử `dp[c] = D_{i-1}[c]` với mọi $c$.

Trong vòng lặp giảm dần, ngay trước khi cập nhật sức chứa $c$:

- Các ô có chỉ số lớn hơn $c$ đã mang giá trị của hàng $i$.
- Các ô có chỉ số nhỏ hơn hoặc bằng $c$ vẫn mang giá trị của hàng $i-1$.

Vì $w_i > 0$, ta có $c-w_i < c$. Do đó, cả `dp[c]` và `dp[c-item.w]` được đọc trong phép cập nhật đều thuộc hàng cũ. Phép gán thực hiện đúng công thức chuyển trạng thái.

Các sức chứa nhỏ hơn $w_i$ không thể chọn đồ vật này, nên giữ nguyên là đúng. Sau vòng lặp, toàn bộ mảng có ý nghĩa $D_i$. Kết hợp với hàng khởi tạo $D_0$, suy ra kết quả cuối là $D_n[W]$.

Đây là lập luận riêng cho miền có khối lượng dương. Không được tự mở rộng sang bài khác rồi dùng lại bất biến mà không kiểm tra điều kiện.

### 3.4. Phản ví dụ cho đổi chiều vòng lặp

Một đồ vật có khối lượng 2, giá trị 3, sức chứa $W=4$.

- Đáp án đúng là 3 vì chỉ được chọn đồ vật một lần.
- Nếu duyệt sức chứa tăng, sau khi cập nhật `dp[2]=3`, phép cập nhật `dp[4]` đọc chính giá trị mới đó và nhận 6.
- Bản tối ưu đã vô tình cho phép dùng lại đồ vật trong cùng lượt.

Ca chỉ có một đồ vật này tốt hơn nhiều ca ngẫu nhiên lớn trong việc phát hiện lỗi chiều cập nhật.

Ngoài ra, nếu đề yêu cầu in tập đồ vật, chỉ mảng giá trị một chiều ở trên chưa cung cấp cơ chế truy vết đúng. Phải thiết kế và chứng minh phần lưu phương án riêng, hoặc giữ cách lưu phù hợp hơn.

## 4. Kiểm tra tính đúng theo nhiều lớp

### 4.1. Bộ ca có chủ đích

Dùng các ca dưới đây trước khi sinh ngẫu nhiên. Mỗi ca là một bài toán độc lập; không ghép các đồ vật giữa các dòng.

| $W$ | Các cặp $(w,v)$ | Đáp án | Mục đích |
|---:|---|---:|---|
| 0 | Không có đồ vật | 0 | Đầu vào rỗng hợp lệ |
| 0 | $(1,7)$ | 0 | Sức chứa bằng 0 |
| 4 | $(2,3)$ | 3 | Phát hiện việc dùng một đồ vật nhiều lần |
| 5 | $(6,100),(7,200)$ | 0 | Tất cả đồ vật đều quá nặng |
| 5 | $(5,9)$ | 9 | Khớp chính xác biên sức chứa |
| 4 | $(2,3),(2,3)$ | 6 | Hai đồ vật giống nhau vẫn là hai lựa chọn riêng |
| 4 | $(1,0),(4,7)$ | 7 | Giá trị bằng 0 |
| 5 | $(4,7),(3,6),(2,5)$ | 11 | Chọn tổ hợp, không tham lam theo giá trị lớn nhất |
| 3 | $(1,10^9),(1,10^9),(1,10^9)$ | 3000000000 | Phát hiện dùng số nguyên có dấu 32 bit |

Thêm ca nhiều đồ vật có khối lượng sát $W$, rất nhiều đồ vật nhẹ, đồ vật trùng nhau và $W$ sát giới hạn. Các ca lớn kiểm tra tài nguyên; không nhất thiết có thể chạy vét cạn trên chúng.

### 4.2. Đối chiếu với vét cạn độc lập

Với $n$ nhỏ, duyệt mọi tập con, tính trực tiếp tổng khối lượng và giá trị, lấy tốt nhất trong các tập hợp lệ. Cách này không dùng công thức DP nên giảm khả năng hai bản cùng mắc một lỗi chuyển trạng thái.

Chương trình C++17 sau dành cho **kiểm tra**, không dùng làm bản đo tốc độ. Nó kiểm tra ca cố định và 2000 ca giả ngẫu nhiên với seed cố định. Các ca ngẫu nhiên có $n \le 12$, nên vét cạn khả thi.

~~~cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>
using namespace std;

using i64 = long long;

struct Item {
    int w;
    i64 v;
};

i64 solve2D(const vector<Item>& a, int W) {
    int n = static_cast<int>(a.size());
    vector<vector<i64>> d(n + 1, vector<i64>(W + 1, 0));

    for (int i = 1; i <= n; ++i) {
        for (int c = 0; c <= W; ++c) {
            d[i][c] = d[i - 1][c];
            if (a[i - 1].w <= c) {
                d[i][c] = max(d[i][c],
                    d[i - 1][c - a[i - 1].w] + a[i - 1].v);
            }
        }
    }
    return d[n][W];
}

i64 solve1D(const vector<Item>& a, int W) {
    vector<i64> dp(W + 1, 0);
    for (const Item& x : a) {
        for (int c = W; c >= x.w; --c) {
            dp[c] = max(dp[c], dp[c - x.w] + x.v);
        }
    }
    return dp[W];
}

// Ham kiem tra nay chi nhan n <= 20.
i64 brute(const vector<Item>& a, int W) {
    int n = static_cast<int>(a.size());
    i64 answer = 0;
    uint64_t count = uint64_t{1} << n;

    for (uint64_t mask = 0; mask < count; ++mask) {
        i64 weight = 0, value = 0;
        for (int i = 0; i < n; ++i) {
            if ((mask >> i) & 1ULL) {
                weight += a[i].w;
                value += a[i].v;
            }
        }
        if (weight <= W) answer = max(answer, value);
    }
    return answer;
}

bool check(const vector<Item>& a, int W, i64 expected = -1) {
    i64 r0 = brute(a, W);
    i64 r1 = solve2D(a, W);
    i64 r2 = solve1D(a, W);

    if (r0 == r1 && r1 == r2 &&
        (expected == -1 || r0 == expected)) {
        return true;
    }

    // In day du dau vao de co the tai hien loi ma khong can seed.
    cerr << a.size() << ' ' << W << '\n';
    for (const Item& x : a) cerr << x.w << ' ' << x.v << '\n';
    cerr << "brute=" << r0 << " ref=" << r1
         << " opt=" << r2 << " expected=" << expected << '\n';
    return false;
}

int main() {
    struct Test {
        vector<Item> a;
        int W;
        i64 expected;
    };

    vector<Test> fixed = {
        {{}, 0, 0},
        {{{1, 7}}, 0, 0},
        {{{2, 3}}, 4, 3},
        {{{6, 100}, {7, 200}}, 5, 0},
        {{{5, 9}}, 5, 9},
        {{{2, 3}, {2, 3}}, 4, 6},
        {{{1, 0}, {4, 7}}, 4, 7},
        {{{4, 7}, {3, 6}, {2, 5}}, 5, 11},
        {{{1, 1000000000LL}, {1, 1000000000LL},
          {1, 1000000000LL}}, 3, 3000000000LL}
    };

    for (const Test& t : fixed) {
        if (!check(t.a, t.W, t.expected)) return 1;
    }

    constexpr uint32_t seed = 20250308U;
    mt19937 rng(seed);

    for (int tc = 0; tc < 2000; ++tc) {
        int n = static_cast<int>(rng() % 13);
        int W = static_cast<int>(rng() % 36);
        vector<Item> a;
        for (int i = 0; i < n; ++i) {
            a.push_back({
                1 + static_cast<int>(rng() % 12),
                static_cast<i64>(rng() % 31)
            });
        }
        if (!check(a, W)) {
            cerr << "seed=" << seed << " case=" << tc << '\n';
            return 1;
        }
    }

    cout << "OK: fixed tests and 2000 random tests\n";
}
~~~

Kết quả `OK` chỉ xác nhận những ca chương trình vừa chạy. Mã minh họa không tuyên bố đã được chạy trong môi trường của người học. Hãy biên dịch, thực thi và lưu kết quả thực tế của mình.

Có thể mở rộng bằng cách liệt kê toàn bộ một miền rất nhỏ, chẳng hạn $n \le 4$, $w_i \in \{1,2,3\}$, $v_i \in \{0,1,2\}$, $W \in [0,7]$. Liệt kê đầy đủ miền nhỏ và sinh ngẫu nhiên miền rộng hơn bổ sung cho nhau; cả hai vẫn không thay thế lập luận ở mục 3.

### 4.3. Kiểm tra bằng tính chất của bài toán

Khi không có đáp án chuẩn cho ca lớn, vẫn có các quan hệ cần đúng:

- Hoán vị thứ tự đồ vật không làm đổi đáp án.
- Tăng $W$ không thể làm đáp án giảm.
- Thêm một đồ vật có khối lượng lớn hơn $W$ không làm đổi đáp án.
- Nhân tất cả giá trị với một số nguyên dương $k$ làm đáp án nhân $k$, miễn không vượt giới hạn kiểu số.
- Đáp án nằm trong đoạn từ 0 đến tổng giá trị tất cả đồ vật.

Các phép kiểm tra quan hệ này thường gọi là kiểm thử biến hình. Chúng phát hiện thêm lỗi nhưng không đủ chứng minh đúng. Ví dụ, một chương trình luôn trả 0 vẫn thỏa nhiều tính chất trên.

**Không dùng quan hệ sai:** thêm một bản sao của một đồ vật có thể tăng đáp án, vì bản sao là một đồ vật riêng; không được coi đây là biến đổi phải giữ nguyên kết quả.

### 4.4. Thu nhỏ phản ví dụ và giữ lại

Khi gặp khác biệt:

1. Lưu nguyên đầu vào thất bại, các đáp án và phiên bản chương trình.
2. Thử xóa bớt đồ vật; chỉ giữ việc xóa nếu lỗi vẫn tái hiện.
3. Thử giảm sức chứa hoặc giá trị nhưng vẫn giữ đầu vào hợp lệ và lỗi còn tồn tại.
4. Sau khi sửa, đưa ca nhỏ nhất tìm được vào bộ kiểm thử hồi quy.

Mục tiêu là ca đủ nhỏ để nhìn thấy nguyên nhân. Không tiếp tục tối ưu trên nền một bản đang sai.

## 5. Đo thời gian đúng thứ đang cần tối ưu

### 5.1. Tách kiểm tra an toàn khỏi đo hiệu năng

Dùng bản kiểm tra có cảnh báo, kiểm tra biên và công cụ phát hiện truy cập sai hoặc hành vi không xác định nếu môi trường hỗ trợ. Chẳng hạn, trên bộ công cụ hỗ trợ chúng có thể dùng AddressSanitizer và UndefinedBehaviorSanitizer.

Sau đó đo lại bằng bản phát hành với cấu hình biên dịch giống nhau giữa hai phiên bản. Không so sánh bản gốc có sanitizer với bản mới không có sanitizer, cũng không dùng kết quả chạy debug để dự đoán trực tiếp thời gian nộp bài.

Sanitizer phát hiện một số lỗi khi thực thi, không chứng minh chương trình không có lỗi. Chạy kiểm tra lại bản phát hành vì khác biệt mức tối ưu hóa có thể làm lỗi tiềm ẩn biểu hiện khác.

### 5.2. Hai phạm vi phép đo

**Đo phần giải thuật:** chuẩn bị đầu vào trước, đo quanh phần tính toán. Quyết định rõ việc cấp phát và khởi tạo DP có nằm trong khoảng đo hay không. Với tối ưu nén bảng, chúng là một phần chi phí quan trọng nên thường nên tính vào.

**Đo toàn chương trình:** chạy tiến trình từ cùng một tệp đầu vào, lấy kết quả ra tệp hoặc luồng đích tương đương. Phép đo này phản ánh cả đọc dữ liệu, cấp phát, xử lý và xuất kết quả.

Nên có cả hai nếu muốn hiểu nguyên nhân, nhưng dùng phép đo toàn chương trình để đánh giá khả năng đáp ứng giới hạn nộp bài. Đừng lấy một cải thiện vi mô trong vòng lặp rồi báo như mức cải thiện của toàn chương trình.

Mẫu đo trong C++:

~~~cpp
auto start = chrono::steady_clock::now();
long long answer = solve1D(items, W); // Gom cap phat va khoi tao DP.
auto finish = chrono::steady_clock::now();

double milliseconds =
    chrono::duration<double, milli>(finish - start).count();

cout << answer << '\n';           // Ket qua duoc su dung that.
cerr << milliseconds << " ms\n";  // Bo thong bao nay khoi ban nop.
~~~

Đoạn này cần `#include <chrono>` cùng các khai báo của lời giải. Dùng đồng hồ đơn điệu như `steady_clock` cho khoảng thời gian. Một lời gọi hàm quá ngắn có thể nhỏ hơn nhiễu đo; khi đó cần ca đủ lớn hoặc nhiều phép giải, đồng thời reset trạng thái đúng giữa các lượt.

Không in log trong vòng lặp được đo. Không sinh dữ liệu, chạy vét cạn hoặc so sánh toàn bộ kết quả bên trong khoảng đo riêng cho thuật toán. Ngược lại, nếu mục tiêu là toàn chương trình, không được âm thầm bỏ chi phí đọc và khởi tạo.

### 5.3. Bộ dữ liệu đo phải phủ các dạng khó

Với ba lô, tạo các nhóm tách biệt:

| Nhóm | Đặc điểm | Điều muốn quan sát |
|---|---|---|
| Nhỏ | $n,W$ nhỏ | Chi phí cố định và sự phù hợp của cách đo |
| Dày cập nhật | Nhiều $w_i$ nhỏ, $W$ lớn | Nhiều ô DP được cập nhật |
| Thưa cập nhật | Nhiều $w_i$ sát hoặc lớn hơn $W$ | Chi phí duyệt, nhánh và sự khác nhau giữa hai vòng lặp |
| Sát giới hạn | $n,W$ gần mức lớn nhất | Thời gian và bộ nhớ ở quy mô phải vượt qua |
| Nhiều bộ liên tiếp | Chỉ khi định dạng đề có nhiều test | Reset, cấp phát lại và tổng chi phí |

Để so sánh, hai bản phải nhận đúng cùng dữ liệu trong từng nhóm. Ngẫu nhiên đồng đều không đại diện cho mọi trường hợp xấu.

Trong mã ví dụ, bản 2D duyệt mọi sức chứa còn bản 1D bỏ qua các sức chứa nhỏ hơn khối lượng hiện tại. Nếu muốn quy riêng lợi ích thời gian cho cách bố trí bộ nhớ, cần thiết kế thêm phép đo kiểm soát số phép cập nhật tương đương. Nếu chỉ so hai chương trình như đã viết, báo rõ đây là hiệu quả tổng hợp của hai cách cài đặt.

### 5.4. Lặp lại và kiểm soát nhiễu

Một quy trình thực dụng:

1. Chuẩn bị dữ liệu một lần, lưu chúng để chạy lại.
2. Biên dịch hai bản cùng trình biên dịch, cùng mức tối ưu và kiểu kiến trúc đích.
3. Chạy từng bản trên cùng máy, không chạy song song hai bản để “tiết kiệm thời gian”.
4. Tránh tác vụ nền nặng. Ghi nhận điều kiện bất thường như máy nóng hoặc chế độ tiết kiệm điện.
5. Có lượt làm nóng nếu mục tiêu là trạng thái ổn định; công bố các lượt đó bị loại. Nếu thời gian khởi chạy lạnh quan trọng, đo và báo riêng thay vì bỏ qua.
6. Đo ít nhất vài lượt, ví dụ 7 đến 15 lượt mỗi ca. Xen kẽ hoặc đổi thứ tự A/B có kiểm soát để giảm thiên lệch do thời điểm chạy.
7. Giữ dữ liệu từng lượt; báo trung vị và khoảng nhỏ nhất–lớn nhất. Với quá ít lượt, không suy diễn các phân vị đuôi như p99.
8. Chỉ bỏ một lượt bất thường khi có lý do đo lường xác định; không xóa lượt chỉ vì nó làm bản mới trông chậm.

Không cần cố xóa cache hay thay thiết lập hệ thống để có một con số “đẹp”. Nếu đo cả trạng thái lạnh và nóng, ghi rõ cách tạo từng trạng thái. Môi trường chấm khác máy cá nhân nên không lấy chênh lệch vài mili giây trên máy mình làm cam kết AC.

## 6. Đo bộ nhớ và tính mức cải thiện

### 6.1. Ước lượng trước, đo thực tế sau

Nếu mỗi phần tử DP chiếm 8 byte, với $n=1000$, $W=100000$:

- Bảng 2D chứa $1001 \times 100001 \times 8 = 800808008$ byte, khoảng 763,71 MiB.
- Mảng 1D chứa $100001 \times 8 = 800008$ byte, khoảng 0,763 MiB.
- Tỉ số số byte phần tử là 1001 lần.

MiB dùng $2^{20}$ byte. Các con số trên **chỉ tính phần tử DP**, chưa gồm đối tượng vector, vùng cấp phát, danh sách đồ vật, stack và bộ nhớ của tiến trình. Nếu giới hạn là 256 MiB, riêng bảng gốc đã vượt ngân sách trong mô hình này.

Hãy đo bộ nhớ đỉnh của từng tiến trình riêng. Một lần cấp phát lớn có thể làm đỉnh bộ nhớ không giảm trong suốt tiến trình, nên chạy bản gốc rồi bản mới trong cùng tiến trình dễ khiến số đỉnh của bản mới bị nhiễm. Cũng không cộng hoặc trừ tùy tiện chỉ số bộ nhớ đỉnh của các lần chạy.

Cần ghi tên chỉ số và công cụ: dung lượng đang sống của các cấu trúc, lượng bộ nhớ cấp phát tích lũy và bộ nhớ đỉnh của tiến trình là ba đại lượng khác nhau. Cách hệ thống chấm tính bộ nhớ có thể khác công cụ cục bộ.

### 6.2. Công thức thời gian

Với thời gian đại diện $T_{cũ}$ và $T_{mới}$ trên cùng ca:

$$
\text{Tỉ số tăng tốc} = \frac{T_{cũ}}{T_{mới}},
\qquad
\text{Phần trăm giảm thời gian}
= \frac{T_{cũ}-T_{mới}}{T_{cũ}} \times 100\%.
$$

Ví dụ sau là **số liệu giả định để tập tính**, không phải kết quả đo đoạn mã trên:

| Phiên bản | Bảy lượt đo, đơn vị ms | Trung vị |
|---|---|---:|
| Gốc | 126, 124, 125, 127, 124, 126, 125 | 125 |
| Tối ưu | 98, 101, 99, 100, 99, 102, 100 | 100 |

Tỉ số tăng tốc là $125/100=1,25$. Thời gian giảm 20%. Không gọi là “thời gian giảm 25%”: 25% là mức tăng của nghịch đảo thời gian trong ví dụ này, không phải phần thời gian đã giảm.

Nếu hai dãy đo dao động nhiều và chênh lệch trung vị nhỏ, hãy đo thêm hoặc kết luận chưa phân biệt được. Không có một ngưỡng phần trăm cố định phù hợp cho mọi máy và mọi tác vụ.

### 6.3. Không đánh tráo thất bại bằng một số đo

Nếu bản gốc hết bộ nhớ trên ca lớn, ghi “không hoàn thành do giới hạn bộ nhớ”, không ghi thời gian 0 hoặc lấy thời gian trước khi lỗi để tính tỉ số tăng tốc.

Có thể báo:

- Các ca vừa bộ nhớ: so thời gian và bộ nhớ giữa hai bản.
- Ca lớn: bản mới hoàn thành, bản gốc không thể chạy trong ngân sách.
- Ước lượng lý thuyết: nêu riêng, không trộn thành số đo thực nghiệm.

Tương tự, một tiến trình bị cắt vì timeout cho biết nó chưa hoàn thành trong ngưỡng đó; không cho biết chính xác thời gian hoàn thành thật.

## 7. Khi số đo hoặc kết quả không như dự đoán

| Hiện tượng | Kiểm tra tiếp |
|---|---|
| Bản nén nhanh nhưng sai | Chiều cập nhật, nguồn trạng thái cũ/mới, khởi tạo, biên chỉ số |
| Chỉ sai khi nhiều test | Trạng thái chưa reset, kích thước mảng dùng lại, đáp án sót từ test trước |
| Chỉ sai với giá trị lớn | Kiểu của DP và phép cộng trung gian, giới hạn tổng giá trị |
| Debug đúng, release sai | Truy cập ngoài mảng, biến chưa khởi tạo, tràn số có dấu và hành vi không xác định |
| Bộ nhớ giảm nhưng tốc độ gần như không đổi | Nút thắt có thể nằm ở tính toán, I/O hoặc chi phí khác |
| Bản mới chậm trên ca nhỏ | Chi phí cố định, nhánh bổ sung hoặc cách đo quá ngắn |
| Máy cá nhân nhanh nhưng vẫn TLE | Khác môi trường, ca xấu còn thiếu, tổng nhiều test, độ phức tạp vẫn quá lớn |
| Qua mẫu nhưng WA | Mẫu không phủ ca biên, giả định ngoài đề, sai định dạng hoặc lỗi chỉ xuất hiện trên miền lớn |

Nếu bản tối ưu không đạt mục tiêu, quay lại phiên bản đúng đã giữ là một quyết định hợp lý. Đừng tích lũy thêm mẹo trước khi hiểu thay đổi nào có lợi.

Khi nộp hệ thống chấm, dùng đúng tệp nguồn đã kiểm tra và cùng cấu hình ngôn ngữ dự kiến. AC là bằng chứng vượt bộ chấm hiện tại, không phải chứng minh không tồn tại phản ví dụ. Số thời gian và bộ nhớ từ hệ thống chấm cũng cần được đọc trong bối cảnh cách chấm, không nhất thiết so trực tiếp với số đo cục bộ.

## 8. Mẫu biên bản chấp nhận một tối ưu

Có thể dùng mẫu ngắn sau sau mỗi thay đổi:

~~~text
Mục tiêu:
Bản gốc / bản mới:
Thay đổi duy nhất:
Miền đầu vào và hợp đồng đầu ra:

Lập luận bảo toàn:
Ca cố định:
Đối chiếu vét cạn / seed / số ca:
Kiểm tra tính chất:
Kiểm tra lỗi bộ nhớ và hành vi không xác định:

Môi trường và cấu hình biên dịch:
Phạm vi đo:
Bộ dữ liệu và cách lặp:
Thời gian từng nhóm, trung vị và khoảng dao động:
Bộ nhớ đỉnh và công cụ đo:
Ca không hoàn thành, nếu có:

Quyết định giữ / sửa / quay lại:
Giới hạn của kết luận:
~~~

Không ghi “đã kiểm tra” nếu mới viết mã kiểm tra nhưng chưa chạy. Nếu chưa đo bộ nhớ đỉnh, ghi rõ mới có ước lượng. Việc tách điều đã làm khỏi điều dự định làm giúp tránh nộp nhầm một bản chưa được xác nhận.

## 9. Bài tập tự kiểm tra

### Đề bài

1. Với một đồ vật $(3,5)$, $W=6$, bản DP 1D duyệt tăng trả kết quả nào? Vì sao đây là phản ví dụ hợp lệ?
2. Bản mới giảm thời gian trung vị từ 240 ms xuống 180 ms. Tính tỉ số tăng tốc và phần trăm giảm thời gian.
3. Bản mới và bản gốc cùng trả 0 trên mọi ca ngẫu nhiên. Có thể kết luận hai bản đúng không? Nêu một ca phá vỡ cách trả lời đó.
4. Bản gốc cần khoảng 700 MiB cho bảng DP, giới hạn bài là 256 MiB. Bản mới chạy được. Có được lấy thời gian bản gốc trước khi hết bộ nhớ để tính tăng tốc không?
5. Nén 2D thành 1D giữ giá trị tối ưu. Nếu đề chuyển sang yêu cầu in các chỉ số đồ vật đã chọn, điều gì cần kiểm tra lại?
6. Một bản có trung vị 100 ms, bản kia 99 ms, cả hai dao động từ 90 đến 115 ms. Nên báo cáo thế nào?

### Tự đối chiếu

1. Duyệt tăng có thể trả 10 do tái sử dụng đồ vật khi cập nhật sức chứa 6. Đáp án đúng là 5; đầu vào thỏa khối lượng dương và mỗi đồ vật chỉ dùng một lần.
2. Tăng tốc $240/180 = 4/3 \approx 1,33$ lần; giảm thời gian 25%.
3. Không. Ca $W=1$, một đồ vật $(1,7)$ có đáp án 7. Cần đối chiếu với đáp án độc lập và xét độ phủ dữ liệu.
4. Không. Hai thời điểm đó không phải thời gian hoàn thành cùng một công việc. Ghi bản gốc không hoàn thành trong ngân sách, rồi so thời gian trên các ca cả hai đều chạy được.
5. Phải kiểm tra cơ chế lưu và truy vết phương án, tính hợp lệ của tập chỉ số, tổng khối lượng và tổng giá trị. Chỉ chứng minh mảng giá trị là chưa đủ.
6. Báo cả trung vị và dao động, chưa kết luận có cải thiện đáng tin cậy. Tăng số lượt hoặc cải thiện điều kiện đo nếu cần ra quyết định.

## 10. Checklist trước khi nộp

- [ ] Đã giữ bản gốc và nhận diện chính xác bản sẽ nộp.
- [ ] Có lập luận rằng thay đổi bảo toàn trạng thái và hợp đồng đầu ra.
- [ ] Ca biên, phản ví dụ nhỏ và kiểm thử hồi quy đều qua.
- [ ] Bản mới được đối chiếu với lời giải độc lập trên miền nhỏ.
- [ ] Đã xem xét tràn số, chỉ số, reset và hành vi không xác định.
- [ ] Đo hai bản trên cùng dữ liệu, cấu hình tương đương, không trộn mã kiểm tra vào khoảng đo.
- [ ] Báo thời gian theo nhiều lượt, bộ nhớ đúng chỉ số và đơn vị.
- [ ] Không dùng ca lỗi hoặc timeout như thời gian hoàn thành.
- [ ] Kết quả đáp ứng giới hạn đề bài trên các nhóm dữ liệu quan trọng.
- [ ] Bản nộp đã bỏ log chẩn đoán và vẫn giữ đúng cách đọc, xuất kết quả.

Một tối ưu đáng giữ cần ba thứ đi cùng nhau: **lập luận đúng, kiểm thử có khả năng bắt lỗi và số đo phù hợp với mục tiêu**. Thiếu một trong ba, hãy coi thay đổi là giả thuyết đang kiểm tra, chưa phải thành quả đã xác nhận.
