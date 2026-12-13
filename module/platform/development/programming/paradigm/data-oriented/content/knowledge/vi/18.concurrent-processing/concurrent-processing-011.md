# Tính xác định khi thứ tự cập nhật hoặc phép tổng hợp thay đổi

Một engine xử lý các sự kiện của hàng triệu entity, một dịch vụ học tập cập nhật tiến độ từ nhiều worker, hoặc một pipeline thống kê cộng hàng nghìn kết quả theo từng lô. Chạy tuần tự, cùng đầu vào thường cho cùng kết quả. Nhưng khi **sắp xếp lại dữ liệu, chia batch, chạy song song hoặc nhận kết quả theo thứ tự worker hoàn thành**, thứ tự áp dụng các thay đổi có thể khác đi.

Đôi khi điều này **làm sai nghiệp vụ**: lệnh “đặt tiến độ bằng 40” và “cộng thêm 5” không thể hoán đổi tùy ý. Đôi khi kết quả chỉ **khác vài bit** do phép cộng số thực không có tính kết hợp. Và đôi khi chương trình gặp **data race**, có thể làm mất cập nhật hoặc đọc một trạng thái chưa nhất quán. Những hiện tượng đó cần được chẩn đoán và xử lý bằng các cơ chế khác nhau.

Trong **Data Oriented Programming (DOP)**, ta bắt đầu từ hợp đồng của dữ liệu và phép biến đổi: **một entity có ID gì, ai sở hữu trạng thái mutable, các thao tác có thể hoán đổi không, thứ tự nào mang ý nghĩa nghiệp vụ và thế nào được gọi là kết quả xác định**. Sau đó mới lựa chọn SoA, ECS, nhóm theo khóa, batch, SIMD và cơ chế song song phù hợp.

Bài thuộc chương **Xử lý đồng thời**, tập trung vào tính xác định (*determinism*) khi **thứ tự cập nhật hoặc phép tổng hợp thay đổi**. Ví dụ Java 17 minh họa cách nhóm command theo entity, sắp theo sequence nghiệp vụ, xử lý các entity song song nhưng áp dụng command cho từng entity theo một thứ tự cố định.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tính xác định của kết quả**, **an toàn luồng**, **không có data race** và **tính tái lập từng bit**.
2. Nêu ví dụ lệnh cập nhật **không giao hoán**, phép toán **giao hoán nhưng không lũy đẳng**, và phép tổng hợp số thực **không kết hợp**.
3. Nhận diện khi nào một phép reorder là hợp lệ và khi nào cần giữ thứ tự theo entity/partition.
4. Thiết kế thứ tự xác định bằng ID, sequence/version và ranh giới epoch hoặc batch.
5. Tách phần xử lý thuần của từng nhóm khỏi ranh giới ghi trạng thái có thẩm quyền.
6. Dùng các mẫu **single-writer, partition by key, immutable snapshot, deterministic reduce** để giảm sự phụ thuộc vào scheduler.
7. Viết chương trình Java 17 cho kết quả giống nhau khi đảo input, thay số worker hoặc thay thứ tự hoàn tất tác vụ.
8. Phân tích lý do `ConcurrentHashMap` hay `AtomicLong` không tự bảo đảm **ngữ nghĩa cập nhật đúng thứ tự**.
9. Đặt hợp đồng sai số và cây reduction cố định cho tổng floating-point.
10. Xây test với nhiều permutation, số luồng, lịch chạy và lỗi tranh chấp.

## 2. “Xác định” có nhiều mức khác nhau

Có ít nhất bốn thuộc tính cần phân biệt:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Race-free / thread-safe** | Có truy cập chia sẻ không an toàn, mất update hay thấy state dở không? | Hai luồng cộng một counter dùng `AtomicLong` |
| **Deterministic semantics** | Cùng input logic, kết quả nghiệp vụ cuối có như nhau không? | Command có sequence được áp dụng đúng thứ tự |
| **Reproducible execution** | Với cùng input/config, các lần chạy có tạo cùng output không? | Reduce partial theo cây cố định |
| **Bitwise reproducibility** | Các bit biểu diễn số thực/output có giống tuyệt đối không? | Checksum snapshot sau cùng thuật toán |

Một hệ có thể **race-free nhưng không deterministic**. Ví dụ hai worker cùng ghi `set(40)` và `set(80)` vào một biến atomic: mỗi lần ghi riêng lẻ đều an toàn, nhưng giá trị cuối phụ thuộc worker nào ghi sau.

Một hệ có thể deterministic về ý nghĩa nhưng **không bitwise identical**, chẳng hạn tổng các số thực cho sai số nằm trong một tolerance đã quy định.

Và một phép xử lý có thể mang tính xác định nếu luôn chạy trên **một input order cụ thể**, nhưng trở nên không xác định khi order đầu vào đến từ queue hoặc database mà không có cam kết thứ tự.

### 2.1. Định nghĩa ở cấp ứng dụng

Có thể phát biểu:

> Với cùng tập command hợp lệ, cùng khóa thứ tự nghiệp vụ, cùng trạng thái ban đầu và cùng contract số học, việc thay đổi lịch chạy của worker không làm thay đổi trạng thái quan sát được theo ID.

Mệnh đề cần nói rõ:

- “Cùng input” là **cùng tập** hay **cùng dãy có thứ tự**?
- Trạng thái đầu bao gồm version/snapshot nào?
- Có side effect nào ngoài state đang xét không?
- Kết quả cần bằng hoàn toàn hay gần đúng?
- Lịch chạy nào được phép thay đổi?

Không có các giả định này, câu “song song nhưng vẫn deterministic” là quá mơ hồ để kiểm thử.

## 3. Ba nguyên nhân khiến kết quả thay đổi

### 3.1. Truy cập chia sẻ không có đồng bộ

Ví dụ:

```java
long counter = 0;

// Hai luồng cùng thực hiện:
counter++;
```

`counter++` là thao tác đọc, tính, ghi; nó không trở thành atomic chỉ vì nằm trên một dòng. Hai luồng có thể cùng đọc giá trị cũ rồi ghi lại cùng giá trị mới, gây **lost update**. Trong Java, nếu không có quan hệ đồng bộ hợp lệ còn có vấn đề visibility và data race.

Khắc phục bằng `AtomicLong`, lock hoặc thiết kế ownership/partition phù hợp.

**Nhưng sửa race chưa tự đảm bảo thứ tự nghiệp vụ.**

### 3.2. Thao tác hợp lệ riêng lẻ nhưng không giao hoán

Giả sử tiến độ ban đầu là `10`:

```text
A: SET progress = 40
B: ADD progress += 5
```

Nếu A rồi B:

```text
10 -> 40 -> 45
```

Nếu B rồi A:

```text
10 -> 15 -> 40
```

Cả hai worker có thể dùng lock đúng cách; hệ vẫn cho kết quả **40 hoặc 45** nếu không xác định thứ tự A/B.

**Lock bảo đảm tương hỗ loại trừ; không tự định nghĩa sự kiện nào phải đi trước.**

### 3.3. Phép toán toán học tương đương nhưng floating-point khác

Với `double`:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

System.out.println((a + b) + c); // 1.0
System.out.println(a + (b + c)); // 0.0
```

Đổi cây các phép cộng làm thay đổi vị trí làm tròn. Đây **không phải data race** và không nhất thiết là lỗi ngữ nghĩa nếu contract cho phép sai số.

Ba loại vấn đề cần được phân loại đúng: **race**, **thứ tự nghiệp vụ**, **thứ tự số học**.

## 4. Giao hoán, kết hợp và lũy đẳng

Ba tính chất đại số rất hữu ích khi thiết kế cập nhật đồng thời.

### 4.1. Giao hoán (commutativity)

Hai phép biến đổi `f` và `g` giao hoán nếu:

\[
f(g(s))=g(f(s))
\]

cho mọi trạng thái `s` thuộc miền mà hợp đồng cho phép.

Ví dụ hai phép tăng một counter số nguyên có thể giao hoán **nếu không có overflow, side effect khác hoặc ràng buộc thứ tự**:

```text
ADD +3 rồi ADD +5 = ADD +5 rồi ADD +3
```

Ngược lại:

```text
SET 40 rồi ADD 5  !=  ADD 5 rồi SET 40
```

Lưu ý: giao hoán là tính chất của **hai thao tác trên trạng thái có hợp đồng cụ thể**, không phải chỉ của hai từ khóa SQL/Java.

### 4.2. Kết hợp (associativity)

Phép gộp `⊕` có tính kết hợp nếu:

\[
(a\oplus b)\oplus c=a\oplus(b\oplus c)
\]

Tổng số nguyên trong một miền không overflow có tính kết hợp. Phép cộng `double` **không có tính kết hợp bitwise**.

Nếu phép gộp vừa kết hợp vừa giao hoán, ta có thể dễ dàng chia dữ liệu thành các lô và gộp theo thứ tự khác **ở cấp toán học**, với điều kiện vẫn xử lý mọi phần tử đúng một lần.

### 4.3. Lũy đẳng (idempotency)

Phép biến đổi `f` lũy đẳng nếu:

\[
f(f(s))=f(s)
\]

`SET flag=true` có thể lũy đẳng về giá trị của flag; `ADD +1` không lũy đẳng.

Tính lũy đẳng giải quyết **gửi lặp một hành động**, không tự giải quyết **thứ tự giữa hai hành động khác nhau**.

### 4.4. Bảng phân tích các thao tác

| Thao tác / phép tổng hợp | Giao hoán? | Kết hợp? | Lũy đẳng? | Điều kiện |
| --- | --- | --- | --- | --- |
| Cộng số nguyên toán học | Có | Có | Không | Không có overflow/side effect |
| `Math.addExact(long,long)` làm accumulator | Kết quả tổng hợp khi hợp lệ có thể đổi nhóm | Có về giá trị toán học nếu mọi intermediate hợp lệ | Không | Đổi nhóm có thể làm phát sinh overflow trung gian khác |
| Cộng `double` | Không bảo đảm kết hợp | Không bảo đảm | Không | Làm tròn, NaN/Infinity |
| `max` hai số thứ tự đầy đủ | Có | Có | Có | Phải định nghĩa NaN/tie và thứ tự |
| Gán `SET x=v` | Hai giá trị khác nhau không giao hoán | Không áp dụng như phép gộp | Có với cùng `v` về state | Có thể có side effect khác |
| Gộp `Set<Id>` bằng union | Có | Có | Có | Set semantics và định danh ổn định |
| Nối chuỗi theo thứ tự | Không | Có | Không | Thứ tự đầu vào có ý nghĩa |

Một số thuật toán có thể dùng **monoid**: phép gộp kết hợp và có phần tử đơn vị. Nếu thêm tính giao hoán, các partial có thể gộp tự do hơn. Nhưng **bất biến nghiệp vụ** như giới hạn số dư hoặc thứ tự sự kiện vẫn có thể hạn chế việc áp dụng đồng thời.

## 5. “Cùng tập event” chưa đủ để biết thứ tự đúng

Giả sử cùng một entity nhận:

```text
E101 (seq=1): SET score = 10
E102 (seq=2): ADD score += 5
E103 (seq=3): SET score = 7
```

Thứ tự nghiệp vụ đã định:

```text
seq 1 -> seq 2 -> seq 3
score = 7
```

Nếu worker nhận E103 trước, rồi E101, rồi E102 và áp dụng theo arrival:

```text
score = 10 -> 15
```

Kết quả sai so với thứ tự nguồn, dù mỗi event có ID riêng, không bị mất hoặc xử lý trùng.

**Cần phân biệt:**

- **Arrival order:** thứ tự item đến một worker.
- **Processing order:** thứ tự item được thực thi.
- **Commit order:** thứ tự các thay đổi được xác nhận.
- **Business order:** thứ tự được hợp đồng nghiệp vụ yêu cầu.

Không được mặc định arrival order là business order. Queue có partition, retry, network, parallel processing hoặc backpressure có thể thay đổi thứ tự quan sát.

### 5.1. Khóa thứ tự ổn định

Một contract có thể dùng:

```text
entityId
sequence (được nguồn có thẩm quyền cấp)
eventId (định danh sự kiện)
operation
payload
```

`sequence` của cùng entity thể hiện thứ tự nghiệp vụ. `eventId` phục vụ trace/dedup. **Không dùng UUID ngẫu nhiên để thay thế sequence có ý nghĩa nghiệp vụ** chỉ vì UUID tạo được thứ tự từ điển.

Nếu hai event có cùng `(entityId, sequence)` mà payload khác nhau, phải định nghĩa **conflict**. Không tự quyết một thứ tự bằng cách so chuỗi eventId trừ khi hợp đồng nguồn cho phép quy tắc phân xử ấy.

## 6. Xác định ranh giới: mỗi entity, mỗi partition hay toàn hệ?

Không phải mọi thao tác cần một **total order toàn hệ**.

Ví dụ:

```text
Entity 101: commands A1 -> A2 -> A3
Entity 202: commands B1 -> B2
```

Nếu hai entity không cùng đọc/ghi một tài nguyên có ảnh hưởng kết quả, có thể:

- Giữ `A1,A2,A3` theo đúng sequence cho entity 101.
- Giữ `B1,B2` theo đúng sequence cho entity 202.
- Xử lý **hai entity song song**.
- Gộp kết quả theo entity ID để có output ổn định.

Đây là **per-key ordering**. Nó có thể hiệu quả hơn ép tất cả event của mọi entity vào một hàng đợi đơn.

### 6.1. Khi nào không thể tách key độc lập?

Ví dụ chuyển 10 điểm từ entity A sang B:

```text
A -= 10
B += 10
```

Nếu xử lý hai cập nhật như hai entity hoàn toàn độc lập, reader có thể thấy tổng điểm toàn hệ tạm thời giảm hoặc tăng, và crash có thể để lại một phía đã commit.

Cần:

- Transaction hoặc cơ chế atomic phù hợp cho nhiều entity.
- Một owner chung cho aggregate liên quan.
- Saga/compensating logic khi chấp nhận consistency phân tán.
- Bản ghi transfer có ID, trạng thái và giao thức đối soát.

**Partition theo key chỉ an toàn khi ràng buộc dữ liệu không vượt qua ranh giới partition, hoặc đã có cơ chế quản lý quan hệ xuyên partition.**

## 7. Race-free chưa phải deterministic: Java Memory Model

Một biến được cập nhật bằng `AtomicInteger`:

```java
AtomicInteger value = new AtomicInteger(0);

// Hai thread khác nhau:
value.set(40);
value.set(80);
```

Cả hai thao tác đều atomic và có semantics visibility được định nghĩa, nhưng giá trị cuối có thể là 40 hoặc 80 nếu không có thứ tự nguồn bắt buộc.

Với `AtomicInteger.incrementAndGet()`, tất cả lần tăng hợp lệ có thể được ghi nhận chính xác theo count, nhưng nếu giữa các lần tăng có `set`, điều kiện nghiệp vụ lại cần sắp thứ tự rõ.

### 7.1. `volatile` bảo đảm gì?

Một field `volatile` có thể tạo quan hệ nhìn thấy/ordering theo Java Memory Model. Nhưng:

```java
volatile int total;
total++;
```

không biến thao tác read-modify-write thành atomic. Hai luồng vẫn có thể mất cập nhật.

**Visibility, atomicity và business ordering là ba vấn đề khác nhau.**

### 7.2. `synchronized` bảo vệ vùng tới hạn

```java
synchronized (lock) {
    total += delta;
}
```

Khi mọi luồng dùng **cùng một lock** và cùng tuân thủ ownership, vùng cập nhật được bảo vệ khỏi interleaving sai ở mức state. Tuy nhiên, luồng nào giành lock trước vẫn có thể thay đổi giữa các lần chạy.

Muốn kết quả không phụ thuộc lịch lấy lock, cần thao tác giao hoán phù hợp hoặc **sequence/ordering** được thực thi tại ranh giới áp dụng.

### 7.3. `ConcurrentHashMap` không làm phép biến đổi có thứ tự

`ConcurrentHashMap.compute(key, ...)` hỗ trợ cập nhật theo key dưới một cơ chế đồng thời phù hợp. Nhưng hai phép `SET` vào cùng key vẫn có kết quả phụ thuộc thứ tự áp dụng nếu không có rule thứ tự logic.

Một chiến lược là lưu **version** cùng payload và chỉ giữ update có version cao hơn, nhưng **last-version-wins** là một quy tắc nghiệp vụ cụ thể, không thay thế việc phải chạy tuần tự tất cả command khi intermediate state hoặc side effect có ý nghĩa.

## 8. Ba kiến trúc tổ chức cập nhật

### 8.1. Single writer và immutable input

Một owner nhận command dưới dạng giá trị bất biến:

```text
Immutable commands
       |
       v
Validate + order
       |
       v
Single writer state
       |
       v
Publish snapshot
```

Ưu điểm: mutation có nơi sở hữu rõ, dễ bảo đảm thứ tự. Đánh đổi: một owner có thể thành bottleneck nếu throughput cao.

### 8.2. Partition by key

```text
Hash(entityId) -> partition 0 -> writer 0
               -> partition 1 -> writer 1
               -> partition 2 -> writer 2
```

Mỗi partition có writer/queue riêng và giữ thứ tự per-key. Lợi ích: nhiều key độc lập có thể song song. Rủi ro: key nóng, rebalancing, crash/restart, event đến lệch thứ tự và giao dịch xuyên partition.

### 8.3. Immutable snapshot + deterministic fold

```text
Snapshot version N
       +
Immutable command batch
       |
       v
Group by entityId
Sort by authoritative sequence
Fold each group in isolation
       |
       v
Merge results in deterministic key order
       |
       v
Validate + publish Snapshot N+1
```

Đây là mẫu thích hợp khi đầu vào có thể gom theo batch và các nhóm độc lập. Khi cần latency từng event rất thấp, có thể dùng một event loop/actor theo key thay vì đợi full batch.

## 9. Mẫu map–group–sort–fold–merge

Các bước:

1. **Map/validate:** biến raw input thành `Command` bất biến, kiểm tra schema và ID.
2. **Dedup:** nhận diện cùng event ID theo hợp đồng, tránh áp dụng lại.
3. **Group:** gom theo entity/partition key.
4. **Sort:** sắp mỗi nhóm theo sequence nghiệp vụ được nguồn cấp.
5. **Fold:** chạy lệnh của **một entity tuần tự**, chỉ cập nhật state cục bộ.
6. **Parallelize:** giao các entity độc lập cho các worker khác nhau.
7. **Merge:** hợp nhất kết quả theo ID trong cấu trúc có thứ tự ổn định.
8. **Validate:** kiểm tra các invariant trước khi công bố.
9. **Publish:** ghi/đổi snapshot theo giao thức transaction hoặc ownership.

Không được suy ra an toàn song song chỉ vì map–group được viết bằng Stream API. Bằng chứng quan trọng là các **read set và write set của hai nhóm không xung đột**, hoặc xung đột được xử lý bằng giao thức nhất quán.

### 9.1. Một bảng quan hệ phụ thuộc

| Hai thao tác | Có thể đổi thứ tự? | Lý do |
| --- | --- | --- |
| Cập nhật độc lập entity A và B | Thường có | Không đụng dữ liệu chung theo giả định |
| `ADD +2` và `ADD +3` trên một counter nguyên không overflow | Có thể | Giao hoán về tổng cuối |
| `SET 40` và `ADD 3` trên cùng entity | Không | Kết quả khác |
| `SET version=5` và `SET version=6` | Phải có rule | Version hoặc business sequence quyết định |
| Hai lần ghi vào cùng bảng audit theo thứ tự | Không nhất thiết | Thứ tự audit có thể mang ý nghĩa |
| Hai phép gộp `double` | Không bảo đảm bitwise | Làm tròn |
| Thêm thành viên vào set | Có thể | Set union giao hoán và lũy đẳng |

**Cẩn thận với side effect**: hai phép `ADD` có thể giao hoán về tổng nhưng không tương đương nếu sau từng lần cộng hệ gửi email hoặc kích hoạt threshold.

## 10. Java 17 hoàn chỉnh: xác định theo entity, song song giữa entity

Chương trình sau mô phỏng các command:

```text
Command:
  eventId
  entityId
  sequence
  operation = SET hoặc ADD
  value
```

`sequence` thuộc thứ tự nghiệp vụ của **mỗi entity** và phải duy nhất trong batch cho entity ấy. Hai entity không chia sẻ trạng thái khi fold. `SET` và `ADD` là hai thao tác **không giao hoán nói chung** nên phải giữ sequence.

Chương trình cung cấp:

- `validateAndSort`: kiểm tra ID, trùng event ID và trùng `(entityId,sequence)`, rồi sort.
- `naiveFold`: áp dụng theo thứ tự input, để thấy kết quả có thể đổi khi đảo list.
- `deterministicSequential`: sắp theo entity và sequence trước khi fold.
- `deterministicParallel`: chạy từng entity trong các task, rồi hợp nhất theo entity ID.
- `Math.addExact`: phát hiện overflow `long` thay vì wrap lặng lẽ.
- `main`: đảo và shuffle input với nhiều seed, so kết quả với các worker count khác nhau.

**Giả định:** đây là một **batch đầy đủ** có sequence rõ; các entity không tương tác. Chương trình không đọc/ghi database, không quản lý nguồn sự kiện đến thiếu sequence, không tự cung cấp exactly-once hoặc atomic publish xuyên hệ thống. Các giới hạn ấy sẽ được bàn ở phần sau.

Lưu thành `DeterministicConcurrentProcessingDemo.java`, chạy trên Java 17:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class DeterministicConcurrentProcessingDemo {
    private DeterministicConcurrentProcessingDemo() {}

    public enum Operation {
        SET,
        ADD
    }

    public record Command(
            long eventId,
            long entityId,
            long sequence,
            Operation operation,
            long value
    ) {
        public Command {
            if (eventId <= 0 || entityId <= 0 || sequence <= 0) {
                throw new IllegalArgumentException(
                        "ID và sequence phải dương"
                );
            }
            if (operation == null) {
                throw new IllegalArgumentException(
                        "operation không được null"
                );
            }
        }
    }

    public record EntitySequence(
            long entityId, long sequence
    ) {}

    public record EntityResult(
            long entityId, long value
    ) {}

    private static final Comparator<Command> ORDER =
            Comparator.comparingLong(Command::entityId)
                    .thenComparingLong(Command::sequence);

    public static List<Command> validateAndSort(
            List<Command> input
    ) {
        if (input == null) {
            throw new IllegalArgumentException("input null");
        }

        Set<Long> seenEvents = new HashSet<>();
        Set<EntitySequence> seenSequences = new HashSet<>();
        List<Command> sorted = new ArrayList<>(input.size());

        for (Command command : input) {
            if (command == null) {
                throw new IllegalArgumentException("command null");
            }
            if (!seenEvents.add(command.eventId())) {
                throw new IllegalArgumentException(
                        "Trùng event ID: " + command.eventId()
                );
            }

            EntitySequence key = new EntitySequence(
                    command.entityId(), command.sequence()
            );
            if (!seenSequences.add(key)) {
                throw new IllegalArgumentException(
                        "Trùng sequence trong entity: " + key
                );
            }
            sorted.add(command);
        }

        sorted.sort(ORDER);
        return List.copyOf(sorted);
    }

    // Minh họa sai: áp dụng theo arrival/input order.
    public static Map<Long, Long> naiveFold(
            List<Command> input
    ) {
        Map<Long, Long> state = new TreeMap<>();

        for (Command c : input) {
            long previous = state.getOrDefault(c.entityId(), 0L);
            long next = switch (c.operation()) {
                case SET -> c.value();
                case ADD -> Math.addExact(previous, c.value());
            };
            state.put(c.entityId(), next);
        }
        return Map.copyOf(state);
    }

    private static long foldOneEntity(
            List<Command> sortedCommands
    ) {
        long value = 0L;

        for (Command c : sortedCommands) {
            value = switch (c.operation()) {
                case SET -> c.value();
                case ADD -> Math.addExact(value, c.value());
            };
        }
        return value;
    }

    private static TreeMap<Long, List<Command>> grouped(
            List<Command> sorted
    ) {
        TreeMap<Long, List<Command>> groups = new TreeMap<>();

        for (Command c : sorted) {
            groups.computeIfAbsent(
                    c.entityId(), ignored -> new ArrayList<>()
            ).add(c);
        }
        return groups;
    }

    // Baseline xác định: sort rồi xử lý từng entity.
    public static Map<Long, Long> deterministicSequential(
            List<Command> input
    ) {
        List<Command> sorted = validateAndSort(input);
        TreeMap<Long, Long> result = new TreeMap<>();

        for (Map.Entry<Long, List<Command>> entry
                : grouped(sorted).entrySet()) {
            result.put(
                    entry.getKey(),
                    foldOneEntity(entry.getValue())
            );
        }

        return Map.copyOf(result);
    }

    // Mỗi entity độc lập nên các group chạy song song.
    public static Map<Long, Long> deterministicParallel(
            List<Command> input,
            int workerCount
    ) throws InterruptedException, ExecutionException {
        if (workerCount <= 0) {
            throw new IllegalArgumentException(
                    "workerCount phải dương"
            );
        }

        List<Command> sorted = validateAndSort(input);
        TreeMap<Long, List<Command>> groups = grouped(sorted);

        ExecutorService pool =
                Executors.newFixedThreadPool(workerCount);

        try {
            List<Callable<EntityResult>> tasks = new ArrayList<>();

            for (Map.Entry<Long, List<Command>> entry
                    : groups.entrySet()) {
                long id = entry.getKey();
                List<Command> commands =
                        List.copyOf(entry.getValue());

                tasks.add(() -> new EntityResult(
                        id, foldOneEntity(commands)
                ));
            }

            // invokeAll trả các Future theo thứ tự task list,
            // không theo thứ tự worker hoàn thành.
            List<Future<EntityResult>> futures =
                    pool.invokeAll(tasks);

            TreeMap<Long, Long> result = new TreeMap<>();

            for (Future<EntityResult> future : futures) {
                EntityResult row = future.get();
                result.put(row.entityId(), row.value());
            }
            return Map.copyOf(result);
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Command> commands = List.of(
                new Command(11, 1001, 1, Operation.SET, 100),
                new Command(12, 1001, 2, Operation.ADD, 7),
                new Command(13, 1001, 3, Operation.ADD, -2),
                new Command(21, 2002, 1, Operation.SET, 20),
                new Command(22, 2002, 2, Operation.ADD, 5),
                new Command(31, 3003, 1, Operation.SET, 1)
        );

        Map<Long, Long> expected =
                deterministicSequential(commands);

        // Expected theo nghiệp vụ:
        // entity 1001 = 100 + 7 - 2 = 105
        // entity 2002 = 20 + 5 = 25
        // entity 3003 = 1

        if (!expected.equals(
                Map.of(1001L, 105L, 2002L, 25L, 3003L, 1L)
        )) {
            throw new AssertionError("Sai baseline");
        }

        List<Command> reversed = new ArrayList<>(commands);
        Collections.reverse(reversed);

        Map<Long, Long> naiveResult = naiveFold(reversed);
        if (naiveResult.equals(expected)) {
            throw new AssertionError(
                    "Naive fold phải cho thấy rủi ro reorder"
            );
        }

        for (int seed = 1; seed <= 8; seed++) {
            List<Command> shuffled =
                    new ArrayList<>(commands);
            Collections.shuffle(shuffled, new Random(seed));

            if (!deterministicSequential(shuffled)
                    .equals(expected)) {
                throw new AssertionError("Sort chưa xác định");
            }

            for (int workers : new int[] {1, 2, 4}) {
                Map<Long, Long> result =
                        deterministicParallel(
                                shuffled, workers
                        );

                if (!result.equals(expected)) {
                    throw new AssertionError(
                            "Kết quả thay đổi theo scheduler"
                    );
                }
            }
        }

        System.out.println(
                "Expected: " + new TreeMap<>(expected)
        );
        System.out.println(
                "Naive reversed: "
                        + new TreeMap<>(naiveResult)
        );
        System.out.println(
                "All ordered parallel checks passed"
        );
    }
}
```

### 10.1. Vì sao đoạn mã có tính xác định?

Đầu vào được sắp theo `entityId` và **sequence được nguồn cho trước**, không theo lúc worker nhận item. Mọi command cùng entity được xử lý bởi **một lời gọi `foldOneEntity` tuần tự**, không có hai worker cùng thay một state của entity.

Các task chỉ tạo `EntityResult` bất biến; không ghi vào map kết quả chung trong lúc tính. Caller gom `Future` rồi xây một `TreeMap` mới. Với batch và dữ liệu hợp lệ, việc thay `workerCount` hoặc shuffle input không đổi thứ tự lệnh bên trong entity.

### 10.2. Không phải do `invokeAll` tự làm mọi ứng dụng deterministic

`invokeAll` trả danh sách Future theo thứ tự task được cung cấp. Nhưng nếu mỗi task tự ghi vào một biến mutable chung, kết quả vẫn có thể phụ thuộc interleaving. Ở đây **task không chia sẻ state cần mutate**, nên ta không cần giả định thứ tự completion.

Khi dữ liệu gồm nhiều update cho **cùng entity**, code giữ chúng trong một task. Đừng phân chia ngẫu nhiên các command cùng entity cho nhiều task rồi nghĩ sắp `Future` sau cùng có thể sửa lại thứ tự những mutation đã xảy ra.

### 10.3. Những giới hạn chủ ý

- `Math.addExact` ném exception nếu phép cộng `long` tràn; nó không tự rollback database hay các side effect ngoài.
- Không có cơ chế nhận sequence bị thiếu hoặc xử lý gap trong một stream liên tục. Ở đây mỗi batch được giả định chứa các command hợp lệ cần áp dụng.
- Trùng `eventId` bị từ chối trong batch; một hệ retry phải có **durable dedup** qua các batch/restart nếu cần at-least-once delivery mà không tạo tác động trùng.
- Nếu nhiều entity có ràng buộc chung, việc tách theo entity không còn hoàn toàn độc lập.
- `Map.copyOf` không bảo đảm iteration order; nếu cần xuất kết quả theo thứ tự, dùng `new TreeMap<>(map)` hoặc một biểu diễn output có order contract.
- Ví dụ mới tính **một state mới** trong RAM; muốn publish nguyên tử cần transaction, single-owner swap hoặc immutable aggregate snapshot.

## 11. Vì sao sắp theo sequence không đủ cho streaming?

Trong batch đầy đủ, sort các command có thể xác lập thứ tự. Nhưng trong hệ streaming:

```text
Đến trước:  (entity=101, seq=7)
Đến sau:    (entity=101, seq=6)
```

Nếu áp dụng seq 7 ngay rồi mới thấy seq 6, việc sort một **batch đã qua** không thể đảo lại tác động đã commit.

Cần chính sách tùy nghiệp vụ:

1. **Chờ gap:** nếu đang ở seq 5, chỉ chấp nhận seq 6 tiếp theo; tạm buffer seq 7.
2. **Reject/reconcile:** nếu event quá cũ hoặc vượt cửa sổ chờ, trả trạng thái yêu cầu đối soát.
3. **Version-based replacement:** chỉ giữ giá trị từ version cao nhất nếu event là **bản ghi trạng thái đầy đủ** và last-version-wins phù hợp.
4. **Rebuild/replay:** lưu log bất biến để dựng lại state theo thứ tự chuẩn nếu cho phép.
5. **CRDT/commutative operation:** khi hợp đồng thực sự cho phép cập nhật không phụ thuộc thứ tự.

### 11.1. Trường hợp `SET` khác `ADD`

`SET x=100` ở version 7 là một **snapshot giá trị**, có thể áp dụng chính sách “version cao nhất thắng”.

`ADD +3` ở version 7 là một **delta**, không thể bỏ qua bản cũ chỉ vì đã thấy version 8: bỏ qua làm mất +3. Cần xử lý delta đúng một lần theo contract hoặc thiết kế dữ liệu dựa trên trạng thái/monotonic counter khác.

**Không áp dụng last-write-wins cho mọi loại command một cách máy móc.**

## 12. Version và thứ tự: một mẫu last-version-wins

Một mẫu phù hợp với giá trị **SET toàn phần** là:

```text
entityId -> (version, value)
```

Quy tắc:

```text
incoming.version > current.version
    -> nhận bản mới

incoming.version < current.version
    -> xem là stale

incoming.version == current.version
    -> phải kiểm tra cùng nội dung hoặc báo conflict
```

Khi nguồn bảo đảm **version duy nhất, tăng đơn điệu, không có xung đột payload ở cùng version**, việc giữ bản có version lớn nhất có thể cho kết quả không phụ thuộc arrival order.

### 12.1. Cập nhật theo key với `ConcurrentHashMap.compute`

Một sketch Java 17:

```java
record VersionedValue(long version, long value) {}

ConcurrentHashMap<Long, VersionedValue> state =
        new ConcurrentHashMap<>();

static void applyVersionedSet(
        ConcurrentHashMap<Long, VersionedValue> state,
        long entityId,
        VersionedValue incoming
) {
    state.compute(entityId, (id, current) -> {
        if (current == null) {
            return incoming;
        }
        if (incoming.version() > current.version()) {
            return incoming;
        }
        return current;
    });
}
```

Phải khai báo import phù hợp:

```java
import java.util.concurrent.ConcurrentHashMap;
```

Trong ví dụ này, `compute` giúp cập nhật bản theo key an toàn khỏi lost update trong cùng map. Nhưng nếu hai event **cùng version, khác value**, code trên giữ bản đến trước, nghĩa là kết quả có thể phụ thuộc lịch chạy; vì vậy **đầu vào có version trùng phải được xác thực hoặc phân xử từ trước**.

Ngoài ra, nếu cần phát hiện mọi conflict của version cũ sau khi bản mới đã thay thế, chỉ lưu `(version,value)` mới nhất không đủ bằng chứng: cần ledger/history hoặc hợp đồng nguồn bảo đảm không có xung đột.

### 12.2. Không có một chiến lược tốt cho cả mọi loại sự kiện

- **Status snapshot:** version cao nhất có thể là quy tắc đúng.
- **Counter delta:** cần cộng đúng một lần từng event; version cao nhất đơn thuần làm mất delta.
- **State machine:** phải kiểm tra các transition theo thứ tự.
- **Giao dịch nhiều entity:** phải có commit boundary xuyên các entity liên quan.
- **Thao tác external side effect:** cần dedup và đảm bảo publish/commit tương ứng.

Chọn chiến lược từ **ý nghĩa của dữ liệu**, không từ sự tiện lợi của API concurrent.

## 13. Idempotency và tính xác định khi retry

Một sự kiện có thể được gửi lại do timeout ngay sau khi server commit. Nếu command là `ADD +3`, retry cùng command lần nữa làm kết quả tăng thêm 3, dù thứ tự sequence không thay đổi.

**Idempotency** và **ordering** là hai hợp đồng độc lập:

- Ordering: *các event khác nhau* được áp dụng theo trình tự đúng.
- Idempotency: *cùng một event* bị phát lại không tạo tác động trùng.

Ví dụ:

```text
eventId=E1, entity=101, seq=6, delta=+3
```

Nếu E1 được commit rồi phản hồi mất, retry vẫn mang **eventId E1**. Backend có thể lưu receipt E1 và delta trong **cùng transaction**, phát hiện replay và không cộng lại.

Nếu receipt chỉ ở RAM hoặc không commit nguyên tử cùng state, restart có thể làm mất bằng chứng đã xử lý. Một ứng dụng cần bảo đảm bền phải dùng kho có transaction/constraint hoặc giao thức tương đương.

### 13.1. Trùng sequence và trùng event không hoàn toàn giống nhau

Có thể gặp:

```text
E1 (seq=6, delta=+3)
E1 (seq=6, delta=+3)   // retry cùng event
E2 (seq=6, delta=+8)   // conflict của nguồn
```

E1 lặp có thể là duplicate hợp lệ. E2 có event ID khác nhưng cùng sequence là **vi phạm uniqueness contract** hoặc cần quy tắc nguồn giải quyết. Không tự coi E2 là retry của E1.

## 14. Phép tổng hợp song song trên số nguyên

Nếu mọi item là một contribution cộng vào một aggregate:

```text
(contributionId, entityId, amount)
```

và có hợp đồng **mỗi contribution được tính đúng một lần**, tổng số nguyên toán học có thể được gộp theo các partition khác nhau.

Nhưng kiểu `long` có giới hạn. Ví dụ các intermediate có thể tràn dù tổng cuối nằm trong miền. Với `Math.addExact`, việc thay nhóm có thể làm một cách tính ném exception còn cách khác không ném:

```text
Long.MAX_VALUE + 1 + (-1)
```

Cộng trái sang phải, phép đầu overflow. Nếu cộng `1 + (-1)` trước, rồi cộng với `Long.MAX_VALUE`, kết quả cuối hợp lệ.

Nếu cần **tính xác định không phụ thuộc thứ tự** cho tổng số nguyên có dấu bất kỳ, một hướng là dùng accumulator rộng hơn như `BigInteger` trong giai đoạn tính tổng, rồi kiểm tra miền trước khi công bố kết quả:

```java
BigInteger total = BigInteger.ZERO;

for (long value : contributions) {
    total = total.add(BigInteger.valueOf(value));
}

if (total.compareTo(
        BigInteger.valueOf(Long.MAX_VALUE)
) > 0 || total.compareTo(
        BigInteger.valueOf(Long.MIN_VALUE)
) < 0) {
    throw new ArithmeticException("Tổng ngoài miền long");
}

long result = total.longValueExact();
```

Điều này đổi chi phí CPU/memory lấy khả năng cộng theo giá trị toán học chính xác hơn. Với các contribution **không âm** và tổng cuối nằm trong `long`, cũng có thể thiết kế kiểm tra overflow đơn giản, vì các partial sums không thể vượt tổng cuối.

## 15. Phép cộng floating-point: giao hoán/kết hợp bị giới hạn

Phép cộng `double` là nguồn khác biệt quan trọng trong các parallel reductions.

```java
double[] values = {1e16, -1e16, 1.0};

double left = (values[0] + values[1]) + values[2];
double right = values[0] + (values[1] + values[2]);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Không có data race. Hai chuỗi cộng đều dùng cùng ba phần tử. Nhưng **thứ tự làm tròn** khác nhau.

### 15.1. Chia batch thay đổi cây phép cộng

Nếu data có `n` phần tử, ta có thể:

```text
Batch 0 -> partialSum0
Batch 1 -> partialSum1
Batch 2 -> partialSum2
...
```

Sau đó gộp các partial theo:

```text
((partial0 + partial1) + partial2)
```

hoặc:

```text
(partial0 + (partial1 + partial2))
```

Kết quả có thể khác. Thay `batchSize`, số worker hay thứ tự completion có thể làm khác cây reduction.

### 15.2. `DoubleAdder` hay atomic addition giải quyết vấn đề gì?

Một accumulator kiểu `DoubleAdder` có thể cho throughput tốt trong trường hợp nhiều thread cập nhật cộng, nhưng cách phân vùng/gộp partials không mặc nhiên là một thứ tự cộng cố định. **Race-free không đồng nghĩa bitwise deterministic sum**.

Nếu yêu cầu một kết quả tái lập bitwise, cần kiểm soát chính xác thuật toán reduction; nếu yêu cầu chỉ gần đúng, cần tolerance và phân tích sai số phù hợp.

### 15.3. FMA và thứ tự nhân-cộng

Với dot product:

```java
sum += a[i] * b[i];
```

một implementation dùng:

```java
sum = Math.fma(a[i], b[i], sum);
```

có thể cho kết quả khác vì FMA gộp nhân và cộng với một bước làm tròn cuối. Trong Java 17, không được tự giả định compiler muốn đổi công thức theo mọi cách mà không tôn trọng semantics; sự khác biệt phải được truy về **thuật toán và API thực sự được dùng**.

## 16. Deterministic floating-point reduction theo block cố định

Một cách thiết kế kết quả lặp lại trên **cùng môi trường/thư viện/đầu vào** là:

1. Chia input thành những block theo **index cố định**, không theo thứ tự worker lấy việc.
2. Mỗi block tính partial sum theo thứ tự **được định nghĩa chính xác**.
3. Ghi partial vào `partials[blockIndex]`, không cộng vào một accumulator shared theo completion order.
4. Hợp nhất `partials` bằng một cây reduction cố định.
5. Kiểm chứng kết quả khi đổi thread count, scheduling và số lần chạy.

Pseudocode:

```text
N = number of values
BLOCK_SIZE = 256
blockCount = ceil(N / BLOCK_SIZE)

parallel for blockIndex in [0, blockCount):
    from = blockIndex * BLOCK_SIZE
    to = min(from + BLOCK_SIZE, N)
    partials[blockIndex] = sequentialSum(
        values[from..to]
    )

total = fixedPairwiseReduce(partials)
```

Điểm quyết định là **`blockIndex` và cách gộp không phụ thuộc thứ tự worker hoàn thành**.

### 16.1. Một reducer cục bộ theo cây cố định

```java
static double pairwise(
        double[] values, int from, int to
) {
    int length = to - from;

    if (length == 0) return 0.0;
    if (length == 1) return values[from];

    int mid = from + length / 2;
    return pairwise(values, from, mid)
            + pairwise(values, mid, to);
}
```

Nếu cùng mảng `partials`, cùng cây và cùng semantics dấu phẩy động, kết quả sẽ có cơ sở tái lập tốt hơn so với reduce theo completion order. Nhưng khi đổi `BLOCK_SIZE`, thứ tự cộng **bên trong từng block** thay đổi và giá trị vẫn có thể khác.

Nếu yêu cầu tái lập bitwise **xuyên phần cứng, JVM, GPU hay phiên bản thư viện khác nhau**, cần quy định thêm xử lý NaN, signed zero, FMA, subnormal và các chi tiết của API thực thi. Một cây cố định là cần thiết trong nhiều chiến lược, nhưng **chưa đủ cho mọi môi trường**.

### 16.2. Phương án chính xác hơn

Tùy yêu cầu:

- **Pairwise summation** có thể giảm cận sai số ở nhiều dãy số.
- **Kahan/Neumaier compensated summation** lưu phần bù để giảm mất dữ liệu khi cộng.
- **Exact/superaccumulator** hoặc đại lượng integer/fixed-point khi phù hợp.
- **`BigDecimal`** khi dữ liệu mang ý nghĩa decimal chính xác.
- **Tolerance có cơ sở** khi số thực gần đúng là bản chất của bài toán.

Không có một phương án miễn phí: chính xác hơn có thể tốn nhiều CPU/RAM và hạn chế SIMD.

## 17. Kết quả xác định theo state khác thứ tự log xác định

Giả sử hai entity A/B độc lập, được xử lý song song:

```text
Worker 1 hoàn thành A
Worker 2 hoàn thành B
```

Nếu chỉ trạng thái cuối `Map<ID,Value>` quan trọng, thứ tự worker ghi **log** có thể khác mà trạng thái vẫn giống nhau.

Nhưng nếu log là một phần hợp đồng:

```text
Event A completed
Event B completed
```

và consumer dựa vào thứ tự log để phát thông báo, kết quả quan sát có thể khác nhau giữa các lần chạy.

Cần xác định **output nào thuộc kết quả có tính xác định**:

- Trạng thái cuối theo entity ID?
- Thứ tự record được publish?
- Thứ tự audit?
- Danh sách email/message?
- Version commit?
- Kết quả số thực từng bit?

Nếu cần log ổn định, hãy thu thập **record kết quả bất biến**, sắp theo key/sequence rồi publish có thứ tự, thay vì để các worker log side effect trực tiếp theo completion.

## 18. Snapshot/epoch: công bố kết quả của một pha đồng thời

Một kiểu tổ chức cho engine hoặc pipeline theo batch:

```text
Snapshot N: state read-only
          |
          v
Workers đọc snapshot N
          |
          v
Các worker tạo delta/result cục bộ
          |
          v
Validate + deterministic merge
          |
          v
Snapshot N+1
          |
          v
Atomic publish của một aggregate snapshot
```

Điều kiện:

1. Workers không mutate snapshot N trong khi những worker khác đang đọc.
2. Mỗi result có ID/key để đối soát và gộp đúng.
3. Merge tuân thủ quy tắc conflict/ordering.
4. Các invariant được kiểm tra trước khi publish.
5. Reader nhận toàn bộ phiên bản N hoặc N+1 theo một ranh giới có đồng bộ.

Trong Java, một `AtomicReference<Snapshot>` có thể công bố **một tham chiếu** đến aggregate bất biến. Nhưng nếu snapshot chứa mảng primitive mà writer tiếp tục sửa, snapshot **không còn bất biến**. Cần sao chép hoặc chuyển giao quyền sở hữu buffer đúng cách.

### 18.1. Double buffering

Một thiết kế có thể giữ:

```text
readBuffer  -> phiên bản N
writeBuffer -> nơi tính phiên bản N+1
```

Sau khi writer hoàn tất, đổi quyền sở hữu hai buffer. Tuy nhiên, không được tái sử dụng readBuffer cũ khi reader còn giữ tham chiếu. Cần protocol về epoch, pin/reference count hoặc barrier thích hợp.

**Đổi hai tham chiếu mảng riêng lẻ không tự tạo atomic publish của toàn aggregate.**

## 19. SoA, ECS và cached slot trong xử lý đồng thời

Một SoA store:

```text
ids[]  xs[]  ys[]  vxs[]  vys[]
```

có bất biến:

```text
Row(i) = (ids[i], xs[i], ys[i], vxs[i], vys[i])
```

Nếu một worker sort/swap-remove trong khi worker khác giữ slot cũ, slot đó có thể bắt đầu trỏ sang entity khác. Đây là **lỗi cấu trúc dữ liệu**, không phải sai số do phép cộng.

Cần:

- Không thay đổi layout trong pha worker đang dùng index.
- Hoặc dùng snapshot immutable ổn định.
- Hoặc dùng ID logic và tra lại index sau ranh giới thay đổi.
- Hoặc handle có generation/validation phù hợp.
- Khi đổi layout, sửa **mọi cột và map ID-to-index** cùng một hợp đồng.

### 19.1. ECS có thể xử lý các archetype song song không?

Có thể, **nếu** hệ bảo đảm:

- Workers chỉ ghi vào các cột/chunk không xung đột.
- Các system không có phụ thuộc thứ tự bị phá.
- Một entity chuyển archetype không làm worker khác dùng pointer/slot cũ.
- Shared resources dùng cơ chế tổng hợp/synchronization có contract rõ.
- Có barrier khi cần chuyển từ pha mô phỏng sang pha truy vấn/hiển thị.

Không thể chỉ dựa trên việc “hai system truy cập hai danh sách component” để kết luận chúng độc lập. Nếu chúng cùng sửa một aggregate, hàng đợi sự kiện hoặc đối tượng shared, phải phân tích read/write set.

### 19.2. False sharing khác data race

Hai thread có thể ghi hai biến/cột khác nhau, **không có data race**, nhưng dữ liệu nằm gần nhau trên cùng cache line có thể gây **false sharing** và giảm hiệu năng vì cache coherence.

False sharing là **vấn đề hiệu năng**, không nhất thiết thay đổi kết quả. Data race là vấn đề **đúng đắn/visibility**. Không nên lẫn nguyên nhân khi benchmark.

## 20. Event time, processing time và thứ tự trong stream

Một stream có:

```text
eventTime:     thời gian hành động xảy ra
arrivalTime:   thời gian server nhận
processTime:   thời gian worker xử lý
sequence:      thứ tự nguồn theo key (nếu có)
```

Bốn đại lượng có thể khác nhau.

Ví dụ:

```text
E1 eventTime=10:00:01, arrive=10:00:04
E2 eventTime=10:00:03, arrive=10:00:03
```

E2 đến trước E1 dù eventTime muộn hơn.

Nếu dashboard chỉ tính tổng `+1` theo event ID duy nhất, thứ tự có thể không quan trọng. Nếu cần tính **trạng thái cuối** từ các chuyển trạng thái liên tiếp, phải có một thứ tự nghiệp vụ đáng tin. Timestamp có thể không duy nhất, có clock skew và không tự thay thế sequence.

### 20.1. Watermark và late event

Trong stream processing, một **watermark** hoặc cửa sổ trễ có thể giúp quyết định lúc nào có đủ thông tin để công bố kết quả theo event time.

Nhưng watermark không chứng minh không bao giờ có late event. Cần chính sách:

- Late event bị bỏ và ghi nhận?
- Cập nhật lại cửa sổ đã công bố?
- Phát **correction/retraction**?
- Lưu log và rebuild?
- Chấp nhận kết quả không hoàn toàn xác định nếu nguồn liên tục thay đổi?

Một phép aggregate theo cửa sổ cần định nghĩa rõ cả **membership của event trong cửa sổ** và **cây reduction** nếu kết quả số thực cần tái lập bitwise.

## 21. Backpressure, scheduling và throughput

Một hệ có kết quả deterministic vẫn có thể chậm. Giữ per-entity ordering thường yêu cầu queue hoặc actor và có thể gây bottleneck khi một entity rất nóng.

Các mục tiêu cần cân bằng:

| Mục tiêu | Phương án | Đánh đổi |
| --- | --- | --- |
| Tính đúng thứ tự per-key | Serial executor/actor theo key | Hot key gây chờ |
| Song song nhiều key | Hash partition + workers | Rebalance, queue skew |
| Read nhất quán | Immutable snapshot/epoch | Copy/publish overhead |
| Reduce xác định | Fixed partition + merge tree | Ít tự do scheduling hơn |
| Độ chính xác cao | Compensated/exact accumulation | CPU, RAM |
| Throughput tối đa | Batching, SIMD, chunk processing | Rủi ro đổi cây số học/thứ tự |
| Khả năng retry | Durable log + dedup | Storage và transaction |

Một hệ bị quá tải (`arrivalRate > serviceRate` bền vững) sẽ tạo hàng đợi ngày càng dài nếu không có backpressure hoặc năng lực bổ sung. Việc giữ sequence không tự giải quyết memory pressure.

### 21.1. Batch size và determinism

Nếu batch size thay đổi từ 64 sang 256:

- Các command cùng entity vẫn có thể xử lý theo sequence **nếu** batching chỉ đổi nhóm vận chuyển.
- Nếu một batch làm unit-of-work và kết quả được reduce thành partial sums, cây phép toán có thể thay đổi.
- Nếu thứ tự đến bị dùng làm thứ tự áp dụng, việc chia batch khác có thể đổi kết quả.
- Nếu một event thuộc nhiều batch do retry, cần dedup.

Nên **tách transport batching khỏi semantic ordering**: batch là phương tiện tối ưu call, không phải nơi tự phát định nghĩa thứ tự nghiệp vụ.

## 22. Cách kiểm thử tính xác định

Một test chạy một lần có thể không bắt được nondeterminism. Cần kiểm chứng trên **nhiều hoán vị đầu vào, lịch chạy và số worker**.

### 22.1. Test tham chiếu tuần tự

Tạo baseline dễ hiểu:

```text
Validate input
Sort theo (entityId, sequence)
Fold tuần tự từng entity
Xuất kết quả theo entityId
```

Sau đó so implementation song song với baseline theo **ID**, không theo slot hoặc completion order.

### 22.2. Property-based / permutation tests

Sinh dữ liệu với:

- Nhiều entity ID.
- Mỗi entity có nhiều `SET`, `ADD` theo sequence.
- Nhiều permutation của input.
- Nhiều worker count.
- Những key nóng có rất nhiều event.
- Nhiều batch size khác nhau.
- Những event duplicate/conflict theo các hợp đồng lỗi.

Bất biến kỳ vọng:

```text
deterministicParallel(shuffle(input), workers)
    == deterministicSequential(input)
```

với điều kiện **cùng tập input hợp lệ** và không có tương tác xuyên entity.

### 22.3. Stress concurrency

Kiểm tra:

- Hai worker cùng gửi update version giống nhau.
- Writer đổi layout trong lúc reader tra ID.
- Một worker bị chậm bất thường.
- Task ném exception giữa chừng.
- Worker bị interrupt/cancel.
- Queue full và backpressure.
- Một key có tải gấp 100 lần key khác.

Đừng chỉ dựa vào thêm `Thread.sleep()` để “tạo race”; test cần assert các invariant, nhiều lần chạy, và nếu có điều kiện thì dùng công cụ phân tích concurrency/race thích hợp.

### 22.4. Test tính đúng của số thực

Với reduction trên `double`, thử:

```text
[1e16, 1.0, -1e16, 1.0]
[1e-12, 1e12, -1e12, ...]
Nhiều giá trị âm/dương triệt tiêu
Giá trị gần 0
NaN, Infinity nếu contract cho phép
```

So với oracle phù hợp, ví dụ `BigDecimal` từ các **giá trị `double` hữu hạn đã lưu** để tính tổng chính xác của chính đầu vào nhị phân trong test nhỏ.

Phải đo cả:

- Sai số tuyệt đối.
- Sai số tương đối khi kết quả không gần 0.
- Vi phạm invariant nghiệp vụ.
- Bitwise reproducibility nếu yêu cầu.
- Độ lệch khi đổi block size, thread count hoặc runtime.

### 22.5. Theo dõi hiệu năng không làm mờ tính đúng đắn

Một benchmark nên ghi:

| Phương án | Items/s | Latency P95/P99 | Memory | Determinism | Sai số/vi phạm |
| --- | --- | --- | --- | --- | --- |
| Sequential sorted | Đo | Đo | Đo | Test | Test |
| Per-key parallel | Đo | Đo | Đo | Test | Test |
| Shared atomic accumulator | Đo | Đo | Đo | Test | Test |
| Fixed-tree reduction | Đo | Đo | Đo | Test | Test |
| Unordered partial merge | Đo | Đo | Đo | Test | Test |

Không kết luận “nhanh hơn” khi chưa đo đầy đủ hoặc khi implementation vi phạm hợp đồng kết quả.

## 23. Những sai lầm thường gặp

**1 — Nghĩ `synchronized` bảo đảm business order.** Lock loại trừ interleaving nguy hiểm, không tự sắp command theo sequence.

**2 — Dùng `AtomicInteger.set` từ nhiều worker rồi mong cùng final state.** Last atomic write có thể tùy lịch chạy.

**3 — Chỉ dedup mà không xử lý thứ tự.** Hai event khác nhau vẫn có thể đến ngược sequence.

**4 — Chỉ xử lý thứ tự mà không dedup.** Retry `ADD` có thể cộng trùng.

**5 — Sort theo timestamp không duy nhất.** Clock skew và trùng timestamp làm thứ tự mơ hồ.

**6 — Dùng UUID ngẫu nhiên làm tie-breaker nghiệp vụ.** Một thứ tự kỹ thuật không tự trở thành thứ tự đúng về miền.

**7 — Chia work theo entity dù có transaction xuyên entity.** Có thể vi phạm invariant tổng hoặc công bố trạng thái nửa vời.

**8 — Bỏ command cũ vì đã thấy version mới dù command là delta.** Có thể làm mất tác động hợp lệ.

**9 — Tưởng `ConcurrentHashMap` khiến mọi logic deterministic.** Cách chọn phiên bản/thứ tự vẫn phải định nghĩa.

**10 — Reduce `double` theo thứ tự thread hoàn thành.** Bitwise output có thể khác giữa các lần chạy.

**11 — Giả định cộng `double` kết hợp như toán học thực.** Batch tree và SIMD lane đổi làm tròn.

**12 — Dùng `Math.addExact` cho mọi tổng có dấu rồi suy độc lập thứ tự.** Intermediate overflow có thể phụ thuộc cây cộng.

**13 — Đổi SoA layout trong khi worker giữ cached slot.** Có thể đọc nhầm entity, không phải sai số floating-point.

**14 — Công bố nhiều mảng bằng các phép gán riêng rồi coi là một snapshot.** Reader có thể quan sát version trộn.

**15 — Ghi log/side effect trực tiếp từ task rồi gọi kết quả deterministic.** Thứ tự output phụ thuộc completion.

**16 — Chỉ so danh sách theo index.** Nên so dữ liệu theo ID nếu slot được phép đổi.

**17 — Chỉ test một số worker và một permutation.** Khó phát hiện lỗi scheduling, gap hoặc hot-key skew.

**18 — Chọn một epsilon chung cho mọi đại lượng.** Tolerance phải phản ánh scale và contract.

**19 — Đồng nhất deterministic với “mọi runtime/CPU cùng bit”.** Reproducibility xuyên môi trường cần thêm cam kết số học, phiên bản và data representation.

**20 — Tối ưu throughput trước khi có nguồn sự thật và ranh giới commit rõ.** Hệ có thể nhanh nhưng khó đối soát khi lỗi.

## 24. Bài tập thực hành

### 24.1. Bài 1 — Phân loại lỗi

Ban đầu `progress=10`, có:

```text
A: SET progress = 40
B: ADD progress += 5
```

1. Tính kết quả khi A rồi B.
2. Tính kết quả khi B rồi A.
3. Nếu cả hai chạy dưới cùng `synchronized`, kết quả có buộc giống nhau mỗi lần không?
4. Cần thông tin gì để xác định thứ tự đúng?
5. Nếu B bị gửi lại do timeout, cần cơ chế nào để không cộng hai lần?

**Gợi ý:** 45 hoặc 40 tùy thứ tự. Lock không định nghĩa business sequence; cần sequence và idempotency khi retry.

### 24.2. Bài 2 — Giao hoán, kết hợp, lũy đẳng

Phân loại:

```text
ADD +3
ADD +5
SET x=9
SET x=12
MAX x with 10
UNION set with {A}
```

Trả lời:

- Cặp nào có thể đổi thứ tự mà không đổi final state?
- Phép nào lũy đẳng khi replay cùng input?
- Phép nào có thể gặp overflow hoặc side effect khiến kết luận đại số không còn áp dụng?
- Khi nào thao tác gắn với “version cao nhất thắng” là hợp lý?

### 24.3. Bài 3 — Tự tính deterministic fold

Cho command theo thứ tự nhận:

```text
(entity=7, seq=3, op=ADD, value=5)
(entity=8, seq=2, op=SET, value=90)
(entity=7, seq=1, op=SET, value=20)
(entity=8, seq=1, op=SET, value=30)
(entity=7, seq=2, op=ADD, value=3)
```

1. Fold theo thứ tự nhận cho kết quả gì?
2. Sort theo `(entityId,seq)` rồi fold cho kết quả gì?
3. Tách entity 7 và 8 ra hai worker có giữ kết quả mới không?
4. Nếu entity 7 và 8 cùng sửa một tổng toàn cục, cần thêm điều kiện gì?

**Gợi ý:** thứ tự đúng cho entity 7 là 20 → 23 → 28; entity 8 là 30 → 90.

### 24.4. Bài 4 — Mở rộng chương trình Java

Từ `DeterministicConcurrentProcessingDemo`:

1. Sinh 1.000 command cho 50 entity.
2. Mỗi entity có sequence từ 1 tăng dần.
3. Sinh nhiều permutation bằng seed khác nhau.
4. So baseline tuần tự với parallel 1, 2, 4, 8 worker.
5. Cố tình thêm một `(entityId,sequence)` trùng và kiểm tra chương trình từ chối.
6. Bổ sung một command khiến `Math.addExact` overflow và kiểm tra exception.
7. Không log side effect trong worker; nếu cần audit, xuất record có ID rồi sort.

### 24.5. Bài 5 — Last-version-wins

Có:

```text
Version 3: status = DRAFT
Version 5: status = PUBLISHED
Version 4: status = REVIEWED
```

Các bản có thể đến theo bất kỳ thứ tự nào.

1. Nếu trạng thái là **snapshot đầy đủ**, last-version-wins trả gì?
2. Nếu mỗi event chỉ là một transition cần validate, có được bỏ version 4 không?
3. Nếu hai event version 5 khác status, nên xử lý thế nào?
4. Khi nào cần lưu history thay vì chỉ latest version?

**Gợi ý:** chọn version 5 chỉ đúng khi contract cho phép dùng trạng thái snapshot; không dùng cho mọi state machine.

### 24.6. Bài 6 — Floating-point reduction

Dữ liệu:

```text
[1e16, -1e16, 1.0, 1.0]
```

1. Tính tuần tự theo thứ tự trên.
2. Hoán vị thành `[1e16, 1.0, -1e16, 1.0]`.
3. So kết quả và giải thích vị trí làm tròn.
4. Định nghĩa cây reduce cố định cho bốn phần tử.
5. Nếu thay block size, bitwise output có còn bảo đảm giống không?

**Gợi ý:** hai dãy có cùng tổng toán học 2 nhưng một số thứ tự `double` có thể mất hiệu chỉnh nhỏ.

### 24.7. Bài 7 — Tổng số nguyên không phụ thuộc thứ tự

Cho:

```text
[Long.MAX_VALUE, 1, -1]
```

1. Cộng tuần tự bằng `Math.addExact` xảy ra điều gì?
2. Gộp `1 + (-1)` trước thì sao?
3. Tổng toán học là bao nhiêu?
4. Dùng `BigInteger` để tính tổng chính xác rồi kiểm tra miền `long`.
5. Khi nào nên dùng số nguyên không âm hoặc giới hạn miền để đơn giản hóa?

### 24.8. Bài 8 — ECS và thay đổi layout

Một ECS có:

```text
Position store:  IDs [101, 205, 307]
Velocity store:  IDs [307, 205]
```

1. Entity 307 nằm ở slot nào trong từng store?
2. Nếu sort Position store, Velocity store có tự đổi theo không?
3. Nếu worker A giữ Position slot 2 trong lúc worker B swap-remove, chuyện gì xảy ra?
4. Thiết kế ranh giới snapshot/phase để tránh đọc nhầm.
5. Khi tính tổng impulse bằng `double`, thứ tự entity đổi ảnh hưởng gì?

### 24.9. Bài 9 — Thiết kế deterministic audit log

Một hệ dùng 10 worker xử lý 100 entity độc lập. State cuối đúng, nhưng log hiển thị theo thứ tự worker hoàn thành.

1. State có deterministic không?
2. Audit log có deterministic không?
3. Làm sao thu log dưới dạng dữ liệu rồi xuất theo `(entityId,seq,eventId)`?
4. Nếu log cần ghi gần realtime, ràng buộc latency/ordering thay đổi thế nào?
5. Có cần total order toàn hệ không hay chỉ per-entity?

### 24.10. Bài 10 — Pipeline nhiều entity và transaction

Một sự kiện chuyển 50 điểm từ A sang B:

```text
A.balance -= 50
B.balance += 50
```

1. Vì sao tách hai câu lệnh vào hai actor có thể làm hỏng invariant tổng?
2. Nếu A bị cập nhật nhưng B chưa được cập nhật, reader có thể thấy gì?
3. Chọn transaction, saga hay reservation theo yêu cầu consistency.
4. Gắn transfer ID và idempotency thế nào?
5. Cần test crash/retry ở những ranh giới nào?

## 25. Câu hỏi tự kiểm tra

1. Thread-safe và deterministic khác nhau như thế nào?
2. Một hệ race-free có thể cho hai final state khác nhau không?
3. `volatile` có làm `counter++` thành atomic không?
4. Lock có xác định thứ tự nghiệp vụ giữa hai worker không?
5. Giao hoán và kết hợp khác nhau ở đâu?
6. Một thao tác lũy đẳng có tự bảo đảm ordering không?
7. Vì sao `SET 40` và `ADD 5` không thể đổi thứ tự tùy ý?
8. Per-entity ordering có lợi gì so với total order toàn hệ?
9. Khi nào partition theo entity không còn độc lập?
10. Event ID khác sequence thế nào?
11. Vì sao arrival order không phải luôn là business order?
12. Một streaming engine nên làm gì khi nhận seq 7 trước seq 6?
13. Khi nào last-version-wins hợp lệ?
14. Vì sao last-version-wins không phù hợp với mọi delta?
15. Vì sao `ConcurrentHashMap.compute` không tự bảo đảm conflict được giải quyết đúng?
16. Dedup receipt phải được ghi ở ranh giới nào với tác động nghiệp vụ?
17. Một `ADD` trên số nguyên có còn độc lập thứ tự khi overflow không?
18. Vì sao phép cộng `double` không có tính kết hợp bitwise?
19. `DoubleAdder` có bảo đảm bitwise sum giữa mọi lần chạy không?
20. Fixed reduction tree giúp điều gì và còn những giới hạn nào?
21. Vì sao chỉ đổi buffer layout SoA có thể làm cached index lỗi thời?
22. Khi nào snapshot/epoch giúp giữ tính nhất quán?
23. Audit log có thể không deterministic dù state deterministic không?
24. Làm sao kiểm thử nhiều lịch chạy mà không chỉ dựa vào `Thread.sleep()`?
25. Một quyết định tối ưu song song cần báo những chỉ số nào ngoài throughput?

## 26. Tổng kết

**Tính xác định khi thứ tự cập nhật hoặc phép tổng hợp thay đổi** không chỉ là chuyện dùng lock hay atomic variable. Có ba vấn đề khác nhau: **data race**, **thứ tự nghiệp vụ** và **thứ tự số học**. Loại bỏ data race là điều cần thiết để có trạng thái đồng thời đúng, nhưng chưa đủ nếu hai command không giao hoán hoặc floating-point reduction có nhiều cây cộng hợp lệ.

Trong **Data Oriented Programming**, hãy biểu diễn command bằng **ID và sequence ổn định**, giữ mutation trong một owner hoặc một partition có contract rõ, xử lý mỗi entity theo thứ tự nghiệp vụ và song song hóa những phần thực sự độc lập. Nếu dùng snapshot/epoch, cần công bố cả aggregate như một phiên bản; nếu dùng SoA/ECS, phải giữ row alignment và không để cached slot vượt qua ranh giới thay đổi layout.

Với phép tổng hợp, hãy phân biệt số nguyên, số thực, giao hoán, kết hợp và lũy đẳng. Khi cần kết quả tái lập, cố định partition và thứ tự gộp, hoặc dùng kiểu/thuật toán chính xác phù hợp. Khi chỉ cần gần đúng, đặt tolerance và invariant từ miền ứng dụng. **Tối ưu đồng thời thành công là tối ưu vẫn giữ đúng hợp đồng kết quả — không chỉ là tối ưu sử dụng nhiều worker hơn.**
