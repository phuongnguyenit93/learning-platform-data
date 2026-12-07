# Mô hình hóa một biểu thức thành DAG và thực thi theo phụ thuộc

## 1. Mục tiêu dự án

Trong dự án này, bạn xây dựng một bộ thực thi biểu thức số học theo mô hình **dataflow graph**. Mỗi giá trị hoặc phép tính là một node; các cạnh có hướng biểu diễn quan hệ phụ thuộc. Bộ thực thi kiểm tra graph, xác định thứ tự hợp lệ và chạy các node độc lập song song bằng Java 17 và `CompletableFuture`.

Đầu vào là một DAG đã được mô hình hóa trong code. Đầu ra là giá trị của node đích cùng thông tin trạng thái của các node trung gian. Dự án tập trung vào ba năng lực:

1. Biểu diễn một biểu thức thành Directed Acyclic Graph (DAG).
2. Kiểm tra dependency, node tham chiếu và chu trình trước khi chạy.
3. Thực thi node khi tất cả dependency của nó đã hoàn tất, đồng thời tận dụng song song ở các nhánh độc lập.

Bạn sẽ hoàn thành một chương trình console có thể chạy bằng JDK 17, không cần framework dataflow bên ngoài. Cách làm này giúp nhìn rõ graph, dependency và cơ chế lập lịch trước khi chuyển sang runtime phân tán.

```mermaid
flowchart TD
    A["a = 6"] --> SUM["sum = a + b"]
    B["b = 4"] --> SUM
    A --> MUL["product = a * c"]
    C["c = 3"] --> MUL
    SUM --> COMBINE["combine = sum * product"]
    MUL --> COMBINE
    COMBINE --> RESULT["result = combine - b"]
    B --> RESULT
```

Biểu thức tương ứng:

\[
result=(a+b)\times(a\times c)-b
\]

Với `a=6`, `b=4`, `c=3`:

\[
result=(6+4)\times(6\times3)-4=176
\]

Hai nhánh `sum` và `product` có thể chạy độc lập sau khi các input của chúng sẵn sàng. Node `combine` phải đợi cả hai nhánh; node `result` phải đợi `combine` và `b`.

## 2. Bối cảnh trong module DATAFLOW_PROGRAMMING

Module **DATAFLOW_PROGRAMMING** giúp bạn hiểu mô hình lập trình dataflow, nơi tác vụ thực thi theo luồng dữ liệu và quan hệ phụ thuộc được biểu diễn bằng đồ thị. Nội dung module bao gồm thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams.

Bài thuộc chương **Dự án thực hành**. Nó kết nối các khái niệm graph, dependency, topological ordering, scheduling và asynchronous execution thành một chương trình có thể chạy và kiểm thử.

Sau dự án, bạn có thể:

- Chuyển một biểu thức thành node và directed edge.
- Phân biệt DAG với cây biểu thức và graph có chu trình.
- Kiểm tra dependency bị thiếu, node trùng ID và cycle.
- Tính topological order bằng thuật toán Kahn.
- Tạo một future cho mỗi node và tái sử dụng future khi nhiều node cùng phụ thuộc vào một kết quả.
- Chạy các node sẵn sàng trên executor mà không block thread để chờ dependency.
- Xử lý lỗi và xác định phạm vi ảnh hưởng tới node downstream.
- Đo thời gian thực thi theo node và đánh giá giới hạn của executor.

## 3. Phạm vi và yêu cầu đầu ra

### 3.1. Chức năng bắt buộc

| Mã | Yêu cầu | Kết quả mong đợi |
|---|---|---|
| FR-01 | Khai báo node với ID, dependency và phép tính | Graph mô tả đúng biểu thức |
| FR-02 | Phát hiện ID node trùng | Graph không hợp lệ bị từ chối |
| FR-03 | Phát hiện dependency không tồn tại | Báo rõ node tham chiếu bị thiếu |
| FR-04 | Phát hiện chu trình | Không thực thi graph cyclic |
| FR-05 | Tạo topological order | Mọi dependency đứng trước consumer |
| FR-06 | Thực thi theo dependency | Node chỉ chạy khi input đã hoàn tất |
| FR-07 | Tận dụng nhánh độc lập | Node không phụ thuộc nhau có thể chạy đồng thời |
| FR-08 | Dùng chung kết quả node | Một node chỉ được tính một lần trong một lần chạy graph |
| FR-09 | Lan truyền lỗi | Node downstream phụ thuộc vào node lỗi sẽ không chạy phép tính |
| FR-10 | Trả kết quả node đích | Với biểu thức mẫu, kết quả là 176 |

### 3.2. Giới hạn có chủ đích

Dự án dùng giá trị `long` và graph được khai báo bằng code. Bạn chưa cần viết parser cho chuỗi biểu thức, tối ưu common subexpression, phân tán task qua network hoặc persist graph. Các phần này là hướng mở rộng sau khi evaluator cơ bản hoạt động.

Các phép tính trong ví dụ là pure function: cùng input sẽ cho cùng output và không tạo side effect. Điều này giúp retry, kiểm thử và thực thi song song dễ dự đoán hơn.

## 4. Môi trường và cách tổ chức project

Yêu cầu:

- JDK 17 trở lên.
- Terminal có `javac` và `java` trong PATH.
- Một thư mục làm việc riêng cho dự án.

Project tối thiểu:

```text
dag-expression/
└── DagExpressionDemo.java
```

Chương trình đặt các kiểu `Node`, `Dag` và `DagExecutor` thành nested type trong một file để có thể biên dịch trực tiếp. Khi project lớn hơn, bạn có thể tách chúng thành package riêng.

Biên dịch và chạy:

```bash
javac --release 17 DagExpressionDemo.java
java DagExpressionDemo
```

Kết quả chính:

```text
Topological order: [a, b, c, sum, product, combine, result]
sum = 10
product = 18
combine = 180
result = 176
PASS: shared dependency evaluated once
PASS: topological order respects dependencies
PASS: unknown dependency rejected
PASS: cycle rejected
PASS: self cycle rejected
PASS: downstream failure propagated
PASS: independent branch completed
```

Thứ tự node có thể khác nếu thứ tự khai báo hoặc cấu trúc queue thay đổi, miễn là mọi dependency được xử lý trước consumer. Không dùng thứ tự in ra làm bằng chứng rằng các node đã chạy tuần tự; topological order chỉ là thứ tự hợp lệ để xây dựng lịch.

## 5. Thiết kế mô hình dữ liệu

### 5.1. Node

Mỗi node có ba thành phần:

| Field | Ý nghĩa |
|---|---|
| `id` | Định danh duy nhất trong graph |
| `dependencies` | Danh sách ID của node cung cấp input |
| `operation` | Hàm nhận danh sách giá trị dependency và trả kết quả |

Node hằng số không có dependency. Node phép tính có một hoặc nhiều dependency. Với biểu thức mẫu:

| Node | Dependencies | Operation |
|---|---|---|
| a | — | Trả 6 |
| b | — | Trả 4 |
| c | — | Trả 3 |
| sum | a, b | a + b |
| product | a, c | a × c |
| combine | sum, product | sum × product |
| result | combine, b | combine − b |

### 5.2. Directed edge

Nếu node `x` phụ thuộc vào node `a`, tạo cạnh `a → x`. Cạnh đi theo chiều dữ liệu từ producer tới consumer. Không đảo chiều cạnh khi tính indegree.

### 5.3. DAG

Directed Acyclic Graph là graph có hướng và không có chu trình. Một node có thể có nhiều consumer. Đây là điểm khác biệt quan trọng giữa DAG và cây biểu thức: node `a` được dùng lại ở cả `sum` và `product`, nên graph có shared dependency.

### 5.4. Tách graph khỏi executor

`Dag` chịu trách nhiệm cấu trúc và tính hợp lệ. `DagExecutor` chịu trách nhiệm thực thi. Tách hai phần giúp kiểm tra graph độc lập với thread pool và cho phép thay scheduler mà không đổi mô hình dữ liệu.

## 6. Thiết kế thuật toán kiểm tra graph

Trước khi tạo bất kỳ task nào, xác minh:

1. Danh sách node không rỗng.
2. ID không null/rỗng và không trùng.
3. Mọi dependency đều tham chiếu node có thật.
4. Một node không khai báo lặp cùng dependency.
5. Graph không có cycle.

Không nên bắt đầu thực thi rồi mới phát hiện cycle. Khi đó một số node có thể đã chạy hoặc tạo side effect trước khi graph bị từ chối.

### 6.1. Topological sort bằng Kahn

Thuật toán Kahn:

1. Tính indegree của mỗi node bằng số dependency đầu vào.
2. Đưa node có indegree bằng 0 vào queue.
3. Lấy một node khỏi queue và thêm vào kết quả.
4. Với mỗi consumer của node đó, giảm indegree một đơn vị.
5. Khi consumer có indegree bằng 0, đưa nó vào queue.
6. Nếu số node trong kết quả nhỏ hơn tổng số node, graph có cycle.

Độ phức tạp:

\[
O(V+E)
\]

Trong đó V là số node và E là số cạnh dependency.

### 6.2. Vì sao Kahn phát hiện cycle?

Node nằm trong cycle luôn còn ít nhất một dependency chưa được loại bỏ khỏi cycle. Vì vậy nó không thể có indegree về 0 trong quá trình xử lý. Sau khi queue rỗng, nếu còn node chưa được đưa vào kết quả thì graph chứa cycle.

### 6.3. Kiểm tra dependency bị thiếu

Kahn chỉ xử lý graph đã có tập node hợp lệ. Trước khi chạy Kahn, duyệt từng dependency và kiểm tra ID tồn tại. Điều này tạo thông báo lỗi cụ thể hơn việc để lỗi null xuất hiện khi executor tra map.

## 7. Cài đặt hoàn chỉnh bằng Java 17

Tạo file `DagExpressionDemo.java` với nội dung sau:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Queue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

public class DagExpressionDemo {

    record Node(
            String id,
            List<String> dependencies,
            Function<List<Long>, Long> operation) {

        Node {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException(
                        "Node id must not be blank");
            }
            dependencies = List.copyOf(dependencies);
            if (new HashSet<>(dependencies).size()
                    != dependencies.size()) {
                throw new IllegalArgumentException(
                        "Duplicate dependency in node: " + id);
            }
            Objects.requireNonNull(operation, "operation");
        }

        static Node constant(String id, long value) {
            return new Node(id, List.of(), ignored -> value);
        }

        static Node compute(
                String id,
                List<String> dependencies,
                Function<List<Long>, Long> operation) {
            return new Node(id, dependencies, operation);
        }
    }

    static final class Dag {
        private final Map<String, Node> nodes;

        Dag(List<Node> definitions) {
            Objects.requireNonNull(definitions, "definitions");
            if (definitions.isEmpty()) {
                throw new IllegalArgumentException(
                        "DAG must contain at least one node");
            }

            Map<String, Node> copy = new LinkedHashMap<>();
            for (Node node : definitions) {
                Objects.requireNonNull(node, "node");
                if (copy.putIfAbsent(node.id(), node) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate node id: " + node.id());
                }
            }

            for (Node node : copy.values()) {
                for (String dependency : node.dependencies()) {
                    if (!copy.containsKey(dependency)) {
                        throw new IllegalArgumentException(
                                "Node " + node.id()
                                + " references missing dependency "
                                + dependency);
                    }
                }
            }

            this.nodes = Collections.unmodifiableMap(copy);
            topologicalOrder(); // Reject cycles before execution.
        }

        List<Node> topologicalOrder() {
            Map<String, Integer> indegree = new LinkedHashMap<>();
            Map<String, List<String>> consumers = new LinkedHashMap<>();

            for (Node node : nodes.values()) {
                indegree.put(node.id(), node.dependencies().size());
                consumers.put(node.id(), new ArrayList<>());
            }

            for (Node node : nodes.values()) {
                for (String dependency : node.dependencies()) {
                    consumers.get(dependency).add(node.id());
                }
            }

            Queue<String> ready = new ArrayDeque<>();
            indegree.forEach((id, degree) -> {
                if (degree == 0) {
                    ready.add(id);
                }
            });

            List<Node> ordered = new ArrayList<>();
            while (!ready.isEmpty()) {
                String id = ready.remove();
                ordered.add(nodes.get(id));

                for (String consumer : consumers.get(id)) {
                    int remaining = indegree.compute(
                            consumer,
                            (ignored, degree) -> degree - 1);
                    if (remaining == 0) {
                        ready.add(consumer);
                    }
                }
            }

            if (ordered.size() != nodes.size()) {
                throw new IllegalArgumentException(
                        "DAG contains a cycle");
            }
            return List.copyOf(ordered);
        }

        Map<String, Node> nodes() {
            return nodes;
        }
    }

    static final class DagExecutor {
        private final Executor executor;

        DagExecutor(Executor executor) {
            this.executor = Objects.requireNonNull(
                    executor, "executor");
        }

        Map<String, CompletableFuture<Long>> execute(Dag dag) {
            Map<String, CompletableFuture<Long>> futures =
                    new LinkedHashMap<>();

            for (Node node : dag.topologicalOrder()) {
                List<CompletableFuture<Long>> inputs =
                        node.dependencies().stream()
                                .map(futures::get)
                                .toList();

                CompletableFuture<Void> ready =
                        CompletableFuture.allOf(
                                inputs.toArray(
                                        CompletableFuture<?>[]::new));

                CompletableFuture<Long> value =
                        ready.thenApplyAsync(ignored -> {
                            List<Long> arguments = inputs.stream()
                                    .map(CompletableFuture::join)
                                    .toList();
                            Long result =
                                    node.operation().apply(arguments);
                            return Objects.requireNonNull(
                                    result,
                                    "Node returned null: " + node.id());
                        }, executor);

                futures.put(node.id(), value);
            }

            return Collections.unmodifiableMap(futures);
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            AtomicInteger aExecutions = new AtomicInteger();

            Dag expression = new Dag(List.of(
                    Node.compute("a", List.of(), ignored -> {
                        aExecutions.incrementAndGet();
                        return 6L;
                    }),
                    Node.constant("b", 4L),
                    Node.constant("c", 3L),
                    Node.compute("sum", List.of("a", "b"),
                            values -> Math.addExact(
                                    values.get(0), values.get(1))),
                    Node.compute("product", List.of("a", "c"),
                            values -> Math.multiplyExact(
                                    values.get(0), values.get(1))),
                    Node.compute("combine", List.of("sum", "product"),
                            values -> Math.multiplyExact(
                                    values.get(0), values.get(1))),
                    Node.compute("result", List.of("combine", "b"),
                            values -> Math.subtractExact(
                                    values.get(0), values.get(1)))
            ));

            System.out.println("Topological order: "
                    + expression.topologicalOrder().stream()
                            .map(Node::id)
                            .toList());
            verifyTopologicalOrder(expression);

            Map<String, CompletableFuture<Long>> results =
                    new DagExecutor(pool).execute(expression);
            CompletableFuture.allOf(
                    results.values().toArray(
                            CompletableFuture<?>[]::new)).join();

            assertValue(results, "sum", 10L);
            assertValue(results, "product", 18L);
            assertValue(results, "combine", 180L);
            assertValue(results, "result", 176L);

            if (aExecutions.get() != 1) {
                throw new AssertionError(
                        "Shared node a must execute exactly once");
            }
            System.out.println(
                    "PASS: shared dependency evaluated once");

            verifyInvalidGraphs();
            verifyFailurePropagation(pool);
        } finally {
            shutdown(pool);
        }
    }

    private static void assertValue(
            Map<String, CompletableFuture<Long>> results,
            String id,
            long expected) {
        long actual = results.get(id).join();
        if (actual != expected) {
            throw new AssertionError(
                    id + ": expected " + expected + ", got " + actual);
        }
        System.out.println(id + " = " + actual);
    }

    private static void verifyInvalidGraphs() {
        expectInvalid("unknown dependency", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("missing"),
                                ignored -> 1L))));

        expectInvalid("cycle", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("y"),
                                values -> values.get(0)),
                        Node.compute("y", List.of("x"),
                                values -> values.get(0)))));

        expectInvalid("self cycle", () ->
                new Dag(List.of(
                        Node.compute("x", List.of("x"),
                                values -> values.get(0)))));

        expectInvalid("duplicate node id", () ->
                new Dag(List.of(
                        Node.constant("x", 1L),
                        Node.constant("x", 2L))));
    }

    private static void verifyTopologicalOrder(Dag dag) {
        List<Node> order = dag.topologicalOrder();
        Map<String, Integer> positions = new LinkedHashMap<>();
        for (int i = 0; i < order.size(); i++) {
            positions.put(order.get(i).id(), i);
        }
        for (Node node : order) {
            for (String dependency : node.dependencies()) {
                if (positions.get(dependency) >= positions.get(node.id())) {
                    throw new AssertionError(
                            "Dependency must precede consumer: "
                            + dependency + " -> " + node.id());
                }
            }
        }
        System.out.println("PASS: topological order respects dependencies");
    }

    private static void expectInvalid(
            String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(
                    "Expected invalid graph: " + label);
        } catch (IllegalArgumentException expected) {
            System.out.println("PASS: " + label + " rejected");
        }
    }

    private static void verifyFailurePropagation(Executor executor) {
        Dag graph = new Dag(List.of(
                Node.constant("input", 1L),
                Node.compute("broken", List.of("input"), values -> {
                    throw new IllegalStateException("simulated failure");
                }),
                Node.compute("dependent", List.of("broken"),
                        values -> values.get(0) + 1L),
                Node.constant("independent", 7L)
        ));

        Map<String, CompletableFuture<Long>> results =
                new DagExecutor(executor).execute(graph);

        try {
            results.get("dependent").join();
            throw new AssertionError(
                    "Dependent node should fail");
        } catch (CompletionException expected) {
            System.out.println(
                    "PASS: downstream failure propagated");
        }

        long independent = results.get("independent").join();
        if (independent != 7L) {
            throw new AssertionError(
                    "Independent branch should still complete");
        }
        System.out.println(
                "PASS: independent branch completed");
    }

    private static void shutdown(ExecutorService pool) {
        pool.shutdown();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

## 8. Đọc luồng thực thi

### 8.1. Xây dựng graph trước khi chạy

Constructor của `Dag` tạo map theo ID, kiểm tra ID trùng và dependency không tồn tại, sau đó gọi `topologicalOrder()` để từ chối cycle. Như vậy graph không hợp lệ bị loại trước khi executor tạo task.

### 8.2. Tạo future theo topological order

`DagExecutor` duyệt node theo topological order. Khi xử lý một node, future của mọi dependency đã có trong map. Nó gom các future đầu vào và tạo:

```java
CompletableFuture<Void> ready =
        CompletableFuture.allOf(inputFutures);
```

`allOf` hoàn tất khi tất cả dependency hoàn tất. Sau đó `thenApplyAsync` đưa operation lên executor. Các node cùng sẵn sàng có thể được worker khác nhau xử lý đồng thời.

### 8.3. Vì sao có thể dùng join bên trong operation?

Operation chỉ được chạy sau khi `allOf` hoàn tất thành công. Vì vậy các future đầu vào đã hoàn tất khi lambda gọi `join()`; thao tác này lấy kết quả đã có, không chờ một dependency đang chạy. Tránh gọi `join()` trước `allOf` vì điều đó có thể block worker và gây starvation/deadlock khi executor nhỏ.

### 8.4. Shared dependency chỉ có một future

Map `futures` lưu đúng một future cho mỗi node ID. Nếu hai consumer cùng phụ thuộc vào `a`, cả hai lấy cùng future. Operation của `a` không bị tạo lại theo từng consumer.

Đây là điểm giúp DAG chia sẻ computation hiệu quả hơn việc nhân bản thành hai nhánh cây độc lập.

### 8.5. Parallelism bị giới hạn bởi graph và executor

Executor có bốn worker trong ví dụ, nhưng graph không có nghĩa là luôn có bốn node chạy đồng thời. Chỉ các node đã đủ dependency mới sẵn sàng; critical path và số nhánh độc lập giới hạn mức song song.

## 9. Các mốc triển khai dự án

Thực hiện theo thứ tự để có thể kiểm tra từng lớp:

| Mốc | Công việc | Điều kiện hoàn tất |
|---|---|---|
| M1 | Tạo Node và khai báo biểu thức | Mỗi node có ID, dependency và operation |
| M2 | Tạo Dag và validate | Từ chối ID trùng, dependency thiếu và cycle |
| M3 | Cài Kahn topological sort | Mọi edge đi từ node trước tới consumer sau |
| M4 | Cài DagExecutor | Một future/node, dependency được chờ bằng allOf |
| M5 | Chạy biểu thức mẫu | Node đích cho kết quả 176 |
| M6 | Kiểm thử shared dependency | Node a thực thi đúng một lần |
| M7 | Kiểm thử lỗi | Node downstream lỗi; nhánh độc lập vẫn hoàn tất |
| M8 | Thêm metrics và báo cáo | Có duration, trạng thái và node lỗi |

Không chuyển sang tuning concurrency trước khi kiểm thử kết quả và failure semantics.

## 10. Kiểm thử tính đúng đắn

### 10.1. Test topological order

Với mỗi node, vị trí của tất cả dependency trong order phải nhỏ hơn vị trí của node đó. Không yêu cầu một thứ tự duy nhất giữa các node độc lập.

### 10.2. Test graph không hợp lệ

| Trường hợp | Input | Kết quả |
|---|---|---|
| Dependency thiếu | x phụ thuộc missing | Reject trước execution |
| ID trùng | Hai node cùng ID x | Reject |
| Cycle trực tiếp | x → y → x | Reject |
| Self-cycle | x phụ thuộc chính x | Reject |
| Graph rỗng | Không có node | Reject |
| Dependency lặp | x khai báo [a, a] | Reject |

### 10.3. Test giá trị

Kiểm tra các node trung gian, không chỉ node đích. Nếu chỉ kiểm tra 176, một lỗi ở hai node có thể vô tình bù trừ cho nhau.

Expected:

| Node | Giá trị |
|---|---:|
| a | 6 |
| b | 4 |
| c | 3 |
| sum | 10 |
| product | 18 |
| combine | 180 |
| result | 176 |

### 10.4. Test shared dependency

Dùng `AtomicInteger` tăng trong operation của node `a`. Sau khi mọi future thành công, xác nhận counter bằng 1. Điều này kiểm tra executor dùng chung future theo node ID.

### 10.5. Test failure propagation

Cho node `broken` ném exception. Node `dependent` phải hoàn tất exceptional và operation của nó không chạy. Node `independent` không phụ thuộc `broken` vẫn có thể hoàn tất thành công.

Lưu ý: `CompletableFuture.allOf` trên toàn bộ graph sẽ exceptional nếu có ít nhất một future lỗi. Khi cần kết quả từng nhánh, quan sát từng future riêng hoặc tạo một lớp tổng hợp trạng thái không làm mất lỗi gốc.

## 11. Failure semantics và giới hạn của ví dụ

### 11.1. Dependency lỗi

Nếu một dependency lỗi, `allOf` của consumer hoàn tất exceptional; lambda tính toán của consumer không chạy. Lỗi tiếp tục lan tới các node downstream phụ thuộc vào consumer đó.

### 11.2. Nhánh độc lập

Lỗi ở một nhánh không tự động hủy các nhánh không có dependency với nhánh đó. Đây là hành vi hữu ích khi graph có nhiều output độc lập.

### 11.3. Cancellation

Hủy một future consumer không mặc nhiên hủy các dependency future được chia sẻ. Trong graph thực tế, cancellation cần policy rõ ràng: hủy toàn graph, hủy các descendant, hay chỉ bỏ quan tâm tới một output. Không tự ý propagate cancellation tới shared node nếu còn consumer khác.

### 11.4. Retry

Chỉ retry operation có semantics phù hợp. Pure computation có thể chạy lại dễ hơn side effect. Nếu node ghi database hoặc gọi API, cần idempotency key, deduplication hoặc transaction boundary trước khi retry.

### 11.5. Arithmetic overflow

Kiểu `long` có giới hạn. Ví dụ dùng `Math.addExact`, `Math.multiplyExact` và `Math.subtractExact` để ném `ArithmeticException` khi overflow thay vì âm thầm wrap-around. Với số thập phân hoặc độ chính xác tài chính, hãy chọn kiểu dữ liệu và rounding rule phù hợp.

## 12. Quan sát và đo hiệu năng

Để hiểu executor, ghi metric theo node:

| Metric | Ý nghĩa |
|---|---|
| Node ready count | Số node đã đủ dependency |
| Queue wait | Thời gian từ lúc dependency hoàn tất tới lúc worker bắt đầu |
| Execution duration | Thời gian chạy operation |
| Completion status | Success, failed hoặc cancelled |
| Active worker | Số worker đang thực thi |
| Executor queue depth | Số task đang chờ worker |
| Critical path duration | Tổng thời gian trên đường dependency dài nhất |
| Graph completion time | Từ lúc bắt đầu tới lúc output đích hoàn tất |

### 12.1. Tách queue wait và execution time

Nếu node mất 500 ms từ lúc dependency sẵn sàng tới lúc hoàn tất, chưa thể kết luận operation tốn 500 ms. Nó có thể chờ executor 450 ms và chỉ xử lý 50 ms. Đo hai khoảng riêng để biết cần tối ưu scheduler hay computation.

### 12.2. Critical path

Với DAG có thời lượng node đã đo, critical path là đường phụ thuộc có tổng thời gian lớn nhất. Thêm worker chỉ giúp khi có node độc lập để chạy song song; nó không rút ngắn một chuỗi dependency bắt buộc nối tiếp.

### 12.3. Cardinality của metric

Dùng graph ID, node type hoặc tên operation có tập giá trị giới hạn. Không dùng event ID hay raw key làm label metric. ID cụ thể nên đặt trong trace/log có sampling.

### 12.4. Instrumentation không được làm chậm graph

Metric adapter nên non-blocking, best-effort và không ném exception vào operation. Nếu ghi log đồng bộ hoặc export metric qua network trong worker thread, telemetry có thể trở thành bottleneck mới.

### 12.5. Đo queue wait và execution duration

Đặt timestamp khi dependency cuối cùng hoàn tất, rồi đo lúc executor bắt đầu chạy operation. Ví dụ dưới đây là phần instrumentation bổ sung trong `DagExecutor`; cần import `AtomicLong` và cung cấp một adapter `NodeMetrics` non-blocking:

```java
interface NodeMetrics {
    void recordQueueWait(String nodeId, long nanos);
    void recordExecution(String nodeId, long nanos);
    void recordFailure(String nodeId, Throwable error);
}
```

Trong `DagExecutor`, thêm field `private final NodeMetrics metrics` và truyền adapter này qua constructor.

```java
AtomicLong readyAt = new AtomicLong();
ready.whenComplete((ignored, error) -> {
    if (error == null) {
        readyAt.set(System.nanoTime());
    }
});

CompletableFuture<Long> value = ready.thenApplyAsync(ignored -> {
    long started = System.nanoTime();
    metrics.recordQueueWait(
            node.id(), started - readyAt.get());
    try {
        List<Long> arguments = inputs.stream()
                .map(CompletableFuture::join)
                .toList();
        return Objects.requireNonNull(
                node.operation().apply(arguments));
    } finally {
        metrics.recordExecution(
                node.id(), System.nanoTime() - started);
    }
}, executor);

value.whenComplete((result, error) -> {
    if (error != null) {
        metrics.recordFailure(node.id(), error);
    }
});
```

`readyAt` được ghi khi mọi dependency hoàn tất; chênh lệch tới `started` là thời gian chờ executor gần đúng. Khoảng từ `started` tới `recordExecution` là thời gian operation cùng phần lấy input đã hoàn tất. Nếu cần đo thuần computation, đặt timer sát quanh lời gọi `operation.apply`. Adapter metrics phải không block và không ném exception; nếu không, phép đo sẽ làm thay đổi chính latency đang quan sát.

## 13. Giới hạn executor và backpressure

Ví dụ dùng `Executors.newFixedThreadPool(4)` để dễ hiểu. Thread pool này dùng queue không giới hạn; không nên bê nguyên cấu hình đó vào hệ thống nhận graph lớn hoặc workload không kiểm soát.

Trong môi trường thực tế:

- giới hạn số worker theo CPU/I/O profile;
- dùng bounded queue hoặc admission control;
- quy định hành vi khi queue đầy: reject, caller-runs, pause producer hoặc persist backlog;
- giới hạn số graph và node đang in-flight;
- không block worker khi đợi future khác;
- tách pool cho blocking I/O và CPU-bound computation;
- theo dõi queue age, rejection và completion rate.

Nếu graph rất lớn, tạo toàn bộ future cùng lúc có thể làm tăng memory. Có thể dùng scheduler phát node khi dependency hoàn tất, nhưng vẫn phải bảo đảm mỗi node chỉ được schedule một lần và graph state có giới hạn.

## 14. Phân tích độ phức tạp và khả năng mở rộng

### 14.1. Graph validation

Kahn topological sort có thời gian `O(V+E)` và bộ nhớ `O(V+E)` cho indegree, adjacency và queue.

### 14.2. Future per node

Executor giữ một future cho mỗi node, nên bộ nhớ tối thiểu tăng theo `O(V)`, chưa tính dependency lists, result values và task queue.

### 14.3. Scheduling overhead

Node quá nhỏ có thể tốn ít thời gian tính hơn chi phí tạo future, submit task và phối hợp dependency. Khi đó gộp các node nhỏ thành một operation hoặc batch có thể hiệu quả hơn, miễn là không làm mất parallelism có ích.

### 14.4. Parallel speedup

Nếu hai nhánh độc lập có thể chạy song song, thời gian graph có thể gần thời gian nhánh chậm hơn cộng các bước sau join, thay vì tổng thời gian cả hai nhánh. Tuy nhiên, speedup bị giới hạn bởi critical path, worker count, contention và scheduling overhead.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Đảo chiều dependency edge | Node chạy sai thứ tự | Quy ước edge producer → consumer |
| Không validate cycle | Graph có thể không tiến triển | Chạy Kahn trước execution |
| Tạo future mới cho mỗi consumer | Tính lại shared node | Map một future/node ID |
| Gọi join trước allOf | Block worker, nguy cơ starvation | Compose theo dependency future |
| Dùng common pool cho blocking I/O | Starvation các tác vụ khác | Executor riêng, bounded concurrency |
| Queue không giới hạn | Memory tăng vô hạn khi overload | Bounded queue/admission control |
| Retry side effect không idempotent | Ghi trùng hoặc side effect lặp | Idempotency/transaction |
| Chỉ kiểm tra node đích | Lỗi trung gian có thể bị che | Assert từng node |
| Coi topological order là thứ tự chạy thực tế | Hiểu sai parallelism | Phân biệt schedule order và completion time |
| Metric ghi đồng bộ | Observability thành bottleneck | Non-blocking instrumentation |

## 16. Mở rộng dự án

Sau khi bản cơ bản đạt acceptance criteria, có thể mở rộng theo thứ tự:

1. **Typed DAG:** thay `Long` bằng generic type để node nhận/trả nhiều kiểu dữ liệu.
2. **Expression parser:** parse chuỗi biểu thức và tạo graph tự động.
3. **Common subexpression elimination:** nhận diện biểu thức con giống nhau để chia sẻ node.
4. **Graph visualization:** xuất DOT/Mermaid từ node và edge thực tế.
5. **Bounded scheduler:** chỉ schedule node khi có capacity, hỗ trợ admission control.
6. **Cancellation policy:** định nghĩa hủy output, descendants hoặc toàn graph.
7. **Retry policy:** retry theo loại lỗi, deadline và idempotency.
8. **Distributed execution:** serialize node descriptor và gửi task tới worker; cần quản lý network, version và remote result.
9. **Reactive Streams:** chuyển output node thành stream và thiết kế demand/backpressure ở edge.
10. **Persistent execution:** lưu node status/result để resume sau process failure.

Không đưa tất cả mở rộng vào bản đầu. Mỗi thay đổi cần có semantics, test và metric tương ứng.

## 17. Tiêu chí nghiệm thu

Project đạt yêu cầu khi:

- [ ] Biểu thức mẫu được biểu diễn thành DAG có shared dependency.
- [ ] Graph từ chối node ID trùng và dependency không tồn tại.
- [ ] Graph từ chối cycle trước khi thực thi.
- [ ] Topological order thỏa mọi dependency edge.
- [ ] Node chỉ chạy sau khi tất cả dependency thành công.
- [ ] Các nhánh độc lập có thể chạy đồng thời trên executor.
- [ ] Mỗi node có đúng một future trong một lần graph execution.
- [ ] Các giá trị trung gian đúng: 10, 18, 180.
- [ ] Giá trị node đích đúng bằng 176.
- [ ] Lỗi ở một node lan tới descendant và không tự hủy nhánh độc lập.
- [ ] Executor được shutdown đúng cách.
- [ ] Có log/metric để phân biệt queue wait và execution duration.

## 18. Bài tập tự kiểm tra

**Bài 1 — Vẽ graph.** Biểu diễn `x=(a+b)×(c-d)` thành DAG. Liệt kê node, dependency và các node có thể chạy song song.

**Bài 2 — Topological order.** Với các cạnh `a→c`, `b→c`, `c→d` và `b→e`, đưa ra một topological order hợp lệ.

**Bài 3 — Cycle.** Nếu thêm cạnh `d→a` vào graph bài 2, điều gì xảy ra? Vì sao Kahn không đưa được mọi node vào output?

**Bài 4 — Shared dependency.** Nếu node `a` được dùng bởi 10 consumer, tại sao nên giữ một future cho `a` thay vì tạo lại phép tính 10 lần?

**Bài 5 — Failure.** Node `left` lỗi; `join` phụ thuộc `left` và `right`; node `audit` chỉ phụ thuộc `right`. Dự đoán future nào thành công và future nào exceptional.

**Bài 6 — Executor.** Graph có 100 node độc lập nhưng executor có 4 worker. Tối đa bao nhiêu node có thể thực thi đồng thời trong điều kiện không có giới hạn khác?

**Bài 7 — Critical path.** Nhánh A gồm các node tuần tự 20 ms và 30 ms; nhánh B gồm node 80 ms; sau đó join cần cả hai và chạy 10 ms. Ước lượng thời gian tối thiểu lý tưởng nếu A và B chạy song song.

**Bài 8 — Backpressure.** Một graph có 1 triệu node và executor dùng queue không giới hạn. Nêu hai rủi ro memory và cách kiểm soát.

**Bài 9 — Side effect.** Một node gửi thanh toán tới API rồi timeout. Vì sao retry có thể gây ghi nhận thanh toán trùng? Cần bổ sung gì?

**Bài 10 — Mở rộng.** Đề xuất cách thêm metric queue wait và execution duration cho từng node mà không block worker.

### Gợi ý đáp án

- **Bài 1:** Node input a,b,c,d; node sum phụ thuộc a,b; node diff phụ thuộc c,d; node result phụ thuộc sum,diff. Hai node sum và diff độc lập nếu input đã sẵn sàng.
- **Bài 2:** Ví dụ a,b,c,e,d hoặc b,a,e,c,d. Điều kiện là a,b trước c; c trước d; b trước e.
- **Bài 3:** Có cycle a→c→d→a. Một số node trong cycle còn indegree lớn hơn 0 nên queue cạn trước khi output đủ số node.
- **Bài 4:** Một future/node bảo đảm computation được chia sẻ và tránh tính lại, giảm CPU và giữ nhất quán kết quả trong một graph run.
- **Bài 5:** `left` exceptional; `join` exceptional vì dependency `left` lỗi; `audit` có thể thành công nếu `right` thành công.
- **Bài 6:** Tối đa 4 node đang thực thi đồng thời; các node còn lại chờ executor, giả sử không có task khác dùng pool.
- **Bài 7:** Nhánh A mất 50 ms, nhánh B mất 80 ms; join đợi nhánh chậm hơn rồi chạy 10 ms. Thời gian lý tưởng khoảng 90 ms, bỏ qua scheduling/communication overhead.
- **Bài 8:** Future/result và queued task giữ object graph; queue có thể tăng tới hết heap. Dùng bounded queue, admission control, giới hạn graph/node in-flight và schedule dần theo dependency.
- **Bài 9:** Server có thể đã xử lý thanh toán nhưng response bị mất. Dùng idempotency key, truy vấn trạng thái giao dịch hoặc transaction protocol trước khi retry.
- **Bài 10:** Ghi timestamp khi node trở nên ready và khi worker bắt đầu; ghi execution duration bằng timer quanh operation. Đưa metric qua adapter non-blocking, tránh network/log đồng bộ trong worker.

## 19. Tổng kết

Dự án đã chuyển một biểu thức số học thành DAG gồm node và dependency edge, kiểm tra graph bằng Kahn topological sort và thực thi bằng một future cho mỗi node. `CompletableFuture.allOf` bảo đảm consumer chỉ chạy sau khi mọi dependency hoàn tất; `thenApplyAsync` đưa operation lên executor để các nhánh độc lập có thể chạy song song.

Trong **DATAFLOW_PROGRAMMING**, đây là nền tảng để tiến tới pipeline lớn hơn: graph validation trước execution, chia sẻ computation, scheduling theo dependency, failure propagation và backpressure. Khi mở rộng, cần giới hạn queue/in-flight, đo queue wait riêng với execution time, xác định cancellation/retry semantics và kiểm tra correctness sau mọi thay đổi.
