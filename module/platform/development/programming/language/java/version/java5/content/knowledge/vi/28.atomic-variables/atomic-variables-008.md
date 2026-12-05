# Tính nguyên tử từng phần tử so với toàn bộ mảng

## 1. Vì sao cần phân biệt nguyên tử theo phần tử và nguyên tử toàn mảng?

Trong chương trình nhiều luồng, một mảng thường chứa các bộ đếm, trạng thái hoặc số lượng theo từng nhóm. Nhiều thread có thể cập nhật các vị trí khác nhau, đồng thời một thread khác đọc nhiều vị trí để tính tổng hoặc kiểm tra một invariant chung.

AtomicIntegerArray, AtomicLongArray và AtomicReferenceArray cung cấp thao tác nguyên tử cho từng phần tử. Một lần đọc, ghi, compare-and-set hoặc read-modify-write trên một chỉ số được thực hiện như một thao tác nguyên tử đối với chỉ số đó.

Tuy nhiên, **một loạt thao tác trên nhiều chỉ số không tự trở thành một giao dịch nguyên tử cho cả mảng**. Thread khác có thể quan sát trạng thái trung gian giữa hai lần cập nhật; một vòng lặp đọc từng phần tử cũng có thể kết hợp giá trị được quan sát ở những thời điểm khác nhau.

Đây là ranh giới quan trọng khi chọn cấu trúc dữ liệu:

- Nếu mỗi chỉ số là một biến độc lập, atomic array thường phù hợp.
- Nếu nhiều chỉ số phải thay đổi cùng nhau để giữ invariant, cần một cơ chế phối hợp ở cấp toàn bộ trạng thái, chẳng hạn lock hoặc một snapshot immutable được công bố qua AtomicReference.
- Nếu chỉ cần một counter tổng hợp, một atomic scalar có thể đơn giản hơn cả mảng.

Các API atomic array được đưa vào từ Java 5 và vẫn áp dụng trong Java hiện đại. Bài học này thuộc chương **Biến nguyên tử** của module JAVA_VERSION_JAVA5.

Sau bài học, bạn có thể:

1. Phân biệt atomicity của một phần tử với atomicity của toàn mảng.
2. Dùng AtomicIntegerArray, AtomicLongArray và AtomicReferenceArray đúng mục đích.
3. Hiểu CAS trên một chỉ số và giới hạn của nhiều CAS liên tiếp.
4. Giải thích memory visibility khi đọc/ghi từng phần tử.
5. Nhận diện snapshot đọc không nhất quán và invariant nhiều phần tử.
6. Chọn lock hoặc immutable aggregate để cập nhật nhiều vị trí cùng lúc.
7. Phân biệt atomic array với mảng chứa các đối tượng atomic riêng lẻ.

## 2. Atomic array cung cấp điều gì?

Các lớp atomic array nằm trong java.util.concurrent.atomic:

| Kiểu | Giá trị mỗi phần tử | Dùng khi |
| --- | --- | --- |
| AtomicIntegerArray | int | Counter hoặc trạng thái số nguyên theo chỉ số |
| AtomicLongArray | long | Bộ đếm lớn, sequence hoặc số liệu 64-bit |
| AtomicReferenceArray<E> | Tham chiếu tới object | Mỗi vị trí trỏ tới một trạng thái/object có thể thay thế nguyên tử |

Độ dài của atomic array được cố định khi tạo. Các thao tác cập nhật phần tử không thêm hoặc xóa vị trí và không biến mảng thành collection có thể resize.

Ví dụ:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray counts = new AtomicIntegerArray(4);

counts.set(0, 10);
counts.incrementAndGet(0);

int current = counts.get(0); // 11
```

set(0, 10) ghi giá trị ở chỉ số 0. incrementAndGet(0) tăng chính phần tử đó một cách nguyên tử và trả giá trị sau khi tăng. get(0) đọc nguyên tử giá trị của chỉ số 0.

### 2.1. Những thao tác phổ biến

| Phương thức | Ý nghĩa |
| --- | --- |
| get(index) | Đọc một phần tử |
| set(index, value) | Ghi một phần tử |
| getAndSet(index, value) | Thay giá trị và trả giá trị cũ |
| compareAndSet(index, expect, update) | Chỉ cập nhật nếu giá trị hiện tại bằng expected |
| getAndIncrement(index) | Tăng một đơn vị, trả giá trị cũ |
| incrementAndGet(index) | Tăng một đơn vị, trả giá trị mới |
| getAndAdd(index, delta) | Cộng delta, trả giá trị cũ |
| addAndGet(index, delta) | Cộng delta, trả giá trị mới |

Các phương thức read-modify-write này thao tác nguyên tử trên **một chỉ số**. Không có overload nhận một tập index để cập nhật cả nhóm như một transaction.

### 2.2. Độ dài và khởi tạo

Có thể tạo atomic array bằng độ dài hoặc bằng mảng đầu vào:

```java
AtomicIntegerArray empty = new AtomicIntegerArray(3);

int[] initial = { 4, 8, 12 };
AtomicIntegerArray copied = new AtomicIntegerArray(initial);
```

Constructor nhận mảng đầu vào khởi tạo atomic array từ các giá trị của mảng đó; nó tạo trạng thái lưu trữ riêng. Thay đổi mảng đầu vào sau khi constructor trả về không phải cách cập nhật atomic array.

Lấy độ dài bằng length(). Đọc hoặc ghi index ngoài phạm vi sẽ ném IndexOutOfBoundsException.

## 3. Atomicity của một phần tử

Một thao tác trên một index có điểm hiệu lực nguyên tử. Nếu nhiều thread cùng gọi incrementAndGet(2), mỗi lần tăng đều được tính vào cùng phần tử; các lần cập nhật không ghi đè nhau như mẫu đọc-sửa-ghi thông thường.

Ví dụ:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

final class ShardCounters {
    private final AtomicIntegerArray counts;

    ShardCounters(int shardCount) {
        counts = new AtomicIntegerArray(shardCount);
    }

    void record(int shard) {
        counts.incrementAndGet(shard);
    }

    int read(int shard) {
        return counts.get(shard);
    }
}
```

Nhiều thread có thể gọi record(3) cùng lúc. Atomic increment bảo đảm không mất lần tăng trên phần tử 3.

Các thao tác trên index khác nhau không tạo ra một critical section chung cho cả array. Vì thế, một thread cập nhật index 0 và thread khác cập nhật index 1 có thể tiến hành độc lập theo semantics của từng phần tử.

### 3.1. Không tự viết read-modify-write bằng get rồi set

Mẫu sau không nguyên tử:

```java
int oldValue = counts.get(index);
counts.set(index, oldValue + 1);
```

Hai thread có thể cùng đọc một giá trị cũ, cùng tính giá trị mới giống nhau rồi ghi đè, làm mất một lần tăng.

Dùng thao tác chuyên biệt:

```java
counts.incrementAndGet(index);
```

Hoặc dùng CAS loop nếu phép cập nhật có điều kiện phức tạp.

### 3.2. CAS chỉ bảo vệ index được chỉ định

Ví dụ:

```java
boolean changed = counts.compareAndSet(2, 5, 6);
```

Thao tác này chỉ thành công nếu phần tử ở index 2 đang bằng 5; nó không kiểm tra hoặc khóa các index khác. Một thread khác vẫn có thể cập nhật index 0 hoặc 1 trong lúc CAS đang diễn ra.

CAS không biến nhiều lời gọi liên tiếp thành một giao dịch chung.

## 4. Ví dụ CAS loop cho một phần tử

Khi phép cập nhật cần điều kiện, có thể dùng vòng lặp CAS:

```java
static int addIfNonNegative(
        AtomicIntegerArray values,
        int index,
        int delta) {

    for (;;) {
        int current = values.get(index);
        int next = current + delta;

        if (next < 0) {
            return current;
        }

        if (values.compareAndSet(index, current, next)) {
            return next;
        }
        // Một thread khác đã thay đổi index; đọc lại và thử lại.
    }
}
```

Mỗi lần CAS chỉ cập nhật một phần tử. Nếu thread khác thay đổi cùng index sau khi ta đọc current, CAS thất bại; vòng lặp đọc giá trị mới và tính lại.

Với phép cộng đơn giản không có điều kiện, hãy ưu tiên addAndGet(index, delta). CAS loop hữu ích khi logic cập nhật phụ thuộc giá trị hiện tại.

### 4.1. Không đặt side effect vào hàm cập nhật có thể retry

Các API Java 8+ như updateAndGet(index, function) có thể gọi lại hàm cập nhật khi cạnh tranh khiến CAS thất bại. Hàm nên thuần và không có side effect bên ngoài:

```java
int updated = values.updateAndGet(
        index,
        current -> current < 100 ? current + 1 : current);
```

Không gửi email, ghi database hoặc tăng counter khác bên trong hàm update nếu các side effect đó không được phép lặp lại.
## 5. Atomic array và memory visibility

Các thao tác đọc/ghi trên phần tử atomic có semantics bộ nhớ tương ứng với thao tác volatile trên biến phần tử đó:

- get(index) có memory effect của volatile read.
- set(index, value) có memory effect của volatile write.
- Các thao tác CAS và read-modify-write cung cấp atomicity cùng memory effects theo hợp đồng của atomic API.

Điều này giúp thread đọc một index quan sát được các cập nhật đã được công bố qua cùng cơ chế đồng bộ. Tuy nhiên, một lần ghi vào index 0 không tự tạo quan hệ thứ tự cho mọi thao tác độc lập trên index 1.

Ví dụ:

```java
AtomicIntegerArray state = new AtomicIntegerArray(2);

// Producer
state.set(0, 1);

// Consumer
int first = state.get(0);
```

get(0) đọc phần tử bằng semantics volatile read và có thể quan sát giá trị được công bố bởi set(0, 1) theo quy tắc đồng bộ của cùng biến atomic.

Không nên suy rộng thành: chỉ cần đọc index 0 thì mọi trường mutable không liên quan ở nơi khác đều tự an toàn. Hãy xác định đúng biến được công bố và quan hệ happens-before cần thiết.

### 5.1. AtomicReferenceArray công bố tham chiếu, không làm object con bất biến

Ví dụ:

```java
AtomicReferenceArray<Message> messages =
        new AtomicReferenceArray<>(10);

Message message = new Message();
message.initialize();
messages.set(0, message);

Message received = messages.get(0);
```

Thao tác set/get ở index 0 cung cấp semantics publication cho tham chiếu và các hành động khởi tạo xảy ra trước khi set. Nhưng nếu producer tiếp tục sửa các trường mutable của message sau set trong khi consumer đọc, atomic reference không tự bảo vệ các lần sửa sau đó.

Dùng immutable object, defensive copy hoặc cơ chế đồng bộ riêng cho trạng thái mutable bên trong object.

## 6. Một vòng lặp đọc mảng không phải snapshot nguyên tử

Giả sử mảng có hai phần tử biểu diễn số lượng hàng tồn và số lượng đã đặt. Một thread cập nhật hai phần tử; thread khác đọc lần lượt:

```java
int available = state.get(0);
int reserved = state.get(1);
```

Mỗi lần get là nguyên tử cho index tương ứng. Nhưng hai lần get không tạo thành một thao tác nguyên tử chung. Writer có thể cập nhật giữa hai lần đọc.

Ví dụ trạng thái ban đầu là available = 10, reserved = 0. Writer chuyển một đơn vị:

1. Ghi available thành 9.
2. Ghi reserved thành 1.

Reader có thể đọc available = 9 sau bước 1, rồi đọc reserved = 0 trước bước 2. Reader quan sát cặp (9, 0), dù trạng thái nghiệp vụ hợp lệ trước và sau giao dịch là (10, 0) hoặc (9, 1).

Đây là **snapshot không nhất quán theo thời điểm**: từng phần tử được đọc nguyên tử nhưng toàn bộ tập giá trị không đại diện cho một trạng thái chung duy nhất.

### 6.1. Tính tổng bằng vòng lặp cũng không phải snapshot

```java
long sum = 0;

for (int i = 0; i < counters.length(); i++) {
    sum += counters.get(i);
}
```

Mỗi get an toàn ở cấp phần tử. Nhưng trong khi vòng lặp chạy, thread khác có thể tăng hoặc giảm các index chưa đọc hoặc đã đọc. Tổng thu được có thể ghép các giá trị từ những thời điểm khác nhau.

Đây có thể là số liệu thống kê chấp nhận được nếu ứng dụng chỉ cần quan sát gần đúng. Không dùng kết quả này để quyết định một invariant tài chính hoặc nghiệp vụ cần snapshot nhất quán.

### 6.2. Copy từng phần tử cũng không tạo snapshot

Tạo một mảng thường bằng cách đọc từng index:

```java
int[] snapshot = new int[state.length()];

for (int i = 0; i < state.length(); i++) {
    snapshot[i] = state.get(i);
}
```

Mảng đích là bản sao riêng, nhưng các giá trị có thể được đọc tại những thời điểm khác nhau. Việc copy không tự tạo tính nguyên tử cho toàn bộ snapshot.

Nếu cần snapshot nhất quán, reader và writer phải dùng cùng một giao thức đồng bộ, hoặc reader lấy một tham chiếu tới immutable state đã được công bố nguyên tử.

## 7. Không thể giữ invariant nhiều phần tử chỉ bằng atomic từng index

Giả sử một mảng lưu số lượng theo hai kho. Nghiệp vụ chuyển một đơn vị từ kho A sang kho B và yêu cầu tổng số lượng không đổi.

Nếu dùng hai thao tác riêng:

```java
stock.addAndGet(0, -1);
stock.addAndGet(1, 1);
```

mỗi thao tác riêng lẻ là nguyên tử. Nhưng giữa hai thao tác, thread khác có thể đọc hoặc cập nhật trạng thái. Atomic array không cung cấp transaction bao trùm cả hai index.

Tương tự, điều kiện kiểu:

```java
if (stock.get(0) > 0 && stock.get(1) == 0) {
    stock.set(0, stock.get(0) - 1);
    stock.set(1, stock.get(1) + 1);
}
```

là một chuỗi check-then-act. Trạng thái có thể đổi giữa lúc kiểm tra và cập nhật; còn phép get thứ hai có thể đọc một giá trị khác phép get thứ nhất.

**Atomicity của từng phần tử không bảo vệ invariant liên phần tử.**

## 8. Cách 1: dùng một lock bảo vệ toàn bộ mảng

Nếu nhiều phần tử phải được đọc hoặc cập nhật như một đơn vị, cách trực tiếp là dùng một lock chung. Mọi reader và writer phải tuân thủ cùng lock; không được có đường truy cập bỏ qua lock.

Ví dụ:

```java
import java.util.concurrent.locks.ReentrantLock;

final class Stock {
    private final int[] quantities;
    private final ReentrantLock lock = new ReentrantLock();

    Stock(int warehouseCount) {
        quantities = new int[warehouseCount];
    }

    boolean transfer(int from, int to, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException();
        }

        lock.lock();
        try {
            if (quantities[from] < amount) {
                return false;
            }

            quantities[from] -= amount;
            quantities[to] += amount;
            return true;
        } finally {
            lock.unlock();
        }
    }

    int[] snapshot() {
        lock.lock();
        try {
            return quantities.clone();
        } finally {
            lock.unlock();
        }
    }
}
```

Trong ví dụ, cả chuyển kho và snapshot đều dùng cùng lock. Reader không thể chen vào giữa hai phép ghi của transfer. Bản sao trả về phản ánh một trạng thái nhất quán tại thời điểm giữ lock.

Nếu tất cả thao tác đều phải dùng lock này, mảng thường int[] là đủ; bọc từng phần tử bằng atomic array trong cùng critical section thường không đem lại lợi ích.

### 8.1. Lock phải bảo vệ tất cả đường truy cập

Nếu writer dùng lock nhưng một reader khác đọc quantities[i] mà không lấy lock, reader đó vẫn có thể quan sát trạng thái trung gian. Đồng bộ chỉ có tác dụng khi mọi thread tham gia cùng một giao thức.

## 9. Cách 2: công bố immutable aggregate bằng AtomicReference

Một lựa chọn khác là đóng gói toàn bộ trạng thái vào một object immutable rồi thay thế tham chiếu tới object đó bằng CAS. Thao tác CAS trên tham chiếu trở thành điểm công bố nguyên tử của phiên bản trạng thái mới.

Ví dụ:

```java
import java.util.concurrent.atomic.AtomicReference;

final class StockState {
    private final int[] quantities;

    StockState(int[] source) {
        quantities = source.clone();
    }

    int get(int index) {
        return quantities[index];
    }

    int[] copy() {
        return quantities.clone();
    }

    StockState transfer(int from, int to, int amount) {
        int[] next = quantities.clone();
        next[from] -= amount;
        next[to] += amount;
        return new StockState(next);
    }
}

final class ImmutableStock {
    private final AtomicReference<StockState> current =
            new AtomicReference<>(new StockState(new int[] { 10, 20 }));

    boolean transfer(int from, int to, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException();
        }

        for (;;) {
            StockState before = current.get();

            if (before.get(from) < amount) {
                return false;
            }

            StockState after = before.transfer(from, to, amount);

            if (current.compareAndSet(before, after)) {
                return true;
            }
        }
    }

    int[] snapshot() {
        StockState state = current.get();
        return state.copy();
    }
}
```

Mỗi lần cập nhật tạo một object state mới. CAS thay thế tham chiếu current từ phiên bản cũ sang phiên bản mới trong một thao tác nguyên tử. Reader lấy một tham chiếu state duy nhất và đọc tất cả phần tử từ cùng phiên bản immutable.

Lưu ý:

- Mảng bên trong không được sửa sau khi object state được tạo.
- Constructor sao chép dữ liệu đầu vào.
- Không trả trực tiếp mảng nội bộ ra ngoài.
- Nếu CAS thất bại, vòng lặp đọc phiên bản mới và tính lại.
- Hàm tạo state mới không nên thực hiện side effect bên ngoài vì có thể được chạy lại.

Cách này phù hợp khi cần snapshot nhất quán và số lần đọc nhiều so với cập nhật, nhưng mỗi lần cập nhật phải copy dữ liệu và có thể retry khi cạnh tranh cao.
## 10. AtomicReferenceArray có giải quyết atomicity toàn mảng không?

AtomicReferenceArray<E> cung cấp thao tác nguyên tử trên từng slot tham chiếu. Ví dụ:

```java
AtomicReferenceArray<String> names =
        new AtomicReferenceArray<>(3);

names.set(0, "An");
names.compareAndSet(0, "An", "Binh");
String value = names.get(0);
```

Thao tác compare-and-set ở index 0 không khóa index 1 hoặc 2. Nếu cần thay ba tham chiếu cùng lúc như một phiên bản cấu hình, atomic reference array không cung cấp transaction cho ba slot.

Có thể thay cả cấu hình bằng một AtomicReference<ConfigSnapshot> chứa object immutable. Reader lấy một tham chiếu snapshot, nhờ đó tất cả trường thuộc cùng phiên bản.

### 10.1. Tham chiếu nguyên tử không làm object mutable an toàn

Nếu một slot trỏ tới ArrayList, việc get/set tham chiếu là atomic nhưng các thao tác add/remove trên list vẫn cần đồng bộ. AtomicReferenceArray chỉ quản lý slot, không tự áp dụng khóa lên object được tham chiếu.

Hãy ưu tiên object immutable hoặc một giao thức đồng bộ riêng cho nội dung object.

## 11. So sánh AtomicIntegerArray với AtomicInteger[]

Hai cách biểu diễn thường bị nhầm lẫn:

```java
AtomicIntegerArray values = new AtomicIntegerArray(4);

AtomicInteger[] cells = {
        new AtomicInteger(),
        new AtomicInteger(),
        new AtomicInteger(),
        new AtomicInteger()
};
```

| Tiêu chí | AtomicIntegerArray | AtomicInteger[] |
| --- | --- | --- |
| Lưu trữ | Atomic array quản lý các giá trị primitive | Mảng tham chiếu tới các object AtomicInteger |
| Cập nhật value | Atomic theo index | Atomic trong từng object AtomicInteger |
| Thay thế slot | Không có thao tác thay object cho từng index; set giá trị primitive | Gán lại slot là thao tác trên mảng tham chiếu thường, cần publication/synchronization phù hợp |
| Overhead | Không cần một object AtomicInteger riêng cho mỗi phần tử | Có object wrapper cho từng phần tử |
| Snapshot toàn bộ | Không nguyên tử | Không nguyên tử |
| Invariant nhiều phần tử | Cần cơ chế phối hợp riêng | Cần cơ chế phối hợp riêng |

Với AtomicInteger[], lời gọi cells[0].incrementAndGet() cập nhật nguyên tử giá trị bên trong object đang được tham chiếu. Nhưng nếu thread khác thay cells[0] bằng một object khác, thao tác thay slot không tự trở thành một atomic reference update. Cần bảo vệ việc thay thế slot bằng lock, volatile reference tới cấu trúc phù hợp hoặc một concurrent abstraction.

Đọc/ghi tham chiếu trong Java không bị xé thành một nửa reference, nhưng mảng tham chiếu thông thường không cung cấp volatile semantics hay giao thức publication cho việc thay slot đồng thời. AtomicInteger chỉ bảo vệ giá trị bên trong object mà nó đang đại diện.

Nếu số lượng phần tử cố định và chỉ cần cập nhật primitive theo index, AtomicIntegerArray thường biểu đạt ý định trực tiếp hơn.

## 12. Chọn AtomicIntegerArray, AtomicLongArray hay AtomicReferenceArray

| Nhu cầu | Lựa chọn |
| --- | --- |
| Counter int độc lập theo index | AtomicIntegerArray |
| Counter có thể vượt giới hạn int | AtomicLongArray |
| Mỗi slot trỏ tới object immutable có thể thay thế | AtomicReferenceArray<E> |
| Cập nhật nhiều phần tử cùng nhau | Lock chung hoặc immutable aggregate qua AtomicReference |
| Snapshot toàn bộ nhất quán, đọc nhiều | Immutable snapshot được thay thế bằng một atomic reference |
| Cập nhật nhiều phần tử với invariant phức tạp | Lock/transaction phù hợp với phạm vi trạng thái |
| Chỉ cần một tổng duy nhất | AtomicLong hoặc counter scalar thích hợp |

Đừng chọn atomic array chỉ vì dữ liệu đang có hình dạng mảng. Nếu thao tác nghiệp vụ luôn cần đọc và cập nhật toàn bộ mảng như một đơn vị, một lock chung hoặc immutable aggregate thường dễ giải thích và kiểm chứng hơn.

## 13. Hiệu năng và chi phí cạnh tranh

Atomic array tránh việc ứng dụng phải khóa toàn bộ cấu trúc cho mỗi thao tác đơn phần tử. Nhưng điều đó không có nghĩa mọi workload đều nhanh hơn lock.

Hiệu năng phụ thuộc:

- Số thread cùng cập nhật một index.
- Tỷ lệ đọc/ghi.
- Số lượng index được phân tán.
- Chi phí CAS retry khi nhiều thread tranh chấp cùng phần tử.
- Kích thước mảng và vòng đời dữ liệu.
- Chi phí copy nếu dùng immutable snapshot.
- Tác động cache và garbage collection.

Nếu tất cả thread cùng tăng một index duy nhất, điểm cập nhật đó vẫn là nơi tranh chấp. Chia counter theo shard có thể giảm contention nếu nghiệp vụ cho phép; tổng đọc sau đó vẫn là một phép tổng hợp không atomic snapshot.

Không nên suy luận lock-free hoặc atomic luôn nhanh hơn từ tên API. Hãy benchmark với số producer/consumer, tỷ lệ truy cập và kích thước dữ liệu đại diện; đo cả throughput, tail latency và allocation.

## 14. Những lỗi thường gặp

| Ngộ nhận/lỗi | Hậu quả | Cách hiểu hoặc sửa |
| --- | --- | --- |
| Mỗi phần tử atomic nên toàn mảng atomic | Reader có thể thấy trạng thái trung gian | Dùng lock hoặc immutable aggregate |
| Hai CAS liên tiếp là một transaction | Thread khác có thể quan sát giữa hai CAS | Phối hợp ở cấp trạng thái |
| Vòng lặp get từng index tạo snapshot | Các giá trị có thể đến từ thời điểm khác nhau | Dùng snapshot protocol chung |
| get rồi set để tăng counter | Mất cập nhật khi cạnh tranh | Dùng increment/add hoặc CAS loop |
| AtomicReferenceArray làm object con thread-safe | Chỉ slot tham chiếu được quản lý atomic | Immutable payload hoặc đồng bộ nội dung |
| AtomicInteger[] và AtomicIntegerArray tương đương | Slot của mảng tham chiếu thường không atomic publication | Chọn kiểu theo semantics và quản lý slot replacement |
| Lock chỉ ở writer là đủ | Reader bỏ qua lock có thể thấy trạng thái dở dang | Tất cả reader/writer phải dùng cùng lock |
| Copy mảng atomic từng phần tử là snapshot | Copy vẫn có thể trộn nhiều thời điểm | Công bố immutable state bằng một reference |
| CAS loop có thể chạy side effect tùy ý | Retry có thể lặp side effect | Giữ hàm cập nhật thuần |
| Sharded counters cho tổng chính xác tại một instant | Sum đọc từng shard không atomic | Chỉ dùng như số liệu quan sát nếu chấp nhận |
| Atomic array tự resize | Index ngoài phạm vi gây exception | Độ dài cố định; thiết kế lại nếu cần resize |
| Atomic operation loại bỏ mọi race | Race trên state khác hoặc mutation payload vẫn còn | Phân tích toàn bộ shared state và ownership |

## 15. Bài tập tự đánh giá

### Bài 1. Hai lần tăng đồng thời

Hai thread cùng gọi incrementAndGet(1) một lần. Phần tử index 1 tăng bao nhiêu?

**Đáp án:** Tăng hai đơn vị. Mỗi thao tác increment trên cùng index là nguyên tử nên không mất lần cập nhật.

### Bài 2. Hai index

Một thread gọi set(0, 1) rồi set(1, 1). Reader đọc index 0 và index 1 giữa hai lần ghi. Reader có thể thấy (1, 0) không?

**Đáp án:** Có. Mỗi lần set riêng lẻ atomic, nhưng hai lần set không phải transaction toàn mảng.

### Bài 3. Tổng các phần tử

Một thread cộng lần lượt mọi index bằng get. Trong lúc đó các thread khác cập nhật. Tổng thu được có phải snapshot nhất quán không?

**Đáp án:** Không được bảo đảm. Các giá trị có thể được đọc tại các thời điểm khác nhau.

### Bài 4. CAS hai vị trí

Một method CAS index 0 rồi CAS index 1. Có thể gọi toàn bộ method là atomic không?

**Đáp án:** Không. Thread khác có thể quan sát trạng thái sau CAS đầu và trước CAS thứ hai. CAS chỉ nguyên tử theo từng index.

### Bài 5. AtomicReferenceArray

Một slot trỏ tới ArrayList. Hai thread cùng gọi get slot và một thread gọi add vào list. AtomicReferenceArray có bảo vệ thao tác add không?

**Đáp án:** Không. Nó bảo vệ việc đọc/thay tham chiếu ở slot; nội dung mutable của ArrayList cần cơ chế đồng bộ riêng.

### Bài 6. Snapshot nhất quán

Cần chuyển số lượng từ index A sang B và reader không được thấy trạng thái trung gian. Chọn cách nào?

**Đáp án:** Dùng một lock chung cho mọi reader/writer hoặc đóng gói toàn bộ trạng thái immutable và thay thế bằng CAS trên một AtomicReference.

### Bài 7. Mảng AtomicInteger

Một thread thay cells[0] bằng AtomicInteger mới trong khi thread khác đọc cells[0]. Thao tác thay slot có được bảo vệ bởi AtomicInteger bên trong không?

**Đáp án:** Không. AtomicInteger chỉ bảo vệ value của object được tham chiếu; slot của mảng thường cần publication/synchronization riêng nếu bị thay thế đồng thời.

## 16. Checklist thiết kế

Trước khi dùng atomic array trong production:

1. Mỗi phần tử có thực sự là một đơn vị cập nhật độc lập không?
2. Các thao tác trên cùng index có dùng get-and-update hoặc CAS thay cho get rồi set không?
3. Có invariant liên quan hai hay nhiều index không?
4. Reader có cần snapshot toàn mảng tại một thời điểm không?
5. Nếu cần atomicity toàn trạng thái, đã chọn lock chung hoặc immutable aggregate chưa?
6. Mọi reader/writer có tuân thủ cùng lock nếu dùng lock không?
7. Với AtomicReferenceArray, payload có immutable hoặc có giao thức đồng bộ riêng không?
8. Có alias nào tiếp tục mutate object sau khi công bố không?
9. CAS loop có tránh side effect có thể lặp không?
10. Có phân biệt metric tổng hợp với snapshot nghiệp vụ chính xác không?
11. Độ dài mảng có cố định và index được kiểm tra hợp lệ không?
12. Đã benchmark mức contention thực tế trước khi tối ưu chưa?

## 17. Tài liệu tham khảo

- [Java SE 25 API — AtomicIntegerArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html): thao tác nguyên tử theo index, CAS, read-modify-write và memory effects.
- [Java SE 25 API — AtomicLongArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLongArray.html): atomic array cho giá trị long.
- [Java SE 25 API — AtomicReferenceArray](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReferenceArray.html): thao tác nguyên tử trên từng tham chiếu.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): công bố và thay thế một aggregate bằng CAS.
- [Java SE 25 API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): khóa bảo vệ invariant nhiều thao tác.
- [Java SE 25 API — java.util.concurrent.atomic package summary](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/package-summary.html): semantics bộ nhớ và các lớp atomic.

**Ghi nhớ:** Atomic array bảo đảm thao tác nguyên tử và visibility ở cấp từng phần tử. Nhiều lần đọc/ghi trên các index khác nhau không tự tạo snapshot hay transaction cho toàn mảng. Khi invariant trải qua nhiều phần tử, hãy dùng một lock chung mà mọi reader/writer tuân thủ hoặc công bố một aggregate immutable qua một AtomicReference.
