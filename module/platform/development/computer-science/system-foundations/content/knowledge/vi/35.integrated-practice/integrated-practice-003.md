# So sánh truy cập bộ nhớ tuần tự, ngẫu nhiên và ảnh hưởng của cache

Hai chương trình có thể đọc cùng một lượng dữ liệu nhưng mất thời gian rất khác nhau. Một chương trình duyệt mảng từ đầu đến cuối thường tận dụng được cache line và khả năng nạp trước của CPU. Một chương trình truy cập các phần tử rải rác có thể phải chờ nhiều lần lấy dữ liệu từ tầng bộ nhớ chậm hơn. Sự khác biệt này đến từ **mẫu truy cập bộ nhớ** (*memory access pattern*) và cách mẫu đó tương tác với cache, TLB và RAM.

Bài thực hành này so sánh truy cập **tuần tự** (*sequential access*) với truy cập **ngẫu nhiên** (*random access*), quan sát ảnh hưởng của kích thước tập dữ liệu và sử dụng bộ đếm hiệu năng để kiểm tra giả thuyết. Người học sẽ tự chạy benchmark trên Linux, ghi lại kết quả và giải thích vì sao thông lượng, độ trễ và cache miss thay đổi theo mẫu truy cập.

Bài thuộc chương **Thực hành tích hợp** trong lộ trình nền tảng hệ thống máy tính. Mục tiêu là kết nối phân cấp bộ nhớ, tính cục bộ theo thời gian/không gian, cache line, working set, TLB và phương pháp đo hiệu năng vào một thí nghiệm có thể lặp lại.

## 1. Mục tiêu và chuẩn bị

Sau khi hoàn thành, người học có thể:

- Phân biệt truy cập bộ nhớ tuần tự, truy cập ngẫu nhiên và truy cập có bước nhảy (*stride*).
- Giải thích vai trò của cache line, cache hit, cache miss và hardware prefetcher.
- Dự đoán ảnh hưởng khi working set nhỏ hơn hoặc lớn hơn các tầng cache.
- Đo thời gian truy cập và thông lượng bằng đồng hồ đơn điệu.
- Dùng perf stat hoặc công cụ tương đương để quan sát cache miss và TLB miss.
- Nhận biết các yếu tố làm sai lệch benchmark như tối ưu hóa compiler, warm-up, phân trang, CPU frequency, NUMA và tiến trình khác tranh chấp tài nguyên.

**Môi trường khuyến nghị:** Linux trên máy thật hoặc máy ảo có compiler C (GCC hoặc Clang). Các lệnh perf, lscpu, taskset và numactl có thể cần cài riêng hoặc quyền truy cập bộ đếm phần cứng. Trên Windows, có thể dùng WSL2 cho phần biên dịch và quan sát cơ bản; quyền truy cập performance counter và đặc tính cache có thể khác máy Linux chạy trực tiếp.

Chỉ chạy benchmark trên máy bạn được phép sử dụng. Chương trình cấp phát bộ nhớ theo kích thước yêu cầu; bắt đầu với tập dữ liệu nhỏ nếu máy có ít RAM. Không dùng các kích thước lớn tới mức gây swap hoặc ảnh hưởng dịch vụ đang chạy.

## 2. Ôn lại phân cấp bộ nhớ và cache

CPU có thể truy cập dữ liệu từ nhiều tầng:

~~~mermaid
flowchart TB
    CPU["CPU và thanh ghi"]
    L1["Cache L1"]
    L2["Cache L2"]
    L3["Cache L3 / LLC"]
    RAM["RAM"]
    STORAGE["SSD / lưu trữ"]
    CPU --> L1 --> L2 --> L3 --> RAM
    RAM -.->|"Paging / file I/O qua hệ điều hành"| STORAGE
~~~

Thanh ghi và cache gần CPU có độ trễ thấp, nhưng dung lượng nhỏ. RAM có dung lượng lớn hơn nhưng thường có độ trễ cao hơn cache. SSD và lưu trữ bền vững có dung lượng lớn, nhưng không phải tầng mà CPU đọc trực tiếp như cache hoặc RAM trong mỗi lệnh load.

Cache lưu bản sao các khối dữ liệu từ tầng thấp hơn. Khi CPU cần một địa chỉ:

- **Cache hit:** dữ liệu cần thiết có trong tầng cache đang kiểm tra.
- **Cache miss:** dữ liệu không có ở tầng đó; hệ thống phải tìm ở tầng tiếp theo hoặc RAM.
- **Cache line:** đơn vị dữ liệu cache thường nạp, lưu và trao đổi giữa các tầng cache.
- **LLC (Last-Level Cache):** tầng cache cuối trước khi phải truy cập RAM trong mô hình phổ biến; thường là L3, nhưng thiết kế CPU có thể khác.

Nhiều CPU hiện đại dùng cache line 64 byte, nhưng kích thước chính xác phụ thuộc kiến trúc. Cache cũng được tổ chức theo set và way; tổng dung lượng không phải lúc nào cũng phản ánh đầy đủ khả năng giữ mọi tập dữ liệu vì còn có xung đột ánh xạ và cache dùng chung.

## 3. Truy cập tuần tự và ngẫu nhiên khác nhau ra sao?

### Truy cập tuần tự

Truy cập tuần tự đọc các phần tử theo thứ tự địa chỉ tăng dần hoặc giảm dần. Ví dụ:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += data[i];
}
~~~

Các phần tử liền kề thường nằm trong cùng cache line hoặc các line kế tiếp. Khi CPU nạp một line, những phần tử lân cận có thể đã sẵn sàng cho các lần đọc tiếp theo. Hardware prefetcher cũng có thể nhận ra mẫu tuần tự và nạp trước các line kế tiếp.

Truy cập tuần tự thường tận dụng **spatial locality** tốt và có thể đạt thông lượng bộ nhớ cao. Tuy nhiên, nó vẫn có thể bị giới hạn bởi băng thông RAM nếu tập dữ liệu quá lớn hoặc bởi cache miss nếu working set không vừa tầng cache đang xét.

### Truy cập ngẫu nhiên

Truy cập ngẫu nhiên chọn địa chỉ theo thứ tự khó dự đoán, ví dụ đọc các phần tử theo một hoán vị của chỉ số mảng:

~~~c
for (size_t i = 0; i < n; ++i) {
    sum += data[index[i]];
}
~~~

Nếu các phần tử nằm rải rác trên nhiều cache line, mỗi lần truy cập có thể phải lấy một line khác. Prefetcher khó dự đoán địa chỉ tiếp theo hơn, và một lần nạp line có thể chỉ sử dụng một phần nhỏ dữ liệu được đưa vào cache.

Truy cập ngẫu nhiên có thể có **spatial locality** kém. Nếu tập dữ liệu nhỏ và được truy cập lặp lại, temporal locality vẫn có thể tốt: các line đã dùng có thể còn trong cache. Vì vậy, random access không mặc nhiên luôn chậm; kết quả phụ thuộc kích thước working set, thứ tự truy cập, cache và TLB.

### Truy cập theo stride

Stride là khoảng cách giữa các địa chỉ truy cập liên tiếp. Duyệt từng phần tử có stride bằng kích thước phần tử; truy cập mỗi phần tử thứ 8 có stride lớn hơn. Khi stride vượt quá kích thước cache line, nhiều byte được nạp có thể không được dùng.

| Mẫu truy cập | Ví dụ | Đặc điểm locality |
|---|---|---|
| Tuần tự | data[0], data[1], data[2]... | Spatial locality thường tốt |
| Stride nhỏ | data[0], data[2], data[4]... | Có thể dùng một phần cache line |
| Stride lớn | data[0], data[64], data[128]... | Có thể chạm line mới ở mỗi lần đọc |
| Ngẫu nhiên | data[index[i]] với index đã xáo trộn | Khó dự đoán; line và trang có thể phân tán |
| Lặp lại một vùng nhỏ | Quét lại cùng một mảng nhỏ | Có thể tận dụng temporal locality |

~~~mermaid
flowchart LR
    subgraph SEQ["Tuần tự"]
        S1["Line 0"] --> S2["Line 1"] --> S3["Line 2"] --> S4["Line 3"]
    end
    subgraph RANDOM["Ngẫu nhiên"]
        R1["Line 7"] --> R2["Line 2"] --> R3["Line 19"] --> R4["Line 4"]
    end
~~~

Sơ đồ mô tả thứ tự line được truy cập, không mô tả vị trí vật lý của cache.

## 4. Working set và kích thước cache

**Working set** là tập dữ liệu được chương trình sử dụng trong một giai đoạn. Khi working set phù hợp với cache hữu dụng, dữ liệu có cơ hội được tái sử dụng mà không phải lấy lại từ RAM. Khi working set lớn hơn cache, line có thể bị thay thế trước lần dùng tiếp theo.

~~~mermaid
flowchart TD
    W["Working set đang hoạt động"] --> FIT{"Có phù hợp với cache hữu dụng?"}
    FIT -->|"Tương đối phù hợp"| HIT["Nhiều line nóng có thể được giữ lại"]
    FIT -->|"Vượt quá nhiều"| MISS["Line bị thay thế thường xuyên"]
    HIT --> FAST["Tăng cơ hội cache hit"]
    MISS --> SLOW["Tăng truy cập tầng cache thấp hơn hoặc RAM"]
~~~

Đây là mô hình suy luận, không phải ranh giới cứng. Cache có nhiều cấp, được chia sẻ giữa các lõi hoặc bị ảnh hưởng bởi tiến trình khác. Một working set nhỏ hơn tổng dung lượng cache vẫn có thể miss nhiều do xung đột set, associativity, cache line bị chia sẻ hoặc dữ liệu khác chiếm chỗ.

Khi chạy thí nghiệm, hãy thử nhiều kích thước dữ liệu:

- Nhỏ hơn L1 hoặc gần L1.
- Lớn hơn L1 nhưng có thể nằm trong L2.
- Lớn hơn L2 nhưng có thể nằm trong LLC.
- Lớn hơn LLC để buộc phần lớn dữ liệu phải lấy từ RAM trong một lần quét.

Dung lượng L1/L2/L3 khác nhau giữa CPU. Không nên gán một con số cố định cho mọi máy; hãy đọc thông tin cache trên máy thực hành.

## 5. Thiết kế thí nghiệm công bằng

Để so sánh hai mẫu truy cập, cần giữ các yếu tố khác càng giống nhau càng tốt:

1. Dùng cùng mảng dữ liệu và cùng số lần đọc.
2. Tạo thứ tự ngẫu nhiên trước khi bắt đầu đo; không tính thời gian tạo số ngẫu nhiên vào vòng lặp truy cập.
3. Đo bằng đồng hồ đơn điệu, không dùng đồng hồ lịch có thể bị chỉnh giờ.
4. Thực hiện warm-up để làm nóng đường thực thi và cache trước khi đo; trong chương trình mẫu, các trang của hai mảng đã được chạm tới ở bước khởi tạo.
5. Chạy nhiều lượt và so sánh median hoặc phân bố, không chỉ một kết quả.
6. Dùng cùng compiler flags và cùng cấu hình CPU khi so sánh.
7. Ghi rõ kích thước mảng, số lượt, CPU, cache và môi trường chạy.

Một benchmark tuần tự có thể được compiler vectorize, trong khi truy cập ngẫu nhiên qua chỉ số có thể khó vectorize hơn. Đây là một phần khác biệt hiệu năng thực tế, nhưng nếu muốn cô lập latency bộ nhớ, có thể thiết kế thêm phép đo pointer-chasing phụ thuộc địa chỉ. Bài này trước tiên so sánh hai mẫu truy cập mảng ở cấp ứng dụng.

## 6. Chương trình C benchmark tuần tự và ngẫu nhiên

Chương trình dưới đây cấp phát một mảng dữ liệu và một mảng chỉ số. Nó tạo một hoán vị ngẫu nhiên của các chỉ số **trước khi đo**, sau đó đo hai vòng lặp đọc cùng số phần tử:

- sequential: đọc data[0] tới data[n-1].
- random: đọc data[index[0]] tới data[index[n-1]].

Checksum được in ra để kết quả vòng lặp có thể quan sát và compiler không loại bỏ toàn bộ phép đọc. Thời gian tạo mảng, xáo trộn chỉ số và warm-up không nằm trong thời gian đo.

Tạo tệp memory_access.c:

~~~c
#define _POSIX_C_SOURCE 200809L
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

static double monotonic_seconds(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts) != 0) {
        perror("clock_gettime");
        exit(EXIT_FAILURE);
    }
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

static uint64_t next_random(uint64_t *state) {
    uint64_t x = *state;
    x ^= x >> 12;
    x ^= x << 25;
    x ^= x >> 27;
    *state = x;
    return x * UINT64_C(2685821657736338717);
}

static void shuffle(uint32_t *index, size_t n, uint64_t seed) {
    uint64_t state = seed ? seed : UINT64_C(1);
    for (size_t i = n; i > 1; --i) {
        size_t j = (size_t)(next_random(&state) % i);
        uint32_t tmp = index[i - 1];
        index[i - 1] = index[j];
        index[j] = tmp;
    }
}

static uint64_t scan_sequential(const uint64_t *data, size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; ++i)
        sum += data[i];
    return sum;
}

static uint64_t scan_random(const uint64_t *data,
                            const uint32_t *index,
                            size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; ++i)
        sum += data[index[i]];
    return sum;
}

static void report(const char *name, double elapsed,
                   size_t n, uint64_t checksum) {
    double ns_per_access = elapsed * 1e9 / (double)n;
    double data_gb_per_s =
        ((double)n * (double)sizeof(uint64_t)) / elapsed / 1e9;

    printf("%-10s time=%8.4f s  ns/access=%8.2f  "
           "data-only=%8.3f GB/s  checksum=%" PRIu64 "\n",
           name, elapsed, ns_per_access, data_gb_per_s, checksum);
}

int main(int argc, char **argv) {
    size_t n = (size_t)1 << 24; /* 16M phần tử: 128 MiB dữ liệu */
    if (argc > 1) {
        char *end = NULL;
        unsigned long long parsed = strtoull(argv[1], &end, 10);
        if (!end || *end != '\0' || parsed < 1 ||
            parsed > UINT32_MAX) {
            fprintf(stderr, "Usage: %s [element_count <= %u]\n",
                    argv[0], UINT32_MAX);
            return EXIT_FAILURE;
        }
        n = (size_t)parsed;
    }

    if (n > SIZE_MAX / sizeof(uint64_t) ||
        n > SIZE_MAX / sizeof(uint32_t)) {
        fprintf(stderr, "Requested allocation is too large\n");
        return EXIT_FAILURE;
    }

    uint64_t *data = malloc(n * sizeof(*data));
    uint32_t *index = malloc(n * sizeof(*index));
    if (!data || !index) {
        perror("malloc");
        free(data);
        free(index);
        return EXIT_FAILURE;
    }

    for (size_t i = 0; i < n; ++i) {
        data[i] = (uint64_t)i + UINT64_C(1);
        index[i] = (uint32_t)i;
    }
    shuffle(index, n, UINT64_C(0x123456789abcdef));

    size_t data_bytes = n * sizeof(*data);
    size_t index_bytes = n * sizeof(*index);
    printf("elements=%zu  data=%.2f MiB  index=%.2f MiB\n",
           n, (double)data_bytes / (1024.0 * 1024.0),
           (double)index_bytes / (1024.0 * 1024.0));

    /* Warm-up: không tính vào thời gian đo. */
    volatile uint64_t warmup =
        scan_sequential(data, n) ^ scan_random(data, index, n);
    (void)warmup;

    for (int repeat = 0; repeat < 5; ++repeat) {
        double start, elapsed;
        uint64_t checksum;

        if ((repeat & 1) == 0) {
            start = monotonic_seconds();
            checksum = scan_sequential(data, n);
            elapsed = monotonic_seconds() - start;
            report("sequential", elapsed, n, checksum);

            start = monotonic_seconds();
            checksum = scan_random(data, index, n);
            elapsed = monotonic_seconds() - start;
            report("random", elapsed, n, checksum);
        } else {
            start = monotonic_seconds();
            checksum = scan_random(data, index, n);
            elapsed = monotonic_seconds() - start;
            report("random", elapsed, n, checksum);

            start = monotonic_seconds();
            checksum = scan_sequential(data, n);
            elapsed = monotonic_seconds() - start;
            report("sequential", elapsed, n, checksum);
        }
    }

    free(index);
    free(data);
    return EXIT_SUCCESS;
}
~~~

Biên dịch:

~~~bash
gcc -O2 -std=c11 -Wall -Wextra memory_access.c -o memory_access
~~~

Chạy với kích thước mặc định:

~~~bash
./memory_access
~~~

Hoặc chỉ định số phần tử:

~~~bash
./memory_access 1048576
~~~

Với mặc định \(2^{24}\) phần tử, mảng data chiếm 128 MiB và mảng index chiếm 64 MiB. Tổng bộ nhớ cấp phát xấp xỉ 192 MiB, chưa tính overhead allocator và chương trình. Nếu máy không đủ RAM, hãy dùng kích thước nhỏ hơn.

### Đọc kết quả

- **time:** thời gian của một lượt quét.
- **ns/access:** thời gian trung bình trên mỗi lần đọc phần tử theo phép chia elapsed time cho số truy cập. Đây không phải latency của một lệnh load riêng lẻ vì CPU có thể thực hiện nhiều truy cập chồng lấp.
- **data-only GB/s:** thông lượng hiệu dụng tính theo số byte của mảng data; với lượt random, chỉ số này **không tính** luồng đọc mảng index.
- **checksum:** tổng các giá trị đọc được. Hai mẫu có cùng checksum vì chúng duyệt cùng tập chỉ số.

Chương trình luân phiên thứ tự chạy để giảm thiên lệch do luôn đo một mẫu trước mẫu kia. Tuy vậy, benchmark vẫn chịu ảnh hưởng của nhiệt độ CPU, turbo frequency, scheduler, cache dùng chung và tiến trình khác. Hãy chạy nhiều lần và so sánh median.

## 7. Thí nghiệm 1 — Thay đổi kích thước working set

Chạy cùng chương trình với các kích thước khác nhau. Ví dụ:

~~~bash
./memory_access 1024
./memory_access 8192
./memory_access 32768
./memory_access 262144
./memory_access 1048576
./memory_access 16777216
~~~

Với phần tử 8 byte, dung lượng data tương ứng khoảng 8 KiB, 64 KiB, 256 KiB, 2 MiB, 8 MiB và 128 MiB. Mảng chỉ số chiếm thêm một nửa dung lượng data.

Ghi lại median thời gian hoặc median ns/access của từng mẫu:

| Số phần tử | Dung lượng data | Sequential ns/access | Random ns/access | Ghi chú cache |
|---:|---:|---:|---:|---|
| 1.024 | 8 KiB | | | |
| 8.192 | 64 KiB | | | |
| 32.768 | 256 KiB | | | |
| 262.144 | 2 MiB | | | |
| 1.048.576 | 8 MiB | | | |
| 16.777.216 | 128 MiB | | | |

Không gán trước rằng một kích thước chắc chắn nằm trong L1, L2 hay L3. Dung lượng cache khác nhau theo CPU; hơn nữa, index cũng chiếm cache và working set tổng lớn hơn riêng mảng data. Hãy xem thông tin cache của máy trước khi diễn giải.

### Câu hỏi phân tích

1. Ở kích thước nhỏ, chênh lệch giữa sequential và random có lớn không? Vì sao?
2. Khi tăng kích thước, ở điểm nào ns/access bắt đầu tăng rõ?
3. Mẫu tuần tự có đạt thông lượng cao hơn mẫu ngẫu nhiên không? Dữ liệu đo có ổn định qua các lượt?
4. Vì sao index cũng cần được tính vào working set?
5. Nếu working set vượt LLC, dữ liệu có nhất thiết miss cache ở mọi lần đọc không?

## 8. Thí nghiệm 2 — Quan sát cache miss bằng perf

Nếu Linux có perf, chạy:

~~~bash
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./memory_access 1048576
~~~

Sau đó thử với tập dữ liệu lớn hơn:

~~~bash
perf stat -e cycles,instructions,cache-references,cache-misses \
  ./memory_access 16777216
~~~

Các sự kiện cache-references và cache-misses là bộ đếm tổng quát, cách ánh xạ sang sự kiện phần cứng phụ thuộc CPU và kernel. Không nên coi chúng là phép đo chính xác riêng cho L1, L2 hay LLC. Có thể xem các sự kiện được hỗ trợ bằng:

~~~bash
perf list
~~~

Một số hệ thống giới hạn quyền truy cập performance counter qua perf_event_paranoid hoặc chính sách quản trị. Nếu gặp lỗi quyền, không tự thay đổi cấu hình bảo mật trên máy dùng chung; hãy dùng máy lab hoặc nhờ quản trị viên cấp quyền phù hợp.

### Các chỉ số cần hiểu

- **cycles:** số chu kỳ CPU được đếm trong phạm vi sự kiện.
- **instructions:** số lệnh được retired hoặc đếm theo định nghĩa sự kiện.
- **cache-references/cache-misses:** số tham chiếu và miss theo bộ đếm tổng quát được CPU hỗ trợ.
- **IPC:** instructions per cycle, thường tính bằng instructions chia cycles. IPC thấp có thể do nhiều nguyên nhân, không chỉ cache miss.

Khi so sánh hai mẫu, hãy kiểm tra cùng phạm vi workload và cùng số phần tử. Nếu chương trình thực hiện cả warm-up trong vùng đo của perf, các bộ đếm có thể bao gồm warm-up, shuffle và cả hai mẫu. Vì vậy, số liệu perf stat ở mức toàn tiến trình là góc nhìn tổng quát; muốn cô lập từng vòng lặp cần dùng profiler hoặc instrumentation chi tiết hơn.

## 9. Thí nghiệm 3 — Quan sát TLB và trang bộ nhớ

Cache line và trang là hai đơn vị khác nhau:

- Cache thường nạp dữ liệu theo line, ví dụ 64 byte trên nhiều CPU.
- Bộ nhớ ảo ánh xạ theo trang, ví dụ 4 KiB hoặc kích thước lớn hơn tùy cấu hình.
- TLB lưu bản dịch từ địa chỉ ảo sang địa chỉ vật lý.

Truy cập ngẫu nhiên trên vùng dữ liệu rất lớn có thể chạm vào nhiều trang khác nhau, làm tăng TLB miss. Khi đó chi phí không chỉ đến từ cache miss mà còn có thể đến từ việc phải tra bảng trang.

Có thể thử các sự kiện TLB nếu CPU hỗ trợ:

~~~bash
perf list | grep -i tlb
~~~

Tên sự kiện khác nhau giữa các kiến trúc. Nếu có sự kiện phù hợp, chạy perf stat với đúng tên mà perf list hiển thị. Ví dụ tên dTLB-load-misses có trên một số nền tảng, nhưng không được bảo đảm tồn tại ở mọi máy.

### Câu hỏi phân tích

1. Vì sao truy cập ngẫu nhiên trên mảng lớn có thể làm tăng TLB miss?
2. Nếu cùng số byte nhưng một cấu trúc dùng nhiều trang nhỏ rải rác, điều gì có thể xảy ra?
3. Tăng kích thước trang có luôn cải thiện hiệu năng không? Hãy xét internal fragmentation, TLB reach và đặc điểm workload.
4. Vì sao cache miss và TLB miss không phải cùng một loại sự kiện?

## 10. Thí nghiệm 4 — Kiểm tra stride

Thay vì chỉ so sánh hai cực tuần tự và ngẫu nhiên, có thể viết thêm vòng lặp truy cập với stride cố định:

~~~c
uint64_t sum = 0;
for (size_t i = 0; i < n; i += stride) {
    sum += data[i];
}
~~~

Thử stride bằng 1, 2, 4, 8 và 16 phần tử. Giữ nguyên mảng và số lượt quét, nhưng lưu ý số lần truy cập sẽ thay đổi khi stride thay đổi. Để so sánh công bằng, hãy báo cả số lần truy cập và số byte hữu ích đã đọc.

Với phần tử 8 byte và cache line 64 byte, stride 8 phần tử tương đương bước nhảy 64 byte. Mỗi lần đọc có thể chạm một line mới. Stride 16 có thể bỏ qua thêm một line giữa các lần truy cập.

### Bảng ghi kết quả

| Stride (phần tử) | Khoảng cách byte | Số lần đọc | ns/access | Cache miss |
|---:|---:|---:|---:|---:|
| 1 | 8 | | | |
| 2 | 16 | | | |
| 4 | 32 | | | |
| 8 | 64 | | | |
| 16 | 128 | | | |

## 11. Thí nghiệm nâng cao — Pointer chasing

Benchmark mảng chỉ số ngẫu nhiên vẫn có một luồng đọc index tuần tự. CPU có thể đọc trước mảng chỉ số, nhưng địa chỉ phần tử data[index[i]] phụ thuộc vào giá trị chỉ số vừa đọc. Để khảo sát độ trễ truy cập phụ thuộc dữ liệu, một kỹ thuật nâng cao là **pointer chasing**: mỗi phần tử chứa chỉ số của phần tử kế tiếp, và CPU phải đọc phần tử hiện tại trước khi biết địa chỉ lần tiếp theo.

Mẫu khái niệm:

~~~c
uint32_t current = 0;
for (size_t i = 0; i < steps; ++i) {
    current = next[current];
}
~~~

Nếu next tạo thành một chu trình hoán vị ngẫu nhiên, mỗi lần load phụ thuộc kết quả load trước. CPU khó phát nhiều yêu cầu bộ nhớ độc lập để che giấu latency, nên phép đo có thể phản ánh độ trễ của chuỗi truy cập rõ hơn thông lượng quét mảng.

Đây là thí nghiệm khác với benchmark ở mục 6: nó đo một mẫu truy cập có phụ thuộc dữ liệu, số phép toán và khả năng song song hóa bộ nhớ khác nhau. Không nên so trực tiếp số ns/access của pointer chasing với scan tuần tự rồi kết luận một mẫu duy nhất luôn nhanh hơn trong mọi ứng dụng.

## 12. Đọc thông tin cache và CPU trên máy thực hành

Trước khi diễn giải kết quả, hãy ghi lại cấu hình phần cứng:

~~~bash
lscpu
lscpu -C
~~~

lscpu -C hiển thị thông tin cache trên các phiên bản util-linux hỗ trợ. Có thể đọc thêm các thuộc tính trong:

~~~bash
for d in /sys/devices/system/cpu/cpu0/cache/index*; do
  echo "$d"
  cat "$d/level" "$d/type" "$d/size" "$d/coherency_line_size"
done
~~~

Các thư mục index0, index1... thường chứa level, type, size, coherency_line_size, number_of_sets và ways_of_associativity. Trên máy ảo, thông tin cache được trình bày có thể là thông tin ảo hóa, không nhất thiết phản ánh đầy đủ topology vật lý.

Nếu CPU có nhiều socket hoặc NUMA node, vị trí bộ nhớ cũng ảnh hưởng độ trễ. Bộ nhớ gắn với node gần CPU thường có latency thấp hơn bộ nhớ ở node xa. Có thể xem topology bằng:

~~~bash
numactl --hardware
~~~

Nếu công cụ không có hoặc máy chỉ có một node, bỏ qua phần NUMA. Không cần thay đổi cấu hình hệ thống để hoàn thành bài lab cơ bản.

## 13. Các yếu tố làm sai lệch kết quả benchmark

Một benchmark bộ nhớ không chỉ đo cache. Cần xem xét:

- **Compiler optimization:** vòng lặp có thể được vectorize, unroll hoặc biến đổi. Dùng -O2 nhất quán và giữ checksum để kết quả được sử dụng.
- **Warm-up và page fault:** lần đầu chạm trang có thể bao gồm cấp phát trang vật lý và cập nhật bảng trang; warm-up giúp giảm ảnh hưởng này nhưng thay đổi trạng thái cache.
- **CPU frequency và nhiệt độ:** turbo, throttling và nhiệt độ làm thay đổi số chu kỳ trong một giây.
- **Scheduler:** tiến trình khác có thể chạy xen kẽ hoặc làm nhiễu cache.
- **NUMA placement:** trang RAM có thể được cấp ở node khác với CPU đang chạy.
- **TLB:** tập trang lớn có thể làm tăng chi phí dịch địa chỉ.
- **Memory bandwidth:** nhiều lõi cùng đọc RAM có thể tranh băng thông.
- **Prefetcher:** có thể cải thiện mẫu tuần tự và một số stride đều; khó hỗ trợ mẫu ngẫu nhiên.
- **Cache sharing:** workload khác có thể chiếm LLC hoặc gây xung đột.
- **Virtualization:** VM có thể chịu ảnh hưởng của hypervisor, vCPU scheduling và topology cache ảo.

Không nên chạy một lượt duy nhất rồi khẳng định chênh lệch nhỏ là đặc tính của CPU. Hãy lặp lại, ghi môi trường và so sánh median; nếu kết quả dao động mạnh, tìm nguyên nhân trước khi rút kết luận.

## 14. Cách đọc và diễn giải kết quả

Một số mẫu kết quả thường gặp:

| Quan sát | Giải thích có thể có | Cần kiểm tra thêm |
|---|---|---|
| Tuần tự nhanh hơn rõ ở mảng lớn | Prefetch và cache line tận dụng spatial locality; truy cập RAM tuần tự có throughput tốt | Cache miss, memory bandwidth, vectorization |
| Ngẫu nhiên gần bằng tuần tự ở mảng nhỏ | Working set có thể nằm trong cache; chi phí ngẫu nhiên chưa vượt đáng kể | Cache size, index overhead, warm-up |
| Cả hai chậm hơn khi tăng kích thước | Working set vượt tầng cache, tăng truy cập RAM hoặc TLB miss | LLC, TLB, page fault, NUMA |
| Random ns/access tăng mạnh | Địa chỉ khó dự đoán, cache/TLB miss và latency bộ nhớ chi phối | Cache/TLB counters, page size |
| Sequential GB/s cao | Nhiều truy cập được chồng lấp và phần cứng tận dụng prefetch/bandwidth | CPU frequency, memory channels |

Các diễn giải trên là giả thuyết. Một benchmark có thể bị giới hạn bởi phép tính, đọc mảng chỉ số, cache conflict hoặc compiler thay vì chỉ bởi RAM. Cần đối chiếu số đo và thiết kế thí nghiệm trước khi kết luận.

## 15. Bảng ghi chép kết quả tổng hợp

Ghi lại môi trường và kết quả để người khác có thể lặp lại:

| Thuộc tính | Giá trị |
|---|---|
| CPU / kiến trúc | |
| Số lõi và CPU logic | |
| Cache line | |
| L1 / L2 / LLC | |
| RAM và NUMA | |
| Kernel / hệ điều hành | |
| Compiler và phiên bản | |
| Compiler flags | -O2 -std=c11 -Wall -Wextra |
| Kích thước mảng | |
| Số lần lặp | 5 |
| Sequential median ns/access | |
| Random median ns/access | |
| Cache references / misses | |
| dTLB load misses (nếu có) | |

## 16. Câu hỏi tổng kết

1. Vì sao CPU thường nạp cache line thay vì chỉ nạp đúng một byte được yêu cầu?
2. Vì sao truy cập tuần tự thường đạt throughput cao hơn truy cập ngẫu nhiên khi working set lớn?
3. Khi working set nhỏ hơn cache, random access có còn luôn chậm hơn sequential không? Giải thích.
4. Vì sao benchmark random dùng thêm mảng index, và điều đó ảnh hưởng cách diễn giải kết quả như thế nào?
5. Phân biệt memory latency và memory bandwidth bằng một ví dụ.
6. Cache miss và TLB miss khác nhau ở điểm nào?
7. Vì sao warm-up giảm ảnh hưởng page fault nhưng cũng làm dữ liệu nóng hơn trong cache?
8. Hardware prefetcher có thể giúp mẫu stride nào và vì sao khó giúp mẫu random?
9. Nếu kết quả benchmark thay đổi mạnh giữa các lần chạy, bạn sẽ kiểm tra yếu tố nào trước?
10. Khi thiết kế cấu trúc dữ liệu cho một workload lớn, bạn sẽ cân nhắc locality cùng với chi phí cập nhật ra sao?

## 17. Những nhầm lẫn thường gặp

1. **Cho rằng truy cập ngẫu nhiên luôn chậm:** nếu working set nhỏ và còn trong cache, chênh lệch có thể nhỏ.
2. **Cho rằng sequential scan luôn là cache hit:** mảng lớn hơn cache vẫn có thể tạo nhiều miss, nhưng phần cứng có thể nạp trước và đạt throughput tốt.
3. **Đồng nhất cache miss với RAM access:** miss ở L1 có thể được phục vụ từ L2 hoặc L3, không nhất thiết tới RAM.
4. **Đồng nhất latency với throughput:** latency là thời gian cho một truy cập hoặc chuỗi phụ thuộc; throughput là lượng dữ liệu xử lý mỗi đơn vị thời gian.
5. **Bỏ qua mảng chỉ số trong benchmark random:** luồng đọc chỉ số cũng chiếm cache và băng thông.
6. **Tính thời gian tạo số ngẫu nhiên vào vòng lặp:** điều này đo cả RNG chứ không chỉ mẫu truy cập.
7. **Coi warm-up là phép đo cold cache:** warm-up làm thay đổi cache và trạng thái trang; nó không tạo một trạng thái cold cache được kiểm soát.
8. **Dùng một kết quả duy nhất:** scheduler, nhiệt độ, frequency và tiến trình khác có thể làm số đo dao động.
9. **Cho rằng working set vừa cache thì không có miss:** associativity, conflict, cache sharing và prefetch vẫn ảnh hưởng.
10. **Coi kết quả từ máy ảo giống máy vật lý:** hypervisor và topology tài nguyên có thể làm thay đổi phép đo.

## 18. Ghi nhớ

Truy cập tuần tự thường tận dụng spatial locality, cache line và hardware prefetcher để đạt thông lượng tốt. Truy cập ngẫu nhiên khó dự đoán hơn, có thể gây nhiều cache miss và TLB miss khi working set lớn, nhưng không mặc nhiên chậm nếu dữ liệu còn nằm trong cache. Working set, cache hierarchy, stride, cache associativity và NUMA đều ảnh hưởng kết quả.

Một thí nghiệm tốt phải giữ số lần truy cập và dữ liệu nhất quán, tạo thứ tự random trước khi đo, dùng đồng hồ đơn điệu, chạy nhiều lượt và ghi cấu hình phần cứng. Dùng perf để kiểm tra cache/TLB counters khi có thể, nhưng luôn diễn giải bộ đếm theo đúng phạm vi và khả năng của CPU. **Kết luận hiệu năng cần dựa trên mẫu truy cập, số đo lặp lại và bối cảnh phần cứng, không chỉ dựa vào tên gọi tuần tự hay ngẫu nhiên.**
