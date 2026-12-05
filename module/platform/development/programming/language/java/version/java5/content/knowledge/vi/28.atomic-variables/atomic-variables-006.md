# Vòng lặp compare-and-set và việc tính lại khi tranh chấp

Compare-and-set (CAS) là thao tác nguyên tử kiểm tra giá trị hiện tại có còn bằng giá trị mà thread đã quan sát hay không, rồi chỉ cập nhật nếu điều kiện đó đúng. CAS là nền tảng của nhiều lớp trong `java.util.concurrent.atomic` được đưa vào Java 5 và vẫn được dùng trong Java hiện đại.

Khi nhiều thread cùng cập nhật một biến nguyên tử, một thread có thể đọc giá trị cũ rồi tính kết quả trong lúc thread khác đã cập nhật trước. CAS của thread đầu sẽ thất bại. **Điều quan trọng là phải đọc lại giá trị mới và tính lại kết quả dựa trên trạng thái mới đó**, sau đó mới thử CAS lần nữa. Lặp lại cho đến khi cập nhật thành công hoặc điều kiện nghiệp vụ cho biết không cần tiếp tục.

Bài thuộc chương **Biến nguyên tử** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào CAS retry loop, cách tránh dùng kết quả tính từ snapshot cũ, `AtomicInteger`, `AtomicReference`, trạng thái bất biến, ABA, memory consistency và giới hạn của cập nhật lock-free.

## 1. CAS là gì?

Một thao tác CAS có thể được mô tả bằng ba giá trị:

- **expected:** giá trị thread đã đọc và kỳ vọng vẫn đang là giá trị hiện tại.
- **update:** giá trị mới muốn ghi.
- **current:** giá trị thực tế tại thời điểm CAS được thực hiện.

Quy tắc:

```text
Nếu current == expected:
    ghi update
    trả về true
Ngược lại:
    không thay đổi giá trị
    trả về false
```

Với `AtomicInteger`:

```java
AtomicInteger counter = new AtomicInteger(10);

boolean changed = counter.compareAndSet(10, 11);
System.out.println(changed);       // true
System.out.println(counter.get()); // 11
```

Nếu một thread khác đã thay đổi counter thành 12 trước khi CAS được thực hiện, `compareAndSet(10, 11)` trả `false` và không ghi đè giá trị 12.

CAS giúp kết hợp kiểm tra và cập nhật thành một thao tác nguyên tử trên biến atomic. Nó không tự động làm một chuỗi thao tác trên nhiều biến trở thành nguyên tử.

## 2. Vì sao cần vòng lặp CAS?

Một lần CAS có thể thất bại vì thread khác đã cập nhật biến sau khi ta đọc nó. Nếu nghiệp vụ cần cập nhật dựa trên giá trị mới nhất, thread phải thử lại:

```text
Đọc current
    |
    v
Tính update từ current
    |
    v
compareAndSet(current, update)
    |
    +---- thành công ----> Hoàn tất
    |
    +---- thất bại ------> Đọc lại current mới
                              |
                              +----> Tính lại và thử tiếp
```

Đây là CAS retry loop. Mỗi vòng lặp phải dùng một snapshot mới được đọc từ atomic variable. Nếu tiếp tục dùng expected cũ hoặc tái sử dụng kết quả tính toán từ vòng trước, thuật toán có thể không tiến triển hoặc ghi một giá trị không còn phù hợp.

Với `AtomicInteger.compareAndSet()` và `AtomicReference.compareAndSet()`, đây là thao tác strong CAS: `false` cho biết giá trị không còn khớp với expected tại thời điểm kiểm tra. Không nên nhầm với các biến thể weak CAS có thể thất bại giả.

## 3. Quy tắc cốt lõi: thất bại thì đọc lại và tính lại

Giả sử counter đang là 5. Hai thread cùng đọc 5 và đều muốn tăng lên 6:

```text
Thread A                         Thread B
   |                                |
   | đọc 5                          | đọc 5
   | tính next = 6                  | tính next = 6
   | CAS(5, 6) thành công           |
   |                                | CAS(5, 6) thất bại
   |                                |
   |                                | đọc lại 6
   |                                | tính next = 7
   |                                | CAS(6, 7) thành công
```

Giá trị cuối là 7, tương ứng với hai lần tăng. Nếu thread B không đọc lại mà chỉ lặp `CAS(5, 6)`, lần thử sau vẫn thất bại vì counter đã là 6.

Đừng chỉ cập nhật biến expected sau thất bại mà quên tính lại candidate. Giá trị mới thường làm thay đổi kết quả cần ghi.

## 4. Ví dụ CAS loop với AtomicInteger

Ví dụ sau tăng counter nhưng không cho phép vượt `Integer.MAX_VALUE`:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class SaturatingCounter {
    public static int increment(AtomicInteger counter) {
        for (;;) {
            int current = counter.get();

            if (current == Integer.MAX_VALUE) {
                return current;
            }

            int next = current + 1;

            if (counter.compareAndSet(current, next)) {
                return next;
            }

            // CAS thất bại: đọc current và tính next mới ở vòng kế tiếp.
        }
    }
}
```

Mỗi vòng lặp:

1. Đọc giá trị hiện tại bằng `get()`.
2. Kiểm tra điều kiện dừng.
3. Tính giá trị mới từ snapshot vừa đọc.
4. Thử CAS với đúng snapshot đó.
5. Nếu thất bại, bỏ candidate cũ và bắt đầu lại.

Nếu chỉ cần tăng một đơn vị thông thường, hãy dùng `incrementAndGet()` hoặc `getAndIncrement()` thay vì tự viết CAS loop. Tự viết loop có ích khi cần điều kiện nghiệp vụ, kiểm tra giới hạn hoặc phép biến đổi không có sẵn trong API.

## 5. Không tái sử dụng candidate tính từ trạng thái cũ

Đoạn code sai:

```java
int current = counter.get();
int next = calculateNext(current);

while (!counter.compareAndSet(current, next)) {
    // Sai: current và next không được tính lại.
}
```

Nếu CAS thất bại vì thread khác thay đổi counter, vòng lặp vẫn thử cùng cặp expected/update. Khi giá trị hiện tại không còn bằng `current`, các lần thử tiếp tục thất bại.

Một biến thể cũng sai là chỉ cập nhật expected nhưng giữ candidate cũ:

```java
int current = counter.get();
int next = calculateNext(current);

while (!counter.compareAndSet(current, next)) {
    current = counter.get();
    // Sai: next vẫn dựa trên current cũ.
}
```

Mẫu đúng:

```java
for (;;) {
    int current = counter.get();
    int next = calculateNext(current);

    if (counter.compareAndSet(current, next)) {
        break;
    }
}
```

Mọi dữ liệu đầu vào phụ thuộc trạng thái atomic phải được tính lại sau khi CAS thất bại. Những tham số nghiệp vụ độc lập với trạng thái, chẳng hạn `delta` của một yêu cầu tăng, có thể giữ nguyên giữa các lần thử.

## 6. AtomicReference và cập nhật một trạng thái gồm nhiều trường

Atomic primitive phù hợp với một giá trị đơn. Nếu nhiều trường phải thay đổi nhất quán cùng nhau, có thể gom chúng vào một object bất biến và lưu object đó bằng `AtomicReference`.

Ví dụ trạng thái kho hàng:

```java
import java.util.concurrent.atomic.AtomicReference;

final class InventoryState {
    final int available;
    final long version;

    InventoryState(int available, long version) {
        this.available = available;
        this.version = version;
    }
}

final class Inventory {
    private final AtomicReference<InventoryState> state =
        new AtomicReference<>(new InventoryState(100, 0));

    public boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity phải > 0");
        }

        for (;;) {
            InventoryState current = state.get();

            if (current.available < quantity) {
                return false;
            }

            InventoryState next = new InventoryState(
                current.available - quantity,
                current.version + 1
            );

            if (state.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    public InventoryState snapshot() {
        return state.get();
    }
}
```

`available` và `version` được thay thế cùng nhau bằng một CAS trên tham chiếu trạng thái. Nếu hai thread cùng đặt chỗ dựa trên một snapshot, chỉ một thread có thể thay thế đúng object snapshot đó. Thread còn lại phải đọc trạng thái mới và tính lại số lượng còn lại.

Các trường của `InventoryState` là `final`, nên snapshot không bị sửa sau khi công bố. Nếu object được đưa vào `AtomicReference` vẫn mutable, CAS chỉ bảo vệ việc thay thế tham chiếu; nó không tự đồng bộ các lần sửa field bên trong object.

## 7. AtomicReference.compareAndSet so sánh object như thế nào?

Với `AtomicInteger`, CAS so sánh giá trị số nguyên. Với `AtomicReference`, `compareAndSet(expected, update)` kiểm tra **identity của tham chiếu**, tương đương phép so sánh tham chiếu, không gọi `equals()` để so sánh nội dung object.

Ví dụ:

```java
AtomicReference<String> ref =
    new AtomicReference<>(new String("ready"));

String expected = new String("ready");
boolean changed = ref.compareAndSet(
    expected,
    new String("running")
);
```

Trong ví dụ này, `expected` có nội dung bằng object đang lưu theo `equals()`, nhưng là một object khác. CAS thất bại vì hai tham chiếu không cùng identity.

Trong CAS loop với `AtomicReference`, hãy dùng chính object vừa nhận từ `get()` làm expected:

```java
State current = stateRef.get();
State next = transform(current);
boolean changed = stateRef.compareAndSet(current, next);
```

Không tạo một object expected mới có nội dung giống snapshot rồi dùng object đó để CAS.

## 8. Dùng updateAndGet và các phép cập nhật hàm

Các lớp atomic cung cấp các API cập nhật dựa trên hàm, ví dụ:

- `updateAndGet(function)`: trả giá trị mới sau cập nhật.
- `getAndUpdate(function)`: trả giá trị trước cập nhật.
- `accumulateAndGet(value, function)`: kết hợp giá trị hiện tại với tham số rồi trả kết quả mới.
- `getAndAccumulate(value, function)`: trả giá trị cũ trước khi cập nhật.

Ví dụ:

```java
AtomicInteger counter = new AtomicInteger(10);

int updated = counter.updateAndGet(
    current -> current == Integer.MAX_VALUE
        ? current
        : current + 1
);
```

Các API này thường tự triển khai CAS retry loop bên trong. Hàm cập nhật có thể được gọi nhiều lần nếu có tranh chấp. Vì vậy, hàm phải **side-effect-free**: cùng một input phải tính kết quả mà không gây tác động bên ngoài.

Không đặt các hành động sau trong hàm cập nhật:

- Gửi email hoặc HTTP request.
- Ghi database hoặc file.
- Tăng một counter khác để ghi nhận “đã xử lý”.
- Ghi log với giả định mỗi yêu cầu chỉ chạy đúng một lần.
- Thay đổi object mutable bên ngoài.

Ví dụ không an toàn:

```java
counter.updateAndGet(current -> {
    sendNotification(); // Có thể chạy nhiều lần khi CAS retry.
    return current + 1;
});
```

Nếu cần phát sự kiện sau khi cập nhật thành công, hãy thực hiện sau khi CAS thành công. Tuy nhiên, cập nhật atomic và gửi sự kiện bên ngoài vẫn không phải một giao dịch nguyên tử; process có thể dừng giữa hai bước. Với yêu cầu không mất sự kiện, cần cơ chế bền vững như transactional outbox hoặc giao thức lưu trạng thái phù hợp.

## 9. Tính lại điều gì và giữ nguyên điều gì sau CAS thất bại?

Không phải mọi dữ liệu đều cần tính lại. Phân biệt:

| Dữ liệu | Xử lý sau CAS thất bại |
| --- | --- |
| Snapshot atomic vừa đọc | Đọc lại |
| Candidate được tính từ snapshot | Tính lại |
| Điều kiện phụ thuộc trạng thái hiện tại | Kiểm tra lại |
| Tham số yêu cầu độc lập như `quantity` hoặc `delta` | Giữ nguyên |
| Side effect bên ngoài | Không thực hiện trong vòng retry |
| Dữ liệu mutable bên ngoài không được đồng bộ | Không dùng như snapshot đáng tin cậy |

Ví dụ, khi đặt chỗ kho, `quantity` là đầu vào của yêu cầu nên giữ nguyên; `available` phải đọc lại; điều kiện `available >= quantity` phải kiểm tra lại; trạng thái mới phải được tạo từ snapshot mới.

Đây là cách tránh việc một lần retry vô tình áp dụng cùng một candidate lên một trạng thái khác với trạng thái mà candidate đó được tính ra.

## 10. ABA problem

CAS có thể chỉ thấy giá trị hiện tại quay lại đúng bằng expected mà không biết giá trị đã thay đổi qua trạng thái trung gian:

```text
Thread A đọc: A

Thread B: A → B → A

Thread A CAS(expected=A, update=C)
         |
         +-- thành công vì giá trị hiện tại lại là A
```

Đây là ABA problem. Với một counter đơn giản, việc giá trị quay về A có thể không quan trọng. Nhưng với cấu trúc dữ liệu hoặc trạng thái mà lịch sử chuyển đổi có ý nghĩa, CAS có thể thành công dù trạng thái đã trải qua thay đổi trung gian.

Một cách xử lý là gắn version/stamp với tham chiếu, ví dụ `AtomicStampedReference`:

```java
AtomicStampedReference<Node> head =
    new AtomicStampedReference<>(initialNode, 0);

int[] stampHolder = new int[1];
Node observed = head.get(stampHolder);
int observedStamp = stampHolder[0];

Node replacement = createReplacement(observed);

boolean changed = head.compareAndSet(
    observed,
    replacement,
    observedStamp,
    observedStamp + 1
);
```

CAS chỉ thành công khi cả tham chiếu và stamp còn khớp. Nếu có chuyển đổi trung gian làm stamp thay đổi, thread cũ sẽ phát hiện và phải đọc lại.

Stamp dạng `int` có thể quay vòng sau số lần tăng rất lớn. Nếu bài toán cần bảo đảm chặt chẽ trong thời gian dài, hãy đánh giá giới hạn version và giao thức vòng đời object. Không cần dùng stamped reference cho mọi CAS; chỉ dùng khi ABA có thể làm sai tính đúng đắn của thuật toán.

## 11. Memory consistency và công bố trạng thái

Các lớp atomic cung cấp memory effects tương tự thao tác volatile cho các phương thức đọc/ghi tương ứng. Với CAS thành công, cập nhật atomic được công bố theo Java Memory Model; thread khác đọc trạng thái qua atomic variable có thể quan sát các hành động đã xảy ra trước khi trạng thái được công bố theo quan hệ happens-before phù hợp.

Ví dụ:

```java
final class Config {
    final String endpoint;
    final int timeoutMillis;

    Config(String endpoint, int timeoutMillis) {
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

AtomicReference<Config> current =
    new AtomicReference<>();

Config next = new Config("https://api.example", 2_000);
current.set(next);
```

Thread đọc `current.get()` nhận được tham chiếu đã được công bố an toàn qua atomic variable. Các field `final` còn giúp trạng thái cấu hình dễ sử dụng như snapshot bất biến.

Atomic reference không tự bảo vệ các field mutable được thay đổi sau khi object đã được publish. Muốn chia sẻ trạng thái an toàn, ưu tiên object immutable hoặc dùng đồng bộ bổ sung cho phần mutable.

## 12. CAS loop có bảo đảm tiến triển gì?

CAS loop thường không khóa một thread khác bằng monitor trong lúc thử cập nhật. Khi một lần CAS thất bại do cạnh tranh, điều đó cho thấy giá trị đã thay đổi kể từ lần đọc; một cập nhật khác đã tiến triển.

Với thuật toán CAS loop đơn giản, nếu mỗi lần CAS thành công tương ứng với một operation hoàn tất và phần tính toán trong loop có thời gian hữu hạn, hệ thống thường có tính chất **lock-free progress**: trong cạnh tranh, ít nhất một operation có thể tiếp tục hoàn tất.

Điều đó không đồng nghĩa từng thread đều chắc chắn hoàn tất trong số lần thử hữu hạn:

- Một thread có thể liên tục thua CAS trước thread khác.
- Số lần retry của một operation không có giới hạn cố định.
- Thuật toán không phải wait-free chỉ vì nó dùng CAS.
- Nếu đặt I/O, blocking call hoặc công việc không giới hạn bên trong loop, không thể suy luận tiến triển từ CAS riêng lẻ.

Nếu cần giới hạn thời gian chờ cho từng caller, cần timeout hoặc một cơ chế đồng bộ có hợp đồng phù hợp; CAS không tự cung cấp deadline.

## 13. Tranh chấp cao và chiến lược giảm retry

Khi nhiều thread liên tục cập nhật cùng một atomic variable, CAS thất bại nhiều lần có thể làm tăng CPU và giảm throughput.

Một số hướng xử lý:

1. **Giảm vùng chia sẻ:** chia trạng thái thành các phần độc lập nếu nghiệp vụ cho phép.
2. **Dùng API chuyên dụng:** dùng `LongAdder` cho bộ đếm thống kê có nhiều writer khi không cần snapshot tổng chính xác tại mọi thời điểm.
3. **Backoff:** sau nhiều lần thất bại, chờ ngắn hoặc giãn nhịp thử lại để giảm tranh chấp.
4. **Dùng lock:** khi contention cao hoặc phép cập nhật phức tạp, lock có thể dễ kiểm soát và hiệu quả hơn.
5. **Đo trước khi tối ưu:** theo dõi retry rate, CPU, throughput và tail latency trên workload thực tế.

`Thread.onSpinWait()` trên JDK hiện đại có thể được dùng như một gợi ý cho CPU trong vòng spin ngắn:

```java
if (!atomic.compareAndSet(current, next)) {
    Thread.onSpinWait();
}
```

Đây chỉ là hint; nó không nhường quyền theo một thời gian xác định, không bảo đảm fairness và không thay thế backoff. Không nên thêm spin hint hoặc delay tùy tiện nếu chưa đo được vấn đề.

## 14. Khi nào dùng atomic, LongAdder hoặc lock?

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Tăng/giảm một counter đơn giản | `AtomicInteger` hoặc `AtomicLong` |
| Cập nhật có điều kiện dựa trên một biến | CAS loop hoặc `updateAndGet()` |
| Thay thế một snapshot bất biến gồm nhiều field | `AtomicReference<State>` |
| Counter thống kê có nhiều writer, đọc tổng không cần chính xác tức thời | `LongAdder` |
| Nhiều biến phải thay đổi như một invariant và logic phức tạp | `Lock` hoặc `synchronized` |
| Cần fairness, interruptible wait hoặc condition queue | Lock phù hợp như `ReentrantLock` |

`LongAdder.sum()` không phải snapshot tuyến tính hóa như đọc một `AtomicLong`; trong khi có cập nhật đồng thời, tổng có thể phản ánh trạng thái đang thay đổi. Vì vậy, `LongAdder` phù hợp cho thống kê, không phù hợp để quyết định một invariant cần giá trị chính xác tại một thời điểm.

`AtomicReference` có thể gom nhiều field vào một object để thay thế nguyên tử, nhưng không nên biến mọi domain object thành một CAS loop lớn nếu lock đơn giản hơn và dễ chứng minh đúng đắn hơn.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Retry cùng expected sau khi CAS thất bại | CAS tiếp tục thất bại vì trạng thái đã đổi | Đọc lại atomic variable |
| Đọc lại expected nhưng giữ candidate cũ | Candidate không còn phù hợp với trạng thái mới | Tính lại candidate trong mỗi vòng |
| Đặt side effect trong `updateAndGet()` | Side effect có thể chạy nhiều lần | Giữ hàm thuần; thực hiện side effect sau commit theo giao thức phù hợp |
| Dùng `equals()` để chuẩn bị expected cho `AtomicReference` | CAS so sánh identity tham chiếu | Dùng đúng object lấy từ `get()` |
| Cập nhật nhiều atomic riêng rẽ rồi coi là một giao dịch | Thread khác có thể quan sát trạng thái trung gian | Gom trạng thái bất biến vào một `AtomicReference` hoặc dùng lock |
| Bỏ qua ABA | CAS có thể thành công dù trạng thái đã đổi qua bước trung gian | Dùng stamp/version khi lịch sử chuyển đổi quan trọng |
| Cho rằng CAS bảo đảm mọi thread đều hoàn tất | Một thread có thể retry rất lâu | Đánh giá starvation, timeout hoặc dùng lock |
| Dùng `LongAdder` cho invariant cần tổng chính xác tức thời | `sum()` không phải snapshot nguyên tử dưới cập nhật đồng thời | Dùng atomic hoặc lock phù hợp |
| Thực hiện I/O trong CAS loop | Retry có thể lặp I/O và giữ CPU trong thời gian dài | Tách tính toán thuần khỏi side effect |

## 16. Bài thực hành

### Bài 1: Tính lại sau CAS thất bại

Counter bắt đầu bằng 8. Thread A và B cùng đọc 8 và cùng tính 9. A CAS thành công trước.

**Câu hỏi:** B cần làm gì sau khi CAS thất bại?

**Đáp án:** Đọc lại counter (lúc này là 9), tính candidate mới là 10 rồi thử `compareAndSet(9, 10)`.

### Bài 2: Candidate cũ

```java
int current = value.get();
int next = current * 2;

while (!value.compareAndSet(current, next)) {
    current = value.get();
}
```

**Câu hỏi:** Vì sao code chưa đúng?

**Đáp án:** `next` không được tính lại sau khi `current` đổi. Cần tính `next` bên trong vòng lặp từ snapshot vừa đọc.

### Bài 3: Cập nhật trạng thái kho

Một kho có `available` và `version`. Hai field phải thay đổi cùng nhau khi đặt hàng.

**Gợi ý:** Dùng `AtomicReference<InventoryState>` với state immutable. Mỗi lần CAS thất bại, đọc state mới, kiểm tra lại số lượng còn và tạo state mới.

### Bài 4: Hàm cập nhật có side effect

Một `updateAndGet()` gửi HTTP request rồi tăng counter.

**Câu hỏi:** Điều gì có thể xảy ra khi contention làm CAS retry?

**Đáp án:** Hàm có thể được gọi nhiều lần, dẫn đến gửi nhiều HTTP request dù chỉ có một cập nhật atomic thành công. Tách HTTP request khỏi hàm cập nhật thuần.

### Bài 5: Phát hiện ABA

Một thread đọc tham chiếu A. Thread khác thay A thành B rồi đặt lại đúng tham chiếu A. CAS của thread đầu thành công.

**Câu hỏi:** Vì sao điều này có thể nguy hiểm?

**Đáp án:** CAS chỉ thấy identity hiện tại bằng expected, không thấy lịch sử chuyển đổi. Nếu lịch sử có ý nghĩa, dùng version/stamp như `AtomicStampedReference`.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Mỗi vòng CAS phải đọc trạng thái hiện tại, tính candidate từ trạng thái đó rồi mới thử CAS.
2. Khi CAS thất bại, đọc lại và tính lại mọi giá trị phụ thuộc snapshot; giữ nguyên các tham số yêu cầu độc lập.
3. Dùng `incrementAndGet()`, `addAndGet()` hoặc `updateAndGet()` nếu API chuẩn đã diễn đạt đúng phép cập nhật.
4. Hàm truyền cho `updateAndGet()` và các API tương tự phải side-effect-free vì có thể được gọi lại.
5. Với nhiều field cần nhất quán, gom chúng vào object immutable và thay thế qua `AtomicReference`.
6. Nhớ `AtomicReference.compareAndSet()` so sánh identity của tham chiếu, không so sánh `equals()`.
7. Dùng `AtomicStampedReference` hoặc version protocol khi ABA có thể làm sai tính đúng đắn.
8. Không đặt I/O, blocking operation hoặc callback không kiểm soát trong CAS retry loop.
9. Hiểu CAS loop có thể lock-free ở cấp hệ thống nhưng không bảo đảm wait-free cho từng thread.
10. Khi contention cao hoặc invariant phức tạp, so sánh atomic với `LongAdder`, lock và các cách phân vùng trạng thái bằng số liệu thực tế.

CAS loop không phải là việc thử ghi đi thử ghi lại cùng một giá trị. Đó là một quy trình **đọc trạng thái mới, tính lại quyết định và chỉ commit khi snapshot vẫn còn đúng**. Giữ đúng quy tắc này giúp cập nhật atomic an toàn khi nhiều thread cùng cạnh tranh trên một trạng thái chia sẻ.
