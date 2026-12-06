# CAS, VarHandle và các chế độ truy cập bộ nhớ

Java có nhiều cách đồng bộ dữ liệu giữa các thread. `synchronized` và `Lock` bảo vệ một vùng critical section; các lớp trong `java.util.concurrent.atomic` cung cấp thao tác cập nhật nguyên tử; còn `VarHandle` cho phép thao tác trực tiếp lên field, array element hoặc một số vùng dữ liệu khác với các chế độ truy cập bộ nhớ có mức bảo đảm khác nhau.

Hai khái niệm quan trọng trong nhóm API này là **Compare-And-Set (CAS)** và **memory access modes**. CAS cập nhật một biến theo điều kiện so sánh trong một thao tác nguyên tử. Memory access mode quy định thêm mức ordering và visibility của thao tác đó: plain, opaque, acquire, release hoặc volatile. Chọn đúng mức bảo đảm giúp xây dựng cấu trúc concurrent hiệu quả; chọn sai có thể tạo data race, đọc dữ liệu cũ hoặc làm thuật toán không tiến triển.

Bài học này đặt CAS và `VarHandle` trong Java Memory Model (JMM), trình bày cách dùng các API phổ biến, giải thích vấn đề ABA, fences và những giới hạn cần hiểu trước khi tự xây dựng thuật toán lock-free.

## 1. Atomicity, visibility và ordering là ba câu hỏi khác nhau

Khi nhiều thread truy cập cùng dữ liệu, cần tách ba thuộc tính:

- **Atomicity:** thao tác có được thực hiện như một đơn vị không thể quan sát ở trạng thái dở dang không?
- **Visibility:** thread khác có được bảo đảm nhìn thấy lần ghi đã công bố không?
- **Ordering:** những lần đọc/ghi trước và sau thao tác có được sắp thứ tự theo hợp đồng JMM không?

Một thao tác có thể atomic nhưng không cung cấp đầy đủ ordering mà thuật toán cần. Ngược lại, `volatile` có visibility và ordering cho lần đọc/ghi field nhưng không biến một chuỗi nhiều bước thành atomic.

Ví dụ:

```java
volatile int count;

void increment() {
    count++;
}
```

`count++` gồm đọc, cộng và ghi. Hai thread có thể cùng đọc một giá trị rồi cùng ghi kết quả giống nhau, làm mất một lần tăng. `volatile` không biến read-modify-write thành một thao tác nguyên tử.

Nếu cần cập nhật có điều kiện, CAS hoặc atomic read-modify-write có thể phù hợp. Nếu cần bảo vệ invariant trải trên nhiều field, một lock thường dễ diễn đạt và dễ kiểm chứng hơn.

## 2. CAS hoạt động như thế nào?

### 2.1 Định nghĩa Compare-And-Set

CAS nhận ba giá trị:

1. Vị trí cần cập nhật.
2. Giá trị kỳ vọng (`expected`).
3. Giá trị mới (`newValue`).

Trong một thao tác nguyên tử, CAS đọc giá trị hiện tại. Nếu giá trị hiện tại bằng `expected`, nó ghi `newValue` và báo thành công. Nếu không bằng, nó không cập nhật và báo thất bại.

```text
compareAndSet(location, expected, newValue)

current = đọc nguyên tử location
if current == expected:
    ghi nguyên tử newValue vào location
    return true
else:
    giữ nguyên location
    return false
```

Với reference, phép so sánh CAS dùng identity của reference (`==`), không gọi `equals()`. Với kiểu nguyên thủy, phép so sánh dùng giá trị tương ứng.

### 2.2 Ví dụ bằng AtomicInteger

```java
import java.util.concurrent.atomic.AtomicInteger;

final class Counter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        return value.incrementAndGet();
    }

    int current() {
        return value.get();
    }
}
```

`incrementAndGet()` thực hiện phép tăng nguyên tử. Nếu nhiều thread gọi đồng thời, mỗi lần tăng thành công được tính như một thao tác nguyên tử, không bị mất cập nhật như `volatile int` cộng bằng `++`.

Các lớp atomic thường dùng CAS hoặc primitive tương đương bên dưới. Người dùng không cần tự viết vòng retry cho những thao tác đã có sẵn như `incrementAndGet()`, `getAndAdd()` hoặc `compareAndSet()`.

### 2.3 CAS không tự làm nhiều field thành một giao dịch

Giả sử một tài khoản có `balance` và `version`. CAS trên `balance` chỉ nguyên tử hóa cập nhật của field đó. Nó không tự bảo đảm `balance` và `version` được cập nhật cùng nhau như một trạng thái thống nhất.

Nếu invariant phụ thuộc nhiều field, các lựa chọn thường là:

- Bảo vệ toàn bộ invariant bằng cùng một `synchronized` block hoặc `Lock`.
- Đóng gói trạng thái vào một immutable object rồi CAS một reference duy nhất sang object mới.
- Dùng một thuật toán nhiều-word atomic chuyên biệt nếu thật sự cần và có thể chứng minh tính đúng đắn.

Không nên dùng một CAS đơn lẻ rồi giả định mọi field liên quan đều được cập nhật nguyên tử.

## 3. CAS loop và cập nhật có retry

### 3.1 Mẫu CAS loop

Khi giá trị mới được tính từ giá trị hiện tại, một thread có thể đọc giá trị, tính kết quả rồi thử CAS. Nếu thread khác cập nhật trước, CAS thất bại và vòng lặp đọc lại trạng thái mới nhất.

```java
import java.util.concurrent.atomic.AtomicInteger;

final class CasCounter {
    private final AtomicInteger value = new AtomicInteger();

    int increment() {
        int current;
        int next;
        do {
            current = value.get();
            next = current + 1;
        } while (!value.compareAndSet(current, next));
        return next;
    }
}
```

Nếu CAS thất bại, điều đó thường có nghĩa thread khác đã thay đổi giá trị giữa lần đọc và lần cập nhật. Thread hiện tại phải tính lại `next` dựa trên giá trị mới, không được lặp lại phép ghi với giá trị cũ.

### 3.2 CAS loop có thể thử lại nhiều lần

Trong contention cao, nhiều thread có thể cùng đọc một giá trị. Chỉ một thread thắng CAS; các thread còn lại phải đọc lại và thử tiếp. Vì vậy:

- CAS tránh khóa theo kiểu monitor trong một số thuật toán.
- CAS vẫn có chi phí đồng bộ phần cứng, cache-coherence traffic và retry.
- Hiệu năng có thể giảm khi nhiều thread liên tục tranh cùng một biến.
- Một thread riêng lẻ có thể phải retry rất nhiều lần.

Không phải thuật toán nào dùng CAS cũng tự động lock-free hoặc nhanh hơn `synchronized`. Tính lock-free là thuộc tính tiến triển của toàn bộ thuật toán, không chỉ của primitive CAS.

### 3.3 Tránh side effect trong hàm cập nhật có thể retry

Các method như `AtomicInteger.updateAndGet()` hoặc `getAndUpdate()` có thể gọi hàm cập nhật nhiều lần khi có contention. Hàm truyền vào nên không có side effect:

```java
AtomicInteger value = new AtomicInteger(10);
int updated = value.updateAndGet(current -> current + 5);
```

Không nên làm điều sau:

```java
// Không an toàn: callback có thể được gọi lại nhiều lần.
value.updateAndGet(current -> {
    sendEmail();
    return current + 1;
});
```

Nếu CAS retry, `sendEmail()` có thể bị thực hiện nhiều lần dù chỉ có một cập nhật cuối cùng thành công. Hãy giữ callback thuần, hoặc tách side effect ra sau khi đã xác định giao dịch thành công theo một thiết kế phù hợp.

## 4. Strong CAS, weak CAS và compare-and-exchange

### 4.1 Strong CAS

`compareAndSet(expected, newValue)` là dạng CAS mạnh: nó chỉ thất bại khi giá trị hiện tại không khớp `expected` (hoặc có lỗi truy cập/kiểu dữ liệu). Người dùng thường chọn dạng này cho thuật toán cập nhật thông thường.

### 4.2 Weak CAS

Weak CAS có thể thất bại giả (spurious failure), ngay cả khi giá trị hiện tại vẫn bằng `expected`. Vì vậy, weak CAS thường được dùng trong vòng retry:

```java
while (!handle.weakCompareAndSet(this, expected, update)) {
    expected = readCurrentValue();
    update = computeNext(expected);
}
```

Tên và memory effects của các weak access mode cần được chọn rõ, chẳng hạn `weakCompareAndSetPlain`, `weakCompareAndSetAcquire` hoặc `weakCompareAndSetRelease`. Không nên thay strong CAS bằng weak CAS trong một nhánh one-shot rồi coi thất bại là bằng chứng giá trị đã thay đổi.

### 4.3 Compare-and-exchange trả về giá trị quan sát được

`compareAndExchange(expected, newValue)` cũng thực hiện compare-and-set nguyên tử, nhưng trả về giá trị thực tế được quan sát tại vị trí cập nhật (witness value), thay vì chỉ trả boolean.

```java
int witness = (int) HANDLE.compareAndExchange(this, expected, update);
if (witness == expected) {
    // CAS thành công.
} else {
    // witness là giá trị đã được quan sát; có thể dùng để tính lần thử tiếp theo.
}
```

Với primitive, so sánh witness với expected theo giá trị. Với reference, cần lưu ý identity semantics. Các biến thể acquire/release/volatile của compare-and-exchange cho phép chọn memory effects phù hợp.

## 5. Vấn đề ABA

### 5.1 ABA là gì?

CAS thường chỉ so sánh giá trị hiện tại với giá trị kỳ vọng. Giả sử một thread đọc trạng thái `A`, sau đó bị tạm dừng. Trong lúc đó, thread khác đổi trạng thái `A → B → A`. Khi thread đầu tiếp tục, CAS thấy giá trị lại là `A` nên thành công, dù trạng thái đã trải qua thay đổi trung gian.

```text
Thread 1: đọc A -------------------- CAS(expected=A, new=C)
Thread 2:          A -> B -> A

CAS của Thread 1 thấy A và thành công.
```

Nếu thuật toán chỉ quan tâm giá trị hiện tại, việc đó có thể hợp lệ. Nhưng nếu ý nghĩa phụ thuộc lịch sử thay đổi hoặc identity/version của node, ABA có thể làm thuật toán sai.

### 5.2 Dùng version stamp

Một cách xử lý là gắn version với reference. Mỗi lần cập nhật, tăng stamp để phân biệt hai trạng thái có cùng reference nhưng khác lịch sử:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

final class VersionedHead<E> {
    private final AtomicStampedReference<E> head =
            new AtomicStampedReference<>(null, 0);

    boolean replace(E expected, E update) {
        int[] stampHolder = new int[1];
        E current = head.get(stampHolder);
        int stamp = stampHolder[0];

        if (current != expected) {
            return false;
        }
        return head.compareAndSet(expected, update, stamp, stamp + 1);
    }
}
```

`AtomicStampedReference` cập nhật reference và stamp như một cặp nguyên tử. Trong code thực tế, cần xử lý retry nếu lần đọc và lần CAS không khớp, đồng thời cân nhắc giới hạn/overflow của stamp.

`AtomicMarkableReference` là lựa chọn khi chỉ cần một bit đánh dấu thay vì version số.

### 5.3 GC không tự loại bỏ mọi vấn đề ABA

Java GC giúp tránh một số lỗi quản lý bộ nhớ thủ công như giải phóng node rồi tái sử dụng cùng địa chỉ theo cách không kiểm soát. Tuy nhiên, ABA vẫn có thể xảy ra ở cấp giá trị/reference: một reference có thể rời cấu trúc rồi được đưa trở lại, hoặc một trạng thái có thể đổi đi rồi quay về cùng giá trị. Nếu thuật toán phụ thuộc vào lịch sử, vẫn cần version/mark hoặc giao thức khác.

## 6. Atomic classes trong `java.util.concurrent.atomic`

Các lớp atomic cung cấp API có sẵn, thường là lựa chọn đầu tiên khi kiểu dữ liệu và thao tác phù hợp:

| Nhóm | Ví dụ | Công dụng |
|---|---|---|
| Primitive scalar | `AtomicInteger`, `AtomicLong`, `AtomicBoolean` | Đọc/ghi và cập nhật nguyên tử một giá trị. |
| Reference | `AtomicReference<T>` | CAS trên một reference object. |
| Array | `AtomicIntegerArray`, `AtomicLongArray`, `AtomicReferenceArray<T>` | Thao tác nguyên tử trên phần tử array. |
| Version/mark | `AtomicStampedReference<T>`, `AtomicMarkableReference<T>` | Kết hợp reference với stamp hoặc mark để xử lý ABA theo giao thức. |
| Field updater | `AtomicIntegerFieldUpdater`, `AtomicReferenceFieldUpdater<T,V>` | Cập nhật field instance phù hợp mà không cần wrapper atomic riêng cho từng object. |

### 6.1 AtomicInteger và AtomicLong

```java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong requests = new AtomicLong();

long sequence = requests.incrementAndGet();
long previous = requests.getAndAdd(10);
boolean changed = requests.compareAndSet(previous + 10, 100);
```

Các method này cung cấp semantics nguyên tử theo hợp đồng API. Đọc Javadoc của method cụ thể khi cần biết memory effects và cách giá trị trả về được xác định.

### 6.2 AtomicReference

`AtomicReference<T>` hữu ích khi toàn bộ trạng thái có thể được đóng gói thành một immutable object:

```java
import java.util.concurrent.atomic.AtomicReference;

final class Config {
    private final int timeoutMillis;
    private final int retries;

    Config(int timeoutMillis, int retries) {
        this.timeoutMillis = timeoutMillis;
        this.retries = retries;
    }

    int timeoutMillis() {
        return timeoutMillis;
    }

    int retries() {
        return retries;
    }
}

AtomicReference<Config> config =
        new AtomicReference<>(new Config(500, 3));

void increaseRetries() {
    Config current;
    Config next;
    do {
        current = config.get();
        next = new Config(current.timeoutMillis(), current.retries() + 1);
    } while (!config.compareAndSet(current, next));
}
```

Một reference CAS duy nhất công bố toàn bộ object mới như một trạng thái. Vì `Config` immutable, reader không thấy object ở trạng thái cập nhật dở dang.

### 6.3 AtomicLong và LongAdder

`AtomicLong` phù hợp khi cần giá trị cập nhật nguyên tử và đọc nhất quán theo một điểm tuyến tính hóa. `LongAdder` thường có throughput tốt hơn cho thống kê cộng dồn dưới contention cao bằng cách phân tán cập nhật qua nhiều cell.

Đổi lại, `LongAdder.sum()` trong lúc có cập nhật đồng thời không phải snapshot atomic tại một thời điểm duy nhất. Nếu cần số thứ tự hoặc quyết định logic dựa trên một giá trị tuyến tính hóa, dùng `AtomicLong` hoặc cơ chế đồng bộ phù hợp.

## 7. VarHandle là gì?

### 7.1 Giới thiệu

`VarHandle` được giới thiệu từ Java 9 trong `java.lang.invoke`. Nó cung cấp một tham chiếu có kiểu mạnh đến một biến hoặc vị trí dữ liệu và cho phép thực hiện nhiều loại truy cập với memory effects được chỉ định.

VarHandle có thể đại diện cho:

- Instance field hoặc static field.
- Phần tử của array.
- Phần tử của một số kiểu view trên byte array hoặc `ByteBuffer`.
- Một số vị trí dữ liệu được hỗ trợ bởi API của JVM.

So với các lớp atomic chuyên biệt, VarHandle linh hoạt hơn: cùng một field có thể được đọc/ghi bằng plain, opaque, acquire, release hoặc volatile access mode, và có thể dùng CAS/RMW nếu kiểu vị trí hỗ trợ.

### 7.2 Tạo VarHandle cho instance field

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    private int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    Counter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }
}
```

`findVarHandle()` nhận lớp khai báo, tên field và kiểu field. `MethodHandles.lookup()` cung cấp quyền truy cập theo ngữ cảnh nơi lookup được tạo. Khi truy cập private field của lớp khác hoặc module khác, cần cơ chế lookup và quyền module phù hợp; không nên giả định mọi field đều có thể được mở tùy ý.

### 7.3 Static field và array element

Với static field, dùng `findStaticVarHandle()`:

```java
VarHandle STATE = MethodHandles.lookup().findStaticVarHandle(
        StateHolder.class, "state", int.class);
```

Với array element, có thể dùng factory:

```java
VarHandle ELEMENT = MethodHandles.arrayElementVarHandle(int[].class);
int[] values = new int[10];

ELEMENT.setVolatile(values, 3, 42);
int value = (int) ELEMENT.getVolatile(values, 3);
```

Các coordinate arguments của array element handle gồm array và index. Với instance field handle, coordinate thường là receiver object. Kiểu và số lượng coordinate phải khớp với VarHandle.

### 7.4 Kiểu truy cập và hỗ trợ access mode

VarHandle có kiểu truy cập mạnh. Mỗi access mode chỉ hợp lệ khi kiểu biến, kiểu coordinate và kiểu value phù hợp. Có thể kiểm tra một mode có được hỗ trợ không:

```java
if (VALUE.isAccessModeSupported(VarHandle.AccessMode.COMPARE_AND_SET)) {
    // Có thể dùng compareAndSet cho vị trí này.
}
```

Một số thao tác như bitwise atomic chỉ hỗ trợ kiểu dữ liệu nhất định. Ghi vào final field không được hỗ trợ như một cập nhật thông thường; final field có quy tắc đặc biệt và không thể biến thành biến mutable bằng VarHandle.

## 8. Năm nhóm memory access modes

VarHandle định nghĩa nhiều access mode. Với các thao tác đọc/ghi, có thể phân biệt năm mức chính sau:

| Mode | Ví dụ | Bảo đảm khái quát | Khi nào cân nhắc |
|---|---|---|---|
| Plain | `get`, `set` | Truy cập thông thường, không thêm ordering đồng bộ giữa thread. | Dữ liệu thread-confined hoặc đã được đồng bộ bằng giao thức khác. |
| Opaque | `getOpaque`, `setOpaque` | Coherence cho cùng một biến; không tạo ordering tổng quát với biến khác. | Trường hợp cần quan sát nhất quán một vị trí nhưng không cần công bố dữ liệu liên quan. |
| Acquire | `getAcquire` | Read có acquire semantics; các truy cập sau không được di chuyển lên trước acquire. | Reader tiếp nhận dữ liệu đã được công bố bằng release. |
| Release | `setRelease` | Write có release semantics; các truy cập trước không được di chuyển xuống sau release. | Writer công bố dữ liệu đã chuẩn bị. |
| Volatile | `getVolatile`, `setVolatile` | Memory effects của volatile access theo JMM, gồm visibility và ordering tương ứng. | Cần volatile semantics đầy đủ hoặc giao thức đơn giản, dễ suy luận. |

Các mode yếu hơn không phải là “phiên bản nhanh hơn luôn an toàn”. Chỉ dùng khi thuật toán có thể chứng minh rằng mức ordering đó đủ đáp ứng mọi interleaving được phép.

### 8.1 Plain

`get()` và `set()` có semantics truy cập plain. Chúng không tạo quan hệ happens-before chỉ vì được gọi qua VarHandle. Nếu nhiều thread đọc/ghi cùng biến mà không có giao thức đồng bộ, chương trình có thể có data race.

```java
int current = (int) VALUE.get(this);
VALUE.set(this, current + 1);
```

Đoạn code này không phải phép tăng nguyên tử. Hai thread vẫn có thể đọc cùng giá trị và ghi đè kết quả của nhau.

### 8.2 Opaque

Opaque access bảo đảm coherence cho các truy cập đến cùng một biến, nhưng không cung cấp ordering với những biến độc lập khác. Nó yếu hơn acquire/release và volatile.

Opaque không phù hợp để công bố một object graph rồi kỳ vọng thread khác thấy mọi field đã khởi tạo chỉ nhờ đọc một flag opaque. Khi cần publication, dùng release/acquire hoặc volatile theo giao thức rõ ràng.

### 8.3 Acquire

Acquire read tạo ràng buộc ordering cho các truy cập sau nó trong thread đọc. Khi acquire read quan sát giá trị được công bố bằng release write tương ứng, reader có thể dựa vào quan hệ release/acquire để nhìn thấy các thao tác đã được công bố trước release.

```java
int state = (int) READY.getAcquire(this);
if (state == 1) {
    // Đọc payload sau acquire.
    consume(payload);
}
```

Acquire không thay thế việc kiểm tra predicate và không tự làm một chuỗi cập nhật trở thành atomic.

### 8.4 Release

Release write tạo ràng buộc ordering cho các truy cập trước nó trong thread ghi. Khi writer đã chuẩn bị payload rồi release-write flag, reader dùng acquire-read flag có thể nhận dữ liệu được công bố nếu đọc thấy trạng thái đó.

```java
payload = message;
READY.setRelease(this, 1);
```

Release không tự bảo vệ các thao tác đọc/ghi đồng thời khác lên payload. Nó chỉ là một phần của giao thức publication; reader phải dùng access mode tương ứng và state transition phải được thiết kế đúng.

### 8.5 Volatile

`getVolatile()` và `setVolatile()` có memory effects của volatile read/write. Volatile write vào một biến có quan hệ synchronizes-with lần volatile read tương ứng sau đó theo quy tắc JMM; các volatile actions có synchronization order nhất quán.

Volatile phù hợp khi cần một flag hoặc trạng thái chia sẻ với hợp đồng đơn giản. Tuy vậy, volatile không biến `x++`, kiểm tra rồi cập nhật nhiều field hoặc một giao dịch nhiều bước thành atomic.

## 9. Bảng ordering: acquire/release so với volatile

| Truy cập | Ordering trong thread gọi | Quan hệ liên thread điển hình |
|---|---|---|
| Plain read/write | Không thêm ordering đồng bộ. | Không tự tạo happens-before. |
| Opaque read/write | Coherence trên cùng vị trí. | Không công bố dữ liệu khác như release/acquire. |
| Acquire read | Các truy cập sau được giữ sau acquire. | Ghép với release publication khi read quan sát write tương ứng. |
| Release write | Các truy cập trước được giữ trước release. | Công bố các thao tác trước đó cho acquire reader phù hợp. |
| Volatile read/write | Ordering theo volatile semantics. | Volatile write/read có quan hệ synchronizes-with theo JMM. |

Acquire và release thường đủ cho một giao thức producer/consumer một chiều, trong khi volatile có hợp đồng mạnh và đơn giản hơn để giải thích. Việc giảm từ volatile xuống acquire/release chỉ nên làm khi đã xác định chính xác các truy cập cần được sắp thứ tự.

## 10. Ví dụ safe publication bằng VarHandle release/acquire

Một writer chuẩn bị payload rồi công bố cờ `ready`. Reader chỉ truy cập payload sau khi đọc thấy cờ đã được công bố:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class MessageBox {
    private String payload;
    private int ready;
    private static final VarHandle READY;

    static {
        try {
            READY = MethodHandles.lookup().findVarHandle(
                    MessageBox.class, "ready", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    void publish(String message) {
        payload = message;
        READY.setRelease(this, 1);
    }

    String readIfReady() {
        if ((int) READY.getAcquire(this) == 1) {
            return payload;
        }
        return null;
    }
}
```

Ví dụ này là one-shot publication: có một lần ghi payload và sau đó cờ chỉ chuyển từ 0 sang 1. `setRelease` giữ các thao tác chuẩn bị payload trước lần công bố; `getAcquire` giữ thao tác đọc payload sau lần tiếp nhận. Nếu reader thấy `ready == 1` từ lần release write đó, nó có thể thấy payload đã được chuẩn bị.

Nếu cần nhiều lần cập nhật, reset cờ hoặc tái sử dụng object qua nhiều vòng, phải thiết kế thêm state machine/version để phân biệt các thế hệ dữ liệu. Một flag boolean/int đơn giản không tự giải quyết việc ghi đè hoặc ABA.

## 11. Atomic read-modify-write access modes

VarHandle không chỉ đọc/ghi; nó còn cung cấp nhiều thao tác read-modify-write (RMW):

| Nhóm thao tác | Ví dụ | Ý nghĩa |
|---|---|---|
| Compare-and-set | `compareAndSet` | Ghi giá trị mới nếu giá trị hiện tại khớp expected. |
| Compare-and-exchange | `compareAndExchange` | Thử cập nhật và trả về giá trị witness đã quan sát. |
| Weak compare-and-set | `weakCompareAndSetPlain`, `weakCompareAndSetAcquire`, `weakCompareAndSetRelease` | CAS có thể thất bại giả, với memory effects được chỉ định. |
| Get-and-set | `getAndSet` | Đổi giá trị và trả về giá trị cũ. |
| Get-and-add | `getAndAdd` | Cộng nguyên tử và trả về giá trị cũ. |
| Bitwise RMW | `getAndBitwiseOr`, `getAndBitwiseAnd`, `getAndBitwiseXor` | Thực hiện phép bitwise nguyên tử trên kiểu được hỗ trợ. |

Nhiều thao tác RMW có các biến thể `Acquire`, `Release` hoặc `Volatile`, ví dụ `getAndAddAcquire`, `getAndAddRelease`, `compareAndExchangeAcquire` và `compareAndExchangeRelease`. Memory effects của thao tác phải được chọn theo yêu cầu ordering của thuật toán.

### 11.1 CAS trên field bằng VarHandle

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class CasCounter {
    private int value;
    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                    CasCounter.class, "value", int.class);
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int increment() {
        int current;
        do {
            current = (int) VALUE.getVolatile(this);
        } while (!VALUE.compareAndSet(this, current, current + 1));
        return current + 1;
    }
}
```

`compareAndSet` cung cấp volatile memory effects. Ví dụ dùng `getVolatile` để đọc giá trị ban đầu, sau đó CAS để cập nhật. Mọi truy cập đồng thời đến field này nên tuân theo cùng giao thức; không trộn các lần đọc/ghi plain tùy tiện với CAS/volatile access.

### 11.2 Compare-and-exchange loop

```java
int add(int delta) {
    int witness = (int) VALUE.getVolatile(this);
    for (;;) {
        int update = witness + delta;
        int observed = (int) VALUE.compareAndExchange(this, witness, update);
        if (observed == witness) {
            return update;
        }
        witness = observed;
    }
}
```

Khi compare-and-exchange thất bại, `observed` chứa giá trị thực tế mà thao tác đã quan sát. Có thể dùng nó làm cơ sở cho lần thử tiếp theo, nhưng nếu tính toán cần dữ liệu khác thì phải đọc lại dữ liệu đó theo giao thức phù hợp.

## 12. VarHandle access modes cho một vị trí

Tên access mode của VarHandle được biểu diễn qua các method signature-polymorphic. Với một field `value`, những dạng thường gặp là:

| Memory effect | Read | Write |
|---|---|---|
| Plain | `get(receiver)` | `set(receiver, value)` |
| Opaque | `getOpaque(receiver)` | `setOpaque(receiver, value)` |
| Acquire/Release | `getAcquire(receiver)` | `setRelease(receiver, value)` |
| Volatile | `getVolatile(receiver)` | `setVolatile(receiver, value)` |

Đối với array element, thêm array và index làm coordinate. Đối với static field, không cần receiver instance. Cần dùng đúng kiểu dữ liệu và chữ ký access mode mà handle hỗ trợ.

Một số access mode không có cặp read/write đối xứng, đặc biệt các thao tác RMW; hãy tham khảo Javadoc của đúng JDK khi chọn method cụ thể. Không nên suy ra rằng cứ có hậu tố Acquire/Release là mọi thao tác đều có cùng ngữ nghĩa như một cặp volatile.

## 13. Fences trong VarHandle

### 13.1 Fence là gì?

Fence đặt ràng buộc ordering giữa các thao tác bộ nhớ trong thread. VarHandle cung cấp các fence tĩnh:

| Fence | Ý nghĩa khái quát |
|---|---|
| `VarHandle.acquireFence()` | Ngăn các truy cập sau fence bị sắp xếp lên trước fence. |
| `VarHandle.releaseFence()` | Ngăn các truy cập trước fence bị sắp xếp xuống sau fence. |
| `VarHandle.fullFence()` | Ràng buộc ordering mạnh theo cả hai hướng. |
| `VarHandle.loadLoadFence()` | Ràng buộc thứ tự giữa các load. |
| `VarHandle.storeStoreFence()` | Ràng buộc thứ tự giữa các store. |

Fence là công cụ mức thấp. Nó không tự tạo một giao thức chia sẻ dữ liệu hoàn chỉnh, không tự bảo vệ invariant và không thay thế một biến đồng bộ dùng chung. Muốn tạo publication giữa thread, cần kết hợp fence với cơ chế truyền trạng thái đúng và chứng minh ordering theo JMM.

### 13.2 Không dùng fence như một phép sửa lỗi tùy tiện

Thêm `fullFence()` sau khi thấy race condition không phải giải pháp có thể kiểm chứng nếu không xác định các thao tác nào phải được sắp thứ tự và thread khác nhận biết publication bằng cách nào. Trong phần lớn code ứng dụng, `volatile`, `synchronized`, atomic class, `Lock` hoặc `BlockingQueue` rõ ràng hơn và ít lỗi hơn.

Fence thường hữu ích khi xây dựng thư viện concurrency, runtime, cấu trúc dữ liệu hiệu năng cao hoặc giao thức low-level đã được phân tích kỹ.

## 14. So sánh Atomic classes, VarHandle và synchronized

| Cơ chế | Phạm vi bảo vệ | Memory ordering | Độ phức tạp sử dụng |
|---|---|---|---|
| `synchronized` | Có thể bảo vệ nhiều field và nhiều bước trong critical section. | Monitor unlock/lock tạo happens-before. | Thường dễ đọc và dễ chứng minh nhất. |
| `ReentrantLock` | Có thể bảo vệ nhiều field; hỗ trợ nhiều `Condition`. | Lock/unlock có memory effects đồng bộ. | Cần quản lý `unlock()` trong `finally`. |
| Atomic classes | Một primitive/reference hoặc vị trí cụ thể. | Theo hợp đồng của từng API, thường có volatile semantics cho thao tác cơ bản. | Đơn giản khi thao tác có sẵn đáp ứng nhu cầu. |
| `VarHandle` | Field, array element và vị trí được hỗ trợ. | Có thể chọn plain, opaque, acquire, release, volatile và RMW modes. | Linh hoạt nhưng cần hiểu rõ JMM và kiểu access. |
| CAS tự xây dựng | Thường là một state word hoặc immutable reference. | Phụ thuộc access mode được chọn. | Khó nhất; phải xử lý retry, ABA, progress và visibility. |

### 14.1 Khi nào chọn Atomic class?

Chọn `AtomicInteger`, `AtomicLong`, `AtomicReference` hoặc lớp tương ứng khi API có sẵn diễn đạt đúng thao tác. Điều này giảm lượng code low-level và giúp người đọc hiểu ngay ý định.

### 14.2 Khi nào chọn VarHandle?

VarHandle phù hợp khi cần:

- CAS hoặc RMW trực tiếp trên field mà không muốn bọc mỗi instance bằng một atomic object riêng.
- Chọn memory mode cụ thể cho publication hoặc cấu trúc dữ liệu.
- Truy cập phần tử array bằng các access mode nguyên tử.
- Xây dựng thư viện concurrent cần API tổng quát hơn atomic class.

### 14.3 Khi nào chọn synchronized/Lock?

Nếu invariant liên quan nhiều field, có nhiều nhánh nghiệp vụ hoặc cần chờ điều kiện, dùng lock thường rõ ràng hơn. CAS trên một biến trạng thái có thể trở nên phức tạp khi phải phối hợp nhiều tài nguyên hoặc rollback.

## 15. Lock-free, wait-free và contention

### 15.1 CAS không đồng nghĩa wait-free

Một thuật toán CAS loop có thể retry vô hạn trong điều kiện contention xấu. Để gọi thuật toán là lock-free, cần chứng minh rằng trong một số bước hữu hạn, ít nhất một thread nào đó luôn tiến triển. Wait-free còn mạnh hơn: mỗi thread hoàn tất trong số bước bị chặn trên.

Việc dùng primitive CAS không đủ để chứng minh hai thuộc tính này. Phải phân tích toàn bộ thuật toán, retry, cấp phát, GC, callback và các thao tác phụ thuộc.

### 15.2 Contention làm CAS tốn kém

Nhiều thread cập nhật cùng một cache line có thể tạo cache-coherence traffic. Các CAS thất bại cũng tiêu tốn CPU dù không thay đổi giá trị. Một bộ đếm global dùng một `AtomicLong` có thể trở thành điểm nóng khi thread count lớn.

Các cách giảm contention:

- Phân vùng counter theo thread hoặc shard rồi tổng hợp khi cần.
- Dùng `LongAdder` cho metric cộng dồn không yêu cầu snapshot atomic.
- Giảm số lần cập nhật cùng một state word bằng batching.
- Tránh thiết kế một CAS trung tâm cho mọi request nếu có thể phân tán trạng thái.
- Cân nhắc lock khi contention cao và critical section ngắn; lock có thể hiệu quả hơn spin/retry trong một số workload.

### 15.3 Spin loop và Thread.onSpinWait

Một CAS loop có thể dùng `Thread.onSpinWait()` như hint cho CPU/runtime khi đang spin:

```java
while (!state.compareAndSet(expected, update)) {
    Thread.onSpinWait();
}
```

Hint này không nhường thread theo nghĩa `sleep()` hoặc `yield()`, không bảo đảm hiệu năng tăng trên mọi nền tảng và không sửa được thuật toán có contention kéo dài. Nếu phải chờ lâu, blocking primitive hoặc backoff phù hợp có thể tốt hơn busy-spin.

## 16. Các lỗi thường gặp khi dùng memory modes

| Lỗi | Vì sao sai | Hướng sửa |
|---|---|---|
| Dùng `get()`/`set()` plain để chia sẻ flag giữa thread | Không tạo ordering/visibility đồng bộ. | Dùng volatile hoặc release/acquire protocol. |
| Dùng opaque để công bố object graph | Opaque không tạo ordering với các field khác. | Dùng release write và acquire read hoặc volatile. |
| Nghĩ acquire/release làm mọi thao tác atomic | Chúng quy định ordering, không biến nhiều thao tác thành một giao dịch. | Dùng CAS/RMW hoặc lock cho cập nhật nguyên tử. |
| Dùng `volatile count++` | Read-modify-write gồm nhiều bước. | Dùng atomic increment hoặc lock. |
| Không retry sau CAS thất bại | Giá trị có thể đã đổi; kết quả tính dựa trên snapshot cũ. | Đọc lại và tính lại trong loop. |
| Dùng weak CAS một lần | Weak CAS có thể thất bại giả. | Retry hoặc dùng strong `compareAndSet`. |
| Bỏ qua ABA | Giá trị có thể quay lại expected sau thay đổi trung gian. | Dùng stamp/version/mark nếu lịch sử quan trọng. |
| Trộn plain access và volatile/CAS access tùy tiện | Giao thức memory ordering trở nên khó chứng minh. | Quy định access mode nhất quán cho mọi thread. |
| Callback trong `updateAndGet` có side effect | Callback có thể được gọi nhiều lần. | Dùng hàm thuần và thực hiện side effect riêng. |
| CAS trên một field nhưng invariant trải nhiều field | Chỉ một vị trí được cập nhật atomic. | Dùng lock hoặc CAS một immutable state object. |
| Thêm fence mà không có protocol | Fence không tự truyền tín hiệu hay bảo vệ trạng thái. | Xác định quan hệ publication/consumption và dùng API rõ ràng. |

## 17. Chẩn đoán và đo hiệu năng

### 17.1 Xác định đúng vấn đề trước khi tối ưu

Khi một cấu trúc concurrent chậm hoặc sai, hãy phân biệt:

- Data race hoặc visibility bug.
- Lost update do thao tác read-modify-write không atomic.
- ABA khiến CAS chấp nhận một trạng thái quay lại giá trị cũ.
- CAS retry cao do contention.
- Lock contention hoặc thời gian critical section dài.
- Allocation/GC do tạo object mới trong mỗi lần retry.

Một thuật toán đúng nhưng retry quá nhiều là vấn đề hiệu năng; một thuật toán nhanh trong benchmark đơn thread nhưng có data race là vấn đề tính đúng đắn. Cần đo và chứng minh riêng hai khía cạnh.

### 17.2 Công cụ

- **JFR:** quan sát CPU samples, thread state, allocation, GC và contention theo thời gian. Một số event hoặc profiler có thể giúp nhận ra spin/retry hot path.
- **Thread dump:** tìm thread `RUNNABLE`, `BLOCKED` hoặc chờ trong lock/condition; dump là snapshot nên nên so sánh nhiều thời điểm.
- **JMH:** benchmark atomic operation, CAS loop và lock dưới nhiều mức thread contention; dùng warmup và fork.
- **JOL hoặc profiler phù hợp:** hỗ trợ kiểm tra layout object/cache-line effects khi điều tra cấu trúc dữ liệu mức thấp; đây là phân tích chuyên sâu, không phải bước đầu cho mọi ứng dụng.
- **Stress testing:** chạy nhiều interleaving và kiểm tra invariant; công cụ như jcstress có thể hữu ích cho thư viện concurrency. Không thay thế chứng minh JMM bằng một lần test pass.

### 17.3 Benchmark phải phản ánh contention thực tế

Khi so sánh `AtomicLong`, `LongAdder`, VarHandle CAS và `synchronized`, hãy đo ở nhiều số thread, phân bố cập nhật, tỷ lệ đọc/ghi và CPU quota tương tự production. Một benchmark chỉ có một thread thường không cho biết chi phí contention. Ngược lại, benchmark chỉ có contention cực cao cũng không đại diện workload thực tế.

## 18. Quy trình chọn CAS và memory mode

1. Xác định state nào được chia sẻ và invariant cần bảo vệ.
2. Xác định thao tác là read/write đơn lẻ, read-modify-write một biến hay cập nhật nhiều field.
3. Nếu API atomic có sẵn đáp ứng nhu cầu, ưu tiên dùng API đó.
4. Nếu cần VarHandle, chọn đúng handle và coordinate type; xác nhận access mode được hỗ trợ.
5. Chọn memory mode tối thiểu nhưng đủ: plain cho truy cập đã được đồng bộ bên ngoài, opaque cho coherence một biến, acquire/release cho publication một chiều, volatile cho semantics mạnh hơn.
6. Nếu cần cập nhật có điều kiện, dùng strong CAS hoặc CAS loop; chỉ dùng weak CAS khi đã xử lý spurious failure.
7. Kiểm tra ABA nếu thuật toán phụ thuộc lịch sử trạng thái hoặc identity của node.
8. Xem xét contention và tính chất tiến triển; tránh busy-spin kéo dài.
9. Benchmark bằng JMH và stress-test các invariant trên nhiều interleaving.
10. Ghi rõ giao thức bộ nhớ trong code comment/API contract để người bảo trì biết mọi thread phải dùng access mode nào.

## 19. Những điểm cần ghi nhớ

- CAS so sánh giá trị hiện tại với expected và cập nhật nguyên tử nếu khớp.
- CAS cung cấp atomicity cho một vị trí; không tự biến nhiều field thành một giao dịch.
- CAS loop phải đọc lại và tính lại sau thất bại; contention có thể làm retry nhiều lần.
- Strong CAS không thất bại giả; weak CAS có thể thất bại giả và thường cần vòng retry.
- Compare-and-exchange trả về witness value, hữu ích khi cập nhật thất bại và cần biết giá trị đã quan sát.
- ABA xảy ra khi trạng thái đổi A → B → A; stamp/version/mark giúp phân biệt thế hệ trạng thái.
- Atomic classes là lựa chọn đơn giản khi thao tác có sẵn đáp ứng nhu cầu; `LongAdder` tối ưu cập nhật thống kê dưới contention nhưng `sum()` không phải snapshot atomic khi đang cập nhật.
- VarHandle từ Java 9 cho phép truy cập field, static field, array và vị trí được hỗ trợ bằng nhiều access mode.
- Plain không thêm ordering; opaque bảo đảm coherence cùng biến; acquire/release tạo ordering một chiều; volatile cung cấp volatile memory effects.
- Acquire/release không tự làm thao tác nhiều bước atomic; CAS/RMW hoặc lock mới xử lý cập nhật nguyên tử.
- VarHandle có các RMW mode như compare-and-set, compare-and-exchange, get-and-set, get-and-add và bitwise operations; hậu tố mode quyết định memory effects.
- Fences ràng buộc ordering nhưng không tự tạo một giao thức truyền trạng thái hoàn chỉnh.
- CAS không đồng nghĩa thuật toán lock-free hoặc wait-free; phải chứng minh tính tiến triển của toàn bộ thuật toán.
- Chọn access mode dựa trên invariant và quan hệ happens-before; ưu tiên API cấp cao khi nó diễn đạt đúng nhu cầu.

Khi chọn CAS hoặc VarHandle, hãy bắt đầu từ hợp đồng bộ nhớ mà chương trình cần: thao tác nào phải atomic, dữ liệu nào phải được công bố và thread đọc cần ordering nào. Sau đó chọn API và access mode vừa đủ, thiết kế retry/ABA rõ ràng và đo dưới contention đại diện. Cách làm này giúp tận dụng thao tác nguyên tử mà vẫn giữ chương trình đúng theo Java Memory Model.
