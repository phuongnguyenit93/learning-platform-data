# Kiểm chứng thuật toán tối ưu với phiên bản DP cơ sở

Một tối ưu DP thường giữ nguyên ý nghĩa trạng thái nhưng thay cách tính chuyển: tổng đoạn bằng prefix sum, cực trị cửa sổ bằng deque, tập đường thẳng bằng Li Chao hoặc phạm vi điểm chia bằng tính đơn điệu. Vì vậy, ta có một công cụ đối chiếu rất hữu ích: **giữ lại phiên bản DP trực tiếp, chậm nhưng dễ kiểm tra, rồi so nó với bản tối ưu trên dữ liệu nhỏ**.

Cách làm này giúp tìm các lỗi khó nhìn từ đáp án cuối: sai đầu mút, dùng nhầm lớp, loại mất ứng viên, xử lý hòa không nhất quán hoặc chuyển từ trạng thái bất khả thi. Nó cũng giúp thu một lỗi xuất hiện trên dữ liệu dài thành một ca chỉ vài phần tử.

Tuy nhiên, hai chương trình cho cùng kết quả chưa chứng minh công thức chung đúng. Một quy trình kiểm chứng cần tách ba việc:

1. Chứng minh mô hình DP đúng với đề.
2. Chứng minh tối ưu giữ đúng các chuyển cần thiết.
3. Dùng đối chiếu để tìm lỗi trong các hiện thực và những giả thiết chưa được kiểm tra.

Bài học triển khai quy trình này qua bài chi phí nhảy với deque đơn điệu. Một bộ kiểm tra C++17 tự chứa được cung cấp để người học tự chạy; các kết quả minh họa được suy từ dữ kiện, không phải báo cáo một lần chạy đã thực hiện.

## 1. Thống nhất hợp đồng trước khi so hai chương trình

Một phép so sánh chỉ có ý nghĩa khi hai cách giải cùng một bài và cùng ý nghĩa trạng thái.

Cần chốt:

- Đánh số từ `0` hay `1`, đoạn đóng hay nửa mở.
- Đối tượng được dùng một lần hay nhiều lần.
- Tổng tài nguyên là không vượt hay phải đúng bằng.
- Có được chọn phương án rỗng không.
- Cách biểu diễn trạng thái không tới được.
- So giá trị thật hay phần dư modulo.
- Có cần nghiệm làm chứng và quy tắc phá hòa riêng không.

Ví dụ, một bảng ba lô lưu giá trị tốt nhất với khối lượng **không vượt** `c`, còn bảng kia lưu giá trị với khối lượng **đúng** `c`. Hai bảng có thể cho cùng đáp án sau một phép lấy max, nhưng không thể so trực tiếp từng ô rồi coi mọi khác biệt là lỗi.

Nếu trạng thái giữa hai phiên bản khác nhau, phải viết phép ánh xạ trước khi đối chiếu. Trong ví dụ của bài, hai phiên bản cố ý trả cùng một vector trạng thái để so được mọi vị trí.

## 2. Bài toán mẫu: chi phí nhảy trong cửa sổ K

Có các vị trí `0..n`. Bắt đầu ở `0`, cần tới đúng `n`. Mỗi bước từ `j` tới `i` phải thỏa:

\[
1\le i-j\le K.
\]

Vị trí `i≥1` có chi phí đáp xuống `cost[i]` và cờ `blocked[i]`. Không được đáp xuống vị trí bị chặn, nhưng được nhảy qua nó. Vị trí `0` luôn mở, chi phí ban đầu bằng `0`.

Tìm tổng chi phí nhỏ nhất. Nếu không thể tới đích, in `IMPOSSIBLE`.

Giới hạn cho lời giải chính:

- `0≤n≤200000`.
- `1≤K≤200000`; có thể `K>n`.
- `-10^9≤cost[i]≤10^9`.
- Cờ chặn bằng `0` hoặc `1`.
- `n=0` có đáp án `0`.

Chi phí có thể âm. Mọi bước đều tăng vị trí nên không có chu trình làm giảm chi phí vô hạn.

Định dạng đầu vào để lưu ca sai: dòng đầu là `n K`, sau đó `n` dòng `cost[i] blocked[i]`.

Ví dụ:

```text
Input
3 2
5 1
-3 0
7 0

Output
4
```

Vị trí `1` bị chặn. Đi `0->2->3` có chi phí `-3+7=4`.

## 3. DP cơ sở phải đơn giản và đúng bài

Đặt:

\[
D[i]=\text{chi phí nhỏ nhất để tới đúng vị trí }i.
\]

Cơ sở `D[0]=0`. Nếu vị trí bị chặn hoặc không có tiền nhiệm tới được, `D[i]=∞`.

Với vị trí mở:

\[
D[i]=cost[i]+\min_{\max(0,i-K)\le j<i}D[j],
\]

chỉ xét nguồn hữu hạn.

Mọi đường tới `i` có một bước cuối từ một `j` trong cửa sổ. Phần trước của đường đó có thể thay bằng đường rẻ nhất tới `j`. Ngược lại, nối một nguồn hợp lệ với bước cuối tạo đường hợp lệ tới `i`. Vì vậy công thức đúng.

Bản cơ sở thử mọi `j` trong cửa sổ, chạy theo `i` tăng. Thời gian có cận `O(n·min(n,K))`, bộ nhớ `O(n)`.

Nó không phù hợp với mọi đầu vào lớn, nhưng rất thích hợp cho các mảng vài chục vị trí để làm đối chiếu. Không cần cố tăng tốc bản này bằng cùng deque của bản tối ưu: điều đó làm hai phía dễ chia sẻ một lỗi.

Không khởi tạo mọi `D[i]=0`, vì sẽ tạo các vị trí tới được giả và đánh giá sai đường có tổng âm. Cũng không cộng từ `∞` rồi hy vọng phép lấy min tự loại giá trị đó.

## 4. Bản deque tối ưu điều gì?

Khi tính `D[i]`, cần min của các nguồn trong cửa sổ chỉ số `[max(0,i-K),i-1]`. Cửa sổ dịch sang phải khi `i` tăng.

Deque giữ các chỉ số ứng viên:

- Chỉ số tăng từ đầu tới cuối.
- Chỉ chứa trạng thái tới được.
- Giá trị `D` tăng nghiêm ngặt khi loại các đuôi có giá trị lớn hơn hoặc bằng giá trị mới.
- Đầu deque là ứng viên tốt nhất còn trong cửa sổ.

Tại mỗi `i`:

1. Xóa đầu có chỉ số `<i-K` vì đã hết hạn.
2. Nếu `i` mở và deque không rỗng, lấy `D[i]=D[front]+cost[i]`.
3. Nếu `D[i]` hữu hạn, xóa các đuôi có `D[back]≥D[i]`, rồi thêm chỉ số `i`.

Phải hỏi trước khi thêm `i`, vì trạng thái không được dùng chính nó làm tiền nhiệm.

### Vì sao được bỏ ứng viên ở đuôi?

Giả sử `u<v` và `D[u]≥D[v]`. Với một vị trí tương lai `i>v`, nếu `u` còn trong cửa sổ thì `v` cũng còn: `v` mới hơn nên không hết hạn trước `u`. Nguồn `v` cho chi phí không lớn hơn.

Do đó `u` không còn cần cho bất kỳ phép lấy min tương lai nào. Đây là lập luận trội giúp loại ứng viên.

Mỗi chỉ số được thêm một lần và bị xóa nhiều nhất một lần, nên thời gian là `O(n)`; bộ nhớ có cận `O(n)`, kể cả vector kết quả dùng để so sánh.

### Hòa không phải lúc nào cũng là lỗi

Dùng `>` thay vì `≥` khi xóa đuôi vẫn có thể trả đúng giá trị min: deque sẽ giữ thêm các ứng viên bằng nhau. Hai bản có thể chọn tiền nhiệm khác nhau nhưng cùng chi phí tối ưu.

Bài kiểm tra so giá trị và khả năng tới được. Nếu đề yêu cầu đếm mọi đường tối ưu hoặc chọn một tiền nhiệm theo ưu tiên riêng, việc bỏ các ứng viên bằng nhau cần thiết kế khác; bản deque cực tiểu này chưa giải yêu cầu đó.

## 5. Chọn điểm quan sát: toàn bộ bảng hay chỉ đáp án cuối?

Vì hai phiên bản có cùng định nghĩa `D[i]`, nên so mọi `i=0..n`.

Nếu chỉ kiểm tra `D[n]`, một lỗi ở vị trí giữa có thể bị che bởi:

- Đỉnh đó không được dùng trong một đường tối ưu tới đích.
- Đích bị chặn nên cả hai cuối cùng cùng trả bất khả thi.
- Nhiều ứng viên khác nhau cùng cho giá trị cuối.
- Lỗi ở một phía bị một lỗi khác bù tình cờ.

Chỉ số khác biệt đầu tiên thường hữu ích hơn chỉ số cuối: mọi nguồn trước nó đã được đối chiếu bằng nhau, nên có thể tập trung vào cửa sổ, cờ chặn và thao tác deque tại đúng bước ấy.

Không so hình dạng deque với một danh sách cố định. Có nhiều cách giữ các ứng viên hòa vẫn đúng. Cũng không bắt buộc cha truy vết giống nhau nếu đề chấp nhận mọi nghiệm tối ưu.

### Trạng thái bất khả thi

Hai bản trong bộ kiểm tra dùng cùng `INF` ngoài miền kết quả hợp lệ. Trong một hệ thống có sentinel khác nhau, trước hết so xem hai trạng thái có tới được không; chỉ so giá trị khi cả hai hữu hạn.

Không dùng `0` hay `-1` làm bất khả thi cho bài cho phép chi phí âm và bằng `0`. Không tới được là một tình trạng riêng, không phải một chi phí thường.

## 6. Vì sao cần thêm đối chiếu từ định nghĩa đề?

Bản cơ sở và bản tối ưu đều có thể chép cùng một công thức sai. Ví dụ cả hai cho phép bước dài `K+1`, hoặc cả hai coi chi phí là phí rời vị trí thay vì phí đáp xuống.

Để kiểm tra mô hình chung trên dữ liệu rất nhỏ, có thể liệt kê mọi đường từ `0`:

- Thử mọi bước dài `1..K` không vượt `n`.
- Bỏ điểm đáp bị chặn.
- Cộng chi phí điểm đáp vào chi phí đường đang đi.
- Ghi chi phí nhỏ nhất trong các đường đã thật sự tới mỗi vị trí.

Cách này không dùng cache và không cắt nhánh bằng bảng tối ưu. Nó duyệt các đường hợp lệ trực tiếp theo định nghĩa, khác với công thức nhìn ngược tiền nhiệm.

Số đường có thể tăng theo hàm mũ, nên chỉ dùng cho `n` nhỏ. Bộ kiểm tra dưới đây giới hạn cách liệt kê đó ở `n≤10`.

Ba tầng đối chiếu có vai trò khác nhau:

| Tầng | Kiểm tra chủ yếu |
|---|---|
| Liệt kê đường nhỏ với DP cơ sở | Mô hình, điều kiện chuyển và cơ sở |
| DP cơ sở với deque | Hiện thực tối ưu và bất biến ứng viên |
| Dữ liệu giới hạn với bản tối ưu | Lượng công việc, bộ nhớ, kiểu số và nhập xuất |

Không tầng nào thay thế chứng minh đúng trên toàn bộ đầu vào hợp lệ.
## 7. Bộ kiểm tra C++17 tự chứa

Chương trình dưới đây là **bộ kiểm tra**, không phải chương trình đọc một test của bài toán để nộp. Nó chứa cả DP cơ sở, bản deque, phép liệt kê đường nhỏ, ca cố định, liệt kê đầu vào nhỏ và sinh ngẫu nhiên có seed cố định.

Nếu tìm được khác biệt, chương trình dừng ở ca đầu tiên, ghi mô tả ra `cerr` và xuất nguyên đầu vào để tái hiện ra `cout`. Nếu mọi ca đã tạo đều qua, nó in số ca đã kiểm tra; dòng đó chỉ xác nhận những ca đã chạy, không phải một chứng minh cho mọi đầu vào.

```cpp
#include <algorithm>
#include <deque>
#include <iostream>
#include <random>
#include <string>
#include <vector>
using namespace std;

using Cost = long long;
constexpr Cost INF = 4000000000000000000LL;
constexpr unsigned SEED = 0xC0FFEEu;

struct TestCase {
    int jumpLimit;
    vector<Cost> cost;      // Vi tri 0 duoc giu de danh so thong nhat.
    vector<int> blocked;
};

vector<Cost> basicDp(const TestCase& test) {
    int n = static_cast<int>(test.cost.size()) - 1;
    vector<Cost> dp(n + 1, INF);
    dp[0] = 0;

    for (int i = 1; i <= n; ++i) {
        if (test.blocked[i]) {
            continue;
        }
        Cost best = INF;
        for (int j = max(0, i - test.jumpLimit); j < i; ++j) {
            best = min(best, dp[j]);
        }
        if (best != INF) {
            dp[i] = best + test.cost[i];
        }
    }
    return dp;
}

vector<Cost> optimizedDp(const TestCase& test) {
    int n = static_cast<int>(test.cost.size()) - 1;
    vector<Cost> dp(n + 1, INF);
    deque<int> candidates;
    dp[0] = 0;
    candidates.push_back(0);

    for (int i = 1; i <= n; ++i) {
        while (!candidates.empty()
               && candidates.front() < i - test.jumpLimit) {
            candidates.pop_front();
        }

        if (!test.blocked[i] && !candidates.empty()) {
            dp[i] = dp[candidates.front()] + test.cost[i];
        }

        if (dp[i] == INF) {
            continue;
        }
        while (!candidates.empty()
               && dp[candidates.back()] >= dp[i]) {
            candidates.pop_back();
        }
        candidates.push_back(i);
    }
    return dp;
}

void enumeratePaths(const TestCase& test, int position,
                    Cost pathCost, vector<Cost>& answer) {
    answer[position] = min(answer[position], pathCost);
    int n = static_cast<int>(test.cost.size()) - 1;

    for (int step = 1;
         step <= test.jumpLimit && position + step <= n;
         ++step) {
        int next = position + step;
        if (!test.blocked[next]) {
            enumeratePaths(test, next,
                           pathCost + test.cost[next], answer);
        }
    }
}

string showCost(Cost value) {
    return value == INF ? "INF" : to_string(value);
}

bool reportFailure(const TestCase& test,
                   unsigned long long caseId,
                   const string& stage, int position,
                   Cost expected, Cost actual) {
    int n = static_cast<int>(test.cost.size()) - 1;
    cerr << "seed=" << SEED << " case=" << caseId
         << " stage=" << stage << " position=" << position << '\n';
    cerr << "expected=" << showCost(expected)
         << " actual=" << showCost(actual) << '\n';

    // stdout chi chua du lieu dau vao de tai hien loi.
    cout << n << ' ' << test.jumpLimit << '\n';
    for (int i = 1; i <= n; ++i) {
        cout << test.cost[i] << ' ' << test.blocked[i] << '\n';
    }
    return false;
}

bool checkCase(const TestCase& test, unsigned long long caseId) {
    vector<Cost> slow = basicDp(test);
    vector<Cost> fast = optimizedDp(test);
    int n = static_cast<int>(test.cost.size()) - 1;

    for (int i = 0; i <= n; ++i) {
        if (slow[i] != fast[i]) {
            return reportFailure(test, caseId, "basic_vs_optimized",
                                 i, slow[i], fast[i]);
        }
    }

    if (n <= 10) {
        vector<Cost> fromPaths(n + 1, INF);
        enumeratePaths(test, 0, 0, fromPaths);
        for (int i = 0; i <= n; ++i) {
            if (fromPaths[i] != slow[i]) {
                return reportFailure(test, caseId, "paths_vs_basic",
                                     i, fromPaths[i], slow[i]);
            }
        }
    }
    return true;
}

int main() {
    unsigned long long passed = 0;
    auto run = [&](const TestCase& test) {
        if (!checkCase(test, passed + 1)) {
            return false;
        }
        ++passed;
        return true;
    };

    vector<TestCase> fixed = {
        {3, {0}, {0}},
        {1, {0, -1}, {0, 0}},
        {1, {0, 5, 7}, {0, 0, 0}},
        {2, {0, 100, 1}, {0, 0, 0}},
        {2, {0, 5, -3, 7}, {0, 1, 0, 0}},
        {2, {0, 0, 0, 0}, {0, 0, 0, 0}},
        {1, {0, 0, 1}, {0, 1, 0}},
        {2, {0, 1, 5, 6, 1}, {0, 0, 1, 1, 0}},
        {8, {0, 9, -2, 4}, {0, 0, 0, 0}}
    };
    for (const TestCase& test : fixed) {
        if (!run(test)) {
            return 1;
        }
    }

    // Moi vi tri co 4 lua chon:
    // bi chan, hoac mo voi chi phi -1, 0, 1.
    for (int n = 0; n <= 6; ++n) {
        int variants = 1;
        for (int i = 0; i < n; ++i) {
            variants *= 4;
        }

        for (int encoded = 0; encoded < variants; ++encoded) {
            for (int k = 1; k <= n + 1; ++k) {
                TestCase test{k, vector<Cost>(n + 1, 0),
                              vector<int>(n + 1, 0)};
                int code = encoded;
                for (int i = 1; i <= n; ++i) {
                    int option = code % 4;
                    code /= 4;
                    if (option == 0) {
                        test.blocked[i] = 1;
                    } else {
                        test.cost[i] = option - 2;
                    }
                }
                if (!run(test)) {
                    return 1;
                }
            }
        }
    }

    mt19937 random(SEED);
    uniform_int_distribution<int> sizeDistribution(0, 50);
    uniform_int_distribution<int> costDistribution(-10, 10);
    uniform_int_distribution<int> blockedDistribution(0, 4);

    for (int iteration = 0; iteration < 10000; ++iteration) {
        int n = sizeDistribution(random);
        int k = uniform_int_distribution<int>(1, n + 3)(random);
        TestCase test{k, vector<Cost>(n + 1, 0),
                      vector<int>(n + 1, 0)};

        for (int i = 1; i <= n; ++i) {
            test.cost[i] = costDistribution(random);
            test.blocked[i] = blockedDistribution(random) == 0;
        }
        if (!run(test)) {
            return 1;
        }
    }

    cout << "PASS " << passed << " generated cases\n";
    return 0;
}
```

Mã không chạy bản cơ sở trên `n=200000`. Nó chủ động giữ dữ liệu đối chiếu nhỏ để bản dễ hiểu vẫn thực hiện được.

Mỗi trạng thái hợp lệ có trị tuyệt đối không vượt `n·10^9≤2·10^14` theo đề chính. Vì vậy `long long` chứa được chi phí, `INF=4·10^18` nằm ngoài mọi kết quả hợp lệ, và mã không cộng từ `INF`.

## 8. Phạm vi của bộ sinh trong mã

Phần liệt kê đầu vào thử mọi mảng độ dài `0..6` trên bốn loại vị trí: bị chặn hoặc mở với chi phí `-1,0,1`. Mỗi mảng được thử với `K=1..n+1`.

Đây là bao phủ đầy đủ **miền nhỏ đã mô tả**, không phải mọi chi phí trong đề. Chi phí của vị trí bị chặn không ảnh hưởng đường hợp lệ, nên bộ sinh đặt nó bằng `0` để tránh tạo nhiều ca tương đương không cần thiết.

Phần ngẫu nhiên mở rộng độ dài tới `50`, chi phí tới khoảng `[-10,10]` và thay đổi mật độ vị trí chặn. Seed cố định giúp tái hiện khi giữ cùng cách sinh và môi trường tương ứng.

Để tái hiện chắc chắn, vẫn phải giữ nguyên ca lỗi được xuất ra. Thêm một lần gọi bộ sinh hoặc đổi cách phân phối số ngẫu nhiên có thể đổi các ca sau; thư viện và môi trường cũng có thể ảnh hưởng cách ánh xạ từ bộ sinh sang phân phối.

Lưu đầu vào cụ thể hữu ích hơn việc chỉ ghi “sai ở iteration 735”. Số thứ tự đó không còn đủ khi mã sinh đã thay đổi.

### Bộ sinh ngẫu nhiên không tự kiểm tra mọi điều quan trọng

Với `n≤50` và chi phí nhỏ, mã chưa làm lộ tràn 32 bit hoặc lượng bộ nhớ ở giới hạn lớn. Cần bổ sung ca có cấu trúc và cận biết trước cho các vấn đề đó.

Ngược lại, một ca lớn ngẫu nhiên không có đáp án đối chiếu không chứng minh tính đúng. Hai nhóm dữ liệu kiểm tra những câu hỏi khác nhau.

## 9. Đưa bản tối ưu thành chương trình giải bài

Giữ `TestCase`, `INF` và `optimizedDp` từ mã trên, nhưng thay `main` kiểm tra bằng `main` đọc đầu vào của đề:

```cpp
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, k;
    cin >> n >> k;
    TestCase test{k, vector<Cost>(n + 1, 0),
                  vector<int>(n + 1, 0)};
    for (int i = 1; i <= n; ++i) {
        cin >> test.cost[i] >> test.blocked[i];
    }

    vector<Cost> dp = optimizedDp(test);
    if (dp[n] == INF) {
        cout << "IMPOSSIBLE\n";
    } else {
        cout << dp[n] << '\n';
    }
    return 0;
}
```

Đây là một lựa chọn `main` khác, không ghép hai hàm `main` trong cùng một chương trình. Khi nộp, đầu ra chỉ theo hợp đồng của đề; seed, số ca và ghi vết thuộc bộ kiểm tra riêng.

Việc tách bộ kiểm tra khỏi chương trình giải cũng tránh vô tình chạy bản `O(nK)` hoặc liệt kê đường theo hàm mũ trên dữ liệu lớn của hệ thống chấm.
## 10. Ca có chủ đích trước khi tăng số lần ngẫu nhiên

Mỗi hàng là một đầu vào độc lập; vị trí ghi `(chi phí, cờ chặn)`, không liệt kê nguồn `0`.

| Các vị trí | K | Đáp án | Điều cần kiểm tra |
|---|---:|---|---|
| Không có, `n=0` | 1 | 0 | Nguồn đồng thời là đích |
| `(-1,0)` | 1 | -1 | Chi phí âm là đáp án thật |
| `(5,0),(7,0)` | 1 | 12 | Không giữ nguồn đã hết hạn |
| `(100,0),(1,0)` | 2 | 1 | Bước dài đúng K phải được phép |
| `(0,1),(1,0)` | 1 | `IMPOSSIBLE` | Không truyền từ vị trí chặn |
| `(5,1),(-3,0),(7,0)` | 2 | 4 | Nhảy qua vị trí chặn |
| `(0,0),(0,0),(0,0)` | 2 | 0 | Nhiều ứng viên hòa |
| `(1,0),(5,1),(6,1),(1,0)` | 2 | `IMPOSSIBLE` | Khoảng trống không vượt được |
| `(9,0),(-2,0),(4,0)` | 8 | 2 | K lớn hơn n và chi phí âm có ích |
| Ba vị trí đều `(1000000000,0)` | 1 | 3000000000 | Tổng vượt 32 bit |

Ở hàng `K=8`, đi thẳng tới đích tốn `4`, nhưng đi `0->2->3` tốn `-2+4=2`. Vì vậy không được dùng giả thiết “ít bước hơn luôn rẻ hơn”.

Các ca nên được chọn theo nhánh mã hoặc một giả thiết cụ thể. Thêm một nghìn mảng chỉ có chi phí dương và không chặn không thay thế được ca bất khả thi, hòa hoặc âm.

### Dữ liệu tạo các hành vi khác nhau của deque

- `K=1`: mỗi bước chỉ có một nguồn hợp lệ, giúp kiểm tra hết hạn.
- `K≥n`: nguồn `0` có thể tồn tại lâu nếu chưa bị một nguồn tốt hơn loại.
- Chi phí đều dương: có thể giữ nhiều ứng viên đến lúc chúng hết hạn.
- Chi phí đều âm: nguồn mới thường tốt hơn, tạo nhiều lần xóa đuôi.
- Chi phí bằng `0`: nhiều nguồn hòa, kiểm tra quy tắc loại ứng viên bằng nhau.
- Một dãy vị trí bị chặn dài `K`: có thể làm deque rỗng và phần sau không tới được.

Một vòng lặp xóa nhiều phần tử trong một lượt vẫn có thể có tổng thời gian tuyến tính. Để kiểm tra cận, đếm tổng số lần thêm và xóa trên toàn ca, không chỉ nhìn lượt có vẻ đắt nhất.

## 11. Kiểm tra bộ kiểm tra bằng các lỗi có chủ ý

Một bộ đối chiếu chạy xong nhưng chưa từng có khả năng báo lỗi có thể đang so nhầm cùng một hàm, không gọi bản tối ưu, hoặc không kiểm tra đúng các trạng thái.

Khi tự phát triển bộ kiểm tra, có thể tạm tạo một bản sai đã biết để xem ca phù hợp có bị phát hiện không. Chỉ thay trên bản thử riêng và hoàn trả thay đổi sau khi kiểm tra.

| Lỗi có chủ ý | Ca phân biệt | Kết quả đúng |
|---|---|---|
| Xóa nguồn có chỉ số `<=i-K` | Một vị trí mở chi phí 5, `K=1` | 5 |
| Không xóa nguồn hết hạn | Chi phí `[5,7]`, đều mở, `K=1` | 12 |
| Giữ deque theo chiều max thay vì min | Chi phí `[5,1]`, đều mở, `K=2` | 1 |
| Không khởi tạo nguồn 0 | Một vị trí mở chi phí 5 | 5 |
| Cộng từ INF không kiểm tra | Vị trí 1 chặn, vị trí 2 mở chi phí -1, `K=1` | `IMPOSSIBLE` |
| Dùng kiểu 32 bit cho tổng | Ba chi phí `10^9`, đều mở, `K=1` | 3000000000 |

Dấu hết hạn đúng là `<i-K`: nguồn `j=i-K` có bước dài đúng `K`, vẫn hợp lệ.

Nếu bỏ kiểm tra trước khi cộng, `INF+(-1)` thành một số khác `INF` dù không có đường đi. Đây là lỗi ý nghĩa sentinel ngay cả khi chưa tràn kiểu.

### Không phải mọi thay đổi đều phải bị báo sai

Đổi điều kiện xóa đuôi từ `>=` sang `>` có thể giữ nguyên mọi giá trị đúng của bài mẫu. Bộ kiểm tra không nên bắt lỗi chỉ vì deque dài hơn hoặc cha khác.

Kiểm tra lỗi có chủ ý cần có một dự đoán rõ ràng về tính sai trên hợp đồng đầu ra. Nó không có nghĩa mọi sửa đổi cú pháp đều phải làm kết quả khác.

### Kiểm tra độc lập công thức chung

Giả sử cả hai bản đều dùng `cost[j]+cost[i]` thay cho `D[j]+cost[i]`. Với `K=1`, chi phí `[2,3,4]` phải cho `9`, nhưng công thức sai chỉ nhìn hai chi phí kề có thể cho `7` tại đích.

Nếu hai bản cùng chép lỗi đó, so chúng với nhau có thể không báo gì. Liệt kê đường từ định nghĩa sẽ thấy đường bắt buộc `0->1->2->3` trả cả ba chi phí và phát hiện sai khác.

Bộ đối chiếu không có một nguồn đúng tuyệt đối chỉ vì được gọi là “bản chuẩn”. Độ đơn giản, chứng minh và phép kiểm tra từ định nghĩa đều giúp tăng độ tin cậy của nó.

## 12. Khi có ca sai, lưu gì trước khi sửa?

Giữ tối thiểu:

- Toàn bộ đầu vào, không chỉ seed hoặc một dòng mô tả.
- Tên hai cách đang so và phiên bản mã tương ứng.
- Chỉ số trạng thái đầu tiên khác nhau.
- Hai giá trị và tình trạng tới được tại đó.
- Các trạng thái nguồn và cửa sổ hợp lệ của bước sai.

Với deque, trên ca nhỏ có thể ghi thêm:

```text
i, cua so [max(0,i-K), i-1]
dp cac nguon trong cua so
deque truoc khi xoa het han
deque sau khi xoa het han
nguon duoc chon va gia tri dp[i]
deque sau khi chen i
```

Nếu trạng thái đầu tiên sai là `i`, so đầu deque với một lần quét trực tiếp các nguồn của riêng cửa sổ đó. Việc này giúp tách lỗi đánh giá nguồn với lỗi cộng chi phí hoặc xử lý cờ chặn.

Ghi vết vào luồng riêng hoặc bản thử riêng. Nếu bài nộp chỉ cần một đáp án, các dòng debug trong đầu ra chính có thể làm một thuật toán đúng bị chấm sai định dạng.

Không xóa ca lỗi ngay khi một bản sửa cho kết quả đúng. Giữ nó như một ca hồi quy và chạy lại cùng các nhóm ca đã có sau thay đổi có liên quan.

## 13. Thu nhỏ phản ví dụ nhưng giữ đúng hợp đồng

Mục tiêu của việc thu nhỏ là làm nguyên nhân dễ nhìn, trong khi điều kiện “hai cách cho kết quả khác nhau” vẫn còn đúng.

Một quy trình thủ công hoặc tự động có thể thử:

1. Cắt bớt phần cuối sau trạng thái sai đầu tiên.
2. Giảm `K` nếu vẫn giữ được sai khác và `K≥1`.
3. Xóa từng khối vị trí, đánh lại chỉ số rồi chạy lại cả hai cách.
4. Đưa chi phí về `0`, `1`, `-1` hoặc giảm trị tuyệt đối.
5. Thay các cờ chặn khi phù hợp để xem yếu tố nào cần cho lỗi.

Chỉ chấp nhận một thay đổi khi ca mới vẫn hợp lệ và vẫn làm phép đối chiếu thất bại.

### Xóa phần tử không bảo toàn sẵn lời giải

Khi xóa một vị trí, khoảng cách giữa các vị trí còn lại thay đổi. Một bước trước đây dài hơn `K` có thể trở thành hợp lệ. Vì vậy không giữ đáp án cũ như một hằng số rồi đánh giá ca mới.

Phải chạy lại cả hai phiên bản trên đầu vào mới. Thu nhỏ phản ví dụ là giữ **tính chất sai khác**, không nhất thiết giữ nguyên giá trị đáp án của ca gốc.

### Một phản ví dụ nhỏ có thể giải thích cả một lỗi lớn

Ca sai dài hàng nghìn vị trí do hết hạn có thể thu về hai vị trí `[5,7]`, `K=1`. Ca sai do loại nhầm biên có thể thu về một vị trí với bước dài đúng `K`.

Những ca này cho phép viết một câu nguyên nhân cụ thể: “nguồn tại đúng khoảng cách K bị xóa”, thay cho việc chỉ biết chương trình sai trên một mảng dài.

Không bắt buộc tìm ca nhỏ nhất tuyệt đối. Một ca đủ ngắn để lần theo và đủ rõ để giải thích thường đã hữu ích cho sửa lỗi và kiểm tra hồi quy.

## 14. Kiểm tra nghiệm dựng lại và các tình huống hòa

Nếu mở rộng bài để in đường đi, hai bản có thể chọn các đường khác nhau mà cùng đạt tối ưu. Không so trực tiếp hai vector đỉnh rồi coi mọi khác biệt là sai.

Với từng nghiệm được dựng, kiểm tra từ dữ liệu gốc:

- Bắt đầu ở `0`, kết thúc đúng `n`.
- Chỉ số tăng và mỗi bước dài trong `1..K`.
- Không đáp vào vị trí bị chặn.
- Tổng chi phí các điểm đáp bằng giá trị đã báo.
- Không đưa chi phí nguồn vào tổng nếu hợp đồng quy định nguồn miễn phí.

Nếu mục tiêu chỉ là chi phí nhỏ nhất, một đường bất kỳ đạt chi phí đó là đủ. Nếu đề yêu cầu ít bước nhất trong các đường rẻ nhất, trạng thái hoặc phép so sánh phải mang mục tiêu phụ tương ứng.

Nếu cần đếm số đường tối ưu, chỉ giữ một nguồn đại diện cho mỗi giá trị min sẽ không giữ được toàn bộ số cách. Bản deque của bài chưa có thông tin tần suất hoặc trọng số của những nguồn hòa.

Một bộ đối chiếu nên phản ánh chính xác loại đầu ra của bài, tránh vừa quá yếu chỉ so số cuối, vừa quá chặt bắt hai nghiệm tối ưu phải giống hệt nhau.

## 15. Kiểm tra điều kiện toán học của một tối ưu

Không chỉ so đáp án; nếu có thể, quan sát trực tiếp điều kiện mà tối ưu dựa vào.

| Kỹ thuật | Bản cơ sở có thể giúp kiểm tra điều gì trên dữ liệu nhỏ? |
|---|---|
| Prefix/suffix sum | Tập nguồn có đúng đoạn chỉ số và cùng lớp không |
| Deque đơn điệu | Min cửa sổ và khả năng trội của nguồn bị bỏ |
| Divide and conquer optimization | Điểm tối ưu thật của từng trạng thái có đơn điệu không |
| Li Chao tree | Cực trị của danh sách đường hợp lệ tại mỗi điểm hỏi |
| Nén lớp DP | Mỗi nguồn được đọc thuộc lớp cũ hay lớp mới theo công thức |

Với tối ưu chia để trị, hãy lấy điểm tối ưu bằng cách thử đầy đủ trên dữ liệu nhỏ. Điểm do bản tối ưu trả ra đã bị giới hạn bởi chính phạm vi đệ quy, nên việc chúng trông đơn điệu chưa xác nhận điểm thật không bị bỏ sót.

Với Li Chao, giữ một danh sách các đường đã được phép thêm tại đúng thời điểm đó, rồi đánh giá trực tiếp. Nếu danh sách đối chiếu chứa cả đường tương lai thì bộ kiểm tra cũng đã giải nhầm công thức.

Với prefix, so toàn bộ lớp ngay sau mỗi lượt có thể tìm lỗi đầu mút sớm hơn chỉ so đáp án cuối.

### Thử nhiều ca không thay chứng minh điều kiện

Một thuộc tính có thể đúng trên hàng vạn ca nhỏ nhưng hỏng trên một cấu trúc hiếm hoặc chỉ khi vượt một kích thước nào đó. Kiểm thử là công cụ tìm phản ví dụ và lỗi hiện thực, không phải cách suy ra một định lý từ việc chưa thấy sai.

Ngược lại, một phản ví dụ hợp lệ đủ để bác bỏ một khẳng định áp dụng cho mọi đầu vào. Khi tìm được nó, cần sửa giả thiết hoặc đổi kỹ thuật, không chỉ điều chỉnh vài đầu mút để khớp riêng ca ấy.

## 16. Dữ liệu lớn kiểm tra giới hạn bằng cách nào?

Không chạy bản cơ sở quá chậm trên giới hạn lớn chỉ để giữ hình thức đối chiếu. Dùng các họ dữ liệu có đáp án suy được hoặc các tính chất kiểm tra được.

Với bài nhảy:

- `K=1`, không chặn: có một đường duy nhất, đáp án là tổng mọi chi phí.
- Mọi chi phí bằng `0`, không chặn: đáp án bằng `0` với mọi `K≥1`.
- Mọi chi phí bằng `-1`, không chặn: tối ưu đáp xuống mọi vị trí, đáp án `-n`.
- `K≥n`, mọi chi phí dương: đi thẳng tới đích là tốt nhất, đáp án `cost[n]` khi `n>0`.
- Có một dải `K` vị trí chặn liên tiếp ngăn nguồn với phần sau: không thể vượt qua bằng bước dài tối đa `K`.

Các họ trên giúp kiểm tra chi phí lớn, trường hợp xóa đuôi nhiều, ứng viên tồn tại lâu và khả năng deque rỗng.

Có thể đếm số lần `push`, `pop_front`, `pop_back` trong một bản kiểm tra: mỗi chỉ số chỉ được đưa vào một lần và chỉ có thể bị xóa một lần. Tổng số lần xóa không vượt tổng số lần thêm, dù một lượt có nhiều lần `pop`.

Không cần giữ log chi tiết ở mọi bước khi đo thời gian. Việc in hàng trăm nghìn dòng có thể chi phối thời gian của chính thuật toán cần đánh giá.

### Kiểm tra tràn và truy cập bộ nhớ

Nếu môi trường C++ hỗ trợ, có thể dùng các công cụ phát hiện truy cập không hợp lệ và hành vi không xác định trên bản thử nhỏ. Chúng hỗ trợ tìm lỗi như đọc ngoài vector hoặc tràn số có dấu, nhưng không phát hiện được mọi công thức sai.

Bản có kiểm tra bổ sung có thể chậm hơn đáng kể. Không dùng thời gian của nó như thể đó là thời gian bản nộp đã tối ưu, và không cần chạy nó trên một bản vét cạn quá lớn.

## 17. Những tính chất bổ sung có thể kiểm tra

### Mở rộng giới hạn bước không làm chi phí tối ưu tệ hơn

Nếu tăng `K` trên cùng đầu vào, mọi đường cũ vẫn hợp lệ. Khi cả hai đích đều tới được, chi phí tối ưu mới không lớn hơn cũ.

Nếu đích cũ bất khả thi, đích mới có thể trở nên tới được. Cần so khả năng tới được trước, không dùng sentinel như một chi phí thường rồi cộng hoặc trừ nó.

### Bỏ chặn một vị trí không loại một đường cũ

Mở thêm vị trí không thể làm mất khả năng tới được hoặc làm giá trị tối ưu tăng. Nó có thể tạo đường rẻ hơn, đặc biệt khi chi phí vị trí đó âm.

### Thay chi phí của một vị trí vẫn bị chặn không đổi kết quả

Không đường hợp lệ nào đáp xuống đó. Vì vậy mọi `D[i]` phải giữ nguyên khi chỉ đổi chi phí của một vị trí vẫn bị chặn.

Đây là một phép biến đổi giúp phát hiện việc bản nào đó đang dùng chi phí vị trí chặn dù chưa có đường hợp lệ tới nó.

### Nhân mọi chi phí với hệ số nguyên dương

Khi kết quả và các phép tính còn nằm trong miền số hợp lệ, mọi tổng đường cùng được nhân hệ số. Tình trạng tới được giữ nguyên; các giá trị hữu hạn tối ưu cũng nhân theo.

### Không cộng hằng số một cách máy móc

Cộng cùng một hằng số vào mọi chi phí đáp xuống không nhất thiết chỉ cộng một lượng cố định vào đáp án. Các đường có số bước khác nhau, nên được cộng thêm những lượng khác nhau và thứ tự tối ưu có thể đổi.

Một tính chất dùng làm chuẩn kiểm tra cũng cần được chứng minh. Bộ kiểm tra có một giả thiết sai có thể báo lỗi cho một chương trình đúng.

## 18. Báo cáo kết quả kiểm tra đúng mức bằng chứng

Khi đã tự chạy bộ kiểm tra trong quá trình giải đề, một báo cáo hữu ích nên nêu:

- Đã so những phiên bản nào và ý nghĩa trạng thái có giống nhau không.
- Đã liệt kê miền nhỏ nào, sinh bao nhiêu ca và giữ seed hoặc đầu vào lỗi ra sao.
- Có kiểm tra toàn bộ trạng thái hay chỉ đáp án.
- Có thử dữ liệu giới hạn và kiểu số lớn hay không.
- Có hạn chế gì còn lại, chẳng hạn chưa kiểm tra truy vết hoặc chưa đo bộ nhớ thực tế.

Chỉ ghi “đã test random” không cho biết độ dài, miền giá trị, cờ chặn hay khả năng gặp hòa. “PASS” của một bộ sinh nhỏ cũng không đồng nghĩa đã qua hệ thống chấm của đề.

Sau một sửa đổi có thể ảnh hưởng thuật toán, chạy lại các ca liên quan và các ca hồi quy đã giữ. Nếu không thay đổi và không có nghi vấn mới, không cần lặp vô hạn cùng bộ kiểm tra chỉ để tạo thêm một dòng PASS giống hệt.

Các mã và ca trong bài này là hướng dẫn để tự thực hành. Chưa có lần chạy bộ kiểm tra, benchmark hoặc verdict của hệ thống chấm được khẳng định ở đây.

## 19. Câu hỏi tự kiểm tra

### Câu 1: Vì sao giữ một bản DP O(nK) vẫn hữu ích sau khi đã có bản O(n)?

**Gợi ý giải:** Nó trực tiếp xét mọi nguồn của công thức nên dễ kiểm tra hơn. Trên dữ liệu nhỏ, nó là điểm đối chiếu độc lập với cách duy trì deque và giúp tìm trạng thái sai đầu tiên.

### Câu 2: Hai bản cho cùng đáp án trên nhiều ca có chứng minh mô hình đúng không?

**Gợi ý giải:** Không. Chúng có thể dùng cùng một công thức sai hoặc chưa gặp cấu trúc làm lỗi xuất hiện. Cần chứng minh mô hình và có thể bổ sung liệt kê đường từ định nghĩa trên dữ liệu rất nhỏ.

### Câu 3: Vì sao không chỉ so D[n]?

**Gợi ý giải:** Sai ở trạng thái giữa có thể không ảnh hưởng đích hoặc bị đích bất khả thi che khuất. So mọi trạng thái giúp phát hiện sớm và khoanh vùng cửa sổ hoặc phép chuyển gây lỗi.

### Câu 4: Nguồn j=i-K có phải đã hết hạn không?

**Gợi ý giải:** Không. Nó tạo bước dài đúng `K`, vẫn hợp lệ. Chỉ xóa nguồn có `j<i-K`.

### Câu 5: Hai deque chọn cha khác nhau khi giá trị hòa có luôn là lỗi không?

**Gợi ý giải:** Không nếu đề chỉ yêu cầu giá trị hoặc một nghiệm bất kỳ. Hãy kiểm tra tính hợp lệ và giá trị của nghiệm; chỉ yêu cầu cùng cha khi hợp đồng thật sự có quy tắc ưu tiên tương ứng.

### Câu 6: Tại sao lưu seed chưa đủ để giữ một ca sai lâu dài?

**Gợi ý giải:** Khi số lần gọi bộ sinh, cách phân phối hoặc môi trường thay đổi, cùng seed có thể không tái tạo đúng ca đã quan sát. Lưu nguyên đầu vào và phiên bản mã giúp tái hiện chắc chắn hơn.

### Câu 7: Xóa một vị trí khi thu nhỏ ca có được giữ nguyên đáp án cũ không?

**Gợi ý giải:** Không. Chỉ số và khoảng cách bước thay đổi, nên tập đường hợp lệ cũng có thể đổi. Cần chạy lại hai cách trên ca mới và chỉ giữ thay đổi nếu sai khác vẫn tồn tại.

### Câu 8: Có cần chạy bản cơ sở trên n=200000 để kiểm tra giới hạn không?

**Gợi ý giải:** Không nếu nó quá chậm. Dùng các họ dữ liệu lớn có công thức đáp án, các tính chất đã chứng minh và phép đếm thao tác. Đối chiếu trực tiếp giữ ở miền nhỏ đủ để bản cơ sở thực hiện được.