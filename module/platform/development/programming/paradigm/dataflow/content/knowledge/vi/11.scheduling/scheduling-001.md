# Xác định các nút sẵn sàng từ quan hệ phụ thuộc

## Mục tiêu bài học

Trong **Dataflow Programming**, một chương trình được mô tả bằng các nút xử lý và những cạnh biểu diễn dữ liệu hoặc điều kiện phụ thuộc giữa chúng. Scheduler phải xác định nút nào đã có đủ điều kiện để chạy, chọn nút phù hợp trong số đó, cấp tài nguyên và cập nhật trạng thái khi tác vụ hoàn tất.

Một nút có thể đã sẵn sàng về mặt phụ thuộc nhưng vẫn phải chờ CPU, worker, kết nối database hoặc chỗ trống ở hàng đợi. Vì vậy, cần phân biệt **đã thỏa quan hệ phụ thuộc** với **được dispatch để thực thi**.

Sau bài học, người học có thể:

- Đọc đồ thị phụ thuộc và xác định các predecessor bắt buộc của từng nút.
- Xác định tập nút sẵn sàng sau mỗi lần một tác vụ hoàn tất.
- Giải thích vai trò của fan-out, fan-in và barrier.
- Dùng thuật toán Kahn để tạo thứ tự tô-pô cho một DAG và phát hiện chu trình.
- Phân biệt dependency-ready, runnable và running.
- Thiết kế scheduler có giới hạn worker, ưu tiên, fairness và xử lý lỗi.
- Nhận diện khi mô hình DAG không đủ để mô tả stream hoặc feedback loop có token ban đầu.

## 1. Đồ thị phụ thuộc và trạng thái của một nút

Một đồ thị tác vụ có hướng có thể biểu diễn bằng:

\[
G = (V, E)
\]

Trong đó:

- `V` là tập các nút/tác vụ.
- `E` là tập các cạnh có hướng. Cạnh `u → v` nghĩa là `v` phụ thuộc vào kết quả hoặc điều kiện do `u` cung cấp.

Ví dụ pipeline xử lý đơn hàng:

~~~mermaid
flowchart LR
    A["A · Nhận đơn"] --> B["B · Kiểm tra dữ liệu"]
    A --> C["C · Tra cứu khách hàng"]
    B --> D["D · Tính phí"]
    C --> D
    D --> E["E · Ghi đơn"]
~~~

Nút D cần cả kết quả kiểm tra dữ liệu từ B và thông tin khách hàng từ C. Vì vậy, B hoàn tất một mình chưa đủ để D chạy; C hoàn tất một mình cũng chưa đủ. Khi cả hai đã thỏa điều kiện, D mới dependency-ready.

### Các trạng thái thường gặp

| Trạng thái | Ý nghĩa |
|---|---|
| **WAITING** | Còn ít nhất một phụ thuộc bắt buộc chưa thỏa mãn |
| **READY** | Đã thỏa tất cả điều kiện phụ thuộc và dữ liệu cần thiết |
| **QUEUED** | Đã được đưa vào hàng đợi chờ scheduler cấp tài nguyên |
| **RUNNING** | Đang được thực thi |
| **SUCCEEDED** | Hoàn tất thành công |
| **FAILED** | Hoàn tất với lỗi |
| **BLOCKED** | Không thể tiếp tục do một phụ thuộc thất bại hoặc bị hủy |
| **CANCELLED** | Bị hủy theo yêu cầu hoặc chính sách |

Tên trạng thái có thể khác nhau giữa các runtime. Điều quan trọng là xác định rõ chuyển trạng thái và điều kiện đi kèm, không dùng một cờ boolean duy nhất để biểu diễn mọi khía cạnh.

Một luồng chuyển trạng thái điển hình:

~~~mermaid
stateDiagram-v2
    [*] --> WAITING
    WAITING --> READY: đủ phụ thuộc
    READY --> QUEUED: đưa vào ready queue
    QUEUED --> RUNNING: cấp worker
    RUNNING --> SUCCEEDED: hoàn tất thành công
    RUNNING --> FAILED: lỗi
    WAITING --> BLOCKED: predecessor thất bại
    READY --> CANCELLED: bị hủy trước khi chạy
    QUEUED --> CANCELLED: bị hủy trước dispatch
    RUNNING --> CANCELLED: hủy được hỗ trợ
~~~

Trong một triển khai, READY và QUEUED có thể được gộp thành một trạng thái. Nhưng vẫn nên giữ khái niệm riêng khi cần đo thời gian chờ tài nguyên.

## 2. Khi nào một nút được coi là sẵn sàng?

Với DAG tác vụ theo batch, điều kiện đơn giản nhất là:

\[
ready(v) \iff \forall u \in pred(v),\ state(u)=SUCCEEDED
\]

`pred(v)` là tập các nút predecessor có cạnh đi vào `v`. Nghĩa là tất cả tác vụ bắt buộc đứng trước phải hoàn tất thành công.

Ví dụ:

~~~text
A -> B
A -> C
B -> D
C -> D
D -> E
~~~

- Ban đầu chỉ A sẵn sàng vì A không có predecessor.
- Khi A thành công, B và C sẵn sàng.
- Khi B thành công nhưng C còn chạy, D vẫn WAITING.
- Khi C cũng thành công, D sẵn sàng.
- Khi D thành công, E sẵn sàng.

### Theo dõi tập READY qua từng sự kiện

| Sự kiện | Trạng thái đã thành công | Tập READY mới |
|---|---|---|
| Khởi tạo graph | Chưa có | {A} |
| A hoàn tất | {A} | {B, C} |
| B hoàn tất | {A, B} | {C} |
| C hoàn tất | {A, B, C} | {D} |
| D hoàn tất | {A, B, C, D} | {E} |
| E hoàn tất | {A, B, C, D, E} | Rỗng |

Đây là một cách nhìn theo **sự kiện hoàn tất**: scheduler không cần quét toàn bộ graph sau mỗi lần chạy nếu có thể theo dõi các predecessor còn thiếu.

### Nút nguồn không có predecessor

Một nút không có cạnh đầu vào thường là READY ngay khi graph được khởi tạo. Nhưng “không có predecessor” không nhất thiết có nghĩa có thể chạy vô điều kiện: source có thể còn cần cấu hình, quyền truy cập, lịch kích hoạt, dữ liệu bên ngoài hoặc một tín hiệu bắt đầu.

Do đó, dependency readiness có thể là điều kiện cần, còn ứng dụng có thể bổ sung điều kiện khởi tạo riêng.

## 3. Fan-out, fan-in và barrier

### Fan-out: một nút mở nhiều nhánh

Fan-out xảy ra khi một nút có nhiều successor:

~~~mermaid
flowchart LR
    S["Source"] --> A["Transform A"]
    S --> B["Transform B"]
    S --> C["Transform C"]
~~~

Sau khi S hoàn tất và công bố dữ liệu cần thiết, A, B, C có thể trở thành READY cùng lúc. Scheduler có thể chạy cả ba song song nếu có worker và tài nguyên.

Fan-out không tự bảo đảm dữ liệu được sao chép an toàn hoặc mỗi nhánh đều đã lưu bền. Nếu các nhánh cần cùng một object mutable, cần quy định quyền sở hữu, immutable data hoặc đồng bộ hóa để tránh race condition.

### Fan-in: một nút chờ nhiều nhánh

~~~mermaid
flowchart LR
    A["Validate"] --> J["Join / Combine"]
    B["Lookup customer"] --> J
    C["Check inventory"] --> J
    J --> K["Create order"]
~~~

Trong kiểu AND-dependency, J chỉ READY khi A, B, C đều thành công. Đây là một **barrier logic**: các nhánh có thể chạy độc lập, nhưng nút tiếp theo phải chờ đủ kết quả.

Một lỗi thường gặp là chỉ đợi “một trong các nhánh hoàn tất”. Nếu nghiệp vụ yêu cầu cả ba kết quả, điều kiện readiness phải là AND. Với điều kiện OR hoặc threshold, phải mô hình hóa rõ quy tắc kích hoạt khác.

### Các dạng phụ thuộc

| Loại phụ thuộc | Điều kiện kích hoạt | Ví dụ |
|---|---|---|
| **AND** | Tất cả predecessor bắt buộc hoàn tất | Báo cáo cần số đơn và tổng doanh thu |
| **OR / first-success** | Một trong các nguồn thay thế thành công | Lấy dữ liệu từ replica đầu tiên trả lời |
| **Threshold** | Đủ ít nhất k trên n kết quả | Chờ 2 trong 3 node xác nhận |
| **Optional** | Có thể chạy khi predecessor có kết quả, nhưng không bắt buộc chờ | Enrich thêm metadata nếu kịp |
| **Temporal** | Đến thời điểm hoặc cửa sổ quy định | Chốt báo cáo cuối ngày |

Thuật toán Kahn cơ bản giải quyết DAG với các cạnh phụ thuộc AND. OR, threshold, timeout và optional dependency cần thêm bộ đếm/quy tắc riêng; không thể chỉ dùng indegree thông thường rồi coi mọi cạnh đều bắt buộc.

## 4. Đếm predecessor còn thiếu

Một scheduler DAG có thể dùng bộ đếm `remainingDependencies[v]`:

1. Khởi tạo bộ đếm bằng số predecessor bắt buộc của mỗi nút.
2. Đưa các nút có bộ đếm bằng 0 vào ready queue.
3. Khi nút `u` SUCCEEDED, duyệt từng successor `v` của `u`.
4. Giảm `remainingDependencies[v]` đi 1.
5. Khi bộ đếm về 0, chuyển `v` sang READY và đưa vào ready queue.

~~~mermaid
flowchart TD
    I["Khởi tạo remainingDependencies"] --> Z["Đưa nút có count = 0 vào READY"]
    Z --> Q{"Ready queue có nút?"}
    Q -->|Có| R["Lấy một nút và dispatch"]
    R --> S{"Tác vụ thành công?"}
    S -->|Có| U["Giảm count của từng successor"]
    U --> V{"Count successor = 0?"}
    V -->|Có| W["Đưa successor vào READY"]
    V -->|Không| Q
    W --> Q
    S -->|Không| F["Áp dụng chính sách lỗi"]
    F --> Q
    Q -->|Không| E["Kiểm tra hoàn tất hoặc graph bị kẹt"]
~~~

### Vì sao dùng bộ đếm hiệu quả?

Nếu mỗi lần một nút hoàn tất lại quét tất cả cạnh để hỏi “predecessor nào đã xong?”, chi phí có thể lớn khi graph có nhiều nút và cạnh. Với bộ đếm, mỗi cạnh được xử lý khi predecessor tương ứng hoàn tất. Với graph DAG, việc tạo thứ tự topo bằng Kahn có độ phức tạp:

\[
O(|V| + |E|)
\]

Trong đó `|V|` là số nút và `|E|` là số cạnh. Bộ đếm cần được cập nhật an toàn khi nhiều predecessor hoàn tất đồng thời.

### Chú ý về cạnh trùng và nhiều cổng

Nếu hai cổng dữ liệu của cùng một actor cùng phụ thuộc một predecessor, mô hình graph có thể biểu diễn thành hai dependency edge hoặc một dependency logic. Bộ đếm phải được khởi tạo và giảm theo **cùng một quy ước**. Nếu đếm hai lần nhưng chỉ giảm một lần, nút sẽ chờ mãi; nếu đếm một lần nhưng giảm hai lần, có thể dispatch sớm hoặc làm bộ đếm âm.

Trong thực tế nên định nghĩa dependency theo điều kiện nghiệp vụ, sau đó ánh xạ nhất quán sang edge/counter.

## 5. Thuật toán Kahn: tạo thứ tự topo và phát hiện chu trình

Thuật toán Kahn dùng indegree, tức số cạnh đi vào mỗi nút:

1. Tính indegree của tất cả nút.
2. Đưa các nút có indegree bằng 0 vào queue.
3. Lấy một nút ra, thêm vào kết quả.
4. Với mỗi successor, giảm indegree đi 1; nếu về 0, thêm successor vào queue.
5. Lặp tới khi queue rỗng.
6. Nếu số nút đã lấy ra nhỏ hơn tổng số nút, graph có chu trình.

Ví dụ:

~~~text
Edges:
A -> B
A -> C
B -> D
C -> D
D -> E

Initial indegree:
A=0, B=1, C=1, D=2, E=1
~~~

Một thứ tự topo hợp lệ là `A, B, C, D, E`. Một thứ tự khác cũng hợp lệ là `A, C, B, D, E`. Thuật toán không bắt buộc B phải trước C vì giữa hai nút không có quan hệ phụ thuộc.

### Java 17: tính thứ tự topo bằng Kahn

~~~java
import java.util.*;

public class KahnTopologicalOrder {
    private final Map<String, List<String>> successors =
        new LinkedHashMap<>();
    private final Map<String, Integer> indegree =
        new LinkedHashMap<>();

    void addNode(String node) {
        successors.computeIfAbsent(node, ignored -> new ArrayList<>());
        indegree.putIfAbsent(node, 0);
    }

    void addDependency(String from, String to) {
        addNode(from);
        addNode(to);
        successors.get(from).add(to);
        indegree.put(to, indegree.get(to) + 1);
    }

    List<String> topologicalOrder() {
        Map<String, Integer> remaining = new LinkedHashMap<>(indegree);
        Deque<String> ready = new ArrayDeque<>();

        remaining.forEach((node, count) -> {
            if (count == 0) {
                ready.addLast(node);
            }
        });

        List<String> order = new ArrayList<>();
        while (!ready.isEmpty()) {
            String current = ready.removeFirst();
            order.add(current);

            for (String next : successors.get(current)) {
                int count = remaining.merge(next, -1, Integer::sum);
                if (count == 0) {
                    ready.addLast(next);
                }
            }
        }

        if (order.size() != indegree.size()) {
            throw new IllegalStateException(
                "Dependency graph contains a cycle");
        }
        return order;
    }

    public static void main(String[] args) {
        KahnTopologicalOrder graph = new KahnTopologicalOrder();
        graph.addDependency("A", "B");
        graph.addDependency("A", "C");
        graph.addDependency("B", "D");
        graph.addDependency("C", "D");
        graph.addDependency("D", "E");

        System.out.println(graph.topologicalOrder());
    }
}
~~~

Kết quả với thứ tự chèn trong ví dụ:

~~~text
[A, B, C, D, E]
~~~

Đây là một thứ tự topo tuần tự. Nó chứng minh mọi dependency edge được tôn trọng, nhưng chưa phải một scheduler concurrent hoàn chỉnh: nó không giới hạn worker, xử lý lỗi, quản lý timeout hoặc cấp phát tài nguyên.

### Phát hiện chu trình

Nếu graph có các cạnh `A → B`, `B → C`, `C → A`, không có nút nào có indegree bằng 0. Kahn không lấy được nút nào và kết luận graph không phải DAG.

Nếu graph còn một phần DAG độc lập bên cạnh chu trình, thuật toán có thể lấy được các nút thuộc phần DAG trước khi queue rỗng; phần chưa lấy ra là vùng còn chu trình hoặc phụ thuộc vào vùng đó.

## 6. READY không có nghĩa là RUNNING

Khi dependency được thỏa mãn, nút được chuyển sang READY. Nhưng scheduler có thể chưa chạy nó vì:

- Không còn worker rảnh.
- CPU hoặc memory đã chạm giới hạn.
- Hết connection pool hoặc quota API.
- Nút cần một GPU/partition cụ thể đang bận.
- Hàng đợi output đang đầy, không thể tiếp nhận kết quả.
- Nút có priority thấp hơn các tác vụ khác.
- Rate limit hoặc thời gian kích hoạt chưa cho phép.

Do đó, nên tách:

**Dependency-ready:** mọi prerequisite theo graph đã thỏa mãn.

**Dispatchable/runnable:** dependency-ready và có đủ tài nguyên/điều kiện runtime để bắt đầu ngay.

**Running:** worker đã nhận tác vụ và đang thực thi.

~~~text
WAITING -> READY -> QUEUED -> RUNNING -> SUCCEEDED
                     |
                     +-- vẫn chờ tài nguyên
~~~

### Ví dụ giới hạn worker

Sau khi A hoàn tất, B và C cùng READY. Nếu chỉ có một worker, scheduler có thể dispatch B trước, rồi C. Nếu có hai worker, B và C có thể chạy đồng thời.

Trong cả hai trường hợp, D vẫn phải chờ B và C cùng thành công. Thay đổi số worker làm thay đổi thời gian và lịch thực thi, nhưng không làm thay đổi cạnh phụ thuộc.

## 7. Lập lịch nhiều nút READY

Khi ready queue có nhiều nút, scheduler cần một chính sách chọn nút tiếp theo. Một số lựa chọn:

| Chính sách | Ý tưởng | Ưu điểm | Hạn chế |
|---|---|---|---|
| FIFO | Chọn nút READY lâu nhất | Đơn giản, dễ dự đoán | Không xét độ quan trọng hoặc chi phí |
| Priority | Chọn nút có mức ưu tiên cao | Đáp ứng tác vụ quan trọng | Có thể starvation nếu ưu tiên cao đến liên tục |
| Shortest task first | Ưu tiên tác vụ ước lượng ngắn | Có thể giảm thời gian hoàn tất trung bình | Cần ước lượng; tác vụ dài có thể bị đói |
| Critical-path first | Ưu tiên nút nằm trên đường găng | Có thể giảm makespan của DAG | Cần tính/ước lượng đường găng |
| Data locality | Ưu tiên worker gần dữ liệu | Giảm truyền dữ liệu | Có thể lệch tải giữa worker |
| Fair scheduling | Chia lượt giữa pipeline/tenant | Hạn chế một workload chiếm hết tài nguyên | Cần định nghĩa quota và trọng số |

Chính sách chọn nút không được phá vỡ dependency. Scheduler có thể chọn bất kỳ nút nào trong tập dispatchable, nhưng không được dispatch nút còn thiếu prerequisite bắt buộc.

### Starvation và fairness

Nếu scheduler luôn chọn priority cao nhất, tác vụ priority thấp có thể không bao giờ được chạy. Các cách giảm starvation:

- Aging: tăng priority theo thời gian chờ.
- Quota: giới hạn số worker hoặc thời gian CPU cho mỗi nhóm.
- Weighted fair queue: chia lượt theo trọng số.
- Deadline-aware scheduling: xét deadline nhưng vẫn có chính sách bảo vệ tác vụ không deadline.

### Đường găng và ưu tiên

Đường găng là đường phụ thuộc có tổng thời lượng tác vụ lớn nhất. Nút nằm trên đường găng có thể ảnh hưởng trực tiếp đến thời điểm hoàn tất toàn DAG. Ưu tiên các nút này đôi khi giúp giảm makespan, nhưng cần tính cả tài nguyên dùng chung, thời gian chờ và độ chính xác của ước lượng.

Không phải lúc nào “tác vụ dài nhất trước” cũng tối ưu. Nếu một tác vụ dài chiếm GPU mà một nhánh găng đang cần GPU đó, quyết định ưu tiên phải xét toàn bộ ràng buộc.

## 8. Xử lý lỗi khi cập nhật readiness

Điều kiện cơ bản ở phần 2 yêu cầu predecessor thành công. Nếu một predecessor FAILED, successor không thể tự động READY như thể dependency đã hoàn tất thành công.

Ví dụ:

~~~mermaid
flowchart LR
    A["A · Source"] --> B["B · Parse"]
    B --> C["C · Transform"]
    B --> D["D · Audit"]
    C --> E["E · Publish"]
~~~

Nếu B thất bại:

- C bị BLOCKED nếu cần kết quả parse.
- E bị BLOCKED vì C không thể thành công.
- D có thể vẫn chạy nếu audit chấp nhận input lỗi hoặc metadata thất bại của B.
- Một nhánh độc lập khác không phụ thuộc B vẫn có thể tiếp tục.

Các chính sách thường gặp:

| Chính sách | Hành vi |
|---|---|
| Fail-fast | Dừng graph hoặc pipeline ngay khi lỗi nghiêm trọng |
| Propagate failure | Đánh dấu successor phụ thuộc là BLOCKED |
| Retry | Thử lại predecessor trước khi quyết định trạng thái successor |
| Fallback | Cung cấp kết quả thay thế theo contract đã định |
| Compensation | Chạy tác vụ bù trừ cho side effect đã xảy ra |
| Error branch | Đưa lỗi thành dữ liệu ở một nhánh riêng |

Khi retry, không được giảm dependency counter thêm lần nữa cho cùng một predecessor. Chỉ khi predecessor đạt trạng thái cuối cùng theo contract (ví dụ SUCCEEDED hoặc fallback được chấp nhận) mới giải phóng dependency của successor.

Nếu nhiều predecessor hoàn tất đồng thời, cập nhật counter và chuyển READY phải là thao tác thread-safe, tránh dispatch một nút hai lần hoặc không dispatch lần nào.

## 9. Chu trình và giới hạn của thuật toán DAG

Thuật toán Kahn giả định graph là DAG. Một graph có chu trình:

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

không có thứ tự topo cho toàn bộ các nút. Nếu cạnh biểu diễn “phải hoàn tất trước khi bắt đầu”, chu trình là dependency cycle không thể lập lịch.

Nhưng trong dataflow streaming, một chu trình có thể có **feedback token** hoặc trạng thái ban đầu:

~~~mermaid
flowchart LR
    A["Actor A"] --> B["Actor B"]
    B -->|"feedback channel<br/>initial token"| A
~~~

Chu trình như vậy không nhất thiết deadlock. Một actor có thể tiêu thụ initial token rồi phát token tiếp theo. Khi đó điều kiện sẵn sàng dựa trên **token hiện có và rate của actor**, không phải chỉ dựa trên predecessor đã SUCCEEDED.

Vì vậy:

- Dùng Kahn cho đồ thị phụ thuộc tác vụ theo batch hoặc DAG.
- Với SDF/KPN/Reactive Streams có vòng, dùng mô hình token, buffer, feedback và điều kiện firing phù hợp.
- Không xóa cạnh feedback chỉ để làm graph thành DAG nếu điều đó thay đổi ngữ nghĩa chương trình.

## 10. Readiness trong stream khác với readiness trong DAG batch

Trong DAG batch, một nút thường đợi predecessor hoàn tất. Trong stream, một actor có thể bắt đầu khi có **đủ token cho lần firing hiện tại**, dù upstream vẫn tiếp tục phát dữ liệu.

Ví dụ actor B cần 3 token từ FIFO e1:

~~~text
occupancy(e1) = 0  -> B chưa sẵn sàng
occupancy(e1) = 1  -> B chưa sẵn sàng
occupancy(e1) = 2  -> B chưa sẵn sàng
occupancy(e1) = 3  -> B có thể firing
~~~

Nếu B còn có một cổng đầu vào khác cần 1 token, cả hai cổng phải đáp ứng rate của firing. Với bounded FIFO, phải có chỗ trống ở các cổng output trước khi actor phát kết quả.

### Ví dụ SDF

~~~mermaid
flowchart LR
    A["A: produce 2"] -->|"e1"| B["B: consume 3"]
    B -->|"e2: produce 1"| C["C: consume 2"]
~~~

Sau một firing A, e1 có 2 token nên B chưa READY. Sau firing A thứ hai, e1 có 4 token, B đã đủ 3 token và có thể firing. B không cần A kết thúc toàn bộ chương trình; nó chỉ cần đủ dữ liệu cho firing hiện tại.

Trong các hệ streaming, readiness còn có thể phụ thuộc watermark, window, demand hoặc trạng thái join. Do đó, không thể áp dụng trực tiếp bộ đếm predecessor của Kahn cho mọi actor stream.

## 11. Theo dõi và kiểm thử scheduler

### Những thông tin nên quan sát

| Trường | Mục đích |
|---|---|
| `nodeId`, `runId` | Nhận diện node và lần chạy graph |
| `predecessorsPending` | Số prerequisite còn thiếu |
| `state` | WAITING, READY, QUEUED, RUNNING, SUCCEEDED, FAILED... |
| `readyAt` | Thời điểm đủ điều kiện phụ thuộc |
| `queuedAt`, `startedAt` | Đo thời gian chờ worker |
| `finishedAt` | Đo thời lượng chạy |
| `workerId`, `resource` | Biết node chạy ở đâu và dùng tài nguyên gì |
| `attempt` | Phân biệt retry |
| `errorCode` | Phân loại lỗi |

Từ các trường này có thể tách:

- **Dependency wait:** thời gian từ lúc WAITING tới READY.
- **Queue wait:** thời gian từ READY/QUEUED tới RUNNING.
- **Execution time:** thời gian từ RUNNING tới trạng thái cuối.

Nếu chỉ ghi một duration tổng, rất khó biết pipeline chậm do phụ thuộc chưa hoàn tất hay do scheduler thiếu worker.

### Invariant cần kiểm tra

- Một nút chỉ được dispatch khi thỏa mọi prerequisite bắt buộc.
- Một nút chỉ được dispatch tối đa một lần cho mỗi attempt.
- Dependency counter không âm và về 0 đúng lúc.
- Nút chỉ SUCCEEDED sau khi kết quả đã thỏa contract hoàn tất.
- Nút downstream không chạy thành công nếu prerequisite bắt buộc FAILED, trừ khi fallback được khai báo.
- Một DAG hoàn tất khi mọi nút cần thiết ở trạng thái cuối được chấp nhận.
- Nếu Kahn không xử lý hết nút, phải báo cycle thay vì chờ vô hạn.

### Các trường hợp nên kiểm thử

1. Nút nguồn đơn lẻ, graph tuyến tính và graph có nhiều nhánh.
2. Fan-in có hai hoặc nhiều predecessor hoàn tất ở thứ tự khác nhau.
3. Hai predecessor hoàn tất đồng thời.
4. Một predecessor thất bại, bị hủy hoặc retry.
5. Graph có chu trình và graph có thành phần độc lập.
6. Ready queue có nhiều nút nhưng worker bị giới hạn.
7. Priority cao đến liên tục và tác vụ priority thấp phải được bảo vệ khỏi starvation.
8. Một node có dependency OR/threshold thay vì AND.
9. Streaming actor cần đủ token thay vì chờ upstream kết thúc.

Không dùng `Thread.sleep()` để chứng minh thứ tự phụ thuộc. Hãy dùng latch/barrier, future được điều khiển hoặc scheduler giả lập để tạo ra thứ tự hoàn tất có chủ đích và kiểm tra bất biến.

## 12. Bài tập vận dụng

### Bài 1 — Xác định READY theo từng bước

Cho graph:

~~~text
A -> C
B -> C
B -> D
C -> E
D -> E
~~~

Hãy xác định tập READY ban đầu và sau khi A, B, C, D lần lượt thành công. Có bao nhiêu thứ tự topo hợp lệ?

**Gợi ý:** ban đầu `{A, B}`. Sau A thành công, C vẫn chờ B. Sau B thành công, C và D cùng READY. E chỉ READY khi cả C và D thành công. Có **4 thứ tự topo**: A/B có thể đổi chỗ, C/D cũng có thể đổi chỗ sau khi A và B hoàn tất.

### Bài 2 — Viết bộ đếm dependency

Viết pseudocode hoặc Java để lưu `remainingDependencies` cho từng node. Khi một predecessor thành công, giảm counter của successor và đưa successor vào ready queue khi counter bằng 0. Hãy giải thích cách tránh cập nhật hai lần khi predecessor retry.

### Bài 3 — Phân biệt READY và RUNNING

Sau khi A hoàn tất, B, C, D cùng READY nhưng executor chỉ có hai worker. Hãy mô tả cách scheduler dispatch và giải thích vì sao hai node còn lại vẫn READY/QUEUED chứ không phải WAITING.

### Bài 4 — Dependency AND và OR

Một bước lấy dữ liệu có thể dùng replica 1 hoặc replica 2, chỉ cần replica đầu tiên trả kết quả hợp lệ. Đây là AND hay OR dependency? Nếu dùng indegree Kahn thông thường, điều gì xảy ra? Hãy đề xuất điều kiện readiness riêng.

### Bài 5 — Xử lý lỗi

Trong graph A→B, A→C, B→D, C→D, A thành công, B thất bại, C thành công. Hãy xác định trạng thái D theo ba chính sách: fail-fast, fallback cho B, và error branch độc lập. Nêu điều kiện để D được phép chạy.

### Bài 6 — DAG và streaming

Một actor tiêu thụ 3 token mỗi firing. Upstream đã phát 2 token nhưng chưa kết thúc. Actor có READY không? Khi token thứ ba đến, điều kiện thay đổi thế nào? Giải thích vì sao “đợi predecessor hoàn tất” không phù hợp cho mọi pipeline stream.

### Checklist trước khi dispatch một nút

- Nút có đúng tất cả predecessor bắt buộc đã thỏa mãn không?
- Dependency là AND, OR, threshold hay optional?
- Kết quả upstream đã sẵn sàng/được xác nhận theo contract chưa?
- Có lỗi, retry, fallback hoặc cancellation cần xử lý không?
- Dependency counter có được cập nhật đúng một lần và thread-safe không?
- Worker và tài nguyên cần thiết đã sẵn sàng chưa?
- Queue đầu ra có đủ chỗ hoặc downstream có demand phù hợp không?
- Nút có thuộc chu trình feedback cần mô hình token riêng không?
- Scheduler có công bằng và tránh starvation không?
- Trace có phân biệt dependency wait, queue wait và execution time không?

Một scheduler đúng phải đưa nút vào tập READY **khi và chỉ khi điều kiện phụ thuộc của nó đã thỏa**. Sau đó scheduler mới quyết định khi nào dispatch dựa trên tài nguyên và chính sách lập lịch. Tách hai bước này giúp pipeline vừa bảo toàn quan hệ dữ liệu, vừa có thể tối ưu song song, fairness và throughput mà không chạy tác vụ quá sớm.
