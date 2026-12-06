# Quy trình chỉnh một giả thuyết, đo lại và quay lui cấu hình

## 1. Vì sao cần quy trình thay đổi cấu hình?

Cấu hình heap và garbage collector ảnh hưởng đến cách JVM cấp phát, thu hồi bộ nhớ, dùng CPU và đáp ứng tải. Một thay đổi như tăng heap max, đổi collector, điều chỉnh pause target hoặc thay số GC worker có thể cải thiện một workload nhưng làm xấu workload khác.

Ví dụ:

- Tăng heap có thể giảm tần suất collection nhưng làm process chiếm nhiều memory hơn và vượt container limit.
- Tăng số GC worker có thể rút ngắn một pha GC khi có đủ CPU, nhưng làm application thread thiếu CPU.
- Đặt pause target thấp hơn có thể khiến G1 dành nhiều tài nguyên hơn cho mục tiêu pause, ảnh hưởng throughput.
- Khởi động concurrent cycle sớm hơn có thể tạo thêm thời gian thu gom, nhưng cũng tăng concurrent CPU work.
- Đổi collector có thể cải thiện tail latency nhưng làm tăng footprint hoặc chi phí barrier.

Vì vậy, tối ưu cấu hình phải là một quy trình có giả thuyết, baseline, phép đo, tiêu chí chấp nhận và đường quay lui. Không nên thay nhiều flag cùng lúc rồi kết luận dựa trên một lần chạy.

Quy trình trong bài áp dụng cho thay đổi heap/GC trong môi trường phát triển, kiểm thử, canary và production có kiểm soát. Mục tiêu là trả lời được ba câu hỏi: thay đổi nào được thực hiện, số liệu nào chứng minh tác động và khi nào cần rollback.

## 2. Xác định mục tiêu và SLO trước khi đụng vào flag

### 2.1. Chọn vấn đề quan sát được

Không bắt đầu bằng một flag muốn thử. Bắt đầu bằng một triệu chứng có số liệu:

- p99 latency tăng trong giờ cao điểm.
- Throughput giảm khi allocation rate tăng.
- Young GC xuất hiện dày và chiếm CPU đáng kể.
- Concurrent cycle không hoàn tất kịp trước khi heap cần thêm vùng.
- Full GC hoặc evacuation failure xuất hiện.
- RSS tăng gần memory limit dù heap used sau GC ổn định.
- CPU throttling làm GC cycle kéo dài.
- Application bị allocation stall hoặc OutOfMemoryError.

Một triệu chứng có thể do nhiều nguyên nhân. Ví dụ p99 tăng có thể do GC pause, lock contention, remote dependency, CPU throttling hoặc queue buildup. Phải có bằng chứng cho thấy cấu hình GC liên quan đến vấn đề.

### 2.2. Viết SLO và giới hạn tài nguyên

Trước thử nghiệm, ghi rõ các mục tiêu:

| Nhóm | Ví dụ chỉ số |
|---|---|
| Latency | p50, p95, p99, timeout rate |
| Throughput | requests/s, jobs/s, records/s |
| Correctness | error rate, failed task, dữ liệu đầu ra |
| GC pause | tổng pause, p95/p99 pause, pause dài nhất |
| GC work | GC CPU time, concurrent cycle duration, worker activity |
| Heap | used/committed/max, after-GC occupancy, old occupancy |
| Allocation | bytes/s, object allocation profile, promotion rate |
| Process memory | RSS, native memory, direct buffer |
| Container | memory current/max, CPU quota, throttling |
| Stability | restart, OOM, queue depth, connection saturation |

Đặt ngưỡng chấp nhận cho từng mục tiêu. Nếu mục tiêu là giảm p99, phải xác định mức cải thiện có ý nghĩa và các giới hạn không được vi phạm, chẳng hạn error rate, RSS và throughput.

### 2.3. Phân biệt mục tiêu chính và guardrail

Một thí nghiệm cần một mục tiêu chính, ví dụ giảm p99 latency. Các chỉ số còn lại là guardrail:

- p99 giảm nhưng throughput giảm 20% có thể không chấp nhận được.
- Pause giảm nhưng RSS vượt memory limit là thất bại.
- GC CPU giảm nhưng application error rate tăng là thất bại.
- Throughput tăng nhưng p99 vượt SLA cũng có thể là thất bại.

Không chọn kết quả chỉ dựa vào chỉ số đẹp nhất.

## 3. Thu thập baseline có thể lặp lại

### 3.1. Ghi nhận môi trường

Baseline chỉ có ý nghĩa nếu biết môi trường đã tạo ra nó. Ghi lại:

- JDK vendor, version, build và JVM implementation.
- Collector thực tế đang chạy.
- Tất cả JVM flags liên quan heap, GC, compiler và container awareness.
- Container image/application version.
- CPU model, số CPU được cấp, quota và affinity.
- Memory limit, heap max, RSS và native memory.
- OS/kernel và cgroup version.
- Traffic mix, input size, concurrency và dependency versions.

Cùng một command line có thể có hành vi khác giữa các JDK hoặc CPU. Không so sánh kết quả nếu không biết runtime và tài nguyên đã thay đổi.

### 3.2. Giữ workload ổn định

Dùng workload đại diện với:

- Cùng bộ dữ liệu hoặc phân bố dữ liệu tương đương.
- Cùng request mix và payload size.
- Cùng concurrency và ramp-up.
- Cùng trạng thái cache/warmup.
- Cùng thời lượng đủ để quan sát nhiều chu kỳ GC.
- Cùng dependency latency hoặc test double có kiểm soát.
- Cùng giới hạn CPU/memory.

Nếu production traffic thay đổi theo thời gian, dùng replay hoặc load test có profile tương đương. Tránh so sánh giờ thấp điểm với giờ cao điểm.

### 3.3. Warmup và thời lượng đo

JIT compilation, class loading, cache population và connection initialization có thể làm giai đoạn đầu khác steady state. Tách warmup khỏi measurement window hoặc ghi rõ vì sao warmup là một phần của mục tiêu.

Đo đủ lâu để thấy chu kỳ GC liên quan. Một phép đo 20 giây có thể bỏ lỡ concurrent cycle hoặc full GC xảy ra sau vài phút. Với workload batch, đo hết một batch hoặc một số batch tương đương.

### 3.4. Lặp lại và báo độ biến động

Chạy nhiều lần độc lập khi có thể. Ghi median và phân bố, không chỉ một lần chạy tốt nhất. Nếu kết quả dao động mạnh, tìm nguyên nhân trước khi tuning: noisy neighbor, CPU throttling, JIT compilation, GC phase, network variation hoặc dữ liệu khác nhau.

## 4. Viết một giả thuyết có thể kiểm chứng

Một giả thuyết tốt có đủ bốn phần:

1. **Triệu chứng:** điều gì đang xảy ra và đo ở đâu?
2. **Nguyên nhân dự kiến:** cơ chế nào có thể giải thích triệu chứng?
3. **Thay đổi:** đúng một biến cấu hình hoặc một nhóm thay đổi có cùng mục tiêu kỹ thuật.
4. **Dự đoán:** metric nào phải thay đổi, metric nào không được xấu đi?

Ví dụ:

~~~text
Triệu chứng:
  p99 tăng khi old occupancy cao và G1 mixed collection xuất hiện dày.

Giả thuyết:
  Heap headroom hiện tại quá thấp so với live set và allocation burst,
  khiến collector phải thu gom dày trong giờ cao điểm.

Thay đổi:
  Tăng Xmx một bước có kiểm soát, giữ nguyên collector và các flag khác.

Dự đoán:
  After-GC occupancy không đổi đáng kể.
  Khoảng thời gian giữa các collection tăng.
  p99 do GC giảm hoặc ổn định.
  RSS vẫn nằm dưới container memory budget.
  Throughput và error rate không xấu đi.
~~~

Giả thuyết phải có thể bị bác bỏ. Nếu tăng heap mà GC frequency không đổi, hoặc p99 vẫn tăng trong khi pause ổn định, có thể nguyên nhân nằm ở nơi khác.

## 5. Chỉ thay đổi một giả thuyết mỗi lần

### 5.1. Vì sao không đổi nhiều flag cùng lúc?

Giả sử cùng lúc tăng Xmx, giảm pause target, tăng GC worker và đổi collector. Nếu latency cải thiện, không biết yếu tố nào tạo tác động. Nếu RSS vượt limit, cũng khó biết thay đổi nào gây ra.

Thay đổi từng biến giúp gắn kết quả với nguyên nhân. Sau khi xác định một biến có lợi, có thể thử giả thuyết kế tiếp dựa trên baseline mới.

### 5.2. Một thay đổi có thể cần một cặp tham số

Một số mục tiêu cần thay đổi một cặp liên quan, chẳng hạn Xms và Xmx cùng nhau để cố định heap trong một thí nghiệm. Khi đó, ghi rõ đây là một giả thuyết cấu hình duy nhất và không thay đổi các nhóm độc lập khác.

### 5.3. Không biến tuning thành tìm kiếm flag ngẫu nhiên

Không bật flag experimental hoặc diagnostic chỉ vì thấy trong một bài blog. Đọc semantics và phạm vi phiên bản trước khi dùng. Ghi rõ flag mặc định hay explicit, manageable hay chỉ có hiệu lực lúc khởi động, và có yêu cầu restart hay không.

Ưu tiên flag cấp cao được tài liệu hóa. Chỉ đi sâu vào flag collector-specific khi số liệu chỉ ra đúng cơ chế cần điều chỉnh.

## 6. Xác định đúng loại thay đổi cấu hình

### 6.1. Heap sizing

Các flag thường gặp:

- Xms: kích thước heap ban đầu.
- Xmx: giới hạn heap tối đa.
- Một số collector có tham số liên quan reserve/headroom hoặc region sizing.

Tăng Xmx có thể tạo thêm headroom cho allocation và live set, nhưng cần bảo đảm process còn đủ memory cho metaspace, code cache, thread stack, direct buffer, JNI và native libraries.

Không lấy container memory limit trừ đi một con số tùy ý rồi đặt phần còn lại làm Xmx. Hãy đo RSS và native memory ở tải đại diện.

### 6.2. G1 pause target

G1 có flag MaxGCPauseMillis để biểu đạt mục tiêu pause. Đây là mục tiêu heuristic, không phải hard real-time guarantee. JVM có thể điều chỉnh kích thước collection set và hành vi thu gom để cố gắng đạt mục tiêu.

Đặt target thấp hơn không đảm bảo mọi pause đều thấp hơn. Nó có thể làm tăng GC work hoặc giảm throughput. Hãy so sánh pause distribution và application throughput cùng lúc.

### 6.3. Concurrent cycle initiation

G1 và một số collector có cơ chế quyết định khi nào bắt đầu concurrent work. Việc điều chỉnh ngưỡng initiation có thể thay đổi thời gian collector bắt đầu marking hoặc các pha concurrent.

Bắt đầu sớm hơn có thể giúp collector có thêm thời gian xử lý live data trước allocation pressure, nhưng cũng tăng concurrent CPU work. Bắt đầu muộn có thể tiết kiệm CPU khi tải thấp nhưng không đủ thời gian trong burst.

Không chỉnh ngưỡng chỉ dựa vào một snapshot old occupancy. Xem toàn chu kỳ, allocation rate, cycle duration và thời điểm heap cần vùng trống.

### 6.4. GC worker và CPU quota

Các flag như ParallelGCThreads hoặc ConcGCThreads có thể điều chỉnh mức song song ở một số collector/runtime. Việc ép số worker có thể hữu ích trong trường hợp JVM nhận diện CPU không đúng hoặc workload có yêu cầu rõ, nhưng cũng có thể làm CPU contention tăng.

Trước tiên xác nhận JVM nhìn thấy đúng CPU quota/processor count. Trong container, kiểm tra JDK có container awareness phù hợp. Đừng dùng số core của host làm số core được cấp cho container.

### 6.5. Đổi collector

Đổi collector là thay đổi lớn vì thuật toán, pause profile, barrier, concurrent CPU, heap layout và footprint có thể khác nhau. Hãy coi đây là một giả thuyết riêng, cần benchmark riêng và có canary/rollback rõ ràng.

Không đổi collector cùng lúc với hàng loạt flag collector-specific khác. Bắt đầu từ cấu hình mặc định phù hợp của JDK mục tiêu, sau đó chỉ tinh chỉnh khi có bằng chứng.

## 7. Đo đúng bằng GC log

### 7.1. Bật unified GC logging

Với JDK 9 trở lên, một cấu hình khởi đầu:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

Có thể truyền cùng các tùy chọn JVM khi khởi chạy:

~~~bash
java -Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Với JDK 8, cú pháp logging thường dùng khác:

~~~bash
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log
~~~

Kiểm tra tag và cú pháp đúng JDK đang chạy. Logging quá chi tiết có thể tạo nhiều I/O và làm thay đổi kết quả benchmark.

### 7.2. Đọc các chỉ số quan trọng

Trong log, tìm:

- Loại collection và nguyên nhân khởi động.
- Heap before/after và capacity.
- Pause duration.
- Concurrent cycle start/end và thời lượng.
- Young, mixed, full hoặc degenerated collection tùy collector.
- Promotion, old occupancy, humongous allocation hoặc evacuation failure nếu collector báo.
- Safepoint time và thời gian chờ đạt safepoint.

Một dòng pause ngắn không chứng minh tổng GC cost thấp. Concurrent work có thể tiêu thụ CPU ngoài pause.

### 7.3. So sánh các cửa sổ tương đương

Đừng chỉ đếm số GC. So sánh trong cùng thời lượng và cùng lượng công việc:

- Tổng pause trên mỗi phút hoặc mỗi triệu request.
- p95/p99 pause.
- Concurrent cycle duration.
- GC CPU time nếu có thể đo.
- Allocation và promotion rate.
- After-GC occupancy.
- Số lần full/degenerate GC và allocation stall.

Chuẩn hóa theo số request hoặc byte xử lý nếu throughput giữa hai lần chạy khác nhau.

## 8. Kết hợp JFR, MXBeans và OS/container metrics

### 8.1. JFR

JFR giúp xem GC events, GC phases, heap summary, allocation samples, CPU load, thread activity và các event runtime khác tùy JDK/recording settings.

Bắt đầu recording:

~~~bash
jcmd <pid> JFR.start name=gc-tuning settings=profile duration=120s filename=gc-tuning.jfr
jfr summary gc-tuning.jfr
~~~

Có thể in các event nếu recording có chúng:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample gc-tuning.jfr
~~~

Allocation sample là sampling, không phải bản ghi đầy đủ mọi allocation. Dùng JFR để tìm class/call path nổi bật và tương quan thời điểm GC với latency/CPU.

### 8.2. MXBeans

GarbageCollectorMXBean cung cấp collection count và collection time tích lũy theo bean. MemoryMXBean và MemoryPoolMXBean cung cấp heap/pool usage snapshots.

Lấy hai snapshot cách nhau một khoảng thời gian để tính delta. Tên pool và cách nhóm bean phụ thuộc collector/JDK. Collection time từ MXBean không nhất thiết là tổng CPU time của tất cả concurrent GC worker.

### 8.3. OS và container metrics

Theo dõi song song:

- Process RSS và memory mapping.
- Cgroup memory current/max/events.
- CPU usage, quota và throttling.
- Thread count.
- Direct buffer/native memory nếu có metric.
- File descriptor/socket và connection pool.
- Queue depth, request concurrency và downstream latency.

Nếu heap ổn định nhưng RSS tăng, đừng tiếp tục tăng Xmx. Điều tra native memory, direct buffer, thread stack, metaspace và memory mapping.

## 9. Phân tích kết quả: giữ hay bác bỏ giả thuyết?

### 9.1. So sánh baseline và candidate

Một bảng kết quả nên có cùng đơn vị và cửa sổ đo:

| Metric | Baseline | Candidate | Điều kiện quyết định |
|---|---:|---:|---|
| Throughput | Giá trị đo | Giá trị đo | Không giảm ngoài ngưỡng |
| p99 latency | Giá trị đo | Giá trị đo | Cải thiện mục tiêu |
| Error rate | Giá trị đo | Giá trị đo | Không tăng |
| Total STW pause | Giá trị đo | Giá trị đo | Không vượt guardrail |
| GC CPU share | Giá trị đo | Giá trị đo | Không chiếm quá nhiều CPU |
| After-GC heap | Giá trị đo | Giá trị đo | Xu hướng phù hợp giả thuyết |
| RSS | Giá trị đo | Giá trị đo | Còn dưới memory budget |
| CPU throttling | Giá trị đo | Giá trị đo | Không tăng bất thường |

Không điền số ước đoán vào bảng kết quả. Lưu raw logs và cách tính để người khác có thể kiểm tra.

### 9.2. Kết quả xác nhận giả thuyết

Nếu thay đổi tạo ra dự đoán đã nêu, cải thiện vượt mức tối thiểu và mọi guardrail vẫn đạt, có thể giữ candidate và chạy thêm ở canary hoặc tải dài hơn.

Ví dụ, tăng Xmx làm khoảng cách giữa các collection tăng, p99 giảm, RSS vẫn còn headroom và throughput không giảm. Kết quả ủng hộ giả thuyết thiếu heap headroom, nhưng vẫn cần kiểm tra dưới burst và thời lượng dài.

### 9.3. Kết quả bác bỏ giả thuyết

Nếu thay đổi không cải thiện metric mục tiêu hoặc chỉ chuyển chi phí sang nơi khác, hãy bác bỏ hoặc điều chỉnh giả thuyết.

Ví dụ:

- Tăng Xmx nhưng p99 không đổi, trong khi thread dump cho thấy request chờ lock.
- Giảm pause target nhưng GC CPU tăng và throughput giảm.
- Tăng GC worker nhưng container throttling tăng.
- Đổi collector nhưng RSS vượt limit.
- After-GC occupancy tiếp tục tăng, cho thấy retention/live set mới là vấn đề.

Không giữ một cấu hình chỉ vì một metric phụ tốt lên.

## 10. Rollout có kiểm soát

### 10.1. Bắt đầu ở môi trường an toàn

Thứ tự thường phù hợp:

1. Local/reproducible test để kiểm tra flag và startup.
2. Load test với workload đại diện.
3. Staging có traffic và resource limit gần production.
4. Canary trên một phần nhỏ instance.
5. Mở rộng dần sau khi guardrail ổn định.

Không thử flag chưa xác nhận trên toàn bộ fleet ngay lập tức.

### 10.2. Canary cần so sánh đúng

Nếu có thể, chạy baseline và candidate song song với cùng phiên bản ứng dụng, cùng loại instance và traffic tương đương. Tránh để candidate nhận toàn bộ request nặng còn baseline nhận request nhẹ.

Theo dõi đủ lâu để thấy GC cycle và workload peak. Nếu canary chưa trải qua tình huống mục tiêu, kết luận vẫn còn hạn chế.

### 10.3. Định nghĩa điều kiện dừng

Trước khi rollout, đặt điều kiện dừng rõ:

- p99 hoặc error rate vượt ngưỡng trong một cửa sổ xác định.
- RSS/cgroup memory tiến sát giới hạn.
- OOM, restart hoặc allocation failure xuất hiện.
- Full GC/evacuation failure tăng bất thường.
- Throughput giảm quá mức.
- CPU throttling hoặc downstream saturation tăng mạnh.

Điều kiện phải gắn với alert/metric có thể quan sát. Không đợi process chết mới quyết định rollback.

## 11. Thiết kế rollback trước khi triển khai

### 11.1. Lưu cấu hình baseline

Lưu nguyên command line, environment variable, container resource limit và config file trước khi thay đổi. Ghi version artifact và JDK. Dùng diff để biết chính xác candidate khác baseline ở đâu.

Không chỉ lưu một ảnh chụp màn hình hoặc ghi chú “tăng heap”. Cần có giá trị cũ và mới có thể khôi phục được.

### 11.2. Rollback phải là thao tác thực thi được

Với flag chỉ có hiệu lực khi JVM khởi động, rollback thường cần:

1. Khôi phục command line/config map hoặc deployment manifest.
2. Tạo revision/deployment mới.
3. Restart/replace instance theo rolling policy.
4. Xác nhận JVM đã chạy đúng flags baseline.
5. Kiểm tra health, error rate và metrics sau restart.

Một số flag HotSpot có thể thay đổi động nếu được đánh dấu manageable và runtime hỗ trợ. Không giả định mọi flag đều dynamic. Kiểm tra metadata flag và tài liệu JDK trước khi dùng `jcmd VM.set_flag`; nếu không chắc, coi thay đổi là startup-only.

### 11.3. Kiểm tra rollback sau khi thực hiện

Rollback chỉ hoàn tất khi:

- Instance chạy lại với cấu hình baseline.
- `VM.command_line`/`VM.flags` xác nhận giá trị mong muốn.
- Health check và traffic bình thường.
- Error rate, p99 và memory quay về mức chấp nhận được.
- Không còn canary instance dùng candidate ngoài dự kiến.

Nếu rollback không khôi phục baseline, dừng rollout và điều tra deployment/config propagation.

## 12. Ví dụ: thử giả thuyết thiếu heap headroom

### 12.1. Baseline quan sát

Một service dùng G1 trong container có memory limit 6 GiB. Trong giờ cao điểm, GC log cho thấy young/mixed collection xuất hiện dày, old occupancy sau collection cao và p99 tăng. RSS vẫn còn một phần headroom nhưng chưa lớn.

Trước khi thay đổi, xác minh:

- p99 spike có trùng với GC pause hay không.
- Allocation rate và promotion rate có tăng không.
- Live set sau collection có ổn định không.
- Concurrent cycle có hoàn tất trước khi allocation pressure tăng không.
- RSS, native memory và CPU throttling còn trong giới hạn không.

### 12.2. Giả thuyết

Giả thuyết: heap headroom hiện tại không đủ cho allocation burst và evacuation reserve; tăng heap max một bước sẽ giảm tần suất collection và p99 mà vẫn giữ RSS dưới memory limit.

### 12.3. Candidate

Chỉ thay Xmx theo một bước đã tính toán, giữ nguyên G1 và các flag khác. Không tăng đồng thời worker count hoặc đổi pause target.

Trước khi triển khai, ước lượng:

~~~text
memory limit
  > candidate heap max
  + measured native memory
  + thread stacks
  + direct buffers
  + metaspace/code cache
  + operating-system headroom
~~~

Đây là kiểm tra ngân sách khái quát; dùng RSS và cgroup measurements để xác nhận thực tế.

### 12.4. Kết quả cần quan sát

- After-GC live set có gần như giữ nguyên không?
- Collection interval có tăng không?
- p99 spike có giảm không?
- Throughput và error rate có giữ ổn định không?
- RSS/cgroup memory có còn headroom không?
- CPU throttling có thay đổi không?

Nếu p99 không đổi hoặc RSS tiến sát limit, rollback và xem lại nguyên nhân. Nếu kết quả tích cực, mở rộng canary rồi đo qua một chu kỳ tải cao khác.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách làm tốt hơn |
|---|---|---|
| Đổi nhiều flag cùng lúc | Không biết biến nào tạo tác động | Một giả thuyết và một thay đổi mỗi lượt |
| Tuning trước khi có baseline | Không có điểm so sánh | Ghi baseline và workload trước |
| Chỉ nhìn GC count | Bỏ qua pause, concurrent CPU và throughput | Đo nhiều metric liên quan |
| Chỉ nhìn heap used | Không thấy native memory và live-set trend | Kết hợp after-GC, RSS, NMT, cgroup |
| Tăng Xmx sát container limit | Dễ bị OOM-kill | Giữ native/OS headroom |
| Xem MaxGCPauseMillis là cam kết | Đây là target heuristic, không phải hard limit | Đo pause distribution thực tế |
| Ép GC worker theo số core host | Có thể vượt CPU quota container | Dùng CPU quota/processor count thực tế |
| So sánh hai lần chạy khác workload | Kết luận sai do traffic/data | Giữ workload và cửa sổ tương đương |
| Chỉ benchmark một lần | Bị ảnh hưởng noise | Lặp lại, báo phân bố và độ biến động |
| Không có rollback trước rollout | Khó phục hồi khi guardrail xấu | Chuẩn bị baseline và rollback path |
| Catch OutOfMemoryError như cơ chế bình thường | Process có thể ở trạng thái không an toàn | Tìm nguyên nhân và dùng restart/recovery policy phù hợp |
| Giữ candidate vì một metric đẹp | Có thể chuyển chi phí sang memory/CPU/error | Đánh giá mục tiêu chính và mọi guardrail |

## 14. Mẫu phiếu thử nghiệm cấu hình

Mỗi thay đổi nên có một bản ghi ngắn, có thể đưa vào pull request hoặc change ticket:

~~~text
Experiment ID:
Owner:
Application build:
JDK vendor/version:
Collector:
Environment / container limits:

Problem statement:
Primary SLO:
Guardrail metrics:

Baseline configuration:
Candidate configuration:
Exact diff:

Hypothesis:
Expected metric changes:
Expected non-regressions:

Workload:
Dataset:
Concurrency:
Warmup:
Measurement window:
Number of runs:

Observed baseline:
Observed candidate:
Raw GC log / JFR / dashboard links:

Decision: KEEP / REJECT / ROLLBACK
Reason:
Rollback revision:
Post-rollback verification:
Follow-up hypothesis:
~~~

Ghi kết quả thực đo, không điền giá trị dự kiến vào phần observed. Nếu không có dữ liệu hoặc phép đo không đủ dài, ghi rõ giới hạn thay vì kết luận chắc chắn.

## 15. Quy trình chuẩn từ giả thuyết đến rollback

1. **Xác định triệu chứng:** gắn vấn đề với latency, throughput, GC, heap hoặc process memory.
2. **Xác định SLO và guardrail:** ghi ngưỡng chấp nhận trước khi chạy.
3. **Chụp baseline:** JDK, collector, flags, CPU/memory quota, workload và raw metrics.
4. **Đọc bằng chứng:** GC log, JFR, MXBeans, RSS/cgroup, allocation profile và thread activity.
5. **Viết giả thuyết:** nêu nguyên nhân, một thay đổi và kết quả dự kiến có thể bác bỏ.
6. **Chuẩn bị candidate:** thay đúng flag cần thử, lưu diff và xác định restart requirement.
7. **Chuẩn bị rollback:** lưu baseline revision, điều kiện dừng và thao tác phục hồi.
8. **Chạy thử có kiểm soát:** cùng workload, warmup, duration và resource limit.
9. **So sánh toàn diện:** throughput, p95/p99, errors, pause, GC CPU, heap, RSS và throttling.
10. **Quyết định:** giữ nếu mục tiêu cải thiện và guardrail đạt; nếu không, rollback hoặc bác bỏ giả thuyết.
11. **Canary và mở rộng:** triển khai dần, theo dõi peak/burst và xác nhận cấu hình thực tế.
12. **Ghi lại kết quả:** lưu raw evidence, quyết định và giả thuyết tiếp theo.

## 16. Ghi nhớ

Tuning heap và GC là một vòng lặp thực nghiệm. Bắt đầu từ triệu chứng có số liệu, xác định SLO, thu thập baseline có thể lặp lại và viết một giả thuyết có thể bị bác bỏ. Chỉ thay đổi một biến hoặc một nhóm tham số có cùng mục tiêu, giữ workload và môi trường tương đương, rồi đo lại.

Đánh giá cả latency, throughput, error rate, pause distribution, concurrent GC CPU, allocation/live-set trend, RSS và container throttling. Một flag không phải lời hứa về kết quả: pause target là heuristic, heap max không phải process memory limit, và tăng worker có thể làm CPU contention nặng hơn.

Chuẩn bị rollback trước khi rollout. Lưu chính xác cấu hình cũ, diff candidate, điều kiện dừng và thao tác khôi phục; sau rollback phải xác nhận process thật sự chạy lại với baseline. Chỉ giữ thay đổi khi mục tiêu chính cải thiện và tất cả guardrail vẫn đạt trên workload đại diện.
