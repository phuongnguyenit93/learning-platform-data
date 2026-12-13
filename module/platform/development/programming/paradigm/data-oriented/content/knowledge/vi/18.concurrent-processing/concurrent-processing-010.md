# Giới hạn của parallel stream và chi phí phân chia công việc

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác biệt giữa **stream tuần tự**, **parallel stream**, **đa luồng**, **bất đồng bộ**, **xử lý theo lô** và **SIMD**; biết trường hợp nào thực sự sử dụng nhiều lõi CPU.
2. Hiểu cách Java Stream API sử dụng **Spliterator**, cơ chế chia tập dữ liệu thành các tác vụ, **Fork/Join**, work stealing và bước hợp nhất kết quả.
3. Phân tích chi phí **chia việc, lên lịch, phối hợp, ghép kết quả, cấp phát, cache miss, băng thông bộ nhớ** và sự không cân bằng tải; không suy rằng `parallel()` luôn nhanh hơn.
4. Sử dụng một **mô hình chi phí** và định luật Amdahl để ước lượng giới hạn tăng tốc, tìm ngưỡng kích thước và lượng công việc đủ lớn để song song hóa.
5. Viết pipeline Java có **phép biến đổi thuần**, **reduction hợp lệ**, **Collector đúng cách**; tránh shared mutable state, side effect, lỗi do thứ tự và sai số số thực.
6. Biết khi nào nên dùng `parallelStream()`, `ExecutorService`, `ForkJoinPool` có cấu hình hoặc **batch/chunk processing**, và khi nào phải xử lý I/O, backpressure và transaction ở tầng khác.
7. Tách rõ **ngữ nghĩa dữ liệu, tính bất biến, ownership và consistency** khỏi chiến lược thực thi; hiểu vì sao work stealing, thread-local context và structural changes có thể làm phát sinh lỗi.
8. Thiết kế phép đo công bằng bằng workload đại diện, JMH/profiler và các metric **speedup, efficiency, throughput, p95/p99, allocation, GC, memory bandwidth** trước khi quyết định dùng parallel stream.

---

## 1. Câu hỏi đầu tiên: parallel stream giải quyết nút thắt nào?

Giả sử bạn có một triệu dòng dữ liệu và muốn tính một hàm cho từng dòng. Có vẻ rất đơn giản:

```java
long total = lines.parallelStream()
    .mapToLong(this::calculateCost)
    .sum();
```

Nếu `calculateCost` là phép tính CPU độc lập, việc phân phối các phần tử cho nhiều worker có thể giúp tận dụng nhiều lõi. Nhưng chỉ thêm `parallel()` **không bảo đảm tăng tốc**. Bạn có thể đồng thời tạo thêm chi phí:

- Chia đầu vào thành các phần việc.
- Tạo và lên lịch nhiều tác vụ.
- Di chuyển dữ liệu giữa lõi và cache.
- Hợp nhất kết quả từng phần.
- Duy trì thứ tự khi hợp đồng yêu cầu.
- Tranh chấp bộ nhớ hoặc tài nguyên dùng chung.
- Gây ảnh hưởng các request khác sử dụng cùng tài nguyên thực thi.

Nếu mỗi phần tử chỉ cần cộng một số nguyên, chi phí quản lý song song có thể **lớn hơn công việc thật**. Nếu phần lớn thời gian là chờ database, mạng hoặc mutex, thêm các worker CPU có thể làm nghẽn hệ thống hơn.

Bài **“Giới hạn của parallel stream và chi phí phân chia công việc”** thuộc chương **Xử lý đồng thời** của module **DATA_ORIENTED_PROGRAMMING**. Trong ngữ cảnh đó:

- **Data-Oriented Programming (DOP)** giúp diễn đạt input, output, hợp đồng và phép xử lý mà không phụ thuộc trạng thái biến đổi ngầm.
- **Data-Oriented Design (DOD)** xem xét cách dữ liệu được chia, truy cập, bố trí trong bộ nhớ và truyền giữa các worker.
- **Parallel stream** là một cách thực thi tập phép biến đổi trên nhiều worker **khi ngữ nghĩa và workload cho phép**.

Mục tiêu không phải “càng nhiều luồng càng tốt”, mà là **giảm thời gian hoặc tăng thông lượng đo được mà vẫn giữ tính đúng và tài nguyên trong ngân sách**.

### 1.1. Bốn tình huống cần phân biệt

| Tình huống | Nút thắt khả dĩ | Hướng ưu tiên |
|---|---|---|
| Một triệu vector, mỗi vector cần phép tính số đáng kể | CPU-bound, độc lập | Parallelism theo chunk, layout tốt, có thể SIMD |
| Một triệu số, mỗi số chỉ cần cộng 1 | Memory bandwidth/loop overhead | Quét tuần tự, vectorization, giảm lượt đọc |
| 500 ID cần tra ở database | Network/DB round-trip, giới hạn kết nối | Batch query, index, projection, pool I/O có giới hạn |
| Một pipeline ghi 20.000 đơn hàng | Transaction, thứ tự và side effects | Ranh giới giao dịch/idempotency, queue/backpressure |

Cùng một số lượng phần tử không nói lên chi phí. **Mỗi phần tử làm gì và dùng tài nguyên nào** mới quyết định cách song song hóa.

## 2. Phân biệt concurrency, parallelism, async, batch và SIMD

### 2.1. Concurrency và parallelism

- **Concurrency (đồng thời):** tổ chức nhiều công việc có vòng đời chồng lấp, có thể luân phiên chạy trên một lõi.
- **Parallelism (song song):** nhiều phép xử lý thực sự tiến hành cùng lúc, thường dùng nhiều lõi hoặc đơn vị tính toán.
- **Asynchronous (bất đồng bộ):** caller không nhất thiết đợi tại chỗ tới khi tác vụ hoàn thành; không suy ra CPU đang thực thi nhiều phép toán song song.
- **Batch processing:** gom nhiều phần tử để giảm chi phí mỗi phần tử hoặc tận dụng bộ nhớ/I/O.
- **SIMD:** một lệnh xử lý nhiều lane dữ liệu trên đơn vị vector; khác với chạy nhiều task Java trên nhiều luồng.

```text
CPU multithreading:
  Core 0: [task A] [task C]
  Core 1: [task B] [task D]

SIMD trong một lõi:
  1 vector instruction: [lane0 lane1 lane2 lane3 ...]
```

Một kernel có thể dùng **SIMD bên trong mỗi task**, và nhiều task chạy trên nhiều lõi. Hai trục tối ưu này kết hợp được, nhưng cũng cùng chia sẻ **memory bandwidth, cache và giới hạn nhiệt/điện**.

### 2.2. Parallel stream của Java là gì?

Java Stream API mô tả một chuỗi phép xử lý dữ liệu như `filter`, `map`, `reduce`, `collect`. Khi stream ở chế độ **parallel**, implementation có thể phân chia dữ liệu và thực thi các phần việc trên nhiều thread.

```java
// Đường tuần tự.
long a = values.stream()
    .mapToLong(Long::longValue)
    .sum();

// Đường song song.
long b = values.parallelStream()
    .mapToLong(Long::longValue)
    .sum();
```

Điều đó **không biến pipeline thành API bất đồng bộ**. Lời gọi terminal operation như `sum()` thường **chỉ trả về sau khi phép xử lý hoàn thành** hoặc phát sinh lỗi. `parallel()` cũng không nghĩa “chắc chắn tạo một thread cho mỗi phần tử”.

Một Stream **không phải container để dùng lại tùy ý**: một instance stream đã thực thi terminal operation không được tái sử dụng cho terminal operation khác. Muốn so benchmark, phải tạo **stream mới** từ cùng một nguồn hợp lệ mỗi lượt.

### 2.3. JavaScript và TypeScript không có cùng mô hình

Trong JavaScript, `array.map(...)` thông thường là thao tác tuần tự ở tầng mã JavaScript. `Promise.all` có thể cho nhiều tác vụ I/O chồng lấp nhưng **không tự làm một phép tính CPU thuần chạy trên nhiều lõi**. Muốn CPU parallelism cần cơ chế worker phù hợp môi trường, với chi phí copy/transfer/chia sẻ dữ liệu và điều phối.

Bài sẽ dùng **Java parallel stream** làm ví dụ chính vì đây là API cụ thể; nguyên tắc phân việc, ownership và đo hiệu năng vẫn áp dụng cho batch worker ở những ngôn ngữ khác.

## 3. Stream song song vận hành như thế nào?

Một sơ đồ khái niệm:

```mermaid
flowchart TD
    A["Nguồn dữ liệu / Spliterator"] --> B["Chia thành các phân đoạn"]
    B --> C1["Task 1"]
    B --> C2["Task 2"]
    B --> C3["Task 3"]
    B --> C4["Task ..."]
    C1 --> D["Kết quả cục bộ"]
    C2 --> D
    C3 --> D
    C4 --> D
    D --> E["Hợp nhất / Collector combiner"]
    E --> F["Terminal result"]
```

Đây là **mô hình logic**, không phải cam kết runtime tạo đúng bốn task hay mỗi task có một thread riêng.

### 3.1. Spliterator: nguồn dữ liệu có thể chia việc hay không?

`Spliterator` có hai việc quan trọng:

1. Duyệt phần tử trong phạm vi nó sở hữu.
2. Cố gắng tách một phần phạm vi thành Spliterator khác bằng `trySplit()`.

Những nguồn như mảng hoặc danh sách có truy cập theo index thường dễ chia thành các đoạn gần cân bằng. Một nguồn phải đọc tuần tự qua nhiều node, iterator hay I/O có thể khó chia hơn hoặc phải **buffer/copy** để chia.

Một số đặc tính (`characteristics`) của Spliterator gồm:

| Đặc tính | Ý nghĩa liên quan đến parallelism |
|---|---|
| `SIZED` | Biết ước lượng kích thước chính xác trong những điều kiện được định nghĩa |
| `SUBSIZED` | Các Spliterator con có `SIZED` theo ràng buộc của API |
| `ORDERED` | Có encounter order xác định |
| `IMMUTABLE` | Nguồn không thay đổi cấu trúc trong khi duyệt theo hợp đồng |
| `CONCURRENT` | Thiết kế cho phép một số thay đổi đồng thời ở nguồn |
| `DISTINCT`, `SORTED` | Metadata có thể hỗ trợ một số tối ưu pipeline |

**Không nên suy** rằng `SIZED` hoặc `SUBSIZED` luôn làm pipeline nhanh: còn tùy các stage trung gian, độ cân bằng và chi phí từng phần tử. Và `CONCURRENT` **không đồng nghĩa mọi phép cập nhật hay kết quả stream đều có transaction nghiệp vụ**.

### 3.2. Thử chia một danh sách

```java
import java.util.List;
import java.util.Spliterator;
import java.util.stream.StreamSupport;

public class SplitDemo {
    public static void main(String[] args) {
        List<Integer> values =
            List.of(10, 20, 30, 40, 50, 60, 70, 80);

        Spliterator<Integer> suffix = values.spliterator();
        Spliterator<Integer> prefix = suffix.trySplit();

        if (prefix != null) {
            List<Integer> left =
                StreamSupport.stream(prefix, false).toList();
            List<Integer> right =
                StreamSupport.stream(suffix, false).toList();

            System.out.println(left);
            System.out.println(right);
        }
    }
}
```

Với Spliterator của một danh sách có encounter order, phần được tách là **prefix** theo giao ước của `trySplit` đối với Spliterator có thứ tự. **Kích thước mỗi nửa không cần cố định** trong mọi implementation; đừng viết test yêu cầu luôn chia 4–4 trên mọi nguồn.

Sau khi `trySplit`, Spliterator ban đầu còn quản lý **phần chưa tách**. Không thể lấy cả hai rồi mặc định mỗi bên vẫn đại diện cho toàn bộ danh sách.

### 3.3. Fork/Join và work stealing

Nhiều pipeline parallel stream thông dụng sử dụng cơ chế Fork/Join để xử lý các nhiệm vụ phân chia. Worker có thể **lấy việc từ hàng đợi khác** khi hết việc của mình (*work stealing*).

Lợi ích: khi thời gian mỗi phần việc không đều, worker rảnh có thể lấy thêm việc, cải thiện cân bằng tải.

Chi phí/rủi ro:

- Tạo, chia, quản lý và hoàn tất các task.
- Đồng bộ hóa khi worker tranh giành công việc.
- Mất tính cục bộ khi task/data di chuyển giữa worker và cache.
- Khó dự đoán chính xác thứ tự thực thi.
- Tranh chấp nếu nhiều tác vụ khác cùng sử dụng tài nguyên thread pool.

Thông thường parallel stream sử dụng **common ForkJoinPool** và có thể có sự tham gia của thread gọi. Không nên dựa vào một con số thread bất biến hoặc giả định `parallelStream()` luôn được cô lập khỏi workload khác. Cơ chế thực thi có thể chịu ảnh hưởng runtime, call context và cấu hình.

## 4. Mô hình chi phí: công việc hữu ích không phải tổng chi phí

Gọi:

- \(N\): số phần tử.
- \(c\): thời gian tính hữu ích trung bình mỗi phần tử trong mô hình đơn giản.
- \(P\): số worker thực sự có thể tiến hành cùng lúc.
- \(T_s\): chi phí chia dữ liệu và chuẩn bị.
- \(T_q\): chi phí lên lịch, queue, work stealing và phối hợp.
- \(T_m\): chi phí hợp nhất các kết quả cục bộ.
- \(T_x\): phần chi phí phát sinh từ contention/cache/memory/GC.

Mô hình xấp xỉ:

\[
T_{\mathrm{seq}} \approx Nc.
\]

\[
T_{\mathrm{parallel}}
\approx T_s+T_q+\frac{Nc}{P_{\mathrm{eff}}}+T_m+T_x.
\]

Trong đó \(P_{\mathrm{eff}}\le P\) phản ánh mức cân bằng, khả năng tính song song và các bottleneck. Đây là **mô hình tư duy**, không phải công thức dự báo thời gian chính xác cho mọi runtime; các thành phần có thể chồng lấp và thay đổi theo workload.

**Điều kiện để có lợi** (với giả định mô hình gần đúng):

\[
Nc-\frac{Nc}{P_{\mathrm{eff}}}
> T_s+T_q+T_m+T_x.
\]

Nghĩa là **thời gian tính toán tiết kiệm được phải lớn hơn overhead do song song hóa**.

### 4.1. Ví dụ bằng số giả định, không phải benchmark

Giả sử mỗi phần tử cần khoảng 50 ns công việc CPU, và tổng overhead song song cố định khoảng 1 ms, với hiệu dụng bốn worker:

| \(N\) | Tuần tự giả định | Song song giả định | Nhận xét |
|---:|---:|---:|---|
| 1.000 | 0,05 ms | 1,0125 ms | Overhead lấn át |
| 10.000 | 0,5 ms | 1,125 ms | Song song chậm hơn |
| 100.000 | 5 ms | 2,25 ms | Có thể có lợi |
| 1.000.000 | 50 ms | 13,5 ms | Mô hình lý tưởng có lợi rõ |

Các giá trị **chỉ để minh họa bất đẳng thức**. Bộ nhớ, GC, tập dữ liệu và overhead thực **không cố định 1 ms** khi N thay đổi; không nên trích bảng này như số đo Java trên một CPU cụ thể.

### 4.2. Granularity: kích thước phần việc

**Granularity (độ hạt)** là lượng công việc một task đảm nhiệm.

- Task **quá nhỏ**: nhiều lần split/schedule/merge, overhead tăng.
- Task **quá lớn**: có thể ít task hơn số lõi, mất cân bằng tải và ít cơ hội work stealing.
- Task vừa: đủ phép tính để amortize overhead, nhưng có đủ phân đoạn để cân bằng.

Không có kích thước chunk “1024 phần tử” luôn đúng. Với mỗi phần tử tốn microsecond CPU, 1024 phần tử có thể đủ việc. Với mỗi phần tử chỉ thực hiện một phép cộng, cùng chunk đó rất nhẹ.

### 4.3. Chọn số worker không đơn giản bằng số lõi

Số logical processors mà runtime báo không bằng tốc độ tăng tuyến tính:

- Hyper-threading/SMT chia sẻ tài nguyên trong lõi.
- Nhiều CPU core có cache và bộ điều khiển memory chung.
- Container có thể bị giới hạn CPU quota, cgroup hoặc OS scheduling.
- Ứng dụng có những workload khác đang chạy.
- Giới hạn băng thông DRAM có thể đạt trước khi dùng hết lõi.
- Một số phép toán bị ràng buộc bởi phụ thuộc dữ liệu, lock hoặc I/O.

Đừng áp `parallel()` theo “máy có 32 CPU” mà không đo với **tải đồng thời thực**.

## 5. Định luật Amdahl: trần tăng tốc khi chỉ một phần được song song hóa

Giả sử tỷ lệ \(f\) của thời gian tuần tự có thể được tăng tốc bằng \(P\) worker, còn phần \(1-f\) không thể:

\[
S(P)=\frac{1}{(1-f)+f/P}.
\]

Nếu \(f=0{,}8\) và \(P=8\):

\[
S(8)=\frac{1}{0{,}2+0{,}8/8}
=\frac{1}{0{,}3}\approx3{,}33.
\]

Ngay cả mô hình lý tưởng cũng **không đạt tăng tốc 8 lần** vì còn 20% không song song hóa. Trong thực tế, chia task/merge và tranh chấp bộ nhớ có thể khiến tốc độ thấp hơn.

### 5.1. Speedup và efficiency

Hai chỉ số:

\[
\operatorname{Speedup}(P)
=\frac{T_1}{T_P},
\qquad
\operatorname{Efficiency}(P)
=\frac{\operatorname{Speedup}(P)}{P}.
\]

Với speedup 3,33 trên 8 worker, efficiency khoảng \(0{,}416\), tức **41,6%** theo cách định nghĩa này.

Đó không phải “CPU utilization 41,6%”. Efficiency là một đại lượng tương đối của **tốc độ tăng theo P**, không trực tiếp đo phần trăm CPU bận.

### 5.2. Chạy song song không cứu được thuật toán lãng phí

Nếu một truy vấn chỉ cần 10 ID nhưng dùng `parallelStream()` quét một triệu record, bạn vẫn xử lý rất nhiều phần tử không liên quan. **Tìm thuật toán/index đọc đúng dữ liệu trước**, sau đó mới cân nhắc song song hóa phần bắt buộc.

Nếu bạn cần tính tổng **toàn bộ** dữ liệu, tuần tự hoặc song song đều có thể phải đọc tất cả phần tử. Lúc đó bố cục mảng, SIMD, locality và băng thông nhớ có thể quan trọng hơn số task.

## 6. Stream nguồn nào dễ phân chia, nguồn nào khó?

| Nguồn | Đặc tính thường gặp | Hướng cân nhắc |
|---|---|---|
| `int[]`, `long[]`, primitive range | Kích thước rõ, truy cập liên tục | Dễ chia thành range; ít boxing |
| `ArrayList` | Truy cập index, Spliterator chia được | Thường là baseline hợp lý |
| `LinkedList` | Node phân tán, duyệt con trỏ | Chia có thể phải gom/buffer; locality kém hơn |
| `HashSet` | Membership và thứ tự không ổn định | Song song được tùy nguồn nhưng locality/ordering khác |
| `TreeSet` | Thứ tự sắp xếp, node tree | Có thể khó chia cân hơn mảng |
| `Stream.iterate(...)` với giới hạn | Nguồn được tạo theo chuỗi | Tùy cách sinh/split; không suy từ cú pháp |
| `Files.lines(...)` | File I/O và decoder, resource | Phải đóng stream; thường không chọn parallel CPU theo cảm tính |
| `BufferedReader.lines()` | Đọc tuần tự trên nguồn I/O | Khó đạt song song CPU thực bằng chính nguồn này |
| Dữ liệu từ DB/HTTP | Network, connection/transaction | Batch/projection/worker I/O có giới hạn |

Bảng cho **xu hướng**, không hứa cách Spliterator của mọi thư viện/version hoạt động giống nhau. Kiểm tra **nguồn thật, kích thước, characteristics và bằng chứng profiler**.

### 6.1. Boxing làm chi phí khác nhau

`List<Integer>.parallelStream()` phải xử lý object `Integer`. Với phép toán số nặng, có thể dùng primitive stream:

```java
long total = java.util.stream.IntStream
    .range(0, values.length)
    .parallel()
    .mapToLong(i -> (long) values[i] * values[i])
    .sum();
```

`mapToLong` giúp tránh boxing cho giá trị trung gian của phép tính số. Tuy vậy `IntStream.range(0,N)` không tự chứng minh CPU SIMD, và `sum()` trên `long` vẫn có thể overflow nếu miền dữ liệu quá lớn.

### 6.2. Stateful stages tạo hàng rào phối hợp

Các thao tác như `sorted()`, `distinct()`, `limit()`, `skip()` và một số cách bảo toàn thứ tự có thể khiến pipeline phải buffer, sắp xếp hoặc phối hợp giữa các phần việc.

Ví dụ:

```java
List<String> result = names.parallelStream()
    .distinct()
    .sorted()
    .toList();
```

Dữ liệu có thể được xử lý bằng nhiều task, nhưng `distinct` và `sorted` không phải phép biến đổi độc lập đơn giản trên từng phần tử. Muốn tạo đúng kết quả, runtime cần giải quyết **trùng khóa, thứ tự và hợp nhất**. Có thể nhanh, chậm hoặc tốn RAM hơn tùy workload.

**Đặc biệt:** `limit(100)` trên một stream có encounter order thường phải bảo đảm chọn **đúng 100 phần tử đầu tiên** theo ngữ nghĩa. Việc này có thể hạn chế khả năng chia việc hiệu quả; đừng dùng `unordered()` để “tăng tốc” nếu chọn đúng prefix là hợp đồng nghiệp vụ.

## 7. Điều kiện đúng của pipeline: tính độc lập, stateless và non-interference

Java Stream API hoạt động đáng tin cậy nhất khi các hàm người dùng truyền vào các stage là:

- **Stateless:** không phụ thuộc trạng thái thay đổi ngầm qua mỗi phần tử.
- **Non-interfering:** không sửa chính nguồn đang được stream duyệt.
- **Side-effect free** nếu có thể: cùng input cho cùng kết quả, không tác động ngoài.

Đây là chỗ nguyên tắc DOP về **dữ liệu tường minh và phép xử lý thuần** đặc biệt hữu ích.

### 7.1. Ví dụ sai: ghi chung vào ArrayList

```java
List<Integer> output = new ArrayList<>();

values.parallelStream()
    .map(v -> v * 2)
    .forEach(output::add); // KHÔNG AN TOÀN: ArrayList mutable dùng chung.
```

Các worker có thể cùng sửa `size` và vùng chứa của `ArrayList` không có đồng bộ. Hậu quả có thể là **lost updates, sai dữ liệu, exception hoặc hành vi không xác định bởi hợp đồng thread-safety**. Một vài lần chạy đúng không chứng minh code an toàn.

### 7.2. Cách đúng: dùng terminal collector phù hợp

```java
List<Integer> output = values.parallelStream()
    .map(v -> v * 2)
    .toList();
```

`toList()` là terminal operation của Stream ở các bản Java hiện đại. Nó quản lý việc tập hợp kết quả theo cơ chế của Stream, không yêu cầu caller dùng một `ArrayList` mutable chung.

**Không suy rằng danh sách trả về là bản clone sâu** của object: nếu stream chứa object mutable, chính object vẫn có thể bị sửa qua alias.

### 7.3. Synchronized collection không tự làm thuật toán tốt

Một số người thay `ArrayList` bằng một collection đồng bộ:

```java
List<Integer> output =
    java.util.Collections.synchronizedList(new ArrayList<>());
```

Điều này có thể tránh một loại data race khi gọi `add` phù hợp, nhưng tất cả worker vẫn có thể phải tranh cùng lock. **Thứ tự chèn cũng không bảo đảm là encounter order**, vì worker hoàn tất không theo thứ tự input.

Nếu kết quả chỉ là một tập giá trị, nên dùng collector có hợp đồng đúng. Nếu thứ tự quan trọng, mô tả rõ thứ tự output cần và dùng API/thuật toán đáp ứng.

### 7.4. Không sửa nguồn trong lúc duyệt

```java
// Không được làm:
items.parallelStream()
    .filter(item -> shouldDelete(item))
    .forEach(items::remove);
```

Mã vừa duyệt vừa sửa cấu trúc nguồn. Tùy collection và cách triển khai, có thể gây exception, bỏ sót hoặc kết quả khó lường. Thay bằng:

1. Tạo danh sách/tập ID cần xóa trên snapshot ổn định.
2. Kết thúc vòng duyệt.
3. Áp dụng command dưới quyền sở hữu/transaction phù hợp.

Đây chính là tư duy **đánh dấu rồi dọn dẹp** trong xử lý theo lô và deferred commands trong ECS.

## 8. Bài toán then chốt: reduction phải có phép gộp hợp lệ

Parallel stream chia đầu vào, tính **kết quả cục bộ**, rồi dùng phép **combine** để gộp. Nếu phép gộp không đúng đại số, kết quả có thể phụ thuộc cách chia hoặc thứ tự task hoàn tất.

### 8.1. Điều kiện với `reduce(identity, accumulator)`

Giả sử dùng phép toán \(\oplus\) và phần tử đơn vị \(e\):

\[
e\oplus x=x,\qquad x\oplus e=x.
\]

Cần tính **kết hợp** (*associativity*):

\[
(a\oplus b)\oplus c
=a\oplus(b\oplus c).
\]

Với collector/reduce nhiều đối số còn cần **compatibility** giữa accumulator và combiner theo contract của Stream API.

Ví dụ `long` addition theo số học modulo 64-bit của Java là kết hợp, nhưng nếu miền nghiệp vụ yêu cầu **không overflow** thì phải kiểm tra/thiết kế riêng. Với số thực, phép cộng có **sai số làm tròn** nên không kết hợp tuyệt đối.

### 8.2. Phản ví dụ: dùng phép trừ để reduce

```java
int result = numbers.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

Đây là lựa chọn không hợp lệ nếu bạn cần một kết quả độc lập cách chia task: phép trừ không kết hợp; và `0` không phải phần tử đơn vị hai phía cho phép trừ. Một số phân hoạch có thể cho kết quả khác với vòng tuần tự.

### 8.3. Ví dụ tổng tiền có miền số rõ

Để tránh sai số float trong ví dụ tính tiền, biểu diễn số tiền bằng **số nguyên đơn vị cent** và xác định rằng **tổng không vượt miền `long`**.

```java
import java.util.List;
import java.util.Objects;

public final class OrderTotals {
    public record OrderLine(
        String sku,
        long unitPriceCents,
        int quantity
    ) {
        public OrderLine {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank() ||
                unitPriceCents < 0 ||
                quantity < 0) {
                throw new IllegalArgumentException(
                    "Dòng đơn hàng không hợp lệ"
                );
            }
        }
    }

    public static long lineTotal(OrderLine line) {
        return Math.multiplyExact(
            line.unitPriceCents(),
            (long) line.quantity()
        );
    }

    public static long sequentialTotal(List<OrderLine> lines) {
        Objects.requireNonNull(lines);
        return lines.stream()
            .mapToLong(OrderTotals::lineTotal)
            .reduce(0L, Math::addExact);
    }

    public static long parallelTotal(List<OrderLine> lines) {
        Objects.requireNonNull(lines);
        return lines.parallelStream()
            .mapToLong(OrderTotals::lineTotal)
            .reduce(0L, Math::addExact);
    }

    public static void main(String[] args) {
        List<OrderLine> lines = List.of(
            new OrderLine("SKU-A", 12_500, 2),
            new OrderLine("SKU-B", 7_500, 1),
            new OrderLine("SKU-C", 2_500, 2)
        );

        System.out.println(sequentialTotal(lines)); // 37500
        System.out.println(parallelTotal(lines));   // 37500
    }
}
```

**Tại sao ví dụ này có kết quả đúng?**

- `OrderLine` chỉ chứa dữ liệu của mỗi dòng; `String` immutable và record field được kiểm tra.
- Mỗi phép tính dòng độc lập, không ghi shared state.
- `Math.multiplyExact` và `Math.addExact` báo lỗi nếu phép toán vượt miền `long` thay vì âm thầm làm tròn hoặc overflow.
- Các số tiền đều **không âm**; nếu **tổng hợp lệ nằm trong miền long**, mọi tổng con không âm cũng không vượt tổng toàn cục. Vì vậy tính theo cây reduce không tạo overflow trung gian khi tổng hợp lệ.
- Mọi kết quả được tạo từ đúng các dòng input, không có side effect.

**Giới hạn:** trong code, `List<OrderLine>` phải được **giữ ổn định khi stream chạy**. Nếu caller đưa một `ArrayList` và thread khác sửa trong lúc đang duyệt, record immutable không bảo vệ sự ổn định của collection. Có thể tạo snapshot bằng `List.copyOf` ở ranh giới trước khi xử lý, với điều kiện không có mutation chen vào trong khi copy.

Nếu miền nghiệp vụ cho phép **số âm, hoàn tiền, hạch toán đảo bút toán**, lập luận “mọi tổng con không vượt tổng” không còn đúng. Cần thiết kế miền số, policy overflow và phép gộp tương ứng; không tùy tiện tái sử dụng giả định.

### 8.4. Tổng số thực có thể khác nhau

```java
double total = measurements.parallelStream()
    .mapToDouble(Measurement::value)
    .sum();
```

Một phép cộng floating-point có thể được thực hiện theo **cây tổng hợp** thay vì thứ tự tuyến tính. Kết quả có thể khác ở chữ số cuối so với một phiên bản tuần tự. Đặc tả `DoubleStream.sum()` cũng không hứa một thuật toán tích lũy duy nhất cho mọi triển khai.

Nếu cần **bitwise determinism** cho replay, audit hoặc scientific validation, phải xác định:

- Thứ tự reduce được kiểm soát.
- Kiểu số và precision.
- Chính sách NaN/Infinity/signed zero.
- Có dùng FMA hoặc phép tối ưu số học làm đổi rounding không.
- Dung sai được chấp nhận hay yêu cầu kết quả y hệt từng bit.

Không coi “hàm map thuần” là đủ để mọi kiểu reduction có kết quả bitwise cố định.

## 9. Collector: container cục bộ và phép hợp nhất

Một collector có thể tích lũy nhiều giá trị vào kết quả tổng hợp. Hợp đồng quan trọng là **phép combine đúng** và container dùng đúng cách; không dùng một đối tượng mutable chung rồi hy vọng Stream tự đồng bộ.

### 9.1. Ví dụ thống kê count và total

Đoạn code sau có thể đặt **bên trong lớp `OrderTotals`** của mục 8 nếu thêm các thành phần sau:

```java
public record Summary(long lineCount, long totalCents) {}

private static final class Acc {
    long lineCount;
    long totalCents;

    void add(OrderLine line) {
        lineCount = Math.addExact(lineCount, 1L);
        totalCents = Math.addExact(
            totalCents,
            OrderTotals.lineTotal(line)
        );
    }

    void combine(Acc other) {
        lineCount = Math.addExact(lineCount, other.lineCount);
        totalCents = Math.addExact(
            totalCents,
            other.totalCents
        );
    }
}

public static Summary summarizeParallel(
    List<OrderLine> lines
) {
    Acc accumulator = lines.parallelStream().collect(
        Acc::new,
        Acc::add,
        Acc::combine
    );

    return new Summary(
        accumulator.lineCount,
        accumulator.totalCents
    );
}
```

`collect` sử dụng các accumulator/combiner theo hợp đồng của Stream; ta **không tạo một `Acc` singleton toàn cục** mà nhiều worker cùng sửa. Kết quả mutable cuối được chuyển thành record immutable `Summary` trước khi trả API.

**Không mở rộng kết luận** thành “mỗi thread luôn có đúng một accumulator”: framework có thể tạo nhiều container theo task/partition. Điều bảo đảm cần là **các container và phép hợp nhất đáp ứng contract**.

### 9.2. Một lỗi collector hay gặp

```java
// Phản ví dụ, không dùng trong sản phẩm.
List<String> shared = new ArrayList<>();

var result = values.parallelStream().collect(
    () -> shared,      // Mọi task có thể nhận CÙNG container!
    List::add,
    List::addAll
);
```

Supplier phải cung cấp container mới theo contract; trả cùng một `shared` phá giả định tách trạng thái cục bộ, gây race và có thể hợp nhất một collection với chính nó. **Đừng tối ưu allocation bằng cách chia sẻ mutable accumulator không có giao thức.**

### 9.3. Khi nào cần Concurrent Collector?

Một số collector chuyên biệt có `CONCURRENT` và cơ chế accumulation phù hợp, cho phép nhiều task đóng góp vào container dùng chung theo hợp đồng. Điều đó thường liên quan tới **sự đánh đổi contention và thứ tự**.

Ví dụ `Collectors.groupingByConcurrent(...)` có thể phù hợp khi gom nhóm một tập lớn không cần encounter order theo cùng cách với collector có thứ tự. Nhưng không mặc nhiên nhanh hơn `groupingBy`: mức lệch phân bố khóa, số nhóm, contention và chi phí combine quyết định kết quả.

Nếu hầu hết phần tử đi vào **một khóa duy nhất**, nhiều worker có thể tranh cùng một bucket/accumulator; song song hóa có thể không giúp nhiều.

## 10. Thứ tự kết quả: encounter order khác thứ tự thực thi

Một nguồn như `List` có encounter order xác định. Trong parallel stream, **thứ tự task chạy** có thể khác thứ tự phần tử trong danh sách.

### 10.1. `forEach` và `forEachOrdered`

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

// Thứ tự in không được bảo đảm theo encounter order.
values.parallelStream().forEach(System.out::println);

// Yêu cầu áp dụng action theo encounter order.
values.parallelStream().forEachOrdered(System.out::println);
```

`forEachOrdered` có thể yêu cầu **đồng bộ/đợi** để bảo đảm thứ tự. Vì vậy khi action là một side effect I/O rất nhỏ, lời gọi parallel có thể chỉ thêm overhead.

Nếu tác vụ cần **thứ tự kết quả** nhưng phép biến đổi thuần độc lập, hãy cân nhắc `map(...).toList()` trên nguồn có encounter order, thay vì ghi vào một `ArrayList` chung từ `forEach`.

### 10.2. `findFirst` và `findAny`

`findFirst` bảo vệ ngữ nghĩa “phần tử đầu tiên theo encounter order”. `findAny` có thể trả một phần tử thỏa điều kiện **bất kỳ**, tạo tự do tối ưu hơn khi không cần thứ tự.

Nếu hợp đồng nghiệp vụ là “quy tắc ưu tiên cao nhất được xét trước”, **không thể thay `findFirst` bằng `findAny` chỉ để tăng tốc**.

### 10.3. `unordered()` chỉ hợp lệ khi nghiệp vụ cho phép

`unordered()` là một gợi ý để pipeline không cần bảo toàn encounter order ở các bước phù hợp. Nó không có nghĩa “đảo ngẫu nhiên tất cả phần tử” và cũng không bảo đảm tăng tốc.

Không áp dụng cho:

- Event stream cần thứ tự thời gian.
- Command phải thay đổi state theo thứ tự.
- Top-k mà cần tie-break xác định.
- Lựa chọn lỗi đầu tiên trong batch.
- Hạch toán có thứ tự thao tác.

### 10.4. Side effect làm tối ưu khó chứng minh

Không nên đặt hành vi bắt buộc vào `peek` chỉ để log/ghi DB, bởi pipeline có thể được tối ưu dựa trên terminal operation và không phải mọi stage có side effect sẽ được thực thi theo cách người viết mong đợi trong mọi ngữ cảnh.

**Thiết kế an toàn hơn:** stream tạo **danh sách quyết định/command** thuần, sau đó một tầng application áp dụng side effect theo thứ tự, transaction và idempotency phù hợp.

## 11. Parallel stream không thay thế transaction và ownership

Trong hệ thống cần cập nhật trạng thái, tác vụ có thể **độc lập về dữ liệu đọc** nhưng **không độc lập về tác động ghi**.

Ví dụ xử lý kho hàng:

```text
Order A: trừ 3 sản phẩm SKU-1
Order B: trừ 2 sản phẩm SKU-1

Cùng đọc stock = 4.

Nếu cả hai tự tính stock mới và ghi độc lập:
  A ghi 1
  B ghi 2

Tổng 5 đã bị trừ khỏi kho 4, nhưng database có thể
chỉ giữ một kết quả sai do lost update.
```

Song song hóa dòng đơn hàng bằng `parallelStream().forEach(order -> updateStock(order))` **không giải quyết** atomicity, isolation, retry hay idempotency. Có thể làm race xảy ra thường xuyên hơn.

### 11.1. Mô hình đề xuất: đọc, tính, commit

```mermaid
flowchart TD
    A["Input immutable snapshot"] --> B["Validate contract"]
    B --> C["Pure computation per partition"]
    C --> D["Merge decisions/results"]
    D --> E["Validate invariants and version"]
    E --> F["Commit via transaction/owner"]
    F --> G["Publish events/output"]
```

Bước 3 có thể song song hóa nếu các phép tính độc lập. Bước 5–6 có thể cần **giao dịch**, version/CAS hoặc một owner duy nhất. Không gọi toàn bộ luồng là “thread-safe” chỉ vì giai đoạn map thuần.

### 11.2. Một snapshot dữ liệu phải ổn định

`Collections.unmodifiableList(original)` chỉ tạo một **view không cho sửa qua view**, không đảm bảo `original` không bị thread khác sửa. Cần một snapshot phù hợp:

```java
List<OrderTotals.OrderLine> snapshot =
    List.copyOf(input);
```

Với record immutable có các trường nguyên thủy và String, đây là bản snapshot membership/tham chiếu an toàn hơn **nếu việc copy xảy ra khi input không bị mutate đồng thời**. Với record chứa mảng/object mutable, copy list chưa đóng băng được payload sâu.

### 11.3. Không được chia sẻ mutable buffer bừa bãi

Nếu nhiều task ghi vào các dải không chồng lấp của một mảng, điều đó **có thể hợp lệ** khi:

- Mỗi phần tử có writer duy nhất trong cả pha xử lý.
- Reader không đòi snapshot cũ trong lúc writer ghi.
- Không có alias tới phần tử chưa hoàn tất.
- Đã có **happens-before/synchronization** trước khi kết quả được dùng.
- Không có side effect ngoại vi trong vùng chưa commit.

Phép xử lý kiểu này có thể hiệu quả hơn Collector cho output dense lớn, nhưng cần kỷ luật ownership; bản thân Stream API không làm mọi kiểu mutation an toàn.

## 12. Băng thông bộ nhớ: nhiều lõi không nhân đôi DRAM

Một vòng quét dữ liệu có thể có **arithmetic intensity thấp**: rất ít phép toán trên mỗi byte đọc/ghi.

Ví dụ cộng hai mảng float64 và ghi mảng thứ ba:

```text
Mỗi phần tử:
  read  a[i]: 8 bytes
  read  b[i]: 8 bytes
  write c[i]: 8 bytes

Ít nhất khoảng 24 bytes payload hữu ích / phép cộng,
chưa tính write-allocate, cache-line effects, metadata.
```

Nếu CPU đã dùng gần hết bandwidth RAM khi một vài worker chạy, thêm worker có thể:

- Không tăng throughput.
- Tăng memory stalls và tranh tài nguyên cache.
- Làm p99 của tác vụ khác xấu hơn.
- Làm tăng áp lực điện, nhiệt và frequency.

Ở đây bố trí dữ liệu **liên tục, SoA, projection và giảm số lượt quét** có thể tốt hơn tăng số thread.

### 12.1. Data-Oriented Design: tối ưu byte trước worker

Một record có 30 trường nhưng phép tính chỉ cần 2 trường. Nếu các worker liên tục đi qua object graph và các trường lạnh, chi phí đọc có thể cao hơn phần tính.

Trước khi dùng parallel stream:

1. Chỉ lấy trường cần từ storage/database.
2. Biến thành một representation phù hợp nếu chi phí chuyển đổi được amortize.
3. Duyệt tuyến tính để tận dụng cache/prefetch.
4. Gộp các phép xử lý tương thích nhằm giảm số lượt quét.
5. Đo xem CPU thực sự compute-bound hay memory-bound.
6. Song song hóa sau khi biết bottleneck.

Nếu dữ liệu là hàng triệu giá trị số, primitive array hoặc typed buffer trong các môi trường liên quan có thể tránh phần lớn object/boxing overhead.

### 12.2. False sharing

Hai worker có thể ghi **hai biến khác nhau** nhưng nằm trên cùng cache line, gây traffic coherence gọi là **false sharing**. Ví dụ mỗi worker tăng một counter nằm sát counter của worker khác.

Giải pháp có thể gồm:

- Dùng kết quả cục bộ, hợp nhất khi hoàn thành.
- Phân vùng ghi theo dải lớn thay vì các vị trí xen kẽ.
- Padding/alignment có chủ đích khi profiler xác nhận.
- Tránh cập nhật cùng biến global ở mỗi phần tử.

Không tự thêm padding tràn lan: nó tăng memory footprint và có thể làm giảm locality của workload khác.

### 12.3. NUMA và cache affinity

Trên server có nhiều miền NUMA, bộ nhớ nằm gần lõi thực thi có thể có latency/bandwidth tốt hơn. Work stealing có thể đưa task sang worker khác, làm thay đổi đường truy cập bộ nhớ.

Java parallel stream không phải API cho phép bạn **chỉ định chính xác CPU core/NUMA node của từng phần tử**. Nếu workload cần affinity nghiêm ngặt, có thể cần kiến trúc phân vùng và công cụ điều phối khác. Chỉ đi sâu vào NUMA khi số đo trên môi trường mục tiêu chứng minh nó đáng quan tâm.

## 13. Mất cân bằng tải: cùng số phần tử chưa chắc cùng thời gian

Giả sử mỗi record cần một số bước xử lý khác nhau:

```text
Partition 1: 1000 record nhẹ  ->  2 ms
Partition 2: 1000 record nhẹ  ->  2 ms
Partition 3: 1000 record nặng -> 80 ms
Partition 4: 1000 record nhẹ  ->  2 ms

Tổng thời gian bị chi phối bởi partition 3
nếu không chia được công việc nặng thành phần nhỏ hơn.
```

Chia đều theo **số phần tử** không đồng nghĩa chia đều theo **chi phí**. Fork/Join và work stealing giúp khi task còn có thể tách được, nhưng không thể “ăn cắp một nửa” của một phép tính đơn khối kéo dài 80 ms nếu nó không có điểm chia.

### 13.1. Kỹ thuật cân bằng tải

- Chia đầu vào thành nhiều chunk hơn số worker, với kích thước đủ lớn để không quá overhead.
- Nếu biết độ nặng từ metadata, ước lượng công việc để phân vùng hợp lý.
- Dùng work queue có giới hạn và worker độc lập khi cần kiểm soát backpressure.
- Tách một số record rất lớn thành subtask nếu thuật toán cho phép.
- Đo tail latency từng partition thay vì chỉ tổng CPU.

**Không** sắp lại phần tử theo “độ nặng” nếu thứ tự input có ý nghĩa nghiệp vụ, trừ khi kết quả được khôi phục đúng và side effect không thay đổi.

### 13.2. Chunk quá nhỏ và chunk quá lớn

Gọi mỗi chunk có \(G\) phần tử. Trong một mô hình đơn giản, số task khoảng \(\lceil N/G\rceil\).

- \(G\) nhỏ → scheduler/queue overhead lớn.
- \(G\) lớn → ít cơ hội cân bằng khi phần tử có chi phí lệch.
- \(G\) vừa → giảm overhead, vẫn có nhiều task để work stealing.

Không có giá trị \(G\) phổ quát. Nó phụ thuộc \(c\), cache, số worker, thời gian xử lý biến thiên và tài nguyên dùng chung.

## 14. Ví dụ Java: phân vùng range tường minh khi cần kiểm soát chunk

Parallel stream thuận tiện, nhưng một số pipeline cần chỉ rõ dải xử lý hoặc giữ kết quả theo vị trí. Với mảng số, có thể tạo **range tasks** rồi đặt kết quả vào slot độc lập.

Ví dụ dưới đây minh họa **chạy song song bằng `ExecutorService`**, không phải yêu cầu mọi trường hợp phải thay parallel stream. Giả định chạy trong Java có hỗ trợ `AutoCloseable` cho executor hoặc có thể thay bằng `try/finally` và `shutdown()` trong những phiên bản khác; để tương thích rộng, ví dụ dùng `finally`.

### 14.1. Phân hoạch mảng theo dải, không chồng lấp

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class ChunkedSquares {
    public static long[] compute(
        int[] input,
        int chunkSize,
        int workers
    ) throws Exception {
        if (input == null ||
            chunkSize <= 0 ||
            workers <= 0) {
            throw new IllegalArgumentException(
                "Input/chunkSize/workers không hợp lệ"
            );
        }

        final long[] output = new long[input.length];
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Callable<Void>> tasks = new ArrayList<>();

            for (int start = 0; start < input.length; ) {
                final int from = start;
                final int span = Math.min(
                    chunkSize,
                    input.length - start
                );
                final int to = from + span;

                tasks.add(() -> {
                    for (int i = from; i < to; i++) {
                        output[i] = (long) input[i] * input[i];
                    }
                    return null;
                });
                start = to;
            }

            List<Future<Void>> futures = pool.invokeAll(tasks);

            // get() xác nhận completion, nhận exception,
            // và thiết lập visibility của kết quả theo
            // hợp đồng Future.
            for (Future<Void> future : futures) {
                future.get();
            }

            return output;
        } finally {
            pool.shutdown();
        }
    }
}
```

**Điểm được minh họa:**

- `output[i]` chỉ có một task sở hữu mỗi `i`.
- `(long) input[i] * input[i]` tránh phép nhân `int` bị overflow trước khi chuyển sang `long`.
- Các dải không chồng lấp và được tạo theo thứ tự.
- `Future.get()` đợi task và đưa exception về phía caller; đọc output sau `get()` có căn cứ visibility.
- Output giữ index như input, không phụ thuộc thứ tự task hoàn thành.

**Lưu ý về ví dụ:** vòng lặp đã tính `span = min(chunkSize, input.length - start)` rồi `to = start + span`, nên `to` không vượt độ dài input và không phải tính `start + chunkSize` có nguy cơ overflow. Tuy nhiên một implementation production vẫn phải giới hạn số task, số worker, bộ nhớ cấp phát và kích thước batch trước khi chấp nhận đầu vào cực lớn.

### 14.2. Bản thay thế tránh cộng chỉ số vượt miền

Mẫu lập kế hoạch chunk an toàn hơn:

```java
for (int from = 0; from < input.length; ) {
    int span = Math.min(
        chunkSize,
        input.length - from
    );
    int to = from + span;

    // Tạo task đọc [from, to).
    from = to;
}
```

Vì `span <= input.length - from`, `to <= input.length`; không vượt phạm vi mảng.

### 14.3. Những giới hạn còn lại

- Một task được tạo cho mỗi chunk; số chunk quá lớn gây overhead và memory queue.
- `invokeAll` trên toàn bộ danh sách tạo task trước, không áp dụng **backpressure streaming**.
- `Future.get()` có thể phát lỗi sau khi task khác đã ghi vào output.
- Không nên coi output có tính **all-or-nothing** khi một task thất bại: mảng có thể đã được ghi một phần.
- `shutdown()` không tự bảo đảm mọi tác vụ lỗi đã được khôi phục theo nghiệp vụ; phải có chính sách fail/retry/cancel và commit.
- Giao diện ném `Exception` trong ví dụ nhằm dễ học, không phải hợp đồng lỗi production.

### 14.4. Muốn all-or-nothing cần tầng công bố riêng

Thay vì ghi thẳng vào trạng thái đang phục vụ reader, hãy:

1. Ghi vào một **buffer chưa công bố**.
2. Kiểm tra tất cả `Future` đều thành công.
3. Xác minh output và invariants.
4. Công bố tham chiếu/snapshot mới trong một owner hoặc transaction thích hợp.

Nếu có I/O hoặc nhiều process, việc công bố RAM **không tương đương giao dịch database**.

## 15. Khi nào parallel stream hợp lý hơn ExecutorService?

| Tiêu chí | Parallel stream | ExecutorService/chunk tasks |
|---|---|---|
| Biến đổi độc lập, đầu vào dễ chia | API ngắn gọn, có thể phù hợp | Cần viết nhiều code hơn |
| Điều khiển số worker/chunk rất cụ thể | Không phải mục tiêu API chính | Có thể cấu hình rõ |
| Cần priority/deadline/cancellation theo job | Khó kiểm soát tinh vi | Có nhiều công cụ hơn, vẫn cần thiết kế |
| Cần bounded queue/backpressure | Không phải đặc tính tích hợp cho nguồn tùy ý | Có thể xây queue/producer control |
| Kết quả mỗi phần tử ở đúng vị trí | Collect có thể làm được với encounter order | Ghi slot theo phân vùng rõ nếu an toàn |
| Nhiều lời gọi I/O blocking | Thường không nên ưu tiên | Pool I/O có giới hạn hoặc async phù hợp |
| CPU batch dùng chung nhiều request | Cần cân nhắc common pool contention | Có thể tổ chức pool/scheduler chuyên biệt |
| Dòng dữ liệu nhỏ, một lần | Sequential stream thường đơn giản nhất | Thêm overhead không cần |
| Library cần dự báo tài nguyên | Common pool làm cô lập khó hơn | Cấu hình, metric và limit riêng dễ hơn |

**Không nên lập pool mới cho mỗi request**, như ví dụ minh họa có thể gợi ý nếu sao chép máy móc. Trong ứng dụng server, pool thường được quản lý theo vòng đời của service, có giới hạn và shutdown ở lifecycle boundary.

### 15.1. Custom ForkJoinPool không phải bùa cô lập

Có ví dụ đặt stream vào custom `ForkJoinPool` bằng cách submit một lambda rồi thực hiện `parallelStream()` trong lambda. Nhưng việc thực thi nội bộ của stream, caller thread và tương tác với common pool có những chi tiết runtime/implementation.

Nếu cần bảo đảm **cô lập tài nguyên, số worker, deadline và admission control**, nên chọn API thực thi có hợp đồng tường minh và **kiểm thử trên runtime mục tiêu**, không dựa trên suy diễn rằng một lambda trong custom pool sẽ điều khiển mọi hành vi của parallel stream ở mọi Java version.

### 15.2. Virtual threads không biến CPU-bound job thành nhanh hơn

Virtual thread hữu ích cho nhiều tác vụ có thời gian chờ I/O kiểu blocking trong những môi trường hỗ trợ. Nhưng **một triệu phép tính CPU không tự có một triệu lõi**. Virtual thread không loại bỏ băng thông bộ nhớ, tranh chấp dữ liệu hay số đơn vị tính toán vật lý.

Phải chọn giải pháp theo **loại công việc**: CPU-bound cần parallelism hữu hạn; I/O-bound cần concurrency và giới hạn tài nguyên downstream.

## 16. Blocking I/O trong parallel stream: một cái bẫy phổ biến

Ví dụ:

```java
List<Product> products = ids.parallelStream()
    .map(id -> repository.loadProduct(id))
    .toList();
```

Nếu `repository.loadProduct` thực hiện network hoặc SQL blocking:

- Worker có thể **đứng chờ** và không xử lý CPU khác.
- Số kết nối DB có thể vượt giới hạn hoặc gây lock contention.
- Hàng trăm request đồng thời có thể nhân mức fan-out lên rất lớn.
- `parallelStream()` không có cơ chế built-in đặt **rate limit theo downstream**, timeout từng query, retry hay circuit breaker.
- N+1 query vẫn là N+1 query, chỉ chạy một phần cùng lúc.

### 16.1. Một hướng tốt hơn

Nếu database hỗ trợ, thử:

```text
Input: 1000 IDs
   |
Validate/authorize IDs
   |
Batch query SELECT ... WHERE id IN (...)
   |
Join/map dữ liệu trả về vào input positions
   |
Compute purely, optionally parallel CPU nếu thật sự nặng
   |
Output có giới hạn/đúng thứ tự
```

Lợi ích chính có thể đến từ **giảm round-trip và query count**, không phải song song hóa 1000 query lẻ.

### 16.2. Nếu buộc phải gọi I/O độc lập

Có thể dùng executor/async client với:

- Giới hạn concurrency phù hợp downstream.
- Bounded queue và backpressure.
- Timeout, cancellation và retry có idempotency.
- Bulkhead theo tenant/endpoint.
- Giới hạn số kết nối và batch size.
- Metric cho số tác vụ đang chạy, queue wait, error rate.

Một “parallel stream CPU” không thay thế thiết kế điều phối I/O.

## 17. Common pool, nested parallelism và oversubscription

### 17.1. Common pool là tài nguyên chia sẻ

Nếu nhiều request đều thực hiện `parallelStream()` cho tác vụ nặng, các task có thể tranh cùng tài nguyên thực thi hoặc CPU/bộ nhớ. Việc tăng tốc một request đơn lẻ trong benchmark có thể đổi thành **giảm throughput** khi có 100 request đồng thời.

Đo hai ngữ cảnh riêng:

1. **Một job đơn độc:** latency hoàn tất.
2. **Nhiều job cùng lúc:** throughput tổng, p95/p99, mức sử dụng CPU, contention và memory.

Không nên tuyên bố “pipeline tăng tốc 4 lần” nếu số đo chỉ đến từ một job chạy một mình nhưng hệ thống thật chạy đa tenant hoặc nhiều request.

### 17.2. Nested parallel streams

```java
groups.parallelStream()
    .forEach(group ->
        group.parallelStream()
            .forEach(this::process)
    );
```

Đây thường là tín hiệu cần xem lại chiến lược. Hai tầng parallel có thể:

- Tạo quá nhiều tác vụ nhỏ.
- Tranh tài nguyên worker.
- Làm mất cân bằng hoặc tăng overhead kết hợp.
- Khó đo và điều phối.
- Gây sự cố khi tác vụ bên trong blocking hoặc giữ lock.

Không phải mọi nested parallel đều luôn deadlock hay luôn chậm; nhưng **phải chứng minh nhu cầu**. Thường nên chọn một cấp song song hóa chính và làm phần còn lại tuần tự/chunk theo workload.

### 17.3. Quản lý deadline và hủy

Một parallel stream không phải interface đầy đủ để hủy các tác vụ **ngay lập tức, có kiểm soát** khi caller timeout. Các terminal operation short-circuit như `anyMatch` hoặc `findAny` có thể giảm công việc trong vài tình huống, nhưng **không hứa mọi task đã bắt đầu sẽ dừng lập tức**, nhất là khi lambda có side effect hoặc blocking I/O.

Không thiết kế correctness dựa trên giả định “timeout của request sẽ rollback mọi lambda đã chạy”. Với side effect, cần idempotency và transaction; với CPU batch dài, cần giao thức cancellation token/checkpoint nếu có deadline.

## 18. Data partition và work stealing tác động tới locality

Một dataset lớn có thể được bố trí theo **mảng liên tiếp** hoặc **object graph**. Cách chia task ảnh hưởng đường truy cập bộ nhớ.

### 18.1. Phân vùng theo dải chỉ số

```text
Input positions:
0 ........................................ N-1

Task 1: [0 .......... a)
Task 2: [a .......... b)
Task 3: [b .......... c)
Task 4: [c .......... N)
```

Nếu các task đọc một dải liên tiếp, chúng thường được hưởng lợi từ **spatial locality, cache line và prefetch**. Khi mỗi task tính một phép trên nhiều record gần nhau, việc chia dải có thể giảm nhảy ngẫu nhiên và overhead so với “mỗi entity một task”.

### 18.2. Phân vùng theo ID ngẫu nhiên

Nếu task lấy một tập ID rải rác và tra object hoặc Map cho mỗi ID, memory footprint có thể phân tán:

```text
Task A: entity 9, 8002, 17, 91034, ...
Task B: entity 1, 2009, 701, 88011, ...
```

Lúc này thêm worker có thể tăng **số cache miss đồng thời** mà không làm DRAM đáp ứng nhanh hơn. Tùy mô hình, sắp thứ tự thao tác đọc theo ID/địa chỉ có thể tăng locality, nhưng phải giữ **output order và side effects** nếu hợp đồng yêu cầu.

### 18.3. SoA/typed arrays và component processing

Trong hệ thống ECS hoặc mô phỏng:

```text
positionX[]  positionY[]  velocityX[]  velocityY[]
        \      |             |        /
               Movement System
```

Nếu mọi lane/row độc lập, có thể:

1. Quét mỗi chunk theo chỉ số.
2. Dùng SIMD trong mỗi worker nếu compiler/ISA cho phép.
3. Chia chunk theo worker không chồng lấp.
4. Hợp nhất/đồng bộ ở cuối tick.

Nhưng nếu nhiều system cùng đọc/ghi Position hoặc entity thay đổi archetype giữa vòng duyệt, cần **scheduler, snapshot, deferred structural commands và quyền sở hữu**. Parallelism không miễn trừ điều kiện đúng.

### 18.4. Đừng để scheduler tạo false sharing

Nếu Task A ghi `output[0], output[2], ...` và Task B ghi `output[1], output[3], ...`, hai worker có thể liên tục chạm cùng cache line dù các index khác nhau. Cách chia dải **contiguous** có thể thuận hơn chia xen kẽ.

Không hứa “mỗi task có mảng riêng” nếu chi phí copy/output merge quá lớn; mô hình cần cân bằng **bytes, locality và allocation**.

## 19. Case study: batch phân tích đo lường độc lập

Giả sử service nhận 500.000 bản ghi đo từ nhiều thiết bị, mỗi bản ghi có:

- ID thiết bị, timestamp, giá trị đo.
- Quy tắc lọc theo giới hạn hợp lệ.
- Một phép chuyển đổi số nặng nhưng độc lập cho mỗi bản ghi.
- Yêu cầu tổng hợp theo thiết bị và trả số liệu có version.

### 19.1. Thiết kế ban đầu có vấn đề

```text
for each reading:
    load device policy via SQL
    transform
    update shared HashMap<DeviceId, Stats>
    write a database row
```

Nếu thay vòng `for` bằng `parallelStream().forEach(...)`, hệ thống có thể gặp:

- N+1 SQL queries chạy đồng thời.
- `HashMap` shared không thread-safe.
- Connection pool cạn, lock contention.
- Output order/transaction khó kiểm soát.
- Không có snapshot policy nhất quán giữa các record.
- Thêm nhiều phép ghi DB tốn round-trip.

### 19.2. Thiết kế theo dữ liệu và truy cập thực tế

```mermaid
flowchart TD
    A["Input readings"] --> B["Validate, limit bytes/count"]
    B --> C["Load policy snapshot theo batch"]
    C --> D["Partition readings theo chunk"]
    D --> E1["Pure transform chunk 1"]
    D --> E2["Pure transform chunk 2"]
    D --> E3["Pure transform chunk ..."]
    E1 --> F["Merge immutable summaries"]
    E2 --> F
    E3 --> F
    F --> G["Validate totals & version"]
    G --> H["Commit/publish theo transaction phù hợp"]
```

Đường xử lý:

1. **Input boundary:** parse và kiểm tra kích thước, kiểu, quyền tenant.
2. **Read model:** nạp policy theo batch/projection, gắn snapshot/version.
3. **Transform:** tính toán thuần trên các record hoặc chunk độc lập.
4. **Aggregate:** dùng combiner associative/cấu trúc phân vùng phù hợp.
5. **Commit:** ghi kết quả theo transaction/idempotency, không cho worker ghi tùy ý.
6. **Observe:** đo CPU, queue wait, DB wait, memory và p95/p99.

### 19.3. Khi nào dùng parallel stream?

Phần **transform CPU nặng** có dữ liệu đầy đủ trong RAM là ứng viên. Phần **nạp policy SQL** và **commit** nên dùng cơ chế storage chuyên biệt. Phần **aggregate theo thiết bị** có thể dùng map/reduce trên từng chunk rồi hợp nhất; nếu tất cả record cùng một device thì bottleneck kết hợp vẫn có thể tồn tại.

### 19.4. Bất biến nghiệp vụ cần giữ

- Một reading chỉ được tính **một lần** trong batch.
- Timestamp và policy version áp dụng nhất quán.
- ID/tenant không bị trộn dữ liệu.
- Tổng hợp theo thiết bị không overflow/sai số vượt policy.
- Một batch lỗi cần có chính sách all-or-nothing hay partial success tường minh.
- Việc retry không ghi thống kê trùng hoặc phát notification trùng.
- Snapshot đọc không bị writer sửa giữa các worker.

Tăng throughput một vòng map nhưng làm sai các bất biến này không phải là cải thiện.

## 20. Benchmark: phải đo cả end-to-end và độ phân tán

### 20.1. Chuẩn bị baseline

Để so `stream()` với `parallelStream()`:

- Dùng **cùng dữ liệu**, cùng thứ tự và cùng phiên bản policy.
- Dùng cùng kiểu phần tử/primitive specialization.
- Không đưa I/O/print/log vào lambda benchmark CPU.
- Chạy với số phần tử khác nhau: rất nhỏ, vừa, lớn.
- Thử độ nặng tính toán khác nhau trên mỗi phần tử.
- Kiểm tra kết quả đúng trước khi so tốc độ.
- Đo **build/snapshot, processing, merging, output** theo use case thật.

### 20.2. JMH cho microbenchmark Java

JMH là công cụ chuyên dùng đo microbenchmark JVM, giúp tổ chức warm-up, fork và nhiều chế độ đo. Mẫu sau giả định project **đã thêm dependency và cấu hình JMH**; không phải một file Java tự đủ để chạy mà không có thư viện.

```java
import java.util.stream.IntStream;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class ParallelMapBenchmark {
    @Param({"100", "10000", "1000000"})
    public int size;

    private int[] input;

    @Setup
    public void setup() {
        input = IntStream.range(0, size).toArray();
    }

    private static long cost(int x) {
        // Ví dụ CPU toán số, không I/O, không shared mutable.
        long value = x;
        for (int i = 0; i < 100; i++) {
            value = (value * 31 + 7) % 1_000_003;
        }
        return value;
    }

    @Benchmark
    public long sequential() {
        return IntStream.range(0, input.length)
            .mapToLong(i -> cost(input[i]))
            .sum();
    }

    @Benchmark
    public long parallel() {
        return IntStream.range(0, input.length)
            .parallel()
            .mapToLong(i -> cost(input[i]))
            .sum();
    }
}
```

**Giới hạn và cách đọc phép đo:**

- `cost` là một workload giả định; compiler/JIT có thể tối ưu theo cách khó dự đoán.
- `@State(Scope.Thread)` trong ví dụ gắn với trạng thái benchmark worker; khi microbenchmark chạy nhiều JMH threads, môi trường cạnh tranh thay đổi.
- Kết quả có thể khác giữa các CPU, phiên bản JVM, heap, cờ GC và container limits.
- Nên chạy nhiều fork/warm-up/measurement iterations và xem độ phân tán.
- Cả hai đường trả `long` để JMH có output quan sát được; vẫn cần xác minh **semantic equivalence** riêng.
- Tổng bằng `long` có thể overflow khi `size` lớn/cost lớn; đây là benchmark số học Java, không phải mô hình tính tiền. Nếu nghiệp vụ cần tổng chính xác không overflow, phải dùng policy số tương ứng.

### 20.3. Thử thêm độ hạt và cách bố trí dữ liệu

Các biến thể hữu ích:

| Biến | Các mức cần thử | Mục đích |
|---|---|---|
| \(N\) | 100, 10k, 1M, 10M nếu đủ RAM | Ngưỡng amortize overhead |
| Công việc/record | 1 phép toán, 100, 1000 | CPU-bound hay memory-bound |
| Phân bố cost | Đồng đều, heavy-tail | Khả năng cân bằng tải |
| Nguồn | Mảng số, ArrayList, LinkedList | Chi phí split/boxing/cache |
| Số worker | 1, 2, 4, 8, theo quota | Scaling và contention |
| Thứ tự | Ordered vs unordered hợp lệ | Coordination overhead |
| Collector | Reduce, concurrent grouping | Combiner/contention |
| Layout | AoS/object vs SoA/primitive | Bytes và indirection |
| Mức đồng thời request | 1, 10, 100 | Common pool và tail latency |

Đừng thay nhiều biến cùng lúc rồi không biết yếu tố nào làm kết quả khác.

### 20.4. Chỉ số đánh giá

- **Throughput:** records/s hoặc jobs/s.
- **Latency:** thời gian hoàn tất một job; p50/p95/p99 khi có nhiều job.
- **Speedup, efficiency:** so với baseline tuần tự trên cùng môi trường.
- **CPU utilization và cycles:** nhiều worker có thực sự xử lý hữu ích?
- **Allocation rate, GC time và peak RSS:** collector/buffering có làm tốn RAM?
- **Memory stalls/cache misses/bandwidth:** song song hóa có chạm giới hạn bộ nhớ?
- **Queue wait, task count, steals:** overhead điều phối và độ cân bằng.
- **DB/network latency, connection pool saturation:** nếu pipeline có I/O.
- **Correctness:** số record, output order, lỗi, precision, idempotency.

Một kết quả “parallel nhanh hơn 1,2 lần khi chạy đơn độc” **không đủ** để thay kiến trúc nếu p99 dưới tải thật lại xấu hơn.

## 21. Những anti-pattern cần nhận biết

| Anti-pattern | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Thêm `parallel()` vào mọi stream | Overhead lớn với công việc nhỏ | Đo và đặt ngưỡng theo workload |
| `parallelStream().forEach(sharedArrayList::add)` | Race, mất dữ liệu, không giữ thứ tự | `map().toList()` hoặc collector đúng |
| Dùng synchronized list để “tăng tốc” | Lock contention và ordering không đúng | Kết quả cục bộ + combine |
| `reduce(0, (a,b) -> a-b)` | Phép gộp không kết hợp | Dùng reduce/collector đúng đại số |
| Trộn side effect vào `map`/`peek` | Thứ tự không bảo đảm, retry/cancel khó | Thuần hóa transform, commit riêng |
| Query DB trong từng lambda | N+1 I/O, pool cạn | Batch fetch và bounded I/O concurrency |
| Parallel trên Stream từ nguồn khó split | Nhiều copy/buffer hoặc gần tuần tự | Mảng/chunk/projection hoặc đổi nguồn |
| Nested parallel streams không kiểm soát | Task overhead, contention | Chọn một cấp parallel chính |
| Tất cả worker ghi một `AtomicLong` mỗi phần tử | Tranh chấp hot counter | Reduce cục bộ rồi combine |
| Dùng `findAny` khi cần `findFirst` | Kết quả nghiệp vụ đổi | Giữ encounter order và test |
| Dùng `unordered()` khi có thứ tự lệnh | Side effect/priority sai | Chỉ bỏ order nếu hợp đồng cho phép |
| Cho rằng `List.copyOf` deep-clone | Payload object vẫn mutable | Immutable payload/ownership/copy sâu khi cần |
| Đọc output trước khi task hoàn tất | Thiếu visibility/partial state | Completion barrier và công bố snapshot |
| Dùng common pool cho mọi request nặng | Interference, p99 tăng | Admission control/scheduler phù hợp |
| Dùng virtual threads để “nhân lõi CPU” | CPU không tăng theo thread count | Giới hạn CPU parallelism theo lõi/tài nguyên |
| Chỉ đo microbenchmark một request | Không phản ánh tải đồng thời | Load test throughput + tail latency |
| Tối ưu song song khi bị bandwidth-bound | Nhiều thread cạnh tranh cùng DRAM | Giảm bytes/đổi layout/ít lượt quét |
| Bỏ validation để tăng throughput | Vi phạm hợp đồng và bảo mật | Validate tại boundary, tối ưu phần nóng hợp lệ |

## 22. Quy trình quyết định có nên dùng parallel stream

Một checklist theo thứ tự:

1. **Mục tiêu:** giảm latency của một batch, tăng throughput toàn service hay tận dụng CPU rảnh?
2. **Xác định bottleneck:** CPU, memory bandwidth, GC, DB/network, lock hay queue wait?
3. **Mẫu truy cập:** cần toàn bộ dữ liệu hay chỉ vài record có index?
4. **Độ lớn:** \(N\), bytes/record, chi phí thực mỗi record và phân bố độ nặng?
5. **Nguồn có thể split hiệu quả?** Array/primitive range hay iterator/I/O tuần tự?
6. **Phép xử lý độc lập?** Không đọc trạng thái thay đổi của phần tử khác?
7. **Collector/reduction đúng?** Associative, identity/combiner compatible, overflow policy rõ?
8. **Thứ tự có nghĩa?** First match, sequence, transaction, error order, timestamp?
9. **Có I/O trong lambda?** Nếu có, thử batch/bounded concurrency trước.
10. **Ownership và snapshot:** ai được sửa input, output, component store hay buffer?
11. **Tài nguyên chung:** pool, cache, DB connection, rate limit, memory và GC?
12. **Granularity:** có đủ việc hữu ích mỗi task, có heavy-tail và need work stealing?
13. **Ngưỡng workload:** với N nhỏ, bản tuần tự có thể tốt hơn; có thể hybrid threshold?
14. **Test tính đúng:** mọi kích thước, lỗi, overflow, NaN, stale data, ordering?
15. **Benchmark:** setup + split + compute + merge + output + p99 dưới tải thật?
16. **Đường rollback:** nếu scaling không đạt hoặc complexity tăng, có thể trở lại tuần tự?

Nếu chưa có bằng chứng trả lời những câu quan trọng, **giữ bản tuần tự đơn giản và đúng** là lựa chọn kỹ thuật hợp lý.

## 23. Bài tập thực hành

### Bài 1 — phân loại nguồn bottleneck

Một API mất 120 ms, trong đó 105 ms là SQL/network, 10 ms decode và 5 ms tính toán trên mảng.

**Yêu cầu:** có nên bắt đầu bằng `parallelStream()` cho đoạn mảng? Hãy dùng Amdahl ước tính tăng tốc tổng nếu đoạn CPU nhanh gấp đôi.

**Gợi ý:** tổng giảm từ 120 xuống 117,5 ms trong mô hình lý tưởng, chỉ khoảng 2,1% nhanh hơn; ưu tiên query/batch/IO.

### Bài 2 — số liệu overhead giả định

Có \(N=10.000\), mỗi phần tử mất 50 ns CPU, overhead chia/schedule/merge khoảng 1 ms và 4 worker hiệu dụng.

**Yêu cầu:** tính \(T_{\mathrm{seq}}\) và \(T_{\mathrm{parallel}}\) theo mô hình mục 4. Nên chọn đường nào?

**Gợi ý:** 0,5 ms và 1,125 ms; tuần tự nhanh hơn trong mô hình giả định.

### Bài 3 — tính Amdahl

Một job có 80% công việc song song hóa được. Máy có 8 worker.

**Yêu cầu:** tính speedup và efficiency lý tưởng, giải thích vì sao kết quả không đạt 8×.

**Gợi ý:** speedup khoảng 3,33; efficiency khoảng 41,6%; 20% không song song hóa.

### Bài 4 — lỗi mutable shared list

Cho code:

```java
List<Integer> result = new ArrayList<>();
source.parallelStream()
    .map(x -> x + 1)
    .forEach(result::add);
```

**Yêu cầu:** tìm hai lỗi tiềm năng và viết phiên bản dùng collector phù hợp. Nếu cần giữ encounter order, bạn sẽ làm gì?

**Gợi ý:** `ArrayList` không thread-safe; thứ tự thêm không bảo đảm. Dùng `map(...).toList()` trên nguồn có order.

### Bài 5 — phép reduce không hợp lệ

```java
int result = values.parallelStream()
    .reduce(0, (a, b) -> a - b);
```

**Yêu cầu:** chứng minh phép trừ không kết hợp bằng một bộ ba số, nêu lý do kết quả song song có thể khác theo cách partition.

**Gợi ý:** ví dụ \((10-3)-2=5\), còn \(10-(3-2)=9\).

### Bài 6 — source split

Một job xử lý 5 triệu `int` từ một mảng; một job khác đọc từng dòng từ `BufferedReader`.

**Yêu cầu:** so khả năng chia việc và cách tổ chức để tránh producer I/O tuần tự làm nghẽn worker CPU.

**Gợi ý:** array/range dễ split; với reader có thể dùng bounded chunk pipeline, I/O stage riêng.

### Bài 7 — thứ tự nghiệp vụ

Một rule engine cần chọn **quy tắc đầu tiên** thỏa điều kiện theo danh sách ưu tiên.

**Yêu cầu:** tại sao `findAny()` không tương đương `findFirst()`? Có được dùng `unordered()` không?

**Gợi ý:** không nếu luật ưu tiên có ý nghĩa. Song song có thể vẫn dùng nhưng phải trả đúng phần tử đầu theo order.

### Bài 8 — count và sum collector

Thiết kế một accumulator tính `count` và `sum` của các số nguyên không âm trong một batch.

**Yêu cầu:** nêu supplier, accumulator, combiner và các điều kiện đúng cho hợp nhất. Vì sao không được trả cùng một accumulator singleton từ mọi supplier?

**Gợi ý:** container mới cho mỗi partial result; phép combine cộng các tổng/count và phải có overflow policy.

### Bài 9 — chi phí bộ nhớ

Hai worker cùng quét các vị trí xen kẽ của một mảng rất lớn và ghi xen kẽ vào output.

**Yêu cầu:** nêu lý do có thể gặp false sharing, so với việc mỗi worker ghi một dải liên tiếp.

**Gợi ý:** những slot logic khác nhau vẫn có thể chung cache line; chia contiguous ranges thường thuận hơn.

### Bài 10 — heavy-tail cost

Có 4 partition, thời gian lần lượt 2, 2, 2 và 80 ms.

**Yêu cầu:** tăng thêm worker có giải quyết task 80 ms không? Đề xuất một cơ chế chia nhỏ công việc nặng.

**Gợi ý:** không nếu task lớn là khối không thể split; cần chia nội bộ/dynamic scheduling.

### Bài 11 — blocking I/O

`ids.parallelStream().map(id -> repository.load(id))` gọi 1000 query trong một request.

**Yêu cầu:** phân tích tác động tới connection pool và đề xuất phương án batch fetch/limited concurrency.

**Gợi ý:** giảm round-trip SQL, giới hạn fan-out, timeout và backpressure.

### Bài 12 — đo hiệu năng công bằng

Một nhóm báo parallel stream tăng tốc 4× với một job chạy độc lập, nhưng production có 80 request đồng thời.

**Yêu cầu:** thiết kế phép load test thể hiện throughput, p99, common-pool interference và memory bandwidth.

**Gợi ý:** đo cả nhiều mức concurrency, tổng throughput/latency, CPU, GC, pool/queue metrics.

### Bài 13 — immutable snapshot

Một caller truyền `ArrayList<OrderLine>` vào parallel stream, trong lúc thread khác đang thêm/xóa phần tử.

**Yêu cầu:** tại sao record của mỗi item immutable chưa đủ? Cách tạo snapshot cần ranh giới nào?

**Gợi ý:** membership của list có thể thay đổi; snapshot copy phải diễn ra trong vùng không bị mutate chen vào.

### Bài 14 — overflow và floating-point

Một tổng tiền tích lũy bằng `double` và một phép tổng đo lường cũng bằng `double`; parallel result lệch vài bit.

**Yêu cầu:** với tiền và dữ liệu khoa học, cần hợp đồng số học gì?

**Gợi ý:** tiền dùng đơn vị nguyên/decimal và policy overflow; khoa học có thể dùng tolerance hoặc deterministic reduction khi cần.

### Bài 15 — chia work theo slot output

Cần tạo `output[i]=input[i]*input[i]` cho 1 triệu phần tử, mọi index độc lập.

**Yêu cầu:** đề xuất phân hoạch theo chunk, tránh write conflict, kiểm soát completion và giữ output order.

**Gợi ý:** mỗi task quản lý `[from,to)` không chồng lấp; chỉ công bố sau tất cả completion thành công.

### Bài 16 — nested parallel

Một batch gồm 1.000 nhóm, mỗi nhóm 100 phần tử; cả vòng ngoài và vòng trong đều gọi `parallelStream()`.

**Yêu cầu:** nêu ít nhất ba rủi ro và thiết kế một cấp song song hóa có granularity phù hợp.

**Gợi ý:** task overhead, pool contention, memory/cache pressure; chọn cấp tạo đủ việc hữu ích.

### Bài 17 — xử lý trong ECS

Movement System đọc Position/Velocity và ghi Position của 500.000 entity.

**Yêu cầu:** nêu các điều kiện để chia thành bốn chunk độc lập. Phần nào phải có scheduler hoặc deferred command?

**Gợi ý:** không ghi chồng, giữ mapping entity/component, không chuyển archetype giữa iteration và không để system khác ghi Position đồng thời.

### Bài 18 — khi nào tuần tự vẫn là tối ưu tốt?

Một job chỉ xử lý 100 record, mỗi record làm một phép cộng, chạy mỗi giây một lần. Nhóm muốn thêm custom ForkJoinPool, cache query, padding và pin CPU.

**Yêu cầu:** bạn phản biện thế nào bằng tiêu chí chi phí và bằng chứng? Cần đo những gì trước?

**Gợi ý:** granularity quá nhỏ; implementation đơn giản, rõ hợp đồng có thể nhanh và dễ bảo trì hơn.

## 24. Bảng thuật ngữ

| Thuật ngữ | Giải thích ngắn |
|---|---|
| **Parallel stream** | Stream Java ở chế độ có thể chia và thực thi trên nhiều worker |
| **Spliterator** | Trừu tượng duyệt và có thể tách một phần nguồn dữ liệu |
| **Fork/Join** | Mô hình chia task và hợp kết quả |
| **Work stealing** | Worker rảnh lấy task từ hàng đợi khác |
| **Granularity** | Lượng công việc trong mỗi task/chunk |
| **Speedup** | Tỷ lệ thời gian tuần tự / thời gian song song |
| **Efficiency** | Speedup chia cho số worker được so |
| **Amdahl** | Giới hạn speedup do phần không thể song song hóa |
| **Encounter order** | Thứ tự phần tử do nguồn/pipeline xác định |
| **Associativity** | Phép gộp thỏa \((a⊕b)⊕c=a⊕(b⊕c)\) |
| **Identity** | Phần tử trung tính của phép gộp |
| **Collector combiner** | Phép hợp nhất hai kết quả tích lũy cục bộ |
| **False sharing** | Nhiều worker sửa dữ liệu khác nhau cùng cache line |
| **Memory bandwidth** | Tốc độ truyền dữ liệu qua hệ phân cấp bộ nhớ |
| **CPU-bound** | Phần lớn thời gian giới hạn bởi năng lực tính toán CPU |
| **I/O-bound** | Thời gian giới hạn bởi chờ storage/network |
| **Ownership** | Quyền đọc/ghi dữ liệu theo vòng đời và phạm vi |
| **Backpressure** | Cơ chế ngăn producer vượt khả năng consumer |

## 25. Ghi nhớ

- **`parallelStream()` chỉ là lời đề nghị thực thi song song**, không phải bảo đảm chương trình sẽ nhanh hơn, dùng số thread cố định hay hoàn thành bất đồng bộ.
- **Split → schedule → compute → combine** là toàn bộ đường chi phí; hiệu năng chỉ có lợi khi thời gian tính toán tiết kiệm **vượt overhead**.
- **Spliterator và nguồn dữ liệu** quyết định khả năng phân việc. Mảng/range thường dễ chia hơn một nguồn I/O hoặc linked structure có tuần tự tự nhiên.
- **Granularity và cân bằng tải** quan trọng: task nhỏ gây overhead; task quá lớn hoặc heavy-tail làm worker chờ.
- **Amdahl và giới hạn băng thông bộ nhớ** ngăn speedup tuyến tính dù có nhiều lõi. Tối ưu thuật toán và bytes cần đọc trước khi tăng thread.
- **Lambda stateless, non-interfering và phép gộp associative** giúp pipeline dễ đúng; shared mutable state, side effect và reduction sai có thể làm hỏng kết quả.
- **Encounter order là hợp đồng dữ liệu**, không đồng nghĩa thứ tự task chạy; không dùng `findAny` hoặc `unordered()` nếu cần kết quả theo ưu tiên.
- **Collector phù hợp** giúp tránh tự ghi vào `ArrayList` chung; shared synchronized container có thể trở thành bottleneck.
- **Parallel stream không phải cách sửa N+1 SQL, transaction hoặc deadline**; I/O cần batch, giới hạn concurrency, idempotency và backpressure.
- **Chunk/ExecutorService** có thể hợp lý khi cần kiểm soát worker, queue, lifecycle và output mapping rõ, nhưng tăng độ phức tạp.
- **Tính bất biến, snapshot và ownership** giúp chia việc độc lập; cần xác minh cả lifecycle collection và payload, không chỉ `final`/`record`.
- **Benchmark trên workload đại diện**: end-to-end, throughput khi có nhiều request, p99, GC, memory bandwidth và tính đúng trước khi giữ một tối ưu.

Khi cân nhắc dùng parallel stream trong Data-Oriented Programming, hãy bắt đầu bằng **“dữ liệu nào phải đọc, mỗi phần tử cần tính gì, phép tính có độc lập không, và chi phí chia/ghép có đáng không?”**. Nếu một workload thực sự CPU-bound, dễ chia và có phép hợp nhất đúng, parallel stream có thể là công cụ ngắn gọn và hữu ích. Nếu workload nhỏ, bị giới hạn bởi RAM/DB hoặc có nhiều side effect và trạng thái dùng chung, một pipeline tuần tự, có batch/index phù hợp và hợp đồng dữ liệu rõ ràng thường đáng tin cậy hơn. **Tăng hiệu năng phải được chứng minh bằng phép đo mà không đánh đổi tính đúng, khả năng tái hiện và độ an toàn hệ thống.**
