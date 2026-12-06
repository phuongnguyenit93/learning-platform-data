# Kiểm chứng lợi ích khởi động bằng dữ liệu trước và sau thay đổi

Một thay đổi cấu hình JVM, cách đóng gói ứng dụng hoặc cơ chế chia sẻ class chỉ có giá trị khi cải thiện được hành vi mà hệ thống cần. Startup có thể nhanh hơn trên máy phát triển nhưng không thay đổi thời gian Pod sẵn sàng nhận traffic; một archive class có thể giảm thời gian nạp class nhưng làm tăng bộ nhớ hoặc tạo thêm bước build; giảm thời gian JVM khởi tạo có thể không giúp ích nếu ứng dụng vẫn chờ database hoặc remote configuration.

Muốn kết luận một thay đổi có lợi, cần đo cùng một hệ thống trước và sau thay đổi, định nghĩa rõ mốc bắt đầu/kết thúc, kiểm soát điều kiện chạy và lặp lại đủ số lần. Dữ liệu phải cho biết phần thời gian nào được cải thiện, mức cải thiện có ổn định không và có đánh đổi về memory, CPU, lỗi hoặc thời gian build hay không.

Bài học thuộc chương Khởi động và phân phối của module RUNTIME_JVM_RUNTIME. Nội dung xây dựng quy trình benchmark startup cho JVM service, từ định nghĩa chỉ số, chuẩn bị môi trường, thu thập JVM/OS evidence, thử nghiệm thay đổi như CDS/AppCDS và cấu hình khởi động, đến phân tích thống kê và lập báo cáo quyết định.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt process start, JVM startup, application ready và first request latency.
- Chọn chỉ số startup phù hợp với mục tiêu vận hành.
- Thiết kế phép đo trước/sau có thể lặp lại và so sánh công bằng.
- Kiểm soát cold start, warm start, OS page cache và môi trường container.
- Thu thập class loading, CDS, GC, JFR và startup logs.
- Đối chiếu thời gian JVM với CPU, memory, I/O và readiness của service.
- Tính mức cải thiện, median, percentile và độ biến động.
- Phát hiện benchmark sai lệch do warmup, cache, tải nền hoặc thay đổi workload.
- Đánh giá lợi ích cùng chi phí về memory, build, vận hành và độ ổn định.
- Viết báo cáo trước/sau có bằng chứng và khuyến nghị triển khai rõ ràng.

## 1. Startup có nhiều mốc thời gian

Không có một con số startup duy nhất phù hợp với mọi câu hỏi. Một JVM service thường đi qua nhiều giai đoạn:

~~~text
Orchestrator / OS tạo process
          |
          v
Native launcher và JVM initialization
          |
          v
VM bootstrap, module/class loading
          |
          v
Application initialization
          |
          v
Dependency connection / cache / migrations
          |
          v
Readiness thành công
          |
          v
Request đầu tiên hoàn tất
          |
          v
Steady state và JIT warmup tiếp tục
~~~

Các giai đoạn có thể chồng lấn. Một service có thể báo readiness trước khi hoàn tất mọi warmup, hoặc chỉ sẵn sàng sau khi đã kết nối database và nạp cache.

### 1.1. Các mốc cần phân biệt

| Mốc | Bắt đầu | Kết thúc | Câu hỏi trả lời |
|---|---|---|---|
| Process startup | OS tạo process | JVM/application process bắt đầu thực thi | Process mất bao lâu để xuất hiện? |
| JVM startup | Bắt đầu khởi tạo VM | JVM hoàn tất bootstrap theo mốc đo đã chọn | Runtime cần bao lâu để sẵn sàng cho application code? |
| Application startup | Application bootstrap bắt đầu | Lifecycle callback/initialization hoàn tất | Framework và ứng dụng khởi tạo mất bao lâu? |
| Readiness time | Process start hoặc container start | Readiness probe thành công | Khi nào instance có thể nhận traffic? |
| First-request latency | Request đầu tiên được gửi | Response đầu tiên hoàn tất | Người dùng đầu tiên phải chờ bao lâu? |
| Warmup time | Readiness hoặc request đầu | Hệ thống đạt trạng thái hiệu năng mục tiêu | Khi nào throughput/latency ổn định? |

Khi đo cho rollout hoặc scale-out, readiness time thường quan trọng hơn thời gian JVM bootstrap đơn thuần. Khi đo trải nghiệm CLI, thời gian từ lúc người dùng chạy lệnh đến output đầu tiên có thể là chỉ số chính.

### 1.2. Định nghĩa mốc trước khi benchmark

Viết định nghĩa thành câu rõ ràng, ví dụ:

> Startup time là khoảng từ timestamp process start do harness ghi nhận đến thời điểm endpoint readiness trả thành công liên tiếp theo tiêu chí của bài thử.

Nếu dùng một mốc khác sau thay đổi, phép so sánh không còn hợp lệ. Không lấy thời gian đến ApplicationStarted ở bản cũ rồi so với thời gian đến HTTP readiness ở bản mới.

### 1.3. Đo first request riêng

Một ứng dụng có thể ready nhanh nhưng request đầu tiên chậm do:

- Class hoặc method chỉ được nạp khi request đến.
- JIT compilation bắt đầu khi code nóng.
- Cache hoặc connection được tạo theo yêu cầu đầu tiên.
- DNS/TLS hoặc connection pool chưa được khởi tạo.
- Framework tạo serializer, reflection metadata hoặc proxy lazy.

Ghi riêng readiness và first-request latency để tránh che giấu phần việc bị trì hoãn sau khi service đã báo ready.

## 2. Chọn chỉ số và giả thuyết

Trước khi thay đổi, xác định điều gì cần cải thiện. Không bắt đầu bằng một flag JVM rồi mới tìm chỉ số có vẻ tốt.

### 2.1. Chỉ số startup chính

Tùy mục tiêu, chọn một hoặc một số chỉ số:

- Time to process start.
- Time to JVM initialized.
- Time to application ready.
- Time to first successful request.
- Time to first useful output đối với CLI.
- Số lần probe thất bại trước readiness.
- Số request lỗi trong giai đoạn khởi động.

Chọn một chỉ số chính để ra quyết định. Các chỉ số khác là guardrail hoặc giải thích nguyên nhân.

### 2.2. Guardrail

Startup nhanh hơn không đủ nếu đánh đổi làm hệ thống kém ổn định. Theo dõi thêm:

| Nhóm | Chỉ số nên quan sát |
|---|---|
| CPU | CPU time đến readiness, peak CPU, throttling |
| Memory | RSS, PSS, heap committed/used, NMT, cgroup memory |
| GC | Số lần GC trong startup, pause time, allocation |
| Class loading | Số class, thời gian load, nguồn class/archive |
| I/O | Bytes read, file open, disk latency |
| Application | Error rate, failed dependency, retry, readiness probe |
| Warmup | First request latency, throughput và p95 sau readiness |
| Distribution | Artifact size, startup dependency, build time |

### 2.3. Viết giả thuyết có thể bác bỏ

Ví dụ:

> AppCDS giảm thời gian readiness bằng cách giảm công việc load/verify class ở startup. Mức cải thiện mục tiêu là ít nhất 10% trên image và JDK production. RSS sau readiness không tăng quá 5%, first-request p95 không xấu đi và không có class loading/linkage error.

Giả thuyết tốt nêu:

- Thay đổi nào được thử.
- Cơ chế dự kiến tạo lợi ích.
- Chỉ số chính và mức cải thiện mong đợi.
- Guardrail không được vi phạm.
- Điều kiện workload và môi trường.

## 3. Thiết kế phép đo trước và sau

Benchmark startup rất nhạy với điều kiện môi trường. Một lần chạy nhanh hơn có thể chỉ do OS page cache nóng, CPU host rảnh hơn hoặc dependency đã được cache.

### 3.1. Giữ cố định biến đầu vào

Giữa baseline và candidate, cố định hoặc ghi lại:

- JDK vendor, version, update và build.
- JVM flags, trừ flag đang thử.
- Application artifact và dependency versions.
- Container image base, image digest và filesystem layout.
- CPU architecture, CPU quota và CPU set.
- Memory limit, swap policy và cgroup version.
- Environment variables, config shape và working directory.
- DNS, database, remote configuration và các dependency.
- Readiness probe, timeout và retry policy.
- Workload, payload và số request.

Nếu thay đổi nhiều yếu tố cùng lúc, không thể biết yếu tố nào tạo ra kết quả.

### 3.2. Dùng cùng artifact khi thử một JVM flag

Nếu giả thuyết liên quan một JVM flag, giữ nguyên application binary và image nếu có thể. Chỉ thay đổi flag đó. Nếu đang thử đóng gói hoặc AppCDS archive, ghi rõ artifact/archive là biến được thay đổi.

### 3.3. Lặp lại nhiều lần

Startup time thường có biến động do scheduler, disk cache, DNS, CPU frequency và background activity. Không kết luận từ một lần chạy.

Một quy trình khởi đầu:

1. Thực hiện vài lần pilot để kiểm tra harness.
2. Chạy tối thiểu 10 lần cho mỗi cấu hình trong thử nghiệm ban đầu.
3. Tăng số lần nếu độ biến động lớn hoặc mức cải thiện nhỏ.
4. Dùng median và percentile để so sánh.
5. Giữ lại từng kết quả thô, không chỉ lưu average.

Số lần chạy cần đủ để mức biến động và mức cải thiện có thể phân biệt được. Không có con số cố định phù hợp mọi hệ thống.

### 3.4. Randomize hoặc xen kẽ thứ tự

Không nhất thiết chạy toàn bộ baseline rồi mới chạy candidate. Nếu host thay đổi tải theo thời gian, hãy xen kẽ hoặc randomize:

~~~text
baseline, candidate, candidate, baseline,
candidate, baseline, baseline, candidate, ...
~~~

Điều này giảm nguy cơ một cấu hình luôn được chạy trong khung thời gian host rảnh hoặc cache nóng hơn.

### 3.5. Tránh chạy benchmark song song trên cùng host

Hai JVM startup benchmark cùng tranh CPU, disk và memory sẽ làm sai số liệu. Chạy tuần tự trên host kiểm soát được là tốt nhất. Nếu cần chạy song song, dùng máy/worker độc lập có cấu hình tương đương và ghi nhận khác biệt.

## 4. Cold start và warm start

Cold/warm là trạng thái của nhiều lớp cache, không chỉ trạng thái JVM process.

### 4.1. Cold JVM start

Process mới tạo một JVM mới. Tuy nhiên, OS page cache, filesystem cache, DNS cache và remote dependency có thể vẫn nóng từ lần chạy trước.

Vì vậy, restart process không đồng nghĩa với cold start toàn hệ thống.

### 4.2. Warm environment

Một lần chạy có thể được hưởng lợi từ:

- JAR/class files đã có trong OS page cache.
- DNS cache đã có kết quả.
- Database connection hoặc remote service đã warm.
- Container image layers đã được tải.
- JIT/code cache hoặc archive file đã được OS cache.

Phải mô tả rõ warm condition thay vì gọi chung là warm JVM.

### 4.3. Đo hai chế độ riêng

Nếu sản phẩm có cả cold deployment và restart thường xuyên, đo riêng:

| Chế độ | Điều kiện |
|---|---|
| Cold environment | Host/VM hoặc worker mới theo quy trình xác định; dependency/cache được kiểm soát |
| Warm environment | Cùng host hoặc node, filesystem và dependency có thể đã được cache |
| Container restart | Process/container mới nhưng host kernel và page cache có thể còn nóng |
| Repeated invocation | Nhiều lần chạy liên tiếp cùng image trên một host |

Không trộn kết quả cold và warm vào một median duy nhất.

### 4.4. Không xóa OS cache tùy tiện

Trên Linux có cách yêu cầu kernel drop caches, nhưng thao tác này ảnh hưởng toàn host và có thể làm sai lệch workload của ứng dụng khác. Không dùng trên production hoặc shared host. Nếu cần cold-cache experiment, dùng VM/host lab riêng với quy trình khởi tạo xác định.

## 5. Thu thập thời gian từ harness bên ngoài

Một harness bên ngoài giúp đo process start đến readiness mà không phụ thuộc hoàn toàn vào log timestamp bên trong ứng dụng.

### 5.1. Dùng đồng hồ monotonic

Đối với khoảng thời gian trong cùng một process, dùng đồng hồ monotonic như System.nanoTime() trong Java. Không dùng wall clock để trừ hai timestamp nếu đồng hồ có thể bị điều chỉnh.

Harness bên ngoài cũng nên dùng monotonic clock. Ghi wall-clock timestamp riêng để ghép với log.

### 5.2. Ví dụ Java đánh dấu application ready

Ứng dụng có thể ghi mốc khi hoàn tất initialization:

~~~java
public final class StartupMarkers {
    private static final long START_NANOS = System.nanoTime();

    public static void markReady() {
        long elapsedNanos = System.nanoTime() - START_NANOS;
        double elapsedMs = elapsedNanos / 1_000_000.0;
        System.out.printf(
                "APP_READY elapsed_ms=%.3f%n",
                elapsedMs);
    }
}
~~~

Đặt markReady() tại điểm ứng dụng thực sự đạt điều kiện readiness. Nếu service chỉ ready sau khi database và cache sẵn sàng, marker phải nằm sau các bước đó.

Marker nội bộ giúp phân rã thời gian. Harness bên ngoài vẫn cần xác minh endpoint readiness thực tế.

### 5.3. Đo readiness từ bên ngoài

Một script benchmark có thể:

1. Ghi monotonic start ngay trước khi tạo process/container.
2. Khởi chạy ứng dụng.
3. Poll health/readiness endpoint theo chu kỳ cố định.
4. Ghi timestamp lần đầu đạt tiêu chí thành công.
5. Tính elapsed time.
6. Ghi exit code, log và metrics.

Không poll quá dày đến mức chính probe tạo tải đáng kể. Dùng cùng interval, timeout và retry policy cho mọi cấu hình.

### 5.4. Readiness phải ổn định

Một HTTP 200 đơn lẻ có thể xảy ra trước khi service thật sự nhận được traffic ổn định. Có thể yêu cầu nhiều lần probe liên tiếp thành công hoặc dùng readiness condition giống production. Tiêu chí này phải được giữ nguyên giữa baseline và candidate.

## 6. Đo các giai đoạn bên trong JVM

Thời gian end-to-end cho biết kết quả, nhưng chưa chỉ ra phần nào tạo ra thay đổi. Cần thêm evidence JVM để giải thích.

### 6.1. Unified logging

HotSpot có unified logging để ghi startup, class loading, CDS và container ergonomics. Ví dụ:

~~~bash
java \
  -Xlog:startuptime=info \
  -Xlog:class+load=info \
  -Xlog:cds=info \
  -Xlog:os+container=info \
  -jar application.jar
~~~

Các tag và mức log có thể khác theo JDK. Kiểm tra bằng java -Xlog:help trên đúng runtime. Logging có overhead và tạo I/O; giữ cùng cấu hình log khi so sánh hoặc đo riêng overhead của instrumentation.

### 6.2. Class loading

Log class loading có thể giúp xác định:

- Số lượng class được nạp trong startup.
- Class đến từ JAR, module, shared archive hay nguồn khác.
- Class nào chỉ được nạp khi request đầu tiên.
- Thời gian hoặc thứ tự nạp class trong giai đoạn bootstrap.

Class load count không tự chứng minh startup nhanh hơn. Một class có thể được nạp từ archive nhanh hơn nhưng ứng dụng vẫn chờ dependency hoặc chạy static initializer lâu.

### 6.3. JFR từ lúc JVM khởi động

Có thể bắt đầu recording ngay khi JVM start:

~~~bash
java \
  -XX:StartFlightRecording=filename=/evidence/startup.jfr,settings=profile,dumponexit=true \
  -jar application.jar
~~~

JFR giúp quan sát class loading, thread start, allocation, GC, CPU samples và một số event runtime theo JDK/settings. Event có sẵn phụ thuộc phiên bản và recording configuration.

Recording profile có overhead. Nếu startup benchmark cần độ chính xác cao, thực hiện hai nhóm:

- Nhóm đo thời gian với instrumentation tối thiểu.
- Nhóm chẩn đoán có JFR/log để giải thích giai đoạn.

Không trộn hai nhóm như thể chúng có cùng overhead.

### 6.4. GC và allocation

GC log trong startup có thể cho biết:

- Có GC trước readiness hay không.
- Heap occupancy sau các lần collection.
- Allocation pressure do initialization.
- Pause time ảnh hưởng readiness.

Nếu startup nhanh hơn nhưng tạo nhiều allocation và GC ngay sau readiness, first-request latency hoặc warmup có thể xấu đi. Đo cả giai đoạn sau readiness.

## 7. Thu thập số liệu hệ điều hành và container

JVM log không cho thấy toàn bộ thời gian chờ CPU, disk hoặc container throttling.

### 7.1. CPU

Ghi:

- CPU time của process đến readiness.
- Peak CPU và mức sử dụng trung bình.
- CPU throttling trong container.
- Số CPU hiệu lực JVM nhìn thấy.

Trên Linux, có thể dùng pidstat, top, time, perf hoặc container metrics tùy câu hỏi. Trên Kubernetes, đối chiếu CPU usage/throttling với quota và node load.

### 7.2. Memory

Đo tại các mốc process start, readiness và sau first request:

- RSS/PSS.
- Heap used/committed/max.
- NMT summary nếu được bật từ startup.
- Direct buffer pool.
- cgroup memory current/peak.

Một thay đổi startup có thể tạo archive hoặc cache trong memory và tăng footprint. Ghi nhận tradeoff này cùng thời gian.

### 7.3. I/O và filesystem

Startup có thể bị chi phối bởi đọc JAR, classpath scan, config file, certificate, font, native library hoặc archive. Ghi bytes read, file access, disk latency và image extraction nếu có thể.

Nếu candidate nhanh hơn chỉ vì file đã nằm trong page cache, phép thử chưa chứng minh được lợi ích cold start.

### 7.4. Container startup

Đo các mốc:

- Container create/start.
- Process start.
- Application marker.
- Readiness success.
- First request complete.

Nếu image pull hoặc init container chiếm phần lớn thời gian, tối ưu JVM có thể chỉ cải thiện một phần nhỏ của tổng thời gian deploy.

## 8. Thử nghiệm CDS và AppCDS

Class Data Sharing (CDS) cho phép JVM dùng một archive chứa dữ liệu class đã chuẩn bị trước để giảm một số công việc trong startup và chia sẻ một số trang giữa các JVM process. AppCDS mở rộng khả năng archive đến class của ứng dụng và thư viện trên classpath/module path trong các cấu hình được hỗ trợ.

### 8.1. Cơ chế có thể tạo lợi ích

CDS/AppCDS có thể:

- Giảm một phần công việc nạp và xử lý class.
- Tận dụng dữ liệu class đã được lưu trong archive.
- Chia sẻ một số trang archive giữa các process.
- Giảm thời gian hoặc footprint trong workload phù hợp.

Mức cải thiện phụ thuộc JDK, classpath/module path, archive compatibility và cách ứng dụng khởi động. Không giả định archive luôn giúp mọi ứng dụng.

### 8.2. Quy trình thử nghiệm

1. Chốt JDK build, image và classpath/module path.
2. Chạy baseline với CDS hiện trạng.
3. Thu thập class loading logs và startup metrics.
4. Tạo hoặc cập nhật archive theo quy trình của JDK mục tiêu.
5. Chạy candidate với archive.
6. Xác nhận log cho biết archive được dùng và class nào được chia sẻ.
7. So sánh readiness, first request, CPU, RSS/PSS và lỗi linkage.

Các lệnh tạo archive và dynamic archive khác nhau theo JDK. Dùng tài liệu của đúng version và kiểm tra -Xshare:help, -Xlog:cds=info cùng log khởi động để xác nhận cấu hình có hiệu lực.

### 8.3. Kiểm soát tính tương thích

Archive có thể phụ thuộc JDK build, OS, kiến trúc, classpath/module path và điều kiện runtime. Khi thay JDK hoặc dependency, cần tái tạo/kiểm tra archive theo chính sách build.

Nếu JVM bỏ qua archive hoặc fallback, benchmark candidate không thực sự thử tính năng mong muốn. Xác nhận archive được map và sử dụng trước khi phân tích kết quả.

### 8.4. Đánh đổi

- Có thêm artifact cần build và phân phối.
- Archive có thể tăng kích thước image.
- Pipeline phải cập nhật archive khi dependency thay đổi.
- Có thể tăng memory mapping hoặc thay đổi RSS.
- Một số class không đủ điều kiện chia sẻ.

Đánh giá tổng lợi ích trên startup, image size, build time và memory.

## 9. Các thay đổi startup khác cần đo

### 9.1. JVM flags và ergonomics

Thay đổi heap sizing, GC, thread count hoặc compiler flags có thể ảnh hưởng startup. Nhưng flag tối ưu throughput có thể không tối ưu time-to-ready.

Ghi lại effective flags:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

So sánh cấu hình thực tế, không chỉ so sánh command line trong deployment manifest.

### 9.2. Classpath và packaging

Một fat JAR, exploded classpath hoặc module path có thể có đặc điểm I/O và scanning khác nhau. Khi so sánh, giữ nguyên dependency và class set nếu mục tiêu là đo packaging.

Đo cả image size, extraction time, class loading và file access. Tránh thay đổi đồng thời packaging, JDK và JVM flags.

### 9.3. Lazy initialization

Trì hoãn khởi tạo có thể làm readiness nhanh hơn nhưng chuyển chi phí sang request đầu tiên. Ghi first-request latency và warmup để tránh kết luận sai.

### 9.4. Khởi tạo dependency song song

Chạy initialization song song có thể giảm critical path nếu các bước độc lập. Nhưng có thể làm CPU/IO peak cao hơn, tạo contention hoặc khiến readiness phụ thuộc bước chậm nhất.

Đo CPU peak, failure/retry và resource contention. Đảm bảo thứ tự phụ thuộc và cleanup khi một nhánh thất bại.

### 9.5. AOT hoặc native executable

Ahead-of-Time compilation hoặc native executable có thể thay đổi mạnh startup profile, nhưng cũng thay đổi build pipeline, memory behavior, reflection/resource configuration và runtime characteristics. So sánh phải dùng cùng workload/semantics và bao gồm artifact size, build duration, memory, throughput và compatibility.

## 10. Quy trình benchmark thực hành

### Bước 1: Chốt mục tiêu và chỉ số

Ví dụ: giảm time-to-ready cho service trong Kubernetes. Chỉ số chính là từ process start đến readiness success. Guardrail gồm first-request p95, RSS, CPU peak và error rate.

### Bước 2: Ghi baseline metadata

Lưu:

- Image digest và application commit.
- JDK vendor/version/build.
- JVM flags hiệu lực.
- CPU/memory limits và node type.
- Probe configuration.
- Dependency endpoints/config.
- Cold/warm condition.
- Harness version và thời gian đo.

### Bước 3: Kiểm tra harness

Chạy vài lần, xác minh process start và readiness markers chính xác. Kiểm tra timeout, retry, log timestamp và exit code. Không dùng số liệu pilot để ra quyết định cuối.

### Bước 4: Đo baseline

Chạy đủ số lần, giữ dữ liệu từng lần. Ghi startup time, CPU, memory, first request và lỗi.

### Bước 5: Thay đổi một yếu tố

Ví dụ bật AppCDS hoặc thay một startup flag. Giữ các yếu tố còn lại cố định.

### Bước 6: Xác nhận candidate thực sự có hiệu lực

Kiểm tra JVM flags, CDS logs, class loading logs và application markers. Nếu cấu hình bị bỏ qua hoặc fallback, đánh dấu lần thử không hợp lệ.

### Bước 7: Đo candidate

Dùng cùng harness, cùng readiness criteria, cùng workload và cùng điều kiện cache. Lặp lại số lần tương đương baseline.

### Bước 8: Phân tích thống kê và guardrails

So sánh median, p90/p95 nếu phù hợp, min/max và độ phân tán. Tính phần trăm cải thiện. Kiểm tra memory/CPU/first request và error rate.

### Bước 9: Lặp lại ở môi trường gần production

Sau benchmark lab, kiểm tra trên container/node tương tự production. Không suy rộng từ laptop developer sang cluster mà không xác minh.

### Bước 10: Viết kết luận

Nêu kết quả, điều kiện, mức tin cậy, tradeoff và quyết định rollout/rollback.

## 11. Phân tích dữ liệu

### 11.1. Lưu dữ liệu thô

Mỗi lần chạy nên là một dòng riêng:

| run_id | variant | cache_mode | ready_ms | first_request_ms | cpu_ms | rss_mb | error |
|---|---|---|---:|---:|---:|---:|---|
| 001 | baseline | warm | | | | | |
| 002 | candidate | warm | | | | | |

Không chỉ lưu average. Dữ liệu thô cho phép kiểm tra outlier, thay đổi điều kiện và tính lại thống kê.

### 11.2. Median và percentile

Startup time thường có phân phối lệch do một số lần chờ I/O hoặc scheduling lâu. Median ít bị ảnh hưởng bởi outlier hơn arithmetic mean.

Có thể báo:

- Median: kết quả điển hình.
- p90/p95: phần đuôi chậm.
- Min/max: phạm vi quan sát.
- IQR hoặc độ lệch chuẩn: mức phân tán, tùy cách phân phối.

Percentile cần đủ số mẫu để có ý nghĩa. Với ít lần chạy, p99 không ổn định.

### 11.3. Tính mức cải thiện

Với chỉ số càng thấp càng tốt:

\[
\text{Improvement \%} =
\frac{\text{Baseline} - \text{Candidate}}
{\text{Baseline}} \times 100
\]

Ví dụ minh họa: median readiness giảm từ 4.0 giây xuống 3.4 giây:

\[
\frac{4.0 - 3.4}{4.0} \times 100 = 15\%
\]

Đây là cải thiện 15% theo median của phép đo minh họa. Cần xem cả phân tán và guardrail trước khi kết luận.

### 11.4. So sánh paired runs

Nếu baseline và candidate chạy trên cùng host, cùng trạng thái cache và cùng thời điểm gần nhau, có thể ghép cặp theo block chạy. So sánh chênh lệch trong từng cặp giúp giảm ảnh hưởng của biến động host.

Không ghép cặp nếu điều kiện không tương đương. Ghi rõ phương pháp thống kê và cách xử lý outlier.

### 11.5. Độ tin cậy của kết luận

Một cải thiện nhỏ hơn độ biến động tự nhiên có thể không đáng tin. Khi kết quả sát nhau:

- Tăng số lần chạy.
- Giảm nhiễu môi trường.
- Dùng paired design.
- Tính confidence interval phù hợp.
- Kiểm tra phân phối từng variant.

Không loại bỏ outlier chỉ vì nó làm kết quả xấu đi. Chỉ loại khi có nguyên nhân kỹ thuật được ghi lại, chẳng hạn host reboot hoặc dependency outage, và áp dụng quy tắc nhất quán cho cả hai nhóm.

## 12. Ví dụ dữ liệu trước và sau

Bảng dưới đây là số liệu giả định để minh họa cách đọc kết quả, không phải cam kết về mức cải thiện của CDS hay một JVM flag cụ thể.

| Chỉ số | Baseline median | Candidate median | Thay đổi |
|---|---:|---:|---:|
| Process start đến readiness | 4.00 s | 3.40 s | -15.0% |
| First request latency | 180 ms | 245 ms | +36.1% |
| RSS tại readiness | 310 MiB | 326 MiB | +5.2% |
| CPU time đến readiness | 1.25 s | 1.18 s | -5.6% |
| Startup errors | 0 | 0 | Không đổi |

Candidate đạt readiness sớm hơn nhưng first request chậm hơn đáng kể. Điều này có thể cho thấy một phần initialization bị trì hoãn đến request đầu tiên. Nếu mục tiêu là rollout nhanh nhưng người dùng đầu tiên vẫn phải chờ, cần đánh giá liệu tradeoff có chấp nhận được không.

Không chỉ nhìn cột startup chính. Kết quả cần được diễn giải theo mục tiêu sản phẩm.

## 13. Tách thời gian JVM khỏi thời gian ứng dụng và dependency

Startup tổng thể có thể được mô tả:

~~~text
Time to ready
  = process/VM bootstrap
  + application initialization
  + dependency readiness
  + probe/coordination delay
~~~

Đây là cách phân rã khái niệm; các giai đoạn có thể chồng lấn và không nhất thiết cộng tuyến tính.

### 13.1. JVM nhanh nhưng dependency chậm

Nếu log cho thấy VM bootstrap hoàn tất sớm nhưng application chờ database, tối ưu class loading có thể chỉ tác động nhỏ đến time-to-ready. Cần xác định critical path.

### 13.2. Application ready nhưng probe chậm

Probe interval, timeout và failure threshold có thể thêm độ trễ sau khi application đã sẵn sàng. Giữ probe config cố định để benchmark JVM, hoặc đo riêng tác động của probe.

### 13.3. Image pull và node scheduling

Trong Kubernetes, tổng thời gian Pod sẵn sàng còn có thể gồm scheduling, image pull, volume mount và init container. Nếu mục tiêu là startup ứng dụng, tách các mốc này để biết thay đổi đang tác động lớp nào.

## 14. Phân tích class loading và CDS evidence

Khi thử CDS/AppCDS, chỉ số startup cần được nối với bằng chứng archive thực sự được sử dụng.

### 14.1. Kiểm tra log

Dùng unified logging phù hợp với JDK:

~~~bash
-Xlog:cds=info
-Xlog:class+load=info
~~~

Kiểm tra:

- Archive được tìm thấy và map thành công không?
- Có warning hoặc fallback không?
- Class nào được chia sẻ?
- Class nào vẫn được load từ JAR/module path?
- Candidate có dùng đúng archive của JDK và build hiện tại không?

### 14.2. Class loading giảm nhưng startup không giảm

Có thể do:

- Class loading không nằm trên critical path.
- Dependency initialization chiếm phần lớn thời gian.
- Archive giúp một số class nhưng application thực hiện nhiều static initializer.
- Disk/CPU scheduling hoặc remote calls chi phối.

Kết quả này không nhất thiết chứng minh CDS vô ích trong mọi trường hợp; nó cho biết workload và môi trường hiện tại chưa nhận được lợi ích end-to-end đáng kể.

### 14.3. Startup nhanh nhưng memory tăng

Archive có thể thay đổi cách memory mapping hoặc chia sẻ trang. Đo RSS/PSS và cgroup memory trên nhiều JVM process. Shared pages có thể được tính khác nhau trong RSS và PSS; đừng suy luận từ một metric.

## 15. Kiểm soát instrumentation overhead

Log chi tiết, JFR, profiler và metrics có thể làm startup chậm hơn. Để tránh benchmark chính bị méo:

1. Chọn bộ instrumentation tối thiểu cho phép đo chính.
2. Dùng cùng instrumentation cho baseline và candidate.
3. Chạy một nhóm riêng để thu JFR/class logs phục vụ giải thích.
4. Nếu cần, đo overhead của instrumentation bằng cách chạy có và không có nó.
5. Ghi rõ công cụ, settings và output path.

Không so sánh baseline không bật JFR với candidate bật JFR rồi quy toàn bộ chênh lệch cho code change.

## 16. Những nguyên nhân làm benchmark sai lệch

| Sai lệch | Tác động | Cách kiểm soát |
|---|---|---|
| OS page cache khác nhau | Một variant đọc class/JAR nhanh hơn | Tách cold/warm và randomize thứ tự |
| CPU host có tải nền | Thời gian startup biến động | Chạy tuần tự, ghi host load |
| CPU frequency/turbo | Kết quả giữa các lần khác nhau | Dùng host ổn định, ghi CPU conditions |
| Container quota khác nhau | JVM bị throttling khác | Giữ CPU/memory limits cố định |
| Dependency đã warm | Candidate được lợi từ cache remote | Dùng cùng dependency state hoặc stub phù hợp |
| Probe config khác | Readiness time thay đổi dù app không đổi | Giữ interval/timeout/threshold cố định |
| JFR/log khác nhau | Instrumentation overhead không đồng nhất | Dùng cùng settings hoặc đo riêng |
| Workload khác | First request và warmup không tương đương | Cố định payload/concurrency/request mix |
| JDK patch khác | Runtime behavior thay đổi | Ghi vendor/version/build |
| Chỉ lấy một lần | Kết quả phụ thuộc timing | Lặp lại và báo phân phối |
| Loại outlier tùy ý | Kết luận thiên lệch | Quy tắc loại mẫu định trước |
| Thay nhiều biến cùng lúc | Không biết nguyên nhân lợi ích | Thay từng yếu tố hoặc dùng thiết kế factorial rõ ràng |

## 17. Báo cáo kết quả trước và sau

Một báo cáo có thể được người khác kiểm chứng cần có các phần sau.

### 17.1. Mục tiêu

- Vấn đề startup đang gặp.
- Mốc thời gian cần cải thiện.
- Mức cải thiện mục tiêu.
- Guardrails.

### 17.2. Cấu hình

- Baseline và candidate commit/image digest.
- JDK vendor/version/build.
- JVM flags.
- CDS/AppCDS archive version nếu có.
- OS, CPU, memory và container limits.
- Dependency và readiness configuration.
- Cold/warm protocol.

### 17.3. Phương pháp

- Định nghĩa start/end markers.
- Harness và phiên bản.
- Số lần chạy.
- Thứ tự/randomization.
- Workload.
- Instrumentation settings.
- Quy tắc loại mẫu.

### 17.4. Kết quả

- Dữ liệu thô từng lần.
- Median và percentile.
- Improvement percentage.
- CPU, RSS/PSS, heap, NMT và GC.
- First request latency và error rate.
- Class loading/CDS evidence.

### 17.5. Diễn giải và quyết định

Nêu:

- Mức cải thiện có vượt biến động tự nhiên không?
- Phần startup nào thay đổi?
- Guardrail nào bị ảnh hưởng?
- Tradeoff có chấp nhận được không?
- Có cần thử thêm ở môi trường production-like không?
- Quyết định rollout, giữ lại hoặc rollback.

Không tuyên bố một thay đổi thành công chỉ dựa vào một median đẹp nếu first-request latency, memory hoặc error rate xấu đi.

## 18. Mẫu kết luận có bằng chứng

Ví dụ kết luận theo cấu trúc:

~~~text
Thay đổi:
  Bật AppCDS archive cho image service X.

Phạm vi:
  JDK build A, Linux x86-64, CPU limit 2,
  memory limit 1 GiB, warm-container benchmark.

Chỉ số chính:
  Median process-start-to-readiness giảm từ 4.0 s
  xuống 3.4 s, tương đương 15%.

Guardrails:
  RSS tại readiness tăng 5.2%.
  First-request latency tăng 36.1%.
  Startup error không tăng.

Bằng chứng:
  CDS log xác nhận archive được map.
  Class-loading log cho thấy nhóm class ứng dụng
  được chia sẻ trong candidate.

Kết luận:
  Readiness cải thiện trong điều kiện warm container,
  nhưng first request chậm hơn. Cần điều tra phần
  initialization bị trì hoãn trước khi rollout rộng.
~~~

Các số trong ví dụ chỉ minh họa cách trình bày. Báo cáo thật phải dùng dữ liệu đo của hệ thống.

## 19. Checklist kiểm chứng startup

- Đã định nghĩa rõ process start, JVM startup, readiness và first request.
- Đã chọn một chỉ số chính và guardrails.
- Đã ghi giả thuyết có thể bác bỏ.
- Đã cố định JDK, image, flags, limits, dependency và workload.
- Đã tách cold start khỏi warm start.
- Đã xác minh harness và readiness criteria.
- Đã đo nhiều lần và lưu dữ liệu thô.
- Đã randomize/xen kẽ thứ tự khi phù hợp.
- Đã kiểm soát instrumentation overhead.
- Đã ghi effective JVM flags.
- Đã thu thập class loading/CDS logs khi thử tính năng tương ứng.
- Đã dùng JFR/GC/OS metrics để giải thích critical path.
- Đã so sánh CPU, RSS/PSS, heap, cgroup và first-request latency.
- Đã tính median/percentile và improvement percentage.
- Đã ghi rõ outlier và lý do loại mẫu.
- Đã kiểm tra kết quả trên môi trường gần production.
- Đã đánh giá artifact size, build cost và vận hành nếu thay đổi distribution.
- Đã đưa ra quyết định rollout/rollback dựa trên cả lợi ích và tradeoff.

## Kết luận

Lợi ích startup phải được chứng minh bằng một phép đo trước/sau có cùng định nghĩa, cùng workload và điều kiện môi trường được kiểm soát. Hãy tách process start, JVM bootstrap, application initialization, readiness và first request; một thay đổi có thể cải thiện một mốc nhưng chỉ chuyển chi phí sang mốc tiếp theo.

Đo nhiều lần, giữ dữ liệu thô, dùng median/percentile và kiểm tra biến động. Kết hợp harness bên ngoài với JVM logs, JFR, GC, class loading/CDS evidence và OS/container metrics để xác định critical path. Cuối cùng, đánh giá startup cùng CPU, memory, first-request latency, lỗi, artifact size và chi phí build. Một thay đổi chỉ đáng triển khai khi mức cải thiện lặp lại được, đúng mục tiêu vận hành và không vi phạm các guardrail đã đặt ra.
