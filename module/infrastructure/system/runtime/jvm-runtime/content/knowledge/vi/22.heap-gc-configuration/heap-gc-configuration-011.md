# Tránh áp dụng máy móc bộ cờ GC của JDK hoặc loại tải khác

## Mục tiêu bài học

Các bộ cờ garbage collector (GC) thường xuất hiện trong bài viết tuning, Docker image, script khởi động hoặc cấu hình của một dịch vụ khác. Sao chép nguyên bộ cờ đó sang ứng dụng của mình có thể làm JVM khởi động thất bại, vô tình đổi collector, tăng mức dùng CPU/bộ nhớ hoặc khiến latency xấu hơn. Một cấu hình từng hiệu quả trên JDK 8 có thể không còn hợp lệ trên JDK 17 hoặc 25; một cấu hình tối ưu cho batch throughput có thể gây hại cho API cần p99 latency thấp.

Cờ GC chỉ có ý nghĩa trong bối cảnh cụ thể: JDK vendor và phiên bản, collector đang chạy, kiến trúc CPU, giới hạn container, heap size, allocation rate, live set, object lifetime và mục tiêu vận hành. JVM cũng có cơ chế ergonomics tự chọn nhiều giá trị theo môi trường. Thay đổi một flag có thể vô hiệu hóa hoặc làm thay đổi quyết định tự động của JVM.

Bài học này giúp bạn đọc và đánh giá bộ cờ GC có hệ thống. Bạn sẽ xác minh runtime thực tế, phân biệt flag theo phạm vi và trạng thái hỗ trợ, liên hệ cờ với loại tải, thiết kế phép thử có thể lặp lại và biết khi nào nên giữ mặc định.

Sau bài học, bạn có thể:

- Giải thích vì sao bộ cờ GC không thể được sao chép máy móc giữa các JDK hoặc workload.
- Phân biệt flag chọn collector, flag sizing, flag heuristic, flag diagnostic và flag experimental.
- Xác minh JDK vendor/version, collector, JVM arguments và giá trị flag đang có hiệu lực.
- Nhận diện flag đã deprecated, removed, ignored, experimental hoặc chỉ có trong một số build.
- Đánh giá tác động của heap size, CPU quota, container memory và số GC worker.
- Chọn metric phù hợp với mục tiêu latency, throughput và footprint.
- Thiết kế benchmark thay đổi từng yếu tố, có baseline, warm-up, soak và rollback.
- Giải thích các rủi ro của cấu hình cũ, tuning quá mức và flag không còn tác dụng.
- Viết cấu hình GC tối thiểu, có thể kiểm chứng và phù hợp với workload thực tế.

## 1. Vì sao không nên sao chép nguyên bộ cờ GC?

Một bộ cờ GC là kết quả của những giả định về môi trường và mục tiêu. Nếu các giả định đó không giống ứng dụng hiện tại, cùng một cấu hình có thể tạo ra kết quả khác.

Ví dụ, một cấu hình có thể được tạo cho:

- JDK 8 chạy trên máy 32 core với heap 32 GiB.
- Batch job chạy vài giờ, ưu tiên throughput.
- Một dịch vụ web có heap 2 GiB và giới hạn CPU 2 core.
- Một ứng dụng có live set nhỏ nhưng allocation rate rất cao.
- Một hệ thống có live set lớn, cần giữ latency ổn định.
- Một container chạy trên node có nhiều workload cạnh tranh CPU.

Không thể giả định các môi trường này cần cùng collector, cùng heap sizing hoặc cùng số GC worker.

### 1.1. Bốn câu hỏi trước khi dùng một flag

Trước khi thêm bất kỳ flag nào, trả lời:

1. **Flag giải quyết vấn đề nào?** Pause dài, allocation pressure, heap không đủ, CPU contention, startup chậm hay footprint cao?
2. **Flag có được runtime hiện tại hỗ trợ không?** Có trong đúng JDK vendor/build và đúng platform không?
3. **Flag tác động tới phần nào?** Collector selection, heap sizing, worker count, heuristic, logging hay diagnostic?
4. **Có số liệu chứng minh cần thay đổi không?** Baseline có cho thấy vấn đề tương ứng không?

Nếu không trả lời được các câu hỏi này, chưa có cơ sở để thêm flag.

### 1.2. Flag không phải công thức tối ưu

Tên flag có thể nghe như một mục tiêu trực tiếp, nhưng semantics thường phức tạp hơn:

- Một số flag đặt giới hạn hoặc mục tiêu mềm, không phải bảo đảm.
- Một số flag chỉ có tác dụng với một collector.
- Một số flag là giá trị khởi đầu cho heuristic thích nghi.
- Một số flag có thể bị JVM bỏ qua hoặc không còn tồn tại.
- Một số flag chỉ dành cho chẩn đoán hoặc thử nghiệm.
- Một số giá trị được JVM tự tính; đặt cứng có thể làm mất lợi ích của ergonomics.

Ví dụ, `-XX:MaxGCPauseMillis` trong G1 là mục tiêu pause mềm để heuristic cân bằng công việc. Nó không bảo đảm mọi pause đều ngắn hơn con số đã đặt.

## 2. Những yếu tố quyết định GC configuration

### 2.1. JDK vendor và version

Cùng một số phiên bản Java feature release nhưng vendor build có thể khác nhau về:

- Collector được compile vào binary.
- Flag được bật, tắt hoặc đánh dấu experimental.
- Backport của tính năng và bug fix.
- Giá trị mặc định và ergonomics.
- Hỗ trợ OS/CPU architecture.
- Chính sách native access, container detection và runtime packaging.

Cần ghi full version string, vendor và VM name. Chỉ ghi “Java 17” hoặc “Java 21” là chưa đủ để tái hiện cấu hình.

### 2.2. Collector đang chạy

G1, Parallel GC, Serial GC, ZGC và Shenandoah có kiến trúc, mục tiêu và tập flag riêng. Một flag có thể:

- Chỉ có ý nghĩa với một collector.
- Được chấp nhận nhưng không ảnh hưởng collector hiện tại.
- Không tồn tại trong build.
- Được thay thế bởi cơ chế mới ở JDK khác.

Không nên lấy nhóm flag của G1 rồi áp dụng cho ZGC hoặc Shenandoah. Trước tiên xác nhận collector thực sự đang chạy.

### 2.3. Workload và object lifetime

Các đặc tính quan trọng:

- **Allocation rate:** tốc độ tạo object, thường đo bằng bytes/second.
- **Live set:** lượng object còn reachable sau khi GC ổn định.
- **Object lifetime:** object sống rất ngắn, trung bình hay dài.
- **Promotion rate:** lượng object được giữ lại qua các generation/region.
- **Humongous/large object allocation:** object lớn có thể tạo áp lực đặc thù với G1.
- **Reference mutation:** tốc độ thay đổi object graph.
- **Concurrency:** số request/task đồng thời và mức tranh chấp CPU.
- **Burstiness:** allocation đến đều hay thành các đợt đột biến.

Hai ứng dụng có cùng Xmx nhưng allocation rate và live set khác nhau có thể cần chiến lược GC khác nhau.

### 2.4. Mục tiêu vận hành

| Mục tiêu | Điều cần tối ưu | Chi phí có thể chấp nhận |
|---|---|---|
| Throughput | Công việc hữu ích mỗi giây | Pause dài hơn nếu không ảnh hưởng SLA |
| Tail latency | p95/p99/p999 ổn định | CPU và memory overhead cao hơn |
| Footprint | RSS/committed memory thấp | Throughput hoặc pause có thể giảm |
| Startup | Thời gian khởi động | Runtime optimization ít hơn lúc đầu |
| Predictability | Biến động thấp, hành vi ổn định | Có thể dùng thêm headroom |
| Batch completion | Tổng thời gian hoàn thành | Pause không quan trọng nếu không có SLA tương tác |

Không tối ưu một metric đơn lẻ nếu nó làm mục tiêu quan trọng hơn xấu đi.

## 3. JVM ergonomics và các giá trị mặc định

HotSpot có cơ chế ergonomics để chọn collector, heap size, số worker và một số tham số theo môi trường. Các quyết định này có thể phụ thuộc vào:

- CPU mà JVM nhận diện được.
- Memory khả dụng hoặc container limit.
- Kích thước heap.
- Loại VM và platform.
- Collector được chọn.
- JDK version và vendor build.

Mặc định không có nghĩa là hoàn hảo cho mọi workload. Tuy nhiên, nó là baseline hợp lý để đo trước khi can thiệp.

### 3.1. Đừng giả định default giống nhau giữa JDK

Ví dụ về thay đổi lịch sử:

- G1 trở thành collector mặc định cho nhiều cấu hình server-class HotSpot từ JDK 9; JDK 8 thường có lựa chọn mặc định khác tùy ergonomics.
- Unified logging được giới thiệu trong JDK 9; cú pháp `-Xlog` không dùng được nguyên dạng trên JDK 8.
- CMS bị deprecated từ JDK 9 và bị loại khỏi JDK 14. Cấu hình cũ chứa `-XX:+UseConcMarkSweepGC` không thể được mang nguyên sang JDK 14+.
- ZGC và Shenandoah được tích hợp, chuyển trạng thái hỗ trợ và bổ sung mode qua nhiều JDK release; availability còn tùy build.
- Flag experimental có thể trở thành product flag, thay đổi mặc định hoặc bị loại bỏ.

Các mốc này cho thấy cần đọc tài liệu đúng phiên bản. Không dùng bài blog viết cho JDK 8 làm căn cứ cho JDK hiện tại.

### 3.2. Container awareness

Trong container, JVM cần xác định CPU và memory mà process thực sự được phép dùng. Hỗ trợ container và cách đọc cgroup thay đổi theo JDK, vendor, OS và cgroup version.

Kiểm tra JVM nhìn thấy bao nhiêu processor và memory. Nếu JVM nhận diện host capacity thay vì quota của container, số GC worker hoặc heap ergonomics có thể không phù hợp. Flag như `-XX:ActiveProcessorCount` có thể điều chỉnh số processor mà JVM dùng trong một số quyết định, nhưng chỉ nên đặt khi có bằng chứng detection không đúng hoặc cần giới hạn có chủ đích.

Không đặt `-Xmx` bằng toàn bộ container memory. Process còn cần Metaspace, Code Cache, thread stacks, direct buffers, JNI/native libraries và headroom cho OS accounting.

### 3.3. Heap sizing không phải GC tuning toàn diện

- `-Xms` xác định mức heap ban đầu/tối thiểu theo JVM.
- `-Xmx` đặt giới hạn heap tối đa.
- `-XX:MaxRAMPercentage` và các percentage flags tham gia vào ergonomics khi không có giới hạn heap tường minh khác chi phối.
- `-XX:InitialRAMPercentage` ảnh hưởng mức heap khởi đầu theo cách JVM hỗ trợ.

Đặt Xms bằng Xmx có thể giảm biến động resize trong một số hệ thống, nhưng làm JVM commit heap sớm hơn và tăng memory footprint ban đầu. Đây không phải quy tắc bắt buộc cho mọi container.

## 4. Phân loại GC flags trước khi thay đổi

### 4.1. Collector selection flags

Các ví dụ thường gặp trên HotSpot:

| Flag | Ý nghĩa |
|---|---|
| `-XX:+UseSerialGC` | Chọn Serial GC nếu build hỗ trợ |
| `-XX:+UseParallelGC` | Chọn Parallel GC |
| `-XX:+UseG1GC` | Chọn G1 |
| `-XX:+UseZGC` | Chọn ZGC nếu build/version hỗ trợ |
| `-XX:+UseShenandoahGC` | Chọn Shenandoah nếu build/version hỗ trợ |

Không bật nhiều collector selection flags cùng lúc rồi giả định JVM sẽ kết hợp chúng. JVM có quy tắc lựa chọn và có thể báo xung đột hoặc từ chối tùy tổ hợp/version.

### 4.2. Heap sizing flags

Ví dụ:

- `-Xms`, `-Xmx`.
- `-XX:MaxRAMPercentage`.
- `-XX:InitialRAMPercentage`.
- `-XX:MinRAMPercentage`.
- `-XX:MaxMetaspaceSize`.

Các flag này tác động đến memory budget. Giới hạn Metaspace quá thấp có thể gây class metadata pressure; tăng Xmx quá cao có thể khiến container OOM do native memory không còn headroom.

### 4.3. Heuristic và collector-specific flags

Ví dụ có thể gặp:

- G1: `-XX:MaxGCPauseMillis`, `-XX:G1ReservePercent`, `-XX:InitiatingHeapOccupancyPercent`, `-XX:G1HeapRegionSize`.
- Parallel GC: `-XX:ParallelGCThreads` và các flag liên quan adaptive sizing.
- ZGC: các flag liên quan heap headroom, concurrency và uncommit, tùy JDK.
- Shenandoah: `-XX:ShenandoahGCMode`, `-XX:ShenandoahGCHeuristics` và các flag worker/pacing tùy build.

Tên flag không đảm bảo flag đó có mặt trong mọi JDK. Luôn kiểm tra bằng chính binary đang chạy.

### 4.4. Diagnostic và experimental flags

Một số flag cần mở quyền riêng:

- `-XX:+UnlockDiagnosticVMOptions` cho một số diagnostic flags.
- `-XX:+UnlockExperimentalVMOptions` cho một số experimental flags.

Không thêm các unlock flag như một dòng mặc định trong mọi cấu hình. Việc một flag yêu cầu unlock cho biết cần xem xét mức ổn định, support và mục đích sử dụng của nó.

### 4.5. Logging và diagnostic flags

Logging flags giúp quan sát, không trực tiếp tối ưu collector. Ví dụ:

- JDK 9+: `-Xlog:gc*`.
- JDK 8: `-XX:+PrintGCDetails` và `-Xloggc:<file>` theo cú pháp legacy.
- `-XX:+PrintFlagsFinal` để xem giá trị flag.
- `-XX:+PrintCommandLineFlags` để xem các flag JVM tự chọn/hiển thị trong startup output.

Đừng để logging quá chi tiết chạy mãi trên production nếu overhead, disk I/O hoặc retention chưa được tính đến. Có thể bật profile có thời hạn hoặc dùng JFR.

## 5. Xác minh JDK và flags thực tế

### 5.1. Ghi lại runtime identity

~~~bash
java -version
java -XshowSettings:properties -version
~~~

Ghi lại:

- Vendor và full version string.
- VM name/version.
- OS name/version.
- OS architecture.
- Java home và runtime image.
- Các thông tin container mà runtime expose.

Nếu ứng dụng chạy bằng container image hoặc custom runtime, kiểm tra đúng executable mà process sử dụng. `java` trong terminal có thể khác `java` trong service.

### 5.2. Xem command line và flags

~~~bash
java -XX:+PrintCommandLineFlags -version
java -XX:+PrintFlagsFinal -version
~~~

`PrintFlagsFinal` cho biết nhiều giá trị cuối cùng của VM flags, bao gồm giá trị ergonomic hoặc giá trị bị ghi đè. Output có thể ghi loại flag và ký hiệu trạng thái; hãy đọc đúng format của JDK đó.

Với process đang chạy:

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
jcmd <pid> VM.info
~~~

Lệnh cụ thể có thể khác theo phiên bản và quyền attach. Chạy `jcmd <pid> help` để xem command được hỗ trợ.

### 5.3. Tìm flag cụ thể

Trên Linux/macOS:

~~~bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseG1GC|UseZGC|UseShenandoahGC|MaxGCPauseMillis|MaxHeapSize'
~~~

Trên PowerShell:

~~~powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseG1GC|UseZGC|UseShenandoahGC|MaxGCPauseMillis|MaxHeapSize'
~~~

Đây là cách tìm nhanh. Để xác minh chính xác, kiểm tra toàn bộ output và chú ý tên, kiểu, giá trị, trạng thái và nguồn giá trị.

### 5.4. Kiểm tra flag có thực sự tác dụng

Một flag được parser chấp nhận không chứng minh nó có ảnh hưởng tới collector hiện tại. Sau khi khởi động:

1. Xem command line thực tế.
2. Xem final flag values.
3. Xác nhận collector qua GC log hoặc MXBean.
4. Xem log ergonomic decisions.
5. Đo metric mà flag được kỳ vọng thay đổi.

Nếu flag không xuất hiện, bị ignored hoặc không được dùng bởi collector hiện tại, không đưa nó vào cấu hình chỉ vì JVM không báo lỗi.

## 6. Phân biệt flag theo phiên bản và mức hỗ trợ

### 6.1. Product, diagnostic và experimental

Các flag có thể thuộc những nhóm hỗ trợ khác nhau. Product flag thường là giao diện cấu hình được công bố cho runtime; diagnostic flag phục vụ điều tra; experimental flag có thể thay đổi hoặc biến mất giữa release.

Phân loại cụ thể được thể hiện trong output flags và tài liệu của JDK. Không suy ra mức hỗ trợ chỉ từ việc flag có tiền tố `-XX`.

### 6.2. Deprecated và removed

Flag deprecated có thể vẫn hoạt động nhưng đã có cảnh báo hoặc được thay thế. Flag removed có thể khiến JVM từ chối startup.

Ví dụ lịch sử quan trọng là CMS: flag chọn CMS đã bị loại khỏi JDK 14. Nếu một startup script vẫn chứa cờ CMS, việc nâng JDK có thể làm ứng dụng không khởi động.

Khi nâng JDK, rà soát:

- Flag có còn tồn tại không?
- Flag có thay đổi default không?
- Flag có đổi semantics không?
- Collector còn được hỗ trợ không?
- Unlock flag còn cần thiết không?
- Logging syntax có thay đổi không?
- Vendor build có backport hoặc patch riêng không?

### 6.3. Không dựa vào một trang tuning cũ

Tài liệu tuning của JDK có thể thay đổi giữa release. Blog hoặc benchmark thường không ghi đủ vendor, patch level, CPU quota, heap, workload và flags khác.

Khi có xung đột, ưu tiên tài liệu chính thức của đúng JDK vendor/version và xác minh bằng runtime binary. Ghi nguồn và thời điểm khi lưu một cấu hình vào repository.

## 7. Không trộn flag của các collector

### 7.1. G1

G1 chia heap thành region và cân bằng pause target với công việc cần thu gom. Các flag như `MaxGCPauseMillis` là mục tiêu cho heuristic, không phải hard real-time guarantee.

Một số flag G1 chỉ nên điều chỉnh khi log cho thấy vấn đề tương ứng. Ví dụ, reserve và marking threshold liên quan đến khả năng có đủ vùng trống và thời điểm bắt đầu concurrent marking. Đặt quá thấp hoặc quá cao có thể tạo trade-off khác nhau.

Không copy cùng một nhóm G1 flags sang ZGC hoặc Shenandoah vì các collector có cơ chế khác.

### 7.2. Parallel GC

Parallel GC thường hướng đến throughput bằng cách dùng nhiều worker trong các pha GC. Tăng số worker có thể rút ngắn GC work khi CPU còn headroom, nhưng có thể tranh CPU với application threads trong container nhỏ.

Nếu CPU quota chỉ có vài core, đặt số GC worker theo số core của host có thể gây oversubscription. Hãy xác minh số CPU JVM nhận diện và đo application CPU throttling.

### 7.3. ZGC

ZGC hướng đến pause ngắn với phần lớn công việc GC chạy concurrent. Chi phí concurrent work và memory headroom vẫn quan trọng. Flag và mode thay đổi qua các JDK release.

Không áp dụng G1-specific flags cho ZGC. Bắt đầu từ cấu hình tối thiểu được tài liệu JDK hiện tại khuyến nghị, xác minh ZGC thực sự hoạt động rồi mới thử các tuning options có bằng chứng.

### 7.4. Shenandoah

Shenandoah cũng thực hiện marking và relocation concurrent để giảm pause. Availability và mode phụ thuộc JDK vendor/build. Một số flag có thể chỉ tồn tại trong các phiên bản nhất định.

Không giả định mọi OpenJDK binary đều chứa Shenandoah. Xác minh flag và collector trong đúng runtime, sau đó đo concurrent CPU, pacing, evacuation reserve và recovery behavior.

### 7.5. Serial GC

Serial GC có thể phù hợp với ứng dụng nhỏ, ít thread hoặc môi trường rất hạn chế. Không chọn collector chỉ theo tên “nhẹ” hoặc “đơn giản”; đo startup, throughput, pause và footprint của ứng dụng thực tế.

## 8. Cùng một collector nhưng workload khác vẫn cần cấu hình khác

| Workload | Đặc điểm | Câu hỏi tuning |
|---|---|---|
| API latency-sensitive | p99 quan trọng, request burst | Pause nào ảnh hưởng request? Concurrent GC có đủ CPU không? |
| Batch throughput | Công việc kéo dài, ít tương tác | Tổng throughput và thời gian hoàn thành thay đổi ra sao? |
| Allocation-heavy | Tạo nhiều object ngắn hạn | Allocation rate, young collection và CPU GC là bao nhiêu? |
| Large live set | Nhiều object sống lâu | Heap headroom và marking/compaction có đủ không? |
| Container nhỏ | CPU/memory quota thấp | JVM có nhận diện đúng quota? Native headroom còn bao nhiêu? |
| Mixed workload | Nhiều loại task, burst không đều | Một profile duy nhất có đáp ứng cả giờ cao điểm và thấp điểm? |
| Startup-sensitive | Scale-out thường xuyên | Heap pre-touch, initial heap và warm-up ảnh hưởng startup thế nào? |

### 8.1. Ví dụ: batch và API

Một batch job có thể chấp nhận một pause vài trăm mili giây nếu tổng thời gian xử lý giảm. Một API có SLA p99 100 ms có thể không chấp nhận cùng pause đó.

Nếu copy cấu hình batch sang API, throughput có thể vẫn tốt nhưng tail latency vi phạm SLA. Ngược lại, collector và tuning ưu tiên pause thấp có thể dùng thêm CPU và giảm throughput của batch.

### 8.2. Ví dụ: heap cùng kích thước nhưng live set khác

Hai ứng dụng đều có Xmx 8 GiB:

- Ứng dụng A có live set 1 GiB, allocation rate cao và object sống ngắn.
- Ứng dụng B có live set 7 GiB, object sống lâu và ít free headroom.

Cùng Xmx không đồng nghĩa cùng GC behavior. Ứng dụng B có ít khoảng trống hơn để thu gom/relocate, trong khi ứng dụng A có thể cần xử lý allocation churn.

### 8.3. Ví dụ: cùng ứng dụng, container khác

Chạy trên host 32 core nhưng container bị giới hạn 2 CPU. Nếu JVM hoặc GC worker sizing dựa vào 32 core, concurrent work có thể tranh CPU nghiêm trọng. Cần kiểm tra container detection và actual quota trước khi thay đổi worker flags.

## 9. Những lỗi thường gặp khi tuning máy móc

### 9.1. Copy tất cả flag từ một benchmark

Một benchmark thường chỉ phản ánh một workload và một môi trường. Nếu không có raw data, JDK version, CPU/memory limits và command line đầy đủ, không thể biết flag nào tạo ra kết quả.

### 9.2. Đặt quá nhiều flag cùng lúc

Nếu thay đổi collector, Xmx, Xms, worker count, pause target và threshold trong một lần, bạn không biết yếu tố nào cải thiện hoặc làm xấu kết quả.

Thay đổi từng giả thuyết riêng, hoặc dùng thiết kế thí nghiệm có ma trận rõ ràng khi cần kiểm tra tương tác.

### 9.3. Tuning theo average thay vì tail latency

Average pause có thể thấp trong khi một vài pause outlier gây p99/p999 request latency. Đo phân phối pause và request latency trên cùng timeline.

### 9.4. Tăng heap để che allocation hoặc retention

Tăng Xmx có thể trì hoãn GC nhưng cũng tăng memory footprint và có thể làm container OOM. Nếu live set tăng do leak, heap lớn hơn chỉ trì hoãn sự cố.

### 9.5. Giảm heap để ép GC thường xuyên

Heap nhỏ hơn có thể làm GC chạy thường xuyên hơn, tăng CPU overhead và giảm throughput. Chỉ làm khi có lý do cụ thể, chẳng hạn giới hạn footprint và kết quả đo cho thấy heap hiện tại vượt budget.

### 9.6. Tăng GC threads theo số core host

Container CPU quota có thể nhỏ hơn số core host. GC workers nhiều quá có thể làm ứng dụng bị throttling. Xem CPU quota, `ActiveProcessorCount`, GC worker count và CPU utilization.

### 9.7. Vô hiệu hóa explicit GC mà không kiểm tra caller

`-XX:+DisableExplicitGC` có thể hữu ích trong một số ứng dụng, nhưng thư viện hoặc framework có thể dựa vào explicit GC trong hành vi đặc thù. Đo và kiểm tra nguồn gọi trước khi bật.

### 9.8. Ép Xms bằng Xmx trong mọi môi trường

Điều này có thể ổn định heap size nhưng tăng mức memory commit sớm. Với nhiều container được scale-out, memory khởi động có thể tăng đáng kể. Đánh giá startup, RSS và node density.

### 9.9. Tin rằng flag được chấp nhận thì đã có tác dụng

Một flag có thể được parser nhận nhưng không ảnh hưởng collector đang chạy hoặc không đổi kết quả vì heuristic khác chi phối. Kiểm tra final values, logs và metrics.

## 10. Quy trình tuning có thể kiểm chứng

### Bước 1: Đóng băng baseline

Ghi lại:

- Full JDK vendor/version và VM version.
- OS, architecture, container runtime và cgroup mode.
- CPU quota/cpuset, memory limit và PID limit.
- Heap Xms/Xmx và tất cả JVM arguments.
- Environment variables có thể thêm JVM options.
- Collector thực tế.
- Phiên bản application, framework và native libraries.
- Workload, concurrency, payload và test duration.

### Bước 2: Thu số liệu trước khi thay đổi

Đo tối thiểu:

- Request p50/p95/p99/p999 hoặc batch completion time.
- Throughput và error rate.
- GC pause count/duration/distribution.
- Concurrent GC duration và CPU cost.
- Allocation rate và live set sau GC.
- Heap used/committed/max.
- RSS, container memory và CPU throttling.
- Full GC, degenerated GC, allocation stall/pacing nếu collector có.
- Thread count và GC worker count.

### Bước 3: Xác định vấn đề cụ thể

Ví dụ:

- p99 tăng cùng GC pause outlier.
- Throughput giảm vì GC CPU cao.
- Container OOM dù heap used chưa chạm Xmx.
- Allocation stall xuất hiện khi burst.
- GC không có đủ headroom cho live set.
- JVM chọn số worker không phù hợp với CPU quota.

Chỉ thay đổi flag có quan hệ nhân quả hợp lý với vấn đề đang quan sát.

### Bước 4: Kiểm tra flag và tài liệu

- Tìm flag trong `PrintFlagsFinal`.
- Xem trạng thái product/diagnostic/experimental.
- Kiểm tra flag có dành cho collector hiện tại không.
- Đọc tài liệu đúng JDK vendor/version.
- Xác minh giá trị hiện tại và nguồn ghi đè.
- Kiểm tra flag không bị deprecated/removed.

### Bước 5: Đưa ra một giả thuyết

Ví dụ: “Trong workload API này, GC worker đang cạnh tranh với application threads trong CPU quota 2 core. Giảm số worker có thể cải thiện request p99 nhưng có thể kéo dài concurrent cycle.”

Giả thuyết phải nêu cả kết quả mong đợi và trade-off cần theo dõi.

### Bước 6: Thay đổi một yếu tố

Thay một flag hoặc một nhóm thay đổi có liên quan trực tiếp. Ghi rõ:

- Giá trị cũ.
- Giá trị mới.
- Lý do.
- JDK/platform áp dụng.
- Metric dự kiến thay đổi.
- Điều kiện rollback.

Không thêm một bộ cờ không rõ nguồn gốc chỉ để “tối ưu tổng thể”.

### Bước 7: Chạy benchmark lặp lại

- Dùng cùng dataset/request mix.
- Warm-up trước khi đo.
- Giữ concurrency và duration ổn định.
- Chạy đủ lâu để quan sát nhiều GC cycles.
- Lặp lại nhiều lượt.
- So sánh median và tail percentiles.
- Theo dõi CPU, RSS và container throttling.

### Bước 8: Kiểm tra peak và failure mode

Ngoài trường hợp trung bình, kiểm tra:

- Allocation burst.
- Live set lớn nhất.
- Traffic spike.
- Native memory tăng.
- Full/degenerated GC.
- OOM và container kill.
- Startup/restart và rolling deployment.

### Bước 9: Chấp nhận hoặc rollback

Chỉ giữ flag nếu cải thiện mục tiêu đã định mà không tạo regression vượt tolerance. Ghi lại evidence và giới hạn áp dụng. Nếu kết quả không rõ hoặc không lặp lại, quay về baseline.

## 11. Logging và quan sát trước khi tuning

### 11.1. JDK 9 trở lên: unified logging

~~~bash
java -Xlog:gc*,gc+ergo=debug:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Dùng `java -Xlog:help` để xem tag, level và output options được runtime hỗ trợ.

Các thông tin cần xem:

- Collector và phase.
- Pause duration.
- Heap occupancy trước/sau collection.
- Concurrent phase duration.
- Ergonomic decisions.
- Humongous allocation hoặc region behavior với G1.
- Pacing/recovery events nếu collector expose.

### 11.2. JDK 8: legacy GC logging

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Cú pháp và option legacy khác với unified logging. Không copy nguyên `-Xlog` của JDK 17 sang JDK 8.

### 11.3. jcmd

~~~bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
jcmd <pid> VM.info
~~~

`jcmd` cần attach permission và tương thích với process. Không attach từ một JDK tool khác phiên bản nếu chưa xác minh support.

### 11.4. GarbageCollectorMXBean

Java API có thể cung cấp tên collector và số lần/thời gian collection:

~~~java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

for (GarbageCollectorMXBean gc :
        ManagementFactory.getGarbageCollectorMXBeans()) {
    System.out.printf(
            "%s count=%d timeMs=%d%n",
            gc.getName(),
            gc.getCollectionCount(),
            gc.getCollectionTime());
}
~~~

Các giá trị count/time là số tích lũy và có thể là -1 nếu không được hỗ trợ. Chúng không thay thế GC logs hoặc JFR khi cần phase-level detail.

### 11.5. JFR

JFR có thể liên kết GC events với allocation, thread scheduling, CPU và application behavior. Dùng recording profile phù hợp, ghi thời gian có kiểm soát và so sánh cùng workload. Event availability thay đổi theo JDK.

## 12. Ví dụ cấu hình tối thiểu theo tình huống

Các ví dụ dưới đây chỉ minh họa cách bắt đầu. Chúng không phải profile tối ưu mặc định cho mọi ứng dụng. Hãy kiểm tra collector và flags trên đúng binary.

### 12.1. Baseline với G1

~~~bash
java -XX:+UseG1GC -Xms1g -Xmx4g -Xlog:gc* -jar app.jar
~~~

Dùng khi G1 có trong build và bạn muốn baseline có heap bounds rõ ràng. Không thêm nhiều G1 tuning flags cho đến khi log cho thấy vấn đề.

### 12.2. G1 với pause target

~~~bash
java -XX:+UseG1GC -XX:MaxGCPauseMillis=200 -Xmx4g -Xlog:gc*,gc+ergo=debug -jar app.jar
~~~

Pause target là mục tiêu heuristic, không phải SLA cứng. Nếu đặt quá thấp, G1 có thể dành nhiều tài nguyên để cố đạt target và làm throughput giảm. Chọn target dựa trên SLA và đo kết quả.

### 12.3. Parallel GC cho throughput

~~~bash
java -XX:+UseParallelGC -Xmx4g -Xlog:gc* -jar batch.jar
~~~

Dùng như một phép thử so sánh cho batch workload. Đo throughput và tổng thời gian hoàn thành cùng pause distribution. Không giả định Parallel GC luôn nhanh hơn G1.

### 12.4. ZGC hoặc Shenandoah

~~~bash
java -XX:+UseZGC -Xmx8g -Xlog:gc* -jar app.jar
~~~

Hoặc trên build có Shenandoah:

~~~bash
java -XX:+UseShenandoahGC -Xmx8g -Xlog:gc* -jar app.jar
~~~

Các collector này cần đúng JDK version, vendor và platform support. Không thêm G1-specific flags vào những cấu hình này. Đo CPU concurrent, heap headroom, allocation pacing và p99.

### 12.5. Container-aware heap sizing

~~~bash
java -XX:MaxRAMPercentage=65 -Xlog:gc* -jar app.jar
~~~

Đây chỉ là ví dụ cách dùng percentage-based sizing khi muốn JVM tính heap theo memory basis mà nó nhận diện. Xác minh cgroup limit thực tế, các native memory consumers và headroom trước khi chọn tỷ lệ. Nếu cấu hình Xmx tường minh, hãy hiểu flag nào đang chi phối.

## 13. Đọc cấu hình khi có nhiều nguồn JVM options

Một service có thể nhận JVM options từ nhiều nơi:

- Command line trong entrypoint.
- Environment variable như `JAVA_TOOL_OPTIONS` hoặc `JDK_JAVA_OPTIONS`.
- Script startup hoặc service manager.
- Container image defaults.
- Buildpack/platform launcher.
- Framework runtime configuration.

Nếu chỉ xem file deployment mà không xem process command line, có thể bỏ sót flag được thêm từ môi trường.

### 13.1. Xác minh command line thực tế

Dùng `jcmd <pid> VM.command_line` và `VM.flags -all` trên process đang chạy. Đối chiếu với environment/configuration của deployment.

### 13.2. Ghi lại provenance

| Thuộc tính | Ví dụ cần ghi |
|---|---|
| Flag | Tên và giá trị |
| Nguồn | Container args, environment, service file |
| JDK | Vendor và full version |
| Collector | Collector thực tế |
| Mục đích | Metric/vấn đề cần thay đổi |
| Evidence | Benchmark, log hoặc incident |
| Owner | Team/component chịu trách nhiệm |
| Review date | Thời điểm cần đánh giá lại |

Điều này giúp loại bỏ cờ cũ khi nâng JDK hoặc thay đổi workload.

## 14. Tuning trong môi trường container

### 14.1. Memory budget

~~~text
container limit
  >= Java heap committed/used
   + Metaspace
   + Code Cache
   + thread stacks
   + direct/native buffers
   + GC/JVM native structures
   + native libraries/allocator
   + OS/accounting headroom
~~~

Đây là mô hình ngân sách, không phải phép cộng chính xác từ mọi metric. Một số số liệu có thể overlap hoặc đo theo accounting khác nhau.

### 14.2. CPU quota

Concurrent GC workers dùng CPU cùng application threads. Nếu container bị quota thấp, GC có thể mất lâu hơn để hoàn thành và ứng dụng bị throttling.

Theo dõi CPU usage, throttled time, GC worker count và request latency cùng thời điểm. Không dựa vào số core của host để đặt worker count cho container.

### 14.3. Restart và scale-out

Một flag giúp giảm pause khi process đã warm-up có thể làm startup chậm hơn hoặc tăng initial memory. Khi workload scale-out liên tục, startup time và memory ngay sau launch có thể quan trọng ngang runtime latency.

Benchmark cả cold start, warm-up, steady state và shutdown.

## 15. Nâng cấp JDK: rà soát GC flags

Trước khi nâng JDK:

1. Lấy command line và final flags của runtime cũ.
2. Lưu GC logs/JFR và benchmark baseline.
3. Đọc release notes và GC tuning guide của JDK đích.
4. Kiểm tra từng flag có tồn tại và còn cùng semantics không.
5. Kiểm tra collector availability và default collector mới.
6. Bỏ flag deprecated/removed hoặc thay thế theo hướng dẫn.
7. Chạy smoke test để phát hiện startup failure.
8. Chạy benchmark và soak test trên JDK đích.
9. So sánh p99, throughput, CPU, RSS và GC behavior.
10. Chuẩn bị rollback về binary/configuration đã biết.

Không nâng JDK và thay toàn bộ GC flags cùng một lần nếu mục tiêu là xác định nguyên nhân regression. Tách thay đổi để có thể quy kết.

## 16. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Copy flags từ blog không ghi JDK | Flag sai hoặc default khác | Xác minh theo vendor/version |
| Dùng G1 flags với ZGC | Không có tác dụng hoặc bị từ chối | Chỉ dùng flag của collector hiện tại |
| Bật experimental flags trong production tùy tiện | Hành vi/support thay đổi | Xác minh status và vendor policy |
| Đặt Xmx gần bằng container limit | OOM do native memory | Lập memory budget và giữ headroom |
| Tăng GC threads theo host CPU | CPU throttling/contention | Dựa vào quota và đo worker count |
| Đặt pause target quá thấp | Throughput giảm, GC work tăng | Chọn target theo SLA và benchmark |
| Tuning nhiều flag cùng lúc | Không biết thay đổi nào có tác dụng | Thay từng giả thuyết |
| Giữ flag cũ sau nâng JDK | Startup failure hoặc flag vô nghĩa | Rà soát mỗi flag trước upgrade |
| Chỉ đo average pause | Bỏ sót outlier p99/p999 | Đo distribution và request latency |
| Dùng System.gc để ép kết quả test | Che lifecycle issue, làm méo workload | Đo cleanup theo API và GC logs |
| Chỉ xem heap usage | Bỏ sót native/container memory | Đối chiếu RSS, NMT và cgroup |
| Không ghi provenance | Khó gỡ flag sau này | Lưu mục đích, nguồn và evidence |

## 17. Bài thực hành

### Bài 1: So sánh flags giữa hai JDK

1. Chạy cùng ứng dụng bằng hai JDK feature release khác nhau.
2. Ghi `java -version`, vendor và VM name.
3. Thu `PrintFlagsFinal` của từng runtime.
4. So sánh collector selection, heap sizing và flags liên quan.
5. Tìm flag không còn tồn tại hoặc đổi trạng thái.
6. Ghi lại khác biệt và giải thích vì sao không thể sao chép nguyên bộ cờ.

Không dùng hai vendor khác nhau nếu mục tiêu là cô lập ảnh hưởng của version; nếu phải dùng, ghi rõ cả hai yếu tố.

### Bài 2: Xác định ảnh hưởng của một flag

1. Chọn một vấn đề đã quan sát, ví dụ p99 pause cao.
2. Lấy baseline với cùng workload.
3. Chọn một flag có quan hệ trực tiếp với heuristic đang dùng.
4. Xác minh flag được hỗ trợ và final value.
5. Thay đổi một giá trị.
6. Chạy nhiều lượt và so sánh pause distribution, throughput, CPU và RSS.
7. Giữ hoặc rollback theo acceptance criteria.

### Bài 3: Workload throughput và latency

Tạo hai profile test:

- Batch: ưu tiên throughput và thời gian hoàn thành.
- API: ưu tiên p99 latency.

Chạy cùng collector với cùng heap để thấy khác biệt của workload. Sau đó thử một collector khác nếu runtime hỗ trợ. Ghi GC CPU, pause, allocation rate, live set và request latency.

### Bài 4: Container quota

1. Chạy ứng dụng trên host không giới hạn CPU.
2. Chạy lại trong container có CPU quota thấp hơn.
3. Ghi số processor JVM nhận diện, GC worker count và CPU throttling.
4. So sánh GC cycle duration và request latency.
5. Chỉ thử `ActiveProcessorCount` hoặc worker tuning nếu detection/worker sizing là nguyên nhân được xác nhận.
6. Đo lại và ghi trade-off.

### Bài 5: Kiểm tra flag cũ

Dùng một startup script mẫu chứa flag cũ từ một JDK trước. Thử trên runtime mới trong môi trường test, ghi lỗi startup hoặc warning, xác định flag đã deprecated/removed hay đổi semantics và cập nhật cấu hình theo tài liệu chính thức.

## 18. Checklist trước khi merge một GC configuration

- JDK vendor và full version đã được ghi chưa?
- OS, architecture, container memory và CPU quota đã được xác định chưa?
- Collector thực tế đã được xác minh chưa?
- Flag có tồn tại trong đúng binary không?
- Flag là product, diagnostic hay experimental?
- Flag có bị deprecated hoặc removed không?
- Flag có thuộc collector đang chạy không?
- Giá trị cuối cùng có đúng như cấu hình mong muốn không?
- Có baseline và giả thuyết cụ thể không?
- Workload benchmark có đại diện production không?
- Có đo p95/p99, throughput, CPU, RSS và GC behavior không?
- Có kiểm tra peak allocation, burst và shutdown không?
- Có acceptance criteria và rollback plan không?
- Có ghi provenance và owner của từng flag không?
- Có kế hoạch rà soát khi nâng JDK không?

## Ghi nhớ

Không có bộ cờ GC tối ưu cho mọi JDK, collector và workload. Flag phụ thuộc vendor/version, trạng thái hỗ trợ, CPU/memory quota, heap, allocation rate, live set và mục tiêu latency/throughput/footprint. Hãy lấy mặc định hiện tại làm baseline, xác minh runtime bằng version, command line, final flags và GC logs, rồi chỉ thay đổi flag khi có giả thuyết và số liệu tương ứng. Flag được chấp nhận không có nghĩa là nó có tác dụng; pause target không phải bảo đảm; Xmx không phải giới hạn tổng process memory; và một cấu hình cũ có thể bị deprecated hoặc removed ở JDK mới. Thay từng yếu tố, benchmark lặp lại trên workload đại diện, đo cả tail latency, throughput, CPU và memory, ghi provenance và rollback. Nếu không có bằng chứng cho thấy cần tuning, giữ cấu hình đơn giản và để JVM ergonomics làm việc.

