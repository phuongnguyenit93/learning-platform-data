# Giới hạn của biến nguyên tử với bất biến gồm nhiều trường

## 1. Biến nguyên tử bảo vệ điều gì?

Các lớp AtomicInteger, AtomicLong, AtomicBoolean và AtomicReference cung cấp thao tác nguyên tử trên một biến nguyên tử. Nhiều luồng có thể cùng đọc, ghi hoặc cập nhật biến đó bằng các thao tác như get, set, incrementAndGet và compareAndSet mà không cần tự khóa quanh chính biến ấy.

Giới hạn quan trọng là: **mỗi thao tác nguyên tử chỉ bảo vệ trạng thái mà thao tác đó đại diện**. Hai biến nguyên tử riêng biệt không tự trở thành một giao dịch chung. Nếu quy tắc nghiệp vụ liên quan đến nhiều trường, nhiều biến hoặc nhiều object, cập nhật từng biến bằng atomic không bảo đảm toàn bộ bất biến được giữ trong mọi thời điểm quan sát.

Ví dụ, một hệ thống quản lý hai số dư tài khoản phải giữ tổng tiền không đổi và không cho phép số dư âm. Dùng hai AtomicLong giúp từng số dư được cập nhật nguyên tử, nhưng không khiến việc trừ một tài khoản và cộng tài khoản còn lại xảy ra như một thao tác duy nhất.

Trong Java hiện đại, có ba hướng thiết kế phổ biến:

- Gom các trường liên quan vào một object bất biến và thay thế toàn bộ object qua một AtomicReference.
- Dùng synchronized hoặc Lock để bảo vệ cả nhóm trường trong cùng một vùng tới hạn.
- Dùng transaction của hệ thống lưu trữ khi bất biến trải qua nhiều bản ghi hoặc tài nguyên bên ngoài.

## 2. Phân biệt atomicity, visibility và invariant

Ba khái niệm này liên quan nhưng không thay thế nhau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| Atomicity | Một thao tác có bị quan sát ở trạng thái dở dang hay không? | compareAndSet(old, next) thay một tham chiếu trong một thao tác |
| Visibility | Luồng khác có nhìn thấy thay đổi đã công bố hay không? | AtomicReference.get() thấy object được công bố bằng set()/CAS |
| Invariant | Tập hợp quy tắc trên nhiều giá trị có luôn đúng hay không? | Tổng hai số dư không đổi và từng số dư không âm |

Một thao tác atomic có thể có memory visibility tốt mà vẫn không bảo vệ invariant gồm nhiều biến. Ví dụ:

```java
AtomicLong source = new AtomicLong(100);
AtomicLong destination = new AtomicLong(50);

source.addAndGet(-10);
destination.addAndGet(10);
```

Mỗi lời gọi addAndGet là nguyên tử trên biến tương ứng. Nhưng giữa hai lời gọi, một luồng khác có thể quan sát source = 90 và destination = 50. Trạng thái tổng hợp lúc đó chưa phản ánh một lần chuyển tiền hoàn chỉnh.

Vì vậy, khi thiết kế đồng thời, hãy xác định bất biến trước, rồi chọn cơ chế đồng bộ có phạm vi bao phủ toàn bộ bất biến.

## 3. Ví dụ lỗi: hai AtomicLong không tạo thành một giao dịch

Giả sử một đối tượng quản lý chuyển tiền từ tài khoản nguồn sang tài khoản đích. Các quy tắc:

1. Số dư mỗi tài khoản không được âm.
2. Tổng số dư của hai tài khoản không đổi sau chuyển tiền.
3. Nếu tài khoản nguồn không đủ tiền thì chuyển tiền thất bại và không tài khoản nào đổi.

Một cách triển khai dễ mắc lỗi:

```java
import java.util.concurrent.atomic.AtomicLong;

public final class UnsafeTransfer {
    private final AtomicLong source = new AtomicLong(10);
    private final AtomicLong destination = new AtomicLong(20);

    public boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source.get() < amount) {
            return false;
        }

        source.addAndGet(-amount);
        destination.addAndGet(amount);
        return true;
    }
}
```

Nếu hai luồng cùng gọi transfer(7) khi số dư nguồn là 10, cả hai có thể cùng đọc được 10 ở bước kiểm tra. Sau đó cả hai đều trừ 7. Số dư nguồn trở thành -4, dù mỗi phép addAndGet riêng lẻ đều nguyên tử.

Vấn đề nằm ở chuỗi thao tác:

```text
Thread A                 Thread B
--------                 --------
đọc source = 10
                         đọc source = 10
kiểm tra đủ tiền
                         kiểm tra đủ tiền
trừ 7
                         trừ 7
cộng 7 vào đích
                         cộng 7 vào đích

Kết quả: source = -4
```

Kiểm tra điều kiện và thay đổi giá trị là hai thao tác riêng. Tính nguyên tử của từng AtomicLong không gộp chúng thành một thao tác nguyên tử.

### 3.1. Dùng CAS trên một biến vẫn chưa đủ cho hai trường

Có thể sửa bước trừ nguồn bằng vòng lặp compareAndSet để không trừ khi số dư đã thay đổi:

```java
boolean debit(long amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    while (true) {
        long current = source.get();
        if (current < amount) {
            return false;
        }
        if (source.compareAndSet(current, current - amount)) {
            return true;
        }
    }
}
```

Điều này bảo vệ số dư nguồn khỏi bị trừ vượt quá số tiền hiện có. Nhưng sau khi trừ nguồn thành công và trước khi cộng đích, một reader vẫn có thể quan sát tổng tiền bị giảm. Nếu thao tác cộng đích thất bại do exception hoặc luồng bị dừng ở một điểm không mong muốn, trạng thái có thể bị lệch lâu dài.

CAS trên source chỉ bảo vệ source. Nó không khóa destination và không tạo transaction giữa hai biến.

## 4. Bắt đầu từ bất biến nghiệp vụ

Trước khi chọn atomic hay lock, hãy viết rõ các quy tắc phải luôn đúng. Với ví dụ chuyển tiền:

\[
source \geq 0
\]

\[
destination \geq 0
\]

\[
source + destination = total
\]

Một thay đổi hợp lệ chuyển amount từ nguồn sang đích:

\[
(source, destination)
\rightarrow
(source - amount,\ destination + amount)
\]

Hai giá trị phải thay đổi như một trạng thái logic thống nhất. Người đọc trạng thái không được nhìn thấy một nửa giao dịch.

Đây là tín hiệu cho thấy đơn vị đồng bộ nên là **cặp số dư**, thay vì từng số dư độc lập.

## 5. Cách 1: gom trạng thái bất biến vào AtomicReference

AtomicReference<T> thực hiện thao tác nguyên tử trên một tham chiếu. Nếu tham chiếu trỏ đến object bất biến chứa toàn bộ trường liên quan, có thể thay thế toàn bộ trạng thái bằng một lần CAS.

Ví dụ dưới đây dùng một object Balances bất biến. Mỗi object chứa cả số dư nguồn và đích. Luồng cập nhật tạo trạng thái mới rồi dùng compareAndSet để thay thế tham chiếu nếu trạng thái cũ vẫn còn hiện hành.

```java
import java.util.concurrent.atomic.AtomicReference;

public final class AccountTransfer {
    public static final class Balances {
        private final long source;
        private final long destination;
        private final long total;

        private Balances(long source, long destination, long total) {
            if (source < 0 || destination < 0) {
                throw new IllegalArgumentException("negative balance");
            }
            if (Math.addExact(source, destination) != total) {
                throw new IllegalArgumentException("total is inconsistent");
            }
            this.source = source;
            this.destination = destination;
            this.total = total;
        }

        public long source() {
            return source;
        }

        public long destination() {
            return destination;
        }

        public long total() {
            return total;
        }
    }

    private final AtomicReference<Balances> state;

    public AccountTransfer(long initialSource, long initialDestination) {
        long total = Math.addExact(initialSource, initialDestination);
        state = new AtomicReference<>(
                new Balances(initialSource, initialDestination, total));
    }

    public boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        while (true) {
            Balances current = state.get();
            if (current.source() < amount) {
                return false;
            }

            long nextDestination = Math.addExact(
                    current.destination(), amount);
            Balances next = new Balances(
                    current.source() - amount,
                    nextDestination,
                    current.total());

            if (state.compareAndSet(current, next)) {
                return true;
            }
            // Một luồng khác đã thay state; đọc lại và tính lại.
        }
    }

    public Balances snapshot() {
        return state.get();
    }
}
```

### 5.1. Vì sao cách này giữ được bất biến?

- Balances bất biến: các trường final, không có setter và không thay đổi sau khi tạo.
- Mỗi trạng thái mới chứa cả hai số dư, không có thời điểm chỉ cập nhật một trường trong object.
- Constructor kiểm tra số dư không âm và tổng không đổi.
- compareAndSet(current, next) chỉ thay tham chiếu nếu trạng thái hiện tại vẫn đúng là object current mà luồng đã đọc.
- Nếu một luồng khác cập nhật trước, CAS thất bại; luồng hiện tại đọc trạng thái mới và tính lại.

Reader gọi snapshot() chỉ nhận một tham chiếu đến object bất biến. Vì vậy, nó đọc được một cặp số dư nhất quán thuộc cùng một phiên bản trạng thái.

### 5.2. CAS so sánh tham chiếu như thế nào?

Với AtomicReference, compareAndSet(expected, update) so sánh tham chiếu hiện tại với expected theo identity (==), không gọi equals(). Điều này phù hợp với ví dụ vì mỗi lần cập nhật tạo một object Balances mới.

Không thay object trạng thái bằng một object mutable rồi tiếp tục sửa các trường của nó sau khi công bố. Nếu làm vậy, tham chiếu có thể không đổi trong khi nội dung bên trong thay đổi, phá vỡ mô hình snapshot bất biến.

### 5.3. Reader phải đọc một snapshot duy nhất

Nên viết:

```java
AccountTransfer.Balances snapshot = accountTransfer.snapshot();
long source = snapshot.source();
long destination = snapshot.destination();
long total = snapshot.total();
```

Không gọi snapshot() riêng cho từng trường:

```java
long source = accountTransfer.snapshot().source();
long destination = accountTransfer.snapshot().destination();
```

Hai lần đọc có thể lấy hai phiên bản khác nhau nếu một giao dịch xảy ra giữa chúng. Mỗi lần AtomicReference.get() là một lần đọc nguyên tử tham chiếu, nhưng hai lần get() riêng không tạo thành một snapshot chung.

## 6. Cách 2: bảo vệ nhiều trường bằng synchronized hoặc Lock

Không phải lúc nào CAS cũng là lựa chọn tốt. Nếu invariant gồm nhiều bước nghiệp vụ hoặc nhiều cấu trúc dữ liệu, một lock chung thường dễ hiểu và dễ bảo trì hơn.

Ví dụ dùng synchronized:

```java
public final class LockedTransfer {
    private long source;
    private long destination;

    public LockedTransfer(long source, long destination) {
        if (source < 0 || destination < 0) {
            throw new IllegalArgumentException();
        }
        this.source = source;
        this.destination = destination;
    }

    public synchronized boolean transfer(long amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        if (source < amount) {
            return false;
        }

        long nextDestination = Math.addExact(destination, amount);
        source -= amount;
        destination = nextDestination;
        return true;
    }

    public synchronized long[] snapshot() {
        return new long[] { source, destination };
    }
}
```

Ở đây cả transfer và snapshot dùng cùng monitor. Một reader không thể chen vào giữa hai phép gán trong transfer, nên nó không quan sát trạng thái dở dang.

Có thể dùng ReentrantLock nếu cần timeout, interruption hoặc nhiều condition. Nguyên tắc vẫn giống nhau: tất cả đường đọc/ghi liên quan đến invariant phải lấy cùng lock.

### 6.1. AtomicReference hay Lock?

| Tiêu chí | AtomicReference với immutable state | synchronized / Lock |
| --- | --- | --- |
| Đơn vị cập nhật | Một tham chiếu chứa toàn bộ trạng thái | Toàn bộ vùng tới hạn |
| Cách phối hợp | CAS và retry khi xung đột | Luồng khác chờ lấy khóa |
| Phù hợp | Trạng thái gọn, immutable, cập nhật có thể tính lại | Nghiệp vụ nhiều bước, nhiều object hoặc cần condition |
| Chi phí khi tranh chấp | Có thể retry nhiều lần và tạo object mới | Có thể chờ khóa; ít phải tính lại toàn bộ thao tác |
| Rủi ro chính | CAS loop, ABA, function bị gọi lại | Quên nhả khóa với Lock, deadlock, vùng khóa quá rộng |
| Reader | Đọc một snapshot bằng một get() | Lấy cùng lock khi đọc snapshot |

Không có lựa chọn luôn nhanh hơn. Hãy benchmark theo workload thực tế và ưu tiên cách thể hiện invariant rõ ràng.

## 7. updateAndGet và giới hạn của hàm cập nhật

AtomicReference cung cấp updateAndGet, getAndUpdate, accumulateAndGet và getAndAccumulate. Chúng giúp viết thao tác cập nhật trạng thái theo hàm:

```java
import java.util.concurrent.atomic.AtomicReference;

// Trong AccountTransfer, state và Balances đã được khai báo như ví dụ trên.
Balances updated = state.updateAndGet(current -> {
    if (current.source() < 1) {
        return current;
    }
    long nextDestination = Math.addExact(current.destination(), 1);
    return new Balances(
            current.source() - 1,
            nextDestination,
            current.total());
});
```

Các phương thức dạng update có thể áp dụng lại function khi có tranh chấp giữa các luồng. Vì vậy, function phải **không có side effect** và có thể chạy nhiều lần:

- Không gửi email hoặc message.
- Không ghi database.
- Không tăng một bộ đếm bên ngoài.
- Không thực hiện một thao tác I/O chỉ được phép chạy một lần.
- Chỉ tính object trạng thái mới từ giá trị hiện tại.

Nếu cần từ chối cập nhật khi không đủ điều kiện, CAS loop tường minh thường dễ biểu đạt hơn vì có thể kiểm tra trước khi tạo trạng thái mới và trả kết quả thành công/thất bại.

Không đưa lời gọi dịch vụ hoặc logic chậm vào function cập nhật. Function có thể được chạy lại nhiều lần và kéo dài thời gian cạnh tranh.

## 8. Atomic từng phần tử không bảo vệ bất biến toàn mảng

Các lớp AtomicIntegerArray và AtomicReferenceArray cung cấp thao tác nguyên tử trên từng vị trí. Chúng không tự tạo transaction cho nhiều index.

Ví dụ một mảng số lượng:

```java
import java.util.concurrent.atomic.AtomicIntegerArray;

AtomicIntegerArray stock = new AtomicIntegerArray(2);
stock.set(0, 10);
stock.set(1, 20);

stock.getAndAdd(0, -3);
stock.getAndAdd(1, 3);
```

Mỗi index được cập nhật nguyên tử, nhưng reader có thể quan sát mảng ở giữa hai lần cập nhật. Nếu quy tắc nghiệp vụ yêu cầu tổng hai kho không đổi trong mọi snapshot, cần khóa chung hoặc thay cả trạng thái mảng bằng một tham chiếu đến snapshot bất biến.

Đừng nhầm “cấu trúc có các phần tử atomic” với “cấu trúc có thao tác đa phần tử atomic”.

## 9. LongAdder không thay thế atomic state cho invariant

LongAdder phù hợp cho bộ đếm thống kê có nhiều luồng cập nhật. Nó phân tán contention để tăng throughput trong một số workload, nhưng sum() trong khi có cập nhật đồng thời không phải snapshot nguyên tử của toàn bộ phép cộng.

Ví dụ phù hợp:

```java
import java.util.concurrent.atomic.LongAdder;

LongAdder requests = new LongAdder();
requests.increment();
long approximateDuringUpdates = requests.sum();
```

Ví dụ không phù hợp là dùng hai LongAdder để biểu diễn hai phần của một invariant phải được quan sát nhất quán, như số lượng đã dùng và số lượng còn lại trong quota. Reader có thể đọc hai tổng ở hai thời điểm khác nhau; việc cộng/trừ riêng cũng không tạo giao dịch.

Chọn LongAdder cho số liệu thống kê và telemetry khi chấp nhận quan sát tổng trong lúc cập nhật. Nếu cần một giá trị tuyến tính hóa cho từng thao tác hoặc phải giữ quan hệ giữa nhiều trường, chọn AtomicLong, AtomicReference với trạng thái bất biến hoặc lock phù hợp.

## 10. Bất biến vượt ra ngoài một object

AtomicReference chỉ làm nguyên tử việc thay một tham chiếu. Nếu trạng thái logic bao gồm:

- Một object trong heap và một file.
- Một bản ghi trong database và một message gửi tới broker.
- Hai service độc lập.
- Nhiều tài khoản hoặc nhiều aggregate riêng biệt.

thì thay một tham chiếu trong JVM không thể biến các thao tác bên ngoài thành transaction.

Ví dụ, không thể bảo đảm chuyển tiền giữa hai database row bằng cách cập nhật một AtomicReference trong bộ nhớ. Ứng dụng cần transaction của database, optimistic locking/version column hoặc một giao thức phân tán phù hợp với yêu cầu nhất quán.

Tương tự, nếu cập nhật object trong bộ nhớ rồi gửi message tới hệ thống khác, có thể xảy ra trường hợp trạng thái đã đổi nhưng gửi message thất bại. Cần thiết kế outbox, retry idempotent hoặc một cơ chế giao dịch phù hợp; atomic variable không giải quyết ranh giới tài nguyên.

## 11. ABA và phiên bản trạng thái

CAS thường kiểm tra giá trị hiện tại có còn bằng giá trị đã quan sát hay không. Với tham chiếu, phép so sánh là identity. Một vấn đề tổng quát được gọi là **ABA**: luồng đọc trạng thái A, luồng khác đổi A thành B rồi quay lại A, và CAS của luồng đầu có thể thành công dù đã có thay đổi trung gian.

Với object immutable mới được tạo cho mỗi lần cập nhật như ví dụ Balances, trạng thái mới có identity khác. Nếu dữ liệu quay về cùng các giá trị nhưng dùng object mới, CAS dựa trên tham chiếu cũ vẫn thất bại.

ABA vẫn có thể xuất hiện nếu ứng dụng tái sử dụng đúng object tham chiếu cũ hoặc dùng một giá trị atomic có thể đổi A → B → A. Khi việc phát hiện thay đổi trung gian quan trọng, có thể gắn version/stamp với trạng thái, dùng AtomicStampedReference hoặc thiết kế state có sequence number tăng đơn điệu.

Không phải mọi CAS loop đều cần stamped reference. Chỉ thêm version khi thuật toán phụ thuộc vào việc phân biệt hai lần xuất hiện của cùng một giá trị.

## 12. Memory visibility khi dùng AtomicReference

Các lớp atomic cung cấp hiệu ứng bộ nhớ được quy định bởi API. Việc công bố một object bất biến qua AtomicReference.set() hoặc CAS giúp luồng đọc tham chiếu bằng get() nhìn thấy trạng thái được khởi tạo trước khi công bố.

Ví dụ:

```java
import java.util.concurrent.atomic.AtomicReference;

final class Settings {
    final String endpoint;
    final int timeoutMillis;

    Settings(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Settings> current = new AtomicReference<>();

// Publisher
current.set(new Settings("https://api.example", 1_000));

// Reader
Settings settings = current.get();
if (settings != null) {
    use(settings.endpoint, settings.timeoutMillis);
}
```

Các trường final và object bất biến giúp snapshot dễ reasoning. Nếu object được sửa sau khi đưa vào AtomicReference, việc thay tham chiếu không tự bảo vệ các lần sửa mutable field tiếp theo. Khi cần thay đổi trạng thái, hãy tạo object mới rồi công bố bằng CAS hoặc bảo vệ object mutable bằng lock.

## 13. Chọn cơ chế theo phạm vi bất biến

| Phạm vi cần bảo vệ | Cơ chế thường phù hợp |
| --- | --- |
| Một số nguyên độc lập | AtomicInteger hoặc AtomicLong |
| Một cờ trạng thái | AtomicBoolean |
| Một tham chiếu đến snapshot bất biến | AtomicReference<T> |
| Một số đếm thống kê nhiều luồng | LongAdder |
| Nhiều trường trong cùng object | Một lock chung hoặc một AtomicReference đến immutable state |
| Nhiều object trong một JVM | Lock chung, immutable aggregate hoặc một coordinator có giao thức đồng bộ |
| Nhiều bản ghi trong database | Transaction hoặc cơ chế concurrency control của database |
| Nhiều service/tài nguyên độc lập | Giao thức phân tán, idempotency, outbox/saga tùy yêu cầu |

Một quy tắc hữu ích: chọn đơn vị atomic theo **đơn vị bất biến**. Nếu một quy tắc cần ba trường luôn nhất quán, hãy cập nhật và công bố ba trường như một trạng thái, hoặc khóa toàn bộ ba trường.

## 14. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Cho rằng hai AtomicInteger tạo thành một giao dịch | Mỗi biến có điểm linearization riêng | Gom trạng thái hoặc dùng lock chung |
| Kiểm tra get() rồi mới set() | Luồng khác có thể thay đổi giữa hai bước | Dùng CAS cho một biến hoặc khóa cả chuỗi thao tác |
| CAS một trường rồi cập nhật trường khác | Reader có thể thấy trạng thái nửa chừng | CAS một tham chiếu chứa toàn bộ state |
| Dùng nhiều lần get() để tạo snapshot | Các lần đọc có thể lấy phiên bản khác nhau | Đọc một immutable object qua một get() |
| Đặt side effect trong updateAndGet | Function có thể được gọi lại khi tranh chấp | Function thuần; thực hiện side effect sau commit với cơ chế phù hợp |
| Dùng LongAdder cho invariant cần snapshot chính xác | sum() không phải snapshot nguyên tử trong lúc cập nhật | Dùng AtomicReference/AtomicLong hoặc lock |
| Dùng AtomicReference chứa object mutable rồi sửa tại chỗ | Tham chiếu không đổi, các field bên trong không được bảo vệ | Dùng immutable state hoặc lock |
| Cho rằng CAS giải quyết transaction database | AtomicReference chỉ hoạt động trong phạm vi tham chiếu JVM | Dùng transaction/concurrency control của database |
| Bỏ qua ABA trong thuật toán phụ thuộc lịch sử | Giá trị có thể quay về trạng thái cũ sau thay đổi trung gian | Gắn version/stamp khi cần phân biệt |
| Tối ưu lock-free quá sớm | CAS loop có thể retry nhiều và khó kiểm chứng | Ưu tiên invariant rõ ràng, benchmark rồi mới tối ưu |

## 15. Bài tập tự kiểm tra

### Bài 1: Hai atomic variable

Một chương trình dùng hai AtomicInteger để lưu available và reserved, với invariant available + reserved = capacity. Mỗi lần chuyển một đơn vị, chương trình giảm available rồi tăng reserved. Reader có thể thấy gì?

**Đáp án:** Reader có thể quan sát giữa hai thao tác và thấy tổng nhỏ hơn capacity. Mỗi biến được cập nhật nguyên tử nhưng cặp giá trị không được thay đổi như một đơn vị.

### Bài 2: Check-then-act

Vì sao mẫu if (balance.get() >= amount) balance.addAndGet(-amount) không bảo đảm số dư không âm?

**Đáp án:** Hai luồng có thể cùng đọc số dư đủ trước khi một trong hai trừ. Dùng CAS loop trên một biến có thể bảo vệ điều kiện đó, nhưng nếu giao dịch còn cập nhật biến khác thì cần cơ chế rộng hơn.

### Bài 3: Immutable state

Một trạng thái gồm hai số dư phải giữ tổng không đổi. Cách dùng AtomicReference như thế nào?

**Đáp án:** Đóng gói cả hai số dư trong một object bất biến, tạo object mới cho giao dịch rồi compareAndSet tham chiếu từ snapshot cũ sang snapshot mới. Reader lấy tham chiếu một lần để đọc cặp giá trị nhất quán.

### Bài 4: Nhiều lần get

Vì sao không nên gọi atomicReference.get() riêng cho từng trường khi cần snapshot?

**Đáp án:** Một cập nhật có thể xảy ra giữa hai lần get, khiến các trường được đọc từ hai phiên bản khác nhau. Lấy object snapshot một lần rồi đọc mọi trường từ object đó.

### Bài 5: updateAndGet

Có nên gửi email trong lambda truyền vào updateAndGet không?

**Đáp án:** Không. Function có thể được áp dụng lại khi CAS thất bại do tranh chấp. Side effect có thể xảy ra nhiều lần. Chỉ tính state mới trong function và xử lý side effect bằng cơ chế riêng sau cập nhật thành công.

### Bài 6: LongAdder

Có nên dùng hai LongAdder cho used và remaining nếu cần invariant used + remaining = limit tại mọi snapshot không?

**Đáp án:** Không. Hai tổng có thể được quan sát ở những thời điểm khác nhau và LongAdder không cung cấp snapshot nguyên tử chung. Dùng một state bất biến trong AtomicReference hoặc lock chung.

### Bài 7: Chọn Lock hay AtomicReference

Một thao tác phải kiểm tra ba điều kiện, cập nhật bốn object mutable và ghi log trong vùng nghiệp vụ. Nên bắt đầu với CAS hay lock?

**Đáp án:** Lock chung thường dễ diễn đạt và kiểm chứng hơn. Không nên đặt log hoặc side effect vào CAS update function vì function có thể chạy lại. Nếu có transaction bên ngoài, cần dùng cơ chế transaction phù hợp.

### Bài 8: ABA

Một luồng đọc tham chiếu A. Luồng khác thay A thành B rồi đặt lại đúng object A ban đầu. Vì sao CAS có thể không phát hiện thay đổi trung gian?

**Đáp án:** CAS của AtomicReference chỉ so sánh tham chiếu hiện tại với expected theo identity. Nếu đúng object A ban đầu quay lại, phép so sánh vẫn thành công. Có thể gắn version/stamp nếu thuật toán cần phát hiện lịch sử thay đổi.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): compareAndSet, updateAndGet và memory effects.
- [Java SE 25 API — AtomicInteger](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): thao tác nguyên tử trên một số nguyên.
- [Java SE 25 API — AtomicLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): thao tác nguyên tử trên một số long.
- [Java SE 25 API — AtomicStampedReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicStampedReference.html): kết hợp tham chiếu với stamp để phát hiện một số trường hợp ABA.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm cộng dồn cho cập nhật thống kê đồng thời.
- [Java Language Specification — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): quan hệ bộ nhớ trong Java.

**Ghi nhớ:** Atomic bảo vệ thao tác trên một biến hoặc một tham chiếu. Khi invariant trải qua nhiều trường, hãy gom chúng thành một trạng thái bất biến và thay thế bằng một CAS trên AtomicReference, hoặc bảo vệ toàn bộ nhóm trường bằng một lock. Đừng nhầm nhiều thao tác atomic riêng lẻ với một transaction.
