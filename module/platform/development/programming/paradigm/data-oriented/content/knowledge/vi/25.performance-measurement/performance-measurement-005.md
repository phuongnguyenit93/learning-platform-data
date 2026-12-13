# Kiểm soát cách tạo dữ liệu và đặt lại trạng thái giữa các lượt

## 1. Vấn đề: benchmark nhanh nhưng trả lời sai câu hỏi

Trong **Data Oriented Programming (DOP)**, ta quan tâm cách biểu diễn dữ liệu, tính cục bộ bộ nhớ, quyền sở hữu trạng thái, xử lý theo lô và khả năng tận dụng SIMD. Những quyết định này thường được đánh giá bằng benchmark. Nhưng kết quả benchmark có thể sai lệch nếu **dữ liệu thử nghiệm** hoặc **trạng thái ban đầu** thay đổi giữa các lượt mà người đo không nhận ra.

Xét một hệ thống xử lý sự kiện tiến độ học viên. Mỗi sự kiện hợp lệ tăng một bộ đếm. Ta muốn so cách xử lý tuần tự bình thường với cách gom/bố trí dữ liệu khác để cải thiện locality. Nếu phiên bản A luôn bắt đầu bằng mảng số 0 nhưng phiên bản B nhận mảng đã được cập nhật từ lượt trước, thời gian và kết quả đo không còn so sánh **cùng một bài toán**.

~~~text
             THÍ NGHIỆM CÔNG BẰNG

        Workload specification
     (size, seed, distribution, rules)
                    |
                    v
           Immutable input fixture
                    |
          +---------+---------+
          |                   |
          v                   v
    Reset working A      Reset working B
    từ cùng snapshot     từ cùng snapshot
          |                   |
          v                   v
      Algorithm A         Algorithm B
          |                   |
          v                   v
     Verify result       Verify result
          |                   |
          +---------+---------+
                    |
               Compare metrics
~~~

Không phải lúc nào cũng cần đặt lại trạng thái: một phép tính thuần chỉ đọc dữ liệu bất biến có thể chạy nhiều lần mà không làm biến đổi input. Nhưng khi mã được đo **cập nhật một buffer, cache, counter, queue, bảng chỉ mục hoặc trạng thái mô phỏng**, không reset đúng cách sẽ khiến mỗi lượt đo giải một workload khác.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định đầu vào, trạng thái biến đổi và kết quả của một phép benchmark.
2. Tạo **fixture xác định được** bằng seed, kích thước, phân bố và bất biến dữ liệu rõ ràng.
3. Phân biệt chi phí **sinh dữ liệu, dựng chỉ mục, reset state, chạy kernel và xuất kết quả**.
4. Thiết kế hai phép đo có cùng trạng thái ban đầu và cùng khối lượng công việc.
5. Chọn khi nào reset mỗi invocation, mỗi iteration/trial hoặc không cần reset.
6. Nhận diện cache warming, JIT warm-up, GC, branch prediction, NUMA và những hiệu ứng làm kết quả lệch.
7. Viết ví dụ Java 17 có thể đối chiếu tính đúng, rồi chuyển thành benchmark JMH khi cần.
8. Báo cáo số đo có thể tái lập, giải thích rõ những giới hạn và đánh đổi thực tế.

Trọng tâm của bài là **kiểm soát dữ liệu và trạng thái**, không phải đo cho ra con số thấp nhất bằng mọi cách.

## 2. Định nghĩa “một lượt benchmark” trước khi viết mã

Các thuật ngữ được dùng trong bài:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Fixture** | Bộ dữ liệu đầu vào đã xác định | Mảng 100.000 event với seed cố định |
| **Baseline state** | Trạng thái ban đầu của phép xử lý | Bộ đếm theo khóa trước khi cộng sự kiện |
| **Working state** | Bản có thể sửa trong một lượt | `int[] counters` thuộc riêng worker |
| **Invocation** | Một lần gọi phương thức được đo | Chạy kernel xử lý một batch |
| **Iteration** | Một giai đoạn gồm nhiều invocation | Một vòng đo với thời lượng định sẵn |
| **Trial/fork** | Đợt thử độc lập theo harness | Một JVM process riêng của JMH |
| **Warm-up** | Giai đoạn giúp runtime đạt trạng thái vận hành | JIT compile, nạp code và dữ liệu |
| **Reset** | Đưa working state về điều kiện được quy định | Copy baseline trước khi chạy |
| **Oracle** | Cách độc lập kiểm kết quả đúng | Reference implementation hoặc golden output |
| **Metric** | Đại lượng muốn đo | ns/op, rows/s, bytes/op, p95 latency |

Một thí nghiệm có thể chọn **invocation = cập nhật 50.000 sự kiện**, nhưng cũng có thể chọn **invocation = xử lý toàn bộ 100 batch**. Không nên đặt cạnh nhau các con số `ns/op` nếu “op” ở hai phương án không làm cùng lượng công việc.

### 2.1. Bốn lớp câu hỏi thường bị trộn

1. **Correctness:** A và B có tạo cùng kết quả cho cùng dữ liệu không?
2. **Kernel:** Phần xử lý nóng trên dữ liệu đã chuẩn bị tốn bao nhiêu?
3. **End-to-end:** Từ nhận dữ liệu đến ghi kết quả tốn bao nhiêu, gồm parse, build, reset, serialize và I/O?
4. **Operational:** Latency phân vị, throughput, GC, bộ nhớ đỉnh, contention và các giới hạn thực tế ra sao?

Một benchmark chỉ đo kernel **không** cho kết luận rằng toàn hệ thống sẽ nhanh hơn theo cùng tỷ lệ. Ngược lại, một benchmark end-to-end lớn có thể che khuất cơ hội tối ưu của một kernel ngắn.

### 2.2. Mô hình chi phí để đặt giả thuyết

Đối với pipeline tuần tự không chồng lấn:

\[
T_{\mathrm{end\ to\ end}}
\approx T_{\mathrm{generate/load}}
+T_{\mathrm{validate/build}}
+T_{\mathrm{reset}}
+T_{\mathrm{kernel}}
+T_{\mathrm{output/write}}.
\]

Đây là mô hình sơ bộ: trong pipeline song song, I/O và compute có thể overlap nên thời gian thực tế không bằng tổng số học của mọi stage.

Khi đo riêng kernel, cố gắng đặt `T_generate` và `T_reset` **ngoài vùng thời gian đo**. Khi đo end-to-end, phải đưa các bước đó trở lại theo đúng workload sản phẩm. **Không được dùng số “kernel-only” để quảng cáo toàn pipeline.**

## 3. Trước hết phải mô tả dữ liệu đại diện

Một benchmark có thể chạy rất ổn định và hoàn toàn không đại diện production. Ví dụ: toàn bộ event luôn truy cập khóa 0, mọi cờ active đều là true và input đã được sắp sẵn theo khóa. CPU có thể đo một bài toán **nhỏ hơn rất nhiều** so với dữ liệu thực tế có phân bố hỗn hợp.

### 3.1. Bản mô tả workload tối thiểu

Với một job cập nhật bộ đếm từ sự kiện, đặt ra:

~~~text
WorkloadSpec:
  keyCount            : số bộ đếm đích
  eventCount          : số sự kiện trong batch
  activePercent       : tỷ lệ sự kiện cần xử lý
  hotKeyPercent       : tỷ lệ event đánh vào nhóm khóa nóng
  hotKeyCount         : số lượng khóa nóng
  deltaMin / deltaMax : miền tăng bộ đếm
  keyOrder            : random, clustered, sorted hay partitioned
  seed                : hạt giống PRNG
  initialState        : phân bố giá trị bộ đếm ban đầu
  batchSize           : số event mỗi invocation
  concurrency         : số worker và ownership theo key
~~~

Trong ứng dụng DOP, cùng một thuật toán có thể nhanh với dữ liệu liên tục nhưng chậm khi phải **gather/scatter** theo ID ngẫu nhiên. Tương tự, tỷ lệ active 1%, 50% và 99% tạo đặc điểm branch prediction, số lần ghi và traffic bộ nhớ khác nhau.

### 3.2. Các chiều biến thiên đáng thử

| Chiều dữ liệu | Ví dụ mức thử | Tại sao quan trọng |
|---|---|---|
| Kích thước working set | Vừa L1, vừa L3/LLC, vượt LLC | Khác locality và memory bandwidth |
| Số event | 1.000, 100.000, vài triệu | Overhead lặp và hiệu quả batch |
| Phân bố key | Uniform, hot keys, sorted, random | Cache miss và contention |
| Tỷ lệ active | 0%, 1%, 50%, 99%, 100% | Branch và lượng công việc thật |
| Độ dài chuỗi ID | Ngắn, dài, Unicode | Parse, hashing, allocation |
| Tỷ lệ duplicate | Không trùng, lặp nhiều | Set/hash và khả năng gộp |
| Tỷ lệ giá trị lỗi | 0% hoặc mức đo riêng | Validation và error handling |
| Kiểu nguồn | Object rows, primitive arrays, SoA | Footprint, indirection, SIMD |
| Concurrency | 1, 2, 4, 8 worker | Scheduling, false sharing, NUMA |

Các giá trị trên chỉ là **kịch bản cần đo**, không phải khẳng định ngưỡng cache chính xác cho mọi CPU. Working set phải được tính từ số byte và bố trí dữ liệu thực tế, không chỉ từ số phần tử.

### 3.3. Chú ý những kịch bản đặc biệt nhưng không hiếm

- **Dữ liệu toàn số 0:** một số phép tính/nhánh có thể đơn giản hóa bất thường.
- **Mọi cờ active=true:** bỏ qua nhánh khó đoán.
- **Chỉ một key:** kết quả luôn ở cache, khác truy cập rải rác.
- **Dữ liệu sorted sẵn:** loại mất chi phí sắp xếp nếu sản phẩm thực phải sort.
- **Nhiều giá trị trùng:** compression, dedup hoặc hash cache có thể hưởng lợi quá mức.
- **Chuỗi toàn ASCII ngắn:** không đại diện input Unicode dài.
- **Một size vừa đủ cache:** có thể cho kết luận ngược với size vượt cache.

Ngược lại, đừng giả định mọi kịch bản hiếm đều phải có trọng số như nhau. Cần một tập **representative workloads** theo thực tế sản phẩm, kèm stress cases tách riêng.

## 4. Tạo dữ liệu xác định bằng seed

Trong benchmark, sinh dữ liệu ngẫu nhiên thường giúp tránh input quá đơn giản. Nhưng gọi random **bên trong kernel được đo** có thể biến phép đo thành benchmark PRNG thay vì xử lý dữ liệu.

~~~text
NÊN:
  seed cố định -> generate events một lần
               -> validate fixture
               -> chạy A/B trên cùng fixture

KHÔNG NÊN:
  mỗi lượt A -> sinh event ngẫu nhiên -> chạy A
  mỗi lượt B -> sinh event ngẫu nhiên khác -> chạy B
~~~

### 4.1. Reproducibility và variability là hai mục tiêu khác nhau

- **Cùng seed, cùng thuật toán sinh, cùng tham số** giúp chạy lại một ca để điều tra.
- **Nhiều seed được ghi nhận** giúp kiểm tra kết luận không phụ thuộc một bộ dữ liệu may mắn.
- **Golden fixture cố định** giúp kiểm tính đúng qua thay đổi implementation/runtime.

Seed cố định không tự bảo đảm bit-for-bit giống nhau **qua mọi thư viện PRNG, ngôn ngữ hoặc phiên bản**. Nếu cần long-term reproducibility giữa nhiều hệ thống, lưu đặc tả generator chi tiết hoặc một bộ fixture chuẩn có checksum/version; đừng phụ thuộc ngầm vào implementation có thể thay đổi.

### 4.2. Một quy tắc quan trọng: không sinh dữ liệu từ kết quả

Nếu lượt đầu sinh `events` từ `state` sau khi A cập nhật, còn lượt B sinh `events` từ state khác, A và B đang giải hai bài toán khác nhau. Nguồn event phải được **cố định và tách khỏi working state**.

Một thiết kế tốt có:

~~~text
Fixture (read-only, shared):
  eventKeyIds[]
  increments[]
  enabledFlags[]
  baselineCounters[]

Working data (per invocation/worker):
  counters[]  <- reset từ baselineCounters[]
~~~

**Không trộn mảng source với mảng output.** Một mảng `int[]` có thể thay đổi là dữ liệu hợp lệ để tối ưu, miễn owner và vòng đời được định nghĩa. Nhưng làm mutation ngay trên fixture dùng chung khiến lần chạy sau không còn đầu vào ban đầu.

## 5. Reset là phần của hợp đồng thí nghiệm

Giả sử kernel cập nhật:

\[
c_{k_i} \leftarrow c_{k_i} + \delta_i
\quad \text{nếu sự kiện } i \text{ được bật}.
\]

Nếu `c` là mảng mutable và mỗi invocation dùng lại nó:

~~~text
Ban đầu: counters = [10, 20, 30]
Batch:   add(0, 2), add(2, 1)

Lượt 1:  [12, 20, 31]
Lượt 2:  [14, 20, 32]  <-- không còn cùng trạng thái
Lượt 3:  [16, 20, 33]
~~~

Có thể thỉnh thoảng kết quả vẫn đúng theo **bài toán khác** (tích lũy ba batch). Nhưng nếu mục tiêu là đo **thời gian cập nhật một batch trên một baseline cố định**, không reset đã làm sai phép đo.

### 5.1. Ba cách đặt lại trạng thái

| Cách reset | Phù hợp khi | Đánh đổi |
|---|---|---|
| `Arrays.fill(state, 0)` | Baseline đúng là toàn số 0 | Không giữ giá trị ban đầu khác 0 |
| `System.arraycopy(baseline, ..., working, ...)` | Cần phục hồi snapshot xác định | Copy O(number of counters), làm nóng cache |
| Tạo state mới mỗi lần | Cần fresh object graph | Thêm allocation/GC nếu đo kernel-only |
| Undo log để đảo các thay đổi | Chỉ ít phần tử đổi, có logic undo an toàn | Thêm bookkeeping, có thể làm sai khi duplicate |
| Copy-on-write/persistent structure | Bản ghi bất biến, nhiều snapshot | Allocation và truy cập khác với mutable array |
| Một process/fixture mới | Cần trạng thái môi trường thật sạch | Rất tốn và không áp dụng per invocation nhỏ |

Trong cùng workload, reset bằng `fill(0)` chỉ tương đương copy baseline nếu baseline đúng bằng 0. Reset bằng `new int[N]` vừa đặt lại state vừa cấp phát buffer, có thể khiến kết quả phản ánh GC nhiều hơn kernel.

### 5.2. Không reset những gì không thay đổi

Một kernel chỉ đọc `int[] scores` và tính tổng không cần copy scores trước mỗi lần chạy, nếu không writer nào sửa mảng đó. Copy chỉ làm tăng chi phí và làm nóng cache mà không cải thiện fairness.

**Nguyên tắc:** xác định chính xác tập trạng thái **bị viết**; reset hoặc cấp lại những phần này khi contract yêu cầu. Đừng copy mọi input một cách máy móc.

### 5.3. Reset nằm ngoài hay trong vùng đo?

Nếu câu hỏi là “kernel cộng sự kiện trên state đã chuẩn bị nhanh đến đâu”, setup/reset nên nằm **ngoài phần được bấm giờ**.

Nếu sản phẩm thực cần cấp phát/khởi tạo state mới cho **mỗi request**, chi phí đó là một phần của end-to-end operation và phải được đo trong phép đo **toàn pipeline**.

Giữ hai con số riêng:

~~~text
Kernel-only:   reset -> [start timer, update, stop timer]

End-to-end:    [start timer, load/reset, update, output, stop timer]
~~~

Một tối ưu giảm 20% kernel time nhưng làm tăng 50% chi phí reset có thể thua ở thực tế. Vì vậy không công bố kernel-only như tốc độ request thực.

## 6. Tính cục bộ của reset cũng là biến thử nghiệm

`System.arraycopy` và `Arrays.fill` thường truy cập bộ nhớ tuần tự. Chúng có thể:

- Làm nóng những cache line của `workingCounters` ngay trước khi kernel.
- Ghi thêm một lượng byte lớn vào memory subsystem.
- Tăng khả năng dữ liệu khác bị đẩy khỏi cache.
- Thay đổi trạng thái cache/TLB/NUMA so với workload sản phẩm.

Đặt reset ngoài timer **không làm cho ảnh hưởng cache biến mất**. Nó chỉ loại phần thời gian reset trực tiếp khỏi con số đo.

### 6.1. Đo warm cache và cold-ish cache là hai thí nghiệm khác nhau

Nếu sản phẩm xử lý nhiều batch liên tiếp trên cùng state, dữ liệu nóng trong cache có thể phản ánh thực tế. Nếu mỗi request truy cập một dataset rất lớn và hiếm khi lặp lại, một benchmark luôn reset rồi đọc lại ngay có thể quá lạc quan.

Không nên gọi `System.gc()` hoặc ngủ vài millisecond rồi tự tuyên bố cache đã lạnh. GC không phải cơ chế xóa CPU cache đáng tin cậy, và sleep còn thay đổi CPU frequency/scheduling.

Để nghiên cứu locality:

- Thử working sets lớn hơn cache được quan tâm.
- Đo random và sequential access bằng nhiều size.
- Nếu cần thử trạng thái cache lạnh có kiểm soát, dùng phương pháp cache-thrashing/đo phần cứng phù hợp và báo rõ cách làm.
- Tách tác động của reset/copy khỏi tác động của kernel.
- Dùng profiler/hardware counters khi cần kết luận về cache misses hoặc memory bandwidth.

### 6.2. NUMA và first-touch

Với working set lớn trên máy nhiều NUMA nodes, **thread nào chạm trang bộ nhớ đầu tiên** có thể ảnh hưởng vị trí cấp phát trang vật lý theo OS/chính sách NUMA. Nếu benchmark reset trên một thread nhưng kernel chạy ở worker thuộc node khác, latency có thể khác trường hợp reset và compute cùng node.

Để so công bằng, ghi rõ thread count/affinity, cách khởi tạo buffer và policy NUMA; tránh chạy A trên node khác B rồi gán chênh lệch cho thuật toán.

## 7. Ví dụ Java 17 đầy đủ: tạo fixture một lần, reset trước từng lượt

Ta mô phỏng một batch event tăng bộ đếm theo khóa. Dữ liệu sự kiện được lưu ở ba mảng primitive riêng:

- `keyIds[i]` là index bộ đếm cần tăng.
- `deltas[i]` là lượng tăng nguyên dương.
- `enabled[i]` là 0 hoặc 1 để bật/tắt sự kiện.

`baselineCounters` là snapshot dùng để reset; `workingCounters` là mảng được kernel cập nhật. Các sự kiện không có side effect ngoài việc tăng counter đã chọn.

### 7.1. Hai cách xử lý cần so

Phiên bản A dùng một vòng lặp đơn giản có nhánh:

~~~java
for (int i = 0; i < events; i++) {
    if (enabled[i] != 0) {
        counters[keyIds[i]] += deltas[i];
    }
}
~~~

Phiên bản B **mở vòng lặp theo nhóm bốn sự kiện**. Cả hai phải áp dụng các sự kiện **theo cùng thứ tự**, và phải cho ra mảng kết quả giống nhau.

Không khẳng định B nhanh hơn A: JVM có thể tự unroll A, chi phí gọi helper có thể được inline hoặc không, và branch/memory bandwidth có thể là nút thắt thật. Mục đích là minh họa **phép so công bằng**.

### 7.2. Toàn bộ mã `StableWorkloadDemo.java`

~~~java
import java.util.Arrays;
import java.util.SplittableRandom;

public final class StableWorkloadDemo {
    private StableWorkloadDemo() {}

    // Sink chỉ được dùng sau vùng timer để tránh kết quả bị bỏ.
    private static volatile long observedChecksum;

    static final class Fixture {
        final int[] keyIds;
        final int[] deltas;
        final byte[] enabled;
        final int[] baselineCounters;

        Fixture(int[] keyIds, int[] deltas, byte[] enabled,
                int[] baselineCounters) {
            this.keyIds = keyIds;
            this.deltas = deltas;
            this.enabled = enabled;
            this.baselineCounters = baselineCounters;
        }
    }

    static Fixture makeFixture(
            int keyCount,
            int eventCount,
            int activePercent,
            int hotPercent,
            long seed) {
        if (keyCount <= 0 || eventCount < 0 ||
            activePercent < 0 || activePercent > 100 ||
            hotPercent < 0 || hotPercent > 100) {
            throw new IllegalArgumentException("Invalid spec");
        }

        SplittableRandom random = new SplittableRandom(seed);
        int[] baseline = new int[keyCount];
        for (int k = 0; k < keyCount; k++) {
            baseline[k] = random.nextInt(10, 101);
        }

        int[] ids = new int[eventCount];
        int[] deltas = new int[eventCount];
        byte[] enabled = new byte[eventCount];
        int hotKeys = Math.min(16, keyCount);

        for (int i = 0; i < eventCount; i++) {
            // hotPercent% event đánh vào nhóm hotKeys khóa đầu.
            boolean hot = random.nextInt(100) < hotPercent;
            ids[i] = hot
                ? random.nextInt(hotKeys)
                : random.nextInt(keyCount);
            deltas[i] = random.nextInt(1, 4);
            enabled[i] = (byte) (
                random.nextInt(100) < activePercent ? 1 : 0
            );
        }
        return new Fixture(ids, deltas, enabled, baseline);
    }

    static void applyBranchy(Fixture f, int[] counters) {
        for (int i = 0; i < f.keyIds.length; i++) {
            if (f.enabled[i] == 1) {
                counters[f.keyIds[i]] += f.deltas[i];
            }
        }
    }

    private static void applyOne(
            Fixture f, int[] counters, int i) {
        if (f.enabled[i] == 1) {
            counters[f.keyIds[i]] += f.deltas[i];
        }
    }

    static void applyUnrolled4(Fixture f, int[] counters) {
        int n = f.keyIds.length;
        int i = 0;
        for (; i + 3 < n; i += 4) {
            applyOne(f, counters, i);
            applyOne(f, counters, i + 1);
            applyOne(f, counters, i + 2);
            applyOne(f, counters, i + 3);
        }
        for (; i < n; i++) {
            applyOne(f, counters, i);
        }
    }

    static long checksum(int[] counters) {
        // Hash kiểm tra quan sát kết quả, KHÔNG là checksum bảo mật.
        long acc = 0x9E3779B97F4A7C15L;
        for (int i = 0; i < counters.length; i++) {
            acc = 31L * acc + counters[i];
        }
        return acc;
    }

    // Timer chỉ ôm kernel; reset và quan sát kết quả ở ngoài.
    private static long timeOne(
            Fixture f, int[] working, boolean unrolled) {
        System.arraycopy(
            f.baselineCounters, 0,
            working, 0, f.baselineCounters.length
        );

        long started = System.nanoTime();
        if (unrolled) {
            applyUnrolled4(f, working);
        } else {
            applyBranchy(f, working);
        }
        long elapsed = System.nanoTime() - started;

        observedChecksum = checksum(working);
        return elapsed;
    }

    private static double medianMicros(long[] samples) {
        long[] sorted = samples.clone();
        Arrays.sort(sorted);
        int n = sorted.length;
        double medianNs = n % 2 == 1
            ? sorted[n / 2]
            : (sorted[n / 2 - 1] + (double) sorted[n / 2]) / 2.0;
        return medianNs / 1_000.0;
    }

    private static void check(boolean ok, String description) {
        if (!ok) throw new AssertionError(description);
    }

    public static void main(String[] args) {
        final int keys = 4096;
        final int events = 200_000;
        final int warmupRounds = 100;
        final int measurementPairs = 40;

        Fixture f = makeFixture(keys, events, 65, 75, 20261213L);
        int[] a = new int[keys];
        int[] b = new int[keys];

        // Correctness phải PASS trước khi so thời gian.
        System.arraycopy(f.baselineCounters, 0, a, 0, keys);
        System.arraycopy(f.baselineCounters, 0, b, 0, keys);
        applyBranchy(f, a);
        applyUnrolled4(f, b);
        check(Arrays.equals(a, b), "Different final state");

        // Chứng minh tại sao không reset là sai workload.
        int[] stale = a.clone();
        applyBranchy(f, stale); // Cộng thêm một lần nữa.
        check(!Arrays.equals(a, stale),
              "Expected repeated updates to change state");

        // Cả warm-up lẫn measurement đều reset trước mỗi kernel.
        for (int i = 0; i < warmupRounds; i++) {
            timeOne(f, a, false);
            timeOne(f, b, true);
        }

        long[] timesA = new long[measurementPairs];
        long[] timesB = new long[measurementPairs];
        for (int i = 0; i < measurementPairs; i++) {
            // Xen kẽ thứ tự đo để giảm thiên lệch do drift.
            if ((i & 1) == 0) {
                timesA[i] = timeOne(f, a, false);
                timesB[i] = timeOne(f, b, true);
            } else {
                timesB[i] = timeOne(f, b, true);
                timesA[i] = timeOne(f, a, false);
            }
            check(Arrays.equals(a, b),
                  "Result mismatch after a paired run");
        }

        System.out.println("PASS; resultChecksum=" +
                           checksum(a));
        System.out.println("A median us=" + medianMicros(timesA));
        System.out.println("B median us=" + medianMicros(timesB));
        System.out.println("sink=" + observedChecksum);
    }
}
~~~

Chạy bằng JDK 17 trở lên:

~~~bash
javac --release 17 StableWorkloadDemo.java
java StableWorkloadDemo
~~~

Kết quả phải bắt đầu bằng `PASS`. **Không có con số median cố định**: máy tính, CPU, phiên bản JVM/JIT, thermal state và tải nền khác nhau cho thời gian khác nhau. Đây chỉ là chương trình minh họa cách kiểm soát dữ liệu và reset, **không phải thay thế JMH hoặc công bố một kết quả benchmark chính thức**.

### 7.3. Đọc ví dụ theo trách nhiệm dữ liệu

| Đoạn mã | Trách nhiệm | Nằm trong timer? |
|---|---|---|
| `makeFixture` | Sinh dữ liệu một lần theo seed và tham số | Không |
| `baselineCounters` | Snapshot trạng thái ban đầu | Không bị sửa |
| `System.arraycopy` | Reset working state theo baseline | Không |
| `applyBranchy` / `applyUnrolled4` | Thực hiện đúng một batch | Có |
| `checksum` | Khiến kết quả được quan sát | Không |
| `Arrays.equals` | Kiểm kết quả A/B | Không |
| `medianMicros` | Thống kê mẫu thời gian | Không |

Không dùng cùng một mảng `a` và `b` cho cả hai phương án; mỗi phương án có working state riêng. Không thay đổi `keyIds`, `deltas` hoặc `enabled` khi chạy benchmark.

### 7.4. Điều gì được cố định và điều gì vẫn thay đổi?

Được cố định:

- Seed `20261213`, số event, số key, tỷ lệ enabled và nhóm key nóng.
- Dữ liệu thực tế trong ba mảng event.
- Baseline counters và thuật toán xác nhận kết quả.
- Số vòng warm-up và số cặp đo.

Vẫn có thể thay đổi:

- Thời gian JIT compile/GC và lịch OS.
- CPU frequency và cache state.
- Tác động của reset vừa chạm vào mảng.
- Mức JVM tối ưu hóa helper `applyOne`.
- Runtime noise và CPU contention.

Vì vậy, kết quả của ví dụ chỉ đáng dùng để **học cách tổ chức thí nghiệm**, chưa đủ điều kiện kết luận một cách triển khai luôn nhanh hơn cách khác.

### 7.5. Giới hạn chính xác của phép đo minh họa

`System.nanoTime()` đo thời gian trôi qua giữa hai mốc, không tự bảo đảm mọi yếu tố đều ổn định. Những vấn đề:

- Code warm-up chạy trong cùng process, không có **fork** độc lập để tách profile JIT.
- Không thu bytes allocated/op, GC pause hoặc thông tin profiling.
- Không điều khiển CPU affinity, NUMA và background load.
- Số vòng/time window được cố định thủ công, không tối ưu cho mọi cỡ workload.
- `checksum` được tính **sau timer** để quan sát state; benchmark thực tế cần harness chống dead-code elimination chặt chẽ hơn.
- Reset trước timer có thể làm nóng cache và bỏ qua chi phí copy thực tế.
- Median của 40 invocation không phải phân bố latency p95 của request production.

Nếu một kernel quá ngắn, chi phí đọc clock và overhead của framework có thể cùng bậc với công việc; cần tăng số thao tác mỗi invocation hoặc dùng harness chuyên dụng.

## 8. Ba biến thể thí nghiệm khác nhau từ cùng code

Thay đổi **đúng một hoặc một nhóm biến đã mô tả**, ghi lại điều chỉnh và chạy lại:

| Thí nghiệm | Cấu hình | Câu hỏi |
|---|---|---|
| **A. Chỉ kernel** | Fixture cố định, reset ngoài timer | Code xử lý event tốn bao nhiêu? |
| **B. Kernel + reset** | Đưa copy baseline vào timer | Mỗi batch thực phải phục hồi state tốn bao nhiêu? |
| **C. End-to-end** | Sinh/parse, validate, reset, xử lý, output trong timer | Tổng chi phí của một request/job thế nào? |

So sánh các phương án **chỉ khi chúng cùng hoàn thành phạm vi công việc**:

~~~text
Không hợp lệ:
  A: chỉ cộng event
  B: cộng event + tính checksum + ghi JSON

Hợp lệ:
  A: cộng event từ cùng baseline
  B: cộng event từ cùng baseline
  Cả hai verify kết quả sau timer
~~~

Nếu production nhận dữ liệu dưới dạng AoS object nhưng phương án B cần đổi sang SoA, có thể báo **hai số đo**: kernel trên SoA và toàn pipeline gồm chuyển AoS → SoA. Điều này giúp thấy conversion có được hoàn vốn hay không.

### 8.1. Cùng output không phải lúc nào cùng ngữ nghĩa

Hai kernel A/B trong ví dụ cùng mảng kết quả khi chạy tuần tự. Nhưng một phiên bản **ghi cả vị trí của event disabled** (ví dụ biến một nhánh skip thành một phép cộng 0) có thể tạo thêm memory writes. Trong chương trình đa luồng hoặc khi có observer, số lần ghi khác nhau có thể ảnh hưởng races/coherence.

Do đó, khi tối ưu cho concurrency, chỉ so giá trị mảng cuối **chưa đủ**; cần chứng minh thứ tự tác dụng phụ, quyền sở hữu và các ràng buộc đồng thời vẫn tương đương.

### 8.2. Dữ liệu “đã hợp lệ” và dữ liệu raw cần benchmark riêng

Trong mã ví dụ, `Fixture` được tạo từ generator đáng tin cậy nên key luôn nằm trong miền, delta dương, enabled là 0/1. Kernel không lặp validation.

Nếu hệ thống thực nhận JSON/bytes từ mạng, cần một benchmark **parse + validate** riêng và benchmark **end-to-end** có cả validation. Không lấy số kernel trên mảng sạch để suy ra hiệu năng của việc tiếp nhận dữ liệu không tin cậy.

## 9. Chọn phạm vi reset: trial, iteration hay invocation?

Đây là câu hỏi cốt lõi của bài học. Một benchmark harness như **JMH** tổ chức việc đo thành nhiều tầng, và reset ở tầng nào phụ thuộc ngữ nghĩa thao tác.

| Trạng thái/việc chuẩn bị | Setup theo trial | Setup theo iteration | Setup theo invocation |
|---|---|---|---|
| Tạo fixture cố định | Thường phù hợp | Chỉ khi muốn đổi fixture theo iteration | Thường không phù hợp cho kernel-only |
| Warm-up JIT trên fixture | Có thể dùng fixture cũ | Có thể làm mới dữ liệu | Có thể reset working state |
| Reset mutable counters trước mỗi benchmark call | **Không đủ** nếu call có ghi | **Không đủ** nếu iteration có nhiều call | Phù hợp về mặt ngữ nghĩa |
| Đổi seed nhằm thử phân bố khác | Đặt như tham số trial/fork | Có thể dùng kế hoạch tường minh | Không đổi ngẫu nhiên tùy tiện |
| Tạo buffer mới cho mỗi request thực | Không phản ánh chi phí request | Có thể thiếu chi phí mỗi request | Đưa vào body end-to-end |
| Cache chỉ nên khởi tạo một lần | Có thể đúng | Có thể đo sai warm/cold behavior | Có thể phá mục tiêu đo |

**Sai lầm thường gặp:** dùng setup theo iteration để tạo state chỉ một lần, rồi để method benchmark cập nhật cùng state trong hàng nghìn lần gọi của iteration. Lúc đó mỗi invocation có baseline khác, dù iteration mới khởi tạo lại.

### 9.1. Khi nào không cần reset?

Nếu benchmark gọi một hàm thuần:

~~~java
static long sum(int[] values) {
    long total = 0;
    for (int v : values) total += v;
    return total;
}
~~~

thì `values` không bị sửa và có thể dùng lại qua nhiều invocation. Nhưng nếu `values` là một view trên buffer mà thread khác sửa, nó **không còn là input bất biến**, dù bản thân `sum` chỉ đọc.

### 9.2. Khi nào reset một lần mỗi iteration có chủ đích?

Giả sử sản phẩm thật là **trình mô phỏng liên tục**: invocation 1 mô phỏng tick 1, invocation 2 tiếp tục tick 2. Lúc đó **không reset** giữa các tick chính là workload.

Có thể reset mỗi iteration để đo một lần mô phỏng dài, nhưng phải định nghĩa:

~~~text
Một iteration = 1 run gồm 10.000 ticks liên tiếp.
Mỗi tick phụ thuộc trạng thái tick trước.
~~~

Khi báo cáo thời gian, phải nói đây là benchmark **chuỗi stateful ticks**, không phải 10.000 lần xử lý cùng snapshot ban đầu.

### 9.3. Ghi rõ thông số bên cạnh kết quả

Một nhãn benchmark hữu ích:

~~~text
name: counter-update-invocation-reset
input: immutable SoA fixture
working: one owned int[] per worker
reset: copy baseline before every call, outside timed body
operation: apply 200,000 events
output: final counters, checked against reference
cache: likely warmed by reset; not a cold-cache benchmark
~~~

Nhờ nhãn này, người khác không so nhầm với bài test không reset hoặc bài test mỗi call chỉ xử lý 1 event.

## 10. JMH: tổ chức fixture, reset và kết quả được quan sát

**Java Microbenchmark Harness (JMH)** thường thích hợp hơn phép đo `System.nanoTime()` thủ công cho kernel JVM nhỏ. JMH hỗ trợ fork JVM, warm-up, measurement iteration, parameterization và các cách giữ kết quả không bị compiler loại bỏ.

Đây là **khung JMH** minh họa cùng logic ở mục 7, không phải mã độc lập chỉ cần `javac --release 17`: dự án phải có dependency và plugin/cấu hình JMH phù hợp.

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Threads(1)
public class CounterBench {

    @State(Scope.Thread)
    public static class Data {
        @Param({"4096", "131072"})
        public int keyCount;

        @Param({"10000", "200000"})
        public int eventCount;

        @Param({"20", "80"})
        public int activePercent;

        @Param({"17", "42"})
        public long seed;

        StableWorkloadDemo.Fixture fixture;
        int[] working;

        @Setup(Level.Trial)
        public void createFixture() {
            fixture = StableWorkloadDemo.makeFixture(
                keyCount, eventCount, activePercent, 75, seed
            );
            working = new int[keyCount];
        }

        @Setup(Level.Invocation)
        public void resetWorking() {
            System.arraycopy(
                fixture.baselineCounters, 0,
                working, 0, keyCount
            );
        }
    }

    @Benchmark
    public long branchy(Data d) {
        StableWorkloadDemo.applyBranchy(d.fixture, d.working);
        // Kiểm tra trên mảng là O(keyCount), đang nằm TRONG body.
        return StableWorkloadDemo.checksum(d.working);
    }

    @Benchmark
    public long unrolled(Data d) {
        StableWorkloadDemo.applyUnrolled4(
            d.fixture, d.working
        );
        return StableWorkloadDemo.checksum(d.working);
    }
}
~~~

Giải thích thiết kế:

- `@State(Scope.Thread)` giúp mỗi worker thread có fixture/working state riêng theo cách JMH tổ chức state.
- `@Param` giúp chạy **cùng tập thông số** cho hai biến thể; dữ liệu không được đổi khác theo tên benchmark.
- `@Setup(Level.Trial)` tạo events một lần cho một thử nghiệm, ngoài method được đo.
- `@Setup(Level.Invocation)` reset counter trước **mỗi invocation**, để cả hai method nhận trạng thái ban đầu giống nhau.
- `return checksum(...)` giúp kết quả được dùng bởi harness, nhưng cũng **thêm chi phí O(keyCount) vào số thời gian đo**. Điều này công bằng nếu cả hai cùng tính checksum, nhưng có thể che chênh lệch kernel khi số key lớn.

**Cảnh báo về setup Level.Invocation:** setup rất thường xuyên có overhead và có thể ảnh hưởng benchmark nhỏ; copy baseline cũng làm nóng cache trước khi method chạy. Không nên đọc điểm `ns/op` mà không xem chi phí/ảnh hưởng của setup. JMH hỗ trợ định nghĩa lifecycle, **không làm biến mọi thiết kế thí nghiệm thành phép đo hoàn hảo**.

### 10.1. Cách tránh checksum che kernel

Có một số cách thiết kế tùy mục tiêu:

1. **Benchmark cả kernel + checksum** như ví dụ, ghi rõ phạm vi. Dễ quan sát kết quả nhưng có overhead so kết quả.
2. **Dùng Blackhole** theo cách harness khuyến nghị để bảo đảm output state được quan sát; xem lại khả năng compiler tối ưu stores khi chỉ tiêu thụ tham chiếu.
3. Thiết kế kernel trả một scalar phụ thuộc vào toàn bộ kết quả, có cùng ngữ nghĩa trong A/B. Không tự thêm phép tính không thuộc workload mà chỉ một biến thể phải chịu.
4. So riêng **time kernel-only** và **time verification**, giữ một bài test tính đúng đầy đủ ngoài benchmark.

Không đặt `Arrays.equals`, assertion, in/log I/O bên trong mỗi invocation chỉ vì muốn kiểm correctness. Hãy **kiểm trước**, và có kiểm lại theo chu kỳ hoặc qua output được tiêu thụ, không biến benchmark thành bài test assertion.

### 10.2. JMH cũng cần chạy nhiều lần độc lập

Các fork riêng giúp giảm phụ thuộc JIT profile của một JVM process, nhưng không loại hết thermal drift, background load hoặc cách CPU cấp tài nguyên. Phải báo JDK version, collector, heap flags, CPU, số core/thread và tham số. Nếu kết luận phụ thuộc chênh lệch vài phần trăm, nên có thêm nhiều lần lặp và interval/đánh giá thống kê phù hợp.

### 10.3. Đo end-to-end riêng

Nếu mục tiêu thật là tính **reset + kernel + kết quả**, hãy tạo một benchmark khác mà method được đo làm toàn bộ:

~~~java
// Minh họa method cho một benchmark tách riêng:
@Benchmark
public long branchyEndToEnd(Data d) {
    int[] fresh = d.fixture.baselineCounters.clone();
    StableWorkloadDemo.applyBranchy(d.fixture, fresh);
    return StableWorkloadDemo.checksum(fresh);
}
~~~

**Không ghép method này vào đúng class benchmark có `@Setup(Level.Invocation)` reset cùng `working` rồi suy rằng đây là chi phí đầy đủ**: setup invocation vẫn diễn ra trước method và có thể ảnh hưởng cache. Muốn đo riêng end-to-end, nên có class/state không dùng reset invocation không cần thiết, và định nghĩa phần nào tính trong timed operation.

### 10.4. Vì sao không reset bằng `@Setup(Level.Iteration)` cho ví dụ này?

`@Setup(Level.Iteration)` được gọi một lần ở đầu giai đoạn đo, nhưng JMH thường chạy nhiều lần method benchmark trong cùng iteration. Nếu method làm tăng `working` mỗi lần, kết quả của lần thứ k phụ thuộc k−1; không còn cùng workload. Reset phải đi cùng **đơn vị công việc được định nghĩa**, chứ không tự chọn lifecycle ít overhead nhất.

## 11. Warm-up: chuẩn bị runtime nhưng không làm “bẩn” phép đo

JVM có JIT, inlining, profile-guided optimization và garbage collector. Những lần đầu của một method có thể bao gồm interpret, class loading hoặc compilation; benchmark thường cần warm-up.

Nhưng **warm-up cũng là các lần gọi thật**. Nếu method ghi vào state:

~~~text
Fixture v0: counters=[1,2,3]
warm-up #1 -> [3,2,3]
warm-up #2 -> [5,2,3]
measurement #1 -> [7,2,3]
~~~

Mọi measurement sau đó nhận state khác với baseline định nghĩa. Vì vậy, khi chọn reset mỗi invocation, **phải reset cả warm-up**, không chỉ measurement.

### 11.1. Warm-up bao nhiêu là đủ?

Không có một số lượt thích hợp cho mọi workload. Quan sát:

- Có độ dốc rõ giữa đầu và cuối warm-up không?
- Allocation/GC profile đã ổn định chưa?
- Có pha JIT compilation sau lúc bắt đầu đo không?
- Có những biến thể ít được gọi khiến code path chưa được warm-up không?
- Với benchmark rất lớn, một invocation đã chạy lâu; với kernel nhỏ, nhiều invocation mới đủ.

Nếu kết quả vẫn thay đổi theo iteration, hãy tăng phạm vi quan sát và báo lại biến thiên thay vì chọn điểm tốt nhất.

### 11.2. Warm-up sai distribution vẫn tạo profile sai

Nếu warm-up có 100% enabled và measurement có 1% enabled, branch frequency và profile có thể khác. Nếu warm-up chỉ có khóa nóng nhưng measurement truy cập ngẫu nhiên, cache/JIT profile sẽ không đại diện.

Có thể cố ý nghiên cứu **profile shift** (thay phân bố workload giữa thời điểm chạy), nhưng phải ghi thành một thí nghiệm khác. Với mục tiêu steady-state, thường warm-up bằng **cùng kiểu dữ liệu** và tham số như measurement.

### 11.3. GC của các lượt trước

Một lần đo có thể trùng với GC do **allocation của warm-up hoặc setup trước đó**. Đó là phần hành vi thực tế của JVM nhưng có thể làm nhiễu câu hỏi kernel-only. Hãy xem JFR/GC logs và allocated bytes/op, thay vì xóa mọi sample lâu mà không có chính sách xác định trước.

Không mặc định gọi `System.gc()` trước từng invocation: lời gọi này không hứa GC sẽ diễn ra ngay, có thể bị vô hiệu hoặc gây pause mạnh, và chắc chắn thay đổi môi trường đo.

## 12. Đo phép tính thuần và phép xử lý có trạng thái khác nhau

Một hàm thuần:

~~~java
static long countEnabled(byte[] enabled) {
    long count = 0;
    for (byte e : enabled) count += (e == 1 ? 1 : 0);
    return count;
}
~~~

chỉ đọc `enabled` và trả một scalar. Có thể gọi lại trên cùng fixture khi không có ai sửa mảng; **không cần reset**.

Một hàm mutable:

~~~java
static void updateCounters(
    int[] counters, int[] ids, int[] delta
) {
    for (int i = 0; i < ids.length; i++) {
        counters[ids[i]] += delta[i];
    }
}
~~~

cần working state độc lập và reset theo hợp đồng nếu muốn đo cùng một batch trên cùng baseline.

### 12.1. Hàm có vẻ đọc nhưng thực ra ghi cache

Một đối tượng `getScore()` có thể **lazy-initialize cache** ở lần đầu. Lượt đầu chậm hơn, các lượt sau nhanh hơn:

~~~text
first access: parse/compute/cache result
next access:  read cached result
~~~

Hai kịch bản đều có giá trị:

- **Cold-cache:** mỗi request mới xây cache một lần.
- **Warm-cache:** nhiều request tái dùng cache đã có.

Đừng gọi benchmark warm-cache là chi phí parse ban đầu, hoặc benchmark cold-cache là throughput ổn định của cache lâu sống. Nếu reset cache, phải xác định tác động của reset tới object graph/GC.

### 12.2. State trong dữ liệu phụ cũng cần reset

Một kernel có thể sửa nhiều hơn mảng kết quả:

- Bảng hash lưu index.
- Free list/pool object.
- PRNG state.
- Bitmap “visited”.
- Thread-local scratch.
- Cache/lookup table.
- Counter thống kê hoặc global singleton.

Nếu chỉ reset `counters` mà `visited[]` từ lượt trước vẫn có bit 1, thuật toán B có thể ít làm việc hơn lần đầu. Hãy lập **bản đồ mọi trạng thái bị ghi** rồi quyết định reset từng loại.

## 13. Đảo thứ tự đo để giảm thiên lệch thời gian

Thứ tự A rồi B ở mọi vòng có thể khiến B luôn chạy:

- Sau khi A vừa làm nóng cache.
- Sau khi JVM đã compile thêm code.
- Khi CPU đang nóng hơn và hạ clock.
- Trong giai đoạn GC hoặc background load khác.

Vì vậy, **thứ tự đo** cũng là biến thí nghiệm.

### 13.1. Paired measurements

Một chiến lược đơn giản:

~~~text
Pair 1: reset A -> A; reset B -> B
Pair 2: reset B -> B; reset A -> A
Pair 3: reset A -> A; reset B -> B
Pair 4: reset B -> B; reset A -> A
~~~

Một chiến lược khác là **ABBA** theo block để cân bằng drift gần tuyến tính:

~~~text
Block 1: A, B, B, A
Block 2: B, A, A, B
~~~

Mỗi lời gọi vẫn phải nhận đúng baseline; không lấy state sau lời gọi trước để tiết kiệm reset. Với benchmark harness/fork, chọn cách phân bố và báo rõ phương pháp. Không tuyên bố đảo thứ tự loại bỏ hoàn toàn cache interaction hoặc thermal drift.

### 13.2. Cặp đo cho phép phân tích khác biệt có điều kiện

Nếu cùng một fixture/seed và mỗi cặp chỉ khác thuật toán, có thể tính:

\[
R_i = \frac{T_{A,i}}{T_{B,i}}.
\]

`R_i > 1` nghĩa là B nhanh hơn A trong cặp thứ i theo phạm vi timer, với số lớn hơn là chênh lệch lớn hơn. Nhưng nếu `T` gần độ phân giải clock hoặc nhiều noise, ratio trở nên không ổn định. Hãy báo median/độ phân tán, số mẫu và cách ghép cặp, không chỉ lấy **tỷ số của hai sample tốt nhất**.

### 13.3. Tránh selection bias

Không chạy 100 lần rồi chỉ công bố **lần nhanh nhất của B** và **median của A**. Không loại các sample “chậm” nếu chưa có quy tắc outlier công bố trước và lý do có căn cứ. Phép đo bị ảnh hưởng GC hoặc scheduler có thể vẫn phản ánh workload vận hành.

Khi cần dự đoán latency người dùng, các phân vị `p50`, `p95`, `p99` trên request workload đại diện có ý nghĩa khác median của microbenchmark invocation. Không hoán đổi chúng.

## 14. Bảo đảm tính đúng trước khi so hiệu năng

Một phương án nhanh hơn vì **bỏ mất công việc** là một lỗi, không phải một tối ưu. Khi benchmark dữ liệu đã được biến đổi, ta nên kiểm:

1. Hai thuật toán nhận **chính xác cùng fixture** và baseline.
2. Số event được xử lý, điều kiện lọc và thứ tự tính toán theo hợp đồng giống nhau.
3. Kết quả cuối tương đương theo **tiêu chí giá trị nghiệp vụ**, không chỉ trùng một hash có thể collision.
4. Không có tác dụng phụ khác như ghi DB, tạo event, thay đổi global cache hoặc mutation vào input.
5. Input buffer không bị một phương án vô tình ghi vào và làm sai lượt sau.
6. Những giá trị biên (0 event, tất cả disabled, key nóng, batch rất lớn) cũng đúng.

### 14.1. Oracle độc lập quan trọng hơn chỉ so A với B

Nếu A và B cùng dùng một helper xử lý sai điều kiện enabled, `Arrays.equals(A, B)` vẫn PASS. Để tránh lỗi đồng dạng, có thể có một **reference implementation độc lập** đơn giản hơn:

~~~java
static int[] expectedByReference(
    StableWorkloadDemo.Fixture f
) {
    int[] expected = f.baselineCounters.clone();
    for (int i = 0; i < f.keyIds.length; i++) {
        int eventIsEnabled = f.enabled[i];
        if (eventIsEnabled != 0) {
            int id = f.keyIds[i];
            int increment = f.deltas[i];
            expected[id] = Math.addExact(
                expected[id], increment
            );
        }
    }
    return expected;
}
~~~

Trong ví dụ, generator giới hạn số event/giá trị nên không tràn `int`. Reference dùng `Math.addExact` để phát hiện tràn; hai thuật toán benchmark dùng phép cộng bình thường. Nếu workload thật cho phép tổng vượt miền `int`, phải công bố chính sách **wrap, saturate hay reject**, không giả định các cách tính còn tương đương.

### 14.2. Hash/checksum là tín hiệu, không thay phép bằng

`checksum` được dùng để buộc kết quả được quan sát và phát hiện nhiều thay đổi thông thường, nhưng hai mảng khác nhau **có thể trùng hash**. Trong correctness suite, dùng so sánh đầy đủ `Arrays.equals` và một oracle độc lập. Trong phép đo, có thể dùng checksum để giảm chi phí kiểm mỗi invocation, nhưng phải ghi rõ giới hạn.

### 14.3. Mutation input làm hỏng fairness âm thầm

Ví dụ lỗi:

~~~java
int[] original = fixture.baselineCounters;
int[] working = original; // SAI: cùng mảng, không phải bản sao.
applyBranchy(fixture, working);
// baselineCounters đã bị thay đổi.
~~~

Cách đúng nếu cần mảng độc lập:

~~~java
int[] working = fixture.baselineCounters.clone();
// Hoặc tạo working một lần rồi System.arraycopy trước mỗi call.
~~~

**Final field không đồng nghĩa deep immutable**: `final int[] baselineCounters` ngăn gán lại field, nhưng không ngăn sửa phần tử của array. DOP yêu cầu **ownership** được thiết kế chứ không suy ra bất biến từ cú pháp field.

## 15. Ví dụ TypeScript: typed arrays và reset có kiểm soát

Các ứng dụng JavaScript/TypeScript cũng gặp cùng vấn đề. `Uint32Array`, `Int32Array` và `Uint8Array` thuận tiện khi muốn lưu dữ liệu kiểu cột, nhưng chúng là **mutable views** và dễ vô tình chia sẻ cùng `ArrayBuffer`.

### 15.1. Tạo một fixture xác định

Đoạn mã TypeScript sau có thể chạy trên runtime hỗ trợ typed arrays và phép toán bit 32-bit:

~~~typescript
type TypedFixture = Readonly<{
  keyIds: Uint32Array;
  deltas: Uint16Array;
  enabled: Uint8Array;
  baseline: Int32Array;
}>;

function lcg(seed: number): () => number {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0;
    return state;
  };
}

function makeTypedFixture(
  keyCount: number,
  eventCount: number,
  activePercent: number,
  seed: number
): TypedFixture {
  if (!Number.isSafeInteger(keyCount) || keyCount <= 0 ||
      !Number.isSafeInteger(eventCount) || eventCount < 0 ||
      !Number.isSafeInteger(activePercent) ||
      activePercent < 0 || activePercent > 100) {
    throw new Error("INVALID_SPEC");
  }

  const random = lcg(seed);
  const baseline = new Int32Array(keyCount);
  for (let i = 0; i < keyCount; i++) {
    baseline[i] = 10 + (random() % 91);
  }

  const keyIds = new Uint32Array(eventCount);
  const deltas = new Uint16Array(eventCount);
  const enabled = new Uint8Array(eventCount);
  for (let i = 0; i < eventCount; i++) {
    keyIds[i] = random() % keyCount;
    deltas[i] = 1 + (random() % 3);
    enabled[i] = random() % 100 < activePercent ? 1 : 0;
  }
  return { keyIds, deltas, enabled, baseline };
}

function applyEvents(
  f: TypedFixture, counters: Int32Array
): void {
  for (let i = 0; i < f.keyIds.length; i++) {
    if (f.enabled[i] === 1) {
      counters[f.keyIds[i]] += f.deltas[i];
    }
  }
}

function sameCounters(a: Int32Array, b: Int32Array): boolean {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

const fixture = makeTypedFixture(4096, 100_000, 65, 20261213);
const expected = new Int32Array(fixture.baseline);
applyEvents(fixture, expected);

const working = new Int32Array(fixture.baseline.length);
for (let run = 0; run < 10; run++) {
  // TypedArray.set copy các giá trị, không đổi baseline.
  working.set(fixture.baseline);
  applyEvents(fixture, working);
  if (!sameCounters(expected, working)) {
    throw new Error("RESET_OR_RESULT_BROKEN");
  }
}
console.log("PASS: typed fixture and reset");
~~~

Lưu ý:

- Đây là một **generator đơn giản phục vụ benchmark**, không phải PRNG dùng cho khóa bảo mật hoặc mô phỏng cần phân bố thống kê chất lượng cao.
- Phép modulo `random() % keyCount` có thể tạo **bias nhỏ** nếu miền PRNG không chia hết cho `keyCount`; nếu phân bố chính xác là điều kiện nghiên cứu, dùng generator/sampling không bias và công bố thuật toán.
- `new Int32Array(fixture.baseline)` **copy các giá trị** của typed array nguồn sang backing buffer mới.
- `new Int32Array(fixture.baseline.buffer)` lại **tạo view chia sẻ buffer**, không thích hợp làm working snapshot độc lập.
- `working.set(fixture.baseline)` đặt lại toàn bộ working array. Nếu chỉ làm `working.fill(0)` thì baseline từ 10 đến 100 đã bị mất.
- `Readonly<TypedFixture>` chỉ bảo vệ property ở cấp type-check; nó **không ngăn** code khác sửa `fixture.keyIds[0]` tại runtime. Thiết kế fixture phải giữ quyền sở hữu và không đưa mutable view cho code có thể viết.

### 15.2. Không chạy phép sinh ngẫu nhiên trong vùng timer

Thời gian cần đo nên bao quanh đúng `applyEvents` khi mục tiêu là kernel. Không đặt `makeTypedFixture(...)` ở giữa hai lời gọi clock nếu thí nghiệm chưa định nghĩa là end-to-end.

Nếu sản phẩm thật sinh event động liên tục, có thể có phép đo **generator + processing** riêng; nhưng khi so hai cách bố trí xử lý cùng dữ liệu, hãy chuẩn bị event trước.

### 15.3. JavaScript runtime còn có JIT và GC

Với Node.js hoặc browser, warm-up và performance timer có thể bị ảnh hưởng bởi JIT tiering, deoptimization, garbage collector, timer resolution, event loop và tác vụ nền. Không lấy một `Date.now()` quanh vài nghìn phép cộng làm kết luận.

Các thí nghiệm chạy trên browser còn chịu ảnh hưởng của tab throttling, extension, rendering và scheduler. Nên ghi rõ runtime, phiên bản, số thread/worker và điều kiện đo; không giả định con số từ browser A áp dụng cho Node.js hoặc browser B.

## 16. Khi so AoS, SoA, ECS hoặc SIMD: tạo dữ liệu tương đương

Một lỗi benchmark đặc biệt nguy hiểm trong DOP:

~~~text
AoS benchmark:
  tạo 1 triệu object Particle
  đọc trường x, y, vx, vy

SoA benchmark:
  tạo sẵn bốn mảng primitive
  chỉ đọc x và vx
~~~

Hai phép đo ở đây khác cả **biểu diễn** lẫn **khối lượng công việc**. Không thể kết luận SoA nhanh hơn vì layout nếu nó còn làm ít việc hơn.

### 16.1. Hãy viết hợp đồng công việc trước

Ví dụ update particle:

\[
x_i' = x_i + v_{x,i}\Delta t,\qquad
y_i' = y_i + v_{y,i}\Delta t
\]

với cùng số phần tử, cùng giá trị ban đầu và cùng quy tắc làm tròn. Tạo **một logical dataset** rồi xuất ra:

- AoS: `Particle[]` hoặc `List<Particle>`.
- SoA: `float[] x, y, vx, vy`.
- ECS: các component arrays và entity mapping tương đương.

Mỗi phiên bản phải cập nhật **cả x và y** nếu đó là contract. Không được để SoA chỉ cập nhật x còn AoS cập nhật cả x/y.

### 16.2. Conversion cost và reuse count

Nếu input thật đến dưới dạng AoS rồi được chuyển sang SoA một lần:

\[
T_{\mathrm{SoA,total}}
= T_{\mathrm{convert}}
+ R\,T_{\mathrm{SoA,kernel}}
+ T_{\mathrm{output}},
\]

trong đó `R` là số lần tính trên cùng dữ liệu.

Nếu tính một lần, conversion có thể lớn hơn lợi ích kernel; nếu dùng lại một nghìn lần, điều kiện hòa vốn khác hẳn. Benchmark phải thử **số lần reuse thực tế**, không mặc định luôn có một lượt hoặc vô hạn lượt.

### 16.3. Reset theo từng layout

AoS mutable:

~~~text
clone object fields hoặc dựng lại các giá trị mutable
~~~

SoA:

~~~text
copy các primitive columns bị viết
~~~

ECS:

~~~text
reset component arrays, entity liveness/index và scratch mapping
~~~

Đừng so copy một mảng đơn với clone cả graph object rồi gán kết luận “SoA kernel nhanh hơn”: đó là **khác biệt chi phí reset**. Hãy báo cả **kernel-only** và **reset+kernel** nếu hai layout đòi chuẩn bị khác nhau.

### 16.4. SIMD cần dữ liệu không bị phá bởi validation/copy

SIMD có thể có lợi khi dữ liệu liên tục, vòng lặp đồng nhất và không có phụ thuộc dữ liệu cản vectorization. Nhưng:

- Sinh dữ liệu theo pattern toàn giống nhau có thể tạo điều kiện quá đặc biệt.
- Reset buffer ngay trước kernel có thể làm nóng toàn bộ dải được đo.
- Kích thước `N` quá nhỏ có thể khiến overhead branch/tail path chi phối.
- Nếu source có NaN, infinity, missing values, dữ liệu cần được kiểm theo schema và chính sách tính toán.
- Với floating-point, thay đổi thứ tự cộng khi vectorize có thể đổi bit kết quả; test nên có **dung sai được định nghĩa từ yêu cầu nghiệp vụ**, không tự dùng epsilon tùy ý.

Không tuyên bố SIMD giúp nhanh gấp đúng số lane. Compute, memory bandwidth, alignment, gather/scatter, instruction set và compiler quyết định lợi ích thực tế.

## 17. Benchmark nhiều worker: mỗi worker phải sở hữu state nào?

Khi tăng concurrency, dữ liệu bị đọc và ghi bởi các worker khác nhau. Một mô hình benchmark đúng cần chỉ rõ **quyền sở hữu** và quy tắc chia khóa.

~~~text
                Immutable fixture
                      |
         +------------+------------+
         |                         |
      Worker A                  Worker B
   workingCountersA         workingCountersB
      scratchA                 scratchB
         |                         |
        A()                       B()
         |                         |
         +----------verify---------+
~~~

Đây là benchmark hai worker **độc lập**, thích hợp đo throughput khi mỗi worker xử lý job riêng. Nếu sản phẩm thật có shared counters và contention, ta phải xây **một workload khác** với synchronization/atomic hoặc partition theo khóa. Không dùng benchmark độc lập để kết luận hiệu năng cập nhật trên mảng chung.

### 17.1. Đặt lại state của từng worker

Với mỗi worker có working buffer riêng:

1. Tạo snapshot chuẩn cho worker tương ứng.
2. Reset trước mỗi invocation nếu contract yêu cầu.
3. Không chia sẻ scratch mutable hoặc danh sách output đang viết.
4. Verify trên output của từng worker rồi aggregate theo cách xác định.
5. Theo dõi memory budget: nếu N worker mỗi người giữ buffer `B` byte thì riêng working buffers có thể tốn khoảng `N × B`.

Nếu một pool cấp phát lại buffer cho worker B khi A vẫn giữ view, dữ liệu sẽ bị thay đổi bất ngờ. Benchmark có thể vô tình đo **sai kết quả** hoặc thể hiện throughput cao nhờ bỏ qua synchronization cần thiết.

### 17.2. Key ownership và false sharing

Trong ECS hoặc batch by key, nhiều worker có thể ghi các vùng khác nhau nhưng cùng cache line, gây **false sharing** và coherence traffic. Có thể thử partition/padding phù hợp, nhưng padding cũng tăng footprint.

Để đo đúng:

- Giữ số phần tử và số cập nhật tương đương giữa các cách partition.
- Công bố số thread, cách gán key, mức độ hotspot và scheduler/affinity.
- So các cách layout với cùng policy đồng bộ/atomic.
- Không tuyên bố dữ liệu race là tối ưu hợp lệ.

### 17.3. Đầu vào chia cho nhiều worker nên có phiên bản

Khi một worker đang dựng index mới từ dữ liệu, không thể cho worker khác đọc lẫn buffer version cũ và index version mới. Đối với snapshot theo lô, nên publish dữ liệu + index **cùng phiên bản** hoặc dùng giao thức handoff nhất quán.

Việc đo một hệ thống đa luồng phải kiểm cả tính đúng của publish, transaction hoặc memory visibility, không chỉ tổng events/s.

## 18. Lập bảng thông số và lưu bằng chứng phép đo

Một benchmark có thể tái lập cần lưu **manifest** bên cạnh kết quả, ví dụ:

~~~yaml
benchmark: counter-update
goal: compare branchy vs unrolled4 kernel
operation: one batch of 200000 events
generator:
  name: SplittableRandom-event-v1
  seed: 20261213
  keys: 4096
  events: 200000
  activePercent: 65
  hotPercent: 75
  hotKeyCount: 16
baseline:
  rule: integer counters in [10, 100]
  source: fixed fixture
reset:
  method: arraycopy
  frequency: before each invocation including warmup
  includedInTimedBody: false
validation:
  method: Arrays.equals plus independent reference
runtime:
  jdk: record exact version/build
  gc: record collector and heap configuration
  cpu: record model and logical/physical cores
  threads: 1
measurement:
  harness: JMH or named custom demonstration
  forks: record actual count
  warmup: record actual configuration
  measuredIterations: record actual count
  metric: average time or median; do not mix
~~~

Đây là **mẫu hồ sơ**, không phải bản ghi kết quả đã thực nghiệm. Trong dự án thật, cần ghi số liệu thật, thời điểm đo, commit của mã, OS, container limit, cgroup/CPU quotas, JVM flags, tỷ lệ CPU load, trạng thái thermal nếu có thể và version của generator.

### 18.1. Những thành phần nên có trong báo cáo

| Thông tin | Vì sao cần |
|---|---|
| Mã nguồn/commit và cấu hình compile | Tái lập algorithm/JIT target |
| Fixture seed, size, distribution | Tái lập khối lượng công việc |
| Checksum/fixture version | Phát hiện dữ liệu đầu vào vô tình đổi |
| Phạm vi timer | Tránh nhầm kernel-only với end-to-end |
| Chính sách reset | Biết state trước invocation |
| Warm-up, fork, iteration, run order | Đánh giá độ ổn định |
| JVM/JS runtime, CPU, GC, heap flags | Giải thích khác biệt môi trường |
| Correctness verdict | Loại bỏ phương án làm thiếu công việc |
| Average/median và độ phân tán | Không kết luận từ một lần chạy |
| Bytes/op, peak heap, GC nếu liên quan | Phân biệt tốc độ với memory pressure |
| Giới hạn thí nghiệm | Cảnh báo điều chưa được đo |

### 18.2. Tách kết quả đo và dự đoán

Được phép viết: “Giả thuyết: gom event theo key có thể giảm cache miss khi các key tập trung”. Chỉ sau khi đo mới được viết: “Trong cấu hình và seed X, phương án B nhanh hơn A bao nhiêu, với độ biến thiên như thế nào”.

Không gán một speedup bất kỳ cho Java, SoA, SIMD hoặc cách reset nếu chưa có số liệu; một tối ưu có thể đảo chiều khi tăng size, đổi GC hoặc phân bố key.

## 19. Những sai lầm thường gặp và cách nhận diện

| Sai lầm | Dấu hiệu trong phép đo | Khắc phục |
|---|---|---|
| Sinh random bên trong kernel A nhưng không trong B | A “chậm” do PRNG | Sinh cùng fixture ngoài timer |
| Mỗi phiên bản dùng seed khác | A/B nhận phân bố event khác | Dùng cùng logical dataset và seed |
| Dùng chỉ một seed thuận lợi | Kết luận đảo chiều khi đổi seed | Chạy nhiều seed được ghi nhận |
| Benchmark toàn số 0 | Compiler/cache thấy pattern quá đơn giản | Sinh phân bố đại diện và test biên riêng |
| Dùng một key duy nhất khi production truy cập ngẫu nhiên | Dữ liệu luôn ở cache | Thử uniform, hot keys và nhiều working set |
| B dùng input sorted sẵn, A phải sort | B làm ít việc hơn | Đo conversion/sort riêng và end-to-end |
| Warm-up không reset state | Lần đo đầu nhận state đã tích lũy | Reset cả warm-up theo operation |
| Reset theo iteration cho method mutate mỗi call | State drift giữa invocation | Reset mỗi call hoặc định nghĩa lại workload |
| Reset `fill(0)` khi baseline khác 0 | Input đổi hoàn toàn | Copy baseline đúng giá trị |
| Alias working vào fixture | Vòng sau nhận input bị sửa | Clone/copy và kiểm ownership |
| Reset mỗi call của hàm thuần | Copy không cần thiết, cache bias | Dùng input immutable và không reset |
| Reset ngoài timer rồi gọi benchmark cold-cache | Cache đã nóng do copy | Ghi rõ cache state và thử size phù hợp |
| Không đo reset trong end-to-end | Dự đoán sai request latency | Báo kernel-only và total riêng |
| Tạo buffer mới mỗi lần chỉ cho một phiên bản | Chênh lệch allocation/GC không công bằng | Tách kernel và allocation |
| Tính checksum chỉ cho A | A làm nhiều việc hơn | Cùng điều kiện quan sát output |
| Chỉ so hash, bỏ so toàn mảng | Có thể bỏ lọt bug/collision | Test đầy đủ ngoài timer |
| Kết quả sai nhưng nhanh | Đo thiếu công việc | Không benchmark khi correctness FAIL |
| Warm-up A dài hơn B | Profile JVM khác | Cùng cấu hình harness và warm-up |
| Luôn đo A trước B | Thermal/cache/JIT drift | Ghép cặp, đảo thứ tự hoặc fork |
| Chỉ lấy lần chạy nhanh nhất | Selection bias | Báo nhiều mẫu và độ phân tán |
| Gọi `System.gc()` để “làm lạnh cache” | Môi trường đo không còn đại diện | Thiết kế thử locality đúng nghĩa |
| Dùng output `List<Integer>` trong một phương án, `int[]` ở phương án kia nhưng đo khác contract | Cùng tên nhưng khác layout/semantics | Xác định output chuẩn và chi phí conversion |
| Dùng mảng chung cho nhiều worker không đồng bộ | Data race và kết quả không ổn định | Partition/ownership/atomic phù hợp |
| Quên reset thread-local cache, bitmap hoặc free list | Bản B hưởng state cũ | Kiểm kê mọi mutable state |
| Không kiểm tràn số | Một kernel cho sai count ở workload lớn | Chọn miền và overflow policy |
| Báo `ns/op` nhưng “op” khác nhau | Tỷ lệ thời gian vô nghĩa | Định nghĩa đơn vị công việc và data size |
| Không ghi JDK/CPU/flags/seed | Không thể tái lập | Lưu experiment manifest |
| Không xét bộ nhớ đỉnh hoặc GC | Thấy throughput tăng nhưng OOM/p95 xấu đi | Đo memory/latency cùng throughput |

### 19.1. Bốn câu hỏi chẩn đoán khi kết quả quá tốt

Nếu phương án B được báo là nhanh gấp 20 lần, hãy hỏi:

1. **B có thật sự làm đủ việc?** Kiểm output toàn phần trên nhiều fixture và giá trị biên.
2. **B có nhận đúng input?** Seed, size, active ratio, order, baseline và trạng thái cache có giống A không?
3. **B có bỏ qua chi phí bắt buộc?** Build index, conversion, allocation, reset, validation, serialization hoặc synchronization?
4. **Đã kiểm qua nhiều môi trường/lượt đo?** Cùng JVM, nhiều forks/seed, thứ tự ABBA và độ biến thiên?

Một cải thiện lớn có thể hoàn toàn có thật khi loại bỏ hotspot, nhưng cần **bằng chứng nhiều lớp** trước khi quy nguyên nhân cho layout hoặc SIMD.

## 20. Quy trình tổ chức thí nghiệm có thể tái lập

### Giai đoạn A — Viết câu hỏi và hợp đồng

**Bước 1.** Chọn một câu hỏi hẹp, ví dụ “Trên 200.000 event và 4.096 counters, unroll vòng lặp có cải thiện thời gian cập nhật một batch từ cùng baseline không?”.

**Bước 2.** Chốt kết quả đúng: cùng số lần tăng, cùng thứ tự sự kiện, cùng overflow policy, không mutation vào fixture.

**Bước 3.** Xác định liệu production tạo state mới mỗi lần hay tái dùng state qua nhiều batch. Đó là căn cứ chọn reset và phạm vi timer.

### Giai đoạn B — Kiểm soát dữ liệu

**Bước 4.** Đặt seed, generator, key distribution, active ratio, kích thước, giá trị ban đầu, invalid rate và số thread thành tham số có thể thay đổi.

**Bước 5.** Tạo fixture **một lần** ở thời điểm phù hợp, đặt tên/version và xác minh invariant của dataset. Nếu cần, lưu checksum của raw fixture.

**Bước 6.** Xây reference implementation và golden outputs trước khi tối ưu.

### Giai đoạn C — Thiết kế reset và đo

**Bước 7.** Liệt kê mọi mutable state: counters, cache, hash map, bitmap, scratch, PRNG và các biến global. Chọn reset cho từng thứ theo đơn vị công việc.

**Bước 8.** Làm rõ kernel-only, reset+kernel và end-to-end; ghi chính xác điều nằm trong timer.

**Bước 9.** Warm-up bằng cùng workload và **cùng chính sách reset**; không dùng output của warm-up làm baseline measurement.

**Bước 10.** Dùng harness phù hợp, nhiều sample/fork và thứ tự đo cân bằng. Với JVM, cân nhắc JMH; với server/API, cân nhắc load generator ghi rõ concurrency và điều kiện warm/cold.

### Giai đoạn D — Verify và diễn giải

**Bước 11.** Kiểm correctness trên từng cấu hình, không chỉ một seed; measurement chỉ có ý nghĩa khi kết quả PASS.

**Bước 12.** Ghi throughput, latency, allocation/GC, peak memory và điều kiện môi trường. Tách dữ liệu đo được khỏi giả thuyết.

**Bước 13.** Thử nhiều size và distribution, kể cả working set vượt cache và active ratio rất thấp/rất cao.

**Bước 14.** Kiểm end-to-end với conversion/I/O và số lần reuse thật; kết luận nên nêu **phạm vi áp dụng**, không chỉ một con số nhanh nhất.

### 20.1. Tiêu chuẩn để kết luận “B nhanh hơn A”

Chỉ nên đưa ra quyết định tối ưu khi:

- A và B đúng về chức năng và invariant.
- Hai phiên bản làm cùng công việc theo operation contract.
- Fixture, seed, reset, run order, JVM flags và môi trường được kiểm soát/ghi lại.
- Chênh lệch đủ lớn hoặc ổn định tương đối so với noise.
- Lợi ích vẫn hiện diện trên dataset đại diện và end-to-end nếu sản phẩm yêu cầu.
- Không tăng memory, GC, độ phức tạp hoặc rủi ro đồng thời vượt ngân sách sản phẩm.

Nếu kết quả không rõ ràng, điều nên báo cáo là **chưa đủ bằng chứng**, không cố khẳng định phương án được ưa thích nhanh hơn.

## 21. Thiết kế bộ dữ liệu benchmark như một artifact có phiên bản

Trong một đội phát triển, một benchmark hữu ích không chỉ là method `@Benchmark` mà còn là một **artifact kiểm thử** có thể kiểm toán:

~~~text
Benchmark definition
  ├── workload contract
  ├── generator version + seed list
  ├── shape / distributions
  ├── expected output invariants
  ├── state ownership + reset protocol
  ├── run configuration
  ├── raw results / summary statistics
  └── notes / limitations
~~~

### 21.1. Khi dữ liệu production có tính nhạy cảm

Dữ liệu benchmark không nên chứa trực tiếp ID học viên, token, hồ sơ cá nhân hoặc bí mật từ production. Có thể:

- Dùng dữ liệu tổng hợp có phân bố gần thực tế, không sao chép định danh thật.
- Giữ đặc trưng size, skew, độ dài string, tỷ lệ null/active mà không lưu raw payload.
- Dùng sampling/ẩn danh theo chính sách tổ chức nếu có yêu cầu kiểm trên dữ liệu thật.
- Ghi metadata phân bố thay vì dump toàn bộ record vào log benchmark.

**Đừng đánh đổi riêng tư để đạt realism.** Một workload tổng hợp được mô tả trung thực tốt hơn dataset thật nhưng không thể chia sẻ, kiểm tra hoặc tái lập một cách an toàn.

### 21.2. Chống drift của generator

Nếu sau vài tháng nhóm thay generator để tạo ID theo phân bố mới, cùng tên benchmark có thể bắt đầu đo một workload khác. Nên version hóa:

~~~text
generator-v1:
  75% events được chọn từ 16 hot keys

generator-v2:
  75% events được chọn từ 64 hot keys
~~~

Đây là **hai kịch bản khác nhau** dù cùng seed. Không vẽ thành một đường regression theo thời gian rồi kết luận code chậm đi nếu bộ dữ liệu đầu vào đã đổi mà không ghi chú.

### 21.3. Bộ mẫu nào cần giữ lâu dài?

Một tập nền tảng có thể gồm:

1. **Tiny correctness**: ít event, dễ tính bằng tay; phát hiện reset sai.
2. **Moderate hot-key**: nhiều event vào ít khóa, cache-friendly.
3. **Moderate uniform**: event phân bố tương đối đều.
4. **Large random**: working set vượt cache, thử bandwidth/latency.
5. **Sparse active**: phần lớn event bị lọc.
6. **Dense active**: phần lớn event phải cập nhật.
7. **Boundary input**: 0 event, tất cả disabled, một key, số key rất lớn theo ngân sách.
8. **Concurrency**: nhiều worker độc lập hoặc shared-state có synchronization đúng.

Giữ bộ này làm regression suite, và thêm workloads mới khi production xuất hiện phân bố khác đáng kể.

## 22. Bài tập thực hành

### Bài tập A — Phát hiện benchmark không reset

Cho `counters=[5,10]` và ba event: tăng key 0 thêm 2, tăng key 1 thêm 3, tăng key 0 thêm 4. Gọi kernel hai lần trên cùng mảng nhưng không reset. Tính kết quả sau lượt 1 và lượt 2, rồi sửa mã để cả hai lượt bắt đầu từ cùng snapshot.

**Tiêu chí đạt:** biết lượt 1 là `[11,13]` và lượt 2 không reset là `[17,16]`; khi reset đúng, cả hai lượt trả `[11,13]`. Giải thích vì sao việc lượt 2 “vẫn trả số hợp lệ” không chứng minh benchmark đúng.

### Bài tập B — Sinh cùng dữ liệu từ seed

Dùng `StableWorkloadDemo.makeFixture` tạo hai fixture cùng seed, keyCount, eventCount, activePercent và hotPercent. Kiểm mọi mảng `keyIds, deltas, enabled, baselineCounters` giống nhau. Sau đó đổi seed và so sự khác biệt.

**Tiêu chí đạt:** hiểu same-seed reproducibility trong cùng implementation; không suy rằng mọi PRNG/ngôn ngữ có cùng dãy byte. Không gọi random trong timer.

### Bài tập C — Active ratio và key skew

Tạo các workloads activePercent bằng 1, 50 và 99; hotPercent bằng 0, 75 và 100 với cùng số event/key. Đo `applyBranchy` và `applyUnrolled4` theo cùng reset protocol. Ghi bảng thời gian và độ phân tán.

**Tiêu chí đạt:** không kết luận từ một cấu hình; mỗi A/B nhận cùng fixture trong một ô thí nghiệm; giải thích branch predictability và locality chỉ là **giả thuyết cần đo**.

### Bài tập D — So hai định nghĩa operation

Thực hiện hai phép đo:

1. Reset bằng `arraycopy` ngoài timer, chỉ tính kernel.
2. Đưa `arraycopy` vào timer, tính reset + kernel.

Thử `keyCount=4096` rồi tăng lên `131072` nhưng giữ `eventCount` và phân bố key có kiểm soát.

**Tiêu chí đạt:** báo đúng phạm vi của mỗi số `ns/op` hoặc `us/op`, và chỉ ra reset có thể thay đổi cache state chứ không đơn thuần cộng một hằng thời gian.

### Bài tập E — Warm-up cũng phải đặt lại state

Cố ý viết một chương trình warm-up 100 lượt bằng cách cập nhật cùng mảng liên tục, nhưng chỉ reset ở đầu measurement. Sau đó sửa theo hợp đồng “mỗi invocation nhận cùng baseline”.

**Tiêu chí đạt:** xác định đúng nơi state bị tích lũy; không làm lại fixture ngẫu nhiên ở mỗi warm-up chỉ để có số liệu khác; hiểu sự khác biệt giữa mô phỏng liên tục và chạy lại một batch.

### Bài tập F — Sai lầm của setup theo iteration trong JMH

Cho một JMH state có `@Setup(Level.Iteration)` chạy `Arrays.fill(counters,0)` và method `@Benchmark` tăng một bộ đếm. Giải thích vì sao các invocation trong cùng iteration không cùng baseline. Đề xuất:

- Reset theo invocation cho workload một batch.
- Hoặc sửa operation thành “chạy cả chuỗi nhiều tick” nếu tích lũy là ngữ nghĩa thật.

**Tiêu chí đạt:** lựa chọn lifecycle dựa trên **đơn vị công việc**, không chỉ giảm overhead setup; mô tả ảnh hưởng cache của reset invocation.

### Bài tập G — TypeScript typed-array ownership

Tạo hai working views:

~~~typescript
const copy = new Int32Array(fixture.baseline);
const alias = new Int32Array(fixture.baseline.buffer);
~~~

Sửa `alias[0]`, quan sát `fixture.baseline[0]`, rồi giải thích vì sao không thể dùng alias làm working state độc lập. Thay bằng `copy` hoặc `working.set(...)` và kiểm lại output.

**Tiêu chí đạt:** phân biệt copy values với view chia sẻ backing storage; `Readonly` type không được hiểu là runtime deep immutable.

### Bài tập H — Bố trí AoS/SoA và conversion

Sinh cùng 1 triệu particles logic, xuất sang AoS và SoA, rồi thực hiện cùng phép cập nhật `x` và `y` với cùng `dt`. Đo kernel-only và end-to-end gồm chuyển layout; thử số vòng tính `R=1,10,100`.

**Tiêu chí đạt:** cùng dữ liệu, cùng số lượng phép cập nhật, kiểm kết quả floating-point theo tolerance được định nghĩa; phân biệt lợi ích kernel với chi phí convert/reset.

### Bài tập I — Hai worker và false sharing

Chia các key thành hai partition cho worker A/B và tạo output độc lập. Sau đó thử dùng một mảng chung mà mỗi worker ghi vùng không chồng lấn. So throughput, kiểm correctness và lý giải khả năng false sharing tại biên.

**Tiêu chí đạt:** không có data race; không cố đo một shared-state benchmark bằng hai mảng độc lập rồi coi hai trường hợp tương đương; ghi số worker/affinity/cache line giả định.

### Bài tập J — Thiết kế manifest và báo cáo kết quả

Viết một manifest cho experiment gồm seed list, generator version, size, distribution, reset policy, timer scope, runtime, threads và correctness verdict. Chạy benchmark bằng harness phù hợp, lưu kết quả nhiều fork/lượt và mô tả biến thiên.

**Tiêu chí đạt:** người khác có đủ thông tin tái tạo workload; không bịa một speedup; kết luận chỉ áp dụng cho những cấu hình đã được đo.

### Bài tập K — So cold và warm cache có ý nghĩa

Xây hai kịch bản:

- Dữ liệu được tái dùng qua nhiều invocation; chủ đích đo steady-state/warm.
- Mỗi invocation truy cập một working set lớn khác nhau; chủ đích đo streaming/cold-ish.

Thiết kế cách kiểm soát size, reset, cách tiêu thụ output và profiler. Không dùng `System.gc()` như phương pháp duy nhất để “xóa cache”.

**Tiêu chí đạt:** công bố rõ cache state chỉ là ước lượng hoặc đã được đo; không lấy con số warm-cache và gắn nhãn cold-cache.

## 23. Checklist tự đánh giá

- [ ] Xác định chính xác operation và khối lượng công việc của mỗi invocation.
- [ ] Phân biệt fixture, baseline state, working state và output.
- [ ] Biết dữ liệu phải đại diện phân bố thật, không chỉ có số phần tử giống nhau.
- [ ] Ghi generator, version, seed, key distribution, active ratio và kích thước.
- [ ] Dùng cùng logical fixture cho các phương án A/B.
- [ ] Không sinh random hoặc làm parsing không cần thiết trong kernel-only timer.
- [ ] Hiểu cùng seed không bảo đảm dãy dữ liệu giống nhau qua mọi PRNG/runtime.
- [ ] Thử thêm nhiều seed để tránh phụ thuộc một fixture may mắn.
- [ ] Xác định tất cả state bị mutation, gồm scratch, cache, bitmap và PRNG.
- [ ] Không dùng chung working buffer cho hai phép đo độc lập.
- [ ] Biết `Arrays.fill(0)` chỉ đúng nếu baseline là 0.
- [ ] Dùng clone/`arraycopy` khi cần snapshot ban đầu có giá trị khác 0.
- [ ] Không reset dữ liệu bất biến không bị viết nếu reset không thuộc workload.
- [ ] Reset cả warm-up và measurement khi mỗi invocation cần cùng baseline.
- [ ] Phân biệt reset theo trial, iteration và invocation; không đánh đồng chúng.
- [ ] Biết setup theo invocation vẫn gây ảnh hưởng cache và overhead.
- [ ] Phân biệt kernel-only, reset+kernel và end-to-end.
- [ ] Xem lại cache warming do copy/fill, không tự gọi GC là “xóa cache”.
- [ ] Biết vai trò của locality, working-set size, NUMA và false sharing.
- [ ] Dùng output oracle/so sánh đầy đủ để chứng minh A/B đúng.
- [ ] Không coi một checksum trùng là chứng minh không có bug.
- [ ] Không để compiler/JIT loại công việc đang đo vì output không được dùng.
- [ ] Dùng warm-up, nhiều sample/fork và ghi điều kiện JVM/runtime.
- [ ] Đảo thứ tự A/B hoặc ghép cặp khi phù hợp để giảm drift.
- [ ] Không chọn kết quả tốt nhất rồi bỏ các sample khác.
- [ ] Cân nhắc JMH khi đo kernel JVM nhỏ và hiểu giới hạn setup lifecycle.
- [ ] Biết `readonly` và final field không bảo vệ backing buffer mutable.
- [ ] Khi so AoS/SoA/ECS/SIMD, đảm bảo cùng dữ liệu, phép xử lý và kết quả.
- [ ] Đo conversion và số lần reuse khi ứng dụng cần đổi layout.
- [ ] Chỉ so các chiến lược concurrency có synchronization/ownership đúng.
- [ ] Ghi allocated bytes/op, GC, peak memory và latency khi chúng quan trọng.
- [ ] Có manifest đủ để tái lập thí nghiệm và phân biệt giả thuyết với số đo.
- [ ] Không dùng dữ liệu người dùng nhạy cảm làm fixture chia sẻ tùy tiện.

## Kết luận

**Kiểm soát cách tạo dữ liệu và đặt lại trạng thái giữa các lượt** là điều kiện trước tiên để số liệu hiệu năng có ý nghĩa. Dữ liệu test không chỉ cần “đủ lớn”: nó phải có **phân bố, seed, nguồn gốc, invariant và ranh giới ownership rõ ràng**. Phép đo phải quy định **mỗi invocation nhận trạng thái nào**, state nào bị thay đổi, khi nào được reset và thời gian nào được tính.

Trong lập trình lấy dữ liệu làm trung tâm, chính việc tách fixture bất biến khỏi working buffers, tách kernel khỏi khâu chuẩn bị và kiểm output bằng một hợp đồng chung giúp so sánh bố trí bộ nhớ, batch, ECS và SIMD một cách công bằng. Hãy **chứng minh hai phương án làm cùng công việc**, đo ở nhiều kích thước và phân bố, lưu manifest và độ biến thiên, rồi mới kết luận điều gì thực sự cải thiện hiệu năng trên workload cần phục vụ.
