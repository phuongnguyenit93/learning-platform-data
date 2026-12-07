# Vòng phản hồi hoặc nhánh mở rộng gây tăng dữ liệu không kiểm soát

Một graph dataflow có thể tạo ra nhiều output hơn số input nhận được. Một node có thể fan-out một event thành nhiều event con; một edge có thể đưa output quay lại node đã chạy; một retry route có thể gửi lại cùng công việc; hoặc một join có thể kết hợp nhiều record thành số cặp rất lớn. Những cơ chế này đều có ích khi được thiết kế có chủ đích. Khi graph không có giới hạn và điều kiện dừng rõ ràng, số item, queue, state và công việc đang chạy có thể tăng nhanh hơn khả năng xử lý của hệ thống.

Ví dụ, nếu mỗi event tạo ra bốn event con và mỗi event con tiếp tục tạo bốn event khác, sau vài vòng số lượng event đã tăng theo cấp số nhân. Nếu một vòng feedback chỉ trả lại một phần event nhưng không có giới hạn số lần, backlog vẫn có thể tồn tại vô hạn. Queue hữu hạn giúp chặn memory growth ở một điểm, nhưng nếu các queue trong cycle cùng đầy và chờ lẫn nhau, graph còn có thể deadlock.

Bài thuộc chương **Bảo mật và tài nguyên** của module **DATAFLOW_PROGRAMMING**. Nội dung giải thích fan-out amplification, feedback cycle, retry loop và join explosion; cách phân tích tốc độ tăng dữ liệu; cách định nghĩa termination, convergence và expansion budget; cách áp dụng hop limit, iteration limit, TTL, deduplication, bounded queue, backpressure, quota, circuit breaker và load shedding; cuối cùng là metrics và ví dụ Java 17 để giới hạn số event con theo root event.

## 1. Nhận diện các nguồn gây tăng dữ liệu

Tăng dữ liệu không kiểm soát thường bắt đầu từ một trong các cấu trúc sau:

| Cấu trúc | Cơ chế tăng | Ví dụ |
| --- | --- | --- |
| Fan-out | Một input phát ra nhiều output | Một order tạo notification, audit, invoice và analytics events |
| Feedback loop | Output quay lại một node hoặc stage trước | Recalculate → validate → recalculate |
| Retry republish | Một lỗi tạo bản sao công việc để xử lý lại | Retry topic nối ngược về consumer ban đầu |
| Recursive expansion | Event con tiếp tục tạo event cháu | Cây dependency hoặc workflow mở rộng task |
| Many-to-many join | Mỗi record bên trái ghép với nhiều record bên phải | Hai stream có nhiều event trùng key trong cùng window |
| Duplicate route | Một event đi qua nhiều edge tương đương | Cấu hình graph vô tình nối hai nhánh tới cùng sink |
| Oscillating state | Các node liên tục đổi qua lại giữa các trạng thái | Normalize A → B, node khác đổi B → A |

Các trường hợp này không nhất thiết là lỗi. Một workflow có thể cần fan-out, thuật toán lặp có thể cần feedback và retry là một cơ chế phục hồi bình thường. Vấn đề xuất hiện khi graph không đặt giới hạn cho số lần phát, số lượng descendant, thời gian tồn tại hoặc lượng tài nguyên được phép sử dụng.

### 1.1. Fan-out và feedback là hai vấn đề khác nhau

**Fan-out** làm tăng số nhánh từ một input. Nếu một node phát ra bốn output, nó có expansion factor bằng bốn tại node đó.

**Feedback** làm dữ liệu quay lại một phần graph đã xử lý trước đó. Feedback có thể tạo nhiều vòng xử lý cho cùng một root event.

Hai cơ chế có thể kết hợp. Một node trong feedback cycle có fan-out lớn sẽ khuếch đại số item qua từng vòng.

~~~mermaid
flowchart LR
    S["Source"] --> A["Processor A"]
    A --> B["Router"]
    B --> C["Branch 1"]
    B --> D["Branch 2"]
    B --> E["Branch 3"]
    C --> F["Merge"]
    D --> F
    E --> F
    F --> A
    F --> K["Sink"]
~~~

Graph trên vừa fan-out một input thành ba nhánh, vừa đưa kết quả merge quay lại Processor A. Nếu không có loop policy, một event có thể tiếp tục chạy qua cycle mà không có điểm dừng.

### 1.2. Retry loop có thể tự khuếch đại lỗi

Một retry route thường có dạng:

~~~mermaid
flowchart LR
    P["Processor"] --> S["Remote service"]
    S -->|success| K["Next stage"]
    S -->|failure| R["Retry queue"]
    R --> P
~~~

Nếu remote service đang lỗi, retry làm tăng thêm tải đúng vào thời điểm dependency đang yếu. Khi nhiều event cùng retry, hệ thống tạo retry storm. Nếu retry queue lại được consume như dữ liệu mới và tiếp tục phát retry, số lần thử có thể không còn giới hạn.

## 2. Định lượng mức tăng dữ liệu

Đặt:
- N₀ là số event đầu vào.
- f là số output trung bình được tạo từ mỗi event trong một lần xử lý.
- g là số vòng mở rộng.
- Nᵢ là số event ở thế hệ i.

Nếu mỗi event luôn tạo đúng f event con:

\[
N_i = N_0 \times f^i
\]

Tổng số event được tạo từ thế hệ 0 đến g:

\[
N_{\text{total}} = N_0 \times \sum_{i=0}^{g} f^i
\]

Với f khác 1:

\[
N_{\text{total}} = N_0 \times \frac{f^{g+1}-1}{f-1}
\]

Ví dụ một event tạo ba event con qua sáu thế hệ:

| Thế hệ | Số event |
| --- | ---: |
| 0 | 1 |
| 1 | 3 |
| 2 | 9 |
| 3 | 27 |
| 4 | 81 |
| 5 | 243 |
| 6 | 729 |
| Tổng | 1.093 |

Chỉ một root event đã tạo 1.093 event tính cả root. Với 10.000 root event, con số có thể vượt 10 triệu event nếu không có giới hạn khác.

### 2.1. Feedback có xác suất quay lại

Với một mô hình đơn giản, giả sử mỗi event tạo trung bình m descendant có thể quay lại cùng chu trình. Số event kỳ vọng ở thế hệ tiếp theo là:

\[
E[N_{i+1}] = m \times E[N_i]
\]

- m nhỏ hơn 1: số event kỳ vọng giảm dần.
- m bằng 1: số event kỳ vọng không giảm theo thế hệ.
- m lớn hơn 1: số event kỳ vọng tăng theo thế hệ.

Đây là mô hình kỳ vọng để suy nghĩ về amplification, không phải bảo đảm rằng mọi lần chạy sẽ hội tụ. Phân phối fan-out có đuôi dài, retry burst, partition skew và event độc lập có thể tạo peak lớn hơn nhiều so với trung bình. Vì vậy vẫn cần hard limit và capacity budget ngay cả khi hệ số trung bình nhỏ hơn 1.

### 2.2. Tốc độ đến phải so với tốc độ hoàn tất

Gọi:
- λ là arrival rate của event mới.
- μ là completion rate của processor.
- a là hệ số khuếch đại trung bình qua các stage/cycle.

Tốc độ công việc cần xử lý xấp xỉ:

\[
\lambda_{\text{effective}} = \lambda \times a
\]

Nếu λ_effective lớn hơn μ trong thời gian kéo dài, backlog tăng. Bounded queue chỉ xác định lúc nào hệ thống phải block, reject, spill hoặc drop theo policy. Nó không làm cho năng lực xử lý tự tăng lên.

Không dùng một giá trị trung bình duy nhất để sizing. Hãy đo burst, P95/P99 payload size, service time và thời gian dependency suy giảm.

## 3. Phân tích graph trước khi triển khai

Graph cần được kiểm tra topology và semantics trước khi chạy.

### 3.1. Phát hiện cycle

Với graph tĩnh, có thể chạy thuật toán tìm strongly connected components (SCC):
- SCC có một node là self-loop hoặc có nhiều node nối thành chu trình.
- SCC có thể là cycle hợp lệ hoặc lỗi cấu hình.
- Mỗi SCC nên được gắn loại: forbidden, bounded feedback hoặc iterative/convergent.
- Mỗi edge feedback cần policy riêng và owner chịu trách nhiệm.

Không nhất thiết cấm mọi cycle. Kahn Process Network và một số mô hình dataflow cho phép feedback có chủ đích. Điều cần cấm là cycle không có termination contract hoặc không có resource bound.

### 3.2. Kiểm tra fan-out

Với từng node, xác định:
- Số edge output tối đa.
- Số event con tối đa trên một input.
- Một nhánh có thể tạo thêm bao nhiêu descendant.
- Có duplicate destination hoặc route overlap không.
- Có filter trước khi fan-out không.
- Có thể batch hoặc aggregate trước khi phát không.

Nếu node có cấu hình dynamic routing, validate route count và destination allowlist tại control plane. Packet không được tự yêu cầu fan-out không giới hạn.

### 3.3. Kiểm tra join cardinality

Một join theo key có thể tạo tích Descartes nếu mỗi phía có nhiều record cùng key. Nếu trong một window có L record bên trái và R record bên phải, join many-to-many có thể tạo tới:

\[
J = L \times R
\]

Ví dụ 200 record bên trái và 300 record bên phải cùng key có thể tạo 60.000 cặp. Cần giới hạn:
- Số record giữ theo key/window.
- Số cặp output tối đa.
- State bytes và window retention.
- Key skew và hot partition.
- Policy khi vượt giới hạn: reject, aggregate, sample hoặc quarantine.

Không giả định join là một phép ghép một-một nếu schema và business key không bảo đảm điều đó.

## 4. Định nghĩa điều kiện dừng cho feedback

Mọi feedback cycle phải trả lời được câu hỏi: **điều gì khiến event ngừng quay lại?**

Các kiểu termination phổ biến:

| Cơ chế | Điều kiện dừng | Phù hợp khi |
| --- | --- | --- |
| Max hops | Event đi qua tối đa H edge hoặc vòng | Cần hard cap cho đường đi |
| Max iterations | Thuật toán lặp tối đa K vòng | Có số vòng nghiệp vụ xác định |
| Convergence predicate | State không đổi hoặc sai số dưới epsilon | Iterative computation |
| Deadline/TTL | Event hết thời gian xử lý | Workflow có thời hạn |
| Visited set | Không thăm lại cùng node/edge trong một path | Graph traversal không cần revisit |
| Explicit terminal state | Node phát trạng thái complete/reject | Workflow có lifecycle rõ |
| Budget exhausted | Hết số descendant hoặc byte được phép | Fan-out và recursive expansion |

Một graph có thể kết hợp nhiều điều kiện. Ví dụ thuật toán iterative có convergence predicate nhưng vẫn cần max iterations làm safety cap.

### 4.1. Max hops không thay thế convergence

Max hops ngăn event chạy vô hạn, nhưng không chứng minh kết quả đã hội tụ. Nếu thuật toán cần tìm fixed point, phải định nghĩa:
- State được so sánh là gì.
- Predicate hội tụ là gì.
- Sai số epsilon và precision.
- Xử lý dao động giữa hai trạng thái.
- Max iterations khi không hội tụ.
- Kết quả khi hết giới hạn: partial result, failure hay quarantine.

### 4.2. Visited set cần đúng scope

Visited set hữu ích cho graph traversal khi một node không nên được thăm hai lần trong cùng một path. Tuy nhiên, nó có thể làm sai thuật toán cần lặp nhiều lần qua cùng processor. Khi đó hãy dùng iteration counter, state version hoặc convergence check thay vì cấm node lặp tuyệt đối.

### 4.3. TTL và deadline

TTL giới hạn tuổi của event hoặc workflow. Cần chọn clock phù hợp:
- Dùng monotonic clock để đo thời lượng trong một process.
- Dùng timestamp/expiry có định nghĩa rõ khi deadline phải tồn tại qua process restart.
- Không dựa vào wall clock không đồng bộ giữa các worker để quyết định ordering.
- Khi event hết hạn, đưa vào terminal path có audit hoặc metric.

TTL không thay thế hop limit: một vòng rất nhanh có thể tạo hàng triệu event trước khi TTL hết hạn.

## 5. Expansion budget cho từng root event

Một root event nên có budget được truyền qua các descendant. Budget có thể giới hạn:
- Tổng số child event được tạo.
- Số child tối đa trên mỗi parent.
- Max hop.
- Max iteration.
- Tổng payload bytes.
- CPU time hoặc processing deadline.
- Số request ra external dependency.

Budget theo root ngăn một event có fan-out bất thường chiếm toàn bộ tài nguyên graph. Ngoài ra cần quota theo tenant, graph và toàn runtime để nhiều root event cùng lúc không cộng dồn thành overload.

### 5.1. Chọn đơn vị budget

Không chỉ đếm item nếu payload size thay đổi lớn. Một event 2 KB và một event 20 MB có chi phí khác nhau. Có thể dùng đồng thời:
- Event count budget.
- Byte budget.
- In-flight budget.
- Time/deadline budget.
- External call budget.

Budget nên được reserve trước khi publish child. Nếu chỉ tăng counter sau khi publish, nhiều worker song song có thể cùng vượt limit trước khi counter được cập nhật.

### 5.2. Java 17: budget thread-safe theo root event

Ví dụ sau giữ số child đã reserve bằng AtomicInteger. Mọi descendant của cùng root dùng chung một instance budget trong phạm vi một process.

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class ExpansionBudget {
    private final int maxChildren;
    private final int maxFanOutPerParent;
    private final int maxHops;
    private final long maxAgeNanos;
    private final long startedAtNanos = System.nanoTime();
    private final AtomicInteger reservedChildren = new AtomicInteger();

    public ExpansionBudget(
            int maxChildren,
            int maxFanOutPerParent,
            int maxHops,
            long maxAgeNanos) {
        if (maxChildren < 0
                || maxFanOutPerParent < 0
                || maxHops < 0
                || maxAgeNanos <= 0) {
            throw new IllegalArgumentException("invalid expansion limits");
        }

        this.maxChildren = maxChildren;
        this.maxFanOutPerParent = maxFanOutPerParent;
        this.maxHops = maxHops;
        this.maxAgeNanos = maxAgeNanos;
    }

    public boolean tryReserveChildren(int requested, int parentHop) {
        if (requested < 0 || parentHop < 0) {
            throw new IllegalArgumentException("counts must not be negative");
        }
        if (requested == 0) {
            return true;
        }
        if (requested > maxFanOutPerParent || parentHop >= maxHops) {
            return false;
        }
        if (isExpired()) {
            return false;
        }

        while (true) {
            int current = reservedChildren.get();
            if (requested > maxChildren - current) {
                return false;
            }

            if (reservedChildren.compareAndSet(
                    current,
                    current + requested)) {
                return true;
            }
        }
    }

    public int reservedChildren() {
        return reservedChildren.get();
    }

    public boolean isExpired() {
        return System.nanoTime() - startedAtNanos >= maxAgeNanos;
    }
}
~~~

Budget được reserve nguyên batch trước khi publish. Nếu publish một phần rồi gặp lỗi, phần reservation chưa dùng vẫn bị tính vào budget. Đây là cách bảo thủ để không vượt limit; hệ thống phức tạp hơn có thể dùng reservation token với commit/release rõ ràng.

### 5.3. Gắn budget vào envelope

~~~java
import java.util.Objects;

public record EventEnvelope<T>(
    String rootEventId,
    String eventId,
    int hop,
    int iteration,
    T payload,
    ExpansionBudget budget
) {
    public EventEnvelope {
        Objects.requireNonNull(rootEventId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(payload);
        Objects.requireNonNull(budget);

        if (rootEventId.isBlank() || eventId.isBlank()
                || hop < 0 || iteration < 0) {
            throw new IllegalArgumentException(
                "event IDs must not be blank and counters must be non-negative"
            );
        }
    }
}
~~~

Envelope giữ root ID để theo dõi toàn bộ descendant, event ID để deduplicate, hop/iteration để áp dụng termination policy và reference tới budget dùng chung.

Mỗi stage cần gọi `budget.isExpired()` trước khi thực hiện công việc hoặc phát output; chỉ kiểm tra lúc reserve child sẽ không ngăn một leaf event đã nằm trong queue chạy sau deadline. Với workflow sống qua process restart, lưu expiry timestamp theo clock contract của hệ thống thay vì dựa vào `System.nanoTime()`.

Trong hệ thống phân tán, không thể dùng một AtomicInteger trong JVM làm global budget. Cần lưu budget trong durable coordinator/state store, partition ownership hoặc chia quota có giới hạn cho từng worker rồi bảo đảm tổng quota không vượt global cap. Nếu process restart, budget phải được khôi phục cùng workflow state hoặc được cấp lại theo policy rõ ràng.

## 6. Phát child event có kiểm soát

Một processor không nên gọi publish lặp lại mà không kiểm tra số child. Mẫu xử lý:
1. Tính danh sách child hoặc số child dự kiến.
2. Kiểm tra max fan-out và max hop.
3. Reserve budget.
4. Tạo child envelope với root ID giữ nguyên và hop tăng một.
5. Publish vào bounded output.
6. Nếu không reserve được, đi vào terminal policy: reject, quarantine, aggregate hoặc fail workflow.

Với edge thông thường, giữ nguyên iteration. Khi đi qua feedback edge, tăng iteration trước khi gọi expander; max hops vẫn giới hạn tổng số edge traversal dù iteration counter bị reset hoặc scope thuật toán thay đổi.

~~~java
import java.util.List;
import java.util.function.Consumer;

public final class BoundedExpander {
    public record Child(String value) {}

    public static void expand(
            EventEnvelope<String> parent,
            List<Child> children,
            String edgeId,
            int nextIteration,
            Consumer<EventEnvelope<String>> output,
            Consumer<EventEnvelope<String>> rejected) {
        java.util.Objects.requireNonNull(parent);
        java.util.Objects.requireNonNull(output);
        java.util.Objects.requireNonNull(rejected);
        List<Child> safeChildren = List.copyOf(children);
        if (edgeId == null || edgeId.isBlank()
                || nextIteration < parent.iteration()) {
            throw new IllegalArgumentException("invalid edge or iteration");
        }

        if (!parent.budget().tryReserveChildren(
                safeChildren.size(),
                parent.hop())) {
            rejected.accept(parent);
            return;
        }

        int childIndex = 0;
        for (Child child : safeChildren) {
            String childId = parent.eventId()
                + "/" + edgeId + "/child-" + childIndex++;

            output.accept(new EventEnvelope<>(
                parent.rootEventId(),
                childId,
                parent.hop() + 1,
                nextIteration,
                child.value(),
                parent.budget()
            ));
        }
    }
}
~~~

Đây là ví dụ in-process. Consumer.accept trong production cần có contract về capacity, failure và ownership; nếu output queue đầy, publisher phải block/suspend hoặc reject theo policy. Không được silently drop child sau khi đã tính rằng workflow đã phát đủ output.

### 6.1. Idempotency key cho child

Child ID nên ổn định nếu cùng một parent event và cùng một logical output được tạo lại sau retry. Có thể tạo từ:
- Root event ID.
- Parent event ID.
- Processor/edge ID.
- Child index hoặc business key.
- Iteration/version nếu cùng một child có thể xuất hiện ở vòng khác.

Ví dụ root-17/normalize/parent-42/child-0 dễ truy vết hơn UUID ngẫu nhiên mới ở mỗi lần retry. Sink dùng key này để upsert/deduplicate side effect.

Nếu payload thay đổi theo lần chạy, cần đưa version hoặc iteration vào key để không gộp nhầm hai kết quả hợp lệ khác nhau.

## 7. Thiết kế feedback cycle có hội tụ

Feedback có thể là một phần của thuật toán, không phải lúc nào cũng là lỗi. Ví dụ:
- Lặp tính toán tới khi state ổn định.
- Retry workflow theo lịch.
- Phân tích dependency graph.
- Điều chỉnh tham số qua nhiều vòng.
- Reprocess event sau khi có dữ liệu bổ sung.

Một feedback cycle an toàn cần:
1. State và transition được định nghĩa.
2. Có convergence predicate hoặc stop condition.
3. Có max iterations/hops làm hard cap.
4. Có budget cho descendant và resource.
5. Có cách phát hiện oscillation hoặc không tiến triển.
6. Có kết quả rõ khi hết giới hạn.
7. Có trace nối các vòng theo root event.

### 7.1. Ví dụ fixed-point iteration

Giả sử một thuật toán cập nhật estimate cho tới khi thay đổi nhỏ hơn epsilon:

~~~java
import java.util.function.DoubleUnaryOperator;

public final class FixedPointLoop {
    public record Result(double value, int iterations, boolean converged) {}

    public static Result solve(
            double initial,
            double epsilon,
            int maxIterations,
            DoubleUnaryOperator update) {
        if (!Double.isFinite(initial)
                || !Double.isFinite(epsilon)
                || epsilon <= 0
                || maxIterations < 1
                || update == null) {
            throw new IllegalArgumentException("invalid convergence limits");
        }

        double current = initial;

        for (int iteration = 1; iteration <= maxIterations; iteration++) {
            double next = update.applyAsDouble(current);

            if (!Double.isFinite(next)) {
                throw new ArithmeticException("iteration produced a non-finite value");
            }

            if (Math.abs(next - current) <= epsilon) {
                return new Result(next, iteration, true);
            }

            current = next;
        }

        return new Result(current, maxIterations, false);
    }
}
~~~

Hết maxIterations không được tự đánh dấu là converged. Caller phải quyết định retry, báo không hội tụ, lưu partial result hoặc chuyển sang manual review. Với nhiều state dimension, convergence predicate phải xét toàn bộ state cần thiết, không chỉ một field thuận tiện.

### 7.2. Phát hiện oscillation

Nếu state luân phiên A → B → A → B, sai số giữa hai bước có thể không giảm. Có thể:
- Lưu hash/version của một số state gần nhất.
- Phát hiện state lặp.
- Đặt max iteration.
- Dùng damping hoặc thay đổi thuật toán nếu có cơ sở toán học.
- Dừng và báo non-converged.

Không chỉ dựa vào timeout để xử lý oscillation; cần phân biệt quá chậm với không tiến triển.

## 8. Backpressure trong graph có cycle

Bounded queue là cần thiết nhưng chưa đủ để bảo đảm cycle hoạt động.

### 8.1. Vì sao bounded queue vẫn có thể deadlock?

Giả sử A → B → C → A và mỗi edge có queue capacity 10. Nếu cả ba queue đều đầy, mỗi node có thể chờ output slot ở node kế tiếp trong khi node kế tiếp cũng chờ slot. Không có node nào có thể tiến lên để giải phóng queue.

~~~mermaid
flowchart LR
    A["A<br/>queue full"] --> B["B<br/>queue full"]
    B --> C["C<br/>queue full"]
    C --> A
~~~

Trong graph cyclic, blocking khi queue đầy có thể tạo circular wait. Cần xem xét:
- Credit-based flow control.
- Reserved capacity cho control/feedback token.
- Non-blocking offer với reject/retry có giới hạn.
- Scheduler công bằng để node có thể tiêu thụ input.
- Giới hạn số item đang giữ ngoài queue.
- Phân tích deadlock theo topology và tài nguyên.

### 8.2. Credit-based flow control

Một node chỉ phát khi downstream cấp credit. Credit được trả lại khi consumer giải phóng slot hoặc hoàn tất một đơn vị công việc. Trong cycle, cần khởi tạo đủ token/credit để graph có thể bắt đầu và tránh tất cả node cùng chờ.

Credit phải được accounting đúng khi:
- Item bị reject.
- Item bị retry.
- Một input fan-out thành nhiều output.
- Một output bị cancel.
- Worker fail giữa lúc giữ credit.
- Checkpoint/recovery khôi phục queue.

### 8.3. Chính sách khi queue đầy

| Policy | Hành vi | Khi phù hợp |
| --- | --- | --- |
| Block/suspend | Producer chờ capacity | Có thể truyền backpressure và không tạo circular wait |
| Reject | Từ chối item mới, trả overload signal | Có thể retry từ source với giới hạn |
| Spill | Ghi ra durable storage có quota | Cần hấp thụ burst và có disk budget |
| Drop | Bỏ item theo rule rõ ràng | Telemetry/best-effort event cho phép mất |
| Aggregate | Gộp nhiều item thành một | Metric hoặc update có thể coalesce |

Không chọn drop làm mặc định cho event nghiệp vụ. Không chọn spill nếu disk quota và replay semantics chưa được định nghĩa.

## 9. Giới hạn retry và ngăn retry storm

Retry là một nhánh mở rộng khác của graph. Mỗi retry cần metadata:
- Attempt number.
- First-seen time/deadline.
- Last error class.
- Root event ID.
- Idempotency key.
- Retry policy version.

Một retry policy an toàn thường có:
- Chỉ retry transient failure.
- Max attempts hoặc total retry budget.
- Exponential backoff.
- Jitter để tránh nhiều event retry cùng lúc.
- Global/per-tenant concurrency cap.
- Circuit breaker cho dependency.
- DLQ/quarantine khi hết budget.

Ví dụ delay có thể tăng theo attempt:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + jitter
\]

Trong thực tế cần tránh overflow khi tính exponent và giới hạn tổng deadline. Retry không nên vượt deadline của business operation.

### 9.1. Tách retry path khỏi normal path

Retry queue nên có routing và metrics riêng. Khi retry thành công, event quay về stage đã định với cùng idempotency key. Khi hết attempts, chuyển DLQ và dừng vòng.

Không để DLQ tự động nối lại normal input vô hạn. Replay từ DLQ cần thao tác được phân quyền, có audit, giới hạn batch và idempotency.

### 9.2. Circuit breaker và load shedding

Khi dependency liên tục lỗi:
- Circuit breaker mở để ngừng gửi request trong thời gian phục hồi.
- Load shedding từ chối hoặc giảm bớt work theo priority.
- Retry budget hạn chế số request retry.
- Admission control bảo vệ queue và connection pool.
- Health signal giúp scheduler giảm tải vào stage đang suy yếu.

Circuit breaker không tự xử lý dữ liệu đã bị từ chối. Cần quyết định giữ ở durable queue, chuyển DLQ, trả lỗi cho caller hay drop theo contract.

## 10. Quota và giới hạn tài nguyên theo scope

Chỉ giới hạn mỗi root event vẫn chưa đủ nếu có hàng triệu root event đồng thời. Cần budget nhiều tầng:

| Scope | Ví dụ giới hạn |
| --- | --- |
| Mỗi parent event | Max fan-out, max child bytes |
| Mỗi root workflow | Max descendants, max hops, max age |
| Mỗi tenant | In-flight events, queue bytes, CPU quota, retry budget |
| Mỗi graph | Total queue bytes, max active workflows, max branch count |
| Mỗi runtime | Heap, thread, file descriptors, network, disk/spool |
| External dependency | Concurrent calls, requests/sec, connection pool |

Quota phải được áp dụng tại điểm admission và phát sinh descendant. Chỉ kiểm tra sau khi item đã được enqueue thì có thể đã quá muộn.

### 10.1. Byte budget và payload amplification

Nếu mỗi stage thêm metadata hoặc copy payload, tổng bytes có thể tăng dù số item không tăng. Đo:
- Input bytes.
- Output bytes.
- Bytes retained trong queue.
- Serialized bytes qua network.
- State/checkpoint bytes.
- Bytes trong retry/DLQ.

Với payload lớn, tránh copy toàn bộ object khi chỉ cần reference immutable hoặc projection nhỏ. Tuy nhiên, không chia sẻ mutable payload giữa worker nếu ownership không rõ.

### 10.2. Tenant isolation

Một tenant có thể tạo feedback storm làm ảnh hưởng tenant khác. Áp dụng:
- Per-tenant expansion budget.
- Per-tenant queue/in-flight quota.
- Fair scheduling hoặc weighted fair queue.
- Retry budget riêng.
- Circuit breaker theo dependency/tenant khi cần.
- Metric và alert có tenant dimension đã kiểm soát cardinality.

Không dùng tenant ID không xác thực từ payload làm khóa quota. Tenant scope phải đến từ authenticated execution context.

## 11. Quan sát amplification trước khi hệ thống cạn tài nguyên

Các metric nên cho biết dữ liệu đang tăng ở đâu và vì sao.

| Metric | Ý nghĩa |
| --- | --- |
| Expansion ratio | Output count / input count tại node |
| Descendants per root | Tổng event con theo root |
| Max hop / iteration | Độ sâu hoặc số vòng cao nhất |
| Cycle traversal count | Số lần đi qua feedback edge |
| Queue depth và queue bytes | Backlog hiện tại |
| Queue age | Tuổi của item cũ nhất |
| In-flight count | Item đang xử lý hoặc chờ side effect |
| Retry amplification | Số lần retry trên mỗi original event |
| Join cardinality | Số cặp output trên mỗi key/window |
| Budget rejection | Số event bị chặn do hết budget |
| Circuit state | Closed/open/half-open |
| Dropped/quarantined | Event bị loại hoặc cách ly theo policy |

### 11.1. Trace theo root event

Mỗi descendant nên mang:
- Root event ID.
- Event/parent ID.
- Processor/edge ID.
- Hop và iteration.
- Attempt number.
- Graph version.
- Tenant/project scope.
- Budget usage.

Trace này cho phép tìm root event tạo ra lượng descendant bất thường và node/edge khuếch đại mạnh nhất. Tránh dùng root ID hoặc event ID làm metric label; dùng trace/log có kiểm soát để không tạo cardinality vô hạn.

### 11.2. Alert theo xu hướng

Cảnh báo trước khi queue chạm giới hạn:
- Expansion ratio tăng liên tục.
- Descendant count P99 vượt baseline.
- Queue age tăng dù arrival rate ổn định.
- Retry rate tăng nhanh.
- Budget rejection tăng.
- Một SCC có cycle traversal tăng nhưng completion không tăng.
- State bytes hoặc join cardinality vượt quota.

Kết hợp metric tốc độ đến và tốc độ hoàn tất. Queue depth đơn lẻ có thể tăng tạm thời trong burst bình thường; queue age và completion rate giúp phân biệt burst ngắn với overload kéo dài.

## 12. Quy trình xử lý khi phát hiện runaway expansion

Khi graph bắt đầu tăng dữ liệu bất thường:
1. Xác định root event, tenant, graph version và edge có expansion ratio cao.
2. Dừng hoặc giới hạn admission cho nguồn gây tải theo policy.
3. Mở circuit breaker hoặc giảm concurrency ở dependency đang lỗi.
4. Tạm dừng feedback/retry route nếu có thể làm an toàn.
5. Giữ dữ liệu cần phục hồi trong durable queue/DLQ có quota.
6. Kiểm tra duplicate route, join cardinality và điều kiện dừng.
7. Áp dụng budget/hop/iteration cap.
8. Replay có giới hạn sau khi sửa graph và xác nhận idempotency.
9. Theo dõi queue age, completion rate và budget rejection sau phục hồi.

Không xóa queue hoặc state ngay khi thấy backlog lớn nếu chưa biết delivery contract. Việc xóa có thể làm mất event đã được chấp nhận nhưng chưa commit.

## 13. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cycle không có termination contract | Event chạy mãi | Max hops/iterations, convergence hoặc deadline |
| Fan-out không có max output | Exponential growth | Per-parent fan-out và per-root descendant budget |
| Chỉ giới hạn queue theo item | Payload lớn làm cạn memory | Giới hạn bytes và item count |
| Dùng TTL thay cho hop limit | Cycle nhanh vẫn tạo quá nhiều event | Kết hợp TTL với hop/expansion budget |
| Queue đầy thì mọi node block | Circular wait/deadlock | Credit, scheduler policy hoặc non-blocking admission |
| Retry mọi lỗi ngay lập tức | Retry storm | Phân loại lỗi, backoff, jitter, max attempts |
| DLQ nối thẳng về source | Poison event quay lại vô hạn | Replay có kiểm soát và idempotency |
| Join không giới hạn cardinality | Tích Descartes và state growth | Limit per-key/window, aggregate hoặc reject |
| Dedupe chỉ dùng event ID mới ngẫu nhiên | Retry tạo ID khác và side effect lặp | Stable idempotency key theo root/parent/edge |
| Chỉ có quota toàn runtime | Một tenant chiếm hết tài nguyên | Quota theo tenant và fair scheduling |
| Chỉ nhìn queue depth | Phát hiện muộn hoặc hiểu sai burst | Theo dõi queue age, expansion ratio và completion rate |
| Xóa backlog khi incident | Mất accepted work | Quarantine, checkpoint và replay theo policy |

## 14. Checklist review feedback và expansion

**Topology và semantics**
1. Có phát hiện SCC/cycle trong graph không?
2. Mỗi cycle có owner và termination contract?
3. Fan-out tối đa của từng node đã được định nghĩa?
4. Join cardinality theo key/window có giới hạn?
5. Có duplicate route hoặc retry route quay về normal path?

**Budget và flow control**
6. Có max hops/iterations/deadline?
7. Có convergence predicate nếu thuật toán cần hội tụ?
8. Có per-parent và per-root expansion budget?
9. Có giới hạn bytes, queue và in-flight?
10. Cycle có thể deadlock khi bounded queue đầy không?
11. Có credit hoặc scheduling policy tránh circular wait?
12. Retry có max attempts, backoff, jitter và budget?

**Isolation và vận hành**
13. Có quota theo tenant, graph và runtime?
14. Có circuit breaker và load shedding?
15. Có idempotency key ổn định cho descendant/retry?
16. Có metric expansion ratio, queue age và cycle traversal?
17. Trace có root/parent/edge/hop/iteration?
18. Có quy trình pause, quarantine và replay khi runaway?

## 15. Bài tập tự luyện

**Bài 1 — Fan-out.**

Một event tạo năm child và mỗi child lại tạo năm child trong bốn vòng. Có bao nhiêu child được tạo, chưa tính root?

*Gợi ý:* Tính 5 + 25 + 125 + 625 = 780 child.

**Bài 2 — Feedback gain.**

Một cycle có hệ số reproduction trung bình m = 1,2. Điều gì có thể xảy ra nếu không có hard cap?

*Gợi ý:* Số event kỳ vọng tăng theo thế hệ; vẫn cần budget ngay cả khi trung bình của một số workload khác nhỏ hơn 1.

**Bài 3 — TTL.**

Một event có TTL 10 giây nhưng cycle xử lý mỗi vòng trong 1 ms. TTL có đủ để ngăn amplification không?

*Gợi ý:* Không. Event có thể đi qua rất nhiều vòng trước khi hết TTL; cần max hops/iterations và descendant budget.

**Bài 4 — Join explosion.**

Một key có 100 record ở stream A và 250 record ở stream B trong cùng window. Join many-to-many có thể tạo bao nhiêu cặp?

*Gợi ý:* Tối đa 25.000 cặp trước khi áp dụng filter/dedup.

**Bài 5 — Retry storm.**

Remote service lỗi trong 30 giây và 50.000 event đều retry ngay lập tức. Những policy nào giảm khuếch đại tải?

*Gợi ý:* Exponential backoff, jitter, retry budget, circuit breaker, concurrency cap và DLQ.

**Bài 6 — Cycle deadlock.**

Ba node A → B → C → A đều dùng bounded blocking queue. Khi cả ba queue đầy, điều gì có thể xảy ra?

*Gợi ý:* Circular wait. Cần phân tích credit, reserved capacity và scheduling, không chỉ tăng queue size.

**Bài 7 — Tenant fairness.**

Một tenant tạo feedback storm và chiếm hết worker. Làm thế nào bảo vệ tenant khác?

*Gợi ý:* Per-tenant quota, weighted fair scheduling, admission control và retry budget.

**Bài 8 — Convergence.**

Một thuật toán lặp chạm maxIterations nhưng sai số vẫn lớn hơn epsilon. Có được đánh dấu thành công không?

*Gợi ý:* Không. Trả non-converged/failure hoặc partial result theo contract; ghi lại state và metric.

## Kết luận

Fan-out, feedback, retry và join đều có thể làm số event hoặc bytes tăng nhanh. Muốn graph ổn định, hãy định lượng amplification, phát hiện cycle, định nghĩa termination/convergence và áp dụng budget ở cấp parent, root, tenant, graph và runtime. Hop limit, iteration limit, TTL và deduplication giải quyết các khía cạnh khác nhau nên thường cần kết hợp.

Bounded queue và backpressure giúp giới hạn backlog nhưng cycle còn có nguy cơ circular wait; cần credit hoặc scheduling policy phù hợp. Kết hợp retry budget, circuit breaker, load shedding, byte quota, metrics và trace theo root event để phát hiện runaway expansion sớm và phục hồi mà không làm mất dữ liệu đã được chấp nhận.
