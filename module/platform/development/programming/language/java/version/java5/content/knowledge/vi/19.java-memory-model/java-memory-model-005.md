# Ngữ nghĩa ghi và đọc trường volatile

## 1. Vì sao cần hiểu volatile?

Trong chương trình đơn luồng, ta thường đọc các câu lệnh theo thứ tự viết trong mã nguồn. Khi nhiều luồng cùng truy cập dữ liệu, trình biên dịch và bộ xử lý có thể thực hiện tối ưu hóa hoặc sắp xếp lại thao tác mà vẫn bảo toàn hành vi đơn luồng. Nếu không có quan hệ đồng bộ phù hợp, một luồng có thể không quan sát được cập nhật mà luồng khác đã thực hiện.

Từ Java 5, **Java Memory Model (JMM)** quy định cách các thao tác đọc, ghi và đồng bộ giữa các luồng tạo nên hành vi có thể quan sát được. Từ khóa **`volatile`** là một cơ chế đồng bộ cơ bản của JMM dành cho trường:

- Một lần **ghi volatile** tạo quan hệ đồng bộ với những lần đọc volatile tiếp theo của cùng trường.
- Quan hệ đó thiết lập **happens-before**, giúp các thao tác ghi trước khi công bố được nhìn thấy bởi luồng đọc sau khi nhận tín hiệu.
- Đọc và ghi riêng lẻ một trường volatile có tính nguyên tử theo hợp đồng Java.
- Volatile không biến một chuỗi thao tác như `count++` thành thao tác nguyên tử; nó cũng không thay thế mọi nhu cầu khóa.

Bài thuộc chương **Mô hình bộ nhớ** của module **JAVA_VERSION_JAVA5**. Trọng tâm là ngữ nghĩa ghi và đọc trường volatile còn áp dụng trong Java hiện đại, cách sử dụng để công bố trạng thái và dữ liệu, cùng giới hạn cần nhận biết khi thiết kế chương trình đa luồng.

## 2. volatile áp dụng cho trường nào?

`volatile` là modifier của **field** (trường instance hoặc trường static):

~~~java
class WorkerState {
    private volatile boolean running = true;
    private static volatile int activeWorkers;
}
~~~

- `running` là trường volatile riêng cho mỗi đối tượng `WorkerState`.
- `activeWorkers` là trường volatile dùng chung ở cấp lớp.
- Khi nhiều luồng truy cập cùng một trường volatile trên cùng đối tượng (hoặc cùng trường static), các quy tắc đồng bộ của JMM có hiệu lực.

Không thể khai báo biến cục bộ, tham số phương thức hoặc biến vòng lặp là volatile:

~~~java
class InvalidExample {
    // Không hợp lệ:
    // void work() {
    //     volatile int local = 0;
    // }
}
~~~

Một trường cũng không thể đồng thời là `final` và `volatile`. `final` mô tả việc gán giá trị một lần theo quy tắc của Java; `volatile` mô tả ngữ nghĩa đọc/ghi đồng bộ cho trường có thể được cập nhật.

`volatile` không phải một kiểu dữ liệu riêng. Trường vẫn có kiểu `boolean`, `int`, kiểu tham chiếu hoặc các kiểu được Java cho phép; modifier này bổ sung ngữ nghĩa truy cập cho trường.

## 3. Quan hệ synchronizes-with và happens-before

Quy tắc cốt lõi của JMM là:

**Một lần ghi vào trường volatile synchronizes-with mọi lần đọc tiếp theo của chính trường đó theo synchronization order.**

Quan hệ `synchronizes-with` tạo ra quan hệ **happens-before**. Nếu hành động A happens-before hành động B, các hiệu ứng của A được bảo đảm nhìn thấy theo quy tắc bộ nhớ khi B thực hiện.

Ví dụ:

~~~java
class Signal {
    int data;
    volatile boolean ready;
}

// Luồng ghi:
signal.data = 42;
signal.ready = true;

// Luồng đọc:
if (signal.ready) {
    System.out.println(signal.data);
}
~~~

Nếu luồng đọc quan sát `signal.ready == true` từ lần ghi `true` của luồng ghi, thì lần ghi `data = 42` xảy ra trước lần ghi volatile `ready = true`; lần ghi volatile đó đồng bộ với lần đọc `ready`; lần đọc `ready` xảy ra trước thao tác đọc `data` trong luồng đọc.

Quan hệ được nối như sau:

~~~text
Luồng ghi:
data = 42
    |
    v
ready = true  ------------------+
    |                           |
    | program order             | synchronizes-with
    |                           v
    |                      đọc ready == true
    |                           |
    |                           | program order
    |                           v
    +----------------------> đọc data
                         happens-before
~~~

Vì vậy, nếu nhánh `if` được thực hiện sau khi đọc thấy `ready == true`, luồng đọc phải nhìn thấy giá trị `data` đã được ghi trước lần ghi volatile công bố tín hiệu.

### Ý nghĩa thực tế

Một trường volatile thường được dùng làm **điểm công bố trạng thái**:

1. Luồng sản xuất hoàn tất việc chuẩn bị dữ liệu.
2. Luồng đó ghi volatile để báo dữ liệu đã sẵn sàng.
3. Luồng tiêu thụ đọc volatile và thấy tín hiệu.
4. Luồng tiêu thụ đọc dữ liệu đã được công bố.

Không cần biến mọi trường dữ liệu thành volatile nếu chúng được ghi trước lần ghi công bố và chỉ đọc sau lần đọc volatile phù hợp. Tuy nhiên, các thay đổi dữ liệu xảy ra **sau** lần công bố vẫn cần cơ chế đồng bộ riêng.

## 4. Ví dụ chạy được: cờ dừng luồng

Một tình huống kinh điển là một luồng cần yêu cầu luồng khác kết thúc vòng lặp. Trường cờ dùng chung phải có ngữ nghĩa đọc/ghi phù hợp:

~~~java
public class VolatileStopDemo {

    private static volatile boolean running = true;

    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(new Runnable() {
            public void run() {
                while (running) {
                    // Thực hiện một phần công việc ngắn.
                }
                System.out.println("Worker đã nhận tín hiệu dừng");
            }
        });

        worker.start();

        Thread.sleep(100);
        running = false;

        worker.join();
        System.out.println("Main kết thúc");
    }
}
~~~

`running` là trường static volatile nên lần ghi `false` từ luồng main được đồng bộ với lần đọc volatile tiếp theo của worker. Worker không được phép tiếp tục dùng một giá trị `true` cũ vô thời hạn chỉ vì trình biên dịch tối ưu vòng lặp.

`join()` khiến luồng main chờ worker kết thúc; sau khi `join()` trả về, các thao tác của worker xảy ra trước khi kết thúc luồng cũng happens-before các thao tác tiếp theo của luồng main.

### Giới hạn của vòng lặp chờ bận

Ví dụ trên chỉ minh họa ngữ nghĩa cờ volatile. Vòng lặp rỗng có thể tiêu thụ CPU liên tục. Trong ứng dụng thật:

- Nếu worker đang chờ một tác vụ, hãy cân nhắc `BlockingQueue`, `Condition`, `CountDownLatch` hoặc cơ chế chờ phù hợp.
- Nếu worker đang ở thao tác blocking có hỗ trợ interruption, có thể dùng `Thread.interrupt()` và xử lý `InterruptedException` đúng hợp đồng.
- Volatile chỉ giải quyết việc công bố trạng thái; nó không tự đưa luồng vào trạng thái ngủ hay đánh thức một luồng đang block.

Thiết kế vòng đời luồng bằng tín hiệu hợp tác, interruption và các cấu trúc đồng bộ hiện hành.

## 5. volatile bảo đảm khả năng nhìn thấy, nhưng không phải khóa

Giả sử một luồng ghi trường volatile:

~~~java
class Configuration {
    volatile String endpoint;

    void update() {
        endpoint = "https://service.example";
    }
}
~~~

Một luồng khác đọc `endpoint` sẽ quan sát được giá trị được công bố theo quy tắc volatile. Tuy nhiên, volatile **không khóa** vùng mã giữa hai thao tác và không ngăn luồng khác chạy đồng thời.

Khác biệt:

| Thuộc tính | volatile | synchronized |
|---|---|---|
| Công bố/nhìn thấy cập nhật của trường | Có, theo quan hệ volatile | Có, qua unlock/lock cùng monitor |
| Tạo quan hệ happens-before | Ghi volatile → đọc volatile tiếp theo cùng trường | Unlock monitor → lock monitor tiếp theo cùng monitor |
| Đọc/ghi trường riêng lẻ | Nguyên tử theo kiểu trường | Bên trong vùng khóa được tuần tự hóa theo monitor |
| Bảo vệ chuỗi thao tác nhiều bước | Không tự động | Có nếu toàn bộ chuỗi dùng cùng khóa |
| Có thể chờ khóa | Không | Có |
| Dùng cho cờ trạng thái đơn giản | Thường phù hợp | Có thể phù hợp nhưng có thể nặng hơn cần thiết |
| Dùng cho invariant gồm nhiều trường | Không đủ nếu không có giao thức bổ sung | Phù hợp khi mọi truy cập liên quan tuân thủ cùng khóa |

Ví dụ cập nhật hai trường cần nhất quán:

~~~java
class Account {
    private int balance;
    private int transactionCount;

    public synchronized void deposit(int amount) {
        balance += amount;
        transactionCount++;
    }

    public synchronized int getBalance() {
        return balance;
    }

    public synchronized int getTransactionCount() {
        return transactionCount;
    }
}
~~~

Hai trường tạo thành một trạng thái nghiệp vụ liên quan. Nếu chỉ khai báo từng trường là volatile, người đọc vẫn có thể quan sát một tổ hợp giá trị không đại diện cho một lần cập nhật hoàn chỉnh. Khóa chung giúp thao tác cập nhật và đọc theo cùng một giao thức.

`volatile` phù hợp khi một trường độc lập được đọc/ghi, hoặc khi nó làm tín hiệu công bố cho dữ liệu đã chuẩn bị. Khi cần invariant nhiều bước, cần khóa hoặc một cơ chế nguyên tử phù hợp.

## 6. Vì sao volatile không làm count++ nguyên tử?

Phép `count++` trông giống một câu lệnh, nhưng về ý nghĩa là chuỗi thao tác:

1. Đọc giá trị hiện tại của `count`.
2. Tính giá trị mới bằng cách cộng một.
3. Ghi giá trị mới trở lại.

Nếu hai luồng cùng thực hiện, cả hai có thể đọc cùng giá trị cũ và ghi đè kết quả của nhau.

~~~java
class Counter {
    volatile int count;

    void increment() {
        count++;
    }
}
~~~

Dù `count` là volatile, `increment()` vẫn không phải thao tác nguyên tử read-modify-write.

Một lịch thực thi có thể xảy ra:

~~~text
Giá trị ban đầu: count = 5

Luồng A                         Luồng B
-------                         -------
đọc count -> 5
                                đọc count -> 5
tính 6
                                tính 6
ghi count = 6
                                ghi count = 6

Kết quả cuối: 6
Số lần tăng mong đợi: 2
~~~

Một lần tăng đã bị mất. Volatile bảo đảm ngữ nghĩa của từng lần đọc/ghi riêng lẻ, không ghép chúng thành một giao dịch.

### Cách sửa bằng synchronized

~~~java
class SynchronizedCounter {
    private int count;

    public synchronized void increment() {
        count++;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

Cả thao tác tăng và đọc đều dùng cùng monitor của đối tượng. Những lần gọi `increment()` được tuần tự hóa; không có hai luồng cùng đọc rồi ghi đè trong vùng cập nhật.

### Cách sửa bằng AtomicInteger

`AtomicInteger` thuộc `java.util.concurrent.atomic`, được đưa vào Java 5 và vẫn là lựa chọn chuẩn cho bộ đếm nguyên tử:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    public void increment() {
        count.incrementAndGet();
    }

    public int get() {
        return count.get();
    }
}
~~~

`incrementAndGet()` thực hiện cập nhật nguyên tử. Nếu nhu cầu chỉ là đếm hoặc cập nhật nguyên tử một giá trị đơn, lớp atomic thường biểu đạt ý định rõ hơn việc tự kết hợp volatile và logic retry.

## 7. volatile bảo đảm nguyên tử cho lần đọc/ghi đơn lẻ

JMM bảo đảm một lần đọc hoặc ghi volatile là nguyên tử. Điều đó áp dụng cho:

- Kiểu primitive như `boolean`, `int`, `long`, `double`.
- Tham chiếu đối tượng.
- Việc đọc/ghi trường volatile như một đơn vị, không quan sát giá trị bị xé thành các phần nhỏ.

Đặc biệt, `long` và `double` có thể có quy tắc atomicity khác với trường không volatile trong đặc tả Java; **trường volatile `long` hoặc `double` được bảo đảm đọc/ghi nguyên tử**.

~~~java
class Measurement {
    private volatile long latestTimestamp;
    private volatile double latestValue;

    public void publish(long timestamp, double value) {
        latestTimestamp = timestamp;
        latestValue = value;
    }
}
~~~

Tuy nhiên, ví dụ này **không bảo đảm hai trường được cập nhật như một cặp nguyên tử**. Một luồng đọc có thể đọc `latestTimestamp` từ lần cập nhật mới và `latestValue` ở thời điểm khác. Nếu hai giá trị phải nhất quán với nhau, hãy công bố một đối tượng bất biến qua một trường volatile duy nhất hoặc dùng khóa.

### Atomicity khác visibility và ordering

| Khái niệm | Câu hỏi | volatile giúp gì? |
|---|---|---|
| Atomicity (nguyên tử) | Thao tác đơn có bị quan sát dở dang không? | Bảo đảm đọc/ghi riêng lẻ trường volatile là nguyên tử |
| Visibility (khả năng nhìn thấy) | Luồng khác có thấy cập nhật đã công bố không? | Ghi volatile đồng bộ với lần đọc volatile tiếp theo cùng trường |
| Ordering (thứ tự) | Các thao tác trước/sau có bị quan sát sai thứ tự không? | Tạo quan hệ happens-before và các ràng buộc thứ tự tương ứng |

Đừng suy ra rằng một trường volatile làm **mọi phép tính dùng trường đó** trở thành nguyên tử. Chỉ thao tác đọc hoặc ghi trường đơn lẻ được bảo đảm theo ngữ nghĩa volatile.

## 8. Công bố đối tượng an toàn bằng volatile reference

Một trường volatile có thể được dùng để công bố một đối tượng đã khởi tạo cho luồng khác:

~~~java
final class AppConfig {
    private final String endpoint;
    private final int timeoutSeconds;

    AppConfig(String endpoint, int timeoutSeconds) {
        this.endpoint = endpoint;
        this.timeoutSeconds = timeoutSeconds;
    }

    String getEndpoint() {
        return endpoint;
    }

    int getTimeoutSeconds() {
        return timeoutSeconds;
    }
}

class ConfigHolder {
    private volatile AppConfig current;

    public void reload() {
        AppConfig next =
            new AppConfig("https://api.example", 15);
        current = next;
    }

    public AppConfig current() {
        return current;
    }
}
~~~

Luồng cập nhật tạo đối tượng trước rồi ghi tham chiếu vào `current`. Luồng đọc lấy tham chiếu từ volatile field. Nếu đọc được tham chiếu đã công bố, các thao tác khởi tạo xảy ra trước lần ghi volatile được bảo đảm nhìn thấy qua quan hệ happens-before.

Thiết kế này rõ ràng hơn việc cập nhật nhiều trường mutable rời rạc mà không có giao thức đồng bộ.

### Dùng snapshot trong luồng đọc

~~~java
AppConfig snapshot = holder.current();

if (snapshot != null) {
    sendRequest(
        snapshot.getEndpoint(),
        snapshot.getTimeoutSeconds()
    );
}
~~~

Lấy một snapshot vào biến cục bộ giúp cả thao tác dùng endpoint và timeout tham chiếu đến cùng một đối tượng cấu hình. Nếu đọc `holder.current()` nhiều lần trong cùng một biểu thức dài, một lần reload có thể khiến mỗi lần đọc nhận một phiên bản khác nhau.

### volatile reference không làm đối tượng mutable tự an toàn

Giả sử:

~~~java
class MutableSettings {
    int timeout;
    String endpoint;
}

class SettingsHolder {
    volatile MutableSettings current;
}
~~~

Việc ghi `current = settings` rồi đọc `current` công bố những thao tác khởi tạo đã xảy ra trước lần ghi volatile. Nhưng nếu một luồng **sửa `settings.timeout` sau khi đã công bố**, lần sửa đó không tự động được đồng bộ chỉ vì tham chiếu `current` là volatile.

Để dữ liệu dễ reasoning:

- Ưu tiên đối tượng cấu hình bất biến (immutable).
- Tạo đối tượng hoàn chỉnh rồi thay thế toàn bộ tham chiếu volatile.
- Nếu đối tượng cần thay đổi nội dung sau khi công bố, dùng khóa, trường volatile riêng hoặc cơ chế đồng bộ phù hợp cho chính các thay đổi đó.

**Volatile bảo vệ ngữ nghĩa truy cập của trường tham chiếu, không biến toàn bộ object graph thành dữ liệu volatile.**

## 9. Double-checked locking và volatile

Một ứng dụng có thể cần khởi tạo lazy một đối tượng dùng chung. Mẫu double-checked locking chỉ đúng khi tham chiếu dùng chung được khai báo volatile:

~~~java
public final class ServiceRegistry {

    private static volatile ServiceRegistry instance;

    private ServiceRegistry() {
    }

    public static ServiceRegistry getInstance() {
        ServiceRegistry result = instance;

        if (result == null) {
            synchronized (ServiceRegistry.class) {
                result = instance;
                if (result == null) {
                    result = new ServiceRegistry();
                    instance = result;
                }
            }
        }

        return result;
    }
}
~~~

Ở đây:

1. Lần đọc `instance` bên ngoài khóa là đọc volatile.
2. Nếu chưa khởi tạo, luồng vào synchronized và kiểm tra lại dưới khóa.
3. Một luồng tạo đối tượng và ghi tham chiếu vào volatile `instance`.
4. Các luồng đọc volatile sau đó quan sát tham chiếu đã công bố cùng các thao tác khởi tạo trước lần ghi đó.

Từ Java 5, JMM đã xác định đủ ngữ nghĩa để mẫu double-checked locking với trường volatile hoạt động đúng. Nếu bỏ `volatile`, việc kiểm tra ngoài khóa không có cùng bảo đảm công bố an toàn.

### Có nên dùng mẫu này cho mọi singleton?

Không. Với singleton đơn giản, initialization-on-demand holder thường ngắn và dễ kiểm tra hơn:

~~~java
public final class ServiceRegistry {

    private ServiceRegistry() {
    }

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry getInstance() {
        return Holder.INSTANCE;
    }
}
~~~

Class initialization được JVM đồng bộ theo quy tắc riêng của JMM. Ví dụ này không cần trường volatile để công bố instance. Double-checked locking hữu ích để hiểu volatile và lazy initialization; hãy chọn mẫu đơn giản hơn nếu không có lý do cụ thể cần kiểm soát quá trình khởi tạo.

## 10. volatile trên mảng: tham chiếu và phần tử là hai chuyện khác nhau

Java cho phép khai báo một trường tham chiếu mảng volatile:

~~~java
class SampleBuffer {
    private volatile int[] values = new int[10];

    public void replace(int[] next) {
        values = next;
    }
}
~~~

Ghi `values = next` là một lần ghi volatile vào **tham chiếu mảng**. Đọc `values` là một lần đọc volatile tham chiếu.

Nhưng các thao tác sau không phải truy cập volatile:

~~~java
values[0] = 10;
int first = values[0];
~~~

`values[0]` là phần tử của mảng, không phải một trường volatile riêng. Việc khai báo `volatile int[] values` không khiến mọi phần tử `int` bên trong mảng trở thành volatile.

Nếu các luồng cần cập nhật phần tử đồng thời, phải dùng cơ chế đồng bộ riêng, chẳng hạn khóa, atomic array hoặc thiết kế thay thế snapshot bất biến phù hợp. Chỉ thay tham chiếu mảng khi công bố một phiên bản mới không tự giải quyết các lần sửa phần tử trên cùng mảng đang được chia sẻ.

## 11. volatile không thay thế cấu trúc đồng bộ cấp cao

Java hiện đại cung cấp nhiều abstraction trong `java.util.concurrent` để biểu đạt mục tiêu đồng bộ rõ ràng hơn:

| Nhu cầu | Công cụ phù hợp | Vì sao |
|---|---|---|
| Công bố một trạng thái đơn giản | Trường `volatile` | Gọn cho đọc/ghi độc lập |
| Bộ đếm tăng/giảm nguyên tử | `AtomicInteger`, `AtomicLong` | Cung cấp thao tác read-modify-write nguyên tử |
| Cập nhật nhiều trường như một giao dịch | `synchronized` hoặc `Lock` | Bảo vệ invariant chung |
| Nhiều luồng chờ một điều kiện | `Condition`, `BlockingQueue`, `CountDownLatch` | Hỗ trợ chờ/đánh thức theo hợp đồng |
| Công bố cấu hình bất biến mới | `volatile` reference | Đổi snapshot đã khởi tạo |
| Nhiều trạng thái và thao tác phối hợp phức tạp | Các abstraction concurrency cấp cao | Tránh tự xây giao thức bộ nhớ khó kiểm chứng |

Ví dụ dùng `AtomicBoolean` cho trạng thái cần thao tác nguyên tử kiểu compare-and-set:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

class OneTimeJob {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean startOnce() {
        return started.compareAndSet(false, true);
    }
}
~~~

Nếu dùng riêng `volatile boolean started` với đoạn `if (!started) started = true`, hai luồng vẫn có thể cùng thấy `false` và cùng khởi động công việc. `compareAndSet` kết hợp kiểm tra và cập nhật thành một thao tác nguyên tử.

Volatile là nền tảng quan trọng, nhưng **chọn abstraction theo thao tác nghiệp vụ cần bảo đảm** sẽ giúp mã dễ hiểu và an toàn hơn.

## 12. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế | Cách xử lý |
|---|---|---|
| Khai báo volatile là mọi thao tác trên đối tượng an toàn luồng | Chỉ trường volatile được truy cập theo ngữ nghĩa volatile | Đồng bộ riêng cho các trường mutable khác |
| `volatile count++` không mất cập nhật | `++` là read-modify-write, không nguyên tử | Dùng atomic hoặc khóa |
| volatile tự khóa luồng khác | Không có mutual exclusion | Dùng `synchronized` hoặc `Lock` khi cần loại trừ tương hỗ |
| volatile trên mảng làm phần tử volatile | Chỉ tham chiếu mảng là volatile | Đồng bộ phần tử hoặc dùng cấu trúc chuyên dụng |
| Đọc một volatile bất kỳ là thấy mọi cập nhật | Quan hệ synchronizes-with gắn với lần ghi/đọc volatile phù hợp và thứ tự đồng bộ | Xác định đúng trường công bố và đường đi happens-before |
| `static volatile` có tác dụng cho mọi instance field | Nó chỉ là trường static dùng chung ở cấp lớp | Xác định đúng biến được chia sẻ |
| `volatile final` là cách khai báo trường an toàn nhất | Hai modifier không thể kết hợp trên cùng field | Dùng `final` cho trạng thái bất biến hoặc `volatile` cho tham chiếu cập nhật |
| volatile làm thuật toán nhanh hơn | Không bảo đảm; còn phụ thuộc tranh chấp và kiến trúc | Đo hiệu năng, chọn cơ chế đúng ngữ nghĩa |

### Không dùng sleep để thay thế đồng bộ

`Thread.sleep(...)` chỉ tạm dừng luồng gọi; nó **không thiết lập quan hệ happens-before** giữa các luồng và không bảo đảm dữ liệu được công bố. Nếu một chương trình “chạy đúng” chỉ vì đã sleep một khoảng thời gian, đó không phải bằng chứng về tính đúng đắn của bộ nhớ.

Dùng volatile, monitor, lock hoặc cấu trúc đồng bộ thích hợp để tạo quan hệ được JMM quy định.

## 13. Ví dụ thực hành: công bố snapshot cấu hình

Bài toán: hệ thống đọc cấu hình kết nối trong nhiều luồng. Một luồng có thể tải phiên bản cấu hình mới; các luồng xử lý request cần dùng một snapshot nhất quán cho mỗi request.

~~~java
public final class ConfigSnapshotDemo {

    static final class Config {
        private final String endpoint;
        private final int timeoutMillis;

        Config(String endpoint, int timeoutMillis) {
            if (endpoint == null || timeoutMillis <= 0) {
                throw new IllegalArgumentException("Cấu hình không hợp lệ");
            }
            this.endpoint = endpoint;
            this.timeoutMillis = timeoutMillis;
        }

        String getEndpoint() {
            return endpoint;
        }

        int getTimeoutMillis() {
            return timeoutMillis;
        }
    }

    static final class ConfigStore {
        private volatile Config current;

        ConfigStore(Config initial) {
            current = initial;
        }

        void reload(String endpoint, int timeoutMillis) {
            Config next = new Config(endpoint, timeoutMillis);
            current = next;
        }

        Config snapshot() {
            return current;
        }
    }

    public static void main(String[] args) {
        ConfigStore store = new ConfigStore(
            new Config("https://old.example", 1000)
        );

        store.reload("https://new.example", 2000);

        Config requestConfig = store.snapshot();

        System.out.println(requestConfig.getEndpoint());
        System.out.println(requestConfig.getTimeoutMillis());
    }
}
~~~

Trong ví dụ:

- `Config` bất biến: các trường `private final`, không có setter.
- `reload` tạo đối tượng hoàn chỉnh trước khi ghi vào `current`.
- `current` là volatile nên thao tác đọc sau khi thấy tham chiếu mới có thể quan sát các giá trị khởi tạo trước lần công bố.
- `snapshot()` đọc trường một lần; request giữ cùng một đối tượng cấu hình cho toàn bộ xử lý.

Khi nhiều luồng gọi `reload`, thao tác cuối cùng ghi vào `current` quyết định snapshot hiện hành. Nếu yêu cầu reload phải theo thứ tự phiên bản hoặc không cho ghi đè lẫn nhau, cần bổ sung quy tắc điều phối; volatile chỉ bảo đảm ngữ nghĩa công bố, không quyết định chính sách nghiệp vụ.

## 14. Bài tập tự kiểm tra

### Bài 1 — Cờ dừng luồng

Một trường `boolean running` được đọc trong vòng lặp của worker và được luồng main đổi từ `true` sang `false`. Vì sao nên khai báo `volatile` nếu không dùng khóa?

**Đáp án:** lần ghi volatile `false` đồng bộ với lần đọc volatile tiếp theo của cùng trường. Worker có thể quan sát tín hiệu dừng theo JMM, thay vì phụ thuộc vào việc tối ưu hóa hoặc cache giá trị cũ. Cách này không làm vòng lặp chờ bận tiết kiệm CPU; cần chọn cơ chế chờ phù hợp nếu worker không thực hiện công việc liên tục.

### Bài 2 — volatile có đủ cho counter không?

~~~java
volatile int total = 0;

void add() {
    total++;
}
~~~

Nếu hai luồng cùng gọi `add()` một lần, có chắc `total == 2` không?

**Đáp án:** Không. `total++` gồm đọc, cộng và ghi; hai luồng có thể cùng đọc `0`, cùng tính `1`, rồi cùng ghi `1`. Dùng `AtomicInteger.incrementAndGet()` hoặc bảo vệ phương thức bằng cùng một khóa.

### Bài 3 — happens-before

Luồng A thực hiện `data = 100; ready = true;`, trong đó `ready` là volatile. Luồng B thực hiện `if (ready) { use(data); }`. Nếu B đọc thấy `ready == true` từ lần ghi của A, điều gì được bảo đảm?

**Đáp án:** `data = 100` xảy ra trước lần ghi volatile `ready = true`; lần ghi đó synchronizes-with lần đọc `ready` tương ứng; lần đọc xảy ra trước `use(data)`. Do tính bắc cầu của happens-before, thao tác ghi `data` được công bố cho thao tác đọc sau đó.

### Bài 4 — volatile reference và đối tượng mutable

Một trường `volatile Settings current` trỏ đến một đối tượng có trường `int timeout`. Sau khi công bố `current`, một luồng sửa `current.timeout = 500`. Luồng khác chỉ đọc `current` qua volatile có chắc nhìn thấy lần sửa timeout mới không?

**Đáp án:** Không có bảo đảm chỉ từ lần đọc volatile tham chiếu. Lần ghi tham chiếu công bố các thao tác xảy ra trước nó; thay đổi `timeout` xảy ra sau lần công bố cần cơ chế đồng bộ riêng. Ưu tiên đối tượng bất biến và thay thế snapshot qua volatile reference.

### Bài 5 — Trường volatile trên mảng

~~~java
volatile int[] values = new int[4];
~~~

Thao tác `values = new int[4]` và `values[0] = 10` có cùng ngữ nghĩa volatile không?

**Đáp án:** Không. Gán `values = ...` là ghi volatile vào tham chiếu mảng. Gán `values[0] = 10` là ghi phần tử mảng thông thường, không trở thành volatile.

### Bài 6 — Chọn cơ chế đồng bộ

Chọn cơ chế phù hợp:

- A. Một luồng công bố trạng thái `ready`, nhiều luồng đọc.
- B. Nhiều luồng tăng cùng một bộ đếm.
- C. Một thao tác cập nhật `balance` và `transactionCount` phải nhất quán.
- D. Nhiều worker chờ công việc xuất hiện trong hàng đợi.

**Đáp án gợi ý:** A dùng volatile flag nếu giao thức chỉ cần công bố trạng thái; B dùng `AtomicInteger` hoặc khóa; C dùng `synchronized`/`Lock` bảo vệ invariant; D dùng `BlockingQueue` thay vì tự viết vòng lặp polling.

## 15. Ghi nhớ khi áp dụng trong Java hiện đại

**Ghi volatile và đọc volatile tiếp theo trên cùng trường tạo quan hệ synchronizes-with, từ đó thiết lập happens-before.** Đây là cơ sở để công bố trạng thái hoặc dữ liệu đã được chuẩn bị cho luồng khác. Một lần đọc/ghi volatile riêng lẻ là nguyên tử, nhưng các chuỗi thao tác như `count++`, kiểm tra rồi cập nhật, hoặc cập nhật nhiều trường vẫn cần cơ chế phối hợp thích hợp.

Hãy dùng volatile cho cờ trạng thái, tham chiếu snapshot bất biến và những trường độc lập có giao thức đọc/ghi rõ ràng. Dùng `AtomicInteger`/`AtomicBoolean` cho thao tác nguyên tử, `synchronized` hoặc `Lock` cho invariant nhiều bước, và các cấu trúc `java.util.concurrent` khi cần chờ hoặc phối hợp luồng. Luôn phân biệt **trường volatile** với trạng thái mutable bên trong đối tượng mà trường đó tham chiếu.
