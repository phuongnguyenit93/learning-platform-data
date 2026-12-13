# Thay đổi kích thước dữ liệu để nhận diện các giới hạn bộ nhớ đệm

## Mục tiêu bài học

Vì sao một chương trình quét 8 KiB dữ liệu đôi khi có chi phí rất thấp trên mỗi phần tử, nhưng khi tăng lên 8 MiB hoặc 80 MiB thì chi phí ấy đổi rõ rệt? Liệu dữ liệu vừa vượt L1, L2, L3? Hay do giới hạn băng thông RAM, TLB miss, prefetch, JIT, GC, CPU throttling, các phép tính hoặc cấu trúc dữ liệu không còn giống trước?

Trong chương **Đo hiệu năng** thuộc module **Data Oriented Programming (DOP)**, ta thiết kế thí nghiệm **tăng có kiểm soát kích thước tập dữ liệu hoạt động (*working set*)** để xem những vùng mà hành vi truy cập bộ nhớ đổi khác. Phương pháp này giúp kiểm chứng các giả thuyết khi chọn bố trí dữ liệu **AoS/SoA**, tách *hot/cold fields*, chia chunk cho **ECS**, xử lý theo lô và cân nhắc **SIMD**. Nó không phải một phép đo tự động khẳng định chính xác dung lượng từng cấp cache.

Kết thúc bài, bạn có thể:

1. Giải thích working set, cache line, cache capacity, cache miss, TLB và prefetching theo mẫu truy cập.
2. Tính **byte được chạm** trong một vòng lặp và phân biệt chúng với dung lượng heap được cấp phát.
3. Chọn dãy kích cỡ quét từ KiB tới MiB theo cấp số nhân và đo dày hơn ở vùng chuyển tiếp.
4. Phân biệt **quét tuần tự** thiên về băng thông với **truy cập phụ thuộc ngẫu nhiên** thiên về độ trễ.
5. Viết benchmark Java bằng **JMH** với tham số payload, chuẩn bị dữ liệu ngoài vùng đo, warm-up và kiểm tra kết quả.
6. Thiết kế phép đo thăm dò bằng JavaScript `TypedArray` mà không nhầm phần chuẩn bị với phép tính.
7. Chuẩn hóa `ns/op` thành `ns/element` hay băng thông logic; đọc kết quả nhiều lần thay vì chọn một điểm đẹp.
8. Nhận diện khả năng nhiễu bởi TLB, associativity, prefetch, JIT, GC, CPU frequency và nhiều worker.
9. Đặt kết quả microbenchmark vào đường xử lý thực: parse, chuyển đổi, snapshot, batch, đồng bộ và query.
10. Đưa ra kết luận có mức độ chắc chắn tương ứng với bằng chứng.

> **Giới hạn:** số byte nêu trong bài được tính từ kiểu dữ liệu, các đường cong chỉ mang tính minh họa, **không phải số đo thực tế đã chạy**. Cache line 64 byte là cấu hình thường gặp trên nhiều CPU, không phải bảo đảm chung cho mọi phần cứng. Cache topology, JIT, NUMA và GC phụ thuộc máy cùng môi trường đo.

## 1. Tại sao thay đổi N giúp nhìn thấy hiệu ứng bộ nhớ?

Một vòng lặp có thể xử lý cùng một công thức nhưng trên những kích thước dữ liệu rất khác. Ví dụ cộng các phần tử của `long[]`:

~~~java
static long sum(long[] values) {
    long total = 0L;
    for (int i = 0; i < values.length; i++) {
        total += values[i];
    }
    return total;
}
~~~

Nếu `N` là số phần tử, payload của mảng là:

\[
W_{\text{payload}} = 8N\ \text{byte}.
\]

Với `N = 4.096`, payload `32.768 byte = 32 KiB`. Với `N = 1.048.576`, payload `8.388.608 byte = 8 MiB`. Nếu chạy nhiều lượt trên **chính dữ liệu ấy**, chương trình có thể chuyển từ vùng dễ tái sử dụng trong cache gần CPU sang vùng cần phục vụ nhiều hơn từ cấp cache xa hoặc RAM.

~~~mermaid
flowchart LR
    A["CPU / thanh ghi"] <--> B["L1: nhỏ, gần CPU"]
    B <--> C["L2: lớn hơn"]
    C <--> D["LLC / L3: có thể chia sẻ"]
    D <--> E["Bộ nhớ chính / DRAM"]
~~~

Sơ đồ chỉ thể hiện **ý tưởng phân cấp**. Một số vi kiến trúc có cấu trúc khác, cache chia sẻ giữa các cụm hoặc các chính sách inclusive/non-inclusive khác nhau.

Ta tăng kích thước N nhưng cố giữ nguyên:

- Phép toán trên mỗi phần tử.
- Kiểu dữ liệu, độ rộng phần tử và chiều truy cập.
- Quy tắc tạo dữ liệu, quyền ghi và kiểm tra tính đúng.
- Cách lấy số đo và trạng thái warm-up.
- Số worker, CPU và điều kiện chạy, khi có thể.

Nếu thời gian **trên mỗi phần tử** đổi một cách có thể tái lập, ta có **quan sát để đặt giả thuyết** về bộ nhớ. Nhưng không được lập tức tuyên bố “CPU có L2 chính xác 256 KiB” chỉ từ điểm gãy của một đồ thị.

## 2. Cache capacity, cache line, latency và băng thông khác nhau

| Khái niệm | Ý nghĩa | Cách dễ quan sát |
| --- | --- | --- |
| **Working set** | Dữ liệu thật sự được chạm đủ thường xuyên trong một pha | Ước lượng byte từ các mảng/cột được vòng lặp đọc/ghi |
| **Cache capacity** | Dung lượng lưu cache line của một cấp | Chi phí có thể đổi khi working set vượt vùng hữu ích |
| **Cache line** | Đơn vị truyền/lưu lân cận trong cache; thường gặp 64 byte | Đọc liên tiếp tận dụng nhiều giá trị trong cùng line |
| **Load-to-use latency** | Thời gian một load phải chờ trước khi giá trị sẵn sàng | Truy cập phụ thuộc theo chuỗi chỉ số |
| **Memory bandwidth** | Lượng byte truyền được mỗi giây | Vòng quét/ghi tuần tự với nhiều load độc lập |
| **TLB** | Bộ đệm ánh xạ trang địa chỉ ảo sang vật lý | Truy cập nhiều trang/phân tán, có thể gây page walk |
| **Prefetcher** | Phần cứng dự đoán dữ liệu sẽ sớm được đọc | Thường hữu ích cho tuần tự/stride dễ dự đoán |
| **Associativity** | Cách cache chia thành set/way, có thể gây xung đột | Thứ tự địa chỉ/stride làm dữ liệu đẩy nhau ra |

Với cache line **giả định 64 byte**, một line có thể chứa tối đa **16 giá trị `int` 4 byte** hoặc **8 giá trị `long` 8 byte** nằm liền nhau nếu điều kiện căn chỉnh phù hợp. Đó là mô hình payload, không phải cam kết mỗi 8 load `long` chỉ gây đúng một lần truy cập bộ nhớ ngoài chip.

**Không phải mọi `array[i]` đều đọc DRAM.** Giá trị có thể đã nằm trong cache/thanh ghi hoặc được prefetch. Một vùng cache chứa thêm code, metadata, dữ liệu khác và có ràng buộc mapping; kích thước *hữu ích* cho benchmark không nhất thiết bằng dung lượng danh nghĩa của chip.

### Hai câu hỏi khác nhau

- **Latency:** “Tôi phải chờ bao lâu để lấy phần tử tiếp theo, khi chưa biết địa chỉ cho đến khi nhận kết quả phần tử trước?”
- **Throughput:** “Tôi có thể xử lý bao nhiêu phần tử liên tiếp mỗi giây khi biết trước nhiều địa chỉ độc lập?”

Một phép đo sequential có thể bị giới hạn bởi bandwidth mà **không làm hiện rõ** từng tầng latency. Một phép pointer chase có thể làm lộ mức chờ rõ hơn nhưng đồng thời nhạy với TLB và chi phí load phụ thuộc.

## 3. Tính working set theo trường đang dùng, không theo object toàn hệ thống

Payload lý thuyết cho **1.048.576 phần tử**:

| Kiểu mảng | Byte/phần tử | Payload |
| --- | ---: | ---: |
| `byte[]` / `Uint8Array` | 1 | 1 MiB |
| `int[]` / `Int32Array` | 4 | 4 MiB |
| `long[]` / `Float64Array` | 8 | 8 MiB |
| `Float32Array` | 4 | 4 MiB |
| `Integer[]` | Mảng tham chiếu + các object `Integer` | Phụ thuộc JVM và số wrapper sống |
| `Particle[]` trong Java | Mảng tham chiếu + các object Particle | Phụ thuộc JVM/layout |
| `Particle[]` trong JS | Mảng tham chiếu/phần tử và object theo engine | Không nên dùng một công thức cố định |

**Payload không phải toàn bộ heap:** object header, alignment, backing store, GC metadata, mảng phụ và cache khác vẫn dùng bộ nhớ. Ngược lại, nếu ứng dụng giữ 20 cột nhưng phép tính chỉ chạm bốn cột, tổng byte của cả 20 cột **không phải** working set trực tiếp của pha ấy.

Ví dụ simulation có bốn cột `Float32Array` cùng N phần tử:

~~~text
x:  4N byte
y:  4N byte
vx: 4N byte
vy: 4N byte

Tổng hot payload của bốn cột = 16N byte.
~~~

Nếu `N = 65.536` thì hot payload **1.048.576 byte = 1 MiB**. Phần mềm còn có thể lưu `ids[]`, label, sprite và debug metadata; chúng chỉ góp phần vào đường truy cập nếu hệ thống thật sự đọc hoặc ghi trong pha được đo.

Với phép update position, phải tính **cả đọc và ghi** và biết dữ liệu source/destination có nằm ở buffer khác không. Payload 1 MiB không đồng nghĩa lượng data traffic thực tế đúng 1 MiB: có write-allocate, eviction, cache line transfer và reuse.

## 4. Ba mẫu truy cập và câu hỏi mỗi mẫu trả lời

### 4.1. Quét tuần tự (sequential scan)

~~~java
static long sequentialSum(long[] a) {
    long total = 0L;
    for (int i = 0; i < a.length; i++) {
        total += a[i];
    }
    return total;
}
~~~

Đường truy cập gần nhau, predictable; CPU có thể prefetch và xử lý nhiều load độc lập. Khi N lớn, benchmark thường phản ánh **throughput/cache bandwidth/DRAM bandwidth** hơn là độ trễ của một load đơn lẻ.

### 4.2. Bước nhảy (stride)

~~~java
static long stridedSum(long[] a, int stride) {
    if (stride <= 0) throw new IllegalArgumentException("stride");
    long total = 0L;

    // Thăm đủ mọi vị trí đúng một lần dù thứ tự đổi.
    for (int offset = 0; offset < stride && offset < a.length;
         offset++) {
        for (int i = offset; i < a.length;) {
            total += a[i];
            // Tính bằng long để không tràn int khi stride rất lớn.
            if ((long) i + stride >= a.length) break;
            i += stride;
        }
    }
    return total;
}
~~~

Nếu chỉ chạy `for (int i=0;i<n;i+=stride)`, số phần tử được đọc **giảm** khi stride lớn. Khi đó benchmark không còn cùng công việc; rất dễ tạo “kết quả tốt hơn” do đơn giản là bỏ qua dữ liệu. Hàm trên duyệt các offset còn lại để tính tổng đúng mọi phần tử.

Với `long` 8 byte, stride = 8 phần tử tương đương khoảng **64 byte địa chỉ** giữa hai load cùng vòng con. Kết quả còn chịu ảnh hưởng cache line, prefetch, TLB, loop overhead, conflict misses.

### 4.3. Chuỗi truy cập phụ thuộc (dependent pointer chasing)

~~~text
cursor = start
cursor = next[cursor]
cursor = next[cursor]
cursor = next[cursor]
...
~~~

Địa chỉ tải tiếp theo phụ thuộc giá trị vừa được tải, gây khó khăn cho prefetch và memory-level parallelism. Nếu `next[]` là một chu trình qua đủ N chỉ số, mỗi invocation có thể thăm đủ N phần tử và đo một dạng **độ trễ truy cập phụ thuộc**.

**Bẫy quan trọng:** tạo `next[i] = random(0..N-1)` không bảo đảm một chu trình dài. Một chu trình ngắn có thể khiến chương trình chỉ lặp trên vài ô và **không chạm working set lớn**. Hãy sinh một hoán vị của toàn bộ chỉ số rồi nối thành chu trình duy nhất.

Ba phép đo này **không tương đương instruction count**. Dùng chúng để phân biệt các cơ chế, không so trực tiếp `ns/op` giữa ba thuật toán rồi kết luận phép nào “đụng L1” nhanh hơn.

## 5. Chọn dãy kích thước và cách mở rộng thử nghiệm

Thử payload theo bậc nhân bốn:

| Payload | Số `long` (8 byte) | Số `int` (4 byte) |
| --- | ---: | ---: |
| 8 KiB | 1.024 | 2.048 |
| 32 KiB | 4.096 | 8.192 |
| 128 KiB | 16.384 | 32.768 |
| 512 KiB | 65.536 | 131.072 |
| 2 MiB | 262.144 | 524.288 |
| 8 MiB | 1.048.576 | 2.097.152 |
| 32 MiB | 4.194.304 | 8.388.608 |
| 128 MiB | 16.777.216 | 33.554.432 |

Đây là những mức **payload cần thử**, không phải danh sách kích thước cache thực của máy. Hãy chọn giới hạn theo RAM/heap và số bộ đo đồng thời. Việc cấp phát một mảng 128 MiB còn có overhead runtime, và benchmark khác có thể giữ những buffer tạm.

### Vòng tìm vùng chuyển tiếp

1. Chạy dãy 8 KiB → 32 MiB với nhiều mẫu tại mỗi kích thước.
2. Chuẩn hóa thời gian theo số phần tử/step.
3. Tìm đoạn có thay đổi lớn **hơn nhiễu đo**.
4. Nếu vùng 128–512 KiB đáng chú ý, thử thêm 192, 256, 320, 384, 448 KiB.
5. Chạy lại vài lần với thứ tự kích thước khác nhau.
6. So sequential, stride và chase; nếu có PMU/counters, thu thêm bằng chứng cache/TLB.

Bước nhân quá lớn có thể bỏ lỡ một khoảng đổi; bước quá nhỏ lại bị nhiễu. Không kết luận dựa trên một điểm cực đại ngẫu nhiên hoặc một lần chạy.

## 6. Chỉ số và cách chuẩn hóa phép đo

| Chỉ số | Công thức / nguồn | Diễn giải |
| --- | --- | --- |
| `ns/op` | JMH, thời gian một invocation | Không so trực tiếp nếu mỗi invocation xử lý N khác nhau |
| `ns/element` | `ns/op ÷ số phần tử được quét` | Chi phí chuẩn hóa của scan |
| `ns/step` | `ns/op ÷ số load phụ thuộc` | Chi phí chuẩn hóa của chase, gồm overhead khác |
| `elements/s` | `số phần tử ÷ thời gian(s)` | Throughput |
| `GB/s` | `byte logic ÷ thời gian(s) ÷ 10⁹` | Băng thông theo byte logic, cơ số thập phân |
| `GiB/s` | `byte logic ÷ thời gian(s) ÷ 2³⁰` | Băng thông logic, cơ số nhị phân |
| Cache/TLB misses | Counter nếu CPU, hệ điều hành và quyền cho phép | Sự kiện phần cứng có định nghĩa riêng, phải kiểm tra |
| Allocation/GC | Profiler/JFR/JMH GC profiler tương ứng | Tách overhead runtime khỏi locality |

**Byte logic không phải byte DRAM thực đo.** Prefetch, miss nhiều lần, cache-line fill, writeback và số lần reuse làm traffic thật khác `N×bytesPerElement`.

### Ví dụ tính, không phải kết quả đo thật

Giả sử một lượt quét **8 MiB** mất **2 ms**:

\[
B_{\text{logical}} =
\frac{8\times 2^{20}\text{ B}}{0{,}002\text{ s}}
\approx 4{,}19\text{ GB/s}.
\]

Nếu đó là 1.048.576 phần tử `long`:

\[
\frac{2{,}000{,}000\text{ ns}}{1{,}048{,}576}
\approx 1{,}91\text{ ns/element}.
\]

Hai con số chỉ minh họa **cách chuyển đơn vị**. Không thể suy từ chúng ra L1/L2/L3 của bất kỳ CPU nào.

## 7. Benchmark Java bằng JMH: setup ngoài vùng đo

**JMH** (*Java Microbenchmark Harness*) có hỗ trợ warm-up, measurement iterations, fork JVM và tiêu thụ kết quả benchmark. Mã dưới đây dùng tính năng từ **Java 17** và các annotation JMH, nên project phải có dependency/cấu hình benchmark phù hợp; **không phải Java thuần có sẵn JMH**.

Hai `@State` riêng dùng chung `payloadBytes`, nhưng số phần tử `long[]` và `int[]` khác nhau để payload mục tiêu bằng nhau. Mảng được chuẩn bị ở `@Setup(Level.Trial)` và chỉ thực hiện phép đọc trong `@Benchmark`.

~~~java
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 500, timeUnit = TimeUnit.MILLISECONDS)
@Measurement(iterations = 8, time = 500, timeUnit = TimeUnit.MILLISECONDS)
@Fork(2)
public class CacheSizeSweepBenchmark {

    @State(Scope.Thread)
    public static class SequentialData {
        @Param({
            "8192", "32768", "131072", "524288",
            "2097152", "8388608", "33554432"
        })
        public int payloadBytes;
        public long[] values;

        @Setup(Level.Trial)
        public void setup() {
            if (payloadBytes <= 0 ||
                payloadBytes % Long.BYTES != 0) {
                throw new IllegalArgumentException("payloadBytes");
            }
            int n = payloadBytes / Long.BYTES;
            values = new long[n];

            for (int i = 0; i < n; i++) {
                values[i] = i % 97;
            }
        }
    }

    @State(Scope.Thread)
    public static class ChaseData {
        @Param({
            "8192", "32768", "131072", "524288",
            "2097152", "8388608", "33554432"
        })
        public int payloadBytes;
        public int[] next;
        public int start;

        @Setup(Level.Trial)
        public void setup() {
            if (payloadBytes <= 0 ||
                payloadBytes % Integer.BYTES != 0) {
                throw new IllegalArgumentException("payloadBytes");
            }

            int n = payloadBytes / Integer.BYTES;
            next = new int[n];

            int[] order = new int[n];
            for (int i = 0; i < n; i++) order[i] = i;

            SplittableRandom rng = new SplittableRandom(20261213);
            for (int i = n - 1; i > 0; i--) {
                int j = rng.nextInt(i + 1);
                int temp = order[i];
                order[i] = order[j];
                order[j] = temp;
            }

            // Một chu trình duy nhất qua đúng n chỉ số.
            for (int i = 0; i < n; i++) {
                next[order[i]] = order[(i + 1) % n];
            }
            start = order[0];
        }
    }

    @Benchmark
    public long sequentialSum(SequentialData s) {
        long sum = 0;
        for (int i = 0; i < s.values.length; i++) {
            sum += s.values[i];
        }
        return sum;
    }

    @Benchmark
    public long dependentChase(ChaseData s) {
        int cursor = s.start;
        long checksum = 0;

        for (int step = 0; step < s.next.length; step++) {
            cursor = s.next[cursor]; // Địa chỉ phụ thuộc load trước.
            checksum += cursor;
        }
        return checksum;
    }
}
~~~

### Giải thích tính hợp lệ

- `@Param` dùng **byte**, không dùng N chung. Với payload 8 MiB, sequential có **1.048.576 phần tử long**, chase có **2.097.152 phần tử int**. So mỗi đường với chính nó theo payload; không dùng `ns/op` hai benchmark để suy tỷ lệ bandwidth/latency trực tiếp.
- `@Setup(Level.Trial)` đặt công việc allocate và xáo trộn ở ngoài phép đo. Vì vậy đây là phép đo **truy cập tập dữ liệu đã dựng**, không phải phép đo tạo dữ liệu end-to-end.
- Một hoán vị được nối thành **chu trình qua toàn bộ chỉ số**, tránh lỗi chỉ chạy quanh một vùng nhỏ.
- Benchmark **trả checksum** nên kết quả được quan sát; test chức năng riêng nên kiểm tra tổng và khả năng đi đúng chu trình trước khi chạy JMH.
- `@Fork(2)` và nhiều iteration giảm phụ thuộc một process duy nhất; không loại hết ảnh hưởng CPU frequency, background load, GC hay NUMA.
- Một `@State(Scope.Thread)` cho từng thread không tự đảm bảo nếu chạy nhiều thread thì chúng không cạnh tranh LLC/băng thông. Trong bài, nên bắt đầu phép đo **một thread**; multi-thread là thí nghiệm riêng.

**Giới hạn kỹ thuật:** method chase còn có chi phí vòng lặp, phép cộng checksum, index arithmetic và TLB; nó **không** là phép đo latency một load nguyên chất. Mã JMH cũng không ép JVM bật SIMD; muốn kết luận compiler đã vectorize phải kiểm tra compilation/assembly hoặc counters phù hợp.

### Lệnh chạy chỉ là ví dụ

Sau khi project đã cấu hình build JMH để sinh `benchmarks.jar`, lệnh chạy có thể có dạng:

~~~text
java -jar target/benchmarks.jar CacheSizeSweepBenchmark -prof gc -rf csv
~~~

Không tự suy rằng JAR đã tồn tại; tên đường dẫn tùy build. Khi đọc `Score = ns/op`, tính:

\[
\text{scanNsPerElement}
=\frac{\text{scanNsPerOp}}{\text{payloadBytes}/8},
\quad
\text{chaseNsPerStep}
=\frac{\text{chaseNsPerOp}}{\text{payloadBytes}/4}.
\]

Tham số 32 MiB trong chase dùng một `int[] next` 32 MiB và khi `setup` còn giữ tạm một `int[] order` 32 MiB. Cần đủ heap/RAM cho **cả các mảng hỗ trợ**, không chỉ payload của benchmark.

## 8. Thí nghiệm thăm dò bằng Node.js TypedArray

Trong một môi trường JavaScript, có thể chạy `cache-sweep.mjs` với Node.js hiện đại. Mục tiêu là quan sát một **quét tuần tự** trên `Float64Array`, cấp mảng ngoài vùng thời gian, làm nóng mã trước và kiểm tra checksum.

~~~js
// cache-sweep.mjs
import { performance } from "node:perf_hooks";

const SIZES = [
  1024, 4096, 16384, 65536,
  262144, 1048576, 4194304
]; // Tương đương payload 8 KiB -> 32 MiB.

const TARGET_ELEMENTS = 8 * 1024 * 1024;
const TRIALS = 7;
let sink = 0;

function scan(data, passes) {
  let sum = 0;
  for (let p = 0; p < passes; p++) {
    for (let i = 0; i < data.length; i++) {
      sum += data[i];
    }
  }
  return sum;
}

function median(values) {
  const sorted = [...values].sort((a, b) => a - b);
  return sorted[Math.floor(sorted.length / 2)];
}

function measure(n) {
  const data = new Float64Array(n);
  let expectedOnePass = 0;

  for (let i = 0; i < n; i++) {
    data[i] = i % 97;
    expectedOnePass += data[i];
  }

  const passes = Math.max(1, Math.ceil(TARGET_ELEMENTS / n));
  const expected = expectedOnePass * passes;
  const observations = [];

  for (let i = 0; i < 3; i++) {
    sink += scan(data, Math.min(passes, 4)); // Warm-up.
  }

  for (let trial = 0; trial < TRIALS; trial++) {
    const begin = performance.now();
    const result = scan(data, passes);
    const elapsedMs = performance.now() - begin;

    if (result !== expected) {
      throw new Error("Checksum khác ở N=" + n);
    }
    sink += result;
    observations.push(
      elapsedMs * 1_000_000 / (n * passes)
    );
  }

  return {
    payloadKiB: n * 8 / 1024,
    nsPerElementMedian: median(observations),
    nsPerElementMin: Math.min(...observations),
    nsPerElementMax: Math.max(...observations)
  };
}

for (const n of SIZES) {
  console.log(measure(n));
}

console.log("sink", sink);
~~~

### Hạn chế cần ghi cùng kết quả

1. `Float64Array` có phần tử 8 byte, nhưng vẫn có object/view/GC và memory mapping của JavaScript runtime.
2. `TARGET_ELEMENTS` giữ gần cùng số **phần tử được cộng** trong mỗi trial; với N nhỏ, có nhiều pass, dẫn tới cache reuse mạnh. Đây là **steady-state scan**, không phải first-touch.
3. `performance.now()` có nhiễu và độ phân giải theo hệ; mỗi trial cần đủ công việc để overhead đo không chi phối.
4. Một `sink` toàn cục và kiểm tra tổng giúp tránh bỏ kết quả, nhưng **không bảo đảm mọi compiler tối ưu giống nhau**.
5. Chạy lần lượt từ nhỏ tới lớn thuận tiện cho minh họa; khi nghiên cứu nghiêm túc, cần **đảo hoặc xáo trộn thứ tự cỡ dữ liệu** qua các lượt/tiến trình.
6. Median/min/max qua bảy trial là thông tin bước đầu, không thay thế fork, khoảng tin cậy và profiling.
7. Đừng so `ns/element` của Node với JMH trên Java như thể hai vòng lặp có cùng instruction count.

## 9. Thiết kế phép đo để không lẫn tác động thời gian và công việc

Một cách làm có kỷ luật:

| Yếu tố | Quyết định cần ghi |
| --- | --- |
| CPU | Model, số lõi, SMT, shared LLC, tình trạng throttling |
| RAM và NUMA | Dung lượng, node, page size/huge pages nếu liên quan |
| Hệ điều hành | Version, tiến trình nền, scheduling/core affinity |
| Runtime | JVM/Node version, flags, JIT, GC, heap |
| Dữ liệu | Kiểu, byte, N, seed, cách init và căn chỉnh khi kiểm soát được |
| Workload | Sequential/stride/chase, chỉ đọc hay read-modify-write |
| Kết quả | Checksum kỳ vọng, invariant và output quan sát được |
| Warm-up | Có/không, số vòng, cấp phát nằm trong hay ngoài benchmark |
| Mẫu đo | Số trial, fork, median/percentile và lỗi/độ dao động |
| Thứ tự | Nhỏ→lớn, lớn→nhỏ, hoặc xáo trộn qua nhiều run |
| Phân tích | `ns/element`, effective bandwidth, các counters nếu có |

Chạy tất cả kích thước nhỏ ở đầu và lớn ở cuối có thể tạo xu hướng giả do **CPU nóng lên, boost giảm hoặc tiến trình nền**. Thử lại theo nhiều thứ tự và có vài fork độc lập.

**CPU affinity** có thể giảm nhiễu do chuyển lõi nhưng cũng thay đổi cache sharing/NUMA; ghi rõ có hay không. Đừng thêm thiết lập hệ điều hành gây ảnh hưởng hệ thống production chỉ để tạo một benchmark có vẻ đẹp.

## 10. Cách đọc đồ thị mà không gán nhầm tên cache

Vẽ trục X bằng **payload byte** theo log₂ hoặc các mốc KiB/MiB, trục Y bằng **`ns/element`** (scan) hay **`ns/step`** (chase). Giữ đường riêng cho mỗi thuật toán và trình bày dao động giữa các lần chạy.

Ví dụ **hình dạng giả định**, không phải kết quả đo:

~~~text
Chi phí / phần tử
    ^
    |                             _________
    |                       _____/
    |                 _____/
    |         _______/
    |________/
    +------------------------------------------> working set (log scale)
      nhỏ       vừa            lớn      rất lớn

Các điểm chuyển tiếp có thể mờ, lệch hoặc không nhìn thấy rõ.
~~~

Bảng kết quả để **người học tự điền số đo**:

| Payload | Scan median ns/element | Chase median ns/step | Dao động / số fork |
| --- | ---: | ---: | --- |
| 8 KiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 32 KiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 128 KiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 512 KiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 2 MiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 8 MiB | *chưa đo* | *chưa đo* | *chưa đo* |
| 32 MiB | *chưa đo* | *chưa đo* | *chưa đo* |

Nếu chênh lệch xuất hiện giữa 256 KiB và 512 KiB, kết luận tạm đúng là:

> Chi phí mỗi phần tử trên **workload, runtime và máy được thử** đổi trong vùng working set này. Một thay đổi locality/cache hoặc TLB có thể góp phần; cần phép đo dày hơn, chạy lặp và thêm bằng chứng.

Không nên viết:

> CPU đã được chứng minh có L2 đúng 256 KiB.

Số đo thời gian một mình **không định danh** một cấp cache.

## 11. Cold, warm và streaming là ba điều kiện khác nhau

Vùng nhớ thay đổi trạng thái khi chương trình chạy:

~~~text
Tạo mảng mới
    ↓
Ghi lần đầu / first-touch: page fault và zeroing có thể xảy ra
    ↓
Warm-up: JIT, cache và TLB thay đổi trạng thái
    ↓
Quét lặp cùng mảng: steady-state / có reuse
    ↓
Chạy tác vụ khác: cache lại bị ảnh hưởng
~~~

Một mảng nhỏ đã được quét liên tục có thể nằm gần CPU, trong khi một mảng lớn hơn các cache hữu ích có thể tiếp tục cần truy cập bộ nhớ xa khi quét lại. Nhưng “dữ liệu đã được dùng nhiều lần” **không bảo đảm** tất cả phần tử còn nằm trong một cache cụ thể.

### Ba phép đo cần tách riêng

| Kiểu đo | Phần chi phí được đo | Không nên suy ra |
| --- | --- | --- |
| **Steady-state hot loop** | Quét dữ liệu đã chuẩn bị, sau warm-up | Toàn bộ chi phí cấp phát, parse hay dựng cấu trúc |
| **First-touch/new allocation** | Cấp phát, khởi tạo, page fault, ghi và truy cập đầu | Độ trễ riêng của data cache |
| **Streaming batch mới** | Quét các mảng/chunk khác nhau theo thực tế | Hiệu năng của mảng cố định trong cache |

Trong ví dụ JMH, `@Setup(Level.Trial)` đặt cấp phát ngoài `@Benchmark`. Trong ví dụ Node, `Float64Array` được tạo trước đồng hồ đo, còn nhiều lượt quét giúp tránh phần lớn độ nhiễu startup. Vì vậy cả hai **không phải phép đo first-touch**.

### Có thể làm cache “lạnh” hoàn toàn trước mỗi lần đo không?

Không có một lệnh portable trong Java hay JavaScript thuần bảo đảm toàn bộ L1/L2/L3 đã trống. Đọc một mảng lớn khác để **cache-thrashing** có thể đẩy nhiều line ra nhưng đồng thời ảnh hưởng TLB, prefetcher, bộ điều khiển nhớ, CPU frequency và bandwidth. Kết quả đó là thí nghiệm **cold-ish**, không phải reset cache chuẩn.

Nếu cần kết luận hẹp về độ trễ lạnh, hãy dùng công cụ và kỹ thuật thích hợp với phần cứng, công bố rõ cách thực hiện. **Không trộn điểm warm với cold** trên cùng đường cong như thể chúng được lấy trong điều kiện tương đương.

## 12. Bốn nguyên nhân tạo điểm gãy mà không phải “hết cache”

### 12.1. TLB và working set theo trang

CPU dùng TLB để tăng tốc dịch địa chỉ ảo sang vật lý. Một chuỗi truy cập ngẫu nhiên trải qua nhiều **trang bộ nhớ** có thể làm tăng TLB misses và page walks khi kích thước mảng tăng. Đây là chi phí khác với việc một cache line không nằm trong data cache.

Thử nghiệm bổ sung:

- Đổi stride để thay số trang được chạm.
- So với tuần tự có cùng payload.
- Ghi page size, huge pages và NUMA nếu có.
- Dùng counter TLB/page-walk khi phần cứng và quyền truy cập hỗ trợ.

Không nên viết “N vượt L2” nếu dữ liệu thực sự có khả năng bị ảnh hưởng bởi TLB nhiều hơn.

### 12.2. Cache associativity và conflict misses

Dung lượng tổng không phải toàn bộ câu chuyện. Cache có nhiều set/way; hai địa chỉ khác nhau vẫn có thể ánh xạ vào cùng set rồi tranh chấp các way. Vì vậy, một stride hoặc alignment đặc biệt có thể gây nhiều miss hơn kiểu quét tuần tự ngay khi working set **nhỏ hơn dung lượng danh nghĩa**.

Thử nhiều offset/alignment, stride và seed nếu có khả năng kiểm soát; xác nhận hiện tượng có lặp lại trước khi kết luận.

### 12.3. Prefetch và memory-level parallelism

Một scan tuần tự có nhiều load độc lập, cho CPU cơ hội dự đoán dữ liệu và thực hiện song song các yêu cầu bộ nhớ. Khi dữ liệu vượt cache, tốc độ **có thể vẫn mượt** nếu prefetch và bandwidth hoạt động tốt. Pointer chasing phụ thuộc tải trước nên khó che latency; đường `ns/step` có thể đổi khác dù cùng payload.

### 12.4. CPU, runtime và môi trường

JIT có thể biên dịch lại mã, GC có thể dừng tiến trình, hệ điều hành có thể đổi lõi, CPU có thể giảm tần số vì nhiệt. Khi nhiều thread cùng chạy, LLC/băng thông có thể bị tranh chấp. Một kết quả tăng đột ngột cần đối chiếu với **runtime metrics và biến thiên giữa lần chạy**, không chỉ nhìn độ lớn mảng.

## 13. Dùng counter phần cứng để kiểm tra giả thuyết

Số đo thời gian là **quan sát**. Kết luận “do cache miss” là **giải thích** cần bằng chứng.

Một số công cụ trên các hệ thích hợp có thể thu CPU performance monitoring unit (PMU) counters: cache references/misses, LLC load misses, dTLB load misses, page walks, stalled cycles, branch misses, instructions, memory bandwidth. Ví dụ, trên Linux có công cụ `perf` khi máy cho phép; nền tảng khác có profiler/CPU tool tương ứng.

Tuy nhiên:

- Tên counter và loại sự kiện **không đồng nhất giữa mọi CPU**.
- Counter có thể bị multiplexing, giới hạn do virtual machine hoặc thiếu quyền.
- Một sự kiện “cache misses” có thể không đại diện cho **mọi** data load ở mọi cấp.
- Hardware prefetch, sampling và cách tính misses phụ thuộc vi kiến trúc.
- Một số phép đo bị ảnh hưởng bởi chính profiler, nên phải đo overhead.

Phương pháp **đối chiếu ba loại bằng chứng**:

1. Chi phí `ns/access` đổi trong một khoảng payload ở nhiều lần chạy.
2. Counter cache/TLB liên quan cũng đổi theo giả thuyết.
3. Hiện tượng thay đổi hợp lý khi đổi **mẫu truy cập** nhưng giữ kết quả và lượng công việc tương đương.

Nếu thiếu counter, hãy viết kết luận ở mức **“phù hợp với giả thuyết”** chứ không nâng nó thành sự thật chắc chắn.

## 14. Từ phép đo vi mô sang AoS/SoA và dữ liệu hot/cold

Một phép đo chỉ trên `long[]` không trả lời ngay câu hỏi “ứng dụng có nên thay `List<Particle>` bằng SoA?”. Nó chỉ giúp ta hiểu một **khía cạnh phần cứng**. Muốn chọn layout cần kiểm tra workload và chi phí chuyển đổi.

Ví dụ một mô hình chuyển động:

~~~ts
type Particle = Readonly<{
  id: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
  label: string;
  debugNote: string;
}>;
~~~

Mỗi tick chỉ cần `x, y, vx, vy`. Một biểu diễn theo cột có thể lưu:

~~~text
Hot:
  x : Float32Array(N)  -> 4N B
  y : Float32Array(N)  -> 4N B
  vx: Float32Array(N)  -> 4N B
  vy: Float32Array(N)  -> 4N B

Cold:
  id -> label, debugNote, metadata UI
~~~

**Tổng payload hot = 16N byte**, chưa tính chi phí cấp phát và trạng thái bộ nhớ. Với N = 65.536, đó là **1 MiB**. Nhưng nếu có **double buffering** để renderer đọc snapshot cũ trong khi simulation ghi snapshot mới, phải tính cả vùng đọc/ghi thực sự được sử dụng; total working set có thể tăng.

| Mô hình | Điểm có thể lợi | Chi phí/cảnh báo |
| --- | --- | --- |
| AoS logic `Particle[]` | Đọc đầy đủ một particle dễ hiểu | Object references, layout/GC, tạo bản ghi mới nếu immutable |
| SoA hot `Float32Array` | Cột số liên tiếp, dễ quét theo batch | Phải giữ ID→slot, cùng thứ tự cột và owner rõ |
| SoA + metadata cold | Không đọc label/debug mỗi tick | Tra cứu cold tốn công, cần đồng bộ phiên bản |
| ECS chunk | System xử lý nhóm entity có cùng component | Di chuyển archetype/chunk, index/generation, lịch system |

### Thiết kế so sánh công bằng

1. Sử dụng **cùng N**, cùng dữ liệu đầu vào, cùng công thức update.
2. Đặt rõ quy tắc thay đổi: cập nhật tại chỗ trên buffer **độc quyền** hay tạo bản sao **bất biến**; không so hai chính sách khác rồi gán toàn bộ chênh lệch cho layout.
3. Kiểm tra từng tọa độ, ID và thứ tự với bản tham chiếu độc lập.
4. Đo riêng `T_convert` từ record sang cột và `T_tick` cho mỗi bước mô phỏng.
5. Lặp K tick (ví dụ K = 1, 10, 100) để thấy chi phí projection có hoàn vốn không.
6. Đo cả đường UI truy cập cold metadata, GC, snapshot, bộ nhớ sống và phân phối latency.
7. Đổi N theo kích thước **hot working set**, không chỉ theo số object.

Một mô hình chi phí khái niệm:

\[
T_{\text{SoA}}
\approx T_{\text{convert}}
+K\times T_{\text{tick,SoA}}
+T_{\text{refresh}}.
\]

\[
T_{\text{AoS}}\approx K\times T_{\text{tick,AoS}}.
\]

Đây là phương trình để **đặt giả thuyết**, không là dự báo wall-clock tuyệt đối. Nếu K nhỏ, projection có thể đắt hơn lợi ích locality; nếu K lớn, phần tiết kiệm của nhiều tick có thể bù chi phí chuyển đổi.

**DOP không yêu cầu tối ưu bằng SoA bằng mọi giá.** Nó yêu cầu chọn representation phù hợp hợp đồng, workload và bằng chứng đo được.

## 15. ECS, batch, SIMD và ảnh hưởng của nhiều worker

Trong ECS, một system thường đọc/ghi một tập component theo chunk. Đối với MovementSystem dùng bốn cột `Float32Array`, working set lý thuyết mỗi chunk có thể là:

\[
W_{\text{chunk}}\approx
N_{\text{chunk}}\times(4+4+4+4)
+W_{\text{scratch}}.
\]

Nếu `N_chunk = 4.096`, bốn cột có payload **65.536 byte = 64 KiB**, chưa kể scratch và double buffer.

### Chunk nhỏ và chunk lớn

- **Chunk quá nhỏ:** overhead dispatch, task, synchronization, bookkeeping và ranh giới loop tăng.
- **Chunk quá lớn:** nhiều dữ liệu hot/cold cùng chiếm cache, có thể giảm reuse; bộ nhớ tạm và latency một job tăng.
- **Quá nhiều worker:** các lõi có thể cạnh tranh LLC và DRAM bandwidth; hệ thống có thêm NUMA traffic và scheduling.
- **False sharing:** hai thread ghi những biến khác nhau nhưng cùng cache line có thể gây chuyển quyền cache line liên tục, dù không có data race ở mức logic.

Thử tăng số worker từ 1 → 2 → 4 → 8 trong **thí nghiệm riêng**, giữ tổng N và phép toán tương đương. Đo throughput **toàn hệ thống**, độ trễ mỗi worker, contention, memory traffic và tính đúng của kết quả.

### SIMD không tự phát sinh vì có TypedArray

Dữ liệu số liên tiếp có thể giúp compiler/runtime vectorize khi phép tính phù hợp, nhưng không được bảo đảm. Phụ thuộc dữ liệu, điều kiện nhánh, yêu cầu chính xác số thực và khả năng alias đều ảnh hưởng. Phải kiểm tra:

- Độ chính xác và sai số hợp lệ.
- Trường hợp N không chia hết vector width.
- Lượng công việc thực đã thực hiện.
- Kết quả tham chiếu khi phép toán được gom/reorder.
- Assembly/profiling nếu cần xác nhận compiler thực dùng SIMD.

Nếu thay **layout, số thread và thuật toán** cùng một lúc, không thể phân biệt yếu tố nào tạo chênh lệch. Hãy thay từng biến có chủ đích.

## 16. Phương pháp báo cáo và mức tin cậy

Một kết quả nghiên cứu hiệu năng nên đủ thông tin để người khác tái lập.

### Mẫu bảng mô tả môi trường

| Trường | Ghi nhận |
| --- | --- |
| CPU / cache topology | Model, số lõi, LLC chia sẻ; nguồn xác minh |
| Memory / NUMA / page size | Cấu hình và điều kiện truy cập |
| OS / scheduler | Version, core affinity, tác vụ nền |
| JVM hoặc Node | Vendor/version, compiler/GC flags, heap |
| Input | Kiểu, N, payload bytes, seed, mẫu truy cập |
| Benchmark | Code version, warm-up, forks, measurement iterations |
| Metrics | `ns/op`, `ns/element`, GB/s/GiB/s logic, percentiles |
| Correctness | Checksum/invariant, number of elements visited |
| Counters | Tên sự kiện và phạm vi CPU nếu có |
| Caveat | Nhiễu nền, NUMA, GC, thermal, missing data |

Nếu `a` là median chuẩn hóa ở cỡ nhỏ và `b` ở cỡ lớn, tỷ lệ:

\[
\text{ratio}=b/a,\qquad
\text{relativeChange}=(b-a)/a.
\]

Chỉ so tỷ lệ khi **hai số đo có cùng định nghĩa**. Nếu các khoảng biến thiên chồng lấn mạnh hoặc thay đổi không lặp lại qua nhiều run, nên viết “không có bằng chứng rõ” thay vì cố tìm một threshold.

### Ví dụ diễn đạt phù hợp

**Quan sát:** “Trên cấu hình thử nghiệm đã mô tả, `ns/step` của dependent chase tăng trong vùng working set 256–512 KiB qua ba lần chạy độc lập.”

**Giả thuyết:** “Một thay đổi trong mức cache/TLB hữu ích có thể góp phần; chưa xác định được cấp cache cụ thể vì chưa có counters và kiểm tra offset/stride.”

**Không nên viết:** “CPU được chứng minh có L2 = 256 KiB,” khi chỉ có thời gian ở một số điểm đo.

## 17. Quy trình thí nghiệm có thể lặp lại

~~~mermaid
flowchart TD
    A["Chọn workload và hợp đồng đúng"] --> B["Tính working set bằng byte"]
    B --> C["Chọn size sweep hình học"]
    C --> D["Warm-up, fork và nhiều lần đo"]
    D --> E["Đối chiếu checksum / invariant"]
    E --> F["Chuẩn hóa ns/element, throughput"]
    F --> G{"Thay đổi có vượt nhiễu?"}
    G -->|"Không"| H["Báo chưa có bằng chứng rõ"]
    G -->|"Có"| I["Đo dày hơn, đổi thứ tự kích thước"]
    I --> J["So scan, stride, chase và counters"]
    J --> K["Đo pipeline thật + quyết định thiết kế"]
~~~

1. **Chọn phép toán tuyến tính:** tăng N không làm vô tình đổi sang thuật toán `O(N log N)`, rehash map hoặc tìm kiếm lồng nhau.
2. **Tính byte:** ghi rõ trường/cột nào thực sự được đọc/ghi, có snapshot phụ không.
3. **Lập dãy N:** từ KiB tới MiB phù hợp RAM, không cần đo GiB nếu không có lý do.
4. **Chuẩn bị đúng:** dữ liệu đã được khởi tạo, giá trị có checksum biết trước.
5. **Warm-up và nhiều run:** ổn định JIT, theo dõi GC, đổi thứ tự kích thước.
6. **Đọc kết quả chuẩn hóa:** `ns/op` thô không đủ nếu mỗi invocation có lượng công việc khác.
7. **Tìm vùng đáng chú ý:** nhiều điểm và mức dao động, không phải một điểm duy nhất.
8. **Kiểm tra giả thuyết:** thay pattern, stride, alignment, counters nếu có.
9. **Đối chiếu end-to-end:** đo parse, allocation, projection, sync, query và output.
10. **Ghi kết luận có giới hạn:** nêu chính xác điều được quan sát và điều chưa thể suy ra.

### Kiểm thử chức năng bắt buộc cho benchmark

| Điều cần kiểm tra | Test |
| --- | --- |
| Sequential đọc đủ N | So với công thức tổng bằng một vòng tham chiếu |
| Stride đọc đúng từng phần tử | Với nhiều stride, checksum bằng sequential |
| Chase dùng đủ N vị trí | Dùng bitmap visited; không có index trùng trước khi quay về start |
| N khác nhau không tạo overflow vô ý | Dữ liệu có miền giá trị và kiểu tổng đủ rộng |
| Dữ liệu không bị worker khác thay đổi | Snapshot/owner hoặc đồng bộ rõ |
| AoS và SoA cùng ngữ nghĩa | So mọi trường cần dùng, ID và thứ tự |
| Chunk chia/merge đúng | Không mất, lặp hoặc ghép sai ID/slot |
| Trả kết quả thực | Checksum được quan sát, không bị tối ưu bỏ |
| First-touch đo riêng | Không trộn allocate/init với steady-state mà không ghi rõ |
| Xử lý lỗi tài nguyên | Benchmark dừng có báo cáo khi thiếu RAM, không giả là điểm cache |

## 18. Những sai lầm thường gặp

1. **Coi tổng RAM/heap là working set.** Đường xử lý chỉ chạm bốn cột nhưng tính cả metadata không đọc.
2. **So cùng N khác kiểu và gọi payload bằng nhau.** `int[]` 4N byte, `long[]` 8N byte.
3. **So `ns/op` khác N rồi tuyên bố bên lớn chịu cache miss nhiều hơn.** Có thể đơn giản vì làm nhiều việc hơn.
4. **Quét stride nhưng bỏ qua phần tử.** Khối lượng công việc thay đổi nên không công bằng.
5. **Sinh chu trình random ngắn.** Mảng to nhưng chỉ truy cập một vùng rất nhỏ.
6. **Không dùng checksum.** JIT có thể loại/rút gọn công việc không quan sát được.
7. **Tính cả allocation trong một phép đo nhưng gọi đó là “đo cache latency”.** Page fault, zeroing và GC là chi phí khác.
8. **Chỉ đo một lượt hoặc một điểm.** Nhiễu scheduling và JIT đủ tạo đỉnh giả.
9. **Gán mọi bước gãy cho L1/L2/L3.** Có thể là TLB, associativity, bandwidth, NUMA hoặc throttling.
10. **Cho rằng cache line luôn 64 byte và cache size chung cho mọi máy.** Phải xác minh topology.
11. **Chạy từ nhỏ tới lớn một lần duy nhất.** CPU có thể thay đổi tần số hoặc nhiệt theo thời gian.
12. **Coi payload logic là traffic DRAM chính xác.** Cache, prefetch và writeback làm hai đại lượng khác nhau.
13. **Đồng nhất typed array với auto-vectorization.** SIMD cần thuật toán và compiler hỗ trợ.
14. **Đo quét SoA nhưng quên chi phí build/copy/refresh.** End-to-end có thể chậm hơn.
15. **Quên quyền sở hữu snapshot.** Render hoặc worker khác có thể đọc buffer trong lúc bạn ghi đè.
16. **Dùng trung bình một lần rồi tuyên bố chắc chắn.** Phải xem phân bố và run độc lập.
17. **Không kiểm tra output khi thay layout.** Sai ID, lệch cột hoặc sai tổng vẫn có thể cho “benchmark nhanh”.
18. **Không ghi runtime/hardware.** Kết quả không thể tái lập hoặc so sánh đúng.

## 19. Bài tập vận dụng

**Bài 1 — Payload.** Với `long[]` gồm 4.096, 65.536 và 1.048.576 phần tử, tính payload bằng KiB/MiB. *Đáp án đối chiếu:* **32 KiB, 512 KiB và 8 MiB**. Tại sao chưa thể dùng các số này làm tổng heap JVM?

**Bài 2 — Biểu đồ và đơn vị.** Một lượt quét đọc 8 MiB trong **2 ms**. Tính GB/s thập phân, GiB/s nhị phân và `ns/element` đối với 1.048.576 phần tử `long`. *Kết quả tham khảo:* khoảng **4,19 GB/s; 3,91 GiB/s; 1,91 ns/element**. Giải thích vì sao chúng không phải byte DRAM traffic thực đo.

**Bài 3 — Scan vs chase.** Trên cùng máy, sequential `ns/element` ít thay đổi từ 8 KiB tới 8 MiB, còn chase `ns/step` tăng sớm hơn. Đưa ra ít nhất ba giả thuyết (MLP/prefetch, TLB, cache latency…) và phép thử bổ sung.

**Bài 4 — Đúng số phần tử với stride.** Viết test cho `stridedSum(a,1)`, `stridedSum(a,8)` và `stridedSum(a,64)`, xác nhận kết quả bằng sequential với mảng có N không chia hết stride.

**Bài 5 — Chu trình ngẫu nhiên đúng.** Với `next[]` có 10.000 phần tử, sinh một hoán vị và nối thành một chu trình. Dùng visited bitmap xác nhận từng index xuất hiện đúng một lần trước khi quay về start. Vì sao `next[i] = randomIndex` không đạt yêu cầu?

**Bài 6 — Đọc JMH.** Từ `CacheSizeSweepBenchmark`, tính `ns/element` cho scan và `ns/step` cho chase ở payload 8 KiB, 512 KiB, 8 MiB. Vì sao số phần tử của hai state khác nhau dù `payloadBytes` bằng nhau?

**Bài 7 — Warm/cold.** Thiết kế một benchmark steady-state trên mảng đã khởi tạo và một benchmark first-touch có cấp phát. Chỉ ra những chi phí xuất hiện ở benchmark thứ hai và vì sao không được gán tất cả cho cache.

**Bài 8 — Đo dày vùng chuyển tiếp.** Size sweep đầu tiên cho thấy khác biệt trong khoảng 128–512 KiB. Đề xuất năm điểm đo bổ sung, số lần chạy và cách đổi thứ tự; nêu khi nào chưa đủ bằng chứng để gán đó là giới hạn L2.

**Bài 9 — Working set SoA.** MovementSystem có `x, y, vx, vy` là bốn `Float32Array`, mỗi mảng 65.536 phần tử. Tính hot payload. Nếu dùng double buffer cho `x/y`, cần tính thêm những vùng nào trong pha update?

**Bài 10 — Chi phí chuyển đổi.** Giữ N entity và thay K = 1, 10, 100 tick. So sánh AoS records với SoA hot columns, đo `T_convert`, `T_tick` và output serialization. Khi nào SoA không hoàn vốn mặc dù tick nhanh hơn?

**Bài 11 — ECS nhiều worker.** Tăng từ 1 lên 8 worker với chunk 4.096 entity, 16 byte hot payload/entity. Tính payload hot một chunk (**64 KiB**). Vì sao shared LLC, NUMA và memory bandwidth khiến kích thước chunk tốt nhất khác benchmark đơn luồng?

**Bài 12 — TLB và stride.** Điểm gãy mạnh xuất hiện với stride theo page, nhưng sequential không giống. Đề xuất cách dùng counters/đổi stride và page configuration để thử phân biệt TLB với capacity misses.

**Bài 13 — Node thăm dò.** Chạy mã `cache-sweep.mjs` nếu môi trường cho phép. Thay `TRIALS` và thứ tự kích thước, giữ checksum, so các lần chạy; giải thích ba lý do kết quả JavaScript và JMH có thể khác trên cùng CPU.

**Bài 14 — SIMD và tail.** Viết hoặc mô tả một vòng update vector có độ dài N không chia hết vector width; so output với vòng scalar chính xác trên nhiều N, gồm N=0 và N nhỏ hơn một vector. Tại sao giảm thời gian không tự chứng minh thay đổi do cache?

**Bài 15 — Báo cáo đáng tin.** Viết hai câu: một **quan sát** từ kết quả `ns/element` và một **giả thuyết** về cache/TLB, tách rõ mức chắc chắn. Liệt kê môi trường, checksum, median, số run, counters và phép thử kiểm chứng cần cung cấp.

## Ghi nhớ

**Tăng kích thước dữ liệu là cách đặt câu hỏi về locality, không phải máy dò cache tự động.** Hãy đo theo **byte thực sự được truy cập**, giữ công việc tương đương, kiểm tra checksum, chuẩn hóa thời gian theo số phần tử/step và lặp nhiều lần. Quét tuần tự thường nhạy với **throughput/băng thông**, trong khi chuỗi truy cập phụ thuộc giúp quan sát **latency** rõ hơn; TLB, associativity, prefetch, JIT và hệ điều hành vẫn có thể tạo điểm gãy.

Trong Data Oriented Programming, kết quả size sweep giúp kiểm chứng giả thuyết về **AoS/SoA, hot/cold splitting, ECS chunk, batch và SIMD**, nhưng quyết định cuối cùng phải dựa trên **tính đúng, hợp đồng dữ liệu, quyền sở hữu, chi phí chuyển đổi, đồng bộ, allocation/GC và hiệu năng end-to-end**. Một biểu đồ đẹp chỉ có giá trị khi điều kiện đo được công bố và kết luận không vượt quá bằng chứng.
