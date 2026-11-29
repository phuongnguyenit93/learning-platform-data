# Chọn List, Set và Map theo phép toán dữ liệu

## 1. Chọn cấu trúc dữ liệu từ phép toán, không chỉ từ tên lớp

Trong module **DATA_PROCESSING**, một pipeline thường đọc nguồn từ collection, tệp, truy vấn hoặc sự kiện; chuẩn hóa, lọc, biến đổi, khử trùng, sắp xếp, join, gom nhóm và tổng hợp bằng Java Collections/Stream API hoặc các hệ batch, streaming và phân tán. Trước khi viết `new ArrayList<>()` hay `new HashMap<>()`, cần xác định **đơn vị dữ liệu**, **phép toán cần thực hiện**, **bất biến phải giữ**, **khối lượng dữ liệu** và **phạm vi sống của trạng thái**.

Ba interface cốt lõi có những lời hứa khác nhau:

- **`List<E>`**: dãy phần tử có vị trí; **cho phép trùng lặp**; hữu ích khi cần duyệt theo thứ tự, truy cập chỉ số hoặc giữ các occurrence của nguồn.
- **`Set<E>`**: tập các phần tử **duy nhất theo phép bằng nhau** của triển khai; hữu ích khi cần membership hoặc distinct.
- **`Map<K,V>`**: ánh xạ mỗi **khóa duy nhất** tới một giá trị; hữu ích khi cần tra cứu, cập nhật trạng thái, index, nhóm hoặc tổng hợp theo khóa. `Map` **không** kế thừa `Collection`; các view như `values()`, `keySet()` và `entrySet()` mới có dạng collection/set.

Điều quan trọng: lựa chọn interface **không tự quyết định** thứ tự duyệt, tốc độ của mọi thao tác, độ bền dữ liệu hay khả năng chạy đồng thời. Đó là đặc tính của **implementation**, cách tạo khóa/giá trị và hợp đồng của toàn pipeline.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **dãy occurrence**, **tập giá trị duy nhất** và **ánh xạ khóa→giá trị**.
2. Chọn `ArrayList`, `LinkedList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `HashMap`, `LinkedHashMap`, `TreeMap`, `EnumMap` khi phù hợp.
3. Giải thích hợp đồng `equals()`, `hashCode()`, `Comparator` và nguy cơ khóa mutable.
4. Lựa chọn kiểu cấu trúc cho filter, dedup, frequency count, grouping, join, latest-by-key và aggregations.
5. Phân biệt `Stream.distinct()`, `Collectors.toSet()`, `groupingBy()`, `toMap()`, `toList()` với nhu cầu thực tế.
6. Dự toán độ phức tạp, số khóa/nhóm, kích thước bộ nhớ và chi phí giữ toàn bộ records.
7. Hiểu giới hạn của cấu trúc in-memory trong batch lớn, streaming, multi-thread và xử lý phân tán.
8. Viết các chương trình Java 17 có kiểm tra bất biến, thứ tự, duplicate, currency và tie-breaking.

### 1.2. Câu hỏi quyết định nhanh

| Câu hỏi nghiệp vụ | Cấu trúc xuất phát | Vì sao |
| --- | --- | --- |
| Phải giữ **mọi occurrence**, kể cả hai records trùng | `List<Record>` | Có vị trí, cho phép duplicates |
| Chỉ cần kiểm tra một ID đã xuất hiện trong **phạm vi một run** | `Set<EventId>` | Membership/uniqueness |
| Đếm occurrences theo customer ID | `Map<CustomerId, Long>` | Một counter theo mỗi key |
| Giữ **toàn bộ records** theo mỗi customer | `Map<CustomerId, List<Record>>` | Mỗi key ánh xạ sang danh sách occurrence |
| Chỉ cần tổng tiền/số lượng theo currency và customer | `Map<GroupKey, Summary>` | Trạng thái gọn, không giữ toàn bộ rows |
| Cần kiểm tra key có tồn tại và còn tra được value | `Map<Key, Value>` | Set không trả associated value |
| Cần distinct values **theo thứ tự xuất hiện** | `LinkedHashSet<Value>` | Uniqueness và insertion order |
| Cần duyệt keys **theo thứ tự tăng** | `TreeMap<Key, Value>` | Sorted map theo comparator |
| Cần thứ tự xử lý records của nguồn | `List<Record>` hoặc nguồn tuần tự | Không dựa vào duyệt `HashMap` |

### 1.3. Ví dụ xuyên suốt

Giả sử nguồn có sáu *occurrences*:

| Vị trí | eventId | customerId | currency | amount |
| --- | --- | --- | --- | ---: |
| 0 | e1 | A | USD | 10.00 |
| 1 | e2 | B | USD | 5.00 |
| 2 | e3 | A | USD | 7.50 |
| 3 | e2 | B | USD | 5.00 |
| 4 | e4 | A | EUR | 3.00 |
| 5 | e5 | C | USD | 2.50 |

Dòng vị trí 3 là duplicate chính xác của e2 trong ví dụ. Tuy nhiên:

- Một `List<Payment>` có **6 phần tử**, đúng với số occurrences đã đọc.
- Một `Set<String>` gồm event IDs có **5 ID**, nếu `eventId` thực sự unique trong phạm vi business này.
- Một `Map<String, Payment>` theo eventId có **5 entries**, nhưng phải quy định sẽ xử lý **conflicting duplicate** thế nào.
- Một `Map<GroupKey, Summary>` sau dedup có bốn nhóm: A/USD, B/USD, A/EUR, C/USD.
- Tổng hợp USD đúng là **25.00 USD** (10.00 + 5.00 + 7.50 + 2.50), EUR là **3.00 EUR**; không gộp EUR vào USD mà không có chính sách tỷ giá.

Những cấu trúc trên **không thay thế nhau**: chúng biểu diễn những đơn vị và bất biến khác nhau.

## 2. List: giữ occurrence, vị trí và thứ tự

`List<E>` phù hợp khi pipeline cần:

- Lưu một batch các bản ghi và duyệt qua **từng occurrence**.
- Bảo toàn thứ tự do nguồn hoặc business quyết định.
- Truy cập phần tử theo index, phân trang hoặc cắt batch theo vị trí.
- Dùng `sort` để tạo thứ tự xác định phục vụ report.
- Lưu nhiều versions/history của cùng entity.
- Cho phép duplicates hợp lệ (ví dụ nhiều lần mua cùng SKU).

### 2.1. ArrayList thường là lựa chọn mặc định

`ArrayList` dùng mảng có thể mở rộng, hỗ trợ đọc theo index thời gian hằng số trung bình và duyệt tuần tự hiệu quả. Thêm ở cuối có **amortized O(1)**, nhưng khi resize có lần sao chép `O(n)`. Thêm/xóa giữa mảng dịch chuyển phần tử `O(n)`.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> ids = new ArrayList<>();
ids.add("e1");
ids.add("e2");
ids.add("e2");     // List cho phép duplicate.
System.out.println(ids.size()); // 3
System.out.println(ids.get(1)); // e2
~~~

Đừng dùng `ArrayList.contains(id)` lặp trên hàng triệu IDs để dedup: mỗi lần dò **O(n)**, tổng chi phí có thể thành **O(N²)**. Dùng `HashSet` để kiểm tra membership khi không cần toàn bộ lịch sử occurrence trong thao tác đó.

### 2.2. LinkedList không mặc nhiên nhanh hơn

`LinkedList` là danh sách liên kết hai chiều. Thêm/xóa tại đầu/cuối có thể hiệu quả, nhưng truy cập index là `O(n)` và mỗi node tốn object/links. Trong nhiều batch xử lý data, `ArrayList` cho locality CPU và overhead bộ nhớ tốt hơn.

Nếu mục tiêu là hàng đợi FIFO, thường nên cân nhắc `ArrayDeque` cho single-thread hoặc `ArrayBlockingQueue`/`LinkedBlockingQueue` có giới hạn cho producer–consumer. **`LinkedList` không phải cấu trúc tối ưu mặc định chỉ vì cần queue.**

### 2.3. Thứ tự nào được giữ?

“Có thứ tự” phải gắn với một hợp đồng:

- **Encounter order**: thứ tự duyệt của nguồn có thứ tự, ví dụ `ArrayList`.
- **Source sequence**: offset Kafka trong cùng partition, số dòng của snapshot hoặc revision.
- **Event time order**: theo `eventTime`; có thể khác encounter order.
- **Business priority order**: theo ưu tiên/giá và tie-breaker.
- **Insertion order**: khi phần tử được đưa vào cấu trúc.

`List` giữ thứ tự thêm vào **trong JVM đó**, nhưng nếu một source stream không có encounter order hoặc các tasks xử lý phân tán, thứ tự hợp nhất cuối **không được suy ra chỉ từ việc sử dụng List**.

### 2.4. List.sort thay đổi danh sách; Stream.sorted tạo kết quả duyệt khác

~~~java
List<Integer> batch = new ArrayList<>(
    List.of(9, 2, 9, 1));
batch.sort(Integer::compareTo);
System.out.println(batch); // [1, 2, 9, 9]

// Không mutate source, thu kết quả mới:
List<Integer> descending = batch.stream()
    .sorted(java.util.Comparator.reverseOrder())
    .toList();
System.out.println(descending); // [9, 9, 2, 1]
~~~

`Stream.toList()` (Java 16+) trả một `List` **unmodifiable**, không hứa kiểu cụ thể hay identity với source. Nếu cần thêm/xóa/sort kết quả, tạo `new ArrayList<>(stream.toList())` hoặc dùng collector phù hợp.

## 3. Set: duy nhất theo nghĩa nào?

`Set<E>` không cho hai phần tử **bằng nhau theo quy tắc của implementation** cùng tồn tại. Đây là lựa chọn cho:

- Kiểm tra một eventId có xuất hiện trong tập hay không.
- Lấy tập mã khách hàng, currency, category phân biệt.
- Tìm giao, hợp, hiệu của các tập giá trị.
- Kiểm tra membership khi lọc lớn.
- Duy trì một tập khóa đã thấy trong **phạm vi RAM** của một stage.
- Xác minh uniqueness của input snapshot.

### 3.1. HashSet

`HashSet` thường có `add`, `contains`, `remove` trung bình **O(1)** với hash distribution và cấu hình phù hợp. Không có hợp đồng iteration order.

~~~java
import java.util.HashSet;
import java.util.Set;

Set<String> seen = new HashSet<>();
System.out.println(seen.add("e1")); // true
System.out.println(seen.add("e2")); // true
System.out.println(seen.add("e2")); // false
System.out.println(seen.size());    // 2
~~~

Không dùng thứ tự duyệt `HashSet` làm thứ tự output có ý nghĩa. Thứ tự có thể thay đổi khi resize, thay data/runtime hoặc phiên bản code.

### 3.2. LinkedHashSet khi cần thứ tự gặp đầu tiên

`LinkedHashSet` giữ insertion order bên cạnh uniqueness. Ví dụ:

~~~java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

List<String> input =
    List.of("B", "A", "B", "C", "A");

Set<String> firstSeen = new LinkedHashSet<>(input);
System.out.println(firstSeen); // [B, A, C]
~~~

Đây là **thứ tự xuất hiện trong list đầu vào**. Với parallel/unordered/distributed source, không có nghĩa “lần xuất hiện đầu tiên toàn hệ” nếu chưa định nghĩa tie-breaker và global ordering.

### 3.3. TreeSet khi cần tập có thứ tự

`TreeSet` thường thực hiện `add`/`contains`/`remove` **O(log K)** và duyệt theo natural order hoặc `Comparator`. Nó thích hợp cho distinct keys **được sort** hoặc range query; nhưng việc xác định “trùng” dựa trên comparator trả về 0, cần **nhất quán với equals** nếu muốn bảo toàn contract của `Set`.

~~~java
import java.util.Set;
import java.util.TreeSet;

Set<Integer> sorted = new TreeSet<>(
    java.util.List.of(9, 1, 9, 4));
System.out.println(sorted); // [1, 4, 9]
~~~

Không dùng comparator chỉ so timestamp nếu hai events khác nhau có cùng timestamp mà vẫn cần giữ cả hai. Trong `TreeSet` chúng có thể bị coi là “bằng nhau”, khiến một event mất. Comparator cho record cần tie-breaker như eventId hoặc revision khi domain yêu cầu.

### 3.4. EnumSet và tập giá trị có miền nhỏ

Nếu giá trị là `enum`, `EnumSet` có thể rất gọn và nhanh, ví dụ tập các trạng thái hợp lệ. Nhưng `EnumSet` không chứa null và chỉ dùng với một kiểu enum; không áp dụng để dedup event IDs tùy ý.

### 3.5. Set không tự bảo đảm durable dedup

Một `HashSet<EventId>` trong RAM biến mất khi JVM chết; nó cũng không tự đồng bộ giữa nhiều workers. Nếu source replay một event đã có side effect ở database nhưng checkpoint chưa commit, Set mới rỗng có thể không phát hiện bản sao.

Với pipeline cần không nhân đôi tác dụng phụ, dùng **durable idempotency ledger, unique key/transaction, dedup state checkpoint** có retention phù hợp replay horizon. `Set` chỉ là một **cấu trúc nội bộ** hỗ trợ thuật toán.

## 4. Map: một khóa tới một giá trị hoặc trạng thái

`Map<K,V>` mô hình hóa ánh xạ **khóa** sang **giá trị**, có thể dùng cho:

- Tra giá trị tham chiếu theo ID.
- Latest snapshot theo orderId.
- Counter/frequency map theo customerId.
- Partial sums theo group key.
- In-memory index phục vụ join.
- Trạng thái keyed windows trong một stage.
- Map từ eventId tới payload fingerprint để phân biệt duplicate và conflict.

### 4.1. HashMap và các thao tác cơ bản

`HashMap` thường hỗ trợ `get`, `put`, `containsKey`, `remove` trung bình O(1), không hứa iteration order. Một key chỉ ánh xạ tới **một** value tại một thời điểm.

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> count = new HashMap<>();
count.put("A", 1);
count.put("A", 2); // Thay value cũ của A.

count.merge("A", 1, Integer::sum);
System.out.println(count.get("A")); // 3
System.out.println(count.size());   // 1
~~~

Nếu `put(eventId, event)` được gọi khi key đã tồn tại, value cũ sẽ bị ghi đè. Đây có thể là đúng với **latest-by-key** nếu có version guard, nhưng có thể **che duplicate conflict** nếu dùng làm dedup.

### 4.2. Phân biệt containsKey và get==null

Nếu implementation cho phép null value, `get(k)==null` có thể do **key vắng mặt** hoặc **key đang map tới null**. Dùng `containsKey(k)` hoặc định nghĩa value không bao giờ null.

~~~java
Map<String, String> status = new HashMap<>();
status.put("A", null);

System.out.println(status.get("A"));         // null
System.out.println(status.containsKey("A")); // true
~~~

Trong dữ liệu xử lý thực tế, thường tốt hơn tạo một type rõ như `Optional` ở ranh giới API hoặc trạng thái domain `MISSING/UNKNOWN` thay vì dùng null lẫn cho nhiều nghĩa.

### 4.3. LinkedHashMap: iteration order có chủ đích

`LinkedHashMap` duyệt theo insertion order mặc định; có cấu hình **access-order** hữu ích cho LRU-like map, nhưng không tự có bounded eviction hoặc thread safety.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Integer> firstInserted =
    new LinkedHashMap<>();
firstInserted.put("B", 1);
firstInserted.put("A", 2);
firstInserted.put("B", 3);
System.out.println(firstInserted.keySet()); // [B, A]
~~~

Cập nhật B không đổi thứ tự insertion order thông thường. Trong access-order mode, đọc `get` có thể thay iteration order; cần hiểu rõ nếu dùng cho cache, audit hoặc order-sensitive output.

### 4.4. TreeMap: sắp theo key

`TreeMap` giữ keys theo natural order/comparator, các thao tác chính khoảng **O(log K)**. Thích hợp khi cần duyệt range hoặc kết xuất sorted by key.

~~~java
import java.util.Map;
import java.util.TreeMap;

Map<Integer, String> byHour = new TreeMap<>();
byHour.put(12, "noon");
byHour.put(8, "morning");
System.out.println(byHour.keySet()); // [8, 12]
~~~

Comparator trả 0 có nghĩa hai keys được coi là cùng key đối với `TreeMap`, ngay cả khi `equals` của chúng khác nhau. Không dùng comparator bị thiếu tie-breaker cho entity keys.

### 4.5. EnumMap, IdentityHashMap và khi không nên dùng

`EnumMap` phù hợp key là enum và tối ưu cho tập enum values; nó không nhận null key. `IdentityHashMap` so sánh khóa bằng `==` thay vì `equals`, nên **không phù hợp cho business IDs**, dù hai chuỗi có cùng nội dung. Nó chỉ có các use case dựa trên identity object như graph traversal nội bộ.

## 5. So sánh độ phức tạp và bộ nhớ

Với N là số phần tử trong dãy, K là số khóa/phần tử duy nhất (ước lượng dưới giả định cấu trúc bình thường):

| Cấu trúc | Thêm | Lookup/membership | Xóa | Duyệt toàn bộ | Thứ tự duyệt |
| --- | --- | --- | --- | --- | --- |
| `ArrayList` | Cuối: amortized O(1); giữa O(N) | Theo index O(1); contains O(N) | Cuối O(1); giữa O(N) | O(N) | Vị trí trong List |
| `LinkedList` | Đầu/cuối O(1) | Theo index/contains O(N) | Đầu/cuối O(1); tìm rồi xóa O(N) | O(N) | Vị trí trong List |
| `HashSet` | Trung bình O(1) | Trung bình O(1) | Trung bình O(1) | O(K) theo kích thước/capacity | Không bảo đảm |
| `LinkedHashSet` | Trung bình O(1) | Trung bình O(1) | Trung bình O(1) | O(K) | Insertion order |
| `TreeSet` | O(log K) | O(log K) | O(log K) | O(K) | Comparator order |
| `HashMap` | Trung bình O(1) | Trung bình O(1) | Trung bình O(1) | O(K) theo capacity | Không bảo đảm |
| `LinkedHashMap` | Trung bình O(1) | Trung bình O(1) | Trung bình O(1) | O(K) | Insertion/access order |
| `TreeMap` | O(log K) | O(log K) | O(log K) | O(K) | Comparator order |

Các con số là khái quát thường dùng, **không phải thời gian chạy cam kết**. Hash collision, resize, kích thước object, GC, CPU cache, comparator cost và concurrency có thể làm thay đổi đáng kể. Java `HashMap` có thể có tree bins cho collision trong một số điều kiện, nhưng không nên lấy điều đó làm lý do sử dụng hash không ổn định hoặc khóa tùy biến kém.

### 5.1. Khác biệt lớn: giữ dữ liệu gốc so với trạng thái tổng hợp

- `List<Row>` giữ **N references** và có thể giữ nguyên N row objects.
- `Set<Key>` giữ **K keys** để kiểm tra membership, không tự giữ mọi raw event.
- `Map<Key, Long>` giữ **K counters**.
- `Map<Key, List<Row>>` giữ **N rows + K nhóm**, có thêm overhead từ nhiều lists.
- `Map<Key, Summary>` giữ **K summaries** nếu Summary có kích thước cố định.
- `TreeMap` có node links và comparator cost; `HashMap` có capacity/load factor overhead.

Với một triệu bản ghi và chỉ 10.000 nhóm, giữ tất cả `List<Row>` theo nhóm có thể tốn nhiều RAM hơn chỉ lưu `(count,sum)` trên mỗi nhóm. Tuy nhiên **K có thể gần N** khi cardinality cao; ngay cả map summary cũng có thể vượt memory budget.

### 5.2. Bộ nhớ và kích thước key

Không chỉ tính số rows. Một event ID là chuỗi dài vài trăm ký tự, composite key chứa nhiều Strings hoặc giá trị BigDecimal có object overhead. Nếu input JSON payload lớn, map giữ reference tới full object có thể vô tình giữ cả payload trong heap.

Giới hạn theo **records, bytes, keys, state lifetime và inflight requests**; không tuyên bố một HashMap O(K) là đủ nhỏ cho mọi K.

## 6. equals, hashCode và Comparator là hợp đồng dữ liệu

Với `HashSet`/`HashMap`, hai keys logic bằng nhau phải có **hashCode bằng nhau**:

\[
a.equals(b) \Rightarrow a.hashCode() = b.hashCode().
\]

Chiều ngược lại **không bắt buộc**: hai keys khác nhau có thể hash collision, nhưng map/set vẫn phải phân biệt qua `equals`.

### 6.1. Records thường thuận lợi cho value keys

Java 17 `record` tự sinh `equals` và `hashCode` theo components. Với khóa tổ hợp:

~~~java
record GroupKey(String customerId, String currency) {}

GroupKey x = new GroupKey("A", "USD");
GroupKey y = new GroupKey("A", "USD");

System.out.println(x.equals(y));                  // true
System.out.println(x.hashCode() == y.hashCode()); // true
~~~

Nhưng `record` **không đóng băng mọi đối tượng lồng bên trong**: nếu component là `List` mutable và list thay đổi sau khi dùng record làm key, hash/equality có thể thay đổi. Nên dùng components thực sự immutable (String, enum, primitive, Instant...) hoặc defensive copies.

### 6.2. Khóa mutable phá lookup

~~~java
import java.util.HashMap;
import java.util.Map;

final class MutableKey {
    String id;
    MutableKey(String id) { this.id = id; }
    @Override public boolean equals(Object other) {
        return other instanceof MutableKey k
            && java.util.Objects.equals(id, k.id);
    }
    @Override public int hashCode() {
        return java.util.Objects.hashCode(id);
    }
}

Map<MutableKey, String> map = new HashMap<>();
MutableKey key = new MutableKey("A");
map.put(key, "value");
key.id = "B"; // Sai: thay trạng thái ảnh hưởng hashCode.
~~~

Sau mutation, việc `get(key)` hoặc `remove(key)` không còn đáng tin cậy. **Không làm như trên trong production.** Chọn key immutable, canonical trước khi insert.

### 6.3. Comparator equality có thể làm mất bản ghi

~~~java
record Event(String id, long eventTime) {}

java.util.Comparator<Event> byTimeOnly =
    java.util.Comparator.comparingLong(
        Event::eventTime);

java.util.Set<Event> events =
    new java.util.TreeSet<>(byTimeOnly);

events.add(new Event("e1", 1000));
events.add(new Event("e2", 1000));

System.out.println(events.size()); // 1
~~~

Hai events khác ID nhưng cùng eventTime bị comparator coi là bằng nhau. Nếu mục tiêu là sắp thứ tự **cả hai** bản ghi, dùng `List.sort` với comparator có tie-breaker:

~~~java
java.util.Comparator<Event> byTimeThenId =
    java.util.Comparator.comparingLong(Event::eventTime)
        .thenComparing(Event::id);
~~~

Nếu cần distinct theo business key, đừng dùng comparator theo eventTime để “dedup”; hãy dùng business ID có contract.

### 6.4. Canonical key cần được định nghĩa

Trong xử lý dữ liệu, hai dạng mã có thể khác nhau do whitespace, Unicode normalization, case hoặc source system. Trước khi đưa vào Set/Map:

- Xác định có trim/collapse whitespace hay không.
- Quy định case sensitivity theo domain, không tự lowercase mọi ID.
- Cân nhắc Unicode NFC nếu business cho rằng hai biểu diễn có dấu tương đương.
- Định nghĩa null/blank keys: reject, quarantine hay nhóm `UNKNOWN` có kiểm soát.
- Với composite key, dùng record/components rõ thay vì nối chuỗi mơ hồ.

Ví dụ `(tenant="AB", id="C")` và `(tenant="A", id="BC")` đều tạo chuỗi `"ABC"` nếu nối tùy tiện. Dùng `record CustomerKey(String tenant, String id)` để phân biệt.

## 7. Mutability, null và factories trong Java 17

### 7.1. List.of, Set.of, Map.of

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;

List<String> list = List.of("A", "B");
Set<String> set = Set.of("A", "B");
Map<String, Integer> map = Map.of("A", 1, "B", 2);
~~~

Các factory này tạo collections/maps **unmodifiable**, không chấp nhận null elements/keys/values. `Set.of("A","A")` và `Map.of("A",1,"A",2)` ném exception vì duplicate; đừng dùng chúng để **âm thầm dedup** đầu vào có duplicates.

Không nhầm `unmodifiable` với **deep immutable**: phần tử là object mutable vẫn có thể bị thay đổi. Cần bảo vệ nested lists/maps nếu chúng là state snapshot.

### 7.2. Arrays.asList và Collections.unmodifiableList

`Arrays.asList(array)` tạo list kích thước cố định **backed by array**: `set` có thể thay phần tử, nhưng `add/remove` không được. `Collections.unmodifiableList(original)` là **view**: không sửa qua view, nhưng original có thể tiếp tục thay đổi và view phản ánh thay đổi đó.

Nếu cần snapshot:

~~~java
List<String> mutable =
    new java.util.ArrayList<>(List.of("A", "B"));

List<String> snapshot = List.copyOf(mutable);
mutable.add("C");

System.out.println(snapshot); // [A, B]
~~~

`List.copyOf` tạo một unmodifiable list và snapshot của danh sách phần tử ở thời điểm tạo (tham chiếu tới elements, không deep-copy từng element); yêu cầu không có null.

### 7.3. Stream.toList và Collectors.toList

`stream.toList()` trong Java 17 trả unmodifiable list. `Collectors.toList()` **không cam kết** kiểu/mutability/serializability/thread safety cụ thể; hiện có thể hoạt động như list mutable ở một implementation nhưng đừng phụ thuộc contract đó.

Nếu cần mutable result, dùng:

~~~java
List<String> mutableResult = ids.stream()
    .filter(id -> !id.isBlank())
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
~~~

### 7.4. Null trong HashMap và ConcurrentHashMap

`HashMap` hỗ trợ một null key và null values, nhưng `ConcurrentHashMap` không hỗ trợ null keys/values. `TreeMap` với natural ordering thông thường không chấp nhận null key; comparator tùy chỉnh có thể thay cách xử lý nhưng phải làm rõ.

Không trộn `null` với “missing” ở source và “not yet computed” trong state. Tạo kiểu trạng thái rõ sẽ giúp tránh bug `computeIfAbsent` và `merge`.

## 8. Các phép toán dữ liệu và lựa chọn cấu trúc

| Phép toán | Cấu trúc | Nguyên tắc |
| --- | --- | --- |
| Lọc giữ thứ tự occurrences | `List<Row>` hoặc Stream tuần tự | Không xóa duplicates hợp lệ |
| Kiểm tra ID đã thấy | `Set<Id>` | Cần đúng scope/retention |
| Giữ ID theo thứ tự xuất hiện | `LinkedHashSet<Id>` | Thứ tự encounter rõ |
| Tìm tập giao giữa hai nguồn | `Set<Key>` bên nhỏ + scan bên còn lại | Kiểm soát memory K |
| Frequency count | `Map<Key,Long>` | Mỗi key có một counter |
| Latest snapshot theo entity | `Map<Id,Record>` | Có revision/time + tie-breaker |
| Group full rows | `Map<Key,List<Row>>` | RAM O(N+K) |
| Group count/sum | `Map<Key,Summary>` | RAM O(K) với state cố định |
| Join dimension nhỏ | `Map<JoinKey,Dimension>` | Unique key và version snapshot |
| One-to-many lookup | `Map<Key,List<Row>>` | Có fanout/budget |
| Sort distinct keys | `TreeSet<Key>` hoặc sort List | Comparator không mất values |
| Windowed aggregate | `Map<(Key,Window),State>` trong phạm vi bounded | TTL/watermark/checkpoint |
| LRU cache | `LinkedHashMap` access-order với eviction policy | Không tự thread-safe/bền vững |
| Parallel counters | `ConcurrentHashMap<Key,LongAdder>` tùy contract | Không mặc nhiên atomic multi-key snapshot |
| Ordered batch output | `List` + comparator total order | Tách encounter order khỏi business order |

**Quy tắc thực hành:** xác định loại **câu hỏi** trước rồi chọn cấu trúc. “Tôi muốn tính total theo customer” khác “Tôi muốn giữ tất cả giao dịch của customer”, mặc dù hai trường hợp đều có thể dùng Map.

## 9. Ví dụ Java 17 đầy đủ: từ occurrences tới Set và Map aggregate

Ví dụ sau dùng một nguồn nhỏ gồm sáu occurrences, trong đó e2 xuất hiện hai lần giống nhau. Ta muốn:

1. Giữ nguyên **6 occurrences** ở `List`.
2. Dedup theo `eventId` bằng `Map<String,Payment>` để **phát hiện xung đột**, không chỉ bỏ record trùng.
3. Ghi nhận danh sách ID unique theo encounter order.
4. Tính `(sum,count)` theo `(customerId,currency)` mà không giữ toàn bộ raw rows trong từng nhóm.
5. Đối soát USD và EUR **riêng biệt**.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

public class CollectionsPipelineExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {
        Summary add(Payment payment) {
            return new Summary(
                Math.addExact(count, 1L),
                sum.add(payment.amount()));
        }

        Summary merge(Summary other) {
            return new Summary(
                Math.addExact(count, other.count()),
                sum.add(other.sum()));
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.currency() == null
                || !(p.currency().equals("USD")
                     || p.currency().equals("EUR"))
                || p.amount() == null
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException(
                "Invalid payment");
        }
    }

    static Map<String, Payment> dedup(
            List<Payment> occurrences) {

        Map<String, Payment> unique =
            new LinkedHashMap<>();

        for (Payment p : occurrences) {
            validate(p);
            Payment previous = unique.putIfAbsent(
                p.eventId(), p);

            if (previous != null && !previous.equals(p)) {
                throw new IllegalStateException(
                    "Conflicting eventId: " + p.eventId());
            }
        }
        return unique;
    }

    static Map<GroupKey, Summary> summarize(
            Iterable<Payment> uniquePayments) {

        Map<GroupKey, Summary> grouped =
            new LinkedHashMap<>();

        for (Payment p : uniquePayments) {
            GroupKey key =
                new GroupKey(p.customerId(), p.currency());

            grouped.compute(key, (k, old) ->
                old == null
                    ? new Summary(1L, p.amount())
                    : old.add(p));
        }
        return grouped;
    }

    static BigDecimal sumCurrency(
            Map<GroupKey, Summary> groups,
            String currency) {

        return groups.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals(currency))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> occurrences = new ArrayList<>(
            List.of(
                new Payment("e1", "A", "USD",
                    new BigDecimal("10.00")),
                new Payment("e2", "B", "USD",
                    new BigDecimal("5.00")),
                new Payment("e3", "A", "USD",
                    new BigDecimal("7.50")),
                new Payment("e2", "B", "USD",
                    new BigDecimal("5.00")), // duplicate
                new Payment("e4", "A", "EUR",
                    new BigDecimal("3.00")),
                new Payment("e5", "C", "USD",
                    new BigDecimal("2.50"))
            )
        );

        Map<String, Payment> unique =
            dedup(occurrences);

        Set<String> uniqueIds =
            new LinkedHashSet<>(unique.keySet());

        Map<GroupKey, Summary> grouped =
            summarize(unique.values());

        System.out.println(occurrences.size()); // 6
        System.out.println(unique.size());      // 5
        System.out.println(uniqueIds);
        // [e1, e2, e3, e4, e5]

        System.out.println(grouped.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, sum=17.50]

        System.out.println(sumCurrency(grouped, "USD"));
        // 25.00
        System.out.println(sumCurrency(grouped, "EUR"));
        // 3.00

        if (unique.size() != 5
                || grouped.size() != 4
                || sumCurrency(grouped, "USD")
                   .compareTo(new BigDecimal("25.00")) != 0
                || sumCurrency(grouped, "EUR")
                   .compareTo(new BigDecimal("3.00")) != 0) {
            throw new AssertionError("Reconciliation failed");
        }
    }
}
~~~

### 9.1. Tại sao cần ba cấu trúc?

- `occurrences` là `List` vì **dòng nguồn lặp** vẫn cần được nhận diện trong audit.
- `unique` là `Map` vì chỉ `Set<eventId>` sẽ mất payload dùng để so **duplicate chính xác** với **conflict**.
- `uniqueIds` là `LinkedHashSet` để minh họa tập IDs unique theo thứ tự gặp đầu tiên. Trong chương trình này map `LinkedHashMap` đã giữ key encounter order; tạo Set bổ sung chỉ có ý nghĩa nếu downstream cần hợp đồng kiểu tập.
- `grouped` là `Map<GroupKey,Summary>` vì bài toán chỉ cần count/sum, không cần giữ mọi giao dịch trong `List` của từng customer.

### 9.2. Tính đúng số học

Tổng USD là e1 + e2 + e3 + e5 = 10.00 + 5.00 + 7.50 + 2.50 = **25.00**. EUR là **3.00**. e2 replay không được cộng thêm 5.00. `BigDecimal` tránh lỗi biểu diễn thập phân nhị phân cho tiền. Không cộng hai currency vào một con số thiếu ngữ nghĩa.

`BigDecimal.equals` phân biệt scale (`1.0` và `1.00` không bằng nhau), trong khi `compareTo` so giá trị số. Ở ví dụ, amounts được validate scale=2 và kiểm tra tổng bằng `compareTo` cho rõ; trong production cần quy định currency scale/rounding ngay ở ingestion.

### 9.3. Giới hạn của chương trình

`Map` trong RAM **không bền vững qua crash**. Nếu source có thể replay sau JVM restart hoặc chạy nhiều workers, cần idempotency state/unique store bền vững hoặc một giao thức checkpoint có phạm vi tương ứng. Chương trình cũng giữ `List` toàn bộ input, thích hợp demo/batch nhỏ, không phải cách đọc tập vô hạn.

Cấu trúc `LinkedHashMap` giúp duyệt theo encounter order, không bảo đảm **thứ tự toàn cục** nếu input từ nhiều Kafka partitions hay task phân tán. Khi kết quả cần order xác định, hãy sort theo một comparator và tie-breaker đã được định nghĩa.

## 10. Dedup: chỉ membership hay cần giữ payload?

Có ba loại nhu cầu khác nhau:

| Nhu cầu | Cấu trúc | Xử lý duplicate |
| --- | --- | --- |
| Chỉ trả lời “đã thấy ID chưa?” | `Set<EventId>` | `add` trả false |
| Muốn giữ bản ghi đầu tiên của mỗi ID | `LinkedHashMap<EventId,Event>` | `putIfAbsent`, so payload khi cần |
| Muốn giữ bản ghi mới nhất theo revision | `Map<EntityId,VersionedRecord>` | `merge`/`compute` + revision guard |
| Muốn phát hiện conflicting replay | `Map<EventId,FingerprintOrEvent>` | So content, quarantine conflict |
| Cần bảo đảm effect một lần sau crash | Durable ledger/unique constraint | Atomic transaction/idempotency |

### 10.1. Set chỉ trả lời một câu hỏi

~~~java
Set<String> seen = new java.util.HashSet<>();
if (!seen.add(eventId)) {
    // Trùng trong phạm vi Set hiện tại.
}
~~~

Đây là đoạn minh họa giả định `eventId` đã canonical và không null. Dòng này **không biết** bản replay mang cùng account/amount hay đã bị chỉnh sửa. Nếu dữ liệu tài chính cần audit conflict, dùng Map hoặc durable ledger có payload hash.

### 10.2. Không dùng HashSet<Payment> khi uniqueness theo eventId

Nếu một `record Payment` có các components `(eventId, amount, currency, customerId)`, `equals` của record so **tất cả các components**. Hai records cùng eventId nhưng amount khác có thể được Set coi là khác và cả hai cùng tồn tại. Nếu business xác định uniqueness theo `eventId`, hãy dùng `Set<String>` hoặc `Map<String, Payment>` theo eventId.

### 10.3. Tách canonicalization và dedup

Nếu source định nghĩa `"abc"` và `"ABC"` là cùng event ID, hãy canonical hóa trước `HashSet.add`/`Map.putIfAbsent`. Nhưng không tự lowercase ID nếu domain quy định phân biệt chữ hoa/thường. Chọn key sai sẽ gây **false duplicate** hoặc **missed duplicate**.

### 10.4. Bộ lọc Bloom không giống Set chính xác

Bloom filter có thể tiết kiệm RAM và hỗ trợ kiểm tra “chắc chắn chưa thấy” vs “có thể đã thấy”, nhưng có **false positives**. Không dùng Bloom filter làm nguồn quyết định cuối cùng để loại bỏ event tài chính hợp lệ mà không có kiểm tra chính xác ở bước sau.

## 11. Chọn bản ghi mới nhất bằng Map và thứ tự có định nghĩa

Khi có cập nhật CDC hoặc revisions, `Map<orderId,OrderUpdate>` giúp giữ bản ghi được chọn theo khóa. Nhưng “mới nhất” phải định nghĩa theo **sequence/revision**, không phải worker nào xử lý sau.

Ví dụ Java 17 độc lập:

~~~java
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class LatestByKeyExample {

    record OrderUpdate(
        String orderId,
        long revision,
        String eventId,
        String status
    ) {}

    static final Comparator<OrderUpdate> ORDER =
        Comparator.comparingLong(OrderUpdate::revision)
            .thenComparing(OrderUpdate::eventId);

    static Map<String, OrderUpdate> latest(
            List<OrderUpdate> events) {

        Map<String, OrderUpdate> result = new HashMap<>();

        for (OrderUpdate event : events) {
            if (event.orderId() == null
                    || event.orderId().isBlank()
                    || event.eventId() == null
                    || event.eventId().isBlank()) {
                throw new IllegalArgumentException("Invalid event");
            }

            result.merge(
                event.orderId(), event,
                (oldEvent, newEvent) -> {
                    if (oldEvent.revision()
                            == newEvent.revision()
                            && !oldEvent.equals(newEvent)) {
                        // Hai payload khác nhau cùng revision:
                        // không tự chọn theo arrival order.
                        throw new IllegalStateException(
                            "Conflicting revision");
                    }
                    return ORDER.compare(
                        oldEvent, newEvent) >= 0
                        ? oldEvent : newEvent;
                });
        }
        return result;
    }

    public static void main(String[] args) {
        List<OrderUpdate> records = List.of(
            new OrderUpdate("O1", 2L, "e2", "PAID"),
            new OrderUpdate("O1", 1L, "e1", "CREATED"),
            new OrderUpdate("O2", 1L, "e3", "OPEN"),
            new OrderUpdate("O1", 3L, "e4", "SHIPPED")
        );

        Map<String, OrderUpdate> latest =
            latest(records);

        System.out.println(latest.get("O1").status());
        // SHIPPED
        System.out.println(latest.get("O2").revision());
        // 1
    }
}
~~~

### 11.1. Tại sao không giữ lần đến cuối?

Nếu events đến theo sequence revisions 3 → 1 → 2, code `map.put(orderId,event)` không có guard sẽ kết thúc ở revision 2, dù revision 3 mới hơn. Với out-of-order data và replay, phải dùng revision có thẩm quyền và conflict policy.

### 11.2. Nếu revision bằng nhau nhưng nội dung khác?

Ví dụ chủ động ném exception khi cùng revision nhưng payload khác. Đây là một **business conflict**, không tự resolve bằng lexicographic eventId. Nếu nguồn xác định một tie-breaker có thẩm quyền (source log sequence/transaction ID), có thể đưa vào comparator; phải ghi rõ.

### 11.3. Map latest không lưu lịch sử

Nếu audit cần toàn bộ transitions, `Map<Id,Latest>` không đủ. Có thể đồng thời lưu **append-only history** hoặc durable event store, còn Map là current-state index. Không dùng `List<Update>` vô hạn trong RAM của một entity mà không có retention/pagination.

## 12. Grouping: Map<Key,List<Row>> hay Map<Key,Summary>?

Hai bài toán khác nhau:

**A. Cần xem mọi record của từng nhóm**

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId));
~~~

Trong đoạn minh họa, `Payment` và `payments` đã được định nghĩa. `groupingBy` mặc định sử dụng một Map không có thứ tự duyệt bảo đảm, và values là các lists chứa **mọi occurrences**. Dùng khi cần phân trang lịch sử, xuất từng giao dịch hoặc chạy phép toán cần toàn bộ rows.

**B. Chỉ cần số lượng/tổng**

~~~java
Map<String, Long> countByCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId,
            java.util.stream.Collectors.counting()));
~~~

Không phải lưu `List<Payment>` cho từng nhóm để biết count. Với sum BigDecimal:

~~~java
Map<String, BigDecimal> sumByCustomer =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId,
            java.util.stream.Collectors.mapping(
                Payment::amount,
                java.util.stream.Collectors.reducing(
                    BigDecimal.ZERO, BigDecimal::add))));
~~~

Chương trình demo ở mục 9 đã chọn `Map<GroupKey,Summary>` để tính **count và sum** cùng lúc mà không giữ tất cả rows theo key. `groupingBy` trên một stream đã bị replay vẫn đếm **mọi occurrence**, nên cần dedup trước nếu nghiệp vụ yêu cầu unique events.

### 12.1. O(N) vs O(K) memory

Nếu N=5.000.000 rows và K=5.000 keys:

- Group-to-list vẫn giữ gần **5.000.000 references** vào rows bên cạnh lists/keys.
- Group-to-summary giữ khoảng **5.000 summaries** và keys (cộng input batch khác nếu còn giữ).
- Nếu K tăng lên 5.000.000 (mỗi row một key), group-to-summary cũng rất lớn.

Cần đo `distinct_keys`, `max_group_size`, `state_bytes`, `heap_peak`; không chỉ nhìn Big-O trung bình mà bỏ qua high-cardinality và hot key.

### 12.2. Phép gộp cần tính chất merge

`SUM`, `COUNT` và `MIN/MAX` có thể partial-aggregate rồi merge chính xác khi dữ liệu hợp lệ. Với `AVG`, giữ cặp `(sum,count)`, chia ở cuối; không lấy trung bình của các trung bình nhóm có kích thước khác nhau. `DISTINCT COUNT` không được cộng local distinct counts nếu cùng ID có thể ở nhiều partitions.

## 13. Join bằng Map: unique lookup và one-to-many

Một in-memory hash join thường build index từ phía nhỏ rồi duyệt phía lớn:

~~~text
orders by orderId -> Map<orderId, Order>
payments          -> scan & lookup orderId
                  -> join result
~~~

### 13.1. Unique dimension keys

Nếu mỗi `orderId` chỉ có một `Order` hợp lệ trong snapshot:

~~~java
Map<String, Order> orderById = orders.stream()
    .collect(java.util.stream.Collectors.toMap(
        Order::orderId,
        java.util.function.Function.identity(),
        (oldOrder, newOrder) -> {
            throw new IllegalStateException(
                "Duplicate order ID in snapshot");
        }));
~~~

`Order` và `orders` là types/variables ứng dụng giả định. Merge function ở đây **từ chối key trùng** thay vì âm thầm lấy record cuối. Nếu upstream CDC cung cấp revisions, chọn latest-by-key theo rule riêng trước khi build dimension snapshot.

### 13.2. One-to-many cần Map<Key,List<Row>>

Nếu một order có nhiều payments:

~~~java
Map<String, List<Payment>> paymentsByOrder =
    payments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::orderId));
~~~

Đoạn giả định `Payment.orderId()` có trong model của bài toán join (khác record ví dụ ở mục 9). Một `Map<orderId,Payment>` sẽ làm **mất các payments khác** nếu dùng `put` ghi đè; phải dùng List hoặc aggregate có merge semantics.

### 13.3. Fanout và null policy

Một join nhiều-nhiều có thể tạo số output là tích của các nhóm khớp. Nếu key A có 10.000 rows trái và 5.000 rows phải, join nhiều-nhiều có thể sinh **50 triệu** combinations, không có phép màu chỉ vì dùng HashMap.

Với null join keys, phải định nghĩa có reject, skip, quarantine hay match theo ngữ nghĩa SQL/domain. Java `HashMap` có thể nhận null key nhưng **không nên** để toàn bộ null IDs tự trở thành một nhóm join khổng lồ nếu business không muốn.

### 13.4. Khi nào không nên build Map trên nguồn nhỏ?

“Nhỏ” phải tính **bytes và cardinality**, không chỉ rows. Một dimension 500.000 rows có payload JSON lớn có thể vượt RAM. Khi đó cân nhắc JDBC join tại nguồn, external hash join, partitioned join hoặc broadcast state có quota, tùy hạ tầng.

## 14. Stream API: collector không phải cứ gọi là giữ thứ tự

| API | Kết quả | Điểm cần chú ý |
| --- | --- | --- |
| `filter`, `map` | Stream | Giữ encounter order nếu source ordered và không có thao tác làm unordered, nhưng evaluation lazy |
| `distinct` | Stream distinct | Theo `equals/hashCode`; với ordered stream giữ first-occurrence semantics |
| `sorted` | Stream sorted | Cần comparator đúng và tie-breaker |
| `toList()` | Unmodifiable List | Java 16+, thứ tự encounter nếu có |
| `collect(toSet())` | Set | Không cam kết implementation/iteration order |
| `collect(toCollection(LinkedHashSet::new))` | LinkedHashSet | Duyệt theo insertion order được collector tạo từ encounter order |
| `groupingBy(key)` | Map<K,List<T>> | Không cam kết map iteration order, giữ nhiều raw rows |
| `groupingBy(key,counting())` | Map<K,Long> | Count occurrences theo key |
| `toMap(key,value)` | Map<K,V> | Duplicate keys có thể gây exception |
| `toMap(key,value,merge)` | Map<K,V> | Merge policy phải đúng nghiệp vụ |
| `partitioningBy(predicate)` | Map<Boolean,List<T>> | Chia thành true/false, không phải distributed partition count |
| `groupingByConcurrent` | Concurrent Map | Thích hợp một số parallel aggregations, không tự đảm bảo order |

### 14.1. Ví dụ distinct theo encounter order

~~~java
List<String> ids = List.of("e2", "e1", "e2", "e3");

List<String> distinct = ids.stream()
    .distinct()
    .toList();

System.out.println(distinct); // [e2, e1, e3]
~~~

`distinct()` trên ordered stream có thể cần state/chi phí lớn, đặc biệt với parallel stream; không xem nó như dedup bền vững qua restart.

### 14.2. toMap với duplicate key

~~~java
Map<String, Integer> lengthByKey =
    List.of("a", "bb", "ccc").stream()
        .collect(java.util.stream.Collectors.toMap(
            s -> s,
            String::length));
~~~

Khi keyMapper có duplicate, phiên bản `toMap(keyMapper,valueMapper)` có thể ném `IllegalStateException`. Điều này hữu ích để phát hiện key unique bị vi phạm, nhưng cần bắt/đưa vào quarantine nếu source có duplicate hợp lệ.

Cũng có thể định nghĩa merge:

~~~java
Map<String, Long> counts =
    ids.stream().collect(
        java.util.stream.Collectors.toMap(
            java.util.function.Function.identity(),
            ignored -> 1L,
            Math::addExact));
~~~

`Math.addExact` phát hiện tràn số thay vì overflow âm thầm. Với Parallel Stream, merge function cần **kết hợp đúng** và không dựa vào thứ tự callback, đặc biệt nếu giá trị là mutable state.

### 14.3. Downstream collector và side effects

Không nên đặt external HTTP writes hoặc cập nhật mutable shared map không đồng bộ trong `peek`/`map` chỉ vì code ngắn. Stream pipeline có thể lazy, short-circuit, chạy parallel hoặc fail giữa chừng; **không có guarantee exactly-once side effects**. Nếu cần ghi sink, hãy có stage riêng với batch/inflight/backpressure, idempotency, retry và checkpoint.

### 14.4. Collector concurrent không tự biến job thành distributed

`groupingByConcurrent` có thể hỗ trợ Java parallel stream trong **một JVM**, nhưng nó không tự truyền dữ liệu qua các nodes hoặc checkpoint state. Trong distributed group-by, mỗi worker có partial Map; cần repartition/merge theo key, output transaction và chống partial retry đếm hai lần.

## 15. Những lỗi concurrency phổ biến với Collections

`ArrayList`, `HashSet` và `HashMap` thường không an toàn để nhiều threads cùng mutate mà không đồng bộ. `ConcurrentModificationException` (fail-fast) là dấu hiệu một số tình huống, **không phải cơ chế synchronization đảm bảo phát hiện mọi race**.

### 15.1. Không sửa ArrayList từ nhiều worker threads tùy tiện

~~~java
// Sai nếu nhiều threads cùng gọi mà không có sync:
List<String> shared = new java.util.ArrayList<>();
// worker-A: shared.add("e1");
// worker-B: shared.add("e2");
~~~

Kết quả có thể race và mất cập nhật. Có thể chọn immutable handoff, một owner thread, queue thread-safe, hoặc guarded/synchronized collection tùy ngữ nghĩa.

### 15.2. ConcurrentHashMap và tính nguyên tử theo key

`ConcurrentHashMap` cho phép concurrent access nhưng **không tự atomic một transaction trên nhiều keys**:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.LongAdder;

ConcurrentHashMap<String, LongAdder> counters =
    new ConcurrentHashMap<>();

counters.computeIfAbsent(
    "A", key -> new LongAdder()).increment();

System.out.println(counters.get("A").sum()); // 1
~~~

`LongAdder` phù hợp high-contention counters, nhưng `sum()` không là atomic snapshot đối với các concurrent updates đang diễn ra. Nếu cần nhất quán đa khóa, dùng snapshot/transaction hoặc đồng bộ phù hợp.

### 15.3. Map.merge và remapping functions

`Map.merge` hữu ích cho count/sum trong thread đơn; với `ConcurrentHashMap.merge` cập nhật key có cơ chế concurrent atomicity theo contract. Tuy nhiên remapping function nên **ngắn, không có external side effects**, vì concurrency/retry/error semantics phức tạp. Đừng gọi payment API bên trong remapping function.

### 15.4. Collections.synchronizedMap cần synchronized cả khi duyệt

~~~java
Map<String, Integer> sync =
    java.util.Collections.synchronizedMap(
        new java.util.HashMap<>());

synchronized (sync) {
    for (Map.Entry<String, Integer> entry :
            sync.entrySet()) {
        // Duyệt trong lock nếu có concurrent access.
        System.out.println(entry);
    }
}
~~~

Điều này hữu ích trong một process nhưng có thể chặn threads lâu khi map lớn. Với pipeline streaming, tốt hơn giảm shared mutable state, partition theo key hoặc giữ owner per-key để tránh lock contention.

### 15.5. Concurrent collection không giải quyết thứ tự nguồn

Cho dù cập nhật `ConcurrentHashMap` là thread-safe, nếu hai revisions cùng key được xử lý ngoài thứ tự, lần hoàn tất sau có thể không phải revision mới nhất. Cần version guard/compare-and-set logic và authoritative source sequence riêng.

## 16. Batch lớn: không materialize vô hạn vào Collections

Một batch có thể chứa hàng triệu records. Việc chọn đúng `List/Set/Map` chỉ là bước đầu; phải quyết định **đưa bao nhiêu data vào JVM cùng lúc**.

### 16.1. Những đoạn code dễ gây cạn bộ nhớ

~~~java
// Nguy hiểm với file lớn:
List<String> all =
    java.nio.file.Files.readAllLines(inputPath);

// Stream có thể lazy ở giữa, nhưng toList() materialize
// toàn bộ các phần tử cuối:
List<Payment> allPayments =
    paymentStream.toList();

// Giữ mọi rows của mọi nhóm:
Map<String, List<Payment>> allGroups =
    allPayments.stream().collect(
        java.util.stream.Collectors.groupingBy(
            Payment::customerId));
~~~

Đoạn minh họa giả định `inputPath`, `paymentStream` và `Payment` thuộc ứng dụng. Vấn đề là mọi cách trên có thể giữ dữ liệu tỷ lệ với **N** trong heap.

### 16.2. Chiến lược batch bounded

- Đọc bằng `BufferedReader`, cursor hoặc iterator theo batch; đóng tài nguyên bằng try-with-resources.
- Giữ `List<Payment>` với `maxBatchRecords` **và** `maxBatchBytes`, không chỉ records.
- Nếu muốn count/sum, cập nhật `Map<GroupKey,Summary>` tăng dần thay vì tạo `Map<Key,List<Row>>`.
- Nếu `distinct keys` quá nhiều, dùng external aggregation, DB `GROUP BY`, partition files hoặc state store.
- Giới hạn số batches đang chờ/inflight và retry backlog; không dùng executor queue không giới hạn.
- Commit output theo snapshot/manifest/transaction trước khi source progress được coi là hoàn tất.
- Với CSV, xác định ranh giới record đúng và không chia byte tùy ý qua quoted newline.

### 16.3. Ví dụ loop bounded với Iterator

~~~java
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

static <T> void consumeInBatches(
        Iterator<T> source,
        int maxBatchSize,
        java.util.function.Consumer<List<T>> sink) {

    if (maxBatchSize <= 0) {
        throw new IllegalArgumentException(
            "maxBatchSize > 0");
    }

    while (source.hasNext()) {
        List<T> batch = new ArrayList<>(maxBatchSize);
        while (batch.size() < maxBatchSize
                && source.hasNext()) {
            batch.add(source.next());
        }

        // Sink phải có failure/commit contract riêng.
        sink.accept(List.copyOf(batch));
    }
}
~~~

Đây là hàm minh họa, không phải bảo đảm end-to-end an toàn: nguồn `Iterator` có thể cần close, bytes có thể lớn hơn budget dù batch count nhỏ, và nếu sink ném lỗi khi đã ghi partial thì retry cần idempotency. Không checkpoint nguồn chỉ vì `sink.accept` được gọi, trừ khi API cam kết durable commit.

### 16.4. Tính cardinality và bộ nhớ trước khi chọn Map

Gọi N = số records, K = số keys phân biệt, `maxGroupSize` = nhóm lớn nhất. Một bản ghi khoảng 1 KiB và N=10 triệu có thể cần ít nhất ~9,5 GiB chỉ cho payload lý thuyết, chưa tính String/object/GC overhead. Một `Map<Key,Summary>` có thể tốt hơn nếu K=20.000, nhưng sẽ khác hoàn toàn nếu K gần 10 triệu.

Khi cần **top-K**, cân nhắc heap kích thước hữu hạn hoặc thuật toán approximate có error bounds thay vì sort toàn bộ keys. Khi cần distinct count xấp xỉ, sketch có thể tiết kiệm RAM nhưng không dùng approximate structure để **loại bỏ giao dịch** nếu yêu cầu exact.

## 17. Streaming: Collections là state cần vòng đời

Một streaming pipeline không có điểm kết thúc hữu hạn, nên không thể giữ mọi event trong một `List` hay mọi ID từng thấy trong một `HashSet` mãi mãi.

### 17.1. Keyed/window state

Ví dụ trạng thái ngắn gọn:

~~~text
key = (customerId, currency, windowStart)
value = {sum, count, lastRevision}
~~~

Một `Map<WindowKey,Summary>` có thể là state trong một worker, nhưng cần:

- **Window boundaries** theo event time, không nhầm processing time.
- **Watermark** và allowed lateness quyết định lúc nào có thể công bố/đóng.
- **State TTL** không xóa trước correction/replay horizon.
- **Dedup state** có phạm vi và retention riêng.
- **Checkpoint/restore** nếu worker crash.
- **Output revisions/retractions** khi late event sửa kết quả.
- **Memory budget** theo active windows × distinct keys.

### 17.2. High-cardinality keys và hot keys

Nếu mỗi event có customerId khác nhau, K gần N và map phát triển không giới hạn. Nếu một customer chiếm 60% input, nhóm đó có thể tạo bottleneck dù map chỉ có vài keys.

Với count/sum có thể partial aggregate và merge; với latest-by-key có revision guard; với session/ordered state không chia khóa tùy ý. Chọn Collection không thể tự giải quyết skew và lifecycle.

### 17.3. LRU cache không phải ledger

Một `LinkedHashMap` access-order với `removeEldestEntry` có thể dùng làm cache bounded. Nhưng khi entry bị eviction, một event ID xuất hiện lại có thể được coi là mới. Không dùng LRU cache làm **nguồn duy nhất của dedup tài chính** khi nguồn có thể replay sau eviction.

### 17.4. Backpressure và queue có giới hạn

Một worker nhận 8.000 events/s nhưng sink xử lý 3.000/s sẽ tăng backlog khoảng 5.000 events/s nếu không điều tiết. `ArrayList` hay `LinkedList` dùng làm queue không giới hạn có thể dẫn tới OOM; cân nhắc bounded `BlockingQueue`, demand/credits hoặc broker pause theo hợp đồng.

**Backpressure** giới hạn lượng dữ liệu đưa vào hệ; **Collections** xác định cách lưu dữ liệu đã nhận. Một hệ an toàn phải thiết kế cả hai.

## 18. Phân tán: Map của một worker chỉ là kết quả cục bộ

Khi chạy nhiều JVM, một `HashMap<Key,Summary>` ở worker A không được chia sẻ tự động với worker B. Một `HashSet<EventId>` chỉ thấy events đã đến owner đó. Vì vậy:

- Với group-by theo key, phải có **key partitioning/co-location** hoặc partial aggregation rồi merge.
- Với distinct toàn cụm, cần repartition theo identity hoặc một dedup store chung có uniqueness.
- Với join, hai phía phải co-partition theo cùng key/plan, shuffle hoặc broadcast dimension nhỏ.
- Với các thao tác cần ordering, bảo vệ nguồn thứ tự/revision và rebalances.
- Với retry, một partial summary có thể được phát hai lần; merge cần partial ID/version và idempotency.

### 18.1. Partial aggregates

~~~text
Worker-1: A/USD -> {count=2, sum=17.50}
Worker-2: A/USD -> {count=1, sum=2.50}

Merge by group key:
A/USD -> {count=3, sum=20.00}
~~~

Nếu worker-1 retry và gửi lại summary của nó, cộng hai lần sẽ tạo count=5, sum=37.50. `Map.merge` **chỉ là phép tính**, không biết partial nào đã được áp dụng. Cần durable logical partial identity/transaction hoặc checkpoint-aware aggregation.

### 18.2. HashMap.equals và partition routing là hai việc khác

Business key equality quyết định hai values có thuộc cùng group. Hash partition function quyết định **chuyển key tới worker nào**. Có thể xảy ra hash collision: hai business keys khác nhau vào cùng partition; chúng vẫn phải được phân biệt trong Map.

Khi thay số partitions, nhiều keys có thể chuyển owner. `Map` của owner cũ phải được snapshot/transfer/restore với fencing nếu stateful; không thể chỉ đổi `P` rồi mong key state tự xuất hiện ở worker mới.

### 18.3. Map order không phải global sorted output

Duyệt `TreeMap` ở từng worker cho kết quả **sorted local**, nhưng nối output của các workers theo thứ tự hoàn thành không tạo sort toàn cục. Cần range partition không chồng lấp, merge sort hoặc global ordering protocol tùy yêu cầu.

### 18.4. State schema và resharding

Một `record GroupKey` thay đổi component hoặc canonicalization có thể làm semantics của key khác trước. Checkpoint state cũ có thể không đọc/tra đúng sau deploy. Version hóa key schema, hash plan và state serializer; chạy migration/canary/reconciliation trước khi đổi production.

## 19. Lỗi thiết kế thường gặp và cách sửa

**Dùng List.contains trong vòng lặp dedup lớn.** Mỗi check O(N), tổng có thể O(N²). Dùng HashSet/Map theo event identity, tính memory budget.

**Dùng HashSet<Record> khi uniqueness theo eventId.** Record.equals so toàn payload, nên hai payload cùng eventId vẫn có thể cùng tồn tại. Dùng `Map<eventId,Record>` và conflict policy.

**Dùng HashMap.put cho latest mà không có revision guard.** Event đến muộn ghi đè state mới. Dùng merge/compute theo source revision và tie-breaker hợp lệ.

**Dùng TreeSet với comparator chỉ theo eventTime.** Hai events cùng timestamp bị mất. Thêm tie-breaker hoặc dùng List sort nếu không cần distinct theo comparator.

**Dựa vào HashMap iteration order để ghi báo cáo.** Không có contract về thứ tự; dùng TreeMap hoặc sort output.

**Dùng Map<String,List<Row>> cho mỗi phép COUNT/SUM.** Giữ N raw rows không cần thiết; dùng Map<GroupKey,Summary>.

**Gom chung USD và EUR trong một sum.** Map key thiếu currency, dẫn tới kết quả vô nghĩa; dùng composite key có currency.

**Dùng mutable key làm HashMap key.** Thay đổi hash/equality sau insert phá tra cứu; dùng record immutable.

**Dùng Set trong RAM làm idempotency end-to-end.** Restart/multi-worker làm mất lịch sử đã thấy; dùng durable ledger/checkpoint có retention.

**Không xử lý null/blank key.** Tất cả null đi vào một nhóm UNKNOWN không chủ đích, hoặc collector ném lỗi. Chọn reject/quarantine/default rõ.

**Nhầm toList với mutable ArrayList.** Java 17 Stream.toList unmodifiable; cần copy khi mutate.

**Nhầm unmodifiable collection với immutable payload.** Element mutable vẫn sửa được; dùng defensive copy/value objects.

**Dùng parallelStream trên shared HashMap.** Data races và side effects khó dự đoán; dùng collectors/concurrent structures đúng contract hoặc owner-thread design.

**Dùng ConcurrentHashMap cho multi-key financial transaction.** Atomic theo key không đảm bảo debit/credit hai keys cùng commit; cần transaction nghiệp vụ.

**Không giới hạn map theo distinct keys.** High-cardinality stream gây OOM; cần TTL, external state/partitioning và metrics.

**Không giải quyết kết quả merge sau replay.** Partial Map có thể được cộng hai lần; dùng partial identity và checkpoint/sink idempotency.

**Xóa state Set/Map khi worker rebalance.** Owner mới mất dedup/window state; thực hiện snapshot/handoff theo framework.

**Không thử payload conflict khi dedup.** Một ID bị dùng lại với amount khác bị bỏ im lặng; phải audit/quarantine conflict.

**Dùng List.sort trên unmodifiable list.** Ném UnsupportedOperationException; tạo mutable copy trước khi sort.

**Giả định Java Stream API là một streaming engine.** Java Stream thường là phép toán trên nguồn hữu hạn/local; không tự có checkpoint, watermark, distributed state hay backpressure.

## 20. Ma trận kiểm thử lựa chọn List, Set và Map

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | List thêm hai phần tử bằng nhau | Size tăng hai, giữ cả occurrences |
| T02 | List giữ source encounter order | `get(i)` theo vị trí đã thêm |
| T03 | ArrayList thêm/xóa giữa danh sách | Index dịch chuyển đúng |
| T04 | ArrayList.contains lặp trên N lớn | Benchmark phát hiện O(N²) pattern |
| T05 | Stream.toList rồi gọi add | UnsupportedOperationException |
| T06 | Collectors.toCollection(ArrayList::new) | Có mutable list |
| T07 | Arrays.asList rồi add | Không thể thay đổi kích thước |
| T08 | List.copyOf snapshot với original mutable | Add trên original không đổi snapshot |
| T09 | List.of có null | Ném NullPointerException |
| T10 | Set.of chứa duplicate | Ném IllegalArgumentException |
| T11 | Set.of có null | Ném NullPointerException |
| T12 | HashSet.add cùng ID lần thứ hai | Trả false, size không tăng |
| T13 | LinkedHashSet("B","A","B") | Iteration là B, A |
| T14 | TreeSet integers từ input 9,1,9,4 | [1,4,9] |
| T15 | TreeSet comparator chỉ theo timestamp | Kiểm thử phát hiện hai event khác ID bị coi trùng |
| T16 | TreeSet comparator thêm tie-breaker ID | Giữ cả hai events có cùng timestamp |
| T17 | HashMap.put trùng key | Value cũ bị replace |
| T18 | HashMap.merge count | Tăng đúng giá trị theo key |
| T19 | HashMap get null khi absent | Không suy ra có null mapping |
| T20 | HashMap.containsKey với null value | Nhận diện key hiện diện |
| T21 | HashMap iteration order | Không dựa thứ tự cố định |
| T22 | LinkedHashMap insertion order | Vị trí key cập nhật không đổi |
| T23 | TreeMap theo numeric keys | Duyệt tăng dần |
| T24 | EnumMap với key enum | Tra key hợp lệ, không null |
| T25 | IdentityHashMap với String có cùng nội dung khác object | Không dùng cho business key equality |
| T26 | Hai records GroupKey cùng components | equals/hashCode nhất quán |
| T27 | Hash collision giữa keys khác nhau | Map vẫn phân biệt bằng equals |
| T28 | Mutable key đổi field sau put | Kiểm thử phát hiện lookup sai |
| T29 | Composite keys (AB,C), (A,BC) | Records phân biệt |
| T30 | Unicode normalization theo domain | Canonical keys giống nhau nếu policy yêu cầu |
| T31 | Case-sensitive IDs | Không tự lowercase thành cùng ID |
| T32 | Null eventId | Reject/quarantine, không gộp mù quáng |
| T33 | e2 replay chính xác | Dedup, không cộng 5.00 lần hai |
| T34 | e2 replay với amount khác | Báo CONFLICT, không bỏ im lặng |
| T35 | Sau dedup, unique event IDs | 5 |
| T36 | GroupKey(A,USD) count/sum | 2 và 17.50 |
| T37 | USD tổng | 25.00 |
| T38 | EUR tổng | 3.00 |
| T39 | Không trộn USD/EUR | GroupKey có currency |
| T40 | Latest order revisions 2,1,3 | Chọn revision 3 |
| T41 | Cùng revision khác payload | Báo conflict |
| T42 | groupingBy trả full lists | Giữ mọi occurrences trong nhóm |
| T43 | groupingBy(...,counting()) | Đếm occurrences theo key |
| T44 | BigDecimal sum với scale hợp lệ | Không xuất hiện sai số double |
| T45 | AVG từ partials có size khác | Merge sum/count, không average-of-averages |
| T46 | toMap duplicate key thiếu merge | Fail theo contract |
| T47 | toMap duplicate key có merge hợp lệ | Kết quả đúng theo policy |
| T48 | Stream.distinct trên List ordered | Giữ thứ tự ID gặp đầu tiên |
| T49 | parallelStream mutate shared HashMap | Test phát hiện design không an toàn |
| T50 | ConcurrentHashMap + LongAdder | Counter cộng đúng sau khi quiesce |
| T51 | Multi-key transaction dùng ConcurrentHashMap | Không tuyên bố atomic across keys |
| T52 | One-to-many join nhưng Map<Key,Value> đơn | Test phát hiện mất các matches |
| T53 | Map<Key,List<Row>> có fanout rất lớn | Đo/giới hạn bytes/memory |
| T54 | Group cardinality K gần N | Cảnh báo state quá lớn |
| T55 | Batch size 1.000 nhưng mỗi row payload lớn | Giới hạn bytes riêng |
| T56 | Dedup Set trong RAM sau JVM restart | Thấy giới hạn không durable |
| T57 | Same partial aggregate phát hai lần | Idempotent merge/checkpoint chặn double count |
| T58 | Hot key chiếm 70% events | Phát hiện skew dù hash hợp lệ |
| T59 | Worker rebalance và state owner đổi | Snapshot/restore, không xóa state |
| T60 | Global sort từ TreeMap local mỗi worker | Không suy ra global sort |
| T61 | Late event correction vào window cũ | State/output version cập nhật đúng |
| T62 | State TTL ngắn hơn replay horizon | Test phát hiện duplicate risk |
| T63 | Source offset ack trước sink commit | Test phát hiện nguy cơ mất |
| T64 | Input snapshot thay giữa attempts | Reject mismatch, không sử dụng sai key map |
| T65 | Kết quả group có đúng count nhưng wrong IDs | Reconcile event identities phát hiện |
| T66 | Map snapshot chứa element mutable | Test phát hiện shallow immutability |
| T67 | TreeMap comparator không nhất quán với equals | Khả năng key collapse được cảnh báo |
| T68 | High-contention counter khi đang update | Không coi LongAdder.sum là atomic snapshot |
| T69 | Retry output từ nhiều tasks | Một logical partial không được merge hai lần |
| T70 | Một nguồn mới dùng sourceSystem khác cùng eventId | Scoped dedup identity không loại nhầm |

### 20.1. Những bất biến cần đối soát

Với danh sách sáu occurrences của ví dụ mục 9:

\[
N_{\mathrm{occurrences}}=6
= N_{\mathrm{uniqueEvents}}+N_{\mathrm{duplicateOccurrences}}
=5+1.
\]

Khi chỉ một trong hai occurrences e2 được tính:

\[
\sum_{\mathrm{USD,validUnique}} amount = 25.00,\qquad
\sum_{\mathrm{EUR,validUnique}} amount = 3.00.
\]

Tương tự, với một phân vùng/nhóm đơn vị logic:

\[
N_{\mathrm{validUnique}}=
\sum_{\mathrm{groups}} count(group)
\]

nếu mỗi event hợp lệ thuộc **đúng một nhóm**, đã loại invalid/quarantine, cùng snapshot/policy và không có các phép flatMap/join fanout/hopping window làm một event phát nhiều outputs.

Đối soát cần **event IDs, group keys, amount và source snapshot**, không chỉ grand total. Hai event mất và trùng có cùng amount có thể khiến tổng tiền vẫn khớp nhưng kết quả sai.

### 20.2. Test logic độc lập với performance

Unit tests xác minh equals/hashCode, GroupKey, duplicate/conflict, sum/count, ordering và mutable/immutable contract. Load tests cần đo throughput, allocation rate, heap/GC, group cardinality, hot keys và tail latency. Một HashMap đúng logic trên 10 records vẫn có thể OOM với 10 triệu distinct keys.

## 21. Bài tập thiết kế: chọn Collection cho pipeline thương mại

Một hệ DATA_PROCESSING cần xử lý:

~~~text
Kafka payments + CSV history + Orders CDC
    -> parse / normalize
    -> dedup event ID
    -> join with Orders
    -> group revenue by customer/currency/businessDate
    -> publish reports and update DB
~~~

Giả sử:

- CSV có 10 triệu dòng, Kafka phát 8.000 events/s.
- Một event có thể replay sau crash; cũng có eventId trùng nhưng payload xung đột.
- Một customer chiếm 60% input; nhiều customerIds khác nhau.
- Orders có update revisions đến sai thứ tự.
- Một order có thể có nhiều payments.
- Cần báo cáo theo USD/EUR, event-time window và correction.
- Worker có thể scale 4→8 nodes; sink DB có rate limit.
- Kết quả tài chính không được mất/nhân đôi, source retention có giới hạn.

**Yêu cầu:**

1. Chọn `List/Set/Map` cho mỗi bước và giải thích khi nào **không nên giữ trong RAM**.
2. Định nghĩa `Payment`, `EventKey`, `GroupKey`, `Summary` bằng Java records.
3. Định nghĩa dedup theo `(sourceSystem,eventId)`, phát hiện conflict.
4. Vì sao `HashSet<Payment>` không thay thế `Map<EventKey,Payment>`?
5. Thiết kế Map latest-by-orderId theo revision và conflict policy.
6. Join một-nhiều cần giữ các values nào? Tính fanout risk.
7. Chỉ giữ `(sum,count)` theo group thay vì `List<Payment>` khi nào?
8. Với count/sum partial theo key, chứng minh merge đúng; AVG merge thế nào?
9. Chọn loại Collection cho danh sách distinct currencies theo encounter order.
10. Với báo cáo sorted by customerId, dùng TreeMap hay List.sort và vì sao?
11. Tính memory budget khi K gần N, hoặc hot key chiếm 60% input.
12. Thiết kế bounded source batches/queue/inflight khi sink chậm.
13. Nếu worker crash sau DB commit trước Kafka checkpoint, Set RAM có đủ chống duplicate không?
14. Khi đổi số partitions, Map state per key cần được migrate như thế nào?
15. Phân biệt state TTL của window với dedup replay retention.
16. Xây dựng unit tests, fault injection và dashboard theo bảng mục 20.

### 21.1. Bài tập Java mở rộng

Từ `CollectionsPipelineExample` và `LatestByKeyExample`:

1. Thêm `sourceSystem` vào Payment; dùng composite `EventKey` cho dedup.
2. Thêm một duplicate e2 khác amount và xác minh ném conflict.
3. Thử `HashSet<Payment>` để giải thích vì sao conflict không được phát hiện theo eventId.
4. Đổi `LinkedHashMap` sang `HashMap`; kiểm tra kết quả aggregate không phụ thuộc iteration order.
5. Dùng `TreeMap<GroupKey,Summary>` với comparator đủ fields và kiểm tra sorted output.
6. Thử `Collectors.groupingBy` rồi đo memory với N/K tăng.
7. Chuyển từ group-to-list sang incremental summary và đo heap.
8. Thêm optional `eventTime` và source revision, xác định latest bằng comparator có tie-breaker.
9. Thử source input xáo thứ tự; latest kết quả phải giữ nguyên theo revision.
10. Tính distinct count với Set và giải thích khi nào cần external exact store.
11. Thử 10.000 keys và một hot key để đo skew.
12. Thêm cancellation/interrupt vào batch loop, đảm bảo đóng reader và không checkpoint sớm.
13. Giả lập replay sau restart và một durable ledger mock để thấy giới hạn Set.
14. Đối chiếu summary theo currency với authoritative baseline.

## 22. Checklist chọn List, Set và Map trước khi triển khai

- [ ] Xác định rõ đơn vị: input occurrence, business event, key hay output revision.
- [ ] Biết phép toán cần **giữ duplicates**, **uniqueness**, **lookup**, **group** hay **sort**.
- [ ] Chọn interface theo contract trước, implementation theo order/complexity/resource.
- [ ] Với List, phân biệt source encounter order và business event-time order.
- [ ] Với Set, định nghĩa uniqueness bằng đúng canonical key và equality.
- [ ] Với Map, xác định duplicate key policy: reject, merge, latest hay conflict.
- [ ] Không dùng mutable object có ảnh hưởng equals/hashCode làm hash key.
- [ ] Comparator cho TreeSet/TreeMap không làm mất phần tử hoặc key hợp lệ.
- [ ] Null/blank IDs, Unicode, case và composite key có chính sách cụ thể.
- [ ] Không dựa vào iteration order của HashSet/HashMap cho kết quả có thứ tự.
- [ ] Biết Stream.toList unmodifiable và List.copyOf chỉ là shallow snapshot của elements.
- [ ] Không dùng toMap thiếu merge khi duplicate hợp lệ; không bỏ conflict âm thầm.
- [ ] Dùng group-to-list chỉ khi thật sự cần tất cả rows.
- [ ] Với count/sum/avg, chọn Summary merge có toán học đúng.
- [ ] Tính N, K, group size, payload bytes, heap/state budget và giới hạn inflight.
- [ ] Batch dùng stream/cursor và bounded batches; không readAllLines file rất lớn.
- [ ] Streaming có state TTL/watermark/late data/dedup horizon phù hợp.
- [ ] Parallel stream không mutate shared HashMap/ArrayList tùy tiện.
- [ ] ConcurrentHashMap không được coi là transaction đa khóa.
- [ ] Distributed Map/Set chỉ là local state trừ khi có repartition/merge/checkpoint.
- [ ] Có idempotency khi source replay và sink effect đã commit.
- [ ] Có revision guard cho latest-by-key và correction cho group cũ.
- [ ] Có metrics cardinality, memory, skew, retries, duplicate/conflicts và source lag.
- [ ] Đã chạy unit tests về equals, ordering, duplicate, null, scale và concurrency.
- [ ] Đối soát theo event identity, group key và currency; không chỉ tổng tiền.
- [ ] Không coi việc chọn Collection phù hợp là đã giải quyết hoàn toàn recovery/transaction.

**Kết luận:** Chọn **`List`, `Set` và `Map` theo phép toán dữ liệu** là quyết định về **đơn vị cần giữ và bất biến phải bảo vệ**. `List` phù hợp dãy occurrences/thứ tự; `Set` phù hợp membership/distinct; `Map` phù hợp index, keyed state, grouping và aggregate. `ArrayList`, `HashSet`, `LinkedHashSet`, `TreeSet`, `HashMap`, `LinkedHashMap`, `TreeMap` hay `ConcurrentHashMap` bổ sung các đặc tính về thứ tự, tốc độ và đồng thời, nhưng không tự giải quyết giới hạn RAM, replay hoặc commit bền vững. Trong DATA_PROCESSING, việc chọn Collection đúng cần đi cùng **khóa canonical, equality và comparator đúng, state/batch bounded, Stream API có contract rõ, checkpoint/idempotency và đối soát** để pipeline batch, streaming hoặc phân tán cho ra kết quả đáng tin cậy.
