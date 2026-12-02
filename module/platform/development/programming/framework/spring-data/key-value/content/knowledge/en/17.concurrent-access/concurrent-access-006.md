# Lựa chọn khóa đồng bộ hoặc thao tác nguyên tử ở tầng thích hợp

Trong module **SPRING_DATA_KEY_VALUE**, nhiều request hoặc thread có thể cùng đọc và cập nhật một entity thông qua repository, `KeyValueTemplate` và Map-backed adapter. `ConcurrentHashMap` giúp cấu trúc ánh xạ chịu được truy cập đồng thời, nhưng một quy trình nghiệp vụ thường gồm nhiều bước như đọc số dư, kiểm tra điều kiện rồi ghi giá trị mới. Chuỗi thao tác đó không tự trở thành nguyên tử chỉ vì adapter dùng một Map an toàn đồng thời.

Khi thiết kế cập nhật đồng thời, cần chọn cơ chế ở đúng phạm vi: dùng thao tác nguyên tử cho một khóa nếu backend cung cấp; dùng khóa đồng bộ trong JVM khi mọi writer nằm trong cùng tiến trình; hoặc dùng transaction, compare-and-set hay distributed lock ở backend khi nhiều instance cùng cập nhật dữ liệu. Lựa chọn phụ thuộc vào phạm vi chia sẻ và invariant mà nghiệp vụ cần bảo vệ.

## 1. Phân biệt thread-safe, atomic và transaction

Ba khái niệm này liên quan nhưng không đồng nghĩa:

| Khái niệm | Bảo đảm | Ví dụ |
|---|---|---|
| Thread-safe | Nhiều thread truy cập cấu trúc hoặc đối tượng theo cách được hỗ trợ mà không làm hỏng trạng thái nội bộ | `ConcurrentHashMap` cho thao tác Map đồng thời |
| Atomic operation | Một thao tác được quan sát như một đơn vị không bị xen giữa bởi thao tác cạnh tranh trong phạm vi được bảo đảm | `ConcurrentHashMap.compute(key, ...)` cập nhật một mapping |
| Transaction | Một nhóm thao tác được quản lý theo các bảo đảm như commit/rollback và isolation mà backend hỗ trợ | Giao dịch cập nhật nhiều bản ghi trong cơ sở dữ liệu có transaction |

Ví dụ, `ConcurrentHashMap.put(key, value)` là thao tác an toàn trên cấu trúc Map. Nhưng chuỗi `get` → kiểm tra → `put` là nhiều thao tác riêng. Một thread khác có thể cập nhật cùng khóa sau lần đọc đầu tiên và trước lần ghi cuối cùng.

```text
Thread A                         Thread B
--------                         --------
Đọc quantity = 10
                                 Đọc quantity = 10
Kiểm tra đủ hàng
                                 Kiểm tra đủ hàng
Ghi quantity = 7
                                 Ghi quantity = 6

Kết quả cuối: 6
Một lần trừ đã bị ghi đè.
```

Nếu mỗi request trừ 3 và 4 đơn vị, kết quả đúng phải là 3. Kết quả 6 cho thấy thao tác read-modify-write không được bảo vệ như một đơn vị.

## 2. Vì sao ConcurrentHashMap chưa đủ cho nghiệp vụ?

`ConcurrentHashMap` được thiết kế để nhiều thread cùng thao tác trên cấu trúc ánh xạ. Nó cung cấp các phương thức như `putIfAbsent`, `replace`, `remove(key, value)` và `compute` với bảo đảm nguyên tử ở phạm vi mapping tương ứng.

Tuy nhiên, Map adapter của Spring Data KeyValue cung cấp abstraction qua `KeyValueAdapter`, `KeyValueOperations` và `KeyValueTemplate`. Repository thường thực hiện các lời gọi lưu, đọc hoặc xóa riêng biệt. Không nên suy ra rằng mọi chuỗi repository call được gộp thành một thao tác nguyên tử trên Map bên trong.

Ví dụ sau vẫn có race condition:

```java
public void decreaseStock(String id, int amount) {
    InventoryItem item = repository.findById(id).orElseThrow();

    if (item.getQuantity() < amount) {
        throw new InsufficientStockException();
    }

    item.setQuantity(item.getQuantity() - amount);
    repository.save(item);
}
```

Hai thread có thể cùng đọc một số lượng ban đầu, cùng vượt qua kiểm tra rồi ghi đè kết quả của nhau. `findById` và `save` có thể đều chạy an toàn trên Map, nhưng quy tắc “không được bán quá số lượng hiện có” vẫn bị vi phạm.

## 3. Chọn cơ chế theo phạm vi cập nhật

Trước khi chọn khóa hay atomic operation, hãy xác định phạm vi của invariant:

| Phạm vi | Cơ chế nên cân nhắc | Giới hạn |
|---|---|---|
| Một giá trị trong một Map và một khóa | `compute`, `merge`, `putIfAbsent`, CAS | Chỉ áp dụng nếu có quyền dùng API atomic của Map/backend |
| Một entity trong một JVM | `synchronized` hoặc `ReentrantLock` quanh toàn bộ read-check-write | Chỉ phối hợp các writer dùng cùng lock trong tiến trình đó |
| Nhiều entity trong một JVM | Một khóa nghiệp vụ hoặc khóa theo từng ID; với nhiều khóa phải kiểm soát thứ tự lấy khóa | Có thể giảm concurrency hoặc phát sinh deadlock nếu thiết kế kém |
| Nhiều instance ứng dụng | Transaction, conditional update, CAS hoặc distributed lock do backend hỗ trợ | Cần bảo đảm được backend cung cấp và cấu hình đúng |
| Cập nhật cần rollback nhiều bước | Transaction manager/backend có transaction phù hợp | Map adapter trong bộ nhớ không tự cung cấp transaction bền vững |

Không nên dùng distributed lock cho mọi thao tác nhỏ. Ngược lại, một `synchronized` trong service không thể bảo vệ dữ liệu được chia sẻ giữa nhiều JVM.

## 4. Dùng thao tác nguyên tử khi cập nhật một mapping

Nếu ứng dụng trực tiếp sở hữu một `ConcurrentHashMap` cho một cấu trúc dữ liệu cục bộ, có thể dùng `compute` để thực hiện cập nhật theo khóa trong một thao tác:

```java
ConcurrentHashMap<String, Integer> stockBySku = new ConcurrentHashMap<>();

void decrease(String sku, int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    stockBySku.compute(sku, (key, current) -> {
        if (current == null) {
            throw new UnknownSkuException(key);
        }
        if (current < amount) {
            throw new InsufficientStockException();
        }
        return current - amount;
    });
}
```

`compute` thực hiện hàm cập nhật cho mapping của khóa đó theo cơ chế nguyên tử của `ConcurrentHashMap`. Nếu hàm remapping ném exception, mapping không được thay bằng giá trị trả về vì không có giá trị trả về.

Hàm bên trong `compute` nên ngắn, không gọi I/O, không gọi ngược các thao tác cập nhật phức tạp trên cùng Map và không giữ khóa lâu. Các lời gọi bên ngoài Map như HTTP hoặc truy vấn backend không nên đặt trong remapping function.

Ví dụ này minh họa API Java của một Map do ứng dụng sở hữu. Không truy cập hoặc sửa Map nội bộ của `MapKeyValueAdapter` bằng reflection hay cách không được hỗ trợ. Nếu `KeyValueOperations`/repository không công bố thao tác conditional atomic tương ứng, không thể tự giả định `save` sẽ có ngữ nghĩa của `compute`.

## 5. Dùng CAS cho một giá trị có thể cập nhật độc lập

Với một biến số đơn lẻ trong bộ nhớ, `AtomicInteger` hoặc `AtomicLong` cung cấp compare-and-set (CAS). Thread chỉ ghi giá trị mới nếu giá trị hiện tại vẫn bằng giá trị mà nó đã đọc.

```java
AtomicInteger stock = new AtomicInteger(10);

boolean decreaseStock(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }

    while (true) {
        int current = stock.get();
        if (current < amount) {
            return false;
        }

        int updated = current - amount;
        if (stock.compareAndSet(current, updated)) {
            return true;
        }
    }
}
```

Nếu thread khác thay đổi `stock` sau lần đọc, `compareAndSet` trả về `false`; vòng lặp đọc lại và thử lần nữa. Cơ chế này phù hợp với trạng thái nguyên thủy hoặc một tham chiếu đơn lẻ. Nó không tự cập nhật một entity nhiều field hay nhiều keyspace.

Các lớp atomic chỉ quản lý trạng thái trong bộ nhớ của tiến trình. Chúng không ghi dữ liệu xuống backend, không chia sẻ giá trị giữa các instance và không tạo persistence qua restart.

## 6. Khóa đồng bộ trong một JVM

Khi nghiệp vụ gồm nhiều bước đọc, kiểm tra và ghi, có thể dùng `synchronized` hoặc `ReentrantLock` để bảo vệ toàn bộ vùng tới hạn. Tất cả writer có thể ảnh hưởng đến cùng invariant phải dùng chung cơ chế khóa.

Ví dụ đơn giản khóa toàn bộ phương thức:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    public synchronized void decreaseStock(String id, int amount) {
        InventoryItem item = repository.findById(id).orElseThrow();

        if (amount <= 0 || item.getQuantity() < amount) {
            throw new InsufficientStockException();
        }

        item.setQuantity(item.getQuantity() - amount);
        repository.save(item);
    }
}
```

Nếu `InventoryService` là một Spring singleton trong một application context, `synchronized` trên instance này tuần tự hóa các lời gọi đến method trên cùng instance. Cách này dễ hiểu nhưng mọi ID đều dùng chung một khóa, nên cập nhật hai mặt hàng không liên quan cũng phải chờ nhau.

Khóa ở service chỉ có tác dụng nếu mọi đường ghi cùng dữ liệu đều đi qua cùng instance và cùng quy tắc khóa. Một component khác gọi thẳng repository mà không lấy khóa vẫn có thể làm hỏng invariant.

## 7. Dùng khóa theo ID để giảm tranh chấp

Nếu mỗi thao tác chỉ ảnh hưởng một entity, có thể dùng các khóa độc lập theo ID để hai mặt hàng khác nhau vẫn được cập nhật đồng thời. Một lựa chọn đơn giản là dùng một số lượng cố định các lock stripe:

```java
@Service
public class InventoryService {

    private final InventoryRepository repository;
    private final ReentrantLock[] stripes = new ReentrantLock[64];

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
        Arrays.setAll(stripes, ignored -> new ReentrantLock());
    }

    public void decreaseStock(String id, int amount) {
        if (id == null || id.isBlank() || amount <= 0) {
            throw new IllegalArgumentException("Invalid stock request");
        }

        ReentrantLock lock = lockFor(id);
        lock.lock();
        try {
            InventoryItem item = repository.findById(id).orElseThrow();
            if (item.getQuantity() < amount) {
                throw new InsufficientStockException();
            }

            item.setQuantity(item.getQuantity() - amount);
            repository.save(item);
        } finally {
            lock.unlock();
        }
    }

    private ReentrantLock lockFor(String id) {
        int index = Math.floorMod(id.hashCode(), stripes.length);
        return stripes[index];
    }
}
```

Các ID khác nhau có thể rơi vào cùng stripe và phải chờ nhau, nhưng số lock được giới hạn nên không cần tạo một lock object cho mọi ID. `finally` bảo đảm lock được mở kể cả khi repository hoặc quy tắc nghiệp vụ ném exception.

Đây vẫn là khóa trong một JVM. Nếu ứng dụng chạy nhiều instance, mỗi instance có mảng lock riêng; hai instance có thể cùng cập nhật một ID mà không biết nhau.

## 8. Quản lý timeout và interruption với ReentrantLock

Trong một số luồng, chờ lock vô hạn không phù hợp. `tryLock` cho phép giới hạn thời gian chờ:

```java
ReentrantLock lock = lockFor(id);
boolean acquired = lock.tryLock(2, TimeUnit.SECONDS);

if (!acquired) {
    throw new ConcurrentUpdateException("Resource is busy");
}

try {
    // Đọc, kiểm tra và cập nhật trong vùng tới hạn
} finally {
    lock.unlock();
}
```

Vì `tryLock(timeout, unit)` có thể ném `InterruptedException`, method gọi cần xử lý interruption phù hợp. Nếu không thể truyền exception lên, hãy khôi phục cờ interrupt trước khi kết thúc:

```java
try {
    if (!lock.tryLock(2, TimeUnit.SECONDS)) {
        throw new ConcurrentUpdateException("Resource is busy");
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationInterruptedException(ex);
}
```

Đoạn mã trên chỉ minh họa phần chờ khóa; khi đã lấy được lock, cần đặt `unlock()` trong `finally`. Không gọi `unlock()` nếu thread chưa lấy được lock.

## 9. Bảo vệ object mutable, không chỉ cấu trúc Map

`ConcurrentHashMap` bảo vệ các mapping, nhưng không tự làm cho object được lưu bên trong trở thành thread-safe. Nếu nhiều thread có thể sửa cùng một instance entity mutable, các field của entity vẫn có thể bị đọc/ghi xen kẽ.

Một cách giảm rủi ro là dùng entity bất biến hoặc tạo bản cập nhật mới:

```java
public record InventoryItem(String id, int quantity) {

    public InventoryItem decrease(int amount) {
        if (amount <= 0 || quantity < amount) {
            throw new InsufficientStockException();
        }
        return new InventoryItem(id, quantity - amount);
    }
}
```

Service đọc entity, tạo instance mới rồi lưu:

```java
InventoryItem current = repository.findById(id).orElseThrow();
InventoryItem updated = current.decrease(amount);
repository.save(updated);
```

Tạo object mới giúp tránh sửa trực tiếp các field của object đang được chia sẻ. Tuy nhiên, nếu hai thread cùng đọc một phiên bản rồi cùng lưu hai object mới, lần ghi sau vẫn có thể ghi đè lần ghi trước. Immutability giải quyết vấn đề chia sẻ mutable state, nhưng không tự giải quyết lost update.

## 10. Kiểm soát lost update bằng version hoặc compare-and-set

Một chiến lược phổ biến là gắn version vào entity. Khi cập nhật, ứng dụng kỳ vọng version vẫn bằng giá trị đã đọc; nếu version đã thay đổi, thao tác phải được thử lại hoặc báo conflict.

```java
public record InventoryItem(
        String id,
        int quantity,
        long version
) {
}
```

Luồng ý tưởng:

1. Đọc entity với `version = 5`.
2. Tính trạng thái mới và yêu cầu ghi với điều kiện version vẫn là `5`.
3. Backend chỉ ghi nếu điều kiện đúng, đồng thời tăng version thành `6`.
4. Nếu version đã khác `5`, báo xung đột hoặc đọc lại và thử lại theo chính sách.

Điểm quyết định là bước kiểm tra version và ghi mới phải được backend thực hiện nguyên tử. Chỉ thêm field `version` vào entity rồi gọi `findById` và `save` riêng biệt không tạo optimistic locking tự động cho mọi KeyValueAdapter. Nếu backend hoặc adapter không hỗ trợ conditional update/CAS, version chỉ giúp phát hiện logic ở ứng dụng nhưng không ngăn được race condition.

## 11. Khi cần bảo đảm giữa nhiều instance

Khóa JVM như `synchronized` và `ReentrantLock` chỉ điều phối thread trong cùng tiến trình. Khi ứng dụng chạy nhiều replica, mỗi replica có lock riêng và cùng truy cập một backend, cần cơ chế phối hợp ở phạm vi backend hoặc hệ thống phân tán.

Các lựa chọn có thể gồm:

- **Conditional update/CAS:** backend chỉ cập nhật nếu version hoặc giá trị hiện tại vẫn khớp.
- **Transaction:** nhóm nhiều thao tác trong transaction với isolation phù hợp.
- **Atomic command/script:** thực hiện kiểm tra và cập nhật trong một lệnh nguyên tử do backend cung cấp.
- **Distributed lock:** các instance cùng lấy một lock chung qua dịch vụ hỗ trợ; cần lease, timeout và xử lý trường hợp client mất quyền giữ lock.

Với distributed lock, cần cân nhắc lock hết hạn trong khi công việc vẫn đang chạy. Một instance cũ có thể tiếp tục ghi sau khi lease đã hết và instance khác đã lấy lock. Với nghiệp vụ quan trọng, có thể cần fencing token hoặc conditional write để backend từ chối writer cũ.

Map adapter lưu trong bộ nhớ của từng tiến trình không cung cấp lock dùng chung giữa các replica. Nếu ứng dụng cần nhiều instance cùng cập nhật dữ liệu, hãy chọn backend và cơ chế đồng bộ phù hợp thay vì dựa vào tên keyspace giống nhau.

## 12. Không mặc định @Transactional bảo vệ Map adapter

`@Transactional` chỉ cung cấp transaction khi có transaction manager phù hợp và các thao tác tham gia transaction đó. Không phải mọi `KeyValueAdapter` đều hỗ trợ rollback, isolation hoặc transaction nhiều entity.

Với Map adapter, không nên suy luận rằng:

- Hai lần gọi repository trong cùng method tự động rollback cùng nhau.
- Một thao tác đọc rồi ghi được khóa nguyên tử.
- `@Transactional` ngăn mọi thread khác cập nhật cùng key.
- Transaction trong một JVM có thể phối hợp nhiều instance ứng dụng.

Nếu nghiệp vụ cần cập nhật nhiều entity như chuyển tiền, trừ tồn kho và ghi lịch sử trong một đơn vị nguyên tử, hãy dùng backend có transaction/atomic operation đáp ứng yêu cầu. Nếu dữ liệu chỉ là trạng thái tạm trong một tiến trình, có thể dùng khóa ứng dụng nhưng phải chấp nhận giới hạn về độ bền và phạm vi chia sẻ.

## 13. Tránh deadlock và vùng tới hạn quá rộng

Khi một nghiệp vụ cần khóa nhiều ID, hai thread có thể deadlock nếu lấy khóa theo thứ tự khác nhau:

```text
Thread A: khóa item-1 -> chờ item-2
Thread B: khóa item-2 -> chờ item-1
```

Để giảm nguy cơ:

1. Lấy nhiều khóa theo một thứ tự ổn định, ví dụ sắp xếp ID trước khi lấy lock.
2. Giữ vùng tới hạn ngắn và tránh gọi HTTP, gửi email hoặc chờ I/O không cần thiết khi đang giữ lock.
3. Dùng timeout nếu nghiệp vụ cho phép từ chối khi tài nguyên đang bận.
4. Luôn mở lock trong `finally`.
5. Không gọi code có thể lấy một lock khác theo thứ tự không kiểm soát.

Khóa toàn bộ service hoặc toàn bộ Map thường làm giảm concurrency không cần thiết. Chọn phạm vi khóa nhỏ nhất vẫn bảo vệ đầy đủ invariant.

## 14. Kiểm thử cập nhật đồng thời

Kiểm thử concurrency cần điều phối các thread để tạo tranh chấp có chủ đích và xác minh invariant sau khi tất cả công việc hoàn tất. Tránh dùng `Thread.sleep` tùy tiện vì nó không bảo đảm hai thread đã đến đúng điểm cạnh tranh.

Ví dụ dùng `CountDownLatch` để bắt đầu nhiều tác vụ gần như cùng lúc:

```java
int workers = 8;
CountDownLatch ready = new CountDownLatch(workers);
CountDownLatch start = new CountDownLatch(1);
ExecutorService executor = Executors.newFixedThreadPool(workers);

List<Future<?>> tasks = new ArrayList<>();
for (int i = 0; i < workers; i++) {
    tasks.add(executor.submit(() -> {
        ready.countDown();
        start.await();
        inventoryService.decreaseStock("sku-1", 1);
        return null;
    }));
}

ready.await();
start.countDown();
for (Future<?> task : tasks) {
    task.get();
}
executor.shutdown();
```

Sau khi chạy, test cần đọc lại số lượng và xác minh tổng số lần cập nhật hợp lệ. Ví dụ, nếu tồn kho ban đầu là 8 và có 8 yêu cầu trừ một đơn vị, kết quả cuối phải là 0; nếu có nhiều yêu cầu hơn số tồn, chỉ số yêu cầu được chấp nhận mới được trừ.

Các kịch bản nên kiểm tra:

- Nhiều thread cập nhật cùng một ID.
- Nhiều thread cập nhật các ID khác nhau.
- Hai thao tác cạnh tranh khi số lượng còn đúng bằng một yêu cầu.
- Một thao tác thất bại không làm thay đổi dữ liệu.
- Mọi lock đều được mở khi có exception.
- Nếu chạy nhiều instance, kiểm thử cơ chế phối hợp ở backend thay vì chỉ test lock trong JVM.

## 15. Chọn chiến lược theo yêu cầu thực tế

| Tình huống | Lựa chọn khuyến nghị | Lý do |
|---|---|---|
| Bộ đếm cục bộ trong một JVM | `AtomicLong` hoặc `LongAdder` tùy yêu cầu đọc chính xác | Cập nhật giá trị trong bộ nhớ hiệu quả |
| Một mapping cần cập nhật nguyên tử | `ConcurrentHashMap.compute` trên Map do ứng dụng sở hữu | Gộp đọc và cập nhật cho một key |
| Một entity cần read-check-write trong một JVM | Khóa theo ID quanh toàn bộ quy trình | Bảo vệ invariant của nhiều bước |
| Nhiều entity cần thay đổi cùng nhau | Transaction/atomic operation của backend | Cần bảo đảm trên cả nhóm thao tác |
| Nhiều replica cùng cập nhật | CAS, conditional update, transaction hoặc distributed lock | Phối hợp ở phạm vi dùng chung |
| Map adapter chỉ phục vụ test/demo | Có thể dùng lock JVM nếu nhiều thread cùng ghi | Dữ liệu tạm và một tiến trình |
| Dữ liệu nghiệp vụ cần bền vững | Backend có persistence, transaction và backup phù hợp | Map trong bộ nhớ không đáp ứng độ bền |

## 16. Checklist trước khi chọn khóa hoặc atomic operation

| Câu hỏi | Điều cần xác định |
|---|---|
| Cập nhật một giá trị hay nhiều bước? | Chọn atomic operation hoặc khóa bao quanh toàn bộ vùng tới hạn |
| Phạm vi có một key hay nhiều key? | Xác định đơn vị nguyên tử cần bảo vệ |
| Có bao nhiêu JVM/instance? | Khóa local hay cơ chế phân tán |
| Mọi writer có dùng chung cơ chế không? | Tránh đường ghi bỏ qua lock hoặc CAS |
| Entity có mutable không? | Dùng immutable/copy-update hoặc cơ chế bảo vệ object |
| Có nguy cơ lost update không? | Cân nhắc version và conditional write nguyên tử |
| Có cần rollback nhiều thao tác không? | Kiểm tra transaction support thực tế của backend |
| Lock có thể bị giữ lâu không? | Đặt timeout, giữ vùng tới hạn ngắn và mở lock trong `finally` |
| Có nhiều lock không? | Quy định thứ tự lấy lock để tránh deadlock |
| Dữ liệu có cần qua restart không? | Chọn backend bền vững; atomic trong RAM không tạo durability |

Trong Spring Data KeyValue, `ConcurrentHashMap` giúp Map-backed storage chịu được truy cập đồng thời ở cấp cấu trúc dữ liệu. Khi nghiệp vụ cần bảo vệ một chuỗi đọc–kiểm tra–ghi, hãy dùng thao tác nguyên tử nếu adapter/backend cung cấp; nếu chỉ chạy một JVM, có thể dùng khóa đồng bộ quanh toàn bộ vùng tới hạn; nếu nhiều instance cùng cập nhật, cần transaction, CAS, conditional update hoặc distributed lock ở backend. Chọn cơ chế theo phạm vi invariant giúp tránh lost update mà vẫn giữ mức đồng thời phù hợp.
