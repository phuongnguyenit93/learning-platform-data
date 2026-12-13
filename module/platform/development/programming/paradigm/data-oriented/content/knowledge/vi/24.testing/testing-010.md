# Kiểm thử xử lý đồng thời và tính xác định của kết quả

Một hệ thống học tập xử lý theo lô các sự kiện tiến độ bằng bốn worker. Khi chạy một worker, tổng tiến độ của một khóa học bằng 1.000; khi chạy bốn worker, đôi lúc bằng 999. Một nhóm khác nhận kết quả đúng về **tổng**, nhưng danh sách học viên hoàn thành lại đổi thứ tự mỗi lần chạy. Một phép tổng hợp số thực cho kết quả khác vài bit giữa các lần xử lý, dù không có exception hoặc data race rõ ràng.

Ba hiện tượng này không giống nhau:

- **Mất cập nhật** (*lost update*) là lỗi tính đúng đắn do nhiều thao tác không được phối hợp nguyên tử.
- **Thứ tự kết quả không ổn định** có thể là lỗi hợp đồng nếu API hứa một thứ tự; cũng có thể hoàn toàn hợp lệ nếu API chỉ hứa một tập phần tử.
- **Sai khác số thực do thứ tự cộng** có thể là đặc tính của phép toán, ngay cả khi mọi thread truy cập dữ liệu an toàn.

Vì thế, một bộ kiểm thử xử lý đồng thời tốt không chỉ “chạy nhiều thread rồi xem có crash không”. Nó phải xác định **điều gì bắt buộc giống nhau**, **lịch thực thi nào được phép**, **bất biến nào không bao giờ được phá**, và **mức độ tái lập** mà nghiệp vụ thật sự cần.

Bài thuộc chương **Kiểm thử**, module **DATA_ORIENTED_PROGRAMMING**. Theo tư duy **Data Oriented Programming (DOP)**, chúng ta mô tả dữ liệu và hợp đồng trước khi chạy phép biến đổi; giảm mutable state chia sẻ, tách xử lý khỏi representation và kiểm chứng layout/ownership trước khi tối ưu theo batch, SoA, ECS hay SIMD. Phần thực hành có **Java 17 chạy độc lập**, kiểm thử một lỗi lost update được ép xảy ra bằng latch, kiểm tra phép xử lý song song trước một **oracle tuần tự**, thay đổi input order và số worker, kiểm tra overflow và malformed events.

## 1. Mục tiêu học tập

Hoàn thành bài, bạn có thể:

1. Phân biệt **thread safety**, **data-race freedom**, **atomicity**, **linearizability**, **liveness** và **determinism**.
2. Phát biểu các mức xác định: cùng giá trị, cùng thứ tự, cùng bytes, cùng kết quả bitwise, cùng hiệu ứng nghiệp vụ.
3. Giải thích vì sao một bài test chỉ chạy qua một lần không đủ chứng minh an toàn đồng thời.
4. Phân biệt seed của generator, thứ tự input và **lịch điều phối thread** của runtime.
5. Dùng `CountDownLatch`, `CyclicBarrier`, `Future`, timeout và executor để tạo tình huống giao thoa có kiểm soát.
6. Viết test bắt **lost update** mà không phải hy vọng scheduler tình cờ kích hoạt lỗi.
7. Thiết kế **oracle tuần tự độc lập** cho một phép biến đổi theo entity.
8. Kiểm tra tính bất biến của kết quả khi **xáo trộn input**, đổi số worker và đổi cách chia partition, nếu hợp đồng cho phép.
9. Hiểu phép `SET`, `ADD`, duplicate event, sequence gap và overflow tác động đến tính xác định ra sao.
10. Xử lý phép cộng floating-point với hợp đồng số học và reduction order rõ ràng.
11. Test immutable snapshot, SoA, ECS, batch và publication theo quyền sở hữu dữ liệu.
12. Đánh giá liveness, deadlock, starvation, retry, cancellation và fault injection.
13. Dùng công cụ như JCStress hoặc Lincheck đúng phạm vi, phân biệt stress test với bằng chứng hình thức.
14. Thiết kế test matrix, triage và metrics đủ để tái hiện những lỗi đồng thời hiếm gặp.

## 2. Trước hết: xác định “kết quả đúng” có nghĩa gì

Một system cập nhật tiến độ dựa trên các command:

```text
entityId | sequence | operation | operand
---------+----------+-----------+--------
101      | 1        | SET       | 10
101      | 2        | ADD       |  3
101      | 3        | SET       |  2
202      | 1        | ADD       |  7
```

Với entity 101, kết quả phải là:

```text
SET 10 -> ADD 3 -> SET 2
=> 2
```

Nếu worker hoàn thành command theo thứ tự nhận từ thread pool, có thể thành:

```text
SET 2 -> ADD 3 -> SET 10
=> 10
```

Không có data race cũng vẫn có thể **sai nghiệp vụ**, vì logic đòi thứ tự theo `sequence` nhưng implementation thực thi theo lịch hoàn thành.

Ngược lại, khi xử lý hai entity độc lập, ta có thể cho phép:

```text
entity 101 xử lý trước 202
hoặc
entity 202 xử lý trước 101
```

miễn là:

- Thứ tự command **bên trong từng entity** được giữ.
- Không cập nhật nhầm state giữa hai entity.
- Kết quả cuối cùng theo key đúng.
- API sắp thứ tự output khi cần.

**Bộ test phải dựa trên hợp đồng**, không dựa trên một lịch chạy vô tình quan sát được.

## 3. Sáu khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Thread safety | Nhiều thread cùng dùng API có giữ hợp đồng? | Counter không mất update |
| Data-race freedom | Có truy cập mutable state không được đồng bộ đúng? | Không có read/write race trên array chung |
| Atomicity | Một thao tác xuất hiện như đơn vị không bị quan sát nửa chừng? | Một increment read-modify-write nguyên tử |
| Linearizability | Các operation concurrent có thể được sắp như tuần tự và tôn trọng thứ tự thời gian thực? | `put`, `get` trên concurrent map |
| Liveness | Hệ có tiếp tục tiến triển? | Không deadlock, starvation, livelock |
| Determinism | Cùng input và điều kiện đã định có cho cùng observable output? | Cùng bảng state, thứ tự record, hash |

Chúng có liên quan nhưng **không thay thế nhau**.

### 3.1. Thread-safe nhưng không deterministic

Một queue thread-safe có thể nhận event theo thứ tự khác nhau khi hai producer đồng thời gọi `offer`. Không có cấu trúc dữ liệu hỏng, nhưng thứ tự FIFO theo **thời điểm các offer được tuyến tính hóa**, không phải theo event timestamp mà nghiệp vụ muốn.

### 3.2. Deterministic trong một test chưa chứng minh thread-safe

Một implementation dùng biến `int` shared không đồng bộ có thể trả cùng kết quả đúng 1.000 lần trên máy bạn. Khi workload/CPU/JIT khác, interleaving mới làm mất cập nhật.

**Không quan sát lỗi không phải bằng chứng không có lỗi.**

### 3.3. Kết quả cuối đúng chưa chứng minh lịch sử đúng

Giả sử balance bắt đầu 10, thread A rút 8 và thread B rút 8. State cuối 2 có thể được tạo bằng một code path đã từ chối một lệnh đúng, hoặc cùng lúc đọc số dư rồi rút trùng, tùy hợp đồng. Chỉ assert một số cuối là chưa đủ: phải kiểm tra **outcome từng operation** và invariant không âm ở ranh giới commit.

## 4. Các mức tính xác định

Có thể cần một hoặc nhiều mức:

**Giá trị cuối theo key:**

```text
balances = {101:2, 202:7}
```

Thứ tự thực thi hai entity không quan trọng.

**Thứ tự output:**

```text
[(101,2), (202,7)]
```

Nếu API hứa output được sort, cần kiểm tra thứ tự.

**Bytewise output:**

```text
serialize(result) -> đúng cùng bytes
```

Không chỉ kiểm tra `Map.equals`, vì map không hứa thứ tự iteration giống nhau.

**Bitwise floating-point:**

```text
Double.doubleToRawLongBits(sum)
```

Một kết quả số học “gần bằng” chưa chắc bằng bitwise.

**Hiệu ứng nghiệp vụ:**

```text
mỗi eventId được áp dụng nhiều nhất một lần,
không gửi hai thông báo cho cùng một commit
```

Cùng final sum không chứng minh side effects không bị lặp.

**Kết luận:** khi test, phải viết **đơn vị quan sát** và **độ chính xác yêu cầu** thành assertion.

## 5. Lịch thực thi (*interleaving*) là biến đầu vào ẩn

Với hai thread:

```java
int current = counter;
counter = current + 1;
```

mỗi thread có hai bước logic:

```text
read
write
```

Một lịch:

```text
A.read(0)
A.write(1)
B.read(1)
B.write(2)
```

cho 2.

Lịch khác:

```text
A.read(0)
B.read(0)
A.write(1)
B.write(1)
```

cho 1: **lost update**.

Lịch thực thi phụ thuộc scheduler, JIT, CPU, contention, locks, I/O, pauses và nhiều điều kiện. **Seed của `Random` không tự cố định lịch thread**.

### 5.1. Hai nguồn ngẫu nhiên khác nhau

**Input randomness:** xáo trộn command, chọn dữ liệu, chọn partition theo seed. Có thể tái lập cùng seed.

**Scheduling nondeterminism:** thứ tự thực hiện giữa threads. `Random(123)` không điều khiển scheduler của JVM.

Một test có seed cố định vẫn có thể cho output khác vì scheduling. Ngược lại, cùng kết quả giữa nhiều lần chạy có thể do lịch chạy thiếu đa dạng.

### 5.2. Khi nào cần mô hình hóa schedule?

Một unit test nhỏ có thể chủ động tạo giao thoa bằng latch/barrier. Một concurrency stress test có thể chạy nhiều threads, nhiều lần, thay số worker và chèn yield/sleep để tìm interleavings, nhưng không thể bảo đảm đã đi qua **tất cả lịch**.

Các công cụ systematic concurrency testing hoặc model checking có thể mở rộng bao phủ các lịch trong phạm vi nhất định. Chúng vẫn phải có mô hình và assumption rõ.

## 6. Java Memory Model: khả kiến, thứ tự và nguyên tử

Trong Java, **Java Memory Model (JMM)** định nghĩa ràng buộc giữa hành động của các threads. Một số quan hệ `happens-before` đáng nhớ:

- Những hành động trước một `Thread.start()` của thread mới xảy ra trước các hành động của thread mới theo contract.
- Các hành động trong một thread xảy ra trước khi một thread khác hoàn tất `Thread.join()` tương ứng.
- Unlock trên cùng monitor xảy ra trước lock tiếp theo theo quy tắc synchronization.
- Một volatile write xảy ra trước volatile read tương ứng về quan hệ synchronization.
- `Future.get()` sau khi task hoàn thành cung cấp quan hệ publication cần thiết cho kết quả task theo hợp đồng `Future`.
- `CountDownLatch`: các hành động trước `countDown()` được bảo đảm visibility đối với thread vượt qua `await()` tương ứng.

Các phát biểu này cần được hiểu đúng theo phạm vi API/JMM; **một `volatile` write không làm một chuỗi nhiều biến cập nhật trở nên nguyên tử**.

### 6.1. `volatile` không sửa được read-modify-write

```java
volatile int count;

void increment() {
    count++;
}
```

`count++` vẫn gồm đọc, cộng, ghi. Hai thread có thể đọc cùng giá trị cũ.

Phương án:

```java
private final AtomicInteger count = new AtomicInteger();

void increment() {
    count.incrementAndGet();
}
```

Đảm bảo một increment nguyên tử theo contract của `AtomicInteger`, nhưng nếu invariant cần cập nhật **hai field**, hai `AtomicInteger` vẫn không tự cung cấp snapshot nguyên tử của cả hai.

### 6.2. `synchronized` bảo vệ phạm vi nào?

Nếu hai method sửa cùng một trạng thái phải đi qua **cùng monitor** hoặc một protocol synchronization tương đương, reader cũng phải dùng protocol phù hợp để không quan sát dữ liệu dở.

Tạo một lock riêng cho từng dòng code không ngẫu nhiên biến toàn aggregate thành atomic.

### 6.3. Thread-safe collection khác transaction

`ConcurrentHashMap` hỗ trợ nhiều thao tác concurrent an toàn, nhưng:

```java
if (!map.containsKey(k)) {
    map.put(k, value);
}
```

không phải một thao tác atomic kết hợp **nếu không có cơ chế đúng ở cấp API**. `putIfAbsent`, `compute` hoặc `merge` có semantics riêng cho update theo key; nếu invariant liên quan nhiều key, cần thiết kế rộng hơn.

## 7. Test nào bắt được lost update một cách đáng tin?

Một test yếu:

```java
// Chạy hai thread increment và hy vọng thấy final=1.
```

Có thể chạy 10.000 lần mà không thấy lỗi.

Một test **có lịch ép buộc**:

1. Cho hai worker **cùng đọc** giá trị 0.
2. Giữ cả hai ở barrier.
3. Chỉ sau khi xác nhận cả hai đã đọc xong mới cho ghi.
4. Cả hai cùng ghi giá trị 1.
5. Assert final=1 để **chứng minh mẫu get/set rời rạc** làm mất một increment.

Ở đây ta **cố ý test implementation sai** làm một bài minh họa. Unit test của implementation đúng phải assert final=2 và không phụ thuộc interleaving.

### 7.1. Không dùng `Thread.sleep` làm điều kiện đúng

```java
Thread.sleep(10);
```

không bảo đảm thread B đã đọc trước khi A ghi. CPU tải cao, GC pause và scheduler có thể khiến sleep không có tác dụng mong muốn.

`CountDownLatch` và `CyclicBarrier` tạo **điểm đồng bộ theo trạng thái**, không dựa vào dự đoán thời gian.

### 7.2. Latch cũng cần timeout và cleanup

Nếu một worker lỗi trước khi gọi `countDown`, thread test có thể treo mãi ở `await()`. Dùng timeout, kiểm tra `Future.get`, `finally` để mở latch khi cần và shutdown executor.

Một test thất bại cần kết thúc hữu hạn, không làm treo toàn bộ CI.

## 8. Oracle tuần tự: tiêu chuẩn so sánh rõ nghĩa

Giả sử hệ xử lý command cho nhiều entity:

```text
entity 101:
  sequence 1: SET 10
  sequence 2: ADD 3
  sequence 3: SET 2

entity 202:
  sequence 1: ADD 7
  sequence 2: ADD 1
```

Một **oracle tuần tự** có thể:

1. Validate ID, sequence, duplicate event.
2. Group command theo entity ID.
3. Sort theo sequence của từng entity.
4. Kiểm tra sequence bắt đầu từ 1 và không có gap/duplicate.
5. Fold theo thứ tự để lấy state.
6. Gộp kết quả theo entity ID có thứ tự ổn định.

Sau đó triển khai song song có thể xử lý **mỗi entity trên một worker khác**, nhưng vẫn phải có cùng final state.

### 8.1. Oracle không nên gọi lại cùng code cần test

**Không tốt:**

```java
expected = parallel(commands, 1);
actual = parallel(commands, 8);
```

Cả hai có thể chia sẻ một bug, chỉ khác số thread. Đây có thể là **metamorphic test bổ sung**, nhưng không đủ làm oracle độc lập.

**Tốt hơn:** viết một reference interpreter đơn giản, xử lý từng command theo quy tắc đã mô tả và không dùng executor.

### 8.2. Không sort theo tiêu chí không được phép

Nếu command có `sequence` nghiệp vụ, không thể thay bằng `System.nanoTime` hoặc thời điểm worker bắt đầu chạy. Mục tiêu test là **bảo toàn thứ tự nguồn có thẩm quyền**, không ép chương trình ra vẻ ổn định bằng một thứ tự tùy tiện.

## 9. Lệnh giao hoán và không giao hoán

**Giao hoán** có nghĩa:

\[
a \circ b = b \circ a
\]

Cộng các số nguyên trong miền không overflow thường có tính giao hoán. Nhưng `SET` và `ADD` không giao hoán:

```text
SET(10); ADD(3) -> 13
ADD(3); SET(10) -> 10
```

**Kết hợp** có nghĩa:

\[
(a \circ b) \circ c = a \circ (b \circ c)
\]

Với integer addition lý tưởng, có tính kết hợp. Với số thực `double`, phép cộng **không có tính kết hợp tuyệt đối** do làm tròn.

**Lũy đẳng** có nghĩa:

\[
f(f(x)) = f(x)
\]

Một lệnh `SET(10)` với cùng version có thể lũy đẳng về giá trị. `ADD(10)` không lũy đẳng: retry hai lần có thể cộng gấp đôi.

### 9.1. Điều gì được phép thay đổi?

Nếu chỉ có những `ADD` thuộc một cấu trúc đại số phù hợp và không overflow/hợp đồng khác, thay thứ tự có thể giữ kết quả cuối. Nếu có `SET`, `DELETE`, version check hoặc điều kiện “chỉ cộng nếu ...”, việc reorder có thể làm thay đổi kết quả.

Test phải mô hình hóa **quy tắc cho từng loại operation**, không chỉ chọn vài ví dụ thuận tiện.

## 10. Per-entity ordering và partitioning

Một cách chia việc:

```text
group(entityId=101) -> worker A
group(entityId=202) -> worker B
group(entityId=303) -> worker C
```

Nếu mỗi worker xử lý command trong group **đúng sequence**, các group độc lập có thể chạy đồng thời.

Điểm cần bảo đảm:

- Một entity không bị phân đồng thời cho hai owner gây write race.
- Command trong group có sequence rõ.
- Không thiếu event quan trọng.
- Không áp dụng duplicate event vô tình.
- Output gộp có thứ tự hoặc semantics theo contract.
- Hạn chế memory/queue và quản lý worker failure.

### 10.1. Nhiều partition hơn không tự tăng correctness

Có thể chia theo:

```java
partition = Math.floorMod(Long.hashCode(entityId), partitions);
```

Nhưng phép hash chỉ gán owner; nó không tự đảm bảo sequence của event khi source queue reorders message. Cần giao thức **order, version và dedup** riêng.

### 10.2. Key-ordered là một hợp đồng, không phải total order toàn hệ

Nếu hai entity độc lập, có thể không cần total order giữa mọi event. Cố ép một total order toàn cục làm giảm throughput và tăng coordination.

Nếu các event liên quan invariant xuyên entity (ví dụ chuyển tiền giữa hai tài khoản), chỉ group theo một entity có thể **không đủ**. Cần aggregate owner, transaction hoặc một protocol phối hợp rõ.

## 11. Java 17: chương trình kiểm thử độc lập

Chúng ta xây một file **`ConcurrentDeterminismTests.java`** sử dụng duy nhất thư viện JDK 17. Chương trình gồm:

- `Command` với `eventId`, `entityId`, `sequence`, loại `SET`/`ADD` và operand.
- Một **oracle tuần tự** thực thi command theo sequence của từng entity.
- Một implementation **song song theo entity**, xử lý group trên executor.
- Kiểm thử 4 số worker và nhiều seed xáo trộn input.
- Kiểm thử known final state, duplicate event ID, sequence gap, invalid input, overflow.
- Một thử nghiệm cố ý gây **lost update** bằng latch.
- Một phép kiểm tra `AtomicInteger.incrementAndGet()` là đường sửa lỗi nguyên tử.
- Timeouts và đọc mọi `Future` để không che exception trong worker.

**Phạm vi test:** logic command trong một process, không phải transaction bền qua database, queue hoặc network. Mã song song xử lý mỗi entity độc lập, không hứa atomic update giữa hai entity khác nhau.

## 12. Chương trình Java 17 hoàn chỉnh

Lưu thành **`ConcurrentDeterminismTests.java`**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConcurrentDeterminismTests {
    private ConcurrentDeterminismTests() {}

    public enum Op {
        SET, ADD
    }

    public record Command(
            long eventId,
            long entityId,
            int sequence,
            Op operation,
            long operand
    ) {
        public Command {
            if (eventId <= 0 || entityId <= 0
                    || sequence <= 0 || operand < 0
                    || operation == null) {
                throw new IllegalArgumentException(
                        "Command không hợp lệ"
                );
            }
        }
    }

    public record Result(
            Map<Long, Long> balances,
            long total
    ) {
        public Result {
            balances = Map.copyOf(
                    Objects.requireNonNull(balances)
            );
        }
    }

    private record EntityValue(
            long entityId,
            long balance
    ) {}

    // Chuẩn hóa và validate độc lập khỏi scheduling.
    private static Map<Long, List<Command>> normalize(
            List<Command> input
    ) {
        Objects.requireNonNull(input, "input");

        Map<Long, List<Command>> byEntity =
                new TreeMap<>();

        Set<Long> seenEventIds = new HashSet<>();

        for (Command command : input) {
            Objects.requireNonNull(command, "command");

            if (!seenEventIds.add(command.eventId())) {
                throw new IllegalArgumentException(
                        "Trùng event ID"
                );
            }

            byEntity.computeIfAbsent(
                    command.entityId(),
                    ignored -> new ArrayList<>()
            ).add(command);
        }

        for (List<Command> group : byEntity.values()) {
            group.sort(
                    Comparator.comparingInt(
                            Command::sequence
                    )
            );

            for (int i = 0; i < group.size(); i++) {
                if (group.get(i).sequence() != i + 1) {
                    throw new IllegalArgumentException(
                            "Trùng hoặc thiếu sequence"
                    );
                }
            }
        }

        return byEntity;
    }

    // Reference interpreter đơn giản, không dùng thread.
    private static long foldCommands(
            List<Command> ordered
    ) {
        long value = 0L;

        for (Command command : ordered) {
            if (command.operation() == Op.SET) {
                value = command.operand();
            } else {
                value = Math.addExact(
                        value, command.operand()
                );
            }
        }

        return value;
    }

    // Tổng được gộp theo key đã sort; integer exact.
    private static Result resultOf(
            Map<Long, Long> values
    ) {
        Map<Long, Long> sorted =
                new TreeMap<>(values);

        long total = 0L;
        for (long value : sorted.values()) {
            total = Math.addExact(total, value);
        }

        return new Result(sorted, total);
    }

    // Oracle tuần tự: cách tính rõ ràng,
    // không dựa vào thứ tự worker hoàn tất.
    public static Result sequential(
            List<Command> input
    ) {
        Map<Long, List<Command>> groups =
                normalize(input);

        Map<Long, Long> results = new TreeMap<>();

        for (Map.Entry<Long, List<Command>> entry
                : groups.entrySet()) {
            results.put(
                    entry.getKey(),
                    foldCommands(entry.getValue())
            );
        }

        return resultOf(results);
    }

    // Nhiều entity chạy song song; lệnh của MỘT
    // entity được fold tuần tự theo sequence.
    public static Result parallel(
            List<Command> input,
            int workers
    ) throws InterruptedException,
            ExecutionException {
        if (workers < 1 || workers > 64) {
            throw new IllegalArgumentException(
                    "workers phải thuộc [1,64]"
            );
        }

        Map<Long, List<Command>> groups =
                normalize(input);

        ExecutorService executor =
                Executors.newFixedThreadPool(workers);

        try {
            List<Callable<EntityValue>> tasks =
                    new ArrayList<>();

            for (Map.Entry<Long, List<Command>> entry
                    : groups.entrySet()) {
                long entityId = entry.getKey();

                // Snapshot riêng, không ai mutate trong task.
                List<Command> commands =
                        List.copyOf(entry.getValue());

                tasks.add(() -> new EntityValue(
                        entityId,
                        foldCommands(commands)
                ));
            }

            // Timeout để một lỗi không treo test mãi.
            List<Future<EntityValue>> futures =
                    executor.invokeAll(
                            tasks, 10, TimeUnit.SECONDS
                    );

            Map<Long, Long> results = new TreeMap<>();

            for (Future<EntityValue> future : futures) {
                if (future.isCancelled()) {
                    throw new AssertionError(
                            "Parallel task hết thời gian"
                    );
                }

                EntityValue value = future.get();

                if (results.put(
                        value.entityId(),
                        value.balance()
                ) != null) {
                    throw new AssertionError(
                            "Duplicate result entity"
                    );
                }
            }

            return resultOf(results);
        } finally {
            executor.shutdownNow();
        }
    }

    private static List<Command> sample() {
        return List.of(
                new Command(1, 101, 1, Op.SET, 10),
                new Command(2, 101, 2, Op.ADD, 3),
                new Command(3, 101, 3, Op.SET, 2),

                new Command(4, 202, 1, Op.ADD, 7),
                new Command(5, 202, 2, Op.ADD, 1),

                new Command(6, 303, 1, Op.SET, 4),
                new Command(7, 303, 2, Op.ADD, 9),

                new Command(8, 404, 1, Op.ADD, 2),
                new Command(9, 404, 2, Op.SET, 6)
        );
    }

    private static void assertSame(
            Result expected,
            Result actual,
            String context
    ) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    context
                    + "\nexpected=" + expected
                    + "\nactual=" + actual
            );
        }
    }

    // Thay input order và worker count nhưng
    // giữ nguyên event IDs, per-entity sequence.
    private static void testShufflesAndWorkers()
            throws Exception {
        List<Command> original = sample();

        Result oracle = sequential(original);

        Map<Long, Long> expectedBalances = Map.of(
                101L, 2L,
                202L, 8L,
                303L, 13L,
                404L, 6L
        );

        if (!oracle.balances().equals(expectedBalances)
                || oracle.total() != 29L) {
            throw new AssertionError(
                    "Oracle mẫu sai"
            );
        }

        int cases = 0;

        for (int workers : new int[]{1, 2, 4, 8}) {
            for (int seed = 0; seed < 25; seed++) {
                List<Command> shuffled =
                        new ArrayList<>(original);

                long effectiveSeed =
                        seed * 37L + workers;

                Collections.shuffle(
                        shuffled,
                        new Random(effectiveSeed)
                );

                Result sequentialShuffled =
                        sequential(shuffled);

                assertSame(
                        oracle, sequentialShuffled,
                        "Oracle đổi theo seed "
                                + effectiveSeed
                );

                Result actual =
                        parallel(shuffled, workers);

                assertSame(
                        oracle, actual,
                        "workers=" + workers
                                + ", seed=" + effectiveSeed
                );

                cases++;
            }
        }

        System.out.println(
                "Deterministic parallel cases: " + cases
        );
    }

    private static void expectRejected(
            Runnable action
    ) {
        boolean rejected = false;

        try {
            action.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }

        if (!rejected) {
            throw new AssertionError(
                    "Invalid input phải bị từ chối"
            );
        }
    }

    private static void expectOverflow(
            Runnable action
    ) {
        boolean overflowed = false;

        try {
            action.run();
        } catch (ArithmeticException expected) {
            overflowed = true;
        }

        if (!overflowed) {
            throw new AssertionError(
                    "Overflow phải được phát hiện"
            );
        }
    }

    private static void testInvalidInput() {
        // Hai event khác ID nhưng trùng sequence
        // trong cùng entity: reject.
        expectRejected(() -> sequential(List.of(
                new Command(11, 10, 1, Op.SET, 5),
                new Command(12, 10, 1, Op.ADD, 2)
        )));

        // Thiếu sequence 1: reject.
        expectRejected(() -> sequential(List.of(
                new Command(13, 10, 2, Op.ADD, 2)
        )));

        // ID trùng xuyên entity: reject.
        expectRejected(() -> sequential(List.of(
                new Command(14, 10, 1, Op.ADD, 2),
                new Command(14, 20, 1, Op.ADD, 2)
        )));

        expectRejected(() -> new Command(
                15, 10, 0, Op.ADD, 2
        ));

        // Khi cộng vượt miền long, không wrap âm.
        expectOverflow(() -> sequential(List.of(
                new Command(
                        16, 10, 1, Op.SET,
                        Long.MAX_VALUE
                ),
                new Command(17, 10, 2, Op.ADD, 1)
        )));

        System.out.println(
                "Invalid/overflow cases: rejected"
        );
    }

    // Task minh họa BUG: từng get/set nguyên tử,
    // nhưng cả read-modify-write KHÔNG nguyên tử.
    private static Runnable staleReadThenWrite(
            AtomicInteger counter,
            CountDownLatch bothRead,
            CountDownLatch release
    ) {
        return () -> {
            int observed = counter.get();

            bothRead.countDown();

            try {
                if (!release.await(
                        10, TimeUnit.SECONDS
                )) {
                    throw new AssertionError(
                            "Không mở barrier"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }

            counter.set(observed + 1);
        };
    }

    private static void testControlledLostUpdate()
            throws Exception {
        ExecutorService pool =
                Executors.newFixedThreadPool(2);

        CountDownLatch bothRead =
                new CountDownLatch(2);
        CountDownLatch release =
                new CountDownLatch(1);

        AtomicInteger broken =
                new AtomicInteger(0);

        try {
            Future<?> first = pool.submit(
                    staleReadThenWrite(
                            broken, bothRead, release
                    )
            );

            Future<?> second = pool.submit(
                    staleReadThenWrite(
                            broken, bothRead, release
                    )
            );

            // Chỉ release khi CẢ HAI đã đọc 0.
            if (!bothRead.await(
                    10, TimeUnit.SECONDS
            )) {
                throw new AssertionError(
                        "Worker chưa đến điểm đọc"
                );
            }

            release.countDown();

            first.get(10, TimeUnit.SECONDS);
            second.get(10, TimeUnit.SECONDS);

            if (broken.get() != 1) {
                throw new AssertionError(
                        "Không tái hiện đúng lịch lost update"
                );
            }

            // Sửa bằng nguyên tử hóa toàn phép tăng.
            AtomicInteger correct =
                    new AtomicInteger(0);

            Future<?> fixed1 = pool.submit(
                    () -> {
                        correct.incrementAndGet();
                    }
            );

            Future<?> fixed2 = pool.submit(
                    () -> {
                        correct.incrementAndGet();
                    }
            );

            fixed1.get(10, TimeUnit.SECONDS);
            fixed2.get(10, TimeUnit.SECONDS);

            if (correct.get() != 2) {
                throw new AssertionError(
                        "Atomic increment bị sai"
                );
            }

            System.out.println(
                    "Controlled lost update: observed"
            );
            System.out.println(
                    "Atomic fix: verified"
            );
        } finally {
            release.countDown();
            pool.shutdownNow();
        }
    }

    public static void main(String[] args)
            throws Exception {
        testInvalidInput();
        testControlledLostUpdate();
        testShufflesAndWorkers();

        System.out.println(
                "All concurrency/determinism checks passed"
        );
    }
}
```

## 13. Cách chạy và đọc kết quả

Dùng JDK 17 trở lên:

```bash
javac ConcurrentDeterminismTests.java
java ConcurrentDeterminismTests
```

Đầu ra dự kiến:

```text
Invalid/overflow cases: rejected
Controlled lost update: observed
Atomic fix: verified
Deterministic parallel cases: 100
All concurrency/determinism checks passed
```

### 13.1. Đây có phải test framework như JUnit không?

Không. Đây là **standalone test harness** dùng `main` và `AssertionError` để học các cơ chế. Với dự án thực, bạn có thể đưa từng test vào JUnit hoặc framework tương ứng, dùng CI và báo cáo test.

### 13.2. Vì sao `testControlledLostUpdate` đáng tin hơn sleep?

Hai task:

```text
read broken=0
signal bothRead
await release
write observed+1
```

Thread test chỉ mở `release` khi **cả hai task đã báo đã đọc**. Do đó cả hai đều ghi 1. Ta đã **chủ động tạo một lịch lỗi**, thay vì trông đợi scheduler ngẫu nhiên.

**Cẩn thận:** `AtomicInteger` ở đây chỉ được dùng để làm rõ rằng `get()` và `set()` **riêng lẻ** là atomic, nhưng `get` → cộng → `set` không phải một operation atomic tổng thể. Nó không chứng minh mọi thao tác trên `AtomicInteger` đều an toàn cho mọi invariant.

### 13.3. Vì sao `incrementAndGet` cho 2?

Hai task gọi một phép tăng nguyên tử. Sau khi `Future.get()` hoàn tất cho cả hai, ta kiểm tra state cuối là 2. Từ đó kiểm chứng hợp đồng trong test này, không suy ra rằng một hệ phức tạp nhiều field đã tự có transaction.

### 13.4. Vì sao xáo input order?

`Collections.shuffle` thay **thứ tự giao command vào pipeline**, nhưng vẫn giữ `eventId`, `entityId`, `sequence` và operand.

Hợp đồng của bài là:

```text
Lệnh theo từng entity phải được áp dụng
theo sequence, không theo vị trí input.
```

Vì vậy kết quả phải bất biến khi shuffle. Nếu nguồn nghiệp vụ định nghĩa thứ tự bằng vị trí input, test cần thay; không được tự coi mọi input là permutation-invariant.

### 13.5. Vì sao `normalize` kiểm tra cả gap và duplicate?

Hai command:

```text
entity=101, seq=1
entity=101, seq=3
```

không thể tự suy ra `seq=2` có thể bỏ qua. Nếu nghiệp vụ yêu cầu prefix liên tục, phải reject/buffer cho đến khi đủ theo chính sách.

Nếu cả hai command có `seq=1`, cần từ chối duplicate hoặc dedup bằng event ID và payload theo một hợp đồng rõ. Việc **sort** không sửa được duplicate sequence.

### 13.6. Vì sao `Map.copyOf` dùng được trong ví dụ?

Keys là `Long`; values là `Long`, đều immutable. `Result` không chứa array hoặc object mutable được lộ ra.

Nếu đổi sang:

```java
Map<Long, long[]> state;
```

`Map.copyOf` vẫn là **shallow copy**: caller có thể mutate `long[]` bên trong. Test snapshot isolation phải được bổ sung defensive copy hoặc ownership protocol.

### 13.7. Vì sao `parallel` dùng `Future.get()`?

Một task có thể ném `ArithmeticException`, `IllegalStateException` hoặc `AssertionError`. Nếu chỉ `executor.submit(task)` rồi không gọi `get`, lỗi có thể không xuất hiện ở luồng test theo cách mong đợi.

`Future.get()` làm exception thành một outcome của test; nó còn cung cấp quan hệ completion/visibility cần thiết cho kết quả.

### 13.8. Vì sao `invokeAll` có timeout?

Một regression có thể khiến task không kết thúc. `invokeAll(tasks, timeout, unit)` trả về danh sách futures, trong đó task chưa xong có thể bị cancel. Ví dụ phát hiện `isCancelled()` rồi fail.

Điều này **không bảo đảm tự ngắt mọi mã đang chạy**: một task chặn trong native I/O hoặc bỏ qua interrupt có thể không dừng ngay. CI còn cần job-level timeout, leak detection và cleanup quy định.

### 13.9. Giới hạn của test harness

Test trên:

- Không bao phủ mọi possible interleaving.
- Không mô hình hóa nhiều JVM process hoặc database.
- Không chứng minh network delivery exactly-once.
- Không kiểm tra side effects ngoài process.
- Không đo performance.
- Không bảo đảm một runtime/hardware khác không có bug.
- Không thay cho model checking hay audit JMM chuyên sâu.

Nó cung cấp **oracle, seed, lịch ép buộc, assertion và timeout rõ**, là nền để phát triển test có hệ thống.

## 14. Một test pass bao nhiêu lần mới đủ?

Không có con số “1.000 lần là chắc chắn đúng”. Xác suất kích hoạt một race có thể cực nhỏ hoặc phụ thuộc điều kiện mà test chưa tạo ra.

Một stress test:

```text
for each configuration:
    repeat N runs
    vary seed
    vary worker count
    vary partitions
    record failures and diagnostics
```

giúp mở rộng khả năng phát hiện, nhưng:

\[
P(\text{không thấy lỗi trong }N\text{ lần})
\]

phụ thuộc xác suất lỗi trong **phân bố lịch thực thi thực tế mà test tạo ra**, chứ không cho một chứng minh tổng quát.

Nếu mỗi lần giả sử độc lập với xác suất lỗi \(p\), xác suất không thấy lỗi là:

\[
(1-p)^N
\]

Đó chỉ là **mô hình xác suất giản lược**. Các lần chạy trên cùng phần cứng, same schedule bias và cùng configuration thường không độc lập hoàn toàn.

### 14.1. Bao phủ cấu hình quan trọng hơn chỉ tăng N

Đổi:

- Số worker `1,2,4,8`.
- Batch size và partition count.
- Input sorted, reverse-sorted, shuffled.
- Mức contention trên cùng key.
- Kích thước dataset và skew.
- JVM/JDK/GC/CPU ở môi trường hỗ trợ.
- Những đường exception/cancel/retry.
- State ban đầu rỗng và đã có dữ liệu.
- Sequence gap và duplicate.

Những thay đổi có mục đích thường phát hiện nhiều lỗi hơn việc chạy lặp đúng một tình huống quá đơn giản.

## 15. Khi nhiều worker cập nhật chung một key

Ví dụ sai:

```java
Map<Long, Long> balances = new HashMap<>();

// Đồng thời ở nhiều thread:
long old = balances.getOrDefault(entityId, 0L);
balances.put(entityId, old + delta);
```

`HashMap` không được thiết kế cho concurrent mutation không đồng bộ; cả tính đúng và tính toàn vẹn cấu trúc đều có thể bị ảnh hưởng.

Đổi thành `ConcurrentHashMap` nhưng vẫn làm:

```java
long old = map.getOrDefault(key, 0L);
map.put(key, old + delta);
```

có thể vẫn mất cập nhật vì **read-modify-write không nguyên tử**.

Nếu phép cộng theo key phù hợp:

```java
ConcurrentHashMap<Long, Long> map =
        new ConcurrentHashMap<>();

map.merge(key, delta, Math::addExact);
```

thì việc merge cho một key có semantics update nguyên tử theo contract của `ConcurrentHashMap`, khi dùng đúng API và không làm side effects trong remapping function.

### 15.1. Nhưng `merge` không giải quyết tất cả

- Nếu nghiệp vụ có `SET` và `ADD` với sequence, merge chỉ cộng không thay thứ tự.
- Nếu invariant liên quan hai entity, atomicity từng key là chưa đủ.
- Nếu duplicate event retry, merge vẫn có thể cộng lặp.
- Nếu `delta` có thể overflow, phải có chính sách `Math.addExact` hoặc miền số phù hợp.
- Nếu cần stable snapshot của toàn map, phải có protocol snapshot riêng.

**Test per-key correctness không thay test cross-key invariant.**

## 16. Tính xác định khác thứ tự giao task

`ExecutorService` không hứa các task sẽ **hoàn thành đúng thứ tự submit**. Ví dụ:

```text
submit A
submit B

finish B
finish A
```

là hợp lệ.

`invokeAll` trả danh sách `Future` theo thứ tự các task trong collection đầu vào theo contract, nhưng **điều đó không có nghĩa task chạy tuần tự**. Đừng dùng thứ tự `Future.get` làm bằng chứng execution order.

### 16.1. Tách xử lý và xuất kết quả

Một pipeline tốt:

```text
parallel compute -> results keyed by ID
          |
          v
sort keys / stable merge
          |
          v
serialize output
```

Nếu output là `Map`, `Map.equals` bỏ qua iteration order. Nếu API là JSON array hoặc CSV có thứ tự, phải kiểm tra chính **dãy đầu ra**.

### 16.2. Không dùng `HashMap` iteration làm thứ tự công bố

`HashMap` không hứa thứ tự iteration. JDK, dữ liệu, hash collisions và biến đổi của map có thể khiến thứ tự thay đổi.

Nếu cần canonical output:

```java
Map<Long, Long> sorted =
        new TreeMap<>(results);

for (Map.Entry<Long, Long> entry : sorted.entrySet()) {
    // encode theo thứ tự key đã xác định
}
```

**Canonicalization phải bao phủ toàn serialization**, gồm định dạng số, kiểu ký tự, thứ tự field và schema version nếu yêu cầu byte-exact.

## 17. Floating-point reduction: đúng về số học chưa chắc giống từng bit

IEEE 754 floating-point thực hiện làm tròn theo từng phép tính. Ví dụ trực giác:

\[
(10^{16} + (-10^{16})) + 1 = 1
\]

nhưng:

\[
10^{16} + ((-10^{16}) + 1)
\]

có thể trở thành \(0\) trong `double` vì phép cộng \(-10^{16}+1\) làm mất số 1 ở mức độ chính xác biểu diễn.

Vì vậy:

```text
sum(chunk A) + sum(chunk B)
```

có thể khác bitwise với:

```text
sum(all elements in original order)
```

khi chia chunk hoặc thay reduction tree.

### 17.1. Hai loại hợp đồng kết quả

**Approximate numerical reproducibility:**

```text
abs(actual - expected)
    <= absoluteTolerance
    + relativeTolerance * abs(expected)
```

Thích hợp nếu ứng dụng cho phép sai số và tolerance có cơ sở từ miền dữ liệu.

**Bitwise reproducibility:**

```text
Double.doubleToRawLongBits(actual)
    == Double.doubleToRawLongBits(expected)
```

Cần khi replay/audit/checksum yêu cầu từng bit giống nhau, bao gồm quyết định xử lý `-0.0`, NaN payload và những trường hợp đặc biệt theo contract.

### 17.2. Một comparator sai với NaN

```java
Math.abs(actual - expected) < 1e-9
```

không có nghĩa đúng khi một giá trị là NaN: phép so sánh trả `false` hoặc có thể tạo đường kiểm tra không phù hợp. Với Infinity và expected gần 0 cũng cần quy tắc.

Một helper minh họa:

```java
static boolean approximatelyEqual(
        double actual,
        double expected,
        double absTolerance,
        double relTolerance
) {
    if (Double.isNaN(actual)
            || Double.isNaN(expected)) {
        return false;
    }
    if (actual == expected) {
        return true; // Bao gồm cùng Infinity.
    }
    if (!Double.isFinite(actual)
            || !Double.isFinite(expected)) {
        return false;
    }
    if (absTolerance < 0 || relTolerance < 0) {
        throw new IllegalArgumentException(
                "Tolerance âm"
        );
    }

    double difference = Math.abs(actual - expected);
    double scale = Math.max(
            Math.abs(actual),
            Math.abs(expected)
    );

    return difference <=
            absTolerance + relTolerance * scale;
}
```

Đây là một mẫu đơn giản; việc chọn tolerance đúng còn phụ thuộc độ lớn, số phép cộng, nguồn dữ liệu và yêu cầu nghiệp vụ. Công thức có thể overflow ở những trường hợp cực đoan của `double`; test số học nghiêm ngặt cần phân tích riêng.

## 18. Tạo floating reduction tái lập

Muốn bitwise ổn định khi đổi số worker:

1. Cố định **thứ tự input logic**.
2. Cố định **cách chia thành chunk** độc lập số worker.
3. Cố định phép tính trong mỗi chunk.
4. Cố định cây merge giữa kết quả chunk.
5. Tránh các phép tối ưu/đổi phép toán ngoài contract, kiểm soát FMA/NaN nếu liên quan.
6. Kiểm thử theo JDK/hardware/runtime được hỗ trợ.

Ví dụ:

```text
N = 12
fixed chunk size = 4

chunk0 = [0..3]
chunk1 = [4..7]
chunk2 = [8..11]

parallel compute chunks
       |
       v
merge in index order:
  chunk0 -> chunk1 -> chunk2
```

Số worker có thể thay đổi từ 1 đến 8, nhưng chunk boundary và merge order giữ nguyên.

**Lưu ý:** nếu tính total từ partial sums theo fixed order, kết quả được xác định theo **thuật toán đó**, không nhất thiết bằng phép cộng tuần tự từng phần tử. Test oracle phải phản ánh đúng hợp đồng đã chọn.

### 18.1. Pairwise summation và Kahan

Pairwise reduction hoặc compensated summation như Kahan có thể cải thiện sai số trong nhiều tình huống. Tuy nhiên, nếu thứ tự/chunk thay đổi thì kết quả bitwise vẫn có thể đổi.

**Độ chính xác số học** và **tái lập bitwise** là hai mục tiêu có thể bổ sung nhưng không đồng nghĩa.

### 18.2. Có nhất thiết phải bitwise bằng nhau?

Không. Với analytics báo cáo trung bình, relative tolerance có thể đủ. Với một simulation deterministic replay hoặc hash của authoritative state, bitwise reproducibility có thể bắt buộc.

Viết rõ mục tiêu trước khi dựng test để không tạo false positives hoặc bỏ qua sai lệch quan trọng.

## 19. Tổng số nguyên: overflow cũng phá hợp đồng

Với `long` Java, phép cộng thường **wrap modulo** theo semantics kiểu nguyên. Nếu dùng sum cho tiền hoặc giới hạn cứng, wrap thành số âm có thể làm sai nghiệp vụ.

Dùng:

```java
long total = Math.addExact(total, value);
```

để từ chối overflow, hoặc dùng `BigInteger`/decimal type nếu miền số đòi lớn hơn.

### 19.1. Hai phép cộng đúng từng bước vẫn có thể overflow giữa chừng

Giả sử các số:

```text
Long.MAX_VALUE
1
-1
```

Tổng toán học cuối có thể vừa miền, nhưng cộng theo một thứ tự có thể overflow tạm. Nếu hợp đồng là “không phép cộng trung gian nào được overflow”, thứ tự ảnh hưởng kết quả reject.

Nếu hợp đồng là tổng toán học chính xác rồi mới kiểm tra miền, cần dùng **miền tích lũy rộng hơn** (ví dụ `BigInteger`) hoặc thuật toán tương đương. Đừng ngầm thay đổi semantics khi parallelize.

### 19.2. Test miền biên

Nên có:

```text
0
1
-1 nếu domain cho phép
Long.MAX_VALUE
Long.MIN_VALUE
MAX + 1
MIN - 1
những tổ hợp có overflow trung gian
```

Bài demo chủ động giới hạn operand không âm và phát hiện overflow bằng `Math.addExact`; đó là **một lựa chọn contract**, không phải mọi hệ DOP đều bắt buộc giống vậy.

## 20. Test linearizability: không chỉ xem final map

Một concurrent API có các thao tác:

```text
put(k, v)
get(k)
remove(k)
```

Linearizability đòi có thể tìm một thứ tự tuần tự của các operation phù hợp với:

- Semantics của cấu trúc.
- Thứ tự **non-overlapping operations** theo thời gian thực.

Nếu một `put` hoàn tất trước khi `get` bắt đầu, `get` phải chịu ràng buộc phù hợp. Nếu hai operation chồng lấn thời gian, một số thứ tự có thể được phép.

### 20.1. Operation history

Một test có thể ghi:

```text
thread A:
  invoke put(k,1) at t1
  return success at t4

thread B:
  invoke get(k) at t2
  return 0 at t3
```

Vì `get` xảy ra **chồng lấn** với `put`, `get=0` có thể hợp lệ tùy state ban đầu và semantics.

Nhưng:

```text
put(k,1) trả success trước khi get(k) bắt đầu
get(k) trả 0
```

có thể vi phạm linearizability trong một key-value store không có điều kiện stale read đặc biệt.

### 20.2. Lưu lịch sử không có nghĩa đã chứng minh tuyến tính hóa

Cần một checker thử các sắp xếp hợp lệ, giữ real-time order và state machine specification. Với lịch sử lớn, bài toán tìm linearization có thể tốn kém.

Các công cụ như **Lincheck** hỗ trợ kiểm tra các concurrent data structures qua test scenarios và consistency models, nhưng cần xem đúng thư viện/version/API đang dùng. Chúng không thay business-level validation hoặc test dữ liệu phân tán.

## 21. JCStress: chạy thử các kết quả mà JMM cho phép

**JCStress** là một công cụ kiểm thử concurrency cho Java, hữu ích để khai báo một trạng thái chung, nhiều actor, và các outcome được phép/cấm theo Java Memory Model.

Ví dụ tình huống khái niệm:

```text
Shared state:
  x = 0
  y = 0

Actor A:
  x = 1
  read y -> r1

Actor B:
  y = 1
  read x -> r2
```

Tập kết quả được phép **phụ thuộc** vào việc `x`, `y` là plain, volatile, atomic hoặc được đồng bộ như thế nào.

Một JCStress test có thể định nghĩa outcome:

```text
ACCEPTABLE
FORBIDDEN
ACCEPTABLE_INTERESTING
```

và chạy thử rất nhiều lịch/thực thi trên runtime cụ thể.

### 21.1. Không đưa ra một ví dụ JMM với nhãn “cấm” khi chưa phân tích

Nếu hai biến là plain non-volatile, những reorder/visibility behaviors có thể khiến nhiều cặp kết quả xuất hiện. Không nên suy chỉ từ trực giác tuần tự rằng một cặp chắc chắn bị JMM cấm.

Muốn kết luận, cần xem **JMM và thiết kế đúng của test actor**.

### 21.2. JCStress không phải một phần JDK chuẩn

Ví dụ Java 17 của bài dùng JDK thuần. Để dùng JCStress cần dependency/harness riêng, lựa chọn version tương thích và chạy trong môi trường có thời gian/tài nguyên phù hợp.

Một test không thấy forbidden outcome là **bằng chứng thực nghiệm giới hạn**, không phải chứng minh hình thức cho mọi JDK/CPU/schedule.

## 22. Deadlock, livelock và starvation

Ba vấn đề có thể khiến dữ liệu không sai nhưng hệ **không hoàn thành**.

**Deadlock:** hai hay nhiều thread chờ tài nguyên do nhau giữ.

```text
T1: giữ lock A -> đợi B
T2: giữ lock B -> đợi A
```

**Livelock:** threads liên tục thay đổi trạng thái hoặc retry nhưng không tiến triển có ích.

**Starvation:** một thread không được phục vụ trong thời gian dài, dù hệ tổng thể vẫn có throughput.

### 22.1. Test timeout nhưng không đồng nhất timeout với deadlock

Một test chậm có thể do:

- GC pause.
- CPU contention.
- I/O chậm.
- Worker bị starvation.
- Deadlock thật.
- Resource leak.
- CI quá tải.

Khi timeout, ghi diagnostics như thread dump, lock ownership, queue depth, task IDs và thời điểm bắt đầu. Không tự kết luận `TimeoutException == deadlock`.

### 22.2. Lock ordering

Nếu cùng cần hai khóa:

```text
lock(course 10)
lock(course 20)
```

định nghĩa thứ tự chuẩn theo ID giúp giảm nguy cơ deadlock. Test cần thử cập nhật hai entity theo thứ tự input ngược nhau, đặc biệt ở operation chuyển nguồn lực.

### 22.3. Timeout có giới hạn phù hợp

Test nên có:

- Timeout cho latch/barrier.
- Timeout chờ future.
- Executor shutdown và kiểm tra worker còn sống khi cần.
- CI job-level timeout.
- Diagnostics khi chậm.
- Không dựa vào `Thread.stop()` hoặc kill tùy tiện trong test nội bộ.

## 23. Retry, duplicate và idempotency

Một worker có thể xử lý event rồi crash **trước acknowledgment**. Broker gửi lại event:

```text
E101: ADD(5)
E101: ADD(5) // retry cùng eventId
```

Nếu cứ cộng cả hai, final state sai dù code thread-safe và không có race.

Cần test:

1. Một event đến một lần.
2. Cùng eventId đến hai lần với payload giống.
3. Cùng eventId đến hai lần với payload khác.
4. Event đến đảo thứ tự.
5. Event bị thiếu rồi được gửi sau.
6. Crash sau commit nhưng trước acknowledgment.
7. Hai worker cố commit cùng eventId đồng thời.

### 23.1. `HashSet` trong memory không phải durable dedup

Một `Set<Long>` trong process có thể chặn duplicate tạm thời. Nhưng sau restart, dữ liệu này mất nếu không persisted.

Đối với side effect bền, receipt/dedup cần được commit theo cùng transaction hoặc một protocol nhất quán với effect, nếu yêu cầu exactly-once business application.

### 23.2. Test retry phải kiểm tra outcome

Không đủ để final total bằng mong đợi; cần xác minh:

```text
E101 lần đầu -> APPLIED
E101 retry -> ALREADY_APPLIED
E101 same ID different payload -> CONFLICT
```

Nếu API thiết kế khác, kiểm tra theo contract tương ứng. Không dùng “cùng số tổng” thay cho biên bản áp dụng sự kiện.

## 24. Cancellation, interruption và partial results

Trong Java, `Thread.interrupt` là một cơ chế **yêu cầu** hủy/hợp tác; nó không bảo đảm mọi task ngừng tức thời.

Một batch gồm 100 entity có thể:

- 60 task đã hoàn tất.
- 20 đang chạy.
- 20 chưa bắt đầu.
- Một task lỗi.

Hệ phải chọn:

**All-or-nothing:** không publish bất kỳ aggregate mới nào cho đến khi toàn batch hợp lệ.

**Partial outcome:** publish phần được phép với trạng thái chi tiết từng item.

**Resume/checkpoint:** lưu phần đã commit và tiếp tục ở mốc đúng.

### 24.1. Không publish trạng thái nửa chừng

Nếu nhiều worker viết trực tiếp vào shared SoA arrays rồi test thất bại ở task thứ 61, reader có thể thấy nửa batch đã cập nhật.

Một lựa chọn:

```text
compute into private buffers
       |
       v
validate all results
       |
       v
publish one immutable snapshot
```

Nếu cần update dần, phải định nghĩa các **partial commit boundaries** và reader semantics.

### 24.2. Test hủy ở điểm khó

- Ngay trước khi publish.
- Sau khi một task hoàn tất nhưng trước `Future.get`.
- Giữa khi cập nhật hai cột.
- Khi worker giữ lock.
- Giữa DB commit và message acknowledgment.
- Khi queue đầy hoặc backpressure.
- Khi retried task trùng event ID.

Cần xác minh cleanup, không giữ lock/buffer mãi, và không sinh duplicate side effect.

## 25. Kiểm thử immutable snapshot và atomic publication

Giả sử:

```java
record Snapshot(
        long version,
        Map<Long, Long> totals,
        Map<Long, Long> versions
) {}
```

Một `AtomicReference<Snapshot>` chỉ công bố snapshot **hoàn chỉnh**:

```java
Snapshot one = reference.get();
long total = one.totals().get(entityId);
long version = one.versions().get(entityId);
```

Reader lấy **một snapshot handle**; writer tạo object mới và CAS hoặc set một lần.

### 25.1. Một test hữu ích

1. Writer liên tục tạo `Snapshot(version=n, value=n*2)`.
2. Reader liên tục lấy **một tham chiếu**.
3. Assert `value == version*2` trong snapshot đó.
4. Thử lỗi khi publish `version` và `value` qua **hai reference riêng**.
5. Test snapshot cũ không đổi sau các commit mới.

Nếu chỉ kiểm tra final snapshot sau khi writer dừng, có thể bỏ sót fractured reads xảy ra trong thời gian update.

### 25.2. `Map.copyOf` không phải deep immutability

Nếu snapshot chứa:

```java
Map<Long, int[]> mutableArrays;
```

caller vẫn có thể sửa các array. Test phải thử giữ alias trước publication rồi mutate sau publication, hoặc clone dữ liệu đúng cách.

**Tính bất biến của một snapshot là thuộc tính của toàn object graph và quyền sở hữu**, không chỉ của field `final`.

## 26. SoA: mọi cột phải cùng hàng và cùng version

Trong **Structure of Arrays (SoA)**:

```text
entityIds[]   long
positionX[]   double
positionY[]   double
velocityX[]   double
velocityY[]   double
```

Bất biến:

```text
entityIds[i]
positionX[i], positionY[i]
velocityX[i], velocityY[i]
```

đều thuộc một entity tại index `i`.

### 26.1. Test permutation

Nếu sort theo entity ID, phải áp **cùng một permutation** cho mọi cột. Test có thể giữ oracle dạng:

```text
id -> immutable tuple(x,y,vx,vy)
```

rồi so sau sort. Không chỉ so tổng `positionX` vì nhiều hoán vị sai vẫn có tổng giống nhau.

### 26.2. Test swap-remove

Giả sử xóa entity ở slot 2 bằng cách đưa entity cuối lên slot 2. Cần kiểm tra:

- Mọi cột đã swap tương ứng.
- `idToSlot` của entity được chuyển đã cập nhật.
- ID của entity bị xóa không còn được tìm thấy.
- `size` giảm đúng.
- Cached slot cũ không được dùng khi layout version đổi.
- Reader snapshot cũ không nhìn thấy mutable new state nếu API hứa snapshot.

### 26.3. False sharing và test correctness

Hai worker ghi các phần tử khác nhau nhưng cùng cache line có thể gây **false sharing** làm chậm, không nhất thiết gây data race nếu các vị trí riêng biệt và memory semantics đúng.

Vì vậy cần tách:

```text
correctness tests -> dữ liệu có sai/race không?
performance tests -> cache-line contention có làm chậm không?
```

Không xem một benchmark nhanh/chậm như chứng minh thread safety.

## 27. ECS: phase boundaries và entity ownership

Trong **Entity–Component–System (ECS)**, nhiều systems có thể đọc/ghi cùng component:

```text
PhysicsSystem -> Position
CollisionSystem -> Position / Health
RenderSystem -> Position
```

Nếu Physics đang ghi Position trong khi Render đọc, có thể có:

- Data race.
- Trạng thái vị trí giữa hai tick.
- Entity ID/slot mapping bị đổi khi swap-remove.
- Kết quả phụ thuộc thứ tự cập nhật không được định nghĩa.

### 27.1. Test theo phase

Một lịch:

```text
Phase 1: read prior snapshot
Phase 2: parallel compute next components
Phase 3: barrier
Phase 4: publish next snapshot
Phase 5: consumers render/query
```

Test:

1. Render không được thấy next state trước barrier.
2. Mọi component của một entity dùng cùng tick/version.
3. Entity thêm/xóa trong phase cho phép, không phá slot mapping.
4. Bất kỳ worker nào lỗi trước publish không làm lộ partial next state.
5. Cùng input và tick order tái hiện cùng result theo mức determinism đã hứa.

### 27.2. Scheduler dependency graph

Nếu System B đọc dữ liệu A đang ghi, phải có dependency:

```text
A -> B
```

Nếu A và B độc lập theo read/write sets, có thể chạy song song.

Test scheduler bằng nhiều cách sắp xếp **hợp lệ** của dependency graph; kết quả phải giống nhau nếu hợp đồng nói order-independent. Nếu hai systems giao hoán không đúng, graph hoặc mô hình update phải được sửa.

## 28. So sánh kết quả không chỉ bằng một checksum

Một checksum/hash có thể hữu ích khi chạy nhiều cấu hình:

```text
seed=123, workers=8, stateHash=...
```

Nhưng hai state khác nhau có thể có cùng hash (collision), và một phép hash không canonical có thể đổi theo iteration order.

Trong unit test nhỏ, **so trực tiếp từng field** hoặc toàn snapshot đã canonicalize.

Với state lớn:

1. Canonicalize thứ tự entity và field.
2. Serialize theo schema/version rõ.
3. Tính hash trên bytes chuẩn.
4. Nếu hash mismatch, thu diff theo key/field.
5. Khi cần mức bảo đảm cao, không xem một hash không có phân tích collision như chứng minh tuyệt đối.

### 28.1. Hash và floating-point

Nếu một state có `double`, cần chính sách:

- So bitwise hay tolerance?
- Xử lý `NaN`, `-0.0` ra sao?
- Có chuẩn hóa NaN payload trước hash không?
- Algorithm có cho phép thay reduction order không?

Không thể nói “deterministic hash” nếu thứ tự encode hoặc ngữ nghĩa số chưa xác định.

## 29. Kiểm thử cấp database và dịch vụ phân tán

Nhiều lỗi đồng thời không xuất hiện trong unit test Java thuần:

- Hai transaction cùng nhận slot cuối cùng của khóa học.
- `READ COMMITTED` ghép nhiều query từ hai snapshots.
- Projection đến chậm và kết quả báo cáo bị trộn.
- Outbox event được publish hai lần khi relay crash.
- CDC connector restart và gửi lại offset.
- Consumer xử lý event v6 trước v5.
- Rebuild projection bị dừng giữa lúc publish.
- Cache invalidation đi qua race với reader cũ.

### 29.1. Fault injection cần đúng điểm

Có thể thử lỗi:

```text
T0: validate command
T1: begin transaction
T2: update authoritative rows
T3: insert outbox
T4: commit DB
T5: publish to queue
T6: acknowledge client
T7: update projection
T8: persist checkpoint
```

Đặt crash/retry tại từng ranh giới, rồi so:

- Trạng thái nguồn sự thật.
- Receipt/idempotency event.
- Outbox backlog.
- Projection checkpoint.
- Số side effects được gửi.
- Hành vi đọc từ cache.

Không thể gọi toàn chuỗi là “một transaction” nếu chỉ T1–T4 thật sự nằm trong cùng database transaction.

### 29.2. Eventual consistency cần assertion có deadline

Một test projection bất đồng bộ thường không nên dùng:

```java
Thread.sleep(200);
assertEquals(expected, projection.get());
```

vì 200 ms không bảo đảm worker xử lý xong.

Thay vào đó, **poll theo điều kiện** trong deadline:

```text
cho đến khi projection checkpoint >= target
hoặc timeout
```

Dù vậy, checkpoint cao không luôn đồng nghĩa đã xử lý đủ mọi event nếu implementation cho phép gap. Cần contract **contiguous progress** hoặc điều kiện theo event ID.

### 29.3. Tính xác định across processes

Hai process có thể khác:

- JDK/CPU.
- Source partition và offset.
- Clock.
- Random seed.
- Config/feature flags.
- Dữ liệu cache.
- Local timezone/locale.
- Schema version.
- Floating-point algorithm.
- Error recovery path.

Nếu mục tiêu replay kết quả bitwise/semantic, cần lưu **cả những điều kiện tác động kết quả**, không chỉ danh sách input commands.

## 30. Property-based và metamorphic testing

**Property-based test** sinh dữ liệu có cấu trúc, rồi kiểm tra bất biến. Với command engine, một generator nên:

1. Sinh entity IDs hợp lệ.
2. Sinh sequence liên tục cho từng entity.
3. Sinh `SET` và `ADD` theo miền giá trị.
4. Sinh event IDs duy nhất.
5. Tạo baseline oracle tuần tự.
6. Xáo input và đổi số worker.
7. So outputs theo contract.

### 30.1. Metamorphic properties

Nếu không dễ biết kết quả mong đợi của mọi input lớn, có thể kiểm tra quan hệ:

**Permutation invariance:** nếu order được quyết định bởi sequence, shuffle input không đổi final map.

**Worker-count invariance:** đổi từ 1 lên 8 worker không đổi final state theo key.

**Partition invariance:** nếu partitioning bảo toàn per-entity order, đổi số partition không đổi semantic result.

**Idempotency:** lặp cùng event ID không tạo side effect lần hai nếu contract định nghĩa.

**Snapshot immutability:** đọc snapshot cũ sau update vẫn cho cùng values.

**Locality independence:** đổi layout AoS/SoA nhưng không đổi biểu diễn logic thì output như nhau.

### 30.2. Những property không luôn đúng

Không được áp `permutation invariance` lên một event stream **được định nghĩa theo arrival order** nếu không có sequence khác.

Không thể yêu cầu bitwise floating sum bằng nhau khi algorithm cho phép arbitrary reduction order.

Nếu một operation phụ thuộc chéo nhiều entity, việc xử lý từng entity độc lập có thể không tương đương với oracle.

**Property phải là hệ quả của contract, không chỉ là một điều ta muốn test pass.**

### 30.3. Shrinking

Khi input lớn gây lỗi, property-based framework có thể thu nhỏ thành:

```text
2 entities
3 commands
2 threads
1 particular interleaving
```

Một test case nhỏ dễ giải thích hơn một failure với 100.000 events. Với concurrency, shrinking cần giữ **đủ điều kiện gây lỗi**, bao gồm dependency và lịch tương tác.

## 31. Test generator và seed tái lập

Một failure report nên chứa ít nhất:

```text
testName
seed
input generator version
generated input hoặc đường lưu case
worker count
partition count
batch size
JDK/JVM version
OS/CPU/config
snapshot/checkpoint
expected result
actual result
exception/thread dump nếu có
```

### 31.1. Vì sao seed không đủ?

Cùng seed nhưng generator code đã đổi có thể tạo input khác. Cùng input nhưng scheduler khác có thể cho interleaving khác.

Do đó nên giữ **input đã sinh** và, nếu được, **trace các operation/barrier/scheduling checkpoints** giúp tái hiện.

### 31.2. Tránh timestamp trong oracle

Nếu một algorithm gắn `Instant.now()` vào event rồi so byte-exact output, hai lần chạy sẽ khác ngay cả khi concurrent logic đúng.

Đưa clock qua dependency:

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        ZoneOffset.UTC
);
```

Đây là ví dụ dùng `Clock` có thể được inject; khi biến thành code đầy đủ cần import `java.time.Clock`, `Instant`, `ZoneOffset`.

Tương tự, inject `Random`/ID provider thay vì gọi nguồn nondeterminism ẩn trong hot path khi test cần tái lập.

## 32. Không làm test phụ thuộc vào timing vô nghĩa

Một test yếu:

```java
long started = System.nanoTime();
runParallel();
assertTrue(System.nanoTime() - started < threshold);
```

Latency phụ thuộc CI load, JIT warmup, GC, CPU scaling. Dùng ngưỡng quá chặt làm test flaky, **không chứng minh concurrent correctness**.

Tách:

**Correctness suite:** assert state/outcome/invariants, liveness deadline rộng, control interleavings.

**Performance suite:** benchmark có warmup, nhiều fork, môi trường ổn định và metric riêng.

### 32.1. JMH không phải concurrency correctness checker

JMH giúp đo throughput/latency JVM trong điều kiện benchmark. Nó **không** tự kiểm tra linearizability hoặc JMM outcomes.

Một implementation sai có thể rất nhanh. Không chọn nó chỉ vì benchmark `ops/s` cao.

### 32.2. Test stress cũng không thay invariant specification

Stress test chỉ phát hiện lỗi mà assertion mô tả. Nếu test không bao giờ kiểm tra duplicate email hoặc drift của totals, nó có thể báo pass khi những lỗi ấy tồn tại.

## 33. CI pipeline kiểm thử đồng thời

Một thiết kế nhiều tầng:

| Tầng | Mục tiêu | Chạy khi nào |
| --- | --- | --- |
| Unit pure transformations | Oracle, boundary, invalid inputs | Mỗi commit |
| Controlled interleaving tests | Lost updates, publication, order | Mỗi commit |
| Multi-worker property tests | Shuffles/seeds/partitions | Mỗi commit hoặc nightly |
| JCStress/Lincheck scenarios | JMM/concurrent object histories | Nightly hoặc release |
| Database isolation integration | Locks, write skew, transaction | CI integration |
| Fault injection | Crash/retry/outbox/checkpoint | Staging/nightly |
| End-to-end load | Throughput, P95/P99, lag | Performance environment |
| Long-running soak | Leak, starvation, rare interleavings | Scheduled/soak environment |

Không nhất thiết mọi nhóm phải chạy full matrix ở mỗi pull request. Quan trọng là **mức rủi ro và khả năng phát hiện** được phân bổ hợp lý.

### 33.1. Failures phải có phân loại

Khi test fail:

- **Wrong result:** invariant/value/ordering sai.
- **Safety violation:** unauthorized/duplicate effect, negative counts, invalid state.
- **Liveness failure:** timeout, deadlock, starvation nghi ngờ.
- **Infrastructure:** CI thiếu tài nguyên, network/test service chết.
- **Nondeterministic specification:** test kỳ vọng quá mạnh so với contract.
- **Performance regression:** latency/throughput xấu nhưng semantics đúng.

Không tự gắn nhãn “flaky” rồi bỏ qua một lỗi race chưa hiểu.

## 34. Bộ test matrix theo đặc điểm dữ liệu

| Chiều | Các trường hợp nên thử | Lỗi có thể lộ |
| --- | --- | --- |
| Worker count | 1,2,4,8, nhiều hơn entity count | Partition/race/order |
| Input order | sorted, reverse, shuffled | Dependence vào arrival order |
| Event type | SET, ADD, mixed | Noncommutativity |
| Sequence | contiguous, gap, duplicate | Miss/reorder |
| Event identity | unique, retry, same ID different payload | Idempotency/conflict |
| Entity skew | đều, một hot key | Contention/starvation |
| Numeric range | 0, near max, overflow | Wrap/precision |
| Snapshot lifecycle | old/new readers | Fractured read/alias mutation |
| Cancellation | trước/sau publish | Partial state/resource leak |
| Transport | out of order, duplicate, delayed | Replay/checkpoint |
| Layout | AoS, SoA, reordered slots | Alignment/cached slot |
| Floating reduction | fixed/random chunk sizes | Bitwise drift |

**Dùng matrix để chọn ca kiểm thử có ý nghĩa**, không nhất thiết nhân Descartes mọi chiều thành vô số combinations.

## 35. Những sai lầm phổ biến

**1. Chạy hai thread một lần rồi tuyên bố an toàn.** Không có bằng chứng bao phủ lịch giao thoa khó.

**2. Chỉ assert không có exception.** Kết quả có thể mất cập nhật hoặc duplicate.

**3. Coi seed của Random là seed scheduler.** Hai nguồn nondeterminism khác nhau.

**4. Dùng `sleep()` để ép thứ tự thread.** Không có ràng buộc happens-before theo điều kiện mong muốn.

**5. Có latch nhưng không có timeout.** Một task lỗi có thể treo CI.

**6. Submit tasks nhưng không gọi `Future.get()`.** Exception trong worker có thể bị che.

**7. `volatile counter++` được coi là nguyên tử.** Read-modify-write vẫn có thể lost update.

**8. Dùng `ConcurrentHashMap` với `get` rồi `put`.** Hai call riêng không thành một update atomic.

**9. Chỉ kiểm tra final count.** Có thể bỏ qua sai thứ tự, duplicate side effect và snapshot dở.

**10. Dùng implementation concurrent với một worker làm oracle duy nhất.** Có thể chia sẻ bug giữa baseline và candidate.

**11. Sort input theo thread completion time.** Đổi thứ tự nghiệp vụ.

**12. Bắt known sequence gap rồi tự bỏ qua.** Có thể áp dụng state không đầy đủ.

**13. Cho rằng mọi phép cộng có thể reorder.** `double`, overflow và side effects có semantics khác.

**14. So `double` bằng tolerance tùy ý.** Có thể bỏ qua lỗi lớn so với miền dữ liệu.

**15. Yêu cầu bitwise equality khi contract chỉ hứa tolerance.** Tạo false failures.

**16. Dùng `HashMap` iteration order làm canonical output.** Không được bảo đảm.

**17. Copy `Map` nhưng giữ mutable array values.** Snapshot cũ vẫn thay đổi qua alias.

**18. Publish các cột SoA riêng rẽ.** Reader có thể ghép nhiều version.

**19. Dùng cached slot ECS sau swap-remove.** Có thể update nhầm entity.

**20. Tin một phép tăng nguyên tử bảo vệ invariant xuyên hai field.** Cần transaction/snapshot aggregate.

**21. Gửi side effect trong CAS retry loop.** CAS thất bại có thể gửi lại.

**22. Một event ID trong memory là đủ cho durable idempotency.** Restart làm mất dedup state.

**23. Tự động retry mãi một exception deterministic.** Có thể tạo lặp vô hạn.

**24. Cho rằng timeout luôn có nghĩa deadlock.** Cần phân loại và diagnostics.

**25. Cho rằng shutdownNow lập tức dừng mọi worker.** Interrupt cần hợp tác.

**26. Chỉ test algorithm, không test parse/queue/commit boundaries.** Lỗi có thể nằm ở delivery/checkpoint.

**27. Coi JMH throughput là chứng minh correctness.** Performance và semantics độc lập.

**28. Không lưu input gây lỗi.** Seed/generator/JDK/schedule thay đổi có thể làm bug khó tái hiện.

**29. Chỉ nhìn hash, không có diff theo entity.** Khó debug và có thể che collisions.

**30. Bỏ qua quyền sở hữu dữ liệu khi đổi AoS sang SoA.** Tối ưu layout không giải quyết data races.

## 36. Bài tập thực hành

### 36.1. Bài 1 — Phân loại các lỗi

Một pipeline song song có:

```text
A. Final counter = 999 thay vì 1000
B. Final counter = 1000 nhưng output list đảo thứ tự
C. Final double sum khác 1 ULP
D. Chạy lâu và không kết thúc
E. Hai email gửi cho cùng event
```

Hãy phân loại theo thread safety, order contract, numerical determinism, liveness và idempotency. Với mỗi trường hợp, viết một assertion và nói rõ liệu kết quả có chắc là lỗi không.

### 36.2. Bài 2 — Bắt lost update có kiểm soát

Dùng hai worker và `CountDownLatch`:

1. Cho cả hai cùng đọc 0.
2. Đợi cả hai đã đọc.
3. Mở barrier.
4. Cả hai ghi 1.
5. Assert trạng thái sai đúng theo lịch ép.
6. Đổi sang `incrementAndGet`.
7. Assert 2, không cần hy vọng lịch race ngẫu nhiên.

Giải thích vì sao `Thread.sleep` không thay được barrier.

### 36.3. Bài 3 — Chạy mã Java 17

Với `ConcurrentDeterminismTests`:

1. Biên dịch/chạy và ghi kết quả.
2. Thử 1, 2, 4, 8 worker.
3. Tăng số seed lên 100.
4. Thêm entity 505 với hai command `SET` và `ADD`.
5. Đổi thứ tự input và đảm bảo oracle không đổi.
6. Cố ý bỏ sort theo sequence, quan sát test fail.
7. Thêm test cho sequence gap và duplicate sequence.

### 36.4. Bài 4 — Oracle độc lập

Viết một reference interpreter **không gọi lại `parallel`**.

- Nhận list command.
- Group by entity.
- Sort theo sequence.
- Validate event IDs.
- Fold từng entity.
- Return map và total.

So nó với implementation dùng `ConcurrentHashMap.merge` nếu command chỉ chứa `ADD`. Giải thích tại sao implementation ấy không dùng nguyên xi cho `SET` xen kẽ.

### 36.5. Bài 5 — Floating-point nondeterminism

Dữ liệu:

```text
[1e16, -1e16, 1.0]
```

1. Tính theo hai kiểu grouping.
2. So bằng `==` và theo raw bits.
3. Thiết kế fixed chunk reduction.
4. Đổi số worker nhưng giữ chunk boundaries.
5. Chọn tolerance phù hợp nếu không cần bitwise equality.
6. Nêu giới hạn của Kahan/pairwise với yêu cầu tái lập.

### 36.6. Bài 6 — Lost update và cross-field invariant

Một snapshot có:

```text
enrolledCount
finishedCount
```

Bất biến:

```text
0 <= finishedCount <= enrolledCount
```

Hai worker tăng hai field riêng rẽ qua `AtomicInteger`.

1. Khi nào reader có thể thấy `finished>enrolled`?
2. Vì sao mỗi increment atomic chưa đủ?
3. Thiết kế `AtomicReference<Snapshot>` với một CAS.
4. Test reader chạy đồng thời assert bất biến từ **một handle**.
5. Nếu snapshot chứa arrays, cần làm gì với alias?

### 36.7. Bài 7 — ECS update theo tick

Một ECS gồm Position/Velocity:

1. Tách compute phase và publish phase.
2. Thiết kế barrier.
3. Đảm bảo không update Position đang được render.
4. Thêm swap-remove, kiểm tra ID-to-slot.
5. Chạy cùng input với nhiều worker và kiểm tra deterministic replay.
6. Nếu kết quả `double` đổi bitwise, xác định có phải do reduction order hay data race.

### 36.8. Bài 8 — Deadlock với hai khóa

Hai thread cần lock course 10 và 20:

```text
T1: lock(10) rồi lock(20)
T2: lock(20) rồi lock(10)
```

1. Lập một lịch gây deadlock.
2. Chọn lock order theo ascending ID.
3. Thêm timeout ở test.
4. Khi timeout, thu thread dump/lock diagnostics.
5. Giải thích tại sao timeout chưa đủ chứng minh deadlock.

### 36.9. Bài 9 — Retry và duplicate

Một queue gửi lại event E101 vì mất ACK sau commit.

1. Test event chỉ xử lý một lần.
2. Test retry cùng event ID/payload.
3. Test cùng ID nhưng payload khác.
4. Test consumer crash sau commit trước ACK.
5. Thiết kế receipt table cùng transaction.
6. Giải thích vì sao dedup Set trong RAM chưa đủ.

### 36.10. Bài 10 — Database isolation

Hai transaction tranh chỗ cuối của khóa học.

1. Viết lịch đọc `enrolled=capacity-1` cho cả hai.
2. Chọn lock/transaction isolation phù hợp.
3. Test cả trường hợp một transaction bị rollback.
4. Test unique constraint và request retry.
5. Thử `SERIALIZABLE` với bounded retry.
6. Đo tỷ lệ conflict/latency, không chỉ final count.

### 36.11. Bài 11 — Fault injection tại các boundary

Pipeline:

```text
DB transaction -> outbox -> broker -> projector
```

Cài fault tại:

- Trước DB commit.
- Sau DB commit, trước publish.
- Sau publish, trước ACK.
- Sau projector apply, trước checkpoint.

Với mỗi fault, viết expected state của DB, outbox, broker và projection. Test idempotency và contiguous checkpoint.

### 36.12. Bài 12 — Thiết kế CI matrix

Giả sử nhóm có:

```text
PR CI budget: 5 phút
Nightly budget: 2 giờ
Release gate: có database staging
```

Hãy chọn:

- Controlled lost-update tests.
- Oracle/property tests.
- SoA/ECS invariants.
- JCStress/Lincheck scenarios.
- DB transaction/fault injection.
- Load benchmark.
- Soak tests.

Nêu cách lưu seed, input, JDK, schedule diagnostics và khi nào đánh dấu một lỗi là flaky mà chưa rõ nguyên nhân.

### 36.13. Bài 13 — Xây một phép kiểm định cho output

Một API trả:

```json
{
  "records": [
    {"entityId": 202, "balance": 8},
    {"entityId": 101, "balance": 2}
  ],
  "total": 10
}
```

1. Nếu contract chỉ yêu cầu set records, so thế nào?
2. Nếu contract yêu cầu sort theo entity ID, assertion nào thêm vào?
3. Nếu cần byte-exact JSON, còn phải chuẩn hóa gì?
4. Nếu mỗi balance là `double`, nên chọn tolerance hay bits?
5. Hash output có tự chứng minh equality không?

## 37. Câu hỏi tự kiểm tra

1. Vì sao concurrency test pass một lần không chứng minh thread safety?
2. Data-race freedom và determinism khác nhau ra sao?
3. Vì sao một cấu trúc thread-safe có thể vẫn trả event order nondeterministic?
4. Lost update có thể xảy ra khi dùng `AtomicInteger.get()` rồi `set()` không?
5. `incrementAndGet` giải quyết phần nào của lỗi?
6. Vì sao `volatile count++` chưa nguyên tử?
7. JMM `happens-before` liên quan visibility thế nào?
8. Latch khác `Thread.sleep` trong việc ép lịch ra sao?
9. Vì sao mọi `await`/`Future.get` nên có giới hạn thời gian trong CI?
10. `Future.get` giúp lộ lỗi trong worker như thế nào?
11. Tại sao seed của input generator không cố định scheduling?
12. Oracle tuần tự nên độc lập với implementation concurrent ở điểm nào?
13. Khi nào phép xáo input được phép không đổi kết quả?
14. Vì sao `SET` và `ADD` thường không giao hoán?
15. Sequence gap và duplicate cần policy nào?
16. Có thể dùng worker finish order làm business order không?
17. `ConcurrentHashMap.merge` đảm bảo điều gì và không đảm bảo gì?
18. Vì sao cùng final sum chưa chắc cùng history/side effects?
19. Tại sao `HashMap` iteration không đủ cho canonical output?
20. Khi nào cần bitwise floating-point equality?
21. Vì sao cộng `double` có thể đổi kết quả khi chia batch?
22. Fixed chunk reduction cần cố định những gì?
23. Kahan summation có tự bảo đảm bitwise reproducibility không?
24. Vì sao phép cộng `long` có thể cần `Math.addExact`?
25. Linearizability kiểm tra điều gì ngoài final state?
26. JCStress khác JMH ở mục tiêu nào?
27. Lincheck phù hợp với loại đối tượng nào?
28. Deadlock khác starvation và livelock thế nào?
29. Vì sao timeout chưa tự chứng minh deadlock?
30. `shutdownNow` có luôn giết task không?
31. Khi một task batch lỗi, trạng thái dở được phép công bố không?
32. Snapshot có `Map<Long,int[]>` đã immutable sâu chưa?
33. SoA cần invariant nào để giữ đúng ID-to-slot?
34. ECS swap-remove làm cached slot mất hiệu lực thế nào?
35. Cần fault injection ở ranh giới DB/outbox/queue nào?
36. Tại sao một projection checkpoint chỉ báo offset cao nhất có thể sai?
37. Nếu test output giống nhưng duplicate email, có pass correctness không?
38. Những metadata nào cần giữ để tái hiện một failure?
39. Vì sao benchmark nhanh không chứng minh chương trình an toàn?
40. Mức determinism nào phù hợp nhất với workload DOP của bạn?

## 38. Tổng kết

**Kiểm thử xử lý đồng thời và tính xác định của kết quả** đòi phân biệt rõ **chạy không lỗi**, **không có data race**, **giữ invariant**, **có tiến triển** và **trả kết quả theo hợp đồng tái lập**. Không thể chứng minh thread safety chỉ bằng cách chạy lặp; cần tạo những interleavings có chủ đích, xây oracle độc lập, kiểm tra cả trạng thái cuối và lịch sử tác động, đồng thời đo lường các tình huống timeout/retry.

Một chương trình Java 17 có thể minh họa hai vế: **ép mất cập nhật** bằng hai thread cùng đọc trước khi ghi, và **kiểm chứng xử lý nhiều entity song song** bằng cách group/sort/validate sequence, so với oracle tuần tự qua nhiều seed và số worker. Với floating-point, xác định chính xác cần **chính sách reduction order hoặc tolerance**, không chỉ “không data race”. Với snapshot, SoA và ECS, phải giữ **ownership, ID alignment, version và phase boundary**; tối ưu cache, batch hay SIMD không tự bảo đảm correctness.

Theo tinh thần **Data Oriented Programming**, viết hợp đồng dữ liệu và các biến đổi trước; đặt quyền sở hữu mutation, invariant và thứ tự cần thiết vào thiết kế; rồi dùng controlled scheduling, property-based tests, stress/JCStress/Lincheck, fault injection và benchmark ở các tầng thích hợp. **Một pipeline song song tốt không chỉ xử lý nhanh hơn mà còn cho biết kết quả nào phải giống nhau, sai khác nào được phép và bằng chứng kiểm thử nào giúp tin được điều đó.**
