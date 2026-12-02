# Chia sẻ giả (false sharing), căn chỉnh dữ liệu và tranh chấp dòng cache

Hai luồng có thể cập nhật hai biến hoàn toàn khác nhau nhưng vẫn làm chậm lẫn nhau. Điều này xảy ra khi các biến nằm trên cùng một **cache line**: đơn vị dữ liệu mà CPU cache và giao thức coherence theo dõi. Khi một core ghi vào một biến, cache line chứa biến đó có thể phải chuyển quyền sở hữu giữa các core. Luồng còn lại dù ghi một biến khác trên cùng line cũng phải chờ hoặc nhận line mới. Hiện tượng này gọi là **false sharing** (chia sẻ giả).

False sharing thường khó nhận ra vì chương trình không có data race và mỗi luồng có thể thao tác trên một địa chỉ riêng. Nguyên nhân nằm ở cách phần cứng quản lý cache theo dòng, không phải ở việc hai luồng cùng ghi một biến logic. Căn chỉnh dữ liệu (*data alignment*), chèn khoảng đệm (*padding*) hoặc thay đổi cách bố trí dữ liệu có thể giảm tranh chấp, nhưng cũng làm tăng kích thước bộ nhớ và đôi khi ảnh hưởng locality.

Bài học thuộc chương **Phân cấp bộ nhớ** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối cache line, cache coherence, bộ nhớ đa lõi, atomic operation và bố trí dữ liệu để giải thích vì sao false sharing xuất hiện, cách nhận diện và cách xử lý có kiểm chứng.

Sau bài này, bạn có thể:

- Giải thích cache line và vì sao coherence thường hoạt động ở mức dòng cache.
- Phân biệt true sharing với false sharing.
- Mô tả cache-line ownership, invalidation và hiện tượng cache-line ping-pong.
- Nhận diện false sharing trong mảng, struct, bộ đếm và metadata dùng chung.
- Giải thích vai trò của alignment, padding và khoảng cách giữa các trường.
- Chọn bố trí dữ liệu phù hợp như per-thread counters, array of structures và structure of arrays.
- Hiểu vì sao atomic và memory ordering không tự loại bỏ false sharing.
- Đo và chẩn đoán bằng benchmark, profiler và công cụ phần cứng phù hợp.
- Đánh giá đánh đổi giữa tốc độ, footprint bộ nhớ và locality sau khi căn chỉnh.

## 1. Cache line là gì?

CPU cache lưu dữ liệu theo các khối có kích thước cố định gọi là **cache line**. Khi một lệnh đọc một byte hoặc một word, phần cứng thường nạp cả line chứa địa chỉ đó vào cache. Các lần truy cập tiếp theo tới dữ liệu gần đó có thể dùng line đã nạp.

### 1.1. Đơn vị truyền và coherence

Cache line là đơn vị quan trọng trong hai hoạt động:

- **Cache fill/eviction:** dữ liệu được nạp vào hoặc đẩy ra khỏi cache theo line.
- **Cache coherence:** các core phối hợp để không sử dụng những bản sao dữ liệu không nhất quán khi có ghi.

Kích thước line phụ thuộc kiến trúc CPU. 64 byte là giá trị phổ biến trên nhiều bộ xử lý hiện đại, nhưng không phải quy luật áp dụng cho mọi nền tảng. Một số kiến trúc hoặc cấp cache có thể có đặc điểm khác; khi tối ưu cần kiểm tra tài liệu phần cứng và thông tin hệ thống.

### 1.2. Ví dụ bố trí bộ nhớ

Giả sử cache line dài 64 byte và hai biến 8 byte nằm cạnh nhau:

```text
Một cache line (64 byte)
+---------------------------------------------------------------+
| counter_A (8 B) | counter_B (8 B) | dữ liệu khác ...          |
+---------------------------------------------------------------+
        ^                  ^
        |                  |
      Core 0             Core 1
       ghi A              ghi B
```

Hai biến khác địa chỉ nhưng thuộc cùng một line. Nếu hai core liên tục ghi vào hai biến này, quyền ghi đối với line có thể phải chuyển qua lại giữa các core.

### 1.3. Cache line không phải đơn vị của biến trong ngôn ngữ

Ngôn ngữ lập trình nhìn thấy biến, trường struct, phần tử mảng và địa chỉ. Phần cứng coherence thường theo dõi trạng thái ở mức cache line. Vì vậy, hai biến độc lập theo mô hình dữ liệu của chương trình vẫn có thể cạnh tranh cùng một line.

Điều này giải thích vì sao false sharing có thể xảy ra dù không có hai luồng truy cập cùng một biến.

## 2. Cache coherence và quyền ghi

Trong hệ thống đa lõi, mỗi core có thể giữ bản sao của một line trong cache riêng. Khi một core muốn ghi, giao thức coherence cần bảo đảm các bản sao khác không tiếp tục được dùng như dữ liệu hiện hành.

### 2.1. Trạng thái cache line

Các giao thức coherence thường dùng những trạng thái khái niệm như:

- **Modified:** line đã bị sửa trong cache này và có thể chưa được ghi về bộ nhớ.
- **Exclusive:** chỉ cache này giữ line ở trạng thái sạch.
- **Shared:** nhiều cache có thể cùng giữ bản sao sạch.
- **Invalid:** bản sao trong cache không còn hợp lệ.

Đây là các trạng thái thường được mô tả trong giao thức MESI. Một số CPU dùng biến thể như MOESI hoặc giao thức riêng, nên chi tiết triển khai có thể khác.

### 2.2. Khi một core ghi

Nếu Core 0 muốn ghi vào line đang được nhiều core giữ ở trạng thái Shared, nó cần quyền ghi độc quyền. Hệ thống coherence có thể gửi thông điệp invalidate tới các cache khác. Các bản sao bị đánh dấu Invalid; Core 0 sau đó có thể ghi line ở trạng thái phù hợp.

Nếu Core 1 tiếp tục cần ghi vào line đó, nó phải lấy quyền sở hữu về phía mình. Quá trình chuyển quyền có thể lặp lại liên tục.

### 2.3. Cache-line ping-pong

**Cache-line ping-pong** là cách mô tả hiện tượng một line liên tục chuyển quyền sở hữu hoặc dữ liệu giữa các core do các core ghi xen kẽ.

```mermaid
sequenceDiagram
    participant C0 as Core 0
    participant C1 as Core 1
    participant L as Cache line
    C0->>L: Lấy quyền ghi và cập nhật A
    L-->>C1: Bản sao cũ bị invalidate
    C1->>L: Yêu cầu quyền ghi để cập nhật B
    L-->>C0: Bản sao ở Core 0 bị invalidate
    C0->>L: Yêu cầu quyền ghi lại
    Note over C0,C1: Line luân phiên chuyển quyền sở hữu
```

Chi phí có thể gồm giao tiếp coherence, truyền line giữa cache, chờ quyền sở hữu và mất cơ hội thực thi các thao tác độc lập. Nếu line nằm ở cache của core khác, việc lấy quyền có thể tốn nhiều chu kỳ hơn một lần ghi vào line đang ở trạng thái phù hợp trong cache cục bộ.

## 3. True sharing và false sharing

Hai hiện tượng có thể cùng tạo ra coherence traffic nhưng nguyên nhân khác nhau.

### 3.1. True sharing

**True sharing** xảy ra khi nhiều core thực sự truy cập hoặc cập nhật cùng một biến logic hay cùng vùng dữ liệu được chia sẻ.

Ví dụ, nhiều worker cùng tăng một atomic counter:

```cpp
std::atomic<unsigned long long> total{0};

// Nhiều thread cùng cập nhật đúng một biến
total.fetch_add(1, std::memory_order_relaxed);
```

Các thao tác phải được phối hợp vì tất cả thread cùng cập nhật total. Căn chỉnh biến ra một cache line riêng không loại bỏ tranh chấp logic: mọi core vẫn cần cập nhật cùng một vị trí.

### 3.2. False sharing

**False sharing** xảy ra khi các core cập nhật những biến khác nhau nhưng các biến nằm trên cùng cache line. Chương trình không cần chia sẻ cùng một biến logic, nhưng phần cứng vẫn phải phối hợp quyền sở hữu cả line.

```text
True sharing:
  Core 0 ----+
             +---- [ shared_counter ]
  Core 1 ----+

False sharing:
  Core 0 -------- [ counter_A ] --+
                                  +-- cùng cache line
  Core 1 -------- [ counter_B ] --+
```

### 3.3. So sánh

| Đặc điểm | True sharing | False sharing |
| --- | --- | --- |
| Địa chỉ logic được cập nhật | Cùng biến/vùng dữ liệu | Các biến khác nhau |
| Cùng cache line | Thường có | Có, đây là điều kiện cốt lõi |
| Tranh chấp có thể loại bỏ bằng padding? | Không nếu vẫn cập nhật cùng biến | Thường có thể giảm |
| Hướng tối ưu | Giảm cập nhật chung, phân vùng hoặc gom kết quả | Tách dữ liệu theo cache line và căn chỉnh |

### 3.4. Đọc và ghi

Nhiều core chỉ đọc cùng một line sạch thường không tạo ping-pong do ghi. False sharing đáng chú ý nhất khi ít nhất hai core thường xuyên ghi vào các phần khác nhau của cùng line, hoặc một core ghi trong khi core khác liên tục đọc line đó.

Một lần ghi thưa thớt có thể không đáng kể. Tác động phụ thuộc tần suất ghi, số core, vị trí NUMA, giao thức coherence và thời gian đo.

## 4. False sharing xuất hiện ở đâu?

False sharing thường nằm trong những cấu trúc trông có vẻ độc lập.

### 4.1. Mảng các bộ đếm

Mảng các bộ đếm nhỏ thường được cấp phát liên tiếp:

```cpp
#include <atomic>
#include <cstdint>

std::atomic<std::uint64_t> counters[8];

// Thread i cập nhật counters[i]
```

Nếu mỗi phần tử chỉ chiếm 8 byte và line dài 64 byte, có thể có tới 8 bộ đếm trên cùng line. Nhiều thread cập nhật các phần tử khác nhau vẫn gây coherence traffic trên line đó.

### 4.2. Các trường trong một struct

```cpp
struct WorkerStats {
    std::uint64_t requests;
    std::uint64_t errors;
};
```

Nếu các thread khác nhau ghi vào requests và errors của các instance nằm gần nhau, hoặc các instance được đặt liên tiếp trong mảng, các trường có thể chia sẻ line.

### 4.3. Metadata và cờ trạng thái

Các cờ nhỏ như trạng thái worker, sequence number, queue index hoặc heartbeat counter có thể nằm cạnh nhau trong bộ nhớ. Nếu nhiều core cập nhật độc lập các trường này, false sharing có thể xuất hiện dù phần dữ liệu chính được phân vùng tốt.

### 4.4. Ring buffer và queue đa producer/consumer

Trong ring buffer, head và tail có thể được cập nhật bởi các nhóm thread khác nhau. Nếu chúng nằm cùng line, producer và consumer có thể làm line ping-pong. Một số implementation tách các chỉ số hoặc đặt padding giữa chúng.

Không phải mọi ring buffer đều bị false sharing; cần xem cách bố trí thực tế, số producer/consumer và tần suất cập nhật.

## 5. Căn chỉnh dữ liệu và padding

**Alignment** là yêu cầu hoặc lựa chọn đặt một đối tượng tại địa chỉ thỏa mãn bội số của một ranh giới byte. Compiler thường tự căn chỉnh trường theo ABI và yêu cầu kiểu dữ liệu, nhưng alignment mặc định có thể nhỏ hơn cache line.

### 5.1. Alignment mặc định

Một số kiểu có yêu cầu alignment tự nhiên, ví dụ std::uint64_t thường được căn theo 8 byte trên nhiều ABI. Điều đó không bảo đảm nó bắt đầu ở ranh giới cache line.

Một đối tượng căn 8 byte có thể bắt đầu tại offset 8, 16 hoặc 56 trong cache line. Hai đối tượng như vậy vẫn có thể chia sẻ cùng line.

### 5.2. Padding

**Padding** thêm byte không mang dữ liệu nghiệp vụ giữa các trường hoặc phần tử để chúng nằm trên các cache line khác nhau.

```text
Trước padding:
+---------------------------------------------------------------+
| counter_A | counter_B | counter_C | counter_D | ...            |
+---------------------------------------------------------------+

Sau padding (minh họa line 64 byte):
+-------------------------------+-------------------------------+
| counter_A | padding           | counter_B | padding           |
+-------------------------------+-------------------------------+
```

Padding làm tăng footprint bộ nhớ nhưng có thể giảm việc nhiều core tranh chấp cùng line.

### 5.3. Alignas trong C++

C++ cho phép yêu cầu alignment bằng alignas. Ví dụ dưới đây tách mỗi bộ đếm thành một đối tượng được căn theo kích thước destructive interference do implementation cung cấp:

```cpp
#include <atomic>
#include <cstdint>
#include <new>

struct alignas(std::hardware_destructive_interference_size) PaddedCounter {
    std::atomic<std::uint64_t> value{0};
};

PaddedCounter counters[8];
```

std::hardware_destructive_interference_size thuộc C++17 và được khai báo trong <new>. Đây là gợi ý từ implementation về khoảng cách có thể tránh destructive interference; giá trị và mức hỗ trợ phụ thuộc compiler/standard library. Không nên giả định nó luôn bằng 64 trên mọi nền tảng.

Nếu cần dùng giá trị cố định như 64 byte cho một môi trường đã xác định, hãy ghi rõ giả định phần cứng và kiểm tra layout. alignas(64) chỉ đúng với mục tiêu đã xác nhận; nó không phải cách portable để nhận diện kích thước line trên mọi CPU.

### 5.4. Alignment của phần tử mảng

Khi kiểu phần tử có alignment lớn, compiler cũng điều chỉnh kích thước đối tượng sao cho các phần tử liên tiếp trong mảng vẫn thỏa mãn alignment. Vì vậy, một mảng PaddedCounter có thể giữ mỗi phần tử ở khoảng cách phù hợp.

Tuy nhiên, cần xác minh sizeof, alignof và layout bằng compiler/ABI thực tế, đặc biệt khi dùng allocator, shared memory hoặc cấu trúc dữ liệu nhị phân.

### 5.5. Padding không tự giải quyết mọi tranh chấp

Nếu hai thread vẫn cập nhật cùng atomic counter, padding xung quanh counter không loại bỏ true sharing. Nếu các trường được căn chỉnh riêng nhưng cấu trúc được copy hoặc serialize với layout khác, lợi ích cũng có thể mất ở đường thực thi khác.

## 6. Tổ chức dữ liệu theo thread

Một cách giảm true sharing lẫn false sharing là để mỗi thread cập nhật trạng thái riêng, rồi gộp kết quả ở một thời điểm thích hợp.

### 6.1. Per-thread counters

Thay vì mọi thread cùng tăng một global counter, mỗi thread ghi bộ đếm cục bộ:

```cpp
#include <array>

// Giả sử PaddedCounter đã được định nghĩa như ở mục 5.3.
constexpr std::size_t worker_count = 8;
std::array<PaddedCounter, worker_count> counters;

// Worker i chỉ cập nhật counters[i].value
// Sau khi worker kết thúc, thread điều phối cộng các giá trị lại.
```

Cách này giảm cập nhật chung trong vòng lặp nóng. Nếu mỗi bộ đếm có padding phù hợp, nó cũng tránh việc các worker ghi vào các phần tử cùng cache line.

### 6.2. Gộp kết quả theo batch

Nếu cần tổng số request, mỗi worker có thể tăng biến cục bộ trong một batch rồi cộng vào tổng chung ít thường xuyên hơn. Cách này giảm số lần ghi vào biến chia sẻ, nhưng kết quả tổng có thể trễ cập nhật và cần cơ chế đồng bộ khi đọc.

### 6.3. Thread-local storage

Thread-local storage tạo một bản riêng của biến cho mỗi thread. Nó phù hợp với thống kê, scratch buffer hoặc trạng thái không cần chia sẻ ngay lập tức.

Thread-local không tự động bảo đảm mọi biến nằm trên cache line riêng. Các vùng TLS có thể được bố trí gần nhau trong cùng segment hoặc page; nếu các thread cập nhật những biến TLS khác nhau, false sharing vẫn phụ thuộc layout vật lý thực tế.

### 6.4. Phân vùng theo worker hoặc NUMA node

Với workload lớn, có thể chia dữ liệu theo worker hoặc NUMA node để mỗi nhóm truy cập phần dữ liệu cục bộ. Khi gộp kết quả, thực hiện ở giai đoạn ít nhạy latency hoặc theo cây reduction.

Phân vùng giúp giảm coherence traffic nhưng tăng chi phí tổng hợp, memory footprint và độ phức tạp quản lý.

## 7. Array of Structures và Structure of Arrays

Cách bố trí dữ liệu ảnh hưởng tới locality và khả năng các thread chạm vào cùng cache line.

### 7.1. Array of Structures (AoS)

AoS lưu nhiều trường của một đối tượng cạnh nhau:

```cpp
struct Particle {
    float x, y, z;
    float vx, vy, vz;
};

Particle particles[count];
```

AoS phù hợp khi một worker xử lý hầu hết trường của từng particle. Nhưng nếu thread khác nhau cập nhật các trường khác nhau của các particle gần nhau, cache line có thể bị chia sẻ.

### 7.2. Structure of Arrays (SoA)

SoA lưu riêng từng trường thành các mảng:

```cpp
struct Particles {
    std::vector<float> x, y, z;
    std::vector<float> vx, vy, vz;
};
```

SoA có thể cải thiện vectorization và sequential access nếu một kernel chỉ cần một số trường. Tuy nhiên, SoA không tự loại bỏ false sharing: hai thread vẫn có thể ghi vào các phần tử lân cận của cùng mảng và cùng line.

### 7.3. Chọn layout theo cách phân chia công việc

Hãy hỏi:

- Thread phân chia theo đối tượng, theo trường hay theo block dữ liệu?
- Mỗi thread ghi vào những địa chỉ nào?
- Các địa chỉ ghi của hai thread có thể nằm trong cùng cache line không?
- Có thể giao các block liên tục, kích thước phù hợp cho từng thread không?
- Dữ liệu có cần được đọc chung sau khi ghi không?

Phân vùng theo block có ranh giới được căn chỉnh thường dễ tránh false sharing hơn phân công xen kẽ từng phần tử.

## 8. False sharing và atomic operation

Atomic bảo đảm tính nguyên tử và thứ tự bộ nhớ theo memory order được chọn cho một đối tượng. Nó không thay đổi đơn vị coherence của cache.

### 8.1. Relaxed ordering vẫn cần coherence

```cpp
std::atomic<std::uint64_t> a{0};
std::atomic<std::uint64_t> b{0};

// Hai thread cập nhật hai atomic khác nhau
a.fetch_add(1, std::memory_order_relaxed);
b.fetch_add(1, std::memory_order_relaxed);
```

memory_order_relaxed không yêu cầu thứ tự đồng bộ hóa giữa các thao tác khác nhau, nhưng mỗi atomic vẫn phải có hành vi nguyên tử. Nếu a và b cùng cache line, coherence vẫn có thể khiến line chuyển qua lại.

### 8.2. Đổi memory order không phải cách sửa false sharing

Thay seq_cst bằng relaxed có thể giảm chi phí ordering trên một số kiến trúc và workload, nhưng không tách hai biến khỏi cùng cache line. Nếu nút thắt là line ownership, cần thay đổi bố trí hoặc cách phân vùng dữ liệu.

### 8.3. Không bỏ atomic nếu vẫn có truy cập đồng thời

Nếu nhiều thread đọc/ghi cùng biến không atomic mà không có synchronization phù hợp, chương trình có thể có data race và hành vi không xác định theo C++. Dùng biến thường để né chi phí atomic không phải giải pháp cho false sharing.

## 9. Ví dụ C++: bộ đếm bị false sharing

Ví dụ sau dùng hai atomic counter riêng. Hai thread chỉ ghi một counter của mình, nên không có data race giữa hai biến; tuy nhiên, compiler có thể đặt chúng trên cùng cache line.

### 9.1. Phiên bản có nguy cơ false sharing

```cpp
#include <atomic>
#include <cstdint>
#include <thread>

struct Counters {
    std::atomic<std::uint64_t> left{0};
    std::atomic<std::uint64_t> right{0};
};

int main() {
    Counters counters;
    constexpr std::uint64_t iterations = 100000000;

    std::thread t1([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            counters.left.fetch_add(1, std::memory_order_relaxed);
    });

    std::thread t2([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            counters.right.fetch_add(1, std::memory_order_relaxed);
    });

    t1.join();
    t2.join();
}
```

Kích thước và offset của hai atomic phụ thuộc ABI, compiler và alignment của kiểu. Nếu chúng cùng line, hai thread có thể tạo coherence traffic lớn. Ví dụ này chỉ minh họa nguy cơ; cần kiểm tra layout và đo trên máy mục tiêu trước khi kết luận.

### 9.2. Phiên bản tách cache line

```cpp
#include <atomic>
#include <cstdint>
#include <new>
#include <thread>

struct alignas(std::hardware_destructive_interference_size) Counter {
    std::atomic<std::uint64_t> value{0};
};

int main() {
    Counter left;
    Counter right;
    constexpr std::uint64_t iterations = 100000000;

    std::thread t1([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            left.value.fetch_add(1, std::memory_order_relaxed);
    });

    std::thread t2([&] {
        for (std::uint64_t i = 0; i < iterations; ++i)
            right.value.fetch_add(1, std::memory_order_relaxed);
    });

    t1.join();
    t2.join();
}
```

Phiên bản này yêu cầu mỗi Counter được căn theo destructive interference size mà implementation cung cấp. Nó có thể giảm false sharing nếu hai đối tượng thực sự được đặt ở các line khác nhau. Khi chạy benchmark, vẫn cần xác minh địa chỉ và kích thước đối tượng.

### 9.3. Tối ưu mạnh hơn: bộ đếm cục bộ

Nếu có nhiều thao tác tăng counter, có thể để mỗi worker dùng bộ đếm không chia sẻ rồi tổng hợp sau khi join. Cách này giảm cả true sharing lẫn false sharing trong vòng lặp nóng; chi phí gộp kết quả thường nhỏ hơn việc đồng bộ một global counter ở mỗi lần tăng.

## 10. Đo và chẩn đoán false sharing

Không nên thêm padding chỉ vì thấy struct có nhiều trường nhỏ. Trước tiên cần xác định workload thực sự bị coherence contention và vị trí dữ liệu gây ra.

### 10.1. Dấu hiệu gợi ý

- Throughput giảm mạnh khi tăng số thread dù mỗi thread xử lý phần dữ liệu riêng.
- CPU utilization cao nhưng số công việc hoàn tất không tăng tương ứng.
- Hiệu năng cải thiện khi giảm số worker hoặc pin worker lên các core khác nhau.
- Nhiều cache-to-cache transfer hoặc HITM event ở một số địa chỉ.
- Padding hoặc per-thread counters cải thiện rõ rệt trong benchmark có kiểm soát.

Các dấu hiệu này chỉ gợi ý; lock contention, memory bandwidth, NUMA remote access và atomic hotspot cũng có thể tạo biểu hiện tương tự.

### 10.2. Kiểm tra layout

Có thể in địa chỉ các trường, xem sizeof và alignof, hoặc dùng công cụ phân tích layout như pahole với binary có debug information.

```cpp
#include <cstdio>
#include <cstddef>
#include <cstdint>

struct Sample {
    std::uint64_t first;
    std::uint64_t second;
};

int main() {
    std::printf("sizeof=%zu alignof=%zu\n",
                sizeof(Sample), alignof(Sample));
    std::printf("first=%zu second=%zu\n",
                offsetof(Sample, first), offsetof(Sample, second));
}
```

Offset cho biết vị trí trường bên trong struct; để biết hai biến có cùng cache line hay không, còn cần địa chỉ thực tế và kích thước line của CPU.

### 10.3. Linux perf c2c

Trên hệ thống Linux có hỗ trợ phần cứng và kernel phù hợp, perf c2c có thể giúp phân tích cache-to-cache sharing và các địa chỉ có HITM traffic:

```bash
# Thu thập cache-to-cache samples khi chạy workload
perf c2c record -g -- ./workload

# Xem báo cáo
perf c2c report --stdio
```

Khả năng thu thập và cách diễn giải phụ thuộc CPU PMU, kernel, quyền truy cập và cấu hình perf. HITM hoặc cache-to-cache traffic không tự động chứng minh false sharing; cần ánh xạ địa chỉ về trường dữ liệu và xác nhận các thread ghi vào các biến khác nhau trên cùng line.

### 10.4. Các metric tổng quát

```bash
# Một số bộ đếm cache tổng quát; sự kiện có sẵn tùy CPU
perf stat -e cache-references,cache-misses -- ./workload
```

Cache miss tổng quát không đủ để xác định false sharing. Kết hợp với profile, địa chỉ nóng, cache-to-cache event, số thread và cách bố trí dữ liệu.

## 11. Benchmark trước và sau tối ưu

Một thay đổi alignment chỉ có giá trị nếu cải thiện workload thực tế mà không tạo tác động phụ không chấp nhận được.

### 11.1. Thiết kế phép đo

1. Tạo workload đa luồng ổn định, trong đó mỗi thread ghi dữ liệu riêng.
2. Đo phiên bản ban đầu với số thread tăng dần.
3. Ghi throughput, latency, CPU time và metric coherence phù hợp.
4. Xác định các địa chỉ hoặc trường có khả năng chia sẻ line.
5. Thử một thay đổi: padding, per-thread counters hoặc block partitioning.
6. Giữ nguyên compiler flags, CPU affinity, input, thời gian warm-up và số lần lặp.
7. Đo lại và so sánh cả tốc độ lẫn memory footprint.

### 11.2. Kết quả minh họa

| Số worker | Bộ đếm liền nhau | Bộ đếm đã padding |
| ---: | ---: | ---: |
| 1 | 100 M updates/s | 98 M updates/s |
| 2 | 72 M updates/s | 185 M updates/s |
| 4 | 41 M updates/s | 350 M updates/s |
| 8 | 28 M updates/s | 610 M updates/s |

Các con số trên hoàn toàn giả định để minh họa xu hướng. Trong benchmark thật, kết quả có thể khác do CPU, SMT, NUMA, compiler, atomic implementation và memory bandwidth. Không nên dùng bảng này làm kỳ vọng hiệu năng.

### 11.3. Kiểm tra đánh đổi

Padding có thể:

- Tăng footprint của mảng và áp lực lên cache capacity.
- Làm tăng memory bandwidth khi quét dữ liệu.
- Tạo khoảng trống không cần thiết nếu workload không có ghi đồng thời.
- Làm giảm locality nếu các trường thường được đọc cùng nhau.

Nếu số lượng đối tượng rất lớn, padding mọi phần tử có thể tốn hàng chục hoặc hàng trăm MB. Có thể chỉ padding metadata nóng hoặc tách các trường được ghi bởi thread khác nhau.

## 12. Các chiến lược giảm false sharing

Chọn giải pháp dựa trên nơi phát sinh coherence traffic:

| Chiến lược | Khi phù hợp | Đánh đổi |
| --- | --- | --- |
| Padding/alignment | Các biến độc lập bị ghi thường xuyên nằm cùng line | Tăng footprint |
| Per-thread counters | Thống kê hoặc accumulator có thể tổng hợp sau | Kết quả toàn cục cập nhật trễ |
| Per-core/per-NUMA sharding | Nhiều worker cập nhật trạng thái phân vùng | Cần gộp hoặc đồng bộ khi đọc |
| Block partitioning | Mỗi thread xử lý vùng liên tục | Phân phối công việc phức tạp hơn |
| SoA/AoS redesign | Trường dữ liệu được truy cập theo mẫu khác nhau | Có thể làm đường truy cập khác kém hiệu quả |
| Batch updates | Có thể gom nhiều lần cập nhật | Tăng độ trễ cập nhật và yêu cầu buffer |
| Read-mostly snapshot | Nhiều reader, ít writer | Cần cơ chế publish/versioning phù hợp |

### 12.1. Giữ dữ liệu ghi riêng biệt

Nếu hai thread có thể sở hữu hai vùng dữ liệu riêng, đặt ranh giới vùng theo cache line để tránh hai worker ghi vào hai đầu của cùng một line. Điều này đặc biệt quan trọng khi chia block đầu/cuối của mảng.

### 12.2. Gộp cập nhật

Nếu một counter chung được cập nhật hàng triệu lần, mỗi worker có thể tăng counter cục bộ rồi gộp định kỳ. Cách này chuyển nhiều thao tác coherence thành một số lần tổng hợp ít hơn.

### 12.3. Tách hot fields khỏi cold fields

Các trường được ghi liên tục nên được tách khỏi metadata ít thay đổi hoặc chỉ đọc. Điều này có thể giảm việc một writer làm invalidation line mà nhiều reader đang sử dụng.

## 13. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “False sharing nghĩa là hai thread ghi cùng biến.” | Đó là true sharing; false sharing là ghi các biến khác nhau trên cùng cache line. |
| “Khác địa chỉ thì không thể tranh chấp cache.” | Coherence thường theo cache line, không theo từng biến. |
| “Mọi cache line đều dài 64 byte.” | 64 byte phổ biến nhưng kích thước phụ thuộc kiến trúc; cần kiểm tra nền tảng. |
| “Atomic loại bỏ false sharing.” | Atomic bảo đảm tính nguyên tử; nhiều atomic khác nhau vẫn có thể chung line. |
| “Dùng memory_order_relaxed là hết ping-pong.” | Nó giảm yêu cầu ordering, không thay đổi cache-line ownership. |
| “Padding luôn làm chương trình nhanh hơn.” | Padding tăng memory footprint và có thể làm locality hoặc cache capacity xấu đi. |
| “Cache miss cao chứng minh false sharing.” | Cần thêm bằng chứng cache-to-cache/HITM và ánh xạ địa chỉ tới các trường được thread khác nhau ghi. |
| “Thread-local luôn có cache line riêng.” | Vị trí TLS vẫn phụ thuộc cách linker, runtime và hệ thống bố trí bộ nhớ. |
| “False sharing là data race.” | False sharing có thể xảy ra trong chương trình hoàn toàn không có data race. |
| “Tách biến trong source code là đủ.” | Cần kiểm tra layout, alignment, allocator và địa chỉ thực tế. |
| “SoA tự động tránh false sharing.” | Các phần tử lân cận trong cùng mảng SoA vẫn có thể nằm chung line. |
| “Một benchmark một thread đủ để phát hiện.” | False sharing cần các core/thread truy cập đồng thời vào những vùng có liên quan. |

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Cache line là gì?

**Trả lời:** Là khối dữ liệu mà CPU cache nạp, lưu và thường theo dõi coherence như một đơn vị.

**Câu 2.** False sharing xảy ra khi nào?

**Trả lời:** Khi các core ghi vào những biến khác nhau trên cùng cache line, khiến coherence phải phối hợp quyền sở hữu line.

**Câu 3.** Phân biệt true sharing và false sharing.

**Trả lời:** True sharing là nhiều thread truy cập cùng biến logic; false sharing là các thread truy cập biến khác nhau nhưng cùng line.

**Câu 4.** Cache-line ping-pong là gì?

**Trả lời:** Là việc một line liên tục chuyển quyền sở hữu hoặc dữ liệu giữa các core do các core ghi xen kẽ.

**Câu 5.** Vì sao alignas(64) không phải giải pháp portable tuyệt đối?

**Trả lời:** Kích thước cache line/destructive interference phụ thuộc kiến trúc; 64 byte chỉ là giả định phổ biến, không đúng cho mọi nền tảng.

**Câu 6.** std::hardware_destructive_interference_size có ý nghĩa gì?

**Trả lời:** Đây là giá trị gợi ý của implementation trong C++17 về khoảng cách có thể tránh destructive interference, được khai báo trong <new>.

**Câu 7.** Vì sao memory_order_relaxed không tự sửa false sharing?

**Trả lời:** Vì nó nới yêu cầu ordering nhưng các atomic vẫn cần coherence; nếu cùng cache line, quyền ghi vẫn có thể chuyển giữa core.

**Câu 8.** Per-thread counter giúp giảm tranh chấp như thế nào?

**Trả lời:** Mỗi thread ghi vào bộ đếm riêng và chỉ gộp kết quả sau đó, giảm số lần nhiều core cập nhật cùng dữ liệu.

**Câu 9.** perf c2c có thể giúp điều tra điều gì?

**Trả lời:** Nó có thể chỉ ra cache-to-cache traffic và địa chỉ có HITM; cần ánh xạ địa chỉ về trường dữ liệu để xác nhận false sharing.

**Câu 10.** Vì sao phải benchmark lại sau khi padding?

**Trả lời:** Padding có thể giảm coherence contention nhưng tăng footprint và ảnh hưởng locality; chỉ phép đo trên workload mục tiêu mới xác nhận lợi ích tổng thể.

## Ghi nhớ

Cache coherence thường phối hợp dữ liệu theo cache line. Khi hai core ghi vào các biến khác nhau trên cùng line, quyền sở hữu line có thể chuyển qua lại và tạo false sharing. True sharing xảy ra khi nhiều core thực sự cập nhật cùng biến; padding không loại bỏ được tranh chấp logic đó.

Alignment và padding có thể tách các trường nóng, nhưng cần dựa trên kích thước line/destructive interference của nền tảng và xác minh layout thực tế. Per-thread counters, sharding, block partitioning và batch updates thường giảm cập nhật chia sẻ. Atomic và memory ordering không tự loại bỏ false sharing. Hãy dùng profile và cache-to-cache evidence để tìm đúng địa chỉ, benchmark trước/sau trong điều kiện ổn định, rồi cân nhắc throughput cùng memory footprint và locality.
