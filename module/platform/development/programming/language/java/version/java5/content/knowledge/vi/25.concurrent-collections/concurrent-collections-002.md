# ConcurrentHashMap trong truy cập nhiều luồng

## 1. Bối cảnh và mục tiêu

`ConcurrentHashMap<K, V>` là một implementation của `ConcurrentMap` trong gói `java.util.concurrent`. Nó cho phép nhiều luồng đọc và cập nhật một map dùng chung mà không cần khóa toàn bộ map ở phía ứng dụng cho mỗi thao tác thông thường.

`ConcurrentHashMap` được đưa vào Java 5 và vẫn là lựa chọn chuẩn trong Java hiện đại cho cache, registry, bảng trạng thái, bộ đếm và các cấu trúc ánh xạ được truy cập đồng thời. API đã phát triển thêm các thao tác tính toán nguyên tử từ Java 8, nhưng các nguyên tắc cốt lõi như cập nhật theo khóa, iterator weakly consistent và bảo đảm visibility vẫn còn nguyên giá trị.

Sau bài học, bạn có thể:

- Chọn `ConcurrentHashMap` thay cho `HashMap` khi nhiều luồng cùng truy cập và cập nhật.
- Dùng các thao tác nguyên tử theo khóa như `putIfAbsent`, `replace` và `remove(key, value)`.
- Dùng `computeIfAbsent`, `compute` và `merge` trong Java 8+ để cập nhật ánh xạ an toàn.
- Hiểu giới hạn của tính nguyên tử theo một khóa và cách xử lý giá trị mutable.
- Diễn giải iterator weakly consistent và memory consistency effect.
- Xây dựng cache và bộ đếm đồng thời mà không tạo race condition trong logic cập nhật.

## 2. Vì sao HashMap không phù hợp cho cập nhật đồng thời?

`HashMap` không hỗ trợ cập nhật đồng thời từ nhiều luồng nếu không có đồng bộ bên ngoài. Khi nhiều luồng cùng gọi `put`, `remove` hoặc thao tác đọc/ghi có liên quan, ứng dụng có thể gặp race condition, mất cập nhật hoặc quan sát trạng thái không nhất quán.

Ví dụ sau không an toàn:

~~~java
Map<String, Integer> counts = new HashMap<String, Integer>();

// Nhiều thread cùng thực hiện:
Integer current = counts.get("login");
if (current == null) {
    counts.put("login", 1);
} else {
    counts.put("login", current + 1);
}
~~~

Hai luồng có thể cùng đọc giá trị 10, cùng tính 11 rồi cùng ghi 11. Kết quả cuối cùng là 11 dù có hai lần tăng; một cập nhật đã bị mất. Chuỗi thao tác đọc-sửa-ghi này không nguyên tử.

Có thể bọc một map thông thường bằng khóa hoặc dùng `Collections.synchronizedMap`, nhưng mỗi thao tác truy cập cần tuân theo cùng cơ chế khóa và việc duyệt map cũng cần đồng bộ theo hợp đồng của wrapper. Khi workload cần nhiều luồng truy cập map thường xuyên, `ConcurrentHashMap` cung cấp các thao tác đồng thời chuyên biệt và khả năng đọc hiệu quả hơn.

## 3. Đặc điểm quan trọng của ConcurrentHashMap

| Đặc điểm | Ý nghĩa |
| --- | --- |
| An toàn luồng | Nhiều luồng có thể đọc và cập nhật map đồng thời. |
| Không nhận `null` | Không cho phép khóa hoặc giá trị là `null`. |
| Thao tác theo khóa | Các thao tác nguyên tử giúp phối hợp cập nhật một mapping. |
| Đọc thường không chặn | Các thao tác truy xuất như `get` thường không cần khóa và có thể chồng lấn với cập nhật. |
| Duyệt weakly consistent | Iterator có thể quan sát một phần cập nhật đồng thời, không phải snapshot cố định. |
| Không có khóa toàn map ở API thông thường | Ứng dụng không cần tự khóa toàn bộ map cho từng `get`/`put`. |
| Không bảo vệ trạng thái mutable bên trong value | Nếu value tự thay đổi, cần cơ chế an toàn luồng riêng cho value. |

Ví dụ khai báo:

~~~java
ConcurrentMap<String, String> cache =
        new ConcurrentHashMap<String, String>();

cache.put("language", "vi");
cache.put("timezone", "Asia/Ho_Chi_Minh");

String language = cache.get("language");
~~~

Nên khai báo biến theo interface `ConcurrentMap` hoặc `ConcurrentMap` khi chỉ cần hợp đồng map đồng thời. Dùng kiểu `ConcurrentHashMap` khi cần API riêng của implementation như các bulk operation hoặc các overload chuyên biệt.

### 3.1. Vì sao ConcurrentHashMap không nhận null?

`HashMap` cho phép một khóa `null` và nhiều giá trị `null`, nhưng `ConcurrentHashMap` cấm cả hai. Lý do quan trọng đối với lập trình đồng thời: `get(key)` trả `null` có thể được hiểu rõ là không có mapping cho khóa đó, không bị nhầm với một mapping hiện diện nhưng có value là `null`.

Ví dụ:

~~~java
ConcurrentMap<String, String> values =
        new ConcurrentHashMap<String, String>();

values.put("status", "ready");
String status = values.get("status");
String missing = values.get("unknown"); // null: không có mapping

// Không hợp lệ:
// values.put("unknown", null);
// values.get(null);
~~~

Nếu nghiệp vụ cần biểu diễn trạng thái “có khóa nhưng chưa có giá trị”, hãy dùng một đối tượng sentinel không null, một kiểu wrapper hoặc một kiểu kết quả có trạng thái rõ ràng.

## 4. Thao tác nguyên tử theo một khóa

Không nên ghép nhiều lời gọi map thành một thao tác logic rồi cho rằng chúng nguyên tử. Hãy dùng API được thiết kế cho thao tác có điều kiện.

### 4.1. putIfAbsent

`putIfAbsent(key, value)` chỉ thêm mapping nếu khóa chưa có. Kiểm tra và thêm được thực hiện nguyên tử theo khóa:

~~~java
ConcurrentMap<String, String> cache =
        new ConcurrentHashMap<String, String>();

String previous = cache.putIfAbsent("region", "ap-southeast-1");
if (previous == null) {
    System.out.println("Đã tạo mapping mới");
} else {
    System.out.println("Đã tồn tại: " + previous);
}
~~~

Nếu hai luồng cùng gọi `putIfAbsent` cho một khóa, chỉ một giá trị được cài đặt đầu tiên; luồng còn lại nhận giá trị đã tồn tại. Điều này hữu ích cho khởi tạo theo nhu cầu hoặc đăng ký một giá trị mặc định.

### 4.2. replace

Có hai dạng thường dùng:

- `replace(key, value)`: thay giá trị nếu khóa hiện diện.
- `replace(key, oldValue, newValue)`: chỉ thay nếu giá trị hiện tại khớp `oldValue`.

~~~java
ConcurrentMap<String, String> states =
        new ConcurrentHashMap<String, String>();
states.put("job-42", "PENDING");

boolean changed = states.replace(
        "job-42", "PENDING", "RUNNING");

String current = states.replace("job-42", "DONE");
~~~

Dạng ba tham số hỗ trợ chuyển trạng thái có điều kiện: chỉ một luồng thay thành công khi trạng thái cũ đúng như kỳ vọng. Dạng hai tham số trả giá trị cũ nếu thay được, hoặc `null` nếu khóa không tồn tại.

### 4.3. remove có điều kiện

`remove(key, value)` chỉ xóa mapping nếu giá trị hiện tại bằng giá trị được cung cấp:

~~~java
boolean removed = states.remove("job-42", "PENDING");
~~~

Đây là cách tránh xóa nhầm một mapping đã được luồng khác cập nhật sang trạng thái mới. Tránh dùng chuỗi `get` rồi `remove(key)` nếu cần bảo đảm giá trị không đổi giữa hai thao tác.

## 5. Cập nhật nguyên tử bằng computeIfAbsent, compute và merge (Java 8+)

Java 8 bổ sung các phương thức tính toán theo khóa cho `ConcurrentHashMap`. Đây là cách thường dùng để tránh mẫu đọc-sửa-ghi rời rạc.

### 5.1. computeIfAbsent

`computeIfAbsent(key, mappingFunction)` tính value nếu khóa chưa có mapping; việc kiểm tra và cài đặt được thực hiện nguyên tử. Với cùng một khóa, mapping function được áp dụng tối đa một lần trong một lần gọi đang thực hiện cạnh tranh; các cập nhật khác có thể phải chờ function hoàn tất:

~~~java
ConcurrentHashMap<String, List<String>> groups =
        new ConcurrentHashMap<String, List<String>>();

groups.computeIfAbsent("admins", key -> new ArrayList<String>())
      .add("linh");
~~~

Trong ví dụ, map bảo đảm việc tạo mapping cho khóa `admins` không bị nhân đôi bởi các lời gọi đồng thời `computeIfAbsent` trên cùng khóa. Tuy nhiên, `ArrayList` được trả về vẫn là mutable và **không tự an toàn luồng**. Nếu nhiều luồng cùng gọi `add` trên cùng danh sách, cần dùng collection đồng thời bên trong, khóa riêng hoặc một chiến lược thay thế value bất biến.

Mapping function có thể trả `null`; khi đó không có mapping nào được cài đặt. Nếu function ném exception, exception được truyền cho caller và mapping không được tạo.

Mapping function nên ngắn và đơn giản. Trong lúc function tính toán cho một khóa, một số cập nhật khác trên map có thể phải chờ; không thực hiện I/O chậm hoặc công việc dài bên trong function.

### 5.2. compute

`compute(key, remappingFunction)` tính lại mapping cho khóa dựa trên giá trị hiện tại:

~~~java
ConcurrentHashMap<String, Integer> stock =
        new ConcurrentHashMap<String, Integer>();

stock.put("book", Integer.valueOf(5));

stock.compute("book", (key, oldValue) ->
        Integer.valueOf(oldValue == null ? 1 : oldValue.intValue() + 1));
~~~

Function nhận khóa và giá trị hiện tại. Nếu trả `null`, mapping bị xóa hoặc không được tạo; nếu trả giá trị khác null, mapping được cập nhật. Tính toán cho mapping đó được thực hiện nguyên tử.

### 5.3. merge

`merge(key, value, remappingFunction)` hữu ích khi cần cộng dồn hoặc kết hợp giá trị:

~~~java
ConcurrentHashMap<String, Integer> totals =
        new ConcurrentHashMap<String, Integer>();

totals.merge("orders", Integer.valueOf(1),
        (oldValue, increment) ->
                Integer.valueOf(oldValue.intValue()
                        + increment.intValue()));
~~~

Nếu khóa chưa có, `merge` cài giá trị được cung cấp. Nếu đã có, function kết hợp giá trị cũ và giá trị mới. Nếu function trả `null`, mapping bị xóa.

### 5.4. Không sửa cùng map từ bên trong mapping function

Không gọi thao tác cập nhật map trên chính `ConcurrentHashMap` đang được tính trong mapping function. Ví dụ gọi `put` hoặc một `compute` khác trên cùng map từ bên trong function có thể gây lỗi đệ quy hoặc làm cập nhật không thể hoàn tất. Hãy giữ function thuần, ngắn và chỉ tính ra giá trị mới.

## 6. Ví dụ bộ đếm đồng thời

### 6.1. Dùng ConcurrentHashMap và AtomicInteger (Java 5+)

Nếu cần tương thích với Java 5, có thể lưu `AtomicInteger` cho mỗi khóa và dùng `putIfAbsent` để tạo bộ đếm:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentCounter {
    private final ConcurrentHashMap<String, AtomicInteger> counts =
            new ConcurrentHashMap<String, AtomicInteger>();

    public void increment(String name) {
        AtomicInteger counter = counts.get(name);
        if (counter == null) {
            AtomicInteger candidate = new AtomicInteger();
            AtomicInteger existing = counts.putIfAbsent(name, candidate);
            counter = (existing == null) ? candidate : existing;
        }
        counter.incrementAndGet();
    }

    public int get(String name) {
        AtomicInteger counter = counts.get(name);
        return counter == null ? 0 : counter.get();
    }
}
~~~

Nhiều luồng có thể đồng thời tạo candidate, nhưng chỉ một `AtomicInteger` được cài vào map cho mỗi khóa. Mọi luồng sau đó lấy instance đang được lưu và tăng nó bằng thao tác atomic.

Điều này minh họa sự kết hợp hai cấp bảo vệ:

- `ConcurrentHashMap` bảo vệ việc tìm và cài đặt bộ đếm theo khóa.
- `AtomicInteger` bảo vệ phép tăng giá trị của bộ đếm đã được chia sẻ.

### 6.2. Dùng LongAdder cho bộ đếm có nhiều cập nhật (Java 8+)

Khi nhiều luồng thường xuyên tăng cùng một bộ đếm, `LongAdder` có thể giảm tranh chấp so với một biến atomic đơn:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> frequencies =
        new ConcurrentHashMap<String, LongAdder>();

public void record(String word) {
    frequencies.computeIfAbsent(word, key -> new LongAdder())
               .increment();
}

public long count(String word) {
    LongAdder adder = frequencies.get(word);
    return adder == null ? 0L : adder.sum();
}
~~~

`computeIfAbsent` bảo đảm việc tạo adder cho một khóa được phối hợp nguyên tử. `LongAdder.increment()` hỗ trợ nhiều luồng cập nhật đồng thời; `sum()` trả tổng hiện tại nhưng không phải snapshot nguyên tử trong lúc vẫn có cập nhật. Đây là lựa chọn phù hợp cho thống kê và telemetry, nơi cần thông lượng cập nhật cao hơn yêu cầu đọc một giá trị tuyến tính tuyệt đối tại mọi thời điểm.

Nếu cần một giá trị duy nhất với ngữ nghĩa đọc/ghi nguyên tử chặt chẽ hơn, cân nhắc `AtomicLong`. Không thay `AtomicLong` bằng `LongAdder` trong thuật toán cần compare-and-set hoặc quyết định nghiệp vụ dựa trên tổng chính xác ngay tại thời điểm đọc.

## 7. Iterator weakly consistent

Iterator và các view của `ConcurrentHashMap` được thiết kế để duyệt trong khi map vẫn có thể được cập nhật:

~~~java
ConcurrentHashMap<String, Integer> scores =
        new ConcurrentHashMap<String, Integer>();
scores.put("A", Integer.valueOf(80));
scores.put("B", Integer.valueOf(90));

for (Map.Entry<String, Integer> entry : scores.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
~~~

Iterator có tính **weakly consistent**:

- Không ném `ConcurrentModificationException` chỉ vì luồng khác cập nhật map trong lúc duyệt.
- Có thể phản ánh một số cập nhật xảy ra sau khi iterator được tạo.
- Không bảo đảm nhìn thấy mọi cập nhật mới nhất.
- Không phải snapshot cố định của map tại một thời điểm.

Đây là khác biệt với iterator fail-fast thường gặp ở collection không đồng bộ. Fail-fast chỉ là cơ chế phát hiện một số sửa đổi cấu trúc ngoài iterator; không phải cơ chế đồng bộ. Với `ConcurrentHashMap`, mục tiêu là cho phép duyệt đồng thời mà không khóa toàn bộ map.

Nếu cần một snapshot nhất quán cho báo cáo, hãy tạo snapshot theo một giao thức đồng bộ ở cấp ứng dụng, ví dụ ngừng cập nhật trong lúc sao chép hoặc duy trì phiên bản bất biến. Không dựa vào một lượt duyệt weakly consistent để đưa ra quyết định yêu cầu toàn bộ map phản ánh cùng một thời điểm.

## 8. size, isEmpty và mappingCount khi có cập nhật

Các phương thức thống kê như `size()`, `isEmpty()` và `mappingCount()` hữu ích cho giám sát, nhưng khi map đang được cập nhật đồng thời, kết quả có thể chỉ phản ánh trạng thái tạm thời:

- `size()` trả số mapping dạng `int`.
- `mappingCount()` trả số mapping dạng `long` (Java 8+), phù hợp hơn khi số lượng có thể vượt giới hạn kiểu int.
- `isEmpty()` cho biết quan sát tại thời điểm gọi.

Không dùng `if (map.size() < limit) map.put(...)` để giới hạn số phần tử. Nhiều luồng có thể cùng thấy size còn dưới ngưỡng rồi cùng thêm, làm vượt giới hạn. Nếu cần quota hoặc giới hạn tổng thể, dùng semaphore, khóa, bộ đếm atomic có giao thức cấp phép hoặc một cấu trúc chuyên biệt.

## 9. Memory consistency và publication của value

`ConcurrentHashMap` cung cấp bảo đảm visibility theo từng mapping. Hành động trước khi một value được đưa vào map cho một khóa xảy ra-before một lần truy xuất không null tiếp theo cho khóa đó trong luồng khác.

Ví dụ:

~~~java
final class UserConfig {
    String locale;
    int pageSize;
}

ConcurrentHashMap<String, UserConfig> configs =
        new ConcurrentHashMap<String, UserConfig>();

UserConfig config = new UserConfig();
config.locale = "vi";
config.pageSize = 20;
configs.put("user-7", config);

// Luồng khác:
UserConfig received = configs.get("user-7");
if (received != null) {
    System.out.println(received.locale);
    System.out.println(received.pageSize);
}
~~~

Nếu luồng đọc nhận được value khác null từ mapping đã được cài đặt, nó nhìn thấy các phép ghi khởi tạo diễn ra trước thao tác đưa value vào map. Đây là bảo đảm publication của dữ liệu ban đầu.

Nhưng map không tự đồng bộ những thay đổi tiếp theo trên object:

~~~java
// Sau khi đã put:
config.pageSize = 50; // Không tự được bảo vệ bởi ConcurrentHashMap
~~~

Nếu luồng khác đồng thời đọc/ghi `pageSize`, cần trường `volatile`, khóa, đối tượng bất biến mới hoặc một kiểu dữ liệu thread-safe. Concurrent map bảo vệ cấu trúc ánh xạ và công bố value; nó không biến mọi object được lưu thành thread-safe.

## 10. Tính nguyên tử theo khóa không phải transaction nhiều khóa

`ConcurrentHashMap` cung cấp các thao tác nguyên tử cho một mapping, nhưng không phải một transaction tổng thể cho nhiều khóa.

Ví dụ:

~~~java
map.put("A", valueA);
map.put("B", valueB);
~~~

Một luồng khác có thể quan sát trạng thái sau khi khóa A được cập nhật nhưng trước khi khóa B được cập nhật. Nếu nghiệp vụ yêu cầu cả hai thay đổi cùng xuất hiện như một đơn vị, cần dùng khóa ở cấp nghiệp vụ, một đối tượng trạng thái bất biến được thay thế bằng một tham chiếu atomic, hoặc cơ chế transaction phù hợp.

Tương tự, chuỗi `get` rồi `put` không nguyên tử. Hãy tìm API thao tác điều kiện như `putIfAbsent`, `replace`, `compute` hoặc `merge` cho đúng trường hợp.

## 11. Bulk operations trong Java 8+

`ConcurrentHashMap` cung cấp các thao tác bulk như `forEach`, `search` và `reduce`. Chúng có thể xử lý map song song khi phù hợp:

~~~java
ConcurrentHashMap<String, Long> totals =
        new ConcurrentHashMap<String, Long>();

totals.put("north", Long.valueOf(10));
totals.put("south", Long.valueOf(20));

totals.forEach(1L, (key, value) ->
        System.out.println(key + " = " + value));

long sum = totals.reduceValuesToLong(
        1L,
        value -> value.longValue(),
        0L,
        Long::sum);
~~~

Tham số `parallelismThreshold` quyết định ngưỡng kích hoạt xử lý song song; giá trị rất nhỏ có thể tăng mức song song, còn giá trị rất lớn thường khiến thao tác xử lý tuần tự. Các bulk operation cũng quan sát map theo trạng thái đồng thời, không tạo snapshot transaction. Function truyền vào nên độc lập, không phụ thuộc thứ tự thực thi và không sửa map theo cách gây đệ quy.

Bulk operations hữu ích cho thống kê và xử lý dữ liệu có thể kết hợp. Nếu cần một báo cáo nhất quán theo một thời điểm, phải tạo snapshot bằng cơ chế riêng trước khi xử lý.

## 12. Chọn ConcurrentHashMap hay cơ chế khác?

| Nhu cầu | Lựa chọn cân nhắc |
| --- | --- |
| Nhiều luồng đọc và cập nhật mapping độc lập | `ConcurrentHashMap`. |
| Cần cập nhật có điều kiện cho một khóa | `putIfAbsent`, `replace`, `remove(key, value)`. |
| Cần tính toán value khi thiếu hoặc cập nhật dựa trên value cũ | `computeIfAbsent`, `compute`, `merge` (Java 8+). |
| Map gần như chỉ đọc sau giai đoạn khởi tạo | Map bất biến hoặc bản sao chỉ đọc có publication an toàn. |
| Cần transaction nhất quán trên nhiều khóa | Khóa hoặc cơ chế transaction ở cấp ứng dụng. |
| Cần giới hạn tổng số entry | Semaphore/quota hoặc giao thức admission control; không dựa riêng vào `size()`. |
| Value có trạng thái mutable được nhiều luồng sửa | Value thread-safe như `AtomicInteger`, `LongAdder` hoặc đồng bộ riêng. |

Không thay mọi `HashMap` bằng `ConcurrentHashMap` theo thói quen. Nếu map chỉ được dùng bởi một luồng hoặc không thay đổi sau khi công bố an toàn, một map thông thường có thể đơn giản và phù hợp hơn.

## 13. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| `ConcurrentHashMap` cho phép value `null` như `HashMap`. | Không nhận cả khóa lẫn value null. |
| `get` rồi `put` tạo thành một thao tác nguyên tử. | Hai lời gọi riêng biệt; dùng thao tác điều kiện hoặc compute. |
| Map thread-safe nên value mutable cũng thread-safe. | Map chỉ bảo vệ mapping; value cần cơ chế riêng. |
| Iterator tạo snapshot. | Iterator weakly consistent và có thể quan sát một phần cập nhật đồng thời. |
| `size()` có thể dùng để thực thi quota chính xác. | Số liệu có thể tạm thời; kiểm tra rồi thêm là race. |
| Một thao tác compute nguyên tử trên một khóa làm toàn map transaction. | Atomicity được áp dụng cho mapping liên quan, không cho nhiều khóa. |
| `computeIfAbsent` mapping function có thể thực hiện I/O tùy ý. | Function nên ngắn; cập nhật khác có thể bị chặn trong khi tính toán. |
| Nội bộ ConcurrentHashMap luôn dùng cùng một cấu trúc qua mọi JDK. | Chỉ dựa vào hợp đồng API; không phụ thuộc chi tiết triển khai nội bộ hoặc cơ chế phân đoạn cũ. |

## 14. Bài tập tự kiểm tra

**Câu 1.** Vì sao `ConcurrentHashMap` không cho phép khóa và value là `null`?

**Đáp án:** Để `get(key)` trả `null` có nghĩa rõ ràng là không có mapping, tránh nhập nhằng với một mapping hiện diện nhưng chứa null trong môi trường đồng thời.

**Câu 2.** Hai luồng cùng gọi `putIfAbsent("config", value)` với hai value khác nhau. Điều gì được bảo đảm?

**Đáp án:** Chỉ một value được cài cho khóa nếu trước đó chưa có mapping; thao tác kiểm tra và cài đặt là nguyên tử theo khóa.

**Câu 3.** Vì sao `map.get(key)` rồi `map.put(key, newValue)` không phù hợp để tăng bộ đếm?

**Đáp án:** Hai luồng có thể cùng đọc giá trị cũ và ghi cùng kết quả mới, làm mất cập nhật. Dùng `compute`, `merge` hoặc value atomic.

**Câu 4.** Iterator của `ConcurrentHashMap` có ném `ConcurrentModificationException` khi map bị cập nhật đồng thời không?

**Đáp án:** Không chỉ vì cập nhật đồng thời; iterator weakly consistent và không phải snapshot.

**Câu 5.** `computeIfAbsent` tạo một `ArrayList` cho khóa. Nhiều luồng cùng thêm phần tử vào list có an toàn không?

**Đáp án:** Không. Việc tạo mapping được phối hợp nguyên tử, nhưng `ArrayList` vẫn không thread-safe. Cần value thread-safe hoặc đồng bộ riêng.

**Câu 6.** `size()` trả 99. Có thể dùng kết quả đó để bảo đảm map không vượt 100 entry khi nhiều luồng cùng thêm không?

**Đáp án:** Không. Các luồng có thể cùng quan sát 99 và cùng thêm. Cần cơ chế quota/admission control nguyên tử.

**Câu 7.** `ConcurrentHashMap` có thể bảo đảm hai khóa A và B được cập nhật cùng lúc như một transaction không?

**Đáp án:** Không. Atomicity theo mapping không tạo transaction nhiều khóa; cần khóa hoặc cơ chế trạng thái/transaction ở cấp ứng dụng.

## Ghi nhớ

`ConcurrentHashMap` là map an toàn luồng cho truy cập và cập nhật đồng thời. Dùng `putIfAbsent`, `replace` và `remove(key, value)` cho cập nhật có điều kiện; dùng `computeIfAbsent`, `compute` và `merge` trong Java 8+ để tránh chuỗi đọc-sửa-ghi không nguyên tử. Map không nhận `null`, iterator weakly consistent và các thống kê như `size()` chỉ phản ánh trạng thái quan sát khi có cập nhật đồng thời. Bảo đảm đồng thời áp dụng cho mapping và publication của value, không tự làm object mutable thread-safe hay tạo transaction nhiều khóa. Chỉ dựa vào hợp đồng API, không dựa vào chi tiết triển khai nội bộ cũ.

### Tài liệu tham khảo

- [Java SE API — `ConcurrentHashMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): thao tác nguyên tử, bulk operations, iterator, memory consistency và các phương thức compute/merge.
- [Java SE API — `ConcurrentMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html): hợp đồng thao tác nguyên tử theo khóa.
- [Java SE API — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): bộ đếm nguyên tử cho Java 5+.
- [Java SE API — `LongAdder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): bộ đếm tối ưu cho nhiều luồng cập nhật (Java 8+).
