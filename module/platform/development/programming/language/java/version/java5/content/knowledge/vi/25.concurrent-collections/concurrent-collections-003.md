# putIfAbsent, replace và remove có điều kiện

## 1. Vì sao cần các thao tác cập nhật nguyên tử?

Khi nhiều luồng cùng truy cập một map, một thao tác đọc rồi ghi thường không đủ để bảo vệ trạng thái. Ví dụ, hai luồng cùng kiểm tra một khóa chưa tồn tại rồi cùng gọi `put`; cả hai đều có thể nghĩ mình là bên khởi tạo, và lần ghi sau có thể ghi đè kết quả của lần ghi trước.

Các interface và lớp trong `java.util.concurrent` cung cấp những thao tác kết hợp kiểm tra với cập nhật trong một bước nguyên tử:

- `putIfAbsent(key, value)`: chỉ thêm nếu khóa chưa có ánh xạ.
- `replace(key, value)`: chỉ thay giá trị nếu khóa đang tồn tại.
- `replace(key, oldValue, newValue)`: chỉ thay nếu giá trị hiện tại vẫn bằng giá trị mong đợi.
- `remove(key, value)`: chỉ xóa nếu giá trị hiện tại vẫn bằng giá trị mong đợi.

Các phương thức này có từ Java 5 trong hợp đồng `ConcurrentMap` và vẫn là nền tảng quan trọng khi làm việc với `ConcurrentHashMap` trong Java hiện đại.

Chúng đặc biệt hữu ích khi triển khai cache, đăng ký tài nguyên theo khóa, chuyển trạng thái công việc, chống ghi đè dữ liệu mới và dọn dẹp một mapping chỉ khi nó vẫn thuộc về thao tác hiện tại.

## 2. ConcurrentMap và ConcurrentHashMap

`ConcurrentMap<K, V>` là interface mở rộng `Map<K, V>`, định nghĩa các thao tác cập nhật phù hợp với truy cập đồng thời. `ConcurrentHashMap<K, V>` là implementation phổ biến cung cấp khả năng đọc và cập nhật an toàn luồng với hiệu năng tốt khi nhiều luồng truy cập.

Ví dụ khai báo:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, String> statuses =
        new ConcurrentHashMap<String, String>();
```

Nên khai báo biến theo interface `ConcurrentMap` khi chỉ cần các thao tác đồng thời được định nghĩa bởi hợp đồng này. Dùng kiểu cụ thể `ConcurrentHashMap` khi cần API riêng của implementation, ví dụ các phương thức quan sát hoặc cấu hình chuyên biệt.

Các phương thức `putIfAbsent`, `replace` và `remove(key, value)` được định nghĩa trong `ConcurrentMap`, nên có thể dùng với các implementation khác đáp ứng hợp đồng. Hành vi về null và hiệu năng cụ thể phụ thuộc implementation.

Trong các ví dụ của bài, dùng `ConcurrentHashMap` để có quy tắc rõ ràng: implementation này **không chấp nhận khóa null hoặc giá trị null**.

## 3. putIfAbsent: chỉ thêm khi khóa chưa có

Chữ ký:

```java
V putIfAbsent(K key, V value);
```

Phương thức kiểm tra và thêm mapping như một thao tác nguyên tử:

- Nếu khóa chưa được ánh xạ, thêm `key -> value` và trả về `null`.
- Nếu khóa đã có giá trị, giữ nguyên mapping hiện tại và trả về giá trị đang được ánh xạ.
- Với `ConcurrentHashMap`, null không được phép làm khóa hoặc giá trị, nên kết quả `null` biểu thị khóa chưa có mapping trước thao tác thành công.

Ví dụ:

```java
ConcurrentMap<String, String> users =
        new ConcurrentHashMap<String, String>();

String previous = users.putIfAbsent("u-100", "An");
System.out.println(previous);          // null
System.out.println(users.get("u-100")); // An

String second = users.putIfAbsent("u-100", "Binh");
System.out.println(second);             // An
System.out.println(users.get("u-100")); // An
```

Lần gọi thứ nhất tạo mapping. Lần gọi thứ hai không ghi đè giá trị hiện tại.

Đây là lựa chọn phù hợp cho thao tác “đăng ký nếu chưa có”, “khởi tạo mặc định nếu chưa được tạo” hoặc “chỉ một bên giành quyền tạo mapping cho khóa”.

### 3.1. Không thay thế bằng containsKey rồi put

Cách viết sau có race condition:

```java
if (!users.containsKey("u-100")) {
    users.put("u-100", "An");
}
```

Hai luồng có thể cùng thực hiện `containsKey` và đều nhận `false`. Sau đó cả hai cùng gọi `put`; mapping cuối cùng phụ thuộc thứ tự ghi. Kiểm tra và cập nhật đã bị tách thành hai thao tác độc lập.

Dùng:

```java
String previous = users.putIfAbsent("u-100", "An");

if (previous == null) {
    System.out.println("Luồng này đã tạo mapping");
} else {
    System.out.println("Mapping đã tồn tại: " + previous);
}
```

Với `ConcurrentHashMap`, chỉ một lời gọi có thể quan sát trạng thái absent và thực hiện việc thêm thành công cho một thời điểm cạnh tranh cụ thể. Các luồng khác nhận giá trị đã được thiết lập.

## 4. Dùng putIfAbsent để khởi tạo cache theo khóa

Một tình huống phổ biến là nhiều request cùng yêu cầu một cấu hình hoặc metadata. Ta muốn giữ một giá trị trong cache nếu chưa có.

```java
final class Config {
    private final String endpoint;

    Config(String endpoint) {
        this.endpoint = endpoint;
    }

    String getEndpoint() {
        return endpoint;
    }
}

ConcurrentMap<String, Config> cache =
        new ConcurrentHashMap<String, Config>();

Config candidate = new Config(loadEndpointFromSource());

Config existing = cache.putIfAbsent("service-A", candidate);
Config actual = existing == null ? candidate : existing;

System.out.println(actual.getEndpoint());
```

Nếu nhiều luồng cùng khởi tạo, chỉ một candidate được lưu vào map. Các luồng còn lại nhận giá trị đã có và nên sử dụng giá trị đó.

**Lưu ý về chi phí khởi tạo:** `putIfAbsent` chỉ làm thao tác đưa mapping vào map nguyên tử; biểu thức tạo `candidate` vẫn được thực hiện trước khi gọi. Vì vậy, nhiều luồng có thể cùng thực hiện `loadEndpointFromSource()` và tạo nhiều object, dù chỉ một object được giữ trong map.

Nếu cần tránh thực hiện phép tính khởi tạo dư thừa, Java 8+ có thể cân nhắc `ConcurrentHashMap.computeIfAbsent`. Phương thức này có ngữ nghĩa tính toán theo khóa trong implementation ConcurrentHashMap, nhưng hàm mapping nên ngắn, không block lâu và không cập nhật đệ quy cùng map. Với API Java 5, `putIfAbsent` vẫn hữu ích khi việc tạo candidate rẻ hoặc có thể chấp nhận nhiều luồng cùng tính toán.

## 5. replace(key, value): thay giá trị nếu mapping tồn tại

Chữ ký:

```java
V replace(K key, V value);
```

Phương thức thay giá trị của khóa **chỉ khi khóa đang được ánh xạ**:

- Nếu khóa tồn tại, cập nhật sang giá trị mới và trả về giá trị cũ.
- Nếu khóa không tồn tại, không thêm mapping mới và trả về `null`.

Ví dụ:

```java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();

states.put("job-1", "QUEUED");

String old = states.replace("job-1", "RUNNING");
System.out.println(old);                    // QUEUED
System.out.println(states.get("job-1"));    // RUNNING

String missing = states.replace("job-2", "RUNNING");
System.out.println(missing);                // null
System.out.println(states.containsKey("job-2")); // false
```

Khác với `put`, `replace(key, value)` không tạo mapping khi khóa vắng mặt. Điều này hữu ích khi chỉ muốn cập nhật một bản ghi đã được đăng ký, không muốn vô tình tạo mới khi có lỗi định danh hoặc trạng thái.

Với `ConcurrentHashMap`, giá trị null không được phép, vì vậy kết quả null có nghĩa là khóa không tồn tại tại thời điểm thao tác. Không dùng cùng cách diễn giải này cho một implementation cho phép giá trị null nếu không xét hợp đồng cụ thể của nó.

## 6. replace(key, oldValue, newValue): cập nhật có điều kiện

Chữ ký:

```java
boolean replace(K key, V oldValue, V newValue);
```

Đây là thao tác so sánh rồi thay thế nguyên tử:

- Nếu mapping hiện tại của `key` vẫn có giá trị bằng `oldValue`, thay bằng `newValue` và trả `true`.
- Nếu khóa không tồn tại hoặc giá trị hiện tại không còn bằng `oldValue`, không thay đổi mapping và trả `false`.

Ví dụ:

```java
ConcurrentMap<String, String> jobs =
        new ConcurrentHashMap<String, String>();

jobs.put("job-42", "QUEUED");

boolean claimed = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);

System.out.println(claimed); // true
System.out.println(jobs.get("job-42")); // RUNNING

boolean secondClaim = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);

System.out.println(secondClaim); // false
```

Luồng đầu tiên chuyển trạng thái từ `QUEUED` sang `RUNNING`. Khi luồng khác thử chuyển cùng trạng thái cũ, thao tác thất bại vì giá trị hiện tại đã là `RUNNING`.

Đây là cách đơn giản để thực hiện chuyển trạng thái kiểu compare-and-set trên một mapping: chỉ cập nhật khi trạng thái vẫn đúng như điều kiện mà caller quan sát hoặc mong đợi.

### 6.1. Tránh mẫu get rồi replace vô điều kiện

Mẫu sau không an toàn:

```java
String current = jobs.get("job-42");

if ("QUEUED".equals(current)) {
    jobs.replace("job-42", "RUNNING");
}
```

Giữa `get` và `replace`, luồng khác có thể đã đổi trạng thái sang `CANCELLED`. Lời gọi `replace(key, value)` sau đó vẫn thay thế mapping hiện tại, dù nó không còn là `QUEUED`.

Dùng overload có ba tham số:

```java
boolean changed = jobs.replace(
        "job-42",
        "QUEUED",
        "RUNNING"
);
```

Phần kiểm tra giá trị cũ và ghi giá trị mới được thực hiện nguyên tử đối với mapping đó.

## 7. remove(key, value): chỉ xóa khi giá trị vẫn đúng

Chữ ký:

```java
boolean remove(Object key, Object value);
```

Phương thức chỉ xóa mapping nếu khóa hiện đang ánh xạ tới một giá trị bằng `value`:

- Nếu mapping tồn tại và giá trị hiện tại bằng giá trị mong đợi, xóa và trả `true`.
- Nếu khóa không tồn tại hoặc giá trị đã đổi, giữ nguyên mapping và trả `false`.

Ví dụ:

```java
ConcurrentMap<String, String> jobs =
        new ConcurrentHashMap<String, String>();

jobs.put("job-7", "DONE");

boolean removed = jobs.remove("job-7", "DONE");
System.out.println(removed); // true

jobs.put("job-8", "RUNNING");

boolean wrongState = jobs.remove("job-8", "DONE");
System.out.println(wrongState); // false
System.out.println(jobs.get("job-8")); // RUNNING
```

Thao tác này hữu ích khi dọn dẹp mapping chỉ khi nó vẫn mang trạng thái mà caller mong đợi. Nó tránh xóa một giá trị mới được luồng khác ghi vào sau lần đọc trước đó.

### 7.1. So sánh với remove(key)

`remove(key)` xóa mapping hiện tại bất kể giá trị là gì. Nếu luồng A đọc một mapping cũ, sau đó luồng B thay bằng mapping mới, rồi A gọi `remove(key)`, A có thể xóa nhầm mapping mới.

`remove(key, expectedValue)` bảo vệ điều kiện đó: nếu giá trị hiện tại không còn bằng giá trị A mong đợi, việc xóa thất bại.

Đây là mẫu rất hữu ích cho cache, lease, registry và bảng trạng thái khi nhiều luồng có thể thay thế mapping cùng khóa.

## 8. Các thao tác có điều kiện dựa trên equals

Các overload có `oldValue` hoặc `value` so sánh theo **quy tắc bằng nhau của giá trị** (`equals`), không mặc định là so sánh identity bằng toán tử `==`.

Ví dụ:

```java
String first = new String("READY");
String second = new String("READY");

ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

map.put("job", first);

boolean changed = map.replace("job", second, "RUNNING");
System.out.println(changed); // true: first.equals(second) là true
```

Dù `first` và `second` là hai object khác nhau, chúng bằng nhau theo `String.equals`, nên điều kiện thay thế thỏa mãn.

Vì vậy, kiểu giá trị dùng trong các thao tác compare-and-set nên có `equals` được thiết kế phù hợp với ý nghĩa trạng thái. Nếu cần so sánh đúng một phiên bản hoặc đúng một chủ sở hữu cụ thể, hãy dùng token/version duy nhất hoặc một lớp giá trị có equality thể hiện đầy đủ điều kiện đó.

Không thay đổi các trường tham gia `equals` của một object mutable trong khi object đang được dùng làm điều kiện so sánh. Tốt hơn là dùng giá trị bất biến.

## 9. Ví dụ chuyển trạng thái công việc nguyên tử

Giả sử nhiều worker cùng tranh quyền xử lý một công việc. Trạng thái ban đầu là `QUEUED`; chỉ một worker được phép chuyển sang `RUNNING`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class JobRegistry {
    private final ConcurrentMap<String, String> states =
            new ConcurrentHashMap<String, String>();

    public void register(String jobId) {
        states.putIfAbsent(jobId, "QUEUED");
    }

    public boolean claim(String jobId) {
        return states.replace(jobId, "QUEUED", "RUNNING");
    }

    public boolean complete(String jobId) {
        return states.replace(jobId, "RUNNING", "DONE");
    }

    public boolean cancelQueued(String jobId) {
        return states.remove(jobId, "QUEUED");
    }

    public String stateOf(String jobId) {
        return states.get(jobId);
    }
}
```

Các thao tác có ý nghĩa:

- `register` không ghi đè trạng thái đã tồn tại.
- `claim` chỉ thành công với một luồng khi mapping còn là `QUEUED`.
- `complete` chỉ chuyển từ `RUNNING` sang `DONE`.
- `cancelQueued` chỉ xóa công việc nếu nó vẫn đang chờ; không xóa một công việc đã chạy.

Các thao tác cập nhật cho một khóa được thực hiện nguyên tử. Tuy nhiên, ví dụ này chỉ lưu trạng thái đơn giản; ứng dụng thực tế cần xử lý lỗi worker, timeout, retry, quyền sở hữu job và lưu trạng thái bền vững nếu không được phép mất công việc khi JVM dừng.

## 10. Bảo vệ cleanup khỏi xóa nhầm phiên bản mới

Một tình huống dễ gặp trong cache là luồng A đọc một entry, thực hiện xử lý lâu, trong lúc đó luồng B thay entry bằng phiên bản mới. Khi A kết thúc, A muốn dọn entry mà mình đã đọc.

Nếu A gọi `remove(key)`, nó có thể xóa luôn entry mới của B. Dùng `remove(key, expectedValue)` để chỉ xóa nếu mapping vẫn bằng entry mà A quản lý.

```java
final class CacheEntry {
    private final String payload;
    private final long version;

    CacheEntry(String payload, long version) {
        this.payload = payload;
        this.version = version;
    }

    String getPayload() {
        return payload;
    }

    long getVersion() {
        return version;
    }
    // Không override equals: equality mặc định là identity.
}

ConcurrentMap<String, CacheEntry> cache =
        new ConcurrentHashMap<String, CacheEntry>();

CacheEntry mine = new CacheEntry("old-data", 1L);
cache.put("customer-9", mine);

// Một luồng khác cập nhật cache bằng object mới.
cache.put("customer-9", new CacheEntry("new-data", 2L));

// Cleanup của luồng cũ:
boolean removed = cache.remove("customer-9", mine);
System.out.println(removed); // false
```

Trong ví dụ, `CacheEntry` không override `equals`, nên so sánh equality mặc định tương đương identity. Entry mới khác object `mine`, vì vậy cleanup cũ không xóa dữ liệu mới.

Nếu lớp override `equals`, hãy bảo đảm equality có chứa version/token cần thiết. Nếu hai phiên bản khác nhau vẫn được xem là bằng nhau, conditional remove có thể xóa mapping mà caller không còn sở hữu.

## 11. Kết quả trả về giúp phối hợp các luồng

Không nên bỏ qua giá trị trả về của các thao tác có điều kiện. Nó cho biết thao tác có thực sự giành được quyền cập nhật hay không.

| Phương thức | Kiểu trả về | Cách diễn giải |
| --- | --- | --- |
| `putIfAbsent` | Giá trị cũ hoặc null | Null trong ConcurrentHashMap nghĩa là caller đã thêm mapping |
| `replace(key, value)` | Giá trị cũ hoặc null | Null nghĩa là không có mapping để thay |
| `replace(key, old, new)` | boolean | True nghĩa là điều kiện khớp và thay thế thành công |
| `remove(key, value)` | boolean | True nghĩa là điều kiện khớp và mapping đã bị xóa |

Ví dụ caller chỉ xử lý khi claim thành công:

```java
if (registry.claim("job-42")) {
    processJob("job-42");
} else {
    // Worker khác đã claim, job không còn ở trạng thái QUEUED,
    // hoặc job không tồn tại.
}
```

Kết quả false không nhất thiết là lỗi hệ thống. Nó có thể là kết quả cạnh tranh bình thường: luồng khác đã cập nhật trước. Hãy phân biệt “điều kiện không còn đúng” với “hạ tầng gặp lỗi”.

## 12. Tính nguyên tử có phạm vi theo từng mapping

Các thao tác `putIfAbsent`, `replace` và `remove(key, value)` làm cho một lần cập nhật mapping có điều kiện được thực hiện nguyên tử. Nhưng chúng **không tạo transaction cho nhiều khóa hoặc nhiều thao tác riêng biệt**.

Ví dụ:

```java
if (map.replace("account-A", "OPEN", "TRANSFERRED")) {
    map.replace("account-B", "OPEN", "TRANSFERRED");
}
```

Nếu thao tác thứ hai thất bại, mapping thứ nhất đã thay đổi; map không tự rollback. Không dùng hai lần replace như một giao dịch chuyển trạng thái nhiều tài khoản.

Khi invariant trải trên nhiều khóa hoặc nhiều cấu trúc dữ liệu, cần một cơ chế phối hợp phù hợp:

- Một lock chung bao quanh toàn bộ quy trình.
- Một đối tượng aggregate duy nhất được cập nhật nguyên tử.
- Transaction ở tầng persistence/database.
- Thiết kế trạng thái trung gian và quy trình bù trừ nếu không thể có transaction nguyên tử.

Ngoài ra, thao tác map không làm các trường bên trong value mutable tự động an toàn luồng. Nếu map chứa một object rồi nhiều luồng cùng sửa trường của object đó, vẫn cần đồng bộ riêng hoặc dùng value bất biến.

## 13. Quan hệ với computeIfAbsent và các API hiện đại

Java 8 bổ sung các phương thức như `computeIfAbsent`, `computeIfPresent`, `compute` và `merge` trên Map. Với `ConcurrentHashMap`, các thao tác tính toán theo khóa có hợp đồng atomicity được tài liệu hóa và có thể hữu ích khi cần khởi tạo hoặc cập nhật giá trị dựa trên giá trị hiện tại.

Ví dụ:

```java
ConcurrentHashMap<String, Config> cache =
        new ConcurrentHashMap<String, Config>();

Config config = cache.computeIfAbsent(
        "service-A",
        key -> loadConfig(key)
);
```

Lambda cần Java 8+. Với `ConcurrentHashMap`, hàm mapping không nên cập nhật đệ quy cùng map và nên ngắn, tránh block lâu vì các cập nhật khác có thể bị ảnh hưởng trong lúc tính toán.

So sánh định hướng:

| Nhu cầu | API |
| --- | --- |
| Chỉ thêm nếu khóa vắng mặt, candidate đã được tạo | `putIfAbsent` |
| Chỉ thay nếu mapping đang tồn tại | `replace(key, value)` |
| Chỉ thay nếu giá trị cũ vẫn khớp | `replace(key, oldValue, newValue)` |
| Chỉ xóa nếu giá trị vẫn khớp | `remove(key, value)` |
| Tạo giá trị khi thiếu bằng một hàm tính toán | `computeIfAbsent` (Java 8+) |
| Tính lại giá trị dựa trên mapping hiện tại | `compute` hoặc `merge` (Java 8+) |

Các API Java 5 vẫn hữu ích khi caller đã có sẵn giá trị và muốn thao tác có điều kiện đơn giản. Không thay thế `putIfAbsent` bằng chuỗi `get` rồi `put` vì chuỗi đó không có tính nguyên tử.

## 14. Lưu ý về null và kiểu giá trị

`ConcurrentHashMap` không chấp nhận null key hoặc null value:

```java
ConcurrentMap<String, String> map =
        new ConcurrentHashMap<String, String>();

map.putIfAbsent("key", null); // NullPointerException
map.put(null, "value");       // NullPointerException
```

Điều này giúp kết quả null từ `putIfAbsent` hoặc `replace(key, value)` không bị nhầm với một giá trị null đã lưu.

Với các implementation `ConcurrentMap` khác, hãy đọc hợp đồng null cụ thể; không suy rộng quy tắc của ConcurrentHashMap sang mọi implementation.

Nếu nghiệp vụ cần biểu diễn “không có giá trị”, hãy dùng một object trạng thái rõ ràng, chẳng hạn enum `MISSING`, `PRESENT`, `DISABLED`, hoặc một kiểu wrapper thích hợp. Đừng dùng null làm trạng thái đồng thời nếu implementation không hỗ trợ.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `containsKey` rồi `put` | Hai luồng có thể cùng thấy absent và ghi đè nhau | Dùng `putIfAbsent` |
| Dùng `get` rồi `replace(key, newValue)` | Giá trị có thể đổi giữa lần đọc và lần ghi | Dùng `replace(key, oldValue, newValue)` |
| Dùng `get` rồi `remove(key)` | Có thể xóa mapping mới của luồng khác | Dùng `remove(key, expectedValue)` |
| Nghĩ replace thêm mapping nếu thiếu | `replace` không tạo mapping mới | Dùng `putIfAbsent` hoặc `put` theo mục tiêu |
| Bỏ qua giá trị trả về | Không biết thao tác có thành công trong cạnh tranh hay không | Kiểm tra giá trị cũ hoặc boolean |
| Nghĩ compare có nghĩa identity | Điều kiện dùng equality của value | Thiết kế `equals` hoặc version/token phù hợp |
| Dùng value mutable và sửa trường không đồng bộ | Map an toàn nhưng object bên trong vẫn race | Dùng immutable value hoặc lock riêng |
| Dùng nhiều thao tác map như transaction | Có thể chỉ một phần cập nhật thành công | Dùng lock, aggregate hoặc transaction |
| Dùng Discard/cleanup không có điều kiện sở hữu | Có thể xóa mapping do luồng khác tạo | Dùng conditional remove với token/version |
| Cho rằng putIfAbsent tránh mọi phép tính trùng | Candidate đã được tạo trước lời gọi vẫn có thể bị tạo nhiều lần | Dùng computeIfAbsent trên Java 8+ khi phù hợp |
| Truyền null vào ConcurrentHashMap | Ném NullPointerException | Dùng trạng thái hoặc object sentinel có kiểu |

## 16. Bài tập thực hành

**Bài tập 1 — putIfAbsent cạnh tranh.** Tạo một `ConcurrentHashMap`, khởi chạy nhiều luồng cùng gọi `putIfAbsent("config", value)`. Ghi nhận chỉ một giá trị được lưu và các luồng còn lại nhận giá trị hiện tại.

**Bài tập 2 — Chuyển trạng thái bằng replace.** Khởi tạo job ở trạng thái `QUEUED`. Cho nhiều worker cùng gọi `replace(jobId, "QUEUED", "RUNNING")`. Đếm số worker nhận `true` và giải thích vì sao chỉ một worker claim được.

**Bài tập 3 — So sánh replace hai tham số và ba tham số.** Tạo tình huống một luồng đọc trạng thái cũ, luồng khác đổi trạng thái, rồi luồng đầu cập nhật. So sánh nguy cơ ghi đè của `replace(key, newValue)` với điều kiện của `replace(key, oldValue, newValue)`.

**Bài tập 4 — Conditional remove.** Cho luồng A giữ một entry cũ, luồng B thay entry cùng khóa bằng object mới, rồi A gọi `remove(key, oldEntry)`. Kiểm tra entry mới còn tồn tại và giải thích vai trò của `equals`.

**Bài tập 5 — Cache initialization.** Viết cache dùng `putIfAbsent` và đo số lần hàm tạo candidate được gọi khi nhiều luồng cùng khởi tạo. Nếu dùng Java 8+, thử `computeIfAbsent` và so sánh.

**Bài tập 6 — Giới hạn nguyên tử.** Mô phỏng chuyển trạng thái trên hai khóa bằng hai lần replace. Tạo trường hợp thao tác thứ nhất thành công nhưng thao tác thứ hai thất bại. Đề xuất cách bảo vệ invariant nhiều khóa.

## 17. Ghi nhớ

- `putIfAbsent(key, value)` chỉ tạo mapping khi khóa chưa tồn tại; với `ConcurrentHashMap`, null trả về nghĩa là lần gọi đã thêm mapping.
- `replace(key, value)` chỉ thay mapping đã tồn tại; nó không thêm khóa mới.
- `replace(key, oldValue, newValue)` kiểm tra giá trị cũ và thay thế trong một thao tác nguyên tử, phù hợp để chuyển trạng thái có điều kiện.
- `remove(key, value)` chỉ xóa khi mapping hiện tại vẫn bằng giá trị mong đợi, giúp tránh xóa nhầm phiên bản mới.
- Các overload có giá trị điều kiện dùng equality của value; thiết kế `equals` hoặc version/token sao cho phản ánh đúng quyền sở hữu và phiên bản.
- Tính nguyên tử áp dụng cho thao tác mapping, không tự tạo transaction nhiều khóa và không làm object mutable bên trong map trở thành thread-safe.
- Không tách kiểm tra và cập nhật thành nhiều lời gọi `get`/`containsKey`/`put`/`remove`; dùng trực tiếp thao tác có điều kiện.
- `computeIfAbsent` (Java 8+) hữu ích khi cần tính giá trị khi thiếu; các API Java 5 `putIfAbsent`, `replace` và `remove(key, value)` vẫn phù hợp với nhiều tình huống đồng thời hiện nay.

