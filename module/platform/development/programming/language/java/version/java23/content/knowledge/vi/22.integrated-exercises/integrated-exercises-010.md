# Đánh giá ZGC, build sạch và nghiệm thu theo ma trận phiên bản

> Capstone cập nhật ngày 29-11-2026, dùng Oracle JDK 27 làm JDK đích. JDK 27 là GA; hãy ghi lại chính xác vendor, version và build của bộ JDK đang chạy. G1 vẫn là garbage collector mặc định của HotSpot. Muốn dùng ZGC phải chọn rõ bằng **-XX:+UseZGC**. Từ JDK 24, ZGC chỉ còn chế độ generational; không dùng cờ cũ **-XX:+ZGenerational**.

Bài thực hành mô phỏng một lần nâng cấp ứng dụng Java lên JDK 27 và đánh giá việc chuyển từ G1 sang Generational ZGC. Bạn sẽ tạo build sạch, xác minh API và class-file target, kiểm tra preview/incubator dependency, xác nhận runtime flags, chạy regression suite, đo latency/throughput, thu GC log và JFR, sau đó đưa ra quyết định go/no-go có bằng chứng.

Không kết luận nâng cấp thành công chỉ vì build xanh hoặc JVM khởi động được. Artifact phải đúng release mục tiêu, runtime phải đúng JDK/flags đã nghiệm thu, regression suite phải đạt, và workload đại diện phải đáp ứng SLO trong ngân sách CPU/bộ nhớ.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Xác nhận compiler, build tool, test runtime và production runtime dùng đúng JDK.
- Tạo build sạch, tái lập được bằng Maven Wrapper hoặc Gradle Wrapper.
- Dùng **--release** để kiểm soát source rules, API được phép gọi và class-file target.
- Phát hiện class file dùng preview feature hoặc phụ thuộc incubator module.
- Kiểm tra dependency tới JDK internal API và module không được đóng gói đúng.
- Xác minh collector thực sự chạy bằng runtime flags và GC log.
- So sánh baseline, JDK 27 + G1 và JDK 27 + ZGC trên cùng workload.
- Thu thập JFR và diagnostic data mà không làm sai lệch phép benchmark chính.
- Lập hồ sơ provenance của source, build, artifact, JDK và runtime.
- Áp dụng tiêu chí go/no-go, canary và rollback có thể thực hiện được.

## 2. Kịch bản và ma trận phiên bản

Giả sử dịch vụ đang chạy trên JDK cũ với G1 và cần nâng lên JDK 27. Sau khi nâng JDK, đội vận hành muốn biết liệu Generational ZGC có cải thiện tail latency đủ để chấp nhận chi phí CPU/throughput hay không.

Chạy ba cấu hình để tách ảnh hưởng của JDK và collector:

| Lượt | Artifact | Runtime | Collector | Mục tiêu |
| --- | --- | --- | --- | --- |
| A — Baseline | Artifact production hiện tại | JDK production hiện tại | Collector hiện tại | Ghi nhận hành vi trước nâng cấp |
| B — JDK candidate | Artifact build sạch trên JDK 27 | JDK 27 | G1 | Đo ảnh hưởng của nâng JDK trong khi giữ collector |
| C — ZGC candidate | Cùng artifact với lượt B | JDK 27 | Generational ZGC | Đo ảnh hưởng khi chuyển collector |

Nếu không thể chạy lượt A, phải ghi rõ giới hạn này và dùng số liệu production gần nhất làm baseline. Không so sánh hai lượt có workload, CPU quota, memory limit, dataset hoặc cấu hình ứng dụng khác nhau rồi quy toàn bộ chênh lệch cho GC.

### Chốt target release của artifact

Trong ví dụ, ứng dụng vẫn phải hỗ trợ Java 23 nên build bằng JDK 27 với release target 23. Nếu sản phẩm chỉ hỗ trợ JDK 27 trở lên, đổi target thành 27. Hãy lấy giá trị từ chính sách hỗ trợ runtime của sản phẩm:

- JDK dùng để chạy compiler/build tool: 27.
- Release tối thiểu mà artifact phải chạy: 23 trong ví dụ.
- JDK runtime dùng để nghiệm thu candidate: 27.

**--release 23** không biến toàn bộ dependency thành bytecode Java 23. Nó chỉ giới hạn source/API và class file do lần compile đó tạo ra. Dependency JAR, generated class, plugin và agent vẫn phải được kiểm tra riêng.

## 3. Kiểm tra JDK và build tool trước khi build

Mở PowerShell tại thư mục gốc repository. Đặt JAVA_HOME tới bản JDK 27 được phê duyệt; thay đường dẫn ví dụ bằng nơi cài đặt thực tế:

~~~powershell
$env:JAVA_HOME = 'C:\Java\jdk-27'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
where.exe java
where.exe javac
~~~

Kết quả mong đợi:

- **java -version** báo Java 27 và vendor/build dự kiến.
- **javac -version** báo cùng major release 27.
- Đường dẫn đầu tiên của **where.exe java** và **where.exe javac** nằm dưới JAVA_HOME đã chọn.

Nếu ứng dụng dùng Maven Wrapper:

~~~powershell
.\mvnw.cmd -version
~~~

Nếu dùng Gradle Wrapper:

~~~powershell
.\gradlew.bat --version
~~~

Phần output về JVM của build tool phải xác nhận JDK 27. Việc **java -version** đúng nhưng Maven/Gradle chạy bằng JDK khác vẫn là lỗi cấu hình. Với Gradle, phân biệt JVM chạy Gradle daemon, Java toolchain dùng để compile và Java launcher dùng để chạy test.

Ghi lại các thông tin môi trường:

~~~powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.home|java.vendor|java.version|os.arch|file.encoding|user.timezone'
~~~

Lưu vendor, full version/build, java.home, kiến trúc, encoding và timezone vào biên bản. JDK 27 có nhiều update build; không chỉ ghi “Java 27”.

## 4. Cấu hình release/API target và chạy build sạch

### Maven

Trong Maven project, khai báo release target rõ ràng trong properties:

~~~xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Với JDK 27, chạy clean verify:

~~~powershell
.\mvnw.cmd -B -ntp clean verify
~~~

Để thử một target khác mà không sửa POM, có thể truyền property tương ứng:

~~~powershell
.\mvnw.cmd -B -ntp clean verify -Dmaven.compiler.release=27
~~~

Chỉ dùng target 27 nếu runtime tối thiểu của sản phẩm thực sự là JDK 27. Không nâng release target chỉ để làm build qua; việc đó có thể khiến artifact không còn chạy trên JDK tối thiểu cũ.

### Gradle

Với Gradle, cố định toolchain cho compiler/test và release cho bytecode:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
}
~~~

Sau đó chạy:

~~~powershell
.\gradlew.bat clean check --no-build-cache
~~~

**clean** xóa output build cũ; **--no-build-cache** tránh lấy kết quả task từ build cache. Dependency vẫn cần được pin version và quản lý bằng lockfile hoặc cơ chế dependency management của dự án.

### Ý nghĩa của --release

**javac --release N** kết hợp ba việc:

1. Kiểm tra source theo quy tắc ngôn ngữ của release N.
2. Giới hạn code được biên dịch vào API Java SE/JDK được công bố ở release N.
3. Sinh class file target cho release N.

Không ghép **--release** với **--source** hoặc **--target**; các tùy chọn này loại trừ lẫn nhau. Chỉ đặt **-source** và **-target** riêng lẻ không giới hạn API mới hơn mà code có thể gọi. Với JDK hiện đại, **--release** là lựa chọn phù hợp để kiểm tra target API.

**Kết quả mong đợi:** build sạch hoàn tất, test pass, không có source nào vô tình gọi API mới hơn target release. Nếu compile thất bại vì API không tồn tại ở release 23, phải quyết định nâng minimum runtime hoặc thay API; không xóa lỗi bằng cách bỏ **--release**.

## 5. Kiểm tra preview feature và incubator module

Preview và incubator có vòng đời khác API Java SE ổn định. Trước khi nghiệm thu, kiểm tra cấu hình compiler, runtime flags, dependency và class file.

### Preview feature

Nếu không chủ đích dùng preview feature, build và runtime không được bật **--enable-preview**. Tìm cấu hình trong file build:

~~~powershell
rg -n --glob "*.xml" --glob "*.gradle" --glob "*.gradle.kts" --glob "*.properties" "enable-preview|jdk.incubator|--add-modules" .
~~~

Nếu lệnh không tìm thấy chuỗi nào, ripgrep trả exit code 1; đây là kết quả bình thường cho một project không khai báo các tùy chọn đó. Nếu có kết quả, xác định module/source set nào cần nó và ai phê duyệt. Preview feature của JDK 27 chỉ được compile bằng **--enable-preview --release 27** và chạy trên đúng JDK 27 với **--enable-preview**. Không thể dùng preview của JDK 27 rồi xem artifact như binary portable sang JDK 23, 25 hoặc 26.

Class file dùng preview feature có minor version **65535**. Trên JDK 27, major version là **71**; class file preview có cặp version **71.65535**. Với artifact target Java 23, class file thông thường có major version **67** và minor version **0**.

Kiểm tra class chính của ứng dụng:

~~~powershell
javap -verbose -classpath target\classes com.example.Main |
    Select-String 'minor version|major version'
~~~

Thay **com.example.Main** bằng tên class thực tế. Với Gradle, thư mục class thường nằm dưới **build\classes\java\main**.

Nếu artifact là JAR, giải nén vào thư mục kiểm tra riêng và kiểm tra các class quan trọng, đặc biệt class do plugin, enhancer, proxy generator hoặc annotation processor tạo. Một class preview nằm sâu trong dependency cũng có thể làm runtime cũ từ chối load.

### Incubator module

Trên JDK 27, Vector API vẫn là incubator API. Nếu ứng dụng chủ đích dùng module **jdk.incubator.vector**, compile và runtime phải cấu hình module tương ứng, ví dụ **--add-modules jdk.incubator.vector**. API incubator có thể thay đổi giữa các JDK; cần compile/test lại theo đúng JDK đích và không xem nó là hợp đồng Java SE ổn định.

Kiểm tra dependency module:

~~~powershell
jdeps --print-module-deps target\app.jar
~~~

Nếu output chứa module **jdk.incubator.***, ghi rõ module, phiên bản JDK cung cấp module và cờ runtime cần thiết. Nếu sản phẩm không chủ đích dùng incubator API, sự xuất hiện của module là điều cần điều tra trước khi go.

### Kiểm tra JDK internal API và dependency thiếu

~~~powershell
jdeps --jdk-internals --recursive target\app.jar
jdeps --missing-deps target\app.jar
~~~

Kết quả mong đợi:

- Không có dependency tới JDK internal API chưa được chấp thuận.
- Không có dependency bị thiếu trong classpath/module path dùng để phân tích.
- Mọi module incubator được ghi nhận và có quyết định rõ ràng.

**jdeps** là phân tích tĩnh; nó không phát hiện mọi class được nạp bằng tên chuỗi, resource lookup hoặc plugin path. Vì vậy vẫn cần integration test cho reflection, service loading và plugin.

## 6. Kiểm tra class-file target và artifact

JDK 27 dùng class-file major version **71**. Một số mốc thường gặp:

| Java release | Major version |
| --- | ---: |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 23 | 67 |
| Java 24 | 68 |
| Java 25 | 69 |
| Java 26 | 70 |
| Java 27 | 71 |

Nếu project đặt **--release 23**, class do project compile phải có major version 67. Nếu đặt **--release 27**, major version phải là 71. Kiểm tra cả class trong dependency vì **--release** không hạ version của JAR bên thứ ba.

Liệt kê nội dung artifact:

~~~powershell
jar tf target\app.jar
~~~

Với modular JAR, xem module descriptor:

~~~powershell
jar --describe-module --file target\app.jar
~~~

Lưu hash của artifact:

~~~powershell
Get-FileHash target\app.jar -Algorithm SHA256
~~~

Hash giúp xác nhận file được đưa sang staging/canary đúng là artifact đã qua kiểm thử. Nếu build tạo nhiều JAR, hãy ghi hash của từng artifact và phân biệt application JAR với dependency JAR.

## 7. Ghi nhận provenance của build và runtime

Trước khi chạy benchmark, tạo một bản ghi provenance tối thiểu:

~~~powershell
git rev-parse HEAD
git status --short
java -version
javac -version
.\mvnw.cmd -version
Get-FileHash target\app.jar -Algorithm SHA256
~~~

Nếu dùng Gradle, thay lệnh Maven bằng **.\gradlew.bat --version**. Ghi lại:

| Thành phần | Bằng chứng cần lưu |
| --- | --- |
| Source | Git commit, branch/tag, trạng thái working tree |
| Build tool | Maven/Gradle Wrapper version và JVM chạy build |
| Compiler | Vendor, full JDK version/build và release target |
| Dependencies | Lockfile hoặc dependency tree, phiên bản plugin/agent |
| Artifact | Đường dẫn, kích thước, SHA-256, build timestamp |
| Runtime | JDK vendor/build, OS, CPU architecture, container image digest |
| JVM config | Full command line, heap flags, collector, module/preview flags |
| Test | Test report, dataset/workload version, thời điểm chạy |

Với container, ghi image digest thay vì chỉ ghi tag có thể thay đổi. Với deployment thật, dùng **jcmd** để xác minh JVM đang chạy, không chỉ dựa vào Dockerfile hoặc manifest.

~~~powershell
jcmd -l
$javaPid = 12345 # Thay bằng PID của tiến trình ứng dụng cần kiểm tra.
jcmd $javaPid VM.version
jcmd $javaPid VM.flags
~~~

**jcmd** phải chạy trên cùng máy và cùng user/group hiệu lực với JVM mục tiêu. Lệnh **VM.flags** giúp xác nhận collector và các flag thực tế sau khi launcher, service wrapper hoặc biến môi trường đã ghép cấu hình.

## 8. Chuẩn bị baseline và workload

Trước khi chạy G1/ZGC, cố định:

- Cùng artifact và cùng commit cho lượt JDK 27 + G1 và JDK 27 + ZGC.
- Cùng dataset, seed, tỷ lệ request và thời gian warm-up.
- Cùng CPU quota, memory limit, số instance và giới hạn thread.
- Cùng dependency service, database, broker và cache policy.
- Cùng JVM heap budget; ghi rõ mọi khác biệt về Xms/Xmx.
- Cùng công cụ tạo tải và cùng cấu hình instrumentation.

Kịch bản tối thiểu:

| Giai đoạn | Cách chạy | Mục đích |
| --- | --- | --- |
| Warm-up | Tải thấp đến khi JIT/cache ổn định | Loại ảnh hưởng khởi động khỏi cửa sổ đo |
| Ramp-up | Tăng tải từng nấc, ví dụ 25%, 50%, 75%, 100% | Tìm điểm bắt đầu suy giảm |
| Peak steady-state | Giữ tải đỉnh dự kiến 30–60 phút hoặc theo chu kỳ dịch vụ | Đo khả năng duy trì SLO |
| Spike | Tăng nhanh tới mức burst đã xác định rồi hạ tải | Kiểm tra allocation burst và khả năng phục hồi |
| Soak | Giữ tải đại diện nhiều giờ | Phát hiện xu hướng heap/CPU tăng theo thời gian |
| Recovery | Trở lại tải bình thường | Xác nhận queue, latency và heap ổn định trở lại |

Thời lượng trên là gợi ý để lập kế hoạch, không phải quy định của ZGC. Dịch vụ có batch theo giờ hoặc cache warm-up dài cần thời lượng đủ bao phủ các chu kỳ đó. Không để load generator hoặc database thành bottleneck trước JVM; nếu điều đó xảy ra, bài test không đo được giới hạn GC của ứng dụng.

## 9. Khởi chạy G1 và Generational ZGC với GC logging

Tạo thư mục log trước:

~~~powershell
New-Item -ItemType Directory -Force logs | Out-Null
~~~

### Lượt B — JDK 27 + G1

G1 là default collector của HotSpot JDK 27. Trong capstone, bật tường minh để ma trận so sánh dễ đọc:

~~~powershell
java -XX:+UseG1GC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/g1-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar target\app.jar
~~~

### Lượt C — JDK 27 + ZGC

~~~powershell
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/zgc-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar target\app.jar
~~~

Heap 2–6 GB chỉ là giá trị minh họa. Chọn Xms/Xmx theo live set, allocation rate, headroom cần thiết và memory limit của container. Tổng RAM process còn có metaspace, code cache, thread stack, direct buffer và native memory; không cấp toàn bộ memory limit cho Java heap.

ZGC là collector concurrent. Heap phải chứa được live set và còn đủ headroom để phục vụ allocation trong lúc GC chạy. Headroom cần thiết phụ thuộc mạnh vào allocation rate và live set. **-XX:SoftMaxHeapSize** là soft limit cho heuristic, không phải hard cap; ZGC vẫn có thể tăng tới Xmx nếu cần tránh ứng dụng bị stall.

JDK 27 ZGC đã generational. Không truyền **-XX:+ZGenerational** hoặc **-XX:-ZGenerational**; cờ này đã bị loại bỏ từ JDK 24. G1 vẫn là GC mặc định, nên chỉ thấy JDK 27 trong version output không có nghĩa ứng dụng đang chạy ZGC.

### Diễn giải GC log

Đọc GC log để kiểm tra:

- Collector nào được khởi tạo.
- Số lượng và phân phối pause time.
- Tần suất chu kỳ GC và khoảng cách giữa các chu kỳ.
- Heap occupancy trước/sau GC và xu hướng live set.
- Có allocation stall hoặc chu kỳ GC không theo kịp allocation hay không.
- Có safepoint hoặc pause bất thường trùng với p99 latency hay không.

ZGC được thiết kế cho pause rất thấp; tài liệu JDK 27 mô tả maximum pause dưới một millisecond. Đây là đặc tính thiết kế của collector, không phải bảo đảm p99 request hoặc toàn bộ ứng dụng luôn dưới một millisecond. CPU, scheduling, lock, network và database vẫn ảnh hưởng latency.

## 10. Thu thập JFR và diagnostic data

JFR là framework ghi event tích hợp trong JDK. Template **default.jfc** có overhead thấp nhưng không thu heap statistics hoặc allocation profiling; **profile.jfc** ghi nhiều dữ liệu hơn và có thể tác động hiệu năng. Vì vậy:

- Dùng lượt benchmark chính với mức instrumentation giống nhau giữa G1 và ZGC.
- Chạy profiling riêng trong cửa sổ ngắn nếu cần phân tích allocation hoặc bottleneck.
- Không so sánh trực tiếp hai lượt có một bên bật profile và bên kia không bật.

### Ghi JFR khi khởi động

~~~powershell
java -XX:+UseZGC -Xms2g -Xmx6g -Xlog:gc*,safepoint:file=logs/zgc-jfr-gc.log:time,uptime,level,tags:filecount=5,filesize=20M -XX:StartFlightRecording=filename=logs/zgc-profile.jfr,settings=profile,duration=15m -jar target\app.jar
~~~

### Ghi JFR cho JVM đang chạy

~~~powershell
$javaPid = 12345 # Thay bằng PID của tiến trình ứng dụng cần ghi JFR.
jcmd $javaPid JFR.start name=Capstone settings=profile duration=15m filename=logs/capstone.jfr
jcmd $javaPid JFR.check
~~~

Sau khi recording kết thúc:

~~~powershell
jfr summary logs\capstone.jfr
jfr print --categories GC logs\capstone.jfr
jfr print --events jdk.ObjectAllocationSample logs\capstone.jfr
~~~

Nếu một event không có trong recording, kiểm tra template và event settings trước khi kết luận ứng dụng không phát sinh hoạt động đó. Recording profile có thể có overhead; giữ thời lượng và template nhất quán khi so sánh.

### Kiểm tra runtime trong cửa sổ đo

~~~powershell
$javaPid = 12345 # Dùng PID của tiến trình đang chạy lượt benchmark.
jcmd $javaPid VM.version
jcmd $javaPid VM.flags
jcmd $javaPid GC.heap_info
jcmd $javaPid JFR.check
~~~

**GC.heap_info** có impact mức Medium theo tài liệu JDK 27; chỉ lấy snapshot ở các mốc cần thiết, không gọi liên tục trong vòng đo. Không dùng heap dump hoặc class histogram trong benchmark latency chính nếu chưa đánh giá tác động.

## 11. Đo latency, throughput và tài nguyên

Ghi kết quả theo cùng cửa sổ thời gian và cùng tải. Không chỉ ghi giá trị trung bình:

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Latency | p50, p95, p99, maximum | Nhìn tail latency và outlier |
| Throughput | Request/second, message/second hoặc transaction/second | Đo lượng công việc hoàn tất |
| Correctness | Error rate, timeout, retry, dữ liệu sai | Bảo đảm tốc độ không đổi bằng cách bỏ lỗi |
| CPU | JVM CPU, host/container CPU, throttling | Đánh giá chi phí concurrent GC và headroom CPU |
| Heap | Used, committed, live set ước lượng, Xmx | Đánh giá heap headroom |
| Allocation | MB/s, burst, object allocation hot spots | Đánh giá tốc độ cấp phát so với khả năng reclaim |
| GC | Pause distribution, cycle frequency, allocation stall | Hiểu hoạt động collector |
| Process memory | RSS, native memory, container memory | Tránh OOM dù heap chưa chạm Xmx |

### Bảng so sánh

| Chỉ số | A — Baseline | B — JDK 27 + G1 | C — JDK 27 + ZGC | SLO/Ngưỡng |
| --- | --- | --- | --- | --- |
| Throughput | Ghi số đo | Ghi số đo | Ghi số đo | Đạt tải yêu cầu |
| Latency p95 | Ghi số đo | Ghi số đo | Ghi số đo | Theo SLO |
| Latency p99 | Ghi số đo | Ghi số đo | Ghi số đo | Theo SLO |
| Error/timeout | Ghi số đo | Ghi số đo | Ghi số đo | Trong error budget |
| GC pause p99/max | Ghi số đo | Ghi số đo | Ghi số đo | Ngân sách pause nội bộ |
| CPU p95/peak | Ghi số đo | Ghi số đo | Ghi số đo | Còn headroom |
| Allocation rate | Ghi số đo | Ghi số đo | Ghi số đo | Không vượt khả năng reclaim |
| Heap headroom | Ghi số đo | Ghi số đo | Ghi số đo | Đủ ở peak/spike |
| RSS/container memory | Ghi số đo | Ghi số đo | Ghi số đo | Dưới giới hạn an toàn |

Có thể tính thay đổi tương đối:

~~~text
latency_delta_percent = (candidate - baseline) / baseline * 100
throughput_delta_percent = (candidate - baseline) / baseline * 100
~~~

Với latency, số âm thường là cải thiện; với throughput, số dương thường là cải thiện. Luôn đọc cùng error rate và CPU: throughput tăng nhưng lỗi tăng cũng không phải cải thiện hợp lệ.

ZGC có thể giảm pause nhưng tiêu thụ thêm CPU và đánh đổi một phần throughput. Nếu CPU bị throttling, GC có thể không có đủ thời gian CPU để thu gom kịp allocation. Nếu heap gần Xmx, pause thấp vẫn không đủ để kết luận cấu hình an toàn. Đánh giá toàn bộ metric trong peak, spike, soak và recovery.

## 12. Chạy regression suite sau build

Chạy đầy đủ các test của dự án trên JDK 27:

- Unit test cho domain logic và edge cases.
- Integration test cho database, broker, HTTP client và file system.
- Contract test cho API, serialization và persisted data.
- Reflection/DI/ORM/proxy test nếu framework truy cập member hoặc constructor bằng reflection.
- ServiceLoader/plugin test trên classpath và module path theo deployment thật.
- Test locale, timezone, charset và định dạng dữ liệu nếu ứng dụng phụ thuộc môi trường.
- End-to-end test cho luồng nghiệp vụ quan trọng.

Với Maven, **clean verify** phải chạy test lifecycle đã cấu hình. Với Gradle, **clean check** phải bao gồm unit test, integration test và các verification task của dự án. Kiểm tra test report, không chỉ exit code của build.

Kết quả mong đợi:

- Tất cả test bắt buộc pass trên JDK 27.
- Không có **UnsupportedClassVersionError**, **NoSuchMethodError**, **NoSuchFieldError**, **IllegalAccessError**, **IncompatibleClassChangeError** hoặc **ServiceConfigurationError**.
- Dữ liệu lịch sử được đọc đúng; nếu có migration thì kết quả sau migration khớp expected business state.
- Không có lỗi nghiệp vụ mới, mất message, xử lý trùng hoặc thay đổi transaction boundary ngoài chủ đích.
- Test chạy trong đúng module path/classpath và container config như deployment.

Không bỏ qua test thất bại chỉ vì ứng dụng vẫn khởi động. Nhiều lỗi linkage, reflection, service loading và serialization chỉ xuất hiện khi một nhánh code cụ thể được gọi.

## 13. Kiểm tra artifact và runtime provenance sau test

Sau khi build và regression pass, tạo evidence package gồm:

1. Git commit và trạng thái working tree.
2. Output version của java, javac và Maven/Gradle Wrapper.
3. Release target và compiler arguments thực tế.
4. Kết quả preview/incubator scan, class-file version và jdeps.
5. Dependency tree/lockfile và phiên bản plugin/agent.
6. SHA-256 của artifact đã kiểm thử.
7. Runtime **VM.version**, **VM.flags**, heap info và full JVM launch configuration.
8. GC log, JFR recording, test reports và benchmark results.
9. Container image digest, OS/CPU, memory/CPU quota và workload dataset version.

Trước canary, tính lại SHA-256 của artifact được triển khai và so sánh với hash trong evidence package. Nếu hash khác, artifact chưa được nghiệm thu và phải chạy lại kiểm tra trên đúng file được deploy.

## 14. Go/no-go và rollback

Ngưỡng cụ thể phải lấy từ SLO và error budget của dịch vụ. Bảng dưới đây là khung nghiệm thu; thay cột ngưỡng bằng số đã được đội vận hành phê duyệt trước khi test.

| Gate | GO khi | NO-GO khi |
| --- | --- | --- |
| Clean build | Build sạch trên JDK 27 hoàn tất | Build chỉ pass nhờ output cũ hoặc toolchain sai |
| Release/API | Release target đúng chính sách; API compile phù hợp | Gọi API mới hơn runtime tối thiểu hoặc dependency không hỗ trợ |
| Preview/incubator | Không có, hoặc có exception được phê duyệt và test đúng JDK | Preview/incubator xuất hiện ngoài chủ đích hoặc không có deployment plan |
| Class file | Major/minor phù hợp runtime; không có preview marker ngoài chủ đích | Class version vượt runtime hoặc preview minor không được hỗ trợ |
| Regression | Toàn bộ test bắt buộc pass | Có lỗi nghiệp vụ, linkage, serialization hoặc service loading |
| Latency | p95/p99 đạt SLO ở peak và sau spike | Vượt SLO theo cửa sổ dừng đã định |
| Throughput | Đạt tải mục tiêu và mức giảm/tăng nằm trong ngưỡng cho phép | Không đạt peak hoặc suy giảm vượt ngân sách |
| CPU | Còn headroom, không throttling kéo dài | CPU/throttling làm mất khả năng phục vụ |
| Heap | Live set và allocation burst còn headroom dưới Xmx | Heap sát Xmx, allocation stall hoặc GC không theo kịp |
| Memory | RSS/container còn trong memory budget | OOM kill hoặc memory pressure vượt ngưỡng |
| Provenance | Artifact/hash/runtime/flags truy vết được | Không xác định được file hoặc JDK thực sự đã test/deploy |

### Ví dụ ngưỡng vận hành

Nếu chưa có policy cụ thể, nhóm có thể đề xuất ngưỡng ban đầu để SRE/product phê duyệt, ví dụ:

- p99 không vượt SLO đã công bố và không tăng quá 10% so với baseline ở cùng tải.
- Throughput không giảm quá 5% so với baseline khi tải và tài nguyên giữ nguyên.
- Error rate không vượt error budget.
- CPU không bị throttling kéo dài; còn headroom cho traffic burst.
- Heap không tiến sát Xmx kéo dài; không xuất hiện allocation stall hoặc OOM.
- Không có regression test thất bại hoặc lỗi correctness.

Đây là ví dụ để tạo policy, không phải tiêu chuẩn bắt buộc của JDK hoặc ZGC. Một hệ thống latency-sensitive có thể đặt ngưỡng chặt hơn; batch service có thể ưu tiên throughput.

### Kế hoạch rollback

1. Triển khai candidate theo canary hoặc nhóm instance nhỏ.
2. Giữ sẵn artifact, JDK image và JVM flags của phiên bản đang chạy ổn định.
3. Nếu chỉ ZGC không đạt, chuyển instance về G1 trên cùng JDK 27 bằng **-XX:+UseG1GC** hoặc bỏ **-XX:+UseZGC**, sau đó restart JVM.
4. Nếu JDK 27 hoặc artifact mới không đạt, quay lại artifact và JDK image đã nghiệm thu trước đó.
5. Kiểm tra lại health check, error rate, queue backlog, retry và dữ liệu sau rollback.
6. Giữ log/JFR/metrics của candidate để điều tra trước lần thử tiếp theo.

Không thể đổi collector đang chạy bằng cách sửa command line sau khi JVM đã khởi động; cần restart process hoặc thay instance. Nếu rollback về JDK cũ hơn, artifact phải được build với **--release** phù hợp và toàn bộ dependency cũng phải chạy được trên runtime đó. Class file major 71 hoặc API chỉ có trong JDK 27 sẽ không chạy trên JDK cũ hơn chỉ nhờ đổi image.

## 15. Runbook capstone và kết quả mong đợi

Thực hiện theo thứ tự sau và lưu bằng chứng sau mỗi bước:

| Bước | Hành động | Bằng chứng | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | Xác nhận JDK/build tool | Version output | Compiler và build JVM là JDK 27 |
| 2 | Clean build | Maven/Gradle log, test report | Build sạch pass |
| 3 | Kiểm tra release/API | Build config, javap | API và bytecode khớp target |
| 4 | Kiểm tra preview/incubator | rg, javap, jdeps | Không có dependency ngoài policy |
| 5 | Kiểm tra artifact | jar listing, SHA-256 | Artifact được định danh duy nhất |
| 6 | Chạy G1 baseline | GC log, JFR, metrics | Có số liệu B |
| 7 | Chạy ZGC candidate | GC log, JFR, metrics | Có số liệu C |
| 8 | Regression test | Test reports | Tất cả test bắt buộc pass |
| 9 | Runtime provenance | jcmd VM.version/VM.flags | Runtime đúng JDK và collector |
| 10 | Go/no-go | Ma trận nghiệm thu | Có quyết định và người phê duyệt |
| 11 | Canary/rollback rehearsal | Deployment log | Có thể quay lại bản ổn định |

### Mẫu biên bản nghiệm thu

~~~text
SERVICE:
SOURCE_COMMIT:
BUILD_TOOL_VERSION:
JDK_VENDOR:
JDK_FULL_VERSION:
COMPILER_RELEASE_TARGET:
PREVIEW_FEATURES:
INCUBATOR_MODULES:
ARTIFACT_PATH:
ARTIFACT_SHA256:
RUNTIME_IMAGE_DIGEST:
RUNTIME_COLLECTOR:
JVM_FLAGS:
REGRESSION_RESULT:
BASELINE_P99:
TARGET_P99:
BASELINE_THROUGHPUT:
TARGET_THROUGHPUT:
CPU_PEAK:
HEAP_HEADROOM_AT_PEAK:
ERROR_RATE:
GC_LOG_PATH:
JFR_PATH:
GO_NO_GO:
ROLLBACK_ARTIFACT:
ROLLBACK_JDK_IMAGE:
APPROVER:
~~~

**GO** chỉ khi mọi gate bắt buộc đều đạt, artifact và runtime provenance khớp, SLO được duy trì ở tải đại diện và rollback đã sẵn sàng. Nếu một gate quan trọng chưa có bằng chứng, kết quả là **NO-GO/PENDING**, không tự suy ra pass từ các gate khác.

## 16. Giới hạn khi diễn giải kết quả

- JDK 27 là JDK đích trong bài tập; patch update và vendor phải được ghi lại vì các build có thể khác nhau.
- G1 là collector mặc định của HotSpot JDK 27. Kết quả so sánh phải xác nhận collector thực tế bằng log/flags.
- Generational ZGC từ JDK 24 không cần **ZGenerational**; flag này đã bị loại bỏ.
- Pause GC không đồng nghĩa với request latency. Lock, scheduling, I/O và dependency có thể chi phối p99.
- JFR profile có overhead cao hơn default; giữ instrumentation nhất quán hoặc tách profiling khỏi benchmark chính.
- **--release** giới hạn compile của source hiện tại, không hạ bytecode/API của dependency JAR.
- **jdeps** không phát hiện mọi dynamic loading hoặc reflection path.
- Một lượt benchmark không đại diện mọi production traffic; cần lặp lại và canary.
- **Xmx - live set** chỉ là ước lượng headroom ban đầu; allocation rate, thời gian reclaim và burst quyết định nhu cầu thực tế.

## 17. Tiêu chí hoàn thành

| Tiêu chí | Bằng chứng |
| --- | --- |
| Build sạch trên JDK 27 | Wrapper version và clean build log |
| Release/API đúng | Compiler release config và javap output |
| Preview/incubator được kiểm soát | Không có flag ngoài chủ đích; module dependency đã được phê duyệt |
| Artifact có provenance | Commit, dependency lock/tree, SHA-256 |
| Runtime đúng | jcmd VM.version và VM.flags |
| GC được xác nhận | GC log cho G1 và ZGC |
| Diagnostics đầy đủ | JFR summary/print và heap snapshot |
| Regression pass | Test report và integration evidence |
| Performance pass | Bảng p95/p99, throughput, CPU, allocation và heap headroom |
| Go/no-go có căn cứ | Ma trận gate, người phê duyệt và rollback plan |

## Tài liệu tham khảo

- [Oracle JDK 27 — Available Garbage Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html)
- [Oracle JDK 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html)
- [Oracle JDK 27 — The G1 Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html)
- [Oracle JDK 27 — The java Command and GC Options](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Oracle JDK 27 — The javac Command and --release](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Oracle JDK 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html)
- [Oracle JDK 27 — The jfr Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html)
- [Oracle JDK 27 — Diagnostic Tools and Flight Recorder](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html)
- [Oracle Java SE 27 — jdk.incubator.vector Module Summary](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html)
- [Oracle JDK 27 — Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html)
- [JEP 474 — ZGC: Generational Mode (JDK 23)](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode (JDK 24)](https://openjdk.org/jeps/490)
- [Java Virtual Machine Specification, Java SE 27 — Class File Format](https://docs.oracle.com/javase/specs/jvms/se27/html/jvms-4.html)
