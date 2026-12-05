# AtomicIntegerArray, AtomicLongArray và AtomicReferenceArray

## 1. Khi nào cần atomic array?

Một mảng thông thường cho phép truy cập theo chỉ số, nhưng các thao tác đọc và ghi phần tử không tự tạo ra một giao thức đồng bộ an toàn khi nhiều luồng cùng cập nhật. Ví dụ, biểu thức `counts[index]++` gồm thao tác đọc, tính toán rồi ghi lại. Hai luồng có thể cùng đọc một giá trị và ghi đè kết quả của nhau, làm mất lần tăng.

Java 5 bổ sung các lớp atomic array trong `java.util.concurrent.atomic`:

- **`AtomicIntegerArray`**: mảng số nguyên `int`, hỗ trợ cập nhật nguyên tử từng phần tử.
- **`AtomicLongArray`**: mảng số nguyên `long`, phù hợp bộ đếm hoặc giá trị số có miền lớn hơn `int`.
- **`AtomicReferenceArray<E>`**: mảng tham chiếu có kiểu, hỗ trợ thay thế và so sánh-thay-thế nguyên tử từng phần tử.

Các lớp này cho phép nhiều luồng thao tác trên cùng một cấu trúc mảng mà không cần tự viết khóa cho từng lần đọc/ghi đơn lẻ. Chúng vẫn là API chuẩn trong Java hiện đại.

Bài thuộc chương **Biến nguyên tử** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào phạm vi nguyên tử của từng chỉ số, thao tác compare-and-set (CAS), visibility theo Java Memory Model, vòng lặp CAS, cách dùng mảng tham chiếu và giới hạn khi invariant trải qua nhiều phần tử. Các ví dụ cơ bản dùng cú pháp tương thích Java 5; API hàm cập nhật được bổ sung từ Java 8 sẽ được ghi rõ phiên bản.

## 2. Ba lớp atomic array và phạm vi bảo đảm

| Lớp | Kiểu phần tử | Thao tác đặc trưng |
|---|---|---|
| `AtomicIntegerArray` | `int` | `getAndIncrement`, `getAndAdd`, `compareAndSet` |
| `AtomicLongArray` | `long` | `getAndIncrement`, `getAndAdd`, `compareAndSet` |
| `AtomicReferenceArray<E>` | Tham chiếu `E` | `getAndSet`, `compareAndSet` |

Điểm chung:

- Độ dài được xác định khi tạo mảng và không thay đổi.
- Các thao tác trên một chỉ số có tính nguyên tử theo hợp đồng của lớp.
- Nhiều luồng có thể dùng chung một instance.
- Không có một giao dịch nguyên tử tự động bao trùm nhiều chỉ số.
- Mảng không tự bảo vệ trạng thái mutable bên trong object được tham chiếu.

Ví dụ, nếu hai luồng cùng gọi `incrementAndGet(0)` trên cùng `AtomicIntegerArray`, cả hai lần tăng đều được tính. Nhưng nếu một luồng tăng chỉ số 0 rồi chỉ số 1, luồng khác vẫn có thể quan sát trạng thái nằm giữa hai thao tác đó.

**Atomic array cung cấp tính nguyên tử ở mức phần tử, không phải tính nguyên tử của toàn bộ mảng.**

## 3. Tạo và khởi tạo AtomicIntegerArray

Tạo mảng có độ dài xác định:

~~~java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(4);
~~~

Các phần tử số nguyên được khởi tạo bằng 0:

~~~java
System.out.println(counts.length()); // 4
System.out.println(counts.get(0));   // 0
~~~

Có thể khởi tạo từ một mảng `int` có sẵn:

~~~java
int[] initial = new int[] { 2, 4, 6 };

AtomicIntegerArray values = new AtomicIntegerArray(initial);
~~~

Constructor sao chép các giá trị ban đầu vào vùng lưu trữ của atomic array. Sau khi tạo, thay đổi `initial[0]` không làm thay đổi `values.get(0)`; hai cấu trúc không dùng chung một mảng nền.

Độ dài cố định:

~~~java
int size = values.length();
~~~

Không có thao tác `add` để mở rộng atomic array. Nếu cần số slot thay đổi theo thời gian, hãy chọn cấu trúc dữ liệu đồng thời phù hợp hoặc quản lý việc thay thế cả instance bằng một giao thức công bố an toàn.

## 4. Đọc và ghi một phần tử

Các thao tác cơ bản:

~~~java
AtomicIntegerArray values = new AtomicIntegerArray(3);

values.set(0, 10);
int current = values.get(0);

System.out.println(current); // 10
~~~

`get(index)` đọc phần tử tại chỉ số. `set(index, value)` ghi phần tử tại chỉ số. Các thao tác này có semantics bộ nhớ tương ứng với truy cập volatile, nên ngoài tính nguyên tử của giá trị phần tử, chúng còn tham gia thiết lập quan hệ visibility giữa các luồng.

Các chỉ số hợp lệ từ 0 đến `length() - 1`. Truy cập chỉ số ngoài phạm vi sẽ ném `IndexOutOfBoundsException`, giống nguyên tắc kiểm tra chỉ số của mảng.

Không nên tách một phép cập nhật thành `get` rồi `set` nếu nhiều luồng có thể cùng sửa:

~~~java
// Không phải một phép tăng nguyên tử:
int oldValue = values.get(0);
values.set(0, oldValue + 1);
~~~

Hai luồng có thể cùng đọc `oldValue` trước khi một luồng ghi. Hãy dùng phương thức cập nhật nguyên tử được cung cấp.

## 5. Các phép tăng, giảm và cộng nguyên tử

`AtomicIntegerArray` và `AtomicLongArray` cung cấp những phép toán số học nguyên tử theo chỉ số.

| Phương thức | Giá trị trả về |
|---|---|
| `getAndIncrement(i)` | Giá trị trước khi tăng 1 |
| `incrementAndGet(i)` | Giá trị sau khi tăng 1 |
| `getAndDecrement(i)` | Giá trị trước khi giảm 1 |
| `decrementAndGet(i)` | Giá trị sau khi giảm 1 |
| `getAndAdd(i, delta)` | Giá trị trước khi cộng `delta` |
| `addAndGet(i, delta)` | Giá trị sau khi cộng `delta` |
| `getAndSet(i, value)` | Giá trị cũ trước khi thay thế |

Ví dụ:

~~~java
AtomicIntegerArray counts = new AtomicIntegerArray(2);

int before = counts.getAndIncrement(0);
int after = counts.incrementAndGet(0);

int oldTotal = counts.getAndAdd(1, 5);
int newTotal = counts.addAndGet(1, 3);

System.out.println(before);   // 0
System.out.println(after);    // 2
System.out.println(oldTotal); // 0
System.out.println(newTotal); // 8
~~~

Các phương thức `getAnd...` trả giá trị trước thao tác; các phương thức `...AndGet` trả giá trị sau thao tác. Chọn đúng biến thể để tránh vô tình dùng giá trị cũ thay cho giá trị mới.

`AtomicLongArray` có nhóm thao tác tương tự nhưng làm việc với `long`:

~~~java
AtomicLongArray totals = new AtomicLongArray(2);

long previous = totals.getAndAdd(0, 10000000000L);
long current = totals.addAndGet(0, 500L);
~~~

Phép cộng số nguyên vẫn tuân theo quy tắc tràn của kiểu `int` hoặc `long`. Atomicity không có nghĩa là tự kiểm tra overflow hay từ chối giá trị vượt miền biểu diễn. Nếu miền nghiệp vụ không cho phép tràn, cần kiểm tra và cập nhật bằng một vòng CAS có điều kiện.

## 6. compareAndSet: cập nhật khi giá trị vẫn như mong đợi

CAS là viết tắt của **compare-and-set**. Một thao tác CAS nhận ba thông tin:

1. Chỉ số cần cập nhật.
2. Giá trị kỳ vọng đang có.
3. Giá trị mới muốn ghi.

Nếu giá trị hiện tại vẫn bằng giá trị kỳ vọng, thao tác ghi giá trị mới và trả `true`. Nếu một luồng khác đã thay đổi phần tử, thao tác không ghi và trả `false`.

Ví dụ:

~~~java
AtomicIntegerArray stock = new AtomicIntegerArray(1);
stock.set(0, 10);

boolean updated = stock.compareAndSet(0, 10, 9);

System.out.println(updated); // true
System.out.println(stock.get(0)); // 9
~~~

Nếu giá trị hiện tại không còn là 10, CAS thất bại:

~~~java
boolean updatedAgain = stock.compareAndSet(0, 10, 8);

System.out.println(updatedAgain); // false
System.out.println(stock.get(0)); // 9
~~~

CAS hữu ích khi muốn thay đổi dựa trên trạng thái đã đọc mà không ghi đè cập nhật của luồng khác. Kết quả `false` là tín hiệu rằng giả định cũ không còn đúng; caller cần đọc lại và quyết định có thử lại hay xử lý xung đột.

### CAS không phải phép so sánh rồi ghi tách rời

Không tự mô phỏng CAS bằng:

~~~java
if (values.get(index) == expected) {
    values.set(index, update);
}
~~~

Một luồng khác có thể thay đổi phần tử giữa `get` và `set`. `compareAndSet` kết hợp kiểm tra và cập nhật thành một thao tác nguyên tử.

## 7. Vòng lặp CAS để cập nhật theo điều kiện

Một mẫu phổ biến là đọc giá trị, tính giá trị mới rồi thử CAS. Nếu CAS thất bại, đọc lại và thử tiếp:

~~~java
static int addIfBelow(
        AtomicIntegerArray values,
        int index,
        int delta,
        int limit) {

    for (;;) {
        int current = values.get(index);

        if (current + delta > limit) {
            return current;
        }

        int next = current + delta;

        if (values.compareAndSet(index, current, next)) {
            return next;
        }
    }
}
~~~

Nếu một luồng khác thay đổi phần tử trước khi CAS thành công, vòng lặp quay lại đọc giá trị mới và đánh giá điều kiện trên trạng thái mới.

Ví dụ trên giả định phép cộng không overflow. Nếu `current + delta` có thể vượt miền `int`, cần kiểm tra overflow trước khi cộng hoặc dùng phép tính an toàn phù hợp với miền dữ liệu.

### Không lặp vô hạn một cách mù quáng

Vòng CAS có thể retry nhiều lần khi contention cao. Một luồng khác liên tục cập nhật cùng chỉ số có thể khiến CAS thất bại nhiều lần. Hãy cân nhắc:

- Giữ phần tính toán trong vòng lặp ngắn.
- Không thực hiện I/O hoặc side effect trước khi CAS thành công.
- Có metric để quan sát contention nếu đây là đường nóng.
- Dùng lock hoặc cấu trúc khác nếu logic phức tạp và retry quá nhiều.

CAS loop là kỹ thuật cập nhật có điều kiện, không phải lựa chọn mặc định cho mọi đoạn code đồng thời.

## 8. AtomicLongArray cho bộ đếm và tổng tích lũy

`AtomicLongArray` phù hợp khi mỗi slot lưu một bộ đếm hoặc tổng có thể vượt miền `int`. Ví dụ thống kê số sự kiện theo nhóm:

~~~java
import java.util.concurrent.atomic.AtomicLongArray;

final class EventCounters {
    private final AtomicLongArray counters;

    EventCounters(int categories) {
        counters = new AtomicLongArray(categories);
    }

    void record(int category, long amount) {
        counters.addAndGet(category, amount);
    }

    long count(int category) {
        return counters.get(category);
    }

    int categories() {
        return counters.length();
    }
}
~~~

Mỗi nhóm có một slot độc lập. Nhiều luồng có thể gọi `record` cùng lúc và phép cộng trên từng slot không làm mất cập nhật.

Tuy nhiên, nếu một slot duy nhất nhận phần lớn traffic, các luồng sẽ tranh chấp trên cùng vị trí atomic. Khi đó CAS/atomic operation vẫn đúng nhưng throughput có thể giảm do tranh chấp cache coherence.

Nếu cần bộ đếm có throughput cao dưới contention lớn và không cần đọc một snapshot nguyên tử chính xác trong lúc cập nhật, `LongAdder` (Java 8+) có thể phù hợp hơn. `LongAdder.sum()` trong khi đang có cập nhật đồng thời chỉ là kết quả quan sát tổng tại thời điểm gọi, không phải một phép snapshot nguyên tử với mọi increment đang diễn ra.

## 9. AtomicReferenceArray cho các slot tham chiếu

`AtomicReferenceArray<E>` lưu các tham chiếu kiểu `E` và cho phép cập nhật nguyên tử từng slot:

~~~java
import java.util.concurrent.atomic.AtomicReferenceArray;

AtomicReferenceArray<String> names =
    new AtomicReferenceArray<String>(3);

names.set(0, "An");
String current = names.get(0);

String previous = names.getAndSet(0, "Binh");
~~~

`getAndSet(index, value)` trả tham chiếu cũ và thay bằng tham chiếu mới trong cùng thao tác nguyên tử.

Mảng tham chiếu cho phép lưu `null`:

~~~java
AtomicReferenceArray<String> slots =
    new AtomicReferenceArray<String>(2);

slots.set(0, null);
boolean installed = slots.compareAndSet(0, null, "ready");
~~~

Ở đây `null` có thể được dùng làm sentinel biểu diễn slot chưa được lấp đầy. Nếu nghiệp vụ cũng cần lưu một trạng thái null có ý nghĩa riêng, hãy dùng một object trạng thái không-null để phân biệt.

Khác với `ConcurrentHashMap`, `AtomicReferenceArray` không cấm null reference. Quy tắc của mỗi cấu trúc dữ liệu là khác nhau; không suy rộng chính sách null từ map sang atomic array.

## 10. CAS trên tham chiếu dùng identity, không dùng equals

Với `AtomicReferenceArray`, `compareAndSet(index, expected, update)` so sánh tham chiếu hiện tại với `expected` theo identity (`==`), không gọi `equals()`.

Ví dụ:

~~~java
final class Config {
    private final String mode;

    Config(String mode) {
        this.mode = mode;
    }

    public boolean equals(Object other) {
        if (!(other instanceof Config)) {
            return false;
        }
        return mode.equals(((Config) other).mode);
    }
}

AtomicReferenceArray<Config> configs =
    new AtomicReferenceArray<Config>(1);

Config first = new Config("safe");
Config anotherEqual = new Config("safe");

configs.set(0, first);

boolean changed = configs.compareAndSet(
    0,
    anotherEqual,
    new Config("fast")
);

System.out.println(changed); // false
~~~

Hai object có thể `equals()` trả `true` nhưng vẫn là hai tham chiếu khác nhau. CAS thất bại vì slot đang giữ `first`, không phải `anotherEqual`.

Nếu muốn CAS thành công, truyền đúng tham chiếu đã đọc từ slot hoặc dùng một giao thức version/state phù hợp. Không tạo một object mới chỉ có nội dung bằng nhau rồi kỳ vọng CAS nhận nó.

## 11. Cập nhật tham chiếu theo trạng thái cũ

Có thể dùng CAS loop để thay một tham chiếu dựa trên nội dung của object hiện tại:

~~~java
final class Config {
    final int version;
    final String mode;

    Config(int version, String mode) {
        this.version = version;
        this.mode = mode;
    }
}

static void switchMode(
        AtomicReferenceArray<Config> configs,
        int index,
        String newMode) {

    for (;;) {
        Config current = configs.get(index);

        if (current == null) {
            return;
        }

        Config updated = new Config(
            current.version + 1,
            newMode
        );

        if (configs.compareAndSet(index, current, updated)) {
            return;
        }
    }
}
~~~

Mỗi lần CAS thất bại, vòng lặp đọc lại tham chiếu mới nhất và tạo một phiên bản mới dựa trên trạng thái đó. Object `Config` trong ví dụ là immutable sau khi tạo, nên các reader có thể giữ tham chiếu cũ mà không lo object đó bị sửa tại chỗ.

Đây là mẫu hữu ích để công bố một trạng thái immutable mới. Nếu object được tham chiếu là mutable và nhiều luồng sửa field bên trong mà không đồng bộ, tính nguyên tử của việc thay tham chiếu không bảo vệ những field đó.

## 12. Java Memory Model: atomic array còn bảo đảm visibility

Atomic array không chỉ làm cho một thao tác cập nhật phần tử không bị xen giữa. Các phương thức đọc/ghi và CAS còn có memory effects được quy định tương tự truy cập volatile.

Ví dụ producer công bố dữ liệu:

~~~java
final class Message {
    final String text;

    Message(String text) {
        this.text = text;
    }
}

AtomicReferenceArray<Message> mailbox =
    new AtomicReferenceArray<Message>(1);

// Producer:
Message message = new Message("ready");
mailbox.set(0, message);

// Consumer:
Message received = mailbox.get(0);
if (received != null) {
    System.out.println(received.text);
}
~~~

Khi producer hoàn tất việc tạo object rồi công bố tham chiếu bằng `set`, consumer đọc tham chiếu bằng `get` có thể quan sát trạng thái đã được công bố theo quan hệ memory của atomic reference. Đây là một cách safe publication cho tham chiếu và trạng thái được thiết lập trước lần công bố.

Điều này không làm mọi thao tác sau đó trên object tự động thread-safe. Nếu producer tiếp tục sửa các field mutable sau `set`, cần một giao thức đồng bộ khác cho những lần sửa đó.

### CAS cũng có memory effects

`compareAndSet` có semantics bộ nhớ của một lần đọc và ghi volatile trên phần tử tương ứng. Vì vậy, khi CAS thành công để công bố một tham chiếu hoặc trạng thái mới, các luồng đọc cùng phần tử qua atomic API có thể dựa vào quan hệ visibility được quy định.

Không thay các thao tác atomic bằng một mảng thường rồi cho rằng `int`/`long` đọc ghi đơn lẻ là đủ. Atomicity, visibility và phối hợp nhiều bước là các yêu cầu khác nhau.

## 13. Mỗi chỉ số nguyên tử, nhưng toàn mảng không phải snapshot

Xét hai slot biểu diễn số lượng đã nhận và số lượng đã xử lý:

~~~java
AtomicIntegerArray stats = new AtomicIntegerArray(2);

// Một luồng cập nhật:
stats.incrementAndGet(0);
stats.incrementAndGet(1);
~~~

Mỗi phép tăng riêng lẻ là nguyên tử. Nhưng một luồng đọc khác có thể chạy sau lần tăng đầu tiên và trước lần tăng thứ hai:

~~~java
int received = stats.get(0);
int processed = stats.get(1);
~~~

Reader có thể quan sát `received` đã tăng trong khi `processed` chưa tăng. Điều đó không vi phạm hợp đồng atomic array.

Nếu invariant yêu cầu hai slot luôn thay đổi cùng nhau, ví dụ `received - processed` phải giữ một quan hệ nhất định trong mọi snapshot, hai thao tác riêng biệt không đủ. Hãy bảo vệ toàn bộ invariant bằng một lock chung hoặc thiết kế lại thành một trạng thái bất biến được thay thế bằng một CAS trên một tham chiếu duy nhất.

### Không thể CAS nhiều chỉ số cùng lúc

`compareAndSet(index, expected, update)` chỉ thao tác trên một index. Không có API chuẩn trong ba lớp atomic array để CAS đồng thời index 0 và index 1 như một giao dịch duy nhất.

Đừng tự tạo giao dịch nhiều slot bằng cách CAS lần lượt rồi hy vọng không có reader nào nhìn thấy trạng thái trung gian. Nếu cần tính nhất quán nhiều phần tử, dùng khóa hoặc một cấu trúc trạng thái duy nhất.

## 14. API hàm cập nhật từ Java 8

Java 8 bổ sung các phương thức nhận hàm cập nhật cho các atomic array, như:

- `getAndUpdate(index, updateFunction)`
- `updateAndGet(index, updateFunction)`
- `getAndAccumulate(index, value, accumulatorFunction)`
- `accumulateAndGet(index, value, accumulatorFunction)`

Chúng giúp diễn đạt cập nhật dựa trên giá trị hiện tại mà không phải tự viết CAS loop. Ví dụ:

~~~java
AtomicIntegerArray counts = new AtomicIntegerArray(2);

int updated = counts.updateAndGet(
    0,
    new java.util.function.IntUnaryOperator() {
        public int applyAsInt(int current) {
            return current + 5;
        }
    }
);
~~~

Ví dụ dùng `IntUnaryOperator` là API Java 8+, không thuộc Java 5. `AtomicLongArray` có phiên bản tương ứng với `LongUnaryOperator`; `AtomicReferenceArray<E>` nhận `UnaryOperator<E>` hoặc `BinaryOperator<E>` cho các phép cập nhật tương ứng.

**Hàm cập nhật có thể được gọi lại nhiều lần** nếu CAS bên trong thất bại do tranh chấp. Vì vậy, function phải không có side effect hoặc phải an toàn khi được thực thi lặp. Không gửi email, ghi database, tăng một bộ đếm ngoài hoặc thực hiện I/O bên trong function rồi giả định nó chỉ chạy đúng một lần.

Nếu cần hỗ trợ Java 5, dùng các phương thức atomic cơ bản và tự viết CAS loop như phần trước.

## 15. ABA và trạng thái tham chiếu

CAS thường kiểm tra giá trị hiện tại có còn bằng giá trị kỳ vọng hay không. Với tham chiếu, một tình huống có thể xảy ra:

1. Luồng A đọc tham chiếu `A`.
2. Luồng B thay `A` thành `B`.
3. Luồng B lại thay `B` về đúng tham chiếu `A`.
4. Luồng A CAS với expected `A` có thể thành công.

Luồng A không biết trạng thái đã đi qua `B`. Đây là vấn đề **ABA**.

ABA chỉ là vấn đề khi lịch sử thay đổi trung gian có ý nghĩa đối với thuật toán. Nếu chỉ cần biết tham chiếu hiện tại có đúng object kỳ vọng hay không, việc quay lại cùng tham chiếu có thể hoàn toàn hợp lệ.

Nếu cần phát hiện cả thay đổi trung gian, hãy gắn version/sequence với trạng thái. Một lựa chọn chuẩn là `AtomicStampedReference`, lưu tham chiếu cùng một stamp; mỗi lần cập nhật có thể tăng stamp để CAS kiểm tra cả hai. Với mảng, có thể lưu một object immutable chứa value và version trong `AtomicReferenceArray`, rồi CAS toàn bộ tham chiếu trạng thái đó.

Không tăng version trong một field mutable tách rời rồi giả định CAS tham chiếu tự bảo vệ field version. Giá trị và version cần được đóng gói trong cùng trạng thái được thay thế nguyên tử.

## 16. Chọn atomic array, lock hay cấu trúc khác

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Bộ đếm độc lập theo slot, mỗi slot cập nhật nguyên tử | `AtomicIntegerArray` hoặc `AtomicLongArray` |
| Mỗi slot chứa tham chiếu và cần CAS thay object | `AtomicReferenceArray<E>` |
| Cập nhật đơn giản một biến hoặc một slot | Phương thức atomic chuyên dụng |
| Một invariant liên quan nhiều slot | `Lock`/`synchronized` hoặc trạng thái immutable duy nhất |
| Bộ đếm nóng có contention rất cao, chấp nhận tổng quan sát không phải snapshot nguyên tử | `LongAdder` cho từng nhóm/slot |
| Cần cấu trúc thay đổi kích thước và truy cập đồng thời | Collection đồng thời phù hợp với mô hình dữ liệu |
| Cần ưu tiên rõ ràng hoặc thao tác nhiều bước có rollback | Thiết kế giao thức cấp cao, thường dùng lock |

Không phải cứ dùng CAS là nhanh hơn khóa. Với contention cao, nhiều luồng có thể liên tục retry và tranh chấp cùng cache line. Một lock có thể cho hiệu năng ổn định hơn nếu vùng cập nhật phức tạp hoặc retry tốn kém.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `get` rồi `set` để tăng | Mất cập nhật khi hai luồng cùng đọc | Dùng `incrementAndGet` hoặc `getAndAdd` |
| Nghĩ atomic array bảo vệ mọi index như một giao dịch | Reader có thể thấy trạng thái trung gian | Dùng lock hoặc một trạng thái CAS duy nhất |
| Nghĩ constructor capacity là giới hạn thay đổi kích thước | Mô hình sai về cấu trúc mảng | Độ dài cố định; tạo cấu trúc mới theo giao thức rõ ràng nếu cần |
| Không kiểm tra index | `IndexOutOfBoundsException` | Xác thực index ở ranh giới API |
| CAS thất bại nhưng vẫn dùng giá trị cũ | Cập nhật dựa trên giả định lỗi thời | Đọc lại và tính lại trong vòng CAS |
| Thực hiện side effect trước CAS | Retry có thể lặp side effect | Chỉ thực hiện side effect sau khi commit hoặc dùng giao thức riêng |
| So sánh tham chiếu bằng `equals` khi dùng CAS | CAS có thể thất bại dù object bằng nhau theo nội dung | CAS dùng identity; truyền đúng tham chiếu kỳ vọng |
| Cho rằng atomic reference làm object bên trong thread-safe | Field mutable vẫn có race condition | Dùng object immutable hoặc đồng bộ riêng |
| Dùng update function có side effect | Function có thể được gọi lại | Dùng hàm thuần, không side effect |
| Bỏ qua overflow của int/long | Giá trị quay vòng theo quy tắc kiểu số | Kiểm tra miền và dùng CAS có điều kiện |
| Dùng atomic array cho invariant nhiều slot | Không có snapshot nguyên tử toàn mảng | Khóa chung hoặc đóng gói trạng thái |
| Không xét ABA | CAS có thể không phát hiện trạng thái đã đổi rồi quay lại | Dùng version/stamp nếu lịch sử thay đổi quan trọng |

## 18. Ví dụ hoàn chỉnh: bộ đếm theo loại sự kiện

Ví dụ sau dùng `AtomicLongArray` để ghi nhận số sự kiện theo nhóm. Mỗi luồng cập nhật slot tương ứng mà không cần khóa ngoài:

~~~java
import java.util.concurrent.atomic.AtomicLongArray;

public class EventMetrics {

    private final AtomicLongArray counters;

    public EventMetrics(int categoryCount) {
        if (categoryCount <= 0) {
            throw new IllegalArgumentException(
                "categoryCount phải lớn hơn 0"
            );
        }

        counters = new AtomicLongArray(categoryCount);
    }

    public void record(int category) {
        checkCategory(category);
        counters.incrementAndGet(category);
    }

    public void add(int category, long amount) {
        checkCategory(category);
        counters.addAndGet(category, amount);
    }

    public long count(int category) {
        checkCategory(category);
        return counters.get(category);
    }

    public long[] snapshot() {
        long[] result = new long[counters.length()];

        for (int i = 0; i < result.length; i++) {
            result[i] = counters.get(i);
        }

        return result;
    }

    private void checkCategory(int category) {
        if (category < 0 || category >= counters.length()) {
            throw new IndexOutOfBoundsException(
                "category không hợp lệ: " + category
            );
        }
    }
}
~~~

Phương thức `snapshot()` tạo một mảng thường để caller không nhận tham chiếu tới cấu trúc atomic bên trong. Tuy nhiên, nó đọc từng slot lần lượt. Nếu các luồng vẫn đang cập nhật, kết quả là một tập giá trị được quan sát qua nhiều thời điểm, **không phải snapshot nguyên tử của toàn bộ counters**.

Nếu báo cáo cần một snapshot nhất quán giữa tất cả nhóm, hãy tạm dừng producer theo giao thức phù hợp hoặc dùng lock chung bao quanh cả cập nhật và snapshot. Không thể đạt bảo đảm đó chỉ bằng cách gọi `get` từng slot.

## 19. Bài tập tự kiểm tra

### Bài 1 — Tăng nguyên tử

Hai luồng cùng gọi `incrementAndGet(0)` một lần trên cùng `AtomicIntegerArray`. Nếu giá trị ban đầu là 4, giá trị cuối là bao nhiêu?

**Đáp án:** 6. Mỗi phép tăng trên cùng slot là nguyên tử nên cả hai lần tăng đều được ghi nhận.

### Bài 2 — Giá trị trả về

`getAndAdd(1, 5)` trả về giá trị trước hay sau khi cộng?

**Đáp án:** Giá trị trước khi cộng. Dùng `addAndGet(1, 5)` nếu cần giá trị sau cập nhật.

### Bài 3 — CAS thất bại

Một luồng đọc slot được 10. Luồng khác đổi slot thành 11. Sau đó luồng đầu gọi `compareAndSet(index, 10, 12)`. Kết quả là gì?

**Đáp án:** `false`, slot vẫn là 11. Luồng đầu phải đọc lại và quyết định cập nhật dựa trên trạng thái mới.

### Bài 4 — Độ dài

Tạo `new AtomicIntegerArray(8)`. Có thể thêm phần tử thứ chín bằng một phương thức của object này không?

**Đáp án:** Không. Độ dài atomic array cố định từ lúc tạo. Cần một cấu trúc khác nếu kích thước thay đổi.

### Bài 5 — So sánh tham chiếu

Hai object khác nhau có `equals()` trả `true`. `AtomicReferenceArray.compareAndSet` có xem chúng là cùng expected reference không?

**Đáp án:** Không. CAS so sánh identity của tham chiếu (`==`), không dùng `equals()`.

### Bài 6 — Toàn mảng

Một luồng tăng index 0 rồi index 1. Luồng khác đọc cả hai index. Có bảo đảm reader chỉ thấy trạng thái trước cả hai lần tăng hoặc sau cả hai lần tăng không?

**Đáp án:** Không. Mỗi thao tác trên một index là nguyên tử riêng; toàn bộ chuỗi không phải giao dịch. Dùng lock chung nếu cần invariant nhiều slot.

### Bài 7 — Update function

Một `updateAndGet` nhận function gửi thông báo email rồi trả giá trị mới. Thiết kế này có an toàn không?

**Đáp án:** Không nên. Function có thể được gọi lại khi CAS retry, dẫn đến gửi email nhiều lần. Function cập nhật nên thuần và không có side effect.

### Bài 8 — Chọn cấu trúc

Một hệ thống cần tăng bộ đếm theo 20 nhóm; mỗi nhóm độc lập và cần đọc giá trị từng nhóm. Lựa chọn nào phù hợp?

**Đáp án:** `AtomicLongArray(20)` là lựa chọn phù hợp khi cần phép tăng/đọc nguyên tử từng nhóm. Nếu contention trên từng nhóm rất cao và không cần snapshot nguyên tử, cân nhắc `LongAdder` cho từng nhóm.

## 20. Ghi nhớ khi áp dụng trong Java hiện đại

**`AtomicIntegerArray`, `AtomicLongArray` và `AtomicReferenceArray` cung cấp thao tác nguyên tử cho từng phần tử có chỉ số cố định.** Dùng các phép `incrementAndGet`, `getAndAdd`, `getAndSet` hoặc `compareAndSet` thay cho chuỗi đọc rồi ghi không nguyên tử. CAS cho phép cập nhật có điều kiện; nếu thất bại, hãy đọc lại và tính lại trên trạng thái mới.

Các thao tác atomic còn cung cấp memory effects để công bố và quan sát cập nhật giữa các luồng. Với `AtomicReferenceArray`, CAS so sánh identity của tham chiếu; việc thay tham chiếu nguyên tử không làm object mutable bên trong tự trở nên thread-safe. API hàm cập nhật từ Java 8 có thể gọi lại function khi retry, nên function cần không có side effect.

Atomic array không tạo snapshot hay giao dịch cho toàn bộ mảng. Nếu invariant trải qua nhiều index, dùng lock chung hoặc đóng gói dữ liệu liên quan vào một trạng thái immutable được thay thế nguyên tử. Chọn atomic array khi các slot thực sự độc lập; đo contention và cân nhắc `LongAdder` hoặc khóa khi workload cho thấy cần thiết.
