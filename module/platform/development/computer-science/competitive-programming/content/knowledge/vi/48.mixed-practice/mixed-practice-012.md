# Hoàn thiện hồ sơ một bài thi với mã nguồn, bộ sinh, phản ví dụ và hai phương án đã đo

Một bài được chấp nhận chưa chắc đã có hồ sơ đủ tốt để học lại. Hồ sơ cần trả lời được bốn câu hỏi: chương trình nào đã chạy, đầu vào nào đã dùng, lỗi nào đã được chứng minh và số đo nào dẫn đến lựa chọn cuối cùng.

Trong chương Thực hành tổng hợp của COMPUTER_SCIENCE_COMPETITIVE_PROGRAMMING, mục tiêu là biến một lượt giải có giới hạn thời gian và bộ nhớ thành kết quả có thể tái hiện. Không biến việc đóng gói thành một cuộc thi mới, và không gọi một bảng dự kiến là “đã đo”.

## 1. Chốt kết quả thi trước khi sửa tiếp

Trong tình huống `thi-thu-90-phut`, ba vị trí A, B, C lần lượt dùng CSES 1094, 1634, 1667, mỗi bài một điểm. Chỉ bài có lần nộp được chấp nhận trong 90 phút mới tính điểm. Nếu đã biết một đề, phải ghi mã thay thế trước khi bấm giờ. Bài làm ngoại tuyến là “chưa chấm”; kết quả sau hạn không được cộng ngược vào điểm thi.

Giữ nguyên nhật ký với tiêu đề:

~~~csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
~~~

Mỗi lần nộp là một dòng. Bài chưa nộp vẫn có ghi chép thời điểm dừng và vướng mắc. Khi tính thời gian thực làm một bài, cộng các đoạn đang làm bài đó, không lấy chênh lệch đồng hồ rồi bỏ qua thời gian đã chuyển sang bài khác.

Trước khi tiếp tục sửa, giữ một bản mã tương ứng với lần nộp trong giờ thi. Mã hoàn thiện sau đó phải phân biệt được với bản thi. Tương tự, phân biệt:

| Bằng chứng | Có thể kết luận | Không thể kết luận |
|---|---|---|
| Tự tính một ví dụ nhỏ | Chương trình khớp ví dụ đó | Đúng trên mọi đầu vào |
| Đối chiếu hai chương trình trên bộ sinh | Chưa thấy khác biệt trên các ca đã chạy | Hai chương trình chắc chắn đúng |
| Được hệ thống chấm chấp nhận | Bản nộp vượt qua bộ kiểm tra của hệ thống | Có thể áp dụng cho bài khác hoặc ràng buộc khác |
| Đo thời gian tại máy cá nhân | Chi phí trên máy, bản biên dịch và đầu vào đã ghi | Thời gian chính xác trên máy chấm |

Không cần đưa toàn bộ đề vào hồ sơ; cần ghi đủ mã bài, quy ước đầu vào, giới hạn và những giả định ảnh hưởng lời giải.

## 2. Chọn một bài để hoàn thiện trọn vẹn

Ví dụ xuyên suốt dưới đây là **bài tổng đoạn tự thiết kế để minh họa hồ sơ**, không phải nội dung của ba đề CSES ở trên. Nó cụ thể hóa phần phỏng vấn truy vấn trong buổi luyện. Không đưa kết quả ví dụ này vào điểm thi.

### Đề bài dùng trong bài học

Có mảng số nguyên `a[1..n]` và `q` thao tác, xử lý đúng thứ tự:

- `1 p x`: gán `a[p] = x`, không phải cộng thêm `x`.
- `2 l r`: in tổng `a[l] + ... + a[r]`, lấy cả hai đầu.

Ràng buộc của ví dụ:

- `1 ≤ n, q ≤ 200000`.
- Giá trị ban đầu và giá trị gán thuộc `[-1000000, 1000000]`.
- `1 ≤ p ≤ n` và `1 ≤ l ≤ r ≤ n`.
- Dòng đầu là `n q`, dòng tiếp theo chứa `n` phần tử; tiếp theo là `q` thao tác.
- Mỗi thao tác loại 2 in một dòng, không in gì cho thao tác loại 1.

Tổng có trị tuyệt đối tối đa `200000 × 1000000 = 200000000000`. Vì vậy dùng số nguyên có dấu 64 bit cho phần tử, tổng và độ chênh cập nhật.

### Ca mẫu và phần tự đối chiếu

Đầu vào:

~~~text
5 5
2 -1 3 0 4
2 1 5
1 2 5
2 2 4
1 5 -2
2 3 5
~~~

Tự tính kết quả trước khi xem đáp án:

<details>
<summary>Đáp án và diễn biến</summary>

~~~text
8
8
1
~~~

Ban đầu tổng cả mảng là 8. Sau lần gán thứ nhất, mảng là `[2, 5, 3, 0, 4]` nên tổng đoạn `[2,4]` bằng 8. Sau lần gán thứ hai, tổng đoạn `[3,5]` là `3 + 0 - 2 = 1`.

</details>

## 3. Hai phương án phải giải cùng một hợp đồng

**Phương án A: duyệt trực tiếp.** Lưu mảng hiện tại. Gán điểm trong `O(1)`; tính tổng đoạn trong `O(r-l+1)`. Bất biến là mảng lưu đúng mọi giá trị sau các phép gán đã xử lý. Đây là lời giải dễ kiểm tra để đối chiếu các ca nhỏ, không phải phương án bảo đảm đủ nhanh ở giới hạn lớn nhất.

**Phương án B: cây Fenwick.** Giữ mảng hiện tại và cây tổng. Với `lowbit(i) = i & -i`, ô `bit[i]` chứa tổng đoạn `[i-lowbit(i)+1, i]`.

- Tổng tiền tố được ghép từ các đoạn rời nhau bằng cách lùi `i -= lowbit(i)`.
- Tổng đoạn là `prefix(r) - prefix(l-1)`.
- Gán điểm phải đổi thành cộng `delta = x - a[p]` vào những ô cây chứa điểm `p`, rồi lưu `a[p] = x`.

Các đoạn được duyệt trong truy vấn tiền tố không chồng nhau và phủ đúng tiền tố cần tính. Khi cập nhật, chỉ các đoạn chứa điểm thay đổi được tăng đúng `delta`, nên bất biến được giữ.

| Thuộc tính | A: duyệt trực tiếp | B: Fenwick trong mã dưới |
|---|---|---|
| Khởi tạo | `O(n)` | `O(n log n)` do thêm từng phần tử |
| Gán điểm | `O(1)` | `O(log n)` |
| Hỏi tổng | `O(r-l+1)` | `O(log n)` |
| Xấu nhất cho toàn bộ dữ liệu | `O(n + qn)` | `O((n+q) log n)` |
| Số ô dữ liệu 64 bit | `n+1` | `2(n+1)` |

Số ô trên chỉ tính các vùng phần tử của `vector`, không phải bộ nhớ đỉnh của cả tiến trình. Với `n = 200000` và mỗi số chiếm 8 byte, phần này lần lượt là 1.600.008 và 3.200.016 byte. Đầu vào, thư viện chạy và phần quản lý vùng nhớ còn có chi phí riêng.

### Mã nguồn hoàn chỉnh: `solve.cpp`

Cùng một tệp hỗ trợ hai chế độ để giảm nguy cơ so sánh hai định dạng khác nhau. Cả hai đọc cùng đầu vào và in cùng định dạng.

~~~cpp
#include <iostream>
#include <string>
#include <vector>
using namespace std;

int main(int argc, char** argv) {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    if (argc != 2) {
        cerr << "Usage: solve naive|fenwick\n";
        return 2;
    }
    string mode = argv[1];
    if (mode != "naive" && mode != "fenwick") {
        cerr << "Unknown mode\n";
        return 2;
    }
    bool fast = (mode == "fenwick");

    int n, q;
    if (!(cin >> n >> q)) return 2;
    if (n < 1 || n > 200000 || q < 1 || q > 200000) return 2;

    vector<long long> a(n + 1);
    vector<long long> bit;
    if (fast) bit.assign(n + 1, 0);

    auto add = [&](int p, long long delta) {
        for (int i = p; i <= n; i += i & -i) {
            bit[i] += delta;
        }
    };
    auto prefix = [&](int p) {
        long long result = 0;
        for (int i = p; i > 0; i -= i & -i) {
            result += bit[i];
        }
        return result;
    };

    for (int i = 1; i <= n; ++i) {
        if (!(cin >> a[i]) || a[i] < -1000000 || a[i] > 1000000)
            return 2;
        if (fast) add(i, a[i]);
    }

    for (int k = 0; k < q; ++k) {
        int type;
        if (!(cin >> type)) return 2;

        if (type == 1) {
            int p;
            long long x;
            if (!(cin >> p >> x)) return 2;
            if (p < 1 || p > n || x < -1000000 || x > 1000000)
                return 2;
            if (fast) add(p, x - a[p]);
            a[p] = x;
        } else if (type == 2) {
            int l, r;
            if (!(cin >> l >> r)) return 2;
            if (l < 1 || r > n || l > r) return 2;

            long long answer = 0;
            if (fast) {
                answer = prefix(r) - prefix(l - 1);
            } else {
                for (int i = l; i <= r; ++i) answer += a[i];
            }
            cout << answer << '\n';
        } else {
            return 2;
        }
    }
    return 0;
}
~~~

Tệp này là chương trình phòng thí nghiệm có tham số dòng lệnh. Khi nộp một bài thật, phải chuyển thành định dạng mà đề yêu cầu và kiểm tra lại bản nộp; không giả định hệ thống chấm sẽ truyền `fenwick` cho chương trình.

## 4. Bộ sinh phải giúp tìm lỗi, không chỉ tạo dữ liệu lớn

Một bộ sinh tốt cần giữ lại được đầu vào gây lỗi. Seed chỉ là một phần bằng chứng; nếu thay bộ sinh hoặc môi trường, chỉ có seed có thể không đủ. Giữ cả tệp đầu vào gây lỗi và phiên bản bộ sinh.

Trước dữ liệu ngẫu nhiên, tự kiểm tra ít nhất các nhóm sau:

| Nhóm | Lỗi thường lộ ra |
|---|---|
| `n=1`, hỏi trước và sau gán | Sai chỉ số, tiền tố 0 |
| Giá trị âm, tổng bằng 0 | Giả định tổng không âm |
| Hỏi cả mảng, hỏi một điểm | Sai hai đầu đoạn |
| Gán cùng vị trí nhiều lần | Nhầm gán với cộng, không cập nhật giá trị cũ |
| Gán một phần tử về chính nó | Tính sai độ chênh bằng 0 |
| `n=200000`, toàn `1000000`, hỏi cả mảng | Tràn số nguyên 32 bit |

### Bộ sinh hoàn chỉnh: `gen.cpp`

Tham số là `seed n q update_percent`. Tỷ lệ cập nhật là xác suất theo từng thao tác, không cam kết đúng số lượng phần trăm trong một tệp. Các câu hỏi phối hợp đoạn toàn mảng, đoạn một điểm và đoạn ngẫu nhiên.

~~~cpp
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <random>
#include <string>
using namespace std;

int main(int argc, char** argv) {
    if (argc != 5) {
        cerr << "Usage: gen seed n q update_percent\n";
        return 2;
    }

    uint64_t seed;
    int n, q, updates;
    try {
        seed = stoull(argv[1]);
        n = stoi(argv[2]);
        q = stoi(argv[3]);
        updates = stoi(argv[4]);
    } catch (...) {
        return 2;
    }
    if (n < 1 || n > 200000 || q < 1 || q > 200000 ||
        updates < 0 || updates > 100) return 2;

    mt19937_64 rng(seed);
    auto value = [&]() -> long long {
        return static_cast<long long>(rng() % 2000001ULL) - 1000000;
    };
    auto position = [&]() -> int {
        return 1 + static_cast<int>(rng() % static_cast<uint64_t>(n));
    };

    cout << n << ' ' << q << '\n';
    for (int i = 1; i <= n; ++i) {
        if (i > 1) cout << ' ';
        cout << value();
    }
    cout << '\n';

    for (int k = 0; k < q; ++k) {
        if (static_cast<int>(rng() % 100ULL) < updates) {
            // Tách các lần gọi rng để thứ tự sinh luôn rõ ràng.
            int p = position();
            long long x = value();
            cout << "1 " << p << ' ' << x << '\n';
        } else {
            int l, r;
            int shape = static_cast<int>(rng() % 4ULL);
            if (shape == 0) {
                l = 1;
                r = n;
            } else if (shape == 1) {
                l = position();
                r = l;
            } else {
                l = position();
                r = position();
                if (l > r) swap(l, r);
            }
            cout << "2 " << l << ' ' << r << '\n';
        }
    }
}
~~~

Lấy phần dư có thể tạo thiên lệch xác suất rất nhỏ; bộ sinh này không tuyên bố lấy mẫu đều tuyệt đối. Với kiểm thử, ưu tiên bao phủ hình dạng dữ liệu và khả năng tái hiện. Nó cũng không bảo đảm xuất hiện các biên số học, nên không thay thế các ca cố định trong bảng trên.

### Đối chiếu cục bộ

Ví dụ lệnh sau dành cho PowerShell, trong thư mục làm việc do người học tự chọn có `g++` hỗ trợ C++17. Các lệnh chỉ chạy trên máy cá nhân, không nộp lên hệ thống chấm. Dùng `cmd /c` cho chuyển hướng để tránh khác biệt mã hóa đầu ra giữa các phiên bản PowerShell.

~~~powershell
g++ -std=c++17 -O2 -DNDEBUG solve.cpp -o solve.exe
if ($LASTEXITCODE -ne 0) { throw "Compile solve failed" }
g++ -std=c++17 -O2 -DNDEBUG gen.cpp -o gen.exe
if ($LASTEXITCODE -ne 0) { throw "Compile generator failed" }

foreach ($seed in 1..100) {
    cmd /c "gen.exe $seed 50 200 30 > case.in"
    if ($LASTEXITCODE -ne 0) { throw "Generator failed: $seed" }
    cmd /c "solve.exe naive < case.in > naive.out"
    if ($LASTEXITCODE -ne 0) { throw "Naive failed: $seed" }
    cmd /c "solve.exe fenwick < case.in > fenwick.out"
    if ($LASTEXITCODE -ne 0) { throw "Fenwick failed: $seed" }
    cmd /c "fc /b naive.out fenwick.out > nul"
    if ($LASTEXITCODE -ne 0) {
        throw "Mismatch: seed $seed. Keep case.in and both outputs."
    }
}
~~~

Đây là 100 ca nhỏ đối chiếu với cách duyệt trực tiếp, không phải chứng minh đúng. Nếu có khác biệt, dừng trước khi sinh ca tiếp theo để không ghi đè `case.in`. Kiểm tra thủ công một ca nhỏ để biết phía nào sai; không mặc định chương trình “nhanh” hay chương trình “chậm” luôn đúng.

## 5. Phản ví dụ phải đi cùng nhận định sai

Nhận định sai cần bác bỏ: “Xây tổng tiền tố một lần là đủ cho mọi truy vấn, kể cả sau khi có phép gán.”

Một ca dễ quan sát:

~~~text
3 3
4 1 2
2 1 3
1 2 7
2 1 3
~~~

Đáp án đúng lần lượt là 7 và 13. Cách dùng tổng tiền tố cũ sẽ trả 7 hai lần.

Có thể rút gọn thành:

~~~text
1 2
0
1 1 1
2 1 1
~~~

Đầu ra đúng:

~~~text
1
~~~

Nếu bỏ phần tử duy nhất thì không còn đầu vào hợp lệ. Nếu bỏ phép gán hoặc câu hỏi thì không còn quan sát được lỗi “tổng tiền tố cũ sau gán”. Vì vậy ca này đã rất nhỏ đối với lỗi đang xét. Không cần tuyên bố nó là phản ví dụ nhỏ nhất theo mọi thứ tự có thể nghĩ ra.

Ghi kèm bản mã sai, kết quả thực tế và nguyên nhân. Nếu chỉ có ca trên mà không còn mã sai, người đọc không kiểm tra được lời kể. Một bản ghi ngắn nên nêu:

- Quy tắc sai: tổng tiền tố xây trước không đổi sau phép gán.
- Kỳ vọng: `1`; kết quả của bản sai: `0`.
- Điều đã sửa: khi gán, dùng độ chênh cập nhật cấu trúc tổng.
- Kiểm tra hồi quy: đưa ca rút gọn vào bộ ca cố định và chạy lại sau mỗi lần sửa.

Khi rút gọn lỗi khác, thử bỏ thao tác, giảm kích thước rồi thu nhỏ giá trị, nhưng sau mỗi thay đổi phải giữ đúng định dạng và kiểm tra rằng **lỗi vẫn xảy ra**. Đừng rút gọn thành đầu vào không hợp lệ rồi coi đó là bằng chứng thuật toán sai.

## 6. Đo hai phương án trên đúng cùng đầu vào

Chỉ đo sau khi đã qua kiểm tra đúng. Đo một chương trình cho đáp án sai không giúp quyết định lời giải.

### Ghi rõ thước đo

Bài học dùng **thời gian thực của cả lần chạy**, từ lúc gọi tiến trình tới lúc kết thúc. Số này gồm khởi động tiến trình, đọc tệp, khởi tạo, tính toán và ghi kết quả. Nó không phải thời gian CPU thuần của hàm truy vấn.

Với đầu vào rất nhỏ, chi phí gọi tiến trình có thể lấn át thuật toán. Tăng kích thước trong phạm vi phương án chậm còn chạy được, hoặc báo rõ độ phân giải không đủ; không tự trừ một hằng số khởi động ước lượng.

Một bộ đo nên có ít nhất:

| Nhóm | Seed | n | q | Xác suất cập nhật | Mục đích |
|---|---:|---:|---:|---:|---|
| Nhỏ | 11 | 50 | 200 | 30% | Kiểm tra kết quả, không kết luận tốc độ |
| Nhiều hỏi | 2026 | 20000 | 20000 | 10% | Lộ chi phí duyệt đoạn |
| Nhiều gán | 2027 | 20000 | 20000 | 90% | Quan sát đánh đổi chi phí cập nhật |

Bảng này là **kế hoạch đo**, chưa có số đo thực nghiệm. Mỗi hàng sinh một lần, sau đó cả hai phương án dùng nguyên tệp đó. Không sinh lại giữa hai phương án chỉ vì chúng dùng cùng seed.

### Mẫu ghi số đo thô

Chạy trong cùng thư mục với các chương trình đã biên dịch ở trên. Ví dụ dưới đo nhóm “Nhiều hỏi”. Chạy lại với seed và tham số tương ứng cho các nhóm khác.

~~~powershell
$seed = 2026
$n = 20000
$q = 20000
$updates = 10

cmd /c "gen.exe $seed $n $q $updates > case.in"
if ($LASTEXITCODE -ne 0) { throw "Generator failed" }

# Làm nóng, đồng thời kiểm tra kết quả trước khi lấy số đo.
foreach ($method in @("naive", "fenwick")) {
    cmd /c "solve.exe $method < case.in > $method.out"
    if ($LASTEXITCODE -ne 0) { throw "Warm-up failed: $method" }
}
cmd /c "fc /b naive.out fenwick.out > nul"
if ($LASTEXITCODE -ne 0) { throw "Wrong output; do not benchmark" }

$rows = foreach ($round in 1..7) {
    $order = if ($round % 2 -eq 1) {
        @("naive", "fenwick")
    } else {
        @("fenwick", "naive")
    }
    foreach ($method in $order) {
        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        cmd /c "solve.exe $method < case.in > $method.out"
        $exit = $LASTEXITCODE
        $watch.Stop()
        if ($exit -ne 0) { throw "Run failed: $method, round $round" }
        [pscustomobject]@{
            seed = $seed
            n = $n
            q = $q
            update_percent = $updates
            method = $method
            round = $round
            elapsed_ms = $watch.Elapsed.TotalMilliseconds
        }
    }
    cmd /c "fc /b naive.out fenwick.out > nul"
    if ($LASTEXITCODE -ne 0) { throw "Output mismatch in round $round" }
}
$rows | Export-Csv "timing-$seed.csv" -NoTypeInformation -Encoding UTF8
~~~

Mẫu dùng cùng cờ biên dịch, làm nóng một lượt và đổi thứ tự chạy để giảm thiên lệch. Nó không loại bỏ toàn bộ nhiễu. Giữ máy rảnh tương đối, ghi CPU, hệ điều hành, phiên bản trình biên dịch, cờ biên dịch và ngày đo. Giữ tệp đầu vào hoặc mã băm của nó cùng số đo thô.

Từ bảy lần chạy của mỗi phương án, sắp tăng dần và lấy phần tử thứ tư làm trung vị. Báo thêm nhỏ nhất và lớn nhất để người đọc thấy độ dao động.

| Ca / mã băm đầu vào | Phương án | Kết quả khớp | Trung vị ms | Nhỏ nhất–lớn nhất ms | Nguồn |
|---|---|---|---:|---|---|
| Điền sau khi chạy | A | Điền | Chưa đo | Chưa đo | Máy cá nhân |
| Cùng tệp ở hàng trên | B | Điền | Chưa đo | Chưa đo | Máy cá nhân |

**Đây là mẫu trống, không phải kết quả đã đo.** Hồ sơ của người học chỉ đạt khi thay các ô bằng kết quả thực và đính kèm CSV thô. Nếu chưa chạy được, ghi “chưa đo” và giữ việc đó ở danh sách còn thiếu.

Không thử ngay `n=q=200000` với phương án duyệt rồi chờ vô hạn. Có thể tăng dần kích thước và đặt giới hạn chạy chung. Nếu một phương án vượt giới hạn, ghi “vượt giới hạn X giây” với X thực dùng; đó là cận dưới, không phải thời gian hoàn tất. Không tính hệ số tăng tốc từ một lượt chưa hoàn tất.

### Đọc kết quả mà không nói quá

- Với truy vấn dài và nhiều câu hỏi, độ phức tạp gợi ý Fenwick có lợi khi dữ liệu đủ lớn; số đo cho biết lợi thế trên môi trường đã thử.
- Với dữ liệu nhỏ hoặc phần lớn là gán điểm, chi phí hằng có thể thay đổi tương quan. Không chỉnh sửa hay bỏ hàng bất tiện chỉ để bảng hợp với dự đoán.
- Khi chọn cho giới hạn đề bài, dùng cả chứng minh đúng, độ phức tạp xấu nhất, bộ nhớ và số đo. Một lần nhanh trên đầu vào ngẫu nhiên không thay thế phân tích xấu nhất.
- Bộ nhớ dữ liệu tính bằng công thức phải được ghi là “ước tính theo cấu trúc”. Chỉ ghi “bộ nhớ đỉnh đo được” khi thực sự dùng công cụ đo và nêu rõ công cụ, đơn vị, phạm vi đo.

## 7. Đóng gói để người khác có thể chạy lại

Cấu trúc dưới là gợi ý cho hồ sơ người học, không phải yêu cầu tạo thêm lời giải hay thêm bài thi:

~~~text
ho-so/
  readme.txt              # Hợp đồng bài, cách chạy, môi trường, kết luận
  journal.csv             # Nhật ký trong giờ thi, giữ nguyên lịch sử
  source/
    submission-in-time.cpp
    solve.cpp
    gen.cpp
  tests/
    sample.in
    sample.expected
    regression.in
    regression.expected
    benchmark.in
  evidence/
    original-failure.in
    faulty-version.cpp
    actual-failure.out
    timing-2026.csv
    comparison.csv
~~~

Nếu hồ sơ chỉ dành cho bài minh họa không có lần nộp trong giờ, bỏ `submission-in-time.cpp` và ghi rõ “bài tự kiểm tra, chưa có kết quả hệ thống chấm”, không tạo bản nộp giả.

Trong `readme.txt`, ghi theo trình tự:

1. **Bài và phạm vi:** mã bài hoặc tên bài tự thiết kế, chỉ số 1-based, phép gán, đoạn đóng, giới hạn.
2. **Nguồn kết quả:** bản nào được hệ thống chấm xác nhận; bản nào chỉ đối chiếu cục bộ; lời giải nào có trợ giúp.
3. **Cách tái hiện:** phiên bản công cụ, lệnh biên dịch, lệnh chạy ca cố định, lệnh sinh, seed và lệnh đo.
4. **Lỗi đã học:** nhận định sai, phản ví dụ gốc, phản ví dụ rút gọn, kết quả trước và sau sửa.
5. **Quyết định:** chọn phương án nào cho ràng buộc nào, dựa trên những dòng số liệu nào, giới hạn còn chưa thử.

Mỗi tệp phải có vai trò rõ ràng. Đừng chỉ nộp ảnh màn hình “Accepted” rồi bỏ mất mã tương ứng, hoặc chỉ lưu binary không có mã nguồn và cờ biên dịch.

## 8. Phỏng vấn lại và kiểm tra sau bảy ngày

Dùng hồ sơ để giải thích, không đọc thuộc tên cấu trúc dữ liệu:

- Nếu chỉ có câu hỏi, không có cập nhật, tổng tiền tố giải được truy vấn trong `O(1)` với `O(n)` tiền xử lý. Nếu thêm gán trực tuyến, phải thay đổi phương án hoặc chấp nhận tính lại.
- Nếu ngân sách vùng dữ liệu của bản Fenwick hai mảng giảm còn một nửa, có thể chỉ giữ cây. Trước khi gán, lấy giá trị cũ bằng `prefix(p)-prefix(p-1)` rồi cộng độ chênh. Khởi tạo bằng cách đọc từng giá trị và thêm trực tiếp vào cây, không giữ mảng gốc. Độ phức tạp mỗi thao tác vẫn `O(log n)` nhưng có thêm truy vấn tiền tố. Đây là phương án điều chỉnh để thảo luận, **chưa được đo trong bảng hai phương án trên**.
- Khi bị đổi điều kiện, trình bày lại bất biến và chi phí. Không mang số đo của phiên bản cũ sang phiên bản mới.

Sau bảy ngày, làm lại từ tệp trống, không chép mã trong hồ sơ. Ghi thời gian đến lời giải đúng và số bài tự giải trên số bài đã thử. Đánh dấu rõ đây là làm lại bài đã biết, không trộn vào kết quả giải đề mới.

## 9. Điều kiện hoàn tất

Trước khi gọi hồ sơ là hoàn thiện, tự kiểm tra:

- [ ] Điểm trong 90 phút đã chốt, không trộn kết quả sau hạn hoặc chưa chấm.
- [ ] Mã nguồn khớp phiên bản được báo cáo và biên dịch lại được.
- [ ] Có ca cố định với đáp án, bộ sinh, seed và đầu vào lỗi được giữ lại.
- [ ] Có ít nhất một phản ví dụ rút gọn bác bỏ một nhận định sai cụ thể.
- [ ] Hai phương án giải cùng hợp đồng và đã đối chiếu trên cùng đầu vào.
- [ ] Bảng so sánh đã có số đo thực, đơn vị, môi trường và dữ liệu thô, không chỉ có dự đoán.
- [ ] Kết luận nêu đúng phạm vi thử nghiệm và tách tự kiểm tra khỏi kết quả hệ thống chấm.
- [ ] Người khác có thể làm theo hướng dẫn để tái hiện mà không phải hỏi “bạn đã chạy tệp nào?”.

Giá trị của hồ sơ không nằm ở số tệp. Nó nằm ở chuỗi bằng chứng: ràng buộc dẫn tới phương án, phản ví dụ sửa một hiểu lầm, và phép đo kiểm tra một lựa chọn.
