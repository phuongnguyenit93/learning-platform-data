# Kiểm tra tính kết hợp, trạng thái dùng chung và Collector.Characteristics

## 1. Vấn đề: collector chạy đúng tuần tự nhưng sai khi chia nhỏ dữ liệu

Trong module **DATA_PROCESSING**, Java Collections và Stream API thường được sử dụng để chuẩn hóa, lọc, gom nhóm, join và tổng hợp bản ghi trước khi tạo báo cáo batch hoặc kết quả trung gian cho pipeline streaming/phân tán. `collect` rất thuận tiện vì nó trừu tượng hóa các thao tác tạo state, tích lũy, gộp state và trả kết quả. Tuy nhiên, một collector chỉ được coi là đúng khi các cách thực thi hợp lệ của Stream đều bảo toàn **ngữ nghĩa đã công bố**.

Ví dụ: một collector tính doanh thu theo nhóm có thể cho kết quả đúng với `list.stream()` nhưng sai với `list.parallelStream()` vì `combiner` quên cộng một phần tổng. Một collector khác dùng chung một `ArrayList` qua `supplier` có thể gây race condition hoặc nhân đôi phần tử. Một collector gắn nhãn `CONCURRENT` nhưng state không thread-safe có thể lỗi chỉ khi tải lớn.

**Ba câu hỏi trung tâm của bài:**

1. Nếu Stream được chia thành các đoạn và kết hợp lại theo cây khác nhau, **kết quả có tương đương không**?
2. Nếu nhiều accumulator containers cùng tồn tại, **chúng có thực sự độc lập**, hay dùng chung references/state?
3. Nếu collector công bố `CONCURRENT`, `UNORDERED` hoặc `IDENTITY_FINISH`, **lời hứa đó có đúng** với thuật toán và kiểu kết quả?

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Diễn giải `Collector<T,A,R>` và từng vai trò `supplier`, `accumulator`, `combiner`, `finisher`.
- Kiểm tra **identity**, **associativity** và **equivalence** của collector theo contract.
- Phát hiện việc `supplier` trả singleton mutable, rò mutable references và dùng state ngoài collector.
- Phân biệt collector **non-concurrent** nhưng vẫn chạy an toàn trong parallel stream với collector tuyên bố `CONCURRENT`.
- Phân tích ba characteristics `CONCURRENT`, `UNORDERED` và `IDENTITY_FINISH` một cách chính xác.
- Viết custom collector có phép gộp đúng cho `count/sum` với `BigDecimal`.
- Kiểm thử sequential, parallel, các phép chia/ghép source, empty input, conflict, overflow và order.
- Đặt đúng giới hạn của in-memory collect trong batch, streaming và hệ phân tán có retry/checkpoint.

### 1.2. Hai đường thực thi cùng một phép thu thập

~~~text
Sequential:
e1 -> accumulator(A,e1) -> accumulator(A,e2)
   -> accumulator(A,e3) -> finisher(A)

Parallel (mô hình khái niệm):
partition 0: supplier() -> A0 -> accumulate e1
partition 1: supplier() -> A1 -> accumulate e2
partition 2: supplier() -> A2 -> accumulate e3

combine(A0,A1) -> A01
combine(A01,A2) -> A012
finisher(A012)
~~~

Một parallel implementation hợp lệ cũng có thể dùng cây khác:

~~~text
combine(A1,A2) -> A12
combine(A0,A12) -> A012
~~~

**Kết quả cuối phải tương đương** theo hợp đồng Collector dù được kết hợp theo các cây hợp lệ khác nhau. Không nên viết logic phụ thuộc số lần tạo state, thứ tự gọi `combiner` hoặc danh tính thread.

## 2. Nhắc lại Collector<T,A,R> và phạm vi của mỗi thành phần

Một collector được mô tả bởi ba kiểu:

| Kiểu | Vai trò | Ví dụ |
| --- | --- | --- |
| `T` | Loại input element | `Payment` |
| `A` | Container tích lũy trung gian | `MutableStats` hoặc `Map<GroupKey,MutableStats>` |
| `R` | Result trả cho caller | `Summary` hoặc `Map<GroupKey,Summary>` |

Bốn hàm chính:

| Thành phần | Hợp đồng | Phải tránh |
| --- | --- | --- |
| `supplier: () -> A` | Tạo accumulator trống độc lập | Trả chung một mutable singleton |
| `accumulator: (A,T) -> void` | Kết hợp một input vào A | Side effects ngoài hệ; mutate global state |
| `combiner: (A,A) -> A` | Gộp partial accumulators | Chỉ lấy một bên; overwrite key trùng |
| `finisher: A -> R` | Hoàn tất kết quả từ A | Rò trạng thái có thể sửa khi cần snapshot |

`Collector.characteristics()` cung cấp **tập các lời hứa bổ sung** mà Stream implementation có thể dựa vào. Không phải đặc tính nào cũng nên được bật cho mọi collector.

### 2.1. Hai overload của Collector.of

~~~java
// Collector.of(supplier, accumulator, combiner)
// R là container tích lũy (identity finisher).
var intoList = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });

// Collector.of(supplier, accumulator, combiner, finisher)
// R có thể khác A.
record Result(long count) {}
final class Counter {
    long value;
    void add(String ignored) { value++; }
    Counter merge(Counter other) {
        value += other.value;
        return this;
    }
}
var counted = java.util.stream.Collector.of(
    Counter::new,
    Counter::add,
    Counter::merge,
    c -> new Result(c.value));
~~~

Các đoạn là mã Java 17 minh họa đặt trong lớp/method thích hợp. Khi có finisher `Counter -> Result`, **không** gắn `IDENTITY_FINISH`. Trong trường hợp đầu, `A` và `R` đều là `ArrayList<String>`; accumulator còn mutable khi caller nhận.

### 2.2. Không gắn business side effects vào accumulator

~~~java
// ANTI-PATTERN: không dùng accumulator làm payment sink.
(accumulator, payment) -> {
    gateway.charge(payment);
    accumulator.add(payment);
}
~~~

`gateway` là dependency giả định. `accumulator` phục vụ phép toán local. Nếu source được replay sau crash, một payment có thể bị charge lần nữa. Thậm chí khi collector tự tính toán đúng, **exactly-once business effect** vẫn cần idempotency/transaction/outbox ở sink.

## 3. Identity: kết hợp với state rỗng không đổi kết quả

Tính identity cần đảm bảo một container trống do `supplier` tạo ra có thể tham gia combine mà **không thêm, không bỏ và không sửa nghĩa** của kết quả.

Gọi:

- `s = supplier.get()` là state rỗng.
- `a` là state đã tích lũy một tập dữ liệu.
- `combine` là combiner.
- `finish` là finisher.

Kỳ vọng:

\[
finish(combine(a,s)) \equiv finish(a)
\]

Dấu `\equiv` là **tương đương có thể quan sát được** theo contract: không nhất thiết cùng object reference.

### 3.1. Identity đúng cho sum/count

~~~text
a = {count=2, sum=17.50}
empty = {count=0, sum=0.00}

combine(a,empty)
  = {count=2+0, sum=17.50+0.00}
  = {count=2, sum=17.50}
~~~

Tổng 0 và count 0 đóng vai trò phần tử đơn vị. Với concatenation danh sách, empty list là identity; với union của sets, empty set là identity.

### 3.2. Identity sai vì default state không trung lập

~~~java
final class BrokenStats {
    long count = 1; // SAI: state rỗng đã tính một record.
    long sum = 0;
}
~~~

Nếu `supplier` trả count=1, mỗi partial sẽ cộng “một record ma”, khiến kết quả lệch theo số lần Stream chia nhỏ. Sequential có thể lệch ít hơn parallel, nhưng cả hai đều sai theo nghiệp vụ.

### 3.3. Empty input phải được kiểm tra riêng

~~~java
long total = java.util.List.<Integer>of().stream()
    .collect(java.util.stream.Collectors.counting());
System.out.println(total); // 0
~~~

Với average, min/max hay percentile, input rỗng có thể không có giá trị xác định. Thay vì chia cho zero hoặc tạo giá trị “0” mà người học tưởng có quan sát thật, chọn `Optional` hoặc kết quả domain `EMPTY` cùng chính sách rõ.

### 3.4. Identity không đồng nghĩa “same instance”

Một combiner có thể trả object mới hoặc mutate left rồi trả left. Kiểm tra `a == combined` là **sai mục tiêu**; điều cần kiểm tra là kết quả `finisher` hoặc giá trị nghiệp vụ tương đương. Tránh dùng identity object như hợp đồng external.

## 4. Associativity: nhiều cây kết hợp phải cho cùng nghĩa

Phép combine cần có tính kết hợp theo nghĩa hợp đồng collector:

\[
finish(combine(combine(a,b),c))
\equiv
finish(combine(a,combine(b,c))).
\]

Với dữ liệu không phụ thuộc encounter order như sum/count theo key, yêu cầu này dẫn tới kiểm thử phân hoạch đặc biệt hiệu quả. Với collector có thứ tự, phải **giữ cùng thứ tự concatenation của các partitions**; associativity không có nghĩa cho phép hoán đổi `a,b,c` tùy tiện.

### 4.1. Phép cộng số nguyên và tổng tiền

~~~text
A = {count=1, sum=10.00}
B = {count=2, sum=12.50}
C = {count=1, sum=3.00}

(A+B)+C = {count=4, sum=25.50}
A+(B+C) = {count=4, sum=25.50}
~~~

Với `BigDecimal.add`, phép cộng thập phân chính xác không có rounding context tự ý được áp dụng giữa chừng. `long count` cần kiểm soát overflow (ví dụ `Math.addExact`), không để số âm do wraparound âm thầm.

### 4.2. Phép trừ là anti-pattern điển hình

~~~text
(10 - 5) - 2 = 3
10 - (5 - 2) = 7
~~~

Nếu dùng trừ như combiner, kết quả có thể thay đổi theo cây merge. Không thể “sửa” bằng cách luôn chạy parallel trên một input cố định; chia tách/scheduling có thể thay đổi.

### 4.3. Average-of-averages cũng sai

Giả sử partition A có 1 bản ghi trị giá 100, B có 9 bản ghi trị giá 10:

~~~text
avg(A) = 100
avg(B) = 10
(avg(A)+avg(B))/2 = 55      // SAI

sum(A)=100, count(A)=1
sum(B)=90,  count(B)=9
overall avg = (100+90)/(1+9) = 19
~~~

Để merge average, accumulator nên giữ **(sum,count)**, sau cùng mới chia. Nếu làm tròn từng partial average rồi gộp, sai số và kết quả có thể phụ thuộc số partitions.

### 4.4. Combiner của Map phải gộp giá trị trùng key

Sai:

~~~java
(left, right) -> {
    left.putAll(right); // SAI nếu same key có summary ở hai bên.
    return left;
}
~~~

`putAll` ghi đè contribution của left khi right có cùng key. Đối với sum/count, dùng:

~~~java
(left, right) -> {
    right.forEach((key, value) ->
        left.merge(key, value, Summary::merge));
    return left;
}
~~~

Đây là đoạn minh họa khi `Summary.merge` được định nghĩa với phép gộp đúng, không mutate những giá trị mà caller khác còn dùng. Nếu dữ liệu từ nhiều workers, còn phải nhận diện **partial đã gộp trước đó**, vì associative combiner không tự xử lý duplicate do retry.

### 4.5. Equality và ordering cần đúng hợp đồng

Với `List` tích lũy theo encounter order, concatenate có tính kết hợp:

~~~text
([e1]+[e2])+[e3] = [e1,e2,e3]
[e1]+([e2]+[e3]) = [e1,e2,e3]
~~~

Nhưng phép đảo thứ tự mỗi lần merge hoặc “giữ bản ghi đến sau” dựa vào scheduling không giữ same encounter-order semantics. Nếu nghiệp vụ muốn “latest”, hãy dùng authoritative revision/sequence và tie-breaker, không lấy thứ tự combiner làm cơ sở.

## 5. Equivalence: so kết quả đúng mà không phụ thuộc identity/representation

Hai accumulator states có thể có representation khác nhau nhưng mang cùng nghĩa sau finisher. Ví dụ:

- `LinkedHashMap` và `HashMap` có cùng các key/value mappings nhưng iteration order khác.
- `BigDecimal("10.0")` và `BigDecimal("10.00")` bằng nhau theo `compareTo` về giá trị số, nhưng `equals` phân biệt scale.
- Một collector trả Set không yêu cầu encounter order; phép so output không nên ép thứ tự trong một List được dựng tùy ý từ Set.

### 5.1. Định nghĩa equivalence theo miền dữ liệu

| Kết quả | Cách so phù hợp | Không nên mặc định |
| --- | --- | --- |
| Ordered List | So từng phần tử ở đúng vị trí | So như Set vì làm mất thứ tự |
| Set membership | `Set.equals` theo membership | So iterator order |
| Map key→summary | `Map.equals` sau chuẩn hóa summary policy | So thứ tự duyệt HashMap |
| Tiền BigDecimal | `compareTo` hoặc scale canonical theo contract | So `double` với `==` |
| Top-K sorted | So theo comparator/tie-breaker | Chỉ so kích thước K |
| Unique business effects | So tập ID + fingerprint/source version | Chỉ so grand total |

### 5.2. UNORDERED thay đổi điều gì ở phép so?

Một collector công bố `UNORDERED` nói rằng kết quả **không phụ thuộc encounter order**. Vì vậy khi kiểm thử một tập membership hay map summary, không nên đòi thứ tự elements theo input. Nhưng điều đó **không** cho phép thiếu/nhân đôi các elements hoặc thay đổi các values nghiệp vụ.

### 5.3. “Kết quả giống nhau trên 10 records” chưa chứng minh law

Chỉ chạy `parallelStream()` một lần có thể tình cờ không tách hoặc chỉ tách theo một cách, chưa kích hoạt bug. Kiểm thử tốt cần:
- input rỗng, singleton và số phần tử lẻ;
- nhiều cách chia `N` phần tử;
- nhiều cây merge giữ cùng thứ tự;
- null/invalid/duplicate/conflict và overflow;
- stress concurrent accumulator khi `CONCURRENT` được khai báo.

## 6. Trạng thái dùng chung: nguồn gốc của race và double count

Tính associativity vẫn có thể đúng trên giấy nhưng implementation sai vì nhiều partial accumulators **cùng trỏ tới một mutable object**.

### 6.1. Sai: supplier trả global singleton

~~~java
var shared = new java.util.ArrayList<String>();

var broken = java.util.stream.Collector.of(
    () -> shared, // SAI: không tạo state độc lập.
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });
~~~

Ở parallel reduction, cùng một List có thể bị nhiều threads mutate không đồng bộ. Tệ hơn, `left` và `right` đôi khi chính là **một object**, nên phép `left.addAll(right)` có thể nhân đôi dữ liệu của nó; không được dựa vào kết quả ngẫu nhiên.

### 6.2. Đúng: supplier tạo state mới

~~~java
var collector = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });
~~~

Với collector **không khai báo CONCURRENT**, Java Stream có thể quản lý các container riêng theo phần chia và gộp sau; parallel không có nghĩa phải chia sẻ chung một ArrayList cho nhiều threads. Không dùng một `List` trong biến static làm accumulator nội bộ.

### 6.3. Alias qua thành phần bên trong cũng nguy hiểm

~~~java
final class MutableBucket {
    java.util.List<String> events =
        new java.util.ArrayList<>();
}

java.util.List<String> sharedInner =
    new java.util.ArrayList<>();

java.util.function.Supplier<MutableBucket> unsafe = () -> {
    MutableBucket b = new MutableBucket();
    b.events = sharedInner; // B mới nhưng List bên trong vẫn chung!
    return b;
};
~~~

Một supplier tạo object top-level mới **chưa đủ** nếu các nested lists/maps/counters dùng chung. Kiểm tra ownership sâu của các thành phần mutable; dùng defensive copies hoặc immutable values khi cần.

### 6.4. Key mutable và result leaking

Dùng một `record GroupKey` có components thực sự immutable để làm map key. Nếu key có field ảnh hưởng `hashCode()` bị sửa sau khi đưa vào `HashMap`, lookup và grouping có thể sai. Với finisher, trả một mutable map được giữ ở biến global bên ngoài cũng tạo khả năng state bị sửa sau khi report đã công bố.

### 6.5. Shared counters không đồng nghĩa atomic global report

Một `LongAdder` có thể giảm contention cho counter, nhưng `sum()` **không phải snapshot nguyên tử** trong lúc còn concurrent updates. Một `ConcurrentHashMap` có các `merge` atomic theo key cũng **không** tự bảo đảm transaction nhiều keys. Khi cần output nhất quán đa nhóm, hãy quiesce/checkpoint/snapshot theo contract.

## 7. Thread confinement: non-concurrent collector vẫn dùng được parallel stream

Một sự nhầm lẫn phổ biến là “Muốn dùng `parallelStream()` thì collector phải khai báo `CONCURRENT`”. **Không đúng.** Nhiều collectors thường dùng như `toList` hoặc `groupingBy` không cần công bố `CONCURRENT` để được dùng với parallel Stream.

### 7.1. Mô hình an toàn của non-concurrent collector

~~~text
Thread A: supplier() -> A0 -> accumulate partition 0
Thread B: supplier() -> A1 -> accumulate partition 1
Thread C: supplier() -> A2 -> accumulate partition 2

A0, A1, A2 là những container độc lập.
Sau đó combiner gộp partial containers theo contract.
~~~

Theo contract collector, với non-concurrent collector, Stream implementation phải thực hiện **serial thread confinement cho từng intermediate container** theo cách phù hợp. Vì vậy `ArrayList` trong container riêng có thể an toàn dù không thread-safe, miễn không bị code ứng dụng làm rò/chia sẻ cho threads khác.

### 7.2. Những trường hợp phá vỡ confinement

- Supplier trả cùng singleton mutable (không có containers độc lập).
- Accumulator ghi vào `static HashMap` ngoài A.
- Combiner giữ references của partials rồi cập nhật bất đồng bộ sau khi trả.
- Finisher công bố A cho consumer khác trước khi accumulation kết thúc.
- Callback trong accumulator khởi chạy async job mutate A.

Đừng dùng `synchronized` phủ mọi method như cách chữa mọi lỗi: nó có thể che một số races nhưng không sửa combiner sai, owner sai hoặc external side effects phát lại.

### 7.3. “Collector thread-safe” là một mệnh đề cần định nghĩa

Hỏi rõ đang nói tới:
- Sử dụng collector non-concurrent **trong parallel Stream** với engine bảo đảm confinement.
- Cho phép **nhiều threads đồng thời gọi accumulator trên cùng A**.
- Caller **sửa kết quả Map/List** sau khi collect.
- Chia kết quả qua **nhiều JVM** sau khi serialize/migrate.

Đây là bốn phạm vi khác nhau. Chỉ trường hợp thứ hai trực tiếp liên quan lời hứa `CONCURRENT`.

## 8. Collector.Characteristics: ba lời hứa cần được hiểu đúng

Java 17 định nghĩa ba giá trị trong enum `Collector.Characteristics`:

| Characteristic | Lời hứa chính | Không đồng nghĩa |
| --- | --- | --- |
| `CONCURRENT` | Accumulator **có thể** được gọi đồng thời trên **cùng container A** mà vẫn đúng | Mọi output thao tác đa khóa atomic, hoặc luôn chạy nhiều threads |
| `UNORDERED` | Kết quả không phụ thuộc encounter order của input | Được phép mất phần tử, đổi giá trị, duplicate, hoặc không cần deterministic business policy |
| `IDENTITY_FINISH` | Bước finisher là phép đồng nhất; có thể dùng A làm R trực tiếp | Trả kết quả deep immutable hoặc finisher được phép thực hiện thêm xử lý |

Các characteristics không phải “công tắc tăng hiệu năng” có thể bật tùy ý. Mỗi giá trị là **một hợp đồng** mà Stream implementation được phép tin tưởng để tổ chức thực thi.

### 8.1. Quan hệ giữa collector và stream có thứ tự

Một Stream có thể có encounter order (ví dụ `List.stream()`), nhưng collector lại là `UNORDERED`; việc duy trì thứ tự không còn cần thiết cho kết quả của collector đó.

Ngược lại, collector không `UNORDERED` vẫn có thể được dùng trên một nguồn **unordered** (ví dụ `HashSet.stream()`), nhưng không có một “thứ tự đầu vào” ổn định để đòi giữ. Không lấy kết quả từ Set rồi coi “bản ghi đầu” là bản ghi đến sớm nhất theo nghiệp vụ.

### 8.2. Không có characteristic cũng là lựa chọn hợp lệ

Một custom Collector có thể trả `Set.of()` trong `characteristics()`: không tuyên bố đặc tính nào. Điều này không làm nó “sai” hay “không song song được”. Nó chỉ không trao cho engine những quyền tối ưu dựa trên các characteristic cụ thể.

### 8.3. Quan sát characteristics tại runtime

~~~java
import java.util.stream.Collector;
import java.util.stream.Collectors;

static void printCharacteristics() {
    System.out.println(
        Collectors.toList().characteristics());
    System.out.println(
        Collectors.toSet().characteristics());
    System.out.println(
        Collectors.toUnmodifiableList().characteristics());
    System.out.println(
        Collectors.groupingBy(
            String::length).characteristics());

    Collector<String, ?, ?> custom =
        Collectors.collectingAndThen(
            Collectors.toList(),
            java.util.List::copyOf);
    System.out.println(custom.characteristics());
}
~~~

Hãy đọc set characteristics do **đúng collector object** công bố; đừng tự động kết luận mọi `groupingBy`/`mapping`/`collectingAndThen` có cùng characteristics, vì downstream, finisher và overload có thể thay đổi chúng. Quan trọng hơn: công bố characteristic phải đi đôi với implementation thật sự đúng.

## 9. CONCURRENT: tích lũy đồng thời trên cùng container

`CONCURRENT` cho phép concurrent invocation của `accumulator` trên **cùng A**. Với collector không có characteristic này, Stream implementation phải giữ các intermediate containers được truy cập serially theo contract, dù chạy parallel và tạo nhiều containers.

### 9.1. Hai chiến lược có thể khác nhau

~~~text
Non-CONCURRENT collector trên parallel Stream:
  thread-1 -> A1 private -> accumulator(A1,...)
  thread-2 -> A2 private -> accumulator(A2,...)
                      \    /
                      combiner(A1,A2)

CONCURRENT collector trong điều kiện cho phép:
  thread-1 -----\
  thread-2 ------> accumulator(shared-A, ...)
  thread-3 -----/
~~~

Không được giả định một collector `CONCURRENT` **chắc chắn** luôn được dùng theo đường shared-A: implementer có thể chọn chiến lược khác. Theo Stream contract, concurrent reduction trên cùng container thường khả thi khi nguồn `unordered` hoặc collector `UNORDERED`; nếu nguồn ordered và collector order-sensitive, engine phải bảo toàn semantics hoặc không dùng cách concurrent accumulation đó.

### 9.2. HashMap/ArrayList không tự an toàn dưới CONCURRENT

Sai:

~~~java
java.util.stream.Collector<String,
        java.util.ArrayList<String>,
        java.util.ArrayList<String>> unsafe =
    java.util.stream.Collector.of(
        java.util.ArrayList::new,
        java.util.ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        java.util.stream.Collector.Characteristics.CONCURRENT);
~~~

Khi collector cho phép nhiều threads gọi `ArrayList.add` cùng lúc trên một instance, các cập nhật có thể bị mất hoặc làm hỏng cấu trúc. Không gắn `CONCURRENT` chỉ vì caller gọi `parallelStream()`.

### 9.3. LongAdder có thể phù hợp cho hot counter nhưng không tạo snapshot

`LongAdder.increment()` an toàn khi nhiều threads cùng tăng counter, thích hợp khi contention cao; `sum()` trong lúc còn cập nhật **không phải snapshot nguyên tử**. Một collector công bố CONCURRENT và có finisher đọc `LongAdder.sum()` cần biết finisher chạy **sau** khi accumulation đã hoàn tất cho terminal collect và không có external updater đang tiếp tục chỉnh state đó.

### 9.4. ConcurrentHashMap.merge theo key

Với một `ConcurrentHashMap<GroupKey,BigDecimal>`:

~~~java
state.merge(groupKey, amount, BigDecimal::add);
~~~

`ConcurrentHashMap.merge` thực hiện cập nhật cho key đó an toàn theo contract; `BigDecimal` là immutable, phép cộng exact không làm thay đổi giá trị cũ. Nhưng **hai keys khác nhau** không được cập nhật như một transaction; đừng dựa vào Map này để thực hiện debit/credit đa tài khoản theo yêu cầu atomic.

### 9.5. Không đưa external side effects vào concurrent accumulator

Một accumulator đồng thời gửi HTTP/DB writes có thể vượt rate limit, kết thúc sai thứ tự, timeout sau commit hoặc tạo duplicate khi task retry. Nếu đầu ra phải durable, để `collect` tính kết quả local và tách sink với idempotency, bounded inflight, backoff và transaction boundary.

## 10. UNORDERED: độc lập encounter order chứ không phải vô quy tắc

`UNORDERED` cho biết collector không cam kết giữ encounter order trong kết quả của nó. Đó là một tuyên bố **về ý nghĩa kết quả**, không chỉ vì underlying `HashMap` có iteration order không bảo đảm.

### 10.1. Những phép hợp lý để không phụ thuộc thứ tự

- Đếm số occurrences, nếu overflow policy được giữ đúng.
- Tổng số tiền theo cùng currency khi dùng arithmetic exact và policy cố định.
- Set membership (không quan tâm thứ tự phần tử).
- Map theo key chứa số đếm/tổng được merge kết hợp.
- Min/max theo comparator có total ordering và tie-breaker cho các trường hợp bằng nhau.

### 10.2. Những phép không được đánh dấu UNORDERED mù quáng

- “Giữ ID xuất hiện **đầu tiên**”.
- “Lấy record **cuối cùng được duyệt**”.
- Kết chuỗi theo **thứ tự log**.
- Danh sách có thứ tự encounter order được dùng làm report.
- Chọn winner theo arrival/scheduling order thay vì revision hay source position.

Ví dụ:

~~~java
var source = java.util.List.of("B", "A", "C");

var ordered = source.stream().collect(
    java.util.stream.Collectors.toList());
// [B, A, C] nếu ordered source.

var members = source.stream().collect(
    java.util.stream.Collectors.toSet());
// {A, B, C} về membership; không dựa iteration order.
~~~

### 10.3. UNORDERED không tương đương commutativity của mọi state mutation

Một map summary có thể được cập nhật theo những lịch trình khác nhau nhưng cần ra cùng mapping cuối. Không có nghĩa phương thức accumulator phải là phép cộng giao hoán trong mọi biến thể; điều quan trọng là **kết quả có thể quan sát sau collector** đáp ứng order-insensitive contract. Với logic “first/last”, việc bỏ qua encounter order thường phá business meaning.

### 10.4. Stream.unordered là thao tác trên Stream

`stream.unordered()` cho phép pipeline bỏ encounter-order constraints nếu tồn tại. `Collector.Characteristics.UNORDERED` là thuộc tính collector. Hai thứ không đồng nhất: một nguồn dữ liệu vẫn có thứ tự bất chấp collector không cần giữ nó, và một collector có thể cần thứ tự trong khi nguồn vốn không có thứ tự có nghĩa.

### 10.5. Kiểm thử permute đầu vào

Với phép tổng hợp thật sự unordered, xáo trộn source nhiều lần rồi collect phải cho cùng **business mapping** theo comparator/equality chính xác. Đừng chỉ nhìn số group: cần so từng key, count, sum, event fingerprint và currency.

## 11. IDENTITY_FINISH: có thể bỏ hoàn toàn bước chuyển A thành R

`IDENTITY_FINISH` nói rằng accumulated result có thể được trả trực tiếp như final result, với conversion kiểu có thể coi là identity theo contract. Khi characteristic này có mặt, Stream implementation **được phép không gọi `finisher`**.

### 11.1. Trường hợp đúng: ArrayList từ Collector.of không có finisher

~~~java
var collector = java.util.stream.Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (left, right) -> {
        left.addAll(right);
        return left;
    });

boolean identity = collector.characteristics()
    .contains(
        java.util.stream.Collector.Characteristics.IDENTITY_FINISH);

System.out.println(identity); // true
~~~

Caller nhận container `ArrayList` dùng để tích lũy. Nó **mutable**; `IDENTITY_FINISH` không có nghĩa dữ liệu là immutable.

### 11.2. Trường hợp sai: finalizer phải tạo immutable summary

~~~java
record Summary(long count) {}

final class Stats {
    long count;
    void add(String ignored) { count++; }
    Stats merge(Stats other) {
        count = Math.addExact(count, other.count);
        return this;
    }
    Summary finish() { return new Summary(count); }
}
~~~

Với `Collector<String,Stats,Summary>`, `A` và `R` khác nhau; engine **phải chạy finisher** để trả Summary. Không gắn `IDENTITY_FINISH`. Nếu gắn sai, engine có thể bỏ finisher và cast Stats thành Summary, gây lỗi kiểu hoặc kết quả sai.

### 11.3. “Finisher chỉ ghi log rồi trả A” vẫn không phải identity

~~~java
a -> {
    audit(a); // Side effect mong chạy.
    return a;
}
~~~

Dù trả cùng reference, finisher có một hiệu ứng bắt buộc, nên không được công bố `IDENTITY_FINISH`. Hơn nữa, đặt audit side effect trong finisher có thể không thuộc guarantee mong muốn; tốt hơn thực hiện logging/reporting như stage riêng sau khi `collect` hoàn tất.

### 11.4. collectingAndThen thay đổi đặc tính identity

~~~java
var immutable = java.util.stream.Collectors
    .collectingAndThen(
        java.util.stream.Collectors.toList(),
        java.util.List::copyOf);
~~~

Ở đây kết quả List được tạo/bọc qua finisher, nên không được coi finisher là identity. `List.copyOf` không deep-copy objects trong list; nếu elements mutable, caller vẫn có thể quan sát chúng thay đổi.

### 11.5. Cẩn thận với kết quả Map/List còn được mutate

Với collector identity-finish, accumulator container được trả cho caller. Điều này có thể là hợp đồng mong muốn (caller tiếp tục chỉnh sửa), nhưng nếu yêu cầu snapshot bất biến cho báo cáo hoặc audit, dùng non-identity finisher để tạo immutable snapshot/vật thể domain.

## 12. Bảng quyết định: chọn đúng characteristics

| Thiết kế collector | CONCURRENT | UNORDERED | IDENTITY_FINISH | Lý do |
| --- | --- | --- | --- | --- |
| ArrayList + add/addAll | Không | Không nếu cần encounter order | Có, nếu trả chính List | ArrayList không thread-safe, list có thứ tự |
| LinkedHashSet + add/addAll | Không | Không nếu giữ first encounter order | Có, nếu trả chính Set | Order-sensitive |
| HashSet membership | Không bắt buộc | Có thể | Có nếu trả chính Set | Membership không phụ thuộc thứ tự |
| Mutable Stats -> immutable Summary | Không | Có thể nếu summary order-independent | **Không** | Finisher khác A |
| ConcurrentHashMap + atomic per-key merge, trả map | Có thể | Có thể | Có | Phải kiểm tra toàn bộ accumulator/combiner |
| StringBuilder concatenation theo encounter order | Không | **Không** | Không nếu finish ra String | Thứ tự thay đổi chuỗi |
| Latest theo authoritative revision + total tie-break | Không bắt buộc | Có thể | Tùy result | Policy không dựa arrival order |
| First seen theo encounter order | Không | **Không** | Tùy result | First-seen mất nghĩa nếu unordered |

Các cột “có thể” là **khả năng sau khi chứng minh** contract. Không nên thêm characteristic chỉ vì kiểu cấu trúc gợi ý nó: chẳng hạn Map có thể chứa List values yêu cầu thứ tự, hoặc merge function có side effects không an toàn.

### 12.1. Nhận biết collector sẵn có

`Collectors.toSet()` được thiết kế cho kết quả Set không phụ thuộc encounter order; `Collectors.groupingByConcurrent` là collector concurrent và unordered; `Collectors.collectingAndThen` thêm finisher. Tuy nhiên khi chọn các overload và downstream đặc biệt, hãy kiểm tra characteristic thực tế và semantics thay vì suy từ tên API.

### 12.2. Không đánh dấu ba cờ “cho nhanh”

~~~java
// ANTI-PATTERN:
Collector.of(
    java.util.ArrayList<String>::new,
    java.util.List<String>::add,
    (a, b) -> { a.addAll(b); return a; },
    Collector.Characteristics.CONCURRENT,
    Collector.Characteristics.UNORDERED,
    Collector.Characteristics.IDENTITY_FINISH);
~~~

Đoạn code minh họa tên `Collector` sau import tương ứng. `IDENTITY_FINISH` có thể hợp lệ, nhưng `CONCURRENT` và `UNORDERED` không hợp lệ nếu list không thread-safe và thứ tự encounter quan trọng. Việc một characteristic đúng **không hợp thức hóa** những characteristic còn lại.

## 13. Java 17 hoàn chỉnh: collector kiểm chứng được với sum/count

Ví dụ này sử dụng dữ liệu thanh toán hữu hạn, không có replay duplicates, để tập trung vào **phép gộp đúng**. Từng record thuộc đúng một nhóm `(customerId,currency)`. Việc loại bỏ events trùng theo business identity là bước riêng cần làm **trước** collector nếu input có replay.

### 13.1. Mã nguồn tự chứa: CollectorLawExample.java

~~~java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collector;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class CollectorLawExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // A: mutable intermediate state.
    static final class Stats {
        private long count;
        private BigDecimal sum = BigDecimal.ZERO;

        void add(Payment p) {
            count = Math.addExact(count, 1L);
            sum = sum.add(p.amount());
        }

        Stats merge(Stats other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary finish() {
            return new Summary(count, sum);
        }
    }

    // T=Payment, A=Stats, R=Summary.
    static Collector<Payment, Stats, Summary>
            summaryCollector() {

        return Collector.of(
            Stats::new,      // supplier
            Stats::add,      // accumulator
            Stats::merge,    // combiner
            Stats::finish    // finisher
        );
    }

    static Map<GroupKey, Summary> summarize(
            Stream<Payment> source) {

        return source.collect(
            Collectors.groupingBy(
                p -> new GroupKey(
                    p.customerId(), p.currency()),
                LinkedHashMap::new,
                summaryCollector()));
    }

    static Stats partial(List<Payment> rows) {
        Stats s = new Stats();
        rows.forEach(s::add);
        return s;
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void checkCollectorLaws(
            List<Payment> payments) {

        Summary expected = partial(payments).finish();

        // Identity: a + empty = a.
        Summary withEmpty = partial(payments)
            .merge(new Stats()).finish();
        require(expected.equals(withEmpty),
                "Identity law failed");

        List<Payment> a = payments.subList(0, 1);
        List<Payment> b = payments.subList(1, 3);
        List<Payment> c = payments.subList(3, payments.size());

        // Tạo containers MỚI cho mỗi cây để
        // không tái sử dụng các object đã bị merge.
        Summary leftTree = partial(a)
            .merge(partial(b))
            .merge(partial(c))
            .finish();

        Summary rightTree = partial(a)
            .merge(partial(b).merge(partial(c)))
            .finish();

        require(expected.equals(leftTree),
                "Left-associative merge wrong");
        require(expected.equals(rightTree),
                "Right-associative merge wrong");

        require(!summaryCollector().characteristics()
                .contains(
                    Collector.Characteristics.IDENTITY_FINISH),
                "Stats->Summary cannot be identity finish");
    }

    public static void main(String[] args) {
        List<Payment> payments = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        // Chỉ kiểm tra phép cộng trên cùng currency USD.
        List<Payment> usdOnly = payments.stream()
            .filter(p -> p.currency().equals("USD"))
            .toList();
        checkCollectorLaws(usdOnly);

        Map<GroupKey, Summary> sequential =
            summarize(payments.stream());

        Map<GroupKey, Summary> parallel =
            summarize(payments.parallelStream());

        require(sequential.equals(parallel),
                "Parallel and sequential differ");

        Summary aUsd = sequential.get(
            new GroupKey("A", "USD"));
        require(aUsd != null
                && aUsd.count() == 2
                && aUsd.sum().compareTo(
                    new BigDecimal("17.50")) == 0,
                "A/USD summary wrong");

        long totalCount = sequential.values().stream()
            .mapToLong(Summary::count)
            .sum();

        BigDecimal totalUsd = sequential.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("USD"))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal totalEur = sequential.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("EUR"))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(sequential.size() == 4,
                "Expected 4 groups");
        require(totalCount == 5,
                "Expected 5 events");
        require(totalUsd.compareTo(
                new BigDecimal("25.00")) == 0,
                "USD sum wrong");
        require(totalEur.compareTo(
                new BigDecimal("3.00")) == 0,
                "EUR sum wrong");

        System.out.println("Collector laws: PASS");
        System.out.println("groups=" + sequential.size());
        System.out.println("count=" + totalCount);
        System.out.println("USD=" + totalUsd);
        System.out.println("EUR=" + totalEur);
    }
}
~~~

### 13.2. Vì sao ví dụ này không khai báo CONCURRENT?

`Stats` chứa `long` và `BigDecimal` được cập nhật qua các trường mutable. Một `Stats` **không an toàn nếu nhiều threads đồng thời gọi `add` trên chính nó**. Collector vẫn có thể chạy an toàn trong parallel stream vì mỗi partial state được quản lý riêng rồi merge, không cần đánh dấu `CONCURRENT`.

### 13.3. Vì sao không khai báo IDENTITY_FINISH?

`Stats::finish` tạo record `Summary` từ state. `A=Stats` và `R=Summary` khác nhau, nên engine phải gọi finisher để trả đúng kiểu. Characteristic `IDENTITY_FINISH` ở đây là sai ngay cả khi phép tổng hợp cho kết quả số học đúng.

### 13.4. Tính kết hợp và dữ liệu có nhiều currency

`Stats.merge` tính count và sum **trong một nhóm**. Map grouping key có cả customer và currency, nên USD không bị cộng với EUR. Kiểm tra `Map.equals` so mappings chứ không đòi cùng iteration order, phù hợp với mục tiêu thử parallel correctness.

### 13.5. Kết quả kỳ vọng

~~~text
Collector laws: PASS
groups=4
count=5
USD=25.00
EUR=3.00
~~~

Đây là **kết quả dự kiến theo logic chương trình**, không phải log từ một lần chạy build/test. Đoạn code không chứa source replay duplicate; nếu e2 bị phát lại, count/sum sẽ tăng. Đó là giới hạn của phạm vi collector, không được dùng kết quả thử này để chứng nhận exactly-once khi checkpoint và sink chưa được thiết kế.

### 13.6. Chú ý về việc thử các luật

Phép kiểm tra trong chương trình chỉ là bộ kiểm thử minh họa với một input và hai cây merge. Nó **không thay thế** property-based testing với nhiều lengths, partitions, ordering, edge values, lỗi và conflict. Trong bước sau của pipeline học tập có thể bổ sung QA/compile/test thực tế; ở đây trọng tâm là cách viết và lập luận về invariant.

## 14. Java 17: xây Collector có CONCURRENT thật sự

`CONCURRENT` hợp lệ khi nhiều threads **có thể đồng thời gọi accumulator trên cùng container** mà không sai dữ liệu. Ví dụ dưới dùng `ConcurrentHashMap.merge` theo `GroupKey` và `BigDecimal` bất biến.

### 14.1. ConcurrentGroupSumExample.java

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.stream.Collector;

public class ConcurrentGroupSumExample {

    record Payment(
        String id, String customer,
        String currency, BigDecimal amount) {}

    record GroupKey(String customer, String currency) {}

    static Collector<
            Payment,
            ConcurrentHashMap<GroupKey, BigDecimal>,
            ConcurrentHashMap<GroupKey, BigDecimal>>
            concurrentSums() {

        return Collector.of(
            ConcurrentHashMap::new,

            // Thao tác cập nhật một key an toàn khi đồng thời.
            (map, p) -> map.merge(
                new GroupKey(p.customer(), p.currency()),
                p.amount(), BigDecimal::add),

            // Combiner vẫn phải đúng nếu có partial containers.
            (left, right) -> {
                right.forEach((key, amount) ->
                    left.merge(key, amount, BigDecimal::add));
                return left;
            },

            Collector.Characteristics.CONCURRENT,
            Collector.Characteristics.UNORDERED,
            Collector.Characteristics.IDENTITY_FINISH
        );
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Payment> input = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        var sequential = input.stream()
            .collect(concurrentSums());
        var parallel = input.parallelStream()
            .collect(concurrentSums());

        require(sequential.equals(parallel),
                "Parallel result differs");
        require(parallel.size() == 4,
                "Wrong group count");

        BigDecimal usd = parallel.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("USD"))
            .map(e -> e.getValue())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal eur = parallel.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals("EUR"))
            .map(e -> e.getValue())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(usd.compareTo(
                new BigDecimal("25.00")) == 0,
                "Wrong USD amount");
        require(eur.compareTo(
                new BigDecimal("3.00")) == 0,
                "Wrong EUR amount");

        System.out.println("Concurrent sums: PASS");
        System.out.println("USD=" + usd);
        System.out.println("EUR=" + eur);
    }
}
~~~

### 14.2. Vì sao có ba characteristics?

- **CONCURRENT:** `ConcurrentHashMap.merge` cập nhật an toàn từng key, value `BigDecimal` immutable; không mutate `ArrayList`/counter chung ngoài map.
- **UNORDERED:** phép tổng theo group với BigDecimal exact không cần first/last encounter order.
- **IDENTITY_FINISH:** `A=R=ConcurrentHashMap<GroupKey,BigDecimal>`, không có bước conversion bắt buộc.

Combiner vẫn dùng `merge`, không `putAll`. Dù một implementation hiện tại thường tích lũy vào shared map, không được viết combiner sai và mong nó không chạy.

### 14.3. Những bảo đảm không có

Kết quả Map vẫn **mutable**; không có atomic multi-key transaction, không dedup eventId, không tự checkpoint hay chống double count khi source replay. Với một hot key, concurrent merge có thể gây contention lớn; cần benchmark so với partial aggregation rồi merge.

### 14.4. Bẫy ConcurrentHashMap chứa ArrayList

~~~java
var groups = new java.util.concurrent.ConcurrentHashMap<
    GroupKey, java.util.ArrayList<Payment>>();

input.parallelStream().forEach(p ->
    groups.computeIfAbsent(
        new GroupKey(p.customer(), p.currency()),
        k -> new java.util.ArrayList<>())
    .add(p)); // SAI: ArrayList value không thread-safe.
~~~

`computeIfAbsent` có thể khởi tạo value an toàn theo key, nhưng `ArrayList.add` bên ngoài không được bảo vệ. Có thể dùng `groupingByConcurrent` với downstream collector theo đúng hợp đồng framework, hoặc dùng immutable per-key merge/lock có chủ đích.

## 15. Kiểm thử tính chất bằng nhiều phân hoạch và cây merge

Chỉ chạy `parallelStream()` một lần không chứng minh collector đúng: implementation có thể chọn một cây không kích hoạt bug.

### 15.1. Phân hoạch cùng một nguồn

~~~text
[e1,e2,e3,e4,e5]

[e1,e2] | [e3,e4,e5]

[e1] | [e2,e3] | [e4,e5]

[e1] | [e2] | [e3] | [e4] | [e5]
~~~

Với **mỗi phân hoạch**, tạo accumulator mới cho mỗi phần, fold input bằng accumulator, rồi merge theo các cây hợp lệ. Với collector **ordered**, giữ thứ tự các partitions; với `UNORDERED` có thể thử thêm permutations.

### 15.2. Tạo state mới cho mỗi phép thử

Sai:

~~~java
var left = combine(combine(a, b), c);
var right = combine(a, combine(b, c));
~~~

Nếu combiner mutate `a` hay `b`, nhánh thứ hai dùng state đã bị sửa nên test không công bằng. Gọi `supplier` và tích lũy lại những partials cho **mỗi cây**. `CollectorLawExample` minh họa cách này qua `partial(...)`.

### 15.3. Property harness khái niệm

~~~text
expected = finish(fold(all, newAccumulator()))

for each legalPartitioning:
  for each legalMergeTree:
    partials = foldEachPartitionWithFreshAccumulators()
    actual = finish(combineTree(partials))
    assertEquivalent(expected, actual)
~~~

So List theo đúng thứ tự, Set theo membership, Map theo key/value, và BigDecimal theo scale/rounding policy. Kiểm tra thêm empty/singleton, null, conflict, overflow, các nhóm lệch lớn.

### 15.4. Identity hai hướng và empty partitions

~~~text
combine(a, empty) tương đương a
combine(empty, a) tương đương a
~~~

Các collector sum/count/list concatenation thông thường phải thỏa hai chiều. `supplier` có count=1 hoặc combiner chỉ xử lý nonempty left có thể sai với một số partitionings.

### 15.5. Stress là cách tìm lỗi, không phải chứng minh

Chạy nhiều lần với `IntStream.range(0,100_000).parallel()`, so exact count và sum; thay parallelism/partitioning để phát hiện alias/race. Nhưng stress pass không thay thế việc chứng minh identity, associativity, correct characteristics và checking domain invariants.

### 15.6. Kiểm tra thêm failure boundaries

- Input null/key không hợp lệ, equality/hashCode và composite group key.
- Số lớn overflow `long`, `BigDecimal` precision/scale.
- Finisher immutable summary; không leak mutable accumulator.
- I/O-backed Stream được đóng bằng try-with-resources nếu collect ném exception.
- Business IDs trùng nhưng payload khác; không được âm thầm loại.
- Đối soát group counts và sums theo từng currency, không chỉ grand total.

## 16. Các bẫy làm mất tính kết hợp hoặc đúng nghiệp vụ

### 16.1. Rounding trong partial sums

`BigDecimal.add` mặc định exact, nhưng dùng `MathContext` giới hạn precision/rounding ở từng bước có thể khiến kết quả phụ thuộc cây merge. Với tiền, quy định currency scale, giữ exact minor units hoặc exact BigDecimal rồi mới làm tròn ở đầu ra nếu phù hợp.

### 16.2. Phép cộng double không kết hợp tuyệt đối

~~~text
(1e16 + -1e16) + 1.0 = 1.0
1e16 + (-1e16 + 1.0) = 0.0
~~~

Do floating-point rounding, sequential/parallel có thể khác vài bits. Test theo numeric tolerance/contract khi dùng `double`, đồng thời xét NaN/infinity/signed zero.

### 16.3. Combiner chỉ giữ left

~~~java
(left, right) -> left // SAI: bỏ right partial.
~~~

Sequential trên một container có thể không gọi combiner nên trông đúng. Manual partition/merge test sẽ phát hiện record bị mất.

### 16.4. Combiner mới phải chứa đủ contributions

Combiner có thể tạo object mới thay vì mutate left, nhưng phải giữ đầy đủ data/meta của hai inputs. Với Map, `putAll` có thể ghi đè summary cùng key, còn `Map.merge` theo quy tắc kết hợp mới chính xác.

### 16.5. “First/last” dựa vào scheduling

`(left,right)->right` không định nghĩa business newest trong parallel/unordered stream. Chọn winner theo source revision, log position và tie-breaker có thẩm quyền; nếu cùng revision khác payload phải có conflict policy.

### 16.6. Comparator thiếu tie-breaker

`TreeSet<Event>` với comparator chỉ theo timestamp có thể bỏ một trong hai events cùng timestamp, khác ID. Dùng List.sort hoặc comparator thêm eventId nếu cần giữ cả hai.

### 16.7. Caller mutate result sau collect

~~~java
var result = input.stream().collect(
    java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
result.clear(); // Có thể phá report snapshot.
~~~

Nếu cần bảo toàn kết quả sau validation, dùng defensive copy/immutable result. `List.copyOf` không deep-copy các element mutable.

### 16.8. Toán học đúng không đồng nghĩa external effect đúng một lần

Sum associative không làm email/payment APIs trở thành idempotent. Không đặt external side effects trong collector accumulator/combiner; tách sink stage với commit/replay policy.

## 17. Chẩn đoán: lỗi Collector biểu hiện thế nào trong production?

| Triệu chứng | Nguyên nhân đáng nghi | Kiểm tra nên làm |
| --- | --- | --- |
| Sequential đúng, parallel mất records | Combiner bỏ một partial | Partition + nhiều merge trees |
| Parallel có nhiều records hơn input | Shared supplier state hoặc partial replay | Kiểm tra alias/partial ID |
| Count thay đổi mỗi lần chạy | Concurrent mutation không an toàn | Stress, thread-safety review |
| Key counts đúng, tổng tiền sai | Rounding, currency key thiếu, overflow | So per-key sum, BigDecimal scale |
| Một key nhiều updates bị thiếu | Nested ArrayList/HashMap value race | Per-key concurrent merge test |
| Input rỗng nhưng count > 0 | Supplier không có identity đúng | Empty/identity property |
| ClassCastException sau collect | IDENTITY_FINISH sai, A khác R | Kiểm tra finisher/characteristics |
| Finisher kiểm toán không chạy | Đánh dấu IDENTITY_FINISH sai | Gỡ characteristic và tách audit |
| Kết quả first/last không ổn định | UNORDERED sai hoặc arrival-time policy | Encounter order/revision tests |
| List đảo thứ tự khi parallel | Combiner prepend hoặc UNORDERED | Ordered partition tests |
| Sai sau khi tăng worker threads | Shared static state ngoài accumulator | Instrument supplier identity |
| Sai khi K rất lớn | OOM, GC pressure, partial map explosion | Memory/cardinality load tests |
| Tổng đúng nhưng ID tập hợp sai | Missing + duplicate cùng amount | Identity reconciliation |
| Retry tăng gấp đôi totals | Không dedup partial/event effects | Durable ledger/checkpoint |
| Job cancel nhưng DB vẫn ghi | Side effect async ngoài Collector | Inflight + status reconciliation |

### 17.1. Metrices cần đo

- `collector_input_occurrences_total`: số phần tử đã chảy qua pipeline sau filter.
- `collector_accumulator_calls`: hữu ích đo overhead nhưng **không là business effect count** nếu có transformations.
- `collector_supplier_calls`, `collector_combiner_calls`: phát hiện chiến lược chia/merge đang thay đổi.
- `collector_distinct_keys` và `collector_max_group_size`: cardinality, hot key.
- `collector_state_bytes`, `collector_heap_peak`, `collector_gc_pause_seconds`: giới hạn tài nguyên.
- `collector_conflicts_total`, `collector_invalid_key_total`, `collector_overflow_total`: lỗi business/numeric.
- `collector_reconciliation_mismatch_total`: kết quả lệch baseline.
- `partial_replays_suppressed_total`: bảo vệ gộp partial giữa attempts, **không phải** tính chất của local combiner.

Không đưa raw event ID, email hoặc dữ liệu nhạy cảm vào metric labels có cardinality lớn. Có thể lưu references cần audit trong hệ có phân quyền/retention riêng.

### 17.2. Kết quả đúng phải có định nghĩa rõ

Một `HashMap` khác iteration order với `LinkedHashMap` chưa chắc là sai nếu bài toán chỉ cần mapping. Ngược lại, báo cáo đòi hiển thị sorted-by-time thì cùng tập records nhưng thứ tự khác **là sai**. Đặt oracle theo business semantics, không so object identity hay thứ tự tùy ý.

### 17.3. Đừng coi bộ đếm supplier là số partitions

Stream implementation có thể tạo nhiều accumulator containers hơn số partitions logic của batch; việc thay CPU, kích thước input, spliterator hoặc chiến lược thực thi có thể thay số lần gọi. Supplier phải đúng với **mọi số lần tạo state hợp lệ**, không phụ thuộc một cấu hình cố định.

## 18. Batch, Stream API và giới hạn tài nguyên

### 18.1. Collect không tự bounded

~~~java
// Có thể OOM với input rất lớn.
var lines = java.nio.file.Files.readAllLines(path);
var report = lines.stream().collect(myCollector);
~~~

`path` và `myCollector` là biến ứng dụng. Nếu input có 10 triệu records, `readAllLines` materialize nguồn vào RAM trước khi collector bắt đầu. Với file lớn, dùng reader/cursor và bounded batches; có thể giữ `Map<GroupKey,Summary>` theo K keys thay vì giữ `Map<GroupKey,List<Row>>` theo N records.

### 18.2. K gần N vẫn nguy hiểm

Nếu 10 triệu rows có 10 triệu GroupKeys khác nhau, một `Map<Key,Summary>` là O(K) nhưng vẫn có thể vượt RAM. Tính overhead của String/BigDecimal/HashMap entries, số concurrent partials, combiner copies và GC. Cần quota `maxBatchBytes`, `maxDistinctKeys`, spill/external sort hoặc state store.

### 18.3. Hot keys và concurrent contention

Một key nhận 60% input có thể bị tranh chấp trên cùng `ConcurrentHashMap.merge`. Nếu phép gộp associative, local partial aggregation rồi merge có thể hiệu quả hơn shared concurrent update. Benchmark throughput, tail latency, CPU contention và heap với phân phối keys thực tế.

### 18.4. Đóng I/O-backed Stream

`collect` tiêu thụ Stream nhưng **không tự gọi `Stream.close()`**. Với `Files.lines`, phải dùng TWR:

~~~java
try (java.util.stream.Stream<String> source =
        java.nio.file.Files.lines(path)) {

    var counts = source
        .filter(line -> !line.isBlank())
        .collect(java.util.stream.Collectors.groupingBy(
            line -> line,
            java.util.stream.Collectors.counting()));

    consume(counts);
}
~~~

`path` và `consume` thuộc ứng dụng. Nếu collector ném exception, TWR vẫn đóng reader. Nếu tạo Stream bằng `StreamSupport` trên một resource-owning Iterator, cần `onClose` đóng upstream.

### 18.5. Backpressure là nhiệm vụ ngoài Collector

Nếu source vào 8.000 events/s nhưng sink xử lý được 3.000/s, pending buffer sẽ tăng nếu không có điều tiết. `Collector` không cấp demand/credits, không giới hạn queue và không tự checkpoint. Bounded batches, source pause, inflight limits và retry backoff phải nằm ở pipeline orchestration.

### 18.6. Đóng collector state không đồng nghĩa output đã commit

Sau collect, Map trong RAM có thể đã đúng nhưng worker crash trước khi publish. Nếu source checkpoint đã tiến, output có thể mất. Nếu output đã commit trước checkpoint, replay có thể phát lại output; cần idempotency/versioned manifest. Không xóa state chỉ vì collector finished khi downstream còn chưa xác nhận durability.

## 19. Streaming, CDC và hệ phân tán: phép gộp cần danh tính và vòng đời

### 19.1. Associative không đồng nghĩa replay-safe

~~~text
micro-batch 1: A/USD {count=2,sum=17.50}
micro-batch 2: A/USD {count=1,sum=2.50}

merge đúng: A/USD {count=3,sum=20.00}

micro-batch 1 retry và được áp dụng lần nữa:
merge naive: A/USD {count=5,sum=37.50} -> SAI
~~~

`Stats.merge` vẫn thỏa associativity; lỗi ở đây là **gộp cùng partial identity hai lần**. Cần stable `partialId`, source version/range, dedup/checkpoint hoặc transactional apply. Không dùng attemptId ngẫu nhiên để thay logical identity khi muốn chống replay.

### 19.2. CDC INSERT/UPDATE/DELETE không chỉ là cộng thêm

Một `Collector` tính summary trên snapshot; incremental materialized view phải hiểu:

- INSERT: cộng contribution mới.
- UPDATE: retract `before` khỏi group/window cũ, add `after` vào group/window mới.
- DELETE: retract contribution hiện hành.
- Replay: không apply cùng change ID/revision hai lần.
- Out-of-order: so source log position/revision và conflict policy.

Không áp dụng mỗi `after` như một INSERT mới, vì update có thể làm double count hoặc để contribution ở sai group.

### 19.3. Event-time window và late correction

~~~text
Window [10:00,10:05), A/USD:
 v1 = {count=1, sum=10.00}

Late e2 amount=5.00 thuộc cùng window:
 v2 = {count=2, sum=15.00}
~~~

Nếu sink nhận **snapshot v2**, cần thay v1, không cộng 10+15. Nếu sink nhận delta, cần correction ID/retraction. `Collector` không tự có watermark, allowed lateness, state TTL hay output revision protocol.

### 19.4. Phân tán cần shuffle, merge và owner

~~~text
Worker-A -> Map<GroupKey,Stats> partial A
Worker-B -> Map<GroupKey,Stats> partial B
Worker-C -> Map<GroupKey,Stats> partial C
     |
     v
repartition / shuffle / merge by key
     |
     v
final Map<GroupKey,Summary>
     |
     v
idempotent/transactional publication
~~~

`Collector.combiner` mô tả kết hợp accumulator trong **một Java Stream**. Nhiều JVM cần network exchange, partition ownership, serialization/schema version, checkpoint, retries, fencing và sink commit protocol. `parallelStream()` không thay thế distributed engine.

### 19.5. Tính kết hợp khác tính giao hoán

List concatenation associative nhưng không commutative:

~~~text
[A]+[B] = [A,B]
[B]+[A] = [B,A]
~~~

Trong distributed jobs, không được ghép các partition outputs theo thời gian hoàn thành nếu business cần source/global order. Với sum/count cùng key, order không quan trọng theo numeric policy, nhưng vẫn cần idempotency cho partial replays.

### 19.6. Fencing và schema evolution

Nếu group key schema, Unicode normalization, comparator hoặc hash partition plan thay đổi, checkpoint state cũ có thể không còn tra đúng. Khi rebalance, owner cũ có request chưa hoàn tất; sink cần generation/version guard nếu stale writes có thể ghi đè owner mới.

### 19.7. Đảm bảo kết quả tới đâu?

Một collector đúng toán học không tự bảo đảm exactly-once end-to-end. Khi sink commit trước source checkpoint, replay có thể lặp; nếu checkpoint trước sink commit, có thể mất. Chỉ gọi “exactly once” sau khi đã định nghĩa rõ phạm vi source, state, sink và có idempotency/transaction/reconciliation phù hợp.

## 20. Ma trận kiểm thử tính kết hợp, state và Characteristics

Một collector không đạt yêu cầu chỉ vì “chạy được” trên một danh sách nhỏ. Ma trận dưới đây tách **luật đại số**, **an toàn mutable state**, **lời hứa Characteristics**, **tính đúng kết quả**, **hiệu năng** và **khả năng phục hồi**.

| Mã | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Supplier tạo accumulator rỗng | Count=0, sum=0 theo policy |
| T02 | Empty input qua collect | Có result rỗng hợp lệ |
| T03 | Supplier tạo hai containers | Hai objects không chia mutable state |
| T04 | Supplier trả mutable singleton | Test phải phát hiện alias |
| T05 | Supplier tạo wrapper mới nhưng shared inner List | Phát hiện nested alias |
| T06 | Accumulator thêm một record | Count/sum tăng đúng một occurrence |
| T07 | Accumulator nhận null record | Reject/quarantine theo contract |
| T08 | Accumulator nhận amount null | Không coi là zero âm thầm |
| T09 | Long count gần overflow | Math.addExact báo lỗi |
| T10 | BigDecimal scale 2 | Sum đúng policy tiền tệ |
| T11 | Một group chỉ chứa một record | Summary đúng |
| T12 | GroupKey(customer,currency) bằng nhau | Map chọn cùng group |
| T13 | Keys (AB,C) và (A,BC) | Không ghép thành một group |
| T14 | Mutable key sau HashMap.put | Test phát hiện lookup sai |
| T15 | Empty state combine vào right | Kết quả tương đương right |
| T16 | Nonempty state combine với empty | Kết quả tương đương original |
| T17 | Supplier khởi tạo count=1 | Identity test fail |
| T18 | Partial count/sum trên 3 partitions | Tổng giữ đủ records |
| T19 | Left-associative merge tree | Tương đương sequential oracle |
| T20 | Right-associative merge tree | Tương đương sequential oracle |
| T21 | Balanced merge tree | Tương đương oracle |
| T22 | Combiner trả left, bỏ right | Test phát hiện mất contribution |
| T23 | Combiner trả right, bỏ left | Test phát hiện mất contribution |
| T24 | Combiner dùng Map.putAll với keys trùng | Test phát hiện overwrite partial |
| T25 | Combiner gộp cùng key bằng Summary.merge | Tổng đúng |
| T26 | Combine với left/right empty | Không tạo fake record |
| T27 | Combine List A,B,C theo các cây | Giữ encounter order |
| T28 | Đảo partition order của ordered List | Không coi là cùng kết quả ordered |
| T29 | Trừ được dùng như combiner | Associativity test fail |
| T30 | Average-of-averages khác sizes | Phải gộp sum/count, ra 19 |
| T31 | BigDecimal add exact không rounding giữa chừng | Tổng nhất quán |
| T32 | BigDecimal có MathContext nhỏ trong mỗi partial | Có test chứng minh rounding/order risk |
| T33 | Double 1e16, -1e16, 1 | Có sai biệt do floating-point order |
| T34 | Sum có NaN/Infinity | Numeric policy được thực thi |
| T35 | Finisher tạo Summary record | Result đúng kiểu immutable |
| T36 | Finisher trả mutable Stats trực tiếp khi API hứa Summary | Test từ chối |
| T37 | Finisher làm side effect nhưng có IDENTITY_FINISH | Test phát hiện khai báo sai |
| T38 | Collector.of không finisher, trả ArrayList | IDENTITY_FINISH hợp lệ |
| T39 | Collector Stats→Summary | Không có IDENTITY_FINISH |
| T40 | collectingAndThen tạo List.copyOf | Không hứa identity finisher |
| T41 | `List.copyOf` với mutable elements | Test phát hiện shallow immutability |
| T42 | `CONCURRENT` trên ArrayList.add | Race/contract violation bị phát hiện |
| T43 | Non-CONCURRENT ArrayList collector trên parallel Stream | Đúng khi state riêng/merge đúng |
| T44 | Shared static Map trong accumulator non-concurrent | Test phát hiện race ngoài A |
| T45 | Accumulator async mutate A sau return | Test phát hiện ownership violation |
| T46 | ConcurrentHashMap.merge theo key | Per-key sum chính xác |
| T47 | ConcurrentHashMap values là shared ArrayList | Test phát hiện unsafe value |
| T48 | LongAdder.sum giữa concurrent updates | Không coi là atomic snapshot |
| T49 | Collector tuyên bố CONCURRENT nhưng finisher sai type | Test phát hiện lỗi độc lập |
| T50 | ConcurrentCollector không dùng combiner trong một run | Combiner vẫn phải được chứng minh |
| T51 | Collector UNORDERED với sum/count | Không thay đổi theo permutations |
| T52 | Collector UNORDERED với first-seen semantics | Test phát hiện sai characteristic |
| T53 | LinkedHashSet giữ first encounter order | Không khai báo unordered khi cần order |
| T54 | ToSet không bảo đảm iteration order | Chỉ so membership |
| T55 | ToMap theo authoritative revision | Merge độc lập arrival order |
| T56 | Latest chọn vế right bất chấp revision | Test phát hiện sai business policy |
| T57 | Cùng revision nhưng payload khác | Conflict rõ ràng |
| T58 | TreeSet comparator chỉ timestamp | Phát hiện key collapse |
| T59 | Comparator có timestamp + ID | Giữ events khác nhau |
| T60 | Collector `IDENTITY_FINISH` A khác R | Phát hiện ClassCastException/contract bug |
| T61 | Identity finisher trả mutable Map | Caller biết mutable contract |
| T62 | Immutable report snapshot bị caller sửa | Mutation bị chặn hoặc data copied |
| T63 | `Collectors.groupingByConcurrent` kết quả | Per-key value đúng, không dựa order |
| T64 | `toConcurrentMap` với null key | Policy reject/null validation |
| T65 | Ordered Stream và collector UNORDERED | Không suy required encounter order |
| T66 | Stream.unordered trên ordered source | Test xác định mất order guarantee phù hợp |
| T67 | Sequential vs parallel CollectorLawExample | Maps bằng nhau theo key/value |
| T68 | ConcurrentGroupSumExample sequential vs parallel | Map sums bằng nhau |
| T69 | Demo A/USD | Count=2, sum=17.50 |
| T70 | Demo USD | 25.00 |
| T71 | Demo EUR | 3.00 |
| T72 | Demo tổng groups | 4 |
| T73 | Demo tổng counts | 5 |
| T74 | Thêm replay exact e2 vào input | Local collector đếm thêm nếu chưa dedup |
| T75 | Exact dedup trước collect | Count không tăng sau replay |
| T76 | Same eventId khác amount | Không âm thầm coi exact duplicate |
| T77 | Distinct count từ hai workers có ID giao nhau | Không cộng mù quáng local distinct counts |
| T78 | Một micro-batch partial publish hai lần | Stable partial ID ngăn double merge |
| T79 | CDC UPDATE đổi group A→B | Retract A, add B |
| T80 | CDC DELETE | Retract contribution hiện hành |
| T81 | Late event sửa window đã publish | Result version/correction đúng |
| T82 | Source checkpoint trước sink commit rồi crash | Test phát hiện lost-effect risk |
| T83 | Sink commit trước checkpoint rồi replay | Idempotent effect/output |
| T84 | One hot key chiếm đa số input | Đo contention/skew |
| T85 | Group cardinality K gần N | Memory budget cảnh báo |
| T86 | Stream Files.lines collect ném lỗi | TWR vẫn đóng reader |
| T87 | Parallel Stream làm external API call trong accumulator | Test phát hiện duplicate/retry/safety risk |
| T88 | Worker rebalance, owner cũ tiếp tục ghi | Fencing chặn stale writes |
| T89 | Schema/partition plan đổi giữa deploy | Migrate state/checkpoint hoặc reject |
| T90 | Tổng đúng nhưng tập event IDs sai | Identity reconciliation phát hiện |

### 20.1. Bộ kiểm tra các bất biến cơ bản

Với dữ liệu của `CollectorLawExample`, có đúng 5 logical events thuộc đúng một group trên mỗi event:

\[
N_{\mathrm{events}}
=
\sum_{\mathrm{groups}} count(g)
=
2+1+1+1=5.
\]

Với từng currency:

\[
\mathrm{USD} = 10.00+5.00+7.50+2.50 = 25.00,
\]

\[
\mathrm{EUR}=3.00.
\]

Không cộng USD và EUR vào một tổng tiền không có nghĩa nếu chưa có chính sách tỷ giá. Nếu bổ sung một occurrence e2 replay, số **source occurrences** thành 6 nhưng số **logical events** vẫn 5 chỉ khi có bước dedup đúng event identity và payload contract. Collector sum/count tự thân không biết đâu là replay.

### 20.2. Test cả state equivalence và result equivalence

- State `Stats` có thể chứa references/fields mutable; không nên so `==` để kiểm tra đúng.
- `Summary` là record, có `equals` theo components; với BigDecimal cần scale policy rõ.
- Map output so bằng `Map.equals` theo mappings; đừng so thứ tự duyệt HashMap.
- Set output so membership, không so array được tạo từ iteration order.
- Ordered List phải so cả phần tử lẫn thứ tự.
- Nếu dùng double, áp dụng numeric tolerance, không tự chứng nhận same-bit behavior.

### 20.3. Fault tests bổ sung sau kiểm thử Collector

Các luật đại số đúng chưa đủ để quyết định kết quả production. Nên inject lỗi ở các ranh giới:

~~~text
source read
  -> validate
  -> accumulate
  -> combine
  -> finish
  -> staging output
  -> sink commit
  -> source checkpoint
  -> cleanup
~~~

Kiểm thử crash **trước và sau** sink commit/checkpoint; kiểm tra ID/version, không double apply partials và không mất data khi source chưa được checkpoint. Đo cả số state allocations, peak heap, K keys, hot group, lỗi close reader và thời gian merge.

## 21. Bài tập tình huống: thiết kế Collector cho DATA_PROCESSING

Giả sử một pipeline nhận dữ liệu thanh toán:

~~~text
Kafka payments + CSV backfill + Orders CDC
  -> parse/normalize
  -> dedup events
  -> join orders
  -> collect per (customer,currency,window)
  -> publish reports
  -> checkpoint source/state
~~~

Điều kiện:

- 8.000 events/s từ Kafka, CSV backfill 10 triệu occurrences.
- Một event có thể replay sau crash; cùng ID có thể có payload conflict.
- Có nhóm chiếm 60% dữ liệu, một số nhóm chỉ có 1 event.
- Report theo currency, event-time window và được phép late corrections.
- Job scale từ 4 lên 8 workers, có rebalance và retry một partial.
- Kết quả tài chính không được nhân đôi; sink DB có rate limit.
- Mỗi worker có RAM giới hạn, không thể giữ toàn bộ input trong List.

### 21.1. Yêu cầu về thiết kế

1. Xác định input identity: `(sourceSystem,eventId)`, record key và group key.
2. Chọn accumulator state đủ để tính count/sum/average chính xác.
3. Chứng minh identity của state trống và phép combine.
4. Kiểm tra associativity bằng ít nhất ba cách phân hoạch và hai cây merge.
5. Giải thích vì sao trung bình của trung bình là sai với các partition sizes khác nhau.
6. Viết collector trả immutable `Summary`, xác định `IDENTITY_FINISH` có được khai báo không.
7. Viết collector trả `ConcurrentHashMap`, chứng minh từng lời hứa `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH`.
8. Cho ví dụ collector **non-CONCURRENT** vẫn dùng đúng với `parallelStream`.
9. Tạo anti-pattern có supplier singleton và giải thích lỗi alias/race.
10. Tạo anti-pattern dùng `Map.putAll` để merge partials cùng key.
11. Chọn nguyên tắc sort nếu report cần global order; phân biệt associative và commutative.
12. Dùng `BigDecimal` hoặc minor units, định nghĩa scale/rounding/overflow.
13. Thiết kế cách nhận diện replay partial theo stable ID, không dùng đúng một combiner làm chống lặp.
14. Mô tả UPDATE và DELETE cần retract/update materialized state ra sao.
15. Định nghĩa watermark/late-correction version cho event-time window.
16. Thiết kế bounded micro-batches, spill/state store và backpressure khi K lớn.
17. Đề xuất dashboard metrics `collector_state_bytes`, `max_group_size`, `source_lag`, `partial_replays_suppressed`.
18. Kiểm tra xử lý crash giữa sink commit và source checkpoint.
19. Chỉ ra owner của source state, output manifest và durable ledger khi rebalance.
20. Đối soát theo event IDs, group keys, count/sum và output versions.

### 21.2. Bài tập Java mở rộng

Từ `CollectorLawExample` và `ConcurrentGroupSumExample`:

1. Thêm `sourceSystem` và dedup bằng `Map<EventKey,Payment>` trước collect.
2. Tạo input có exact duplicate và conflicting duplicate, thử hai policy.
3. Tự viết property harness sinh các partitionings liên tiếp của một List.
4. Thử combiner `(left,right)->left` và xác nhận test fail.
5. Thử supplier singleton/shared inner list và stress với parallel stream.
6. Thử một Sum/Count có `LongAdder`, đọc `sum()` khi updates vẫn chạy để thấy giới hạn snapshot.
7. Thêm property test cho empty input, singleton và input toàn cùng group.
8. Tạo `TreeMap` output có comparator đúng để làm sorted report.
9. Thêm accumulating nhiều currency và đảm bảo không trộn USD/EUR.
10. Thay `Stats::finish` bằng `List.copyOf`/domain record và kiểm tra tính bất biến đúng phạm vi.
11. Xóa `CONCURRENT` khỏi collector ConcurrentHashMap, kiểm tra vẫn đúng nhưng đặc tính/tối ưu khác.
12. Gắn `CONCURRENT` sai cho ArrayList để minh họa race (chỉ trong môi trường thử nghiệm).
13. So sequential/parallel với 100.000 records và giới hạn memory.
14. Tạo benchmark một hot key so với uniform K groups.
15. Mô phỏng partial ID bị replay và triển khai dedup trong sink state.
16. Giả lập late event sửa window v1 sang v2, xác minh output không cộng snapshot hai lần.

### 21.3. Gợi ý cách đánh giá

| Tiêu chí | Bằng chứng mong đợi |
| --- | --- |
| Luật Collector | Unit/property tests cho empty/identity/associativity |
| Concurrency | Shared-A stress và phân tích atomicity/ownership |
| Characteristics | Lời hứa khớp implementation, không dùng cờ “cho nhanh” |
| Tính đúng nghiệp vụ | Reconciliation per ID, group, currency và revision |
| Tài nguyên | Bounded K/N/inflight, measured heap/GC/latency |
| Phục hồi | Replay-safe partial ID, checkpoint/sink commit, fencing |

## 22. Checklist trước khi triển khai Collector tùy biến

- [ ] Đã định nghĩa `T`, `A`, `R` và rõ ràng kiểu nào mutable.
- [ ] Supplier tạo container trống thực sự và độc lập cho mỗi lần gọi.
- [ ] Không có singleton, nested alias hoặc static mutable state ngoài accumulator.
- [ ] Accumulator cập nhật đúng một occurrence đang duyệt theo business policy.
- [ ] Không gửi external effects trong accumulator/combiner/finisher.
- [ ] Combiner gộp đủ cả hai partials, không chỉ trả một bên.
- [ ] Với Map, gộp các values của keys trùng bằng phép đúng, không `putAll` mù quáng.
- [ ] State trống thỏa identity và empty input có nghĩa rõ.
- [ ] Phép gộp có associativity theo equivalence đã định nghĩa.
- [ ] Nếu output ordered, combiner giữ encounter order trong những cây hợp lệ.
- [ ] Không nhầm associativity với commutativity.
- [ ] Với min/max/latest, comparator và tie-breaker đầy đủ.
- [ ] Với average, giữ sum/count và chia ở cuối.
- [ ] Với tiền, không trộn currency, kiểm tra scale/rounding và overflow.
- [ ] Không đánh dấu CONCURRENT trừ khi cùng A chịu concurrent accumulator đúng.
- [ ] Non-concurrent collector trên parallel Stream dùng containers độc lập/thread confinement.
- [ ] Không nhầm ConcurrentHashMap thread-safe với nested ArrayList thread-safe.
- [ ] Không dùng LongAdder.sum làm atomic snapshot khi updates đang diễn ra.
- [ ] Không đánh dấu UNORDERED khi business cần first/last encounter order.
- [ ] Không suy `stream.unordered()` và `Collector.UNORDERED` là cùng một thứ.
- [ ] Không đánh dấu IDENTITY_FINISH nếu finisher cần chuyển type/kiểm tra/copy/log.
- [ ] Đã phân biệt mutable result và immutable domain snapshot.
- [ ] Kiểm tra characteristics của collector đang dùng, kể cả downstream wrappers.
- [ ] Đã test nhiều partitionings và cây merge với state mới mỗi lần.
- [ ] Đã test empty, singleton, duplicate/conflict, null, numeric extremes và skew.
- [ ] Đã so sequential/parallel và kiểm tra output equivalence đúng miền.
- [ ] Đã chạy stress nếu `CONCURRENT` được khai báo, nhưng không coi stress là proof.
- [ ] Đã đo N/K/max group size/peak heap/GC và đặt budgets.
- [ ] Source lớn đọc theo bounded batches, không materialize vô hạn.
- [ ] I/O-backed Stream được đóng trong try-with-resources.
- [ ] Streaming/CDC có checkpoint, state TTL, watermark và correction semantics riêng.
- [ ] Partial retries có identity/idempotency, không cộng lại vô điều kiện.
- [ ] Distributed group-by có repartition, merge, owner và schema/plan version.
- [ ] Output commit và source checkpoint được đồng bộ theo contract phù hợp.
- [ ] Đã đối soát ID, count/sum theo currency và output revision sau crash/replay.
- [ ] Không tuyên bố exactly-once ngoài phạm vi đã có cơ chế bảo đảm.

**Kết luận:** **Kiểm tra tính kết hợp, trạng thái dùng chung và `Collector.Characteristics`** là bước bảo đảm một Collector không chỉ chạy được trên Stream tuần tự mà còn giữ đúng ngữ nghĩa trước những cách phân hoạch, kết hợp và thực thi song song hợp lệ. Một collector tin cậy cần **supplier tạo state độc lập, accumulator không gây side effects ngoài phạm vi, combiner thỏa identity/associativity, finisher đúng kiểu và đặc tính `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` được khai báo trung thực**. Với DATA_PROCESSING, những điều đó phải đi kèm **kiểm thử nhiều cây merge, đối soát theo khóa/currency/event identity, giới hạn bộ nhớ và giao thức replay/checkpoint/sink commit**: đúng đại số trong JVM không tự tương đương đúng một lần business effect trong batch, streaming hay hệ phân tán.
