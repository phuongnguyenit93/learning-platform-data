# Tranh chấp dữ liệu và điều kiện tranh chấp trong Java Memory Model

Khi nhiều luồng cùng truy cập một trạng thái dùng chung, kết quả chương trình có thể phụ thuộc vào **thứ tự các thao tác được thực thi**. Có hai khái niệm cần phân biệt: **data race (tranh chấp dữ liệu)** và **race condition (điều kiện tranh chấp)**. Chúng liên quan đến đồng thời nhưng không đồng nghĩa. Data race là vấn đề truy cập bộ nhớ không được sắp thứ tự bằng quan hệ đồng bộ phù hợp; race condition là lỗi logic khi kết quả đúng phụ thuộc vào cách các thao tác đan xen.

Bài thuộc chương **Mô hình bộ nhớ** của module `JAVA_VERSION_JAVA5`. Nội dung dùng các quy tắc Java Memory Model (JMM) còn áp dụng trong Java hiện đại để phân tích nguyên nhân, nhận diện và khắc phục hai loại vấn đề. Các công cụ chính gồm `synchronized`, `volatile`, lớp atomic, cấu trúc dữ liệu concurrent, bất biến và giới hạn trạng thái dùng chung.

## 1. Phân biệt data race và race condition

Hai thuật ngữ thường được dùng lẫn nhau trong trao đổi hằng ngày, nhưng khi phân tích lỗi cần tách chúng ra:

| Khái niệm | Bản chất | Câu hỏi cần đặt ra |
| --- | --- | --- |
| **Data race** | Hai luồng có các truy cập xung đột đến cùng một biến, ít nhất một truy cập là ghi, và các truy cập đó không được sắp thứ tự bởi quan hệ happens-before | Các lần đọc/ghi có được đồng bộ và công bố đúng theo JMM không? |
| **Race condition** | Kết quả hoặc tính đúng đắn phụ thuộc vào thứ tự/thời điểm các thao tác đan xen | Có một chuỗi thao tác liên quan nào cần được thực hiện như một đơn vị logic không? |

Data race là một khái niệm kỹ thuật của JMM. Race condition là khái niệm rộng hơn về tính đúng đắn của chương trình đồng thời. Một chương trình có thể tránh data race nhưng vẫn có race condition nếu mỗi thao tác riêng lẻ an toàn nhưng **chuỗi thao tác nghiệp vụ** không nguyên tử.

Ví dụ:

- Hai luồng cùng thực hiện `counter++` trên biến dùng chung mà không đồng bộ: có data race và có thể mất lần tăng.
- Hai luồng gọi `containsKey` rồi `put` riêng rẽ trên `ConcurrentHashMap`: từng phương thức an toàn, không nhất thiết có data race trong cấu trúc map, nhưng chuỗi kiểm tra-rồi-thêm có thể có race condition.

Vì vậy, chỉ tìm và loại bỏ data race chưa đủ để chứng minh logic đa luồng đúng.

## 2. Data race theo Java Memory Model

JMM mô tả cách các luồng quan sát việc đọc và ghi bộ nhớ. Hai truy cập được xem là **xung đột (conflicting accesses)** khi chúng truy cập cùng một biến và ít nhất một truy cập là ghi. Một data race xảy ra khi có hai truy cập xung đột không được sắp thứ tự bởi quan hệ **happens-before**.

Ví dụ:

```java
public class DataRaceExample {
    private int value = 0;

    public void write() {
        value = 42;
    }

    public int read() {
        return value;
    }
}
```

Nếu một luồng gọi `write()` trong khi luồng khác gọi `read()`, và không có cơ chế đồng bộ tạo quan hệ happens-before giữa hai thao tác, chương trình có data race trên `value`.

Một số điểm cần hiểu đúng:

1. Chỉ có **nhiều luồng** chưa đủ để kết luận có data race; phải có truy cập xung đột không được sắp thứ tự.
2. Hai luồng cùng đọc một biến mà không có ghi thì không tạo data race trên biến đó.
3. Nếu mọi truy cập xung đột đều được sắp thứ tự bằng cùng một khóa hoặc cơ chế đồng bộ phù hợp, data race được loại bỏ cho các truy cập đó.
4. Việc một kết quả “thường thấy khi chạy thử” không chứng minh chương trình an toàn theo JMM.

Java không định nghĩa data race theo cách “mọi hành vi đều tùy ý” như cách diễn giải thường gặp ở một số mô hình ngôn ngữ khác. JMM vẫn quy định các giới hạn quan sát của chương trình, nhưng khi có data race, lập trình viên không thể dựa vào thứ tự đọc/ghi mong muốn nếu không có quan hệ đồng bộ.

## 3. Race condition: lỗi phụ thuộc vào thứ tự thực thi

Một race condition xuất hiện khi kết quả nghiệp vụ phụ thuộc vào cách các thao tác từ nhiều luồng xen kẽ. Nó có thể tồn tại ngay cả khi từng phương thức được gọi đều thread-safe.

### Ví dụ: kiểm tra rồi mới ghi vào concurrent map

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class CheckThenActExample {
    private final ConcurrentMap<String, String> owners =
        new ConcurrentHashMap<>();

    public void register(String key, String owner) {
        if (!owners.containsKey(key)) {
            owners.put(key, owner);
        }
    }
}
```

Giả sử hai luồng cùng đăng ký một key:

```text
Luồng A                         Luồng B
-------                         -------
containsKey("job") -> false
                                containsKey("job") -> false
put("job", "A")
                                put("job", "B")
```

Kết quả cuối cùng có thể là owner B, dù luồng A đã kiểm tra và quyết định đăng ký trước. Các phương thức riêng lẻ của `ConcurrentHashMap` là thread-safe, nhưng **cặp containsKey + put không phải một thao tác nguyên tử**.

Sửa bằng thao tác có chủ đích (thay phương thức đăng ký ở trên bằng phiên bản này):

```java
public boolean registerIfAbsent(String key, String owner) {
    return owners.putIfAbsent(key, owner) == null;
}
```

`putIfAbsent` kết hợp kiểm tra và thêm trong một thao tác nguyên tử theo hợp đồng của map. Chỉ một luồng có thể nhận kết quả “chưa có giá trị và đã thêm thành công” cho cùng key.

Ví dụ này chủ yếu minh họa **race condition ở mức logic**. Cấu trúc `ConcurrentHashMap` tự bảo vệ các thao tác nội bộ; người gọi vẫn phải chọn đúng API nguyên tử thay vì ghép nhiều lời gọi độc lập.

## 4. Ví dụ data race kinh điển: phép tăng không nguyên tử

Biểu thức `counter++` trông như một thao tác đơn, nhưng về logic bao gồm:

1. Đọc giá trị hiện tại.
2. Tính giá trị mới.
3. Ghi giá trị mới.

```java
public class Counter {
    private int value;

    public void increment() {
        value++;
    }

    public int get() {
        return value;
    }
}
```

Giả sử `value` ban đầu là 0:

```text
Luồng A                         Luồng B
-------                         -------
đọc value -> 0
                                đọc value -> 0
tính 1
                                tính 1
ghi value = 1
                                ghi value = 1

Kết quả: 1, trong khi mong đợi 2.
```

Đây là **lost update** (mất cập nhật), đồng thời có data race trên `value`. Một lần tăng không được bảo vệ không bảo đảm kết quả khi nhiều luồng thực hiện đồng thời.

Không nên nhầm tính nguyên tử của một số phép đọc/ghi đơn lẻ với tính nguyên tử của cả biểu thức. JMM có quy định về tính nguyên tử của các thao tác đọc/ghi biến, nhưng `value++` vẫn là chuỗi read-modify-write.

## 5. Data race về visibility: luồng đọc không thấy thay đổi như mong đợi

Data race không chỉ gây mất cập nhật. Nó còn có thể làm luồng đọc không quan sát được lần ghi theo thời điểm mà lập trình viên kỳ vọng.

```java
public class StopFlag {
    private boolean stopped = false;

    public void runWorker() {
        while (!stopped) {
            // Thực hiện công việc.
        }
    }

    public void requestStop() {
        stopped = true;
    }
}
```

Nếu một luồng chạy `runWorker()` và luồng khác gọi `requestStop()` mà không có đồng bộ, chương trình có data race trên `stopped`. Không có bảo đảm rằng worker sẽ nhìn thấy lần ghi `true` theo cách chương trình mong muốn; tối ưu hóa của trình biên dịch/JIT cũng được phép dựa trên các quy tắc JMM.

Đây là lý do không nên dùng một biến boolean thường làm tín hiệu dừng giữa các luồng. Cần một cơ chế công bố trạng thái phù hợp, chẳng hạn `volatile` hoặc `AtomicBoolean`.

## 6. Happens-before: nền tảng để loại bỏ data race

**Happens-before** là quan hệ thứ tự trong JMM. Nếu hành động A happens-before hành động B, các hiệu ứng của A được bảo đảm nhìn thấy theo quy tắc bộ nhớ khi B thực thi. Quan hệ này được hình thành từ các quy tắc đồng bộ và tính bắc cầu.

Các cạnh quan trọng trong ứng dụng Java:

| Quy tắc | Quan hệ được tạo |
| --- | --- |
| **Program order** | Trong một luồng, hành động đứng trước theo thứ tự chương trình happens-before hành động đứng sau |
| **Monitor unlock/lock** | Mở khóa một monitor happens-before lần khóa tiếp theo trên cùng monitor |
| **Volatile write/read** | Ghi một trường volatile happens-before lần đọc tiếp theo trường đó trong thứ tự đồng bộ |
| **Thread start** | Các hành động trước khi gọi `Thread.start()` happens-before các hành động trong luồng mới |
| **Thread join** | Mọi hành động của một luồng happens-before luồng khác kết thúc thành công `join()` trên luồng đó |
| **Transitivity** | Nếu A happens-before B và B happens-before C, thì A happens-before C |

Ví dụ công bố dữ liệu bằng monitor:

```java
class SharedState {
    private int data;

    public synchronized void publish(int newData) {
        data = newData;
    }

    public synchronized int read() {
        return data;
    }
}
```

Hai phương thức khóa cùng monitor của đối tượng `SharedState`. Khi luồng ghi thoát khỏi phương thức synchronized, nó nhả khóa; lần khóa tiếp theo trên cùng monitor tạo quan hệ happens-before. Điều này vừa bảo vệ thao tác, vừa bảo đảm visibility cho các lần truy cập qua cùng khóa.

**Điều kiện:** tất cả truy cập cần phối hợp tới trạng thái dùng chung phải tuân thủ cùng quy tắc khóa. Nếu có một phương thức đọc/ghi trực tiếp không khóa, bất biến đồng bộ có thể bị phá vỡ.

## 7. Dùng `synchronized` khi cần bảo vệ thao tác hoặc bất biến nhiều biến

`synchronized` cung cấp hai điều quan trọng:

- **Mutual exclusion:** tại một thời điểm chỉ một luồng nắm monitor tương ứng để thực thi vùng synchronized đó.
- **Visibility/order:** nhả monitor và khóa lại cùng monitor tạo quan hệ happens-before.

Sửa counter bằng một khóa:

```java
public class SynchronizedCounter {
    private int value;

    public synchronized void increment() {
        value++;
    }

    public synchronized int get() {
        return value;
    }
}
```

Các lần tăng và đọc được bảo vệ bằng cùng monitor của đối tượng. Hai luồng không thể đồng thời thực hiện phần thân hai phương thức synchronized trên cùng instance.

### Bảo vệ bất biến gồm nhiều trường

Giả sử một ví tiền có số dư và số giao dịch. Nếu hai trường phải luôn được cập nhật như một đơn vị, nên dùng cùng một khóa:

```java
public class Wallet {
    private final Object lock = new Object();
    private long balance;
    private long transactionCount;

    public void deposit(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        synchronized (lock) {
            balance += amount;
            transactionCount++;
        }
    }

    public Snapshot snapshot() {
        synchronized (lock) {
            return new Snapshot(balance, transactionCount);
        }
    }

    public record Snapshot(long balance, long transactionCount) {
    }
}
```

Ở đây `Snapshot` là record (Java 16+), mang bản sao giá trị tại một thời điểm giữ khóa. Với phiên bản Java trước đó, có thể thay record bằng một lớp bất biến có constructor và getter tương ứng.

Nếu dùng hai khóa độc lập cho `balance` và `transactionCount`, một luồng đọc có thể quan sát hai giá trị thuộc hai trạng thái giao dịch khác nhau. Một khóa chung thể hiện rõ rằng hai trường là **một bất biến nghiệp vụ**.

## 8. Dùng `volatile` cho trạng thái đơn giản cần visibility

`volatile` phù hợp khi nhiều luồng đọc/ghi một biến trạng thái độc lập, và mỗi lần cập nhật không cần ghép với thao tác khác để tạo một giao dịch nguyên tử.

```java
public class VolatileStopFlag {
    private volatile boolean stopped;

    public void runWorker() {
        while (!stopped) {
            doOneUnitOfWork();
        }
    }

    public void requestStop() {
        stopped = true;
    }

    private void doOneUnitOfWork() {
        // Một bước công việc hữu hạn.
    }
}
```

Ghi `stopped = true` là volatile write; các lần đọc volatile tương ứng có quy tắc visibility và ordering của JMM. Đây là mẫu phù hợp cho cờ dừng đơn giản.

### `volatile` không làm phép tăng trở thành nguyên tử

```java
private volatile int count;

public void increment() {
    count++; // Vẫn là read-modify-write, có thể mất cập nhật.
}
```

`volatile` bảo đảm các lần đọc/ghi biến có ngữ nghĩa visibility và thứ tự đồng bộ, nhưng không biến chuỗi đọc–tính–ghi thành một thao tác nguyên tử. Nếu nhiều luồng cùng tăng counter, dùng `synchronized` hoặc `AtomicInteger`.

**Quy tắc:** dùng `volatile` cho trạng thái đơn giản, không phụ thuộc vào việc đọc rồi ghi nhiều bước; dùng khóa hoặc atomic khi cần read-modify-write hoặc duy trì bất biến liên quan nhiều biến.

## 9. Dùng lớp atomic cho thao tác read-modify-write

Các lớp trong `java.util.concurrent.atomic` cung cấp thao tác nguyên tử dựa trên cơ chế như compare-and-set (CAS). Với bộ đếm đơn, `AtomicInteger` hoặc `AtomicLong` thường phù hợp hơn tự viết phép tăng không đồng bộ.

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    public int increment() {
        return value.incrementAndGet();
    }

    public int get() {
        return value.get();
    }
}
```

`incrementAndGet()` thực hiện phép tăng nguyên tử và trả về giá trị sau khi tăng. Nhiều luồng gọi phương thức này sẽ không làm mất lần tăng như ví dụ `int++` không đồng bộ.

Khi cần cập nhật theo điều kiện:

```java
AtomicInteger stock = new AtomicInteger(10);

int remaining = stock.updateAndGet(
    current -> current > 0 ? current - 1 : current
);
```

Đoạn này cập nhật số lượng nguyên tử, nhưng chỉ từ giá trị cuối không thể luôn suy ra chính xác **luồng hiện tại có lấy được một đơn vị hay không** khi nhiều luồng cùng thao tác. Nếu cần kết quả thành công/thất bại cho chính lần đặt chỗ hiện tại, dùng vòng lặp CAS:

```java
static boolean tryReserve(AtomicInteger stock) {
    while (true) {
        int current = stock.get();
        if (current <= 0) {
            return false;
        }
        if (stock.compareAndSet(current, current - 1)) {
            return true;
        }
    }
}
```

CAS thử thay giá trị chỉ khi nó vẫn bằng giá trị vừa đọc. Nếu luồng khác cập nhật trước, phép thử thất bại và vòng lặp đọc lại. Cách này giữ phép kiểm tra và giảm số lượng trong một thao tác nguyên tử.

### Atomic không tự bảo vệ một nhóm biến

Nếu cần cập nhật đồng thời nhiều trường có liên hệ, một `AtomicInteger` cho từng trường không tạo ra giao dịch chung. Có thể dùng một khóa, hoặc đóng gói trạng thái liên quan vào một đối tượng bất biến rồi thay thế tham chiếu bằng `AtomicReference<State>`. Cần xác định rõ bất biến cần bảo vệ trước khi chọn primitive đồng thời.

## 10. Khi nào race condition vẫn tồn tại dù không có data race?

Một cấu trúc dữ liệu thread-safe bảo vệ các thao tác của nó, nhưng không tự biết chuỗi nghiệp vụ mà ứng dụng muốn thực hiện.

Ví dụ `ConcurrentHashMap`:

```java
if (map.get(key) == null) {
    map.put(key, createValue());
}
```

Mỗi lời gọi map có thể an toàn, nhưng hai luồng vẫn có thể cùng thấy chưa có giá trị và cùng tạo đối tượng. Nếu chỉ muốn cài đặt giá trị khi key chưa tồn tại, dùng `putIfAbsent`. Nếu cần tạo giá trị một cách phối hợp theo key, cân nhắc `computeIfAbsent` và bảo đảm hàm mapping không có tác dụng phụ nguy hiểm khi được gọi theo hợp đồng của API.

Một ví dụ khác là **check-then-act trên tài nguyên bên ngoài**:

```java
// Không an toàn về logic khi nhiều tiến trình/luồng cùng tạo file:
if (!Files.exists(path)) {
    Files.createFile(path);
}
```

Hai bên có thể cùng kiểm tra file chưa tồn tại, sau đó một bên tạo thành công và bên kia nhận lỗi. Nếu mục tiêu là tạo file mới khi chưa tồn tại, gọi trực tiếp `Files.createFile(path)` rồi xử lý `FileAlreadyExistsException` phù hợp hơn. Phép tạo file là thao tác có điều kiện do hệ thống file thực hiện, không cần tách thành hai bước kiểm tra và hành động.

**Bài học:** tìm API nguyên tử phù hợp với chính thao tác nghiệp vụ, thay vì ghép nhiều thao tác thread-safe thành một chuỗi rồi giả định chuỗi đó cũng thread-safe.

## 11. Thread confinement và immutable: giảm nhu cầu đồng bộ

Không phải mọi trạng thái đều cần khóa. Một cách giảm data race là **không chia sẻ dữ liệu có thể thay đổi**:

- **Thread confinement:** mỗi luồng sở hữu dữ liệu riêng; luồng khác không truy cập hoặc sửa dữ liệu đó.
- **Immutable object:** trạng thái sau khi tạo không thay đổi, nên nhiều luồng có thể đọc mà không phải phối hợp việc ghi.
- **Message passing:** các luồng trao đổi thông điệp qua hàng đợi hoặc cơ chế concurrent thay vì cùng sửa một object.

Ví dụ mỗi lần xử lý tạo một accumulator cục bộ:

```java
public int sum(int[] values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

Biến `total` thuộc stack của lần gọi và không được chia sẻ giữa các luồng nếu mỗi luồng gọi phương thức độc lập. Bản thân mảng đầu vào vẫn phải được bảo vệ nếu một luồng khác có thể sửa nó trong lúc tính tổng.

Với message passing, `BlockingQueue` hoặc các cấu trúc concurrent phù hợp có thể làm ranh giới trao đổi dữ liệu. Cần nhớ rằng việc đưa tham chiếu vào queue không tự biến đối tượng mutable thành immutable; sau khi gửi, bên gửi nên ngừng sửa hoặc dùng hợp đồng sở hữu rõ ràng.

## 12. Công bố an toàn cũng là một phần của bài toán

Ngay cả khi object đã được khởi tạo đúng trong một luồng, luồng khác vẫn cần **nhìn thấy tham chiếu và trạng thái khởi tạo** thông qua một cơ chế công bố hợp lệ. Một số cách phổ biến:

| Cách công bố | Ý nghĩa |
| --- | --- |
| Trường `static final` khởi tạo trong quá trình khởi tạo lớp | Cơ chế khởi tạo lớp bảo đảm công bố các giá trị đã thiết lập |
| Trường `final` trong object được xây dựng đúng, không để `this` thoát ra sớm | JMM cung cấp bảo đảm đặc biệt cho final fields sau khi constructor hoàn tất |
| Ghi/đọc qua cùng monitor `synchronized` | Unlock happens-before lần lock tiếp theo trên cùng monitor |
| Ghi/đọc trường `volatile` | Volatile write happens-before volatile read tương ứng theo thứ tự đồng bộ |
| Đưa/nhận qua concurrent collection theo hợp đồng của collection | Các thao tác có quan hệ memory consistency được tài liệu API quy định |

Ví dụ không nên để `this` thoát ra trong constructor trước khi khởi tạo xong:

```java
public class UnsafeRegistration {
    private int value;

    public UnsafeRegistration(Registry registry) {
        registry.register(this); // this thoát ra trước khi constructor hoàn tất
        value = 42;
    }
}
```

Nếu registry công bố tham chiếu cho luồng khác ngay trong lúc constructor chạy, luồng đó có thể quan sát object trước khi quá trình khởi tạo hoàn tất. Hãy khởi tạo đầy đủ rồi mới công bố qua một cơ chế an toàn.

## 13. Những cách xử lý không thay thế được đồng bộ hóa

| Cách làm | Vì sao không giải quyết data race/race condition |
| --- | --- |
| Gọi `Thread.sleep(...)` để “cho luồng kia chạy xong” | Sleep không tạo quan hệ happens-before và không bảo đảm thứ tự cần thiết |
| Chạy thử nhiều lần không thấy lỗi | Lịch thực thi có thể không tái hiện interleaving gây lỗi |
| Dùng `volatile` cho `counter++` | Visibility không biến read-modify-write thành nguyên tử |
| Dùng `ConcurrentHashMap` nhưng ghép nhiều lệnh độc lập | Từng method an toàn không có nghĩa chuỗi nghiệp vụ nguyên tử |
| Khóa một object khi luồng khác khóa object khác | Hai monitor khác nhau không tạo cùng ranh giới đồng bộ |
| Chỉ đánh dấu field là `final` nhưng vẫn để object mutable bên trong | `final` cố định tham chiếu, không tự làm trạng thái object được tham chiếu bất biến |
| Dựa vào thứ tự log hoặc `println` | Logging có thể ảnh hưởng lịch thực thi nhưng không thay thế hợp đồng đồng bộ |

Data race và race condition cũng cần phân biệt với **deadlock**, **livelock** và **starvation**. Deadlock là các luồng chờ nhau theo vòng; livelock là các luồng vẫn hoạt động nhưng không tiến triển; starvation là một luồng không được cấp đủ cơ hội thực thi. Một hệ thống có thể không có data race nhưng vẫn mắc các lỗi tiến triển này.

## 14. Cách kiểm tra và kiểm thử lỗi đồng thời

Lỗi đồng thời thường khó tái hiện vì phụ thuộc lịch thực thi. Quy trình kiểm tra nên kết hợp:

1. **Xác định trạng thái dùng chung:** liệt kê biến, object, collection và tài nguyên mà nhiều luồng có thể truy cập.
2. **Lập bản đồ truy cập:** mỗi biến được đọc/ghi ở đâu, luồng nào thực hiện, cơ chế khóa hoặc volatile nào bảo vệ.
3. **Xác định bất biến nghiệp vụ:** ví dụ số dư không âm, chỉ một owner cho một key, hoặc mỗi công việc chỉ được giao cho một consumer.
4. **Kiểm tra happens-before:** chỉ ra cơ chế cụ thể tạo thứ tự; không dựa vào suy đoán rằng một luồng “chắc đã chạy trước”.
5. **Stress test với nhiều interleaving:** chạy nhiều luồng, nhiều vòng và kiểm tra bất biến cuối cùng; kết quả không lỗi trong một lần chạy không phải chứng minh đầy đủ.
6. **Dùng công cụ phù hợp:** với các đoạn mã concurrency nhỏ và nhạy với JMM, công cụ kiểm thử chuyên biệt như OpenJDK JCStress có thể giúp khám phá kết quả thực thi; cần xem xét các outcome hợp lệ theo JMM thay vì chỉ tìm một output mong đợi.

JMH chủ yếu dùng để đo hiệu năng, không phải công cụ chứng minh tính đúng đắn đồng thời. Kiểm thử và benchmark có mục đích khác nhau.

### Ví dụ kiểm tra bất biến của bộ đếm

```java
import java.util.concurrent.CountDownLatch;

public class CounterStressShape {
    private int count;

    private void increment() {
        synchronized (this) {
            count++;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CounterStressShape counter = new CounterStressShape();
        int threadCount = 8;
        int iterations = 100_000;
        CountDownLatch ready = new CountDownLatch(threadCount);
        CountDownLatch start = new CountDownLatch(1);
        Thread[] workers = new Thread[threadCount];

        for (int i = 0; i < threadCount; i++) {
            workers[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
                for (int j = 0; j < iterations; j++) {
                    counter.increment();
                }
            });
            workers[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread worker : workers) {
            worker.join();
        }

        System.out.println(counter.count); // 800000
    }
}
```

`CountDownLatch` đồng bộ thời điểm bắt đầu để tăng khả năng các luồng cạnh tranh cùng lúc; các hành động trước `countDown()` happens-before các hành động sau lần `await()` thành công tương ứng. `join` đợi các worker kết thúc trước khi đọc kết quả. Việc dùng `synchronized` bảo vệ phép tăng. Đây là ví dụ kiểm tra cơ bản, không thay thế stress test chuyên sâu hoặc phân tích JMM.

## 15. Bảng chọn giải pháp theo loại vấn đề

| Vấn đề | Giải pháp thường phù hợp | Lý do |
| --- | --- | --- |
| Một cờ trạng thái độc lập cần visibility | `volatile boolean` hoặc `AtomicBoolean` | Công bố thay đổi giữa các luồng |
| Bộ đếm tăng/giảm đồng thời | `AtomicInteger`, `AtomicLong` hoặc `LongAdder` tùy yêu cầu | Thao tác atomic hoặc thống kê dưới cạnh tranh |
| Nhiều trường phải thay đổi cùng nhau | `synchronized`/`Lock` bảo vệ chung | Duy trì bất biến nhiều biến |
| Kiểm tra rồi thêm vào concurrent map | `putIfAbsent`/`computeIfAbsent` | Gộp logic thành thao tác nguyên tử theo key |
| Nhiều luồng trao đổi công việc | `BlockingQueue` hoặc concurrent queue | Cơ chế phối hợp và memory consistency theo API |
| Trạng thái không cần chia sẻ | Thread confinement | Loại bỏ tranh chấp từ thiết kế |
| Cấu hình đọc nhiều, ghi ít | Snapshot bất biến và công bố an toàn | Người đọc không cần khóa từng lần |
| Thao tác tài nguyên bên ngoài có tính điều kiện | API nguyên tử của tài nguyên, xử lý lỗi xung đột | Tránh check-then-act nhiều bước |

Không có một primitive đồng thời giải quyết mọi bài toán. Hãy bắt đầu từ **bất biến cần bảo vệ**, sau đó chọn cơ chế có hợp đồng phù hợp.

## 16. Bài thực hành: phân loại và sửa lỗi

### Bài 1 — Data race hay không?

```java
class Example {
    private int value;

    void write() {
        value = 10;
    }

    int read() {
        return value;
    }
}
```

Hai luồng có thể gọi `write` và `read` đồng thời trên cùng instance, không có đồng bộ.

**Đáp án:** Có data race trên `value` vì có truy cập xung đột, ít nhất một lần ghi, và không có happens-before giữa hai thao tác.

### Bài 2 — Volatile có đủ không?

```java
private volatile int count;

void increment() {
    count++;
}
```

**Đáp án:** Không đủ nếu nhiều luồng cùng tăng. `volatile` bảo đảm visibility và ordering, nhưng phép tăng vẫn là read-modify-write. Dùng `AtomicInteger.incrementAndGet()` hoặc khóa.

### Bài 3 — Race condition dù dùng concurrent collection

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

**Đáp án:** Có race condition ở chuỗi check-then-act. Dùng `putIfAbsent` nếu chỉ muốn cài đặt khi chưa có key; dùng `computeIfAbsent` khi cần tạo giá trị theo key với hàm mapping phù hợp.

### Bài 4 — Bảo vệ bất biến hai trường

Một lớp giữ `balance` và `transactionCount`. Mỗi lần nạp tiền phải tăng cả hai; phương thức đọc snapshot phải thấy một cặp giá trị nhất quán.

**Gợi ý:** bảo vệ cả cập nhật và đọc snapshot bằng cùng một monitor; trả về một object snapshot bất biến thay vì để caller đọc hai getter riêng rẽ trong hai thời điểm.

### Bài 5 — Công bố an toàn

Một constructor đăng ký `this` vào registry trước khi gán các trường còn lại.

**Đáp án:** Có nguy cơ công bố object chưa khởi tạo đầy đủ. Hoàn tất constructor trước rồi công bố qua cơ chế có quan hệ happens-before, hoặc dùng thiết kế bất biến và quy trình khởi tạo an toàn.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Phân biệt **data race** (truy cập xung đột không có happens-before) với **race condition** (logic phụ thuộc interleaving); kiểm tra cả hai.
2. Xác định biến dùng chung, các lần đọc/ghi và bất biến nghiệp vụ trước khi chọn primitive đồng thời.
3. Dùng `synchronized` hoặc `Lock` khi cần bảo vệ chuỗi thao tác hoặc nhiều trường như một đơn vị.
4. Dùng `volatile` cho trạng thái đơn giản cần visibility; không dùng nó thay cho atomic read-modify-write.
5. Dùng `AtomicInteger`/`AtomicReference` cho cập nhật nguyên tử phù hợp; nhớ một atomic variable không tự bảo vệ nhiều biến liên quan.
6. Ưu tiên immutable, thread confinement và message passing để giảm trạng thái mutable dùng chung.
7. Dùng API nguyên tử như `putIfAbsent`, `computeIfAbsent` hoặc thao tác tài nguyên chuyên biệt thay cho check-then-act.
8. Chứng minh đường đồng bộ bằng quan hệ happens-before; không dựa vào `sleep`, log hoặc kết quả chạy thử.
9. Kiểm thử bất biến dưới tải đồng thời và cân nhắc công cụ stress test chuyên biệt khi cần phân tích các outcome của JMM.

**Điểm cốt lõi:** data race là vấn đề về quan hệ đọc/ghi bộ nhớ; race condition là vấn đề về tính đúng đắn của chuỗi hành động. Một thiết kế Java đồng thời tốt cần vừa bảo đảm các truy cập được công bố và sắp thứ tự đúng theo JMM, vừa bảo vệ các bất biến nghiệp vụ trước mọi cách đan xen thao tác.
