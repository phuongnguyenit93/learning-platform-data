# CopyOnWriteArrayList và chi phí sao chép khi ghi

## 1. Bối cảnh và mục tiêu

`CopyOnWriteArrayList<E>` là một implementation của `List` an toàn luồng trong `java.util.concurrent`. Điểm thiết kế đặc trưng của nó là **mỗi lần cập nhật tạo một mảng mới chứa trạng thái mới của danh sách**. Các luồng đọc có thể truy cập mảng hiện tại, trong khi luồng ghi chuẩn bị và công bố một bản sao mới.

`CopyOnWriteArrayList` được đưa vào Java 5 và vẫn hữu ích trong Java hiện đại khi danh sách được đọc rất thường xuyên nhưng thay đổi tương đối hiếm, chẳng hạn danh sách listener, observer, handler hoặc cấu hình dùng chung.

Chiến lược này đổi chi phí ghi và bộ nhớ lấy khả năng đọc đơn giản cùng iterator snapshot. Mỗi lần thêm, xóa hoặc thay thế phần tử có thể phải sao chép một mảng có kích thước tỷ lệ với số phần tử hiện có. Vì vậy, đây không phải lựa chọn mặc định cho mọi danh sách được chia sẻ giữa nhiều luồng.

Sau bài học, bạn có thể:

- Giải thích cơ chế copy-on-write và lý do thao tác ghi tốn kém.
- Hiểu iterator snapshot và vì sao nó không thấy cập nhật sau khi được tạo.
- Dùng `addIfAbsent` để thêm phần tử không trùng lặp theo một thao tác nguyên tử.
- Phân biệt tính an toàn của cấu trúc list với tính an toàn của object được lưu bên trong.
- Chọn `CopyOnWriteArrayList` cho workload đọc nhiều, ghi ít và nhận diện khi nào nên dùng cấu trúc khác.
- Ước lượng tác động của sao chép mảng, tranh chấp ghi và bộ nhớ được giữ bởi iterator cũ.

## 2. Cơ chế copy-on-write

Danh sách giữ các phần tử trong một mảng nội bộ. Khi một luồng ghi muốn thay đổi danh sách, implementation tạo mảng mới, áp dụng thay đổi lên bản mới rồi công bố mảng đó để các luồng khác đọc.

Ví dụ khái niệm:

~~~text
Trạng thái ban đầu:
Mảng A: [red] [green] [blue]
                 ^
          các luồng đọc

Một luồng thêm "yellow":
1. Tạo mảng B mới
2. Sao chép phần tử từ A sang B
3. Ghi phần tử mới vào B
4. Công bố B làm trạng thái hiện tại

Sau cập nhật:
Mảng A: [red] [green] [blue]          <- iterator cũ vẫn có thể giữ A
Mảng B: [red] [green] [blue] [yellow] <- các lần đọc mới thấy B
~~~

Các điểm quan trọng:

- Các thao tác ghi được phối hợp bằng khóa nội bộ để tránh hai writer ghi đè trạng thái của nhau.
- Mỗi thao tác thay đổi cấu trúc công bố một mảng mới.
- Các thao tác đọc thông thường lấy trạng thái mảng hiện tại; chúng không phải chờ writer hoàn tất việc sao chép theo cách khóa toàn bộ list cho mọi lần đọc.
- Iterator đã tạo giữ tham chiếu tới mảng tại thời điểm tạo iterator.

Đây là mô tả cơ chế của implementation chuẩn. Ứng dụng nên dựa vào hợp đồng API về an toàn luồng và snapshot iterator, không phụ thuộc tên trường hoặc chi tiết nội bộ của một phiên bản JDK cụ thể.

## 3. Chi phí của thao tác ghi

Giả sử list đang có `n` phần tử. Khi thêm một phần tử, implementation cần tạo mảng mới đủ chỗ và sao chép các phần tử hiện có. Chi phí thời gian và bộ nhớ cho một lần ghi vì vậy thường là `O(n)`.

| Thao tác | Đặc điểm chi phí |
| --- | --- |
| `get(index)` | Đọc theo chỉ số, thường là `O(1)`. |
| `size()` | Đọc độ dài mảng hiện tại, `O(1)`. |
| `contains(value)` | Tìm tuyến tính, thường `O(n)`. |
| `add(value)` | Tạo mảng mới và sao chép phần tử hiện có, thường `O(n)`. |
| `set(index, value)` | Tạo mảng mới để thay thế phần tử, thường `O(n)`. |
| `remove(index)` | Tạo mảng mới và sao chép phần tử còn lại, thường `O(n)`. |
| `addIfAbsent(value)` | Tìm phần tử rồi, nếu chưa có, tạo mảng mới; chi phí thường `O(n)`. |

Nếu list có `n` phần tử và ứng dụng gọi `add` từng phần tử `m` lần, tổng số phần tử phải sao chép có thể tăng theo cấp số cộng, xấp xỉ `O(mn + m^2)` khi kích thước tăng dần. Khi cần thêm một nhóm phần tử, `addAll(collection)` thường hiệu quả hơn việc gọi `add` lặp lại vì một lần bulk update có thể tạo một mảng mới cho cả nhóm.

### 3.1. Bộ nhớ và garbage collection

Trong lúc ghi, mảng cũ và mảng mới có thể cùng tồn tại. Khi không còn luồng nào giữ mảng cũ, garbage collector mới có thể thu hồi nó.

Điều này có một số hệ quả:

- Ghi thường xuyên tạo nhiều mảng tạm và tăng áp lực cấp phát/GC.
- List lớn làm mỗi lần cập nhật sao chép nhiều tham chiếu.
- Iterator sống lâu có thể giữ mảng cũ cùng các phần tử của nó lâu hơn dự kiến.
- Nhiều writer cùng cập nhật phải chờ nhau ở cơ chế phối hợp ghi.

Iterator snapshot không nhất thiết sao chép thêm mảng khi được tạo; nó giữ tham chiếu tới mảng hiện hành. Nhưng khi list tiếp tục thay đổi, iterator cũ vẫn giữ mảng phiên bản trước cho đến khi iterator không còn được tham chiếu.

## 4. Khởi tạo và các thao tác cơ bản

Có thể tạo list rỗng hoặc khởi tạo từ một collection:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();

names.add("An");
names.add("Binh");
names.add("Chi");

List<String> initial = Arrays.asList("red", "green", "blue");
CopyOnWriteArrayList<String> colors =
        new CopyOnWriteArrayList<String>(initial);
~~~

Các đặc điểm của list:

- Giữ thứ tự phần tử được thêm vào.
- Cho phép phần tử trùng lặp.
- Cho phép giá trị `null`.
- Hỗ trợ truy cập theo chỉ số như một `List` thông thường.
- An toàn luồng cho các thao tác trên cấu trúc danh sách.

Việc cho phép `null` khác với `ConcurrentHashMap` và `BlockingQueue`. Dù API cho phép, hãy cân nhắc có nên dùng `null` làm dữ liệu nghiệp vụ hay không; giá trị rõ ràng thường giúp code dễ hiểu hơn.

Ví dụ cập nhật:

~~~java
names.add("Dung");
names.set(0, "Anh");
names.remove("Binh");
names.remove(0);

String first = names.get(0);
int count = names.size();
~~~

Mỗi thao tác thay đổi list là một cập nhật riêng. Nếu nhiều lời gọi ghi độc lập phải tạo thành một thay đổi nghiệp vụ duy nhất, cần thiết kế giao thức đồng bộ ở cấp ứng dụng.

## 5. Iterator snapshot

Đây là đặc điểm quan trọng nhất của `CopyOnWriteArrayList`. Iterator được tạo sẽ duyệt trên **snapshot của mảng tại thời điểm iterator được tạo**:

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();
names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

names.add("Chi");

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Iterator trên chỉ thấy `An` và `Binh`. Phần tử `Chi` được thêm sau khi iterator được tạo nên không xuất hiện trong lượt duyệt đó. Một iterator mới tạo sau cập nhật sẽ thấy `Chi`.

### 5.1. Không ném ConcurrentModificationException do cập nhật đồng thời

Iterator snapshot không phụ thuộc vào mảng đang được cập nhật. Vì vậy, một luồng khác có thể thêm hoặc xóa phần tử trong lúc luồng hiện tại duyệt mà iterator không ném `ConcurrentModificationException` chỉ vì những cập nhật đó.

Điều này không có nghĩa iterator luôn phản ánh trạng thái mới nhất. Nó cố ý duyệt một phiên bản cũ ổn định để tránh phải khóa list trong suốt thời gian duyệt.

### 5.2. Iterator không hỗ trợ sửa list

`Iterator` và `ListIterator` của `CopyOnWriteArrayList` không hỗ trợ các thao tác thay đổi qua iterator:

- `iterator.remove()` ném `UnsupportedOperationException`.
- `listIterator.add(...)` ném `UnsupportedOperationException`.
- `listIterator.set(...)` ném `UnsupportedOperationException`.

Nếu cần sửa list, gọi các phương thức trên chính list. Iterator tiếp tục giữ snapshot ban đầu; tạo iterator mới nếu cần duyệt phiên bản mới.

### 5.3. Snapshot là snapshot tham chiếu, không phải deep copy

Iterator lưu một mảng các **tham chiếu phần tử** tại thời điểm tạo. Nó không sao chép sâu từng object.

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

final class User {
    private volatile String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }

    void rename(String value) {
        displayName = value;
    }
}

CopyOnWriteArrayList<User> users =
        new CopyOnWriteArrayList<User>();
User user = new User("Lan");
users.add(user);

Iterator<User> snapshot = users.iterator();
user.rename("Lan Nguyen");
~~~

Iterator vẫn giữ cùng object `user`. Khi gọi getter, nó có thể thấy tên mới vì trạng thái của object được thay đổi riêng và trường trong ví dụ là `volatile`. Nếu trường mutable không có đồng bộ, việc đọc/ghi object vẫn có thể data race. Copy-on-write chỉ bảo vệ mảng và mapping phần tử của list, không làm object bên trong bất biến hoặc thread-safe.

## 6. Thêm không trùng lặp bằng addIfAbsent

Mẫu sau có race condition:

~~~java
CopyOnWriteArrayList<String> listeners =
        new CopyOnWriteArrayList<String>();
String listener = "metrics";

if (!listeners.contains(listener)) {
    listeners.add(listener);
}
~~~

Hai luồng có thể cùng kiểm tra thấy listener chưa tồn tại rồi cùng thêm. `CopyOnWriteArrayList` cung cấp `addIfAbsent` để kết hợp kiểm tra và thêm thành một thao tác:

~~~java
boolean added = listeners.addIfAbsent(listener);
if (added) {
    System.out.println("Đã đăng ký listener");
}
~~~

`addIfAbsent` trả `true` nếu phần tử được thêm, `false` nếu phần tử bằng theo `equals` đã tồn tại. Phép kiểm tra và thêm được phối hợp nguyên tử với các cập nhật đồng thời trên list.

Nếu cần thêm nhiều phần tử không trùng lặp, có thể dùng `addAllAbsent(collection)`. Phương thức trả số phần tử mới được thêm và tránh thêm các phần tử đã có theo quy tắc bằng nhau của list.

Lưu ý: “không trùng lặp” ở đây dựa trên `equals`, không nhất thiết là cùng object theo toán tử `==`. Hãy triển khai `equals`/`hashCode` nhất quán với ý nghĩa định danh của listener hoặc phần tử.

## 7. Ví dụ thực tế: danh sách listener

`CopyOnWriteArrayList` phù hợp với registry listener khi:

- Sự kiện được phát rất thường xuyên.
- Listener chỉ đăng ký hoặc hủy đăng ký tương đối hiếm.
- Mỗi lần phát sự kiện có thể dùng snapshot danh sách listener tại thời điểm bắt đầu duyệt.

Ví dụ tương thích Java 5:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

interface EventListener {
    void onEvent(String event);
}

final class EventBus {
    private final CopyOnWriteArrayList<EventListener> listeners =
            new CopyOnWriteArrayList<EventListener>();

    public boolean register(EventListener listener) {
        if (listener == null) {
            throw new IllegalArgumentException("listener must not be null");
        }
        return listeners.addIfAbsent(listener);
    }

    public boolean unregister(EventListener listener) {
        return listeners.remove(listener);
    }

    public void publish(String event) {
        for (EventListener listener : listeners) {
            listener.onEvent(event);
        }
    }
}
~~~

Khi `publish` bắt đầu duyệt, iterator giữ snapshot listener hiện có. Nếu một listener bị hủy đăng ký giữa lúc duyệt, nó vẫn có thể nhận sự kiện hiện tại nếu đã nằm trong snapshot. Listener mới đăng ký giữa lúc duyệt thường chỉ được thấy ở lần publish tạo iterator sau đó.

Nếu yêu cầu nghiệp vụ là “hủy đăng ký phải có hiệu lực ngay cả với lượt phát đang chạy”, cần thêm trạng thái hoạt động hoặc cơ chế đồng bộ riêng cho listener. Snapshot iterator chỉ bảo đảm tính ổn định của lượt duyệt, không cung cấp cơ chế thu hồi callback đang diễn ra.

Trong ví dụ trên, exception từ một listener có thể thoát khỏi `publish` và ngăn các listener sau được gọi. Nếu mỗi listener cần được cô lập lỗi, hãy bắt exception quanh từng lời gọi và ghi nhận lỗi theo chính sách của event bus.

## 8. Bulk operations và cập nhật theo lô

Khi cần thay đổi nhiều phần tử, ưu tiên một phương thức bulk thay vì nhiều lần ghi riêng:

~~~java
import java.util.Arrays;
import java.util.concurrent.CopyOnWriteArrayList;

CopyOnWriteArrayList<String> values =
        new CopyOnWriteArrayList<String>();

values.addAll(Arrays.asList("A", "B", "C", "D"));
values.removeAll(Arrays.asList("B", "D"));
values.addAllAbsent(Arrays.asList("C", "E", "F"));
~~~

Một lời gọi `addAll` có thể tạo một mảng mới và sao chép cả nhóm phần tử trong một lần cập nhật. Nếu thay bằng nhiều lời gọi `add`, mỗi lần thêm có thể tạo một mảng mới, gây nhiều lần sao chép và cấp phát hơn.

Trong Java 8+, list còn hỗ trợ các thao tác như `removeIf`, `replaceAll` và `sort`. Chúng vẫn là thao tác thay đổi list và chịu chi phí copy-on-write; chỉ dùng khi số lần cập nhật ít và việc tạo snapshot mới là phù hợp.

Đừng hiểu bulk operation là transaction cho nhiều lời gọi riêng biệt. Một lời gọi bulk là một thao tác API, nhưng chuỗi nhiều phương thức trên list vẫn có thể bị luồng khác xen vào giữa.

## 9. Memory consistency và publication

`CopyOnWriteArrayList` có memory consistency effect: hành động trong một luồng trước khi đặt một object vào list xảy ra-before các hành động tiếp theo của luồng khác sau khi truy cập hoặc lấy object đó khỏi list.

Ví dụ:

~~~java
import java.util.concurrent.CopyOnWriteArrayList;

final class TaskConfig {
    String endpoint;
    int timeoutMillis;
}

CopyOnWriteArrayList<TaskConfig> configs =
        new CopyOnWriteArrayList<TaskConfig>();

TaskConfig config = new TaskConfig();
config.endpoint = "https://service.example";
config.timeoutMillis = 1500;
configs.add(config);

// Luồng khác:
TaskConfig received = configs.get(0);
System.out.println(received.endpoint);
System.out.println(received.timeoutMillis);
~~~

Luồng đọc nhận được object qua list sẽ thấy các phép ghi khởi tạo diễn ra trước khi thêm object vào list. Đây là bảo đảm publication của trạng thái ban đầu.

Nếu sau khi thêm, một luồng tiếp tục sửa `config.timeoutMillis` trong khi luồng khác đọc, những thay đổi đó không được tự động bảo vệ bởi list. Hãy dùng object bất biến, trường `volatile`, khóa hoặc kiểu dữ liệu đồng thời thích hợp cho trạng thái mutable.

## 10. Khi nào nên và không nên dùng CopyOnWriteArrayList?

| Đặc điểm workload | Đánh giá |
| --- | --- |
| Rất nhiều lượt đọc/duyệt, ít thêm/xóa | Phù hợp. |
| Danh sách listener thay đổi hiếm, phát sự kiện thường xuyên | Rất phù hợp với snapshot iteration. |
| Cần duyệt ổn định mà không khóa list trong suốt lượt duyệt | Phù hợp. |
| Danh sách lớn và thường xuyên thêm/xóa | Không phù hợp do sao chép mảng liên tục. |
| Nhiều writer cập nhật cùng lúc | Có thể tranh chấp khóa ghi và tạo nhiều bản sao. |
| Phần tử mutable được nhiều luồng cập nhật | Cần đồng bộ riêng cho object phần tử. |
| Cần iterator nhìn thấy mọi cập nhật mới nhất ngay lập tức | Không phù hợp; iterator là snapshot. |
| Cần queue producer-consumer hoặc thao tác chờ | Dùng một implementation `BlockingQueue` phù hợp. |

Các lựa chọn khác:

- `ConcurrentLinkedQueue` khi cần queue không chặn với nhiều thao tác thêm/lấy và không cần truy cập theo chỉ số.
- `ConcurrentHashMap` khi dữ liệu có dạng ánh xạ khóa-giá trị và cần cập nhật theo khóa.
- `Collections.synchronizedList` khi muốn list thông thường được bảo vệ bằng monitor; khi duyệt cần đồng bộ trên wrapper theo đúng hợp đồng.
- Một list bất biến được thay thế bằng tham chiếu `volatile` hoặc atomic khi ứng dụng muốn tự quản lý snapshot cấu hình.

Không chọn cấu trúc chỉ dựa trên tên “concurrent”. Hãy xác định tỷ lệ đọc/ghi, kích thước danh sách, yêu cầu snapshot, độ trễ cho phép và cách xử lý object mutable.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Iterator thấy mọi cập nhật mới nhất. | Iterator giữ snapshot của mảng tại thời điểm được tạo. |
| Iterator snapshot là deep copy. | Nó giữ mảng tham chiếu tới các object; object mutable vẫn có thể thay đổi. |
| Không có `ConcurrentModificationException` nghĩa là iterator luôn mới nhất. | Không ném lỗi do cập nhật đồng thời, nhưng vẫn duyệt snapshot cũ. |
| `iterator.remove()` cập nhật list an toàn. | Iterator snapshot không hỗ trợ remove/set/add; dùng phương thức trên list. |
| Ghi cũng rẻ như đọc. | Mỗi thao tác ghi thường tạo mảng mới và sao chép phần tử, chi phí O(n). |
| Nhiều lần `add` tương đương `addAll`. | Nhiều lần add có thể tạo nhiều bản sao; bulk operation thường giảm số lần sao chép. |
| `contains` rồi `add` bảo đảm không trùng. | Hai thao tác riêng có race; dùng `addIfAbsent`. |
| List thread-safe nên object bên trong thread-safe. | Chỉ cấu trúc list được bảo vệ; object mutable cần cơ chế riêng. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Một iterator được tạo khi list chứa A và B. Sau đó một luồng thêm C. Iterator cũ có thấy C không?

**Đáp án:** Không. Iterator giữ snapshot tại thời điểm tạo; iterator mới tạo sau cập nhật mới thấy C.

**Câu 2.** Vì sao `add` trên `CopyOnWriteArrayList` thường có chi phí O(n)?

**Đáp án:** Vì thao tác ghi tạo mảng mới và sao chép các phần tử hiện có trước khi công bố trạng thái mới.

**Câu 3.** `CopyOnWriteArrayList` có cho phép phần tử trùng lặp và null không?

**Đáp án:** Có. Đây là List nên cho phép phần tử trùng lặp; implementation này cũng cho phép null.

**Câu 4.** Vì sao không nên dùng `contains` rồi `add` để đăng ký listener không trùng?

**Đáp án:** Hai lời gọi có thể bị luồng khác xen vào; dùng `addIfAbsent` để kiểm tra và thêm theo một thao tác nguyên tử.

**Câu 5.** Iterator snapshot có sao chép sâu các object trong list không?

**Đáp án:** Không. Nó giữ snapshot của mảng tham chiếu; object mutable vẫn cần đồng bộ riêng.

**Câu 6.** Vì sao `CopyOnWriteArrayList` phù hợp với listener registry?

**Đáp án:** Listener thường được đăng ký/hủy ít hơn nhiều so với số lần phát sự kiện; snapshot iterator giúp duyệt ổn định mà không khóa list trong suốt callback.

**Câu 7.** Khi list lớn và có nhiều lần ghi mỗi giây, nên tiếp tục dùng `CopyOnWriteArrayList` không?

**Đáp án:** Thường không. Chi phí sao chép mảng và tranh chấp writer có thể cao; hãy chọn cấu trúc đồng thời khác theo thao tác cần thiết.

## Ghi nhớ

`CopyOnWriteArrayList` giữ một mảng snapshot và công bố mảng mới sau mỗi thao tác ghi. Đọc và duyệt phù hợp với workload đọc nhiều, ghi ít; iterator giữ snapshot tại thời điểm tạo nên không thấy cập nhật về sau và không ném `ConcurrentModificationException` chỉ vì writer thay đổi list. Đổi lại, thêm, xóa hoặc thay thế thường tốn `O(n)` do sao chép mảng, tạo áp lực bộ nhớ/GC và làm các writer tranh chấp. Dùng `addIfAbsent` thay cho cặp `contains` rồi `add`; nhớ rằng list chỉ bảo vệ cấu trúc và publication của phần tử, không làm object mutable bên trong tự thread-safe.

### Tài liệu tham khảo

- [Java SE API — `CopyOnWriteArrayList`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): copy-on-write, snapshot iterator, thao tác thêm/xóa và memory consistency.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): hợp đồng danh sách và iterator.
- [Java SE API — `ConcurrentLinkedQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): lựa chọn queue đồng thời khi workload có nhiều cập nhật.
- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): lựa chọn map đồng thời cho cập nhật theo khóa.
