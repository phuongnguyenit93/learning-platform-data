# Phân rã thời gian khởi động JVM, nạp lớp và khởi tạo ứng dụng

## 1. Khởi động JVM không phải một thao tác duy nhất

Khi một dịch vụ Java bắt đầu chạy, có nhiều giai đoạn nối tiếp và đôi khi chồng lấn nhau: hệ điều hành tạo process, launcher phân tích tham số, JVM khởi tạo runtime, class loader nạp lớp, linker kiểm tra và liên kết các lớp, class initialization chạy static initializer, rồi ứng dụng khởi tạo framework, pool, cache và dependency trước khi báo sẵn sàng nhận traffic.

Nếu chỉ đo từ lúc chạy lệnh Java đến khi thấy log “Started”, ta có một con số tổng nhưng chưa biết thời gian nằm ở đâu. Muốn cải thiện startup, cần chia thành các mốc có ý nghĩa và xác định đúng loại công việc đang chiếm thời gian.

Bài học tập trung vào ba phần:

1. **Khởi động JVM:** từ process launch đến khi VM sẵn sàng thực thi Java code.
2. **Nạp và khởi tạo lớp:** class loading, linking, resolution và initialization.
3. **Khởi tạo ứng dụng:** framework, dependency, kết nối, cache, background task và readiness.

Các giai đoạn này ảnh hưởng trực tiếp đến thời gian deploy/scale-out, khả năng phục hồi sau sự cố, thời gian rollout và latency của request đầu tiên. Module RUNTIME_JVM_RUNTIME cũng yêu cầu biết đọc JFR, GC log, thread dump và heap dump; các công cụ đó giúp xác định phần runtime đang tiêu tốn thời gian trong startup.

## 2. Phân biệt các mốc thời gian

Trước khi tối ưu, thống nhất định nghĩa các mốc:

| Mốc | Ý nghĩa |
|---|---|
| T0 – process start | Hệ điều hành/container bắt đầu tạo process |
| T1 – JVM ready | VM đã khởi tạo đủ để chạy Java application entry point |
| T2 – main entered | Thread main bắt đầu thực thi phương thức main |
| T3 – application initialized | Các thành phần thiết yếu của ứng dụng đã khởi tạo |
| T4 – readiness true | Ứng dụng có thể nhận traffic theo tiêu chí readiness |
| T5 – first request complete | Request đầu tiên hoàn tất |
| T6 – steady state | Workload đạt trạng thái vận hành ổn định sau warm-up nếu có |

Các khoảng thường được quan tâm:

- JVM startup: T1 − T0.
- Thời gian trước main: T2 − T0 hoặc T2 − T1 tùy định nghĩa đo.
- Application initialization: T4 − T2.
- First-request latency: T5 − thời điểm request đầu tiên bắt đầu.
- Time to steady state: T6 − T0.

Không phải ứng dụng nào cũng có thể đo trực tiếp mọi mốc. Hãy ghi timestamp tại các lifecycle callback hoặc log marker phù hợp, dùng đồng hồ monotonic như System.nanoTime() để tính duration trong cùng process. Timestamp wall-clock hữu ích để đối chiếu giữa hệ thống, nhưng có thể bị điều chỉnh bởi đồng bộ thời gian.

### 2.1. Không cộng máy móc thời gian của các hoạt động song song

Một số class loading, JIT compilation, thread startup và khởi tạo dependency có thể diễn ra đồng thời. Tổng duration của từng hoạt động có thể lớn hơn wall-clock startup. Vì vậy, đừng cộng tất cả duration event rồi xem đó là startup time.

Hãy phân biệt:

- **Wall-clock duration:** thời gian thực tế từ mốc bắt đầu đến mốc kết thúc.
- **CPU time:** tổng thời gian CPU được tiêu thụ bởi một thread hoặc process.
- **Wait/block duration:** thời gian chờ I/O, lock, scheduler, dependency hoặc resource.
- **Critical path:** chuỗi công việc mà nếu chậm thì readiness cũng bị chậm.

Tối ưu critical path thường đem lại cải thiện startup rõ hơn việc chỉ giảm tổng số class được nạp.

## 3. Các giai đoạn từ process launch đến ứng dụng sẵn sàng

~~~mermaid
flowchart TD
    A[OS/container tao process] --> B[Java launcher doc tham so va tim runtime]
    B --> C[JVM khoi tao native runtime]
    C --> D[Bootstrap va system class loading]
    D --> E[Load main class va chay static initialization can thiet]
    E --> F[Main method va application bootstrap]
    F --> G[Framework scan va tao dependency graph]
    G --> H[Khoi tao resource va background components]
    H --> I[Readiness true]
    I --> J[Request dau tien]
    J --> K[Warm-up va steady state]
~~~

Sơ đồ mô tả một luồng tổng quát. Chi tiết thực tế phụ thuộc launcher, JDK, framework, module system, cấu hình eager/lazy và cách ứng dụng báo readiness.

### 3.1. OS và container tạo process

Trước khi JVM chạy, hệ điều hành/container runtime phải:

- Tạo process và thiết lập PID/namespace.
- Chuẩn bị environment variables, working directory và file descriptors.
- Áp cgroup limits, mount, network namespace và security policy.
- Tìm executable hoặc runtime image phù hợp.
- Nạp executable và thư viện native cần thiết.

Thời gian ở giai đoạn này không thuộc Java class loading. Nếu container mất nhiều thời gian để pull image, mount volume hoặc khởi tạo network, tối ưu classpath sẽ không giải quyết được bottleneck đó.

### 3.2. Java launcher và tạo VM

Launcher nhận tham số như classpath/module path, system properties, JVM flags và main class/JAR. Sau đó nó khởi tạo JVM thông qua thư viện runtime phù hợp.

Các yếu tố ảnh hưởng:

- Số lượng và kích thước thư viện native phải nạp.
- Cấu hình heap, GC, JIT, stack và logging.
- Số lượng agent hoặc instrumentation được cấu hình.
- CDS archive có được dùng và tương thích hay không.
- Kiến trúc CPU, OS và runtime image.

Các flags nặng hoặc agent instrumentation có thể tăng thời gian khởi động. Không nên thêm flags profiling trong production startup mà không đo overhead.

### 3.3. Khởi tạo runtime và class loader nền tảng

JVM chuẩn bị các cấu trúc runtime, khởi tạo một số thread nội bộ và các class nền tảng cần thiết. Bootstrap class loader cung cấp các lớp cốt lõi; platform class loader và application class loader đảm nhiệm các phạm vi tiếp theo theo cơ chế delegation.

Không phải mọi lớp trong JDK hoặc application đều được nạp ngay khi VM bắt đầu. Nhiều lớp chỉ được nạp khi code tham chiếu hoặc framework yêu cầu.

## 4. Class loading, linking và initialization là ba việc khác nhau

Đây là điểm quan trọng khi đọc startup log và phân tích thời gian.

| Giai đoạn | Việc xảy ra | Ví dụ vấn đề |
|---|---|---|
| Loading | Tìm bytecode và tạo biểu diễn Class trong JVM | JAR scan chậm, class loader tìm resource lâu |
| Linking | Verification, preparation và resolution theo nhu cầu | Bytecode không hợp lệ, dependency thiếu, symbolic reference cần resolve |
| Initialization | Chạy static field initializer và static initializer của lớp | Static block gọi DB, đọc file hoặc tạo object lớn |

### 4.1. Loading

Class loader tìm binary representation của lớp, đọc class file hoặc lấy bytecode từ nguồn khác, rồi yêu cầu JVM tạo class metadata và Class object tương ứng.

Nguồn bytecode có thể là:

- Directory trên classpath/module path.
- JAR hoặc ZIP archive.
- Module trong runtime image.
- Custom class loader tải từ network, plugin hoặc generated bytecode.

Class loading có thể chậm do nhiều JAR, archive lớn, filesystem chậm, nested JAR, classpath scan hoặc custom class loader thực hiện I/O không cần thiết.

### 4.2. Delegation và class loader identity

Mô hình class loader phổ biến của JDK gồm:

- **Bootstrap class loader:** nạp các lớp nền tảng cốt lõi.
- **Platform class loader:** nạp các lớp platform/module do JDK cung cấp.
- **Application class loader:** nạp lớp từ application classpath hoặc module path theo cấu hình.
- **Custom class loader:** framework/plugin/container có thể dùng loader riêng.

Delegation thường theo hướng parent-first trong các loader tiêu chuẩn, nhưng custom loader có thể dùng child-first hoặc chính sách khác.

Danh tính một class trong JVM không chỉ là tên đầy đủ. Nó là cặp **binary class name + defining class loader**. Hai class cùng tên do hai loader khác nhau định nghĩa là hai kiểu khác nhau.

Vì vậy, số lượng class loader, plugin và application context có thể ảnh hưởng số class cần nạp và metadata được giữ.

### 4.3. Linking

Linking gồm ba hoạt động:

1. **Verification:** kiểm tra cấu trúc và bytecode có hợp lệ theo quy tắc JVM hay không.
2. **Preparation:** cấp phát vùng lưu trữ cho static fields và đặt giá trị mặc định ban đầu.
3. **Resolution:** chuyển symbolic reference trong constant pool thành tham chiếu runtime cụ thể.

Resolution có thể được thực hiện lazy khi reference được dùng, không nhất thiết toàn bộ xảy ra ngay lúc class được load. Vì vậy, lỗi liên kết có thể xuất hiện ở startup hoặc chỉ xuất hiện ở một code path được gọi muộn hơn.

Ví dụ lỗi:

- NoClassDefFoundError khi JVM cần lớp mà runtime không thể tìm/định nghĩa được.
- UnsupportedClassVersionError khi class file được biên dịch bằng phiên bản không tương thích.
- NoSuchMethodError hoặc NoSuchFieldError khi dependency runtime không khớp với API lúc compile.

### 4.4. Initialization

Initialization thực thi các static field initializer và static block của class. JVM bảo đảm class được khởi tạo theo quy tắc đồng bộ trước khi sử dụng ở những điểm yêu cầu initialization.

Ví dụ:

~~~java
public final class PricingRules {
    static final Map<String, BigDecimal> RULES;

    static {
        RULES = loadRulesFromDisk();
    }

    private static Map<String, BigDecimal> loadRulesFromDisk() {
        // Có thể đọc file, parse dữ liệu hoặc tạo object.
        return Map.of("STANDARD", new BigDecimal("1.00"));
    }
}
~~~

Nếu static initializer đọc file lớn, gọi remote service hoặc chờ lock, thời gian khởi tạo class có thể kéo dài. Nếu initializer thất bại, JVM có thể ném ExceptionInInitializerError; những lần dùng tiếp theo có thể gặp NoClassDefFoundError do class initialization đã thất bại.

Không nên đặt network call, kết nối database hoặc công việc không giới hạn trong static initializer nếu ứng dụng cần kiểm soát timeout, retry, readiness và shutdown.

## 5. Vì sao class loading có thể làm startup chậm?

### 5.1. Quá nhiều class hoặc classpath lớn

Framework có thể scan package, annotation, service provider, reflection metadata và resource trong nhiều JAR. Một dependency graph lớn làm tăng số class được nạp, metadata được tạo và các lần kiểm tra.

Classpath chứa nhiều thư viện trùng lặp hoặc archive lớn cũng có thể làm việc tìm resource tốn thời gian.

### 5.2. Component scan và reflection

Dependency injection framework thường:

- Quét classpath/package.
- Đọc annotation và generic metadata.
- Xây dựng bean/component definition.
- Resolve constructor và dependency graph.
- Tạo proxy hoặc generated class.
- Thực hiện post-processing và callback.

Các bước này có thể vừa nạp class vừa khởi tạo object. Khi thấy startup chậm, cần phân biệt thời gian scan metadata với thời gian tạo instance hoặc gọi initializer.

### 5.3. ServiceLoader và provider discovery

Service provider discovery có thể đọc descriptor từ nhiều JAR và nạp implementation. Nếu một library có nhiều provider hoặc custom provider thực hiện khởi tạo nặng, startup có thể tăng.

Chỉ đăng ký provider thật sự cần thiết và tránh đặt side effect nặng trong static initializer của provider.

### 5.4. Custom class loader và plugin

Plugin architecture có thể tạo nhiều class loader, mỗi loader có phạm vi class riêng. Nếu plugin scan rộng hoặc tải module từ xa, thời gian startup tăng. Cần đo theo từng plugin và kiểm tra cache/resource reuse.

Khi plugin bị unload/reload, class loader cũ cần không còn reachable để metadata được giải phóng. Đây cũng là điểm liên quan tới Metaspace và memory leak.

## 6. Vì sao application initialization có thể chậm?

Sau khi main bắt đầu, ứng dụng có thể thực hiện nhiều công việc trước khi báo readiness:

- Nạp cấu hình và secret.
- Khởi tạo dependency injection container.
- Mở database connection pool.
- Tạo HTTP client và TLS context.
- Đọc schema, migration hoặc metadata.
- Nạp cache ban đầu.
- Khởi tạo scheduler, executor và consumer.
- Đăng ký listener, route và endpoint.
- Chạy warm-up query hoặc compile template.
- Kiểm tra kết nối tới dependency.

Một công việc có thể hợp lý nhưng đặt sai lifecycle. Ví dụ, preload toàn bộ cache trước readiness làm startup kéo dài; chuyển nó thành background warm-up có thể giảm time-to-ready nhưng cần bảo đảm request không đọc dữ liệu chưa sẵn sàng.

### 6.1. Eager initialization

Eager initialization tạo object hoặc kết nối ngay trong startup.

Ưu điểm:

- Phát hiện cấu hình/dependency lỗi trước khi nhận traffic.
- Request đầu tiên ít phải chịu chi phí khởi tạo.
- Resource quan trọng đã sẵn sàng khi readiness bật.

Nhược điểm:

- Tăng startup time.
- Có thể tạo nhiều resource dù workload không sử dụng.
- Một dependency chậm có thể chặn toàn bộ readiness.

### 6.2. Lazy initialization

Lazy initialization trì hoãn khởi tạo đến lần đầu sử dụng.

Ưu điểm:

- Giảm công việc trên critical path startup.
- Không tạo resource cho tính năng không được dùng.
- Có thể giảm thời gian scale-out trong một số workload.

Nhược điểm:

- Request đầu tiên có thể bị chậm.
- Lỗi cấu hình/dependency có thể xuất hiện muộn khi traffic đã vào.
- Nhiều request đồng thời có thể tranh nhau khởi tạo cùng một component.

Lazy initialization không xóa chi phí; nó chuyển chi phí sang thời điểm khác. Hãy đo cả startup time và first-use latency.

## 7. Readiness không đồng nghĩa JVM đã chạy main

Trong môi trường service, process sống không có nghĩa ứng dụng đã sẵn sàng nhận traffic.

Một readiness criterion có thể yêu cầu:

- HTTP server đã bind port.
- Route và middleware quan trọng đã đăng ký.
- Cấu hình và secret cần thiết đã nạp.
- Connection pool đã tạo được số kết nối tối thiểu.
- Các dependency bắt buộc đã được kiểm tra.
- Cache hoặc metadata bắt buộc đã sẵn sàng.

Không nên chờ mọi tác vụ nền không thiết yếu hoàn tất mới bật readiness. Ngược lại, không bật readiness quá sớm nếu request có thể chạm vào component chưa khởi tạo.

Phân biệt:

- **Liveness:** process/application có còn hoạt động và cần được giữ lại hay restart?
- **Readiness:** instance có thể nhận traffic ngay lúc này không?
- **Startup probe:** cho phép ứng dụng có thời gian khởi động lâu trước khi liveness/readiness được đánh giá theo cấu hình.

Trong Kubernetes, probe được cấu hình ở mức container/pod; thiết kế endpoint phải phản ánh đúng trạng thái ứng dụng, tránh probe phụ thuộc quá nhiều vào một downstream không thiết yếu.

## 8. Đo startup bằng các mốc trong ứng dụng

Có thể ghi mốc bằng một helper đơn giản dùng đồng hồ monotonic:

~~~java
public final class StartupClock {
    private static final long START = System.nanoTime();

    private StartupClock() {}

    public static void mark(String name) {
        long elapsedNanos = System.nanoTime() - START;
        System.out.printf("startup.%s elapsedMs=%.3f%n",
                name, elapsedNanos / 1_000_000.0);
    }
}
~~~

Gọi tại các mốc:

~~~java
public static void main(String[] args) {
    StartupClock.mark("main-entered");
    loadConfiguration();
    StartupClock.mark("configuration-loaded");
    initializeDependencies();
    StartupClock.mark("dependencies-ready");
    startHttpServer();
    StartupClock.mark("server-started");
    StartupClock.mark("readiness-enabled");
}
~~~

Đây là ví dụ minh họa; trong ứng dụng thật, nên dùng structured logging hoặc metrics và gắn instance/deployment identity. Không ghi secret hoặc dữ liệu nhạy cảm trong marker.

### 8.1. Dùng span/timeline thay vì chỉ log tổng

Nếu có tracing hoặc startup instrumentation, tạo span cho từng bước lớn:

- Load configuration.
- Scan components.
- Initialize database pool.
- Warm cache.
- Start listener.
- Publish readiness.

Mỗi span nên có duration và kết quả, nhưng không nên tạo hàng nghìn span nhỏ nếu chúng làm tăng overhead hoặc khó đọc.

### 8.2. Ghi timestamp nhất quán

Để so sánh giữa process và nền tảng:

- Ghi wall-clock timestamp kèm timezone cho tương quan log.
- Dùng monotonic clock để đo duration trong cùng process.
- Ghi deployment/version, container ID và JVM PID.
- Không trộn timestamp từ máy khác mà không tính đến clock skew.

## 9. Dùng unified logging để quan sát class loading

HotSpot hỗ trợ unified logging với các tag class. Ví dụ:

~~~bash
java -Xlog:class+load=info:file=class-load.log:time,uptime,level,tags -jar app.jar
~~~

Log này ghi class loading cùng thời gian/uptime và thông tin tag. Nó giúp:

- Xác định class nào được nạp.
- Tìm nguồn hoặc class loader liên quan theo định dạng log.
- So sánh class loading giữa hai phiên bản ứng dụng.
- Tìm nhóm package/library được nạp nhiều trong startup.

Có thể tăng mức chi tiết nếu cần, nhưng log quá chi tiết có thể tạo nhiều dữ liệu và ảnh hưởng startup. Hãy bật trong cửa sổ điều tra.

### 9.1. Quan sát class initialization

Trên HotSpot hỗ trợ unified logging, có thể bật tag initialization:

~~~bash
java -Xlog:class+init=info -jar app.jar
~~~

Log giúp nhận biết thời điểm class initialization. Không phải mọi chi tiết của application bootstrap đều được biểu diễn trong class init log; static initializer chỉ là một phần của startup.

### 9.2. Phân tích class load log

Khi so sánh hai lần khởi động:

1. Dùng cùng JDK, flags và môi trường.
2. Ghi lại thời gian process start và readiness.
3. Lọc các class load theo package hoặc class loader.
4. Xác định các nhóm class xuất hiện nhiều hoặc nạp muộn.
5. Đối chiếu với component scan, ServiceLoader, reflection và plugin startup.
6. Chỉ tối ưu nhóm có liên hệ với critical path.

Số class load cao không tự chứng minh startup kém. Một số class cần thiết phải nạp; điều quan trọng là chi phí và thứ tự của chúng.

## 10. Dùng Java Flight Recorder trong startup

JFR ghi nhận event runtime theo timeline. Recording ngắn từ lúc khởi động có thể cho thấy class loading, compilation, thread activity, allocation, file I/O và các hoạt động JVM khác.

Ví dụ:

~~~bash
java -XX:StartFlightRecording=name=startup,settings=profile,filename=startup.jfr,dumponexit=true -jar app.jar
~~~

Hoặc với một JVM đang chạy:

~~~bash
jcmd 18420 JFR.start name=startup settings=profile duration=120s filename=startup.jfr
~~~

Khi phân tích:

- Xem recording bắt đầu ở thời điểm nào so với process launch.
- Kiểm tra event ClassLoad/ClassDefine và class loader statistics nếu có.
- Xem JIT Compilation và execution samples.
- Xem file I/O hoặc socket events có duration dài.
- Xem thread nào đang chạy, park hoặc chờ lock.
- Đối chiếu GC event và allocation trong giai đoạn startup.
- Gắn các event với startup markers của ứng dụng.

JFR được khởi động từ JVM option không nhất thiết ghi được mọi hoạt động trước khi VM hoàn tất phần khởi tạo cần thiết. Nếu cần đo từ trước khi JVM tạo xong, phải kết hợp process supervisor timestamps, OS metrics và application markers.

### 10.1. JFR không thay thế class load logging

JFR cung cấp timeline và nhiều event runtime; unified logging có thể cung cấp chi tiết class load/init theo tag. Dùng hai nguồn bổ sung nhau:

- Class log để thấy lớp nào được nạp/khởi tạo.
- JFR để thấy hoạt động runtime, CPU sample, I/O và compilation trong cùng khoảng.
- Application markers để xác định component nào đang được khởi tạo.

## 11. JIT compilation và startup warm-up

JVM thường dùng interpreter và tiered compilation để cân bằng thời gian khởi động với hiệu năng steady-state. Method nóng có thể được biên dịch qua các mức tối ưu hóa sau khi runtime thu thập profile.

Hệ quả:

- Startup nhanh không nhất thiết đồng nghĩa throughput ngay lập tức cao nhất.
- Request đầu tiên có thể chịu chi phí class loading, lazy initialization và JIT compilation.
- Warm-up traffic có thể làm latency thay đổi trước khi ổn định.
- Một số ứng dụng có thể chủ động warm-up endpoint hoặc method quan trọng trước readiness.

### 11.1. Warm-up có mục tiêu

Warm-up nên:

- Đại diện cho các đường code quan trọng.
- Dùng dữ liệu an toàn, không tạo side effect nghiệp vụ.
- Có giới hạn thời gian và số lần gọi.
- Không tạo tải vượt CPU quota.
- Đo được tác động lên readiness và tài nguyên.

Không nên gửi một lượng request giả lớn vào production để ép JIT compile mà chưa đánh giá ảnh hưởng tới database, cache, downstream và CPU.

### 11.2. Đừng tối ưu JIT chỉ bằng flags tùy tiện

Các flags thay đổi compilation tier hoặc chính sách compiler có thể làm startup tốt hơn trong một workload nhưng làm steady-state throughput/latency xấu đi. Trước khi thay đổi:

1. Ghi baseline startup và steady-state.
2. Xác định compilation event hoặc method có liên quan.
3. Thay một flag tại một thời điểm.
4. Benchmark trên cùng workload và giới hạn CPU/memory.
5. So sánh cả startup, first-request và steady-state.

## 12. Class Data Sharing (CDS) và AppCDS

CDS cho phép JVM dùng archive chứa dữ liệu class đã được xử lý trước để giảm một phần chi phí class loading và footprint. AppCDS mở rộng cơ chế này cho các class của ứng dụng trong những cấu hình được hỗ trợ.

### 12.1. CDS mặc định

Nhiều bản JDK cung cấp CDS archive cho các lớp nền tảng. HotSpot có thể dùng archive này theo cấu hình mặc định của runtime.

Các tùy chọn thường gặp:

| Flag | Ý nghĩa |
|---|---|
| -Xshare:auto | JVM tự quyết định dùng archive nếu phù hợp |
| -Xshare:on | Yêu cầu dùng CDS archive; lỗi nếu không thể dùng theo điều kiện runtime |
| -Xshare:off | Tắt CDS |
| -XX:SharedArchiveFile | Chỉ định archive file theo hỗ trợ của JDK |

Không phải mọi archive đều tương thích với mọi JDK build, OS, kiến trúc hoặc cách đóng gói. Hãy tạo và sử dụng archive bằng runtime tương thích.

### 12.2. AppCDS và archive ứng dụng

Một quy trình tổng quát là chạy ứng dụng trong một lần training/recording class list, tạo archive, rồi dùng archive đó trong lần khởi động tiếp theo. Cú pháp cụ thể phụ thuộc JDK; các cơ chế thường gặp gồm class list, -Xshare:dump và -XX:ArchiveClassesAtExit.

Ví dụ minh họa trên JDK hỗ trợ dynamic archive:

~~~bash
java -XX:ArchiveClassesAtExit=app-cds.jsa -cp app.jar com.example.Main
~~~

Lần chạy sau có thể dùng archive:

~~~bash
java -XX:SharedArchiveFile=app-cds.jsa -cp app.jar com.example.Main
~~~

Đây là ví dụ khái niệm; kiểm tra tài liệu và cú pháp của JDK cụ thể. Archive phụ thuộc classpath/module path, runtime build và các điều kiện tạo archive. Nếu ứng dụng thay đổi dependency thường xuyên, cần quy trình tái tạo archive trong build/release.

### 12.3. CDS không giải quyết application initialization

CDS có thể giảm một phần chi phí nạp/khởi tạo dữ liệu class, nhưng không tự:

- Mở database connection.
- Tạo object graph của dependency injection container.
- Nạp cache nghiệp vụ.
- Chạy static initializer có side effect.
- Chờ remote service.
- Thực hiện warm-up của business method.

Vì vậy, CDS hữu ích khi class loading là phần đáng kể của startup; nó không thay thế việc tối ưu application bootstrap.

## 13. Tối ưu startup theo đúng bottleneck

### 13.1. Nếu OS/container startup chậm

- Kiểm tra image pull, image size, volume mount và init container.
- Giảm layer không cần thiết và tránh tải artifact từ network khi process bắt đầu.
- Đặt resource requests/limits phù hợp.
- Kiểm tra secret/config injection và startup command.

### 13.2. Nếu JVM initialization chậm

- Kiểm tra số lượng agent và instrumentation.
- Xem JVM flags, CDS archive và runtime image.
- Đo native library loading.
- So sánh JDK build và kiến trúc.
- Không bật profiling/logging chi tiết lâu dài nếu overhead không cần thiết.

### 13.3. Nếu class loading/linking chậm

- Loại dependency không dùng và JAR trùng lặp.
- Thu hẹp package scan.
- Hạn chế reflection/service discovery không cần thiết.
- Tối ưu custom class loader và plugin scan.
- Xem xét CDS/AppCDS sau khi đo class loading là bottleneck.

### 13.4. Nếu class initialization chậm

- Chuyển I/O hoặc remote call ra khỏi static initializer.
- Tránh tạo object graph lớn khi class mới được dùng.
- Kiểm tra lock contention trong initialization.
- Làm rõ dependency giữa các initializer.
- Đưa công việc có thể trì hoãn sang lifecycle stage có timeout và readiness policy rõ ràng.

### 13.5. Nếu application initialization chậm

- Chia startup thành component và đo duration từng component.
- Khởi tạo song song chỉ khi dependency độc lập và thread-safe.
- Chuyển tác vụ không thiết yếu sang background sau readiness.
- Giới hạn timeout/retry của dependency.
- Tránh preload toàn bộ dữ liệu nếu chỉ cần một phần để phục vụ traffic.
- Dùng lazy initialization có kiểm soát và đo first-use latency.

### 13.6. Nếu first request chậm

- Xem lazy class loading và lazy bean creation.
- Đo JIT compilation và allocation trong request đầu.
- Warm-up một tập endpoint nhỏ đại diện nếu lợi ích lớn hơn chi phí.
- Phân biệt cold cache với startup JVM.
- Không đưa readiness lên trước khi endpoint quan trọng có thể phục vụ đúng.

## 14. Startup và phân phối artifact

Startup time còn chịu ảnh hưởng của cách đóng gói và phân phối ứng dụng:

- **Classpath JAR:** ứng dụng và dependency được phân phối dưới dạng JAR, launcher nạp theo classpath.
- **Executable/fat JAR:** nhiều dependency được đóng gói cùng ứng dụng; thuận tiện triển khai nhưng cần xem cách loader xử lý nested archive.
- **jlink runtime image:** tạo runtime image chứa các module JDK cần thiết, giảm phần runtime không dùng và có thể giúp image gọn hơn.
- **jpackage:** tạo gói cài đặt ứng dụng theo nền tảng; phù hợp một số hình thức phân phối desktop/server.
- **Container image:** đóng gói runtime và application artifact; layer/cache ảnh hưởng thời gian pull và deploy.

Ví dụ tạo runtime image bằng jlink:

~~~bash
jlink --add-modules java.base,java.logging,java.sql \
      --output runtime-image
~~~

Danh sách module phải phù hợp dependency thực tế. Công cụ jdeps có thể hỗ trợ phân tích module dependency, nhưng reflection hoặc service loading có thể khiến việc suy luận tự động chưa đầy đủ.

Runtime image nhỏ hơn không bảo đảm startup nhanh hơn trong mọi trường hợp. Hãy đo image pull, process launch, class loading và application initialization riêng.

## 15. Quy trình điều tra startup chậm

1. **Định nghĩa mục tiêu:** process start, JVM ready, readiness, first request hay steady state.
2. **Xác định môi trường:** JDK vendor/version, flags, OS/container, CPU/memory limits và artifact version.
3. **Ghi baseline:** nhiều lần khởi động trong điều kiện tương đương; tách cold start và warm start.
4. **Đặt startup markers:** process, main, configuration, framework, pool, cache, server và readiness.
5. **Bật class load/init logging:** chỉ trong cửa sổ đo có kiểm soát.
6. **Thu JFR:** xem class loading, compilation, execution samples, thread, I/O, GC và allocation.
7. **Tìm critical path:** xác định component hoặc dependency chặn readiness.
8. **Phân loại nguyên nhân:** OS/image, JVM, class loading, class initialization, application initialization hoặc warm-up.
9. **Chọn một thay đổi:** giảm scan, chuyển static I/O, lazy init, parallelize dependency độc lập hoặc dùng CDS.
10. **Đo lại:** cùng JDK, artifact, workload, container limits và số lần chạy.
11. **Kiểm tra first request và steady state:** tránh cải thiện startup bằng cách chuyển toàn bộ chi phí sang request đầu.
12. **Theo dõi production:** startup duration, readiness duration, restart count và lỗi initialization.

~~~mermaid
flowchart TD
    A[Startup cham] --> B[Chot moc process, JVM, readiness, first request]
    B --> C[Thu marker, class log va JFR]
    C --> D{Bottleneck o dau?}
    D -->|OS/container| E[Image, mount, config, resource]
    D -->|JVM/class| F[VM init, load, link, init, CDS]
    D -->|Application| G[Scan, dependency, pool, cache, I/O]
    D -->|First request| H[Lazy init, JIT, cold cache]
    E --> I[Thay mot yeu to]
    F --> I
    G --> I
    H --> I
    I --> J[Do lai startup, first request va steady state]
~~~

## 16. Ví dụ phân tích một startup chậm

Giả sử một service mất 18 giây từ process start đến readiness. Các marker cho thấy:

| Giai đoạn | Duration |
|---|---:|
| Process start đến main | 1,2 giây |
| Configuration và framework scan | 3,8 giây |
| Tạo dependency graph và static initialization | 4,5 giây |
| Database pool và remote dependency checks | 6,0 giây |
| HTTP server bind và readiness | 2,5 giây |
| **Tổng wall-clock** | **18,0 giây** |

Trong ví dụ, bottleneck lớn nhất là database pool và remote checks. Giảm số class load sẽ không xử lý phần 6 giây này.

Có thể xem lại:

- Connection pool đang tạo bao nhiêu kết nối đồng bộ?
- Có thể mở kết nối tối thiểu trước readiness và mở rộng dần sau không?
- Remote check có timeout/retry quá dài không?
- Những dependency nào thật sự bắt buộc trước readiness?
- Có thể kiểm tra độc lập song song mà không gây quá tải dependency không?

Sau thay đổi, phải đo lại cả readiness và request đầu tiên. Nếu readiness nhanh hơn nhưng request đầu tiên phải tự khởi tạo pool hoặc chờ dependency, chi phí chỉ bị chuyển vị trí.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVM startup và application startup là một | JVM có thể sẵn sàng trước khi framework và dependency hoàn tất |
| Class loading đồng nghĩa class initialization | Loading, linking và initialization là các giai đoạn khác nhau |
| Tất cả class đều được nạp ngay khi VM bắt đầu | Nhiều class được nạp lazy khi được tham chiếu |
| Resolution luôn xảy ra ngay sau loading | Một số symbolic reference được resolve lazy |
| Static initializer chỉ nên gán constant | Nó có thể chạy I/O hoặc tạo object, làm chậm class initialization |
| Nhiều class được nạp nghĩa là class loading chắc chắn là bottleneck | Cần đo duration và critical path, không chỉ đếm class |
| Lazy initialization làm mất chi phí | Nó chuyển chi phí sang lần sử dụng đầu tiên |
| Readiness true chỉ cần process còn sống | Readiness phải phản ánh khả năng phục vụ request theo tiêu chí đã chọn |
| JFR từ startup option ghi được mọi hoạt động trước VM init | Recording chỉ bắt đầu khi JFR/runtime có thể hoạt động; cần OS/process timestamps cho giai đoạn sớm hơn |
| CDS làm ứng dụng khởi động nhanh trong mọi trường hợp | CDS giảm một phần class data loading; không bỏ qua framework, I/O hoặc business initialization |
| Tối ưu startup không cần đo steady state | Cần kiểm tra first-request latency và steady-state throughput sau thay đổi |
| Runtime image nhỏ hơn luôn startup nhanh hơn | Image pull, class loading và application initialization là các yếu tố khác nhau |

## 18. Tự kiểm tra kiến thức

1. Phân biệt process start, JVM ready, main entered, application ready và first request.
2. Vì sao không thể cộng máy móc duration của các event song song?
3. Phân biệt class loading, linking và initialization.
4. Bootstrap, platform, application và custom class loader có vai trò gì?
5. Vì sao cùng tên class do hai defining class loader khác nhau lại là hai kiểu khác nhau?
6. Static initializer có thể gây startup chậm hoặc lỗi initialization như thế nào?
7. Component scan, reflection và ServiceLoader ảnh hưởng startup ra sao?
8. Eager và lazy initialization chuyển chi phí giữa startup và first request như thế nào?
9. Readiness, liveness và startup probe khác nhau thế nào?
10. Dùng unified logging để quan sát class load/init ra sao?
11. JFR giúp liên kết class loading, JIT, I/O và thread activity như thế nào?
12. CDS/AppCDS giúp gì và không giải quyết phần nào của application initialization?
13. Khi nào nên chuyển công việc khởi tạo sang background?
14. Xây dựng quy trình đo và tối ưu startup mà không làm xấu first-request latency.

## 19. Ghi nhớ

Startup gồm nhiều lớp: OS/container tạo process, launcher tạo VM, JVM khởi tạo runtime, class loader thực hiện loading/linking/initialization, rồi ứng dụng dựng dependency và báo readiness. Hãy đo các mốc process start, main, component ready, readiness, first request và steady state bằng timestamp nhất quán. Class loading khác linking và class initialization; static initializer, framework scan, reflection, ServiceLoader, plugin và I/O có thể làm critical path dài. Dùng unified logging để quan sát class load/init, JFR để xem runtime timeline và application markers để nhận diện component. CDS/AppCDS giảm một phần chi phí class data nhưng không thay thế tối ưu application bootstrap. Mọi thay đổi cần được đo lại trong cùng môi trường, đồng thời kiểm tra first-request latency và steady-state behavior.
