# ConcurrentMap và các thao tác cập nhật nguyên tử

## 1. Vì sao cần ConcurrentMap?

Khi nhiều luồng cùng đọc và cập nhật một map, HashMap thông thường không cung cấp bảo đảm an toàn luồng. Việc chỉ bọc từng lệnh bằng synchronized cũng dễ để lọt các chuỗi thao tác gồm nhiều bước, chẳng hạn kiểm tra khóa chưa tồn tại rồi mới thêm giá trị.

ConcurrentMap<K, V> là interface trong java.util.concurrent, mở rộng Map và định nghĩa các thao tác cập nhật có điều kiện theo cách nguyên tử. Các implementation đồng thời như ConcurrentHashMap cho phép nhiều luồng đọc và cập nhật cùng một cấu trúc map mà không cần khóa toàn bộ map ở phía caller.

ConcurrentMap có từ Java 5. Các phương thức compute, computeIfAbsent, computeIfPresent và merge được bổ sung vào hệ sinh thái Map từ Java 8 và vẫn là cách diễn đạt phổ biến trong Java hiện đại. Bài này tập trung vào những API còn được sử dụng hiện nay, đặc biệt là ConcurrentHashMap.

Sau bài học, bạn có thể:

- Phân biệt ConcurrentMap với HashMap và map được bọc bằng Collections.synchronizedMap.
- Dùng putIfAbsent, remove(key, value) và replace để cập nhật có điều kiện.
- Dùng computeIfAbsent, compute, computeIfPresent và merge cho thao tác read-modify-write trên một khóa.
- Hiểu khác biệt giữa hợp đồng của interface ConcurrentMap và bảo đảm cụ thể của ConcurrentHashMap.
- Nhận diện giới hạn nguyên tử theo từng mapping, null policy và rủi ro khi remapping function có side effect.
- Xây dựng cache, bộ đếm và bảng tổng hợp tần suất an toàn luồng.

## 2. ConcurrentMap và ConcurrentHashMap

ConcurrentMap là hợp đồng, còn ConcurrentHashMap là implementation phổ biến:

```java
ConcurrentMap<String, Integer> scores =
        new ConcurrentHashMap<>();
```

| Kiểu | Đặc điểm |
| --- | --- |
| HashMap | Không an toàn khi nhiều luồng cập nhật đồng thời nếu không có đồng bộ bên ngoài |
| Collections.synchronizedMap(...) | Bọc map bằng đồng bộ; thao tác đơn lẻ được đồng bộ, nhưng chuỗi thao tác và iteration cần tuân thủ quy tắc khóa của wrapper |
| ConcurrentHashMap | Map đồng thời cho phép truy cập và cập nhật từ nhiều luồng; có các thao tác nguyên tử như putIfAbsent, compute và merge |
| ConcurrentSkipListMap | Map đồng thời có thứ tự khóa, hỗ trợ NavigableMap và truy vấn theo khoảng |

### 2.1. Khi nào chọn ConcurrentHashMap?

Chọn ConcurrentHashMap khi cần map không yêu cầu thứ tự khóa, có nhiều luồng đọc/ghi và muốn dùng các thao tác cập nhật nguyên tử theo khóa. Đây thường là lựa chọn mặc định cho cache trong bộ nhớ, registry, bảng trạng thái và bộ đếm theo khóa.

Nếu cần duyệt khóa theo thứ tự hoặc truy vấn subMap, headMap, tailMap, hãy cân nhắc ConcurrentSkipListMap. Map này giữ thứ tự khóa nhưng có đặc tính hiệu năng khác; không chọn chỉ vì nó cũng triển khai ConcurrentMap.

### 2.2. Không dùng HashMap rồi tự kiểm tra containsKey

Đoạn mã sau có race condition:

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

Hai luồng có thể cùng kiểm tra và đều thấy khóa chưa tồn tại, sau đó cả hai cùng ghi. Nếu mục tiêu là chỉ thêm khi khóa chưa có, dùng:

```java
map.putIfAbsent(key, value);
```

Đây là một thao tác nguyên tử theo hợp đồng ConcurrentMap.

## 3. Các thao tác cập nhật nguyên tử cơ bản

ConcurrentMap cung cấp những phương thức kết hợp điều kiện và cập nhật trong một thao tác:

| Phương thức | Hành vi |
| --- | --- |
| putIfAbsent(key, value) | Chỉ thêm nếu khóa chưa được ánh xạ tới giá trị |
| remove(key, value) | Chỉ xóa nếu khóa hiện đang ánh xạ tới giá trị bằng value |
| replace(key, oldValue, newValue) | Chỉ thay thế nếu giá trị hiện tại bằng oldValue |
| replace(key, value) | Thay giá trị nếu khóa đang tồn tại; trả về giá trị cũ hoặc null nếu không có |

### 3.1. putIfAbsent

```java
ConcurrentMap<String, String> cache = new ConcurrentHashMap<>();

String previous = cache.putIfAbsent("user-10", "profile-A");
```

- Nếu khóa chưa có, map thêm "profile-A" và trả về null.
- Nếu khóa đã có, map giữ nguyên giá trị cũ và trả về giá trị đang được ánh xạ.

Nhiều luồng có thể gọi putIfAbsent cùng một khóa; chỉ một lần thêm thành công. Các luồng còn lại nhận giá trị đã được đặt trước đó.

Một mẫu dùng để khởi tạo đối tượng:

```java
ConcurrentMap<String, Service> services = new ConcurrentHashMap<>();

Service candidate = new Service();
Service existing = services.putIfAbsent("billing", candidate);
Service selected = existing == null ? candidate : existing;
```

Mẫu này bảo đảm map chỉ giữ một giá trị cho khóa billing, nhưng mỗi luồng vẫn có thể tạo một candidate riêng trước khi gọi putIfAbsent. Nếu việc tạo đối tượng đắt hoặc có side effect, hãy cân nhắc computeIfAbsent với mapping function ngắn, phù hợp.

### 3.2. remove(key, value)

```java
boolean removed = cache.remove("user-10", "profile-A");
```

Map chỉ xóa ánh xạ nếu tại thời điểm thao tác, khóa đang gắn với giá trị bằng "profile-A". Nếu luồng khác đã thay giá trị, thao tác trả false và không xóa giá trị mới.

Điều này hữu ích khi một luồng muốn xóa đúng phiên bản nó đã quan sát, tránh xóa nhầm một giá trị vừa được cập nhật bởi luồng khác.

### 3.3. replace có điều kiện

```java
boolean updated = cache.replace(
        "user-10",
        "profile-A",
        "profile-B");
```

Chỉ khi giá trị hiện tại bằng "profile-A", map mới thay bằng "profile-B". Phép so sánh và thay thế là nguyên tử, vì vậy không có khoảng hở giữa kiểm tra giá trị cũ và cập nhật giá trị mới.

Có thể dùng các thao tác này để xây dựng vòng lặp thử cập nhật:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();

void incrementWithReplace(String key) {
    while (true) {
        Integer current = counters.get(key);
        if (current == null) {
            if (counters.putIfAbsent(key, 1) == null) {
                return;
            }
        } else if (counters.replace(key, current, current + 1)) {
            return;
        }
        // Giá trị đã thay đổi; đọc lại và thử tiếp.
    }
}
```

Đây là vòng lặp optimistic update: đọc giá trị, tính giá trị mới rồi chỉ ghi nếu giá trị cũ vẫn còn. Nếu có nhiều cập nhật cạnh tranh, vòng lặp có thể phải thử lại nhiều lần. Với ConcurrentHashMap, compute thường diễn đạt thao tác cập nhật một khóa ngắn gọn hơn.

## 4. computeIfAbsent: tạo giá trị khi khóa chưa có

computeIfAbsent phù hợp khi cần tạo giá trị gắn với khóa nếu hiện chưa có:

```java
ConcurrentMap<String, UserProfile> profiles =
        new ConcurrentHashMap<>();

UserProfile profile = profiles.computeIfAbsent(
        "user-10",
        id -> new UserProfile(id));
```

Nếu khóa đã có giá trị, phương thức trả về giá trị hiện tại. Nếu chưa có, nó gọi mapping function và thêm kết quả nếu kết quả khác null.

### 4.1. Bảo đảm cụ thể của ConcurrentHashMap

Với ConcurrentHashMap, toàn bộ lần gọi computeIfAbsent được thực hiện nguyên tử cho khóa liên quan; mapping function được áp dụng nhiều nhất một lần cho khóa trong một lần gọi phương thức. Các cập nhật cạnh tranh có thể phải chờ trong lúc tính toán, vì vậy function cần ngắn và đơn giản.

Không nên thực hiện HTTP request, truy vấn database, chờ khóa khác hoặc một tác vụ kéo dài bên trong mapping function. Những thao tác đó có thể làm các cập nhật liên quan bị chặn lâu.

### 4.2. Phân biệt interface ConcurrentMap và ConcurrentHashMap

Đây là chi tiết quan trọng khi viết mã dựa trên interface:

- Các thao tác putIfAbsent, remove(key, value) và replace là các thao tác nguyên tử được định nghĩa trong hợp đồng ConcurrentMap.
- Một số phương thức mặc định như computeIfAbsent, compute, computeIfPresent và merge có implementation mặc định dựa trên nhiều bước đọc/cập nhật. Interface không tự bảo đảm mọi implementation đều thực hiện chúng như một thao tác nguyên tử.
- Implementation cụ thể có thể override để cung cấp bảo đảm mạnh hơn. ConcurrentHashMap override các phương thức này và tài liệu API nêu rõ ngữ nghĩa nguyên tử của chúng.

Nếu code phụ thuộc vào mapping function chỉ được thực hiện một lần khi nhiều luồng tranh chấp, hãy dựa vào hợp đồng của implementation cụ thể như ConcurrentHashMap, không suy ra điều đó chỉ từ kiểu tham chiếu ConcurrentMap.

### 4.3. Mapping function trả về null

Với ConcurrentHashMap, mapping function trả null thì không tạo ánh xạ:

```java
ConcurrentMap<String, String> cache = new ConcurrentHashMap<>();

String value = cache.computeIfAbsent(
        "optional",
        key -> null);

System.out.println(value); // null
System.out.println(cache.containsKey("optional")); // false
```

Điều này cho phép biểu diễn "không tạo được giá trị" mà không lưu một mapping null. Tuy nhiên, ConcurrentHashMap không cho phép key hoặc value là null; đừng dùng null như một giá trị cache thực.

## 5. computeIfPresent và compute

### 5.1. computeIfPresent

computeIfPresent chỉ gọi remapping function nếu khóa hiện đang có giá trị khác null:

```java
ConcurrentMap<String, Integer> stock = new ConcurrentHashMap<>();
stock.put("book-1", 10);

stock.computeIfPresent("book-1", (key, oldValue) -> oldValue - 1);
```

Kết quả là số lượng còn 9. Nếu function trả null, ánh xạ hiện tại bị xóa:

```java
stock.computeIfPresent("book-1", (key, oldValue) ->
        oldValue <= 1 ? null : oldValue - 1);
```

Ví dụ này xóa khóa khi số lượng còn 1 và được giảm xuống 0.

### 5.2. compute

compute nhận cả khóa và giá trị hiện tại (có thể không tồn tại) rồi tính ánh xạ mới:

```java
ConcurrentMap<String, Integer> balances = new ConcurrentHashMap<>();

balances.compute("account-A", (account, current) ->
        current == null ? 100 : current + 25);
```

Trong ConcurrentHashMap, thao tác tính toán và cập nhật mapping cho khóa được thực hiện nguyên tử. Nếu function trả null, mapping bị xóa hoặc không được tạo. Nếu function ném exception, cập nhật không được áp dụng và exception được truyền cho caller.

compute phù hợp khi logic phụ thuộc cả trường hợp khóa chưa có lẫn đã có. Nếu chỉ muốn tạo khi vắng mặt, computeIfAbsent thể hiện ý định rõ hơn.

### 5.3. Cập nhật bộ đếm theo khóa

```java
ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();

void record(String eventType) {
    counts.compute(eventType, (key, oldCount) ->
            oldCount == null ? 1 : oldCount + 1);
}
```

Mỗi lần compute cập nhật một mapping nguyên tử. Nhiều luồng ghi cùng eventType không làm mất cập nhật như mẫu get rồi put tách rời.

## 6. merge: kết hợp giá trị mới với giá trị hiện tại

merge hữu ích cho các phép tổng hợp:

```java
ConcurrentMap<String, Integer> counts = new ConcurrentHashMap<>();

counts.merge("login", 1, Integer::sum);
counts.merge("login", 1, Integer::sum);
counts.merge("purchase", 1, Integer::sum);

System.out.println(counts); // login=2, purchase=1 (thứ tự hiển thị không cố định)
```

Ngữ nghĩa:

1. Nếu khóa chưa có giá trị, map gắn khóa với giá trị được truyền vào.
2. Nếu khóa đã có, remapping function kết hợp giá trị cũ với giá trị mới.
3. Nếu remapping function trả null, mapping bị xóa.

Với ConcurrentHashMap, merge là thao tác nguyên tử cho mapping liên quan. Giá trị truyền vào không được null.

### 6.1. Chọn compute hay merge?

| Nhu cầu | API phù hợp |
| --- | --- |
| Tạo giá trị nếu khóa chưa tồn tại | computeIfAbsent |
| Cập nhật khi khóa chắc chắn đang tồn tại | computeIfPresent |
| Tính lại dựa trên khóa và giá trị hiện tại, kể cả khi chưa có | compute |
| Kết hợp giá trị mới với giá trị hiện tại | merge |
| Chỉ thêm nếu chưa có, không cần hàm tính | putIfAbsent |

merge đặc biệt rõ ràng với tổng, số đếm và phép kết hợp có tính kết hợp. Với logic nghiệp vụ nhiều nhánh, compute thường dễ đọc hơn.

## 7. Mẫu thực tế: bảng tần suất với LongAdder

Nếu nhiều luồng cập nhật số đếm theo khóa, dùng ConcurrentHashMap<K, LongAdder> là mẫu hữu ích:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.LongAdder;

public final class FrequencyTable {
    private final ConcurrentMap<String, LongAdder> frequencies =
            new ConcurrentHashMap<>();

    public void record(String event) {
        frequencies
                .computeIfAbsent(event, ignored -> new LongAdder())
                .increment();
    }

    public long countOf(String event) {
        LongAdder counter = frequencies.get(event);
        return counter == null ? 0L : counter.sum();
    }
}
```

computeIfAbsent bảo đảm map tạo và công bố một LongAdder cho mapping theo ngữ nghĩa của ConcurrentHashMap. Bản thân LongAdder hỗ trợ cập nhật đồng thời với mức tranh chấp thấp hơn trong một số workload nhiều luồng.

Lưu ý: thao tác lấy hoặc tạo LongAdder trong map là nguyên tử, còn increment() là một thao tác riêng trên đối tượng LongAdder. Vì LongAdder được thiết kế thread-safe nên mẫu trên an toàn. Nếu thay LongAdder bằng ArrayList hoặc một đối tượng mutable không thread-safe, việc map an toàn không làm các thao tác trên đối tượng bên trong tự động an toàn.

sum() có thể phản ánh tổng tại thời điểm đọc trong lúc vẫn có cập nhật đồng thời; nó không phải snapshot nguyên tử của mọi lần tăng. Nếu cần cấp số thứ tự duy nhất hoặc giá trị tuyến tính hóa cho từng lần cập nhật, cân nhắc AtomicLong.

## 8. Mẫu cache: computeIfAbsent và chi phí tạo giá trị

Một cache trong bộ nhớ có thể dùng computeIfAbsent:

```java
ConcurrentMap<String, Configuration> cache =
        new ConcurrentHashMap<>();

Configuration configuration = cache.computeIfAbsent(
        tenantId,
        id -> loadConfigurationFromLocalSource(id));
```

Mẫu này phù hợp khi việc tạo giá trị ngắn, không có side effect và không chờ tài nguyên chậm.

### 8.1. Tránh I/O chậm trong mapping function

Nếu loadConfiguration gọi HTTP hoặc database, giữ function chạy trong computeIfAbsent có thể làm các cập nhật cạnh tranh bị chặn lâu. Với ConcurrentHashMap, các phép cập nhật có liên quan có thể phải chờ computation hoàn tất.

Một lựa chọn là tải bên ngoài rồi dùng putIfAbsent:

```java
Configuration existing = cache.get(tenantId);
if (existing != null) {
    return existing;
}

Configuration loaded = loadConfigurationFromRemoteSource(tenantId);
Configuration winner = cache.putIfAbsent(tenantId, loaded);
return winner == null ? loaded : winner;
```

Mẫu này không ngăn hai luồng cùng tải dữ liệu khi cache miss; một giá trị thắng được lưu vào map, giá trị còn lại bị bỏ. Nếu cần chỉ một lần tải cho mỗi key và thao tác tải là bất đồng bộ/chậm, có thể lưu một CompletableFuture<Configuration> làm giá trị để các caller cùng chờ một computation; khi đó cần thiết kế xử lý exception, timeout và loại bỏ future thất bại.

### 8.2. Không dùng null để cache kết quả không tìm thấy

ConcurrentHashMap không lưu null. Nếu cần cache kết quả "không tìm thấy", hãy biểu diễn rõ bằng một sentinel hoặc kiểu bao như Optional:

```java
ConcurrentMap<String, Optional<User>> users = new ConcurrentHashMap<>();

Optional<User> result = users.computeIfAbsent(
        userId,
        id -> Optional.ofNullable(findUser(id)));
```

Chỉ dùng cách này nếu cache có chính sách hết hạn/vô hiệu hóa phù hợp; một kết quả vắng mặt được cache vô thời hạn có thể khiến dữ liệu mới không được nhìn thấy.

## 9. Remapping function: ngắn, đơn giản và không cập nhật map đệ quy

Các hàm truyền vào compute* và merge cần được thiết kế cẩn thận:

- Giữ function ngắn và ít tốn thời gian.
- Tránh gọi dịch vụ từ xa, I/O hoặc chờ lock bên ngoài.
- Tránh thay đổi những mapping khác trong chính map đang được tính.
- Tránh side effect bên ngoài như gửi email, ghi database hoặc phát sự kiện.
- Để function tập trung tính giá trị mới; thực hiện side effect sau khi thao tác map hoàn tất.

Với ConcurrentHashMap, mapping function của các phương thức compute được thực hiện trong thao tác nguyên tử cho mapping liên quan. Function kéo dài có thể chặn các cập nhật cạnh tranh. Việc cố cập nhật đệ quy các mapping của cùng map trong khi đang tính có thể dẫn tới IllegalStateException hoặc hành vi không hợp lệ theo giới hạn API.

Với kiểu tham chiếu ConcurrentMap tổng quát, implementation mặc định của một số phương thức compute*/merge có thể thử lại và gọi function nhiều lần khi có cập nhật cạnh tranh. Vì vậy, function thuần (không side effect) là thiết kế an toàn hơn và dễ chuyển giữa các implementation.

Ví dụ không nên:

```java
map.computeIfAbsent(key, k -> {
    sendEmail(k);                 // side effect
    return loadFromDatabase(k);   // I/O chậm
});
```

Ví dụ nên:

```java
Value value = map.computeIfAbsent(key, this::createSmallLocalValue);
sendNotificationAfterward(value);
```

sendNotificationAfterward vẫn cần có chính sách idempotency nếu nhiều luồng hoặc nhiều request có thể phát thông báo cho cùng một nghiệp vụ.

## 10. Null policy và cách diễn giải kết quả

ConcurrentHashMap không cho phép key hoặc value là null. Vì thế:

- get(key) == null có nghĩa không có mapping cho khóa.
- putIfAbsent trả null khi thao tác đã thêm giá trị.
- computeIfAbsent không tạo mapping nếu function trả null.
- compute hoặc merge trả null từ remapping function có thể làm mapping bị xóa.

Không suy rộng chính sách null này cho mọi implementation ConcurrentMap; hãy đọc hợp đồng của implementation được sử dụng. Một interface không nên được giả định có cùng null policy với ConcurrentHashMap.

Nếu ứng dụng cần phân biệt "không có key", "key có kết quả rỗng" và "key có dữ liệu", hãy biểu diễn các trạng thái bằng kiểu rõ ràng như Optional, enum hoặc object kết quả thay vì cố lưu null.

## 11. Nguyên tử theo một khóa không phải giao dịch nhiều khóa

Các phương thức putIfAbsent, replace, compute và merge bảo vệ thao tác trên mapping liên quan. Chúng không tạo transaction cho nhiều key hoặc nhiều cấu trúc dữ liệu khác nhau.

Ví dụ:

```java
balances.compute("A", (key, value) -> value - 100);
balances.compute("B", (key, value) -> value + 100);
```

Hai lần compute là hai thao tác riêng. Luồng khác có thể quan sát trạng thái sau khi tài khoản A đã trừ tiền nhưng trước khi tài khoản B được cộng tiền. Nếu nghiệp vụ yêu cầu chuyển tiền nguyên tử giữa hai tài khoản, ConcurrentMap một mình không đủ.

Các lựa chọn:

- Dùng một lock chung bao quanh toàn bộ thay đổi nhiều key và mọi đường truy cập liên quan phải tuân thủ cùng lock.
- Gom trạng thái cần thay đổi vào một object bất biến rồi thay thế atomically qua AtomicReference.
- Nếu dữ liệu nằm trong database, dùng transaction của database.

Không dùng synchronized(map) một cách tùy tiện nếu các luồng khác cập nhật map qua những thao tác không lấy cùng monitor; khóa bên ngoài chỉ bảo vệ những code path cùng tuân thủ giao thức khóa đó.

## 12. Iteration và quan sát map khi có cập nhật đồng thời

Iterator của ConcurrentHashMap là weakly consistent:

- Không ném ConcurrentModificationException chỉ vì luồng khác cập nhật map trong lúc duyệt.
- Có thể phản ánh một phần các cập nhật xảy ra sau khi iterator được tạo.
- Không phải snapshot bất biến của toàn bộ map tại một thời điểm.

Ví dụ:

```java
for (Map.Entry<String, Integer> entry : map.entrySet()) {
    process(entry.getKey(), entry.getValue());
}
```

Vòng lặp an toàn khi có cập nhật đồng thời, nhưng tập phần tử quan sát được có thể phản ánh trạng thái đang thay đổi. Nếu cần snapshot nhất quán, hãy tạo snapshot theo một cơ chế đồng bộ phù hợp hoặc dùng nguồn dữ liệu hỗ trợ snapshot/transaction.

Các phép như size() và isEmpty() hữu ích cho quan sát và kiểm tra gần đúng trong lúc có cập nhật, nhưng không nên dùng làm cơ sở cho một chuỗi quyết định đồng thời kiểu "nếu size nhỏ hơn N thì thêm". Hãy dùng thao tác nguyên tử phù hợp hoặc semaphore/cơ chế giới hạn riêng.

## 13. Memory consistency khi trao đổi qua ConcurrentMap

Các thao tác trên concurrent collection có bảo đảm bộ nhớ. Những hành động của một luồng trước khi đặt một object vào ConcurrentMap như key hoặc value xảy ra trước những hành động của luồng khác sau khi truy cập hoặc gỡ object đó khỏi map. Đây là quan hệ happens-before được quy định cho concurrent collections.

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

ConcurrentMap<String, Config> configs = new ConcurrentHashMap<>();

// Producer
Config config = new Config("https://service.example", 1_000);
configs.put("catalog", config);

// Consumer
Config received = configs.get("catalog");
if (received != null) {
    use(received.endpoint, received.timeoutMillis);
}
```

Việc đưa object vào map công bố trạng thái đã khởi tạo trước thao tác put cho luồng lấy object qua get. Dùng field final và object bất biến giúp việc công bố dễ reasoning hơn.

Nếu object được sửa sau khi đưa vào map, những lần sửa sau đó cần cơ chế đồng bộ riêng. ConcurrentMap bảo vệ mapping key-value; nó không biến mọi field mutable của value thành thread-safe.

## 14. ConcurrentHashMap và các thao tác giới hạn tài nguyên

Một câu hỏi thường gặp: có thể dùng ConcurrentHashMap.size() để giới hạn số mục tối đa không?

Không nên dùng mẫu:

```java
if (map.size() < limit) {
    map.put(key, value);
}
```

Nhiều luồng có thể cùng đọc một size rồi cùng thêm, làm vượt giới hạn. Nếu cần giới hạn số tài nguyên đang được cấp, dùng semaphore hoặc một cơ chế quản lý capacity có đồng bộ rõ ràng:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Semaphore;
import java.util.Objects;

final class SessionRegistry {
    private final Semaphore permits = new Semaphore(100);
    private final ConcurrentMap<String, Session> sessions =
            new ConcurrentHashMap<>();

    boolean register(String key, Session session) {
        Objects.requireNonNull(key);
        Objects.requireNonNull(session);
        if (!permits.tryAcquire()) {
            return false;
        }

        boolean added = false;
        try {
            added = sessions.putIfAbsent(key, session) == null;
            return added;
        } finally {
            if (!added) {
                permits.release();
            }
        }
    }

    void unregister(String key, Session expected) {
        if (sessions.remove(key, expected)) {
            permits.release();
        }
    }
}
```

Ví dụ minh họa phối hợp semaphore với map: chỉ luồng thêm mapping thành công mới giữ permit; khi xóa đúng mapping thì trả permit. Đoạn mã giả định kiểu Session đã có trong ứng dụng. Trong ứng dụng thực tế, cần xác định rõ ai sở hữu vòng đời session và bảo đảm mỗi permit chỉ được trả đúng một lần.

## 15. ConcurrentMap và các công cụ liên quan

| Công cụ | Dùng khi | Điểm cần nhớ |
| --- | --- | --- |
| ConcurrentHashMap | Map đồng thời không cần thứ tự khóa | Có thao tác nguyên tử theo mapping, không cho null |
| ConcurrentSkipListMap | Cần map đồng thời có thứ tự và truy vấn theo khoảng | Có chi phí duy trì thứ tự, API NavigableMap |
| AtomicReference | Một tham chiếu trạng thái cần CAS/thay thế nguyên tử | Không thay thế map khi cần nhiều key độc lập |
| LongAdder | Bộ đếm thống kê chịu nhiều cập nhật | Phù hợp tổng hợp, không phải sequence ID |
| Semaphore | Giới hạn số tài nguyên/hoạt động đồng thời | Giới hạn capacity không đồng nghĩa quản lý mapping |
| Collections.synchronizedMap | Cần wrapper đồng bộ đơn giản quanh map | Chuỗi thao tác và iteration cần khóa đúng wrapper |

Chọn cấu trúc thể hiện đúng invariant. Nếu cần map nhiều key đồng thời, dùng ConcurrentMap; nếu cần cập nhật một số đếm nóng, có thể đặt LongAdder làm value; nếu cần giới hạn số phiên, dùng Semaphore kết hợp map.

## 16. Bài tập tự kiểm tra

### Bài 1: Kiểm tra rồi thêm

Vì sao đoạn mã sau không an toàn khi nhiều luồng cùng dùng map?

```java
if (!map.containsKey(key)) {
    map.put(key, value);
}
```

**Đáp án:** Kiểm tra và thêm là hai thao tác riêng. Hai luồng có thể cùng thấy key chưa tồn tại rồi cùng ghi. Dùng putIfAbsent nếu chỉ muốn thêm khi chưa có.

### Bài 2: Cập nhật theo giá trị cũ

Một luồng chỉ muốn đổi trạng thái từ NEW sang READY nếu giá trị hiện tại vẫn là NEW. Dùng API nào?

**Đáp án:** replace(key, "NEW", "READY"). Phép kiểm tra và thay thế được thực hiện nguyên tử.

### Bài 3: Tạo cache khi thiếu

Nhiều luồng cùng gọi computeIfAbsent trên một ConcurrentHashMap cho cùng key. Mapping function được gọi tối đa bao nhiêu lần trong một lần gọi cạnh tranh theo hợp đồng của ConcurrentHashMap?

**Đáp án:** Nhiều nhất một lần cho key trong một lần gọi phương thức nguyên tử của ConcurrentHashMap. Function nên ngắn, đơn giản và không cập nhật đệ quy các mapping của cùng map.

### Bài 4: Interface hay implementation?

Có thể giả định mọi implementation ConcurrentMap đều bảo đảm mapping function của computeIfAbsent chỉ chạy một lần dưới tranh chấp không?

**Đáp án:** Không. Các phương thức mặc định của interface có thể gồm nhiều bước và không tự mang cùng bảo đảm nguyên tử của ConcurrentHashMap. Cần đọc hợp đồng implementation cụ thể.

### Bài 5: Đếm tần suất

Nhiều luồng cần đếm số sự kiện theo loại. Hãy nêu một cấu trúc phù hợp khi có nhiều cập nhật cạnh tranh.

**Đáp án:** ConcurrentHashMap<String, LongAdder> kết hợp computeIfAbsent(key, k -> new LongAdder()).increment(). Map quản lý mapping đồng thời và LongAdder quản lý phép cộng đồng thời.

### Bài 6: Chuyển tiền giữa hai key

Hai lần compute trên hai tài khoản có tạo một giao dịch nguyên tử không?

**Đáp án:** Không. Mỗi lần compute là thao tác riêng theo mapping. Nếu cần invariant nhiều key, phải dùng lock chung, trạng thái bất biến được thay atomically hoặc transaction ở database.

### Bài 7: Value mutable

Một ConcurrentHashMap<String, ArrayList<String>> được cập nhật an toàn bằng computeIfAbsent, sau đó nhiều luồng cùng gọi add() trên list trả về. Có an toàn không?

**Đáp án:** Không tự động an toàn. computeIfAbsent bảo vệ việc tạo mapping, không biến ArrayList thành collection thread-safe. Dùng value đồng thời phù hợp, immutable replacement hoặc đồng bộ riêng cho list.

### Bài 8: Cache miss qua I/O

Có nên gọi HTTP chậm bên trong mapping function của computeIfAbsent không?

**Đáp án:** Thường không. Với ConcurrentHashMap, computation nguyên tử có thể làm các cập nhật cạnh tranh chờ lâu. Có thể tải ngoài rồi putIfAbsent (chấp nhận tải trùng) hoặc lưu CompletableFuture để chia sẻ một lần tải và xử lý timeout/exception rõ ràng.

## 17. Tài liệu đối chiếu

- [Java SE 25 API — ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): hợp đồng thao tác cập nhật có điều kiện và các phương thức mặc định.
- [Java SE 25 API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): bảo đảm nguyên tử của compute*, merge, null policy và iteration.
- [Java SE 25 API — ConcurrentSkipListMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentSkipListMap.html): map đồng thời có thứ tự.
- [Java SE 25 API — LongAdder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm cộng dồn cho cập nhật đồng thời.
- [Java SE 25 API — AtomicReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html): cập nhật tham chiếu nguyên tử.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): giới hạn số hoạt động đồng thời.

**Ghi nhớ:** ConcurrentMap cung cấp các thao tác cập nhật có điều kiện; ConcurrentHashMap bổ sung bảo đảm nguyên tử cho compute* và merge. Dùng thao tác nguyên tử thay cho chuỗi get/containsKey rồi put, giữ remapping function ngắn và không có side effect, đồng thời nhớ rằng nguyên tử theo một key không tạo transaction cho nhiều key hoặc cho object mutable nằm bên trong value.
