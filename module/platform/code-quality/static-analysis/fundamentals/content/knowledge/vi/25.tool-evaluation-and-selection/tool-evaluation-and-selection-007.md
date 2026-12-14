# Đo thời gian phản hồi, bộ nhớ và công sức xác minh

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta tìm hiểu phân tích tĩnh mã nguồn và bytecode Java, từ đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến các quy tắc phát hiện lỗi và nguy cơ bảo mật. Khi đánh giá và chọn công cụ, khả năng phát hiện đúng chỉ là một phần của quyết định. Một scanner có thể tìm được nhiều vấn đề nhưng phản hồi quá chậm, tiêu thụ nhiều bộ nhớ hoặc tạo quá nhiều cảnh báo khó xác minh; công cụ khác có thể chạy nhanh nhưng thiếu phạm vi hoặc thường xuyên trả kết quả chưa hoàn tất.

Bài thuộc chương **Đánh giá và chọn công cụ**, với đề mục **“Đo thời gian phản hồi, bộ nhớ và công sức xác minh”**. Ta sẽ thiết kế phép đo có thể tái hiện cho ba nhóm chi phí: **thời gian phản hồi**, **bộ nhớ/tài nguyên**, và **công sức xác minh của con người**.

**Không thể chọn công cụ chỉ bằng một con số thời gian hoặc số warning.** Phép đo hữu ích phải giữ nguyên workload, kiểm tra scan completeness và liên hệ chi phí với chất lượng finding mà đội có thể xác minh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **wall-clock latency**, CPU time, throughput, peak memory và chi phí xác minh.
2. Xác định các giai đoạn thời gian của một lần phân tích Java: setup, build, parse, resolution, graph construction, solver, reporting và CI overhead.
3. Thiết kế benchmark cold-cache, warm-cache và incremental analysis.
4. Thu thập median, p95, độ phân tán và kết quả lặp lại thay vì chỉ báo lần chạy nhanh nhất.
5. Đo heap/RSS, GC, CPU concurrency và nguy cơ OOM trong môi trường IDE/CI.
6. Đo công sức triage theo finding, severity, category, reviewer và độ khó của data-flow path.
7. Phân biệt **thời gian xác minh** với thời gian sửa lỗi, chờ CI hoặc chờ người khác.
8. Tính chi phí vận hành tổng hợp mà không che giấu false negatives, scan incompleteness hoặc rủi ro critical.
9. So sánh công cụ trong cùng điều kiện Java/JDK/build/scope và cấu hình rule có ý nghĩa tương đương.
10. Đặt ngưỡng chấp nhận và quality gate phù hợp cho IDE, local build, pull request, nightly và release.
11. Nhận diện benchmark sai lệch do thay đổi scope, cache không tương đương hoặc chỉ chọn lần chạy tốt.
12. Trình bày kết quả để đội kỹ thuật có thể tái hiện, kiểm tra và đưa ra quyết định.

## 2. Ba nhóm chi phí phải đo riêng

| Nhóm | Câu hỏi | Đơn vị thường dùng |
| --- | --- | --- |
| **Thời gian phản hồi** | Người dùng phải chờ bao lâu để có kết quả? | ms, giây, phút; p50/p95 |
| **Tài nguyên** | Scanner tiêu thụ bao nhiêu CPU và memory? | CPU-seconds, core utilization, MB/GiB, GC |
| **Xác minh** | Con người cần bao lâu để kết luận finding đúng, sai hay chưa rõ? | phút/giờ mỗi finding; reviewer-hours |

Ba nhóm liên hệ với nhau nhưng không thay thế nhau.

Ví dụ, Tool A hoàn thành trong 40 giây và báo 100 findings; Tool B hoàn thành trong 75 giây và báo 35 findings. Chưa thể kết luận A hay B tốt hơn. Cần biết 100 findings của A có bao nhiêu TP/FP, B có bỏ sót lỗi đã biết không, developer mất bao lâu để xác minh, scanner có quét đủ module/rule/bytecode không và peak memory có phù hợp CI runner không.

### 2.1. Định nghĩa thời gian phản hồi theo người dùng

**Response time** có thể bắt đầu và kết thúc ở các mốc khác nhau:

- **Tool execution time:** thời gian process scanner thực thi.
- **Build-integrated time:** thời gian task build có tích hợp scanner.
- **PR feedback latency:** từ lúc mở/cập nhật PR đến khi kết quả phân tích xuất hiện.
- **Time to actionable result:** thời gian tới khi developer có finding đủ thông tin để hành động.
- **Time to verified conclusion:** thời gian tới khi finding được xác nhận TP, FP hoặc unknown.

Khi báo số, luôn ghi rõ mốc bắt đầu/kết thúc. Thời gian scanner process không bao gồm queue CI, checkout, build hay chờ artifact nếu chúng nằm ngoài process.

### 2.2. Định nghĩa công sức xác minh

Một finding có thể cần:

1. Mở vị trí được báo.
2. Đọc mô tả rule và điều kiện phát hiện.
3. Lần theo source, propagation và sink.
4. Đọc caller/callee hoặc thư viện liên quan.
5. Kiểm tra guard, contract, sanitizer hoặc exceptional path.
6. Tái hiện bằng test hoặc kiểm tra runtime nếu cần.
7. Ghi nhãn TP/FP/unknown, tạo ticket hoặc suppression có lý do.

**Verification effort** đo công việc để đưa ra kết luận có căn cứ. Nó không nhất thiết bao gồm thời gian sửa code, review PR hay chờ deployment.

## 3. Xác định workload benchmark trước khi chạy

Một benchmark chỉ có ý nghĩa khi biết chính xác công việc được giao cho scanner.

~~~text
Repository revision: pinned commit
Java: JDK 17, source/target level as configured
Build: Gradle multi-module
Targets: api, domain, worker
Source sets: main and selected test sources
Bytecode: compiled classes from the same revision
Dependencies: locked versions and classpath
Rules: approved bug/security/style profile
Models: web source, JDBC sink, library contracts
Environment: fixed CI runner class and memory limit
Cache mode: cold / warm / incremental
~~~

Đây là ví dụ. Một dự án có thể dùng Maven, JDK khác hoặc chỉ phân tích source. Điều quan trọng là **ghi cấu hình thực tế**, không dùng cấu hình ví dụ thay cho thông tin của dự án.

### 3.1. Những biến phải giữ cố định

- Commit/revision và trạng thái working tree.
- Modules, source sets, generated code và compiled artifacts.
- JDK/compiler version, flags và annotation processors.
- Dependency lockfile, classpath và module path.
- Scanner/plugin version, rule profile và custom models.
- Suppressions, baseline và report filters.
- CPU/RAM, runner image, OS và concurrency.
- Cache mode, timeout và các giới hạn phân tích.

Nếu một biến thay đổi, ghi nó là **một phần của thí nghiệm**. Không thay đồng thời nhiều biến rồi quy kết quả cho một tối ưu duy nhất.

### 3.2. Cùng số tệp không có nghĩa cùng workload

Hai lần scan có thể cùng 500 file nhưng khác tổng token/LOC, số class/method, độ phức tạp CFG, số call targets, dependency classes, source/sink, data-flow paths, rule profile và solver queries. Do đó, nên lưu **input size và cấu trúc phân tích** nếu công cụ cung cấp metric.

## 4. Phân rã thời gian của một pipeline Java

Một lần chạy tích hợp có thể có các giai đoạn:

~~~text
Checkout and environment setup
  -> dependency resolution
  -> compile / annotation processing
  -> scanner startup and configuration
  -> read and parse source / bytecode
  -> symbol and type resolution
  -> CFG / call graph / data-flow construction
  -> rule evaluation / fixpoint / solver
  -> report serialization and upload
  -> quality gate evaluation
~~~

Không phải scanner nào cũng thực hiện tất cả giai đoạn hoặc xuất timing riêng. Một số công cụ dùng bytecode đã build; một số phân tích source trực tiếp; một số dùng server/cache từ trước.

### 4.1. Phân biệt build time và analysis time

Nếu đo lệnh build tổng thể, thời gian có thể bao gồm compile, tests, Checkstyle, các scanner khác và task phụ thuộc. Không gọi toàn bộ thời gian đó là **static analyzer execution time**.

Có thể ghi ba số:

| Metric | Phạm vi |
| --- | --- |
| **Build baseline** | Build không chạy scanner đang đánh giá |
| **Build + scanner** | Build với scanner được bật |
| **Scanner task duration** | Thời gian task/process scanner nếu tách được |

Phần chênh lệch giữa build+scanner và build baseline chỉ là **ước lượng chi phí tăng thêm** nếu hai lần chạy có cùng điều kiện và không có tương tác đáng kể giữa tasks.

### 4.2. PR feedback latency rộng hơn process time

~~~text
Queue wait                         25 s
Checkout + dependency setup        35 s
Compile                            40 s
Static analysis                    55 s
Report upload + gate                8 s
--------------------------------------
PR feedback latency               163 s
~~~

Scanner mất 55 giây, nhưng developer chờ 163 giây mới thấy kết quả. Nếu mục tiêu là cải thiện trải nghiệm PR, chỉ tối ưu process scanner có thể chưa đủ; queue và dependency resolution cũng có thể là nút thắt.

## 5. Wall-clock, CPU time và throughput

**Wall-clock time** là thời gian thực tế từ lúc bắt đầu tới lúc kết thúc một công việc. **CPU time** là tổng thời gian CPU thực hiện công việc cho process/threads theo cách hệ điều hành hoặc profiler đo.

Với 4 threads chạy đồng thời trong 10 giây wall-clock, tổng CPU time có thể gần 40 CPU-seconds nếu cả bốn threads luôn bận. Đây là minh họa, không phải tỷ lệ cố định.

### 5.1. Khi nào dùng từng metric?

| Metric | Hữu ích cho | Không tự trả lời |
| --- | --- | --- |
| Wall-clock | Developer chờ bao lâu | Tốn bao nhiêu CPU tổng |
| CPU time | Chi phí compute | Thời gian queue/I/O |
| Throughput | Số module/commit/case xử lý mỗi đơn vị thời gian | Chất lượng từng kết quả |
| CPU utilization | Mức dùng cores trong thời gian chạy | Công việc có cần thêm CPU không |
| Queue time | Chờ runner hoặc scheduler | Scanner có hiệu quả không |

### 5.2. Throughput phải có mẫu số đúng

Có thể đo module analyzed/minute, thousand source files/minute, thousand LOC/minute, findings triaged/reviewer-hour hoặc pull requests analyzed/hour.

Những số này chỉ so sánh được khi **độ phức tạp, scope và rule profile đủ tương đương**. Một module 10.000 dòng code đơn giản không tương đương module 10.000 dòng có nhiều interprocedural paths.

### 5.3. Đừng tối ưu throughput bằng cách bỏ phần việc quan trọng

Nếu Tool A quét 10 module trong 2 phút nhưng bỏ 3 module bắt buộc, throughput danh nghĩa cao hơn không có ý nghĩa. Hãy ghép throughput với **coverage và completeness**.

## 6. Phân vị thời gian: median và p95

Thời gian scanner thường dao động do JIT, filesystem cache, GC, tải CI và dependency downloads. Một lần chạy nhanh nhất không mô tả trải nghiệm ổn định.

Các thống kê thường dùng:

- **Minimum:** thời gian thấp nhất; dễ bị ảnh hưởng bởi may mắn.
- **Median / p50:** một nửa lần chạy nhanh hơn hoặc bằng giá trị này.
- **p90/p95:** phần lớn lần chạy nằm dưới ngưỡng này; hữu ích cho độ trễ xấu nhưng thường gặp.
- **Maximum:** thời gian cao nhất quan sát được, nhạy với outlier.
- **IQR:** khoảng từ p25 tới p75, mô tả độ phân tán giữa phần giữa của mẫu.

### 6.1. Ví dụ

~~~text
Tool A, 10 runs (seconds):
  38, 39, 40, 40, 41, 41, 42, 44, 61, 90

Tool B, 10 runs (seconds):
  47, 48, 48, 49, 49, 50, 51, 51, 52, 54
~~~

Tool A có thể có median thấp, nhưng có một số lần chạy rất chậm. Tool B ổn định hơn. Với PR feedback, p95 và tỷ lệ timeout có thể quan trọng hơn minimum.

**Mẫu 10 lần chạy chỉ minh họa cách đọc.** Để ước lượng percentile đáng tin, cần đủ lần chạy và ghi rõ phương pháp tính; với mẫu nhỏ, p95 không ổn định.

### 6.2. Chạy lặp mà không làm thay đổi điều kiện

- Chọn số lần chạy phù hợp thời gian benchmark.
- Ghi cold/warm cache riêng.
- Không xóa những lần chạy lỗi hoặc timeout khỏi báo cáo.
- Nếu runner bị tải bất thường, đánh dấu lý do thay vì âm thầm loại.
- Báo median và phân vị cùng số lần chạy.

## 7. Cold cache, warm cache và incremental scan

Ba chế độ này trả lời ba câu hỏi khác nhau.

| Chế độ | Trạng thái | Câu hỏi |
| --- | --- | --- |
| **Cold** | Cache scanner/build/dependency được làm sạch theo quy trình đã định | Chi phí khi không có dữ liệu tái sử dụng |
| **Warm** | Chạy lại cùng revision với cache đã được tạo | Chi phí khi môi trường có cache |
| **Incremental** | Có thay đổi nhỏ trên revision trước | Chi phí cập nhật vùng bị ảnh hưởng |

Không phải mọi cache đều cần hoặc có thể xóa giống nhau. Ghi rõ cache nào được giữ: Gradle/Maven dependency cache, compiler/build cache, scanner server cache, AST/CFG summaries hoặc remote cache.

### 7.1. Cold cache

Cold run hữu ích khi đánh giá CI runner mới, developer clone/build lần đầu, chi phí khởi động scanner và tải dependency lần đầu. Nhưng nếu cold run tải dependency qua mạng, thời gian mạng có thể chiếm phần lớn và che chi phí phân tích.

### 7.2. Warm cache

Warm run mô tả trải nghiệm trên môi trường đã có cache. Cần bảo đảm cache hợp lệ và cùng revision/config; không dùng kết quả cache cũ từ commit khác.

### 7.3. Incremental scan

Ví dụ một PR chỉ đổi một method:

~~~text
Previous revision:
  12 modules analyzed
  method summaries cached

Candidate revision:
  1 method changed
  4 callers affected
  2 module summaries invalidated
~~~

Một incremental analyzer tốt có thể tái dùng phần không bị ảnh hưởng, nhưng phải tính lại caller/summary phụ thuộc. **Chỉ quét dòng mới không đủ** cho rule liên phương thức nếu thay đổi làm đổi đường dữ liệu qua method cũ.

### 7.4. Cache hit ratio không phải metric chất lượng độc lập

Cache hit cao có thể giảm thời gian, nhưng nếu cache key sai hoặc invalidation thiếu, kết quả có thể stale. Đo cùng hit/miss, entry invalidated, tool/config/dependency versions, revision/hash tương ứng, findings thay đổi sau incremental so với full scan tham chiếu và completeness.

## 8. Đo bộ nhớ: heap, RSS và peak usage

Java scanner có thể chạy trên JVM; cần phân biệt:

- **Java heap used/committed/max:** bộ nhớ heap JVM.
- **Process RSS/working set:** bộ nhớ vật lý process đang chiếm, có thể gồm heap, metaspace, code cache, native memory và mapped pages.
- **Peak memory:** giá trị cao nhất trong khoảng đo.
- **GC pause/activity:** thời gian và tần suất garbage collection.
- **Allocation rate:** tốc độ tạo object, nếu profiler cung cấp.

`-Xmx` là giới hạn heap tối đa, **không phải** tổng bộ nhớ process. Một process có RSS lớn hơn heap used do native memory, threads, mapped files và runtime overhead.

### 8.1. Vì sao peak memory quan trọng?

Một job trung bình dùng 2 GiB nhưng peak lên 7 GiB có thể bị kill trên runner giới hạn 6 GiB. Nếu CI chạy 3 jobs đồng thời, tổng memory demand có thể vượt giới hạn dù từng job riêng lẻ từng chạy thành công.

Đừng chỉ ghi `-Xmx` trong báo cáo; hãy đo process memory và mức giới hạn thực tế của container/runner nếu có.

### 8.2. Những cấu trúc thường tiêu thụ memory

| Thành phần | Ví dụ |
| --- | --- |
| Parser/AST | Nodes, symbols, source maps |
| Bytecode/IR | Instructions, control-flow blocks |
| Graph | CFG, call graph, def-use, points-to |
| Abstract states | Facts tại program points |
| Interprocedural summaries | Call contexts, method effects |
| Solver | Constraints, formulas, caches |
| Reports | Findings, traces, serialized buffers |
| Runtime | JVM metaspace, JIT code, thread stacks |

### 8.3. Peak memory và concurrent workers

Tăng worker có thể tăng số AST, graphs hoặc states còn sống cùng lúc. Kết quả là wall time giảm nhưng peak memory tăng, GC nhiều hơn hoặc OOM.

Benchmark cần đo ít nhất **một cấu hình concurrency giống CI production**, ngoài một cấu hình chạy đơn lẻ.

## 9. CPU, GC và giới hạn tài nguyên

Nếu thời gian tăng bất thường, chỉ nhìn scanner log chưa đủ. Một số dấu hiệu:

- CPU utilization thấp nhưng wall time cao: có thể đang chờ I/O, lock, remote service hoặc queue.
- CPU cao liên tục: workload compute-bound hoặc solver-heavy.
- GC pause nhiều: allocation pressure hoặc heap không phù hợp.
- Peak memory sát giới hạn: nguy cơ OOM/kill.
- Nhiều threads nhưng throughput không tăng: contention hoặc phần tuần tự chi phối.

### 9.1. Không so JVM chỉ bằng heap size

Hai cấu hình `-Xmx` khác nhau có thể có GC behavior khác. Ghi JDK vendor/version, JVM flags liên quan heap/GC, container memory limit, CPU quota và number of workers. Không thay đồng thời GC, heap và scanner concurrency khi benchmark một tối ưu khác.

### 9.2. OOM không phải “scan nhanh”

Một job bị kill sớm có thể có thời gian ngắn và không có report. Đó là **failed/incomplete run**, không phải hiệu năng tốt. Phải đưa tỷ lệ OOM/timeout vào kết quả.

## 10. Đo công sức xác minh của con người

Một scanner tạo finding có ích khi developer có thể hiểu và đưa ra kết luận. **Verification effort** nên đo riêng theo từng finding hoặc nhóm finding.

~~~text
T_verify =
  time_to_open_and_understand
+ time_to_trace_source_and_sink
+ time_to_check_guards/contracts
+ time_to_reproduce_or_disprove
+ time_to_record_disposition
~~~

Không nhất thiết mọi finding cần đủ các bước. Một style violation có thể xác minh trong vài giây; một taint flow qua 8 method và thư viện proprietary có thể cần chuyên gia.

### 10.1. Định nghĩa điểm bắt đầu/kết thúc

Một protocol ví dụ:

- **Start:** reviewer nhận finding và mở task xác minh.
- **Pause:** reviewer chờ người khác, build dài, quyền truy cập hoặc môi trường.
- **Resume:** reviewer tiếp tục thao tác kỹ thuật.
- **Stop:** đã ghi TP, FP, unknown hoặc accepted risk kèm rationale.

Ghi riêng **active review time** và **elapsed calendar time**. Nếu không tách, thời gian chờ có thể làm metric công sức bị phóng đại.

### 10.2. Phân loại kết quả xác minh

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Confirmed TP** | Có vi phạm thật | Sửa/tạo issue theo severity |
| **Confirmed FP** | Rule áp sai hoặc path không khả thi | Cải thiện rule/model hoặc suppression hẹp |
| **Unknown / needs investigation** | Thiếu bằng chứng | Bổ sung contract/test/model |
| **Accepted risk** | Vi phạm thật nhưng được duyệt tạm thời | Owner, lý do, thời hạn |
| **Duplicate** | Cùng root cause đã có issue | Link/gộp theo policy |
| **Out of scope** | Không thuộc mục tiêu rule | Ghi lý do và giới hạn |

Không gộp accepted risk vào FP. Một TP được chấp nhận rủi ro vẫn là TP.

## 11. Vì sao công sức xác minh khác nhau?

Một finding dễ xác minh thường có rule ID và mô tả cụ thể, primary location chính xác, source/sink được chỉ rõ, trace đủ để lần theo propagation, điều kiện path/guard dễ hiểu, contract thư viện được trích rõ và severity/confidence có giải thích.

Một finding khó xác minh có thể thiếu call target, chỉ hiển thị sink, dùng message chung chung hoặc không phân biệt đường bình thường và đường exception.

### 11.1. Ví dụ hai báo cáo cho cùng SQL injection

**Báo cáo A:**

~~~text
Possible SQL injection at Repository.java:84
~~~

**Báo cáo B:**

~~~text
Rule: SQL injection
Source: request parameter "name"
Flow: Controller.handle(name)
       -> UserService.search(name)
       -> Repository.find(name)
Sink: Statement.executeQuery(query)
Reason: untrusted value is concatenated into SQL text
~~~

B có nhiều thông tin hơn để xác minh. Tuy vậy, trace dài hơn chưa chắc đúng; cần đối chiếu source/sink và ngữ nghĩa query.

### 11.2. Chất lượng localization

Có thể đo riêng primary location có trỏ đúng expression không, source/sink method có đúng không, trace có chứa những bước cần thiết không, finding có chỉ rõ guard/sanitizer được xem xét không và reviewer có thể tái hiện path condition không.

Đừng gộp localization accuracy vào detection recall mà không nói rõ. Tool có thể phát hiện đúng root cause nhưng đặt vị trí chưa tốt.

## 12. Đo triage effort theo mẫu có kiểm soát

Nếu một tool tạo hàng trăm findings, không nhất thiết review toàn bộ để ước lượng effort, nhưng cách lấy mẫu phải được công bố.

Một protocol:

1. Chọn findings theo category/severity/module và lấy mẫu ngẫu nhiên trong từng tầng.
2. Giao reviewer có mức kinh nghiệm tương đương hoặc ghi rõ seniority.
3. Ẩn tên tool khi có thể để giảm thiên kiến.
4. Dùng cùng hướng dẫn phân loại và form evidence.
5. Đo active minutes, elapsed time và số lần cần hỏi thêm.
6. Ghi TP/FP/unknown/duplicate/accepted risk.
7. Báo số mẫu, cách sampling và khoảng bất định.

### 12.1. Tránh selection bias

Nếu chỉ chọn findings dễ xác minh, effort trung bình thấp giả tạo. Nếu chỉ chọn những finding gây tranh luận, effort cao giả tạo.

Nên phân tầng theo rule category, severity/confidence, local/interprocedural, trace length hoặc graph depth, module/team và finding age/duplicate status.

### 12.2. Reviewer skill là biến gây nhiễu

Senior security engineer có thể xác minh taint path nhanh hơn developer mới. Để so tool, dùng cùng reviewer khi khả thi, randomize thứ tự findings, ẩn tên tool nếu phù hợp, ghi kinh nghiệm reviewer và báo effort theo nhóm kỹ năng/category.

Không kết luận tool A tốt hơn chỉ vì reviewer quen giao diện A.

## 13. Công thức đo công sức và triage load

Một số metric đơn giản:

~~~text
Average verification time =
  total active verification minutes / findings reviewed

Median verification time =
  median(active minutes per finding)

Verification throughput =
  findings with final disposition / reviewer hour

FP review burden =
  total active minutes spent confirming false positives
~~~

Ví dụ:

~~~text
Findings sampled: 40
Active review time: 240 minutes
Confirmed TP: 24
Confirmed FP: 12
Unknown: 4

Average review time = 240 / 40 = 6 minutes/finding
TP share among reviewed = 24 / 40 = 60%
~~~

TP share trong mẫu không tự động là precision của toàn bộ tool nếu sampling không ngẫu nhiên hoặc không có trọng số.

### 13.1. Weighted verification effort

Một finding critical cần xác minh kỹ hơn finding style. Có thể phân tầng thời gian theo naming/formatting, nullness local, resource leak, SQL/command taint, interprocedural/heap và concurrency. Không gán trước số phút cố định cho từng nhóm rồi coi đó là ground truth; **đo thực tế trên mẫu phù hợp**.

### 13.2. Unknown rate là chỉ báo quan trọng

Nếu nhiều findings phải gắn unknown vì thiếu trace, library model hoặc contract, điều đó có thể chỉ ra tool cần thêm model, report thiếu thông tin, dataset không đủ bằng chứng, reviewer thiếu quyền truy cập hoặc rule vượt quá khả năng phân tích hiện tại.

Unknown không tự động là FP hay TP; phải báo riêng.

## 14. Đo effort không chỉ là phút trên mỗi finding

Một tool có thể tạo ít findings nhưng khiến mỗi finding mất 30 phút xác minh. Tool khác tạo nhiều findings hơn nhưng có trace rõ và phần lớn được phân loại nhanh.

Ngoài average time, xem median/p90 verification time, time to first actionable finding, time to final disposition, reviewer disagreement rate, unknown rate, reopen/reclassification rate, duplicate rate, time spent on false positives và time spent validating true positives.

### 14.1. Đừng tối ưu để reviewer bấm “FP” nhanh

Một giao diện có nút suppress một click có thể làm thời gian ghi nhận giảm, nhưng không chứng minh reviewer đã hiểu đường dữ liệu. Cần yêu cầu rationale/evidence tối thiểu cho những findings được loại khỏi gate.

### 14.2. Tách thời gian xác minh và thời gian sửa

~~~text
Finding received:             09:00
Reviewer understands path:    09:12
Confirmed TP:                 09:20
Developer implements fix:     10:15
Regression test passes:       10:30
PR merged:                    11:00
~~~

Verification effort là phần reviewer chủ động xác minh; repair time và PR lead time là metric khác. Có thể đo cả chuỗi, nhưng không gọi toàn bộ 2 giờ là “triage time”.

## 15. Kết hợp performance và verification thành chi phí vận hành

Một mô hình khái niệm:

~~~text
Operational cost per period =
    CI compute cost
  + developer waiting cost
  + reviewer verification cost
  + false-positive handling cost
  + maintenance/model update cost
  + incomplete-scan recovery cost
~~~

Các khoản có thể trùng nhau nếu không định nghĩa rõ. Ví dụ CI compute cost và developer waiting cost khác góc nhìn nhưng không nên cộng thành chi phí tài chính nếu chưa có phương pháp quy đổi.

### 15.1. Ví dụ so sánh

| Metric | Tool A | Tool B |
| --- | ---: | ---: |
| Median scanner time | 45 s | 70 s |
| p95 scanner time | 110 s | 82 s |
| Peak RSS | 5.8 GiB | 3.2 GiB |
| Findings/PR | 80 | 35 |
| Median verify time | 7 min | 4 min |
| Unknown rate | 12% | 3% |
| Required scope complete | 98% | 100% |

Số liệu chỉ minh họa. A có median nhanh hơn nhưng p95 chậm, memory cao và completeness thấp hơn. B chậm hơn ở median nhưng ổn định và dễ xác minh hơn. Quyết định phụ thuộc latency budget, memory limit và risk requirements.

**Không cộng những metric khác đơn vị thành một điểm tùy tiện.** Trước hết xác định hard constraints; sau đó mới dùng weighted score cho các yếu tố có thể đánh đổi.

## 16. Hard constraints và weighted score

Một quy trình chọn công cụ có thể có hai giai đoạn.

### 16.1. Giai đoạn 1: điều kiện bắt buộc

Ví dụ:

- Hỗ trợ Java source/bytecode version của dự án.
- Phân tích được các module production bắt buộc.
- Có rule coverage cho các category critical đã định.
- Không vượt memory limit của CI runner.
- Scan completeness và timeout rate đạt yêu cầu.
- Có cách xuất report, tích hợp build/CI và quản lý suppression.
- License/security policy phù hợp.

Nếu tool không đáp ứng một điều kiện bắt buộc, **điểm tổng cao không bù được**.

### 16.2. Giai đoạn 2: weighted score

| Tiêu chí | Trọng số minh họa |
| --- | ---: |
| Detection quality theo category | 30% |
| Completeness/coverage | 15% |
| Verification effort/usability | 20% |
| Response time | 15% |
| Memory/resource stability | 10% |
| Integration/maintenance | 10% |

Đây chỉ là **ví dụ trọng số**, không phải chuẩn chung. Một hệ thống tài chính có thể đặt detection/completeness cao hơn; một IDE linter có thể ưu tiên latency.

### 16.3. Chuẩn hóa metric trước khi chấm

Giây, GiB và phút triage không thể cộng trực tiếp. Có thể dùng thang điểm có ngưỡng rõ hoặc normalization theo target. Ví dụ:

~~~text
Latency score:
  <= 60 s  -> 5
  <= 90 s  -> 4
  <= 120 s -> 3
  <= 180 s -> 2
  > 180 s  -> 1
~~~

Đây là ví dụ minh họa. Ngưỡng phải xuất phát từ yêu cầu workflow và được định nghĩa trước khi xem kết quả.

**Không dùng điểm tổng để che một failure critical.** Hard constraints vẫn áp dụng độc lập.

## 17. Đặt ngân sách theo workflow

Một công cụ có thể phù hợp cho nightly nhưng không phù hợp on-save. Cùng một scanner có thể được chạy với rule profile khác nhau, miễn kết luận và scope được ghi rõ.

| Workflow | Mục tiêu phản hồi | Tài nguyên cần cân nhắc | Effort |
| --- | --- | --- | --- |
| **IDE/on-save** | Phản hồi gần tương tác | CPU và memory trên máy developer | Finding phải dễ hiểu, ít noise |
| **Local build** | Hoàn thành trong vòng build | Không làm build quá chậm | Có thể đọc report chi tiết |
| **Pull request CI** | Feedback đủ nhanh để không chặn vòng review | Runner quota, concurrency, p95 | Blocking findings cần trace tốt |
| **Nightly/full scan** | Phân tích sâu toàn codebase | Memory/compute cao hơn có thể chấp nhận | Có thời gian triage theo backlog |
| **Release gate** | Đủ độ tin cậy trước phát hành | Completeness và evidence | Critical findings cần xác minh rõ |

### 17.1. Không đặt ngưỡng chỉ dựa trên trung bình

Nếu PR gate trung bình 45 giây nhưng p95 là 8 phút, developer vẫn thường xuyên gặp lần chờ rất lâu. Ngưỡng p95 và tỷ lệ timeout giúp đặt kỳ vọng thực tế hơn.

### 17.2. Ngân sách phải bao gồm concurrency

Một scanner dùng 4 GiB khi chạy đơn lẻ có thể phù hợp; nếu runner chạy 3 jobs đồng thời, cần tính tổng demand và giới hạn container. Không đánh giá memory chỉ ở máy cá nhân không tải.

## 18. Ví dụ benchmark Java: thiết kế phép đo công bằng

Giả sử đội có một Gradle multi-module project và đang cân nhắc hai công cụ static analysis.

**Cố định:**

~~~text
Commit: pinned revision
JDK: 17
Modules: api, domain, worker
Source sets: main
Build output: compiled from the pinned commit
Dependencies: lockfile unchanged
Runner: same CI image and resource limits
Rules: mapped to the same target properties
Models: same documented source/sink contracts where supported
Timeout: same operational budget
~~~

**Chạy từng tool:**

1. Cold run sau khi chuẩn bị cache theo protocol.
2. Warm run trên cùng revision.
3. Incremental run sau một thay đổi nhỏ đã xác định.
4. Full scan tham chiếu để kiểm tra kết quả incremental.
5. Lặp lại để đo phân bố thời gian.
6. Lấy mẫu findings để reviewer xác minh effort.

### 18.1. Những gì cần lưu

~~~text
Tool and plugin version
Rule profile and model version
Build command and exit status
Scanner process duration
End-to-end CI latency
CPU time/utilization if available
Peak RSS/heap and GC
Analyzed modules/files/classes
Timeouts, unresolved targets, skipped rules
Raw and normalized findings
Reviewer disposition and active minutes
~~~

Không chỉ lưu ảnh dashboard. Cần giữ structured results/logs để có thể tính lại metric.

## 19. Gradle/Maven: đo đúng task

Trong Gradle, một dự án có thể chạy:

~~~bash
./gradlew clean check
~~~

Nhưng task `check` có thể phụ thuộc vào compile, tests, Checkstyle và các verification tasks khác. Nếu muốn đo scanner riêng, hãy xác định task thực tế và dependency graph của task đó. Đừng mặc định mọi plugin đều được gắn vào `check`.

Trong Maven:

~~~bash
mvn clean verify
~~~

`verify` chạy lifecycle goals được cấu hình/binding trong POM. Một plugin có mặt trong dependencies không đảm bảo goal đã thực thi. Với multi-module build, profile và module selection có thể làm thay đổi scope.

### 19.1. Đo overhead tăng thêm

Có thể so:

~~~text
Baseline build without scanner
Build with scanner enabled
Scanner task duration (if separately observable)
~~~

Lấy chênh lệch build time làm **ước lượng overhead** chỉ khi hai lần chạy có điều kiện tương đương và không có thay đổi tương tác đáng kể. Nếu scanner khiến compile task hoặc cache behavior thay đổi, chênh lệch không hoàn toàn thuộc scanner.

### 19.2. Không trộn kết quả style với SAST

Task Checkstyle có thể kiểm tra source style; nó không tự chứng minh taint/nullness analysis đã chạy. Nếu benchmark gồm nhiều tool, ghi **từng task và rule category**.

## 20. Đo effort trên findings: ví dụ thực hành

Giả sử lấy mẫu 30 findings theo category và reviewer ghi active minutes:

~~~text
Category                  Cases   Active minutes
Nullness local              8          24
SQL taint                   8          72
Resource leak               6          48
Interprocedural/heap        5          75
Style                       3           6
----------------------------------------------
Total                      30         225
~~~

Average active verification time:

~~~text
225 / 30 = 7.5 minutes per finding
~~~

Nhưng average này che khác biệt category. Ví dụ style mất 2 phút/case, còn interprocedural/heap mất 15 phút/case. Khi chọn tool, nên báo cả **tổng effort và phân bố theo category**.

### 20.1. TP và FP có effort khác nhau

Một FP có thể mất thời gian lần theo path để chứng minh không khả thi. Một TP có thể mất thời gian xác minh impact và tái hiện. Đừng mặc định FP luôn nhanh hơn TP.

Có thể báo active minutes cho TP, FP, unknown, duplicate và effort theo severity/category.

### 20.2. Unknown rate là chỉ báo quan trọng

Nếu nhiều findings phải gắn unknown vì thiếu trace, library model hoặc contract, điều đó có thể chỉ ra tool cần thêm model, report thiếu thông tin, dataset không đủ bằng chứng, reviewer thiếu quyền truy cập hoặc rule vượt quá khả năng phân tích hiện tại.

Unknown không tự động là FP hay TP; phải báo riêng.

## 21. Đo độ hữu ích của report

Ngoài thời gian, có thể dùng checklist chất lượng finding:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Rule clarity** | Rule mô tả chính xác điều gì bị vi phạm? |
| **Location** | Có chỉ đúng expression/call site không? |
| **Trace** | Có source, propagation và sink cần thiết không? |
| **Path condition** | Có nêu guard/branch làm finding khả thi không? |
| **Context** | Có hiển thị caller/callee quan trọng không? |
| **Evidence** | Có chỉ API/contract/model được dùng không? |
| **Remediation** | Gợi ý sửa có đúng ngữ nghĩa không? |
| **Dedup** | Có tránh lặp nhiều warning cho cùng root cause không? |
| **Export** | Có dữ liệu cấu trúc để triage và audit không? |

Có thể chấm theo rubric 0/1/2, nhưng phải định nghĩa mức điểm và kiểm tra sự nhất quán giữa reviewer. Điểm report quality nên đi kèm thời gian xác minh, không thay thế ground truth.

### 21.1. Trace dài không luôn tốt hơn

Trace 20 bước có thể nhiều noise hơn trace 6 bước nếu không làm rõ nguyên nhân. Tiêu chí là **đủ bằng chứng để xác minh**, không phải số node tối đa.

### 21.2. Remediation advice phải được kiểm tra

Nếu scanner gợi ý thay Statement bằng PreparedStatement, reviewer cần kiểm tra cách bind value và xử lý dynamic identifiers. Một gợi ý chung chung hoặc sai ngữ cảnh có thể làm giảm effort tưởng tượng nhưng tăng chi phí sửa sai.

## 22. Độ ổn định và tỷ lệ lỗi vận hành

Một công cụ nhanh trong lần chạy thành công nhưng thường xuyên fail không phải lựa chọn tốt cho CI.

Theo dõi success rate, timeout rate, OOM/process-killed rate, missing dependency/model rate, unresolved call targets, partial/truncated analysis rate, report upload/API failure, retry frequency và nondeterministic finding changes.

### 22.1. Tỷ lệ hoàn tất

~~~text
Completion rate =
  completed runs / all scheduled runs
~~~

Ví dụ 98 lần hoàn tất trên 100 lần chạy tương ứng 98%. Nhưng cần phân loại 2 lần lỗi: scanner crash, hạ tầng, timeout hay input invalid. Một số loại có tác động và biện pháp khắc phục khác nhau.

### 22.2. Không xóa run lỗi khỏi denominator

Nếu báo median chỉ trên các run thành công, phải đồng thời báo success/completion rate. Nếu không, một tool timeout thường xuyên có thể trông rất nhanh vì những lần chậm nhất đã biến mất khỏi thống kê.

## 23. Tính toán một scorecard minh họa

Giả sử sau khi vượt qua các điều kiện bắt buộc, đội dùng thang 1–5:

| Tiêu chí | Trọng số | Tool A | Tool B |
| --- | ---: | ---: | ---: |
| Detection quality | 30% | 4.5 | 4.2 |
| Completeness | 15% | 3.5 | 4.8 |
| Verification effort | 20% | 3.0 | 4.5 |
| Response time | 15% | 4.8 | 3.8 |
| Memory stability | 10% | 3.0 | 4.5 |
| Integration/maintenance | 10% | 4.0 | 4.0 |

Weighted score:

~~~text
Tool A =
  0.30×4.5 + 0.15×3.5 + 0.20×3.0
  + 0.15×4.8 + 0.10×3.0 + 0.10×4.0
= 3.91

Tool B =
  0.30×4.2 + 0.15×4.8 + 0.20×4.5
  + 0.15×3.8 + 0.10×4.5 + 0.10×4.0
= 4.29
~~~

Các điểm số hoàn toàn minh họa. Chúng chỉ có ý nghĩa nếu rubric 1–5 được định nghĩa trước và người chấm có bằng chứng.

**Điểm tổng không phải quyết định tự động.** Nếu Tool B không đáp ứng một hard constraint critical, điểm 4.29 không thể bù được thiếu sót đó.

## 24. Chống gaming và sai lệch khi đo

| Cách làm sai | Vì sao gây hiểu nhầm | Kiểm soát |
| --- | --- | --- |
| Chỉ báo lần chạy nhanh nhất | Bỏ biến động và outlier | Median/p95 và số run |
| Bỏ run timeout | Làm tool không ổn định trông nhanh | Báo completion rate |
| Tắt rule để giảm thời gian | Mất detection capability | Ghi rule profile và hard requirements |
| Exclude module | Giảm workload | So analyzed scope với expected scope |
| Chỉ review findings dễ | Effort thấp giả tạo | Stratified/random sample |
| Chỉ review findings nghiêm trọng | Effort cao giả tạo cho toàn bộ | Báo strata và weights |
| Đếm duplicate như issue độc lập | Thổi phồng finding count | Finding-level và root-cause-level |
| Gộp unknown vào FP hoặc TN | Sai precision/recall | Unknown riêng |
| Chỉ đo process time | Bỏ queue/build/report | End-to-end latency riêng |
| Chỉ ghi heap limit | Bỏ native/RSS | Peak process memory |
| Dùng cache cũ không tương thích | Kết quả stale và nhanh giả | Versioned cache key/invalidation |
| Chỉ dùng một reviewer | Thiên kiến và kỹ năng | Reviewer protocol/adjudication |

## 25. Tính chi phí theo quy mô đội

Một ước lượng vận hành theo tuần:

~~~text
Weekly review effort =
  findings per week
  × average active verification minutes
  / 60
~~~

Ví dụ 240 findings/tuần, trung bình 5 phút xác minh:

~~~text
240 × 5 / 60 = 20 reviewer-hours per week
~~~

Đây là effort xác minh, chưa tính sửa bug, review code, họp phân xử hoặc xử lý ngoại lệ.

### 25.1. FP burden có thể quyết định khả năng triển khai

Nếu 100 findings gồm 60 FP và mỗi FP mất trung bình 8 phút xác minh:

~~~text
FP verification burden = 60 × 8 = 480 minutes
                         = 8 reviewer-hours
~~~

Giảm FP có thể tạo lợi ích vận hành lớn ngay cả khi tổng số findings giảm, miễn là **không làm tăng false negatives** ở category quan trọng.

### 25.2. Không đánh đổi critical recall bằng chi phí trung bình

Một rule critical có thể tạo ít finding nhưng mỗi finding cần review lâu. Không nên tắt rule chỉ vì triage time cao. Có thể cần đầu tư model, trace hoặc reviewer expertise để giữ năng lực phát hiện.

## 26. Báo cáo kết quả benchmark

Một report có thể có cấu trúc:

~~~text
Evaluation:
  Dataset/version:
  Commit and environment:
  Tool/plugin/rule/model versions:
  Required scope:

Performance:
  cold p50/p95:
  warm p50/p95:
  incremental p50/p95:
  end-to-end PR latency:
  CPU time/utilization:
  peak RSS/heap:
  GC and OOM/timeout counts:

Completeness:
  expected vs analyzed modules/files:
  executed rules:
  unresolved targets:
  truncated/unknown paths:
  completion rate:

Verification:
  findings sampled:
  TP / FP / unknown / duplicate:
  active review minutes:
  median/p90 time per finding:
  reviewer disagreement:
  root-cause dedup policy:

Decision:
  hard constraints passed:
  category strengths/limitations:
  accepted tradeoffs:
  conditions for rollout:
~~~

Không điền một trường bằng 0 nếu không đo được. Ghi **not measured/not available** và lý do.

### 26.1. Kết luận đúng phạm vi

Một kết luận tốt:

> Trên 12 module Java đã cố định, Tool B có p50 70 giây, p95 82 giây và peak RSS 3,2 GiB. Trong mẫu 40 findings được reviewer xác minh, median effort là 4 phút/finding. Scanner hoàn tất toàn bộ module bắt buộc; nhóm reflection-heavy vẫn có 3 unresolved cases.

Kết luận không nên là:

> Tool B nhanh nhất và chính xác nhất cho mọi dự án Java.

Kết luận đầu có scope, metric và giới hạn. Câu thứ hai vượt quá bằng chứng.

## 27. Checklist trước khi chọn công cụ

1. Workload benchmark có đại diện cho module, framework và dependency thật không?
2. Commit, JDK, source level, classpath và bytecode có cố định không?
3. Build time, scanner time và PR feedback latency có được tách?
4. Cold, warm và incremental runs có được đo riêng?
5. Có đủ lần chạy để báo median/p95 và độ biến động?
6. Peak RSS, heap, CPU, GC và concurrency có được ghi?
7. OOM, timeout, skipped và partial runs có nằm trong báo cáo?
8. Expected scope có được đối chiếu với analyzed scope?
9. Findings có được lấy mẫu công bằng để đo verification effort?
10. TP, FP, unknown, duplicate và accepted risk có được tách?
11. Reviewer skill và sampling bias có được kiểm soát?
12. Report có source/sink/trace/location đủ để xác minh?
13. Cost of false positives có được tính cùng risk of false negatives?
14. Hard constraints có được xác định trước weighted score?
15. Rule profile, model, scanner version và cache invalidation có được ghi?
16. Kết quả có thể tái hiện từ manifest, logs và structured reports?
17. Kết luận có nêu rõ những category/module chưa được đánh giá?

## 28. Bài tập thực hành có đáp án

### Bài A — Scanner time và PR latency

Một PR job có queue 30 giây, checkout/setup 20 giây, compile 50 giây, scanner 45 giây và upload/report 5 giây.

**Câu hỏi:** Scanner execution time và end-to-end latency là bao nhiêu?

**Đáp án:** Scanner 45 giây. End-to-end latency là `30+20+50+45+5=150` giây. Muốn giảm thời gian developer chờ, có thể cần tối ưu queue/build/upload ngoài scanner.

### Bài B — Median và p95

Tool A có 10 lần chạy, trong đó 8 lần từ 38–42 giây, một lần 61 giây và một lần 90 giây. Tool B chạy ổn định từ 47–54 giây.

**Câu hỏi:** Chỉ nhìn minimum có đủ chọn A không?

**Đáp án:** Không. Cần median, p95/độ phân tán và completion rate. A có thể nhanh ở phần lớn run nhưng có đuôi latency xấu hơn.

### Bài C — CPU time

Một scanner chạy 20 giây wall-clock với trung bình 3 cores bận liên tục.

**Câu hỏi:** Ước lượng CPU time trong giả định lý tưởng?

**Đáp án:** Khoảng `20×3=60` CPU-seconds. Đây là ước lượng từ utilization; đo thực tế bằng process/runner metrics nếu có.

### Bài D — Heap và RSS

JVM có heap used 2 GiB, nhưng process RSS 4,5 GiB.

**Câu hỏi:** Có mâu thuẫn không?

**Đáp án:** Không. RSS còn có metaspace, code cache, native memory, thread stacks và mapped pages. Heap limit không phải tổng memory limit của process.

### Bài E — Warm cache nhanh hơn

Cold scan 120 giây, warm scan 35 giây.

**Câu hỏi:** Có thể tuyên bố incremental analysis chỉ mất 35 giây không?

**Đáp án:** Không. Warm scan cùng revision và incremental scan sau thay đổi là hai chế độ khác nhau. Cần đo riêng incremental trên commit thay đổi và so với full scan tham chiếu.

### Bài F — Verification effort

30 findings cần tổng 225 active minutes.

**Câu hỏi:** Average verification time là bao nhiêu?

**Đáp án:** `225/30=7,5` phút/finding. Cần thêm median/p90 và phân tầng category vì average có thể che finding khó.

### Bài G — Reviewer chờ môi trường

Một finding mất 2 giờ từ lúc giao đến lúc có kết luận, nhưng reviewer chỉ thao tác 15 phút; phần còn lại chờ quyền truy cập và người sở hữu service.

**Đáp án:** Active verification effort là 15 phút; elapsed time là 2 giờ. Báo cả hai để phân biệt công sức kỹ thuật với lead time tổ chức.

### Bài H — Triage sample thiên lệch

Tool A có 100 findings, đội chỉ chọn 10 finding dễ nhất để review và kết luận average 1 phút/finding.

**Đáp án:** Không đại diện cho toàn bộ findings. Cần sampling phân tầng/ngẫu nhiên, báo cách chọn và tỷ lệ unknown.

### Bài I — Peak memory dưới concurrency

Một scanner peak RSS 4 GiB khi chạy đơn lẻ. CI runner có 12 GiB và chạy 3 jobs đồng thời.

**Câu hỏi:** Có thể giả định chắc chắn đủ RAM không?

**Đáp án:** Không. Tổng demand lý tưởng đã có thể 12 GiB, chưa tính OS, agent, build và process khác. Cần đo concurrency thực và đặt headroom.

### Bài J — Công cụ nhanh nhưng incomplete

Tool A p50 40 giây nhưng bỏ 2/10 module; Tool B p50 65 giây và quét đủ 10 module.

**Đáp án:** Không so thời gian như cùng workload. A chưa đáp ứng completeness constraint; cần giải quyết scope trước khi benchmark công bằng.

### Bài K — Chi phí FP

Có 60 false positives, mỗi finding mất trung bình 8 phút để xác minh.

**Đáp án:** `60×8=480` phút, tương đương 8 reviewer-hours. Đây là FP verification burden, chưa tính các công việc khác.

### Bài L — Hard constraint và weighted score

Tool A đạt điểm tổng 4,6/5 nhưng không hỗ trợ Java source level của dự án. Tool B đạt 4,1/5 và hỗ trợ đầy đủ.

**Đáp án:** Nếu source-level support là hard constraint, A bị loại trước weighted score. Điểm tổng không bù được điều kiện bắt buộc.

### Bài M — Finding có trace dài

Tool A hiển thị 18 bước; Tool B hiển thị 6 bước nhưng có source, sink và điều kiện path cần thiết. Reviewer xác minh B nhanh hơn.

**Đáp án:** Trace dài hơn không tự động tốt hơn. Đo khả năng xác minh, tính đúng và mức đủ của evidence, không đếm số node trace.

### Bài N — Tính completion rate

Trong 200 scheduled runs có 190 completed, 6 timeout và 4 OOM.

**Đáp án:** Completion rate `190/200=95`%. Báo riêng timeout 3% và OOM 2%; không loại các run lỗi khỏi denominator.

### Bài O — Chọn workflow

Một full interprocedural scan mất 12 phút, local style scan mất 5 giây.

**Câu hỏi:** Có nên chạy full scan trên mỗi lần lưu file trong IDE?

**Đáp án:** Thường không phù hợp với phản hồi tương tác. Có thể phân tầng local rules nhanh ở IDE, giữ security/correctness rules trọng yếu ở PR và full scan sâu ở nightly/release theo policy. Không được bỏ những rule critical khỏi toàn bộ pipeline.

## 29. Ghi nhớ

- **Thời gian phản hồi, bộ nhớ và công sức xác minh là ba nhóm chi phí riêng.** Tool execution time không bằng PR latency; heap không bằng RSS; elapsed time không bằng active review time.
- **Đo đúng workload:** cùng revision, Java toolchain, dependency, scope, rule profile, model và resource limits.
- **Báo median/p95 và completion rate**, không chỉ lần chạy nhanh nhất; tách cold, warm và incremental.
- **Theo dõi peak memory, CPU, GC và concurrency** để tránh scanner bị OOM khi CI chạy nhiều jobs.
- **Verification effort cần protocol và sampling công bằng:** phân biệt TP, FP, unknown, duplicate và accepted risk; ghi active minutes cùng elapsed time.
- **Report quality ảnh hưởng chi phí con người:** rule ID, location, source/sink, trace và path conditions có thể rút ngắn thời gian xác minh nếu đúng.
- **Chi phí FP và rủi ro FN không cân bằng.** Không tắt rule critical chỉ vì triage tốn thời gian; hãy cải thiện model, evidence và workflow.
- **Hard constraints đi trước weighted score.** Một tool không hỗ trợ Java version hoặc thiếu module bắt buộc không được chọn chỉ vì điểm tổng cao.
- Trong **IDE, build và CI**, lựa chọn tốt là công cụ đáp ứng mục tiêu phát hiện, hoàn tất trong ngân sách tài nguyên và cung cấp findings đủ bằng chứng để đội xác minh, xử lý và kiểm toán.
