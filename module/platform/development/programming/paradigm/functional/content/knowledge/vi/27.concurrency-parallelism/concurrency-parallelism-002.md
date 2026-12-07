# Phân biệt an toàn luồng, tính xác định và khả năng chạy song song

Lập trình hàm thường được nhắc đến cùng khả năng xử lý song song: dữ liệu bất biến, hàm thuần và phép hợp thành có thể giảm nhiều rủi ro do chia sẻ trạng thái. Nhưng ba khái niệm **an toàn luồng** (*thread safety*), **tính xác định** (*determinism*) và **khả năng chạy song song** (*parallelizability*) **không đồng nghĩa với nhau**.

Một bộ đếm dùng `AtomicInteger` có thể **an toàn luồng** nhưng thứ tự các luồng nhận giá trị đếm là **không xác định**. Một hàm tính tổng bằng vòng lặp đơn luồng có thể cho kết quả **xác định** nhưng phiên bản sử dụng chung biến tích lũy khi chạy song song lại **không an toàn**. Một thuật toán có thể **phân rã thành các tác vụ song song** nhưng khóa bảo vệ một tài nguyên dùng chung khiến nó chạy chậm hơn tuần tự.

Chúng ta sẽ học cách xác định rõ **điều gì được bảo đảm**, **bảo đảm trong phạm vi nào** và **điều kiện nào cần thiết**. Trọng tâm là mô hình ngôn ngữ Java, Stream API, bất biến dữ liệu, tác dụng phụ và các luật đại số của phép gộp — không chỉ là cách gọi `parallelStream()`.

Bài thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**, nhằm hỗ trợ tư duy về pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation, Functor/Monad và đánh đổi khi thiết kế phần mềm theo phong cách hàm.

> **Phiên bản minh họa:** Ví dụ Java dùng Java 17 trở lên, với `record` và `Stream.toList()`. Một vài ví dụ dùng API từ Java 8. Mỗi khối mã có thể được xem là ví dụ độc lập nếu tên biến, lớp hoặc import trùng nhau. Kết quả phụ thuộc lịch chạy được ghi rõ là **không được bảo đảm**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác **thread safety**, **determinism** và **parallelizability** theo hợp đồng quan sát được.
2. Chỉ ra một chương trình **an toàn nhưng không xác định**, **xác định khi tuần tự nhưng không an toàn khi đồng thời**, hoặc **đúng khi chạy song song nhưng không nhanh hơn**.
3. Phân biệt **race condition**, **data race**, **atomicity**, **visibility**, **happens-before**, **linearizability** và thứ tự thực thi.
4. Giải thích vì sao **hàm thuần**, **đầu vào bất biến** và **quyền sở hữu trạng thái cục bộ** giúp dễ song song hóa mà không tự bảo đảm mọi yếu tố hiệu năng.
5. Viết Java Stream pipeline có `map`, `filter`, `reduce`, `collect` đúng với yêu cầu thứ tự và khả năng phân hoạch.
6. Chứng minh điều kiện **identity**, **associativity** và **compatibility** cho phép gộp kết quả của các nhánh song song.
7. Tránh mutable accumulator chia sẻ, callback có side effect, giả định sai về `forEach`/`findAny` và phép cộng `double`.
8. Chọn chiến lược tuần tự, song song, bất đồng bộ hoặc đồng bộ hóa dựa trên **độ đúng, khả năng quan sát và phép đo thực tế**.

## 2. Ba câu hỏi độc lập

Trước khi đánh giá một chương trình, hãy hỏi ba câu khác nhau:

| Khái niệm | Câu hỏi chính | Điều **không** được suy ra |
|---|---|---|
| **An toàn luồng** | Khi các thao tác được gọi đồng thời theo hợp đồng, trạng thái và bất biến có vẫn hợp lệ không? | Không bảo đảm các luồng chạy theo một thứ tự duy nhất |
| **Tính xác định** | Với cùng đầu vào, trạng thái ban đầu và môi trường đã quy định, kết quả quan sát có giống nhau qua các lần chạy không? | Không tự chứng minh an toàn trước mọi truy cập đồng thời |
| **Khả năng chạy song song** | Có thể chia công việc thành các phần thực hiện chồng lấp và kết hợp kết quả đúng không? | Không bảo đảm nhanh hơn, cũng không tự khiến code hiện tại an toàn luồng |

### Một ma trận ghi nhớ

| Trường hợp | An toàn luồng? | Kết quả xác định? | Có thể có tính song song? |
|---|---|---|---|
| Hàm `x -> x * x` trên từng số, không dùng state chung | Có, với đầu vào ổn định | Có, nếu dùng kết quả số nguyên có hợp đồng rõ | Có, các phần tử độc lập |
| Nhiều luồng gọi `AtomicInteger.incrementAndGet()` | Có cho phép tăng nguyên tử | **Thứ tự luồng nhận số** không xác định; tổng sau khi hoàn tất có thể xác định | Có thể gọi đồng thời, nhưng cạnh tranh trên một biến |
| Nhiều luồng ghi vào một `ArrayList` thường | Không | Không đáng tin cậy | Bài toán có thể phân rã, triển khai này sai |
| Vòng lặp tuần tự cộng dữ liệu bất biến | Không chia sẻ state giữa luồng nếu gọi độc lập | Có theo hợp đồng số học | Có thể thiết kế lại thành phép gộp song song |
| `parallelStream().map(pureFn).toList()` trên `List` có thứ tự | Có theo hợp đồng Stream và callback phù hợp | Giá trị và thứ tự kết quả có thể xác định | Có, nhưng chi phí runtime cần đo |
| Nhiều luồng ghi log vào bộ ghi an toàn luồng | Có thể an toàn về cấu trúc log | Thứ tự các bản ghi không nhất thiết xác định | Có thể, nhưng log có thể là nút nghẽn |

**Phạm vi quan sát cực kỳ quan trọng:** Một pipeline có thể bảo đảm *danh sách kết quả* giống nhau nhưng **không** bảo đảm *thứ tự in log* trong callback. Cùng một chương trình, có phần quan sát xác định và phần khác không xác định.

## 3. Đồng thời khác song song

**Concurrency (đồng thời)**: nhiều tác vụ có thể đang hoạt động trong cùng một khoảng thời gian; các bước của chúng có thể **xen kẽ**. Hệ thống một lõi CPU vẫn có thể xử lý đồng thời nhiều tác vụ nhờ chuyển lịch.

**Parallelism (song song)**: các phần việc thực sự **được thực thi đồng thời tại một thời điểm** trên các tài nguyên xử lý khác nhau.

~~~text
Đồng thời, xen kẽ:
Thời gian ───────────────────────────────>
Tác vụ A:  AAA       AAA        AAA
Tác vụ B:      BBB       BBB        BBB

Song song (minh họa hai bộ xử lý):
Thời gian ───────────────────────────────>
Lõi 1:    AAAAAAAA  AAAAAAAA
Lõi 2:    BBBBBBBB  BBBBBBBB
~~~

Một API trả `CompletableFuture` có thể giúp **diễn đạt công việc bất đồng bộ**, nhưng không mặc nhiên chứng minh tác vụ chạy cùng lúc trên hai lõi. Một `parallelStream()` có thể lên lịch nhiều nhánh, nhưng không cam kết luôn tạo ra khả năng tăng tốc hoặc chạy trên số luồng nhất định.

Phân biệt bốn tầng:

1. **Bài toán** có thể chia ra không?
2. **Thuật toán** có phép gộp đúng không?
3. **Triển khai** có an toàn trước truy cập đồng thời không?
4. **Môi trường thực thi** có đủ tài nguyên để chạy nhanh hơn không?

Nếu bỏ qua bất kỳ tầng nào, việc «bật parallel» có thể trở thành thay đổi khó kiểm soát.

## 4. An toàn luồng là hợp đồng về thao tác và bất biến

Một đối tượng **thread-safe** khi các thao tác được phép gọi đồng thời **giữ đúng hợp đồng** mà không yêu cầu người gọi tự đặt thêm đồng bộ ngoài những điều đã tài liệu hóa.

Ví dụ, với một bộ đếm:

- Sau mỗi lời gọi tăng thành công, giá trị phải tăng một đơn vị.
- Khi mọi lời gọi đã hoàn tất, tổng phải phù hợp số lần tăng.
- Không được làm mất cập nhật chỉ vì các luồng xen kẽ.

Nhưng thread safety không chỉ là «không ném exception». Một danh sách có thể không ném lỗi mà vẫn **mất phần tử hoặc chứa trạng thái không nhất quán**.

### Có nhiều mức bảo đảm đồng thời

| Khái niệm | Câu hỏi |
|---|---|
| **Mutual exclusion** | Có ngăn nhiều luồng vào vùng nguy hiểm cùng lúc không? |
| **Visibility** | Khi một luồng ghi giá trị, luồng khác có quan sát được theo đúng quan hệ bộ nhớ không? |
| **Atomicity** | Một thao tác gồm nhiều bước có được nhìn thấy như một thao tác không bị chia cắt không? |
| **Linearizability** | Có thể xem mỗi thao tác đồng thời là xảy ra tại một điểm giữa lúc gọi và lúc trả về, tôn trọng thứ tự thời gian thực không? |
| **Liveness** | Các tác vụ có cơ hội tiến triển, hay có thể deadlock/starvation dù dữ liệu không hỏng? |

Một cấu trúc có thể **an toàn theo một hợp đồng nhất định** nhưng không cung cấp **snapshot nhất quán qua nhiều thao tác liên tiếp**. Ví dụ, hai lần `get` riêng lẻ trên bản đồ concurrent không tự tạo thành một giao dịch nguyên tử giữa hai khóa.

## 5. Ví dụ data race: phép tăng không nguyên tử

~~~java
import java.util.stream.IntStream;

class UnsafeCounter {
    int value;
}

UnsafeCounter counter = new UnsafeCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.value++);

System.out.println(counter.value);
// KHÔNG bảo đảm là 100000.
~~~

`value++` không phải một thao tác nguyên tử:

~~~text
Luồng A đọc value = 7
Luồng B đọc value = 7
Luồng A tính 8, ghi value = 8
Luồng B tính 8, ghi value = 8

Hai lần tăng đã diễn ra nhưng value chỉ tăng một đơn vị.
~~~

Đây là **lost update**, một race condition điển hình. Việc hai luồng truy cập cùng một biến không volatile qua những thao tác đọc/ghi không có quan hệ happens-before thích hợp còn là một **data race** trong mô hình bộ nhớ Java.

Đôi khi ví dụ nhỏ vẫn in đúng 100000; điều đó **không chứng minh thread safety**. Race condition phụ thuộc cách lên lịch và tối ưu của JVM, nên lỗi có thể ít xuất hiện hoặc chỉ lộ khi tải cao.

### Sửa bằng phép tăng nguyên tử

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.IntStream;

AtomicInteger counter = new AtomicInteger();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> counter.incrementAndGet());

System.out.println(counter.get()); // 100000 sau khi terminal hoàn tất.
~~~

`AtomicInteger.incrementAndGet` thực hiện tăng theo một hợp đồng nguyên tử phù hợp, nên không làm mất các cập nhật. Tuy nhiên, đây vẫn là một **điểm ghi chung**; tất cả tác vụ phải cạnh tranh cập nhật cùng một biến. Nếu chỉ muốn đếm hoặc tính tổng, một phép **reduction** không có hiệu ứng chia sẻ thường phù hợp hơn.

## 6. volatile giải quyết visibility, không biến ++ thành atomic

~~~java
class MisleadingCounter {
    volatile int count = 0;
}
~~~

`volatile` tạo các bảo đảm về đọc/ghi và thứ tự bộ nhớ theo Java Memory Model. Nhưng:

~~~java
MisleadingCounter c = new MisleadingCounter();

IntStream.range(0, 100_000)
    .parallel()
    .forEach(i -> c.count++);

// KHÔNG bảo đảm c.count == 100000.
~~~

Lý do: `count++` gồm ít nhất ý nghĩa **đọc → cộng → ghi**; `volatile` không làm ba bước ấy thành một phép cập nhật nguyên tử tổng hợp.

Các lựa chọn đúng theo yêu cầu:

- `AtomicInteger`/`AtomicLong` cho thao tác nguyên tử trên một giá trị.
- `synchronized` hoặc khóa khi cần bảo vệ **bất biến liên quan nhiều trường**.
- `LongAdder` khi cần tích lũy số đếm dưới độ cạnh tranh cao; chú ý `sum()` **không phải snapshot nguyên tử** khi các cập nhật vẫn đang diễn ra.
- `Stream.mapToLong(...).sum()` hoặc `reduce` khi bài toán thực chất là tổng hợp, không cần biến chung.

**Không có công cụ đồng bộ nào thay thế được việc định nghĩa đúng hợp đồng.** Nếu cần chuyển khoản giữa hai tài khoản, tăng nguyên tử từng số dư riêng lẻ không tự bảo đảm **tổng tài sản bất biến** xuyên suốt thao tác.

## 7. Visibility và quan hệ happens-before

Khi nhiều luồng giao tiếp qua bộ nhớ, vấn đề không chỉ là hai luồng có ghi đè nhau hay không: còn là **khi nào một thay đổi được quan sát**.

~~~java
class StopSignal {
    volatile boolean stop;
}

StopSignal signal = new StopSignal();

Thread worker = new Thread(() -> {
    while (!signal.stop) {
        // Giả định công việc ngắn, không blocking dài.
    }
});

worker.start();
signal.stop = true;
worker.join();
~~~

Đây là ví dụ **truyền tín hiệu đơn giản**. Cập nhật `volatile` giúp worker quan sát tín hiệu theo Java Memory Model; không phải cách tối ưu cho chờ đợi vì vòng lặp bận tốn CPU. Với hệ thống thật, ưu tiên cơ chế chờ/hủy phù hợp như interruption, blocking queue hoặc các primitive đồng bộ.

Một quan hệ **happens-before** cho phép lập luận về thứ tự hiệu lực bộ nhớ giữa các hành động. Ví dụ:

- Mọi hành động của luồng trước khi gọi `Thread.start()` có quan hệ happens-before với các hành động của luồng được bắt đầu phù hợp quy tắc của Java.
- Các hành động của luồng đã hoàn tất có quan hệ happens-before với một luồng khác sau khi `join()` thành công trên luồng đó.
- Các thao tác `volatile`, monitor (`synchronized`) và primitive trong `java.util.concurrent` cung cấp các quy tắc đồng bộ cụ thể.

Không nên dựa vào **`Thread.sleep(...)`** như bằng chứng rằng cập nhật của luồng khác đã xuất hiện. Ngủ một khoảng thời gian không tự tạo ra hợp đồng kết quả hay quan hệ đồng bộ cần thiết.

## 8. Dữ liệu final, record và giới hạn bất biến nông

Các giá trị không sửa được giúp giảm nhu cầu đồng bộ:

~~~java
record Point(int x, int y) {
    Point moved(int dx, int dy) {
        return new Point(x + dx, y + dy);
    }
}

Point original = new Point(1, 2);
Point updated = original.moved(3, 4);

System.out.println(original); // Point[x=1, y=2]
System.out.println(updated);  // Point[x=4, y=6]
~~~

Hàm `moved` không sửa trạng thái của `original`. Nhiều luồng đọc cùng một record chứa các primitive final có thể làm việc độc lập mà không tranh chấp quyền ghi.

Nhưng **record không tự bất biến hóa mọi object được tham chiếu**:

~~~java
import java.util.ArrayList;
import java.util.List;

record Batch(List<Integer> values) {}

List<Integer> source = new ArrayList<>(List.of(1, 2));
Batch batch = new Batch(source);

source.add(3);
System.out.println(batch.values()); // [1, 2, 3]
~~~

Field `values` là final, nhưng list mutable bên trong vẫn bị thay đổi qua alias. Chỉ chuyển sang record **không đủ để biến một pipeline đa luồng thành an toàn**.

### Sao chép phòng vệ đúng tầng

~~~java
import java.util.List;
import java.util.Objects;

record SafeBatch(List<Integer> values) {
    SafeBatch {
        values = List.copyOf(
            Objects.requireNonNull(values, "values")
        );
    }
}
~~~

`List.copyOf` tạo snapshot cấu trúc không sửa được từ nguồn mutable, và `Integer` là kiểu bất biến nên các phần tử trong ví dụ ổn định. Nếu danh sách chứa **đối tượng mutable**, copy danh sách vẫn chỉ là **bất biến nông**; phải xem cả các phần tử lồng nhau.

Lưu ý: cần **công bố đối tượng đúng cách** (*safe publication*) theo các quy tắc Java Memory Model khi chia sẻ dữ liệu giữa luồng. Cú pháp `final` hỗ trợ các bảo đảm nhất định khi object được khởi tạo đúng, nhưng không cho phép tùy tiện để `this` thoát ra trong constructor hay chia sẻ các mutable reference không bảo vệ.

## 9. Tính xác định phải nói rõ «cái gì» được xác định

Một phép tính được xem là **xác định** nếu từ **cùng đầu vào và môi trường/điều kiện ban đầu được quy định**, ta thu được cùng **kết quả có thể quan sát** theo hợp đồng.

~~~java
static int square(int value) {
    return value * value;
}

System.out.println(square(7)); // 49
~~~

Với ngữ nghĩa số nguyên Java, đầu ra của `square(7)` là xác định. Nhưng tính xác định cần luôn chỉ rõ phạm vi:

| Điều quan sát | Có thể xác định? | Điều kiện |
|---|---|---|
| Giá trị trả về từ hàm thuần | Có | Đầu vào và miền dữ liệu ổn định |
| Số phần tử trong kết quả tổng hợp | Có | Phép gộp hợp lệ, không mất phần tử |
| Thứ tự in log từ nhiều luồng | Không mặc định | Cần có giao thức sắp thứ tự rõ |
| Thứ tự phần tử của `HashSet` | Không có bảo đảm encounter order | Cần sắp/định nghĩa thứ tự nếu quan trọng |
| Kết quả lấy từ đồng hồ hoặc số ngẫu nhiên | Không theo input hàm đơn thuần | Phải đưa clock/RNG seed và trạng thái vào mô hình |
| Tổng `double` khi đổi cây gộp | Không bảo đảm bằng nhau bit-for-bit | Phải xét làm tròn số thực |

Một hàm gọi `System.currentTimeMillis()` không thuần theo input được truyền, dù được gọi trong một luồng an toàn. Một hàm đọc global mutable state cũng không có kết quả xác định chỉ từ tham số.

**Tính xác định của kết quả không đồng nghĩa trình tự thực thi các bước trung gian là cố định.**

## 10. An toàn luồng nhưng thứ tự kết quả không xác định

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger(0);

Runnable taskA = () ->
    System.out.println("A=" + sequence.incrementAndGet());

Runnable taskB = () ->
    System.out.println("B=" + sequence.incrementAndGet());

Thread a = new Thread(taskA);
Thread b = new Thread(taskB);

a.start();
b.start();
a.join();
b.join();

System.out.println(sequence.get()); // 2
~~~

Các phép tăng nguyên tử đảm bảo hai tác vụ không cùng nhận cùng một giá trị tăng. Nhưng:

~~~text
Một lịch chạy có thể cho:
A=1
B=2

Lịch khác có thể cho:
B=1
A=2
~~~

Hai kết quả đều **hợp lệ**. Tổng cuối bằng `2` sau khi cả hai luồng hoàn tất, nhưng **ánh xạ luồng nào nhận số nào** phụ thuộc lịch chạy.

Ngay cả thứ tự **các dòng in ra** không nhất thiết phản ánh thứ tự nhận số; một luồng có thể nhận số trước nhưng bị tạm dừng trước khi gọi `println`. Bài toán có nhiều mức quan sát nên cần định nghĩa điều gì là kết quả nghiệp vụ.

### Khái niệm linearizability

`AtomicInteger.incrementAndGet` cung cấp một điểm cập nhật nguyên tử: có thể xem các phép tăng xảy ra theo một thứ tự tương thích với thứ tự thời gian thực. Nhưng **thứ tự đó có thể khác nhau giữa các lần chạy**.

Vì vậy:

\[
\text{linearizable} \not\Rightarrow \text{deterministic scheduling}.
\]

An toàn luồng đảm bảo **các kết quả nằm trong tập kết quả hợp lệ**, chứ không đòi tập kết quả hợp lệ chỉ có một phần tử.

## 11. Xác định khi tuần tự nhưng không an toàn khi chạy đồng thời

Một hàm sử dụng accumulator chung:

~~~java
class SharedAccumulator {
    long total;

    void add(long value) {
        total += value;
    }
}

SharedAccumulator shared = new SharedAccumulator();

for (int n : new int[]{1, 2, 3, 4}) {
    shared.add(n);
}

System.out.println(shared.total); // 10 trong lần chạy tuần tự.
~~~

Nếu hai hoặc nhiều luồng cùng gọi `shared.add(...)`, phép đọc–cộng–ghi `total += value` có thể mất cập nhật. **Việc kết quả tuần tự xác định không chứng minh implementation an toàn khi truy cập đồng thời**.

Nếu mỗi lời gọi tạo accumulator cục bộ:

~~~java
static long sum(int[] values) {
    long total = 0L;
    for (int value : values) {
        total += value;
    }
    return total;
}
~~~

Mỗi invocation sở hữu biến `total` của chính nó. Với mảng đầu vào không bị sửa đồng thời, nhiều luồng có thể gọi hàm này mà không chia sẻ accumulator. Đây là **thread confinement**: mutation tồn tại, nhưng không thoát khỏi phạm vi riêng của một tác vụ.

Lập trình hàm đề cao giảm hiệu ứng quan sát được; nó **không cấm tuyệt đối biến mutable cục bộ** khi người gọi không thể quan sát mutation đó.

## 12. An toàn luồng không bảo đảm một giao dịch nhiều bước

~~~java
import java.util.concurrent.ConcurrentHashMap;

ConcurrentHashMap<String, Integer> balances =
    new ConcurrentHashMap<>();

balances.put("A", 100);
balances.put("B", 200);
~~~

Các thao tác phù hợp trên `ConcurrentHashMap` được thiết kế an toàn khi gọi đồng thời. Nhưng nếu ta làm:

~~~java
int from = balances.get("A");
int to = balances.get("B");

balances.put("A", from - 10);
balances.put("B", to + 10);
~~~

hai lệnh cập nhật **không tạo thành một giao dịch nguyên tử**. Một luồng khác có thể nhìn thấy A đã giảm nhưng B chưa tăng; hai thao tác chuyển khoản đồng thời có thể xen kẽ gây sai luật nghiệp vụ.

Những lựa chọn phù hợp hơn cần **mô hình hóa invariant**:

- Bảo vệ **toàn bộ chuyển trạng thái** bằng khóa hoặc giao dịch thích hợp.
- Gộp nhiều field vào một immutable state và cập nhật nguyên tử toàn bộ bằng cơ chế như `AtomicReference<State>` với CAS loop khi phù hợp.
- Dùng database transaction khi invariant nằm trên dữ liệu lưu trữ.
- Đưa quyền sở hữu state về một actor/task tuần tự hóa các lệnh nếu kiến trúc phù hợp.

**Thread-safe container không đồng nghĩa mọi chuỗi lời gọi trên nó trở thành một operation thread-safe cấp nghiệp vụ.**

## 13. Khả năng chạy song song bắt đầu từ việc chia bài toán

Một bài toán song song hóa tốt thường có:

1. Có thể chia đầu vào thành \(X_1,\ldots,X_k\).
2. Các phần \(f(X_i)\) có thể tính độc lập hoặc chỉ cần giao tiếp có kiểm soát.
3. Có phép gộp \( \otimes \) để tạo kết quả cuối.
4. Phép gộp giữ đúng semantics khi runtime thay đổi cách chia hoặc cây kết hợp.

~~~mermaid
flowchart TD
    A["Đầu vào X"] --> B["Chia X1, X2, ..., Xk"]
    B --> C["f(X1): trạng thái riêng"]
    B --> D["f(X2): trạng thái riêng"]
    B --> E["f(Xk): trạng thái riêng"]
    C --> F["combine theo luật đúng"]
    D --> F
    E --> F
    F --> G["Kết quả R"]
~~~

Một phép biến đổi **map theo từng phần tử** rất phù hợp:

~~~java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);

List<Integer> squares = values.parallelStream()
    .map(n -> n * n)
    .toList();

System.out.println(squares); // [1, 4, 9, 16]
~~~

Ở đây:

- Mỗi `n -> n * n` chỉ phụ thuộc `n`, không sửa state chung.
- Nguồn `List` có encounter order.
- `Stream.toList()` giữ encounter order của kết quả với nguồn có thứ tự, kể cả khi các mapper chạy theo lịch khác nhau.
- Mỗi phần tử được xử lý độc lập về ý nghĩa; **không** suy rằng pipeline nhanh hơn trên bốn phần tử nhỏ.

## 14. Hàm thuần giúp song song hóa, nhưng phải xét toàn bộ dependency

Xét:

~~~java
static long tax(long cents) {
    return cents / 10;
}
~~~

Nếu quy tắc làm tròn trên số nguyên là hợp đồng đã chọn, hàm này **không đọc trạng thái ngoài và không ghi hiệu ứng**, nên nhiều phần tử có thể được xử lý độc lập.

Ngược lại:

~~~java
static long taxUsingClock(long cents) {
    long second = System.currentTimeMillis() / 1000L;
    return second % 2 == 0 ? cents / 10 : cents / 20;
}
~~~

Hàm thứ hai có thể trả kết quả khác nhau với cùng tham số ở những thời điểm khác nhau; nó không thuần chỉ theo `cents`. Một callback khác có thể đọc cấu hình mutable, file hoặc mạng và gặp vấn đề tương tự.

Để tăng tính xác định, **đưa dependency vào tham số**:

~~~java
record TaxRate(long numerator, long denominator) {
    TaxRate {
        if (denominator <= 0 || numerator < 0) {
            throw new IllegalArgumentException("Invalid rate");
        }
    }
}

static long applyTax(long cents, TaxRate rate) {
    return Math.multiplyExact(cents, rate.numerator())
        / rate.denominator();
}
~~~

Khi `TaxRate` bất biến và được cung cấp như snapshot, phép tính dễ kiểm thử và suy luận hơn. Nếu có nguy cơ tràn trong phép nhân, ví dụ báo lỗi bằng `Math.multiplyExact`; hệ thống tiền tệ thực tế có thể cần `BigInteger`/`BigDecimal` và chính sách làm tròn cụ thể.

**Pure function là lợi thế lớn**, nhưng nếu tất cả tác vụ vẫn phải gọi một dịch vụ tuần tự duy nhất, nguồn bị khóa, hoặc gộp kết quả quá tốn công, toàn bộ pipeline vẫn có thể không tăng tốc.

## 15. Stateless và non-interfering trong Stream API

Java Stream khuyến khích callback là:

- **Stateless:** kết quả callback không phụ thuộc state mutable thay đổi qua các lần gọi.
- **Non-interfering:** callback không sửa nguồn Stream theo cách phá hợp đồng.

~~~java
List<Integer> source = List.of(1, 2, 3, 4);

List<Integer> evenSquares = source.parallelStream()
    .filter(n -> n % 2 == 0)
    .map(n -> n * n)
    .toList();

System.out.println(evenSquares); // [4, 16]
~~~

Trong ngữ nghĩa dữ liệu của ví dụ, `filter` và `map` hoạt động độc lập, dễ kiểm thử và không làm thay đổi nguồn.

Phản ví dụ:

~~~java
import java.util.ArrayList;

List<Integer> source = new ArrayList<>(
    List.of(1, 2, 3, 4)
);

// Không được thực hiện mutation nguồn như sau:
// source.parallelStream()
//     .forEach(n -> source.add(n * 2));
~~~

Đang duyệt nguồn nhưng lại sửa chính nguồn đó là **interference**. Tùy collection và cách duyệt, có thể gây `ConcurrentModificationException`, dữ liệu sai hoặc hành vi không phù hợp với hợp đồng Stream.

**Cẩn trọng:** `List.copyOf(source)` cho snapshot cấu trúc nhưng chỉ **nông**; nếu phần tử vẫn mutable và bị sửa đồng thời, callback vẫn có thể quan sát trạng thái không nhất quán.

## 16. Đừng dùng shared mutable result trong parallel forEach

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> result = new ArrayList<>();

List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * 2)
    .forEach(result::add); // SAI: ArrayList không thread-safe.
~~~

Thuật toán biến đổi số **có khả năng chạy song song**, nhưng triển khai dùng một list không đồng bộ làm kết quả chia sẻ **không an toàn**.

Cách viết phù hợp:

~~~java
List<Integer> result = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .toList();

System.out.println(result); // [2, 4, 6, 8]
~~~

Framework quản lý việc chia/gộp các phần dữ liệu và trả một danh sách theo encounter order. Không cần người dùng sửa một `ArrayList` chung qua `forEach`.

### Nếu dùng synchronizedList thì sao?

~~~java
List<Integer> output =
    java.util.Collections.synchronizedList(
        new java.util.ArrayList<>()
    );

List.of(1, 2, 3, 4).parallelStream()
    .forEach(output::add);
~~~

Các lời gọi `add` đơn lẻ được đồng bộ hóa qua wrapper, giúp tránh race trên cấu trúc list. Nhưng:

- **Thứ tự thêm phần tử** phụ thuộc lịch chạy, không bảo đảm là `[1,2,3,4]`.
- Lock chung có thể làm mất lợi ích song song.
- Một phép duyệt qua synchronized collection có thể cần **đồng bộ bên ngoài** theo hướng dẫn API; wrapper không tự biến mọi chuỗi thao tác thành một giao dịch.

**An toàn của thao tác**, **thứ tự kết quả** và **khả năng tăng tốc** là ba điều kiện độc lập.

## 17. Kết quả có thứ tự không có nghĩa callback chạy theo thứ tự

~~~java
import java.util.List;

List<Integer> ordered = List.of(1, 2, 3, 4)
    .parallelStream()
    .map(n -> {
        System.out.println("processing " + n);
        return n * 10;
    })
    .toList();

System.out.println(ordered); // [10, 20, 30, 40]
~~~

Với nguồn `List` có encounter order, danh sách cuối **giữ thứ tự vị trí**. Nhưng các dòng `processing ...` có thể xuất hiện theo thứ tự khác, hoặc ở những ngữ cảnh tối ưu khác, callback có thể được xử lý theo cách không nên dùng để suy luận số lượt hiệu ứng.

### Bốn loại thứ tự phải phân biệt

1. **Encounter order:** thứ tự mà nguồn và pipeline khai báo nếu có.
2. **Execution order:** thứ tự runtime thực thi callback; không cam kết tuần tự với parallel stream.
3. **Completion order:** tác vụ nào kết thúc trước; có thể khác thứ tự bắt đầu.
4. **Result order:** thứ tự được terminal operation bảo đảm trong giá trị cuối.

Đặc biệt, `Stream.toList()` với stream có thứ tự giữ **result order**; nó không hứa **execution order** của mapper.

Không biến logging, gửi email hay cập nhật tài khoản thành side effect bắt buộc trong `map` chỉ vì kết quả cuối được sắp đúng.

## 18. findFirst, findAny, forEach và forEachOrdered

~~~java
import java.util.List;

List<Integer> numbers = List.of(5, 8, 12, 3);

int first = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .findFirst()
    .orElse(-1); // 8

int any = numbers.parallelStream()
    .filter(n -> n % 2 == 0)
    .findAny()
    .orElse(-1); // 8 hoặc 12 đều hợp lệ.
~~~

**`findFirst`** tôn trọng encounter order của nguồn có thứ tự; **`findAny`** cho phép chọn một phần tử phù hợp bất kỳ, thuận lợi cho một số chiến lược song song.

~~~java
numbers.parallelStream()
    .forEach(System.out::println);
// Không bảo đảm thứ tự in.

numbers.parallelStream()
    .forEachOrdered(System.out::println);
// Theo encounter order của List: 5, 8, 12, 3.
~~~

`forEachOrdered` áp đặt thứ tự tác dụng của action theo encounter order khi stream có thứ tự, có thể giảm cơ hội thực thi song song của phần terminal. `forEach` không áp đặt thứ tự ấy.

**Đừng nhầm:** `findAny` không làm kết quả sai nếu hợp đồng chỉ yêu cầu *một phần tử hợp lệ*. Nó chỉ **không phù hợp** khi nghiệp vụ cần *phần tử đầu tiên*.

## 19. Short-circuit và tối ưu hóa không bảo đảm lượt callback

Một trung gian Stream thường lười:

~~~java
List<Integer> source = List.of(10, 20, 30);

long count = source.stream()
    .map(n -> {
        System.out.println("map: " + n);
        return n * 2;
    })
    .count();

System.out.println(count); // 3
~~~

Java có thể suy số phần tử từ nguồn đã biết kích thước và **không gọi `map` lần nào**. Đây là hành vi được phép nếu callback không được dùng để tạo hiệu ứng nghiệp vụ.

Tương tự, `anyMatch`, `findFirst` hay `limit` có thể dừng trước khi duyệt mọi phần tử. Trong parallel stream, nhiều nhánh đang chạy có thể đã bắt đầu xử lý một số phần tử khác trước khi điều kiện dừng được quan sát; không suy luận lượt callback chính xác từ kết quả short-circuit.

### Ví dụ sai về kỳ vọng hiệu ứng

~~~java
// SAI nếu cần đảm bảo gửi một thông báo cho mọi phần tử:
// source.parallelStream()
//     .peek(notificationService::send)
//     .count();
~~~

`peek` là trung gian và thường dùng cho quan sát/gỡ lỗi; runtime có thể bỏ qua callback khi nó không cần thiết cho terminal. Nếu gửi thông báo là mục tiêu, hãy **tách tập dữ liệu cần gửi**, rồi đưa hành động gửi vào biên điều phối có chính sách lỗi và thứ tự phù hợp.

## 20. Phép gộp đúng: tính kết hợp và phần tử đơn vị

Một pipeline chia dữ liệu để tổng hợp có thể hoạt động độc lập nếu phép gộp \(\otimes\) có **phần tử đơn vị** \(e\) và **tính kết hợp**:

\[
e\otimes a = a\otimes e = a
\]

\[
(a\otimes b)\otimes c = a\otimes(b\otimes c).
\]

Ví dụ phép cộng các số nguyên toán học có đơn vị \(0\):

\[
0+a=a+0=a,\qquad
(a+b)+c=a+(b+c).
\]

Trong Java, có thể dùng `BigInteger` để biểu diễn tổng không làm tràn kiểu số nguyên hữu hạn:

~~~java
import java.math.BigInteger;
import java.util.List;

List<Long> values = List.of(
    Long.MAX_VALUE, 1L, -2L, 7L
);

BigInteger sum = values.parallelStream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(sum); // 9223372036854775813
~~~

Với phép cộng `BigInteger`, runtime có thể chia thành các đoạn rồi gộp theo những cây khác nhau mà vẫn thu cùng tổng chính xác.

### Compatibility giữa tích lũy và gộp

Không chỉ cần luật kết hợp. Một collector/reducer còn cần:

\[
\operatorname{fold}(X\mathbin{+\!\!+}Y)
=\operatorname{combine}(\operatorname{fold}(X),\operatorname{fold}(Y))
\]

theo nghĩa kết quả với mọi dãy \(X,Y\) hợp lệ. Nghĩa là **chạy cả dãy một lượt** phải tương đương **chạy mỗi phần rồi hợp nhất**.

Một phép gộp đúng dựa trên các **bản tóm tắt** (sum/count/min/max) dễ song song hóa hơn một phép gộp phụ thuộc thứ tự, tình trạng global counter hoặc trạng thái mutable chung.

## 21. Phản ví dụ: phép trừ và kết quả phụ thuộc cây gộp

~~~java
int result = List.of(10, 3, 2).parallelStream()
    .reduce(0, (a, b) -> a - b);
~~~

Phép trừ **không kết hợp**:

\[
(10-3)-2 = 5
\]

nhưng:

\[
10-(3-2) = 9.
\]

`0` cũng **không** phải đơn vị hai phía của trừ:

\[
0-a\neq a.
\]

Vì vậy, đoạn code vi phạm các điều kiện cần của `reduce(identity, accumulator)` để kết quả không phụ thuộc cách nhóm. Không thể lấy kết quả một lần chạy như bằng chứng thuật toán đúng cho mọi cách chia song song.

Nếu muốn một phép tính *trừ từng phần tử khỏi 0* theo thứ tự đã định, một vòng lặp tuần tự có thể biểu đạt hợp đồng đó. Nếu muốn **tổng các số âm**, hãy biến đổi từng phần tử thành số đối rồi dùng phép cộng kết hợp thích hợp.

## 22. Số thực: phép cộng về toán học khác phép cộng máy

Trên \(\mathbb{R}\), phép cộng có tính kết hợp; nhưng phép cộng `double` có làm tròn ở từng bước:

~~~java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0
~~~

Vì vậy, một parallel reduction trên `double` có thể cho kết quả khác theo cách chia và nhóm, dù code không có data race và phép gộp là phép cộng số thực trong mô hình toán học.

Phân biệt:

- **Thread-safe:** không có truy cập đồng thời làm hỏng accumulator.
- **Về mặt thuật toán có thể tổng hợp:** các phần được gộp theo một phép toán.
- **Bit-for-bit deterministic:** từng bit của kết quả có giống khi đổi cách nhóm không?

Ba phát biểu trên **không tương đương**.

### Khi cần tái lập kết quả chính xác

- Dùng **đơn vị nguyên nhỏ nhất** (`long` có kiểm tràn hoặc `BigInteger`) cho tiền nếu miền cho phép.
- Dùng `BigDecimal` với quy tắc precision và rounding được xác định; tránh làm tròn ở mỗi nhánh nếu muốn gộp không phụ thuộc cách nhóm.
- Nếu phải dùng `double`, xác định **sai số chấp nhận được**, chiến lược cộng số và khả năng tái lập kết quả; không so bit tuyệt đối trừ khi thuật toán và lịch gộp đã được kiểm soát.
- Không bật `parallel()` chỉ vì phép gộp *có vẻ* giống tổng số.

## 23. Collector: song song không đòi CONCURRENT

Java `Collector<T,A,R>` tách:

- `supplier` tạo accumulator `A`.
- `accumulator` đưa một phần tử `T` vào `A`.
- `combiner` gộp hai accumulator.
- `finisher` tạo kết quả `R`.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<Integer, ?, List<Integer>> collector =
    Collector.of(
        ArrayList::new,
        List::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );

List<Integer> output = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(collector);
~~~

`ArrayList` không thread-safe nếu nhiều luồng cùng gọi `add` trên **một instance**, nhưng collector này có thể dùng trong parallel stream vì framework tạo **các accumulator độc lập**, thực hiện tích lũy riêng và gộp chúng qua `combiner` theo hợp đồng.

Không được gắn `Collector.Characteristics.CONCURRENT` vào implementation này: đặc tính ấy cam kết accumulator **an toàn khi nhiều luồng gọi đồng thời trên cùng một container**.

### Bảng phân biệt Collector

| Đặc tính | Điều nó cam kết | Không có nghĩa |
|---|---|---|
| `CONCURRENT` | Có thể tích lũy đồng thời trên cùng container | Mọi collector chạy parallel đều phải có |
| `UNORDERED` | Collector không yêu cầu giữ encounter order | Dữ liệu tự động được sắp xếp |
| `IDENTITY_FINISH` | Có thể dùng trực tiếp accumulator làm kết quả | Finisher có thể làm bất kỳ chuyển đổi nào |

Với collector trả một snapshot khác kiểu hoặc cần sao chép phòng vệ trong finisher, **không** khai báo `IDENTITY_FINISH`.

### Collector có sẵn

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

Map<String, Long> counts = List.of("A", "B", "A")
    .parallelStream()
    .collect(Collectors.groupingBy(
        Function.identity(),
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
~~~

Chọn collector chuẩn khi đáp ứng yêu cầu; nó loại bỏ nhiều lỗi tự viết `combiner` không kết hợp hoặc dùng chung accumulator.

## 24. Thread-safe nhưng không dễ mở rộng hiệu năng

Xét một cấu trúc bảo vệ toàn bộ thao tác bằng `synchronized`:

~~~java
final class LockedCounter {
    private long count;

    synchronized void increment() {
        count++;
    }

    synchronized long value() {
        return count;
    }
}
~~~

Các lời gọi theo hợp đồng này được đồng bộ hóa; không mất cập nhật khi mọi luồng gọi đúng API. Nhưng tất cả thao tác tăng phải giữ **cùng monitor**, khiến các luồng tranh chấp một điểm tuần tự.

Với bài toán tổng hợp song song, có thể **không chia sẻ counter**:

~~~java
long count = java.util.stream.IntStream
    .range(0, 100_000)
    .parallel()
    .filter(n -> n >= 0)
    .count();

System.out.println(count); // 100000
~~~

Phép tính vẫn có chi phí chia/gộp và không chắc nhanh hơn vòng lặp, nhưng tránh được việc tất cả phần tử cùng ghi vào một ô mutable bên ngoài.

**Một cấu trúc thread-safe có thể trở thành nút nghẽn hiệu năng.** Khả năng xử lý song song có ích khi ta giảm chia sẻ state, không chỉ khi thay một cấu trúc không an toàn bằng cấu trúc có khóa.

## 25. Amdahl: khả năng phân chia không đồng nghĩa tăng tốc

Giả sử một công việc có tỷ lệ \(p\) có thể song song hóa và phần còn lại buộc tuần tự. Mô hình Amdahl đơn giản cho mức tăng tốc lý thuyết với \(N\) bộ xử lý:

\[
S(N) = \frac{1}{(1-p)+\frac{p}{N}}.
\]

Nếu \(p=0{,}8\) và \(N=4\):

\[
S(4)=\frac{1}{0{,}2+0{,}8/4}=2{,}5.
\]

Đây là **mức tối đa theo mô hình lý tưởng**, chưa tính chia tác vụ, đồng bộ hóa, di chuyển dữ liệu, allocation, garbage collection, cache contention và giới hạn phần cứng.

### Khi parallel stream có thể chậm hơn

- Dữ liệu chỉ có vài chục phần tử, công việc mỗi phần tử rất nhẹ.
- Có `sorted`/`distinct`/`limit` với yêu cầu thứ tự làm giảm cơ hội chia.
- Mọi callback phải giành cùng khóa hoặc gọi một dịch vụ tuần tự.
- Nguồn khó phân hoạch hoặc dữ liệu phân bố lệch, có nhánh làm quá nhiều.
- Chạy nhiều pipeline song song cùng lúc gây cạnh tranh tài nguyên.
- Tác vụ blocking I/O sử dụng chung executor không được thiết kế cho blocking.

**Đúng về chức năng** và **nhanh hơn** là hai mục tiêu phải được chứng minh/đo riêng.

## 26. CPU parallelism và I/O concurrency là hai bài toán thiết kế

**CPU-bound**: phép tính chủ yếu sử dụng CPU, ví dụ biến đổi hình ảnh, mã hóa, xử lý số. Chia dữ liệu thành các phần độc lập có thể khai thác nhiều lõi.

**I/O-bound**: phần lớn thời gian chờ network, database, ổ đĩa hoặc dịch vụ bên ngoài. Dùng concurrency/asynchrony có thể giúp không chặn một luồng điều phối, nhưng cần **giới hạn số request đồng thời**, timeout, retry và backpressure.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> first =
    CompletableFuture.supplyAsync(() -> 10 * 10);

CompletableFuture<Integer> second =
    CompletableFuture.supplyAsync(() -> 20 * 20);

int total = first.thenCombine(second, Integer::sum).join();

System.out.println(total); // 500
~~~

`thenCombine` mô tả việc kết hợp hai kết quả khi cả hai đã sẵn sàng. Trong ví dụ thuần trên, tổng là xác định theo giá trị dù hai tác vụ hoàn tất theo thứ tự khác nhau.

**Giới hạn quan trọng:** `supplyAsync` không mặc định bảo đảm hai tác vụ chạy cùng lúc, không bảo đảm tăng tốc, và `join` có thể ném `CompletionException` khi tác vụ thất bại. Khi làm I/O thật, nên cung cấp executor phù hợp và có chính sách hủy/timeout, không tạo vô hạn công việc chỉ vì API bất đồng bộ.

### Không che lỗi bằng giá trị thiếu

Nếu một yêu cầu database thất bại, không nên tùy tiện chuyển thành `Optional.empty()` rồi báo «không tìm thấy». Có thể dùng:

~~~text
CompletableFuture<Result<Optional<Customer>, RepositoryError>>
~~~

hoặc chính sách future hoàn tất ngoại lệ, tùy kiến trúc. Một Future hoàn tất và trả kết quả rỗng **khác** một Future thất bại. Sự phân biệt này vẫn quan trọng trong thiết kế đồng thời theo phong cách hàm.

## 27. Thứ tự và hiệu ứng: ranh giới functional core

Ta thường muốn:

1. **Core thuần:** tạo danh sách các lệnh hoặc kết quả từ đầu vào bất biến.
2. **Shell có hiệu ứng:** thực thi lệnh (gửi email, ghi DB, thanh toán) theo chính sách thứ tự, retry và idempotency.

~~~java
import java.util.List;

record Order(String id, long totalInCents, boolean approved) {}
record ChargeCommand(String orderId, long cents) {}

static List<ChargeCommand> planCharges(List<Order> orders) {
    return orders.stream()
        .filter(Order::approved)
        .map(order ->
            new ChargeCommand(order.id(), order.totalInCents())
        )
        .toList();
}
~~~

Hàm `planCharges` thuần trên dữ liệu ổn định và **không thu tiền thật**. Việc thực thi những `ChargeCommand` là công việc khác:

~~~java
// Ranh giới hiệu ứng (minh họa):
// for (ChargeCommand command : commands) {
//     paymentGateway.charge(command);
// }
~~~

Nếu muốn thực thi song song, cần xem:

- Các lệnh có độc lập theo business key không?
- Có cần cùng một thứ tự để tránh thu tiền hai lần không?
- Có xử lý idempotency, lỗi giữa chừng và hủy không?
- Có giới hạn concurrency đối với payment provider không?

**Pure function làm dễ việc lập kế hoạch; nó không tự khiến một chuỗi hiệu ứng bên ngoài trở nên an toàn hoặc xác định.**

## 28. Một ví dụ nhiều mục tiêu: thống kê giao dịch

Hãy tính:

- Số lượng giao dịch được duyệt.
- Tổng số tiền `long` theo từng giao dịch, nhưng tổng dùng `BigInteger` để tránh overflow.
- Danh sách ID được phê duyệt, được sắp xếp để ổn định về thứ tự.

~~~java
import java.math.BigInteger;
import java.util.List;

record Transaction(
    String id,
    long cents,
    boolean approved
) {}

record TransactionSummary(
    long count,
    BigInteger totalCents,
    List<String> approvedIds
) {
    TransactionSummary {
        approvedIds = List.copyOf(approvedIds);
    }
}

static TransactionSummary summarize(
    List<Transaction> transactions,
    boolean parallel
) {
    var source = parallel
        ? transactions.parallelStream()
        : transactions.stream();

    // Hai pipeline độc lập: mỗi lần gọi tạo một Stream mới.
    long count = source.count();

    BigInteger total = transactions.stream()
        .map(t -> BigInteger.valueOf(t.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    List<String> approved = transactions.stream()
        .filter(Transaction::approved)
        .map(Transaction::id)
        .sorted()
        .toList();

    return new TransactionSummary(count, total, approved);
}
~~~

Đây là thiết kế **dễ đọc nhưng chưa tối ưu cho parallelism**: chỉ phép `count` có thể dùng Stream song song theo cờ `parallel`, còn hai pipeline còn lại đang tuần tự. **Không được tuyên bố toàn bộ phép thống kê là song song.**

Nếu cần song song hóa cả ba kết quả và đo thấy có lợi, có thể đổi mỗi pipeline sang cùng chiến lược song song hoặc thiết kế **một collector tóm tắt** với accumulator/combiner đúng, rồi finisher sắp xếp IDs. Nhưng thiết kế đó phức tạp hơn và phải chứng minh phép gộp không mất dữ liệu.

### Lợi ích của kết quả ổn định

Khi:

- Input không bị sửa trong lúc gọi.
- Các `Transaction` có component bất biến.
- `id` không null và không thay đổi.
- Tổng cộng bằng `BigInteger`, danh sách ID được sắp bằng cùng quy tắc.

thì kết quả `TransactionSummary` có thể xác định về mặt **giá trị**. Không cần suy từ lịch chạy thread nào xử lý giao dịch nào.

## 29. Thêm song song hóa có kiểm soát và không dùng lại Stream

Để thực sự cho cả ba phép tính đi theo cùng chiến lược, hãy tạo **stream mới cho từng terminal operation**:

~~~java
import java.util.List;
import java.util.function.Supplier;
import java.util.stream.Stream;

static TransactionSummary summarizeConsistently(
    List<Transaction> transactions,
    boolean parallel
) {
    Supplier<Stream<Transaction>> source =
        () -> parallel
            ? transactions.parallelStream()
            : transactions.stream();

    long count = source.get().count();

    BigInteger total = source.get()
        .map(t -> BigInteger.valueOf(t.cents()))
        .reduce(BigInteger.ZERO, BigInteger::add);

    List<String> approved = source.get()
        .filter(Transaction::approved)
        .map(Transaction::id)
        .sorted()
        .toList();

    return new TransactionSummary(count, total, approved);
}
~~~

`Supplier<Stream<Transaction>>` giúp tạo **Stream mới** mỗi lần. Một đối tượng Stream chỉ được dùng một lượt; gọi `count()` rồi `map(...)` trên chính nó là sai hợp đồng.

**Không nhầm:** ba terminal operation trong phương thức trên chạy **lần lượt**. Nếu `parallel=true`, *mỗi pipeline* được phép chạy song song nội bộ; phương thức không tự chạy đồng thời cả ba pipeline. Với dữ liệu nhỏ, phương pháp một lượt hoặc vòng lặp cũng có thể nhanh hơn; đo trước khi tối ưu.

### Kiểm thử tính nhất quán

~~~java
List<Transaction> data = List.of(
    new Transaction("T-2", 2_000, true),
    new Transaction("T-1", 3_000, false),
    new Transaction("T-3", -500, true)
);

TransactionSummary sequential =
    summarizeConsistently(data, false);

TransactionSummary parallel =
    summarizeConsistently(data, true);

assert sequential.equals(parallel);
assert sequential.count() == 3L;
assert sequential.totalCents().equals(
    BigInteger.valueOf(4_500)
);
assert sequential.approvedIds().equals(
    List.of("T-2", "T-3")
);
~~~

`TransactionSummary` là record có các thành phần được chuẩn hóa phù hợp, nên `equals` kiểm kết quả giá trị; không so tham chiếu `sequential == parallel`.

## 30. Chi phí ẩn: sắp xếp, chia dữ liệu và đồng bộ

Một phép `map` thuần đơn giản thường phù hợp cho song song hóa về mặt **cấu trúc thuật toán**. Nhưng `sorted`, `distinct`, `limit`, `findFirst` và các thao tác cần **encounter order** có thể tăng chi phí:

~~~java
List<Integer> data = List.of(9, 4, 7, 1, 3);

List<Integer> firstTwoSmallest = data.parallelStream()
    .sorted()
    .limit(2)
    .toList(); // [1, 3]

List<Integer> firstTwoThenSorted = data.parallelStream()
    .limit(2)
    .sorted()
    .toList(); // [4, 9]
~~~

Đổi thứ tự `sorted` và `limit` thay đổi **ngữ nghĩa**. Không tối ưu bằng cách tráo các thao tác mà chưa chứng minh kết quả tương đương.

Một nguồn vô hạn với `sorted()` có thể không thể phát kết quả theo nhu cầu, vì cần biết thứ tự toàn nguồn. Một collector phụ thuộc thứ tự có thể cần cấu trúc gộp giữ encounter order và tạo thêm chi phí đồng bộ.

**Lập trình hàm không miễn trừ việc phân tích độ phức tạp.** Cần xem kích thước nguồn, chi phí mỗi phần tử, số bộ tích lũy, yêu cầu bộ nhớ và số bước phối hợp.

## 31. Các lỗi liveness và hủy tác vụ

An toàn luồng theo nghĩa **không hỏng dữ liệu** chưa đủ để một chương trình đồng thời làm việc tốt:

- **Deadlock:** hai tác vụ chờ khóa của nhau và không tiến triển.
- **Starvation:** một tác vụ bị trì hoãn vô hạn trong khi những tác vụ khác liên tục tiến triển.
- **Livelock:** các tác vụ phản ứng với nhau nhưng không hoàn tất công việc hữu ích.
- **Blocking kéo dài:** một nhiệm vụ giữ tài nguyên hoặc worker của pool trong khi chờ I/O không có timeout.

~~~java
// Mô hình lỗi khóa (chỉ minh họa):
// Thread A: lock(X), rồi chờ lock(Y).
// Thread B: lock(Y), rồi chờ lock(X).
// Nếu cả hai giữ khóa đầu tiên, có thể deadlock.
~~~

Một pipeline chỉ có các hàm thuần trên dữ liệu bất biến **giảm nhiều điểm tranh chấp**, nhưng nếu framework hoặc adapter bên ngoài có khóa và I/O, vẫn có thể gặp liveness issue.

### Hủy và interruption

Khi làm việc với `Thread`, `ExecutorService` hay các future, cần thiết kế cách hủy công việc và xử lý `InterruptedException` theo hợp đồng. Không được suy rằng hủy một stream đang chạy song song hoặc một I/O blocking operation sẽ **ngay lập tức dừng mọi tác vụ**.

Việc mở file, socket hoặc database connection cần có **vòng đời rõ ràng**. Với `Files.lines`, dùng `try-with-resources` để đóng nguồn:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long nonEmptyLines(Path path) throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines
            .filter(line -> !line.isBlank())
            .count();
    }
}
~~~

Phép toán kết thúc `count` **không tự thay thế close**; quyết định có dùng parallel cho nguồn I/O phải xét đặc tính nguồn, chi phí và quyền sở hữu tài nguyên.

## 32. Kiểm thử đồng thời khác kiểm thử hàm thuần

Một test đơn giản chỉ chạy một lần thường **không đủ** để phát hiện race condition; một lần không lộ lỗi không chứng minh có happens-before phù hợp.

Với logic thuần, ta kiểm:

- Cùng input cho cùng giá trị.
- Các bất biến và trường hợp biên.
- Kết quả tuần tự và song song tương đương theo **giá trị**.
- Phép gộp có identity/associativity/compatibility.

Với logic có state đồng thời, cần thêm:

- Nhiều tác vụ cùng bắt đầu (có thể dùng barrier/latch).
- Nhiều kích thước và phân bố đầu vào.
- Các lịch chạy có cạnh tranh cao, kiểm race/stress.
- Bảo đảm không mất cập nhật, không tạo trạng thái bất hợp lệ.
- Kiểm lỗi timeout, gián đoạn, retry, hoàn thành và cleanup.
- Kiểm **liveness** hoặc thời gian hoàn tất theo yêu cầu hệ thống.

### Ví dụ kiểm kết quả tổng hợp

~~~java
import java.math.BigInteger;
import java.util.List;

static void checkParallelSum() {
    List<Long> data = List.of(
        Long.MAX_VALUE, Long.MIN_VALUE, 10L, 20L
    );

    BigInteger sequential = data.stream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

    BigInteger parallel = data.parallelStream()
        .map(BigInteger::valueOf)
        .reduce(BigInteger.ZERO, BigInteger::add);

    assert sequential.equals(parallel);
    assert parallel.equals(BigInteger.valueOf(29L));
}
~~~

Vì `Long.MAX_VALUE + Long.MIN_VALUE = -1`, cộng thêm `10 + 20` được `29`. Việc dùng `BigInteger` khiến cách chia để gộp không làm thay đổi kết quả do tràn số.

### Kiểm không biến tác dụng phụ thành điều kiện test

Không viết test kiểu «`peek` phải in đúng 100 dòng» rồi xem đó là hợp đồng của phép `count`. Nên test **dữ liệu đầu ra**, và đưa tác dụng phụ có yêu cầu số lượt vào một API điều phối riêng.

Với các cấu trúc concurrent nghiêm túc, có thể dùng công cụ chuyên biệt để khám phá lịch chạy và tính đúng đồng thời (ví dụ stress-test/litmus-test, framework concurrency test), nhưng **không có bộ test hữu hạn nào thay thế định nghĩa invariant và lập luận đồng bộ**.

## 33. Bảng bẫy tư duy thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| «Thread-safe thì kết quả luôn giống nhau» | Thread safety cho phép nhiều lịch hợp lệ; thứ tự có thể khác |
| «Hàm deterministic thì chạy đồng thời an toàn» | Phụ thuộc trạng thái chung, cách công bố và synchronization |
| «Chạy song song được thì chắc nhanh hơn» | Còn overhead, contention, kích thước dữ liệu và phần tuần tự |
| «Dùng record thì tất cả dữ liệu bất biến sâu» | Field final không làm mutable component bất biến |
| «Dùng volatile là ++ nguyên tử» | Volatile không gộp đọc–cộng–ghi thành một phép nguyên tử |
| «AtomicInteger bảo đảm thứ tự thread nhận số» | Chỉ đảm bảo cập nhật nguyên tử, không quyết định lịch |
| «ConcurrentHashMap làm nhiều put thành transaction» | An toàn từng operation không đảm bảo invariant đa bước |
| «parallelStream tự an toàn hóa ArrayList» | Callback mutate list chung vẫn là race |
| «Kết quả toList có thứ tự nên map chạy theo thứ tự» | Result order và execution order khác nhau |
| «findAny luôn trả phần tử đầu» | Chỉ cần trả một phần tử phù hợp bất kỳ |
| «forEachOrdered làm mọi bước trong pipeline tuần tự» | Chỉ cam kết thứ tự action terminal theo encounter order |
| «Có parallel là collector phải CONCURRENT» | Có thể dùng accumulator riêng và combiner |
| «Phép cộng double kết hợp chính xác» | Làm tròn từng bước làm thay đổi kết quả khi nhóm lại |
| «Một lần stress test pass chứng minh không có race» | Race có thể phụ thuộc lịch khó lặp |
| «Đặt side effect trong peek thì chạy đủ lần» | Intermediate callback có thể bị bỏ qua |
| «Tài nguyên Stream tự đóng sau terminal» | Nguồn I/O cần quản lý close riêng |

## 34. Quy trình quyết định thiết kế

~~~mermaid
flowchart TD
    A["Có công việc muốn xử lý đồng thời"] --> B{"Đầu vào và dependency có ổn định?"}
    B -- "Không" --> C["Snapshot/tách I/O/định nghĩa ownership"]
    B -- "Có" --> D{"Có thể chia phần độc lập?"}
    C --> D
    D -- "Không" --> E["Thiết kế state machine/đồng bộ rõ"]
    D -- "Có" --> F{"Có phép gộp đúng?"}
    F -- "Không" --> G["Thiết kế accumulator và luật gộp"]
    F -- "Có" --> H{"Có hiệu ứng chung hoặc data race?"}
    G --> H
    H -- "Có" --> I["Bỏ shared mutation/chọn cơ chế đồng bộ"]
    H -- "Không" --> J["Kiểm determinism và thứ tự cần bảo đảm"]
    I --> J
    J --> K["Kiểm thử tuần tự/parallel, lỗi và concurrency"]
    K --> L["Benchmark trên workload thực"]
    L --> M["Quyết định tuần tự, parallel hoặc async"]
    E --> K
~~~

Quy trình này tách **tính đúng** khỏi **hiệu năng**. Không nên dùng benchmark để biện hộ cho data race; cũng không cần bật song song nếu thuật toán tuần tự đơn giản đã đáp ứng yêu cầu.

## 35. Bài tập vận dụng

**Bài 1 — Ba khái niệm.** Hãy định nghĩa thread safety, determinism và parallelizability bằng ba câu khác nhau. Giải thích vì sao không thể suy ra hai khái niệm còn lại chỉ từ một khái niệm.

**Bài 2 — AtomicInteger.** Hai luồng mỗi luồng gọi `incrementAndGet()` một lần trên cùng counter bằng `0`. Tổng cuối là bao nhiêu? Luồng A có nhất thiết nhận số `1` không?

**Bài 3 — Lost update.** Vì sao `int count; count++;` không an toàn nếu nhiều luồng cùng sửa? `volatile int count` có sửa được lỗi không?

**Bài 4 — Happens-before.** Nêu một cách khiến luồng chính biết worker đã hoàn tất và quan sát kết quả phù hợp, thay vì dùng `Thread.sleep(100)`.

**Bài 5 — Record và List.** `record Batch(List<MutableItem> items)` có đủ để an toàn khi chia sẻ không? `List.copyOf` giải quyết gì và còn bỏ sót điều gì?

**Bài 6 — Pure map.** Viết `parallelStream().map(n -> n * n).toList()` trên `List.of(2,3,4)`. Có thể kỳ vọng kết quả theo thứ tự nào? Thứ tự callback chạy thì sao?

**Bài 7 — Shared ArrayList.** Giải thích vì sao `parallelStream().forEach(sharedList::add)` có thể sai. Chuyển sang một cách thu kết quả không dùng shared mutation.

**Bài 8 — synchronizedList.** Bọc `ArrayList` bằng `Collections.synchronizedList` làm an toàn việc `add` riêng lẻ không? Có bảo đảm thứ tự encounter hoặc tăng tốc không?

**Bài 9 — findFirst và findAny.** Với `List.of(5,8,12,3)`, lọc số chẵn bằng parallel stream. `findFirst` phải trả gì? `findAny` có thể trả gì?

**Bài 10 — Short-circuit.** Vì sao không được phụ thuộc vào việc `map`/`peek` được gọi đủ số lần trước `count` hoặc `findFirst`?

**Bài 11 — Luật reduce.** Chứng minh identity/associativity cho tổng `BigInteger`. Vì sao phép trừ không thể dùng như một monoid với đơn vị `0`?

**Bài 12 — Double.** Cho `a=1e16`, `b=-1e16`, `c=1.0`. Tính hai cách nhóm và giải thích ảnh hưởng tới parallel reduction.

**Bài 13 — Concurrent collector.** Collector dùng `ArrayList` riêng từng nhánh có thể sử dụng trong parallel stream không? Có được khai báo `CONCURRENT` không? Vì sao?

**Bài 14 — Đa thao tác.** Hai lệnh `get`/`put` trên `ConcurrentHashMap` có tạo ra giao dịch nguyên tử chuyển tiền giữa hai tài khoản không? Nêu hai lựa chọn thiết kế khác.

**Bài 15 — Hiệu năng.** Với \(p=0.8\), \(N=4\), tính tăng tốc lý thuyết theo Amdahl. Vì sao kết quả đo thực có thể thấp hơn?

**Bài 16 — I/O vs CPU.** Nêu khác biệt của xử lý CPU-bound bằng parallel stream và phát nhiều request I/O bất đồng bộ. Những giới hạn runtime nào cần xem?

**Bài 17 — Functional core.** Vì sao `planCharges` có thể thuần còn `paymentGateway.charge` không? Nếu muốn gửi song song, còn cần những hợp đồng gì?

**Bài 18 — Kết quả xác định.** Cho một pipeline parallel stream có `map` thuần và `toList` giữ thứ tự, nhưng mapper in log. Giá trị cuối và log có cùng mức xác định không?

**Bài 19 — Kiểm thử.** Thiết kế ít nhất năm phép kiểm để so sánh một collector song song với cách xử lý tuần tự, bao gồm nguồn rỗng và phép gộp nhiều phân đoạn.

**Bài 20 — Quyết định thiết kế.** Một phép biến đổi chỉ xử lý 50 phần tử, mỗi phần tử cần vài phép cộng, có thể chạy song song nhưng phiên bản tuần tự đáp ứng SLA. Bạn có nên bật `parallel()` ngay không? Nêu cơ sở.

### Gợi ý đáp án

1. Thread safety: giữ hợp đồng và bất biến dưới truy cập đồng thời được cho phép. Determinism: cùng input/điều kiện cho cùng kết quả quan sát đã định nghĩa. Parallelizability: có thể chia việc và hợp kết quả đúng. Không có phép suy ra tự động giữa ba thuộc tính.
2. Tổng cuối `2` khi cả hai tăng thành công và hoàn tất. A có thể nhận `1` hoặc `2` tùy lịch gọi.
3. `++` gồm đọc–cộng–ghi; hai luồng có thể đọc cùng giá trị rồi ghi đè. `volatile` không khiến tổ hợp ấy nguyên tử; dùng atomic, lock hoặc reduce không chia sẻ.
4. Dùng `Thread.join()` hoặc một primitive đồng bộ/`Future.get()` có hợp đồng hoàn tất và truyền kết quả phù hợp.
5. Không đủ vì list và phần tử có thể mutable. `List.copyOf` chặn alias tới **cấu trúc list** ở một thời điểm, không clone các `MutableItem`; cần snapshot phần tử và safe publication.
6. `[4,9,16]` với nguồn `List` có encounter order và terminal `toList`. Thứ tự callback được gọi không cam kết.
7. `ArrayList` không thread-safe; các lần `add` có thể đua và mất dữ liệu. Dùng `parallelStream().map(f).toList()` với mapper thuần.
8. Có cho lời gọi `add` được đồng bộ hóa đúng qua wrapper. Không bảo đảm thứ tự phần tử do các luồng `add` theo lịch, cũng không bảo đảm nhanh hơn vì contention.
9. `findFirst` trả `8` theo thứ tự nguồn; `findAny` có thể là `8` hoặc `12`.
10. Trung gian thường lazy, được phép tối ưu bỏ qua callback không ảnh hưởng terminal; short-circuit có thể dừng trước khi duyệt hết.
11. `BigInteger.ZERO` là đơn vị và phép cộng chính xác có tính kết hợp. Trừ không kết hợp và `0-a != a`, nên không thoả luật đơn vị hai phía.
12. `(a+b)+c=1.0`, `a+(b+c)=0.0` trong phép tính `double` thông thường. Cây gộp khác có thể cho kết quả khác dù không có data race.
13. Có, khi mỗi accumulator riêng, combiner đúng và framework chịu trách nhiệm phân nhánh. Không được khai báo `CONCURRENT` cho `ArrayList` vì không an toàn khi cùng một instance bị tích lũy đồng thời.
14. Không. Có thể khóa **toàn bộ bước chuyển** hoặc dùng giao dịch database; cũng có thể dùng immutable state cập nhật nguyên tử nếu hợp đồng và phạm vi cho phép.
15. \(S(4)=1/(0.2+0.8/4)=2.5\). Overhead, cân bằng tải, memory bandwidth, lock contention và tài nguyên hệ thống có thể giảm tăng tốc.
16. CPU-bound khai thác nhiều lõi nếu phép tính độc lập và đủ lớn. I/O-bound cần quản lý tác vụ chờ, executor, giới hạn đồng thời, timeout, retry, cancellation và backpressure; chạy parallel không tự giải quyết.
17. `planCharges` chỉ biến đổi dữ liệu bất biến và tạo lệnh; `charge` tác động hệ thống ngoài. Gửi song song cần idempotency, thứ tự theo business key, xử lý lỗi, giới hạn request và kiểm soát kết quả.
18. Danh sách cuối có thể xác định theo encounter order; log của mapper có thứ tự không xác định và không nên được xem là kết quả nghiệp vụ.
19. So empty; một phần tử; dữ liệu nhiều/âm/dương; mọi điểm cắt thành hai đoạn; ba đoạn với hai cây gộp; phép đồng nhất; so sequential/parallel; kiểm under concurrency và không leak mutable container.
20. Không cần bật ngay. Với 50 phép cộng đơn giản, overhead song song dễ vượt công việc hữu ích; giữ code dễ đọc, chỉ benchmark khi có yêu cầu hiệu năng thật.

## 36. Checklist rà soát trước khi chạy song song

1. **Đầu vào:** Nguồn có bất biến, có snapshot đúng tầng và được công bố an toàn giữa các luồng không?
2. **Dependency:** Callback có đọc global mutable state, đồng hồ, random hoặc I/O làm thay đổi kết quả không?
3. **Tính thuần:** Có thể tách một phép biến đổi thuần khỏi hiệu ứng bên ngoài không?
4. **Race:** Có nhiều luồng đọc/ghi cùng vị trí bộ nhớ mà thiếu đồng bộ thích hợp không?
5. **Atomicity:** Các operation nghiệp vụ nhiều bước có được bảo vệ như một đơn vị khi cần không?
6. **Visibility:** Có quan hệ happens-before và hợp đồng hoàn tất đúng không?
7. **Thread safety:** Những cấu trúc mutable dùng chung có bảo đảm tương ứng với cách sử dụng không?
8. **Determinism:** Cần xác định giá trị, thứ tự kết quả hay cả thứ tự hiệu ứng?
9. **Encounter order:** `findFirst`, `findAny`, `forEach`, `forEachOrdered` đã được chọn đúng chưa?
10. **Laziness:** Có phụ thuộc số lần chạy `map`/`peek` không?
11. **Reduction:** Có identity, associativity và compatibility khi chia phần/gộp phần không?
12. **Số học:** Có tràn số, làm tròn `double` hoặc quy tắc tiền tệ chưa tường minh không?
13. **Collector:** Có khai báo `CONCURRENT`/`UNORDERED`/`IDENTITY_FINISH` đúng theo hợp đồng không?
14. **Tài nguyên:** Nguồn I/O có được đóng; tác vụ có timeout, cancellation và chính sách lỗi không?
15. **Liveness:** Có nguy cơ deadlock, starvation, contention hoặc blocking quá lâu không?
16. **Hiệu năng:** Chi phí một phần tử, kích thước nguồn, độ cân bằng, allocation và GC có ủng hộ parallelism không?
17. **Kiểm thử:** Đã so sequential/parallel theo giá trị, stress dữ liệu chia sẻ và kiểm các trường hợp biên chưa?
18. **Kiến trúc:** Có cần một executor riêng, giới hạn concurrency hoặc thứ tự theo khóa nghiệp vụ không?
19. **Tính đơn giản:** Một vòng lặp tuần tự thuần có đủ đáp ứng nhu cầu với ít rủi ro hơn không?
20. **Bằng chứng:** Có benchmark/profile và hợp đồng nghiệp vụ để biện minh cho quyết định không?

**Tổng kết:** **An toàn luồng** nói về việc giữ bất biến dưới truy cập đồng thời; **tính xác định** nói về khả năng tái lập những kết quả quan sát đã xác định; **khả năng chạy song song** nói về việc phân rã, thực thi chồng lấp và gộp đúng. Ba đặc tính liên quan nhưng **không thay thế nhau**. Hàm thuần, dữ liệu bất biến và phép gộp có luật đại số giúp giảm trạng thái chung, khiến song song hóa dễ suy luận hơn. Tuy nhiên, lịch chạy, thứ tự hiệu ứng, số học dấu phẩy động, I/O, chi phí đồng bộ và phần công việc tuần tự vẫn cần hợp đồng và kiểm chứng riêng. Chọn xử lý song song **sau khi** đã bảo đảm tính đúng, rồi dùng phép đo thực tế để quyết định nó có đáng giá hay không.
