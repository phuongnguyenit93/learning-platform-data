# Quản lý seed để tái hiện lỗi và so sánh thuật toán

Trong lập trình thi đấu, ngẫu nhiên có thể xuất hiện ở bộ sinh dữ liệu, thứ tự duyệt, cách chọn ứng viên và điểm khởi đầu của heuristic. Một chương trình chạy sai đúng một lần vẫn cần được sửa; một heuristic thắng ở đúng một seed chưa đủ để kết luận nó tốt hơn.

Bài học này tập trung vào việc biến những lần chạy ngẫu nhiên thành thí nghiệm có thể lặp lại trong giới hạn thời gian và bộ nhớ: tách các nguồn ngẫu nhiên, lưu đủ bằng chứng của một lần chạy, rồi so sánh hai cách làm trên cùng dữ liệu.

## 1. Sau bài học, bạn cần làm được gì?

- Tái tạo một ca lỗi từ đầu vào đã lưu và seed của lời giải.
- Phân biệt seed sinh dữ liệu với seed điều khiển thuật toán.
- Thiết kế tập seed cố định để so sánh hai phiên bản mà không lựa chọn kết quả có lợi.
- Đánh giá đúng sai, chất lượng nghiệm và thời gian chạy như ba tiêu chí khác nhau.
- Biết vì sao “cùng seed” đôi khi vẫn cho kết quả khác.

## 2. Seed thực sự quyết định điều gì?

Bộ sinh số giả ngẫu nhiên, gọi tắt là PRNG, có trạng thái nội bộ. Với cùng cách khởi tạo, cùng thuật toán sinh và cùng chuỗi lời gọi, nó tạo cùng chuỗi kết quả.

Có thể hình dung:

```text
seed → trạng thái ban đầu → lần rút 1 → lần rút 2 → lần rút 3 → ...
```

Seed không lưu toàn bộ lần chạy. Nó chỉ giúp dựng lại trạng thái ban đầu của một luồng số giả ngẫu nhiên.

Ví dụ, hai đoạn sau dùng cùng seed nhưng không nhất thiết chọn cùng đỉnh ở bước quyết định:

```cpp
std::mt19937_64 a(12345), b(12345);
auto x = a();
auto ignored = b();  // B tiêu thụ thêm một số.
auto y = b();        // y là phần tử tiếp theo, không phải x.
```

Nếu thêm một lệnh rút số để ghi log, kiểm tra hoặc chọn cách phá hòa, toàn bộ phần sau có thể lệch. Vì vậy, câu phát biểu chính xác là:

> Cùng seed, cùng bộ sinh, cùng chuỗi thao tác và cùng các điều kiện quyết định việc tiêu thụ số ngẫu nhiên mới cho cùng diễn tiến.

### 2.1. Cố định seed không sửa lỗi thuật toán

- Lời giải chính xác vẫn phải đúng trên mọi đầu vào hợp lệ. Đổi seed cho đến khi một ca sai biến mất không phải là sửa lỗi.
- Với thuật toán có xác suất sai, seed giúp tái hiện lần thất bại; muốn giảm xác suất sai phải dựa trên phân tích và thiết kế phù hợp.
- Với heuristic, nghiệm kém tối ưu không tự động là lỗi cài đặt. Cần kiểm tra tính hợp lệ của nghiệm, giá trị mục tiêu tính lại và mức chất lượng đề bài yêu cầu.

Đặc biệt, nếu hệ thống chấm yêu cầu đáp án tối ưu, một heuristic chưa có bảo đảm không trở thành lời giải đúng chỉ vì vượt qua nhiều seed.

### 2.2. Dùng seed theo giai đoạn

| Giai đoạn | Cách dùng seed | Mục đích |
|---|---|---|
| Gỡ một lỗi cụ thể | Cố định seed và đầu vào | Làm lỗi xuất hiện lại |
| Stress test | Nhiều seed, có quy tắc và có log | Tìm ca mới |
| Đánh giá phiên bản | Một bộ seed đã chốt trước | So sánh nhất quán |
| Khám phá thêm | Seed mới, lưu giá trị thực tế | Kiểm tra khả năng tổng quát |

Seed lấy từ đồng hồ có thể giúp khám phá nhưng chỉ hữu ích nếu giá trị thực tế được ghi lại. Không nên chỉ lưu “dùng seed theo thời gian”.

## 3. Tách seed theo vai trò

Một thiết kế dễ gây nhầm lẫn là cho bộ sinh dữ liệu và lời giải dùng chung một PRNG toàn cục:

```text
rng → sinh đồ thị → khởi tạo nghiệm → chạy A → chạy B
```

Khi A thay đổi số lần rút, B nhận một đoạn chuỗi khác. Khi bộ sinh dữ liệu thêm một thuộc tính, cả A lẫn B đổi cách khởi tạo. Lúc này khác biệt kết quả không còn chỉ đến từ thuật toán.

Thiết kế tốt hơn:

```text
root_seed
├── DATA(case_id)           → đầu vào của ca
├── INIT(case_id, trial_id) → nghiệm khởi đầu chung
└── PROP(case_id, trial_id) → lựa chọn ứng viên ngẫu nhiên
```

Ý nghĩa của các định danh:

- `root_seed`: nhận diện đợt thí nghiệm.
- `case_id`: nhận diện đầu vào.
- `trial_id`: nhận diện lần chạy thuật toán trên đầu vào đó.
- Nhãn luồng như `DATA`, `INIT`, `PROP`: tách các mục đích sử dụng.

Seed dữ liệu không phụ thuộc vào `trial_id`, nên tăng số lần chạy không làm thay đổi ca kiểm thử. Seed khởi tạo không phụ thuộc vào tên A/B khi ta muốn hai phiên bản xuất phát từ cùng nghiệm.

Nếu hai thuật toán cần những luồng quyết định riêng, có thể thêm nhãn thuật toán ở tầng seed đề xuất. Nếu muốn dùng chung một chuỗi quyết định để so sánh theo cặp, phải quy định rõ ý nghĩa của mỗi lần rút. “Cùng seed” không tạo ra sự ghép cặp có ý nghĩa khi một thuật toán rút ba lần mỗi bước còn thuật toán kia rút một lần.

### 3.1. Quy tắc suy seed cần ổn định

Không dùng số thứ tự worker hoặc thứ tự hoàn thành tác vụ làm seed của ca. Nếu chạy song song, hãy gắn seed với `case_id` và `trial_id` ổn định; đổi số worker không được đổi bộ thí nghiệm.

Cũng không nên mặc định dùng `std::hash<std::string>` làm định dạng seed lưu trữ giữa các môi trường. Một bộ trộn số nguyên và các nhãn số cố định dễ kiểm soát hơn.

Bộ trộn trong ví dụ phía dưới giúp các seed gần nhau không đơn giản trở thành các đầu vào gần nhau của engine. Nó không phải hàm mật mã và không bảo đảm không bao giờ có hai bộ định danh suy ra cùng seed. Không gian seed 64 bit là hữu hạn.

## 4. Một seed chưa phải hồ sơ tái hiện lỗi

Khi phát hiện lỗi, ưu tiên lưu **đầu vào cụ thể**. Seed của bộ sinh chỉ là cách tiện lợi để tạo lại dữ liệu, không phải bản thay thế bền vững cho dữ liệu đó. Chỉnh sửa generator có thể khiến seed cũ sinh ra ca khác.

Một hồ sơ tối thiểu nên có:

```text
Mã nguồn/commit của generator và solver
Lệnh biên dịch, compiler và phiên bản, thư viện chuẩn
Lệnh chạy và tham số
root_seed, case_id, trial_id
Các seed dẫn xuất và vai trò của chúng
Ngân sách bước/lần đánh giá hoặc giới hạn thời gian
Đầu vào thực tế
Đầu ra solver, đầu ra oracle hoặc chẩn đoán của validator
```

Khi đo hiệu năng, bổ sung môi trường máy, số luồng, cách đo, các chương trình tải nặng đang chạy và thứ tự chạy A/B. Khi cần xác minh tệp, có thể lưu thêm mã băm của đầu vào, nhưng vẫn giữ chính tệp đầu vào.

### 4.1. Ghi log trước thao tác có thể thất bại

Ghi seed và định danh ca trước khi gọi solver. Nếu có thể crash, flush log trước lời gọi đó. Nếu chỉ ghi khi phát hiện đáp án sai, chương trình có thể chết trước khi lưu được thông tin.

Trong chương trình nộp bài:

- Đáp án đi ra `stdout` đúng định dạng đề bài.
- Chẩn đoán đi ra `stderr` khi hệ thống cho phép.
- Tắt log dày đặc khi đo tốc độ hoặc nộp bài, vì log có thể làm sai phép đo và gây quá thời gian.

## 5. Ví dụ tự chứa: so sánh hai heuristic Max-Cut

### 5.1. Bài toán và tiêu chí

Cho đồ thị vô hướng có trọng số không âm. Gán mỗi đỉnh vào nhóm 0 hoặc nhóm 1. Giá trị một phép chia là tổng trọng số các cạnh có hai đầu ở hai nhóm khác nhau. Ta muốn tối đa hóa giá trị đó.

Hai heuristic cùng xuất phát từ một phép chia ngẫu nhiên:

- **A:** mỗi bước chọn một đỉnh ngẫu nhiên; lật nhóm nếu làm tăng giá trị.
- **B:** lần lượt thử các đỉnh theo thứ tự vòng tròn; cũng chỉ lật khi giá trị tăng.

Mỗi lần thử một đỉnh được tính là một lần đánh giá ứng viên. Cả hai có cùng số lần đánh giá. A vẫn phải trả thêm chi phí rút số; vì vậy, cùng ngân sách đánh giá chưa có nghĩa cùng thời gian chạy.

Với đỉnh `v`, độ thay đổi khi lật là:

```text
delta(v) =
    tổng trọng số từ v đến các đỉnh đang cùng nhóm
  - tổng trọng số từ v đến các đỉnh đang khác nhóm
```

Cạnh đang cùng nhóm sẽ đi vào lát cắt; cạnh đang khác nhóm sẽ ra khỏi lát cắt. Chỉ nhận bước khi `delta > 0`. Quy tắc không nhận bước hòa được cố định, không rút thêm số để phá hòa.

Đồ thị nhỏ có tối đa 16 đỉnh để có thể vét cạn tìm tối ưu. Cố định đỉnh 0 ở nhóm 0 chỉ bỏ đi phép chia đối xứng, không làm mất giá trị tối ưu.

### 5.2. Mã C++17

Chương trình dưới đây có ba đặc điểm quan trọng:

1. Luồng sinh dữ liệu, khởi tạo và đề xuất độc lập về việc tiêu thụ số.
2. Cả A và B nhận cùng seed khởi tạo.
3. Có thể lưu đồ thị ra tệp rồi đọc lại, không cần phụ thuộc vào generator cũ.

Hàm `below` tự ánh xạ đầu ra 64 bit thành số trong `[0, bound)` bằng rejection sampling. Cách này tránh modulo bias và cố định cách tiêu thụ số thay vì phụ thuộc vào cách triển khai `uniform_int_distribution` của từng thư viện.

```cpp
#include <cstdint>
#include <fstream>
#include <iostream>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

using U64 = std::uint64_t;
using I64 = long long;
using Graph = std::vector<std::vector<I64>>;

U64 mix64(U64 x) {
    x += 0x9e3779b97f4a7c15ULL;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    return x ^ (x >> 31);
}

U64 derive(U64 root, U64 tag, U64 caseId, U64 trialId) {
    U64 x = mix64(root ^ tag);
    x = mix64(x ^ caseId);
    return mix64(x ^ trialId);
}

U64 below(std::mt19937_64& rng, U64 bound) {
    if (bound == 0) throw std::invalid_argument("zero bound");
    // Phep tru unsigned thuc hien modulo 2^64.
    const U64 threshold = (U64(0) - bound) % bound;
    for (;;) {
        U64 x = rng();
        if (x >= threshold) return x % bound;
    }
}

U64 parseU64(const char* arg) {
    std::string s(arg);
    if (s.empty() || s.find_first_not_of("0123456789")
                         != std::string::npos)
        throw std::invalid_argument("expected unsigned decimal");
    std::size_t used = 0;
    U64 value = std::stoull(s, &used);
    if (used != s.size()) throw std::invalid_argument("bad integer");
    return value;
}

Graph generate(U64 seed) {
    std::mt19937_64 rng(seed);
    const int n = 12;
    Graph w(n, std::vector<I64>(n, 0));
    for (int u = 0; u < n; ++u) {
        for (int v = u + 1; v < n; ++v) {
            if (below(rng, 100) < 35) {
                I64 weight = 1 + static_cast<I64>(below(rng, 10));
                w[u][v] = w[v][u] = weight;
            }
        }
    }
    return w;
}

Graph readGraph(std::istream& in) {
    int n, m;
    if (!(in >> n >> m) || n < 1 || n > 16 ||
        m < 0 || m > n * (n - 1) / 2)
        throw std::runtime_error("invalid n or m");
    Graph w(n, std::vector<I64>(n, 0));
    for (int e = 0; e < m; ++e) {
        int u, v;
        I64 weight;
        if (!(in >> u >> v >> weight) || u < 0 || u >= n ||
            v < 0 || v >= n || u == v ||
            weight < 1 || weight > 1000000 || w[u][v] != 0)
            throw std::runtime_error("invalid edge");
        w[u][v] = w[v][u] = weight;
    }
    std::string extra;
    if (in >> extra) throw std::runtime_error("trailing data");
    return w;
}

void writeGraph(const Graph& w, std::ostream& out) {
    int n = static_cast<int>(w.size()), m = 0;
    for (int u = 0; u < n; ++u)
        for (int v = u + 1; v < n; ++v)
            if (w[u][v] != 0) ++m;
    out << n << ' ' << m << '\n';
    for (int u = 0; u < n; ++u)
        for (int v = u + 1; v < n; ++v)
            if (w[u][v] != 0)
                out << u << ' ' << v << ' ' << w[u][v] << '\n';
}

I64 cutValue(const Graph& w, const std::vector<int>& side) {
    I64 value = 0;
    int n = static_cast<int>(w.size());
    for (int u = 0; u < n; ++u)
        for (int v = u + 1; v < n; ++v)
            if (side[u] != side[v]) value += w[u][v];
    return value;
}

I64 exactMaxCut(const Graph& w) {
    int n = static_cast<int>(w.size());
    I64 best = 0;
    std::vector<int> side(n, 0);
    for (U64 mask = 0; mask < (U64(1) << (n - 1)); ++mask) {
        for (int v = 1; v < n; ++v)
            side[v] = static_cast<int>((mask >> (v - 1)) & 1);
        I64 value = cutValue(w, side);
        if (value > best) best = value;
    }
    return best;
}

I64 heuristic(const Graph& w, U64 initSeed, U64 proposalSeed,
              int budget, bool randomVertex) {
    int n = static_cast<int>(w.size());
    std::mt19937_64 initRng(initSeed), proposalRng(proposalSeed);
    std::vector<int> side(n);
    for (int& bit : side) bit = static_cast<int>(below(initRng, 2));
    I64 current = cutValue(w, side);

    for (int step = 0; step < budget; ++step) {
        int v = randomVertex
            ? static_cast<int>(below(proposalRng, static_cast<U64>(n)))
            : step % n;
        I64 delta = 0;
        for (int u = 0; u < n; ++u)
            delta += (side[u] == side[v] ? w[u][v] : -w[u][v]);
        if (delta > 0) {
            side[v] ^= 1;
            current += delta;
        }
    }

    // Kiem tra gia tri cap nhat tang dan bang cach tinh lai doc lap.
    if (current != cutValue(w, side))
        throw std::runtime_error("incremental score mismatch");
    return current;
}

int main(int argc, char** argv) {
    try {
        if (argc != 5 && argc != 6) {
            std::cerr << "Usage: seed_demo root case trial budget [input]\n";
            return 2;
        }
        U64 root = parseU64(argv[1]);
        U64 caseId = parseU64(argv[2]);
        U64 trialId = parseU64(argv[3]);
        U64 rawBudget = parseU64(argv[4]);
        if (rawBudget > 10000000)
            throw std::invalid_argument("budget too large for demo");
        int budget = static_cast<int>(rawBudget);

        const U64 DATA = 0x44415441ULL;
        const U64 INIT = 0x494e4954ULL;
        const U64 PROP = 0x50524f50ULL;
        U64 dataSeed = derive(root, DATA, caseId, 0);
        U64 initSeed = derive(root, INIT, caseId, trialId);
        U64 proposalSeed = derive(root, PROP, caseId, trialId);

        std::cerr << "root=" << root << " case=" << caseId
                  << " trial=" << trialId << " budget=" << budget
                  << " mode=" << (argc == 6 ? "file" : "generated")
                  << "\ndata_seed=" << dataSeed
                  << " init_seed=" << initSeed
                  << " proposal_seed_A=" << proposalSeed
                  << " proposal_B=cyclic\n" << std::flush;

        Graph w;
        if (argc == 6) {
            std::ifstream input(argv[5]);
            if (!input) throw std::runtime_error("cannot open input");
            w = readGraph(input);  // dataSeed khong duoc su dung o nhanh nay.
        } else {
            w = generate(dataSeed);
        }
        // Luu dau vao truoc khi chay solver/oracle.
        writeGraph(w, std::cout);
        std::cout.flush();

        I64 a = heuristic(w, initSeed, proposalSeed, budget, true);
        I64 b = heuristic(w, initSeed, proposalSeed, budget, false);
        I64 optimum = exactMaxCut(w);
        if (a > optimum || b > optimum)
            throw std::runtime_error("score exceeds oracle");
        std::cerr << "A=" << a << " B=" << b
                  << " optimum=" << optimum << '\n';
        return 0;
    } catch (const std::exception& e) {
        std::cerr << "ERROR: " << e.what() << '\n';
        return 1;
    }
}
```

Trong `below`, đoạn bị loại có độ dài bằng `2^64 mod bound`. Số phần tử còn lại chia hết cho `bound`, nên mỗi số dư có cùng số tiền ảnh nếu đầu ra engine được xem là phân bố đều. Số lần rút là kỳ vọng hằng số; đây không phải một cam kết về số lần rút tối đa.

Quy trình sinh đồ thị có thể rút thêm số khi quyết định tạo một cạnh. Điều đó không ảnh hưởng luồng khởi tạo của solver vì chúng dùng engine khác nhau.

### 5.3. Chạy và phát lại

Biên dịch bản thí nghiệm, ví dụ:

```sh
g++ -std=c++17 -O2 -Wall -Wextra seed_demo.cpp -o seed_demo
```

Tạo một ca, lưu dữ liệu và log riêng:

```sh
./seed_demo 20250308 17 2 5000 > case-17.txt 2> case-17.log
```

Phát lại từ tệp đã lưu:

```sh
./seed_demo 20250308 17 2 5000 case-17.txt > replay-17.txt 2> replay-17.log
```

Trên Windows, tên chương trình có thể là `seed_demo.exe`; giữ nguyên các giá trị tham số. Không cần kết quả số cụ thể để sử dụng ví dụ: kết quả được chương trình tính từ dữ liệu.

Hai lần chạy phải có cùng đồ thị, cùng seed khởi tạo và seed đề xuất, cùng ngân sách. Dòng `mode` khác nhau là có chủ ý. Trong chế độ đọc tệp, seed dữ liệu được in để giữ định danh thí nghiệm nhưng không tham gia tạo đồ thị.

Muốn khảo sát độ nhạy với ngẫu nhiên trên **cùng đầu vào**, thay `trial_id` và giữ `case_id`, hoặc luôn đọc cùng tệp. Muốn thay dữ liệu, đổi `case_id`. Đừng đổi cả hai rồi kết luận nguồn biến động nằm ở solver.

### 5.4. Giới hạn tài nguyên của ví dụ

Gọi `n` là số đỉnh và `B` là ngân sách đánh giá ứng viên:

- Mỗi heuristic dùng thời gian `O(n² + Bn)`.
- Ma trận đồ thị dùng bộ nhớ `O(n²)`; trạng thái phép chia dùng `O(n)`.
- Oracle dùng thời gian `O(2^(n-1) · n²)`, chỉ phù hợp với ca nhỏ.
- Sinh đồ thị dùng `O(n²)` lần quyết định, với số lần rút kỳ vọng hằng số cho mỗi lần gọi `below`.

Không tính thời gian oracle hay ghi tệp vào thời gian solver. Nếu đề có `n` lớn, có thể đổi sang danh sách kề và tính delta theo bậc đỉnh; khi ấy một “lần đánh giá ứng viên” không còn có chi phí bằng nhau giữa mọi đỉnh. Cần định nghĩa lại ngân sách nếu dùng số thao tác như thước đo công bằng.

B là quy tắc duyệt xác định nhưng vẫn phụ thuộc phép chia khởi tạo ngẫu nhiên. Gọi B là “hoàn toàn không ngẫu nhiên” trong thí nghiệm này sẽ không chính xác.

## 6. Quy trình gỡ lỗi từ một lần thất bại

### Bước 1: Phân loại điều bất thường

- **Nghiệm không hợp lệ:** vi phạm ràng buộc của đề.
- **Giá trị báo cáo sai:** khác giá trị tính lại từ nghiệm.
- **Đáp án sai so với oracle:** lỗi với bài yêu cầu chính xác.
- **Heuristic có điểm thấp:** dữ kiện về chất lượng, chưa đủ để gọi là bug.
- **Crash hoặc quá thời gian:** cần giữ cả môi trường và ngân sách chạy.

Ví dụ Max-Cut trên cho phép điểm thấp hơn tối ưu, nhưng không cho phép điểm cập nhật khác điểm tính lại hoặc vượt tối ưu.

### Bước 2: Đóng băng ca lỗi

Giữ nguyên đầu vào, mã nguồn, seed solver và lệnh chạy. Chạy lại ca đó trước khi tiếp tục sinh hàng nghìn ca mới. Nếu không tái hiện được, kiểm tra luồng ngẫu nhiên dùng chung, ngân sách theo đồng hồ, đa luồng và hành vi không xác định.

### Bước 3: Tìm lần rẽ nhánh đầu tiên khác nhau

Có thể ghi tạm các trường:

```text
step, vertex, delta, accepted, current_score
```

So sánh hai log để tìm bước đầu tiên khác. Tránh thêm lời gọi PRNG chỉ để “xem một số ngẫu nhiên”; việc quan sát như vậy sẽ thay đổi diễn tiến cần gỡ lỗi.

### Bước 4: Thu nhỏ đầu vào nhưng giữ điều kiện thất bại

Thử bỏ cạnh, bỏ phần dữ liệu hoặc giảm trọng số, mỗi lần đều kiểm tra lại điều kiện lỗi với seed solver đã chốt.

Lưu ý: cùng seed trên đầu vào nhỏ hơn có thể chọn đỉnh khác, vì cận của phép rút và số lần rút đã thay đổi. Vì vậy, giữ seed không bảo đảm lỗi sống sót qua việc thu nhỏ. Nếu cần, lưu thêm chuỗi lựa chọn cụ thể và xác minh các lựa chọn vẫn hợp lệ.

### Bước 5: Giữ ca lỗi làm hồi quy

Sau khi sửa, chạy lại ca đã lưu và bộ seed đánh giá cũ, rồi bổ sung seed mới. Không chỉ chạy lại generator hiện tại với seed cũ, vì generator có thể đã thay đổi.

## 7. So sánh thuật toán bằng thí nghiệm ghép cặp

### 7.1. Chốt cấu hình trước khi nhìn kết quả

Một thiết kế đơn giản:

```text
C ca kiểm thử cố định
R lần khởi tạo trên mỗi ca
A và B chạy trên cùng từng cặp (case_id, trial_id)
Cùng ngân sách và quy tắc tính điểm
```

Chẳng hạn, `C = 30` và `R = 10` tạo 300 cặp kết quả. Đây là kích thước minh họa, không phải bảo đảm đủ bằng chứng cho mọi bài toán.

Hãy dùng nhiều nhóm cấu trúc dữ liệu: nhỏ/lớn, thưa/dày, gần đều/nhiều trọng số chênh lệch và ca biên. Nhiều seed của cùng một generator không thay thế được các dạng dữ liệu mà generator chưa bao phủ.

### 7.2. Tách ba câu hỏi

| Câu hỏi | Phép kiểm tra thích hợp |
|---|---|
| Solver có tạo nghiệm hợp lệ không? | Validator độc lập |
| Giá trị mục tiêu có được tính đúng không? | Tính lại từ nghiệm, đối chiếu ca nhỏ |
| A có tốt hơn B trong điều kiện sử dụng không? | Chất lượng, độ biến động và thời gian trên bộ đánh giá |

Với bài tối đa hóa và tối ưu dương, có thể dùng:

```text
gap = (optimum - score) / optimum
```

Gap nhỏ hơn là tốt hơn. Với đồ thị không có cạnh, tối ưu bằng 0 và mọi phép chia đều có điểm 0; quy ước gap bằng 0 thay vì chia cho 0.

Nếu chưa biết tối ưu, báo điểm tuyệt đối hoặc so với cận/giá trị tham chiếu đã nêu rõ. Không gọi khoảng cách đến “nghiệm tốt nhất đang biết” là khoảng cách đến tối ưu khi chưa có chứng minh.

### 7.3. Tổng hợp theo ca trước, rồi theo bộ dữ liệu

Trên mỗi ca, thống kê các lần chạy để thấy mức điển hình và độ biến động. Sau đó tổng hợp giữa các ca với trọng số đã quy định. Nếu mỗi ca có số lần chạy khác nhau, đổ tất cả dòng vào một trung bình sẽ vô tình ưu tiên ca được chạy nhiều hơn.

Ví dụ sau là số liệu minh họa, không phải kết quả chạy mã ở trên:

| Ca | Tối ưu | A | B | Gap A | Gap B |
|---|---:|---:|---:|---:|---:|---:|
| C0 | 100 | 96 | 98 | 4% | 2% |
| C1 | 200 | 190 | 188 | 5% | 6% |
| C2 | 50 | 50 | 49 | 0% | 2% |

Với trọng số các ca bằng nhau, gap trung bình của A là 3%, của B khoảng 3,33%. B vẫn thắng trên C0. Không thể chỉ nhìn ca đẹp nhất của mỗi thuật toán.

Một báo cáo hữu ích có thể gồm:

- Trung bình hoặc trung vị chất lượng theo ca.
- Tỷ lệ đạt tối ưu trên các ca biết tối ưu.
- Số cặp thắng/hòa/thua.
- Phân vị thấp của điểm hoặc phân vị cao của gap để thấy lần chạy kém.
- Thời gian solver và bộ nhớ trong cùng môi trường.

Khi báo chênh lệch giữa A và B, tính chênh lệch trên cùng từng cặp trước. Các lần chạy chung một ca có liên quan với nhau; không nên coi toàn bộ 300 dòng ở ví dụ là 300 đầu vào hoàn toàn độc lập để phóng đại độ chắc chắn.

### 7.4. Best-of-R chỉ công bằng khi tính đủ chi phí

Nếu bản nộp thực tế chạy một lần, chất lượng “tốt nhất trong 100 seed” không phản ánh cách sử dụng đó.

Nếu thật sự chạy nhiều lần khởi động lại rồi chọn nghiệm tốt nhất, đó là một thuật toán mới với tổng thời gian của tất cả các lần chạy. Hãy so nó với đối thủ có ngân sách tương đương, không so 100 lần A với một lần B.

Tương tự, không dò hàng nghìn seed cho A rồi chỉ báo seed thắng. Dùng một bộ seed để phát triển và một bộ riêng chưa dùng để đánh giá cuối. Đánh giá cuối vẫn phải đủ dạng dữ liệu, không chỉ đổi con số seed.

## 8. Ngân sách bước và ngân sách thời gian trả lời hai câu hỏi khác nhau

### Ngân sách số bước

Ví dụ trên dừng sau đúng `B` lần thử. Điều này thuận lợi cho phát lại vì máy nhanh hay chậm không đổi số lần gọi PRNG.

Tuy nhiên, “một bước” phải được định nghĩa cụ thể. Một thuật toán quét cả đồ thị trong một bước không công bằng với thuật toán chỉ xét một cạnh trong một bước.

### Ngân sách đồng hồ

Heuristic thi đấu thường phải dừng trước giới hạn thời gian. Nếu chạy đến 900 ms, số vòng lặp thay đổi theo máy, tải hệ thống và cờ biên dịch. Cùng seed lúc đó không nhất thiết cho cùng đáp án.

Cách làm thực tế:

1. Dùng bản ngân sách bước cố định để gỡ lỗi.
2. Dùng bản giới hạn thời gian để đánh giá điều kiện nộp bài.
3. Ghi lại số vòng hoặc số lần đánh giá thực hiện được.
4. Muốn phát lại đường chạy, chạy đến số bước đã ghi, nếu các yếu tố khác cũng xác định.
5. Dành khoảng an toàn cho nhập/xuất và phần kết thúc, không dùng trọn giới hạn cho vòng tìm kiếm.

Đo thời gian solver riêng bằng đồng hồ đơn điệu như `std::chrono::steady_clock`. Đổi thứ tự A/B qua các lần đo hoặc ghép lịch đo đã định trước để giảm ảnh hưởng thứ tự. Không chạy nhiều tác vụ tranh CPU khi muốn so sánh sát nhau.

## 9. Vì sao phát lại vẫn khác dù seed giống?

### 9.1. Cách ánh xạ và trộn dữ liệu khác

Chuỗi đầu ra của engine chuẩn như `std::mt19937_64` được xác định bởi chuẩn, nhưng `std::uniform_int_distribution` và `std::shuffle` không hứa tạo cùng kết quả cụ thể trên mọi thư viện chuẩn.

Nếu chỉ cần phát lại trên cùng môi trường, lưu phiên bản thư viện có thể đủ. Nếu cần tương thích giữa các môi trường, hãy đặc tả cả phép ánh xạ và phép shuffle; ví dụ dùng `below` ở trên cho từng bước Fisher–Yates.

### 9.2. Duyệt cấu trúc không có thứ tự ổn định

Nếu chọn “phần tử thứ k” trong một `unordered_map`, sự khác biệt thứ tự duyệt có thể làm đổi lựa chọn dù k giống nhau. Khi thứ tự mang ý nghĩa thuật toán, dùng vector đã sắp xếp hoặc một quy tắc duyệt xác định.

### 9.3. Số thực và phá hòa

Các khác biệt tính toán số thực có thể làm một nhánh so sánh đổi kết quả, từ đó làm đổi số lần rút tiếp theo. Chốt kiểu số, cách so sánh và quy tắc phá hòa. Với dữ liệu nguyên như ví dụ, dùng số nguyên đủ rộng giúp tránh một nguồn sai khác này, nhưng vẫn phải kiểm soát tràn số.

### 9.4. Hành vi không xác định và đa luồng

Truy cập ngoài mảng, biến chưa khởi tạo, tràn số nguyên có dấu và data race không được seed sửa chữa. Khi nghi ngờ lỗi bộ nhớ, kiểm tra bằng công cụ phát hiện lỗi phù hợp trong môi trường phát triển.

Không để nhiều luồng dùng chung PRNG không được đồng bộ. Ngay cả khi đã khóa, thứ tự luồng lấy khóa vẫn có thể thay đổi chuỗi số mà từng tác vụ nhận. Gắn seed với định danh tác vụ ổn định và tránh cập nhật nghiệm chung theo thứ tự hoàn thành nếu cần phát lại chính xác.

Tóm lại, seed chỉ kiểm soát phần ngẫu nhiên đã được thiết kế để kiểm soát.

## 10. Bài tập tự kiểm tra

### Bài 1: Nhìn đúng nguồn biến động

Bạn đổi `trial_id` nhưng giữ `root_seed`, `case_id` và ngân sách trong ví dụ. Những phần nào phải giữ nguyên? Những phần nào có thể thay đổi?

### Bài 2: Lỗi do luồng dùng chung

Một harness dùng chung `rng` để sinh đầu vào rồi chạy A rồi chạy B. Bạn thêm một lệnh `rng()` trong A và thấy B giảm điểm. Có thể kết luận A mới khiến B yếu hơn không? Hãy đề xuất cách sửa thí nghiệm.

### Bài 3: Thiết kế đánh giá

Bạn có 20 đồ thị, mỗi đồ thị chạy 8 lần. A đạt điểm cao nhất trong 160 lần nhưng điểm điển hình thấp hơn B. Cần báo thêm những gì trước khi chọn thuật toán để nộp một lần?

### Bài 4: Ca biên và hồi quy

Dùng định dạng `n m` rồi `m` cạnh `u v w` với đỉnh đánh số từ 0, hãy tạo các ca:

- Một đỉnh, không cạnh.
- Hai đỉnh, một cạnh trọng số 7.
- Tam giác, mọi cạnh trọng số 1.

Chạy với ngân sách 0 và một ngân sách dương. Điều nào phải luôn đúng, điều nào chỉ là mong muốn chất lượng?

### Gợi ý đối chiếu

1. Đồ thị và seed dữ liệu giữ nguyên. Seed khởi tạo và seed đề xuất thay đổi theo quy tắc; điểm A/B có thể đổi. B cũng có thể đổi vì khởi tạo của nó đổi.
2. Không. Trạng thái đầu vào ngẫu nhiên của B bị thay đổi bởi lượng tiêu thụ trong A. Tách các engine và khởi tạo A/B theo định danh đã chốt.
3. Báo chất lượng theo từng ca, biến động qua các lần khởi tạo, thắng/hòa/thua, tỷ lệ thất bại và thời gian. Nếu định chọn tốt nhất nhiều lần, tính lại tổng ngân sách cho đúng cách sử dụng.
4. Các giá trị tối ưu lần lượt là 0, 7 và 2. Điểm tính lại phải đúng và không vượt tối ưu. Ngân sách 0 vẫn trả một phép chia hợp lệ nhưng không buộc đạt tối ưu. Ngân sách dương cũng không phải chứng minh tổng quát rằng heuristic luôn tối ưu.

## 11. Checklist trước khi tin một kết quả ngẫu nhiên

- [ ] Có lưu đầu vào thực tế, không chỉ seed của generator.
- [ ] Seed dữ liệu và seed solver được tách biệt.
- [ ] Luồng khởi tạo chung không bị thay đổi bởi số lần rút của A/B.
- [ ] Log đủ mã nguồn, môi trường, lệnh chạy và ngân sách.
- [ ] Validator và oracle nhỏ được dùng đúng mục đích.
- [ ] Không coi chất lượng heuristic thấp là lỗi cài đặt khi chưa kiểm tra.
- [ ] Bộ seed đánh giá được chốt trước, không chỉ giữ seed thắng.
- [ ] So sánh cùng dữ liệu và ngân sách phù hợp.
- [ ] Best-of-R được tính đủ chi phí.
- [ ] Có ca hồi quy và bộ đánh giá mới chưa dùng để tinh chỉnh.

Quản lý seed tốt không làm thuật toán mạnh hơn một cách tự động. Nó làm bằng chứng đáng tin hơn: một lỗi có thể được tái hiện, một thay đổi có thể được kiểm chứng và một lựa chọn thuật toán không phụ thuộc vào may mắn của vài lần chạy.
