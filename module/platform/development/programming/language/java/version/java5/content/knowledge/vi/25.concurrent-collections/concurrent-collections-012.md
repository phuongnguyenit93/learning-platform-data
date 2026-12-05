# Chọn collection theo tỷ lệ đọc ghi và yêu cầu thứ tự

## 1. Không có một concurrent collection phù hợp cho mọi workload

Khi nhiều thread cùng đọc và cập nhật dữ liệu, chọn collection chỉ vì tên có chữ “Concurrent” là chưa đủ. Mỗi cấu trúc tối ưu cho một kiểu truy cập khác nhau: có loại phù hợp với map được đọc và ghi đồng thời, có loại phù hợp với danh sách gần như chỉ đọc, có loại giữ thứ tự key được sắp xếp, và có loại dùng để chuyển message giữa producer với consumer.

Quyết định nên bắt đầu từ hai câu hỏi:

1. **Tỷ lệ đọc/ghi là bao nhiêu?** Dữ liệu được đọc liên tục nhưng hiếm khi thay đổi, hay nhiều thread cập nhật thường xuyên?
2. **Thứ tự nào phải được giữ?** Không cần thứ tự, cần thứ tự theo key, theo FIFO, theo chỉ số danh sách hay theo thời điểm thêm?

Sau đó mới xét kích thước dữ liệu, kiểu thao tác nguyên tử, cách duyệt, giới hạn bộ nhớ, backpressure và chi phí khi contention tăng.

Nền tảng concurrent utilities được đưa vào từ Java 5 và vẫn là phần quan trọng của Java hiện đại. `ConcurrentHashMap`, `CopyOnWriteArrayList`, `CopyOnWriteArraySet`, `ConcurrentLinkedQueue` và `BlockingQueue` thuộc nền tảng Java 5; `ConcurrentSkipListMap` và `ConcurrentSkipListSet` được bổ sung trong Java 6. Một số API tiện dụng được trình bày ở bài này như `computeIfAbsent`, `ConcurrentHashMap.newKeySet()` và `LongAdder` thuộc Java 8. Các API này vẫn được hỗ trợ trong Java hiện đại. Bài tập trung vào những lựa chọn còn thiết thực; `Hashtable` và `Vector` không phải trọng tâm của thiết kế mới.

Sau bài học, bạn có thể:

- Phân loại workload theo tỷ lệ đọc/ghi và yêu cầu thứ tự.
- Chọn map, set, list hoặc queue đồng thời phù hợp.
- Phân biệt thứ tự FIFO, thứ tự key được sắp xếp, thứ tự chỉ số và collection không cam kết thứ tự.
- Hiểu iterator weakly consistent và snapshot iterator.
- Dùng các thao tác nguyên tử như `putIfAbsent`, `replace`, `remove(key, value)` và các API mapping hiện đại.
- Nhận diện khi nào concurrent collection chưa đủ để bảo vệ invariant nhiều thao tác.
- Cân nhắc memory, contention, queue capacity và backpressure.
- Xác nhận lựa chọn bằng benchmark đại diện cho tải thật.

## 2. Những tiêu chí cần xác định trước khi chọn

Tỷ lệ đọc/ghi rất quan trọng nhưng không phải tiêu chí duy nhất. Hai workload đều có 95% lượt đọc vẫn có thể cần cấu trúc khác nhau nếu một workload cần thứ tự key và workload kia chỉ cần tra cứu nhanh.

| Tiêu chí | Câu hỏi cần trả lời | Ảnh hưởng đến lựa chọn |
| --- | --- | --- |
| Read/write ratio | Bao nhiêu lượt get/contains so với put/remove? | Read-mostly có thể phù hợp CopyOnWrite; đọc/ghi hỗn hợp thường cân nhắc ConcurrentHashMap |
| Ordering | Có cần FIFO, insertion order, sorted key hay index order? | Chọn queue, skip-list, list hoặc cấu trúc không thứ tự |
| Atomic operation | Cần cập nhật một key hay nhiều key cùng lúc? | Concurrent map hỗ trợ thao tác nguyên tử ở phạm vi được định nghĩa; invariant nhiều key cần đồng bộ bổ sung |
| Iteration semantics | Cần snapshot cố định hay chấp nhận thấy dữ liệu thay đổi khi duyệt? | Copy-on-write cho snapshot iterator; phần lớn concurrent collection dùng weakly consistent iterator |
| Data size | Collection thường có vài chục phần tử hay hàng triệu? | Copy-on-write rất tốn chi phí khi ghi trên danh sách lớn; queue/map cần tính heap |
| Contention | Nhiều thread ghi cùng một key hay ghi vào các key độc lập? | Tranh chấp trên một key nóng có thể thành nút thắt dù map hỗ trợ concurrency |
| Backpressure | Producer có thể nhanh hơn consumer không? | Chọn bounded BlockingQueue hoặc cơ chế giới hạn khác |
| Null semantics | Ứng dụng có dùng null như giá trị hợp lệ không? | Nhiều concurrent map/queue cấm null để tránh mơ hồ khi truy vấn |
| Failure model | Có thể xử lý lại phần tử hoặc thao tác có side effect không? | Cần idempotency, retry và transaction ngoài collection |

Một quy tắc hữu ích: **chọn theo thao tác chiếm phần lớn thời gian và hợp đồng dữ liệu phải giữ**, sau đó đo hiệu năng. Đừng chọn chỉ dựa trên một con số read/write ratio mà bỏ qua ordering, iteration và atomicity.

## 3. Bản đồ lựa chọn nhanh

| Nhu cầu chính | Lựa chọn thường phù hợp | Thứ tự/iteration | Chi phí cần lưu ý |
| --- | --- | --- | --- |
| Map tra cứu và cập nhật đồng thời, không cần thứ tự | `ConcurrentHashMap` | Không cam kết thứ tự; iterator weakly consistent | Cạnh tranh khi nhiều thread cập nhật cùng key hoặc vùng dữ liệu nóng |
| Map cần key được sắp xếp và truy vấn range | `ConcurrentSkipListMap` | Sorted theo natural order/comparator; iterator weakly consistent | Thao tác thường có chi phí logarit |
| Set cần phần tử được sắp xếp đồng thời | `ConcurrentSkipListSet` | Sorted; iterator weakly consistent | Chi phí duy trì thứ tự khi thêm/xóa |
| List rất nhiều đọc, rất ít ghi; reader cần snapshot khi duyệt | `CopyOnWriteArrayList` | Giữ index order; iterator snapshot | Mỗi lần ghi thường copy mảng, tốn O(n) |
| Set read-mostly, ít thay đổi | `CopyOnWriteArraySet` | Duyệt trên snapshot | Thêm/loại có thể tốn O(n) và so sánh phần tử |
| Queue FIFO không cần chờ khi lấy | `ConcurrentLinkedQueue` | FIFO; iterator weakly consistent | Không bounded; size() không phù hợp làm kiểm soát tải |
| Producer-consumer cần chờ và giới hạn backlog | `ArrayBlockingQueue` hoặc `LinkedBlockingQueue` có capacity | FIFO | put/offer có thể chờ hoặc từ chối khi đầy |
| Producer-consumer cần ưu tiên | `PriorityBlockingQueue` | Theo priority/comparator, không phải FIFO | Không bounded theo constructor chuẩn |
| Handoff trực tiếp giữa producer và consumer | `SynchronousQueue` | Không lưu phần tử | Mỗi lần chuyển cần có bên nhận bắt tay |

Bảng này là điểm xuất phát, không phải bảng xếp hạng hiệu năng tuyệt đối. Cấu hình JVM, số core, số thread, phân bố key, kích thước collection và tỷ lệ contention đều có thể làm kết quả thay đổi.

## 4. ConcurrentHashMap: lựa chọn phổ biến cho map truy cập đồng thời

`ConcurrentHashMap<K, V>` phù hợp khi nhiều thread cần tra cứu, thêm, thay thế hoặc xóa mapping mà không cần duy trì thứ tự phần tử. Nó thường là lựa chọn đầu tiên cho cache nội bộ, registry, bộ đếm theo key và bảng trạng thái chia sẻ.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public final class ConcurrentMapExample {
    private final ConcurrentMap<String, Integer> values =
            new ConcurrentHashMap<String, Integer>();

    public void register(String key, Integer value) {
        Integer previous = values.putIfAbsent(key, value);
        if (previous == null) {
            System.out.println("registered");
        } else {
            System.out.println("already exists");
        }
    }

    public Integer find(String key) {
        return values.get(key);
    }

    public boolean replace(String key, Integer expected, Integer next) {
        return values.replace(key, expected, next);
    }
}
~~~

Đặc điểm cần nhớ:

- Truy cập đọc thường không cần khóa toàn bộ map và có thể diễn ra đồng thời với cập nhật.
- Nhiều thao tác cập nhật có thể tiến hành đồng thời, nhưng tranh chấp trên cùng key hoặc vùng dữ liệu nóng vẫn có chi phí.
- Không có thứ tự iteration được bảo đảm.
- Iterator là weakly consistent: không ném `ConcurrentModificationException` chỉ vì map thay đổi, có thể phản ánh một phần cập nhật xảy ra trong lúc duyệt và không phải snapshot cố định.
- Không cho phép null key hoặc null value.
- Các thao tác nguyên tử của map chỉ bảo vệ phạm vi mà hợp đồng từng phương thức quy định.

Không nên dùng ConcurrentHashMap nếu nghiệp vụ cần duyệt theo key tăng dần; dùng `ConcurrentSkipListMap` sẽ thể hiện rõ yêu cầu thứ tự hơn. Cũng không nên dùng nó như một transaction engine cho nhiều mapping.

## 5. ConcurrentSkipListMap và ConcurrentSkipListSet: khi cần thứ tự được sắp xếp

`ConcurrentSkipListMap<K, V>` triển khai `ConcurrentNavigableMap`. Các key được duy trì theo natural ordering hoặc comparator. Nó phù hợp khi ứng dụng cần vừa truy cập đồng thời vừa truy vấn theo khoảng, tìm key gần nhất hoặc duyệt tăng/giảm dần.

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentNavigableMap;
import java.util.concurrent.ConcurrentSkipListMap;

public final class OrderedConcurrentMapExample {
    private final ConcurrentNavigableMap<Long, String> events =
            new ConcurrentSkipListMap<Long, String>();

    public void add(long timestamp, String event) {
        events.put(Long.valueOf(timestamp), event);
    }

    public void printRange(long from, long to) {
        for (Map.Entry<Long, String> entry :
                events.subMap(Long.valueOf(from), true,
                              Long.valueOf(to), true).entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }
    }
}
~~~

Các API như `firstKey`, `lastKey`, `lowerKey`, `floorKey`, `ceilingKey`, `higherKey` và `subMap` giúp thực hiện truy vấn có thứ tự mà không phải copy rồi sort toàn bộ map.

`ConcurrentSkipListSet<E>` cung cấp lựa chọn tương tự cho tập hợp phần tử duy nhất được sắp xếp.

Trade-off:

- Tìm kiếm, thêm và xóa thường có độ phức tạp logarit kỳ vọng.
- Duy trì thứ tự khiến thao tác cập nhật thường đắt hơn map hash không cần ordering.
- Iterator weakly consistent, không phải snapshot.
- Key phải có thứ tự so sánh nhất quán; comparator không nhất quán với equality có thể làm semantics map/set khó dự đoán.
- ConcurrentSkipListMap không cho phép null key/value; ConcurrentSkipListSet cũng không chấp nhận null theo semantics sắp xếp của nó.

Chọn skip-list khi ordering là yêu cầu chức năng: bảng giá theo mức giá, lịch sự kiện theo timestamp, index theo score hoặc registry cần range query. Nếu chỉ cần get theo key và không cần thứ tự, ConcurrentHashMap thường đơn giản hơn.

## 6. CopyOnWriteArrayList: danh sách read-mostly

`CopyOnWriteArrayList<E>` phù hợp khi số lượt đọc và duyệt rất lớn so với số lần thêm/xóa. Mỗi lần ghi tạo một mảng backing mới chứa trạng thái sau cập nhật; reader đang giữ iterator cũ tiếp tục duyệt mảng snapshot mà không bị ảnh hưởng bởi lần ghi mới.

~~~java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

public final class ListenerRegistry {
    private final CopyOnWriteArrayList<String> listeners =
            new CopyOnWriteArrayList<String>();

    public void register(String listener) {
        listeners.addIfAbsent(listener);
    }

    public void notifyListeners() {
        Iterator<String> iterator = listeners.iterator();
        while (iterator.hasNext()) {
            notifyOne(iterator.next());
        }
    }

    private void notifyOne(String listener) {
        System.out.println("notify " + listener);
    }
}
~~~

Lợi ích:

- Đọc theo index và duyệt snapshot không cần khóa ngoài.
- Iterator không ném ConcurrentModificationException do cập nhật đồng thời.
- Reader thấy một snapshot ổn định tại thời điểm iterator được tạo.
- Phù hợp registry listener, cấu hình ít thay đổi, danh sách subscriber nhỏ và bảng định tuyến read-mostly.

Chi phí:

- Thêm, xóa hoặc thay thế phần tử tạo bản sao mảng, thường O(n).
- Nhiều writer đồng thời có thể tranh chấp ở đường ghi.
- Snapshot iterator không thấy phần tử được thêm sau khi iterator được tạo.
- Các phương thức sửa iterator như remove/set/add không được hỗ trợ.
- Mảng snapshot giữ tham chiếu đến phần tử cho đến khi iterator cũ không còn được dùng; snapshot dài hạn có thể giữ object lâu hơn dự kiến.

Không dùng CopyOnWriteArrayList cho log, queue hoặc danh sách hàng triệu phần tử có cập nhật thường xuyên. Tỷ lệ đọc cao phải đủ lớn và kích thước list phải đủ phù hợp để chi phí copy chấp nhận được.

## 7. CopyOnWriteArraySet: set nhỏ và rất ít thay đổi

`CopyOnWriteArraySet<E>` dùng nền tảng copy-on-write để cung cấp Set an toàn đồng thời. Nó hữu ích cho tập hợp nhỏ, thường xuyên duyệt và hiếm khi thêm/xóa, chẳng hạn danh sách các thành phần đăng ký nhận thông báo.

~~~java
import java.util.concurrent.CopyOnWriteArraySet;

public final class ActiveClients {
    private final CopyOnWriteArraySet<String> clients =
            new CopyOnWriteArraySet<String>();

    public void connect(String id) {
        clients.add(id);
    }

    public void disconnect(String id) {
        clients.remove(id);
    }

    public void broadcastStatus() {
        for (String id : clients) {
            System.out.println("status for " + id);
        }
    }
}
~~~

Mỗi iterator duyệt snapshot; thay đổi sau khi iterator tạo không làm thay đổi những phần tử mà iterator đó nhìn thấy. Thao tác thêm cần xác định phần tử đã tồn tại hay chưa và có thể tốn O(n) vì phải kiểm tra các phần tử hiện có rồi tạo mảng mới.

Nếu tập hợp lớn hoặc cập nhật thường xuyên, cân nhắc `ConcurrentHashMap.newKeySet()` hoặc `ConcurrentSkipListSet` nếu cần sorted order. `ConcurrentHashMap.newKeySet()` là API tiện dụng có từ Java 8; với runtime cũ hơn, có thể dùng ConcurrentHashMap với một giá trị dummy hoặc chọn abstraction tương thích baseline. Không nên áp dụng copy-on-write cho tập hợp lớn chỉ vì iterator snapshot tiện lợi.

## 8. ConcurrentLinkedQueue: FIFO không chặn, không giới hạn capacity

`ConcurrentLinkedQueue<E>` là queue FIFO an toàn đồng thời, phù hợp khi producer và consumer cần enqueue/dequeue mà không muốn thao tác lấy phải chờ như BlockingQueue.

~~~java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;

public final class PendingEvents {
    private final Queue<String> queue =
            new ConcurrentLinkedQueue<String>();

    public void publish(String event) {
        queue.offer(event);
    }

    public String pollNext() {
        return queue.poll();
    }
}
~~~

Đặc điểm:

- Giữ thứ tự FIFO theo thứ tự enqueue được xác lập bởi queue.
- `offer` và `poll` không chờ một khoảng thời gian để có chỗ hoặc có phần tử.
- Iterator weakly consistent, không phải snapshot.
- Không cho phép null vì null được dùng để biểu diễn queue rỗng ở các thao tác poll/peek.
- Không có capacity hữu hạn; nếu producer nhanh hơn consumer, backlog có thể tăng cho đến khi thiếu bộ nhớ.
- `size()` cần duyệt các node và có thể không phản ánh một snapshot chính xác khi queue thay đổi đồng thời; không dùng nó làm cơ chế admission control.

Chọn ConcurrentLinkedQueue khi muốn queue FIFO không chặn và hệ thống có cơ chế giới hạn tải khác. Nếu cần consumer chờ phần tử đến, producer chờ khi queue đầy hoặc cần backpressure, chọn BlockingQueue.

## 9. BlockingQueue: khi cần chờ và backpressure

`BlockingQueue<E>` phù hợp với mô hình producer-consumer. Nó bổ sung các thao tác chờ:

- `put(e)` chờ khi queue bounded đã đầy.
- `take()` chờ khi queue rỗng.
- `offer(e, timeout, unit)` chờ tối đa một thời hạn để đưa phần tử vào.
- `poll(timeout, unit)` chờ tối đa một thời hạn để lấy phần tử.

Một số implementation thường dùng:

| Implementation | Ordering | Capacity | Khi phù hợp |
| --- | --- | --- | --- |
| `ArrayBlockingQueue` | FIFO | Bounded, cố định | Cần giới hạn backlog và bộ nhớ rõ |
| `LinkedBlockingQueue` | FIFO | Có thể bounded; mặc định capacity rất lớn | Producer-consumer cần cấu trúc linked và cấu hình capacity |
| `PriorityBlockingQueue` | Theo comparator/priority | Không bounded theo constructor chuẩn | Xử lý task theo mức ưu tiên |
| `DelayQueue` | Theo thời điểm delay hết hạn | Không bounded theo constructor chuẩn | Chỉ lấy phần tử đã đến hạn |
| `SynchronousQueue` | Không lưu hàng đợi | Capacity bằng 0 theo nghĩa handoff | Producer và consumer bắt tay trực tiếp |

Ví dụ bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public final class WorkBuffer {
    private final BlockingQueue<String> queue =
            new ArrayBlockingQueue<String>(200);

    public boolean submit(String work) throws InterruptedException {
        return queue.offer(work, 100, TimeUnit.MILLISECONDS);
    }

    public String next() throws InterruptedException {
        return queue.take();
    }
}
~~~

Khi queue đầy, producer nhận kết quả false sau 100 ms và có thể trả lỗi quá tải, retry có backoff hoặc lưu công việc vào nguồn bền vững. Đây là backpressure tường minh hơn việc dùng queue không giới hạn rồi để heap tăng dần.

Không chọn PriorityBlockingQueue nếu yêu cầu là FIFO; cũng không dùng queue mặc định rất lớn như một giới hạn tài nguyên. Hãy đặt capacity theo memory budget, tốc độ xử lý và thời gian chờ chấp nhận được.

## 10. Hiểu iterator: snapshot, weakly consistent và fail-fast

Cách duyệt là một tiêu chí chọn collection độc lập với tỷ lệ đọc/ghi.

| Loại iterator | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Snapshot | CopyOnWriteArrayList, CopyOnWriteArraySet | Duyệt trạng thái mảng tại thời điểm iterator được tạo; không thấy thay đổi về sau |
| Weakly consistent | ConcurrentHashMap, ConcurrentSkipListMap, ConcurrentLinkedQueue, BlockingQueue implementations | Có thể phản ánh một phần thay đổi đồng thời; không ném ConcurrentModificationException chỉ vì collection thay đổi |
| Fail-fast best-effort | ArrayList, HashMap thông thường | Có thể ném ConcurrentModificationException khi phát hiện structural modification ngoài iterator; không phải cơ chế đồng bộ hóa |

Weakly consistent không có nghĩa iterator trả về dữ liệu ngẫu nhiên hoặc hỏng cấu trúc. Nó có nghĩa iterator được thiết kế để tiếp tục duyệt an toàn khi collection thay đổi, nhưng không hứa một snapshot cố định. Nếu nghiệp vụ cần báo cáo nhất quán tại một thời điểm, cần snapshot/copy hoặc đồng bộ hóa để tạo ranh giới đọc rõ ràng.

Snapshot cũng có chi phí. CopyOnWrite iterator giữ mảng cũ trong suốt thời gian iterator còn tham chiếu; nếu nhiều reader giữ iterator lâu, các mảng cũ có thể chưa được thu hồi.

Không dùng fail-fast exception như cách phát hiện race. Nó chỉ là cơ chế phát hiện best-effort của collection không đồng bộ; chương trình đúng phải bảo vệ truy cập chia sẻ bằng concurrency primitive phù hợp.

## 11. Atomic operation trên ConcurrentMap

Một chuỗi thao tác riêng lẻ an toàn không có nghĩa chuỗi nhiều lời gọi cũng nguyên tử. Ví dụ:

~~~java
Integer value = map.get(key);
if (value == null) {
    map.put(key, initialValue);
}
~~~

Hai thread có thể cùng đọc null rồi cùng put. Nếu cần “chỉ tạo mapping nếu chưa có”, dùng `putIfAbsent`:

~~~java
V previous = map.putIfAbsent(key, candidate);
if (previous == null) {
    // Thread này đã cài candidate cho key.
} else {
    // Mapping đã tồn tại; dùng previous.
}
~~~

Các thao tác có điều kiện khác:

- `remove(key, value)` chỉ xóa mapping nếu key hiện đang gắn với value tương ứng.
- `replace(key, oldValue, newValue)` thay thế nếu mapping vẫn bằng oldValue.
- `replace(key, value)` thay thế giá trị khi key đã có mapping.
- `putIfAbsent(key, value)` cài mapping nếu key chưa có.

Các phương thức này hữu ích cho cập nhật một mapping theo điều kiện. Tuy nhiên, nếu invariant liên quan nhiều key hoặc nhiều collection, ConcurrentMap không tự biến các thao tác đó thành transaction.

Từ Java 8, `ConcurrentHashMap` và `ConcurrentMap` còn có các phương thức như `computeIfAbsent`, `compute`, `merge` và `computeIfPresent`. Chúng hữu ích cho cập nhật mapping theo key trong một thao tác được đồng bộ theo hợp đồng API. Mapping function nên ngắn, không blocking và không tự cập nhật lại cùng map theo cách gây đệ quy hoặc deadlock.

## 12. Bộ đếm và accumulator: đừng dùng get rồi put để tăng số

Đoạn sau có race:

~~~java
Integer current = counts.get(key);
counts.put(key, Integer.valueOf(current.intValue() + 1));
~~~

Hai thread có thể đọc cùng một giá trị và ghi đè kết quả của nhau. Dùng ConcurrentHashMap không làm phép đọc-sửa-ghi này trở thành atomic.

Nếu cần bộ đếm chính xác cho từng key, có thể lưu `AtomicLong`:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class KeyedCounter {
    private final ConcurrentHashMap<String, AtomicLong> counters =
            new ConcurrentHashMap<String, AtomicLong>();

    public long increment(String key) {
        AtomicLong counter = counters.get(key);

        if (counter == null) {
            AtomicLong candidate = new AtomicLong();
            AtomicLong existing =
                    counters.putIfAbsent(key, candidate);
            counter = (existing == null) ? candidate : existing;
        }

        return counter.incrementAndGet();
    }
}
~~~

Đây là mẫu tương thích với API ConcurrentHashMap/AtomicLong cơ bản. Nó dùng putIfAbsent để chọn một counter duy nhất cho key; mọi thread sau đó tăng cùng AtomicLong.

Trong Java 8+, `computeIfAbsent` có thể viết gọn phần khởi tạo mapping:

~~~java
AtomicLong counter = counters.computeIfAbsent(
        key, new java.util.function.Function<String, AtomicLong>() {
            public AtomicLong apply(String value) {
                return new AtomicLong();
            }
        });
long result = counter.incrementAndGet();
~~~

Với thống kê có nhiều thread cập nhật và không cần đọc tức thời nhất quán ở mọi lần tăng, `LongAdder` thường có throughput tốt hơn AtomicLong khi contention cao. Nó được đọc bằng `sum()`; kết quả sum trong lúc cập nhật đồng thời không phải snapshot nguyên tử toàn cục. Chọn theo semantics, không chỉ theo benchmark.

Lưu ý rằng object value bên trong ConcurrentHashMap phải tự thread-safe nếu nhiều thread cùng sửa nó. Map bảo vệ mapping key → value, không tự bảo vệ các field mutable của value.

## 13. Khi cần invariant nhiều thao tác, dùng khóa ở phạm vi nghiệp vụ

Concurrent collection chỉ bảo đảm những thao tác mà API công bố. Ví dụ, thao tác “kiểm tra số dư rồi trừ tiền” gồm nhiều bước và phải bảo vệ như một đơn vị. Việc lưu account trong ConcurrentHashMap không tự làm quy trình đó nguyên tử.

Một lựa chọn là dùng khóa theo account hoặc một cấu trúc quản lý đồng bộ riêng:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantLock;

public final class AccountRegistry {
    private final ConcurrentHashMap<String, Account> accounts =
            new ConcurrentHashMap<String, Account>();
    private final ConcurrentHashMap<String, ReentrantLock> locks =
            new ConcurrentHashMap<String, ReentrantLock>();

    public boolean withdraw(String id, long amount) {
        ReentrantLock lock = lockFor(id);
        lock.lock();
        try {
            Account account = accounts.get(id);
            if (account == null || account.balance() < amount) {
                return false;
            }
            account.debit(amount);
            return true;
        } finally {
            lock.unlock();
        }
    }

    private ReentrantLock lockFor(String id) {
        ReentrantLock lock = locks.get(id);
        if (lock == null) {
            ReentrantLock candidate = new ReentrantLock();
            ReentrantLock existing = locks.putIfAbsent(id, candidate);
            lock = (existing == null) ? candidate : existing;
        }
        return lock;
    }

    public interface Account {
        long balance();
        void debit(long amount);
    }
}
~~~

Ví dụ minh họa khóa theo key; triển khai production còn cần quản lý vòng đời lock, tránh xóa lock khi thread khác đang giữ/tham chiếu, xác thực amount và xác định semantics khi nhiều account phải cập nhật cùng transaction.

Nếu cần bảo vệ toàn bộ collection cùng một invariant, có thể dùng `ReentrantReadWriteLock`: nhiều reader có thể giữ read lock đồng thời, writer cần write lock độc quyền. Mọi đường truy cập phải tuân thủ cùng lock; chỉ khóa writer mà để reader đọc ngoài khóa thì không đủ. Với read-mostly và dữ liệu nhỏ, snapshot immutable được publish qua volatile reference đôi khi đơn giản hơn.

## 14. Thứ tự cần giữ: chọn đúng semantics

“Có thứ tự” có nhiều nghĩa khác nhau:

| Yêu cầu | Cấu trúc phù hợp | Điều không được suy diễn |
| --- | --- | --- |
| Thứ tự theo key tăng/giảm | ConcurrentSkipListMap/Set | Không phải thứ tự insertion |
| FIFO theo enqueue | ConcurrentLinkedQueue, ArrayBlockingQueue, LinkedBlockingQueue | Không bảo đảm thứ tự hoàn tất xử lý khi nhiều consumer |
| Thứ tự theo priority | PriorityBlockingQueue | Không phải FIFO; phần tử cùng priority có thể không có thứ tự ổn định |
| Thứ tự theo index | CopyOnWriteArrayList | Iterator là snapshot, không phản ánh cập nhật sau khi tạo |
| Không cần thứ tự | ConcurrentHashMap | Iteration order không ổn định và không được cam kết |

Ví dụ, một queue FIFO với ba consumer có thể dequeue A rồi B rồi C, nhưng consumer xử lý C nhanh hơn A và hoàn tất trước. Nếu nghiệp vụ yêu cầu thứ tự hoàn tất, cần một consumer tuần tự, partition theo key hoặc cơ chế sequence/commit ở tầng xử lý.

ConcurrentHashMap không thể thay LinkedHashMap nếu nghiệp vụ yêu cầu insertion order. Nếu cần vừa insertion order vừa concurrent updates, hãy xác định rõ hợp đồng và cân nhắc cấu trúc chuyên biệt hoặc khóa bảo vệ map thường; không tự ghép một map đồng thời với list thứ tự mà không có giao thức đồng bộ giữa hai cấu trúc.

## 15. Quy tắc null và giá trị mutable

Nhiều concurrent map và queue cấm null:

- ConcurrentHashMap không chấp nhận null key hoặc null value.
- ConcurrentSkipListMap không chấp nhận null key/value.
- ConcurrentLinkedQueue và các BlockingQueue chuẩn không chấp nhận null element.
- CopyOnWriteArrayList và CopyOnWriteArraySet có thể chứa null theo semantics collection của chúng.

Việc cấm null ở map/queue giúp phân biệt “không có mapping/phần tử” với một giá trị null hợp lệ. Ví dụ, `ConcurrentHashMap.get(key)` trả null có thể được hiểu là không có mapping cho key.

Không nên dùng null như tín hiệu “chưa tải” trong concurrent map. Dùng một trạng thái/holder riêng, Future hoặc một kiểu kết quả biểu diễn rõ ràng. Với value mutable, hãy nhớ:

- ConcurrentHashMap bảo vệ cấu trúc map và các thao tác mapping theo hợp đồng.
- AtomicReference/AtomicLong bảo vệ thao tác trên chính biến atomic.
- Một object value có nhiều field cần invariant riêng vẫn cần synchronization.
- CopyOnWriteArrayList snapshot chỉ cố định mảng tham chiếu, không đóng băng trạng thái bên trong object được tham chiếu.

Nếu list chứa object mutable rồi một thread sửa object đó, reader đang duyệt snapshot vẫn có thể thấy thay đổi nội bộ object theo quan hệ bộ nhớ của object đó. Snapshot iterator không phải deep copy.

## 16. Ma trận chọn theo tỷ lệ đọc/ghi và ordering

| Read/write profile | Ordering | Gợi ý ban đầu | Vì sao |
| --- | --- | --- | --- |
| Đọc nhiều, ghi ít | Không cần thứ tự, lookup theo key | ConcurrentHashMap | Phù hợp map chia sẻ đọc/ghi hỗn hợp |
| Đọc cực nhiều, danh sách nhỏ, ghi hiếm | Giữ index order và snapshot khi duyệt | CopyOnWriteArrayList | Reader duyệt snapshot không cần khóa ngoài |
| Đọc nhiều, set nhỏ, cập nhật hiếm | Set, snapshot iteration | CopyOnWriteArraySet | Đơn giản cho registry ít thay đổi |
| Đọc/ghi hỗn hợp, cần sorted key/range query | Sorted order | ConcurrentSkipListMap/Set | Ordering là chức năng cốt lõi |
| Producer/consumer nhiều, không cần blocking | FIFO | ConcurrentLinkedQueue | Handoff không chờ, nhưng không có capacity limit |
| Producer/consumer cần chờ khi rỗng/đầy | FIFO và bounded | ArrayBlockingQueue hoặc LinkedBlockingQueue(capacity) | Có backpressure |
| Cập nhật liên tục cùng key | Không cần thứ tự | ConcurrentHashMap + atomic value/compute | Giảm lost update bằng thao tác nguyên tử phù hợp |
| Nhiều thao tác phải nhất quán cùng lúc | Bất kỳ ordering cần thiết | Collection + lock/transaction phù hợp | Concurrent collection không tạo transaction đa thao tác |

Hãy xem đây là short-list để benchmark. Ví dụ, ConcurrentHashMap có thể phù hợp hơn ConcurrentSkipListMap khi lookup chiếm đa số và ordering không cần; nhưng nếu range query là yêu cầu chính, chi phí sort-list sau mỗi lần đọc có thể đắt hơn việc duy trì sorted map.

## 17. Benchmark theo workload thật, không chỉ đo get()

Một benchmark chỉ chạy nhiều lần get() trên một map đã khởi tạo không đủ để chọn collection cho hệ thống có writer. Cần mô phỏng phân bố tải thực tế:

1. **Read/write ratio:** thử nhiều mức, ví dụ 99/1, 90/10, 70/30 và 50/50.
2. **Thread count:** kiểm tra từ ít thread đến mức concurrency production dự kiến.
3. **Key distribution:** uniform hay có một vài hot key; hot key có thể làm contention tăng mạnh.
4. **Collection size:** thử quy mô gần dữ liệu production, kể cả tăng trưởng.
5. **Operation mix:** get, put, remove, iteration, range query, contains và compound update.
6. **Ordering:** đo chi phí duy trì sorted order hoặc snapshot copy nếu ứng dụng thực sự cần.
7. **Latency percentiles:** p50/p95/p99 và maximum, không chỉ throughput trung bình.
8. **Allocation/GC:** CopyOnWrite có thể tạo nhiều mảng mới; queue/map cũng có allocation profile riêng.
9. **Backpressure:** đo producer wait/rejection và queue depth khi consumer chậm.
10. **Warm-up:** JIT và GC khiến kết quả giai đoạn đầu khác trạng thái ổn định.

Với Java, dùng JMH để benchmark microbenchmark có kiểm soát khi cần so sánh cấu trúc. Tránh tự viết vòng lặp đơn giản rồi lấy thời gian wall-clock vì JIT có thể tối ưu code, dead-code elimination và warm-up làm kết quả sai lệch. Benchmark phải kiểm tra kết quả và dùng dữ liệu đại diện; cuối cùng vẫn cần đo trong ứng dụng dưới tải tích hợp.

## 18. Những lỗi chọn collection thường gặp

| Lựa chọn sai | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Dùng CopyOnWriteArrayList cho danh sách cập nhật liên tục | Copy mảng và allocation lớn | Chọn cấu trúc concurrent phù hợp với write rate |
| Dùng ConcurrentHashMap nhưng yêu cầu key sorted | Không có thứ tự key được bảo đảm | Dùng ConcurrentSkipListMap |
| Dùng ConcurrentLinkedQueue làm bounded buffer | Queue có thể tăng không giới hạn | Dùng BlockingQueue bounded hoặc admission control |
| Dùng PriorityBlockingQueue nhưng mong FIFO | Task được lấy theo priority | Chọn FIFO queue hoặc bổ sung sequence semantics |
| Dùng get rồi put để tăng counter | Lost update | AtomicLong/LongAdder hoặc compute phù hợp |
| Nghĩ weakly consistent iterator là snapshot | Báo cáo có thể thấy thay đổi trong lúc duyệt | Copy snapshot hoặc đồng bộ hóa nếu cần điểm nhất quán |
| Nghĩ CopyOnWrite snapshot deep-copy object | Field bên trong object vẫn có thể thay đổi | Dùng object immutable hoặc đồng bộ riêng |
| Chỉ bảo vệ map nhưng không bảo vệ value mutable | Race trong object value | Dùng atomic/lock cho trạng thái bên trong |
| Dùng size() của ConcurrentLinkedQueue để admission control | Giá trị tốn kém và có thể cũ ngay lập tức | Dùng bounded queue/permit/counter có giao thức rõ |
| Nghĩ concurrent collection tạo transaction nhiều key | Invariant nghiệp vụ có thể bị phá vỡ | Dùng lock, transaction hoặc thiết kế partition |
| Chọn collection chỉ bằng tỷ lệ đọc/ghi | Bỏ qua ordering, iteration, memory và failure | Xác định đủ workload trước benchmark |

## 19. Bài tập tình huống

Một dịch vụ có ba cấu trúc dữ liệu chia sẻ:

- Registry 40 listener; listener được đăng ký hoặc gỡ hiếm khi, nhưng mỗi sự kiện phải duyệt toàn bộ listener.
- Cache 500.000 key; nhiều thread đọc và cập nhật mapping, không cần thứ tự.
- Hàng đợi 10.000 job; producer có thể nhanh hơn consumer và cần bị chặn hoặc từ chối khi quá tải.

**Câu hỏi:**

1. Collection nào phù hợp cho listener registry? Vì sao?
2. Collection nào phù hợp cho cache? Nếu value là bộ đếm tăng đồng thời thì cần thêm gì?
3. Collection nào phù hợp cho job queue để giới hạn backlog?
4. Nếu cache cần truy vấn tất cả key trong một khoảng, lựa chọn map có thay đổi không?
5. Nếu listener iterator được tạo trước khi một listener mới đăng ký, iterator đó có nhìn thấy listener mới không?
6. Nếu ba consumer cùng lấy job FIFO, có thể bảo đảm job hoàn tất theo thứ tự enqueue không?
7. Vì sao queue size thấp không nhất thiết có nghĩa hệ thống ít job đang xử lý?
8. Nếu cần snapshot nhất quán của toàn bộ cache để xuất báo cáo, weakly consistent iterator có đủ không?

### Đáp án định hướng

1. CopyOnWriteArrayList hoặc CopyOnWriteArraySet tùy có cần phần tử trùng hay không; 40 listener và write hiếm phù hợp read-mostly.
2. ConcurrentHashMap; nếu value là counter, dùng AtomicLong/LongAdder hoặc cập nhật nguyên tử phù hợp. ConcurrentHashMap không tự làm object value thread-safe.
3. ArrayBlockingQueue hoặc LinkedBlockingQueue với capacity 10.000; chọn put/offer timeout để thể hiện backpressure.
4. Có thể chuyển sang ConcurrentSkipListMap nếu range query và sorted key là yêu cầu thường xuyên; cân nhắc chi phí cập nhật.
5. Không với CopyOnWrite iterator đã tạo trước đó; iterator duyệt snapshot cũ.
6. Không. Queue có thể dequeue theo FIFO nhưng nhiều consumer xử lý và hoàn tất không theo cùng thứ tự.
7. Job có thể đã được dequeue và nằm trong các batch/task đang in-flight; cần đo queue depth cùng active/in-flight work.
8. Không. Cần snapshot/copy được tạo dưới giao thức đồng bộ hoặc một cơ chế snapshot nhất quán khác.

## 20. Checklist trước khi chốt collection

1. **Đo tỷ lệ đọc/ghi:** tỷ lệ trung bình và burst có khác nhau không?
2. **Xác định ordering:** FIFO, sorted key, index, insertion hay không cần thứ tự?
3. **Chọn kiểu dữ liệu:** map, set, list hay queue phản ánh đúng thao tác nghiệp vụ?
4. **Định nghĩa iteration:** snapshot hay weakly consistent có đáp ứng yêu cầu không?
5. **Xác định atomicity:** thao tác một key hay invariant nhiều key/nhiều field?
6. **Kiểm tra value:** object mutable bên trong có thread-safe không?
7. **Giới hạn memory:** collection, queue, snapshot và in-flight data có bound không?
8. **Backpressure:** producer xử lý thế nào khi consumer chậm?
9. **Null semantics:** API có cấm null và ứng dụng có đang dựa vào null làm trạng thái không?
10. **Ordering khi xử lý:** thứ tự dequeue có đủ hay cần thứ tự hoàn tất/commit?
11. **Contention:** có hot key hoặc writer tập trung vào cùng một vùng dữ liệu không?
12. **Benchmark:** đã đo operation mix, thread count, key distribution, allocation và latency percentile chưa?
13. **Vận hành:** có metrics queue depth, update rate, retry, rejection và GC không?
14. **Baseline Java:** API dùng có nằm trong phiên bản JDK runtime mục tiêu không?

Chọn concurrent collection là chọn hợp đồng về truy cập, thứ tự và cách quan sát dữ liệu khi nhiều thread hoạt động cùng lúc. ConcurrentHashMap phù hợp cho map đọc/ghi hỗn hợp không cần thứ tự; skip-list dành cho sorted key và range query; copy-on-write phù hợp danh sách/set read-mostly cần snapshot iterator; queue đồng thời phục vụ producer-consumer, trong đó BlockingQueue bounded giúp tạo backpressure. Khi thao tác nghiệp vụ vượt quá phạm vi nguyên tử mà collection cung cấp, hãy bổ sung lock hoặc transaction ở đúng phạm vi. Cuối cùng, benchmark với workload đại diện để xác nhận lựa chọn trong Java hiện đại.
