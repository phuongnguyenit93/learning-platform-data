# Mô phỏng mạng tiến trình với hàng đợi và khảo sát bế tắc

Trong một process network, mỗi tiến trình (process/actor) thực hiện một chuỗi thao tác trên token và trao đổi dữ liệu qua các kênh FIFO. Tiến trình có thể phải chờ khi chưa có token để đọc. Với kênh có capacity hữu hạn, tiến trình cũng có thể phải chờ khi hàng đợi đã đầy và chưa thể ghi thêm token.

Hai tình huống này dẫn đến hai kiểu bế tắc quan trọng:

- **Read deadlock:** các tiến trình chờ token từ nhau nhưng không tiến trình nào có thể tạo token đầu tiên. Một vòng feedback không có initial token là ví dụ điển hình.
- **Bounded-buffer deadlock:** các tiến trình đang giữ quyền tiến triển của nhau vì chúng muốn ghi vào những queue đã đầy trước khi đọc dữ liệu mà tiến trình khác cần tiêu thụ.

Dự án này xây dựng một simulator Java 17 để mô hình hóa process, FIFO channel, scheduler và wait-for graph. Bạn sẽ chạy các thí nghiệm với queue rỗng, queue có initial token, queue không giới hạn và queue capacity hữu hạn; từ đó xác định điều kiện gây deadlock và đánh giá cách khắc phục.

## 1. Mục tiêu dự án

Sau khi hoàn thành, bạn có thể:

1. Mô hình hóa process network bằng các actor và FIFO channel.
2. Phân biệt blocking read với blocking write.
3. Giải thích vai trò của initial token trong feedback cycle.
4. Mô phỏng bounded buffer và quan sát tác động của capacity.
5. Xây dựng scheduler xác định để chạy từng thao tác có thể thực hiện.
6. Dựng wait-for graph và phát hiện chu trình chờ.
7. Phân biệt deadlock với việc một process chưa có dữ liệu đầu vào từ bên ngoài.
8. So sánh cách thay đổi topology, thứ tự thao tác, initial token và queue capacity.

**Sản phẩm cần nộp:** mã simulator, log của các thí nghiệm, wait-for graph cho ít nhất hai trường hợp deadlock và báo cáo ngắn giải thích nguyên nhân cùng biện pháp khắc phục.

## 2. Bối cảnh và mô hình

Một process network gồm:

- **Process:** một đơn vị thực thi có trạng thái và chương trình thao tác.
- **Token:** dữ liệu được truyền giữa các process.
- **Channel:** hàng đợi FIFO nối producer với consumer.
- **Scheduler:** chọn process và cho process thực hiện bước tiếp theo.
- **Wait-for graph:** đồ thị mô tả process đang chờ process nào giải phóng điều kiện.

Trong mô hình Kahn Process Network (KPN) lý tưởng, channel là FIFO không giới hạn, read sẽ block khi channel rỗng, còn write không block vì channel có thể nhận thêm token. Process có thể được mô hình hóa như hàm xác định trên chuỗi input.

Khi triển khai bằng bounded queue, write cũng có thể block khi channel đầy. Đây là một thay đổi quan trọng về semantics: capacity hữu hạn có thể tạo thêm deadlock do circular wait, dù graph có thể chạy khi dùng channel không giới hạn.

### 2.1. Hai điều kiện block

| Thao tác | Điều kiện để thực hiện | Khi không thỏa |
| --- | --- | --- |
| Read(channel) | Channel có ít nhất một token | Process chờ producer |
| Write(channel, token) | Channel còn slot trống | Process chờ consumer |

Queue FIFO bảo đảm token được đọc theo thứ tự ghi. Capacity là số token tối đa queue giữ tại một thời điểm. Initial token là token đã có trong channel trước khi scheduler bắt đầu.

### 2.2. Wait-for graph

Với mô hình một producer và một consumer trên mỗi channel:

- Process bị block khi read channel rỗng sẽ chờ producer của channel.
- Process bị block khi write channel đầy sẽ chờ consumer của channel.

Ví dụ:

```mermaid
flowchart LR
    A["Process A"] -->|"waits for token"| B["Process B"]
    B -->|"waits for token"| A
```

Khi không còn thao tác nào có thể chạy và wait-for graph có chu trình, hệ thống đang ở trạng thái circular-wait deadlock. Nếu không có chu trình nhưng vẫn còn process block, hãy kiểm tra producer đã kết thúc, nguồn ngoài chưa phát dữ liệu hoặc cấu hình channel sai; không nên tự động kết luận mọi trạng thái đứng yên đều là circular deadlock.

## 3. Phạm vi và yêu cầu kỹ thuật

- JDK 17 trở lên.
- Không cần thư viện bên ngoài.
- Mô phỏng theo logical step, không dùng thread thật hoặc **Thread.sleep()** để quyết định thứ tự.
- Mỗi process có một chương trình thao tác hữu hạn.
- Mỗi channel trong simulator có một producer và một consumer để wait-for edge rõ ràng.
- Channel FIFO có capacity hữu hạn hoặc không giới hạn.
- Scheduler chạy round-robin theo thứ tự process đã khai báo.
- Mỗi lần process thực hiện thành công một operation thì scheduler ghi nhận một bước tiến triển.

Simulator theo logical step giúp thí nghiệm có thể lặp lại: cùng topology, initial token và thứ tự process sẽ tạo cùng trace. Đây là mô hình học thuật để phân tích điều kiện block; nó không thay thế benchmark hoặc scheduler của một runtime phân tán thực tế.

## 4. Thiết kế các thí nghiệm

Bạn sẽ xây dựng năm nhóm tình huống và chạy bảy biến thể để so sánh topology, initial token, queue capacity và thứ tự thao tác.

### Thí nghiệm A — Pipeline tuyến tính hoạt động bình thường

```mermaid
flowchart LR
    S["Source"] -->|"FIFO, capacity 2"| M["Transform"]
    M -->|"FIFO, capacity 2"| K["Sink"]
```

Source phát ba token 1, 2, 3. Transform đọc từng token, cộng 10 rồi gửi kết quả. Sink đọc ba output token. Kết quả mong đợi là 11, 12, 13.

Queue có capacity 2 để scheduler phải phối hợp producer và consumer. Nếu queue đầy, source chờ; khi transform đọc token, source có thể tiếp tục.

### Thí nghiệm B — Feedback cycle không có initial token

```mermaid
flowchart LR
    A["A"] -->|"A to B: empty"| B["B"]
    B -->|"B to A: empty"| A
```

Chương trình:

- A: đọc channel B→A, sau đó ghi một token vào A→B.
- B: đọc channel A→B, sau đó ghi một token vào B→A.

Hai process đều chờ read trên channel rỗng. Không process nào có thể đi đến thao tác write. Wait-for graph có chu trình A→B→A.

### Thí nghiệm C — Thêm initial token để phá deadlock ban đầu

Giữ topology ở thí nghiệm B nhưng thêm một token ban đầu vào channel B→A. A có thể đọc token đó, gửi token sang A→B; B đọc token mới và tiếp tục chu trình. Với chương trình hữu hạn trong simulator, A còn đọc token B gửi lại để hoàn tất iteration.

Initial token không phải mẹo tăng tốc. Nó thay đổi trạng thái khởi đầu của feedback graph và cho phép một process thực hiện firing đầu tiên.

### Thí nghiệm D — Bounded-buffer deadlock

Hai channel A→B và B→A đều có capacity 1 và đã chứa sẵn một token. Cả A lẫn B đều cố gắng write trước khi read:

```mermaid
flowchart LR
    A["A: write A to B"] -->|"queue A to B is full"| B["B"]
    B -->|"queue B to A is full"| A
```

A không thể ghi A→B vì queue đầy; nó cần B đọc để giải phóng slot. B không thể ghi B→A vì queue đầy; nó cần A đọc. Cả hai đang ở thao tác write nên không thể giải phóng queue mà process kia cần. Đây là circular wait do bounded buffer.

### Thí nghiệm E — So sánh capacity và thứ tự thao tác

Giữ nguyên dữ liệu ban đầu và chương trình send-before-receive:

- Với channel không giới hạn, write không block và hai process có thể tiếp tục read.
- Với capacity 2, mỗi queue đang có một token nên vẫn còn slot cho write; chương trình có thể tiến triển.
- Với capacity 1, cả hai queue đã đầy nên tạo deadlock.

Sau đó thử đổi thứ tự thành receive-before-send trên capacity 1. Việc đọc token ban đầu giải phóng slot trước khi write, do đó tránh được circular wait trong lịch này.

Các kết quả phụ thuộc đúng vào topology và chương trình thao tác. Tăng capacity không phải cách sửa phổ quát; nó chỉ giải quyết được deadlock nếu capacity mới đủ cho lịch và không phát sinh một chu trình chờ khác.

## 5. Thiết kế simulator

### 5.1. Operation

Simulator hỗ trợ bốn operation:

| Operation | Ý nghĩa |
| --- | --- |
| Send(channel, value) | Ghi token cố định vào channel |
| Receive(channel) | Đọc token đầu queue và lưu vào lastValue |
| Add(delta) | Cộng delta vào token vừa đọc |
| SendLast(channel) | Ghi lastValue vào channel |

Hai operation Add và SendLast giúp xây dựng pipeline transform. Trong thí nghiệm deadlock, Send và Receive là đủ để tạo tình huống block.

### 5.2. Process state

Mỗi process giữ tên process, danh sách operation, program counter trỏ đến operation tiếp theo, giá trị token cuối cùng đã đọc và trạng thái block hiện tại nếu có.

Process hoàn tất khi program counter đi qua operation cuối. Process không tự nhảy qua operation bị block.

### 5.3. Channel

Channel giữ tên, capacity, FIFO queue, tên producer và tên consumer. Operation offer thất bại khi queue đầy; poll trả về không có giá trị khi queue rỗng. Channel không giới hạn dùng hằng UNBOUNDED.

### 5.4. Scheduler

Scheduler duyệt process theo round-robin:

1. Bỏ qua process đã hoàn tất.
2. Thử operation hiện tại của process.
3. Nếu operation thành công, tăng program counter và ghi trace.
4. Nếu operation block, giữ nguyên program counter và ghi lý do.
5. Lặp lại khi còn ít nhất một operation tiến triển.
6. Nếu không có operation nào tiến triển, dựng wait-for graph và kiểm tra chu trình.

Nếu tất cả process hoàn tất, kết quả là COMPLETED. Nếu không còn tiến triển và wait-for graph có chu trình, kết quả là DEADLOCK_CYCLE. Nếu không có chu trình, kết quả là STALLED_NO_CYCLE để yêu cầu kiểm tra nguồn hoặc dependency bị thiếu. Giới hạn số bước giúp phát hiện chương trình không kết thúc hoặc scheduler chạy quá lâu.

## 6. Mã Java 17 hoàn chỉnh

Tạo file ProcessNetworkDeadlockLab.java với nội dung:

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class ProcessNetworkDeadlockLab {
    static final int UNBOUNDED = Integer.MAX_VALUE;

    sealed interface Operation
            permits Send, Receive, Add, SendLast {}

    record Send(Channel channel, int value) implements Operation {}
    record Receive(Channel channel) implements Operation {}
    record Add(int delta) implements Operation {}
    record SendLast(Channel channel) implements Operation {}

    enum BlockKind {
        SEND_FULL,
        RECEIVE_EMPTY
    }

    record Blocked(BlockKind kind, Channel channel) {
        String description() {
            return kind + " channel=" + channel.name;
        }

        String dependency() {
            return kind == BlockKind.SEND_FULL
                    ? channel.consumer
                    : channel.producer;
        }
    }

    static final class Channel {
        private final String name;
        private final int capacity;
        private final String producer;
        private final String consumer;
        private final ArrayDeque<Integer> tokens = new ArrayDeque<>();

        Channel(
                String name,
                int capacity,
                String producer,
                String consumer,
                List<Integer> initialTokens) {
            if (capacity <= 0) {
                throw new IllegalArgumentException(
                        "Capacity must be positive or UNBOUNDED");
            }
            if (capacity != UNBOUNDED
                    && initialTokens.size() > capacity) {
                throw new IllegalArgumentException(
                        "Initial tokens exceed channel capacity");
            }
            this.name = Objects.requireNonNull(name);
            this.capacity = capacity;
            this.producer = Objects.requireNonNull(producer);
            this.consumer = Objects.requireNonNull(consumer);
            this.tokens.addAll(initialTokens);
        }

        boolean offer(int token) {
            if (capacity != UNBOUNDED && tokens.size() >= capacity) {
                return false;
            }
            tokens.addLast(token);
            return true;
        }

        Integer poll() {
            return tokens.pollFirst();
        }

        String snapshot() {
            String limit = capacity == UNBOUNDED
                    ? "unbounded"
                    : Integer.toString(capacity);
            return name + " size=" + tokens.size()
                    + "/" + limit + " tokens=" + tokens;
        }
    }

    static final class ProcessNode {
        private final String name;
        private final List<Operation> program;
        private int pc;
        private int lastValue;
        private Blocked blocked;

        ProcessNode(String name, List<Operation> program) {
            this.name = Objects.requireNonNull(name);
            this.program = List.copyOf(program);
        }

        boolean isDone() {
            return pc >= program.size();
        }

        boolean step(List<String> trace) {
            blocked = null;
            if (isDone()) {
                return false;
            }

            Operation operation = program.get(pc);
            if (operation instanceof Send send) {
                return send(send.channel(), send.value(), trace);
            }
            if (operation instanceof Receive receive) {
                Integer value = receive.channel().poll();
                if (value == null) {
                    blocked = new Blocked(
                            BlockKind.RECEIVE_EMPTY, receive.channel());
                    return false;
                }
                lastValue = value;
                trace.add(name + " RECEIVE " + receive.channel().name
                        + " token=" + value);
                pc++;
                return true;
            }
            if (operation instanceof Add add) {
                lastValue = Math.addExact(lastValue, add.delta());
                trace.add(name + " ADD " + add.delta()
                        + " result=" + lastValue);
                pc++;
                return true;
            }
            if (operation instanceof SendLast sendLast) {
                return send(sendLast.channel(), lastValue, trace);
            }
            throw new IllegalStateException(
                    "Unknown operation: " + operation);
        }

        private boolean send(
                Channel channel,
                int value,
                List<String> trace) {
            if (!channel.offer(value)) {
                blocked = new Blocked(BlockKind.SEND_FULL, channel);
                return false;
            }
            trace.add(name + " SEND " + channel.name + " token=" + value);
            pc++;
            return true;
        }

        String blockedDescription() {
            return blocked == null ? "not blocked" : blocked.description();
        }
    }

    enum Status {
        COMPLETED,
        DEADLOCK_CYCLE,
        STALLED_NO_CYCLE,
        STEP_LIMIT
    }

    record RunReport(
            Status status,
            int successfulSteps,
            List<String> trace,
            List<String> waitForEdges,
            List<String> blockedProcesses,
            List<String> channelStates) {}

    static final class ProcessNetwork {
        private final List<Channel> channels;
        private final List<ProcessNode> processes;
        private final Map<String, ProcessNode> byName =
                new LinkedHashMap<>();

        ProcessNetwork(
                List<Channel> channels,
                List<ProcessNode> processes) {
            this.channels = List.copyOf(channels);
            this.processes = List.copyOf(processes);
            for (ProcessNode process : processes) {
                if (byName.put(process.name, process) != null) {
                    throw new IllegalArgumentException(
                            "Duplicate process name: " + process.name);
                }
            }
        }

        RunReport run(int maxSuccessfulSteps) {
            if (maxSuccessfulSteps <= 0) {
                throw new IllegalArgumentException(
                        "maxSuccessfulSteps must be positive");
            }

            List<String> trace = new ArrayList<>();
            int steps = 0;

            while (true) {
                if (allDone()) {
                    return report(Status.COMPLETED, steps, trace, Map.of());
                }
                if (steps >= maxSuccessfulSteps) {
                    return report(Status.STEP_LIMIT, steps, trace, Map.of());
                }

                boolean madeProgress = false;
                for (ProcessNode process : processes) {
                    if (steps >= maxSuccessfulSteps) {
                        break;
                    }
                    if (process.step(trace)) {
                        steps++;
                        madeProgress = true;
                    }
                }

                if (allDone()) {
                    return report(Status.COMPLETED, steps, trace, Map.of());
                }

                if (!madeProgress) {
                    Map<String, Set<String>> waitFor = buildWaitForGraph();
                    Status status = hasCycle(waitFor)
                            ? Status.DEADLOCK_CYCLE
                            : Status.STALLED_NO_CYCLE;
                    return report(status, steps, trace, waitFor);
                }
            }
        }

        private boolean allDone() {
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    return false;
                }
            }
            return true;
        }

        private Map<String, Set<String>> buildWaitForGraph() {
            Map<String, Set<String>> graph = new LinkedHashMap<>();
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    graph.put(process.name, new LinkedHashSet<>());
                }
            }

            for (ProcessNode process : processes) {
                if (process.isDone() || process.blocked == null) {
                    continue;
                }
                String dependency = process.blocked.dependency();
                ProcessNode target = byName.get(dependency);
                if (target != null && !target.isDone()) {
                    graph.get(process.name).add(dependency);
                }
            }
            return graph;
        }

        private RunReport report(
                Status status,
                int steps,
                List<String> trace,
                Map<String, Set<String>> waitFor) {
            List<String> edges = new ArrayList<>();
            for (Map.Entry<String, Set<String>> entry : waitFor.entrySet()) {
                for (String target : entry.getValue()) {
                    edges.add(entry.getKey() + " -> " + target);
                }
            }

            List<String> blocked = new ArrayList<>();
            for (ProcessNode process : processes) {
                if (!process.isDone()) {
                    blocked.add(
                            process.name + ": " + process.blockedDescription());
                }
            }

            List<String> channelStates = new ArrayList<>();
            for (Channel channel : channels) {
                channelStates.add(channel.snapshot());
            }

            return new RunReport(
                    status,
                    steps,
                    List.copyOf(trace),
                    List.copyOf(edges),
                    List.copyOf(blocked),
                    List.copyOf(channelStates));
        }
    }

    static boolean hasCycle(Map<String, Set<String>> graph) {
        Set<String> visiting = new HashSet<>();
        Set<String> visited = new HashSet<>();
        for (String node : graph.keySet()) {
            if (visit(node, graph, visiting, visited)) {
                return true;
            }
        }
        return false;
    }

    private static boolean visit(
            String node,
            Map<String, Set<String>> graph,
            Set<String> visiting,
            Set<String> visited) {
        if (visiting.contains(node)) {
            return true;
        }
        if (visited.contains(node)) {
            return false;
        }

        visiting.add(node);
        for (String next : graph.getOrDefault(node, Set.of())) {
            if (visit(next, graph, visiting, visited)) {
                return true;
            }
        }
        visiting.remove(node);
        visited.add(node);
        return false;
    }

    static void printReport(String title, RunReport report) {
        System.out.println();
        System.out.println("=== " + title + " ===");
        for (String line : report.trace()) {
            System.out.println("TRACE " + line);
        }
        System.out.println(
                "STATUS=" + report.status()
                        + " successfulSteps=" + report.successfulSteps());
        for (String edge : report.waitForEdges()) {
            System.out.println("WAIT_FOR " + edge);
        }
        for (String process : report.blockedProcesses()) {
            System.out.println("BLOCKED " + process);
        }
        for (String channel : report.channelStates()) {
            System.out.println("CHANNEL " + channel);
        }
    }

    static ProcessNetwork linearPipeline() {
        Channel input =
                new Channel("source-to-map", 2, "Source", "Map", List.of());
        Channel output =
                new Channel("map-to-sink", 2, "Map", "Sink", List.of());

        ProcessNode source = new ProcessNode(
                "Source",
                List.of(
                        new Send(input, 1),
                        new Send(input, 2),
                        new Send(input, 3)));

        ProcessNode transform = new ProcessNode(
                "Map",
                List.of(
                        new Receive(input), new Add(10), new SendLast(output),
                        new Receive(input), new Add(10), new SendLast(output),
                        new Receive(input), new Add(10), new SendLast(output)));

        ProcessNode sink = new ProcessNode(
                "Sink",
                List.of(
                        new Receive(output),
                        new Receive(output),
                        new Receive(output)));

        return new ProcessNetwork(
                List.of(input, output),
                List.of(source, transform, sink));
    }

    static ProcessNetwork emptyFeedbackCycle() {
        Channel ab =
                new Channel("A-to-B", UNBOUNDED, "A", "B", List.of());
        Channel ba =
                new Channel("B-to-A", UNBOUNDED, "B", "A", List.of());

        ProcessNode a = new ProcessNode(
                "A",
                List.of(new Receive(ba), new Send(ab, 2)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(new Receive(ab), new Send(ba, 3)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork seededFeedbackCycle() {
        Channel ab =
                new Channel("A-to-B", UNBOUNDED, "A", "B", List.of());
        Channel ba =
                new Channel("B-to-A", UNBOUNDED, "B", "A", List.of(1));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Receive(ba),
                        new Send(ab, 2),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(new Receive(ab), new Send(ba, 3)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork sendBeforeReceiveCycle(int capacity) {
        Channel ab =
                new Channel("A-to-B", capacity, "A", "B", List.of(10));
        Channel ba =
                new Channel("B-to-A", capacity, "B", "A", List.of(20));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Send(ab, 101),
                        new Receive(ba),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(
                        new Send(ba, 201),
                        new Receive(ab),
                        new Receive(ab)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    static ProcessNetwork receiveBeforeSendCycle() {
        Channel ab =
                new Channel("A-to-B", 1, "A", "B", List.of(10));
        Channel ba =
                new Channel("B-to-A", 1, "B", "A", List.of(20));

        ProcessNode a = new ProcessNode(
                "A",
                List.of(
                        new Receive(ba),
                        new Send(ab, 101),
                        new Receive(ba)));
        ProcessNode b = new ProcessNode(
                "B",
                List.of(
                        new Receive(ab),
                        new Send(ba, 201),
                        new Receive(ab)));
        return new ProcessNetwork(List.of(ab, ba), List.of(a, b));
    }

    public static void main(String[] args) {
        printReport(
                "A - Linear pipeline",
                linearPipeline().run(100));
        printReport(
                "B - Empty feedback cycle",
                emptyFeedbackCycle().run(100));
        printReport(
                "C - Feedback cycle with initial token",
                seededFeedbackCycle().run(100));
        printReport(
                "D1 - Send-before-receive, unbounded channels",
                sendBeforeReceiveCycle(UNBOUNDED).run(100));
        printReport(
                "D2 - Send-before-receive, capacity one",
                sendBeforeReceiveCycle(1).run(100));
        printReport(
                "E - Receive-before-send, capacity one",
                receiveBeforeSendCycle().run(100));
        printReport(
                "F - Send-before-receive, capacity two",
                sendBeforeReceiveCycle(2).run(100));
    }
}
```

Biên dịch và chạy:

```text
javac ProcessNetworkDeadlockLab.java
java ProcessNetworkDeadlockLab
```

## 7. Kết quả mong đợi và cách đọc trace

Thời gian chạy không được dùng để quyết định deadlock; kết quả dựa trên trạng thái queue và operation có thể thực hiện.

| Thí nghiệm | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| A — Linear pipeline | COMPLETED | Consumer lần lượt giải phóng input queue |
| B — Empty feedback cycle | DEADLOCK_CYCLE | A và B đều chờ read token đầu tiên |
| C — Seeded feedback cycle | COMPLETED | Initial token cho phép A bắt đầu |
| D1 — Unbounded channels | COMPLETED | Send không block khi queue không giới hạn |
| D2 — Capacity one | DEADLOCK_CYCLE | Hai queue đầy, hai process đều block ở send |
| E — Receive before send | COMPLETED | Read giải phóng slot trước khi write |
| F — Capacity two | COMPLETED | Mỗi queue còn một slot cho send đầu tiên |

### 7.1. Kết quả pipeline tuyến tính

Các dòng receive ở sink phải cho thấy:

```text
TRACE Sink RECEIVE map-to-sink token=11
TRACE Sink RECEIVE map-to-sink token=12
TRACE Sink RECEIVE map-to-sink token=13
STATUS=COMPLETED successfulSteps=...
```

Tên process trong log phân biệt chữ hoa/chữ thường theo chương trình. Queue cuối cùng nên rỗng.

### 7.2. Empty feedback cycle

Wait-for graph kỳ vọng:

```text
STATUS=DEADLOCK_CYCLE successfulSteps=0
WAIT_FOR A -> B
WAIT_FOR B -> A
BLOCKED A: RECEIVE_EMPTY channel=B-to-A
BLOCKED B: RECEIVE_EMPTY channel=A-to-B
```

Không có operation nào tiến triển. Vì cả hai process đang chờ producer của channel tương ứng, chu trình A→B→A chứng minh circular wait trong mô hình này.

### 7.3. Bounded-buffer deadlock

Với capacity 1 và mỗi queue đã chứa một initial token:

```text
STATUS=DEADLOCK_CYCLE successfulSteps=0
WAIT_FOR A -> B
WAIT_FOR B -> A
BLOCKED A: SEND_FULL channel=A-to-B
BLOCKED B: SEND_FULL channel=B-to-A
```

Điểm khác biệt so với empty feedback cycle là cả hai process bị block khi write vào queue đầy. Consumer không thể giải phóng queue vì chương trình của nó cũng đang dừng tại write.

### 7.4. So sánh capacity và thứ tự thao tác

Trong thí nghiệm D1, unbounded queue cho phép cả hai send hoàn tất trước khi read. D2 có capacity 1 và queue đã đầy nên không send nào thành công. E đổi thứ tự để read trước, giải phóng slot rồi mới send. F giữ send-before-receive nhưng tăng capacity lên 2, đủ chứa initial token cộng token mới.

Các phương án E và F giải quyết deadlock của đúng chương trình thí nghiệm. Trong hệ thống thật, cần phân tích mọi chu trình và mọi trạng thái queue; chỉ tăng capacity có thể chuyển deadlock sang một vị trí khác hoặc làm tăng memory.

## 8. Phân tích và câu hỏi thực hành

### Bài tập 1 — Xác định điều kiện deadlock

Với thí nghiệm B, vẽ wait-for graph từ trạng thái cuối. Giải thích vì sao scheduler không thể tự chọn một process khác để tiếp tục.

**Gợi ý:** cả A và B đều đứng ở Receive; queue tương ứng rỗng; mọi thao tác sau Receive chưa thể được thực hiện.

### Bài tập 2 — Initial token

Thử đặt initial token ở A→B thay vì B→A. Chương trình hiện tại có hoàn tất không? Hãy giải thích dựa trên process nào có thể read trước và process nào vẫn chờ.

**Gợi ý:** kiểm tra đúng hướng channel của thao tác Receive đầu tiên; initial token phải nằm trên channel mà process đầu tiên cần đọc.

### Bài tập 3 — Capacity

Chạy send-before-receive với capacity 1, 2 và 3. Ghi lại trạng thái queue trước khi scheduler dừng. Tại sao capacity 2 đủ cho ví dụ nhưng không thể kết luận mọi feedback graph chỉ cần capacity 2?

**Gợi ý:** capacity cần dựa trên maximum occupancy của lịch và topology cụ thể.

### Bài tập 4 — Thay đổi thứ tự

Thử chuyển một process sang receive-before-send nhưng giữ process còn lại send-before-receive. Quan sát liệu một process có thể giải phóng queue để process kia tiếp tục không.

**Gợi ý:** xét từng queue và từng program counter, không chỉ nhìn topology.

### Bài tập 5 — Không có chu trình

Tạo channel rỗng mà producer không nằm trong network, rồi cho consumer chờ read. Simulator sẽ trả STALLED_NO_CYCLE. Trạng thái này khác circular deadlock thế nào? Trong runtime thật, nguồn ngoài có thể gửi dữ liệu sau đó không?

**Gợi ý:** wait-for graph không có cycle; dependency có thể nằm ngoài tập process được mô hình hóa.

### Bài tập 6 — Nhiều consumer

Mở rộng channel để có nhiều consumer. Khi write bị block, process producer cần chờ consumer nào giải phóng slot? Hãy xác định điều kiện để thêm cạnh vào wait-for graph mà không tạo dependency giả.

**Gợi ý:** mô hình hiện tại giả định một consumer; multi-consumer cần định nghĩa chính sách queue và điều kiện giải phóng slot.

### Bài tập 7 — Bounded queue trong pipeline

Giảm capacity của hai queue trong thí nghiệm A xuống 1. Pipeline có deadlock không? Vì sao bounded queue không nhất thiết gây deadlock?

**Gợi ý:** producer và consumer có thứ tự thao tác cho phép consumer nhận token và giải phóng slot.

## 9. Mở rộng simulator

Sau khi hoàn thành phần cốt lõi, chọn một hoặc nhiều hướng:

1. **Multi-producer/multi-consumer:** channel có nhiều owner và wait-for graph có nhiều cạnh.
2. **Process lặp vô hạn:** thêm vòng lặp hoặc instruction pointer quay lại đầu chương trình; cần giới hạn số bước và phát hiện trạng thái lặp.
3. **Token có kiểu:** thay integer bằng record chứa event ID, timestamp và payload.
4. **Capacity theo byte:** queue giới hạn tổng kích thước payload thay vì số token.
5. **Fairness:** đo số lần process được chạy và phát hiện starvation do scheduler.
6. **Timeout:** một operation chờ quá hạn sẽ timeout hoặc chuyển sang recovery path.
7. **Resource wait:** đưa connection pool hoặc semaphore vào wait-for graph để khảo sát deadlock giữa queue và tài nguyên.
8. **Trace visualization:** xuất trace thành Mermaid hoặc JSON để xem token di chuyển qua graph.

Khi mở rộng, giữ riêng ba lớp: semantics của operation, policy scheduling và logic phát hiện deadlock. Không trộn cả ba vào một vòng lặp lớn vì sẽ khó xác định lỗi nằm ở queue, scheduler hay detector.

## 10. Tiêu chí đánh giá

| Hạng mục | Tỷ trọng | Bằng chứng |
| --- | ---: | --- |
| Mô hình process và FIFO channel | 20% | Send/receive đúng semantics, capacity và initial token |
| Scheduler | 20% | Round-robin, chỉ tiến program counter khi operation thành công |
| Deadlock detection | 20% | Wait-for graph và phát hiện chu trình |
| Thí nghiệm | 20% | Chạy đủ pipeline, empty cycle, seeded cycle và bounded-buffer cases |
| Phân tích | 15% | Giải thích nguyên nhân, phân biệt deadlock với stalled dependency |
| Chất lượng mã và báo cáo | 5% | Code dễ đọc, log tái lập, kết luận có căn cứ |

## 11. Checklist hoàn thành

- [ ] Channel FIFO giữ đúng thứ tự token.
- [ ] Capacity hữu hạn chặn write khi queue đầy.
- [ ] Read block khi queue rỗng.
- [ ] Initial token được nạp trước khi scheduler chạy.
- [ ] Process không tăng program counter khi operation bị block.
- [ ] Scheduler dừng khi không còn operation tiến triển.
- [ ] Wait-for graph phân biệt blocked read và blocked write.
- [ ] Detector nhận ra chu trình A→B→A.
- [ ] STALLED_NO_CYCLE được phân biệt với DEADLOCK_CYCLE.
- [ ] Pipeline tuyến tính cho output 11, 12, 13.
- [ ] Empty feedback cycle deadlock.
- [ ] Initial token phá deadlock ban đầu trong thí nghiệm seeded.
- [ ] Bounded queue capacity 1 tái hiện circular wait.
- [ ] Unbounded queue và các lịch thay thế cho kết quả so sánh.
- [ ] Báo cáo nêu rõ giới hạn của mô hình một producer/một consumer.

## 12. Tổng kết

Process network tiến triển khi các thao tác hiện tại có đủ điều kiện: read cần token, write cần slot. Trong feedback graph, initial token có thể cho phép process đầu tiên chạy và khởi động chu trình. Với bounded queue, một process có thể block khi write; nếu mọi process đều chờ consumer đang bị block ở write khác, wait-for graph hình thành chu trình và network deadlock.

Dự án mô phỏng các điều kiện đó bằng FIFO channel, logical-step scheduler và wait-for graph. Kết quả cho thấy deadlock phụ thuộc vào topology, initial token, capacity và thứ tự thao tác. Khi thiết kế runtime thật, cần phân tích đồng thời cả token availability, buffer occupancy, scheduler fairness, external dependencies và tài nguyên dùng chung.
