# Biến nguyên tử và thao tác đọc sửa ghi

## 1. Vì sao cần biến nguyên tử?

Trong chương trình đa luồng, nhiều luồng có thể cùng đọc và cập nhật một biến. Nếu thao tác chỉ gồm một lần đọc hoặc một lần ghi đơn lẻ, một biến volatile có thể hỗ trợ visibility. Nhưng nhiều nghiệp vụ cần **đọc giá trị hiện tại, tính giá trị mới rồi ghi lại** như một đơn vị không thể bị xen giữa.

Ví dụ bộ đếm:

~~~java
class Counter {
    private int value;

    public void increment() {
        value++;
    }

    public int get() {
        return value;
    }
}
~~~

Biểu thức `value++` không phải một thao tác nguyên tử. Về bản chất, nó gồm đọc giá trị, cộng một rồi ghi lại. Hai luồng có thể cùng đọc 10, cùng tính 11 và cùng ghi 11. Kết quả đúng ra phải là 12 nhưng một lần tăng đã bị mất.

Các lớp trong package `java.util.concurrent.atomic` cung cấp biến và thao tác nguyên tử để giải quyết loại cạnh tranh này. API Atomic được giới thiệu từ Java 5 và vẫn là nền tảng hữu ích trong Java hiện đại.

## 2. Thao tác đọc sửa ghi và lost update

Giả sử hai luồng cùng tăng một biến có giá trị ban đầu là 0:

~~~text
Thread A                 Thread B
--------                 --------
đọc value = 0
                         đọc value = 0
tính 0 + 1 = 1
                         tính 0 + 1 = 1
ghi value = 1
                         ghi value = 1

Kết quả thực tế: 1
Kết quả mong đợi: 2
~~~

Đây là lost update: một cập nhật bị ghi đè bởi cập nhật khác vì toàn bộ chuỗi đọc-sửa-ghi không được thực hiện nguyên tử.

Các biểu thức thường gặp có cùng vấn đề nếu dùng trên biến chia sẻ mà không đồng bộ:

- `count++` và `++count`.
- `count += amount`.
- `balance = balance - amount`.
- `if (value < limit) value++;`.
- `if (map.get(key) == null) map.put(key, value);` khi kiểm tra và cập nhật không được kết hợp nguyên tử.

Cần bảo vệ toàn bộ thao tác nghiệp vụ, không chỉ riêng lần đọc hoặc lần ghi cuối cùng.

## 3. Atomic variable là gì?

Atomic variable là biến được truy cập thông qua các lớp cung cấp thao tác nguyên tử. Với một biến số, các thao tác như tăng, giảm, cộng, đặt giá trị hoặc so sánh-và-thay-thế được thực hiện như một đơn vị không thể bị xen giữa theo hợp đồng API.

Các lớp thường dùng:

| Lớp | Kiểu dữ liệu | Công dụng |
| --- | --- | --- |
| `AtomicInteger` | int | Bộ đếm, trạng thái số nguyên, sequence |
| `AtomicLong` | long | Bộ đếm hoặc sequence phạm vi lớn |
| `AtomicBoolean` | boolean | Cờ trạng thái được cập nhật nguyên tử |
| `AtomicReference<V>` | Tham chiếu object | Thay thế nguyên tử một tham chiếu |
| `AtomicIntegerArray` | Mảng int | Cập nhật nguyên tử từng phần tử |
| `AtomicLongArray` | Mảng long | Cập nhật nguyên tử từng phần tử |
| `AtomicReferenceArray<E>` | Mảng tham chiếu | Thay thế nguyên tử từng phần tử |

Các lớp này không cần caller tự viết synchronized cho từng thao tác atomic đơn lẻ. Tuy nhiên, chúng chỉ bảo vệ những thao tác mà API cung cấp; chúng không tự biến toàn bộ object chứa atomic field thành thread-safe.

## 4. AtomicInteger: bộ đếm nguyên tử

Ví dụ đơn giản:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int increment() {
        return count.incrementAndGet();
    }

    public int currentValue() {
        return count.get();
    }
}
~~~

Nhiều luồng có thể cùng gọi `increment()`. Mỗi lần tăng được thực hiện nguyên tử, nên không bị lost update.

Ví dụ dùng chung:

~~~java
final RequestCounter counter = new RequestCounter();

Runnable task = new Runnable() {
    @Override
    public void run() {
        counter.increment();
    }
};

Thread first = new Thread(task);
Thread second = new Thread(task);

first.start();
second.start();
~~~

Đoạn mã minh họa việc chia sẻ cùng một counter. Trong ứng dụng thực tế, cần join hoặc một cơ chế hoàn tất phù hợp trước khi kiểm tra kết quả cuối cùng.

Các thao tác atomic vẫn có chi phí đồng bộ ở mức bộ nhớ và cạnh tranh cache line. Chúng không có nghĩa là mọi cập nhật luôn nhanh hơn synchronized trong mọi workload.

## 5. Các phương thức đọc, ghi và cập nhật của AtomicInteger

Những phương thức cơ bản:

| Phương thức | Hành vi | Giá trị trả về |
| --- | --- | --- |
| `get()` | Đọc giá trị hiện tại | Giá trị hiện tại |
| `set(value)` | Ghi giá trị mới | void |
| `getAndSet(value)` | Thay giá trị | Giá trị cũ |
| `incrementAndGet()` | Tăng một | Giá trị sau khi tăng |
| `getAndIncrement()` | Tăng một | Giá trị trước khi tăng |
| `decrementAndGet()` | Giảm một | Giá trị sau khi giảm |
| `getAndDecrement()` | Giảm một | Giá trị trước khi giảm |
| `addAndGet(delta)` | Cộng delta | Giá trị sau khi cộng |
| `getAndAdd(delta)` | Cộng delta | Giá trị trước khi cộng |
| `compareAndSet(expect, update)` | Chỉ cập nhật nếu giá trị hiện tại bằng expect | boolean |

Sự khác nhau giữa `incrementAndGet()` và `getAndIncrement()` chỉ nằm ở giá trị trả về:

~~~java
AtomicInteger sequence = new AtomicInteger(10);

int after = sequence.incrementAndGet(); // 11
int before = sequence.getAndIncrement(); // 11, sau đó giá trị thành 12
~~~

Chọn phương thức theo việc caller cần giá trị trước hay sau cập nhật. Đừng đọc `get()` rồi tự cộng và `set()` nếu cần một phép tăng nguyên tử.

## 6. Vì sao volatile không làm ++ trở thành nguyên tử?

Từ khóa `volatile` hỗ trợ visibility và thứ tự bộ nhớ theo Java Memory Model. Một lần ghi vào biến volatile happens-before các lần đọc tiếp theo của chính biến đó theo thứ tự đồng bộ. Tuy nhiên, quy tắc này chỉ áp dụng cho thao tác volatile tương ứng; nó không gộp nhiều thao tác đọc-sửa-ghi thành một đơn vị nguyên tử.

Nhưng `volatile int count` không làm biểu thức `count++` thành nguyên tử.

~~~java
private volatile int count;

public void increment() {
    count++; // Vẫn là read-modify-write gồm nhiều bước.
}
~~~

Hai luồng vẫn có thể đọc cùng giá trị và ghi đè kết quả của nhau. Volatile không khóa toàn bộ chuỗi đọc-sửa-ghi.

Nếu cần tăng nguyên tử, có thể dùng:

~~~java
private final AtomicInteger count = new AtomicInteger();

public void increment() {
    count.incrementAndGet();
}
~~~

Hoặc dùng synchronized/Lock bao quanh toàn bộ thao tác. Chọn cơ chế theo invariant cần bảo vệ và mức độ phức tạp của nghiệp vụ.

## 7. Compare-and-set (CAS) là nền tảng của nhiều thao tác atomic

CAS là viết tắt của compare-and-set hoặc compare-and-swap. Một thao tác CAS nhận:

- Giá trị mong đợi `expect`.
- Giá trị mới `update`.

Nó kiểm tra giá trị hiện tại. Nếu giá trị hiện tại bằng giá trị mong đợi, nó thay bằng giá trị mới và trả `true`. Nếu không khớp, nó giữ nguyên và trả `false`.

~~~java
AtomicInteger state = new AtomicInteger(0);

boolean changed = state.compareAndSet(0, 1);

System.out.println(changed); // true nếu giá trị trước đó là 0
System.out.println(state.get()); // 1
~~~

Việc so sánh và thay thế là một thao tác nguyên tử. Nếu một luồng khác đã đổi giá trị trước khi CAS thực hiện, CAS thất bại; caller có thể đọc trạng thái mới và quyết định lại.

CAS thường được dùng để triển khai thuật toán lock-free hoặc các vòng lặp cập nhật có điều kiện. Lock-free không đồng nghĩa với wait-free: một luồng riêng lẻ vẫn có thể phải retry nhiều lần khi cạnh tranh cao.

## 8. CAS loop: cập nhật dựa trên giá trị hiện tại

Một thao tác như “đặt max nếu giá trị mới lớn hơn hiện tại” có thể triển khai bằng CAS loop:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class AtomicMaximum {
    private final AtomicInteger maximum = new AtomicInteger(Integer.MIN_VALUE);

    public void updateMax(int candidate) {
        while (true) {
            int current = maximum.get();

            if (candidate <= current) {
                return;
            }

            if (maximum.compareAndSet(current, candidate)) {
                return;
            }

            // Một luồng khác đã cập nhật trước.
            // Đọc lại current và thử với trạng thái mới.
        }
    }

    public int getMax() {
        return maximum.get();
    }
}
~~~

Vòng lặp có ba bước:

1. Đọc snapshot hiện tại.
2. Tính giá trị mong muốn dựa trên snapshot đó.
3. CAS để thay đổi nếu snapshot vẫn còn đúng.

Nếu CAS thất bại, không được dùng tiếp kết quả tính từ snapshot cũ; cần đọc lại và tính lại.

Không đặt side effect không thể lặp lại bên trong CAS loop. Phần thân vòng lặp có thể chạy nhiều lần, nên việc gửi email, ghi giao dịch hoặc tăng một counter khác trong đó có thể bị thực hiện lặp. Hãy giới hạn phần tính toán trong loop ở phép tính thuần hoặc có thể lặp an toàn.

## 9. AtomicLong và sequence

Khi cần bộ đếm phạm vi lớn hơn int, dùng `AtomicLong`:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class IdSequence {
    private final AtomicLong nextId = new AtomicLong(1000L);

    public long next() {
        return nextId.getAndIncrement();
    }
}
~~~

Mỗi lần gọi `next()` nhận một giá trị khác nhau nếu mọi luồng dùng cùng instance và không reset sequence theo cách cạnh tranh.

AtomicLong hữu ích cho:

- Sequence ID trong phạm vi một JVM.
- Bộ đếm số sự kiện.
- Số byte hoặc request đã xử lý.
- Timestamp/sequence logic cần cập nhật nguyên tử.
- Version đơn giản của một trạng thái.

AtomicLong không tạo sequence bền vững qua restart hoặc giữa nhiều JVM. Nếu ID cần duy nhất toàn hệ thống, cần một nguồn cấp phát có phạm vi phù hợp như database sequence, distributed ID service hoặc thuật toán ID được thiết kế cho nhiều node.

## 10. AtomicBoolean cho cờ trạng thái

`AtomicBoolean` phù hợp với một trạng thái đúng/sai được nhiều luồng cùng quan sát hoặc thay đổi.

Ví dụ chỉ cho phép một luồng thực hiện bước khởi tạo:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public final class Initializer {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startOnce() {
        return started.compareAndSet(false, true);
    }
}
~~~

Chỉ một lời gọi có thể đổi false thành true thành công. Các luồng còn lại nhận false và biết bước khởi tạo đã được một luồng khác giành quyền.

Cần phân biệt cờ “đã bắt đầu” với “đã hoàn tất”. Nếu started được đặt true trước khi công việc khởi tạo xong, luồng khác không nên suy ra rằng tài nguyên đã sẵn sàng. Với trạng thái nhiều bước, dùng enum hoặc một object state rõ ràng, cùng cơ chế đồng bộ phù hợp.

Không dùng AtomicBoolean làm cơ chế singleton tổng quát nếu cần công bố một object; có thể dùng initialization-on-demand holder, volatile double-checked locking đúng cách hoặc các cơ chế khởi tạo chuẩn khác.

## 11. AtomicReference cho tham chiếu object

`AtomicReference<V>` cung cấp thao tác nguyên tử trên một tham chiếu:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> current =
        new AtomicReference<String>("draft");

String old = current.getAndSet("published");

boolean changed = current.compareAndSet("published", "archived");
~~~

Các thao tác này thay thế tham chiếu như một đơn vị. Chúng không tự đồng bộ trạng thái bên trong object được tham chiếu.

Ví dụ, nếu `AtomicReference<List<String>>` chứa một `ArrayList`, CAS chỉ bảo vệ việc thay tham chiếu list; nó không làm các lần `list.add(...)` thread-safe.

Với `AtomicReference.compareAndSet(expect, update)`, việc so sánh tham chiếu dùng identity (`==`), không dùng `equals()`. Nếu cần phân biệt phiên bản object, có thể dùng một object immutable mới cho mỗi lần cập nhật hoặc dùng cấu trúc có version/stamp.

## 12. Cập nhật nhiều trường bằng AtomicReference và object bất biến

Một atomic variable chỉ bảo vệ một giá trị. Nếu nhiều trường phải thay đổi nhất quán, có thể gom chúng vào một object immutable rồi thay toàn bộ tham chiếu bằng CAS.

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class AccountState {
    final long balance;
    final long version;

    AccountState(long balance, long version) {
        this.balance = balance;
        this.version = version;
    }
}

final class Account {
    private final AtomicReference<AccountState> state =
            new AtomicReference<AccountState>(
                    new AccountState(1000L, 0L)
            );

    public boolean withdraw(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        while (true) {
            AccountState current = state.get();

            if (current.balance < amount) {
                return false;
            }

            AccountState updated = new AccountState(
                    current.balance - amount,
                    current.version + 1
            );

            if (state.compareAndSet(current, updated)) {
                return true;
            }
        }
    }

    public AccountState snapshot() {
        return state.get();
    }
}
~~~

Balance và version nằm trong cùng một object immutable. CAS thay cả snapshot cùng lúc, nên reader không quan sát một balance mới nhưng version cũ trong cùng tham chiếu.

Vòng lặp có thể tạo nhiều candidate khi cạnh tranh; chỉ một candidate dựa trên snapshot cụ thể được cài đặt thành công. Mọi tính toán trong loop phải có thể lặp an toàn.

Nếu invariant phức tạp, cập nhật tốn kém hoặc contention cao, synchronized/Lock có thể đơn giản và dễ bảo trì hơn. AtomicReference không phải lựa chọn mặc định cho mọi object.

## 13. ABA problem và cách nhận diện phiên bản

CAS thông thường chỉ so sánh giá trị hiện tại với giá trị mong đợi. Có thể xảy ra tình huống giá trị thay đổi A → B → A. Khi luồng đầu quay lại CAS với kỳ vọng A, CAS thấy A và thành công dù trạng thái đã trải qua một chu kỳ thay đổi.

Đây là ABA problem. Nó đặc biệt đáng quan tâm khi giá trị đại diện cho trạng thái có lịch sử hoặc quyền sở hữu, ví dụ node trong cấu trúc dữ liệu lock-free hoặc phiên bản tài nguyên.

Một cách xử lý là gắn version/stamp với tham chiếu bằng `AtomicStampedReference`:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> ref =
        new AtomicStampedReference<String>(initial, 0);

int[] stampHolder = new int[1];
String current = ref.get(stampHolder);

int expectedStamp = stampHolder[0];

boolean changed = ref.compareAndSet(
        current,
        "B",
        expectedStamp,
        expectedStamp + 1
);
~~~

Stamp thay đổi cùng mỗi lần cập nhật theo giao thức ứng dụng. Khi giá trị quay lại A nhưng stamp đã khác, CAS với stamp cũ thất bại.

Stamp có phạm vi hữu hạn và có thể tràn; không dùng nó như version bền vững vô hạn. Nếu cần version nghiệp vụ, hãy chọn kiểu và chiến lược version phù hợp.

`AtomicMarkableReference` cung cấp một bit đánh dấu cùng tham chiếu, hữu ích khi chỉ cần phân biệt trạng thái marked/unmarked thay vì version số.

## 14. Atomic array

Khi cần cập nhật độc lập từng phần tử của mảng, có thể dùng `AtomicIntegerArray` hoặc `AtomicLongArray`:

~~~java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(3);

counts.incrementAndGet(0);
counts.addAndGet(1, 5);

int first = counts.get(0);
int second = counts.get(1);
~~~

Mỗi thao tác trên một index được hỗ trợ là nguyên tử. Điều này không làm cho một chuỗi cập nhật trên nhiều index trở thành transaction. Nếu invariant liên quan đồng thời nhiều phần tử, cần một cơ chế phối hợp bổ sung.

Không truy cập mảng backing bên ngoài để sửa trực tiếp các giá trị nếu mục tiêu là dùng atomic array; hãy thực hiện qua API của đối tượng atomic array.

## 15. LongAdder và LongAccumulator cho cập nhật có tranh chấp cao

Từ Java 8, `LongAdder` và `LongAccumulator` bổ sung lựa chọn cho các phép tổng hợp số khi nhiều luồng cập nhật đồng thời.

Ví dụ bộ đếm thống kê:

~~~java
import java.util.concurrent.atomic.LongAdder;

LongAdder requestCount = new LongAdder();

requestCount.increment();
requestCount.add(5L);

long total = requestCount.sum();
~~~

LongAdder phân tán cập nhật trên nhiều ô nội bộ để giảm contention trong một số workload nhiều writer. Đổi lại, `sum()` trong lúc có cập nhật đồng thời không phải snapshot nguyên tử của toàn bộ phép cộng. Nó phù hợp cho thống kê và telemetry hơn là cấp phát ID duy nhất hoặc điều phối trạng thái cần giá trị chính xác tại một điểm đồng bộ.

LongAccumulator cho phép tích lũy bằng một hàm kết hợp và giá trị identity:

~~~java
import java.util.concurrent.atomic.LongAccumulator;

LongAccumulator maximum =
        new LongAccumulator(Long::max, Long.MIN_VALUE);

maximum.accumulate(12L);
maximum.accumulate(35L);

long currentMax = maximum.get();
~~~

Ví dụ dùng method reference và cần Java 8+. Hàm tích lũy cần phù hợp với cách kết hợp các cập nhật độc lập; thường nên có tính kết hợp và giao hoán để kết quả không phụ thuộc thứ tự phân phối cập nhật.

Không thay AtomicLong bằng LongAdder nếu caller cần mỗi lần tăng trả về một sequence duy nhất hoặc cần compare-and-set trên giá trị tổng.

## 16. Atomic, synchronized và Lock: chọn theo phạm vi invariant

| Nhu cầu | Cơ chế nên cân nhắc | Ghi chú |
| --- | --- | --- |
| Tăng/giảm một bộ đếm | AtomicInteger/AtomicLong | Thao tác đơn giản, nguyên tử |
| Đặt cờ một lần | AtomicBoolean.compareAndSet | Một luồng giành chuyển trạng thái |
| Thay thế một tham chiếu | AtomicReference | CAS theo identity của tham chiếu |
| Cập nhật nhiều trường cùng nhau | synchronized hoặc Lock; hoặc immutable state + AtomicReference | Cần bảo vệ invariant toàn bộ |
| Nhiều bước cần chờ điều kiện | Lock + Condition | Atomic không thay thế condition wait |
| Thống kê nhiều writer, không cần snapshot tức thời chính xác | LongAdder | Java 8+, tối ưu cho contention |
| Cấu trúc dữ liệu phức tạp lock-free | Atomic/CAS hoặc thư viện chuyên dụng | Cần hiểu ABA, retry và memory ordering |

Atomic thường phù hợp với một trạng thái nhỏ, thao tác cập nhật rõ ràng. Khi logic gồm nhiều bước hoặc nhiều biến liên quan, khóa có thể dễ hiểu hơn.

Đừng chọn atomic chỉ vì nghĩ lock luôn chậm. Hiệu năng phụ thuộc contention, số lõi, cache coherence, thời gian giữ khóa và workload. Đo bằng benchmark đại diện trước khi tối ưu.

## 17. Memory visibility và Java Memory Model

Các lớp Atomic không chỉ cung cấp indivisibility cho thao tác cập nhật. Chúng còn có memory effects tương tự các truy cập volatile theo hợp đồng của từng phương thức.

Ví dụ:

- `get()` có ngữ nghĩa đọc volatile.
- `set(value)` có ngữ nghĩa ghi volatile.
- `compareAndSet` và các thao tác read-modify-write atomic cung cấp hiệu ứng bộ nhớ được quy định cho thao tác đó.

Khi một luồng cập nhật atomic và luồng khác đọc cùng biến atomic, các hiệu ứng bộ nhớ giúp công bố trạng thái theo Java Memory Model.

Tuy nhiên, visibility của một atomic variable không tự bảo vệ mọi trường khác trong object. Nếu một object có `AtomicInteger count` và một trường `String status` mutable, thao tác tăng count không tự tạo transaction cho status.

Khi công bố một object qua atomic reference, các hành động khởi tạo trước khi công bố được nhìn thấy theo quan hệ bộ nhớ tương ứng. Các lần sửa object mutable sau đó vẫn cần đồng bộ riêng.

## 18. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng volatile rồi gọi ++ | Vẫn có lost update | Dùng atomic increment hoặc khóa toàn thao tác |
| Gọi get, tự cộng rồi set | Hai luồng có thể ghi đè nhau | Dùng addAndGet/getAndAdd |
| CAS thất bại nhưng vẫn dùng snapshot cũ | Ghi dựa trên trạng thái lỗi thời | Đọc lại và tính lại trong loop |
| Đặt side effect trong CAS loop | Retry có thể thực hiện side effect nhiều lần | Chỉ tính toán thuần trong loop |
| Nghĩ AtomicReference làm object value thread-safe | Chỉ tham chiếu được cập nhật nguyên tử | Dùng immutable value hoặc đồng bộ object |
| Dùng AtomicLong làm ID duy nhất giữa nhiều JVM | Sequence chỉ duy nhất trong phạm vi instance nếu không phối hợp | Dùng nguồn ID phân tán phù hợp |
| Dùng LongAdder để cấp sequence | sum không phải phép cấp phát nguyên tử từng ID | Dùng AtomicLong |
| Không xét ABA | CAS có thể thành công dù trạng thái đã đổi qua một chu kỳ | Dùng version/stamp khi lịch sử trạng thái quan trọng |
| Cập nhật nhiều atomic field riêng rẽ | Reader có thể thấy trạng thái trung gian | Dùng lock chung hoặc immutable aggregate |
| Giả định atomic luôn nhanh hơn synchronized | Có thể chậm khi contention hoặc loop retry cao | Đo workload và chọn cơ chế đơn giản nhất đáp ứng invariant |
| Không phân biệt giá trị trả về trước/sau | Dùng nhầm sequence hoặc counter | Chọn getAndIncrement hay incrementAndGet đúng mục đích |

## 19. Bài tập thực hành

**Bài tập 1 — Lost update.** Viết bộ đếm dùng int thường, cho nhiều thread cùng tăng hàng nghìn lần và so sánh kết quả với giá trị mong đợi. Thay bằng AtomicInteger và quan sát khác biệt.

**Bài tập 2 — getAndIncrement và incrementAndGet.** Viết ví dụ cấp sequence cho nhiều thread. Ghi lại giá trị trả về của hai phương thức và giải thích sự khác nhau giữa giá trị trước và sau cập nhật.

**Bài tập 3 — CAS loop.** Viết phương thức cập nhật giá trị lớn nhất bằng AtomicInteger.compareAndSet. Tạo nhiều thread gửi candidate ngẫu nhiên và kiểm tra max cuối cùng.

**Bài tập 4 — Cờ khởi tạo.** Dùng AtomicBoolean.compareAndSet để bảo đảm chỉ một thread giành quyền bắt đầu khởi tạo. Mở rộng trạng thái để phân biệt STARTED, READY và FAILED.

**Bài tập 5 — Immutable state.** Xây dựng AccountState có balance và version, lưu trong AtomicReference. Cài đặt deposit/withdraw bằng CAS loop và kiểm tra invariant balance không âm.

**Bài tập 6 — ABA.** Mô phỏng một tham chiếu chuyển A → B → A. Quan sát CAS trên AtomicReference có thể thành công với giá trị A cũ; sau đó thử AtomicStampedReference để phân biệt version.

**Bài tập 7 — AtomicLong và LongAdder.** Dùng cả hai để đếm request dưới nhiều writer. So sánh mục đích, khả năng lấy sequence và ý nghĩa của sum trong lúc cập nhật đồng thời.

**Bài tập 8 — Chọn cơ chế đồng bộ.** Với ba bài toán: counter đơn, cập nhật đồng thời balance và version, chờ trạng thái READY, chọn atomic, lock hoặc Condition. Giải thích invariant cần bảo vệ ở mỗi bài toán.

## 20. Ghi nhớ

- Thao tác đọc-sửa-ghi như `count++` gồm nhiều bước và có thể gây lost update khi nhiều luồng cùng thực hiện.
- AtomicInteger, AtomicLong, AtomicBoolean và AtomicReference cung cấp các thao tác nguyên tử cho một giá trị hoặc một tham chiếu.
- Dùng `incrementAndGet`/`getAndIncrement`, `addAndGet`/`getAndAdd` theo việc caller cần giá trị trước hay sau cập nhật.
- CAS so sánh trạng thái hiện tại với giá trị mong đợi rồi cập nhật trong một bước; khi thất bại cần đọc lại và tính lại.
- Volatile hỗ trợ visibility nhưng không làm compound read-modify-write trở thành nguyên tử.
- AtomicReference chỉ bảo vệ thay đổi tham chiếu; object mutable bên trong vẫn cần immutable design hoặc đồng bộ riêng.
- Atomic thao tác trên một biến không tự bảo vệ invariant nhiều trường; cân nhắc Lock/synchronized hoặc immutable aggregate được thay bằng CAS.
- ABA có thể cần version/stamp nếu việc quay lại cùng giá trị không đồng nghĩa trạng thái chưa thay đổi.
- LongAdder/LongAccumulator (Java 8+) phù hợp cho tổng hợp dưới contention cao, nhưng không thay thế AtomicLong khi cần sequence hoặc CAS chính xác.
- Chọn atomic theo invariant và workload; atomic không mặc định nhanh hơn khóa trong mọi trường hợp.

