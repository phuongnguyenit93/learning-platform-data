# An toàn luồng của Map và an toàn luồng của đối tượng được lưu

## Bối cảnh

Spring Data KeyValue có thể dùng Map trong bộ nhớ làm nơi lưu trữ cho entity. Trong ứng dụng Spring Boot, nhiều request thường được xử lý đồng thời trên nhiều thread. Vì vậy, cần hiểu rõ hai vấn đề khác nhau: cấu trúc Map có an toàn khi nhiều thread cùng đọc/ghi hay không, và những object được lưu làm value có an toàn khi nhiều thread cùng truy cập hay không.

Một Map thread-safe giúp bảo vệ các thao tác trên cấu trúc ánh xạ key/value theo hợp đồng của implementation. Điều đó không tự làm cho object được lưu bên trong trở nên thread-safe. Nếu value là một object mutable, hai thread vẫn có thể cùng lấy một tham chiếu rồi sửa field hoặc collection bên trong gây race condition.

Module `SPRING_DATA_KEY_VALUE` thực hành entity, keyspace, `KeyValueTemplate`, repository và Map adapter. Bài này phân biệt an toàn luồng của container với an toàn luồng của value, phân tích giới hạn của `ConcurrentHashMap`, rủi ro khi dùng Map tùy chỉnh và cách tổ chức cập nhật đồng thời.

## 1. Hai lớp an toàn luồng cần xem xét

Khi lưu một entity, có ít nhất hai lớp trạng thái:

1. **Container:** Map quản lý quan hệ giữa keyspace, key và value. Cần bảo đảm nhiều thread có thể thêm, đọc, thay thế hoặc xóa entry mà không làm hỏng cấu trúc Map.
2. **Value:** object được tham chiếu bởi entry. Cần bảo đảm các field và cấu trúc con của object không bị đọc/ghi đồng thời theo cách gây race condition.

Ví dụ, một keyspace `customers` có key `customer-42` trỏ tới object `Customer`:

```text
Map / keyspace "customers"
└── "customer-42" ───────────────┐
                                 v
                           Customer object
                           ├── email
                           ├── active
                           └── tags: List<String>
```

Map có thể an toàn khi thread A thay entry `customer-42`, nhưng điều đó không có nghĩa thread B có thể đồng thời gọi `customer.getTags().add(...)` trên cùng object một cách an toàn.

| Lớp | Câu hỏi cần trả lời | Ví dụ biện pháp |
| --- | --- | --- |
| Map container | Cấu trúc key/value có được bảo vệ khi nhiều thread thao tác? | `ConcurrentHashMap`, đồng bộ hóa hoặc store có concurrency guarantee |
| Stored object | Field và collection bên trong value có thể bị sửa đồng thời không? | Immutable value, defensive copy, lock hoặc cấu trúc concurrent phù hợp |
| Quy trình nghiệp vụ | Nhiều thao tác đọc/ghi có cần nguyên tử như một đơn vị không? | Atomic operation của backend, transaction hoặc lock có phạm vi phù hợp |

Ba lớp này có liên quan nhưng không thay thế cho nhau. Dùng `ConcurrentHashMap` chỉ giải quyết một phần của bài toán.

## 2. MapKeyValueAdapter và Map được sử dụng

`MapKeyValueAdapter` cung cấp adapter để Spring Data KeyValue làm việc với Map trong bộ nhớ. Cấu hình mặc định của adapter sử dụng cấu trúc Map hỗ trợ truy cập đồng thời; các cấu hình hoặc constructor nhận store tùy chỉnh có thể thay đổi implementation thực tế.

Về mặt khái niệm, store tổ chức dữ liệu theo keyspace, mỗi keyspace chứa các cặp key/value:

```text
Store
└── "customers" -> Map
    ├── "customer-42" -> Customer
    └── "customer-43" -> Customer
```

Nếu store có Map ngoài để chứa keyspace và Map bên trong để chứa entity, cả hai tầng đều phải được xem xét. Một Map ngoài thread-safe không tự làm cho Map con thread-safe. Ví dụ, outer `ConcurrentHashMap<String, Map<Object, Object>>` chứa inner `HashMap` vẫn có thể gặp lỗi nếu nhiều thread cùng sửa một keyspace.

Khi dùng adapter mặc định, hãy giữ cấu hình đơn giản nếu không có lý do thay đổi. Khi truyền store tùy chỉnh, kiểm tra implementation của từng Map được adapter sử dụng và bảo đảm nó đáp ứng concurrency model của ứng dụng.

## 3. ConcurrentHashMap bảo vệ điều gì?

`ConcurrentHashMap` được thiết kế cho truy cập đồng thời. Nhiều thread có thể đọc và cập nhật các mapping mà không cần khóa toàn bộ Map ở phía caller cho từng thao tác thông thường.

Các đặc điểm quan trọng:

- Các thao tác như `get`, `put`, `remove` và `containsKey` được triển khai để dùng an toàn khi có nhiều thread truy cập đồng thời.
- Một thao tác cập nhật mapping tại một key được thực hiện theo hợp đồng đồng thời của Map; các thread không nhìn thấy cấu trúc Map ở trạng thái bị hỏng do cập nhật thông thường.
- Việc ghi một value vào `ConcurrentHashMap` và sau đó đọc mapping đó qua Map tạo quan hệ visibility theo memory consistency guarantee của lớp này đối với các thao tác trước khi đặt value.
- `ConcurrentHashMap` không cho phép key hoặc value là `null`.
- Iterator và view của nó có tính chất weakly consistent; chúng có thể quan sát một phần thay đổi diễn ra đồng thời và không phải snapshot bất biến của toàn Map.
- Map không bảo đảm thứ tự duyệt theo thứ tự chèn.

Những bảo đảm này áp dụng cho cấu trúc mapping. Chúng không khóa object mutable được đặt làm value sau khi `put` hoàn tất.

## 4. Map thread-safe không làm value thread-safe

Giả sử entity có trạng thái mutable:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;
    private String email;
    private final List<String> tags = new ArrayList<>();

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public List<String> getTags() {
        return tags;
    }
}
```

Hai thread có thể cùng đọc entity theo key:

```java
Customer first = operations.findById("customer-42", Customer.class)
        .orElseThrow();

Customer second = operations.findById("customer-42", Customer.class)
        .orElseThrow();
```

Nếu adapter trả về cùng một object instance được giữ trong Map, `first` và `second` có thể cùng tham chiếu tới một object. Khi đó:

- Thread A gọi `first.setEmail(...)`.
- Thread B đồng thời gọi `second.setEmail(...)`.
- Thread A thêm tag vào `first.getTags()`.
- Thread B đồng thời xóa hoặc duyệt `second.getTags()`.

Các thao tác trên field và `ArrayList` không tự được bảo vệ bởi `ConcurrentHashMap`. Có thể xảy ra lost update, đọc trạng thái không nhất quán hoặc `ConcurrentModificationException` khi duyệt collection đồng thời với sửa đổi.

Ngoài ra, việc cùng một entity được đọc ra dưới dạng tham chiếu mutable có nghĩa caller có thể sửa object ngay cả khi không gọi `operations.update(...)`. Tùy adapter, thay đổi trực tiếp trên object đã lưu có thể làm trạng thái quan sát được thay đổi mà không qua một thao tác ghi template rõ ràng. Đây là lý do cần quy định ownership và cách cập nhật value.

## 5. Race condition khi đọc rồi sửa object

Một lỗi thường gặp là lấy object mutable từ store rồi cập nhật trực tiếp:

```java
public void addTag(String customerId, String tag) {
    Customer customer = operations.findById(customerId, Customer.class)
            .orElseThrow();

    customer.getTags().add(tag);
    operations.update(customer);
}
```

Nếu hai request cùng thêm tag, cả hai có thể cùng lấy một tham chiếu và sửa `ArrayList` đồng thời. `ArrayList` không hỗ trợ concurrent mutation. Kể cả khi đổi sang collection thread-safe, nghiệp vụ vẫn cần xác định có cho phép tag trùng hay không và thứ tự cập nhật được xử lý thế nào.

Một vấn đề khác là read-modify-write:

1. Thread A đọc số dư là 100.
2. Thread B đọc số dư là 100.
3. Thread A tính 110 rồi ghi.
4. Thread B tính 120 rồi ghi.

Kết quả cuối có thể là 120 thay vì 130. Mỗi lần `put` có thể an toàn riêng lẻ, nhưng chuỗi đọc, tính toán và ghi không phải một thao tác nguyên tử.

## 6. HashMap và các Map tùy chỉnh

Không phải mọi implementation của `Map` đều thread-safe:

| Implementation | An toàn khi nhiều thread cùng đọc/ghi? | Lưu ý |
| --- | --- | --- |
| `ConcurrentHashMap` | Có, cho các thao tác được API hỗ trợ | Không bảo vệ trạng thái mutable của value và không làm chuỗi nhiều thao tác thành transaction |
| `HashMap` | Không | Cần đồng bộ hóa bên ngoài nếu có ghi đồng thời |
| `LinkedHashMap` | Không | Duy trì thứ tự duyệt nhưng không tự an toàn luồng |
| `TreeMap` | Không | Có thứ tự key; cần đồng bộ hóa nếu truy cập đồng thời có ghi |
| `Collections.synchronizedMap(...)` | Các thao tác đơn lẻ được đồng bộ qua wrapper | Khi duyệt collection/view cần đồng bộ trên chính wrapper theo hợp đồng JDK |
| `ConcurrentSkipListMap` | Có | Hỗ trợ truy cập đồng thời và duy trì thứ tự key, nhưng vẫn không bảo vệ mutable value |

Ví dụ truyền `HashMap` làm store tùy chỉnh:

```java
import java.util.Map;
import java.util.HashMap;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

Map<String, Map<Object, Object>> store = new HashMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueOperations operations = new KeyValueTemplate(adapter);
```

Đoạn cấu hình này không tự tạo thread safety. Nếu ứng dụng web xử lý nhiều request đồng thời, nhiều thread có thể cùng ghi vào Map và Map con. Việc dùng `HashMap` chỉ phù hợp khi truy cập được giới hạn trong một luồng hoặc có cơ chế đồng bộ hóa bao trùm đúng các thao tác.

Nếu dùng `Collections.synchronizedMap`, phải bảo đảm mọi truy cập đi qua wrapper đó. Giữ lại một tham chiếu tới Map gốc rồi truy cập trực tiếp sẽ bỏ qua đồng bộ hóa của wrapper. Ngoài ra, wrapper ở Map ngoài không tự đồng bộ Map con.

## 7. Immutable value giúp giảm rủi ro

Một cách thiết kế an toàn hơn là lưu value bất biến. Thay vì sửa field của object đã lưu, tạo một object mới chứa trạng thái sau cập nhật rồi thay mapping tại key.

Ví dụ dùng Java record:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public record Customer(
        @Id String id,
        String email,
        List<String> tags) {

    public Customer {
        tags = List.copyOf(tags);
    }

    public Customer withEmail(String newEmail) {
        return new Customer(id, newEmail, tags);
    }

    public Customer withTag(String tag) {
        List<String> updatedTags = new java.util.ArrayList<>(tags);
        updatedTags.add(tag);
        return new Customer(id, email, updatedTags);
    }
}
```

`List.copyOf` tạo danh sách không thể thay đổi thông qua tham chiếu trả về. `withEmail` và `withTag` tạo một value mới thay vì sửa object hiện tại.

Service có thể ghi value mới:

```java
public Customer changeEmail(String id, String newEmail) {
    Customer current = operations.findById(id, Customer.class)
            .orElseThrow();

    Customer updated = current.withEmail(newEmail);
    return operations.update(id, updated);
}
```

Immutable value ngăn caller thay đổi trực tiếp các field sau khi object được tạo. Tuy nhiên, cách này chưa tự giải quyết lost update nếu hai thread cùng đọc một phiên bản cũ rồi lần lượt ghi object mới. Thread ghi sau vẫn có thể ghi đè thay đổi của thread trước.

Để immutable thực sự, mọi object con cũng cần bất biến hoặc được sao chép phòng vệ. Một record chứa `List` mutable mà không copy vẫn có thể bị thay đổi từ bên ngoài.

## 8. Đồng bộ hóa quy trình cập nhật

Nếu ứng dụng chạy trong một JVM và cần bảo vệ một quy trình read-modify-write, có thể dùng lock ở tầng service. Ví dụ đơn giản dùng một monitor chung:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public synchronized Customer changeEmail(String id, String email) {
        Customer current = operations.findById(id, Customer.class)
                .orElseThrow();

        Customer updated = current.withEmail(email);
        return operations.update(id, updated);
    }
}
```

Ví dụ dùng `synchronized` trên method để minh họa việc bao trùm cả đọc và ghi bằng cùng một monitor của service instance. Nó làm mọi lời gọi method này trên cùng instance được tuần tự hóa, kể cả khi chúng cập nhật các ID khác nhau.

Đây chỉ là biện pháp trong một JVM và trên cùng service instance. Nó không phối hợp giữa nhiều instance ứng dụng, process hoặc máy chủ. Nếu ứng dụng chạy nhiều replica, mỗi instance có monitor riêng và vẫn có thể ghi đè dữ liệu của nhau.

Trong hệ thống lớn, có thể dùng khóa theo ID để giảm tranh chấp giữa các khách hàng khác nhau. Việc quản lý vòng đời khóa theo ID cần cẩn thận để tránh rò rỉ bộ nhớ. Với nhiều instance, cần primitive atomic, optimistic locking, transaction hoặc distributed lock do backend hỗ trợ.

## 9. Atomic operation và giới hạn của KeyValueTemplate

`ConcurrentHashMap` cung cấp các phương thức như `compute`, `computeIfPresent` và `merge` để cập nhật một mapping theo thao tác nguyên tử ở cấp một key. Ví dụ Java thuần:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();

counters.compute("customer-42", (key, current) ->
        current == null ? 1 : current + 1);
```

Đoạn mã này cho thấy cách cập nhật một giá trị số trong một `ConcurrentMap`. Tuy nhiên, `KeyValueOperations`/`KeyValueTemplate` không cung cấp một API chung tương đương `compute` cho mọi adapter. Không thể gọi `compute` thông qua repository rồi mặc định nó sẽ cập nhật nguyên tử.

Hàm remapping truyền cho `compute` nên ngắn và không thực hiện thêm thao tác cập nhật lồng nhau trên cùng Map. Không gọi dịch vụ bên ngoài hoặc thực hiện I/O chậm bên trong hàm này vì thao tác cập nhật key đang được đồng bộ theo cơ chế của Map.

Nếu nghiệp vụ cần atomic update cho một key, có thể:

- Mở rộng adapter để cung cấp thao tác atomic theo khả năng của backing store.
- Dùng API native của backend nếu backend hỗ trợ compare-and-set hoặc update có điều kiện.
- Dùng transaction/optimistic locking nếu adapter và backend thực sự hỗ trợ.
- Đồng bộ hóa ở service khi phạm vi triển khai chỉ có một JVM và giới hạn đó được chấp nhận.

Không nên truy cập Map nội bộ bằng cách ép kiểu adapter hoặc giữ một tham chiếu store không được công bố chỉ để gọi `compute`. Cách đó tạo phụ thuộc vào implementation nội bộ và có thể phá vỡ abstraction của Spring Data.

## 10. Visibility và safe publication

Thread safety không chỉ là tránh hai lần ghi cùng lúc; thread đọc còn cần nhìn thấy trạng thái đã được thread ghi công bố.

Với `ConcurrentHashMap`, thao tác đặt value và thao tác đọc mapping tương ứng có memory consistency guarantee: hành động của thread ghi trước khi đặt object vào Map có quan hệ happens-before với hành động đọc thành công mapping đó ở thread khác. Điều này hỗ trợ safe publication của trạng thái được thiết lập trước khi object được đưa vào Map.

Nhưng sau khi object đã được đặt vào Map, nếu thread A tiếp tục thay đổi field mutable mà không dùng synchronization/volatile hoặc cơ chế phối hợp phù hợp, thread B không tự động có bảo đảm nhìn thấy thay đổi mới nhất. Việc Map thread-safe không tạo happens-before cho mọi lần sửa field sau đó.

Immutable value giảm đáng kể vấn đề này vì trạng thái không đổi sau khi công bố. Khi cần cập nhật, tạo object mới rồi thay mapping qua một thao tác Map có bảo đảm visibility. Nếu nhiều cập nhật cạnh tranh, vẫn cần atomic coordination để tránh lost update.

## 11. Collection lồng bên trong entity

Một entity có thể chứa `List`, `Set` hoặc `Map` làm thuộc tính. Cần xem xét riêng cấu trúc con đó:

| Kiểu dữ liệu bên trong | Rủi ro khi chia sẻ giữa thread | Hướng xử lý |
| --- | --- | --- |
| `ArrayList` | Không an toàn khi có sửa đổi đồng thời | Immutable copy hoặc đồng bộ hóa |
| `HashSet` | Không an toàn khi có thêm/xóa đồng thời | Immutable set hoặc concurrent set phù hợp |
| `HashMap` | Không an toàn khi có ghi đồng thời | Immutable map hoặc concurrent map |
| `ConcurrentHashMap` | Cấu trúc map con có concurrent guarantee | Vẫn cần quy tắc cho value mutable và thao tác nhiều bước |
| `CopyOnWriteArrayList` | Phù hợp nhiều đọc, ít ghi | Mỗi lần ghi tạo bản sao; chi phí cao nếu ghi thường xuyên |

Đừng thay tất cả collection bằng concurrent collection một cách máy móc. Hãy chọn theo tỷ lệ đọc/ghi, kích thước, yêu cầu thứ tự và semantics nghiệp vụ. Với nhiều entity, việc chia sẻ collection mutable giữa các entity còn tạo thêm ranh giới đồng bộ khó kiểm soát.

## 12. Những điều ConcurrentHashMap không bảo đảm

| Kỳ vọng | Có được bảo đảm chỉ nhờ ConcurrentHashMap? | Giải thích |
| --- | --- | --- |
| Map không hỏng cấu trúc khi nhiều thread put/get | Có | Đây là mục tiêu của concurrent map |
| Mutable entity an toàn khi hai thread cùng sửa | Không | Field và collection của entity cần cơ chế riêng |
| Đọc-sửa-ghi là một thao tác nguyên tử | Không | Mỗi lời gọi riêng an toàn không có nghĩa chuỗi thao tác an toàn |
| Hai key được cập nhật như một transaction | Không | Map không cung cấp transaction nhiều key |
| Thứ tự duyệt ổn định | Không | ConcurrentHashMap không bảo đảm thứ tự duyệt |
| Dữ liệu tồn tại sau restart | Không | Map nằm trong heap của tiến trình |
| Dữ liệu đồng bộ giữa nhiều instance | Không | Mỗi tiến trình có vùng nhớ riêng |
| Event hoặc listener được thực thi đúng một lần | Không | Đây là vấn đề delivery/application event, không phải guarantee của Map |

## 13. Kiểm thử truy cập đồng thời

Kiểm thử concurrency nên tập trung vào invariant nghiệp vụ thay vì chỉ xác nhận chương trình không ném exception. Ví dụ, nếu nhiều thread tăng một bộ đếm, tổng cuối phải bằng số lần tăng khi thao tác được bảo vệ đúng.

Với một `ConcurrentMap` thuần, có thể kiểm thử atomic update bằng `compute`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ConcurrentMapTest {

    @Test
    void computeKeepsAllIncrements() throws Exception {
        ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();
        int workers = 8;
        int incrementsPerWorker = 1_000;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(workers);
        List<Future<?>> tasks = new ArrayList<>();

        for (int worker = 0; worker < workers; worker++) {
            tasks.add(executor.submit(() -> {
                ready.countDown();
                start.await();
                for (int i = 0; i < incrementsPerWorker; i++) {
                    counters.compute("total", (key, value) ->
                            value == null ? 1 : value + 1);
                }
                return null;
            }));
        }

        ready.await();
        start.countDown();
        executor.shutdown();
        assertThat(executor.awaitTermination(10, TimeUnit.SECONDS)).isTrue();
        for (Future<?> task : tasks) {
            task.get();
        }

        assertThat(counters.get("total"))
                .isEqualTo(workers * incrementsPerWorker);
    }
}
```

Đây là test minh họa cho `ConcurrentHashMap.compute`, không phải test `KeyValueTemplate` hay `MapKeyValueAdapter`. Khi kiểm thử adapter, cần viết test tích hợp riêng cho hành vi thực tế của adapter và service. Trong bộ kiểm thử thực tế, nên dùng `awaitTermination` có timeout và xử lý lỗi từ `Future` thay vì chờ vô hạn.

Các tình huống đáng kiểm thử trong ứng dụng:

- Nhiều thread cùng cập nhật một key.
- Nhiều thread cập nhật các key khác nhau.
- Một thread xóa trong khi thread khác ghi cùng key.
- Nhiều thread sửa collection lồng bên trong entity.
- Hai lần read-modify-write cùng bắt đầu từ một version cũ.
- Service lock chỉ bảo vệ một instance hay backend có primitive phối hợp nhiều instance.

## 14. Hướng dẫn chọn chiến lược

| Tình huống | Hướng xử lý phù hợp |
| --- | --- |
| Nhiều request đọc/ghi Map trong một tiến trình | Dùng concurrent Map mặc định hoặc store có concurrency guarantee |
| Entity chủ yếu đọc, ít thay đổi | Ưu tiên immutable value và thay object khi cập nhật |
| Entity có collection mutable | Copy phòng vệ hoặc đồng bộ hóa collection theo quy tắc rõ ràng |
| Nhiều thread cập nhật cùng một key | Atomic operation, lock theo key hoặc cơ chế version/transaction được hỗ trợ |
| Custom store dùng HashMap | Chỉ dùng khi có kiểm soát đơn luồng hoặc đồng bộ hóa bao phủ mọi truy cập |
| Ứng dụng chạy nhiều instance | Dùng backend chia sẻ và cơ chế atomic/transaction/lock phù hợp; lock JVM không đủ |
| Cần dữ liệu bền vững | Chọn backend có persistence; đổi Map implementation không giải quyết durability |

Trước khi triển khai, hãy xác định ai được phép sửa value, object có được chia sẻ qua nhiều service hay không, cập nhật cần nguyên tử ở phạm vi nào và ứng dụng chạy một hay nhiều instance.

## Kết luận

An toàn luồng của Map và an toàn luồng của object được lưu là hai vấn đề riêng. `ConcurrentHashMap` giúp bảo vệ thao tác trên cấu trúc key/value và hỗ trợ visibility khi công bố mapping, nhưng không khóa field hoặc collection mutable bên trong entity. `HashMap`, `LinkedHashMap` và `TreeMap` không tự an toàn khi nhiều thread cùng ghi; custom store phải được chọn và đồng bộ ở mọi tầng Map mà adapter sử dụng.

Thiết kế value bất biến, sao chép phòng vệ và phối hợp cập nhật ở đúng phạm vi giúp giảm race condition. Khi cần read-modify-write nguyên tử, phải dùng atomic primitive, transaction, versioning hoặc lock mà adapter/backend thực sự hỗ trợ. Không suy luận rằng một Map concurrent biến toàn bộ repository operation, entity graph hay quy trình nghiệp vụ thành thread-safe.

## Tài liệu tham khảo

- [Java SE — ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE — Map API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [Java Concurrency — Memory Consistency Properties](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/package-summary.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
