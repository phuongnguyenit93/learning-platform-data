# Đánh giá tối ưu bằng dữ liệu thay cho dùng cấu hình mặc định từ JDK cũ

## 1. Tối ưu JVM bắt đầu từ mục tiêu đo được

Hiệu năng JVM không phải một con số duy nhất. Một dịch vụ có thể đạt throughput cao nhưng p99 latency xấu; một batch job có thể hoàn tất nhanh nhưng dùng quá nhiều RAM; một ứng dụng có startup tốt nhưng giảm throughput sau thời gian chạy dài. Trước khi thay đổi JVM flag hoặc cấu trúc code, cần xác định mục tiêu vận hành cụ thể.

Các mục tiêu thường gặp:

- Latency: thời gian xử lý request, đặc biệt p95 và p99.
- Throughput: số request, message hoặc job hoàn thành trong một đơn vị thời gian.
- CPU: mức sử dụng CPU của process và mức throttling của container.
- Memory: heap, native memory, RSS và giới hạn container.
- Garbage collection: tần suất, pause, allocation rate và thời gian concurrent.
- Startup: thời gian từ lúc khởi chạy đến khi sẵn sàng nhận tải.
- Stability: độ biến động, lỗi, queue growth và khả năng duy trì hiệu năng theo thời gian.

Một tối ưu chỉ có ý nghĩa khi cải thiện mục tiêu đã chọn mà không làm vi phạm các mục tiêu còn lại. Chẳng hạn giảm p99 bằng cách tăng heap có thể làm process vượt memory limit; tăng thread có thể cải thiện concurrency nhưng gây context switching và contention.

## 2. Vì sao không nên sao chép cấu hình từ JDK cũ?

JVM hiện đại có ergonomics để chọn heap, collector, compiler và các tham số runtime dựa trên phiên bản, phần cứng, kiến trúc và môi trường triển khai. Các mặc định đã thay đổi qua nhiều thế hệ JDK. Cấu hình từng phù hợp với một ứng dụng Java cũ không tự động phù hợp với runtime hiện nay.

Một bộ flag cũ có thể:

- Ghi đè lựa chọn mặc định đã được cải thiện trong JDK mới.
- Chọn collector không còn phù hợp hoặc không còn được hỗ trợ.
- Giả định heap, CPU và RAM host mà container hiện tại không có.
- Tạo pause, allocation hoặc native memory pressure ngoài dự kiến.
- Làm ứng dụng phụ thuộc vào chi tiết triển khai của một vendor/JDK cụ thể.

Cách tiếp cận hiện đại là bắt đầu từ một JDK còn được hỗ trợ, dùng cấu hình mặc định của runtime làm baseline, thu thập số liệu rồi thay đổi từng yếu tố có giả thuyết rõ ràng. Mọi flag cần được ghi nhận cùng vendor, version, kiến trúc và giới hạn tài nguyên.

## 3. Đặt baseline trước khi tối ưu

Baseline là tập số liệu mô tả hành vi của ứng dụng trước khi thay đổi. Không có baseline, nhóm phát triển không thể xác định thay đổi có cải thiện hay chỉ trùng với biến động tải.

Một baseline hữu ích nên ghi:

| Nhóm | Số liệu cần lưu |
| --- | --- |
| Workload | Request mix, concurrency, payload size, arrival rate |
| Latency | p50, p95, p99, timeout và error rate |
| Throughput | Request/second hoặc job/second |
| CPU | Process CPU, container CPU usage và throttling |
| Memory | Heap used/committed/max, RSS, container memory |
| GC | Collector, collection count, pause distribution, allocation rate |
| Threads | Live threads, queue depth, blocked/waiting và executor saturation |
| Runtime | JDK vendor/version, flags, OS, architecture và container limit |

Baseline cần chạy đủ lâu để bao phủ warmup, tải ổn định và những chu kỳ GC có ý nghĩa. Với workload có tính chu kỳ, cần đo qua nhiều chu kỳ thay vì lấy một snapshot ngắn.

## 4. Viết giả thuyết trước khi thay đổi

Một thử nghiệm hiệu năng nên bắt đầu bằng câu hỏi có thể kiểm chứng. Ví dụ:

- p99 tăng khi allocation rate tăng; giả thuyết là object allocation trong một đường xử lý đang tạo áp lực GC.
- CPU thấp nhưng latency cao; giả thuyết là request đang chờ I/O hoặc lock.
- RSS tăng trong khi heap ổn định; giả thuyết là native memory, direct buffer hoặc thread stack tăng.
- Throughput không tăng khi thêm worker; giả thuyết là downstream hoặc CPU quota đã bão hòa.

Mỗi thử nghiệm nên chỉ thay đổi một nhóm biến đủ nhỏ để giải thích kết quả. Nếu cùng lúc đổi JDK, collector, heap, thread pool và code, rất khó xác định yếu tố nào tạo ra khác biệt.

Ghi trước kết quả mong đợi, metric quyết định, điều kiện dừng và cách rollback. Nếu dữ liệu không ủng hộ giả thuyết, loại bỏ giả thuyết hoặc thiết kế phép đo tốt hơn thay vì tiếp tục tăng flag.

## 5. Tạo workload đại diện cho production

Benchmark chỉ có giá trị khi workload gần với cách ứng dụng thực sự được sử dụng. Một test chỉ gửi một loại request nhỏ có thể bỏ qua payload lớn, cache miss, truy vấn chậm, retry hoặc concurrency cao.

Workload nên phản ánh:

- Phân bố request theo loại và kích thước.
- Arrival rate, concurrency và burst.
- Tỷ lệ cache hit/miss.
- Hành vi dependency như database, HTTP service và message broker.
- Tỷ lệ lỗi, retry và timeout.
- Dữ liệu đủ lớn để thể hiện working set thực tế.
- Thời gian chạy đủ dài để quan sát warmup, GC và memory retention.

Khi tạo tải, cần phân biệt mô hình open-loop và closed-loop. Open-loop phát request theo arrival rate đã định; closed-loop gửi request tiếp theo khi request trước hoàn tất. Closed-loop có thể che khuất latency tăng khi hệ thống bão hòa vì chính tốc độ phát tải giảm theo tốc độ xử lý. Chọn mô hình phù hợp mục tiêu và kiểm soát coordinated omission trong công cụ load test.

## 6. Đo latency bằng phân vị, không chỉ trung bình

Average latency có thể che khuất nhóm request chậm. Nếu phần lớn request nhanh nhưng một tỷ lệ nhỏ bị pause hoặc chờ dependency, người dùng vẫn có thể gặp p99 cao.

Nên theo dõi:

- p50 để hiểu trải nghiệm điển hình.
- p95 và p99 để thấy tail latency.
- Maximum như tín hiệu bổ sung, không dùng một mình vì nhạy với outlier.
- Timeout và error rate để phát hiện request không hoàn tất.
- Histogram theo endpoint hoặc loại workload với cardinality được kiểm soát.

Không tính percentile bằng cách lấy average của các percentile ở từng instance. Muốn tổng hợp đúng, dùng histogram buckets hoặc raw observations theo cách backend hỗ trợ. Luôn ghi rõ cửa sổ thời gian và số lượng mẫu; p99 từ vài chục request không có độ tin cậy như p99 từ hàng triệu request.

## 7. Phân biệt CPU time và wall-clock time

Wall-clock time là thời gian thực tế trôi qua từ lúc bắt đầu đến lúc hoàn tất. CPU time là thời gian CPU thực sự chạy thread hoặc process. Hai đại lượng giúp phân biệt compute-bound với wait-bound.

Một request có wall time 500 ms nhưng CPU time 20 ms có thể đang chờ database, network, lock hoặc queue. Tối ưu JIT hoặc tăng CPU sẽ ít tác dụng nếu phần lớn thời gian nằm ngoài CPU.

Trong code kiểm tra đơn giản, dùng System.nanoTime() để đo elapsed time vì method này phù hợp đo khoảng thời gian đơn điệu:

~~~java
long started = System.nanoTime();

service.executeOneOperation();

long elapsedNanos = System.nanoTime() - started;
System.out.println("Elapsed nanos: " + elapsedNanos);
~~~

Đoạn code chỉ minh họa đo thời gian của một thao tác trong diagnostic/test path. Nó không phải benchmark microbenchmark: JIT warmup, dead-code elimination, tải nền và số lần lặp có thể làm kết quả sai lệch. Với benchmark Java, dùng JMH.

## 8. Dùng JMH cho microbenchmark

JMH là harness benchmark dành cho JVM, được phát triển riêng và không phải API tích hợp trong JDK. Nó xử lý warmup, measurement iteration, fork, kết quả và một số rủi ro phổ biến khi benchmark code Java.

Ví dụ benchmark lookup trên map:

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class LookupBenchmark {
    private Map<Integer, String> values;

    @Setup(Level.Trial)
    public void setup() {
        values = new HashMap<Integer, String>();
        values.put(Integer.valueOf(42), "answer");
    }

    @Benchmark
    public String lookup() {
        return values.get(Integer.valueOf(42));
    }
}
~~~

JMH cần dependency và annotation processor theo hướng dẫn của phiên bản JMH đang dùng. Benchmark method trả kết quả để harness tiêu thụ; với kết quả phức tạp có thể dùng Blackhole.

Không tự viết vòng lặp hàng triệu lần quanh method rồi đo một lần bằng nanoTime(). Cách đó dễ bị JIT tối ưu ngoài dự kiến, không tách warmup, không tạo fork độc lập và chịu ảnh hưởng của code xung quanh.

## 9. Cấu hình benchmark có thể làm kết quả sai

Các lỗi thường gặp khi benchmark:

- Không warmup khiến đo cả thời gian JIT compilation.
- Chỉ chạy một fork nên chịu ảnh hưởng trạng thái JVM cụ thể.
- Dữ liệu quá nhỏ khiến benchmark đo cache behavior không giống production.
- Kết quả không được sử dụng nên JIT có thể loại bỏ công việc.
- Đưa setup vào benchmark method làm đo cả khởi tạo.
- Dùng shared mutable state không giống workload thật.
- Chạy benchmark đồng thời với test khác gây tranh chấp CPU.
- So sánh hai bản build với JDK hoặc flags khác nhau mà không ghi nhận.

Dùng nhiều fork và iteration phù hợp, tách setup bằng annotation Setup, chọn state scope đúng và xem phân bố kết quả. Benchmark micro chỉ trả lời một câu hỏi hẹp; cần xác nhận cải thiện trong integration/load test trước khi đưa ra quyết định production.

## 10. Tách startup performance khỏi steady-state performance

JVM có JIT compiler và runtime optimization. Một ứng dụng có thể khởi động chậm hơn nhưng đạt throughput cao sau warmup; một ứng dụng cần scale-out nhanh có thể ưu tiên startup time hơn steady-state throughput.

Hai mục tiêu cần phép đo khác nhau:

| Startup | Steady state |
| --- | --- |
| Time to first request | Throughput ổn định |
| Time to readiness | p95/p99 latency |
| Class loading và initialization | CPU và allocation rate |
| Dependency connection setup | GC và memory behavior |
| JIT warmup cost | Code đã được tối ưu bởi JIT |

Đo cold start bằng process mới và môi trường nhất quán. Đo steady state sau warmup đủ lâu. Không trộn số liệu của hai giai đoạn vào cùng một average vì kết luận sẽ khó diễn giải.

Với workload serverless, CLI hoặc autoscaling nhanh, startup có thể là mục tiêu chính. Với service chạy lâu, throughput và tail latency thường quan trọng hơn; quyết định phải theo SLO thực tế.

## 11. Hiểu JIT compilation và warmup

HotSpot có thể biên dịch bytecode thành native code sau khi quan sát hành vi thực thi. Tiered compilation, inlining, profiling và các tối ưu hóa runtime giúp code nóng chạy nhanh hơn theo thời gian.

Hiệu năng có thể thay đổi khi:

- Method trở thành hot và được biên dịch.
- JIT quyết định inline method.
- Escape analysis cho phép loại bỏ allocation hoặc lock trong một số trường hợp.
- Assumption của compiler không còn đúng và code bị deoptimize.
- Workload thay đổi làm profile runtime khác trước.

Không mặc định tắt tiered compilation hoặc thay đổi compiler flags để "làm nóng nhanh hơn". Trước tiên dùng JFR hoặc profiler để xác định thời gian compilation, deoptimization và hotspot. Với ứng dụng cần startup nhanh, xem xét CDS hoặc chiến lược triển khai phù hợp runtime, sau đó đo lại cả startup lẫn steady state.

## 12. Bắt đầu từ collector mặc định hiện hành

Collector mặc định là baseline hợp lý vì JVM đã chọn theo runtime và môi trường. Trên HotSpot server-class VM, G1 trở thành collector mặc định từ JDK 9; default có thể khác theo vendor, kiến trúc hoặc cấu hình runtime khác.

Không ép một collector chỉ vì một bài viết cũ nói nó nhanh nhất. Lựa chọn phụ thuộc:

- Heap size và working set.
- Throughput mục tiêu.
- Pause latency và tail latency.
- Tỷ lệ allocation và object lifetime.
- CPU quota và memory limit.
- Khả năng chấp nhận concurrent CPU usage.
- Phiên bản JDK và collector được vendor hỗ trợ.

G1 là lựa chọn cân bằng phổ biến trong HotSpot. ZGC hướng tới pause thấp trên heap lớn; Generational ZGC trở thành chế độ mặc định của ZGC từ JDK 23. Shenandoah có trên một số bản phân phối JDK. Đây là thông tin theo runtime/version, không phải khẳng định mọi JDK đều có cùng collector hoặc cùng mặc định.

## 13. Chọn GC theo mục tiêu thay vì theo tên gọi

Một quy trình đánh giá collector nên giữ nguyên workload và giới hạn tài nguyên:

1. Đo baseline với collector mặc định.
2. Ghi throughput, p99, CPU, allocation rate, heap occupancy và pause distribution.
3. Thử collector khác chỉ khi baseline có vấn đề được quan sát.
4. Giữ nguyên heap budget, workload và các biến khác.
5. Đo đủ lâu để bao phủ chu kỳ GC và tải ổn định.
6. So sánh cả latency, throughput lẫn CPU/memory overhead.
7. Chạy lại trên môi trường gần production trước khi triển khai.

Collector giảm pause có thể dùng thêm CPU để chạy concurrent work; throughput có thể thay đổi. Collector tối ưu throughput có thể tạo pause dài hơn. Không có collector thắng trên mọi workload.

Đừng chỉ so sánh tổng GC time. Hãy xem pause distribution, concurrent phase, allocation rate và ứng dụng latency cùng thời điểm để hiểu tác động thực tế.

## 14. Đọc GC log bằng unified logging trên JDK hiện đại

Từ JDK 9, unified logging cung cấp cách cấu hình log GC và safepoint thống nhất. Ví dụ bật log vào file:

~~~text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
~~~

Có thể dùng cùng tham số trong lệnh khởi chạy ứng dụng:

~~~text
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar service.jar
~~~

Đây là cú pháp unified logging của JDK 9+. Trên runtime khác, hãy kiểm tra tài liệu đúng phiên bản thay vì copy tham số từ một JDK không tương thích.

Khi đọc log, đối chiếu thời điểm GC với latency, throughput, CPU và allocation. Xem loại collection, pause duration, heap before/after và safepoint. Không kết luận ứng dụng chậm chỉ vì có nhiều dòng GC; cần xác định GC có tương quan với request latency hay không.

## 15. Dùng JFR để tìm nguyên nhân trong runtime

Java Flight Recorder (JFR) ghi event về JVM và ứng dụng, ví dụ GC, allocation, thread scheduling, lock contention, I/O và compilation tùy JDK cùng cấu hình recording. JFR được tích hợp trong các JDK hiện đại; khả năng event và cách điều khiển phụ thuộc phiên bản runtime.

Có thể bắt đầu recording có thời hạn bằng công cụ jcmd:

~~~text
jcmd <pid> JFR.start name=performance settings=profile duration=120s filename=performance.jfr
jcmd <pid> JFR.check
~~~

Khi recording chạy không có duration cố định, có thể dump hoặc stop theo nhu cầu:

~~~text
jcmd <pid> JFR.dump name=performance filename=performance.jfr
jcmd <pid> JFR.stop name=performance
~~~

Profile recording vẫn có overhead và tạo file chứa thông tin runtime nhạy cảm. Dùng thời lượng, event và stack trace có mục tiêu; bảo vệ file recording như dữ liệu vận hành nội bộ. Không bật mọi event chi tiết cao vô thời hạn trên production.

## 16. Dùng jcmd để kiểm tra trạng thái JVM

jcmd là công cụ chẩn đoán đi kèm JDK. Một số lệnh hữu ích trên runtime hỗ trợ:

~~~text
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> Thread.print -l
~~~

Các lệnh cho biết runtime version, command line, flags, heap information và thread state. Lệnh khả dụng và output thay đổi theo JDK/vendor; xem danh sách trợ giúp jcmd của đúng runtime để biết lệnh hiện hành.

Không chạy thread dump liên tục như metric thường trực. Thread print có thể tạo lượng dữ liệu lớn và chỉ phản ánh một snapshot. Dùng khi có tín hiệu nghẽn, giữ timestamp và đối chiếu nhiều nguồn dữ liệu.

## 17. Phân biệt heap với toàn bộ memory budget

-Xmx giới hạn heap tối đa, không phải giới hạn tổng bộ nhớ process. Một JVM còn dùng:

- Metaspace và class metadata.
- Code cache cho native code được JIT biên dịch.
- Thread stack cho từng thread.
- Direct buffer và native allocation.
- GC structures, compiler và runtime internal data.
- Native library, agent và thư viện bên thứ ba.
- Memory mapping và vùng native khác.

Trong container, tổng memory của process cần nằm trong memory limit cùng headroom phù hợp. Nếu chỉ đặt -Xmx bằng container memory limit, process có thể bị kill dù heap chưa đầy.

Phân bổ memory budget dựa trên workload, số thread, direct buffer, metaspace, agent và native usage thực tế. Đo RSS/container current usage song song với heap. Không dùng một tỷ lệ cố định cho mọi ứng dụng.

## 18. Container awareness và CPU quota

JVM hiện đại có thể nhận biết giới hạn CPU và memory của container, nhưng hành vi phụ thuộc phiên bản JDK, vendor và môi trường container. HotSpot có container support từ JDK 10; một số bản cập nhật JDK 8 đã backport khả năng này.

Trong container, Runtime.getRuntime().availableProcessors() có thể phản ánh CPU mà JVM nhìn thấy theo quota/cpuset khi container awareness được hỗ trợ. Không mặc định giá trị đó luôn bằng số core của host.

Đối chiếu:

- CPU quota và cpuset được cấp.
- Số processor JVM nhận biết.
- CPU throttling và thời gian chờ scheduler.
- Memory limit và current usage.
- Process CPU, RSS và heap.

Nếu cần ghi đè số CPU mà JVM sử dụng để tính ergonomics, -XX:ActiveProcessorCount có trên các runtime hiện đại hỗ trợ option này; chỉ dùng khi đã xác định JVM nhận diện sai giới hạn hoặc môi trường cần kiểm soát cụ thể. Ghi lại lý do và xác minh trên JDK mục tiêu.

## 19. Theo dõi native memory khi heap không giải thích được RSS

Khi heap ổn định nhưng RSS tăng, cần kiểm tra native memory. HotSpot Native Memory Tracking (NMT) có thể phân loại một số vùng native do JVM quản lý.

NMT phải được bật khi khởi động JVM, ví dụ:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Sau đó có thể truy vấn:

~~~text
jcmd <pid> VM.native_memory summary
~~~

NMT có overhead và không theo dõi mọi native allocation do thư viện bên ngoài thực hiện. Nó không thay thế số liệu RSS hoặc công cụ hệ điều hành. Bật trên môi trường thử nghiệm trước, đo overhead và chỉ dùng mức detail cao khi cần điều tra.

Nếu native memory tăng mà NMT không giải thích, kiểm tra direct buffers, JNI/native libraries, memory mapping và agent bên thứ ba bằng công cụ phù hợp.

## 20. Tìm CPU hotspot bằng profiling

CPU profiler giúp xác định method hoặc call path tiêu tốn CPU. Sampling profiler thường lấy mẫu stack theo thời gian; nó không ghi mọi lời gọi nhưng có thể chỉ ra hotspot với chi phí thấp hơn instrumentation toàn bộ method.

Quy trình:

1. Ghi profile trong khoảng tải đại diện.
2. Phân biệt application code, JIT/compiler, GC và runtime threads.
3. Xem top methods và call tree.
4. Đối chiếu với request type và latency.
5. Tối ưu một hotspot có tác động rõ.
6. Chạy lại cùng workload để xác nhận.

JFR cung cấp một số event và stack profiling. Công cụ ngoài JDK như async-profiler có thể bổ sung CPU, allocation, lock và native profiling tùy hệ điều hành/quyền truy cập. Công cụ ngoài cần được kiểm tra tương thích JDK và bảo mật trước khi dùng production.

Không tối ưu method chỉ vì nó đứng đầu một profile ngắn nếu workload không đại diện. Hotspot thay đổi theo request mix, warmup và tải.

## 21. Allocation rate và object lifetime

Allocation rate cao có thể làm GC hoạt động thường xuyên hơn, nhưng không phải mọi allocation đều là vấn đề. JVM có thể cấp phát object rất nhanh; vấn đề xuất hiện khi allocation vượt khả năng xử lý hoặc object sống lâu làm tăng pressure lên vùng heap.

Cần phân biệt:

- Allocation rate: lượng bộ nhớ object được cấp phát trong một đơn vị thời gian.
- Live set: object còn reachable tại một thời điểm.
- Promotion: object sống đủ lâu chuyển sang vùng/đời sống khác tùy collector.
- Retention: object còn được giữ bởi reference từ application.
- Native allocation: memory không nằm trong Java heap.

Dùng JFR hoặc profiler để tìm allocation call site, loại object và stack trace có ý nghĩa. Chỉ giảm allocation khi profile cho thấy nó ảnh hưởng CPU, GC hoặc latency. Tránh tái sử dụng object một cách phức tạp nếu nó làm code khó hiểu hoặc tạo contention lớn hơn.

## 22. Lock contention và thread pool saturation

Thêm thread không luôn tăng throughput. Nếu worker tranh chấp cùng lock, queue hoặc dependency, số thread lớn hơn có thể tăng context switching, memory footprint và tail latency.

Theo dõi:

- Active thread và pool size.
- Queue depth và thời gian chờ queue.
- Rejected task, timeout và cancellation.
- Blocked/waiting thread cùng lock owner.
- CPU time so với wall-clock time.
- Downstream connection pool saturation.

ThreadMXBean, JFR và thread dump giúp tìm contention khi được dùng có kiểm soát. Nếu executor queue tăng liên tục, cần tìm bottleneck downstream hoặc giới hạn concurrency thay vì chỉ tăng pool size.

Đặt giới hạn cho queue và concurrency để backpressure có thể xảy ra sớm, có kiểm soát. Queue không giới hạn thường biến overload thành memory growth và latency kéo dài.

## 23. Virtual threads trong workload blocking I/O

Virtual threads được chuẩn hóa từ Java 21. Chúng giúp phục vụ nhiều tác vụ blocking I/O với mô hình thread-per-task mà không cần giữ một platform thread cho mỗi tác vụ đang chờ. Chúng không làm CPU-bound computation chạy nhanh hơn một cách tự động.

Có thể xem xét virtual threads khi:

- Workload có nhiều tác vụ đồng thời chờ network hoặc I/O.
- Code tuần tự theo từng request dễ bảo trì hơn reactive pipeline phức tạp.
- Dependency và connection pool có giới hạn concurrency rõ.
- Có metric để theo dõi số task, queue và downstream saturation.

Không tạo pool để tái sử dụng virtual thread như platform thread; mô hình thông thường là tạo virtual thread cho từng task và giới hạn tài nguyên downstream bằng semaphore/connection pool. CPU-bound task vẫn cần giới hạn song song theo CPU.

Hành vi pinning khi virtual thread bị giữ bởi monitor đã được cải thiện ở JDK 24; nếu chạy JDK 21-23, cần xem xét monitor pinning và event chẩn đoán phù hợp. Đây là khác biệt theo phiên bản, không phải quy tắc chung cho mọi runtime.

## 24. Tối ưu I/O và dependency trước khi chỉnh GC

Một service có thể chậm vì database, remote API, disk hoặc message broker. Nếu request chờ dependency, thay đổi heap hoặc collector có thể không cải thiện latency.

Hãy đo theo từng đoạn:

- Queue wait trước khi xử lý.
- Application CPU time.
- Database pool wait và query duration.
- Remote call duration và retry.
- Serialization/deserialization.
- Disk/network I/O.
- Response write time.

Trace phân tán và metric theo dependency giúp xác định đoạn chiếm phần lớn wall-clock time. Tối ưu query, connection reuse, payload, batching hoặc timeout có thể đem lại tác động lớn hơn một JVM flag.

Không tăng timeout hoặc retry vô hạn để che lỗi dependency. Retry có thể khuếch đại tải và tạo overload dây chuyền; cần budget, backoff và giới hạn concurrency.

## 25. Đánh giá thay đổi heap và sizing

Heap sizing ảnh hưởng GC, memory footprint và khả năng sống trong container. Thay đổi -Xms/-Xmx cần dựa trên live set, allocation rate, pause, headroom native và giới hạn triển khai.

Một số nguyên tắc:

- -Xmx là giới hạn heap, không phải process memory limit.
- -Xms ảnh hưởng heap ban đầu và có thể ảnh hưởng startup/commit behavior.
- Heap lớn hơn có thể giảm collection frequency nhưng tăng footprint và một số pause/scan cost.
- Heap quá nhỏ có thể tăng GC pressure hoặc allocation failure.
- Heap quá lớn có thể cạnh tranh RAM với native memory và container.
- So sánh trên cùng workload và cùng memory limit.

Không đặt một giá trị heap tuyệt đối cho mọi instance. Sizing phải tính đến số replica, giới hạn pod/container, số thread, direct buffers và khả năng burst. Kiểm tra cả khi scale-out để tổng memory cluster không vượt ngân sách.

## 26. Tối ưu code sau khi profile chỉ ra hotspot

Khi đã có hotspot cụ thể, xem xét những thay đổi có thể đo được:

- Tránh tạo object trung gian không cần thiết trong đường xử lý nóng.
- Chọn collection và thuật toán phù hợp kích thước dữ liệu.
- Giảm copy/serialization không cần thiết.
- Giảm lock scope và chia sẻ mutable state.
- Dùng batching khi giảm round trip mà không tăng latency quá mức.
- Đặt cache có giới hạn và chính sách eviction.
- Tránh blocking I/O trên executor dành cho tác vụ khác.
- Giảm logging đồng bộ ở hot path.

Không tối ưu bằng cách làm code khó đọc trước khi profile chứng minh lợi ích. Một thay đổi giảm nanosecond trong microbenchmark có thể không ảnh hưởng end-to-end latency nếu phần lớn thời gian nằm ở database hoặc network.

## 27. Theo dõi regression khi nâng cấp JDK

Nâng cấp JDK có thể thay đổi JIT, collector, TLS, library implementation, container ergonomics và default flags. Cần có benchmark và load test lặp lại trên từng JDK mục tiêu.

Quy trình nâng cấp:

1. Ghi baseline trên JDK hiện tại.
2. Chạy cùng build và workload trên JDK mới.
3. So sánh startup, throughput, p99, CPU, heap, RSS và GC.
4. Kiểm tra warning, removed/disabled options và default collector.
5. Kiểm tra library/agent compatibility.
6. Xác định regression bằng profile thay vì thêm flag ngẫu nhiên.
7. Rollout theo canary và theo dõi SLO.
8. Giữ khả năng rollback theo quy trình release.

Không mặc định JDK mới luôn nhanh hơn cho mọi workload, cũng không giữ runtime cũ chỉ vì một benchmark đơn lẻ. Đo trên workload thực tế và đánh giá cả hỗ trợ bảo mật, vận hành lẫn hiệu năng.

## 28. Đặt alert theo triệu chứng và SLO

Alert hiệu năng nên phản ánh tác động lên dịch vụ. CPU cao một mình có thể là trạng thái bình thường nếu throughput tốt và latency đạt SLO. Heap cao một snapshot cũng chưa đủ để kết luận sắp OOM.

Alert có thể kết hợp:

- p95/p99 vượt SLO trong một cửa sổ đủ dài.
- Error rate hoặc timeout tăng.
- Queue depth tăng liên tục.
- CPU throttling hoặc process saturation.
- Heap sau GC tăng qua nhiều chu kỳ.
- RSS tiến gần container limit.
- GC pause ảnh hưởng request latency.
- Executor rejected task hoặc connection pool exhaustion.

Đặt ngưỡng dựa trên baseline và capacity test. Dùng cửa sổ, hysteresis và mức độ cảnh báo phù hợp để tránh flapping. Mỗi alert nên có dashboard và runbook chỉ rõ bước điều tra tiếp theo.

## 29. Các lỗi thường gặp khi tối ưu JVM

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Sao chép bộ flag từ tài liệu JDK cũ | Ghi đè ergonomics hoặc dùng option không phù hợp | Dùng mặc định runtime hiện hành làm baseline |
| Đổi nhiều flag cùng lúc | Không biết yếu tố nào gây kết quả | Thay đổi từng biến có giả thuyết |
| Chỉ xem average latency | Bỏ sót tail latency | Theo dõi p95/p99 và histogram |
| Benchmark không warmup | Đo cả JIT compilation | Dùng JMH và warmup/fork phù hợp |
| Benchmark chỉ một lần | Kết quả nhiễu | Lặp iteration và xem phân bố |
| Chỉ xem heap | Bỏ qua native/RSS/container memory | Ghép JVM với OS/container metrics |
| Coi GC time là toàn bộ pause latency | Chẩn đoán sai | Dùng GC event/log/JFR |
| Tăng thread để chữa queue | Tăng contention và memory | Tìm bottleneck, giới hạn concurrency |
| Tăng heap bằng container limit | Process có thể bị OOM kill | Dành headroom cho native memory |
| Tối ưu code trước khi profile | Tăng độ phức tạp không có lợi ích | Profile hotspot trước |
| Bật profiling chi tiết vô hạn | Tạo overhead và dữ liệu nhạy cảm | Recording có mục tiêu và thời hạn |
| Chỉ benchmark micro | Bỏ qua dependency và workload thật | Xác nhận bằng load test end-to-end |

## 30. Bài tập thực hành

Một dịch vụ Java chạy trong container có p99 latency tăng sau khi nâng cấp JDK. CPU trung bình không cao, heap used sau GC tương đối ổn định, nhưng RSS tăng và queue của executor dài hơn trong giờ cao điểm. Nhóm vận hành đề xuất tăng heap và tăng số worker ngay lập tức.

**Câu hỏi:**

1. Vì sao CPU average thấp không chứng minh hệ thống không bị nghẽn?
2. Cần đo thêm wall-clock time và CPU time ở những đoạn nào?
3. Vì sao heap ổn định nhưng RSS vẫn có thể tăng?
4. Những thành phần native nào cần xem xét?
5. Làm thế nào xác định container CPU throttling và memory pressure?
6. Vì sao cần so sánh p95/p99 thay vì chỉ average?
7. Nên dùng JFR để tìm event nào?
8. Khi nào dùng thread dump hoặc profiler?
9. Vì sao queue tăng không đồng nghĩa cần tăng worker?
10. Cần kiểm tra downstream connection pool và dependency latency ra sao?
11. Vì sao phải chạy cùng workload trên JDK cũ và mới?
12. Khi nào thay collector là hợp lý?
13. Heap sizing cần dành headroom cho những thành phần nào?
14. Virtual threads có tự giải quyết CPU-bound bottleneck không?
15. Kết quả nào đủ để chấp nhận một thay đổi production?

### Đáp án định hướng

1. Request có thể chờ I/O, lock, queue hoặc dependency trong khi CPU không bận.
2. Đo queue wait, application CPU, database/network duration và response write time.
3. RSS bao gồm heap resident cùng native memory, thread stacks, direct buffers, code cache và runtime structures.
4. Direct/native buffers, JNI/native libraries, thread stacks, metaspace, code cache và agent.
5. Lấy CPU quota/throttling và memory current/limit từ container runtime/cgroup, đối chiếu process metrics.
6. Average che khuất nhóm request chậm và tail behavior.
7. GC, allocation, thread scheduling, lock contention, I/O và compilation tùy giả thuyết.
8. Khi metric cho thấy thread contention hoặc CPU hotspot cần phân tích stack/call tree.
9. Queue tăng có thể do downstream bão hòa; thêm worker có thể khuếch đại tải.
10. Theo dõi connection wait, query duration, remote call latency, retry và timeout.
11. Để cô lập tác động của runtime/compiler/collector và phát hiện regression.
12. Khi GC evidence cho thấy collector hiện tại không đáp ứng mục tiêu và thử nghiệm có kiểm soát chứng minh cải thiện.
13. Metaspace, code cache, thread stack, direct/native memory, GC/runtime structures và headroom OS.
14. Không; CPU-bound task vẫn bị giới hạn bởi CPU và cần giới hạn parallelism.
15. Thay đổi cải thiện mục tiêu đã định trong load test đại diện, không vi phạm SLO/memory/security, có canary và rollback.

## 31. Checklist tối ưu JVM dựa trên dữ liệu

Trước khi triển khai một thay đổi hiệu năng, xác nhận:

1. **Goal:** mục tiêu là startup, throughput, p99, CPU, memory hay GC?
2. **Baseline:** đã ghi workload, JDK, flags và giới hạn tài nguyên?
3. **Representative load:** request mix, concurrency, payload và dependency có đại diện?
4. **Latency:** có p50/p95/p99, histogram, timeout và error rate?
5. **CPU:** phân biệt process CPU, thread CPU, wall time và container throttling?
6. **Memory:** phân biệt heap, native, RSS và container limit?
7. **GC:** có log/event và pause distribution thay vì chỉ tổng collection time?
8. **JIT:** đã tách startup/warmup khỏi steady state?
9. **Benchmark:** microbenchmark dùng JMH và load test xác nhận end-to-end?
10. **Hypothesis:** mỗi thay đổi có giả thuyết, metric quyết định và rollback?
11. **Collector:** đã bắt đầu từ default hiện hành và chỉ đổi khi có evidence?
12. **Sizing:** heap còn headroom cho native memory và OS?
13. **Concurrency:** queue, lock, worker và downstream pool có giới hạn?
14. **Profiling:** JFR/profiler được bật có mục tiêu và thời hạn?
15. **Version:** flag, collector và API đã được xác minh theo JDK vendor/version?
16. **Security:** recording, dump và log được bảo vệ?
17. **Regression:** có so sánh trước/sau và canary rollout?
18. **SLO:** thay đổi cải thiện mục tiêu mà không làm xấu chỉ số quan trọng khác?

Tối ưu JVM hiện đại là quá trình đo, hình thành giả thuyết, thử nghiệm có kiểm soát và xác nhận trên workload đại diện. Hãy bắt đầu bằng JDK được hỗ trợ và ergonomics hiện hành, đo latency phân vị, throughput, CPU, memory, GC và queue, dùng JMH cho microbenchmark cùng JFR/profiler cho chẩn đoán. Phân biệt heap với process/container memory, startup với steady state và CPU time với wall-clock time. Chỉ giữ thay đổi khi dữ liệu chứng minh nó cải thiện mục tiêu vận hành mà vẫn đáp ứng SLO và giới hạn tài nguyên.

