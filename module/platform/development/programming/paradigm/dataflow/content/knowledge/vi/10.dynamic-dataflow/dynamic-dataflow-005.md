# Tạo tác vụ và mở rộng đồ thị theo yêu cầu trong Dataflow

Trong một đồ thị dataflow tĩnh, các node và cạnh thường được xác định trước khi chạy. Nhưng nhiều bài toán chỉ biết cần làm những gì **sau khi đã đọc hoặc xử lý một phần dữ liệu**: một tài liệu có bao nhiêu chương, một yêu cầu cần gọi những dịch vụ nào, một thư mục chứa những tệp nào, hoặc một phép tính cần chia thành bao nhiêu nhánh. Khi đó, hệ thống phải có khả năng **tạo tác vụ lúc chạy và mở rộng đồ thị theo nhu cầu** (*dynamic task creation / dynamic graph expansion*).

Bài thuộc chương **Luồng động** của module **DATAFLOW_PROGRAMMING**. Ta sẽ xem cách một node phát hiện công việc con, đăng ký dependency, đưa task mới vào scheduler, ghép kết quả và xác định khi nào toàn bộ công việc đã hoàn tất. Các ví dụ liên hệ với pipeline, fan-out/fan-in, lập lịch, backpressure, xử lý phân tán và Java `CompletableFuture` hoặc Reactive Streams.

## 1. Vì sao cần đồ thị động?

Xét pipeline xử lý một tài liệu. Ban đầu ta chỉ biết có một tài liệu đầu vào; số phần cần phân tích chỉ được phát hiện sau khi đọc mục lục.

~~~mermaid
flowchart TD
    A["Nhận tài liệu"] --> B["Đọc mục lục"]
    B --> C{"Phát hiện các phần"}
    C --> D1["Phân tích phần 1"]
    C --> D2["Phân tích phần 2"]
    C --> D3["Phân tích phần N"]
    D1 --> E["Ghép kết quả"]
    D2 --> E
    D3 --> E
    E --> F["Tạo báo cáo"]
~~~

Trước khi đọc mục lục, hệ thống chưa biết cần tạo bao nhiêu task phân tích. Sau khi có danh sách phần, nó tạo các task con, cho phép chúng chạy độc lập và ghép kết quả khi hoàn tất.

Các ví dụ thực tế khác:

- Một trình biên dịch đọc module rồi phát hiện các module phụ thuộc cần biên dịch.
- Một workflow nhận yêu cầu và tạo các bước phê duyệt tùy theo loại giao dịch.
- Một hệ thống xử lý ảnh chia ảnh lớn thành các tile theo độ phân giải và vùng quan tâm.
- Một crawler phát hiện liên kết mới rồi tạo task tải và phân tích trang tiếp theo.
- Một pipeline ETL đọc manifest, tạo task cho từng partition dữ liệu.
- Một phép tính đệ quy chia bài toán thành các phần nhỏ, rồi kết hợp kết quả.
- Một workflow xử lý sự kiện tạo nhánh mới khi phát hiện loại sự kiện hoặc trạng thái đặc biệt.

Trong các trường hợp này, đồ thị thực thi không thể được mô tả đầy đủ bằng một tập node cố định từ đầu. Một phần đồ thị được tạo ra **trong khi hệ thống đang chạy**.

## 2. Đồ thị tĩnh và đồ thị động

| Khía cạnh | Đồ thị tĩnh | Đồ thị động |
| --- | --- | --- |
| Node và cạnh | Được biết trước khi chạy | Có thể được thêm khi chạy |
| Số task | Thường xác định trước | Phụ thuộc dữ liệu hoặc kết quả trung gian |
| Dependency | Khai báo từ đầu | Có thể được phát hiện hoặc tạo mới |
| Scheduler | Chọn trong tập task đã biết | Phải tiếp nhận task mới và cập nhật trạng thái |
| Completion | Có thể xác định từ DAG ban đầu | Phải biết không còn khả năng sinh thêm task |
| Kiểm soát tải | Giới hạn queue và concurrency của DAG | Cần giới hạn cả việc mở rộng và số task đang chờ |
| Ví dụ | Build các bước cố định | Build thêm module khi phát hiện dependency |

Một hệ thống động vẫn có thể dùng DAG. Khác biệt là **DAG được mở rộng theo từng giai đoạn**, thay vì biết toàn bộ node và edge trước khi thực thi.

Đồ thị động cũng không nhất thiết có chu trình. Nhiều hệ thống tạo task động nhưng vẫn giữ invariant đồ thị có hướng không chu trình (DAG). Nếu bài toán cần lặp hoặc feedback, nên biểu diễn vòng lặp bằng một cấu trúc điều khiển có giới hạn, thay vì vô tình thêm cạnh tạo chu trình vào DAG.

## 3. Những cơ chế mở rộng đồ thị thường gặp

### 3.1. Fan-out: một task tạo nhiều task con

Một task cha nhận input rồi phát danh sách công việc con:

~~~mermaid
flowchart TD
    P["Task cha: đọc manifest"] --> C{"Tạo task con"}
    C --> A["Task A"]
    C --> B["Task B"]
    C --> N["Task N"]
    A --> J["Task ghép"]
    B --> J
    N --> J
~~~

Ví dụ: task `ReadManifest` phát hiện 120 partition. Scheduler tạo 120 task `ProcessPartition`. Các task con có thể chạy song song, nhưng số task chạy cùng lúc cần được giới hạn theo CPU, bộ nhớ, kết nối database và khả năng downstream.

Fan-out có thể tạo:
- **0 task con:** không có việc cần xử lý.
- **1 task con:** chỉ có một phần việc.
- **N task con:** chia dữ liệu hoặc công việc thành nhiều đơn vị.
- **Một tập task có điều kiện:** chỉ tạo các nhánh phù hợp với nội dung đã phát hiện.

### 3.2. Fan-in: chờ các task con để ghép kết quả

Sau khi task con hoàn tất, một task tổng hợp nhận kết quả:

~~~mermaid
flowchart LR
    A["Task A"] --> J["Aggregate"]
    B["Task B"] --> J
    C["Task C"] --> J
    J --> O["Kết quả"]
~~~

Fan-in cần quy định:
- Chờ **tất cả** task con hay chỉ một số task bắt buộc?
- Một task con lỗi thì toàn bộ nhóm lỗi, dùng fallback hay cho phép kết quả một phần?
- Kết quả được ghép theo thứ tự input, thứ tự hoàn thành hay khóa?
- Task con có thể được retry và phát kết quả nhiều lần không?

Fan-out và fan-in thường đi cùng nhau, nhưng chúng là hai quy tắc riêng: tạo các công việc con không tự động bảo đảm có một node tổng hợp chờ đúng tất cả công việc.

### 3.3. Mở rộng đệ quy

Một task con có thể tiếp tục tạo task cháu:

~~~mermaid
flowchart TD
    A["Phân tích node gốc"] --> B["Phát hiện nhánh con"]
    B --> C["Phân tích nhánh 1"]
    B --> D["Phân tích nhánh 2"]
    C --> E["Phát hiện các nhánh sâu hơn"]
    E --> F["Task lá"]
    E --> G["Task lá"]
~~~

Đây là dạng thường gặp trong xử lý cây, dependency graph, chia nhỏ truy vấn hoặc phân tích cấu trúc lồng nhau. Cần xác định điều kiện dừng, giới hạn độ sâu, số node tối đa và cách phát hiện dữ liệu lặp để tránh mở rộng vô hạn.

### 3.4. Tạo task theo điều kiện

Task cha có thể chỉ tạo nhánh phù hợp:

~~~text
if document.requiresOCR:
    spawn(OCRTask(document))

if document.requiresIndex:
    spawn(IndexTask(document))

if document.isSensitive:
    spawn(SecurityReviewTask(document))
~~~

Đây là conditional expansion. Hợp đồng cần quy định khi không có nhánh nào được tạo thì task cha hoàn tất với kết quả gì; và nếu nhiều điều kiện cùng đúng, chúng là các task độc lập hay chỉ chọn một task ưu tiên.

### 3.5. Tạo task theo vòng lặp hoặc retry

Một bước có thể tạo lần thực thi tiếp theo nếu chưa đạt điều kiện:

~~~text
attempt = 1
while not completed:
    result = runTask()
    if result.success:
        completed = true
    else if retryable(result) and attempt < maxAttempts:
        attempt = attempt + 1
    else:
        fail
~~~

Retry là tạo **attempt mới** cho cùng một công việc logic, không nhất thiết là tạo node nghiệp vụ mới. Nên phân biệt `taskId` ổn định với `attemptId` riêng cho mỗi lần chạy để theo dõi, deduplicate và kiểm soát side effect.

## 4. Vòng đời của task động

Một task động thường trải qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Discovered
    Discovered --> Registered: Đăng ký và kiểm tra
    Registered --> Ready: Dependency đã thỏa
    Ready --> Running: Scheduler cấp tài nguyên
    Running --> Succeeded: Hoàn tất
    Running --> Failed: Lỗi
    Running --> Cancelled: Hủy
    Failed --> Ready: Retry được chấp nhận
    Succeeded --> [*]
    Cancelled --> [*]
~~~

Ý nghĩa từng bước:

1. **Discovered:** hệ thống phát hiện công việc từ dữ liệu hoặc kết quả trung gian.
2. **Registered:** task được thêm vào runtime graph với ID, input, dependency và chính sách thực thi.
3. **Ready:** tất cả dependency bắt buộc đã hoàn thành theo điều kiện.
4. **Running:** scheduler cấp worker hoặc tài nguyên.
5. **Succeeded / Failed / Cancelled:** task đi vào trạng thái kết thúc tương ứng.
6. **Retry:** nếu lỗi có thể thử lại, runtime tạo attempt mới hoặc đưa task về trạng thái sẵn sàng theo chính sách.

Một task vừa được phát hiện chưa chắc chạy ngay. Nó có thể chờ dependency, worker, slot concurrency hoặc chỗ trống trong queue.

### 4.1. Task ID và quan hệ cha-con

Nên gắn định danh ổn định cho task:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `taskId` | Định danh công việc logic | `doc-42/section-03` |
| `parentTaskId` | Task đã tạo công việc này | `doc-42/manifest` |
| `attempt` | Số lần thực thi | `2` |
| `inputKey` | Khóa dữ liệu hoặc partition | `section-03` |
| `graphVersion` | Phiên bản quy tắc mở rộng | `extract-v4` |
| `traceId` | Liên kết các bước trong cùng yêu cầu | `trace-abc` |

ID ổn định giúp runtime nhận biết cùng một task bị phát hiện hai lần do retry hoặc do event trùng. Nếu mỗi lần phát hiện đều tạo ID ngẫu nhiên mới mà không có deduplication, một partition có thể bị xử lý lặp nhiều lần.

### 4.2. Dependency của task động

Task mới có thể phụ thuộc:
- Kết quả của task cha.
- Một tập task sibling.
- Một tài nguyên hoặc điều kiện bên ngoài.
- Một task đã tồn tại trong graph.
- Một barrier hoặc nhóm task.

Trước khi đăng ký edge mới, runtime cần kiểm tra node nguồn/đích, trạng thái dependency, quyền sở hữu tài nguyên và quy tắc chu trình. Nếu graph yêu cầu DAG, phải từ chối cạnh tạo chu trình hoặc biểu diễn vòng lặp bằng cơ chế khác.

## 5. Thuật toán điều phối đồ thị mở rộng theo yêu cầu

Một scheduler động thường cần các cấu trúc:

- `readyQueue`: task đủ điều kiện để chạy.
- `taskRegistry`: ánh xạ `taskId` tới trạng thái và metadata.
- `dependencyCount`: số dependency bắt buộc chưa hoàn thành.
- `runningCount`: số task đang thực thi.
- `pendingExpansion`: số task đang có quyền phát hiện hoặc đăng ký task con.
- `resultStore`: kết quả task đã hoàn tất.
- `failureStore`: lỗi và attempt để retry hoặc báo cáo.

Pseudocode đơn giản:

~~~text
register(task):
    if taskId đã tồn tại:
        xử lý như duplicate hoặc cập nhật theo contract
        return

    kiểm tra schema, dependency và graph constraints
    taskRegistry[taskId] = task
    dependencyCount[taskId] = số dependency chưa hoàn tất

    if dependencyCount[taskId] == 0:
        readyQueue.add(taskId)

schedulerLoop:
    while còn task ready và còn capacity:
        task = readyQueue.remove()
        runningCount += 1
        execute(task)

onTaskSuccess(task, result):
    lưu result

    // Task có thể phát hiện thêm việc
    children = expand(task, result)
    đăng ký tất cả children

    cập nhật dependency của downstream
    đánh dấu task hoàn tất
    runningCount -= 1
    đánh thức scheduler

onTaskFailure(task, error):
    retry theo policy hoặc đánh dấu failed
    xử lý dependency downstream theo failure policy
    runningCount -= 1
    đánh thức scheduler
~~~

Pseudocode chỉ minh họa cấu trúc. Trong implementation đồng thời, thao tác đăng ký task con, cập nhật bộ đếm và hoàn tất task cha cần được đồng bộ hoặc commit nguyên tử theo một ranh giới rõ ràng.

### 5.1. Completion detection khó hơn đồ thị tĩnh

Với DAG tĩnh, scheduler có thể biết số node từ đầu. Với graph động, `readyQueue` rỗng **chưa đủ** để kết luận toàn bộ workflow hoàn tất. Có thể vẫn còn:
- Task đang chạy và sắp tạo thêm task con.
- Task đã được phát hiện nhưng chưa đăng ký.
- Event bên ngoài có thể mở rộng graph.
- Retry đang chờ thời gian hoặc điều kiện.
- Task chờ kết quả của dependency chưa hoàn tất.

Một workflow hữu hạn thường chỉ hoàn tất khi:
1. Không còn task ready.
2. Không còn task running.
3. Không còn expansion đang diễn ra hoặc task có quyền sinh thêm node.
4. Không còn retry/dependency chưa được giải quyết.
5. Nguồn tạo task đã phát tín hiệu kết thúc.
6. Mọi task bắt buộc đã ở trạng thái terminal phù hợp với policy.

Nếu hệ thống nhận event liên tục, khái niệm “workflow hoàn tất” có thể không áp dụng cho toàn graph; thay vào đó, theo dõi completion theo từng request, partition hoặc window.

### 5.2. Tránh race condition giữa task cha và task con

Một lỗi tinh vi: task cha hoàn tất và scheduler thấy `runningCount = 0`, `readyQueue` rỗng nên đánh dấu workflow complete; ngay sau đó callback mới đăng ký task con. Hệ thống đã báo hoàn tất quá sớm.

Cách tránh:
- Task cha giữ trạng thái expansion-open cho đến khi đăng ký xong toàn bộ child.
- Đăng ký children trước khi giảm bộ đếm công việc đang hoạt động của cha.
- Dùng counter hoặc barrier nguyên tử cho task đang chạy và task đang mở rộng.
- Nếu có event ngoài, chỉ kết luận hoàn tất sau khi nguồn đóng hoặc phát completion signal.

Đây là lý do `pendingExpansion` hoặc một cơ chế tương đương rất hữu ích.

## 6. Ví dụ Java 17: phát hiện và tạo task con bằng CompletableFuture

Giả sử một tài liệu được chia thành các phần. Số phần chỉ được biết sau bước đọc manifest. Mỗi phần được phân tích bất đồng bộ; khi tất cả phần hoàn tất, kết quả được ghép thành báo cáo.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DynamicTaskGraph {
    record Document(String id, String content) {}
    record Section(String id, String content) {}
    record SectionResult(String sectionId, int wordCount) {}
    record Report(String documentId, List<SectionResult> sections,
                  int totalWords) {}

    static List<Section> discoverSections(Document document) {
        // Demo: runtime mới biết số task con sau khi đọc tài liệu.
        return List.of(
            new Section("intro", "Dataflow basics"),
            new Section("graph", "Dynamic task graph"),
            new Section("runtime", "Scheduling and completion")
        );
    }

    static SectionResult analyze(Section section) {
        int words = section.content().split("\\s+").length;
        return new SectionResult(section.id(), words);
    }

    static CompletableFuture<Report> process(
            Document document, Executor executor) {
        return CompletableFuture
            .supplyAsync(() -> discoverSections(document), executor)
            .thenCompose(sections -> {
                // Mở rộng graph: tạo một future cho mỗi section vừa phát hiện.
                List<CompletableFuture<SectionResult>> children =
                    sections.stream()
                        .map(section -> CompletableFuture.supplyAsync(
                            () -> analyze(section), executor
                        ))
                        .toList();

                CompletableFuture<Void> allChildren =
                    CompletableFuture.allOf(
                        children.toArray(new CompletableFuture<?>[0])
                    );

                // Fan-in: chỉ ghép báo cáo sau khi tất cả child hoàn tất.
                return allChildren.thenApply(ignored -> {
                    List<SectionResult> results = children.stream()
                        .map(CompletableFuture::join)
                        .toList();

                    int totalWords = results.stream()
                        .mapToInt(SectionResult::wordCount)
                        .sum();

                    return new Report(
                        document.id(), results, totalWords
                    );
                });
            });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            Document document = new Document(
                "doc-42", "Content discovered at runtime"
            );

            Report report = process(document, executor)
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            System.out.println(report);
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Kết quả dự kiến:

~~~text
Report[documentId=doc-42, sections=[
  SectionResult[sectionId=intro, wordCount=2],
  SectionResult[sectionId=graph, wordCount=3],
  SectionResult[sectionId=runtime, wordCount=3]
], totalWords=8]
~~~

### 6.1. Đọc đồ thị từ mã

1. `discoverSections` chạy trước và phát hiện danh sách phần.
2. `thenCompose` nhận danh sách đó rồi tạo các future con.
3. Mỗi future con là một task phân tích độc lập, có thể chạy đồng thời.
4. `allOf` tạo barrier chờ toàn bộ future con hoàn tất.
5. Khi barrier hoàn tất, `thenApply` đọc các kết quả đã sẵn sàng và tạo báo cáo.

Ở đây `join()` nằm sau `allOf`, vì vậy các future con đã hoàn tất; nó không dùng để block worker đang chờ task con chưa chạy. Trong code production, có thể dùng cấu trúc aggregate khác để giữ kiểu lỗi và cancellation rõ hơn.

### 6.2. Điều gì chưa được giải quyết trong ví dụ?

- `newFixedThreadPool(4)` giới hạn số thread chạy đồng thời nhưng mặc định dùng queue công việc không giới hạn; số task chờ vẫn có thể tăng lớn.
- Nếu manifest phát hiện hàng triệu phần, việc tạo toàn bộ future cùng lúc có thể tiêu thụ nhiều bộ nhớ.
- `orTimeout` giới hạn thời gian chờ kết quả, nhưng không bảo đảm dừng tác vụ nền hoặc I/O.
- Nếu một child lỗi, `allOf` hoàn tất lỗi; chính sách partial result, retry và hủy sibling cần được thiết kế riêng.
- Ví dụ mở rộng một cấp; mở rộng đệ quy cần thêm giới hạn độ sâu, số node và phát hiện lặp.

## 7. Mở rộng đệ quy và điều kiện dừng

Một số bài toán chia thành các phần nhỏ cho đến khi mỗi phần đủ nhỏ để xử lý trực tiếp. Ví dụ chia một cây phụ thuộc thành các nhánh con.

Quy tắc tổng quát:

~~~text
process(node):
    if isLeaf(node):
        return compute(node)

    children = discoverChildren(node)
    childResults = parallel process(child) for each child
    return combine(childResults)
~~~

Điều kiện dừng phải được định nghĩa rõ:
- Không còn child.
- Kích thước dữ liệu nhỏ hơn threshold.
- Độ sâu đạt giới hạn.
- Đạt deadline hoặc ngân sách công việc.
- Phát hiện node đã được xử lý theo identity.
- Hủy theo yêu cầu của workflow.

Nếu không có điều kiện dừng hoặc dữ liệu có chu trình mà không deduplicate, graph có thể mở rộng vô hạn.

### 7.1. Chống tạo node trùng và chu trình

Giả sử task `A` phát hiện dependency `B`, còn `B` lại phát hiện dependency `A`. Nếu mỗi lần phát hiện đều tạo task mới với ID ngẫu nhiên, graph sẽ tiếp tục lớn lên.

Nên:
- Dùng khóa ổn định cho node logic, ví dụ `(resourceId, operation, version)`.
- Kiểm tra `taskRegistry` trước khi đăng ký task.
- Lưu cạnh dependency riêng với node identity.
- Phát hiện chu trình nếu mô hình yêu cầu DAG.
- Với dependency graph có chu trình nghiệp vụ hợp lệ, dùng thuật toán fixed-point hoặc cơ chế xử lý cycle được định nghĩa riêng.

**Deduplication không đồng nghĩa bỏ qua mọi lần phát hiện lại.** Cùng một node logic có thể cần chạy lại ở version mới hoặc attempt mới; cần tách `nodeKey`, `taskId`, `attemptId` và `graphVersion`.

## 8. Giới hạn mở rộng: concurrency, queue và backpressure

Đồ thị động dễ tạo quá nhiều task. Nếu mỗi task cha tạo 1.000 task con, và mỗi task con lại tạo 1.000 task cháu, số node lý thuyết có thể tăng rất nhanh.

Ví dụ mỗi cấp nhân 10:
- Cấp 0: 1 task.
- Cấp 1: 10 task.
- Cấp 2: 100 task.
- Cấp 3: 1.000 task.
- Cấp 4: 10.000 task.

Tổng cộng 11.111 task trong 5 cấp, chưa tính retry. Vì vậy, phải kiểm soát **độ rộng**, **độ sâu**, **số task chờ** và **số task đang chạy**.

### 8.1. Các lớp giới hạn

| Giới hạn | Mục đích | Ví dụ |
| --- | --- | --- |
| `maxDepth` | Chặn mở rộng đệ quy quá sâu | Không quá 12 cấp |
| `maxNodes` | Chặn graph phình vượt ngân sách | Tối đa 50.000 node/request |
| `maxChildrenPerTask` | Hạn chế fan-out của một task | Tối đa 100 child |
| `maxInFlight` | Giới hạn task đang thực thi | 32 task đồng thời |
| `queueCapacity` | Giới hạn task chờ trong bộ nhớ | 500 task |
| `deadline` | Chặn workflow kéo dài vô hạn | 30 giây |
| `retryLimit` | Hạn chế số attempt | Tối đa 3 lần |
| `perTenantLimit` | Tránh một tenant chiếm hết tài nguyên | 20 task đồng thời/tenant |

Các con số chỉ là ví dụ. Chọn giới hạn dựa trên thời gian xử lý, kích thước payload, memory, CPU, I/O và SLA.

### 8.2. Backpressure khi task mới được sinh ra

Backpressure trong dynamic graph không chỉ áp dụng cho stream input; nó còn áp dụng cho **quyền tạo thêm task**.

Một số chính sách:

- **Admission control:** chỉ nhận yêu cầu mới khi còn ngân sách node hoặc slot.
- **Bounded ready queue:** queue đầy thì tạm dừng expansion, từ chối hoặc lưu công việc bền vững.
- **Demand-based expansion:** chỉ tạo batch child tiếp theo khi scheduler có capacity.
- **Lazy expansion:** lưu mô tả công việc con và tạo task khi sắp được thực thi.
- **Fair scheduling:** chia slot giữa các workflow/tenant để một graph lớn không chiếm toàn bộ worker.
- **Persisted queue:** đưa task chờ vào broker hoặc database nếu cần vượt khả năng bộ nhớ.

Một queue hữu hạn chỉ ngăn bộ nhớ tăng vô hạn; nó vẫn cần hành vi khi đầy. Nếu task cha giữ tài nguyên trong khi chờ child được thêm vào queue đầy, có thể tạo deadlock do tài nguyên hoặc buffer. Hãy thiết kế luồng đăng ký child sao cho parent có thể nhả slot hoặc scheduler có thể tiếp tục tiến triển.

### 8.3. Giới hạn số task không giống giới hạn số thread

`fixedThreadPool(4)` chỉ giới hạn số worker đang chạy. Nó không mặc định giới hạn số task đang chờ trong queue. Một nguồn có thể tạo hàng triệu future, trong khi chỉ bốn task chạy tại một thời điểm.

Muốn kiểm soát đầy đủ, cần kết hợp:
- Hạn mức task in-flight.
- Queue có capacity.
- Cơ chế tạm dừng hoặc từ chối expansion.
- Kích thước batch phù hợp.
- Chính sách retry không tạo thêm tải vô hạn.

## 9. Tạo task động trong Reactive Streams

Reactive Streams mô tả publisher/subscriber và demand. Khi một event đến, operator có thể phát hiện cần tạo nhiều công việc con. Tuy nhiên, **Java `Flow` không cung cấp sẵn toán tử `flatMap` hoặc dynamic graph scheduler**; các thư viện như Reactor/RxJava hoặc stream engine cung cấp operator với semantics riêng.

Mô hình khái quát:

~~~mermaid
flowchart LR
    P["Publisher<ParentEvent>"] --> S["Split / discover"]
    S --> C1["Child task 1"]
    S --> C2["Child task 2"]
    S --> CN["Child task N"]
    C1 --> M["Merge child results"]
    C2 --> M
    CN --> M
    M --> O["Publisher<ParentResult>"]
~~~

Mỗi parent event có thể tạo 0..N child event. Nếu N biến động, router phải giới hạn tổng số child đang in-flight. Không nên gọi `request(Long.MAX_VALUE)` rồi tạo task vô hạn nếu downstream có tốc độ thấp.

### 9.1. Demand và số task con

Giả sử subscriber downstream yêu cầu thêm 10 result. Điều đó không nhất thiết có nghĩa upstream chỉ cần phát 10 parent event: mỗi parent có thể tạo 0, 1 hoặc 100 child. Runtime cần theo dõi:
- Parent event đã nhận.
- Số child đã phát hiện.
- Số child đang chạy.
- Số child result đã phát.
- Số result downstream còn demand.
- Số parent đã hoàn tất toàn bộ child.

Nếu một parent tạo 100 child nhưng downstream chỉ còn demand 5, hệ thống phải buffer có giới hạn, tạm dừng expansion hoặc lưu trạng thái chờ. Quy tắc fan-out ảnh hưởng trực tiếp đến việc quy đổi demand.

### 9.2. Pseudocode cho processor mở rộng theo demand

~~~text
onSubscribe(upstream):
    requestParentOnlyWhenCapacityAvailable()

onNext(parent):
    children = discoverChildren(parent)
    register parent as expanding

    for child in children:
        schedule child only if inFlight < maxInFlight
        otherwise keep child in bounded pending queue

onChildComplete(child, result):
    emit result when downstream demand permits
    release inFlight slot
    schedule next pending child

when all children of parent are terminal:
    mark parent complete
    request another parent if capacity permits
~~~

Đây là pseudocode, không phải API `Flow` có thể biên dịch. Trong implementation, phải xử lý race giữa `request`, `cancel`, `onError`, completion và callback child; các callback của Reactive Streams cần tuân thủ quy tắc tuần tự hóa tín hiệu.

## 10. Lỗi, retry và hủy trong đồ thị động

Khi graph được mở rộng lúc chạy, lỗi của một node có thể ảnh hưởng đến những node chưa được tạo hoặc đang chạy.

### 10.1. Các chiến lược lỗi

| Chính sách | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Fail-fast | Một task lỗi làm workflow thất bại, hủy phần còn lại nếu có thể | Kết quả cần đầy đủ và mọi phần đều bắt buộc |
| Continue-on-error | Lưu lỗi của child, tiếp tục child khác | Báo cáo có thể chứa phần lỗi |
| Partial result | Tổng hợp các child thành công cùng danh sách lỗi | Có giá trị khi một phần dữ liệu vẫn hữu ích |
| Retry | Tạo attempt mới cho task lỗi tạm thời | Timeout, lỗi mạng, giới hạn dịch vụ |
| Fallback | Chuyển sang tác vụ thay thế | Có phương án nghiệp vụ được chấp thuận |
| Dead-letter | Cách ly task không thể xử lý | Cần điều tra hoặc sửa dữ liệu |

Không nên retry vô hạn lỗi schema hoặc lỗi nghiệp vụ cố định. Retry cần giới hạn lần, backoff, jitter và phân loại lỗi có thể thử lại.

### 10.2. Hủy workflow

Khi người dùng hủy request hoặc deadline hết hạn:
- Ngừng tạo task con mới.
- Đánh dấu task đang chờ là cancelled hoặc skipped theo policy.
- Gửi tín hiệu hủy tới task đang chạy.
- Giải phóng semaphore, slot, queue và tài nguyên.
- Xác định output đã commit có cần giữ lại hay bù trừ.
- Đảm bảo callback hoàn tất muộn không làm graph mở rộng trở lại.

Hủy `CompletableFuture` không bảo đảm mọi tác vụ I/O hoặc thread nền lập tức dừng. Các task phải kiểm tra cancellation/deadline và dùng API I/O có hỗ trợ timeout hoặc hủy.

### 10.3. Parent lỗi sau khi đã tạo một số child

Ví dụ task cha phát hiện 10 child, đăng ký được 6 rồi lỗi trước khi đăng ký 4 child còn lại. Cần biết workflow đang ở trạng thái nào:
- 6 child đã đăng ký có tiếp tục không?
- Parent được retry có tạo trùng 6 child không?
- 4 child còn lại có được khôi phục từ manifest không?
- Join cuối cùng có biết tập child dự kiến ban đầu không?

Một cách an toàn là ghi lại **expansion manifest**: danh sách child hoặc quy tắc sinh child, version và trạng thái đăng ký. Khi retry, runtime có thể idempotently đăng ký lại cùng child thay vì tạo task mới tùy tiện.

## 11. Đồ thị động trong môi trường phân tán

Trong một tiến trình, scheduler có thể giữ task registry trong bộ nhớ. Trong cluster, task có thể được worker khác thực hiện và trạng thái phải tồn tại qua crash/restart.

~~~mermaid
flowchart TD
    R["Graph coordinator"] --> Q["Durable task queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> WN["Worker N"]
    W1 --> S["Task state store"]
    W2 --> S
    WN --> S
    S --> R
    R --> O["Workflow completion"]
~~~

### 11.1. Đăng ký task con một cách bền vững

Một worker xử lý task cha có thể:
1. Tạo danh sách child.
2. Ghi child và dependency vào task store.
3. Ghi trạng thái expansion của parent.
4. Đưa child vào queue.
5. Xác nhận parent đã hoàn thành phần mở rộng.

Các thao tác này cần transaction hoặc một cơ chế tương đương. Nếu worker crash giữa bước 2 và bước 4, child có thể đã được lưu nhưng chưa được enqueue. Nếu enqueue trước khi lưu state, worker khác có thể nhận task chưa có dependency hợp lệ.

Transactional outbox hoặc một scheduler đọc trạng thái pending từ database có thể giúp xử lý ranh giới này.

### 11.2. Lease, retry và worker crash

Task được giao cho worker qua lease có thời hạn. Nếu worker không gia hạn hoặc không hoàn thành, task có thể được đưa lại queue. Vì vậy:
- Task cần idempotency key.
- Cập nhật trạng thái cần kiểm tra attempt/version.
- Output phải tránh commit trùng.
- Child registration phải idempotent.
- Worker cũ hoàn tất muộn không được ghi đè kết quả của attempt mới nếu không còn quyền sở hữu lease.

### 11.3. Định danh và phiên bản graph

Nếu quy tắc expansion thay đổi trong lúc workflow đang chạy, cùng một input có thể tạo tập child khác. Nên ghi:
- `workflowId`
- `graphVersion`
- `parentTaskId`
- `expansionVersion`
- `childTaskId`
- `attemptId`
- `idempotencyKey`

Khi replay, hệ thống cần quyết định dùng version cũ để tái hiện graph ban đầu hay version mới để đánh giá lại. Không nên để quyết định này phụ thuộc ngẫu nhiên vào phiên bản worker hiện tại.

## 12. Quan sát và chẩn đoán graph growth

Dynamic graph cần metric bổ sung ngoài latency và throughput thông thường:

| Metric | Ý nghĩa |
| --- | --- |
| `tasks_discovered_total` | Tổng task được phát hiện |
| `tasks_registered_total` | Tổng task được đăng ký thành công |
| `tasks_running` | Task đang chạy |
| `tasks_pending` | Task đang chờ |
| `tasks_failed_total` | Task thất bại |
| `tasks_retried_total` | Số attempt retry |
| `graph_nodes_per_workflow` | Số node của một workflow |
| `expansion_depth` | Độ sâu graph |
| `children_per_parent` | Fan-out trung bình hoặc phân vị |
| `pending_expansions` | Số parent đang mở rộng |
| `ready_queue_depth` | Số task sẵn sàng nhưng chưa chạy |
| `workflow_age` | Tuổi workflow từ lúc bắt đầu |

Theo dõi các dấu hiệu:
- Số node tăng nhanh hơn số node hoàn tất.
- Một parent tạo số child bất thường.
- `pending_expansions` không giảm.
- Workflow không hoàn tất dù ready queue rỗng.
- Một tenant chiếm phần lớn worker.
- Retry tạo vòng lặp hoặc tăng tải.
- Graph version thay đổi trong khi workflow đang chạy.

Không nên dùng `taskId`, `workflowId` hoặc `customerId` làm label metric có cardinality cao. Dùng trace/log có cấu trúc để truy vết từng workflow.

## 13. Kiểm thử dynamic graph

Không chỉ kiểm thử kết quả cuối; cần kiểm tra cả **hình dạng graph và tiến trình mở rộng**.

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| Parent tạo 0 child | Workflow hoàn tất đúng, không chờ barrier vô ích |
| Parent tạo 1 child | Child được đăng ký và kết quả ghép đúng |
| Parent tạo N child | Mỗi child được đăng ký một lần theo task identity |
| Child hoàn tất đảo thứ tự | Aggregate vẫn ghép theo khóa hoặc thứ tự contract |
| Parent phát hiện child trùng | Deduplication ngăn task logic bị tạo lặp |
| Graph có chu trình | Runtime từ chối hoặc xử lý theo cơ chế cycle được hỗ trợ |
| Vượt `maxNodes` | Expansion bị dừng hoặc báo lỗi có kiểm soát |
| Queue đầy | Backpressure/admission policy được kích hoạt |
| Một child lỗi | Failure policy được áp dụng đúng |
| Parent retry giữa expansion | Child đã đăng ký không bị nhân đôi |
| Hủy khi child đang chạy | Task mới không được tạo; tài nguyên được giải phóng |
| Worker crash sau khi lưu child | Recovery tìm được child pending và enqueue lại |
| Không còn task ready nhưng parent còn chạy | Workflow chưa bị đánh dấu complete sớm |

### 13.1. Các invariant hữu ích

Với một workflow hữu hạn:
- Mỗi `taskId` logic chỉ có một bản đăng ký theo identity/version đã chọn.
- Mọi child có parent hợp lệ hoặc là root task.
- Dependency bắt buộc phải được đăng ký trước khi child chuyển sang Ready.
- Task không thể ở cả Running và Succeeded cùng lúc.
- Task bị cancel không được tạo child mới sau khi cancellation đã có hiệu lực.
- Workflow chỉ hoàn tất khi không còn task hoặc expansion nào có thể tạo thêm công việc.
- Số task và độ sâu không vượt ngân sách đã cấu hình.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo toàn bộ child ngay cả khi chưa cần | Bùng nổ memory và queue | Lazy/batched expansion |
| Nghĩ fixed thread pool giới hạn số task chờ | Queue mặc định vẫn có thể tăng không giới hạn | Giới hạn queue và admission |
| Đánh dấu parent hoàn tất trước khi đăng ký child | Workflow báo complete quá sớm | Theo dõi trạng thái expansion |
| Không có stable task ID | Retry tạo task trùng | Dùng identity theo workflow/input/version |
| Cho phép edge tạo cycle trong DAG | Scheduler không xác định được dependency readiness | Validate cycle hoặc dùng semantics lặp riêng |
| Dùng `join()` trong worker để đợi child cùng pool | Thread-pool starvation deadlock | Composition bất đồng bộ |
| Retry mọi lỗi vô hạn | Graph phình và downstream quá tải | Phân loại lỗi, backoff, retry limit |
| Hủy parent nhưng để child tiếp tục vô hạn | Tốn tài nguyên, sinh output không mong muốn | Propagate cancellation/deadline |
| Queue rỗng là kết luận workflow xong | Bỏ sót task đang chạy hoặc expansion đang mở | Completion detection toàn cục |
| Replay dùng luật mới không kiểm soát | Cùng input tạo graph khác | Version hóa expansion rule |
| Chỉ quan sát số task hoàn tất | Không thấy graph đang tăng nhanh | Theo dõi discovered, pending, depth, fan-out |

## 15. Bài tập tự luyện

**Bài 1 — Tính số task.**

Một task gốc tạo 4 task con. Mỗi task con tạo thêm 3 task cháu và task cháu không mở rộng nữa. Tổng số task logic trong graph là bao nhiêu?

*Gợi ý:* 1 root + 4 child + 4 × 3 grandchild = **17 task**.

**Bài 2 — Completion detection.**

Ready queue rỗng, `runningCount = 0`, nhưng `pendingExpansions = 1`. Có thể đánh dấu workflow hoàn tất không?

*Gợi ý:* Không. Một parent vẫn có quyền phát hiện hoặc đăng ký task con. Cần đợi expansion kết thúc hoặc bị hủy theo policy.

**Bài 3 — Bounded concurrency.**

Một manifest phát hiện 2.000 partition, hệ thống chỉ cho phép 20 task chạy cùng lúc. Có nên tạo ngay 2.000 future không?

*Gợi ý:* Không nên nếu không có giới hạn queue và memory. Có thể tạo theo batch hoặc duy trì pending queue có capacity, chỉ submit thêm khi có slot.

**Bài 4 — CompletableFuture.**

Một bước `discover()` trả `CompletableFuture<List<Section>>`; mỗi section được xử lý bởi `CompletableFuture<Result>`. Vì sao dùng `thenCompose` để tạo nhóm task con?

*Gợi ý:* Callback nhận danh sách section và trả về một future tổng hợp các child. `thenCompose` làm phẳng future lồng nhau thành một `CompletableFuture<Report>`.

**Bài 5 — Retry giữa lúc mở rộng.**

Parent đã đăng ký 5 trong 8 child rồi worker crash. Khi retry parent, làm sao tránh tạo trùng 5 child đã đăng ký?

*Gợi ý:* Dùng stable child task ID, đăng ký idempotent, lưu expansion manifest và trạng thái child; retry chỉ bổ sung child còn thiếu.

**Bài 6 — Phát hiện chu trình.**

Task A tạo B, B tạo C, C lại yêu cầu A. Nếu runtime chỉ hỗ trợ DAG, cần làm gì?

*Gợi ý:* Kiểm tra identity và dependency trước khi thêm edge; từ chối cycle hoặc biểu diễn bài toán bằng vòng lặp/fixed-point có điều kiện dừng được hỗ trợ riêng.

**Bài 7 — Flow và fan-out.**

Một parent event tạo 50 child event nhưng downstream chỉ còn demand cho 5 event. Router nên làm gì?

*Gợi ý:* Không phát vô hạn. Giữ số child pending trong buffer hữu hạn, giới hạn in-flight, tạm dừng yêu cầu parent mới và tiếp tục khi downstream có demand/capacity.

## Kết luận

**Tạo tác vụ động** cho phép hệ thống phát hiện công việc mới từ dữ liệu hoặc kết quả trung gian; **mở rộng đồ thị theo yêu cầu** bổ sung node và dependency trong khi workflow đang chạy. Cách làm này phù hợp với fan-out, xử lý đệ quy, workflow có nhánh điều kiện và các pipeline chỉ biết khối lượng công việc sau khi đọc dữ liệu.

Để graph động chạy đúng, cần quản lý identity và dependency của task, thứ tự đăng ký child, completion detection, giới hạn fan-out/depth/concurrency, backpressure, retry và cancellation. `CompletableFuture` có thể nối các task bất đồng bộ và ghép kết quả; Reactive Streams có thể điều tiết event đầu vào/đầu ra, nhưng việc tạo task động và giới hạn graph growth vẫn cần được thiết kế tường minh. Trong môi trường phân tán, lưu trạng thái expansion bền vững và đăng ký child idempotent giúp workflow phục hồi an toàn sau crash hoặc replay.
