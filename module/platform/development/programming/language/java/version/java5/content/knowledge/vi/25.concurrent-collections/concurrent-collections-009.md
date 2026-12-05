# `CopyOnWriteArraySet` và trường hợp tập ít thay đổi

`CopyOnWriteArraySet<E>` là một triển khai `Set` an toàn cho nhiều luồng, phù hợp khi **số lần đọc và duyệt tập hợp nhiều hơn rất nhiều so với số lần thêm hoặc xóa**. Cấu trúc này dựa trên nguyên tắc copy-on-write: thao tác thay đổi tạo một bản mảng mới, còn các luồng đọc và iterator tiếp tục sử dụng snapshot ổn định.

Đặc tính đó giúp duyệt tập hợp mà không cần khóa bên ngoài và không bị ảnh hưởng bởi thay đổi cấu trúc diễn ra đồng thời. Đổi lại, mỗi lần ghi có chi phí tìm kiếm và sao chép mảng, nên lớp này phù hợp nhất với tập nhỏ, ít thay đổi như danh sách listener, subscriber hoặc thành phần đăng ký nhận sự kiện.

Bài thuộc chương **Collection đồng thời** của module `JAVA_VERSION_JAVA5`. `CopyOnWriteArraySet` được đưa vào Java 5 và vẫn có giá trị trong Java hiện đại khi workload thiên về đọc. Nội dung tập trung vào snapshot iteration, chi phí cập nhật, bảo đảm đồng thời và cách chọn cấu trúc thay thế khi tập lớn hoặc ghi thường xuyên.

## 1. `CopyOnWriteArraySet` giải quyết vấn đề gì?

Một `HashSet` thông thường không hỗ trợ nhiều luồng cùng đọc/ghi nếu không có đồng bộ phù hợp. Nếu dùng khóa chung, luồng duyệt có thể phải giữ khóa trong suốt vòng lặp, làm chậm luồng thêm hoặc xóa phần tử.

`CopyOnWriteArraySet` chọn cách tổ chức khác:

1. Các thao tác đọc quan sát một mảng backing hiện tại.
2. Iterator giữ snapshot của mảng tại thời điểm iterator được tạo.
3. Khi thêm hoặc xóa, thao tác ghi tạo mảng mới chứa trạng thái cập nhật.
4. Các iterator đã tồn tại tiếp tục duyệt snapshot cũ; iterator mới quan sát snapshot mới.

Nhờ vậy, việc duyệt không cần khóa và không ném `ConcurrentModificationException` do cập nhật đồng thời. Đổi lại, cập nhật có chi phí cao hơn so với các set thông thường.

## 2. Tạo và sử dụng cơ bản

Tạo tập rỗng:

```java
import java.util.Set;
import java.util.concurrent.CopyOnWriteArraySet;

Set<String> features = new CopyOnWriteArraySet<>();

features.add("search");
features.add("report");
features.add("export");

System.out.println(features.contains("report")); // true
System.out.println(features.size());              // 3
```

Có thể tạo từ collection ban đầu:

```java
List<String> initial = List.of("search", "report", "search");
CopyOnWriteArraySet<String> features =
    new CopyOnWriteArraySet<>(initial);
```

`Set` loại bỏ phần tử trùng nhau theo quy tắc `equals`. Nếu collection đầu vào chứa nhiều phần tử bằng nhau, tập kết quả chỉ giữ một phần tử cho mỗi giá trị theo equality.

Các thao tác quen thuộc:

| Phương thức | Ý nghĩa |
| --- | --- |
| `add(e)` | Thêm nếu chưa có phần tử bằng `e`; trả `true` nếu tập thay đổi |
| `remove(o)` | Xóa phần tử bằng `o` nếu có |
| `contains(o)` | Kiểm tra phần tử có tồn tại |
| `size()` | Trả số phần tử hiện tại |
| `isEmpty()` | Kiểm tra tập rỗng |
| `clear()` | Xóa toàn bộ phần tử |
| `iterator()` | Trả iterator snapshot |
| `addAll(c)` | Thêm các phần tử chưa có từ collection |

API có hình dạng của `Set` thông thường; điểm khác biệt quan trọng nằm ở chi phí cập nhật và semantics của iterator.

## 3. Copy-on-write: đọc snapshot, ghi tạo mảng mới

Giả sử tập hiện tại chứa:

```text
Snapshot A: [listener-1, listener-2, listener-3]
```

Một luồng đang duyệt snapshot A. Trong lúc đó, luồng khác thêm `listener-4`. Thao tác ghi tạo trạng thái mới:

```text
Iterator cũ --------> Snapshot A
                       [listener-1, listener-2, listener-3]

Set hiện tại --------> Snapshot B
                       [listener-1, listener-2, listener-3, listener-4]
```

Iterator cũ tiếp tục thấy ba phần tử ban đầu. Một iterator được tạo sau thao tác thêm sẽ thấy bốn phần tử. Việc ghi không sửa mảng mà iterator cũ đang đọc.

Đây là lý do iterator an toàn khi có cập nhật đồng thời. Tuy nhiên, snapshot chỉ ổn định về **các tham chiếu và cấu trúc tập hợp**; nó không đóng băng trạng thái mutable bên trong từng object.

## 4. Iterator là snapshot tại thời điểm tạo

Ví dụ:

```java
CopyOnWriteArraySet<String> roles =
    new CopyOnWriteArraySet<>();

roles.add("reader");
roles.add("operator");

Iterator<String> iterator = roles.iterator();

roles.add("admin");
roles.remove("reader");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Iterator trên vẫn duyệt `reader` và `operator` vì snapshot được tạo trước khi thêm `admin` và xóa `reader`. Iterator mới được tạo sau các thao tác đó sẽ thấy `operator` và `admin`.

Các điểm cần nhớ:

- Iterator không phản ánh cập nhật sau thời điểm tạo.
- Iterator không ném `ConcurrentModificationException` do thay đổi cấu trúc đồng thời.
- `Iterator.remove()` không được hỗ trợ và ném `UnsupportedOperationException`.
- Muốn xóa phần tử, gọi `set.remove(element)` trên tập hiện tại.

Snapshot iteration rất hữu ích khi cần duyệt danh sách listener trong lúc listener có thể đăng ký hoặc hủy đăng ký. Nhưng cần chấp nhận rằng thay đổi trong lúc duyệt chỉ có hiệu lực với các lần duyệt tiếp theo.

## 5. Vì sao phù hợp với tập nhỏ và ít ghi?

`CopyOnWriteArraySet` dùng mảng làm nền tảng, do đó các thao tác tìm kiếm và cập nhật có chi phí tuyến tính theo số phần tử:

| Thao tác | Đặc điểm chi phí thường gặp |
| --- | --- |
| `contains(e)` | Tìm tuyến tính, khoảng `O(n)` |
| `add(e)` | Tìm phần tử trùng và tạo mảng mới khi thêm, khoảng `O(n)` |
| `remove(e)` | Tìm phần tử và tạo mảng mới khi xóa, khoảng `O(n)` |
| Duyệt iterator | Duyệt snapshot, khoảng `O(n)`; không cần khóa bên ngoài |
| `size()` | Đọc kích thước snapshot hiện tại |

Khi tập nhỏ và đọc nhiều, việc đọc snapshot rẻ và không phải tranh chấp khóa với writer. Khi ghi thường xuyên, mỗi lần thêm/xóa có thể phải cấp phát và sao chép một mảng mới, tạo allocation pressure và tăng công việc cho garbage collector.

Không nên chọn lớp này cho tập có hàng trăm nghìn phần tử và cập nhật liên tục chỉ vì nó thread-safe. Hãy đánh giá kích thước thực tế, tỷ lệ đọc/ghi và chi phí bộ nhớ.

## 6. Ví dụ thực tế: registry listener

Một event dispatcher thường có nhiều lần phát sự kiện nhưng listener chỉ thay đổi khi module khởi động, dừng hoặc đăng ký thêm handler. Đây là workload phù hợp:

```java
import java.util.Objects;
import java.util.Set;
import java.util.concurrent.CopyOnWriteArraySet;

interface EventListener {
    void onEvent(String event);
}

final class EventRegistry {
    private final Set<EventListener> listeners =
        new CopyOnWriteArraySet<>();

    public boolean subscribe(EventListener listener) {
        return listeners.add(Objects.requireNonNull(listener));
    }

    public boolean unsubscribe(EventListener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
```

Ưu điểm:

- Nhiều luồng có thể gọi `publish` đồng thời mà không cần khóa registry trong lúc duyệt.
- Listener có thể đăng ký hoặc hủy đăng ký trong khi một lượt publish đang diễn ra.
- Một listener không bị gọi hai lần trong cùng snapshot chỉ vì nó được đăng ký trùng theo `equals`.
- Thao tác duyệt không giữ khóa của set trong lúc gọi callback.

Vì iterator là snapshot, listener bị hủy đăng ký sau khi `publish` đã tạo iterator vẫn có thể nhận sự kiện của lượt publish hiện tại. Listener mới đăng ký giữa lượt publish sẽ chỉ được thấy ở snapshot sau.

Nếu hợp đồng yêu cầu “sau khi unsubscribe trả về thì tuyệt đối không có callback nào bắt đầu nữa”, snapshot iteration đơn thuần không đáp ứng yêu cầu đó. Cần thêm cơ chế đồng bộ vòng đời listener, ví dụ trạng thái active kết hợp giao thức khóa phù hợp, hoặc một dispatcher quản lý việc đăng ký và phát sự kiện trong cùng ranh giới đồng bộ.

## 7. Tính duy nhất dựa trên `equals` và `hashCode`

`CopyOnWriteArraySet` tuân theo hợp đồng `Set`: hai phần tử được xem là trùng nếu chúng bằng nhau theo `equals`. Nó không bảo đảm duy nhất theo identity của object.

Ví dụ:

```java
Set<String> names = new CopyOnWriteArraySet<>();

System.out.println(names.add(new String("worker"))); // true
System.out.println(names.add(new String("worker"))); // false
System.out.println(names.size());                    // 1
```

Hai object `String` khác nhau về identity nhưng bằng nhau theo `equals`, nên phần tử thứ hai không được thêm.

Điều này quan trọng với listener hoặc plugin:

- Nếu hai instance có cùng logic `equals`, set chỉ giữ một instance.
- Nếu nghiệp vụ muốn đăng ký nhiều instance bằng nhau, dùng `CopyOnWriteArrayList` hoặc một khóa định danh riêng.
- Không thay đổi các trường tham gia `equals`/`hashCode` trong khi object đang ở trong set; việc đó có thể làm hành vi tìm kiếm và loại bỏ trở nên khó dự đoán.

## 8. Thao tác đơn lẻ thread-safe, chuỗi thao tác chưa chắc nguyên tử

Các method của `CopyOnWriteArraySet` an toàn cho nhiều luồng. Nhưng ghép nhiều method thành một chuỗi không tự tạo thành một giao dịch nguyên tử.

Ví dụ không cần thiết:

```java
if (!listeners.contains(listener)) {
    listeners.add(listener);
}
```

Một luồng khác có thể thêm listener sau lần `contains` và trước lần `add`. Cách đơn giản hơn là dùng kết quả của chính thao tác thêm:

```java
boolean added = listeners.add(listener);
if (added) {
    recordSubscription();
}
```

`add` tự bảo đảm tập không nhận thêm một phần tử bằng phần tử đã tồn tại và trả về kết quả thay đổi.

Tương tự, không nên giả định chuỗi `if (set.size() < limit) set.add(value)` bảo đảm giới hạn. Hai luồng có thể cùng đọc một size rồi cùng thêm. Nếu giới hạn kích thước là bất biến nghiệp vụ, cần một cơ chế đồng bộ hoặc admission control riêng bao trùm cả kiểm tra và cập nhật.

## 9. Memory consistency và trạng thái của phần tử

`CopyOnWriteArraySet` có memory consistency effect theo hợp đồng concurrent collection: **các hành động của một luồng trước khi đặt một object vào set happen-before các hành động của luồng khác sau khi truy cập hoặc lấy object đó khỏi set**.

Ví dụ:

```java
final class Configuration {
    final String endpoint;
    int retryLimit;

    Configuration(String endpoint, int retryLimit) {
        this.endpoint = endpoint;
        this.retryLimit = retryLimit;
    }
}

CopyOnWriteArraySet<Configuration> configurations =
    new CopyOnWriteArraySet<>();

Configuration config = new Configuration("https://service", 3);
configurations.add(config);
```

Luồng khác lấy phần tử từ set có thể quan sát các hành động khởi tạo đã xảy ra trước khi thêm object vào set theo quan hệ happens-before.

Tuy nhiên, set không bảo vệ các thay đổi sau khi object được thêm:

```java
config.retryLimit = 5; // Không tự động thread-safe chỉ vì config nằm trong set.
```

Nếu nhiều luồng cùng đọc/ghi trường mutable này, cần dùng object immutable, field volatile/atomic phù hợp hoặc khóa bảo vệ trạng thái. Snapshot của set chỉ bảo vệ cấu trúc tập hợp, không biến các phần tử thành immutable.

## 10. So sánh với các concurrent set khác

Không có một set đồng thời phù hợp cho mọi workload:

| Lựa chọn | Điểm mạnh | Hạn chế/đặc điểm |
| --- | --- | --- |
| `CopyOnWriteArraySet` | Snapshot iterator, duyệt không cần khóa ngoài, giữ thứ tự thêm | Tập nên nhỏ và ít ghi; cập nhật sao chép mảng |
| `ConcurrentHashMap.newKeySet()` | Phù hợp tập lớn và cập nhật thường xuyên; thao tác concurrent có khả năng mở rộng | Không bảo đảm thứ tự; iterator weakly consistent, không phải snapshot |
| `ConcurrentSkipListSet` | Set có thứ tự sắp xếp và các thao tác điều hướng | Chi phí thao tác thường khoảng `O(log n)`; iterator weakly consistent |
| `Collections.synchronizedSet(...)` | Wrapper đồng bộ hóa các method trên một monitor | Khi duyệt phải đồng bộ thủ công trên chính wrapper |

Ví dụ tạo key set từ `ConcurrentHashMap`:

```java
Set<String> activeIds = ConcurrentHashMap.newKeySet();
```

Ví dụ set có thứ tự:

```java
NavigableSet<String> sortedIds = new ConcurrentSkipListSet<>();
```

Nếu chọn wrapper đồng bộ:

```java
Set<String> synchronizedSet =
    Collections.synchronizedSet(new HashSet<>());

synchronized (synchronizedSet) {
    for (String value : synchronizedSet) {
        process(value);
    }
}
```

Với wrapper đồng bộ, khối synchronized khi duyệt phải dùng đúng object wrapper. `CopyOnWriteArraySet` không yêu cầu kiểu khóa ngoài này khi duyệt.

## 11. Khi nào nên dùng `CopyOnWriteArraySet`?

Phù hợp khi phần lớn các điều kiện sau đúng:

- Tập hợp có số phần tử nhỏ hoặc vừa.
- Đọc, kiểm tra membership và duyệt xảy ra thường xuyên.
- Thêm/xóa hiếm hơn nhiều so với đọc.
- Luồng đọc cần snapshot ổn định trong suốt một lượt duyệt.
- Không muốn giữ khóa trong lúc gọi callback hoặc xử lý phần tử.
- Thứ tự duyệt theo thứ tự thêm là phù hợp với yêu cầu.

Các ví dụ thực tế:

| Trường hợp | Vì sao phù hợp |
| --- | --- |
| Registry listener/subscriber | Nhiều lần phát sự kiện, ít thay đổi đăng ký |
| Tập plugin hoặc handler đã nạp | Đọc/duyệt nhiều trong lúc runtime |
| Danh sách thành phần quan sát trạng thái | Nhiều lần thông báo, ít thay đổi observer |
| Tập cấu hình hoặc capability đã công bố | Đọc thường xuyên, cập nhật theo đợt |
| Registry callback của component | Tránh khóa registry trong lúc duyệt callback |

## 12. Khi nào không nên dùng?

Không phù hợp khi:

- Tập có kích thước lớn và `contains` được gọi rất thường xuyên.
- Producer thêm/xóa liên tục.
- Cần giới hạn memory allocation hoặc GC pressure nghiêm ngặt.
- Cần iterator phản ánh cập nhật mới trong lúc đang duyệt.
- Cần thao tác nguyên tử trên nhiều bước hoặc nhiều cấu trúc dữ liệu.
- Cần thứ tự sắp xếp theo comparator thay vì thứ tự thêm.

Trong các trường hợp đó, cân nhắc `ConcurrentHashMap.newKeySet()`, `ConcurrentSkipListSet` hoặc một cấu trúc có khóa và giao thức cập nhật rõ ràng.

## 13. Chi phí bộ nhớ và contention khi ghi

Mỗi thay đổi cấu trúc cần tạo snapshot mảng mới. Nếu tập có `n` phần tử, một thao tác thêm/xóa có thể phải sao chép một lượng tham chiếu tỷ lệ với `n`. Nhiều writer đồng thời cũng phải phối hợp để tránh mất cập nhật, nên thao tác ghi có thể tranh chấp và thực hiện tuần tự.

Điều đó tạo ra ba loại chi phí:

1. **CPU:** tìm phần tử bằng nhau và sao chép tham chiếu.
2. **Allocation:** tạo backing array mới khi cấu trúc thay đổi.
3. **GC:** các snapshot cũ chỉ được thu hồi khi không còn iterator hoặc reader giữ tham chiếu.

Đọc thường nhẹ vì reader chỉ truy cập snapshot hiện tại; iterator giữ snapshot riêng về mặt tham chiếu mà không cần sao chép thêm toàn bộ mảng khi tạo iterator.

Nếu ứng dụng cập nhật hàng nghìn lần mỗi giây, hãy đo allocation rate, GC và latency của writer trước khi chọn copy-on-write.

## 14. Bài thực hành

### Bài 1: Iterator thấy phần tử nào?

```java
CopyOnWriteArraySet<String> set = new CopyOnWriteArraySet<>();
set.add("A");
set.add("B");

Iterator<String> it = set.iterator();
set.add("C");
set.remove("A");

while (it.hasNext()) {
    System.out.println(it.next());
}
```

**Đáp án:** Iterator đã được tạo trước cập nhật nên vẫn duyệt `A` và `B`. Iterator mới sẽ thấy `B` và `C`.

### Bài 2: Có thể gọi `iterator.remove()` không?

**Đáp án:** Không. Iterator snapshot không hỗ trợ remove. Hãy gọi `set.remove(element)` để thay đổi tập hiện tại; iterator đang tồn tại vẫn giữ snapshot cũ.

### Bài 3: Chọn cấu trúc cho registry listener

Một ứng dụng có 12 listener, mỗi giây phát hàng nghìn sự kiện, listener chỉ thay đổi khi module bật/tắt.

**Gợi ý:** `CopyOnWriteArraySet` là lựa chọn hợp lý vì tập nhỏ, đọc/duyệt áp đảo ghi. Cần chấp nhận listener bị xóa vẫn có thể xuất hiện trong snapshot của lượt phát sự kiện đã bắt đầu.

### Bài 4: Chọn cấu trúc cho tập ID lớn

Một hệ thống lưu hàng trăm nghìn ID đang hoạt động và cập nhật liên tục.

**Gợi ý:** cân nhắc `ConcurrentHashMap.newKeySet()` thay vì copy-on-write vì workload có nhiều ghi và tập lớn. Không kỳ vọng thứ tự duyệt cố định.

### Bài 5: Phát hiện chuỗi thao tác không nguyên tử

```java
if (set.size() < 100) {
    set.add(value);
}
```

**Câu hỏi:** Vì sao đoạn này không bảo đảm tập không vượt 100 phần tử khi nhiều luồng chạy đồng thời?

**Đáp án:** Kiểm tra size và add là hai thao tác riêng. Nhiều luồng có thể cùng thấy size nhỏ hơn 100 rồi cùng thêm. Cần một khóa hoặc admission-control nguyên tử bao trùm cả kiểm tra và cập nhật.

## 15. Quy tắc áp dụng trong Java hiện đại

1. Dùng `CopyOnWriteArraySet` cho tập nhỏ, đọc/duyệt nhiều và thay đổi ít.
2. Hiểu mỗi lần thêm/xóa có thể sao chép backing array; không dùng cho tập lớn hoặc workload ghi cao.
3. Iterator là snapshot tại thời điểm tạo; thay đổi sau đó chỉ xuất hiện trong iterator mới.
4. Không gọi `Iterator.remove()`; dùng method của set để thay đổi trạng thái hiện tại.
5. Dựa vào `add()` để kiểm tra việc thêm phần tử duy nhất; tránh chuỗi `contains()+add()` không cần thiết.
6. Nhớ tính duy nhất dựa trên `equals`/`hashCode`; nếu cần identity hoặc cho phép phần tử bằng nhau, chọn cấu trúc khác.
7. Memory consistency công bố các hành động trước khi thêm object, nhưng không bảo vệ các thay đổi mutable sau khi object đã nằm trong set.
8. Chọn `ConcurrentHashMap.newKeySet()` cho tập lớn/ghi thường xuyên, `ConcurrentSkipListSet` khi cần thứ tự sắp xếp, hoặc synchronized wrapper khi muốn một monitor chung.
9. Với registry listener, xác định rõ semantics unsubscribe: snapshot hiện tại có thể vẫn gọi listener đã bị xóa.
10. Đo tỷ lệ đọc/ghi, kích thước tập, allocation và GC bằng workload đại diện trước khi quyết định.

`CopyOnWriteArraySet` phù hợp khi tập hợp đóng vai trò registry nhỏ được đọc thường xuyên và cập nhật theo đợt. Snapshot iteration đơn giản hóa việc duyệt đồng thời; chi phí sao chép khi ghi là phần đánh đổi cần được chấp nhận và đo lường.
