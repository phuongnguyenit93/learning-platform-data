# Thiết kế phép đo so sánh cùng thuật toán và cùng dữ liệu

Trong **DATA_ORIENTED_PROGRAMMING**, có nhiều cách biểu diễn và xử lý cùng một tập dữ liệu: mảng nguyên thủy, danh sách đối tượng, dữ liệu theo hàng (AoS), dữ liệu theo cột (SoA), vòng lặp trực tiếp, API Stream, xử lý theo lô hay SIMD. Nhưng một chương trình chạy nhanh hơn chưa chứng minh được **điều gì đã làm nó nhanh hơn**. Nếu cùng lúc đổi thuật toán, kiểu dữ liệu, kích thước đầu vào và cách đo, chênh lệch thời gian không còn trả lời được câu hỏi ban đầu.

Bài học thuộc chương **Đo hiệu năng** của module **DATA_ORIENTED_PROGRAMMING**. Trọng tâm là **thiết kế một phép so sánh có kiểm soát**: cùng bài toán, cùng dữ liệu logic, cùng quy tắc đúng/sai, cùng phạm vi tính chi phí và chỉ thay **một yếu tố muốn đánh giá**. Chúng ta sẽ xây một baseline Java 17, phác thảo benchmark bằng JMH, rồi mở rộng cách tư duy sang layout, locality, GC, xử lý song song, ECS, batch và SIMD.

**Thông điệp chính:** benchmark không phải cuộc đua tìm con số nhỏ nhất. Đó là một **thí nghiệm** nhằm kiểm tra giả thuyết về nguyên nhân gây chi phí, với kết quả có thể tái lập và có thể phản bác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết **giả thuyết đo được** thay vì khẳng định chung như “SoA luôn nhanh hơn AoS”.
- Xác định **đơn vị công việc**, đầu vào, kết quả đầu ra, chính sách lỗi, độ chính xác số học và phạm vi thời gian cần đo.
- Thiết kế cặp thử A/B cùng thuật toán và cùng bộ dữ liệu, chỉ thay cách thực thi cần khảo sát.
- Phát hiện biến gây nhiễu: chuyển kiểu dữ liệu, cấp phát, GC, JIT warm-up, cache, CPU frequency, scheduler, I/O và thứ tự chạy.
- Viết ví dụ Java 17 thực hiện cùng phép lọc–cộng bằng vòng `for` và `IntStream`, có kiểm chứng kết quả bằng một oracle độc lập.
- Tổ chức microbenchmark bằng **JMH** với cùng `int[]`, nhiều kích thước và tỷ lệ phần tử thỏa điều kiện.
- Đọc kết quả thời gian, throughput, độ phân tán và tốc độ tương đối mà không phóng đại độ chính xác.
- Phân biệt phép đo **kernel trong bộ nhớ** với phép đo **end-to-end** bao gồm parse, copy, batch, I/O và xuất kết quả.
- Lên kế hoạch đo các thay đổi AoS/SoA, xử lý theo lô, SIMD và đa luồng mà không vô tình đánh đổi tính đúng.

## 2. Thế nào là “cùng thuật toán và cùng dữ liệu”?

Giả sử chương trình xử lý `N` mẫu số nguyên. Yêu cầu nghiệp vụ:

> Duyệt **mỗi phần tử đúng một lần**, bỏ qua phần tử âm, cộng các phần tử không âm thành một tổng `long`, không sửa mảng đầu vào.

Với dữ liệu `[4, -3, 7, 0, -2, 11]`, kết quả là `22L`.

Ta muốn so sánh hai cách viết trên **cùng `int[]`**:

```java
// A — vòng lặp trực tiếp.
long sum = 0L;
for (int value : values) {
    if (value >= 0) sum += value;
}
```

```java
// B — primitive stream tuần tự.
long sum = java.util.Arrays.stream(values)
    .filter(value -> value >= 0)
    .asLongStream()
    .sum();
```

Cả hai cùng duyệt mọi phần tử, cùng điều kiện `value >= 0`, cộng theo miền `long`, không ghi vào mảng. **Biến được khảo sát** là cách biểu đạt/thực thi pipeline, không phải kiểu chứa dữ liệu.

Một so sánh **không công bằng** nếu đặt:

```text
A: int[] + for + tổng long
B: ArrayList<Integer> + Stream<Integer> + boxing + tổng int
```

Nhánh B đã thay **cấu trúc dữ liệu, số đối tượng, kiểu số, khả năng tràn và API duyệt**. Kết quả có thể thú vị, nhưng không cho phép kết luận “`for` nhanh hơn `Stream`”.

### Ba mức “giữ nguyên”

| Cần giữ | Ví dụ | Vì sao |
| --- | --- | --- |
| **Cùng phép toán và ngữ nghĩa** | Cùng bộ lọc, cùng tổng `long`, cùng chính sách missing/error | Không đo hai bài toán khác nhau |
| **Cùng dữ liệu đầu vào** | Hai biến thể đọc **chính cùng mảng** trong một thử nghiệm | Không trộn chi phí phân bố giá trị hoặc layout |
| **Cùng phạm vi đo** | Cả hai chỉ đo phép tính, hoặc cả hai cùng đo parse→compute→output | Không “giấu” chi phí ở ngoài đồng hồ của một bên |

Nếu mục tiêu **chính là so bố trí bộ nhớ**, ta được phép thay `int[]` bằng AoS/SoA, nhưng khi đó phải giữ **cùng dữ liệu logic**, cùng tác vụ, và ghi rõ layout là biến độc lập có chủ đích. Đừng đồng thời đổi thuật toán rồi gán mọi chênh lệch cho layout.

## 3. Từ ý kiến sang giả thuyết có thể phản bác

Một phát biểu kém:

> “Stream chậm; dùng vòng for sẽ tối ưu CPU.”

Một giả thuyết đo được:

> “Với cùng mảng `int[]` có 65.536 phần tử, phép lọc số không âm và cộng `long` bằng `for` có thời gian trung bình mỗi lần thực hiện khác `IntStream` tuần tự khi đo trong JMH, sau warm-up. Chênh lệch có thể thay đổi với kích thước và tỷ lệ số không âm.”

Một giả thuyết tốt nêu:

1. **Đối tượng đo:** thời gian hoặc throughput của **một phép quét đủ `N` phần tử**.
2. **Điều kiện:** `N`, kiểu dữ liệu, tỷ lệ dữ liệu qua filter, JDK, CPU, chế độ chạy.
3. **Biến độc lập:** cách triển khai `for` so với primitive stream.
4. **Biến phụ thuộc:** `ns/op`, `ops/s`, allocation/op và độ biến thiên.
5. **Yêu cầu tính đúng:** hai kết quả phải bằng nhau với mọi đầu vào hợp lệ.
6. **Điều gì sẽ bác bỏ giả thuyết:** không có khác biệt rõ so với nhiễu hoặc kết quả đảo chiều ở workload thực tế.

Không cần đo khi câu hỏi chưa rõ: nếu không biết “mỗi operation” là một phần tử hay một batch, con số `100 ns/op` gần như vô nghĩa.

## 4. Thiết kế thí nghiệm: chỉ thay một yếu tố mỗi lần

```mermaid
flowchart TD
    A["Xác định hợp đồng đúng/sai"] --> B["Cố định dataset và workload"]
    B --> C["Chọn một yếu tố muốn so sánh"]
    C --> D["Kiểm thử A/B cho cùng kết quả"]
    D --> E["Chạy warm-up và đo lặp"]
    E --> F["Đo biến thiên, GC và môi trường"]
    F --> G["Rút kết luận trong phạm vi đã đo"]
    G --> H["Kiểm tra lại bằng workload end-to-end"]
```

Một kế hoạch đối chứng cho tác vụ lọc–cộng:

| Yếu tố | Thí nghiệm chính | Lý do |
| --- | --- | --- |
| Kiểu nguồn | **Cùng `int[]`** | Tránh boxing và khác locality |
| Thuật toán | Quét một lần, điều kiện `>= 0`, tổng `long` | Giữ ngữ nghĩa |
| Giá trị mảng | Sinh một lần trong `@Setup` rồi dùng lại | Hai biến thể đọc cùng byte logic |
| Kích thước `N` | Thử 128, 65.536, 1.048.576 **theo từng kịch bản** | Kiểm tra thay đổi theo working set |
| Tỷ lệ số không âm | 10%, 50%, 90% **theo từng kịch bản** | Điều kiện nhánh/phân bố ảnh hưởng chi phí |
| Cách tính | `for` so với `IntStream` tuần tự | **Yếu tố muốn khảo sát** |
| Kết quả | `long` được JMH tiêu thụ | Tránh benchmark công việc bị loại bỏ |
| Thời gian đo | Cùng chế độ JMH/warm-up/fork | Giảm sai lệch do harness |

Các giá trị `N` và tỷ lệ hợp lệ là **những trường hợp khác nhau**, không phải cho A dùng `N=128` rồi B dùng `N=1.048.576`. Trong mỗi trường hợp, **cùng dữ liệu được cấp cho cả A và B**.

### Bảng kiểm trước khi bắt đầu

- Có **một đầu ra chuẩn** hoặc oracle độc lập không?
- Có bước **cấp phát/chuyển đổi** chỉ được tính ở một phía không?
- Có hàm nào **sửa input** làm lần chạy sau dùng dữ liệu khác không?
- Có lazy evaluation khiến một nhánh thực tế **không tính hết** dữ liệu không?
- Hai nhánh có cùng quy tắc **overflow, floating-point và null** không?
- Có chênh lệch **số lượng công việc** như một bên dừng sớm, bên kia duyệt hết không?

Nếu chưa trả lời rõ các câu này, hoãn kết luận về hiệu năng.

## 5. Kiểm chứng tính đúng bằng oracle trước khi đo

Benchmark chạy nhanh nhưng trả sai giá trị là một thất bại. Với phép tổng số nguyên, ta có thể kiểm chứng hai biến thể bằng một **oracle dùng `BigInteger`**, chỉ chạy ngoài đường đo:

```java
import java.math.BigInteger;
import java.util.Arrays;
import java.util.Random;

public final class ComparableWorkDemo {
    public static long indexedLoop(int[] values) {
        if (values == null) throw new IllegalArgumentException("values");
        long sum = 0L;
        for (int i = 0; i < values.length; i++) {
            int value = values[i];
            if (value >= 0) sum += value;
        }
        return sum;
    }

    public static long primitiveStream(int[] values) {
        if (values == null) throw new IllegalArgumentException("values");
        return Arrays.stream(values)
            .filter(v -> v >= 0)
            .asLongStream()
            .sum();
    }

    // Oracle độc lập: không dùng Stream hoặc thuật toán index bên trên.
    private static long reference(int[] values) {
        BigInteger total = BigInteger.ZERO;
        for (int v : values) {
            if (v >= 0) {
                total = total.add(BigInteger.valueOf(v));
            }
        }
        return total.longValueExact();
    }

    private static void check(int[] values) {
        int[] before = values.clone();
        long expected = reference(values);
        long byLoop = indexedLoop(values);
        long byStream = primitiveStream(values);

        if (expected != byLoop || expected != byStream) {
            throw new AssertionError("Hai biến thể khác kết quả chuẩn");
        }
        if (!Arrays.equals(values, before)) {
            throw new AssertionError("Một biến thể đã sửa input");
        }
    }

    public static void main(String[] args) {
        check(new int[0]);
        check(new int[] {-5, -1});
        check(new int[] {0});
        check(new int[] {4, -3, 7, 0, -2, 11});
        check(new int[] {
            Integer.MAX_VALUE, Integer.MAX_VALUE, -1
        });

        Random random = new Random(2026L);
        int[] randomData = new int[10_000];
        for (int i = 0; i < randomData.length; i++) {
            randomData[i] = random.nextInt(2001) - 1000;
        }
        check(randomData);
        System.out.println("Tất cả phép kiểm chứng đã đạt.");
    }
}
```

Lưu vào `ComparableWorkDemo.java` và có thể chạy bằng:

```text
javac ComparableWorkDemo.java
java ComparableWorkDemo
```

Trong bài học này, **không thực thi lệnh**; ví dụ được cung cấp để người học tự chạy. `BigInteger` làm oracle dễ quan sát và kiểm tra tràn, nhưng **không đưa oracle vào microbenchmark** vì nó thực hiện công việc khác với hai biến thể được so sánh.

### Vì sao dùng `long` ở cả hai nhánh?

Mỗi phần tử là `int`, nhưng `IntStream.sum()` sẽ trả về `int` và có thể tràn. Do đó, dùng `asLongStream().sum()` là điều kiện quan trọng để giữ **cùng kết quả** với vòng `for` tích lũy `long`.

Trong giới hạn chiều dài mảng Java thực tế được biểu diễn bằng `int`, tổng của tất cả `int` không âm trong một mảng vẫn nằm trong miền `long`. Với nguồn `long`, nhiều mảng cộng dồn hoặc phép tổng tài chính, phải đánh giá miền lại. Không dùng “chúng ta chỉ đo tốc độ” để bỏ qua overflow.

## 6. Vì sao một vòng `System.nanoTime()` thường chưa đủ?

Một phép đo đơn giản có thể trông như:

```java
long begin = System.nanoTime();
long result = ComparableWorkDemo.indexedLoop(values);
long elapsed = System.nanoTime() - begin;
System.out.println(result + ": " + elapsed + " ns");
```

`System.nanoTime()` thích hợp cho **thời gian đã trôi** trong cùng tiến trình, nhưng con số duy nhất này có thể bị chi phối bởi:

- **JIT warm-up/tiered compilation:** đoạn code chưa được biên dịch hoặc đang tối ưu giữa chừng.
- **Class loading và khởi tạo:** lần gọi đầu có chi phí ngoài thuật toán.
- **Cấp phát và GC:** bộ nhớ từ pha trước gây pause hoặc thay đổi cache.
- **Scheduler:** OS tạm dừng thread để chạy công việc khác.
- **CPU frequency/thermal:** xung nhịp thay đổi do turbo, công suất hoặc nhiệt.
- **Bộ nhớ đệm:** dữ liệu đang ở L1/L2/L3 hay cần DRAM, lần đầu có page fault không.
- **Độ phân giải và overhead đồng hồ:** phép quá nhỏ có thể gần mức nhiễu của cơ chế đo.
- **Dead-code elimination/constant folding:** compiler có thể không cần thực hiện toàn bộ công việc nếu đầu ra không ảnh hưởng hành vi có thể quan sát.

Đo một lượt không đủ để phân biệt những nguyên nhân trên. `Thread.sleep` trước mỗi lượt hoặc chạy “một triệu lần trong một loop” tự viết không tự xử lý đúng các vấn đề JIT, inlining, GC hay loại bỏ công việc.

Với Java, **JMH (Java Microbenchmark Harness)** thường là điểm khởi đầu phù hợp để đo phép toán nhỏ có kiểm soát. Nhưng JMH cũng không làm biến mất sự khác nhau về dữ liệu, phần cứng hoặc hợp đồng: ta vẫn phải thiết kế đúng thí nghiệm.

## 7. JMH: cùng `int[]`, cùng phép lọc–cộng

Đoạn sau là **mẫu benchmark JMH** cho JDK 17, sử dụng hai hàm của `ComparableWorkDemo` ở mục 5. Nó yêu cầu dự án đã tích hợp JMH, không thể chỉ biên dịch bằng `javac` thuần nếu thiếu dependency và trình chạy benchmark.

```java
import java.util.Random;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class SameDataBenchmark {
    @Param({"128", "65536", "1048576"})
    public int size;

    @Param({"10", "50", "90"})
    public int nonNegativePercent;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        values = new int[size];
        Random random = new Random(
            2026L + size * 31L + nonNegativePercent
        );
        for (int i = 0; i < size; i++) {
            boolean accepted =
                random.nextInt(100) < nonNegativePercent;
            values[i] = accepted
                ? random.nextInt(1001)
                : -1 - random.nextInt(1000);
        }

        // Kiểm tra một lần ngoài khoảng đo được ghi nhận.
        long a = ComparableWorkDemo.indexedLoop(values);
        long b = ComparableWorkDemo.primitiveStream(values);
        if (a != b) throw new AssertionError("Khác kết quả");
    }

    @Benchmark
    public long indexedLoop() {
        return ComparableWorkDemo.indexedLoop(values);
    }

    @Benchmark
    public long primitiveStream() {
        return ComparableWorkDemo.primitiveStream(values);
    }
}
```

### Giải thích thiết kế

1. `@State(Scope.Thread)` tạo state theo thread benchmark. Trong phép đo **một luồng**, mỗi biến thể dùng mảng được chuẩn bị theo cùng tham số/seed; không có sửa input ở các hàm. Khi đo nhiều thread, phạm vi state cần được ghi rõ thay vì mặc định các thread chia một mảng.
2. `@Setup(Level.Trial)` **sinh dữ liệu ngoài vùng đo**. Vì câu hỏi là chi phí **duyệt dữ liệu đã tồn tại**, không cần đo thời gian `new int[]`, `Random` hay nạp dữ liệu.
3. Với mỗi bộ `size` và `nonNegativePercent`, hai benchmark dùng **cùng quy tắc tạo mảng** và cùng phép tính; không cho một bên nhận dữ liệu toàn số dương và bên kia nhận dữ liệu ngẫu nhiên.
4. Hàm benchmark trả `long` để harness có thể tiêu thụ kết quả, giảm nguy cơ phép tính bị loại bỏ. Điều này không thay thế việc kiểm chứng bytecode/machine code khi nghi ngờ tối ưu sai lệch.
5. `@Warmup`, `@Measurement` và `@Fork` tách giai đoạn làm nóng, lấy mẫu và chạy JVM độc lập. Thông số là **điểm bắt đầu minh họa**, không phải chuẩn bắt buộc cho mọi CPU/workload.
6. Đo `Mode.AverageTime` trả **thời gian trung bình của một invocation**, trong đó một invocation thực hiện **một lượt quét cả mảng**. Không nhầm thời gian cho cả mảng với thời gian cho một phần tử.

Để đo **allocation/op**, có thể dùng profiler GC của JMH, ví dụ tùy cách đóng gói runner:

```text
java -jar benchmarks.jar SameDataBenchmark -prof gc
```

Lệnh này chỉ là ví dụ nếu dự án đã tạo JMH `benchmarks.jar`. Không được suy luận rằng mọi dự án đều có file đó hoặc phiên bản JMH/GC profiler nào cũng cung cấp đầy đủ cùng bộ chỉ số.

### Ranh giới của kết luận

Đây là benchmark về **cách viết và thực thi một phép duyệt `int[]`**, chưa phải benchmark việc nhận sự kiện từ JSON, chuyển từ `List<Integer>` sang `int[]`, ghi kết quả hay tính trên ECS. Nếu sản phẩm làm những việc đó trong mỗi request, phải làm thêm thí nghiệm end-to-end.

## 8. Warm-up, fork và thứ tự thử nghiệm

JVM có thể thay đổi mã máy sau khi quan sát đường chạy nóng. Vì thế cần tách:

- **Warm-up:** chạy đủ để hành vi JIT và cấp phát đạt trạng thái tương đối ổn định theo mục tiêu đo.
- **Measurement:** lấy nhiều mẫu, kiểm tra độ biến thiên.
- **Fork:** chạy trong các tiến trình JVM độc lập để giảm phụ thuộc lịch sử của một tiến trình.
- **Invocation/iteration:** phân biệt số lần gọi phương thức với một khoảng thời gian JMH đo nhiều invocation.

Không có ngưỡng “warm-up 3 lần là đủ” phổ quát. Một vòng nhỏ có thể được tối ưu nhanh, trong khi benchmark liên quan class loading, GC, large heap hoặc compiler phức tạp cần điều kiện khác. Nên kiểm tra kết quả theo iteration và độ ổn định giữa các fork.

### Vì sao nên thay đổi hoặc cân bằng thứ tự A/B?

Nếu luôn chạy **A trước B**, B có thể được hưởng dữ liệu nóng trong cache, hoặc ngược lại chịu CPU đã nóng và giảm xung. Cách đánh giá tốt hơn là:

1. Dùng harness chạy các biến thể qua **nhiều fork**.
2. Với các thí nghiệm lớn, cân bằng hoặc ngẫu nhiên hóa **thứ tự các lần chạy độc lập**.
3. Ghi lại cấu hình và điều kiện môi trường ở từng phiên.
4. Tránh quyết định từ một lượt A nhanh nhất và một lượt B chậm nhất.

Không tự chèn một vòng `A(); B();` trong một benchmark rồi chia thời gian khi chưa xét cache carry-over và compiler optimization; cách “paired” đó cũng có thể thiên vị.

## 9. Dữ liệu thử nghiệm: kích thước và phân bố là hai biến riêng

Một mảng `N=1.000.000` không nói đủ về workload:

| Biến đặc tính dữ liệu | Ví dụ kiểm tra | Vì sao có thể làm hiệu năng khác? |
| --- | --- | --- |
| Số phần tử `N` | 128, 65.536, 1.048.576 | Overhead cố định khác băng thông/working set |
| Tỷ lệ phần tử qua filter | 0%, 10%, 50%, 90%, 100% | Hành vi nhánh và số phép cộng |
| Phân bố vị trí | Xen kẽ, thành khối, ngẫu nhiên có seed | Branch prediction và locality |
| Độ lớn giá trị | Số nhỏ/lớn trong miền `int` | Ảnh hưởng chủ yếu tới semantics/overflow; không mặc định làm phép cộng integer khác chi phí |
| Sắp xếp | Tăng dần, giảm dần, ngẫu nhiên | Có thể ảnh hưởng cache/nhánh và thuật toán dùng tìm kiếm |
| Tỷ lệ khóa trùng | 10 khóa, 1 triệu khóa | Hash/group-by phụ thuộc cardinality và phân bố |
| Lặp lại truy vấn | Một lần, 100 lần trên cùng input | Chi phí chuyển layout có được amortize không? |
| Kích thước payload | Object nhỏ, object có mảng byte lớn | Working set, GC và retention |

**Seed cố định** giúp tái lập cùng dataset, nhưng một seed duy nhất có thể tình cờ cho pattern thuận lợi riêng. Sau khi thiết lập một bộ seed cố định dùng chung cho A/B, có thể thử nhiều seed đại diện, ghi kết quả theo từng workload; không để biến thể A và B tự sinh hai seed khác nhau trong cùng phép so.

### Thứ gì cần giữ hằng số?

Trong **mỗi** bộ tham số `(N, nonNegativePercent, seed)`, tạo đúng một bộ dữ liệu logic. Nếu so đúng cùng `int[]`, để cả hai phương thức chỉ **đọc** nó. Nếu một phương thức sửa dữ liệu, phải reset trạng thái theo một quy tắc được đo/công bố ở cả hai bên, hoặc đổi thiết kế benchmark.

Một lỗi thường gặp là phương án A **sort input tại chỗ** để tăng locality, rồi B chạy trên mảng đã sắp. Như vậy A và B không còn cùng điều kiện dữ liệu; cần clone/sinh lại input trước mỗi lượt theo hợp đồng, và tính chi phí clone vào phạm vi phù hợp.

## 10. Hiệu năng của phép tính và hiệu năng của pipeline là hai câu hỏi

Một microbenchmark có thể chỉ đo:

```text
đã có int[]  →  filter + sum  →  long
```

Nhưng một request thật có thể là:

```text
HTTP/JSON bytes → parse → validate → object/list
               → chuyển sang int[] → filter + sum
               → serialize result → network
```

Nếu thay đổi layout giúp kernel từ `20 ms` xuống `5 ms` nhưng chuyển đổi sang mảng tốn thêm `30 ms` mỗi request, **tổng thời gian request có thể tăng**, dù kernel nhanh hơn rõ rệt.

### Tách hai phép đo không mâu thuẫn

| Phép đo | Bao gồm | Trả lời |
| --- | --- | --- |
| **Kernel-only** | Dữ liệu đã sẵn sàng, chạy một phép tính xác định | Cách tính/layout nào tốt cho kernel? |
| **Preparation-only** | Parse, validate, copy hoặc xây index/layout | Chi phí chuẩn bị là bao nhiêu? |
| **End-to-end** | Input thực → chuẩn bị → tính → output/commit | Thay đổi có giúp hệ thống thật không? |
| **Repeated-query** | Chuẩn bị một lần, tính `K` lần | Khi nào chi phí chuẩn bị được amortize? |

Một báo cáo có thể nêu cả bốn kết quả. Đừng so `kernel-only` của SoA với `end-to-end` của AoS và gọi đó là so sánh hai biểu diễn bộ nhớ.

## 11. So AoS và SoA: cùng dữ liệu logic, đổi đúng layout

Với dữ liệu mô phỏng, một phép toán có thể là:

```text
for each entity i:
    newX[i] = oldX[i] + velocityX[i] * dt
```

Hai cách biểu diễn:

```java
record Motion(float x, float velocityX) {}
Motion[] rows;          // AoS logic: mỗi record có x và velocityX.

float[] x;              // SoA: cột x.
float[] velocityX;      // SoA: cột velocityX.
```

Để đo **layout** thay vì hai thuật toán khác nhau:

1. Sinh một tập cặp `(x[i], velocityX[i])` có seed và miền số xác định.
2. Xây **cả hai biểu diễn từ cùng tập cặp**, không dùng hai random generator độc lập với kết quả khác nhau.
3. Giữ cùng công thức `x + v * dt`, cùng số phần tử và cùng chính sách rounding/overflow.
4. Cả hai nhánh ghi **kết quả ra buffer riêng**, hoặc đều cập nhật tại chỗ với quy tắc reset giống nhau; tránh để nhánh chạy thứ hai đọc giá trị nhánh đầu đã sửa.
5. Kiểm tra output theo từng entity ID, không chỉ so tổng giá trị vì một phép hoán vị nhầm hàng có thể giữ tổng bằng nhau.
6. Đo riêng **thời gian chuyển đổi** từ nguồn nghiệp vụ sang layout mục tiêu.

### Độ chính xác float và FMA

Khi đổi layout hoặc bật SIMD, runtime/compiler có thể dùng cách gom phép tính khác, gây khác biệt làm tròn. Nếu hợp đồng yêu cầu bitwise identical, phải kiểm soát thứ tự phép toán, cách tính và chính sách FMA; nếu chấp nhận sai số, phải định nghĩa tolerance có căn cứ trước khi đo. Không được gọi một kết quả sai entity hoặc sai đơn vị là “sai số float chấp nhận được”.

### AoS trên JVM không chắc là các object liền kề

`Motion[]` là **mảng tham chiếu tới object `Motion`**, không phải một vùng inline chứa `x,velocityX` liên tục cho từng hàng theo hợp đồng Java. SoA với `float[]` có payload nguyên thủy liên tiếp; AoS thông qua record object có chi phí pointer chasing/cấp phát khác nhau. Nếu có cơ chế inline/value types ở một nền tảng khác, phải ghi rõ layout thực tế.

**Kết luận hợp lệ:** “Trên JDK/CPU/dataset này, thay layout cho cùng phép toán thay đổi chi phí kernel và chi phí cấp phát theo cách đo được.” **Không hợp lệ:** “SoA luôn nhanh hơn mọi AoS, với mọi kích thước hoặc mọi phép truy vấn.”

## 12. Chi phí chuyển layout và điểm hòa vốn

Giả sử cần tính `K` lượt trên cùng nguồn. Đặt:

- `B_A`: chi phí chuẩn bị biểu diễn A.
- `B_B`: chi phí chuẩn bị biểu diễn B.
- `C_A`: chi phí một lượt tính trên A.
- `C_B`: chi phí một lượt tính trên B.

Tổng chi phí:

```text
T_A(K) = B_A + K × C_A
T_B(K) = B_B + K × C_B
```

Nếu B có kernel nhanh hơn (`C_B < C_A`) nhưng chuẩn bị tốn hơn (`B_B > B_A`), thì B chỉ tiết kiệm tổng thời gian khi:

```text
K > (B_B - B_A) / (C_A - C_B)
```

Đây là **điểm hòa vốn lý thuyết** khi các chi phí được xem như hằng số. Trong thực tế, JIT, GC, cache, memory bandwidth và khối lượng dữ liệu có thể làm `C_A/C_B` đổi theo `K`. Phải xác nhận với thí nghiệm repeated-query.

Nếu hệ thống chỉ tính một lần rồi hủy dữ liệu, SoA có thể không đáng chi phí convert; nếu nhiều system ECS quét cùng cột qua hàng nghìn frame, chuyển layout có thể được hoàn vốn. **Số lần dùng lại dữ liệu** là một tham số quan trọng của phép đo.

## 13. So batch và từng phần tử: đo cả ranh giới công bố

Xử lý theo lô thường giảm số lời gọi, cấp phát, round-trip mạng hoặc thao tác đồng bộ. Nhưng nếu chỉ đo:

```text
A: một lệnh tính cho 1 item
B: một lệnh tính cho 1 batch 1.000 item
```

thì `ns/op` của hai bên **không có cùng đơn vị công việc**. Phải chuẩn hóa:

```text
ns/item = thời gian xử lý / số item thực sự hoàn tất
items/s = số item hoàn tất / thời gian đo
```

Ngoài ra phải kiểm tra cùng chính sách:

- Validation mỗi item, không bỏ qua những trường hợp lỗi ở một nhánh.
- Ghi/commit có ngữ nghĩa như nhau; `at-least-once`, idempotency và retry không được thay đổi âm thầm.
- Batch cuối ngắn vẫn phải được xử lý, không đếm trùng hoặc mất item.
- Latency của item riêng có thể tăng do chờ đủ batch; throughput tốt hơn không đồng nghĩa trải nghiệm mọi request tốt hơn.
- Bộ nhớ đỉnh có thể tăng theo `maxBatchRows × maxInFlightBatches`; theo dõi cả peak heap và queue.

Khi so batch với từng item, **đơn vị đầu ra và mức độ hoàn tất** phải giống nhau. Nếu B chỉ ghi vào bộ đệm nhưng chưa flush/commit khi đồng hồ dừng, đó là kết quả sai lệch.

## 14. SIMD: phải chứng minh tính tương đương trước khi so lane

Một vòng scalar và một phiên bản vector/SIMD cần cùng:

1. **Dữ liệu đầu vào**, cùng dtype và layout (trừ khi chính layout là biến thử).
2. **Phép tính** và miền số, overflow/rounding được định nghĩa.
3. **Số phần tử** được xử lý, kể cả phần đuôi khi `N` không chia hết vector width.
4. **Mask/điều kiện lọc**, không cộng thêm lane không hợp lệ.
5. **Quy tắc alias và quyền ghi**, bảo đảm output không sửa input còn được dùng.
6. **Kết quả cuối** sau reduction; với float, dùng quy tắc tolerance/bitwise có căn cứ.

Một phép thử hữu ích gồm `N = 0, 1, W-1, W, W+1, 2W-1, 2W, 2W+1`, với `W` là số phần tử trên vector của **một đường chạy cụ thể**. Mục tiêu là tìm lỗi tail/mask, không coi `W` là hằng số portable của mọi CPU.

**Không suy luận “đã vector hóa” chỉ vì nguồn viết theo cột.** JIT/hardware/compiler quyết định việc phát sinh lệnh SIMD. Nếu muốn xác nhận, dùng thông tin code generation hoặc profiler phù hợp nền tảng; phép đo thời gian nhanh hơn **một mình nó** không chứng minh đã dùng SIMD.

## 15. Cache, locality và trạng thái nóng/lạnh

CPU thường trao đổi dữ liệu theo các cache line; cache hit/miss và working set ảnh hưởng đáng kể tới kết quả. Hai tình huống đều hữu ích nhưng trả lời câu hỏi khác:

| Kịch bản | Đặc điểm | Câu hỏi |
| --- | --- | --- |
| **Hot-cache** | Quét lặp lại cùng mảng nhỏ, dữ liệu có thể đã ở cache | Kernel chạy nhanh đến đâu khi dữ liệu gần CPU? |
| **Cold/large working set** | Đọc nhiều mảng hoặc tập lớn vượt cache | Băng thông, latency DRAM và locality ảnh hưởng thế nào? |
| **Random access** | Chạm những vị trí rải rác | Pointer chasing, TLB, prefetch có bị giới hạn? |
| **Sequential access** | Quét liên tiếp theo cột | Có tận dụng spatial locality và băng thông không? |

Không cho A đọc mảng nóng lặp 10.000 lần còn B đọc mảng mới chưa chạm trang lần nào. Nếu mục tiêu là thay layout để tối ưu locality, cần **đo trên cùng tập bản ghi logic**, với hot/cold được xác định thành **hai điều kiện thử riêng**.

### Bẫy ép “cold cache”

Tạo một mảng rất lớn và quét để “xóa cache” trước mỗi phép đo có thể thêm chi phí băng thông, TLB và lịch scheduler; cũng không bảo đảm mọi CPU cache bị làm lạnh theo đúng cách kỳ vọng. Nếu cần thí nghiệm về cold-cache, mô tả thủ tục, xác nhận bằng profiler/counters nếu có, và **đo độc lập tác động của chính thủ tục chuẩn bị**.

Đối với đa socket/NUMA, vị trí cấp phát và core chạy có thể thay đổi chi phí truy cập. Khi cố định affinity/NUMA policy, phải ghi rõ điều kiện đo; không áp giả định từ một máy thử lên mọi máy sản xuất.

## 16. Allocation, GC và lifetime dữ liệu

Hai phương án có cùng thời gian tính trong một microbenchmark vẫn có thể khác rõ khi chạy lâu trong server:

- **Allocation rate:** byte hoặc object cấp phát trên mỗi request/batch.
- **Live set:** tập object còn sống sau các chu kỳ xử lý.
- **GC pause và CPU GC:** thời gian/CPU dành cho thu gom.
- **Peak heap/RSS:** bộ nhớ đỉnh, gồm cả overhead native ở ngoài heap.
- **Retention:** cache, listener, queue hoặc snapshot giữ dữ liệu sau khi đã hết nhiệm vụ.

Ví dụ một API Stream có thể tạo vài object pipeline ngắn sống; JIT có thể inline hoặc loại bỏ một số cấp phát. Ngược lại, chuyển `int[]` sang `List<Integer>` có thể làm tăng footprint của wrapper/tham chiếu. **Đừng suy ra lượng allocation từ số lần xuất hiện từ khóa `new` trong source**.

Khi đo, nên xem `allocation bytes/op` và GC cùng thời gian; nhưng chỉ tăng cấp phát chưa chứng minh ứng dụng chậm hơn nếu tổng pipeline vẫn đáp ứng mục tiêu. Với hệ thống phục vụ lâu dài, một cache được giữ không giới hạn có thể nguy hiểm hơn một lượng allocation tạm lớn nhưng được thu hồi.

### Giữ hợp đồng dữ liệu khi tối ưu cấp phát

Một phương án “tối ưu” bằng cách trả lại **cùng buffer mutable** thay vì copy có thể làm benchmark chạy nhanh hơn, nhưng thay đổi quyền sở hữu dữ liệu. Nếu caller vẫn được phép giữ snapshot bất biến theo hợp đồng cũ, hai phương án **không tương đương** và không được so như một tối ưu hợp lệ.

Muốn đánh giá ownership transfer/buffer pooling, thiết kế **thí nghiệm riêng** với cùng hợp đồng mới: ai được ghi, khi nào publish, khi nào release, xử lý cancellation/retry thế nào. Sau đó đo lại throughput/GC/end-to-end.

## 17. Thống kê: trung bình, phân bố và độ chắc chắn

Một kết quả benchmark không chỉ là số trung bình. Cần xem:

- **Số lần đo và số fork độc lập:** JMH đo nhiều iteration trong từng JVM; chúng không luôn là mẫu thống kê độc lập.
- **Độ phân tán:** dao động giữa iteration, fork hoặc lần chạy độc lập.
- **Outlier:** pause, load nền, thermal throttling; ghi lại lý do trước khi loại mẫu, không bỏ chỉ vì không hợp kết luận.
- **Khoảng tin cậy:** phụ thuộc mô hình thống kê và cách lấy mẫu; đừng biến khoảng ước lượng thành “xác suất 95% một lần chạy tiếp theo nằm trong đây”.
- **Kích thước hiệu ứng:** sự khác biệt có lớn hơn nhiễu và có đủ quan trọng với người dùng hay không?
- **Tính ổn định:** thay JDK, kích thước N, seed, số luồng hoặc cache state có đảo kết luận không?

### Công thức để đọc chênh lệch

Với **thời gian nhỏ hơn là tốt hơn**:

```text
speedup(B so với A) = time(A) / time(B)
time_reduction(%) = 100 × (time(A) - time(B)) / time(A)
```

Ví dụ **thuần minh họa toán học**, không phải số đo thực tế: nếu một phép tính A tốn `12 ms` và B tốn `8 ms`, thì speedup là `1,5×`, mức giảm thời gian là `33,3%`. Không gọi “B nhanh hơn 50%” và “giảm thời gian 50%” là cùng một điều: tỷ lệ throughput và tỷ lệ thời gian có mẫu số khác nhau.

Với **throughput lớn hơn là tốt hơn**, `throughput(B)/throughput(A)` mới là tỷ lệ cải thiện trực tiếp của số công việc hoàn tất trên giây. Chỉ dùng công thức thời gian↔throughput nghịch đảo đơn giản khi **cùng số lượng công việc, cùng điều kiện concurrency**.

### Khi nào kết luận “chưa đủ bằng chứng”?

Nếu chênh lệch nhỏ hơn biến thiên giữa fork, hoặc dấu của chênh lệch thường đảo qua nhiều lần chạy, hãy báo **“không phát hiện khác biệt đáng tin cậy trong điều kiện đã đo”**. Điều đó không đồng nghĩa chứng minh A và B luôn bằng nhau; có thể thử workload lớn hơn, giảm nhiễu hoặc đặt một ngưỡng khác biệt tối thiểu có ý nghĩa.

## 18. Latency, throughput, tail và tải hệ thống

Đối với một microbenchmark tuần tự, `avg time/op` thường đủ làm thước đo chính. Đối với dịch vụ:

| Chỉ số | Dùng khi | Lưu ý |
| --- | --- | --- |
| **Throughput** (`ops/s`, `rows/s`) | Khả năng xử lý tổng | Ghi rõ **hoàn tất** hay chỉ enqueue |
| **Mean latency** | Chi phí trung bình của yêu cầu | Dễ bị che bởi vài yêu cầu rất chậm |
| **p95/p99 latency** | Trải nghiệm ở đuôi phân bố | Cần đủ mẫu, tải và cách lấy mẫu phù hợp |
| **CPU time / CPU utilization** | Xác định mức dùng CPU | CPU 100% không tự chứng minh tối ưu |
| **Allocation/GC** | Phân tích pause, throughput | Ghi heap/collector và thời gian đo |
| **Peak memory** | Bộ nhớ và rủi ro OOM | Heap khác RSS/native memory |
| **I/O/network bytes** | Pipeline lưu trữ/batch | Đếm cả shuffle/spill/commit |

**p99 của một lượt load test không phải p99 của toàn bộ sản phẩm**, đặc biệt nếu bộ tạo tải không tạo đúng phân bố request hoặc không đo thời gian xếp hàng. Một phép thử closed-loop có thể giảm tốc độ phát request khi server chậm, làm che bớt tail latency (*coordinated omission*); cần thiết kế load generation và thời điểm bắt đầu/hoàn tất cho phù hợp mục tiêu.

Nếu một thay đổi tăng throughput nhưng làm p99 latency và peak memory xấu đi, lựa chọn cuối cùng phụ thuộc **SLO** và ngân sách tài nguyên, không phải “benchmark nào thắng”.

## 19. Đa luồng và false sharing: phải giữ concurrency tương đương

Một benchmark đa luồng cần quy định:

- **Số worker** và số core/hardware threads có thể sử dụng.
- **Chia dữ liệu:** mỗi worker được giao đoạn nào, có chồng index hay không?
- **Sở hữu vùng ghi:** local accumulator, shared atomic counter hay một shared map?
- **Cách công bố:** khi nào partial result được gộp, `join`/barrier/commit hoàn tất?
- **Tổng công việc:** cùng số bản ghi **được xử lý thành công**, không chỉ cùng số task đã submit.

False sharing xảy ra khi worker ghi các biến logic khác nhau nhưng chúng thuộc cùng cache line. Nếu so hai chiến lược partition mà một bên tạo false sharing còn bên kia không, điều đó có thể là **hiệu ứng layout cần nghiên cứu**, nhưng phải gọi đúng tên biến thử và xác minh bằng đối chứng/counters phù hợp.

**Phép đo một luồng không chứng minh khả năng mở rộng đa luồng.** Ngược lại, tăng gấp đôi số worker nhưng throughput gần như không đổi có thể do băng thông bộ nhớ, lock, GC, NUMA hoặc I/O. Không quy mọi giới hạn scaling cho false sharing.

### Cảnh báo về `parallelStream`

Nếu so `Stream` tuần tự với `parallelStream`, bạn đã thay **mô hình thực thi và số luồng**, không còn là thí nghiệm chỉ về cú pháp. Đây là câu hỏi hợp lệ, nhưng phải thiết kế **thí nghiệm concurrency riêng** với cùng output, cùng deadline, cùng số dữ liệu và kiểm tra tác động common pool lên công việc khác.

## 20. Giải thích kết quả bằng profiler, không đoán

Benchmark cho biết **có khác biệt**; profiler/counter thường giúp xác định **vì sao**. Một số hướng kiểm tra:

| Quan sát | Giả thuyết | Đo thêm |
| --- | --- | --- |
| Vòng lớn chậm hơn nhiều so với vòng nhỏ tính theo ns/item | Working set, băng thông hoặc cache | Cache/DRAM counters, throughput theo N |
| Stream tạo allocation/op cao | Pipeline/object không được tối ưu hết | JMH GC profiler, allocation trace |
| Thêm thread không tăng throughput | Lock, memory bandwidth, false sharing, GC | CPU/lock/PMU/GC, phân vùng |
| SoA có kernel nhanh nhưng request chậm hơn | Chi phí convert/copy/materialize | Preparation + end-to-end |
| Dùng SIMD nhưng chỉ nhanh trên dữ liệu phù hợp | Tail, mask, branch, compiler | Disassembly/counters theo nền tảng, test N quanh W |
| p99 tăng khi batch size lớn | Chờ gom batch, queue hoặc GC | Queue latency, batch fill time, GC pauses |
| Kết quả giữa fork dao động mạnh | Scheduling, DVFS, nhiệt, background load | CPU frequency/thermal, môi trường cô lập |

**Hardware performance counters** có thể hữu ích để quan sát cache misses, branch misses hoặc coherence events, nhưng tên và ý nghĩa sự kiện phụ thuộc CPU/OS và quyền truy cập PMU. Một cache miss cao chưa đủ kết luận có pointer chasing hay false sharing; cần đối chiếu với layout, access pattern và biến thể thử nghiệm.

JIT compilation log hoặc disassembly có thể giúp xác nhận compiler đã inline/vectorize một đường nóng, nhưng đây là **công cụ chẩn đoán chuyên sâu**, không phải điều kiện để bắt đầu mọi benchmark. Với môi trường production, không bật profiler nặng hoặc heap dump mà không xét overhead và dữ liệu nhạy cảm.

## 21. Giới hạn tối ưu tổng thể: quy tắc Amdahl

Nếu kernel chỉ chiếm một phần nhỏ của request, tăng tốc kernel có thể tác động ít tới tổng:

```text
Speedup_total = 1 / ((1 - p) + p / s)
```

Trong đó `p` là phần thời gian ban đầu dành cho đoạn được cải thiện (`0..1`), và `s` là hệ số tăng tốc **của đoạn đó**. Ví dụ toán học: đoạn tính chiếm 20% tổng thời gian (`p = 0,2`) và nhanh gấp đôi (`s = 2`), tổng speedup lý thuyết:

```text
1 / (0,8 + 0,2 / 2) = 1 / 0,9 ≈ 1,111...
```

Tức tổng request nhanh khoảng **1,11×**, không phải **2×**. Mô hình này giả định thành phần thời gian không đổi và không cộng thêm overhead mới; thực tế, chuyển layout, memory pressure hoặc thay concurrency còn có thể thay đổi những phần khác.

Đây là lý do cần kết hợp **profile đường nóng** với **end-to-end benchmark** trước khi đầu tư một tối ưu phức tạp. Tối ưu đoạn hiếm khi chạy có thể có tác động nhỏ hơn cải thiện một lần truy cập I/O hoặc giảm một bước materialization thừa.

## 22. Mẫu báo cáo phép đo có thể kiểm tra lại

Một báo cáo ngắn, đủ giá trị để người khác tái hiện, nên có các trường sau:

| Mục | Điều cần điền |
| --- | --- |
| **Câu hỏi** | So `for` và primitive stream **trên cùng `int[]`** để lọc và cộng |
| **Hợp đồng đúng/sai** | `value >= 0`, tổng `long`, không sửa input, cùng kết quả oracle |
| **Biến thể** | Tên hàm, commit/code revision và thay đổi thực sự |
| **Dataset** | N, seed, phân bố và chính sách tạo/snapshot |
| **Môi trường** | CPU/kiến trúc, RAM, OS, JDK version, GC, cấu hình heap |
| **Harness** | JMH version, forks, warm-up, measurement, mode và threads |
| **Phạm vi đồng hồ** | Kernel-only hay parse/convert/compute/output |
| **Kết quả** | Đơn vị, trung tâm, độ phân tán, từng cấu hình; không chỉ số tốt nhất |
| **Tài nguyên** | Allocation/op, GC, working set, peak heap/RSS nếu liên quan |
| **Kiểm chứng** | Output equality, không mutate input, edge cases và tính ổn định |
| **Giới hạn** | Dữ liệu hot-cache, số core, tải nền, sample size, yếu tố chưa đo |
| **Quyết định** | Tối ưu nào phù hợp SLO/bảo trì; cần thử trên pipeline thực không |

### Ví dụ mẫu điền số liệu (chừa trống vì chưa đo)

```text
Experiment: indexedLoop vs primitiveStream
Input: same int[], N=________, nonNegativePercent=____, seed=____
JDK/CPU/GC: _________________________________________________
JMH: ____ forks, ____ warm-up iterations, ____ measurements
Scope: 1 invocation = one full scan of N elements
Correctness: oracle PASS / FAIL; input unchanged PASS / FAIL

Variant          mean time/op       variation       allocation/op
indexedLoop      [chưa đo]          [chưa đo]        [chưa đo]
primitiveStream  [chưa đo]          [chưa đo]        [chưa đo]

Conclusion: chưa có kết luận khi chưa chạy thí nghiệm.
```

**Không tự điền số liệu giả vào báo cáo thực.** Một ví dụ toán học để giải thích công thức phải được gắn nhãn minh họa; các kết quả đo được phải có cấu hình và nguồn phép đo.

## 23. Những sai lầm thường gặp

1. **Đổi nhiều yếu tố cùng lúc:** từ `int[]` + `for` sang `List<Integer>` + `parallelStream`, rồi quy mọi chênh lệch cho Stream.
2. **So hai input khác nhau:** seed, tỷ lệ giá trị qua filter, thứ tự hoặc số phần tử khác.
3. **Không kiểm thử tính đúng:** một bên dùng `int` và tràn, bên kia dùng `long` nhưng vẫn lấy thời gian làm tiêu chí duy nhất.
4. **Đưa cấp phát vào phép đo của một nhánh nhưng không nhánh còn lại.**
5. **Đo Stream lười không có terminal operation:** một bên không thực hiện công việc được giao.
6. **Đo kết quả không được dùng:** compiler có thể loại bỏ hoặc hoist công việc.
7. **Đo một lần bằng `nanoTime` rồi công bố phần trăm chính xác tới hai chữ số.**
8. **Bỏ warm-up/fork:** lịch sử JIT và trạng thái runtime quyết định con số.
9. **So A lúc máy rảnh, B lúc đang có tiến trình nền nặng.**
10. **Chỉ chọn lượt chạy tốt nhất:** bỏ qua độ biến thiên, thermal throttling và outlier.
11. **Gộp mọi kích thước mảng vào một con số:** working set nhỏ và lớn có thể bị giới hạn bởi phần cứng khác nhau.
12. **Tin seed cố định đồng nghĩa đại diện workload thực tế:** cần nhiều phân bố và seed có kiểm soát.
13. **Nhầm `ns/op` của một batch với `ns/op` của một phần tử.**
14. **Chỉ đo kernel mà quyết định thay toàn pipeline:** chi phí convert, parse, GC và commit có thể áp đảo.
15. **Cho rằng vòng theo cột chắc chắn dùng SIMD:** cần kiểm tra compiler/hardware hoặc profiling phù hợp.
16. **Gọi mọi cache miss là false sharing:** có thể do truy cập ngẫu nhiên, bandwidth hoặc working set.
17. **So parallel với sequential rồi gọi đó là so cú pháp:** số thread/scheduling đã thay đổi.
18. **Tối ưu bằng cách bỏ copy và vô tình làm hỏng snapshot bất biến:** hai phiên bản không còn cùng hợp đồng.
19. **Chỉ báo mean khi sản phẩm bị chi phối bởi p99 latency hoặc peak memory.**
20. **Quên dữ liệu đến muộn/retry:** batch hoàn thành nhanh nhưng tính thiếu hoặc đếm trùng vẫn là sai.
21. **Đọc ratio ngược chiều:** thời gian nhỏ hơn tốt hơn; throughput lớn hơn tốt hơn, phải nói rõ mẫu số.
22. **Phóng đại chênh lệch nhỏ hơn nhiễu:** chưa đủ bằng chứng khác biệt là một kết quả hợp lệ.
23. **Mặc định kết quả trên một CPU/JDK dùng cho mọi hệ thống.**
24. **Tối ưu đoạn ít ảnh hưởng thay vì đường nóng:** quên đo tỉ trọng thời gian end-to-end.

## 24. Bài tập vận dụng

Một nền tảng học trực tuyến phải xử lý **20 triệu sự kiện/ngày**. Mỗi sự kiện có `eventId`, `courseId`, `durationMs`, `occurredAt` và metadata. Đường xử lý gồm: nhận JSON → validate → chuyển sang cấu trúc trung gian → tính tổng theo batch → ghi summary. Nhóm đang cân nhắc:

- **A:** `for` và `IntStream` trên cùng `int[]`.
- **B:** AoS `Event[]` và SoA `durationMs[]`/các cột khác.
- **C:** xử lý từng bản ghi và xử lý theo batch 1.000 bản ghi.
- **D:** scalar loop và vector/SIMD.
- **E:** một worker và bốn worker.

Hãy thực hiện:

1. **Viết hợp đồng logic** cho một sự kiện: đơn vị thời lượng, miền số, trạng thái thiếu, quy tắc `null`, tổng đúng, quyền sửa input và xử lý event trùng.
2. Với A, thiết kế benchmark Java 17/JMH: same `int[]`, cùng `value >= 0`, tổng `long`, nhiều `N` và tỷ lệ không âm. Chỉ ra bước nào nằm ngoài thời gian đo.
3. Viết ba bộ input cho A: toàn âm, xen kẽ âm/dương, có `Integer.MAX_VALUE`. Dùng oracle độc lập và kiểm tra input không đổi.
4. Với B, nêu cách tạo **hai biểu diễn từ một tập record logic** và đối soát theo `eventId`. Chia phép đo thành preparation, kernel và end-to-end.
5. Tính điều kiện hòa vốn của chuyển layout khi tốn một lần chuẩn bị nhưng tiết kiệm thời gian mỗi lượt tính. Dùng biến ký hiệu trước, rồi tự chọn một bộ số minh họa.
6. Với C, định nghĩa `op`, `item`, `batch`, `commit` và đơn vị throughput. Tránh trường hợp dừng đồng hồ trước khi output thực sự hoàn tất.
7. Với D, kiểm tra `N=0,1,W-1,W,W+1` và mask/tail. Nếu dùng float, đặt chính sách sai số hoặc bitwise equivalence.
8. Với E, giữ tổng số bản ghi, phân vùng và thời điểm công bố giống nhau; đo scaling, false sharing, bandwidth và memory pressure. Không quy chênh lệch cho “cú pháp”.
9. Chọn ít nhất ba biến thể phân bố dữ liệu (hot-cache, working set lớn, random access) rồi giải thích đó là **ba kịch bản độc lập**, không trộn lẫn trong một ratio duy nhất.
10. Viết mẫu báo cáo gồm CPU/JDK/GC, N, seed, fork, warm-up, measurement, correctness PASS, time/op, throughput, allocation/op, peak memory và phạm vi kết luận.
11. Nếu A thắng 10% về kernel nhưng end-to-end chỉ cải thiện 1%, dùng quy tắc Amdahl hoặc đo theo pha để giải thích, không suy diễn toàn hệ thống đã nhanh hơn 10%.
12. Giả sử chênh lệch giữa A và B đảo chiều trong các fork. Hãy giải thích cách kiểm tra nhiễu, khi nào tăng mẫu và khi nào chấp nhận kết luận **chưa đủ bằng chứng**.
13. Thiết kế test regression: dữ liệu logic và output giống nhau qua các phiên bản layout, phép đo không mutate snapshot, tổng theo batch sau retry vẫn đúng và không có memory retention không giới hạn.

**Tự kiểm tra:** nếu muốn biết `IntStream` chậm hơn vòng `for` hay không, **đừng** đồng thời đổi nguồn thành `ArrayList<Integer>`, tăng số thread, chuyển tổng `long` thành `int` và bỏ qua chi phí chuyển đổi. Nếu muốn biết SoA có lợi không, hãy giữ nguyên các bản ghi logic rồi chỉ thay layout; đo cả lúc **dữ liệu đã sẵn sàng** và lúc phải **tạo layout mới**.

**Ghi nhớ:** một phép đo đáng tin cậy phải bắt đầu bằng **cùng thuật toán, cùng dữ liệu, cùng hợp đồng tính đúng và cùng phạm vi chi phí**. Chỉ thay yếu tố đang nghiên cứu, dùng oracle để chứng minh kết quả, warm-up và đo lặp trong môi trường được mô tả, báo độ biến thiên và giới hạn kết luận. Khi ứng dụng theo hướng dữ liệu muốn tối ưu locality, ECS, batch hay SIMD, đừng để microbenchmark nhanh che khuất chi phí chuyển đổi, GC, quyền sở hữu hoặc thời gian end-to-end. **Đo đúng câu hỏi trước khi quyết định tối ưu.**
