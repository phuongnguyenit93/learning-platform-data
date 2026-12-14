# Giới hạn thời gian, bộ nhớ và xử lý tác vụ bị dừng

Phân tích tĩnh một chương trình Java không chỉ là đọc từng dòng mã rồi tìm từ khóa. Một analyzer có thể xây **AST**, **CFG**, **call graph**, giải quyết tên và kiểu, theo dõi **luồng dữ liệu**, trạng thái tài nguyên, alias trên heap hoặc chạy một phép tính **điểm cố định** (*fixed point*) cho hàng nghìn phương thức. Khi codebase, classpath và độ nhạy phân tích tăng, thời gian và bộ nhớ có thể trở thành ràng buộc lớn hơn chính thao tác xuất cảnh báo.

Giả sử một pipeline CI có ngân sách 20 phút cho phân tích bảo mật. Sau 19 phút, một rule taint theo dấu dữ liệu qua nhiều callback vẫn chưa xong; hệ thống dừng tác vụ và xuất tệp báo cáo chứa `0 findings`. Nếu dashboard chỉ kiểm tra số finding, pipeline có thể hiện dấu xanh dù **đường nguy hiểm quan trọng chưa được kiểm tra xong**.

Bài thuộc chương **Tối ưu phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Mục tiêu là hiểu và vận hành **giới hạn thời gian, bộ nhớ và cơ chế dừng tác vụ** của công cụ phân tích tĩnh Java; từ nguyên nhân tăng chi phí thuật toán, lựa chọn cấu hình JVM/CI, đến cách giữ bằng chứng phân tích đầy đủ và không biến timeout, out-of-memory hoặc cancellation thành kết quả sạch.

> **Thông điệp cốt lõi:** Một tác vụ **dừng đúng theo giới hạn tài nguyên** chưa chắc **hoàn tất đúng nghĩa vụ phân tích**. Kết quả `0 finding` chỉ đáng tin trong **phạm vi rule/đơn vị đã xử lý thành công**, không phải trên những phần chưa kịp phân tích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **wall-clock time, CPU time, heap, native memory, RSS, disk I/O, concurrency** và các ngưỡng ở từng cấp.
2. Giải thích vì sao **path sensitivity, context sensitivity, call graph, alias analysis, heap model, recursion và fixed-point iteration** có thể khiến phân tích rất tốn tài nguyên.
3. Nhận biết khác biệt giữa `TIMEOUT`, `OUT_OF_MEMORY`, `CANCELLED`, `FAILED`, `SKIPPED`, `PARTIAL` và một lần quét đã `COMPLETE`.
4. Thiết lập ngân sách tài nguyên có **dự phòng cho compile, serialization, upload và kiểm tra report**, thay vì chỉ đặt timeout toàn job.
5. Theo dõi trạng thái từng **(module, source set, file/class, rule)** để không bỏ sót lỗi do tác vụ dừng sớm.
6. Phân tích trade-off giữa **tối ưu tốc độ, tiêu thụ bộ nhớ, độ chính xác và độ bao phủ** của bộ phân tích.
7. Áp dụng ví dụ cấu hình Gradle/Maven/JVM và cách quản lý process với Java `ProcessBuilder` một cách có kiểm soát.
8. Thiết kế quality gate và quy trình thử nghiệm **không coi kết quả chưa hoàn tất là PASS**, đồng thời lưu các finding đã tìm thấy trước khi dừng.

## 1. Vì sao static analysis có thể tốn tài nguyên?

Một rule như “không để khối `catch` rỗng” có thể duyệt **các node AST** và kiểm tra từng cấu trúc. Cùng một codebase, rule phân tích taint có thể phải:

- Xác định entry point nhận dữ liệu chưa tin cậy.
- Phân giải lời gọi đa hình và xây call graph.
- Theo các phép gán, tham số, giá trị trả về và trường object.
- Kết hợp trạng thái qua `if`, `switch`, vòng lặp và ngoại lệ.
- Tạo method summary hoặc lặp đến điểm cố định trên quan hệ gọi.
- Kiểm tra sanitizer, source và sink của từng rule.
- Giữ trace đủ chi tiết để người dùng hiểu đường truyền dữ liệu.

Vì vậy, **số dòng code** chỉ là một trong nhiều yếu tố. Hai dự án có cùng 100.000 dòng Java có thể có thời gian phân tích rất khác nếu một dự án nhiều method độc lập, còn dự án kia nhiều generic, callback, inheritance, reflection và chuỗi lời gọi phức tạp.

### 1.1. Chi phí phụ thuộc thuật toán và mô hình

| Thành phần | Dữ liệu thường giữ | Vì sao có thể phình to? |
|---|---|---|
| Parser/AST | Node cú pháp, source range | Nhiều file, cú pháp phức tạp, cache AST |
| Symbol/type resolution | Symbol table, hierarchy, type graph | Classpath lớn, generic và nhiều dependency |
| CFG | Basic block, normal/exception edges | Branch, throw, finally, synchronized |
| Call graph | Call site, callee khả dĩ | Dispatch đa hình, callback, framework |
| Data-flow facts | Trạng thái tại mỗi program point | Nhiều biến, join point, domain phong phú |
| Points-to/alias | Quan hệ reference → object trừu tượng | Heap allocation, field, context sensitivity |
| Taint traces | Source, propagation, sink, path evidence | Nhiều source/sink và đường tương đương |
| Interprocedural summaries | Tóm tắt hành vi method/context | Nhiều context và chu trình đệ quy |

Không phải analyzer nào cũng xây tất cả cấu trúc này. **Nguyên nhân tăng bộ nhớ/thời gian phải được kiểm chứng trên công cụ và rule cụ thể**, không suy từ tên công cụ.

## 2. Đo đúng loại thời gian: wall-clock, CPU và thời gian chờ

**Wall-clock time** là thời gian thực trôi qua từ lúc tác vụ bắt đầu đến khi kết thúc, bao gồm cả chờ I/O, scheduling và GC pause.

**CPU time** là thời gian CPU được dùng để thực thi. Với nhiều thread, tổng CPU time có thể **lớn hơn wall-clock time** vì các lõi chạy song song.

Ví dụ minh họa:

```text
Wall-clock elapsed:    8 phút
Aggregated CPU time:  23 phút
Time waiting for I/O:  1 phút (có thể chồng lấn các pha khác)
```

Không có mâu thuẫn: nhiều worker dùng CPU cùng lúc.

### 2.1. Vì sao sự phân biệt quan trọng?

- **Wall-clock tăng, CPU thấp:** nghi chờ disk, network, lock, GC, container bị throttling hoặc process khác chiếm tài nguyên.
- **CPU cao, wall-clock cao:** nghi thuật toán/độ nhạy hoặc volume phân tích lớn.
- **Nhiều GC, throughput thấp:** nghi heap áp lực, object allocation cao hoặc cấu hình memory chưa phù hợp.
- **I/O rất cao:** nghi đọc classpath/JAR lặp, xuất trace quá lớn hoặc cache trên disk chậm.

Một lời khuyên “tăng CPU” chỉ hợp lý khi có bằng chứng CPU là nút thắt. Nếu analyzer liên tục đọc/ghi hàng GB dữ liệu, tăng số thread có thể làm **I/O contention** xấu hơn.

## 3. Phân biệt những loại bộ nhớ trong môi trường Java

Với công cụ chạy trên JVM, chỉ nhìn `-Xmx` là chưa đủ.

| Khái niệm | Ý nghĩa | Điều cần nhớ |
|---|---|---|
| **Java heap** | Vùng cấp phát phần lớn object Java | Giới hạn chính thường qua `-Xmx` |
| **Metaspace** | Metadata class và những cấu trúc liên quan | Không đồng nhất với Java heap |
| **Thread stacks** | Stack của thread Java/native | Tăng khi tạo nhiều worker/thread |
| **Direct/native buffers** | Memory ngoài heap hoặc do thư viện native dùng | Heap còn trống vẫn có thể thiếu RAM |
| **JIT/code cache, JVM internal** | Mã đã biên dịch và cấu trúc JVM | Làm process dùng thêm RAM |
| **RSS (resident set size)** | Phần trang nhớ đang ở RAM theo OS | Không đồng nghĩa với `-Xmx` |
| **Container memory limit** | Giới hạn bộ nhớ cho container/cgroup | Bao gồm nhiều nguồn tiêu thụ, không chỉ một heap |
| **Disk cache/temp/report** | Không phải heap nhưng vẫn là tài nguyên hữu hạn | Disk đầy cũng làm scan thất bại |

### 3.1. Một ví dụ về sai lầm `-Xmx`

Runner có giới hạn RAM 8 GiB. Một người cấu hình analyzer với `-Xmx8g` và nghĩ nó có đủ 8 GiB. Thực tế process còn cần metaspace, thread stacks, native buffers và tài nguyên của compiler, Gradle/Maven, uploader. **Container có thể bị kill trước khi heap đạt ngưỡng lý thuyết**.

Đặt `-Xmx` cần để **dư địa cho non-heap và các process đồng thời**. Không có tỷ lệ “70% RAM luôn đúng” cho mọi tool; cần đo peak RSS, GC và workload thực tế.

### 3.2. Nhiều JVM cùng chạy càng dễ hết RAM

Giả sử:

```text
Runner container limit:                  8 GiB
Build daemon heap target:               2 GiB
Static analyzer worker #1 heap target:  3 GiB
Static analyzer worker #2 heap target:  3 GiB
Native memory + threads + OS + caches:  >0 GiB
```

Tổng **heap target** đã là 8 GiB. Chạy cả ba process đồng thời có nguy cơ vượt giới hạn dù từng JVM tự nghĩ mình được cấp phát hợp lệ.

Một nguyên tắc tính ngân sách sơ bộ:

\[
M_{\mathrm{required}}
\approx \sum_i
\left(M_{\mathrm{heap},i}
+M_{\mathrm{nonheap},i}\right)
+M_{\mathrm{other\ processes}}
+M_{\mathrm{reserve}}.
\]

Đây là **ước lượng vận hành**, không phải công thức chính xác cho RSS hay bộ nhớ ảo. Quan trọng là đo hệ thống trong lúc tải cao nhất và kiểm soát **số worker chạy đồng thời**.

## 4. Các cấp giới hạn: job, process, module, rule và operation

Một quy trình có thể có nhiều timeout chồng nhau:

```text
CI job: 30 phút
  |
  +-- Checkout/dependency resolution: 3 phút
  +-- Compile Java: 5 phút
  +-- Analyzer process: tối đa 16 phút
  |      |
  |      +-- Module gateway: budget nội bộ (nếu tool hỗ trợ)
  |      +-- Module billing: budget nội bộ (nếu tool hỗ trợ)
  |      +-- Taint rule: budget per-rule (nếu tool hỗ trợ)
  |
  +-- Export/validate report: 2 phút
  +-- Upload + policy gate: 2 phút
  +-- Dự phòng: 2 phút
```

**Tất cả con số chỉ là giả định minh họa.** Tool có thể không hỗ trợ timeout ở mức method/rule; chỉ có thể dừng cả process. Khi đó phải thiết kế phân tách task hoặc runner ngoài.

### 4.1. Deadline khác timeout đơn lẻ

- **Timeout**: cho phép một thao tác kéo dài tối đa `D` kể từ lúc bắt đầu.
- **Deadline**: đặt một thời điểm tuyệt đối mà toàn workflow phải hoàn tất.
- **Budget**: số tài nguyên được phân bổ cho một phase/module/rule.
- **Grace period**: thời gian dành cho kết thúc có kiểm soát, ghi log/report và cleanup.

Nếu mỗi bước được cấp timeout 20 phút trong một job 30 phút, việc nối tiếp nhiều bước có thể vượt giới hạn job. Cần **truyền ngân sách còn lại** xuống các bước dưới hoặc dự trù tổng.

### 4.2. Timeout của CI không nhất thiết làm analyzer xuất report hợp lệ

Một job bị hủy bởi nền tảng CI có thể không có cơ hội:

- Flush stream ghi report.
- Ghi tổng số file/rule đã xử lý.
- Đóng child process.
- Upload artifact.
- Ghi trạng thái `TIMED_OUT` của từng rule.

Vì vậy nên có cơ chế **timeout nội bộ nhỏ hơn giới hạn cuối của job** để có thời gian ghi trạng thái và upload bằng chứng. Tuy nhiên, khi OS/container kill đột ngột, việc ghi đầy đủ vẫn có thể **không bảo đảm**; hệ thống ngoài process phải nhận diện được trạng thái thất bại.

## 5. Khi nào cần đặt giới hạn?

Giới hạn thời gian/bộ nhớ phục vụ các mục tiêu:

1. **Bảo vệ shared CI runner** khỏi một job kéo dài hoặc tiêu thụ RAM vô hạn.
2. **Giữ thời gian phản hồi** của IDE/PR ở mức phù hợp.
3. **Phân bổ tài nguyên công bằng** giữa module, service và analyzer.
4. **Giữ khả năng thu hồi** khi task bị treo hoặc gặp input khó.
5. **Bảo đảm có dữ liệu điều tra** sau khi một bước không hoàn tất.
6. **Tạo quy trình vận hành lặp lại được**, thay vì chạy ngẫu nhiên đến khi hết RAM.

Nhưng giới hạn cũng có mặt trái: nếu quá thấp, analyzer thường xuyên dừng trước khi kiểm tra các đường nguy hiểm. Vì thế phải chọn dựa trên **số liệu thời gian, peak memory, yêu cầu coverage và rủi ro của rule**.

### 5.1. Giới hạn phục vụ vận hành, không tạo bằng chứng sạch

Một lần quét dừng sau 5 phút thay vì 20 phút có thể **tốt cho độ ổn định runner**, nhưng chưa đủ để nói kiểm tra bảo mật đã đạt yêu cầu. Cần hai câu hỏi riêng:

- “Task có tôn trọng giới hạn vận hành không?”
- “Task có hoàn tất nghĩa vụ phân tích theo chính sách không?”

Trả lời “có” cho câu thứ nhất không kéo theo “có” cho câu thứ hai.

## 6. Tên trạng thái phải phân biệt rõ những lý do kết thúc

Một mô hình trạng thái thực tế:

| Trạng thái | Diễn giải | Có thể coi sạch không? |
|---|---|---|
| `NOT_STARTED` | Chưa bắt đầu do pipeline/config | Không |
| `RUNNING` | Đang xử lý | Chưa có kết luận cuối |
| `COMPLETE` | Phần bắt buộc đã xử lý theo hợp đồng analyzer | Cần xem finding/policy |
| `COMPLETE_WITH_FINDINGS` | Hoàn tất, có finding | Cần policy quyết định FAIL/PASS có ngoại lệ |
| `TIMED_OUT` | Vượt giới hạn thời gian trước hoàn tất | **Không** |
| `OUT_OF_MEMORY` | Hết heap/native/container memory | **Không** |
| `CANCELLED` | Bị hủy do người dùng, PR mới hoặc scheduler | **Không**, trừ khi job không còn là cơ sở quyết định |
| `FAILED` | Lỗi parser, resolver, internal error, I/O... | Không nếu ảnh hưởng scope bắt buộc |
| `PARTIAL` | Có một phần kết quả nhưng chưa đủ | **Không** |
| `SKIPPED` | Module/rule không chạy | Không nếu thuộc phạm vi bắt buộc |
| `CACHED_VALID` | Dùng lại kết quả đầy đủ với cache key được kiểm chứng | Có thể, khi thỏa policy và provenance |

**Không có một bộ trạng thái chung mà mọi công cụ Java đều xuất ra.** Đây là **mô hình chuẩn hóa gợi ý cho hệ thống CI của nhóm**, cần mapping từ exit code, log, metadata và completion manifest của tool thực tế.

### 6.1. Đặc biệt tránh trộn `PARTIAL` với `COMPLETE`

Một analyzer có thể đã tìm 9 warning ở `api` rồi timeout trong `gateway`. Giữ 9 warning là hữu ích để xử lý, nhưng phải báo:

```text
Found findings:             9
Analysis status:      PARTIAL / TIMED_OUT
Required gateway scan:   NOT COMPLETE
Gate:                   INCOMPLETE
```

Nếu 9 warning đều đã được sửa trong lần sau, không thể kết luận gateway sạch khi đường phân tích vẫn timeout. Finding hữu ích và tính hoàn tất **là hai chiều độc lập**.

## 7. Timeout không giống lỗi runtime trong code được phân tích

Một công cụ quét `OrderService.java` và hết giờ không có nghĩa chương trình `OrderService` chắc chắn gặp timeout lúc chạy.

Cần phân biệt:

- **Analyzer timeout:** quy trình kiểm tra mã dùng hết ngân sách.
- **Application timeout:** request, giao dịch hoặc lời gọi I/O của ứng dụng chạy quá giới hạn runtime.
- **Deadlock thật trong application:** các thread của ứng dụng không thể tiến do quan hệ lock.
- **Analyzer deadlock/hang:** lỗi hoặc contention trong chính công cụ phân tích.
- **Algorithmic blow-up:** analyzer vẫn hoạt động nhưng số trạng thái cần xét quá lớn.

Chẩn đoán nhầm có thể khiến nhóm **sửa code không liên quan** thay vì điều chỉnh classpath, rule complexity hoặc cách phân chia scan.

## 8. Vì sao số đường phân tích có thể bùng nổ?

Xét một phương thức có nhiều điều kiện độc lập:

```java
static int score(boolean a, boolean b, boolean c) {
    int result = 0;

    if (a) result += 1;
    if (b) result += 2;
    if (c) result += 4;

    return result;
}
```

Nếu một phương pháp **liệt kê từng tổ hợp đường đi**, ba điều kiện độc lập tạo tối đa `2^3 = 8` tổ hợp true/false. Với 20 điều kiện tương tự, số tổ hợp lý thuyết có thể lên tới:

\[
2^{20}=1\,048\,576.
\]

Đây là **ước lượng số kết hợp nhánh lý thuyết**, không phải khẳng định analyzer thực sự dựng một triệu đường. Data-flow analysis thường **join trạng thái**, dùng abstraction, pruning hoặc summary để tránh liệt kê toàn bộ.

### 8.1. Những lựa chọn làm tăng chi phí

| Lựa chọn | Lợi ích | Chi phí/rủi ro |
|---|---|---|
| Path sensitivity cao | Giảm một số false positive do nhánh bất khả thi | Tăng số state/path cần giữ |
| Context sensitivity | Phân biệt caller khác nhau | Nhiều method summary/context |
| Field/object sensitivity | Theo dõi heap/alias chính xác hơn | Points-to/state lớn |
| Interprocedural analysis | Theo luồng qua nhiều method | Call graph, recursion và summaries |
| Rich abstract domain | Giữ quan hệ giữa biến, range, taint | Transfer/join/fixpoint đắt hơn |
| Long trace retention | Dễ giải thích cảnh báo | Bộ nhớ và report lớn hơn |

Không có một chế độ “nhạy hơn luôn tốt hơn”. Cần chọn theo rule và độ quan trọng, sau đó **đo precision, recall và completion** trên các mẫu được biết.

## 9. Fixed point, vòng lặp và sự hội tụ

Trong phân tích luồng dữ liệu, nhiều thuật toán lặp phương trình trên CFG đến khi trạng thái không còn thay đổi theo miền trừu tượng.

Ví dụ với các tập facts:

\[
IN[n]=\bigvee_{p\in pred(n)}OUT[p],
\qquad
OUT[n]=F_n(IN[n]).
\]

`\(\bigvee\)` là phép join theo lattice/miền phân tích. Khi có vòng lặp:

```java
static int sumUpTo(int limit) {
    int sum = 0;
    for (int i = 0; i < limit; i++) {
        sum += i;
    }
    return sum;
}
```

Analyzer không nhất thiết **chạy từng vòng lặp** như JVM. Nó có thể dùng interval hoặc miền khác để tìm invariant tại loop head. Tùy miền, việc giữ bound quan hệ `i < limit` và `sum` có thể khó hơn việc chỉ xác định kiểu dữ liệu.

### 9.1. Widening và giới hạn lặp không đồng nghĩa nhau

**Widening** là kỹ thuật trong abstract interpretation giúp thúc đẩy hội tụ của các chuỗi trạng thái trừu tượng trên miền có độ cao vô hạn. Nó có thể **hy sinh độ chính xác** để đạt một điểm ổn định trong mô hình phù hợp.

Ví dụ một interval ban đầu tăng dần có thể được mở rộng thành upper bound `+∞`; warning bounds có thể tăng vì abstraction rộng hơn.

**Giới hạn số vòng lặp hoặc timeout cứng** thì khác: nếu dừng trước khi đạt điều kiện hội tụ được phương pháp đòi hỏi, công cụ không được tự khẳng định kết quả **đã hoàn tất**. Có tool dùng fallback bảo thủ; tool khác bỏ dở rule. Cần biết semantics **của chính implementation**.

### 9.2. Khi nào tối ưu có thể tạo false negative?

Một phương án cắt bớt phân tích có thể:

- **Bỏ đường** chưa duyệt: một bug nằm trên đường đó không được báo.
- **Dùng summary quá lạc quan** cho callee: có thể bỏ sót data flow nguy hiểm.
- **Bỏ module/entry point** khỏi scope: rule không có cơ hội kiểm tra.
- **Chỉ xuất finding của prefix đã xử lý**: kết quả partial không thể đại diện toàn bộ.

Ngược lại, abstraction **bảo thủ hơn** để bảo toàn các trạng thái khả dĩ có thể tạo **false positive**, không nhất thiết false negative. Phải đọc cách tool xử lý giới hạn, không quy mọi tối ưu thành một loại sai số.

## 10. Call graph, reflection và giới hạn độ sâu

Một analyzer theo dấu từ `web.Controller` tới `SqlGateway` có thể đi qua:

```text
HTTP controller
   -> application service
       -> repository abstraction
           -> adapter implementation
               -> SQL sink
```

Phân tích liên phương thức phải chọn call targets, xử lý interface, kế thừa, callback và các method summary. Với một số framework sử dụng reflection hoặc dependency injection, call graph thiếu cấu hình có thể **không thấy implementation thực tế**.

### 10.1. Depth cutoff là một quyết định semantic

Giả sử rule chỉ theo tối đa 3 lời gọi nhưng sink nằm cách source 5 lời gọi. Nếu không có summary bảo thủ cho phần bị cắt, một trace nguy hiểm có thể biến mất.

Do đó, khi giới hạn:

- `maxCallDepth`,
- `maxContexts`,
- `maxPaths`,
- `maxHeapObjects`,
- `maxTraceLength`,

hãy kiểm tra ý nghĩa từng cấu hình theo tool và **cách xử lý phần bị cắt**. Một số giá trị chỉ giới hạn **trình bày trace**, không giới hạn phát hiện; số khác thật sự giới hạn thuật toán. Không suy từ tên property mà không đọc tài liệu.

### 10.2. Ví dụ ranh giới với taint

```java
static String fromHttp(String input) {
    return input;
}

static String forward(String value) {
    return fromHttp(value);
}

static String asSql(String owner) {
    return "SELECT id FROM accounts WHERE owner='" + owner + "'";
}
```

Nếu `input` nhận dữ liệu chưa tin cậy và `asSql` cuối cùng được đưa tới `Statement.executeQuery`, taint analysis cần hiểu **chuỗi truyền dữ liệu và sink**. Chỉ vì tool chạy “quick mode” không báo gì không có nghĩa chuỗi này an toàn.

**Lưu ý:** đoạn mã là ví dụ chưa an toàn để học về phân tích tĩnh; production nên tham số hóa giá trị qua `PreparedStatement`.

## 11. Out-of-memory có nhiều triệu chứng khác nhau

Với tool Java, tình trạng thiếu bộ nhớ có thể biểu hiện như:

1. JVM ném `java.lang.OutOfMemoryError: Java heap space`.
2. JVM không thể cấp metaspace, thread hoặc direct buffer.
3. Container/OS kill process do vượt memory limit.
4. Process bị GC dồn dập, rất chậm hoặc cuối cùng chạm timeout.
5. Gradle daemon hoặc worker JVM biến mất, chỉ còn lỗi mất kết nối.
6. Analyzer kết thúc giữa lúc ghi report, tạo tệp JSON/XML bị cắt.
7. Runner tiếp tục bước upload artifact thiếu vì không nhận diện thất bại.

**Không dùng một exit code đơn lẻ làm chẩn đoán chắc chắn.** Trên một số môi trường Linux/container, mã 137 có thể liên quan process bị SIGKILL và 143 với SIGTERM, nhưng còn phụ thuộc shell/supervisor; phải đối chiếu **log và metadata orchestrator**. Không phải mọi exit code khác 0 đều là OOM, và không phải mọi exit code 0 đều là phân tích hoàn tất.

### 11.1. Các câu hỏi khi điều tra OOM

- OOM do **heap Java**, **native memory** hay **container**?
- Có bao nhiêu JVM/process và worker đang chạy?
- Peak RSS, heap occupancy và GC pause ra sao?
- Module/rule nào đang chạy khi memory tăng?
- Classpath lớn bất thường hoặc đang parse lặp lại artifact không?
- Có giữ toàn bộ trace/AST/call graph trong bộ nhớ đến cuối không?
- Có file generated, JAR trùng hoặc source set bị quét nhiều lần?
- Sau lỗi, pipeline có giữ trạng thái `INCOMPLETE` và log hay không?

Tăng `-Xmx` chỉ là một phương án; đôi khi **giảm số worker đồng thời** hoặc sửa memory retention hiệu quả hơn.

## 12. Quản lý concurrency: tăng worker có thể làm scan chậm hơn

Một analyzer có thể song song hóa các module hoặc file. Nhưng càng nhiều worker:

- Càng nhiều AST/state/trace cùng tồn tại.
- Càng nhiều classpath/cache được sử dụng đồng thời.
- Càng tăng thread stacks và native overhead.
- Dễ cạnh tranh I/O và memory bandwidth.
- Có thể làm GC hoặc scheduler overhead tăng.
- Dễ bị kill vì tổng RAM vượt giới hạn.

Ví dụ giả định:

| Workers | Wall time | Peak RSS | Kết quả |
|---:|---:|---:|---|
| 1 | 24 phút | 3,2 GiB | COMPLETE |
| 2 | 14 phút | 5,4 GiB | COMPLETE |
| 4 | 12 phút | 8,7 GiB | OOM dưới container 8 GiB |

**Số liệu chỉ để minh họa trade-off**. Tùy tool, số worker lý tưởng có thể khác hẳn. Chọn bằng benchmark trên **đúng CI runner** và các module đại diện.

### 12.1. Tính tổng ngân sách thay vì chỉ một process

Nếu CI chạy:

```text
compile + unit tests + analyzer A + analyzer B
```

đồng thời, peak resource có thể cao hơn cách chạy tuần tự:

```text
compile -> tests -> analyzer A -> analyzer B
```

Nhưng chạy tuần tự có thể tăng wall time. Cần thử **phân tách pipeline có chủ đích**, không mặc định song song tối đa hoặc tuần tự mọi thứ.

## 13. Đừng tắt rule trọng yếu chỉ để giảm thời gian

Một cách tăng tốc dễ làm là tắt rule taint nặng. Điều đó có thể giảm thời gian từ 20 xuống 4 phút, nhưng cũng **loại bỏ toàn bộ khả năng phát hiện** các đường source-to-sink thuộc rule ấy.

Một chính sách hợp lý cần phân biệt:

- **Rule bắt buộc:** phải chạy đủ, ví dụ security-critical theo policy.
- **Rule có thể ưu tiên sau:** style/maintainability, có thể chạy định kỳ hoặc chỉ chặn finding mới.
- **Rule chỉ dành cho phạm vi nhất định:** ví dụ cấu trúc test ở `src/test/java`.
- **Rule có exemption được phê duyệt:** phạm vi hẹp và có biện pháp bổ sung.

Tối ưu không phải chỉ làm CI chạy nhanh nhất; đó là tìm điểm cân bằng **thời gian, RAM, coverage, precision và khả năng vận hành** mà vẫn đáp ứng những thuộc tính đã cam kết kiểm tra.

### 13.1. Phân loại bằng rủi ro, không chỉ tên thư mục

Một cấu hình “bỏ mọi thứ trong `legacy/**`” có thể nhanh hơn, nhưng code legacy vẫn có thể xử lý giao dịch thật. Tên folder không chứng minh module không có rủi ro.

Nếu cần chia phạm vi, xác định rõ **entry point, sink, artifact phát hành và mức ảnh hưởng** rồi quy định nơi nào phải full scan.

## 14. Partial result: giữ findings, nhưng không được coi complete

Một analyzer có thể phát hiện 12 finding trước khi bị dừng. Chúng có giá trị để review; không nên tự xóa vì quá trình sau đó timeout. Nhưng cũng không được đổi trạng thái thành PASS.

Ví dụ:

```text
Analyzer: taint-check
Target modules: api, gateway, billing
Finished: api
Partially processed: gateway
Not started: billing

Raw findings before stop: 12
Stop reason: WALL_TIMEOUT
Final analysis status: INCOMPLETE
Findings retained: 12, labeled PARTIAL_RUN
```

Một dashboard tốt hiển thị **cả 12 finding và lý do incomplete**. Nếu một finding là critical, CI có thể đánh dấu `FINDINGS_PRESENT + INCOMPLETE`; người xử lý vẫn có thể sửa ngay lỗi thấy được trong khi đội tooling sửa scan.

### 14.1. Report được ghi dở có thể không parse được

Nếu analyzer đang tạo JSON/SARIF và bị kill giữa chừng, tệp có thể không hợp lệ. Khi đó:

- Không được chuyển tệp lỗi thành `results: []`.
- Lưu log và trạng thái lỗi để điều tra.
- Dùng cơ chế ghi file tạm rồi **rename/commit artifact sau khi hoàn tất** nếu converter hỗ trợ.
- Chỉ upload như report hoàn chỉnh sau khi validate.
- Nếu có partial results đã được flush đáng tin, lưu riêng kèm nhãn **PARTIAL**, không đổi thành report chính thức.

**Tính hợp lệ của JSON/SARIF không chứng minh scan complete**; nhưng tính không hợp lệ là tín hiệu rõ ràng phải xử lý trước khi sử dụng làm bằng chứng.

## 15. Mô hình trạng thái cho từng đơn vị và rule

Để kiểm tra độ bao phủ, định nghĩa:

- `E`: tập **đơn vị bắt buộc** theo policy, ví dụ `(module, sourceSet, classOrFile, ruleId)`.
- `A`: tập đơn vị **được chứng minh đã xử lý thành công**.
- `U=E\setminus A`: tập đơn vị chưa có kết quả đầy đủ.

Điều kiện hoàn tất là:

\[
U=\varnothing.
\]

Với `|E|>0`, coverage thực thi:

\[
C_{\mathrm{execution}}=
\frac{|E\cap A|}{|E|}\times100\%.
\]

**Mẫu số phải đến từ inventory độc lập** với bộ lọc của analyzer, nếu không một module bị exclude hoàn toàn có thể khiến tool báo “100% trong phần nó nhìn thấy”.

### 15.1. Ví dụ định lượng

Một policy yêu cầu 180 cặp `(class, rule)` được kiểm tra:

```text
Expected required pairs:      180
Successfully analyzed:        150
Timed out:                     18
Skipped unexpectedly:          12

Reported findings:             0
Completion coverage:        83.33%
Gate:                   INCOMPLETE
```

Phép tính:

\[
C_{\mathrm{execution}}=\frac{150}{180}\times100\%\approx83{,}33\%.
\]

Không được gọi bộ 180 cặp này sạch chỉ vì **150 cặp có kết quả không tìm thấy finding**.

### 15.2. File được parse chưa có nghĩa mọi rule đã hoàn tất

Giả sử `AuthFilter.java` đã parse thành công và chạy 5 rule, nhưng rule taint thứ 6 timeout. Nếu chỉ đếm file đã parse, file đó sẽ bị tính **hoàn tất giả**.

Nên giữ trạng thái cho từng:

```text
(artifact/build, module, sourceSet, classOrFile, ruleId)
```

Với phân tích interprocedural, còn cần ghi tiền đề như **entry point/call graph scope, classpath và summary completeness**, vì trạng thái của một rule có thể phụ thuộc nhiều file.

## 16. Một manifest đáng tin cần có những trường nào?

Ví dụ JSON minh họa cho báo cáo vận hành:

```json
{
  "commit": "example-commit-123",
  "buildId": "ci-2048",
  "analyzer": {
    "name": "ExampleJavaTaint",
    "version": "1.2.0",
    "rulesetHash": "example-hash"
  },
  "scope": {
    "requiredUnits": 180,
    "approvedExclusions": 0,
    "successfullyAnalyzedUnits": 150,
    "unexpectedlySkippedUnits": 12,
    "timedOutUnits": 18
  },
  "resources": {
    "wallTimeSeconds": 900,
    "peakResidentMemoryMiB": 6180
  },
  "analysisStatus": "INCOMPLETE",
  "findings": [],
  "reportStatus": "PARTIAL"
}
```

Đây là **schema minh họa do nhóm tự định nghĩa**, không phải file SARIF hay JSON schema chuẩn của một công cụ cụ thể.

Một manifest thực tế nên ghi thêm:

- Tool invocation/config hash và exit code với diễn giải đúng tool.
- Classpath, JDK/compiler target, environment/container limit.
- Tập file/class/rule đã xử lý hoặc định danh truy hồi đến danh sách chi tiết.
- Dấu thời gian bắt đầu, kết thúc, cancellation reason.
- Lỗi parse, unresolved dependencies, timeout/OOM.
- Partial report path/checksum và trạng thái upload.
- Expected inventory cùng policy exceptions.
- Số finding raw, suppressed, baseline, new và unaccepted.

Nếu process bị kill đến mức không kịp ghi manifest, **orchestrator/CI wrapper** phải ghi `INCOMPLETE` dựa trên chính sự vắng mặt của một dấu xác nhận hoàn tất hợp lệ.

## 17. Cách thiết kế “completion marker” tránh báo cáo xanh giả

Một kỹ thuật vận hành là chỉ công nhận kết quả khi mọi điều kiện hoàn tất được xác minh. Ví dụ:

```text
run-2026-12-14/
  analyzer.log
  findings.partial.json
  manifest.partial.json
  findings.final.sarif
  manifest.final.json
```

Đây là **sơ đồ tên artifact minh họa**, không phải đề nghị tự tạo các file ngoài phạm vi của bài học này.

Quy ước:

1. Khi bắt đầu, trạng thái là `RUNNING` và **không có marker COMPLETE**.
2. Analyzer có thể ghi log và partial findings.
3. Khi kết thúc, validator kiểm tra schema, số đơn vị, rule status và provenance.
4. Chỉ khi tất cả đạt mới tạo record `COMPLETE` hoặc final manifest được xác nhận.
5. Nếu process chết, timeout hoặc CI bị hủy, final marker **không tồn tại**, gate là `INCOMPLETE`.
6. Không dựa vào một file `report.sarif` tồn tại để suy ra đã hoàn tất.

### 17.1. Atomic write giải quyết một phần, không phải toàn bộ

Ghi ra file tạm rồi đổi tên sau khi validate có thể giúp consumer tránh đọc file bị cắt. Nhưng nếu analyzer **đã bỏ qua module** từ đầu, report vẫn có thể hợp lệ và được đổi tên.

Vì vậy, **tính toàn vẹn file** và **tính đầy đủ phân tích** phải kiểm tra riêng.

## 18. Java `ProcessBuilder`: quản lý analyzer process có timeout

Đôi khi ứng dụng nội bộ phải gọi một analyzer CLI như một **child process**. Java hỗ trợ `ProcessBuilder` và `Process.waitFor(timeout, unit)` để giới hạn thời gian chờ.

Ví dụ Java 17 dưới đây dùng command dạng `List<String>`, redirect stdout/stderr ra log để tránh trường hợp child bị block vì output pipe không được đọc. Nó phân biệt **process đã kết thúc** với **scan đã PASS**.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class AnalyzerProcessRunner {
    private AnalyzerProcessRunner() {}

    public enum Outcome {
        EXITED,
        TIMED_OUT
    }

    public record ProcessOutcome(
            Outcome outcome,
            Integer exitCode,
            long elapsedMillis,
            Path logFile) {
    }

    public static ProcessOutcome run(
            List<String> command,
            Path workingDirectory,
            Path logFile,
            Duration budget)
            throws IOException, InterruptedException {

        if (command.isEmpty()) {
            throw new IllegalArgumentException("Empty command");
        }
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        Path parent = logFile.toAbsolutePath().getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.directory(workingDirectory.toFile());
        builder.redirectErrorStream(true);
        builder.redirectOutput(ProcessBuilder.Redirect.to(logFile.toFile()));

        long started = System.nanoTime();
        Process process = builder.start();

        try {
            boolean exited = process.waitFor(
                    budget.toMillis(), TimeUnit.MILLISECONDS);

            if (!exited) {
                process.destroy(); // Yêu cầu dừng một cách tương đối êm.
                if (!process.waitFor(3, TimeUnit.SECONDS)) {
                    process.destroyForcibly();
                    process.waitFor(); // Reap child process.
                }
                return new ProcessOutcome(
                        Outcome.TIMED_OUT,
                        null,
                        TimeUnit.NANOSECONDS.toMillis(
                                System.nanoTime() - started),
                        logFile);
            }

            return new ProcessOutcome(
                    Outcome.EXITED,
                    process.exitValue(),
                    TimeUnit.NANOSECONDS.toMillis(
                            System.nanoTime() - started),
                    logFile);
        } catch (InterruptedException interrupted) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}
```

**Điểm học quan trọng:**

- `waitFor(timeout, unit)` trả `false` nếu child **chưa kết thúc** trong khoảng chờ; không tự dừng child.
- `destroy()` yêu cầu dừng process; nếu không kết thúc trong grace period, `destroyForcibly()` là cơ chế mạnh hơn.
- `redirectErrorStream(true)` kết hợp `redirectOutput` tránh nghẽn khi không có thread tiêu thụ output pipe.
- `System.nanoTime()` phù hợp để đo **elapsed time** trong một process, không phải đồng hồ lịch.
- Nếu caller thread bị interrupt, ví dụ dọn child, **khôi phục interrupt flag** và truyền tình huống đó cho caller quyết định.
- `Outcome.EXITED` chỉ nghĩa child đã kết thúc, **không phải PASS**; exit code và report cần được giải nghĩa theo analyzer.

### 18.1. Giới hạn của ví dụ

Đây là **mẫu minh họa kiểm soát một process**, không phải hệ thống supervision production hoàn chỉnh:

- Nếu child tạo **nhiều descendant process**, gọi `destroy()` trên một process không bảo đảm mọi descendant bị dừng.
- Lỗi I/O có thể xảy ra trước khi process được tạo hoặc trong quá trình viết log.
- Khi JVM runner bị kill đột ngột, cleanup Java không chắc được gọi.
- Cần chính sách retention/redaction cho log có thông tin nhạy cảm.
- Nếu `Duration` quá nhỏ hoặc vượt phạm vi biểu diễn, cần validate chính sách budget mạnh hơn.
- Một số analyzer có cơ chế graceful shutdown riêng nên ưu tiên protocol ấy nếu có.

Một hệ thống CI thực tế nên dựa thêm vào **process group, container/job supervision và cơ chế cancellation của nền tảng**.

## 19. Không map mọi exit code thành PASS/FAIL theo một công thức

Các công cụ Java khác nhau có quy ước exit code khác nhau. Ví dụ:

- Một CLI có thể trả nonzero **khi tìm thấy finding vượt ngưỡng**.
- Một CLI khác trả zero dù có finding và chỉ ghi vào report.
- Compiler trả nonzero khi lỗi biên dịch.
- Một plugin có thể ném exception hoặc đánh dấu build failed vì policy.
- OS/container có thể chấm dứt process mà wrapper không nhận được mã exit thông thường.

Vì vậy, mapper phải biết **tool/version/config** và diễn giải riêng:

```text
processExit = 0
    does NOT automatically imply COMPLETE
    does NOT automatically imply no findings

processExit != 0
    could be FINDINGS_OVER_POLICY
    or INTERNAL_ERROR
    or OOM / KILLED / TIMEOUT
    or MISCONFIGURATION
```

### 19.1. Quy tắc tối thiểu

Một kết luận PASS nên đòi:

1. Process kết thúc hợp lệ hoặc cache đáng tin.
2. Report được tạo và parse/schema hợp lệ.
3. Analyzer/rule config/commit/artifact khớp.
4. Phạm vi bắt buộc được phân tích đủ.
5. Lỗi parse, unresolved dependency, OOM, timeout không ảnh hưởng rule bắt buộc.
6. Finding, baseline và suppression được áp theo policy.

Nếu thiếu một trong các điều kiện bắt buộc, trạng thái **INCOMPLETE hoặc FAIL có giải thích**, không tự đổi sang clean.

## 20. Gradle: điều chỉnh worker và JVM memory có kiểm soát

Với dự án Java dùng Gradle, có thể cấu hình tài nguyên của **Gradle daemon** trong `gradle.properties`:

```properties
# Ví dụ tham khảo, cần điều chỉnh theo runner thực tế.
org.gradle.jvmargs=-Xmx3g -XX:MaxMetaspaceSize=512m
org.gradle.workers.max=2
```

Hoặc điều chỉnh concurrency cho một lần chạy:

```bash
./gradlew --no-daemon --max-workers=2 check
```

**Những giới hạn trên không mặc định áp dụng cho mọi JVM do plugin phân tích tự fork.** Có plugin chạy trong Gradle daemon, có plugin khởi tạo worker JVM, có plugin gọi executable riêng. Cần kiểm tra kiến trúc của plugin và cấu hình heap **của process thực sự thực thi analyzer**.

### 20.1. Tình huống kiểm tra

Giả sử Gradle daemon dùng heap `3 GiB` và plugin PMD hoặc SpotBugs tạo worker riêng. Nếu worker bị OOM, tăng `org.gradle.jvmargs` chưa chắc sửa được, vì memory cap của **worker JVM** mới là nút thắt.

Hãy xác minh:

- Task nào có `NO-SOURCE`, `SKIPPED`, `FAILED` hay `FROM-CACHE`.
- Analyzer nằm trong daemon hay forked process.
- Tập module và source set có đúng không.
- Heap/RSS, GC của **đúng process**.
- Giới hạn container có đủ cho tổng process đồng thời không.
- Report và manifest có hoàn tất sau khi task chạy không.

### 20.2. Cache và `UP-TO-DATE`

Task `UP-TO-DATE` hoặc `FROM-CACHE` không tự là lỗi. Nhưng chỉ được chấp nhận nếu cache key và metadata đảm bảo kết quả **cùng tool/ruleset, classpath, source/bytecode, Java version và các input cấu hình quan trọng**.

Nếu đổi rule taint hoặc method summary mà cache vẫn trả report cũ, việc “scan rất nhanh” có thể thực ra là **không chạy phép kiểm tra mới**. Cần audit cache invalidation trước khi coi kết quả tái sử dụng là hợp lệ.

## 21. Maven: phân biệt JVM của Maven và plugin analyzer

Với Maven, có thể điều chỉnh JVM chạy Maven qua môi trường như `MAVEN_OPTS` (cú pháp gán biến khác nhau theo OS/shell):

```bash
# Minh họa trong shell POSIX; phải điều chỉnh cho môi trường.
MAVEN_OPTS="-Xmx3g" mvn -B -ntp verify
```

Điều này **không bảo đảm** các process Java forked bởi plugin được cấp cùng heap. Plugin PMD, SpotBugs hoặc tool khác có thể có tham số riêng cho fork, Java executable, report và task budget.

### 21.1. `verify` không tự động đồng nghĩa mọi analyzer đã chạy

Một project có thể có plugin PMD nhưng chưa gắn vào lifecycle; một module có profile tắt check; một analyzer nặng chỉ chạy trong job release. Do đó cần xem:

- Plugin/goal nào thực sự được gọi.
- Module reactor và profile đang chạy.
- Task/goal có bị skip hoặc không có input không.
- Report nào được tạo, thuộc commit/goal/version nào.
- Lỗi trong analyzer có bị build config che hoặc bỏ qua không.

Nếu `mvn verify` nhanh hơn thường lệ vì analyzer không được kích hoạt, đó không phải thành quả tối ưu thuật toán.

## 22. CI timeout: đặt giới hạn nhưng giữ trạng thái chính xác

Trong một số nền tảng CI, có thể đặt timeout cho **job**. Ví dụ dạng GitHub Actions **minh họa**:

```yaml
name: Java Static Analysis
on:
  pull_request:

jobs:
  analyze:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - uses: actions/checkout@v4
      - name: Build and configured checks
        run: ./gradlew --no-daemon --max-workers=2 check
      - name: Archive reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: analysis-reports
          path: build/reports/
          if-no-files-found: warn
```

Đoạn workflow này **chỉ minh họa ý tưởng giới hạn job và lưu report**; cần kiểm tra project, phiên bản action, vị trí report, quyền truy cập và cách tích hợp analyzer thực tế. `check` chỉ chạy những task mà build đã cấu hình; `timeout-minutes` của job **không thay thế kiểm soát completeness**.

**Đặc biệt:** `if: always()` giúp một số bước artifact tiếp tục trong điều kiện thích hợp, nhưng không phải cam kết job bị kill bởi hard timeout vẫn kịp upload. Khi job hết giờ hoặc bị hủy, uploader có thể chưa được chạy hoặc chưa hoàn tất. Một service CI bên ngoài cần phát hiện **thiếu final report** và ghi `INCOMPLETE`.

### 22.1. Dự phòng thời gian cho báo cáo

Nếu job có 30 phút, đừng dùng toàn bộ 30 phút cho scanner rồi mới xuất report/upload. Ví dụ dự toán:

| Pha | Ngân sách giả định |
|---|---:|
| Checkout, dependencies | 3 phút |
| Compile/test bắt buộc | 6 phút |
| Static analysis | 16 phút |
| Validate/export/upload | 3 phút |
| Dự phòng | 2 phút |
| **Tổng** | **30 phút** |

Đây là **số liệu dự toán**, phải điều chỉnh từ p90/p95 wall time và biến động theo runner. Ngân sách report không giúp nếu analyzer có kết quả partial và cơ chế cleanup không ghi trạng thái.

## 23. Cancellation khi PR được thay thế hoặc người dùng dừng tác vụ

Một CI có thể hủy scan của commit `C1` khi developer push `C2`. Đó là lựa chọn hợp lý để tránh tốn tài nguyên cho kết quả không còn dùng làm gate. Tuy nhiên, phải giữ quan hệ:

```text
C1 scan -> CANCELLED (superseded by C2)
C2 scan -> RUNNING / COMPLETE / ...
```

Không được dùng report partial của `C1` để chứng nhận `C2` sạch. Không được suy rằng “scan C1 bị hủy là PASS vì không cần nữa”; nó đơn giản **không còn là kết quả phục vụ quyết định đối với C2**.

### 23.1. Cần lan truyền cancellation đúng

Khi orchestrator hủy task:

1. Ghi **lý do** và commit/build ID.
2. Gửi yêu cầu dừng có kiểm soát khi có hỗ trợ.
3. Dừng child process và descendants trong phạm vi có thể.
4. Đóng hoặc đánh dấu report partial.
5. Release runner/lock/temp resource.
6. Không publish completion marker giả.
7. Đảm bảo job mới chạy trên source/artifact của commit mới.

Nếu tác vụ đang ghi findings, trạng thái cancellation cần tồn tại **bên ngoài chính process có thể bị kill**.

## 24. Tối ưu phạm vi mà không bỏ sót vùng nguy hiểm

Thay vì loại bỏ cả module, có thể chia công việc theo mục tiêu:

| Phương án | Lợi ích | Điều kiện an toàn |
|---|---|---|
| Chia scan theo module | Tách được lỗi và giới hạn tài nguyên | Mỗi module bắt buộc có run/manifest |
| Chia theo nhóm rule | Dễ định ngân sách riêng | Không bỏ rule critical khi task khác timeout |
| Chạy quick scan ở PR | Phản hồi nhanh | Ghi rõ partial scope; có gate đầy đủ ở thời điểm phù hợp |
| Chạy full scan định kỳ/release | Bao phủ tổng thể | Không được dùng report quá hạn thay cho release policy |
| Cache summaries/IR | Giảm tính lại | Invalidate đúng khi code/dependency/model đổi |
| Ưu tiên entry/sink rủi ro cao | Tập trung ngân sách | Chính sách coverage rõ, không tự coi phần còn lại sạch |
| Giới hạn trace hiển thị | Giảm report/memory | Xác nhận không làm mất **phát hiện**, chỉ giảm trình bày |
| Giảm concurrency | Giảm peak RAM | Đo lại wall time và latency |
| Nâng RAM/CPU runner | Có thể xử lý workload thật | Tránh che memory leak hoặc lỗi thuật toán |

Một pipeline có thể cho phép **PR advisory scan** nhẹ và **release security gate** đầy đủ, nhưng phải gọi đúng tên và điều kiện sử dụng. Không được trình bày một `quick scan` chỉ quét file thay đổi như chứng nhận toàn bộ dependency graph, heap states và security sinks của release.

### 24.1. Phân tích liên phương thức dễ bị sai khi cắt theo file

Nếu source taint nằm trong `web` còn sink ở `persistence`, chạy hai scanner hoàn toàn độc lập không có method summaries hoặc cơ chế cross-module linking có thể **không thấy đường source-to-sink**.

Vì vậy, khi chia module, cần một trong những cách sau tùy tool:

- Sử dụng toàn call graph/IR và phân phối việc xử lý nhưng vẫn giữ kết nối.
- Tạo và dùng method summaries có hợp đồng đầy đủ.
- Dựng tập analysis unit theo **entry points/sinks** chứ không chỉ theo thư mục.
- Chạy một security scan toàn ứng dụng tại gate bắt buộc.

**Việc chia task để tiết kiệm RAM không được âm thầm cắt đứt các phụ thuộc dữ liệu cần thiết để phát hiện bug.**

## 25. Cache, incremental analysis và nguy cơ kết quả lỗi thời

Phân tích tăng dần (*incremental analysis*) cố gắng chỉ tính lại phần bị ảnh hưởng bởi thay đổi. Một cache đáng tin cần biết những yếu tố nào làm result không còn đúng:

- Source/bytecode hash của class và callee liên quan.
- Method signatures, field/annotation/contracts.
- Classpath, dependency version và toolchain.
- Ruleset, rule properties, sanitizer/source/sink model.
- Call graph/entry point config, object/field sensitivity.
- Tool và plugin version.
- Suppression/baseline/config path.
- Generated source và artifact build ID.

### 25.1. Ví dụ lỗi cache do thay đổi sanitizer

```java
static String sanitize(String input) {
    return input; // Không thực sự sanitize.
}
```

Giả sử phiên bản cũ của `sanitize` loại ký tự đặc biệt theo hợp đồng, nhưng version mới chỉ trả lại input. Nếu analyzer dùng **summary cũ** trong cache, nó có thể vẫn coi dữ liệu đến SQL sink là đã được làm sạch và **bỏ sót SQL injection**.

Không nên kết luận analyzer “đã chạy rất nhanh” nghĩa là tối ưu đúng nếu không kiểm tra **dependency invalidation**.

### 25.2. Cache hit cũng phải có provenance

Một run dùng kết quả cache có thể đạt `COMPLETE` **chỉ khi**:

1. Cache key bao gồm những đầu vào cần thiết.
2. Report/summary được tái sử dụng đúng phiên bản.
3. Phạm vi bắt buộc không bị thay đổi.
4. Những module/callee bị ảnh hưởng đã invalidate.
5. Không có lỗi cache corruption hoặc thiếu artifact.
6. Gate đọc đúng report/manifest hiện tại.

Nếu các điều kiện chưa được chứng minh, trạng thái phù hợp là **UNKNOWN/INCOMPLETE**, không mặc định PASS.

## 26. Quy trình điều tra một lần quét chậm hoặc thất bại

Một workflow chẩn đoán có thứ tự:

1. **Xác định hiện tượng:** timeout, OOM, CPU saturation, I/O wait, parser error, process hang hay scheduler cancellation?
2. **Chốt run provenance:** commit, module, analyzer, version, ruleset, classpath, JDK, runner image, RAM/CPU.
3. **Xác minh phạm vi:** số file/class/rule kỳ vọng so với thực tế.
4. **Đo tài nguyên:** elapsed, CPU time, peak RSS, heap/GC, threads, disk/temp/report size.
5. **Xác định pha nóng:** parsing, call graph, points-to, fixpoint, trace serialization hay upload.
6. **Lập giả thuyết:** classpath trùng, rule nặng, số worker quá nhiều, leak retention, input pathological, cache miss.
7. **Thử một thay đổi tại một thời điểm** trên cùng workload và report.
8. **So coverage/finding/precision** trước–sau, không chỉ đo tốc độ.
9. **Đưa cấu hình lên CI** với timeout và bộ nhớ đủ dự phòng.
10. **Theo dõi nhiều lần chạy** để nhận ra regression, không kết luận từ một lần đơn lẻ.

### 26.1. Phân biệt GC thrashing với thuật toán nặng

Nếu CPU bị chi phối bởi GC và heap gần đầy, thay đổi memory hoặc object retention có thể hiệu quả. Nếu heap ổn nhưng một rule tiêu thụ CPU vì rất nhiều context, cần xem algorithmic sensitivity hoặc phân chia unit.

**Không tăng heap trước mọi lỗi**: memory tăng có thể làm GC ít hơn nhưng một bug giữ state không giới hạn vẫn có thể chạm trần mới. Phải quan sát profile, không chỉ con số `-Xmx`.

## 27. Benchmark hiệu quả cần giữ tính tương đương

Giả sử muốn so hai cấu hình:

```text
A: 4 workers, heap 4 GiB, timeout 15 phút
B: 2 workers, heap 4 GiB, timeout 20 phút
```

Nếu B hoàn tất và A bị OOM, không thể so chỉ số “A trả report sau 8 phút” với “B sau 17 phút” rồi nói A nhanh hơn. **A chưa hoàn tất**.

Một benchmark đáng tin cần:

- Cùng commit/source/bytecode và classpath.
- Cùng ruleset, entry points, source/sink/contract model.
- Cùng phạm vi bắt buộc hoặc ghi rõ khác biệt.
- Cùng giới hạn môi trường hoặc kiểm soát thông số thay đổi.
- Đo wall time, CPU time, peak RSS, GC, I/O, report size.
- So findings/trace và coverage.
- Nhiều lần chạy để đo biến thiên warm cache, cold cache và jitter.
- Ghi số lần timeout/OOM/skip.

### 27.1. Số liệu minh họa

| Cấu hình | P95 wall time | Peak RSS | Completion | Findings |
|---|---:|---:|---|---:|
| A | Không xác định do timeout | 7,6 GiB | 75% | 11 partial |
| B | 18 phút | 5,3 GiB | 100% | 15 |
| C | 12 phút | 6,2 GiB | 100% | 15 |

Nếu A không đạt coverage bắt buộc, nó **không phải ứng viên ngang hàng** dù số phút đến khi bị dừng thấp. B và C có thể so thêm CPU cost, chi phí runner và độ ổn định.

## 28. Bảng trạng thái và chính sách retry

Retry có thể giúp khi lỗi do **tài nguyên nhất thời**, nhưng không phải giải pháp vạn năng.

| Lý do dừng | Có thể thử lại? | Điều kiện quan trọng |
|---|---|---|
| Runner bị preempted | Có, trên cùng commit hoặc job thay thế | Không lấy partial làm PASS |
| Timeout do tải CI cao | Có thể, với giới hạn/runner phù hợp | Phải đo và ghi nguyên nhân |
| OOM do concurrency | Có thể giảm worker hoặc tăng RAM rồi retry | Không che leak hoặc rule bị bỏ |
| Parser không hỗ trợ Java syntax | Retry nguyên trạng thường vô ích | Cần nâng tool/sửa compatibility |
| Classpath thiếu | Retry sau khi sửa input/config | Không coi missing callee là safe |
| Tác vụ bị hủy vì commit mới | Chạy lại trên **commit mới** | Không publish report commit cũ |
| Rule phân tích quá sâu | Cần tối ưu/model riêng hoặc tăng budget | So lại precision/recall/completeness |

### 28.1. Giới hạn số retry

Không nên lặp vô hạn một rule nặng với cùng input và cùng memory cap. Một chính sách có thể quy định:

1. Retry tối đa một số lần được duyệt.
2. Ghi mỗi attempt với run ID và nguyên nhân.
3. Có backoff khi lỗi do hạ tầng.
4. Không ghi đè report hoàn chỉnh bởi partial report của attempt mới.
5. Nếu vẫn chưa đủ, gate `INCOMPLETE` và tạo incident/tooling work item.

Không phải mọi analyzer hỗ trợ **resume từ checkpoint**. Nếu tool không có khả năng đó, “retry” thường là **chạy lại từ đầu** hoặc tính lại theo cache, và phải ghi rõ chi phí.

## 29. Ranh giới với kết quả phân tích trừu tượng bảo thủ

Một số hệ thống có thể tiếp tục an toàn khi thiếu thông tin bằng cách **mở rộng tập trạng thái khả dĩ**. Ví dụ không biết kết quả callee, phân tích nullness có thể gán `MAYBE_NULL` thay vì `NON_NULL`.

Cách làm bảo thủ này có thể **tăng false positive** nhưng vẫn giúp rule giữ khả năng không bỏ sót một số hành vi, **nếu mô hình và lập luận soundness phù hợp**.

Tuy nhiên, “không đủ thời gian nên trả `NON_NULL` để giảm cảnh báo” là một **giả định lạc quan** có thể bỏ sót NPE. Phân biệt:

- **Fallback bảo thủ có quy tắc:** còn có thể đưa ra kết quả sound theo tiền đề và phạm vi của nó.
- **Partial/cutoff không có bảo đảm:** không thể tuyên bố rule hoàn tất.
- **Heuristic detector:** ưu tiên độ hữu dụng, có thể chấp nhận FP/FN; cần đo trên bộ mẫu nhãn.

**Không có quy tắc rằng mọi timeout đều làm output sai.** Một số finding đã báo trước timeout có thể là lỗi thật. Nhưng chính sách không được suy từ đó rằng **những chỗ chưa kiểm tra đều không có lỗi**.

## 30. Phân loại rủi ro theo vùng mã và rule

Khi ngân sách tài nguyên thực sự có giới hạn, nên lập **ma trận ưu tiên**:

| Vùng/rule | Rủi ro nếu chưa quét | Đề xuất quản trị |
|---|---|---|
| Authentication/authorization | Bỏ sót kiểm soát truy cập | Ưu tiên hoàn tất; yêu cầu gate hoặc review bù |
| Taint tới SQL/command/path sink | Bỏ sót injection | Giữ scope source-to-sink, timeout là incomplete |
| Resource/lock ở core services | Leak/deadlock trên đường hiếm | Chạy rule phù hợp với exceptional flow |
| Code xử lý tiền/giao dịch | Sai trạng thái, mất dữ liệu | Coverage và integration test riêng |
| Style/formatting | Chi phí bảo trì, không nhất thiết runtime bug | Có thể chạy nhanh hơn hoặc theo lịch riêng |
| Generated code | Có thể vẫn chạy production | Chính sách phân biệt style với security |
| Test fixtures | Một số rule production không cần | Không tự exclude toàn bộ test nếu rule yêu cầu |
| Legacy production | Vẫn nhận traffic | Không bỏ chỉ vì “legacy” |

Nếu một rule critical không thể chạy dưới giới hạn hiện tại, giải pháp nên là **tăng ngân sách, tách task hợp lệ, cải thiện model, dùng tool thay thế hoặc review bù** theo policy, không âm thầm ghi `0 critical findings`.

## 31. Quality gate: thời gian, bộ nhớ và finding là ba trục độc lập

Một gate cần kiểm tra cả **tính hoàn tất**, **kết quả vi phạm** và **trạng thái vận hành**.

```text
[Commit + policy + expected inventory]
                  |
                  v
    [Analyzer started with correct inputs?]
             /                \
           no                 yes
           |                   |
      INCOMPLETE       [Stopped or errored?]
                         /         \
                       yes         no
                        |           |
                   INCOMPLETE   [Coverage full?]
                                  /      \
                                 no      yes
                                 |        |
                             INCOMPLETE [Findings]
                                         |
                                Policy violation?
                                   /        \
                                  yes       no
                                   |         |
                                  FAIL      PASS
```

Nếu một run vừa tìm lỗi critical vừa timeout, báo cáo nên lưu:

```text
analysisComplete: false
findingsPresent: true
criticalFindings: 1
stopReason: TIMEOUT
gate: INCOMPLETE_WITH_FINDINGS
```

**Không để trạng thái incomplete xóa finding đã thấy** hoặc biến thành PASS. Một số hệ thống có thể dùng label `FAIL_AND_INCOMPLETE`; tên không quan trọng bằng việc giữ đủ bằng chứng.

### 31.1. Giả mã gate

```text
function evaluate(run, report, inventory, policy):
    if not run.started:
        return INCOMPLETE("Analyzer not started")

    if not report.isValidOrCurrent:
        return INCOMPLETE("Missing, invalid or stale report")

    if not sameCommitRulesetClasspathAndArtifact(run, report):
        return INCOMPLETE("Run provenance mismatch")

    if run.stopReason in [TIMEOUT, OUT_OF_MEMORY, CANCELLED, ERROR]:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    expected = inventory.requiredUnitsAndRules()
    analyzed = report.successfullyCompletedUnits()

    if expected unexpectedly empty:
        return INCOMPLETE("Empty expected scope")

    if expected minus analyzed not empty:
        return INCOMPLETE_WITH_FINDINGS_IF_ANY(run.findings)

    if report.hasUnacceptedFindingsExceedingPolicy:
        return FAIL("Policy findings present")

    return PASS("Complete for declared scope and rules")
```

Đây là **giả mã kiến trúc**, không phải API của Gradle, Maven, SpotBugs, PMD hay một nền tảng CI cụ thể.

## 32. Tình huống tổng hợp: cùng số cảnh báo nhưng trạng thái rất khác

Một hệ thống có ba module production:

```text
api       80 Java classes
gateway   40 Java classes
billing   30 Java classes
-------------------------
total    150 Java classes
```

Giả sử rule taint bắt buộc áp dụng theo policy cho tất cả 150 class, hoặc các analysis unit tương ứng.

### 32.1. Lần A — hoàn tất dưới ngân sách

```text
Wall time:                    14 phút
Peak memory:                  5,1 GiB
Expected units:               150
Completed units:              150
Findings:                       0
Exit/report status:        COMPLETE
Gate:                         PASS
```

Phát biểu đúng: không có finding thuộc ruleset vượt policy **trong mô hình và phạm vi được xác minh**. Không chứng minh mọi lỗ hổng tiềm ẩn đều không tồn tại.

### 32.2. Lần B — hết thời gian trong gateway

```text
Wall time:                    16 phút (limit)
Peak memory:                  4,7 GiB
Completed units:               95
Timed out/remaining units:     55
Reported findings:             0
Analysis status:          TIMED_OUT / PARTIAL
Gate:                   INCOMPLETE
```

Nếu dashboard chỉ hiển thị `0 findings`, có nguy cơ **che mất việc 55 đơn vị chưa được kiểm tra xong**.

### 32.3. Lần C — hết RAM nhưng giữ được một finding

```text
Wall time:                    10 phút
Peak memory:                  vượt container limit
Completed units:               70
Reported findings:              1 critical
Analyzer termination:      OUT_OF_MEMORY
Gate:           INCOMPLETE + FINDINGS_PRESENT
```

Finding critical cần được triage ngay. Đồng thời phải xử lý memory issue và quét lại phần còn thiếu. Không được coi `1 critical` là “toàn bộ kết quả” hoặc dùng việc tìm được lỗi làm bằng chứng scan đã hoàn tất.

### 32.4. Lần D — tăng tốc bằng tắt rule

```text
Wall time:                     3 phút
All files parsed:             yes
Required taint rule:      DISABLED
Reported findings:             0
Gate for required taint: INCOMPLETE
```

Đây không phải thành công tối ưu về **phân tích taint**. Compiler/parser nhanh hơn không chứng minh rule bắt buộc đã chạy.

### 32.5. Bài học

Bốn run có thể cùng hiện “số lỗi rất thấp”, nhưng chỉ A đạt đầy đủ điều kiện trong ví dụ. B thiếu thời gian, C thiếu RAM, D thiếu rule. Một hệ thống báo cáo tốt phải **phân loại đúng nguyên nhân** để người dùng chọn hành động thích hợp.

## 33. Bài tập tự kiểm tra

### Bài 1 — Phân biệt loại thời gian

Một analyzer có wall-clock 10 phút và tổng CPU time 25 phút. Có phải hệ thống đo sai không? Vì sao?

### Bài 2 — JVM heap và container memory

Runner giới hạn 8 GiB; Gradle daemon và hai worker analyzer mỗi process đặt `-Xmx3g`. Nguy cơ gì xảy ra? Vì sao không chỉ cộng heap rồi kết luận đủ RAM?

### Bài 3 — Budget có dự phòng

CI job 30 phút, compile thường 6 phút, export/upload/gate 4 phút. Một người đặt timeout analyzer 30 phút. Thiết kế này có vấn đề gì? Nêu cách đặt budget hợp lý hơn.

### Bài 4 — Hiểu `waitFor`

Trong Java `Process.waitFor(5, TimeUnit.MINUTES)` trả `false`. Child process đã tự dừng chưa? Code gọi cần làm gì tiếp?

### Bài 5 — Out-of-memory

Một tool bị kill bởi container; report còn 0 finding. Trạng thái cần ghi là gì? Cần thu thập thông tin nào để phân biệt heap OOM với container OOM?

### Bài 6 — Path explosion

Với 15 điều kiện boolean độc lập, số tổ hợp nhánh lý thuyết tối đa là bao nhiêu nếu liệt kê mọi tổ hợp? Điều đó có chứng minh analyzer thực sự duyệt số đường ấy không?

### Bài 7 — Widening và timeout

Vì sao widening có thể giúp hội tụ? Nó khác dừng toàn bộ phân tích sau 10.000 vòng lặp thế nào?

### Bài 8 — Interprocedural depth

Một source HTTP đi qua năm helper đến SQL sink. Một rule cắt call depth ở ba nhưng không có summary cho phần còn lại. Điều gì có thể xảy ra?

### Bài 9 — Coverage

Policy yêu cầu 200 `(file, rule)` units; 170 hoàn tất, 20 timeout và 10 bị skip. Tính coverage và quyết định gate khi report 0 finding.

### Bài 10 — Partial findings

Analyzer phát hiện ba resource leak trước khi timeout. Có nên xóa ba finding vì run incomplete không? Có nên cho gate PASS không?

### Bài 11 — Worker concurrency

Đo thực nghiệm: 1 worker chạy 22 phút, peak 3 GiB; 2 worker chạy 14 phút, peak 5 GiB; 4 worker chạy 11 phút, peak 9 GiB nhưng runner chỉ có 8 GiB. Cấu hình nào hợp lý hơn và cần kiểm tra thêm gì?

### Bài 12 — Gradle daemon và forked analyzer

Bạn tăng `org.gradle.jvmargs` nhưng plugin analyzer vẫn OOM. Vì sao? Cần xác minh process nào chịu memory limit?

### Bài 13 — Incremental cache

Một sanitizer summary đã thay đổi nhưng cache vẫn giữ kết quả cũ. Điều đó có thể tạo false negative kiểu gì? Những input nào phải khiến cache invalidate?

### Bài 14 — Task cancellation

CI hủy scan commit C1 vì có commit C2. Có thể dùng report partial của C1 để quyết định gate C2 không? Vì sao?

### Bài 15 — Report hợp lệ nhưng scan thiếu

Tệp SARIF chứa `results: []` và parse/schema đều hợp lệ, nhưng analyzer bỏ qua module `gateway`. Có thể coi PASS không? Thiếu kiểm tra nào?

### Bài 16 — Phân loại rủi ro

Một nhóm đề nghị tắt toàn bộ rule SQL taint vì vượt timeout, chỉ giữ style rules để CI xanh. Đề xuất xử lý ít rủi ro hơn.

### Bài 17 — Retry

Một rule liên tục OOM trên cùng input sau ba lần retry. Vì sao retry tiếp với cùng cấu hình ít có ích? Nêu các hướng chẩn đoán khác.

### Bài 18 — Giữ hai chiều trạng thái

Một run bị timeout nhưng đã phát hiện hai finding critical. Báo cáo gate nên giữ những thông tin nào?

### Gợi ý đáp án

- **Bài 1:** Không nhất thiết sai; nhiều worker chạy song song làm tổng CPU time lớn hơn wall-clock.
- **Bài 2:** Tổng heap target có thể là 9 GiB, chưa tính metaspace/native/stacks và process khác, vượt 8 GiB. Cần giảm concurrency/heap hoặc tăng runner, đo peak RSS thực.
- **Bài 3:** Không có thời gian cho compile/report/upload; cần chia job budget, ví dụ analyzer ≤17–18 phút với dự phòng, tùy số liệu thực.
- **Bài 4:** Chưa. `false` chỉ nói child còn chạy khi hết thời gian chờ. Cần yêu cầu dừng, chờ grace period, buộc dừng khi cần, ghi `TIMED_OUT` và dọn tài nguyên.
- **Bài 5:** `INCOMPLETE / OUT_OF_MEMORY`, không phải clean. Xem OOME/GC logs, peak heap/RSS, cgroup/OS kill event, worker count và memory limit.
- **Bài 6:** `2^15 = 32768` tổ hợp; analyzer có thể join state, prune path hoặc dùng summary, không nhất thiết liệt kê cả.
- **Bài 7:** Widening thúc đẩy hội tụ trên abstract domain thích hợp, có thể giảm precision. Dừng cứng trước fixpoint không tự tạo bảo đảm completion/soundness.
- **Bài 8:** Có thể bỏ sót source-to-sink flow nếu phần bị cắt bị coi an toàn hoặc không được tiếp tục phân tích; phải dùng summary bảo thủ, nâng giới hạn hoặc đánh dấu unknown.
- **Bài 9:** `170/200=85%`, gate `INCOMPLETE` vì 30 units bắt buộc chưa hoàn tất.
- **Bài 10:** Không xóa; giữ findings và đánh dấu partial. Gate không PASS vì còn phạm vi chưa kiểm tra.
- **Bài 11:** 2 worker có vẻ hợp lý hơn nếu hoàn tất ổn định dưới 8 GiB; cần đo nhiều run, non-heap/process khác, p95 time, quality và GC.
- **Bài 12:** Analyzer có thể chạy trong worker JVM riêng; `org.gradle.jvmargs` tác động daemon, không bảo đảm đổi heap worker. Xem task/plugin và process thực.
- **Bài 13:** Analyzer có thể vẫn coi input an toàn khi sanitizer không còn làm sạch, bỏ sót taint. Invalidate khi source/bytecode, callee, rule, summary, classpath, tool/version hoặc config liên quan đổi.
- **Bài 14:** Không. C1 khác commit/artifact; report đã bị hủy là partial. C2 cần run/bằng chứng gắn đúng C2.
- **Bài 15:** Không. JSON/SARIF hợp lệ khác phân tích hoàn tất. Cần expected inventory đối chiếu analyzed units/rules và module scope.
- **Bài 16:** Chia rule/module hợp lệ, cải thiện model/cache, tăng budget/runner, giảm concurrency hoặc chạy gate bảo mật riêng; timeout phải hiện incomplete, không tự tắt rule critical.
- **Bài 17:** Nguyên nhân cố định khó tự hết. Xem memory profile, worker count, classpath, rule/path explosion, leak retention, heap vs container và model/sensitivity.
- **Bài 18:** Giữ `analysisComplete=false`, `stopReason=TIMEOUT`, `criticalFindings=2`, danh sách units còn thiếu và trạng thái `INCOMPLETE_WITH_FINDINGS`.

## 34. Checklist vận hành và tối ưu

- [ ] Có ngân sách riêng cho **compile, analyzer, report/export, upload và dự phòng**.
- [ ] Biết timeout áp cho **CI job, process, module hay rule**, không nhầm lẫn.
- [ ] Phân biệt wall-clock, CPU, heap, RSS, native memory, GC và I/O bottleneck.
- [ ] Đã đo peak tài nguyên của **mọi process đồng thời**, không chỉ JVM chính.
- [ ] Giới hạn `-Xmx` để dư non-heap, container overhead và các worker khác.
- [ ] Có chiến lược khi process bị `TIMED_OUT`, `OUT_OF_MEMORY`, `CANCELLED` hoặc `FAILED`.
- [ ] Không coi exit code 0, `results: []` hoặc report file tồn tại là bằng chứng COMPLETE.
- [ ] Có expected inventory độc lập ở mức **module/file/class/rule** phù hợp policy.
- [ ] Manifest ghi **completed, skipped, timed out, errored** và source/bytecode provenance.
- [ ] Findings tìm trước khi dừng được **giữ lại cùng trạng thái partial**, không tự xóa.
- [ ] Giới hạn path/context/heap/call depth được đánh giá về **false positive/false negative**, không chỉ tốc độ.
- [ ] Không cắt mất source-to-sink/callee khi chia task liên phương thức.
- [ ] Đã kiểm tra cache invalidation khi source, classpath, contract, rule và tool đổi.
- [ ] Nếu dùng `ProcessBuilder`, có timeout, cleanup, stdout/stderr và interrupt handling đúng.
- [ ] Nếu job bị kill đột ngột, orchestrator vẫn nhận diện được **thiếu final completion marker**.
- [ ] Có đối chiếu report trước–sau khi tối ưu: **rule IDs, findings, coverage, trace**.
- [ ] Benchmark có nhiều run và số liệu p95/peak memory trên runner tương đương.
- [ ] Rule bảo mật bắt buộc không bị âm thầm disable/exclude để làm pipeline xanh.
- [ ] CI gate phân biệt **PASS, FAIL, INCOMPLETE** và giữ findings cùng lý do incomplete.
- [ ] Có phương án retry/rollback/điều tra sau khi một giới hạn bị chạm liên tục.

## 35. Tổng kết

**Giới hạn thời gian và bộ nhớ là công cụ kiểm soát vận hành**, không phải cơ chế chứng minh chương trình Java an toàn. Chúng giúp bảo vệ CI runner và cho phép nhóm phân bổ tài nguyên, nhưng cũng có thể dừng phân tích giữa CFG, call graph, data-flow propagation hoặc fixed-point iteration. Khi đó, một report rỗng có thể chỉ phản ánh **chưa kịp kiểm tra** chứ không phải **không có lỗi**.

Tối ưu phân tích tĩnh cần giải quyết đồng thời hai mục tiêu: **chạy đủ nhanh và ổn định**, đồng thời **giữ phạm vi cùng mức bảo đảm theo chính sách**. Điều đó đòi hỏi đo đúng wall time, CPU, heap, RSS, GC; kiểm soát số worker; hiểu cost của path/context/heap sensitivity; quản lý cache và retry; và đặc biệt **không biến cutoff, OOM, cancellation hoặc parser failure thành kết quả sạch**.

Một quy trình đáng tin sẽ đặt ngân sách cho toàn pipeline, lưu **manifest có thể kiểm toán theo unit/rule**, giữ findings của partial run, xác minh report đúng commit/artifact và chỉ công nhận PASS khi mọi nghĩa vụ kiểm tra bắt buộc đã hoàn tất. Nhờ đó việc tối ưu Java static analysis thật sự cải thiện hiệu suất mà **không âm thầm giảm khả năng nhận diện bug, nguy cơ bảo mật hay false negative**.
