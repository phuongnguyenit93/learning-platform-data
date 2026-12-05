# Iterator nhất quán yếu và giới hạn ảnh chụp trạng thái

## 1. Vì sao iterator của collection đồng thời có semantics khác?

Khi một thread duyệt collection trong lúc thread khác thêm, xóa hoặc thay đổi phần tử, iterator thông thường có thể phát hiện sửa đổi cấu trúc và ném `ConcurrentModificationException`. Với collection được thiết kế cho truy cập đồng thời như `ConcurrentHashMap` hoặc `ConcurrentLinkedQueue`, việc vừa duyệt vừa cập nhật là tình huống được hỗ trợ.

Các collection đồng thời cung cấp những semantics iterator khác nhau. Hai nhóm quan trọng là:

- **Weakly consistent iterator (iterator nhất quán yếu):** có thể duyệt trong khi collection thay đổi; không ném `ConcurrentModificationException` chỉ vì cập nhật đồng thời. Iterator có thể phản ánh một số thay đổi xảy ra sau khi iterator được tạo, nhưng không phải snapshot cố định tại một thời điểm.
- **Snapshot iterator (iterator ảnh chụp):** duyệt một phiên bản trạng thái được chụp tại thời điểm tạo iterator. Những thay đổi cấu trúc sau đó không xuất hiện trong lượt duyệt hiện tại.

Sự khác biệt quyết định cách viết code. Nếu chỉ cần quan sát an toàn khi cập nhật đồng thời, weak consistency thường phù hợp. Nếu cần lượt duyệt ổn định, không đổi giữa chừng, snapshot iterator có lợi thế. Nếu nghiệp vụ cần một snapshot nhất quán của nhiều thao tác hoặc nhiều collection, cả hai loại iterator trên đều chưa chắc đủ.

Bài này tập trung vào các API đồng thời còn được dùng trong Java hiện đại, đặc biệt `ConcurrentHashMap`, `ConcurrentLinkedQueue` và `CopyOnWriteArrayList`.

## 2. Ba kiểu iterator cần phân biệt

| Kiểu | Ví dụ | Khi collection thay đổi trong lúc duyệt | Có thể ném ConcurrentModificationException do sửa đổi đồng thời? |
|---|---|---|---|
| Fail-fast | `ArrayList`, `HashMap` thông thường | Thường phát hiện một số sửa đổi cấu trúc và báo lỗi | Có thể; cơ chế chỉ best-effort |
| Weakly consistent | `ConcurrentHashMap`, `ConcurrentLinkedQueue`, `ConcurrentSkipListMap` | Có thể quan sát một phần cập nhật; không cố định ở một thời điểm | Không chỉ vì cập nhật đồng thời |
| Snapshot | `CopyOnWriteArrayList` | Lượt duyệt tiếp tục trên mảng tại thời điểm tạo iterator | Không do cập nhật cấu trúc sau khi iterator được tạo |

Cần nhớ hai giới hạn:

1. **Fail-fast không phải cơ chế đồng bộ.** Nó chủ yếu giúp phát hiện lỗi lập trình; không biến `ArrayList` hoặc `HashMap` thành thread-safe.
2. **Weakly consistent không có nghĩa là snapshot nhất quán.** Iterator an toàn khi cập nhật đồng thời nhưng có thể thấy trạng thái pha trộn theo tiến trình duyệt.

## 3. Fail-fast iterator: cảnh báo, không phải bảo đảm đồng bộ

Ví dụ với `ArrayList`:

```java
List<String> names = new ArrayList<String>();
names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

names.add("Chi"); // Sửa đổi cấu trúc ngoài iterator.
System.out.println(iterator.next()); // Có thể ném ConcurrentModificationException.
```

Các collection như `ArrayList` dùng cơ chế phát hiện sửa đổi để iterator có thể ném `ConcurrentModificationException` khi phát hiện cấu trúc đã thay đổi ngoài iterator.

Tuy nhiên, tài liệu Java nhấn mạnh fail-fast chỉ được bảo đảm theo kiểu best-effort. Trong môi trường nhiều thread không đồng bộ, không thể dựa vào exception để phát hiện mọi race condition. Có thể có sửa đổi không bị phát hiện; cũng không nên bắt exception rồi tiếp tục xem collection như thể đã an toàn.

Nếu cần duyệt một `ArrayList` trong khi thread khác ghi, hãy đồng bộ tất cả truy cập bằng cùng một lock hoặc dùng collection đồng thời phù hợp với workload.

## 4. Weakly consistent iterator nghĩa là gì?

Iterator nhất quán yếu được thiết kế để tiến hành duyệt trong khi collection có thể được cập nhật bởi thread khác. Nó có các đặc điểm:

- Không yêu cầu khóa toàn bộ collection trong suốt lượt duyệt.
- Không ném `ConcurrentModificationException` chỉ vì thread khác thêm, xóa hoặc cập nhật phần tử.
- Có thể phản ánh trạng thái tại một thời điểm trong hoặc sau khi iterator được tạo, tùy hợp đồng của collection.
- Không bảo đảm nhìn thấy mọi thay đổi xảy ra sau thời điểm tạo iterator.
- Không bảo đảm toàn bộ lượt duyệt tương ứng với một snapshot duy nhất.
- Iterator được thiết kế để một thread sử dụng; bản thân collection thread-safe không có nghĩa một iterator nên được chia sẻ tùy tiện giữa nhiều thread.

Ví dụ:

```java
ConcurrentHashMap<Integer, String> statuses =
        new ConcurrentHashMap<Integer, String>();

statuses.put(1, "READY");
statuses.put(2, "RUNNING");

Iterator<Map.Entry<Integer, String>> iterator =
        statuses.entrySet().iterator();

statuses.put(3, "WAITING");
statuses.remove(1);

while (iterator.hasNext()) {
    Map.Entry<Integer, String> entry = iterator.next();
    System.out.println(entry.getKey() + "=" + entry.getValue());
}
```

Lượt duyệt không bị hỏng chỉ vì map thay đổi đồng thời. Tuy nhiên, không thể viết bài kiểm thử yêu cầu iterator luôn phải thấy key 3 hoặc luôn phải bỏ key 1 trong mọi lịch chạy. Hợp đồng weakly consistent cho phép iterator phản ánh một phần cập nhật, không hứa một ảnh chụp chính xác.

## 5. ConcurrentHashMap: iterator không khóa toàn bộ map

`ConcurrentHashMap` là lựa chọn phổ biến khi nhiều thread cần đọc và cập nhật một map. Iterator của các view như `keySet()`, `values()` và `entrySet()` là weakly consistent.

Ví dụ duyệt key:

```java
ConcurrentHashMap<String, Integer> counters =
        new ConcurrentHashMap<String, Integer>();

counters.put("login", 10);
counters.put("search", 20);

for (String key : counters.keySet()) {
    Integer value = counters.get(key);
    System.out.println(key + ": " + value);
}
```

Thread khác có thể thêm hoặc xóa key trong khi vòng lặp đang chạy. Iterator không yêu cầu khóa toàn bộ map; nó có thể quan sát một phần thay đổi theo thời điểm và cách duyệt.

**Không suy ra rằng iterator đã khóa map hoặc đang duyệt một snapshot.** Nếu cần tính toán một invariant trên toàn bộ mapping tại một thời điểm, phải thiết kế cơ chế đồng bộ hoặc snapshot ở tầng ứng dụng.

## 6. ConcurrentLinkedQueue: duyệt hàng đợi trong khi producer/consumer hoạt động

`ConcurrentLinkedQueue` là queue FIFO không chặn, hỗ trợ nhiều producer và consumer. Iterator của nó cũng weakly consistent.

```java
ConcurrentLinkedQueue<String> events =
        new ConcurrentLinkedQueue<String>();

events.offer("created");
events.offer("validated");

Iterator<String> iterator = events.iterator();

events.offer("persisted");
events.poll();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
```

Iterator có thể phản ánh một số thay đổi được thực hiện sau khi nó được tạo. Nó không phải bản chụp cố định của toàn bộ queue tại một thời điểm duy nhất.

Nếu nghiệp vụ cần xử lý mỗi event đúng một lần, không dùng iterator như cơ chế claim công việc. Hãy dùng thao tác lấy phần tử như `poll()` hoặc một giao thức consumer phù hợp. Iterator là công cụ quan sát/duyệt, không phải giao thức phân phối task.

## 7. Snapshot iterator của CopyOnWriteArrayList

`CopyOnWriteArrayList` dùng chiến lược copy-on-write: mỗi thao tác thực sự làm thay đổi list tạo một mảng mới chứa trạng thái cập nhật, sau đó công bố mảng mới. Iterator giữ tham chiếu tới mảng tại thời điểm iterator được tạo.

```java
CopyOnWriteArrayList<String> listeners =
        new CopyOnWriteArrayList<String>();

listeners.add("audit");
listeners.add("metrics");

Iterator<String> snapshot = listeners.iterator();

listeners.add("tracing");
listeners.remove("audit");

while (snapshot.hasNext()) {
    System.out.println(snapshot.next());
}
```

Lượt duyệt trên iterator cũ vẫn thấy `audit` và `metrics`; nó không thấy `tracing` và không mất `audit` do hai thao tác ghi xảy ra sau khi iterator được tạo. Iterator mới sẽ duyệt mảng mới.

Đây là snapshot iterator theo cấu trúc của list. Nó hữu ích khi:

- Lượt đọc/duyệt xảy ra thường xuyên.
- Số lần ghi tương đối ít.
- Muốn listener có thể đăng ký/hủy đăng ký trong khi một thread đang phát sự kiện.
- Muốn lượt duyệt hiện tại ổn định mà không giữ khóa trong toàn bộ callback.

## 8. Snapshot iterator là snapshot nông, không phải bản sao sâu

`CopyOnWriteArrayList` chụp **mảng tham chiếu phần tử**, không clone từng object bên trong.

```java
final class JobStatus {
    private volatile String state;

    JobStatus(String state) {
        this.state = state;
    }

    String getState() {
        return state;
    }

    void setState(String state) {
        this.state = state;
    }
}

CopyOnWriteArrayList<JobStatus> jobs =
        new CopyOnWriteArrayList<JobStatus>();

final JobStatus job = new JobStatus("QUEUED");
jobs.add(job);

Iterator<JobStatus> snapshot = jobs.iterator();

Thread updater = new Thread(new Runnable() {
    @Override
    public void run() {
        job.setState("RUNNING");
    }
});
updater.start();
updater.join(); // Đoạn này nằm trong method khai báo throws InterruptedException.

JobStatus observed = snapshot.next();
System.out.println(observed.getState()); // RUNNING
```

Iterator cũ vẫn giữ tham chiếu tới cùng object `job`. Thay đổi field của object không phải thay đổi cấu trúc list nên snapshot iterator không tạo bản sao của trạng thái object. Trong ví dụ, `join()` cũng tạo quan hệ happens-before cho lần đọc sau; trường `volatile` còn minh họa lựa chọn phù hợp nếu field được đọc/ghi đồng thời mà không có join tương ứng.

Trong ví dụ, field `state` là `volatile` để minh họa việc công bố thay đổi field giữa các thread. Nếu field mutable không có volatile, lock, atomic hoặc cơ chế đồng bộ phù hợp, snapshot iterator không tự bảo đảm visibility cho thay đổi đó.

Do vậy cần phân biệt:

- Snapshot **membership/order** của các tham chiếu trong list.
- Snapshot **trạng thái bên trong** từng object.

Copy-on-write chỉ giải quyết phần thứ nhất.

## 9. Các thao tác sửa đổi qua snapshot iterator

Iterator của `CopyOnWriteArrayList` là snapshot và không hỗ trợ các thao tác sửa đổi qua iterator như `remove()`, `set()` hoặc `add()`. Những thao tác này ném `UnsupportedOperationException`.

```java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<String>();

names.add("An");
names.add("Binh");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if ("An".equals(name)) {
        // iterator.remove(); // UnsupportedOperationException
        names.remove(name);   // Ghi qua list, tạo mảng mới
    }
}
```

Ghi trực tiếp qua list không làm thay đổi snapshot của iterator đang chạy. Iterator hiện tại vẫn duyệt phiên bản cũ; iterator được tạo sau đó mới thấy phiên bản mới.

Nếu cần xóa nhiều phần tử theo điều kiện, hãy cân nhắc chi phí copy-on-write: mỗi thao tác ghi riêng có thể tạo một mảng mới. Một loạt xóa trên list lớn có thể tốn nhiều bản sao hơn so với cấu trúc mutable thông thường được bảo vệ bằng lock.

## 10. So sánh chi phí và workload

| Đặc điểm | ConcurrentHashMap / ConcurrentLinkedQueue | CopyOnWriteArrayList |
|---|---|---|
| Iterator | Weakly consistent | Snapshot |
| Ghi đồng thời | Hỗ trợ cập nhật đồng thời theo hợp đồng collection | Mỗi lần ghi tạo bản sao mảng mới |
| Chi phí đọc/duyệt | Phù hợp truy cập đồng thời thường xuyên | Rất phù hợp đọc/duyệt thường xuyên |
| Chi phí ghi | Phụ thuộc cấu trúc và tranh chấp | Thường O(n) do sao chép mảng |
| Thay đổi sau khi iterator tạo | Có thể được phản ánh một phần | Không xuất hiện trong iterator cũ |
| Phù hợp | Map/cache/counter/queue thay đổi thường xuyên | Danh sách listener/cấu hình đọc nhiều, ghi ít |

Không có lựa chọn tốt nhất cho mọi workload. Nếu list có hàng chục nghìn phần tử và bị ghi liên tục, copy-on-write có thể tạo nhiều allocation và GC pressure. Nếu list nhỏ, chủ yếu đọc và chỉ thỉnh thoảng cập nhật listener, snapshot iterator có thể đơn giản hơn khóa ngoài.

## 11. Weak consistency không phải là dữ liệu sai hoặc ngẫu nhiên

Weakly consistent không có nghĩa collection bị hỏng hoặc iterator trả phần tử tùy tiện. Nó có nghĩa API không cam kết một snapshot cố định trong lúc có cập nhật đồng thời.

Ví dụ, với `ConcurrentHashMap`:

- Các thao tác `put`, `remove`, `get` vẫn tuân theo hợp đồng thread-safe.
- Iterator có thể nhìn thấy một số cập nhật được thực hiện sau khi iterator bắt đầu.
- Một lượt duyệt không phải phép đọc nguyên tử của toàn bộ map.
- Không thể dựa vào thứ tự thời gian thực của các thread để dự đoán chính xác mọi entry được iterator nhìn thấy.

Hãy dùng iterator weakly consistent cho tác vụ như hiển thị trạng thái gần đúng, quét cache, xuất dữ liệu quan sát hoặc kiểm tra best-effort. Nếu cần kết quả chính xác cho quyết định nghiệp vụ, cần cơ chế mạnh hơn.

## 12. Thread-safe từng thao tác không đồng nghĩa snapshot toàn collection

Một collection đồng thời thường bảo đảm từng thao tác của nó an toàn khi nhiều thread truy cập. Nhưng nhiều thao tác nối tiếp không tự trở thành một transaction.

Ví dụ:

```java
ConcurrentHashMap<String, Integer> inventory =
        new ConcurrentHashMap<String, Integer>();

inventory.put("A", 10);
inventory.put("B", 20);

// Thread khác có thể cập nhật A và B giữa các lần đọc.
int a = inventory.get("A");
int b = inventory.get("B");

System.out.println(a + b);
```

Giá trị `a` và `b` có thể đến từ hai thời điểm khác nhau. Tổng được tính có thể không tương ứng với trạng thái map tại một thời điểm duy nhất.

Tương tự, duyệt toàn bộ `entrySet()` không phải snapshot transaction. Nếu nghiệp vụ cần tổng tồn kho nhất quán, invariant giữa nhiều key hoặc đối chiếu nhiều bản ghi tại một thời điểm, hãy dùng lock chung, immutable snapshot hoặc transaction ở tầng lưu trữ phù hợp.

## 13. size(), isEmpty() và aggregate status trong lúc cập nhật

Với `ConcurrentHashMap`, các phương thức tổng hợp như `size()`, `isEmpty()` và `containsValue()` có thể hữu ích để giám sát/ước lượng trong khi map thay đổi, nhưng không nên dùng làm điều kiện điều khiển cần một trạng thái nhất quán.

Ví dụ không an toàn về logic nghiệp vụ:

```java
if (map.size() < 1000) {
    map.put(key, value);
}
```

Nhiều thread có thể cùng đọc size nhỏ hơn 1000 rồi cùng thêm mapping, vượt giới hạn. Đây là lỗi check-then-act: hai thao tác riêng không phải một phép kiểm tra và cập nhật nguyên tử.

Nếu cần giới hạn dung lượng hoặc đảm bảo uniqueness, dùng một cơ chế phối hợp rõ ràng như semaphore, lock, hoặc atomic per-key operation phù hợp. `ConcurrentHashMap.putIfAbsent` bảo đảm thao tác thêm nếu key chưa có là nguyên tử theo key; nó không tạo transaction cho giới hạn tổng size.

Với `ConcurrentLinkedQueue`, `size()` cần duyệt các node và có thể không phản ánh chính xác số phần tử nếu queue đang bị cập nhật đồng thời. Không gọi nó liên tục trên hot path để điều khiển admission hoặc phân phối công việc.

## 14. Tạo ArrayList từ concurrent collection có tạo snapshot nhất quán không?

Một cách thường thấy:

```java
List<Map.Entry<String, Integer>> copy =
        new ArrayList<Map.Entry<String, Integer>>(map.entrySet());
```

Cách này tạo một list riêng chứa các entry được quan sát trong quá trình copy. Nhưng nếu nguồn là view weakly consistent và map vẫn bị cập nhật, thao tác copy **không bảo đảm các entry tương ứng với một thời điểm duy nhất**.

Đây là một bản sao nông (shallow copy): container mới giữ các tham chiếu phần tử đã quan sát, không deep-copy từng object. Tương tự, chuyển traversal thành array bằng `toArray()` không tự biến quá trình đọc nguồn concurrent thành một transaction.

Nói cách khác:

- Sau khi copy hoàn tất, list đích không tự thay đổi khi map nguồn tiếp tục thay đổi.
- Nhưng nội dung được copy có thể đã được quan sát qua nhiều thời điểm trong lúc traversal.
- Nếu cần snapshot nguyên tử của map, phải phối hợp với tất cả writer bằng một lock chung hoặc dùng một thiết kế snapshot/version riêng.

Ngoài ra, entry và value có thể là object mutable. Copy list tham chiếu không tự deep-copy các object đó.

## 15. Tạo snapshot nhất quán bằng lock chung

Nếu mọi thread ghi và đọc đều tuân thủ cùng một lock, có thể tạo bản sao trong vùng khóa. Ví dụ đặt các thành phần sau trong một class:

```java
final class StateStore {
    private final Object stateLock = new Object();
    private final Map<String, Integer> state =
            new HashMap<String, Integer>();

    void update(String key, Integer value) {
        synchronized (stateLock) {
            state.put(key, value);
        }
    }

    Map<String, Integer> snapshot() {
        synchronized (stateLock) {
            return new HashMap<String, Integer>(state);
        }
    }
}
```

Snapshot được tạo trong khi lock ngăn các writer tuân thủ cùng lock thay đổi map. Sau khi thoát lock, caller có thể duyệt bản sao mà không giữ khóa.

Điều kiện bắt buộc: **tất cả writer phải dùng cùng lock**. Nếu một thread cập nhật map trực tiếp bên ngoài lock, tính nhất quán của snapshot không còn được bảo đảm.

Cách này phù hợp khi cần snapshot rõ ràng và tần suất cập nhật không quá cao. Nếu hệ thống yêu cầu cập nhật đồng thời cao, cân nhắc immutable state được công bố bằng một tham chiếu atomic hoặc một mô hình versioning được thiết kế kỹ.

## 16. Collections.synchronizedList không tự cung cấp iterator đồng thời

Wrapper `Collections.synchronizedList(list)` đồng bộ các thao tác riêng lẻ thông qua monitor của wrapper. Nhưng khi duyệt bằng iterator, caller vẫn phải đồng bộ trên chính list wrapper trong suốt lượt duyệt theo hướng dẫn API.

```java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<String>());

synchronizedNames.add("An");
synchronizedNames.add("Binh");

synchronized (synchronizedNames) {
    Iterator<String> iterator = synchronizedNames.iterator();

    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
```

Nếu thread khác thêm/xóa phần tử qua wrapper, nó phải lấy cùng monitor; vì caller giữ monitor trong lượt duyệt, thay đổi đó chờ đến khi duyệt xong.

Đây là một chiến lược khóa toàn lượt duyệt, khác với weakly consistent iterator của collection concurrent và snapshot iterator của copy-on-write. Không bỏ khối `synchronized` rồi kỳ vọng wrapper tự làm iterator an toàn khi duyệt.

## 17. Spliterator và Stream có giữ nguyên semantics nguồn không?

Stream không tự tạo snapshot của collection. Khi tạo stream từ một concurrent collection, cách traversal phụ thuộc vào spliterator của collection nguồn.

- Stream từ `ConcurrentHashMap` vẫn dựa trên traversal weakly consistent; parallel stream không biến toàn map thành snapshot nguyên tử.
- Stream từ `CopyOnWriteArrayList` sử dụng snapshot của mảng tại thời điểm tạo traversal.
- Stream từ `ArrayList` vẫn có những giới hạn fail-fast của nguồn khi có sửa đổi cấu trúc không đồng bộ.

Ví dụ:

```java
ConcurrentHashMap<String, Integer> map =
        new ConcurrentHashMap<String, Integer>();

map.put("A", 1);
map.put("B", 2);

map.entrySet().stream().forEach(entry ->
        System.out.println(entry.getKey() + "=" + entry.getValue()));
```

Không dùng parallel stream để giả định đã có một ảnh chụp trạng thái đồng nhất. Nếu pipeline tính toán invariant trên nhiều mapping, cần snapshot/lock trước khi tạo stream hoặc chọn một mô hình dữ liệu khác.

## 18. Safe publication của phần tử và giới hạn với mutable object

Concurrent collection có memory consistency guarantee: các hành động trong một thread trước khi đặt object vào concurrent collection happen-before các hành động sau khi thread khác truy cập hoặc lấy object đó khỏi collection theo hợp đồng package concurrency.

Điều này giúp công bố trạng thái đã khởi tạo trước khi thêm phần tử:

```java
final class TaskInfo {
    final String id;
    final int priority;

    TaskInfo(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }
}

ConcurrentLinkedQueue<TaskInfo> queue =
        new ConcurrentLinkedQueue<TaskInfo>();

// Producer
TaskInfo info = new TaskInfo("task-1", 5);
queue.offer(info);

// Consumer
TaskInfo received = queue.poll();
if (received != null) {
    System.out.println(received.id + ": " + received.priority);
}
```

Các trường final được khởi tạo trước khi object được công bố. Concurrent collection giúp truyền tham chiếu an toàn giữa producer và consumer theo memory consistency guarantee.

Tuy nhiên, nếu producer tiếp tục sửa mutable field sau khi `offer`, hoặc consumer sửa cùng object đồng thời, collection không tự đồng bộ các thay đổi đó. Hãy dùng immutable object, volatile, atomic hoặc lock theo nhu cầu.

## 19. Chọn collection theo yêu cầu consistency

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Map cập nhật đồng thời, traversal không cần snapshot | `ConcurrentHashMap` | Weakly consistent iterator |
| Queue producer/consumer đồng thời, không cần chặn | `ConcurrentLinkedQueue` | Weakly consistent traversal và thao tác queue concurrent |
| Danh sách đọc/duyệt nhiều, ghi ít, lượt duyệt cần ổn định | `CopyOnWriteArrayList` | Snapshot iterator |
| List thường cần duyệt cùng lúc writer | Lock chung hoặc synchronized wrapper với khóa ngoài khi duyệt | Tạo vùng loại trừ tương hỗ rõ ràng |
| Snapshot nhất quán của nhiều mapping | Lock chung hoặc immutable/versioned snapshot | Iterator weakly consistent không đủ |
| Giới hạn công việc cần xử lý đúng một lần | Queue consumer protocol, không dùng iterator để claim | Iterator chỉ duyệt, không claim task |

Hãy bắt đầu từ hợp đồng nhất quán mà nghiệp vụ cần, rồi mới chọn collection. Không nên chọn copy-on-write chỉ vì snapshot iterator nghe có vẻ an toàn hơn; chi phí ghi có thể rất cao.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi weakly consistent là snapshot | Tính toán từ trạng thái pha trộn | Dùng lock/versioned snapshot nếu cần một thời điểm nhất quán |
| Coi fail-fast là thread safety | Race condition vẫn xảy ra | Đồng bộ hoặc dùng concurrent collection |
| Bắt ConcurrentModificationException để retry | Không phát hiện được mọi sửa đổi đồng thời | Thiết kế đồng bộ đúng từ đầu |
| Nghĩ snapshot iterator deep-copy object | Field mutable vẫn có thể đổi | Dùng immutable element hoặc đồng bộ field |
| Chia sẻ cùng iterator cho nhiều thread | Iterator không được thiết kế để dùng đồng thời như vậy | Mỗi thread có traversal riêng hoặc phối hợp bằng lock |
| Dùng size() làm giới hạn nguyên tử | Nhiều thread có thể cùng vượt ngưỡng | Semaphore/lock/atomic protocol |
| Copy concurrent map rồi gọi đó là snapshot nguyên tử | Copy có thể quan sát nhiều thời điểm | Đồng bộ tất cả writer trong lúc copy |
| Nghĩ parallel stream tự snapshot | Pipeline vẫn theo semantics nguồn | Tạo snapshot nhất quán trước pipeline |
| Dùng CopyOnWriteArrayList cho ghi dày | Copy mảng gây allocation/GC lớn | Chọn concurrent list/queue hoặc lock phù hợp |
| Dùng iterator để claim task đúng một lần | Duyệt không loại phần tử/không claim | Dùng poll/take hoặc atomic state transition |

## 21. Bài thực hành

**Bối cảnh:** Một dịch vụ quản lý listener và trạng thái job. Listener thường xuyên được duyệt để phát sự kiện, trong khi có thể đăng ký/hủy đăng ký. Trạng thái job được cập nhật liên tục và cần quan sát gần nhất.

### Bài A — So sánh fail-fast và weakly consistent

1. Tạo `ArrayList`, lấy iterator rồi thêm phần tử ngoài iterator.
2. Thử gọi `next()` và quan sát khả năng nhận `ConcurrentModificationException`.
3. Lặp lại với `ConcurrentHashMap` và iterator của `entrySet()`.
4. Thêm/xóa key trong khi duyệt.
5. Giải thích vì sao không được khẳng định một kết quả traversal cố định.

### Bài B — Snapshot iterator của CopyOnWriteArrayList

1. Tạo list listener với hai phần tử.
2. Tạo iterator.
3. Thêm listener thứ ba và xóa listener thứ nhất.
4. Duyệt iterator cũ rồi tạo iterator mới.
5. So sánh kết quả và giải thích snapshot membership.

### Bài C — Snapshot nông

1. Tạo một object mutable có field trạng thái.
2. Đưa object vào CopyOnWriteArrayList rồi tạo iterator.
3. Thay đổi field object mà không thay đổi list.
4. Quan sát rằng iterator giữ cùng tham chiếu.
5. Bổ sung volatile/lock để bảo đảm visibility cho field khi có truy cập đa luồng.

### Bài D — Copy không phải snapshot nguyên tử

1. Tạo ConcurrentHashMap và một thread liên tục cập nhật hai key có quan hệ invariant.
2. Thread khác copy entrySet sang ArrayList.
3. Tìm trường hợp bản copy không phản ánh một trạng thái nghiệp vụ duy nhất.
4. Thêm lock chung cho cả writer và copier.
5. So sánh tính nhất quán và thời gian giữ lock.

### Bài E — Chọn collection cho listener

1. Benchmark workload đọc nhiều/ghi ít với CopyOnWriteArrayList.
2. So sánh với ArrayList được bảo vệ bằng lock chung.
3. Tăng tần suất đăng ký/hủy listener.
4. Đo allocation, throughput và latency.
5. Đề xuất cấu trúc phù hợp theo tỷ lệ đọc/ghi.

**Tiêu chí hoàn thành:** phân biệt đúng fail-fast, weakly consistent và snapshot; không nhầm snapshot nông với deep copy; hiểu traversal không phải transaction; chọn được cơ chế tạo snapshot nhất quán khi nghiệp vụ yêu cầu.

## 22. Ghi nhớ trọng tâm

- Fail-fast iterator của `ArrayList`/`HashMap` là cơ chế phát hiện lỗi best-effort, không phải đồng bộ.
- Weakly consistent iterator của `ConcurrentHashMap`, `ConcurrentLinkedQueue` có thể duyệt khi collection thay đổi và không ném `ConcurrentModificationException` chỉ vì cập nhật đồng thời.
- Weak consistency không bảo đảm thấy mọi thay đổi và không tạo snapshot tại một thời điểm duy nhất.
- `CopyOnWriteArrayList` tạo snapshot iterator dựa trên mảng tại thời điểm tạo iterator; thay đổi cấu trúc sau đó không xuất hiện trong lượt duyệt cũ.
- Snapshot của CopyOnWriteArrayList là snapshot nông: các object bên trong vẫn là tham chiếu chung.
- Thread-safe từng thao tác không đồng nghĩa nhiều lần đọc hoặc toàn bộ traversal là transaction.
- Copy concurrent collection sang list không tự tạo snapshot nguyên tử nếu writer vẫn hoạt động.
- Muốn snapshot nhất quán, tất cả writer và copier phải phối hợp bằng cùng lock hoặc dùng immutable/versioned snapshot.
- Stream và parallel stream giữ semantics traversal của nguồn; không tự biến weak consistency thành snapshot.
- Concurrent collections hỗ trợ safe publication của phần tử, nhưng không tự đồng bộ các mutable field được sửa sau khi publish.
- Chọn collection theo tỷ lệ đọc/ghi và mức consistency nghiệp vụ cần; snapshot ổn định có chi phí copy khi ghi.

### Tài liệu tham khảo chuẩn

- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE API — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html)
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html)
- [Java SE API — ArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ArrayList.html)
- [Java SE API — Collections.synchronizedList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#synchronizedList(java.util.List))
- [Java SE API — Iterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Iterator.html)
- [Java SE API — ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html)
- [Java SE API — java.util.concurrent package](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html)
