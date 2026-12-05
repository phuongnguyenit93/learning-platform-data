# get, set, getAndSet và compareAndSet

## 1. Bốn thao tác cơ bản của biến nguyên tử

Các lớp trong package `java.util.concurrent.atomic` cung cấp thao tác nguyên tử trên một giá trị được chia sẻ giữa nhiều luồng. Những lớp như `AtomicInteger`, `AtomicLong`, `AtomicBoolean` và `AtomicReference<V>` xuất hiện từ Java 5 và vẫn được sử dụng trong Java hiện đại.

Bài này tập trung vào bốn thao tác nền tảng:

- `get()`: đọc giá trị hiện tại một cách an toàn giữa các luồng.
- `set(value)`: ghi giá trị mới.
- `getAndSet(value)`: thay giá trị và trả về giá trị cũ trong một thao tác nguyên tử.
- `compareAndSet(expected, update)`: chỉ cập nhật nếu giá trị hiện tại vẫn bằng giá trị kỳ vọng; kiểm tra và cập nhật là một thao tác nguyên tử.

Các thao tác này giải quyết hai nhu cầu khác nhau: đọc/ghi một giá trị đơn lẻ và thực hiện cập nhật có điều kiện mà không tách bước kiểm tra khỏi bước ghi. Chúng cũng cung cấp các bảo đảm về visibility và ordering theo hợp đồng bộ nhớ của Java.

Sau bài học, bạn có thể:

- Phân biệt thao tác đọc/ghi đơn lẻ với read-modify-write.
- Giải thích vì sao `get()` rồi `set()` không thay thế được CAS.
- Dùng `getAndSet()` để lấy giá trị cũ và thay giá trị mới một cách nguyên tử.
- Viết vòng lặp CAS để cập nhật theo điều kiện.
- Phân biệt CAS trên kiểu nguyên thủy với CAS trên tham chiếu.
- Nhận diện ABA và giới hạn của biến nguyên tử khi invariant liên quan nhiều biến.

## 2. get(): đọc giá trị hiện tại

Ví dụ với `AtomicInteger`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicGetDemo {
    public static void main(String[] args) {
        AtomicInteger activeRequests = new AtomicInteger(12);

        int current = activeRequests.get();
        System.out.println(current); // 12
    }
}
```

`get()` trả về giá trị được quan sát tại thời điểm thao tác đọc. Nếu một luồng khác cập nhật cùng biến nguyên tử, lần gọi `get()` tiếp theo có thể quan sát giá trị mới.

Không nên giữ một giá trị đọc được rồi giả định nó vẫn là giá trị hiện tại ở những câu lệnh sau. Một luồng khác có thể cập nhật biến ngay sau khi `get()` hoàn tất:

```java
int observed = activeRequests.get();
// Luồng khác có thể cập nhật activeRequests ở đây.
useObservedValue(observed);
```

`observed` là snapshot của giá trị tại lần đọc; nó không tự cập nhật theo biến nguyên tử.

## 3. set(): ghi một giá trị mới

`set(value)` ghi giá trị mới vào biến nguyên tử:

```java
AtomicInteger activeRequests = new AtomicInteger(12);

activeRequests.set(20);
System.out.println(activeRequests.get()); // 20
```

Một lần ghi giá trị nguyên thủy qua `set()` là thao tác nguyên tử. Với các lớp atomic, `get()` và `set()` có semantics bộ nhớ tương ứng với volatile read và volatile write. Vì vậy, reader dùng cùng biến nguyên tử có thể quan sát giá trị được công bố theo hợp đồng memory consistency của API.

Tuy nhiên, `set()` chỉ ghi giá trị được truyền vào. Nó không kiểm tra giá trị cũ trước khi ghi và không bảo vệ một phép tính gồm nhiều bước.

### 3.1. Vì sao get() rồi set() không phải một thao tác nguyên tử?

Đoạn sau có race condition nếu nhiều luồng cùng tăng bộ đếm:

```java
AtomicInteger counter = new AtomicInteger(0);

int current = counter.get();
counter.set(current + 1);
```

Hai luồng có thể cùng đọc `0`, sau đó mỗi luồng đều ghi `1`. Kết quả cuối cùng là `1` dù có hai lần tăng được yêu cầu. Từng lần `get()` và `set()` đều an toàn riêng lẻ, nhưng cả chuỗi không nguyên tử.

Nếu mục tiêu là tăng bộ đếm, dùng thao tác read-modify-write có sẵn như `incrementAndGet()` hoặc `getAndIncrement()`. Nếu cập nhật phụ thuộc vào một điều kiện do ứng dụng tính, dùng vòng lặp CAS.

## 4. getAndSet(): thay giá trị và nhận lại giá trị cũ

`getAndSet(newValue)` thực hiện đọc giá trị hiện tại và ghi giá trị mới trong một thao tác nguyên tử. Kết quả trả về là giá trị **trước khi thay thế**:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class GetAndSetDemo {
    public static void main(String[] args) {
        AtomicInteger state = new AtomicInteger(10);

        int previous = state.getAndSet(25);

        System.out.println(previous);    // 10
        System.out.println(state.get()); // 25
    }
}
```

Khác với cặp `get()` và `set()`, không luồng nào có thể chen một cập nhật khác vào giữa bước đọc giá trị cũ và bước ghi giá trị mới của chính lời gọi `getAndSet()`.

### 4.1. Dùng getAndSet để lấy một lô công việc đang chờ

Một bộ đếm pending có thể tích lũy số sự kiện. Worker lấy số hiện tại và reset về 0 bằng một thao tác:

```java
AtomicInteger pending = new AtomicInteger();

public void recordEvent() {
    pending.incrementAndGet();
}

public int takePendingBatch() {
    return pending.getAndSet(0);
}
```

Nếu producer tăng bộ đếm trước điểm tuyến tính hóa của `getAndSet(0)`, giá trị tăng đó nằm trong batch vừa lấy. Nếu producer tăng sau điểm đó, giá trị mới thuộc batch tiếp theo. Không có lần tăng nào bị mất chỉ vì việc lấy và reset được thực hiện bằng một thao tác nguyên tử.

Đây là mẫu hữu ích cho thống kê, gom sự kiện hoặc lấy số lượng công việc tích lũy. Trong ứng dụng thực tế, phần xử lý batch phải có chính sách retry nếu xử lý thất bại; atomic reset không tự khôi phục batch đã lấy.

### 4.2. Ví dụ đổi trạng thái một lần

Với `AtomicBoolean`, `getAndSet(true)` có thể cho biết trạng thái trước đó và đặt trạng thái mới trong một thao tác:

```java
import java.util.concurrent.atomic.AtomicBoolean;

public class StartFlagDemo {
    private final AtomicBoolean started = new AtomicBoolean(false);

    public boolean markStarted() {
        return !started.getAndSet(true);
    }
}
```

Phương thức trả `true` cho lời gọi đầu tiên quan sát giá trị cũ là `false`; các lời gọi sau trả `false`. Nếu mục tiêu là chỉ một luồng được quyền chuyển trạng thái từ false sang true, `compareAndSet(false, true)` thường thể hiện ý định rõ hơn vì nó chỉ thành công khi trạng thái trước đó đúng bằng false.

## 5. compareAndSet(): cập nhật nếu giá trị chưa thay đổi

CAS (Compare-And-Set) nhận hai giá trị:

```java
boolean compareAndSet(int expectedValue, int newValue);
```

Phương thức thực hiện logic sau như **một thao tác nguyên tử**:

1. Đọc giá trị hiện tại.
2. So sánh với `expectedValue`.
3. Nếu bằng nhau, ghi `newValue` và trả `true`.
4. Nếu không bằng, giữ nguyên giá trị và trả `false`.

Ví dụ:

```java
AtomicInteger state = new AtomicInteger(10);

boolean first = state.compareAndSet(10, 20);
boolean second = state.compareAndSet(10, 30);

System.out.println(first);       // true
System.out.println(second);      // false
System.out.println(state.get()); // 20
```

Lần đầu thành công vì giá trị tại thời điểm CAS là 10. Sau đó giá trị là 20, nên lần CAS thứ hai với expected bằng 10 thất bại và không ghi 30.

### 5.1. CAS tránh race giữa kiểm tra và cập nhật

Không nên viết:

```java
if (state.get() == 10) {
    state.set(20);
}
```

Một luồng khác có thể thay đổi `state` sau khi điều kiện `if` được kiểm tra nhưng trước khi `set(20)` chạy. Luồng hiện tại có thể ghi đè cập nhật mới mà không biết.

Hãy dùng:

```java
boolean updated = state.compareAndSet(10, 20);
```

Điều kiện và cập nhật được thực hiện nguyên tử. Nếu có luồng khác thay đổi giá trị trước CAS, CAS thất bại; caller biết rằng giả định về giá trị cũ không còn đúng.

### 5.2. CAS thất bại không tự cập nhật lại

Khi `compareAndSet(expected, update)` trả `false`, biến nguyên tử không bị thay đổi bởi chính lời gọi đó. Caller phải quyết định bước tiếp theo:

- Bỏ qua vì một luồng khác đã xử lý.
- Đọc lại trạng thái và tính giá trị mới.
- Thử lại trong vòng lặp.
- Trả lỗi hoặc báo xung đột cho tầng gọi.

Không dùng lại `expected` cũ vô hạn mà không đọc lại trạng thái; điều kiện ban đầu có thể đã lỗi thời.
## 6. Vòng lặp CAS để cập nhật theo điều kiện

Một mẫu phổ biến là đọc giá trị, tính giá trị mong muốn, thử CAS; nếu thất bại thì đọc lại và thử lại:

```java
import java.util.concurrent.atomic.AtomicInteger;

public class CasUpdateDemo {
    public static int incrementUpTo(AtomicInteger value, int limit) {
        while (true) {
            int current = value.get();
            if (current >= limit) {
                return current;
            }

            int next = current + 1;
            if (value.compareAndSet(current, next)) {
                return next;
            }
            // CAS thất bại: quay lại đọc trạng thái mới.
        }
    }

    public static void main(String[] args) {
        AtomicInteger active = new AtomicInteger(4);
        System.out.println(incrementUpTo(active, 5)); // 5
        System.out.println(incrementUpTo(active, 5)); // 5
    }
}
```

Trong ví dụ, không luồng nào có thể tăng giá trị vượt quá `limit` thông qua phương thức này. Nếu nhiều luồng cùng gọi, chỉ một CAS có thể chuyển một giá trị `current` cụ thể sang `current + 1`; các luồng còn lại phải đọc lại.

Giả sử hai luồng cùng đọc giá trị 4. Cả hai tính giá trị kế tiếp là 5. Luồng A CAS 4 thành 5 và thành công; CAS của luồng B với expected bằng 4 thất bại. B phải đọc lại 5, thấy đã đạt giới hạn và trả về. Nếu B bỏ qua thất bại hoặc thử lại mãi với expected cũ, thuật toán không hoàn thành đúng ý định.

## 7. CAS trên AtomicReference

Với `AtomicReference<V>`, các phương thức tương tự áp dụng cho tham chiếu:

```java
import java.util.concurrent.atomic.AtomicReference;

public class AtomicReferenceDemo {
    static final class Config {
        final String mode;

        Config(String mode) {
            this.mode = mode;
        }
    }

    public static void main(String[] args) {
        Config initial = new Config("safe");
        AtomicReference<Config> current =
                new AtomicReference<Config>(initial);

        Config observed = current.get();
        Config replacement = new Config("strict");
        boolean changed = current.compareAndSet(observed, replacement);

        System.out.println(changed);
        System.out.println(current.get().mode); // strict
    }
}
```

Với `AtomicReference`, CAS so sánh **identity của tham chiếu** (tương đương `==`), không gọi `equals()`. Hai object có nội dung bằng nhau theo `equals()` nhưng là hai instance khác nhau vẫn không được xem là cùng expected reference.

Các object được cập nhật bằng CAS thường nên bất biến: tạo phiên bản mới, sau đó thay tham chiếu nguyên tử. Reader lấy tham chiếu hiện tại rồi đọc snapshot object mà không cần sửa object đó tại chỗ.

`getAndSet()` cũng hoạt động với tham chiếu:

```java
AtomicReference<Config> current =
        new AtomicReference<Config>(new Config("safe"));
Config previous = current.getAndSet(new Config("strict"));

System.out.println(previous.mode);       // safe
System.out.println(current.get().mode); // strict
```

Việc thay tham chiếu và lấy tham chiếu cũ là một thao tác nguyên tử. Object cũ vẫn có thể được các luồng khác giữ tham chiếu; thay thế trong AtomicReference không tự hủy object cũ.

## 8. Memory visibility và ordering

Các lớp atomic không chỉ tránh mất cập nhật do race. Chúng còn cung cấp memory effects được đặc tả trong Java API:

- `get()` có semantics của một volatile read.
- `set(value)` có semantics của một volatile write.
- `getAndSet(value)` là một read-modify-write nguyên tử với memory effects theo hợp đồng của thao tác.
- `compareAndSet(expected, update)` thực hiện đọc/ghi có điều kiện nguyên tử với memory effects theo hợp đồng CAS.

Ví dụ công bố một cấu hình:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Config> configRef =
        new AtomicReference<Config>();

// Producer khởi tạo object rồi công bố:
configRef.set(new Config("https://service.example", 3000));

// Reader lấy tham chiếu đã công bố:
Config config = configRef.get();
if (config != null) {
    use(config.endpoint, config.timeoutMillis);
}
```

Khi reader lấy tham chiếu thông qua biến atomic sau khi producer công bố, các thao tác khởi tạo xảy ra trước lần ghi công bố được hiển thị theo quan hệ bộ nhớ của API. Thiết kế object immutable giúp tránh phải đồng bộ các lần sửa field sau khi công bố.

Memory visibility không có nghĩa mọi thao tác nghiệp vụ gồm nhiều biến trở thành một transaction. Atomic chỉ bảo vệ thao tác trên chính biến nguyên tử.

## 9. Atomic không bảo vệ invariant gồm nhiều biến

Giả sử tài khoản có hai biến:

```java
AtomicInteger balance = new AtomicInteger(100);
AtomicInteger transactionCount = new AtomicInteger(0);
```

Nếu cập nhật số dư và số giao dịch bằng hai thao tác atomic riêng, luồng đọc vẫn có thể quan sát trạng thái trung gian giữa hai lần cập nhật. Mỗi biến nguyên tử đúng riêng lẻ nhưng cặp giá trị có thể không thỏa invariant tại thời điểm đọc.

Nếu một invariant cần nhiều field thay đổi cùng nhau, hãy cân nhắc:

- Dùng một lock để bảo vệ toàn bộ trạng thái và các thao tác đọc/ghi liên quan.
- Gói trạng thái vào một object immutable rồi dùng `AtomicReference` CAS để thay toàn bộ snapshot.
- Dùng transaction hoặc cơ chế đồng bộ ở tầng lưu trữ nếu trạng thái nằm ngoài bộ nhớ.

Không tạo nhiều atomic riêng rồi giả định chúng có chung một điểm commit.

## 10. Vấn đề ABA

CAS thông thường chỉ so sánh giá trị hiện tại với expected. Nó không phát hiện một giá trị đã thay đổi rồi quay lại đúng giá trị ban đầu.

Ví dụ với `AtomicReference`:

1. Luồng A đọc tham chiếu A.
2. Luồng B thay A thành B.
3. Luồng B thay B trở lại A.
4. Luồng A gọi `compareAndSet(A, C)` và thành công vì tham chiếu hiện tại lại là A.

CAS thành công dù trạng thái đã trải qua thay đổi trung gian. Đây là vấn đề ABA. Nếu thuật toán chỉ quan tâm giá trị hiện tại, việc quay lại A có thể không gây vấn đề. Nếu lịch sử thay đổi cũng quan trọng, có thể dùng `AtomicStampedReference` để gắn thêm stamp/version vào tham chiếu:

```java
import java.util.concurrent.atomic.AtomicStampedReference;

String initial = "A";
AtomicStampedReference<String> reference =
        new AtomicStampedReference<String>(initial, 0);

int[] observedStamp = new int[1];
String observed = reference.get(observedStamp);
String replacement = "C";

boolean changed = reference.compareAndSet(
        observed, replacement, observedStamp[0], observedStamp[0] + 1);
```

CAS chỉ thành công nếu cả tham chiếu và stamp đều khớp. Stamp cần được cập nhật theo giao thức nhất quán của ứng dụng; nó không tự giải quyết mọi vấn đề về vòng đời object hoặc tràn version.

## 11. Chọn thao tác nào?

| Nhu cầu | Phương thức | Kết quả |
| --- | --- | --- |
| Đọc giá trị hiện tại | `get()` | Giá trị được quan sát tại thời điểm đọc |
| Ghi giá trị mới không cần điều kiện | `set(value)` | Ghi giá trị mới |
| Thay giá trị và cần biết giá trị cũ | `getAndSet(value)` | Trả giá trị trước khi thay |
| Chỉ ghi nếu giá trị vẫn như kỳ vọng | `compareAndSet(expected, update)` | `true` nếu cập nhật; `false` nếu expected không còn đúng |
| Tăng/giảm bộ đếm | `incrementAndGet()`, `decrementAndGet()` | Read-modify-write chuyên dụng |
| Tính giá trị mới dựa trên trạng thái hiện tại | Vòng lặp CAS | Đọc lại và tính lại khi CAS thất bại |
| Cập nhật nhiều field phải nhất quán cùng lúc | Lock hoặc immutable snapshot qua một AtomicReference | Một điểm bảo vệ invariant rõ ràng |

## 12. Những lỗi thường gặp

| Lỗi hoặc giả định | Cách hiểu đúng |
| --- | --- |
| `get()` rồi `set(get() + 1)` là atomic | Hai thao tác riêng; có thể mất cập nhật |
| `set()` kiểm tra giá trị cũ trước khi ghi | `set()` ghi vô điều kiện |
| `getAndSet()` trả giá trị mới | Nó trả giá trị cũ trước khi thay |
| CAS thất bại vẫn ghi giá trị update | CAS thất bại không thay đổi biến |
| CAS thất bại nghĩa là lỗi chương trình | Có thể chỉ là một luồng khác đã cập nhật trước; caller cần quyết định retry hay bỏ qua |
| CAS trên AtomicReference dùng `equals()` | So sánh identity của tham chiếu |
| Một AtomicInteger bảo vệ invariant của nhiều field | Nó chỉ bảo vệ thao tác trên chính giá trị đó |
| AtomicReference tự làm object bên trong immutable | Các field mutable vẫn cần thiết kế an toàn luồng |
| CAS không gặp ABA | CAS có thể thành công khi giá trị đã đổi rồi quay lại expected |
| Atomic luôn nhanh hơn lock | Hiệu năng phụ thuộc contention, thuật toán và workload; cần đo trong ngữ cảnh thực |

## 13. Bài tập tự kiểm tra

1. Khởi tạo `AtomicInteger(5)`. Gọi `get()`, `set(8)`, `getAndSet(10)` và `compareAndSet(10, 12)`. Ghi lại giá trị trả về và giá trị cuối.
2. Hai luồng cùng thực hiện `get()` rồi `set(current + 1)`. Mô tả một lịch chạy làm mất một lần tăng.
3. Thay đoạn trên bằng `incrementAndGet()`. Vì sao kết quả không mất cập nhật?
4. Dùng `getAndSet(0)` để lấy batch counter. Một producer tăng counter đúng lúc reset; giải thích event thuộc batch trước hay batch sau theo thứ tự nguyên tử.
5. Viết vòng lặp CAS để chỉ tăng bộ đếm tới một giới hạn. Vì sao phải đọc lại và tính lại sau CAS thất bại?
6. Với `AtomicReference`, tạo hai object có `equals()` trả `true` nhưng là hai instance khác nhau. Kiểm tra vì sao CAS bằng instance thứ hai không khớp expected instance thứ nhất.
7. Mô tả chuỗi A → B → A khiến CAS expected A vẫn thành công. Khi nào điều đó là vấn đề?
8. Hai biến `AtomicInteger` biểu diễn balance và transaction count. Vì sao reader có thể thấy cặp giá trị trung gian?
9. Thiết kế một object cấu hình immutable và công bố nó qua `AtomicReference`. Giải thích vai trò của `get()` và `set()`.
10. Khi nào nên dùng lock thay cho nhiều biến atomic riêng lẻ?

## 14. Nguyên tắc áp dụng trong Java hiện đại

- Dùng `get()` và `set()` cho đọc/ghi đơn lẻ; không ghép chúng thành read-modify-write rồi giả định chuỗi là nguyên tử.
- Dùng `getAndSet()` khi cần lấy giá trị cũ và thay giá trị mới tại một điểm nguyên tử.
- Dùng `compareAndSet()` khi cập nhật chỉ hợp lệ nếu trạng thái vẫn khớp kỳ vọng.
- Khi CAS thất bại, đọc lại trạng thái và tính lại theo chính sách retry của thuật toán.
- Dùng `AtomicReference` với object immutable khi cần công bố một snapshot trạng thái.
- Nhớ CAS của `AtomicReference` so sánh identity, không phải `equals()`.
- Đánh giá ABA nếu thuật toán phụ thuộc vào lịch sử thay đổi, cân nhắc stamp/version khi phù hợp.
- Dùng lock hoặc một snapshot nguyên tử duy nhất khi invariant trải qua nhiều field.
- Đo hiệu năng theo contention và workload; không mặc định atomic luôn nhanh hơn lock.

## Tài liệu tham khảo

- [Java SE 25 API – AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html) — get, set, getAndSet, compareAndSet và các phép cập nhật nguyên tử.
- [Java SE 25 API – AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html) — thao tác nguyên tử trên tham chiếu và semantics CAS.
- [Java SE 25 API – AtomicBoolean](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html) — trạng thái boolean nguyên tử.
- [Java SE 25 API – AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html) — kết hợp tham chiếu và stamp để phát hiện một số trường hợp ABA.
- [Java SE 25 API – Package java.util.concurrent.atomic](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html) — mô tả chung về atomic variables và memory effects.
