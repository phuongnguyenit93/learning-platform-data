# Dữ liệu chỉ đọc dùng chung và dữ liệu ghi riêng cho từng tác vụ

## 1. Vì sao tách dữ liệu đọc và dữ liệu ghi lại quan trọng?

Trong **Data Oriented Programming (DOP)**, dữ liệu có hợp đồng tường minh, phép xử lý được tách khỏi trạng thái và các thay đổi được đặt ở ranh giới dễ kiểm soát. Khi nhiều tác vụ chạy đồng thời trên nhiều luồng hoặc core CPU, những nguyên tắc đó không chỉ làm chương trình dễ hiểu hơn: chúng còn giúp ngăn **data race**, hạn chế tranh chấp khóa và tạo cơ hội xử lý theo lô, tận dụng tính cục bộ, SIMD hoặc đa luồng.

Hãy hình dung một hệ thống học tập cần tính lại tiến độ của một triệu học viên. Nếu mọi worker đều đọc cùng bảng quy tắc và dữ liệu đầu vào, nhưng đồng thời sửa cùng một mảng kết quả không có quy tắc, các worker có thể ghi đè nhau. Một thiết kế rõ hơn là:

1. **Chụp một tập dữ liệu đầu vào ổn định** và cho các worker dùng chung để đọc.
2. **Chia công việc thành những vùng độc lập** (theo hàng, ID, shard hoặc chunk).
3. **Mỗi worker chỉ ghi vào vùng đầu ra mà nó sở hữu** hoặc vào bộ đệm cục bộ.
4. **Chờ các worker hoàn tất**, rồi hợp nhất kết quả theo một hợp đồng có xác định.
5. **Công bố hoặc ghi kết quả cuối** qua một ranh giới có kiểm soát.

~~~text
                SNAPSHOT INPUT (read-only)
                        |
            +-----------+-----------+
            |           |           |
            v           v           v
         Worker A     Worker B     Worker C
            |           |           |
         output A    output B    output C
         [0..99]     [100..199]  [200..299]
            |           |           |
            +-----------+-----------+
                        |
                        v
           Join + validate + merge
                        |
                        v
             Published result version
~~~

Điểm cốt lõi không phải “mọi dữ liệu đều bất biến”. Một worker vẫn có thể tính toán và **thay đổi vùng nhớ riêng của nó** rất hiệu quả. Điều cần tránh là nhiều tác vụ cùng sửa trạng thái được chia sẻ mà không có giao thức nhất quán.

### Mục tiêu sau bài học

Bạn có thể:

- Phân biệt dữ liệu chia sẻ chỉ đọc, dữ liệu mutable thuộc một worker và trạng thái được bảo vệ bằng đồng bộ.
- Hiểu tại sao `const`, `readonly` hay `Object.freeze()` không tự động tạo an toàn đồng thời cho mọi bộ nhớ.
- Thiết kế phân vùng ghi không chồng lấn cho mảng, cột dữ liệu, ECS và batch processing.
- Dùng kết quả cục bộ và phép reduction để giảm khóa hoặc atomic contention.
- Nhận diện false sharing, data race, tham chiếu stale, aliasing và các vấn đề công bố snapshot.
- Viết một ví dụ C++17 đa luồng có hợp đồng ownership rõ, kiểm tra đúng đắn và biết cách benchmark.
- Biết lúc nào cần mutex/atomic/message passing thay vì cố gắng bỏ mọi hình thức đồng bộ.

## 2. Bốn loại dữ liệu trong một pipeline đồng thời

Trước khi viết thread hoặc task, hãy phân loại dữ liệu theo **ai đọc, ai ghi và trong khoảng thời gian nào**.

| Loại dữ liệu | Ai đọc? | Ai ghi? | Ví dụ |
|---|---|---|---|
| **Shared immutable snapshot** | Nhiều worker | Không worker nào ghi trong vòng xử lý | Hàng nguồn, mảng giá, bảng quy tắc phiên bản 12 |
| **Task-local scratch** | Worker sở hữu | Chỉ worker sở hữu | Bộ đệm tạm, bộ đếm, vùng tổng hợp của từng task |
| **Disjoint output partition** | Worker sở hữu hoặc reader sau join | Một worker cho mỗi vùng | `output[begin:end)` riêng cho từng worker |
| **Shared mutable coordination** | Nhiều worker | Nhiều worker theo giao thức | Queue, checkpoint, bộ đếm tiến độ, cancellation flag |

Thiết kế dễ suy luận nhất thường dùng ba loại đầu cho **đường xử lý nóng**, còn loại thứ tư chỉ xuất hiện ở **ranh giới phối hợp**. Điều này giảm các lần khóa/atomic trong mỗi phần tử.

### 2.1. Read-only là một hợp đồng về hành vi

Một buffer có thể được chia sẻ an toàn khi tất cả các tác vụ chỉ đọc **và không có writer khác thay đổi nó trong suốt thời gian đó**. Chẳng hạn, `std::vector<float>` chỉ được đọc từ nhiều thread có thể là nền tảng phù hợp khi:

- Vector đã được xây xong và không còn bị `resize`, `push_back` hoặc sửa nội dung.
- Các worker dùng đúng các chỉ số hợp lệ.
- Thời gian sống của vector kéo dài ít nhất đến khi mọi worker kết thúc.
- Không có con trỏ, reference hoặc alias ở chỗ khác đang ghi vào cùng vùng nhớ.

Điều kiện “mọi worker được truyền `const std::vector<float>&`” **chưa đủ** nếu còn một luồng khác giữ tham chiếu mutable và viết vào vector.

### 2.2. Task-local không nhất thiết nằm trên stack

Một bộ đệm được cấp phát trên heap nhưng **chỉ một worker sở hữu và được phép ghi** vẫn là task-local. Ngược lại, một biến nằm trong object chung có tên `localCounter` không trở thành cục bộ nếu nhiều thread có thể ghi vào đó.

Quyền sở hữu và phạm vi truy cập quan trọng hơn tên biến hoặc nơi cấp phát.

## 3. Dùng chung để đọc, chia riêng để ghi: một quy tắc đơn giản

Giả sử các phần tử `input[i]` độc lập và cần tính:

\[
\text{output}[i] = f(\text{input}[i],\text{config})
\]

Với `config` và `input` ổn định, các worker có thể xử lý những khoảng không giao nhau:

\[
P_0=[0,b_1),\quad
P_1=[b_1,b_2),\quad
\ldots,\quad
P_{K-1}=[b_{K-1},N).
\]

Điều kiện:

\[
P_a \cap P_b = \varnothing
\quad\text{khi } a\ne b,
\qquad
\bigcup_{k=0}^{K-1}P_k=[0,N).
\]

Nhờ vậy, mỗi phần tử đích được **ghi đúng một lần** bởi một worker, và không phần tử nào bị bỏ sót.

~~~text
input (shared read-only)
  [i0 i1 i2 i3 i4 i5 i6 i7 i8 i9]
     |  |  |  |  |  |  |  |  |  |
  +------------+ +------------+
  | worker 0   | | worker 1   |
  | rows 0..4  | | rows 5..9  |
  +------------+ +------------+
     |  |  |  |  |  |  |  |  |  |
output
  [o0 o1 o2 o3 o4 o5 o6 o7 o8 o9]
~~~

**Không bắt buộc phải tạo một output vector cho từng worker.** Có thể cấp phát một vector kết quả trước, sau đó giao những **đoạn phần tử riêng biệt** của vector đó cho từng worker. Điều kiện là không worker nào resize/reallocate vector trong khi các worker khác đang ghi, và các lần ghi thật sự không đụng cùng phần tử.

### 3.1. Ranh giới nửa mở tránh lỗi

Dùng khoảng `[begin, end)` giúp xác định rõ phần tử cuối có thuộc partition hay không. Với `N=10`, hai vùng `[0,5)` và `[5,10)` bao phủ đầy đủ mà không chồng lấn. Nếu worker A dùng `i <= 5` và worker B bắt đầu từ `i = 5`, cả hai ghi `output[5]` và gây race.

### 3.2. Hợp đồng đầu ra phải có tính xác định

Nếu mỗi hàng chỉ phụ thuộc hàng tương ứng và cấu hình cố định, việc worker chạy trước/sau không làm thay đổi giá trị của `output[i]`. Điều này giúp:

- Kiểm thử bằng phiên bản tuần tự làm **reference**.
- Lặp lại kết quả với 1, 2, 4 hoặc 8 worker.
- Retry riêng một partition nếu chưa công bố kết quả.
- Đổi cách bố trí AoS/SoA mà không thay đổi ý nghĩa nghiệp vụ.

Nếu phép tính dựa trên hàng láng giềng, có thể phải có vùng halo hoặc một snapshot chung; không được giả định mọi vòng lặp theo chỉ số là độc lập.

## 4. Data race, race condition và đồng bộ: phân biệt cho đúng

**Data race** trong mô hình C++ là khi các luồng có thao tác truy cập xung đột vào cùng một vùng nhớ (ít nhất một thao tác ghi, không phải thao tác atomic thích hợp), không có quan hệ *happens-before* bảo vệ. Trong C++, data race dẫn đến **undefined behavior**.

**Race condition** rộng hơn: kết quả của chương trình phụ thuộc sai vào thứ tự/thời điểm các tác vụ. Một chương trình chỉ dùng các biến atomic vẫn có thể có race condition ở mức nghiệp vụ, dù không có data race C++.

Ví dụ:

~~~cpp
// Không an toàn nếu chạy từ nhiều thread:
int completed = 0;
void onTaskFinished() {
    ++completed; // Read-modify-write không nguyên tử
}
~~~

Hai worker có thể cùng đọc `completed=10` rồi cùng ghi 11, làm mất một lần tăng. Ở C++, đây còn là data race và hành vi không xác định.

### 4.1. Atomic không sửa được mọi bất biến

~~~text
if (availableSeats > 0):
    availableSeats -= 1
~~~

Biến `availableSeats` có thể là atomic, nhưng chuỗi **kiểm tra rồi trừ** vẫn có thể bị xen kẽ giữa các worker. Cần một giao thức atomic **cho toàn bộ điều kiện**, ví dụ compare-and-swap loop, mutex/transaction hoặc conditional UPDATE trong database.

Với hai trường `balance` và `version` cần đổi cùng nhau, chỉ làm mỗi trường atomic không tự bảo đảm reader nhìn thấy một cặp nhất quán. Phải chọn khóa hoặc publish một snapshot bất biến như một đơn vị.

### 4.2. Memory ordering và happens-before

Một writer có thể xây dữ liệu mới rồi phát tín hiệu “ready”. Reader chỉ được dùng dữ liệu khi **công bố và quan sát tín hiệu** theo cơ chế đồng bộ phù hợp. Trong C++, mutex, thread join và atomic acquire/release có các quy tắc *happens-before*; biến `bool ready` thường không thể thay thế các cơ chế đó khi được đọc/ghi từ nhiều thread.

~~~text
Worker:
  write task-local / assigned output
  finish thread
           |
           v
Main:
  join worker
  read completed output
~~~

Sau `join()` thành công, các ghi của worker kết thúc xảy ra trước các phép đọc tiếp theo của luồng join theo mô hình bộ nhớ C++. Điều đó phù hợp với mô hình **đọc chung, ghi riêng, hợp nhất sau join**.

Trong những môi trường khác, quy tắc memory model có thể khác: không sao chép máy móc cú pháp atomic của C++ sang JavaScript, Java hay GPU.

## 5. Sơ đồ ownership cho một batch lớn

Ví dụ tạo projection tiến độ học viên:

~~~text
                  Input snapshot version 12
           completed[], total[], active[], ids[]
                     read-only
                         |
       +-----------------+-----------------+
       |                 |                 |
       v                 v                 v
     Task 0            Task 1            Task 2
   [0, 1000)         [1000, 2000)      [2000, 3000)
       |                 |                 |
       v                 v                 v
   Write only        Write only        Write only
 result[0..999]   result[1000..1999] result[2000..2999]
   localSum0          localSum1          localSum2
       |                 |                 |
       +-----------------+-----------------+
                         |
                     join all
                         |
                         v
           merge(localSum0,localSum1,localSum2)
                         |
                         v
             Validate + publish version 13
~~~

Tách rõ:

- **Đầu vào:** nguồn sự thật của phép tính, ổn định trong toàn đợt.
- **Đầu ra:** ban đầu là vùng chưa công bố, mỗi hàng có một writer.
- **Partial results:** như tổng và số lượng, mỗi worker tự ghi.
- **Commit/publish:** chỉ thực hiện sau khi dữ liệu đầu ra đầy đủ và hợp lệ.

Nếu mỗi worker vừa tính xong một hàng đã cập nhật trực tiếp bảng production cho reader khác thấy, việc phân vùng có thể tránh data race nhưng **không bảo đảm downstream nhìn thấy một snapshot đầy đủ**. Cần phân biệt đúng đắn ở mức truy cập bộ nhớ và nhất quán ở mức nghiệp vụ.

## 6. Ví dụ C++17: một snapshot chung, output chia vùng, tổng cục bộ

Ta viết một ví dụ **tự chứa** cho việc tính tỷ lệ hoàn thành khóa học. Mỗi hàng đầu vào có `completed`, `total` và cờ `active`. Kết quả là basis points (`0..10000`) cho học viên active; với học viên inactive, output có `active=false` và không tính vào tổng.

Hợp đồng:

1. Dữ liệu đầu vào đã được xây xong trước khi tạo thread.
2. `completed <= total`; counters và phép tính nằm trong giới hạn an toàn.
3. Mỗi worker đọc cùng input `const`, chỉ ghi một khoảng liên tiếp của output.
4. Mỗi worker có một ô partial result riêng; chỉ luồng chính tổng hợp sau `join`.
5. Giá trị cho từng hàng và tổng cuối cùng phải giống phiên bản tuần tự.

### 6.1. Mã nguồn đầy đủ

~~~cpp
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <thread>
#include <vector>

struct Progress {
    std::uint32_t completed;
    std::uint32_t total;
    bool active;
};

struct Projection {
    bool active = false;
    std::uint16_t completionBps = 0; // 0..10000
};

struct alignas(64) LocalResult {
    std::uint64_t sumBps = 0;
    std::uint64_t activeCount = 0;
};

std::uint16_t toBps(const Progress& p) {
    if (p.completed > p.total) {
        throw std::invalid_argument("completed > total");
    }
    if (p.total == 0) return 0;

    // Integer division after rounding: không dùng float.
    const std::uint64_t numerator =
        std::uint64_t{p.completed} * 10000 + p.total / 2;
    return static_cast<std::uint16_t>(numerator / p.total);
}

void validateInput(const std::vector<Progress>& input) {
    for (const auto& p : input) {
        if (p.completed > p.total) {
            throw std::invalid_argument("INVALID_PROGRESS");
        }
    }
    // Ví dụ giới hạn N để không tràn các partial sums.
    const std::uint64_t maxN =
        std::numeric_limits<std::uint64_t>::max() / 10000;
    if (input.size() > maxN) {
        throw std::overflow_error("Too many rows");
    }
}

struct RunOutput {
    std::vector<Projection> rows;
    std::uint64_t sumBps = 0;
    std::uint64_t activeCount = 0;
};

RunOutput computeSequential(const std::vector<Progress>& input) {
    RunOutput r;
    r.rows.resize(input.size());
    for (std::size_t i = 0; i < input.size(); ++i) {
        const auto& p = input[i];
        if (!p.active) continue;
        const auto bps = toBps(p);
        r.rows[i] = {true, bps};
        r.sumBps += bps;
        ++r.activeCount;
    }
    return r;
}

RunOutput computeParallel(
    const std::vector<Progress>& input,
    std::size_t requestedWorkers
) {
    const std::size_t n = input.size();
    RunOutput result;
    result.rows.resize(n); // Cấp phát trước khi tạo worker.
    if (n == 0) return result;

    const std::size_t workers =
        std::max(std::size_t{1},
                 std::min(requestedWorkers, n));

    std::vector<LocalResult> partials(workers);
    std::vector<std::thread> threads;
    threads.reserve(workers);

    const std::size_t base = n / workers;
    const std::size_t remainder = n % workers;
    std::size_t begin = 0;

    for (std::size_t w = 0; w < workers; ++w) {
        const std::size_t width = base + (w < remainder ? 1 : 0);
        const std::size_t end = begin + width;

        threads.emplace_back([&, w, begin, end] {
            std::uint64_t localSum = 0;
            std::uint64_t localCount = 0;

            for (std::size_t i = begin; i < end; ++i) {
                const Progress& p = input[i]; // Read-only.
                if (!p.active) continue;
                const auto bps = toBps(p);
                result.rows[i] = {true, bps}; // Ghi riêng.
                localSum += bps;
                ++localCount;
            }

            partials[w].sumBps = localSum;
            partials[w].activeCount = localCount;
        });

        begin = end;
    }

    // Không đọc result.rows hoặc partials cho đến khi join xong.
    for (auto& thread : threads) {
        thread.join();
    }

    for (const auto& p : partials) {
        result.sumBps += p.sumBps;
        result.activeCount += p.activeCount;
    }
    return result;
}

void assertEquivalent(const RunOutput& a, const RunOutput& b) {
    if (a.rows.size() != b.rows.size() ||
        a.sumBps != b.sumBps ||
        a.activeCount != b.activeCount) {
        throw std::runtime_error("Summary mismatch");
    }
    for (std::size_t i = 0; i < a.rows.size(); ++i) {
        if (a.rows[i].active != b.rows[i].active ||
            a.rows[i].completionBps != b.rows[i].completionBps) {
            throw std::runtime_error("Row mismatch");
        }
    }
}

int main() {
    const std::vector<Progress> input = {
        {0, 8, true}, {4, 8, true}, {8, 8, true},
        {3, 10, false}, {1, 4, true}, {0, 0, true},
        {7, 10, true}
    };
    validateInput(input);

    const RunOutput reference = computeSequential(input);
    for (std::size_t workers : {
        std::size_t{1}, std::size_t{2},
        std::size_t{3}, std::size_t{8}
    }) {
        const RunOutput actual = computeParallel(input, workers);
        assertEquivalent(reference, actual);
    }

    std::cout << "PASS; activeCount="
              << reference.activeCount
              << ", sumBps=" << reference.sumBps << "\n";
}
~~~

Có thể biên dịch trên hệ thống có compiler và thư viện threading tương thích với C++17:

~~~bash
g++ -std=c++17 -O2 -pthread concurrent.cpp -o concurrent
./concurrent
~~~

**Đọc đúng ý nghĩa của ví dụ:**

- `input` là một `const std::vector<Progress>`, đã được cấp phát và xác thực trước khi tạo worker.
- `result.rows` được `resize(n)` **trước** khi các thread chạy; không thread nào gọi `push_back`, `resize` hoặc sửa metadata vector trong lúc các thread ghi.
- Các khoảng `[begin, end)` được tính từ `base + remainder`, không chồng lấn và bao phủ đủ `N` hàng.
- Từng worker chỉ ghi vào `result.rows[i]` thuộc vùng của nó và `partials[w]` tương ứng. Các ô `Projection` khác nhau là các phần tử riêng; không dùng bit-packed `std::vector<bool>` có thể khiến nhiều bit nằm trong cùng word được ghi.
- `LocalResult` có `alignas(64)` để minh họa việc tách các partial hot counters khỏi cùng cache line trên nhiều CPU phổ biến. 64 byte **không phải kích thước cache line chung cho mọi kiến trúc**.
- `join()` bảo đảm luồng chính chỉ đọc các kết quả sau khi worker hoàn thành.
- Tổng được tính với số nguyên, tránh các khác biệt do sắp thứ tự cộng dấu phẩy động. Hàm `validateInput` đặt giới hạn để `sumBps` không vượt `uint64_t` trong mô hình minh họa.

### 6.2. Giới hạn cần hiểu trước khi tái sử dụng

Đây là ví dụ dạy **ownership**, không phải thư viện thread pool production:

- `toBps` có kiểm tra điều kiện và có thể ném exception, nhưng input đã được xác thực trước khi tạo thread nên điều kiện đó phải luôn đúng. **Không để exception không được bắt thoát khỏi hàm chạy thread**, vì C++ sẽ gọi `std::terminate`; với nguồn dữ liệu thực cần đưa validation ra trước hoặc bắt/thu lỗi về worker owner.
- Nếu `std::thread` không tạo được sau khi một số thread đã chạy, quản lý vòng đời phải bảo đảm thread đã tạo đều được join. C++20 `std::jthread` hoặc thread pool có quản lý lỗi tốt hơn cho production.
- Tạo thread mỗi batch có overhead; với batch nhỏ nên dùng thread pool/worker pool.
- Một phần tử `Projection` có hai trường; compiler có thể đặt chúng trong cùng cache line với các phần tử lân cận. Không có data race khi các thread viết **các phần tử tách biệt** ở ví dụ này, nhưng ở ranh giới partition vẫn có thể xuất hiện **false sharing** gây giảm hiệu năng.
- Với input cực lớn, cần xác định chính sách giới hạn bộ nhớ, số worker và xử lý lỗi cấp phát.

**Đừng dùng việc chương trình “chạy không crash” làm bằng chứng không có data race.** Cần thiết kế đúng mô hình bộ nhớ, thêm test đối chiếu và dùng công cụ phát hiện race khi có thể.

## 7. Vì sao không dùng một biến tổng chung cho mọi worker?

Một cách viết hấp dẫn là:

~~~cpp
// Ví dụ SAI khi chạy nhiều thread mà không đồng bộ:
std::uint64_t globalSum = 0;

// Bên trong mỗi worker:
// globalSum += contribution;
~~~

Phép `+=` là chuỗi đọc–cộng–ghi. Nhiều worker có thể ghi đè kết quả của nhau và gây data race. Có ba giải pháp thường gặp:

| Phương pháp | Đúng đắn | Chi phí / lưu ý |
|---|---|---|
| `mutex` quanh mỗi phép cộng | Đúng nếu dùng và quản lý khóa nhất quán | Nhiều lần lấy khóa, có thể serialization |
| `std::atomic` với phép cộng nguyên tử | Đúng cho counter tương thích và memory ordering thích hợp | Một địa chỉ được nhiều core cập nhật có thể gây cache contention |
| **Local accumulation rồi reduce sau join** | Đúng nếu mỗi worker chỉ ghi ô riêng và merge đúng | Ít contention trong hot loop; cần thêm partial storage/merge |

Phương án thứ ba đặc biệt phù hợp cho phép tính có cấu trúc **map → reduce**. Nó tách công việc thành phép tính cục bộ trên từng partition và một bước hợp nhất ở cuối.

### 7.1. Hợp nhất kết quả theo phép toán phù hợp

Với mỗi worker `w`, ta có một partial:

\[
P_w = (\mathrm{sumBps}_w,\mathrm{count}_w).
\]

Kết quả cuối:

\[
P = \bigoplus_w P_w
\quad\text{với}\quad
(a_s,a_c)\oplus(b_s,b_c)=(a_s+b_s,a_c+b_c).
\]

Lúc đó trung bình basis points, nếu count khác 0, được tính bằng `sumBps / count`. **Không lấy trung bình của trung bình các worker** khi worker xử lý số hàng khác nhau.

Với số thực, thay đổi thứ tự gộp có thể thay đổi một vài bit do sai số làm tròn. Nếu yêu cầu bit-for-bit reproducibility, cần quy định thứ tự merge hoặc thuật toán tổng hợp có tính xác định/độ chính xác cao hơn.

### 7.2. Những phép tính không dễ merge

Không phải mọi bài toán đều có partial result gộp đơn giản:

- Prefix sum/scan cần mang thông tin tổng của những phần trước.
- Top-K cần quy tắc tie-break và cấu trúc merge các ứng viên.
- Distinct count có thể cần tập giá trị, bitmap hoặc một thuật toán xấp xỉ có sai số được công bố.
- Ghi trực tiếp vào một dictionary chung có thể đòi khóa, phân vùng khóa hoặc xử lý dedup.

Hãy nhận diện **phép map độc lập**, **phép reduce**, **phép scan** và **phép cập nhật shared state** trước khi chọn cách chia task.

## 8. False sharing: không có data race vẫn có thể chậm

Giả sử hai worker ghi hai counter khác nhau:

~~~text
Cache line minh họa 64 byte:
+------------------------+------------------------+
| counter của worker A   | counter của worker B   |
+------------------------+------------------------+
       Core 0                         Core 1
~~~

Về logic, không worker nào ghi counter của worker khác. Vì hai biến nằm trên **cùng cache line**, giao thức cache coherence vẫn có thể phải chuyển quyền sở hữu line qua lại mỗi khi hai core liên tục ghi. Hiện tượng này là **false sharing**.

**Phân biệt:**

- **Data race:** truy cập xung đột vào cùng vị trí bộ nhớ không được đồng bộ; có thể gây lỗi đúng đắn.
- **False sharing:** các vị trí **khác nhau** nhưng nằm trong cùng cache line, gây traffic/coherence overhead; dữ liệu vẫn có thể đúng.
- **True sharing:** các worker thực sự phải phối hợp trên cùng trạng thái logic; padding không giải quyết vấn đề nghiệp vụ.

### 8.1. Tách các counter nóng

Trong ví dụ C++17, `alignas(64) LocalResult` giúp các phần tử `partials[w]` thường không cùng cache line trên nền tảng có kích thước line 64 byte. C++ còn có `std::hardware_destructive_interference_size` trên những thư viện chuẩn hỗ trợ, nhưng giá trị và mức hỗ trợ phụ thuộc implementation.

Tuy nhiên, **padding tăng footprint**; không nên thêm `alignas(64)` vào mọi struct. Nếu partial được ghi đúng **một lần sau khi xử lý xong**, false sharing của partial hầu như không đáng kể. Nếu mỗi vòng lặp liên tục tăng `partials[w].sum`, nguy cơ cache line bouncing rõ hơn.

Vì vậy ví dụ ở mục 6 cố tình dùng **biến local trên stack** trong hot loop và chỉ ghi vào `partials[w]` một lần khi xong. Đây thường là giải pháp tốt hơn việc thêm padding một cách máy móc.

### 8.2. Boundary false sharing trong output

Hai worker ghi các phần tử kề nhau tại ranh giới partition có thể chạm cùng cache line. Nếu hai worker thường xuyên ghi sát ranh giới, có thể xảy ra false sharing dù partition không overlap. Với chunk đủ lớn và mỗi worker chủ yếu ghi bên trong vùng của mình, tỷ lệ phần tử ở ranh giới thường rất nhỏ.

Trước khi thêm padding/điều chỉnh partition:

1. Xác nhận có vấn đề hiệu năng bằng profiler hoặc benchmark nhiều thread.
2. Kiểm tra cache-line contention trên phần cứng mục tiêu.
3. Thử phân vùng theo cache line/chunk hoặc dùng scratch riêng.
4. So sánh lợi ích với chi phí footprint và copy phát sinh.

## 9. Shared snapshot phải được công bố nhất quán

Cho mọi worker cùng đọc một snapshot là an toàn **nếu snapshot được xây và công bố hoàn chỉnh trước khi đọc**. Một vấn đề dễ gặp là writer đang thay đổi hai cột `positions` và `velocities` trong khi reader đọc lần lượt:

~~~text
Writer: positions <- version 13
Reader: đọc positions v13
Writer: velocities <- version 13
Reader: đọc velocities v12      <-- snapshot bị trộn phiên bản
~~~

Cho dù từng cột là một vùng nhớ hợp lệ, reader vẫn có thể thấy một trạng thái **không tồn tại trong nghiệp vụ**.

### 9.1. Cách xuất bản snapshot

Một quy trình phù hợp với DOP:

1. Reader đang dùng snapshot `v12` không bị sửa.
2. Writer xây snapshot `v13` ở vùng nhớ riêng (có thể chia sẻ các phần bất biến không đổi).
3. Writer kiểm tra mọi bất biến: các cột cùng kích thước, ID và offset hợp lệ, version của index tương ứng.
4. Writer dùng một cơ chế đồng bộ phù hợp để **công bố tham chiếu snapshot mới**.
5. Reader mới lấy toàn bộ snapshot `v13`; reader cũ có thể hoàn thành trên `v12`.
6. Snapshot cũ chỉ được giải phóng khi không còn reader sử dụng.

~~~text
Readers:
  snapshot v12 ----------------------> finish

Writer:
          build v13 -> validate -> publish
                                   |
New readers:                       v
                            snapshot v13
~~~

Trong C++, có thể dùng `std::shared_ptr<const Snapshot>` kết hợp cơ chế publish dưới mutex hoặc atomic shared_ptr phù hợp với chuẩn và compiler. **Bản thân kiểu `shared_ptr<const T>` không làm việc gán/đọc cùng một biến `shared_ptr` từ nhiều thread trở nên an toàn** nếu thiếu giao thức đồng bộ; quyền sở hữu tham chiếu và đồng bộ vị trí publish là hai vấn đề khác nhau.

### 9.2. Immutable snapshot không có nghĩa deep immutable tự động

Nếu `Snapshot` giữ con trỏ đến một buffer mutable mà worker khác vẫn ghi vào, snapshot chỉ **bất biến ở lớp vỏ**, còn dữ liệu phía dưới có thể đổi. Phải xác định quyền sở hữu xuyên tất cả tham chiếu lồng nhau.

Nếu ứng dụng dùng copy-on-write, phải chắc chắn rằng bản mới **không ghi vào những phần được chia sẻ với bản cũ**. Cùng một buffer chỉ được tái sử dụng an toàn khi cả hai phiên bản đều coi nó là dữ liệu read-only.

## 10. Kiểm soát vòng đời và sự kiện kết thúc

Vùng nhớ input có thể được chia sẻ đọc, nhưng phải sống đủ lâu:

~~~text
Không an toàn:
  tạo buffer trong hàm
  trả con trỏ thô cho task chạy nền
  hàm kết thúc / buffer bị giải phóng
  task tiếp tục đọc con trỏ cũ

An toàn hơn:
  giữ ownership sống tới khi task kết thúc
  hoặc chuyển ownership sang task
  hoặc dùng snapshot được quản lý lifetime rõ
~~~

Các lỗi điển hình:

- **Use-after-free:** worker đọc vùng đã giải phóng.
- **Dangling reference:** lambda giữ reference tới biến local không còn sống.
- **Reallocation invalidation:** một thread `push_back` làm vector cấp phát lại, worker khác vẫn dùng con trỏ cũ.
- **Stale index/handle:** output được compact/sort nhưng worker dùng index từ phiên bản trước.
- **Premature publication:** reader thấy output chưa có tất cả hàng.

### 10.1. Cancellation và lỗi từng worker

Một batch có thể bị hủy giữa chừng. Nếu một worker dừng sau khi ghi một phần output, **không được công bố output đó như thể đã hoàn tất**.

Các lựa chọn:

- Worker ghi vào staging output; sau khi mọi worker thành công mới publish.
- Mỗi worker ghi vào scratch riêng; khi thành công, coordinator merge/commit.
- Với lô độc lập, ghi partial có `(jobId, partitionId, inputVersion)` và dùng transaction/idempotency để xác nhận phần đã hoàn tất.

Trong một thread pool production, task nên báo kết quả hoặc exception về coordinator. Coordinator cần:

1. Ghi nhận task nào hoàn tất/thất bại.
2. Chờ/hủy các task đang chạy theo cơ chế an toàn.
3. Không giải phóng buffer khi worker còn có thể truy cập.
4. Không công bố snapshot mới nếu bất biến toàn bộ chưa đạt.

Nếu một output đã ghi trực tiếp vào hệ thống bên ngoài, cancellation không thể tự rollback tác dụng phụ đó. Cần transaction hoặc workflow phục hồi/bù trừ.

## 11. Phân vùng theo hàng, theo khóa và theo component

Không phải workload nào cũng nên chia thành các khoảng chỉ số bằng nhau.

| Cách chia | Phù hợp khi | Rủi ro |
|---|---|---|
| **Range of rows** | Phép map trên mảng/cột liên tục | Hàng có chi phí khác nhau gây mất cân bằng |
| **Fixed-size chunks** | Batch/SoA/ECS, xử lý có giới hạn working set | Overhead lập lịch nếu chunk quá nhỏ |
| **Shard theo hash(key)** | Cùng khóa cần một owner cập nhật | Phân bố skew/hot keys |
| **Partition theo tenant** | Cần cách ly dữ liệu và quyền | Tenant lớn/chênh lệch tải |
| **Partition theo component/archetype** | ECS system duyệt nhóm entity thích hợp | Entity di chuyển archetype khi component thay đổi |
| **Work stealing** | Chi phí từng task khó dự đoán | Phải giữ ownership đầu ra rõ khi task được chuyển |

### 11.1. Key ownership

Giả sử mỗi sự kiện cộng điểm cho một học viên. Nếu nhiều worker cùng cập nhật `scores[learnerId]`, phân vùng theo vị trí của sự kiện **không đủ** để tránh đụng cùng học viên. Một chiến lược là:

\[
\operatorname{owner}(\text{learnerId})
=
\operatorname{hash}(\text{learnerId})\bmod K.
\]

Tất cả sự kiện của cùng `learnerId` đi tới cùng owner, nơi chúng được xử lý tuần tự hoặc theo giao thức đã xác định. Lúc đó không cần nhiều worker cùng ghi điểm một học viên.

Nhưng nếu một learner có lượng sự kiện cực lớn, partition đó thành **hotspot**. Có thể tính partial rồi reduce, hoặc chia theo giai đoạn; tuy nhiên phải giữ tính đúng đắn và thứ tự nếu nghiệp vụ yêu cầu.

### 11.2. ECS và ownership theo component

Trong ECS, hệ thống chuyển động có thể đọc `Velocity` và ghi `Position`, trong khi hệ thống hiển thị chỉ đọc `Position`. Nếu chúng chạy cùng lúc trên cùng entity, reader có thể quan sát trạng thái nửa cập nhật hoặc data race.

Một kế hoạch hợp lệ:

~~~text
Phase A:
  đọc Position_v12, Velocity_v12
  worker 0 -> ghi NextPosition[chunk 0]
  worker 1 -> ghi NextPosition[chunk 1]

Barrier / join:
  tất cả NextPosition hoàn tất

Phase B:
  publish Position_v13
  hệ thống hiển thị đọc Position_v13
~~~

Đây là hình thức **double buffering** hoặc snapshot update: đọc một phiên bản, ghi phiên bản tiếp theo, rồi hoán đổi sau barrier. Chi phí là thêm bộ nhớ/ghi dữ liệu; lợi ích là tránh reader đọc trạng thái đang thay đổi và giúp các worker độc lập.

## 12. Tác vụ đọc láng giềng và halo: phân vùng không hoàn toàn độc lập

Trong xử lý ảnh, ma trận hoặc mô phỏng, output tại vị trí `i` có thể đọc các ô xung quanh:

\[
\text{next}[i]
=
\frac{\text{current}[i-1]+\text{current}[i]+\text{current}[i+1]}{3}.
\]

Khi chia theo range, worker xử lý `i=100` cần đọc `current[99]` thuộc range của worker trước. Điều này **không sao nếu toàn bộ `current` là snapshot read-only**.

~~~text
current (read-only):  [... 98 99 |100 101 102 ...]
                               ^
                            boundary

worker B writes next[100..199)
but may read current[99] for neighbor computation.
~~~

Vấn đề xuất hiện nếu tính **in-place** trong `current`: worker A có thể ghi `current[99]` trước khi worker B đọc, khiến kết quả phụ thuộc thứ tự. Double buffering tránh điều đó.

### 12.1. Halo trong môi trường nhiều node/GPU

Khi phân vùng ở các process hoặc thiết bị có bộ nhớ tách biệt, worker có thể cần một bản sao vùng biên gọi là **halo/ghost cells**. Quy trình:

1. Xác định vùng dữ liệu nội bộ và vùng biên cần đọc.
2. Trao đổi dữ liệu halo tương ứng với **cùng input version**.
3. Tính output cho vùng thuộc quyền sở hữu.
4. Đồng bộ trước bước thời gian kế tiếp.

Chia theo partition không có nghĩa chỉ được đọc dữ liệu trong partition; nó có nghĩa **quyền ghi phải rõ** và dữ liệu đọc phải nhất quán theo hợp đồng.

## 13. JavaScript/TypeScript: readonly, worker và truyền ownership

Trong TypeScript:

~~~typescript
type ProgressRow = Readonly<{
  learnerId: string;
  completed: number;
  total: number;
}>;

function computeBps(row: ProgressRow): number {
  if (!Number.isSafeInteger(row.completed) ||
      !Number.isSafeInteger(row.total) ||
      row.total < 0 ||
      row.completed < 0 ||
      row.completed > row.total) {
    throw new Error("INVALID_PROGRESS");
  }
  return row.total === 0
    ? 0
    : Math.round(row.completed * 10000 / row.total);
}
~~~

`Readonly<T>` giúp compiler TypeScript ngăn sửa một số thuộc tính qua reference mang kiểu đó. Nhưng:

- Nó **không tồn tại ở runtime** sau khi chuyển sang JavaScript.
- Nó là bảo vệ **shallow**: trường lồng chứa array/object có thể vẫn bị thay đổi.
- Không ngăn module khác giữ alias mutable tới cùng object.
- Không biến typed array hoặc SharedArrayBuffer thành dữ liệu immutable.

### 13.1. Object.freeze không phải đồng bộ liên luồng

`Object.freeze()` hạn chế thay đổi các thuộc tính riêng của object ở runtime, nhưng mặc định chỉ ở một cấp. Một object lồng nhau có thể vẫn mutable. Một số typed array có phần tử **không thể được freeze theo cách như object thường**; việc này không nên được coi là chiến lược bảo vệ shared memory.

Nếu ứng dụng dùng một snapshot JavaScript truyền sang Web Worker qua `postMessage` mà **không transfer** các transferable buffers, cơ chế structured clone tạo bản sao thích hợp cho worker; khi đó mỗi worker làm việc với một bản riêng (không phải “cùng dùng chung một object trong RAM”).

### 13.2. Copy, transfer và share có ngữ nghĩa khác nhau

| Cách đưa dữ liệu cho worker | Quyền sở hữu / bộ nhớ | Lưu ý |
|---|---|---|
| **Structured clone** | Tạo bản sao dữ liệu theo luật clone | Tốn copy và bộ nhớ, nhưng giảm chia sẻ trạng thái mutable |
| **Transfer ArrayBuffer** | Chuyển ownership của buffer, sender bị detach | Có thể tránh copy payload; sender không được tiếp tục dùng buffer đó |
| **SharedArrayBuffer** | Các worker cùng dùng backing memory | Phải có giao thức đồng bộ cho phần có ghi, ví dụ `Atomics` khi phù hợp |
| **Message passing** | Trao đổi tác vụ/kết quả qua message | Ranh giới ownership dễ theo dõi, nhưng có serialization/copy/queue cost |

Ví dụ ý tưởng về chuyển quyền sở hữu một `ArrayBuffer`:

~~~typescript
// Trong môi trường hỗ trợ worker + transferable ArrayBuffer.
const values = new Float32Array([1, 2, 3, 4]);
const buffer = values.buffer;
worker.postMessage(
  { kind: "PROCESS_CHUNK", buffer },
  [buffer]
);

// Sau khi transfer thành công, buffer gốc bị detach.
// Không tiếp tục dùng "values" ở sender để đọc/ghi payload đó.
~~~

Với `SharedArrayBuffer`, việc đọc/ghi các phần tử thông thường phải được thiết kế theo memory model và tránh race; `Atomics` hỗ trợ các thao tác đồng bộ trên những kiểu typed array cho phép. Không dùng một biến `ready` thường bên cạnh shared mutable bytes rồi giả định worker khác sẽ luôn thấy đầy đủ cập nhật trước đó.

### 13.3. DOP không đồng nghĩa “đóng băng mọi object”

Một cách dùng TypeScript hiệu quả là **hợp đồng API readonly**, cộng với:

- Tạo snapshot độc lập khi cần cách ly dữ liệu nguồn.
- Worker nhận một bản data không bị sửa trong phạm vi tác vụ.
- Output được tạo vào buffer riêng hoặc buffer đã được chuyển ownership.
- Không xuất thẳng mutable typed array của nội bộ ra API không tin cậy.
- Kiểm tra dữ liệu sau chuyển ranh giới I/O; giữ quyền ghi rõ theo từng phase.

## 14. Double buffering và cập nhật theo bước thời gian

Trong mô phỏng, render, xử lý ảnh và ECS, một mẫu mạnh là dùng hai buffer:

~~~text
time step t:
  read current[]               (snapshot không đổi)
  write next[]                 (partition theo worker)

join / barrier

time step t+1:
  swap(current, next)          (không đổi data giữa lúc reader dùng)
~~~

### 14.1. Vì sao không cập nhật in-place?

Nếu tính `nextPosition[i]` dựa trên `position[j]` của hàng khác, cập nhật `position[i]` trực tiếp sẽ làm worker khác có thể đọc giá trị mới trước thời điểm dự kiến. Một buffer `current` bất biến theo phase giải quyết vấn đề bằng cách tách trạng thái **trước** và **sau** phép tính.

### 14.2. Swap cũng là một ranh giới đồng bộ

Không được swap khi một worker vẫn ghi `next` hoặc một reader vẫn giữ reference mà không có quy tắc vòng đời. Coordinator cần barrier/join và một cơ chế publish thống nhất. Ở hệ thống nhiều reader dài hạn, snapshot/versioned buffers có thể tốt hơn việc swap rồi tái sử dụng ngay vùng cũ.

### 14.3. Đánh đổi

- **Lợi ích:** giữ kết quả xác định, tránh write–read race giữa các phase, thuận lợi cho batch/SIMD.
- **Chi phí:** cần ít nhất thêm một buffer lớn, có thể tăng băng thông ghi và memory footprint.
- **Biến thể:** chỉ double-buffer những cột có phụ thuộc, giữ các cột không đổi bằng tham chiếu readonly; dùng chunk-level copy-on-write hoặc swap từng phiên bản nếu hợp đồng cho phép.

Không nên dùng double buffering cho mọi tác vụ một cách máy móc. Một phép cập nhật in-place theo phần tử độc lập có ownership rõ có thể an toàn và tiết kiệm bộ nhớ hơn.

## 15. Task-local scratch, memory pool và chi phí cấp phát

Trong một kernel xử lý hàng triệu phần tử, cấp phát một mảng tạm mỗi phần tử có thể gây overhead/GC lớn. Một cách là mỗi worker dùng **scratch buffer** riêng và tái sử dụng trong toàn partition:

~~~text
Worker 0:
  scratch0[fixed capacity]
  process many rows
  write output partition 0

Worker 1:
  scratch1[fixed capacity]
  process many rows
  write output partition 1
~~~

### 15.1. Cần gì trong hợp đồng scratch?

- Mỗi worker sở hữu buffer, không ghi vào scratch của worker khác.
- Không trả view trỏ vào scratch khi scratch có thể được tái sử dụng.
- Reset phần dữ liệu cần thiết trước task kế tiếp; tránh đọc giá trị cũ.
- Đặt giới hạn scratch theo byte; không để một task lỗi tạo buffer tăng vô hạn.
- Nếu pool bàn giao buffer sang worker khác, chuyển quyền **sau khi worker cũ đã kết thúc** và không còn giữ alias.

Một pool có thể giảm allocation, nhưng bản thân việc cấp/thu hồi buffer từ pool chia sẻ cần synchronization. Nhiều pool có lợi bằng cách chia free-list theo thread hoặc batch để giảm contention.

### 15.2. NUMA và nơi đặt bộ nhớ

Trên máy có nhiều NUMA node, CPU truy cập bộ nhớ cục bộ thường thuận lợi hơn truy cập bộ nhớ của node khác. Nếu một thread cấp phát/khởi tạo toàn bộ buffer trên một node nhưng worker trên node khác liên tục đọc/ghi, hiệu năng có thể suy giảm.

Có thể cân nhắc:

- Phân vùng output theo NUMA node và để worker khởi tạo vùng mình sở hữu.
- Giữ thread affinity phù hợp khi workload lớn và môi trường cho phép.
- Đo local/remote memory access thay vì chỉ quan sát CPU utilization.
- Không copy cùng snapshot rất lớn sang mọi NUMA node chỉ vì hy vọng nhanh hơn; replication cũng có chi phí bộ nhớ và đồng bộ phiên bản.

Chỉ tối ưu NUMA khi profiling chỉ ra đây là nút thắt đáng kể.

## 16. Cân bằng tải: tách ownership khỏi thứ tự lập lịch

Chia đều **số hàng** không đồng nghĩa chia đều **thời gian**. Nếu một số hàng chứa list dài hoặc cần xử lý phức tạp, worker được giao một khoảng có thể chạy lâu hơn nhiều.

~~~text
Static partition:
  Task A  [100 hàng nhẹ] -> 1 ms
  Task B  [100 hàng nặng] -> 90 ms
  Task C  [100 hàng nhẹ] -> 1 ms

Tổng thời gian bị chờ bởi Task B.
~~~

Một giải pháp là tạo nhiều **chunk nhỏ hơn số worker**, đẩy vào queue và cho worker lấy chunk tiếp theo khi rảnh. Tuy nhiên, vẫn cần **một owner cho mỗi chunk** và một cơ chế ghi không overlap.

### 16.1. Work stealing có thể an toàn khi nào?

Work stealing nghĩa là worker rảnh lấy công việc chưa được thực hiện từ hàng đợi khác. Nó an toàn khi:

- Task có **ID duy nhất** và chỉ một worker được cấp ownership tại một thời điểm.
- Output partition của task được xác định trước hoặc do task sở hữu riêng.
- Worker không dùng scratch của worker khác.
- Khi retry, kết quả task không bị commit trùng.
- Coordinator biết task nào hoàn tất để không publish thiếu.

Mỗi task nên có metadata tối thiểu như `jobId`, `snapshotVersion`, `chunkId`, `begin` và `end`. Không nên để worker tự tính vùng ghi bằng biến toàn cục mutable chưa đồng bộ.

### 16.2. Chi phí lập lịch có thể vượt lợi ích

Nếu mỗi chunk chỉ mất vài microsecond, chi phí queue/lock/wakeup có thể lớn hơn phép tính. Với kernel nhanh, thử tăng chunk size hoặc phân vùng static. Với task nặng và lệch tải, dynamic scheduling có thể hữu ích hơn.

**Đo thời gian cả job**, không chỉ số lượng worker đang bận.

## 17. Khi nào phải dùng khóa hoặc atomic?

Mô hình shared-read / private-write giảm nhu cầu đồng bộ **trong hot loop** nhưng không loại bỏ những điểm bắt buộc dùng synchronization:

| Tình huống | Chiến lược thường gặp | Ghi chú |
|---|---|---|
| Nhiều worker chỉ đọc snapshot | Không cần khóa trên từng phần tử nếu snapshot ổn định | Publish/lifetime vẫn cần bảo vệ |
| Mỗi worker ghi range riêng | Không cần khóa từng phần tử | Bảo đảm non-overlap và không resize |
| Worker tăng global progress counter | `atomic` hoặc tổng hợp định kỳ | Progress có thể chỉ là metric, không phải nguồn chuẩn |
| Nhiều worker cập nhật một map chung | Mutex, sharding, key ownership hoặc thread-local map + merge | Chọn theo contention |
| Bounded work queue | Mutex/condition variable hoặc queue đồng thời phù hợp | Định nghĩa shutdown/backpressure |
| Một nguồn cấu hình được hot-reload | Snapshot mới + publish đồng bộ | Reader không dùng cấu hình nửa cập nhật |
| Reader đọc dữ liệu đang bị writer thay đổi | Lock, snapshot/version, RCU hoặc giao thức khác | Phải bảo vệ nhất quán |
| Ghi DB trên cùng khóa | Transaction/CAS/unique constraint | Đồng bộ trong RAM không thay thế ràng buộc DB |

### 17.1. Mutex, atomic và message passing giải quyết những việc khác nhau

- **Mutex** bảo vệ một vùng trạng thái cùng bất biến; đơn giản khi cần đổi nhiều trường với nhau.
- **Atomic** phù hợp cho các thao tác nhỏ được hỗ trợ và có memory ordering được thiết kế đúng.
- **Message passing** chuyển yêu cầu cập nhật tới một worker **sở hữu trạng thái**, tránh nhiều writer trực tiếp truy cập cùng cấu trúc.
- **Snapshot versioning** cho phép nhiều reader giữ trạng thái ổn định trong khi writer xây bản mới.

Chọn cơ chế dựa trên bất biến cần bảo vệ. Tránh áp dụng atomic cho mọi trường nếu kết quả vẫn cần nhất quán nhiều trường.

## 18. Ghi kết quả bền vững và idempotency xuyên hệ thống

Việc chia output trong RAM chỉ bảo vệ tính đúng đắn ở giai đoạn compute. Khi ghi kết quả xuống database hoặc gửi sự kiện, có những vấn đề khác:

~~~text
Compute tasks
  -> outputs per chunk
  -> coordinator validates all chunks
  -> database transaction / conditional upsert
  -> checkpoint hoặc published snapshot
  -> optional outbox events
~~~

Nếu worker crash sau khi ghi một nửa trang vào database nhưng trước checkpoint, retry có thể ghi lặp. Các lựa chọn:

- **Ghi cùng transaction:** kết quả và checkpoint/marker cùng commit.
- **Upsert lũy đẳng:** cùng `(jobId, chunkId, rowKey, inputVersion)` không nhân đôi tác dụng nghiệp vụ.
- **Staging + manifest:** viết các chunk kết quả riêng, chỉ publish manifest khi toàn job hoàn tất.
- **Outbox/inbox:** khi gửi thông điệp sang hệ khác, ghi ý định sự kiện cùng transaction, consumer dedup theo event ID.

### 18.1. “Một owner trong RAM” không tự tạo exactly-once

Một chunk có thể được tính một lần nhưng được retry ghi nhiều lần sau timeout. Một hàng có thể bị hai job phiên bản khác nhau cập nhật. Cần phân biệt:

1. **Ownership trong compute:** worker nào được ghi vùng nhớ nào.
2. **Idempotency của Write:** replay một ý định có lặp tác dụng nghiệp vụ không.
3. **Conditional update:** kết quả từ input version cũ có thể ghi đè bản mới không.
4. **Publication:** downstream được phép nhìn thấy snapshot nào và khi nào.

Mọi cấp đều cần hợp đồng rõ. Một thiết kế tốt không giả định mạng, broker hay database chỉ xử lý đúng một lần.

## 19. Hiệu năng: tốc độ có thể tăng đến đâu?

Nếu một kernel hoàn toàn song song, ta có thể hy vọng nhiều core giúp xử lý nhiều phần tử hơn mỗi giây. Nhưng tổng thời gian còn chịu:

- Chi phí tạo/lập lịch task, chờ join và đồng bộ.
- Băng thông bộ nhớ chia sẻ giữa các core.
- Cache miss, false sharing, TLB/NUMA và chi phí allocation.
- Phần tuần tự như nạp dữ liệu, parse, merge và ghi.
- Tỷ lệ tải không đều và giới hạn số chunk độc lập.

### 19.1. Amdahl's law

Với tỷ phần `p` có thể song song hóa và `K` worker lý tưởng:

\[
S(K) \leq \frac{1}{(1-p)+p/K}.
\]

Nếu 80% thời gian có thể song song, với 4 worker lý tưởng:

\[
S(4) \leq \frac{1}{0.2+0.8/4}=2.5.
\]

Đây là **giới hạn lý tưởng minh họa**, chưa tính contention, lập lịch, bộ nhớ và I/O. Không được xem “4 worker” là “luôn nhanh gấp 4”.

### 19.2. Bão hòa băng thông

Một kernel đơn giản chỉ đọc hai mảng và ghi một mảng có thể bị **memory-bandwidth-bound**. Thêm core sẽ tăng throughput đến khi bộ điều khiển nhớ/DRAM đã gần bão hòa; sau đó thêm worker có thể không giúp, thậm chí tăng tranh chấp.

Một workload pointer chasing có thể bị **latency-bound** hơn băng thông. Chia nhiều truy vấn độc lập cho nhiều worker có thể tăng memory-level parallelism, nhưng số worker quá lớn có thể làm cache/TLB và scheduler tệ hơn.

### 19.3. Mô hình chi phí gần đúng

\[
T_{\mathrm{parallel}}
\approx
T_{\mathrm{setup}}
+ \max_w(T_{\mathrm{task},w})
+ T_{\mathrm{join}}
+ T_{\mathrm{merge}}
+ T_{\mathrm{publish}}.
\]

Trong pipeline overlap, thời gian end-to-end có thể khác công thức cộng tuần tự đơn giản. Biểu thức trên chỉ dùng để **đặt giả thuyết đo**, không phải cam kết chính xác.

Đặc biệt, `max_w(T_task,w)` cho thấy **worker chậm nhất** có thể quyết định lúc toàn bộ batch kết thúc. Tối ưu load balancing đôi khi có lợi hơn thêm core.

## 20. Benchmark cùng workload trước khi chọn số worker

Một bộ đo công bằng nên so:

1. **Scalar tuần tự** trên cùng dữ liệu đầu vào.
2. **Một worker** dùng đường code parallel để đo overhead framework.
3. **2/4/8/... workers** tùy số core vật lý và SMT trên máy.
4. Các kích thước `N`: rất nhỏ, vừa cache, vượt LLC và lớn hơn DRAM working set.
5. Các kiểu phân vùng: static ranges, fixed-size chunks, dynamic task queue.
6. Với workload phù hợp, thử cache-friendly AoS/SoA hoặc batch SIMD và so **đúng cùng kết quả**.

| Chỉ số | Ý nghĩa |
|---|---|
| `elapsed_ms` toàn job | Thời gian người dùng thực sự chờ |
| `rows_per_second` | Thông lượng hữu ích |
| `worker_compute_ms` | Thời gian tính ở mỗi worker |
| `max/min_worker_time` | Độ lệch tải |
| `queue_wait_ms` | Thời gian chờ lấy việc |
| `join_ms` / `merge_ms` | Overhead phối hợp |
| `peak_memory_bytes` | Input + output + scratch + buffers tạm |
| `cache_miss / bandwidth` | Bằng chứng về locality/băng thông khi có profiler |
| `NUMA_local/remote` | Tỷ lệ truy cập bộ nhớ theo node |
| `correctness_status` | Kết quả phải đúng trước khi xem speedup |

### 20.1. Một bảng kết quả chưa có số đo

| Phương án | Median (ms) | Throughput (rows/s) | Peak RAM | PASS correctness? |
|---|---:|---:|---:|---|
| Sequential | Đo trên máy | Đo trên máy | Đo trên máy | Kiểm thử |
| 1 worker | Đo trên máy | Đo trên máy | Đo trên máy | Kiểm thử |
| 2 workers | Đo trên máy | Đo trên máy | Đo trên máy | Kiểm thử |
| 4 workers | Đo trên máy | Đo trên máy | Đo trên máy | Kiểm thử |
| 8 workers | Đo trên máy | Đo trên máy | Đo trên máy | Kiểm thử |

Không điền số đo giả vào bảng kết quả. Phải ghi cấu hình CPU/NUMA, RAM, OS, compiler, flags, dataset, seed, số lần lặp và kích thước batch.

### 20.2. Sai lệch thường gặp khi benchmark

- **Chỉ đo kernel:** bỏ qua tạo thread, copy input, merge và write, rồi tuyên bố end-to-end nhanh hơn.
- **Không reset dữ liệu:** các lượt sau chạy trên output của lượt trước, làm workload thay đổi.
- **Chỉ đo một lần:** nhiễu do turbo, nhiệt độ, background load hoặc cache.
- **Dùng tất cả cores mặc định:** nếu workload bão hòa băng thông sớm, thêm worker chỉ tăng tranh chấp.
- **Không kiểm tra kết quả:** phiên bản parallel bỏ sót partition có thể “nhanh” vì làm ít việc hơn.
- **Sử dụng CPU time thay wall-clock:** tổng CPU time của các worker có thể tăng khi job hoàn thành nhanh hơn; hai metric trả lời hai câu hỏi khác nhau.
- **Mỗi task quá nhỏ:** chi phí lập lịch nhiều hơn phép tính.
- **Bỏ qua chi phí cấp phát/GC:** nhất là khi tạo output tạm hoặc clone input cho từng worker.

Hãy chạy lặp, có warm-up, luân phiên thứ tự các cấu hình và báo median/p95 khi có ý nghĩa.

## 21. Kiểm thử correctness, concurrency và failure modes

Một thiết kế theo quyền sở hữu vẫn cần kiểm thử dữ liệu/ranh giới.

### 21.1. Kiểm tra partition

Với `N=0,1,2,3,7,1001` và `K=1,2,3,4,8`:

- Mọi vị trí trong `[0,N)` được giao đúng một lần.
- Không có hai partition overlap.
- Không có vị trí ngoài range.
- Khi `K > N`, số worker thực tế không vượt số hàng cần xử lý, nếu chính sách yêu cầu.

### 21.2. So với reference tuần tự

Kiểm tra cả `rows[i]` và các partial aggregate sau merge. Đừng chỉ so một checksum có thể bằng nhau dù hai hàng bị hoán đổi. Với số thực, cần tolerance dựa trên miền dữ liệu; với các phép tính số nguyên không tràn, có thể so chính xác.

### 21.3. Kiểm tra ownership bị vi phạm

Tạo những test lỗi cố ý trong môi trường thử nghiệm:

- Cho hai worker ghi cùng một `output[i]` và dùng race detector để quan sát.
- Cho một worker `resize` vector đang được worker khác truy cập (không chạy trên production).
- Cho writer sửa input đang được reader dùng mà không đồng bộ.
- Dùng view/alias đến buffer đã giải phóng hoặc transfer.

Công cụ như ThreadSanitizer có thể giúp phát hiện một số data race trong C/C++ trên những nền tảng được hỗ trợ, nhưng kết quả “không phát hiện” không chứng minh chương trình tuyệt đối an toàn. Kết hợp kiểm tra mô hình ownership, test tích hợp và code review.

### 21.4. Hủy tác vụ và crash

Giả lập worker lỗi ở 50% partition:

1. Không publish output khi còn partition chưa hoàn tất.
2. Chờ hoặc hủy các worker khác trước khi giải phóng input/scratch.
3. Đánh dấu chunk thất bại với mã lỗi và input version.
4. Retry chunk chỉ khi có thể ghi idempotent.
5. Sau khi mọi chunk thành công, kiểm tra checksum/count rồi publish snapshot/version.

### 21.5. Kiểm thử các case đặc biệt

- Input rỗng, mọi hàng inactive, mọi hàng active.
- Phần tử cuối một chunk và đầu chunk kế tiếp.
- Tất cả worker xử lý số hàng khác nhau.
- Tác vụ chi phí không đều; một worker nặng hơn nhiều.
- Values null/sai kiểu nếu nguồn không tin cậy.
- Index stale khi entity bị xóa hoặc compact giữa hai phase.
- Thay đổi số worker không làm đổi kết quả theo hợp đồng.
- NaN/infinity/overflow nếu phép tính cho phép hoặc cần từ chối.

## 22. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đưa cùng vector cho nhiều thread rồi tất cả `push_back` | Sửa metadata/reallocate đồng thời, race | Pre-size và chia range hoặc dùng buffer riêng |
| Dùng chung một biến `sum += value` | Lost update/data race | Local partials rồi merge; hoặc atomic nếu phù hợp |
| Chỉ thêm `const` ở một chỗ | Alias khác vẫn sửa cùng buffer | Hợp đồng ownership và vòng đời toàn bộ vùng nhớ |
| Nhầm `Readonly<T>` với immutable runtime | Object/typed array vẫn có thể bị ghi | Clone/transfer, encapsulation, snapshot version |
| Hai worker có range overlap một phần tử | Cùng ghi một vị trí | Dùng `[begin,end)` và test partition |
| Dùng `vector<bool>` như nhiều ô byte độc lập | Nhiều bit có thể chung word | Dùng byte/word per element hoặc quy tắc đồng bộ phù hợp |
| Đọc output trước `join` | Có thể thấy hàng chưa hoàn thành | Join/barrier rồi công bố |
| Writer sửa input khi reader đang quét | Data race hoặc snapshot nửa mới nửa cũ | Publish snapshot mới, không sửa bản đang đọc |
| Cho worker giữ con trỏ đến buffer đã giải phóng | Use-after-free | Bảo vệ lifetime, ownership và cancellation |
| Ghi vào cùng cache line rồi chỉ nhìn tốc độ | False sharing làm scaling kém | Task-local accumulation, profiler, padding khi đáng |
| Xem atomic counter là transaction nhiều trường | Vẫn có race ở invariant | Mutex/CAS transaction/snapshot |
| Chia theo sự kiện khi nhiều sự kiện cùng khóa | Nhiều worker ghi cùng aggregate | Key ownership hoặc local reduction |
| Publish sau một phần chunk | Downstream thấy dữ liệu thiếu | Staging + validate + commit manifest/version |
| Retry task đã ghi DB nhưng không có idempotency | Tác dụng phụ trùng | Conditional upsert/dedup marker/checkpoint |
| Double buffer nhưng swap trước barrier | Reader thấy dữ liệu chưa hoàn tất | Join/barrier trước publish |
| Quá nhiều worker | Overhead, NUMA và bandwidth contention | Benchmark từ 1 worker rồi tăng dần |
| Chia đều số hàng nhưng chi phí mỗi hàng lệch | Worker chậm nhất kéo dài toàn job | Bounded chunks, work stealing có ownership |
| Đo microbenchmark rồi tuyên bố app nhanh hơn | Bỏ qua I/O, copy, merge, publish | Đo end-to-end cùng workload |
| Tin race detector không báo là tuyệt đối an toàn | Có thể bỏ sót lỗi/lịch hiếm | Kiểm tra thiết kế, memory model và stress test |

## 23. Quy trình thiết kế xử lý đồng thời theo dữ liệu

**Bước 1 — Viết hợp đồng dữ liệu.** Schema, ID, giá trị hợp lệ, tính duy nhất và các phiên bản nào được đọc/công bố?

**Bước 2 — Phân loại mọi vùng nhớ.** Shared readonly, task-local scratch, output partitions và shared mutable coordination.

**Bước 3 — Vẽ sơ đồ quyền sở hữu.** Với mỗi buffer/field, chỉ rõ ai đọc, ai ghi và khi nào được phép đổi quyền.

**Bước 4 — Tìm phụ thuộc giữa phần tử.** Map độc lập hay reduction/scan/gather/scatter? Hàng có đọc láng giềng? Có thể double-buffer?

**Bước 5 — Chọn partition.** Theo hàng, chunk, key hoặc component; chứng minh không overlap và không bỏ sót.

**Bước 6 — Viết bản tuần tự đúng.** Dùng làm reference và xác định hành vi ở biên: null, zero, overflow, thứ tự và lỗi.

**Bước 7 — Triển khai local writes.** Cấp phát output trước; worker chỉ ghi phần được giao; partial aggregates lưu riêng.

**Bước 8 — Thiết kế join/merge/publish.** Không để reader dùng output chưa hoàn tất; xử lý lỗi và cancellation.

**Bước 9 — Bảo vệ trạng thái thật sự chia sẻ.** Queue, checkpoint, hot-reload config hay global metadata cần mutex/atomic/message passing phù hợp.

**Bước 10 — Đo và tối ưu.** So một thread với nhiều thread; đo false sharing, băng thông, NUMA, load balancing, peak memory và end-to-end.

**Bước 11 — Test tình huống khó.** Partition rỗng, task fail, retry sau commit, input version cũ, dữ liệu lớn và kết quả floating-point.

## 24. Bài tập thực hành

### Bài tập A — Xác định owner

Một job đọc 1 triệu bản ghi và tạo `scores[]`, `statuses[]` cùng tổng điểm toàn khóa. Hãy liệt kê buffer nào nên shared readonly, output nào có thể chia range và biến nào phải là task-local partial. Giải thích thời điểm coordinator được đọc/ghi các buffer.

**Tiêu chí đạt:** không có hai worker ghi cùng phần tử; kết quả được merge sau join và không công bố một snapshot nửa hoàn tất.

### Bài tập B — Chia range không bỏ sót

Với `N=17` và `K=4`, hãy tính bốn partition dùng công thức `base=floor(N/K)`, `remainder=N%K`, mỗi worker đầu tiên nhận thêm một phần tử. Đánh dấu từng chỉ số thuộc worker nào.

**Gợi ý:** các độ dài là 5, 4, 4, 4; các khoảng `[0,5)`, `[5,9)`, `[9,13)`, `[13,17)`.

**Tiêu chí đạt:** đúng 17 chỉ số, không overlap và mọi khoảng là nửa mở.

### Bài tập C — Data race và false sharing

Cho hai worker cùng tăng `globalSum` rồi thay bằng `partials[0]` và `partials[1]`. Giải thích: giải pháp nào bảo vệ correctness, giải pháp nào tránh false sharing? Đo với và không có task-local accumulation.

**Tiêu chí đạt:** biết race trên cùng biến khác với cache-line bouncing trên hai biến; không tự cho rằng padding thay thế được synchronization.

### Bài tập D — Snapshot cũ và snapshot mới

Một worker tính `NextPosition` từ `Position_v7` và `Velocity_v7`, trong khi một reader muốn hiển thị vị trí. Hãy thiết kế double buffering và barrier để reader không thấy trạng thái pha trộn v7/v8. Thêm tình huống writer fail giữa chừng.

**Tiêu chí đạt:** v7 còn nguyên cho reader hiện tại, v8 chỉ được publish khi toàn bộ output hoàn thành và hợp lệ.

### Bài tập E — Aggregation theo batch

Ba worker xử lý lần lượt 10, 20 và 70 học viên, tạo partial `(sum,count)`. Hãy tính trung bình toàn cục đúng; giải thích vì sao trung bình của ba trung bình không trọng số có thể sai.

**Tiêu chí đạt:** merge `sum` và `count` trước, sau đó chia, và xử lý `count=0` theo hợp đồng.

### Bài tập F — Sự cố sau commit

Một worker đã ghi partition 5 vào database rồi bị timeout trước khi nhận phản hồi. Coordinator chạy lại partition 5. Thiết kế khóa `(jobId, inputVersion, partitionId)` cùng chính sách upsert/checkpoint để không nhân đôi tác dụng nghiệp vụ.

**Tiêu chí đạt:** nêu rõ ranh giới transaction và idempotency; không cho rằng timeout nghĩa là chưa commit.

### Bài tập G — Key ownership và skew

Một triệu sự kiện được chia đều cho bốn worker theo vị trí nhưng 50% sự kiện thuộc cùng một `learnerId`. Giải thích vì sao việc chia theo vị trí vẫn tạo tranh chấp khi cập nhật tổng điểm. Đề xuất owner theo key hoặc local partial rồi merge.

**Tiêu chí đạt:** phân biệt cân bằng số hàng, cân bằng thời gian và quyền ghi; có cách xử lý hot key.

### Bài tập H — Benchmark số worker

Với một kernel tính tiến độ trên 10 triệu hàng, đo 1, 2, 4 và 8 worker. Ghi median wall-clock, throughput, peak memory, tỷ lệ core bận, cache/bandwidth nếu có. Thử chunk nhỏ và lớn.

**Tiêu chí đạt:** mỗi cấu hình dùng cùng snapshot và kết quả; báo rõ khi tốc độ không tăng vì chi phí lập lịch hoặc băng thông bão hòa.

## 25. Checklist tự đánh giá

- [ ] Phân biệt shared readonly, task-local scratch, disjoint output và shared mutable coordination.
- [ ] Không xem `const`, `readonly` hoặc `Object.freeze()` như một cơ chế đồng bộ tự động.
- [ ] Biết vì sao alias mutable có thể phá tính bất biến của snapshot.
- [ ] Có sơ đồ ai đọc/ai ghi và vòng đời của mỗi buffer.
- [ ] Mỗi worker sở hữu một range/key/chunk rõ ràng, không overlap.
- [ ] Các partition `[begin,end)` bao phủ đầy đủ dữ liệu và không đọc vượt biên.
- [ ] Không resize/reallocate một vector khi các worker đang ghi vào phần tử.
- [ ] Chỉ đọc output sau khi các worker join/barrier phù hợp.
- [ ] Dùng partial results và merge phù hợp thay vì một biến tổng chung không đồng bộ.
- [ ] Hiểu data race, race condition, true sharing và false sharing.
- [ ] Nhận diện input có phụ thuộc láng giềng và nhu cầu double buffering/halo.
- [ ] Biết khi nào cần mutex, atomic, message passing hoặc transaction.
- [ ] Snapshot mới được xây, kiểm tra và publish đúng ranh giới.
- [ ] Lifetime của input/output/scratch kéo dài đủ đến khi các worker kết thúc.
- [ ] Task thất bại hoặc bị hủy không làm publish kết quả chưa hoàn tất.
- [ ] Khi cần retry ghi bền vững, có idempotency/conditional update và checkpoint phù hợp.
- [ ] Số worker, chunk size, NUMA và queue được chọn theo số đo.
- [ ] Test đối chiếu reference tuần tự và các trường hợp lỗi/cạnh tranh.
- [ ] Phân biệt tốc độ kernel với thông lượng end-to-end và chi phí memory bandwidth.

## Kết luận

Một nguyên tắc mạnh của xử lý đồng thời theo hướng dữ liệu là **chia sẻ dữ liệu ổn định để đọc và giới hạn quyền ghi theo từng tác vụ**. Các worker có thể cùng sử dụng một snapshot mà không cần khóa từng phần tử, đồng thời ghi kết quả vào những partition riêng hoặc scratch riêng. Sau khi join, coordinator kiểm tra, hợp nhất và công bố kết quả với phiên bản rõ ràng.

Nguyên tắc này giúp giảm data race và contention nhưng **không loại bỏ nhu cầu đồng bộ** ở nơi cập nhật trạng thái chung, chuyển phiên bản, quản lý queue hoặc ghi database. Để đạt cả tính đúng đắn lẫn hiệu năng, cần hợp đồng ownership, lifetime, thứ tự publish, cơ chế phục hồi và benchmark đại diện. Hãy bắt đầu bằng phép tính tuần tự đúng, phân vùng có thể chứng minh không chồng lấn, rồi mới mở rộng số worker, layout theo cột, chunking và SIMD dựa trên dữ liệu đo thực tế.
