# Ảnh hưởng của khởi động JVM, JIT và tải nền đến phép đo

Một phép đo hiệu năng Java có thể thay đổi đáng kể giữa lúc JVM vừa khởi động và khi ứng dụng đã chạy ổn định. Trong giai đoạn đầu, JVM còn nạp class, chạy khởi tạo tĩnh, thu thập profile thực thi và biên dịch các đoạn code nóng bằng JIT. Cùng lúc đó, garbage collector, cache của ứng dụng, hệ điều hành và các tiến trình nền cũng làm thay đổi thời gian chạy. Vì vậy, benchmark đáng tin cậy phải xác định rõ đang đo cold start hay steady state, chuẩn hóa workload và kiểm soát nhiễu môi trường.

Bài thuộc chương **JVM và hiệu năng** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn thiết thực trong Java hiện đại; nội dung tập trung vào vòng đời khởi động, JIT, warm-up, tải nền và phương pháp đo. Các kỹ thuật và công cụ được đề cập đều hướng tới runtime hiện đại; không dùng mẹo benchmark lỗi thời như tự viết vòng lặp đo thời gian rồi suy ra hiệu năng production.

## 1. Hai loại hiệu năng cần đo

Trước khi đo, phải xác định mục tiêu:

| Mục tiêu | Câu hỏi cần trả lời | Đặc điểm phép đo |
| --- | --- | --- |
| Cold-start latency | Từ lúc khởi chạy process đến khi sẵn sàng phục vụ mất bao lâu? | Bao gồm JVM startup, class loading, initialization, framework startup và readiness |
| Steady-state performance | Khi ứng dụng đã ổn định, mỗi thao tác mất bao lâu hoặc xử lý được bao nhiêu request? | Cần warm-up đại diện và đo qua nhiều iteration |

Không thể dùng một benchmark steady-state để kết luận thời gian khởi động. Ngược lại, thời gian từ lúc gọi `main()` đến khi hoàn tất một lần xử lý không đại diện cho throughput lâu dài của service.

## 2. JVM startup gồm những công việc nào?

Trước khi ứng dụng xử lý workload, runtime có thể phải:

- Khởi tạo VM và các subsystem nội bộ.
- Nạp class cần thiết và resolve symbol.
- Chạy static initializer và khởi tạo object dùng chung.
- Khởi tạo framework, dependency injection và cấu hình.
- Mở connection pool, nạp cache hoặc đọc tài nguyên.
- Khởi tạo thread, executor và các dịch vụ nền.
- Hoàn thành bước readiness của ứng dụng.

Startup latency vì vậy không chỉ là thời gian JVM tạo process. Phép đo phải định nghĩa điểm bắt đầu và điểm kết thúc nhất quán, ví dụ từ lúc supervisor yêu cầu spawn process đến khi health endpoint báo ready.

## 3. JIT compiler làm thay đổi thời gian chạy

Java biên dịch source thành bytecode. JVM có thể diễn giải bytecode và biên dịch các đoạn code thường được thực thi thành mã máy để tăng tốc. Just-in-time compiler (JIT) dựa trên profile runtime như tần suất gọi method, nhánh thường đi qua và kiểu thực tế xuất hiện.

Điều này tạo ra hai giai đoạn có thể khác nhau:

1. **Giai đoạn đầu:** nhiều method chưa được biên dịch tối ưu; JVM còn thu thập profile.
2. **Giai đoạn ổn định:** các đoạn code nóng có thể đã được biên dịch và tối ưu theo hành vi quan sát được.

Không phải mọi method đều được JIT biên dịch. Code ít được gọi có thể tiếp tục chạy bằng interpreter hoặc mức biên dịch thấp hơn.

## 4. Tiered compilation và các mức biên dịch

Các JVM HotSpot hiện đại thường dùng tiered compilation: code có thể đi qua interpreter và các mức biên dịch khác nhau trước khi đạt mức tối ưu cao. Mức thấp giúp thu thập profile với chi phí thấp; compiler tối ưu hơn dùng profile để tạo mã máy nhanh hơn khi lợi ích dự kiến đủ lớn.

Đây là hành vi implementation của HotSpot, không phải cam kết mọi JVM phải dùng đúng số tier hoặc cùng ngưỡng. OpenJ9 và các runtime khác có chiến lược JIT riêng. Khi benchmark đa JVM, ghi lại vendor, phiên bản runtime và cấu hình compiler.

## 5. Code nóng và profile runtime

JIT có thể tối ưu dựa trên giả định được hỗ trợ bởi profile, chẳng hạn:

- Một method được gọi thường xuyên.
- Một nhánh điều kiện xuất hiện áp đảo.
- Một call site chủ yếu nhận một vài kiểu object.
- Một vòng lặp có cấu trúc lặp lại ổn định.

Nếu workload benchmark khác workload production, profile có thể dẫn đến tối ưu khác. Ví dụ benchmark chỉ dùng một implementation của interface có thể tạo profile đơn hình, trong khi production dùng nhiều implementation. Kết quả benchmark khi đó không đại diện cho đường thực thi thật.

## 6. On-stack replacement và vòng lặp chạy lâu

JIT có thể biên dịch một vòng lặp đang chạy và chuyển phần thực thi tiếp theo sang mã máy mà không phải chờ method được gọi lại từ đầu. Cơ chế này thường được gọi là on-stack replacement (OSR).

Do đó, một method chứa vòng lặp dài có thể thay đổi tốc độ ngay trong cùng một lần gọi. Nếu benchmark đo một vòng lặp duy nhất và lấy thời gian tổng, kết quả có thể trộn lẫn phần diễn giải ban đầu với phần đã được biên dịch.

Đây là một lý do nên dùng harness benchmark chuyên dụng thay vì tự tạo vòng lặp lớn để đo bằng đồng hồ.

## 7. Deoptimization và thay đổi profile

Một tối ưu JIT dựa trên giả định có thể không còn phù hợp khi hành vi thực tế thay đổi. JVM có thể deoptimize: quay về đường thực thi ít tối ưu hơn, cập nhật profile và biên dịch lại khi cần.

Ví dụ, một call site ban đầu chỉ nhận một kiểu object nhưng sau đó nhận thêm nhiều kiểu. Mã tối ưu dựa trên giả định kiểu ban đầu có thể không còn phù hợp.

Benchmark quá ngắn có thể không quan sát được giai đoạn này. Benchmark quá đơn giản cũng có thể giữ profile ổn định khác xa ứng dụng thật.

## 8. Những yếu tố tạo ra warm-up

Warm-up không chỉ là “chờ JIT chạy xong”. Thời gian và throughput ban đầu còn chịu ảnh hưởng bởi:

| Yếu tố | Tác động có thể có |
| --- | --- |
| Class loading và initialization | Lần đầu dùng class có thêm chi phí nạp và chạy initializer |
| JIT compilation | Code chuyển từ interpreter hoặc tier thấp sang mã máy tối ưu hơn |
| Profile collection | JVM cần quan sát kiểu dữ liệu và nhánh thực tế |
| Application cache | Cache, connection pool và dữ liệu tham chiếu được làm nóng |
| Garbage collection | Heap có thể tăng nhanh rồi trải qua collection đầu tiên |
| CPU cache và memory page | Dữ liệu và instruction chưa nằm trong cache |
| Runtime/library initialization | Một số thư viện khởi tạo cấu trúc nội bộ ở lần dùng đầu |
| Hệ điều hành | File cache, page fault, scheduler và CPU frequency có thể thay đổi |

Vì có nhiều yếu tố, không nên quy mọi cải thiện sau vài giây chạy cho riêng JIT.

## 9. Warm-up phải đại diện cho workload

Một warm-up hữu ích cần chạy cùng đường xử lý, cấu trúc dữ liệu, tỷ lệ nhánh và mức đồng thời với phép đo. Nếu benchmark đo xử lý JSON nhưng warm-up chỉ gọi một method số học, nó không làm nóng các class, allocation path và profile cần thiết.

Warm-up cũng phải tránh tạo trạng thái ứng dụng không giống production. Ví dụ, một cache được làm nóng hoàn toàn trong benchmark nhưng production thường xuyên có key mới sẽ tạo kết quả quá lạc quan.

## 10. Không có số iteration warm-up đúng cho mọi ứng dụng

Không có một con số warm-up cố định phù hợp cho mọi workload. Cần quan sát thời gian hoặc throughput theo iteration:

- Nếu kết quả còn trôi mạnh qua các iteration, workload có thể chưa ổn định.
- Nếu có spike GC hoặc compilation, cần xem chúng là một phần của hành vi cần hiểu.
- Nếu iteration ổn định nhưng production vẫn khác, workload hoặc môi trường benchmark có thể chưa đại diện.
- Nếu mục tiêu là cold start, không warm-up rồi bỏ phần startup khỏi báo cáo.

Warm-up là một phần thiết kế thí nghiệm; không phải bước xóa bỏ mọi số liệu bất lợi.

## 11. Vì sao nên dùng JMH?

JMH (Java Microbenchmark Harness) là công cụ benchmark dành cho JVM. Nó quản lý warm-up iteration, measurement iteration, fork process, chế độ đo và nhiều chi tiết dễ làm sai khi tự viết benchmark.

JMH là thư viện/tooling bên ngoài JDK, không phải API Java 5. Nó vẫn là lựa chọn phổ biến cho microbenchmark Java hiện đại. Dùng đúng phiên bản JMH tương thích với JDK của dự án và chạy benchmark qua harness được cung cấp.

JMH phù hợp để so sánh các đoạn code hoặc operation nhỏ trong điều kiện kiểm soát. Nó không tự động biến một microbenchmark thành phép đo end-to-end của toàn bộ service.

## 12. Ví dụ JMH có warm-up, measurement và fork

Ví dụ dưới đây đo thời gian parse một chuỗi số. Các annotation thể hiện rõ giai đoạn warm-up, giai đoạn lấy mẫu và số JVM process độc lập:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.infra.Blackhole;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(3)
public class ParseBenchmark {
    @Param({"12345", "987654"})
    public String value;

    @Benchmark
    public int parseInteger() {
        return Integer.parseInt(value);
    }
}
```

Method trả về kết quả để JMH tiêu thụ, tránh việc compiler loại bỏ toàn bộ phép tính như dead code. Ví dụ chỉ minh họa cấu hình; một nghiên cứu thực tế cần thêm dữ liệu đầu vào đại diện, benchmark baseline và kiểm tra rằng operation được đo đúng với mục tiêu.

## 13. Warmup, Measurement và Fork khác nhau thế nào?

| Thành phần JMH | Mục đích |
| --- | --- |
| `@Warmup` | Các iteration chạy trước để ổn định runtime và workload; không tính vào kết quả chính |
| `@Measurement` | Các iteration được ghi nhận làm kết quả benchmark |
| `@Fork` | Chạy benchmark trong JVM process mới để giảm ảnh hưởng trạng thái và profile từ lần chạy trước |

Fork giúp tách trạng thái JVM giữa các lần benchmark, nhưng không tự loại bỏ nhiễu từ OS, CPU, container hoặc máy khác đang dùng chung tài nguyên.

## 14. Tránh dead-code elimination

Nếu kết quả benchmark không được sử dụng, JIT có thể loại bỏ phép tính không có side effect quan sát được. Khi đó thời gian đo không còn phản ánh operation dự kiến.

JMH giảm rủi ro bằng cách tiêu thụ kết quả trả về hoặc dùng `Blackhole`:

```java
@Benchmark
public void computeResult(Blackhole blackhole) {
    int result = calculateValue();
    blackhole.consume(result);
}
```

Không thêm side effect nặng chỉ để “giữ code sống”, vì chính side effect đó có thể chi phối phép đo. Dùng return value hoặc Blackhole theo hướng dẫn của JMH.

## 15. Tránh constant folding và dữ liệu quá dễ đoán

Nếu input là hằng số compile-time hoặc luôn cho cùng một đường thực thi, compiler có thể rút gọn phép tính. Benchmark cần dữ liệu có tính đại diện và được cung cấp theo cách không cho phép compiler thay phép tính bằng một kết quả hằng đơn giản.

`@Param` giúp chạy cùng benchmark với nhiều cấu hình đầu vào. Với workload phức tạp hơn, tạo dataset trong `@Setup` và truy cập dữ liệu theo cách phản ánh production; tránh tạo dữ liệu ngay trong method benchmark nếu việc tạo dữ liệu không thuộc operation cần đo.

## 16. Tránh tự viết vòng lặp đo thời gian

Mẫu code sau dễ cho kết quả sai:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    operation();
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

Vòng lặp thủ công có thể bị ảnh hưởng bởi loop optimization, dead-code elimination, OSR, constant folding và cách chia chi phí giữa các lần gọi. Nếu operation rất nhỏ, overhead của timer và vòng lặp còn có thể lớn hơn operation.

`System.nanoTime()` vẫn phù hợp để đo khoảng thời gian trong ứng dụng và test integration ở mức thô; vấn đề là dùng nó trong một harness tự viết để kết luận microbenchmark. Dùng JMH cho microbenchmark.

## 17. Đo cold start bằng process độc lập

Cold start cần được đo từ bên ngoài process hoặc bằng một harness quản lý vòng đời process:

1. Ghi timestamp trước khi yêu cầu tạo process.
2. Khởi chạy JVM với command line và môi trường đã xác định.
3. Ứng dụng phát tín hiệu readiness khi đã đáp ứng tiêu chí phục vụ.
4. Harness ghi timestamp khi nhận readiness.
5. Lặp lại nhiều lần bằng process mới và báo cáo phân phối.

Định nghĩa readiness rõ ràng. Nếu service mở port trước khi tải model hoặc kết nối database, “port opened” có thể chưa phải “ready for production traffic”.

## 18. Cold cache và warm cache của hệ điều hành

Process mới không đồng nghĩa toàn bộ môi trường đều cold. OS page cache, file cache, DNS cache, container image layer và các dịch vụ ngoài có thể đã được làm nóng bởi lần chạy trước.

Nếu mục tiêu là startup trong môi trường vận hành bình thường, đo theo trạng thái cache thường gặp ở production. Nếu mục tiêu là cold-start nghiêm ngặt, phải mô tả rõ cách tạo trạng thái cold và chi phí của thao tác đó. Không gọi một lần chạy process mới là cold boot nếu không kiểm soát cache liên quan.

## 19. Class Data Sharing và startup

Class Data Sharing (CDS) cho phép JVM dùng archive class metadata được tạo trước để giảm một phần chi phí class loading và startup. Các runtime hiện đại hỗ trợ CDS; cách tạo và dùng archive phụ thuộc JDK và cách đóng gói ứng dụng.

Khi benchmark startup, ghi lại CDS có bật hay không và archive nào được dùng. Không so sánh một lần chạy có CDS với lần khác không có CDS rồi kết luận chênh lệch chỉ do thay đổi code ứng dụng.

## 20. JIT compilation và startup có thể đánh đổi

Tối ưu steady-state có thể cần thời gian profile và compilation, trong khi một ứng dụng chạy ngắn hoặc serverless có thể kết thúc trước khi hưởng lợi từ JIT tối ưu. Ngược lại, tắt hoặc hạn chế JIT để giảm startup có thể làm giảm throughput dài hạn.

Không có một cấu hình compiler tối ưu cho mọi mục tiêu. Đo riêng:

- Thời gian process đến readiness.
- Thời gian xử lý các request đầu tiên.
- Throughput/latency sau warm-up.
- CPU và allocation trong giai đoạn startup.

Sau đó chọn cấu hình dựa trên SLA thực tế, không dựa vào một con số benchmark đơn lẻ.

## 21. Tải nền trong JVM

Ngay cả khi benchmark chỉ chạy một operation, JVM còn có các công việc nền:

- JIT compiler thread biên dịch code.
- Garbage collector thread thực hiện collection.
- Reference processing và cleaner thread xử lý tham chiếu/tài nguyên.
- Application executor, scheduler và background worker.
- JFR, logging, metrics exporter và agent giám sát.

Các hoạt động này có thể tranh CPU, memory bandwidth, cache và lock với thread benchmark. Một spike latency có thể đến từ compilation hoặc GC thay vì operation đang đo.

## 22. Tải nền từ hệ điều hành và môi trường chạy

Nhiễu không chỉ đến từ JVM:

| Nguồn nhiễu | Tác động |
| --- | --- |
| Process khác dùng CPU | Giảm CPU time dành cho benchmark |
| CPU frequency scaling và thermal throttling | Tần số CPU thay đổi theo nhiệt độ và chính sách nguồn |
| Container CPU quota/throttling | Thread có thể bị giới hạn dù host còn CPU |
| Memory pressure và swapping | Tăng page fault và độ trễ truy cập |
| NUMA placement | Chi phí truy cập memory khác nhau theo node |
| Disk/network activity | Cạnh tranh I/O và scheduler |
| VM/hypervisor contention | Tài nguyên vật lý không ổn định giữa các lần chạy |

Ghi lại môi trường và theo dõi CPU throttling, memory pressure khi benchmark trong container hoặc cloud.

## 23. GC và allocation làm lệch phép đo

Workload cấp phát object có thể kích hoạt GC trong lúc đo. Một iteration có collection pause hoặc concurrent GC activity có thể có latency khác hẳn iteration còn lại.

Không loại bỏ mọi iteration có GC chỉ để làm kết quả đẹp hơn. Trước hết xác định GC có thuộc hành vi workload cần đo không. Với microbenchmark operation thuần, có thể thiết kế workload kiểm soát allocation; với benchmark service, GC là một phần của hiệu năng end-to-end và cần được ghi nhận.

Kết hợp số liệu latency với allocation rate, GC count/time, heap usage và JFR để giải thích spike.

## 24. Dùng Java Flight Recorder để quan sát

Java Flight Recorder (JFR) ghi sự kiện runtime như CPU sample, allocation, GC, thread park, lock contention và một số sự kiện compiler tùy runtime/cấu hình.

Có thể khởi chạy recording khi chạy ứng dụng:

```text
java -XX:StartFlightRecording=filename=run.jfr,settings=profile -jar app.jar
```

Hoặc dùng công cụ JDK như `jcmd` để điều khiển recording trên process đang chạy, nếu runtime và quyền truy cập cho phép. JFR giúp trả lời liệu benchmark đang chịu tác động từ GC, compilation, lock contention hay CPU saturation.

JFR là công cụ chẩn đoán; recording có overhead và cấu hình profile có thể ảnh hưởng kết quả. Với phép đo chính thức, giữ cấu hình profiling nhất quán hoặc chạy một lượt profiling riêng sau khi đã xác định vấn đề.

## 25. Quan sát class loading và JIT compilation

Trên HotSpot hiện đại, unified logging có thể hỗ trợ quan sát class loading và JIT compilation:

```text
java -Xlog:class+load=info -jar app.jar
java -Xlog:jit+compilation=debug -jar app.jar
```

Tag và mức log cụ thể phụ thuộc JVM; ví dụ trên dành cho HotSpot có unified logging. Logging chi tiết tạo thêm I/O và CPU overhead, vì vậy nên dùng để điều tra, không mặc định bật trong phép đo hiệu năng cuối cùng.

## 26. Đọc kết quả theo phân phối, không chỉ trung bình

Latency thường có phân phối lệch và có outlier. Báo cáo nên gồm:

- Số fork, số warm-up iteration và measurement iteration.
- Mean hoặc throughput phù hợp với benchmark mode.
- Median và percentile như p90, p95, p99 khi có đủ mẫu.
- Độ phân tán giữa các fork.
- Các spike GC/compilation hoặc lần chạy bất thường.
- Khoảng tin cậy hoặc phương pháp thống kê của harness khi phù hợp.

Không chọn bỏ outlier tùy tiện. Nếu loại mẫu, phải có quy tắc định trước và giải thích nguyên nhân ngoại lệ.

## 27. Kiểm soát môi trường benchmark

Để so sánh hai phiên bản code có ý nghĩa:

1. Dùng cùng JDK vendor/version và JVM flags, trừ biến cần kiểm tra.
2. Dùng cùng phần cứng, CPU quota, memory limit và OS image.
3. Tránh chạy nhiều benchmark nặng đồng thời trên cùng host.
4. Giữ workload, input, dataset và concurrency giống nhau.
5. Ghi commit, build, dependency và cấu hình.
6. Chạy nhiều fork/process độc lập.
7. Ghi nhiệt độ, CPU frequency hoặc throttling nếu môi trường cung cấp.
8. Lặp lại thí nghiệm khi có biến động lớn giữa các fork.

Nếu so sánh hai cấu hình, thay đổi từng yếu tố để có thể quy kết nguyên nhân. Khi cần kiểm tra tương tác giữa nhiều yếu tố, dùng ma trận thí nghiệm thay vì thay nhiều flag cùng lúc rồi suy đoán.

## 28. Quy trình benchmark đề xuất

```text
Xác định mục tiêu
       |
       v
Chọn cold start hay steady state
       |
       v
Định nghĩa workload và readiness
       |
       v
Kiểm soát JDK, flags, phần cứng và tải nền
       |
       v
Chạy warm-up đại diện (nếu đo steady state)
       |
       v
Chạy nhiều measurement iteration và fork
       |
       v
Ghi latency/throughput + GC/JIT/CPU context
       |
       v
Phân tích phân phối, kiểm tra nhiễu
       |
       v
Lặp lại và báo cáo giới hạn
```

## 29. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Đo ngay lần gọi đầu rồi đại diện cho steady state | Trộn class loading, initialization và JIT warm-up | Tách cold-start và steady-state |
| Warm-up bằng workload khác | Profile và cache không đại diện | Dùng cùng đường xử lý với phép đo |
| Tự viết vòng lặp `nanoTime()` để đo operation rất nhỏ | Dễ bị tối ưu vòng lặp và dead-code elimination | Dùng JMH |
| Không dùng fork | Trạng thái JVM từ benchmark trước ảnh hưởng lần sau | Chạy nhiều fork độc lập |
| Không tiêu thụ kết quả | JIT có thể loại bỏ phép tính | Return result hoặc dùng Blackhole |
| Chỉ báo cáo mean | Che khuất tail latency và độ phân tán | Báo median/percentile và kết quả từng fork |
| Bỏ iteration có GC tùy ý | Làm sai lệch workload | Định nghĩa quy tắc xử lý trước |
| Chạy benchmark song song không kiểm soát | Các phép đo tranh tài nguyên | Cô lập tài nguyên hoặc ghi nhận concurrency |
| So sánh JDK/flags khác nhau mà không ghi lại | Không xác định được nguyên nhân | Ghi đầy đủ runtime configuration |
| Nhầm process mới với cold OS cache | Cache hệ điều hành vẫn có thể nóng | Mô tả và kiểm soát cache state |
| Dùng JMH để đo toàn bộ startup service | Harness không đại diện process lifecycle | Dùng external process harness cho startup |

## 30. Bài thực hành

### Bài 1: Chọn loại phép đo

**Câu hỏi:** Cần đo thời gian từ lúc supervisor spawn JVM đến khi HTTP health endpoint báo ready. Có nên bỏ warm-up iteration như benchmark steady-state không?

**Đáp án:** Không. Đây là cold-start/readiness latency; mỗi mẫu phải đo process startup theo tiêu chí readiness. Ghi rõ cache state và chạy nhiều process độc lập.

### Bài 2: JIT warm-up

**Câu hỏi:** Một operation nhanh dần qua vài iteration đầu. Có thể kết luận JIT là nguyên nhân duy nhất không?

**Đáp án:** Không. JIT là một khả năng, nhưng class loading, cache ứng dụng, CPU frequency và GC cũng có thể góp phần. Dùng JFR/log phù hợp để điều tra.

### Bài 3: Chọn warm-up workload

**Câu hỏi:** Benchmark JSON parser nhưng warm-up chỉ chạy phép cộng số nguyên. Điều gì có thể xảy ra?

**Đáp án:** Class, allocation path và profile của parser chưa được làm nóng; kết quả measurement có thể vẫn chịu chi phí ban đầu.

### Bài 4: Dead-code elimination

**Câu hỏi:** Benchmark gọi một method nhưng bỏ kết quả trả về. Vì sao kết quả có thể không đáng tin?

**Đáp án:** JIT có thể loại bỏ phép tính nếu không có side effect quan sát được. Dùng return value hoặc JMH Blackhole.

### Bài 5: Tải nền

**Câu hỏi:** Một fork có p99 cao và JFR cho thấy GC activity trùng thời điểm. Có nên xóa fork đó khỏi báo cáo ngay không?

**Đáp án:** Không. Xác định GC có thuộc workload và điều kiện chạy hợp lệ không; báo cáo sự kiện, lặp lại theo quy tắc định trước và không loại mẫu tùy tiện.

### Bài 6: So sánh cấu hình JVM

**Câu hỏi:** Muốn biết một JVM flag có cải thiện throughput không. Nên thay đổi bao nhiêu biến cùng lúc?

**Đáp án:** Bắt đầu bằng một biến, giữ workload và môi trường còn lại ổn định, chạy nhiều fork rồi so sánh phân phối. Sau đó mới kiểm tra tương tác nếu cần.

## 31. Quy tắc áp dụng trong Java hiện đại

1. Tách cold-start latency khỏi steady-state throughput/latency.
2. Xác định rõ process start, application ready và workload completion.
3. Hiểu JIT, tiered compilation, profile, OSR và deoptimization khi diễn giải kết quả.
4. Warm-up bằng workload đại diện; không dùng một số iteration cố định cho mọi ứng dụng.
5. Dùng JMH cho microbenchmark và cấu hình warm-up, measurement, fork tường minh.
6. Dùng return value hoặc Blackhole để tránh dead-code elimination; tránh vòng lặp đo thủ công.
7. Đo startup bằng process độc lập và readiness signal; mô tả OS cache/CDS state.
8. Ghi nhận JDK, JVM flags, phần cứng, container quota và workload.
9. Xem GC, JIT compiler, thread nền và OS process là nguồn nhiễu có thể quan sát.
10. Dùng JFR và logging chẩn đoán trong lượt điều tra; giữ cấu hình profiling nhất quán khi so sánh.
11. Báo cáo phân phối, percentile, fork và giới hạn; không bỏ outlier tùy tiện.
12. Lặp lại thí nghiệm có kiểm soát trước khi kết luận thay đổi hiệu năng.

Một phép đo JVM đáng tin cậy bắt đầu từ việc xác định đúng loại hiệu năng cần đo. Khi tách startup khỏi steady state, hiểu tác động của JIT và warm-up, kiểm soát tải nền và dùng harness phù hợp, kết quả benchmark sẽ phản ánh workload rõ ràng hơn và có thể lặp lại để hỗ trợ quyết định tối ưu.

## Tài liệu tham khảo

- [OpenJDK JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh)
- [Java Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/25/jfapi/)
- [Java Launcher — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [jcmd — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [HotSpot VM Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#advanced-runtime-options-for-java)
