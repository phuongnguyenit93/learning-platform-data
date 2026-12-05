# Quan hệ công bố dữ liệu khi đưa phần tử vào collection đồng thời

## 1. Vì sao đưa một phần tử vào concurrent collection có ý nghĩa về bộ nhớ?

Trong ứng dụng nhiều luồng, một thread thường tạo và khởi tạo đối tượng rồi chuyển đối tượng đó cho thread khác xử lý. Ví dụ:

- Producer tạo một message, điền mã đơn hàng và nội dung, rồi đưa vào queue.
- Thread cấu hình tạo một snapshot cấu hình, rồi đặt snapshot vào `ConcurrentMap`.
- Thread khởi tạo listener rồi thêm listener vào `CopyOnWriteArrayList`.
- Một thread tạo kết quả công việc rồi đưa kết quả vào `ConcurrentLinkedQueue`.

Câu hỏi quan trọng là: khi thread nhận lấy được tham chiếu từ collection đồng thời, nó có nhìn thấy những phép ghi mà thread gửi đã thực hiện trước khi thêm phần tử hay không?

Các collection đồng thời trong `java.util.concurrent` có hợp đồng **memory-consistency**. Với những collection có quy định này, các hành động trong một thread xảy ra trước khi đưa phần tử vào collection tạo quan hệ *happens-before* với những hành động sau đó khi thread khác truy cập hoặc lấy phần tử ấy ra theo hợp đồng API.

Quan hệ này cho phép dùng concurrent collection như một cơ chế công bố đối tượng an toàn. Tuy nhiên, nó chỉ công bố các hành động đã xảy ra trước thao tác đưa phần tử vào. Những lần sửa đối tượng sau khi đã thêm vào collection vẫn cần cơ chế đồng bộ riêng.

Bài thuộc chương **Collection đồng thời** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa những nền tảng từ Java 5 vẫn còn áp dụng trong Java hiện đại, gồm collections, concurrency và Java Memory Model. Trọng tâm ở đây là hiểu quan hệ công bố dữ liệu khi dùng `ConcurrentMap`, `BlockingQueue`, `CopyOnWriteArrayList` và `ConcurrentLinkedQueue`.

## 2. Happens-before khi đưa phần tử vào collection

*Happens-before* là quan hệ thứ tự trong Java Memory Model. Nếu hành động A happens-before hành động B, các hiệu ứng bộ nhớ của A được bảo đảm có thể được quan sát theo thứ tự trước B.

Một số API concurrent collection định nghĩa rõ quan hệ này:

| Collection/API | Hành động công bố | Hành động nhận |
| --- | --- | --- |
| `ConcurrentMap` | Các hành động trước khi đặt một object làm key hoặc value | Các hành động sau khi thread khác truy cập hoặc loại bỏ object đó qua map |
| `BlockingQueue` | Các hành động trước khi đưa phần tử vào queue | Các hành động sau khi thread khác truy cập hoặc lấy phần tử ra |
| `CopyOnWriteArrayList` | Các hành động trước khi thêm phần tử | Các hành động sau khi thread khác truy cập hoặc loại bỏ phần tử |
| `ConcurrentLinkedQueue` | Các hành động trước khi thêm phần tử | Các hành động sau khi thread khác truy cập hoặc loại bỏ phần tử |

Ví dụ với map:

```text
Thread A                                  Thread B
--------                                  --------
Tạo Config
Gán endpoint
Gán timeout
    |
    v
map.put("primary", config)
    |                                         |
    |         happens-before                 |
    +----------------------------------------+
                                              |
                                      config = map.get("primary")
                                      Đọc endpoint
                                      Đọc timeout
```

Khi thread B lấy được value đã được thread A đưa vào map, các phép ghi hoàn tất trước `put` được công bố tới thread B theo hợp đồng memory-consistency của `ConcurrentMap`.

Điều này không phụ thuộc vào việc hai thread chạy trên cùng hay khác CPU. Đây là bảo đảm của mô hình bộ nhớ Java và implementation concurrent collection tuân thủ hợp đồng đó.

### 2.1. Collection đồng thời tạo điểm công bố

Ví dụ:

```java
ConcurrentMap<String, Config> configs =
        new ConcurrentHashMap<String, Config>();

Config config = new Config();
config.endpoint = "https://api.example";
config.timeoutMillis = 3000;

// Công bố sau khi trạng thái ban đầu đã được thiết lập.
configs.put("primary", config);
```

Thread đọc:

```java
Config observed = configs.get("primary");

if (observed != null) {
    System.out.println(observed.endpoint);
    System.out.println(observed.timeoutMillis);
}
```

Nếu `get` trả về đúng value đã được `put`, thread đọc có thể nhìn thấy các phép ghi trường đã thực hiện trước `put`.

Không nên diễn giải điều này thành việc `get` luôn phải trả về phần tử mới nhất bất kể thời điểm gọi. Nếu thread đọc truy cập trước khi thread ghi hoàn tất `put`, map có thể chưa chứa value. Quan hệ công bố áp dụng khi thread nhận truy cập được phần tử đã được công bố.

### 2.2. Quan hệ áp dụng cho trạng thái đã chuẩn bị trước khi thêm

Giả sử đối tượng chứa nhiều trường và tham chiếu tới các đối tượng con:

```java
Request request = new Request();
request.id = "REQ-100";
request.user = new User();
request.user.name = "Lan";
request.user.roles.add("REVIEWER");

queue.put(request);
```

Các hành động khởi tạo trước `put` được công bố tới thread lấy `request` ra khỏi queue theo hợp đồng của `BlockingQueue`, bao gồm trạng thái được thiết lập trước đó trong object graph mà request tham chiếu tới.

Điều kiện là producer không tiếp tục sửa các object đó đồng thời với consumer sau khi công bố. Nếu có sửa đổi sau `put`, những sửa đổi mới đó không tự động được bảo vệ bởi quan hệ công bố ban đầu.

## 3. Công bố an toàn không đồng nghĩa đối tượng tự thread-safe

Đây là ranh giới cần nắm chắc nhất.

Concurrent collection bảo vệ thao tác trên cấu trúc collection và cung cấp quan hệ công bố dữ liệu cho phần tử. Nó **không tự biến object được chứa thành object thread-safe**.

Ví dụ:

```java
final class MutableCounter {
    int value;
}

ConcurrentMap<String, MutableCounter> counters =
        new ConcurrentHashMap<String, MutableCounter>();

MutableCounter counter = new MutableCounter();
counter.value = 10;
counters.put("orders", counter);
```

Sau khi công bố, hai thread cùng lấy counter và tăng trường `value`:

```java
MutableCounter observed = counters.get("orders");
observed.value++;
```

Phép `value++` gồm đọc, cộng và ghi. Nếu nhiều thread thực hiện đồng thời, các thao tác có thể xen kẽ và làm mất lần tăng. Việc map an toàn luồng không làm phép tăng trên object bên trong trở thành atomic.

Cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Thread-safe collection | Các thao tác collection tuân thủ hợp đồng đồng thời |
| Safe publication | Thread nhận có thể quan sát trạng thái được thiết lập trước khi công bố |
| Thread-safe element | Các thao tác đồng thời trên chính object phần tử được bảo vệ đúng |
| Immutable object | Trạng thái quan sát được không thay đổi sau khi tạo |
| Atomic operation | Một thao tác được thực hiện như một đơn vị không thể bị xen giữa theo hợp đồng |

Một đối tượng có thể được công bố an toàn nhưng vẫn không an toàn nếu sau đó nhiều thread sửa nó mà không đồng bộ.

## 4. Trường hợp đúng: khởi tạo xong rồi mới đưa vào map

Dùng `ConcurrentHashMap` để công bố cấu hình:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class ServiceConfig {
    String endpoint;
    int timeoutMillis;
}

final class ConfigRegistry {
    private final ConcurrentMap<String, ServiceConfig> configs =
            new ConcurrentHashMap<String, ServiceConfig>();

    void publish() {
        ServiceConfig config = new ServiceConfig();
        config.endpoint = "https://orders.example";
        config.timeoutMillis = 2500;

        // Các phép ghi khởi tạo xảy ra trước khi công bố.
        configs.put("orders", config);
    }

    ServiceConfig find(String name) {
        return configs.get(name);
    }
}
```

Thread sử dụng:

```java
ServiceConfig config = registry.find("orders");

if (config != null) {
    connect(config.endpoint, config.timeoutMillis);
}
```

Nếu `find` lấy được value đã được `publish` đưa vào map, các giá trị đã gán trước `put` được công bố cho thread đọc.

Ví dụ dùng các trường không phải `final` để làm rõ vai trò của quan hệ công bố từ collection. Trong thiết kế thực tế, nếu cấu hình không thay đổi sau khi tạo, nên cân nhắc trường `final` và object bất biến để giảm rủi ro sửa đổi đồng thời.

### 4.1. Ví dụ chạy được với hai thread

Ví dụ sau dùng một latch chỉ để cho reader bắt đầu chờ trước khi writer công bố. Latch được mở **trước** phép `put`, nên nó không công bố các trường của `Config`; quan hệ công bố dữ liệu được minh họa bằng thao tác map.

Tạo tệp `ConcurrentPublicationDemo.java`:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.CountDownLatch;

public class ConcurrentPublicationDemo {

    static final class Config {
        String endpoint;
        int timeoutMillis;
    }

    public static void main(String[] args) throws InterruptedException {
        final ConcurrentMap<String, Config> configs =
                new ConcurrentHashMap<String, Config>();

        final CountDownLatch readerMayStart = new CountDownLatch(1);

        Thread reader = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    readerMayStart.await();

                    Config observed = null;
                    while (observed == null) {
                        observed = configs.get("primary");

                        if (observed == null) {
                            Thread.sleep(1);
                        }
                    }

                    System.out.println(observed.endpoint);
                    System.out.println(observed.timeoutMillis);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        reader.start();

        Config config = new Config();
        config.endpoint = "https://api.example";
        config.timeoutMillis = 3000;

        // Mở reader trước, rồi mới công bố Config qua map.
        readerMayStart.countDown();
        configs.put("primary", config);

        reader.join();
    }
}
```

Biên dịch và chạy:

```bash
javac ConcurrentPublicationDemo.java
java ConcurrentPublicationDemo
```

Kết quả:

```text
https://api.example
3000
```

Vòng lặp chỉ chờ tới khi map có value; `Thread.sleep(1)` tránh quay liên tục và đốt CPU. Khi `get` trả về value, thread đọc quan sát các phép ghi trước `put` theo hợp đồng của `ConcurrentHashMap`.

Ví dụ không chứng minh rằng map tự đánh thức reader hoặc đảm bảo reader luôn nhận được value trước một deadline. Nếu cần chờ sự kiện với điều kiện thời gian, dùng thêm cơ chế phối hợp như queue, latch hoặc timeout phù hợp.

## 5. Công bố phần tử qua BlockingQueue

`BlockingQueue` thường được dùng để chuyển dữ liệu từ producer sang consumer. Hợp đồng memory-consistency của queue quy định các hành động trước khi đưa phần tử vào queue happens-before các hành động sau khi thread khác truy cập hoặc lấy phần tử đó.

Producer:

```java
Message message = new Message();
message.id = "MSG-42";
message.payload = "Order accepted";

queue.put(message);
```

Consumer:

```java
Message received = queue.take();

System.out.println(received.id);
System.out.println(received.payload);
```

Consumer có thể nhìn thấy các phép ghi trước `put` sau khi `take` lấy phần tử.

### 5.1. Bounded queue không làm thay đổi nguyên tắc công bố

Ví dụ với `ArrayBlockingQueue`:

```java
BlockingQueue<Message> queue =
        new ArrayBlockingQueue<Message>(100);

Message message = createMessage();
queue.put(message);
```

Nếu queue đầy, producer chờ tới khi có chỗ. Khi phần tử thực sự được đưa vào queue, các hành động trước thao tác thêm được công bố theo hợp đồng queue.

Dung lượng queue ảnh hưởng backpressure và khả năng chờ, không thay đổi nguyên tắc happens-before khi phần tử đã được đưa vào thành công.

### 5.2. Không sửa message sau khi enqueue nếu chưa đồng bộ

Cách dễ tạo race:

```java
Message message = new Message();
message.status = "NEW";

queue.put(message);

// Rủi ro: consumer có thể đang đọc message.
message.status = "PROCESSING";
```

Phép ghi `status = "PROCESSING"` diễn ra sau lần công bố ban đầu. Consumer có thể đọc trước hoặc đồng thời với phép ghi này; queue không tự đồng bộ lần sửa sau đó.

Các lựa chọn an toàn hơn:

- Hoàn thiện message trước `put` và coi message là immutable sau khi enqueue.
- Dùng một đối tượng mới để biểu diễn trạng thái tiếp theo rồi chuyển giao qua queue.
- Nếu nhiều thread phải chia sẻ và sửa cùng object, bảo vệ trường mutable bằng lock, volatile hoặc atomic phù hợp với kiểu dữ liệu và invariant.

## 6. Công bố qua CopyOnWriteArrayList

`CopyOnWriteArrayList<E>` phù hợp với danh sách có nhiều lượt đọc và ít lượt ghi, ví dụ danh sách listener. Mỗi thao tác ghi tạo một bản sao mảng mới; iterator giữ snapshot tại thời điểm iterator được tạo.

API này cũng có memory-consistency effect: các hành động trước khi thêm phần tử vào list happens-before các hành động sau khi thread khác truy cập hoặc loại bỏ phần tử đó.

Ví dụ đăng ký listener:

```java
final class AuditListener {
    String name;
    int priority;
}

CopyOnWriteArrayList<AuditListener> listeners =
        new CopyOnWriteArrayList<AuditListener>();

AuditListener listener = new AuditListener();
listener.name = "security-audit";
listener.priority = 10;

listeners.add(listener);
```

Thread phát sự kiện:

```java
for (AuditListener listener : listeners) {
    dispatch(listener.name, listener.priority);
}
```

Khi thread đọc truy cập listener đã được thêm vào list, trạng thái được thiết lập trước `add` được công bố theo hợp đồng của `CopyOnWriteArrayList`.

### 6.1. Snapshot iterator không phải snapshot của object

Iterator của `CopyOnWriteArrayList` nhìn thấy snapshot các **tham chiếu phần tử** tại thời điểm iterator được tạo. Điều đó không có nghĩa object mutable mà các tham chiếu trỏ tới cũng được sao chép.

Ví dụ, iterator giữ tham chiếu tới cùng một `AuditListener`. Nếu một thread sửa `listener.priority` sau khi thêm vào list, iterator có thể đọc cùng object đang bị sửa. Snapshot của mảng không đồng nghĩa snapshot trạng thái từng phần tử.

Vì vậy, mô hình phù hợp nhất là listener được khởi tạo hoàn chỉnh, công bố một lần và có trạng thái bất biến. Nếu listener có trạng thái thay đổi, hãy bảo vệ trạng thái đó riêng.

### 6.2. Khi nào CopyOnWriteArrayList phù hợp?

- Danh sách listener thay đổi ít nhưng được duyệt thường xuyên.
- Đăng ký hoặc hủy đăng ký không nằm trên đường xử lý latency nhạy cảm.
- Muốn iterator duyệt snapshot ổn định của danh sách phần tử.
- Các phần tử có trạng thái bất biến hoặc tự quản lý đồng bộ.

Không nên chọn nó cho danh sách có tần suất thêm/xóa rất cao hoặc kích thước lớn, vì mỗi thao tác ghi phải sao chép mảng.

## 7. Công bố qua ConcurrentLinkedQueue

`ConcurrentLinkedQueue<E>` là queue đồng thời không chặn, phù hợp khi nhiều thread cần thêm và lấy phần tử mà không cần thao tác chờ kiểu `BlockingQueue`.

Memory-consistency effect tương tự: hành động trước khi đưa object vào queue happens-before hành động sau khi thread khác truy cập hoặc loại bỏ object đó.

Ví dụ:

```java
ConcurrentLinkedQueue<Event> events =
        new ConcurrentLinkedQueue<Event>();

Event event = new Event();
event.type = "ORDER_CREATED";
event.orderId = "ORD-9";

events.offer(event);
```

Thread nhận:

```java
Event event = events.poll();

if (event != null) {
    handle(event.type, event.orderId);
}
```

Nếu `poll` lấy được event đã được thêm, các phép ghi trước `offer` được công bố tới thread nhận.

Khác với `BlockingQueue`, `poll()` của `ConcurrentLinkedQueue` không chờ khi queue rỗng; nó trả `null`. Nếu cần chờ phần tử hoặc giới hạn thời gian chờ, chọn `BlockingQueue`.

## 8. Công bố an toàn và các thao tác atomic trên map là hai vấn đề khác nhau

Quan hệ happens-before giải quyết khả năng nhìn thấy dữ liệu đã công bố. Atomicity giải quyết việc một thao tác có bị xen giữa hay không. Hai khái niệm liên quan nhưng không thay thế nhau.

Ví dụ:

```java
if (!map.containsKey("primary")) {
    map.put("primary", config);
}
```

Dù `containsKey` và `put` đều là thao tác thread-safe riêng lẻ, chuỗi hai thao tác này không atomic. Hai thread có thể cùng thấy key chưa tồn tại rồi cùng thực hiện `put`.

Dùng thao tác atomic được định nghĩa trong `ConcurrentMap`:

```java
Config previous = map.putIfAbsent("primary", config);

if (previous == null) {
    // Thread này đã thêm value.
} else {
    // Một thread khác đã có value trước.
}
```

`putIfAbsent` thực hiện kiểm tra và thêm như một thao tác atomic theo hợp đồng `ConcurrentMap`. Các phương thức `replace(key, oldValue, newValue)` và `remove(key, value)` cũng hữu ích khi cần cập nhật có điều kiện.

### 8.1. Atomic map operation không làm object value tự atomic

Ví dụ:

```java
Counter counter = map.get("orders");

if (counter != null) {
    counter.value++;
}
```

Việc lấy value từ map có thể an toàn, nhưng phép tăng trên trường `value` không nằm trong thao tác atomic của map. Nếu nhiều thread tăng cùng counter, dùng `AtomicInteger`, lock hoặc thay thế bằng một mô hình cập nhật immutable phù hợp.

### 8.2. Đừng tự ghép nhiều thao tác để thay thế API atomic

Một số mẫu nguy hiểm:

```java
if (map.get(key) == oldValue) {
    map.put(key, newValue);
}
```

Giữa `get` và `put`, thread khác có thể cập nhật key. Dùng:

```java
boolean replaced = map.replace(key, oldValue, newValue);
```

Thao tác có điều kiện được thực hiện atomic theo hợp đồng `ConcurrentMap`, tránh race check-then-act.

## 9. Những gì không được bảo đảm sau khi công bố

Sau khi đưa phần tử vào concurrent collection, cần phân biệt những bảo đảm có và không có:

| Tình huống | Có được collection bảo đảm không? |
| --- | --- |
| Thread nhận nhìn thấy các phép ghi trước thao tác thêm phần tử | Có, theo memory-consistency contract của collection |
| Thread nhận chắc chắn thấy value ngay cả khi đọc trước khi phần tử được thêm | Không |
| Các phép ghi xảy ra sau khi thêm được tự động công bố | Không |
| Nhiều thread sửa trường mutable của phần tử mà không đồng bộ vẫn an toàn | Không |
| Mọi chuỗi thao tác nhiều bước trên collection đều atomic | Không |
| Iterator của mọi concurrent collection là snapshot đầy đủ | Không |
| Một thao tác thêm thành công đồng nghĩa nghiệp vụ đã được xử lý xong | Không |

Đặc biệt, *safe publication* không phải là cơ chế thông báo rằng phần tử đã được xử lý xong. Nó chỉ liên quan đến việc công bố trạng thái được thiết lập trước khi thêm và khả năng quan sát trạng thái đó ở thread nhận.

Nếu cần xác nhận consumer đã xử lý xong, dùng Future, acknowledgement, latch hoặc giao thức nghiệp vụ riêng.

## 10. Iterator của concurrent collection và tính nhất quán khi duyệt

Các concurrent collection không có cùng một chính sách iterator:

| Collection | Hành vi iterator thường gặp |
| --- | --- |
| `ConcurrentHashMap` | Weakly consistent: có thể phản ánh một phần cập nhật đồng thời; không ném `ConcurrentModificationException` chỉ vì có update đồng thời |
| `ConcurrentLinkedQueue` | Weakly consistent: duyệt an toàn khi có cập nhật đồng thời nhưng không phải snapshot cố định |
| `CopyOnWriteArrayList` | Snapshot: iterator duyệt mảng tại thời điểm iterator được tạo |

*Weakly consistent* có nghĩa iterator có thể nhìn thấy một số cập nhật xảy ra sau khi iterator được tạo, nhưng không hứa hẹn phản ánh mọi cập nhật đồng thời theo một snapshot nguyên tử.

Vì vậy, không dùng một lượt duyệt `ConcurrentHashMap` để tạo snapshot giao dịch nhất quán của toàn bộ map khi các thread vẫn cập nhật. Nếu nghiệp vụ cần snapshot nhất quán, cần khóa ở tầng sở hữu dữ liệu, tạo bản sao theo giao thức đồng bộ hoặc dùng mô hình versioning phù hợp.

Iterator snapshot của `CopyOnWriteArrayList` giữ cấu trúc phần tử ổn định, nhưng như đã nêu, nó không sao chép trạng thái object mutable bên trong.

## 11. Thiết kế object bất biến để đơn giản hóa công bố

Một cách giảm lỗi là tạo object bất biến rồi công bố qua concurrent collection.

Ví dụ:

```java
final class EndpointConfig {
    final String endpoint;
    final int timeoutMillis;

    EndpointConfig(String endpoint, int timeoutMillis) {
        if (endpoint == null) {
            throw new NullPointerException("endpoint");
        }
        this.endpoint = endpoint;
        this.timeoutMillis = timeoutMillis;
    }
}

ConcurrentMap<String, EndpointConfig> configs =
        new ConcurrentHashMap<String, EndpointConfig>();

EndpointConfig config =
        new EndpointConfig("https://orders.example", 2500);

configs.put("orders", config);
```

Lợi ích:

- Constructor kiểm tra và thiết lập đầy đủ trạng thái.
- Trường `final` không thể bị gán lại sau khi constructor hoàn tất.
- Concurrent map công bố tham chiếu tới object sau khi khởi tạo.
- Reader không phải phối hợp với các lần sửa trường sau khi lấy value nếu object thực sự bất biến.

Cần lưu ý: trường `final` tham chiếu tới một collection mutable không làm collection đó bất biến. Nếu object chứa object con mutable, phải bảo đảm các object con cũng không bị sửa không đồng bộ hoặc được bảo vệ riêng.

### 11.1. Thay đổi cấu hình bằng snapshot mới

Thay vì sửa object đang được nhiều thread sử dụng, có thể tạo snapshot mới rồi thay value trong map:

```java
EndpointConfig next =
        new EndpointConfig("https://new-orders.example", 1500);

configs.put("orders", next);
```

Thread đọc lấy được snapshot cũ có thể tiếp tục dùng snapshot đó; thread đọc sau khi thấy value mới sẽ dùng snapshot mới. Mỗi snapshot không bị sửa sau khi công bố nên dễ suy luận hơn so với object mutable được cập nhật tại chỗ.

Nếu cần thay thế chỉ khi value hiện tại vẫn là một phiên bản cụ thể, dùng `ConcurrentMap.replace(key, oldValue, newValue)` để thực hiện cập nhật có điều kiện atomic.

## 12. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Khởi tạo object sau khi đã đưa vào map/queue | Thread nhận có thể thấy trạng thái chưa hoàn chỉnh | Khởi tạo đầy đủ trước thao tác thêm |
| Nghĩ concurrent collection làm phần tử tự thread-safe | Race trên trường mutable sau công bố | Dùng immutable object hoặc đồng bộ riêng |
| Sửa object ngay sau `put`/`add` mà không đồng bộ | Thread nhận có thể đọc đồng thời với phép sửa | Công bố snapshot mới hoặc dùng lock/volatile/atomic phù hợp |
| Dùng `containsKey` rồi `put` như một thao tác | Hai thread có thể cùng vượt qua bước kiểm tra | Dùng `putIfAbsent` |
| Dùng `get` rồi `put` để thay thế có điều kiện | Mất cập nhật do race | Dùng `replace(key, oldValue, newValue)` |
| Nghĩ mọi iterator concurrent đều snapshot | Duyệt dữ liệu có thể phản ánh trạng thái pha trộn | Hiểu weakly consistent và snapshot iterator của từng loại |
| Nghĩ queue công bố object đồng nghĩa consumer đã xử lý xong | Nhầm visibility với acknowledgement | Dùng Future/acknowledgement/latch riêng |
| Nghĩ `CopyOnWriteArrayList` snapshot cả object graph | Vẫn có race trên phần tử mutable | Thiết kế listener bất biến hoặc đồng bộ trạng thái |
| Dùng `ConcurrentLinkedQueue` khi cần chờ phần tử | `poll()` trả `null`, consumer phải tự điều phối | Dùng `BlockingQueue` nếu cần blocking/timed wait |
| Cho rằng `get()` trước `put()` phải thấy phần tử | Thread có thể đọc trước khi công bố | Phối hợp điều kiện sẵn sàng bằng queue/latch/event phù hợp |

## 13. Checklist review khi công bố object qua collection đồng thời

Khi review producer/consumer hoặc registry dùng concurrent collection, hãy kiểm tra:

1. Đối tượng đã được khởi tạo và xác thực hoàn chỉnh trước `put`, `offer` hoặc `add` chưa?
2. Có tham chiếu `this` thoát ra ngoài constructor trước khi khởi tạo hoàn tất không?
3. Thread nhận lấy phần tử qua thao tác nào và API đó có memory-consistency contract gì?
4. Sau khi công bố, producer có tiếp tục sửa object hoặc object con không?
5. Nhiều thread có cùng sửa trường mutable không? Nếu có, cơ chế đồng bộ nằm ở đâu?
6. Có ghép nhiều thao tác map thành một check-then-act không? Có thể dùng `putIfAbsent`, `replace` hoặc `remove(key, value)` không?
7. Iterator đang dùng là weakly consistent hay snapshot?
8. Nghiệp vụ có cần acknowledgement hoặc trạng thái xử lý riêng sau khi consumer lấy phần tử không?
9. Queue có cần chờ phần tử, timeout hoặc backpressure không?
10. Nếu dữ liệu thay đổi, có thể dùng immutable snapshot mới thay cho sửa object tại chỗ không?

Một câu hỏi hữu ích để review là: **“Phép ghi cuối cùng lên object trước khi công bố là gì, và phép đọc ở thread nhận được nối với nó bằng quan hệ happens-before nào?”** Nếu không trả lời được, cần xem lại giao thức truyền dữ liệu.

## 14. Bài tập tự kiểm tra

Cho đoạn mã:

```java
final class Settings {
    String endpoint;
    int timeout;
}

ConcurrentMap<String, Settings> map =
        new ConcurrentHashMap<String, Settings>();

Settings settings = new Settings();
settings.endpoint = "https://service.example";
settings.timeout = 2000;
map.put("main", settings);
```

Hãy trả lời:

1. Nếu một thread khác gọi `map.get("main")` và lấy được object đã được put, nó có thể nhìn thấy các phép ghi `endpoint` và `timeout` trước `put` không?
2. Nếu producer đổi `settings.timeout = 500` sau `put`, quan hệ công bố ban đầu có tự bảo vệ phép ghi mới không?
3. Vì sao `map.get("main")` trả về object không có nghĩa object đó thread-safe?
4. Nếu nhiều thread cần tăng một trường counter bên trong value, nên dùng cơ chế gì?
5. Vì sao `if (!map.containsKey(key)) map.put(key, value)` có race?
6. `putIfAbsent` giải quyết vấn đề nào?
7. `BlockingQueue.put` và `take` có vai trò gì trong công bố dữ liệu producer/consumer?
8. Iterator của `ConcurrentHashMap` có phải snapshot nguyên tử của toàn map không?
9. Iterator của `CopyOnWriteArrayList` snapshot cấu trúc nào và không snapshot điều gì?
10. Nếu cần thay cấu hình mà không sửa object đang được thread khác sử dụng, có thể dùng mô hình nào?
11. `ConcurrentLinkedQueue.poll()` làm gì khi queue rỗng?
12. Safe publication có đồng nghĩa consumer đã xử lý xong message không?

**Gợi ý đáp án:**

1. Có. Các phép ghi trước khi đặt value vào `ConcurrentMap` happens-before các hành động sau khi thread khác truy cập value đó theo hợp đồng API.
2. Không. Phép ghi sau `put` cần cơ chế đồng bộ riêng nếu có thread khác đọc đồng thời.
3. Map bảo vệ thao tác map và công bố tham chiếu; nó không bảo vệ các phép đọc/ghi trường bên trong object sau đó.
4. Dùng `AtomicInteger`, lock hoặc một thao tác cập nhật được bảo vệ phù hợp; không dựa vào map để làm `++` atomic.
5. Hai thread có thể cùng thấy key chưa tồn tại trước khi một thread `put`.
6. Nó kết hợp kiểm tra và thêm value thành một thao tác atomic theo hợp đồng `ConcurrentMap`.
7. `put` công bố các hành động trước khi enqueue; `take` lấy phần tử và thread nhận có thể quan sát các hành động đó.
8. Không. Iterator của `ConcurrentHashMap` là weakly consistent, không phải snapshot toàn map.
9. Nó snapshot mảng tham chiếu tại thời điểm tạo iterator, không sao chép trạng thái mutable của object được tham chiếu.
10. Tạo immutable snapshot mới rồi thay value trong map; dùng `replace` nếu cần cập nhật có điều kiện.
11. Trả `null` ngay nếu không có phần tử; nó không chờ.
12. Không. Visibility của dữ liệu và acknowledgement hoàn tất xử lý là hai giao thức khác nhau.

## 15. Tài liệu tham khảo

- [Java SE API — ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): thao tác atomic và memory-consistency effects khi công bố key/value.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): truy cập đồng thời, cập nhật theo key và iterator weakly consistent.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): producer/consumer và memory consistency.
- [Java SE API — CopyOnWriteArrayList](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CopyOnWriteArrayList.html): snapshot iterator và memory-consistency effects.
- [Java SE API — ConcurrentLinkedQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentLinkedQueue.html): queue đồng thời không chặn và memory consistency.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): happens-before, synchronization và visibility.

**Ghi nhớ:** Khi một object được đưa vào concurrent collection, các phép ghi xảy ra trước thao tác thêm được công bố tới thread khác khi thread đó truy cập hoặc lấy phần tử theo hợp đồng API. Điều này giúp khởi tạo rồi chuyển giao object an toàn. Các phép sửa sau khi công bố, thao tác nhiều bước và trạng thái mutable bên trong object vẫn cần đồng bộ riêng. Hãy phân biệt safe publication, atomicity và thread-safety; ưu tiên object bất biến hoặc snapshot mới khi chia sẻ dữ liệu giữa nhiều thread.
