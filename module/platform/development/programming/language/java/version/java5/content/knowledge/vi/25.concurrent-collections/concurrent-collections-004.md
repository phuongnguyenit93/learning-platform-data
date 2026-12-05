# Phân biệt thao tác đơn nguyên tử với chuỗi thao tác ghép

Concurrent collection cho phép nhiều thread truy cập và cập nhật cấu trúc dữ liệu chung theo hợp đồng thread-safe. Tuy nhiên, việc một collection an toàn khi gọi từng phương thức **không có nghĩa một chuỗi nhiều lời gọi cũng trở thành một thao tác nguyên tử**.

Ví dụ, `ConcurrentHashMap` xử lý an toàn từng lời gọi `containsKey()` và `put()`. Nhưng đoạn `if (!map.containsKey(key)) map.put(key, value)` vẫn có khoảng thời gian giữa hai lời gọi; hai thread có thể cùng thấy key chưa tồn tại rồi cùng thực hiện phần còn lại. Đây là lỗi check-then-act.

Để tránh lỗi, hãy chọn API có thao tác điều kiện nguyên tử như `putIfAbsent`, `remove(key, value)`, `replace(key, oldValue, newValue)` hoặc phép tính theo key như `computeIfAbsent` trên `ConcurrentHashMap`. Nếu bất biến trải qua nhiều key hoặc nhiều cấu trúc dữ liệu, cần một cơ chế phối hợp bao trọn toàn bộ chuỗi.

## 1. Thread-safe từng phương thức khác với nguyên tử cả chuỗi

Một thao tác nguyên tử có thể được các thread khác quan sát như một chuyển đổi hoàn chỉnh theo hợp đồng của API. Không có thread nào quan sát được trạng thái trung gian của chính thao tác đó.

Giả sử hai thread cùng cần tạo mapping cho key `customer-42`:

```java
ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

if (!map.containsKey("customer-42")) {
    map.put("customer-42", "ACTIVE");
}
```

Mỗi lời gọi `containsKey()` và `put()` đều an toàn khi chạy đồng thời. Nhưng cả đoạn `if` không được thực hiện như một đơn vị nguyên tử:

```text
Thread A                         Thread B
--------                         --------
containsKey("customer-42")
  -> false
                                 containsKey("customer-42")
                                   -> false
put("customer-42", "ACTIVE")
                                 put("customer-42", "ACTIVE")

Hai thread đều đi qua nhánh "chưa tồn tại".
```

Trong ví dụ đơn giản này, hai lần put cùng giá trị có thể không làm lộ hậu quả rõ ràng. Nhưng nếu nhánh `if` tạo tài nguyên, tăng bộ đếm, ghi audit hoặc gửi thông báo, tác dụng phụ có thể xảy ra hai lần. Nếu hai thread ghi giá trị khác nhau, kết quả cuối còn phụ thuộc lần cập nhật nào thắng.

**Quy tắc:** kiểm tra và hành động phụ thuộc vào kết quả kiểm tra phải được thực hiện trong cùng một thao tác nguyên tử hoặc dưới một cơ chế đồng bộ chung.

## 2. Dùng putIfAbsent cho thao tác tạo mapping nếu chưa có

`ConcurrentMap.putIfAbsent(key, value)` thực hiện kiểm tra và chèn mapping như một thao tác nguyên tử:

- Nếu key chưa có mapping, chèn value mới và trả `null`.
- Nếu key đã có mapping, giữ mapping hiện tại và trả về value đang được ánh xạ.

Ví dụ:

```java
ConcurrentMap<String, String> statuses =
        new ConcurrentHashMap<String, String>();

String previous = statuses.putIfAbsent("customer-42", "INITIALIZING");

if (previous == null) {
    // Thread này đã chèn mapping thành công.
    initializeCustomer("customer-42");
    statuses.replace("customer-42", "INITIALIZING", "ACTIVE");
} else {
    // Mapping đã tồn tại; không giả định nó đã READY/ACTIVE.
    useExistingStatus(previous);
}
```

Chỉ một thread có thể nhận `null` từ thao tác `putIfAbsent` cho mapping đang vắng mặt tại thời điểm cạnh tranh đó. Các thread khác nhận value đã tồn tại.

### 2.1. putIfAbsent không làm side effect bên ngoài trở thành nguyên tử

Trong ví dụ trên, `putIfAbsent` chỉ nguyên tử đối với mapping trong map. Nếu `initializeCustomer()` cần tạo nhiều bản ghi database, gửi message và cập nhật cache, các side effect đó không tự động nằm trong giao dịch nguyên tử với thao tác map.

Nếu khởi tạo thất bại sau khi mapping đã được chèn, map có thể giữ trạng thái chưa hoàn chỉnh. Hãy xác định rõ trạng thái trung gian và cách retry/rollback:

- Dùng trạng thái như `INITIALIZING`, `READY`, `FAILED` nếu các caller cần quan sát tiến trình.
- Lưu trạng thái bền vững trong transaction/database nếu bất biến phải tồn tại qua restart.
- Dùng một object đại diện cho tiến trình khởi tạo nếu nhiều caller cần cùng chờ một kết quả.
- Không xem map trong bộ nhớ là cơ chế giao dịch cho nhiều hệ thống bên ngoài.

### 2.2. Tạo value trước putIfAbsent có thể tốn công nhiều lần

`putIfAbsent` nhận value đã được tạo. Vì vậy nhiều thread có thể cùng chạy constructor hoặc phép tính trước lời gọi, dù cuối cùng chỉ một value được lưu:

```java
Resource candidate = createResource();
Resource existing = resources.putIfAbsent(key, candidate);

if (existing != null) {
    candidate.close(); // Candidate thua cuộc không được lưu.
}
```

Nếu tạo resource có chi phí hoặc side effect, phải đóng candidate thua cuộc và cân nhắc API khởi tạo lazy. Không giả định `putIfAbsent` chỉ khiến một thread thực hiện biểu thức tạo value.

## 3. Conditional replace và remove

`ConcurrentMap` cung cấp các thao tác điều kiện nguyên tử để cập nhật hoặc xóa mapping chỉ khi giá trị hiện tại khớp với kỳ vọng.

### 3.1. replace(key, oldValue, newValue)

Thao tác này chỉ thay mapping nếu key hiện đang ánh xạ tới `oldValue`:

```java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();

states.put("job-17", "READY");

boolean changed = states.replace(
        "job-17", "READY", "RUNNING");

if (changed) {
    // Chuyển trạng thái READY -> RUNNING thành công.
} else {
    // Trạng thái đã thay đổi hoặc key không tồn tại.
}
```

Đây là cách thực hiện một chuyển trạng thái có điều kiện mà không tách thành `get()` rồi `put()`. Nếu nhiều worker cùng tranh lấy một job ở trạng thái `READY`, chỉ một worker thay thành `RUNNING` thành công.

### 3.2. remove(key, value)

Có thể xóa mapping chỉ khi giá trị hiện tại vẫn bằng giá trị mong đợi:

```java
boolean removed = states.remove("job-17", "COMPLETED");
```

Điều này hữu ích khi một thread dọn trạng thái cũ nhưng không được phép xóa một mapping mới hơn vừa được thread khác cập nhật.

### 3.3. replace(key, value) không kiểm tra trạng thái cũ

Overload `replace(key, value)` thay giá trị nếu key đang tồn tại. Nó không kiểm tra rằng giá trị hiện tại vẫn bằng giá trị mà caller đã đọc trước đó:

```java
String current = states.get("job-17");
if (current != null) {
    states.replace("job-17", "RUNNING");
}
```

Nếu cần bảo đảm chuyển từ một trạng thái cụ thể, dùng overload ba tham số `replace(key, oldValue, newValue)`. Chọn API theo điều kiện nghiệp vụ cần bảo vệ.

## 4. computeIfAbsent cho khởi tạo lazy theo key

Từ Java 8, `ConcurrentHashMap` cung cấp `computeIfAbsent(key, mappingFunction)`. Với implementation này, phép tính mapping được thực hiện nguyên tử cho key theo hợp đồng API; các thread cạnh tranh không cùng tạo mapping thành công độc lập cho cùng lần key đang vắng mặt.

Ví dụ:

```java
ConcurrentHashMap<String, Config> configs =
        new ConcurrentHashMap<String, Config>();

Config config = configs.computeIfAbsent(
        "region-1",
        key -> loadConfig(key)
);
```

Nếu key chưa có, hàm mapping tạo value và đưa mapping vào map. Nếu key đã có, trả về value hiện tại mà không cần chạy hàm mapping cho key đó.

`computeIfAbsent` hữu ích khi tạo cache entry theo key, khởi tạo cấu trúc phụ trợ cho từng khách hàng/partition hoặc tạo object quản lý trạng thái theo định danh.

### 4.1. Mapping function cần ngắn và đơn giản

Trong `ConcurrentHashMap`, phép tính cho key được thực hiện nguyên tử và có thể làm một số cập nhật cạnh tranh phải chờ. Vì vậy mapping function nên:

- Kết thúc nhanh, không chờ I/O hoặc network.
- Không gọi lại các phép cập nhật map có thể gây đệ quy trên cùng map.
- Không sửa chính map trong lúc tính mapping.
- Tránh khóa ngoài có thể tạo deadlock với các thread đang cập nhật map.
- Chỉ tạo value và trả về value phù hợp.

Không dùng mapping function như một nơi chạy quy trình nghiệp vụ dài:

```java
// Không nên: mapping function thực hiện nhiều side effect và I/O.
cache.computeIfAbsent(customerId, id -> {
    Customer customer = remoteService.loadCustomer(id);
    database.insertAudit(customer);
    notificationService.sendWelcome(customer);
    return buildCacheEntry(customer);
});
```

Tách phần tải dữ liệu hoặc side effect ra khỏi vùng tính mapping nếu chúng có thể chậm, cần retry riêng hoặc phải phối hợp transaction. Nếu nhiều thread cần cùng chờ một lần tải, có thể lưu một abstraction biểu diễn tiến trình (ví dụ `FutureTask` hoặc `CompletableFuture`) làm value; khi đó phải thiết kế rõ xử lý lỗi, timeout và loại bỏ entry thất bại.

### 4.2. Null và exception trong mapping function

Với `ConcurrentHashMap`, mapping function trả `null` thì không tạo mapping. Nếu hàm ném exception, mapping không được cài đặt thành công và exception được truyền về caller. Lần gọi sau có thể thử tính lại.

Điều đó có nghĩa `computeIfAbsent` không phải cơ chế cache kết quả thất bại vĩnh viễn. Nếu muốn lưu trạng thái lỗi, cần biểu diễn lỗi bằng một value không-null hoặc một trạng thái riêng theo hợp đồng ứng dụng.

### 4.3. Phân biệt API Java 5 và API bổ sung sau

Các thao tác `putIfAbsent`, `remove(key, value)` và `replace(key, oldValue, newValue)` thuộc hợp đồng `ConcurrentMap` từ Java 5. `computeIfAbsent`, `compute`, `merge` và các phương thức tính toán theo key được bổ sung từ Java 8.

Khi ứng dụng còn hỗ trợ JDK cũ, kiểm tra baseline biên dịch trước khi dùng API Java 8+. Các API này vẫn được dùng trong Java hiện đại; không cần dựa vào những lớp hoặc cơ chế đồng thời đã lỗi thời.

## 5. compute và merge cho cập nhật nguyên tử theo key

`ConcurrentHashMap.compute(key, remappingFunction)` cho phép tính mapping mới từ key và giá trị hiện tại. `merge(key, value, remappingFunction)` kết hợp value mới với mapping hiện tại hoặc chèn value nếu key chưa có.

Ví dụ đếm số lần theo từng loại sự kiện:

```java
ConcurrentHashMap<String, Integer> counts =
        new ConcurrentHashMap<String, Integer>();

counts.merge("LOGIN", 1, (oldCount, one) -> oldCount + one);
counts.merge("LOGIN", 1, (oldCount, one) -> oldCount + one);
```

Phép cập nhật cho một key được thực hiện nguyên tử theo hợp đồng `ConcurrentHashMap`. Nếu có nhiều thread cùng tăng một key, không dùng mẫu `get()` rồi `put()` vì có thể mất cập nhật.

Với bộ đếm có contention cao, `ConcurrentHashMap<String, LongAdder>` thường phù hợp hơn:

```java
ConcurrentHashMap<String, LongAdder> counts =
        new ConcurrentHashMap<String, LongAdder>();

counts.computeIfAbsent("LOGIN", key -> new LongAdder())
      .increment();
```

`LongAdder` được bổ sung từ Java 8 và tối ưu cho cập nhật cộng dồn cạnh tranh cao. `sum()` là phép tổng hợp quan sát các cập nhật; khi nhiều thread vẫn đang cập nhật, kết quả không phải snapshot nguyên tử tại một thời điểm. Nếu cần một giá trị chính xác tại ranh giới nghiệp vụ, phải phối hợp việc dừng/đồng bộ writer hoặc chọn cấu trúc phù hợp với yêu cầu đó.

## 6. Atomic từng key không bảo vệ invariant nhiều key

Giả sử một tài khoản có hai mapping `available` và `reserved`. Nghiệp vụ yêu cầu tổng hai giá trị luôn bằng 100. Cập nhật từng key bằng `replace` không tự bảo đảm invariant tổng thể:

```java
ConcurrentMap<String, Integer> balances =
        new ConcurrentHashMap<String, Integer>();
balances.put("available", 100);
balances.put("reserved", 0);

// Hai thao tác riêng lẻ có thể được thread khác quan sát
// ở trạng thái trung gian giữa hai lần cập nhật.
balances.put("available", 70);
balances.put("reserved", 30);
```

Giữa hai lần put, thread đọc có thể thấy `available = 70` nhưng `reserved = 0`. Mỗi lần put là thread-safe, nhưng chuỗi hai cập nhật không nguyên tử.

### 6.1. Dùng một lock bao quanh toàn bộ invariant

Nếu mọi đường đọc và ghi hai giá trị đều tuân thủ cùng một lock:

```java
final Object balanceLock = new Object();
final Map<String, Integer> balances =
        new HashMap<String, Integer>();
balances.put("available", 100);
balances.put("reserved", 0);

void reserve(int amount) {
    synchronized (balanceLock) {
        int available = balances.get("available");
        int reserved = balances.get("reserved");

        if (available < amount) {
            throw new IllegalStateException("insufficient balance");
        }

        balances.put("available", available - amount);
        balances.put("reserved", reserved + amount);
    }
}

int total() {
    synchronized (balanceLock) {
        return balances.get("available") + balances.get("reserved");
    }
}
```

Ví dụ dùng `HashMap` bên trong một lock duy nhất. Tính đúng phụ thuộc vào việc **mọi truy cập liên quan** đều khóa `balanceLock`; nếu một thread đọc map mà không khóa, bảo đảm invariant bị phá vỡ.

Nếu cần giữ `ConcurrentHashMap` vì các thao tác độc lập khác, vẫn có thể dùng một lock riêng cho giao dịch nhiều key. Nhưng phải bảo đảm tất cả đường truy cập tới các key thuộc invariant đều tuân thủ lock đó; trộn truy cập có khóa và không khóa sẽ làm logic khó suy luận.

### 6.2. Đóng gói trạng thái thành một value duy nhất

Một lựa chọn khác là lưu hai trường trong một object trạng thái immutable rồi thay mapping bằng một thao tác atomic theo key:

```java
final class Balance {
    final int available;
    final int reserved;

    Balance(int available, int reserved) {
        this.available = available;
        this.reserved = reserved;
    }
}

ConcurrentHashMap<String, Balance> accountStates =
        new ConcurrentHashMap<String, Balance>();
accountStates.put("account-1", new Balance(100, 0));

accountStates.compute("account-1", (key, current) -> {
    if (current.available < 30) {
        throw new IllegalStateException("insufficient balance");
    }
    return new Balance(
            current.available - 30,
            current.reserved + 30);
});
```

Hai trường được thay thế cùng nhau vì chúng nằm trong một object value được cập nhật qua một phép tính nguyên tử theo key. Cách này phù hợp khi invariant nằm trong một mapping. Nó không tự giải quyết invariant trải qua nhiều key hoặc nhiều hệ thống bên ngoài.

## 7. Đối tượng value mutable vẫn cần đồng bộ riêng

Concurrent collection bảo vệ thao tác trên cấu trúc collection và cung cấp memory consistency khi công bố phần tử. Nó không tự làm object được lưu bên trong trở thành thread-safe.

Ví dụ:

```java
ConcurrentHashMap<String, List<String>> groups =
        new ConcurrentHashMap<String, List<String>>();

List<String> names = groups.computeIfAbsent(
        "admins", key -> new ArrayList<String>());

names.add("alice");
```

`computeIfAbsent` bảo đảm việc tạo mapping cho key theo hợp đồng `ConcurrentHashMap`, nhưng `ArrayList` trả về vẫn không thread-safe. Nhiều thread cùng gọi `names.add()` có thể gây race.

Các hướng xử lý:

- Dùng value immutable và thay toàn bộ value bằng `compute`/`replace`.
- Dùng một collection đồng thời làm value, ví dụ `ConcurrentLinkedQueue<String>` nếu semantics phù hợp.
- Bọc value bằng lock và bảo đảm mọi truy cập tới value dùng cùng lock.
- Dùng `CopyOnWriteArrayList` nếu số lần đọc nhiều, cập nhật ít và chi phí copy khi ghi chấp nhận được.

Không chỉ nhìn thấy `ConcurrentHashMap` là kết luận toàn bộ object graph bên trong đã thread-safe.

## 8. Iterator và size của concurrent collection không phải snapshot giao dịch

Iterator của nhiều concurrent collection như `ConcurrentHashMap` là **weakly consistent**:

- Không ném `ConcurrentModificationException` chỉ vì thread khác cập nhật map trong lúc duyệt.
- Có thể phản ánh một số cập nhật xảy ra sau khi iterator được tạo.
- Không bảo đảm nhìn thấy tất cả thay đổi mới nhất trong một snapshot duy nhất.
- Không khóa map trong suốt vòng lặp.

Ví dụ:

```java
for (Map.Entry<String, String> entry : map.entrySet()) {
    process(entry.getKey(), entry.getValue());
}
```

Thread khác có thể thêm, cập nhật hoặc xóa mapping trong lúc duyệt. Vòng lặp vẫn an toàn theo hợp đồng iterator, nhưng tập entry quan sát được không phải ảnh chụp nhất quán tại một thời điểm.

Tương tự, `size()` trên concurrent collection trong lúc cập nhật đồng thời có thể chỉ là giá trị quan sát tạm thời. Không dùng nó như khóa hoặc reservation:

```java
if (map.size() < 100) {
    map.put(key, value);
}
```

Nhiều thread có thể cùng thấy size nhỏ hơn 100 rồi cùng chèn, khiến giới hạn bị vượt. Nếu cần quota toàn cục chính xác, dùng semaphore, lock bao quanh kiểm tra và cập nhật, hoặc một cơ chế giao dịch phù hợp. Chỉ dùng `size()` để metrics/ước lượng khi có cập nhật đồng thời.

## 9. Synchronized wrapper và concurrent collection có hợp đồng khác nhau

`Collections.synchronizedMap(map)` tạo wrapper đồng bộ hóa từng lời gọi phương thức. Tuy nhiên, chuỗi nhiều lời gọi vẫn cần khóa wrapper:

```java
Map<String, String> map =
        Collections.synchronizedMap(new HashMap<String, String>());

synchronized (map) {
    if (!map.containsKey("k")) {
        map.put("k", "v");
    }
}
```

Khi duyệt synchronized wrapper, cũng cần đồng bộ trên chính wrapper trong toàn bộ vòng lặp theo hợp đồng của `Collections.synchronizedMap`.

Với `ConcurrentHashMap`, có các thao tác nguyên tử theo key như `putIfAbsent`, `replace`, `remove(key, value)` và các phép tính theo key. Không cần khóa toàn map chỉ để dùng các thao tác này.

Chọn cấu trúc theo nhu cầu:

| Nhu cầu | Lựa chọn thường phù hợp |
| --- | --- |
| Nhiều thread đọc/ghi các key độc lập, cần thao tác điều kiện theo key | `ConcurrentHashMap` |
| Muốn giữ một map thường và đồng bộ mọi truy cập qua một monitor | `Collections.synchronizedMap` |
| Cần giao dịch nguyên tử nhiều key | Một lock chung, một object trạng thái duy nhất hoặc transaction store |
| Cần snapshot nhất quán cho toàn map | Cơ chế snapshot/copy hoặc khóa đọc/ghi phù hợp với yêu cầu |

## 10. Memory consistency khi đưa phần tử vào concurrent collection

Concurrent collection không chỉ bảo vệ cấu trúc dữ liệu. Hợp đồng memory consistency của `ConcurrentMap` quy định các hành động trong một thread trước khi đặt object làm key hoặc value happens-before các hành động tiếp theo ở thread khác khi truy cập hoặc gỡ chính object đó khỏi map.

Ví dụ:

```java
final class UserConfig {
    int retryLimit;
    String endpoint;
}

UserConfig config = new UserConfig();
config.retryLimit = 3;
config.endpoint = "https://service.internal";

configs.put("billing", config);
```

Thread khác lấy object qua map:

```java
UserConfig config = configs.get("billing");
if (config != null) {
    use(config.retryLimit, config.endpoint);
}
```

Các thao tác ghi trước khi đặt object vào concurrent map được công bố cho thread truy cập object đó qua map. Không cần `volatile` cho từng trường chỉ để công bố trạng thái ban đầu này.

Nếu producer tiếp tục sửa `config` sau khi put trong khi consumer đọc, các thay đổi sau put cần đồng bộ riêng. Publication an toàn ban đầu không biến value mutable thành immutable.

## 11. Cách chọn API theo loại bất biến

| Bất biến cần bảo vệ | API/cơ chế phù hợp | Phạm vi bảo đảm |
| --- | --- | --- |
| Chỉ tạo mapping nếu key chưa có | `putIfAbsent` hoặc `computeIfAbsent` | Một key |
| Chuyển trạng thái nếu giá trị hiện tại đúng kỳ vọng | `replace(key, old, new)` | Một key |
| Xóa mapping nếu giá trị vẫn đúng kỳ vọng | `remove(key, value)` | Một key |
| Tính lại giá trị từ mapping hiện tại | `compute`, `merge` | Một key |
| Cập nhật bộ đếm độc lập theo key | `merge`, `AtomicInteger`, `LongAdder` tùy workload | Giá trị/bộ đếm |
| Giữ tổng hoặc invariant qua nhiều key | Lock chung hoặc một state object duy nhất | Toàn bộ invariant được bảo vệ |
| Bảo vệ mutation bên trong value | Value immutable, concurrent value hoặc lock riêng | Object value |
| Giới hạn tổng số entry chính xác | Semaphore/lock kết hợp cập nhật | Toàn bộ quota |

Trước khi chọn API, hãy mô tả invariant bằng câu cụ thể. Ví dụ “mỗi job chỉ được một worker chuyển từ READY sang RUNNING” khác với “hai số dư luôn có tổng bằng 100”. Trường hợp đầu phù hợp với conditional replace trên một key; trường hợp sau cần bảo vệ cả hai giá trị trong cùng một vùng nguyên tử.

## 12. Lỗi thường gặp

| Lỗi | Vì sao sai | Hướng xử lý |
| --- | --- | --- |
| `containsKey()` rồi `put()` | Hai lời gọi không tạo thành một thao tác nguyên tử | Dùng `putIfAbsent` |
| `get()` rồi `put()` để tăng bộ đếm | Hai thread có thể ghi đè kết quả của nhau | Dùng `merge`, `compute` hoặc atomic counter |
| Tạo resource trước `putIfAbsent` rồi bỏ candidate thua | Resource thừa có thể rò rỉ | Đóng candidate không được lưu hoặc dùng lazy computation phù hợp |
| Dùng `computeIfAbsent` cho I/O dài | Giữ vùng tính mapping lâu, ảnh hưởng cập nhật cạnh tranh | Tách I/O và quản lý tiến trình tải riêng |
| Mapping function đệ quy cập nhật cùng map | Có thể gây lỗi recursive update hoặc hành vi không hợp lệ | Giữ mapping function ngắn, không sửa map trong lúc tính |
| Nghĩ `putIfAbsent` làm side effect ngoài map đúng một lần | Nó chỉ nguyên tử với mapping, không với database/message | Dùng transaction/idempotency hoặc state machine riêng |
| Dùng `replace(key, value)` khi cần kiểm tra trạng thái cũ | Overload này không so sánh giá trị kỳ vọng | Dùng `replace(key, oldValue, newValue)` |
| Dùng concurrent map chứa `ArrayList` rồi sửa đồng thời | Value vẫn là mutable collection không thread-safe | Dùng immutable value, concurrent collection hoặc lock |
| Duyệt map rồi coi đó là snapshot | Iterator weakly consistent | Tạo snapshot hoặc đồng bộ nếu cần ảnh chụp nhất quán |
| Dùng `size()` để giữ quota | Nhiều thread có thể cùng qua kiểm tra | Dùng lock/semaphore hoặc transaction |
| Nghĩ atomic theo key bảo vệ nhiều key | Thao tác trên key khác nhau có thể xen kẽ | Lock chung hoặc đóng gói state |
| Dùng synchronized wrapper nhưng duyệt không khóa | Iterator cần khóa wrapper trong toàn bộ vòng lặp | `synchronized(map)` khi duyệt |

## 13. Bài tập thực hành

### Bài 1 — Check-then-act

Hai thread cùng chạy:

```java
if (!map.containsKey("order-1")) {
    map.put("order-1", "CREATED");
    sendCreatedEvent();
}
```

**Câu hỏi:** vì sao `ConcurrentHashMap` vẫn không bảo đảm `sendCreatedEvent()` chỉ chạy một lần?

**Đáp án:** `containsKey` và `put` là hai thao tác riêng; cả hai thread có thể cùng thấy key chưa tồn tại. Dùng `putIfAbsent` và chỉ thread nhận `null` mới thực hiện bước tiếp theo. Nếu side effect cần exactly-once qua restart hoặc nhiều hệ thống, phải có idempotency/transaction riêng.

### Bài 2 — Chuyển trạng thái có điều kiện

Nhiều worker cùng nhận job ở trạng thái `READY`. Cần đúng một worker chuyển nó sang `RUNNING`. Nên dùng API nào?

**Đáp án:** `replace(key, "READY", "RUNNING")`. Đây là phép thay có điều kiện nguyên tử theo key; chỉ một worker có thể đổi trạng thái từ giá trị kỳ vọng.

### Bài 3 — computeIfAbsent có làm list thread-safe?

Nhiều thread cùng lấy list qua `map.computeIfAbsent("team", key -> new ArrayList<>())`, rồi cùng gọi `add`.

**Đáp án:** không. Map bảo vệ việc tạo mapping nhưng `ArrayList` vẫn không thread-safe. Dùng collection đồng thời làm value, immutable snapshot hoặc lock bảo vệ các thao tác trên list.

### Bài 4 — Giới hạn tổng số mapping

Một map cần tối đa 100 key. Nhiều thread cùng kiểm tra `map.size() < 100` rồi chèn key mới. Vì sao giới hạn có thể bị vượt?

**Đáp án:** size là quan sát tạm thời; nhiều thread có thể cùng thấy còn chỗ. Dùng semaphore/lock bao quanh cả kiểm tra và chèn hoặc cơ chế quota giao dịch.

### Bài 5 — Hai key và invariant chung

Một thao tác chuyển 30 đơn vị từ `available` sang `reserved`. Mỗi lần `put` là thread-safe. Vì sao reader vẫn có thể thấy trạng thái trung gian?

**Đáp án:** hai put là hai thao tác riêng; reader có thể xen giữa chúng. Dùng lock chung cho mọi reader/writer liên quan hoặc gộp cả hai trường vào một immutable state và thay state bằng một phép cập nhật nguyên tử.

### Bài 6 — Iterator trong lúc cập nhật

Một thread duyệt `ConcurrentHashMap.entrySet()` trong khi thread khác thêm/xóa mapping. Có thể dựa vào iterator để lấy snapshot nhất quán của toàn map không?

**Đáp án:** không. Iterator weakly consistent, có thể phản ánh một số thay đổi nhưng không đại diện snapshot tại một thời điểm. Nếu cần snapshot, phải tạo bản sao theo cơ chế đồng bộ phù hợp.

## Ghi nhớ

- Thread-safe từng phương thức không làm một chuỗi check-then-act trở thành nguyên tử.
- Dùng `putIfAbsent`, `replace(key, old, new)`, `remove(key, value)` hoặc `computeIfAbsent` để bảo vệ thao tác điều kiện trên một key.
- `computeIfAbsent`, `compute` và `merge` của `ConcurrentHashMap` hữu ích cho cập nhật theo key; mapping function cần ngắn, không block và không cập nhật đệ quy cùng map.
- `putIfAbsent` chỉ nguyên tử với mapping trong collection, không biến side effect database hoặc network thành exactly-once.
- Concurrent map không làm value mutable trở thành thread-safe; cần immutable value, concurrent value hoặc lock riêng.
- Iterator weakly consistent và `size()` trong lúc cập nhật không phải snapshot hay reservation.
- Bất biến trải qua nhiều key cần một lock chung, một state object được cập nhật nguyên tử hoặc transaction phù hợp.
- Hãy mô tả invariant trước rồi chọn API có phạm vi nguyên tử đúng với invariant đó.
