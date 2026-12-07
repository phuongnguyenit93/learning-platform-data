# So sánh Stream tuần tự, song song và vòng lặp bằng phép đo

Khi cần xử lý một tập dữ liệu trong Java, ba cách viết thường được đưa ra so sánh là **vòng lặp `for`**, **Stream tuần tự** và **Stream song song**. Vòng lặp cho phép kiểm soát trực tiếp từng bước, Stream tuần tự mô tả luồng biến đổi dữ liệu qua các phép toán bậc cao, còn `parallel()`/`parallelStream()` cho phép runtime phân chia công việc giữa các worker.

Điều gì nhanh hơn? Không có một thứ tự đúng cho mọi chương trình. Kết quả phụ thuộc **kích thước đầu vào, lượng tính toán cho mỗi phần tử, loại nguồn, boxing, số lõi CPU, cấu trúc bộ nhớ, chi phí chia/gộp, trạng thái JVM, mức tranh chấp tài nguyên và đặc điểm triển khai**. Chỉ nhìn cách viết có vẻ “functional” hay “imperative” không đủ để quyết định.

Trong bài thực hành này, ta không tìm một người thắng tuyệt đối. Ta thiết kế **một thí nghiệm có kiểm soát**, kiểm tra ba cách viết thực hiện **cùng hợp đồng dữ liệu**, dùng **JMH** để đo và phân tích kết quả mà không bịa số liệu. Sau đó ta thử các biến thể về tải tính toán, kích thước và môi trường đa luồng để hiểu **khi nào việc song song hóa có ích, khi nào gây lãng phí và khi nào nguy hiểm cho tính đúng**.

Bài thuộc chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**. Các nguyên tắc xuyên suốt là **pure function**, dữ liệu không bị sửa trong lúc xử lý, các phép biến đổi có thể hợp thành, reducer có luật thích hợp, và ranh giới rõ giữa tính toán với đo đạc/logging/I/O. Code dùng **Java 17**, JMH là **thư viện benchmark cần được thêm vào dự án**, không có sẵn trong JDK.

## Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Viết ba phiên bản xử lý **cùng một bài toán** bằng `for`, `stream()` và `parallelStream()`.
2. Xác định hợp đồng dữ liệu: **giá trị, thứ tự, overflow, mutability, lỗi và tác dụng phụ**.
3. Tạo dữ liệu kiểm thử xác định, kiểm tra các implementation có **kết quả tương đương** trước khi đo tốc độ.
4. Hiểu chi phí khởi tạo pipeline, phân chia task, scheduling, kết hợp partial results, CPU cache, GC và boxing.
5. Thiết lập một benchmark JMH với `@State`, `@Param`, `@Setup`, `@Benchmark`, warm-up, measurement và fork.
6. Phân biệt **average time**, **throughput**, **allocation B/op**, **p95/p99 latency** và khả năng diễn giải từng loại chỉ số.
7. Tránh các phép đo sai do JVM warm-up, dead-code elimination, constant folding, dữ liệu thử quá nhỏ, println, setup lẫn vào phần đo và contention ngoài ý muốn.
8. Phân tích sự khác biệt giữa **parallel Stream của một request** và **nhiều request chạy cùng lúc**.
9. Nhận diện các reducer/callback không phù hợp để chạy song song và tránh shared mutable accumulator.
10. Tạo một bảng báo cáo benchmark trung thực, chỉ kết luận từ kết quả đã được đo và kiểm tra.
11. Đưa ra lựa chọn theo **workload, SLO và độ rõ ràng**, không theo định kiến “functional nhanh/chậm”.
12. Tự mở rộng thí nghiệm và đánh giá các phương án trên dữ liệu gần thực tế.

## 1. Câu hỏi thí nghiệm và giả thuyết cần kiểm chứng

Bài toán cơ sở: có một `long[]` gồm các số nguyên không âm. Với mỗi phần tử \(x\), thực hiện một phép biến đổi số nguyên thuần khiết \(f(x)\), rồi tính:

\[
S=\sum_{i=0}^{n-1}f(x_i).
\]

Ba implementation sẽ sử dụng **chính xác cùng phép biến đổi `f`**, cùng dữ liệu nguồn và cùng quy tắc cộng. Chúng **không sửa đầu vào**, không đọc đồng hồ/network, không ghi log ở giữa pipeline và không phụ thuộc trạng thái mutable bên ngoài.

Ta thay đổi hai tham số:

- `size`: số phần tử trong mảng, mô phỏng tập nhỏ/vừa/lớn.
- `rounds`: số vòng tính toán `f` cho mỗi phần tử, mô phỏng phép biến đổi nhẹ và nặng CPU.

Ba giả thuyết **để kiểm chứng bằng dữ liệu đo, không phải kết luận trước**:

1. **Workload nhỏ/nhẹ:** overhead thiết lập Stream và phân chia task có thể lớn so với phần tính toán; vòng lặp có thể cạnh tranh tốt.
2. **Workload lớn/nặng CPU:** song song có thể tận dụng nhiều lõi khi tài nguyên CPU rảnh và phép toán độc lập.
3. **Tải cạnh tranh:** parallel Stream của nhiều request cùng dùng nguồn CPU/worker có thể làm throughput hoặc p99 xấu đi dù nó nhanh hơn trong một benchmark chỉ có một request.

Đừng viết trước rằng “parallel chắc chắn nhanh gấp số lõi” hay “vòng lặp luôn nhanh hơn Stream”. Đó là những câu hỏi của thí nghiệm.

### 1.1. Đầu ra mong muốn sau bài thực hành

Tối thiểu phải có:

- Code kiểm chứng ba implementation trả cùng giá trị.
- Benchmark JMH chạy được trong một project đã cấu hình JMH.
- Kết quả cho **nhiều cỡ dữ liệu và hai mức chi phí mỗi phần tử**.
- Ghi chú môi trường (JDK, CPU, memory, JVM/JMH options).
- Bảng chỉ số có nguồn đo, không tự điền số giả.
- Kết luận có điều kiện: “Với cấu hình và workload này, cách A tốt hơn theo chỉ số B”, không nâng kết quả thành chân lý chung.

## 2. Xác định hợp đồng trước khi tối ưu

Ta quy định:

| Thành phần | Hợp đồng |
| --- | --- |
| Nguồn | `long[]` có \(n\ge 0\) phần tử, không bị thay đổi trong lúc tính |
| Giá trị nguồn | Mỗi giá trị nằm từ 0 đến 9.999 trong bộ dữ liệu thí nghiệm |
| Phép biến đổi | `transform(long,int)` là hàm thuần: cùng input, cùng result |
| Số vòng | `rounds` là số nguyên dương, trong benchmark dùng 1 và 32 |
| Giới hạn kết quả | `transform` trả giá trị từ 0 đến \(2^{31}-1\) |
| Gộp | Cộng các giá trị bằng `long`, với cỡ thí nghiệm đủ nhỏ để không overflow |
| Output | Một số `long`, không phụ thuộc thứ tự hoàn tất từng worker |
| Tác dụng phụ | Không I/O, không log trong quá trình đo, không sửa array |
| Lỗi | Đầu vào setup hợp lệ; kiểm chứng trước khi benchmark |

Với tối đa 1.000.000 phần tử:

\[
0\le S\le 1{,}000{,}000(2^{31}-1)
< 2^{63}-1.
\]

Nhờ đó, trong **miền đo đã chọn**, phép cộng số nguyên không tràn; việc nhóm partial sums theo thứ tự khác nhau vẫn cho **đúng cùng giá trị toán học**. Nếu mở rộng `size` vượt giới hạn hoặc thay đổi hàm thành số âm/giá trị lớn, phải kiểm tra lại giả định này.

### 2.1. Vì sao không dùng `double` cho benchmark đầu tiên?

Số thực có **lỗi làm tròn** và phép cộng có thể không kết hợp chính xác:

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Đổi cách nhóm phần tử khi song song có thể làm kết quả khác vài bit. Ta chọn `long` và bảo đảm không overflow để có **một oracle equality đơn giản**. Điều đó không có nghĩa song song không bao giờ dùng được với số thực; chỉ có nghĩa cần **chính sách sai số** và test thích hợp cho bài toán ấy.

### 2.2. Vì sao dùng `long[]` thay `List<Long>`?

Vì mục tiêu ban đầu là đo **overhead của cách điều phối** trên một workload CPU-bound tương đối rõ, `long[]` tránh thêm yếu tố boxing/unboxing của `Long` và khác biệt representation của List. Một thí nghiệm riêng sẽ so sánh `List<Long>` để thấy **khác biệt do nguồn dữ liệu**, không trộn tất cả biến số trong cùng phép đo.

## 3. Ba cách viết phải cùng tính một hàm

Hàm biến đổi được thiết kế đơn giản nhưng có khả năng tăng lượng tính toán theo `rounds`:

```java
static long transform(long value, int rounds) {
    long x = value;
    for (int r = 0; r < rounds; r++) {
        x = (x * 1_664_525L + 1_013_904_223L)
            & 0x7fff_ffffL;
    }
    return x;
}
```

Đây là một phép biến đổi **toán học giả lập** dùng làm tải CPU có kiểm soát, **không phải hàm mật mã, bộ sinh ngẫu nhiên an toàn hoặc thuật toán nghiệp vụ**. Với `rounds > 0`, mọi kết quả nằm trong phạm vi 31 bit không dấu; `long` đủ chứa các phép nhân/cộng trung gian với những giới hạn đang dùng. Hàm không đọc global state hoặc thay đổi input.

### 3.1. Vòng lặp `for`

```java
static long loop(long[] values, int rounds) {
    long total = 0L;
    for (long value : values) {
        total += transform(value, rounds);
    }
    return total;
}
```

Một lần duyệt tuyến tính. Không tạo Stream object ở mức code, nhưng JVM/JIT có thể có tối ưu hoặc chi phí thực tế khác nhau tùy cách biên dịch và workload.

### 3.2. Stream tuần tự

```java
import java.util.Arrays;

static long sequentialStream(long[] values, int rounds) {
    return Arrays.stream(values)
        .map(value -> transform(value, rounds))
        .sum();
}
```

`Arrays.stream(long[])` trả `LongStream`, nên `map` làm việc với primitive `long`. Các callback mô tả phép biến đổi dữ liệu, `sum` là terminal để tổng hợp.

### 3.3. Stream song song

```java
import java.util.Arrays;

static long parallelStream(long[] values, int rounds) {
    return Arrays.stream(values)
        .parallel()
        .map(value -> transform(value, rounds))
        .sum();
}
```

`parallel()` đánh dấu mode cho phép runtime phân chia dữ liệu thành các task; nó **không bảo đảm luôn tạo một thread riêng cho mỗi phần tử**. `sum` cần kết hợp các kết quả; input array và phép biến đổi đều phù hợp để chia việc theo đoạn, nhưng hiệu quả còn phụ thuộc kích thước, độ nặng công việc và tài nguyên.

### 3.4. Bảng phân tích ban đầu

| Tiêu chí | `for` | Stream tuần tự | Stream song song |
| --- | --- | --- | --- |
| Thứ tự xử lý | Tuần tự theo mảng | Tuần tự theo encounter order | Có thể xử lý nhiều phần cùng lúc |
| Số worker dùng để xử lý các phần tử | Thread gọi hàm | Thông thường thread gọi terminal | Nhiều worker khi có lợi/khả dụng |
| Tổng hợp `long` | Cộng vào biến cục bộ | `LongStream.sum()` | Partial sums + kết hợp |
| Tính đúng với hợp đồng trên | Có | Có | Có |
| Chi phí điều phối | Không cần pipeline Stream | Có cơ chế Stream | Có chia/gộp và scheduling |
| Khả năng mở rộng CPU | Không song song trong một lời gọi | Không song song trong một lời gọi | Có thể tận dụng nhiều lõi |
| Mức dễ đọc | Tường minh | Dòng biến đổi ngắn | Dòng biến đổi ngắn nhưng runtime phức tạp hơn |

**Chưa có cột “nhanh nhất”.** Chỉ có benchmark mới hỗ trợ nhận định về thời gian cho cấu hình cụ thể.

## 4. Chương trình Java 17 để kiểm tra tính đúng trước khi đo

Tạo file `StreamLoopCorrectnessDemo.java` dưới đây. Đây là **chương trình Java độc lập**, không cần JMH. Mục đích là kiểm tra ba implementation trả cùng giá trị trên nhiều `size`/`rounds`, không dùng thời gian chạy làm benchmark.

```java
import java.util.Arrays;

public final class StreamLoopCorrectnessDemo {
    private StreamLoopCorrectnessDemo() {}

    static long[] makeData(int size) {
        if (size < 0) {
            throw new IllegalArgumentException("Negative size");
        }
        long[] data = new long[size];
        for (int i = 0; i < size; i++) {
            data[i] = i % 10_000L;
        }
        return data;
    }

    static long transform(long value, int rounds) {
        if (rounds <= 0) {
            throw new IllegalArgumentException("Invalid rounds");
        }
        long x = value;
        for (int r = 0; r < rounds; r++) {
            x = (x * 1_664_525L + 1_013_904_223L)
                & 0x7fff_ffffL;
        }
        return x;
    }

    static long loop(long[] data, int rounds) {
        long total = 0L;
        for (long value : data) {
            total += transform(value, rounds);
        }
        return total;
    }

    static long sequential(long[] data, int rounds) {
        return Arrays.stream(data)
            .map(value -> transform(value, rounds))
            .sum();
    }

    static long parallel(long[] data, int rounds) {
        return Arrays.stream(data)
            .parallel()
            .map(value -> transform(value, rounds))
            .sum();
    }

    static void check(int size, int rounds) {
        long[] data = makeData(size);
        long[] before = data.clone();

        long expected = loop(data, rounds);
        long sequentialValue = sequential(data, rounds);
        long parallelValue = parallel(data, rounds);

        if (expected != sequentialValue ||
            expected != parallelValue) {
            throw new AssertionError(
                "Mismatch: size=" + size
                    + ", rounds=" + rounds
                    + ", loop=" + expected
                    + ", sequential=" + sequentialValue
                    + ", parallel=" + parallelValue
            );
        }
        if (!Arrays.equals(before, data)) {
            throw new AssertionError("Input was mutated");
        }

        System.out.println(
            "PASS size=" + size
                + ", rounds=" + rounds
                + ", total=" + expected
        );
    }

    public static void main(String[] args) {
        int[] sizes = {0, 1, 10, 1_000, 100_000, 1_000_000};
        int[] roundCounts = {1, 32};

        for (int size : sizes) {
            for (int rounds : roundCounts) {
                check(size, rounds);
            }
        }
        System.out.println("ALL CHECKS PASSED");
    }
}
```

### 4.1. Cách chạy chương trình kiểm chứng

Nếu có **JDK 17** trên PATH, ở thư mục chứa file, dùng các lệnh minh họa:

```bash
javac StreamLoopCorrectnessDemo.java
java StreamLoopCorrectnessDemo
```

Kết quả mong đợi là các dòng `PASS` và cuối cùng `ALL CHECKS PASSED`. **Không dùng số mili-giây từ một lần chạy `main` để kết luận cách nào nhanh hơn**; chương trình này không phải một benchmark hiệu năng có kiểm soát.

### 4.2. Vì sao test tính đúng cần chạy trước?

Nếu `parallel` trả kết quả khác `loop`, việc so sánh thời gian không có ý nghĩa vì hai cách **không làm cùng một việc**. Những lỗi phổ biến cần phát hiện trước:

- Dùng một accumulator mutable dùng chung cho nhiều worker.
- Dùng phép gộp không có tính kết hợp.
- Đổi số học exact sang số học cho phép overflow.
- Làm mất phần tử khi filter/limit.
- Thay đổi thứ tự nếu output là `List` có hợp đồng order.
- Biến lỗi nguồn thành `0` hoặc danh sách rỗng.

Với thí nghiệm này, ba cách trả một `long` và kết quả `transform` luôn không âm; chứng minh giới hạn tổng theo `size` giúp phép cộng không tràn trong miền đo.

## 5. Công bằng trong một phép đo là công bằng về hợp đồng

Hai đoạn code trông tương tự nhưng chưa chắc làm cùng công việc:

```java
// A: tính bình phương rồi cộng.
long a = Arrays.stream(data).map(x -> x * x).sum();

// B: chỉ đếm các phần tử.
long b = Arrays.stream(data).count();
```

`count()` trên một nguồn có size có thể tính kết quả mà **không chạy mapper**, nên B không phải một phép tối ưu tương đương của A. Tương tự:

- `for` duyệt `long[]` so với Stream từ `List<Long>` đã thêm yếu tố boxing.
- Bản tuần tự xử lý dữ liệu trong bộ nhớ còn bản song song gọi I/O từ nhiều thread đã đổi workload và cách gây tải.
- `parallelStream().forEach(System.out::println)` đo thêm chi phí console và tranh chấp output.
- Một bản bỏ validation/overflow, bản khác giữ chúng: **hai hợp đồng khác nhau**.
- Bản A tính kết quả nhưng không dùng, bản B lưu/hiển thị kết quả: compiler có cơ hội tối ưu khác.

### 5.1. Quy tắc “chỉ đổi một yếu tố”

Trong benchmark chính, giữ **cùng array, cùng `transform`, cùng phép tổng và cùng kết quả**. Chỉ thay cách thực thi:

```text
          long[] dữ liệu xác định
                     |
       +-------------+-------------+
       |             |             |
       v             v             v
      for()      stream().map    parallel().map
       |             |             |
       v             v             v
     long sum      long sum      long sum
       |             |             |
       +-------------+-------------+
                     |
              assert equality
                     |
              JMH measurement
```

Sau khi có baseline, thí nghiệm mở rộng mới lần lượt thay **primitive vs boxed**, **ordered vs unordered**, **memory locality**, **workload CPU nhẹ/nặng** hoặc **độ cạnh tranh giữa nhiều request**.

### 5.2. Phân biệt công việc trong setup và trong benchmark

Tạo array 1 triệu phần tử có chi phí. Nếu muốn đo **toàn bộ quy trình tạo dữ liệu + xử lý**, hãy đo cả setup. Nhưng ở đây mục tiêu là so sánh **cách duyệt và tổng hợp trên dữ liệu đã có**; vì vậy tạo dữ liệu trong `@Setup` ngoài phần đo. Nếu bản A tạo dữ liệu trong benchmark còn bản B không, phép đo sẽ mất tính công bằng.

### 5.3. Kết quả phải được tiêu thụ

Nếu viết:

```java
// Phản mẫu benchmark kiểu thủ công:
for (int i = 0; i < 100_000; i++) {
    expensivePureFunction(data);
}
```

và không sử dụng kết quả, JIT có thể loại bỏ hoặc di chuyển công việc nếu chứng minh nó không tạo khác biệt quan sát được. JMH hỗ trợ việc **tiêu thụ giá trị benchmark trả về** hoặc `Blackhole`. Trong benchmark chính, mỗi phương thức **trả về `long`** để harness sử dụng.

## 6. Vì sao không dùng `System.nanoTime()` làm phép đo chính?

Một cách đo dễ nghĩ tới:

```java
long begin = System.nanoTime();
long total = sequentialStream(data, rounds);
long elapsed = System.nanoTime() - begin;
System.out.println("elapsed=" + elapsed);
```

Đoạn này **có thể dùng để quan sát thô hoặc chẩn đoán** nhưng không đủ làm một microbenchmark đáng tin cho quyết định tối ưu:

- **JIT warm-up:** JVM có thể chưa biên dịch tối ưu các phương thức ở lần chạy đầu; những lần sau có profile khác.
- **Class loading và initialization:** chi phí nạp class có thể xen vào kết quả.
- **Dead-code elimination:** nếu kết quả không được tiêu thụ, compiler có thể bỏ phần tính toán.
- **Constant folding và hoisting:** dữ liệu/giá trị cố định, cách đặt vòng lặp đo hoặc thiết lập sai có thể khiến compiler tối ưu khác dự kiến.
- **GC và allocation:** một lần đo có thể trùng một đợt GC hoặc không.
- **CPU scheduling:** tác vụ khác trên máy, power management, nhiệt độ và frequency scaling gây nhiễu.
- **Độ phân giải/overhead của phép đo:** khi operation rất ngắn, overhead của dụng cụ đo có thể đáng kể.
- **Tính công bằng:** một phép đo có thể vô tình bao gồm tạo input, trong khi phép kia chỉ xử lý input đã có.

`System.nanoTime()` chỉ trả một mốc thời gian đơn điệu tương đối phù hợp cho đo khoảng thời gian; **nó không tự giải quyết những bẫy benchmark JVM**. Một vòng lặp tự đo có warm-up và lặp lại vẫn khó tái tạo đủ cơ chế sampling, fork, thống kê và guard của framework chuyên dụng.

### 6.1. JMH đóng vai trò gì?

**Java Microbenchmark Harness (JMH)** là framework hỗ trợ thiết kế và chạy microbenchmark trên JVM. Trong thực hành này, JMH giúp:

1. Chạy **warm-up iterations** trước khi đo.
2. Chạy **measurement iterations** lặp lại.
3. Có thể khởi động **fork JVM riêng** để giảm ảnh hưởng của trạng thái JVM trong cùng process.
4. Chạy nhiều phép benchmark cùng một cấu hình đo.
5. Tiêu thụ kết quả để hạn chế việc compiler loại bỏ toàn bộ phép tính.
6. Ghi thời gian, throughput hoặc các chỉ số khác theo chế độ đo đã chọn.
7. Có profiler bổ sung để quan sát **allocation/GC**.

JMH không loại bỏ mọi nhiễu. Vẫn cần CPU/heap/GC được mô tả, dữ liệu đại diện, nhiều lần chạy khi cần, và cẩn trọng khi suy kết quả local thành kết quả production.

## 7. Thiết lập môi trường JMH riêng cho thí nghiệm

Các bước dưới đây là **hướng dẫn thực hành để người học tự chạy**, không phải kết quả đo đã được thực hiện trong lúc biên soạn bài.

### 7.1. Điều kiện môi trường

- Có **JDK 17** và kiểm tra `java -version`, `javac -version`.
- Có **Apache Maven** nếu dùng mẫu project Maven.
- Có JMH `jmh-core` và annotation processor `jmh-generator-annprocess`, được cấu hình thông qua một project benchmark thích hợp.
- Có quyền ghi thư mục project và khả năng chạy JVM trên máy dùng để đo.
- Không chạy các build/task nặng khác khi đang lấy số liệu để so sánh.

Tách benchmark khỏi ứng dụng production để tránh việc logger, database pool, web framework hoặc cấu hình riêng của service làm sai câu hỏi ban đầu.

### 7.2. Một cách khởi tạo project từ JMH archetype

Ví dụ lệnh Maven theo cấu trúc archetype JMH. `1.37` là **một phiên bản minh họa đã được phát hành**, không phải tuyên bố “phiên bản mới nhất”; trong dự án thật dùng phiên bản được nhóm xác thực và hỗ trợ:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example \
  -DartifactId=stream-loop-jmh \
  -Dversion=1.0-SNAPSHOT \
  -Dpackage=example
```

Các dấu `\` ở cuối dòng là cách xuống dòng trong **Bash**. Trên PowerShell/CMD, hãy dùng **một dòng lệnh** hoặc cú pháp xuống dòng hợp lệ của shell; không copy dấu `\` như một lệnh PowerShell.

Project mẫu JMH sẽ có mã ví dụ và cấu hình build. Hãy kiểm tra Java toolchain, phiên bản plugin, package của benchmark và cách build trong dự án cụ thể trước khi chạy. Trong môi trường không thể tải dependency, cần dùng JMH artifact đã được quản lý nội bộ theo chính sách dự án.

### 7.3. Tổ chức thư mục

```text
stream-loop-jmh/
  pom.xml
  src/
    main/
      java/
        example/
          StreamComparisonBenchmark.java
```

`StreamLoopCorrectnessDemo.java` ở mục 4 có thể chạy độc lập bằng JDK để kiểm tra tính đúng. `StreamComparisonBenchmark.java` ở mục 8 cần đặt trong **project có JMH dependencies và annotation processing**, không thể chỉ `javac` với classpath JDK.

### 7.4. Tại sao không tích hợp benchmark vào JUnit test thông thường?

JUnit rất phù hợp để **assert hành vi đúng**. Nhưng một unit test chạy nhanh không tự có warm-up/fork/sample đủ cho kết luận microsecond/op. Nên giữ **hai tầng kiểm chứng riêng**:

```text
Correctness tests:
  input -> loop/stream/parallel -> assert same result

Performance benchmarks:
  correct implementations -> JMH -> measures with context
```

Nếu kết quả benchmark ngược với kỳ vọng, không vội sửa code; trước tiên kiểm tra **cùng workload**, JMH setup, tiêu thụ kết quả, số lượng phần tử và nguồn nhiễu.

## 8. Benchmark JMH đầy đủ cho cả ba cách

Tạo `src/main/java/example/StreamComparisonBenchmark.java`. Class này tự chứa hàm khởi tạo dữ liệu, transform và ba implementation nên có thể được chép trực tiếp vào project JMH ở trên:

```java
package example;

import java.util.Arrays;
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
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class StreamComparisonBenchmark {

    @Param({"1000", "100000", "1000000"})
    public int size;

    @Param({"1", "32"})
    public int rounds;

    private long[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = new long[size];
        for (int i = 0; i < size; i++) {
            data[i] = i % 10_000L;
        }

        // Hợp đồng: ba implementation phải cùng kết quả.
        long expected = loop(data, rounds);
        long sequential = sequential(data, rounds);
        long parallel = parallel(data, rounds);
        if (expected != sequential || expected != parallel) {
            throw new IllegalStateException(
                "Mismatched results during JMH setup"
            );
        }
    }

    private static long transform(long value, int rounds) {
        if (rounds <= 0) {
            throw new IllegalArgumentException("Invalid rounds");
        }
        long x = value;
        for (int r = 0; r < rounds; r++) {
            x = (x * 1_664_525L + 1_013_904_223L)
                & 0x7fff_ffffL;
        }
        return x;
    }

    private static long loop(long[] values, int rounds) {
        long total = 0L;
        for (long value : values) {
            total += transform(value, rounds);
        }
        return total;
    }

    private static long sequential(long[] values, int rounds) {
        return Arrays.stream(values)
            .map(value -> transform(value, rounds))
            .sum();
    }

    private static long parallel(long[] values, int rounds) {
        return Arrays.stream(values)
            .parallel()
            .map(value -> transform(value, rounds))
            .sum();
    }

    @Benchmark
    public long forLoop() {
        return loop(data, rounds);
    }

    @Benchmark
    public long streamSequential() {
        return sequential(data, rounds);
    }

    @Benchmark
    public long streamParallel() {
        return parallel(data, rounds);
    }
}
```

### 8.1. Giải thích từng annotation

| Annotation | Vai trò ở bài này | Điều cần nhớ |
| --- | --- | --- |
| `@State(Scope.Thread)` | Mỗi JMH worker nhận state riêng cho benchmark | Dữ liệu không bị chia sẻ **giữa các JMH invocation threads** qua field `data` của state |
| `@Param` | Tạo các trường hợp `size × rounds` | Phép đo riêng cho từng tổ hợp |
| `@Setup(Level.Trial)` | Tạo data và kiểm tra equality trước các iteration đo | Chi phí setup **không tính trong invocation của @Benchmark** |
| `@Benchmark` | Xác định phương thức benchmark | Trả `long` để JMH tiêu thụ |
| `@Warmup` | Số iteration làm nóng JVM | Không dùng số đo warm-up làm score cuối |
| `@Measurement` | Số iteration đo chính | JMH thống kê các measurement |
| `@Fork(2)` | Chạy JVM benchmark trong các fork riêng | Giúp giảm lệ thuộc một process/JIT state |
| `@BenchmarkMode(Mode.AverageTime)` | Đo thời gian trung bình/op | Không phải phép đo trực tiếp p99 endpoint |
| `@OutputTimeUnit(MICROSECONDS)` | Hiển thị `us/op` | Không suy nếu không kiểm tra unit |

`Scope.Thread` giúp mỗi JMH worker có **một array riêng**. Tuy nhiên, nó **không** làm cho `parallelStream()` chỉ chạy trong phạm vi thread ấy: các task song song có thể được thực thi bởi worker pool dùng chung của JVM. Đây là điểm phải nhớ khi thí nghiệm với nhiều JMH threads.

### 8.2. Vì sao xác minh equality ngay trong setup?

Benchmark chỉ có ý nghĩa khi ba phương thức làm **cùng nhiệm vụ**. `setup()` kiểm tra một lần cho mỗi cấu hình `size/rounds` của trial. Nó không thay thế chương trình correctness hoặc property tests, nhưng giảm nguy cơ vô tình benchmark một implementation đã sửa sai mà không để ý.

### 8.3. Vì sao dùng `long[]` bất biến trong lúc đo?

Mặc dù `long[]` **là mutable type**, trong thí nghiệm này, `data` được tạo ở `@Setup` rồi chỉ đọc, không lộ cho code bên ngoài được phép sửa. Không có đồng bộ bổ sung trên từng phần tử, vì **không có writer trong giai đoạn đo**. Điều này tránh việc concurrency benchmark bị lẫn thêm một race condition không liên quan.

### 8.4. `transform` có thật sự tính giống nhau?

Cả ba cách đều gọi đúng helper `transform(value, rounds)` và cộng từng kết quả. Compiler có thể inline/optimize khác nhau giữa loop và Stream, nhưng đó chính là một phần khác biệt thực thi mà ta muốn đo. Tránh chỉnh riêng helper cho một phiên bản (ví dụ bỏ kiểm tra `rounds` ở parallel) vì như vậy sẽ mất công bằng.

### 8.5. Giới hạn thí nghiệm

Đây là **CPU benchmark trên array trong bộ nhớ**, không đại diện cho mọi dịch vụ web, SQL, HTTP hay tác vụ có I/O. Chúng ta chỉ đo tính toán được tạo ra bởi helper đơn giản. Khi dữ liệu vượt cache CPU, ảnh hưởng memory bandwidth có thể lớn; khi giá trị dữ liệu gần nhau/đều đặn, branch prediction và JIT có thể khác production. Hãy **mở rộng phân bố dữ liệu** sau khi nắm được phép đo cơ sở.

## 9. Chạy JMH và thu kết quả có thể so sánh

Trong project Maven JMH đã cấu hình đúng, build và chạy benchmark:

```bash
mvn clean verify

java -jar target/benchmarks.jar StreamComparisonBenchmark \
  -bm avgt \
  -tu us \
  -t 1 \
  -prof gc \
  -rf json \
  -rff results-one-thread.json
```

Các tùy chọn có ý nghĩa:

- `StreamComparisonBenchmark`: chọn các phép benchmark trong class.
- `-bm avgt`: chế độ **average time**.
- `-tu us`: hiển thị đơn vị **microseconds**.
- `-t 1`: một **JMH invocation thread** (không cấm parallel Stream dùng worker khác).
- `-prof gc`: thu một số thống kê GC/allocation khi profiler khả dụng trên JVM.
- `-rf json` và `-rff ...`: xuất báo cáo JSON phục vụ lưu, phân tích và so sánh.

Các giá trị warm-up/measurement/fork đã được đặt bằng annotation; có thể override khi thiết kế phép đo khác. **Không chạy trong IDE debug mode hoặc cùng lúc build nặng** rồi khẳng định kết quả phản ánh production.

Nếu tạo project bằng archetype khác và artifact JAR không tên `target/benchmarks.jar`, hãy dùng tên executable JMH jar **thực sự được build**, không suy đoán đường dẫn. Tùy shell, cần viết command trên một dòng hoặc dùng ký tự xuống dòng tương ứng; dấu `\` ở đây là ví dụ Bash.

### 9.1. Bảng cấu hình benchmark

| Biến | Giá trị minh họa | Lý do |
| --- | --- | --- |
| `size` | 1.000, 100.000, 1.000.000 | Thấy vùng overhead và vùng có thể đủ công việc |
| `rounds` | 1, 32 | Hai mức chi phí CPU trên mỗi phần tử |
| Invocation threads | 1 | Xét một lời gọi ở thời điểm đo trước |
| Warm-up | 3 iteration × 1s | Cho JIT có cơ hội tối ưu |
| Measurement | 5 iteration × 1s | Có nhiều sample thay vì một điểm |
| Fork | 2 | Có JVM trial độc lập |
| Mode | `avgt` | So thời gian trung bình mỗi operation |
| Profiler | `gc` | Quan sát allocation/GC |

Đây là **cấu hình khởi đầu thực hành**, không phải bộ tham số benchmark tối ưu cho mọi máy. Những con số chỉ mô tả **cách đo**, không phải thời gian chạy hay kết quả đo.

### 9.2. Xem xét benchmark nhỏ rất dễ nhiễu

Với `size=1000` và `rounds=1`, số phép toán có thể rất ít. Kết quả có thể chịu ảnh hưởng lớn từ overhead thiết lập pipeline/scheduling; khi chênh lệch thời gian nhỏ, hệ thống đo càng cần nhiều sample và sự ổn định. Không làm tròn quá sớm hoặc tuyên bố cách này “nhanh hơn” chỉ dựa trên một vài `us/op` biến động.

### 9.3. Tách benchmark một thread và nhiều request

Để thử tình huống nhiều JMH invocation threads:

```bash
java -jar target/benchmarks.jar StreamComparisonBenchmark \
  -bm thrpt \
  -t 4 \
  -prof gc \
  -rf json \
  -rff results-four-threads.json
```

Lúc này câu hỏi đã đổi: **bao nhiêu invocation được hoàn tất mỗi đơn vị thời gian dưới mức cạnh tranh nhất định?** Với `streamParallel`, bản thân mỗi invocation còn có thể chia task vào worker pool dùng chung, gây **oversubscription hoặc contention**. Không thể lấy kết quả `-t 4` chia cho `-t 1` rồi kết luận scalability tuyến tính mà không xét tổng số worker, số lõi và mức tải.

### 9.4. Chạy lại một chế độ đo không phải tự thay hợp đồng

`-bm thrpt` và `-bm avgt` báo các **đại lượng khác nhau**. Không trộn đơn vị khi xếp hạng. Một phép toán có throughput cao trên benchmark batch có thể vẫn gây p99 xấu dưới contention trong service thật. Các kết luận phải gắn với **đại lượng đo và môi trường**.

## 10. Đọc output JMH mà không “chọn người thắng” vội

Một báo cáo JMH ở chế độ `avgt` thường có các trường tương đương:

```text
Benchmark                         (size) (rounds)  Mode  Cnt  Score  Error  Units
example.StreamComparisonBenchmark.forLoop     ...      ...   avgt   ...    ...    ...   us/op
example.StreamComparisonBenchmark.streamSequential ... ... avgt ... ... ... us/op
example.StreamComparisonBenchmark.streamParallel   ... ... avgt ... ... ... us/op
```

Những dấu `...` là **vị trí của kết quả thực** mà JMH sẽ cung cấp, **không phải các số đo đã có**. Tên cột và định dạng có thể thay đổi theo JMH version, chế độ đo và profiler.

### 10.1. Các cột quan trọng

| Cột | Diễn giải | Lỗi hiểu thường gặp |
| --- | --- | --- |
| `Benchmark` | Phương thức đo | Bỏ qua tên nên so nhầm algorithm |
| `size`/`rounds` | Tổ hợp tham số | So hai phương thức khác workload |
| `Mode` | `avgt` hay `thrpt`, v.v. | So score khác mode trực tiếp |
| `Cnt` | Số điểm measurement được tổng hợp | Nhầm với số phần tử xử lý |
| `Score` | Giá trị ước lượng theo mode | Coi là tốc độ tuyệt đối không có ngữ cảnh |
| `Error` | Độ bất định được báo bởi JMH | Bỏ qua khi chênh lệch rất nhỏ |
| `Units` | `us/op`, `ops/s`, v.v. | Coi số nhỏ lúc nào cũng tốt |

Ở `Mode.AverageTime`, **thấp hơn** thường có nghĩa thời gian trung bình cho một invocation nhỏ hơn. Ở `Mode.Throughput`, **cao hơn** thường có nghĩa nhiều operation hoàn tất hơn trong đơn vị thời gian. Đây là hai cách mô tả kết quả, không phải thước đo duy nhất của một hệ thống.

### 10.2. So sánh các phương thức cùng tham số

Tạo bảng **sau khi có kết quả đo thật**:

| size | rounds | `forLoop` (us/op) | `streamSequential` (us/op) | `streamParallel` (us/op) | Ghi chú |
| ---: | ---: | --- | --- | --- | --- |
| 1.000 | 1 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Overhead có thể chi phối |
| 100.000 | 1 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Dữ liệu vừa |
| 1.000.000 | 1 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Có thể bị bandwidth/cache chi phối |
| 1.000 | 32 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Ít phần tử, tính nặng |
| 100.000 | 32 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Nhiều tính toán |
| 1.000.000 | 32 | *điền từ JMH* | *điền từ JMH* | *điền từ JMH* | Tải CPU lớn |

Không lấy một ô của `size=1.000` so với một ô của `size=1.000.000` để kết luận về Stream: tổng công việc khác nhau.

### 10.3. Tính hệ số tăng tốc đúng chiều

Nếu đo **thời gian**:

\[
\mathrm{Speedup}_{A\to B}
=\frac{\mathrm{time}(A)}{\mathrm{time}(B)}.
\]

Ví dụ công thức để so vòng lặp với parallel:

\[
\mathrm{Speedup}_{\mathrm{loop}\to\mathrm{parallel}}
=\frac{T_{\mathrm{loop}}}{T_{\mathrm{parallel}}}.
\]

Khi tỷ số **lớn hơn 1**, B nhanh hơn A về thời gian trung bình/op **trong phép đo đã chọn**. Nếu tỷ số gần 1 và mức bất định lớn, không nên tuyên bố thắng một cách chắc chắn. Không dùng tỷ số này để tự suy **giảm độ trễ p99** hoặc **giảm điện năng**, vì đó là các đại lượng khác.

Nếu đo **throughput** với cùng đơn vị và cùng cấu hình tải, tỷ số theo chiều tương ứng là:

\[
\mathrm{ThroughputRatio}_{A\to B}
=\frac{\mathrm{throughput}(B)}{\mathrm{throughput}(A)}.
\]

### 10.4. Quan sát phân tán giữa fork/iteration

Nếu hai phương thức có score gần nhau, hoặc một fork nhanh nhưng fork khác chậm, hãy điều tra:

- CPU có bị tác vụ khác chiếm không?
- Tần số CPU thay đổi do nhiệt/power policy không?
- Các tổ hợp tham số chạy có tạo áp lực heap/GC không?
- Cùng JDK, cùng số thread và fork không?
- Benchmark có kết quả bị bỏ hoặc input bị biến đổi giữa các invocation không?
- Với parallel, số lõi và task contention có phù hợp không?

Đừng “chọn iteration nhanh nhất” rồi trình bày đó là tốc độ của phương án. Số liệu cần được **tổng hợp có quy tắc** và gắn với mức biến động.

## 11. Hiểu chi phí của `parallelStream`

Parallel Stream mang thêm công việc điều phối:

```text
                     long[] input
                          |
                    split ranges
                    /     |     \
                   v      v      v
                worker  worker  worker
                 map+sum map+sum map+sum
                   \      |      /
                    combine sums
                          |
                       long result
```

Giả sử chi phí tính một phần tử khoảng \(c\), số phần tử là \(n\), và số tài nguyên xử lý thực tế là \(p\). Mô hình rất thô:

\[
T_{\mathrm{sequential}}\approx n c,
\]

\[
T_{\mathrm{parallel}}\approx
\frac{nc}{p} + T_{\mathrm{split}}
 + T_{\mathrm{schedule}} + T_{\mathrm{combine}}
 + T_{\mathrm{contention}}.
\]

Mô hình này **không phải công thức dự đoán mili-giây chính xác**: thực tế còn memory bandwidth, cache miss, độ đều của task, kích thước chunk, JIT và CPU affinity. Nó cho thấy tại sao khi \(nc\) nhỏ, overhead có thể lớn hơn lợi ích chia việc.

### 11.1. Ngưỡng “đủ lớn để song song” phụ thuộc lượng việc mỗi phần tử

Không có quy tắc “cứ quá 10.000 phần tử thì parallel” áp dụng mọi trường hợp. Nếu mỗi phần tử chỉ cộng một số, \(n\) phải đủ lớn mới bù được chi phí chia/gộp. Nếu mỗi phần tử thực hiện 32 vòng biến đổi tính toán, điểm chuyển có thể khác.

Đó là lý do benchmark có **hai chiều `size` và `rounds`**. Cần xem mỗi tổ hợp như một workload riêng.

### 11.2. Luật Amdahl: phần tuần tự vẫn giới hạn tốc độ

Nếu tỷ lệ thời gian bắt buộc tuần tự là \(s\), và phần còn lại có thể chia cho \(p\) worker lý tưởng, hệ số tăng tốc trên lý thuyết bị giới hạn:

\[
\mathrm{Speedup}(p)
\le\frac{1}{s+(1-s)/p}.
\]

Ví dụ này mô tả **giới hạn tư duy**, không dự báo speedup cho `parallelStream` cụ thể. Còn overhead và contention, speedup thực có thể thấp hơn, thậm chí **nhỏ hơn 1** (chậm đi).

### 11.3. Kích thước chunk và phân bố việc

Nguồn `long[]` có khả năng phân chia thành nhiều đoạn tương đối đều. Nhưng với workload biến thiên lớn giữa các phần tử, ví dụ một item mất 1 microsecond còn item khác mất hàng trăm microsecond, công việc có thể mất cân bằng. Nếu phải đợi một nhánh rất nặng, các worker còn lại có thể nhàn rỗi.

Stream/ForkJoin có cơ chế chia việc; tuy vậy **độ đều và đặc tính của nguồn** vẫn ảnh hưởng hiệu suất. Đừng suy từ `parallel()` rằng mọi lõi luôn hoạt động 100%.

### 11.4. Số lõi không phải lời hứa speedup

Một CPU có nhiều logical cores không có nghĩa một chương trình CPU-bound tự đạt speedup bằng đúng số logical cores. Các lý do:

- Có phần code tuần tự và overhead.
- Logical threads có thể cùng chia tài nguyên vật lý.
- Memory bandwidth và cache có giới hạn.
- Process khác cũng sử dụng CPU.
- GC hoặc runtime scheduling có chi phí.
- Workload biến thiên; các worker không luôn bận đồng đều.

Vì vậy cần đo ở **mức tải của hệ thống mục tiêu**, thay vì chọn `parallelStream` chỉ vì máy có nhiều cores.

## 12. Một benchmark một request khác benchmark nhiều request

Giả sử một service nhận hàng trăm request đồng thời. Mỗi request có 100.000 phần tử, có thể xử lý tuần tự trong một worker hoặc tự chia thêm nhiều task qua parallel Stream.

Trong thử nghiệm **một request**, parallel có thể tận dụng các lõi rảnh. Trong **nhiều request**, các request đã có tính đồng thời từ tầng HTTP worker/executor; nếu mỗi request tiếp tục nhân công việc ra một pool dùng chung, CPU có thể:

- Bị quá nhiều runnable tasks (**oversubscription**).
- Có độ trễ dao động do chia CPU.
- Tăng overhead fork/join.
- Tranh chấp memory bandwidth/cache.
- Gây p99 xấu dù average time của một invocation riêng lẻ tốt.

### 12.1. `-t 1` và `-t 4` trong JMH đo điều gì?

`-t 1` nói JMH khởi chạy **một benchmark invocation thread** theo cấu hình; `streamParallel` vẫn có thể dùng nhiều worker để thực hiện một invocation.

`-t 4` nói JMH có **bốn invocation threads** cùng tiến hành benchmark. Nếu mỗi invocation gọi `parallelStream`, tổng số tác vụ có thể tăng, và cả bốn invocation có thể cạnh tranh cùng pool CPU.

Vì vậy:

```text
1 invocation * 1 sequential flow
    KHÁC
1 invocation * many parallel tasks
    KHÁC
4 invocations * each sequential
    KHÁC
4 invocations * each parallel
```

Chúng là **bốn workload**, không phải bốn cách diễn đạt cùng một đại lượng.

### 12.2. `ForkJoinPool.commonPool` và giới hạn điều khiển

Parallel Stream thông thường dùng cơ chế Fork/Join, thường có liên quan tới **common pool** của JVM. Ở những ngữ cảnh và phiên bản runtime khác nhau, chi tiết thực thi và mối quan hệ với pool của thread gọi có thể phức tạp; không nên dựa vào tên thread hoặc suy ra một cách điều khiển chính xác chỉ từ `parallel()`.

Đối với service có **ngân sách concurrency** chặt chẽ, một mô hình điều phối tường minh (executor, giới hạn số tác vụ, backpressure) có thể dễ kiểm soát hơn. Nếu cần tìm nguyên nhân chậm, sử dụng profiler/thread dump/tracing được phép trong môi trường chạy; đừng đưa `System.out.println` vào từng phần tử trong benchmark.

### 12.3. Throughput và tail latency có thể đi ngược chiều

Một phương án có throughput batch cao hơn nhưng dùng toàn bộ các lõi trong thời gian dài có thể làm những request nhỏ cạnh tranh bị chậm. Với ứng dụng tương tác, tiêu chí chấp nhận có thể gồm **p95/p99, tỷ lệ timeout và CPU headroom**, không chỉ score của một microbenchmark.

## 13. Đo allocation và GC: ít thời gian chưa chắc ít tài nguyên

Với `-prof gc`, JMH có thể cung cấp các chỉ số như allocation rate và **normalized allocation per operation**, thường được nhận diện bằng `gc.alloc.rate.norm` nếu profiler/JDK hỗ trợ.

### 13.1. Những câu hỏi thực hành nên kiểm tra

- `forLoop` có tạo thêm bộ chứa lớn trong mỗi invocation không?
- Stream tuần tự có allocation phụ trợ nào không?
- Parallel Stream có thêm object phục vụ chia task không?
- Khi `size` lớn, độ trễ chủ yếu do CPU tính toán hay băng thông đọc array?
- Thay đổi `rounds` có khiến **chi phí transform** lấn át overhead khởi tạo Stream không?
- Khi chạy nhiều invocation đồng thời, GC có trở thành bottleneck không?

Không nên kết luận “Stream luôn cấp phát rất nhiều object” chỉ từ hình dạng code. JIT có thể inline hoặc loại bỏ một số allocation trong điều kiện phù hợp. Ngược lại, tạo danh sách trung gian hay boxing hàng triệu phần tử có thể tạo allocation pressure đáng kể.

### 13.2. `LongStream` khác `Stream<Long>`

Hai cách viết:

```java
import java.util.Arrays;
import java.util.List;

long[] primitive = {1L, 2L, 3L};
List<Long> boxed = List.of(1L, 2L, 3L);

long a = Arrays.stream(primitive)
    .map(x -> x * x)
    .sum();

long b = boxed.stream()
    .mapToLong(Long::longValue)
    .map(x -> x * x)
    .sum();
```

Trả cùng giá trị trên dữ liệu này, nhưng nguồn `List<Long>` có representation/boxing khác. Nếu benchmark một phiên bản dùng `long[]` và phiên bản khác dùng `List<Long>`, phép đo đã trộn **cách xử lý và cách biểu diễn nguồn**. Chỉ so kiểu lưu trữ trong một **thí nghiệm riêng**, với cùng semantic và setup.

### 13.3. Nếu kết quả cần `List`, không so với phép tổng

`Arrays.stream(data).map(...).toList()` không có trong `LongStream` trực tiếp như một danh sách `Long`; có thể dùng `boxed().toList()` nhưng thao tác này tạo các wrapper/collection cần thiết theo hợp đồng. Đừng so một vòng lặp **chỉ cộng `long`** với một Stream **tạo `List<Long>`** rồi quy sự khác biệt hoàn toàn cho cú pháp.

### 13.4. Peak heap và retained heap khác B/op

Một phép tính có thể allocation nhiều nhưng đối tượng rất ngắn hạn; một cache có allocation mỗi operation thấp nhưng **giữ nhiều object sống lâu**, làm peak heap tăng. `-prof gc` có ích để quan sát allocation, nhưng để nghiên cứu **live set và retention**, thường cần thêm heap metrics/profiling của toàn ứng dụng.

Đây là lý do không lựa chọn bằng duy nhất một cột score.

## 14. Những phép đo sai thường gặp và cách sửa

Một phép benchmark có thể cho ra số rất đẹp nhưng không đo điều người viết tưởng. Sau đây là các phản mẫu thiết thực.

### 14.1. Đo chung cả việc tạo dữ liệu nhưng chỉ ở một phiên bản

```java
// Phản mẫu nếu mục tiêu chỉ đo traversal:
// @Benchmark
// public long stream() {
//     long[] data = makeData(1_000_000);
//     return Arrays.stream(data).map(this::work).sum();
// }
//
// @Benchmark
// public long loop() {
//     return loop(prebuiltData);
// }
```

Bản Stream đo cả **tạo array**, bản loop không đo. Sửa bằng cách đưa `makeData` ra `@Setup` cho cả hai, hoặc thay đổi mục tiêu thành benchmark **toàn bộ vòng đời** và áp dụng như nhau.

### 14.2. Chỉ chạy một lần trên JVM mới khởi động

```java
// Phản mẫu:
// long t0 = System.nanoTime();
// computeWithStream(data);
// long t1 = System.nanoTime();
// computeWithLoop(data);
// long t2 = System.nanoTime();
// System.out.println((t1-t0) + " vs " + (t2-t1));
```

Hai phép đo chịu trạng thái JIT, class loading và cache khác nhau. Không được coi thứ tự “Stream chạy trước” là một phép so sánh công bằng. Dùng JMH với warm-up, measurement iterations và forks.

### 14.3. Kết quả không được sử dụng

```java
// Phản mẫu nếu code không tạo observable outcome:
// @Benchmark
// public void measure() {
//     pureTransform(data);
// }
```

JIT có thể tối ưu bỏ những phép tính thuần mà kết quả không được sử dụng. Sửa bằng cách **trả kết quả** hoặc dùng `Blackhole` đúng cách trong JMH; đừng thêm console logging để “chống compiler” vì logging lại thay đổi workload.

### 14.4. Đưa `System.out.println` vào inner loop

```java
// Phản mẫu:
// Arrays.stream(data)
//     .peek(System.out::println)
//     .map(x -> transform(x, rounds))
//     .sum();
```

Chi phí I/O có thể lớn hơn tính toán, đặc biệt với nhiều worker tranh chấp stdout. Một số terminal còn có thể tối ưu bỏ callback trung gian. Muốn debug tính đúng, chạy ngoài benchmark; muốn đo throughput, **không in từng phần tử**.

### 14.5. Benchmark `parallel` bằng `Thread.sleep`

```java
// Phản mẫu để khẳng định tăng tốc CPU:
// data.parallelStream().forEach(x -> {
//     try { Thread.sleep(5); }
//     catch (InterruptedException e) { ... }
// });
```

`Thread.sleep` mô phỏng **chờ**, không mô phỏng phép tính CPU-bound. Benchmark đó có thể làm song song trông rất có lợi nhưng không dự báo hiệu năng của transform CPU. Nếu mục tiêu là **I/O latency**, cần một thí nghiệm riêng có mô hình giới hạn connection, timeout, cancellation và tải downstream.

### 14.6. Đo cùng input nhưng data bị thay đổi giữa các lần

```java
// Phản mẫu:
// @Benchmark
// public long loopMutating() {
//     Arrays.sort(sharedData); // Cứ mỗi lần gọi data càng thay đổi.
//     return calculate(sharedData);
// }
```

Khi bản đầu tiên xử lý input ngẫu nhiên, bản tiếp theo xử lý input đã sort, hai trường hợp có locality/branching khác. Nếu muốn đo một phép biến đổi **in-place**, phải thiết kế setup/reset cho từng invocation hoặc batch và **tính chi phí reset nhất quán** trong mục tiêu đo. Đừng âm thầm reset một phương thức mà không reset phương thức khác.

### 14.7. Sử dụng seed ngẫu nhiên ngay trong phép đo

```java
// Trộn ngẫu nhiên vào công việc muốn so sánh:
// @Benchmark
// public long loopRandom() {
//     Random random = new Random();
//     ...
// }
```

Tạo số ngẫu nhiên có chi phí riêng và dữ liệu biến đổi giữa các lần, có thể làm kết quả khó tái hiện. Với thí nghiệm điều phối, tạo dữ liệu **xác định trong `@Setup`**. Nếu nghiệp vụ thật cần random, hãy đo nó như một workload có chủ đích và kiểm soát tính công bằng.

### 14.8. So sánh có boxing khác nhau

```java
// A: primitive.
// long a = Arrays.stream(longArray).sum();
//
// B: boxed objects.
// long b = listOfLong.stream()
//     .mapToLong(Long::longValue).sum();
```

Hai phép có thể trả cùng số nhưng làm việc trên **representation khác**. Nếu mục tiêu là chi phí boxing, phép đo hợp lệ; nếu mục tiêu là “for vs Stream”, đây là biến gây nhiễu.

### 14.9. Chọn dữ liệu quá nhỏ hoặc quá đều

Một array `size=10` có thể chủ yếu đo overhead call/pipeline, trong khi việc tính toán mỗi phần tử quá nhẹ khiến các phép đo dao động. Một input toàn giá trị 0 có thể tạo branch prediction khác so với dữ liệu thật. Hãy tăng `size`, thay `rounds`, chọn phân bố có chủ đích và **công bố rõ dữ liệu benchmark**.

### 14.10. So score ở hai máy khác nhau như cùng điều kiện

CPU, cache, JVM, heap/GC và background load làm score thay đổi. Có thể so giữa máy nếu mục tiêu là **đánh giá hệ thống triển khai**, nhưng không được coi kết quả như một benchmark kiểm soát chỉ riêng thuật toán.

## 15. Thí nghiệm mở rộng A: đổi loại nguồn dữ liệu, không đổi thuật toán

Sau benchmark chính trên `long[]`, hãy thử source dạng `List<Long>`. Mục tiêu của thí nghiệm **mới** là đo **ảnh hưởng của representation và boxing**, không phải tìm “phiên bản Stream nào nhanh nhất”.

### 15.1. Từ primitive array sang boxed List

```java
import java.util.ArrayList;
import java.util.List;

static List<Long> boxedCopy(long[] data) {
    List<Long> result = new ArrayList<>(data.length);
    for (long x : data) {
        result.add(x);
    }
    return List.copyOf(result);
}
```

Trong thí nghiệm fair, tạo `boxed` **ngoài benchmark invocation** giống như tạo `long[]`. Cả hai source chứa cùng giá trị, nhưng bộ nhớ/đường truy cập khác nhau. Lưu ý `List.copyOf` tạo output List không cho sửa; các phần tử `Long` có semantics giá trị bất biến.

### 15.2. Hai cách tính trên `List<Long>`

```java
import java.util.List;

static long boxedLoop(List<Long> data, int rounds) {
    long total = 0L;
    for (Long boxed : data) {
        total += transform(boxed.longValue(), rounds);
    }
    return total;
}

static long boxedStream(List<Long> data, int rounds) {
    return data.stream()
        .mapToLong(Long::longValue)
        .map(value -> transform(value, rounds))
        .sum();
}
```

`transform` là helper ở mục 3 hoặc 4; snippet này cần được đặt trong cùng class hoặc gọi qua lớp utility. Khi đã có `List<Long>`, cả hai cách đều cần lấy giá trị primitive từ wrapper. Có thể thử `boxed.parallelStream()` nhưng đó là một biến thể riêng với overhead và locality khác.

### 15.3. Câu hỏi cần ghi sau đo

- Với dữ liệu nhỏ, **nguồn List** làm chênh lệch của loop/Stream thay đổi thế nào?
- Với dữ liệu lớn, có thấy allocation/GC hoặc locality khác không?
- Khi `rounds=32`, khác biệt representation có giảm tỷ trọng so với CPU transform không?
- Thời gian chuyển `long[]` sang `List<Long>` có nằm trên đường nóng của ứng dụng thật không? Nếu có, benchmark **toàn bộ pipeline** cũng cần xét chi phí chuyển đổi.

Nếu production đã nhận một `List<Long>`, việc so với một `long[]` được xây trước ngoài thời gian đo có thể tạo **một tốc độ “ảo”** không đạt được end-to-end khi phải copy đầu vào mỗi request.

## 16. Thí nghiệm mở rộng B: kết quả có thứ tự thay vì một tổng

Phép tổng `long` cho phép gộp partial sums theo nhiều cách mà vẫn cùng giá trị trong miền không tràn. Nhưng nhiều nghiệp vụ cần một **`List` có encounter order**.

### 16.1. Map sang danh sách

```java
import java.util.Arrays;
import java.util.List;

long[] data = {3L, 1L, 2L};

List<Long> seq = Arrays.stream(data)
    .map(x -> x * 10L)
    .boxed()
    .toList();

List<Long> par = Arrays.stream(data)
    .parallel()
    .map(x -> x * 10L)
    .boxed()
    .toList();

System.out.println(seq); // [30, 10, 20]
System.out.println(par); // [30, 10, 20]
```

Với nguồn array có encounter order và pipeline trên giữ order, `toList()` tạo danh sách theo encounter order dù các worker có thể tính từng phần tử khác thứ tự. Đây là **hợp đồng khác** với một reduction chỉ trả tổng; nó có thể tốn thêm memory để giữ output và boxing `Long`.

### 16.2. `forEach` không bảo đảm thứ tự trong parallel Stream

```java
import java.util.List;

List.of(1, 2, 3, 4)
    .parallelStream()
    .forEach(System.out::println);
```

Không dùng thứ tự các dòng in ra để kết luận `toList()` có mất encounter order. `forEach` là terminal hành động khác, và trong mode song song không cam kết thứ tự theo nguồn. Nếu cần terminal action theo order, cân nhắc `forEachOrdered` với chi phí và hợp đồng của nó.

### 16.3. Công bằng khi đo output `List`

Nếu so ba cách tạo `List<Long>`:

- Loop phải tạo một danh sách có cùng mutability/order contract, ví dụ buffer `ArrayList<Long>` rồi `List.copyOf`.
- Stream tuần tự dùng `map(...).boxed().toList()`.
- Stream song song dùng `parallel().map(...).boxed().toList()`.

Đừng so loop trả một `long[]` mutable với Stream trả `List<Long>` unmodifiable mà không nói rõ khác semantics. Chỉ cần thay **đầu ra** là đã thay chi phí, số allocation và cách đánh giá kết quả.

## 17. Thí nghiệm mở rộng C: độ nặng và phân bố không đều

Trong benchmark cơ sở, mọi phần tử chạy cùng số `rounds`, nên số phép tính theo phần tử tương đối đồng đều. Trong ứng dụng thật, có thể có task “nhẹ” và task “nặng”.

### 17.1. Tạo tải CPU thay đổi theo giá trị

```java
static long variableWork(long value) {
    int rounds = (value % 16L == 0L) ? 64 : 2;
    return transform(value, rounds);
}
```

Hàm vẫn thuần: cùng `value` → cùng `rounds` và kết quả. Nhưng tổng thời gian mỗi phần tử khác nhau, phụ thuộc phân bố giá trị. Nếu thử thí nghiệm này, cần **dùng cùng `variableWork` ở cả loop, Stream tuần tự và Stream song song**, và kiểm tra equality trước khi đo.

### 17.2. Phân bố dữ liệu quan trọng

Tạo hai dataset có cùng `size`:

- Dataset A: nhiều giá trị chia hết cho 16, khiến nhiều phần tử làm `64` vòng.
- Dataset B: rất ít giá trị chia hết cho 16, phần lớn chỉ làm `2` vòng.

Từ số liệu của A/B, có thể học rằng **kích thước input không đủ mô tả lượng việc**. Cùng 100.000 phần tử nhưng tổng CPU cost khác nhau, điểm có lợi cho song song cũng có thể khác.

### 17.3. Không để một phiên bản “biết trước” dữ liệu

Nếu loop dùng một nhánh tối ưu cho dataset A còn parallel dùng helper tổng quát, đó không còn phép đo cùng thuật toán. Tương tự, nếu JMH setup chuyển dataset sang nhiều format khác nhau cho từng phương thức, phải công bố rằng mục tiêu đã thay đổi.

### 17.4. Chia task không đồng đều

Một vài phần tử cực nặng có thể làm một nhánh kéo dài trong khi các worker khác rảnh. Work-stealing có thể giảm sự mất cân bằng trong nhiều trường hợp, nhưng không tự loại bỏ mọi bottleneck. Một benchmark nên xem **phân bố chi phí từng item và cách nguồn chia việc**, không chỉ số lõi.

## 18. Thí nghiệm mở rộng D: phép gộp sai luật phá tính đúng song song

Sự cám dỗ lớn nhất khi thấy `parallel()` nhanh hơn ở phép tổng là áp dụng nó vào bất kỳ `reduce` nào. Điều này **không hợp lệ** nếu phép gộp không có tính kết hợp hoặc nếu identity sai.

### 18.1. Phép trừ không kết hợp

```java
import java.util.List;

int sequential = List.of(1, 2, 3, 4).stream()
    .reduce(0, (a, b) -> a - b);

int parallel = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, (a, b) -> a - b);

System.out.println(sequential); // -10
// Không được dựa vào parallel == -10.
```

Phép trừ không kết hợp:

\[
(a-b)-c\ne a-(b-c)
\]

trong trường hợp tổng quát. Parallel reduction có thể nhóm dữ liệu khác với fold tuần tự nên không bảo toàn kết quả.

### 18.2. Identity phải là phần tử đơn vị

Với phép cộng, đơn vị là 0:

\[
a+0=0+a=a.
\]

```java
// Đúng đơn vị cho phép tổng (bỏ qua vấn đề tràn):
long sum = List.of(1L, 2L, 3L).parallelStream()
    .reduce(0L, Long::sum);

// Sai nếu kỳ vọng là tổng các phần tử:
long wrong = List.of(1L, 2L, 3L).parallelStream()
    .reduce(10L, Long::sum);
```

Khi chạy song song, identity có thể được dùng trong nhiều phần tích lũy, khiến một identity sai gây lệch kết quả tùy cách chia việc.

### 18.3. Floating point không kết hợp bit-for-bit

`double` có sai số làm tròn. Thay đổi thứ tự/gom nhóm khi parallel có thể đổi kết quả. Nếu nghiệp vụ cho phép **sai số có ngưỡng**, cần công bố ngưỡng và test. Nếu nghiệp vụ cần **cents chính xác**, dùng kiểu số/cách tính phù hợp, không thay bằng `double` để lấy một score JMH tốt hơn.

### 18.4. Callback phải không can thiệp state ngoài

```java
import java.util.ArrayList;
import java.util.List;

List<Integer> shared = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .forEach(shared::add);
```

Đây là phản mẫu: `ArrayList` không hỗ trợ cập nhật đồng thời không đồng bộ. Nếu cần danh sách giá trị, dùng phép biến đổi thuần và collector/`toList()`. Nếu thật sự cần side effect, thiết kế concurrency/ownership riêng; không suy rằng chỉ cần thêm `synchronized` là mọi vấn đề order, lỗi và hiệu năng đều được giải quyết.

### 18.5. Parallel không có nghĩa “hàm không cần thread-safe”

Trong benchmark chính, `transform` chỉ dùng biến cục bộ, dữ liệu đầu vào được đọc bất biến, nên có thể gọi từ nhiều worker độc lập. Nếu thay `transform` bằng hàm sửa một `HashMap` static hoặc gọi một thư viện có mutable state không thread-safe, **cùng chữ ký `long → long` không đảm bảo an toàn**.

Đó là lý do lựa chọn `parallelStream` gắn với **tư duy lập trình hàm**: giá trị bất biến và hàm không hiệu ứng giúp việc chia công việc dễ chứng minh đúng hơn.

## 19. Khi tác vụ là I/O thay vì CPU: đừng kéo kết luận sai thí nghiệm

Benchmark cơ sở đo **xử lý `long[]` trong RAM**. Một ứng dụng thật có thể phải lấy mỗi dòng từ database, HTTP API hoặc file. Những công việc này có thể dành phần lớn thời gian **chờ I/O** thay vì chạy CPU.

### 19.1. Vì sao `parallelStream()` với blocking I/O dễ gặp vấn đề?

```java
// Sơ đồ phản mẫu nếu không có concurrency limit:
// List<Result> result = ids.parallelStream()
//     .map(id -> blockingHttpClient.fetch(id))
//     .toList();
```

Nhiều worker có thể cùng chờ request, khiến lượng task/connection tăng. Nếu downstream chỉ cho một số kết nối nhỏ, phần còn lại phải queue, timeout hoặc bị từ chối. Vấn đề không còn đơn thuần là “số CPU core”.

Các ràng buộc phải xem xét:

- Connection pool và giới hạn request của hệ thống đích.
- Rate limit, retries, exponential backoff và idempotency.
- Timeout tại HTTP/database client, không chỉ timeout của stage.
- Vòng đời kết nối/stream, cancellation và cleanup.
- Tải đồng thời của **mọi request**, không chỉ một request trong benchmark.

### 19.2. `CompletableFuture` có giải quyết tất cả không?

Không. `CompletableFuture.supplyAsync(() -> blockingHttpClient.fetch(id))` giúp caller nhận future sớm, nhưng **worker vẫn có thể chặn trong I/O**. Một pipeline async không tự biến API blocking thành non-blocking hay cấp thêm ngân sách connection.

Khi đánh giá việc song song hóa I/O, cần một thí nghiệm riêng với **adapter/mock server có kiểm soát, concurrency cap, latency/error distribution, timeout và resource metrics**. Không dùng `Thread.sleep` để suy từ kết quả I/O giả thành hiệu năng CPU của `transform`.

### 19.3. Tính độc lập dữ liệu khác tính độc lập hiệu ứng

Hai request lấy sản phẩm A và B không cần kết quả của nhau về dữ liệu, nhưng có thể **cùng dùng một database pool hoặc cập nhật một bảng**. Chúng có phụ thuộc tài nguyên/hiệu ứng. Phân tích graph công việc và giới hạn downstream trước khi “tối ưu” bằng cách mở rộng parallelism.

## 20. Lập báo cáo thí nghiệm: kết quả có thể tái hiện và phản biện

Một báo cáo tốt có thể được người khác đọc để hiểu:

1. **Đã đo câu hỏi nào?**
2. **Ba cách thực hiện có cùng tính đúng không?**
3. **Tôi cần môi trường gì để thử lại?**
4. **Số liệu nào là kết quả đo, số nào chỉ là giả thuyết?**
5. **Có đủ cơ sở để chọn một phương án trong ứng dụng thật không?**

### 20.1. Mẫu nhật ký thực hành

```text
Experiment: Loop vs Sequential Stream vs Parallel Stream
Date/time: [ghi khi chạy]
Host/CPU: [model, logical CPU count, power policy]
OS: [phiên bản]
JDK: [java -version]
JMH: [version, benchmark configuration]
Heap/GC: [JVM flags]
Background workload: [mô tả]

Input:
  size = 1000 / 100000 / 1000000
  value[i] = i % 10000
  rounds = 1 / 32
  type = long[]
  mutable during measurement = no

Correctness:
  loop == sequential == parallel: [PASS/FAIL]
  input unchanged: [PASS/FAIL]
  overflow bound verified: [YES/NO]

JMH:
  mode = avgt, unit = us/op
  threads = 1
  warmup = 3 x 1s
  measurement = 5 x 1s
  forks = 2
  profiler = gc (if available)

Results:
  [bảng size, rounds, score, error, B/op]
  [không điền số trước khi chạy]

Observations:
  [đặc tính kết quả dựa trên số đo thực]
  [biến động giữa forks]
  [so sánh một request với concurrent load nếu đã đo]

Decision:
  [giữ giải pháp hiện tại / thử cải tiến / chọn phương án]
  [ràng buộc khiến quyết định chỉ đúng trong phạm vi này]
```

Không cần đưa ngày/CPU cụ thể vào bài học lý thuyết, vì đó là thông tin **phải thu tại máy chạy benchmark thật**. Đừng tự điền những con số không được đo để hoàn thành bảng.

### 20.2. Cách diễn giải một kết quả khả dĩ mà không bịa dữ liệu

Một báo cáo có thể viết theo mẫu:

> Với `size=[giá trị đo]`, `rounds=[giá trị đo]` trên `[môi trường]`, phương thức `[A]` có thời gian trung bình nhỏ hơn `[B]` trong JMH theo `[score/error]`. Kết quả chỉ áp dụng cho workload này. Chúng tôi chưa khẳng định endpoint p99 cải thiện vì chưa có load test end-to-end.

Nếu kết quả biến động mạnh hoặc chênh lệch nhỏ hơn nhiễu, nên ghi:

> Chưa đủ bằng chứng đáng tin để phân biệt hiệu năng hai phương án trong điều kiện đã đo; ưu tiên phương án dễ hiểu và có hợp đồng rõ hoặc thiết kế lại phép đo.

Sự trung thực về **độ không chắc chắn** là một phần của kỹ năng tối ưu.

### 20.3. Khi nào cần đo lại?

- Thay JDK, GC, cấu hình heap hoặc CPU.
- Thay đổi phân bố dữ liệu hoặc quy mô batch.
- Đưa benchmark vào service có nhiều request đồng thời.
- Bổ sung callback có I/O hoặc làm việc nhiều hơn.
- Thay thứ tự, loại container hoặc contract của output.
- Thay logic `transform` theo quy tắc nghiệp vụ.

Một phép đo trước đó không tự bảo đảm giá trị của một môi trường hoặc workload khác.

## 21. Từ microbenchmark đến quyết định trong ứng dụng

Giả sử một nhóm có ba implementation đều đúng. Quyết định kỹ thuật có thể dựa trên ba tầng:

### 21.1. Tầng 1 — bản đúng và dễ hiểu

Chọn một implementation dễ đọc, test và bảo toàn invariants. Với pipeline đơn giản, Stream tuần tự có thể diễn đạt ý định tốt; với một thuật toán cần mutation cục bộ và nhiều nhánh, vòng lặp có thể rõ hơn. **Không buộc mọi code theo một phong cách duy nhất.**

### 21.2. Tầng 2 — đo bottleneck cục bộ

Khi profiler/JMH cho thấy phần tính toán chiếm chi phí đáng kể, so sánh loop/Stream/parallel trên input đại diện. Bắt buộc có equality/contract tests. Chọn theo **thời gian, allocation, GC và độ phức tạp**, không chỉ vì cú pháp ngắn.

### 21.3. Tầng 3 — xác minh hệ thống

Nếu mục tiêu là API latency hoặc throughput, benchmark cần được bổ sung bằng load test/telemetry end-to-end. Một parallel Stream có thể tốt ở một batch nhưng xấu khi hàng trăm request cùng tranh CPU. Điều quan trọng là **mục tiêu của ứng dụng**, không phải một score đơn lẻ.

### 21.4. Quy tắc quyết định theo tình huống

| Tình huống | Hướng cân nhắc | Điều phải xác minh |
| --- | --- | --- |
| Dữ liệu nhỏ, phép tính nhẹ | Loop hoặc Stream tuần tự | Overhead, độ rõ ràng |
| Dữ liệu lớn, phép tính nhẹ | Đo loop vs Stream, cả băng thông RAM | Locality, B/op, overhead |
| Dữ liệu lớn, phép tính nặng và độc lập | Thử parallel Stream | Số lõi, hiệu quả chia việc, concurrency |
| Nhiều request đã chạy đồng thời | Cẩn trọng nested parallelism | Pool contention, throughput, p99 |
| Kết quả cần encounter order | Stream/collector bảo đảm order hoặc loop | Không dùng `forEach` unordered để suy result |
| Reducer không kết hợp | Không parallel reduce theo cách tùy ý | Associativity, identity, exception |
| Shared mutable state | Tách state hoặc dùng Collector đúng hợp đồng | Thread safety, lost updates |
| Blocking I/O | Thiết kế giới hạn concurrency/I/O riêng | Downstream, timeout, retry, cancellation |
| Cần output bất biến | Freeze ở ranh giới, kiểm tra alias | Sao chép, GC, semantics |
| Kết quả benchmark không rõ rệt | Giữ code dễ hiểu, đo lại khi cần | Mức bất định và nhu cầu thật |

### 21.5. Một sơ đồ ra quyết định

```text
            Có bottleneck đo được?
                      |
              +-------+-------+
              |               |
             Không            Có
              |               |
     Giữ code rõ ràng     Hợp đồng đã rõ?
                              |
                      +-------+-------+
                      |               |
                     Chưa            Rõ
                      |               |
               Làm rõ ngữ nghĩa   Check equality
                                      |
                                  JMH đo local
                                      |
                              Có cải thiện rõ?
                                /          \
                              Không        Có
                               |            |
                        Giữ bản đơn giản  Kiểm tra GC
                                          + hệ thống
                                              |
                                         Quyết định
                                         / rollback
```

Tăng tốc một phép tính không đáng đánh đổi sự ổn định nếu phần đó **không phải bottleneck** của hệ thống.

## 22. Bài tập thực hành có lời giải

### Bài 1 — viết ba cách tính tương đương

Cho `long[] data = {1,2,3,4}`. Hãy tính tổng bình phương bằng vòng lặp, Stream tuần tự và Stream song song. Dùng `long` để cộng.

**Đáp án:**

```java
import java.util.Arrays;

long[] data = {1, 2, 3, 4};

long loop = 0L;
for (long x : data) {
    loop += x * x;
}

long sequential = Arrays.stream(data)
    .map(x -> x * x)
    .sum();

long parallel = Arrays.stream(data)
    .parallel()
    .map(x -> x * x)
    .sum();

if (loop != 30L ||
    sequential != loop ||
    parallel != loop) {
    throw new AssertionError("Not equivalent");
}
```

Với dữ liệu nhỏ này không có overflow. Cả ba cho **30**. Nhưng **4 phần tử quá nhỏ** để kết luận cách nào nhanh hơn trên workload thực.

### Bài 2 — chọn tham số đo có ý nghĩa

Một người dùng duy nhất `size=100`, mỗi phần tử chỉ cộng 1, rồi tuyên bố “parallel Stream luôn chậm”. Nên thêm những trường hợp nào?

**Đáp án:** thêm **size lớn hơn** và **lượng tính toán mỗi item nặng hơn**. Trong bài này là `@Param({"1000","100000","1000000"})` và `@Param({"1","32"})`. Chạy nhiều measurement/fork, xem score/error và memory. Kết luận chỉ nên áp dụng cho tổ hợp đã đo.

### Bài 3 — vì sao kiểm tra equality trước benchmark?

Phiên bản loop tính `sum(x*x)`, còn phiên bản Stream chỉ gọi `count()`. Nếu Stream nhanh hơn, có thể kết luận “Stream tối ưu” không?

**Đáp án:** không. Hai phiên bản **không làm cùng việc**, `count` có thể lấy kích thước mà không tính bình phương. Benchmark chỉ công bằng khi kết quả và hợp đồng giống nhau. Trước tiên viết test so giá trị trên input nhỏ và biên.

### Bài 4 — phân biệt phép đo và kiểm thử

Tại sao một chương trình `main` chạy `System.nanoTime()` quanh một lời gọi không đủ để chọn implementation?

**Đáp án:** một lần đo chịu JIT warm-up, class loading, GC, scheduling, CPU frequency, data cache và overhead phép đo. Nó còn dễ đo lẫn setup hoặc bị compiler loại bỏ kết quả không sử dụng. JMH hỗ trợ nhiều lần warm-up/measurement, fork và tiêu thụ kết quả; unit test riêng kiểm tra tính đúng.

### Bài 5 — setup ở đâu?

```java
// @Benchmark
// public long test() {
//     long[] data = new long[1_000_000];
//     fill(data);
//     return Arrays.stream(data).sum();
// }
```

Nếu mục tiêu là đo thời gian **duyệt một array đã có**, nên đặt `new/fill` ở đâu?

**Đáp án:** trong `@Setup(Level.Trial)` (hoặc một setup khác có contract phù hợp) rồi dùng cùng dữ liệu trong các benchmark. Nếu mục tiêu mới là đo **tạo array + xử lý**, có thể đo cả trong invocation, nhưng tất cả cách so sánh phải gồm cùng việc.

### Bài 6 — `@State(Scope.Thread)` bảo đảm điều gì?

**Câu hỏi:** khi JMH chạy `-t 4` với `Scope.Thread`, parallel Stream có bị buộc chỉ dùng đúng bốn thread JMH không?

**Đáp án:** không. `Scope.Thread` chỉ mô tả **phạm vi state** được cấp cho mỗi JMH invocation thread. Parallel Stream có thể dùng thêm các worker của cơ chế Fork/Join; giới hạn `-t` không tự điều khiển tất cả thread task bên trong. Cần xét CPU contention và đo hiệu năng khi nhiều invocation cùng chạy.

### Bài 7 — vì sao trả kết quả từ `@Benchmark`?

```java
// @Benchmark
// public void bad() {
//     pureWork(data);
// }
```

**Đáp án:** nếu kết quả không được dùng, JIT có thể loại bỏ tính toán không hiệu ứng. Trả `long` cho JMH hoặc dùng `Blackhole` đúng cách. Không dùng `println` từng phần tử chỉ để giữ compiler khỏi tối ưu, vì khi đó benchmark chủ yếu đo I/O.

### Bài 8 — đọc đơn vị `avgt` và `thrpt`

Một kết quả có đơn vị `us/op`, kết quả khác `ops/s`. Cột `Score` thấp hơn có luôn tốt hơn không?

**Đáp án:** không. `us/op` là thời gian trên operation nên **thấp hơn** thường tốt; `ops/s` là throughput nên **cao hơn** thường tốt. Không xếp hạng trực tiếp hai score khác mode/unit. Cần ghi rõ mục tiêu: thời gian trung bình, throughput hay p99.

### Bài 9 — tính speedup bằng công thức

Giả sử **một bài toán số học minh họa, không phải dữ liệu đã benchmark** có `T_loop = 120` và `T_parallel = 40` cùng đơn vị thời gian cho cùng workload. Tính speedup của parallel so với loop.

**Đáp án:**

\[
\mathrm{Speedup}=\frac{120}{40}=3.
\]

Parallel nhanh gấp 3 **trong ví dụ giả định** theo thời gian trung bình. Không suy từ đó rằng trong production sẽ có tốc độ gấp 3, và không coi các số trên là kết quả của thí nghiệm bài này.

### Bài 10 — giảm kích thước đầu vào có thay đổi kết luận?

Một benchmark trên 1 triệu phần tử cho kết quả có lợi cho parallel. Nếu request thực chỉ có 30 phần tử, có được tự động chọn parallel không?

**Đáp án:** không. Chi phí chia task và scheduling có thể vượt lượng tính toán khi dữ liệu nhỏ. Cần đo workload gần với request thật và xét mức cạnh tranh của các request khác.

### Bài 11 — tác động của `rounds`

`@Param({"1","32"})` giúp kiểm tra điều gì?

**Đáp án:** giữ size và dữ liệu như nhau, nhưng tăng **số phép toán CPU cho từng phần tử**. Nếu overhead chia/gộp chi phối khi `rounds=1`, khi `rounds=32` tỷ lệ thời gian dành cho phần tính có thể lớn hơn, làm điều kiện song song khác đi. Cần xác nhận bằng JMH, không kết luận trước.

### Bài 12 — lỗi tràn với phép tổng

Nếu dữ liệu có một triệu phần tử và mỗi `transform` có thể trả tới `Long.MAX_VALUE`, có còn được giả định `LongStream.sum` giống cộng toán học không tràn?

**Đáp án:** không. Có thể overflow `long`. Trong bài cơ sở, ta chứng minh `transform ≤ 2^{31}-1` nên tổng tối đa ở size 1 triệu không vượt `Long.MAX_VALUE`. Khi mở miền giá trị, phải định nghĩa chính sách overflow: kiểm tra phạm vi, dùng `BigInteger` khi phù hợp, hoặc chấp nhận wraparound một cách có chủ đích; không đổi contract ngầm.

### Bài 13 — reduce với phép trừ

```java
int a = List.of(1, 2, 3, 4)
    .stream().reduce(0, (x, y) -> x - y);

int b = List.of(1, 2, 3, 4)
    .parallelStream().reduce(0, (x, y) -> x - y);
```

**Câu hỏi:** vì sao không bảo đảm `a == b`?

**Đáp án:** phép trừ **không kết hợp**. Parallel reduce được phép nhóm các phần tử khác trình tự tuần tự; kết quả có thể thay đổi. Nếu nghiệp vụ cần subtract theo thứ tự, giữ phép gộp tuần tự hoặc biến đổi bài toán để có toán tử kết hợp hợp lệ.

### Bài 14 — identity sai

Một người muốn tính tổng nhưng viết `reduce(10L, Long::sum)` trong parallel stream. Có vấn đề gì?

**Đáp án:** identity của phép cộng là `0`, không phải `10`. Dùng giá trị 10 có thể làm sai tổng và đặc biệt không phù hợp với cách chia/gộp của reduce song song. Dùng `reduce(0L, Long::sum)` với chính sách overflow phù hợp.

### Bài 15 — hiểu sự khác biệt giữa source `long[]` và `List<Long>`

Một loop duyệt `long[]`, còn Stream duyệt `List<Long>` rồi `mapToLong`. Tại sao không nên gọi chênh lệch thời gian là “chi phí của Stream”?

**Đáp án:** vì source khác **memory representation/boxing và locality**. Nếu muốn so orchestration, dùng **cùng source**. Nếu muốn đo ảnh hưởng của boxing, thiết kế một thí nghiệm riêng dùng `List<Long>` cho cả loop và Stream.

### Bài 16 — parallel Stream với shared mutable list

```java
List<Integer> output = new ArrayList<>();
List.of(1, 2, 3, 4).parallelStream()
    .forEach(value -> output.add(value * 2));
```

**Đáp án:** `ArrayList` không an toàn cho cập nhật đồng thời từ nhiều worker. Nếu cần danh sách kết quả, dùng:

```java
List<Integer> output = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(value -> value * 2)
    .toList();
```

Đoạn lời giải là **phiên bản thay thế**, không khai báo trùng `output` trong cùng scope. Với nguồn ordered và `toList`, thứ tự kết quả được bảo toàn theo encounter order; không suy từ thứ tự log của worker.

### Bài 17 — phép biến đổi có side effect

Một bản `transform` gọi API để cập nhật số lượt xem. Chuyển từ Stream tuần tự sang song song có còn là một refactor chỉ thay hiệu năng không?

**Đáp án:** không. Thứ tự, số request đồng thời, race condition, retries và lỗi I/O có thể thay đổi. Chữ ký `long → long` không cưỡng chế tính thuần khiết. Cần tách **pure core** và **imperative shell**; nếu cần parallel hóa I/O, thiết kế concurrency limits và transaction/idempotency riêng.

### Bài 18 — có thể dùng `Thread.sleep` làm tải CPU không?

**Đáp án:** không. `Thread.sleep` mô phỏng chờ/scheduling, không tiêu thụ CPU như các phép biến đổi số nguyên. Nó có thể làm parallel trông rất lợi nhưng không phản ánh CPU-bound workloads. Muốn đo I/O thì dùng thí nghiệm độc lập với độ trễ, concurrency cap và lỗi có kiểm soát.

### Bài 19 — một request nhanh nhưng nhiều request chậm

Benchmark `-t 1` cho thấy parallel có lợi. Khi dùng `-t 4`, throughput của parallel không tăng tương ứng và p99 dịch vụ xấu đi. Giải thích một số khả năng.

**Đáp án:** các invocation cùng tranh **worker pool, lõi CPU, cache và memory bandwidth**. Mỗi invocation parallel còn chia task, làm tăng contention/oversubscription. Cần profiling, kiểm tra fork/thread counts và load test end-to-end; có thể chọn sequential trong mỗi request để hệ thống đạt throughput/p99 tốt hơn.

### Bài 20 — phân biệt latency và throughput

Một bản có `avgt` tốt hơn nhưng throughput dưới tải đồng thời thấp hơn; nên chọn bản nào?

**Đáp án:** phụ thuộc mục tiêu. Nếu đây là batch offline chạy một công việc tại một thời điểm, average time có thể quan trọng. Nếu đây là service nhiều request với SLO throughput/p99, phải ưu tiên các chỉ số hệ thống ấy. Không có “người thắng” không phụ thuộc workload.

### Bài 21 — vì sao benchmark cần fork?

**Đáp án:** các lần chạy trong cùng một JVM có thể chịu ảnh hưởng bởi trạng thái JIT, class loading, profile trước đó và heap. `@Fork` khởi động những JVM trial độc lập, giúp đánh giá sự biến động qua process. Fork **không loại bỏ** ảnh hưởng CPU khác, nhiệt độ hoặc scheduler; vẫn cần môi trường và dữ liệu đáng tin.

### Bài 22 — đọc `Score ± Error`

Hai phương án có score gần nhau nhưng error lớn so với chênh lệch. Có nên tuyên bố nhanh hơn rõ rệt?

**Đáp án:** chưa đủ căn cứ. Cần xem biến động giữa iteration/fork, tăng chất lượng phép đo, kiểm tra hệ thống nền, workload và profiler. Nếu lợi ích không đáng tin và code mới khó hiểu hơn, giữ implementation đơn giản có thể hợp lý hơn.

### Bài 23 — tạo test cho dữ liệu rỗng

Với `long[] empty = {}`, ba implementation trả gì? Có cần thêm special case để parallel chạy đúng?

**Đáp án:** tổng là `0L` cho cả loop, `LongStream.sum()` tuần tự và song song. Không cần logic đặc biệt trong benchmark nếu dùng API đúng. Nhưng **benchmark dữ liệu rỗng** chủ yếu đo overhead, không dự đoán tốc độ xử lý dữ liệu lớn.

### Bài 24 — test input không bị sửa

Hãy kiểm tra ba phép tính không thay đổi mảng nguồn.

**Đáp án:**

```java
long[] data = {3, 1, 2};
long[] before = data.clone();

long a = loop(data, 1);
long b = sequential(data, 1);
long c = parallel(data, 1);

if (a != b || a != c ||
    !Arrays.equals(data, before)) {
    throw new AssertionError("Contract violation");
}
```

`loop`, `sequential`, `parallel` ở đây là các helper của `StreamLoopCorrectnessDemo` hoặc lớp benchmark, cần đặt code trong cùng ngữ cảnh. Test này kiểm tra **nội dung array**, không chứng minh không có I/O trong mọi helper nếu chúng được thay sau đó; vì vậy nên giữ phép biến đổi thuần.

### Bài 25 — vì sao `Collectors.toList` và `Stream.toList` không thay nhau vô điều kiện?

Một bản benchmark trả danh sách qua `Stream.toList()`; bản khác dùng `collect(Collectors.toList())`. Hai output có cùng hợp đồng mutability không?

**Đáp án:** không được tự suy vậy. `Stream.toList()` trả danh sách không cho sửa; `Collectors.toList()` không cam kết cụ thể mutability/implementation. Khi đo “cùng việc”, phải bảo toàn **hợp đồng đầu ra**, kể cả thứ tự, phần tử và khả năng sửa.

### Bài 26 — chọn cách triển khai theo ràng buộc

Một service có 500 request đồng thời, mỗi request xử lý 200 phần tử với phép biến đổi nhẹ, và profiler cho thấy phần tính chỉ chiếm tỷ lệ nhỏ so với database.

**Đáp án:** chưa nên đưa `parallelStream()` vào mọi request. Trước tiên đo bottleneck database/connection pool; xử lý một vài trăm phần tử có thể không đáng overhead chia task. Giữ code dễ hiểu và an toàn, tối ưu ở nơi thực sự chiếm tài nguyên; nếu thử parallel, phải đo cả p99 và throughput hệ thống.

### Bài 27 — giải thích khi vòng lặp đúng nhưng có thể kém rõ ràng

Một pipeline Stream `filter → map → sum` dễ đọc và đáp ứng SLO. Có nhất thiết phải chuyển thành vòng lặp `for` vì microbenchmark loop nhanh hơn một chút không?

**Đáp án:** không. Cần xem độ chắc của chênh lệch, số lần gọi, tác động end-to-end và chi phí bảo trì. Nếu cải thiện nhỏ hoặc nhiễu đo lớn, **giữ phiên bản rõ ý định, đúng hợp đồng** là quyết định hợp lý.

### Bài 28 — thiết kế thí nghiệm bổ sung không có số liệu giả

Hãy đề xuất cách đánh giá ảnh hưởng của input distribution lên parallel Stream.

**Đáp án gợi ý:**

1. Định nghĩa `variableWork` thuần theo giá trị, có hai mức vòng lặp 2 và 64.
2. Tạo hai dataset cùng `size` nhưng tỷ lệ item nặng khác nhau.
3. Dùng **cùng source trong ba implementation cho từng dataset**.
4. Kiểm tra equality, overflow và input không bị sửa.
5. Dùng JMH với warm-up/measurement/fork, ghi CPU/JDK và phân bố dữ liệu.
6. So time/op, B/op và variability; không tự điền score trước khi chạy.
7. Ghi kết luận có điều kiện theo từng dataset, không áp dụng máy móc cho mọi workload.

## 23. Bảng ngộ nhận thường gặp khi so Stream với vòng lặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`parallelStream` luôn nhanh hơn `stream`.” | Song song có overhead và chỉ có thể có lợi trên workload/tài nguyên phù hợp. |
| “Vòng lặp luôn nhanh nhất vì không có abstraction.” | JIT, inlining, vectorization, nguồn dữ liệu và workload quyết định; phải đo. |
| “Stream luôn tối ưu hơn vì functional.” | Tư duy functional giúp suy luận; không tự quyết định thời gian CPU. |
| “Chỉ cần thấy `parallel()` là đủ chứng minh chạy trên nhiều lõi.” | Runtime quyết định scheduling; tải nhỏ có thể không bù overhead. |
| “Máy có 8 logical cores thì parallel sẽ nhanh gấp 8.” | Phần tuần tự, cache, bandwidth và contention giới hạn speedup. |
| “`-t 1` trong JMH nghĩa parallel Stream chỉ dùng một worker.” | JMH invocation threads khác với các task do parallel Stream tạo. |
| “`-t 4` chắc chắn throughput gấp bốn.” | Có thể bị tranh CPU, pool, GC hoặc bandwidth. |
| “`@State(Scope.Thread)` làm tất cả dữ liệu toàn cục bất biến.” | Nó chỉ xác định phạm vi state; callback vẫn có thể dùng shared mutable static state. |
| “Nếu cả ba trả kết quả đúng một lần thì mọi input đều đúng.” | Cần test biên, overflow, thứ tự, null, reducer laws và bất biến. |
| “Phép trừ có thể dùng làm reducer song song như phép cộng.” | Phép trừ không kết hợp, grouping khác có thể cho kết quả khác. |
| “Mọi phép cộng `long` luôn chính xác không tràn.” | Cần giới hạn miền hoặc chính sách overflow rõ. |
| “Phép cộng `double` kết hợp bit-for-bit.” | Sai số làm tròn khiến order/grouping quan trọng. |
| “Lambda là `Function` thì tự động pure và thread-safe.” | Lambda có thể sửa state hoặc gọi I/O; kiểu Java không cưỡng chế tính thuần khiết. |
| “Dùng `AtomicInteger` là đã xử lý mọi vấn đề parallel.” | Atomic chỉ bảo vệ update cụ thể, không bảo đảm order hay side-effect semantics. |
| “`ArrayList` dùng trong `parallelStream().forEach` vẫn ổn nếu ít phần tử.” | Race condition không biến mất vì input nhỏ hay test may mắn. |
| “`LongStream` và `Stream<Long>` có cùng chi phí.” | Boxed wrapper/representation có thể gây allocation và locality khác. |
| “`stream().map(...).toList` phải nhanh bằng `sum`.” | Một bản tạo danh sách và có thể boxing, bản kia chỉ gộp primitive. |
| “Một lần `System.nanoTime` là benchmark khoa học.” | Thiếu warm-up/fork/đo lặp và dễ nhiễu do JIT/GC/scheduler. |
| “JMH tự động chứng minh tính đúng của thuật toán.” | JMH đo hiệu năng; cần tests và lập luận riêng về semantics. |
| “Trả `void` trong benchmark cũng ổn dù bỏ kết quả pure.” | Compiler có thể loại bỏ công việc; cần return value/Blackhole. |
| “Thêm `println` để ngăn JVM bỏ phép tính.” | I/O có thể thống trị phép đo và thay lịch thread. |
| “Benchmark tạo array trong invocation là công bằng dù cách kia dùng prebuilt.” | Hai phiên bản đang đo công việc khác nhau. |
| “Benchmark dùng cùng `n` nhưng mỗi phần tử làm việc khác nhau là cùng workload.” | Cần xét tổng CPU cost và phân bố item nặng/nhẹ. |
| “Lấy iteration nhanh nhất là tốc độ thật.” | Chọn mẫu cực trị làm sai lệch; cần score, error, fork và độ biến động. |
| “Microbenchmark nhanh hơn thì API p99 chắc chắn tốt hơn.” | End-to-end còn database, network, queue, GC và request contention. |
| “`Thread.sleep` mô phỏng tốt tác vụ CPU.” | Sleep là chờ, không phải tính toán CPU. |
| “Parallel Stream với blocking I/O tự động không chặn.” | Worker có thể bị chặn; cần concurrency limits, timeout và I/O adapter phù hợp. |
| “Nếu một request parallel nhanh thì mọi request parallel sẽ tốt hơn.” | Nested parallelism có thể làm bão hòa pool/CPU ở tải nhiều request. |
| “Điều chỉnh tùy tiện common pool chỉ là một thay đổi cục bộ.” | Pool có thể được chia sẻ và ảnh hưởng thành phần khác trong JVM. |
| “`Collectors.toList` hứa output giống `Stream.toList` về mutability.” | Hợp đồng mutability khác; không coi đổi API là refactor vô điều kiện. |
| “Đổi `for` sang `parallel` là tối ưu không thay nghĩa dù có I/O.” | Side effects, order, retries, lỗi và tài nguyên có thể thay đổi. |
| “Chỉ cần average time, không cần GC.” | Allocation và live memory có thể ảnh hưởng hệ thống thật. |
| “B/op thấp nghĩa peak heap chắc chắn thấp.” | Cache/snapshot retention có thể tăng live set dù allocation mỗi operation thấp. |
| “Phiên bản code ngắn nhất luôn tốt cho bảo trì.” | Cần cân bằng contract, độ rõ ràng, test và chi phí hệ thống. |
| “Score JMH ở máy của tôi là chân lý trên mọi CPU.” | Kết luận phải gắn với môi trường, tham số và workload. |

## 24. Checklist thực hành: từ code đúng đến báo cáo có thể tin

### 24.1. Trước khi chạy benchmark

1. **Đã viết rõ câu hỏi đo chưa?** So loop, Stream tuần tự, Stream song song cho cùng phép biến đổi CPU-bound.
2. **Ba cách có cùng source không?** Dùng `long[]` như nhau trong benchmark cơ sở.
3. **Có cùng helper `transform` không?** Không tối ưu riêng một implementation.
4. **Dữ liệu có xác định không?** `data[i]=i%10000` và `@Param` được ghi rõ.
5. **Miền giá trị có được giới hạn không?** Đảm bảo tổng không overflow trong dataset.
6. **Hàm biến đổi thuần khiết không?** Không I/O, random, clock hoặc static mutable state.
7. **Reducer đúng luật không?** `sum` trên `long` không overflow trong miền chọn.
8. **Input có ổn định trong measurement không?** Không mutate array đang được worker đọc.
9. **Có kiểm chứng equality trước đo không?** Test với input rỗng, nhỏ và lớn.
10. **Có kiểm tra input không bị sửa không?** So `Arrays.equals` trước/sau.
11. **Có tách setup khỏi work không?** Tạo array trong `@Setup`, không lẫn vào một benchmark.
12. **Có kiểm soát loại output không?** Ba cách đều trả `long`, không trộn `List` hoặc `void`.

### 24.2. Khi thiết kế JMH

13. **Dùng project JMH được cấu hình đúng chưa?** Có core và annotation processor/harness.
14. **JDK/JMH version có được ghi lại không?** Không gọi một version mẫu là “mới nhất” nếu chưa kiểm tra.
15. **Có warm-up thích hợp không?** Đủ cơ hội cho JIT, không lấy warm-up làm score.
16. **Có nhiều measurement iterations không?** Không dựa vào một lần `nanoTime`.
17. **Có JVM fork không?** Giảm phụ thuộc trạng thái một JVM duy nhất.
18. **Có tiêu thụ kết quả không?** Trả `long`/Blackhole để hạn chế dead-code elimination.
19. **Có biết `@Param` tạo bao nhiêu tổ hợp không?** Xem từng size/rounds riêng.
20. **Có phân biệt JMH threads với parallel workers không?** `-t 1` không ép `parallelStream` thành tuần tự.
21. **Có hạn chế tác vụ nền không?** Build nặng, IDE debug và app khác làm nhiễu.
22. **Có profiler phù hợp không?** `-prof gc` nếu khả dụng; kiểm tra allocation B/op.
23. **Không in từng phần tử khi đo?** Logging có thể chi phối chi phí.
24. **Không trộn random-data generation vào phép đo?** Seed dữ liệu và setup rõ.
25. **Không so hai output có contract khác?** Thứ tự, boxing, mutability và error policy.

### 24.3. Khi phân tích kết quả

26. **So cùng `size`, `rounds` và mode chưa?** Không so hai workload khác nhau.
27. **Đọc đúng unit chưa?** `us/op` khác `ops/s`.
28. **Có xem Score/Error và variation không?** Chênh lệch nhỏ có thể chưa đáng tin.
29. **Có mô tả CPU/JDK/GC/heap không?** Không báo score thiếu ngữ cảnh.
30. **Có so allocation và memory khi cần không?** Không chọn chỉ theo average time.
31. **Có tách một invocation và concurrency nhiều invocation không?** `-t 1` khác `-t 4`.
32. **Có phân tích overhead split/schedule/combine không?** Đặc biệt với data nhỏ.
33. **Có xét băng thông bộ nhớ/cache không?** Data lớn có thể không chỉ là CPU.
34. **Có tránh kết luận từ một input đều đặn không?** Thử thêm phân bố work khác khi cần.
35. **Có nhận diện sai số và giới hạn phép đo không?** Không tự điền số không đo.

### 24.4. Khi đưa kết quả vào code production

36. **Phần được tối ưu có thật sự là bottleneck không?** Dùng profiler/tracing.
37. **Có bảo toàn lỗi, thứ tự và side effects không?** Không biến reducer hoặc output thành semantics khác.
38. **Có tải nhiều request đồng thời không?** Parallel trong một request có thể gây contention.
39. **Có giới hạn tài nguyên với I/O không?** Blocking I/O cần connection pool/rate limit/timeout.
40. **Có đo end-to-end p95/p99 không nếu đó là SLO?** JMH không thay load test.
41. **Độ phức tạp mới có đáng lợi ích không?** Nếu lợi ích nhỏ, code đơn giản có thể tốt hơn.
42. **Có khả năng rollback nếu thay đổi rủi ro lớn không?** Đặc biệt với concurrency/caching.
43. **Có ghi lại assumptions và dataset không?** Kết luận có thể được tái kiểm tra khi workload đổi.

## 25. Liên hệ tư duy lập trình hàm: vì sao đo hiệu năng vẫn cần sự thuần khiết?

Ba implementation trong bài đều áp dụng `f` cho các phần tử và gộp kết quả:

\[
\mathrm{sum}(\mathrm{map}(f,xs)).
\]

Khi `f` là pure, từng giá trị `f(x_i)` không phụ thuộc lịch thực thi hoặc kết quả của phần tử khác. Khi reducer có đúng **phần tử đơn vị và tính kết hợp** trên miền dữ liệu, ta có cơ sở cho phép chia việc rồi gộp:

```text
sequential:
  [x1, x2, x3, x4] -> map(f) -> sum

parallel:
  [x1, x2] -> map(f) -> sumA
  [x3, x4] -> map(f) -> sumB
                            -> sum(sumA,sumB)
```

Đây là mối liên hệ trực tiếp giữa **hàm bậc cao**, **hợp thành** và **luật đại số của phép gộp**. Nó giải thích **tại sao phép tính có thể được chia**, chứ **không chứng minh việc chia sẽ nhanh hơn**. Hiệu năng phụ thuộc tài nguyên thực, trong khi tính đúng phụ thuộc hợp đồng và luật.

### 25.1. Functor-like map và kết quả quan sát được

`stream.map(f)` cho một phép biến đổi trên từng phần tử. Với `f` thuần khiết, việc thay execution strategy của Stream có cơ hội giữ **cùng giá trị**. Nhưng kiểu `Function<T,R>` trong Java không ép `f` thuần: nó vẫn có thể sửa state, in log hoặc gọi database. Vì vậy phải **kiểm tra behavior**, không dựa vào tên toán tử.

### 25.2. Fold/reduce và luật monoid

Phép cộng số nguyên với đơn vị 0 là ví dụ gộp có tính kết hợp trên miền **không tràn**. Trong toán học, một tập với phép gộp kết hợp và đơn vị tạo cấu trúc **monoid**. Đây là nền tảng để runtime kết hợp những kết quả một phần.

Nếu reducer là phép trừ, phép chia hoặc thao tác phụ thuộc thứ tự, luật này có thể không đúng. Nếu dùng số thực, tính kết hợp bit-for-bit có thể bị phá do làm tròn. Đó là lý do kiểm chứng kiểu dữ liệu và luật miền phải đi trước song song hóa.

### 25.3. Functional core, imperative shell

Trong một ứng dụng thật:

```text
Imperative shell
  - load database/file
  - decode/validate
  - capture config/time snapshot
            |
            v
Functional core
  - pure map/filter/reduce
  - immutable input assumptions
  - benchmark loop/stream/parallel
            |
            v
Immutable result
            |
            v
Imperative shell
  - commit/send/publish
  - log outcomes
  - close resources
```

Tách core giúp benchmark tập trung vào một phép biến đổi **xác định** mà không bị I/O và trạng thái ngoài làm nhiễu. Shell sở hữu **tác dụng phụ, timeout, transaction và monitoring**. Thay đổi cách điều phối trong core khi bảo toàn luật thường ít rủi ro hơn cố song song hóa cả một flow chứa hiệu ứng.

### 25.4. Khả năng suy luận cũng là một chi phí

Một vòng lặp dễ theo dõi với accumulator cục bộ có thể rất tốt. Một Stream tuần tự có thể biểu diễn `map/filter/sum` rõ hơn. Một parallel Stream có thể đem lại lợi ích đo được nhưng tạo thêm câu hỏi về pool contention và behavior dưới tải cao.

Hãy chọn implementation **đạt mục tiêu hiệu năng và tài nguyên trong khi vẫn giữ code dễ hiểu, có test và có hợp đồng rõ**. Không tối ưu chỉ vì “functional hiện đại hơn” hoặc “imperative gần máy hơn”.

## 26. Kết luận: thứ đo được mới quyết định, nhưng tính đúng đi trước

Vòng lặp, Stream tuần tự và Stream song song đều là công cụ hợp lệ. **Vòng lặp** cho phép thao tác trực tiếp và mutation cục bộ có kiểm soát. **Stream tuần tự** mô tả pipeline theo các phép biến đổi hàm bậc cao, thường ngắn và dễ hợp thành. **Stream song song** có thể chia công việc độc lập sang nhiều worker, nhưng phải trả giá cho scheduling, split/combine, contention và phức tạp vận hành.

Trong bài thực hành này, trình tự đáng tin là:

1. Chọn một workload có **hợp đồng rõ**, đầu vào ổn định và phép biến đổi thuần.
2. Viết **cả ba implementation** dùng cùng source và cùng hàm biến đổi.
3. Kiểm tra **kết quả bằng nhau**, dữ liệu không bị sửa và tổng không overflow trong miền đo.
4. Dùng **JMH** với warm-up, measurement, fork và các tổ hợp kích thước/độ nặng khác nhau.
5. Đọc score/error/unit cùng allocation/GC, không tự bịa kết quả hay lấy iteration nhanh nhất.
6. Thử thêm concurrency và dữ liệu đại diện nếu ứng dụng thật có tải tương ứng.
7. Chọn theo **SLO, tài nguyên, tính đúng và khả năng bảo trì**, không theo một câu khẩu hiệu “Stream luôn nhanh” hay “vòng lặp luôn nhanh”.

**Điểm cốt lõi:** lập trình hàm giúp ta **chứng minh những phép biến đổi nào có thể thay đổi cách thực thi mà vẫn giữ nghĩa**; benchmark giúp ta biết **trong môi trường thực, thay đổi cách thực thi có đáng làm hay không**. Hai phần này bổ sung cho nhau. Một tối ưu chỉ có giá trị khi nó **đúng dữ liệu, đo được lợi ích, kiểm soát tài nguyên và vẫn đủ rõ để người khác giải thích được**.






