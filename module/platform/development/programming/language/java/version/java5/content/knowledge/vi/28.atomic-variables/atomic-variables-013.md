# Lựa chọn khóa hoặc biến nguyên tử theo phạm vi cập nhật

## 1. Bối cảnh và mục tiêu

Khi nhiều luồng cùng cập nhật trạng thái dùng chung, ta thường cân nhắc hai nhóm công cụ: khóa như `synchronized`/`ReentrantLock` và biến nguyên tử như `AtomicInteger`/`AtomicReference`. Cả hai đều giúp phối hợp truy cập đồng thời, nhưng giải quyết những phạm vi khác nhau.

**Biến nguyên tử phù hợp khi invariant có thể biểu diễn bằng một giá trị được cập nhật nguyên tử. Khóa phù hợp khi một thao tác phải bảo vệ nhiều biến, nhiều bước hoặc một đoạn trạng thái có quan hệ với nhau.**

Các lớp trong `java.util.concurrent.atomic` được đưa vào Java 5 và vẫn áp dụng trong Java hiện đại. API Java 8+ bổ sung các hàm cập nhật như `updateAndGet` và `LongAdder`; chúng hữu ích trong đúng workload nhưng không thay thế quy tắc chọn phạm vi đồng bộ.

Sau bài học, bạn có thể:

- Xác định invariant của trạng thái trước khi chọn cơ chế đồng bộ.
- Dùng atomic cho bộ đếm, cờ trạng thái, tham chiếu và cập nhật compare-and-set.
- Dùng lock khi cần cập nhật nhiều field như một đơn vị.
- Dùng `AtomicReference` để thay thế một snapshot bất biến gồm nhiều field.
- Phân biệt `AtomicLong` với `LongAdder` theo yêu cầu nhất quán và thông lượng.
- Nhận diện lỗi check-then-act, side effect trong CAS loop, ABA và tràn số.

## 2. Bắt đầu từ invariant, không bắt đầu từ tên API

Trước khi chọn công cụ, hãy mô tả điều gì phải luôn đúng sau mỗi thao tác đồng thời.

Ví dụ:

- Bộ đếm số request chỉ có một giá trị cần tăng/giảm độc lập.
- Cờ `started` chỉ được chuyển từ `false` sang `true` một lần.
- Hai field `available` và `reserved` phải luôn có tổng bằng dung lượng ban đầu.
- Chuyển tiền phải giảm số dư tài khoản A và tăng số dư B như một giao dịch.
- Một cấu hình gồm endpoint, timeout và phiên bản phải được reader nhìn thấy như một snapshot đồng nhất.

Hai trường hợp đầu thường phù hợp với atomic đơn. Các trường hợp liên quan nhiều giá trị cần một khóa bao trọn thao tác hoặc một tham chiếu atomic tới object trạng thái bất biến.

| Phạm vi invariant | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một số nguyên độc lập, tăng/giảm hoặc CAS | `AtomicInteger` / `AtomicLong` | Phép cập nhật một biến được thực hiện nguyên tử. |
| Một cờ bật/tắt hoặc claim một lần | `AtomicBoolean` | Có thể chuyển trạng thái có điều kiện bằng CAS. |
| Một tham chiếu tới trạng thái bất biến | `AtomicReference` | Thay toàn bộ snapshot bằng một lần compare-and-set. |
| Nhiều field mutable phải nhất quán cùng lúc | `synchronized` hoặc `Lock` | Khóa bao trọn chuỗi đọc-sửa-ghi. |
| Nhiều thao tác cần chờ một điều kiện | `Lock` + `Condition` hoặc monitor | Có cơ chế chờ và đánh thức gắn với invariant. |
| Bộ đếm telemetry có nhiều writer, chỉ cần tổng gần nhất | `LongAdder` (Java 8+) | Giảm tranh chấp cập nhật; đọc tổng không phải snapshot nguyên tử khi đang ghi. |

Không nên chọn atomic chỉ vì nó có chữ “concurrent” hoặc chọn lock chỉ vì dữ liệu có nhiều field. Một object trạng thái bất biến được công bố qua `AtomicReference` vẫn có thể cập nhật nhiều field như một đơn vị.

## 3. Khi nào một biến nguyên tử là đủ?

### 3.1. Bộ đếm độc lập với AtomicInteger

Phép tăng thông thường không nguyên tử:

~~~java
count++;
~~~

Đây là chuỗi đọc giá trị, cộng một rồi ghi lại. Hai luồng có thể cùng đọc một giá trị và làm mất một lần tăng.

Dùng `AtomicInteger`:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class RequestCounter {
    private final AtomicInteger count = new AtomicInteger();

    public int recordRequest() {
        return count.incrementAndGet();
    }

    public int current() {
        return count.get();
    }
}
~~~

`incrementAndGet` thực hiện tăng và trả giá trị mới như một thao tác nguyên tử. Nếu cần trả giá trị cũ, dùng `getAndIncrement`. Với bộ đếm có thể vượt phạm vi `int`, cân nhắc `AtomicLong`.

### 3.2. Cờ chuyển trạng thái một lần với AtomicBoolean

Ví dụ một tác vụ chỉ được khởi tạo một lần:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

public class OneTimeInitializer {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startIfNeeded() {
        if (!started.compareAndSet(false, true)) {
            return false;
        }

        initialize();
        return true;
    }

    private void initialize() {
        // Khởi tạo tài nguyên.
    }
}
~~~

Chỉ một luồng có thể đổi trạng thái từ `false` sang `true` thành công. Những luồng khác nhận `false` và không chạy nhánh khởi tạo.

Tuy nhiên, mẫu này đánh dấu `started` trước khi `initialize()` hoàn tất. Nếu khởi tạo ném exception, cờ vẫn là `true` và các lần gọi sau không thử lại. Nếu nghiệp vụ cần các trạng thái NEW/STARTING/READY/FAILED, hãy mô hình hóa state rõ ràng bằng lock hoặc `AtomicReference` thay vì một boolean đơn.

## 4. Khi thao tác cần nhiều field: dùng khóa

Giả sử kho hàng có hai giá trị:

- `available`: số lượng còn trong kho.
- `reserved`: số lượng đã giữ chỗ.

Invariant: tổng hai giá trị không được vượt quá dung lượng ban đầu; thao tác reserve phải giảm available và tăng reserved cùng nhau.

Nếu dùng hai `AtomicInteger` riêng biệt:

~~~java
available.decrementAndGet();
reserved.incrementAndGet();
~~~

Mỗi phép cập nhật riêng lẻ là nguyên tử, nhưng cặp cập nhật không phải một transaction. Reader có thể quan sát trạng thái sau khi available đã giảm nhưng reserved chưa tăng. Một luồng khác cũng có thể chen vào giữa hai bước và làm sai logic kiểm tra.

Dùng một khóa chung:

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantLock;

public class Inventory {
    private final Lock lock = new ReentrantLock();
    private int available;
    private int reserved;

    public Inventory(int initialQuantity) {
        if (initialQuantity < 0) {
            throw new IllegalArgumentException("negative quantity");
        }
        available = initialQuantity;
    }

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        lock.lock();
        try {
            if (available < quantity) {
                return false;
            }
            available -= quantity;
            reserved += quantity;
            return true;
        } finally {
            lock.unlock();
        }
    }

    public int[] snapshot() {
        lock.lock();
        try {
            return new int[] { available, reserved };
        } finally {
            lock.unlock();
        }
    }
}
~~~

Write critical section bảo vệ cả kiểm tra điều kiện lẫn hai phép cập nhật. Reader muốn quan sát hai giá trị nhất quán cũng phải lấy cùng khóa trong toàn bộ thao tác snapshot.

Có thể dùng `synchronized` thay cho `ReentrantLock` nếu không cần timeout, interruptible acquisition hoặc `Condition`. Ưu tiên cách đơn giản nhất đáp ứng được hợp đồng đồng bộ.

## 5. AtomicReference cho nhiều field trong một snapshot

Nhiều field không nhất thiết buộc ta dùng lock nếu có thể gom chúng vào một object bất biến và thay thế tham chiếu như một đơn vị.

Ví dụ cấu hình dịch vụ:

~~~java
import java.util.concurrent.atomic.AtomicReference;

final class ServiceConfig {
    final String endpoint;
    final int timeoutMillis;
    final long version;

    ServiceConfig(String endpoint, int timeoutMillis, long version) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
        this.version = version;
    }
}

public class ConfigStore {
    private final AtomicReference<ServiceConfig> current =
            new AtomicReference<ServiceConfig>(
                    new ServiceConfig("https://initial.example", 1000, 1L));

    public ServiceConfig read() {
        return current.get();
    }

    public void publish(
            String endpoint, int timeoutMillis, long version) {
        ServiceConfig replacement =
                new ServiceConfig(endpoint, timeoutMillis, version);
        current.set(replacement);
    }
}
~~~

Reader lấy một tham chiếu và sử dụng một phiên bản cấu hình có các field final. Writer chuẩn bị object mới rồi thay tham chiếu. Reader đang giữ object cũ tiếp tục thấy snapshot cũ; reader lấy sau khi publish thấy snapshot mới.

Phương thức `set` trong ví dụ là thay thế vô điều kiện. Nếu nhiều writer cùng publish và mỗi writer phải dựa trên phiên bản đã đọc, một writer có thể ghi đè kết quả của writer khác. Khi đó dùng `compareAndSet` như ví dụ tiếp theo để chỉ publish nếu tham chiếu vẫn là phiên bản mà writer đã quan sát.

Nếu có nhiều writer và cần chỉ cập nhật khi trạng thái vẫn là phiên bản đã đọc, dùng `compareAndSet`:

~~~java
public boolean changeTimeout(int newTimeout) {
    for (;;) {
        ServiceConfig oldValue = current.get();
        ServiceConfig newValue = new ServiceConfig(
                oldValue.endpoint,
                newTimeout,
                oldValue.version + 1L);

        if (current.compareAndSet(oldValue, newValue)) {
            return true;
        }
        // Có writer khác cập nhật; đọc lại và tính lại.
    }
}
~~~

Mỗi lần CAS thành công thay toàn bộ tham chiếu. Các field của snapshot vì vậy được quan sát cùng một phiên bản. Object nên bất biến sau khi công bố; nếu nó chứa collection mutable, cần sao chép hoặc bảo vệ collection đó riêng.

## 6. Compare-and-set và vòng lặp cập nhật

CAS (compare-and-set) so sánh giá trị hiện tại với giá trị kỳ vọng:

~~~java
boolean changed = atomic.compareAndSet(expected, update);
~~~

- Nếu giá trị hiện tại khớp `expected`, cập nhật thành `update` và trả `true`.
- Nếu không khớp, không cập nhật và trả `false`.

CAS cho phép xây dựng thao tác đọc-sửa-ghi có điều kiện mà không cần khóa độc quyền ở cấp ứng dụng. Khi có nhiều writer, một lần CAS có thể thất bại vì luồng khác đã thay đổi giá trị; caller thường đọc lại, tính lại và thử lần nữa.

Ví dụ tăng có giới hạn:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class BoundedCounter {
    private final AtomicInteger count = new AtomicInteger();
    private final int limit;

    public BoundedCounter(int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("negative limit");
        }
        this.limit = limit;
    }

    public boolean tryIncrement() {
        for (;;) {
            int current = count.get();
            if (current >= limit) {
                return false;
            }
            if (count.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }
}
~~~

Việc kiểm tra giới hạn và tăng nằm trong cùng vòng CAS. Nếu chỉ viết `if (count.get() < limit) count.incrementAndGet()`, hai luồng có thể cùng thấy còn chỗ và cùng tăng vượt giới hạn.

### 6.1. CAS loop phải tính lại từ trạng thái mới

Khi CAS thất bại, không được tiếp tục dùng giá trị cũ như thể cập nhật đã thành công. Phải đọc lại và tính lại kết quả dựa trên trạng thái hiện tại.

Không đặt side effect không thể lặp trong vòng CAS:

~~~java
for (;;) {
    int oldValue = count.get();
    chargeCreditCard(); // Sai: CAS có thể thất bại và gọi lại nhiều lần.
    if (count.compareAndSet(oldValue, oldValue + 1)) {
        break;
    }
}
~~~

Một vòng CAS có thể chạy nhiều lần. Phần tính toán bên trong phải thuần hoặc có thể lặp an toàn; chỉ thực hiện side effect sau khi cập nhật thành công, hoặc điều phối side effect bằng một giao thức riêng.

### 6.2. Các hàm cập nhật tiện dụng trong Java 8+

`AtomicInteger`, `AtomicLong` và `AtomicReference` có các phương thức như `updateAndGet`, `getAndUpdate` và `accumulateAndGet`. Chúng đóng gói CAS loop để code ngắn hơn:

~~~java
AtomicInteger count = new AtomicInteger();
int newValue = count.updateAndGet(value -> value + 1);
~~~

Function cập nhật có thể được gọi lại khi có cạnh tranh và CAS thất bại. Vì vậy, function phải không có side effect hoặc có thể được thực hiện nhiều lần an toàn. Không gửi email, ghi database hoặc tăng một bộ đếm khác bên trong function. Các overload lambda này có từ Java 8; với Java 5, viết vòng CAS bằng `get` và `compareAndSet` như ví dụ trước.

## 7. Giới hạn của atomic: nhiều biến không tự thành một transaction

Hai atomic riêng lẻ chỉ bảo đảm từng thao tác của từng biến:

~~~java
AtomicInteger debit = new AtomicInteger(100);
AtomicInteger credit = new AtomicInteger(50);

debit.addAndGet(-10);
credit.addAndGet(10);
~~~

Nếu đây là chuyển tiền, một reader có thể quan sát debit đã giảm nhưng credit chưa tăng. Nếu process dừng giữa hai lệnh, trạng thái cũng không hoàn tất. Tính nguyên tử của mỗi biến không tạo tính nguyên tử cho cả nghiệp vụ.

Các lựa chọn:

1. Dùng một lock chung cho cả hai tài khoản và mọi thao tác đọc liên quan.
2. Biểu diễn toàn bộ trạng thái liên quan trong một object bất biến rồi cập nhật một `AtomicReference` bằng CAS.
3. Dùng transaction của tầng lưu trữ nếu dữ liệu nằm trong database và cần bảo đảm qua nhiều process.

Không dùng hai atomic độc lập để thay thế một transaction chỉ vì mỗi phép cộng/trừ đều nguyên tử.

## 8. AtomicInteger/AtomicLong hay LongAdder?

`LongAdder` được bổ sung trong Java 8 để hỗ trợ bộ đếm có nhiều luồng cập nhật đồng thời. Nó phân tán tranh chấp cập nhật qua nhiều vùng nội bộ và kết hợp chúng khi đọc tổng.

| Tiêu chí | `AtomicLong` | `LongAdder` |
| --- | --- | --- |
| Cập nhật | Một giá trị nguyên tử chung. | Phân tán cập nhật để giảm tranh chấp. |
| Đọc | `get()` trả giá trị hiện tại theo ngữ nghĩa atomic. | `sum()` cộng các vùng; trong lúc cập nhật đồng thời không phải snapshot nguyên tử. |
| CAS có điều kiện | Có `compareAndSet`. | Không cung cấp giao thức CAS trên tổng. |
| Dùng làm quota/sequence cần chính xác | Phù hợp hơn. | Không phù hợp nếu quyết định cần tổng tuyến tính chính xác. |
| Telemetry và thống kê throughput cao | Có thể dùng. | Thường phù hợp khi nhiều writer. |

Ví dụ thống kê:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> requestCounts =
        new ConcurrentHashMap<String, LongAdder>();

public void record(String endpoint) {
    LongAdder adder = requestCounts.get(endpoint);
    if (adder == null) {
        LongAdder candidate = new LongAdder();
        LongAdder existing =
                requestCounts.putIfAbsent(endpoint, candidate);
        adder = (existing == null) ? candidate : existing;
    }
    adder.increment();
}
~~~

Đây là cách dùng tương thích Java 8 trở lên. Với Java 5, dùng `AtomicLong` hoặc `AtomicInteger`. Không dùng `LongAdder.sum()` làm điều kiện cứng kiểu “nếu tổng dưới quota thì cho phép thêm”; nhiều luồng có thể cùng kiểm tra một tổng quan sát và vượt giới hạn.

## 9. ABA và trạng thái quay về giá trị cũ

CAS thường kiểm tra giá trị hiện tại có bằng giá trị kỳ vọng hay không. Với một tham chiếu, có thể xảy ra tình huống:

1. Thread A đọc tham chiếu X.
2. Thread B đổi X thành Y.
3. Thread B đổi Y trở lại đúng tham chiếu X.
4. Thread A CAS từ X sang Z thành công vì tham chiếu hiện tại lại là X.

Thread A không biết trạng thái đã từng thay đổi. Đây là vấn đề ABA. Nó quan trọng khi thuật toán cần biết không có bất kỳ thay đổi trung gian nào, chứ không chỉ cần biết giá trị hiện tại bằng giá trị cũ.

Nếu cần phát hiện thay đổi phiên bản, cân nhắc `AtomicStampedReference` để gắn stamp/version với tham chiếu hoặc thiết kế một object trạng thái có version tăng đơn điệu:

~~~java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> state =
        new AtomicStampedReference<String>(initial, 1);

int[] stampHolder = new int[1];
String observed = state.get(stampHolder);
int observedStamp = stampHolder[0];

state.compareAndSet(
        observed,
        "B",
        observedStamp,
        observedStamp + 1);
~~~

Stamp giúp phân biệt hai lần xuất hiện của cùng tham chiếu nếu version được tăng đúng quy tắc. Nó không tự giải quyết mọi vấn đề vòng đời object; cần quy định rõ khi nào version được tăng và tránh để stamp quay vòng trong khoảng mà thuật toán còn giữ snapshot cũ.

Với nhiều ứng dụng nghiệp vụ, dùng object bất biến có trường version và CAS trên `AtomicReference` là cách dễ đọc hơn.

## 10. Memory visibility của biến nguyên tử

Các lớp atomic không chỉ làm phép cập nhật nguyên tử; chúng còn cung cấp các hiệu ứng bộ nhớ theo hợp đồng API. Một lần ghi atomic và lần đọc atomic tương ứng có thể dùng để công bố trạng thái giữa các luồng.

Ví dụ, nếu writer khởi tạo object trước khi đặt tham chiếu vào `AtomicReference`, reader lấy được tham chiếu đó sẽ nhìn thấy các phép ghi khởi tạo diễn ra trước khi công bố:

~~~java
final class Settings {
    final String region;
    final int timeout;

    Settings(String region, int timeout) {
        this.region = region;
        this.timeout = timeout;
    }
}

AtomicReference<Settings> current =
        new AtomicReference<Settings>();

Settings settings = new Settings("ap-southeast-1", 2000);
current.set(settings);

// Luồng khác:
Settings visible = current.get();
~~~

Dùng object bất biến giúp việc publication và đọc snapshot dễ lý giải. Nếu object mutable tiếp tục bị sửa sau khi đặt vào atomic reference, các phép sửa đó cần cơ chế visibility và đồng bộ riêng; atomic reference không biến toàn bộ object thành atomic.

## 11. Tràn số và các giới hạn miền giá trị

`AtomicInteger` và `AtomicLong` tuân theo phép toán số nguyên Java. Khi vượt phạm vi kiểu, giá trị quay vòng theo biểu diễn hai bù; phép tăng không tự ném exception vì overflow.

Nếu bộ đếm có giới hạn nghiệp vụ, phải kiểm tra giới hạn trong cùng thao tác nguyên tử như ví dụ `BoundedCounter`. Không kiểm tra bằng một lần `get()` rồi gọi `incrementAndGet()` riêng.

Với sequence ID, cần quyết định trước hành vi khi gần chạm giới hạn: từ chối, chuyển sang kiểu rộng hơn, tái khởi tạo theo giao thức hoặc dùng nguồn ID khác. Không giả định atomic class tự bảo vệ khỏi overflow.

## 12. Bảng quyết định: khóa hay atomic?

| Câu hỏi | Nếu câu trả lời là có | Hướng chọn |
| --- | --- | --- |
| Chỉ có một giá trị cần cập nhật nguyên tử? | Bộ đếm, cờ hoặc một tham chiếu. | Atomic phù hợp. |
| Cần kiểm tra điều kiện rồi cập nhật cùng một biến? | Ví dụ tăng không vượt limit. | CAS loop hoặc phương thức atomic có điều kiện. |
| Nhiều field phải thay đổi như một đơn vị? | Ví dụ debit/credit hoặc available/reserved. | Lock chung hoặc immutable state trong AtomicReference. |
| Cần chờ điều kiện và đánh thức luồng? | Ví dụ đợi queue không rỗng. | Condition/monitor hoặc BlockingQueue phù hợp. |
| Chỉ đo telemetry với nhiều writer? | Chấp nhận tổng quan sát không phải snapshot nguyên tử trong lúc cập nhật. | LongAdder (Java 8+). |
| Phải thực hiện I/O hoặc callback trong quy trình? | Công việc chậm hoặc có side effect. | Không giữ lock lâu; tách phần I/O khỏi vùng tới hạn và dùng giao thức cập nhật rõ ràng. |
| Đoạn code đơn giản và tranh chấp thấp? | Một invariant nhỏ. | synchronized thường dễ đọc và đủ dùng. |

Một quy trình lựa chọn thực tế:

1. Viết invariant bằng câu ngắn.
2. Xác định invariant liên quan một biến, một tham chiếu hay nhiều biến.
3. Chọn thao tác atomic hoặc khóa bao trọn invariant.
4. Xác định hành vi khi interrupt, retry, timeout và exception.
5. Đo hiệu năng dưới workload thật; không giả định CAS luôn nhanh hơn lock.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `count++` an toàn vì biến là `int`. | Phép tăng gồm đọc-sửa-ghi; dùng atomic hoặc khóa. |
| Hai AtomicInteger tạo thành một transaction. | Mỗi biến được cập nhật riêng; cần lock chung hoặc một AtomicReference tới state. |
| `get()` rồi `incrementAndGet()` là kiểm tra-và-tăng nguyên tử. | Luồng khác có thể chen vào; dùng CAS loop hoặc khóa. |
| CAS thành công nghĩa là vòng lặp chỉ chạy một lần. | CAS có thể thất bại nhiều lần; phần tính toán phải an toàn khi lặp. |
| Có thể gọi thanh toán hoặc gửi email trong CAS loop. | Side effect có thể bị thực hiện nhiều lần; chỉ thực hiện sau khi commit thành công hoặc dùng giao thức riêng. |
| LongAdder tương đương AtomicLong cho mọi mục đích. | `sum()` trong lúc cập nhật không phải snapshot nguyên tử và không dùng cho quota chính xác. |
| AtomicReference làm object bên trong thread-safe. | Nó chỉ đồng bộ việc đọc/thay tham chiếu; trạng thái mutable của object cần bảo vệ riêng. |
| CAS không thể gặp ABA. | Giá trị có thể đổi A→B→A; dùng stamp/version khi cần phát hiện thay đổi trung gian. |
| AtomicInteger tự chặn overflow. | Phép toán int có thể wrap; giới hạn phải được kiểm tra trong cùng thao tác nguyên tử. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Một bộ đếm request độc lập cần tăng từ nhiều thread. Chọn `AtomicInteger` hay `ReentrantLock`?

**Đáp án:** `AtomicInteger` thường đủ vì invariant chỉ là một giá trị đếm và thao tác tăng có sẵn.

**Câu 2.** Hai field `available` và `reserved` phải luôn thay đổi cùng nhau. Dùng hai atomic riêng có đủ không?

**Đáp án:** Không. Dùng một khóa chung bao trọn thao tác hoặc gom trạng thái vào object bất biến và cập nhật qua một `AtomicReference`.

**Câu 3.** Vì sao mẫu `if (count.get() < limit) count.incrementAndGet()` có race?

**Đáp án:** Nhiều thread có thể cùng thấy count còn dưới limit rồi cùng tăng. Kiểm tra và cập nhật phải nằm trong một CAS loop hoặc vùng khóa.

**Câu 4.** Khi nào `LongAdder` phù hợp hơn `AtomicLong`?

**Đáp án:** Khi nhiều thread cập nhật số liệu thống kê với tần suất cao và việc đọc tổng không cần snapshot tuyến tính tuyệt đối trong lúc cập nhật.

**Câu 5.** Vì sao hàm truyền vào `updateAndGet` không nên gửi email hoặc ghi database?

**Đáp án:** Hàm có thể được đánh giá lại nhiều lần khi cạnh tranh CAS; side effect có thể lặp dù chỉ một cập nhật cuối cùng thành công.

**Câu 6.** `AtomicReference` có làm một object cấu hình mutable an toàn cho mọi lần đọc/ghi không?

**Đáp án:** Không. Nó bảo vệ việc thay tham chiếu; nên dùng snapshot bất biến hoặc đồng bộ riêng cho field mutable.

**Câu 7.** Khi nào cần `AtomicStampedReference`?

**Đáp án:** Khi thuật toán phải phát hiện tham chiếu đã thay đổi rồi quay lại cùng giá trị (ABA), và stamp/version có thể được quản lý nhất quán.

## Ghi nhớ

Hãy chọn cơ chế theo phạm vi invariant. Một bộ đếm, cờ hoặc tham chiếu độc lập thường phù hợp với atomic; nhiều field cần thay đổi như một đơn vị thường cần lock chung hoặc một snapshot bất biến được thay bằng `AtomicReference`. CAS loop phải đọc và tính lại khi thất bại, không đặt side effect có thể lặp bên trong. `LongAdder` phù hợp cho telemetry nhiều writer nhưng không thay `AtomicLong` trong quota hoặc quyết định cần tổng chính xác. Atomic cung cấp tính nguyên tử và visibility cho biến được quản lý; nó không tự biến object mutable thành thread-safe hay tạo transaction nhiều biến.

### Tài liệu tham khảo

- [Java SE API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): thao tác nguyên tử, CAS và các hàm cập nhật.
- [Java SE API — `AtomicReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): thay thế tham chiếu và cập nhật có điều kiện.
- [Java SE API — `AtomicLong`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): bộ đếm và sequence nguyên tử.
- [Java SE API — `LongAdder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm phân tán cho cập nhật đồng thời.
- [Java SE API — `AtomicStampedReference`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html): tham chiếu kèm stamp để phát hiện thay đổi phiên bản.
- [Java SE API — `Lock`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): hợp đồng khóa tường minh và hiệu ứng đồng bộ bộ nhớ.
